// ============================================================
// GAPTO MOBILE 2027
// Fichero: pestanas_regla.ts
// Ruta: mobile/src/domain/pestanas_regla.ts
// Descripción: Regla visual de las fichas con CUATRO o más pestañas (decisión 17bp-b, confirmada en 17bq-4; lámina PRE v0.11): una sola fila con todas las pestañas del MISMO ancho, texto a 12 px
//   y puntos suspensivos si no cabe (una línea); con letra grande, 2×2 con letra grande (rejilla de `Segmentado`). Con 2 o 3 pestañas no cambia nada (aspecto de siempre). Lógica pura, sin estado ni E/S.
//   «Letra grande» = tamaño pintado del cuerpo por encima del de la letra «Grande» de la app (17 pt × 1,15): con «Normal» y «Grande» una fila a 12 px; con «Muy grande» (×1,35), 2×2.
// Versión: 0.1.0 (F06 1221 PEST-4 · decisiones 17bp-b y 17bq-4)
// ============================================================

/** Tamaño de letra de las pestañas en la fila única de 4 o más (px; no escala con la letra del sistema). */
export const TAMANO_PESTANA_FILA = 12;
/** Número de pestañas desde el que rige la regla. */
export const MIN_PESTANAS_REGLA = 4;
/** Cuerpo de texto base (pt) y factor de la letra «Grande» de la app: por encima, es «letra grande» (2×2). */
const CUERPO_BASE = 17;
const FACTOR_GRANDE = 1.15;
export const LETRA_GRANDE_DESDE = CUERPO_BASE * FACTOR_GRANDE * 1.01;

export type ModoPestanas = 'ESTANDAR' | 'FILA' | 'REJILLA';

/** Modo del selector: ESTANDAR (2–3 pestañas: aspecto de siempre), FILA (4 o más con letra normal) o REJILLA (4 o más con letra grande, 2×2). */
export function modoPestanas(numero: number, letraPintada: number): ModoPestanas {
  if (numero < MIN_PESTANAS_REGLA) return 'ESTANDAR';
  return letraPintada > LETRA_GRANDE_DESDE ? 'REJILLA' : 'FILA';
}
