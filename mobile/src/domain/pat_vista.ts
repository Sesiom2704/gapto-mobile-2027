// ============================================================
// GAPTO MOBILE 2027
// Fichero: pat_vista.ts
// Ruta: mobile/src/domain/pat_vista.ts
// Descripción: Lógica pura de presentación de B3-UI · Patrimonio y Mis deudas (lámina F06-06 PAT v0.18, A–E; contrato tanda A v0.2.2 §A3.2 bis y §A3.3; C-03; decisiones 04h, 04i y 09r). Guardas de presentación (cada una con su mutante en scripts/dev/mutantes_b3ui.py):
//   G-01 una cifra sin importe (DESCONOCIDO, NO_APLICA o null) se escribe «—» con su causa, nunca «0,00 €» (C-03);
//   G-02 un agregado PARCIAL se rotula «Subtotal conocido» con la etiqueta «parcial» y su causa;
//   G-03 MAS_ADELANTE dice «Más adelante» con su causa (PAT-D, tren 2; tarjeta hasta F07), atenuado y sin importe;
//   G-04 la base elige la cifra: Mi parte lee `mi_parte`, Total lee `total` (nunca la parte como total ni al revés);
//   G-05 la tarjeta de crédito (no incluida) se lista aparte como «No incluida» y no suma;
//   G-06 la serie calculada se rotula como tal y un hueco (sin importe) queda como hueco: ni 0 ni interpolado;
//   G-07 ordenar deja al final lo que no tiene dato, nunca como 0;
//   G-08 un porcentaje solo sale de dos cifras conocidas de la misma base; denominador 0: «No aplica».
// Sin I/O: todo sale de lo que devuelve el servidor. Los textos de causa traducen los códigos de motivo de
// `backend/app/patrimonio/vistas/*.py`; un código no previsto se dice «Falta un dato» (nunca se oculta).
// Versión: 0.1.0 (F06 TU-F06 B3-UI, rama b3-ui-pat; mandato de auditoría y B3-UI v1.0, PARTE 2; decisión 13g)
// Versión: 0.2.0 (F06 S-AUD-1 fase 2 · B3 · O-E4-01, AJ-C33-11; decisión 13p-3): la causa de «no exhaustivo» es genérica (SALDOS_NO_EXPUESTOS, «Hay saldos que aún no se muestran.»): el texto ya no dice que son de rentas y se retira OCULTA_POR_EXPOSICION_DE_RENTAS, que el servidor ya no envía.
// Versión: 0.3.0 (F06 1220 UI · diagnóstico 17z): `textoMotivo`/`causa`/`queFalta` aceptan la fecha de la foto y sustituyen «en esa fecha» por «el dd-mm-aaaa» (el mensaje decía «esa fecha» sin decir cuál).
// Versión: 0.3.1 (F06 1220 UI · decisión 17ae): `cuotasPagadasDeuda`.
// Versión: 0.3.2 (F06 1220 INTERESES · decisión 17ay-a): causa CUOTA_VENCIDA_SIN_PAGO_REGISTRADO de «Intereses 12 m».
// ============================================================

import type {
  AgregadoPat,
  BasePat,
  ComponentePat,
  DeudaPat,
  EstadoPat,
  FlujoVivienda,
  ImporteEstadoPat,
  NetoPat,
  OcupacionVivienda,
  PuntoSerie,
  SumaPat,
} from '../api/patrimonio_pat';
import { formatearEur } from './importe';

export const TEXTO_BASE: Record<BasePat, string> = { MI_PARTE: 'Mi parte', TOTAL: 'Total' };
export const ROTULO_SUBTOTAL = 'Subtotal conocido';
export const ROTULO_SERIE = 'Serie calculada al pedirla: no es un histórico guardado.';
export const ROTULO_HUECO = 'Sin dato';
export const TEXTO_MAS_ADELANTE = 'Más adelante';
export const TEXTO_NO_INCLUIDA = 'No incluida';
export const SIN_DATO = '—';

/** Causas en una línea (lámina D5: «sin códigos de fase»). */
export const TEXTO_MOTIVO: Record<string, string> = {
  SIN_COMPONENTES: 'Aún no hay nada registrado que sume aquí.',
  PARTICIPACION_DESCONOCIDA: 'No se sabe de quién es en esa fecha.',
  MONEDA_DISTINTA: 'Está en otra moneda y no se suma a los euros.',
  ANTES_DEL_INICIO_DEL_LEDGER: 'La cuenta no tiene movimientos registrados en esa fecha.',
  SALDO_APERTURA_DESCONOCIDO: 'Falta el saldo inicial.',
  SIN_VALORACION_DE_MERCADO: 'Sin valoración.',
  ANTES_DEL_INICIO_DEL_SEGUIMIENTO: 'Antes de que empezaras a seguir esta deuda.',
  CIERRE_SIN_FECHA_ACREDITADA: 'Se cerró sin fecha conocida.',
  TARJETA_FUERA_HASTA_F07: 'Las tarjetas aún no se suman: llegarán más adelante.',
  CUENTA_CERRADA_CON_SALDO: 'Cuenta cerrada con saldo.',
  CRITERIO_DE_INCLUSION_ACTUAL_APLICADO_AL_PASADO: 'Se usa el criterio de hoy para el pasado.',
  HISTORIA_INCOMPLETA_EN_LA_VENTANA: 'Falta historia de pagos en los últimos 12 meses.',
  CUOTA_VENCIDA_SIN_PAGO_REGISTRADO: 'Hay una cuota vencida de la que no consta el pago.',
  SEGUIMIENTO_DESCONOCIDO: 'No se sabe desde cuándo se sigue esta deuda.',
  PAT_D_TREN_2: 'La vivienda de cada deuda llegará más adelante.',
  IMPUTACION_A_VARIAS_VIVIENDAS_SIN_REPARTO: 'Hay un gasto de varias viviendas sin repartir.',
  ATRIBUCION_NO_DISPONIBLE: 'Hay importes sin saber de quién son.',
  ATRIBUCION_PARCIAL: 'Hay importes repartidos solo en parte.',
  HASTA_HOY: 'Hasta hoy.',
  NO_OBSERVADO: 'Es una fecha futura: aún no hay datos.',
  DIAS_SIN_CONFIRMAR_TRAS_FIN_PREVISTO: 'Hay contratos vencidos sin fecha de fin real.',
  SOLAPE_INCOMPATIBLE: 'Hay contratos que se solapan.',
  HABITACION_FUERA_DE_RANGO: 'Hay un contrato de una habitación que no existe.',
  NUMERO_HABITACIONES_NO_ACREDITADO: 'No se sabe cuántas habitaciones tenía antes.',
  SIN_NUMERO_DE_HABITACIONES: 'Falta el número de habitaciones.',
  VENTANA_VACIA: 'No era tuya en este periodo.',
  SALDOS_NO_EXPUESTOS: 'Hay saldos que aún no se muestran.',
  YA_ES_SALDO_DE_UNA_FINANCIACION: 'Ya está en la deuda del préstamo.',
  DENOMINADOR_CERO: 'No aplica: el valor es 0.',
  SIN_VIVIENDAS: 'Ninguna vivienda en este periodo.',
  NO_LLEGA_EN_ESTA_LECTURA: 'Esta pantalla aún no lo recibe.',
};

/** 17z: «2026-12-20» → «20-12-2026» (el formato del pie del Resumen). */
export function fechaCorta(iso: string): string {
  return iso.split('-').reverse().join('-');
}

/** 17z: con la fecha de la foto, «en esa fecha» pasa a «el dd-mm-aaaa»; sin ella, el texto no cambia. */
export function textoMotivo(codigo: string, fecha?: string | null): string {
  const t = TEXTO_MOTIVO[codigo] ?? 'Falta un dato.';
  return fecha ? t.replace(' en esa fecha', ` el ${fechaCorta(fecha)}`) : t;
}

export function causa(motivos: readonly string[] | undefined | null, fecha?: string | null): string | null {
  const lista = Array.from(new Set(motivos ?? []));
  return lista.length === 0 ? null : lista.map((m) => textoMotivo(m, fecha)).join(' ');
}

export type Etiqueta = 'parcial' | 'sin dato' | 'no aplica' | 'más adelante' | 'no incluida' | null;

export interface Cifra {
  texto: string;
  /** null solo si la cifra es conocida y completa. */
  etiqueta: Etiqueta;
  /** «Subtotal conocido» en un PARCIAL (C-03). */
  rotulo: string | null;
  causa: string | null;
  conocida: boolean;
  /** Atenuada (MAS_ADELANTE, NO_APLICA, no incluida). */
  atenuada: boolean;
  /** Valor numérico solo para ordenar y dibujar; null si no hay importe. Nunca se muestra. */
  numero: number | null;
}

/** G-01/G-02/G-03: la cifra de un estado con su importe, sin inventar ceros. */
export function cifra(x: { estado: EstadoPat; importe: string | null | undefined; motivos?: readonly string[] | null }): Cifra {
  const c = causa(x.motivos);
  const imp = x.importe ?? null;
  if (x.estado === 'MAS_ADELANTE')
    return { texto: TEXTO_MAS_ADELANTE, etiqueta: 'más adelante', rotulo: null, causa: c, conocida: false, atenuada: true, numero: null };
  if (imp === null) {
    if (x.estado === 'NO_APLICA')
      return { texto: SIN_DATO, etiqueta: 'no aplica', rotulo: null, causa: c, conocida: false, atenuada: true, numero: null };
    return { texto: SIN_DATO, etiqueta: 'sin dato', rotulo: null, causa: c, conocida: false, atenuada: false, numero: null };
  }
  if (x.estado === 'PARCIAL')
    return { texto: formatearEur(imp), etiqueta: 'parcial', rotulo: ROTULO_SUBTOTAL, causa: c, conocida: false, atenuada: false, numero: Number(imp) };
  if (x.estado === 'CONOCIDO')
    return { texto: formatearEur(imp), etiqueta: null, rotulo: null, causa: null, conocida: true, atenuada: false, numero: Number(imp) };
  // Cualquier otro estado con importe (PREVISTO): se dice, pero no se trata como conocido.
  return { texto: formatearEur(imp), etiqueta: 'sin dato', rotulo: null, causa: c, conocida: false, atenuada: false, numero: Number(imp) };
}

export const cifraAgregado = (a: AgregadoPat | null | undefined): Cifra =>
  a ? cifra(a) : cifra({ estado: 'DESCONOCIDO', importe: null, motivos: ['NO_LLEGA_EN_ESTA_LECTURA'] });

/** G-04: la cifra de una base en una Suma (flujos). */
export const cifraSuma = (s: SumaPat | null | undefined, base: BasePat): Cifra =>
  s ? cifra(base === 'TOTAL' ? s.total : s.mi_parte) : cifra({ estado: 'DESCONOCIDO', importe: null, motivos: ['NO_LLEGA_EN_ESTA_LECTURA'] });

/** G-04: el importe de un componente en una base. Un componente sin importe en esa base no es 0. */
export function importeComponente(k: ComponentePat, base: BasePat): string | null {
  if (k.estado !== 'CONOCIDO') return null;
  return base === 'TOTAL' ? k.total : k.mi_parte;
}

export function cifraComponente(k: ComponentePat, base: BasePat): Cifra {
  if (k.estado === 'MAS_ADELANTE') return { ...cifra({ estado: 'MAS_ADELANTE', importe: null, motivos: k.motivos }), texto: TEXTO_NO_INCLUIDA, etiqueta: 'no incluida' };
  const imp = importeComponente(k, base);
  if (imp === null) return cifra({ estado: k.estado === 'NO_APLICA' ? 'NO_APLICA' : 'DESCONOCIDO', importe: null, motivos: k.motivos.length ? k.motivos : ['PARTICIPACION_DESCONOCIDA'] });
  return cifra({ estado: 'CONOCIDO', importe: imp, motivos: [] });
}

/** «50 %», «33,33 %». null → null. */
export function textoPorcentaje(p: string | number | null | undefined): string | null {
  if (p === null || p === undefined || p === '') return null;
  const n = Math.round(Number(p) * 100) / 100;
  if (!Number.isFinite(n)) return null;
  return `${String(n).replace('.', ',')} %`;
}

/** Mi parte / Total solo si no es 100 % tuya (QB1). Participación desconocida: se ofrecen las dos. */
export function muestraSelectorBase(porcentaje: string | null | undefined): boolean {
  if (porcentaje === null || porcentaje === undefined) return true;
  return Number(porcentaje) !== 100;
}

// ------------------------------------------------------------------ periodos (B3/B8; QB2, QB7)
export type ClavePeriodo = 'ESTE_ANIO' | 'ULTIMOS_12' | 'OTRO';
export interface Periodo {
  clave: ClavePeriodo;
  /** Inclusive. */
  desde: string;
  /** Exclusiva (contrato L-PAT-B). */
  hastaExclusiva: string;
  etiqueta: string;
}

const pad = (n: number) => String(n).padStart(2, '0');
const iso = (a: number, m: number, d: number) => `${a}-${pad(m)}-${pad(d)}`;
const diasMes = (a: number, m: number) => new Date(Date.UTC(a, m, 0)).getUTCDate();
function partes(isoFecha: string): [number, number, number] {
  const [a, m, d] = isoFecha.split('-').map(Number);
  return [a, m, d];
}
export function sumarDias(isoFecha: string, n: number): string {
  const [a, m, d] = partes(isoFecha);
  const t = new Date(Date.UTC(a, m - 1, d + n));
  return iso(t.getUTCFullYear(), t.getUTCMonth() + 1, t.getUTCDate());
}
/** Aritmética de calendario con recorte al último día válido (29-02 − 12 meses = 28-02). */
export function restarMeses(isoFecha: string, n: number): string {
  const [a, m, d] = partes(isoFecha);
  const total = a * 12 + (m - 1) - n;
  const na = Math.floor(total / 12);
  const nm = (total % 12) + 1;
  return iso(na, nm, Math.min(d, diasMes(na, nm)));
}

const MESES = ['ene', 'feb', 'mar', 'abr', 'may', 'jun', 'jul', 'ago', 'sep', 'oct', 'nov', 'dic'];
export function textoFecha(isoFecha: string): string {
  const [a, m, d] = partes(isoFecha);
  return `${d} ${MESES[m - 1]} ${a}`;
}
export function textoMes(mes: string): string {
  const [a, m] = mes.split('-').map(Number);
  return `${MESES[m - 1]} ${a}`;
}

/** «Este año»: del 1 de enero a hoy, ambos incluidos. */
export function periodoEsteAnio(hoy: string): Periodo {
  const [a] = partes(hoy);
  return { clave: 'ESTE_ANIO', desde: iso(a, 1, 1), hastaExclusiva: sumarDias(hoy, 1), etiqueta: 'Este año' };
}
/** «Últ. 12 meses»: (hoy − 12 meses, hoy]. */
export function periodoUltimos12(hoy: string): Periodo {
  return { clave: 'ULTIMOS_12', desde: sumarDias(restarMeses(hoy, 12), 1), hastaExclusiva: sumarDias(hoy, 1), etiqueta: 'Últ. 12 meses' };
}
/** B8: un año completo. */
export function periodoAnio(anio: number): Periodo {
  return { clave: 'OTRO', desde: iso(anio, 1, 1), hastaExclusiva: iso(anio + 1, 1, 1), etiqueta: String(anio) };
}
/** B8: entre dos meses completos («2025-06» a «2026-01»), ambos incluidos. null si el orden es inválido. */
export function periodoEntreMeses(desdeMes: string, hastaMes: string): Periodo | null {
  if (hastaMes < desdeMes) return null;
  const [a, m] = hastaMes.split('-').map(Number);
  const sig = m === 12 ? iso(a + 1, 1, 1) : iso(a, m + 1, 1);
  return { clave: 'OTRO', desde: `${desdeMes}-01`, hastaExclusiva: sig, etiqueta: `${textoMes(desdeMes)} – ${textoMes(hastaMes)}` };
}
/** Rango exacto, centrado bajo los botones: «1 ene 2026 – 13 dic 2026». */
export function textoRango(p: { desde: string; hastaExclusiva: string }): string {
  return `${textoFecha(p.desde)} – ${textoFecha(sumarDias(p.hastaExclusiva, -1))}`;
}

// ------------------------------------------------------------------ porcentajes (G-08)
export interface Pct {
  estado: EstadoPat;
  texto: string;
  causa: string | null;
  numero: number | null;
}

/** numerador / denominador × 100 con dos cifras de la MISMA base. */
export function porcentajeDe(num: Cifra, den: Cifra): Pct {
  if (num.numero === null || den.numero === null) {
    const motivo = [num.causa, den.causa].filter(Boolean).join(' ') || null;
    if (num.atenuada || den.atenuada) return { estado: 'MAS_ADELANTE', texto: TEXTO_MAS_ADELANTE, causa: motivo, numero: null };
    return { estado: 'DESCONOCIDO', texto: SIN_DATO, causa: motivo, numero: null };
  }
  if (den.numero === 0) return { estado: 'NO_APLICA', texto: SIN_DATO, causa: textoMotivo('DENOMINADOR_CERO'), numero: null };
  const v = Math.round((num.numero / den.numero) * 10000) / 100;
  const parcial = num.etiqueta === 'parcial' || den.etiqueta === 'parcial';
  return {
    estado: parcial ? 'PARCIAL' : 'CONOCIDO',
    texto: `${v.toFixed(2).replace('.', ',')} %`,
    causa: parcial ? [num.causa, den.causa].filter(Boolean).join(' ') || null : null,
    numero: v,
  };
}

// ------------------------------------------------------------------ Mis viviendas (A5–A9)
export interface FilaVivienda {
  id: string;
  nombre: string;
  porcentaje: string | null;
  valor: Cifra;
  noi: Cifra;
  rentas: Cifra;
  rentNeta: Pct;
  rentBruta: Pct;
  /** A6: sin vínculo préstamo–vivienda (PAT-D, tren 2). */
  deuda: Cifra;
  ocupacion: OcupacionVivienda | null;
  flujo: FlujoVivienda | null;
}

export const DEUDA_POR_VIVIENDA: Cifra = cifra({ estado: 'MAS_ADELANTE', importe: null, motivos: ['PAT_D_TREN_2'] });

/** Une, por vivienda, el valor (L-PAT-A), el flujo del periodo (L-PAT-B) y la ocupación (L-PAT-C) de la MISMA foto. */
export function filasViviendas(
  neto: NetoPat,
  flujos: FlujoVivienda[] | undefined,
  ocupacion: OcupacionVivienda[] | undefined,
  base: BasePat,
): FilaVivienda[] {
  const props = (neto.componentes ?? []).filter((k) => k.tipo === 'PROPIEDAD');
  const ids = new Map<string, string>();
  props.forEach((k) => ids.set(k.id, k.nombre ?? SIN_DATO));
  (flujos ?? []).forEach((f) => ids.has(f.propiedad_id) || ids.set(f.propiedad_id, f.nombre));
  return Array.from(ids.entries()).map(([id, nombre]) => {
    const k = props.find((x) => x.id === id) ?? null;
    const f = (flujos ?? []).find((x) => x.propiedad_id === id) ?? null;
    const o = (ocupacion ?? []).find((x) => x.propiedad_id === id) ?? null;
    const valor = k ? cifraComponente(k, base) : cifra({ estado: 'NO_APLICA', importe: null, motivos: ['VENTANA_VACIA'] });
    const noi = cifraSuma(f?.noi, base);
    const rentas = cifraSuma(f?.rentas, base);
    return {
      id, nombre, porcentaje: k?.porcentaje_propio ?? null, valor, noi, rentas,
      rentNeta: porcentajeDe(noi, valor), rentBruta: porcentajeDe(rentas, valor),
      deuda: DEUDA_POR_VIVIENDA, ocupacion: o, flujo: f,
    };
  });
}

export type ClaveOrdenViviendas = 'VALOR' | 'NOI' | 'RENT_NETA';
export const ORDEN_VIVIENDAS: { clave: ClaveOrdenViviendas; titulo: string }[] = [
  { clave: 'VALOR', titulo: 'Valor actual' },
  { clave: 'NOI', titulo: 'NOI anual' },
  { clave: 'RENT_NETA', titulo: 'Rentabilidad neta' },
];

/** G-07: de mayor a menor; lo que no tiene dato va al final (y entre sí, por nombre). */
export function ordenarPor<T>(lista: readonly T[], numero: (x: T) => number | null, nombre: (x: T) => string, ascendente = false): T[] {
  return [...lista].sort((a, b) => {
    const na = numero(a);
    const nb = numero(b);
    if (na === null && nb === null) return nombre(a).localeCompare(nombre(b));
    if (na === null) return 1;
    if (nb === null) return -1;
    if (na !== nb) return ascendente ? na - nb : nb - na;
    return nombre(a).localeCompare(nombre(b));
  });
}

export function ordenarViviendas(filas: readonly FilaVivienda[], clave: ClaveOrdenViviendas): FilaVivienda[] {
  const num = (f: FilaVivienda) => (clave === 'VALOR' ? f.valor.numero : clave === 'NOI' ? f.noi.numero : f.rentNeta.numero);
  return ordenarPor(filas, num, (f) => f.nombre);
}

// ------------------------------------------------------------------ hojas del resumen (A4, A10)
/** A10: cuentas que suman y, aparte, las no incluidas (tarjetas). */
export function cuentasDe(neto: NetoPat, base: BasePat): { incluidas: { k: ComponentePat; cifra: Cifra }[]; noIncluidas: { k: ComponentePat; cifra: Cifra }[] } {
  const cuentas = (neto.componentes ?? []).filter((k) => k.tipo === 'CUENTA');
  const fila = (k: ComponentePat) => ({ k, cifra: cifraComponente(k, base) });
  return { incluidas: cuentas.filter((k) => k.estado !== 'MAS_ADELANTE').map(fila), noIncluidas: cuentas.filter((k) => k.estado === 'MAS_ADELANTE').map(fila) };
}

/** A4 «Qué falta»: lo que deja el neto parcial (con su causa) y lo que no se incluye todavía. */
export function queFalta(neto: NetoPat, base: BasePat, fecha?: string | null): { nombre: string; causa: string }[] {
  const b = neto.bases?.[base];
  if (!b) return [];
  const faltan = b.neto.faltan.map((x) => ({ nombre: x.nombre ?? SIN_DATO, causa: causa(x.motivos.length ? x.motivos : ['PARTICIPACION_DESCONOCIDA'], fecha) ?? '' }));
  const fuera = b.neto.no_incluidos.map((k) => ({ nombre: `${k.nombre ?? SIN_DATO} · ${TEXTO_NO_INCLUIDA.toLowerCase()}`, causa: causa(k.motivos, fecha) ?? '' }));
  return [...faltan, ...fuera];
}

// ------------------------------------------------------------------ series (C1, C4; G-06)
export interface PuntoDibujo {
  mes: string;
  etiqueta: string;
  /** null = hueco: no se dibuja barra ni se une con los vecinos. */
  numero: number | null;
  cifra: Cifra;
}

export function puntosNeto(puntos: readonly PuntoSerie[], base: BasePat): PuntoDibujo[] {
  return puntos.map((p) => {
    const c = cifraAgregado(p.neto[base]);
    return { mes: p.mes, etiqueta: textoMes(p.mes), numero: c.numero, cifra: c };
  });
}

export function puntosNoi(puntos: readonly PuntoSerie[], base: BasePat): PuntoDibujo[] {
  return puntos.map((p) => {
    const n = p.noi as SumaPat & { estado?: EstadoPat; motivos?: string[] };
    const c = n.total && n.mi_parte ? cifraSuma(n, base) : cifra({ estado: n.estado ?? 'DESCONOCIDO', importe: null, motivos: n.motivos ?? [] });
    return { mes: p.mes, etiqueta: textoMes(p.mes), numero: c.numero, cifra: c };
  });
}

/** Altura relativa (0..1) de cada barra respecto del mayor valor absoluto CONOCIDO; un hueco es null. */
export function alturas(puntos: readonly PuntoDibujo[]): (number | null)[] {
  const max = Math.max(0, ...puntos.map((p) => (p.numero === null ? 0 : Math.abs(p.numero))));
  return puntos.map((p) => (p.numero === null ? null : max === 0 ? 0 : Math.abs(p.numero) / max));
}

// ------------------------------------------------------------------ Mis deudas (E1–E5)
export function pendienteDeuda(d: DeudaPat, base: BasePat): Cifra {
  if (base === 'TOTAL') return cifra({ estado: d.deuda.estado, importe: d.deuda.total, motivos: d.deuda.motivos });
  return cifra(d.deuda.mi_parte);
}

export function interesesDeuda(d: DeudaPat, base: BasePat): Cifra {
  const i = d.intereses_12m;
  if (base === 'TOTAL') return cifra({ estado: i.estado, importe: i.total, motivos: i.motivos });
  if (!i.mi_parte) return cifra({ estado: i.estado === 'NO_APLICA' ? 'NO_APLICA' : 'DESCONOCIDO', importe: null, motivos: i.motivos });
  return cifra(i.mi_parte as ImporteEstadoPat);
}

/** 17ae: «Cuotas pagadas» de la tarjeta de deuda: «n de N» (o «n» sin total); sin dato, «—» con su causa (nunca 0). */
export function cuotasPagadasDeuda(d: DeudaPat): { texto: string; etiqueta: string | null } {
  const q = d.cuotas_pagadas;
  if (!q) return { texto: SIN_DATO, etiqueta: 'Sin dato' };
  return { texto: q.total === null ? String(q.pagadas) : `${q.pagadas} de ${q.total}`, etiqueta: null };
}

export type ClaveOrdenDeudas = 'PENDIENTE' | 'INTERESES' | 'FIN';
export const ORDEN_DEUDAS: { clave: ClaveOrdenDeudas; titulo: string }[] = [
  { clave: 'PENDIENTE', titulo: 'Pendiente' },
  { clave: 'INTERESES', titulo: 'Intereses 12 m' },
  { clave: 'FIN', titulo: 'Fin' },
];

export function ordenarDeudas(lista: readonly DeudaPat[], clave: ClaveOrdenDeudas, base: BasePat): DeudaPat[] {
  if (clave === 'FIN')
    return ordenarPor(lista, (d) => (d.fecha_fin_prevista ? Date.parse(d.fecha_fin_prevista) : null), (d) => d.nombre, true);
  const num = (d: DeudaPat) => (clave === 'PENDIENTE' ? pendienteDeuda(d, base) : interesesDeuda(d, base)).numero;
  return ordenarPor(lista, num, (d) => d.nombre);
}

/** E3: lo que hace parcial el total de deudas, deuda a deuda. */
export function queFaltaDeudas(lista: readonly DeudaPat[], base: BasePat): { nombre: string; causa: string }[] {
  return lista
    .map((d) => ({ d, c: pendienteDeuda(d, base) }))
    .filter((x) => !x.c.conocida)
    .map((x) => ({ nombre: x.d.nombre, causa: x.c.causa ?? textoMotivo('PARTICIPACION_DESCONOCIDA') }));
}
