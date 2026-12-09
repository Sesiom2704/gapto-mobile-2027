// ============================================================
// GAPTO MOBILE 2027
// Fichero: rentas.ts
// Ruta: mobile/src/api/rentas.ts
// Descripción: Cliente HTTP de las rentas de F06-04a (M3; contrato v0.4 §2, §4, §5 y §9; especificación de trabajo M3_API_LECTURAS v1.0). Lecturas: sonda de exposición `GET /v1/alquileres/estado` (§9.7: 200 = rentas disponibles; 404 o fallo de red = NO disponibles), L-REN-01 (`GET /v1/contratos/{id}/renta`), L-REN-03 (`GET /v1/previsiones/{id}/cobro-renta/admision`), L1 (`GET /v1/alquileres/tareas`), L-CTA (`GET /v1/cuentas/{id}/reparto?fecha=`) y L2 (ampliación de `GET /v1/contratos/{id}`, campos `duracion` y `fin_actual`, solo con el flag). Escritores W1–W6 sin cambio de semántica (DTO de HECHOS_M3_RENTAS §1.3–§1.7), con la clasificación de escritura de `cliente.ts` (OK / RECHAZADO(codigo, detalle) / INDETERMINADO: se reintenta la MISMA intención) y la cabecera `X-Gapto-Intencion-Id` que pone `crearLlamada`. Única excepción, SOLO en el cobro W2/W3 (`POST /v1/alquileres/cobro`, ruta de la cola `COBRO_RENTA`): un 404 SIN `codigo` tipado es la ruta inexistente del flag apagado (§9.7.5) y se entrega como rechazo `RUTA_NO_DISPONIBLE` («No disponible»), nunca como INDETERMINADO: no se reintenta. El resto de rutas conserva la clasificación vigente. Va aparte de `cliente.ts` (como `contratos.ts`) e importa de él. Concentra aquí las menciones de la categoría de la renta del cliente móvil (W1 y la regla de L-REN-01).
// Versión: 0.1.0 (F06-04a M3 (mandato 0e9c3045…, contrato v0.4 cc3e8185…))
// Versión: 0.3.0 (F06-04a M3 subsanación P3 (mandato 997f5115…, decisión 09b-1; DES-M3-05, AJ-CU3-07)): `AdmisionCobro.zona_propietario` (campo aditivo de L-REN-03).
// Versión: 0.2.0 (F06-04a M3 noche 07→08 (mandato f65023a8…, contrato v0.4.1 a82d4fd7…, decisión 07l)): campos aditivos de L-REN-01 para A2: `vivienda` (titularidad de hoy) y `tu_parte` de cada previsión.
// ============================================================

import { ConfigApi, crearLlamada, Respuesta } from './cliente';

// ------------------------------------------------------------------ L-REN-01
export type EstadoRenta = 'OK' | 'SIN_RENTA' | 'INCONSISTENTE';
export type TipoPrevisionRenta = 'MES' | 'MEDIO_MES' | 'COMPLEMENTARIA';
export type RamaCierre = 'COBRADA' | 'PERDONADA' | 'NO_COBRADA' | 'CANCELADA_POR_TERMINACION' | 'CANCELADA_OTRA' | 'OTRA';
export type AccionPrevisionRenta = 'COBRAR' | 'PERDONAR' | 'NO_COBRADA';

export interface PrevisionRenta {
  id: string;
  row_version: number;
  estado: 'ABIERTA' | 'REALIZADA' | 'OMITIDA' | 'CANCELADA' | string;
  /** Mes al que corresponde («2026-12»), distinto de la fecha de la ocurrencia. */
  clave_mes: string;
  fecha_esperada: string;
  importe_esperado: string | null;
  cubierto: string;
  /** null si el esperado es desconocido (nunca 0). */
  queda: string | null;
  tipo: TipoPrevisionRenta;
  /** null solo si está ABIERTA (también la parcialmente cubierta). */
  rama_cierre: RamaCierre | null;
  vencida: boolean;
  acciones: AccionPrevisionRenta[];
  /** A2 (D-M3-08, aditivo con el flag): tu parte del importe esperado según la titularidad en la fecha esperada; null si no se determina. */
  tu_parte?: string | null;
}

export interface RentaContrato {
  contrato_id: string;
  dia_funcional: string;
  estado_renta: EstadoRenta;
  codigo_inconsistencia: string | null;
  acciones: ('PRORROGAR' | 'TERMINAR')[];
  regla: { regla_id: string; importe: string; importe_medio_mes: string | null; categoria_id: string | null } | null;
  ultima_cuenta_cobro: { cuenta_id: string; nombre: string } | null;
  previsiones: PrevisionRenta[];
  /** A2 (D-M3-08, aditivo con el flag): titularidad de la vivienda HOY; null si no está determinada. */
  vivienda?: { propiedad_id: string; nombre: string; partes: ParteReparto[] } | null;
}

// ------------------------------------------------------------------ L-REN-03
export interface ObligacionPrevista {
  actor_id: string;
  tercero_id: string | null;
  nombre: string;
  importe: string;
}

export interface PropuestaCobro {
  prevision_id: string;
  row_version: number;
  importe: string;
  fecha: string;
  cuenta_id: string;
  cuenta_nombre: string;
}

export interface AdmisionCobro {
  prevision_id: string;
  contrato_id: string;
  dia_funcional: string;
  admisible: boolean;
  motivo: string | null;
  estado: string;
  cubierto: string;
  queda: string | null;
  fecha_esperada: string;
  propuesta: PropuestaCobro | null;
  modo_previsto: 'W2' | 'W3' | null;
  obligaciones_previstas: ObligacionPrevista[];
  /** DES-M3-05 (aditivo): IANA de la zona del propietario, la misma con la que el servidor calcula `dia_funcional`. Ausente en respuestas antiguas. */
  zona_propietario?: string | null;
}

// ------------------------------------------------------------------ L1
export type TareaAlquiler =
  | { clave: string; tipo: 'FIN_CONTRATO'; contrato_id: string; contrato_nombre: string; propiedad_nombre: string; fecha_fin_prevista: string; aviso: string; dias_restantes: number }
  | { clave: string; tipo: 'COMPLETA_RENTA'; contrato_id: string; contrato_nombre: string; propiedad_nombre: string };

export interface TareasAlquiler {
  dia_funcional: string;
  tareas: TareaAlquiler[];
}

// ------------------------------------------------------------------ L-CTA
export interface ParteReparto {
  actor_id: string;
  porcentaje: string;
  propio: boolean;
  tercero_id: string | null;
  nombre: string;
}

export interface RepartoCuenta {
  cuenta_id: string;
  nombre: string;
  fecha: string;
  /** null: cuenta propia sin participaciones en esa fecha. */
  reparto: ParteReparto[] | null;
}

// ------------------------------------------------------------------ L2
export interface DuracionContrato {
  modo: 'LLEVA' | 'DURO';
  desde: string;
  hasta: string;
  anios: number;
  meses: number;
  dias: number;
}

/** Ampliación aditiva de `GET /v1/contratos/{id}` (solo con el flag; ausente si está apagado). */
export interface AmpliacionContratoL2 {
  duracion?: DuracionContrato | null;
  fin_actual?: string | null;
}

// ------------------------------------------------------------------ W1–W6
export interface MarcaAlquiler {
  categoria_id: string;
  /** null = marcar la existente con su `row_version`; texto = crear la raíz. */
  nombre: string | null;
  row_version: number | null;
}

/** A1b: la marca de la categoría de las rentas (crear «Alquileres» o marcar una existente con su versión). */
export function componerMarcaAlquiler(e: { crear: true; id: string; nombre: string } | { crear: false; id: string; row_version: number }): MarcaAlquiler {
  return e.crear ? { categoria_id: e.id, nombre: e.nombre, row_version: null } : { categoria_id: e.id, nombre: null, row_version: e.row_version };
}

export interface PayloadAltaRenta {
  intencion_id: string;
  importe: string;
  importe_medio_mes?: string | null;
  categoria_id?: string | null;
  marca_alquiler?: MarcaAlquiler | null;
}

export interface ResultadoAltaRenta {
  contrato_id: string;
  regla_id: string;
  previsiones: { fecha_objetivo: string; fecha_esperada: string; importe: string; estado: string }[];
  idempotente: boolean;
  categoria_marcada?: unknown;
  modificadas?: unknown;
}

export interface PayloadCobroRenta {
  intencion_id: string;
  contrato_id: string;
  prevision_id: string;
  prevision_row_version: number;
  cuenta_id: string;
  fecha_cobro: string;
  importe: string;
  obligaciones: { actor_id: string; importe: string }[];
}

export interface ActorCobro {
  actor_id: string;
  propio: boolean;
  tercero_id: string | null;
  nombre: string;
}

export interface ResultadoCobroRenta {
  hecho_id: string;
  prevision_id: string;
  /** Solo informativo: el cliente NUNCA decide con `modo` (contrato §3: puede cambiar de W3 a W2 en el replay). */
  modo?: string;
  idempotente: boolean;
  atribuciones: { actor_id: string; importe: string }[];
  obligaciones: { actor_id: string; importe: string }[];
  /** L-ACT (aditivo): correspondencia actor → tercero de los actores del cobro. */
  actores?: ActorCobro[];
}

export interface PayloadPerdonRenta {
  intencion_id: string;
  contrato_id: string;
  prevision_id: string;
  prevision_row_version: number;
  motivo: string;
}

export interface ResultadoPerdonRenta {
  prevision_id: string;
  estado: string;
  idempotente: boolean;
}

export interface PayloadProrrogaRenta {
  intencion_id: string;
  contrato_id: string;
  /** Siempre explícita y siempre el último día de un mes (contrato §5.1). */
  nueva_fecha_fin: string;
  motivo: string;
}

export interface ResultadoProrrogaRenta {
  contrato_id: string;
  regla_id: string;
  fecha_fin_prevista: string;
  rama?: string | null;
  completada?: unknown;
  complementaria?: unknown;
  nuevas?: string[];
  idempotente: boolean;
  modificadas?: unknown;
}

export interface PayloadTerminacionRenta {
  intencion_id: string;
  contrato_id: string;
  fecha_fin_real: string;
  motivo: string;
  confirmada: boolean;
}

export interface ResultadoTerminacionRenta {
  contrato_id: string;
  regla_id: string;
  fecha_fin_real: string;
  canceladas?: string[];
  idempotente: boolean;
  modificadas?: unknown;
}

// ------------------------------------------------------------------ cliente
export interface ClienteRentas {
  /** Sonda de exposición (§9.7). true SOLO con 200 `{rentas: true}`; 404, otro código o fallo de red: false. */
  sonda(): Promise<boolean>;
  renta(contratoId: string): Promise<Respuesta<RentaContrato>>;
  admisionCobro(previsionId: string): Promise<Respuesta<AdmisionCobro>>;
  tareas(): Promise<Respuesta<TareasAlquiler>>;
  repartoCuenta(cuentaId: string, fecha: string): Promise<Respuesta<RepartoCuenta>>;
  altaRenta(contratoId: string, p: PayloadAltaRenta): Promise<Respuesta<ResultadoAltaRenta>>;
  cobrar(p: PayloadCobroRenta): Promise<Respuesta<ResultadoCobroRenta>>;
  perdonar(p: PayloadPerdonRenta): Promise<Respuesta<ResultadoPerdonRenta>>;
  prorrogar(p: PayloadProrrogaRenta): Promise<Respuesta<ResultadoProrrogaRenta>>;
  terminar(p: PayloadTerminacionRenta): Promise<Respuesta<ResultadoTerminacionRenta>>;
}

/** Código sintético de la ruta inexistente del cobro con el flag apagado (§9.7.5). */
export const CODIGO_RUTA_NO_DISPONIBLE = 'RUTA_NO_DISPONIBLE';
export const TEXTO_NO_DISPONIBLE = 'No disponible';

const GET: RequestInit = { method: 'GET' };
const post = (cuerpo: unknown): RequestInit => ({ method: 'POST', body: JSON.stringify(cuerpo) });
const CON = (id: string) => `/v1/contratos/${encodeURIComponent(id)}`;

/**
 * §9.7.5: solo para el cobro. Un 404 sin `codigo` de texto (la ruta no está registrada: flag apagado) se reescribe como
 * un 404 tipado `RUTA_NO_DISPONIBLE`, que `crearLlamada` clasifica RECHAZADO (definitivo, sin reintento). Un 404 tipado
 * (`AGREGADO_NO_ENCONTRADO`) y cualquier otra respuesta pasan sin tocar.
 */
export function fetchCobroConRutaInexistente(fetchImpl: typeof fetch): typeof fetch {
  return (async (url: RequestInfo | URL, init?: RequestInit) => {
    const r = await fetchImpl(url as never, init);
    if (r.status !== 404) return r;
    let cuerpo: unknown = null;
    try {
      cuerpo = await r.json();
    } catch {
      cuerpo = null;
    }
    const tipado = !!cuerpo && typeof (cuerpo as { codigo?: unknown }).codigo === 'string';
    const final = tipado ? cuerpo : { codigo: CODIGO_RUTA_NO_DISPONIBLE, mensaje: TEXTO_NO_DISPONIBLE, reintentable: false };
    return { ok: false, status: 404, json: async () => final } as unknown as Response;
  }) as typeof fetch;
}

export function crearClienteRentas(cfg: ConfigApi, fetchImpl: typeof fetch = fetch): ClienteRentas {
  const llamar = crearLlamada(cfg, fetchImpl);
  const llamarCobro = crearLlamada(cfg, fetchCobroConRutaInexistente(fetchImpl));
  return {
    sonda: async () => {
      try {
        const r = await llamar<{ rentas?: boolean }>('/v1/alquileres/estado', GET, false);
        return r.tipo === 'OK' && !!r.datos && r.datos.rentas === true;
      } catch {
        return false;
      }
    },
    renta: (id) => llamar(`${CON(id)}/renta`, GET, false),
    admisionCobro: (id) => llamar(`/v1/previsiones/${encodeURIComponent(id)}/cobro-renta/admision`, GET, false),
    tareas: () => llamar('/v1/alquileres/tareas', GET, false),
    repartoCuenta: (id, fecha) => llamar(`/v1/cuentas/${encodeURIComponent(id)}/reparto?fecha=${encodeURIComponent(fecha)}`, GET, false),
    altaRenta: (id, p) => llamar(`${CON(id)}/renta`, post(p), true),
    cobrar: (p) => llamarCobro('/v1/alquileres/cobro', post(p), true),
    perdonar: (p) => llamar('/v1/alquileres/perdon', post(p), true),
    prorrogar: (p) => llamar('/v1/alquileres/prorroga', post(p), true),
    terminar: (p) => llamar('/v1/alquileres/terminacion', post(p), true),
  };
}
