# ============================================================
# GAPTO MOBILE 2027
# Fichero: test_rv3_081_recon_obs_p5.py
# Ruta: tests/migration/test_rv3_081_recon_obs_p5.py
# Descripcion: RV3-BIS / RV3-D007 (decision 17az, T-O3-04; 1220 RECON [SIN-ID]). Corpus SINTETICO sin PII ni datos V3. Integracion
#              en P5-RV3BIS de reconstruir_recon_obs: las reglas que O3 dejo en O3-NO-RECON y que el propietario decidio
#              «reconstruir» (tabla RECON_OBS_REGLAS; aqui con identificadores sinteticos). Cubre cada modo (CONTADOR, ESPERADAS,
#              GEMELA, OMISION, INGRESO, TRANSFERENCIA), la marca propia 17AZ en el 100 % de hechos e hijos, la nota
#              «Reconstruido V3 ... ESTIMADO», la etiqueta, la ausencia de tesoreria, el doble conteo D8-I +-3 dias, las reglas no
#              dirigidas (siguen en O3-NO-RECON), las ya reconstruidas por O3, el interruptor, el determinismo, las guardas
#              defensivas y la disposicion R02. Validacion fisica con el laboratorio RV3_IMPORT si esta definido.
# Version: 0.1.0  -- F06 1220 RECON (decision 17az).
# ============================================================
from __future__ import annotations

import importlib.util
import os
from decimal import Decimal
from pathlib import Path

import pytest

_s61 = importlib.util.spec_from_file_location("t61_081", Path(__file__).resolve().parent / "test_rv3_061_o3_recurrentes_p5.py")
T61 = importlib.util.module_from_spec(_s61)
_s61.loader.exec_module(T61)
P5, F, O3, T8, T12, T16 = T61.P5, T61.F, T61.O3, T61.T8, T61.T12, T61.T16
RO = P5.RECON_OBS
cfg = T61.cfg  # mismos catalogos aislados que O3 (RENTAS_SINTETICAS_ACTIVA apagado)
G, I, N, SHA = T61.G, T61.I, T61.N, T61.SHA
DOMINIO_5 = True
DOMINIO_6 = True
TH = P5.TIPOS_HECHO_SEED
URL = os.environ.get("GAPTO_RV3_IMPORT_URL")
C2 = T16.C2


def _dirigir(monkeypatch, tabla):
    monkeypatch.setattr(P5, "RECON_OBS_REGLAS", tabla)


def _isa(monkeypatch):
    monkeypatch.setattr(P5, "REGLA_DERECHO_ISA", {(I, "II"): (I, "II")})
    monkeypatch.setattr(P5, "ISA_TIPO_HECHO_DECIDIDO", "REEMBOLSO")
    monkeypatch.setattr(P5, "CANON_TRANSITORIAS", (0, Decimal("0")))
    monkeypatch.setattr(P5, "DERECHOS_V3", [{"id": "DER-ISA-T", "genera": None, "evidencia": [(I, "II")], "modo": "INDETERMINADA"}])


def _t(extra, adq=None):
    filas = T12._filas(extra=(C2,) + tuple(extra))
    if adq:
        next(d for c, k, d in filas if c == "public.patrimonio" and k == "V1")["fecha_adquisicion"] = adq
    return P5.transformar(T8._b0(filas), SHA, modo_lab=True)


def _marca(m):
    return str(m["transformacion_codigo"]).startswith(RO.CODIGO_TRANSFORMACION)


def _hechos(ds, co, cl):
    ids = {m["registro_destino_id"] for m in ds.filas["mapeos_importacion"].values()
           if m["tabla_destino"] == "hechos_financieros" and m["registro_origen_id"] == F.uuid_origen(co, cl) and _marca(m)}
    return sorted((ds.filas["hechos_financieros"][i] for i in ids), key=lambda h: h["fecha_hecho"], reverse=True)


def _led(ds, regla):
    return [e for e in ds.ledger if e.get("regla") == regla]


def _fechas(ds, co, cl):
    return [h["fecha_hecho"] for h in _hechos(ds, co, cl)]


# ------------------------------------------------------------------ modos
def test_esperadas_rellena_hasta_el_numero_que_debio_darse_y_O3_no_la_reconstruye(monkeypatch):
    _dirigir(monkeypatch, {(G, "E1"): (RO.ESPERADAS, None)})
    ds = _t([T61._g("E1", ini="2026-01-01", ult="2026-12-02", cont=1)])
    assert len(_hechos(ds, G, "E1")) == 12 and _fechas(ds, G, "E1")[-1] == "2026-01-02"
    (e,) = _led(ds, "RECON-OBS")
    assert e["modo"] == "ESPERADAS" and e["contador"] == 1 and e["objetivo"] == 12 and e["generadas"] == 12 and e["estimado"] is True
    assert [x["motivos"] for x in _led(ds, "O3-NO-RECON")] == [[O3.M_CONTADOR_MENOR]]  # el ledger de O3 no se edita


def test_contador_es_la_opcion_b_sin_rellenar(monkeypatch):
    _dirigir(monkeypatch, {(G, "C1"): (RO.CONTADOR, None)})
    ds = _t([T61._g("C1", ini="2026-01-01", ult="2026-12-02", cont=3)])
    assert _fechas(ds, G, "C1") == ["2026-12-02", "2026-11-02", "2026-10-02"]


def test_contador_con_omisiones_declaradas_fija_el_numero_de_cobros(monkeypatch):
    _dirigir(monkeypatch, {(G, "C2"): (RO.CONTADOR, None)})
    ds = _t([T61._g("C2", per="ANUAL", ini="2025-07-12", ult="2025-07-12", cont=1, omitido_count=1,
                    ultimo_omitido_on="2026-07-01T15:13:50+00:00")])
    assert _fechas(ds, G, "C2") == ["2025-07-12"]


def test_omision_salta_la_ocurrencia_del_mes_omitido(monkeypatch):
    _dirigir(monkeypatch, {(G, "O1"): (RO.OMISION, None)})
    ds = _t([T61._g("O1", ini="2026-01-26", ult="2026-11-03", cont=4, omitido_count=4,
                    ultimo_omitido_on="2026-10-30T17:08:52+00:00")])
    assert _fechas(ds, G, "O1") == ["2026-11-03", "2026-09-03", "2026-08-03", "2026-07-03"]
    (e,) = _led(ds, "RECON-OBS")
    assert e["saltadas_por_omision"] == 1 and e["omisiones_sin_efecto"] == 0
    r = ds.trazabilidad["recon_obs"]
    assert r["saltadas_por_omision"] == 1 and r["por_modo"] == {"OMISION": 1}


def test_omision_posterior_a_la_ultima_fecha_no_cambia_las_fechas(monkeypatch):
    _dirigir(monkeypatch, {(G, "O2"): (RO.OMISION, None)})
    ds = _t([T61._g("O2", ini="2026-03-13", ult="2026-07-16", cont=5, omitido_count=1,
                    ultimo_omitido_on="2026-08-18T08:17:27+00:00")])
    assert len(_hechos(ds, G, "O2")) == 5
    assert ds.trazabilidad["recon_obs"]["omisiones_sin_efecto"] == 1


def test_gemela_suma_de_cuotas_igual_a_los_meses_de_propiedad_y_corta_donde_aparece_la_segunda(monkeypatch):
    monkeypatch.setattr(P5, "VIVIENDA_ATRIBUCION_DECIDIDA", {"V1": "SELF_100"})
    _dirigir(monkeypatch, {(G, "A1"): (RO.GEMELA, (G, "A2"))})
    ds = _t([T61._g("A1", ini="2026-01-01", ult="2026-09-01", cont=5, referencia_vivienda_id="V1"),
             T61._g("A2", ini="2026-10-01", ult="2026-12-02", cont=3, referencia_vivienda_id="V1")], adq="2026-01-20")
    assert len(_hechos(ds, G, "A1")) == 9 and _fechas(ds, G, "A1")[0] == "2026-09-01"  # 12 meses de propiedad - 3 de la gemela
    assert len(ds.filas["hechos_financieros"]) == len(_hechos(ds, G, "A1")) + sum(1 for h in ds.filas["hechos_financieros"].values()
                                                                                  if h["notas"] and "(17ag," in h["notas"])
    (e,) = _led(ds, "RECON-OBS")
    assert e["modo"] == "GEMELA" and e["objetivo"] == 9
    assert len([x for x in _led(ds, "O3-RECON") if x["origen"] == f"{G}/A2"]) == 1  # la gemela ya la reconstruyo O3


def test_gemela_sin_la_segunda_reconstruida_no_se_reconstruye(monkeypatch):
    _dirigir(monkeypatch, {(G, "A1"): (RO.GEMELA, (G, "A2"))})
    ds = _t([T61._g("A1", ini="2026-01-01", ult="2026-09-01", cont=5, referencia_vivienda_id="V1"),
             T61._g("A2", ini="2026-10-01", ult="2026-12-02", cont=1, referencia_vivienda_id="V1")], adq="2026-01-20")
    (e,) = _led(ds, "RECON-OBS-NO")
    assert e["motivos"] == [RO.M_GEMELA_INCOMPLETA] and _hechos(ds, G, "A1") == []


def test_ingreso_recurrente_de_regla_isa_no_es_deuda_ni_reembolso(monkeypatch):
    _isa(monkeypatch)
    _dirigir(monkeypatch, {(I, "II"): (RO.INGRESO, None)})
    ds = _t([T61._i("II", importe=270.3, tipo_id="TX", ini="2026-01-01", ult="2026-11-30", cont=20)])
    hs = _hechos(ds, I, "II")
    assert len(hs) == 11 and all(h["tipo_hecho_id"] == TH["INGRESO"] for h in hs)  # 20 cobros pero solo caben 11 desde el inicio
    (e,) = _led(ds, "RECON-OBS")
    assert e["descartadas_anteriores_al_inicio"] == 9 and ds.trazabilidad["recon_obs"]["descartadas_anteriores_al_inicio"] == 9
    efs = [x for x in ds.filas["hecho_efectos"].values() if x["hecho_id"] in {h["id"] for h in hs}]
    assert {x["tipo_efecto"] for x in efs} == {"INGRESO"} and {x["categoria_id"] for x in efs} == {None}
    assert all(not x["hecho_id"] in {h["id"] for h in hs} for x in ds.filas["hecho_entidades"].values())  # sin derecho ni vivienda
    assert not any(t["tipo_hecho_id"] == TH["REEMBOLSO"] and t["id"] in {h["id"] for h in hs}
                   for t in ds.filas["hechos_financieros"].values())
    assert "public.ingresos.ingresos_cobrados" in ds.trazabilidad["o3_campos_materializados"]


def test_transferencia_con_cuentas_es_neutra_sin_efectos_ni_tesoreria(monkeypatch):
    monkeypatch.setattr(P5, "TRANSFERENCIAS_AHORRO", {"T1"})
    _dirigir(monkeypatch, {(G, "T1"): (RO.TRANSFERENCIA, None)})
    ds = _t([T61._g("T1", importe=500, importe_cuota=500, ini="2026-05-01", ult="2026-12-03", cont=8, cuenta_id="C1",
                    proveedor_id=N)])
    hs = _hechos(ds, G, "T1")
    assert len(hs) == 8 and {h["tipo_hecho_id"] for h in hs} == {TH["TRANSFERENCIA"]} and {h["presupuestable"] for h in hs} == {False}
    ids = {h["id"] for h in hs}
    assert not [e for e in ds.filas["hecho_efectos"].values() if e["hecho_id"] in ids]
    assert not [m for m in ds.filas["hecho_movimientos_tesoreria"].values() if m["hecho_id"] in ids]
    assert ds.filas["movimientos_tesoreria"] == {} and ds.filas["transferencias"] == {}
    regla = next(v for v in ds.filas["regla_versiones"].values() if v["tipo_hecho_id"] == TH["TRANSFERENCIA"])
    assert regla["cuenta_salida_esperada_id"] in hs[0]["notas"] and regla["cuenta_entrada_esperada_id"] in hs[0]["notas"]
    assert "ESTIMADO" in hs[0]["notas"] and "Reconstruido V3 (17az," in hs[0]["notas"]


def test_transferencia_sin_cuenta_de_la_regla_queda_sin_reconstruir_y_se_reporta(monkeypatch):
    monkeypatch.setattr(P5, "TRANSFERENCIAS_AHORRO", {"T1"})
    _dirigir(monkeypatch, {(G, "T1"): (RO.TRANSFERENCIA, None)})
    ds = _t([T61._g("T1", importe=500, importe_cuota=500, ini="2026-05-01", ult="2026-12-03", cont=8, cuenta_id=N)])
    (e,) = _led(ds, "RECON-OBS-NO")
    assert e["motivos"] == [RO.M_SIN_CUENTAS] and _hechos(ds, G, "T1") == []
    assert ds.trazabilidad["recon_obs"]["por_motivo"] == {RO.M_SIN_CUENTAS: 1} and ds.trazabilidad["recon_obs"]["hechos"] == 0


# ------------------------------------------------------------------ marca, nota, etiqueta, tesoreria
def _caso(monkeypatch):
    _dirigir(monkeypatch, {(G, "C1"): (RO.CONTADOR, None)})
    return _t([T61._g("C1", ini="2026-01-01", ult="2026-12-02", cont=3)])


def test_marca_17az_en_el_100_por_100_de_hechos_e_hijos_distinta_de_o3(monkeypatch):
    ds = _caso(monkeypatch)
    hs = _hechos(ds, G, "C1")
    ids = {h["id"] for h in hs}
    marcados = {(m["tabla_destino"], m["registro_destino_id"]) for m in ds.filas["mapeos_importacion"].values() if _marca(m)}
    for tabla, campo in (("hecho_efectos", "hecho_id"), ("hecho_etiquetas", "hecho_id"), ("hecho_terceros", "hecho_id")):
        for x in ds.filas[tabla].values():
            if x[campo] in ids:
                assert (tabla, x["id"]) in marcados
    assert {m["transformacion_version"] for m in ds.filas["mapeos_importacion"].values() if _marca(m)} == {RO.VERSION_TRANSFORMACION}
    assert not any(str(m["transformacion_codigo"]).startswith(O3.CODIGO_TRANSFORMACION) for m in ds.filas["mapeos_importacion"].values()
                   if m["registro_destino_id"] in ids)


def test_nota_estimado_etiqueta_y_importe_vigente(monkeypatch):
    ds = _caso(monkeypatch)
    hs = _hechos(ds, G, "C1")
    assert all("Reconstruido V3 (17az," in h["notas"] and "ESTIMADO" in h["notas"] and h["importe_total"] == Decimal("12.5") for h in hs)
    eti = next(e["id"] for e in ds.filas["etiquetas"].values() if e["nombre"] == "Reconstruido V3")
    assert {x["hecho_id"] for x in ds.filas["hecho_etiquetas"].values() if x["etiqueta_id"] == eti} >= {h["id"] for h in hs}
    for h in hs:
        (ef,) = [e for e in ds.filas["hecho_efectos"].values() if e["hecho_id"] == h["id"]]
        assert ef["tipo_efecto"] == "GASTO" and ef["importe_delta"] == Decimal("12.5")
        assert sum(Decimal(a["importe_atribuido"]) for a in ds.filas["efecto_atribuciones"].values() if a["efecto_id"] == ef["id"]) == Decimal("12.5")


def test_sin_tesoreria_ni_cambio_de_cuentas(monkeypatch):
    ds = _caso(monkeypatch)
    for t in ("movimientos_tesoreria", "transferencias", "hecho_movimientos_tesoreria"):
        assert ds.filas[t] == {}, t
    monkeypatch.setattr(P5, "RECONSTRUCCION_OBS_ACTIVA", False)
    sin = _t([T61._g("C1", ini="2026-01-01", ult="2026-12-02", cont=3)])
    assert ds.filas["cuentas"] == sin.filas["cuentas"]


def test_el_ledger_declara_las_reglas_nuevas(monkeypatch):
    ds = _caso(monkeypatch)
    for r in ("RECON-OBS", "RECON-OBS-NO", "RECON-OBS-DOBLE-CONTEO"):
        assert r in P5.LEDGER_REGLAS
    (e,) = _led(ds, "RECON-OBS")
    assert e["origen"] == f"{G}/C1" and e["generadas"] == 3 and e["estimado"] is True


# ------------------------------------------------------------------ reglas no dirigidas, ya reconstruidas, ausentes
def test_las_reglas_no_dirigidas_siguen_en_o3_no_recon_sin_hechos(monkeypatch):
    _dirigir(monkeypatch, {(G, "C1"): (RO.CONTADOR, None)})
    ds = _t([T61._g("C1", ini="2026-01-01", ult="2026-12-02", cont=3), T61._g("X2", ini="2026-01-01", ult="2026-12-02", cont=3)])
    assert _hechos(ds, G, "X2") == []
    assert sorted(e["origen"] for e in _led(ds, "O3-NO-RECON")) == [f"{G}/C1", f"{G}/X2"]


def test_una_regla_que_ya_reconstruyo_o3_no_se_duplica(monkeypatch):
    _dirigir(monkeypatch, {(G, "GA"): (RO.CONTADOR, None)})
    ds = _t([T61._g("GA")])
    (e,) = _led(ds, "RECON-OBS-NO")
    assert e["motivos"] == ["YA_RECONSTRUIDA_POR_O3"] and _hechos(ds, G, "GA") == []
    assert len([h for h in ds.filas["hechos_financieros"].values() if "(17ag," in str(h["notas"])]) == 8


def test_regla_dirigida_ausente_de_la_fuente_se_cuenta_y_no_falla(monkeypatch):
    _dirigir(monkeypatch, {(G, "NOEXISTE"): (RO.CONTADOR, None)})
    ds = _t([T61._g("GA")])
    r = ds.trazabilidad["recon_obs"]
    assert r["ausentes_en_la_fuente"] == 1 and r["reglas_dirigidas"] == 0 and r["hechos"] == 0 and _led(ds, "RECON-OBS-NO") == []


def test_regla_dirigida_pero_no_creada_se_reporta(monkeypatch):
    _dirigir(monkeypatch, {(G, "GX"): (RO.CONTADOR, None)})
    ds = _t([T61._g("GX", fecha=N)])  # sin inicio -> pendiente de decision, no CREADA
    (e,) = _led(ds, "RECON-OBS-NO")
    assert e["motivos"] == ["REGLA_NO_CREADA"]


def test_naturaleza_incompatible_con_el_modo_no_se_reconstruye(monkeypatch):
    _dirigir(monkeypatch, {(G, "C1"): (RO.TRANSFERENCIA, None)})  # un gasto simple no es una transferencia
    ds = _t([T61._g("C1", ini="2026-01-01", ult="2026-12-02", cont=3)])
    (e,) = _led(ds, "RECON-OBS-NO")
    assert e["motivos"] == ["NATURALEZA_NO_RECONSTRUIBLE"]


def test_motivos_de_la_decision_se_listan(monkeypatch):
    _dirigir(monkeypatch, {(G, "C1"): (RO.CONTADOR, None)})
    ds = _t([T61._g("C1", ult="2026-12-20", cont=3)])
    (e,) = _led(ds, "RECON-OBS-NO")
    assert O3.M_POSTERIOR_CORTE in e["motivos"] and ds.trazabilidad["recon_obs"]["no_reconstruidas"] == 1


# ------------------------------------------------------------------ doble conteo
@pytest.mark.parametrize("dia_cot,evita", [("2026-11-05", True), ("2026-11-06", False), ("2026-10-30", True), ("2026-10-29", False)])
def test_doble_conteo_con_cotidiano_es_de_3_dias_inclusive(monkeypatch, dia_cot, evita):
    _dirigir(monkeypatch, {(G, "C1"): (RO.CONTADOR, None)})
    ds = _t([T61._g("C1", cont=1, ini="2026-09-01", ult="2026-11-02", proveedor_id="PT"), T61._cot("C1X", dia_cot, 12.5)])
    assert (len(_hechos(ds, G, "C1")) == 0) is evita
    assert ds.trazabilidad["recon_obs"]["doble_conteo_omitido"] == (1 if evita else 0)
    assert (len(_led(ds, "RECON-OBS-DOBLE-CONTEO")) == 1) is evita


def test_el_ingreso_no_se_somete_al_doble_conteo(monkeypatch):
    _isa(monkeypatch)
    _dirigir(monkeypatch, {(I, "II"): (RO.INGRESO, None)})
    ds = _t([T61._i("II", importe=12.5, tipo_id="TX", cont=1, ini="2026-11-01", ult="2026-11-02"), T61._cot("C1X", "2026-11-03", 12.5)])
    assert len(_hechos(ds, I, "II")) == 1


# ------------------------------------------------------------------ interruptor, determinismo, guardas
def test_con_el_interruptor_apagado_no_hay_recon_ni_traza(monkeypatch):
    _dirigir(monkeypatch, {(G, "C1"): (RO.CONTADOR, None)})
    monkeypatch.setattr(P5, "RECONSTRUCCION_OBS_ACTIVA", False)
    ds = _t([T61._g("C1", ini="2026-01-01", ult="2026-12-02", cont=3)])
    assert "recon_obs" not in ds.trazabilidad and _led(ds, "RECON-OBS") == []
    assert not any(_marca(m) for m in ds.filas["mapeos_importacion"].values())


def test_apagar_O3_apaga_tambien_recon(monkeypatch):
    _dirigir(monkeypatch, {(G, "C1"): (RO.CONTADOR, None)})
    monkeypatch.setattr(P5, "RECONSTRUCCION_O3_ACTIVA", False)
    ds = _t([T61._g("C1", ini="2026-01-01", ult="2026-12-02", cont=3)])
    assert "recon_obs" not in ds.trazabilidad


def test_determinismo_ids_y_hash(monkeypatch):
    _dirigir(monkeypatch, {(G, "C1"): (RO.CONTADOR, None)})
    a = _t([T61._g("C1", ini="2026-01-01", ult="2026-12-02", cont=3)])
    b = _t([T61._g("C1", ini="2026-01-01", ult="2026-12-02", cont=3)])
    assert a.hash() == b.hash() and [h["id"] for h in _hechos(a, G, "C1")] == [h["id"] for h in _hechos(b, G, "C1")]


def test_los_ids_dependen_de_la_fecha_y_no_de_la_posicion(monkeypatch):
    _dirigir(monkeypatch, {(G, "C1"): (RO.CONTADOR, None)})
    a = {h["fecha_hecho"]: h["id"] for h in _hechos(_t([T61._g("C1", ini="2026-01-01", ult="2026-12-02", cont=3)]), G, "C1")}
    b = {h["fecha_hecho"]: h["id"] for h in _hechos(_t([T61._g("C1", ini="2026-01-01", ult="2026-11-02", cont=2)]), G, "C1")}
    assert len(b) == 2 and all(a[f] == i for f, i in b.items())


def test_guarda_defensiva_aborta_si_el_corte_invadiera_el_seguimiento(monkeypatch):
    _dirigir(monkeypatch, {(G, "C1"): (RO.CONTADOR, None)})
    monkeypatch.setattr(P5, "CORTE_D", "2026-12-30")
    monkeypatch.setattr(P5, "GUARDA_HECHO_POSTERIOR_0371", True)
    with pytest.raises(P5.ErrorP5) as e:
        _t([T61._g("C1", ult="2026-12-20", ini="2026-10-01", cont=1)])
    assert e.value.codigo.startswith("S9_RECON_OCURRENCIA_FUERA_DE_VENTANA")


def test_guarda_de_unicidad_regla_fecha_aborta_si_la_proyeccion_repite_una_fecha(monkeypatch):
    _dirigir(monkeypatch, {(G, "C1"): (RO.CONTADOR, None)})
    real = RO.decidir_obs

    def _dup(*a, **k):
        d = real(*a, **k)
        d.fechas = [d.fechas[0], d.fechas[0]]
        return d
    monkeypatch.setattr(RO, "decidir_obs", _dup)
    with pytest.raises(P5.ErrorP5) as e:
        _t([T61._g("C1", cont=2, ini="2026-09-01")])
    assert e.value.codigo == "S9_RECON_OCURRENCIA_DUPLICADA"


def test_periodicidad_no_soportada_aborta_con_su_codigo(monkeypatch):
    _dirigir(monkeypatch, {(G, "C1"): (RO.CONTADOR, None)})
    monkeypatch.setattr(P5, "PERIODICIDAD_V3", dict(P5.PERIODICIDAD_V3, TRIMESTRAL=("MENSUAL", 3)))
    with pytest.raises(P5.ErrorP5) as e:
        _t([T61._g("C1", per="TRIMESTRAL")])
    assert e.value.codigo.startswith("S4_O3_PERIODICIDAD_NO_SOPORTADA")


def test_la_atribucion_por_participacion_vigente_se_aplica_a_los_gastos_de_vivienda(monkeypatch):
    monkeypatch.setattr(P5, "VIVIENDA_ATRIBUCION_DECIDIDA", {"V1": "PARTICIPACION"})
    _dirigir(monkeypatch, {(G, "C1"): (RO.CONTADOR, None)})
    ds = _t([T61._g("C1", ini="2026-09-01", ult="2026-12-02", cont=2, referencia_vivienda_id="V1")])
    hs = _hechos(ds, G, "C1")
    assert len(hs) == 2
    for h in hs:
        ef = next(e for e in ds.filas["hecho_efectos"].values() if e["hecho_id"] == h["id"])
        atr = [a for a in ds.filas["efecto_atribuciones"].values() if a["efecto_id"] == ef["id"]]
        assert atr and {a["criterio_atribucion"] for a in atr} == {"PARTICIPACION_ENTIDAD"}
        assert sum(Decimal(a["importe_atribuido"]) for a in atr) == Decimal(h["importe_total"])


def test_vivienda_compartida_sin_decision_no_se_reconstruye(monkeypatch):
    monkeypatch.setattr(P5, "_participacion_entidad_self_100", lambda ds, eid: False)
    monkeypatch.setattr(P5, "VIVIENDA_ATRIBUCION_DECIDIDA", {})
    _dirigir(monkeypatch, {(G, "C1"): (RO.CONTADOR, None)})
    ds = _t([T61._g("C1", ini="2026-09-01", ult="2026-12-02", cont=2, referencia_vivienda_id="V1")])
    (e,) = _led(ds, "RECON-OBS-NO")
    assert e["motivos"] == ["ATRIBUCION_ENTIDAD_COMPARTIDA_PENDIENTE"]


# ------------------------------------------------------------------ R02
def test_r02_los_contadores_materializados_se_unen_a_los_de_o3(monkeypatch):
    _dirigir(monkeypatch, {(G, "C1"): (RO.CONTADOR, None)})
    ds = _t([T61._g("C1", ini="2026-01-01", ult="2026-12-02", cont=3)])
    assert ds.trazabilidad["o3_campos_materializados"] == [f"{G}.cuotas_pagadas"]
    assert ds.trazabilidad["recon_obs"]["campos_materializados"] == [f"{G}.cuotas_pagadas"]


def test_leer_el_contador_no_lo_registra_como_consumido_si_no_materializa(monkeypatch):
    _dirigir(monkeypatch, {(G, "C1"): (RO.CONTADOR, None)})
    leidos = set()
    original = P5.fu.fuente_b0
    monkeypatch.setattr(P5.fu, "fuente_b0", lambda b: P5._instrumentar(original(b), leidos))
    _t([T61._g("C1", ini="2026-01-01", ult="2026-12-02", cont=3)])
    assert (G, "cuotas_pagadas") not in leidos


def test_la_tabla_de_reglas_dirigidas_no_incluye_las_cuatro_decididas_no_ni_datos_reales():
    # solo identificadores V3 y modos; las filas 2, 6, 12 y 14 de la hoja (decision «no») NO figuran
    t = P5.RECON_OBS_REGLAS
    assert len(t) == 12 and {m for m, _ in t.values()} == set(RO.MODOS)
    for no in ("GASTO-MWH8PN", "GASTO-TXLSV6", "GASTO-IS9D04", "GASTO-IS9D05"):
        assert (G, no) not in t
    assert sorted(m for m, _ in t.values()).count(RO.OMISION) == 4 and sorted(m for m, _ in t.values()).count(RO.ESPERADAS) == 2


# ------------------------------------------------------------------ validacion fisica
@pytest.mark.skipif(not URL, reason="sin laboratorio RV3_IMPORT")
def test_la_base_acepta_los_hechos_recon_incluida_la_transferencia_neutra_y_revierte(monkeypatch):
    monkeypatch.setattr(P5, "TRANSFERENCIAS_AHORRO", {"T1"})
    _isa(monkeypatch)
    _dirigir(monkeypatch, {(G, "C1"): (RO.OMISION, None), (G, "T1"): (RO.TRANSFERENCIA, None), (I, "II"): (RO.INGRESO, None)})
    ds = _t([T61._g("C1", ini="2026-01-26", ult="2026-11-03", cont=4, omitido_count=2, ultimo_omitido_on="2026-10-30T17:08:52+00:00"),
             T61._g("T1", importe=500, importe_cuota=500, ini="2026-05-01", ult="2026-12-03", cont=8, cuenta_id="C1"),
             T61._i("II", importe=270.3, tipo_id="TX", ini="2026-01-01", ult="2026-11-30", cont=11)])
    n = sum(len(_hechos(ds, co, cl)) for co, cl in ((G, "C1"), (G, "T1"), (I, "II")))
    assert n == 4 + 8 + 11
    res = P5.validar_fisico(ds, URL)
    assert res["hechos_financieros"] == len(ds.filas["hechos_financieros"]) and res["_rol"] == ("gapto_owner", "postgres")
    assert res["movimientos_tesoreria"] == 0 and res["hecho_movimientos_tesoreria"] == 0
    assert res["mapeos_importacion"] == len(ds.filas["mapeos_importacion"])
    assert all(len(m["transformacion_codigo"]) <= 160 for m in ds.filas["mapeos_importacion"].values())


def test_r02_los_contadores_de_o3_y_de_recon_se_unen_sin_pisarse(monkeypatch):
    _dirigir(monkeypatch, {(G, "C1"): (RO.CONTADOR, None)})
    ds = _t([T61._i("IA", cont=5, ini="2026-08-01"), T61._g("C1", ini="2026-01-01", ult="2026-12-02", cont=3)])
    assert ds.trazabilidad["recurrentes_o3"]["campos_materializados"] == [f"{I}.ingresos_cobrados"]
    assert ds.trazabilidad["o3_campos_materializados"] == [f"{G}.cuotas_pagadas", f"{I}.ingresos_cobrados"]
