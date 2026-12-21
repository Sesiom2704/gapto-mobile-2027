# ============================================================
# GAPTO MOBILE 2027
# Fichero: mutantes_pest4.py
# Ruta: scripts/dev/mutantes_pest4.py
# Descripcion: Mutantes de PEST-4 (decisiones 17bp-a, 17bp-b y 17bq-4): regla visual de 4 pestañas en una fila (mismo ancho, 12 px, puntos suspensivos, 2x2 con letra grande, solo con 4 o mas)
#   y alta de cuenta con el formato de la ficha (Datos · Podrá; sin Historial ni «Condiciones»; pie «Crear cuenta» solo en Datos).
#   Cada mutante aplica un cambio de texto EXACTO (una sola aparicion), ejecuta la suite discriminante (mobile/__tests__/pest4_pestanas_1221.test.tsx) y exige que FALLE POR UNA
#   ASERCION (MUERTO): una suite que no compila o no arranca no cuenta como muerte (NO_DISCRIMINA). Despues restaura y verifica el SHA-256 del original. Antes de mutar
#   escribe un journal (fichero, SHA original y contenido en base64) en la carpeta de evidencia; si al arrancar encuentra un journal sin cerrar, restaura y aborta.
#   Solo toca ficheros del repositorio de trabajo; nada de bases ni red.
# Uso: python -X utf8 scripts/dev/mutantes_pest4.py --evidencia <carpeta> [--solo M-PEST4-01,M-PEST4-02]
# Version: 0.1.0 (F06 1221 PEST-4)
# ============================================================
from __future__ import annotations

import argparse
import base64
import hashlib
import json
import os
import pathlib
import re
import subprocess
import sys
import time

RAIZ = pathlib.Path(__file__).resolve().parents[2]
COMUN = RAIZ / "mobile" / "src" / "components" / "FichaPestanas.tsx"
REGLA = RAIZ / "mobile" / "src" / "domain" / "pestanas_regla.ts"
FICHA = RAIZ / "mobile" / "src" / "domain" / "fichaCuenta.ts"
NUEVA = RAIZ / "mobile" / "src" / "screens" / "NuevaCuentaScreen.tsx"
SUITE = ["npx", "jest", "__tests__/pest4_pestanas_1221.test.tsx", "--silent", "--ci"]

MUTANTES = [
    ("M-PEST4-01", COMUN, "17bp-b las pestañas de la fila no tienen el mismo ancho (cada una crece por su contenido)",
     "pestana: { flex: 1, flexBasis: 0, minWidth: 0, minHeight: TACTIL_MIN,", "pestana: { flexGrow: 1, minWidth: 0, minHeight: TACTIL_MIN,"),
    ("M-PEST4-02", REGLA, "17bp-b el texto de la fila no es de 12 px", "export const TAMANO_PESTANA_FILA = 12;", "export const TAMANO_PESTANA_FILA = 13;"),
    ("M-PEST4-03", COMUN, "17bp-b sin puntos suspensivos cuando no cabe", '<Text numberOfLines={1} ellipsizeMode="tail" allowFontScaling={false}', '<Text numberOfLines={1} allowFontScaling={false}'),
    ("M-PEST4-04", FICHA, "17bp-a Historial aparece en el alta de cuenta",
     "  { valor: 'PODRA', etiqueta: 'Podrá' },\n];\n\n/** Pie fijo «Crear", "  { valor: 'PODRA', etiqueta: 'Podrá' },\n  { valor: 'HISTORIAL', etiqueta: 'Historial' },\n];\n\n/** Pie fijo «Crear"),
    ("M-PEST4-05", FICHA, "17bq «Condiciones» (F07) visible en el alta de cuenta",
     "  { valor: 'PODRA', etiqueta: 'Podrá' },\n];\n\n/** Pie fijo «Crear", "  { valor: 'PODRA', etiqueta: 'Podrá' },\n  { valor: 'CONDICIONES', etiqueta: 'Condiciones' },\n];\n\n/** Pie fijo «Crear"),
    ("M-PEST4-06", REGLA, "17bp-b las fichas de 4 pestañas no heredan la regla (solo desde 5)", "export const MIN_PESTANAS_REGLA = 4;", "export const MIN_PESTANAS_REGLA = 5;"),
    ("M-PEST4-07", REGLA, "17bp-b con letra grande no pasa a 2x2", "return letraPintada > LETRA_GRANDE_DESDE ? 'REJILLA' : 'FILA';", "return letraPintada > LETRA_GRANDE_DESDE ? 'FILA' : 'FILA';"),
    ("M-PEST4-08", COMUN, "17bp-b la fila de 4 no es una fila (el selector usa siempre el aspecto estandar)", "        {modo === 'FILA' ? (", "        {false ? ("),
    ("M-PEST4-09", NUEVA, "17bp-a el pie «Crear cuenta» sale tambien en Podrá", "{mostrarPieCrearCuenta(pest) ? (\n        <PieFijo", "{true ? (\n        <PieFijo"),
    ("M-PEST4-10", NUEVA, "17bp-a el alta no se separa en pestañas (Datos se pinta siempre)", "        {pest === 'DATOS' ? (<>\n        <RotuloGrupo", "        {true ? (<>\n        <RotuloGrupo"),
    ("M-PEST4-11", NUEVA, "17bp-a «Podrá» se pinta tambien en Datos", "{pest === 'PODRA' && opcion ? (", "{opcion ? ("),
    ("M-PEST4-12", NUEVA, "17bp-a el selector del alta pierde sus testID de pestaña", "testIDBase=\"cuenta-nueva-pestana\"", "testIDBase=\"cuenta-nueva-otra\""),
    ("M-PEST4-13", COMUN, "17bp-b el texto de la fila escala con la letra del sistema (ya no son 12 px fijos)", "allowFontScaling={false}", "allowFontScaling={true}"),
]


def sha(p: pathlib.Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--evidencia", required=True)
    ap.add_argument("--solo", default="")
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
    solo = {x for x in a.solo.split(",") if x}
    resultados = []
    for mid, fichero, causa, viejo, nuevo in MUTANTES:
        if solo and mid not in solo:
            continue
        original = fichero.read_bytes()
        texto = original.decode("utf-8")
        if texto.count(viejo) != 1:
            resultados.append({"mutante": mid, "estado": "NO_APLICABLE", "causa": f"texto exacto encontrado {texto.count(viejo)} veces"})
            print(mid, "NO_APLICABLE", flush=True)
            continue
        journal.write_text(json.dumps({"fichero": str(fichero), "sha": hashlib.sha256(original).hexdigest(),
                                       "original_b64": base64.b64encode(original).decode()}), encoding="utf-8")
        try:
            fichero.write_bytes(texto.replace(viejo, nuevo, 1).encode("utf-8"))
            t0 = time.time()
            r = subprocess.run(SUITE, cwd=RAIZ / "mobile", capture_output=True, text=True, encoding="utf-8", errors="replace", shell=os.name == "nt")
            salida = r.stdout + r.stderr
            (ev / f"{mid}_salida.txt").write_text(salida, encoding="utf-8")
            m = re.search(r"Tests:\s+(\d+) failed", salida)
            no_arranca = "Test suite failed to run" in salida
            if r.returncode != 0 and m and not no_arranca:
                estado = "MUERTO"
            elif r.returncode == 0:
                estado = "VIVO"
            else:
                estado = "NO_DISCRIMINA"
            resultados.append({"mutante": mid, "fichero": str(fichero.relative_to(RAIZ)).replace("\\", "/"), "causa": causa, "rc": r.returncode,
                               "tests_fallidos": int(m.group(1)) if m else None, "estado": estado,
                               "duracion_s": round(time.time() - t0, 1)})
        finally:
            fichero.write_bytes(original)
            restaurado = sha(fichero) == hashlib.sha256(original).hexdigest()
            resultados[-1]["restaurado_sha_ok"] = restaurado
            journal.unlink()
            if not restaurado:
                print(f"ERROR: {fichero} no se restauro bien")
                return 3
        x = resultados[-1]
        print(x["mutante"], x["estado"], "fallidos=", x.get("tests_fallidos"), "rc=", x.get("rc"), f"{x.get('duracion_s')} s", flush=True)
    (ev / "resultado_mutantes.json").write_text(json.dumps(resultados, indent=1, ensure_ascii=False), encoding="utf-8")
    return 0 if all(x["estado"] == "MUERTO" for x in resultados) else 1


if __name__ == "__main__":
    sys.exit(main())
