# ============================================================
# GAPTO MOBILE 2027
# Fichero: mutantes_f06_t4_p1bis_c06a.py
# Ruta: scripts/dev/mutantes_f06_t4_p1bis_c06a.py
# Descripcion: Arnes de mutacion del arnes `_en_paralelo` de test_314 que usan c06a y c06b (F06 T4 · P1-bis, mandato
#   089f80d4…; DICTAMEN_T4_NEON_H2 AJ-NEON-T4-05/07). Mutantes M-C06A-01..06 (con variantes) de texto EXACTO sobre
#   tests/api/test_314_f06_t4_aj05_plazos_desenlaces.py; discriminante: tests/api/test_333 (determinista, escala
#   temporal reducida, sin base de datos y sin Neon). Cada mutante tiene que morir POR LA CAUSA ESPERADA (nodeid y
#   mensaje JUnit). Motor identico al de mutantes_f06_t4_p1_g5.py 0.1.0: journal durable FUERA del arbol (en
#   --evidencia) antes de mutar; preflight verde sin mutar; restauracion verificada por SHA-256 tras cada mutante; si
#   un journal previo existe, restaura y aborta; estado del arbol al final.
#   Uso: python -u scripts/dev/mutantes_f06_t4_p1bis_c06a.py --evidencia <carpeta> [--solo ID,ID]
#   No ejecutar en paralelo con otro arnes ni con la suite sobre el mismo arbol.
# Version: 0.1.0 (F06 T4 · P1-bis)
# ============================================================
from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import re
import subprocess
import sys
import time
import xml.etree.ElementTree as ET

RAIZ = pathlib.Path(__file__).resolve().parents[2]
F = "tests/api/test_314_f06_t4_aj05_plazos_desenlaces.py"
D = "tests/api/test_333_f06_t4_p1bis_paralelo_c06a.py"
NO_RAISE = r"DID NOT RAISE"

RESTANTE = '        restante = p["fin_s"] - (time.monotonic() - t0)\n'
VIVOS = ('    assert not vivos_tras_fin, f"{nombre}: hilo(s) {vivos_tras_fin} vivo(s) tras el presupuesto acumulado '
         "{p['fin_s']} s\"\n")
RETORNO = '    return {"fin_s": _segundos(entorno, VARIABLE_FIN_PARALELO, FIN_PARALELO_DEFECTO_S, retardo),\n'
M04 = "test_m_c06a_04_configurar_no_altera_plazos_ni_deadline"
ALTERO = r"el presupuesto instrumental altero un plazo contractual"
#: (id, descripcion, [(fichero, original, mutado)], {nodeid_esperado: regex de la causa en el mensaje JUnit})
MUTANTES = [
    ("M-C06A-01", "ignora el parametro: presupuesto fijo de 120 s",
     [(F, RESTANTE, RESTANTE.replace('p["fin_s"]', "120"))],
     {"test_m_c06a_01_fin_respeta_su_parametro": NO_RAISE}),
    ("M-C06A-01b", "join consecutivos con el presupuesto completo cada uno (no acumulado)",
     [(F, RESTANTE, '        restante = p["fin_s"]\n')],
     {"test_m_c06a_01b_presupuesto_acumulado_no_por_hilo": NO_RAISE}),
    ("M-C06A-02a", "acepta un hilo todavia vivo tras el presupuesto",
     [(F, VIVOS, "")],
     {"test_m_c06a_02a_hilo_vivo_es_fallo_explicito": r"Regex pattern did not match[\s\S]*resultado ausente"}),
    ("M-C06A-02b", "acepta un resultado ausente (vuelve el KeyError)",
     [(F, '    assert not ausentes, f"{nombre}: resultado ausente en {ausentes}"\n', "")],
     {"test_m_c06a_02b_resultado_ausente_es_fallo_explicito": r"KeyError: 'b'"}),
    ("M-C06A-03", "oculta la excepcion del hilo",
     [(F, "            raise excepciones[k]\n", "            pass\n")],
     {"test_m_c06a_03_excepcion_del_hilo_se_propaga": r"resultado ausente en \['a'\]"}),
    ("M-C06A-04a", "configurar el presupuesto altera el plazo contractual de clase B",
     [(F, RETORNO, '    pet.PLAZO_CLASE_S["B"] = 5.0\n' + RETORNO)], {M04: ALTERO}),
    ("M-C06A-04b", "configurar el presupuesto altera el lock_timeout de clase A",
     [(F, RETORNO, '    pet.LOCK_TIMEOUT_CLASE_MS["A"] = 5000\n' + RETORNO)], {M04: ALTERO}),
    ("M-C06A-04c", "configurar el presupuesto altera un parametro del deadline (tolerancia)",
     [(F, RETORNO, "    pet.TOLERANCIA_DEADLINE_S = 1.0\n" + RETORNO)], {M04: ALTERO}),
    ("M-C06A-05", "sin limpieza: no espera a los trabajadores antes de fallar",
     [(F, '        fin_limpieza = time.monotonic() + p["limpieza_s"]\n', "        fin_limpieza = time.monotonic()\n")],
     {"test_m_c06a_05_limpieza_espera_a_los_trabajadores": r"trabajador vivo tras la limpieza"}),
    ("M-C06A-06", "el solape solo exige el orden de inicio (un replay secuencial contaria)",
     [(F, '    return marcas["a_inicio"] < marcas["b_inicio"] < marcas["a_fin"]\n',
       '    return marcas["a_inicio"] < marcas["b_inicio"]\n')],
     {"test_m_c06a_06_solape_exigido": r"assert not True"}),
]


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def correr(xml: pathlib.Path) -> tuple[int, dict[str, str], float]:
    """test_333 completo; devuelve rc y {nombre_test: mensaje de fallo} desde el JUnit."""
    t0 = time.monotonic()
    cmd = [sys.executable, "-m", "pytest", D, "-q", "-p", "no:cacheprovider", "--rootdir=tests/api",
           "-o", "junit_family=xunit2", f"--junitxml={xml}"]
    rc = subprocess.run(cmd, cwd=RAIZ, capture_output=True).returncode
    fallos = {}
    for caso in ET.parse(xml).getroot().iter("testcase"):
        for f in list(caso.findall("failure")) + list(caso.findall("error")):
            nombre = caso.get("name", "").split("[")[0]
            fallos[nombre] = fallos.get(nombre, "") + (f.get("message") or "") + "\n" + (f.text or "") + "\n"
    return rc, fallos, round(time.monotonic() - t0, 1)


def recuperar_si_pendiente(journal: pathlib.Path) -> bool:
    if not journal.exists():
        return False
    j = json.loads(journal.read_text(encoding="utf-8"))
    for f in j["ficheros"]:
        ruta = RAIZ / f["fichero"]
        ruta.write_bytes(bytes.fromhex(f["original_hex"]))
        if sha(ruta.read_bytes()) != f["sha256"]:
            sys.exit(f"RECUPERACION FALLIDA: identidad no verificada en {f['fichero']}")
    journal.unlink()
    return True


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--evidencia", required=True)
    ap.add_argument("--solo", default="")
    a = ap.parse_args()
    ev = pathlib.Path(a.evidencia)
    ev.mkdir(parents=True, exist_ok=True)
    journal = ev / "mutantes_c06a.journal.json"
    salida = ev / "mutantes_c06a.jsonl"
    if recuperar_si_pendiente(journal):
        print("journal previo: restaurado; se aborta esta ejecucion", flush=True)
        return 3
    solo = {x for x in a.solo.split(",") if x}

    def anotar(d: dict) -> None:
        print(json.dumps(d, ensure_ascii=False), flush=True)
        with salida.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(d, ensure_ascii=False) + "\n")

    rc, fallos, dur = correr(ev / "preflight.xml")
    anotar({"id": "PREFLIGHT", "rc": rc, "fallos": sorted(fallos), "duracion_s": dur})
    if rc != 0:
        print("PREFLIGHT ROJO: no se muta", flush=True)
        return 2
    vivos_o_otra = 0
    for mid, desc, cambios, esperado in MUTANTES:
        if solo and mid not in solo:
            continue
        originales = {}
        for fichero, _, _ in cambios:
            ruta = RAIZ / fichero
            originales.setdefault(fichero, ruta.read_bytes())
        journal.write_text(json.dumps({"mutante": mid, "ficheros": [
            {"fichero": f, "original_hex": b.hex(), "sha256": sha(b)} for f, b in originales.items()]}), encoding="utf-8")
        textos = {f: b.decode("utf-8") for f, b in originales.items()}
        for fichero, viejo, nuevo in cambios:
            n = textos[fichero].count(viejo)
            if n != 1:
                for f, b in originales.items():
                    (RAIZ / f).write_bytes(b)
                journal.unlink()
                sys.exit(f"{mid}: texto original no unico ({n}) en {fichero}")
            textos[fichero] = textos[fichero].replace(viejo, nuevo)
        for f, t in textos.items():
            (RAIZ / f).write_bytes(t.encode("utf-8"))
        try:
            rc, fallos, dur = correr(ev / f"{mid}.xml")
        finally:
            for f, b in originales.items():
                (RAIZ / f).write_bytes(b)
                if sha((RAIZ / f).read_bytes()) != sha(b):
                    sys.exit(f"RESTAURACION FALLIDA en {f} ({mid}); el journal queda en {journal}")
            journal.unlink()
        causas = {n: bool(n in fallos and re.search(rx, fallos[n])) for n, rx in esperado.items()}
        if rc == 0:
            veredicto = "VIVO"
        elif all(causas.values()):
            veredicto = "MUERTO_POR_LA_CAUSA_ESPERADA"
        else:
            veredicto = "MUERTO_POR_OTRA_CAUSA"
        vivos_o_otra += veredicto != "MUERTO_POR_LA_CAUSA_ESPERADA"
        anotar({"id": mid, "descripcion": desc, "veredicto": veredicto, "rc": rc, "duracion_s": dur,
                "esperado": esperado, "causa_esperada_por_nodeid": causas, "fallos": sorted(fallos),
                "mensajes": {n: fallos[n].strip().splitlines()[0][:300] for n in sorted(fallos)},
                "restaurado_sha256": {f: sha(b) for f, b in originales.items()}})
    estado = subprocess.run(["git", "status", "--porcelain"], cwd=RAIZ, capture_output=True, text=True).stdout
    anotar({"id": "FINAL", "mutantes_no_muertos_por_la_causa_esperada": vivos_o_otra,
            "git_status_porcelain": estado})
    return 0 if vivos_o_otra == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
