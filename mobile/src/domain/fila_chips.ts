// ============================================================
// GAPTO MOBILE 2027
// Fichero: fila_chips.ts
// Ruta: mobile/src/domain/fila_chips.ts
// Descripción: Regla común de las filas de chips de periodo y filtro (acta del iPhone del 2026-11-26, puntos 14 y 19;
//   Moisés: «Esto es para toda la app»): la fila va SIEMPRE en una sola línea, sin salto y sin scroll horizontal. Si no
//   cabe, primero encoge el texto (como «Continuar: <paso>»: el control no crece, el texto se reduce hasta
//   `ESCALA_MINIMA_CHIP`, 0,6); si al mínimo aún no cabe, se reduce el relleno horizontal de los chips, de escalón en escalón
//   (l → m → s → xs). Estimación conservadora del ancho del texto (ancho medio de carácter × tamaño de letra); lógica
//   pura, sin React.
// Versión: 0.1.0 (F06 T6/T4 · inserción en la cola larga, punto 7a)
// Versión: 0.1.1 (ADENDA_13 C; AJ-SET-APA-04): `tipo`/`importe`/`escalarTexto` se leen con useEscala() (escala del proveedor, no global); migración mecánica, sin cambio de tamaños.
// Versión: 0.2.0 (F06 1220 UI4 · decisión 17av): `unaFilaLegible` y `ESCALA_LEGIBLE_SEGMENTADO` (0,75): un `Segmentado unaLinea` solo va en una fila si el texto cabe a esa escala; si no (letra grande), rejilla 2x2.
// ============================================================

import { espacio, tamanoBase } from '../theme/tokens';

/** Escala mínima del texto del chip antes de reducir el relleno: la misma que «Continuar: <paso>» (FormAgil, 0,6). */
export const ESCALA_MINIMA_CHIP = 0.6;
/** Ancho medio de un carácter respecto al tamaño de letra (estimación conservadora para texto latino). */
const ANCHO_CARACTER = 0.55;
/** Escalones del relleno horizontal, de mayor a menor. */
export const RELLENOS_CHIP = [espacio.l, espacio.m, espacio.s, espacio.xs] as const;
const BORDE = 1;
// Tamaño base DS-02 sin factor, como en d8286b1 (allí se leía al cargar el módulo, con la escala de factor 1).
const TAMANO = tamanoBase('subheadline');

/** Ancho que ocupa la fila con esas etiquetas, el texto a `escala` y ese relleno horizontal por lado. */
export function anchoFilaChips(etiquetas: readonly string[], relleno: number, escala = ESCALA_MINIMA_CHIP): number {
  const textos = etiquetas.reduce((t, e) => t + Array.from(e).length * TAMANO * ANCHO_CARACTER * escala, 0);
  return textos + etiquetas.length * 2 * (relleno + BORDE) + Math.max(0, etiquetas.length - 1) * espacio.s;
}

/** Relleno horizontal de los chips de una fila de `ancho` puntos: el mayor escalón con el que la fila cabe con el
 *  texto a la escala mínima; si no cabe ni con el menor, el menor (el texto ya está al mínimo: nunca salta de línea). */
export function rellenoFilaChips(etiquetas: readonly string[], ancho: number): number {
  for (const r of RELLENOS_CHIP) if (anchoFilaChips(etiquetas, r) <= ancho) return r;
  return RELLENOS_CHIP[RELLENOS_CHIP.length - 1];
}

/** Escala mínima de legibilidad de un `Segmentado unaLinea` (UI4, decisión 17av): una sola fila solo si la etiqueta más larga
 *  cabe en su segmento reduciendo la letra, como mucho, a 0,75 de su tamaño (la misma escala mínima de la rejilla 2x2 de R5;
 *  con letra normal, 17 pt pasan a 12,75 pt, por encima del mínimo de 11 pt de la guía iOS). Si no cabe, rejilla 2x2. */
export const ESCALA_LEGIBLE_SEGMENTADO = 0.75;
const RELLENO_SEGMENTADO = 4;   // espacio.xs: relleno del contenedor, hueco entre segmentos y relleno horizontal del segmento
const BORDE_SEGMENTO = 1;

/** ¿Caben `etiquetas` en una sola fila de `ancho` pt con letra de `tamanoLetra` pt (ya escalada) sin bajar de
 *  ESCALA_LEGIBLE_SEGMENTADO? Estimación conservadora (ANCHO_CARACTER); lógica pura. */
export function unaFilaLegible(etiquetas: readonly string[], ancho: number, tamanoLetra: number): boolean {
  const n = etiquetas.length;
  if (n === 0) return true;
  const segmento = (ancho - 2 * RELLENO_SEGMENTADO - (n - 1) * RELLENO_SEGMENTADO) / n - 2 * RELLENO_SEGMENTADO - 2 * BORDE_SEGMENTO;
  const mayor = Math.max(...etiquetas.map((e) => Array.from(e).length));
  return mayor * tamanoLetra * ANCHO_CARACTER * ESCALA_LEGIBLE_SEGMENTADO <= segmento;
}
