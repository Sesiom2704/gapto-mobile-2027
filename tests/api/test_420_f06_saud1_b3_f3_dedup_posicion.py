# ============================================================
# GAPTO MOBILE 2027
# Fichero: test_420_f06_saud1_b3_f3_dedup_posicion.py
# Ruta: tests/api/test_420_f06_saud1_b3_f3_dedup_posicion.py
# Descripcion: S-AUD-1 · cierre por delta · adenda 1 (decision 14b-4) · hueco B3-CTR-15. Contrato tanda A v0.2.2
#   §A3.2 bis L-PAT-F: «deduplica por posicion entre contextos». Una posicion (cobro frente a Ana de 300) vista desde
#   TRES hechos y contextos (uno ligado a un prestamo, otro a un segundo prestamo y otro sin contexto) cuenta UNA
#   vez; otra posicion (deuda con Ana de 50) vista desde un solo hecho, una vez. L-PAT-F: te deben 300, debes −50, una sola
#   contraparte con dos posiciones; L-PAT-A: posiciones 250 y cada id una vez en `componentes`.
#   Sin vinculos a la vivienda (Ana es cotitular de V: asi M-16 no interviene y el valor solo depende de la
#   deduplicacion). ESTADO DECLARADO: posiciones y hechos por SQL (fixtures de test_374). Por HTTP como gapto_runtime
#   con RLS, reloj fijo 2026-10-10. Valores calculados a mano.
# Version: 0.1.0 (F06 S-AUD-1 cierre · adenda 1 · 14b-4 · B3-CTR-15)
# Version: 0.1.1 (14b-4, antes de la tirada de evidencia): finales de linea LF (como el resto de tests/api).
# ============================================================
from __future__ import annotations

import pytest

from test_374_f06_06_pat_vistas import LabPat, _posicion, hecho, prestamo

from app.patrimonio.vistas import comun as c


@pytest.fixture(scope="module")
def m():
    pat = LabPat(nombre="Piso dedup")
    o = pat.owner
    pat.f = prestamo(o, [(pat.yo, 100)], apertura_="1000.00", nombre="Prestamo contexto")
    pat.f2 = prestamo(o, [(pat.yo, 100)], apertura_="2000.00", nombre="Prestamo contexto 2")
    pat.cobro = _posicion(o, "DERECHO_COBRO", pat.ana, "300.00")
    pat.deuda = _posicion(o, "OBLIGACION_PAGO", pat.ana, "50.00")
    gasto = [{"tipo": "GASTO", "importe": "10.00"}]
    hecho(o, "2026-03-01", gasto, vinculos_hecho=[(pat.cobro, "GENERADO_POR"), (pat.f, "RELACIONADO_CON")])
    hecho(o, "2026-04-01", gasto, vinculos_hecho=[(pat.cobro, "RELACIONADO_CON"), (pat.f2, "RELACIONADO_CON")])
    hecho(o, "2026-05-01", gasto, vinculos_hecho=[(pat.cobro, "RELACIONADO_CON")])
    hecho(o, "2026-05-02", gasto, vinculos_hecho=[(pat.deuda, "GENERADO_POR")])
    return pat


def test_l_pat_f_una_vez_por_posicion(m):
    """te deben 300 (no 900 = 300 x 3 hechos), debes −50; Ana una vez con sus dos posiciones."""
    j = m.get("/v1/patrimonio/te-deben")
    for base in c.BASES:
        assert (j["te_deben"][base]["estado"], j["te_deben"][base]["importe"]) == (c.CONOCIDO, "300.00"), base
        assert (j["debes"][base]["estado"], j["debes"][base]["importe"]) == (c.CONOCIDO, "-50.00"), base
    assert [k["actor_id"] for k in j["contrapartes"]] == [str(m.ana)]
    ana = j["contrapartes"][0]
    assert sorted(p["id"] for p in ana["posiciones"]) == sorted([str(m.cobro), str(m.deuda)])
    assert ana["te_debe"]["TOTAL"]["importe"] == "300.00" and ana["debes"]["TOTAL"]["importe"] == "-50.00"


def test_l_pat_a_una_vez_por_posicion(m):
    """posiciones 300 − 50 = 250 en las dos bases (no 850); cada posicion una vez en `componentes`."""
    j = m.neto()
    for base in c.BASES:
        p = j["bases"][base]["posiciones"]
        assert (p["estado"], p["importe"]) == (c.CONOCIDO, "250.00"), base
    ids = [x["id"] for x in j["componentes"] if x["tipo"] == "POSICION"]
    assert sorted(ids) == sorted([str(m.cobro), str(m.deuda)])
