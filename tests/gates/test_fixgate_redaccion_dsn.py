# ============================================================
# GAPTO MOBILE 2027
# Fichero: test_fixgate_redaccion_dsn.py
# Ruta: tests/gates/test_fixgate_redaccion_dsn.py
# Descripcion: FIX-GATE 1221 [F06-56] (decision 17bt). Sin base de datos. Cubre:
#   a) scripts/gates/control_conexion_en_evidencia.py: detecta URL de conexion con contrasena y clave de contrasena libpq en
#      .xml/.log/.txt/.json (con entidades XML), ignora placeholders y otras extensiones, y NO imprime la contrasena;
#   b) scripts/gates/barrido_push_06c_1.2.0.py: con --evidencia un JUnit con DSN da STOP, uno limpio SUBIR, sin el flag no cambia;
#   c) test_052 con una DSN SINTETICA remota con contrasena y --showlocals/--tb=long: ni el JUnit ni la salida contienen la contrasena.
#   La cadena sintetica se construye por concatenacion para que el propio fichero no dispare el barrido 06c.
# Version: 0.1.0 (FIX-GATE 1221 [F06-56])
# ============================================================
from __future__ import annotations

import importlib.util
import json
import os
import pathlib
import subprocess
import sys

import pytest

RAIZ = pathlib.Path(__file__).resolve().parents[2]
CTL = RAIZ / "scripts" / "gates" / "control_conexion_en_evidencia.py"
BARRIDO = RAIZ / "scripts" / "gates" / "barrido_push_06c_1.2.0.py"
CANARIO = "Zq9" + "canarioSinte" + "tico7"
URL_CON_CLAVE = "postgresql" + "://usuario_x:" + CANARIO + "@host-remoto.invalid:5432/base_x?sslmode=require"
LIBPQ_CON_CLAVE = "host=h.invalid user=u pass" + "word=" + CANARIO + " dbname=d"

_spec = importlib.util.spec_from_file_location("control_conexion_en_evidencia", CTL)
ctl = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ctl)


def _py(*args, cwd=None, env=None):
    return subprocess.run([sys.executable, "-X", "utf8", "-I", *map(str, args)], capture_output=True, text=True,
                          cwd=cwd, env=env, timeout=300)


# ---------------------------------------------------------------- a) control de conexion en evidencia
def test_detecta_url_con_contrasena_y_libpq():
    assert ctl.coincidencias_en_texto("x " + URL_CON_CLAVE + " y") == {"url_con_contrasena": 1, "libpq_password": 0}
    assert ctl.coincidencias_en_texto(LIBPQ_CON_CLAVE) == {"url_con_contrasena": 0, "libpq_password": 1}
    assert ctl.coincidencias_en_texto("pass" + "word = '" + CANARIO + "'")["libpq_password"] == 1


@pytest.mark.parametrize("texto", [
    "postgresql" + "://neondb_owner:<REDACTADO>@<REDACTADO>&channel_binding=require",
    "postgresql" + "://neondb_owner:&lt;REDACTADO&gt;@host/db",          # entidades de JUnit
    "postgresql" + "://neondb_owner:&amp;lt;REDACTADO&amp;gt;@host/db",  # doblemente escapadas (ids de test en un JUnit)
    "postgresql" + "://u:***@h/d",
    "postgresql" + "://u:${CLAVE}@h/d",
    "postgresql" + "://u:%s@h/d",
    "postgresql" + "://u:{clave}@h/d",
    "postgresql" + "://usuario_sin_clave@h/d",
    "postgresql" + "://127.0.0.1:5468/gapto_x",                          # puerto, no contrasena
    "pass" + "word=<REDACTADO>",
    "pass" + "word=%s",
    "pass" + "word=***",
    "pass" + "word=${PGCLAVE}",
    "sin nada que ver",
])
def test_ignora_placeholders_y_formas_sin_contrasena(texto):
    assert ctl.coincidencias_en_texto(texto) == {"url_con_contrasena": 0, "libpq_password": 0}, texto


def test_detecta_con_entidades_xml(tmp_path):
    f = tmp_path / "suite.xml"
    f.write_text('<failure message="x">dsn = \'' + URL_CON_CLAVE.replace("&", "&amp;") + "'</failure>", encoding="utf-8")
    assert ctl.barrer([f])["veredicto"] == "FALLO"


def test_directorio_recursivo_solo_extensiones_de_evidencia(tmp_path):
    (tmp_path / "a" / "b").mkdir(parents=True)
    (tmp_path / "a" / "b" / "tiempos.log").write_text(URL_CON_CLAVE, encoding="utf-8")
    (tmp_path / "script.py").write_text(URL_CON_CLAVE, encoding="utf-8")          # no es evidencia de salida
    r = ctl.barrer([tmp_path])
    assert [pathlib.Path(c["fichero"]).name for c in r["con_coincidencias"]] == ["tiempos.log"]
    assert r["ficheros_revisados"] == 1


@pytest.mark.parametrize("ext", [".xml", ".log", ".txt", ".json"])
def test_cada_extension_exigida_se_revisa(tmp_path, ext):
    (tmp_path / f"salida{ext}").write_text(URL_CON_CLAVE, encoding="utf-8")
    assert ctl.barrer([tmp_path])["veredicto"] == "FALLO"


def test_cli_rc_y_no_imprime_la_contrasena(tmp_path):
    limpio = tmp_path / "limpio"
    sucio = tmp_path / "sucio"
    limpio.mkdir()
    sucio.mkdir()
    (limpio / "suite.xml").write_text("postgresql" + "://u:<REDACTADO>@h/d", encoding="utf-8")
    (sucio / "suite.xml").write_text(URL_CON_CLAVE, encoding="utf-8")
    salida_json = tmp_path / "r.json"
    ok = _py(CTL, limpio)
    assert ok.returncode == 0 and "LIMPIO" in ok.stdout
    mal = _py(CTL, sucio, "--json", salida_json)
    assert mal.returncode == 1 and "FALLO" in mal.stdout and "suite.xml" in mal.stdout
    for texto in (mal.stdout, mal.stderr, salida_json.read_text(encoding="utf-8")):
        assert CANARIO not in texto
    assert _py(CTL, tmp_path / "no_existe").returncode == 2


# ---------------------------------------------------------------- b) barrido 06c 1.2.0 con --evidencia
def _git(repo, *a):
    return subprocess.run(["git", "-C", str(repo), *a], capture_output=True, text=True, check=True).stdout.strip()


@pytest.fixture()
def repo_con_rama(tmp_path):
    repo = tmp_path / "repo"
    repo.mkdir()
    _git(repo, "init", "-q")
    _git(repo, "config", "user.email", "t@t.invalid")
    _git(repo, "config", "user.name", "t")
    _git(repo, "config", "commit.gpgsign", "false")
    (repo / "a.txt").write_text("base\n", encoding="utf-8")
    _git(repo, "add", "a.txt")
    _git(repo, "commit", "-q", "-m", "base")
    _git(repo, "update-ref", "refs/remotes/origin/main", "HEAD")
    _git(repo, "checkout", "-q", "-b", "rama")
    (repo / "b.txt").write_text("cambio inocuo\n", encoding="utf-8")
    _git(repo, "add", "b.txt")
    _git(repo, "commit", "-q", "-m", "cambio")
    return repo


def test_barrido_sin_evidencia_no_cambia(repo_con_rama, tmp_path):
    out = tmp_path / "o.json"
    r = _py(BARRIDO, repo_con_rama, "rama", out)
    assert r.returncode == 0 and "-> SUBIR" in r.stdout, r.stdout + r.stderr
    assert json.loads(out.read_text(encoding="utf-8"))["evidencia_con_conexion"] == []


def test_barrido_con_evidencia_limpia_sube_y_con_dsn_da_stop(repo_con_rama, tmp_path):
    limpia = tmp_path / "ev_limpia"
    sucia = tmp_path / "ev_sucia"
    limpia.mkdir()
    sucia.mkdir()
    (limpia / "suite.xml").write_text("postgresql" + "://u:&lt;REDACTADO&gt;@h/d", encoding="utf-8")
    (sucia / "suite.xml").write_text(URL_CON_CLAVE, encoding="utf-8")
    ok = _py(BARRIDO, repo_con_rama, "rama", tmp_path / "ok.json", "--evidencia", limpia)
    assert ok.returncode == 0 and "-> SUBIR" in ok.stdout, ok.stdout + ok.stderr
    mal = _py(BARRIDO, repo_con_rama, "rama", tmp_path / "mal.json", "--evidencia", limpia, "--evidencia", sucia)
    assert "-> STOP" in mal.stdout and "evidencia_con_conexion=1" in mal.stdout, mal.stdout + mal.stderr
    for texto in (mal.stdout, mal.stderr, (tmp_path / "mal.json").read_text(encoding="utf-8")):
        assert CANARIO not in texto


def test_barrido_sigue_reteniendo_secretos_del_diff(repo_con_rama, tmp_path):
    (repo_con_rama / "c.txt").write_text(URL_CON_CLAVE + "\n", encoding="utf-8")
    _git(repo_con_rama, "add", "c.txt")
    _git(repo_con_rama, "commit", "-q", "-m", "secreto sintetico")
    r = _py(BARRIDO, repo_con_rama, "rama", tmp_path / "o.json")
    assert "-> STOP" in r.stdout and "retenidas=" in r.stdout
    assert CANARIO not in r.stdout + r.stderr


# ---------------------------------------------------------------- c) test_052 no vuelca la DSN
def test_052_no_vuelca_la_dsn_ni_con_showlocals(tmp_path):
    pytest.importorskip("psycopg")
    xml = tmp_path / "t052.xml"
    env = {**os.environ, "GAPTO_TEST_DATABASE_URL": URL_CON_CLAVE}
    r = _py("-m", "pytest", "tests/database/test_052_envdev_sin_fixtures.py::test_base_creada_sin_fixtures_queda_sin_filas_de_dominio",
            "-q", "-p", "no:cacheprovider", "--rootdir", RAIZ, "--basetemp", tmp_path / "bt", "--showlocals", "--tb=long",
            f"--junitxml={xml}", cwd=RAIZ, env=env)
    assert r.returncode == 1, r.stdout[-2000:]                       # el host remoto se rechaza: el test FALLA (no se salta)
    assert "RECHAZADO" in r.stdout + xml.read_text(encoding="utf-8")
    for texto in (r.stdout, r.stderr, xml.read_text(encoding="utf-8")):
        assert CANARIO not in texto
    assert ctl.barrer([xml])["veredicto"] == "LIMPIO"


# ---------------------------------------------------------------- d) fixtures `dsn` de tests/backend y tests/database
def _cargar(ruta, nombre):
    spec = importlib.util.spec_from_file_location(nombre, ruta)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


@pytest.mark.parametrize("ruta", ["tests/backend/conftest.py", "tests/database/conftest.py"])
def test_dsn_redactada_no_revela_la_cadena_en_repr_pero_se_usa_como_str(ruta):
    pytest.importorskip("psycopg")
    cf = _cargar(RAIZ / ruta, "cf_" + ruta.split("/")[1])
    d = cf.DsnRedactada(URL_CON_CLAVE)
    assert CANARIO not in repr(d) and CANARIO not in f"{[d]}"
    assert isinstance(d, str) and str(d) == URL_CON_CLAVE and f"{d}" == URL_CON_CLAVE
    from psycopg.conninfo import conninfo_to_dict
    assert conninfo_to_dict(d)["host"] == "host-remoto.invalid"


def test_fixture_dsn_del_backend_devuelve_la_forma_redactada(monkeypatch):
    pytest.importorskip("psycopg")
    cf = _cargar(RAIZ / "tests/backend/conftest.py", "cf_backend_fixture")
    monkeypatch.setenv("GAPTO_TEST_DATABASE_URL", URL_CON_CLAVE)
    valor = cf.dsn.__wrapped__() if hasattr(cf.dsn, "__wrapped__") else cf.dsn.__pytest_wrapped__.obj()
    assert CANARIO not in repr(valor) and str(valor) == URL_CON_CLAVE
