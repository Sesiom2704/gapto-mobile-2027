# ============================================================
# GAPTO MOBILE 2027
# Fichero: test_plantilla_suite_d2v43.py
# Ruta: tests/gates/test_plantilla_suite_d2v43.py
# Descripcion: Bateria de D2 v4.3 (dictamen P1e, AJ-CU-01..05; mandato 5b8585bb…, decision 08g G1; H-V42-01): guarda intrinseca
#   del entorno de lanzamiento. Ejecuta la PLANTILLA REAL entera (bash plantilla_suite_m2.sh CONFIG) con valores SINTETICOS y
#   TRAMPAS: python, python3, py, git, psql, pg_ctl, initdb, netstat y pytest falsos al principio del PATH que anotan su llamada y
#   terminan con rc 97. El primer efecto de la plantilla tras la guarda es «python -I veredicto_replay.py comprobar-alcance», asi que
#   una trampa anotada = la plantilla paso la guarda. initdb y pg_ctl van por ruta absoluta, pero no se alcanzan sin un python que
#   responda (comprobar-alcance y vr_inicio van antes). Sin base de datos ni destinos reales.
#   - NEGATIVOS N1..N9 (AJ-CU-04): rechazo STOP_ENV_CONTAMINADO / STOP_ENV_COMPROBACION_FALLIDA, rc 3, ninguna trampa, sin 99z; N8
#     con un 99z PASS residual (retirado y el consumidor da rc 1). Con D2 v4.2 (7d64dfd) FALLAN: la plantilla llega a la trampa.
#   - POSITIVOS P1..P5: entorno limpio y variables ordinarias pasan la guarda (la plantilla llega al primer efecto); las variables que
#     la plantilla fija DESPUES (GAPTO_D2_*, PYTEST_ADDOPTS, GAPTO_CLEANROOM_URL de 04_database, concurrencia de las fases) llegan a
#     la orden de la fase (segmento REAL «ENV_U» + «fase()» + lineas de fase de la plantilla).
#   - Integracion: posicion de la guarda en la plantilla real (tras vr_retirar_residuos, antes de cualquier efecto) y CONFIG que
#     exporta una variable prohibida. Evidencia sin valores (AJ-CU-03). R-CU-08: probar_plantilla_veredicto.sh fuera del circuito.
#   - MUTANTES M-V43-01..04 (solo v4.3): todos mueren.
#   El instrumento bajo prueba se elige con GAPTO_D2_RAIZ (por defecto, el de este arbol).
# Version: 0.1.0 (F06 08-12, mandato 5b8585bb…, decision 08g G1: D2 v4.3)
# ============================================================
from __future__ import annotations

import json
import os
import pathlib
import re
import shutil
import subprocess
import sys

import pytest

RAIZ_REPO = pathlib.Path(__file__).resolve().parents[2]
RAIZ = pathlib.Path(os.environ.get("GAPTO_D2_RAIZ") or RAIZ_REPO)
GATES = RAIZ / "scripts" / "gates"
VR, LIB, PLANTILLA = GATES / "veredicto_replay.py", GATES / "plantilla_suite_lib.sh", GATES / "plantilla_suite_m2.sh"
ES_V43 = "Version: 0.4.3" in LIB.read_text(encoding="utf-8")
BASH = shutil.which("bash")
pytestmark = pytest.mark.skipif(BASH is None, reason="sin bash en PATH")
v43 = pytest.mark.skipif(not ES_V43, reason="guarda nueva de D2 v4.3")
CAND = "39d51823730f7d575781536490cb2bfbd78fe3cd"
PASS_RE = re.compile(r"^RESULTADO FINAL VINCULANTE: SUITE \S+ PASS")
VIEJO = "RESULTADO FINAL VINCULANTE: SUITE prueba PASS · rc definitivo 0\nrun_id: " + "0" * 32 + "\n"
SECRETO = "VALOR-SINTETICO-NO-DEBE-SALIR-7f3a"  # valor sintetico de las variables prohibidas: nunca debe aparecer en la evidencia
TRAMPAS = ("python", "python3", "py", "git", "psql", "pg_ctl", "initdb", "netstat", "pytest")
FAMILIAS = re.compile(r"^(GAPTO_|PG)|^(DATABASE_URL|PYTHONPATH|PYTHONHOME|PYTEST_ADDOPTS|PYTEST_PLUGINS)$", re.I)
u = lambda p: f'"$(cygpath -u "{pathlib.Path(p).as_posix()}")"'  # noqa: E731


def _sha(p: pathlib.Path) -> str:
    import hashlib
    return hashlib.sha256(p.read_bytes()).hexdigest()


def entorno_limpio() -> dict:
    """El entorno del proceso de pruebas SIN ninguna variable de las familias prohibidas (las reales de la sesion no se usan)."""
    return {k: v for k, v in os.environ.items() if not FAMILIAS.search(k)}


def _trampas(d: pathlib.Path, sha256sum_falla: bool = False) -> pathlib.Path:
    t = d / "trampas"; t.mkdir()
    for n in TRAMPAS:
        (t / n).write_text(f'#!/usr/bin/env bash\necho "TRAMPA {n} $*" >> "$(dirname "$0")/../trampas.log"\nexit 97\n',
                           encoding="utf-8", newline="\n")
        os.chmod(t / n, 0o755)
    if sha256sum_falla:  # N9: falla el mecanismo de comprobacion (identidad del instrumento)
        (t / "sha256sum").write_text("#!/usr/bin/env bash\nexit 1\n", encoding="utf-8", newline="\n")
        os.chmod(t / "sha256sum", 0o755)
    return t


def lanzar(d: pathlib.Path, exportar: dict | None = None, *, residuo_99z: bool = False, sha256sum_falla: bool = False,
           config_extra: str = "", plantilla: pathlib.Path = PLANTILLA) -> dict:
    """La PLANTILLA REAL entera con un CONFIG valido, TRAMPAS en el PATH y las variables EXPORTAR heredadas (export en el guion que
    la lanza; un valor '' es una variable definida y VACIA). Devuelve rc, salida, trampas anotadas, evidencia y 99z."""
    d.mkdir(parents=True, exist_ok=True)
    e = d / "e"; e.mkdir()
    if residuo_99z:
        (e / "99z_resultado_final.txt").write_text(VIEJO, encoding="utf-8")
    o = d / "orig"; o.mkdir()
    (o / "fases.json").write_text(json.dumps({"version": 1, "fases": []}), encoding="utf-8")
    (o / "reservas.json").write_text(json.dumps({"version": 3, "reservas": []}), encoding="utf-8")
    (o / "autorizado.json").write_text(json.dumps({"fases": {"sha256": _sha(o / "fases.json")},
                                                   "reservas": {"sha256": _sha(o / "reservas.json")}, "candidato": CAND}), encoding="utf-8")
    cfg = [f"E={u(e)}", "NOMBRE=prueba", f"HEAD_ESP={CAND}", f"WT={u(RAIZ)}", f"DU={u(d / 'cluster')}", "TMPDIR_W=x", "P=5469",
           f"FASES={u(o / 'fases.json')}", f"RESERVAS={u(o / 'reservas.json')}", f"AUTORIZADO={u(o / 'autorizado.json')}",
           f"AUTORIZADO_SHA={_sha(o / 'autorizado.json')}", config_extra]
    (d / "config.sh").write_text("\n".join(cfg) + "\n", encoding="utf-8", newline="\n")
    t = _trampas(d, sha256sum_falla)
    exp = "".join(f"export {k}='{v}'; " for k, v in (exportar or {}).items())
    guion = f'{exp}PATH={u(t)}:"$PATH"; exec bash {u(plantilla)} {u(d / "config.sh")}'
    p = subprocess.run([BASH, "-c", guion], capture_output=True, text=True, encoding="utf-8", errors="replace", env=entorno_limpio())
    tl = d / "trampas.log"; ev = e / "suite.lanzamiento.txt"; z = e / "99z_resultado_final.txt"
    return {"rc": p.returncode, "salida": p.stdout + p.stderr, "trampas": tl.read_text(encoding="utf-8") if tl.is_file() else "",
            "evidencia": ev.read_text(encoding="utf-8") if ev.is_file() else "", "z": z.read_text(encoding="utf-8") if z.is_file() else "",
            "e": e}


def _consumidor(e: pathlib.Path) -> int:
    """verificar-resultado-final (consumidor de AJ-P1D-03) sobre la carpeta de la ejecucion; 1 = resultado ausente o invalido."""
    return subprocess.run([sys.executable, "-I", str(VR), "verificar-resultado-final", "--resultado", str(e / "99z_resultado_final.txt"),
                           "--g", str(e / "suite"), "--nombre", "prueba", "--run-id", "", "--candidato", CAND, "--herramientas", "{}"],
                          capture_output=True, text=True).returncode


def rechazada(r: dict, resultado: str = "STOP_ENV_CONTAMINADO") -> bool:
    """La guarda rechazo el lanzamiento ANTES de cualquier efecto: rc 3, mensaje, ninguna trampa y ningun PASS en el destino."""
    return r["rc"] == 3 and resultado in r["salida"] and r["trampas"] == "" and not PASS_RE.match(r["z"])


def paso_la_guarda(r: dict) -> bool:
    """La plantilla llego a su primer efecto tras la guarda (comprobar-alcance, por la trampa de python) sin STOP_ENV."""
    return "TRAMPA python -I" in r["trampas"] and "comprobar-alcance" in r["trampas"] and "STOP_ENV" not in r["salida"]


# ---------- NEGATIVOS N1..N9 ----------
URL_SINTETICA = "postgresql://sintetico:" + SECRETO + "@trampa.invalid:1/x"
NEGATIVOS = {
    "N1_cleanroom_url": {"GAPTO_CLEANROOM_URL": URL_SINTETICA},
    "N2_supabase_url": {"GAPTO_SUPABASE_DATABASE_URL": URL_SINTETICA},
    "N3_dev_token": {"GAPTO_DEV_TOKEN": SECRETO},
    "N4_d200_origen": {"GAPTO_D200_ORIGEN": "C:/" + SECRETO},
    "N5_d200_destino": {"GAPTO_D200_DESTINO": "G:/" + SECRETO},
    "N6_varias": {"GAPTO_CLEANROOM_URL": URL_SINTETICA, "GAPTO_DEV_TOKEN": SECRETO, "PGPASSWORD": SECRETO, "DATABASE_URL": URL_SINTETICA},
    "N7_vacia": {"GAPTO_CLEANROOM_URL": ""},
}


@pytest.mark.parametrize("caso", sorted(NEGATIVOS), ids=sorted(NEGATIVOS))
def test_negativo_variable_prohibida_heredada(tmp_path, caso):
    r = lanzar(tmp_path, NEGATIVOS[caso])
    assert rechazada(r), r
    for n in NEGATIVOS[caso]:
        assert n in r["evidencia"] and n in r["salida"]           # solo el NOMBRE
    assert "resultado: STOP_ENV_CONTAMINADO" in r["evidencia"] and "rc: 3" in r["evidencia"]
    assert not (r["e"] / "suite").exists()                      # ni vr_inicio: no hay carpeta sellada


def test_negativo_n8_99z_pass_residual(tmp_path):
    r = lanzar(tmp_path, {"GAPTO_CLEANROOM_URL": URL_SINTETICA}, residuo_99z=True)
    assert rechazada(r), r
    assert r["z"] == ""                                          # el 99z antiguo no queda disponible
    retirados = list(r["e"].glob("_to_delete_residuo_*/99z_resultado_final.txt"))
    assert len(retirados) == 1 and retirados[0].read_text(encoding="utf-8") == VIEJO   # retirado, no borrado (AJ-P1D-03)
    assert _consumidor(r["e"]) == 1                             # el consumidor no acepta nada


def test_negativo_n9_fallo_del_mecanismo(tmp_path):
    """Entorno LIMPIO pero la comprobacion no se puede completar (identidad del instrumento): NO-PASS, nunca continua."""
    r = lanzar(tmp_path, {}, sha256sum_falla=True)
    assert rechazada(r, "STOP_ENV_COMPROBACION_FALLIDA"), r


@pytest.mark.parametrize("nombre", ["gapto_cleanroom_url", "PGHOST", "PGPASSFILE", "PGSERVICE", "PYTHONPATH", "PYTEST_PLUGINS"])
def test_negativo_familias_y_mayusculas(tmp_path, nombre):
    """Politica cerrada: familias completas, sin distinguir mayusculas (python en Windows las normaliza)."""
    assert rechazada(lanzar(tmp_path, {nombre: SECRETO}))


def test_negativo_config_que_exporta_una_prohibida(tmp_path):
    r = lanzar(tmp_path, {}, config_extra=f"export GAPTO_CLEANROOM_URL='{URL_SINTETICA}'")
    assert rechazada(r), r


def test_config_no_ve_las_prohibidas_heredadas(tmp_path):
    """AJ-CU-02: la decision se toma ANTES de ejecutar el CONFIG; en el camino de rechazo el CONFIG (codigo ejecutable no
    verificado) se carga sin las variables prohibidas, solo para localizar E y retirar residuos, y despues STOP."""
    vistos = tmp_path / "vistos_por_config.txt"
    r = lanzar(tmp_path / "x", NEGATIVOS["N6_varias"], config_extra=f'compgen -e > {u(vistos)}')
    assert rechazada(r), r
    nombres = vistos.read_text(encoding="utf-8").split()
    assert nombres and not [n for n in nombres if FAMILIAS.search(n)], nombres


def test_evidencia_sin_valores(tmp_path):
    """AJ-CU-03: el valor de una variable prohibida no aparece ni en la salida ni en ningun fichero de la ejecucion."""
    r = lanzar(tmp_path, NEGATIVOS["N6_varias"], residuo_99z=True)
    assert rechazada(r), r
    assert SECRETO not in r["salida"] and "trampa.invalid" not in r["salida"]
    for f in tmp_path.rglob("*"):
        if f.is_file() and f.name != "config.sh":
            t = f.read_bytes()
            assert SECRETO.encode() not in t and b"trampa.invalid" not in t, f


# ---------- POSITIVOS P1..P5 ----------
def test_positivo_p1_entorno_limpio(tmp_path):
    r = lanzar(tmp_path, {})
    assert paso_la_guarda(r), r
    if ES_V43:
        assert "resultado: ENTORNO_LIMPIO" in r["evidencia"] and "rc: 0" in r["evidencia"]
        assert "(solo nombres): ninguna" in r["evidencia"]


def test_positivo_p2_variables_ordinarias(tmp_path):
    r = lanzar(tmp_path, {"LANG": "C", "MI_VARIABLE_ORDINARIA": "x", "EXPO_PUBLIC_API_URL": "http://ejemplo.invalid", "GAPTOX": "1",
                          "VR_CONVENCION": "v4", "TEMP_EXTRA": "x"})
    assert paso_la_guarda(r), r


def _segmento_fases(plantilla: pathlib.Path, lineas: list[str]) -> str:
    """ENV_U, fase() y las LINEAS DE FASE indicadas, tal cual estan en la plantilla real."""
    t = plantilla.read_text(encoding="utf-8").splitlines()
    env_u = next(x for x in t if x.startswith("ENV_U=("))
    fase = next(x for x in t if x.startswith("fase(){"))
    sel = [next(x for x in t if x.startswith(f"fase {n} ")) for n in lineas]
    return "\n".join([env_u, fase] + sel)


def fases_tras_la_guarda(d: pathlib.Path, plantilla: pathlib.Path = PLANTILLA, lib: pathlib.Path = LIB) -> dict:
    """Guarda (si existe) con un entorno limpio y, en el MISMO proceso, las lineas reales de 04_database y 08_test205: un python falso
    anota los NOMBRES que recibe la orden de la fase y si GAPTO_CLEANROOM_URL apunta al cluster local. Devuelve lo anotado."""
    g = d / "suite"; g.mkdir(parents=True); wt = d / "wt"; wt.mkdir(); f = d / "falsos"; f.mkdir()
    (f / "python").write_text('#!/usr/bin/env bash\nn="$(cygpath -u "$GAPTO_D2_OBSERVACION").nombres"; compgen -e | sort > "$n"\n'
                              'case "${GAPTO_CLEANROOM_URL:-}" in postgresql://postgres@127.0.0.1:5469/*) echo "CLEANROOM_LOCAL" >> "$n";; esac\n'
                              'exit 0\n', encoding="utf-8", newline="\n")
    os.chmod(f / "python", 0o755)
    guarda = ('vr_entorno_previo || exit 3; vr_guarda_entorno "$G" || exit 3; ' if ES_V43 else "")
    guion = (f'G={u(g)}; WT={u(wt)}; S=x; PASO=ejecucion; RUN_ID={"b" * 32}; PLANTILLA={u(plantilla)}; VR={u(VR)}; '
             f'source {u(lib)}; {guarda}PATH={u(f)}:"$PATH"; '
             'identidad(){ :; }; nueva(){ :; }; vr_sellar_fase(){ :; }; vr_registra(){ :; }; anota(){ echo "$*" >> "$G/resumen.txt"; }; '
             'vr_disposicion(){ echo "FASE $1: PASS" > "$G/$1.disposicion.txt"; }; url(){ echo "postgresql://postgres@127.0.0.1:5469/$1"; }; '
             'X(){ echo "--junitxml=$(cygpath -w "$G")\\\\$1.xml"; }\n' + _segmento_fases(plantilla, ["04_database", "08_test205"]) + "\n")
    (d / "guion.sh").write_text(guion, encoding="utf-8", newline="\n")
    p = subprocess.run([BASH, (d / "guion.sh").as_posix()], capture_output=True, text=True, encoding="utf-8", errors="replace",
                       env=entorno_limpio())
    leer = lambda n: ((g / f"{n}.entorno.json.nombres").read_text(encoding="utf-8").split()  # noqa: E731
                      if (g / f"{n}.entorno.json.nombres").is_file() else [])
    return {"rc": p.returncode, "salida": p.stdout + p.stderr, "04": leer("04_database"), "08": leer("08_test205"),
            "evidencia": (d / "suite.lanzamiento.txt").read_text(encoding="utf-8") if (d / "suite.lanzamiento.txt").is_file() else ""}


def test_positivos_p3_p4_p5_variables_fijadas_despues_por_la_plantilla(tmp_path):
    r = fases_tras_la_guarda(tmp_path)
    assert r["rc"] == 0, r
    if ES_V43:
        assert "resultado: ENTORNO_LIMPIO" in r["evidencia"], r
    for fase in ("04", "08"):  # P3: las internas de la plantilla llegan a la orden de la fase
        assert {"GAPTO_D2_OBSERVACION", "GAPTO_D2_RUN_ID", "GAPTO_D2_FASE", "PYTEST_ADDOPTS", "PYTHONPATH",
                "GAPTO_TEST_DATABASE_URL"} <= set(r[fase]), (fase, r)
    assert "GAPTO_CLEANROOM_URL" in r["04"] and "CLEANROOM_LOCAL" in r["04"], r     # P4: 04_database contra el cluster local
    assert "GAPTO_M5_CONCURRENCIA" in r["08"], r                                     # P5: concurrencia de su linea
    assert "GAPTO_CLEANROOM_URL" not in r["08"] and "GAPTO_M5_CONCURRENCIA" not in r["04"], r


# ---------- integracion: posicion de la guarda en la plantilla real ----------
@v43
def test_integracion_posicion_de_la_guarda():
    t = PLANTILLA.read_text(encoding="utf-8")
    cuerpo = t[t.index("\nset -u\n"):]
    i_lib = cuerpo.index('source "$AQUI/plantilla_suite_lib.sh"')
    i_pre = cuerpo.index('vr_entorno_previo || ')
    i_conf = cuerpo.index('source "$1"')
    i_res = cuerpo.index('vr_retirar_residuos "$E" "$G" || exit 3')
    assert cuerpo.count('vr_guarda_entorno "$G" || exit 3') == 1 and cuerpo.count("vr_entorno_previo") == 1
    i_g = cuerpo.index('vr_guarda_entorno "$G" || exit 3')
    assert i_lib < i_pre < i_conf < i_res < i_g   # decision ANTES de ejecutar el CONFIG; rechazo tras retirar residuos
    efectos = ["python -I", "vr_inicio", "cp \"$1\"", "vr_copiar_alcance", "initdb", "pg_ctl", "psq ", "vr_fase1", "fases_pytest",
               "git -C", "env |"]
    for x in efectos:
        assert cuerpo.index(x) > i_g, f"efecto antes de la guarda: {x}"
    assert "set -x" not in cuerpo and "set -o xtrace" not in cuerpo


# ---------- R-CU-08: el lanzador auxiliar queda fuera del circuito certificador ----------
def test_r_cu_08_lanzador_auxiliar_fuera_del_circuito():
    t = (GATES / "probar_plantilla_veredicto.sh").read_text(encoding="utf-8")
    for x in ("vr_resultado_final", "vr_rc_final", "99z_resultado_final", "plantilla_suite_m2.sh \"", "vr_sellado_final"):
        assert x not in t, x   # no produce el unico resultado vinculante ni lanza la plantilla del gate
    assert 'PLANTILLA="$AQUI/plantilla_suite_m2.sh"' in t   # solo como identidad del instrumento en vr_inicio


def test_r_cu_08_consumidor_rechaza_sin_99z(tmp_path):
    (tmp_path / "suite").mkdir()
    assert _consumidor(tmp_path) == 1


# ---------- comprobacion fallida en la propia funcion (solo v4.3) ----------
def _guarda_sola(d: pathlib.Path, previo: str, lib: pathlib.Path = LIB) -> subprocess.CompletedProcess:
    guion = f'PLANTILLA={u(PLANTILLA)}; VR={u(VR)}; source {u(lib)}; {previo}'
    return subprocess.run([BASH, "-c", guion], capture_output=True, text=True, encoding="utf-8", errors="replace", env=entorno_limpio())


@v43
def test_n9_sin_entorno_tomado(tmp_path):
    p = _guarda_sola(tmp_path, f'vr_guarda_entorno {u(tmp_path / "suite")}')
    assert p.returncode == 3 and "STOP_ENV_COMPROBACION_FALLIDA" in p.stdout
    assert "resultado: STOP_ENV_COMPROBACION_FALLIDA" in (tmp_path / "suite.lanzamiento.txt").read_text(encoding="utf-8")


@v43
def test_n9_evidencia_no_escribible(tmp_path):
    p = _guarda_sola(tmp_path, f'vr_entorno_previo; vr_guarda_entorno {u(tmp_path / "no_existe" / "suite")}')
    assert p.returncode == 3 and "STOP_ENV_COMPROBACION_FALLIDA" in p.stdout


@v43
def test_residuo_de_lanzamiento_retirado(tmp_path):
    e = tmp_path / "e"; e.mkdir(); (e / "suite.lanzamiento.txt").write_text("de otra ejecucion\n", encoding="utf-8")
    p = _guarda_sola(tmp_path, f'vr_retirar_residuos {u(e)} {u(e / "suite")}')
    assert p.returncode == 0 and not (e / "suite.lanzamiento.txt").exists()
    assert len(list(e.glob("_to_delete_residuo_*/suite.lanzamiento.txt"))) == 1


# ---------- mutantes M-V43-01..04 (solo v4.3) ----------
MUTANTES = [
    ("M-V43-01a puentear el rechazo (limpiar y seguir)", "plantilla", [('vr_guarda_entorno "$G" || exit 3', "true")],
     lambda d, **k: lanzar(d, NEGATIVOS["N1_cleanroom_url"], **k), "contaminado"),
    ("M-V43-01b eliminar la guarda entera", "plantilla",
     [('vr_guarda_entorno "$G" || exit 3', "true"), ("vr_entorno_previo || ", "true || ")],
     lambda d, **k: lanzar(d, NEGATIVOS["N1_cleanroom_url"], **k), "contaminado"),
    ("M-V43-02 permitir una variable prohibida relevante", "lib", [("    GAPTO_*|PG*|DATABASE_URL", "    GAPTO_D200_*|PG*|DATABASE_URL")],
     lambda d, **k: lanzar(d, NEGATIVOS["N1_cleanroom_url"], **k), "contaminado"),
    ("M-V43-03 aceptar prohibidas definidas pero vacias", "lib",
     [('    vr__prohibida "$n" || continue', '    vr__prohibida "$n" && [ -n "${!n:-}" ] || continue'),
      ('vr__prohibida "$n" && det=', 'vr__prohibida "$n" && [ -n "${!n:-}" ] && det=')],
     lambda d, **k: lanzar(d, NEGATIVOS["N7_vacia"], **k), "contaminado"),
    ("M-V43-04 ignorar un error de la comprobacion", "lib",
     [('"${VR:-/sin_comprobador}")" || r=1', '"${VR:-/sin_comprobador}")"')],
     lambda d, **k: lanzar(d, {}, sha256sum_falla=True, **k), "fallida"),
]


def _instrumento_mutado(tmp: pathlib.Path, fich: str, cambios) -> pathlib.Path:
    """Copia de scripts/gates con el mutante aplicado (la plantilla carga la libreria y el comprobador desde su carpeta)."""
    gates = tmp / "gates"
    shutil.copytree(GATES, gates, ignore=shutil.ignore_patterns("__pycache__"))
    f = gates / {"plantilla": PLANTILLA.name, "lib": LIB.name}[fich]
    t = f.read_text(encoding="utf-8")
    for viejo, nuevo in cambios:
        assert t.count(viejo) == 1, f"texto del mutante no unico o ausente: {viejo!r}"
        t = t.replace(viejo, nuevo)
    f.write_text(t, encoding="utf-8", newline="\n")
    return gates / PLANTILLA.name


@v43
@pytest.mark.parametrize("mid,fich,cambios,caso,tipo", MUTANTES, ids=[m[0] for m in MUTANTES])
def test_mutante_v43_muere(tmp_path, mid, fich, cambios, caso, tipo):
    esperado = "STOP_ENV_CONTAMINADO" if tipo == "contaminado" else "STOP_ENV_COMPROBACION_FALLIDA"
    assert rechazada(caso(tmp_path / "r"), esperado), f"{mid}: la guarda real no rechaza"
    obtenido = caso(tmp_path / "m", plantilla=_instrumento_mutado(tmp_path / "v", fich, cambios))
    assert not rechazada(obtenido, esperado), f"{mid} VIVO: {obtenido}"
    assert "TRAMPA python" in obtenido["trampas"], f"{mid}: el mutante no llega al primer efecto: {obtenido}"
