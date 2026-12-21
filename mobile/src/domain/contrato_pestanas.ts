// ============================================================
// GAPTO MOBILE 2027
// Fichero: contrato_pestanas.ts
// Ruta: mobile/src/domain/contrato_pestanas.ts
// Descripción: Lógica pura del detalle del contrato con pestañas Resumen · Personas · Condiciones · Fianza (decisión 17bl; lámina 17bi v0.1 validada). Las cuatro pestañas, la
//   regla del pie fijo según el estado del contrato (acción principal + «Más»; sin «Guardar»: ninguna pestaña edita) y el resumen del estado de la fianza que se lee de la
//   ficha de fianza (solo lectura). La regla del pie respeta la de hoy: con la renta asociada y registrada manda su bloque («Prorrogar un año» / «Terminar»), y el pie no
//   inventa acciones. Todo es cliente: no hay servidor ni DDL nuevos.
// Versión: 0.1.0 (F06 1221 UI-1221B T3 · decisión 17bl)
// Versión: 0.2.0 (F06 1221 CLI-17BU · decisión 17bu-3): `resumenRenta`: «Renta mensual» del Resumen, solo con la renta registrada y en estado OK (dato que el cliente de rentas ya recibe; sin servidor ni DDL).
// ============================================================

import type { ContratoDetalle } from '../api/contratos';
import type { FichaFianza } from '../api/fianza';
import type { RentaContrato } from '../api/rentas';
import { formatearEur } from './importe';

export type PestanaContrato = 'RESUMEN' | 'PERSONAS' | 'CONDICIONES' | 'FIANZA';

export const PESTANAS_CONTRATO: readonly { valor: PestanaContrato; etiqueta: string }[] = [
  { valor: 'RESUMEN', etiqueta: 'Resumen' },
  { valor: 'PERSONAS', etiqueta: 'Personas' },
  { valor: 'CONDICIONES', etiqueta: 'Condiciones' },
  { valor: 'FIANZA', etiqueta: 'Fianza' },
];

export const TEXTO_CONTRATO_SIN_EDITAR =
  'Los datos del contrato no se editan aquí: se cambian con acciones (prorrogar, cambio de inquilino, terminar), cada una con su propia pantalla.';
export const TEXTO_FIANZA_ABRIR_AYUDA = 'La pantalla de la fianza (depósito, recuperación, devolución) es la de siempre; esta pestaña solo resume su estado.';
export const TEXTO_FIANZA_NO_LEIDA = 'No se pudo leer el estado de la fianza. Ábrela para verlo.';
export const TEXTO_BORRADOR_BANDA = 'Contrato en borrador. Faltan datos para firmarlo. Revísalo y pulsa «Completar y firmar».';

/** Qué lleva el pie fijo de un contrato (null = sin pie ni «Más»). */
export type PieContrato =
  | { tipo: 'BORRADOR' }
  | { tipo: 'ABIERTO'; conSucesor: boolean; terminable: boolean };

/** Hoja de contrato firmado y sin fin real (los dos casos que hoy muestran acciones). */
export const esAbierto = (ct: ContratoDetalle): boolean => ct.estado_documental === 'FORMALIZADO' && ct.fecha_fin_real === null;

/**
 * Regla del pie (17bi, C1/C5/C7): borrador → «Completar y firmar» + «Cancelar borrador»; firmado y abierto → «Prorrogar» + «Más»
 * (cambio de inquilino solo en habitaciones; terminar, o su explicación si está bloqueada); terminado o cancelado → sin pie.
 * Con la renta asociada y registrada (`conRentas && renta_registrada`) manda el bloque de la renta y el pie no ofrece nada.
 */
export function pieDeContrato(ct: ContratoDetalle, conRentas: boolean, hayOnSucesor: boolean): PieContrato | null {
  if (ct.estado_documental === 'BORRADOR') return { tipo: 'BORRADOR' };
  if (esAbierto(ct) && !(conRentas && ct.renta_registrada)) {
    return { tipo: 'ABIERTO', conSucesor: ct.tipo === 'HABITACION' && hayOnSucesor, terminable: ct.terminable.terminable };
  }
  return null;
}

/** Línea de resumen de personas de la pestaña Resumen: «Ana Prueba · inquilino principal» y cuántas hay. */
export function resumenPersonas(ct: Pick<ContratoDetalle, 'personas'>): { principal: string | null; total: number } {
  const vigentes = ct.personas.filter((x) => x.vigente_hasta === null);
  const inq = vigentes.find((x) => x.rol === 'INQUILINO' && x.principal) ?? vigentes.find((x) => x.rol === 'INQUILINO') ?? vigentes[0] ?? null;
  const nombre = inq ? (inq.actor.yo ? 'Tú' : inq.actor.nombre ?? 'Persona') : null;
  return { principal: inq && nombre ? `${nombre} · ${inq.rol === 'INQUILINO' ? (inq.principal ? 'inquilino principal' : 'inquilino') : 'persona del contrato'}` : null, total: vigentes.length };
}

/** Resumen de la fianza a partir de su ficha (solo lectura; nada de cifras inventadas). */
export function resumenFianza(f: FichaFianza | null): { estado: string; importe: string | null; fecha: string | null } | null {
  if (!f) return null;
  const imp = f.fianza?.importe ? formatearEur(f.fianza.importe) : null;
  const fecha = f.fianza?.fecha ?? null;
  switch (f.par) {
    case 'AUSENCIA_LEGITIMA': return { estado: 'Sin fianza', importe: null, fecha: null };
    case 'FIANZA_SIN_DEPOSITO': return { estado: 'Recibida · sin depositar', importe: imp, fecha };
    case 'DEPOSITO_VIVO': return { estado: 'Recibida y depositada', importe: imp, fecha };
    case 'RECUPERACION_TERMINADA': return { estado: 'Recuperada', importe: imp, fecha };
    default: return { estado: 'Los datos de la fianza no cuadran', importe: null, fecha: null };
  }
}

/** «Renta mensual» del Resumen (17bu-3): el importe de la regla de renta, solo si la renta está en estado OK; si no, null (no se inventa nada). */
export function resumenRenta(r: Pick<RentaContrato, 'estado_renta' | 'regla'> | null): string | null {
  if (!r || r.estado_renta !== 'OK' || !r.regla) return null;
  return formatearEur(r.regla.importe);
}
