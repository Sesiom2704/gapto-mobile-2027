# ============================================================
# GAPTO MOBILE 2027
# Fichero: terminacion.py
# Ruta: backend/app/alquileres/terminacion.py
# Descripcion: W6 · Terminacion de un contrato con renta (contrato F06-04 E2 §5 W6; T5 ops 4 y 6; paquete RN v1.1 §3
#   fila W6 y T-1..T-6; adenda A2 r1 A2-05; DICTAMEN_M2_LOCK_PERIODO AJ-1). API DE INTEGRACION, ruta NO expuesta.
#   UNA UdT (la de la ruta) y, dentro, un savepoint de comando (todo o nada), en este orden:
#     1. contrato FOR UPDATE (AJ-1);
#     2. READ COMMITTED + advisory CIERRES por owner y, DESPUES, enumeracion de los meses afectados (el de la fecha de
#        fin real y los de TODAS las previsiones de la regla desde ese mes, tambien las ya terminales que se tocarian) y
#        comprobacion de cierres -> CONTRATO_PERIODO_CERRADO (T-3; G-06-g..i2);
#     3. regla FOR UPDATE; revalidacion integra del conjunto bajo el lock (si cambio: ConjuntoCambiado, reintento
#        completo de la transaccion);
#     4. precondiciones bajo los locks: T-1 (realidad ACTIVA posterior -> TERMINACION_CON_COBROS_POSTERIORES),
#        T-5 (posterior ABIERTA congelada sin realidad -> TERMINACION_MES_CONGELADO), version futura
#        (TERMINACION_CON_VERSION_FUTURA) y T-2 (ultimo mes congelado incompatible -> TERMINACION_MES_CONGELADO);
#     5. cerrar_vigencia (E1) de la version vigente hasta la fecha de fin real (T-4: sus errores suben tal cual);
#     6. ajuste del ultimo mes, solo si NO esta congelado (registrar_excepcion o corregir_excepcion, R-06b: dia 15 ->
#        medio mes; fin de mes u otro dia -> mes completo, sin prorrata);
#     7. foto previa de TODAS las previsiones de la regla y recalcular_futuras desde el mes del fin real (no se
#        modifica recalcular_futuras; cancela por dentro las posteriores sin hechos, HRN H1.2);
#     8. examen de ResultadoRecalculo frente a la foto previa (A2-05 pasos 8-9): cualquier desenlace no previsto ->
#        rechazo seguro (TERMINACION_NO_CLASIFICABLE), nunca una confirmacion parcial;
#     9. contratos.fecha_fin_real, version del agregado y auditoria con la intencion sellada.
#   Un rechazo despues de escribir deshace el savepoint entero (fin real, vigencia, excepciones, cancelaciones,
#   regobernadas, row_version y auditoria). T-6: regla_renta_id y la identidad de la regla no cambian. El estado
#   documental no cambia (terminacion registrada != FINALIZADO, AJ-VER03-05). Fianza: fuera (P-T5-01 a, F06-05).
#   Matriz RN-02 (test_230): cerrar_vigencia, registrar_excepcion, corregir_excepcion, recalcular_futuras.
# Version: 0.1.0 (F06-04a M2 B8, mandato 56f7f138…; INSTRUCCION_F06-04_M2_REANUDACION 38f47321…)
# ============================================================

from __future__ import annotations

import calendar
import datetime as dt
import decimal
import json
import uuid
from dataclasses import dataclass, field
from typing import Any

from app.alquileres import errores as e
from app.alquileres import periodos
from app.alquileres import repositorio as repo_alq
from app.comun.fecha_funcional import Reloj, hoy_owner, reloj_sistema
from app.contratos import base as base_con
from app.contratos import repositorio as repo_con
from app.core.contexto import ContextoOperacion
from app.core.modelos_prevision import DatosExcepcion
from app.core.unidad_adscrita import UnidadDeTrabajoAdscrita
from app.core.unidad_trabajo import SesionMotor
from app.propiedades import repositorio as repo_prop
from app.services.previsiones_service import ConjuntoCambiado, PrevisionesService
from app.services.reglas_service import ReglasService

D = decimal.Decimal
CENTIMO = D("0.01")
OPERACION = "TERMINACION_RENTA"
MOTIVO = "F06-04a W6 TERMINACION_RENTA"
#: Espacio de nombres FIJO de las identidades deterministas de W6 (no cambia nunca).
NS_W6 = uuid.UUID("9c4e2a71-3b5d-5f8e-a1c2-7d6e5f4a3b2c")
ABIERTA, CANCELADA, OMITIDA = "ABIERTA", "CANCELADA", "OMITIDA"


@dataclass(frozen=True)
class DatosTerminacion:
    fecha_fin_real: dt.date
    motivo: str | None
    confirmada: bool = False


@dataclass(frozen=True)
class Rechazo:
    codigo: str
    detalle: dict[str, Any] | None = None


@dataclass(frozen=True)
class ResultadoTerminacion:
    contrato_id: uuid.UUID
    regla_id: uuid.UUID
    fecha_fin_real: dt.date
    canceladas: tuple[uuid.UUID, ...] = ()
    idempotente: bool = False
    modificadas: tuple[uuid.UUID, ...] = field(default_factory=tuple)


class _Abortar(Exception):
    def __init__(self, rechazo: Rechazo) -> None:
        super().__init__(rechazo.codigo)
        self.rechazo = rechazo


def identidad(intencion_id: uuid.UUID, clave: str) -> uuid.UUID:
    return uuid.uuid5(NS_W6, f"{intencion_id}|{clave}")


def _primero(f: dt.date) -> dt.date:
    return f.replace(day=1)


def _es_fin_de_mes(f: dt.date) -> bool:
    return f.day == calendar.monthrange(f.year, f.month)[1]


def contenido_canonico(datos: DatosTerminacion) -> dict[str, Any]:
    return {"fecha_fin_real": datos.fecha_fin_real.isoformat(), "motivo": (datos.motivo or "").strip()}


def _replay(sesion: SesionMotor, intencion_id: uuid.UUID, contrato_id: uuid.UUID,
            contenido: dict[str, Any]) -> bool | Rechazo:
    auditadas = repo_prop.auditorias_de_intencion(sesion, intencion_id)
    if not auditadas:
        return False
    for a in auditadas:
        if a["tabla"] == base_con.TABLA and a["registro_id"] == contrato_id:
            sellada = (json.loads(a["despues"]) or {}).get("intencion") or {}
            if sellada.get("operacion") == OPERACION and sellada.get("contenido") == contenido:
                return True
    return Rechazo(e.IDENTIDAD_REUTILIZADA)


def meses_afectados(fin: dt.date, foto: list[dict]) -> list[dt.date]:
    """El mes del fin real y los de TODAS las previsiones de la regla desde ese mes (G-06-h; AJ-T5-V2-02)."""
    mes_fin = _primero(fin)
    return sorted({mes_fin} | {_primero(p["fecha_objetivo"]) for p in foto if p["fecha_objetivo"] >= mes_fin})


def _clave_conjunto(foto: list[dict], mes_fin: dt.date) -> list[tuple]:
    return [(p["id"], p["fecha_objetivo"], p["estado"], p["recalculo_automatico"], p["hechos_activos"])
            for p in foto if p["fecha_objetivo"] >= mes_fin]


# ------------------------------------------------------------------ W6
def terminar(sesion: SesionMotor, contexto: ContextoOperacion, *, contrato_id: uuid.UUID, intencion_id: uuid.UUID,
             datos: DatosTerminacion, reloj: Reloj = reloj_sistema) -> ResultadoTerminacion | Rechazo:
    try:
        with sesion.conexion.transaction():                  # savepoint de comando: todo o nada
            r = _terminar_contrato(sesion, contexto, contrato_id=contrato_id, intencion_id=intencion_id, datos=datos,
                          reloj=reloj)
            if isinstance(r, Rechazo):
                raise _Abortar(r)
            return r
    except _Abortar as abortado:
        return abortado.rechazo


def _terminar_contrato(sesion: SesionMotor, contexto: ContextoOperacion, *, contrato_id: uuid.UUID, intencion_id: uuid.UUID,
              datos: DatosTerminacion, reloj: Reloj) -> ResultadoTerminacion | Rechazo:
    if not datos.motivo or not datos.motivo.strip():
        return Rechazo(e.MOTIVO_AUSENTE)
    if datos.confirmada is not True:
        return Rechazo(e.CONFIRMACION_REQUERIDA)                                # REN A10c
    fin = datos.fecha_fin_real
    contenido = contenido_canonico(datos)

    # 1. contrato FOR UPDATE (AJ-1) y replay por intencion bajo ese lock.
    if not repo_alq.bloquear_contrato_fu(sesion, contrato_id):
        return Rechazo(e.AGREGADO_NO_ENCONTRADO)
    c = repo_con.contrato(sesion, contrato_id)
    previo = _replay(sesion, intencion_id, contrato_id, contenido)
    if previo is True:
        return ResultadoTerminacion(contrato_id=contrato_id, regla_id=c["regla_renta_id"], fecha_fin_real=fin,
                                    idempotente=True)
    if isinstance(previo, Rechazo):
        return previo
    regla_id = c["regla_renta_id"]
    if regla_id is None or c["estado_documental"] != "FORMALIZADO" or c["fecha_fin_real"] is not None:
        return Rechazo(e.CONTRATO_NO_VIGENTE)
    if fin > hoy_owner(sesion, reloj):
        return Rechazo(e.FIN_REAL_FUTURO)
    if c["fecha_inicio"] is not None and fin < c["fecha_inicio"]:
        return Rechazo(e.ENTRADA_INVALIDA)
    mes_fin = _primero(fin)

    # 2. advisory CIERRES y, DESPUES, enumeracion y comprobacion de periodos (T-3).
    periodos.exigir_read_committed(sesion)
    periodos.tomar_advisory_cierres(sesion)
    foto = repo_alq.foto_previsiones(sesion, regla_id)
    meses = meses_afectados(fin, foto)
    cerrados = periodos.meses_cerrados(sesion, meses)
    if cerrados:
        return Rechazo(e.CONTRATO_PERIODO_CERRADO, {"meses": [m.isoformat() for m in cerrados]})

    # 3. regla FOR UPDATE y revalidacion integra del conjunto bajo los locks.
    rv_regla = repo_alq.bloquear_regla_fu(sesion, regla_id)
    if rv_regla is None:
        return Rechazo(e.AGREGADO_NO_ENCONTRADO)
    foto2 = repo_alq.foto_previsiones(sesion, regla_id)
    if _clave_conjunto(foto2, mes_fin) != _clave_conjunto(foto, mes_fin):
        raise ConjuntoCambiado()                                               # reintento completo (40001)
    foto = foto2

    # 4. precondiciones (T-1, T-5, version futura, T-2).
    posteriores = [p for p in foto if p["fecha_objetivo"] > mes_fin]
    if any(p["hechos_activos"] > 0 for p in posteriores):
        return Rechazo(e.TERMINACION_CON_COBROS_POSTERIORES)                   # T-1
    if any(p["estado"] == ABIERTA and not p["recalculo_automatico"] for p in posteriores):
        return Rechazo(e.TERMINACION_MES_CONGELADO)                            # T-5 (A1-01 caso A)
    versiones = repo_alq.versiones_de_regla(sesion, regla_id)
    if any(v["vigente_desde"] > fin for v in versiones):
        return Rechazo(e.TERMINACION_CON_VERSION_FUTURA)
    vigente = next((v for v in versiones if v["vigente_desde"] <= fin
                    and (v["vigente_hasta"] is None or v["vigente_hasta"] >= fin)), None)
    if vigente is None:
        return Rechazo(e.CONTRATO_NO_VIGENTE)
    renta = D(vigente["importe_fijo"]).quantize(CENTIMO)
    if fin.day == 15:
        esperado = (renta / 2).quantize(D("0.0001"))
        if esperado != esperado.quantize(CENTIMO):
            return Rechazo(e.MEDIO_MES_SIN_PROPUESTA)
        esperado = esperado.quantize(CENTIMO)
    else:
        esperado = renta                                                       # fin de mes u otro dia: completo (R-06b)
    del_mes = [p for p in foto if _primero(p["fecha_objetivo"]) == mes_fin and p["estado"] not in (CANCELADA, OMITIDA)]
    congeladas_mes = [p for p in del_mes if not p["recalculo_automatico"]]
    if congeladas_mes and sum(D(p["importe"]) for p in del_mes).quantize(CENTIMO) != esperado:
        return Rechazo(e.TERMINACION_MES_CONGELADO)                            # T-2
    reglas, previsiones = ReglasService(UnidadDeTrabajoAdscrita(sesion)), PrevisionesService(
        UnidadDeTrabajoAdscrita(sesion))

    # 5. cerrar_vigencia (E1); T-4: sus errores suben tal cual.
    r = reglas.cerrar_vigencia(contexto, regla_id=regla_id, version_id=vigente["id"], vigente_hasta=fin,
                               regla_row_version_esperada=rv_regla, motivo=f"Terminacion del contrato: {datos.motivo}")
    rv_regla = r.regla_row_version

    # 6. ajuste del ultimo mes, solo si NO esta congelado.
    canonica = next((p for p in del_mes if p["recalculo_automatico"]), None)
    if canonica is not None and not congeladas_mes and D(canonica["importe"]).quantize(CENTIMO) != esperado:
        ex = repo_alq.excepcion_de(sesion, regla_id, mes_fin)
        if ex is None:
            r = reglas.registrar_excepcion(contexto, regla_id=regla_id, regla_row_version_esperada=rv_regla,
                                           excepcion=DatosExcepcion(excepcion_id=identidad(intencion_id, f"excepcion|{mes_fin}"),
                                                                    fecha_objetivo=mes_fin, importe_override=esperado,
                                                                    motivo="Terminacion: ultimo mes (R-06b)"))
        else:
            r = reglas.corregir_excepcion(contexto, regla_id=regla_id, regla_row_version_esperada=rv_regla,
                                          excepcion_id=ex["id"], cambios={"importe_override": esperado},
                                          motivo="Terminacion: ultimo mes (R-06b)")
        rv_regla = r.regla_row_version

    # 7. foto previa de TODO el universo y recalcular_futuras desde el mes del fin real.
    antes = {p["id"]: p for p in repo_alq.foto_previsiones(sesion, regla_id)}
    res = previsiones.recalcular_futuras(contexto, regla_id=regla_id, desde_fecha=mes_fin,
                                         motivo=f"Terminacion del contrato: {datos.motivo}")

    # 8. examen del resultado frente a la foto previa (A2-05 pasos 8-9).
    cancelables = {p["id"] for p in antes.values() if p["fecha_objetivo"] > mes_fin and p["estado"] == ABIERTA
                   and p["recalculo_automatico"] and p["hechos_activos"] == 0}
    if res.requieren_revision:
        if any(antes.get(i, {}).get("hechos_activos", 0) > 0 for i in res.requieren_revision):
            return Rechazo(e.TERMINACION_CON_COBROS_POSTERIORES)
        return Rechazo(e.TERMINACION_NO_CLASIFICABLE)
    if any(antes.get(i, {}).get("fecha_objetivo", mes_fin) > mes_fin for i in res.congeladas_respetadas):
        return Rechazo(e.TERMINACION_MES_CONGELADO)
    if not set(res.canceladas_fuera_de_segmento) <= cancelables:
        return Rechazo(e.TERMINACION_NO_CLASIFICABLE)
    despues = {p["id"]: p for p in repo_alq.foto_previsiones(sesion, regla_id)}
    if any(p["estado"] == ABIERTA and p["fecha_objetivo"] > mes_fin for p in despues.values()):
        return Rechazo(e.TERMINACION_NO_CLASIFICABLE)
    if canonica is not None and not congeladas_mes and D(despues[canonica["id"]]["importe"]).quantize(CENTIMO) != esperado:
        return Rechazo(e.TERMINACION_NO_CLASIFICABLE)

    # 9. fecha de fin real del contrato, version del agregado y auditoria de la raiz.
    foto_antes = repo_con.snapshot_contrato(sesion, contrato_id)
    repo_con.actualizar_contrato(sesion, contrato_id, {"fecha_fin_real": fin})
    repo_con.subir_version(sesion, contrato_id)
    base_con.auditar(sesion, contrato_id, operacion=OPERACION, motivo=MOTIVO, antes=foto_antes,
                     despues=repo_con.snapshot_contrato(sesion, contrato_id), contenido=contenido,
                     motivo_usuario=datos.motivo.strip(), extra={"regla_id": str(regla_id)})
    return ResultadoTerminacion(contrato_id=contrato_id, regla_id=regla_id, fecha_fin_real=fin,
                                canceladas=tuple(sorted(res.canceladas_fuera_de_segmento, key=str)),
                                modificadas=(contrato_id, regla_id))
