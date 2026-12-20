# ============================================================
# GAPTO MOBILE 2027
# Fichero: rv3bis_rentas_sint.py
# Ruta: scripts/migration_v3/rv3bis_rentas_sint.py
# Descripcion: RV3-BIS / RENTAS_SINT (decisiones 17aw y 17ax; diseno A, aplicada por 17ao; sin DDL). Nucleo PURO de las
#   rentas SINTETICAS de contrato: calendario de cobros e importe determinista. No lee ficheros, reloj ni entorno y no
#   conoce el dataset; P5-RV3BIS (rv3bis_p5_transformacion.py) lo invoca y construye los hechos.
#   Contrato (17ax):
#     - un cobro por mes y contrato, dia 5, como maximo los 12 ultimos meses hasta el corte (sin meses futuros, nada
#       dentro del seguimiento); solo meses cuyo dia 5 cae dentro de [inicio del contrato, fin real o prevista].
#     - importe mensual fijo (sin IPC) en una banda del codigo, en pasos de 25 EUR, elegido con un hash del id del
#       contrato: vivienda 450-950 EUR, habitacion 250-450 EUR. No depende de ninguna cifra de V3.
#     - solo contratos ALQUILER_VIVIENDA y HABITACION (el resto, p.ej. garaje -> OTRO, no genera renta).
#     - sin inquilino ni tercero; marca RV3BIS_P5.17AW-RENTAS_SINT y etiqueta «Sintético».
#   Todo importe es INVENTADO: la nota de cada hecho lo dice y P8 descuenta lo sintetico (rv3bis_rentas_p7_p8.py).
# Version: 0.1.0 (F06 1220 RENT, decisiones 17aw/17ax; mandato RENTAS_SINT_IMPL)
# ============================================================
from __future__ import annotations

import calendar
import hashlib
from datetime import date
from decimal import Decimal

VERSION = "0.1.0"
CODIGO_TRANSFORMACION = "RV3BIS_P5.17AW-RENTAS_SINT"
VERSION_TRANSFORMACION = "17aw-1"
ETIQUETA = "Sintético"
CONCEPTO = "Alquiler (sintético)"
NOTA = ("Renta SINTETICA (17aw, RENTAS_SINT): importe inventado por el codigo, no procede de V3; un cobro por mes y "
        "contrato; sin tesoreria ni tercero.")
MESES_MAXIMOS = 12
DIA_COBRO = 5
PASO = 25
# tipo_contrato -> (minimo, maximo) EUR/mes, ambos incluidos
BANDAS = {"ALQUILER_VIVIENDA": (450, 950), "HABITACION": (250, 450)}


class ErrorRentasSint(Exception):
    """Fallo cerrado tipado (el integrador lo eleva a ErrorP5)."""

    def __init__(self, codigo: str, detalle: str = ""):
        super().__init__(f"{codigo}: {detalle}")
        self.codigo = codigo


def a_fecha(v) -> date:
    return v if isinstance(v, date) else date.fromisoformat(str(v)[:10])


def mes_desplazado(ancla: date, meses: int) -> tuple:
    """(anio, mes) de ancla + meses (puede ser negativo)."""
    total = ancla.year * 12 + (ancla.month - 1) + meses
    anio, m0 = divmod(total, 12)
    return anio, m0 + 1


def importe_sintetico(tipo_contrato: str, contrato_id) -> Decimal | None:
    """Importe mensual determinista en la banda del tipo; None si el tipo no genera renta."""
    banda = BANDAS.get(str(tipo_contrato))
    if banda is None:
        return None
    lo, hi = banda
    n = (hi - lo) // PASO + 1
    h = int(hashlib.sha256(f"RENTAS_SINT|{contrato_id}".encode("utf-8")).hexdigest(), 16)
    return Decimal(lo + PASO * (h % n))


def fechas_cobro(inicio, fin, corte, inicio_ledger) -> list:
    """Fechas de cobro (dia 5), de la mas antigua a la mas reciente: los ultimos MESES_MAXIMOS meses hasta el corte,
    con fecha >= inicio, <= fin (si hay), <= corte y < inicio del seguimiento. inicio None -> sin renta."""
    if inicio is None:
        return []
    ini, cor, led = a_fecha(inicio), a_fecha(corte), a_fecha(inicio_ledger)
    fn = a_fecha(fin) if fin is not None else None
    out = []
    for k in range(MESES_MAXIMOS):
        anio, mes = mes_desplazado(cor, -k)
        f = date(anio, mes, min(DIA_COBRO, calendar.monthrange(anio, mes)[1]))
        if f < ini or f > cor or f >= led or (fn is not None and f > fn):
            continue
        out.append(f)
    return sorted(out)


def reparto(importe: Decimal, porcentajes: list) -> list:
    """Reparte `importe` en proporcion a `porcentajes` (suman 100) con 2 decimales; el resto de centimos va a la ultima
    parte, de modo que la suma cuadra exactamente."""
    cent = Decimal("0.01")
    partes = [(importe * Decimal(p) / Decimal(100)).quantize(cent) for p in porcentajes]
    partes[-1] += importe - sum(partes)
    return partes
