# ============================================================
# GAPTO MOBILE 2027
# Fichero: mutantes_t6_8b.py
# Ruta: scripts/dev/mutantes_t6_8b.py
# Descripcion: Mutantes del punto 8b de la cola del 27-11 (pruebas del iPhone del 27-11). Cada mutante aplica un cambio de
#   texto EXACTO, ejecuta SU suite discriminante y exige que FALLE (MUERTO); despues restaura y verifica el SHA-256 del
#   original. Una guarda nueva = un mutante:
#     M-8B-01: «Filtros» vuelve a la linea 1, fuera del buscador (prueba 9).
#     M-8B-02: cerrar la hoja de filtros sin aplicar SI aplica el borrador (prueba 11).
#     M-8B-03: la hoja con `onCerrar` no pinta la «✕».            M-8B-04: ... ni el area de «tocar fuera».
#     M-8B-05..16: cada pantalla de creacion sale sin preguntar (sin `salida.salir`): alta de propiedad, compra, gasto
#       de la compra, reforma o mejora, mejora antigua, contrato, servicio, revisar valor, nuevo reparto, entre cuentas,
#       devolucion y registro desde la prevision.
#     M-8B-17..19: los datos que propone la app (reparto de la reforma, cuentas de la prevision y atribucion de la
#       devolucion) cuentan como cambio aunque el usuario no haya tocado nada.
#   Journal antes de mutar, restauracion y SHA como en mutantes_t6_7g.py. Sin bases ni red.
# Uso: python scripts/dev/mutantes_t6_8b.py --evidencia <carpeta>
# Version: 0.1.0 (F06 T6 · cola del 27-11, 8b)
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
M = RAIZ / "mobile"
C = M / "src" / "components"
S = M / "src" / "screens"


def suite(fichero: str, filtro: str | None = "8b") -> list[str]:
    return ["npx", "jest", f"__tests__/{fichero}", "--silent"] + (["-t", filtro] if filtro else [])


F8B = suite("t6_8b_filtros.test.tsx", None)
MUTANTES = [
    ("M-8B-01", C / "BuscadorPeriodo.tsx", "{p.filtros && !buscando && p.conBuscador === false ? (", "{p.filtros && !buscando ? (",
     "Filtros vuelve a la linea 1", F8B),
    ("M-8B-02", S / "ActividadScreen.tsx", "  const cancelarFiltros = () => {\n    setBorrador(filtros);", "  const cancelarFiltros = () => {\n    setFiltros(borrador);",
     "salir sin aplicar aplica el borrador", F8B),
    ("M-8B-03", C / "HojasCategoria.tsx", "{p.onCerrar ? (\n            <View style={s.cabecera}>", "{false ? (\n            <View style={s.cabecera}>",
     "sin la X de cerrar", F8B),
    ("M-8B-04", C / "HojasCategoria.tsx", "{p.onCerrar ? (\n          <Pressable testID={`${p.testID}-fuera`}", "{false ? (\n          <Pressable testID={`${p.testID}-fuera`}",
     "sin tocar fuera", F8B),
    ("M-8B-05", S / "PropiedadAltaScreen.tsx", 'testIDCancelar="prop-alta-cancelar" onCancelar={() => salida.salir(() => p.onCerrar(null))}',
     'testIDCancelar="prop-alta-cancelar" onCancelar={() => p.onCerrar(null)}', "alta de propiedad sin preguntar", suite("inicio_titularidad.test.tsx")),
    ("M-8B-06", S / "CompraScreen.tsx", 'testIDCancelar="compra-cancelar" onCancelar={() => salida.salir(() => p.onCerrar(null))}',
     'testIDCancelar="compra-cancelar" onCancelar={() => p.onCerrar(null)}', "compra sin preguntar", suite("compra.test.tsx", "8b: compra")),
    ("M-8B-07", S / "CompraScreen.tsx", "onCancelar={() => salidaGasto.salir(() => p.onCerrar(null))}", "onCancelar={() => p.onCerrar(null)}",
     "gasto de la compra sin preguntar", suite("compra.test.tsx", "8b: el gasto")),
    ("M-8B-08", S / "GastoPropiedadScreen.tsx", 'testIDCancelar="gprop-cancelar" onCancelar={() => salida.salir(() => p.onCerrar(false))}',
     'testIDCancelar="gprop-cancelar" onCancelar={() => p.onCerrar(false)}', "reforma sin preguntar", suite("gasto_propiedad.test.tsx", "8b: reforma")),
    ("M-8B-09", S / "GastoPropiedadScreen.tsx", 'testIDCancelar="mh-cancelar" onCancelar={() => salida.salir(() => p.onCerrar(false))}',
     'testIDCancelar="mh-cancelar" onCancelar={() => p.onCerrar(false)}', "mejora antigua sin preguntar", suite("gasto_propiedad.test.tsx", "8b: mejora")),
    ("M-8B-10", S / "ContratoAltaScreen.tsx", "    salida.salir(() => p.onCerrar(null));\n", "    p.onCerrar(null);\n",
     "contrato sin preguntar", suite("contratos_alta.test.tsx", "cancelar en el primer paso")),
    ("M-8B-11", S / "ServiciosScreens.tsx", "onCancelar={() => salida.salir(descartarAlta)}", "onCancelar={volver}",
     "servicio sin preguntar", suite("contratos_servicios.test.tsx")),
    ("M-8B-12", S / "PropiedadValorScreen.tsx", 'testIDCancelar="prop-val-cancelar" onCancelar={() => salida.salir(() => p.onCerrar(null))}',
     'testIDCancelar="prop-val-cancelar" onCancelar={() => p.onCerrar(null)}', "revisar valor sin preguntar", suite("propiedades.test.tsx", "8b: «Revisar valor»")),
    ("M-8B-13", S / "PropiedadTitularidadScreen.tsx", 'testIDCancelar="prop-tit-nuevo-cancelar" onCancelar={() => salida.salir(() => p.onCerrar(null))}',
     'testIDCancelar="prop-tit-nuevo-cancelar" onCancelar={() => p.onCerrar(null)}', "nuevo reparto sin preguntar", suite("propiedades.test.tsx", "8b: «Nuevo reparto»")),
    ("M-8B-14", S / "TransferenciaScreen.tsx", 'onPress={() => salida.salir(() => p.onCerrar(false))} />', 'onPress={() => p.onCerrar(false)} />',
     "entre cuentas sin preguntar", suite("registro_tipo.test.tsx")),
    ("M-8B-15", S / "DevolucionScreen.tsx", 'onPress={() => salida.salir(() => p.onCerrar(false))} />)}', 'onPress={() => p.onCerrar(false)} />)}',
     "devolucion sin preguntar", suite("devolucion.test.tsx")),
    ("M-8B-16", S / "PrevisionRegistroScreen.tsx", "const cancelar = () => salida.salir(() => p.onCerrar(fase === 'CONFIRMADO'));",
     "const cancelar = () => p.onCerrar(fase === 'CONFIRMADO');", "prevision sin preguntar", suite("cat_viv.test.tsx")),
    ("M-8B-17", S / "GastoPropiedadScreen.tsx", "reparto: b.repartoTocado ? b.reparto : null, deuda: b.deudaTocada ? b.deuda : null, repartoTocado: undefined, deudaTocada: undefined",
     "reparto: b.reparto, deuda: b.deuda", "el reparto propuesto cuenta como cambio", suite("gasto_propiedad.test.tsx", "8b: reforma o mejora sin datos")),
    ("M-8B-18", S / "PrevisionRegistroScreen.tsx", "{ importeTexto, fechaOtra, fechaOtraTexto, presupuestable, conCategoria, marcar, selProp }",
     "{ importeTexto, fechaOtra, fechaOtraTexto, presupuestable, conCategoria, marcar, selProp, cuentaId, destinoId }",
     "las cuentas propuestas cuentan como cambio", suite("cat_viv.test.tsx")),
    ("M-8B-19", S / "DevolucionScreen.tsx", "{ importeTexto, fecha, otraFecha, abono, cuentaOtra, nota }",
     "{ importeTexto, fecha, otraFecha, abono, cuentaOtra, nota, atribucion }", "la atribucion propuesta cuenta como cambio", suite("devolucion.test.tsx")),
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
    for mid, fichero, viejo, nuevo, causa, orden in MUTANTES:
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
            r = subprocess.run(orden, cwd=M, capture_output=True, text=True, encoding="utf-8", errors="replace", shell=os.name == "nt")
            (ev / f"{mid}_salida.txt").write_text(r.stdout + r.stderr, encoding="utf-8")
            estado = "MUERTO" if r.returncode != 0 else "VIVO"
            resultados.append({"mutante": mid, "fichero": str(fichero.relative_to(RAIZ)), "causa": causa, "suite": " ".join(orden[2:]),
                               "rc": r.returncode, "estado": estado, "duracion_s": round(time.time() - t0, 1)})
        finally:
            fichero.write_bytes(original)
            restaurado = sha(fichero) == hashlib.sha256(original).hexdigest()
            resultados[-1]["restaurado_sha_ok"] = restaurado
            journal.unlink()
            if not restaurado:
                print(f"ERROR: {fichero} no se restauro bien")
                return 3
        print(mid, resultados[-1]["estado"], f"{resultados[-1]['duracion_s']} s", flush=True)
    (ev / "resultado_mutantes.json").write_text(json.dumps(resultados, indent=1, ensure_ascii=False), encoding="utf-8")
    return 0 if all(x["estado"] == "MUERTO" for x in resultados) else 1


if __name__ == "__main__":
    sys.exit(main())
