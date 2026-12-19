# ============================================================
# GAPTO MOBILE 2027
# Fichero: revision.py
# Ruta: backend/app/alquileres/revision.py
# Descripcion: 04b · Revision anual de la renta (contrato tanda A v0.2.2 §A1.1-§A1.3; E2 §2.2, §5 «04b» y §7 04b;
#   N1A §3.5 en lo que no sustituye AD2 §1-§3; dictamen consulta 5 §2.3 IPC-01..11). API DE INTEGRACION, SIN RUTA:
#   la exposicion de W8-W10 sigue bloqueada (R19, C-07; contrato §A1.4.6). Requiere la migration 0357 (decision 10e:
#   solo en local).
#   Nombres del contrato de la tanda A (manda sobre la numeracion de E2): W8 «Aplicar revision» (simple o agrupada
#   con tope), W9 «No aplicar este año», W10 «Rectificar una NO_APLICADA». L3 «Toca revisar» es DERIVADO (lectura).
#   UNA UdT (la del llamador) y, dentro, un savepoint de comando (todo o nada, O-REN-25h), en este orden (R-A1-05,
#   protocolo AJ-1 de W6; sin aristas nuevas):
#     1. contrato(s) FOR UPDATE por UUID ascendente (en un grupo con tope, los dos; el grupo se relee bajo los locks:
#        si cambio, TOPE_CAMBIADO) y replay por intencion bajo ese lock (IPC-11: devuelve lo persistido, sin
#        reinterpretar la fecha efectiva);
#     2. READ COMMITTED + advisory CIERRES por owner y, DESPUES, eleccion de la fecha efectiva
#        max(rige_desde contractual, primer mes sin cerrar) y comprobacion de cierres del horizonte (R-A1-02 a, b);
#     3. regla(s) FOR UPDATE por UUID ascendente y foto de previsiones;
#     4. revalidaciones de R-A1-02 bajo los locks (c-g) y precondiciones propias (R-A1-03) — no se confia en el
#        EXCLUDE;
#     5. W8 con indice > 0: crear_version cerrando la vigente en rige_desde - 1 (pertenencia version -> regla de renta
#        en servicio, O-A21: E0-05 es NO) -> confirmacion de medios meses acordados (AD2 §3) -> recalcular_futuras
#        -> examen frente a la foto previa (R-A1-04; cualquier desenlace no previsto: REVISION_NO_RECALCULABLE);
#        con indice <= 0 (cualquier indice, D-REN-09 / DIS-1a): NO_APLICADA con propuesta conservada, 0 versiones;
#     6. filas de renta_revisiones (identidad uuid5 por intencion) y auditoria de la raiz con la intencion sellada.
#   La fecha CONTRACTUAL (rige_desde_contractual(aviso, aniversario), N1A §3.5.1) y la EFECTIVA (columna rige_desde)
#   se distinguen en la respuesta; la contractual se reconstruye siempre de aviso y aniversario (sin columna nueva).
#   Matriz RN-03 (test_230): crear_version, recalcular_futuras y corregir_excepcion.
#   Este modulo nunca se importa desde app.contratos (test_299).
# Version: 0.1.0 (F06 0912L A1; mandato 7c343d8b…; contrato 3d743f22…)
# Version: 0.2.0 (F06 1217r2 INTEG2; 17e-1 T-L3-A y T-L3-B, 17r-2): L3 `tareas_de_revision`: la terminacion registrada no oculta la tarea mientras el aniversario caiga en la vigencia; fin previsto anterior al dia previo al aniversario, sin tarea; existencia segun la clausula vigente en el aniversario.
# Version: 0.3.0 (F06 1219 L3-08; T-P2-01, R-C53-11): consumidor agregado de L3 `tareas_de_revision_agregadas`: una sola tarea visible por (grupo, aniversario) consultando desde uno, varios o todos los contratos; solo lectura.
# ============================================================

from __future__ import annotations

import calendar
import dataclasses
import datetime as dt
import decimal
import json
import uuid
from dataclasses import dataclass, field
from collections.abc import Iterable
from typing import Any

from app.alquileres import errores as e
from app.alquileres import periodos
from app.alquileres import repositorio as repo_alq
from app.comun.fecha_funcional import Reloj, hoy_owner, reloj_sistema
from app.contratos import base as base_con
from app.contratos import repositorio as repo_con
from app.core.contexto import ContextoOperacion
from app.core.modelos_prevision import Cadencia, DatosVersionRegla
from app.core.unidad_adscrita import UnidadDeTrabajoAdscrita
from app.core.unidad_trabajo import SesionMotor
from app.propiedades import repositorio as repo_prop
from app.services.previsiones_service import PrevisionesService
from app.services.reglas_service import ReglasService

D = decimal.Decimal
CENTIMO, EURO = D("0.01"), D("1")
MAX_14_2 = D("999999999999.99")                      # AD2 §1.5: numeric(14,2)
OP_APLICAR, OP_NO_APLICAR, OP_RECTIFICAR = "REVISION_RENTA_APLICAR", "REVISION_RENTA_NO_APLICAR", \
    "REVISION_RENTA_RECTIFICAR"
MOTIVO_AUDITORIA = "F06-04b revision de la renta"
MOTIVO_INDICE_NO_POSITIVO = "Índice igual o menor que 0: la renta se mantiene (D-REN-09)"
#: Espacio de nombres FIJO de las identidades deterministas de W8-W10 (no cambia nunca).
NS_REVISION = uuid.UUID("4b7d0357-9a1e-5c3f-8e2d-6f1a0b9c8d7e")
ABIERTA = "ABIERTA"
APLICADA, NO_APLICADA = "APLICADA", "NO_APLICADA"
INDICE, IMPORTE = "INDICE", "IMPORTE"
TOPADO, RECEPTOR = "TOPADO", "RECEPTOR"
TIPOS_CON_INDICE = ("IPC", "INDICE", "OTRO")
MESES_BUSQUEDA = 36                                 # plazo maximo para encontrar un mes abierto (R-A1-02)


# ------------------------------------------------------------------ entrada y salida
@dataclass(frozen=True)
class DatosRevision:
    """W8 (y W10 sobre una NO_APLICADA). `indice_porcentaje` en modo INDICE (con PORCENTAJE_FIJO, si viene, debe ser
    el de la clausula); `renta_aplicada` edita la propuesta (R5); en un grupo con tope `renta_aplicada_receptor`
    edita la del receptor. `medio_mes` confirma el importe de cada medio mes acordado del horizonte (AD2 §3)."""
    aniversario: dt.date
    fecha_aviso_inquilino: dt.date
    modo: str = INDICE
    indice_porcentaje: D | None = None
    indice_referencia: str | None = None
    renta_aplicada: D | None = None
    renta_aplicada_receptor: D | None = None
    medio_mes: tuple[tuple[dt.date, D], ...] = ()
    confirmada: bool = False
    motivo: str | None = None                        # obligatorio en W10


@dataclass(frozen=True)
class DatosNoAplicar:
    aniversario: dt.date
    motivo: str | None
    confirmada: bool = False


@dataclass(frozen=True)
class Rechazo:
    codigo: str
    detalle: dict[str, Any] | None = None


@dataclass(frozen=True)
class ResultadoRevision:
    contrato_id: uuid.UUID
    aniversario: dt.date
    decision: str
    revisiones: tuple[dict[str, Any], ...]
    rige_desde_contractual: dt.date | None = None
    rige_desde_efectivo: dt.date | None = None
    idempotente: bool = False
    versiones: tuple[uuid.UUID, ...] = field(default_factory=tuple)


class _AbortarRevision(Exception):
    """Lleva el Rechazo en args[0]; sin __init__ propio (el grafo de test_230 resuelve los dunder por nombre)."""


def identidad_revision(intencion_id: uuid.UUID, clave: str) -> uuid.UUID:
    return uuid.uuid5(NS_REVISION, f"{intencion_id}|{clave}")


# ------------------------------------------------------------------ calendario y aritmetica (puras)
def _primer_dia_rev(f: dt.date) -> dt.date:
    return f.replace(day=1)


def mas_meses(f: dt.date, n: int) -> dt.date:
    """Suma n meses de calendario con fin de mes: 31-ene + 1 mes = 28/29-feb (O-A26)."""
    total = f.year * 12 + (f.month - 1) + n
    anio, mes = divmod(total, 12)
    return dt.date(anio, mes + 1, min(f.day, calendar.monthrange(anio, mes + 1)[1]))


def _dia_1_no_anterior(f: dt.date) -> dt.date:
    return f if f.day == 1 else mas_meses(_primer_dia_rev(f), 1)


def rige_desde_contractual(aviso: dt.date, aniversario: dt.date) -> dt.date:
    """N1A §3.5.1: primer dia 1 >= aviso + 1 mes Y >= aniversario (O-REN-26: aviso 01-08 -> 01-09; O-REN-27: aviso
    10-08 -> 01-10)."""
    return _dia_1_no_anterior(max(mas_meses(aviso, 1), aniversario))


def calculo_individual(renta: D, indice: D) -> tuple[D, D]:
    """(exacta, propuesta): exacta = renta x (1 + i/100) sin redondeo intermedio; propuesta = floor al euro."""
    exacta = renta * (EURO + indice / D(100))
    return exacta, exacta.to_integral_value(rounding=decimal.ROUND_FLOOR).quantize(CENTIMO)


def calculo_grupo(renta_c: D, renta_r: D, indice: D, maximo: D) -> dict[str, D]:
    """N1A §3.5.3 / AD2 §1.3: el % se aplica a la vivienda completa; el topado no pasa del tope; el receptor recibe el
    resto del total. SAAV 2,4 %: 665 = 600 + 65; −0,8 %: 644 = 595 + 49."""
    factor = EURO + indice / D(100)
    total_anterior = renta_c + renta_r
    total_exacto = total_anterior * factor
    total_nuevo = total_exacto.to_integral_value(rounding=decimal.ROUND_FLOOR).quantize(CENTIMO)
    exacta_c, exacta_r = renta_c * factor, renta_r * factor
    nueva_c = min(maximo, exacta_c.to_integral_value(rounding=decimal.ROUND_FLOOR)).quantize(CENTIMO)
    return {"total_anterior": total_anterior, "total_exacto": total_exacto, "total_nuevo": total_nuevo,
            "exacta_c": exacta_c, "exacta_r": exacta_r, "propuesta_c": nueva_c, "propuesta_r": total_nuevo - nueva_c}


def aniversarios(clausula: dict[str, Any], inicio: dt.date | None, hasta: dt.date) -> list[dt.date]:
    """Aniversarios de revision de la clausula hasta `hasta` (desde fecha_primera_revision o inicio + periodicidad)."""
    periodo = clausula.get("periodicidad_meses") or 12
    primero = clausula.get("fecha_primera_revision") or (mas_meses(inicio, periodo) if inicio else None)
    if primero is None:
        return []
    salida, k = [], 0
    while True:
        a = mas_meses(primero, k * periodo)
        if a > hasta:
            return salida
        salida.append(a)
        k += 1


# ------------------------------------------------------------------ lecturas (SQL del modulo)
def _clausula(sesion: SesionMotor, contrato_id: uuid.UUID, fecha: dt.date) -> dict[str, Any] | None:
    with sesion.conexion.cursor() as cur:
        cur.execute(
            "SELECT id, tipo_revision, indice_referencia, periodicidad_meses, fecha_primera_revision, porcentaje_fijo "
            "  FROM gapto.contrato_revision_renta_versiones WHERE contrato_entidad_id = %s "
            "   AND (vigente_desde IS NULL OR vigente_desde <= %s) AND (vigente_hasta IS NULL OR vigente_hasta >= %s) "
            " ORDER BY vigente_desde DESC NULLS LAST LIMIT 1", (contrato_id, fecha, fecha))
        f = cur.fetchone()
    return None if f is None else dict(zip(("id", "tipo", "indice_referencia", "periodicidad_meses",
                                            "fecha_primera_revision", "porcentaje_fijo"), f))


def _topes(sesion: SesionMotor, contrato_id: uuid.UUID, fecha: dt.date) -> list[dict[str, Any]]:
    """Topes vigentes en `fecha` en los que el contrato es el topado o el receptor."""
    with sesion.conexion.cursor() as cur:
        cur.execute(
            "SELECT id, contrato_entidad_id, receptor_contrato_entidad_id, importe_maximo, vigente_desde, vigente_hasta "
            "  FROM gapto.contrato_topes_renta "
            " WHERE (contrato_entidad_id = %s OR receptor_contrato_entidad_id = %s) "
            "   AND vigente_desde <= %s AND (vigente_hasta IS NULL OR vigente_hasta >= %s) ORDER BY id",
            (contrato_id, contrato_id, fecha, fecha))
        return [dict(zip(("id", "topado", "receptor", "maximo", "desde", "hasta"), f)) for f in cur.fetchall()]


def _inquilino_principal(sesion: SesionMotor, contrato_id: uuid.UUID, fecha: dt.date) -> uuid.UUID | None:
    f = sesion.uno("SELECT actor_id FROM gapto.contrato_participantes WHERE contrato_entidad_id = %s "
                   "AND rol = 'INQUILINO' AND principal AND vigente_desde <= %s "
                   "AND (vigente_hasta IS NULL OR vigente_hasta >= %s)", (contrato_id, fecha, fecha))
    return None if f is None else f[0]


def _revisiones_vigentes(sesion: SesionMotor, contrato_id: uuid.UUID, aniversario: dt.date) -> list[dict[str, Any]]:
    """Revisiones de (contrato, aniversario) que nadie rectifica (la vigente es derivada, N1A §3.2)."""
    with sesion.conexion.cursor() as cur:
        cur.execute(
            "SELECT r.id, r.decision, r.modo, r.grupo_revision_id, r.rol_tope, r.renta_anterior "
            "  FROM gapto.renta_revisiones r WHERE r.contrato_entidad_id = %s AND r.aniversario = %s "
            "   AND NOT EXISTS (SELECT 1 FROM gapto.renta_revisiones x WHERE x.rectifica_a_id = r.id) ORDER BY r.id",
            (contrato_id, aniversario))
        return [dict(zip(("id", "decision", "modo", "grupo", "rol_tope", "renta_anterior"), f)) for f in cur.fetchall()]


COLS_REVISION = ("id", "contrato_entidad_id", "aniversario", "decision", "modo", "renta_anterior", "indice_referencia",
                 "indice_porcentaje", "renta_exacta", "renta_propuesta", "renta_aplicada", "fecha_aviso_inquilino",
                 "rige_desde", "regla_version_id", "rectifica_a_id", "motivo", "grupo_revision_id", "rol_tope",
                 "tope_id", "total_anterior_grupo", "total_exacto_grupo", "total_nuevo_grupo")


def leer_revision(sesion: SesionMotor, revision_id: uuid.UUID) -> dict[str, Any] | None:
    f = sesion.uno(f"SELECT {', '.join(COLS_REVISION)} FROM gapto.renta_revisiones WHERE id = %s", (revision_id,))
    return None if f is None else dict(zip(COLS_REVISION, f))


def _insertar_revision(sesion: SesionMotor, fila: dict[str, Any]) -> None:
    cols = [c for c in COLS_REVISION if fila.get(c) is not None]
    sesion.ejecutar(f"INSERT INTO gapto.renta_revisiones ({', '.join(cols)}) VALUES ({', '.join(['%s'] * len(cols))})",
                    tuple(fila[c] for c in cols))


def _version_completa(sesion: SesionMotor, version_id: uuid.UUID) -> dict[str, Any] | None:
    nombres = ("regla_id", "vigente_desde", "vigente_hasta", "tipo_hecho_codigo", "flujo", "moneda", "fecha_modo",
               "importe_modo", "presupuestable", "periodicidad", "intervalo", "anclaje", "categoria_id", "tercero_id",
               "cuenta_salida", "cuenta_entrada", "lado", "dia_desde", "dia_hasta", "importe_fijo", "cuenta_calculo",
               "saldo_objetivo", "meses_historico")
    f = sesion.uno(
        "SELECT v.regla_id, v.vigente_desde, v.vigente_hasta, t.codigo, v.flujo_tesoreria_esperado, v.moneda, "
        "       v.fecha_modo, v.importe_modo, v.presupuestable, v.periodicidad, v.intervalo, v.anclaje_recurrencia, "
        "       v.categoria_id, v.tercero_id, v.cuenta_salida_esperada_id, v.cuenta_entrada_esperada_id, "
        "       v.importe_referencia_lado, v.dia_desde, v.dia_hasta, v.importe_fijo, v.cuenta_calculo_id, "
        "       v.saldo_objetivo, v.meses_historico "
        "  FROM gapto.regla_versiones v JOIN gapto.tipos_hecho t ON t.id = v.tipo_hecho_id WHERE v.id = %s",
        (version_id,))
    return None if f is None else dict(zip(nombres, f))


def _nueva_version(base: dict[str, Any], version_id: uuid.UUID, desde: dt.date, importe: D) -> DatosVersionRegla:
    """La version siguiente: la misma condicion funcional que la vigente, con la renta nueva desde `desde`."""
    return DatosVersionRegla(
        version_id=version_id, vigente_desde=desde, vigente_hasta=None, tipo_hecho_codigo=base["tipo_hecho_codigo"],
        flujo_tesoreria_esperado=base["flujo"], moneda=base["moneda"], fecha_modo=base["fecha_modo"],
        importe_modo=base["importe_modo"], presupuestable=base["presupuestable"],
        cadencia=Cadencia(base["periodicidad"], base["intervalo"], base["anclaje"]), categoria_id=base["categoria_id"],
        tercero_id=base["tercero_id"], cuenta_salida_esperada_id=base["cuenta_salida"],
        cuenta_entrada_esperada_id=base["cuenta_entrada"], importe_referencia_lado=base["lado"],
        dia_desde=base["dia_desde"], dia_hasta=base["dia_hasta"], importe_fijo=importe,
        cuenta_calculo_id=base["cuenta_calculo"], saldo_objetivo=base["saldo_objetivo"],
        meses_historico=base["meses_historico"])


# ------------------------------------------------------------------ replay (IPC-11)
def _replay_revision(sesion: SesionMotor, intencion_id: uuid.UUID, contrato_id: uuid.UUID, operacion: str,
            contenido: dict[str, Any]) -> dict[str, Any] | Rechazo | None:
    """None: intencion nueva. Rechazo: la identidad ya se uso con otra intencion. dict: la intencion sellada."""
    auditadas = repo_prop.auditorias_de_intencion(sesion, intencion_id)
    if not auditadas:
        return None
    for a in auditadas:
        if a["tabla"] == base_con.TABLA and a["registro_id"] == contrato_id:
            sellada = (json.loads(a["despues"]) or {}).get("intencion") or {}
            if sellada.get("operacion") == operacion and sellada.get("contenido") == contenido:
                return sellada
    return Rechazo(e.IDENTIDAD_REUTILIZADA)


def _resultado_persistido(sesion: SesionMotor, contrato_id: uuid.UUID, sellada: dict[str, Any]) -> ResultadoRevision:
    """Lo persistido, tal cual (IPC-11: sin recalcular la fecha efectiva aunque hayan cambiado los periodos)."""
    filas = tuple(leer_revision(sesion, uuid.UUID(i)) for i in sellada["revisiones"])
    propia = next(f for f in filas if f["contrato_entidad_id"] == contrato_id)
    contractual = sellada.get("rige_desde_contractual")
    return ResultadoRevision(
        contrato_id=contrato_id, aniversario=propia["aniversario"], decision=propia["decision"], revisiones=filas,
        rige_desde_contractual=dt.date.fromisoformat(contractual) if contractual else None,
        rige_desde_efectivo=propia["rige_desde"], idempotente=True,
        versiones=tuple(uuid.UUID(v) for v in sellada.get("versiones", ())))


def _revision_serializable(v: Any) -> Any:
    if isinstance(v, (dt.date, D, uuid.UUID)):
        return str(v)
    if isinstance(v, tuple):
        return [_revision_serializable(x) for x in v]
    return v


def _contenido(operacion: str, datos: Any, extra: dict[str, Any] | None = None) -> dict[str, Any]:
    base = {k: _revision_serializable(v) for k, v in dataclasses.asdict(datos).items() if k != "confirmada"}
    if "motivo" in base:
        base["motivo"] = (base["motivo"] or "").strip()
    return {"operacion": operacion, **base, **(extra or {})}


def _revision_en_savepoint(sesion: SesionMotor, fn, *args, **kwargs):
    try:
        with sesion.conexion.transaction():                      # savepoint de comando: todo o nada (O-REN-25h)
            r = fn(sesion, *args, **kwargs)
            if isinstance(r, Rechazo):
                raise _AbortarRevision(r)
            return r
    except _AbortarRevision as abortado:
        return abortado.args[0]


# ------------------------------------------------------------------ grupo con tope
@dataclass
class _Miembro:
    contrato_id: uuid.UUID
    c: dict[str, Any]
    rol: str | None = None
    regla_id: uuid.UUID | None = None
    rv_regla: int | None = None
    foto: list[dict] = field(default_factory=list)
    vigente: dict[str, Any] | None = None
    base: dict[str, Any] | None = None
    renta: D | None = None


def _bloquear_contratos(sesion: SesionMotor, contrato_id: uuid.UUID, aniversario: dt.date
                        ) -> tuple[dict[uuid.UUID, dict[str, Any]], dict[str, Any] | None] | Rechazo:
    """Paso 1: el grupo con tope vigente en el aniversario se lee, se bloquean los contratos por UUID ascendente y se
    relee bajo los locks (O-A23)."""
    antes = _topes(sesion, contrato_id, aniversario)
    ids = {contrato_id} | ({antes[0]["topado"], antes[0]["receptor"]} if len(antes) == 1 else set())
    for cid in sorted(ids, key=str):
        if not repo_alq.bloquear_contrato_fu(sesion, cid):
            return Rechazo(e.AGREGADO_NO_ENCONTRADO)
    despues = _topes(sesion, contrato_id, aniversario)
    if despues != antes:
        return Rechazo(e.TOPE_CAMBIADO)
    if len(despues) > 1:
        return Rechazo(e.TOPE_CAMBIADO, {"topes": len(despues)})       # topologia no admitida (cadena)
    leidos = {cid: repo_con.contrato(sesion, cid) for cid in ids}
    if any(v is None for v in leidos.values()):
        return Rechazo(e.AGREGADO_NO_ENCONTRADO)
    return leidos, (despues[0] if despues else None)


def _vigente_en_aniversario(c: dict[str, Any], aniversario: dt.date) -> bool:
    return (c["estado_documental"] == "FORMALIZADO" and c["regla_renta_id"] is not None
            and (c["fecha_fin_real"] is None or c["fecha_fin_real"] >= aniversario))


def _elegible_en(sesion: SesionMotor, tope: dict[str, Any], contratos: dict[uuid.UUID, dict], fecha: dt.date) -> bool:
    """AD2 §1.4 / R-A1-02 (g): tope vigente en `fecha` y receptor elegible (FORMALIZADO, no terminado, misma
    propiedad por identidad de dominio y mismo inquilino principal vigente)."""
    if not (tope["desde"] <= fecha and (tope["hasta"] is None or tope["hasta"] >= fecha)):
        return False
    t, r = contratos[tope["topado"]], contratos[tope["receptor"]]
    if r["estado_documental"] != "FORMALIZADO" or (r["fecha_fin_real"] is not None and r["fecha_fin_real"] < fecha):
        return False
    if r["propiedad_id"] != t["propiedad_id"]:
        return False
    it, ir = _inquilino_principal(sesion, tope["topado"], fecha), _inquilino_principal(sesion, tope["receptor"], fecha)
    return it is not None and it == ir


# ------------------------------------------------------------------ W8 / W10
def aplicar(sesion: SesionMotor, contexto: ContextoOperacion, *, contrato_id: uuid.UUID, intencion_id: uuid.UUID,
            datos: DatosRevision, reloj: Reloj = reloj_sistema) -> ResultadoRevision | Rechazo:
    """W8 «Aplicar revision». Con indice <= 0 registra NO_APLICADA con la propuesta conservada (D-REN-09)."""
    return _revision_en_savepoint(sesion, _revisar_renta, contexto, contrato_id=contrato_id, intencion_id=intencion_id, datos=datos,
                     reloj=reloj, rectifica_id=None)


def rectificar(sesion: SesionMotor, contexto: ContextoOperacion, *, contrato_id: uuid.UUID, revision_id: uuid.UUID,
               intencion_id: uuid.UUID, datos: DatosRevision,
               reloj: Reloj = reloj_sistema) -> ResultadoRevision | Rechazo:
    """W10 «Rectificar una NO_APLICADA» (R-A1-07; AD2 §2): fila rectificadora + efecto de una aplicacion normal. Sobre
    una APLICADA: REVISION_APLICADA_NO_RECTIFICABLE (corregir una APLICADA va al tren 2, 09q-3)."""
    return _revision_en_savepoint(sesion, _revisar_renta, contexto, contrato_id=contrato_id, intencion_id=intencion_id, datos=datos,
                     reloj=reloj, rectifica_id=revision_id)


def _validar_entrada_revision(datos: DatosRevision, rectifica: bool) -> Rechazo | None:
    if datos.confirmada is not True:
        return Rechazo(e.CONFIRMACION_REQUERIDA)                            # confirmacion previa obligatoria
    if rectifica and (not datos.motivo or not datos.motivo.strip()):
        return Rechazo(e.MOTIVO_AUSENTE)
    if datos.modo not in (INDICE, IMPORTE):
        return Rechazo(e.ENTRADA_INVALIDA)
    if datos.modo == INDICE:
        if datos.indice_porcentaje is not None and not (D(-50) <= datos.indice_porcentaje <= D(100)):
            return Rechazo(e.ENTRADA_INVALIDA)
        if datos.indice_porcentaje is not None and datos.indice_porcentaje.as_tuple().exponent < -4:
            return Rechazo(e.ENTRADA_INVALIDA)
    elif datos.renta_aplicada is None or datos.indice_porcentaje is not None:
        return Rechazo(e.ENTRADA_INVALIDA)
    for importe in (datos.renta_aplicada, datos.renta_aplicada_receptor, *(i for _, i in datos.medio_mes)):
        if importe is not None and (importe <= 0 or importe.as_tuple().exponent < -2):
            return Rechazo(e.ENTRADA_INVALIDA)
        if importe is not None and importe > MAX_14_2:
            return Rechazo(e.IMPORTE_FUERA_DE_RANGO)
    return None


def _revisar_renta(sesion: SesionMotor, contexto: ContextoOperacion, *, contrato_id: uuid.UUID, intencion_id: uuid.UUID,
             datos: DatosRevision, reloj: Reloj, rectifica_id: uuid.UUID | None) -> ResultadoRevision | Rechazo:
    malo = _validar_entrada_revision(datos, rectifica_id is not None)
    if malo:
        return malo
    operacion = OP_RECTIFICAR if rectifica_id else OP_APLICAR
    contenido = _contenido(operacion, datos, {"rectifica_id": str(rectifica_id) if rectifica_id else None})
    aniv = datos.aniversario

    # 1. contratos FOR UPDATE (grupo releido bajo los locks) y replay por intencion bajo ese lock.
    bloqueo = _bloquear_contratos(sesion, contrato_id, aniv)
    if isinstance(bloqueo, Rechazo):
        return bloqueo
    contratos, tope = bloqueo
    previo = _replay_revision(sesion, intencion_id, contrato_id, operacion, contenido)
    if isinstance(previo, Rechazo):
        return previo
    if previo is not None:
        return _resultado_persistido(sesion, contrato_id, previo)
    miembros = [_Miembro(cid, contratos[cid]) for cid in sorted(contratos, key=str)]
    if tope is not None:
        for m in miembros:
            m.rol = TOPADO if m.contrato_id == tope["topado"] else RECEPTOR
        if datos.modo != INDICE:
            return Rechazo(e.REVISION_TOPE_EXIGE_INDICE)
    for m in miembros:
        if not _vigente_en_aniversario(m.c, aniv):
            return Rechazo(e.CONTRATO_NO_VIGENTE)

    # Clausula vigente en el aniversario y aniversario de la clausula (en un grupo, el mismo en los dos).
    clausulas = {m.contrato_id: _clausula(sesion, m.contrato_id, aniv) for m in miembros}
    for m in miembros:
        cl = clausulas[m.contrato_id]
        if cl is None or cl["tipo"] == "NINGUNA":
            return Rechazo(e.REVISION_SIN_CLAUSULA)
        if aniv not in aniversarios(cl, m.c["fecha_inicio"], aniv):
            return Rechazo(e.TOPE_ANIVERSARIOS_DISTINTOS if tope is not None and m.contrato_id != contrato_id
                           else e.ENTRADA_INVALIDA, {"aniversario": aniv.isoformat()})
    cl_propia = clausulas[contrato_id]
    indice = datos.indice_porcentaje
    if datos.modo == INDICE:
        if cl_propia["tipo"] == "PORCENTAJE_FIJO":
            if indice is not None and indice != cl_propia["porcentaje_fijo"]:
                return Rechazo(e.PORCENTAJE_DISTINTO_DE_LA_CLAUSULA)
            indice = D(cl_propia["porcentaje_fijo"])
        elif cl_propia["tipo"] not in TIPOS_CON_INDICE or indice is None:
            return Rechazo(e.ENTRADA_INVALIDA)

    # Revision vigente del aniversario: ninguna (W8) o la NO_APLICADA que se rectifica (W10).
    rectificadas: dict[uuid.UUID, dict[str, Any]] = {}
    for m in miembros:
        vigentes = _revisiones_vigentes(sesion, m.contrato_id, aniv)
        if rectifica_id is None:
            if vigentes:
                return Rechazo(e.REVISION_YA_REGISTRADA)
            continue
        if len(vigentes) != 1:
            return Rechazo(e.REVISION_NO_VIGENTE if not vigentes else e.REVISION_YA_REGISTRADA)
        rectificadas[m.contrato_id] = vigentes[0]
    if rectifica_id is not None:
        propia = rectificadas.get(contrato_id)
        original = leer_revision(sesion, rectifica_id)
        if original is None or original["contrato_entidad_id"] != contrato_id or original["aniversario"] != aniv:
            return Rechazo(e.AGREGADO_NO_ENCONTRADO)
        if propia is None or propia["id"] != rectifica_id:
            return Rechazo(e.REVISION_NO_VIGENTE)
        if any(r["decision"] == APLICADA for r in rectificadas.values()):
            return Rechazo(e.REVISION_APLICADA_NO_RECTIFICABLE)                # R-A1-07
        # En un grupo con tope se rectifican las dos filas vigentes a la vez, con un grupo nuevo (AD2 §2).

    # 2. advisory CIERRES y fecha efectiva (R-A1-02; IPC-01..04).
    contractual = rige_desde_contractual(datos.fecha_aviso_inquilino, aniv)
    periodos.exigir_read_committed(sesion)
    periodos.tomar_advisory_cierres(sesion)

    # 3. reglas FOR UPDATE por UUID ascendente y foto.
    for m in sorted(miembros, key=lambda x: str(x.c["regla_renta_id"])):
        m.regla_id = m.c["regla_renta_id"]
        m.rv_regla = repo_alq.bloquear_regla_fu(sesion, m.regla_id)
        if m.rv_regla is None:
            return Rechazo(e.AGREGADO_NO_ENCONTRADO)
        m.foto = repo_alq.foto_previsiones(sesion, m.regla_id)
    hoy = hoy_owner(sesion, reloj)

    # Renta anterior: la de la version vigente en el aniversario (O-A21: versiones de la regla de renta del contrato).
    for m in miembros:
        versiones = repo_alq.versiones_de_regla(sesion, m.regla_id)
        m.vigente = next((v for v in versiones if v["vigente_desde"] <= aniv
                          and (v["vigente_hasta"] is None or v["vigente_hasta"] >= aniv)), None)
        if m.vigente is None:
            return Rechazo(e.REVISION_VERSION_NO_ABIERTA)
        m.base = _version_completa(sesion, m.vigente["id"])
        if m.base is None or m.base["regla_id"] != m.regla_id:
            return Rechazo(e.REVISION_VERSION_NO_ABIERTA)                     # O-A21: pertenencia regla-version
        m.renta = D(m.vigente["importe_fijo"]).quantize(CENTIMO)
        # R-A1-03 / R-A1-02 (d): ninguna version posterior ni futura; la vigente sigue abierta.
        if m.vigente["vigente_desde"] > hoy or any(v["vigente_desde"] > aniv or v["vigente_desde"] > hoy
                                                   for v in versiones if v["id"] != m.vigente["id"]):
            return Rechazo(e.REVISION_CON_VERSION_FUTURA)                     # IPC-10: version programada
        if m.vigente["vigente_hasta"] is not None:
            return Rechazo(e.REVISION_VERSION_NO_ABIERTA)

    # Calculo (individual o de grupo). Indice <= 0: NO_APLICADA con propuesta conservada (D-REN-09, DIS-1a).
    sube = datos.modo == IMPORTE or (indice is not None and indice > 0)
    if rectifica_id is not None and not sube:
        return Rechazo(e.REVISION_SIN_SUBIDA)                                 # O-REN-25g (1)
    filas = _calcular_filas(miembros, tope, datos, indice, intencion_id, rectificadas, sube)
    if isinstance(filas, Rechazo):
        return filas
    if not sube:
        return _persistir(sesion, contexto, contrato_id, intencion_id, operacion, contenido, filas, contractual, None,
                          (), datos)

    # Fecha efectiva comun: el primer mes sin cerrar desde la contractual (los cierres son del owner: comun al grupo).
    efectiva = contractual
    for _ in range(MESES_BUSQUEDA):
        if not periodos.meses_cerrados(sesion, [efectiva]):
            break
        efectiva = mas_meses(efectiva, 1)
    else:
        return Rechazo(e.REVISION_SIN_FECHA_ADMISIBLE)

    # 4. revalidaciones de R-A1-02 bajo los locks; (g) primero: un receptor que deja de serlo es IPC-07.
    if tope is not None:
        if not (_elegible_en(sesion, tope, contratos, aniv) and _elegible_en(sesion, tope, contratos, efectiva)):
            return Rechazo(e.TOPE_RECEPTOR_NO_ELEGIBLE)
    for m in miembros:
        c = m.c
        if c["fecha_fin_real"] is not None and c["fecha_fin_real"] < efectiva:          # (e) IPC-06
            return Rechazo(e.REVISION_FUERA_DE_VIGENCIA)
        if c["fecha_fin_prevista"] is not None and c["fecha_fin_prevista"] < efectiva:  # (e)
            return Rechazo(e.REVISION_FUERA_DE_VIGENCIA)
        if m.vigente["vigente_desde"] >= efectiva:                                     # (c)
            return Rechazo(e.REVISION_FUERA_DE_VIGENCIA)
        horizonte = [p for p in m.foto if p["fecha_objetivo"] >= efectiva]
        meses = sorted({efectiva} | {_primer_dia_rev(p["fecha_objetivo"]) for p in horizonte})
        cerrados = periodos.meses_cerrados(sesion, meses)
        if cerrados:                                                                   # (a)(b) IPC-04
            return Rechazo(e.REVISION_HORIZONTE_CERRADO, {"meses": [x.isoformat() for x in cerrados]})
        if any(p["estado"] == ABIERTA and p["recalculo_automatico"] and p["hechos_activos"] > 0 for p in horizonte):
            return Rechazo(e.REVISION_CON_COBROS_EN_HORIZONTE)                         # (f) nunca se sobrescribe

    # Medios meses acordados del horizonte (AD2 §3; IPC-09): nunca se modifican sin confirmar su importe.
    confirmados = dict(datos.medio_mes)
    acordados: list[tuple[_Miembro, dt.date, dict]] = []
    for m in miembros:
        for p in m.foto:
            if p["fecha_objetivo"] < efectiva or p["estado"] != ABIERTA or not p["recalculo_automatico"]:
                continue
            ex = repo_alq.excepcion_de(sesion, m.regla_id, p["fecha_objetivo"])
            if ex is not None and not ex["omitida"] and ex["importe_override"] is not None:
                acordados.append((m, p["fecha_objetivo"], ex))
    faltan = [(m, f) for m, f, _ in acordados if f not in confirmados]
    if faltan:
        nueva = {f["contrato_entidad_id"]: f["renta_aplicada"] for f in filas}
        return Rechazo(e.REVISION_MEDIO_MES_SIN_CONFIRMAR, {"meses": [
            {"contrato_id": str(m.contrato_id), "mes": f.isoformat(),
             "propuesta": str((nueva[m.contrato_id] / 2).quantize(CENTIMO, rounding=decimal.ROUND_FLOOR))}
            for m, f in faltan]})

    # 5. versiones nuevas, medios meses confirmados, recalculo y examen (R-A1-04).
    reglas = ReglasService(UnidadDeTrabajoAdscrita(sesion))
    previsiones = PrevisionesService(UnidadDeTrabajoAdscrita(sesion))
    versiones_nuevas: list[uuid.UUID] = []
    por_contrato = {f["contrato_entidad_id"]: f for f in filas}
    for m in miembros:
        fila = por_contrato[m.contrato_id]
        vid = identidad_revision(intencion_id, f"version|{m.contrato_id}")
        r = reglas.crear_version(contexto, regla_id=m.regla_id, regla_row_version_esperada=m.rv_regla,
                                 version=_nueva_version(m.base, vid, efectiva, fila["renta_aplicada"]),
                                 cerrar_version_id=m.vigente["id"], cerrar_vigente_hasta=efectiva - dt.timedelta(days=1))
        m.rv_regla = r.regla_row_version
        creada = _version_completa(sesion, vid)
        if creada is None or creada["regla_id"] != m.regla_id or creada["regla_id"] != m.c["regla_renta_id"]:
            raise RuntimeError("O-A21: la version creada no pertenece a la regla de renta del contrato")
        fila.update(regla_version_id=vid, rige_desde=efectiva)
        versiones_nuevas.append(vid)
        for mm, mes, ex in acordados:
            if mm is m:
                r = reglas.corregir_excepcion(contexto, regla_id=m.regla_id, regla_row_version_esperada=m.rv_regla,
                                              excepcion_id=ex["id"], cambios={"importe_override": confirmados[mes]},
                                              motivo="Revisión de la renta: medio mes confirmado (AD2 §3)")
                m.rv_regla = r.regla_row_version
        antes = {p["id"]: p for p in repo_alq.foto_previsiones(sesion, m.regla_id)}
        res = previsiones.recalcular_futuras(contexto, regla_id=m.regla_id, desde_fecha=efectiva,
                                             motivo="Revisión de la renta")
        if res.requieren_revision or res.canceladas_fuera_de_segmento:
            return Rechazo(e.REVISION_NO_RECALCULABLE)
        esperadas = {p["id"] for p in antes.values() if p["fecha_objetivo"] >= efectiva and p["estado"] == ABIERTA
                     and p["recalculo_automatico"]}
        if not set(res.regobernadas) <= esperadas:
            return Rechazo(e.REVISION_NO_RECALCULABLE)
        despues = {p["id"]: p for p in repo_alq.foto_previsiones(sesion, m.regla_id)}
        for pid in esperadas:
            mes = antes[pid]["fecha_objetivo"]
            debido = confirmados.get(mes, fila["renta_aplicada"])
            if D(despues[pid]["importe"]).quantize(CENTIMO) != D(debido).quantize(CENTIMO):
                return Rechazo(e.REVISION_NO_RECALCULABLE, {"prevision": str(pid)})
        for pid, p in antes.items():                                       # congeladas y pasado: intactos (O-REN-29)
            if pid not in esperadas and (despues[pid]["importe"], despues[pid]["estado"]) != (p["importe"], p["estado"]):
                return Rechazo(e.REVISION_NO_RECALCULABLE, {"prevision": str(pid)})
    return _persistir(sesion, contexto, contrato_id, intencion_id, operacion, contenido, filas, contractual, efectiva,
                      tuple(versiones_nuevas), datos)


def _revision_fila_comun(m: _Miembro, datos: DatosRevision, intencion_id: uuid.UUID,
                         rectificadas: dict[uuid.UUID, dict]) -> dict[str, Any]:
    r = rectificadas.get(m.contrato_id)
    return {"id": identidad_revision(intencion_id, f"revision|{m.contrato_id}"), "contrato_entidad_id": m.contrato_id,
            "aniversario": datos.aniversario, "renta_anterior": m.renta,
            "indice_referencia": (datos.indice_referencia or "").strip() or None,
            "rectifica_a_id": r["id"] if r else None, "motivo": (datos.motivo or "").strip() or None}


def _calcular_filas(miembros: list[_Miembro], tope: dict | None, datos: DatosRevision, indice: D | None,
                    intencion_id: uuid.UUID, rectificadas: dict[uuid.UUID, dict], sube: bool) -> list[dict] | Rechazo:
    filas: list[dict] = []
    if tope is None:
        m = miembros[0]
        f = _revision_fila_comun(m, datos, intencion_id, rectificadas)
        if datos.modo == IMPORTE:
            f.update(decision=APLICADA, modo=IMPORTE, renta_aplicada=datos.renta_aplicada,
                     fecha_aviso_inquilino=datos.fecha_aviso_inquilino)
        else:
            exacta, propuesta = calculo_individual(m.renta, indice)
            f.update(modo=INDICE, indice_porcentaje=indice, renta_exacta=exacta, renta_propuesta=propuesta)
            if sube:
                f.update(decision=APLICADA, renta_aplicada=datos.renta_aplicada or propuesta,
                         fecha_aviso_inquilino=datos.fecha_aviso_inquilino)
            else:
                f.update(decision=NO_APLICADA, motivo=f["motivo"] or MOTIVO_INDICE_NO_POSITIVO)
        for k in ("renta_exacta", "renta_propuesta", "renta_aplicada"):
            if f.get(k) is not None and f[k] > MAX_14_2 and k != "renta_exacta":
                return Rechazo(e.IMPORTE_FUERA_DE_RANGO)
        return [f]

    t = next(m for m in miembros if m.rol == TOPADO)
    r = next(m for m in miembros if m.rol == RECEPTOR)
    g = calculo_grupo(t.renta, r.renta, indice, D(tope["maximo"]))
    if g["total_nuevo"] > MAX_14_2:
        return Rechazo(e.IMPORTE_FUERA_DE_RANGO)
    grupo = identidad_revision(intencion_id, "grupo")
    comunes = {"grupo_revision_id": grupo, "tope_id": tope["id"], "total_anterior_grupo": g["total_anterior"],
               "total_exacto_grupo": g["total_exacto"], "total_nuevo_grupo": g["total_nuevo"], "modo": INDICE,
               "indice_porcentaje": indice}
    ft, fr = (_revision_fila_comun(x, datos, intencion_id, rectificadas) for x in (t, r))
    ft.update(comunes, rol_tope=TOPADO, renta_exacta=g["exacta_c"], renta_propuesta=g["propuesta_c"])
    fr.update(comunes, rol_tope=RECEPTOR, renta_exacta=g["exacta_r"], renta_propuesta=g["propuesta_r"])
    if g["propuesta_r"] <= 0:
        return Rechazo(e.TOPE_IMPORTE_EXCEDIDO)
    if sube:
        # Edicion (O-A24): renta_aplicada es la del TOPADO y renta_aplicada_receptor la del RECEPTOR.
        nueva_t = datos.renta_aplicada if datos.renta_aplicada is not None else g["propuesta_c"]
        nueva_r = datos.renta_aplicada_receptor if datos.renta_aplicada_receptor is not None else g["propuesta_r"]
        if nueva_t > D(tope["maximo"]) or nueva_t + nueva_r > g["total_nuevo"]:            # O-A24
            return Rechazo(e.TOPE_IMPORTE_EXCEDIDO)
        for f, nueva in ((ft, nueva_t), (fr, nueva_r)):
            f.update(decision=APLICADA, renta_aplicada=nueva, fecha_aviso_inquilino=datos.fecha_aviso_inquilino)
    else:
        for f in (ft, fr):
            f.update(decision=NO_APLICADA, motivo=f["motivo"] or MOTIVO_INDICE_NO_POSITIVO)
    filas.extend([ft, fr])
    return filas


def _persistir(sesion: SesionMotor, contexto: ContextoOperacion, contrato_id: uuid.UUID, intencion_id: uuid.UUID,
               operacion: str, contenido: dict[str, Any], filas: list[dict], contractual: dt.date | None,
               efectiva: dt.date | None, versiones: tuple[uuid.UUID, ...], datos: Any) -> ResultadoRevision:
    del contexto                                        # la auditoria usa el request_id de la sesion (= intencion)
    for f in filas:                                     # TOPADO antes que RECEPTOR (orden estable para O-REN-25h)
        _insertar_revision(sesion, f)
    foto_antes = repo_con.snapshot_contrato(sesion, contrato_id)
    repo_con.subir_version(sesion, contrato_id)
    base_con.auditar(sesion, contrato_id, operacion=operacion, motivo=MOTIVO_AUDITORIA, antes=foto_antes,
                     despues=repo_con.snapshot_contrato(sesion, contrato_id), contenido=contenido,
                     motivo_usuario=(getattr(datos, "motivo", None) or "").strip() or None,
                     extra={"revisiones": [str(f["id"]) for f in filas], "versiones": [str(v) for v in versiones],
                            "rige_desde_contractual": contractual.isoformat() if contractual else None})
    leidas = tuple(leer_revision(sesion, f["id"]) for f in filas)
    propia = next(f for f in leidas if f["contrato_entidad_id"] == contrato_id)
    return ResultadoRevision(contrato_id=contrato_id, aniversario=propia["aniversario"], decision=propia["decision"],
                             revisiones=leidas, rige_desde_contractual=contractual, rige_desde_efectivo=efectiva,
                             versiones=versiones)


# ------------------------------------------------------------------ W9
def no_aplicar(sesion: SesionMotor, contexto: ContextoOperacion, *, contrato_id: uuid.UUID, intencion_id: uuid.UUID,
               datos: DatosNoAplicar, reloj: Reloj = reloj_sistema) -> ResultadoRevision | Rechazo:
    """W9 «No aplicar este año» (O-REN-28): NO_APLICADA sin propuesta, con motivo; la regla no cambia y L3 desaparece.
    En un grupo con tope se registra en los dos contratos (sin columnas de grupo: no hay totales que conservar)."""
    return _revision_en_savepoint(sesion, _no_aplicar, contexto, contrato_id=contrato_id, intencion_id=intencion_id, datos=datos,
                     reloj=reloj)


def _no_aplicar(sesion: SesionMotor, contexto: ContextoOperacion, *, contrato_id: uuid.UUID, intencion_id: uuid.UUID,
                datos: DatosNoAplicar, reloj: Reloj) -> ResultadoRevision | Rechazo:
    del reloj
    if not datos.motivo or not datos.motivo.strip():
        return Rechazo(e.MOTIVO_AUSENTE)
    if datos.confirmada is not True:
        return Rechazo(e.CONFIRMACION_REQUERIDA)
    contenido = _contenido(OP_NO_APLICAR, datos)
    bloqueo = _bloquear_contratos(sesion, contrato_id, datos.aniversario)
    if isinstance(bloqueo, Rechazo):
        return bloqueo
    contratos, _tope = bloqueo
    previo = _replay_revision(sesion, intencion_id, contrato_id, OP_NO_APLICAR, contenido)
    if isinstance(previo, Rechazo):
        return previo
    if previo is not None:
        return _resultado_persistido(sesion, contrato_id, previo)
    filas = []
    for cid in sorted(contratos, key=str):
        c = contratos[cid]
        if not _vigente_en_aniversario(c, datos.aniversario):
            return Rechazo(e.CONTRATO_NO_VIGENTE)
        cl = _clausula(sesion, cid, datos.aniversario)
        if cl is None or cl["tipo"] == "NINGUNA":
            return Rechazo(e.REVISION_SIN_CLAUSULA)
        if datos.aniversario not in aniversarios(cl, c["fecha_inicio"], datos.aniversario):
            return Rechazo(e.ENTRADA_INVALIDA, {"aniversario": datos.aniversario.isoformat()})
        if _revisiones_vigentes(sesion, cid, datos.aniversario):
            return Rechazo(e.REVISION_YA_REGISTRADA)
        vigente = next((v for v in repo_alq.versiones_de_regla(sesion, c["regla_renta_id"])
                        if v["vigente_desde"] <= datos.aniversario
                        and (v["vigente_hasta"] is None or v["vigente_hasta"] >= datos.aniversario)), None)
        if vigente is None:
            return Rechazo(e.REVISION_VERSION_NO_ABIERTA)
        filas.append({"id": identidad_revision(intencion_id, f"revision|{cid}"), "contrato_entidad_id": cid,
                      "aniversario": datos.aniversario, "decision": NO_APLICADA,
                      "renta_anterior": D(vigente["importe_fijo"]).quantize(CENTIMO), "motivo": datos.motivo.strip()})
    return _persistir(sesion, contexto, contrato_id, intencion_id, OP_NO_APLICAR, contenido, filas, None, None, (),
                      datos)


# ------------------------------------------------------------------ L3 (derivado, R-A1-01)
def tareas_de_revision(sesion: SesionMotor, contrato_id: uuid.UUID, reloj: Reloj = reloj_sistema
                       ) -> list[dict[str, Any]]:
    """«Toca revisar» (N1A §3.5.1; O-REN-21): aniversarios de la clausula vigente con aviso a 2 y a 1 mes, sin fila de
    renta_revisiones de ese aniversario. Sin estado propio: W8 o W9 la hacen desaparecer. En un grupo con tope vigente
    en el aniversario, la tarea es una sola y nombra a los dos contratos (REN A6)."""
    hoy = hoy_owner(sesion, reloj)
    c = repo_con.contrato(sesion, contrato_id)
    if c is None or not _vigente_en_aniversario(c, hoy):
        return []
    # 17e-1 (T-L3-A): un contrato con terminacion registrada sigue mostrando la tarea mientras no este FINALIZADO
    # (`fecha_fin_real >= hoy`, E2 §6) y el aniversario caiga dentro de su vigencia (R-06; b1).
    horizonte = mas_meses(hoy, 2)
    # Los aniversarios se enumeran con la clausula de hoy o, si hoy no hay, con la vigente al fin de la ventana.
    cl = _clausula(sesion, contrato_id, hoy)
    if cl is None or cl["tipo"] == "NINGUNA":
        cl = _clausula(sesion, contrato_id, horizonte)
    if cl is None or cl["tipo"] == "NINGUNA":
        return []
    fin_real, fin_previsto = c["fecha_fin_real"], c["fecha_fin_prevista"]
    salida = []
    for a in aniversarios(cl, c["fecha_inicio"], horizonte):
        if mas_meses(a, -2) > hoy:
            continue
        if fin_real is not None and fin_real < a:                       # la renta termina antes del aniversario (a1, b2)
            continue
        if fin_previsto is not None and fin_previsto < a - dt.timedelta(days=1):
            continue                                                    # 17e-1 (T-L3-A, c2): la cubre la tarea de fin (E2)
        cl_a = _clausula(sesion, contrato_id, a)                        # 17e-1 (T-L3-B): la clausula vigente EN el aniversario
        if cl_a is None or cl_a["tipo"] == "NINGUNA":
            continue
        if sesion.uno("SELECT 1 FROM gapto.renta_revisiones WHERE contrato_entidad_id = %s AND aniversario = %s",
                      (contrato_id, a)) is not None:
            continue
        topes = _topes(sesion, contrato_id, a)
        grupo = sorted({topes[0]["topado"], topes[0]["receptor"]}, key=str) if len(topes) == 1 else [contrato_id]
        aviso = "DOS_MESES" if hoy < mas_meses(a, -1) else ("UN_MES" if hoy < a else "VENCIDA")
        salida.append({"aniversario": a, "aviso": aviso, "contratos": grupo, "tipo": cl_a["tipo"]})
    return salida


def contratos_con_renta_del_owner(sesion: SesionMotor) -> list[uuid.UUID]:
    """Contratos del owner con regla de renta (candidatos a «Toca revisar»), por UUID ascendente. Solo lectura."""
    with sesion.conexion.cursor() as cur:
        cur.execute("SELECT c.entidad_id FROM gapto.contratos c JOIN gapto.entidades e ON e.id = c.entidad_id "
                    "WHERE c.regla_renta_id IS NOT NULL AND e.tipo_entidad = 'CONTRATO' "
                    "AND e.owner_user_id = current_setting('gapto.owner_user_id')::uuid ORDER BY c.entidad_id")
        return [f[0] for f in cur.fetchall()]


def tareas_de_revision_agregadas(sesion: SesionMotor, contrato_ids: Iterable[uuid.UUID] | None = None,
                                 reloj: Reloj = reloj_sistema) -> list[dict[str, Any]]:
    """Consumidor agregado de L3 (L3-08, R-C53-11, T-P2-01). Une `tareas_de_revision` de los contratos consultados
    (`None`: todos los contratos con renta del owner) y devuelve UNA sola tarea por (aniversario, grupo), aunque se
    consulte desde varios contratos del mismo grupo con tope (REN A6). Cada tarea lleva `consultada_desde`: los contratos
    consultados cuya lectura la produjo (orden estable por UUID). `tipo` es el del primero de ellos. Orden de salida:
    aniversario y grupo. Sin estado propio y sin escritura (A-2): cada contrato se lee con L3, que no escribe."""
    ids = contratos_con_renta_del_owner(sesion) if contrato_ids is None else sorted(set(contrato_ids), key=str)
    agregadas: dict[tuple[dt.date, tuple[str, ...]], dict[str, Any]] = {}
    for cid in ids:
        for t in tareas_de_revision(sesion, cid, reloj):
            grupo = sorted(t["contratos"], key=str)
            clave = (t["aniversario"], tuple(str(g) for g in grupo))
            if clave not in agregadas:
                agregadas[clave] = {**t, "contratos": grupo, "consultada_desde": []}
            agregadas[clave]["consultada_desde"].append(cid)
    return [agregadas[k] for k in sorted(agregadas)]


__all__ = ["aplicar", "rectificar", "no_aplicar", "tareas_de_revision", "tareas_de_revision_agregadas",
           "contratos_con_renta_del_owner", "rige_desde_contractual", "calculo_individual",
           "calculo_grupo", "DatosRevision", "DatosNoAplicar", "Rechazo", "ResultadoRevision"]
