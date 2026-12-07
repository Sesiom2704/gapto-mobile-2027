# ============================================================
# GAPTO MOBILE 2027
# Fichero: test_353_f06_04a_m2_b9_cierres_w5w6_serial.py
# Ruta: tests/api/test_353_f06_04a_m2_b9_cierres_w5w6_serial.py
# Descripcion: F06-04a M2 B9 (mandato 56f7f138…): DICTAMEN_M2_LOCK_PERIODO AJ-3 — W6 (y W5 cuando exista su rama
#   completa) frente a un INSERT de cierre de `cierres_mensuales`, en los DOS ordenes, con dos conexiones reales,
#   barrera y evidencia de quien bloquea a quien (pg_blocking_pids). Bateria SERIAL (GAPTO_M2_CONCURRENCIA=1).
#     orden «cierre primero»: el escritor del cierre inserta y fuerza su trigger diferido (SET CONSTRAINTS ALL
#       IMMEDIATE -> toma el advisory CIERRES) y retiene; W6 queda bloqueado POR el; el cierre confirma; W6 ve el mes
#       cerrado -> 409 CONTRATO_PERIODO_CERRADO con 0 escrituras.
#     orden «W6 primero»: W6 se retiene justo despues de COMPROBAR los periodos (advisory tomado); el cierre inserta y
#       su COMMIT queda bloqueado POR W6; W6 termina completo; el cierre confirma despues. Es la intercalacion
#       controlada «entre la comprobacion y la escritura» que mata el mutante «sin advisory» (el cierre no esperaria).
#   Oraculos: estado persistido y 0 deadlocks nuevos.
#   W5 (0.2.0): los mismos dos ordenes con la prorroga del antiguo ultimo medio mes NO congelado (enmienda RN-02) frente
#   al cierre de JUNIO de 2027 (el mes del antiguo ultimo dia): cierre primero -> 409 y 0 escrituras; W5 primero ->
#   prorroga completa (190 -> 380) y el cierre confirma despues.
# Version: 0.2.0 (F06-04a M2 W5: AJ-3 para W5)
#   0.1.0 (F06-04a M2 B9)
# ============================================================

from __future__ import annotations

import datetime as dt
import os
import threading
import time
import uuid

import psycopg
import pytest

import f05_01_helpers as fh
import f06_02_03_helpers as c
import test_342_f06_04a_m2_b3_cobro as b3
import test_352_f06_04a_m2_b8_terminacion as b8
import test_355_f06_04a_m2_w5_prorroga as b5
import vs01_api_helpers as h
from app.alquileres import periodos
from app.alquileres import prorroga as w5
from app.alquileres import terminacion as w6
from app.core.contexto import ContextoOperacion
from test_205_f05_06_m5_concurrencia_serial import Pausa, deadlocks, esperar

pytestmark = pytest.mark.skipif(os.getenv("GAPTO_M2_CONCURRENCIA") != "1",
                                reason="bateria serial fuera de la suite general (GAPTO_M2_CONCURRENCIA=1)")
ABR, FIN_ABR = dt.date(2027, 4, 1), dt.date(2027, 4, 30)


def _w6(m, resultado: dict):
    ctx = ContextoOperacion.de_usuario(m.owner, request_id=uuid.uuid4())
    datos = w6.DatosTerminacion(fecha_fin_real=dt.date(2027, 2, 28), motivo="Se va", confirmada=True)

    def correr():
        resultado["r"] = fh.unidad().ejecutar(ctx, lambda s: w6.terminar(
            s, ctx, contrato_id=m.kid, intencion_id=uuid.uuid4(), datos=datos,
            reloj=b3.x5.reloj("2027-03-01T10:00:00")), nombre="test W6")
    return correr


def _w5(m, resultado: dict):
    ctx = ContextoOperacion.de_usuario(m.owner, request_id=uuid.uuid4())
    datos = w5.DatosProrroga(nueva_fecha_fin=dt.date(2028, 6, 30), motivo="Seguimos")

    def correr():
        resultado["r"] = fh.unidad().ejecutar(ctx, lambda s: w5.prorrogar(
            s, ctx, contrato_id=m.kid, intencion_id=uuid.uuid4(), datos=datos), nombre="test W5")
    return correr


def _escritor_de_cierre(owner, desde=ABR, hasta=FIN_ABR) -> psycopg.Connection:
    """Simula el futuro escritor de cierres: INSERT del cierre de abril en una transaccion abierta."""
    k = psycopg.connect(h.dsn())
    k.execute("SELECT set_config('gapto.owner_user_id', %s, false)", (str(owner),))
    k.execute("SET ROLE gapto_owner")
    k.execute("INSERT INTO gapto.cierres_mensuales (owner_user_id, periodo_desde, periodo_hasta, cerrado_at, criterio, "
              "origen_cierre, metodologia_version, estado, version_cierre) VALUES (%s, %s, %s, now(), 'CAJA', "
              "'CALCULADO_2027', 'test-aj3', 'CERRADO', 1)", (owner, desde, hasta))
    return k


def _bloqueado_por(dsn: str, quien: int, por: int) -> bool:
    with psycopg.connect(dsn, autocommit=True) as mon:
        fila = mon.execute("SELECT %s = ANY(pg_blocking_pids(%s))", (por, quien)).fetchone()
    return bool(fila and fila[0])


def test_aj3_w6_frente_a_cierre_cierre_primero():
    m = b3.M()
    dsn = h.dsn()
    d0 = deadlocks(dsn)
    e0 = b8.estados(m)
    k = _escritor_de_cierre(m.owner)
    pid_cierre = k.execute("SELECT pg_backend_pid()").fetchone()[0]
    k.execute("SET CONSTRAINTS ALL IMMEDIATE")                 # el trigger diferido toma ya (CIERRES, owner)
    res: dict = {}
    hilo = threading.Thread(target=_w6(m, res), name="W6", daemon=True)
    hilo.start()
    pid_w6: dict = {}

    def w6_bloqueado():
        with psycopg.connect(dsn, autocommit=True) as mon:
            filas = mon.execute("SELECT pid FROM pg_stat_activity WHERE datname = current_database() "
                                "AND %s = ANY(pg_blocking_pids(pid))", (pid_cierre,)).fetchall()
        if filas:
            pid_w6["pid"] = filas[0][0]
        return bool(filas)

    assert esperar(w6_bloqueado, 30), "W6 no quedo bloqueado POR el escritor del cierre"
    k.commit()
    k.close()
    hilo.join(60)
    assert not hilo.is_alive()
    assert isinstance(res["r"], w6.Rechazo) and res["r"].codigo == "CONTRATO_PERIODO_CERRADO", res
    assert b8.fin_real(m) is None and b8.estados(m) == e0                   # 0 escrituras de W6
    assert deadlocks(dsn) - d0 == 0


def test_aj3_w6_frente_a_cierre_w6_primero_entre_comprobacion_y_escritura(monkeypatch):
    m = b3.M()
    dsn = h.dsn()
    d0 = deadlocks(dsn)
    pausa = Pausa(monkeypatch, periodos, "meses_cerrados", hilo="W6")       # tras COMPROBAR: advisory ya tomado
    res: dict = {}
    hilo = threading.Thread(target=_w6(m, res), name="W6", daemon=True)
    hilo.start()
    assert pausa.llego.wait(30), "W6 no llego a la comprobacion de periodos"
    k = _escritor_de_cierre(m.owner)
    pid_cierre = k.execute("SELECT pg_backend_pid()").fetchone()[0]
    confirmado: dict = {}

    def confirmar():
        k.commit()
        confirmado["t"] = time.monotonic()

    hc = threading.Thread(target=confirmar, name="CIERRE", daemon=True)
    hc.start()
    bloqueado = esperar(lambda: _bloqueado_por(dsn, pid_cierre, pausa.pid), 15)
    t_suelta = time.monotonic()
    pausa.sigue.set()
    hilo.join(60)
    hc.join(60)
    k.close()
    assert bloqueado, "el COMMIT del cierre NO quedo bloqueado POR W6 (sin advisory, el cierre se colaria)"
    assert confirmado["t"] > t_suelta                                       # el cierre confirma DESPUES
    assert not isinstance(res["r"], w6.Rechazo), res                        # W6 completo
    assert b8.fin_real(m) == dt.date(2027, 2, 28)
    assert c.uno(m.owner, "SELECT count(*) FROM gapto.cierres_mensuales WHERE periodo_desde = %s", (ABR,)) == 1
    assert deadlocks(dsn) - d0 == 0


# ------------------------------------------------------------------ W5 (enmienda RN-02) frente al cierre de junio
JUN, FIN_JUN = dt.date(2027, 6, 1), dt.date(2027, 6, 30)


def test_aj3_w5_frente_a_cierre_cierre_primero():
    m, _ = b5.escena()
    dsn = h.dsn()
    d0 = deadlocks(dsn)
    f0 = b5.foto(m)
    k = _escritor_de_cierre(m.owner, JUN, FIN_JUN)
    pid_cierre = k.execute("SELECT pg_backend_pid()").fetchone()[0]
    k.execute("SET CONSTRAINTS ALL IMMEDIATE")
    res: dict = {}
    hilo = threading.Thread(target=_w5(m, res), name="W5", daemon=True)
    hilo.start()
    assert esperar(lambda: bool(_bloqueados(dsn, pid_cierre)), 30), "W5 no quedo bloqueado POR el escritor del cierre"
    k.commit()
    k.close()
    hilo.join(60)
    assert not hilo.is_alive()
    assert isinstance(res["r"], w5.Rechazo) and res["r"].codigo == "CONTRATO_PERIODO_CERRADO", res
    assert b5.foto(m) == f0 and b5.fin_previsto(m) == dt.date(2027, 6, 15)          # 0 escrituras de W5
    assert deadlocks(dsn) - d0 == 0


def test_aj3_w5_frente_a_cierre_w5_primero_entre_comprobacion_y_escritura(monkeypatch):
    m, _ = b5.escena()
    dsn = h.dsn()
    d0 = deadlocks(dsn)
    pausa = Pausa(monkeypatch, periodos, "meses_cerrados", hilo="W5")
    res: dict = {}
    hilo = threading.Thread(target=_w5(m, res), name="W5", daemon=True)
    hilo.start()
    assert pausa.llego.wait(30), "W5 no llego a la comprobacion de periodos"
    k = _escritor_de_cierre(m.owner, JUN, FIN_JUN)
    pid_cierre = k.execute("SELECT pg_backend_pid()").fetchone()[0]
    confirmado: dict = {}

    def confirmar():
        k.commit()
        confirmado["t"] = time.monotonic()

    hc = threading.Thread(target=confirmar, name="CIERRE", daemon=True)
    hc.start()
    bloqueado = esperar(lambda: _bloqueado_por(dsn, pid_cierre, pausa.pid), 15)
    t_suelta = time.monotonic()
    pausa.sigue.set()
    hilo.join(60)
    hc.join(60)
    k.close()
    assert bloqueado, "el COMMIT del cierre NO quedo bloqueado POR W5 (sin advisory, el cierre se colaria)"
    assert confirmado["t"] > t_suelta
    assert not isinstance(res["r"], w5.Rechazo), res
    assert b5.foto(m)[m.prevision(JUN)][:4] == (JUN, "ABIERTA", True, "380.00")
    assert b5.fin_previsto(m) == dt.date(2028, 6, 30)
    assert deadlocks(dsn) - d0 == 0


def _bloqueados(dsn: str, por: int) -> list[int]:
    with psycopg.connect(dsn, autocommit=True) as mon:
        return [f[0] for f in mon.execute("SELECT pid FROM pg_stat_activity WHERE datname = current_database() "
                                          "AND %s = ANY(pg_blocking_pids(pid))", (por,)).fetchall()]
