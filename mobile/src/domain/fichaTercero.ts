// ============================================================
// GAPTO MOBILE 2027
// Fichero: fichaTercero.ts
// Ruta: mobile/src/domain/fichaTercero.ts
// Descripción: Lógica pura de la ficha de tercero con pestañas (Ajustes › Terceros › Editar / Nuevo; lámina 17bb v0.2, SHA-256 8234664d…920a; decisión 17bd). Pestañas General · Registros · Categorías · Clasificaciones; el pie fijo con solo «Guardar» solo existe en General (y no mientras se resuelve un posible duplicado); un tercero nuevo solo tiene General, sin selector, hasta guardarse; los cambios sin guardar de General se conservan al cambiar de pestaña y se señalan (punto ámbar en General y nota «Ir a General» en las demás). Sin estado ni E/S.
// Versión: 0.1.0 (F06 1220 TERC · decisión 17bd)
// ============================================================

export type PestanaTercero = 'GENERAL' | 'REGISTROS' | 'CATEGORIAS' | 'CLASIFICACIONES';

export const PESTANAS_TERCERO: readonly { valor: PestanaTercero; etiqueta: string }[] = [
  { valor: 'GENERAL', etiqueta: 'General' },
  { valor: 'REGISTROS', etiqueta: 'Registros' },
  { valor: 'CATEGORIAS', etiqueta: 'Categorías' },
  { valor: 'CLASIFICACIONES', etiqueta: 'Clasificaciones' },
];

export const TEXTO_SIN_GUARDAR_GENERAL = 'Tienes cambios sin guardar en General.';
export const TEXTO_TERCERO_NUEVO_PESTANAS = 'Registros, categorías habituales y clasificaciones aparecen cuando el tercero está guardado.';

/** Un tercero nuevo (sin guardar) solo tiene General: sin selector. */
export function hayPestanas(esNuevo: boolean): boolean {
  return !esNuevo;
}

/** Pestaña efectiva: en un tercero nuevo siempre General. */
export function pestanaEfectiva(pestana: PestanaTercero, esNuevo: boolean): PestanaTercero {
  return esNuevo ? 'GENERAL' : pestana;
}

/** Pie fijo con «Guardar»: solo en General y mientras no se resuelve un posible duplicado (su bloque trae sus propios botones). */
export function mostrarPieGuardar(pestana: PestanaTercero, hayCandidatos: boolean): boolean {
  return pestana === 'GENERAL' && !hayCandidatos;
}

/** Punto ámbar en «General»: hay cambios sin guardar y se está mirando otra pestaña. */
export function mostrarPuntoGeneral(hayCambios: boolean, pestana: PestanaTercero): boolean {
  return hayCambios && pestana !== 'GENERAL';
}

/** Nota «Tienes cambios sin guardar en General · Ir a General» en las demás pestañas. */
export function mostrarNotaSinGuardar(hayCambios: boolean, pestana: PestanaTercero): boolean {
  return hayCambios && pestana !== 'GENERAL';
}
