# ============================================================
# GAPTO MOBILE 2027
# Fichero: test_rv3_074_rentas_sint_guardas.py
# Ruta: tests/migration/test_rv3_074_rentas_sint_guardas.py
# Descripcion: RENTAS_SINT (17aw/17ax; mandato N1 I8-01 + MANT rentas). Fija las guardas defensivas de P5 de las rentas
#              sinteticas (fecha fuera de ventana y duplicada por contrato) que el nucleo puro nunca dispara: el nucleo se
#              sustituye por una proyeccion invalida y P5 debe abortar cerrado. Fija ademas dos casos del nucleo que los
#              tests 070 no discriminaban: el seguimiento anterior al corte recorta la ventana y el reparto absorbe el
#              residuo de centimos en la ultima parte. Corpus SINTETICO, sin base de datos. Lo vigila
#              el arnes scripts/mutantes/rv3bis_rentas_sint.py (mutantes S15/S16).
# Version: 0.1.0  -- 1221 N1 [SIN-ID] (carril N1, cambio de arnes aplicado por 17ao).
# ============================================================
from __future__ import annotations

import importlib.util
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

_s71 = importlib.util.spec_from_file_location("t71_074", Path(__file__).resolve().parent / "test_rv3_071_rentas_sint_p5.py")
T71 = importlib.util.module_from_spec(_s71)
_s71.loader.exec_module(T71)
P5, RS = T71.P5, T71.RS
DOMINIO_5 = True
DOMINIO_6 = True
cfg = T71.cfg  # mismo fixture autouse de configuracion del corpus


def _con_fechas(monkeypatch, fechas):
    monkeypatch.setattr(RS, "fechas_cobro", lambda *a, **k: list(fechas))
    return T71._t()


def test_una_fecha_posterior_al_corte_aborta_cerrado(monkeypatch):
    with pytest.raises(P5.ErrorP5) as e:
        _con_fechas(monkeypatch, [date(2026, 12, 20)])
    assert e.value.codigo == "S9_RENTAS_SINT_FUERA_DE_VENTANA"


def test_una_fecha_dentro_del_seguimiento_aborta_cerrado(monkeypatch):
    monkeypatch.setattr(P5, "CORTE_D", "2026-12-30")  # corte incoherente con FECHA_INICIO_LEDGER
    with pytest.raises(P5.ErrorP5) as e:
        _con_fechas(monkeypatch, [date(2026, 12, 20)])
    assert e.value.codigo == "S9_RENTAS_SINT_FUERA_DE_VENTANA"


def test_una_fecha_repetida_en_el_mismo_contrato_aborta_cerrado(monkeypatch):
    with pytest.raises(P5.ErrorP5) as e:
        _con_fechas(monkeypatch, [date(2026, 3, 5), date(2026, 3, 5)])
    assert e.value.codigo == "S9_RENTAS_SINT_DUPLICADA"


def test_fechas_validas_distintas_no_abortan(monkeypatch):
    ds = _con_fechas(monkeypatch, [date(2026, 3, 5), date(2026, 4, 5)])
    assert ds.trazabilidad["rentas_sint"]["hechos"] == 2


def test_el_inicio_del_seguimiento_recorta_la_ventana_aunque_sea_anterior_al_corte():
    # corte 2026-12-08 pero el seguimiento empieza el 2026-12-04: el cobro del 5 de diciembre cae dentro del seguimiento
    fs = RS.fechas_cobro("2020-01-01", None, "2026-12-08", "2026-12-04")
    assert date(2026, 12, 5) not in fs and fs[-1] == date(2026, 11, 5)
    assert date(2026, 12, 5) in RS.fechas_cobro("2020-01-01", None, "2026-12-08", "2026-12-09")


def test_el_reparto_absorbe_el_residuo_de_centimos_en_la_ultima_parte():
    # 700 / 3 = 233,33 (x3 = 699,99): el centimo que falta lo absorbe la ultima parte
    partes = RS.reparto(Decimal("700"), [Decimal(100) / 3] * 3)
    assert partes == [Decimal("233.33"), Decimal("233.33"), Decimal("233.34")] and sum(partes) == Decimal("700")
