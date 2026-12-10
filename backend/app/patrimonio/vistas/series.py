# ============================================================
# GAPTO MOBILE 2027
# Fichero: series.py
# Ruta: backend/app/patrimonio/vistas/series.py
# Descripcion: L-PAT-E · series de Evolucion y Comparar (contrato base F06-06 v0.4 §7.1 y contrato tanda A §A3.2 bis
#   L-PAT-E; decision 09r-4). Se CALCULAN al pedirlas con L-PAT-A (neto por fecha) y L-PAT-B (NOI por mes), sin
#   snapshots: cada respuesta lleva `naturaleza = SERIE_CALCULADA` y la version de reglas, nunca «snapshot
#   certificado». Un punto por mes: el stock al cierre del ultimo dia del mes (o hoy en el mes en curso) y el flujo
#   del mes [1, 1 del siguiente) recortado a hoy. Cada punto lleva su estado y sus motivos; los huecos son explicitos
#   (estado DESCONOCIDO o NO_APLICA con importe null): ni se interpolan ni se dibujan como 0. Cada componente respeta
#   su propia frontera temporal (ledger de cuentas, seguimiento de financiaciones y posiciones), porque cada punto se
#   calcula con las mismas reglas que el stock a esa fecha. Todos los puntos salen de la MISMA foto (la transaccion
#   REPEATABLE READ READ ONLY de la ruta) y del mismo «hoy». Como maximo MAX_PUNTOS meses.
# Version: 0.1.0 (F06 0912L tanda A · A3)
# ============================================================

from __future__ import annotations

import calendar
import datetime as dt
import uuid
from typing import Any

from app.patrimonio.vistas import comun as c
from app.patrimonio.vistas import flujos, stocks

MAX_PUNTOS = 36
NATURALEZA = "SERIE_CALCULADA"


def meses(desde: dt.date, hasta: dt.date) -> list[tuple[dt.date, dt.date]]:
    """[(primer dia, ultimo dia)] de cada mes entre `desde` y `hasta` (incluidos)."""
    salida = []
    a, m = desde.year, desde.month
    while (a, m) <= (hasta.year, hasta.month):
        salida.append((dt.date(a, m, 1), dt.date(a, m, calendar.monthrange(a, m)[1])))
        a, m = (a + 1, 1) if m == 12 else (a, m + 1)
    return salida


def leer(sesion, desde: dt.date, hasta: dt.date, hoy: dt.date, *, rentas_expuestas: bool,
         propiedad_id: uuid.UUID | None = None) -> dict[str, Any]:
    tramos = meses(desde, min(hasta, hoy))
    if len(tramos) > MAX_PUNTOS:
        raise ValueError("SERIE_DEMASIADO_LARGA")
    puntos = []
    for primero, ultimo in tramos:
        corte = min(ultimo, hoy)
        n = stocks.neto(sesion, corte, hoy, rentas_expuestas=rentas_expuestas)
        b = flujos.leer(sesion, primero, ultimo + dt.timedelta(days=1), hoy, propiedad_id)
        noi = b["agregado"]["noi"] if b.get("agregado") else None
        if propiedad_id is not None and b.get("viviendas"):
            noi = b["viviendas"][0]["noi"]
        puntos.append({"mes": f"{primero.year:04d}-{primero.month:02d}", "fecha_stock": str(corte),
                       "neto": {base: n["bases"][base]["neto"] for base in c.BASES},
                       "noi": noi if noi is not None else {"estado": c.NO_APLICA, "motivos": ["SIN_VIVIENDAS"]}})
    return {"naturaleza": NATURALEZA, "reglas": f"{stocks.REGLAS}; {flujos.REGLAS}", "hoy": str(hoy),
            "desde": str(desde), "hasta": str(min(hasta, hoy)), "moneda": c.EUR, "puntos": puntos}
