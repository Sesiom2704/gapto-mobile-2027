# ============================================================
# GAPTO MOBILE 2027
# Fichero: test_205_f05_06_m5_concurrencia_serial.py
# Ruta: tests/api/test_205_f05_06_m5_concurrencia_serial.py
# Descripcion: F05-06 M5 §A7 (F05 §59 F05-D044 decision 11; D-M5-12;
#   AJ-M5-DEC-06; dictamen Q10). Bateria SERIAL y determinista, FUERA de la
#   suite general: solo con GAPTO_M5_CONCURRENCIA=1. Si GAPTO_M5_EVIDENCIA
#   apunta a una carpeta, cada escenario deja su JSON. Nunca en paralelo.
#
#   Tecnica (la de M3 y R2): el PRIMER paso se detiene DENTRO de su
#   transaccion justo despues de su ultimo lock (envoltorio que solo actua en
#   su hilo); con el primero retenido se lanza el segundo y se espera a que
#   termine o quede bloqueado; despues se libera el primero. Ambos ordenes.
#   Cada orden tiene UN resultado esperado y un ORACULO DE ESTADO FINAL.
#   Pares (D-M5-12, con las operaciones REALES del adaptador M5):
#     P1 OP-17 / OP-17, misma prevision y hechos distintos;
#     P2 OP-17 / OP-17, mismo hecho y previsiones distintas (G-R1-C);
#     P3 omitir / OP-17, prevision SIN regla y CON regla (RODANTE);
#     P4 omitir / OP-22 + prevision, sin y con regla;
#     P5 OP-10 + OP-17 / omitir (atomicidad: un rechazo de OP-17 revierte las
#        dos patas);
#     P6 OP-17 / OP-03 y OP-03P sobre el mismo hecho, sobre ESTE head (R2-C);
#     P7 OP-22 + prevision / OP-17 suelto, misma prevision;
#     P8 «desactivacion de regla»: NO REPRESENTABLE (no existe la operacion;
#        R-M5PRE-04). Se declara en el handoff y no se simula;
#     P9 OP-17 / corregir_vinculo sobre el mismo hecho, ACTIVO y ANULADO
#        (guarda del MANT).
#   Oraculos comunes: nadie colgado, 0 reintentos 40P01 y 0 deadlocks nuevos;
#   nunca un vinculo sobre una OMITIDA ni una OMITIDA con realidad ACTIVA;
#   nunca Σ vinculado > importe_total de un hecho; nunca medio registro.
# Version: 0.1.0 (F05-06 M5 §A7)
# Version: 0.2.0 (F06 T4 · refuerzos B3, H-B3-06/07; mandato 7ed3a168… continuado por 5a4e2388…): oraculos de la
#   intercalacion REFORZADOS: (a) se EXIGE que el segundo quede bloqueado POR el pid del primero (pg_blocking_pids,
#   solo pids de esta base), no basta con que siga vivo; (b) el contador global de deadlocks solo vale si stats_reset de
#   la base no cambia (si cambia, el caso NO es PASS); (c) ningun 40P01 propio (reintento o codigo del paso).
# Version: 0.3.1 (ENSAYO de integracion M2 sobre H4, desechable: union de 0.3.0 y 0.2.1, sin cambio de codigo).
#   0.3.0 (F06 T4 · T4-CIERRE A1, mandato 1eaed211…; AJ-RC-T4-02): el pid del primero es el PID REAL del
#   servidor, `SELECT pg_backend_pid()` leido en la MISMA conexion que retiene la transaccion y el lock (no
#   `info.backend_pid` del driver: tras un proxy es la clave de cancelacion). Guardas POSITIVAS (fallo = FALLO del test):
#   el pid existe en esta base con transaccion abierta y locks concedidos (pg_stat_activity/pg_locks), no es el de una
#   conexion auxiliar del arnes, y el segundo queda bloqueado por el (pg_blocking_pids). `info.backend_pid` solo se
#   guarda como evidencia. Alcanza tambien a test_208, test_213 y test_214, que importan este arnes.
#   0.2.1 (F06-04a M2 AJ-4, decision …04d; DICTAMEN_M2_LOCK_PERIODO afad59f8… AJ-4; R-M2-B9-01): SOLO la
#   expectativa de P5 [A-primero]: cuando OP-10+OP-17 gana y deja la prevision REALIZADA, `omitir` (GR: regla FU ->
#   prevision FU -> revalidar bajo los locks, E2 §5 GR) observa el estado confirmado y rechaza con
#   ESTADO_PREVISION_INCOMPATIBLE (antes, con la lectura sin lock, VERSION_DESFASADA). Mismo oraculo de estado final.
#   VERSION_DESFASADA con estado compatible sigue cubierto (test_204::test_omitir_version_desfasada_409). C1b no cambia.
#   (En la rama t4-cierre este fichero va por 0.3.0, A1: divergencia a integrar.)
# Version: 0.4.0 (PROPUESTA PC-C1b-1, rama propuesta-c1b; adenda N5 edb7c5f6…, decision 05k; DIAGNOSTICO_C1b_T208
#   b903b829… §5; CONDICIONADO A REVISION): `correr(..., serializa=True)`. Con True (todos los escenarios que
#   serializan) la logica es la de 0.3.0 sin cambio: H-B3-06 sigue EXIGIENDO el bloqueo por el pid real del primero.
#   Con False (escenarios disenados SIN serializacion: C1b de test_208, F04-D022; C2a de test_214) se exige lo
#   CONTRARIO con la misma precision de pid: retenedor acreditado (A1), el segundo TERMINA con el primero retenido,
#   en ninguna muestra de la ventana hay un pid de esta base bloqueado por el primero (pg_blocking_pids) y no hay
#   ningun lock sin conceder en esta base (pg_locks); el resto (stats_reset, 40P01, deadlocks, vivos) igual.
# Version: 0.5.0 (PROPUESTA PC-C1b-1 r2: ajustes de la pre-revision sombra c, PREREV-C1b-PROPUESTA_r1, dictamen
#   2f7e2c99…; decision 05l; CONDICIONADO A REVISION). Solo la rama serializa=False se endurece (la rama True no
#   cambia): (1) `sondas` obligatoria: sonda determinista FOR UPDATE NOWAIT del recurso CONCRETO del primero, que
#   debe dar 55P03 (retenido por otra sesion) ANTES y DESPUES de que el segundo termine; si el primero no lo retiene
#   (p. ej. pausa antes de su lock), falla; (2) al menos una muestra; (3) Paso.t_fin: el segundo termino ANTES de la
#   ultima observacion; (4) Pausa.expiro: una retencion caducada (90 s) no cuenta; (5) el codigo del segundo no es
#   de plazo (TIEMPO_AGOTADO/55P03); (6) se registran las sesiones con transaccion de la base (evidencia).
# Version: 0.6.0 (PROPUESTA PC-C1b-1 r3: ajustes 1 y 2 de la ronda 2 de la sombra c, PREREV-C1b-PROPUESTA_r2,
#   dictamen de5aff3e…; decision 06a §3 c; mandato 06-12 D4; CONDICIONADO A REVISION). Solo la rama
#   serializa=False (la rama True no cambia): (1) ANTES de arrancar el segundo, una sonda CON ESPERA del recurso
#   concreto (la de `sondas` sin NOWAIT, lock_timeout propio) identifica por pg_blocking_pids QUIEN lo retiene: debe
#   ser exactamente el pid real del primero; despues de que el segundo termine, el primero sigue entre los que lo
#   retienen (cierre transitivo de pg_blocking_pids: si el segundo sigue en cola por esa fila, la sonda espera detras
#   de el y el retenedor aparece un nivel mas arriba); (2) la sesion del segundo se IDENTIFICA (pg_backend_pid de cada conexion que abre su hilo) y no es la
#   del primero; (3) el plazo de 30 s se cuenta desde el arranque del segundo y su terminacion se compara con ese
#   limite (Paso.t_fin <= fin), no solo con la ultima observacion; (4) firmas SEPARADAS: retencion no acreditada,
#   sesion no identificada, el segundo ESPERO, termino por PLAZO y TERMINACION TARDIA.
# ============================================================

from __future__ import annotations

import decimal
import json
import logging
import os
import pathlib
import threading
import time
import uuid

import psycopg
import pytest

import f05_01_helpers as fh
import f05_06_m5_helpers as m
import vs01_api_helpers as h
from app.api import ejecucion_anulacion
from app.api import ejecucion_prevision as ejp
from app.api.dto_prevision import IntencionOmitir, IntencionVincular
from app.api.dto_registro import IntencionTransferencia
from app.api.dto_vs01 import IntencionGastoPagado
from app.api.ejecucion_gasto_pagado import registrar_gasto_pagado
from app.core.contexto import ContextoOperacion
from app.core.errores import ErrorMotor
from app.repositories import previsiones_repository as repo_prev
from app.repositories import relaciones_repository as repo_rel
from app.services import previsiones_service as serv_prev

D = decimal.Decimal
LOGGER = "gapto.motor.transaccion"
ORDENES = ["A-primero", "B-primero"]
OK = "OK"

pytestmark = pytest.mark.skipif(os.getenv("GAPTO_M5_CONCURRENCIA") != "1",
                                reason="bateria serial fuera de la suite general (GAPTO_M5_CONCURRENCIA=1)")


# ------------------------------------------------------------------ arnes (el de M3)
def evidencia(nombre: str, datos: dict) -> None:
    carpeta = os.getenv("GAPTO_M5_EVIDENCIA")
    if carpeta:
        p = pathlib.Path(carpeta)
        p.mkdir(parents=True, exist_ok=True)
        (p / f"{nombre}.json").write_text(json.dumps(datos, indent=1, default=str, ensure_ascii=False),
                                          encoding="utf-8")


def bloqueados(dsn: str) -> dict[int, list[int]]:
    with psycopg.connect(dsn, autocommit=True) as mon:
        filas = mon.execute("SELECT pid, pg_blocking_pids(pid) FROM pg_stat_activity "
                            "WHERE cardinality(pg_blocking_pids(pid)) > 0").fetchall()
    return {f[0]: list(f[1]) for f in filas}


def esperar(cond, limite: float = 15.0) -> bool:
    fin = time.monotonic() + limite
    while time.monotonic() < fin:
        if cond():
            return True
        time.sleep(0.05)
    return False


def bloqueados_por(dsn: str, pid_primero: int) -> list[int]:
    """H-B3-06: pids de ESTA base bloqueados por el pid del primero (no cualquier bloqueo del servidor)."""
    with psycopg.connect(dsn, autocommit=True) as mon:
        return [f[0] for f in mon.execute("SELECT pid FROM pg_stat_activity WHERE datname = current_database() "
                                          "AND %s = ANY(pg_blocking_pids(pid))", (pid_primero,)).fetchall()]


def stats_reset(dsn: str) -> str | None:
    """H-B3-07: si cambia durante el caso, el contador global de deadlocks no es comparable."""
    with psycopg.connect(dsn, autocommit=True) as c:
        c.execute("SELECT pg_stat_clear_snapshot()")
        return c.execute("SELECT stats_reset::text FROM pg_stat_database WHERE datname = current_database()").fetchone()[0]


def deadlocks(dsn: str) -> int:
    with psycopg.connect(dsn, autocommit=True) as c:
        c.execute("SELECT pg_stat_clear_snapshot()")
        return c.execute("SELECT deadlocks FROM pg_stat_database WHERE datname = current_database()").fetchone()[0]


def reintentos(caplog, sqlstate: str) -> int:
    return sum(1 for r in caplog.records if r.name == LOGGER and getattr(r, "sqlstate", None) == sqlstate)


class Paso(threading.Thread):
    def __init__(self, nombre: str, fn) -> None:
        super().__init__(name=nombre, daemon=True)
        self.fn, self.resultado, self.codigo = fn, None, None
        self.t_fin: float | None = None  # PC-C1b-1 r2: instante (monotonic) en que termino

    def run(self) -> None:
        try:
            self.resultado = self.fn()
            codigo = getattr(self.resultado, "codigo", None)
            self.codigo = codigo if isinstance(codigo, str) else OK
        except ErrorMotor as exc:
            self.codigo = exc.codigo.value
        except Exception as exc:  # pragma: no cover - se registra
            self.codigo = f"{type(exc).__name__}: {exc}"
        finally:
            self.t_fin = time.monotonic()


class Pausa:
    """Detiene el hilo `hilo` justo DESPUES de `modulo.atributo`, dentro de su transaccion."""

    def __init__(self, monkeypatch, modulo, atributo: str, hilo: str) -> None:
        self.llego, self.sigue = threading.Event(), threading.Event()
        self.pid: int | None = None
        self.pid_driver: int | None = None
        self.expiro = False  # PC-C1b-1 r2: la retencion caduco (sigue.wait(90) sin senal)
        original = getattr(modulo, atributo)

        def envoltorio(*args, **kwargs):
            resultado = original(*args, **kwargs)
            if threading.current_thread().name == hilo and not self.llego.is_set():
                for x in (*args, *kwargs.values()):        # H-B3-06: pid de la conexion del primero (su sesion)
                    conexion = getattr(x, "conexion", None)
                    if conexion is not None:
                        # A1: PID REAL, en la MISMA conexion que retiene la transaccion y el lock.
                        self.pid = conexion.execute("SELECT pg_backend_pid()").fetchone()[0]
                        self.pid_driver = conexion.info.backend_pid      # solo evidencia (clave del proxy)
                        break
                self.llego.set()
                self.expiro = not self.sigue.wait(90)
            return resultado

        monkeypatch.setattr(modulo, atributo, envoltorio)


def esperas_no_concedidas(dsn: str) -> list[list[str]]:
    """PC-C1b-1: locks NO concedidos de ESTA base (cualquier pid salvo la propia conexion de control)."""
    with psycopg.connect(dsn, autocommit=True) as mon:
        return [list(map(str, f)) for f in mon.execute(
            "SELECT l.pid, l.locktype, l.relation::regclass::text, l.mode FROM pg_locks l JOIN pg_stat_activity a "
            "ON a.pid = l.pid WHERE NOT l.granted AND a.datname = current_database() "
            "AND l.pid <> pg_backend_pid()").fetchall()]


def recurso_retenido(dsn: str, sonda: tuple) -> bool:
    """PC-C1b-1 r2: sonda DETERMINISTA del recurso concreto. `sonda` = (SQL ... FOR UPDATE NOWAIT, params).
    True si OTRA sesion lo retiene (55P03); False si se pudo bloquear (y se suelta con ROLLBACK)."""
    with psycopg.connect(dsn) as c:
        try:
            c.execute(sonda[0], sonda[1])
        except psycopg.errors.LockNotAvailable:
            return True
        finally:
            c.rollback()
    return False


def retenedor_del_recurso(dsn: str, sonda: tuple, espera_s: float = 1.5) -> dict:
    """PC-C1b-1 r3: sonda CON ESPERA del recurso concreto (la SQL de `sondas` sin NOWAIT y con lock_timeout propio).
    Mientras la sonda espera, pg_blocking_pids de SU pid dice que sesiones retienen ESE recurso. Nunca lo adquiere
    si alguien lo retiene (sale por 55P03 y ROLLBACK); si lo adquiriese, se suelta con ROLLBACK."""
    sql = sonda[0].replace(" NOWAIT", "")
    res: dict = {"pid_sonda": None, "bloqueadores": [], "sqlstate": None}
    with psycopg.connect(dsn) as c:
        res["pid_sonda"] = c.execute("SELECT pg_backend_pid()").fetchone()[0]
        c.execute(f"SET LOCAL lock_timeout = '{int(espera_s * 1000)}ms'")

        def lanzar() -> None:
            try:
                c.execute(sql, sonda[1])
                res["sqlstate"] = "CONCEDIDO"
            except psycopg.errors.LockNotAvailable:
                res["sqlstate"] = "55P03"
            except Exception as exc:  # pragma: no cover - se registra
                res["sqlstate"] = f"{type(exc).__name__}: {exc}"

        hilo = threading.Thread(target=lanzar, name="sonda-retenedor", daemon=True)
        hilo.start()
        vistos: set[int] = set()
        cierre: set[int] = set()
        with psycopg.connect(dsn, autocommit=True) as mon:
            while hilo.is_alive():
                directos = mon.execute("SELECT pg_blocking_pids(%s)", (res["pid_sonda"],)).fetchone()[0] or []
                vistos.update(directos)
                # Cola de bloqueo de fila: si otra sesion ya espera ese recurso, la sonda espera detras de ELLA y el
                # retenedor aparece un nivel mas arriba. El cierre transitivo (hasta 3 niveles) lo recoge.
                frontera = set(directos)
                for _ in range(3):
                    nuevos = set()
                    for pid in frontera - cierre:
                        cierre.add(pid)
                        nuevos.update(mon.execute("SELECT pg_blocking_pids(%s)", (pid,)).fetchone()[0] or [])
                    frontera = nuevos - cierre
                cierre.update(frontera)
                time.sleep(0.02)
        hilo.join(espera_s + 10)
        c.rollback()
    res["bloqueadores"] = sorted(vistos)
    res["bloqueadores_cierre"] = sorted(cierre)
    return res


class PidsDelHilo:
    """PC-C1b-1 r3: PID REAL (pg_backend_pid) de cada conexion que abre el hilo `hilo` (identifica al segundo)."""

    def __init__(self, monkeypatch, hilo: str) -> None:
        self.pids: list[int] = []
        original = psycopg.connect

        def conectar(*args, **kwargs):
            conexion = original(*args, **kwargs)
            if threading.current_thread().name == hilo:
                self.pids.append(conexion.execute("SELECT pg_backend_pid()").fetchone()[0])
                conexion.rollback()  # la unidad de trabajo empieza su transaccion limpia
            return conexion

        monkeypatch.setattr(psycopg, "connect", conectar)


def sesiones_con_transaccion(dsn: str, excluir: int | None) -> list[int]:
    """PC-C1b-1 r2 (evidencia): pids de ESTA base con transaccion abierta, salvo el primero y la propia sonda."""
    with psycopg.connect(dsn, autocommit=True) as mon:
        return [f[0] for f in mon.execute("SELECT pid FROM pg_stat_activity WHERE datname = current_database() "
                                          "AND xact_start IS NOT NULL AND pid <> pg_backend_pid() "
                                          "AND pid IS DISTINCT FROM %s", (excluir,)).fetchall()]


def acreditar_retenedor(dsn: str, pid: int) -> dict:
    """A1 (AJ-RC-T4-02): el pid es la sesion que RETIENE: existe en ESTA base con transaccion abierta y locks
    concedidos, y no es la conexion auxiliar con la que se comprueba."""
    with psycopg.connect(dsn, autocommit=True) as mon:
        auxiliar = mon.execute("SELECT pg_backend_pid()").fetchone()[0]
        fila = mon.execute("SELECT a.xact_start IS NOT NULL, a.state, (SELECT count(*) FROM pg_locks l "
                           "WHERE l.pid = a.pid AND l.granted) FROM pg_stat_activity a "
                           "WHERE a.pid = %s AND a.datname = current_database()", (pid,)).fetchone()
    return {"pid": pid, "pid_auxiliar": auxiliar, "existe": fila is not None,
            "transaccion_abierta": bool(fila and fila[0]), "estado": fila[1] if fila else None,
            "locks_concedidos": fila[2] if fila else 0, "no_es_auxiliar": pid != auxiliar}


def correr(monkeypatch, caplog, nombre: str, orden: str, a: tuple, b: tuple, serializa: bool = True,
           sondas: dict | None = None) -> dict:
    primero, segundo = (a, b) if orden == "A-primero" else (b, a)
    dsn = h.dsn()
    caplog.clear()
    caplog.set_level(logging.DEBUG, logger=LOGGER)
    antes = deadlocks(dsn)
    reset_antes = stats_reset(dsn)
    pausa = Pausa(monkeypatch, *primero[2], hilo=primero[0])
    p1, p2 = Paso(primero[0], primero[1]), Paso(segundo[0], segundo[1])
    traza: dict = {"escenario": nombre, "orden": [primero[0], segundo[0]], "serializa": serializa}
    if not serializa:  # r3: identifica la sesion del segundo (la rama True no cambia)
        assert sondas is not None and primero[0] in sondas, ("serializa=False exige la sonda del recurso del primero",
                                                             nombre)
        pids_segundo = PidsDelHilo(monkeypatch, segundo[0])
    try:
        p1.start()
        traza["primero_retenido"] = pausa.llego.wait(30)
        if not serializa:  # r3: QUIEN retiene el recurso concreto, ANTES de arrancar el segundo
            traza["retenedor_antes_de_p2"] = (retenedor_del_recurso(dsn, sondas[primero[0]])
                                              if traza["primero_retenido"] else None)
        t_ini_p2 = time.monotonic()
        p2.start()
        traza["pid_primero"] = pausa.pid
        traza["pid_driver_primero"] = pausa.pid_driver
        traza["retenedor"] = acreditar_retenedor(dsn, pausa.pid) if pausa.pid is not None else None
        if serializa:
            esperar(lambda: not p2.is_alive() or (pausa.pid is not None and len(bloqueados_por(dsn, pausa.pid)) >= 1), 30)
            traza["bloqueados_por_primero"] = bloqueados_por(dsn, pausa.pid) if pausa.pid is not None else []
            traza["segundo_bloqueado"] = p2.is_alive() and bool(traza["bloqueados_por_primero"])
        else:
            # PC-C1b-1: con el primero RETENIDO se muestrea hasta que el segundo termine (o 30 s): ningun pid de esta
            # base bloqueado por el primero y ningun lock sin conceder; el segundo debe terminar en la ventana.
            # r2: la sonda del recurso CONCRETO del primero es el discriminante determinista: si el segundo
            # TERMINA mientras ese recurso sigue retenido (sonda antes y despues), no necesito nada en conflicto.
            # r3: el plazo de 30 s cuenta desde el ARRANQUE del segundo (t_ini_p2), y su fin se compara con el.
            sonda = sondas[primero[0]]
            traza["recurso_retenido_antes"] = recurso_retenido(dsn, sonda)
            vistos: set[int] = set()
            esperas: list = []
            sesiones: set[int] = set()
            muestras = 0
            fin = t_ini_p2 + 30
            while True:  # al menos UNA muestra
                if pausa.pid is not None:
                    vistos.update(bloqueados_por(dsn, pausa.pid))
                esperas += esperas_no_concedidas(dsn)
                sesiones.update(sesiones_con_transaccion(dsn, pausa.pid))
                muestras += 1
                if not p2.is_alive() or time.monotonic() >= fin:
                    break
                time.sleep(0.05)
            t_obs = time.monotonic()
            traza["recurso_retenido_despues"] = recurso_retenido(dsn, sonda)
            traza["retenedor_despues"] = retenedor_del_recurso(dsn, sonda)   # r3: el primero sigue reteniendo
            traza["pausa_expirada"] = pausa.expiro
            traza["muestras"] = muestras
            traza["sesiones_observadas"] = sorted(sesiones)
            traza["pids_segundo"] = list(pids_segundo.pids)
            traza["codigo_segundo"] = p2.codigo
            traza["segundo_duracion_s"] = None if p2.t_fin is None else round(p2.t_fin - t_ini_p2, 3)
            traza["segundo_dentro_del_plazo"] = p2.t_fin is not None and p2.t_fin <= fin
            traza["segundo_termino_con_primero_retenido"] = (
                not p2.is_alive() and p2.t_fin is not None and p2.t_fin <= t_obs and p2.t_fin <= fin
                and not pausa.sigue.is_set() and not pausa.expiro)
            traza["segundo_sin_plazo"] = all(x not in str(p2.codigo) for x in ("TIEMPO_AGOTADO", "55P03",
                                                                               "LockNotAvailable"))
            traza["bloqueados_por_primero"] = sorted(vistos)
            traza["esperas_no_concedidas"] = esperas
            traza["sesion_segundo_identificada"] = bool(pids_segundo.pids) and pausa.pid not in pids_segundo.pids
            traza["segundo_bloqueado"] = (not traza["segundo_termino_con_primero_retenido"]) or bool(vistos) or bool(
                esperas) or not traza["segundo_sin_plazo"] or bool(set(pids_segundo.pids) & vistos)
    finally:
        pausa.sigue.set()
        for p in (p1, p2):
            p.join(60)
    time.sleep(1.1)
    traza.update({p.name: p.codigo for p in (p1, p2)})
    traza.update({"vivos": [p.name for p in (p1, p2) if p.is_alive()],
                  "reintentos_40P01": reintentos(caplog, "40P01"), "reintentos_40001": reintentos(caplog, "40001"),
                  "deadlocks_delta": deadlocks(dsn) - antes, "stats_reset_estable": stats_reset(dsn) == reset_antes})
    assert traza["primero_retenido"], traza
    assert traza["pid_primero"] is not None, ("sin pid del primero: la intercalacion no es verificable", traza)
    r = traza["retenedor"]
    assert r["existe"] and r["transaccion_abierta"] and r["locks_concedidos"] >= 1 and r["no_es_auxiliar"], (
        "A1: el pid no acredita la sesion que retiene la transaccion y el lock", traza)
    if serializa:
        assert traza["segundo_bloqueado"], ("el segundo no quedo bloqueado POR el primero (H-B3-06)", traza)
    else:
        ra, rd = traza["retenedor_antes_de_p2"], traza["retenedor_despues"]
        assert (traza["recurso_retenido_antes"] and traza["recurso_retenido_despues"] and not traza["pausa_expirada"]
                and ra is not None and ra["sqlstate"] == "55P03" and ra["bloqueadores"] == [traza["pid_primero"]]
                and rd["sqlstate"] == "55P03" and traza["pid_primero"] in rd["bloqueadores_cierre"]), (
            "serializa=False: retencion del recurso del primero NO acreditada (PC-C1b-1 r2)", traza)
        assert traza["sesion_segundo_identificada"], ("serializa=False: sesion del segundo NO identificada (PC-C1b-1 r3)",
                                                      traza)
        assert (traza["bloqueados_por_primero"] == [] and traza["esperas_no_concedidas"] == [] and traza["muestras"] >= 1
                and not set(traza["pids_segundo"]) & set(traza["bloqueados_por_primero"])), (
            "serializa=False: el segundo ESPERO al primero (PC-C1b-1)", traza)
        assert traza["segundo_sin_plazo"], ("serializa=False: el segundo termino por PLAZO (PC-C1b-1 r3)", traza)
        assert traza["segundo_termino_con_primero_retenido"] and traza["segundo_dentro_del_plazo"], (
            "serializa=False: TERMINACION TARDIA del segundo (PC-C1b-1 r3)", traza)
    assert traza["stats_reset_estable"], ("stats_reset cambio: contador de deadlocks contaminado, el caso no es PASS", traza)
    assert all("40P01" not in str(c) and "Deadlock" not in str(c) for c in (p1.codigo, p2.codigo)), traza
    assert traza["vivos"] == [] and traza["reintentos_40P01"] == 0 and traza["deadlocks_delta"] == 0, traza
    return traza


def ctx(owner) -> ContextoOperacion:
    return ContextoOperacion.de_usuario(owner, request_id=uuid.uuid4())


# ------------------------------------------------------------------ operaciones reales del adaptador
def op17(owner, pid, hecho, importe: str, marcar: bool = True, version=None):
    v = version or m.version(owner, pid)
    return lambda: ejp.vincular(fh.unidad(), ctx(owner), pid, IntencionVincular(
        intencion_id=uuid.uuid4(), row_version=v, hecho_id=hecho, importe_a_vincular=D(importe),
        marcar_realizada=marcar))


def omitir(owner, pid):
    v = m.version(owner, pid)
    return lambda: ejp.omitir(fh.unidad(), ctx(owner), pid, IntencionOmitir(intencion_id=uuid.uuid4(), row_version=v))


def op22(owner, cuenta, pid, importe: str, marcar: bool = True):
    cuerpo = h.intencion(cuenta, importe=importe, fecha_hecho="2026-10-07")
    cuerpo["prevision"] = {"prevision_id": str(pid), "row_version": m.version(owner, pid), "marcar_realizada": marcar}
    i = IntencionGastoPagado(**cuerpo)
    return i.intencion_id, lambda: registrar_gasto_pagado(fh.unidad(), ctx(owner), i, m.x.reloj())


def op10_op17(owner, origen, destino, pid, importe: str):
    i = IntencionTransferencia(intencion_id=uuid.uuid4(), importe=D(importe), moneda="EUR", fecha_hecho="2026-10-07",
                               cuenta_origen_id=origen, cuenta_destino_id=destino,
                               prevision={"prevision_id": pid, "row_version": m.version(owner, pid),
                                          "marcar_realizada": True})
    return i.intencion_id, lambda: ejp.registrar_transferencia_prevista(fh.unidad(), ctx(owner), i, m.x.reloj())


def op03(owner, hecho):
    from app.services.hechos_service import HechosService

    v = m.uno(owner, "SELECT row_version FROM gapto.hechos_financieros WHERE id = %s", (hecho,))[0]
    return lambda: HechosService(fh.unidad(), impacto_ancla=serv_prev.impacto_correccion_ancla).anular_hecho(
        ctx(owner), hecho_id=hecho, row_version_esperada=v, motivo_anulacion="duplicado")


def op03p(owner, hecho):
    from app.services.anulacion_tesoreria_service import DatosAnulacionRegistro

    v = m.uno(owner, "SELECT row_version FROM gapto.hechos_financieros WHERE id = %s", (hecho,))[0]
    movs = dict(m.leer(owner, "SELECT mv.id, mv.row_version FROM gapto.hecho_movimientos_tesoreria c JOIN "
                              "gapto.movimientos_tesoreria mv ON mv.id = c.movimiento_tesoreria_id WHERE c.hecho_id = %s",
                       (hecho,)))
    return lambda: ejecucion_anulacion.anular_registro(fh.unidad(), ctx(owner), DatosAnulacionRegistro(
        hecho_id=hecho, row_version_esperada=v, movimientos_row_version_esperadas=movs, motivo="duplicado",
        movimiento_en_banco=False))


def corregir_vinculo(owner, vinculo, pid, importe: str):
    v = m.version(owner, pid)
    return lambda: serv_prev.PrevisionesService(fh.unidad()).corregir_vinculo(
        ctx(owner), vinculo_id=vinculo, nuevo_importe=D(importe), versiones_esperadas={pid: v}, motivo="M5 P9")


# Puntos de pausa: el ultimo lock de cada ruta antes de escribir.
PT_OP17 = (repo_prev, "bloquear_prevision")       # OP-17: hecho -> regla -> prevision FU
PT_OMITIR = (repo_prev, "tocar_prevision")        # omitir: [regla FU ->] UPDATE con version
PT_OP03 = (serv_prev, "aplicar_impacto_ancla")    # OP-03: hecho -> reglas -> previsiones
PT_OP03P = (ejecucion_anulacion, "aplicar_impacto_ancla")
PT_HECHO = (repo_rel, "bloquear_hechos")          # rutas que se rechazan bajo el lock del hecho


def _gasto(cli, cta, importe: str, tercero=None, fecha="2026-10-03"):
    return m.x.gasto(cli, cta, fecha=fecha, importe=importe, tercero_id=tercero)


def _sin_pago(owner, importe: str):
    """Hecho GASTO sin tesoreria (OP-22 de motor), anulable por OP-03."""
    return m.x.hecho_motor(owner, [("GASTO", importe, "NO_DISPONIBLE", None, [])], fecha="2026-10-03", total=importe)


def _vincular_motor(owner, pid, hecho, importe: str):
    from app.core.modelos_prevision import DatosVinculo

    serv_prev.PrevisionesService(fh.unidad()).vincular_realidad(
        ctx(owner), prevision_id=pid, row_version_esperada=m.version(owner, pid),
        datos=DatosVinculo(vinculo_id=uuid.uuid4(), hecho_id=hecho, importe_asignado=D(importe), marcar_realizada=False))


def _sin_omitida_con_realidad(owner):
    """Oraculo AJ-M5-DEC-06: ni vinculo sobre OMITIDA ni OMITIDA con realidad ACTIVA."""
    return m.uno(owner, "SELECT count(*) FROM gapto.prevision_hechos pv JOIN gapto.previsiones p ON p.id = "
                        "pv.prevision_id WHERE p.estado = 'OMITIDA'")[0] == 0


def _sin_exceso(owner):
    return m.uno(owner, "SELECT count(*) FROM (SELECT h.id FROM gapto.hechos_financieros h JOIN gapto.prevision_hechos "
                        "pv ON pv.hecho_id = h.id GROUP BY h.id, h.importe_total "
                        "HAVING sum(pv.importe_asignado) > h.importe_total) x")[0] == 0


@pytest.fixture()
def t():
    owner, actor, cli, cta, ahorro = m.entorno()
    return owner, cli, cta, ahorro


# ------------------------------------------------------------------ P1
@pytest.mark.parametrize("orden", ORDENES)
def test_p1_op17_op17_misma_prevision(t, monkeypatch, caplog, orden):
    owner, cli, cta, _ = t
    luz = m.prevision(owner, "Luz", importe="74.00")
    h1, h2 = _gasto(cli, cta, "74.00"), _gasto(cli, cta, "75.00")
    tr = correr(monkeypatch, caplog, "P1", orden, ("A", op17(owner, luz, h1, "74.00"), PT_OP17),
                ("B", op17(owner, luz, h2, "75.00"), PT_OP17))
    ganador, perdedor = ("A", "B") if orden == "A-primero" else ("B", "A")
    assert (tr[ganador], tr[perdedor]) == (OK, "VERSION_DESFASADA"), tr
    assert len(m.vinculos(owner, luz)) == 1 and m.estado(owner, luz) == "REALIZADA"
    evidencia(f"P1_{orden}", {**tr, "vinculos": m.vinculos(owner, luz)})


# ------------------------------------------------------------------ P2
@pytest.mark.parametrize("orden", ORDENES)
def test_p2_op17_op17_mismo_hecho(t, monkeypatch, caplog, orden):
    owner, cli, cta, _ = t
    a, b = m.prevision(owner, "A", importe="74.00"), m.prevision(owner, "B", importe="74.00")
    hid = _gasto(cli, cta, "74.00")
    tr = correr(monkeypatch, caplog, "P2", orden, ("A", op17(owner, a, hid, "74.00"), PT_OP17),
                ("B", op17(owner, b, hid, "74.00"), PT_OP17))
    ganador, perdedor = ("A", "B") if orden == "A-primero" else ("B", "A")
    assert (tr[ganador], tr[perdedor]) == (OK, "PORCION_DE_REALIDAD_EXCEDIDA"), tr
    assert _sin_exceso(owner)
    assert m.uno(owner, "SELECT count(*) FROM gapto.prevision_hechos WHERE hecho_id = %s", (hid,))[0] == 1
    evidencia(f"P2_{orden}", tr)


# ------------------------------------------------------------------ P3 / P4
def _prevision_p3(owner, cta, con_regla: bool):
    if con_regla:
        regla, cabeza = m.rodante(owner, cuenta_salida=cta, desde="2026-10-01", importe="74.00")
        return regla, cabeza
    return None, m.prevision(owner, "Luz", importe="74.00")


@pytest.mark.parametrize("con_regla", [False, True], ids=["sin_regla", "con_regla"])
@pytest.mark.parametrize("orden", ORDENES)
def test_p3_omitir_frente_a_op17(t, monkeypatch, caplog, orden, con_regla):
    owner, cli, cta, _ = t
    regla, pid = _prevision_p3(owner, cta, con_regla)
    hid = _gasto(cli, cta, "74.00")
    tr = correr(monkeypatch, caplog, "P3", orden, ("A", omitir(owner, pid), PT_OMITIR),
                ("B", op17(owner, pid, hid, "74.00"), PT_OP17))
    if orden == "A-primero":
        assert (tr["A"], tr["B"]) == (OK, "VERSION_DESFASADA"), tr
        assert m.estado(owner, pid) == "OMITIDA" and m.vinculos(owner, pid) == []
    else:
        assert tr["B"] == OK and tr["A"] in ("VERSION_DESFASADA", "ESTADO_PREVISION_INCOMPATIBLE"), tr
        assert m.estado(owner, pid) == "REALIZADA" and len(m.vinculos(owner, pid)) == 1
    assert _sin_omitida_con_realidad(owner)
    if regla is not None:  # exactamente un sucesor ABIERTO de la cadena (nunca dos)
        assert [e for _, e, _ in m.previsiones_de_regla(owner, regla)].count("ABIERTA") == 1
    evidencia(f"P3_{'regla' if con_regla else 'sin_regla'}_{orden}", {**tr, "estado": m.estado(owner, pid)})


@pytest.mark.parametrize("con_regla", [False, True], ids=["sin_regla", "con_regla"])
@pytest.mark.parametrize("orden", ORDENES)
def test_p4_omitir_frente_a_op22_con_prevision(t, monkeypatch, caplog, orden, con_regla):
    owner, cli, cta, _ = t
    regla, pid = _prevision_p3(owner, cta, con_regla)
    hid, registrar = op22(owner, cta, pid, "74.00")
    base_hechos = m.huella(owner)[0]
    tr = correr(monkeypatch, caplog, "P4", orden, ("A", omitir(owner, pid), PT_OMITIR),
                ("B", registrar, PT_OP17))
    existe = m.uno(owner, "SELECT count(*) FROM gapto.hechos_financieros WHERE id = %s", (hid,))[0]
    if orden == "A-primero":
        assert (tr["A"], tr["B"]) == (OK, "VERSION_DESFASADA"), tr
        assert m.estado(owner, pid) == "OMITIDA" and existe == 0 and m.huella(owner)[0] == base_hechos
    else:
        assert tr["B"] == OK and tr["A"] in ("VERSION_DESFASADA", "ESTADO_PREVISION_INCOMPATIBLE"), tr
        assert m.estado(owner, pid) == "REALIZADA" and existe == 1
    assert _sin_omitida_con_realidad(owner)
    if regla is not None:
        assert [e for _, e, _ in m.previsiones_de_regla(owner, regla)].count("ABIERTA") == 1
    evidencia(f"P4_{'regla' if con_regla else 'sin_regla'}_{orden}", tr)


# ------------------------------------------------------------------ P5
@pytest.mark.parametrize("orden", ORDENES)
def test_p5_op10_op17_frente_a_omitir(t, monkeypatch, caplog, orden):
    owner, cli, cta, ahorro = t
    pid = m.prevision(owner, "Nómina → Ahorro", tipo="TRANSFERENCIA", importe="500.00")
    hid, transferir = op10_op17(owner, cta, ahorro, pid, "500.00")
    s_cta, s_aho = m.saldo(owner, cta), m.saldo(owner, ahorro)
    tr = correr(monkeypatch, caplog, "P5", orden, ("A", transferir, PT_OP17), ("B", omitir(owner, pid), PT_OMITIR))
    existe = m.uno(owner, "SELECT count(*) FROM gapto.hechos_financieros WHERE id = %s", (hid,))[0]
    if orden == "A-primero":
        assert (tr["A"], tr["B"]) == (OK, "ESTADO_PREVISION_INCOMPATIBLE"), tr      # AJ-4 (…04d): revalidacion GR
        assert existe == 1 and m.estado(owner, pid) == "REALIZADA"
        assert (m.saldo(owner, cta) - s_cta, m.saldo(owner, ahorro) - s_aho) == (D(-500), D(500))
    else:
        assert (tr["B"], tr["A"]) == (OK, "VERSION_DESFASADA"), tr
        # Un rechazo de OP-17 revierte las DOS patas de OP-10.
        assert existe == 0 and m.estado(owner, pid) == "OMITIDA"
        assert (m.saldo(owner, cta), m.saldo(owner, ahorro)) == (s_cta, s_aho)
        assert m.uno(owner, "SELECT count(*) FROM gapto.movimientos_tesoreria WHERE id IN (%s, %s)", (
            uuid.uuid5(hid, "gapto.f05.transferencia.movimiento.salida"),
            uuid.uuid5(hid, "gapto.f05.transferencia.movimiento.entrada")))[0] == 0
    assert _sin_omitida_con_realidad(owner)
    evidencia(f"P5_{orden}", tr)


# ------------------------------------------------------------------ P6
@pytest.mark.parametrize("anulacion", ["OP-03", "OP-03P"])
@pytest.mark.parametrize("orden", ORDENES)
def test_p6_op17_frente_a_op03_y_op03p(t, monkeypatch, caplog, orden, anulacion):
    owner, cli, cta, _ = t
    pid = m.prevision(owner, "Luz", importe="74.00")
    # OP-03 solo anula un hecho sin tesoreria (HECHO_CON_REALIDAD_ASOCIADA); el pagado va por OP-03P.
    hid = _sin_pago(owner, "74.00") if anulacion == "OP-03" else _gasto(cli, cta, "74.00")
    fn, pt = (op03(owner, hid), PT_OP03) if anulacion == "OP-03" else (op03p(owner, hid), PT_OP03P)
    tr = correr(monkeypatch, caplog, f"P6_{anulacion}", orden, ("A", op17(owner, pid, hid, "74.00"), PT_OP17),
                ("B", fn, pt))
    estado_hecho = m.uno(owner, "SELECT estado FROM gapto.hechos_financieros WHERE id = %s", (hid,))[0]
    assert estado_hecho == "ANULADO"
    if orden == "A-primero":
        assert (tr["A"], tr["B"]) == (OK, OK), tr
        assert len(m.vinculos(owner, pid)) == 1 and m.detalle(cli, pid)["estado_derivado"] == \
            "REALIZADA_SIN_REALIDAD_ACTIVA"
    else:
        assert (tr["B"], tr["A"]) == (OK, "OPERACION_NO_PERMITIDA_EN_ESTADO"), tr
        assert m.vinculos(owner, pid) == [] and m.estado(owner, pid) == "ABIERTA"
    evidencia(f"P6_{anulacion}_{orden}", tr)


# ------------------------------------------------------------------ P7
@pytest.mark.parametrize("orden", ORDENES)
def test_p7_op22_con_prevision_frente_a_op17(t, monkeypatch, caplog, orden):
    owner, cli, cta, _ = t
    pid = m.prevision(owner, "Luz", importe="74.00")
    otro = _gasto(cli, cta, "74.00")
    hid, registrar = op22(owner, cta, pid, "81.37")
    tr = correr(monkeypatch, caplog, "P7", orden, ("A", registrar, PT_OP17), ("B", op17(owner, pid, otro, "74.00"),
                                                                              PT_OP17))
    ganador, perdedor = ("A", "B") if orden == "A-primero" else ("B", "A")
    assert (tr[ganador], tr[perdedor]) == (OK, "VERSION_DESFASADA"), tr
    existe = m.uno(owner, "SELECT count(*) FROM gapto.hechos_financieros WHERE id = %s", (hid,))[0]
    assert existe == (1 if orden == "A-primero" else 0)  # el OP-22 perdedor no deja medio registro
    assert len(m.vinculos(owner, pid)) == 1 and m.estado(owner, pid) == "REALIZADA"
    evidencia(f"P7_{orden}", tr)


# ------------------------------------------------------------------ P9
@pytest.mark.parametrize("orden", ORDENES)
def test_p9_op17_frente_a_corregir_vinculo_hecho_activo(t, monkeypatch, caplog, orden):
    owner, cli, cta, _ = t
    a, b = m.prevision(owner, "A", importe="40.00"), m.prevision(owner, "B", importe="60.00")
    hid = _gasto(cli, cta, "100.00")
    m.vincular(cli, owner, a, hid, "100.00", False)  # A tiene toda la porcion; B la espera tras corregir
    vid = m.uno(owner, "SELECT id FROM gapto.prevision_hechos WHERE prevision_id = %s", (a,))[0]
    # A corrige su vinculo a 40 (libera 60); B quiere vincular los 60 que vio.
    tr = correr(monkeypatch, caplog, "P9", orden, ("A", corregir_vinculo(owner, vid, a, "40.00"), PT_OP17),
                ("B", op17(owner, b, hid, "60.00"), PT_OP17))
    if orden == "A-primero":
        assert (tr["A"], tr["B"]) == (OK, OK), tr
        assert m.vinculos(owner, b) == [(hid, D("60.0000"))]
    else:
        assert (tr["B"], tr["A"]) == ("PORCION_DE_REALIDAD_EXCEDIDA", OK), tr
        assert m.vinculos(owner, b) == []
    assert _sin_exceso(owner)
    evidencia(f"P9_activo_{orden}", tr)


@pytest.mark.parametrize("orden", ORDENES)
def test_p9_op17_frente_a_corregir_vinculo_hecho_anulado(t, monkeypatch, caplog, orden):
    """MANT DEU-F04-VINCULO-ANULADO: ni el importe de un vinculo que sigue en un hecho
    ANULADO se corrige, ni un hecho ANULADO satisface una prevision."""
    owner, cli, cta, _ = t
    a, b = m.prevision(owner, "A", importe="40.00"), m.prevision(owner, "B", importe="60.00")
    hid = _sin_pago(owner, "100.00")
    _vincular_motor(owner, a, hid, "40.00")  # estado de partida: 40 de 100 (la API exige toda la porcion)
    vid = m.uno(owner, "SELECT id FROM gapto.prevision_hechos WHERE prevision_id = %s", (a,))[0]
    op03(owner, hid)()
    antes = m.huella(owner)
    tr = correr(monkeypatch, caplog, "P9_anulado", orden, ("A", corregir_vinculo(owner, vid, a, "70.00"), PT_HECHO),
                ("B", op17(owner, b, hid, "60.00"), PT_HECHO))
    assert (tr["A"], tr["B"]) == ("OPERACION_NO_PERMITIDA_EN_ESTADO", "OPERACION_NO_PERMITIDA_EN_ESTADO"), tr
    assert m.huella(owner) == antes
    evidencia(f"P9_anulado_{orden}", tr)
