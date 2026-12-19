// ============================================================
// GAPTO MOBILE 2027
// Fichero: fianza.ts
// Ruta: mobile/src/domain/fianza.ts
// Descripción: Lógica pura y textos de la ficha de la fianza (F06 T5 · E5 op 8 mínima; CONTRATO_E5_OP8_MIN v0.2.3 §3.6, §6.4 y §7; decisiones M-8, M-12 y M-14; PE-V023-06). Clave de fila de la partición de fianzas de COLA-AR (`<ruta>:<contrato_id>`), textos de A1/A2/depósito/A6, de la intención en resultado desconocido, BLOQUEADA y almacén ilegible, y el texto de cada estado del par. Sin red ni estado.
// Versión: 0.1.0 (F06 T5 E5 op 8 mínima, parte B, B7)
// ============================================================

import type { FichaFianza } from '../api/fianza';
import type { IntencionCola, RutaCola } from '../state/colaAccionRapida';
import { formatearEur } from './importe';

export type RutaFianza = Extract<RutaCola, 'FIANZA_R' | 'FIANZA_D' | 'FIANZA_V'>;

/** C-6: clave de fila estable = `<ruta>:<contrato_id>` (como mucho una intención viva por contrato y ruta). */
export const claveFila = (ruta: RutaFianza, contratoId: string) => `${ruta}:${contratoId}`;

// ---------------------------------------------------------------- A1 (recepción)
export const TEXTO_PREGUNTA_ACREEDOR = '¿A quién tendrás que devolverla?';
export const TEXTO_NO_ES_INGRESO = 'No es un ingreso: es dinero que tendrás que devolver.';
export const TEXTO_SIN_DEVOLUCION = 'Esta versión aún no permite registrar la devolución de la fianza.';
export const TEXTO_AVISO_PRUEBA = 'Entorno de pruebas: lo que registres aquí se queda guardado.';
// ---------------------------------------------------------------- depósito y A6
export const TEXTO_MAS_OPCIONES = 'Más opciones';
export const TEXTO_REGISTRAR_DEPOSITO = 'Registrar el depósito';
export const TEXTO_RECUPERAR = 'Recuperar el depósito';
export const TEXTO_PREGUNTA_ORGANISMO = '¿Ante qué organismo la depositas?';
export const TEXTO_INCONSISTENTE = 'Los datos de esta fianza no cuadran. No se ha registrado nada.';
export const TEXTO_ILEGIBLE = 'No se ha podido leer una operación pendiente. No se puede registrar otra hasta revisarlo.';

const DESCONOCIDO: Record<RutaFianza, string> = {
  FIANZA_R: 'No sabemos si la fianza se guardó. Reintenta la misma operación para comprobarlo.',
  FIANZA_D: 'No sabemos si el depósito se guardó. Reintenta la misma operación para comprobarlo.',
  FIANZA_V: 'No sabemos si la última recuperación se guardó. Reintenta la misma operación para comprobarlo.',
};
const NOMBRE: Record<RutaFianza, string> = { FIANZA_R: 'la fianza', FIANZA_D: 'el depósito', FIANZA_V: 'la recuperación' };

export function textosCola(ruta: RutaFianza, importe: string): IntencionCola['textos'] {
  const eur = formatearEur(importe);
  const que = { FIANZA_R: 'Fianza', FIANZA_D: 'Depósito', FIANZA_V: 'Recuperación' }[ruta];
  return {
    enCurso: `Registrando ${NOMBRE[ruta]}… · ${eur}`,
    confirmada: `${que} registrada · ${eur}`.replace('Depósito registrada', 'Depósito registrado'),
    comprobando: DESCONOCIDO[ruta],
    pendiente: `${que} pendiente · ${eur}`,
  };
}

/** Texto de una intención viva de la partición de fianzas (§3.6 y §7 A6). null si no hay nada que decir. */
export function textoIntencion(i: IntencionCola): string | null {
  const ruta = i.ruta as RutaFianza;
  switch (i.estado) {
    case 'EN_PLAZO':
      return i.pregunta ? `${i.textos.pendiente}. ¿La envías?` : i.textos.enCurso;
    case 'PENDIENTE_DE_ENVIO':
    case 'ENVIADA':
      return i.textos.enCurso;
    case 'RESULTADO_DESCONOCIDO':
      return DESCONOCIDO[ruta] ?? i.textos.comprobando;
    case 'NO_ENVIADA':
      return i.mensaje ?? 'No se ha guardado · Reintentar';
    case 'BLOQUEADA':
      return textoBloqueada(i.mensaje);
    case 'RECHAZADA':
      return i.mensaje;
    case 'CONFIRMADA':
      return i.mensaje ?? i.textos.confirmada;
    default:
      return null;
  }
}

/** §3.6: «[Motivo]. Esta operación sigue pendiente: reinténtala cuando se resuelva. Mientras tanto no se puede registrar otra.» */
export function textoBloqueada(motivo: string | null): string {
  const m = (motivo ?? '').trim().replace(/[.\s]+$/, '');
  return `${m ? `${m}. ` : ''}Esta operación sigue pendiente: reinténtala cuando se resuelva. Mientras tanto no se puede registrar otra.`;
}

/** Acciones de la intención: «Descartar» SOLO para lo nunca enviado (M-14; PE-V023-01). */
export function accionesIntencion(i: IntencionCola): { reintentar: boolean; descartar: boolean; enviar: boolean; deshacer: boolean; cerrar: boolean } {
  const nuncaEnviada = i.envios === 0 && !i.dudoso;
  return {
    reintentar: i.estado === 'RESULTADO_DESCONOCIDO' || i.estado === 'BLOQUEADA' || i.estado === 'NO_ENVIADA',
    descartar: nuncaEnviada && (i.estado === 'NO_ENVIADA' || (i.estado === 'EN_PLAZO' && i.pregunta)),
    enviar: i.estado === 'EN_PLAZO' && i.pregunta,
    deshacer: i.estado === 'EN_PLAZO' && !i.pregunta,
    cerrar: i.estado === 'RECHAZADA' || i.estado === 'CONFIRMADA',
  };
}

// ---------------------------------------------------------------- estado de la ficha
export function textoMotivoAccion(motivo: string | null): string | null {
  switch (motivo) {
    case null:
      return null;
    case 'CONTRATO_ORIGEN_NO_ADMITIDO':
      return 'Este contrato viene de la versión anterior o no consta su origen. Su fianza no se puede registrar aquí todavía.';
    case 'CONTRATO_NO_ADMITE_FIANZA':
      return 'Solo se puede registrar en un contrato vigente.';
    case 'PROPIEDAD_NO_EXCLUSIVA':
      return 'De momento solo se puede registrar la fianza de una vivienda que es solo tuya.';
    case 'TITULARIDAD_CAMBIADA':
      return 'La vivienda ha cambiado de titulares desde la fianza. Esto aún no se puede registrar.';
    case 'CONTINUIDAD_NO_ACREDITADA':
      return 'No consta quién era titular de la vivienda en todo el periodo. Esto aún no se puede registrar.';
    case 'FIANZA_INCONSISTENTE':
      return TEXTO_INCONSISTENTE;
    default:
      return null;
  }
}

/** «Te debe [organismo] X» mientras haya saldo (§7). */
export function textoTeDebeOrganismo(f: FichaFianza): string | null {
  const d = f.deposito;
  if (!d || d.estado !== 'ACTIVA' || d.saldo === null || Number(d.saldo) <= 0) return null;
  return `Te debe ${d.contraparte?.nombre ?? 'el organismo'} ${formatearEur(d.saldo)}`;
}

/** Saldo nominal de la fianza: lo que tendrás que devolver (sin distribución). */
export function textoPendienteDevolver(f: FichaFianza): string | null {
  const r = f.fianza;
  if (!r || r.estado !== 'ACTIVA' || r.saldo === null) return null;
  return `Tendrás que devolver ${formatearEur(r.saldo)} a ${r.contraparte?.nombre ?? 'quien corresponda'}`;
}
