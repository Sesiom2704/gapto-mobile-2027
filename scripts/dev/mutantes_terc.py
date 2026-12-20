# ============================================================
# GAPTO MOBILE 2027
# Fichero: mutantes_terc.py
# Ruta: scripts/dev/mutantes_terc.py
# Descripcion: Mutantes de la ficha de tercero con pestañas (decision 17bd; lamina 17bb v0.2). Cada mutante aplica un cambio de texto EXACTO (una sola
#   aparicion), ejecuta la suite discriminante (mobile/__tests__/terceros_ficha_pestanas.test.tsx) y exige que FALLE POR UNA ASERCION (MUERTO): una suite que
#   no compila o no arranca no cuenta como muerte (NO_DISCRIMINA). Despues restaura y verifica el SHA-256 del original. Antes de mutar escribe un journal
#   (fichero, SHA original y contenido en base64) en la carpeta de evidencia; si al arrancar encuentra un journal sin cerrar, restaura y aborta.
#   Guardas: pie de Guardar solo en General, tercero nuevo sin selector, punto ambar y nota «Ir a General», lectura perezosa de la ficha, riesgo
#   VERSION_DESFASADA (relectura de ficha y lista tras cada escritura, version real en la peticion), bloqueo de Guardar mientras se escribe,
#   hoja que solo se cierra si el alta se confirma. Solo toca ficheros del repositorio de trabajo; nada de bases ni red.
# Uso: python scripts/dev/mutantes_terc.py --evidencia <carpeta> [--solo M-TERC-01,M-TERC-02]
# Version: 0.1.0 (F06 1220 TERC; decision 17bd)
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
DOM = RAIZ / "mobile" / "src" / "domain" / "fichaTercero.ts"
PANT = RAIZ / "mobile" / "src" / "screens" / "TercerosAjustesScreen.tsx"
COMUN = RAIZ / "mobile" / "src" / "components" / "FichaPestanas.tsx"
HOOK = RAIZ / "mobile" / "src" / "state" / "useClasificacionesTercero.ts"
SUITE = ["npx", "jest", "__tests__/terceros_ficha_pestanas.test.tsx", "--silent"]

MUTANTES = [
    ("M-TERC-01", DOM, "17bd el pie de Guardar sale en todas las pestañas",
     "  return pestana === 'GENERAL' && !hayCandidatos;", "  return !hayCandidatos;"),
    ("M-TERC-02", DOM, "17bd un tercero nuevo tiene selector de pestañas",
     "  return !esNuevo;", "  return true;"),
    ("M-TERC-03", DOM, "17bd un tercero nuevo puede quedar en otra pestaña",
     "  return esNuevo ? 'GENERAL' : pestana;", "  return pestana;"),
    ("M-TERC-04", DOM, "17bd el punto ambar sale tambien con cambios en General (siempre que haya cambios)",
     "export function mostrarPuntoGeneral(hayCambios: boolean, pestana: PestanaTercero): boolean {\n  return hayCambios && pestana !== 'GENERAL';",
     "export function mostrarPuntoGeneral(hayCambios: boolean, pestana: PestanaTercero): boolean {\n  return hayCambios || pestana === 'GENERAL';"),
    ("M-TERC-05", DOM, "17bd la nota «Ir a General» sale sin cambios",
     "export function mostrarNotaSinGuardar(hayCambios: boolean, pestana: PestanaTercero): boolean {\n  return hayCambios && pestana !== 'GENERAL';",
     "export function mostrarNotaSinGuardar(hayCambios: boolean, pestana: PestanaTercero): boolean {\n  return pestana !== 'GENERAL';"),
    ("M-TERC-06", PANT, "17bd la ficha de clasificaciones no se carga al abrir la pestaña",
     "    if (v === 'CLASIFICACIONES') setClasifAbierta(true);", "    if (v === 'CLASIFICACIONES') setClasifAbierta(false);"),
    ("M-TERC-07", PANT, "17bd un VERSION_DESFASADA de Guardar no relee la ficha de clasificaciones",
     "    if (clasifAbierta && base) void clasif.recargar(); ", "    if (false && clasifAbierta && base) void clasif.recargar(); "),
    ("M-TERC-08", PANT, "17bd Guardar de General sale mientras se escribe una clasificacion",
     "    if (ocupado || clasif.escribiendo || !nombre) return;", "    if (ocupado || !nombre) return;"),
    ("M-TERC-09", PANT, "17bd la hoja de clasificaciones se cierra aunque el alta no se confirme",
     "void clasif.anadir(ids).then((ok) => { if (ok) setHojaClasif(false); })", "void clasif.anadir(ids).then(() => { setHojaClasif(false); })"),
    ("M-TERC-10", PANT, "17bd las pestañas no se muestran con el punto ambar",
     "            punto={puntoGeneral} />", "            punto={false} />"),
    ("M-TERC-11", PANT, "17bd sin la nota de cambios sin guardar en las demás pestañas",
     "          {mostrarNotaSinGuardar(salida.hay, pest) ? (", "          {false ? ("),
    ("M-TERC-12", PANT, "17bd al volver de «Registros de» se reabre en General",
     "abrirEditar(t, null, 'REGISTROS')", "abrirEditar(t, null, 'GENERAL')"),
    ("M-TERC-13", HOOK, "17bd tras escribir NO se relee la lista de terceros (Guardar usaria la version vieja: VERSION_DESFASADA)",
     "  const refrescar = async () => { await Promise.all([cargarFicha(), p.onTerceroCambiado()]); };",
     "  const refrescar = async () => { await cargarFicha(); };"),
    ("M-TERC-14", HOOK, "17bd el alta manda una version fija en lugar del row_version real del tercero",
     "row_version_esperada: f.tercero.row_version, anadir: ids }", "row_version_esperada: 1, anadir: ids }"),
    ("M-TERC-15", HOOK, "17bd VERSION_DESFASADA al añadir no relee la ficha",
     "if (r.codigo === 'VERSION_DESFASADA' || r.codigo === 'CLASIFICACION_PRINCIPAL_NO_ELEGIBLE') await refrescar();",
     "if (r.codigo === 'CLASIFICACION_PRINCIPAL_NO_ELEGIBLE') await refrescar();"),
    ("M-TERC-16", HOOK, "17bd ★ principal: tocar la principal envia una orden",
     "if (!x || id === actual || !elegibleComoPrincipal(x)) return;", "if (!x || !elegibleComoPrincipal(x)) return;"),
    ("M-TERC-17", COMUN, "17bd el selector de pestañas deja de ser unaLinea (17av)",
     'etiquetaGrupo={p.etiquetaGrupo} unaLinea pestanas', 'etiquetaGrupo={p.etiquetaGrupo} pestanas'),
    ("M-TERC-18", HOOK, "17bd el cambio de ★ no manda el id de la principal",
     "anadir: [], principal: id }", "anadir: [] }"),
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
