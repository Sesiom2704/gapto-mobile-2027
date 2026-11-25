// ============================================================
// GAPTO MOBILE 2027
// Fichero: pendientes_filtro.ts
// Ruta: mobile/src/domain/pendientes_filtro.ts
// Descripción: Pendientes con buscador y periodo (lámina PEND v0.4 B1–B7 con el formato BUS-PER v0.4). Todo sale de lo que
//   la app ya lee (GET /v1/previsiones/pendientes): sin lectura nueva. Funciones puras:
//   - fecha de vencimiento de una fila (la de la cuota si la hay; si no, el final y luego el inicio de la ventana);
//   - periodo: «Últimos 30 días» (por defecto: vencimiento desde hoy − 30 días), «Todo», un mes (por fecha de vencimiento) o
//     fechas exactas; las filas sin fecha solo se ven en «Todo»;
//   - búsqueda por concepto, tercero o categoría (sin tildes ni mayúsculas); al buscar, el periodo pasa a «Todo»;
//   - filtro por naturaleza (tocar «Por pagar» o «Por cobrar»);
//   - aviso de vencidas anteriores al periodo («Hay N vencidas anteriores (desde …)»);
//   - agrupación de las cuotas de una misma financiación en una fila («8 cuotas vencidas · desde el 15 mar»), cuyo recuento
//     es exactamente el de sus filas.
//   La cabecera («Por pagar», «Por cobrar») no se filtra nunca: es el total del servidor.
// Versión: 0.1.0 (F06 T6 · tandas 2-3)
// ============================================================

import type { FilaPrevision, ImportePorNaturaleza, NaturalezaPrevision } from '../api/cliente';
import { formatearEur } from './importe';
import { claveMes, claveMesIso, etiquetaLargaMes, MESES_CORTOS, sumarDias, textoTramo } from './periodo_comun';

export type PeriodoPendientes =
  | { tipo: 'ATAJO'; clave: 'U30' | 'TODO' }
  | { tipo: 'MES'; anio: number; mes: number }
  | { tipo: 'FECHAS'; desde: string; hasta: string };

export const ATAJOS_PENDIENTES = [{ clave: 'U30', etiqueta: 'Últimos 30 días' }, { clave: 'TODO', etiqueta: 'Todo' }] as const;
export const PERIODO_PENDIENTES_INICIAL: PeriodoPendientes = { tipo: 'ATAJO', clave: 'U30' };
export const NOTA_MES_PENDIENTES = 'Por mes de vencimiento. Solo se pueden elegir los meses con algo pendiente.';

const sinTildes = (t: string) => t.normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase();

/** Fecha de vencimiento de la fila: la de la cuota, o el final de la ventana, o su inicio; null = sin fecha. */
export function fechaVencimiento(f: FilaPrevision): string | null {
  return f.cuota?.fecha_vencimiento ?? f.fecha_hasta ?? f.fecha_desde ?? null;
}

/** Primer día del periodo (null = sin límite inferior: «Todo»). */
export function inicioPeriodo(per: PeriodoPendientes, hoyIso: string): string | null {
  if (per.tipo === 'ATAJO') return per.clave === 'U30' ? sumarDias(hoyIso, -30) : null;
  if (per.tipo === 'MES') return `${claveMes(per.anio, per.mes)}-01`;
  return per.desde;
}

export function enPeriodo(fecha: string | null, per: PeriodoPendientes, hoyIso: string): boolean {
  if (per.tipo === 'ATAJO' && per.clave === 'TODO') return true;
  if (!fecha) return false;
  if (per.tipo === 'ATAJO') return fecha >= sumarDias(hoyIso, -30);
  if (per.tipo === 'MES') return claveMesIso(fecha) === claveMes(per.anio, per.mes);
  return fecha >= per.desde && fecha <= per.hasta;
}

export function coincideBusqueda(f: FilaPrevision, q: string): boolean {
  const t = sinTildes(q.trim());
  if (!t) return true;
  return sinTildes([f.concepto, f.tercero?.nombre, f.categoria?.nombre, f.categoria?.ruta].filter(Boolean).join(' ')).includes(t);
}

export function textoPeriodoPendientes(per: PeriodoPendientes): string {
  if (per.tipo === 'ATAJO') return per.clave === 'U30' ? 'Últimos 30 días' : 'Todo';
  if (per.tipo === 'MES') return etiquetaLargaMes(per.anio, per.mes);
  return textoTramo(per.desde, per.hasta);
}

/** «15 mar» (día y mes corto). */
const diaMes = (iso: string) => `${Number(iso.slice(8, 10))} ${MESES_CORTOS[Number(iso.slice(5, 7)) - 1]}`;

export interface VistaPendientes {
  /** Filas visibles por sección, ya filtradas. */
  vencidas: FilaPrevision[];
  parciales: FilaPrevision[];
  sinFecha: FilaPrevision[];
  n: number;
  /** Vencidas anteriores al periodo (con el filtro de naturaleza y sin búsqueda); null si no hay o si el periodo es «Todo». */
  anteriores: { n: number; desde: string } | null;
}

export function vistaPendientes(
  secciones: { vencidas: FilaPrevision[]; con_pago_parcial: FilaPrevision[]; sin_fecha: FilaPrevision[] },
  o: { periodo: PeriodoPendientes; busqueda: string; naturaleza: NaturalezaPrevision | null; hoyIso: string },
): VistaPendientes {
  // Al buscar, el periodo pasa a «Todo» (B2: que no se escape nada).
  const per: PeriodoPendientes = o.busqueda.trim() ? { tipo: 'ATAJO', clave: 'TODO' } : o.periodo;
  const pasa = (f: FilaPrevision) => (o.naturaleza === null || f.naturaleza === o.naturaleza) && coincideBusqueda(f, o.busqueda)
    && enPeriodo(fechaVencimiento(f), per, o.hoyIso);
  const vencidas = secciones.vencidas.filter(pasa);
  const parciales = secciones.con_pago_parcial.filter(pasa);
  const sinFecha = secciones.sin_fecha.filter(pasa);
  const inicio = inicioPeriodo(per, o.hoyIso);
  let anteriores: VistaPendientes['anteriores'] = null;
  if (inicio) {
    const antes = secciones.vencidas.filter((f) => (o.naturaleza === null || f.naturaleza === o.naturaleza) && (fechaVencimiento(f) ?? '9999') < inicio);
    if (antes.length > 0) anteriores = { n: antes.length, desde: antes.map((f) => fechaVencimiento(f)!).sort()[0] };
  }
  return { vencidas, parciales, sinFecha, n: vencidas.length + parciales.length + sinFecha.length, anteriores };
}

/** «Hay 14 vencidas anteriores (desde el 15 mar)» (con «por pagar»/«por cobrar» si se filtra). */
export function textoAnteriores(a: { n: number; desde: string }, naturaleza: NaturalezaPrevision | null): string {
  const que = naturaleza === 'POR_PAGAR' ? ' por pagar' : naturaleza === 'POR_COBRAR' ? ' por cobrar' : '';
  return `Hay ${a.n} ${a.n === 1 ? 'vencida anterior' : 'vencidas anteriores'}${que} (desde el ${diaMes(a.desde)})`;
}

/** Recuentos de SEL-MES: por mes de vencimiento, con el filtro de naturaleza. */
export function recuentosPendientes(filas: FilaPrevision[], naturaleza: NaturalezaPrevision | null): Record<string, number> {
  const r: Record<string, number> = {};
  for (const f of filas) {
    if (naturaleza !== null && f.naturaleza !== naturaleza) continue;
    const v = fechaVencimiento(f);
    if (v) r[claveMesIso(v)] = (r[claveMesIso(v)] ?? 0) + 1;
  }
  return r;
}

export type ElementoLista =
  | { tipo: 'FILA'; fila: FilaPrevision }
  | { tipo: 'GRUPO'; clave: string; filas: FilaPrevision[]; desde: string | null; total: string | null; desconocidos: number };

/** B4: las cuotas de una misma financiación (dos o más) se juntan en una fila; el resto, tal cual y en su orden. */
export function agruparCuotas(filas: FilaPrevision[]): ElementoLista[] {
  const porFin = new Map<string, FilaPrevision[]>();
  for (const f of filas) {
    const id = f.cuota?.financiacion_id;
    if (id) porFin.set(id, [...(porFin.get(id) ?? []), f]);
  }
  const hechos = new Set<string>();
  const out: ElementoLista[] = [];
  for (const f of filas) {
    const id = f.cuota?.financiacion_id;
    const grupo = id ? porFin.get(id)! : null;
    if (!id || !grupo || grupo.length < 2) { out.push({ tipo: 'FILA', fila: f }); continue; }
    if (hechos.has(id)) continue;
    hechos.add(id);
    const fechas = grupo.map(fechaVencimiento).filter((x): x is string => !!x).sort();
    const conImporte = grupo.filter((x) => x.importe_esperado !== null);
    const cent = conImporte.reduce((s, x) => s + Math.round(Number(x.queda ?? x.importe_esperado) * 100), 0);
    out.push({ tipo: 'GRUPO', clave: id, filas: grupo, desde: fechas[0] ?? null, total: conImporte.length ? (cent / 100).toFixed(2) : null, desconocidos: grupo.length - conImporte.length });
  }
  return out;
}

/** Título de un grupo: «Hipoteca · 8 cuotas vencidas» y detalle «desde el 15 mar». */
export function textoGrupo(g: Extract<ElementoLista, { tipo: 'GRUPO' }>, vencidas: boolean): { titulo: string; detalle: string } {
  const base = g.filas[0].concepto.split('·').slice(1).join('·').trim() || 'Financiación';
  return {
    titulo: `${base} · ${g.filas.length} cuotas${vencidas ? ' vencidas' : ''}`,
    detalle: g.desde ? `desde el ${diaMes(g.desde)}` : 'sin fecha',
  };
}

/** Cabecera B1: importe en una línea («26.530,68 €»), «aprox. · N previsiones» y «y N sin importe» aparte. */
export function cabeceraNaturaleza(n: ImportePorNaturaleza, tipo: 'POR_PAGAR' | 'POR_COBRAR'): { importe: string; linea: string; sinImporte: string | null } {
  const importe = n.n === 0 ? formatearEur('0.00') : n.importe === null ? 'Desconocido' : `${tipo === 'POR_COBRAR' ? '+' : ''}${formatearEur(n.importe)}`;
  const conImporte = n.n - n.desconocidos;
  const linea = n.n === 0 ? 'Nada pendiente' : `aprox. · ${conImporte} ${conImporte === 1 ? 'previsión' : 'previsiones'}`;
  return { importe, linea, sinImporte: n.desconocidos > 0 ? `y ${n.desconocidos} sin importe` : null };
}
