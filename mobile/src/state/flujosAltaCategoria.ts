// ============================================================
// GAPTO MOBILE 2027
// Fichero: flujosAltaCategoria.ts
// Ruta: mobile/src/state/flujosAltaCategoria.ts
// Descripcion: Registro local de flujos de alta de categoria y «Repetir» (F06 1217i B5-a CAT-CLAS; contrato B5 v0.5 §3.3 O-B5-03
//   y §3.4 O-B5-06). Sin servidor y sin DDL. Un flujo guardado es `{flujo_id, intencion_id, estado, flujo_origen?, sustituido_por?}`.
//   Repetir:
//   1. crea un flujo NUEVO (flujo_id e intencion_id nuevos, `flujo_origen` = el original) y deja el original en SUSTITUIDO con
//      `sustituido_por`, en UNA sola escritura del registro completo (atomicidad logica, caso b/c/d);
//   2. un SUSTITUIDO nunca se reenvia, nunca se restaura vivo y no se borra; repetir sobre un flujo que ya tiene `sustituido_por`
//      abre el sustituto (casos a/b: la exclusion es una cola en proceso por almacen y la lectura se hace DENTRO de ella);
//   3. fallo o resultado indeterminado al escribir (caso g): se RELEE antes de decidir. Persistido -> abre el sustituto; intacto
//      -> fallo confirmado sin persistencia; relectura imposible -> flujo BLOQUEADO para reconciliacion y NO se crea otro
//      `intencion_id`.
//   Flujos HISTORICOS (formato de 0912K, p. ej. los persistidos en el paso de vivienda retirado): se archivan con su identidad y su
//   contenido, no son ejecutables, no se reanudan, no se reinterpretan y NINGUNA rutina de limpieza, restauracion o sustitucion
//   los elimina (O-B5-06, AJ-C46-05). Este modulo no toca la clave v2 de `altaCategoriaRecuperable.ts`.
// Versión: 0.1.0 (F06 1217i B5-a CAT-CLAS; mandato 1217i B5A; contrato B5 v0.5; sin ejecutar: la primera tirada la hace el mandato siguiente)
// Versión: 0.1.1 (F06 1217r2 INTEG2): `reidentificar` usa `cont` en lugar de `c` (el guardia PT-04 de ds_rol_superficies confundia `...c` con el acceso a tokens); sin cambio funcional.
// ============================================================

import type { AlmacenCola } from './colaAccionRapida';

export type EstadoFlujo = 'ACTIVO' | 'DETENIDO' | 'SUSTITUIDO' | 'COMPLETADO' | 'HISTORICO' | 'BLOQUEADO';

export interface EntradaFlujo {
  flujo_id: string;
  intencion_id: string;
  identidad: string;
  estado: EstadoFlujo;
  flujo_origen?: string;
  sustituido_por?: string;
  /** Contenido del flujo (la FlujoAlta o el flujo historico, tal cual: no se reinterpreta). */
  contenido: unknown;
}

interface Registro { version: 1; flujos: EntradaFlujo[] }

export const CLAVE_FLUJOS = 'gapto.f06.alta_categoria_flujos.v1';

export type ResultadoRepetir =
  | { tipo: 'NUEVO'; sustituto: EntradaFlujo }
  | { tipo: 'ABRE_SUSTITUTO'; sustituto: EntradaFlujo }
  | { tipo: 'FALLO_SIN_PERSISTENCIA' }
  | { tipo: 'BLOQUEADO_RECONCILIACION' }
  | { tipo: 'NO_REPETIBLE'; motivo: 'NO_EXISTE' | 'HISTORICO' | 'OTRA_IDENTIDAD' | 'NO_DETENIDO' };

/** Cola de exclusion en proceso, una por almacen: dos «Repetir» concurrentes se serializan (casos a y b). */
const colas = new WeakMap<object, Promise<unknown>>();
function exclusivo<T>(almacen: AlmacenCola, tarea: () => Promise<T>): Promise<T> {
  const previa = colas.get(almacen) ?? Promise.resolve();
  const actual = previa.then(tarea, tarea);
  colas.set(almacen, actual.catch(() => undefined));
  return actual;
}

type Lectura = { ok: true; registro: Registro } | { ok: false };

async function leer(almacen: AlmacenCola): Promise<Lectura> {
  try {
    const t = await almacen.leer(CLAVE_FLUJOS);
    if (!t) return { ok: true, registro: { version: 1, flujos: [] } };
    const r = JSON.parse(t) as Registro;
    if (!r || r.version !== 1 || !Array.isArray(r.flujos)) return { ok: false };
    return { ok: true, registro: r };
  } catch {
    return { ok: false };
  }
}

const escribir = (almacen: AlmacenCola, r: Registro) => almacen.escribir(CLAVE_FLUJOS, JSON.stringify(r));

/** Los flujos del registro (sin filtrar), o null si no se puede leer. */
export async function listarFlujos(almacen: AlmacenCola): Promise<EntradaFlujo[] | null> {
  const l = await leer(almacen);
  return l.ok ? l.registro.flujos : null;
}

/** Registra un flujo (idempotente por `flujo_id`). Devuelve false si no se pudo guardar. */
export function registrarFlujo(almacen: AlmacenCola, e: EntradaFlujo): Promise<boolean> {
  return exclusivo(almacen, async () => {
    const l = await leer(almacen);
    if (!l.ok) return false;
    if (l.registro.flujos.some((x) => x.flujo_id === e.flujo_id)) return true;
    try {
      await escribir(almacen, { version: 1, flujos: [...l.registro.flujos, e] });
      return true;
    } catch {
      return false;
    }
  });
}

/** Archiva un flujo con la estructura antigua como HISTORICO: conserva identidad y contenido, nunca se reanuda. */
export function archivarHistorico(almacen: AlmacenCola, flujoAntiguo: { flujo: string; identidad: string }): Promise<boolean> {
  return registrarFlujo(almacen, {
    flujo_id: flujoAntiguo.flujo, intencion_id: flujoAntiguo.flujo, identidad: flujoAntiguo.identidad, estado: 'HISTORICO', contenido: flujoAntiguo,
  });
}

const sustitutoDe = (r: Registro, origen: EntradaFlujo): EntradaFlujo | null =>
  origen.sustituido_por ? r.flujos.find((x) => x.flujo_id === origen.sustituido_por) ?? null : null;

/**
 * O-B5-03: repetir un flujo DETENIDO. `nuevoId` da los ids del sustituto (flujo_id e intencion_id nuevos, nunca el sellado).
 * Una sola escritura del registro completo; la lectura y la decision ocurren dentro de la exclusion.
 */
export function repetirFlujo(
  almacen: AlmacenCola, flujoId: string, identidad: string, nuevoId: () => string,
): Promise<ResultadoRepetir> {
  return exclusivo(almacen, async (): Promise<ResultadoRepetir> => {
    const l = await leer(almacen);
    if (!l.ok) {
      return { tipo: 'BLOQUEADO_RECONCILIACION' };
    }
    const origen = l.registro.flujos.find((x) => x.flujo_id === flujoId);
    if (!origen) return { tipo: 'NO_REPETIBLE', motivo: 'NO_EXISTE' };
    if (origen.identidad !== identidad) return { tipo: 'NO_REPETIBLE', motivo: 'OTRA_IDENTIDAD' };
    if (origen.estado === 'HISTORICO') return { tipo: 'NO_REPETIBLE', motivo: 'HISTORICO' };
    const ya = sustitutoDe(l.registro, origen);
    if (ya) return { tipo: 'ABRE_SUSTITUTO', sustituto: ya };       // «Repetir» sobre un sustituido abre el sustituto
    if (origen.estado !== 'DETENIDO' && origen.estado !== 'BLOQUEADO') return { tipo: 'NO_REPETIBLE', motivo: 'NO_DETENIDO' };

    const id = nuevoId();
    const sustituto: EntradaFlujo = {
      flujo_id: id, intencion_id: id, identidad, estado: 'ACTIVO', flujo_origen: origen.flujo_id,
      contenido: reidentificar(origen.contenido, id),
    };
    const siguiente: Registro = {
      version: 1,
      flujos: [...l.registro.flujos.map((x) => (x.flujo_id === origen.flujo_id ? { ...x, estado: 'SUSTITUIDO' as const, sustituido_por: id } : x)), sustituto],
    };
    try {
      await escribir(almacen, siguiente);
      return { tipo: 'NUEVO', sustituto };
    } catch {
      // fallo o resultado indeterminado: se RELEE antes de decidir (caso g); nunca se crea otro intencion_id sin acreditar
      const r = await leer(almacen);
      if (!r.ok) {
        return { tipo: 'BLOQUEADO_RECONCILIACION' };
      }
      const o = r.registro.flujos.find((x) => x.flujo_id === origen.flujo_id);
      const s = o ? sustitutoDe(r.registro, o) : null;
      if (s) return { tipo: 'ABRE_SUSTITUTO', sustituto: s };       // persistencia confirmada
      return { tipo: 'FALLO_SIN_PERSISTENCIA' };                                                    // estado intacto (caso d)
    }
  });
}

/** El contenido del sustituto es el del original con la intencion nueva (el original no se modifica). */
function reidentificar(contenido: unknown, id: string): unknown {
  const cont = contenido as { alta?: { id?: string }; flujo?: string; categoriaId?: string; pasos?: unknown } | null;
  if (!cont || typeof cont !== 'object' || !cont.alta) return contenido;
  return { ...cont, flujo: id, categoriaId: id, alta: { ...cont.alta, id }, pasos: { crear: `${id}:CREATE-M`, vivienda: null }, paso: 'ALTA_ENVIADA', rvSellada: 1 };
}

/**
 * ¿Se puede ENVIAR este flujo? Un SUSTITUIDO, un HISTORICO, un BLOQUEADO o uno completado nunca se reenvia ni se restaura vivo.
 */
export function ejecutable(e: EntradaFlujo): boolean {
  return e.estado === 'ACTIVO' || e.estado === 'DETENIDO';
}

/** Flujos que la restauracion puede devolver a esa identidad: solo ejecutables y de su owner. */
export async function restaurarFlujos(almacen: AlmacenCola, identidad: string): Promise<EntradaFlujo[]> {
  const todos = (await listarFlujos(almacen)) ?? [];
  return todos.filter((x) => x.identidad === identidad && ejecutable(x));
}

/** Marca un flujo con su estado final (COMPLETADO o DETENIDO). Una sola escritura. */
export function marcarFlujo(almacen: AlmacenCola, flujoId: string, estado: 'COMPLETADO' | 'DETENIDO'): Promise<boolean> {
  return exclusivo(almacen, async () => {
    const l = await leer(almacen);
    if (!l.ok) return false;
    const x = l.registro.flujos.find((q) => q.flujo_id === flujoId);
    if (!x || x.estado === 'SUSTITUIDO' || x.estado === 'HISTORICO') return false;
    try {
      await escribir(almacen, { version: 1, flujos: l.registro.flujos.map((q) => (q.flujo_id === flujoId ? { ...q, estado } : q)) });
      return true;
    } catch {
      return false;
    }
  });
}

/**
 * Limpieza: elimina SOLO los flujos COMPLETADOS. Los SUSTITUIDOS no se borran (O-B5-03) y los HISTORICOS, tampoco, por
 * considerar que su paso ya no existe (O-B5-06, AJ-C46-05).
 */
export function limpiarFlujos(almacen: AlmacenCola): Promise<boolean> {
  return exclusivo(almacen, async () => {
    const l = await leer(almacen);
    if (!l.ok) return false;
    try {
      await escribir(almacen, { version: 1, flujos: l.registro.flujos.filter((x) => x.estado !== 'COMPLETADO') });
      return true;
    } catch {
      return false;
    }
  });
}
