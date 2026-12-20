// ============================================================
// GAPTO MOBILE 2027
// Fichero: fichaPropiedad.ts
// Ruta: mobile/src/domain/fichaPropiedad.ts
// Descripción: Lógica pura de la ficha de propiedad con pestañas (Editar propiedad; lámina 17be v0.1 bloque PROPIEDAD, SHA-256 787816be…b548, validada por 17bf). Pestañas Datos · Titularidad · Valor · Contratos; el pie fijo con solo «Guardar» existe únicamente en Datos; Titularidad y Valor guardan solos (con su propio «Guardar» en su pantalla); los cambios sin guardar de Datos se conservan al cambiar de pestaña y se señalan (punto ámbar en «Datos» y nota «Ir a Datos» en las demás); una propiedad nueva no tiene selector. Incluye la regla de la `row_version` compartida: tras cada guardado parcial (titularidad, valoración, datos) el servidor devuelve la vista con la versión nueva y el cliente se queda con la MÁS RECIENTE (`vistaMasReciente`), sin tocar lo tecleado. Sin estado ni E/S.
// Versión: 0.1.0 (F06 1220 PROP · decisión 17bf)
// ============================================================

import type { VistaPropiedad } from '../api/propiedades';
import { type FormDatos, formDatosDe } from './propiedad';

export type PestanaPropiedad = 'DATOS' | 'TITULARIDAD' | 'VALOR' | 'CONTRATOS';

export const PESTANAS_PROPIEDAD: readonly { valor: PestanaPropiedad; etiqueta: string }[] = [
  { valor: 'DATOS', etiqueta: 'Datos' },
  { valor: 'TITULARIDAD', etiqueta: 'Titularidad' },
  { valor: 'VALOR', etiqueta: 'Valor' },
  { valor: 'CONTRATOS', etiqueta: 'Contratos' },
];

export const TEXTO_SIN_GUARDAR_DATOS = 'Tienes cambios sin guardar en Datos.';
export const TEXTO_RECARGAR_PIERDE_DATOS = 'Tienes cambios sin guardar en Datos. Si recargas, se pierden.';
export const TEXTO_GUARDADO_DATOS = 'Datos guardados.';

/** Una propiedad nueva (sin guardar) no tiene selector. */
export function hayPestanas(esNueva: boolean): boolean {
  return !esNueva;
}

/** Pestaña efectiva: en una propiedad nueva, siempre Datos. */
export function pestanaEfectiva(pestana: PestanaPropiedad, esNueva: boolean): PestanaPropiedad {
  return esNueva ? 'DATOS' : pestana;
}

/** Pie fijo con «Guardar»: solo en Datos y sin conflicto abierto. */
export function mostrarPieGuardar(pestana: PestanaPropiedad, hayConflicto: boolean): boolean {
  return pestana === 'DATOS' && !hayConflicto;
}

/** Punto ámbar en «Datos»: hay cambios sin guardar y se está mirando otra pestaña. */
export function mostrarPuntoDatos(hayCambios: boolean, pestana: PestanaPropiedad): boolean {
  return hayCambios && pestana !== 'DATOS';
}

/** Nota «Tienes cambios sin guardar en Datos · Ir a Datos» en las demás pestañas. */
export function mostrarNotaSinGuardar(hayCambios: boolean, pestana: PestanaPropiedad): boolean {
  return hayCambios && pestana !== 'DATOS';
}

/**
 * `row_version` compartida: tras un guardado parcial el servidor devuelve la vista con la versión nueva. El cliente se queda con la más reciente:
 * una respuesta o una relectura con versión MENOR que la que ya se tiene (llegada tarde) no la pisa.
 */
export function vistaMasReciente(actual: VistaPropiedad, nueva: VistaPropiedad): VistaPropiedad {
  return nueva.row_version >= actual.row_version ? nueva : actual;
}

/** ¿El formulario de Datos difiere de lo guardado? Incluye las ediciones que aún no se pueden enviar (por ejemplo, nombre vacío). */
export function hayCambiosDatos(vista: VistaPropiedad, f: FormDatos): boolean {
  return JSON.stringify(f) !== JSON.stringify(formDatosDe(vista));
}
