// ============================================================
// GAPTO MOBILE 2027
// Fichero: cuentas_alta.ts
// Ruta: mobile/src/domain/cuentas_alta.ts
// Descripción: Lógica pura de F06 0912N · UX-4 Cuentas: alta (O1; lámina CUE v0.7 K2, K4, K5) y editar nombre y banco (O3; K9 reducido a nombre y banco: el tipo, el saldo y la titularidad van al tren 2). CONTRATO_F06-UX4_CUENTAS_v0.8 §2-§3:
//   - cuatro tipos con su nombre en pantalla («Tarjeta de crédito» = CREDITO); ninguno marcado al entrar;
//   - banco obligatorio salvo en Efectivo, que no lo pide;
//   - saldo de partida y fecha, los dos o ninguno; vacío = DESCONOCIDO, nunca 0; 0,00 es un saldo conocido; negativo solo en Tarjeta de crédito; fecha no futura;
//   - reparto: solo tuya (100 %) o compartida con porcentajes > 0, como mucho 2 decimales, sin repetir, con tu parte y suma 100;
//   - «Podrá»: la propuesta del tipo (G-CUE-06, 10i-2) es solo el punto de partida del formulario; se envía lo CONFIRMADO;
//   - lo que falta, en una línea «Falta: … · …» bajo el botón (K4).
//   Sin «Cerrar cuenta», «Ajustar saldo» ni «Deshacer ajuste» (TB2-1, TB4-1).
// Versión: 0.1.0 (F06 0912N, rama ta-cuentas-o1o3)
// ============================================================

import type { FichaCuenta, OpcionTipo, PayloadAltaCuenta, PayloadEdicionCuenta, TipoCuenta } from '../api/cuentas';
import type { CapacidadRegistro } from './capacidades';
import { formatearEur, formatearImporteAlTeclear } from './importe';

export const TIPOS: { tipo: TipoCuenta; titulo: string; detalle: string }[] = [
  { tipo: 'CORRIENTE', titulo: 'Corriente', detalle: 'Pagos, cobros y transferencias' },
  { tipo: 'AHORRO', titulo: 'Ahorro', detalle: 'Recibe y envía transferencias' },
  { tipo: 'EFECTIVO', titulo: 'Efectivo', detalle: 'Lo que llevas encima' },
  { tipo: 'CREDITO', titulo: 'Tarjeta de crédito', detalle: 'Adelanta y luego se liquida' },
];
export const NOMBRE_TIPO: Record<string, string> = Object.fromEntries(TIPOS.map((t) => [t.tipo, t.titulo]));

/** Capacidades del registro en el orden de la lámina (K3/K6). */
export const CAPACIDADES_ALTA: { codigo: CapacidadRegistro; titulo: string }[] = [
  { codigo: 'PAGAR_GASTO', titulo: 'Pagar gastos' },
  { codigo: 'RECIBIR_INGRESO', titulo: 'Recibir dinero' },
  { codigo: 'TRANSFERIR_SALIDA', titulo: 'Enviar a otra cuenta' },
  { codigo: 'TRANSFERIR_ENTRADA', titulo: 'Recibir de tus cuentas' },
];

export const TEXTO_SALDO_VACIO = 'Si no lo sabes, déjalo vacío: el saldo quedará como desconocido, nunca 0.';
export const TEXTO_SALDO_DESCONOCIDO = 'Saldo de partida desconocido';
export const TEXTO_PODRA = 'Según el tipo; puedes cambiarlo antes de crear la cuenta y después.';
export const TEXTO_REPARTO = 'Suma 100 %. El reparto de la cuenta es independiente del de las viviendas.';
export const TEXTO_SIN_PERSONAS = 'Para compartirla, añade antes a la otra persona en Terceros.';
export const TEXTO_INDETERMINADO = 'No se ha podido confirmar. Vuelve a cargar antes de repetirlo: no se duplicará.';
export const TEXTO_VERSION = 'La cuenta ha cambiado mientras la editabas. Vuelve a abrirla.';

export interface ParteBorrador {
  actor_id: string;
  nombre: string;
  yo: boolean;
  porcentaje: string;
}

export interface BorradorCuenta {
  tipo: TipoCuenta | null;
  banco: { tercero_id: string; nombre: string } | null;
  nombre: string;
  compartida: boolean;
  partes: ParteBorrador[];
  saldo: string;
  fechaIso: string | null;
  /** null = la propuesta del tipo, aún sin tocar. */
  capacidades: CapacidadRegistro[] | null;
}

export function borradorInicial(): BorradorCuenta {
  return { tipo: null, banco: null, nombre: '', compartida: false, partes: [], saldo: '', fechaIso: null, capacidades: null };
}

export function opcionDe(tipos: OpcionTipo[], tipo: TipoCuenta | null): OpcionTipo | null {
  return tipos.find((t) => t.tipo === tipo) ?? null;
}

/** Lo que se enviará en «Podrá»: lo tocado por el usuario o, si no, la propuesta del tipo. */
export function capacidadesConfirmadas(b: BorradorCuenta, tipos: OpcionTipo[]): CapacidadRegistro[] {
  if (b.capacidades !== null) return b.capacidades;
  return opcionDe(tipos, b.tipo)?.capacidades_propuestas ?? [];
}

export function alternarCapacidad(b: BorradorCuenta, tipos: OpcionTipo[], c: CapacidadRegistro): BorradorCuenta {
  const actuales = capacidadesConfirmadas(b, tipos);
  const nuevas = actuales.includes(c) ? actuales.filter((x) => x !== c) : [...actuales, c];
  return { ...b, capacidades: CAPACIDADES_ALTA.map((x) => x.codigo).filter((x) => nuevas.includes(x)) };
}

/** Al cambiar de tipo, «Podrá» vuelve a la propuesta del tipo nuevo y Efectivo suelta el banco. */
export function elegirTipo(b: BorradorCuenta, tipo: TipoCuenta): BorradorCuenta {
  return { ...b, tipo, capacidades: null, banco: tipo === 'EFECTIVO' ? null : b.banco };
}

// ------------------------------------------------------------------ saldo de partida
export type ParseoSaldo = { ok: true; valor: string } | { ok: false; motivo: 'VACIO' | 'FORMATO' | 'DECIMALES' };

const SIGNO = /^[-−]/;

/** Texto del campo mientras se teclea: signo opcional delante y puntos de miles en el resto (D-C7-07). */
export function formatearSaldoAlTeclear(texto: string, anterior = ''): string {
  const neg = SIGNO.test(texto.trim());
  const resto = texto.trim().replace(SIGNO, '');
  const restoPrevio = anterior.trim().replace(SIGNO, '');
  return `${neg ? '−' : ''}${formatearImporteAlTeclear(resto, restoPrevio)}`;
}

/** «−1.234,5» → "-1234.50"; «0» → "0.00" (conocido); vacío → VACIO. Como mucho 2 decimales. */
export function parsearSaldoPartida(texto: string): ParseoSaldo {
  const t = texto.trim().replace(/\s|€/g, '');
  if (!t) return { ok: false, motivo: 'VACIO' };
  const neg = SIGNO.test(t);
  const r = t.replace(SIGNO, '');
  if (!r) return { ok: false, motivo: 'VACIO' };                     // solo el signo: aún sin saldo
  let norm = r;
  if (r.includes(',')) {
    if (!/^\d{1,3}(\.\d{3})*(,\d*)?$|^\d+(,\d*)?$/.test(r)) return { ok: false, motivo: 'FORMATO' };
    norm = r.replace(/\./g, '').replace(',', '.');
  } else if (/^\d{1,3}(\.\d{3})+$/.test(r)) {
    norm = r.replace(/\./g, '');
  } else if (!/^\d+(\.\d*)?$/.test(r)) {
    return { ok: false, motivo: 'FORMATO' };
  }
  const [ent, dec = ''] = norm.split('.');
  if (dec.length > 2) return { ok: false, motivo: 'DECIMALES' };
  const canon = `${ent.replace(/^0+(?=\d)/, '')}.${dec.padEnd(2, '0')}`;
  return { ok: true, valor: neg && canon !== '0.00' ? `-${canon}` : canon };
}

/** Porcentaje del reparto: «50» | «33,33» → "50.00" | "33.33"; null si no es un número > 0 con 2 decimales como mucho. */
export function parsearPorcentaje(texto: string): string | null {
  const t = texto.trim().replace(/\s|%/g, '').replace(',', '.');
  if (!/^\d+(\.\d{1,2})?$/.test(t)) return null;
  const [ent, dec = ''] = t.split('.');
  const canon = `${ent.replace(/^0+(?=\d)/, '')}.${dec.padEnd(2, '0')}`;
  return Number(canon) > 0 ? canon : null;
}

function centesimas(canon: string): number {
  const [e, d] = canon.split('.');
  return Number(e) * 100 + Number(d);
}

// ------------------------------------------------------------------ reparto
export function partesSoloTuya(yo: { actor_id: string; nombre: string }): ParteBorrador[] {
  return [{ actor_id: yo.actor_id, nombre: yo.nombre, yo: true, porcentaje: '100' }];
}

// ------------------------------------------------------------------ lo que falta (K4)
export function faltas(b: BorradorCuenta, tipos: OpcionTipo[], hoyIso: string): string[] {
  const f: string[] = [];
  const op = opcionDe(tipos, b.tipo);
  if (!op) f.push('elegir el tipo');
  if (op && op.banco === 'OBLIGATORIO' && !b.banco) f.push('el banco');
  if (!b.nombre.trim()) f.push('el nombre');
  const saldo = parsearSaldoPartida(b.saldo);
  if (saldo.ok && !b.fechaIso) f.push('la fecha del saldo');
  if (!saldo.ok && saldo.motivo === 'VACIO' && b.fechaIso) f.push('el saldo de partida');
  if (!saldo.ok && saldo.motivo !== 'VACIO') f.push(saldo.motivo === 'DECIMALES' ? 'el saldo con dos decimales como mucho' : 'revisar el saldo');
  if (b.fechaIso && b.fechaIso > hoyIso) f.push('una fecha que no sea futura');
  if (saldo.ok && saldo.valor.startsWith('-') && op && !op.permite_negativo) {
    f.push('El saldo solo puede ser negativo en una tarjeta de crédito');
  }
  if (b.partes.length === 0) f.push('de quién es');
  else {
    const pcts = b.partes.map((x) => parsearPorcentaje(x.porcentaje));
    if (pcts.some((x) => x === null)) f.push('revisar los porcentajes');
    else if (pcts.reduce((s, x) => s + centesimas(x!), 0) !== 10000) f.push('que el reparto sume 100 %');
    if (!b.partes.some((x) => x.yo)) f.push('tu parte en el reparto');
    if (new Set(b.partes.map((x) => x.actor_id)).size !== b.partes.length) f.push('no repetir personas');
  }
  return f;
}

export function textoFaltas(f: string[]): string | null {
  return f.length ? `Falta: ${f.join(' · ')}` : null;
}

export function payloadAlta(b: BorradorCuenta, tipos: OpcionTipo[], intencionId: string): PayloadAltaCuenta {
  const saldo = parsearSaldoPartida(b.saldo);
  const p: PayloadAltaCuenta = {
    intencion_id: intencionId,
    nombre: b.nombre.trim(),
    tipo: b.tipo as TipoCuenta,
    participaciones: b.partes.map((x) => ({ actor_id: x.actor_id, porcentaje: parsearPorcentaje(x.porcentaje) ?? x.porcentaje })),
    capacidades: capacidadesConfirmadas(b, tipos),
  };
  if (b.tipo !== 'EFECTIVO' && b.banco) p.banco_tercero_id = b.banco.tercero_id;
  if (saldo.ok && b.fechaIso) {
    p.saldo_apertura = saldo.valor;
    p.fecha_apertura = b.fechaIso;
  }
  return p;
}

// ------------------------------------------------------------------ presentación de la ficha
export function textoSaldoPartida(f: Pick<FichaCuenta, 'saldo_apertura' | 'fecha_apertura'>): string {
  if (f.saldo_apertura === null) return TEXTO_SALDO_DESCONOCIDO;
  const [a, m, d] = (f.fecha_apertura ?? '').split('-');
  return `${formatearEur(f.saldo_apertura.replace(/(\.\d{2})\d*$/, '$1'))} a ${d}/${m}/${a}`;
}

export function lineaBancoTipo(f: Pick<FichaCuenta, 'banco' | 'tipo'>): string {
  const tipo = NOMBRE_TIPO[f.tipo] ?? f.tipo;
  return f.banco ? `${f.banco.nombre} · ${tipo}` : tipo;
}

// ------------------------------------------------------------------ O3
export interface BorradorEdicion {
  nombre: string;
  banco: { tercero_id: string; nombre: string } | null;
}

export function borradorEdicion(f: FichaCuenta): BorradorEdicion {
  return { nombre: f.nombre, banco: f.banco };
}

/** Solo nombre y banco; un campo sin cambios no se envía (omitido = no cambia). En Efectivo el banco nunca se envía. */
export function payloadEdicion(f: FichaCuenta, b: BorradorEdicion, intencionId: string): PayloadEdicionCuenta | null {
  const p: PayloadEdicionCuenta = { intencion_id: intencionId, row_version: f.row_version };
  const nombre = b.nombre.trim().replace(/\s+/g, ' ');
  if (nombre !== f.nombre) p.nombre = nombre;
  if (f.tipo !== 'EFECTIVO' && b.banco && b.banco.tercero_id !== f.banco?.tercero_id) p.banco_tercero_id = b.banco.tercero_id;
  return p.nombre === undefined && p.banco_tercero_id === undefined ? null : p;
}

export function faltasEdicion(b: BorradorEdicion): string[] {
  return b.nombre.trim() ? [] : ['el nombre'];
}

export function textoRechazo(codigo: string, mensaje: string): string {
  if (codigo === 'VERSION_DESFASADA') return TEXTO_VERSION;
  return mensaje || 'No se ha podido guardar.';
}
