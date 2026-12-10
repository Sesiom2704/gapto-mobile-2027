// ============================================================
// GAPTO MOBILE 2027
// Fichero: fianza.ts
// Ruta: mobile/src/api/fianza.ts
// Descripción: Cliente HTTP de la fianza real de un contrato (F06 T5 · E5 op 8 mínima; CONTRATO_E5_OP8_MIN v0.2.3 §6). Lectura GET /v1/contratos/{id}/fianza (ficha: estado del par, fianza, depósito con sus recuperaciones, acciones orientativas y alcance de la titularidad) y las tres escrituras R (POST …/fianza), D (…/fianza/deposito) y V (…/fianza/recuperacion) con la clasificación de ESCRITURA: indeterminado = reenviar la MISMA intención (el servidor la reconoce por su sello y responde el resultado original con `idempotente: true`). Las escrituras salen SIEMPRE por la partición de fianzas de COLA-AR (C-6; `colaFianzaDe`), nunca directamente desde una pantalla. Importes como texto exacto. Va aparte de `cliente.ts` (que no se toca) e importa de él como `contratos.ts`.
// Versión: 0.1.0 (F06 T5 E5 op 8 mínima, parte B, B7)
// ============================================================

import { ConfigApi, crearLlamada, Respuesta } from './cliente';

export type EstadoFianza = 'AUSENTE' | 'ACTIVA' | 'INCONSISTENTE';
export type EstadoDeposito = 'AUSENTE' | 'ACTIVA' | 'LIQUIDADA' | 'INCONSISTENTE';
export type ParFianza = 'AUSENCIA_LEGITIMA' | 'FIANZA_SIN_DEPOSITO' | 'DEPOSITO_VIVO' | 'RECUPERACION_TERMINADA' | 'INCONSISTENTE';
export type OrigenContrato = 'NUEVO' | 'LEGACY_V3' | 'INCIERTO';
export type AlcanceTitularidad = 'EXCLUSIVA' | 'CAMBIADA' | 'NO_ACREDITADA';

export interface BloqueNominal {
  entidad_id: string;
  row_version: number;
  estado: string;
  motivo: string | null;
  estado_fisico: 'ACTIVA' | 'CERRADA' | null;
  motivo_cierre: string | null;
  fecha_cierre: string | null;
  /** null = sin cifra válida (inconsistente). */
  importe: string | null;
  /** null = indeterminado: nunca 0. */
  saldo: string | null;
  fecha: string | null;
  moneda: string | null;
  contraparte: { tercero_id: string; nombre: string | null } | null;
  cuenta: { cuenta_id: string; nombre: string | null } | null;
}

export interface FichaFianza {
  contrato_id: string;
  contrato_row_version: number;
  origen: OrigenContrato;
  par: ParFianza;
  motivo: string | null;
  fianza: BloqueNominal | null;
  deposito: (BloqueNominal & { recuperaciones: { fecha: string; importe: string }[] }) | null;
  acciones: Record<'registrar' | 'depositar' | 'recuperar', { permitida: boolean; motivo: string | null }>;
  alcance_titularidad: AlcanceTitularidad;
}

export interface PayloadFianza {
  intencion_id: string;
  importe: string;
  fecha: string;
  cuenta_id: string;
  acreedor_tercero_id: string;
  contrato_row_version: number;
}
export interface PayloadDeposito {
  intencion_id: string;
  importe: string;
  fecha: string;
  cuenta_id: string;
  organismo_tercero_id: string;
  contrato_row_version: number;
}
export interface PayloadRecuperacion {
  intencion_id: string;
  importe: string;
  fecha: string;
  cuenta_id: string;
  deposito_row_version: number;
}

export interface ResultadoFianza {
  operacion: 'FIANZA_R' | 'FIANZA_D' | 'FIANZA_V';
  contrato_id: string;
  entidad_id: string;
  intencion_id: string;
  idempotente: boolean;
  /** Resultado ORIGINAL de la operación (en un replay, el sellado). */
  resultado: Record<string, unknown>;
  /** Estado de hoy, separado del resultado. */
  estado_actual: Record<string, unknown>;
}

export interface ClienteFianza {
  ficha(contratoId: string): Promise<Respuesta<FichaFianza>>;
  registrar(contratoId: string, p: PayloadFianza): Promise<Respuesta<ResultadoFianza>>;
  depositar(contratoId: string, p: PayloadDeposito): Promise<Respuesta<ResultadoFianza>>;
  recuperar(contratoId: string, p: PayloadRecuperacion): Promise<Respuesta<ResultadoFianza>>;
}

const FZ = (id: string) => `/v1/contratos/${encodeURIComponent(id)}/fianza`;
const post = (cuerpo: unknown): RequestInit => ({ method: 'POST', body: JSON.stringify(cuerpo) });

export function crearClienteFianza(cfg: ConfigApi, fetchImpl: typeof fetch = fetch): ClienteFianza {
  const llamar = crearLlamada(cfg, fetchImpl);
  return {
    ficha: (id) => llamar(FZ(id), { method: 'GET' }, false),
    registrar: (id, p) => llamar(FZ(id), post(p), true),
    depositar: (id, p) => llamar(`${FZ(id)}/deposito`, post(p), true),
    recuperar: (id, p) => llamar(`${FZ(id)}/recuperacion`, post(p), true),
  };
}
