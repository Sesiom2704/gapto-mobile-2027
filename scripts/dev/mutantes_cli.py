# ============================================================
# GAPTO MOBILE 2027
# Fichero: mutantes_cli.py
# Ruta: scripts/dev/mutantes_cli.py
# Descripcion: Mutantes de las guardas del cliente de 1221 CLI (decisiones 17aa y 17as «Te deben y debes» como menu; 17w y 17at
#   «Cuentas» como pantalla y ficha de cuenta). Cada mutante aplica un cambio de texto EXACTO (una sola aparicion), ejecuta la suite
#   discriminante (mobile/__tests__/cli_17aa_dominio.test.ts, cli_17aa_pantallas.test.tsx, cli_17w_dominio.test.ts,
#   cli_17w_pantallas.test.tsx y cli_17aa_flag.test.tsx) y exige que FALLE POR UNA ASERCION (MUERTO): una suite que no compila o no arranca no cuenta como
#   muerte (estado NO_DISCRIMINA). Despues restaura y verifica el SHA-256 del original. Antes de mutar escribe un journal (fichero,
#   SHA original y contenido en base64) en la carpeta de evidencia; si al arrancar encuentra un journal sin cerrar, restaura y aborta.
#   Solo toca ficheros del repositorio de trabajo; nada de bases ni red. Se lanza UNO A UNO y nunca solapado con otra suite en el mismo arbol.
# Uso: python scripts/dev/mutantes_cli.py --evidencia <carpeta> [--solo M-CLI-01,M-CLI-02]
# Version: 0.1.0 (F06 1221 CLI · decisiones 17aa, 17as, 17w y 17at, regla 17ao)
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
MOB = RAIZ / "mobile"
TD = MOB / "src" / "domain" / "te_deben_vista.ts"
CV = MOB / "src" / "domain" / "cuentas_vista.ts"
TDS = MOB / "src" / "screens" / "TeDebenScreens.tsx"
CPS = MOB / "src" / "screens" / "CuentasPatScreens.tsx"
PAT = MOB / "src" / "screens" / "PatrimonioScreens.tsx"
PROPS = MOB / "src" / "screens" / "PropiedadesScreen.tsx"
SUITE = ["node", "node_modules/jest/bin/jest.js", "__tests__/cli_17aa_dominio.test.ts", "__tests__/cli_17aa_pantallas.test.tsx",
         "__tests__/cli_17w_dominio.test.ts", "__tests__/cli_17w_pantallas.test.tsx", "__tests__/cli_17aa_flag.test.tsx", "--silent"]

MUTANTES = [
    # ---- 17aa · logica pura
    ("M-CLI-01", TD, "17as P2 el umbral «+90 dias» marca desde 90 (no «mas de 90»)",
     "dias !== null && dias > UMBRAL_ANTIGUO_DIAS;", "dias !== null && dias >= UMBRAL_ANTIGUO_DIAS;"),
    ("M-CLI-02", TD, "17as P2 el umbral deja de ser 90 dias",
     "export const UMBRAL_ANTIGUO_DIAS = 90;", "export const UMBRAL_ANTIGUO_DIAS = 60;"),
    ("M-CLI-03", TD, "una contraparte sin posiciones de ese lado («no aplica») entra en el lado",
     "return !!a && a.estado !== 'NO_APLICA';", "return !!a;"),
    ("M-CLI-04", TD, "el orden por importe es ascendente (no de mayor a menor, 17as P4)",
     "return kb - ka || a.nombre.localeCompare(b.nombre);", "return ka - kb || a.nombre.localeCompare(b.nombre);"),
    ("M-CLI-05", TD, "lo que no tiene importe se ordena al principio en lugar de al final (como 0)",
     "    if (ka === null) return 1;\n", "    if (ka === null) return -1;\n"),
    ("M-CLI-06", TD, "la posicion neta se calcula aunque la lectura no sea exhaustiva",
     "if (!t.exhaustivo) return null;", "if (false) return null;"),
    ("M-CLI-07", TD, "la posicion neta suma un lado PARCIAL como si fuera conocido",
     "if (a.estado !== 'CONOCIDO' || a.importe === null) return null;", "if (a.importe === null) return null;"),
    ("M-CLI-08", TD, "lo indeterminado se lee 0,00 € en lugar de «Sin determinar» (D-REP-09)",
     "return n === null ? TEXTO_SIN_DETERMINAR : formatearEur(n);", "return n === null ? formatearEur('0.00') : formatearEur(n);"),
    ("M-CLI-09", TD, "«Liquidar» se ofrece sin tercero conocido",
     "visible && tieneAccion && !!terceroId && lado === 'TE_DEBEN'", "visible && tieneAccion && lado === 'TE_DEBEN'"),
    ("M-CLI-10", TD, "«Liquidar» se ofrece con el flag del cliente apagado",
     "visible && tieneAccion && !!terceroId", "tieneAccion && !!terceroId"),
    ("M-CLI-11", TD, "«Sin dato» ya no se reconoce (contraparte sin actor)",
     "(c: { actor_id: string | null }): boolean => c.actor_id === null;", "(c: { actor_id: string | null }): boolean => c.actor_id === undefined;"),
    ("M-CLI-12", TD, "la busqueda distingue mayusculas",
     ".toLowerCase().trim();", ".trim();"),
    ("M-CLI-13", TD, "la busqueda distingue tildes",
     "t.normalize('NFD').replace(", "t.replace("),
    ("M-CLI-14", TD, "un derecho de cobro se lee como lo que debes",
     "if (t === 'DERECHO_COBRO') return 'TE_DEBEN';", "if (t === 'DERECHO_COBRO') return 'DEBES';"),
    ("M-CLI-15", TD, "una posicion sin tipo con saldo negativo se lee como lo que te deben",
     "return v.startsWith('-') ? 'DEBES' : 'TE_DEBEN';", "return v.startsWith('-') ? 'TE_DEBEN' : 'DEBES';"),
    ("M-CLI-16", TD, "una fecha de origen mal formada se acepta",
     "return typeof f === 'string' && ISO.test(f) ? f : null;", "return typeof f === 'string' ? f : null;"),
    ("M-CLI-17", TD, "la suma de la posicion neta pierde los centimos (coma flotante / enteros)",
     "suma += cent(a.importe);", "suma += BigInt(Math.trunc(Number(a.importe)));"),
    ("M-CLI-18", TD, "el texto «no salda nada» se pierde de la lectura neta",
     "export const TEXTO_NETO_NO_SALDA = 'Es una lectura: no salda nada.';", "export const TEXTO_NETO_NO_SALDA = 'Es una lectura.';"),
    # ---- 17aa · pantallas
    ("M-CLI-19", TDS, "el orden por defecto del menu pasa a antiguedad",
     "useState<ClaveOrdenContrapartes>('IMPORTE')", "useState<ClaveOrdenContrapartes>('ANTIGUEDAD')"),
    ("M-CLI-20", TDS, "«Liquidar» se ofrece con el flag real apagado",
     "p.saldarVisible ?? botonSaldarVisible()", "p.saldarVisible ?? true"),
    ("M-CLI-21", TDS, "se ofrece ordenar por antiguedad sin ninguna fecha de origen",
     "const ofreceAntiguedad = hayAntiguedad(sinFiltro);", "const ofreceAntiguedad = true;"),
    ("M-CLI-22", TDS, "tocar «Debes» no cambia de lado",
     "onPress={() => setLado(e.lado)}", "onPress={() => undefined}"),
    ("M-CLI-23", TDS, "la posicion neta no dice que no salda nada",
     "<Text style={[tipo.caption, { color: c.textSecondary }]}>{TEXTO_NETO_NO_SALDA}</Text>\n                </View>\n                <Text testID=\"te-deben-neto-texto\"",
     "<Text style={[tipo.caption, { color: c.textSecondary }]}>{''}</Text>\n                </View>\n                <Text testID=\"te-deben-neto-texto\""),
    ("M-CLI-24", PAT, "el Resumen abre la hoja de antes en lugar del menu de «Te deben y debes»",
     "onPress={() => (p.onTeDeben ? p.onTeDeben() : setHoja('TE_DEBEN'))}", "onPress={() => setHoja('TE_DEBEN')}"),
    ("M-CLI-25", PAT, "la ficha de contraparte no recibe la accion de liquidar",
     "baseInicial={base} onAtras={atras} onLiquidar={p.onSaldar} />", "baseInicial={base} onAtras={atras} />"),
    # ---- 17w · logica pura
    ("M-CLI-26", CV, "la nota de una compartida no dice el saldo entero mirando Mi parte",
     "if (base === 'MI_PARTE' && k.estado === 'CONOCIDO' && k.total !== null)", "if (base === 'TOTAL' && k.estado === 'CONOCIDO' && k.total !== null)"),
    ("M-CLI-27", CV, "la tarjeta de credito deja de reconocerse",
     "export const esTarjeta = (k: ComponentePat): boolean => k.estado === 'MAS_ADELANTE';", "export const esTarjeta = (k: ComponentePat): boolean => k.estado === 'DESCONOCIDO';"),
    ("M-CLI-28", CV, "se edita cualquier cuenta con ficha, tambien cerrada o desactivada",
     "!!f && f.estado === 'ACTIVA'", "!!f"),
    ("M-CLI-29", CV, "la ficha de la v1 recupera la pestana Evolucion (exige servidor)",
     "  { valor: 'MAS', etiqueta: 'Más' },\n];", "  { valor: 'EVOLUCION', etiqueta: 'Evolución' },\n  { valor: 'MAS', etiqueta: 'Más' },\n];"),
    ("M-CLI-30", CV, "una cuenta toda tuya muestra fila de Mi parte",
     "miParte: compartida ? cifraComponente(k, 'MI_PARTE') : null,", "miParte: cifraComponente(k, 'MI_PARTE'),"),
    ("M-CLI-31", CV, "la tarjeta se lista entre las cuentas que suman",
     "return { incluidas: incluidas.map(fila(true)), noIncluidas: noIncluidas.map(fila(false)) };",
     "return { incluidas: [...incluidas, ...noIncluidas].map(fila(true)), noIncluidas: [] };"),
    ("M-CLI-32", CV, "una participacion desconocida se dice «Solo tuya»",
     "k.porcentaje_propio === null || k.porcentaje_propio === undefined ? SIN_DATO : 'Solo tuya'", "'Solo tuya'"),
    # ---- 17w · pantallas
    ("M-CLI-33", CPS, "la tarjeta de credito inventa su ficha de saldo (sin Deuda y Disponible «Mas adelante»)",
     "                {r.tarjeta ? (\n                  <Tarjeta testID=\"cuenta-ficha-tarjeta\">", "                {false ? (\n                  <Tarjeta testID=\"cuenta-ficha-tarjeta\">"),
    ("M-CLI-34", CPS, "«Editar nombre y banco» se ofrece sin ficha del servidor",
     "{puedeEditar(fichaOk) ? (", "{true ? ("),
    ("M-CLI-35", CPS, "sin lector de movimientos la pestana se queda cargando sin decir nada",
     "if (!p.cargar) return <EstadoDato testID=\"cuenta-movs-no-disponible\"", "if (false) return <EstadoDato testID=\"cuenta-movs-no-disponible\""),
    ("M-CLI-36", CPS, "«Siguientes» se ofrece siempre, aunque no haya mas movimientos",
     "{datos?.hay_mas ? <BotonTexto testID=\"cuenta-movs-siguientes\"", "{true ? <BotonTexto testID=\"cuenta-movs-siguientes\""),
    ("M-CLI-37", CPS, "la edicion no avisa de que es inmersiva (la barra inferior sigue visible)",
     "p.onInmersiva?.(editando);", "p.onInmersiva?.(false);"),
    ("M-CLI-38", PAT, "el Resumen abre la hoja de antes en lugar de la pantalla de Cuentas",
     "onPress={() => (p.onCuentas ? p.onCuentas() : setHoja('CUENTAS'))}", "onPress={() => setHoja('CUENTAS')}"),
    ("M-CLI-39", PROPS, "Patrimonio no pasa los movimientos de la cuenta a la ficha",
     "cuentas={cuentasCli} movimientos={patrimonioB3.movimientosCuenta ? (id, pagina) => patrimonioB3.movimientosCuenta!(id, pagina) : undefined}",
     "cuentas={cuentasCli} movimientos={undefined}"),
    ("M-CLI-40", PROPS, "Patrimonio no pasa el cliente de cuentas a la ficha",
     "cuentas={cuentasCli} movimientos=", "cuentas={undefined} movimientos="),
    ("M-CLI-41", PROPS, "Patrimonio no avisa de la edicion inmersiva de la cuenta",
     "onSaldar={p.onSaldar} onInmersiva={p.onInmersiva}", "onSaldar={p.onSaldar}"),
    ("M-CLI-42", PAT, "la ficha de cuenta no recibe el aviso de inmersiva",
     "hoy={hoy} id={arriba.id} nombre={arriba.nombre} baseInicial={base} onAtras={atras} onInmersiva={p.onInmersiva} />",
     "hoy={hoy} id={arriba.id} nombre={arriba.nombre} baseInicial={base} onAtras={atras} />"),
]


def sha(p: pathlib.Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--evidencia", required=True)
    ap.add_argument("--solo", default="")
    ap.add_argument("--listar", action="store_true", help="solo comprueba que cada texto aparece una vez (no ejecuta nada)")
    a = ap.parse_args()
    if a.listar:
        mal = 0
        for mid, fichero, _causa, viejo, _nuevo in MUTANTES:
            c = fichero.read_text(encoding="utf-8").count(viejo)
            if c != 1:
                mal += 1
                print(mid, "NO_APLICABLE", c)
        print("anclas ok" if mal == 0 else f"{mal} anclas mal")
        return 0 if mal == 0 else 1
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
            r = subprocess.run(SUITE, cwd=MOB, capture_output=True, text=True, encoding="utf-8", errors="replace", shell=os.name == "nt")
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
