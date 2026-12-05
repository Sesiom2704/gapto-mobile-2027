# ============================================================
# GAPTO MOBILE 2027
# Fichero: prorroga.py
# Ruta: backend/app/alquileres/prorroga.py
# Descripcion: W5 · Prorroga de un contrato con renta (contrato F06-04 E2 §5 W5; T5 op 6 (a); paquete RN v1.1 §3 fila
#   W5 con la ENMIENDA NOMINAL de RN-02 de INSTRUCCION_F06-04_M2_W5_ENMIENDA_RN02 (b43fa0c7…) y
#   DICTAMEN_T4C_G8_Y_M2_W5 AJ-4/AJ-5; adenda A2 r1 A2-03 (complementaria, RN-02b); DICTAMEN_M2_LOCK_PERIODO AJ-1).
#   API DE INTEGRACION, ruta NO expuesta. UNA UdT (la de la ruta) y, dentro, un savepoint de comando (todo o nada):
#     1. contrato FOR UPDATE (AJ-1); replay por intencion bajo ese lock; validaciones (FORMALIZADO, con renta, sin fin
#        real, nuevo ultimo dia posterior y fin de mes -R-06b, O-REN-12b-);
#     2. READ COMMITTED + advisory CIERRES por owner y, DESPUES, enumeracion de los meses afectados (el del antiguo
#        ultimo medio mes, los del tramo nuevo y los de TODAS las previsiones de la regla desde el antiguo ultimo mes)
#        y comprobacion de cierres -> CONTRATO_PERIODO_CERRADO (G-06-g..i2);
#     3. regla FOR UPDATE y revalidacion integra del conjunto bajo el lock (ConjuntoCambiado: reintento completo);
#     4. clasificacion del antiguo ultimo mes (solo si el antiguo ultimo dia es el 15):
#        - NO CONGELADO (AJ-4: materializado, ABIERTA, recalculo automatico, sin hechos ni vinculos): el universo REAL
#          de previsiones desde el inicio de ese mes es exactamente {objetivo}; se RETIRA PRIMERO su excepcion
#          (corregir_excepcion, importe_override -> NULL) y DESPUES recalcular_futuras con ese limite EXACTO; el
#          resultado tiene que ser exactamente «objetivo regobernada» y su importe la renta completa, con la misma
#          identidad fisica (id) y logica (regla, fecha objetivo);
#        - CONGELADO (con hechos o REALIZADA sin recalculo): no se toca y se crea la complementaria por LO QUE FALTA
#          = renta mensual - importe de la original congelada (decision 05c §3, AJ-M2C-02; sustituye a «renta/2» de
#          R-18 solo en este calculo de W5; con la mitad exacta coincide); si la original >= renta, NO hay
#          complementaria (materializar_complementaria, A2-03); la original y su excepcion se conservan;
#        - cualquier otro estado (CANCELADA, OMITIDA, vinculos inactivos con recalculo, alcance adicional, ambiguo):
#          PRORROGA_NO_CLASIFICABLE y ROLLBACK de toda la UdT;
#     5. generar_calendario del tramo nuevo (mes siguiente al antiguo ultimo mes .. nuevo ultimo dia), uuid5 por
#        intencion; verificacion: una ocurrencia ABIERTA de renta completa por mes nuevo;
#     6. contratos.fecha_fin_prevista, version del agregado y auditoria con la intencion sellada;
#     7. verificacion final frente a la foto previa: las demas previsiones preexistentes (congeladas incluidas)
#        intactas (id, estado, importe, recalculo, row_version).
#   Nuevo ultimo dia el 15: su medio mes exigiria una excepcion nueva, que la matriz RN-02 de W5 no autoriza
#   (registrar_excepcion no esta en la fila W5) -> PRORROGA_FIN_15_NO_ADMITIDO, 0 filas (decision 05b: comportamiento
#   definitivo del producto; AJ-M2C-05).
#   Matriz RN-02 (test_230): generar_calendario, corregir_excepcion, materializar_complementaria y (enmienda W5)
#   recalcular_futuras. Excluidos: crear_version, cerrar_vigencia.
#   REPLAY (M2-R1, AJ-M2C-01): se separan (A) la intencion del usuario (nueva_fecha_fin tal cual, None = omitida o
#   null; motivo), (B) la resolucion inicial del default y (C) el resultado durable. La auditoria de la operacion
#   original sella, ademas del contenido canonico (fecha RESUELTA + motivo, sin cambios: la equivalencia de intenciones
#   es la misma), el fin previsto ANTERIOR (`fin_anterior`) y el resultado (`resultado`). En un replay el default se
#   resuelve sobre ese fin sellado, NUNCA sobre el contrato actual (que puede haber evolucionado), y se devuelve el
#   resultado sellado. El replay va antes de las validaciones de vigencia: una evolucion legitima posterior (otra
#   prorroga, una terminacion) no impide recuperar una operacion ya confirmada. Sin DDL.
# Version: 0.4.0 (F06-04a M2-R1, mandato be1f2f4e…; AJ-M2C-05): codigo PRORROGA_FIN_15_NO_ADMITIDO.
#   0.3.0 (F06-04a M2-R1, mandato be1f2f4e…; decision 05c §3): complementaria = renta - original congelada;
#   ninguna si la original >= renta (AJ-M2C-02).
#   0.2.0 (F06-04a M2-R1, mandato be1f2f4e…; decision 05c): replay con el default resuelto sobre el fin
#   anterior sellado y resultado durable (AJ-M2C-01).
#   0.1.0 (F06-04a M2 W5, mandato 56f7f138…; INSTRUCCION_F06-04_M2_W5_ENMIENDA_RN02 b43fa0c7…)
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
from app.contratos import base as base_con
from app.contratos import repositorio as repo_con
from app.core.contexto import ContextoOperacion
from app.core.unidad_adscrita import UnidadDeTrabajoAdscrita
from app.core.unidad_trabajo import SesionMotor
from app.propiedades import repositorio as repo_prop
from app.services.previsiones_service import ConjuntoCambiado, PrevisionesService
from app.services.reglas_service import ReglasService

D = decimal.Decimal
CENTIMO = D("0.01")
OPERACION = "PRORROGA_RENTA"
MOTIVO = "F06-04a W5 PRORROGA_RENTA"
#: Espacio de nombres FIJO de las identidades deterministas de W5 (no cambia nunca).
NS_W5 = uuid.UUID("2d7b9e14-6c3a-5f0d-8e21-5a4c3b2d1e0f")
ABIERTA, CANCELADA, OMITIDA, REALIZADA = "ABIERTA", "CANCELADA", "OMITIDA", "REALIZADA"
NO_CONGELADO, CONGELADO, SIN_MEDIO_MES = "NO_CONGELADO", "CONGELADO", "SIN_MEDIO_MES"


@dataclass(frozen=True)
class DatosProrroga:
    nueva_fecha_fin: dt.date | None = None       # None: un ano despues del ultimo dia previsto (T5 op 6; REN A12)
    motivo: str | None = None


@dataclass(frozen=True)
class Rechazo:
    codigo: str
    detalle: dict[str, Any] | None = None


@dataclass(frozen=True)
class ResultadoProrroga:
    contrato_id: uuid.UUID
    regla_id: uuid.UUID
    fecha_fin_prevista: dt.date
    rama: str = SIN_MEDIO_MES
    completada: uuid.UUID | None = None          # NO_CONGELADO: la prevision del antiguo ultimo mes (misma id)
    complementaria: uuid.UUID | None = None      # CONGELADO
    nuevas: tuple[uuid.UUID, ...] = ()
    idempotente: bool = False
    modificadas: tuple[uuid.UUID, ...] = field(default_factory=tuple)


class _Abortar(Exception):
    def __init__(self, rechazo: Rechazo) -> None:
        super().__init__(rechazo.codigo)
        self.rechazo = rechazo


def identidad(intencion_id: uuid.UUID, clave: str) -> uuid.UUID:
    return uuid.uuid5(NS_W5, f"{intencion_id}|{clave}")


def _primero(f: dt.date) -> dt.date:
    return f.replace(day=1)


def _siguiente(mes: dt.date) -> dt.date:
    return (mes.replace(day=28) + dt.timedelta(days=4)).replace(day=1)


def _fin_de_mes(f: dt.date) -> dt.date:
    return f.replace(day=calendar.monthrange(f.year, f.month)[1])


def _meses(desde: dt.date, hasta: dt.date) -> list[dt.date]:
    salida, f = [], _primero(desde)
    while f <= hasta:
        salida.append(f)
        f = _siguiente(f)
    return salida


def un_ano_despues(fin: dt.date) -> dt.date:
    """Ultimo dia previsto + 1 ano conservando su semantica: fin de mes -> fin de mes; 15 -> 15."""
    base = dt.date(fin.year + 1, fin.month, 1)
    return _fin_de_mes(base) if fin == _fin_de_mes(fin) else base.replace(day=fin.day)


def contenido_canonico(datos: DatosProrroga, nuevo_fin: dt.date) -> dict[str, Any]:
    return {"nueva_fecha_fin": nuevo_fin.isoformat(), "motivo": (datos.motivo or "").strip()}


def _uuid(valor: Any) -> uuid.UUID | None:
    return uuid.UUID(valor) if valor else None


def _replay(sesion: SesionMotor, intencion_id: uuid.UUID, contrato_id: uuid.UUID, contrato: dict[str, Any],
            datos: DatosProrroga) -> ResultadoProrroga | Rechazo | None:
    """None: la intencion no tiene operacion confirmada. Si la tiene: su resultado durable o IDENTIDAD_REUTILIZADA."""
    auditadas = repo_prop.auditorias_de_intencion(sesion, intencion_id)
    if not auditadas:
        return None
    for a in auditadas:
        if a["tabla"] != base_con.TABLA or a["registro_id"] != contrato_id:
            continue
        sellada = (json.loads(a["despues"]) or {}).get("intencion") or {}
        if sellada.get("operacion") != OPERACION:
            continue
        # (B) el default se resuelve sobre el fin previsto ANTERIOR sellado; sellos sin el (anteriores a M2-R1): el
        # actual, que es el comportamiento de 0.1.0.
        base = sellada.get("fin_anterior")
        fin_ref = dt.date.fromisoformat(base) if base else contrato["fecha_fin_prevista"]
        if datos.nueva_fecha_fin is None and fin_ref is None:
            continue
        resuelto = datos.nueva_fecha_fin or un_ano_despues(fin_ref)
        if sellada.get("contenido") != contenido_canonico(datos, resuelto):
            continue
        # (C) resultado durable sellado
        res = sellada.get("resultado") or {}
        return ResultadoProrroga(
            contrato_id=contrato_id, regla_id=_uuid(sellada.get("regla_id")) or contrato["regla_renta_id"],
            fecha_fin_prevista=resuelto, rama=sellada.get("rama", SIN_MEDIO_MES),
            completada=_uuid(res.get("completada")), complementaria=_uuid(res.get("complementaria")),
            nuevas=tuple(uuid.UUID(x) for x in res.get("nuevas", ())), idempotente=True,
            modificadas=(contrato_id, _uuid(sellada.get("regla_id")) or contrato["regla_renta_id"]))
    return Rechazo(e.IDENTIDAD_REUTILIZADA)


def _huella(p: dict) -> tuple:
    return (p["id"], p["fecha_objetivo"], p["estado"], p["recalculo_automatico"], D(p["importe"]), p["row_version"],
            p["hechos_activos"])


def clasificar_ultimo_mes(del_mes: list[dict], vinculos: int) -> str | None:
    """AJ-4. `del_mes`: TODAS las previsiones de la regla en el antiguo ultimo mes. None = no clasificable."""
    if len(del_mes) != 1:
        return None
    p = del_mes[0]
    if p["estado"] == ABIERTA and p["recalculo_automatico"] and p["hechos_activos"] == 0 and vinculos == 0:
        return NO_CONGELADO
    if p["estado"] in (ABIERTA, REALIZADA) and not p["recalculo_automatico"] and p["hechos_activos"] > 0:
        return CONGELADO
    return None


# ------------------------------------------------------------------ W5
def prorrogar(sesion: SesionMotor, contexto: ContextoOperacion, *, contrato_id: uuid.UUID, intencion_id: uuid.UUID,
              datos: DatosProrroga) -> ResultadoProrroga | Rechazo:
    try:
        with sesion.conexion.transaction():                  # savepoint de comando: todo o nada
            r = _prorrogar_contrato(sesion, contexto, contrato_id=contrato_id, intencion_id=intencion_id, datos=datos)
            if isinstance(r, Rechazo):
                raise _Abortar(r)
            return r
    except _Abortar as abortado:
        return abortado.rechazo


def _prorrogar_contrato(sesion: SesionMotor, contexto: ContextoOperacion, *, contrato_id: uuid.UUID,
                        intencion_id: uuid.UUID, datos: DatosProrroga) -> ResultadoProrroga | Rechazo:
    if not datos.motivo or not datos.motivo.strip():
        return Rechazo(e.MOTIVO_AUSENTE)

    # 1. contrato FOR UPDATE (AJ-1), replay por intencion bajo ese lock y validaciones.
    if not repo_alq.bloquear_contrato_fu(sesion, contrato_id):
        return Rechazo(e.AGREGADO_NO_ENCONTRADO)
    c = repo_con.contrato(sesion, contrato_id)
    # Replay ANTES de las validaciones de vigencia (M2-R1, AJ-M2C-01): resultado durable de la operacion confirmada.
    previo = _replay(sesion, intencion_id, contrato_id, c, datos)
    if previo is not None:
        return previo
    fin: dt.date | None = c["fecha_fin_prevista"]
    regla_id = c["regla_renta_id"]
    if regla_id is None or c["estado_documental"] != "FORMALIZADO" or c["fecha_fin_real"] is not None or fin is None:
        return Rechazo(e.CONTRATO_NO_VIGENTE)
    nuevo_fin = datos.nueva_fecha_fin or un_ano_despues(fin)
    contenido = contenido_canonico(datos, nuevo_fin)
    if not (nuevo_fin == _fin_de_mes(nuevo_fin) or nuevo_fin.day == 15):
        return Rechazo(e.FIN_PREVISTO_NO_ADMITIDO)                              # R-06b; O-REN-12b
    if _primero(nuevo_fin) <= _primero(fin):
        return Rechazo(e.PRORROGA_FIN_NO_POSTERIOR)
    if nuevo_fin.day == 15:
        return Rechazo(e.PRORROGA_FIN_15_NO_ADMITIDO)                           # 05b / AJ-M2C-05 (D-M2-W5-01)
    mes_antiguo = _primero(fin)
    medio_mes = fin.day == 15
    tramo = _meses(_siguiente(mes_antiguo), nuevo_fin)

    # 2. advisory CIERRES y, DESPUES, enumeracion y comprobacion de periodos.
    periodos.exigir_read_committed(sesion)
    periodos.tomar_advisory_cierres(sesion)
    foto = repo_alq.foto_previsiones(sesion, regla_id)
    meses = sorted(set(tramo) | ({mes_antiguo} if medio_mes else set())
                   | {_primero(p["fecha_objetivo"]) for p in foto if p["fecha_objetivo"] >= mes_antiguo})
    cerrados = periodos.meses_cerrados(sesion, meses)
    if cerrados:
        return Rechazo(e.CONTRATO_PERIODO_CERRADO, {"meses": [m.isoformat() for m in cerrados]})

    # 3. regla FOR UPDATE y revalidacion integra del conjunto bajo los locks.
    rv_regla = repo_alq.bloquear_regla_fu(sesion, regla_id)
    if rv_regla is None:
        return Rechazo(e.AGREGADO_NO_ENCONTRADO)
    foto2 = repo_alq.foto_previsiones(sesion, regla_id)
    if [_huella(p) for p in foto2] != [_huella(p) for p in foto]:
        raise ConjuntoCambiado()                                               # reintento completo (40001)
    antes = {p["id"]: p for p in foto2}
    versiones = repo_alq.versiones_de_regla(sesion, regla_id)
    if not versiones or versiones[-1]["vigente_hasta"] is not None:
        return Rechazo(e.CONTRATO_NO_VIGENTE)                                  # vigencia cerrada: no hay prorroga
    renta = D(versiones[-1]["importe_fijo"]).quantize(CENTIMO)

    # 4. universo REAL desde el inicio del antiguo ultimo mes y clasificacion (AJ-4).
    universo = [p for p in foto2 if p["fecha_objetivo"] >= mes_antiguo]
    if any(p["fecha_objetivo"] > fin for p in universo):
        return Rechazo(e.PRORROGA_NO_CLASIFICABLE, {"motivo": "previsiones posteriores al ultimo dia previsto"})
    rama, objetivo, complementaria = SIN_MEDIO_MES, None, None
    reglas, previsiones = ReglasService(UnidadDeTrabajoAdscrita(sesion)), PrevisionesService(
        UnidadDeTrabajoAdscrita(sesion))
    if medio_mes:
        objetivo = universo[0] if len(universo) == 1 else None
        rama = clasificar_ultimo_mes(universo, repo_alq.vinculos_de_prevision(sesion, objetivo["id"])
                                     if objetivo is not None else 0)
        if rama is None:
            return Rechazo(e.PRORROGA_NO_CLASIFICABLE, {"motivo": "antiguo ultimo mes ambiguo o alcance adicional"})
        if rama == NO_CONGELADO:
            ex = repo_alq.excepcion_de(sesion, regla_id, mes_antiguo)
            if ex is None or ex["omitida"] or ex["importe_override"] is None:
                return Rechazo(e.PRORROGA_NO_CLASIFICABLE, {"motivo": "sin excepcion de medio mes que retirar"})
            # 4a. PRIMERO se retira la excepcion del medio mes...
            r = reglas.corregir_excepcion(contexto, regla_id=regla_id, regla_row_version_esperada=rv_regla,
                                          excepcion_id=ex["id"], cambios={"importe_override": None},
                                          motivo="Prorroga: el antiguo ultimo mes queda completo (T5 op 6 a)")
            rv_regla = r.regla_row_version
            # 4b. ...y DESPUES se recalcula con el limite EXACTO del antiguo ultimo mes.
            res = previsiones.recalcular_futuras(contexto, regla_id=regla_id, desde_fecha=mes_antiguo,
                                                 motivo=f"Prorroga del contrato: {datos.motivo}")
            tocadas = (set(res.regobernadas) | set(res.congeladas_respetadas) | set(res.canceladas_fuera_de_segmento)
                       | set(res.requieren_revision))
            if tocadas != {objetivo["id"]} or tuple(res.regobernadas) != (objetivo["id"],):
                return Rechazo(e.PRORROGA_NO_CLASIFICABLE, {"motivo": "el recalculo alcanzo otro conjunto"})
            tras = {p["id"]: p for p in repo_alq.foto_previsiones(sesion, regla_id)}
            t = tras.get(objetivo["id"])
            if (t is None or t["estado"] != ABIERTA or t["fecha_objetivo"] != mes_antiguo
                    or D(t["importe"]).quantize(CENTIMO) != renta):
                return Rechazo(e.PRORROGA_NO_CLASIFICABLE, {"motivo": "el antiguo ultimo mes no quedo completo"})
        else:
            # Decision 05c §3 (AJ-M2C-02 / D-M2-B7-01, opcion A): lo que falta = renta mensual - importe de la
            # prevision original CONGELADA (medio mes editable, R-03). Resta exacta en centimos. Si la original ya
            # cubre la renta (>=), NO hay complementaria (ni de cero ni negativa) y la original no se toca.
            falta = (renta - D(objetivo["importe"])).quantize(CENTIMO)
            if falta > 0:
                complementaria = previsiones.materializar_complementaria(
                    contexto, regla_id=regla_id, fecha_objetivo=mes_antiguo, importe=falta).prevision_id

    # 5. tramo nuevo.
    uuids = {f: identidad(intencion_id, f"prevision|{f}") for f in tramo}
    previsiones.generar_calendario(contexto, regla_id=regla_id, uuids_por_objetivo=uuids, hasta_fecha=nuevo_fin,
                                   desde_fecha=tramo[0])

    # 7 (antes de escribir el contrato). Verificacion final frente a la foto previa.
    despues = repo_alq.foto_previsiones(sesion, regla_id)
    por_id = {p["id"]: p for p in despues}
    for pid, p in antes.items():
        if objetivo is not None and rama == NO_CONGELADO and pid == objetivo["id"]:
            continue
        if pid not in por_id or _huella(por_id[pid]) != _huella(p):
            return Rechazo(e.PRORROGA_NO_CLASIFICABLE, {"motivo": "una prevision preexistente cambio"})
    nuevas = [p for p in despues if p["id"] not in antes and p["id"] != complementaria]
    if sorted((p["fecha_objetivo"], p["id"], p["estado"], D(p["importe"]).quantize(CENTIMO)) for p in nuevas) != \
            sorted((f, uuids[f], ABIERTA, renta) for f in tramo):
        return Rechazo(e.PRORROGA_NO_CLASIFICABLE, {"motivo": "el tramo nuevo no cuadra"})
    activas_mes = [p for p in despues if p["fecha_objetivo"] == mes_antiguo and p["estado"] not in (CANCELADA, OMITIDA)]
    if medio_mes and rama == NO_CONGELADO and len(activas_mes) != 1:
        return Rechazo(e.PRORROGA_NO_CLASIFICABLE, {"motivo": "mas de una ocurrencia activa"})

    # 6. ultimo dia previsto, version del agregado y auditoria de la raiz.
    foto_antes = repo_con.snapshot_contrato(sesion, contrato_id)
    repo_con.actualizar_contrato(sesion, contrato_id, {"fecha_fin_prevista": nuevo_fin})
    repo_con.subir_version(sesion, contrato_id)
    base_con.auditar(sesion, contrato_id, operacion=OPERACION, motivo=MOTIVO, antes=foto_antes,
                     despues=repo_con.snapshot_contrato(sesion, contrato_id), contenido=contenido,
                     motivo_usuario=datos.motivo.strip(),
                     extra={"regla_id": str(regla_id), "rama": rama, "fin_anterior": fin.isoformat(),
                            "resultado": {"completada": str(objetivo["id"]) if rama == NO_CONGELADO else None,
                                          "complementaria": str(complementaria) if complementaria else None,
                                          "nuevas": [str(uuids[f]) for f in tramo]}})
    return ResultadoProrroga(contrato_id=contrato_id, regla_id=regla_id, fecha_fin_prevista=nuevo_fin, rama=rama,
                             completada=objetivo["id"] if rama == NO_CONGELADO else None,
                             complementaria=complementaria, nuevas=tuple(uuids[f] for f in tramo),
                             modificadas=(contrato_id, regla_id))
