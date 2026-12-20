# ============================================================
# GAPTO MOBILE 2027
# Fichero: test_rv3_071_rentas_sint_p5.py
# Ruta: tests/migration/test_rv3_071_rentas_sint_p5.py
# Descripcion: RENTAS_SINT (17aw/17ax; mandato RENTAS_SINT_IMPL). Corpus SINTETICO sin PII, sin base de datos. Integracion en
#              P5-RV3BIS: contrato de alquiler formalizado -> hechos INGRESO sinteticos (12 meses, dia 5, importe inventado en la
#              banda, categoria ALQUILERES, AFECTA_A a la vivienda, sin tesoreria ni tercero, marca RV3BIS_P5.17AW-RENTAS_SINT,
#              etiqueta «Sintético»). Exclusiones (garaje, vivienda fuera de rentabilidad, inicio futuro), habitacion,
#              reparto por participaciones, doble conteo con un ingreso real de ALQUILERES, determinismo, interruptor y
#              validacion fisica con laboratorio RV3_IMPORT (GAPTO_RV3_IMPORT_URL; se omite si falta).
# Version: 0.1.0  -- 1220 RENT [SIN-ID] (CANDIDATO N1; no se integra).
# ============================================================
from __future__ import annotations

import importlib.util
import os
from decimal import Decimal
from pathlib import Path

import pytest

_s61 = importlib.util.spec_from_file_location("t61_071", Path(__file__).resolve().parent / "test_rv3_061_o3_recurrentes_p5.py")
T61 = importlib.util.module_from_spec(_s61)
_s61.loader.exec_module(T61)
P5, T12, T8, F = T61.P5, T61.T12, T61.T8, T61.F
OTRO = "00000000-0000-5000-8000-0000000000aa"  # actor sintetico (solo validacion logica; la fisica usa el propio de la base)
RS = P5.RENTAS_SINT
SHA = "0" * 64
CC = "public.contratos"
DOMINIO_5 = True
DOMINIO_6 = True
TH = P5.TIPOS_HECHO_SEED
URL = os.environ.get("GAPTO_RV3_IMPORT_URL")


@pytest.fixture(autouse=True)
def cfg(monkeypatch):
    for k, v in (("CONFIG_CUENTAS", {("public.cuentas_bancarias", "C1"): ("CORRIENTE", "ACTIVO", True, True, True, "EUR"),
                                     ("public.cuentas_bancarias", "C2"): ("AHORRO", "ACTIVO", True, True, False, "EUR")}),
                 ("CUENTAS_DERIVADAS", {}), ("CONDICIONES_DECIDIDAS", {}), ("PARTICIPACION_FIN_SELF", {}),
                 ("FECHA_INICIO_CONTRATO_VALIDADA", {}), ("PARTICIPANTE_DUPLICADO_CAPTURA", {}),
                 ("SERVICIOS_REPERCUTIDOS", {}), ("CUENTA_AHORRO", ("public.cuentas_bancarias", "C2")),
                 ("ISA_TIPO_HECHO_DECIDIDO", None), ("CATEGORIAS_ACTIVAS", True), ("DOMINIO_5_ACTIVO", True),
                 ("DOMINIO_6_ACTIVO", True), ("RECONSTRUCCION_O3_ACTIVA", True), ("RENTAS_SINTETICAS_ACTIVA", True)):
        monkeypatch.setattr(P5, k, v)
    real = P5.clasificar
    monkeypatch.setattr(P5, "clasificar", lambda ds, co, cl, f: ("NULL", None))
    monkeypatch.setattr(P5, "TIPO_CONTRATO_V3", {**P5.TIPO_CONTRATO_V3, "cuarto": "HABITACION"})
    assert real is not None


def _con_participaciones(monkeypatch, filas):
    """Sustituye las participaciones de la vivienda V1 tras el dominio 4 por las indicadas (actor, %, desde, hasta)."""
    real = P5.dominio_4_propiedades

    def d4(ds, fuente, ctx, modo_lab):
        real(ds, fuente, ctx, modo_lab)
        vid = F.uuid_v3("public.patrimonio", "V1", "entidades", "propiedad")
        for k in [k for k, v in ds.filas["entidad_participaciones"].items() if v["entidad_id"] == vid]:
            del ds.filas["entidad_participaciones"][k]
            for mk in [mk for mk, m in ds.filas["mapeos_importacion"].items()
                       if (m["tabla_destino"], m["registro_destino_id"]) == ("entidad_participaciones", k)]:
                del ds.filas["mapeos_importacion"][mk]
        for n, (actor, pct, desde, hasta) in enumerate(filas):
            ds.filas["entidad_participaciones"][f"p{n}"] = {
                "id": f"p{n}", "entidad_id": vid, "actor_id": ds.self_id if actor == "SELF" else actor,
                "porcentaje": Decimal(pct), "vigente_desde": desde, "vigente_hasta": hasta}
            ds.mapear("public.patrimonio", "V1", "entidad_participaciones", f"p{n}", f"test.{n}")
    monkeypatch.setattr(P5, "dominio_4_propiedades", d4)


def _b0(**kw):
    return T8._b0(T12._filas(extra=(T61.C2,), **kw))


def _t(**kw):
    return P5.transformar(_b0(**kw), SHA, modo_lab=True)


def _sint(ds):
    ids = {m["registro_destino_id"] for m in ds.filas["mapeos_importacion"].values()
           if m["tabla_destino"] == "hechos_financieros" and str(m["transformacion_codigo"]).startswith(RS.CODIGO_TRANSFORMACION)}
    return sorted((ds.filas["hechos_financieros"][i] for i in ids), key=lambda h: h["fecha_hecho"])


def _ledger(ds, regla):
    return [e for e in ds.ledger if e.get("regla") == regla]


def _eid():
    return F.uuid_v3(CC, "K1", "entidades", "contrato")


# ------------------------------------------------------------------ caso base
def test_contrato_formalizado_genera_12_cobros_dia_5_hasta_el_corte():
    ds = _t()
    hs = _sint(ds)
    assert [h["fecha_hecho"] for h in hs] == [f"2026-{m:02d}-05" for m in range(1, 13)]
    r = ds.trazabilidad["rentas_sint"]
    assert (r["contratos"], r["contratos_con_renta"], r["viviendas_con_renta"], r["hechos"]) == (1, 1, 1, 12)
    assert r["por_tipo_contrato"] == {"ALQUILER_VIVIENDA": 12}


def test_cada_hecho_es_un_ingreso_activo_sin_tesoreria_ni_tercero_con_nota_y_etiqueta():
    ds = _t()
    hs = _sint(ds)
    ids = {h["id"] for h in hs}
    assert all(h["tipo_hecho_id"] == TH["INGRESO"] and h["estado"] == "ACTIVO" and h["presupuestable"] is False and
               h["concepto"] == RS.CONCEPTO and "SINTETICA" in h["notas"] for h in hs)
    assert not [x for x in ds.filas["hecho_terceros"].values() if x["hecho_id"] in ids]
    assert not [x for x in ds.filas["hecho_movimientos_tesoreria"].values() if x["hecho_id"] in ids]
    (etq,) = [e for e in ds.filas["etiquetas"].values() if e["nombre"] == "Sintético"]
    assert {x["hecho_id"] for x in ds.filas["hecho_etiquetas"].values() if x["etiqueta_id"] == etq["id"]} == ids


def test_efecto_ingreso_con_categoria_alquileres_y_afecta_a_la_vivienda():
    ds = _t()
    cat = ds.categorias[("ALQUILERES",)]
    viv = F.uuid_v3("public.patrimonio", "V1", "entidades", "propiedad")
    for h in _sint(ds):
        (e,) = [e for e in ds.filas["hecho_efectos"].values() if e["hecho_id"] == h["id"]]
        assert e["tipo_efecto"] == "INGRESO" and e["categoria_id"] == cat and e["importe_delta"] == h["importe_total"]
        (x,) = [x for x in ds.filas["hecho_entidades"].values() if x["hecho_id"] == h["id"]]
        assert (x["entidad_id"], x["tipo_relacion"], x["efecto_id"]) == (viv, "AFECTA_A", None)


def test_importe_inventado_constante_en_la_banda_y_igual_al_del_nucleo():
    ds = _t()
    imps = {h["importe_total"] for h in _sint(ds)}
    assert imps == {RS.importe_sintetico("ALQUILER_VIVIENDA", _eid())}
    (imp,) = imps
    assert 450 <= imp <= 950 and imp % 25 == 0


def test_marca_en_el_100_por_100_de_los_hechos_y_de_sus_hijos():
    ds = _t()
    ids = {h["id"] for h in _sint(ds)}
    efs = {e["id"] for e in ds.filas["hecho_efectos"].values() if e["hecho_id"] in ids}
    hijos = {("hechos_financieros", i) for i in ids} | {("hecho_efectos", i) for i in efs}
    hijos |= {("efecto_atribuciones", a["id"]) for a in ds.filas["efecto_atribuciones"].values() if a["efecto_id"] in efs}
    hijos |= {("hecho_entidades", x["id"]) for x in ds.filas["hecho_entidades"].values() if x["hecho_id"] in ids}
    hijos |= {("hecho_etiquetas", x["id"]) for x in ds.filas["hecho_etiquetas"].values() if x["hecho_id"] in ids}
    marcados = {(m["tabla_destino"], m["registro_destino_id"]) for m in ds.filas["mapeos_importacion"].values()
                if str(m["transformacion_codigo"]).startswith("RV3BIS_P5.17AW-RENTAS_SINT.")}
    assert hijos <= marcados and len(hijos) == 12 * 5
    assert {m["transformacion_version"] for m in ds.filas["mapeos_importacion"].values()
            if str(m["transformacion_codigo"]).startswith("RV3BIS_P5.17AW-RENTAS_SINT.")} == {"17aw-1"}
    assert all(len(m["transformacion_codigo"]) <= 160 for m in ds.filas["mapeos_importacion"].values())


def test_atribucion_100_al_actor_propio_cuando_la_vivienda_es_self_100():
    ds = _t()
    for h in _sint(ds):
        (e,) = [e for e in ds.filas["hecho_efectos"].values() if e["hecho_id"] == h["id"]]
        (a,) = [a for a in ds.filas["efecto_atribuciones"].values() if a["efecto_id"] == e["id"]]
        assert a["actor_id"] == ds.self_id and a["importe_atribuido"] == h["importe_total"]


def test_ledger_y_resumen_con_el_total_sintetico():
    ds = _t()
    (l,) = _ledger(ds, "RENTAS-SINT")
    assert l["generadas"] == 12 and l["sintetico"] is True
    assert Decimal(ds.trazabilidad["rentas_sint"]["importe_sintetico_total"]) == 12 * _sint(ds)[0]["importe_total"]


# ------------------------------------------------------------------ rango y exclusiones
def _con_contrato(**campos):
    """Dataset sin rentas, contrato K1 con los campos dados y la funcion de rentas ejecutada despues (evita las vigencias de
    los participantes del corpus, que dependen de la fecha de inicio)."""
    b0 = _b0()
    P5.RENTAS_SINTETICAS_ACTIVA = False
    try:
        ds = P5.transformar(b0, SHA, modo_lab=True)
    finally:
        P5.RENTAS_SINTETICAS_ACTIVA = True
    ds.filas["contratos"][_eid()].update(campos)
    ds.trazabilidad["rentas_sint"] = P5.reconstruir_rentas_sinteticas(ds, b0)
    return ds


def test_inicio_posterior_y_fin_recortan_los_meses():
    ds = _con_contrato(fecha_inicio="2026-09-20")
    assert [h["fecha_hecho"] for h in _sint(ds)] == ["2026-10-05", "2026-11-05", "2026-12-05"]
    ds = _con_contrato(fecha_fin_prevista="2026-06-30")
    assert [h["fecha_hecho"][5:7] for h in _sint(ds)] == ["01", "02", "03", "04", "05", "06"]
    ds = _con_contrato(fecha_fin_prevista="2027-06-30", fecha_fin_real="2026-02-10")  # la fecha real manda
    assert [h["fecha_hecho"][5:7] for h in _sint(ds)] == ["01", "02"]


def test_inicio_futuro_no_genera_y_lo_dice_el_ledger():
    ds = _con_contrato(fecha_inicio="2027-02-01")
    assert _sint(ds) == []
    (l,) = _ledger(ds, "RENTAS-SINT-NO")
    assert l["motivo"] == "SIN_MESES_EN_EL_RANGO" and ds.trazabilidad["rentas_sint"]["hechos"] == 0


def test_contrato_no_formalizado_o_sin_inicio_no_genera():
    ds = _con_contrato(estado_documental="BORRADOR")
    assert _sint(ds) == [] and _ledger(ds, "RENTAS-SINT-NO")[0]["motivo"] == "NO_FORMALIZADO"
    ds = _con_contrato(fecha_inicio=None)
    assert _sint(ds) == [] and _ledger(ds, "RENTAS-SINT-NO")[0]["motivo"] == "SIN_FECHA_INICIO"


def test_el_garaje_no_genera_renta():
    ds = _t(con={"objeto_alquiler": "garaje"})
    assert _sint(ds) == [] and _ledger(ds, "RENTAS-SINT-NO")[0]["motivo"] == "TIPO_SIN_RENTA"


def test_vivienda_fuera_de_rentabilidad_no_genera_renta(monkeypatch):
    real = P5.dominio_4_propiedades

    def d4(ds, fuente, ctx, modo_lab):
        real(ds, fuente, ctx, modo_lab)
        for p in ds.filas["propiedades"].values():
            p["incluir_en_rentabilidad"] = False
    monkeypatch.setattr(P5, "dominio_4_propiedades", d4)
    ds = _t()
    assert _sint(ds) == [] and _ledger(ds, "RENTAS-SINT-NO")[0]["motivo"] == "PROPIEDAD_FUERA_DE_RENTABILIDAD"


def test_habitacion_usa_la_banda_de_250_a_450():
    ds = _t(con={"objeto_alquiler": "cuarto"})
    assert ds.filas["contratos"][_eid()]["tipo_contrato"] == "HABITACION"
    imps = {h["importe_total"] for h in _sint(ds)}
    assert len(imps) == 1 and 250 <= next(iter(imps)) <= 450 and next(iter(imps)) % 25 == 0
    assert ds.trazabilidad["rentas_sint"]["por_tipo_contrato"] == {"HABITACION": 12}


# ------------------------------------------------------------------ participaciones
def test_vivienda_compartida_reparte_por_las_participaciones_vigentes(monkeypatch):
    _con_participaciones(monkeypatch, [("SELF", 50, "2020-01-01", None), (OTRO, 50, "2020-01-01", None)])
    ds = _t()
    hs = _sint(ds)
    assert len(hs) == 12
    for h in hs:
        (e,) = [e for e in ds.filas["hecho_efectos"].values() if e["hecho_id"] == h["id"]]
        atr = [a for a in ds.filas["efecto_atribuciones"].values() if a["efecto_id"] == e["id"]]
        assert len(atr) == 2 and {a["criterio_atribucion"] for a in atr} == {"PARTICIPACION_ENTIDAD"}
        assert sum(a["importe_atribuido"] for a in atr) == h["importe_total"]


def test_participacion_que_empieza_a_mitad_de_ventana_omite_los_meses_que_no_cuadran(monkeypatch):
    _con_participaciones(monkeypatch, [("SELF", 50, "2026-07-01", None), (OTRO, 50, "2026-07-01", None)])
    ds = _t()
    assert [h["fecha_hecho"][5:7] for h in _sint(ds)] == ["07", "08", "09", "10", "11", "12"]
    assert ds.trazabilidad["rentas_sint"]["meses_sin_participaciones"] == 6


# ------------------------------------------------------------------ doble conteo, determinismo, interruptor
def _inyectar_ingreso_real_alquileres(ds, fecha):
    """Anade un ingreso real de ALQUILERES sobre V1 (hecho + efecto + AFECTA_A de hecho), ya con su mapeo."""
    viv = F.uuid_v3("public.patrimonio", "V1", "entidades", "propiedad")
    hid, eid, xid = "h-real", "e-real", "x-real"
    ds.filas["hechos_financieros"][hid] = {
        "id": hid, "owner_user_id": ds.owner, "tipo_hecho_id": TH["INGRESO"], "fecha_hecho": fecha, "concepto": "Real",
        "importe_total": Decimal("100"), "numero_participantes_total": None, "moneda": "EUR", "localidad_id": None,
        "estado_localizacion": "DESCONOCIDA", "estado": "ACTIVO", "anulado_at": None, "motivo_anulacion": None,
        "presupuestable": False, "notas": None}
    ds.filas["hecho_efectos"][eid] = {"id": eid, "hecho_id": hid, "tipo_efecto": "INGRESO", "importe_delta": Decimal("100"),
                                      "categoria_id": ds.categorias[("ALQUILERES",)], "estado_atribucion": "COMPLETA",
                                      "descripcion": None}
    ds.filas["hecho_entidades"][xid] = {"id": xid, "hecho_id": hid, "efecto_id": None, "entidad_id": viv,
                                        "tipo_relacion": "AFECTA_A", "principal": True, "owner_user_id": ds.owner}


def test_un_ingreso_real_de_alquileres_el_mismo_mes_omite_ese_mes():
    b0 = _b0()
    P5.RENTAS_SINTETICAS_ACTIVA = False
    try:
        ds = P5.transformar(b0, SHA, modo_lab=True)
    finally:
        P5.RENTAS_SINTETICAS_ACTIVA = True
    _inyectar_ingreso_real_alquileres(ds, "2026-03-20")
    res = P5.reconstruir_rentas_sinteticas(ds, b0)
    assert res["hechos"] == 11 and res["doble_conteo_omitido"] == 1
    assert "2026-03-05" not in {h["fecha_hecho"] for h in _sint(ds)}
    assert _ledger(ds, "RENTAS-SINT-DOBLE-CONTEO")[0]["fecha"] == "2026-03-05"


def test_determinismo_ids_y_hash():
    a, b = _t(), _t()
    assert a.hash() == b.hash()
    assert sorted(h["id"] for h in _sint(a)) == sorted(h["id"] for h in _sint(b))


def test_el_interruptor_apagado_reproduce_el_dataset_anterior(monkeypatch):
    con = _t()
    monkeypatch.setattr(P5, "RENTAS_SINTETICAS_ACTIVA", False)
    sin = _t()
    assert _sint(sin) == [] and "rentas_sint" not in sin.trazabilidad and con.hash() != sin.hash()
    assert not [e for e in sin.filas["etiquetas"].values() if e["nombre"] == "Sintético"]
    assert len(con.filas["hechos_financieros"]) - len(sin.filas["hechos_financieros"]) == 12


def test_sin_dominios_5_y_6_no_se_ejecuta(monkeypatch):
    monkeypatch.setattr(P5, "DOMINIO_6_ACTIVO", False)
    assert "rentas_sint" not in _t().trazabilidad


def test_coexiste_con_o3_sin_colisiones():
    ds = _t(extra=None) if False else P5.transformar(_b0(), SHA, modo_lab=True)
    assert len(ds.filas["hechos_financieros"]) == len({h["id"] for h in ds.filas["hechos_financieros"].values()})


# ------------------------------------------------------------------ validacion fisica
@pytest.mark.skipif(not URL, reason="sin laboratorio RV3_IMPORT")
def test_la_base_acepta_las_rentas_sinteticas_y_revierte():
    ds = _t()
    res = P5.validar_fisico(ds, URL)
    assert res["hechos_financieros"] == len(ds.filas["hechos_financieros"]) and res["_rol"] == ("gapto_owner", "postgres")
    assert res["movimientos_tesoreria"] == 0 and res["hecho_movimientos_tesoreria"] == 0
    assert res["mapeos_importacion"] == len(ds.filas["mapeos_importacion"])
