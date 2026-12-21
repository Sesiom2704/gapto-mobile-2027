# ============================================================
# GAPTO MOBILE 2027
# Fichero: mutantes_boton_a.py
# Ruta: scripts/dev/mutantes_boton_a.py
# Descripcion: Mutantes del «boton de opcion A» (decisiones 17bn y 17bo; lamina INV v0.12, E2). Cada mutante aplica un cambio de texto EXACTO (una sola aparicion), ejecuta la suite
#   discriminante (mobile/__tests__/boton_a_17bn.test.tsx) y exige que FALLE POR UNA ASERCION (MUERTO): una suite que no compila o no arranca no cuenta como muerte (NO_DISCRIMINA).
#   Despues restaura y verifica el SHA-256 del original. Antes de mutar escribe un journal (fichero, SHA original y contenido en base64) en la carpeta de evidencia; si al arrancar
#   encuentra un journal sin cerrar, restaura y aborta.
#   Guardas: componente sin ✓, sin borde de acento, sin fondo claro, en pildora, filas no envueltas, sin radiogroup/radio; etiqueta «parcial» con fondo o borde (EtiquetaEstado y EstadoDato);
#   un selector de filtro, periodo o pestanas que usa el componente; un selector de formulario que vuelve a Segmentado.
#   Solo toca ficheros del repositorio de trabajo; nada de bases ni red.
# Uso: python -X utf8 scripts/dev/mutantes_boton_a.py --evidencia <carpeta> [--solo M-BA-01,M-BA-02]
# Version: 0.1.0 (F06 1221 BOTON-A)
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
S = RAIZ / "mobile" / "src"
COMP = S / "components" / "OpcionesBotonA.tsx"
PAT = S / "components" / "Pat.tsx"
BAS = S / "components" / "Basicos.tsx"
CATEG = S / "screens" / "CategoriasAjustesScreen.tsx"
TERC = S / "screens" / "TercerosAjustesScreen.tsx"
PEST = S / "components" / "FichaPestanas.tsx"
PER = S / "components" / "BuscadorPeriodo.tsx"
ACT = S / "screens" / "ActividadScreen.tsx"
REG = S / "screens" / "RegistroGastoScreen.tsx"
CUENTA = S / "screens" / "NuevaCuentaScreen.tsx"
PLT = S / "screens" / "PlantillasAjustesScreen.tsx"
NMAG = S / "components" / "NuevaMagnitud.tsx"
SUITE = ["npx", "jest", "__tests__/boton_a_17bn.test.tsx", "--silent", "--ci"]

MUTANTES = [
    ("M-BA-01", COMP, "17bn el seleccionado no lleva ✓", "{p.seleccionado ? MARCA_BOTON_A : ''}", "{''}"),
    ("M-BA-02", COMP, "17bn el seleccionado no lleva borde de acento", "borderColor: p.seleccionado ? c.accent : c.borderStandard,", "borderColor: c.borderStandard,"),
    ("M-BA-03", COMP, "17bn el borde del seleccionado no se engrosa", "borderWidth: p.seleccionado ? 1.5 : 1,", "borderWidth: 1,"),
    ("M-BA-04", COMP, "17bn el seleccionado no tiene fondo claro", "backgroundColor: p.seleccionado ? c.accentSurface : c.surfacePrimary,", "backgroundColor: c.surfacePrimary,"),
    ("M-BA-05", COMP, "17bn la opcion es una pildora y no un rectangulo de esquinas suaves", "borderRadius: radio.s, paddingHorizontal: espacio.m,", "borderRadius: radio.pill, paddingHorizontal: espacio.m,"),
    ("M-BA-06", COMP, "17bn las filas no se envuelven (una sola fila)", "grupo: { flexDirection: 'row', flexWrap: 'wrap', gap: espacio.s },", "grupo: { flexDirection: 'row', flexWrap: 'nowrap', gap: espacio.s },"),
    ("M-BA-07", COMP, "17bn el grupo pierde el rol radiogroup", "<View accessibilityRole=\"radiogroup\"", "<View"),
    ("M-BA-08", COMP, "17bn la opcion del grupo no es radio", "          rol=\"radio\"\n", ""),
    ("M-BA-09", COMP, "17bn el testID de cada opcion pierde el valor", "testID={`${p.testIDBase}-${String(o.valor)}`}", "testID={p.testIDBase}"),
    ("M-BA-10", COMP, "17bn el grupo preselecciona la primera opcion con valor nulo", "seleccionado={p.valor === o.valor}", "seleccionado={(p.valor ?? p.opciones[0].valor) === o.valor}"),
    ("M-BA-11", PAT, "17bn la etiqueta «parcial» (cifra) lleva fondo", "<View testID={testID} style={s.chip}>", "<View testID={testID} style={[s.chip, { backgroundColor: c.partialSurface }]}>"),
    ("M-BA-12", PAT, "17bn la etiqueta «parcial» (cifra) lleva borde", "<View testID={testID} style={s.chip}>", "<View testID={testID} style={[s.chip, { borderWidth: 1, borderColor: c.warning }]}>"),
    ("M-BA-13", BAS, "17bn la etiqueta «Parcial» de EstadoDato lleva fondo", "<View style={s.chipEstado}>", "<View style={[s.chipEstado, { backgroundColor: c.partialSurface }]}>"),
    ("M-BA-14", BAS, "17bn la etiqueta «Parcial» de EstadoDato lleva borde", "<View style={s.chipEstado}>", "<View style={[s.chipEstado, { borderWidth: 1, borderColor: c.warning }]}>"),
    ("M-BA-15", CATEG, "17bn el filtro de categorias usa el boton A", "<Segmentado<Filtro>", "<OpcionesBotonA<Filtro>"),
    ("M-BA-16", TERC, "17bn el filtro de terceros usa el boton A", "<Segmentado<Filtro>", "<OpcionesBotonA<Filtro>"),
    ("M-BA-17", PEST, "17bn las pestanas de ficha usan el boton A", "<Segmentado<T> testIDBase={p.testIDBase} etiquetaGrupo={p.etiquetaGrupo} unaLinea pestanas", "<OpcionesBotonA<T> testIDBase={p.testIDBase} etiquetaGrupo={p.etiquetaGrupo} unaLinea pestanas"),
    ("M-BA-18", PER, "17bn el chip de periodo usa el boton A", "<Chip relleno={relleno} crecer testID={`${p.testID}-mes`} etiqueta=\"Mes ▾\"", "<OpcionBotonA relleno={relleno} crecer testID={`${p.testID}-mes`} etiqueta=\"Mes ▾\""),
    ("M-BA-19", ACT, "17bn el filtro de tipo de Actividad usa el boton A", "<Chip key={t} relleno={relleno} testID={`filtro-tipo-${t}`}", "<OpcionBotonA key={t} relleno={relleno} testID={`filtro-tipo-${t}`}"),
    ("M-BA-20", REG, "17bn «¿Cuenta para el presupuesto?» vuelve a Segmentado", "<OpcionesBotonA<boolean>\n            testIDBase=\"presupuestable\"", "<Segmentado<boolean>\n            testIDBase=\"presupuestable\""),
    ("M-BA-21", CUENTA, "17bn «De quién es» vuelve a Segmentado", "<OpcionesBotonA<boolean> testIDBase=\"cuenta-reparto\"", "<Segmentado<boolean> testIDBase=\"cuenta-reparto\""),
    ("M-BA-22", PLT, "17bn «Tipo» de la plantilla vuelve a Segmentado", "<OpcionesBotonA<'GASTO' | 'INGRESO'>\n              testIDBase=\"ajplt-tipo\"", "<Segmentado<'GASTO' | 'INGRESO'>\n              testIDBase=\"ajplt-tipo\""),
    ("M-BA-23", NMAG, "17bn «Decimales» vuelve a Segmentado", "<OpcionesBotonA<string>\n            testIDBase=\"nuevamag-decimales\"", "<Segmentado<string>\n            testIDBase=\"nuevamag-decimales\""),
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
