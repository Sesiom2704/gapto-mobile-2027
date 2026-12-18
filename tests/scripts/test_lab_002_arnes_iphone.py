# ============================================================
# GAPTO MOBILE 2027
# Fichero: test_lab_002_arnes_iphone.py
# Ruta: tests/scripts/test_lab_002_arnes_iphone.py
# Descripcion: arnes del laboratorio del iPhone (ACTA_PRUEBA_IPHONE_DES-M3-05_20261210, incidencias de arranque; cola 10l,
#   N2). SIN base de datos y sin conectarse a nada:
#   - scripts/dev/lab_dsn_url.py convierte el DSN clave=valor de la semilla 0.4.0 y la URL a postgresql://u@127.0.0.1:p/db
#     y falla cerrado (rc 2, sin imprimir el DSN) con host o hostaddr no loopback, contrasena, varios hosts, sin puerto,
#     service/passfile u otras claves;
#   - lab_rentas_m3_arranque.sh usa ese conversor, solo imprime el codigo con --mostrar-codigo y no autodetecta IP;
#   - arrancar_prueba_iphone.ps1 exige -IpLan (sin autodeteccion), arranca PostgreSQL en otra ventana, admite el replay
#     con rc<>0 solo con «RESULTADO: OK.» y falta de JUnit, y corre Python con 'Continue' (resto 'Stop').
# Version: 0.1.0 (F06 cola 10l · arnes del laboratorio del iPhone, N2)
# Version: 0.1.1 (F06 prueba iPhone 13-12, decision 13b-1 · solo laboratorio): la semilla AJ-CU3-08 escribe passfile=nul
#   (aceptado y descartado); cualquier otro passfile sigue rechazado.
# ============================================================
from __future__ import annotations

import importlib.util
import pathlib
import re
import subprocess
import sys

import pytest

RAIZ = pathlib.Path(__file__).resolve().parents[2]
DEV = RAIZ / "scripts" / "dev"


def _modulo():
    spec = importlib.util.spec_from_file_location("lab_dsn_url_bajo_test", DEV / "lab_dsn_url.py")
    m = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = m
    spec.loader.exec_module(m)
    return m


M = _modulo()

ACEPTADOS = {
    "semilla_040": ("host=127.0.0.1 hostaddr=127.0.0.1 port=5469 user=postgres dbname=gapto2027_lab_m3",
                    "postgresql://postgres@127.0.0.1:5469/gapto2027_lab_m3"),
    "url": ("postgresql://postgres@127.0.0.1:5469/gapto2027_lab_m3", "postgresql://postgres@127.0.0.1:5469/gapto2027_lab_m3"),
    "localhost": ("host=localhost port=5461 user=postgres dbname=x", "postgresql://postgres@127.0.0.1:5461/x"),
    "comillas": ("host='127.0.0.1' port='5461' user='postgres' dbname='x'", "postgresql://postgres@127.0.0.1:5461/x"),
    "semilla_aj_cu3_08": ("host=127.0.0.1 hostaddr=127.0.0.1 port=5469 user=postgres dbname=gapto2027_lab_m3 passfile=nul",
                          "postgresql://postgres@127.0.0.1:5469/gapto2027_lab_m3"),
    "semilla_aj_cu3_08_posix": ("host=127.0.0.1 port=5469 user=postgres dbname=x passfile=/dev/null",
                                "postgresql://postgres@127.0.0.1:5469/x"),
}
RECHAZADOS = {
    "ip_virtual_172": "host=172.18.0.1 port=5469 user=postgres dbname=x",
    "hostaddr_lan": "host=127.0.0.1 hostaddr=192.168.0.27 port=5469 user=postgres dbname=x",
    "remoto": "host=db.neon.example port=5432 user=postgres dbname=x",
    "contrasena": "host=127.0.0.1 port=5469 user=postgres dbname=x password=secreto-aj05",   # canario 06c
    "url_contrasena": "postgresql://postgres:secreto@127.0.0.1:5469/x?sslmode=disable",   # canario 06c
    "url_parametros": "postgresql://postgres@127.0.0.1:5469/x?sslmode=disable",
    "url_remota": "postgresql://postgres@db.neon.example:5432/x",
    "varios_hosts": "host=127.0.0.1,10.0.0.1 port=5469 user=postgres dbname=x",
    "url_varios_hosts": "postgresql://postgres@127.0.0.1:5469,10.0.0.1:5469/x",
    "sin_puerto": "host=127.0.0.1 user=postgres dbname=x",
    "sin_base": "host=127.0.0.1 port=5469 user=postgres",
    "service": "service=lab host=127.0.0.1 port=5469 user=postgres dbname=x",
    "passfile": "host=127.0.0.1 port=5469 user=postgres dbname=x passfile=C:/p",
    "passfile_nul_fichero": "host=127.0.0.1 port=5469 user=postgres dbname=x passfile=C:/nul.txt",
    "repetida": "host=127.0.0.1 host=10.0.0.1 port=5469 user=postgres dbname=x",
    "basura": "esto no es un dsn",
}


@pytest.mark.parametrize("caso", sorted(ACEPTADOS))
def test_convierte_a_url_loopback(caso):
    dsn, esperado = ACEPTADOS[caso]
    assert M.a_url_local(dsn) == esperado


@pytest.mark.parametrize("caso", sorted(RECHAZADOS))
def test_rechaza_y_no_imprime_el_dsn(caso):
    dsn = RECHAZADOS[caso]
    with pytest.raises(M.DsnNoLocal):
        M.a_url_local(dsn)
    r = subprocess.run([sys.executable, "-I", str(DEV / "lab_dsn_url.py"), dsn], capture_output=True, text=True, timeout=60)
    assert r.returncode == 2
    assert r.stdout == ""
    assert dsn not in r.stderr and "secreto" not in r.stderr


SH = (DEV / "lab_rentas_m3_arranque.sh").read_text(encoding="utf-8")
PS = (DEV / "arrancar_prueba_iphone.ps1").read_text(encoding="utf-8-sig")


def _codigo(texto: str) -> list[str]:
    return [l for l in texto.splitlines() if not l.lstrip().startswith("#")]


def test_lanzador_convierte_el_dsn_con_el_conversor():
    cod = "\n".join(_codigo(SH))
    assert 'scripts/dev/lab_dsn_url.py" "$DSN_SEMILLA"' in cod
    assert "export GAPTO_DATABASE_URL=\"$DSN\"" in cod


def test_lanzador_solo_imprime_el_codigo_con_el_flag():
    lineas = _codigo(SH)
    con_token = [i for i, l in enumerate(lineas) if "$TOKEN" in l and "echo" in l]
    assert con_token, "el lanzador debe poder mostrar el codigo con --mostrar-codigo"
    for i in con_token:
        previas = "\n".join(lineas[max(0, i - 3):i])
        assert 'if [ "$MOSTRAR" = "1" ]' in previas, lineas[i]
    assert re.search(r'if \[ "\$a" = "--mostrar-codigo" \]; then MOSTRAR=1', "\n".join(lineas))


def test_lanzador_no_autodetecta_ip():
    cod = "\n".join(_codigo(SH))
    assert "172.18" not in cod and "ipconfig" not in cod and "hostname -I" not in cod


def test_montaje_exige_iplan_sin_autodeteccion():
    cod = "\n".join(_codigo(PS))
    assert "Stop-Prueba 'falta -IpLan'" in cod
    assert "$IpLan = @(" not in cod and "$IpLan =" not in cod.replace("[string]$IpLan = ''", "")


def test_montaje_postgres_en_su_ventana():
    cod = "\n".join(_codigo(PS))
    assert "pg_ctl.exe' start" in cod and "Start-Process powershell -ArgumentList '-NoExit','-Command',$pg" in cod, cod[:0]
    assert not any(l.lstrip().startswith('& "$PgBin\\pg_ctl.exe" start') for l in _codigo(PS)), "pg_ctl start no debe ir en esta consola"
    assert "pg_isready.exe" in cod


def test_montaje_replay_sin_junit_solo_con_resultado_ok():
    cod = "\n".join(_codigo(PS))
    assert "'RESULTADO: OK.'" in cod and "'no se aporto el JUnit'" in cod
    assert "if ($okHuellas -and $soloJunit)" in cod


def test_montaje_python_con_continue_y_resto_stop():
    lineas = _codigo(PS)
    cod = "\n".join(lineas)
    assert re.search(r"^\$ErrorActionPreference = 'Stop'$", cod, re.M)
    llamadas = [l for l in lineas if re.search(r"(^|[\s&])python(\.exe)?\s", l)]
    assert llamadas == ["  try { & python @Argumentos *> $Log; return $LASTEXITCODE } finally { $ErrorActionPreference = $previo }"], llamadas
    assert "$ErrorActionPreference = 'Continue'" in cod


def test_montaje_codigo_solo_con_flag():
    cod = "\n".join(_codigo(PS))
    assert "$flag = if ($MostrarCodigo) { ' --mostrar-codigo' } else { '' }" in cod
    assert not re.search(r"\$env:(EXPO_PUBLIC_)?GAPTO_DEV_TOKEN\s*=", cod), "el token no viaja por el entorno"
