# ============================================================
# GAPTO MOBILE 2027
# Fichero: mutantes_t6_7g.py
# Ruta: scripts/dev/mutantes_t6_7g.py
# Descripcion: Mutantes del punto 7g de la cola larga (decisiones A10 y A11 de Moises del 2026-11-26). Cada mutante
#   aplica un cambio de texto EXACTO, ejecuta la suite discriminante (mobile/__tests__/t6_7g_fechas_y_numeros.test.tsx)
#   y exige que FALLE (MUERTO); despues restaura y verifica el SHA-256 del original.
#     M-7G-01: la fila de periodo no toma el ancho del buscador (ancho del contenedor) -> tiene que fallar.
#     M-7G-02: la fila mide el buscador mas un hueco (se sale del marco) -> tiene que fallar.
#     M-7G-03: los chips de la fila no crecen (el conjunto se queda corto) -> tiene que fallar.
#     M-7G-04: vuelve el numero «N · » en la cabecera de los bloques de «Mas opciones» -> tiene que fallar.
#   Journal antes de mutar, restauracion y SHA como en mutantes_t6_fila_chips.py. Sin bases ni red.
# Uso: python scripts/dev/mutantes_t6_7g.py --evidencia <carpeta>
# Version: 0.1.0 (F06 T6 · cola larga 7g)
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
BP = RAIZ / "mobile" / "src" / "components" / "BuscadorPeriodo.tsx"
FA = RAIZ / "mobile" / "src" / "components" / "FormAgil.tsx"
SUITE = ["npx", "jest", "__tests__/t6_7g_fechas_y_numeros.test.tsx", "--silent"]

MUTANTES = [
    ("M-7G-01", BP, "ancho={p.conBuscador === false ? null : anchoBuscador}>", "ancho={null}>",
     "la fila de periodo no toma el ancho del buscador"),
    ("M-7G-02", BAS, "fijo !== null && { width: fijo, alignSelf: 'flex-start' }", "fijo !== null && { width: fijo + espacio.s, alignSelf: 'flex-start' }",
     "la fila mide el buscador mas un hueco"),
    ("M-7G-03", BAS, "enFila && p.crecer && s.chipCrece,", "false,", "los chips de la fila no crecen"),
    ("M-7G-04", FA, "fontWeight: '600' }]}>{p.etiqueta}</Text>", "fontWeight: '600' }]}>{`${p.orden} · ${p.etiqueta}`}</Text>",
     "vuelve el numero del bloque"),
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
