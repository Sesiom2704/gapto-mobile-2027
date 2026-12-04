# ============================================================
# GAPTO MOBILE 2027
# Fichero: test_335_f06_t4_sonda_a1_terminacion.py
# Ruta: tests/api/test_335_f06_t4_sonda_a1_terminacion.py
# Descripcion: F06 T4 · T4-CIERRE-B (mandato e2253e27…; DICTAMEN_T4C_G8_Y_M2_W5 AJ-2): SONDA A1 del corte de sesion,
#   superficie de Neon en lugar de test_328 (G8: «NEON — NO EJERCITABLE POR LATENCIA DEL MONTAJE», receptor
#   DEU-AJ05-HOST). Misma ruta de conexion que el montaje (h.dsn(): GAPTO_TEST_DATABASE_URL, conexion directa del
#   driver, sin pooler) y dos sesiones PROPIAS del test:
#     - OBJETIVO: fija `application_name` con un UUID unico, lee su PID REAL con pg_backend_pid() en su propia conexion,
#       abre transaccion y queda BLOQUEADO esperando un advisory que retiene la observadora (estado de espera/bloqueo
#       que exige A1, vinculado al mismo backend durante toda la ventana);
#     - OBSERVADORA: retiene el advisory y, justo antes del corte, ACREDITA el objetivo en una sola lectura: el PID
#       existe en ESTA base, `application_name` = la marca, `backend_start` = el leido al montar, rol de sesion = el
#       esperado, es el UNICO backend con esa marca y esta bloqueado POR la observadora (pg_blocking_pids). Cualquier
#       discrepancia -> ABORTA sin invocar la terminacion. Si todo cuadra: pg_terminate_backend condicional (pid +
#       backend_start + marca en la misma sentencia).
#   Positivo: la sesion objetivo se pierde (su conexion queda rota, sin reconexion automatica del driver) y la
#   observadora sigue en su backend original (mismo PID y backend_start). Negativos (uno por guarda, expectativa
#   perturbada): abortan con 0 terminaciones y las dos sesiones intactas. Evidencia JSON opcional en
#   GAPTO_T4_SONDA_EVIDENCIA. Base desechable.
# Version: 0.1.0 (F06 T4 · T4-CIERRE-B H4)
# ============================================================

from __future__ import annotations

import json
import os
import pathlib
import threading
import time
import uuid
from dataclasses import dataclass, field

import psycopg
import pytest

import vs01_api_helpers as h


class NoAcreditado(AssertionError):
    """La observadora no acredita el objetivo: no se termina nada."""


@dataclass
class Montaje:
    marca: str
    clave: int
    objetivo: psycopg.Connection
    observadora: psycopg.Connection
    pid_objetivo: int
    backend_start_objetivo: object
    pid_observadora: int
    backend_start_observadora: object
    rol: str
    base: str
    espera: threading.Thread
    resultado: dict = field(default_factory=dict)


def montar() -> Montaje:
    marca = f"t335-{uuid.uuid4()}"
    clave = int(uuid.uuid4().int % 2_000_000_000)
    obs = psycopg.connect(h.dsn(), autocommit=True)
    obs.execute("SELECT set_config('application_name', %s, false)", (f"t335-obs-{uuid.uuid4()}",))
    pid_obs, bs_obs = obs.execute("SELECT pg_backend_pid(), backend_start FROM pg_stat_activity "
                                  "WHERE pid = pg_backend_pid()").fetchone()
    obs.execute("SELECT pg_advisory_lock(%s)", (clave,))                       # retenido por la observadora
    obj = psycopg.connect(h.dsn(), autocommit=False)
    obj.execute("SELECT set_config('application_name', %s, false)", (marca,))
    pid, rol, base = obj.execute("SELECT pg_backend_pid(), session_user::text, current_database()").fetchone()
    bs = obs.execute("SELECT backend_start FROM pg_stat_activity WHERE pid = %s", (pid,)).fetchone()[0]
    res: dict = {}

    def esperar_lock():
        try:
            obj.execute("SELECT pg_advisory_xact_lock(%s)", (clave,))           # BLOQUEADO por la observadora
            res["termino"] = "lock obtenido"
        except Exception as exc:  # noqa: BLE001 - el corte es el desenlace esperado del positivo
            res["termino"] = type(exc).__name__

    hilo = threading.Thread(target=esperar_lock, daemon=True)
    hilo.start()
    m = Montaje(marca, clave, obj, obs, pid, bs, pid_obs, bs_obs, rol, base, hilo, res)
    fin = time.monotonic() + 15
    while time.monotonic() < fin and not bloqueado_por_observadora(m):
        time.sleep(0.05)
    assert bloqueado_por_observadora(m), "el objetivo no llego a quedar bloqueado por la observadora"
    return m


def bloqueado_por_observadora(m: Montaje) -> bool:
    return bool(m.observadora.execute("SELECT %s = ANY(pg_blocking_pids(%s))",
                                      (m.pid_observadora, m.pid_objetivo)).fetchone()[0])


def acreditar_y_cortar(m: Montaje, esperado: dict) -> dict:
    """AJ-2: acreditacion inmediatamente antes del corte; ante cualquier discrepancia, aborta sin terminar."""
    o = m.observadora
    fila = o.execute("SELECT pid, application_name, backend_start, datname, usename::text, "
                     "       %s = ANY(pg_blocking_pids(pid)), "
                     "       (SELECT count(*) FROM pg_stat_activity x WHERE x.application_name = a.application_name) "
                     "  FROM pg_stat_activity a WHERE a.pid = %s", (m.pid_observadora, esperado["pid"])).fetchone()
    if fila is None:
        raise NoAcreditado("el PID no existe")
    pid, marca, bs, base, rol, bloqueado, con_marca = fila
    if marca != esperado["marca"]:
        raise NoAcreditado("application_name distinto")
    if bs != esperado["backend_start"]:
        raise NoAcreditado("backend_start distinto")
    if base != esperado["base"]:
        raise NoAcreditado("base distinta")
    if rol != esperado["rol"]:
        raise NoAcreditado("rol distinto")
    if con_marca != 1:
        raise NoAcreditado("la marca no es exclusiva del montaje")
    if not bloqueado:
        raise NoAcreditado("el objetivo no esta bloqueado por la observadora")
    cortado = o.execute("SELECT pg_terminate_backend(pid, 5000) FROM pg_stat_activity "
                        "WHERE pid = %s AND backend_start = %s AND application_name = %s",
                        (pid, bs, marca)).fetchone()
    return {"terminado": bool(cortado and cortado[0]), "pid": pid}


def esperado_de(m: Montaje) -> dict:
    return {"pid": m.pid_objetivo, "marca": m.marca, "backend_start": m.backend_start_objetivo, "base": m.base,
            "rol": m.rol}


def desmontar(m: Montaje) -> None:
    try:
        m.observadora.execute("SELECT pg_advisory_unlock(%s)", (m.clave,))
    finally:
        m.espera.join(20)
        for c in (m.objetivo, m.observadora):
            try:
                c.close()
            except Exception:  # noqa: BLE001
                pass


def evidencia(nombre: str, datos: dict) -> None:
    carpeta = os.getenv("GAPTO_T4_SONDA_EVIDENCIA")
    if carpeta:
        p = pathlib.Path(carpeta)
        p.mkdir(parents=True, exist_ok=True)
        (p / f"{nombre}.json").write_text(json.dumps(datos, indent=1, default=str), encoding="utf-8")


def test_sonda_a1_positivo_objetivo_cortado_y_observadora_intacta():
    m = montar()
    try:
        r = acreditar_y_cortar(m, esperado_de(m))
        assert r["terminado"] is True
        m.espera.join(20)
        assert m.resultado.get("termino") not in (None, "lock obtenido"), m.resultado      # la sesion se perdio
        assert m.objetivo.broken or m.objetivo.closed                                    # sin reconexion automatica
        with pytest.raises(psycopg.Error):
            m.objetivo.execute("SELECT 1")
        pid, bs = m.observadora.execute("SELECT pg_backend_pid(), backend_start FROM pg_stat_activity "
                                        "WHERE pid = pg_backend_pid()").fetchone()
        assert (pid, bs) == (m.pid_observadora, m.backend_start_observadora)             # observadora intacta
        assert m.observadora.execute("SELECT count(*) FROM pg_stat_activity WHERE pid = %s",
                                     (m.pid_objetivo,)).fetchone()[0] == 0
        evidencia("positivo", {"pid_objetivo": m.pid_objetivo, "pid_observadora": m.pid_observadora,
                               "termino_objetivo": m.resultado.get("termino"), "base": m.base, "rol": m.rol})
    finally:
        desmontar(m)


PERTURBACIONES = {
    "pid_inexistente": lambda e: {**e, "pid": 2_147_480_000},
    "marca_distinta": lambda e: {**e, "marca": e["marca"] + "-x"},
    "backend_start_distinto": lambda e: {**e, "backend_start": None},
    "base_distinta": lambda e: {**e, "base": e["base"] + "_x"},
    "rol_distinto": lambda e: {**e, "rol": e["rol"] + "_x"},
}


@pytest.mark.parametrize("caso", sorted(PERTURBACIONES))
def test_sonda_a1_negativo_destino_no_acreditado_cero_terminaciones(caso):
    m = montar()
    try:
        with pytest.raises(NoAcreditado):
            acreditar_y_cortar(m, PERTURBACIONES[caso](esperado_de(m)))
        assert bloqueado_por_observadora(m)                                              # objetivo intacto y esperando
        assert m.observadora.execute("SELECT count(*) FROM pg_stat_activity WHERE pid = %s",
                                     (m.pid_objetivo,)).fetchone()[0] == 1
        evidencia(f"negativo_{caso}", {"pid_objetivo": m.pid_objetivo, "terminaciones": 0})
    finally:
        desmontar(m)
    assert m.resultado.get("termino") == "lock obtenido"                                 # sigue vivo hasta el final


def test_sonda_a1_negativo_marca_no_exclusiva():
    m = montar()
    intrusa = psycopg.connect(h.dsn(), autocommit=True)
    try:
        intrusa.execute("SELECT set_config('application_name', %s, false)", (m.marca,))
        with pytest.raises(NoAcreditado, match="exclusiva"):
            acreditar_y_cortar(m, esperado_de(m))
        assert bloqueado_por_observadora(m)
    finally:
        intrusa.close()
        desmontar(m)
    assert m.resultado.get("termino") == "lock obtenido"


def test_sonda_a1_negativo_objetivo_no_bloqueado():
    m = montar()
    try:
        m.observadora.execute("SELECT pg_advisory_unlock(%s)", (m.clave,))             # deja de bloquearlo
        m.espera.join(20)
        assert m.resultado.get("termino") == "lock obtenido"
        with pytest.raises(NoAcreditado, match="bloqueado"):
            acreditar_y_cortar(m, esperado_de(m))
        assert m.observadora.execute("SELECT count(*) FROM pg_stat_activity WHERE pid = %s",
                                     (m.pid_objetivo,)).fetchone()[0] == 1               # 0 terminaciones
    finally:
        m.objetivo.rollback()
        for c in (m.objetivo, m.observadora):
            c.close()
