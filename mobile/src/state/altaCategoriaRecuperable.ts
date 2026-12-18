// ============================================================
// GAPTO MOBILE 2027
// Fichero: altaCategoriaRecuperable.ts
// Ruta: mobile/src/state/altaCategoriaRecuperable.ts
// Descripción: Alta de categoría con «Asociada a vivienda» (F06 0912K; contrato CAT-CLAS v0.1 U-05 y v0.2 U-11;
//   lámina v0.6 A3/A4; decisión 09j-6). Dos órdenes en serie: primero el alta; SOLO con el alta confirmada, C-CAT-VIV.
//   Visibilidad intermedia aceptada: entre las dos órdenes la categoría existe sin la marca.
// Versión: 0.1.0 (F06 0912K CAT-CLAS, implementación a riesgo; decisión 09w)
// Versión: 0.2.0 (F06 0912K2 CAT-CLAS, contrato v0.3 D-02 y D-03; dictamen 10 AJ-V21-02/03; decisión 10i-3). Sustituye
//   la recuperación de la v0.1 (U-11 (2) y (3)):
//   - Almacén: el de COLA-AR (`AlmacenCola`, leer/escribir), clave propia `gapto.f06.alta_categoria_vivienda.v2`. El
//     flujo se guarda (y se ESPERA) ANTES del primer comando; si no se puede guardar, no se envía nada (NO_ENVIADA).
//     Guarda: identidad del servidor y del owner (la de COLA-AR: `<URL base>|<owner servido>` de GET /v1/yo; sin
//     identidad no se envía ni se restaura nada), identidad estable del flujo (= id sellado del alta), identidades de
//     los pasos CREATE-M (`<flujo>:CREATE-M`) y C-CAT-VIV (`<flujo>:C-CAT-VIV:rv<versión sellada>`), id de categoría,
//     contenido original del alta, valor inicial y deseado de vivienda, versión sellada de C-CAT-VIV y estado.
//   - Recuperación (salidas A–F): lectura autoritativa POR ID con GET /v1/categorias/{id}/uso (404
//     AGREGADO_NO_ENCONTRADO del owner = ausencia confirmada, test_153) y estado por el árbol, con la identidad
//     comprobada antes y después de leer.
//     A: existe y su contenido es el original → no se repite CREATE-M. B: ya tiene la vivienda deseada → se termina
//     sin escribir. C: vivienda en el valor inicial y la versión es la que el flujo espera → el MISMO comando sellado.
//     D: existe con un estado incompatible (contenido distinto con la versión del alta, o ausente tras un alta
//     confirmada) → STOP y aviso, sin sobrescribir. E: ausencia confirmada → la MISMA intención, con la política
//     aprobada (la decide la persona, AJ-S4-05). F: lectura fallida, sin identidad o no concluyente → INDETERMINADO,
//     sin escribir. Nunca se genera un UUID nuevo.
//   - D-03 (10i-3): un comando sellado nunca se reenvía con otra `row_version`. Si la versión ha evolucionado por algo
//     ajeno al flujo, STOP y aviso aunque el valor de vivienda siga en el inicial (ABA: no vale «el valor coincide»).
//     Repetir es un comando NUEVO que hace la persona desde la ficha de la categoría.
//   - Una intención de otro owner o de otro servidor no se restaura ni se envía (se deja en el almacén).
//   Residuo (heredado de COLA-AR): dos owners con el mismo nombre en el mismo servidor comparten identidad local.
//   La identificación del alta en A usa el id sellado (UUID del cliente, guardado antes de enviar) y la comparación
//   del contenido original; el ancla de auditoría CREATE del servidor no es legible desde el cliente sin cambiar el
//   servidor de categorías (prohibido por el contrato), y comprobarla reenviando CREATE-M repetiría el alta.
// Versión: 0.3.0 (F06 1217i B5-a CAT-CLAS, contrato B5 v0.5 O-B5-03): un flujo que termina en STOP (DETENIDA) se registra como DETENIDO en
//   `flujosAltaCategoria.ts` ANTES de limpiar la clave v2, para que «Repetir» (comando NUEVO con `flujo_origen`) tenga de donde partir.
//   Nada mas cambia: el comportamiento de A–F y D-03 es el de 0.2.0.
// ============================================================

import AsyncStorage from '@react-native-async-storage/async-storage';

import type { AltaCategoria, ClienteApi, Respuesta, ResultadoComandoCategoria } from '../api/cliente';
import { configApi } from '../api/config';
import type { AlmacenCola } from './colaAccionRapida';
import { registrarFlujo } from './flujosAltaCategoria';

export type PasoAlta = 'ALTA_ENVIADA' | 'ALTA_OK' | 'VIV_ENVIADA';

export interface FlujoAlta {
  version: 2;
  identidad: string;
  flujo: string;
  pasos: { crear: string; vivienda: string | null };
  categoriaId: string;
  alta: AltaCategoria;
  vivienda: boolean;
  viviendaInicial: boolean;
  /** Versión sellada de C-CAT-VIV: la del alta confirmada hasta enviarla; después, la enviada. */
  rvSellada: number;
  paso: PasoAlta;
}

export type Almacen = AlmacenCola;

export const CLAVE_ALTA_CATEGORIA = 'gapto.f06.alta_categoria_vivienda.v2';
/** Valor de la marca al crear (0353: false por defecto). */
export const VIVIENDA_INICIAL = false;
/** Versión de una categoría recién creada (CREATE-M). */
export const RV_ALTA = 1;

export const TEXTO_SIN_VIVIENDA = 'La categoría se ha creado, pero no se ha podido asociar a viviendas. Puedes hacerlo desde su ficha.';
export const TEXTO_CAMBIADA = 'La categoría se ha creado, pero alguien la ha cambiado mientras tanto. Revisa su ficha antes de asociarla a viviendas.';
export const TEXTO_INCOMPATIBLE = 'Hay una categoría con este identificador que no coincide con la que se estaba creando. Revisa la lista antes de seguir.';
export const TEXTO_COMPROBANDO = 'No se ha podido confirmar la categoría. Comprueba antes de repetir: no se duplicará.';
export const TEXTO_ALTA_NO_CONSTA = 'No consta que la categoría se haya creado. Puedes reintentar con los mismos datos: no se duplicará.';
export const TEXTO_NO_ENVIADA = 'No se ha creado: no se ha podido preparar el envío. Comprueba la conexión y vuelve a intentarlo.';

export type ResultadoAlta =
  | { estado: 'CREADA'; categoriaId: string; marcada: boolean }
  | { estado: 'CREADA_SIN_VIVIENDA'; categoriaId: string; texto: string }
  | { estado: 'DETENIDA'; categoriaId: string; texto: string }
  | { estado: 'RECHAZADA'; codigo: string; mensaje: string; detalle?: Record<string, unknown> }
  | { estado: 'PENDIENTE'; texto: string }
  | { estado: 'ALTA_NO_CONSTA'; texto: string }
  | { estado: 'NO_ENVIADA'; texto: string };

export type Identidad = () => Promise<string | null>;

/** El almacén de la app (AsyncStorage) con la interfaz de COLA-AR. */
export function almacenLocal(): Almacen {
  return { leer: (k) => AsyncStorage.getItem(k), escribir: (k, t) => AsyncStorage.setItem(k, t) };
}

/** La identidad de COLA-AR (ColaAccionRapida.ejecutorDe): URL base + owner servido por GET /v1/yo. */
export function identidadDe(cliente: ClienteApi, base: string = configApi.baseUrl): Identidad {
  return async () => {
    try {
      const r = await cliente.yo();
      return r.tipo === 'OK' ? `${base}|${r.datos.nombre ?? ''}` : null;
    } catch {
      return null;
    }
  };
}

function valido(f: unknown): f is FlujoAlta {
  const x = f as FlujoAlta | null;
  return !!x && x.version === 2 && typeof x.identidad === 'string' && !!x.alta && typeof x.alta.id === 'string'
    && x.flujo === x.alta.id && x.categoriaId === x.alta.id && typeof x.rvSellada === 'number';
}

async function leerFlujo(almacen: Almacen): Promise<FlujoAlta | null> {
  try {
    const t = await almacen.leer(CLAVE_ALTA_CATEGORIA);
    if (!t) return null;
    const f = JSON.parse(t) as unknown;
    return valido(f) ? f : null;
  } catch {
    return null;
  }
}

/** El flujo a medias guardado (de cualquier identidad: la recuperación decide si es de esta). */
export async function flujoPendiente(almacen: Almacen = almacenLocal()): Promise<FlujoAlta | null> {
  return leerFlujo(almacen);
}

async function guardar(almacen: Almacen, f: FlujoAlta): Promise<boolean> {
  try {
    await almacen.escribir(CLAVE_ALTA_CATEGORIA, JSON.stringify(f));
    return true;
  } catch {
    return false;
  }
}

/** O-B5-03: el flujo detenido (STOP) queda registrado para poder repetirlo como comando nuevo. */
async function detener(almacen: Almacen, f: FlujoAlta): Promise<void> {
  await registrarFlujo(almacen, { flujo_id: f.flujo, intencion_id: f.flujo, identidad: f.identidad, estado: 'DETENIDO', contenido: f });
}

async function terminar(almacen: Almacen): Promise<void> {
  try {
    await almacen.escribir(CLAVE_ALTA_CATEGORIA, '');
  } catch {
    /* si no se puede borrar, la recuperación relee y termina sin escribir (B) */
  }
}

const pasoVivienda = (flujo: string, rv: number) => `${flujo}:C-CAT-VIV:rv${rv}`;

/** Envía C-CAT-VIV SELLADO con `rvSellada` (nunca otra versión: D-03). */
async function marcar(cliente: ClienteApi, almacen: Almacen, f: FlujoAlta): Promise<ResultadoAlta> {
  if (!cliente.viviendaCategoria) {
    await terminar(almacen);
    return { estado: 'CREADA_SIN_VIVIENDA', categoriaId: f.categoriaId, texto: TEXTO_SIN_VIVIENDA };
  }
  const enviado: FlujoAlta = { ...f, paso: 'VIV_ENVIADA', pasos: { ...f.pasos, vivienda: pasoVivienda(f.flujo, f.rvSellada) } };
  if (!(await guardar(almacen, enviado))) return { estado: 'PENDIENTE', texto: TEXTO_COMPROBANDO };
  const r: Respuesta<ResultadoComandoCategoria> = await cliente.viviendaCategoria(
    f.categoriaId, { row_version: f.rvSellada, asociada_vivienda: f.vivienda });
  if (r.tipo === 'OK') {
    await terminar(almacen);
    return { estado: 'CREADA', categoriaId: f.categoriaId, marcada: true };
  }
  if (r.tipo === 'INDETERMINADO') return { estado: 'PENDIENTE', texto: TEXTO_COMPROBANDO };
  if (r.codigo === 'VERSION_DESFASADA') await detener(almacen, f);
  await terminar(almacen);
  if (r.codigo === 'VERSION_DESFASADA') return { estado: 'DETENIDA', categoriaId: f.categoriaId, texto: TEXTO_CAMBIADA };
  return { estado: 'CREADA_SIN_VIVIENDA', categoriaId: f.categoriaId, texto: TEXTO_SIN_VIVIENDA };
}

async function enviarAlta(cliente: ClienteApi, almacen: Almacen, f: FlujoAlta): Promise<ResultadoAlta> {
  const r = await cliente.crearCategoria(f.alta);
  if (r.tipo === 'INDETERMINADO') return { estado: 'PENDIENTE', texto: TEXTO_COMPROBANDO };
  if (r.tipo === 'RECHAZADO') {
    await terminar(almacen);
    return { estado: 'RECHAZADA', codigo: r.codigo, mensaje: r.mensaje, detalle: r.detalle };
  }
  if (f.vivienda === f.viviendaInicial) {
    await terminar(almacen);
    return { estado: 'CREADA', categoriaId: f.categoriaId, marcada: false };
  }
  const ok: FlujoAlta = { ...f, paso: 'ALTA_OK', rvSellada: r.datos.categoria.row_version };
  if (!(await guardar(almacen, ok))) return { estado: 'PENDIENTE', texto: TEXTO_COMPROBANDO };
  return marcar(cliente, almacen, ok);
}

/** Alta (y, si se pidió, la marca de vivienda con la versión del alta confirmada). */
export async function crearCategoriaConVivienda(
  cliente: ClienteApi, alta: AltaCategoria, vivienda: boolean, almacen: Almacen = almacenLocal(),
  identidad: Identidad = identidadDe(cliente),
): Promise<ResultadoAlta> {
  const id = await identidad();
  if (!id) return { estado: 'NO_ENVIADA', texto: TEXTO_NO_ENVIADA };
  const f: FlujoAlta = {
    version: 2, identidad: id, flujo: alta.id, pasos: { crear: `${alta.id}:CREATE-M`, vivienda: null }, categoriaId: alta.id,
    alta, vivienda, viviendaInicial: VIVIENDA_INICIAL, rvSellada: RV_ALTA, paso: 'ALTA_ENVIADA',
  };
  if (!(await guardar(almacen, f))) return { estado: 'NO_ENVIADA', texto: TEXTO_NO_ENVIADA };   // antes del 1.er envío
  return enviarAlta(cliente, almacen, f);
}

type NodoLeido = { nombre: string; parent_id: string | null; ambito: string; row_version: number; asociada_vivienda?: boolean | null };
type Lectura = { tipo: 'EXISTE'; nodo: NodoLeido } | { tipo: 'AUSENTE' } | { tipo: 'NO_CONCLUYENTE' };

/** Lectura autoritativa por id (404 del owner = ausencia confirmada) y estado por el árbol. */
async function leerPorId(cliente: ClienteApi, id: string): Promise<Lectura> {
  try {
    const uso = await cliente.usoCategoria(id);
    if (uso.tipo === 'RECHAZADO' && uso.codigo === 'AGREGADO_NO_ENCONTRADO') return { tipo: 'AUSENTE' };
    if (uso.tipo !== 'OK') return { tipo: 'NO_CONCLUYENTE' };
    const arbol = await cliente.arbolCategorias();
    if (arbol.tipo !== 'OK') return { tipo: 'NO_CONCLUYENTE' };
    const nodo = arbol.datos.categorias.find((x) => x.id === id);
    return nodo ? { tipo: 'EXISTE', nodo } : { tipo: 'NO_CONCLUYENTE' };
  } catch {
    return { tipo: 'NO_CONCLUYENTE' };
  }
}

const mismoContenido = (a: AltaCategoria, n: NodoLeido) =>
  n.nombre === a.nombre.trim() && (n.parent_id ?? null) === (a.parent_id ?? null) && n.ambito === a.ambito;

/** D-02/D-03: recupera un flujo a medias. Nunca repite el alta por su cuenta ni inventa identidades. */
export async function recuperarAltaCategoria(
  cliente: ClienteApi, almacen: Almacen = almacenLocal(), identidad: Identidad = identidadDe(cliente),
): Promise<ResultadoAlta | null> {
  const f = await leerFlujo(almacen);
  if (!f) return null;
  const antes = await identidad();
  if (!antes) return { estado: 'PENDIENTE', texto: TEXTO_COMPROBANDO };                        // F: sin identidad
  if (antes !== f.identidad) return null;                                                      // ajena: ni se restaura ni se envía
  const l = await leerPorId(cliente, f.categoriaId);
  if ((await identidad()) !== f.identidad) return { estado: 'PENDIENTE', texto: TEXTO_COMPROBANDO };   // F: cambió el owner
  if (l.tipo === 'NO_CONCLUYENTE') return { estado: 'PENDIENTE', texto: TEXTO_COMPROBANDO };          // F
  if (l.tipo === 'AUSENTE') {
    if (f.paso === 'ALTA_ENVIADA') return { estado: 'ALTA_NO_CONSTA', texto: TEXTO_ALTA_NO_CONSTA };   // E
    await detener(almacen, f);
    await terminar(almacen);                                                                    // D: confirmada y ya no está
    return { estado: 'DETENIDA', categoriaId: f.categoriaId, texto: TEXTO_INCOMPATIBLE };
  }
  const n = l.nodo;
  if (n.row_version === RV_ALTA && !mismoContenido(f.alta, n)) {                              // D: no es la de este flujo
    await detener(almacen, f);
    await terminar(almacen);
    return { estado: 'DETENIDA', categoriaId: f.categoriaId, texto: TEXTO_INCOMPATIBLE };
  }
  const actual = n.asociada_vivienda ?? f.viviendaInicial;                                    // A: el alta no se repite
  if (f.vivienda === f.viviendaInicial || actual === f.vivienda) {                            // B: nada que escribir
    await terminar(almacen);
    return { estado: 'CREADA', categoriaId: f.categoriaId, marcada: f.vivienda };
  }
  if (actual !== f.viviendaInicial || n.row_version !== f.rvSellada) {                        // D-03 (10i-3): ajena al flujo
    await detener(almacen, f);
    await terminar(almacen);
    return { estado: 'DETENIDA', categoriaId: f.categoriaId, texto: TEXTO_CAMBIADA };
  }
  return marcar(cliente, almacen, f);                                                          // C: el MISMO comando sellado
}

/** Reintento DECIDIDO por la persona tras «No consta» (E): la MISMA petición sellada (mismo id), nunca otra. */
export async function reintentarAltaCategoria(
  cliente: ClienteApi, almacen: Almacen = almacenLocal(), identidad: Identidad = identidadDe(cliente),
): Promise<ResultadoAlta | null> {
  const f = await leerFlujo(almacen);
  if (!f) return null;
  const id = await identidad();
  if (!id) return { estado: 'PENDIENTE', texto: TEXTO_COMPROBANDO };
  if (id !== f.identidad) return null;
  return enviarAlta(cliente, almacen, f);
}

export async function descartarAltaCategoria(almacen: Almacen = almacenLocal()): Promise<void> {
  await terminar(almacen);
}
