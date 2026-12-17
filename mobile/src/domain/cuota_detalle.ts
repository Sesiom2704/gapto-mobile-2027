// ============================================================
// GAPTO MOBILE 2027
// Fichero: cuota_detalle.ts
// Ruta: mobile/src/domain/cuota_detalle.ts
// Descripción: Lógica pura de P11 «pagar la cuota desde su previsión» en el detalle de la previsión (contrato UXF C1 v0.9; manda §21). (1) Despacho renta/cuota/ordinaria (§21.5, AJ-UXF-V6-02/V7-01): PRIMERO se excluye la renta (`codigo` PREVISION_DE_RENTA en la fila o en sus acciones, haya o no B7) y SOLO DESPUÉS se clasifica como cuota por sus señales contractuales (`acciones.pagar_cuota` presente o las acciones genéricas con PREVISION_DE_CUOTA); la cuota ambigua (`cuota_ref` nulo) sigue siendo cuota. La disponibilidad de `pagar_cuota` no clasifica ni acredita identidad. (2) Vista de la cuota (§18.4, §19.3, §21.1): terminal (estado ≠ ABIERTA) sin CTA y con «Esta previsión ya no está pendiente: aquí solo se consulta.»; REALIZADA sin realidad activa → «Pagada, sin pago registrado», nunca «Cubierta»; TEXTO_NO_MUEVE solo se suprime en la cuota cubierta con realidad activa (T-C1-32/32b/32c). Un único CTA «Registrar pago», activo solo con `pagar_cuota.disponible`, señales coherentes, `cuota_ref` y `PAGO_CUOTA_EXPUESTO`; sin exposición, sin botón (R10). (3) Apertura (§14.2, §18.2, §21.3 caso E): con el detalle NUEVO y L-HIP de la misma pareja de lecturas se reevalúa todo; una única fila compatible (número + vencimiento) y la misma versión; la versión distinta pide releer LAS DOS una vez. «Ábrela desde la hipoteca.» solo con evidencia positiva de que el cuadro (L-HIP por propiedad) alcanza ESA cuota y ofrece su pago con sus propias guardas (§19.2, §20.2). (4) Sesión de pago (§13, §18.1, §19.1, §20.1, §21.2): solo cuentan las intenciones ENVIADAS (de `payload.intencion_id`); éxito «Cuota N pagada.» solo con sesión vigente (estado, detalle visible, montaje, autenticación), owner sin cambiar, OK de una intención enviada con `hecho_id` = esa intención, relectura REALIZADA sin derivado con un vínculo activo de ese hecho y el mismo `cuota_ref`; comprobar y consumir en una transición síncrona antes de publicar. Ninguna función de este módulo escribe en el servidor.
// Versión: 0.1.0 (F06 TU-F06 B7 · UXF C1 · P11; contrato C1 v0.9, mandato C1 v1.1)
// Versión: 0.2.0 (S-AUD-1 F2 · B7 · decisión 13p-1, STOP-19 cerrado con ajustes): (a) el no envío local de `envolverPago` es `NoEnviadoLocal` (`tipo: 'NO_ENVIADO_LOCAL'`, causa SESION_DE_PAGO_NO_VIGENTE) con su texto propio TEXTO_PAGO_NO_ENVIADO_LOCAL; ya no es un RECHAZADO ni usa el texto de MOTIVO_SIN_IDENTIDAD del servidor. (b) `hecho_id = intencion_id` de W-HIP-02 queda fijado como contrato (tests/api/test_405 y test_390 PF-19-05; Jest saud1_b7_f2_ajustes). (c) `acreditaExito` solo lee campos del servidor (OK de W-HIP-02, detalle releído, owner de /v1/yo); `alternativaAlcanzable` queda SIN CAMBIO a la espera de STOP-B7-F2-C1 (el DTO de C1 no trae el dato).
// Versión: 0.2.1 (S-AUD-1 F2 · B7 · decisión 13q-3): sin cambio de código aquí. `alternativaAlcanzable` deja de sugerir «Ábrela desde la hipoteca.» para una cuota que el servidor marca bloqueada (L-HIP `bloqueada_por`, leído por `ofrecePagoCuota` de domain/hipoteca), es decir, una vía que W-HIP-02 rechazaría por D14.
// Versión: 0.2.2 (S-AUD-1 cierre por delta · B7 · decisión 14a-2): sin cambio de código aquí. `alternativaAlcanzable` solo lee campos del servidor a través de `ofrecePagoCuota` (`pago_admitido` y `bloqueada_por` de L-HIP); ya no depende de la regla del cliente `ACTIVA && !deuda_indeterminada`.
// Versión: 0.3.0 (F06-17 KO-SWIPE, decisión 17i; enmienda C1 «solo ACTIVAS» v0.9): G-ID-PAGO explícita (`identidadPagoAcreditada`: ids no vacíos e iguales sobre la L-HIP efectiva); `Apertura` NO lleva `motivo: IDENTIDAD_NO_ACREDITADA` y el texto mostrado es el de ese motivo.
// ============================================================

import type { AccionPrevision, ClienteApi, CuotaRef, DetallePrevision, Respuesta } from '../api/cliente';
import type { CuotaHipoteca, Hipoteca, PayloadPagoCuota, ResultadoHipoteca } from '../api/hipoteca';
import { ofrecePagoCuota } from './hipoteca';
import { estadoLegible } from './prevision';

export const CODIGO_PREVISION_DE_CUOTA = 'PREVISION_DE_CUOTA';
export const CODIGO_PREVISION_DE_RENTA = 'PREVISION_DE_RENTA';
/** §21.1 (09u-2): línea bajo el estado de una cuota terminal; nunca va en un botón. */
export const TEXTO_CUOTA_TERMINAL = 'Esta previsión ya no está pendiente: aquí solo se consulta.';
/** §21.1 (09u-3): estado de la cuota REALIZADA sin realidad activa. Nunca «Cubierta». */
export const ESTADO_PAGADA_SIN_PAGO = 'Pagada, sin pago registrado';
export const ESTADO_CUBIERTA = 'Cubierta';
export const ESTADO_PREVISTO = 'Previsto';
/** §5.2 y §19.2: aviso seguro cuando no se abre el pago. */
export const TEXTO_NO_SE_PUEDE_ABRIR = 'No se puede abrir el pago de esta cuota ahora.';
/** §18.2 y §19.2: segunda frase, solo con evidencia positiva de la vía alternativa. */
export const TEXTO_ABRELA_DESDE_HIPOTECA = 'Ábrela desde la hipoteca.';
export const textoCuotaPagada = (numero: number): string => `Cuota ${numero} pagada.`;
/** Causa local del envoltorio de la sesión: el pago no se envía (fail-closed). No viaja al servidor ni es un código del servidor. */
export const CODIGO_SESION_NO_VIGENTE = 'SESION_DE_PAGO_NO_VIGENTE';
/**
 * 13p-1 (a): texto PROPIO del no envío local. Dice que no se envió nada y que la causa es la app; no es un rechazo financiero ni
 * coincide con ningún texto del servidor (MOTIVO_* de la lectura, ERRORES de W-HIP-02).
 */
export const TEXTO_PAGO_NO_ENVIADO_LOCAL = 'No se ha enviado nada: este pago ya no está abierto en la app. Vuelve a la cuota y ábrelo de nuevo.';
/**
 * 13p-1 (a): NO ENVÍO local del envoltorio de la sesión. No salió ninguna petición: no es un RECHAZADO (contrato del servidor:
 * 4xx con `codigo`) ni un INDETERMINADO. Sin `codigo` ni `mensaje`: quien lo muestra usa TEXTO_PAGO_NO_ENVIADO_LOCAL.
 */
export interface NoEnviadoLocal {
  tipo: 'NO_ENVIADO_LOCAL';
  /** Causa local (CODIGO_SESION_NO_VIGENTE); no es un código del servidor. */
  causa: string;
}
export type RespuestaPagoSesion = Respuesta<ResultadoHipoteca> | NoEnviadoLocal;

/** Las seis acciones genéricas del detalle (`_ACCIONES` del servidor). */
export const ACCIONES_GENERICAS = ['registrar', 'ya_lo_registre', 'omitir', 'swipe', 'dar_por_cubierta', 'reabrir'] as const;

type Acciones = DetallePrevision['acciones'];
const accionesDe = (d: Pick<DetallePrevision, 'acciones'>): Record<string, AccionPrevision | undefined> => d.acciones as unknown as Record<string, AccionPrevision | undefined>;

export type ClaseDetalle = 'RENTA' | 'CUOTA' | 'ORDINARIA';

/** M3 (`_ampliar_rentas`): la renta lleva `codigo` PREVISION_DE_RENTA en la fila y en TODAS sus acciones. Basta una señal. */
export function esDetalleDeRenta(d: Pick<DetallePrevision, 'codigo' | 'acciones'>): boolean {
  return d.codigo === CODIGO_PREVISION_DE_RENTA || Object.values(accionesDe(d)).some((a) => a?.codigo === CODIGO_PREVISION_DE_RENTA);
}

/**
 * §21.5 (regla vinculante del mandato, punto 3): primero se excluye la renta, haya o no B7; después, la cuota por sus señales
 * contractuales (presencia de `pagar_cuota` o las genéricas con PREVISION_DE_CUOTA). Nunca por `cuota_ref` ni por la disponibilidad.
 */
export function clasificarDetalle(d: Pick<DetallePrevision, 'codigo' | 'acciones'>): ClaseDetalle {
  if (esDetalleDeRenta(d)) return 'RENTA';
  const a = accionesDe(d);
  if (a.pagar_cuota !== undefined || ACCIONES_GENERICAS.some((k) => a[k]?.codigo === CODIGO_PREVISION_DE_CUOTA)) return 'CUOTA';
  return 'ORDINARIA';
}

/** Señales completas de la cuota (§14.4, S7): `pagar_cuota` presente y las seis genéricas no disponibles con PREVISION_DE_CUOTA. */
export function cuotaCoherente(d: Pick<DetallePrevision, 'acciones'>): boolean {
  const a = accionesDe(d);
  return a.pagar_cuota !== undefined && ACCIONES_GENERICAS.every((k) => a[k]?.disponible === false && a[k]?.codigo === CODIGO_PREVISION_DE_CUOTA);
}

/** §19.3 / §21.3 D: la cuota terminal es la que ya no está ABIERTA (también la ambigua). */
export const cuotaTerminal = (d: Pick<DetallePrevision, 'estado'>): boolean => d.estado !== 'ABIERTA';

/** «Cubierta» solo con realidad activa acreditada por el servidor (§21.1). */
export function realidadActiva(d: Pick<DetallePrevision, 'estado' | 'estado_derivado' | 'con_realidad'>): boolean {
  return d.estado === 'REALIZADA' && d.estado_derivado === null && d.con_realidad;
}

/** Texto del estado de una cuota (§18.4 punto 4 y §21.1). */
export function estadoCuota(d: Pick<DetallePrevision, 'estado' | 'estado_derivado' | 'con_realidad'>): string {
  if (d.estado === 'REALIZADA') return realidadActiva(d) ? ESTADO_CUBIERTA : ESTADO_PAGADA_SIN_PAGO;
  if (!cuotaTerminal(d) && d.estado_derivado === null) return ESTADO_PREVISTO;
  return estadoLegible(d.estado, d.estado_derivado);
}

/** P-UXF-C1-01 (a): TEXTO_NO_MUEVE no se muestra en la cuota cubierta con pago real; el resto lo conserva (T-C1-32b/32c). */
export const muestraNoMueveCuota = (d: Pick<DetallePrevision, 'estado' | 'estado_derivado' | 'con_realidad'>): boolean => !realidadActiva(d);

export interface CtaCuota {
  disponible: boolean;
  motivo: string | null;
}

/** El único CTA de la cuota, o null si no hay botón (terminal: §19.3; sin exposición: R10). El motivo es el del servidor, tal cual. */
export function ctaCuota(d: Pick<DetallePrevision, 'estado' | 'acciones' | 'cuota_ref'>, expuesto: boolean): CtaCuota | null {
  if (cuotaTerminal(d)) return null;
  if (!expuesto) return null;
  const pc = (d.acciones as Acciones).pagar_cuota;
  const disponible = pc !== undefined && pc.disponible && cuotaCoherente(d) && d.cuota_ref != null;
  return { disponible, motivo: disponible ? null : (pc?.motivo ?? TEXTO_NO_SE_PUEDE_ABRIR) };
}

// ------------------------------------------------------------------ apertura (§14.2, §18.2, §21.3 E)
export function mismaIdentidad(a: CuotaRef, b: CuotaRef): boolean {
  return a.financiacion_id === b.financiacion_id && a.numero_cuota === b.numero_cuota && a.vencimiento_cuota === b.vencimiento_cuota
    && a.propiedad_id === b.propiedad_id;
}

/** Filas de L-HIP compatibles con la cuota objetivo: número Y vencimiento (L-HIP no expone `prevision_id`). */
export function cuotasCompatibles(h: Hipoteca, ref: CuotaRef): CuotaHipoteca[] {
  return h.cuotas.filter((q) => q.numero === ref.numero_cuota && q.vencimiento === ref.vencimiento_cuota);
}

/**
 * §19.2 / §20.2: evidencia POSITIVA de que el cuadro de la hipoteca (L-HIP de la misma propiedad) alcanza esa cuota y ofrece su
 * pago con las guardas de esa vía (`HipotecaCuadroScreen`: `ofrecePagoCuota` + `pagarCuotaHipoteca` y el botón paga `proxima_cuota`).
 */
export function alternativaAlcanzable(ref: CuotaRef | null, h: Hipoteca | null, expuesto: boolean, puedePagar: boolean): boolean {
  if (!ref || !h || h.financiacion_id !== ref.financiacion_id) return false;
  if (cuotasCompatibles(h, ref).length !== 1) return false;
  const q = h.proxima_cuota;
  return puedePagar && ofrecePagoCuota(h, expuesto) && q !== null && q.numero === ref.numero_cuota && q.vencimiento === ref.vencimiento_cuota;
}

export type Apertura =
  | { tipo: 'ABRIR'; hipoteca: Hipoteca; cuota: CuotaHipoteca; ref: CuotaRef }
  | { tipo: 'VERSION'; alternativa: boolean }
  /** `motivo`: `IDENTIDAD_NO_ACREDITADA` cuando falla G-ID-PAGO (misma L-HIP que la cuota); el texto es el del motivo (§1.6). */
  | { tipo: 'NO'; alternativa: boolean; motivo?: 'IDENTIDAD_NO_ACREDITADA' };

/**
 * G-ID-PAGO (enmienda C1 «solo ACTIVAS» §1.6, S-08): la L-HIP con la que se navega trae la MISMA financiación que la cuota.
 * Ambos ids no vacíos (dos `undefined` o dos cadenas vacías no acreditan nada) y estrictamente iguales; nunca un valor
 * recordado de una lectura anterior (se compara sobre la respuesta efectiva).
 */
export function identidadPagoAcreditada(hipotecaId: unknown, cuotaFinanciacionId: unknown): boolean {
  return typeof hipotecaId === 'string' && hipotecaId.length > 0 && typeof cuotaFinanciacionId === 'string'
    && cuotaFinanciacionId.length > 0 && hipotecaId === cuotaFinanciacionId;
}

/**
 * Reevaluación COMPLETA con el detalle nuevo y L-HIP de la misma pareja de lecturas: misma previsión, clasificación y señales
 * de cuota, CTA disponible (incluye exposición), identidad igual a la del botón pulsado, misma financiación, UNA fila compatible
 * y la misma versión. Nunca la primera coincidencia ni otra financiación.
 */
export function evaluarApertura(
  previsionId: string, refPulsada: CuotaRef, d: DetallePrevision, h: Hipoteca | null, expuesto: boolean, puedePagar: boolean,
): Apertura {
  const ref = d.cuota_ref ?? null;
  const alternativa = alternativaAlcanzable(ref, h, expuesto, puedePagar);
  const no: Apertura = { tipo: 'NO', alternativa };
  if (d.id !== previsionId) return no;
  if (clasificarDetalle(d) !== 'CUOTA' || !cuotaCoherente(d)) return no;
  const cta = ctaCuota(d, expuesto);
  if (!cta || !cta.disponible || !ref) return no;
  if (!mismaIdentidad(ref, refPulsada)) return no;
  if (!identidadPagoAcreditada(h?.financiacion_id, ref.financiacion_id)) {
    return { tipo: 'NO', alternativa, motivo: 'IDENTIDAD_NO_ACREDITADA' };
  }
  if (!h) return no;
  const compatibles = cuotasCompatibles(h, ref);
  if (compatibles.length !== 1) return no;
  if (h.row_version !== ref.financiacion_row_version) return { tipo: 'VERSION', alternativa };
  return { tipo: 'ABRIR', hipoteca: h, cuota: compatibles[0], ref };
}

export const textoAvisoApertura = (alternativa: boolean): string =>
  alternativa ? `${TEXTO_NO_SE_PUEDE_ABRIR} ${TEXTO_ABRELA_DESDE_HIPOTECA}` : TEXTO_NO_SE_PUEDE_ABRIR;

// ------------------------------------------------------------------ sesión de pago (§13, §18.1, §19.1, §20.1)
export type EstadoSesion = 'ABIERTA' | 'CANCELADA' | 'CONSUMIDA';

export interface OkPago {
  /** `payload.intencion_id` de la petición que obtuvo el OK (primer envío o replay idempotente). */
  intencion: string;
  hecho_id: string | null;
}

export interface SesionPagoCuota {
  readonly id: string;
  readonly prevision_id: string;
  readonly financiacion_id: string;
  readonly numero_cuota: number;
  readonly vencimiento_cuota: string;
  /** Owner servido al abrir (`GET /v1/yo`); null si no se pudo leer: entonces no hay éxito propio. */
  readonly owner: string | null;
  /** Autenticación vigente al abrir (época de la credencial). */
  readonly autenticacion: string | null;
  /** Solo los ids efectivamente ENVIADOS (de `payload.intencion_id`), nunca los generados en un render. */
  readonly enviadas: string[];
  readonly oks: OkPago[];
  estado: EstadoSesion;
}

export function abrirSesion(id: string, previsionId: string, ref: CuotaRef, owner: string | null, autenticacion: string | null): SesionPagoCuota {
  return {
    id, prevision_id: previsionId, financiacion_id: ref.financiacion_id, numero_cuota: ref.numero_cuota, vencimiento_cuota: ref.vencimiento_cuota,
    owner, autenticacion, enviadas: [], oks: [], estado: 'ABIERTA',
  };
}

/** Cancelar, cerrar el detalle o abrir otra sesión: la sesión deja de estar vigente; sus respuestas tardías no cuentan. */
export function cerrarSesion(s: SesionPagoCuota | null): void {
  if (s && s.estado === 'ABIERTA') s.estado = 'CANCELADA';
}

/**
 * Envuelve `cliente.pagarCuotaHipoteca` para la sesión: si la financiación o el número no son los de la sesión, o la sesión no
 * está ABIERTA, NO envía y devuelve `NoEnviadoLocal` (13p-1 (a): tipo propio, nunca un RECHAZADO del servidor; `PagarCuotaScreen`
 * muestra TEXTO_PAGO_NO_ENVIADO_LOCAL). `ClienteApi` no cambia (lo usan otros consumidores, p. ej. la cola de acciones): el método
 * envuelto se expone con la firma de `ClienteApi` y su ÚNICO consumidor, `PagarCuotaScreen`, lee el resultado como
 * `RespuestaPagoSesion`. Anota la intención ENVIADA antes de esperar y el OK al recibirlo, con el `hecho_id` TAL
 * COMO LO DEVUELVE el servidor (nunca deducido de la intención: 13p-1 (b)). El indeterminado no se toca: la pantalla reenvía la
 * MISMA intención, como hoy.
 */
export function envolverPago(s: SesionPagoCuota, cliente: ClienteApi): ClienteApi {
  const original = cliente.pagarCuotaHipoteca;
  if (!original) return cliente;
  const pagarCuotaHipoteca = async (
    financiacionId: string, numero: number, payload: PayloadPagoCuota,
  ): Promise<RespuestaPagoSesion> => {
    if (s.estado !== 'ABIERTA' || financiacionId !== s.financiacion_id || numero !== s.numero_cuota) {
      return { tipo: 'NO_ENVIADO_LOCAL', causa: CODIGO_SESION_NO_VIGENTE };
    }
    s.enviadas.push(payload.intencion_id);
    const r = await original.call(cliente, financiacionId, numero, payload);
    if (r.tipo === 'OK') s.oks.push({ intencion: payload.intencion_id, hecho_id: r.datos.hecho_id ?? null });
    return r;
  };
  return { ...cliente, pagarCuotaHipoteca: pagarCuotaHipoteca as NonNullable<ClienteApi['pagarCuotaHipoteca']> };
}

export interface ContextoVigencia {
  /** Previsión del detalle visible (null si el detalle ya no está montado). */
  visible: string | null;
  autenticacion: string | null;
}

/** Sesión vigente: ABIERTA, del detalle visible y con la misma autenticación (§18.1 punto 1, §19.1 punto 2). */
export function sesionVigente(s: SesionPagoCuota, ctx: ContextoVigencia): boolean {
  return s.estado === 'ABIERTA' && ctx.visible === s.prevision_id && ctx.autenticacion === s.autenticacion;
}

/**
 * Condiciones de §18.1 y §21.2 para «Cuota N pagada.»; todas a la vez. `owner` es el releído DESPUÉS de la espera.
 * 13p-1 (c): solo lee campos que entrega el servidor (el OK de W-HIP-02 con su `hecho_id`, el detalle releído: `estado`,
 * `estado_derivado`, `vinculos`, `cuota_ref`; el owner de /v1/yo) y los cruza con la identidad de la sesión; no deduce el éxito.
 * 13p-1 (b): `hecho_id = intencion_id` es CONTRATO de W-HIP-02 (primer envío y replay idempotente; tests/api/test_405 y test_390
 * PF-19-05). Un OK con otro `hecho_id` no acredita el éxito.
 */
export function acreditaExito(s: SesionPagoCuota, ok: OkPago | null, d: DetallePrevision, ctx: ContextoVigencia, owner: string | null): boolean {
  if (!sesionVigente(s, ctx)) return false;
  if (owner === null || owner !== s.owner) return false;
  if (!ok || !s.enviadas.includes(ok.intencion)) return false;
  if (ok.hecho_id !== ok.intencion) return false;
  if (d.id !== s.prevision_id || d.estado !== 'REALIZADA') return false;
  if (d.estado_derivado !== null) return false;
  if (!d.vinculos.some((v) => v.hecho_id === ok.hecho_id)) return false;
  const ref = d.cuota_ref ?? null;
  return ref !== null && ref.financiacion_id === s.financiacion_id && ref.numero_cuota === s.numero_cuota && ref.vencimiento_cuota === s.vencimiento_cuota;
}

/**
 * Consumo único indivisible (§19.1 punto 3, R27b): comprobar y consumir son UNA transición síncrona, antes de publicar. Si dos
 * callbacks llegan aquí en sucesión, el segundo ya ve la sesión CONSUMIDA y no publica.
 */
export function consumirExito(
  s: SesionPagoCuota, ok: OkPago | null, d: DetallePrevision, ctx: ContextoVigencia, owner: string | null, publicar: (texto: string) => void,
): boolean {
  if (!acreditaExito(s, ok, d, ctx, owner)) return false;
  s.estado = 'CONSUMIDA';
  publicar(textoCuotaPagada(s.numero_cuota));
  return true;
}
