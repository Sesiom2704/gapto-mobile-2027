// ============================================================
// GAPTO MOBILE 2027
// Fichero: inventarioAlmacen.ts
// Ruta: mobile/src/dev/inventarioAlmacen.ts
// Descripción: T-B4INV-01 [F06-26, F06-27] (contrato B5 v0.4 §2.4; B4-16f4-PRE): LECTOR DE SOLO LECTURA del almacén durable del dispositivo. Función pura sobre un lector con SOLO `getAllKeys` y `getItem` (el tipo no ofrece escritura y el módulo no usa AsyncStorage: solo toma de otros módulos las constantes de las claves): lista las claves de COLA-AR (`gapto.cola_ar.v2:*`), de fianzas (`gapto.cola_ar.fianza.v1:*`) y de los flujos de alta recuperable (`gapto.f06.alta_categoria_vivienda.v2`, `gapto.f06.alta_categoria_flujos.v1`) y, de cada una, devuelve SOLO contadores y booleanos: prefijo, versión del almacén, estado de la partición según `clasificarAlmacen` de B4-GUARDA-01 con los mismos validadores y la misma exigencia que `adoptar()` (§2.1; el 6 = error de lectura; el 7, identidad no acreditada, no es observable desde un lector y no se emite), registros por estado (pendiente / enviado / indeterminado / otro / conservado), presencia de `flujo_origen` y `sustituido_por`, registros de I2 (heurística: ruta de fianzas con `vence === instante`, plazo 0 de I2 §4.1) y presencia de una intención de importe 5 € (booleano). NUNCA devuelve importes, nombres, ids, identidades, claves completas ni payloads: la identidad que lleva la clave (URL + owner) se sustituye por un ordinal. No repara, no migra, no escribe, no usa red. No lee ninguna otra clave (p. ej. la credencial).
// Versión: 0.1.0 (F06 1219 T-B4INV-01 [F06-26, F06-27])
// ============================================================

import {
  CLAVE_ALMACEN,
  CLAVE_ALMACEN_FIANZA,
  CONFIG_FIANZA,
  registroHistoricoValido,
  registroPropioValido,
} from '../state/colaAccionRapida';
import { clasificarAlmacen, TIPOS_POR_PARTICION, type EstadoAlmacen } from '../state/colaParticion';
import { CLAVE_ALTA_CATEGORIA } from '../state/altaCategoriaRecuperable';
import { CLAVE_FLUJOS } from '../state/flujosAltaCategoria';

/** Lo único que el inventario puede hacer con el almacén. Sin `setItem`, `removeItem`, `multiRemove` ni `clear`. */
export interface LectorSoloLectura {
  getAllKeys(): Promise<readonly string[]>;
  getItem(key: string): Promise<string | null>;
}

export type FamiliaAlmacen = 'COLA_AR' | 'FIANZAS' | 'ALTA_CATEGORIA' | 'FLUJOS_ALTA';

export interface ClaveInventariada {
  /** Orden estable dentro de la familia (la clave real lleva la identidad y no se muestra). */
  ordinal: number;
  familia: FamiliaAlmacen;
  prefijo: string;
  version: string;
  /** §2.1: 1 vacío o inexistente · 2 lista vacía · 3 lista legible · 4 JSON ilegible · 5 estructura no válida o no canónica · 6 error de lectura. */
  estado: EstadoAlmacen;
  /** Solo contadores (no negativos), con nombres fijos del inventario. */
  recuentos: Record<string, number>;
  flujoOrigen: boolean;
  sustituidoPor: boolean;
  /** Solo fianzas: algún registro con `vence === instante` (ruta inmediata de I2). */
  i2: boolean;
  /** Algún registro con un campo `importe*` de valor 5 (A9-D). Solo booleano. */
  intencion5: boolean;
}

export interface InventarioAlmacen {
  /** `getAllKeys` falló: no se sabe qué hay. */
  errorListado: boolean;
  claves: ClaveInventariada[];
  /** Claves de las familias de COLA-AR o de alta con un prefijo que este inventario no reconoce (solo su número). */
  noReconocidas: number;
}

const FAMILIAS: { familia: FamiliaAlmacen; prefijo: string; version: string; conIdentidad: boolean }[] = [
  { familia: 'COLA_AR', prefijo: CLAVE_ALMACEN, version: 'v2', conIdentidad: true },
  { familia: 'FIANZAS', prefijo: CLAVE_ALMACEN_FIANZA, version: 'v1', conIdentidad: true },
  { familia: 'ALTA_CATEGORIA', prefijo: CLAVE_ALTA_CATEGORIA, version: 'v2', conIdentidad: false },
  { familia: 'FLUJOS_ALTA', prefijo: CLAVE_FLUJOS, version: 'v1', conIdentidad: false },
];

const PENDIENTES = ['EN_PLAZO', 'PENDIENTE_DE_ENVIO', 'NO_ENVIADA', 'BLOQUEADA'];
const ENVIADOS = ['ENVIADA', 'CONFIRMADA'];
const INDETERMINADOS = ['RESULTADO_DESCONOCIDO'];
const ESTADOS_FLUJO = ['ACTIVO', 'DETENIDO', 'SUSTITUIDO', 'COMPLETADO', 'HISTORICO', 'BLOQUEADO'];
const PASOS_ALTA = ['ALTA_ENVIADA', 'ALTA_OK', 'VIV_ENVIADA'];

function familiaDe(clave: string): { f: (typeof FAMILIAS)[number] } | null {
  for (const f of FAMILIAS) {
    if (f.conIdentidad ? clave.startsWith(`${f.prefijo}:`) : clave === f.prefijo || clave.startsWith(`${f.prefijo}:`)) return { f };
  }
  return null;
}

const esObjeto = (x: unknown): x is Record<string, unknown> => x !== null && typeof x === 'object' && !Array.isArray(x);

/** ¿Un campo `importe*` del payload vale 5 (admite «5», «5.00», «5,00», 5)? */
function esCinco(v: unknown): boolean {
  if (typeof v === 'number') return v === 5;
  if (typeof v !== 'string' || !/^\s*5([.,]0{1,2})?\s*$/.test(v)) return false;
  return true;
}
function tieneCinco(r: unknown): boolean {
  if (!esObjeto(r)) return false;
  const cuerpos = [r, esObjeto(r.payload) ? r.payload : null];
  return cuerpos.some((o) => o !== null && Object.keys(o).some((k) => /^importe/i.test(k) && esCinco(o[k])));
}

/** Lectura indulgente (solo para banderas): los elementos objeto de un texto que sea una lista JSON; si no, `[]`. */
function elementosIndulgentes(texto: string): Record<string, unknown>[] {
  try {
    const v: unknown = JSON.parse(texto);
    return Array.isArray(v) ? v.filter(esObjeto) : [];
  } catch {
    return [];
  }
}

function inventariarCola(texto: string | null, fianzas: boolean): Omit<ClaveInventariada, 'ordinal' | 'familia' | 'prefijo' | 'version'> {
  const tipos = fianzas ? TIPOS_POR_PARTICION.fianzas : TIPOS_POR_PARTICION.historica;
  // Mismos validadores y misma exigencia que `adoptar()` (colaAccionRapida.ts).
  const clas = clasificarAlmacen<{ clave?: unknown; estado?: unknown }>(texto, tipos, fianzas ? registroPropioValido : registroHistoricoValido, { estricta: fianzas });
  const recuentos: Record<string, number> = { pendiente: 0, enviado: 0, indeterminado: 0, otro: 0, conservado: clas.estado === 3 ? clas.conservados.length : 0 };
  if (clas.estado >= 1 && clas.estado <= 3) {
    for (const p of clas.propios) {
      const e = p.estado;
      if (typeof e === 'string' && PENDIENTES.includes(e)) recuentos.pendiente += 1;
      else if (typeof e === 'string' && ENVIADOS.includes(e)) recuentos.enviado += 1;
      else if (typeof e === 'string' && INDETERMINADOS.includes(e)) recuentos.indeterminado += 1;
      else recuentos.otro += 1;
    }
  }
  const todos = texto === null ? [] : elementosIndulgentes(texto);
  return {
    estado: clas.estado,
    recuentos,
    flujoOrigen: todos.some((r) => 'flujo_origen' in r || (esObjeto(r.payload) && 'flujo_origen' in r.payload)),
    sustituidoPor: todos.some((r) => 'sustituido_por' in r || (esObjeto(r.payload) && 'sustituido_por' in r.payload)),
    i2: fianzas && todos.some((r) => typeof r.instante === 'number' && r.vence === r.instante),
    intencion5: todos.some(tieneCinco),
  };
}

function inventariarFlujos(texto: string | null): Omit<ClaveInventariada, 'ordinal' | 'familia' | 'prefijo' | 'version'> {
  const base = { recuentos: Object.fromEntries([...ESTADOS_FLUJO, 'otro'].map((e) => [e, 0])), flujoOrigen: false, sustituidoPor: false, i2: false, intencion5: false };
  if (texto === null || texto === '') return { ...base, estado: 1 };
  let v: unknown;
  try {
    v = JSON.parse(texto);
  } catch {
    return { ...base, estado: 4 };
  }
  if (!esObjeto(v) || v.version !== 1 || !Array.isArray(v.flujos) || !v.flujos.every(esObjeto)) return { ...base, estado: 5 };
  const flujos = v.flujos as Record<string, unknown>[];
  for (const f of flujos) {
    const e = typeof f.estado === 'string' && ESTADOS_FLUJO.includes(f.estado) ? f.estado : 'otro';
    base.recuentos[e] += 1;
  }
  return {
    ...base,
    estado: flujos.length === 0 ? 2 : 3,
    flujoOrigen: flujos.some((f) => typeof f.flujo_origen === 'string'),
    sustituidoPor: flujos.some((f) => typeof f.sustituido_por === 'string'),
  };
}

function inventariarAlta(texto: string | null): Omit<ClaveInventariada, 'ordinal' | 'familia' | 'prefijo' | 'version'> {
  const base = { recuentos: Object.fromEntries([...PASOS_ALTA, 'otro'].map((e) => [e, 0])), flujoOrigen: false, sustituidoPor: false, i2: false, intencion5: false };
  if (texto === null || texto === '') return { ...base, estado: 1 };
  let v: unknown;
  try {
    v = JSON.parse(texto);
  } catch {
    return { ...base, estado: 4 };
  }
  if (!esObjeto(v) || v.version !== 2) return { ...base, estado: 5 };
  base.recuentos[typeof v.paso === 'string' && PASOS_ALTA.includes(v.paso) ? v.paso : 'otro'] += 1;
  return { ...base, estado: 3 };
}

/** Inventario de solo lectura. Solo llama a `getAllKeys` y, para las claves reconocidas, a `getItem`. */
export async function inventariar(lector: LectorSoloLectura): Promise<InventarioAlmacen> {
  let claves: readonly string[];
  try {
    claves = await lector.getAllKeys();
  } catch {
    return { errorListado: true, claves: [], noReconocidas: 0 };
  }
  const salida: ClaveInventariada[] = [];
  let noReconocidas = 0;
  const ordenadas = [...claves].sort();
  const ordinales: Record<string, number> = {};
  for (const clave of ordenadas) {
    const fam = familiaDe(clave);
    if (fam === null) {
      if (clave.startsWith('gapto.cola_ar') || clave.startsWith('gapto.f06.alta_categoria')) noReconocidas += 1;
      continue;
    }
    const { f } = fam;
    ordinales[f.familia] = (ordinales[f.familia] ?? 0) + 1;
    let texto: string | null = null;
    let fallo = false;
    try {
      texto = await lector.getItem(clave);
    } catch {
      fallo = true;
    }
    const cuerpo = fallo
      ? { estado: 6 as EstadoAlmacen, recuentos: {}, flujoOrigen: false, sustituidoPor: false, i2: false, intencion5: false }
      : f.familia === 'COLA_AR' ? inventariarCola(texto, false)
        : f.familia === 'FIANZAS' ? inventariarCola(texto, true)
          : f.familia === 'FLUJOS_ALTA' ? inventariarFlujos(texto)
            : inventariarAlta(texto);
    salida.push({ ordinal: ordinales[f.familia], familia: f.familia, prefijo: f.prefijo, version: f.version, ...cuerpo });
  }
  return { errorListado: false, claves: salida, noReconocidas };
}

/** Texto copiable: solo contadores, booleanos y los prefijos públicos del código. */
export function textoInventario(inv: InventarioAlmacen): string {
  const sn = (b: boolean) => (b ? 'si' : 'no');
  const l: string[] = ['INVENTARIO DE SOLO LECTURA DEL ALMACEN (T-B4INV-01 v0.1.0)'];
  if (inv.errorListado) {
    l.push('ERROR: no se pudo listar el almacen (getAllKeys); no se sabe que hay.');
    return l.join('\n');
  }
  l.push(`claves_reconocidas=${inv.claves.length} claves_no_reconocidas=${inv.noReconocidas}`);
  l.push(`intencion_5_eur_en_algun_almacen=${sn(inv.claves.some((c) => c.intencion5))}`);
  for (const c of inv.claves) {
    const rec = Object.entries(c.recuentos).map(([k, n]) => `${k}=${n}`).join(' ');
    l.push(`${c.familia}#${c.ordinal} prefijo=${c.prefijo} version=${c.version} estado_particion=${c.estado} ${rec}`.trimEnd());
    l.push(`  flujo_origen=${sn(c.flujoOrigen)} sustituido_por=${sn(c.sustituidoPor)} i2=${sn(c.i2)} intencion_5_eur=${sn(c.intencion5)}`);
  }
  if (inv.claves.length === 0) l.push('sin_claves_de_cola_fianzas_ni_alta');
  return l.join('\n');
}
