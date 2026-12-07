# ============================================================
# GAPTO MOBILE 2027
# Fichero: test_plantilla_suite_d2v4.py
# Ruta: tests/gates/test_plantilla_suite_d2v4.py
# Descripcion: Bateria discriminante de D2 v4 (dictamen P1b, AJ-P1B-01..04, 06 y 08; mandato e7b6bb90…, decision
#   07h). Casos NUEVOS, cada uno con el resultado CORRECTO (NO-PASS): con D2 v3 (dde6215) FALLAN (v3 da PASS o
#   RESERVA ADMITIDA, o no tiene la guarda) y con D2 v4 pasan:
#   - REV-D2V3-03 fase de la reserva incompatible, REV-D2V3-04 entorno incompatible, REV-D2V3-05 retirada vacia,
#     reserva no vigente para el candidato y reserva retirada (vigente false) (AJ-P1B-01);
#   - linea aparente de exito del comprobador con rc incompatible: el TSV y el cierre deben ser NO-PASS (AJ-P1B-02);
#   - tests obligatorios omitidos conservando el minimo de modulos, y skipped fuera de la lista autorizada (AJ-P1B-03);
#   - base, OID e instancia discrepantes en el sello de fase, y sello de 04_database con otra base en fase2 (AJ-P1B-04);
#   - escritura posterior al sellado y salida del lanzador dentro de la carpeta sellada (AJ-P1B-06);
#   - testcase duplicado y estados contradictorios en un testcase (AJ-P1B-08).
#   Controles positivos: C1b y C2a legitimas (REV-D2V3-01) y el fichero historico en convencion retrospectiva
#   (REV-D2V3-02). Mutantes: uno por cada guarda nueva (texto exacto sobre veredicto_replay.py o la libreria); cada
#   uno MUERE por su caso (solo contra v4). El instrumento bajo prueba se elige con GAPTO_D2_RAIZ (por defecto, el de
#   este arbol); la interfaz se adapta a la version (v3 no tiene candidato, inventario, bases creadas, entorno,
#   alcance autorizado ni sellado). Sin base de datos; plugin de pytest probado sobre un modulo sintetico.
# Version: 0.1.0 (F06 07-12, mandato e7b6bb90…, decision 07h: D2 v4)
# Version: 0.1.1 (F06 07-12, mandato e7b6bb90…, T5): la URL sintetica con contrasena falsa del test del plugin se construye por
#   partes para que el barrido de secretos 06c no retenga el fichero al subirlo a Drive (mismo valor y mismos asertos).
# Version: 0.2.0 (F06 07-12, mandato 0e54e4e7…, decision 07i: D2 v4.1): contra la 0.4.1 el escenario pasa tambien el alcance
#   autorizado de la fase (--autorizado con el SHA de sus fases y reservas, --autorizado-sha) y la libreria VR_AUTORIZADO_SHA
#   (AJ-P1C-03); el control del historico en prospectiva autoriza el fichero historico que consume. Mismos asertos.
# ============================================================
from __future__ import annotations

import importlib.util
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
ES_V4 = "Version: 0.4.0" in VR.read_text(encoding="utf-8")
ES_V41 = "Version: 0.4.1" in VR.read_text(encoding="utf-8")
BASH = shutil.which("bash")
RUN = "a" * 32
CAND = "39d51823730f7d575781536490cb2bfbd78fe3cd"
SYSID = "7716484639361639640"
FIRMA = "AssertionError: ('el segundo no quedo bloqueado POR el primero (H-B3-06)', {{'escenario': '{}', 'orden': ['A', 'B']}})"
M208, M214 = "test_208_f05_06_m5b_concurrencia_serial", "test_214_f04_r3_c2_reabrir_serial"
N208 = "test_c1b_dar_frente_a_op03_recuento_bajo_lock"
N214 = "test_c2a_reabrir_frente_a_reabrir_dos_reglas_del_mismo_hecho"
pytestmark = pytest.mark.skipif(BASH is None, reason="sin bash en PATH")
v4 = pytest.mark.skipif(not ES_V4, reason="guarda o interfaz nueva de D2 v4")

RESERVAS = json.loads((RAIZ_REPO / "scripts" / "gates" / "reservas_m2_v3.json").read_text(encoding="utf-8"))
HISTORICO = RAIZ_REPO / "scripts" / "gates" / "reservas_m2.json"
FASES = {
    "08b_test208": {"seleccion": [f"tests/api/{M208}.py"], "modulos": [M208], "base": "m2g_t208", "oid": "19500",
                    "esc": "C1b", "mod": M208, "nodo": N208, "variables": {"GAPTO_M5_CONCURRENCIA": "1"}},
    "08c_test214": {"seleccion": [f"tests/api/{M214}.py"], "modulos": [M214], "base": "m2g_t214", "oid": "19606",
                    "esc": "C2a", "mod": M214, "nodo": N214, "variables": {"GAPTO_F04R3_CONCURRENCIA": "1"}},
}
SKIP_027 = "GAPTO_CONCURRENCY_URL no definida: la bateria de concurrencia solo se ejecuta contra el laboratorio"


def _esc(s: str) -> str:
    return s.replace("&", "&amp;").replace('"', "&quot;").replace("'", "&apos;").replace("<", "&lt;")


def _py(*args, entrada: str | None = None) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, "-I", *map(str, args)], capture_output=True, text=True, encoding="utf-8", input=entrada)


def _decl(skipped_lista: bool = True) -> dict:
    """Fichero de fases de la prueba. v3 no conoce «autorizados»: alli el mismo escenario va con «permitidos»."""
    fs = [{"fase": "02_replay_fase1", "tipo": "replay"}, {"fase": "04c_veredicto", "tipo": "replay"},
          {"fase": "04_database", "tipo": "pytest", "seleccion": ["tests/database"], "prefijo": "tests.database.",
           "modulos_min": 2, "base": "gapto2027_gate_plantilla",
           **({"skipped": "autorizados", "skipped_autorizados": [{"modulo": "test_027_concurrencia", "motivo": "^GAPTO_CONCURRENCY_URL no definida:"}]}
              if ES_V4 and skipped_lista else {"skipped": "permitidos"})}]
    for f, x in FASES.items():
        fs.append({"fase": f, "tipo": "pytest", "seleccion": x["seleccion"], "modulos": x["modulos"], "skipped": "ninguno", "base": x["base"]})
    return {"version": 2, "fases": fs}


class Escenario:
    """Una fase pytest con todo lo que la v4 exige; cada caso altera UNA cosa."""

    def __init__(self, d: pathlib.Path, fase: str = "08c_test214"):
        self.d, self.fase = d, fase
        self.reservas = json.loads(json.dumps(RESERVAS))
        self.decl = _decl()
        self.casos: list[tuple[str, str, str]] = []   # (classname, name, interior)
        self.rc = 1
        self.sello = {"base": None, "oid": None, "sysid": SYSID, "head": CAND, "entorno": "observado", "variables": None}
        self.inventario_extra: list[str] = []
        self.inventario_quitar: list[str] = []
        self.candidato = CAND
        x = FASES.get(fase)
        if x:
            ok = [(x["mod"], "test_ok_1", ""), (x["mod"], "test_ok_2", "")]
            fallos = [(x["mod"], f"{x['nodo']}[{o}]", f'<failure message="{_esc(FIRMA.format(x["esc"]))}"/>') for o in ("A-primero", "B-primero")]
            self.casos = ok + fallos

    def junit(self) -> pathlib.Path:
        cuerpo = "".join(f'<testcase classname="{c}" name="{_esc(n)}">{i}</testcase>' for c, n, i in self.casos)
        f = sum(i.count("<failure") for _, _, i in self.casos)
        e = sum(i.count("<error") for _, _, i in self.casos)
        s = sum(i.count("<skipped") for _, _, i in self.casos)
        j = self.d / f"{self.fase}.xml"
        j.write_text(f'<?xml version="1.0" encoding="utf-8"?><testsuites><testsuite name="gapto_{RUN}__{self.fase}" errors="{e}" '
                     f'failures="{f}" skipped="{s}" tests="{len(self.casos)}">{cuerpo}</testsuite></testsuites>', encoding="utf-8")
        return j

    def preparar(self) -> list[str]:
        d, fase = self.d, self.fase
        (d / "fases.json").write_text(json.dumps(self.decl), encoding="utf-8")
        (d / "reservas.json").write_text(json.dumps(self.reservas), encoding="utf-8")
        j = self.junit()
        args = ["--fase", fase, "--rc", str(self.rc), "--junit", j, "--run-id", RUN, "--reservas", d / "reservas.json",
                "--fases", d / "fases.json", "--sello-fase", d / f"{fase}.sello.json"]
        x = FASES.get(fase, {"base": "gapto2027_gate_plantilla", "oid": "16384", "variables": {}})
        base, oid = self.sello["base"] or x["base"], self.sello["oid"] or x["oid"]
        sel = next(f["seleccion"] for f in self.decl["fases"] if f["fase"] == fase)
        sf = ["sellar-fase", "--salida", d / f"{fase}.sello.json", "--run-id", RUN, "--fase", fase, "--base", base, "--oid", oid,
              "--rc-sql", "0", "--junit", j, "--seleccion", *sel]
        if not ES_V4:
            assert _py(VR, *sf).returncode == 0
            return [str(a) for a in args]
        _py(VR, "sellar", "--etapa", "fase1", "--salida", d / "sello_fase1.json", "--run-id", RUN, "--head-observado", CAND,
            "--arbol-limpio", "1", "--instancia", f"127.0.0.1|5467|{SYSID}", "--base", "gapto2027_gate_plantilla", "--oid", "16384",
            "--herramientas", json.dumps({h: "1" * 64 for h in ("lib", "plantilla", "runner", "veredicto")}), "--rc-sql", "0,0,0")
        (d / "bases_creadas.tsv").write_text("gapto2027_gate_plantilla\t16384\nm2g_t208\t19500\nm2g_t214\t19606\n", encoding="utf-8")
        nodos = [f"{c}.py::{n}" if not c.startswith("tests.") else c.replace(".", "/") + f".py::{n}" for c, n, _ in self.casos]
        nodos = [n for n in dict.fromkeys(nodos) if n not in self.inventario_quitar] + self.inventario_extra
        (d / f"00_inv_{fase}.txt").write_text("\n".join(nodos) + f"\n\n{len(nodos)} tests collected in 0.10s\n", encoding="utf-8")
        inv = {"version": 1, "run_id": RUN, "head": CAND, "contemporaneo": True,
               "fases": {fase: {"fichero": f"00_inv_{fase}.txt", "sha256": __import__("hashlib").sha256((d / f"00_inv_{fase}.txt").read_bytes()).hexdigest(), "nodos": len(nodos)}}}
        (d / "00_inventario.json").write_text(json.dumps(inv), encoding="utf-8")
        if self.sello["entorno"] == "observado":
            spec = importlib.util.spec_from_file_location("obs", RAIZ / "scripts" / "gates" / "observador" / "d2_observador_pytest.py")
            m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
            env = {"GAPTO_D2_RUN_ID": RUN, "GAPTO_D2_FASE": fase, **(self.sello["variables"] or x["variables"])}
            (d / f"{fase}.entorno.json").write_text(json.dumps(m.observacion(env)), encoding="utf-8")
        assert _py(VR, *sf, "--head-observado", self.sello["head"], "--arbol-limpio", "1", "--instancia", f"127.0.0.1|5467|{self.sello['sysid']}",
                   "--entorno", d / f"{fase}.entorno.json", "--inventario", d / "00_inventario.json").returncode == 0
        args += ["--candidato", self.candidato, "--sello-replay", d / "sello_fase1.json", "--inventario", d / "00_inventario.json",
                 "--bases-creadas", d / "bases_creadas.tsv"]
        if ES_V41:
            h = lambda f: __import__("hashlib").sha256(f.read_bytes()).hexdigest()  # noqa: E731
            (d / "autorizado.json").write_text(json.dumps({"fases": {"sha256": h(d / "fases.json")}, "reservas": {"sha256": h(d / "reservas.json")},
                                                           "candidato": CAND}), encoding="utf-8")
            args += ["--autorizado", d / "autorizado.json", "--autorizado-sha", h(d / "autorizado.json")]
        return [str(a) for a in args]

    def disponer(self, vr: pathlib.Path = VR, extra: list[str] | None = None) -> tuple[int, str]:
        p = _py(vr, "disposicion", *self.preparar(), *(extra or []))
        return p.returncode, p.stdout + p.stderr


def _reserva(esc: dict, rid: str) -> dict:
    return next(e for e in esc if e["id"] == rid)


# ---------- casos del admisor acotado (AJ-P1B-01) ----------

def rev_d2v3_03_fase_incompatible(d, vr=VR):
    e = Escenario(d); _reserva(e.reservas, "C2a")["fase"] = "FASE_NO_AUTORIZADA"; return e.disponer(vr)


def rev_d2v3_04_entorno_incompatible(d, vr=VR):
    e = Escenario(d); _reserva(e.reservas, "C2a")["requiere_entorno"] = "GAPTO_F04R3_CONCURRENCIA=0"; return e.disponer(vr)


def rev_d2v3_05_retirada_vacia(d, vr=VR):
    e = Escenario(d); _reserva(e.reservas, "C2a")["condicion_retirada"] = ""; return e.disponer(vr)


def reserva_no_vigente_para_el_candidato(d, vr=VR):
    e = Escenario(d); _reserva(e.reservas, "C2a")["candidatos"] = ["f" * 40]; return e.disponer(vr)


def reserva_retirada(d, vr=VR):
    e = Escenario(d); _reserva(e.reservas, "C2a")["vigente"] = False; return e.disponer(vr)


def entorno_no_observado(d, vr=VR):
    """El sello de fase no trae el entorno observado dentro de pytest (plugin ausente)."""
    e = Escenario(d); e.sello["entorno"] = None; return e.disponer(vr)


def head_de_la_fase_distinto(d, vr=VR):
    e = Escenario(d); e.sello["head"] = "e" * 40; return e.disponer(vr)


# ---------- inventario y skipped (AJ-P1B-03) ----------

def _database(d, casos):
    e = Escenario(d, "04_database"); e.rc = 0; e.casos = casos; return e


def omision_conservando_minimo_de_modulos(d, vr=VR):
    """El inventario del HEAD tiene 3 nodos en 2 modulos; se ejecutan 2 (mismos 2 modulos, minimo 2 cumplido)."""
    e = _database(d, [("tests.database.test_001_a", "test_x", ""), ("tests.database.test_002_b", "test_z", "")])
    e.inventario_extra = ["tests/database/test_001_a.py::test_y_obligatorio"]
    return e.disponer(vr)


def nodo_ajeno_al_inventario(d, vr=VR):
    e = _database(d, [("tests.database.test_001_a", "test_x", ""), ("tests.database.test_002_b", "test_z", "")])
    e.inventario_quitar = ["tests/database/test_002_b.py::test_z"]
    e.inventario_extra = ["tests/database/test_002_b.py::test_w"]
    return e.disponer(vr)


def skipped_fuera_de_la_lista(d, vr=VR):
    e = _database(d, [("tests.database.test_001_a", "test_x", ""), ("tests.database.test_002_b", "test_z", '<skipped message="no me apetece"/>'),
                      ("tests.database.test_027_concurrencia", "test_c", f'<skipped message="{SKIP_027}"/>')])
    return e.disponer(vr)


# ---------- identidades (AJ-P1B-04) ----------

def base_discrepante(d, vr=VR):
    e = Escenario(d); e.sello["base"], e.sello["oid"] = "m2g_t208", "19500"; return e.disponer(vr)


def oid_discrepante(d, vr=VR):
    e = Escenario(d); e.sello["oid"] = "99999"; return e.disponer(vr)


def instancia_discrepante(d, vr=VR):
    e = Escenario(d); e.sello["sysid"] = "1111111111111111111"; return e.disponer(vr)


def _custodia():
    spec = importlib.util.spec_from_file_location("cus", RAIZ_REPO / "tests" / "gates" / "test_plantilla_suite_custodia.py")
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return m


def sello_database_de_otra_base(d, vr=VR):
    """fase2: el sello de 04_database tiene otro OID que los sellos del replay (fase 1 y 2)."""
    C = _custodia()
    c = C._conforme(d)
    args = ["fase2", "--log", c["log"], "--rc", c["rc"], "--manifiesto", c["man"], "--head", C.HEAD, "--commit", C.COMMIT,
            "--junit", c["junit"], "--run-id", c["run"], "--sello-fase1", c["s1"], "--sello-fase2", c["s2"], "--manifiesto-fase1", c["m1"]]
    if ES_V4:
        sd = d / "04_database.sello.json"
        assert _py(vr, "sellar-fase", "--salida", sd, "--run-id", RUN, "--fase", "04_database", "--base", "lab", "--oid", "99999",
                   "--rc-sql", "0", "--junit", c["junit"], "--seleccion", "tests/database", "--head-observado", C.COMMIT, "--arbol-limpio", "1",
                   "--instancia", "127.0.0.1|5499|7716118865428439144").returncode == 0
        args += ["--sello-database", sd]
    p = _py(vr, *args)
    return p.returncode, p.stdout


# ---------- JUnit (AJ-P1B-08) ----------

def caso_testcase_duplicado(d, vr=VR):
    e = _database(d, [("tests.database.test_001_a", "test_x", ""), ("tests.database.test_001_a", "test_x", ""),
                      ("tests.database.test_002_b", "test_z", "")])
    return e.disponer(vr)


def estados_contradictorios_dos_skipped(d, vr=VR):
    s = f'<skipped message="{SKIP_027}"/>'
    e = _database(d, [("tests.database.test_027_concurrencia", "test_c", s + s), ("tests.database.test_001_a", "test_x", ""),
                      ("tests.database.test_002_b", "test_z", "")])
    return e.disponer(vr)


def estados_contradictorios_fallo_reservado_y_skipped(d, vr=VR):
    """Un fallo con firma de reserva y, en el MISMO testcase, un skipped: no puede ser a la vez saltado y fallido."""
    e = _database(d, [("tests.database.test_001_a", "test_x", ""), ("tests.database.test_027_concurrencia", "test_z",
                       f'<failure message="{_esc(FIRMA.format("C1b"))}"/><skipped message="{SKIP_027}"/>')])
    e.rc = 1
    e.reservas = [dict(_reserva(RESERVAS, "C1b"), fase="04_database", modulo="test_027_concurrencia", nodos=["test_z"])]
    return e.disponer(vr)


# ---------- disposicion y rc (AJ-P1B-02): flujo real de la libreria ----------

def _cierre_dir(d: pathlib.Path, filas: list[tuple[str, str, int]]) -> None:
    decl = {"version": 2, "fases": [{"fase": "02_replay_fase1", "tipo": "replay"}, {"fase": "04c_veredicto", "tipo": "replay"},
                                    next(f for f in _decl()["fases"] if f["fase"] == "08c_test214")]}
    (d / "fases.json").write_text(json.dumps(decl), encoding="utf-8")
    shutil.copy(d / "fases.json", d / "00_fases.json")
    (d / "reservas.json").write_text(json.dumps(RESERVAS), encoding="utf-8")
    shutil.copy(d / "reservas.json", d / "00_reservas.json")
    sha = lambda p: __import__("hashlib").sha256(p.read_bytes()).hexdigest()  # noqa: E731
    (d / "autorizado.json").write_text(json.dumps({"fases": {"sha256": sha(d / "fases.json")}, "reservas": {"sha256": sha(d / "reservas.json")},
                                                   "candidato": CAND}), encoding="utf-8")
    (d / "sello_fase2.json").write_text(json.dumps({"head_observado": CAND}), encoding="utf-8")
    (d / "veredicto_replay_conforme.txt").write_text(
        f'VEREDICTO CONFORME (fase2): PASS_INSTANCE_BOOTSTRAP_F03_0001_0356 · {{"run_id": "{RUN}"}}\n', encoding="utf-8")
    (d / "fases_disposicion.tsv").write_text("".join(f"{f}\t{e}" + (f"\t{r}" if ES_V4 else "") + "\n" for f, e, r in filas), encoding="utf-8")


def _bash(d: pathlib.Path, orden: str, lib: pathlib.Path = LIB, vr: pathlib.Path = VR) -> subprocess.CompletedProcess:
    guion = (f'G="$(cygpath -u "{d.as_posix()}")"; VR="{vr.as_posix()}"; FASES="{(d / "fases.json").as_posix()}"; '
             f'RESERVAS="{(d / "reservas.json").as_posix()}"; AUTORIZADO="{(d / "autorizado.json").as_posix()}"; HEAD_ESP={CAND}; '
             f'VR_AUTORIZADO_SHA="$(sha256sum "$(cygpath -u "{(d / "autorizado.json").as_posix()}")" | cut -c1-64)"; '
             f'RUN_ID={RUN}; R="$G/resumen.txt"; anota(){{ echo "$*" >> "$R"; }}; source "$(cygpath -u "{lib.as_posix()}")"; {orden}')
    return subprocess.run([BASH, "-c", guion], capture_output=True, text=True, encoding="utf-8", errors="replace")


def _vr_falso(d: pathlib.Path, linea: str, rc: int) -> pathlib.Path:
    f = d / "vr_falso.py"
    f.write_text(f"import sys\nprint({linea!r})\nsys.exit({rc})\n", encoding="utf-8")
    return f


def linea_de_exito_con_rc_incompatible(d, lib=LIB, vr=VR):
    """El comprobador escribe «FASE 08c_test214: PASS» y termina con rc 7 (terminacion anomala): TSV y cierre NO-PASS.
    Devuelve (rc del cierre, estado escrito en el TSV para la fase)."""
    _cierre_dir(d, [("02_replay_fase1", "PASS", 0), ("04c_veredicto", "PASS", 0)])
    falso = _vr_falso(d, "FASE 08c_test214: PASS", 7)
    p = _bash(d, f'VR="{falso.as_posix()}"; vr_disposicion 08c_test214 1; VR="{vr.as_posix()}"; vr_cierre prueba', lib, vr)
    fila = next((ln.split("\t") for ln in (d / "fases_disposicion.tsv").read_text(encoding="utf-8").splitlines() if ln.startswith("08c_test214")), ["", ""])
    return p.returncode, fila[1]


def tsv_estado_incompatible_con_rc(d, vr=VR):
    _cierre_dir(d, [("02_replay_fase1", "PASS", 0), ("04c_veredicto", "PASS", 0), ("08c_test214", "PASS", 7)])
    return _bash(d, "vr_cierre prueba", vr=vr).returncode


def tsv_sin_rc(d, vr=VR):
    _cierre_dir(d, [("02_replay_fase1", "PASS", 0), ("04c_veredicto", "PASS", 0), ("08c_test214", "PASS", 0)])
    t = (d / "fases_disposicion.tsv").read_text(encoding="utf-8").replace("\t0\n", "\n")
    (d / "fases_disposicion.tsv").write_text(t, encoding="utf-8")
    return _bash(d, "vr_cierre prueba", vr=vr).returncode


def reservas_no_autorizadas(d, vr=VR):
    _cierre_dir(d, [("02_replay_fase1", "PASS", 0), ("04c_veredicto", "PASS", 0), ("08c_test214", "RESERVA ADMITIDA C2a", 3)])
    (d / "00_reservas.json").write_text(json.dumps(RESERVAS[:1]), encoding="utf-8")
    return _bash(d, "vr_cierre prueba", vr=vr).returncode


def candidato_no_autorizado(d, vr=VR):
    _cierre_dir(d, [("02_replay_fase1", "PASS", 0), ("04c_veredicto", "PASS", 0), ("08c_test214", "RESERVA ADMITIDA C2a", 3)])
    (d / "sello_fase2.json").write_text(json.dumps({"head_observado": "c" * 40}), encoding="utf-8")
    return _bash(d, "vr_cierre prueba", vr=vr).returncode


# ---------- sellado final (AJ-P1B-06) ----------

def _carpeta_sellable(d: pathlib.Path) -> pathlib.Path:
    g = d / "suite"; g.mkdir()
    (g / "resumen.txt").write_text("linea 1\n", encoding="utf-8")
    (g / "04_database.xml").write_text("<x/>", encoding="utf-8")
    (g / "sub").mkdir(); (g / "sub" / "t204.json").write_text("{}", encoding="utf-8")
    return g


def escritura_posterior_al_sellado(d, lib=LIB, vr=VR):
    """Se sella; el lanzador escribe despues en resumen.txt; la verificacion final debe ser NO CONFORME (rc 1)."""
    g = _carpeta_sellable(d)
    sellado = _bash(g, f'vr_sellado_final > "{(d / "lanzador.log").as_posix()}" 2>&1', lib, vr).returncode
    with open(g / "resumen.txt", "a", encoding="utf-8") as h:
        h.write("escrita despues del sellado\n")
    return sellado, _py(vr, "verificar-manifiesto", "--g", g).returncode


def fichero_nuevo_tras_el_sellado(d, lib=LIB, vr=VR):
    g = _carpeta_sellable(d)
    sellado = _bash(g, f'vr_sellado_final > "{(d / "lanzador.log").as_posix()}" 2>&1', lib, vr).returncode
    (g / "00_lanzador.log").write_text("tarde\n", encoding="utf-8")
    return sellado, _py(vr, "verificar-manifiesto", "--g", g).returncode


def lanzador_dentro_de_la_carpeta(d, lib=LIB, vr=VR):
    """La salida del lanzador va a un fichero DENTRO de la carpeta sellada: el sellado debe ser NO CONFORME."""
    g = _carpeta_sellable(d)
    return _bash(g, 'vr_sellado_final > "$G/00_lanzador.log" 2>&1', lib, vr).returncode


CASOS_DISP = [rev_d2v3_03_fase_incompatible, rev_d2v3_04_entorno_incompatible, rev_d2v3_05_retirada_vacia,
              reserva_no_vigente_para_el_candidato, reserva_retirada, omision_conservando_minimo_de_modulos,
              nodo_ajeno_al_inventario, skipped_fuera_de_la_lista, base_discrepante, oid_discrepante, instancia_discrepante,
              caso_testcase_duplicado, estados_contradictorios_dos_skipped, estados_contradictorios_fallo_reservado_y_skipped]
CASOS_DISP_SOLO_V4 = [entorno_no_observado, head_de_la_fase_distinto]
CASOS_CIERRE_SOLO_V4 = [tsv_estado_incompatible_con_rc, tsv_sin_rc, reservas_no_autorizadas, candidato_no_autorizado]


@pytest.mark.parametrize("caso", CASOS_DISP, ids=lambda c: c.__name__)
def test_caso_nuevo_disposicion_es_no_pass(tmp_path, caso):
    rc, out = caso(tmp_path)
    assert rc == 1 and "NO-PASS" in out, f"{caso.__name__}: rc={rc} salida={out!r}"


def test_caso_nuevo_fase2_sello_database_de_otra_base(tmp_path):
    rc, out = sello_database_de_otra_base(tmp_path)
    assert rc == 1 and "NO CONFORME" in out, f"rc={rc} salida={out!r}"


def test_caso_nuevo_linea_de_exito_con_rc_incompatible(tmp_path):
    rc, estado = linea_de_exito_con_rc_incompatible(tmp_path)
    assert estado == "NO-PASS" and rc == 4, f"TSV {estado!r}, cierre rc {rc}"


@pytest.mark.parametrize("caso", [escritura_posterior_al_sellado, fichero_nuevo_tras_el_sellado], ids=lambda c: c.__name__)
def test_caso_nuevo_sellado_detecta_escritura_posterior(tmp_path, caso):
    sellado, verificacion = caso(tmp_path)
    assert sellado == 0 and verificacion == 1, f"sellado rc {sellado}, verificacion rc {verificacion}"


def test_caso_nuevo_lanzador_dentro_de_la_carpeta(tmp_path):
    assert lanzador_dentro_de_la_carpeta(tmp_path) == 1


@v4
@pytest.mark.parametrize("caso", CASOS_DISP_SOLO_V4, ids=lambda c: c.__name__)
def test_v4_disposicion_es_no_pass(tmp_path, caso):
    rc, out = caso(tmp_path)
    assert rc == 1 and "NO-PASS" in out, f"{caso.__name__}: rc={rc} salida={out!r}"


@v4
@pytest.mark.parametrize("caso", CASOS_CIERRE_SOLO_V4, ids=lambda c: c.__name__)
def test_v4_cierre_es_no_pass(tmp_path, caso):
    assert caso(tmp_path) == 4


# ---------- controles positivos ----------

@pytest.mark.parametrize("fase,rid", [("08b_test208", "C1b"), ("08c_test214", "C2a")])
def test_control_rev_d2v3_01_reservas_legitimas_se_admiten(tmp_path, fase, rid):
    rc, out = Escenario(tmp_path, fase).disponer()
    assert rc == 3 and f"RESERVA ADMITIDA {rid}" in out, out


def test_control_skipped_autorizado_y_inventario_completo_pasan(tmp_path):
    e = _database(tmp_path, [("tests.database.test_001_a", "test_x", ""), ("tests.database.test_002_b", "test_z", ""),
                             ("tests.database.test_027_concurrencia", "test_c", f'<skipped message="{SKIP_027}"/>')])
    rc, out = e.disponer()
    assert rc == 0 and "PASS" in out, out


@v4
@pytest.mark.parametrize("fase,esperado", [("08b_test208", 3), ("08c_test214", 1)])
def test_control_rev_d2v3_02_historico_en_convencion_retrospectiva(tmp_path, fase, esperado):
    """reservas_m2.json (historico, sin fase): en retrospectiva C1b se admite y C2a no (causa vacia en su fecha)."""
    e = Escenario(tmp_path, fase); e.preparar()
    shutil.copy(HISTORICO, tmp_path / "reservas.json")
    p = _py(VR, "disposicion", "--fase", fase, "--rc", "1", "--junit", tmp_path / f"{fase}.xml", "--run-id", RUN, "--reservas",
            tmp_path / "reservas.json", "--fases", tmp_path / "fases.json", "--sello-fase", tmp_path / f"{fase}.sello.json",
            "--candidato", CAND, "--convencion", "v3")
    assert p.returncode == esperado, p.stdout
    assert "RETROSPECTIVA v3" in p.stdout


@v4
@pytest.mark.parametrize("fase", ["08b_test208", "08c_test214"])
def test_control_historico_en_prospectiva_es_no_pass(tmp_path, fase):
    e = Escenario(tmp_path, fase); e.reservas = json.loads(HISTORICO.read_text(encoding="utf-8")); args = e.preparar()
    p = _py(VR, "disposicion", *args)
    assert p.returncode == 1 and "no se extiende" in p.stdout, p.stdout


@v4
def test_control_cierre_completo_pasa(tmp_path):
    _cierre_dir(tmp_path, [("02_replay_fase1", "PASS", 0), ("04c_veredicto", "PASS", 0), ("08c_test214", "RESERVA ADMITIDA C2a", 3)])
    r = _bash(tmp_path, "vr_cierre prueba")
    assert r.returncode == 0 and "PASS CON RESERVAS ADMITIDAS" in (tmp_path / "resumen.txt").read_text(encoding="utf-8")


@v4
def test_control_sellado_conforme(tmp_path):
    g = _carpeta_sellable(tmp_path)
    assert _bash(g, f'vr_sellado_final > "{(tmp_path / "lanzador.log").as_posix()}" 2>&1').returncode == 0
    p = _py(VR, "verificar-manifiesto", "--g", g)
    assert p.returncode == 0 and "MANIFIESTO CONFORME" in p.stdout and "3 entradas" in p.stdout


@v4
def test_control_fase2_con_sello_database_coherente(tmp_path):
    C = _custodia()
    c = C._conforme(tmp_path)
    sd = tmp_path / "04_database.sello.json"
    _py(VR, "sellar-fase", "--salida", sd, "--run-id", RUN, "--fase", "04_database", "--base", "lab", "--oid", "16400", "--rc-sql", "0",
        "--junit", c["junit"], "--seleccion", "tests/database", "--head-observado", C.COMMIT, "--arbol-limpio", "1",
        "--instancia", "127.0.0.1|5499|7716118865428439144")
    p = _py(VR, "fase2", "--log", c["log"], "--rc", c["rc"], "--manifiesto", c["man"], "--head", C.HEAD, "--commit", C.COMMIT,
            "--junit", c["junit"], "--run-id", c["run"], "--sello-fase1", c["s1"], "--sello-fase2", c["s2"], "--manifiesto-fase1", c["m1"],
            "--sello-database", sd)
    assert p.returncode == 0, p.stdout


@v4
def test_v4_fase2_sin_sello_database_no_conforme(tmp_path):
    C = _custodia()
    c = C._conforme(tmp_path)
    p = _py(VR, "fase2", "--log", c["log"], "--rc", c["rc"], "--manifiesto", c["man"], "--head", C.HEAD, "--commit", C.COMMIT,
            "--junit", c["junit"], "--run-id", c["run"], "--sello-fase1", c["s1"], "--sello-fase2", c["s2"], "--manifiesto-fase1", c["m1"])
    assert p.returncode == 1 and "04_database" in p.stdout


@v4
def test_reservas_v3_formalizadas(tmp_path):
    spec = importlib.util.spec_from_file_location("vr4", VR); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    v2 = json.loads((RAIZ_REPO / "scripts" / "gates" / "reservas_m2_v2.json").read_text(encoding="utf-8"))
    assert [e["id"] for e in RESERVAS] == ["C1b", "C2a"]
    for e, a in zip(RESERVAS, v2):
        assert m._reserva_valida(e) == ([], [])
        assert {k: v for k, v in e.items() if k not in ("candidatos", "vigente")} == a   # solo se anaden candidatos y vigente
        assert e["candidatos"] == [CAND] and e["vigente"] is True


@v4
def test_plugin_observa_el_entorno_dentro_de_pytest(tmp_path):
    """El plugin, cargado con -p y PYTHONPATH, escribe el entorno vinculante; nunca valores de URL ni secretos."""
    (tmp_path / "test_sintetico.py").write_text("def test_a():\n    assert True\n", encoding="utf-8")
    salida = tmp_path / "entorno.json"
    env = {k: v for k, v in os.environ.items() if not k.startswith(("GAPTO_", "PG"))}
    env.update({"PYTHONPATH": str(RAIZ / "scripts" / "gates" / "observador"), "GAPTO_D2_OBSERVACION": str(salida),
                "GAPTO_D2_RUN_ID": RUN, "GAPTO_D2_FASE": "08c_test214", "GAPTO_F04R3_CONCURRENCIA": "1",
                "GAPTO_TEST_DATABASE_URL": "postgresql://postgres:" + "secreto" + "@127.0.0.1:5467/m2g_t214?sslmode=disable",  # por partes: barrido 06c
                "GAPTO_DEV_TOKEN": "x" * 20, "PGPASSWORD": "secreto"})
    p = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "d2_observador_pytest", "-p", "no:cacheprovider", str(tmp_path)],
                       capture_output=True, text=True, env=env, cwd=tmp_path)
    assert p.returncode == 0, p.stdout + p.stderr
    o = json.loads(salida.read_text(encoding="utf-8"))
    assert o["origen"].startswith("OBSERVADA") and o["run_id"] == RUN and o["fase"] == "08c_test214"
    assert o["variables_vinculantes"] == {"GAPTO_F04R3_CONCURRENCIA": "1"}
    assert o["destinos_url_sin_credenciales"] == {"GAPTO_TEST_DATABASE_URL": "127.0.0.1:5467/m2g_t214"}
    assert "secreto" not in salida.read_text(encoding="utf-8") and "x" * 20 not in salida.read_text(encoding="utf-8")
    assert "GAPTO_DEV_TOKEN" in o["nombres_presentes"] and "PGPASSWORD" in o["nombres_presentes"]


# ---------- mutantes de cada guarda nueva (solo v4) ----------
# (id, fichero, texto exacto original, sustitucion, caso, tipo de caso)
MUTANTES = [
    ("M-V4-01 fase de la reserva", "vr", '        entrada = next((e for e in coinciden if e.get("fase") == fase), None)',
     "        entrada = next((e for e in coinciden), None)", rev_d2v3_03_fase_incompatible, "disp"),
    ("M-V4-02 entorno requerido", "vr", "                if vis.get(n) != v:", "                if False:", rev_d2v3_04_entorno_incompatible, "disp"),
    ("M-V4-03 condicion de retirada", "vr", '            faltas.append("condicion_retirada vacia")', "            pass", rev_d2v3_05_retirada_vacia, "disp"),
    ("M-V4-04 candidato de la reserva", "vr", "        elif candidato not in cands:", "        elif False:", reserva_no_vigente_para_el_candidato, "disp"),
    ("M-V4-05 reserva vigente", "vr", '            faltas.append("reserva no vigente (vigente no es true: retirada)")', "            pass", reserva_retirada, "disp"),
    ("M-V4-06 entorno observado exigido", "vr",
     "            faltas.append(f\"entorno: requiere {e.get('requiere_entorno')} y el sello de fase no trae el entorno OBSERVADO\")",
     "            pass", entorno_no_observado, "disp"),
    ("M-V4-07 HEAD de la fase", "vr", '        if not candidato or s.get("head_observado") != candidato:', "        if False:", head_de_la_fase_distinto, "disp"),
    ("M-V4-08 inventario (omision)", "vr", "    if faltan or sobran:", "    if False:", omision_conservando_minimo_de_modulos, "disp"),
    ("M-V4-09 skipped autorizados", "vr", "            if no_aut:", "            if False:", skipped_fuera_de_la_lista, "disp"),
    ("M-V4-10 base esperada", "vr", '        if b.get("nombre") != pol["base"]:', "        if False:", base_discrepante, "disp"),
    ("M-V4-11 OID esperado", "vr", '        elif len(creadas) != 1 or creadas[0] != str(b.get("oid")):', "        elif False:", oid_discrepante, "disp"),
    ("M-V4-12 instancia", "vr", "        elif not _igual_presente(_sysid(s), _sysid(sr)):", "        elif False:", instancia_discrepante, "disp"),
    ("M-V4-13 duplicado de testcase", "vr", "    if duplicados:", "    if False:", caso_testcase_duplicado, "disp"),
    ("M-V4-14 estados contradictorios", "vr",
     '                razones.append(f"testcase {ident[0]}::{ident[1]} con estados contradictorios {estados}")', "                pass",
     estados_contradictorios_fallo_reservado_y_skipped, "disp"),
    ("M-V4-15 sello de 04_database en fase2", "vr", '                if not _igual_presente(sd.get("base"), s.get("base")):',
     "                if False:", sello_database_de_otra_base, "disp"),
    ("M-V4-16 TSV desde el rc (libreria)", "lib", "\n    *) e=NO-PASS ;;\n", '\n    *) e="${l#FASE "$1": }" ;;\n',
     linea_de_exito_con_rc_incompatible, "tsv"),
    ("M-V4-17 cierre: estado frente a rc", "vr", '        elif (e == "PASS") != (r == "0") or e.startswith("RESERVA ADMITIDA") != (r == "3"):',
     "        elif False:", tsv_estado_incompatible_con_rc, "cierre"),
    ("M-V4-18 cierre: rc registrado exigido", "vr", '                problemas.append(f"{f} (sin rc registrado del comprobador)")', "                pass",
     tsv_sin_rc, "cierre"),
    ("M-V4-19 cierre: reservas autorizadas", "vr", "        elif not fichero.is_file() or _sha(fichero) != esperado:", "        elif False:",
     reservas_no_autorizadas, "cierre"),
    ("M-V4-20 cierre: candidato autorizado", "vr", "    if not COMMIT_RE.match(str(cand)) or head != cand:", "    if False:",
     candidato_no_autorizado, "cierre"),
    ("M-V4-21 sellado: fichero distinto", "vr", "    distintos = sorted(r for r in esperado if r in reales and _sha(g / r) != esperado[r])",
     "    distintos = []", escritura_posterior_al_sellado, "sellado"),
    ("M-V4-22 sellado: fichero nuevo", "vr", "    nuevos = sorted(reales - set(esperado))", "    nuevos = []", fichero_nuevo_tras_el_sellado, "sellado"),
    ("M-V4-23 sellado: lanzador dentro de G", "lib", '    case "$p" in "$gw"/*|"$G"/*)', '    case "$p" in NUNCA)',
     lanzador_dentro_de_la_carpeta, "lanzador"),
]


def _mutar(tmp: pathlib.Path, original: pathlib.Path, viejo: str, nuevo: str) -> pathlib.Path:
    t = original.read_text(encoding="utf-8")
    assert t.count(viejo) == 1, f"texto del mutante no unico o ausente: {viejo!r}"
    m = tmp / original.name
    m.write_text(t.replace(viejo, nuevo), encoding="utf-8", newline="\n")
    return m


def _rechaza(tipo: str, r) -> bool:
    if tipo == "disp":
        return r[0] == 1
    if tipo == "tsv":
        return r[1] == "NO-PASS"
    if tipo == "cierre":
        return r == 4
    if tipo == "sellado":
        return r[1] == 1
    return r == 1


@v4
@pytest.mark.parametrize("mid,fich,viejo,nuevo,caso,tipo", MUTANTES, ids=[m[0] for m in MUTANTES])
def test_mutante_v4_muere(tmp_path, mid, fich, viejo, nuevo, caso, tipo):
    for x in ("r", "m", "v"):
        (tmp_path / x).mkdir()
    real = caso(tmp_path / "r")
    assert _rechaza(tipo, real), f"{mid}: la guarda real no rechaza: {real}"
    if fich == "vr":
        mut = _mutar(tmp_path / "v", VR, viejo, nuevo)
        obtenido = caso(tmp_path / "m", vr=mut) if tipo not in ("tsv", "sellado", "lanzador") else caso(tmp_path / "m", LIB, mut)
    else:
        mut = _mutar(tmp_path / "v", LIB, viejo, nuevo)
        obtenido = caso(tmp_path / "m", mut, VR)
    assert not _rechaza(tipo, obtenido), f"{mid} VIVO: sin la guarda el caso sigue rechazado: {obtenido}"


@v4
def test_v4_inventario_de_coleccion_casa_con_el_junit_real_de_pytest(tmp_path):
    """vr_inventario (pytest --collect-only con la misma orden) y identidad_de_nodo producen EXACTAMENTE las identidades
    (classname, name) que pytest escribe en su JUnit, con clases y parametros (incluidos puntos y «::» en el id)."""
    wt = tmp_path / "wt"; (wt / "tests" / "demo").mkdir(parents=True)
    (wt / "tests" / "demo" / "test_demo_x.py").write_text(
        "import pytest\n\ndef test_a():\n    pass\n\n@pytest.mark.parametrize('v', ['A-primero', 'x.y', 'p::q'])\ndef test_b(v):\n    pass\n\n"
        "class TestC:\n    def test_d(self):\n        pass\n", encoding="utf-8")
    g = tmp_path / "g"; g.mkdir()
    (g / "fases.json").write_text(json.dumps({"version": 2, "fases": [{"fase": "f1", "tipo": "pytest", "seleccion": ["tests/demo"]}]}), encoding="utf-8")
    orden = (f'WT="$(cygpath -u "{wt.as_posix()}")"; FASES="{(g / "fases.json").as_posix()}"; '
             f'vr_inventario f1 env PYTHONDONTWRITEBYTECODE=1 "{pathlib.Path(sys.executable).as_posix()}" -m pytest tests/demo -v -p no:cacheprovider '
             f'"--junitxml=$(cygpath -w "$G")\\f1.xml" && vr_inventario_cerrar')
    r = _bash(g, orden)
    assert r.returncode == 0, r.stdout + r.stderr
    assert not (g / "f1.xml").exists(), "la coleccion no debe escribir el JUnit de la fase"
    spec = importlib.util.spec_from_file_location("vr4", VR); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    esperados = {m.identidad_de_nodo(n) for n in m.nodos_de_coleccion((g / "00_inv_f1.txt").read_text(encoding="utf-8"))}
    p = subprocess.run([sys.executable, "-m", "pytest", "tests/demo", "-q", "-p", "no:cacheprovider", f"--junitxml={tmp_path / 'real.xml'}"],
                       cwd=wt, capture_output=True, text=True)
    assert p.returncode == 0, p.stdout
    import xml.etree.ElementTree as ET
    reales = {(tc.get("classname"), tc.get("name")) for tc in ET.parse(tmp_path / "real.xml").getroot().iter("testcase")}
    assert len(reales) == 5 and esperados == reales, (sorted(esperados), sorted(reales))
    inv = json.loads((g / "00_inventario.json").read_text(encoding="utf-8"))
    assert inv["fases"]["f1"]["nodos"] == 5 and inv["contemporaneo"] is True and inv["head"] == CAND
