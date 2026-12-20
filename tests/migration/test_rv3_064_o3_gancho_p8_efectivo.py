# ============================================================
# GAPTO MOBILE 2027
# Fichero: test_rv3_064_o3_gancho_p8_efectivo.py
# Ruta: tests/migration/test_rv3_064_o3_gancho_p8_efectivo.py
# Descripcion: 1220 O3 / T-O3-01 (RV3-D007, regla 17ao): ejecutar_p8_efectivo anade las reglas O3 (reglas_p8 y O3-P7) cuando el
#              dataset trae la reconstruccion O3 (trazabilidad["recurrentes_o3"]); un FAIL suyo impide SUPERADO; sin ella no
#              cambia nada. Reutiliza los helpers de test_rv3_056. Corpus SINTETICO.
# Version: 0.1.0  -- 1220 O3 (CANDIDATO N1, sirve a F06-93; no se integra).
# ============================================================
from __future__ import annotations

from types import SimpleNamespace

import importlib

import test_rv3_056_p8_gancho_paso_a as T56
from test_rv3_056_p8_gancho_paso_a import sin_inversiones  # noqa: F401  (autouse: misma preparacion que 056)

T55 = importlib.import_module("test_rv3_055_p8_variante_efectiva")

A, P5, P8 = T56.A, T56.P5, T56.P8


def _con_o3(monkeypatch, estado_regla, fallos_p7, trazar=True):
    for k, v in (("CORTE_D", "2026-12-08"), ("FECHA_INICIO_LEDGER", "2026-12-09"), ("TIPOS_HECHO_SEED", {})):
        monkeypatch.setattr(P5, k, v, raising=False)
    llamadas = []
    stub = SimpleNamespace(
        reglas_p8=lambda filas, corte, ini, tipos: llamadas.append((corte, ini)) or [
            {"id": "O3-RX", "descripcion": "x", "esperado": 0, "obtenido": 0, "estado": estado_regla, "explicacion": None}],
        p7_integridad=lambda filas: {"fallos": fallos_p7})
    orig = A._mod
    monkeypatch.setattr(A, "_mod", lambda n, r: stub if n == "rv3bis_o3_p7_p8" else orig(n, r))
    if trazar:
        orig_ds = T56._ds
        def _ds():
            d = orig_ds(); d.trazabilidad = dict(getattr(d, "trazabilidad", {}) or {}, recurrentes_o3={"x": 1}); return d
        monkeypatch.setattr(T56, "_ds", _ds)
    return llamadas


def test_con_o3_las_reglas_entran_en_los_resultados_y_llevan_corte_y_ledger(monkeypatch, tmp_path):
    ll = _con_o3(monkeypatch, "PASS", {})
    ev = T56._correr(monkeypatch, tmp_path, T55._fuente_b0(), T55.CERO)
    ids = [r["id"] for r in ev["resultados"]]
    assert "O3-RX" in ids and "O3-P7" in ids and ll == [("2026-12-08", "2026-12-09")]
    assert T56._est(ev, "O3-P7") == "PASS"


def test_un_fail_de_o3_impide_superado(monkeypatch, tmp_path):
    _con_o3(monkeypatch, "FAIL", {})
    ev = T56._correr(monkeypatch, tmp_path, T55._fuente_b0(), T55.CERO)
    assert ev["resumen"]["FAIL"] >= 1 and ev["veredicto"] == "NO_SUPERADO"


def test_un_fallo_de_p7_o3_impide_superado(monkeypatch, tmp_path):
    _con_o3(monkeypatch, "PASS", {"hijo_sin_hecho": 2})
    ev = T56._correr(monkeypatch, tmp_path, T55._fuente_b0(), T55.CERO)
    assert T56._est(ev, "O3-P7") == "FAIL" and ev["veredicto"] == "NO_SUPERADO"


def test_sin_reconstruccion_o3_no_se_anade_nada(monkeypatch, tmp_path):
    ll = _con_o3(monkeypatch, "FAIL", {"x": 1}, trazar=False)
    ev = T56._correr(monkeypatch, tmp_path, T55._fuente_b0(), T55.CERO)
    assert ll == [] and "O3-P7" not in [r["id"] for r in ev["resultados"]]
