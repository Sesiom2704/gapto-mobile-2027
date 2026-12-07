// ============================================================
// GAPTO MOBILE 2027
// Fichero: gestoRenta.ts
// Ruta: mobile/src/state/gestoRenta.ts
// Descripción: Gesto de cobro de una renta (B1; contrato v0.4 §5.2, §9.5 y §9.6), sin React. `gestoCobroRenta` toma la admisión de la caché si es del día funcional actual y, si no, vuelve a consultar L-REN-03 ANTES de fijar nada (§9.6); decide con `decidirGesto` (§9.5) y SOLO en la fila 7 entrega a la cola COLA-AR una intención `COBRO_RENTA` cuyo payload se congela al deslizar (previsión, versión, importe, fecha funcional de ese momento, cuenta e identidad). En cualquier otra fila devuelve la decisión para que la pantalla abra B3b, B5 o nada; nunca escribe. El gesto no hace ningún POST: el envío sale de la cola al vencer los 5 s de «Deshacer».
// Versión: 0.1.0 (F06-04a M3 (mandato 0e9c3045…, contrato v0.4 cc3e8185…))
// ============================================================

import type { Respuesta } from '../api/cliente';
import type { AdmisionCobro } from '../api/rentas';
import { admisionVigente, congelarCobro, decidirGesto, type DecisionGesto } from '../domain/rentas';
import { textosCobroRenta } from '../domain/textosCola';
import type { RutaCola, TextosCola } from './colaAccionRapida';

/** Lo que el gesto entrega a la cola (la forma de `AccionFinanciera` de `useAccionFinanciera`). */
export interface AccionCobroRenta {
  clave: string;
  ruta: RutaCola;
  recursoId: string | null;
  textos: TextosCola;
  componer: (intencionId: string) => Record<string, unknown> & { intencion_id: string };
}

export interface DependenciasGesto {
  fila: { id: string; concepto: string };
  /** Admisiones leídas con las filas (por previsión). Se actualiza con la nueva consulta. */
  cache: Map<string, AdmisionCobro>;
  /** Día funcional actual (al deslizar). */
  diaActual: string;
  consultar: (previsionId: string) => Promise<Respuesta<AdmisionCobro>>;
  lanzar: (a: AccionCobroRenta) => boolean;
}

/** B1: decide y, solo si cobra, lanza la intención congelada. Devuelve la decisión (la pantalla abre lo que toque). */
export async function gestoCobroRenta(d: DependenciasGesto): Promise<DecisionGesto> {
  const l = await admisionVigente(d.cache.get(d.fila.id) ?? null, d.diaActual, () => d.consultar(d.fila.id));
  if (l.tipo === 'OK') d.cache.set(d.fila.id, l.datos);
  const decision = decidirGesto(l);
  if (decision.accion !== 'COBRAR') return decision;
  const a = decision.admision;
  const importe = a.propuesta?.importe ?? '';
  const lanzada = d.lanzar({
    clave: d.fila.id,
    ruta: 'COBRO_RENTA',
    recursoId: d.fila.id,
    textos: textosCobroRenta(d.fila.concepto, importe),
    componer: (intencionId) => congelarCobro(a, intencionId) as unknown as Record<string, unknown> & { intencion_id: string },
  });
  if (!lanzada) return { fila: 2, accion: 'NINGUNA', estado: 'EN_CURSO' };
  return decision;
}
