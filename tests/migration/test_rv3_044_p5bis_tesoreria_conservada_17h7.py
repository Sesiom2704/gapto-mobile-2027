# ============================================================
# GAPTO MOBILE 2027
# Fichero: test_rv3_044_p5bis_tesoreria_conservada_17h7.py
# Ruta: tests/migration/test_rv3_044_p5bis_tesoreria_conservada_17h7.py
# Descripcion: RV3-BIS / P5-RV3BIS (decision 17h-7, T-R1-01 opcion a). Corpus SINTETICO sin PII. Ancla el
#              alcance de «sin inversiones» (17f-1) que ya tenia R1: en un mismo dataset con dos inversiones de
#              cartera (dominio 9) y la cuenta de ahorro que V3 guarda en public.inversion,
#                - la cuenta de ahorro se conserva como cuenta (dominio 3);
#                - las transferencias de ahorro remunerado hacia ella (D5-J) se conservan como regla
#                  TRANSFERENCIA, y una fila que la cita por su clave no se excluye;
#                - los ingresos de la categoria «Intereses de cuentas e inversiones» se conservan como hecho
#                  de ingreso con esa categoria;
#                - los cierres legacy (dominio 11) se conservan igual que sin el filtro;
#                - y la cartera de valores (dominio 9) se excluye: sin posiciones, objetivos ni valoraciones.
#              Cada propiedad se contrasta con la linea base (filtro apagado): lo conservado no cambia y solo
#              desaparece el dominio 9.
# Version: 0.1.0  -- 1217e R4-a (CANDIDATO N1, sirve a F06-93; no se integra).
# ============================================================
from __future__ import annotations

import importlib.util
import os
from decimal import Decimal
from pathlib import Path

import pytest

_s38 = importlib.util.spec_from_file_location("t38_044", Path(__file__).resolve().parent /
                                              "test_rv3_038_p5bis_sin_inversiones_17f.py")
T38 = importlib.util.module_from_spec(_s38)
_s38.loader.exec_module(T38)
P5 = T38.P5  # el conftest aisla los catalogos V3 reales de este modulo
T16, T12, T8, F = T38.T16, T38.T12, T38.T8, T38.F
SHA = "0" * 64
IV, G, I, CB = "public.inversion", "public.gastos", "public.ingresos", "public.cuentas_bancarias"
CM, CD = "public.cierre_mensual", "public.cierre_mensual_detalle"
N = "141"
DOMINIO_5 = True
DOMINIO_6 = True
DOMINIO_11 = True
TH = P5.TIPOS_HECHO_SEED
TIPO_INTERESES = "LIQ-TIPOINGRESO-JVS25Q"  # tipo V3 «RENDIMIENTOS FINANCIEROS > INTERESES DE CUENTAS E INVERSIONES»
RUTA_INTERESES = "RENDIMIENTOS FINANCIEROS > INTERESES DE CUENTAS E INVERSIONES"
AHORRO = F.uuid_v3(IV, "ICTA", "cuentas", "cuenta")


def _ing(k, **kw):
    d = {"id": k, "concepto": f"INGRESO {k}", "tipo_id": TIPO_INTERESES, "periodicidad": "PAGO UNICO",
         "fecha_inicio": "2026-04-02", "createon": "2026-04-02T10:00:00", "rango_cobro": N, "importe": 3.25,
         "cuenta_id": "C1", "activo": False, "inactivatedon": N, "ultimo_ingreso_on": "2026-04-02T10:00:00",
         "contrato_alquiler": N, "referencia_vivienda_id": N}
    d.update(kw)
    return (I, k, d)


def _cierre(k, anio, mes, **kw):
    d = {"id": k, "anio": anio, "mes": mes, "criterio": "CAJA", "fecha_cierre": f"{anio}-{mes:02d}-28T16:08:29.989631",
         "user_id": 2, "gastos_esperados_total": 100.0, "gastos_reales_total": 150.0, "desv_gastos_total": 7.0,
         "liquidez_total": "0.00", "n_cotidianos": 0, "gastos_cotidianos_reales": 0}
    d.update(kw)
    return (CM, k, d)


def _detalle(k, padre, anio, mes, **kw):
    d = {"id": k, "cierre_id": padre, "anio": anio, "mes": mes, "tipo_detalle": "COTIDIANOS", "segmento_id": "COT-1",
         "esperado": 10.0, "real": 12.5, "desviacion": -2.5, "cumplimiento_pct": 1.25, "incluye_kpi": True,
         "fecha_cierre": "x", "user_id": 2}
    d.update(kw)
    return (CD, k, d)


FILAS = (tuple(T38.INVERSIONES)
         + (T16._g("GT"),                                                       # ahorro remunerado (D5-J)
            T16._g("GR", periodicidad="PAGO UNICO", inversion_id="ICTA"),       # cita la cuenta de ahorro
            _ing("IN1"),                                                        # intereses
            _cierre("K12", 2025, 12, liquidez_total="4562.75", n_cotidianos=3, gastos_cotidianos_reales=0),
            _cierre("K11", 2025, 11),
            _detalle("DK12", "K12", 2025, 12)))


def _cfg(monkeypatch, filtro: bool):
    for k, v in (("CONFIG_CUENTAS", {(CB, "C1"): ("CORRIENTE", "ACTIVO", True, True, True, "EUR"),
                                     (IV, "ICTA"): ("AHORRO", "ACTIVO", True, True, False, "EUR")}),
                 ("CUENTAS_DERIVADAS", {(IV, "ICTA"): ("CUENTA AHORRO", "proveedor_id")}),
                 ("CUENTA_AHORRO", (IV, "ICTA")), ("TRANSFERENCIAS_AHORRO", {"GT"}),
                 ("CONDICIONES_DECIDIDAS", {}), ("PARTICIPACION_FIN_SELF", {}),
                 ("FECHA_INICIO_CONTRATO_VALIDADA", {}), ("PARTICIPANTE_DUPLICADO_CAPTURA", {}),
                 ("SERVICIOS_REPERCUTIDOS", {}), ("ISA_TIPO_HECHO_DECIDIDO", None),
                 ("TIPO_PRODUCTO_PROPUESTO", {"IA": "FONDO", "IC": "OTRO"}), ("TIPO_PRODUCTO_ESTADO", "CONFIRMADA"),
                 ("CATEGORIAS_ACTIVAS", True), ("DOMINIO_5_ACTIVO", True), ("DOMINIO_6_ACTIVO", True),
                 ("DOMINIO_11_ACTIVO", True), ("SIN_INVERSIONES_17F", filtro)):
        monkeypatch.setattr(P5, k, v)
    real = P5.clasificar
    # solo el tipo de intereses se clasifica con el catalogo real; el resto del corpus sintetico va sin categoria
    monkeypatch.setattr(P5, "clasificar",
                        lambda ds, co, cl, f: real(ds, co, cl, f) if f.get("tipo_id") == TIPO_INTERESES else ("NULL", None))


def _t(monkeypatch, filtro: bool = True):
    _cfg(monkeypatch, filtro)
    return P5.transformar(T8._b0(T12._filas(extra=FILAS)), SHA, modo_lab=True)


def _reglas(ds, co, cl):
    ids = {m["registro_destino_id"] for m in ds.filas["mapeos_importacion"].values()
           if m["tabla_destino"] == "reglas_financieras" and m["registro_origen_id"] == F.uuid_origen(co, cl)}
    return [ds.filas["reglas_financieras"][x] for x in ids]


def _versiones(ds, rid):
    return [v for v in ds.filas["regla_versiones"].values() if v["regla_id"] == rid]


def _hecho(ds, co, cl):
    return ds.filas["hechos_financieros"].get(F.uuid_v3(co, cl, "hechos_financieros", "hecho"))


def _ignorados_17f(ds):
    return sorted(e["origen"] for e in ds.ledger if str(e.get("regla", "")).startswith("17F-INV"))


def _sin_volatiles(filas: dict) -> dict:
    return {k: {c: v for c, v in f.items() if c not in ("transformacion_version",)} for k, f in filas.items()}


# ------------------------------------------------------------------ catalogo de partida
def test_el_tipo_de_intereses_es_una_categoria_y_no_queda_fuera():
    tipo = P5.CATEGORIA_POR_TIPO_V3[TIPO_INTERESES]
    assert tipo == RUTA_INTERESES and not tipo.startswith("FUERA")
    assert (IV, "INV-F28AEAD467") in P5.CUENTAS_DERIVADAS and P5.CUENTA_AHORRO == (IV, "INV-F28AEAD467")


# ------------------------------------------------------------------ dominio 9 excluido en el mismo dataset
def test_la_cartera_de_valores_se_excluye(monkeypatch):
    ds = _t(monkeypatch)
    for t in ("inversiones", "inversion_objetivos_versiones", "inversion_valoraciones"):
        assert ds.filas[t] == {}, t
    assert not [e for e in ds.filas["entidades"].values() if e["tipo_entidad"] == "INVERSION"]
    assert _ignorados_17f(ds) == [f"{IV}/IA", f"{IV}/IC"]


# ------------------------------------------------------------------ cuenta de ahorro (dominio 3)
def test_la_cuenta_de_ahorro_se_conserva(monkeypatch):
    ds = _t(monkeypatch)
    c = ds.filas["cuentas"][AHORRO]
    base = _t(monkeypatch, filtro=False).filas["cuentas"][AHORRO]
    assert c == base
    assert f"{IV}/ICTA" not in _ignorados_17f(ds)
    assert not [m for m in ds.filas["mapeos_importacion"].values()
                if m["registro_origen_id"] == F.uuid_origen(IV, "ICTA") and m["tipo_mapping"] == "IGNORADO"]


# ------------------------------------------------------------------ transferencias de ahorro (D5-J)
def test_las_transferencias_de_ahorro_se_conservan(monkeypatch):
    ds = _t(monkeypatch)
    (r,) = _reglas(ds, G, "GT")
    (v,) = _versiones(ds, r["id"])
    assert (v["tipo_hecho_id"], v["flujo_tesoreria_esperado"]) == (TH["TRANSFERENCIA"], "TRANSFERENCIA")
    assert v["cuenta_entrada_esperada_id"] == AHORRO
    assert f"{G}/GT" not in ds.reglas["disposicion"]["EXCLUIDA_17F"]
    assert {"regla": "D5-J", "destino": r["id"], "origenes": [f"{G}/GT"]} in ds.ledger
    base = _t(monkeypatch, filtro=False)
    (rb,) = _reglas(base, G, "GT")
    assert _sin_volatiles({1: v}) == _sin_volatiles({1: _versiones(base, rb["id"])[0]})


def test_una_fila_que_cita_la_cuenta_de_ahorro_no_se_excluye(monkeypatch):
    ds = _t(monkeypatch)
    assert (G, "GR") not in ds.excluidas_17f and (I, "IN1") not in ds.excluidas_17f
    assert _hecho(ds, G, "GR") is not None


# ------------------------------------------------------------------ intereses
def test_los_intereses_se_conservan_como_ingreso_categorizado(monkeypatch):
    ds = _t(monkeypatch)
    h = _hecho(ds, I, "IN1")
    assert h is not None and h["tipo_hecho_id"] == TH["INGRESO"]
    cat = P5._cat_por_ruta(ds, RUTA_INTERESES)
    efectos = [e for e in ds.filas["hecho_efectos"].values() if e["hecho_id"] == h["id"]]
    assert efectos and {e.get("categoria_id") for e in efectos} == {cat}
    base = _t(monkeypatch, filtro=False)
    assert _hecho(base, I, "IN1") == h


# ------------------------------------------------------------------ cierres legacy (dominio 11)
def test_los_cierres_legacy_se_conservan(monkeypatch):
    ds = _t(monkeypatch)
    assert len(ds.filas["cierres_mensuales"]) == 2
    met = ds.filas["cierre_metricas"].get(F.uuid_v3(CM, "K12", "cierre_metricas", "LEGACY_V3_LIQUIDEZ_TOTAL"))
    assert met is not None and met["valor_numeric"] == Decimal("4562.75")
    det = ds.filas["cierre_metricas"].get(F.uuid_v3(CD, "DK12", "cierre_metricas", "LEGACY_V3_DETALLE_REAL"))
    assert det is not None and (det["clave_desglose"], det["valor_numeric"]) == ("COTIDIANOS/COT-1", Decimal("12.5"))
    base = _t(monkeypatch, filtro=False)
    for t in ("cierres_mensuales", "cierre_metricas"):
        assert _sin_volatiles(ds.filas[t]) == _sin_volatiles(base.filas[t]), t
    assert not [e for e in ds.ledger if e.get("regla", "").startswith("17F") and CM in str(e.get("origen"))]


# ------------------------------------------------------------------ fisico (laboratorio RV3_IMPORT)
@pytest.mark.skipif(not os.environ.get("GAPTO_RV3_IMPORT_URL"), reason="sin laboratorio RV3_IMPORT")
def test_fisico_tesoreria_conservada_carga_y_revierte(monkeypatch):
    ds = _t(monkeypatch)
    res = P5.validar_fisico(ds, os.environ["GAPTO_RV3_IMPORT_URL"])
    assert res["inversiones"] == 0 and res["inversion_valoraciones"] == 0
    for t in ("cuentas", "reglas_financieras", "hechos_financieros", "cierres_mensuales", "cierre_metricas",
              "mapeos_importacion"):
        assert res[t] == len(ds.filas[t]), t
