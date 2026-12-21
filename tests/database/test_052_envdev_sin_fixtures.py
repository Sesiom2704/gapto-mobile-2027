# ============================================================
# GAPTO MOBILE 2027
# Fichero: test_052_envdev_sin_fixtures.py
# Ruta: tests/database/test_052_envdev_sin_fixtures.py
# Descripcion: T-R6-01 a) (F06-93). Verifica el flag --sin-fixtures de
#              bootstrap_dev_db.py:
#                - sin base: con el flag no se llama a _fixtures; sin el flag,
#                  si (control positivo); el flag no se combina con
#                  --seed-categorias;
#                - con base (GAPTO_TEST_DATABASE_URL, cluster LOCAL
#                  desechable): crea una base propia de nombre fijo
#                  `gapto2027_dev_t052` (nunca `gapto2027_dev`), aplica la
#                  cadena hasta HEAD_AUTORIZADO_ENVDEV con el flag y comprueba
#                  que no hay filas de dominio. Control positivo en la misma
#                  base: tras sembrar _fixtures el mismo recuento ve filas (sin
#                  esto un RLS que ocultara filas daria un falso verde). La
#                  base se borra al final.
#              El flag no cambia HEAD_AUTORIZADO_ENVDEV (lo fija test_044); el test es independiente del head.
# Version: 0.1.3 -- FIX-GATE 1221 [F06-56] (decision 17bt): el test con base ya no puede volcar la DSN (con contrasena) en el traceback/JUnit:
#                   pytest imprime los ARGUMENTOS de cada frame (p. ej. _exigir_local(dsn)). Se valida el host en el propio test sin pasar
#                   la DSN a B._exigir_local y todo fallo se relanza como AssertionError con mensaje REDACTADO y `from None`.
#                   Cubierto por test_057 (DSN sintetica con contrasena, --showlocals).
# Version: 0.1.0 -- cola 1217i R6F (F06-93; T-R6-01 a) del runbook R6).
# Version: 0.1.2 -- 1217o R6-0356: sin cambio de logica; el head autorizado pasa a 0356 (test_044 0.9.0) y la cadena de la base desechable llega a 0356.
# Version: 0.1.1 -- 1217n R6-0355: sin cambio de logica; el head autorizado pasa a 0355 (test_044 0.8.0) y este test sigue su valor
#                   (OK <base> head=<HEAD_AUTORIZADO_ENVDEV>), asi que la cadena de la base desechable llega a 0355.
# ============================================================

from __future__ import annotations

import importlib.util
import os
import pathlib
import re
import sys

import pytest

_RAIZ = pathlib.Path(__file__).resolve().parents[2]
_SCRIPT = _RAIZ / "scripts" / "dev" / "bootstrap_dev_db.py"
_BASE_T052 = "gapto2027_dev_t052"
# Tablas que siembra _fixtures; ademas se cuentan todas las que tienen owner_user_id.
_TABLAS_FIXTURES = ("usuarios", "actores_financieros", "cuentas", "cuenta_capacidades",
                    "cuenta_participaciones")


def _cargar():
    pytest.importorskip("psycopg")
    especificacion = importlib.util.spec_from_file_location("bootstrap_dev_db_t052", _SCRIPT)
    modulo = importlib.util.module_from_spec(especificacion)
    sys.modules["bootstrap_dev_db_t052"] = modulo
    especificacion.loader.exec_module(modulo)
    return modulo


B = _cargar()


def _simular(monkeypatch, argv: list[str]) -> list[str]:
    """Ejecuta main() sin base: registra que pasos se llaman."""
    llamadas: list[str] = []
    monkeypatch.setattr(B, "_crear_base", lambda *_a, **_k: llamadas.append("crear") or 5)
    monkeypatch.setattr(B, "_aplicar_cadena", lambda *_a, **_k: llamadas.append("cadena") or "0356_x.sql")
    monkeypatch.setattr(B, "_fixtures", lambda *_a, **_k: llamadas.append("fixtures"))
    monkeypatch.setattr(sys, "argv", ["bootstrap_dev_db.py", "--admin-dsn", "host=127.0.0.1", "--recrear", *argv])
    B.main()
    return llamadas


def test_sin_fixtures_no_siembra(monkeypatch, capsys) -> None:
    assert _simular(monkeypatch, ["--sin-fixtures"]) == ["crear", "cadena"]
    salida = capsys.readouterr().out
    assert "SIN FIXTURES" in salida
    assert "GAPTO_DEV_OWNER_USER_ID" not in salida


def test_sin_flag_siembra_control_positivo(monkeypatch, capsys) -> None:
    assert _simular(monkeypatch, []) == ["crear", "cadena", "fixtures"]
    assert "GAPTO_DEV_OWNER_USER_ID" in capsys.readouterr().out


def test_sin_fixtures_no_se_combina_con_seed(monkeypatch) -> None:
    monkeypatch.setattr(sys, "argv", ["bootstrap_dev_db.py", "--sin-fixtures", "--seed-categorias",
                                      "--dev-dsn", "host=127.0.0.1", "--api-url", "http://127.0.0.1:1"])
    monkeypatch.setattr(B, "seed_categorias", lambda *_a, **_k: pytest.fail("no debe sembrar"))
    with pytest.raises(SystemExit):
        B.main()


def _filas_de_dominio(conn) -> dict[str, int]:
    tablas = set(_TABLAS_FIXTURES)
    tablas |= {r[0] for r in conn.execute(
        "SELECT c.table_name FROM information_schema.columns c "
        "JOIN information_schema.tables t USING (table_schema, table_name) "
        "WHERE c.table_schema = 'gapto' AND c.column_name = 'owner_user_id' "
        "AND t.table_type = 'BASE TABLE'").fetchall()}
    return {t: conn.execute(f"SELECT count(*) FROM gapto.{t}").fetchone()[0] for t in sorted(tablas)}


def _redactar(texto: str) -> str:
    """Quita contrasenas de cadenas de conexion (URL o clave=valor) de un mensaje."""
    texto = re.sub(r"(postgres(?:ql)?://[^:@/\s]*:)[^@\s]*@", r"\1<REDACTADO>@", texto)
    return re.sub(r"(?i)(password\s*=\s*)\S+", r"\1<REDACTADO>", texto)


def test_base_creada_sin_fixtures_queda_sin_filas_de_dominio(monkeypatch, capsys) -> None:
    # Ninguna DSN vive en variables de ESTE frame ni se pasa como argumento a funciones que puedan fallar a la vista de pytest.
    try:
        _base_creada_sin_fixtures_queda_sin_filas(monkeypatch, capsys)
    except (Exception, SystemExit) as exc:  # Failed (pytest.fail) es BaseException y pasa tal cual: no lleva DSN
        raise AssertionError(f"{type(exc).__name__}: {_redactar(str(exc))}") from None


def _base_creada_sin_fixtures_queda_sin_filas(monkeypatch, capsys) -> None:
    import psycopg
    from psycopg.conninfo import conninfo_to_dict, make_conninfo

    dsn = os.getenv("GAPTO_TEST_DATABASE_URL")
    if not dsn:
        pytest.fail("Falta GAPTO_TEST_DATABASE_URL (cluster LOCAL desechable).")
    host = conninfo_to_dict(dsn).get("host", "")
    if not (host.startswith("/") or host in B.HOSTS_LOCALES):  # misma regla que B._exigir_local, sin pasarle la DSN
        sys.exit(f"RECHAZADO: host '{host}' no es local. Este test solo opera en PostgreSQL local.")
    partes = conninfo_to_dict(dsn)
    partes["dbname"] = "postgres"
    admin = make_conninfo(**partes)
    monkeypatch.setattr(B, "BASE_DEV", _BASE_T052)
    monkeypatch.setattr(sys, "argv", ["bootstrap_dev_db.py", "--admin-dsn", admin, "--recrear", "--sin-fixtures"])
    dsn_t052 = make_conninfo(**{**conninfo_to_dict(admin), "dbname": _BASE_T052})
    try:
        B.main()
        assert f"OK {_BASE_T052} head={B.HEAD_AUTORIZADO_ENVDEV}_" in capsys.readouterr().out
        with psycopg.connect(dsn_t052, autocommit=True) as c:
            # El recuento debe ver todas las filas: sin superusuario, FORCE RLS las ocultaria.
            assert c.execute("SELECT rolsuper FROM pg_roles WHERE rolname = current_user").fetchone()[0], \
                "el recuento exige superusuario (FORCE RLS daria falso verde)"
            filas = _filas_de_dominio(c)
            assert set(_TABLAS_FIXTURES) <= set(filas)
            assert sum(filas.values()) == 0, filas
        # Control positivo: el mismo recuento ve las filas de los fixtures.
        B._fixtures(dsn_t052)
        with psycopg.connect(dsn_t052, autocommit=True) as c:
            filas = _filas_de_dominio(c)
            assert all(filas[t] > 0 for t in _TABLAS_FIXTURES), filas
    finally:
        with psycopg.connect(admin, autocommit=True) as c:
            c.execute(f"DROP DATABASE IF EXISTS {_BASE_T052} WITH (FORCE)")
