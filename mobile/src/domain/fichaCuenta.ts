// ============================================================
// GAPTO MOBILE 2027
// Fichero: fichaCuenta.ts
// Ruta: mobile/src/domain/fichaCuenta.ts
// Descripción: Lógica pura de la ficha de cuenta con pestañas (Ajustes › Cuentas › Editar; decisión 17bf, lámina 17be v0.1, SHA-256 787816be…b13eb548: «Editar cuenta, Podrá e Historial se unen en una ficha con pestañas Datos · Podrá · Historial»). El pie fijo con solo «Guardar» únicamente existe en Datos (Podrá guarda por sí solo, con su hoja de confirmación por interruptor; Historial es consulta). Los cambios sin guardar de Datos se conservan al cambiar de pestaña y se señalan (punto ámbar en Datos y nota «Ir a Datos» en las demás). La versión de la cuenta es UNA (PD-1): un cambio de «Podrá» la sube y el «Guardar» de Datos debe enviar la vigente (`versionVigente`). Sin estado ni E/S.
// Versión: 0.1.0 (F06 1221 PIES-FIJOS-17bf)
// ============================================================

export type PestanaCuenta = 'DATOS' | 'PODRA' | 'HISTORIAL';

export const PESTANAS_CUENTA: readonly { valor: PestanaCuenta; etiqueta: string }[] = [
  { valor: 'DATOS', etiqueta: 'Datos' },
  { valor: 'PODRA', etiqueta: 'Podrá' },
  { valor: 'HISTORIAL', etiqueta: 'Historial' },
];

export const TEXTO_SIN_GUARDAR_DATOS = 'Tienes cambios sin guardar en Datos.';

/** Pie fijo con «Guardar»: solo en Datos (Podrá guarda por interruptor y Historial es consulta). */
export function mostrarPieGuardarCuenta(pestana: PestanaCuenta): boolean {
  return pestana === 'DATOS';
}

/** Punto ámbar en «Datos»: hay cambios sin guardar y se está mirando otra pestaña. */
export function mostrarPuntoDatos(hayCambios: boolean, pestana: PestanaCuenta): boolean {
  return hayCambios && pestana !== 'DATOS';
}

/** Nota «Tienes cambios sin guardar en Datos · Ir a Datos» en las demás pestañas. */
export function mostrarNotaSinGuardarCuenta(hayCambios: boolean, pestana: PestanaCuenta): boolean {
  return hayCambios && pestana !== 'DATOS';
}

/**
 * Versión que debe enviar el «Guardar» de Datos: la cuenta tiene UNA `row_version` (PD-1) y cada cambio de «Podrá» la sube.
 * `deCapacidades` es la que devolvió el servidor tras el último cambio de «Podrá» (null si no hubo).
 */
export function versionVigente(deFicha: number, deCapacidades: number | null | undefined): number {
  return deCapacidades != null && deCapacidades > deFicha ? deCapacidades : deFicha;
}
