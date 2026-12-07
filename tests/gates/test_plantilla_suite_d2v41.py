# ============================================================
# GAPTO MOBILE 2027
# Fichero: test_plantilla_suite_d2v41.py
# Ruta: tests/gates/test_plantilla_suite_d2v41.py
# Descripcion: Bateria discriminante de D2 v4.1 (dictamen P1c, AJ-P1C-01..03; mandato 0e54e4e7…, decision 07i). Casos NUEVOS,
#   cada uno con el resultado CORRECTO; con D2 v4 (3e9a1e6) FALLAN y con D2 v4.1 pasan:
#   - parada del cluster fallida (pg_ctl stop con rc 1, o rc 0 pero el servidor sigue arriba): ningun PASS definitivo;
#   - flujo completo con cierre provisional PASS y sellado fallido: el resultado final unico (99z_resultado_final.txt, fuera de
#     la carpeta sellada) es NO-PASS y 99_veredicto.txt se declara PROVISIONAL;
#   - fichero de reservas o de fases cambiado durante la ejecucion (despues de autorizarlo) y alcance autorizado cambiado de
#     forma coherente: NO-PASS en la disposicion de la fase.
#   Los casos de parada y sellado ejecutan el BLOQUE FINAL REAL de plantilla_suite_m2.sh (desde la ultima linea
#   «vr_cierre "$NOMBRE"; rcs=$?») con un pg_ctl FALSO (guion bash con el rc de stop y de status fijados) y la libreria real.
#   Mutantes: uno por guarda nueva (solo contra v4.1). El instrumento bajo prueba se elige con GAPTO_D2_RAIZ. Sin base de datos.
# Version: 0.1.0 (F06 07-12, mandato 0e54e4e7…, decision 07i: D2 v4.1)
# Version: 0.2.0 (F06 07-12, mandato fef3026e…, decision 07k: D2 v4.2) · los escenarios dejan en G la identidad de la ejecucion
#   (00_run_id.txt, 00_herramientas.json, 00_identidad.txt) y la parada con su run_id, como hace la plantilla real; contra v4.2 el
#   resultado final recibe --candidato y --herramientas (AJ-P1D-03). flujo_final admite un netstat FALSO (AJ-P1D-01). Los casos
#   y los mutantes M-V41 no cambian; M-V41-01/02 llevan el texto de la linea de parada de v4.2.
# ============================================================
from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import pathlib
import shutil
import subprocess

import pytest

RAIZ_REPO = pathlib.Path(__file__).resolve().parents[2]
RAIZ = pathlib.Path(os.environ.get("GAPTO_D2_RAIZ") or RAIZ_REPO)
VR = RAIZ / "scripts" / "gates" / "veredicto_replay.py"
LIB = RAIZ / "scripts" / "gates" / "plantilla_suite_lib.sh"
PLANTILLA = RAIZ / "scripts" / "gates" / "plantilla_suite_m2.sh"
ES_V41 = "Version: 0.4.1" in VR.read_text(encoding="utf-8")
ES_V42 = "Version: 0.4.2" in VR.read_text(encoding="utf-8")
BASH = shutil.which("bash")
pytestmark = pytest.mark.skipif(BASH is None, reason="sin bash en PATH")
v41 = pytest.mark.skipif(not ES_V41, reason="guarda nueva de D2 v4.1")

_spec = importlib.util.spec_from_file_location("d2v4", RAIZ_REPO / "tests" / "gates" / "test_plantilla_suite_d2v4.py")
D4 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(D4)
RUN, CAND = D4.RUN, D4.CAND
sha = lambda p: hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest()  # noqa: E731
HERR = json.dumps({h: "1" * 64 for h in ("lib", "plantilla", "runner", "veredicto")}, sort_keys=True)


def identidad_en_g(g: pathlib.Path, run_id: str = RUN) -> None:
    """Lo que vr_inicio y la plantilla dejan en G: run_id, identidad del instrumento y candidato (00_identidad.txt)."""
    (g / "00_run_id.txt").write_text(run_id + "\n", encoding="utf-8")
    (g / "00_herramientas.json").write_text(HERR + "\n", encoding="utf-8")
    (g / "00_identidad.txt").write_text(f"{CAND}\n{'2' * 40}\n", encoding="utf-8")


def args_identidad() -> list:
    return ["--candidato", CAND, "--herramientas", HERR] if ES_V42 else []


def _bloque_final(plantilla: pathlib.Path) -> str:
    t = plantilla.read_text(encoding="utf-8")
    i = t.rindex('\nvr_cierre "$NOMBRE"; rcs=$?\n')
    return t[i + 1:]


def _pg_falso(d: pathlib.Path, rc_stop: int, rc_status: int) -> pathlib.Path:
    pg = d / "pg_falso"; pg.mkdir()
    (pg / "pg_ctl").write_text(f'#!/usr/bin/env bash\ncase "$1" in stop) exit {rc_stop};; status) exit {rc_status};; *) exit 0;; esac\n',
                               encoding="utf-8", newline="\n")
    os.chmod(pg / "pg_ctl", 0o755)
    return pg


def _netstat_falso(d: pathlib.Path, salida: str, rc: int) -> pathlib.Path:
    """Directorio con un «netstat» falso (se antepone al PATH): imprime SALIDA y termina con RC."""
    n = d / "netstat_falso"; n.mkdir()
    (n / "salida.txt").write_text(salida, encoding="utf-8", newline="\r\n")
    (n / "netstat").write_text(f'#!/usr/bin/env bash\ncat "$(dirname "$0")/salida.txt"\nexit {rc}\n', encoding="utf-8", newline="\n")
    os.chmod(n / "netstat", 0o755)
    return n


def flujo_final(d: pathlib.Path, rc_stop: int = 0, rc_status: int = 3, salida_en_g: bool = False,
                lib: pathlib.Path = LIB, vr: pathlib.Path = VR, plantilla: pathlib.Path = PLANTILLA,
                netstat: tuple[str, int] | None = None) -> tuple[int, str, str]:
    """Bloque final REAL de la plantilla sobre una carpeta G con cierre PASS CON RESERVAS. Devuelve (rc, 99z o '', 99_veredicto).
    netstat=(salida, rc): netstat FALSO; None: el netstat real del sistema (puerto 5469 libre)."""
    e = d / "e"; g = e / "suite"; g.mkdir(parents=True)
    D4._cierre_dir(g, [("02_replay_fase1", "PASS", 0), ("04c_veredicto", "PASS", 0), ("08c_test214", "RESERVA ADMITIDA C2a", 3)])
    identidad_en_g(g)
    pg = _pg_falso(d, rc_stop, rc_status)
    ruta_ns = f'PATH="$(cygpath -u "{_netstat_falso(d, *netstat).as_posix()}"):$PATH"; ' if netstat is not None else ""
    destino = f'"{(g / "00_lanzador.log").as_posix()}"' if salida_en_g else f'"{(e / "lanzador.log").as_posix()}"'
    guion = (f'G="$(cygpath -u "{g.as_posix()}")"; VR="{vr.as_posix()}"; FASES="$G/fases.json"; RESERVAS="$G/reservas.json"; '
             f'AUTORIZADO="$G/autorizado.json"; VR_AUTORIZADO_SHA="$(sha256sum "$AUTORIZADO" | cut -c1-64)"; HEAD_ESP={CAND}; RUN_ID={RUN}; '
             f"VR_HERR='{HERR}'; {ruta_ns}"
             f'NOMBRE=prueba; PG="$(cygpath -u "{pg.as_posix()}")"; D=no_hay_cluster; P=5469; R="$G/resumen.txt"; '
             f'anota(){{ echo "$*" >> "$R"; }}; source "$(cygpath -u "{lib.as_posix()}")"\n' + _bloque_final(plantilla))
    (d / "guion.sh").write_text(guion, encoding="utf-8", newline="\n")
    p = subprocess.run([BASH, "-c", f'bash "$(cygpath -u "{(d / "guion.sh").as_posix()}")" > {destino} 2>&1'], capture_output=True, text=True)
    final = e / "99z_resultado_final.txt"
    return p.returncode, final.read_text(encoding="utf-8") if final.is_file() else "", (g / "99_veredicto.txt").read_text(encoding="utf-8")


def _sin_pass_definitivo(r) -> bool:
    rc, final, _ = r
    return rc != 0 and (final == "" or final.startswith("RESULTADO FINAL VINCULANTE: SUITE prueba NO-PASS"))


def parada_fallida_rc(d, lib=LIB, vr=VR):
    return flujo_final(d, rc_stop=1, rc_status=3, lib=lib, vr=vr)


def parada_no_acreditada_servidor_arriba(d, lib=LIB, vr=VR):
    return flujo_final(d, rc_stop=0, rc_status=0, lib=lib, vr=vr)


def sellado_fallido_con_cierre_pass(d, lib=LIB, vr=VR):
    return flujo_final(d, salida_en_g=True, lib=lib, vr=vr)


# ---------- alcance cambiado durante la ejecucion (AJ-P1C-03) ----------

def _disp_tras(d, cambio, vr=VR):
    e = D4.Escenario(d)
    args = e.preparar()
    cambio(d)
    p = D4._py(vr, "disposicion", *args)
    return p.returncode, p.stdout


def reservas_cambiadas_durante_la_ejecucion(d, vr=VR):
    """Despues de autorizar, se amplia C2a a otra fase en el fichero CONSUMIDO (p. ej., por el CONFIG original)."""
    def cambio(d):
        r = json.loads((d / "reservas.json").read_text(encoding="utf-8")); r[1]["nota"] = "ampliada a mano"
        (d / "reservas.json").write_text(json.dumps(r), encoding="utf-8")
    return _disp_tras(d, cambio, vr)


def fases_cambiadas_durante_la_ejecucion(d, vr=VR):
    def cambio(d):
        f = json.loads((d / "fases.json").read_text(encoding="utf-8"))
        for x in f["fases"]:
            if x["fase"] == "08c_test214":
                x["skipped"] = "permitidos"
        (d / "fases.json").write_text(json.dumps(f), encoding="utf-8")
    return _disp_tras(d, cambio, vr)


def alcance_cambiado_de_forma_coherente(d, vr=VR):
    """Se cambian reservas Y el fichero de alcance (con el SHA nuevo): solo el SHA del alcance tomado al empezar lo detecta."""
    def cambio(d):
        r = json.loads((d / "reservas.json").read_text(encoding="utf-8")); r[1]["nota"] = "x"
        (d / "reservas.json").write_text(json.dumps(r), encoding="utf-8")
        a = json.loads((d / "autorizado.json").read_text(encoding="utf-8")); a["reservas"]["sha256"] = sha(d / "reservas.json")
        (d / "autorizado.json").write_text(json.dumps(a), encoding="utf-8")
    return _disp_tras(d, cambio, vr)


@pytest.mark.parametrize("caso", [parada_fallida_rc, parada_no_acreditada_servidor_arriba], ids=lambda c: c.__name__)
def test_caso_nuevo_parada_fallida_sin_pass_definitivo(tmp_path, caso):
    r = caso(tmp_path)
    assert _sin_pass_definitivo(r), f"rc={r[0]} final={r[1]!r}"
    assert "parada del cluster no acreditada" in r[1]


def test_caso_nuevo_sellado_fallido_resultado_final_no_pass(tmp_path):
    rc, final, veredicto = sellado_fallido_con_cierre_pass(tmp_path)
    assert "PASS CON RESERVAS ADMITIDAS" in veredicto.splitlines()[-1]      # el cierre provisional era PASS
    assert veredicto.startswith("PROVISIONAL"), "99_veredicto.txt debe declararse provisional"
    assert final.startswith("RESULTADO FINAL VINCULANTE: SUITE prueba NO-PASS") and rc == 4, f"rc={rc} final={final!r}"


@pytest.mark.parametrize("caso", [reservas_cambiadas_durante_la_ejecucion, fases_cambiadas_durante_la_ejecucion],
                         ids=lambda c: c.__name__)
def test_caso_nuevo_alcance_cambiado_es_no_pass(tmp_path, caso):
    rc, out = caso(tmp_path)
    assert rc == 1 and "NO-PASS" in out and "no es el autorizado" in out, out


# ---------- controles y casos solo v4.1 ----------

@v41
def test_control_flujo_final_conforme_es_pass(tmp_path):
    rc, final, veredicto = flujo_final(tmp_path)
    assert rc == 0 and final.startswith("RESULTADO FINAL VINCULANTE: SUITE prueba PASS CON RESERVAS ADMITIDAS · rc definitivo 0"), final
    assert "PARADA ACREDITADA" in final and "verificacion del manifest: CONFORME" in final and f"run_id: {RUN}" in final
    # el manifest sellado no recoge el resultado final ni el de la parada: estan fuera de G
    m = (tmp_path / "e" / "suite" / "99_manifest_sha256.txt").read_text(encoding="utf-8")
    assert "99z_resultado_final" not in m and "parada" not in m


@v41
def test_v41_alcance_cambiado_de_forma_coherente_es_no_pass(tmp_path):
    rc, out = alcance_cambiado_de_forma_coherente(tmp_path)
    assert rc == 1 and "ha cambiado durante la ejecucion" in out, out


@v41
def test_v41_disposicion_sin_alcance_autorizado_es_no_pass(tmp_path):
    e = D4.Escenario(tmp_path); args = e.preparar()
    i = args.index("--autorizado")
    p = D4._py(VR, "disposicion", *(args[:i] + args[i + 4:]))
    assert p.returncode == 1 and "sin fichero de alcance autorizado" in p.stdout


def _g_sellada(d: pathlib.Path) -> pathlib.Path:
    e = d / "e"; g = e / "suite"; g.mkdir(parents=True)
    (g / "99_veredicto.txt").write_text(f"PROVISIONAL\nSUITE prueba PASS · run_id {RUN} · VEREDICTO CONFORME\n", encoding="utf-8")
    identidad_en_g(g)
    (e / "suite.parada.txt").write_text(f"PARADA ACREDITADA: run_id {RUN}; pg_ctl stop rc 0\n", encoding="utf-8")
    D4._py(VR, "sellar-manifiesto", "--g", g)
    return g


def _final(g, rc_cierre=0, rc_parada=0, rc_sellado=0, vr=VR):
    p = D4._py(vr, "resultado-final", "--g", g, "--nombre", "prueba", "--run-id", RUN, "--rc-cierre", rc_cierre, "--rc-parada", rc_parada,
               "--parada", g.parent / "suite.parada.txt", "--rc-sellado", rc_sellado, "--salida", g.parent / "99z_resultado_final.txt",
               *args_identidad())
    return p.returncode


def final_manifest_alterado(d, vr=VR):
    g = _g_sellada(d)
    (g / "tarde.txt").write_text("escrito despues del sellado\n", encoding="utf-8")
    return _final(g, vr=vr)


def final_sellado_rc_1(d, vr=VR):
    return _final(_g_sellada(d), rc_sellado=1, vr=vr)


def final_cierre_no_pass(d, vr=VR):
    return _final(_g_sellada(d), rc_cierre=4, vr=vr)


def final_parada_rc_1(d, vr=VR):
    return _final(_g_sellada(d), rc_parada=1, vr=vr)


@v41
@pytest.mark.parametrize("caso", [final_manifest_alterado, final_sellado_rc_1, final_cierre_no_pass, final_parada_rc_1], ids=lambda c: c.__name__)
def test_v41_resultado_final_no_pass(tmp_path, caso):
    assert caso(tmp_path) == 4


@v41
def test_v41_resultado_final_conforme_y_fuera_de_g(tmp_path):
    g = _g_sellada(tmp_path)
    assert _final(g) == 0
    p = D4._py(VR, "resultado-final", "--g", g, "--nombre", "prueba", "--run-id", RUN, "--rc-cierre", 0, "--rc-parada", 0,
               "--parada", tmp_path / "e" / "suite.parada.txt", "--rc-sellado", 0, "--salida", g / "99z.txt", *args_identidad())
    assert p.returncode == 2 and not (g / "99z.txt").exists()


# ---------- mutantes (solo v4.1) ----------
# v4.2 (AJ-P1D-01) cambia la linea protegida por M-V41-01/02 (el observador del puerto acredita con su rc): mismo mutante, texto nuevo
_PARADA = 'if [ "$rs" -eq 0 ] && [ "$rst" -eq 3 ] && [ "$ro" -eq 0 ]; then' if ES_V42 else     'if [ "$rs" -eq 0 ] && [ "$rst" -eq 3 ] && [ "$esc" = "0" ]; then'
MUTANTES = [
    ("M-V41-01 rc de pg_ctl stop", "lib", _PARADA, _PARADA.replace('[ "$rs" -eq 0 ] && ', ""), parada_fallida_rc, "flujo"),
    ("M-V41-02 pg_ctl status acredita la parada", "lib", _PARADA, _PARADA.replace(' && [ "$rst" -eq 3 ]', ""),
     parada_no_acreditada_servidor_arriba, "flujo"),
    ("M-V41-03 resultado final exige parada", "vr", '    if rc_parada != 0 or not texto_parada.startswith("PARADA ACREDITADA"):',
     "    if False:", final_parada_rc_1, "final"),
    ("M-V41-04 resultado final exige sellado", "vr", "    if rc_sellado != 0:", "    if False:", final_sellado_rc_1, "final"),
    ("M-V41-05 resultado final recalcula el manifest", "vr", "    if rc_ver != 0:", "    if False:", final_manifest_alterado, "final"),
    ("M-V41-06 resultado final exige cierre PASS", "vr",
     '    if rc_cierre != 0 or not re.search(rf"SUITE {re.escape(nombre)} PASS( |$)", provisional):', "    if False:",
     final_cierre_no_pass, "final"),
    ("M-V41-07 alcance consumido en cada fase", "vr", "        r = alcance_consumido(autorizado, autorizado_sha, fases, reservas)",
     "        r = []", reservas_cambiadas_durante_la_ejecucion, "disp"),
    ("M-V41-08 SHA de fases y reservas consumidas", "vr", "        if f is None or not f.is_file() or _sha(f) != esperado:",
     "        if False:", fases_cambiadas_durante_la_ejecucion, "disp"),
    ("M-V41-09 SHA del alcance tomado al empezar", "vr", "    if _sha(autorizado) != autorizado_sha:", "    if False:",
     alcance_cambiado_de_forma_coherente, "disp"),
    ("M-V41-10 99_veredicto provisional", "vr", '        print(("[PROVISIONAL] " if aviso else "") + linea)\n        return rc\n    if a.orden == "resultado-final":',
     '        print(linea)\n        return rc\n    if a.orden == "resultado-final":', None, "provisional"),
]


def _mutar(tmp: pathlib.Path, original: pathlib.Path, viejo: str, nuevo: str) -> pathlib.Path:
    t = original.read_text(encoding="utf-8")
    assert t.count(viejo) == 1, f"texto del mutante no unico o ausente: {viejo!r}"
    m = tmp / original.name
    m.write_text(t.replace(viejo, nuevo), encoding="utf-8", newline="\n")
    return m


def _rechaza(tipo, r) -> bool:
    return {"flujo": lambda: _sin_pass_definitivo(r), "final": lambda: r == 4, "disp": lambda: r[0] == 1}[tipo]()


@v41
@pytest.mark.parametrize("mid,fich,viejo,nuevo,caso,tipo", [m for m in MUTANTES if m[5] != "provisional"], ids=[m[0] for m in MUTANTES if m[5] != "provisional"])
def test_mutante_v41_muere(tmp_path, mid, fich, viejo, nuevo, caso, tipo):
    for x in ("r", "m", "v"):
        (tmp_path / x).mkdir()
    assert _rechaza(tipo, caso(tmp_path / "r")), f"{mid}: la guarda real no rechaza"
    if fich == "lib":
        obtenido = caso(tmp_path / "m", lib=_mutar(tmp_path / "v", LIB, viejo, nuevo))
    else:
        obtenido = caso(tmp_path / "m", vr=_mutar(tmp_path / "v", VR, viejo, nuevo))
    assert not _rechaza(tipo, obtenido), f"{mid} VIVO: {obtenido}"


@v41
def test_mutante_v41_10_provisional_muere(tmp_path):
    """El cierre impreso (lo que anota la plantilla en resumen.txt) debe llevar [PROVISIONAL]; sin la marca, muere."""
    m = MUTANTES[-1]
    for x in ("r", "m"):
        (tmp_path / x).mkdir()
        D4._cierre_dir(tmp_path / x, [("02_replay_fase1", "PASS", 0), ("04c_veredicto", "PASS", 0), ("08c_test214", "RESERVA ADMITIDA C2a", 3)])
    D4._bash(tmp_path / "r", "vr_cierre prueba")
    assert (tmp_path / "r" / "resumen.txt").read_text(encoding="utf-8").startswith("[PROVISIONAL] SUITE prueba PASS")
    mut = _mutar(tmp_path, VR, m[2], m[3])
    D4._bash(tmp_path / "m", "vr_cierre prueba", vr=mut)
    assert not (tmp_path / "m" / "resumen.txt").read_text(encoding="utf-8").startswith("[PROVISIONAL]"), "M-V41-10 VIVO"
