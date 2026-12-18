# ============================================================
# GAPTO MOBILE 2027
# Fichero: test_332_f06_t4_p1_presupuestos_g5.py
# Ruta: tests/api/test_332_f06_t4_p1_presupuestos_g5.py
# Descripcion: F06 T4 · P1 local (mandato 44b5aea1…; DICTAMEN_T4_TRANSICION Q6 B/C, AJ-TR-T4-06 y AJ-TR-T4-18).
#   Discriminantes DETERMINISTAS, con escala temporal reducida (decimas de segundo) y SIN base de datos, de los
#   presupuestos instrumentales de test_295 (`intercalar`, `_pausa`, `cancelar_y_limpiar`, `presupuesto_vigilado`):
#     - cada presupuesto se respeta (llegada, contencion, retencion, fin, limpieza)       -> M-G5-01a..d;
#     - alcanzar la barrera de llegada es exigido                                          -> M-G5-02;
#     - hilo vivo, resultado ausente o excepcion no propagada son fallo del arnes          -> M-G5-03a..c;
#     - configurar el presupuesto no altera PLAZO_CLASE_S ni LOCK_TIMEOUT_CLASE_MS         -> M-G5-04a/b;
#     - los tiempos efectivos quedan registrados (tambien si la intercalacion falla).
#   Las operaciones A y B son funciones sinteticas; la pausa de A es la real (`_pausa`) con una sesion simulada.
#   deadlocks/foto_locks/_claves_advisory/esperar_bloqueado se sustituyen por dobles: no se abre ninguna conexion.
#   Corre en la suite general de tests/api (no depende de GAPTO_F06HIP_CONCURRENCIA).
# Version: 0.1.0 (F06 T4 · P1 local)
# ============================================================
from __future__ import annotations

import json
import threading
import time

import pytest

import test_295_f06_01h_concurrencia_serial as t295
from app.core import peticion as pet

A, B = t295.A, t295.B
#: referencia de los plazos contractuales tal como los deja el codigo (este proceso no los toca)
CONTRACTUALES = {"PLAZO_CLASE_S": {"A": 8.0, "B": 40.0}, "LOCK_TIMEOUT_CLASE_MS": {"A": 3000, "B": 0}}
TODAS = {v: "5" for v, _ in t295.VARIABLES_PRESUPUESTO.values()}


@pytest.fixture(autouse=True)
def contractuales_intactos():
    """Cada test deja los plazos contractuales como estaban (y si algo los altero, se restauran y el test falla):
    una alteracion no se arrastra de un test a otro ni enmascara la causa de muerte de M-G5-04."""
    plazo, lock = dict(pet.PLAZO_CLASE_S), dict(pet.LOCK_TIMEOUT_CLASE_MS)
    yield
    despues = t295.contractuales()
    pet.PLAZO_CLASE_S.clear()
    pet.PLAZO_CLASE_S.update(plazo)
    pet.LOCK_TIMEOUT_CLASE_MS.clear()
    pet.LOCK_TIMEOUT_CLASE_MS.update(lock)
    assert despues == {"PLAZO_CLASE_S": plazo, "LOCK_TIMEOUT_CLASE_MS": lock}, f"el test altero un plazo contractual: {despues}"


class SesionSimulada:
    def __init__(self, app: str):
        self.app = app

    def uno(self, sql, params=()):
        assert sql == "SELECT current_setting('application_name')", sql
        return (self.app,)


def presupuesto(**kw) -> t295.Presupuesto:
    base = {"llegada_s": 5.0, "retencion_s": 5.0, "contencion_s": 5.0, "fin_s": 5.0, "limpieza_s": 5.0}
    base.update(kw)
    return t295.Presupuesto(**base, origen={"test": "test_332"})


@pytest.fixture
def escena(monkeypatch):
    """Arnes de test_295 sin base: dobles de las lecturas de pg_* y presupuesto fijado por cada test."""
    monkeypatch.setattr(t295, "deadlocks", lambda: 0)
    monkeypatch.setattr(t295, "foto_locks", lambda: [])
    monkeypatch.setattr(t295, "_claves_advisory", lambda: {})
    monkeypatch.setattr(t295, "esperar_bloqueado", lambda nombre, limite=20.0: None)
    monkeypatch.delenv("GAPTO_F06HIP_EVIDENCIA", raising=False)
    monkeypatch.setattr(t295, "VIGENTE", {})
    for coleccion in (t295.PAUSAS, t295.HILOS, t295.RETENCIONES_AGOTADAS, t295.REINTENTOS):
        coleccion.clear()

    def fijar(p: t295.Presupuesto) -> t295.Presupuesto:
        t295.VIGENTE.update(p=p, contractuales=t295.contractuales())
        return p
    yield fijar
    for _, sigue in t295.PAUSAS.values():
        sigue.set()
    for t in list(t295.HILOS):
        t.join(5)
    t295.PAUSAS.clear()
    t295.HILOS.clear()
    t295.RETENCIONES_AGOTADAS.clear()


def op_a(retraso_llegada: float = 0.0, tras_soltar: float = 0.0, llega: bool = True, resultado="a"):
    """Operacion A sintetica: tarda `retraso_llegada`, se detiene en la pausa REAL de test_295 (si `llega`) y, una vez
    soltada, tarda `tras_soltar` en «confirmar»."""
    def fa():
        time.sleep(retraso_llegada)
        if llega:
            t295._pausa(SesionSimulada(A))
        time.sleep(tras_soltar)
        return resultado
    return fa


def op_b(duracion: float = 0.0, resultado="b", lanza: BaseException | None = None):
    def fb():
        time.sleep(duracion)
        if lanza is not None:
            raise lanza
        return resultado
    return fb


# ------------------------------------------------------------------ configuracion
def test_presupuesto_por_defecto_son_los_valores_de_la_version_anterior():
    p = t295.configurar_presupuesto({})
    assert p.valores() == {"llegada_s": 90.0, "retencion_s": 90.0, "contencion_s": 30.0, "fin_s": 90.0,
                           "limpieza_s": 90.0}
    assert set(p.origen.values()) == {"defecto"}


def test_presupuesto_desde_el_entorno_un_parametro_por_concepto():
    entorno = {"GAPTO_F06HIP_BARRERA_LLEGADA_S": "700", "GAPTO_F06HIP_RETENCION_S": "701",
               "GAPTO_F06HIP_CONTENCION_S": "702", "GAPTO_F06HIP_FIN_S": "703", "GAPTO_F06HIP_LIMPIEZA_S": "704"}
    p = t295.configurar_presupuesto(entorno)
    assert p.valores() == {"llegada_s": 700.0, "retencion_s": 701.0, "contencion_s": 702.0, "fin_s": 703.0,
                           "limpieza_s": 704.0}
    assert p.origen["fin_s"] == "GAPTO_F06HIP_FIN_S"


@pytest.mark.parametrize("valor", ["", " ", "abc", "0", "-1", "inf", "nan"])
def test_presupuesto_invalido_falla_cerrado(valor):
    with pytest.raises(ValueError, match="GAPTO_F06HIP_FIN_S"):
        t295.configurar_presupuesto({"GAPTO_F06HIP_FIN_S": valor})


def test_m_g5_04_configurar_no_altera_plazo_contractual_ni_lock_timeout():
    """M-G5-04a/b: el presupuesto instrumental (incluso con todas las variables presentes) no toca el deadline por
    clase ni el lock_timeout por clase; la vigilancia de `presupuesto_vigilado` lo detecta si ocurre."""
    antes = t295.contractuales()
    assert antes == CONTRACTUALES, antes
    p, ref = t295.presupuesto_vigilado(TODAS)
    assert ref == CONTRACTUALES and t295.contractuales() == CONTRACTUALES, t295.contractuales()
    assert p.valores()["fin_s"] == 5.0


def test_vigilancia_detecta_un_plazo_contractual_alterado(monkeypatch):
    """La vigilancia es efectiva: si algo cambia un plazo contractual al configurar, presupuesto_vigilado falla."""
    original = t295.configurar_presupuesto

    def con_efecto(entorno=None):
        p = original(entorno)
        monkeypatch.setitem(pet.LOCK_TIMEOUT_CLASE_MS, "B", 3000)
        return p
    monkeypatch.setattr(t295, "configurar_presupuesto", con_efecto)
    with pytest.raises(AssertionError, match="altero un plazo contractual"):
        t295.presupuesto_vigilado({})


def test_intercalar_rechaza_contractuales_cambiados_tras_configurar(escena, monkeypatch):
    escena(presupuesto())
    monkeypatch.setitem(pet.PLAZO_CLASE_S, "B", 3600.0)
    with pytest.raises(AssertionError):
        t295.intercalar("X", op_a(), op_b(), espera=None)


# ------------------------------------------------------------------ caso nominal y registro
def test_intercalacion_nominal_y_registro_de_tiempos(escena, monkeypatch, tmp_path):
    monkeypatch.setenv("GAPTO_F06HIP_EVIDENCIA", str(tmp_path))
    escena(presupuesto())
    t = t295.intercalar("NOMINAL", op_a(), op_b(), espera=None)
    assert t["A"] == ("OK", "'a'") and t["B"] == ("OK", "'b'") and t["vivos"] == [], t
    assert t["presupuesto"]["fin_s"] == 5.0
    assert {"llegada_s", "retencion_a_s", "fin_A_s", "fin_B_s", "observacion_b_s"} <= set(t["tiempos_instrumentales"])
    escena(presupuesto(llegada_s=0.3))
    with pytest.raises(AssertionError):
        t295.intercalar("FALLA", op_a(llega=False), op_b(), espera=None)   # A termina sin llegar a la pausa
    limpieza = t295.cancelar_y_limpiar()
    filas = [json.loads(x) for x in (tmp_path / "tiempos_instrumentales.jsonl").read_text(encoding="utf-8").splitlines()]
    assert [f["desenlace"] for f in filas if f["fase"] == "intercalar"] == [
        "TERMINADA", "FALLO_DEL_ARNES: FALLA: A no llego a su punto de pausa en 0.3 s ({'r': 'a'})"], filas
    assert filas[0]["contractuales"] == CONTRACTUALES and filas[0]["presupuesto"]["llegada_s"] == 5.0
    assert filas[-1]["fase"] == "limpieza" and filas[-1]["vivos"] == [] and limpieza["hilos"] >= 1


# ------------------------------------------------------------------ M-G5-01: cada parametro se respeta
def test_m_g5_01a_llegada_respeta_su_presupuesto(escena):
    """A llegaria a los 1,0 s; con llegada_s = 0,2 el arnes tiene que fallar a los 0,2 s (un plazo fijo no falla)."""
    escena(presupuesto(llegada_s=0.2))
    t0 = time.monotonic()
    with pytest.raises(AssertionError, match=r"A no llego a su punto de pausa en 0\.2 s"):
        t295.intercalar("M01a", op_a(retraso_llegada=1.0), op_b(), espera=None)
    assert time.monotonic() - t0 < 0.9


def test_m_g5_01b_fin_respeta_su_presupuesto(escena):
    """A tarda 2 s en confirmar tras soltarla; con fin_s = 0,3 el arnes falla por hilo vivo (un join fijo esperaria)."""
    escena(presupuesto(fin_s=0.3))
    with pytest.raises(AssertionError, match=r"vivo\(s\) tras fin_s = 0\.3 s"):
        t295.intercalar("M01b", op_a(tras_soltar=2.0), op_b(), espera=None)


def test_m_g5_01c_contencion_respeta_su_presupuesto(escena, monkeypatch):
    """B queda en Lock a los 1,0 s; con contencion_s = 0,2 la barrera de contencion falla (un limite fijo no)."""
    escena(presupuesto(contencion_s=0.2))
    bloqueado = threading.Event()

    def esperar(nombre, limite=20.0):
        if not bloqueado.wait(limite):
            raise AssertionError(f"{nombre} no llego a la barrera")
    monkeypatch.setattr(t295, "esperar_bloqueado", esperar)

    def fb():
        time.sleep(1.0)
        bloqueado.set()
        return "b"
    with pytest.raises(AssertionError, match="no llego a la barrera"):
        t295.intercalar("M01c", op_a(), fb, espera=True)


def test_m_g5_01d_retencion_respeta_su_presupuesto(escena, monkeypatch):
    """La observacion de B tarda 1,0 s; con retencion_s = 0,2 A se suelta sola antes: el arnes lo detecta y falla
    (la intercalacion ya no es la del caso). Con una retencion fija A esperaria y no habria fallo."""
    escena(presupuesto(retencion_s=0.2))
    monkeypatch.setattr(t295, "esperar_bloqueado", lambda nombre, limite=20.0: time.sleep(1.0))
    with pytest.raises(AssertionError, match=r"retencion agotada \(0\.2 s\)"):
        t295.intercalar("M01d", op_a(), op_b(), espera=True)


# ------------------------------------------------------------------ M-G5-02: la barrera de llegada es exigida
def test_m_g5_02_sin_llegada_a_la_pausa_es_fallo(escena):
    """A termina sin alcanzar su punto de pausa: el arnes tiene que fallar, no seguir con B."""
    escena(presupuesto(llegada_s=0.3))
    with pytest.raises(AssertionError, match="A no llego a su punto de pausa"):
        t295.intercalar("M02", op_a(llega=False), op_b(), espera=None)


# ------------------------------------------------------------------ M-G5-03: fail-closed del fin
def test_m_g5_03a_hilo_vivo_es_fallo_explicito(escena):
    escena(presupuesto(fin_s=0.2))
    with pytest.raises(AssertionError, match=r"hilo\(s\) \['B'\] vivo\(s\)"):
        t295.intercalar("M03a", op_a(), op_b(duracion=1.5), espera=True)


@pytest.mark.filterwarnings("ignore::pytest.PytestUnhandledThreadExceptionWarning")
def test_m_g5_03b_resultado_ausente_es_fallo_explicito(escena):
    """B muere sin resultado ni excepcion registrada (SystemExit no es Exception): fallo explicito, no KeyError."""
    escena(presupuesto())
    with pytest.raises(AssertionError, match=r"resultado ausente en \['B'\]"):
        t295.intercalar("M03b", op_a(), op_b(lanza=SystemExit(3)), espera=None)


def test_m_g5_03c_excepcion_se_propaga_al_resultado(escena):
    escena(presupuesto())
    t = t295.intercalar("M03c", op_a(), op_b(lanza=ValueError("boom")), espera=None, hilo=t295.en_hilo_exc)
    assert t["B"][0] == "EXC" and "ValueError: boom" in t["B"][1], t
    assert t["A"] == ("OK", "'a'"), t


# ------------------------------------------------------------------ limpieza
def test_limpieza_respeta_su_presupuesto_y_falla_con_hilos_vivos(escena):
    escena(presupuesto(limpieza_s=0.2))
    rezagado = threading.Thread(target=time.sleep, args=(1.0,), daemon=True, name="rezagado")
    rezagado.start()
    t295.HILOS.append(rezagado)
    t0 = time.monotonic()
    with pytest.raises(pytest.fail.Exception, match=r"limpieza: hilos vivos tras 0\.2 s: \['rezagado'\]"):
        t295.cancelar_y_limpiar()
    assert time.monotonic() - t0 < 0.9
