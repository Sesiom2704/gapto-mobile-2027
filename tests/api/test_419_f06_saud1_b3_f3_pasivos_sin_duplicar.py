# ============================================================
# GAPTO MOBILE 2027
# Fichero: test_419_f06_saud1_b3_f3_pasivos_sin_duplicar.py
# Ruta: tests/api/test_419_f06_saud1_b3_f3_pasivos_sin_duplicar.py
# Descripcion: S-AUD-1 · cierre por delta · adenda 1 (decision 14b-4) · hueco B3-CTR-12. Contrato tanda A v0.2.2
#   §A3.2 bis L-PAT-A: «sin duplicar pasivos: una obligacion que ya es saldo vivo de una financiacion no se cuenta otra
#   vez». Prestamo personal de Ana (financiadora) de 80.000; una OBLIGACION_PAGO frente a Ana nacida de un hecho
#   vinculado a ese prestamo (el mismo pasivo visto como posicion) se deduplica (`deduplicadas`, motivo
#   YA_ES_SALDO_DE_UNA_FINANCIACION) y no resta; otra obligacion frente a Ana SIN vinculo con el prestamo (500) es un
#   pasivo distinto y si resta (control: no se deduplica de mas). Mismo resultado en L-PAT-A y en L-PAT-F.
#   ESTADO DECLARADO: el financiador y las posiciones se escriben por SQL (fixtures de test_374; no hay writer de
#   posiciones con vinculo a la financiacion: el dossier lo declara guardarrail sin writer). Por HTTP como
#   gapto_runtime con RLS, reloj fijo 2026-10-10. Valores calculados a mano.
# Version: 0.1.0 (F06 S-AUD-1 cierre · adenda 1 · 14b-4 · B3-CTR-12)
# ============================================================
from __future__ import annotations

import pytest

from test_374_f06_06_pat_vistas import LabPat, _posicion, _sql, apertura, hecho, prestamo, valoracion

from app.patrimonio.vistas import comun as c
from app.patrimonio.vistas import stocks


@pytest.fixture(scope="module")
def m():
    """V 150.000 (YO 60 / Ana 40); cuentas a 0; prestamo de Ana 80.000 (100 % mio); obligacion frente a Ana de 80.000
    vinculada al prestamo (duplicado) y otra de 500 sin vinculo."""
    pat = LabPat(nombre="Piso pasivos")
    o = pat.owner
    valoracion(o, pat.pid, "2026-09-01", "150000.00")
    apertura(o, pat.cc, "0.00", "2026-01-01")
    apertura(o, pat.ca, "0.00", "2026-01-01")
    pat.f = prestamo(o, [(pat.yo, 100)], apertura_="80000.00", nombre="Prestamo de Ana")
    _sql(o, [("UPDATE gapto.financiaciones SET financiador_actor_id = %s WHERE entidad_id = %s", (pat.ana, pat.f))])
    pat.dup = _posicion(o, "OBLIGACION_PAGO", pat.ana, "80000.00")
    hecho(o, "2026-02-01", [{"tipo": "GASTO", "importe": "10.00"}],
          vinculos_hecho=[(pat.dup, "GENERADO_POR"), (pat.f, "RELACIONADO_CON")])
    pat.otra = _posicion(o, "OBLIGACION_PAGO", pat.ana, "500.00")
    return pat


def _dedup(m) -> list[dict]:
    return [{"id": str(m.dup), "nombre": "posicion A3", "motivo": stocks.DEDUPLICADA, "financiacion_id": str(m.f)}]


def test_l_pat_a_el_prestamo_resta_una_vez(m):
    """TOTAL 150.000 − 80.000 − 500 = 69.500 CONOCIDO (duplicando: −10.500). MI PARTE 90.000 − 80.000 − 500 = 9.500."""
    j = m.neto()
    t, mi = j["bases"]["TOTAL"], j["bases"]["MI_PARTE"]
    assert (t["neto"]["estado"], t["neto"]["importe"]) == (c.CONOCIDO, "69500.00")
    assert mi["neto"]["importe"] == "9500.00"
    assert (t["posiciones"]["estado"], t["posiciones"]["importe"]) == (c.CONOCIDO, "-500.00")
    assert j["deduplicadas"] == _dedup(m)
    ids = [x["id"] for x in j["componentes"]]
    assert str(m.dup) not in ids and ids.count(str(m.otra)) == 1 and ids.count(str(m.f)) == 1


def test_l_pat_f_debes_sin_el_duplicado(m):
    j = m.get("/v1/patrimonio/te-deben")
    d = j["debes"]["TOTAL"]
    assert (d["estado"], d["importe"]) == (c.CONOCIDO, "-500.00")
    assert j["deduplicadas"] == _dedup(m)
    assert [p["id"] for k in j["contrapartes"] for p in k["posiciones"]] == [str(m.otra)]
