# ============================================================
# GAPTO MOBILE 2027
# Fichero: test_rv3_056_p8_gancho_paso_a.py
# Ruta: tests/migration/test_rv3_056_p8_gancho_paso_a.py
# Descripcion: RV3-BIS 1219 P8GAN [F06-93] (T-P8V-02, decision 17u). Gancho de la variante P8 efectiva
#              (rv3_p8_variante_efectiva.py) en rv3bis_paso_a.ejecutar_p8_efectivo. Corpus SINTETICO sin PII ni datos V3.
#              A. ajustes_p8: altas = SOLO_SHEET, bajas = SOLO_SNAPSHOT, apartadas = filas de la fuente efectiva apartadas, por
#                 contenedor (MODIFICADA no cambia el recuento);
#              B. con p8_ajustes el P8 usa los esperados derivados (R03 PASS donde el P8 de B0 da FAIL), conserva el modulo
#                 certificado intacto y declara EF-01, el origen de los esperados y la aceptacion de R10 y R26 informativo;
#              C. una fuente incoherente con los ajustes (EF-01) no supera aunque ningun R falle;
#              D. sin p8_ajustes el camino es el de 0.14.0 (P8 con las constantes de B0);
#              E. cargar entrega a ejecutar_p8_efectivo los ajustes que dejo preparar_efectiva en r["_p8"].
# Version: 0.1.0  -- 1219 P8GAN (CANDIDATO N1, sirve a F06-93; no se integra).
# ============================================================
from __future__ import annotations

import importlib.util
import sys
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace

import pytest

RAIZ = Path(__file__).resolve().parents[2]
MV3 = RAIZ / "scripts" / "migration_v3"


def _m(n):
    s = importlib.util.spec_from_file_location(n, MV3 / f"{n}.py")
    m = importlib.util.module_from_spec(s)
    sys.modules[n] = m
    s.loader.exec_module(m)
    return m


A = _m("rv3bis_paso_a")
T55 = importlib.import_module("test_rv3_055_p8_variante_efectiva")   # la MISMA instancia que carga pytest
P8, P5, F = T55.P8, T55.P5, T55.F   # el MISMO modulo P8 que test_055 (no se recarga: sys.modules)
GA, CM = T55.GA, T55.CM


@pytest.fixture(autouse=True)
def sin_inversiones(monkeypatch):
    monkeypatch.setattr(P5, "SIN_INVERSIONES_17F", True, raising=False)
    monkeypatch.setattr(P8, "_por_origen", lambda wb, dm: {})   # la evidencia por origen no es objeto de estos casos


class _Con:
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def execute(self, *a):
        return SimpleNamespace(fetchone=lambda: (None,))

    def rollback(self):
        pass


def _p8m(dm, dif=None):
    return SimpleNamespace(leer_material=lambda P5_, c: {}, comparar_celdas=lambda P5_, m, d, cuant: dif or {},
                           dataset_material=lambda P5_, m, d: dm)


def _ds():
    d = T55._vacio()
    d.hash = lambda: "H" * 64
    return d


def _correr(monkeypatch, tmp_path, fuente, ajustes, fuente_b0=None):
    import openpyxl
    monkeypatch.setattr("psycopg.connect", lambda dsn, **k: _Con())
    run06 = tmp_path / "RUN06.xlsx"
    openpyxl.Workbook().save(run06)
    p8aj = None if ajustes is None else {"fuente_b0": fuente_b0 if fuente_b0 is not None else T55._fuente_b0(),
                                         "ajustes": ajustes}
    return A.ejecutar_p8_efectivo(_p8m(T55._material(fuente)), P8, P5, "dsn", run06, _ds(), fuente, "H" * 64,
                                  {"diferencias": []}, p8aj)


def _est(ev, rid):
    return next(r["estado"] for r in ev["resultados"] if r["id"] == rid)


# ------------------------------------------------------------------ A. ajustes_p8
def test_a_ajustes_p8_altas_bajas_y_apartadas_por_contenedor():
    deltas = [{"contenedor": GA, "clave": "n1", "tipo": "SOLO_SHEET"}, {"contenedor": GA, "clave": "n2", "tipo": "SOLO_SHEET"},
              {"contenedor": CM, "clave": "b1", "tipo": "SOLO_SNAPSHOT"}, {"contenedor": GA, "clave": "m", "tipo": "MODIFICADA"}]
    comb = {GA: {"G1": 0, "n1": 0, "n2": 0}, CM: {"M1": 0}}
    r = A.ajustes_p8({"b0": 1}, comb, deltas, {f"{GA}/G1", f"{GA}/n1", "otra/ajena"})
    assert r["fuente_b0"] == {"b0": 1}
    assert r["ajustes"] == {"altas": {GA: 2}, "bajas": {CM: 1}, "apartadas": {GA: 2}}


def test_a_sin_deltas_ni_apartadas_los_ajustes_son_cero():
    assert A.ajustes_p8({}, {GA: {"G1": 0}}, [], set())["ajustes"] == {"altas": {}, "bajas": {}, "apartadas": {}}


# ------------------------------------------------------------------ B. con la variante
def _fuente_con_alta():
    f = T55._fuente_b0()
    f[GA] = dict(f[GA], G3={})
    return f


def test_b_con_ajustes_el_esperado_sigue_a_la_fuente_efectiva_y_sin_ajustes_es_el_de_b0(monkeypatch, tmp_path):
    f = _fuente_con_alta()
    aj = {"altas": {GA: 1}, "bajas": {}, "apartadas": {}}
    con = _correr(monkeypatch, tmp_path, f, aj)
    assert _est(con, "R03") == "PASS" and con["coherencia_ef01"]["estado"] == "PASS" and con["variante_p8"]
    sin = _correr(monkeypatch, tmp_path, f, None)               # camino 0.14.0: constantes de B0 (2501)
    assert _est(sin, "R03") == "FAIL" and "variante_p8" not in sin and "coherencia_ef01" not in sin


def test_b_declara_origen_y_aceptaciones_de_r10_y_r26(monkeypatch, tmp_path):
    ev = _correr(monkeypatch, tmp_path, T55._fuente_b0(), T55.CERO)
    assert "R10" in ev["aceptaciones_p8"] and "T-P8V-01" in ev["aceptaciones_p8"]["R10"]
    assert "R26" in ev["aceptaciones_p8"] and "T-P8V-03" in ev["aceptaciones_p8"]["R26"]
    assert set(ev["esperados_origen"]) >= {"R03", "R04", "R09", "R10", "R11", "R15", "R16"}


def test_b_el_modulo_certificado_queda_intacto(monkeypatch, tmp_path):
    antes = dict(P8.BASE)
    _correr(monkeypatch, tmp_path, _fuente_con_alta(), {"altas": {GA: 1}, "bajas": {}, "apartadas": {}})
    assert P8.BASE == antes and P8.BASE["R03"] == 2501


# ------------------------------------------------------------------ C. EF-01
def test_c_fuente_incoherente_con_los_ajustes_no_supera(monkeypatch, tmp_path):
    f = T55._fuente_b0()                                        # sin alta en la fuente...
    ev = _correr(monkeypatch, tmp_path, f, {"altas": {GA: 1}, "bajas": {}, "apartadas": {}})   # ...pero se declara una
    assert ev["coherencia_ef01"]["estado"] == "FAIL" and ev["veredicto"] == "NO_SUPERADO"
    assert any(r["id"] == "EF-01" and r["estado"] == "FAIL" for r in ev["resultados"])   # cuenta como una regla mas


def test_c_ef01_en_pass_no_basta_si_hay_fail_de_otra_regla(monkeypatch, tmp_path):
    ev = _correr(monkeypatch, tmp_path, T55._fuente_b0(), T55.CERO)
    assert ev["coherencia_ef01"]["estado"] == "PASS"
    assert (ev["veredicto"] == "SUPERADO") == (ev["resumen"]["FAIL"] == 0 and ev["resumen"]["PENDIENTE_FASE"] == 0
                                                  and not ev["igualdad_material"])


def test_c_la_igualdad_material_sigue_mandando(monkeypatch, tmp_path):
    import openpyxl
    monkeypatch.setattr("psycopg.connect", lambda dsn, **k: _Con())
    f = T55._fuente_b0()
    run06 = tmp_path / "RUN06.xlsx"
    openpyxl.Workbook().save(run06)
    ev = A.ejecutar_p8_efectivo(_p8m(T55._material(f), {"t": {"faltan": 1}}), P8, P5, "dsn", run06, _ds(), f, "H" * 64,
                                {"diferencias": []}, {"fuente_b0": T55._fuente_b0(), "ajustes": T55.CERO})
    assert ev["veredicto"] == "NO_SUPERADO"


# ------------------------------------------------------------------ E. cargar entrega los ajustes
def test_e_cargar_pasa_a_p8_los_ajustes_de_preparar_efectiva(tmp_path, monkeypatch):
    T47 = importlib.import_module("test_rv3_047_rv3bis_carga_efectiva")
    A2, ds, fuente, ll = T47._cargar_completo(tmp_path, monkeypatch)
    pasado = {}
    monkeypatch.setattr(A2, "ejecutar_p8_efectivo", lambda *a: pasado.setdefault("a", a) and
                        {"veredicto": "SUPERADO", "resumen": {"PASS": 1, "DELTA_CLASIFICADO": 0, "FAIL": 0, "PENDIENTE_FASE": 0}})
    orig = A2.preparar_efectiva
    marca = {"fuente_b0": {"B0": 1}, "ajustes": {"altas": {}, "bajas": {}, "apartadas": {}}}
    monkeypatch.setattr(A2, "preparar_efectiva", lambda hoja: (lambda t: (*t[:4], {"_p8": marca}))(orig(hoja)))
    A2.cargar("r", "H" * 64, "hoja.csv")
    assert pasado["a"][-1] is marca
