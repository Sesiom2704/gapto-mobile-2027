// ============================================================
// GAPTO MOBILE 2027
// Fichero: colaParticion.ts
// Ruta: mobile/src/state/colaParticion.ts
// Descripción: B4-GUARDA-01 (B4-AJC28-02; contrato B4 v0.4 §2, §2.1, §2.2, §2.4; diseño DISENO_B4-GUARDA-01_Y_MUTANTES_M-B4-G v0.1). Módulo PURO (sin I/O, sin reloj, sin importar la cola en ejecución) con las listas cerradas de tipos por partición de COLA-AR (histórica y fianzas), la pertenencia exacta `admite` y la clasificación del almacén en los siete estados de §2.1. Sin prefijos ni caso por defecto permisivo: un tipo que no está en la lista de la partición NO se admite. `clasificarAlmacen` no repara, no migra, no reinterpreta y no regenera nada (§2.2, STOP-B4-F): separa los registros propios válidos de los conservados y devuelve de cada conservado la SUBCADENA EXACTA `JSON.stringify(elemento)`, que coincide byte a byte con la que ocupaba en el texto original porque solo se separa un texto canónico (`JSON.stringify(JSON.parse(t)) === t`; un texto no canónico es estado 5).
// Versión: 0.1.0 (F06 1219 B4-GUARDA-01 [F06-27]; decisión 17aj)
// ============================================================

import type { RutaCola } from './colaAccionRapida';

export type Particion = 'historica' | 'fianzas';

/**
 * Partición de cada ruta. El tipo `Record<RutaCola, Particion>` obliga, en compilación, a que toda ruta nueva declare su
 * partición (y solo una): no hay tipo compartido ni sin clasificar (AJ-C42-06).
 */
const PARTICION_DE: Record<RutaCola, Particion> = {
  COBRO_POSICION: 'historica',
  PAGO_POSICION: 'historica',
  ABONO: 'historica',
  GASTO: 'historica',
  INGRESO: 'historica',
  TRANSFERENCIA: 'historica',
  NO_HUBO: 'historica',
  PAGO_CUOTA: 'historica',
  COBRO_RENTA: 'historica',
  FIANZA_R: 'fianzas',
  FIANZA_D: 'fianzas',
  FIANZA_V: 'fianzas',
};

const rutasDe = (p: Particion): readonly RutaCola[] =>
  (Object.keys(PARTICION_DE) as RutaCola[]).filter((r) => PARTICION_DE[r] === p);

/** Listas cerradas por partición (contrato B4 v0.4 §2). */
export const TIPOS_POR_PARTICION: Readonly<Record<Particion, readonly RutaCola[]>> = {
  historica: rutasDe('historica'),
  fianzas: rutasDe('fianzas'),
};

/** Pertenencia EXACTA a la lista cerrada de la partición; todo lo demás (ajeno, desconocido, no cadena) es `false`. */
export function admite(ruta: unknown, tipos: readonly string[]): boolean {
  return typeof ruta === 'string' && tipos.includes(ruta);
}

/** Los siete estados del almacén (§2.1). El 6 (error de lectura) y el 7 (identidad no acreditada) los fija quien llama. */
export type EstadoAlmacen = 1 | 2 | 3 | 4 | 5 | 6 | 7;

export interface ResultadoAlmacen<T> {
  estado: EstadoAlmacen;
  /** Registros propios válidos (solo con estado 1-3). */
  propios: T[];
  /** Subcadenas exactas de los registros ajenos o desconocidos (solo con estado 3); se reescriben tal cual. */
  conservados: string[];
}

export interface OpcionesClasificacion {
  /** Partición de fianzas: un registro de ruta propia con estructura inválida, o con clave repetida, marca el almacén (estado 5). */
  estricta: boolean;
}

/**
 * Clasifica el texto guardado de una partición (§2.1).
 *  1: `null` (clave inexistente) o cadena vacía; 2: lista vacía; 3: lista legible con separación fiable;
 *  4: `JSON.parse` falla; 5: JSON válido que no es lista, con elementos no delimitables (no objeto), con un propio inválido
 *  (partición estricta) o NO canónico. El estado 6 (error de lectura) lo detecta quien lee; el 7, la identidad (B5).
 */
export function clasificarAlmacen<T extends { clave?: unknown }>(
  texto: string | null,
  tipos: readonly string[],
  validarPropio: (x: unknown) => boolean,
  opciones: OpcionesClasificacion,
): ResultadoAlmacen<T> {
  if (texto === null || texto === '') return { estado: 1, propios: [], conservados: [] };
  let valor: unknown;
  try {
    valor = JSON.parse(texto);
  } catch {
    return { estado: 4, propios: [], conservados: [] };
  }
  if (!Array.isArray(valor) || JSON.stringify(valor) !== texto) return { estado: 5, propios: [], conservados: [] };
  if (valor.length === 0) return { estado: 2, propios: [], conservados: [] };
  const propios: T[] = [];
  const conservados: string[] = [];
  const claves = new Set<unknown>();
  for (const x of valor) {
    if (x === null || typeof x !== 'object' || Array.isArray(x)) return { estado: 5, propios: [], conservados: [] };
    const ruta = (x as { ruta?: unknown }).ruta;
    if (admite(ruta, tipos)) {
      if (validarPropio(x)) {
        if (opciones.estricta) {
          const c = (x as { clave?: unknown }).clave;
          if (claves.has(c)) return { estado: 5, propios: [], conservados: [] };
          claves.add(c);
        }
        propios.push(x as T);
        continue;
      }
      if (opciones.estricta) return { estado: 5, propios: [], conservados: [] };
    }
    // Ajeno (ruta de la otra partición), desconocido o propio no restaurable de una partición no estricta: se conserva
    // tal cual, sin estado, sin plazo y sin POST.
    conservados.push(JSON.stringify(x));
  }
  return { estado: 3, propios, conservados };
}
