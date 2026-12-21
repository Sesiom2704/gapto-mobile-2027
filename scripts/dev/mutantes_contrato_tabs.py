# ============================================================
# GAPTO MOBILE 2027
# Fichero: mutantes_contrato_tabs.py
# Ruta: scripts/dev/mutantes_contrato_tabs.py
# Descripcion: Mutantes del detalle del contrato con pestañas Resumen · Personas · Condiciones · Fianza y pie fijo segun el estado (decision 17bl; lamina 17bi v0.1). Cada mutante
#   aplica un cambio de texto EXACTO (una sola aparicion), ejecuta la suite discriminante (mobile/__tests__/contrato_pestanas_1221.test.tsx) y exige que FALLE POR UNA ASERCION
#   (MUERTO): una suite que no compila o no arranca no cuenta como muerte (NO_DISCRIMINA). Despues restaura y verifica el SHA-256 del original. Antes de mutar escribe un journal
#   (fichero, SHA original y contenido en base64) en la carpeta de evidencia; si al arrancar encuentra un journal sin cerrar, restaura y aborta.
#   Guardas: regla del pie por estado (borrador, abierto, terminado, renta registrada), cambio de inquilino solo en habitaciones, «Terminar» critico, nunca «Guardar», pestaña
#   por defecto, pestaña recordada al volver de Tercero y reiniciada al volver a la lista, resumen de la fianza (solo lectura) y su acceso «Abrir la fianza».
#   Solo toca ficheros del repositorio de trabajo; nada de bases ni red.
# Uso: python -X utf8 -I scripts/dev/mutantes_contrato_tabs.py --evidencia <carpeta> [--solo M-CTB-01,M-CTB-02]
# Version: 0.1.0 (F06 1221 UI-1221B T3 · decision 17bl)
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
DOM = RAIZ / "mobile" / "src" / "domain" / "contrato_pestanas.ts"
SCR = RAIZ / "mobile" / "src" / "screens" / "ContratosScreen.tsx"
SUITE = ["npx", "jest", "__tests__/contrato_pestanas_1221.test.tsx", "--silent", "--ci"]

MUTANTES = [
    ("M-CTB-01", DOM, "17bl el borrador no lleva pie", "  if (ct.estado_documental === 'BORRADOR') return { tipo: 'BORRADOR' };", "  if (ct.estado_documental === 'BORRADOR') return null;"),
    ("M-CTB-02", DOM, "17bl con la renta registrada el pie sigue ofreciendo acciones",
     "if (esAbierto(ct) && !(conRentas && ct.renta_registrada)) {", "if (esAbierto(ct)) {"),
    ("M-CTB-03", DOM, "17bl cambio de inquilino tambien en vivienda completa",
     "conSucesor: ct.tipo === 'HABITACION' && hayOnSucesor,", "conSucesor: hayOnSucesor,"),
    ("M-CTB-04", DOM, "17bl un contrato terminado conserva el pie",
     "ct.estado_documental === 'FORMALIZADO' && ct.fecha_fin_real === null;", "ct.estado_documental === 'FORMALIZADO';"),
    ("M-CTB-05", DOM, "17bl falta la pestaña Fianza", "  { valor: 'FIANZA', etiqueta: 'Fianza' },\n", ""),
    ("M-CTB-06", DOM, "17bl «Recibida · sin depositar» con otro texto",
     "estado: 'Recibida · sin depositar'", "estado: 'Depositada'"),
    ("M-CTB-07", DOM, "17bl el resumen de personas no dice «principal»",
     "(inq.principal ? 'inquilino principal' : 'inquilino')", "'inquilino'"),
    ("M-CTB-08", DOM, "17bl la fianza ausente se resume como recibida",
     "case 'AUSENCIA_LEGITIMA': return { estado: 'Sin fianza'", "case 'AUSENCIA_LEGITIMA': return { estado: 'Recibida · sin depositar'"),
    ("M-CTB-09", SCR, "17bl la pestaña por defecto no es Resumen",
     "useState<PestanaContrato>('RESUMEN');\n  const pest", "useState<PestanaContrato>('PERSONAS');\n  const pest"),
    ("M-CTB-10", SCR, "17bl elegir una accion de «Más» no cierra la hoja",
     "const desdeMas = (accion: () => void) => { setMasAbierto(false); accion(); };", "const desdeMas = (accion: () => void) => { accion(); };"),
    ("M-CTB-11", SCR, "17bl al volver a la lista se conserva la pestaña del contrato anterior",
     "setRefresco((n) => n + 1); setPestanaContrato(null); ir({ t: 'LISTA' });", "setRefresco((n) => n + 1); ir({ t: 'LISTA' });"),
    ("M-CTB-12", SCR, "17bl el pie de un contrato abierto dice «Guardar»",
     "<BotonPrimario testID=\"contrato-prorrogar-abrir\" titulo=\"Prorrogar\"", "<BotonPrimario testID=\"contrato-prorrogar-abrir\" titulo=\"Guardar\""),
    ("M-CTB-13", SCR, "17bl la nota «no se editan aquí» sale tambien sin pie",
     "{piePrevisto ? <Text testID=\"contrato-sin-editar\"", "{true ? <Text testID=\"contrato-sin-editar\""),
    ("M-CTB-14", SCR, "17bl «Terminar contrato» deja de ser critico",
     "titulo=\"Terminar contrato\" critico onPress={() => desdeMas", "titulo=\"Terminar contrato\" onPress={() => desdeMas"),
    ("M-CTB-15", SCR, "17bl la pestaña Fianza no ofrece «Abrir la fianza»",
     "            {p.onFianza ? (\n              <FilaLista testID=\"contrato-fianza\" titulo=\"Abrir la fianza\"", "            {false ? (\n              <FilaLista testID=\"contrato-fianza\" titulo=\"Abrir la fianza\""),
    ("M-CTB-16", SCR, "17bl «Más» no ofrece el cambio de inquilino en habitaciones",
     "{piePrevisto.conSucesor ? (", "{false ? ("),
    ("M-CTB-17", SCR, "17bl el resumen de fianza no se lee (el efecto nunca consulta la ficha)",
     "if (!p.clienteFianza || !idFz) return;", "if (true) return;"),
    ("M-CTB-18", SCR, "17bl el flujo no guarda la pestaña elegida",
     "onPestana={(v) => setPestanaContrato({ id, v })}", "onPestana={(v) => setPestanaContrato(null)}"),
    ("M-CTB-19", SCR, "17bl el flujo no pasa el cliente de fianza unico al detalle (no hay resumen)",
     "setPestanaContrato({ id, v })} clienteFianza={fianza}", "setPestanaContrato({ id, v })}"),
    ("M-CTB-20", SCR, "17bl el pie del borrador no ofrece cancelar",
     "<BotonSecundario testID=\"contrato-cancelar-borrador-abrir\" titulo=\"Cancelar borrador\" critico onPress={() => { setMotivo(''); setTarea('CANCELAR'); }} />\n            </View>\n          ) : (", "<></>\n            </View>\n          ) : ("),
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
