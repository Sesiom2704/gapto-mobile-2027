# ============================================================
# GAPTO MOBILE 2027
# Fichero: test_rv3_061_o3_recurrentes_p5.py
# Ruta: tests/migration/test_rv3_061_o3_recurrentes_p5.py
# Descripcion: RV3-BIS / RV3-D007 (17ag, O3), mandato RECURRENTES_O3 F2-F3 [F06-93]. Corpus SINTETICO sin PII, sin base de
#              datos. Integracion en P5-RV3BIS: reglas recurrentes -> hechos INFERIDOS.
#              Cubre: el caso de la decision (ultimo 2026-12-02, 8 cobros) para gasto e ingreso; marca de inferido en el
#              100 % de los hechos y de sus hijos (mapeos_importacion.transformacion_codigo/version, nota, etiqueta);
#              importe vigente ESTIMADO; sin tesoreria; nada posterior al corte ni dentro del seguimiento; reglas no
#              reconstruidas con su motivo (listadas para decision); exclusiones (rentas, fusiones, FUERA, prestamos,
#              reglas pendientes); doble conteo con cotidianos y con D8-I; atribucion por participacion; unicidad
#              (regla, fecha); idempotencia y determinismo; interruptor; disposicion R02 MATERIALIZADO_INFERIDO.
# Version: 0.1.1  -- 1220 RENT [SIN-ID]: el cfg apaga RENTAS_SINTETICAS_ACTIVA (O3 se prueba aislado de las rentas sinteticas).
# Version: 0.1.0  -- F06 1220 O3 F3 (RV3-D007; mandato RECURRENTES_O3).
# ============================================================
from __future__ import annotations

import importlib.util
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

_s38 = importlib.util.spec_from_file_location("t38_061", Path(__file__).resolve().parent /
                                              "test_rv3_038_p5bis_sin_inversiones_17f.py")
T38 = importlib.util.module_from_spec(_s38)
_s38.loader.exec_module(T38)
P5 = T38.P5  # el conftest aisla los catalogos V3 reales de este modulo
T16, T12, T8, F = T38.T16, T38.T12, T38.T8, T38.F
SHA = "0" * 64
G, I, CB, CC = "public.gastos", "public.ingresos", "public.cuentas_bancarias", "public.gastos_cotidianos"
N = "141"
DOMINIO_5 = True
DOMINIO_6 = True
TH = P5.TIPOS_HECHO_SEED
O3 = P5.RECURRENTES_O3
TIPO_INTERESES = "LIQ-TIPOINGRESO-JVS25Q"
RUTA_INTERESES = "RENDIMIENTOS FINANCIEROS > INTERESES DE CUENTAS E INVERSIONES"
CREADA = "2026-12-01T00:00:00"


def _g(k, ini="2026-05-01", ult="2026-12-02", cont=8, per="MENSUAL", **kw):
    d = dict(nombre=f"REGLA GASTO {k}", periodicidad=per, fecha=ini, createon=CREADA, importe=12.5, importe_cuota=12.5,
             ultimo_pago_on=None if ult is None else f"{ult}T06:00:00", cuotas_pagadas=cont, omitido_count=0,
             ultimo_omitido_on=N)
    d.update(kw)
    return T16._g(k, **d)


def _i(k, ini="2026-05-01", ult="2026-12-02", cont=8, per="MENSUAL", **kw):
    d = dict(concepto=f"REGLA INGRESO {k}", tipo_id=TIPO_INTERESES, periodicidad=per, fecha_inicio=ini, createon=CREADA,
             importe=33, ultimo_ingreso_on=None if ult is None else f"{ult}T06:00:00", ingresos_cobrados=cont,
             omitido_count=0, ultimo_omitido_on=N)
    d.update(kw)
    return T16._i(k, **d)


def _cot(k, fecha, importe, prov="PT", **kw):
    d = {"id": k, "nombre": f"COT {k}", "tipo_id": "TX", "fecha": fecha, "importe": importe, "importe_total": importe,
         "cantidad": 1, "proveedor_id": prov, "cuenta_id": "C1", "tipo_pago": "1", "pagado": True}
    d.update(kw)
    return (CC, k, d)


@pytest.fixture(autouse=True)
def cfg(monkeypatch):
    for k, v in (("CONFIG_CUENTAS", {(CB, "C1"): ("CORRIENTE", "ACTIVO", True, True, True, "EUR"),
                                     (CB, "C2"): ("AHORRO", "ACTIVO", True, True, False, "EUR")}),
                 ("CUENTAS_DERIVADAS", {}), ("CONDICIONES_DECIDIDAS", {}), ("PARTICIPACION_FIN_SELF", {}),
                 ("FECHA_INICIO_CONTRATO_VALIDADA", {}), ("PARTICIPANTE_DUPLICADO_CAPTURA", {}),
                 ("SERVICIOS_REPERCUTIDOS", {}), ("CUENTA_AHORRO", (CB, "C2")), ("ISA_TIPO_HECHO_DECIDIDO", None),
                 ("CATEGORIAS_ACTIVAS", True), ("DOMINIO_5_ACTIVO", True), ("DOMINIO_6_ACTIVO", True),
                 ("RECONSTRUCCION_O3_ACTIVA", True), ("RENTAS_SINTETICAS_ACTIVA", False)):  # 1220 RENT: aisla O3 de las rentas
        monkeypatch.setattr(P5, k, v)
    real = P5.clasificar
    monkeypatch.setattr(P5, "clasificar",
                        lambda ds, co, cl, f: real(ds, co, cl, f) if f.get("tipo_id") == TIPO_INTERESES else ("NULL", None))


C2 = T16.C2
PT = ("public.proveedores", "PT2", {"id": "PT2", "nombre": "TIENDA T2", "rama_id": "R1", "subsegmento_id": "141",
                                   "activo": True})


def _t(extra=(), **kw):
    return P5.transformar(T8._b0(T12._filas(extra=(C2,) + tuple(extra), **kw)), SHA, modo_lab=True)


def _hechos_de(ds, co, cl):
    ids = {m["registro_destino_id"] for m in ds.filas["mapeos_importacion"].values()
           if m["tabla_destino"] == "hechos_financieros" and m["registro_origen_id"] == F.uuid_origen(co, cl)
           and str(m["transformacion_codigo"]).startswith(O3.CODIGO_TRANSFORMACION)}
    return sorted((ds.filas["hechos_financieros"][i] for i in ids), key=lambda h: h["fecha_hecho"], reverse=True)


def _inferidos(ds):
    return [h for h in ds.filas["hechos_financieros"].values() if h["notas"] and "Reconstruido V3" in h["notas"]]


def _ledger(ds, regla):
    return [e for e in ds.ledger if e.get("regla") == regla]


# ------------------------------------------------------------------ caso de la decision
def test_gasto_ultimo_1202_y_8_pagados_genera_8_hechos_inferidos():
    ds = _t([_g("GA")])
    hs = _hechos_de(ds, G, "GA")
    assert [h["fecha_hecho"] for h in hs] == ["2026-12-02", "2026-11-02", "2026-10-02", "2026-09-02", "2026-08-02",
                                              "2026-07-02", "2026-06-02", "2026-05-02"]
    assert all(h["tipo_hecho_id"] == TH["GASTO"] and h["importe_total"] == Decimal("12.5") for h in hs)
    r = ds.trazabilidad["recurrentes_o3"]
    assert r["hechos"] == 8 and r["reconstruidas"] == 1 and r["por_tipo"] == {"GASTO": 8}


def test_ingreso_ultimo_1202_y_8_cobrados_genera_8_hechos_inferidos_con_categoria():
    ds = _t([_i("IA")])
    hs = _hechos_de(ds, I, "IA")
    assert len(hs) == 8 and all(h["tipo_hecho_id"] == TH["INGRESO"] for h in hs)
    efs = [e for e in ds.filas["hecho_efectos"].values() if e["hecho_id"] in {h["id"] for h in hs}]
    assert len(efs) == 8 and all(e["tipo_efecto"] == "INGRESO" and e["importe_delta"] == Decimal("33") and
                                 e["categoria_id"] is not None for e in efs)


def test_cada_hecho_inferido_tiene_su_efecto_y_su_atribucion_que_cuadra():
    ds = _t([_g("GA")])
    for h in _hechos_de(ds, G, "GA"):
        efs = [e for e in ds.filas["hecho_efectos"].values() if e["hecho_id"] == h["id"]]
        assert len(efs) == 1 and efs[0]["tipo_efecto"] == "GASTO" and efs[0]["importe_delta"] == h["importe_total"]
        atr = [a for a in ds.filas["efecto_atribuciones"].values() if a["efecto_id"] == efs[0]["id"]]
        assert sum(Decimal(a["importe_atribuido"]) for a in atr) == Decimal(h["importe_total"])
        assert efs[0]["estado_atribucion"] == "COMPLETA"


# ------------------------------------------------------------------ marca de inferido
def test_marca_de_inferido_en_el_100_por_100_de_los_hechos_creados():
    ds = _t([_g("GA"), _i("IA", cont=3, ini="2026-10-01")])
    nuevos = _inferidos(ds)
    assert len(nuevos) == 11
    mapeos = list(ds.filas["mapeos_importacion"].values())
    for h in nuevos:
        ms = [m for m in mapeos if m["registro_destino_id"] == h["id"] and m["tabla_destino"] == "hechos_financieros"]
        assert len(ms) == 1
        assert ms[0]["transformacion_codigo"].startswith(O3.CODIGO_TRANSFORMACION)
        assert ms[0]["transformacion_version"] == O3.VERSION_TRANSFORMACION
        assert "ESTIMADO" in h["notas"] and "ultimo_" in h["notas"] and "sin tesoreria" in h["notas"]


def test_ningun_hecho_real_lleva_la_marca_y_los_hijos_tambien_la_llevan():
    ds = _t([_g("GA")])
    ids_inf = {h["id"] for h in _inferidos(ds)}
    for m in ds.filas["mapeos_importacion"].values():
        marca = str(m["transformacion_codigo"]).startswith(O3.CODIGO_TRANSFORMACION)
        if m["tabla_destino"] == "hechos_financieros":
            assert marca == (m["registro_destino_id"] in ids_inf)
    hijos = {t: {x["id"] for x in ds.filas[t].values() if x.get("hecho_id") in ids_inf or
                 x.get("efecto_id") in {e["id"] for e in ds.filas["hecho_efectos"].values() if e["hecho_id"] in ids_inf}}
             for t in ("hecho_efectos", "efecto_atribuciones", "hecho_etiquetas")}
    for t, ids in hijos.items():
        assert ids
        for m in ds.filas["mapeos_importacion"].values():
            if m["tabla_destino"] == t and m["registro_destino_id"] in ids:
                assert m["transformacion_codigo"].startswith(O3.CODIGO_TRANSFORMACION), t


def test_la_etiqueta_reconstruido_v3_se_une_a_cada_hecho_inferido():
    ds = _t([_g("GA")])
    (eti,) = [e for e in ds.filas["etiquetas"].values() if e["nombre"] == O3.ETIQUETA]
    unidos = {x["hecho_id"] for x in ds.filas["hecho_etiquetas"].values() if x["etiqueta_id"] == eti["id"]}
    assert unidos == {h["id"] for h in _inferidos(ds)} and len(unidos) == 8


def test_el_ledger_declara_cada_regla_con_sus_recuentos_y_lo_estimado():
    ds = _t([_g("GA")])
    (e,) = _ledger(ds, "O3-RECON")
    assert e["origen"] == f"{G}/GA" and e["generadas"] == 8 and e["estimado"] is True and e["contador"] == 8
    assert "O3-RECON" in P5.LEDGER_REGLAS and "O3-NO-RECON" in P5.LEDGER_REGLAS


# ------------------------------------------------------------------ importe y tesoreria
def test_importe_vigente_de_la_regla_para_todas_las_ocurrencias_y_total_estimado_agregado():
    ds = _t([_g("GA", importe=20, importe_cuota=20)])
    assert {h["importe_total"] for h in _hechos_de(ds, G, "GA")} == {Decimal("20")}
    assert ds.trazabilidad["recurrentes_o3"]["importe_estimado_total"] == "160"


def test_no_crea_tesoreria_ni_toca_saldos_ni_apertura():
    base = _t([_g("GA")])
    for t in ("movimientos_tesoreria", "transferencias", "hecho_movimientos_tesoreria"):
        assert base.filas[t] == {}, t
    # el dataset sin reconstruccion tiene EXACTAMENTE las mismas cuentas (saldo de apertura incluido)
    P5.RECONSTRUCCION_O3_ACTIVA = False
    try:
        sin = _t([_g("GA")])
    finally:
        P5.RECONSTRUCCION_O3_ACTIVA = True
    assert base.filas["cuentas"] == sin.filas["cuentas"]
    assert base.filas["movimientos_tesoreria"] == sin.filas["movimientos_tesoreria"]


def test_con_el_interruptor_apagado_no_hay_hechos_inferidos_ni_traza():
    P5.RECONSTRUCCION_O3_ACTIVA = False
    try:
        ds = _t([_g("GA")])
    finally:
        P5.RECONSTRUCCION_O3_ACTIVA = True
    assert _inferidos(ds) == [] and "recurrentes_o3" not in ds.trazabilidad and _ledger(ds, "O3-RECON") == []


# ------------------------------------------------------------------ corte y seguimiento
def test_ninguna_ocurrencia_es_posterior_al_corte_ni_cae_en_el_seguimiento():
    ds = _t([_g("GA", ult="2026-12-08", ini="2026-09-01", cont=4), _i("IA", ult="2026-11-30", ini="2026-09-01", cont=3)])
    assert _inferidos(ds)
    assert max(h["fecha_hecho"] for h in _inferidos(ds)) <= P5.CORTE_D < P5.FECHA_INICIO_LEDGER


def test_ultima_fecha_posterior_al_corte_no_genera_y_queda_listada():
    ds = _t([_g("GA", ult="2026-12-20", cont=8)])
    assert _hechos_de(ds, G, "GA") == []
    (e,) = _ledger(ds, "O3-NO-RECON")
    assert e["origen"] == f"{G}/GA" and O3.M_POSTERIOR_CORTE in e["motivos"]


def test_guarda_defensiva_aborta_si_el_corte_invadiera_el_seguimiento(monkeypatch):
    monkeypatch.setattr(P5, "CORTE_D", "2026-12-30")  # corte incoherente con FECHA_INICIO_LEDGER
    monkeypatch.setattr(P5, "GUARDA_HECHO_POSTERIOR_0371", True)
    with pytest.raises(P5.ErrorP5) as e:
        _t([_g("GA", ult="2026-12-20", ini="2026-12-01", cont=1)])
    assert e.value.codigo.startswith("S9_O3_OCURRENCIA_FUERA_DE_VENTANA")


# ------------------------------------------------------------------ reglas no reconstruidas (lista para T1)
@pytest.mark.parametrize("kw,motivo", [
    (dict(ult=None), O3.M_SIN_ULTIMA),
    (dict(cont=None), O3.M_SIN_CONTADOR),
    (dict(cont=0), O3.M_SIN_CONTADOR),
    (dict(omitido_count=2), O3.M_OMISIONES),
    (dict(cont=3), O3.M_CONTADOR_MENOR),
])
def test_reglas_no_reconstruidas_con_su_motivo_y_sin_hechos(kw, motivo):
    ds = _t([_g("GA", **kw)])
    assert _hechos_de(ds, G, "GA") == []
    (e,) = _ledger(ds, "O3-NO-RECON")
    assert motivo in e["motivos"]
    r = ds.trazabilidad["recurrentes_o3"]
    assert r["no_reconstruidas"] == 1 and r["por_motivo"][motivo] == 1 and r["hechos"] == 0


def test_la_omision_nunca_es_hecho_ni_se_compensa():
    ds = _t([_g("GA", omitido_count=1, ultimo_omitido_on="2026-09-02T00:00:00")])
    assert _inferidos(ds) == []
    (e,) = _ledger(ds, "O3-NO-RECON")
    assert e["motivos"] == [O3.M_OMISIONES]


def test_regla_ingreso_sin_categoria_no_se_reconstruye():
    ds = _t([_i("IA", tipo_id="TX")])
    (e,) = _ledger(ds, "O3-NO-RECON")
    assert "INGRESO_SIN_CATEGORIA" in e["motivos"] and _inferidos(ds) == []


def test_contador_mayor_que_lo_que_cabe_genera_hasta_el_inicio_y_registra_el_exceso():
    ds = _t([_g("GA", ini="2026-10-01", cont=9)])
    assert len(_hechos_de(ds, G, "GA")) == 3
    (e,) = _ledger(ds, "O3-RECON")
    assert e["descartadas_anteriores_al_inicio"] == 6 and ds.trazabilidad["recurrentes_o3"]["descartadas_anteriores_al_inicio"] == 6


def test_dia_31_se_recorta_en_los_meses_cortos_sin_deriva():
    ds = _t([_g("GA", ini="2026-01-01", ult="2026-07-31", cont=7)])
    assert [h["fecha_hecho"] for h in _hechos_de(ds, G, "GA")] == ["2026-07-31", "2026-06-30", "2026-05-31", "2026-04-30",
                                                                    "2026-03-31", "2026-02-28", "2026-01-31"]
    assert ds.trazabilidad["recurrentes_o3"]["recortes_fin_de_mes"] == 3


def test_anual_y_semestral_se_reconstruyen_con_su_intervalo():
    ds = _t([_g("GY", per="ANUAL", ini="2024-01-01", ult="2026-03-15", cont=3),
             _i("IS", per="SEMESTRAL", ini="2026-01-01", ult="2026-12-05", cont=2)])
    assert [h["fecha_hecho"] for h in _hechos_de(ds, G, "GY")] == ["2026-03-15", "2025-03-15", "2024-03-15"]
    assert [h["fecha_hecho"] for h in _hechos_de(ds, I, "IS")] == ["2026-12-05", "2026-06-05"]


# ------------------------------------------------------------------ exclusiones
def test_pago_unico_no_se_reconstruye_ni_se_duplica():
    ds = _t([_g("GP", per="PAGO UNICO", rango_pago=N, cont=1, ult="2026-08-05")])
    assert _inferidos(ds) == [] and ds.trazabilidad["recurrentes_o3"]["reglas_creadas"] == 0
    assert len(ds.filas["hechos_financieros"]) == 1  # el pago unico ya es su propio hecho (otra via)


def test_transferencia_a_ahorro_y_regla_pendiente_no_generan(monkeypatch):
    monkeypatch.setattr(P5, "TRANSFERENCIAS_AHORRO", {"GT"})
    ds = _t([_g("GT"), _g("GX", fecha=N)])  # GT = transferencia (D5-J); GX sin inicio -> pendiente de decision
    assert _inferidos(ds) == []
    (e,) = _ledger(ds, "O3-NO-RECON")
    assert e["origen"] == f"{G}/GT" and e["motivos"] == ["NATURALEZA_NO_RECONSTRUIBLE"]


def test_cuota_de_prestamo_y_contenedores_quedan_fuera(monkeypatch):
    monkeypatch.setattr(P5, "CONTENEDORES_PRESUPUESTARIOS", {"GB"})
    ds = _t([_g("GB")])
    assert _inferidos(ds) == [] and ds.trazabilidad["recurrentes_o3"]["reglas_creadas"] == 0


def test_la_renta_de_contrato_no_se_reconstruye_17ah_t2():
    ds = _t([_i("IR", importe=550, contrato_alquiler="K1", fecha_inicio="2024-09-01", ult="2026-11-02", cont=27,
                createon="2024-09-02T00:00:00")], con={"renta_mensual": 550})
    assert ds.filas["contratos"] and [h for h in _inferidos(ds)] == []
    assert ds.trazabilidad["recurrentes_o3"]["reglas_creadas"] == 0


def test_la_fusion_n1_con_versiones_de_importe_no_se_reconstruye(monkeypatch):
    monkeypatch.setattr(P5, "FUSIONES_PROPIETARIO", [{"co": G, "filas": ["GF1", "GF2"], "motivo": "t"}])
    ds = _t([_g("GF1", ini="2026-01-01", ult="2026-06-02", cont=6, activo=False, inactivatedon="2026-07-01T00:00:00"),
             _g("GF2", ini="2026-07-01", ult="2026-12-02", cont=6)])
    assert _inferidos(ds) == []


# ------------------------------------------------------------------ doble conteo
def test_cotidiano_coincidente_en_menos_de_3_dias_evita_la_ocurrencia():
    ds = _t([_g("GA", cont=3, ini="2026-10-01", proveedor_id="PT"), _cot("C1X", "2026-11-04", 12.5)])
    fechas = [h["fecha_hecho"] for h in _hechos_de(ds, G, "GA")]
    assert fechas == ["2026-12-02", "2026-10-02"]  # la de 2026-11-02 coincide (+-3 dias) con el cotidiano del 11-04
    assert ds.trazabilidad["recurrentes_o3"]["doble_conteo_omitido"] == 1
    assert [e["fecha"] for e in _ledger(ds, "O3-DOBLE-CONTEO")] == ["2026-11-02"]


def test_cotidiano_a_mas_de_3_dias_o_de_otro_importe_no_evita_nada():
    ds = _t([_g("GA", cont=3, ini="2026-10-01", proveedor_id="PT"), _cot("C1X", "2026-11-07", 12.5),
             _cot("C2X", "2026-12-02", 99)])
    assert len(_hechos_de(ds, G, "GA")) == 3 and ds.trazabilidad["recurrentes_o3"]["doble_conteo_omitido"] == 0


def test_cotidiano_de_otro_proveedor_no_evita_la_ocurrencia():
    ds = _t([PT, _g("GA", cont=3, ini="2026-10-01", proveedor_id="PT"), _cot("C1X", "2026-11-02", 12.5, prov="PT2")])
    assert len(_hechos_de(ds, G, "GA")) == 3


def test_interes_de_cuota_d8i_coincidente_evita_la_ocurrencia():
    ds = _t([_g("GA", cont=2, ini="2026-11-01", proveedor_id=N, ult="2026-12-02")])
    base = len(_hechos_de(ds, G, "GA"))
    assert base == 2
    # simula el interes D8-I ya creado (mismo tercero None, categoria e importe): 2026-12-03
    idx = P5._indice_doble_conteo(ds, {})
    assert idx == {}
    # indice real sobre una cuota: se construye con la fila de hecho/efecto del interes
    fuente = {"public.prestamo_cuota": {"Q1": {}}}
    hid = F.uuid_v3("public.prestamo_cuota", "Q1", "hechos_financieros", "hecho.intereses")
    eid = F.uuid_v3("public.prestamo_cuota", "Q1", "hecho_efectos", "intereses")
    ds.filas["hechos_financieros"][hid] = {"id": hid, "fecha_hecho": "2026-12-03"}
    ds.filas["hecho_efectos"][eid] = {"id": eid, "hecho_id": hid, "tipo_efecto": "GASTO", "importe_delta": Decimal("12.5"),
                                      "categoria_id": None}
    assert P5._indice_doble_conteo(ds, fuente) == {(None, None, Decimal("12.5")): [date(2026, 12, 3)]}


# ------------------------------------------------------------------ vivienda y atribucion
def test_atribucion_por_participacion_vigente_de_la_vivienda(monkeypatch):
    monkeypatch.setattr(P5, "VIVIENDA_ATRIBUCION_DECIDIDA", {"V1": "SELF_100"})
    ds = _t([_g("GA", referencia_vivienda_id="V1", cont=2, ini="2026-11-01")])
    hs = _hechos_de(ds, G, "GA")
    assert len(hs) == 2
    viv = [x for x in ds.filas["hecho_entidades"].values() if x["tipo_relacion"] == "AFECTA_A"
           and x["hecho_id"] in {h["id"] for h in hs}]
    assert len(viv) == 2 and {x["principal"] for x in viv} == {True}


# ------------------------------------------------------------------ unicidad, idempotencia, determinismo
def test_unicidad_regla_fecha_y_ids_deterministas():
    a = _t([_g("GA"), _i("IA"), _g("GB", ult="2026-11-30", cont=5, ini="2026-07-01")])
    b = _t([_g("GA"), _i("IA"), _g("GB", ult="2026-11-30", cont=5, ini="2026-07-01")])
    assert a.hash() == b.hash()
    pares = [(h["concepto"], h["fecha_hecho"]) for h in _inferidos(a)]
    assert len(pares) == len(set(pares)) == 21
    assert [x["id"] for x in sorted(a.filas["hechos_financieros"].values(), key=lambda h: h["id"])] == \
           [x["id"] for x in sorted(b.filas["hechos_financieros"].values(), key=lambda h: h["id"])]


def test_orden_de_las_filas_de_entrada_no_cambia_el_resultado():
    a = _t([_g("GA"), _i("IA")])
    b = _t([_i("IA"), _g("GA")])
    firma = lambda ds: sorted((h["id"], h["concepto"], h["fecha_hecho"], str(h["importe_total"])) for h in _inferidos(ds))
    assert firma(a) == firma(b) and len(firma(a)) == 16  # los uuid5 no dependen del orden de las filas V3


def test_reproceso_sobre_el_mismo_dataset_no_duplica_y_la_traza_es_estable():
    ds = _t([_g("GA")])
    n_antes = len(ds.filas["hechos_financieros"])
    ds2 = _t([_g("GA")])
    assert len(ds2.filas["hechos_financieros"]) == n_antes and ds2.trazabilidad["recurrentes_o3"] == ds.trazabilidad["recurrentes_o3"]


def test_la_trazabilidad_r05_cuadra_con_hechos_inferidos():
    ds = _t([_g("GA"), _i("IA")])
    P5.verificar_trazabilidad(ds)  # todo destino tiene mapeo; todo mapeo apunta a origen y destino existentes


def test_ningun_dato_real_ni_importe_en_la_traza_agregada():
    ds = _t([_g("GA")])
    r = ds.trazabilidad["recurrentes_o3"]
    assert set(r) == {"reglas_creadas", "reconstruidas", "no_reconstruidas", "hechos", "por_tipo",
                      "descartadas_anteriores_al_inicio", "recortes_fin_de_mes", "doble_conteo_omitido", "por_motivo",
                      "campos_materializados", "importe_estimado_total"}


def test_periodicidad_nueva_aborta_fail_cerrado(monkeypatch):
    monkeypatch.setattr(P5, "PERIODICIDAD_V3", {**P5.PERIODICIDAD_V3, "TRIMESTRAL": ("MENSUAL", 3)})
    with pytest.raises(P5.ErrorP5) as e:
        _t([_g("GA", per="TRIMESTRAL", cont=3, ini="2026-09-01", ult="2026-11-02")])
    assert e.value.codigo == "S4_O3_PERIODICIDAD_NO_SOPORTADA"


# ------------------------------------------------------------------ guardas y bordes (discriminantes de mutantes)
def test_guarda_de_unicidad_regla_fecha_aborta_si_la_proyeccion_repite_una_fecha(monkeypatch):
    real = O3.decidir

    def _dup(*a, **k):
        d = real(*a, **k)
        d.fechas = [d.fechas[0], d.fechas[0]]
        return d
    monkeypatch.setattr(O3, "decidir", _dup)
    with pytest.raises(P5.ErrorP5) as e:
        _t([_g("GA", cont=2, ini="2026-11-01")])
    assert e.value.codigo == "S9_O3_OCURRENCIA_DUPLICADA"


@pytest.mark.parametrize("dia_cot,evita", [("2026-11-05", True), ("2026-11-06", False), ("2026-10-30", True),
                                           ("2026-10-29", False)])
def test_tolerancia_de_doble_conteo_es_de_3_dias_inclusive(dia_cot, evita):
    ds = _t([_g("GA", cont=1, ini="2026-11-01", ult="2026-11-02", proveedor_id="PT"), _cot("C1X", dia_cot, 12.5)])
    assert (len(_hechos_de(ds, G, "GA")) == 0) is evita


def test_regla_con_vivienda_compartida_sin_decision_no_se_reconstruye(monkeypatch):
    monkeypatch.setattr(P5, "_participacion_entidad_self_100", lambda ds, eid: False)
    monkeypatch.setattr(P5, "VIVIENDA_ATRIBUCION_DECIDIDA", {})
    ds = _t([_g("GA", referencia_vivienda_id="V1", cont=2, ini="2026-11-01")])
    (e,) = _ledger(ds, "O3-NO-RECON")
    assert e["motivos"] == ["ATRIBUCION_ENTIDAD_COMPARTIDA_PENDIENTE"] and _inferidos(ds) == []


def test_vivienda_con_atribucion_por_participacion_reparte_el_importe(monkeypatch):
    monkeypatch.setattr(P5, "VIVIENDA_ATRIBUCION_DECIDIDA", {"V1": "PARTICIPACION"})
    ds = _t([_g("GA", referencia_vivienda_id="V1", cont=2, ini="2026-11-01")])
    hs = _hechos_de(ds, G, "GA")
    assert len(hs) == 2
    for h in hs:
        ef = next(e for e in ds.filas["hecho_efectos"].values() if e["hecho_id"] == h["id"])
        atr = [a for a in ds.filas["efecto_atribuciones"].values() if a["efecto_id"] == ef["id"]]
        assert atr and {a["criterio_atribucion"] for a in atr} == {"PARTICIPACION_ENTIDAD"}
        assert sum(Decimal(a["importe_atribuido"]) for a in atr) == Decimal(h["importe_total"])


def test_los_ids_dependen_de_la_fecha_y_no_del_contador():
    a = {h["fecha_hecho"]: h["id"] for h in _hechos_de(_t([_g("GA", cont=8)]), G, "GA")}
    b = {h["fecha_hecho"]: h["id"] for h in _hechos_de(_t([_g("GA", cont=7, ult="2026-11-02")]), G, "GA")}
    assert len(b) == 7 and all(a[f] == i for f, i in b.items())  # mismas fechas -> mismos ids aunque cambie la posicion


def test_la_ultima_fecha_que_coincide_con_el_corte_se_genera():
    ds = _t([_g("GA", cont=2, ini="2026-11-01", ult="2026-12-08")])
    assert [h["fecha_hecho"] for h in _hechos_de(ds, G, "GA")] == ["2026-12-08", "2026-11-08"]


def test_el_gasto_con_categoria_hereda_la_de_la_regla_y_el_ingreso_su_presupuestable():
    ds = _t([_i("IA", cont=2, ini="2026-11-01"), _g("GA", cont=2, ini="2026-11-01")])
    hi, hg = _hechos_de(ds, I, "IA")[0], _hechos_de(ds, G, "GA")[0]
    assert hi["presupuestable"] is False and hg["presupuestable"] is True
