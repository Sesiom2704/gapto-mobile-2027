// ============================================================
// GAPTO MOBILE 2027
// Fichero: te_deben_vista.ts
// Ruta: mobile/src/domain/te_deben_vista.ts
// Descripción: Lógica pura de «Te deben y debes» como menú de Patrimonio (decisiones 17aa y 17as; lámina MOCK_17aa v0.1 validada). Todo sale de L-PAT-F (`contrapartes`), sin servidor nuevo:
//   - menú con dos entradas, «Te deben» y «Debes», cada una con su total y su número de contrapartes (la entrada «Sin dato» va señalada: contraparte sin actor);
//   - listado por contraparte con buscador y orden (por importe, descendente por defecto, 17as P4; por antigüedad solo si el servidor da la fecha de origen de alguna posición);
//   - «+90 días» como marca discreta (umbral fijo, 17as P2) y solo con fecha de origen conocida (`detalle.fecha_origen`, hoy L-PAT-F no la envía: sin fecha no hay marca ni se inventa);
//   - posición neta como lectura que «no salda nada» (D-REP-07); con algo indeterminado o la lectura no exhaustiva es «Sin determinar», nunca 0,00 € (D-REP-09);
//   - Mi parte / Total como en el Resumen (17as P5).
// Fuera de la v1 (17as, 17aa): asignar contraparte a «Sin dato» (P1), recordatorios (P3), histórico de liquidaciones y notas (requieren servidor).
// Versión: 0.1.0 (F06 1221 CLI · decisiones 17aa y 17as, regla 17ao)
// ============================================================

import type { AgregadoPat, BasePat, ComponentePat, TeDebenPat } from '../api/patrimonio_pat';
import { formatearEur } from './importe';
import { Cifra, cifraAgregado, cifraComponente, SIN_DATO } from './pat_vista';

export type LadoDeuda = 'TE_DEBEN' | 'DEBES';
export type ClaveOrdenContrapartes = 'IMPORTE' | 'ANTIGUEDAD';
export type ContraparteWire = TeDebenPat['contrapartes'][number];

/** 17as P2: umbral de «antiguo», fijo y sin ajuste del usuario. */
export const UMBRAL_ANTIGUO_DIAS = 90;
export const TEXTO_SIN_DATO_CONTRAPARTE = 'Sin dato';
export const TEXTO_SIN_CONTRAPARTE = 'Sin contraparte';
export const TEXTO_ANTIGUA = '+90 días';
export const TEXTO_SIN_DETERMINAR = 'Sin determinar';
export const TEXTO_NETO_NO_SALDA = 'Es una lectura: no salda nada.';
export const TEXTO_HISTORICO_MAS_ADELANTE = 'El histórico de liquidaciones llegará más adelante.';
export const TEXTO_NOTAS_MAS_ADELANTE = 'Las notas de la contraparte llegarán más adelante.';
export const TEXTO_ASIGNAR_MAS_ADELANTE = 'Asignar una contraparte a las posiciones sin dato llegará más adelante.';
export const TEXTO_SIN_RESULTADOS = 'Ninguna contraparte coincide con la búsqueda.';
export const TEXTO_SIN_CONTRAPARTES_LADO: Record<LadoDeuda, string> = {
  TE_DEBEN: 'Nadie te debe nada ahora.',
  DEBES: 'No debes nada a nadie ahora.',
};
export const ORDEN_CONTRAPARTES: readonly { clave: ClaveOrdenContrapartes; titulo: string }[] = [
  { clave: 'IMPORTE', titulo: 'Importe' },
  { clave: 'ANTIGUEDAD', titulo: 'Antigüedad' },
];

export const TITULO_LADO: Record<LadoDeuda, string> = { TE_DEBEN: 'Te deben', DEBES: 'Debes' };

/** Clave estable de una contraparte (la que no tiene actor es «sin-contraparte»). */
export const claveContraparte = (c: { actor_id: string | null }): string => c.actor_id ?? 'sin-contraparte';
export const esSinDato = (c: { actor_id: string | null }): boolean => c.actor_id === null;
export const nombreContraparte = (c: { actor_id: string | null; nombre: string | null }): string =>
  c.nombre ?? (c.actor_id === null ? TEXTO_SIN_DATO_CONTRAPARTE : SIN_DATO);

/** El agregado de una contraparte en un lado y una base. */
export function agregadoLado(c: ContraparteWire, lado: LadoDeuda, base: BasePat): AgregadoPat | undefined {
  return (lado === 'TE_DEBEN' ? c.te_debe : c.debes)?.[base];
}

/** Una contraparte entra en el lado si algo suma ahí: «no aplica» es que no hay posiciones de ese lado. */
export const tieneLado = (c: ContraparteWire, lado: LadoDeuda, base: BasePat): boolean => {
  const a = agregadoLado(c, lado, base);
  return !!a && a.estado !== 'NO_APLICA';
};

/** «1 contraparte» / «3 contrapartes». */
export const textoRecuento = (n: number): string => `${n} ${n === 1 ? 'contraparte' : 'contrapartes'}`;

// ------------------------------------------------------------------ antigüedad
const ISO = /^\d{4}-\d{2}-\d{2}$/;
const msDia = 86_400_000;
const aMs = (iso: string): number => {
  const [a, m, d] = iso.split('-').map(Number);
  return Date.UTC(a, m - 1, d);
};

/** Fecha de origen de una posición (L-PAT-F, aditivo `detalle.fecha_origen`); null si el servidor no la da. */
export function fechaOrigen(k: ComponentePat): string | null {
  const f = (k.detalle as { fecha_origen?: unknown } | undefined)?.fecha_origen;
  return typeof f === 'string' && ISO.test(f) ? f : null;
}

/** Días de `desde` a `hoy` (nunca negativo). */
export function diasDesde(desde: string, hoy: string): number {
  return Math.max(0, Math.floor((aMs(hoy) - aMs(desde)) / msDia));
}

/** Más de 90 días (17as P2). Sin fecha no es «antigua»: no se sabe. */
export const esAntigua = (dias: number | null): boolean => dias !== null && dias > UMBRAL_ANTIGUO_DIAS;

/** «hace 5 meses», «hace 2 semanas», «hace 3 días». */
export function textoHace(dias: number): string {
  if (dias >= 60) return `hace ${Math.floor(dias / 30)} meses`;
  if (dias >= 30) return 'hace 1 mes';
  if (dias >= 14) return `hace ${Math.floor(dias / 7)} semanas`;
  if (dias >= 7) return 'hace 1 semana';
  if (dias === 1) return 'hace 1 día';
  if (dias === 0) return 'hoy';
  return `hace ${dias} días`;
}

// ------------------------------------------------------------------ posiciones de una contraparte por lado
const tipoPosicion = (k: ComponentePat): string | null => {
  const t = (k.detalle as { tipo?: unknown } | undefined)?.tipo;
  return typeof t === 'string' ? t : null;
};

/** Lado de una posición: por su tipo (derecho de cobro = te deben, obligación de pago = debes) y, sin él, por el signo conocido. */
export function ladoDePosicion(k: ComponentePat): LadoDeuda | null {
  const t = tipoPosicion(k);
  if (t === 'DERECHO_COBRO') return 'TE_DEBEN';
  if (t === 'OBLIGACION_PAGO') return 'DEBES';
  const v = k.total ?? k.mi_parte;
  if (v === null) return null;
  return v.startsWith('-') ? 'DEBES' : 'TE_DEBEN';
}

/** Las posiciones abiertas de la contraparte en un lado, de la más antigua a la más reciente (sin fecha, al final). */
export function posicionesDelLado(c: ContraparteWire, lado: LadoDeuda, hoy: string): ComponentePat[] {
  const propias = (c.posiciones ?? []).filter((k) => ladoDePosicion(k) === lado);
  const dias = (k: ComponentePat) => {
    const f = fechaOrigen(k);
    return f === null ? null : diasDesde(f, hoy);
  };
  return [...propias].sort((a, b) => {
    const da = dias(a);
    const db = dias(b);
    if (da === null && db === null) return (a.nombre ?? '').localeCompare(b.nombre ?? '');
    if (da === null) return 1;
    if (db === null) return -1;
    return db - da;
  });
}

// ------------------------------------------------------------------ filas del listado
export interface FilaContraparte {
  clave: string;
  actorId: string | null;
  nombre: string;
  sinDato: boolean;
  cifra: Cifra;
  /** Valor absoluto para ordenar; null si no hay importe (va al final, nunca como 0). */
  magnitud: number | null;
  nPosiciones: number;
  /** Días de la posición más antigua con fecha; null si ninguna la trae. */
  diasMasAntigua: number | null;
  antigua: boolean;
}

/** Sin tildes y en minúsculas, para buscar. */
export const normalizar = (t: string): string => t.normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase().trim();

export function filaContraparte(c: ContraparteWire, lado: LadoDeuda, base: BasePat, hoy: string): FilaContraparte {
  const cifra = cifraAgregado(agregadoLado(c, lado, base));
  const pos = posicionesDelLado(c, lado, hoy);
  const dias = pos.map((k) => fechaOrigen(k)).filter((f): f is string => f !== null).map((f) => diasDesde(f, hoy));
  const masAntigua = dias.length ? Math.max(...dias) : null;
  return {
    clave: claveContraparte(c),
    actorId: c.actor_id,
    nombre: nombreContraparte(c),
    sinDato: esSinDato(c),
    cifra,
    magnitud: cifra.numero === null ? null : Math.abs(cifra.numero),
    nPosiciones: pos.length,
    diasMasAntigua: masAntigua,
    antigua: esAntigua(masAntigua),
  };
}

/** ¿Algún dato de antigüedad en este lado? Solo entonces tiene sentido ofrecer «Antigüedad». */
export const hayAntiguedad = (filas: readonly FilaContraparte[]): boolean => filas.some((f) => f.diasMasAntigua !== null);

export function ordenarContrapartes(filas: readonly FilaContraparte[], orden: ClaveOrdenContrapartes): FilaContraparte[] {
  const clave = (f: FilaContraparte) => (orden === 'ANTIGUEDAD' ? f.diasMasAntigua : f.magnitud);
  return [...filas].sort((a, b) => {
    const ka = clave(a);
    const kb = clave(b);
    if (ka === null && kb === null) return a.nombre.localeCompare(b.nombre);
    if (ka === null) return 1;
    if (kb === null) return -1;
    return kb - ka || a.nombre.localeCompare(b.nombre);
  });
}

/** El listado de un lado: filtra por búsqueda (nombre, sin tildes) y ordena. */
export function listadoContrapartes(t: TeDebenPat, lado: LadoDeuda, base: BasePat, hoy: string, busqueda: string, orden: ClaveOrdenContrapartes): FilaContraparte[] {
  const q = normalizar(busqueda);
  const filas = t.contrapartes.filter((c) => tieneLado(c, lado, base)).map((c) => filaContraparte(c, lado, base, hoy));
  const visibles = q === '' ? filas : filas.filter((f) => normalizar(f.nombre).includes(q));
  return ordenarContrapartes(visibles, orden);
}

// ------------------------------------------------------------------ menú
export interface EntradaMenu {
  lado: LadoDeuda;
  titulo: string;
  cifra: Cifra;
  nContrapartes: number;
  /** Contrapartes sin actor en este lado (la entrada «Sin dato» va señalada). */
  sinDato: number;
}

export function entradaMenu(t: TeDebenPat, lado: LadoDeuda, base: BasePat): EntradaMenu {
  const cps = t.contrapartes.filter((c) => tieneLado(c, lado, base));
  return {
    lado,
    titulo: TITULO_LADO[lado],
    cifra: cifraAgregado(lado === 'TE_DEBEN' ? t.te_deben?.[base] : t.debes?.[base]),
    nContrapartes: cps.length,
    sinDato: cps.filter(esSinDato).length,
  };
}

// ------------------------------------------------------------------ posición neta (lectura, no salda nada)
const cent = (d: string): bigint => {
  const neg = d.startsWith('-');
  const [e, f = ''] = d.replace('-', '').split('.');
  const v = BigInt(e || '0') * 100n + BigInt(f.padEnd(2, '0').slice(0, 2));
  return neg ? -v : v;
};
const dec = (c: bigint): string => {
  const neg = c < 0n;
  const a = neg ? -c : c;
  return `${neg ? '-' : ''}${a / 100n}.${String(a % 100n).padStart(2, '0')}`;
};

/** Suma de lo que te deben y lo que debes. Solo con ambos lados conocidos (o sin posiciones) y la lectura exhaustiva; si no, null = «Sin determinar». */
export function posicionNeta(t: TeDebenPat, base: BasePat): string | null {
  if (!t.exhaustivo) return null;
  const lados = [t.te_deben?.[base], t.debes?.[base]];
  let suma = 0n;
  for (const a of lados) {
    if (!a) return null;
    if (a.estado === 'NO_APLICA') continue;
    if (a.estado !== 'CONOCIDO' || a.importe === null) return null;
    suma += cent(a.importe);
  }
  return dec(suma);
}

/** La lectura de la posición neta como texto: cifra firmada o «Sin determinar» (nunca 0,00 € por no saber). */
export const textoPosicionNeta = (t: TeDebenPat, base: BasePat): string => {
  const n = posicionNeta(t, base);
  return n === null ? TEXTO_SIN_DETERMINAR : formatearEur(n);
};

// ------------------------------------------------------------------ ficha de contraparte
export interface FilaPosicion {
  id: string;
  nombre: string;
  cifra: Cifra;
  dias: number | null;
  antigua: boolean;
  /** «hace 5 meses» solo con fecha de origen. */
  hace: string | null;
}

export function filasPosiciones(c: ContraparteWire, lado: LadoDeuda, base: BasePat, hoy: string): FilaPosicion[] {
  return posicionesDelLado(c, lado, hoy).map((k) => {
    const f = fechaOrigen(k);
    const dias = f === null ? null : diasDesde(f, hoy);
    return { id: k.id, nombre: k.nombre ?? SIN_DATO, cifra: cifraComponente(k, base), dias, antigua: esAntigua(dias), hace: dias === null ? null : textoHace(dias) };
  });
}

/** El lado que se abre al entrar en la ficha: el que tiene algo; con los dos, el de más importe. */
export function ladoPrincipal(c: ContraparteWire, base: BasePat): LadoDeuda {
  const te = tieneLado(c, 'TE_DEBEN', base);
  const de = tieneLado(c, 'DEBES', base);
  if (te && !de) return 'TE_DEBEN';
  if (de && !te) return 'DEBES';
  const a = cifraAgregado(agregadoLado(c, 'TE_DEBEN', base)).numero;
  const b = cifraAgregado(agregadoLado(c, 'DEBES', base)).numero;
  return Math.abs(b ?? 0) > Math.abs(a ?? 0) ? 'DEBES' : 'TE_DEBEN';
}

/** Nota «También le debes 200,00 € por 1 entrada»: el otro lado de la contraparte, si existe y tiene importe. */
export function notaOtroLado(c: ContraparteWire, lado: LadoDeuda, base: BasePat): string | null {
  const otro: LadoDeuda = lado === 'TE_DEBEN' ? 'DEBES' : 'TE_DEBEN';
  if (!tieneLado(c, otro, base)) return null;
  const imp = agregadoLado(c, otro, base)?.importe ?? null;
  const que = otro === 'DEBES' ? 'También le debes' : 'También te debe';
  if (imp === null) return `${que} algo que aún no se sabe cuánto es.`;
  return `${que} ${formatearEur(imp.replace('-', ''))}.`;
}

/** «Liquidar» solo con el flag del cliente, la acción cableada y el tercero conocido (L-PAT-F aún no lo envía: sin él no hay botón). */
export const puedeLiquidar = (visible: boolean, tieneAccion: boolean, terceroId: string | null | undefined, lado: LadoDeuda): boolean =>
  visible && tieneAccion && !!terceroId && lado === 'TE_DEBEN';
