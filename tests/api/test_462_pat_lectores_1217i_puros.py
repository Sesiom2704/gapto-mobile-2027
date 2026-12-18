# ============================================================
# GAPTO MOBILE 2027
# Fichero: test_462_pat_lectores_1217i_puros.py
# Ruta: tests/api/test_462_pat_lectores_1217i_puros.py
# Descripcion: Lectores PAT 1217i (contrato de lectores PAT v0.9): fichas 01 (cuota_proxima y orden E4), 04 (viviendas
#   sin participacion), 09 (componentes por naturaleza con atribucion del efecto), 11 (condiciones) y R3 (no_incluidos).
#   Calculo PURO: SIN base de datos y sin HTTP (los modulos son funciones sobre filas ya leidas). Cada valor esperado
#   esta calculado a mano. NO cubre el SQL de las lecturas ni la forma HTTP: eso queda para un test con base desechable
#   (ver RESUMEN de la tarea 1217i PAT).
# Version: 0.1.0 (F06 1217i PAT)
# Version: 0.1.1 (INTEG 1217i [F06-16]: renumerado de 458 a 462 por colision con test_458_f06_b1_val_desempate)
# ============================================================
from __future__ import annotations

import datetime as dt
import uuid
from decimal import Decimal

import vs01_api_helpers  # noqa: F401  (fija sys.path del backend; no abre ninguna conexion)

from app.patrimonio.vistas import comun as c
from app.patrimonio.vistas import financiaciones_v2 as v2
from app.patrimonio.vistas import no_incluidos as ni
from app.patrimonio.vistas import viviendas_relacionadas as vv

HOY = dt.date(2026, 10, 10)
YO = uuid.UUID("00000000-0000-0000-0000-0000000000aa")
OTRO = uuid.UUID("00000000-0000-0000-0000-0000000000bb")
SIEMPRE = dt.date(2000, 1, 1)


def cuota(numero, venc, total, estado="ABIERTA"):
    # (numero, vencimiento, total, interes, capital, version, prevision_id, estado_prevision, cuenta, hecho_pago)
    return (numero, venc, total, None, None, None, uuid.uuid4(), estado, None, None)


def part(pct, actor=YO, desde=SIEMPRE, hasta=None):
    return (actor, Decimal(pct), desde, hasta)


def proxima(cuotas, parts, **kw):
    return v2.cuota_proxima(cuotas, parts, YO, HOY, moneda=kw.pop("moneda", "EUR"), terminada=kw.pop("terminada", False))


# ------------------------------------------------------------------ 01 · cuota_proxima
def test_01_mi_parte_con_50_por_ciento():
    r = proxima([cuota(1, dt.date(2026, 11, 1), "1000.0000")], [part("50")])
    assert (r["estado"], r["total"], r["vencimiento"], r["motivo"]) == (c.CONOCIDO, "1000.00", "2026-11-01", None)
    assert r["mi_parte"] == {"estado": c.CONOCIDO, "importe": "500.00"}


def test_01_mi_parte_con_100_por_ciento():
    r = proxima([cuota(1, dt.date(2026, 11, 1), "800.0000")], [part("100")])
    assert r["mi_parte"] == {"estado": c.CONOCIDO, "importe": "800.00"}


def test_01_participacion_desconocida_no_es_100():
    r = proxima([cuota(1, dt.date(2026, 11, 1), "1000.0000")], [])
    assert r["estado"] == c.CONOCIDO and r["total"] == "1000.00"
    assert r["mi_parte"]["estado"] == c.DESCONOCIDO and r["mi_parte"]["importe"] is None


def test_01_participacion_a_la_fecha_de_vencimiento_no_la_de_hoy():
    # 100 % hasta el 31-10 y 50 % desde el 01-11: la cuota vence el 01-11 -> 500, no 1000 (discrimina P-05)
    parts = [part("100", hasta=dt.date(2026, 10, 31)), part("50", desde=dt.date(2026, 11, 1))]
    r = proxima([cuota(1, dt.date(2026, 11, 1), "1000.0000")], parts)
    assert r["mi_parte"]["importe"] == "500.00"


def test_01_participacion_cero_conocida_es_cero_no_desconocida():
    r = proxima([cuota(1, dt.date(2026, 11, 1), "1000.0000")], [part("100", actor=OTRO)])
    assert r["mi_parte"] == {"estado": c.CONOCIDO, "importe": "0.00"}


def test_01_cuota_desconocida_es_desconocida_no_cero():
    r = proxima([cuota(1, dt.date(2026, 11, 1), None)], [part("50")])
    assert r["estado"] == c.DESCONOCIDO and r["total"] is None
    assert r["mi_parte"] == {"estado": c.DESCONOCIDO, "importe": None}


def test_01_cuota_cero_conocida():
    r = proxima([cuota(1, dt.date(2026, 11, 1), "0.0000")], [part("50")])
    assert (r["estado"], r["total"]) == (c.CONOCIDO, "0.00")
    assert r["mi_parte"] == {"estado": c.CONOCIDO, "importe": "0.00"}


def test_01_sin_proxima_cuota_y_terminada_son_no_aplica():
    sin = proxima([cuota(1, dt.date(2026, 9, 1), "10.0000", "REALIZADA")], [part("50")])
    assert (sin["estado"], sin["motivo"], sin["vencimiento"]) == (c.NO_APLICA, v2.SIN_PROXIMA_CUOTA, None)
    fin = proxima([cuota(1, dt.date(2026, 11, 1), "10.0000")], [part("50")], terminada=True)
    assert (fin["estado"], fin["motivo"]) == (c.NO_APLICA, v2.FINANCIACION_TERMINADA)


def test_01_cuota_anterior_pendiente_u_omitida_sigue_mostrando_la_proxima_abierta():
    vencida = [cuota(1, dt.date(2026, 10, 1), "100.0000"), cuota(2, dt.date(2026, 11, 1), "100.0000")]
    r = proxima(vencida, [part("100")])
    assert r["numero"] == 2 and r["motivo"] == v2.CUOTA_ANTERIOR_PENDIENTE
    omitida = [cuota(1, dt.date(2026, 9, 1), "100.0000", "OMITIDA"), cuota(2, dt.date(2026, 11, 1), "100.0000")]
    assert proxima(omitida, [part("100")])["motivo"] == v2.CUOTA_ANTERIOR_PENDIENTE
    limpia = [cuota(1, dt.date(2026, 9, 1), "100.0000", "REALIZADA"), cuota(2, dt.date(2026, 11, 1), "100.0000")]
    assert proxima(limpia, [part("100")])["motivo"] is None


def test_01_moneda_distinta_no_calcula_mi_parte():
    r = proxima([cuota(1, dt.date(2026, 11, 1), "100.0000")], [part("50")], moneda="USD")
    assert r["estado"] == c.NO_APLICA and r["motivo"] == c.MONEDA_DISTINTA and r["total"] is None


# ------------------------------------------------------------------ 01 · orden E4
def _item(fid, importe, venc):
    return {"financiacion_id": fid, "cuota_proxima": {
        "vencimiento": venc, "mi_parte": {"estado": c.CONOCIDO if importe else c.DESCONOCIDO, "importe": importe}}}


def test_01_orden_e4_mi_parte_sin_dato_al_final_y_desempates():
    items = [_item("e", None, None), _item("a", "300.00", "2026-11-05"), _item("c", None, "2026-10-20"),
             _item("b", "500.00", "2026-11-02"), _item("f", "500.00", "2026-11-01"), _item("d", "500.00", "2026-11-01")]
    assert [i["financiacion_id"] for i in v2.ordenar_e4(items)] == ["d", "f", "b", "a", "c", "e"]


def test_01_orden_e4_item_sin_cuota_proxima_va_al_final():
    sin = {"financiacion_id": "z", "cuota_proxima": {"estado": c.NO_APLICA, "mi_parte": {"estado": c.NO_APLICA,
                                                                                         "importe": None}, "vencimiento": None}}
    assert [i["financiacion_id"] for i in v2.ordenar_e4([sin, _item("a", "1.00", "2026-11-01")])] == ["a", "z"]


# ------------------------------------------------------------------ 09 · componentes por naturaleza
def test_09_pago_con_capital_e_intereses_sin_sumar_naturalezas():
    efectos = [("DEUDA", "-700.0000", "COMPLETA", "-350.0000"), ("GASTO", "300.0000", "COMPLETA", "150.0000")]
    r = v2.componentes_hecho(efectos)
    assert [x["naturaleza"] for x in r] == ["CAPITAL", "INTERESES"]
    assert r[0] == {"naturaleza": "CAPITAL", "importe": "700.00", "mi_parte": {"estado": c.CONOCIDO, "importe": "350.00"}}
    assert r[1] == {"naturaleza": "INTERESES", "importe": "300.00", "mi_parte": {"estado": c.CONOCIDO, "importe": "150.00"}}


def test_09_la_atribucion_sale_del_efecto_no_de_un_porcentaje():
    # el efecto atribuye 300 al actor propio aunque su participacion actual sea 50 %: se usa 300
    r = v2.componentes_hecho([("GASTO", "300.0000", "COMPLETA", "300.0000")])
    assert r[0]["mi_parte"] == {"estado": c.CONOCIDO, "importe": "300.00"}


def test_09_atribucion_desconocida_no_es_cero():
    for efecto in (("GASTO", "300.0000", "NO_DISPONIBLE", "0"), ("GASTO", "300.0000", "PARCIAL", "10.0000"),
                   ("GASTO", "300.0000", "COMPLETA", None)):
        r = v2.componentes_hecho([efecto])
        assert r[0]["importe"] == "300.00"
        assert r[0]["mi_parte"] == {"estado": c.DESCONOCIDO, "importe": None}


def test_09_efecto_completo_atribuido_a_otros_es_cero_conocido():
    r = v2.componentes_hecho([("GASTO", "300.0000", "COMPLETA", "0")])
    assert r[0]["mi_parte"] == {"estado": c.CONOCIDO, "importe": "0.00"}


def test_09_mezcla_conocido_y_desconocido_es_parcial_con_subtotal():
    r = v2.componentes_hecho([("GASTO", "100.0000", "COMPLETA", "50.0000"), ("GASTO", "40.0000", "NO_DISPONIBLE", "0")])
    assert r[0]["importe"] == "140.00"
    assert r[0]["mi_parte"] == {"estado": c.PARCIAL, "importe": "50.00"}


def test_09_otros_efectos_van_a_otros_y_el_orden_es_fijo():
    r = v2.componentes_hecho([("INGRESO", "5.0000", "COMPLETA", "5.0000"), ("GASTO", "1.0000", "COMPLETA", "1.0000"),
                              ("DEUDA", "-2.0000", "COMPLETA", "-2.0000")])
    assert [x["naturaleza"] for x in r] == ["CAPITAL", "INTERESES", "OTROS"]


# ------------------------------------------------------------------ 11 · condiciones
def _ver(desde, tipo="VARIABLE", dif="0.80", idx="EURIBOR_12M"):
    return {"vigente_desde": desde, "tipo_interes": tipo, "diferencial": dif, "indice_referencia": idx}


def test_11_separa_vigente_historicas_y_futuras():
    vs = [_ver(dt.date(2020, 1, 1)), _ver(dt.date(2025, 1, 1)), _ver(dt.date(2027, 1, 1))]
    r = v2.condiciones(vs, HOY)
    cond = r["condiciones"]
    assert cond["vigente"]["vigente_desde"] == dt.date(2025, 1, 1)
    assert [x["vigente_desde"] for x in cond["historicas"]] == [dt.date(2020, 1, 1)]
    assert [x["vigente_desde"] for x in cond["futuras"]] == [dt.date(2027, 1, 1)]
    assert set(cond["vigente"]) == {"vigente_desde", "tipo", "diferencial", "indice"}


def test_11_version_que_empieza_hoy_es_la_vigente():
    r = v2.condiciones([_ver(dt.date(2020, 1, 1)), _ver(HOY)], HOY)["condiciones"]
    assert r["vigente"]["vigente_desde"] == HOY and len(r["historicas"]) == 1 and r["futuras"] == []


def test_11_diferencial_o_indice_desconocidos_son_null_con_estado_nunca_cero():
    r = v2.condiciones([_ver(dt.date(2020, 1, 1), tipo="FIJO", dif=None, idx=None)], HOY)["condiciones"]["vigente"]
    assert r["diferencial"] == {"estado": c.DESCONOCIDO, "valor": None}
    assert r["indice"] == {"estado": c.DESCONOCIDO, "valor": None}
    assert v2.condiciones([_ver(dt.date(2020, 1, 1), dif="0")], HOY)["condiciones"]["vigente"]["diferencial"] == {
        "estado": c.CONOCIDO, "valor": "0"}


def test_11_sin_versiones_y_revisar_tipo_lo_decide_el_servidor():
    r = v2.condiciones([], HOY)
    assert r["condiciones"] == {"vigente": None, "historicas": [], "futuras": []}
    assert r["revisar_tipo"]["disponible"] is False and r["revisar_tipo"]["motivo"] == c.MAS_ADELANTE
    solo_futuras = v2.condiciones([_ver(dt.date(2027, 1, 1))], HOY)["condiciones"]
    assert solo_futuras["vigente"] is None and len(solo_futuras["futuras"]) == 1


# ------------------------------------------------------------------ 04 · viviendas sin participacion
def _prop(nombre, adq=None, sal=None):
    return (uuid.uuid4(), nombre, adq, sal)


def test_04_separacion_por_identidad_disjunta_y_union_es_el_universo():
    p50, p0a, p0b, pdesc = _prop("p50"), _prop("p0 otros"), _prop("p0 yo al 0"), _prop("pdesc")
    parts = {p50[0]: [part("50")], p0a[0]: [part("100", actor=OTRO)], p0b[0]: [part("0"), part("100", actor=OTRO)],
             pdesc[0]: []}
    g = vv.agrupar([p50, p0a, p0b, pdesc], parts, YO, HOY)
    a9 = {x["propiedad_id"] for x in g["a9"]}
    mis = {x["propiedad_id"] for x in g["mis_viviendas"]}
    assert a9 == {str(p0a[0]), str(p0b[0])}
    assert mis == {str(p50[0]), str(pdesc[0])}
    assert not (a9 & mis) and (a9 | mis) == {str(p[0]) for p in (p50, p0a, p0b, pdesc)}
    assert all(x["participacion"] == {"estado": c.CONOCIDO, "pct": "0"} for x in g["a9"])


def test_04_desconocida_solo_en_mis_viviendas_marcada_y_nunca_cero():
    p = _prop("sin filas")
    g = vv.agrupar([p], {p[0]: []}, YO, HOY)
    assert g["a9"] == []
    assert g["mis_viviendas"][0]["participacion"] == {"estado": c.DESCONOCIDO, "pct": None}


def test_04_participacion_a_la_fecha_de_la_foto():
    p = _prop("versionada")
    parts = {p[0]: [part("100", hasta=dt.date(2026, 9, 30)), part("0", desde=dt.date(2026, 10, 1))]}
    assert [x["propiedad_id"] for x in vv.agrupar([p], parts, YO, HOY)["a9"]] == [str(p[0])]
    assert vv.agrupar([p], parts, YO, dt.date(2026, 9, 1))["a9"] == []


def test_04_tenencia_adquisicion_nula_no_excluye_futura_o_salida_si():
    nula, futura, salida = _prop("nula"), _prop("futura", adq=dt.date(2026, 12, 1)), _prop("salida", sal=HOY)
    parts = {p[0]: [part("100", actor=OTRO)] for p in (nula, futura, salida)}
    g = vv.agrupar([nula, futura, salida], parts, YO, HOY)
    assert [x["propiedad_id"] for x in g["a9"]] == [str(nula[0])] and g["mis_viviendas"] == []


# ------------------------------------------------------------------ R3 · no_incluidos
def _comp(tipo, estado, motivos, oculto=False):
    return c.Componente(tipo, uuid.uuid4(), "x", "EUR", estado, None, None, list(motivos), {}, oculto)


def test_r3_avisos_generales_sin_datos_y_sin_recuento():
    r = ni.construir([])
    assert [(a["clase"], a["familia"], a["personalizado"]) for a in r] == [
        ("B", "TARJETAS", False), ("C", "FIANZAS", False), ("C", "INVERSIONES", False)]
    assert all(set(a) == {"clase", "familia", "motivo", "personalizado"} for a in r)


def test_r3_tarjeta_existente_solo_aviso_general_sin_recuento():
    r = ni.construir([_comp("CUENTA", c.MAS_ADELANTE, [c.TARJETA_FUERA]), _comp("CUENTA", c.MAS_ADELANTE, [c.TARJETA_FUERA])])
    assert r == ni.generales() and not any("recuento" in a for a in r)


def test_r3_clase_e_sale_de_los_motivos_ya_emitidos_y_se_deduplica():
    r = ni.construir([_comp("PROPIEDAD", c.DESCONOCIDO, [c.SIN_VALORACION]), _comp("PROPIEDAD", c.DESCONOCIDO, [c.SIN_VALORACION]),
                      _comp("FINANCIACION", c.DESCONOCIDO, [c.PARTICIPACION_DESCONOCIDA])])
    e = [a for a in r if a["clase"] == "E"]
    assert e == [{"clase": "E", "familia": "FINANCIACION", "motivo": c.PARTICIPACION_DESCONOCIDA, "personalizado": True},
                 {"clase": "E", "familia": "PROPIEDAD", "motivo": c.SIN_VALORACION, "personalizado": True}]
    assert r[:3] == ni.generales()


def test_r3_nunca_aviso_personalizado_de_fianzas_inversiones_o_tarjetas():
    r = ni.construir([_comp("CUENTA", c.MAS_ADELANTE, [c.TARJETA_FUERA]), _comp("POSICION", c.DESCONOCIDO, [c.APERTURA_DESCONOCIDA])])
    assert not [a for a in r if a["personalizado"] and a["familia"] in ("FIANZAS", "INVERSIONES", "TARJETAS")]


def test_r3_renta_oculta_no_genera_ninguna_entrada_invariancia():
    base = [_comp("PROPIEDAD", c.DESCONOCIDO, [c.SIN_VALORACION])]
    con_oculta = base + [c.no_expuesto("DERECHO_COBRO"), _comp("POSICION", c.NO_APLICA, [c.NO_EXPUESTOS], oculto=True)]
    assert ni.construir(con_oculta) == ni.construir(base)
    assert not [a for a in ni.construir(con_oculta) if a["motivo"] == c.NO_EXPUESTOS]
