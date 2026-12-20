# ============================================================
# GAPTO MOBILE 2027
# Fichero: test_rv3_070_rentas_sint_nucleo.py
# Ruta: tests/migration/test_rv3_070_rentas_sint_nucleo.py
# Descripcion: RENTAS_SINT (17aw/17ax; mandato RENTAS_SINT_IMPL). Nucleo PURO rv3bis_rentas_sint.py: calendario de cobros
#              (12 meses, dia 5, nunca futuro ni dentro del seguimiento, dentro de la vigencia), importe determinista en
#              la banda por tipo en pasos de 25 EUR por hash del id del contrato, y reparto con resto de centimos. Sin base de datos.
# Version: 0.1.0  -- 1220 RENT [SIN-ID] (CANDIDATO N1; no se integra).
# ============================================================
from __future__ import annotations

import importlib.util
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

_s = importlib.util.spec_from_file_location("rs_nucleo_070", Path(__file__).resolve().parents[2] / "scripts" / "migration_v3" /
                                            "rv3bis_rentas_sint.py")
RS = importlib.util.module_from_spec(_s)
_s.loader.exec_module(RS)
CORTE, LEDGER = "2026-12-08", "2026-12-09"


def test_constantes_de_la_decision_17ax():
    assert (RS.CODIGO_TRANSFORMACION, RS.VERSION_TRANSFORMACION, RS.ETIQUETA) == \
        ("RV3BIS_P5.17AW-RENTAS_SINT", "17aw-1", "Sintético")
    assert (RS.MESES_MAXIMOS, RS.DIA_COBRO, RS.PASO) == (12, 5, 25)
    assert RS.BANDAS == {"ALQUILER_VIVIENDA": (450, 950), "HABITACION": (250, 450)}


def test_doce_meses_hasta_el_corte_dia_5():
    fs = RS.fechas_cobro("2020-01-01", None, CORTE, LEDGER)
    assert [f.isoformat() for f in fs] == [f"2026-{m:02d}-05" for m in range(1, 13)]


def test_el_dia_5_de_diciembre_cae_antes_del_corte_y_el_del_mes_del_corte_si_pasa_se_omite():
    assert date(2026, 12, 5) in RS.fechas_cobro("2020-01-01", None, CORTE, LEDGER)
    assert date(2026, 12, 5) not in RS.fechas_cobro("2020-01-01", None, "2026-12-04", "2026-12-05")
    # corte a mitad de mes anterior al dia 5: el mes del corte no cobra y la ventana sigue siendo de 12 meses como maximo
    fs = RS.fechas_cobro("2020-01-01", None, "2026-12-04", "2026-12-05")
    assert fs[0] == date(2026, 1, 5) and fs[-1] == date(2026, 11, 5) and len(fs) == 11


def test_inicio_posterior_recorta_por_el_principio_y_fin_por_el_final():
    assert [f.month for f in RS.fechas_cobro("2026-09-20", None, CORTE, LEDGER)] == [10, 11, 12]
    assert [f.month for f in RS.fechas_cobro("2026-09-05", None, CORTE, LEDGER)] == [9, 10, 11, 12]  # el dia de inicio cuenta
    assert [f.month for f in RS.fechas_cobro("2020-01-01", "2026-06-05", CORTE, LEDGER)] == [1, 2, 3, 4, 5, 6]
    assert [f.month for f in RS.fechas_cobro("2020-01-01", "2026-06-04", CORTE, LEDGER)] == [1, 2, 3, 4, 5]


def test_sin_inicio_o_inicio_futuro_no_hay_rentas_y_nunca_hay_futuro():
    assert RS.fechas_cobro(None, None, CORTE, LEDGER) == []
    assert RS.fechas_cobro("2027-01-01", None, CORTE, LEDGER) == []
    assert all(f <= date(2026, 12, 8) and f < date(2026, 12, 9) for f in RS.fechas_cobro("2020-01-01", None, CORTE, LEDGER))


def test_ventana_cruza_de_anio():
    fs = RS.fechas_cobro("2020-01-01", None, "2026-03-20", "2026-03-21")
    assert fs[0] == date(2025, 4, 5) and fs[-1] == date(2026, 3, 5) and len(fs) == 12


def test_el_importe_es_determinista_por_id_y_tipo():
    assert RS.importe_sintetico("ALQUILER_VIVIENDA", "c1") == RS.importe_sintetico("ALQUILER_VIVIENDA", "c1")
    assert RS.importe_sintetico("OTRO", "c1") is None and RS.importe_sintetico("X", "c1") is None


@pytest.mark.parametrize("tipo,lo,hi", [("ALQUILER_VIVIENDA", 450, 950), ("HABITACION", 250, 450)])
def test_importes_en_la_banda_en_pasos_de_25_y_cubren_la_banda(tipo, lo, hi):
    vals = {RS.importe_sintetico(tipo, f"id-{n}") for n in range(4000)}
    assert all(lo <= v <= hi and (v - lo) % 25 == 0 for v in vals)
    assert len(vals) == (hi - lo) // 25 + 1  # el hash alcanza todos los escalones
    assert min(vals) == lo and max(vals) == hi


def test_el_importe_no_depende_de_cifras_externas():
    # solo depende del tipo y del id: dos ids distintos pueden dar importes distintos
    assert len({RS.importe_sintetico("ALQUILER_VIVIENDA", f"x{n}") for n in range(50)}) > 5


@pytest.mark.parametrize("imp,pcts", [("450", [50, 50]), ("475", [50, 50]), ("333", ["33.33", "33.33", "33.34"]),
                                      ("925", [25, 25, 50]), ("250", [100])])
def test_reparto_cuadra_al_centimo(imp, pcts):
    partes = RS.reparto(Decimal(imp), pcts)
    assert sum(partes) == Decimal(imp) and all(p == p.quantize(Decimal("0.01")) for p in partes)
