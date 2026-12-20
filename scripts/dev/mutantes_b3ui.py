# ============================================================
# GAPTO MOBILE 2027
# Fichero: mutantes_b3ui.py
# Ruta: scripts/dev/mutantes_b3ui.py
# Descripcion: Mutantes de las guardas de presentacion de B3-UI (pantallas de Patrimonio y Mis deudas; lamina F06-06
#   PAT v0.18; mandato de auditoria y B3-UI v1.0, PARTE 2). Cada mutante aplica un cambio de texto EXACTO (una sola
#   aparicion), ejecuta la suite discriminante (mobile/__tests__/b3ui_pat_dominio.test.ts y b3ui_pat_pantallas.test.tsx)
#   y exige que FALLE POR UNA ASERCION (MUERTO): una suite que no compila o no arranca no cuenta como muerte
#   (estado NO_DISCRIMINA, causa en la salida). Despues restaura y verifica el SHA-256 del original.
#   Antes de mutar escribe un journal (fichero, SHA original y contenido en base64) en la carpeta de evidencia; si al
#   arrancar encuentra un journal sin cerrar, restaura y aborta. Registra por mutante: rc de jest, recuento de tests
#   fallidos, salida completa, causa y restauracion. Solo toca ficheros del repositorio de trabajo; nada de bases ni red.
# Uso: python scripts/dev/mutantes_b3ui.py --evidencia <carpeta> [--solo M-B3UI-01,M-B3UI-02]
# Version: 0.1.0 (F06 TU-F06 B3-UI, rama b3-ui-pat; decision 13g)
# Version: 0.2.0 (F06 S-AUD-1 fase 2 · B3 · O-E4-01; decision 13p-3): M-B3UI-19, la causa de «no exhaustivo» vuelve a
#   decir que son rentas (causa especifica en lugar de generica).
# Version: 0.3.0 (F06 TU-F06 B3-UI · reanclaje sobre el candidato de la Tanda I, mandato a1747c1c…; decision 13p-3):
#   M-B3UI-20, la hoja Te deben muestra un recuento junto a «No están todos» (oraculo D4: sin digitos).
# Version: 0.4.0 (F06 B3-UI diseño tras S-PROX, rama b3-ui-pat-diseno; decision 14t): la suite discriminante suma
#   b3ui_pat_diseno.test.tsx y entran M-B3UI-21..36, uno por guarda nueva: vuelta de gestion a la misma ficha y pestaña
#   (R15), barra con ancho (R7), fila «Qué falta» siempre presente y operativa (R3), deslizar para actualizar (D4), raiz
#   en el Resumen (D1), caminos del inventario (alta, otras propiedades, gestion en Más, acceso sin resumen) y la prueba
#   del sistema de diseño (relleno de FilaNav, FilaCifra, filas de Comparar y de la ficha de deuda). Los 20 anteriores
#   no cambian.
# Version: 0.4.1 (F06 1220 UI2 [F06-33], I6-01 aplicada por 17ao; cambio de arnes N1): M-B3UI-20 reanclado a la linea de PatrimonioScreens.tsx tras 17z
#   (`causa(t.motivos_no_exhaustivo, p.datos.hoy)`); el mutante sigue siendo el mismo (recuento junto a «No están todos»).
# Version: 0.4.2 (F06 1220 PROP, decision 17bf, regla 17ao; cambio de arnes N1): M-B3UI-22 reanclado: `volverDeGestion` ya no lo usa ninguna gestion (Titularidad e Historico son pestañas de la ficha); el mismo invariante R15 (la vuelta de una gestion cae en la misma ficha de Patrimonio, no en la ficha antigua) pasa a la salida de la ficha con pestañas (`onCerrar` de la tarea FICHA). Mismos discriminantes (R15).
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
VISTA = RAIZ / "mobile" / "src" / "domain" / "pat_vista.ts"
PAT = RAIZ / "mobile" / "src" / "components" / "Pat.tsx"
PANT = RAIZ / "mobile" / "src" / "screens" / "PatrimonioScreens.tsx"
DEUD = RAIZ / "mobile" / "src" / "screens" / "DeudasScreens.tsx"
PROPS = RAIZ / "mobile" / "src" / "screens" / "PropiedadesScreen.tsx"
SUITE = ["npx", "jest", "__tests__/b3ui_pat_dominio.test.ts", "__tests__/b3ui_pat_pantallas.test.tsx",
         "__tests__/b3ui_pat_diseno.test.tsx", "--silent"]

MUTANTES = [
    ("M-B3UI-01", VISTA, "G-01 un DESCONOCIDO sin importe se escribe 0,00 €",
     "    return { texto: SIN_DATO, etiqueta: 'sin dato', rotulo: null, causa: c, conocida: false, atenuada: false, numero: null };",
     "    return { texto: formatearEur('0.00'), etiqueta: null, rotulo: null, causa: null, conocida: true, atenuada: false, numero: 0 };"),
    ("M-B3UI-02", VISTA, "G-02 el PARCIAL pierde el rotulo «Subtotal conocido»",
     "etiqueta: 'parcial', rotulo: ROTULO_SUBTOTAL,", "etiqueta: 'parcial', rotulo: null,"),
    ("M-B3UI-03", VISTA, "G-02 el PARCIAL se presenta como conocido (sin etiqueta ni causa)",
     "return { texto: formatearEur(imp), etiqueta: 'parcial', rotulo: ROTULO_SUBTOTAL, causa: c, conocida: false,",
     "return { texto: formatearEur(imp), etiqueta: null, rotulo: ROTULO_SUBTOTAL, causa: null, conocida: true,"),
    ("M-B3UI-04", VISTA, "G-03 MAS_ADELANTE deja de decir «Más adelante»",
     "  if (x.estado === 'MAS_ADELANTE')\n", "  if (x.estado === 'MAS_ADELANTE' && imp === '__nunca__')\n"),
    ("M-B3UI-05", VISTA, "G-04 el componente muestra la parte como total",
     "  return base === 'TOTAL' ? k.total : k.mi_parte;", "  return k.mi_parte;"),
    ("M-B3UI-06", VISTA, "G-04 el flujo muestra la parte como total",
     "s ? cifra(base === 'TOTAL' ? s.total : s.mi_parte)", "s ? cifra(s.mi_parte)"),
    ("M-B3UI-07", VISTA, "G-04 la deuda en Total muestra tu parte",
     "if (base === 'TOTAL') return cifra({ estado: d.deuda.estado, importe: d.deuda.total, motivos: d.deuda.motivos });",
     "if (base === 'TOTAL') return cifra({ estado: d.deuda.estado, importe: d.deuda.mi_parte.importe, motivos: d.deuda.motivos });"),
    ("M-B3UI-08", VISTA, "G-05 la tarjeta se lista entre las cuentas que suman",
     "incluidas: cuentas.filter((k) => k.estado !== 'MAS_ADELANTE').map(fila)", "incluidas: cuentas.map(fila)"),
    ("M-B3UI-09", PANT, "G-05 la hoja de cuentas oculta la tarjeta «no incluida»",
     "      {noIncluidas.length > 0 ? (\n", "      {false ? (\n"),
    ("M-B3UI-10", PAT, "G-06 la serie pierde el rotulo de serie calculada",
     "<Text testID={`${p.testID}-rotulo`} style={[tipo.caption, { color: c.textSecondary }]}>{ROTULO_SERIE}</Text>", "null"),
    ("M-B3UI-11", VISTA, "G-06 un hueco de la serie se dibuja como 0",
     "puntos.map((p) => (p.numero === null ? null : max === 0 ? 0 :", "puntos.map((p) => (p.numero === null ? 0 : max === 0 ? 0 :"),
    ("M-B3UI-12", VISTA, "G-07 lo que no tiene dato se ordena como 0",
     "    if (na === null && nb === null) return nombre(a).localeCompare(nombre(b));\n    if (na === null) return 1;\n    if (nb === null) return -1;\n",
     "    if (na === null || nb === null) return (ascendente ? (na ?? 0) - (nb ?? 0) : (nb ?? 0) - (na ?? 0)) || nombre(a).localeCompare(nombre(b));\n"),
    ("M-B3UI-13", VISTA, "G-08 sin la guarda del denominador 0",
     "  if (den.numero === 0) return", "  if (den.numero === -0.5) return"),
    ("M-B3UI-14", VISTA, "QB1 el selector Mi parte / Total desaparece en lo compartido",
     "  return Number(porcentaje) !== 100;", "  return false;"),
    ("M-B3UI-15", PANT, "QB1 una vivienda 100 % tuya usa Total y esconde una parte desconocida",
     "const baseEf: BasePat = selector ? base : 'MI_PARTE';", "const baseEf: BasePat = selector ? base : 'TOTAL';"),
    ("M-B3UI-16", VISTA, "A4 «Qué falta» pierde lo no incluido",
     "  return [...faltan, ...fuera];", "  return faltan;"),
    ("M-B3UI-17", DEUD, "W-E13 manda siempre la primera cuota por pagar",
     "desde_cuota: desde.numero, cuenta_id: cuenta", "desde_cuota: p.porPagar[0].numero, cuenta_id: cuenta"),
    ("M-B3UI-18", DEUD, "W-E11 no manda la version leida",
     "      intencion_id: intencion, row_version: p.d.mas.row_version,\n", "      intencion_id: intencion, row_version: 1,\n"),
    ("M-B3UI-19", VISTA, "O-E4-01 la causa de «no exhaustivo» revela que son rentas (13p-3: causa generica)",
     "  SALDOS_NO_EXPUESTOS: 'Hay saldos que aún no se muestran.',",
     "  SALDOS_NO_EXPUESTOS: 'Hay saldos de rentas que aún no se muestran.',"),
    # B3-UI reanclaje (13p-3, sobre el candidato de la Tanda I): la pantalla nunca muestra un recuento
    ("M-B3UI-20", PANT, "O-E4-01 la hoja Te deben muestra un recuento junto a «No están todos» (13p-3: sin recuento)",
     "No están todos. {causa(t.motivos_no_exhaustivo, p.datos.hoy)}",
     "No están todos ({t.motivos_no_exhaustivo.length}). {causa(t.motivos_no_exhaustivo, p.datos.hoy)}"),
    # B3-UI diseño tras S-PROX (decision 14t): una por guarda nueva
    ("M-B3UI-21", PROPS, "R15 la gestion no deja la ficha en la pestaña Más (vuelve a Resumen)",
     "pestana: 'MAS' as const } : x)));", "pestana: 'RESUMEN' as const } : x)));"),
    ("M-B3UI-22", PROPS, "R15 la vuelta de una gestion (ficha con pestañas) abre la ficha antigua",
     "onCerrar={() => setTarea(null)}\n          renderContratos", "onCerrar={() => { setTarea(null); setNivel('FICHA'); }}\n          renderContratos"),
    ("M-B3UI-23", PROPS, "R15 la pila de Patrimonio no se conserva al gestionar (vuelve al Resumen)",
     "pila={raiz === 'PAT' ? pilaPat : undefined}", "pila={undefined}"),
    ("M-B3UI-24", PAT, "R7 el contenedor de la barra no se estira (ancho 0)",
     "height: ALTO, alignSelf: 'stretch', justifyContent", "height: ALTO, justifyContent"),
    ("M-B3UI-25", PANT, "R3 la fila «Qué falta» no abre la hoja",
     "titulo=\"Qué falta\" detalle=\"Lo que aún no suma en tu patrimonio y por qué\" onPress={() => setHoja('QUE_FALTA')}",
     "titulo=\"Qué falta\" detalle=\"Lo que aún no suma en tu patrimonio y por qué\" onPress={() => undefined}"),
    ("M-B3UI-26", PANT, "R3 la fila «Qué falta» solo sale con el neto parcial",
     "<FilaNav testID=\"pat-que-falta\" titulo=\"Qué falta\" detalle=\"Lo que aún no suma en tu patrimonio y por qué\" onPress={() => setHoja('QUE_FALTA')} ultima />",
     "{b.neto.estado !== 'CONOCIDO' ? <FilaNav testID=\"pat-que-falta\" titulo=\"Qué falta\" detalle=\"Lo que aún no suma en tu patrimonio y por qué\" onPress={() => setHoja('QUE_FALTA')} ultima /> : null}"),
    ("M-B3UI-27", PANT, "D4 deslizar no relee el resumen",
     "    setRefrescando(true);\n    const r = await pat.resumen(periodo.desde, periodo.hastaExclusiva);\n    setCarga(r.tipo === 'OK' ? { fase: 'OK', datos: r.datos } : { fase: 'ERROR', mensaje: r.mensaje });\n    setRefrescando(false);",
     "    setRefrescando(true);\n    setRefrescando(false);"),
    ("M-B3UI-28", PANT, "D4 deslizar sin indicador de carga",
     "    setRefrescando(true);\n",
     "    setRefrescando(false);\n"),
    ("M-B3UI-29", PROPS, "D1 la pestaña abre la lista antigua",
     "p.inicio === 'LISTA' ? 'LISTA' : 'PAT'", "p.inicio === 'PAT' ? 'PAT' : 'LISTA'"),
    ("M-B3UI-30", PROPS, "D2 sin «+ Nueva propiedad» en Mis viviendas (se pierde el alta)",
     "onNuevaPropiedad={raiz === 'PAT' ? () => setTarea({ t: 'ALTA' }) : undefined}", "onNuevaPropiedad={undefined}"),
    ("M-B3UI-31", PROPS, "D2 sin «Otras propiedades» (se pierden las que no tienen analisis)",
     "otrasPropiedades={raiz === 'PAT' && lista.fase === 'OK'", "otrasPropiedades={raiz === 'LISTA' && lista.fase === 'OK'"),
    ("M-B3UI-32", PROPS, "D2 la pestaña Más no tiene la gestion de la ficha antigua",
     "gestion={raiz === 'PAT' ? gestionDe : undefined}", "gestion={undefined}"),
    ("M-B3UI-33", PANT, "D2 sin resumen no hay camino a Mis viviendas",
     "<FilaNav testID=\"pat-resumen-viviendas\" titulo=\"Mis viviendas\" detalle=\"Tus propiedades y su gestión\" icono=\"home-outline\" onPress={p.onViviendas} ultima />", "null"),
    ("M-B3UI-34", PAT, "D3/D6 FilaNav sin el relleno del sistema",
     "[ef.filaTarjeta, s.filaNav,", "[s.filaNav,"),
    ("M-B3UI-35", PAT, "D3/D6 FilaCifra sin relleno horizontal",
     "paddingVertical: espacio.s, paddingHorizontal: espacio.m },", "paddingVertical: espacio.s },"),
    ("M-B3UI-36", DEUD, "D3/D6 filas de texto de la ficha de deuda sin relleno",
     "gap: espacio.m, minHeight: TACTIL_MIN, paddingHorizontal: espacio.m },\n  filaActividad",
     "gap: espacio.m, minHeight: TACTIL_MIN },\n  filaActividad"),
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
