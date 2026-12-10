// ============================================================
// GAPTO MOBILE 2027
// Fichero: fianza.ts
// Ruta: mobile/src/domain/fianza.ts
// Descripción: Lógica pura y textos de la ficha de la fianza (F06 T5 · E5 op 8 mínima; CONTRATO_E5_OP8_MIN v0.2.3 §3.6, §6.4 y §7; decisiones M-8, M-12 y M-14; PE-V023-06). Clave de fila de la partición de fianzas de COLA-AR (`<ruta>:<contrato_id>`), textos de A1/A2/depósito/A6, de la intención en resultado desconocido, BLOQUEADA y almacén ilegible, y el texto de cada estado del par. Sin red ni estado.
// Versión: 0.1.0 (F06 T5 E5 op 8 mínima, parte B, B7)
// Versión: 0.2.1 (F06 0912L tanda A · A4 · I2; ENMIENDA OP8 I2 v0.4 §3, I2-D2/D3/D8): `atajosAcreedor` (inquilinos y avalistas vigentes EN LA FECHA de la operación, solo PERSONA o EMPRESA habilitados, deduplicados por tercero_id, sin preselección; homónimos distinguidos por rol y último uso, nunca por el nombre) y `etiquetaCuenta` («Cobrado en» en R y V, «Pagado con» en D).
// Versión: 0.2.0 (F06 0912L tanda A · A4 · I2; ENMIENDA_CONTRATO_OP8_ITERACION2 v0.4 §4.1 y §4.3, I2-D6/D7/D9/D11/D12): la partición de fianzas no tiene «Deshacer» ni EN_PLAZO; la pregunta «Enviar / Descartar» es una PENDIENTE_DE_ENVIO con `pregunta` (o una EN_PLAZO heredada); ENVIADA y el envío en curso se pintan «Enviando…», nunca como éxito; CONFIRMADA no tiene aviso (I2-D9); la «✕» (`posponer`) de la pregunta solo la cierra hasta reabrir la ficha.
// ============================================================

import type { Tercero } from '../api/cliente';
import type { PersonaContrato } from '../api/contratos';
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

export const TEXTO_ENVIANDO = 'Enviando…';
export const TEXTO_ACTUALIZANDO = 'Actualizando…';
export const TEXTO_FICHA_NO_ACTUALIZADA = 'No se pudo actualizar la ficha';

/** I2: pregunta «Enviar / Descartar» de una intención nunca enviada (PENDIENTE_DE_ENVIO con pregunta, o EN_PLAZO heredada). */
export const esPreguntaFianza = (i: IntencionCola) =>
  i.pregunta && (i.estado === 'PENDIENTE_DE_ENVIO' || i.estado === 'EN_PLAZO');

/** Texto de una intención viva de la partición de fianzas (§3.6, §7 A6; I2 §4.3). null si no hay nada que decir. */
export function textoIntencion(i: IntencionCola): string | null {
  const ruta = i.ruta as RutaFianza;
  if (esPreguntaFianza(i)) return `${i.textos.pendiente}. ¿La envías?`;
  switch (i.estado) {
    case 'EN_PLAZO':
    case 'PENDIENTE_DE_ENVIO':
    case 'ENVIADA':
      return `${TEXTO_ENVIANDO} ${i.textos.pendiente}`;
    case 'RESULTADO_DESCONOCIDO':
      return DESCONOCIDO[ruta] ?? i.textos.comprobando;
    case 'NO_ENVIADA':
      return i.mensaje ?? 'No se ha guardado · Reintentar';
    case 'BLOQUEADA':
      return textoBloqueada(i.mensaje);
    case 'RECHAZADA':
      return i.mensaje;
    case 'CONFIRMADA':
      return null; // I2-D9: ningún aviso de confirmación; la operación ya se ve en la ficha
    default:
      return null;
  }
}

/** §3.6: «[Motivo]. Esta operación sigue pendiente: reinténtala cuando se resuelva. Mientras tanto no se puede registrar otra.» */
export function textoBloqueada(motivo: string | null): string {
  const m = (motivo ?? '').trim().replace(/[.\s]+$/, '');
  return `${m ? `${m}. ` : ''}Esta operación sigue pendiente: reinténtala cuando se resuelva. Mientras tanto no se puede registrar otra.`;
}

/** Acciones de la intención: «Descartar» SOLO para lo nunca enviado (M-14; PE-V023-01). I2: nunca «Deshacer». */
export function accionesIntencion(i: IntencionCola): { reintentar: boolean; descartar: boolean; enviar: boolean; posponer: boolean; cerrar: boolean } {
  const nuncaEnviada = i.envios === 0 && !i.dudoso;
  const pregunta = esPreguntaFianza(i);
  return {
    reintentar: i.estado === 'RESULTADO_DESCONOCIDO' || i.estado === 'BLOQUEADA' || i.estado === 'NO_ENVIADA',
    descartar: nuncaEnviada && (i.estado === 'NO_ENVIADA' || pregunta),
    enviar: pregunta,
    posponer: pregunta,
    cerrar: i.estado === 'RECHAZADA',
  };
}

// ---------------------------------------------------------------- I2: atajos del acreedor (§3) y chips de cuenta (OBS-03)
export const TEXTO_BUSCAR_OTRA = 'Buscar otra persona';
/** I2-D3: «Cobrado en» en R y V; «Pagado con» en D. */
export const etiquetaCuenta = (ruta: RutaFianza) => (ruta === 'FIANZA_D' ? 'Pagado con' : 'Cobrado en');

export interface AtajoAcreedor {
  terceroId: string;
  nombre: string;
  /** Roles en el contrato (y, entre homónimos, el último uso): la identidad es SIEMPRE `terceroId`. */
  detalle: string;
}

const ROL_ATAJO: Record<'INQUILINO' | 'AVALISTA', string> = { INQUILINO: 'Inquilino', AVALISTA: 'Avalista' };
const clave = (s: string) => s.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase().replace(/\s+/g, ' ').trim();

/**
 * I2-D2/D8: un atajo por tercero con rol INQUILINO o AVALISTA vigente en `fechaIso` (vigencia inclusiva), PERSONA o
 * EMPRESA, habilitado y visible (presente en `terceros`). `personas` null = fallo de carga: sin atajos. Nada preseleccionado.
 */
export function atajosAcreedor(personas: PersonaContrato[] | null | undefined, terceros: Tercero[], fechaIso: string): AtajoAcreedor[] {
  if (!personas) return [];
  const visibles = new Map(terceros.map((t) => [t.id, t]));
  const porId = new Map<string, { t: Tercero; roles: string[] }>();
  for (const p of personas) {
    if (p.rol !== 'INQUILINO' && p.rol !== 'AVALISTA') continue;
    const id = p.actor.tercero_id;
    if (!id || p.actor.yo) continue;
    if (!(p.vigente_desde <= fechaIso && (p.vigente_hasta === null || fechaIso <= p.vigente_hasta))) continue;
    const t = visibles.get(id);
    if (!t || !t.enabled || (t.naturaleza !== 'PERSONA' && t.naturaleza !== 'EMPRESA')) continue;
    const e = porId.get(id) ?? { t, roles: [] };
    if (!e.roles.includes(ROL_ATAJO[p.rol])) e.roles.push(ROL_ATAJO[p.rol]);
    porId.set(id, e);
  }
  const lista = [...porId.values()];
  const repetidos = new Map<string, number>();
  for (const e of lista) repetidos.set(clave(e.t.nombre), (repetidos.get(clave(e.t.nombre)) ?? 0) + 1);
  return lista.map(({ t, roles }) => {
    const r = roles.sort().join(' y ');
    const homonimo = (repetidos.get(clave(t.nombre)) ?? 0) > 1;
    const uso = homonimo ? (t.ultimo_uso ? ` · último uso ${t.ultimo_uso.split('-').reverse().join('/')}` : ' · sin uso') : '';
    return { terceroId: t.id, nombre: t.nombre, detalle: `${r}${uso}` };
  });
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
