#!/usr/bin/env python3
# ============================================================
# GAPTO MOBILE 2027
# Fichero: mutantes_prop.py
# Ruta: scripts/dev/mutantes_prop.py
# Descripcion: Arnes de mutacion de la ficha de propiedad con pestañas (F06 1220 PROP, decision 17bf): pie «Guardar» solo en Datos,
#   punto y nota de cambios sin guardar, `row_version` compartida (la ficha toma la version nueva y nunca retrocede; el guardado
#   siguiente la usa y renueva la intencion), «¿Descartar cambios?» solo al salir (Cancelar y atras de Android) y aviso de lo que
#   se pierde al recargar. Texto exacto con UNA aparicion (si no, NO_CLASIFICABLE y para); marcador/journal con el original antes
#   de mutar; restauracion verificada por SHA-256; un mutante solo es MUERTO si falla el test discriminante. Se ejecuta con el arbol
#   quieto (nunca durante un commit). Uso: python scripts/dev/mutantes_prop.py [--comprobar] [ID ...]
# Version: 0.1.0 (F06 1220 PROP · decision 17bf)
# Version: 0.2.0 (F06 1220 INTEG11 · decision 17bf punto 2): MP-13 y MP-14 (pie fijo «Crear» del alta de propiedad nueva); el discriminante incluye __tests__/propiedades.test.tsx (test «alta compartida»).
# ============================================================
from __future__ import annotations

import hashlib
import pathlib
import subprocess
import sys

RAIZ = pathlib.Path(__file__).resolve().parents[2]
MOVIL = RAIZ / "mobile"
DOM = "mobile/src/domain/fichaPropiedad.ts"
PANT = "mobile/src/screens/PropiedadEditarScreen.tsx"
T = "__tests__/propiedad_ficha_pestanas.test.tsx"
T2 = "__tests__/propiedades.test.tsx"
ALTA = "mobile/src/screens/PropiedadAltaScreen.tsx"
MARCADOR = RAIZ / ".mutante_prop_en_curso"

MUTANTES = (
    ("MP-01", "Pie «Guardar» solo en Datos", DOM, "return pestana === 'DATOS' && !hayConflicto;", "return !hayConflicto;", ("selector: rol tablist", "pura")),
    ("MP-02", "Punto ambar solo con cambios y fuera de Datos", DOM, "return hayCambios && pestana !== 'DATOS';\n}\n\n/** Nota", "return pestana !== 'DATOS';\n}\n\n/** Nota", ("cambios sin guardar de Datos", "pura")),
    ("MP-03", "La ficha nunca retrocede de version", DOM, "return nueva.row_version >= actual.row_version ? nueva : actual;", "return nueva;", ("pura",)),
    ("MP-04", "Tras un guardado parcial se toma la vista nueva (version para el Guardar de Datos)", PANT, "    setVista((v) => vistaMasReciente(v, nueva));\n    p.onActualizada?.(nueva);", "    p.onActualizada?.(nueva);", ("VERSION_DESFASADA: tras guardar",)),
    ("MP-05", "Guardar Datos renueva la intencion", PANT, "      id.current = p.nuevoId();\n      return setAviso({ tipo: 'OK'", "      return setAviso({ tipo: 'OK'", ("VERSION_DESFASADA: tras guardar",)),
    ("MP-06", "Tras guardar Datos el formulario se rebasa a lo guardado", PANT, "      tomarVista(r.datos.propiedad);\n      setF(formDatosDe(r.datos.propiedad));", "      tomarVista(r.datos.propiedad);", ("tras guardar Datos ya no hay",)),
    ("MP-07", "Salir con cambios pregunta (Cancelar)", PANT, "const cerrar = () => salida.salir(() => p.onCerrar(huboCambio.current));", "const cerrar = () => p.onCerrar(huboCambio.current);", ("«¿Descartar cambios?» solo al salir", "atrás de Android con cambios")),
    ("MP-08", "Atras de Android pasa por la misma salida", PANT, "      cerrarRef.current();\n      return true;", "      p.onCerrar(null);\n      return true;", ("atrás de Android con cambios",)),
    ("MP-09", "Recargar tras conflicto avisa de lo que se pierde", PANT, "aviso={hay ? TEXTO_RECARGAR_PIERDE_DATOS : undefined}", "aviso={undefined}", ("VERSION_DESFASADA real",)),
    ("MP-10", "Recargar tras conflicto descarta Datos (versión del servidor)", PANT, "    if (reiniciarDatos) {\n      setF(formDatosDe(r.datos.propiedad));", "    if (false) {\n      setF(formDatosDe(r.datos.propiedad));", ("VERSION_DESFASADA real",)),
    ("MP-11", "Una propiedad nueva no tiene selector", DOM, "return !esNueva;", "return true;", ("pura",)),
    ("MP-12", "Sin «Guardar» en la cabecera", PANT, '<CabeceraTarea titulo={vista.nombre} testIDCancelar="prop-editar-cancelar" onCancelar={cerrar} />', '<CabeceraTarea titulo={vista.nombre} testIDCancelar="prop-editar-cancelar" onCancelar={cerrar} derecha={<Text testID="prop-editar-guardar-cab">Guardar</Text>} />', ("selector: rol tablist",)),
    ("MP-13", "El boton final del alta de propiedad nueva dice «Crear» (17bf punto 2)", ALTA, "tituloAvance(null, 'Crear')", "tituloAvance(null, 'Guardar')", ("alta compartida",)),
    ("MP-14", "El alta de propiedad nueva tiene pie fijo (17bf punto 2)", ALTA, '<PieFijo testID="prop-alta-pie" onLayout={pie.onLayout}>', '<PieFijo testID="prop-alta-pie-x" onLayout={pie.onLayout}>', ("alta compartida",)),
)


def _sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def _jest(patrones: tuple[str, ...]) -> int:
    patron = "|".join(p.replace("(", "\\(").replace(")", "\\)").replace("+", "\\+").replace(".", "\\.") for p in patrones)
    jest = str(MOVIL / "node_modules" / "jest" / "bin" / "jest.js")
    r = subprocess.run(["node", jest, T, T2, "-t", patron], cwd=MOVIL, capture_output=True, text=True, encoding="utf-8")
    return r.returncode


def main() -> int:
    args = sys.argv[1:]
    comprobar = "--comprobar" in args
    ids = [a for a in args if not a.startswith("--")]
    if MARCADOR.exists():
        original = MARCADOR.read_text(encoding="utf-8").split("\n", 2)
        fich, sha, contenido = pathlib.Path(RAIZ / original[0]), original[1], original[2]
        fich.write_bytes(contenido.encode("utf-8"))
        print(f"RESTAURADO tras una ejecucion interrumpida: {original[0]} (sha {_sha(fich.read_bytes())[:12]}, esperado {sha[:12]}). Aborto.")
        MARCADOR.unlink()
        return 2
    lista = [m for m in MUTANTES if not ids or m[0] in ids]
    for ident, _inv, fichero, viejo, _nuevo, _t in lista:
        n = (RAIZ / fichero).read_text(encoding="utf-8").count(viejo)
        if n != 1:
            print(f"NO_CLASIFICABLE {ident}: {n} apariciones")
            return 3
    if comprobar:
        print(f"PATRONES OK: {len(lista)} mutantes con una sola aparicion")
        return 0
    if _jest(("selector", "cambios sin guardar", "VERSION_DESFASADA", "Descartar", "atrás de Android", "tras guardar Datos", "pura", "propiedad nueva", "alta compartida")) != 0:
        print("PREFLIGHT KO: los discriminantes no pasan sin mutar")
        return 4
    vivos = []
    for ident, inv, fichero, viejo, nuevo, tests in lista:
        ruta = RAIZ / fichero
        orig = ruta.read_bytes()
        MARCADOR.write_text(f"{fichero}\n{_sha(orig)}\n{orig.decode('utf-8')}", encoding="utf-8")
        try:
            ruta.write_bytes(orig.decode("utf-8").replace(viejo, nuevo, 1).encode("utf-8"))
            rc = _jest(tests)
        finally:
            ruta.write_bytes(orig)
            assert _sha(ruta.read_bytes()) == _sha(orig), "restauracion no verificada"
            MARCADOR.unlink()
        estado = "MUERTO" if rc != 0 else "VIVO"
        if rc == 0:
            vivos.append(ident)
        print(f"{ident} {estado} · {inv}", flush=True)
    print(f"RESULTADO: {len(lista) - len(vivos)}/{len(lista)} muertos" + (f" · VIVOS: {vivos}" if vivos else ""))
    return 0 if not vivos else 1


if __name__ == "__main__":
    sys.exit(main())
