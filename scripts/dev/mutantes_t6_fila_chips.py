# ============================================================
# GAPTO MOBILE 2027
# Fichero: mutantes_t6_fila_chips.py
# Ruta: scripts/dev/mutantes_t6_fila_chips.py
# Descripcion: Mutantes del punto 7a de la cola larga (fila de chips de periodo y filtro en una sola linea; acta del
#   iPhone del 2026-11-26, puntos 14 y 19). Cada mutante aplica un cambio de texto EXACTO, ejecuta la suite
#   discriminante (mobile/__tests__/t6_fila_chips.test.tsx) y exige que FALLE (MUERTO); despues restaura y verifica el
#   SHA-256 del original.
#     M-7A-01: la fila vuelve a `flexWrap: 'wrap'` -> el test tiene que fallar.
#     M-7A-02: el chip de la fila deja de encoger (sin `flexShrink`) -> tiene que fallar.
#     M-7A-03: la regla no reduce nunca el relleno (siempre el mayor) -> tiene que fallar.
#   Antes de mutar escribe un journal (fichero, SHA original y contenido en base64) en la carpeta de evidencia; si al
#   arrancar encuentra un journal sin cerrar, restaura y aborta. Registra por mutante: rc de jest, salida completa,
#   causa y restauracion. Solo toca ficheros del repositorio de trabajo; nada de bases ni de red.
# Uso: python scripts/dev/mutantes_t6_fila_chips.py --evidencia <carpeta>
# Version: 0.1.0 (F06 T6/T4 · insercion en la cola larga, punto 7a)
# ============================================================
from __future__ import annotations

import argparse
import base64
import hashlib
import json
import os
import pathlib
import subprocess
import sys
import time

RAIZ = pathlib.Path(__file__).resolve().parents[2]
BAS = RAIZ / "mobile" / "src" / "components" / "Basicos.tsx"
REG = RAIZ / "mobile" / "src" / "domain" / "fila_chips.ts"
SUITE = ["npx", "jest", "__tests__/t6_fila_chips.test.tsx", "--silent"]

MUTANTES = [
    ("M-7A-01", BAS, "filaChips: { flexDirection: 'row', flexWrap: 'nowrap',", "filaChips: { flexDirection: 'row', flexWrap: 'wrap',",
     "la fila de chips vuelve a admitir salto de linea"),
    ("M-7A-02", BAS, "chipEnFila: { flexShrink: 1, minWidth: 0,", "chipEnFila: { minWidth: 0,", "el chip de la fila deja de encoger"),
    ("M-7A-03", REG, "  for (const r of RELLENOS_CHIP) if (anchoFilaChips(etiquetas, r) <= ancho) return r;",
     "  for (const r of RELLENOS_CHIP) return r;", "la regla nunca reduce el relleno"),
]


def sha(p: pathlib.Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--evidencia", required=True)
    a = ap.parse_args()
    ev = pathlib.Path(a.evidencia)
    ev.mkdir(parents=True, exist_ok=True)
    journal = ev / "journal_mutantes.json"
    if journal.exists():
        j = json.loads(journal.read_text(encoding="utf-8"))
        pathlib.Path(j["fichero"]).write_bytes(base64.b64decode(j["original_b64"]))
        ok = sha(pathlib.Path(j["fichero"])) == j["sha"]
        journal.unlink()
        print(f"ABORTO: journal sin cerrar; restaurado {j['fichero']} (sha ok={ok})")
        return 2
    resultados = []
    for mid, fichero, viejo, nuevo, causa in MUTANTES:
        original = fichero.read_bytes()
        texto = original.decode("utf-8")
        if texto.count(viejo) != 1:
            resultados.append({"mutante": mid, "estado": "NO_APLICABLE", "causa": f"texto exacto encontrado {texto.count(viejo)} veces"})
            continue
        journal.write_text(json.dumps({"fichero": str(fichero), "sha": hashlib.sha256(original).hexdigest(),
                                       "original_b64": base64.b64encode(original).decode()}), encoding="utf-8")
        try:
            fichero.write_bytes(texto.replace(viejo, nuevo, 1).encode("utf-8"))
            t0 = time.time()
            r = subprocess.run(SUITE, cwd=RAIZ / "mobile", capture_output=True, text=True, encoding="utf-8", errors="replace", shell=os.name == "nt")
            salida = (r.stdout + r.stderr)[-4000:]
            (ev / f"{mid}_salida.txt").write_text(r.stdout + r.stderr, encoding="utf-8")
            estado = "MUERTO" if r.returncode != 0 else "VIVO"
            resultados.append({"mutante": mid, "fichero": str(fichero.relative_to(RAIZ)), "causa": causa, "rc": r.returncode,
                               "estado": estado, "duracion_s": round(time.time() - t0, 1), "cola_salida": salida[-600:]})
        finally:
            fichero.write_bytes(original)
            restaurado = sha(fichero) == hashlib.sha256(original).hexdigest()
            resultados[-1]["restaurado_sha_ok"] = restaurado
            journal.unlink()
            if not restaurado:
                print(f"ERROR: {fichero} no se restauro bien")
                return 3
    (ev / "resultado_mutantes.json").write_text(json.dumps(resultados, indent=1, ensure_ascii=False), encoding="utf-8")
    for x in resultados:
        print(x["mutante"], x["estado"], "rc=", x.get("rc"), "restaurado=", x.get("restaurado_sha_ok"))
    return 0 if all(x["estado"] == "MUERTO" for x in resultados) else 1


if __name__ == "__main__":
    sys.exit(main())
