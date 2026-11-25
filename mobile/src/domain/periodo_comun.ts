// ============================================================
// GAPTO MOBILE 2027
// Fichero: periodo_comun.ts
// Ruta: mobile/src/domain/periodo_comun.ts
// Descripción: Lógica pura del formato común «Buscador y periodo» (BUS-PER v0.4), del selector de mes por año (SEL-MES,
//   PEND v0.4 B7 y DAY-MES v0.2 D2) y de la hoja de fechas exactas (BUS-PER E3b/E3c): textos de los chips («Oct 2026»,
//   «3–17 oct», «28 dic – 5 ene»), del resumen («3–17 oct 2026 · 15 días»), recuento por mes, meses elegibles (con recuento:
//   solo los que tienen algo; sin recuento: hasta el mes en curso), calendario lunes-domingo y el tramo de dos toques
//   (el primero marca «Desde», el segundo «Hasta»; si el segundo es anterior, se ordenan). Solo presentación y filtrado en
//   el cliente: nunca escribe ni decide nada del servidor.
// Versión: 0.1.0 (F06 T6 · tandas 2-3)
// ============================================================

export const MESES_CORTOS = ['ene', 'feb', 'mar', 'abr', 'may', 'jun', 'jul', 'ago', 'sep', 'oct', 'nov', 'dic'] as const;
export const MESES_CHIP = ['Ene', 'Feb', 'Mar', 'Abr', 'May', 'Jun', 'Jul', 'Ago', 'Sep', 'Oct', 'Nov', 'Dic'] as const;
export const MESES_LARGOS = ['enero', 'febrero', 'marzo', 'abril', 'mayo', 'junio', 'julio', 'agosto', 'septiembre', 'octubre', 'noviembre', 'diciembre'] as const;

/** 'YYYY-MM' de una fecha ISO (o de un año y un mes 1..12). */
export const claveMes = (anio: number, mes: number) => `${anio}-${String(mes).padStart(2, '0')}`;
export const claveMesIso = (iso: string) => iso.slice(0, 7);

/** «Oct 2026» (chip del mes elegido). */
export const etiquetaChipMes = (anio: number, mes: number) => `${MESES_CHIP[mes - 1]} ${anio}`;
/** «Octubre 2026» (resumen). */
export const etiquetaLargaMes = (anio: number, mes: number) => `${MESES_LARGOS[mes - 1][0].toUpperCase()}${MESES_LARGOS[mes - 1].slice(1)} ${anio}`;

const partes = (iso: string) => ({ a: Number(iso.slice(0, 4)), m: Number(iso.slice(5, 7)), d: Number(iso.slice(8, 10)) });

/** Chip de fechas exactas: «3–17 oct», «28 sep – 5 oct» o, si cruza años, «28 dic – 5 ene». */
export function etiquetaChipFechas(desde: string, hasta: string): string {
  const d = partes(desde);
  const h = partes(hasta);
  if (d.a === h.a && d.m === h.m) return d.d === h.d ? `${d.d} ${MESES_CORTOS[d.m - 1]}` : `${d.d}–${h.d} ${MESES_CORTOS[h.m - 1]}`;
  return `${d.d} ${MESES_CORTOS[d.m - 1]} – ${h.d} ${MESES_CORTOS[h.m - 1]}`;
}

/** Resumen del tramo con el año: «3–17 oct 2026», «28 dic 2026 – 5 ene 2027». */
export function textoTramo(desde: string, hasta: string): string {
  const d = partes(desde);
  const h = partes(hasta);
  if (d.a !== h.a) return `${d.d} ${MESES_CORTOS[d.m - 1]} ${d.a} – ${h.d} ${MESES_CORTOS[h.m - 1]} ${h.a}`;
  return `${etiquetaChipFechas(desde, hasta)} ${h.a}`;
}

/** Días naturales del tramo, ambos incluidos. */
export function diasTramo(desde: string, hasta: string): number {
  const a = Date.UTC(partes(desde).a, partes(desde).m - 1, partes(desde).d);
  const b = Date.UTC(partes(hasta).a, partes(hasta).m - 1, partes(hasta).d);
  return Math.round((b - a) / 86400000) + 1;
}

/** ISO desplazado `n` días (sin husos: aritmética de calendario). */
export function sumarDias(iso: string, n: number): string {
  const p = partes(iso);
  const t = new Date(Date.UTC(p.a, p.m - 1, p.d + n));
  return t.toISOString().slice(0, 10);
}

/** Recuento por mes ('YYYY-MM' → n) de una lista de fechas ISO; las nulas no cuentan. */
export function recuentoPorMes(fechas: (string | null | undefined)[]): Record<string, number> {
  const r: Record<string, number> = {};
  for (const f of fechas) if (f) r[claveMesIso(f)] = (r[claveMesIso(f)] ?? 0) + 1;
  return r;
}

/**
 * SEL-MES: un mes se puede elegir si tiene recuento > 0; sin recuentos (`null`), si no es futuro. Los futuros nunca, salvo
 * que tengan recuento (Pendientes puede tener vencimientos futuros).
 */
export function mesElegible(anio: number, mes: number, hoyIso: string, recuentos: Record<string, number> | null): boolean {
  const k = claveMes(anio, mes);
  if (recuentos) return (recuentos[k] ?? 0) > 0;
  return k <= claveMesIso(hoyIso);
}

/** Semanas del mes, de lunes a domingo; `null` = hueco antes del día 1 o después del último. */
export function calendarioMes(anio: number, mes: number): (string | null)[][] {
  const primero = new Date(Date.UTC(anio, mes - 1, 1));
  const dias = new Date(Date.UTC(anio, mes, 0)).getUTCDate();
  const hueco = (primero.getUTCDay() + 6) % 7; // lunes = 0
  const celdas: (string | null)[] = [...Array(hueco).fill(null), ...Array.from({ length: dias }, (_, i) => `${claveMes(anio, mes)}-${String(i + 1).padStart(2, '0')}`)];
  while (celdas.length % 7 !== 0) celdas.push(null);
  return Array.from({ length: celdas.length / 7 }, (_, w) => celdas.slice(w * 7, w * 7 + 7));
}

export type Tramo = { desde: string | null; hasta: string | null; editando: 'DESDE' | 'HASTA' };

/** Un toque en el calendario: el primero marca «Desde» (y borra «Hasta»); el segundo, «Hasta» (si es anterior, se ordenan). */
export function tocarDia(t: Tramo, iso: string): Tramo {
  if (t.editando === 'DESDE' || !t.desde) return { desde: iso, hasta: null, editando: 'HASTA' };
  return iso < t.desde ? { desde: iso, hasta: t.desde, editando: 'DESDE' } : { desde: t.desde, hasta: iso, editando: 'DESDE' };
}

/** Mes y año desplazados `n` meses. */
export function desplazarMes(anio: number, mes: number, n: number): { anio: number; mes: number } {
  const total = anio * 12 + (mes - 1) + n;
  return { anio: Math.floor(total / 12), mes: (total % 12) + 1 };
}
