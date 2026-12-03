# ============================================================
# GAPTO MOBILE 2027
# Fichero: test_333_f06_t4_p1bis_paralelo_c06a.py
# Ruta: tests/api/test_333_f06_t4_p1bis_paralelo_c06a.py
# Descripcion: F06 T4 · P1-bis (mandato 089f80d4…; DICTAMEN_T4_NEON_H2 AJ-NEON-T4-05 y AJ-NEON-T4-07).
#   Discriminantes DETERMINISTAS, con escala temporal reducida y SIN base de datos, del arnes `_en_paralelo` de
#   test_314 que usan c06a y c06b:
#     - el presupuesto es ACUMULADO por escenario y respeta su parametro                 -> M-C06A-01, M-C06A-01b;
#     - hilo vivo tras el presupuesto = fallo explicito                                   -> M-C06A-02a;
#     - resultado ausente = fallo explicito (nunca KeyError)                              -> M-C06A-02b;
#     - la excepcion del hilo se propaga tal cual                                         -> M-C06A-03;
#     - configurar el presupuesto no altera plazos contractuales ni el deadline           -> M-C06A-04;
#     - la limpieza espera a los trabajadores (no quedan hilos vivos al fallar)           -> M-C06A-05;
#     - el solape de c06a se exige (un replay secuencial no cuenta)                       -> M-C06A-06;
#     - configuracion fail-closed y registro de tiempos.
#   Ademas acredita que c06a INVOCA efectivamente esas guardas (_en_paralelo con marcas y _solape).
#   Corre en la suite general de tests/api.
# Version: 0.1.0 (F06 T4 · P1-bis)
# ============================================================
from __future__ import annotations

import inspect
import json
import threading
import time

import pytest

import test_314_f06_t4_aj05_plazos_desenlaces as t314
from app.core import peticion as pet

FIN, LIMPIEZA = t314.VARIABLE_FIN_PARALELO, t314.VARIABLE_LIMPIEZA_PARALELO


ESCALARES = ("MINIMO_PARA_INTENTO_S", "MARGEN_TRANSACTION_TIMEOUT_S", "TOLERANCIA_DEADLINE_S", "PLANTILLAS_CLASE_B")


@pytest.fixture(autouse=True)
def contractuales_intactos():
    """Restaura TODOS los plazos contractuales y parametros del deadline tras cada test y falla si alguno cambio: una
    alteracion no se arrastra de un test a otro ni enmascara la causa de muerte de M-C06A-04."""
    antes = t314.contractuales_paralelo()
    plazo, lock = dict(pet.PLAZO_CLASE_S), dict(pet.LOCK_TIMEOUT_CLASE_MS)
    escalares = {n: getattr(pet, n) for n in ESCALARES}
    yield
    despues = t314.contractuales_paralelo()
    pet.PLAZO_CLASE_S.clear()
    pet.PLAZO_CLASE_S.update(plazo)
    pet.LOCK_TIMEOUT_CLASE_MS.clear()
    pet.LOCK_TIMEOUT_CLASE_MS.update(lock)
    for n, v in escalares.items():
        setattr(pet, n, v)
    assert despues == antes, f"el test altero un plazo contractual: {despues}"


@pytest.fixture
def entorno(monkeypatch):
    monkeypatch.delenv("GAPTO_F06AJ05_EVIDENCIA", raising=False)
    monkeypatch.delenv(FIN, raising=False)
    monkeypatch.delenv(LIMPIEZA, raising=False)
    return monkeypatch


def dormir(s, valor="OK", evento=None):
    def f():
        if evento is not None:
            evento.wait(s)
        else:
            time.sleep(s)
        return valor
    return f


# ------------------------------------------------------------------ configuracion
def test_presupuesto_por_defecto_y_desde_el_entorno():
    assert t314.presupuesto_paralelo({}) == {"fin_s": 120.0, "limpieza_s": 120.0}
    assert t314.presupuesto_paralelo({FIN: "600", LIMPIEZA: "30"}) == {"fin_s": 600.0, "limpieza_s": 30.0}


@pytest.mark.parametrize("valor", ["", "abc", "nan", "inf", "-inf", "-1", "0", "0.5", "0.8"])
def test_configuracion_fail_closed(valor):
    with pytest.raises(ValueError):
        t314.presupuesto_paralelo({FIN: valor}, retardo=0.8)


@pytest.mark.parametrize("valor", ["", "abc", "nan", "-1", "0"])
def test_limpieza_fail_closed(valor):
    with pytest.raises(ValueError):
        t314.presupuesto_paralelo({LIMPIEZA: valor})


def test_m_c06a_04_configurar_no_altera_plazos_ni_deadline(entorno):
    entorno.setenv(FIN, "2")
    antes = t314.contractuales_paralelo()
    ra, rb = t314._en_paralelo(dormir(0.05), dormir(0.05), retardo=0.02, nombre="neutral")
    assert (ra, rb) == ("OK", "OK") and t314.contractuales_paralelo() == antes


# ------------------------------------------------------------------ presupuesto acumulado
def test_m_c06a_01_fin_respeta_su_parametro(entorno):
    """Con 0,5 s de presupuesto, un hilo que tarda 1,5 s falla. Ignorar el parametro (120 s) no fallaria."""
    entorno.setenv(FIN, "0.5")
    entorno.setenv(LIMPIEZA, "3")
    suelta = threading.Event()
    threading.Timer(1.5, suelta.set).start()
    with pytest.raises(AssertionError, match=r"vivo\(s\) tras el presupuesto acumulado 0\.5 s"):
        t314._en_paralelo(dormir(5, evento=suelta), dormir(0.01), retardo=0.05, nombre="m01")


def test_m_c06a_01b_presupuesto_acumulado_no_por_hilo(entorno):
    """A termina en 0,5 s y B en ~1,0 s desde el inicio: con 0,8 s ACUMULADOS B sigue vivo (fallo); con un join
    de 0,8 s por hilo, B terminaria y pasaria."""
    entorno.setenv(FIN, "0.8")
    entorno.setenv(LIMPIEZA, "3")
    with pytest.raises(AssertionError, match=r"\['b'\] vivo\(s\) tras el presupuesto acumulado 0\.8 s"):
        t314._en_paralelo(dormir(0.5), dormir(0.9), retardo=0.1, nombre="m01b")


# ------------------------------------------------------------------ fallos explicitos
def test_m_c06a_02a_hilo_vivo_es_fallo_explicito(entorno):
    entorno.setenv(FIN, "0.3")
    entorno.setenv(LIMPIEZA, "0.05")
    suelta = threading.Event()
    try:
        with pytest.raises(AssertionError, match=r"\['a'\] vivo\(s\) tras el presupuesto acumulado"):
            t314._en_paralelo(dormir(5, evento=suelta), dormir(0.01), retardo=0.05, nombre="m02a")
    finally:
        suelta.set()


def test_m_c06a_02b_resultado_ausente_es_fallo_explicito():
    with pytest.raises(AssertionError, match=r"resultado ausente en \['b'\]"):
        t314._resultados({"a": "OK"}, {}, "m02b")


def test_m_c06a_03_excepcion_del_hilo_se_propaga(entorno):
    entorno.setenv(FIN, "2")

    def falla():
        raise ZeroDivisionError("fallo propio del hilo")
    with pytest.raises(ZeroDivisionError, match="fallo propio del hilo"):
        t314._en_paralelo(falla, dormir(0.01), retardo=0.02, nombre="m03")


def test_m_c06a_05_limpieza_espera_a_los_trabajadores(entorno):
    """El hilo vence el presupuesto (0,3 s) pero termina dentro de la limpieza: al fallar ya no queda vivo."""
    entorno.setenv(FIN, "0.3")
    entorno.setenv(LIMPIEZA, "3")
    marcas = {}
    with pytest.raises(AssertionError, match=r"vivo\(s\) tras el presupuesto acumulado"):
        t314._en_paralelo(dormir(0.8), dormir(0.01), retardo=0.02, marcas=marcas, nombre="m05")
    assert "a_fin" in marcas, f"trabajador vivo tras la limpieza: {marcas}"


def test_registro_de_tiempos_tambien_al_fallar(entorno, tmp_path):
    entorno.setenv("GAPTO_F06AJ05_EVIDENCIA", str(tmp_path))
    entorno.setenv(FIN, "0.3")
    entorno.setenv(LIMPIEZA, "3")
    t314._en_paralelo(dormir(0.01), dormir(0.01), retardo=0.02, nombre="ok")
    with pytest.raises(AssertionError):
        t314._en_paralelo(dormir(0.6), dormir(0.01), retardo=0.02, nombre="ko")
    filas = [json.loads(x) for x in (tmp_path / "tiempos_instrumentales.jsonl").read_text(encoding="utf-8").splitlines()]
    assert [f["escenario"] for f in filas] == ["ok", "ko"]
    assert filas[1]["vivos_tras_fin"] == ["a"] and filas[1]["vivos_tras_limpieza"] == []
    assert filas[1]["presupuesto"] == {"fin_s": 0.3, "limpieza_s": 3.0} and len(filas[1]["restante_al_join_s"]) == 2
    assert filas[1]["restante_al_join_s"][1] < filas[1]["restante_al_join_s"][0]


# ------------------------------------------------------------------ solape (oraculo concurrente de c06a)
def test_m_c06a_06_solape_exigido():
    assert t314._solape({"a_inicio": 0.0, "b_inicio": 0.8, "a_fin": 5.0, "b_fin": 5.1})
    assert not t314._solape({"a_inicio": 0.0, "a_fin": 0.5, "b_inicio": 0.8, "b_fin": 1.0})   # secuencial
    assert not t314._solape({"a_inicio": 0.8, "b_inicio": 0.0, "a_fin": 5.0, "b_fin": 5.1})   # orden invertido


def test_solape_real_con_marcas_del_arnes(entorno):
    entorno.setenv(FIN, "3")
    marcas = {}
    t314._en_paralelo(dormir(0.5), dormir(0.05), retardo=0.1, marcas=marcas, nombre="solape")
    assert t314._solape(marcas)
    marcas2 = {}
    t314._en_paralelo(dormir(0.01), dormir(0.01), retardo=0.3, marcas=marcas2, nombre="secuencial")
    assert not t314._solape(marcas2)


# ------------------------------------------------------------------ c06a invoca efectivamente las guardas
def test_c06a_invoca_las_guardas_del_arnes():
    fuente = inspect.getsource(t314.test_c06a_reenvio_de_la_compra_de_360_con_el_primero_en_curso)
    assert "_en_paralelo(" in fuente and "marcas=marcas" in fuente and "assert _solape(marcas)" in fuente
    assert "idle in transaction" in fuente
    paralelo = inspect.getsource(t314._en_paralelo)
    for guarda in ("presupuesto_paralelo(", "contractuales_paralelo()", "_resultados(", "_registrar_tiempos("):
        assert guarda in paralelo, guarda
    assert "_en_paralelo(" in inspect.getsource(t314.test_c06b_reenvio_de_la_revision_de_360_con_el_primero_en_curso)
