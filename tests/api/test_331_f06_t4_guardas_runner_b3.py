# ============================================================
# GAPTO MOBILE 2027
# Fichero: test_331_f06_t4_guardas_runner_b3.py
# Ruta: tests/api/test_331_f06_t4_guardas_runner_b3.py
# Descripcion: F06 T4 · H-B3-09 y H-B3-01/10 de MATRIZ_B3 (AJ-V2-03): guardas positivas del runner de proveedor
#   (scripts/dev/guardas_proveedor_b3.py) y su cableado en evidencia_neon_huellas.py y evidencia_neon_inicio.py:
#     - usuario de huellas exento de RLS (superusuario o BYPASSRLS) -> OK; un usuario LOGIN sin ninguno de los dos
#       (rol temporal creado y retirado por el test) -> STOP, y el script de huellas termina con STOP sin escribir huellas;
#     - topologia directa: host `-pooler` -> STOP; pid distinto entre dos transacciones (conexion simulada de pooler en
#       modo transaccion) -> STOP; conexion directa local -> OK con pid estable.
#   Base DESECHABLE (crea y retira un rol LOGIN a nivel de cluster; requiere el superusuario del cluster de test).
# Version: 0.1.0 (F06 T4 · refuerzos B3; mandato 7ed3a168… continuado por 5a4e2388…)
# Version: 0.2.0 (F06 T4 · T4-CIERRE A2, mandato 1eaed211…): autotest de capacidad_set_role_efectiva (crear,
#   conceder, asumir, verificar y limpiar EFECTIVOS; sin inferencia por atributos; 0 residuos).
# ============================================================
from __future__ import annotations

import os
import pathlib
import subprocess
import sys
import uuid
from contextlib import contextmanager

import psycopg
import pytest

import vs01_api_helpers as h

RAIZ = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "scripts" / "dev"))
import guardas_proveedor_b3 as g  # noqa: E402


@contextmanager
def _rol_sujeto_a_rls():
    rol = f"gapto_t331_{uuid.uuid4().hex[:8]}"
    with psycopg.connect(h.dsn(), autocommit=True) as c:
        c.execute(f"CREATE ROLE {rol} LOGIN NOSUPERUSER NOBYPASSRLS")
    try:
        info = psycopg.conninfo.conninfo_to_dict(h.dsn())
        info["user"] = rol
        info.pop("password", None)
        yield rol, psycopg.conninfo.make_conninfo(**info)
    finally:
        with psycopg.connect(h.dsn(), autocommit=True) as c:
            c.execute("SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE usename = %s", (rol,))
            c.execute(f"DROP ROLE IF EXISTS {rol}")


def test_usuario_de_huellas_superusuario_es_exento():
    with psycopg.connect(h.dsn(), autocommit=True) as c:
        r = g.exigir_usuario_exento_de_rls(c)
    assert r["rolsuper"] or r["rolbypassrls"], r


def test_usuario_de_huellas_sujeto_a_rls_es_stop():
    with _rol_sujeto_a_rls() as (rol, dsn):
        with psycopg.connect(dsn, autocommit=True) as c:
            with pytest.raises(g.GuardaProveedor, match="sujeto a RLS"):
                g.exigir_usuario_exento_de_rls(c)


def test_script_de_huellas_para_con_stop_si_el_usuario_esta_sujeto_a_rls(tmp_path):
    with _rol_sujeto_a_rls() as (rol, dsn):
        salida = tmp_path / "huellas.txt"
        env = {k: v for k, v in os.environ.items() if not k.startswith(("PG", "GAPTO_"))}
        env.update(GAPTO_T331_DSN=dsn, PYTHONIOENCODING="utf-8")
        p = subprocess.run([sys.executable, "-I", str(RAIZ / "scripts" / "dev" / "evidencia_neon_huellas.py"), "--env",
                            "GAPTO_T331_DSN", "--salida", str(salida), "--head", "0356", "--momento", "test_331"],
                           env=env, capture_output=True, text=True, timeout=120)
    assert p.returncode != 0 and "STOP" in (p.stdout + p.stderr) and "sujeto a RLS" in (p.stdout + p.stderr), p
    assert not salida.exists(), "no se escriben huellas con un usuario sujeto a RLS"


def test_host_pooler_es_stop():
    with psycopg.connect(h.dsn(), autocommit=True) as c:
        with pytest.raises(g.GuardaProveedor, match="pooler"):
            g.exigir_topologia_directa(c, "ep-algo-pooler.eu-central-1.aws.neon.tech")


class _ConexionDePooler:
    """Simula un pooler en modo transaccion: cada transaccion cae en un backend distinto."""

    def __init__(self):
        self.pid = 1000

    @contextmanager
    def transaction(self):
        self.pid += 1
        yield

    def execute(self, sql, *a):
        pid = self.pid

        class _R:
            def fetchone(self_inner):
                return (pid,)
        return _R()


def test_pid_inestable_entre_transacciones_es_stop():
    with pytest.raises(g.GuardaProveedor, match="pg_backend_pid cambia"):
        g.exigir_topologia_directa(_ConexionDePooler(), "ep-directo.eu-central-1.aws.neon.tech")


def test_conexion_directa_local_es_valida_y_estable():
    with psycopg.connect(h.dsn(), autocommit=True) as c:
        pid = g.exigir_topologia_directa(c, c.info.host)
        assert pid == c.info.backend_pid


def test_capacidad_set_role_efectiva_crea_asume_verifica_y_limpia():
    with psycopg.connect(h.dsn(), autocommit=True) as c:
        r = g.capacidad_set_role_efectiva(c, uuid.uuid4().hex[:8])
        assert r["creado"] and r["concedido"], r                      # se intento de verdad, no se infirio
        assert r["asumido"] == r["rol"] and r["bypassrls"] is True, r   # SET ROLE efectivo verificado
        assert r["residuos"] == (0, 0) and r["capaz"] is True, r
        assert c.execute("SELECT current_user::text").fetchone()[0] != r["rol"]          # RESET ROLE hecho
        assert g.residuos_roles_prueba(c) == (0, 0)

