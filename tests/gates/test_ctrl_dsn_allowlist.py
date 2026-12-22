# ============================================================
# GAPTO MOBILE 2027
# Fichero: test_ctrl_dsn_allowlist.py
# Ruta: tests/gates/test_ctrl_dsn_allowlist.py
# Descripcion: F06 1222 CTRL-DSN [SIN-ID] (T-CTRL-01 a, decision 17cd). Sin base de datos. Allow-list por literal EXACTO de
#   scripts/gates/control_conexion_en_evidencia.py (0.2.0): el id de parametrizacion sintetico de tests/api/test_206 (una conexion
#   inventada con clave de contrasena de una letra) deja de ser un falso positivo en el JUnit y en el collect de tests/api, SIN relajar
#   ningun patron: sufijo o prefijo pegado, otra contrasena, un literal parecido, una clave de contrasena pegada antes del literal o
#   el literal junto a una DSN real SIGUEN detectandose. Oraculo del arnes scripts/mutantes/f06_ctrl_dsn.py.
#   Las cadenas sinteticas se construyen por concatenacion para que este fichero no dispare el barrido 06c.
# Version: 0.1.0 (F06 1222 CTRL-DSN [SIN-ID]; T-CTRL-01 a)
#   Los ids de parametrizacion son nombres neutros (ids=): el JUnit de este fichero no debe contener las cadenas sinteticas, porque el
#   control de DSN se pasa sobre TODA la evidencia, JUnit incluido, y no admite excepciones manuales.
# ============================================================
from __future__ import annotations

import importlib.util
import pathlib
import re
import subprocess
import sys

import pytest

RAIZ = pathlib.Path(__file__).resolve().parents[2]
CTL = RAIZ / "scripts" / "gates" / "control_conexion_en_evidencia.py"
TEST_206 = RAIZ / "tests" / "api" / "test_206_f05_06_m5_siembra.py"

CLAVE = "pass" + "word"
LIT = "host=db.neon.example port=5432 dbname=gapto2027_dev user=x " + CLAVE + "=y"
REAL = "Zq9" + "realSinte" + "tico3"
URL_REAL = "postgresql" + "://usuario_x:" + REAL + "@host-remoto.invalid:5432/base_x"
LIBPQ_REAL = "host=h.invalid user=u " + CLAVE + "=" + REAL + " dbname=d"

_spec = importlib.util.spec_from_file_location("control_conexion_en_evidencia_allow", CTL)
ctl = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ctl)


def total(texto: str) -> int:
    return sum(ctl.coincidencias_en_texto(texto).values())


def _py(*args):
    return subprocess.run([sys.executable, "-X", "utf8", "-I", *map(str, args)], capture_output=True, text=True, timeout=300)


# ---------------------------------------------------------------- 1) el literal exacto y delimitado se admite
@pytest.mark.parametrize("texto", [
    pytest.param(f'<testcase classname="tests.api.test_206_f05_06_m5_siembra" name="test_destino_no_permitido[{LIT}]" time="0.01"/>', id="junit_name"),
    pytest.param(f"tests/api/test_206_f05_06_m5_siembra.py::test_destino_no_permitido_aborta_antes_de_conectar[{LIT}]", id="collect"),
    pytest.param(f"<Function test_destino_no_permitido_aborta_antes_de_conectar[{LIT}]>", id="collect_function"),
    pytest.param(f"PASSED tests/api/test_206_f05_06_m5_siembra.py::test_x[{LIT}] [ 12%]", id="verbose_passed"),
    pytest.param(f"dsn = '{LIT}'", id="comillas_simples"),
    pytest.param(f'dsn = "{LIT}"', id="comillas_dobles"),
    pytest.param(f'<testcase name=&quot;test_x[{LIT}]&quot;/>', id="entidades_xml"),
    pytest.param(f"&amp;quot;[{LIT}]&amp;quot;", id="doble_escape"),
    pytest.param(f"&apos;{LIT}&apos;", id="apos"),
    pytest.param(f"['{LIT}', 'otro']", id="repr_lista"),
    pytest.param(f"({LIT})", id="parentesis"),
    pytest.param(f"a, {LIT}; b", id="coma_y_punto_y_coma"),
    pytest.param(LIT, id="solo_el_literal"),
    pytest.param(f"{LIT}\n", id="fin_de_linea"),
    pytest.param(f"[{LIT}]\n[{LIT}]\n", id="dos_lineas"),
    pytest.param(f"[{LIT}] [{LIT}]", id="dos_en_una_linea"),
])
def test_literal_exacto_y_delimitado_se_admite(texto):
    assert ctl.coincidencias_en_texto(texto) == {"url_con_contrasena": 0, "libpq_password": 0}, texto[:40]


# ---------------------------------------------------------------- 2) sufijo / prefijo pegado, otra contrasena, literal parecido
@pytest.mark.parametrize("texto", [
    pytest.param(f"[{LIT}{REAL}]", id="continuacion_pegada"),
    pytest.param(f"[{LIT}z]", id="una_letra_mas"),
    pytest.param(f"{LIT}'{REAL}", id="comilla_simple_y_continuacion"),    # un cierre de comilla NO delimita el valor sin comillas de libpq
    pytest.param(f'{LIT}"{REAL}', id="comilla_doble_y_continuacion"),
    pytest.param(f"{LIT}<{REAL}", id="menor_y_continuacion"),
    pytest.param(f"{LIT}>{REAL}", id="mayor_y_continuacion"),
    pytest.param(f"{LIT}({REAL}", id="parentesis_y_continuacion"),
    pytest.param(f"{LIT}[{REAL}", id="corchete_y_continuacion"),
    pytest.param(f"[{LIT}.x]", id="punto"),
    pytest.param(f"[{LIT}-1]", id="guion"),
    pytest.param(f"[{LIT}=1]", id="igual"),
    pytest.param(f"[{LIT}\\n]", id="barra_invertida"),
])
def test_sufijo_pegado_sigue_detectandose(texto):
    assert total(texto) >= 1, texto[:40]


@pytest.mark.parametrize("texto", [
    pytest.param(f"[a{LIT}]", id="letra"),
    pytest.param(f"[x-{LIT}]", id="guion"),
    pytest.param(f"[1{LIT}]", id="digito"),
    pytest.param(f"_{LIT}", id="guion_bajo"),
])
def test_prefijo_pegado_sigue_detectandose(texto):
    assert total(texto) >= 1, texto[:40]


@pytest.mark.parametrize("variante", [
    pytest.param(LIT[:-1] + "z", id="otra_contrasena_z"),
    pytest.param(LIT + "y", id="contrasena_yy"),
    pytest.param(LIT[:-1] + REAL, id="contrasena_larga"),
    pytest.param(LIT.replace("db.neon.example", "db-neon.example"), id="punto_no_es_comodin_guion"),  # un punto del literal no es un comodin
    pytest.param(LIT.replace("db.neon.example", "dbXneon.example"), id="punto_no_es_comodin_letra"),
    pytest.param(LIT.replace("db.neon.example", "db.neon.example2"), id="host_con_sufijo"),
    pytest.param(LIT.replace("port=5432", "port=5433"), id="otro_puerto"),
    pytest.param(LIT.replace("user=x", "user=u"), id="otro_usuario"),
    pytest.param(LIT.replace("dbname=gapto2027_dev", "dbname=otra"), id="otra_base"),
    pytest.param(LIT.replace("host=", "hosts="), id="otra_clave_de_host"),
    pytest.param(LIT.upper(), id="mayusculas"),
])
def test_otra_contrasena_o_literal_parecido_sigue_detectandose(variante):
    assert total(f"[{variante}]") >= 1


# ---------------------------------------------------------------- 3) junto a una DSN real y clave pegada antes del literal
def test_literal_junto_a_una_dsn_real_sigue_detectando_la_real():
    c = ctl.coincidencias_en_texto(f"[{LIT}]\n{URL_REAL}\n")
    assert c == {"url_con_contrasena": 1, "libpq_password": 0}
    c = ctl.coincidencias_en_texto(f"[{LIT}]\n{LIBPQ_REAL}\n")
    assert c == {"url_con_contrasena": 0, "libpq_password": 1}
    assert total(f"[{LIT}] {CLAVE}={REAL}") == 1                 # misma linea
    assert total(f"{CLAVE}={REAL} [{LIT}]") == 1
    assert total(f"{URL_REAL} [{LIT}] {LIBPQ_REAL}") == 2


@pytest.mark.parametrize("texto", [
    pytest.param(f"{CLAVE}= {LIT}", id="espacio"),          # el valor de la clave es el literal: no es el propio literal quien se admite
    pytest.param(f"{CLAVE} = {LIT}", id="espacios_alrededor_del_igual"),
    pytest.param(f"{CLAVE}='{LIT}", id="comilla_simple_sin_cerrar"),
    pytest.param(f'{CLAVE}="{LIT}"', id="comillas_dobles"),
    pytest.param(f"{CLAVE}='{LIT}'", id="comillas_simples"),
    pytest.param(f"{CLAVE}=\n{LIT}", id="salto_de_linea"),
    pytest.param(f"{CLAVE}=\t{LIT}", id="tabulador"),
])
def test_clave_de_contrasena_pegada_antes_del_literal_sigue_contando(texto):
    assert total(texto) >= 1, texto[:30]


# ---------------------------------------------------------------- 4) la allow-list es una tupla de literales exactos con origen
def test_la_allow_list_es_una_tupla_de_literales_exactos():
    assert isinstance(ctl.LITERALES_SINTETICOS, tuple)
    assert ctl.LITERALES_SINTETICOS == (LIT,)
    assert all(isinstance(x, str) and x == x.strip() and x for x in ctl.LITERALES_SINTETICOS)


def test_cada_literal_tiene_su_origen_en_el_repositorio():
    origen = TEST_206.read_text(encoding="utf-8")
    for lit in ctl.LITERALES_SINTETICOS:
        assert lit in origen, "el literal ya no esta en tests/api/test_206: retirarlo de la allow-list"


def test_el_control_lleva_la_version_0_2_0_y_el_literal_va_partido_en_el_fuente():
    texto = CTL.read_text(encoding="utf-8")
    assert re.search(r"^# Version: 0\.2\.0 ", texto, re.M)
    assert LIT not in texto                                      # dos literales contiguos: el fuente no dispara el barrido 06c


# ---------------------------------------------------------------- 5) barrer / CLI sobre ficheros con forma de evidencia
def test_barrer_y_cli_sobre_un_junit_y_un_collect_con_el_literal(tmp_path):
    ev = tmp_path / "ev"
    ev.mkdir()
    (ev / "junit_api.xml").write_text(
        f'<testsuite><testcase classname="tests.api.test_206" name="test_destino_no_permitido[{LIT}]" time="0.1"/>'
        f'<testcase name="test_destino_no_permitido[{LIT}]"/></testsuite>', encoding="utf-8")
    (ev / "collect.txt").write_text(f"tests/api/test_206.py::test_destino_no_permitido[{LIT}]\n", encoding="utf-8")
    assert ctl.barrer([ev])["veredicto"] == "LIMPIO"
    ok = _py(CTL, ev)
    assert ok.returncode == 0 and "LIMPIO" in ok.stdout, ok.stdout + ok.stderr
    (ev / "log_con_dsn.log").write_text(f"[{LIT}]\n{URL_REAL}\n", encoding="utf-8")
    mal = _py(CTL, ev)
    assert mal.returncode == 1 and "FALLO" in mal.stdout and "log_con_dsn.log" in mal.stdout
    assert REAL not in mal.stdout + mal.stderr                    # nunca imprime la contrasena
    assert [pathlib.Path(c["fichero"]).name for c in ctl.barrer([ev])["con_coincidencias"]] == ["log_con_dsn.log"]
