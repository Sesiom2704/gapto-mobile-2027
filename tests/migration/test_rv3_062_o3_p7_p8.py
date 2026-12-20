# ============================================================
# GAPTO MOBILE 2027
# Fichero: test_rv3_062_o3_p7_p8.py
# Ruta: tests/migration/test_rv3_062_o3_p7_p8.py
# Descripcion: RV3-BIS / RV3-D007 (17ag, O3), mandato RECURRENTES_O3 F3 [F06-93]. Corpus SINTETICO sin PII, sin base de
#              datos. Reglas nuevas de P8 (O3-R17D, O3-R27, O3-R28, O3-R29) e integridad P7 de lo inferido
#              (rv3bis_o3_p7_p8.py) sobre el dataset de P5, y su capacidad de DETECTAR (mutaciones del dataset):
#              marca ausente, hecho posterior al corte, con tesoreria, sin efectos, duplicado, doble conteo y
#              huerfanos. Ademas: la disposicion R02 de ingresos_cobrados / cuotas_pagadas pasa a
#              MATERIALIZADO_INFERIDO solo si la columna materializo algo (Q-R02-7 acotada) y la lectura del
#              contador no cambia la clase del resto.
# Version: 0.1.0  -- F06 1220 O3 F3 (RV3-D007; mandato RECURRENTES_O3).
# ============================================================
from __future__ import annotations

import copy
import importlib.util
from decimal import Decimal
from pathlib import Path

import pytest

_s61 = importlib.util.spec_from_file_location("t61_062", Path(__file__).resolve().parent /
                                              "test_rv3_061_o3_recurrentes_p5.py")
T61 = importlib.util.module_from_spec(_s61)
_s61.loader.exec_module(T61)
P5, F, O3 = T61.P5, T61.F, T61.O3
cfg = T61.cfg  # mismos catalogos aislados que el modulo de integracion
DOMINIO_5 = True
DOMINIO_6 = True
_s = importlib.util.spec_from_file_location("rv3bis_o3_p7_p8_t062", Path(P5.__file__).resolve().parent / "rv3bis_o3_p7_p8.py")
R = importlib.util.module_from_spec(_s)
import sys  # noqa: E402
sys.modules["rv3bis_o3_p7_p8_t062"] = R
_s.loader.exec_module(R)
TH = P5.TIPOS_HECHO_SEED
G, I = T61.G, T61.I


def _ds(extra=None):
    return T61._t(extra or [T61._g("GA"), T61._i("IA", cont=5, ini="2026-08-01")])


def _res(ds):
    return {r["id"]: r for r in R.reglas_p8(ds.filas, P5.CORTE_D, P5.FECHA_INICIO_LEDGER, TH)}


def _mut(ds):
    return copy.deepcopy(ds.filas)


# ------------------------------------------------------------------ reglas nuevas sobre el dataset sano
def test_reglas_nuevas_pasan_sobre_el_dataset_de_p5():
    res = _res(_ds())
    assert {k: v["estado"] for k, v in res.items()} == {"O3-R17D": "PASS", "O3-R27": "PASS", "O3-R28": "PASS", "O3-R29": "PASS"}


def test_r17_desglose_separa_inferidos_de_reales():
    ds = _ds([T61._g("GA"), T61._g("GP", per="PAGO UNICO", rango_pago=T61.N, cont=1, ult="2026-08-05")])
    o = _res(ds)["O3-R17D"]["obtenido"]
    assert o["inferidos"]["GASTO"] == 8 and o["reales"]["GASTO"] == 1 and o["total"]["GASTO"] == 9
    assert o["hechos_inferidos"] == 8 and o["inferidos_sin_efectos"] == 0


def test_r17_falla_si_un_hecho_inferido_pierde_su_efecto():
    f = _mut(_ds())
    eid = next(k for k, e in f["hecho_efectos"].items())
    del f["hecho_efectos"][eid]
    assert R.r17_desglose(f)["estado"] == "FAIL"


def test_r27_detecta_hecho_inferido_sin_marca_o_nota():
    ds = _ds()
    f = _mut(ds)
    hid = next(iter(R.hechos_inferidos(f)))
    f["hechos_financieros"][hid]["notas"] = "otra cosa"
    r = R.r27(f, P5.CORTE_D, P5.FECHA_INICIO_LEDGER, TH)
    assert r["estado"] == "FAIL" and r["obtenido"]["incumplimientos"]["marca_y_nota_no_coinciden"] >= 1


def test_r27_detecta_el_hecho_posterior_al_corte_o_en_seguimiento():
    f = _mut(_ds())
    hid = next(iter(R.hechos_inferidos(f)))
    f["hechos_financieros"][hid]["fecha_hecho"] = "2026-12-09"
    assert "posterior_al_corte_o_en_seguimiento" in R.r27(f, P5.CORTE_D, P5.FECHA_INICIO_LEDGER, TH)["obtenido"]["incumplimientos"]


def test_r27_detecta_tesoreria_en_un_inferido():
    f = _mut(_ds())
    hid = next(iter(R.hechos_inferidos(f)))
    f["hecho_movimientos_tesoreria"]["x"] = {"id": "x", "hecho_id": hid, "movimiento_id": "m"}
    assert "con_tesoreria" in R.r27(f, P5.CORTE_D, P5.FECHA_INICIO_LEDGER, TH)["obtenido"]["incumplimientos"]


def test_r27_detecta_falta_de_estimado_etiqueta_atribucion_y_tipo():
    f = _mut(_ds())
    hs = sorted(R.hechos_inferidos(f))
    f["hechos_financieros"][hs[0]]["notas"] = "Reconstruido V3 sin la palabra clave"
    for k, x in list(f["hecho_etiquetas"].items()):
        if str(x["hecho_id"]) == hs[1]:
            del f["hecho_etiquetas"][k]
    ef = next(e for e in f["hecho_efectos"].values() if str(e["hecho_id"]) == hs[2])
    for a in f["efecto_atribuciones"].values():
        if a["efecto_id"] == ef["id"]:
            a["importe_atribuido"] = Decimal("1")
    f["hechos_financieros"][hs[3]]["tipo_hecho_id"] = TH["TRANSFERENCIA"]
    inc = R.r27(f, P5.CORTE_D, P5.FECHA_INICIO_LEDGER, TH)["obtenido"]["incumplimientos"]
    for k in ("sin_estimado_en_la_nota", "sin_etiqueta", "atribucion_no_cuadra", "tipo_no_gasto_ni_ingreso"):
        assert inc[k] == 1, k


def test_r27_detecta_una_version_de_marca_distinta():
    f = _mut(_ds())
    m = next(m for m in f["mapeos_importacion"].values() if str(m["transformacion_codigo"]).startswith(O3.CODIGO_TRANSFORMACION))
    m["transformacion_version"] = "otra"
    assert "versiones_de_marca_distintas" in R.r27(f, P5.CORTE_D, P5.FECHA_INICIO_LEDGER, TH)["obtenido"]["incumplimientos"]


# ------------------------------------------------------------------ unicidad y doble conteo
def test_r28_pasa_sin_duplicados_ni_doble_conteo():
    o = _res(_ds())["O3-R28"]["obtenido"]
    assert o["pares_regla_fecha_duplicados"] == 0 and o["doble_conteo"] == 0 and o["hechos_inferidos"] == 13


def test_r28_detecta_un_par_regla_fecha_duplicado():
    f = _mut(_ds())
    h1, h2 = sorted(R.hechos_inferidos(f))[:2]
    f["hechos_financieros"][h2]["fecha_hecho"] = f["hechos_financieros"][h1]["fecha_hecho"]
    if R.hechos_inferidos(f)[h1] == R.hechos_inferidos(f)[h2]:
        assert R.r28(f)["obtenido"]["pares_regla_fecha_duplicados"] == 1
    else:  # distinto origen: no es duplicado; forzamos el mismo origen
        for m in f["mapeos_importacion"].values():
            if m["tabla_destino"] == "hechos_financieros" and m["registro_destino_id"] == h2:
                m["registro_origen_id"] = R.hechos_inferidos(f)[h1]
        assert R.r28(f)["obtenido"]["pares_regla_fecha_duplicados"] == 1


def test_r28_detecta_doble_conteo_con_un_cotidiano_real():
    # el generador desactiva su propia guardia: se compara DESPUES de generar, sobre el dataset resultante
    ds = T61._t([T61._g("GA", cont=3, ini="2026-10-01", proveedor_id="PT"), T61._cot("C1X", "2026-09-20", 12.5)])
    f = _mut(ds)
    assert R.r28(f)["obtenido"]["doble_conteo"] == 0
    cot = next(h for h, o in ((str(m["registro_destino_id"]), str(m["registro_origen_id"]))
                              for m in f["mapeos_importacion"].values() if m["tabla_destino"] == "hechos_financieros")
               if f["registros_origen_importacion"][o]["contenedor_origen"] == "public.gastos_cotidianos")
    f["hechos_financieros"][cot]["fecha_hecho"] = "2026-11-03"  # a 1 dia de una ocurrencia inferida (11-02)
    assert R.r28(f)["obtenido"]["doble_conteo"] == 1 and R.r28(f)["estado"] == "FAIL"


@pytest.mark.parametrize("dias,doble", [(3, 1), (4, 0)])
def test_r28_tolerancia_de_3_dias_inclusive(dias, doble):
    ds = T61._t([T61._g("GA", cont=1, ini="2026-11-01", ult="2026-11-02", proveedor_id="PT"),
                 T61._cot("C1X", "2026-09-20", 12.5)])
    f = _mut(ds)
    cot = next(str(m["registro_destino_id"]) for m in f["mapeos_importacion"].values()
               if m["tabla_destino"] == "hechos_financieros" and
               f["registros_origen_importacion"][str(m["registro_origen_id"])]["contenedor_origen"] == "public.gastos_cotidianos")
    f["hechos_financieros"][cot]["fecha_hecho"] = f"2026-11-{2 + dias:02d}"
    assert R.r28(f)["obtenido"]["doble_conteo"] == doble


# ------------------------------------------------------------------ contraste informativo
def test_r29_es_informativo_y_nunca_fail():
    ds = _ds()
    f = _mut(ds)
    r = R.r29(f)
    assert r["estado"] in ("PASS", "DELTA_CLASIFICADO") and r["obtenido"]["meses_con_inferidos"] == 8
    # con un cierre de agosto de 1 EUR, lo inferido lo supera: DELTA, no FAIL
    met = {"id": "M1", "codigo": "LEGACY_V3_GASTOS_REALES_TOTAL"}
    f["metricas_definicion"]["M1"] = met
    f["cierres_mensuales"]["C1"] = {"id": "C1", "periodo_desde": "2026-08-01"}
    f["cierre_metricas"]["X1"] = {"id": "X1", "cierre_id": "C1", "metrica_id": "M1", "clave_desglose": None,
                                  "valor_numeric": Decimal("1")}
    r = R.r29(f)
    assert r["estado"] == "DELTA_CLASIFICADO" and r["obtenido"]["meses_donde_lo_inferido_supera_al_cierre"] == 1
    f["cierre_metricas"]["X1"]["valor_numeric"] = Decimal("1000")
    assert R.r29(f)["estado"] == "PASS"


def test_las_salidas_son_solo_agregados():
    for r in _res(_ds()).values():
        txt = repr(r["obtenido"])
        assert "REGLA" not in txt and "2026-" not in txt


# ------------------------------------------------------------------ P7
def test_p7_integridad_sana_y_detecta_huerfanos_y_marcas_inconsistentes():
    ds = _ds()
    assert R.p7_integridad(ds.filas)["estado"] == "PASS"
    f = _mut(ds)
    hid = next(iter(R.hechos_inferidos(f)))
    xid = next(k for k, x in f["hecho_etiquetas"].items() if str(x["hecho_id"]) == hid)
    f["hecho_etiquetas"][xid]["hecho_id"] = "00000000-0000-0000-0000-000000000000"
    r = R.p7_integridad(f)
    assert r["estado"] == "FAIL" and r["fallos"]["hecho_etiquetas_huerfano"] == 1
    f = _mut(ds)
    for m in f["mapeos_importacion"].values():  # un hijo pierde la marca
        if m["tabla_destino"] == "efecto_atribuciones":
            m["transformacion_codigo"] = "RV3_P5.x"
            break
    assert R.p7_integridad(f)["fallos"]["efecto_atribuciones_marca_inconsistente"] == 1
    f = _mut(ds)
    for m in f["mapeos_importacion"].values():
        if m["tabla_destino"] == "hechos_financieros" and str(m["transformacion_codigo"]).startswith(O3.CODIGO_TRANSFORMACION):
            m["registro_origen_id"] = "00000000-0000-0000-0000-000000000001"
            break
    assert R.p7_integridad(f)["fallos"]["origen_inexistente"] == 1


# ------------------------------------------------------------------ R02: disposicion de los dos campos
def test_r02_los_contadores_pasan_a_materializado_inferido_solo_si_materializaron():
    fuente = {I: {"A": {"id": "A", "ingresos_cobrados": 4}}, G: {"B": {"id": "B", "cuotas_pagadas": 3}}}
    ds = P5.Dataset(owner=F.uuid_v3("TEST", "o", "usuarios", "u"))
    ds.trazabilidad["o3_campos_materializados"] = [f"{I}.ingresos_cobrados", f"{G}.cuotas_pagadas"]
    r = P5.r02_disposicion_campos(ds, fuente, set())
    assert r["R02_por_clase"] == {"IDENTIDAD_ORIGEN": 2, "MATERIALIZADO_INFERIDO": 2} and r["R02_campos_b0"] == 4
    # solo los ingresos materializaron: cuotas_pagadas de gastos conserva su clase anterior (aqui: CONSUMIDO)
    ds.trazabilidad["o3_campos_materializados"] = [f"{I}.ingresos_cobrados"]
    r = P5.r02_disposicion_campos(ds, fuente, {(G, "cuotas_pagadas")})
    assert r["R02_por_clase"] == {"CONSUMIDO": 1, "IDENTIDAD_ORIGEN": 2, "MATERIALIZADO_INFERIDO": 1}


def test_r02_sin_materializacion_ingresos_cobrados_sigue_control_derivado():
    fuente = {I: {"A": {"id": "A", "ingresos_cobrados": 4}}}
    ds = P5.Dataset(owner=F.uuid_v3("TEST", "o", "usuarios", "u"))
    r = P5.r02_disposicion_campos(ds, fuente, set())
    assert r["R02_por_clase"].get("CONTROL_DERIVADO") == 1 and "MATERIALIZADO_INFERIDO" not in r["R02_por_clase"]


def test_leer_el_contador_para_decidir_no_lo_registra_como_consumido(monkeypatch):
    leidos = set()
    original = P5.fu.fuente_b0
    monkeypatch.setattr(P5.fu, "fuente_b0", lambda b: P5._instrumentar(original(b), leidos))
    _ds()
    assert (I, "ingresos_cobrados") not in leidos and (G, "cuotas_pagadas") not in leidos
    assert (G, "ultimo_pago_on") in leidos and (I, "ultimo_ingreso_on") in leidos


def test_la_reconstruccion_publica_los_campos_materializados_en_la_trazabilidad():
    ds = _ds()
    assert ds.trazabilidad["o3_campos_materializados"] == [f"{G}.cuotas_pagadas", f"{I}.ingresos_cobrados"]
    ds = _ds([T61._g("GA", cont=3)])  # ambigua: no materializa nada
    assert ds.trazabilidad["o3_campos_materializados"] == []
