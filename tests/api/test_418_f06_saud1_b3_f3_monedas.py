# ============================================================
# GAPTO MOBILE 2027
# Fichero: test_418_f06_saud1_b3_f3_monedas.py
# Ruta: tests/api/test_418_f06_saud1_b3_f3_monedas.py
# Descripcion: S-AUD-1 · cierre por delta · adenda 1 (decision 14b-4) · hueco B3-CTR-10. Contrato tanda A v0.2.2
#   §A3.2 bis Comunes: «ninguna lectura suma monedas distintas». Un mismo owner con elementos en EUR y en USD; cada
#   lectura suma solo EUR y marca lo excluido con MONEDA_DISTINTA (resultado PARCIAL, subtotal conocido), nunca lo
#   suma ni lo convierte:
#   - L-PAT-A (neto, cuentas, deudas, posiciones), L-PAT-F (te deben), L-PAT-B (rentas), L-FIN (total de deuda e
#     intereses 12 m de la financiacion en USD).
#   Por HTTP como gapto_runtime con RLS, reloj fijo 2026-10-10, fixtures SQL declarados de test_374. Valores a mano.
# Version: 0.1.0 (F06 S-AUD-1 cierre · adenda 1 · 14b-4 · B3-CTR-10)
# ============================================================
from __future__ import annotations

import uuid

import pytest

import vs01_api_helpers as h
from test_374_f06_06_pat_vistas import LabPat, _comp, _posicion, _sql, apertura, hecho, prestamo, valoracion

from app.patrimonio.vistas import comun as c

USD = "USD"


@pytest.fixture(scope="module")
def m():
    """V 150.000 EUR (YO 60 / Ana 40); cuentas EUR 1.000 y 2.000 (100 % mias); cuenta USD 500; prestamo EUR 80.000
    (60/40) y prestamo USD 10.000 (100 %); posiciones frente a Ana: cobro EUR 300 y cobro USD 50; septiembre: renta
    EUR 1.000 (600/400) y renta USD 400."""
    pat = LabPat(nombre="Piso monedas")
    o = pat.owner
    valoracion(o, pat.pid, "2026-09-01", "150000.00")
    apertura(o, pat.cc, "1000.00", "2026-01-01")
    apertura(o, pat.ca, "2000.00", "2026-01-01")
    pat.usd_cta = h.crear_cuenta(o, [(pat.actor, 100)], moneda=USD)
    apertura(o, pat.usd_cta, "500.00", "2026-01-01")
    pat.f_eur = prestamo(o, [(pat.yo, 60), (pat.ana, 40)], apertura_="80000.00", nombre="Prestamo EUR")
    pat.f_usd = prestamo(o, [(pat.yo, 100)], apertura_="10000.00", nombre="Prestamo USD", moneda=USD)
    pat.p_eur = _posicion(o, "DERECHO_COBRO", pat.ana, "300.00")
    pat.p_usd = _posicion(o, "DERECHO_COBRO", pat.ana, "50.00")
    _sql(o, [("UPDATE gapto.derechos_obligaciones_financieras SET moneda = 'USD' WHERE entidad_id = %s",
              (pat.p_usd,))])
    v = [(pat.pid, "AFECTA_A")]
    hecho(o, "2026-09-05", [{"tipo": "INGRESO", "importe": "1000.00", "vinculos": v,
                             "atribucion": [(pat.yo, "600.00"), (pat.ana, "400.00")]}], tipo="INGRESO")
    h_usd = hecho(o, "2026-09-06", [{"tipo": "INGRESO", "importe": "400.00", "vinculos": v,
                                     "atribucion": [(pat.yo, "240.00"), (pat.ana, "160.00")]}], tipo="INGRESO")
    _sql(o, [("UPDATE gapto.hechos_financieros SET moneda = 'USD' WHERE id = %s", (h_usd,))])
    return pat


def test_l_pat_a_no_suma_usd(m):
    """TOTAL: 150.000 + 1.000 + 2.000 + 300 − 80.000 = 73.300 PARCIAL (sin 500 USD, −10.000 USD ni 50 USD).
    MI PARTE: 90.000 + 3.000 + 300 − 48.000 = 45.300."""
    j = m.neto()
    t, mi = j["bases"]["TOTAL"], j["bases"]["MI_PARTE"]
    assert (t["neto"]["estado"], t["neto"]["importe"]) == (c.PARCIAL, "73300.00")
    assert c.MONEDA_DISTINTA in t["neto"]["motivos"] and mi["neto"]["importe"] == "45300.00"
    assert (t["cuentas"]["estado"], t["cuentas"]["importe"]) == (c.PARCIAL, "3000.00")
    assert (t["deudas"]["estado"], t["deudas"]["importe"]) == (c.PARCIAL, "-80000.00")
    assert (t["posiciones"]["estado"], t["posiciones"]["importe"]) == (c.PARCIAL, "300.00")
    for cid in (m.usd_cta, m.f_usd, m.p_usd):
        k = _comp(j, cid)
        assert (k["estado"], k["moneda"], k["motivos"]) == (c.NO_APLICA, USD, [c.MONEDA_DISTINTA]), k


def test_l_pat_f_no_suma_usd(m):
    j = m.get("/v1/patrimonio/te-deben")
    assert (j["te_deben"]["TOTAL"]["estado"], j["te_deben"]["TOTAL"]["importe"]) == (c.PARCIAL, "300.00")
    assert j["te_deben"]["TOTAL"]["motivos"] == [c.MONEDA_DISTINTA]


def test_l_pat_b_no_suma_usd(m):
    j = m.get("/v1/patrimonio/flujos", desde="2026-09-01", hasta="2026-10-01")
    r = j["viviendas"][0]["rentas"]["total"]
    assert (r["estado"], r["importe"], r["motivos"]) == (c.PARCIAL, "1000.00", [c.MONEDA_DISTINTA])


def test_l_fin_no_suma_usd(m):
    j = m.get("/v1/financiaciones")
    t = j["total_deuda"]["TOTAL"]
    assert (t["estado"], t["importe"], t["motivos"]) == (c.PARCIAL, "80000.00", [c.MONEDA_DISTINTA])
    assert j["total_deuda"]["MI_PARTE"]["importe"] == "48000.00"
    usd = next(x for x in j["financiaciones"] if x["financiacion_id"] == str(m.f_usd))
    assert (usd["deuda"]["estado"], usd["deuda"]["motivos"]) == (c.NO_APLICA, [c.MONEDA_DISTINTA])
    i = m.get(f"/v1/financiaciones/{m.f_usd}")["intereses_12m"]
    assert (i["estado"], i["total"], i["motivos"]) == (c.NO_APLICA, None, [c.MONEDA_DISTINTA])
