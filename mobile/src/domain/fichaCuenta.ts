// ============================================================
// GAPTO MOBILE 2027
// Fichero: fichaCuenta.ts
// Ruta: mobile/src/domain/fichaCuenta.ts
// Descripción: Lógica pura de la ficha de cuenta con pestañas (Ajustes › Cuentas › Editar; decisión 17bf, lámina 17be v0.1, SHA-256 787816be…b13eb548: «Editar cuenta, Podrá e Historial se unen en una ficha con pestañas Datos · Podrá · Historial»). El pie fijo con solo «Guardar» únicamente existe en Datos (Podrá guarda por sí solo, con su hoja de confirmación por interruptor; Historial es consulta). Los cambios sin guardar de Datos se conservan al cambiar de pestaña y se señalan (punto ámbar en Datos y nota «Ir a Datos» en las demás). La versión de la cuenta es UNA (PD-1): un cambio de «Podrá» la sube y el «Guardar» de Datos debe enviar la vigente (`versionVigente`). Sin estado ni E/S.
// Versión: 0.1.0 (F06 1221 PIES-FIJOS-17bf)
// Versión: 0.2.0 (F06 1221 PEST-4 · decisión 17bp-a): el ALTA de cuenta usa el formato de la ficha con pestañas Datos · Podrá (`PESTANAS_ALTA_CUENTA`); Historial solo existe en la ficha de una cuenta ya creada (`PESTANAS_CUENTA`) y «Condiciones» es de F07 y NO está (ver `PESTANAS_ALTA_CUENTA`). El pie «Crear cuenta» solo en Datos (`mostrarPieCrearCuenta`).
// ============================================================

export type PestanaCuenta = 'DATOS' | 'PODRA' | 'HISTORIAL';

export const PESTANAS_CUENTA: readonly { valor: PestanaCuenta; etiqueta: string }[] = [
  { valor: 'DATOS', etiqueta: 'Datos' },
  { valor: 'PODRA', etiqueta: 'Podrá' },
  { valor: 'HISTORIAL', etiqueta: 'Historial' },
];

export type PestanaAlta = 'DATOS' | 'PODRA';

/**
 * Pestañas del ALTA de cuenta (17bp-a): Datos · Podrá. NO incluye Historial (solo en la ficha de una cuenta ya creada) ni «Condiciones» (F07: no se implementa ni se muestra).
 * Para añadir «Condiciones» cuando toque F07: (1) ampliar `PestanaAlta` con 'CONDICIONES' y añadir `{ valor: 'CONDICIONES', etiqueta: 'Condiciones' }` a esta lista, tras Podrá;
 * (2) pintar su cuerpo en NuevaCuentaScreen (`pest === 'CONDICIONES'`) y, si procede, en la ficha (`PESTANAS_CUENTA`, antes de Historial); (3) `SelectorPestanas` ya hereda la regla
 * de 4 pestañas (una fila, mismo ancho, 12 px) en cuanto una ficha llegue a 4; con 3 conserva su aspecto. El pie «Crear cuenta» seguirá solo en Datos (`mostrarPieCrearCuenta`).
 */
export const PESTANAS_ALTA_CUENTA: readonly { valor: PestanaAlta; etiqueta: string }[] = [
  { valor: 'DATOS', etiqueta: 'Datos' },
  { valor: 'PODRA', etiqueta: 'Podrá' },
];

/** Pie fijo «Crear cuenta» del alta: solo en Datos (como hoy; Podrá solo prepara las capacidades del borrador). */
export function mostrarPieCrearCuenta(pestana: PestanaAlta): boolean {
  return pestana === 'DATOS';
}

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
