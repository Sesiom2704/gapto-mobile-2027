# ============================================================
# GAPTO MOBILE 2027
# Fichero: test_rv3_072_rentas_sint_p7_p8.py
# Ruta: tests/migration/test_rv3_072_rentas_sint_p7_p8.py
# Descripcion: RENTAS_SINT (17aw/17ax; mandato RENTAS_SINT_IMPL). Reglas P8 y P7 de las rentas sinteticas
#              (rv3bis_rentas_p7_p8.py) sobre el dataset de P5 con corpus SINTETICO: PASS sobre el dataset correcto y FAIL
#              discriminante ante cada manipulacion (marca perdida, tesoreria, tercero, importe fuera de banda, categoria,
#              atribucion que no cuadra, mes duplicado, doble conteo, hijo huerfano). RS-NOI informativa (DELTA con NOI
#              negativo, nunca FAIL) y solo agregados en las salidas.
# Version: 0.1.0  -- 1220 RENT [SIN-ID] (CANDIDATO N1; no se integra).
# ============================================================
from __future__ import annotations

import copy
import importlib.util
import json
from decimal import Decimal
from pathlib import Path

import pytest

_s71 = importlib.util.spec_from_file_location("t71_072", Path(__file__).resolve().parent / "test_rv3_071_rentas_sint_p5.py")
T71 = importlib.util.module_from_spec(_s71)
_s71.loader.exec_module(T71)
cfg = T71.cfg  # misma configuracion autouse
P5, F = T71.P5, T71.F
_sr = importlib.util.spec_from_file_location("rs_p7p8_072", Path(__file__).resolve().parents[2] / "scripts" / "migration_v3" /
                                            "rv3bis_rentas_p7_p8.py")
R = importlib.util.module_from_spec(_sr)
_sr.loader.exec_module(R)
DOMINIO_5 = True
DOMINIO_6 = True
CORTE, LEDGER = "2026-12-08", "2026-12-09"


def _filas():
    return copy.deepcopy(T71._t().filas)


def _regla(filas, rid):
    return next(r for r in R.reglas_p8(filas, CORTE, LEDGER, P5.TIPOS_HECHO_SEED) if r["id"] == rid)


def _hechos(filas):
    return sorted(R.hechos_sinteticos(filas))


def test_dataset_correcto_todo_pass():
    f = _filas()
    res = R.reglas_p8(f, CORTE, LEDGER, P5.TIPOS_HECHO_SEED)
    assert [r["id"] for r in res] == ["RS-R17D", "RS-R27", "RS-R28", "RS-NOI"]
    assert [r["estado"] for r in res] == ["PASS"] * 4
    assert R.p7_integridad(f)["estado"] == "PASS"
    assert len(R.hechos_sinteticos(f)) == 12


def test_r17_descuenta_lo_sintetico_de_lo_real():
    f = _filas()
    r = _regla(f, "RS-R17D")
    o = r["obtenido"]
    assert o["hechos_sinteticos"] == 12 and o["sinteticos"] == {"INGRESO": 12}
    assert o["total"]["INGRESO"] == o["reales"].get("INGRESO", 0) + 12


def test_las_salidas_son_solo_agregados():
    f = _filas()
    txt = json.dumps([R.reglas_p8(f, CORTE, LEDGER, P5.TIPOS_HECHO_SEED), R.p7_integridad(f)], default=str)
    assert not any(str(h["id"]) in txt for h in f["hechos_financieros"].values())
    assert "Alquiler" not in txt  # ni conceptos ni nombres: recuentos


def _romper(mut, regla, clave):
    f = _filas()
    mut(f)
    r = _regla(f, regla)
    assert r["estado"] == "FAIL", (regla, r["obtenido"])
    assert clave in json.dumps(r["obtenido"]), (clave, r["obtenido"])


def test_fail_si_se_pierde_la_marca_de_un_hecho():
    def m(f):
        h = _hechos(f)[0]
        for k in [k for k, x in f["mapeos_importacion"].items() if x["tabla_destino"] == "hechos_financieros"
                  and x["registro_destino_id"] == h]:
            f["mapeos_importacion"][k]["transformacion_codigo"] = "RV3BIS_P5.OTRA"
    f = _filas()
    m(f)
    assert len(R.hechos_sinteticos(f)) == 11 and R.p7_integridad(f)["estado"] == "FAIL"  # sus hijos siguen marcados


def test_fail_si_falta_la_nota():
    _romper(lambda f: f["hechos_financieros"][_hechos(f)[0]].update(notas="otra"), "RS-R27", "sin_marca_en_la_nota")


def test_fail_si_hay_tesoreria():
    def m(f):
        f["hecho_movimientos_tesoreria"]["x"] = {"id": "x", "hecho_id": _hechos(f)[0]}
    _romper(m, "RS-R27", "con_tesoreria")


def test_fail_si_hay_tercero():
    def m(f):
        f["hecho_terceros"]["t"] = {"id": "t", "hecho_id": _hechos(f)[0], "tercero_id": "z"}
    _romper(m, "RS-R27", "con_tercero")


def test_fail_si_el_importe_sale_de_la_banda_o_del_paso():
    def m(f):
        h = _hechos(f)[0]
        f["hechos_financieros"][h]["importe_total"] = Decimal("451")
    _romper(m, "RS-R27", "importe_fuera_de_banda")
    def m2(f):
        for h in _hechos(f):
            f["hechos_financieros"][h]["importe_total"] = Decimal("5000")
    _romper(m2, "RS-R27", "importe_fuera_de_banda")


def test_fail_si_el_importe_no_es_constante_por_contrato():
    def m(f):
        f["hechos_financieros"][_hechos(f)[0]]["importe_total"] = Decimal("475") if \
            f["hechos_financieros"][_hechos(f)[0]]["importe_total"] != Decimal("475") else Decimal("500")
    _romper(m, "RS-R27", "importe_no_constante_por_contrato")


def test_fail_si_la_categoria_no_es_alquileres():
    def m(f):
        h = _hechos(f)[0]
        e = next(e for e in f["hecho_efectos"].values() if e["hecho_id"] == h)
        e["categoria_id"] = next(c["id"] for c in f["categorias_financieras"].values() if str(c["nombre"]).lower() != "alquileres")
    _romper(m, "RS-R27", "categoria_no_alquileres")


def test_fail_si_la_atribucion_no_cuadra():
    def m(f):
        h = _hechos(f)[0]
        e = next(e for e in f["hecho_efectos"].values() if e["hecho_id"] == h)
        a = next(a for a in f["efecto_atribuciones"].values() if a["efecto_id"] == e["id"])
        a["importe_atribuido"] = a["importe_atribuido"] - 1
    _romper(m, "RS-R27", "atribucion_no_cuadra")


def test_fail_si_falta_la_etiqueta_o_el_afecta_a():
    def m(f):
        h = _hechos(f)[0]
        for k in [k for k, x in f["hecho_etiquetas"].items() if x["hecho_id"] == h]:
            del f["hecho_etiquetas"][k]
    _romper(m, "RS-R27", "sin_etiqueta")
    def m2(f):
        h = _hechos(f)[0]
        for k in [k for k, x in f["hecho_entidades"].items() if x["hecho_id"] == h]:
            del f["hecho_entidades"][k]
    _romper(m2, "RS-R27", "afecta_a_distinto_de_una_propiedad")


def test_fail_si_hay_posterior_al_corte_o_en_el_seguimiento():
    _romper(lambda f: f["hechos_financieros"][_hechos(f)[0]].update(fecha_hecho="2026-12-10"), "RS-R27",
            "posterior_al_corte_o_en_seguimiento")


def test_fail_si_el_tipo_no_es_ingreso():
    _romper(lambda f: f["hechos_financieros"][_hechos(f)[0]].update(tipo_hecho_id=P5.TIPOS_HECHO_SEED["GASTO"]), "RS-R27",
            "tipo_no_ingreso")


def test_fail_si_dos_hechos_comparten_contrato_y_mes():
    def m(f):
        hs = _hechos(f)
        a, b = f["hechos_financieros"][hs[0]], f["hechos_financieros"][hs[1]]
        b["fecha_hecho"] = a["fecha_hecho"]
    _romper(m, "RS-R27", "contrato_mes_duplicado")


def test_fail_si_hay_mas_de_12_por_contrato():
    def m(f):
        h0 = f["hechos_financieros"][_hechos(f)[0]]
        origen = next(x["registro_origen_id"] for x in f["mapeos_importacion"].values() if x["registro_destino_id"] == h0["id"]
                      and x["tabla_destino"] == "hechos_financieros")
        for n in range(3):
            hid = f"extra{n}"
            f["hechos_financieros"][hid] = {**h0, "id": hid, "fecha_hecho": f"2025-0{n + 1}-05"}
            f["mapeos_importacion"][f"mx{n}"] = {"id": f"mx{n}", "registro_origen_id": origen, "tabla_destino": "hechos_financieros",
                                                "registro_destino_id": hid,
                                                "transformacion_codigo": "RV3BIS_P5.17AW-RENTAS_SINT.hechos_financieros.x",
                                                "transformacion_version": "17aw-1"}
    f = _filas()
    m(f)
    assert "mas_de_12_por_contrato" in json.dumps(_regla(f, "RS-R27")["obtenido"])


def test_fail_de_doble_conteo_con_un_ingreso_real_del_mes():
    def m(f):
        h = f["hechos_financieros"][_hechos(f)[0]]
        e0 = next(e for e in f["hecho_efectos"].values() if e["hecho_id"] == h["id"])
        x0 = next(x for x in f["hecho_entidades"].values() if x["hecho_id"] == h["id"])
        f["hechos_financieros"]["real"] = {**h, "id": "real", "notas": None}
        f["hecho_efectos"]["er"] = {**e0, "id": "er", "hecho_id": "real"}
        f["hecho_entidades"]["xr"] = {**x0, "id": "xr", "hecho_id": "real"}
    f = _filas()
    m(f)
    r = _regla(f, "RS-R28")
    assert r["estado"] == "FAIL" and r["obtenido"]["doble_conteo"] == 1


def test_p7_detecta_hijo_huerfano_y_hijo_sin_marca():
    f = _filas()
    f["hecho_etiquetas"]["h"] = {"id": "h", "hecho_id": "no-existe", "etiqueta_id": "z"}
    p = R.p7_integridad(f)
    assert p["estado"] == "FAIL" and p["fallos"]["hecho_etiquetas_huerfano"] == 1
    f = _filas()
    k = next(k for k, m in f["mapeos_importacion"].items() if m["tabla_destino"] == "hecho_entidades"
             and str(m["transformacion_codigo"]).startswith("RV3BIS_P5.17AW-RENTAS_SINT"))
    f["mapeos_importacion"][k]["transformacion_codigo"] = "RV3BIS_P5.x"
    assert R.p7_integridad(f)["fallos"] == {"hecho_entidades_marca_inconsistente": 1}


def test_p7_detecta_origen_inexistente():
    f = _filas()
    k = next(k for k, m in f["mapeos_importacion"].items() if m["tabla_destino"] == "hechos_financieros"
             and str(m["transformacion_codigo"]).startswith("RV3BIS_P5.17AW-RENTAS_SINT"))
    f["mapeos_importacion"][k]["registro_origen_id"] = "zzz"
    assert R.p7_integridad(f)["fallos"] == {"origen_inexistente": 1}


# ------------------------------------------------------------------ NOI por vivienda (informativa)
def _gasto(f, fecha, imp, entidad=None):
    """Anade un gasto real imputado a la vivienda del contrato (AFECTA_A de nivel hecho)."""
    viv = next(iter(f["propiedades"]))
    f["hechos_financieros"]["g" + fecha] = {"id": "g" + fecha, "owner_user_id": "o", "tipo_hecho_id": P5.TIPOS_HECHO_SEED["GASTO"],
                                            "fecha_hecho": fecha, "estado": "ACTIVO", "importe_total": Decimal(imp)}
    f["hecho_efectos"]["e" + fecha] = {"id": "e" + fecha, "hecho_id": "g" + fecha, "tipo_efecto": "GASTO",
                                       "importe_delta": Decimal(imp), "categoria_id": "c"}
    f["hecho_entidades"]["x" + fecha] = {"id": "x" + fecha, "hecho_id": "g" + fecha, "efecto_id": None,
                                         "entidad_id": entidad or viv, "tipo_relacion": "AFECTA_A"}


def test_noi_positivo_con_gastos_menores_que_la_renta():
    f = _filas()
    _gasto(f, "2026-06-10", "100")
    a = R.noi_por_vivienda(f, CORTE)
    assert a["viviendas_con_renta_sintetica"] == 1 and a["viviendas_noi_negativo"] == 0
    assert a["viviendas_renta_sintetica_cubre_gastos"] == 1 and a["desde"] == "2026-01-01"
    assert _regla(f, "RS-NOI")["estado"] == "PASS"


def test_noi_negativo_es_delta_y_nunca_fail():
    f = _filas()
    _gasto(f, "2026-06-10", "999999")
    a = R.noi_por_vivienda(f, CORTE)
    assert a["viviendas_noi_negativo"] == 1 and a["viviendas_renta_sintetica_cubre_gastos"] == 0
    r = _regla(f, "RS-NOI")
    assert r["estado"] == "DELTA_CLASIFICADO"


def test_noi_ignora_gastos_fuera_de_la_ventana_y_financieros():
    f = _filas()
    _gasto(f, "2025-06-10", "999999")  # fuera de los 12 meses
    assert R.noi_por_vivienda(f, CORTE)["viviendas_noi_negativo"] == 0
    f2 = _filas()
    _gasto(f2, "2026-06-10", "999999")
    fin = "fin-1"
    f2["financiaciones"][fin] = {"entidad_id": fin}
    f2["hecho_entidades"]["xf"] = {"id": "xf", "hecho_id": "g2026-06-10", "efecto_id": None, "entidad_id": fin,
                                   "tipo_relacion": "AFECTA_A"}
    a = R.noi_por_vivienda(f2, CORTE)
    assert a["viviendas_noi_negativo"] == 0  # coste ligado a una financiacion: fuera del NOI (AJ-TA-13)
