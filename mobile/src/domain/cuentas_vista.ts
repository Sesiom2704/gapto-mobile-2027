// ============================================================
// GAPTO MOBILE 2027
// Fichero: cuentas_vista.ts
// Ruta: mobile/src/domain/cuentas_vista.ts
// Descripción: Lógica pura de «Cuentas» como pantalla y de la ficha de cuenta de Patrimonio (decisiones 17w y 17at; lámina MOCK_17w v0.1 validada). Todo sale de L-PAT-A (componentes CUENTA), de la ficha de cuenta (GET /v1/cuentas/{id}/ficha, si el servidor la expone) y de las capacidades ya existentes; sin servidor nuevo:
//   - lista «Suman en tu patrimonio» y, aparte, «No incluidas» (tarjeta de crédito, o cuenta sin saldo inicial: «Sin dato», nunca 0 €); cada fila abre su ficha;
//   - ficha con pestañas Resumen · Movimientos · Más (sin Evolución, 17at P1: exige servidor); misma ficha para la tarjeta de crédito, con Deuda y Disponible «Más adelante» (17at P3: L-PAT-A aún no calcula la deuda de la tarjeta);
//   - cuenta compartida: se ve siempre; solo se edita nombre y banco; la participación es de lectura (17at P4).
// Fuera de la v1 (17at): Evolución, Ajustar saldo, Cerrar cuenta, Notas, Participación editable y buscar en los movimientos (requieren servidor, tren 2).
// Versión: 0.1.0 (F06 1221 CLI · decisiones 17w y 17at, regla 17ao)
// ============================================================

import type { FichaCuenta } from '../api/cuentas';
import type { BasePat, ComponentePat, NetoPat } from '../api/patrimonio_pat';
import { formatearEur } from './importe';
import { Cifra, cifraAgregado, cifraComponente, cuentasDe, muestraSelectorBase, SIN_DATO, textoMotivo, textoPorcentaje } from './pat_vista';

export type PestanaCuenta = 'RESUMEN' | 'MOVIMIENTOS' | 'MAS';
export const PESTANAS_CUENTA: readonly { valor: PestanaCuenta; etiqueta: string }[] = [
  { valor: 'RESUMEN', etiqueta: 'Resumen' },
  { valor: 'MOVIMIENTOS', etiqueta: 'Movimientos' },
  { valor: 'MAS', etiqueta: 'Más' },
];

export const TEXTO_MAS_ADELANTE_TREN2 = 'Ajustar saldo, Cerrar cuenta, Notas y cambiar la participación llegarán más adelante.';
export const TEXTO_EDITAR_NO_DISPONIBLE = 'Editar el nombre y el banco aún no está disponible.';
export const TEXTO_SIN_CUENTAS_QUE_SUMAN = 'Ninguna cuenta suma en tu patrimonio.';
export const TEXTO_CUENTA_NO_ENCONTRADA = 'Esta cuenta ya no aparece en el resumen.';
export const TEXTO_TARJETA_SIN_SALDO = 'Las tarjetas aún no se suman: llegarán más adelante.';

export interface FilaCuenta {
  id: string;
  nombre: string;
  cifra: Cifra;
  /** «50 % tuya · saldo 12.000,00 €» si es compartida. */
  nota: string | null;
  incluida: boolean;
  compartida: boolean;
}

export const esTarjeta = (k: ComponentePat): boolean => k.estado === 'MAS_ADELANTE';

export function esCompartida(k: ComponentePat): boolean {
  return k.porcentaje_propio !== null && k.porcentaje_propio !== undefined && Number(k.porcentaje_propio) !== 100;
}

/** «50 % tuya · saldo 12.000,00 €» (el saldo entero solo si es conocido y se mira Mi parte: en Total ya es la cifra). */
export function notaCuenta(k: ComponentePat, base: BasePat): string | null {
  if (!esCompartida(k)) return null;
  const pct = textoPorcentaje(k.porcentaje_propio);
  const partes = [pct ? `${pct} tuya` : null];
  if (base === 'MI_PARTE' && k.estado === 'CONOCIDO' && k.total !== null) partes.push(`saldo ${formatearEur(k.total)}`);
  return partes.filter(Boolean).join(' · ') || null;
}

export function filasCuentas(neto: NetoPat, base: BasePat): { incluidas: FilaCuenta[]; noIncluidas: FilaCuenta[] } {
  const { incluidas, noIncluidas } = cuentasDe(neto, base);
  const fila = (incluida: boolean) => ({ k, cifra }: { k: ComponentePat; cifra: Cifra }): FilaCuenta => ({
    id: k.id, nombre: k.nombre ?? SIN_DATO, cifra, nota: notaCuenta(k, base), incluida, compartida: esCompartida(k),
  });
  return { incluidas: incluidas.map(fila(true)), noIncluidas: noIncluidas.map(fila(false)) };
}

/** Cabecera de la pantalla: lo que suman las cuentas en la base elegida. */
export const cifraCuentas = (neto: NetoPat, base: BasePat): Cifra => cifraAgregado(neto.bases?.[base]?.cuentas);

export function componenteCuenta(neto: NetoPat, id: string): ComponentePat | null {
  return (neto.componentes ?? []).find((k) => k.tipo === 'CUENTA' && k.id === id) ?? null;
}

// ------------------------------------------------------------------ pestaña Resumen
export interface ResumenCuenta {
  /** La cifra principal en la base efectiva (Mi parte si la cuenta es toda tuya). */
  principal: Cifra;
  /** «Saldo registrado (100 %)». */
  total: Cifra;
  /** «Mi parte (50 %)» solo en una cuenta compartida. */
  miParte: Cifra | null;
  tituloMiParte: string | null;
  selectorBase: boolean;
  titularidad: string;
  participacion: string | null;
  tarjeta: boolean;
  /** Causa de la tarjeta («Más adelante»). */
  causaTarjeta: string | null;
}

export function resumenCuenta(k: ComponentePat, base: BasePat): ResumenCuenta {
  const selector = muestraSelectorBase(k.porcentaje_propio);
  const baseEf: BasePat = selector ? base : 'MI_PARTE';
  const pct = textoPorcentaje(k.porcentaje_propio);
  const compartida = esCompartida(k);
  return {
    principal: cifraComponente(k, baseEf),
    total: cifraComponente(k, 'TOTAL'),
    miParte: compartida ? cifraComponente(k, 'MI_PARTE') : null,
    tituloMiParte: compartida && pct ? `Mi parte (${pct})` : null,
    selectorBase: selector,
    titularidad: compartida ? 'Compartida' : k.porcentaje_propio === null || k.porcentaje_propio === undefined ? SIN_DATO : 'Solo tuya',
    participacion: pct,
    tarjeta: esTarjeta(k),
    causaTarjeta: esTarjeta(k) ? (k.motivos[0] ? textoMotivo(k.motivos[0]) : TEXTO_TARJETA_SIN_SALDO) : null,
  };
}

/** «Cuenta corriente · Banco X»: tipo y banco de la ficha, si la leyó; sin ella, nada. */
export const NOMBRE_TIPO_CUENTA: Record<string, string> = {
  CORRIENTE: 'Cuenta corriente',
  AHORRO: 'Cuenta de ahorro',
  EFECTIVO: 'Dinero en efectivo',
  CREDITO: 'Tarjeta de crédito',
};

export function subtituloCuenta(f: FichaCuenta | null): string | null {
  if (!f) return null;
  const tipo = NOMBRE_TIPO_CUENTA[f.tipo] ?? f.tipo;
  return [tipo, f.banco?.nombre ?? null].filter(Boolean).join(' · ');
}

export const textoSiNo = (x: boolean): string => (x ? 'Sí' : 'No');

/** Editar nombre y banco: solo una cuenta ACTIVA (cerrada o desactivada se ve, no se edita). */
export const puedeEditar = (f: FichaCuenta | null): boolean => !!f && f.estado === 'ACTIVA';
