# ============================================================
# GAPTO MOBILE 2027
# Fichero: test_plantilla_suite_d2v42.py
# Ruta: tests/gates/test_plantilla_suite_d2v42.py
# Descripcion: Bateria discriminante de D2 v4.2 (dictamen P1d, AJ-P1D-01..04; mandato fef3026e…, decision 07k). Casos NUEVOS,
#   cada uno con el resultado CORRECTO; con D2 v4.1 (0e6d3a1) FALLAN y con D2 v4.2 pasan:
#   - AJ-P1D-01: stop=0, status=3 y observador del puerto con ERROR (rc 1 sin salida, el contraejemplo del dictamen; rc 1 con
#     salida aparente) o con salida NO INTERPRETABLE: ningun PASS definitivo. Ejecutan el BLOQUE FINAL REAL de la plantilla con un
#     pg_ctl y un netstat FALSOS (flujo_final de la bateria v4.1).
#   - AJ-P1D-02: sustitucion COHERENTE del alcance y de las reservas entre el preflight y la copia, y copia con rc != 0: la
#     preparacion PARA. Ejecutan el SEGMENTO REAL de preparacion del alcance de la plantilla (desde «[ -n "${AUTORIZADO:-}" ]»
#     hasta el ultimo «export VR_AUTORIZADO_SHA») con un «cp» que sustituye los originales justo antes de la primera copia.
#   - AJ-P1D-03: STOP temprano (sin alcance autorizado, o con evidencia residual en G) con un 99z PASS antiguo en el destino: la
#     plantilla REAL entera; nunca queda un PASS. AJ-P1D-04: un 99z existente no se sobrescribe.
#   Controles positivos: observador valido sin escucha (falso y real), preparacion sin sustitucion, 99z valido de esta ejecucion.
#   Solo v4.2: el consumidor (verificar-resultado-final) y la identidad del 99z. Mutantes: uno por guarda (solo contra v4.2),
#   incluido «ignorar el rc del observador». El instrumento bajo prueba se elige con GAPTO_D2_RAIZ. Sin base de datos.
# Version: 0.1.0 (F06 07-12, mandato fef3026e…, decision 07k: D2 v4.2)
# ============================================================
from __future__ import annotations

import importlib.util
import json
import pathlib
import re
import shutil
import subprocess

import pytest

RAIZ_REPO = pathlib.Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location("d2v41", RAIZ_REPO / "tests" / "gates" / "test_plantilla_suite_d2v41.py")
D41 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(D41)
D4 = D41.D4
RAIZ, VR, LIB, PLANTILLA, BASH = D41.RAIZ, D41.VR, D41.LIB, D41.PLANTILLA, D41.BASH
GATES = PLANTILLA.parent
RUN, CAND, HERR = D41.RUN, D41.CAND, D41.HERR
ES_V42 = D41.ES_V42
pytestmark = pytest.mark.skipif(BASH is None, reason="sin bash en PATH")
v42 = pytest.mark.skipif(not ES_V42, reason="guarda o interfaz nueva de D2 v4.2")
sha = D41.sha
u = lambda p: f'"$(cygpath -u "{pathlib.Path(p).as_posix()}")"'  # noqa: E731

NS_CAB = "\nConexiones activas\n\n  Proto  Direccion local          Direccion remota        Estado           PID\n"
NS_LIBRE = NS_CAB + "  TCP    0.0.0.0:135            0.0.0.0:0              LISTENING       1784\n" \
                    "  TCP    127.0.0.1:54690        127.0.0.1:5469         TIME_WAIT       0\n"
NS_OCUPADO = NS_LIBRE + "  TCP    127.0.0.1:5469         0.0.0.0:0              LISTENING       9999\n"
PASS_RE = re.compile(r"^RESULTADO FINAL VINCULANTE: SUITE \S+ PASS")


# ---------- AJ-P1D-01: observador del puerto ----------

def observador_error_sin_salida(d, lib=LIB, vr=VR):
    """Contraejemplo del dictamen: stop 0, status 3, netstat rc 1 sin salida."""
    return D41.flujo_final(d, lib=lib, vr=vr, netstat=("", 1))


def observador_error_con_salida(d, lib=LIB, vr=VR):
    """netstat rc 1 aunque imprima una tabla aparente (salida parcial): el rc manda."""
    return D41.flujo_final(d, lib=lib, vr=vr, netstat=(NS_LIBRE, 1))


def observador_no_interpretable(d, lib=LIB, vr=VR):
    return D41.flujo_final(d, lib=lib, vr=vr, netstat=("La operacion solicitada requiere elevacion.\n", 0))


def observador_con_escucha(d, lib=LIB, vr=VR):
    return D41.flujo_final(d, lib=lib, vr=vr, netstat=(NS_OCUPADO, 0))


def observador_valido_sin_escucha(d, lib=LIB, vr=VR):
    return D41.flujo_final(d, lib=lib, vr=vr, netstat=(NS_LIBRE, 0))


@pytest.mark.parametrize("caso", [observador_error_sin_salida, observador_error_con_salida, observador_no_interpretable],
                         ids=lambda c: c.__name__)
def test_caso_nuevo_observador_sin_acreditar_no_pass(tmp_path, caso):
    r = caso(tmp_path)
    assert D41._sin_pass_definitivo(r), f"rc={r[0]} final={r[1]!r}"
    assert "parada del cluster no acreditada" in r[1]


def test_control_observador_con_escucha_no_pass(tmp_path):
    r = observador_con_escucha(tmp_path)
    assert D41._sin_pass_definitivo(r) and "parada del cluster no acreditada" in r[1], r


def test_control_observador_valido_sin_escucha_pass(tmp_path):
    rc, final, _ = observador_valido_sin_escucha(tmp_path)
    assert rc == 0 and final.startswith("RESULTADO FINAL VINCULANTE: SUITE prueba PASS CON RESERVAS ADMITIDAS · rc definitivo 0"), final
    if ES_V42:
        assert "SIN_ESCUCHA" in final and f"run_id {RUN};" in final


def _observar(d, salida, rc, lib=LIB):
    n = D41._netstat_falso(d, salida, rc)
    p = subprocess.run([BASH, "-c", f'PATH={u(n)}:$PATH; source {u(lib)}; vr_observar_puerto 5469'], capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    return p.returncode, p.stdout.strip()


@v42
@pytest.mark.parametrize("salida,rc,esperado,estado", [
    (NS_LIBRE, 0, 0, "SIN_ESCUCHA"), (NS_OCUPADO, 0, 1, "CON_ESCUCHA"), ("", 1, 2, "ERROR_OBSERVADOR"),
    (NS_LIBRE, 1, 2, "ERROR_OBSERVADOR"), ("basura\n", 0, 3, "NO_INTERPRETABLE"), ("", 0, 3, "NO_INTERPRETABLE"),
    (NS_CAB, 0, 3, "NO_INTERPRETABLE")], ids=["libre", "ocupado", "error_sin_salida", "error_con_salida", "basura", "vacia", "solo_cabecera"])
def test_v42_cuatro_estados_del_observador(tmp_path, salida, rc, esperado, estado):
    r, s = _observar(tmp_path, salida, rc)
    assert r == esperado and s.startswith(estado), (r, s)


@v42
def test_v42_control_observador_real(tmp_path):
    """netstat REAL del sistema: el puerto 5469 libre se acredita SIN_ESCUCHA (formato real interpretable)."""
    p = subprocess.run([BASH, "-c", f'source {u(LIB)}; vr_observar_puerto 5469'], capture_output=True, text=True, encoding="utf-8",
                       errors="replace")
    assert p.returncode == 0 and p.stdout.startswith("SIN_ESCUCHA"), p.stdout


# ---------- AJ-P1D-02: alcance fijado antes de copiar ----------

def _segmento_alcance(plantilla: pathlib.Path) -> str:
    t = plantilla.read_text(encoding="utf-8")
    i = t.index('\n[ -n "${AUTORIZADO:-}" ]') + 1
    j = t.rindex("export VR_AUTORIZADO_SHA")
    return t[i:t.index("\n", j) + 1]


def preparar_alcance(d: pathlib.Path, sustituir: bool = False, cp_falla: bool = False, plantilla: pathlib.Path = PLANTILLA,
                     lib: pathlib.Path = LIB, vr: pathlib.Path = VR) -> tuple[int, str]:
    """Segmento REAL de preparacion del alcance. sustituir: entre el preflight y la primera copia, los originales se
    sustituyen de forma COHERENTE (reservas ampliadas y alcance con el SHA nuevo de las reservas). cp_falla: la copia de las
    reservas devuelve rc 1 (aunque escriba el fichero)."""
    o = d / "orig"; o.mkdir(parents=True)
    (o / "fases.json").write_text(json.dumps(D4._decl()), encoding="utf-8")
    (o / "reservas.json").write_text(json.dumps(D4.RESERVAS), encoding="utf-8")
    (o / "autorizado.json").write_text(json.dumps({"fases": {"sha256": sha(o / "fases.json")}, "reservas": {"sha256": sha(o / "reservas.json")},
                                                   "candidato": CAND}), encoding="utf-8")
    aut_sha = sha(o / "autorizado.json")              # el que fija el MANDATO del gate
    alt = d / "alt"; alt.mkdir()
    r = json.loads((o / "reservas.json").read_text(encoding="utf-8")); r[1]["nota"] = "ampliada entre el preflight y la copia"
    (alt / "reservas.json").write_text(json.dumps(r), encoding="utf-8")
    (alt / "autorizado.json").write_text(json.dumps({"fases": {"sha256": sha(o / "fases.json")}, "reservas": {"sha256": sha(alt / "reservas.json")},
                                                     "candidato": CAND}), encoding="utf-8")
    (d / "config.sh").write_text("true\n", encoding="utf-8", newline="\n")
    pre = (f'set -u; set -- {u(d / "config.sh")}; E={u(d / "e")}; G="$E/suite"; DU={u(d / "cluster")}; TMPDIR_W=x; HEAD_ESP={CAND}; '
           f'WT={u(RAIZ)}; AQUI={u(lib.parent)}; VR="{vr.as_posix()}"; PLANTILLA={u(plantilla)}; '
           f'FASES={u(o / "fases.json")}; RESERVAS={u(o / "reservas.json")}; AUTORIZADO={u(o / "autorizado.json")}; AUTORIZADO_SHA={aut_sha}; '
           f'MARCA={u(d / "sustituido")}; ALT_RES={u(alt / "reservas.json")}; ALT_AUT={u(alt / "autorizado.json")}; '
           f'SUSTITUIR={"1" if sustituir else ""}; CP_FALLA={"1" if cp_falla else ""}\n'
           'cp(){ if [ -n "$SUSTITUIR" ] && [ ! -e "$MARCA" ]; then : > "$MARCA"; command cp "$ALT_RES" "$RESERVAS"; command cp "$ALT_AUT" "$AUTORIZADO"; fi\n'
           '  command cp "$@"; local r=$?; if [ -n "$CP_FALLA" ] && [ "${2##*/}" = "00_reservas.json" ]; then return 1; fi; return $r; }\n'
           f'source {u(lib)}\n')
    pos = 'echo "PREPARACION COMPLETA alcance $VR_AUTORIZADO_SHA"; sha256sum "$AUTORIZADO" "$RESERVAS"\n'
    (d / "guion.sh").write_text(pre + _segmento_alcance(plantilla) + pos, encoding="utf-8", newline="\n")
    p = subprocess.run([BASH, (d / "guion.sh").as_posix()], capture_output=True, text=True, encoding="utf-8", errors="replace")
    return p.returncode, p.stdout + p.stderr


def sustitucion_coherente_entre_preflight_y_copia(d, plantilla=PLANTILLA, lib=LIB, vr=VR):
    return preparar_alcance(d, sustituir=True, plantilla=plantilla, lib=lib, vr=vr)


def copia_con_rc_fallido(d, plantilla=PLANTILLA, lib=LIB, vr=VR):
    return preparar_alcance(d, cp_falla=True, plantilla=plantilla, lib=lib, vr=vr)


@pytest.mark.parametrize("caso", [sustitucion_coherente_entre_preflight_y_copia, copia_con_rc_fallido], ids=lambda c: c.__name__)
def test_caso_nuevo_preparacion_del_alcance_para(tmp_path, caso):
    rc, out = caso(tmp_path)
    assert rc != 0 and "PREPARACION COMPLETA" not in out and "STOP" in out, f"rc={rc}\n{out}"


def test_control_preparacion_sin_sustitucion_completa(tmp_path):
    rc, out = preparar_alcance(tmp_path)
    assert rc == 0 and f"PREPARACION COMPLETA alcance {sha(tmp_path / 'orig' / 'autorizado.json')}" in out, out
    g = tmp_path / "e" / "suite"
    assert sha(g / "00_reservas.json") == sha(tmp_path / "orig" / "reservas.json")


# ---------- AJ-P1D-03: STOP temprano con un 99z antiguo en el destino ----------
VIEJO = "RESULTADO FINAL VINCULANTE: SUITE prueba PASS · rc definitivo 0\nrun_id: " + "0" * 32 + "\n"


def stop_temprano_con_99z_antiguo(d, variante="sin_alcance", plantilla=PLANTILLA):
    """La plantilla REAL entera con un 99z PASS de otra ejecucion junto a la carpeta G. Devuelve (rc, 99z en el destino o '', salida)."""
    e = d / "e"; e.mkdir(parents=True)
    (e / "99z_resultado_final.txt").write_text(VIEJO, encoding="utf-8")
    (e / "suite.parada.txt").write_text("PARADA ACREDITADA: run_id " + "0" * 32 + "; antigua\n", encoding="utf-8")
    cfg = [f"E={u(e)}", "NOMBRE=prueba", f"HEAD_ESP={CAND}", f"WT={u(RAIZ)}", f"DU={u(d / 'cluster')}", "TMPDIR_W=x", "P=5469"]
    if variante == "g_residual":
        (e / "suite").mkdir(); (e / "suite" / "resto.txt").write_text("evidencia residual\n", encoding="utf-8")
        o = d / "orig"; o.mkdir()
        (o / "fases.json").write_text(json.dumps(D4._decl()), encoding="utf-8")
        (o / "reservas.json").write_text(json.dumps(D4.RESERVAS), encoding="utf-8")
        (o / "autorizado.json").write_text(json.dumps({"fases": {"sha256": sha(o / "fases.json")}, "reservas": {"sha256": sha(o / "reservas.json")},
                                                       "candidato": CAND}), encoding="utf-8")
        cfg += [f"FASES={u(o / 'fases.json')}", f"RESERVAS={u(o / 'reservas.json')}", f"AUTORIZADO={u(o / 'autorizado.json')}",
                f"AUTORIZADO_SHA={sha(o / 'autorizado.json')}"]
    (d / "config.sh").write_text("\n".join(cfg) + "\n", encoding="utf-8", newline="\n")
    p = subprocess.run([BASH, plantilla.as_posix(), (d / "config.sh").as_posix()], capture_output=True, text=True, encoding="utf-8",
                       errors="replace")
    f = e / "99z_resultado_final.txt"
    return p.returncode, f.read_text(encoding="utf-8") if f.is_file() else "", p.stdout + p.stderr


@pytest.mark.parametrize("variante", ["sin_alcance", "g_residual"])
def test_caso_nuevo_stop_temprano_nunca_pass(tmp_path, variante):
    rc, final, out = stop_temprano_con_99z_antiguo(tmp_path, variante)
    assert rc != 0 and "STOP" in out, out
    assert not PASS_RE.match(final), f"queda un PASS en el destino tras un STOP: {final!r}"
    if ES_V42:
        retirados = list((tmp_path / "e").glob("_to_delete_residuo_*/99z_resultado_final.txt"))
        assert len(retirados) == 1 and retirados[0].read_text(encoding="utf-8") == VIEJO     # retirado, no borrado


# ---------- AJ-P1D-04: el 99z no se sobrescribe ----------

def sobrescribir_99z(d, vr=VR):
    g = D41._g_sellada(d)
    f = g.parent / "99z_resultado_final.txt"
    f.write_text(VIEJO, encoding="utf-8")
    rc = D41._final(g, vr=vr)
    return rc, f.read_text(encoding="utf-8")


def test_caso_nuevo_99z_existente_no_se_sobrescribe(tmp_path):
    rc, texto = sobrescribir_99z(tmp_path)
    assert rc == 2 and texto == VIEJO, (rc, texto)


# ---------- AJ-P1D-03: identidad del resultado final (solo v4.2) ----------

def _verificar(g, run_id=RUN, candidato=CAND, herr=HERR, vr=VR):
    p = D4._py(vr, "verificar-resultado-final", "--resultado", g.parent / "99z_resultado_final.txt", "--g", g, "--nombre", "prueba",
               "--run-id", run_id, "--candidato", candidato, "--herramientas", herr)
    return p.returncode, p.stdout


def _g_con_99z(d, vr=VR):
    g = D41._g_sellada(d)
    assert D41._final(g, vr=vr) == 0
    return g


def _reescribir_99z(g, viejo, nuevo):
    f = g.parent / "99z_resultado_final.txt"
    t = f.read_text(encoding="utf-8"); assert t.count(viejo) == 1
    f.chmod(0o644); f.write_text(t.replace(viejo, nuevo), encoding="utf-8")


def consumidor_99z_con_run_id_ajeno(d, vr=VR):
    """99z identico al valido salvo el run_id (p. ej., copiado de otra ejecucion de la misma carpeta)."""
    g = _g_con_99z(d)
    _reescribir_99z(g, f"run_id: {RUN}", "run_id: " + "f" * 32)
    return _verificar(g, vr=vr)[0]


def consumidor_99z_de_otro_candidato(d, vr=VR):
    g = _g_con_99z(d)
    _reescribir_99z(g, f"candidato: {CAND}", "candidato: " + "e" * 40)
    return _verificar(g, vr=vr)[0]


def consumidor_99z_de_otro_instrumento(d, vr=VR):
    g = _g_con_99z(d)
    _reescribir_99z(g, '"lib": "' + "1" * 64, '"lib": "' + "3" * 64)
    return _verificar(g, vr=vr)[0]


def consumidor_manifest_ajeno(d, vr=VR):
    g = _g_con_99z(d)
    _reescribir_99z(g, f"sha256 {sha(g / '99_manifest_sha256.txt')}", "sha256 " + "4" * 64)
    return _verificar(g, vr=vr)[0]


def consumidor_parada_ajena(d, vr=VR):
    g = _g_con_99z(d)
    p = g.parent / "suite.parada.txt"
    p.write_text("PARADA ACREDITADA: run_id " + "0" * 32 + "; pg_ctl stop rc 0\n", encoding="utf-8")
    return _verificar(g, vr=vr)[0]


def consumidor_sin_99z(d, vr=VR):
    return _verificar(D41._g_sellada(d), vr=vr)[0]


def final_parada_de_otra_ejecucion(d, vr=VR):
    g = D41._g_sellada(d)
    (g.parent / "suite.parada.txt").write_text("PARADA ACREDITADA: run_id " + "0" * 32 + "; pg_ctl stop rc 0\n", encoding="utf-8")
    return D41._final(g, vr=vr)


def final_candidato_distinto(d, vr=VR):
    g = D41._g_sellada(d)
    p = D4._py(vr, "resultado-final", "--g", g, "--nombre", "prueba", "--run-id", RUN, "--rc-cierre", 0, "--rc-parada", 0,
               "--parada", g.parent / "suite.parada.txt", "--rc-sellado", 0, "--salida", g.parent / "99z_resultado_final.txt",
               "--candidato", "e" * 40, "--herramientas", HERR)
    return p.returncode


CONSUMIDOR = [consumidor_99z_con_run_id_ajeno, consumidor_99z_de_otro_candidato, consumidor_99z_de_otro_instrumento,
              consumidor_manifest_ajeno, consumidor_parada_ajena, consumidor_sin_99z]


@v42
@pytest.mark.parametrize("caso", CONSUMIDOR, ids=lambda c: c.__name__)
def test_v42_consumidor_rechaza_99z_que_no_es_de_esta_ejecucion(tmp_path, caso):
    assert caso(tmp_path) == 1


@v42
def test_v42_control_consumidor_acepta_99z_de_esta_ejecucion(tmp_path):
    g = _g_con_99z(tmp_path)
    rc, out = _verificar(g)
    assert rc == 0 and "RESULTADO FINAL DE ESTA EJECUCION: RESULTADO FINAL VINCULANTE: SUITE prueba PASS" in out, out
    f = g.parent / "99z_resultado_final.txt"
    t = f.read_text(encoding="utf-8")
    assert f"run_id: {RUN}" in t and f"candidato: {CAND}" in t and "instrumento: " + HERR in t and "carpeta sellada: suite" in t
    assert not list(g.parent.glob(".99z_resultado_final.txt.*.tmp")), "temporal de la escritura atomica sin retirar"


@v42
def test_v42_consumidor_no_pass_valido_rc_4(tmp_path):
    g = D41._g_sellada(tmp_path)
    assert D41._final(g, rc_cierre=4) == 4
    assert _verificar(g)[0] == 4


@v42
@pytest.mark.parametrize("caso", [final_parada_de_otra_ejecucion, final_candidato_distinto], ids=lambda c: c.__name__)
def test_v42_resultado_final_de_otra_ejecucion_no_pass(tmp_path, caso):
    assert caso(tmp_path) == 4


@v42
def test_v42_rc_final_exige_consumidor(tmp_path):
    """vr_rc_final: resultado-final rc 0 pero el consumidor no lo valida -> rc 4 (sin un 99z valido de esta ejecucion no hay PASS)."""
    assert rc_final_consumidor_rechaza(tmp_path) == 4


def rc_final_consumidor_rechaza(d, lib=LIB):
    vr = D4._vr_falso(d, "RESULTADO FINAL NO VALIDO PARA ESTA EJECUCION:", 1)
    return D4._bash(d, "vr_rc_final prueba 0", lib=lib, vr=vr).returncode


# ---------- mutantes (solo v4.2) ----------
GUARDA_ALCANCE = '--fases "$(_vr_w "$FASES")" --reservas "$(_vr_w "$RESERVAS")" --candidato "${HEAD_ESP:-}" --etapa copias'
MUTANTES = [
    ("M-V42-01 ignorar el rc del observador", "lib",
     [('if [ $r -ne 0 ]; then echo "ERROR_OBSERVADOR (netstat rc $r)"; return 2; fi', "")], observador_error_con_salida, "flujo"),
    ("M-V42-02 salida interpretable", "lib",
     [("""if ! printf '%s\\n' "$s" | grep -qE '^[[:space:]]*Proto[[:space:]]' || [ "$n" -eq 0 ]; then""", "if false; then")],
     observador_no_interpretable, "flujo"),
    ("M-V42-03 escucha en el puerto", "lib", [('if [ "$e" -ne 0 ]; then', "if false; then")], observador_con_escucha, "flujo"),
    ("M-V42-04 la parada exige el observador", "lib",
     [('if [ "$rs" -eq 0 ] && [ "$rst" -eq 3 ] && [ "$ro" -eq 0 ]; then', 'if [ "$rs" -eq 0 ] && [ "$rst" -eq 3 ]; then')],
     observador_error_sin_salida, "flujo"),
    ("M-V42-05 copias comprobadas contra el SHA del mandato", "lib", [(GUARDA_ALCANCE, GUARDA_ALCANCE + " || true")],
     sustitucion_coherente_entre_preflight_y_copia, "prep"),
    ("M-V42-06 rc de la copia", "lib", [('cp "$RESERVAS" "$G/00_reservas.json" || r=1', 'cp "$RESERVAS" "$G/00_reservas.json"')],
     copia_con_rc_fallido, "prep"),
    ("M-V42-07 SHA del alcance en comprobar-alcance", "vr", [("    if _sha(autorizado) != autorizado_sha:", "    if False:")],
     sustitucion_coherente_entre_preflight_y_copia, "prep"),
    ("M-V42-08 retirada de residuos al empezar", "plantilla", [('vr_retirar_residuos "$E" "$G" || exit 3', "true")],
     stop_temprano_con_99z_antiguo, "stop"),
    ("M-V42-09 consumidor: run_id", "vr", [('    if campos.get("run_id") != run_id:', "    if False:")],
     consumidor_99z_con_run_id_ajeno, "consumidor"),
    ("M-V42-10 consumidor: candidato", "vr", [('    if campos.get("candidato") != candidato:', "    if False:")],
     consumidor_99z_de_otro_candidato, "consumidor"),
    ("M-V42-11 consumidor: instrumento", "vr",
     [('    if h is None or _herramientas(campos.get("instrumento")) != h:', "    if False:")], consumidor_99z_de_otro_instrumento, "consumidor"),
    ("M-V42-12 consumidor: manifest", "vr",
     [("""    if campos.get(f"manifest {MANIFIESTO}") != f"sha256 {_sha(man) if man.is_file() else 'AUSENTE'}" or not man.is_file():""",
       "    if not man.is_file():")], consumidor_manifest_ajeno, "consumidor"),
    ("M-V42-13 consumidor: parada", "vr",
     [('    if not parada or not linea_parada.endswith("): " + parada) or f"run_id {run_id};" not in parada:', "    if False:")],
     consumidor_parada_ajena, "consumidor"),
    ("M-V42-14 resultado final: parada de esta ejecucion", "vr",
     [('    elif not run_id or f"run_id {run_id};" not in texto_parada:', "    elif False:")], final_parada_de_otra_ejecucion, "final"),
    ("M-V42-15 resultado final: identidad de la ejecucion", "vr",
     [("    problemas = identidad_ejecucion(g, run_id, candidato, herramientas)", "    problemas = []")], final_candidato_distinto, "final"),
    ("M-V42-16 no sobrescribir el 99z", "vr",
     [("    if salida.exists():\n        return 2,", "    if False:\n        return 2,"), ("        os.link(tmp, salida)", "        os.replace(tmp, salida)")],
     sobrescribir_99z, "sobrescribir"),
    ("M-V42-17 rc final exige el consumidor", "lib", [('if [ "$2" -eq 0 ] && [ $rv -eq 0 ]; then return 0; fi', 'if [ "$2" -eq 0 ]; then return 0; fi')],
     rc_final_consumidor_rechaza, "rcfinal"),
]


def _mutar(tmp: pathlib.Path, original: pathlib.Path, cambios) -> pathlib.Path:
    t = original.read_text(encoding="utf-8")
    for viejo, nuevo in cambios:
        assert t.count(viejo) == 1, f"texto del mutante no unico o ausente: {viejo!r}"
        t = t.replace(viejo, nuevo)
    m = tmp / original.name
    m.write_text(t, encoding="utf-8", newline="\n")
    return m


def _rechaza(tipo, r) -> bool:
    return {"flujo": lambda: D41._sin_pass_definitivo(r), "prep": lambda: r[0] != 0 and "PREPARACION COMPLETA" not in r[1],
            "stop": lambda: r[0] != 0 and not PASS_RE.match(r[1]), "consumidor": lambda: r == 1, "final": lambda: r == 4,
            "sobrescribir": lambda: r == (2, VIEJO), "rcfinal": lambda: r == 4}[tipo]()


@v42
@pytest.mark.parametrize("mid,fich,cambios,caso,tipo", MUTANTES, ids=[m[0] for m in MUTANTES])
def test_mutante_v42_muere(tmp_path, mid, fich, cambios, caso, tipo):
    for x in ("r", "m", "v"):
        (tmp_path / x).mkdir()
    assert _rechaza(tipo, caso(tmp_path / "r")), f"{mid}: la guarda real no rechaza"
    if fich == "plantilla":
        # la plantilla carga la libreria y el comprobador desde su carpeta: el mutante va junto a una copia del instrumento
        gates = tmp_path / "v" / "gates"
        shutil.copytree(GATES, gates, ignore=shutil.ignore_patterns("__pycache__"))
        obtenido = caso(tmp_path / "m", plantilla=_mutar(gates, PLANTILLA, cambios))
    else:
        mut = _mutar(tmp_path / "v", {"lib": LIB, "vr": VR}[fich], cambios)
        obtenido = caso(tmp_path / "m", **{fich: mut})
    assert not _rechaza(tipo, obtenido), f"{mid} VIVO: {obtenido}"

