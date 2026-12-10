// ============================================================
// GAPTO MOBILE 2027
// Fichero: edicionSecuencial.ts
// Ruta: mobile/src/domain/edicionSecuencial.ts
// Descripción: «Guardar» de «Editar» en Categorías y Clasificaciones (F06 0912K; contrato CAT-CLAS v0.1 U-02, U-03 y
//   U-04; lámina v0.6 A6, A8, A9 y B4; decisión 09k-2: «Guardar» NO es atómico). Plan y ejecución puros:
//   - solo los campos cambiados, SIEMPRE en el orden mover → renombrar → ámbito (y, en Categorías, la vivienda de la
//     lámina A6 al final: anotado en el handoff como extensión del orden, sin orden fijado por el contrato);
//   - cada orden usa el `row_version` que devolvió la anterior (propagación);
//   - ante el PRIMER rechazo definitivo se para: se devuelve lo guardado y lo que falta (la hoja reconstruye su base
//     con lo confirmado, A9); ante INDETERMINADO se para y la pantalla relee antes de nada; sin compensaciones;
//   - un paso puede cancelarse (la confirmación de ámbito, U-04): lo ya guardado queda guardado.
// Versión: 0.1.0 (F06 0912K CAT-CLAS, implementación a riesgo; decisión 09w)
// Versión: 0.1.1 (F06 0912K): textos del guardado a medias alineados con la lámina v0.6 A9.
// ============================================================

export type PasoEdicion = 'MOVER' | 'RENOMBRAR' | 'AMBITO' | 'VIVIENDA';

export const ORDEN_PASOS: readonly PasoEdicion[] = ['MOVER', 'RENOMBRAR', 'AMBITO', 'VIVIENDA'];

export interface CamposEdicion {
  parent_id: string | null;
  nombre: string;
  ambito?: string;
  asociada_vivienda?: boolean;
}

const CAMPO: Record<PasoEdicion, keyof CamposEdicion> = {
  MOVER: 'parent_id', RENOMBRAR: 'nombre', AMBITO: 'ambito', VIVIENDA: 'asociada_vivienda',
};

/** Pasos necesarios (solo los campos cambiados) en el orden fijo U-02. */
export function planEdicion(base: CamposEdicion, editado: CamposEdicion): PasoEdicion[] {
  return ORDEN_PASOS.filter((paso) => {
    const campo = CAMPO[paso];
    if (editado[campo] === undefined) return false;
    const a = base[campo];
    const b = editado[campo];
    return paso === 'RENOMBRAR' ? String(a ?? '').trim() !== String(b ?? '').trim() : a !== b;
  });
}

/** Respuesta mínima de una orden: la de `Respuesta<T>` del cliente con el `row_version` nuevo, o la cancelación. */
export type RespuestaPaso =
  | { tipo: 'OK'; rowVersion: number }
  | { tipo: 'RECHAZADO'; codigo: string; mensaje: string; detalle?: Record<string, unknown> }
  | { tipo: 'INDETERMINADO'; mensaje: string }
  | { tipo: 'CANCELADO' };

export type ResultadoEdicion =
  | { estado: 'COMPLETO'; hechos: PasoEdicion[]; rowVersion: number }
  | { estado: 'RECHAZADO'; hechos: PasoEdicion[]; fallido: PasoEdicion; faltan: PasoEdicion[]; codigo: string; mensaje: string;
      detalle?: Record<string, unknown>; rowVersion: number }
  | { estado: 'INDETERMINADO'; hechos: PasoEdicion[]; enCurso: PasoEdicion; faltan: PasoEdicion[]; rowVersion: number }
  | { estado: 'CANCELADO'; hechos: PasoEdicion[]; cancelado: PasoEdicion; faltan: PasoEdicion[]; rowVersion: number };

/** Ejecuta los pasos EN SERIE. `ejecutar(paso, rowVersion)` envía UNA orden con la versión recibida. */
export async function ejecutarEdicion(
  pasos: readonly PasoEdicion[],
  rowVersionInicial: number,
  ejecutar: (paso: PasoEdicion, rowVersion: number) => Promise<RespuestaPaso>,
): Promise<ResultadoEdicion> {
  let rowVersion = rowVersionInicial;
  const hechos: PasoEdicion[] = [];
  for (let i = 0; i < pasos.length; i++) {
    const paso = pasos[i];
    const r = await ejecutar(paso, rowVersion);
    const faltan = pasos.slice(i + 1);
    if (r.tipo === 'OK') {
      rowVersion = r.rowVersion;
      hechos.push(paso);
      continue;
    }
    if (r.tipo === 'INDETERMINADO') return { estado: 'INDETERMINADO', hechos, enCurso: paso, faltan, rowVersion };
    if (r.tipo === 'CANCELADO') return { estado: 'CANCELADO', hechos, cancelado: paso, faltan, rowVersion };
    return { estado: 'RECHAZADO', hechos, fallido: paso, faltan, codigo: r.codigo, mensaje: r.mensaje, detalle: r.detalle, rowVersion };
  }
  return { estado: 'COMPLETO', hechos, rowVersion };
}

// Textos de la lámina v0.6 A9: «✓ La ubicación se ha actualizado. No se ha podido cambiar el nombre: … Puedes corregirlo y volver a guardar.»
const HECHO: Record<PasoEdicion, string> = {
  MOVER: 'La ubicación se ha actualizado.', RENOMBRAR: 'El nombre se ha actualizado.', AMBITO: 'El ámbito se ha actualizado.',
  VIVIENDA: 'La asociación a vivienda se ha actualizado.',
};

const NO_HECHO: Record<PasoEdicion, string> = {
  MOVER: 'No se ha podido cambiar la ubicación', RENOMBRAR: 'No se ha podido cambiar el nombre', AMBITO: 'No se ha podido cambiar el ámbito',
  VIVIENDA: 'No se ha podido cambiar la asociación a vivienda',
};

const minuscula = (s: string) => (s ? s.charAt(0).toLowerCase() + s.slice(1) : s);

/** A9: qué quedó aplicado y qué no (texto de la hoja tras un guardado a medias). */
export function textoGuardadoAMedias(
  r: Exclude<ResultadoEdicion, { estado: 'COMPLETO' }>,
  d: { motivo?: string },
): { hecho: string | null; pendiente: string } {
  const hecho = r.hechos.length ? `✓ ${r.hechos.map((p) => HECHO[p]).join(' ')}` : null;
  const resto = r.faltan.length ? ' Lo demás no se ha aplicado.' : '';
  if (r.estado === 'RECHAZADO') return { hecho, pendiente: `${NO_HECHO[r.fallido]}: ${minuscula(d.motivo ?? r.mensaje)} Puedes corregirlo y volver a guardar.${resto}` };
  if (r.estado === 'CANCELADO') return { hecho, pendiente: `${NO_HECHO[r.cancelado]}: lo has cancelado.${resto}` };
  return { hecho, pendiente: `No se ha podido confirmar el último cambio. Vuelve a cargar antes de repetirlo.${resto}` };
}
