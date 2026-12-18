# ============================================================
# GAPTO MOBILE 2027
# Fichero: test_328_f06_t4_revision_corte_contractual.py
# Ruta: tests/api/test_328_f06_t4_revision_corte_contractual.py
# Descripcion: F06 T4 · desenlace CONTRACTUAL de un corte de la conexion en POST /v1/hipotecas/{f}/revision
#   (revision_1, clase B), hueco H-B3-11 de MATRIZ_B3 v0.1 y AJ-WM036-05. El diagnostico DIAG-REV1 (HANDOFF v1.0)
#   mostro que un corte de la conexion de la peticion reproduce la firma de H-1/H-2 (503 RESULTADO_NO_CONFIRMADO, sin
#   escritura); este test fija ese desenlace. Inyeccion determinista con los ganchos de `aj.Proveedor`:
#   `pg_terminate_backend` del pid de la peticion desde otra conexion
#     (A) justo antes de la PRIMERA lectura con lock (financiacion FOR NO KEY UPDATE, revision.py);
#     (B) justo antes del COMMIT (gancho antes_commit).
#   Oraculo:
#     (A) 503 RESULTADO_NO_CONFIRMADO reintentable; log `error de motor` con extra codigo BD_NO_DISPONIBLE; registro
#         TERMINADA: UN intento, estado CORTE_ANTES_DEL_COMMIT, persistencia ESCRITURA_INTERRUMPIDA; huella completa de
#         las tablas gapto sin cambio y 0 auditoria del request_id; el reintento del cliente con la MISMA intencion
#         aplica UNA vez (versiones +1) y un segundo reintento es idempotente sin cambio de estado.
#     (B) igual con estado COMMIT_INDETERMINADO / persistencia COMMIT_INDETERMINADO, y pg_xact_status del XID de la
#         transaccion cortada coherente con el estado persistido (aborted y huella sin cambio).
#   Si la inyeccion no llega a ocurrir el test FALLA (NO EJERCITADO), nunca se omite. COMMIT real: base desechable.
# Version: 0.1.0 (F06 T4 · test de corte de revision_1, mandato e15ccb5d…, decision b0dd817f… punto 2)
# Version: 0.2.0 (F06 T4 · T4-CIERRE A1, mandato 1eaed211…; AJ-RC-T4-02): el objetivo de `pg_terminate_backend` se
#   ACREDITA antes de terminar: en la MISMA conexion de la peticion (cursor base, sin gancho) se fija una marca unica
#   del caso en `application_name` y se lee `pg_backend_pid()`; la conexion de control lee el `backend_start` de ese pid
#   con esa marca (bajo SET LOCAL ROLE la propia sesion no lo ve) y termina CONDICIONALMENTE, en una sola sentencia, solo
#   si coinciden pid, marca y ese `backend_start` (PID reutilizado -> nada). Si no se acredita: aborta SIN terminar
#   nada (fail-closed; el recuento de backends antes y despues queda en el error) y el caso falla como NO EJERCITADO.
#   `info.backend_pid` solo como evidencia. Oraculo de producto intacto.
# ============================================================
from __future__ import annotations

import json
import logging
import uuid

import psycopg
import pytest

import aj05_helpers as aj
import f06_01_b1_helpers as b
import vs01_api_helpers as h
from test_294_f06_01h_revision_tipo import LabRev

DESDE_REV1, TASA = "2056-03-01", "3.5"          # revision_1: solo la ultima cuota afectada (como test_993)
PRIMERA_LECTURA_CON_LOCK = "SELECT e.row_version"
LOGGER_API = "gapto.api"
PLANTILLA_RUTA = "/v1/hipotecas/{financiacion_id}/revision"   # el registro TERMINADA guarda la plantilla


def _huella() -> dict:
    """Filas completas, en orden estable, de todas las tablas gapto (lectura independiente, base desechable)."""
    with psycopg.connect(h.dsn()) as c:
        tablas = [r[0] for r in c.execute("SELECT tablename FROM pg_tables WHERE schemaname='gapto' ORDER BY 1")]
        return {tb: sorted(r[0] for r in c.execute(f"SELECT row_to_json(z)::text FROM gapto.{tb} z").fetchall())
                for tb in tablas}


def _dif(a: dict, b_: dict) -> dict:
    return {t: {"nuevas": len(set(b_[t]) - set(a[t])), "desaparecidas": len(set(a[t]) - set(b_[t]))}
            for t in a if set(a[t]) != set(b_.get(t, []))}


def _auditoria(request_id: str) -> int:
    with psycopg.connect(h.dsn(), autocommit=True) as c:
        return c.execute("SELECT count(*) FROM gapto.auditoria WHERE request_id::text = %s", (request_id,)).fetchone()[0]


class _Corte:
    """Termina el backend de la peticion desde una conexion de control (no pasa por el proveedor de la app), solo si
    el objetivo queda ACREDITADO como el de la peticion (A1, AJ-RC-T4-02)."""

    def __init__(self):
        self.hecho = False
        self.marca = f"t328-{uuid.uuid4()}"
        self.pid: int | None = None
        self.pid_driver: int | None = None
        self.backend_start: str | None = None
        self.xid: str | None = None
        self.vivos_antes: int | None = None
        self.vivos_despues: int | None = None

    def matar(self, conexion) -> None:
        with psycopg.Cursor(conexion) as cur:                  # cursor base: no dispara el gancho del proveedor
            cur.execute("SELECT set_config('application_name', %s, false)", (self.marca,))
            self.pid = cur.execute("SELECT pg_backend_pid()").fetchone()[0]
        self.pid_driver = conexion.info.backend_pid             # solo evidencia (tras un proxy es otra cosa)
        with psycopg.connect(h.dsn(), autocommit=True) as k:
            vivos = "SELECT count(*) FROM pg_stat_activity WHERE datname = current_database()"
            self.vivos_antes = k.execute(vivos).fetchone()[0]
            # Bajo SET LOCAL ROLE la propia sesion no ve su backend_start: lo lee la conexion de control.
            fila = k.execute("SELECT backend_xid::text, application_name, backend_start FROM pg_stat_activity "
                             "WHERE pid = %s AND datname = current_database()", (self.pid,)).fetchone()
            if fila is None or fila[1] != self.marca or fila[2] is None:
                self.vivos_despues = k.execute(vivos).fetchone()[0]
                raise AssertionError(f"A1: objetivo no acreditado (pid {self.pid}); no se termina nada "
                                     f"(backends antes {self.vivos_antes}, despues {self.vivos_despues})")
            self.xid, self.backend_start = fila[0], fila[2]
            # Terminacion CONDICIONAL en una sola sentencia: pid + marca + backend_start (PID reutilizado -> nada).
            terminado = k.execute("SELECT pg_terminate_backend(pid, 5000) FROM pg_stat_activity WHERE pid = %s "
                                  "AND application_name = %s AND backend_start = %s",
                                  (self.pid, self.marca, self.backend_start)).fetchone()
            assert terminado is not None and terminado[0], "terminate fallido o objetivo ya no acreditado"
        self.hecho = True


@pytest.fixture()
def montaje(tmp_path):
    lab = LabRev()
    prov = aj.Proveedor()
    reg = aj.registro(tmp_path / "registro")
    cli = aj.cliente(lab.owner, proveedor=prov, registro=reg, reloj=b.RELOJ)
    return lab, prov, reg, cli


def _revisar(cli, lab, cuerpo):
    return cli.post(f"/v1/hipotecas/{lab.f}/revision", json=cuerpo, headers=h.AUTH)


@pytest.mark.parametrize("punto", ["A_primera_lectura_con_lock", "B_antes_del_commit"])
def test_revision_cortada_desenlace_contractual_sin_efecto_y_reintento_aplica_una_vez(montaje, caplog, punto):
    lab, prov, reg, cli = montaje
    ruta = PLANTILLA_RUTA
    cuerpo = lab.cuerpo_rev(desde=DESDE_REV1, tasa=TASA)
    v0 = len(lab.versiones())
    antes = _huella()
    corte = _Corte()
    if punto.startswith("A"):
        def antes_sentencia(_n, conexion, sql):
            if not corte.hecho and sql.lstrip().startswith(PRIMERA_LECTURA_CON_LOCK):
                corte.matar(conexion)
        prov.antes_sentencia = antes_sentencia
    else:
        prov.antes_commit = lambda _n, conexion: corte.matar(conexion)
    aperturas0 = prov.aperturas
    with caplog.at_level(logging.WARNING, logger=LOGGER_API):
        r = _revisar(cli, lab, cuerpo)
    prov.limpiar()
    assert corte.hecho, f"NO EJERCITADO: la inyeccion ({punto}) no ocurrio; respuesta {r.status_code} {r.text[:200]}"

    # respuesta contractual
    assert r.status_code == 503, r.text
    assert r.json()["codigo"] == "RESULTADO_NO_CONFIRMADO" and r.json()["reintentable"] is True, r.text
    # extra del error de motor (log interno): corte -> BD_NO_DISPONIBLE, sin SQLSTATE de servidor
    motor = [rec for rec in caplog.records if rec.getMessage() == "error de motor"]
    assert [getattr(m, "codigo", None) for m in motor] == ["BD_NO_DISPONIBLE"], [vars(m) for m in motor]
    # registro de la peticion: UN solo intento de servidor (un corte no se reintenta) y su clasificacion
    tr = aj.ultima(reg, ruta)
    intentos = [i for u in tr["unidades"] for i in u["intentos"]]
    assert len(intentos) == 1 and prov.aperturas - aperturas0 == 1, json.dumps(tr["unidades"])
    esperado = "CORTE_ANTES_DEL_COMMIT" if punto.startswith("A") else "COMMIT_INDETERMINADO"
    persistencia = "ESCRITURA_INTERRUMPIDA" if punto.startswith("A") else "COMMIT_INDETERMINADO"
    assert intentos[0]["estado"] == esperado, intentos[0]
    assert tr["persistencia"] == persistencia, tr
    # estado persistido: ningun cambio y ninguna auditoria del intento cortado
    despues = _huella()
    assert despues == antes, f"CAMBIO DE ESTADO tras el corte: {_dif(antes, despues)}"
    assert _auditoria(cuerpo["intencion_id"]) == 0
    assert len(lab.versiones()) == v0
    if punto.startswith("B"):
        # el XID existia (habia escrituras) y su desenlace real es coherente con lo persistido: abortado
        assert corte.xid is not None, "sin XID en la transaccion cortada antes del COMMIT"
        with psycopg.connect(h.dsn(), autocommit=True) as c:
            st = c.execute("SELECT pg_xact_status(%s::xid8)::text", (corte.xid,)).fetchone()[0]
        assert st == "aborted", st

    # reintento del cliente con la MISMA intencion: aplica UNA vez; el siguiente es idempotente y sin cambio
    r2 = _revisar(cli, lab, cuerpo)
    assert r2.status_code == 200 and r2.json()["idempotente"] is False, r2.text
    assert len(lab.versiones()) == v0 + 1
    assert _auditoria(cuerpo["intencion_id"]) > 0
    h2 = _huella()
    r3 = _revisar(cli, lab, cuerpo)
    assert r3.status_code == 200 and r3.json()["idempotente"] is True, r3.text
    assert _huella() == h2 and len(lab.versiones()) == v0 + 1
