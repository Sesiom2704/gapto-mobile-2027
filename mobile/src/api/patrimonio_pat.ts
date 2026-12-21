// ============================================================
// GAPTO MOBILE 2027
// Fichero: patrimonio_pat.ts
// Ruta: mobile/src/api/patrimonio_pat.ts
// Descripción: Cliente HTTP de B3-UI · vistas patrimoniales y Mis deudas (F06-06 PAT; contrato tanda A v0.2.2 §A3.2, §A3.2 bis y §A3.3; decisiones 04h, 04i y 09r). Solo consume lo que el servidor ya expone (sin tocar DTO, lectores ni escritores): L-PAT-A (neto), L-PAT-F (te deben y debes), L-PAT-B (flujos), L-PAT-C (ocupación), L-PAT-E (series calculadas), el resumen compuesto (una sola foto REPEATABLE READ con un solo «hoy»), L-FIN-LIST, L-FIN-ID, W-E11 (banco y nombre) y W-E13 (cuenta de cargo desde la cuota N). Los tipos copian el JSON de `backend/app/patrimonio/vistas/*.py` tal cual: importes y porcentajes como texto exacto, `null` = desconocido (nunca 0). Va aparte de `cliente.ts` (que no se toca) e importa de él como `patrimonio.ts`. Escrituras con la clasificación 'CAMBIO' (replay idempotente por `intencion_id`; indeterminado = volver a cargar antes de repetir).
// Versión: 0.1.0 (F06 TU-F06 B3-UI, rama b3-ui-pat; mandato de auditoría y B3-UI v1.0, PARTE 2; decisión 13g)
// Versión: 0.2.0 (F06 S-AUD-1 fase 2 · B3 · O-E4-01, AJ-C33-11; decisión 13p-3): reanclaje al DTO del servidor. L-PAT-F ya no trae `ocultas` (sin recuento de lo oculto) y `motivos_no_exhaustivo` lleva la causa genérica SALDOS_NO_EXPUESTOS; con el flag de rentas apagado, ni `faltan[]` ni `componentes` ni `contrapartes` traen posiciones ocultas.
// Versión: 0.2.1 (F06 1217q PAT500 · F06-91): `contrapartes[].actor_id` admite null (posiciones sin contraparte de la carga real).
// Versión: 0.2.2 (F06 1220 UI · decisión 17ae): `DeudaPat.cuotas_pagadas` opcional y aditivo (tercer dato de la tarjeta de deuda); el servidor aún no lo envía.
// Versión: 0.2.3 (F06 1221 CLI · decisiones 17aa y 17as): `contrapartes[].tercero_id` opcional y aditivo (para «Liquidar» desde la ficha de contraparte); el servidor aún no lo envía.
// Versión: 0.2.4 (F06 1221 LPATF · decisiones 17aa y 17as): el servidor ya envía `contrapartes[].tercero_id` y, por posición, `detalle.tercero_id` y `detalle.fecha_origen` (L-PAT-F 0.3.0, aditivo, null si no consta); tipo `DetallePosicionTeDeben` opcional y sin cambio de pantallas.
// ============================================================

import { ConfigApi, crearLlamada, Respuesta } from './cliente';

export type EstadoPat = 'CONOCIDO' | 'PARCIAL' | 'DESCONOCIDO' | 'NO_APLICA' | 'PREVISTO' | 'MAS_ADELANTE';
export type BasePat = 'MI_PARTE' | 'TOTAL';
export const BASES_PAT: readonly BasePat[] = ['MI_PARTE', 'TOTAL'];

/** comun.Componente.json(). `total` y `mi_parte` firmados (lo que suma al neto); null = desconocido. */
export interface ComponentePat {
  tipo: 'PROPIEDAD' | 'CUENTA' | 'FINANCIACION' | 'POSICION';
  id: string;
  nombre: string | null;
  moneda: string;
  estado: EstadoPat;
  total: string | null;
  mi_parte: string | null;
  porcentaje_propio: string | null;
  motivos: string[];
  detalle?: Record<string, unknown>;
}

/** comun.agregado_json(): C-03 (suma de conocidos; PARCIAL = subtotal conocido; DESCONOCIDO sin importe). */
export interface AgregadoPat {
  estado: EstadoPat;
  importe: string | null;
  motivos: string[];
  faltan: { tipo: string; id: string; nombre: string | null; motivos: string[] }[];
  no_incluidos: ComponentePat[];
  rotulo?: 'SUBTOTAL_CONOCIDO';
}

export interface BaseNeto {
  neto: AgregadoPat;
  propiedades: AgregadoPat;
  cuentas: AgregadoPat;
  deudas: AgregadoPat;
  posiciones: AgregadoPat;
}

/** L-PAT-A. Con fecha futura: NO_APLICA sin bases. */
export interface NetoPat {
  fecha: string;
  hoy: string;
  reglas: string;
  estado?: 'NO_APLICA';
  motivo?: string;
  moneda?: string;
  bases?: Record<BasePat, BaseNeto>;
  componentes?: ComponentePat[];
  deduplicadas?: { id: string; nombre: string | null; motivo: string; financiacion_id: string }[];
}

/** L-PAT-F, `posiciones[].detalle` (aditivo 1221 LPATF): `fecha_origen` ISO (fecha_inicio_seguimiento) o null; `tercero_id` de la contraparte o null. */
export interface DetallePosicionTeDeben {
  tipo?: 'DERECHO_COBRO' | 'OBLIGACION_PAGO';
  contraparte_actor_id?: string | null;
  tercero_id?: string | null;
  fecha_origen?: string | null;
  eliminada_en_total?: boolean;
}

/** L-PAT-F. */
export interface TeDebenPat {
  hoy: string;
  moneda: string;
  reglas: string;
  exhaustivo: boolean;
  motivos_no_exhaustivo: string[];
  te_deben: Record<BasePat, AgregadoPat>;
  debes: Record<BasePat, AgregadoPat>;
  contrapartes: { actor_id: string | null; nombre: string | null; /** 1221 LPATF, aditivo: tercero de la contraparte; null en «Sin dato» (sin él no hay «Liquidar»). */ tercero_id?: string | null; te_debe: Record<BasePat, AgregadoPat>; debes: Record<BasePat, AgregadoPat>; posiciones: ComponentePat[] }[];
  deduplicadas: { id: string; nombre: string | null; motivo: string; financiacion_id: string }[];
}

export interface ImporteEstadoPat {
  estado: EstadoPat;
  importe: string | null;
  motivos: string[];
}

/** flujos.Suma.json(): una cifra al 100 % y la de tu parte, cada una con su estado. */
export interface SumaPat {
  total: ImporteEstadoPat;
  mi_parte: ImporteEstadoPat;
}

export interface FlujoVivienda {
  propiedad_id: string;
  nombre: string;
  rentas: SumaPat;
  gastos_operativos: SumaPat;
  costes_ligados_a_prestamos: SumaPat;
  noi: SumaPat;
}

/** L-PAT-B. Periodo [desde, hasta_exclusiva). */
export interface FlujosPat {
  desde: string;
  hasta_exclusiva: string;
  hoy: string;
  rotulos: string[];
  reglas: string;
  moneda: string;
  estado: EstadoPat;
  viviendas?: FlujoVivienda[];
  agregado?: { rentas: SumaPat; gastos_operativos: SumaPat; costes_ligados_a_prestamos: SumaPat; noi: SumaPat } | null;
  sin_imputar?: { efecto_id: string; hecho_id: string; fecha: string; motivo: string; viviendas: string[] }[];
}

export interface OcupacionVivienda {
  propiedad_id: string;
  nombre: string;
  estado: EstadoPat;
  valor: string | null;
  motivos: string[];
  dias_ocupados?: number;
  dias_disponibles?: number;
  dias_sin_confirmar?: number;
  habitaciones?: number | null;
  por_habitaciones?: boolean;
}

/** L-PAT-C. */
export interface OcupacionPat {
  desde: string;
  hasta_exclusiva: string;
  hoy: string;
  rotulos: string[];
  estado: EstadoPat;
  viviendas: OcupacionVivienda[];
}

export interface PuntoSerie {
  mes: string;
  fecha_stock: string;
  neto: Record<BasePat, AgregadoPat>;
  noi: SumaPat | { estado: EstadoPat; motivos: string[] };
}

/** L-PAT-E. `naturaleza` siempre SERIE_CALCULADA (09r-4): se calcula al pedirla, sin snapshots. */
export interface SeriePat {
  naturaleza: 'SERIE_CALCULADA';
  reglas: string;
  hoy: string;
  desde: string;
  hasta: string;
  moneda: string;
  puntos: PuntoSerie[];
}

/** Resumen compuesto: neto, te deben, flujos y ocupación de UNA foto y un «hoy». */
export interface ResumenPat {
  hoy: string;
  neto: NetoPat;
  te_deben: TeDebenPat;
  flujos: FlujosPat;
  ocupacion: OcupacionPat;
}

export interface InteresesPat {
  estado: EstadoPat;
  total: string | null;
  motivos: string[];
  /** DESCONOCIDO o NO_APLICA en todo el préstamo: null. */
  mi_parte: null | { estado: EstadoPat; importe: string | null; motivos: string[] };
  pagos?: number;
  ventana: [string, string];
}

export interface FinanciadorPat {
  actor_id: string;
  tercero_id: string | null;
  nombre: string | null;
}

export interface DeudaPat {
  financiacion_id: string;
  nombre: string;
  row_version: number;
  tipo_financiacion: string;
  estado: string;
  terminada: boolean;
  moneda: string;
  financiador: FinanciadorPat | null;
  capital_contratado: string | null;
  fecha_inicio: string | null;
  fecha_fin_prevista: string | null;
  porcentaje_propio: string | null;
  deuda: { estado: EstadoPat; total: string | null; motivos: string[]; mi_parte: ImporteEstadoPat };
  intereses_12m: InteresesPat;
  /** 17ae: cuotas ya pagadas (y total si se conoce). ADITIVO y OPCIONAL: hoy L-FIN-LIST no lo expone (el cliente pinta «—» con su causa). */
  cuotas_pagadas?: { pagadas: number; total: number | null } | null;
  vivienda: { estado: 'MAS_ADELANTE'; motivo: string };
}

/** L-FIN-LIST. */
export interface ListaDeudasPat {
  hoy: string;
  moneda: string;
  total_deuda: Record<BasePat, AgregadoPat>;
  financiaciones: DeudaPat[];
  terminadas: DeudaPat[];
}

export type EstadoCuotaPat = 'PAGADA' | 'PENDIENTE' | 'VENCIDA' | 'SIN_PREVISION' | string;

export interface CuotaPat {
  numero: number;
  vencimiento: string;
  cuota: string | null;
  interes: string | null;
  capital: string | null;
  estado: EstadoCuotaPat;
  prevision_id: string | null;
  cuenta_cargo_id: string | null;
  hecho_pago_id: string | null;
}

export interface ActividadDeudaPat {
  hecho_id: string;
  fecha: string;
  concepto: string | null;
  importe: string | null;
  tipo_hecho: string;
}

/** L-FIN-ID (E8–E12). */
export interface FichaDeudaPat extends DeudaPat {
  cuotas: CuotaPat[];
  actividad: ActividadDeudaPat[];
  mas: {
    banco: FinanciadorPat | null;
    nombre: string;
    row_version: number;
    titularidad: { actor_id: string; porcentaje: string; yo: boolean; vigente_desde?: string; vigente_hasta?: string | null; nombre?: string | null }[];
    condiciones: unknown[];
  };
}

export interface PayloadBancoNombre {
  intencion_id: string;
  row_version: number;
  nombre?: string | null;
  banco_tercero_id?: string | null;
}

export interface PayloadCuentaCargo {
  intencion_id: string;
  row_version: number;
  desde_cuota: number;
  cuenta_id: string;
}

export interface ResultadoEdicionDeuda {
  financiacion_id: string;
  nombre?: string;
  row_version: number;
  idempotente: boolean;
}

export interface ClientePat {
  resumen(desde: string, hastaExclusiva: string): Promise<Respuesta<ResumenPat>>;
  ocupacion(desde: string, hastaExclusiva: string, propiedadId?: string): Promise<Respuesta<OcupacionPat>>;
  series(desde: string, hasta: string, propiedadId?: string): Promise<Respuesta<SeriePat>>;
  deudas(): Promise<Respuesta<ListaDeudasPat>>;
  deuda(financiacionId: string): Promise<Respuesta<FichaDeudaPat>>;
  bancoNombre(financiacionId: string, p: PayloadBancoNombre): Promise<Respuesta<ResultadoEdicionDeuda>>;
  cuentaCargo(financiacionId: string, p: PayloadCuentaCargo): Promise<Respuesta<ResultadoEdicionDeuda>>;
}

const GET: RequestInit = { method: 'GET' };
const post = (cuerpo: unknown): RequestInit => ({ method: 'POST', body: JSON.stringify(cuerpo) });
const q = (x: Record<string, string | undefined>) =>
  Object.entries(x)
    .filter(([, v]) => v !== undefined)
    .map(([k, v]) => `${k}=${encodeURIComponent(v as string)}`)
    .join('&');
const fin = (id: string) => `/v1/financiaciones/${encodeURIComponent(id)}`;

export function crearClientePat(cfg: ConfigApi, fetchImpl: typeof fetch = fetch): ClientePat {
  const llamar = crearLlamada(cfg, fetchImpl);
  return {
    resumen: (desde, hasta) => llamar(`/v1/patrimonio/resumen?${q({ desde, hasta })}`, GET, false),
    ocupacion: (desde, hasta, propiedad_id) => llamar(`/v1/patrimonio/ocupacion?${q({ desde, hasta, propiedad_id })}`, GET, false),
    series: (desde, hasta, propiedad_id) => llamar(`/v1/patrimonio/series?${q({ desde, hasta, propiedad_id })}`, GET, false),
    deudas: () => llamar('/v1/financiaciones', GET, false),
    deuda: (id) => llamar(fin(id), GET, false),
    bancoNombre: (id, p) => llamar(`${fin(id)}/banco-nombre`, post(p), 'CAMBIO'),
    cuentaCargo: (id, p) => llamar(`${fin(id)}/cuenta-cargo`, post(p), 'CAMBIO'),
  };
}
