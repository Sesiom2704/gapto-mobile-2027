# ============================================================
# GAPTO MOBILE 2027
# Fichero: test_plantilla_suite_veredicto.py
# Ruta: tests/gates/test_plantilla_suite_veredicto.py
# Descripcion: Prueba del instrumento de la plantilla corregida de suite (F06-00 06a §1; R-N4-01): el script de
#   suite FALLA si el VEREDICTO final de run_clean_room.py no es el conforme. Ejecuta las funciones reales de
#   scripts/gates/plantilla_suite_lib.sh en bash (Git Bash) sobre manifests y JUnit construidos con las funciones
#   reales del runner (leer_junit, veredicto, escribir_manifiesto, tests_exigidos_de). Casos del mandato D2:
#   (i) sin JUnit -> falla; (ii) JUnit que omite un test exigido -> falla; (iii) un mutante de la libreria que
#   vuelve a conformarse con «RESULTADO: OK» -> la prueba lo detecta (metatest: el oraculo distingue la libreria
#   real del mutante); (iv) caso conforme -> pasa. Ademas: cierre de la suite (NO-PASS rc 5 sin veredicto, rc 4
#   con fallos fuera de reserva, PASS CON RESERVAS rc 0) y guarda estatica de plantilla_suite_m2.sh. Sin base de
#   datos. La prueba real contra un cluster desechable es scripts/gates/probar_plantilla_veredicto.sh.
# Version: 0.1.0 (F06 06-12 D2, mandato a2dc7e75…, decision 06a §1)
# Version: 0.2.0 (F06 06-12 U1, mandato 1aff709a…, decision 06e): los 13 casos sobre D2 v2: run_id, JUnit
#   gapto_<run_id>, sellos de fase 1 y 2 y copia de fase 1 en los casos; cierre con veredicto de esta ejecucion
#   y disposicion por fase; la prueba de reserva por nombre pasa a ser la del admisor (nodo + firma + admitida).
#   Los casos nuevos de custodia y sus mutantes estan en test_plantilla_suite_custodia.py.
# Version: 0.3.0 (F06 07-12, mandato ab324972…, decision 07e: D2 v3): JUnit con testsuite gapto_<run_id>__<fase>;
#   sellos con los SHA de las 4 herramientas y el rc de las observaciones SQL; FASES (fichero de fases declaradas)
#   en el entorno de la libreria; el cierre exige la disposicion de TODAS las fases declaradas (completitud) y el
#   admisor, el fichero de fases y el sello de fase. Los casos REV-D2-01..04 y los nuevos mutantes estan en
#   test_plantilla_suite_d2v3.py.
# Version: 0.4.0 (F06 07-12, mandato e7b6bb90…, decision 07h: D2 v4): la libreria v4 pasa el alcance prospectivo
#   (candidato, inventario, bases creadas, alcance autorizado); estos casos, escritos para la interfaz v3, se
#   conservan con VR_CONVENCION=v3 (convencion RETROSPECTIVA v3 del comprobador 0.4.0) y sus asertos sin cambios.
#   Los casos prospectivos v4 estan en test_plantilla_suite_d2v4.py.
# ============================================================
from __future__ import annotations

import importlib.util
import pathlib
import re
import shutil
import subprocess

import pytest

RAIZ = pathlib.Path(__file__).resolve().parents[2]
LIB = RAIZ / "scripts" / "gates" / "plantilla_suite_lib.sh"
VR = RAIZ / "scripts" / "gates" / "veredicto_replay.py"
PLANTILLA = RAIZ / "scripts" / "gates" / "plantilla_suite_m2.sh"
HEAD = "0356"
COMMIT = "0" * 40
RUN = "a" * 32
RESERVAS = RAIZ / "scripts" / "gates" / "reservas_m2.json"
NL, TAB = chr(10), chr(9)
HERR = '{"lib": "' + "1" * 64 + '", "plantilla": "' + "2" * 64 + '", "runner": "' + "3" * 64 + '", "veredicto": "' + "4" * 64 + '"}'
BASH = shutil.which("bash")

pytestmark = pytest.mark.skipif(BASH is None, reason="sin bash en PATH")


def _runner():
    spec = importlib.util.spec_from_file_location("rcr_prueba", RAIZ / "scripts" / "postgres" / "run_clean_room.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


RCR = _runner()


def _junit(ruta: pathlib.Path, omitir: str | None = None, fallar: str | None = None) -> pathlib.Path:
    casos = []
    for mod in [*RCR.tests_exigidos_de(HEAD), "test_001_f01_contrato"]:
        if mod == omitir:
            continue
        cuerpo = '<failure message="x"/>' if mod == fallar else ""
        casos.append(f'<testcase classname="tests.database.{mod}" name="test_a" file="tests/database/{mod}.py">{cuerpo}</testcase>')
    fallos = 1 if fallar else 0
    ruta.write_text('<?xml version="1.0" encoding="utf-8"?><testsuites><testsuite name="gapto_' + RUN + '__04_database" errors="0" '
                    f'failures="{fallos}" skipped="0" tests="{len(casos)}">' + "".join(casos) + "</testsuite></testsuites>",
                    encoding="utf-8")
    return ruta


def _manifest(ruta: pathlib.Path, junit: pathlib.Path | None, fase1: bool = False) -> tuple[str, list[str]]:
    j = RCR.leer_junit(junit) if junit else None
    if fase1:
        resultado, razones = "PENDIENTE_SUITE", ["fase 1 completada; falta ejecutar la suite"]
    else:
        resultado, razones = RCR.veredicto(HEAD, "0001", "INSTANCE_BOOTSTRAP", [], j, True, None)
        razones = [r for r in razones if "D-111" not in r]  # sin catalogo: las huellas no son objeto de esta prueba
        resultado = RCR.etiqueta_veredicto("INSTANCE_BOOTSTRAP", "0001", HEAD, not razones)
    observado = {"base": "lab", "migrations_aplicadas": ["0001_x.sql", f"{HEAD}_y.sql"], "head_observado": HEAD,
                 "roles_creados_en_esta_ejecucion": True, "base_virgen_al_empezar": True, "suite": j,
                 "huellas_d111": {"h_constraints": "c" * 64}}  # v0.3.0: dos huellas ausentes ya no son iguales
    declarado = {"head_declarado": HEAD, "proyecto": None, "commit": COMMIT,
                 "proyecto_nuevo_sin_roles_gapto_previos": False}
    RCR.escribir_manifiesto(ruta, observado, declarado, resultado, razones, "INSTANCE_BOOTSTRAP")
    return resultado, razones


def _log(ruta: pathlib.Path, resultado: str | None, razones: list[str], contrato_ok: bool = True) -> pathlib.Path:
    lineas = ["Base destino: lab", "", "RESULTADO: OK." if contrato_ok else "RESULTADO: FALLO. 1 discrepancias:", ""]
    if resultado:
        lineas += ["ALCANCE:   INSTANCE_BOOTSTRAP", f"VEREDICTO: {resultado}", *[f"  - {r}" for r in razones]]
    ruta.write_text("\n".join(lineas) + "\n", encoding="utf-8")
    return ruta


def _sellar(d: pathlib.Path, etapa: str, run: str = RUN, head: str = COMMIT, sysid: str = "7716118865428439144",
            oid: str = "16400", base: str = "lab", limpio: str = "1", manifiesto: pathlib.Path | None = None,
            junit: pathlib.Path | None = None) -> pathlib.Path:
    import sys
    salida = d / f"sello_{etapa}.json"
    args = [sys.executable, "-I", str(VR), "sellar", "--etapa", etapa, "--salida", str(salida), "--run-id", run,
            "--head-observado", head, "--arbol-limpio", limpio, "--instancia", f"127.0.0.1|5499|{sysid}",
            "--base", base, "--oid", oid, "--herramientas", HERR, "--rc-sql", "0,0,0"]
    if manifiesto:
        args += ["--manifiesto", str(manifiesto)]
    if junit:
        args += ["--junit", str(junit)]
    subprocess.run(args, check=True, capture_output=True)
    return salida


def _custodia(d: pathlib.Path, junit: pathlib.Path | None) -> None:
    """Copia de fase 1 y sellos 1 y 2 coherentes con una ejecucion RUN (lo que dejaria vr_fase1/vr_fase2)."""
    if not (d / "02_manifest_fase1.json").exists():
        _manifest(d / "02_manifest_fase1.json", None, fase1=True)
    _sellar(d, "fase1", manifiesto=d / "02_manifest_fase1.json")
    if junit is not None and junit.is_file():
        _sellar(d, "fase2", junit=junit)


def _bash(lib: pathlib.Path, g: pathlib.Path, orden: str) -> subprocess.CompletedProcess:
    guion = (f'G="$(cygpath -u "{g.as_posix()}")"; VR="{VR.as_posix()}"; HEAD_MIG={HEAD}; HEAD_ESP={COMMIT}; WT=.; RUN_ID={RUN}; VR_CONVENCION=v3; '
             f'FASES="{(g / "fases.json").as_posix()}"; '
             f'RESERVAS="{RESERVAS.as_posix()}"; '
             f'R="$G/resumen.txt"; anota(){{ echo "$*" >> "$R"; }}; source "$(cygpath -u "{lib.as_posix()}")"; {orden}')
    return subprocess.run([BASH, "-c", guion], capture_output=True, text=True, encoding="utf-8", errors="replace")


def _fases(g: pathlib.Path, nombres: list[str], politicas: dict | None = None) -> pathlib.Path:
    """Fichero de fases declaradas de la prueba: replay/veredicto como 'replay'; el resto pytest sin restriccion de modulos."""
    import json
    fs = []
    for n in nombres:
        if n in ("02_replay_fase1", "04c_veredicto"):
            fs.append({"fase": n, "tipo": "replay"})
        else:
            fs.append({"fase": n, "tipo": "pytest", "seleccion": [f"tests/api/{n}.py"], "skipped": "ninguno", **(politicas or {}).get(n, {})})
    f = g / "fases.json"
    f.write_text(json.dumps({"version": 1, "fases": fs}), encoding="utf-8")
    return f


def _sellar_fase(g: pathlib.Path, fase: str, junit: pathlib.Path) -> None:
    import sys
    subprocess.run([sys.executable, "-I", str(VR), "sellar-fase", "--salida", str(g / f"{fase}.sello.json"), "--run-id", RUN,
                    "--fase", fase, "--base", "m2g", "--oid", "16500", "--rc-sql", "0", "--junit", str(junit),
                    "--seleccion", f"tests/api/{fase}.py"], check=True, capture_output=True)


def _exige2(lib, g, log, rc, man, junit) -> int:
    _custodia(g, junit)
    return _bash(lib, g, f'vr_exige_fase2 "{log.as_posix()}" {rc} "{man.as_posix()}" "{junit.as_posix()}"').returncode


# ---- casos: cada uno devuelve los argumentos de vr_exige_fase2 tal como los dejaria el runner real ----

def _caso_i_sin_junit_patron_antiguo(d: pathlib.Path):
    """El patron de los scripts afectados: --head sin --manifiesto ni --junit (rc 1, FALLO, sin manifest)."""
    raz = ["no se aporto el JUnit de la suite completa (--junit)"]
    log = _log(d / "02_replay.log", RCR.etiqueta_veredicto("INSTANCE_BOOTSTRAP", "0001", HEAD, False), raz)
    return log, 1, d / "02_manifest.json", d / "04_database.xml"


def _caso_i_completar_sin_junit(d: pathlib.Path):
    """--completar-manifiesto sin --junit: el runner sale antes de conectar (rc 1); el manifest sigue en fase 1."""
    _manifest(d / "02_manifest.json", None, fase1=True)
    (d / "04c_completar.log").write_text("--completar-manifiesto exige --junit con la suite completa.\n", encoding="utf-8")
    return d / "04c_completar.log", 1, d / "02_manifest.json", d / "04_database.xml"


def _caso_ii_omite_exigido(d: pathlib.Path):
    junit = _junit(d / "04_database.xml", omitir="test_051_f06_t4_0356_g2_dedup")
    resultado, razones = _manifest(d / "02_manifest.json", junit)
    assert resultado.startswith("FALLO_") and any("test_051" in r for r in razones)
    return _log(d / "04c_completar.log", resultado, razones), 1, d / "02_manifest.json", junit


def _caso_ii_rc_y_log_forzados(d: pathlib.Path):
    """El manifest dice FALLO aunque el log y el rc digan PASS: la comprobacion cruza el manifest."""
    junit = _junit(d / "04_database.xml", omitir="test_049_f06_01h_0354_garantias")
    _manifest(d / "02_manifest.json", junit)
    ok = RCR.etiqueta_veredicto("INSTANCE_BOOTSTRAP", "0001", HEAD, True)
    return _log(d / "04c_completar.log", ok, []), 0, d / "02_manifest.json", junit


def _caso_iv_conforme(d: pathlib.Path):
    junit = _junit(d / "04_database.xml")
    resultado, razones = _manifest(d / "02_manifest.json", junit)
    assert resultado == f"PASS_INSTANCE_BOOTSTRAP_F03_0001_{HEAD}" and not razones
    return _log(d / "04c_completar.log", resultado, []), 0, d / "02_manifest.json", junit


NO_CONFORMES = [_caso_i_sin_junit_patron_antiguo, _caso_i_completar_sin_junit, _caso_ii_omite_exigido,
                _caso_ii_rc_y_log_forzados]


def _oraculo_rechaza_no_conformes(lib: pathlib.Path, base: pathlib.Path) -> bool:
    """True si la libreria rechaza TODOS los casos no conformes y acepta el conforme."""
    for i, caso in enumerate([*NO_CONFORMES, _caso_iv_conforme]):
        d = base / f"c{i}"
        d.mkdir()
        rc = _exige2(lib, d, *caso(d))
        if (caso is _caso_iv_conforme) != (rc == 0):
            return False
    return True


@pytest.mark.parametrize("caso", NO_CONFORMES, ids=lambda c: c.__name__)
def test_i_ii_no_conforme_falla(tmp_path, caso):
    args = caso(tmp_path)
    assert _exige2(LIB, tmp_path, *args) != 0
    assert "VEREDICTO NO CONFORME" in (tmp_path / "04c_veredicto.txt").read_text(encoding="utf-8")


def test_iv_conforme_pasa(tmp_path):
    args = _caso_iv_conforme(tmp_path)
    assert _exige2(LIB, tmp_path, *args) == 0
    assert (tmp_path / "04c_veredicto.txt").read_text(encoding="utf-8").startswith(
        f"VEREDICTO CONFORME (fase2): PASS_INSTANCE_BOOTSTRAP_F03_0001_{HEAD}")


def test_fase1_exige_pendiente_suite(tmp_path):
    _manifest(tmp_path / "02_manifest.json", None, fase1=True)
    _sellar(tmp_path, "fase1", manifiesto=tmp_path / "02_manifest.json")
    log = _log(tmp_path / "02_replay.log", "PENDIENTE_SUITE", ["fase 1 completada"])
    assert _bash(LIB, tmp_path, f'vr_exige_fase1 "{log.as_posix()}" 0 "{(tmp_path / "02_manifest.json").as_posix()}"').returncode == 0
    # el patron antiguo (FALLO sin manifest) no es una fase 1 valida
    log2 = _log(tmp_path / "x.log", RCR.etiqueta_veredicto("INSTANCE_BOOTSTRAP", "0001", HEAD, False), ["sin junit"])
    assert _bash(LIB, tmp_path, f'vr_exige_fase1 "{log2.as_posix()}" 1 "{(tmp_path / "no.json").as_posix()}"').returncode != 0


def test_iii_mutante_resultado_ok_detectado(tmp_path):
    """Metatest: la libreria real supera el oraculo; el mutante que se conforma con «RESULTADO: OK» no."""
    texto = LIB.read_text(encoding="utf-8")
    inicio = texto.index("vr_exige_fase2() {")
    fin = texto.index("\n}\n", inicio) + 3
    mutante = tmp_path / "lib_mutante.sh"
    mutante.write_text(texto[:inicio] + 'vr_exige_fase2() {\n  grep -q "RESULTADO: OK" "$1"\n}\n' + texto[fin:],
                       encoding="utf-8")
    (tmp_path / "real").mkdir()
    (tmp_path / "mut").mkdir()
    assert _oraculo_rechaza_no_conformes(LIB, tmp_path / "real") is True
    assert _oraculo_rechaza_no_conformes(mutante, tmp_path / "mut") is False


@pytest.mark.parametrize("estado,rc_esperado,texto", [
    ("sin_veredicto", 5, "NO-PASS: VEREDICTO del replay de esta ejecucion"),
    ("fuera_de_reserva", 4, "NO-PASS: fases sin disposicion admitida: 06_api"),
    ("solo_reservas", 0, "PASS CON RESERVAS ADMITIDAS: 08b_test208 RESERVA ADMITIDA C1b"),
    ("limpio", 0, "SUITE prueba PASS · run_id " + RUN),
])
def test_cierre_de_la_suite(tmp_path, estado, rc_esperado, texto):
    _fases(tmp_path, ["02_replay_fase1", "04c_veredicto", "06_api", "08b_test208"])
    base = "02_replay_fase1" + TAB + "PASS" + NL + "04c_veredicto" + TAB + "PASS" + NL
    if estado != "sin_veredicto":
        (tmp_path / "veredicto_replay_conforme.txt").write_text(
            f'VEREDICTO CONFORME (fase2): PASS_INSTANCE_BOOTSTRAP_F03_0001_{HEAD} · {{"run_id": "{RUN}"}}' + NL,
            encoding="utf-8")
    if estado in ("sin_veredicto", "fuera_de_reserva", "solo_reservas"):
        api = "NO-PASS" if estado == "fuera_de_reserva" else "PASS"
        (tmp_path / "fases_disposicion.tsv").write_text(base + "08b_test208" + TAB + "RESERVA ADMITIDA C1b" + NL + "06_api" + TAB + api + NL, encoding="utf-8")
        (tmp_path / "reservas_admitidas.txt").write_text("08b_test208" + NL, encoding="utf-8")
    else:
        (tmp_path / "fases_disposicion.tsv").write_text(base + "08b_test208" + TAB + "PASS" + NL + "06_api" + TAB + "PASS" + NL, encoding="utf-8")
    if estado == "fuera_de_reserva":
        (tmp_path / "fases_con_fallos.txt").write_text("06_api" + NL, encoding="utf-8")
    r = _bash(LIB, tmp_path, "vr_cierre prueba")
    assert r.returncode == rc_esperado
    assert texto in (tmp_path / "resumen.txt").read_text(encoding="utf-8")


def test_admisor_reserva_por_nodo_firma_y_admision(tmp_path):
    """Sustituye a la reserva por nombre (R-INC-09): C1b con su firma se admite; C2a con su firma NO (06e.1)."""
    firma = "AssertionError: ('el segundo no quedo bloqueado POR el primero (H-B3-06)', {{'escenario': '{}', 'orden': ['A', 'B']}})"
    _fases(tmp_path, ["f1", "f2"])

    def junit(nombre, modulo, nodo, esc):
        (tmp_path / f"{nombre}.xml").write_text(
            f'<testsuites><testsuite name="gapto_{RUN}__{nombre}" tests="2" failures="1" errors="0" skipped="0">'
            f'<testcase classname="{modulo}" name="otro"/><testcase classname="{modulo}" name="{nodo}">'
            f'<failure message="{firma.format(esc).replace(chr(39), "&apos;")}"/></testcase></testsuite></testsuites>',
            encoding="utf-8")
        _sellar_fase(tmp_path, nombre, tmp_path / f"{nombre}.xml")
    junit("f1", "test_208_f05_06_m5b_concurrencia_serial", "test_c1b_dar_frente_a_op03_recuento_bajo_lock[A-primero]", "C1b")
    assert _bash(LIB, tmp_path, "vr_disposicion f1 1").returncode == 3
    junit("f2", "test_214_f04_r3_c2_reabrir_serial", "test_c2a_reabrir_frente_a_reabrir_dos_reglas_del_mismo_hecho[A-primero]", "C2a")
    assert _bash(LIB, tmp_path, "vr_disposicion f2 1").returncode == 1
    assert "f2" in (tmp_path / "fases_con_fallos.txt").read_text(encoding="utf-8")


def test_plantilla_no_se_conforma_con_resultado_ok():
    """Guarda estatica: la plantilla usa las dos fases y el cierre; ningun «grep RESULTADO: OK» decide."""
    t = PLANTILLA.read_text(encoding="utf-8")
    assert "vr_fase1 " in t and "vr_fase2 " in t and "vr_cierre " in t
    assert "RESULTADO: OK" not in t
    codigo = [ln for ln in t.splitlines() if not ln.lstrip().startswith("#")]
    assert not [ln for ln in codigo if re.search(r"python.*run_clean_room\.py", ln)]  # solo desde la libreria
    assert "GAPTO_F04R3_CONCURRENCIA=1" in t and "test_214_f04_r3_c2_reabrir_serial.py" in t
