// ============================================================
// GAPTO MOBILE 2027
// Fichero: cuentas.ts
// Ruta: mobile/src/api/cuentas.ts
// Descripción: Cliente HTTP de F06 0912N · UX-4 Cuentas (CONTRATO_F06-UX4_CUENTAS_v0.8): opciones del alta, O1 (alta) y O3 (editar nombre y banco). Las rutas del servidor NO están expuestas (interruptor `cuentas_ux4`, mandato «Exponer nada»); este cliente solo lo usan las pantallas bajo la prop `altaCuentas`, que App no pasa. Escrituras con la clasificación 'CAMBIO' (replay por `intencion_id`). Importes y porcentajes viajan como texto exacto. `saldo_apertura: null` = saldo DESCONOCIDO (nunca 0).
// Versión: 0.1.0 (F06 0912N, rama ta-cuentas-o1o3)
// ============================================================

import type { CapacidadRegistro } from '../domain/capacidades';
import { ConfigApi, crearLlamada, Respuesta } from './cliente';

export type TipoCuenta = 'CORRIENTE' | 'AHORRO' | 'EFECTIVO' | 'CREDITO';

export interface OpcionTipo {
  tipo: TipoCuenta;
  naturaleza: 'ACTIVO' | 'PASIVO';
  computa_liquidez: boolean;
  computa_patrimonio: boolean;
  permite_negativo: boolean;
  banco: 'OBLIGATORIO' | 'NO_ADMITE';
  capacidades_propuestas: CapacidadRegistro[];
}

export interface OpcionesAlta {
  tipos: OpcionTipo[];
  bancos: { tercero_id: string; nombre: string }[];
  actores: { actor_id: string; yo: boolean; nombre: string }[];
}

export interface FichaCuenta {
  cuenta_id: string;
  nombre: string;
  tipo: string;
  naturaleza: string;
  moneda: string;
  saldo_apertura: string | null;
  fecha_apertura: string | null;
  computa_liquidez: boolean;
  computa_patrimonio: boolean;
  permite_negativo: boolean;
  estado: 'ACTIVA' | 'DESHABILITADA' | 'CERRADA';
  row_version: number;
  banco: { tercero_id: string; nombre: string } | null;
  participaciones: { actor_id: string; porcentaje: string; vigente_desde: string; vigente_hasta: string | null }[];
  capacidades: string[];
}

export interface PayloadAltaCuenta {
  intencion_id: string;
  nombre: string;
  tipo: TipoCuenta;
  banco_tercero_id?: string;
  saldo_apertura?: string;
  fecha_apertura?: string;
  participaciones: { actor_id: string; porcentaje: string }[];
  capacidades: CapacidadRegistro[];
}

export interface PayloadEdicionCuenta {
  intencion_id: string;
  row_version: number;
  nombre?: string;
  banco_tercero_id?: string;
}

export interface ResultadoCuenta {
  cuenta: FichaCuenta;
  idempotente: boolean;
}

export interface ClienteCuentas {
  opcionesAlta(): Promise<Respuesta<OpcionesAlta>>;
  fichaCuenta(cuentaId: string): Promise<Respuesta<FichaCuenta>>;
  altaCuenta(p: PayloadAltaCuenta): Promise<Respuesta<ResultadoCuenta>>;
  editarCuenta(cuentaId: string, p: PayloadEdicionCuenta): Promise<Respuesta<ResultadoCuenta>>;
}

const GET: RequestInit = { method: 'GET' };

export function crearClienteCuentas(cfg: ConfigApi, fetchImpl: typeof fetch = fetch): ClienteCuentas {
  const llamar = crearLlamada(cfg, fetchImpl);
  return {
    opcionesAlta: () => llamar('/v1/cuentas/alta/opciones', GET, false),
    fichaCuenta: (id) => llamar(`/v1/cuentas/${encodeURIComponent(id)}/ficha`, GET, false),
    altaCuenta: (p) => llamar('/v1/cuentas', { method: 'POST', body: JSON.stringify(p) }, 'CAMBIO'),
    editarCuenta: (id, p) => llamar(`/v1/cuentas/${encodeURIComponent(id)}`, { method: 'PATCH', body: JSON.stringify(p) }, 'CAMBIO'),
  };
}
