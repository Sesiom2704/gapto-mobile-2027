# ============================================================
# GAPTO MOBILE 2027
# Fichero: mutantes_ajustes_cuentas.py
# Ruta: scripts/dev/mutantes_ajustes_cuentas.py
# Descripcion: Mutantes de la entrada «alta de cuentas y ficha de cuenta con pestañas» SOLO desde Ajustes (decision 17bl). Cada mutante aplica un cambio de texto EXACTO
#   (una sola aparicion), ejecuta la suite discriminante (mobile/__tests__/cuentas_ajustes_1221.test.tsx) y exige que FALLE POR UNA ASERCION (MUERTO): una suite que no compila
#   o no arranca no cuenta como muerte (NO_DISCRIMINA). Despues restaura y verifica el SHA-256 del original. Antes de mutar escribe un journal (fichero, SHA original y
#   contenido en base64) en la carpeta de evidencia; si al arrancar encuentra un journal sin cerrar, restaura y aborta.
#   Guardas: App no pasa `altaCuentas` a Ajustes › Cuentas; la lista del registro (PanelCuentas) tampoco lo recibe; el interruptor `cuentas_ux4` apagado oculta «+ Nueva cuenta»
#   y sustituye «Editar» por una nota; el formulario oculta la barra inferior; el cliente de cuentas de App sale de la prop en pruebas.
#   Solo toca ficheros del repositorio de trabajo; nada de bases ni red.
# Uso: python -X utf8 -I scripts/dev/mutantes_ajustes_cuentas.py --evidencia <carpeta> [--solo M-AJC-01,M-AJC-02]
# Version: 0.1.0 (F06 1221 UI-1221B T2 · decision 17bl)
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
APP = RAIZ / "mobile" / "App.tsx"
CAP = RAIZ / "mobile" / "src" / "screens" / "CuentasCapacidadesScreen.tsx"
FALTA = RAIZ / "mobile" / "src" / "components" / "FaltaCuenta.tsx"
SUITE = ["npx", "jest", "__tests__/cuentas_ajustes_1221.test.tsx", "--silent", "--ci"]

MUTANTES = [
    ("M-AJC-01", APP, "17bl App no pasa `altaCuentas` a Ajustes › Cuentas (la entrada desaparece)",
     " onInmersiva={setInmersivaMas} altaCuentas={altaCuentas} />", " onInmersiva={setInmersivaMas} />"),
    ("M-AJC-02", FALTA, "17bl la lista de cuentas del formulario de registro tambien recibe el alta",
     "onAtras={p.onCerrar} />", "onAtras={p.onCerrar} altaCuentas={{} as any} />"),
    ("M-AJC-03", CAP, "17bl «+ Nueva cuenta» se ofrece aunque el interruptor este apagado",
     "r.tipo === 'OK' ? 'SI' : 'NO'); }, () => { if (vivo) setPuertaAlta('NO'); }", "'SI'); }, () => { if (vivo) setPuertaAlta('SI'); }"),
    ("M-AJC-04", CAP, "17bl «Editar» se ofrece aunque la ficha no responda",
     "setFichaEdicion(f.tipo === 'OK' ? 'SI' : 'NO'), () => setFichaEdicion('NO'))", "setFichaEdicion('SI'), () => setFichaEdicion('SI'))"),
    ("M-AJC-05", CAP, "17bl sin la nota «Crear una cuenta nueva aun no esta disponible»",
     "{p.altaCuentas && puertaAlta === 'NO' ? <Text testID=\"cap-nueva-cuenta-no\"", "{false ? <Text testID=\"cap-nueva-cuenta-no\""),
    ("M-AJC-06", CAP, "17bl sin la nota que sustituye a «Editar»",
     "fichaEdicion === 'NO' ? <Text testID=\"cap-editar-no\"", "false ? <Text testID=\"cap-editar-no\""),
    ("M-AJC-07", CAP, "17bl los formularios de cuenta no ocultan la barra inferior",
     "p.onInmersiva?.(hoja !== null || formCuenta !== null);", "p.onInmersiva?.(hoja !== null);"),
    ("M-AJC-08", APP, "17bl App ignora el cliente de cuentas de la prop (usa siempre el de red)",
     "cuentas: p.cuentasAlta ?? crearClienteCuentas(", "cuentas: crearClienteCuentas("),
    ("M-AJC-09", CAP, "17bl «Editar» no sale en una cuenta activa con la ficha disponible",
     "p.altaCuentas && editableDetalle && fichaEdicion === 'SI' ? <BotonTexto", "p.altaCuentas && fichaEdicion === 'SI' && !editableDetalle ? <BotonTexto"),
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
