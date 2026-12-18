# ============================================================
# GAPTO MOBILE 2027
# Fichero: test_463_f06_91_pat500_contraparte_nula.py
# Ruta: tests/api/test_463_f06_91_pat500_contraparte_nula.py
# Descripcion: F06-91 · 1217q PAT500. Con la carga real RV3-BIS, GET /v1/patrimonio/resumen y /te-deben devolvian 500
#   INTERNO (`uuid.UUID('None')`): 4 de las 15 posiciones (derechos_obligaciones_financieras) tienen
#   contraparte_actor_id NULL, que es NULLABLE en el contrato fisico (0120). Aqui, con datos SINTETICOS (posiciones sin
#   contraparte al lado de una con contraparte), te-deben, resumen y neto responden 200; las posiciones sin contraparte
#   cuentan en los totales y van en UNA entrada final con actor_id y nombre nulos; `detalle.contraparte_actor_id` es
#   null (no la cadena «None»). Estado declarado: posiciones por SQL (helper de test_374). Por HTTP como gapto_runtime.
# Version: 0.1.1 (F06 1217r2 INTEG2): renumerado de test_458 a test_463 (numero unico).
# Version: 0.1.0 (F06 1217q PAT500 · F06-91)
# ============================================================
from __future__ import annotations

from test_374_f06_06_pat_vistas import LabPat, _posicion

DESDE, HASTA = "2026-01-01", "2026-10-10"


def _montar():
    pat = LabPat(nombre="Piso contraparte nula")
    pat.con = _posicion(pat.owner, "DERECHO_COBRO", pat.ana, "300.00")
    pat.sin_cobro = _posicion(pat.owner, "DERECHO_COBRO", None, "40.00")
    pat.sin_deuda = _posicion(pat.owner, "OBLIGACION_PAGO", None, "15.00")
    return pat


def test_te_deben_con_contraparte_nula_200_y_una_entrada_final():
    pat = _montar()
    j = pat.get("/v1/patrimonio/te-deben")
    assert j["te_deben"]["TOTAL"]["importe"] == "340.00"
    assert j["debes"]["TOTAL"]["importe"] == "-15.00"
    ks = j["contrapartes"]
    assert [k["actor_id"] for k in ks] == [str(pat.ana), None]
    assert ks[-1]["nombre"] is None
    assert {p["id"] for p in ks[-1]["posiciones"]} == {str(pat.sin_cobro), str(pat.sin_deuda)}
    assert ks[-1]["te_debe"]["TOTAL"]["importe"] == "40.00" and ks[-1]["debes"]["TOTAL"]["importe"] == "-15.00"
    assert ks[0]["te_debe"]["TOTAL"]["importe"] == "300.00"
    for k in ks:
        for p in k["posiciones"]:
            assert p["detalle"]["contraparte_actor_id"] != "None"


def test_resumen_y_neto_con_contraparte_nula_200():
    pat = _montar()
    r = pat.get("/v1/patrimonio/resumen", desde=DESDE, hasta=HASTA)
    assert set(r) == {"hoy", "neto", "te_deben", "flujos", "ocupacion"}
    assert r["te_deben"]["contrapartes"][-1]["actor_id"] is None
    n = pat.neto()
    assert all(x["detalle"].get("contraparte_actor_id") != "None" for x in n["componentes"] if x.get("detalle"))
