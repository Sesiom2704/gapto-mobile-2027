# ============================================================
# GAPTO MOBILE 2027
# Fichero: test_plantilla_suite_custodia.py
# Ruta: tests/gates/test_plantilla_suite_custodia.py
# Descripcion: Bateria de validacion de D2 v2 (U1, mandato 1aff709a…, decision 06e; AJ-M2R1-C-01, AJ-INC-T4-01/02/
#   05/08): el instrumento RECHAZA (a) un JUnit de otra ejecucion, (b) de otra instancia, (c) un test obligatorio
#   saltado, (d) un JUnit con errors o failures, (e) PENDIENTE_SUITE como final, (f) un log contradictorio,
#   (g) evidencia residual de una ejecucion anterior, (h) un fallo de la finalizacion con un fichero de resultado
#   favorable, y un HEAD ejecutado distinto del declarado; ademas base/OID distintos, copia de fase 1 alterada y
#   JUnit distinto del sellado. Admisor de reservas: solo nodo exacto + firma + reserva admitida + ningun otro
#   fallo. Cada guarda NUEVA tiene su mutante (texto exacto sobre veredicto_replay.py o la libreria) y un
#   metatest que exige que la bateria lo MATE (el caso que la guarda rechaza pasa a aceptarse con el mutante).
#   Sin base de datos; funciones reales en bash y python. Reutiliza los constructores de
#   test_plantilla_suite_veredicto.py (manifests y JUnit con las funciones reales del runner).
# Version: 0.1.0 (F06 06-12 U1, mandato 1aff709a…, decision 06e)
# ============================================================
from __future__ import annotations

import importlib.util
import json
import pathlib
import subprocess
import sys

import pytest

_spec = importlib.util.spec_from_file_location("tpsv", pathlib.Path(__file__).with_name("test_plantilla_suite_veredicto.py"))
B = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(B)

RUN, HEAD, COMMIT, VR, LIB = B.RUN, B.HEAD, B.COMMIT, B.VR, B.LIB
pytestmark = pytest.mark.skipif(B.BASH is None, reason="sin bash en PATH")
FIRMA = "AssertionError: ('el segundo no quedo bloqueado POR el primero (H-B3-06)', {{'escenario': '{}', 'orden': ['A', 'B']}})"
C1B = ("test_208_f05_06_m5b_concurrencia_serial", "test_c1b_dar_frente_a_op03_recuento_bajo_lock[A-primero]")
C2A = ("test_214_f04_r3_c2_reabrir_serial", "test_c2a_reabrir_frente_a_reabrir_dos_reglas_del_mismo_hecho[A-primero]")


# ---------- escenario conforme completo y sus alteraciones ----------

def _conforme(d: pathlib.Path) -> dict:
    junit = B._junit(d / "04_database.xml")
    resultado, razones = B._manifest(d / "02_manifest.json", junit)
    B._manifest(d / "02_manifest_fase1.json", None, fase1=True)
    B._sellar(d, "fase1", manifiesto=d / "02_manifest_fase1.json")
    B._sellar(d, "fase2", junit=junit)
    log = B._log(d / "04c_completar.log", resultado, [])
    return {"log": log, "rc": 0, "man": d / "02_manifest.json", "junit": junit, "s1": d / "sello_fase1.json",
            "s2": d / "sello_fase2.json", "m1": d / "02_manifest_fase1.json", "run": RUN}


def _fase2(c: dict, vr: pathlib.Path = VR) -> int:
    args = [sys.executable, "-I", str(vr), "fase2", "--log", str(c["log"]), "--rc", str(c["rc"]), "--manifiesto",
            str(c["man"]), "--head", HEAD, "--commit", COMMIT, "--junit", str(c["junit"]), "--run-id", c["run"],
            "--sello-fase1", str(c["s1"]), "--sello-fase2", str(c["s2"]), "--manifiesto-fase1", str(c["m1"])]
    return subprocess.run(args, capture_output=True, text=True).returncode


def _junit_nombre(j: pathlib.Path, nombre: str) -> None:
    j.write_text(j.read_text(encoding="utf-8").replace(f'name="gapto_{RUN}"', f'name="{nombre}"'), encoding="utf-8")


def caso_a_junit_otra_ejecucion(d):
    c = _conforme(d)
    _junit_nombre(c["junit"], "gapto_" + "b" * 32)       # JUnit de otra ejecucion, mismos totales y nombre de fichero
    B._sellar(d, "fase2", junit=c["junit"])               # incluso si se resella con su SHA
    return c


def caso_b_otra_instancia(d):
    c = _conforme(d)
    B._sellar(d, "fase2", junit=c["junit"], sysid="9999999999999999999")
    return c


def caso_b_otra_base_oid(d):
    c = _conforme(d)
    B._sellar(d, "fase2", junit=c["junit"], oid="99999")
    return c


def caso_c_obligatorio_saltado(d):
    c = _conforme(d)
    t = c["junit"].read_text(encoding="utf-8")
    mod = B.RCR.tests_exigidos_de(HEAD)[0]
    t = t.replace(f'name="test_a" file="tests/database/{mod}.py">', f'name="test_a" file="tests/database/{mod}.py"><skipped message="x"/>', 1)
    c["junit"].write_text(t.replace('skipped="0"', 'skipped="1"'), encoding="utf-8")
    resultado, razones = B._manifest(c["man"], c["junit"])
    assert resultado.startswith("FALLO_")
    c["log"] = B._log(c["log"], resultado, razones); c["rc"] = 1
    B._sellar(d, "fase2", junit=c["junit"])
    return c


def caso_d_junit_con_errors(d):
    c = _conforme(d)
    t = c["junit"].read_text(encoding="utf-8").replace('errors="0"', 'errors="1"')
    c["junit"].write_text(t.replace('name="test_a" file=', 'name="test_a" file=', 1).replace("</testcase>", '<error message="x"/></testcase>', 1), encoding="utf-8")
    B._sellar(d, "fase2", junit=c["junit"])
    return c


def caso_e_pendiente_como_final(d):
    c = _conforme(d)
    B._manifest(c["man"], None, fase1=True)
    c["log"] = B._log(c["log"], "PENDIENTE_SUITE", [])
    return c


def caso_f_log_contradictorio(d):
    c = _conforme(d)
    ok = f"PASS_INSTANCE_BOOTSTRAP_F03_0001_{HEAD}"
    c["log"].write_text(c["log"].read_text(encoding="utf-8") + f"VEREDICTO: FALLO_INSTANCE_BOOTSTRAP_F03_0001_{HEAD}\n", encoding="utf-8")
    assert ok in c["log"].read_text(encoding="utf-8")
    return c


def caso_g_sello_residual(d):
    c = _conforme(d)
    B._sellar(d, "fase1", run="c" * 32, manifiesto=c["m1"])   # sello de una ejecucion anterior
    return c


def caso_h_finalizacion_fallida(d):
    c = _conforme(d)
    c["rc"] = 1                                              # el runner fallo al completar aunque haya ficheros favorables
    (d / "veredicto_replay_conforme.txt").write_text("VEREDICTO CONFORME (fase2): PASS_… (residual)\n", encoding="utf-8")
    return c


def caso_head_distinto(d):
    c = _conforme(d)
    B._sellar(d, "fase2", junit=c["junit"], head="f" * 40)
    return c


def caso_arbol_sucio(d):
    c = _conforme(d)
    B._sellar(d, "fase1", manifiesto=c["m1"], limpio="0")
    return c


def caso_copia_fase1_alterada(d):
    c = _conforme(d)
    m = json.loads(c["m1"].read_text(encoding="utf-8")); m["generado_utc"] = "alterado"
    c["m1"].write_text(json.dumps(m), encoding="utf-8")
    return c


def caso_junit_no_sellado(d):
    c = _conforme(d)
    c["junit"].write_text(c["junit"].read_text(encoding="utf-8") + "\n", encoding="utf-8")   # mismo contenido util, SHA distinto
    return c


def caso_base_del_manifest_distinta(d):
    c = _conforme(d)
    for e in ("fase1", "fase2"):
        B._sellar(d, e, base="otra", manifiesto=c["m1"] if e == "fase1" else None, junit=c["junit"] if e == "fase2" else None)
    return c


RECHAZOS = [caso_a_junit_otra_ejecucion, caso_b_otra_instancia, caso_b_otra_base_oid, caso_c_obligatorio_saltado,
            caso_d_junit_con_errors, caso_e_pendiente_como_final, caso_f_log_contradictorio, caso_g_sello_residual,
            caso_h_finalizacion_fallida, caso_head_distinto, caso_arbol_sucio, caso_copia_fase1_alterada,
            caso_junit_no_sellado, caso_base_del_manifest_distinta]


def test_conforme_completo_se_acepta(tmp_path):
    assert _fase2(_conforme(tmp_path)) == 0


@pytest.mark.parametrize("caso", RECHAZOS, ids=lambda c: c.__name__)
def test_fase2_rechaza(tmp_path, caso):
    assert _fase2(caso(tmp_path)) == 1


def test_g_inicio_rechaza_carpeta_con_residuos(tmp_path):
    g = tmp_path / "suite"; g.mkdir(); (g / "veredicto_replay_conforme.txt").write_text("viejo\n", encoding="utf-8")
    r = B._bash(LIB, tmp_path, f'PLANTILLA="{B.PLANTILLA.as_posix()}"; vr_inicio "$(cygpath -u "{g.as_posix()}")"')
    assert r.returncode == 3
    nueva = tmp_path / "nueva"
    r = B._bash(LIB, tmp_path, f'PLANTILLA="{B.PLANTILLA.as_posix()}"; vr_inicio "$(cygpath -u "{nueva.as_posix()}")" && echo "$PYTEST_ADDOPTS"')
    assert r.returncode == 0 and "junit_suite_name=gapto_" in r.stdout and (nueva / "00_run_id.txt").is_file()


def test_h_cierre_rechaza_veredicto_de_otra_ejecucion(tmp_path):
    (tmp_path / "veredicto_replay_conforme.txt").write_text(
        f'VEREDICTO CONFORME (fase2): PASS_INSTANCE_BOOTSTRAP_F03_0001_{HEAD} · {{"run_id": "{"d" * 32}"}}\n', encoding="utf-8")
    assert B._bash(LIB, tmp_path, "vr_cierre prueba").returncode == 5


# ---------- admisor de reservas ----------

def _junit_fallo(d: pathlib.Path, modulo: str, nodo: str, msg: str, tag: str = "failure", extra: str = "",
                 nombre: str = f"gapto_{RUN}") -> pathlib.Path:
    j = d / "f.xml"
    m = msg.replace("&", "&amp;").replace('"', "&quot;").replace("'", "&apos;").replace("<", "&lt;")
    j.write_text(f'<testsuites><testsuite name="{nombre}" tests="3" failures="1" errors="0" skipped="0">'
                 f'<testcase classname="{modulo}" name="ok"/><testcase classname="{modulo}" name="{nodo}"><{tag} message="{m}"/></testcase>'
                 f'{extra}</testsuite></testsuites>', encoding="utf-8")
    return j


def _disp(j: pathlib.Path, rc: int = 1, vr: pathlib.Path = VR) -> int:
    return subprocess.run([sys.executable, "-I", str(vr), "disposicion", "--fase", "x", "--rc", str(rc), "--junit", str(j),
                           "--run-id", RUN, "--reservas", str(B.RESERVAS)], capture_output=True, text=True).returncode


def adm_c1b_admitida(d):
    return _junit_fallo(d, *C1B, FIRMA.format("C1b")), 1


def adm_c1b_firma_distinta(d):
    return _junit_fallo(d, *C1B, "AssertionError: assert 409 == 200"), 1


def adm_c2a_no_admitida(d):
    return _junit_fallo(d, *C2A, FIRMA.format("C2a")), 1


def adm_c1b_como_error(d):
    return _junit_fallo(d, *C1B, FIRMA.format("C1b"), tag="error"), 1


def adm_c1b_y_otro_fallo(d):
    otro = f'<testcase classname="{C1B[0]}" name="test_c1a_otro"><failure message="x"/></testcase>'
    return _junit_fallo(d, *C1B, FIRMA.format("C1b"), extra=otro), 1


def adm_rc0_con_fallos(d):
    return _junit_fallo(d, *C1B, FIRMA.format("C1b")), 0


def adm_rc_sin_fallos(d):
    j = d / "f.xml"
    j.write_text(f'<testsuites><testsuite name="gapto_{RUN}" tests="1" failures="0" errors="0" skipped="0">'
                 f'<testcase classname="m" name="ok"/></testsuite></testsuites>', encoding="utf-8")
    return j, 2


def adm_junit_otra_ejecucion(d):
    return _junit_fallo(d, *C1B, FIRMA.format("C1b"), nombre="gapto_" + "e" * 32), 1


ADM_NO_PASS = [adm_c1b_firma_distinta, adm_c2a_no_admitida, adm_c1b_como_error, adm_c1b_y_otro_fallo,
               adm_rc0_con_fallos, adm_rc_sin_fallos, adm_junit_otra_ejecucion]


def test_admisor_admite_c1b_con_firma(tmp_path):
    assert _disp(*adm_c1b_admitida(tmp_path)) == 3


@pytest.mark.parametrize("caso", ADM_NO_PASS, ids=lambda c: c.__name__)
def test_admisor_no_pass(tmp_path, caso):
    assert _disp(*caso(tmp_path)) == 1


# ---------- mutantes de cada guarda nueva (metatest) ----------
# (id, fichero, texto exacto original, sustitucion, caso que la guarda rechaza)
MUTANTES = [
    ("M-CUS-01 JUnit de esta ejecucion", "vr", "    if run_id and nombres != [_nombre_suite(run_id)]:",
     "    if False:", caso_a_junit_otra_ejecucion),
    ("M-CUS-02 instancia/base iguales entre fases", "vr", 'for clave in ("instancia", "base", "herramientas"):',
     'for clave in ("herramientas",):', caso_b_otra_instancia),
    ("M-CUS-03 HEAD observado", "vr", "    if s.get(\"head_observado\") != commit:", "    if False:", caso_head_distinto),
    ("M-CUS-04 run_id del sello", "vr", "    if s.get(\"run_id\") != run_id:", "    if False:", caso_g_sello_residual),
    ("M-CUS-05 arbol limpio", "vr", "    if s.get(\"arbol_limpio\") is not True:", "    if False:", caso_arbol_sucio),
    ("M-CUS-06 JUnit sellado", "vr", "    if (s2.get(\"junit\") or {}).get(\"sha256\") != datos[\"junit_sha256\"]:",
     "    if False:", caso_junit_no_sellado),
    ("M-CUS-07 copia de fase 1", "vr", "        if _sha(manifiesto1) != s1.get(\"manifiesto_sha256\"):", "        if False:",
     caso_copia_fase1_alterada),
    ("M-CUS-08 base sellada = base del manifest", "vr",
     "    if (s2.get(\"base\") or {}).get(\"nombre\") != observado.get(\"base\"):", "    if False:", caso_base_del_manifest_distinta),
]
MUT_ADM = [
    ("M-ADM-01 firma", "        if not re.search(entrada[\"firma\"], msg):", "        if False:", adm_c1b_firma_distinta),
    ("M-ADM-02 admitida", "        if not entrada.get(\"admitida\"):", "        if False:", adm_c2a_no_admitida),
    ("M-ADM-03 error nunca es reserva", "        if tag != \"failure\":", "        if False:", adm_c1b_como_error),
    ("M-ADM-04 rc 0 con fallos", "    if rc == 0:\n        return \"NO-PASS\", [\"rc=0 con fallos", "    if False:\n        return \"NO-PASS\", [\"rc=0 con fallos",
     adm_rc0_con_fallos),
    ("M-ADM-05 rc sin fallos", "        if rc != 0:\n            return \"NO-PASS\", [f\"rc={rc} sin fallos",
     "        if False:\n            return \"NO-PASS\", [f\"rc={rc} sin fallos", adm_rc_sin_fallos),
    ("M-ADM-06 JUnit de esta ejecucion (fase)", "    if nombres != [_nombre_suite(run_id)]:\n        return \"NO-PASS\"",
     "    if False:\n        return \"NO-PASS\"", adm_junit_otra_ejecucion),
]


def _mutar(tmp: pathlib.Path, original: pathlib.Path, viejo: str, nuevo: str) -> pathlib.Path:
    t = original.read_text(encoding="utf-8")
    assert t.count(viejo) == 1, f"texto del mutante no unico o ausente: {viejo!r}"
    m = tmp / original.name
    m.write_text(t.replace(viejo, nuevo), encoding="utf-8")
    return m


@pytest.mark.parametrize("mid,_f,viejo,nuevo,caso", MUTANTES, ids=[m[0] for m in MUTANTES])
def test_mutante_de_custodia_muere(tmp_path, mid, _f, viejo, nuevo, caso):
    (tmp_path / "r").mkdir(); (tmp_path / "m").mkdir(); (tmp_path / "v").mkdir()
    assert _fase2(caso(tmp_path / "r")) == 1                          # la guarda real rechaza
    mut = _mutar(tmp_path / "v", VR, viejo, nuevo)
    assert _fase2(caso(tmp_path / "m"), vr=mut) == 0, f"{mid} VIVO"   # sin la guarda se acepta: la bateria lo mata


@pytest.mark.parametrize("mid,viejo,nuevo,caso", MUT_ADM, ids=[m[0] for m in MUT_ADM])
def test_mutante_del_admisor_muere(tmp_path, mid, viejo, nuevo, caso):
    (tmp_path / "r").mkdir(); (tmp_path / "m").mkdir(); (tmp_path / "v").mkdir()
    assert _disp(*caso(tmp_path / "r")) == 1
    mut = _mutar(tmp_path / "v", VR, viejo, nuevo)
    assert _disp(*caso(tmp_path / "m"), vr=mut) != 1, f"{mid} VIVO"


def test_mutante_inicio_sin_carpeta_vacia_muere(tmp_path):
    mut = _mutar(tmp_path, LIB, '  if [ -e "$1" ] && [ -n "$(ls -A "$1" 2>/dev/null)" ]; then', "  if false; then")
    g = tmp_path / "suite"; g.mkdir(); (g / "residuo").write_text("x", encoding="utf-8")
    orden = f'PLANTILLA="{B.PLANTILLA.as_posix()}"; vr_inicio "$(cygpath -u "{g.as_posix()}")"'
    assert B._bash(LIB, tmp_path, orden).returncode == 3
    assert B._bash(mut, tmp_path, orden).returncode == 0, "M-CUS-09 VIVO"


def test_mutante_cierre_sin_run_id_muere(tmp_path):
    mut = _mutar(tmp_path, LIB, ' \\\n     || ! grep -q "\\"run_id\\": \\"${RUN_ID:-sin_run_id}\\"" "$G/veredicto_replay_conforme.txt"; then', "; then")
    (tmp_path / "veredicto_replay_conforme.txt").write_text(
        f'VEREDICTO CONFORME (fase2): PASS_INSTANCE_BOOTSTRAP_F03_0001_{HEAD} · {{"run_id": "{"d" * 32}"}}\n', encoding="utf-8")
    assert B._bash(LIB, tmp_path, "vr_cierre prueba").returncode == 5
    assert B._bash(mut, tmp_path, "vr_cierre prueba").returncode == 0, "M-CUS-10 VIVO"
