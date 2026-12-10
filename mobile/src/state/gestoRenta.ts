// ============================================================
// GAPTO MOBILE 2027
// Fichero: gestoRenta.ts
// Ruta: mobile/src/state/gestoRenta.ts
// Descripción: Gesto de cobro de una renta (B1; contrato v0.4 §5.2, §9.5 y §9.6), sin React. `gestoCobroRenta` toma la admisión de la caché si es del día funcional actual y, si no, vuelve a consultar L-REN-03 ANTES de fijar nada (§9.6); decide con `decidirGesto` (§9.5) y SOLO en la fila 7 entrega a la cola COLA-AR una intención `COBRO_RENTA` cuyo payload se congela al deslizar (previsión, versión, importe, fecha funcional de ese momento, cuenta e identidad). En cualquier otra fila devuelve la decisión para que la pantalla abra B3b, B5 o nada; nunca escribe. El gesto no hace ningún POST: el envío sale de la cola al vencer los 5 s de «Deshacer».
// Versión: 0.2.0 (F06-04a M3 subsanación P3 (mandato 997f5115…, decisión 09b-1; DES-M3-05, AJ-CU3-07)): DES-M3-05. El día actual de §9.6 es el día funcional del PROPIETARIO (Intl en `zona_propietario`) y, si la zona del dispositivo difiere, se consulta L-REN-03 en cada gesto (una vez, sin bucle). Sin cambios en la cola, el escritor ni la congelación.
// Versión: 0.3.0 (F06-04a M3 cola 0912H (mandato 90f4fa28…, AJ-M3-DELTA-02)): DES-M3-05 casos 5 y 7. La admisión nueva se aplica a la caché con `aplicarAdmision` (una respuesta de una consulta anterior no pisa otra posterior). Con la zona del dispositivo aportada, una admisión cuya `zona_propietario` falta o no es válida NO da gesto: la lectura cuenta como FALLO (fila 1 de §9.5: B3b sin datos y aviso «No se ha podido comprobar el cobro»), sin caer en la zona del dispositivo.
// Versión: 0.1.0 (F06-04a M3 (mandato 0e9c3045…, contrato v0.4 cc3e8185…))
// Versión: 0.4.0 (F06-04a M3 cola 0912M (mandato d86a545b…, dictamen M3 delta 2 v1.2 c485835e…; AJ-M3-D2-01/02)): el resultado de aplicar la respuesta DECIDE. La respuesta del gesto pasa por `aplicarLectura` (la misma semántica que la carga de la lista): zona validada antes de aplicar, fallo aplicado como null con su orden, y si es anterior a la vigente el gesto sale con `GESTO_OBSOLETO` (sin cobro, sin `decidirGesto`, sin otra intención ni reintento; la fila queda con la caché vigente). `cargarAdmisionLista`: la carga de la lista de `FilasRenta` con esa misma semántica.
// ============================================================

import type { Respuesta } from '../api/cliente';
import type { AdmisionCobro } from '../api/rentas';
import { admisionVigente, aplicarLectura, congelarCobro, decidirGesto, diaFuncionalPropietario, marcarConsulta, normalizarLectura, type DecisionGesto, type LecturaAplicada } from '../domain/rentas';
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
  /** Día funcional actual (al deslizar) cuando no se conoce la zona del propietario (caché sin `zona_propietario`). */
  diaActual: string;
  /** DES-M3-05: instante del gesto; con él, el día actual es el del PROPIETARIO (`zona_propietario` de la caché). */
  ahora?: Date;
  /** DES-M3-05: zona IANA del dispositivo; si difiere de la del propietario se vuelve a consultar en cada gesto. */
  zonaDispositivo?: string;
  consultar: (previsionId: string) => Promise<Respuesta<AdmisionCobro>>;
  lanzar: (a: AccionCobroRenta) => boolean;
}

/** Estado del gesto cuya respuesta resultó anterior a la vigente (AJ-M3-D2-01): no cobra y la pantalla no abre nada. */
export const ESTADO_OBSOLETA = 'OBSOLETA';
export const GESTO_OBSOLETO: DecisionGesto = Object.freeze({ fila: 2, accion: 'NINGUNA', estado: ESTADO_OBSOLETA }) as DecisionGesto;

/** B1: decide y, solo si cobra, lanza la intención congelada. Devuelve la decisión (la pantalla abre lo que toque). */
export async function gestoCobroRenta(d: DependenciasGesto): Promise<DecisionGesto> {
  const cache = d.cache.get(d.fila.id) ?? null;
  const diaActual = (d.ahora ? diaFuncionalPropietario(cache, d.ahora) : null) ?? d.diaActual;
  const instante = d.ahora ?? new Date();
  const exigirZona = d.zonaDispositivo !== undefined;
  let orden = 0;
  const leida = await admisionVigente(cache, diaActual, () => {
    orden = marcarConsulta(d.cache, d.fila.id);
    return d.consultar(d.fila.id);
  }, d.zonaDispositivo);
  const l = orden > 0 ? aplicarLectura(d.cache, d.fila.id, orden, leida, instante, exigirZona) : normalizarLectura(leida, instante, exigirZona);
  if (l.tipo === 'OBSOLETA') return GESTO_OBSOLETO;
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

/**
 * AJ-M3-D2-02: carga de la admisión de una fila de la lista (FilasRenta) con la MISMA semántica que el gesto: orden de
 * emisión, zona exigida (la lista siempre aporta la del dispositivo al gesto), fallo aplicado como null y respuesta anterior
 * a la vigente descartada. `vivo` = la carga sigue vigente (la pantalla no la ha abandonado); si no, no se aplica (null).
 */
export async function cargarAdmisionLista(cache: Map<string, AdmisionCobro>, id: string, leer: (id: string) => Promise<Respuesta<AdmisionCobro>>,
  ahora: Date, vivo: () => boolean = () => true): Promise<LecturaAplicada | null> {
  const orden = marcarConsulta(cache, id);
  const r = await leer(id).catch(() => null);
  if (!vivo()) return null;
  return aplicarLectura(cache, id, orden, r && r.tipo === 'OK' ? { tipo: 'OK', datos: r.datos } : { tipo: 'FALLO' }, ahora, true);
}
