# ============================================================
# GAPTO MOBILE 2027
# Fichero: financiaciones.py
# Ruta: backend/app/patrimonio/vistas/financiaciones.py
# Descripcion: L-FIN-LIST y L-FIN-ID · seccion E «Mis deudas» (E1, E2, E8-E12; contrato tanda A §A3.2 y §A3.2 bis
#   L-FIN; decision 04i). Solo lectura como gapto_runtime con RLS; cualquier tipo de financiacion (no solo HIPOTECA
#   por propiedad). NO reutiliza L-HIP para «tu parte» ni para «Intereses 12 m» (R-T6-03): L-HIP da el plan al 100 %.
#   - Deuda viva = la de la deuda real a hoy (stocks.deuda_en: apertura + Σ efectos DEUDA desde el seguimiento), no la
#     del plan. Apertura NULL o antes del seguimiento: DESCONOCIDO, nunca 0.
#   - Mi parte = deuda x participacion propia de la financiacion vigente hoy (entidad_participaciones); sin filas
#     vigentes: DESCONOCIDO (D8-H), nunca 100 %.
#   - Intereses 12 m (04i, AJ-TAD2-02) = Σ del componente de interes de las cuotas REALMENTE pagadas cuya fecha de pago
#     (fecha de la realidad confirmada: el movimiento ACTIVO conciliado; sin movimiento, la fecha del hecho) cae en
#     (hoy - 12 meses, hoy], aritmetica de calendario con recorte al ultimo dia valido. Pagos de dos formas:
#       2027: cuota -> prevision -> prevision_hechos -> hecho ACTIVO; interes = sus efectos GASTO.
#       legacy V3: hecho ACTIVO con vinculo de HECHO (efecto_id NULL) RELACIONADO_CON la financiacion; interes = sus
#       efectos GASTO (rol financiacion_intereses de RV3 P5).
#     Nunca intereses previstos. Solo pagos con fecha >= fecha_inicio_seguimiento (frontera). Mi parte de cada pago =
#     interes x participacion de la financiacion vigente en la FECHA DEL PAGO; sin ella, ese pago es desconocido.
#     Falta de historia dentro de la ventana (seguimiento posterior al primer dia de la ventana y prestamo anterior al
#     seguimiento, o seguimiento desconocido): C-03 con causa -> PARCIAL si hay subtotal de pagos conocidos,
#     DESCONOCIDO si no hay base. No se construye un 0 con pagos de cobertura desconocida.
#   - Terminadas (E5): estado CERRADA. Vivienda vinculada (E6): «Mas adelante» (PAT-D, tren 2).
# Version: 0.1.0 (F06 0912L tanda A · A3)
# Version: 0.4.0 (F06 1220 INTERESES · decision 17ay-a; sin DDL): «Intereses 12 m» sale del cuadro de amortizacion V3 ya
#   cargado. (1) `pagos_de_intereses` devuelve el ORIGEN de cada pago (2027 / LEGACY_V3). (2) La frontera de seguimiento
#   (04i, AJ-TAD2-02) se quita SOLO para pagos legacy V3 de financiaciones con CUADRO que cubre la ventana
#   (`cuadro_legacy`): ahi la historia es completa porque V3 marca cada cuota pagada o no. (3) Cobertura por cuota: cada
#   cuota del cuadro vencida en la ventana y anterior al seguimiento, con interes previsto > 0, debe tener su pago legacy
#   (hecho de capital o de intereses con fecha_hecho = vencimiento); si falta, PARCIAL con el motivo nuevo
#   CUOTA_VENCIDA_SIN_PAGO_REGISTRADO (DESCONOCIDO si no hay ningun pago conocido), nunca un 0 inventado. Sin cuadro
#   (o cuadro que no cubre el inicio de la ventana) se mantiene el comportamiento anterior (HISTORIA_INCOMPLETA...). La
#   fecha del pago legacy es la del vencimiento (la fecha de pago real solo vive en el ledger de P5): aproximacion
#   documentada. (4) `cuotas_pagadas` cuenta tambien el capital hecho: una cuota legacy pagada se cuenta una vez por su
#   fecha (hecho de intereses o de capital), de modo que las cuotas sin interes ya cuentan (59 de 96 -> 96 de 96).
# Version: 0.3.0 (F06 1220 SRV-1 · decision 17ae): `listar` y `ficha` anaden `cuotas_pagadas` ({pagadas, total} o None) por
#   `cuotas_pagadas()`: cuotas del cuadro con prevision REALIZADA + pagos legacy V3 (hecho ACTIVO con vinculo de HECHO
#   RELACIONADO_CON la financiacion y efecto GASTO de intereses) que no cuelgan de una cuota 2027. Sin cuadro de cuotas y
#   sin pagos: None (el cliente pinta «—» con su causa; nunca 0 inventado). ADITIVO: ninguna clave anterior cambia.
# Version: 0.2.0 (F06 1217i PAT · fichas 01, 09 y 11; contrato de lectores PAT v0.9): `listar` anade `cuota_proxima` y el
#   orden E4; `ficha` anade `actividad[].importe_hecho` y `componentes[]` (atribucion del efecto) y `condiciones` /
#   `revisar_tipo`. Todo ADITIVO: ninguna clave anterior cambia. Calculo puro en `financiaciones_v2.py`.
# ============================================================

from __future__ import annotations

import calendar
import datetime as dt
import uuid
from decimal import Decimal
from typing import Any

from app.hipotecas import lecturas as lhip
from app.patrimonio.vistas import comun as c
from app.patrimonio.vistas import financiaciones_v2 as v2
from app.patrimonio.vistas import stocks

FALTA_HISTORIA = "HISTORIA_INCOMPLETA_EN_LA_VENTANA"
SEGUIMIENTO_DESCONOCIDO = "SEGUIMIENTO_DESCONOCIDO"
VIVIENDA_PAT_D = "PAT_D_TREN_2"


def menos_meses(d: dt.date, meses: int) -> dt.date:
    total = d.year * 12 + (d.month - 1) - meses
    anio, mes = divmod(total, 12)
    return dt.date(anio, mes + 1, min(d.day, calendar.monthrange(anio, mes + 1)[1]))


def _filas(sesion, sql: str, params: tuple = ()) -> list[tuple]:
    with sesion.conexion.cursor() as cur:
        cur.execute(sql, params)
        return cur.fetchall()


LEGACY_V3 = "LEGACY_V3"
ORIGEN_2027 = "2027"
CUOTA_SIN_PAGO = "CUOTA_VENCIDA_SIN_PAGO_REGISTRADO"

# Hechos legacy V3 de una financiacion (P5, R02-Q1), parametro %s = financiacion: pago de intereses (vinculo de HECHO
# RELACIONADO_CON y efecto GASTO) o pago de capital (GENERACION_DERECHO_OBLIGACION, vinculo AFECTA_A a su efecto DEUDA
# negativo). Una cuota pagada deja uno o los dos, ambos con fecha_hecho = vencimiento de la cuota.
SQL_HECHOS_CUOTA_LEGACY = (
    "SELECT v.hecho_id FROM gapto.hecho_entidades v WHERE v.entidad_id = %s AND v.efecto_id IS NULL "
    "AND v.tipo_relacion = 'RELACIONADO_CON' AND EXISTS (SELECT 1 FROM gapto.hecho_efectos e "
    "WHERE e.hecho_id = v.hecho_id AND e.tipo_efecto = 'GASTO') "
    "UNION SELECT v.hecho_id FROM gapto.hecho_entidades v JOIN gapto.hecho_efectos e ON e.id = v.efecto_id "
    "JOIN gapto.hechos_financieros hc ON hc.id = v.hecho_id JOIN gapto.tipos_hecho t ON t.id = hc.tipo_hecho_id "
    "WHERE v.entidad_id = %s AND v.tipo_relacion = 'AFECTA_A' AND e.tipo_efecto = 'DEUDA' AND e.importe_delta < 0 "
    "AND t.codigo = 'GENERACION_DERECHO_OBLIGACION'")


def pagos_de_intereses(sesion, fid: uuid.UUID) -> list[tuple[dt.date, Decimal, uuid.UUID, str]]:
    """[(fecha_pago, interes, hecho_id, origen)] de los pagos REALES de la financiacion (2027 y legacy), sin duplicar
    hecho. origen = '2027' si el hecho cuelga de una cuota por su prevision; si no, 'LEGACY_V3'."""
    filas = _filas(
        sesion,
        "WITH h2027 AS (SELECT DISTINCT ph.hecho_id FROM gapto.financiacion_cuotas q "
        "  JOIN gapto.prevision_hechos ph ON ph.prevision_id = q.prevision_id WHERE q.financiacion_entidad_id = %s), "
        "legacy AS (SELECT DISTINCT v.hecho_id FROM gapto.hecho_entidades v WHERE v.entidad_id = %s "
        "  AND v.efecto_id IS NULL AND v.tipo_relacion = 'RELACIONADO_CON'), "
        "todos AS (SELECT hecho_id FROM h2027 UNION SELECT hecho_id FROM legacy) "
        "SELECT h.id, coalesce((SELECT min(m.fecha_movimiento) FROM gapto.hecho_movimientos_tesoreria x "
        "  JOIN gapto.movimientos_tesoreria m ON m.id = x.movimiento_tesoreria_id AND m.estado = 'ACTIVO' "
        "  WHERE x.hecho_id = h.id), h.fecha_hecho), "
        "  (SELECT sum(e.importe_delta) FROM gapto.hecho_efectos e WHERE e.hecho_id = h.id AND e.tipo_efecto = 'GASTO'), "
        "  CASE WHEN h.id IN (SELECT hecho_id FROM h2027) THEN '2027' ELSE 'LEGACY_V3' END "
        "FROM todos t JOIN gapto.hechos_financieros h ON h.id = t.hecho_id AND h.estado = 'ACTIVO' ORDER BY 2, 1",
        (fid, fid))
    return [(f[1], Decimal(f[2]), f[0], f[3]) for f in filas if f[2] is not None]


def cuadro_legacy(sesion, fid: uuid.UUID, desde_excl: dt.date, hoy: dt.date, seguimiento: dt.date,
                  inicio: dt.date | None) -> int | None:
    """17ay-a: None si la financiacion NO tiene un cuadro que cubra el inicio de la ventana (sin cuadro, o cuadro cuya
    primera cuota es posterior al primer dia de la ventana siendo el prestamo anterior a ella: historia incompleta).
    Si lo tiene: numero de cuotas del cuadro vencidas en (desde_excl, hoy], anteriores al seguimiento, con interes
    previsto > 0 y SIN pago registrado (ni hecho legacy de capital o de intereses con fecha_hecho = vencimiento, ni
    prevision REALIZADA). 0 = cobertura completa."""
    primer_dia = desde_excl + dt.timedelta(days=1)
    n, primera = sesion.uno("SELECT count(*), min(fecha_vencimiento) FROM gapto.financiacion_cuotas "
                            "WHERE financiacion_entidad_id = %s", (fid,))
    if int(n) == 0 or not (primera <= primer_dia or (inicio is not None and inicio >= primer_dia)):
        return None
    sin_pago = sesion.uno(
        "SELECT count(*) FROM gapto.financiacion_cuotas q WHERE q.financiacion_entidad_id = %s "
        "AND q.fecha_vencimiento > %s AND q.fecha_vencimiento <= %s AND q.fecha_vencimiento < %s "
        "AND coalesce(q.interes_previsto, 0) > 0 "
        "AND NOT EXISTS (SELECT 1 FROM gapto.previsiones p WHERE p.id = q.prevision_id AND p.estado = 'REALIZADA') "
        "AND NOT EXISTS (SELECT 1 FROM gapto.hechos_financieros h WHERE h.estado = 'ACTIVO' "
        f"AND h.fecha_hecho = q.fecha_vencimiento AND h.id IN ({SQL_HECHOS_CUOTA_LEGACY}))",
        (fid, desde_excl, hoy, seguimiento, fid, fid))[0]
    return int(sin_pago)


def intereses_12m(sesion, fid: uuid.UUID, hoy: dt.date, yo: uuid.UUID | None) -> dict[str, Any]:
    fila = sesion.uno("SELECT fecha_inicio_seguimiento, fecha_inicio, moneda FROM gapto.financiaciones "
                      "WHERE entidad_id = %s", (fid,))
    seguimiento, inicio, moneda = fila
    desde_excl = menos_meses(hoy, 12)
    primer_dia = desde_excl + dt.timedelta(days=1)
    parts = c.participaciones(sesion, "entidad_participaciones", "entidad_id", [fid])[fid]
    motivos: list[str] = []
    if moneda != c.EUR:
        return {"estado": c.NO_APLICA, "total": None, "mi_parte": None, "motivos": [c.MONEDA_DISTINTA],
                "ventana": [str(primer_dia), str(hoy)]}
    cuadro: int | None = None                        # cuotas vencidas sin pago registrado; None = sin cuadro util
    if seguimiento is None:
        motivos.append(SEGUIMIENTO_DESCONOCIDO)
    elif seguimiento > primer_dia and (inicio is None or inicio < seguimiento):
        cuadro = cuadro_legacy(sesion, fid, desde_excl, hoy, seguimiento, inicio)
        if cuadro is None:
            motivos.append(FALTA_HISTORIA)
        elif cuadro > 0:
            motivos.append(CUOTA_SIN_PAGO)
    total, mia, n, n_mia = c.CERO, c.CERO, 0, 0
    for fecha, interes, _h, origen in pagos_de_intereses(sesion, fid):
        antes_de_seguimiento = seguimiento is not None and fecha < seguimiento
        if not (desde_excl < fecha <= hoy) or (antes_de_seguimiento and not (cuadro is not None and origen == LEGACY_V3)):
            continue
        n += 1
        total += interes
        pct = c.porcentaje_propio(parts, yo, fecha)
        if pct is not None:
            n_mia += 1
            mia += interes * pct / c.CIEN
    base_desconocida = seguimiento is None or (motivos and n == 0)
    if base_desconocida:
        return {"estado": c.DESCONOCIDO, "total": None, "mi_parte": None, "motivos": motivos,
                "ventana": [str(primer_dia), str(hoy)]}
    estado_total = c.PARCIAL if motivos else c.CONOCIDO
    if n_mia < n:                                          # algun pago sin participacion en su fecha
        motivos_mia = sorted(set(motivos) | {c.PARTICIPACION_DESCONOCIDA})
        estado_mia = c.PARCIAL if n_mia else c.DESCONOCIDO
    else:
        motivos_mia, estado_mia = motivos, estado_total
    return {"estado": estado_total, "total": c.centimos(total), "motivos": motivos,
            "mi_parte": {"estado": estado_mia, "importe": None if estado_mia == c.DESCONOCIDO else c.centimos(mia),
                         "motivos": motivos_mia},
            "pagos": n, "ventana": [str(primer_dia), str(hoy)]}


def cuotas_pagadas(sesion, fid: uuid.UUID) -> dict[str, int | None] | None:
    """17ae: {pagadas, total} de la financiacion o None si no hay dato (sin cuadro de cuotas y sin pagos conocidos).
    pagadas = cuotas del cuadro con prevision REALIZADA + cuotas legacy V3 pagadas no ligadas a una cuota 2027 (cada
    cuota V3 pagada deja un hecho de capital y/o uno de intereses con fecha_hecho = su vencimiento: se cuenta una vez por
    fecha, de modo que una cuota sin interes tambien cuenta; 17ay-a).
    total = cuotas del cuadro (None si no hay cuadro). Sin frontera de seguimiento: es un contador historico."""
    total, realizadas = sesion.uno(
        "SELECT count(*), count(*) FILTER (WHERE p.estado = 'REALIZADA') FROM gapto.financiacion_cuotas q "
        "LEFT JOIN gapto.previsiones p ON p.id = q.prevision_id WHERE q.financiacion_entidad_id = %s", (fid,))
    legacy = sesion.uno(
        "SELECT count(DISTINCT h.fecha_hecho) FROM gapto.hechos_financieros h WHERE h.estado = 'ACTIVO' "
        f"AND h.id IN ({SQL_HECHOS_CUOTA_LEGACY}) "
        "AND NOT EXISTS (SELECT 1 FROM gapto.financiacion_cuotas q JOIN gapto.prevision_hechos ph "
        "ON ph.prevision_id = q.prevision_id WHERE q.financiacion_entidad_id = %s AND ph.hecho_id = h.id)",
        (fid, fid, fid))[0]
    pagadas = int(realizadas) + int(legacy)
    if int(total) == 0 and pagadas == 0:
        return None
    return {"pagadas": pagadas, "total": int(total) if int(total) > 0 else None}


def _resumen(sesion, fila: tuple, hoy: dt.date, yo: uuid.UUID | None, parts: list[tuple]) -> dict[str, Any]:
    fid, nombre, row_version, tipo, estado, capital, inicio, fin, financiador, moneda = fila
    est, deuda, motivo = stocks.deuda_en(sesion, fid, hoy)
    pct = c.porcentaje_propio(parts, yo, hoy)
    if est == c.CONOCIDO and moneda != c.EUR:
        est, motivo = c.NO_APLICA, c.MONEDA_DISTINTA
    mia_est = est if pct is not None else c.DESCONOCIDO
    return {
        "financiacion_id": str(fid), "nombre": nombre, "row_version": row_version, "tipo_financiacion": tipo,
        "estado": estado, "terminada": estado == "CERRADA", "moneda": moneda,
        "financiador": lhip._financiador(sesion, financiador),
        "capital_contratado": c.centimos(None if capital is None else Decimal(capital)),
        "fecha_inicio": inicio, "fecha_fin_prevista": fin,
        "porcentaje_propio": None if pct is None else str(pct),
        "deuda": {"estado": est, "total": c.centimos(deuda), "motivos": [motivo] if motivo else [],
                  "mi_parte": {"estado": mia_est,
                               "importe": None if mia_est != c.CONOCIDO or deuda is None else c.centimos(
                                   deuda * pct / c.CIEN),
                               "motivos": ([motivo] if motivo else []) + ([] if pct is not None
                                                                          else [c.PARTICIPACION_DESCONOCIDA])}},
        "intereses_12m": intereses_12m(sesion, fid, hoy, yo),
        "cuotas_pagadas": cuotas_pagadas(sesion, fid),
        "vivienda": {"estado": c.MAS_ADELANTE, "motivo": VIVIENDA_PAT_D},
    }


SQL_FIN = ("SELECT e.id, e.nombre, e.row_version, f.tipo_financiacion, f.estado, f.capital_original_contratado, "
           "f.fecha_inicio, f.fecha_vencimiento_final_prevista, f.financiador_actor_id, f.moneda "
           "FROM gapto.entidades e JOIN gapto.financiaciones f ON f.entidad_id = e.id")


def listar(sesion, hoy: dt.date) -> dict[str, Any]:
    """E1/E2: financiaciones con participacion propia > 0 hoy (o desconocida, marcada) y las terminadas aparte."""
    yo = c.actor_self(sesion)
    filas = _filas(sesion, SQL_FIN + " ORDER BY e.nombre, e.id")
    parts = c.participaciones(sesion, "entidad_participaciones", "entidad_id", [f[0] for f in filas])
    items = []
    for f in filas:
        pct = c.porcentaje_propio(parts[f[0]], yo, hoy)
        if pct is not None and pct <= 0:
            continue
        item = _resumen(sesion, f, hoy, yo, parts[f[0]])
        item["cuota_proxima"] = v2.cuota_proxima(lhip._cuotas(sesion, f[0]), parts[f[0]], yo, hoy,
                                                 moneda=item["moneda"], terminada=item["terminada"])
        items.append(item)
    vivas = v2.ordenar_e4([i for i in items if not i["terminada"]])
    comps = [c.Componente("FINANCIACION", uuid.UUID(i["financiacion_id"]), i["nombre"], i["moneda"],
                          i["deuda"]["estado"], None if i["deuda"]["total"] is None else Decimal(i["deuda"]["total"]),
                          None if i["porcentaje_propio"] is None else Decimal(i["porcentaje_propio"]),
                          list(i["deuda"]["motivos"]))
             for i in vivas]
    for comp in comps:
        if comp.porcentaje_propio is None and comp.estado == c.CONOCIDO:
            comp.motivos.append(c.PARTICIPACION_DESCONOCIDA)
    return {"hoy": str(hoy), "moneda": c.EUR,
            "total_deuda": {b: c.agregado_json(_agregar_deuda(comps, b)) for b in c.BASES},
            "financiaciones": vivas, "terminadas": [i for i in items if i["terminada"]]}


def _agregar_deuda(comps: list[c.Componente], base: str) -> dict[str, Any]:
    """En Mi parte una participacion desconocida hace al componente desconocido (no 100 %)."""
    if base == c.MI_PARTE:
        comps = [c.Componente(x.tipo, x.id, x.nombre, x.moneda,
                              c.DESCONOCIDO if x.porcentaje_propio is None else x.estado, x.total,
                              x.porcentaje_propio, x.motivos) for x in comps]
    return c.agregar(comps, base, vacio=c.NO_APLICA)


def ficha(sesion, fid: uuid.UUID, hoy: dt.date) -> dict[str, Any] | None:
    """E8-E12: Resumen, Cuotas, Actividad y Mas de una financiacion (None si no es visible)."""
    fila = sesion.uno(SQL_FIN + " WHERE e.id = %s", (fid,))
    if fila is None:
        return None
    yo = c.actor_self(sesion)
    parts = c.participaciones(sesion, "entidad_participaciones", "entidad_id", [fid])[fid]
    resumen = _resumen(sesion, fila, hoy, yo, parts)
    cuotas = []
    for numero, venc, total, interes, cap, _v, prevision_id, estado_prev, cuenta, hecho_pago in lhip._cuotas(sesion, fid):
        cuotas.append({"numero": numero, "vencimiento": venc, "cuota": c.centimos(_d(total)),
                       "interes": c.centimos(_d(interes)), "capital": c.centimos(_d(cap)),
                       "estado": lhip._estado_cuota(estado_prev, venc, hoy), "prevision_id": prevision_id,
                       "cuenta_cargo_id": cuenta, "hecho_pago_id": hecho_pago if estado_prev == "REALIZADA" else None})
    actividad = [{"hecho_id": h, "fecha": f, "concepto": con, "importe": c.centimos(_d(imp)), "tipo_hecho": th,
                  "importe_hecho": c.centimos(_d(imp)), "componentes": v2.componentes_hecho(_efectos_de(sesion, h, yo))}
                 for h, f, con, imp, th in _filas(
                     sesion,
                     "SELECT DISTINCT h.id, h.fecha_hecho, h.concepto, h.importe_total, t.codigo "
                     "FROM gapto.hechos_financieros h JOIN gapto.tipos_hecho t ON t.id = h.tipo_hecho_id "
                     "WHERE h.estado = 'ACTIVO' AND (EXISTS (SELECT 1 FROM gapto.hecho_entidades v WHERE "
                     "v.hecho_id = h.id AND v.entidad_id = %s) OR EXISTS (SELECT 1 FROM gapto.financiacion_cuotas q "
                     "JOIN gapto.prevision_hechos ph ON ph.prevision_id = q.prevision_id WHERE "
                     "q.financiacion_entidad_id = %s AND ph.hecho_id = h.id)) ORDER BY h.fecha_hecho DESC, h.id",
                     (fid, fid))]
    return {**resumen, "cuotas": cuotas, "actividad": actividad,
            **v2.condiciones(lhip._versiones(sesion, fid), hoy),
            "mas": {"banco": resumen["financiador"], "nombre": resumen["nombre"], "row_version": resumen["row_version"],
                    "titularidad": lhip._titularidad_prestamo(sesion, fid),
                    "condiciones": lhip._versiones(sesion, fid)}}


def _efectos_de(sesion, hecho_id: uuid.UUID, yo: uuid.UUID | None) -> list[tuple]:
    """(tipo_efecto, importe_delta, estado_atribucion, atribuido_al_actor_propio) de cada efecto del hecho."""
    filas = _filas(sesion,
                  "SELECT e.tipo_efecto, e.importe_delta, e.estado_atribucion, "
                  "(SELECT coalesce(sum(a.importe_atribuido), 0) FROM gapto.efecto_atribuciones a "
                  "WHERE a.efecto_id = e.id AND a.actor_id = %s) "
                  "FROM gapto.hecho_efectos e WHERE e.hecho_id = %s ORDER BY e.id", (yo, hecho_id))
    if yo is None:                                  # actor propio desconocido: atribucion desconocida, no 0
        return [(t, d, e, None) for t, d, e, _m in filas]
    return filas


def _d(valor: Any) -> Decimal | None:
    return None if valor is None else Decimal(valor)
