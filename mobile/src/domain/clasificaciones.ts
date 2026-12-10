// ============================================================
// GAPTO MOBILE 2027
// Fichero: clasificaciones.ts
// Ruta: mobile/src/domain/clasificaciones.ts
// Descripción: Lógica pura del árbol de clasificaciones de terceros (F06 0912K, contrato CAT-CLAS v0.1 U-01/U-07/U-08 y
//   v0.2 U-12; lámina CAT-CLAS v0.6 B1–B6 y C1–C4). Árbol por niveles con migas; cadena activa (el nodo y TODOS sus
//   ancestros); descendientes activos a cualquier profundidad (atravesando intermedios desactivados, como RAMA en el
//   servidor, S-03); destinos de «Mover» (sin el propio subárbol ni las desactivadas, A7); nombre repetido entre
//   hermanas activas (B2); candidatas a principal (U-12: asignadas activas con su cadena activa, según la ficha S-15).
//   Textos de la lámina (B5, B6, C1, C4).
// Versión: 0.1.0 (F06 0912K CAT-CLAS, implementación a riesgo; decisión 09w)
// ============================================================

import { normalizarNombre } from './maestros';

export interface NodoClasificacion {
  clasificacion_id: string;
  nombre: string;
  enabled: boolean;
  padre_id: string | null;
  row_version?: number;
}

export interface ArbolClasificaciones {
  porId: Map<string, NodoClasificacion>;
  hijos: Map<string, NodoClasificacion[]>;
}

/** Asignación de la ficha del tercero (L-TER-01 con S-15: `enabled` actual y `ancestro_inactivo`). */
export interface AsignacionFicha {
  clasificacion_id: string;
  nombre: string;
  principal: boolean;
  enabled?: boolean;
  ancestro_inactivo?: boolean;
}

const RAIZ = '';

export function construirArbolClasificaciones(lista: readonly NodoClasificacion[]): ArbolClasificaciones {
  const porId = new Map(lista.map((n) => [n.clasificacion_id, n] as const));
  const hijos = new Map<string, NodoClasificacion[]>();
  for (const n of lista) {
    const clave = n.padre_id && porId.has(n.padre_id) ? n.padre_id : RAIZ;
    hijos.set(clave, [...(hijos.get(clave) ?? []), n]);
  }
  for (const [k, v] of hijos) hijos.set(k, [...v].sort((a, b) => a.nombre.localeCompare(b.nombre, 'es')));
  return { porId, hijos };
}

export function hijosClasificacion(a: ArbolClasificaciones, padre: string | null): NodoClasificacion[] {
  return a.hijos.get(padre ?? RAIZ) ?? [];
}

/** Ancestros de `id` de la raíz hacia abajo (sin incluir `id`); se corta ante un ciclo. */
export function ancestrosClasificacion(a: ArbolClasificaciones, id: string): NodoClasificacion[] {
  const salida: NodoClasificacion[] = [];
  const vistos = new Set<string>([id]);
  let padre = a.porId.get(id)?.padre_id ?? null;
  while (padre && !vistos.has(padre) && a.porId.has(padre)) {
    vistos.add(padre);
    const n = a.porId.get(padre)!;
    salida.unshift(n);
    padre = n.padre_id;
  }
  return salida;
}

export function rutaClasificacion(a: ArbolClasificaciones, id: string): string {
  const n = a.porId.get(id);
  return [...ancestrosClasificacion(a, id), ...(n ? [n] : [])].map((x) => x.nombre).join(' › ');
}

/** S-07 / G1: el nodo y TODA su cadena de ancestros activos (`null` = arriba del todo, siempre válido). */
export function cadenaActivaClasificacion(a: ArbolClasificaciones, id: string | null): boolean {
  if (id === null) return true;
  const n = a.porId.get(id);
  if (!n || !n.enabled) return false;
  return ancestrosClasificacion(a, id).every((x) => x.enabled);
}

/** Primer ancestro desactivado (para «Reactiva antes «X»», B6), de arriba abajo. */
export function primerAncestroInactivo(a: ArbolClasificaciones, id: string): NodoClasificacion | null {
  return ancestrosClasificacion(a, id).find((x) => !x.enabled) ?? null;
}

/** Todos los descendientes (a cualquier profundidad, también bajo intermedios desactivados). */
export function descendientesClasificacion(a: ArbolClasificaciones, id: string): NodoClasificacion[] {
  const salida: NodoClasificacion[] = [];
  const vistos = new Set<string>([id]);
  const pendientes = [...hijosClasificacion(a, id)];
  while (pendientes.length) {
    const n = pendientes.shift()!;
    if (vistos.has(n.clasificacion_id)) continue;
    vistos.add(n.clasificacion_id);
    salida.push(n);
    pendientes.push(...hijosClasificacion(a, n.clasificacion_id));
  }
  return salida;
}

/** B5: cuántas activas cuelgan de `id` ahora mismo (orientativo: RAMA desactiva las que haya al ejecutar, S-06). */
export function descendientesActivosClasificacion(a: ArbolClasificaciones, id: string): number {
  return descendientesClasificacion(a, id).filter((n) => n.enabled).length;
}

/** A7/B4: destinos de «Mover»: activos con su cadena activa, sin el propio nodo ni lo que cuelga de él. */
export function destinosMoverClasificacion(a: ArbolClasificaciones, id: string): NodoClasificacion[] {
  const fuera = new Set([id, ...descendientesClasificacion(a, id).map((n) => n.clasificacion_id)]);
  return [...a.porId.values()].filter((n) => !fuera.has(n.clasificacion_id) && cadenaActivaClasificacion(a, n.clasificacion_id));
}

/** B2/B6: ya hay una hermana ACTIVA con el mismo nombre (normalizado) en `padre`. */
export function nombreRepetidoClasificacion(a: ArbolClasificaciones, padre: string | null, nombre: string, excluir?: string): boolean {
  const clave = normalizarNombre(nombre);
  return hijosClasificacion(a, padre).some((n) => n.enabled && n.clasificacion_id !== excluir && normalizarNombre(n.nombre) === clave);
}

/** U-12: una asignación es candidata a principal si está activa y su cadena también (dato S-15 de la ficha). */
export function elegibleComoPrincipal(x: AsignacionFicha): boolean {
  return x.enabled !== false && x.ancestro_inactivo !== true;
}

export function candidatasPrincipal(asignadas: readonly AsignacionFicha[]): AsignacionFicha[] {
  return asignadas.filter(elegibleComoPrincipal);
}

/** C1/C4: subtítulo de una etiqueta asignada. */
export function subtituloEtiqueta(x: AsignacionFicha): string | null {
  const inactiva = !elegibleComoPrincipal(x);
  if (x.principal) return inactiva ? 'Principal · Desactivada' : 'Principal';
  return inactiva ? 'Desactivada' : null;
}

export const TEXTO_ETIQUETAS_FIJAS = 'Una clasificación asignada no se puede quitar. Desactivarla en Clasificaciones afecta a todos los terceros.';
export const TEXTO_RAMA_CLASIF = 'Desactivar también todas sus clasificaciones activas';
export const TEXTO_RAMA_TERCEROS = 'Los terceros que las tienen las conservan, pero no podrás asignarlas a nadie más. No se borra nada y se puede reactivar.';

export function textoDentroActivas(n: number): string {
  return `Dentro hay ${n === 1 ? '1 clasificación activa' : `${n} clasificaciones activas`} ahora mismo. Se desactivan también, y las que se hayan creado mientras tanto.`;
}

export function textoCuantas(n: number): string {
  return n === 1 ? '1 clasificación' : `${n} clasificaciones`;
}

export function textoAnadir(nombres: readonly string[]): string {
  const lista = nombres.map((x) => `«${x}»`);
  const unidos = lista.length <= 1 ? lista.join('') : `${lista.slice(0, -1).join(', ')} y ${lista[lista.length - 1]}`;
  return `Al guardar se añade${nombres.length > 1 ? 'n' : ''} ${unidos}. No podrás quitarla${nombres.length > 1 ? 's' : ''} después.`;
}
