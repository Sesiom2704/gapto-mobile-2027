# ============================================================
# GAPTO MOBILE 2027
# Fichero: multiplicidad.py
# Ruta: backend/app/hipotecas/multiplicidad.py
# Descripcion: F06-17 KO-SWIPE · enmienda C1 §21.3 «solo ACTIVAS» (candidata v0.9, §1.2-§1.4). UNICA interpretacion del
#   predicado de multiplicidad de una cuota hipotecaria, compartida por el detalle (`boton_cuota.instantanea`) y por el
#   gesto (`swipe_cuota._LOTE`); cada superficie lo evalua en su propia instantanea. Solo lectura, sin locks.
#   - `multiplicidad_conforme <=> count_activas = 1 AND unica_activa_id = financiacion_id_de_la_cuota`.
#   - `count_activas` = identidades DISTINTAS de financiacion HIPOTECA ACTIVA que son origen de GARANTIZADA_POR hacia
#     ALGUNA propiedad que garantiza la financiacion de la cuota. Las CERRADAS no cuentan. Nunca se elige una.
#   - NULL o desconocido en cualquier termino: no conforme (fail-closed). No basta `count_activas = 1` (A1.1).
#   - `count_activas = 0` (P-ENM-06 = a, tabla Q55-4): solo se ABSTIENE (el detalle decide `HIPOTECA_NO_ADMITE_PAGOS`)
#     si estan acreditados a la vez la identidad de la cuota, el ambito (relacion presente) y que TODAS las hipotecas
#     identificadas, incluida la de la cuota, estan CERRADAS. En cualquier otro caso: IDENTIDAD_NO_ACREDITADA.
#   NO iguala las demas guardas (detalle y gesto siguen distintos, A1.1) y NO llega a W-HIP-02 (A1.4; STOP D si lo hiciera).
# Version: 0.1.0 (F06-17 KO-SWIPE, decision 17i; enmienda C1 «solo ACTIVAS» v0.9)
#   0.1.1 (1217i SERIE-2): el gesto exige UNA propiedad (props_l): con dos propiedades n_act/una = NULL (fail-closed, S-06).
# ============================================================

from __future__ import annotations

from typing import Any

CODIGO_VARIAS = "VARIAS_HIPOTECAS"
CODIGO_SIN_IDENTIDAD = "IDENTIDAD_NO_ACREDITADA"
#: Marcador interno (no es un codigo del contrato): S-05 positivamente acreditada; decide la guarda de estado.
ABSTENCION = "ABSTENCION_TODAS_CERRADAS"

#: Detalle: CTE `acts` (a continuacion de `props`; mismo recorrido que `hips`, con el estado) y columnas anadidas AL
#: FINAL de la fila: (count_activas, unica_activa_id, n_cerradas). Indices desde `N_BASE + 15` (tras los vinculos).
CTE_DETALLE = (
    "acts AS (SELECT DISTINCT f2.entidad_id AS hid, f2.estado AS est FROM props JOIN gapto.entidad_relaciones r2 "
    "         ON r2.entidad_destino_id = props.pid AND r2.tipo_relacion = 'GARANTIZADA_POR' "
    "         JOIN gapto.financiaciones f2 ON f2.entidad_id = r2.entidad_origen_id AND f2.tipo_financiacion = 'HIPOTECA'), "
)
COLUMNAS_DETALLE = (
    "(SELECT count(*) FROM acts WHERE est = 'ACTIVA'), (SELECT min(hid::text) FROM acts WHERE est = 'ACTIVA'), "
    "(SELECT count(*) FROM acts WHERE est = 'CERRADA') "
)

#: Gesto: CTE por financiacion de cada cuota del lote `q` (columna `fid`); columnas `n_act`, `una` de `act`.
CTE_LOTE = (
    "acts_l AS (SELECT DISTINCT q.fid AS fid, f2.entidad_id AS hid, f2.estado AS est FROM q "
    "  JOIN gapto.entidad_relaciones r ON r.entidad_origen_id = q.fid AND r.tipo_relacion = 'GARANTIZADA_POR' "
    "  JOIN gapto.entidad_relaciones r2 ON r2.entidad_destino_id = r.entidad_destino_id "
    "       AND r2.tipo_relacion = 'GARANTIZADA_POR' "
    "  JOIN gapto.financiaciones f2 ON f2.entidad_id = r2.entidad_origen_id AND f2.tipo_financiacion = 'HIPOTECA'), "
    "props_l AS (SELECT q.fid AS fid, count(DISTINCT r.entidad_destino_id) AS np FROM q "
    "  JOIN gapto.entidad_relaciones r ON r.entidad_origen_id = q.fid AND r.tipo_relacion = 'GARANTIZADA_POR' "
    "  GROUP BY q.fid), "
    "act AS (SELECT a.fid, CASE WHEN max(pl.np) = 1 THEN count(*) FILTER (WHERE a.est = 'ACTIVA') END AS n_act, "
    "        CASE WHEN max(pl.np) = 1 THEN min(a.hid::text) FILTER (WHERE a.est = 'ACTIVA') END AS una "
    "  FROM acts_l a JOIN props_l pl ON pl.fid = a.fid GROUP BY a.fid) "
)


def conforme(n_activas: Any, unica_activa: Any, financiacion_id: Any) -> bool:
    """Predicado de §1.2 (gesto y detalle). Ante NULL o desconocido: False."""
    if n_activas is None or unica_activa is None or financiacion_id is None:
        return False
    return n_activas == 1 and str(unica_activa) == str(financiacion_id)


def clasificar(n_activas: Any, unica_activa: Any, financiacion_id: Any, n_cerradas: Any, n_hips: Any,
               estado_cuota: Any) -> str | None:
    """None = conforme; si no, `VARIAS_HIPOTECAS`, `IDENTIDAD_NO_ACREDITADA` o `ABSTENCION` (S-05 acreditada)."""
    if n_activas is None or financiacion_id is None:
        return CODIGO_SIN_IDENTIDAD
    if n_activas >= 2:
        return CODIGO_VARIAS
    if n_activas == 1:
        return None if conforme(n_activas, unica_activa, financiacion_id) else CODIGO_SIN_IDENTIDAD
    if n_hips is not None and n_cerradas is not None and n_hips >= 1 and n_cerradas == n_hips \
            and estado_cuota == "CERRADA":
        return ABSTENCION
    return CODIGO_SIN_IDENTIDAD
