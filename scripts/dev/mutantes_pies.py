# ============================================================
# GAPTO MOBILE 2027
# Fichero: mutantes_pies.py
# Ruta: scripts/dev/mutantes_pies.py
# Descripcion: Mutantes del pie fijo «Guardar»/«Crear» en los formularios de una pantalla y de la ficha de cuenta con pestañas (decision 17bf; lamina 17be v0.1).
#   Cada mutante aplica un cambio de texto EXACTO (una sola aparicion), ejecuta la suite discriminante (mobile/__tests__/pies_fijos_17bf.test.tsx) y exige que FALLE POR UNA
#   ASERCION (MUERTO): una suite que no compila o no arranca no cuenta como muerte (NO_DISCRIMINA). Despues restaura y verifica el SHA-256 del original. Antes de mutar
#   escribe un journal (fichero, SHA original y contenido en base64) en la carpeta de evidencia; si al arrancar encuentra un journal sin cerrar, restaura y aborta.
#   Guardas: pie fijo solo en Datos, punto ambar y nota «Ir a Datos», version vigente tras un cambio de «Podrá» (PD-1), historial cargado al abrir su pestaña, hoja de
#   «Podrá» sobre la ficha, cambios de Datos conservados al cambiar de pestaña, «Falta: …» dentro del pie, botones deshabilitados, selector solo con pestañas.
#   Solo toca ficheros del repositorio de trabajo; nada de bases ni red.
# Uso: python -X utf8 scripts/dev/mutantes_pies.py --evidencia <carpeta> [--solo M-PIES-01,M-PIES-02]
# Version: 0.1.0 (F06 1221 PIES-FIJOS-17bf)
# Version: 0.1.1 (F06 1221 PEST-4): reanclaje de M-PIES-20 (el PieFijo de Nueva cuenta queda dentro de `mostrarPieCrearCuenta(pest) ? (…)`: dos espacios mas de sangria); mismo invariante, mismo discriminante.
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
DOM = RAIZ / "mobile" / "src" / "domain" / "fichaCuenta.ts"
EDIT = RAIZ / "mobile" / "src" / "screens" / "EditarCuentaScreen.tsx"
CAP = RAIZ / "mobile" / "src" / "screens" / "CuentasCapacidadesScreen.tsx"
NUEVA = RAIZ / "mobile" / "src" / "screens" / "NuevaCuentaScreen.tsx"
PLT = RAIZ / "mobile" / "src" / "screens" / "PlantillasAjustesScreen.tsx"
COMUN = RAIZ / "mobile" / "src" / "components" / "FichaPestanas.tsx"
SUITE = ["npx", "jest", "__tests__/pies_fijos_17bf.test.tsx", "--silent", "--ci"]

MUTANTES = [
    ("M-PIES-01", DOM, "17bf el pie «Guardar» sale en todas las pestañas de la cuenta",
     "  return pestana === 'DATOS';\n}\n\n/** Punto", "  return true;\n}\n\n/** Punto"),
    ("M-PIES-02", DOM, "17bf el punto ambar sale tambien en Datos",
     "export function mostrarPuntoDatos(hayCambios: boolean, pestana: PestanaCuenta): boolean {\n  return hayCambios && pestana !== 'DATOS';",
     "export function mostrarPuntoDatos(hayCambios: boolean, pestana: PestanaCuenta): boolean {\n  return hayCambios || pestana !== 'DATOS';"),
    ("M-PIES-03", DOM, "17bf la nota «Ir a Datos» sale sin cambios",
     "export function mostrarNotaSinGuardarCuenta(hayCambios: boolean, pestana: PestanaCuenta): boolean {\n  return hayCambios && pestana !== 'DATOS';",
     "export function mostrarNotaSinGuardarCuenta(hayCambios: boolean, pestana: PestanaCuenta): boolean {\n  return pestana !== 'DATOS';"),
    ("M-PIES-04", DOM, "17bf la version vigente ignora la que devuelve «Podrá» (VERSION_DESFASADA en Guardar)",
     "  return deCapacidades != null && deCapacidades > deFicha ? deCapacidades : deFicha;", "  return deFicha;"),
    ("M-PIES-05", EDIT, "17bf el «Guardar» de Datos manda la version de la ficha y no la vigente",
     "row_version: versionVigente(p.ficha.row_version, p.pestanas?.versionCapacidades)", "row_version: p.ficha.row_version"),
    ("M-PIES-06", EDIT, "17bf el pie «Guardar» no depende de la pestaña (sale tambien en Podrá e Historial)",
     "      {mostrarPieGuardarCuenta(pest) ? (\n        <PieFijo", "      {true ? (\n        <PieFijo"),
    ("M-PIES-07", EDIT, "17bf el selector no muestra el punto ambar",
     "punto={mostrarPuntoDatos(salida.hay, pest)}", "punto={false}"),
    ("M-PIES-08", EDIT, "17bf sin la nota de cambios sin guardar en las demás pestañas",
     "        {mostrarNotaSinGuardarCuenta(salida.hay, pest) ? (", "        {false ? ("),
    ("M-PIES-09", EDIT, "17bf cambiar de pestaña descarta lo tecleado en Datos",
     "    setPestana(v);\n    p.pestanas?.onPestana?.(v);", "    setPestana(v);\n    setB(borradorEdicion(p.ficha));\n    p.pestanas?.onPestana?.(v);"),
    ("M-PIES-10", EDIT, "17bf el selector de pestañas sale aunque no haya pestañas (uso suelto)",
     "      {p.pestanas ? (\n        <SelectorPestanas", "      {true ? (\n        <SelectorPestanas"),
    ("M-PIES-11", EDIT, "17bf «Guardar» se habilita sin cambios",
     "deshabilitado={!cambios || falta.length > 0}", "deshabilitado={falta.length > 0}"),
    ("M-PIES-12", EDIT, "17bf salir con cambios no pregunta (la señal se cierra)",
     "usarCambiosSinGuardar(true, b, undefined, 'esta cuenta')", "usarCambiosSinGuardar(false, b, undefined, 'esta cuenta')"),
    ("M-PIES-13", EDIT, "17bf las hojas de «Podrá» no se pintan sobre la ficha",
     "      {p.pestanas?.superposiciones}\n", "      {null}\n"),
    ("M-PIES-14", EDIT, "17bf la pestaña Podrá no pinta su cuerpo",
     "        {pest === 'PODRA' ? p.pestanas?.podra : null}", "        {pest === 'PODRA' ? null : null}"),
    ("M-PIES-15", CAP, "17bf la ficha no recibe la version devuelta tras un cambio de «Podrá»",
     "versionCapacidades: xDetalle?.row_version ?? null,", "versionCapacidades: null,"),
    ("M-PIES-16", CAP, "17bf abrir la pestaña Historial no carga el historial",
     "if (v === 'HISTORIAL') void cargarHistorial(", "if (false) void cargarHistorial("),
    ("M-PIES-17", CAP, "17bf la ficha no lleva las hojas de «Podrá»",
     "          superposiciones: hojaCapacidad(),", "          superposiciones: null,"),
    ("M-PIES-18", PLT, "17bf Plantillas: «Guardar» se habilita siempre",
     "cargando={ocupado} deshabilitado={faltas.length > 0}\n          ayuda={falta ??", "cargando={ocupado} deshabilitado={false}\n          ayuda={falta ??"),
    ("M-PIES-19", PLT, "17bf Plantillas: «Falta: …» no sale dentro del pie",
     "textoFalta={falta} testIDFalta=\"ajplt-falta\"", "textoFalta={null} testIDFalta=\"ajplt-falta\""),
    ("M-PIES-20", NUEVA, "17bf Nueva cuenta: «Crear cuenta» se habilita siempre",
     "cargando={ocupado} deshabilitado={falta.length > 0}\n          ayuda={textoFaltas(falta)", "cargando={ocupado} deshabilitado={false}\n          ayuda={textoFaltas(falta)"),
    ("M-PIES-21", NUEVA, "17bf Nueva cuenta: «Falta: …» no sale dentro del pie",
     "textoFalta={textoFaltas(falta)} testIDFalta=\"cuenta-nueva-faltas\"", "textoFalta={null} testIDFalta=\"cuenta-nueva-faltas\""),
    ("M-PIES-22", COMUN, "17bf el pie fijo no pinta «Falta: …»",
     "{p.textoFalta ? <Text testID={p.testIDFalta}", "{false ? <Text testID={p.testIDFalta}"),
    ("M-PIES-23", NUEVA, "17bf Nueva cuenta: sin cambios al abrir ya pregunta (la señal se abre antes de cargar)",
     "usarCambiosSinGuardar(carga.fase === 'OK' && creada === null, b,", "usarCambiosSinGuardar(creada === null, b,"),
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
