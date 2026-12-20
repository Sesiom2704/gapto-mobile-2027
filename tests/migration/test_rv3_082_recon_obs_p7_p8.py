# ============================================================
# GAPTO MOBILE 2027
# Fichero: test_rv3_082_recon_obs_p7_p8.py
# Ruta: tests/migration/test_rv3_082_recon_obs_p7_p8.py
# Descripcion: RV3-BIS / RV3-D007 (decision 17az, T-O3-04; 1220 RECON [SIN-ID]). Corpus SINTETICO sin PII ni base de datos. Reglas
#              nuevas de P8 (RC-R17D, RC-R27, RC-R28) e integridad P7 (RC-P7) de los hechos RECON_OBS (rv3bis_recon_obs_p7_p8.py)
#              sobre el dataset de P5, y su capacidad de DETECTAR (mutaciones del dataset). Ademas: las reglas de O3 siguen en
#              PASS cuando coexisten hechos O3 y RECON (O3-R27 ya no confunde la nota «Reconstruido V3 (17az,» con la suya).
# Version: 0.1.0  -- F06 1220 RECON (decision 17az).
# ============================================================
from __future__ import annotations

import copy
import importlib.util
import sys
from decimal import Decimal
from pathlib import Path

import pytest

_s81 = importlib.util.spec_from_file_location("t81_082", Path(__file__).resolve().parent / "test_rv3_081_recon_obs_p5.py")
T81 = importlib.util.module_from_spec(_s81)
_s81.loader.exec_module(T81)
T61, P5, RO = T81.T61, T81.P5, T81.RO
cfg = T81.cfg
DOMINIO_5 = True
DOMINIO_6 = True
_s = importlib.util.spec_from_file_location("rv3bis_recon_obs_p7_p8_t082", Path(P5.__file__).resolve().parent /
                                            "rv3bis_recon_obs_p7_p8.py")
R = importlib.util.module_from_spec(_s)
sys.modules["rv3bis_recon_obs_p7_p8_t082"] = R
_s.loader.exec_module(R)
_so = importlib.util.spec_from_file_location("rv3bis_o3_p7_p8_t082", Path(P5.__file__).resolve().parent / "rv3bis_o3_p7_p8.py")
RO3 = importlib.util.module_from_spec(_so)
sys.modules["rv3bis_o3_p7_p8_t082"] = RO3
_so.loader.exec_module(RO3)
TH = P5.TIPOS_HECHO_SEED
G, I = T81.G, T81.I


@pytest.fixture
def ds(monkeypatch):
    """Un O3 (GA), una OMISION con salto, una TRANSFERENCIA neutra y un INGRESO recurrente."""
    monkeypatch.setattr(P5, "TRANSFERENCIAS_AHORRO", {"T1"})
    T81._isa(monkeypatch)
    T81._dirigir(monkeypatch, {(G, "O1"): (RO.OMISION, None), (G, "T1"): (RO.TRANSFERENCIA, None), (I, "II"): (RO.INGRESO, None)})
    return T81._t([T61._g("GA", ini="2026-05-01", ult="2026-12-02", cont=8),
                   T61._g("O1", ini="2026-01-26", ult="2026-11-03", cont=4, omitido_count=2, ultimo_omitido_on="2026-10-30T17:08:52+00:00"),
                   T61._g("T1", importe=500, importe_cuota=500, ini="2026-05-01", ult="2026-12-03", cont=8, cuenta_id="C1"),
                   T61._i("II", importe=270.3, tipo_id="TX", ini="2026-08-01", ult="2026-11-30", cont=6)])


def _res(d):
    return {r["id"]: r for r in R.reglas_p8(d.filas, P5.CORTE_D, P5.FECHA_INICIO_LEDGER, TH)}


def _mut(d):
    return copy.deepcopy(d.filas)


def _inc(f):
    return R.r27(f, P5.CORTE_D, P5.FECHA_INICIO_LEDGER, TH)["obtenido"]["incumplimientos"]


def test_reglas_nuevas_pasan_sobre_el_dataset_de_p5(ds):
    res = _res(ds)
    assert {k: v["estado"] for k, v in res.items()} == {"RC-R17D": "PASS", "RC-R27": "PASS", "RC-R28": "PASS"}
    assert res["RC-R27"]["obtenido"]["hechos_recon"] == 4 + 8 + 4 and res["RC-R27"]["obtenido"]["incumplimientos"] == {}
    assert R.p7_integridad(ds.filas)["estado"] == "PASS"


def test_las_reglas_de_o3_siguen_en_pass_con_hechos_recon_en_el_dataset(ds):
    res = {r["id"]: r for r in RO3.reglas_p8(ds.filas, P5.CORTE_D, P5.FECHA_INICIO_LEDGER, TH)}
    assert {k: v["estado"] for k, v in res.items() if k != "O3-R29"} == {"O3-R17D": "PASS", "O3-R27": "PASS", "O3-R28": "PASS"}
    assert res["O3-R27"]["obtenido"]["hechos_inferidos"] == 8 and RO3.p7_integridad(ds.filas)["estado"] == "PASS"


def test_r17_desglose_separa_recon_de_inferidos_y_de_reales(ds):
    o = _res(ds)["RC-R17D"]["obtenido"]
    assert o["recon"] == {"GASTO": 4, "INGRESO": 4} and o["hechos_recon"] == 16 and o["hechos_con_efectos_incoherentes"] == 0
    assert o["total"]["GASTO"] == o["reales"]["GASTO"] + o["recon"]["GASTO"] == 12  # los 8 de O3 quedan en `reales` (su desglose es O3-R17D)


def test_r17_falla_si_un_gasto_pierde_su_efecto_o_una_transferencia_gana_uno(ds):
    f = _mut(ds)
    eid = next(k for k, e in f["hecho_efectos"].items() if str(e["hecho_id"]) in R.hechos_recon(f))
    hid = str(f["hecho_efectos"][eid]["hecho_id"])
    del f["hecho_efectos"][eid]
    assert R.r17_desglose(f, TH)["estado"] == "FAIL"
    f = _mut(ds)
    tr = next(h for h in R.hechos_recon(f) if str(f["hechos_financieros"][h]["tipo_hecho_id"]) == str(TH["TRANSFERENCIA"]))
    f["hecho_efectos"]["x"] = {"id": "x", "hecho_id": tr, "tipo_efecto": "GASTO", "importe_delta": Decimal("1"), "categoria_id": None}
    assert R.r17_desglose(f, TH)["estado"] == "FAIL"


def test_r27_detecta_hecho_sin_marca_o_nota(ds):
    f = _mut(ds)
    hid = next(iter(R.hechos_recon(f)))
    f["hechos_financieros"][hid]["notas"] = "otra cosa"
    assert _inc(f)["marca_y_nota_no_coinciden"] >= 1 and _inc(f)["sin_estimado_en_la_nota"] >= 1


def test_r27_detecta_posterior_al_corte_tesoreria_etiqueta_y_atribucion(ds):
    f = _mut(ds)
    hs = sorted(h for h in R.hechos_recon(f) if str(f["hechos_financieros"][h]["tipo_hecho_id"]) == str(TH["GASTO"]))
    f["hechos_financieros"][hs[0]]["fecha_hecho"] = "2026-12-09"
    f["hecho_movimientos_tesoreria"]["x"] = {"id": "x", "hecho_id": hs[1], "movimiento_id": "m"}
    for k, x in list(f["hecho_etiquetas"].items()):
        if str(x["hecho_id"]) == hs[2]:
            del f["hecho_etiquetas"][k]
    ef = next(e for e in f["hecho_efectos"].values() if str(e["hecho_id"]) == hs[3])
    for a in f["efecto_atribuciones"].values():
        if a["efecto_id"] == ef["id"]:
            a["importe_atribuido"] = Decimal("1")
    inc = _inc(f)
    for k in ("posterior_al_corte_o_en_seguimiento", "con_tesoreria", "sin_etiqueta", "atribucion_no_cuadra"):
        assert inc[k] == 1, k


def test_r27_detecta_una_transferencia_con_efectos_y_un_tipo_ajeno(ds):
    f = _mut(ds)
    tr = next(h for h in sorted(R.hechos_recon(f)) if str(f["hechos_financieros"][h]["tipo_hecho_id"]) == str(TH["TRANSFERENCIA"]))
    f["hecho_efectos"]["x"] = {"id": "x", "hecho_id": tr, "tipo_efecto": "GASTO", "importe_delta": Decimal("1"), "categoria_id": None}
    assert _inc(f)["transferencia_con_efectos"] == 1
    f = _mut(ds)
    h = sorted(R.hechos_recon(f))[0]
    f["hechos_financieros"][h]["tipo_hecho_id"] = TH["REEMBOLSO"]
    assert _inc(f)["tipo_no_gasto_ingreso_ni_transferencia"] == 1


def test_r27_detecta_efectos_distinto_de_uno_y_una_version_de_marca_distinta(ds):
    f = _mut(ds)
    g = next(h for h in sorted(R.hechos_recon(f)) if str(f["hechos_financieros"][h]["tipo_hecho_id"]) == str(TH["GASTO"]))
    ef = next(e for e in f["hecho_efectos"].values() if str(e["hecho_id"]) == g)
    f["hecho_efectos"]["dup"] = dict(ef, id="dup")
    assert _inc(f)["efectos_distinto_de_uno"] == 1
    f = _mut(ds)
    m = next(m for m in f["mapeos_importacion"].values() if str(m["transformacion_codigo"]).startswith(RO.CODIGO_TRANSFORMACION))
    m["transformacion_version"] = "otra"
    assert "versiones_de_marca_distintas" in _inc(f)


def test_r28_pasa_sin_duplicados_ni_doble_conteo(ds):
    o = _res(ds)["RC-R28"]["obtenido"]
    assert o["pares_regla_fecha_duplicados"] == 0 and o["doble_conteo"] == 0 and o["hechos_recon"] == 16


def test_r28_detecta_un_par_regla_fecha_duplicado(ds):
    f = _mut(ds)
    h1, h2 = [h for h, o in R.hechos_recon(f).items() if o == next(iter(R.hechos_recon(f).values()))][:2]
    f["hechos_financieros"][h2]["fecha_hecho"] = f["hechos_financieros"][h1]["fecha_hecho"]
    assert R.r28(f)["obtenido"]["pares_regla_fecha_duplicados"] == 1 and R.r28(f)["estado"] == "FAIL"


@pytest.mark.parametrize("dias,doble", [(3, 1), (4, 0)])
def test_r28_doble_conteo_con_cotidiano_real_y_tolerancia_de_3_dias(monkeypatch, dias, doble):
    T81._dirigir(monkeypatch, {(G, "C1"): (RO.CONTADOR, None)})
    d = T81._t([T61._g("C1", cont=1, ini="2026-09-01", ult="2026-11-02", proveedor_id="PT"), T61._cot("C1X", "2026-09-20", 12.5)])
    f = _mut(d)
    cot = next(str(m["registro_destino_id"]) for m in f["mapeos_importacion"].values()
               if m["tabla_destino"] == "hechos_financieros" and
               f["registros_origen_importacion"][str(m["registro_origen_id"])]["contenedor_origen"] == "public.gastos_cotidianos")
    f["hechos_financieros"][cot]["fecha_hecho"] = f"2026-11-{2 + dias:02d}"
    assert R.r28(f)["obtenido"]["doble_conteo"] == doble
    assert (R.r28(f)["estado"] == "FAIL") is bool(doble)


def test_las_salidas_son_solo_agregados(ds):
    for r in _res(ds).values():
        txt = repr(r["obtenido"])
        assert "REGLA" not in txt and "2026-" not in txt


def test_p7_sano_y_detecta_huerfanos_marcas_inconsistentes_y_origen(ds):
    assert R.p7_integridad(ds.filas)["estado"] == "PASS"
    f = _mut(ds)
    hid = next(iter(R.hechos_recon(f)))
    xid = next(k for k, x in f["hecho_etiquetas"].items() if str(x["hecho_id"]) == hid)
    f["hecho_etiquetas"][xid]["hecho_id"] = "00000000-0000-0000-0000-000000000000"
    r = R.p7_integridad(f)
    assert r["estado"] == "FAIL" and r["fallos"]["hecho_etiquetas_huerfano"] == 1
    f = _mut(ds)
    for m in f["mapeos_importacion"].values():
        if m["tabla_destino"] == "efecto_atribuciones" and str(m["transformacion_codigo"]).startswith(RO.CODIGO_TRANSFORMACION):
            m["transformacion_codigo"] = "RV3_P5.x"
            break
    assert R.p7_integridad(f)["fallos"]["efecto_atribuciones_marca_inconsistente"] == 1
    f = _mut(ds)
    for m in f["mapeos_importacion"].values():
        if m["tabla_destino"] == "hechos_financieros" and str(m["transformacion_codigo"]).startswith(RO.CODIGO_TRANSFORMACION):
            m["registro_origen_id"] = "00000000-0000-0000-0000-000000000001"
            break
    assert R.p7_integridad(f)["fallos"]["origen_inexistente"] == 1


def test_sin_hechos_recon_las_reglas_pasan_vacias(monkeypatch):
    T81._dirigir(monkeypatch, {})
    d = T81._t([T61._g("GA")])
    assert {k: v["estado"] for k, v in _res(d).items()} == {"RC-R17D": "PASS", "RC-R27": "PASS", "RC-R28": "PASS"}
    assert R.p7_integridad(d.filas)["hechos_recon"] == 0
