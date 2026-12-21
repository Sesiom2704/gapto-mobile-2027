# ============================================================
# GAPTO MOBILE 2027
# Fichero: mutantes_cli17bu.py
# Ruta: scripts/dev/mutantes_cli17bu.py
# Descripcion: Mutantes de CLI-17BU (decision 17bu, puntos 3 y 5): «Renta mensual» en el Resumen del contrato (solo con rentas disponibles y renta en OK, con el importe de la regla) y aviso de
#   descarte unificado con el formato de Nuevo gasto en Plantillas, Terceros, Preferencias, Categorias, Contextos y Editar propiedad.
#   Cada mutante aplica un cambio de texto EXACTO (una sola aparicion), ejecuta la suite discriminante (cli17bu_1221, propiedad_ficha_pestanas y ux1_m03_mas) y exige que FALLE POR UNA
#   ASERCION (MUERTO): una suite que no compila o no arranca no cuenta como muerte (NO_DISCRIMINA). Despues restaura y verifica el SHA-256 del original. Antes de mutar
#   escribe un journal (fichero, SHA original y contenido en base64) en la carpeta de evidencia; si al arrancar encuentra un journal sin cerrar, restaura y aborta.
#   Solo toca ficheros del repositorio de trabajo; nada de bases ni red.
# Uso: python -X utf8 scripts/dev/mutantes_cli17bu.py --evidencia <carpeta> [--solo M-CLI17BU-01,M-CLI17BU-02]
# Version: 0.1.0 (F06 1221 CLI-17BU)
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
CONTRATOS = S / "screens" / "ContratosScreen.tsx"
PESTANAS = S / "domain" / "contrato_pestanas.ts"
CAMBIOS = S / "components" / "CambiosSinGuardar.tsx"
PANEL = S / "components" / "PanelDescartar.tsx"
PLANT = S / "screens" / "PlantillasAjustesScreen.tsx"
TERC = S / "screens" / "TercerosAjustesScreen.tsx"
PREF = S / "screens" / "PreferenciasAjustesScreen.tsx"
CATEG = S / "screens" / "NuevaCategoriaScreen.tsx"
CTX = S / "components" / "Contextos.tsx"
PEDIT = S / "screens" / "PropiedadEditarScreen.tsx"
SUITE = ["npx", "jest", "__tests__/cli17bu_1221.test.tsx", "__tests__/propiedad_ficha_pestanas.test.tsx", "__tests__/ux1_m03_mas.test.tsx", "--silent", "--ci"]

MUTANTES = [
    ("M-CLI17BU-01", CONTRATOS, "17bu-3 la fila «Renta mensual» del Resumen nunca se pinta",
     "{resumenRenta(rentaRes) ? <FilaInfo testID=\"contrato-resumen-renta\"", "{false ? <FilaInfo testID=\"contrato-resumen-renta\""),
    ("M-CLI17BU-02", PESTANAS, "17bu-3 se muestra la renta aunque no este en estado OK",
     "if (!r || r.estado_renta !== 'OK' || !r.regla) return null;", "if (!r || !r.regla) return null;"),
    ("M-CLI17BU-03", PESTANAS, "17bu-3 el importe sale sin formato de euros", "return formatearEur(r.regla.importe);", "return r.regla.importe;"),
    ("M-CLI17BU-04", CONTRATOS, "17bu-3 se pide la renta aunque las rentas no esten disponibles",
     "if (!conRentas || !p.rentas || !idFz) { setRentaRes(null); return; }", "if (!p.rentas || !idFz) { setRentaRes(null); return; }"),
    ("M-CLI17BU-05", CONTRATOS, "17bu-3 la etiqueta del Resumen ya no es «Renta mensual»", "etiqueta=\"Renta mensual\" valor={resumenRenta(rentaRes)!}", "etiqueta=\"Renta\" valor={resumenRenta(rentaRes)!}"),
    ("M-CLI17BU-06", CAMBIOS, "17bu-5 el panel en linea pierde los testID de Ajustes", "enLinea === 'CLASICOS' ? (", "enLinea === 'OTRO' ? ("),
    ("M-CLI17BU-07", CAMBIOS, "17bu-5 la hoja superior vuelve a pintarse junto al panel en linea", "const hojaDescartar = enLinea && objeto ? null :", "const hojaDescartar = enLinea && objeto && false ? null :"),
    ("M-CLI17BU-08", PANEL, "17bu-5 el panel en linea no muestra «Seguir aquí»", "titulo=\"Seguir aquí\"", "titulo=\"Seguir editando\""),
    ("M-CLI17BU-09", PLANT, "17bu-5 Plantillas vuelve a la hoja inferior", "'esta plantilla', 'CLASICOS'", "'esta plantilla'"),
    ("M-CLI17BU-10", TERC, "17bu-5 Terceros vuelve a la hoja inferior", "'este tercero', 'CLASICOS'", "'este tercero'"),
    ("M-CLI17BU-11", PREF, "17bu-5 Preferencias vuelve a la hoja inferior", "'esta preferencia', 'CLASICOS'", "'esta preferencia'"),
    ("M-CLI17BU-12", CATEG, "17bu-5 Categorias vuelve a la hoja inferior", "'esta categoría', 'CLASICOS'", "'esta categoría'"),
    ("M-CLI17BU-13", CTX, "17bu-5 Contextos no coloca el aviso al principio del contenido", "{salida.panelEnLinea}", "{null}"),
    ("M-CLI17BU-14", PEDIT, "17bu-5 Editar propiedad vuelve a la hoja inferior", "'los cambios de esta propiedad', 'CLASICOS'", "'los cambios de esta propiedad'"),
    ("M-CLI17BU-15", PEDIT, "17bu-5 Editar propiedad pregunta con otro objeto", "'los cambios de esta propiedad', 'CLASICOS'", "'esta cosa', 'CLASICOS'"),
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
