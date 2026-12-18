#!/usr/bin/env python3
# ============================================================
# GAPTO MOBILE 2027
# Fichero: f06_catclas_jest.py
# Ruta: scripts/mutantes/f06_catclas_jest.py
# Descripcion: Arnes de mutacion de F06 0912K · CAT-CLAS, CLIENTE (contrato CAT-CLAS v0.1 §3 «al menos uno por
#   mecanismo» y v0.2 B-INT «cada uno muerto por SU caso, nombrado»): U-02 (orden, propagacion de row_version, parada
#   al primer rechazo, INDETERMINADO sin seguir), U-04 (cancelar la confirmacion de ambito), A8 (nada sin confirmar),
#   U-05 (alta y despues C-CAT-VIV), U-11 (nunca repetir el alta al recuperar; version leida; sin reintento solo;
#   recuperacion al abrir), U-10 (invalidacion), U-12 (elegibilidad), B5 (SOLO por defecto), B7 (cadena activa),
#   C3/U-06 (doble pulsacion, reversion solo ante rechazo definitivo, relectura ante INDETERMINADO o version).
#   Motor del arnes de servidor f06_catclas.py (texto exacto con una sola aparicion, journal antes del primer byte,
#   restauracion verificada por SHA-256, preflight verde, veredicto a disco) con Jest en lugar de pytest: el veredicto
#   MUERTO exige que caiga un test discriminante NOMBRADO (salida --json de Jest).
#   Variables opcionales: GAPTO_CATCLAS_JEST_VEREDICTOS (jsonl) y GAPTO_CATCLAS_JEST_SALIDA (carpeta de salidas).
# Uso:
#   python scripts/mutantes/f06_catclas_jest.py              # todos
#   python scripts/mutantes/f06_catclas_jest.py M-CJ-01      # subconjunto
# Version: 0.1.0 (F06 0912K CAT-CLAS, implementacion a riesgo; decision 09w)
# Version: 0.2.0 (F06 0912K2 CAT-CLAS, contrato v0.3 D-02/D-03/D-05): M-CJ-06/07/08 reapuntados a la recuperacion v0.2
#   (M-CJ-07 pasa a ser la regla D-03: una evolucion ajena de la version para, en vez de usar la leida); suite
#   catclas_0912k2.test.tsx anadida; M-CJ-V21-01..11, uno o mas por mecanismo nuevo (persistencia previa, identidad,
#   misma intencion, ausencia confirmada, salidas B/C/D, VERSION_DESFASADA del reenvio sellado, respuesta tardia).
# Version: 0.3.0 (F06 1217i B5-a CAT-CLAS, contrato B5 v0.5 §5): mutantes de cliente de B5-a, M-B5-05/06/07, 10, 11 (y 11b), 18a/18b,
#   19a/19b, 20a/20b/20c y 27 (y 27b), cada uno muerto por SU test nombrado de catclas_b5a.test.tsx. Los mutantes de servidor (M-B5-09, 12..17)
#   y los de identidad (M-B5-01..04, 08, 21..26) son de B5-b o de servidor y NO estan aqui. Sin ejecutar al escribirlo.
#   M-CJ-01 reapuntado a la secuencia de 3 pasos (O-B5-06).
# ============================================================
from __future__ import annotations

import hashlib
import json
import os
import pathlib
import subprocess
import sys
import tempfile
from dataclasses import dataclass

RAIZ = pathlib.Path(__file__).resolve().parents[2]
MOVIL = RAIZ / "mobile"
MARCADOR = RAIZ / ".mutante_f06_catclas_jest_en_curso"

EDI = "mobile/src/domain/edicionSecuencial.ts"
ALTA = "mobile/src/state/altaCategoriaRecuperable.ts"
INV = "mobile/src/state/invalidacionClasificaciones.ts"
CLA = "mobile/src/domain/clasificaciones.ts"
PCL = "mobile/src/screens/ClasificacionesAjustesScreen.tsx"
PCA = "mobile/src/screens/CategoriasAjustesScreen.tsx"
FIC = "mobile/src/screens/TerceroFichaScreen.tsx"
FLU = "mobile/src/state/flujosAltaCategoria.ts"

SUITES = ("__tests__/catclas_0912k.test.tsx", "__tests__/catclas_0912k2.test.tsx", "__tests__/ajustes_edicion.test.tsx", "__tests__/catclas_b5a.test.tsx")


@dataclass(frozen=True)
class Mutante:
    ident: str
    invariante: str
    fichero: str
    viejo: str
    nuevo: str
    discriminantes: tuple[str, ...]   # fragmentos del nombre completo del test (describe + test)


MUTANTES = (
    Mutante("M-CJ-01", "U-02 orden fijo mover → renombrar → ámbito", EDI,
            "export const ORDEN_PASOS: readonly PasoEdicion[] = ['MOVER', 'RENOMBRAR', 'AMBITO'];",
            "export const ORDEN_PASOS: readonly PasoEdicion[] = ['RENOMBRAR', 'MOVER', 'AMBITO'];",
            ("plan: solo lo cambiado y en el orden fijo",)),
    Mutante("M-CJ-02", "U-02 cada orden con el row_version que devolvió la anterior", EDI,
            "      rowVersion = r.rowVersion;\n",
            "\n",
            ("propagación del row_version que devolvió la anterior",
             "mover y renombrar en serie con la versión devuelta; el rechazo del segundo se dice en la hoja")),
    Mutante("M-CJ-03", "U-02 parada al primer rechazo definitivo (A9)", EDI,
            "    return { estado: 'RECHAZADO', hechos, fallido: paso, faltan,",
            "    if (pasos.length < 0) return { estado: 'RECHAZADO', hechos, fallido: paso, faltan,",
            ("parada al primer rechazo definitivo con lo guardado y lo que falta",)),
    Mutante("M-CJ-04", "U-02 INDETERMINADO para y no sigue", EDI,
            "    if (r.tipo === 'INDETERMINADO') return { estado: 'INDETERMINADO',",
            "    if (r.tipo === 'INDETERMINADO') continue;\n    if (pasos.length < 0) return { estado: 'INDETERMINADO',",
            ("INDETERMINADO para y no sigue ni reintenta",)),
    Mutante("M-CJ-05", "U-05 la marca de vivienda SOLO tras el alta confirmada", ALTA,
            "  const r = await cliente.crearCategoria(f.alta);\n",
            "  if (f.vivienda && cliente.viviendaCategoria) await cliente.viviendaCategoria(f.alta.id, { row_version: 1, asociada_vivienda: true });\n"
            "  const r = await cliente.crearCategoria(f.alta);\n",
            ("orden: el alta primero; la marca SOLO con el alta confirmada",
             "con «Sí», el alta primero y la marca después con row_version 1")),
    Mutante("M-CJ-06", "U-11 al recuperar, el alta nunca se repite", ALTA,
            "  const l = await leerPorId(cliente, f.categoriaId);\n",
            "  await cliente.crearCategoria(f.alta);\n  const l = await leerPorId(cliente, f.categoriaId);\n",
            ("al recuperar existe → el alta NUNCA se repite",
             "relee por id, marca con la versión leída y nunca repite el alta",
             "BINT-V21-07 (A/C)")),
    Mutante("M-CJ-07", "D-03 (10i-3) una evolucion ajena de la version para (no se usa la leida)", ALTA,
            "  if (actual !== f.viviendaInicial || n.row_version !== f.rvSellada) {",
            "  if (actual !== f.viviendaInicial) {",
            ("cambiada entre medias con la vivienda en su valor inicial", "ABA: la vivienda sigue en su valor inicial")),
    Mutante("M-CJ-08", "U-11 «no consta»: sin reintento automático", ALTA,
            "    if (f.paso === 'ALTA_ENVIADA') return { estado: 'ALTA_NO_CONSTA', texto: TEXTO_ALTA_NO_CONSTA };   // E",
            "    if (f.paso === 'ALTA_ENVIADA') return enviarAlta(cliente, almacen, f);",
            ("no consta el alta: se informa y NO se reintenta sola",
             "el alta no consta → se dice y SOLO la persona reintenta", "BINT-V21-06 (E)")),
    Mutante("M-CJ-09", "U-10 invalidan OK e INDETERMINADO", INV,
            "  if (tipo === 'OK' || tipo === 'INDETERMINADO') invalidarClasificaciones();",
            "  if (tipo === 'INDETERMINADO') invalidarClasificaciones();",
            ("invalidan OK e INDETERMINADO; un rechazo no", "una orden del árbol con éxito hace releer la ficha montada",
             "una orden OK relee el árbol")),
    Mutante("M-CJ-10", "U-12 principal elegible: activa y con su cadena activa", CLA,
            "  return x.enabled !== false && x.ancestro_inactivo !== true;",
            "  return x.enabled !== false;",
            ("candidatas = asignadas activas con su cadena activa", "tocar la principal o una no elegible")),
    Mutante("M-CJ-11", "B5 SOLO por defecto sin activas dentro", PCL,
            "onPress={() => void desactivar(activas > 0 ? 'RAMA' : 'SOLO_SI_SIN_HIJOS_ACTIVOS')}",
            "onPress={() => void desactivar('RAMA')}",
            ("hoja sin activas dentro → SOLO",)),
    Mutante("M-CJ-12", "B7 reactivar exige la cadena de arriba activa", CLA,
            "  return ancestrosClasificacion(a, id).find((x) => !x.enabled) ?? null;",
            "  return null;",
            ("reactivar con el grupo desactivado",)),
    Mutante("M-CJ-13", "C3 una doble pulsación no envía dos órdenes", FIC,
            "    if (!f || enVuelo.current) return;",
            "    if (!f) return;",
            ("tocar otra activa la hace principal al momento",)),
    Mutante("M-CJ-14", "U-06 la principal optimista se revierte ante un rechazo definitivo", FIC,
            "    setOptimista(null);\n    enVuelo.current = false;",
            "    if (r.tipo === 'OK') setOptimista(null);\n    enVuelo.current = false;",
            ("rechazo definitivo → se revierte la principal optimista",)),
    Mutante("M-CJ-15", "U-06 INDETERMINADO o versión desfasada → relectura", FIC,
            "    else if (r.tipo === 'INDETERMINADO' || r.codigo === 'VERSION_DESFASADA') {\n      await cargar();",
            "    else if (r.tipo === 'INDETERMINADO' || r.codigo === 'VERSION_DESFASADA') {\n      void 0;",
            ("INDETERMINADO o conflicto de versión → se relee la ficha",)),
    Mutante("M-CJ-16", "U-04 cancelar la confirmación de ámbito no lo envía", PCA,
            "      if (!confirmado) { setConfAmbito(null); return { tipo: 'CANCELADO' }; }",
            "      if (!confirmado) { setConfAmbito(null); }",
            ("cerrar la confirmación con ✕ no envía el ámbito",)),
    Mutante("M-CJ-17", "A8 el ámbito no se envía sin confirmar", PCA,
            "      const confirmado = await new Promise<boolean>((resolver) => setConfAmbito({ desde, hacia, efectos, usoCambiado, resolver }));",
            "      const confirmado = true;",
            ("consulta el uso ANTES, lo dice (A8)",)),
    Mutante("M-CJ-18", "U-11 la pantalla recupera el alta a medias al abrirse", PCA,
            "    void flujoPendiente(almacen).then((f) => (f ? recuperarAltaCategoria(p.cliente, almacen).then(avisoAlta) : undefined));",
            "    void almacen;",
            ("U-11 al abrir: alta confirmada y marca pendiente", "U-11 al abrir: el alta no consta")),
    # ---------------------------------------------------------------- 0912K2 · contrato v0.3 (D-05: uno por mecanismo)
    Mutante("M-CJ-V21-01", "D-02 el flujo se guarda ANTES del primer comando", ALTA,
            "  if (!(await guardar(almacen, f))) return { estado: 'NO_ENVIADA', texto: TEXTO_NO_ENVIADA };   // antes del 1.er envío\n"
            "  return enviarAlta(cliente, almacen, f);\n",
            "  const enviado = enviarAlta(cliente, almacen, f);\n  await guardar(almacen, f);\n  return enviado;\n",
            ("ya guardados al enviar CREATE-M", "si no se puede guardar, o no hay identidad")),
    Mutante("M-CJ-V21-02", "D-02 sin identidad de servidor y owner no sale nada", ALTA,
            "  if (!id) return { estado: 'NO_ENVIADA', texto: TEXTO_NO_ENVIADA };\n",
            "",
            ("si no se puede guardar, o no hay identidad",)),
    Mutante("M-CJ-V21-03", "D-02 el reintento es la MISMA intencion (nunca un UUID nuevo)", ALTA,
            "  return enviarAlta(cliente, almacen, f);\n}\n\nexport async function descartarAltaCategoria",
            "  return enviarAlta(cliente, almacen, { ...f, alta: { ...f.alta, id: `${f.alta.id}-2` } });\n}\n\n"
            "export async function descartarAltaCategoria",
            ("BINT-V21-06 (E)", "el alta no consta → se dice y SOLO la persona reintenta")),
    Mutante("M-CJ-V21-04", "D-02 solo el 404 AGREGADO_NO_ENCONTRADO del owner es ausencia confirmada (E frente a F)", ALTA,
            "    if (uso.tipo === 'RECHAZADO' && uso.codigo === 'AGREGADO_NO_ENCONTRADO') return { tipo: 'AUSENTE' };",
            "    if (uso.tipo !== 'OK') return { tipo: 'AUSENTE' };",
            ("F: un 404 sin código de ausencia",)),
    Mutante("M-CJ-V21-05", "D-02 B: vivienda ya en el valor deseado → se termina sin escribir", ALTA,
            "  if (f.vivienda === f.viviendaInicial || actual === f.vivienda) {",
            "  if (f.vivienda === f.viviendaInicial) {",
            ("BINT-V21-08 (B)",)),
    Mutante("M-CJ-V21-06", "D-02 una intencion de otro owner u otro servidor no se restaura ni se envia", ALTA,
            "  if (antes !== f.identidad) return null;",
            "  if (false) return null;",
            ("BINT-V21-10",)),
    Mutante("M-CJ-V21-07", "D-02 D: contenido distinto con la version del alta → STOP", ALTA,
            "  if (n.row_version === RV_ALTA && !mismoContenido(f.alta, n)) {",
            "  if (false) {",
            ("D: existe con la versión del alta y otro contenido",)),
    Mutante("M-CJ-V21-08", "D-03 C: respuesta perdida y nada cambio → el MISMO comando sellado", ALTA,
            "  return marcar(cliente, almacen, f);                                                          // C: el MISMO comando sellado",
            "  return { estado: 'CREADA_SIN_VIVIENDA', categoriaId: f.categoriaId, texto: TEXTO_SIN_VIVIENDA };",
            ("respuesta perdida y nada cambió", "BINT-V21-07 (A/C)")),
    Mutante("M-CJ-V21-09", "D-03 VERSION_DESFASADA del reenvio sellado → STOP y aviso", ALTA,
            "  if (r.codigo === 'VERSION_DESFASADA') return { estado: 'DETENIDA', categoriaId: f.categoriaId, texto: TEXTO_CAMBIADA };\n",
            "",
            ("el reenvío sellado responde VERSION_DESFASADA",)),
    Mutante("M-CJ-V21-10", "BINT-V21-14 el arbol no reinstala una respuesta tardia", PCL,
            "    if (!vigente()) return null;                                       // BINT-V21-14: respuesta tardía, no se instala\n",
            "",
            ("árbol de clasificaciones (M-CJ-V21-10)",)),
    Mutante("M-CJ-V21-11", "BINT-V21-14 la ficha no reinstala una respuesta tardia", FIC,
            "    if (!vigente()) return;                                            // BINT-V21-14: respuesta tardía, no se instala\n",
            "",
            ("ficha del tercero (M-CJ-V21-11)",)),
    # ---------------------------------------------------------------- B5-a · contrato B5 v0.5 (§3.3-§3.7)
    Mutante("M-B5-05", "O-B5-03 Repetir reutiliza el id sellado", FLU,
            "    const id = nuevoId();\n",
            "    const id = origen.intencion_id;\n",
            ("crea flujo e intención NUEVOS",)),
    Mutante("M-B5-06", "O-B5-03 Repetir sin flujo_origen", FLU,
            "estado: 'ACTIVO', flujo_origen: origen.flujo_id,",
            "estado: 'ACTIVO',",
            ("crea flujo e intención NUEVOS",)),
    Mutante("M-B5-07", "O-B5-03 el original no se marca SUSTITUIDO (dos vivos)", FLU,
            "{ ...x, estado: 'SUSTITUIDO' as const, sustituido_por: id }",
            "{ ...x, sustituido_por: id }",
            ("crea flujo e intención NUEVOS",)),
    Mutante("M-B5-10", "O-B5-07 la relectura vuelve a ser solo al montar", FIC,
            "      if (estado === 'active' && vistaActual.current === 'FICHA') void cargar();",
            "      if (false) void cargar();",
            ("AppState pasa a active con la ficha visible",)),
    Mutante("M-B5-11", "O-B5-09 recuento fijo", CLA,
            "  return { tipo: 'NUMERO', n };\n}",
            "  return { tipo: 'NUMERO', n: 0 };\n}",
            ("hija habilitada con un ancestro desactivado", "con una lectura correcta muestra N de las activas")),
    Mutante("M-B5-11b", "O-B5-09 un error de lectura da 0", CLA,
            "  if (lista === null) return { tipo: 'NEUTRO', motivo: 'SIN_LECTURA' };",
            "  if (lista === null) return { tipo: 'NUMERO', n: 0 };",
            ("error de lectura → sin número (neutro), nunca 0", "si la lectura falla no hay número")),
    Mutante("M-B5-18a", "O-B5-03 sustitucion no atomica (escrituras separadas)", FLU,
            "      await escribir(almacen, siguiente);\n",
            "      await escribir(almacen, { version: 1, flujos: [...l.registro.flujos, sustituto] });\n      await escribir(almacen, siguiente);\n",
            ("la sustitución es UNA sola escritura del registro completo",)),
    Mutante("M-B5-18b", "O-B5-03 sin exclusion ante la doble pulsacion", FLU,
            "  const actual = previa.then(tarea, tarea);",
            "  const actual = tarea();",
            ("dos pulsaciones concurrentes de «Repetir»",)),
    Mutante("M-B5-19a", "O-B5-09 se cuentan las desactivadas", CLA,
            "    let activa = x.enabled;",
            "    let activa = true;",
            ("todas desactivadas → 0",)),
    Mutante("M-B5-19b", "O-B5-09 solo se mira enabled, sin recorrer ancestros", CLA,
            "      if (!a.enabled) activa = false;\n",
            "",
            ("hija habilitada con un ancestro desactivado", "varios niveles de ancestros")),
    Mutante("M-B5-20a", "O-B5-06 el paso de vivienda vuelve a la secuencia", EDI,
            "export const ORDEN_PASOS: readonly PasoEdicion[] = ['MOVER', 'RENOMBRAR', 'AMBITO'];",
            "export const ORDEN_PASOS: readonly PasoEdicion[] = ['MOVER', 'RENOMBRAR', 'AMBITO', 'VIVIENDA'];",
            ("la secuencia es mover → renombrar → ámbito",)),
    Mutante("M-B5-20b", "O-B5-06 el flujo historico se reanuda", FLU,
            "  return e.estado === 'ACTIVO' || e.estado === 'DETENIDO';",
            "  return e.estado === 'ACTIVO' || e.estado === 'DETENIDO' || e.estado === 'HISTORICO';",
            ("un flujo histórico (formato 0912K) sigue intacto",)),
    Mutante("M-B5-20c", "O-B5-06 una limpieza elimina el flujo historico", FLU,
            "filter((x) => x.estado !== 'COMPLETADO')",
            "filter((x) => x.estado !== 'COMPLETADO' && x.estado !== 'HISTORICO')",
            ("un flujo histórico (formato 0912K) sigue intacto",)),
    Mutante("M-B5-27", "O-B5-03 (g) indeterminado + relectura imposible: se crea otro sustituto en vez de bloquear", FLU,
            "      if (!r.ok) {\n        return { tipo: 'BLOQUEADO_RECONCILIACION' };\n      }\n      const o",
            "      if (!r.ok) {\n        return { tipo: 'FALLO_SIN_PERSISTENCIA' };\n      }\n      const o",
            ("resultado indeterminado y relectura imposible",)),
    Mutante("M-B5-27b", "O-B5-03 (g) tras un fallo no se relee: se da por no persistido", FLU,
            "      if (s) return { tipo: 'ABRE_SUSTITUTO', sustituto: s };       // persistencia confirmada\n",
            "",
            ("persistencia indeterminada: el almacén falla DESPUÉS de guardar",)),
)

def _sha(datos: bytes) -> str:
    return hashlib.sha256(datos).hexdigest()


def _recuperar_si_aborto_previo() -> None:
    if MARCADOR.exists():
        ruta_rel, original_hex = MARCADOR.read_text("ascii").split("\n", 1)
        (RAIZ / ruta_rel).write_bytes(bytes.fromhex(original_hex.strip()))
        MARCADOR.unlink()
        raise SystemExit(f"ABORTADO: habia una mutacion a medias en {ruta_rel}; restaurada. "
                         "Revisa el arbol y vuelve a ejecutar.")


def _estado_arbol() -> str:
    return subprocess.run(["git", "status", "--porcelain"], cwd=RAIZ, capture_output=True, text=True).stdout


def _jest() -> tuple[int, str, list[str]]:
    """Una tirada de Jest sobre las suites; devuelve (rc, salida, nombres completos de los tests caídos)."""
    with tempfile.TemporaryDirectory() as d:
        destino = pathlib.Path(d) / "r.json"
        p = subprocess.run(
            ["node", "node_modules/jest/bin/jest.js", *SUITES, "--json", f"--outputFile={destino}", "--silent"],
            cwd=MOVIL, capture_output=True, text=True, encoding="utf-8", errors="replace")
        caidos: list[str] = []
        if destino.exists():
            r = json.loads(destino.read_text(encoding="utf-8"))
            for s in r.get("testResults", []):
                for a in s.get("assertionResults", []):
                    if a.get("status") == "failed":
                        caidos.append(a.get("fullName", ""))
                if s.get("status") == "failed" and not s.get("assertionResults"):
                    caidos.append(f"SUITE {s.get('name')}: {s.get('message', '')[:300]}")
        return p.returncode, p.stdout + p.stderr, caidos


def _a_disco(registro: dict) -> None:
    destino = os.environ.get("GAPTO_CATCLAS_JEST_VEREDICTOS")
    if destino:
        with open(destino, "a", encoding="utf-8") as f:
            f.write(json.dumps(registro, ensure_ascii=False) + "\n")


def _guardar_salida(m: Mutante, salida: str, caidos: list[str]) -> None:
    carpeta = os.environ.get("GAPTO_CATCLAS_JEST_SALIDA")
    if carpeta:
        pathlib.Path(carpeta).mkdir(parents=True, exist_ok=True)
        (pathlib.Path(carpeta) / f"{m.ident}.log").write_text(salida + "\n--- CAIDOS ---\n" + "\n".join(caidos), encoding="utf-8")


def comprobar_patrones(seleccion) -> list[str]:
    malos = []
    for m in seleccion:
        apariciones = (RAIZ / m.fichero).read_bytes().decode("utf-8").count(m.viejo)
        if apariciones != 1:
            malos.append(f"{m.ident}: patron encontrado {apariciones} veces en {m.fichero}")
    return malos


def ejecutar(m: Mutante) -> tuple[str, list[str]]:
    ruta = RAIZ / m.fichero
    original = ruta.read_bytes()
    sha_original = _sha(original)
    texto = original.decode("utf-8")
    MARCADOR.write_text(f"{m.fichero}\n{original.hex()}", "ascii")          # journal antes del primer byte
    try:
        ruta.write_bytes(texto.replace(m.viejo, m.nuevo, 1).encode("utf-8"))
        codigo, salida, caidos = _jest()
        _guardar_salida(m, salida, caidos)
    finally:
        ruta.write_bytes(original)
        if _sha(ruta.read_bytes()) != sha_original:
            raise SystemExit(f"ABORTADO: restauracion fallida en {m.fichero}")
        MARCADOR.unlink()
    if codigo == 0:
        return "VIVO      ningun discriminante cae", caidos
    if "Tests:" not in salida:
        return "NO_CLASIFICABLE Jest no llego a ejecutar los tests", caidos
    if not any(d in nombre for d in m.discriminantes for nombre in caidos):
        return f"NO_CLASIFICABLE caen {len(caidos)} tests pero no un discriminante", caidos
    return f"MUERTO    fallos={len(caidos)}", caidos


def main(argv: list[str]) -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    _recuperar_si_aborto_previo()
    seleccion = [m for m in MUTANTES if not argv or m.ident in argv]
    malos = comprobar_patrones(seleccion)
    if malos:
        print("\n".join(malos))
        raise SystemExit("ABORTADO (NO_CLASIFICABLE): patron con 0 o mas de 1 apariciones; no se muta nada.")
    arbol = _estado_arbol()
    codigo, salida, caidos = _jest()
    if codigo != 0:
        print(salida[-4000:])
        raise SystemExit("ABORTADO: las suites no estan verdes antes de mutar.")
    print(f"PREFLIGHT VERDE: {', '.join(SUITES)}", flush=True)
    print("=== F06 0912K CAT-CLAS · MUTANTES DE CLIENTE (Jest) ===", flush=True)
    muertos = 0
    for m in seleccion:
        veredicto, caidos = ejecutar(m)
        muertos += veredicto.startswith("MUERTO")
        matan = [nm for nm in caidos if any(d in nm for d in m.discriminantes)]
        _a_disco({"id": m.ident, "invariante": m.invariante, "fichero": m.fichero, "veredicto": veredicto.split()[0],
                  "detalle": veredicto, "discriminantes": list(m.discriminantes), "matan": matan})
        print(f"  {m.ident:8}  {veredicto}   [{m.invariante}]", flush=True)
        if veredicto.startswith("NO_CLASIFICABLE"):
            raise SystemExit(f"ABORTADO: {m.ident} NO_CLASIFICABLE")
    if _estado_arbol() != arbol:
        raise SystemExit("ABORTADO: el estado del arbol cambio durante la tirada.")
    print(f"RESULTADO: {muertos}/{len(seleccion)} muertos")
    return 0 if muertos == len(seleccion) else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
