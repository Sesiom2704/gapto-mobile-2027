# ============================================================
# GAPTO MOBILE 2027
# Fichero: mutantes_f06_t4_p1_g5.py
# Ruta: scripts/dev/mutantes_f06_t4_p1_g5.py
# Descripcion: Arnes de mutacion de los presupuestos instrumentales de test_295 (F06 T4 · P1 local, mandato 44b5aea1…;
#   DICTAMEN_T4_TRANSICION Q6 C y AJ-TR-T4-06). Mutantes M-G5-01..04 (con variantes) de texto EXACTO sobre
#   tests/api/test_295_f06_01h_concurrencia_serial.py; discriminante: tests/api/test_332 (determinista, escala temporal
#   reducida, sin base de datos y sin Neon). Cada mutante tiene que morir POR LA CAUSA ESPERADA: el nodeid esperado
#   falla y su mensaje JUnit casa con la causa declarada; si muere por otra causa o vive, el veredicto lo dice.
#   Motor: journal durable FUERA del arbol (en --evidencia) antes de mutar; preflight verde sin mutar; restauracion
#   verificada por SHA-256 tras cada mutante; si un journal previo existe, restaura y aborta; arbol limpio al final.
#   Uso: python -u scripts/dev/mutantes_f06_t4_p1_g5.py --evidencia <carpeta> [--solo ID,ID]
#   No ejecutar en paralelo con otro arnes ni con la suite sobre el mismo arbol.
# Version: 0.1.0 (F06 T4 · P1 local)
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
F = "tests/api/test_295_f06_01h_concurrencia_serial.py"
D = "tests/api/test_332_f06_t4_p1_presupuestos_g5.py"
NO_RAISE = r"DID NOT RAISE"

LLEGADA = ('    assert evento.wait(p.llegada_s), f"{nombre}: A no llego a su punto de pausa en {p.llegada_s} s ({salida})"')
#: (id, descripcion, [(fichero, original, mutado)], {nodeid_esperado: regex de la causa en el mensaje JUnit})
MUTANTES = [
    ("M-G5-01a", "ignora llegada_s y mantiene la barrera fija de 90 s",
     [(F, LLEGADA, LLEGADA.replace("evento.wait(p.llegada_s)", "evento.wait(90)"))],
     {"test_m_g5_01a_llegada_respeta_su_presupuesto": NO_RAISE}),
    ("M-G5-01b", "ignora fin_s y mantiene el join fijo de 90 s",
     [(F, "        t.join(p.fin_s)\n", "        t.join(90)\n")],
     {"test_m_g5_01b_fin_respeta_su_presupuesto": NO_RAISE, "test_m_g5_03a_hilo_vivo_es_fallo_explicito": NO_RAISE}),
    ("M-G5-01c", "ignora contencion_s y mantiene el limite fijo de 30 s",
     [(F, "            esperar_bloqueado(B, limite=p.contencion_s)\n", "            esperar_bloqueado(B, limite=30)\n")],
     {"test_m_g5_01c_contencion_respeta_su_presupuesto": NO_RAISE}),
    ("M-G5-01d", "ignora retencion_s y mantiene la retencion fija de 90 s",
     [(F, "        if not par[1].wait(_p().retencion_s):\n", "        if not par[1].wait(90):\n")],
     {"test_m_g5_01d_retencion_respeta_su_presupuesto": NO_RAISE}),
    ("M-G5-01e", "ignora limpieza_s y mantiene una limpieza fija de 90 s",
     [(F, "    fin = t0 + _p().limpieza_s\n", "    fin = t0 + 90\n")],
     {"test_limpieza_respeta_su_presupuesto_y_falla_con_hilos_vivos": NO_RAISE}),
    ("M-G5-02", "elimina la exigencia de alcanzar la barrera de llegada",
     [(F, LLEGADA, "    evento.wait(p.llegada_s)")],
     {"test_m_g5_02_sin_llegada_a_la_pausa_es_fallo": NO_RAISE}),
    ("M-G5-03a", "acepta un hilo vivo tras el fin",
     [(F, '    assert not vivos, f"{nombre}: hilo(s) {vivos} vivo(s) tras fin_s = {p.fin_s} s"\n', "")],
     {"test_m_g5_03a_hilo_vivo_es_fallo_explicito": r"Regex pattern did not match[\s\S]*resultado ausente"}),
    ("M-G5-03b", "acepta un resultado ausente (vuelve el KeyError 'r' de B3)",
     [(F, '    assert not ausentes, f"{nombre}: resultado ausente en {ausentes} (excepcion no propagada al resultado)"\n',
       "")],
     {"test_m_g5_03b_resultado_ausente_es_fallo_explicito": r"KeyError: 'r'"}),
    ("M-G5-03c", "no propaga la excepcion del hilo al resultado (la convierte en un resultado vacio)",
     [(F, '            salida["e"] = _cadena(e)\n', '            salida["r"] = None\n')],
     {"test_m_g5_03c_excepcion_se_propaga_al_resultado": r"assert \('OK' == 'EXC'"}),
    ("M-G5-04a", "al configurar el presupuesto altera el plazo contractual de clase B",
     [(F, "    return Presupuesto(**valores, origen=origen)\n",
       '    pet.PLAZO_CLASE_S["B"] = valores["fin_s"]\n    return Presupuesto(**valores, origen=origen)\n')],
     {"test_m_g5_04_configurar_no_altera_plazo_contractual_ni_lock_timeout":
      r"el presupuesto instrumental altero un plazo contractual: [^\n]*-> \{'PLAZO_CLASE_S': \{'A': 8\.0, 'B': 5\.0\}"}),
    ("M-G5-04b", "al configurar el presupuesto altera el lock_timeout de clase A",
     [(F, "    return Presupuesto(**valores, origen=origen)\n",
       '    pet.LOCK_TIMEOUT_CLASE_MS["A"] = int(valores["contencion_s"] * 1000)\n'
       "    return Presupuesto(**valores, origen=origen)\n")],
     {"test_m_g5_04_configurar_no_altera_plazo_contractual_ni_lock_timeout":
      r"el presupuesto instrumental altero un plazo contractual: [^\n]*-> \{[^\n]*'LOCK_TIMEOUT_CLASE_MS': \{'A': 5000"}),
]


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def correr(xml: pathlib.Path) -> tuple[int, dict[str, str], float]:
    """test_332 completo; devuelve rc y {nombre_test: mensaje de fallo} desde el JUnit."""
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
    journal = ev / "mutantes_g5.journal.json"
    salida = ev / "mutantes_g5.jsonl"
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
