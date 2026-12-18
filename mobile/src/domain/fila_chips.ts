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
