// ============================================================
// GAPTO MOBILE 2027
// Fichero: rentasApp.ts
// Ruta: mobile/src/state/rentasApp.ts
// Descripción: Rentas de F06-04a M3 en la app. (1) Recursos por cliente: `recursosRentas(cliente)` da el cliente de rentas y el de contratos que acompañan al `ClienteApi` de la app (por defecto, los de `configApi`; las pruebas los asocian con `asociarRentas`). Los usan la cola (`COBRO_RENTA` y la relectura de §5.4) y las pantallas. (2) Frontera de exposición en el cliente (§9.7.4): `SondaRentas` consulta `GET /v1/alquileres/estado` y solo con un 200 `{rentas: true}` declara las rentas DISPONIBLES; un 404, otro código o un fallo de red las deja NO disponibles y la app no muestra navegación, CTA ni acciones rápidas de rentas. La sonda no es la frontera (lo es el servidor): solo evita ofrecer lo que no existe. `useRentasDisponibles` la consulta una vez por cliente y re-renderiza al saberlo; se puede volver a comprobar con `comprobar()`. `rentasAsociadas` devuelve null si nadie asoció los recursos (pruebas antiguas y dobles): sin ellos la app se comporta como con el flag apagado.
// Versión: 0.1.0 (F06-04a M3 (mandato 0e9c3045…, contrato v0.4 cc3e8185…))
// ============================================================

import { useCallback, useEffect, useRef, useSyncExternalStore } from 'react';

import type { ClienteApi } from '../api/cliente';
import { configApi } from '../api/config';
import { ClienteContratos, crearClienteContratos } from '../api/contratos';
import { ClienteRentas, crearClienteRentas } from '../api/rentas';
import type { Relectura } from '../domain/rentas';

export interface RecursosRentas {
  rentas: ClienteRentas;
  contratos: ClienteContratos;
}

const recursos = new WeakMap<object, RecursosRentas>();

/** Asocia al cliente de la app sus clientes de rentas y contratos (pruebas y raíz de la app). */
export function asociarRentas(cliente: ClienteApi, r: RecursosRentas): void {
  recursos.set(cliente, r);
}

export function recursosRentas(cliente: ClienteApi): RecursosRentas {
  let r = recursos.get(cliente);
  if (!r) {
    r = { rentas: crearClienteRentas(configApi), contratos: crearClienteContratos(configApi) };
    recursos.set(cliente, r);
  }
  return r;
}

/** Recursos asociados al cliente, o null si nadie los asoció (pantallas: sin ellos no hay rentas que mostrar). */
export function rentasAsociadas(cliente: ClienteApi): RecursosRentas | null {
  return recursos.get(cliente) ?? null;
}

/** §5.4: relee la renta (L-REN-01) y el contrato. Sin la renta, FALLO; el contrato es opcional (nombre y fin real). */
export async function releerRenta(r: RecursosRentas, contratoId: string): Promise<Relectura> {
  try {
    const [renta, contrato] = await Promise.all([r.rentas.renta(contratoId), r.contratos.contrato(contratoId).catch(() => null)]);
    if (renta.tipo !== 'OK') return { tipo: 'FALLO' };
    const c = contrato && contrato.tipo === 'OK' ? { nombre: contrato.datos.contrato.nombre, fecha_fin_real: contrato.datos.contrato.fecha_fin_real } : null;
    return { tipo: 'OK', renta: renta.datos, contrato: c };
  } catch {
    return { tipo: 'FALLO' };
  }
}

// ---------------------------------------------------------------- sonda (§9.7)
export type EstadoSonda = 'DESCONOCIDO' | 'DISPONIBLE' | 'NO_DISPONIBLE';

export class SondaRentas {
  private estadoActual: EstadoSonda = 'DESCONOCIDO';
  private oyentes = new Set<() => void>();
  private enCurso: Promise<EstadoSonda> | null = null;

  constructor(private rentas: Pick<ClienteRentas, 'sonda'>) {}

  estado(): EstadoSonda {
    return this.estadoActual;
  }

  suscribir(o: () => void): () => void {
    this.oyentes.add(o);
    return () => this.oyentes.delete(o);
  }

  /** Consulta la sonda (una sola a la vez). Solo un 200 `{rentas: true}` da DISPONIBLE. */
  comprobar(): Promise<EstadoSonda> {
    if (this.enCurso) return this.enCurso;
    this.enCurso = (async () => {
      let ok = false;
      try {
        ok = (await this.rentas.sonda()) === true;
      } catch {
        ok = false;
      }
      this.estadoActual = ok ? 'DISPONIBLE' : 'NO_DISPONIBLE';
      this.enCurso = null;
      for (const o of [...this.oyentes]) o();
      return this.estadoActual;
    })();
    return this.enCurso;
  }
}

const sondas = new WeakMap<object, SondaRentas>();

export function sondaDe(rentas: ClienteRentas): SondaRentas {
  let s = sondas.get(rentas);
  if (!s) {
    s = new SondaRentas(rentas);
    sondas.set(rentas, s);
  }
  return s;
}

/** true SOLO si la sonda respondió 200 `{rentas: true}` (§9.7.4). Mientras no se sabe, false. */
export function useRentasDisponibles(rentas: ClienteRentas): boolean {
  const sonda = sondaDe(rentas);
  const pedida = useRef(false);
  const sub = useCallback((f: () => void) => sonda.suscribir(f), [sonda]);
  const estado = useSyncExternalStore(sub, () => sonda.estado());
  useEffect(() => {
    if (pedida.current || sonda.estado() !== 'DESCONOCIDO') return;
    pedida.current = true;
    void sonda.comprobar();
  }, [sonda]);
  return estado === 'DISPONIBLE';
}

const SIN_SONDA = { suscribir: () => () => undefined, estado: (): EstadoSonda => 'NO_DISPONIBLE' };

/** Como `useRentasDisponibles`, pero sin cliente de rentas (no asociado): siempre false. */
export function useRentasDisponiblesOpcional(rentas: ClienteRentas | null | undefined): boolean {
  const sonda = rentas ? sondaDe(rentas) : null;
  const sub = useCallback((f: () => void) => (sonda ? sonda.suscribir(f) : SIN_SONDA.suscribir()), [sonda]);
  const estado = useSyncExternalStore(sub, () => (sonda ? sonda.estado() : SIN_SONDA.estado()));
  useEffect(() => {
    if (sonda && sonda.estado() === 'DESCONOCIDO') void sonda.comprobar();
  }, [sonda]);
  return estado === 'DISPONIBLE';
}
