// ============================================================
// GAPTO MOBILE 2027
// Fichero: saldar.ts
// Ruta: mobile/src/domain/saldar.ts
// Descripcion: logica pura de las pantallas de A2 «Saldar» (F06-19; contrato candidato v0.3 + decision 15a). Flag del cliente `SALDAR_EXPUESTO = false` (doble frontera, §4: no sustituye a `saldar_a2` del servidor). MANUAL con seleccion explicita (§2.1), «Elegir todas las de la lista» solo con las elegibles de la lectura (§2.2), PARCIAL como estado del agregado (§2.3), tras POSICION_NO_ELEGIBLE solo volver a leer (§2.4, P-03 = a), A3 sin reparto (§2.5), A5 solo con el resultado del servidor (§2.6), autoridad del lector de Saldar y etiqueta de reserva (§3). Sin DDL, sin writer, sin endpoint nuevo.
// Version: 0.1.0 (F06-19 · 1217i A2; pantallas ocultas)
// ============================================================

import { parsearImporte } from './importe';

/** Interruptor del cliente (AJ-C40-14). Apagado: ni boton, ni ruta, ni llamadas a /saldar. */
export const SALDAR_EXPUESTO = false;

export type EstadoLectura = 'CONOCIDO' | 'PARCIAL' | 'DESCONOCIDO';
export interface PosicionElegible { entidad_id: string; saldo: string; origen_fecha: string | null; origen_hecho_id: string }
export interface PosicionExcluida { entidad_id: string; motivo: string }
export interface LecturaSaldar {
  estado: EstadoLectura;
  elegible: string | null;
  posiciones: PosicionElegible[];
  excluidas: PosicionExcluida[];
}
export interface AsignacionSaldar { entidad_id: string; hecho_id: string; importe: string; saldo_restante: string | null; cerrada: boolean }
export interface ResultadoSaldar {
  intencion_id: string;
  movimiento_id: string;
  importe: string;
  seleccionadas: string[];
  cobradas: AsignacionSaldar[];
  no_alcanzadas: string[];
  idempotente?: boolean;
  aviso?: string;
}
/** Cuerpo MANUAL del servidor (reparto.py: campos cerrados por modo). */
export interface PayloadSaldar {
  intencion_id: string;
  modo: 'MANUAL';
  importe: string;
  cuenta_id: string;
  fecha: string;
  posiciones_elegidas: string[];
}
/** Etiqueta auxiliar de `pendiente_con` (solo concepto y fecha; se une por entidad_id). */
export interface PosicionEtiqueta { entidad_id: string; origen_concepto: string | null; origen_fecha: string | null }
export interface PendienteEtiquetas { tercero_id: string; posiciones: PosicionEtiqueta[] }

// ---------------------------------------------------------------- literales (15a P-04 = a y contrato)
export const TEXTO_ELEGIR_TODAS = 'Elegir todas las de la lista';
export const TITULO_A3 = 'Revisa el cobro';
export const TEXTO_REPARTO_AL_GUARDAR = 'Se repartirá al guardar, con lo que se deba en ese momento.';
export const TEXTO_NO_ES_INGRESO = 'No es un ingreso: es dinero que te devuelven.';
export const TEXTO_SEGUN_LECTURA = 'según la última lectura';
export const TEXTO_SUBTOTAL_PARCIAL = 'Subtotal parcial: hay deudas sin determinar.';
export const TEXTO_EXCESO_CLIENTE = 'El importe supera lo que te deben en lo elegido.';
export const TEXTO_SIN_DETERMINAR = 'Sin determinar';
export const TEXTO_VOLVER_A_LEER = 'Volver a leer';
export const TEXTO_INDETERMINADO = 'No se ha podido confirmar el cobro. Puedes comprobarlo o reintentar: no se duplicará.';

/** Textos de los rechazos tipados del servidor (rutas.py RECHAZOS); el desconocido cae al generico. */
export const RECHAZOS_SALDAR: Record<string, string> = {
  TERCERO_NO_ENCONTRADO: 'No encontramos a esa persona.',
  MODO_ANTIGUEDAD_NO_DISPONIBLE: 'Por ahora elige tú qué deudas salda este cobro.',
  POSICION_NO_ELEGIBLE: 'Alguna de las deudas elegidas ya no se puede saldar aquí.',
  CUENTA_REPARTO_DISTINTO: 'Esa cuenta no es de las mismas personas que el dinero que te deben.',
  FECHA_FUTURA: 'La fecha no puede ser futura.',
  IDENTIDAD_REUTILIZADA: 'Esta operación ya se registró con otros datos.',
  MODO_NO_VALIDO: 'Revisa el modo.',
  CAMPO_NO_ADMITIDO: 'Hay datos que no corresponden a este modo.',
  SELECCION_VACIA: 'Elige al menos una deuda.',
  SELECCION_DUPLICADA: 'Has elegido la misma deuda dos veces.',
  IMPORTE_NO_VALIDO: 'Revisa el importe.',
  FECHA_NO_VALIDA: 'Revisa la fecha.',
  EXCESO: 'El importe supera lo que te deben en lo elegido. No se ha guardado nada.',
};
export const TEXTO_RECHAZO_GENERICO = 'No se ha podido guardar.';
export const textoRechazoSaldar = (codigo: string, mensajeServidor?: string): string =>
  RECHAZOS_SALDAR[codigo] ?? (mensajeServidor && mensajeServidor.length > 0 ? mensajeServidor : TEXTO_RECHAZO_GENERICO);

// ---------------------------------------------------------------- doble frontera (F-01..F-03)
/** F-01: el boton de PendienteConScreen solo existe con el flag encendido. */
export function botonSaldarVisible(flag: boolean = SALDAR_EXPUESTO): boolean {
  return flag === true;
}
/** F-02/F-03: la ruta solo se monta con el flag encendido; cualquier entrada directa pasa por aqui. */
export function rutaSaldarMontable(flag: boolean = SALDAR_EXPUESTO): boolean {
  return flag === true;
}

// ---------------------------------------------------------------- importes en centimos (sin floats)
export function centimos(decimal: string): number {
  const [e, d = ''] = decimal.split('.');
  return Number(e) * 100 + Number(d.padEnd(2, '0').slice(0, 2));
}
export function decimalDeCentimos(c: number): string {
  return `${Math.floor(c / 100)}.${String(c % 100).padStart(2, '0')}`;
}

// ---------------------------------------------------------------- seleccion (§2.1-§2.3)
/** §2.2: solo las ELEGIBLES de la lectura que se muestra; nunca las excluidas ni INDETERMINADA. */
export function seleccionarTodas(l: LecturaSaldar): string[] {
  return l.posiciones.map((x) => x.entidad_id);
}
/** Una posicion es seleccionable solo si la lectura la da como elegible (INDETERMINADA no). */
export function esSeleccionable(l: LecturaSaldar, entidadId: string): boolean {
  return l.posiciones.some((x) => x.entidad_id === entidadId);
}
/** Alterna una posicion; las no elegibles se ignoran. El orden lo pone el servidor: aqui solo hay un conjunto. */
export function alternarSeleccion(l: LecturaSaldar, sel: string[], entidadId: string): string[] {
  if (!esSeleccionable(l, entidadId)) return sel;
  return sel.includes(entidadId) ? sel.filter((x) => x !== entidadId) : [...sel, entidadId];
}
/** Suma de los saldos (segun la lectura) de lo seleccionado, en centimos. */
export function sumaSeleccion(l: LecturaSaldar, sel: string[]): number {
  return l.posiciones.filter((x) => sel.includes(x.entidad_id)).reduce((a, x) => a + centimos(x.saldo), 0);
}
/** C1: el cliente bloquea un importe mayor que la suma elegida (el servidor lo vuelve a validar bajo lock). */
export function excedeSeleccion(l: LecturaSaldar, sel: string[], importe: string): boolean {
  return centimos(importe) > sumaSeleccion(l, sel);
}
/** §2.3: con lectura PARCIAL el subtotal es parcial, nunca el total de lo que te deben. */
export function subtotalParcial(l: LecturaSaldar): boolean {
  return l.estado === 'PARCIAL';
}

export type FaltaSaldar = 'SELECCION' | 'IMPORTE' | 'CUENTA' | 'FECHA' | 'EXCESO';
export function faltaSaldar(l: LecturaSaldar, sel: string[], importeTexto: string, cuentaId: string | null, fecha: string, hoyIso: string): FaltaSaldar | null {
  if (sel.length === 0) return 'SELECCION';
  const imp = parsearImporte(importeTexto);
  if (!imp.ok) return 'IMPORTE';
  if (!cuentaId) return 'CUENTA';
  if (!/^\d{4}-\d{2}-\d{2}$/.test(fecha) || fecha > hoyIso) return 'FECHA';
  if (excedeSeleccion(l, sel, imp.valor)) return 'EXCESO';
  return null;
}

export function componerPayload(p: { intencionId: string; importe: string; cuentaId: string; fecha: string; seleccion: string[] }): PayloadSaldar {
  return { intencion_id: p.intencionId, modo: 'MANUAL', importe: p.importe, cuenta_id: p.cuentaId, fecha: p.fecha, posiciones_elegidas: [...p.seleccion] };
}

// ---------------------------------------------------------------- etiquetas auxiliares (§3, T-A2-L1..L7)
export interface FilaSaldar { entidad_id: string; saldo: string; origen_fecha: string | null; etiqueta: string }
export const etiquetaReserva = (fecha: string | null): string => (fecha ? `Gasto del ${fecha.slice(8, 10)}/${fecha.slice(5, 7)}/${fecha.slice(0, 4)}` : 'Gasto');
/**
 * Une por `entidad_id` (nunca por concepto). Saldo, elegibilidad, identidad y orden salen SOLO de Saldar; `pendiente_con`
 * aporta solo concepto. Una respuesta de otro tercero se descarta entera (L7).
 */
export function unirEtiquetas(l: LecturaSaldar, pendiente: PendienteEtiquetas | null, terceroId: string): FilaSaldar[] {
  const validas = pendiente && pendiente.tercero_id === terceroId ? pendiente.posiciones : [];
  return l.posiciones.map((x) => {
    const aux = validas.find((y) => y.entidad_id === x.entidad_id);
    const concepto = aux?.origen_concepto ?? null;
    return { entidad_id: x.entidad_id, saldo: x.saldo, origen_fecha: x.origen_fecha, etiqueta: concepto && concepto.length > 0 ? concepto : etiquetaReserva(x.origen_fecha) };
  });
}

// ---------------------------------------------------------------- A3 sin reparto (§2.5)
export interface LineasA3 { titulo: string; importe: string; cuentaId: string; fecha: string; filas: FilaSaldar[]; aviso: string; avisoReparto: string; segunLectura: string }
export function lineasA3(p: { filas: FilaSaldar[]; seleccion: string[]; importe: string; cuentaId: string; fecha: string }): LineasA3 {
  return {
    titulo: TITULO_A3, importe: p.importe, cuentaId: p.cuentaId, fecha: p.fecha,
    filas: p.filas.filter((f) => p.seleccion.includes(f.entidad_id)),
    aviso: TEXTO_NO_ES_INGRESO, avisoReparto: TEXTO_REPARTO_AL_GUARDAR, segunLectura: TEXTO_SEGUN_LECTURA,
  };
}

// ---------------------------------------------------------------- A5 solo con el servidor (§2.6)
export interface FilaA5 { entidad_id: string; importe: string; saldo_restante: string | null; cerrada: boolean }
export function resumenA5(r: ResultadoSaldar): { importe: string; cobradas: FilaA5[]; no_alcanzadas: string[] } {
  return {
    importe: r.importe,
    cobradas: r.cobradas.map((c) => ({ entidad_id: c.entidad_id, importe: c.importe, saldo_restante: c.saldo_restante, cerrada: c.cerrada })),
    no_alcanzadas: [...r.no_alcanzadas],
  };
}

// ---------------------------------------------------------------- ciclo de envio (F-07..F-09, §2.4)
export type SiguienteSaldar =
  | { paso: 'A5'; resultado: ResultadoSaldar }
  | { paso: 'RECHAZADO'; mensaje: string; volverALeer: boolean; reenviarAutomatico: false }
  | { paso: 'INDETERMINADO'; mensaje: string; reutilizarIdentidad: true };
export type RespuestaSaldar =
  | { tipo: 'OK'; datos: ResultadoSaldar }
  | { tipo: 'RECHAZADO'; codigo: string; mensaje: string }
  | { tipo: 'INDETERMINADO'; mensaje: string };

/** Un rechazo definitivo no es un indeterminado; un timeout nunca es exito; nunca hay reenvio automatico (M-A2-10). */
export function siguienteTrasRespuesta(r: RespuestaSaldar): SiguienteSaldar {
  if (r.tipo === 'OK') return { paso: 'A5', resultado: r.datos };
  if (r.tipo === 'RECHAZADO') {
    return {
      paso: 'RECHAZADO', mensaje: textoRechazoSaldar(r.codigo, r.mensaje),
      volverALeer: r.codigo === 'POSICION_NO_ELEGIBLE' || r.codigo === 'EXCESO', reenviarAutomatico: false,
    };
  }
  return { paso: 'INDETERMINADO', mensaje: r.mensaje || TEXTO_INDETERMINADO, reutilizarIdentidad: true };
}

/** F-09: el reintento tras un indeterminado reutiliza identidad y payload; un cambio confirmado = intencion nueva. */
export function identidadParaEnviar(sellada: string | null, nuevoId: () => string): string {
  return sellada ?? nuevoId();
}
