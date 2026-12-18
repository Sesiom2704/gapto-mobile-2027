# ============================================================
# GAPTO MOBILE 2027
# Fichero: boton_cuota.py
# Ruta: backend/app/hipotecas/boton_cuota.py
# Descripcion: F06 TU-F06 B7 · UXF C1 · P11 (contrato C1 v0.9 §4 C1-S3, §5, §6, §14, §18.2, §19.1, §21.1, §21.3;
#   mandato C1 v1.1 d486a049…). Lectura del DETALLE de la prevision de una cuota hipotecaria: clasificacion,
#   identidad (`cuota_ref`), disponibilidad de la accion de NAVEGACION `pagar_cuota` y su motivo, y el estado de la
#   prevision con sus vinculos activos, todo en UNA sola sentencia SQL (una instantanea; §14.4, §18.2, §19.1 punto 1).
#   SOLO LECTURA, sin locks, sin transaccion propia ni cambio de aislamiento: no es una segunda autoridad de negocio.
#   El unico escritor sigue siendo W-HIP-02 (`pago.pagar`), que revalida todas sus guardas bajo sus locks (§6).
#   - Clasificacion «es prevision de una cuota» = existe al menos una fila de `financiacion_cuotas` con ese
#     `prevision_id` (mismo predicado que `es_prevision_de_cuota`). Cero filas = ordinaria (sin campos nuevos).
#   - Identidad valida (`cuota_ref` no nulo) = exactamente una fila, financiacion HIPOTECA y UNA propiedad por
#     GARANTIZADA_POR (el vinculo de L-HIP). Si no: `cuota_ref` nulo y `pagar_cuota` no disponible (fail-closed).
#   - Multiplicidad (§21.3, KO-SWIPE «solo ACTIVAS»): `hipotecas.multiplicidad` (count_activas = 1 y unica activa = la de
#     la cuota); las CERRADAS no cuentan; nunca se elige. Ver tabla S-xx de la enmienda C1 v0.9.
#   - Predicado PROPIO del boton (§6; no reutiliza `_swipe_disponible`): prevision ABIERTA, financiacion ACTIVA con
#     apertura conocida y `primera_no_realizada == numero_cuota` (D14: LEFT JOIN cuota -> prevision e
#     `IS DISTINCT FROM 'REALIZADA'`; una cuota anterior sin prevision cuenta como no realizada). No exige
#     vencimiento <= hoy, cuenta de cargo ni ausencia de dudas.
#   - Precedencia: terminal (estado != ABIERTA, tambien ambigua) > identidad > multiplicidad > financiacion no
#     ACTIVA o legacy > D14.
# Version: 0.1.0 (F06 TU-F06 B7 · UXF C1 · P11; mandato C1 v1.1)
# Version: 0.2.0 (F06-17 KO-SWIPE, decision 17i; enmienda C1 «solo ACTIVAS» v0.9): multiplicidad solo con ACTIVAS (modulo
#   `multiplicidad`); columnas nuevas AL FINAL de la fila (N_BASE + 15..17); `n_hips` ya no decide la guarda.
# ============================================================

from __future__ import annotations

import datetime as dt
import json
import uuid
from decimal import Decimal
from typing import Any

from app.core.unidad_trabajo import SesionMotor
from app.hipotecas import multiplicidad

#: Literales (contrato C1 §6 y §21.1; 09u-2/09u-3).
MOTIVO_TERMINAL = "Esta previsión ya no está pendiente: aquí solo se consulta."
MOTIVO_SIN_IDENTIDAD = "No se puede abrir el pago de esta cuota ahora."
MOTIVO_NO_ADMITE = "Esta hipoteca no admite pagos ahora."
CODIGO_TERMINAL = "PREVISION_TERMINAL"
CODIGO_SIN_IDENTIDAD = "IDENTIDAD_NO_ACREDITADA"
CODIGO_VARIAS = "VARIAS_HIPOTECAS"
CODIGO_NO_ADMITE = "HIPOTECA_NO_ADMITE_PAGOS"
CODIGO_ANTERIOR = "CUOTA_ANTERIOR_PENDIENTE"

#: Columnas que esta lectura anade a la fila del detalle (despues de las de `_COLUMNAS` de previsiones/lecturas.py).
_CUOTA = (
    "WITH cq AS (SELECT q.financiacion_entidad_id AS fid, q.numero_cuota, q.fecha_vencimiento "
    "            FROM gapto.financiacion_cuotas q WHERE q.prevision_id = %(p)s), "
    "uno AS (SELECT * FROM cq WHERE (SELECT count(*) FROM cq) = 1), "
    "fin AS (SELECT u.fid, u.numero_cuota, u.fecha_vencimiento, f.tipo_financiacion, f.estado, "
    "               f.saldo_principal_apertura IS NOT NULL AS apertura, e.row_version "
    "        FROM uno u JOIN gapto.financiaciones f ON f.entidad_id = u.fid JOIN gapto.entidades e ON e.id = u.fid), "
    "props AS (SELECT DISTINCT r.entidad_destino_id AS pid FROM fin JOIN gapto.entidad_relaciones r "
    "          ON r.entidad_origen_id = fin.fid AND r.tipo_relacion = 'GARANTIZADA_POR'), "
    "hips AS (SELECT DISTINCT f2.entidad_id FROM props JOIN gapto.entidad_relaciones r2 "
    "         ON r2.entidad_destino_id = props.pid AND r2.tipo_relacion = 'GARANTIZADA_POR' "
    "         JOIN gapto.financiaciones f2 ON f2.entidad_id = r2.entidad_origen_id AND f2.tipo_financiacion = 'HIPOTECA'), "
    + multiplicidad.CTE_DETALLE +
    "prim AS (SELECT q.numero_cuota, q.fecha_vencimiento FROM fin JOIN gapto.financiacion_cuotas q "
    "         ON q.financiacion_entidad_id = fin.fid LEFT JOIN gapto.previsiones pp ON pp.id = q.prevision_id "
    "         WHERE pp.estado IS DISTINCT FROM 'REALIZADA' ORDER BY q.numero_cuota LIMIT 1), "
    "vin AS (SELECT pv.id, pv.hecho_id, pv.importe_asignado, h.fecha_hecho, h.concepto, h.importe_total "
    "        FROM gapto.prevision_hechos pv JOIN gapto.hechos_financieros h ON h.id = pv.hecho_id "
    "        WHERE pv.prevision_id = %(p)s AND h.estado = 'ACTIVO') "
    "SELECT b.*, (SELECT count(*) FROM cq), fin.fid, fin.numero_cuota, fin.fecha_vencimiento, fin.tipo_financiacion, "
    "       fin.estado, fin.apertura, fin.row_version, "
    "       (SELECT count(*) FROM gapto.financiacion_cuotas q WHERE q.financiacion_entidad_id = fin.fid), "
    "       (SELECT count(*) FROM props), (SELECT min(pid::text) FROM props), (SELECT count(*) FROM hips), "
    "       (SELECT numero_cuota FROM prim), (SELECT fecha_vencimiento FROM prim), "
    "       (SELECT coalesce(json_agg(json_build_object('vinculo_id', vin.id::text, 'hecho_id', vin.hecho_id::text, "
    "               'importe_asignado', vin.importe_asignado::text, 'fecha_hecho', vin.fecha_hecho::text, "
    "               'concepto', vin.concepto, 'importe_total', vin.importe_total::text) "
    "               ORDER BY vin.fecha_hecho, vin.id), '[]'::json) FROM vin), "
    + multiplicidad.COLUMNAS_DETALLE
)

#: Numero de columnas de la fila base (las de `_COLUMNAS`); el resto son las de `_CUOTA`.
N_BASE = 21


def instantanea(sesion: SesionMotor, columnas: str, prevision_id: uuid.UUID) -> tuple | None:
    """UNA sentencia: la fila del detalle (`columnas` = `_COLUMNAS` de previsiones/lecturas.py), la clasificacion,
    la identidad, la multiplicidad, D14 y los vinculos activos. None si la prevision no es visible."""
    with sesion.conexion.cursor() as cur:
        cur.execute(_CUOTA + "FROM (" + columnas + "WHERE p.id = %(p)s) b LEFT JOIN fin ON true",
                    {"p": prevision_id})
        return cur.fetchone()


def es_cuota(fila: tuple) -> bool:
    return fila[N_BASE] > 0


def vinculos(fila: tuple, texto) -> list[dict[str, Any]]:
    """Vinculos activos de la MISMA instantanea, con la forma de `detalle` (texto = `_texto` del modulo llamante)."""
    crudos = fila[N_BASE + 14]
    crudos = json.loads(crudos) if isinstance(crudos, str) else crudos
    return [{"vinculo_id": uuid.UUID(v["vinculo_id"]), "hecho_id": uuid.UUID(v["hecho_id"]),
             "importe_asignado": texto(Decimal(v["importe_asignado"])),
             "fecha_hecho": dt.date.fromisoformat(v["fecha_hecho"]), "concepto": v["concepto"],
             "importe_total": None if v["importe_total"] is None else texto(Decimal(v["importe_total"]))}
            for v in crudos]


def _fecha(d: dt.date) -> str:
    return d.strftime("%d/%m/%Y")


def motivo_anterior(numero: int, vencimiento: dt.date | None, hoy: dt.date) -> str:
    """§6 y §19.3: «venció el» solo si la fecha ya paso; «vence el» si es hoy o futura; sin fecha si no consta."""
    if vencimiento is None:
        return f"Antes hay que pagar la cuota {numero}."
    verbo = "venció" if vencimiento < hoy else "vence"
    return f"Antes hay que pagar la cuota {numero} ({verbo} el {_fecha(vencimiento)})."


def evaluar(fila: tuple, estado_prevision: str, hoy: dt.date) -> tuple[dict[str, Any] | None, dict[str, Any]]:
    """(`cuota_ref`, `pagar_cuota`) de una prevision CLASIFICADA como cuota, a partir de la instantanea."""
    (n_filas, fid, numero, vencimiento, tipo, estado_fin, apertura, version, n_cuotas, n_props, propiedad,
     n_hips, primera, venc_primera) = fila[N_BASE:N_BASE + 14]
    n_activas, unica_activa, n_cerradas = fila[N_BASE + 15:N_BASE + 18]
    ref = None
    if n_filas == 1 and fid is not None and tipo == "HIPOTECA" and n_props == 1 and propiedad is not None:
        ref = {"financiacion_id": fid, "numero_cuota": numero, "vencimiento_cuota": vencimiento,
               "numero_cuotas": n_cuotas, "propiedad_id": uuid.UUID(propiedad), "financiacion_row_version": version,
               "primera_no_realizada": primera, "vencimiento_primera_no_realizada": venc_primera}

    def no(motivo: str, codigo: str) -> dict[str, Any]:
        return {"disponible": False, "motivo": motivo, "codigo": codigo}

    if estado_prevision != "ABIERTA":
        accion = no(MOTIVO_TERMINAL, CODIGO_TERMINAL)
    elif ref is None:
        accion = no(MOTIVO_SIN_IDENTIDAD, CODIGO_SIN_IDENTIDAD)
    elif (mult := multiplicidad.clasificar(n_activas, unica_activa, fid, n_cerradas, n_hips, estado_fin)) not in (
            None, multiplicidad.ABSTENCION):
        accion = no(MOTIVO_SIN_IDENTIDAD, mult)   # VARIAS_HIPOTECAS o IDENTIDAD_NO_ACREDITADA (§1.4 paso 3)
    elif estado_fin != "ACTIVA" or not apertura:
        accion = no(MOTIVO_NO_ADMITE, CODIGO_NO_ADMITE)
    elif primera is None or primera != numero:
        accion = no(motivo_anterior(primera, venc_primera, hoy) if primera is not None else MOTIVO_SIN_IDENTIDAD,
                    CODIGO_ANTERIOR if primera is not None else CODIGO_SIN_IDENTIDAD)
    else:
        accion = {"disponible": True, "motivo": None, "codigo": None}
    return ref, accion
