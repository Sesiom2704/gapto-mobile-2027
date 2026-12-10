// ============================================================
// GAPTO MOBILE 2027
// Fichero: altaCategoriaRecuperable.ts
// Ruta: mobile/src/state/altaCategoriaRecuperable.ts
// Descripción: Alta de categoría con «Asociada a vivienda» (F06 0912K; contrato CAT-CLAS v0.1 U-05 y v0.2 U-11;
//   lámina v0.6 A3/A4; decisión 09j-6). Dos órdenes en serie: primero el alta; SOLO con el alta confirmada, C-CAT-VIV.
//   (1) Identificador estable por intención (el `id` sellado del alta), guardado en el almacenamiento local con el paso
//       en curso (ALTA_ENVIADA, ALTA_OK, VIV_ENVIADA) hasta terminar. COLA-AR no tiene pasos (0912I U-11), así que se
//       usa una clave local propia, sin infraestructura nueva de servidor.
//   (2) Tras un INDETERMINADO o al reabrir la app con un flujo a medias: se lee la categoría por id (árbol). Si existe,
//       el alta está hecha y NUNCA se repite; si `asociada_vivienda` ya es la deseada, se termina; si no, C-CAT-VIV con
//       el `row_version` LEÍDO. Si no existe y el alta solo se había enviado, se informa y el reintento lo decide la
//       persona con la MISMA petición sellada (idempotente, AJ-S4-05): nunca un reintento ciego.
//   (3) Si la categoría cambió entre medias, C-CAT-VIV solo usa la versión leída si la vivienda sigue en su valor
//       inicial; si no, se para y se avisa, sin sobrescribir.
//   (4) Visibilidad intermedia aceptada: entre las dos órdenes la categoría existe sin la marca.
// Versión: 0.1.0 (F06 0912K CAT-CLAS, implementación a riesgo; decisión 09w)
// ============================================================

import AsyncStorage from '@react-native-async-storage/async-storage';

import type { AltaCategoria, ClienteApi, Respuesta, ResultadoComandoCategoria } from '../api/cliente';

export type PasoAlta = 'ALTA_ENVIADA' | 'ALTA_OK' | 'VIV_ENVIADA';

export interface FlujoAlta {
  alta: AltaCategoria;
  vivienda: boolean;
  paso: PasoAlta;
}

export interface Almacen {
  getItem(k: string): Promise<string | null>;
  setItem(k: string, v: string): Promise<void>;
  removeItem(k: string): Promise<void>;
}

export const CLAVE_ALTA_CATEGORIA = 'gapto.f06.alta_categoria_vivienda.v1';
/** Valor de la marca al crear (0353: false por defecto). */
export const VIVIENDA_INICIAL = false;

export const TEXTO_SIN_VIVIENDA = 'La categoría se ha creado, pero no se ha podido asociar a viviendas. Puedes hacerlo desde su ficha.';
export const TEXTO_CAMBIADA = 'La categoría se ha creado, pero alguien la ha cambiado mientras tanto. Revisa su ficha antes de asociarla a viviendas.';
export const TEXTO_COMPROBANDO = 'No se ha podido confirmar la categoría. Comprueba antes de repetir: no se duplicará.';
export const TEXTO_ALTA_NO_CONSTA = 'No consta que la categoría se haya creado. Puedes reintentar con los mismos datos: no se duplicará.';

export type ResultadoAlta =
  | { estado: 'CREADA'; categoriaId: string; marcada: boolean }
  | { estado: 'CREADA_SIN_VIVIENDA'; categoriaId: string; texto: string }
  | { estado: 'RECHAZADA'; codigo: string; mensaje: string; detalle?: Record<string, unknown> }
  | { estado: 'PENDIENTE'; texto: string }
  | { estado: 'ALTA_NO_CONSTA'; texto: string };

export function almacenLocal(): Almacen {
  return AsyncStorage as unknown as Almacen;
}

export async function flujoPendiente(almacen: Almacen = almacenLocal()): Promise<FlujoAlta | null> {
  try {
    const t = await almacen.getItem(CLAVE_ALTA_CATEGORIA);
    return t ? (JSON.parse(t) as FlujoAlta) : null;
  } catch {
    return null;
  }
}

async function guardar(almacen: Almacen, f: FlujoAlta): Promise<void> {
  await almacen.setItem(CLAVE_ALTA_CATEGORIA, JSON.stringify(f));
}

async function terminar(almacen: Almacen): Promise<void> {
  await almacen.removeItem(CLAVE_ALTA_CATEGORIA);
}

async function marcar(cliente: ClienteApi, almacen: Almacen, f: FlujoAlta, rowVersion: number): Promise<ResultadoAlta> {
  if (!cliente.viviendaCategoria) {
    await terminar(almacen);
    return { estado: 'CREADA_SIN_VIVIENDA', categoriaId: f.alta.id, texto: TEXTO_SIN_VIVIENDA };
  }
  await guardar(almacen, { ...f, paso: 'VIV_ENVIADA' });
  const r: Respuesta<ResultadoComandoCategoria> = await cliente.viviendaCategoria(f.alta.id, { row_version: rowVersion, asociada_vivienda: true });
  if (r.tipo === 'OK') {
    await terminar(almacen);
    return { estado: 'CREADA', categoriaId: f.alta.id, marcada: true };
  }
  if (r.tipo === 'INDETERMINADO') return { estado: 'PENDIENTE', texto: TEXTO_COMPROBANDO };
  await terminar(almacen);
  return { estado: 'CREADA_SIN_VIVIENDA', categoriaId: f.alta.id, texto: TEXTO_SIN_VIVIENDA };
}

/** Alta (y, si se pidió, la marca de vivienda con `row_version` 1 tras el alta confirmada). */
export async function crearCategoriaConVivienda(
  cliente: ClienteApi, alta: AltaCategoria, vivienda: boolean, almacen: Almacen = almacenLocal(),
): Promise<ResultadoAlta> {
  const f: FlujoAlta = { alta, vivienda, paso: 'ALTA_ENVIADA' };
  await guardar(almacen, f);
  const r = await cliente.crearCategoria(alta);
  if (r.tipo === 'INDETERMINADO') return { estado: 'PENDIENTE', texto: TEXTO_COMPROBANDO };
  if (r.tipo === 'RECHAZADO') {
    await terminar(almacen);
    return { estado: 'RECHAZADA', codigo: r.codigo, mensaje: r.mensaje, detalle: r.detalle };
  }
  if (!vivienda) {
    await terminar(almacen);
    return { estado: 'CREADA', categoriaId: alta.id, marcada: false };
  }
  await guardar(almacen, { ...f, paso: 'ALTA_OK' });
  return marcar(cliente, almacen, f, r.datos.categoria.row_version);
}

/** U-11 (2)(3): recupera un flujo a medias leyendo la categoría por id. Nunca repite el alta por su cuenta. */
export async function recuperarAltaCategoria(cliente: ClienteApi, almacen: Almacen = almacenLocal()): Promise<ResultadoAlta | null> {
  const f = await flujoPendiente(almacen);
  if (!f) return null;
  const arbol = await cliente.arbolCategorias();
  if (arbol.tipo !== 'OK') return { estado: 'PENDIENTE', texto: TEXTO_COMPROBANDO };
  const nodo = arbol.datos.categorias.find((x) => x.id === f.alta.id);
  if (!nodo) {
    if (f.paso === 'ALTA_ENVIADA') return { estado: 'ALTA_NO_CONSTA', texto: TEXTO_ALTA_NO_CONSTA };
    await terminar(almacen);                       // confirmada y ya no existe: nada que marcar
    return { estado: 'CREADA_SIN_VIVIENDA', categoriaId: f.alta.id, texto: TEXTO_SIN_VIVIENDA };
  }
  const actual = nodo.asociada_vivienda ?? VIVIENDA_INICIAL;
  if (!f.vivienda || actual === f.vivienda) {
    await terminar(almacen);
    return { estado: 'CREADA', categoriaId: f.alta.id, marcada: f.vivienda };
  }
  if (nodo.row_version !== 1 && actual !== VIVIENDA_INICIAL) {   // (3) cambiada por otro y no en su valor inicial
    await terminar(almacen);
    return { estado: 'CREADA_SIN_VIVIENDA', categoriaId: f.alta.id, texto: TEXTO_CAMBIADA };
  }
  return marcar(cliente, almacen, { ...f, paso: 'ALTA_OK' }, nodo.row_version);
}

/** Reintento DECIDIDO por la persona tras «No consta»: la MISMA petición sellada (mismo id). */
export async function reintentarAltaCategoria(cliente: ClienteApi, almacen: Almacen = almacenLocal()): Promise<ResultadoAlta | null> {
  const f = await flujoPendiente(almacen);
  if (!f) return null;
  return crearCategoriaConVivienda(cliente, f.alta, f.vivienda, almacen);
}

export async function descartarAltaCategoria(almacen: Almacen = almacenLocal()): Promise<void> {
  await terminar(almacen);
}
