# =====================================================# GAPTO MOBILE 2027
# Fichero: stocks.py
# Ruta: backend/app/patrimonio/vistas/stocks.py
# Descripcion: L-PAT-A · stocks y patrimonio neto a una fecha D (contrato base F06-06 v0.4 §3 y contrato tanda A
#   §A3.2 / §A3.2 bis). Solo lectura como gapto_runtime con RLS; sin DDL. Lo usa tambien L-PAT-F y L-PAT-E.
#   Stock a fecha D = al cierre del dia D, D incluido. D posterior a hoy -> NO_APLICA («no observado»).
#   Componentes (cada uno al 100 % = Total y por la participacion propia vigente en D = Mi parte):
#   - PROPIEDAD (§3.1): tenencia fecha_adquisicion <= D < fecha_salida_patrimonio; valor = ultima valoracion
#     MERCADO/TASACION/MANUAL con fecha <= D (empate: mayor created_at y despues id); sin ella DESCONOCIDO. COMPRA y
#     FISCAL_REFERENCIA no la sustituyen.
#   - CUENTA (§3.2, R-T6-04): computa_patrimonio; saldo = saldo_apertura + Σ movimientos ACTIVOS con
#     fecha_inicio_ledger <= fecha_movimiento <= D (helper propio: NO se importan los helpers que ignoran el ledger).
#     Antes de fecha_inicio_ledger o con apertura NULL: DESCONOCIDO (el componente no desaparece). Una cuenta
#     deshabilitada o cerrada NO se excluye: cerrada con saldo distinto de 0 suma y lleva la anomalia M-15. PASIVO entra
#     con su saldo firmado. Tarjeta (tipo CREDITO, 09r-3): «no incluida» (MAS_ADELANTE), nunca deuda 0.
#   - FINANCIACION (§3.4): resta la deuda = saldo_principal_apertura + Σ efectos DEUDA vinculados a NIVEL DE EFECTO
#     (AFECTA_A) de hechos ACTIVOS con fecha_inicio_seguimiento <= fecha_hecho <= D. D anterior al seguimiento o
#     apertura NULL: DESCONOCIDO. Antes de fecha_inicio (formalizacion): fuera.
#   - POSICION (§3.3): DERECHO_COBRO suma y OBLIGACION_PAGO resta; saldo = apertura + Σ deltas compatibles (DEUDA /
#     DERECHO_COBRO) con la frontera A1 hasta D. Cerrada en D: fuera; cerrada sin fecha de cierre acreditada y D en el
#     pasado: DESCONOCIDO (limite historico). Sin duplicar pasivos: una OBLIGACION_PAGO cuya contraparte es el
#     financiador de una financiacion del perimetro y que esta vinculada a ella ya es saldo vivo de esa financiacion
#     y se lista como «deduplicada», sin sumar ni hacer parcial. Una posicion de renta (cobro de renta W3, cadena D1)
#     con las rutas de rentas no expuestas existe y se excluye con motivo: el total queda PARCIAL (no exhaustivo).
#   Perimetro P (§2.3): participacion propia > 0 en D (una posicion sin filas de participacion es del owner al 100 %:
#   los writers la crean como derecho u obligacion propia). Participacion desconocida (sin filas vigentes): el componente se
#   excluye en AMBAS bases con motivo. Eliminacion interna M-16 (solo en Total): una posicion cuya contraparte es
#   cotitular de una propiedad o cuenta de P y que NACE de ella (un hecho de la posicion vinculado a esa propiedad o
#   con movimiento en esa cuenta) no cuenta en Total; en Mi parte si.
#   Ninguna lectura suma monedas distintas: fuera de EUR, excluido con motivo.
# Version: 0.1.0 (F06 0912L tanda A · A3)
# Version: 0.2.0 (F06 S-AUD-1 fase 2 · B3 · O-E4-01, AJ-C33-11; decision 13p-3): con las rentas no expuestas, la
#   posicion de renta se sustituye por un componente NO EXPUESTO (comun.no_expuesto: sin id, nombre, contraparte ni
#   recuento; causa generica) y no se lista en `componentes`. OCULTA_RENTAS ya no se emite.
# Version: 0.3.0 (F06 1217i PAT · R3 · decision 17e-1): con las rentas no expuestas la exclusion va ANTES de la
#   deduplicacion (una posicion de renta nunca se lista como deduplicada, que delataria su identidad); y `neto`
#   anade `no_incluidos` (L-PAT-A · R3, AJ-C40-19) construido en `no_incluidos.py`.
# Version: 0.2.1 (F06 1217q PAT500 · F06-91): contraparte NULL se emite como null en `detalle.contraparte_actor_id` (antes la cadena "None").
# Version: 0.3.1 (F06 1217r2 INTEG2): integra 0.3.0 (PAT R3) con 0.2.1 (PAT500); sin cambio de codigo.
# =====================================================
from __future__ import annotations

import datetime as dt
import uuid
from decimal import Decimal
from typing import Any

from app.patrimonio.vistas import comun as c
from app.patrimonio.vistas import no_incluidos as ni

ESTIMADO = ("MERCADO", "TASACION", "MANUAL")
TIPO_TARJETA = "CREDITO"
DELTA_COMPATIBLE = {"DERECHO_COBRO": "DERECHO_COBRO", "OBLIGACION_PAGO": "DEUDA"}
OCULTA_RENTAS = "OCULTA_POR_EXPOSICION_DE_RENTAS"     # ya no se emite (13p-3); se conserva el nombre
DEDUPLICADA = "YA_ES_SALDO_DE_UNA_FINANCIACION"
REGLAS = "PAT-A v0.1.0"


def _filas(sesion, sql: str, params: tuple = ()) -> list[tuple]:
    with sesion.conexion.cursor() as cur:
        cur.execute(sql, params)
        return cur.fetchall()


def _con_participacion(comp: c.Componente, pct: Decimal | None) -> c.Componente | None:
    """None si queda fuera de P (participacion propia 0). Desconocida: DESCONOCIDO en ambas bases."""
    if pct is not None and pct <= 0:
        return None
    if pct is None:
        comp.estado, comp.total = c.DESCONOCIDO, None
        comp.motivos.append(c.PARTICIPACION_DESCONOCIDA)
    comp.porcentaje_propio = pct
    return comp


def _moneda(comp: c.Componente) -> c.Componente:
    if comp.moneda != c.EUR and comp.estado == c.CONOCIDO:
        comp.estado = c.NO_APLICA
        comp.motivos.append(c.MONEDA_DISTINTA)
    return comp


# ------------------------------------------------------------------ propiedades
def propiedades(sesion, d: dt.date, yo: uuid.UUID | None) -> list[c.Componente]:
    props = _filas(sesion, "SELECT e.id, e.nombre, p.fecha_adquisicion, p.fecha_salida_patrimonio FROM gapto.entidades e "
                           "JOIN gapto.propiedades p ON p.entidad_id = e.id ORDER BY e.id")
    ids = [p[0] for p in props]
    parts = c.participaciones(sesion, "entidad_participaciones", "entidad_id", ids)
    vals: dict[uuid.UUID, list[tuple]] = {i: [] for i in ids}
    for f in _filas(sesion, "SELECT propiedad_entidad_id, fecha_valoracion, created_at, id, valor_total, moneda "
                            "FROM gapto.propiedad_valoraciones WHERE metodo = ANY(%s) AND fecha_valoracion IS NOT NULL "
                            "AND fecha_valoracion <= %s", (list(ESTIMADO), d)):
        vals.setdefault(f[0], []).append(f[1:])
    salida = []
    for pid, nombre, adq, salida_pat in props:
        if (adq is not None and adq > d) or (salida_pat is not None and salida_pat <= d):
            continue
        ultima = max(vals.get(pid, []), key=lambda v: (v[0], v[1], str(v[2])), default=None)
        comp = c.Componente("PROPIEDAD", pid, nombre, ultima[4] if ultima else c.EUR,
                            c.CONOCIDO if ultima else c.DESCONOCIDO, Decimal(ultima[3]) if ultima else None, None,
                            [] if ultima else [c.SIN_VALORACION],
                            {"fecha_valoracion": str(ultima[0])} if ultima else {})
        comp = _con_participacion(comp, c.porcentaje_propio(parts[pid], yo, d))
        if comp is not None:
            salida.append(_moneda(comp))
    return salida


# ------------------------------------------------------------------ cuentas
def saldo_cuenta(sesion, cuenta_id: uuid.UUID, d: dt.date) -> tuple[str, Decimal | None, str | None]:
    """(estado, saldo, motivo) de UNA cuenta en D con la frontera del ledger (R-T6-04)."""
    fila = sesion.uno(
        "SELECT c.saldo_apertura, c.fecha_inicio_ledger, c.saldo_apertura + coalesce((SELECT sum(m.importe) "
        "FROM gapto.movimientos_tesoreria m WHERE m.cuenta_id = c.id AND m.estado = 'ACTIVO' "
        "AND m.fecha_movimiento >= c.fecha_inicio_ledger AND m.fecha_movimiento <= %s), 0) "
        "FROM gapto.cuentas c WHERE c.id = %s", (d, cuenta_id))
    if fila is None or fila[0] is None or fila[1] is None:
        return c.DESCONOCIDO, None, c.APERTURA_DESCONOCIDA
    if d < fila[1]:
        return c.DESCONOCIDO, None, c.ANTES_DEL_LEDGER
    return c.CONOCIDO, Decimal(fila[2]), None


def cuentas(sesion, d: dt.date, yo: uuid.UUID | None, hoy: dt.date) -> list[c.Componente]:
    filas = _filas(sesion, "SELECT id, nombre, tipo, moneda, fecha_cierre, enabled FROM gapto.cuentas "
                           "WHERE computa_patrimonio ORDER BY id")
    parts = c.participaciones(sesion, "cuenta_participaciones", "cuenta_id", [f[0] for f in filas])
    salida = []
    for cid, nombre, tipo, moneda, cierre, enabled in filas:
        estado, saldo, motivo = saldo_cuenta(sesion, cid, d)
        detalle: dict[str, Any] = {"enabled": enabled}
        anomalias = []
        if cierre is not None and cierre <= d and saldo not in (None, c.CERO):
            anomalias.append(c.CUENTA_CERRADA_CON_SALDO)
        if d < hoy:
            anomalias.append(c.CRITERIO_ACTUAL)
        if anomalias:
            detalle["avisos"] = anomalias
        comp = c.Componente("CUENTA", cid, nombre, moneda, estado, saldo, None, [motivo] if motivo else [], detalle)
        comp = _con_participacion(comp, c.porcentaje_propio(parts[cid], yo, d))
        if comp is None:
            continue
        if tipo == TIPO_TARJETA:
            comp.estado, comp.motivos = c.MAS_ADELANTE, [c.TARJETA_FUERA]
        salida.append(_moneda(comp))
    return salida



# ------------------------------------------------------------------ financiaciones
def deuda_en(sesion, fid: uuid.UUID, d: dt.date) -> tuple[str, Decimal | None, str | None]:
    """(estado, deuda >= 0, motivo) de una financiacion en D (§3.4; frontera F04-D053 A1 hasta D)."""
    fila = sesion.uno(
        "SELECT f.saldo_principal_apertura, f.fecha_inicio_seguimiento, f.saldo_principal_apertura + coalesce(("
        "SELECT sum(e.importe_delta) FROM gapto.hecho_efectos e JOIN gapto.hechos_financieros h ON h.id = e.hecho_id "
        "AND h.estado = 'ACTIVO' AND h.fecha_hecho >= f.fecha_inicio_seguimiento AND h.fecha_hecho <= %s "
        "WHERE e.tipo_efecto = 'DEUDA' AND EXISTS (SELECT 1 FROM gapto.hecho_entidades x WHERE x.efecto_id = e.id "
        "AND x.entidad_id = f.entidad_id AND x.tipo_relacion = 'AFECTA_A')), 0) "
        "FROM gapto.financiaciones f WHERE f.entidad_id = %s", (d, fid))
    if fila is None or fila[0] is None or fila[1] is None:
        return c.DESCONOCIDO, None, c.APERTURA_DESCONOCIDA
    if d < fila[1]:
        return c.DESCONOCIDO, None, c.ANTES_DEL_SEGUIMIENTO
    return c.CONOCIDO, Decimal(fila[2]), None


def financiaciones(sesion, d: dt.date, yo: uuid.UUID | None) -> list[c.Componente]:
    filas = _filas(sesion, "SELECT e.id, e.nombre, f.moneda, f.fecha_inicio, f.tipo_financiacion, "
                           "f.financiador_actor_id FROM gapto.entidades e JOIN gapto.financiaciones f "
                           "ON f.entidad_id = e.id ORDER BY e.id")
    parts = c.participaciones(sesion, "entidad_participaciones", "entidad_id", [f[0] for f in filas])
    salida = []
    for fid, nombre, moneda, inicio, tipo, financiador in filas:
        if inicio is not None and inicio > d:
            continue
        estado, deuda, motivo = deuda_en(sesion, fid, d)
        comp = c.Componente("FINANCIACION", fid, nombre, moneda, estado, None if deuda is None else -deuda, None,
                            [motivo] if motivo else [],
                            {"tipo_financiacion": tipo, "financiador_actor_id": None if financiador is None
                             else str(financiador)})
        comp = _con_participacion(comp, c.porcentaje_propio(parts[fid], yo, d))
        if comp is not None:
            salida.append(_moneda(comp))
    return salida


# ------------------------------------------------------------------ posiciones
def _hechos_de_posicion(sesion, pid: uuid.UUID) -> list[uuid.UUID]:
    return [f[0] for f in _filas(sesion, "SELECT DISTINCT hecho_id FROM gapto.hecho_entidades WHERE entidad_id = %s",
                                 (pid,))]


def _es_renta(sesion, hechos: list[uuid.UUID]) -> bool:
    from app.services.previsiones_service import es_cobro_de_renta   # identidad D1 unica (RN-16a), solo lectura
    return any(es_cobro_de_renta(sesion, h) for h in hechos)


def saldo_posicion(sesion, pid: uuid.UUID, tipo: str, d: dt.date) -> Decimal:
    fila = sesion.uno(
        "SELECT coalesce(sum(ef.importe_delta), 0) FROM gapto.hecho_entidades v "
        "JOIN gapto.derechos_obligaciones_financieras p ON p.entidad_id = v.entidad_id "
        "JOIN gapto.hecho_efectos ef ON ef.id = v.efecto_id JOIN gapto.hechos_financieros h ON h.id = ef.hecho_id "
        "WHERE v.entidad_id = %s AND v.efecto_id IS NOT NULL AND ef.tipo_efecto = %s AND h.estado = 'ACTIVO' "
        "AND h.fecha_hecho >= p.fecha_inicio_seguimiento AND h.fecha_hecho <= %s", (pid, DELTA_COMPATIBLE[tipo], d))
    return Decimal(fila[0])


def _nace_de(sesion, hechos: list[uuid.UUID], entidades: set[uuid.UUID], cuentas_: set[uuid.UUID]) -> bool:
    if not hechos:
        return False
    if entidades and _filas(sesion, "SELECT 1 FROM gapto.hecho_entidades WHERE hecho_id = ANY(%s) AND entidad_id = "
                                    "ANY(%s) AND tipo_relacion IN ('AFECTA_A', 'RELACIONADO_CON') LIMIT 1",
                            (hechos, list(entidades))):
        return True
    return bool(cuentas_) and bool(_filas(
        sesion, "SELECT 1 FROM gapto.hecho_movimientos_tesoreria c JOIN gapto.movimientos_tesoreria m "
                "ON m.id = c.movimiento_tesoreria_id WHERE c.hecho_id = ANY(%s) AND m.cuenta_id = ANY(%s) LIMIT 1",
        (hechos, list(cuentas_))))


def posiciones(sesion, d: dt.date, yo: uuid.UUID | None, hoy: dt.date, *, rentas_expuestas: bool,
               props: list[c.Componente], ctas: list[c.Componente], fins: list[c.Componente]
               ) -> tuple[list[c.Componente], list[dict[str, Any]]]:
    """(componentes, deduplicadas). `props`, `ctas` y `fins` son los del perimetro P (para M-16 y la deduplicacion)."""
    filas = _filas(sesion, "SELECT e.id, e.nombre, p.tipo, p.contraparte_actor_id, p.moneda, p.saldo_apertura, "
                           "p.fecha_inicio_seguimiento, p.estado, p.fecha_cierre FROM gapto.entidades e "
                           "JOIN gapto.derechos_obligaciones_financieras p ON p.entidad_id = e.id ORDER BY e.id")
    parts = c.participaciones(sesion, "entidad_participaciones", "entidad_id", [f[0] for f in filas])
    # cotitulares (no yo) de las propiedades y cuentas de P en D (M-16)
    p_props = {x.id for x in props}
    p_ctas = {x.id for x in ctas}
    cot_e = c.participaciones(sesion, "entidad_participaciones", "entidad_id", list(p_props))
    cot_c = c.participaciones(sesion, "cuenta_participaciones", "cuenta_id", list(p_ctas))
    financiadores = {uuid.UUID(x.detalle["financiador_actor_id"]): x.id for x in fins
                     if x.detalle.get("financiador_actor_id")}
    componentes, deduplicadas = [], []
    for pid, nombre, tipo, contraparte, moneda, apertura, inicio, estado, cierre in filas:
        if estado == "CERRADA" and cierre is not None and cierre <= d:
            continue
        if estado == "CERRADA" and cierre is None and d >= hoy:
            continue
        hechos = _hechos_de_posicion(sesion, pid)
        signo = 1 if tipo == "DERECHO_COBRO" else -1
        motivos: list[str] = []
        if apertura is None or inicio is None:
            est, total, motivos = c.DESCONOCIDO, None, [c.APERTURA_DESCONOCIDA]
        elif inicio > d:
            continue
        elif estado == "CERRADA" and cierre is None:
            est, total, motivos = c.DESCONOCIDO, None, [c.CIERRE_SIN_FECHA]
        else:
            est, total = c.CONOCIDO, signo * (Decimal(apertura) + saldo_posicion(sesion, pid, tipo, d))
        comp = c.Componente("POSICION", pid, nombre, moneda, est, total, None, motivos,
                            {"tipo": tipo, "contraparte_actor_id": None if contraparte is None else str(contraparte)})
        # Las posiciones las crean los writers como derecho u obligacion DEL OWNER (no escriben participaciones): sin
        # filas, la posicion es del owner al 100 %. Con filas (p. ej. una carga externa), mandan ellas.
        pct = c.porcentaje_propio(parts[pid], yo, d) if parts[pid] else c.CIEN
        comp = _con_participacion(comp, pct)
        if comp is None:
            continue
        if not rentas_expuestas and _es_renta(sesion, hechos):
            componentes.append(c.no_expuesto(tipo))         # 17e-1: ANTES de la deduplicacion; O-E4-01 (13p-3): solo marca «no exhaustivo»
            continue
        if tipo == "OBLIGACION_PAGO" and contraparte in financiadores and _filas(
                sesion, "SELECT 1 FROM gapto.hecho_entidades WHERE hecho_id = ANY(%s) AND entidad_id = %s LIMIT 1",
                (hechos, financiadores[contraparte])):
            deduplicadas.append({"id": str(pid), "nombre": nombre, "motivo": DEDUPLICADA,
                                 "financiacion_id": str(financiadores[contraparte])})
            continue
        ent = {e for e in p_props if any(a == contraparte and c.vigente(desde, hasta, d)
                                         for a, _p, desde, hasta in cot_e.get(e, []))}
        cts = {k for k in p_ctas if any(a == contraparte and c.vigente(desde, hasta, d)
                                        for a, _p, desde, hasta in cot_c.get(k, []))}
        if contraparte != yo and (ent or cts) and _nace_de(sesion, hechos, ent, cts):
            comp.detalle["eliminada_en_total"] = True
        componentes.append(_moneda(comp))
    return componentes, deduplicadas


# ------------------------------------------------------------------ agregado
def _base(componentes: list[c.Componente], base: str) -> list[c.Componente]:
    if base == c.TOTAL:
        return [x for x in componentes if not x.detalle.get("eliminada_en_total")]
    return componentes


def neto(sesion, d: dt.date, hoy: dt.date, *, rentas_expuestas: bool) -> dict[str, Any]:
    """L-PAT-A. Se llama dentro de la transaccion de foto (REPEATABLE READ READ ONLY) de la pantalla."""
    if d > hoy:
        return {"fecha": str(d), "hoy": str(hoy), "estado": c.NO_APLICA, "motivo": "NO_OBSERVADO", "reglas": REGLAS}
    yo = c.actor_self(sesion)
    props = propiedades(sesion, d, yo)
    ctas = cuentas(sesion, d, yo, hoy)
    fins = financiaciones(sesion, d, yo)
    poss, dedup = posiciones(sesion, d, yo, hoy, rentas_expuestas=rentas_expuestas, props=props, ctas=ctas, fins=fins)
    todos = props + ctas + fins + poss
    bases = {}
    for base in c.BASES:
        comps = _base(todos, base)
        bases[base] = {
            "neto": c.agregado_json(c.agregar(comps, base)),
            "propiedades": c.agregado_json(c.agregar([x for x in comps if x.tipo == "PROPIEDAD"], base, vacio=c.NO_APLICA)),
            "cuentas": c.agregado_json(c.agregar([x for x in comps if x.tipo == "CUENTA"], base, vacio=c.NO_APLICA)),
            "deudas": c.agregado_json(c.agregar([x for x in comps if x.tipo == "FINANCIACION"], base, vacio=c.NO_APLICA)),
            "posiciones": c.agregado_json(c.agregar([x for x in comps if x.tipo == "POSICION"], base, vacio=c.NO_APLICA)),
        }
    return {"fecha": str(d), "hoy": str(hoy), "reglas": REGLAS, "moneda": c.EUR, "bases": bases,
            "componentes": [x.json() for x in todos if not x.oculto], "deduplicadas": dedup,
            "no_incluidos": ni.construir(todos)}
