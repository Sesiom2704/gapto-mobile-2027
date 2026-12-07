# ============================================================
# GAPTO MOBILE 2027
# Fichero: test_plantilla_suite_d2v3.py
# Ruta: tests/gates/test_plantilla_suite_d2v3.py
# Descripcion: Bateria discriminante de D2 v3 (dictamen P1, AJ-P1-04; mandato ab324972…, decision 07e). Casos de
#   la revisora REV-D2-01..04 tal como los describe el dictamen y, ademas, omision de una fase obligatoria,
#   duplicado de fase y XML de otra fase de la misma ejecucion. Cada caso exige el resultado CORRECTO (NO-PASS);
#   con D2 v2 (3402b473) estos casos FALLAN (v2 da el falso PASS que encontro la revisora) y con D2 v3 pasan.
#   El instrumento bajo prueba se elige con GAPTO_D2_RAIZ (carpeta con scripts/gates/veredicto_replay.py y
#   plantilla_suite_lib.sh); por defecto, el de este arbol. La interfaz se adapta a la version (v2 no tiene
#   --fases, --sello-fase ni el testsuite por fase). Mutantes: uno por cada guarda nueva (causa, rc,
#   reconciliacion del JUnit, fase integramente saltada, completitud por omision y por duplicado, identidad de
#   fase); cada uno MUERE por su caso (solo contra v3). Sin base de datos.
# Version: 0.1.0 (F06 07-12, mandato ab324972…, decision 07e: D2 v3)
# Version: 0.2.0 (F06 07-12, mandato 5149ce2b…, decision 07e; AJ-P2-03): reservas_m2_v2.json (C1b y C2a admitidas) cumple
#   el admisor estricto: solo dos entradas, nodos exactos (2 cada una), firma anclada, causa, decision, receptor y
#   condicion de retirada; y el admisor real admite con ella los fallos C1b y C2a con su firma.
# Version: 0.3.0 (F06 07-12, mandato e7b6bb90…, decision 07h: D2 v4): contra la v4 los casos se ejecutan en la
#   convencion RETROSPECTIVA v3 («--convencion v3», VR_CONVENCION=v3), con los mismos asertos. Correccion: el control
#   de reservas_m2_v2.json evaluaba C2a en la fase 08b_test208 (el defecto REV-D2V3-03 que la v4 corrige: la reserva
#   de 08c no se extiende a 08b); ahora cada reserva se evalua en SU fase (C1b 08b, C2a 08c). _reserva_valida de la v4
#   devuelve (faltas, notas).
# ============================================================
from __future__ import annotations

import json
import os
import pathlib
import shutil
import subprocess
import sys

import pytest

RAIZ_REPO = pathlib.Path(__file__).resolve().parents[2]
RAIZ = pathlib.Path(os.environ.get("GAPTO_D2_RAIZ") or RAIZ_REPO)
VR = RAIZ / "scripts" / "gates" / "veredicto_replay.py"
LIB = RAIZ / "scripts" / "gates" / "plantilla_suite_lib.sh"
ES_V3 = "Version: 0.3.0" in VR.read_text(encoding="utf-8")
ES_V4 = "Version: 0.4.0" in VR.read_text(encoding="utf-8")
CONV = ["--convencion", "v3"] if ES_V4 else []
BASH = shutil.which("bash")
RUN = "a" * 32
HEAD = "0356"
FIRMA = "AssertionError: ('el segundo no quedo bloqueado POR el primero (H-B3-06)', {{'escenario': '{}', 'orden': ['A', 'B']}})"
C1B_MOD = "test_208_f05_06_m5b_concurrencia_serial"
C1B_NODO = "test_c1b_dar_frente_a_op03_recuento_bajo_lock[A-primero]"
SEL_208 = ["tests/api/test_208_f05_06_m5b_concurrencia_serial.py"]
SEL_329 = ["tests/api/test_329_f06_t4_mant_rol_runtime.py"]
pytestmark = pytest.mark.skipif(BASH is None, reason="sin bash en PATH")

FASES = {"version": 1, "fases": [
    {"fase": "02_replay_fase1", "tipo": "replay"},
    {"fase": "04_database", "tipo": "pytest", "seleccion": ["tests/database"], "prefijo": "tests.database.",
     "modulos_min": 1, "skipped": "permitidos"},
    {"fase": "04c_veredicto", "tipo": "replay"},
    {"fase": "08b_test208", "tipo": "pytest", "seleccion": SEL_208, "modulos": [C1B_MOD], "skipped": "ninguno"},
    {"fase": "10_mant_rol_t329_1", "tipo": "pytest", "seleccion": SEL_329, "modulos": ["test_329_f06_t4_mant_rol_runtime"], "skipped": "ninguno"},
    {"fase": "10_mant_rol_t329_2", "tipo": "pytest", "seleccion": SEL_329, "modulos": ["test_329_f06_t4_mant_rol_runtime"], "skipped": "ninguno"},
]}
RESERVA_C1B = {"id": "C1b", "modulo": C1B_MOD, "nodos": [C1B_NODO, C1B_NODO.replace("A-primero", "B-primero")],
               "firma": "^AssertionError: \\('el segundo no quedo bloqueado POR el primero \\(H-B3-06\\)', \\{'escenario': 'C1b', ",
               "causa": "DIAGNOSTICO_C1b_T208_v1.0.md (b903b829…)", "decision": "F06-00 06e.1", "receptor": "PC-C1b-1",
               "admitida": True}


def _suite(fase: str) -> str:
    return f"gapto_{RUN}__{fase}" if ES_V3 else f"gapto_{RUN}"


def _esc(s: str) -> str:
    return s.replace("&", "&amp;").replace('"', "&quot;").replace("'", "&apos;").replace("<", "&lt;")


def _xml(d: pathlib.Path, fase: str, cuerpo: str, tests: int, failures: int = 0, errors: int = 0, skipped: int = 0,
         nombre: str | None = None) -> pathlib.Path:
    j = d / f"{fase}.xml"
    j.write_text(f'<?xml version="1.0" encoding="utf-8"?><testsuites name="pytest tests"><testsuite name="{nombre or _suite(fase)}" '
                 f'errors="{errors}" failures="{failures}" skipped="{skipped}" tests="{tests}">{cuerpo}</testsuite></testsuites>',
                 encoding="utf-8")
    return j


def _tc(mod: str, nombre: str, dentro: str = "") -> str:
    return f'<testcase classname="{mod}" name="{nombre}">{dentro}</testcase>'


def _preparar(d: pathlib.Path, reservas: list[dict]) -> tuple[pathlib.Path, pathlib.Path]:
    f = d / "fases.json"; f.write_text(json.dumps(FASES), encoding="utf-8")
    r = d / "reservas.json"; r.write_text(json.dumps(reservas), encoding="utf-8")
    return f, r


def _sellar_fase(d: pathlib.Path, fase: str, junit: pathlib.Path, seleccion: list[str], vr: pathlib.Path = VR) -> pathlib.Path:
    s = d / f"{fase}.sello.json"
    if ES_V3:
        subprocess.run([sys.executable, "-I", str(vr), "sellar-fase", "--salida", str(s), "--run-id", RUN, "--fase", fase,
                        "--base", "m2g_x", "--oid", "16500", "--rc-sql", "0", "--junit", str(junit), "--seleccion", *seleccion],
                       check=True, capture_output=True)
    return s


def _disp(d: pathlib.Path, fase: str, junit: pathlib.Path, rc: int, reservas: list[dict], seleccion: list[str],
          vr: pathlib.Path = VR, sellar: bool = True) -> tuple[int, str]:
    f, r = _preparar(d, reservas)
    args = [sys.executable, "-I", str(vr), "disposicion", "--fase", fase, "--rc", str(rc), "--junit", str(junit),
            "--run-id", RUN, "--reservas", str(r)]
    if ES_V3:
        s = _sellar_fase(d, fase, junit, seleccion, vr) if sellar else d / f"{fase}.sello.json"
        args += ["--fases", str(f), "--sello-fase", str(s)]
    p = subprocess.run(args + CONV, capture_output=True, text=True, encoding="utf-8")
    return p.returncode, p.stdout


def _cierre(d: pathlib.Path, filas: list[tuple[str, str]], lib: pathlib.Path = LIB, vr: pathlib.Path = VR) -> tuple[int, str]:
    f, r = _preparar(d, [RESERVA_C1B])
    (d / "veredicto_replay_conforme.txt").write_text(
        f'VEREDICTO CONFORME (fase2): PASS_INSTANCE_BOOTSTRAP_F03_0001_{HEAD} · {{"run_id": "{RUN}"}}\n', encoding="utf-8")
    (d / "fases_disposicion.tsv").write_text("".join(f"{a}\t{b}\n" for a, b in filas), encoding="utf-8")
    for a, b in filas:
        if b.startswith("RESERVA"):
            with open(d / "reservas_admitidas.txt", "a", encoding="utf-8") as h: h.write(a + "\n")
        elif b != "PASS":
            with open(d / "fases_con_fallos.txt", "a", encoding="utf-8") as h: h.write(a + "\n")
    guion = (f'G="$(cygpath -u "{d.as_posix()}")"; VR="{vr.as_posix()}"; FASES="{f.as_posix()}"; RESERVAS="{r.as_posix()}"; '
             f'RUN_ID={RUN}; VR_CONVENCION=v3; R="$G/resumen.txt"; anota(){{ echo "$*" >> "$R"; }}; source "$(cygpath -u "{lib.as_posix()}")"; vr_cierre prueba')
    p = subprocess.run([BASH, "-c", guion], capture_output=True, text=True, encoding="utf-8", errors="replace")
    return p.returncode, (d / "resumen.txt").read_text(encoding="utf-8") if (d / "resumen.txt").exists() else ""


TODAS = [("02_replay_fase1", "PASS"), ("04_database", "PASS"), ("04c_veredicto", "PASS"), ("08b_test208", "RESERVA ADMITIDA C1b"),
         ("10_mant_rol_t329_1", "PASS"), ("10_mant_rol_t329_2", "PASS")]


# ---------- casos (cada uno devuelve (rc del instrumento, salida)); el resultado CORRECTO es NO-PASS ----------

def rev_d2_01_reserva_sin_causa(d, vr=VR):
    """Reserva con nodo y firma correctos, admitida=true y causa=null -> NO-PASS (v2: RESERVA ADMITIDA C1b)."""
    res = dict(RESERVA_C1B, causa=None)
    j = _xml(d, "08b_test208", _tc(C1B_MOD, "ok") + _tc(C1B_MOD, C1B_NODO, f'<failure message="{_esc(FIRMA.format("C1b"))}"/>'), 2, failures=1)
    return _disp(d, "08b_test208", j, 1, [res], SEL_208, vr)


def rev_d2_02_reserva_con_rc2(d, vr=VR):
    """Reserva coincidente con rc=2 del proceso pytest (interrupcion) -> NO-PASS (v2: RESERVA ADMITIDA C1b)."""
    j = _xml(d, "08b_test208", _tc(C1B_MOD, "ok") + _tc(C1B_MOD, C1B_NODO, f'<failure message="{_esc(FIRMA.format("C1b"))}"/>'), 2, failures=1)
    return _disp(d, "08b_test208", j, 2, [RESERVA_C1B], SEL_208, vr)


def rev_d2_03_junit_contradictorio(d, vr=VR):
    """tests=1, failures=1 sin <failure> en el testcase y rc=0 -> NO-PASS (v2: PASS)."""
    j = _xml(d, "08b_test208", _tc(C1B_MOD, "test_x"), 1, failures=1)
    return _disp(d, "08b_test208", j, 0, [RESERVA_C1B], SEL_208, vr)


def rev_d2_04_fase_integramente_saltada(d, vr=VR):
    """tests=1, skipped=1, rc=0 en una fase obligatoria con skipped permitidos -> NO-PASS (v2: PASS)."""
    j = _xml(d, "04_database", _tc("tests.database.test_001_bootstrap", "test_a", '<skipped message="x"/>'), 1, skipped=1)
    return _disp(d, "04_database", j, 0, [RESERVA_C1B], ["tests/database"], vr)


def otra_fase_misma_ejecucion(d, vr=VR):
    """El XML de 10_mant_rol_t329_2 (misma seleccion y modulos) presentado como 10_mant_rol_t329_1 -> NO-PASS (v2: PASS)."""
    j = _xml(d, "10_mant_rol_t329_1", _tc("test_329_f06_t4_mant_rol_runtime", "test_a"), 1, nombre=_suite("10_mant_rol_t329_2"))
    return _disp(d, "10_mant_rol_t329_1", j, 0, [RESERVA_C1B], SEL_329, vr)


def omision_de_fase(d, lib=LIB, vr=VR):
    """Falta la disposicion de 10_mant_rol_t329_2 (fase obligatoria) -> NO-PASS rc 4 (v2: PASS rc 0)."""
    return _cierre(d, [x for x in TODAS if x[0] != "10_mant_rol_t329_2"], lib, vr)


def duplicado_de_fase(d, lib=LIB, vr=VR):
    """10_mant_rol_t329_1 con dos disposiciones -> NO-PASS rc 4 (v2: PASS rc 0)."""
    return _cierre(d, TODAS + [("10_mant_rol_t329_1", "PASS")], lib, vr)


CASOS_DISP = [rev_d2_01_reserva_sin_causa, rev_d2_02_reserva_con_rc2, rev_d2_03_junit_contradictorio,
              rev_d2_04_fase_integramente_saltada, otra_fase_misma_ejecucion]
CASOS_CIERRE = [omision_de_fase, duplicado_de_fase]


@pytest.mark.parametrize("caso", CASOS_DISP, ids=lambda c: c.__name__)
def test_caso_nuevo_disposicion_es_no_pass(tmp_path, caso):
    rc, out = caso(tmp_path)
    assert rc == 1 and "NO-PASS" in out, f"{caso.__name__}: rc={rc} salida={out!r}"


@pytest.mark.parametrize("caso", CASOS_CIERRE, ids=lambda c: c.__name__)
def test_caso_nuevo_cierre_es_no_pass(tmp_path, caso):
    rc, out = caso(tmp_path)
    assert rc == 4 and "NO-PASS" in out, f"{caso.__name__}: rc={rc} salida={out!r}"


# ---------- controles positivos (deben seguir aceptandose en v2 y en v3) ----------

def test_control_reserva_completa_se_admite(tmp_path):
    j = _xml(tmp_path, "08b_test208", _tc(C1B_MOD, "ok") + _tc(C1B_MOD, C1B_NODO, f'<failure message="{_esc(FIRMA.format("C1b"))}"/>'), 2, failures=1)
    rc, out = _disp(tmp_path, "08b_test208", j, 1, [RESERVA_C1B], SEL_208)
    assert rc == 3 and "RESERVA ADMITIDA C1b" in out


def test_control_skipped_autorizados_no_se_rechazan(tmp_path):
    """56 skipped de tests/database con politica «permitidos»: PASS (no se impone cero skipped)."""
    cuerpo = _tc("tests.database.test_001_bootstrap", "test_a") + _tc("tests.database.test_002_x", "test_b", '<skipped message="gate"/>')
    j = _xml(tmp_path, "04_database", cuerpo, 2, skipped=1)
    rc, out = _disp(tmp_path, "04_database", j, 0, [RESERVA_C1B], ["tests/database"])
    assert rc == 0 and "PASS" in out


def test_control_cierre_completo_pasa(tmp_path):
    rc, out = _cierre(tmp_path, TODAS)
    assert rc == 0 and "PASS CON RESERVAS ADMITIDAS" in out


# ---------- solo v3: guardas complementarias ----------

v3 = pytest.mark.skipif(not ES_V3, reason="guarda nueva de D2 v3")


@v3
def test_v3_fase_no_declarada_en_cierre(tmp_path):
    rc, out = _cierre(tmp_path, TODAS + [("99_inventada", "PASS")])
    assert rc == 4 and "fase no declarada" in out


@v3
def test_v3_estado_no_valido_en_cierre(tmp_path):
    rc, out = _cierre(tmp_path, [x if x[0] != "04_database" else ("04_database", "OK") for x in TODAS])
    assert rc == 4 and "estado no valido" in out


@v3
def test_v3_sin_sello_de_fase(tmp_path):
    j = _xml(tmp_path, "08b_test208", _tc(C1B_MOD, "ok"), 1)
    rc, out = _disp(tmp_path, "08b_test208", j, 0, [RESERVA_C1B], SEL_208, sellar=False)
    assert rc == 1 and "sello de la fase" in out


@v3
def test_v3_modulos_de_otra_seleccion(tmp_path):
    j = _xml(tmp_path, "08b_test208", _tc("test_214_f04_r3_c2_reabrir_serial", "ok"), 1)
    rc, out = _disp(tmp_path, "08b_test208", j, 0, [RESERVA_C1B], SEL_208)
    assert rc == 1 and "modulos" in out


@v3
@pytest.mark.parametrize("campo", ["causa", "decision", "receptor"])
def test_v3_reserva_sin_campo_obligatorio(tmp_path, campo):
    j = _xml(tmp_path, "08b_test208", _tc(C1B_MOD, C1B_NODO, f'<failure message="{_esc(FIRMA.format("C1b"))}"/>'), 1, failures=1)
    rc, out = _disp(tmp_path, "08b_test208", j, 1, [dict(RESERVA_C1B, **{campo: ""})], SEL_208)
    assert rc == 1 and f"{campo} vacio" in out


@v3
@pytest.mark.parametrize("admitida", ["true", 1, "si"])
def test_v3_admitida_debe_ser_booleano(tmp_path, admitida):
    j = _xml(tmp_path, "08b_test208", _tc(C1B_MOD, C1B_NODO, f'<failure message="{_esc(FIRMA.format("C1b"))}"/>'), 1, failures=1)
    rc, out = _disp(tmp_path, "08b_test208", j, 1, [dict(RESERVA_C1B, admitida=admitida)], SEL_208)
    assert rc == 1 and "booleano" in out


@v3
@pytest.mark.parametrize("rc_proceso", [3, 4, 5])
def test_v3_otros_rc_nunca_se_absorben(tmp_path, rc_proceso):
    j = _xml(tmp_path, "08b_test208", _tc(C1B_MOD, C1B_NODO, f'<failure message="{_esc(FIRMA.format("C1b"))}"/>'), 1, failures=1)
    rc, out = _disp(tmp_path, "08b_test208", j, rc_proceso, [RESERVA_C1B], SEL_208)
    assert rc == 1


# ---------- mutantes de cada guarda nueva (solo v3) ----------
# (id, fichero, texto exacto original, sustitucion, caso)
MUTANTES = [
    ("M-V3-01 causa", "vr", '    for campo in ("id", "modulo", "causa", "decision", "receptor"):',
     '    for campo in ("id", "modulo", "decision", "receptor"):', rev_d2_01_reserva_sin_causa),
    ("M-V3-02 rc de fallo ordinario", "vr", "    if rc != 1:\n", "    if False:\n", rev_d2_02_reserva_con_rc2),
    ("M-V3-03 reconciliacion del JUnit", "vr", "            elif declarado != c[clave]:", "            elif False:",
     rev_d2_03_junit_contradictorio),
    ("M-V3-04 fase integramente saltada", "vr",
     '    if tot["skipped"] == tot["tests"] and not pol.get("todo_saltado_admitido", False):', "    if False:",
     rev_d2_04_fase_integramente_saltada),
    ("M-V3-05 completitud (omision)", "vr", '            problemas.append(f"{f} (sin disposicion: omitida)")', "            pass",
     omision_de_fase),
    ("M-V3-06 completitud (duplicado)", "vr", "        if len(es) > 1:", "        if False:", duplicado_de_fase),
    ("M-V3-07 identidad de fase", "vr", "    if esperado_nombre is not None and nombres != [esperado_nombre]:\n        return \"NO-PASS\"",
     "    if False:\n        return \"NO-PASS\"", otra_fase_misma_ejecucion),
]


def _mutar(tmp: pathlib.Path, original: pathlib.Path, viejo: str, nuevo: str) -> pathlib.Path:
    t = original.read_text(encoding="utf-8")
    assert t.count(viejo) == 1, f"texto del mutante no unico o ausente: {viejo!r}"
    m = tmp / original.name
    m.write_text(t.replace(viejo, nuevo), encoding="utf-8")
    return m


@v3
@pytest.mark.parametrize("mid,_f,viejo,nuevo,caso", MUTANTES, ids=[m[0] for m in MUTANTES])
def test_mutante_v3_muere(tmp_path, mid, _f, viejo, nuevo, caso):
    for x in ("r", "m", "v"):
        (tmp_path / x).mkdir()
    real = caso(tmp_path / "r")
    assert real[0] in (1, 4), f"{mid}: la guarda real no rechaza: {real}"
    mut = _mutar(tmp_path / "v", VR, viejo, nuevo)
    if caso in CASOS_CIERRE:
        obtenido = caso(tmp_path / "m", LIB, mut)
    else:
        obtenido = caso(tmp_path / "m", mut)
    assert obtenido[0] not in (1, 4), f"{mid} VIVO: sin la guarda el caso sigue rechazado: {obtenido}"


# ---------- reservas formalizadas (AJ-P2-03): reservas_m2_v2.json ----------

RESERVAS_V2 = RAIZ_REPO / "scripts" / "gates" / "reservas_m2_v2.json"


@v3
def test_reservas_v2_solo_c1b_y_c2a_completas():
    import importlib.util
    spec = importlib.util.spec_from_file_location("vr3", VR); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    d = json.loads(RESERVAS_V2.read_text(encoding="utf-8"))
    assert [e["id"] for e in d] == ["C1b", "C2a"]
    for e in d:
        assert (m._reserva_valida(e, "v3")[0] if ES_V4 else m._reserva_valida(e)) == [], e["id"]
        assert len(e["nodos"]) == 2 and all(n.endswith(("[A-primero]", "[B-primero]")) for n in e["nodos"])
        assert e["condicion_retirada"].strip() and e["receptor"] == "PC-C1b-1"
    c2a = d[1]
    assert c2a["nodos"] == ["test_c2a_reabrir_frente_a_reabrir_dos_reglas_del_mismo_hecho[A-primero]",
                            "test_c2a_reabrir_frente_a_reabrir_dos_reglas_del_mismo_hecho[B-primero]"]


@v3
@pytest.mark.parametrize("esc,fase,mod,nodo", [
    ("C1b", "08b_test208", C1B_MOD, C1B_NODO),
    ("C2a", "08c_test214", "test_214_f04_r3_c2_reabrir_serial", "test_c2a_reabrir_frente_a_reabrir_dos_reglas_del_mismo_hecho[B-primero]")])
def test_reservas_v2_admiten_por_firma_exacta(tmp_path, esc, fase, mod, nodo):
    sel = [f"tests/api/{mod}.py"]
    j = _xml(tmp_path, fase, _tc(mod, "ok") + _tc(mod, nodo, f'<failure message="{_esc(FIRMA.format(esc))}"/>'), 2, failures=1)
    fases = dict(FASES); fases["fases"] = FASES["fases"] + [{"fase": "08c_test214", "tipo": "pytest", "seleccion": sel, "skipped": "ninguno"}]
    (tmp_path / "f.json").write_text(json.dumps(fases), encoding="utf-8")
    s = _sellar_fase(tmp_path, fase, j, sel)
    p = subprocess.run([sys.executable, "-I", str(VR), "disposicion", "--fase", fase, "--rc", "1", "--junit", str(j),
                        "--run-id", RUN, "--reservas", str(RESERVAS_V2), "--fases", str(tmp_path / "f.json"), "--sello-fase", str(s)] + CONV,
                       capture_output=True, text=True, encoding="utf-8")
    assert p.returncode == 3 and f"RESERVA ADMITIDA {esc}" in p.stdout
    # nombre parcial del nodo: no se admite
    j2 = _xml(tmp_path, fase, _tc(mod, nodo.split("[")[0], f'<failure message="{_esc(FIRMA.format(esc))}"/>'), 1, failures=1)
    s2 = _sellar_fase(tmp_path, fase, j2, sel)
    p2 = subprocess.run([sys.executable, "-I", str(VR), "disposicion", "--fase", fase, "--rc", "1", "--junit", str(j2),
                         "--run-id", RUN, "--reservas", str(RESERVAS_V2), "--fases", str(tmp_path / "f.json"), "--sello-fase", str(s2)] + CONV,
                        capture_output=True, text=True, encoding="utf-8")
    assert p2.returncode == 1
