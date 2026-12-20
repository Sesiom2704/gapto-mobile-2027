// ============================================================
// GAPTO MOBILE 2027
// Fichero: CategoriasAjustesScreen.tsx
// Ruta: mobile/src/screens/CategoriasAjustesScreen.tsx
// Descripción: Ajustes › Categorías (F09 §12.97.4; lámina SET-CAT v1.0 S01, S03, I01). Lista con el mismo patrón de niveles y migas que el selector y filtro Activas / Todas (Activas por defecto: decisión de ejecución). Las desactivadas se muestran con tratamiento `inactive` (texto secundario) Y el texto «Desactivada», nunca solo con color. Hueco de icono reservado en cada fila (reserva para NULL o clave desconocida). Un nodo con subcategorías entra en su nivel; dentro del nivel, «Ver detalle de “<nombre>”» abre su detalle; una hoja abre su detalle al tocarla. Detalle: ámbito, estado, presupuesto por defecto e icono; la fila «Icono» abre el selector de iconos y guarda con el `row_version` vigente (permitido en desactivadas). Conflicto de versión: se recarga y se muestra el estado actual, sin reintento automático. Indeterminado: se recarga antes de cualquier repetición. El alta (CREATE-M) y los selectores son tareas inmersivas: ocultan la barra inferior.
// Versión: 0.1.0 (F05-01 S6-WIRE+UI (este mandato))
// Versión: 0.2.0 (F05-01 S6-WIRE+UI (este mandato), commit 2): acciones EDIT-* en el detalle (lámina SET-CAT S03–S05; mandato §5) y Editar orden en la lista (S06; D-UI-01). Cada comando usa el `row_version` del estado cargado. Conflicto (VERSION_DESFASADA, CONJUNTO_HERMANOS_DESFASADO): se recarga y se muestra el estado actual, nunca se reintenta solo. INDETERMINADO: se recarga antes de cualquier repetición; nunca se duplica. Renombrar: colisión junto al nombre. Mover: selector en modo AJUSTES sin el propio subárbol ni padres desactivados; elegir la ubicación actual no envía nada. Cambiar ámbito: GET /uso antes de confirmar y `confirmacion_uso` igual a ese uso; ante CAMBIO_AMBITO_REQUIERE_CONFIRMACION se muestra el uso nuevo (`detalle.efectos_activos`) y se pide confirmar otra vez; sin coherencia padre/hijo (Q3). Desactivar: con subcategorías activas (N del árbol cargado, subárbol completo) solo RAMA o Cancelar; sin ellas confirmación simple SOLO_SI_SIN_HIJOS_ACTIVOS; si aun así llega CATEGORIA_TIENE_HIJOS_ACTIVOS se recarga y se ofrece RAMA. Reactivar: solo este nodo (sin cascada). Editar orden: conjunto COMPLETO de hermanos (activos y desactivados) y UNA llamada a POST /v1/categorias/reordenar; sin cambios no se envía nada («Sin cambios», decisión de ejecución); nunca /{id}/orden.
// Versión: 0.3.0 (F05-01 S7-MAG UI, hito 1; F09 §12.97.10, lámina SET-MAG v0.1): sección plegada «Magnitudes · N» entre «Icono» y «Acciones» (también en desactivadas, P1) con su selector del catálogo y su ficha (MagnitudesCategoria.tsx). El árbol se puede recargar en SILENCIO (sin pasar por «cargando») para que la ficha o la sección no parpadeen tras un comando de magnitudes; si esa recarga falla, se conserva el árbol mostrado y el aviso de la sección lo explica. El selector y las hojas de magnitudes son tareas inmersivas.
// Versión: 0.4.0 (F05-01 S7-MAG UI, hito 2): el controlador de magnitudes recibe `nuevoId` (identidad del alta rápida) y la ruta visible de cada categoría («Hogar › Luz») para la ficha y el impacto de deshabilitar.
// Versión: 0.5.0 (F05-01 S7-MAG UI correctivo AJ-S7MAGUI-02): `cargar(true)` devuelve si la lectura del árbol fue OK; en silencio, un fallo conserva el árbol mostrado y el controlador de magnitudes lo identifica como posiblemente desfasado (nunca «estado actualizado» sin verificarlo).
// Versión: 0.6.0 (F05-03/F05-04 J2 §2.6; lámina SET-PLT / HOME-QA v0.2 O01/O02): sin NINGUNA categoría, la lista ofrece «Empezar con categorías sugeridas» (O02, árbol del servidor y POST /v1/categorias/onboarding) o «Empezar desde cero» (estado vacío habitual con «Nueva categoría»). La oferta es una tarea inmersiva.
// Versión: 0.7.0 (F05-06 M5 SWIPE2; lámina SWIPE-01 v0.2 S9; SWIPE-RULE): cada categoría va en tarjeta; deslizar a la izquierda una categoría ACTIVA es «Desactivar» (tono de aviso, nunca rojo). Sin subcategorías activas: aviso «<Nombre> desactivada · Deshacer» y, a los 5 s, la misma ruta que la hoja con el modo «solo si no tiene subcategorías activas». Con subcategorías activas hay dudas: abre su detalle con la hoja «Desactivar» de siempre (rama o no). Se puede reactivar después; nunca borra registros.
// Versión: 0.8.0 (swipe (F05-06 M5 SWIPE3; lámina SWIPE-01 v0.3): lados `principal` / `alternativa` del componente común (principal a la izquierda); la raíz y el scroll cierran la fila abierta a medias (`propsZonaSwipe`, `propsScrollSwipe`).)
// Versión: 0.8.1 (F06-M1 Tokens, V1 con anillo (F06-D003; dictamen PT-01..PT-12 del 2026-11-05)): el texto y los iconos con significado usan los tokens de rol (`accentText`, `criticalText`, `positiveText`, `warningText`); los rellenos semánticos siguen solo como relleno, borde o fondo.
// Versión: 0.9.0 (F06 T1 UX-1 · M-03, Q-UX-06: publica la señal «hay cambios sin guardar» de su formulario (`usarCambiosSinGuardar`; prop opcional `onCambiosSinGuardar`); sin cambios de escritura; la pasa al alta de categoría).
// Versión: 0.10.0 (F06 T2-F06 CAT-VIV N1 (L-04, lámina SET-CAT/REG-CAT v1.0) S01–S05; C-CAT-VIV-01; VP-1): fila «Asociada a vivienda» (casa rellena «Sí» / contorno «No», se toca entera) entre «Icono» y las magnitudes/acciones, con su nota; en categorías de INGRESO no hay fila y la nota explica por qué (Q-CV-11); en «Ambos» la nota aclara que los ingresos no cambian. VP-1: al tocarla solo cambian la fila y su nota (valor mostrado al momento), guarda con el `row_version` vigente y relee el árbol EN SILENCIO (sin «Cargando», sin desmontar el detalle ni volver arriba); si el guardado falla, la fila vuelve a su valor con un aviso. La marca es de esta categoría: no pasa a sus subcategorías.
// Versión: 0.10.1 (ADENDA_13 C; AJ-SET-APA-04): `tipo`/`importe`/`escalarTexto` se leen con useEscala() (escala del proveedor, no global); migración mecánica, sin cambio de tamaños.
// Versión: 0.11.0 (F06 0912K CAT-CLAS; contrato v0.1 U-02/U-04/U-05 y v0.2 U-11; lámina v0.6 A1–A11): solo «+» arriba para crear (se
//   retira «Nueva categoría» de abajo; «Editar orden» se queda, A1). La ficha lleva «Editar» (A5) en lugar de la lista de acciones; la
//   fila de vivienda se sigue pudiendo tocar (VP-1). «Editar categoría» (A6) guarda POR PASOS (U-02: mover → renombrar → ámbito →
//   vivienda; cada orden con el row_version que devolvió la anterior; se para al primer rechazo definitivo y dice qué quedó, A9;
//   INDETERMINADO cierra y relee). El ámbito se confirma con el uso leído antes (A8); cancelar esa confirmación deja guardado lo
//   anterior (U-04). Desactivar (A10) con el texto de rama «todas las que haya»; Reactivar (A11) solo esta, sin cascada. Al abrir la
//   pantalla se recupera un alta con vivienda a medias (U-11): se relee por id y nunca se repite el alta por su cuenta.
// Versión: 0.13.0 (F06 1220 UI2, 17y): padre con subcategorías a «Asociada a vivienda» = Sí → hoja de confirmación («se marcarán también las subcategorías…») y, tras confirmar, UNA llamada a POST /v1/categorias/{id}/vivienda-rama (con su `aviso`; si la ruta no existe, mensaje claro y ningún segundo POST). Padre a «No»: solo el padre, con aviso si sus subcategorías siguen en Sí (sin cascada). Subcategoría sola y padre sin subcategorías: como siempre (POST …/vivienda).
// Versión: 0.12.0 (F06 1217i B5-a CAT-CLAS, contrato B5 v0.5 O-B5-06, DB5-2 = a): «Guardar» de «Editar» ya no tiene el paso de vivienda (mover → renombrar → ámbito).
// ============================================================

import { Ionicons } from '@expo/vector-icons';
import React, { useCallback, useEffect, useState } from 'react';
import { Pressable, ScrollView, StyleSheet, Text, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { FilaDeslizable, accesibilidadLados, propsScrollSwipe, propsZonaSwipe, useAccionRapida, type LadoSwipe } from '../components/AccionRapida';

import type { ClienteApi } from '../api/cliente';
import type { Respuesta } from '../api/cliente';
import { BotonPrimario, BotonTexto, CabeceraNavegacion, EstadoDato, Segmentado } from '../components/Basicos';
import { HojaDesactivar } from '../components/HojasCategoria';
import { type EdicionCategoria, HojaConfirmarAmbito, HojaConfirmarViviendaRama, HojaEditarCategoria } from '../components/HojaEditarCategoria';
import { ejecutarEdicion, planEdicion, type ResultadoEdicion, type RespuestaPaso, textoGuardadoAMedias } from '../domain/edicionSecuencial';
import {
  type Almacen, almacenLocal, descartarAltaCategoria, flujoPendiente, recuperarAltaCategoria, reintentarAltaCategoria, type ResultadoAlta,
} from '../state/altaCategoriaRecuperable';
import { useMagnitudesCategoria } from '../components/MagnitudesCategoria';
import { CategoriasSugeridas, OfertaOnboarding } from '../components/OnboardingCategorias';
import { BotonSecundario, CargaArbol, IconoCategoriaVista, SelectorCategorias } from '../components/SelectorCategorias';
import { SelectorIconos } from '../components/SelectorIconos';
import { Ambito, CategoriaNodo, ancestros, construirArbol, descendientes, hijosDe, mismoOrden, subcategoriasActivas } from '../domain/categoria';
import { iconoDe } from '../theme/iconosCategoria';
import { useEscala, useTema } from '../theme/tema';
import { espacio, radio, TACTIL_MIN } from '../theme/tokens';
import { EditarOrdenScreen } from './EditarOrdenScreen';
import { NuevaCategoriaScreen } from './NuevaCategoriaScreen';

export type Filtro = 'ACTIVAS' | 'TODAS';

export const ETIQUETA_AMBITO: Record<Ambito, string> = { GASTO: 'Gasto', INGRESO: 'Ingreso', AMBOS: 'Ambos' };

export const MSG_VERSION = 'La categoría ha cambiado desde que la abriste. Te mostramos su estado actual.';
export const MSG_INDETERMINADO = 'No se ha podido confirmar el cambio. Revisa el estado actual antes de repetirlo.';

export const MSG_SIN_CAMBIOS_ORDEN = 'Sin cambios: el orden ya era ese.';
export const MSG_CONJUNTO_DESFASADO = 'Las categorías de este nivel han cambiado mientras editabas. Te mostramos el orden actual.';
export const MSG_MOVER_PRESUPUESTO =
  'No se puede mover: forma parte de un presupuesto que ya no está en borrador. Sigue en su ubicación actual.';
export const MSG_MOVER_PADRE_DESHABILITADO =
  'El destino, o alguna categoría por encima, está desactivado. Te mostramos el estado actual; elige otro destino.';
export const MSG_MOVER_PADRE_NO_VALIDO = 'El destino ya no es válido. Te mostramos el estado actual; elige otro destino.';
export const MSG_REACTIVAR_ANCESTRO =
  'No se puede reactivar: una categoría por encima está desactivada. Reactiva antes esa categoría.';
export const MSG_NOMBRE_DUPLICADO = 'Ya hay una categoría activa con ese nombre en el mismo nivel.';
export const MSG_HIJOS_ACTIVOS = 'Ahora tiene subcategorías activas. Revisa cuáles antes de desactivarla.';

type Tarea =
  | { tipo: 'ALTA'; padre: string | null }
  | { tipo: 'ICONO' | 'EDITAR' | 'DESACTIVAR' }
  | { tipo: 'ORDEN'; padre: string | null }
  | { tipo: 'ONBOARDING' }
  | null;

/** Aviso común de un resultado: OK sin aviso; indeterminado y conflicto de versión con su texto; el resto, `undefined`. */
function avisoComun(r: Respuesta<unknown>): string | null | undefined {
  if (r.tipo === 'OK') return null;
  if (r.tipo === 'INDETERMINADO') return MSG_INDETERMINADO;
  if (r.codigo === 'VERSION_DESFASADA') return MSG_VERSION;
  return undefined;
}

/** Aviso final de un comando: el común o, si es otro rechazo, su mensaje (o el de reserva). */
function avisoFinal(r: Respuesta<unknown>, reserva: string): string | null {
  const comun = avisoComun(r);
  if (comun !== undefined) return comun;
  return r.tipo === 'RECHAZADO' ? r.mensaje || reserva : null;
}

export function CategoriasAjustesScreen(p: {
  cliente: ClienteApi;
  nuevoId: () => string;
  onAtras: () => void;
  onInmersiva: (inmersiva: boolean) => void;
  /** UX-1 M-03: publica si su formulario tiene cambios sin guardar (Q-UX-06). */
  onCambiosSinGuardar?: (hay: boolean) => void;
  /** U-11: almacén de los pasos del alta con vivienda (por defecto, el local). */
  almacen?: Almacen;
}) {
  const { tipo } = useEscala();
  const { c } = useTema();
  const inset = useSafeAreaInsets();
  const [carga, setCarga] = useState<CargaArbol>({ fase: 'CARGANDO' });
  const [filtro, setFiltro] = useState<Filtro>('ACTIVAS');
  const [nivel, setNivel] = useState<string | null>(null);
  const [detalleId, setDetalleId] = useState<string | null>(null);
  const [tarea, setTarea] = useState<Tarea>(null);
  const [aviso, setAviso] = useState<string | null>(null);
  const [guardando, setGuardando] = useState(false);
  // «Editar categoría» (A6): ubicación elegida, selector abierto, resultado a medias (A9) y confirmación de ámbito (A8).
  const [ubicacionEd, setUbicacionEd] = useState<string | null>(null);
  const [selUbicacion, setSelUbicacion] = useState(false);
  const [resultadoEd, setResultadoEd] = useState<{ hecho: string | null; pendiente: string } | null>(null);
  const [confAmbito, setConfAmbito] = useState<{ desde: Ambito; hacia: Ambito; efectos: Record<string, number>; usoCambiado: boolean;
    resolver: (confirmado: boolean) => void } | null>(null);
  // U-11: alta con vivienda a medias que no consta (la persona decide reintentar o descartar).
  const [altaNoConsta, setAltaNoConsta] = useState(false);
  const [desdeCero, setDesdeCero] = useState(false);
  /** CAT-VIV VP-1: valor de «Asociada a vivienda» mostrado mientras se guarda (solo cambia la fila). */
  /** 17y: confirmación previa de la cascada del SÍ (n = subcategorías que se marcarían). */
  const [confRama, setConfRama] = useState<{ nombre: string; n: number; resolver: (confirmado: boolean) => void } | null>(null);
  const [viviendaEnCurso, setViviendaEnCurso] = useState<{ id: string; valor: boolean } | null>(null);

  /** Devuelve si la lectura fue OK: en silencio, un fallo conserva el árbol mostrado y quien recarga lo comunica (AJ-S7MAGUI-02). */
  const cargar = useCallback(async (silencioso = false): Promise<boolean> => {
    if (!silencioso) setCarga({ fase: 'CARGANDO' });
    const r = await p.cliente.arbolCategorias();
    if (r.tipo !== 'OK') {
      if (!silencioso) setCarga({ fase: 'ERROR' });
      return false;
    }
    setCarga({ fase: 'OK', arbol: construirArbol(r.datos.categorias) });
    return true;
  }, [p.cliente]);
  useEffect(() => {
    void cargar();
  }, [cargar]);

  /** U-11: aviso del resultado de recuperar o reintentar un alta con vivienda a medias. */
  const avisoAlta = (r: ResultadoAlta | null) => {
    if (!r) return;
    setAltaNoConsta(r.estado === 'ALTA_NO_CONSTA');
    if (r.estado === 'CREADA') setAviso(null);
    else if (r.estado === 'RECHAZADA') setAviso(`No se ha creado. ${r.mensaje}`);
    else setAviso(r.texto);
    void cargar(true);
  };
  useEffect(() => {
    const almacen = p.almacen ?? almacenLocal();
    void flujoPendiente(almacen).then((f) => (f ? recuperarAltaCategoria(p.cliente, almacen).then(avisoAlta) : undefined));
  }, [p.cliente]);

  const arbol = carga.fase === 'OK' ? carga.arbol : null;
  const visible = (n: CategoriaNodo) => filtro === 'TODAS' || n.enabled;
  const hijosVisibles = (id: string | null) => (arbol ? hijosDe(arbol, id).filter(visible) : []);
  const detalle = arbol && detalleId ? arbol.porId.get(detalleId) ?? null : null;
  const rutaDe = (id: string, nombre: string) => {
    const n = arbol?.porId.get(id);
    return arbol && n ? [...ancestros(arbol, id), n].map((x) => x.nombre).join(' › ') : nombre;
  };
  const mag = useMagnitudesCategoria({ cliente: p.cliente, categoria: detalle, nuevoId: p.nuevoId, ruta: rutaDe, recargarArbol: () => cargar(true) });
  useEffect(() => {
    p.onInmersiva(tarea !== null || mag.inmersiva);
  }, [tarea, mag.inmersiva]);
  const nodoNivel = arbol && nivel ? arbol.porId.get(nivel) ?? null : null;
  // Mover: destino habilitado y fuera del propio subárbol (los desactivados y su rama no se listan).
  const excluidos = new Set(arbol && detalle ? [detalle.id, ...descendientes(arbol, detalle.id).map((n) => n.id)] : []);
  const destinoValido = (n: CategoriaNodo) => n.enabled && !excluidos.has(n.id);

  // Un nivel o detalle que deja de existir tras recargar vuelve a la raíz (sin inventar estado).
  useEffect(() => {
    if (!arbol) return;
    if (nivel && !arbol.porId.has(nivel)) setNivel(null);
    if (detalleId && !arbol.porId.has(detalleId)) setDetalleId(null);
  }, [arbol]);

  const guardarIcono = async (iconKey: string | null) => {
    if (!detalle || guardando) return;
    setGuardando(true);
    const r = await p.cliente.iconoCategoria(detalle.id, { row_version: detalle.row_version, icon_key: iconKey });
    setGuardando(false);
    setTarea(null);
    if (r.tipo === 'OK') setAviso(null);
    else if (r.tipo === 'INDETERMINADO') setAviso(MSG_INDETERMINADO);
    else if (r.codigo === 'VERSION_DESFASADA') setAviso(MSG_VERSION);
    else if (r.codigo === 'ICONO_CATEGORIA_NO_VALIDO') setAviso('Ese icono no está disponible. Elige otro o «Sin icono».');
    else setAviso(r.mensaje || 'No se ha podido guardar el icono.');
    void cargar(); // siempre se muestra el estado persistido; nunca se reintenta solo
  };

  /** CAT-VIV (C-CAT-VIV-01, VP-1): solo cambia la fila; relectura SILENCIOSA del árbol (nunca «Cargando»); nunca reintenta solo. */
  const guardarVivienda = async (valor: boolean) => {
    if (!detalle || guardando || !p.cliente.viviendaCategoria) return;
    const id = detalle.id;
    const hijas = arbol ? descendientes(arbol, id) : [];
    // 17y: padre con subcategorías a «Sí» → confirmación y ruta de rama (si el cliente la tiene); a «No» → solo el padre.
    const rama = valor && hijas.length > 0 && !!p.cliente.viviendaRamaCategoria;
    if (rama) {
      const n = hijas.filter((h) => h.ambito !== 'INGRESO').length;
      setGuardando(true);
      const ok = await new Promise<boolean>((resolver) => setConfRama({ nombre: detalle.nombre, n, resolver }));
      setConfRama(null);
      setGuardando(false);
      if (!ok) return;
    }
    const quedanSi = !valor ? hijas.filter((h) => h.asociada_vivienda === true).length : 0;
    setGuardando(true);
    setViviendaEnCurso({ id, valor });
    const r = rama
      ? await p.cliente.viviendaRamaCategoria!(id, { row_version: detalle.row_version })
      : await p.cliente.viviendaCategoria(id, { row_version: detalle.row_version, asociada_vivienda: valor });
    if (r.tipo === 'OK') {
      const av = (r.datos as { aviso?: string | null }).aviso;
      setAviso(av ? av : quedanSi === 1 ? `Solo se ha cambiado «${detalle.nombre}». Su subcategoría sigue asociada a vivienda; cámbiala por separado si hace falta.` : quedanSi > 1 ? `Solo se ha cambiado «${detalle.nombre}». Sus ${quedanSi} subcategorías siguen asociadas a vivienda; cámbialas por separado si hace falta.` : null);
    } else if (rama && r.tipo === 'RECHAZADO' && r.codigo === 'RUTA_NO_DISPONIBLE') setAviso(r.mensaje);
    else if (r.tipo === 'INDETERMINADO') setAviso(MSG_INDETERMINADO);
    else if (r.codigo === 'VERSION_DESFASADA') setAviso(MSG_VERSION);
    else setAviso(r.mensaje || 'No se ha podido guardar «Asociada a vivienda».');
    const leido = await cargar(true);
    setViviendaEnCurso(null);
    setGuardando(false);
    if (!leido && r.tipo === 'OK') setAviso('No hemos podido comprobar el estado guardado. Vuelve a abrir la categoría para verlo.');
  };

  /** Cierra la tarea, deja el aviso y recarga SIEMPRE: se muestra el estado persistido; nunca se reintenta solo. */
  const cerrarYRecargar = (msg: string | null) => {
    setTarea(null);
    setAviso(msg);
    void cargar();
  };

  /** A8 / U-04: uso leído ANTES, confirmación de la persona; ante CAMBIO_AMBITO_REQUIERE_CONFIRMACION se pide confirmar otra vez. */
  const pasoAmbito = async (id: string, desde: Ambito, hacia: Ambito, rv: number): Promise<RespuestaPaso> => {
    const u = await p.cliente.usoCategoria(id);
    if (u.tipo !== 'OK') return u.tipo === 'INDETERMINADO' ? u : { ...u, mensaje: 'No hemos podido consultar el uso de esta categoría.' };
    let efectos = u.datos.efectos_activos;
    let usoCambiado = false;
    for (;;) {
      const confirmado = await new Promise<boolean>((resolver) => setConfAmbito({ desde, hacia, efectos, usoCambiado, resolver }));
      if (!confirmado) { setConfAmbito(null); return { tipo: 'CANCELADO' }; }
      const r = await p.cliente.cambiarAmbitoCategoria(id, { row_version: rv, ambito: hacia, confirmacion_uso: efectos });
      const vigente = r.tipo === 'RECHAZADO' && r.codigo === 'CAMBIO_AMBITO_REQUIERE_CONFIRMACION' ? r.detalle?.efectos_activos : undefined;
      if (vigente && typeof vigente === 'object') { efectos = vigente as Record<string, number>; usoCambiado = true; continue; }
      setConfAmbito(null);
      return r.tipo === 'OK' ? { tipo: 'OK', rowVersion: r.datos.categoria.row_version } : r;
    }
  };

  /** Motivo legible de un rechazo de un paso (A9). */
  const motivoPaso = (r: Extract<ResultadoEdicion, { estado: 'RECHAZADO' }>, e: EdicionCategoria): string => {
    if (r.codigo === 'VERSION_DESFASADA') return MSG_VERSION;
    if (r.codigo === 'CATEGORIA_NOMBRE_DUPLICADO') {
      const destino = e.parent_id ? arbol?.porId.get(e.parent_id)?.nombre : null;
      return `ya hay una «${e.nombre}» activa en ${destino ? `«${destino}»` : 'el nivel de arriba'}.`;
    }
    if (r.codigo === 'CATEGORIA_MOVIMIENTO_BLOQUEADO_POR_PRESUPUESTO') return MSG_MOVER_PRESUPUESTO;
    if (r.codigo === 'CATEGORIA_PADRE_DESHABILITADO') return MSG_MOVER_PADRE_DESHABILITADO;
    if (r.codigo === 'CATEGORIA_PADRE_NO_VALIDO') return MSG_MOVER_PADRE_NO_VALIDO;
    return r.mensaje || 'No se ha podido guardar.';
  };

  /** A6 / U-02: «Guardar» por pasos; no es atómico (09k-2). */
  const guardarEdicion = async (e: EdicionCategoria) => {
    if (!detalle || guardando) return;
    const d = detalle;
    const pasos = planEdicion({ parent_id: d.parent_id, nombre: d.nombre, ambito: d.ambito }, e);
    if (pasos.length === 0) return setTarea(null);
    setGuardando(true);
    setResultadoEd(null);
    const r = await ejecutarEdicion(pasos, d.row_version, async (paso, rv): Promise<RespuestaPaso> => {
      const a = (x: Respuesta<{ categoria: { row_version: number } }>): RespuestaPaso => (x.tipo === 'OK' ? { tipo: 'OK', rowVersion: x.datos.categoria.row_version } : x);
      if (paso === 'MOVER') return a(await p.cliente.moverCategoria(d.id, { row_version: rv, parent_id: e.parent_id }));
      if (paso === 'RENOMBRAR') return a(await p.cliente.renombrarCategoria(d.id, { row_version: rv, nombre: e.nombre }));
      return pasoAmbito(d.id, d.ambito, e.ambito, rv);
    });
    setGuardando(false);
    if (r.estado === 'COMPLETO') return cerrarYRecargar(null);
    if (r.estado === 'INDETERMINADO') return cerrarYRecargar(MSG_INDETERMINADO);   // se relee antes de nada; sin reintento
    setResultadoEd(textoGuardadoAMedias(r, { motivo: r.estado === 'RECHAZADO' ? motivoPaso(r, e) : undefined }));
    void cargar(true);                                                              // la base de la hoja pasa a ser lo confirmado
  };

  const abrirEditar = () => {
    if (!detalle) return;
    setUbicacionEd(detalle.parent_id);
    setResultadoEd(null);
    setAviso(null);
    setTarea({ tipo: 'EDITAR' });
  };

  const desactivar = async (modo: 'RAMA' | 'SOLO_SI_SIN_HIJOS_ACTIVOS') => {
    if (!detalle || guardando) return;
    setGuardando(true);
    const r = await p.cliente.desactivarCategoria(detalle.id, { row_version: detalle.row_version, modo });
    setGuardando(false);
    if (r.tipo === 'RECHAZADO' && r.codigo === 'CATEGORIA_TIENE_HIJOS_ACTIVOS') {
      // Subcategorías activas que el árbol cargado no mostraba: se recarga y la hoja ofrece RAMA.
      setAviso(MSG_HIJOS_ACTIVOS);
      void cargar();
      return;
    }
    cerrarYRecargar(avisoFinal(r, 'No se ha podido desactivar.'));
  };

  const reactivar = async () => {
    if (!detalle || guardando) return;
    setGuardando(true);
    const r = await p.cliente.reactivarCategoria(detalle.id, { row_version: detalle.row_version });
    setGuardando(false);
    if (r.tipo === 'RECHAZADO' && r.codigo === 'CATEGORIA_PADRE_DESHABILITADO') return cerrarYRecargar(MSG_REACTIVAR_ANCESTRO);
    if (r.tipo === 'RECHAZADO' && r.codigo === 'CATEGORIA_NOMBRE_DUPLICADO')
      return cerrarYRecargar(`No se puede reactivar: ya hay una categoría activa llamada «${detalle.nombre}» en el mismo nivel. Cambia el nombre o la ubicación y guarda antes.`);
    cerrarYRecargar(avisoFinal(r, 'No se ha podido reactivar.'));
  };

  const guardarOrden = async (padre: string | null, orden: CategoriaNodo[]) => {
    if (!arbol || guardando) return;
    // Sin cambios: no se envía nada (decisión de ejecución).
    if (mismoOrden(orden, hijosDe(arbol, padre))) return cerrarYRecargar(MSG_SIN_CAMBIOS_ORDEN);
    setGuardando(true);
    const r = await p.cliente.reordenarCategorias({ parent_id: padre, hermanos: orden.map((n) => ({ id: n.id, row_version: n.row_version })) });
    setGuardando(false);
    if (r.tipo === 'RECHAZADO' && r.codigo === 'CONJUNTO_HERMANOS_DESFASADO') return cerrarYRecargar(MSG_CONJUNTO_DESFASADO);
    cerrarYRecargar(avisoFinal(r, 'No se ha podido guardar el orden.'));
  };

  // ------------------------------------------------------------------ swipe «Desactivar» (SWIPE-RULE)
  const rapida = useAccionRapida({ nuevoId: p.nuevoId, onHecha: async () => { await cargar(true); } });
  const ladoDesactivar = (n: CategoriaNodo): LadoSwipe | undefined => {
    if (!n.enabled || !arbol) return undefined;
    const conHijos = subcategoriasActivas(arbol, n.id).length > 0;
    return {
      etiqueta: 'Desactivar', icono: 'pause-circle-outline', tono: 'aviso',
      onEjecutar: () => {
        if (conHijos) {
          // Hay dudas (¿también sus subcategorías?): la hoja de siempre.
          setDetalleId(n.id);
          return setTarea({ tipo: 'DESACTIVAR' });
        }
        rapida.lanzar({
          clave: n.id,
          texto: `${n.nombre} desactivada`,
          enviar: async () => {
            const r = await p.cliente.desactivarCategoria(n.id, { row_version: n.row_version, modo: 'SOLO_SI_SIN_HIJOS_ACTIVOS' });
            if (r.tipo !== 'RECHAZADO') return r;
            return { ...r, mensaje: r.codigo === 'CATEGORIA_TIENE_HIJOS_ACTIVOS' ? MSG_HIJOS_ACTIVOS : avisoFinal(r, 'No se ha podido desactivar.') ?? r.mensaje };
          },
        });
      },
    };
  };

  // ------------------------------------------------------------------ tareas inmersivas
  if (tarea?.tipo === 'ONBOARDING') {
    return (
      <CategoriasSugeridas
        cliente={p.cliente}
        onCancelar={() => setTarea(null)}
        onCreadas={() => {
          setTarea(null);
          void cargar();
        }}
      />
    );
  }

  if (tarea?.tipo === 'ALTA' && arbol) {
    return (
      <NuevaCategoriaScreen
        cliente={p.cliente}
        nuevoId={p.nuevoId}
        arbol={arbol}
        padreInicial={tarea.padre}
        onRecargarArbol={async () => { await cargar(); }}
        onCancelar={() => setTarea(null)}
        onCambiosSinGuardar={p.onCambiosSinGuardar}
        almacen={p.almacen}
        onCreada={(padre, avisoAlta) => {
          setTarea(null);
          setDetalleId(null);
          setNivel(padre);
          setAviso(avisoAlta ?? null);
          void cargar();
        }}
      />
    );
  }

  if (tarea?.tipo === 'ORDEN' && arbol) {
    const padre = tarea.padre;
    const nodoPadre = padre ? arbol.porId.get(padre) : undefined;
    return (
      <EditarOrdenScreen
        migas={['Todas', ...(nodoPadre ? [...ancestros(arbol, nodoPadre.id), nodoPadre].map((n) => n.nombre) : [])]}
        hermanos={hijosDe(arbol, padre)}
        guardando={guardando}
        onGuardar={(orden) => void guardarOrden(padre, orden)}
        onCancelar={() => setTarea(null)}
      />
    );
  }

  // ------------------------------------------------------------------ detalle
  if (detalle && arbol && mag.pantalla) {
    return <View style={{ flex: 1, backgroundColor: c.background }}>{mag.pantalla}</View>;
  }

  if (detalle && arbol) {
    const padre = detalle.parent_id ? arbol.porId.get(detalle.parent_id) : undefined;
    const ruta = [...ancestros(arbol, detalle.id), detalle].map((n) => n.nombre).join(' › ');
    const icono = iconoDe(detalle.icon_key);
    return (
      <View testID="detalle-categoria" style={{ flex: 1, backgroundColor: c.background }}>
        <CabeceraNavegacion
          titulo={detalle.nombre}
          atras={{ etiqueta: padre?.nombre ?? 'Categorías', onPress: () => { setDetalleId(null); setAviso(null); } }}
          testIDAtras="detalle-atras"
          derecha={<BotonTexto testID="detalle-editar" titulo="Editar" onPress={abrirEditar} />}
        />
        <ScrollView contentContainerStyle={{ paddingBottom: inset.bottom + espacio.xl }}>
          <View style={s.cabDetalle}>
            <IconoCategoriaVista iconKey={detalle.icon_key} tamano={22} testID="detalle-icono-vista" />
            <View style={{ flex: 1 }}>
              <Text style={[tipo.titleMedium, { color: detalle.enabled ? c.textPrimary : c.textSecondary }]}>{detalle.nombre}</Text>
              <Text style={[tipo.caption, { color: c.textSecondary }]}>{ruta}</Text>
            </View>
          </View>
          {aviso ? (
            <View testID="detalle-aviso" accessibilityRole="alert" style={[s.aviso, { backgroundColor: c.partialSurface }]}>
              <Ionicons name="alert-circle-outline" size={18} color={c.warningText} />
              <Text style={[tipo.subheadline, { color: c.textPrimary, flexShrink: 1 }]}>{aviso}</Text>
            </View>
          ) : null}
          <FilaDato etiqueta="Ámbito" valor={ETIQUETA_AMBITO[detalle.ambito]} testID="detalle-ambito" />
          <FilaDato etiqueta="Estado" valor={detalle.enabled ? 'Activa' : 'Desactivada'} testID="detalle-estado" />
          <FilaDato etiqueta="Presupuesto por defecto" valor={detalle.presupuestable_default ? 'Sí' : 'No'} testID="detalle-presupuesto" />
          <Pressable
            testID="detalle-icono"
            accessibilityRole="button"
            accessibilityLabel={`Icono: ${icono?.etiqueta ?? 'Sin asignar'}. Cambiar icono`}
            onPress={() => setTarea({ tipo: 'ICONO' })}
            style={[s.filaDato, { borderBottomColor: c.separator }]}
          >
            <Text style={[tipo.body, { color: c.textSecondary, flex: 1 }]}>Icono</Text>
            {icono ? <Ionicons name={icono.glifo} size={18} color={c.textSecondary} /> : null}
            <Text style={[tipo.body, { color: c.textPrimary }]}>{icono?.etiqueta ?? 'Sin asignar'}</Text>
            <Ionicons name="chevron-forward" size={18} color={c.textSecondary} />
          </Pressable>
          <FilaVivienda
            ambito={detalle.ambito}
            valor={viviendaEnCurso && viviendaEnCurso.id === detalle.id ? viviendaEnCurso.valor : detalle.asociada_vivienda === true}
            guardando={guardando}
            onCambiar={(v) => void guardarVivienda(v)}
          />
          {mag.seccion}
        </ScrollView>
        {tarea?.tipo === 'ICONO' ? (
          <SelectorIconos
            nombreCategoria={detalle.nombre}
            inicial={detalle.icon_key}
            accion="Guardar icono"
            guardando={guardando}
            onAccion={(k) => void guardarIcono(k)}
            onCerrar={() => setTarea(null)}
          />
        ) : null}
        {tarea?.tipo === 'EDITAR' ? (
          <HojaEditarCategoria
            nodo={detalle}
            rutaDe={(id) => (id ? rutaDe(id, arbol.porId.get(id)?.nombre ?? '') : 'Arriba del todo')}
            ubicacion={ubicacionEd}
            onAbrirUbicacion={() => setSelUbicacion(true)}
            guardando={guardando}
            resultado={resultadoEd}
            onGuardar={(e) => void guardarEdicion(e)}
            onDesactivar={() => setTarea({ tipo: 'DESACTIVAR' })}
            onReactivar={() => void reactivar()}
            onCerrar={() => { setTarea(null); setResultadoEd(null); }}
          />
        ) : null}
        {tarea?.tipo === 'EDITAR' && selUbicacion ? (
          <SelectorCategorias
            testID="selector-mover"
            titulo={`Mover ${detalle.nombre} a:`}
            modo="AJUSTES"
            carga={carga}
            esVisible={destinoValido}
            esSeleccionable={destinoValido}
            motivo={() => null}
            seleccionadaId={ubicacionEd}
            opcionRaiz={{
              etiqueta: 'Arriba del todo',
              subtitulo: 'Sin categoría superior',
              seleccionada: ubicacionEd === null,
              onPress: () => { setUbicacionEd(null); setSelUbicacion(false); },
              testID: 'mover-raiz',
            }}
            onElegir={(n) => { setUbicacionEd(n.id); setSelUbicacion(false); }}
            onCerrar={() => setSelUbicacion(false)}
            onReintentar={() => void cargar()}
          />
        ) : null}
        {confRama ? (
          <HojaConfirmarViviendaRama nombre={confRama.nombre} n={confRama.n} guardando={false}
            onConfirmar={() => confRama.resolver(true)} onCerrar={() => confRama.resolver(false)} />
        ) : null}
        {confAmbito ? (
          <HojaConfirmarAmbito
            desde={confAmbito.desde}
            hacia={confAmbito.hacia}
            efectos={confAmbito.efectos}
            usoCambiado={confAmbito.usoCambiado}
            guardando={false}
            onConfirmar={() => confAmbito.resolver(true)}
            onCerrar={() => confAmbito.resolver(false)}
          />
        ) : null}
        {tarea?.tipo === 'DESACTIVAR' ? (
          <HojaDesactivar
            nodo={detalle}
            activas={subcategoriasActivas(arbol, detalle.id)}
            guardando={guardando}
            onDesactivar={(m) => void desactivar(m)}
            onCancelar={() => setTarea(null)}
          />
        ) : null}
      </View>
    );
  }

  // ------------------------------------------------------------------ lista por niveles
  const filas = hijosVisibles(nivel);
  const migas = arbol && nodoNivel ? [...ancestros(arbol, nodoNivel.id), nodoNivel] : [];
  const padreNivel = nodoNivel && arbol && nodoNivel.parent_id ? arbol.porId.get(nodoNivel.parent_id) : undefined;
  return (
    <View testID="pantalla-categorias" style={{ flex: 1, backgroundColor: c.background }} {...propsZonaSwipe}>
      <CabeceraNavegacion
        titulo={nodoNivel ? nodoNivel.nombre : 'Categorías'}
        atras={{ etiqueta: nodoNivel ? padreNivel?.nombre ?? 'Categorías' : 'Ajustes', onPress: () => (nodoNivel ? setNivel(nodoNivel.parent_id) : p.onAtras()) }}
        testIDAtras="categorias-atras"
        derecha={
          <Pressable testID="categorias-mas" accessibilityRole="button" accessibilityLabel="Nueva categoría" hitSlop={8} onPress={() => setTarea({ tipo: 'ALTA', padre: nodoNivel?.enabled ? nodoNivel.id : null })}>
            <Ionicons name="add" size={24} color={c.accentText} />
          </Pressable>
        }
      />
      <View style={s.filtro}>
        <Segmentado<Filtro>
          testIDBase="filtro"
          etiquetaGrupo="Mostrar"
          opciones={[{ valor: 'ACTIVAS', etiqueta: 'Activas' }, { valor: 'TODAS', etiqueta: 'Todas' }]}
          valor={filtro}
          onCambiar={setFiltro}
        />
      </View>
      {nodoNivel ? (
        <View testID="categorias-migas" style={[s.migas, { borderBottomColor: c.separator }]}>
          <Pressable testID="categorias-miga-todas" accessibilityRole="link" onPress={() => setNivel(null)} hitSlop={8}>
            <Text style={[tipo.footnote, { color: c.accentText }]}>Todas</Text>
          </Pressable>
          {migas.map((m, i) => (
            <React.Fragment key={m.id}>
              <Text style={[tipo.footnote, { color: c.textSecondary }]}> › </Text>
              {i < migas.length - 1 ? (
                <Pressable testID={`categorias-miga-${m.id}`} accessibilityRole="link" onPress={() => setNivel(m.id)} hitSlop={8}>
                  <Text style={[tipo.footnote, { color: c.accentText }]}>{m.nombre}</Text>
                </Pressable>
              ) : (
                <Text style={[tipo.footnote, { color: c.textPrimary }]}>{m.nombre}</Text>
              )}
            </React.Fragment>
          ))}
        </View>
      ) : null}
      <ScrollView {...propsScrollSwipe} contentContainerStyle={{ paddingBottom: espacio.xl }}>
        {carga.fase === 'CARGANDO' ? <View style={s.estado}><EstadoDato estado="CARGANDO" /></View> : null}
        {carga.fase === 'ERROR' ? (
          <Pressable testID="categorias-error" accessibilityRole="button" onPress={() => void cargar()} style={[s.estado, { minHeight: TACTIL_MIN }]}>
            <EstadoDato estado="ERROR_CARGA" detalle="No hemos podido cargar tus categorías · Tocar para reintentar" />
          </Pressable>
        ) : null}
        {aviso ? (
          <View testID="lista-aviso" accessibilityRole="alert" style={[s.aviso, { backgroundColor: c.partialSurface, marginTop: espacio.m }]}>
            <Ionicons name="alert-circle-outline" size={18} color={c.warningText} />
            <Text style={[tipo.subheadline, { color: c.textPrimary, flexShrink: 1 }]}>{aviso}</Text>
          </View>
        ) : null}
        {altaNoConsta ? (
          <View style={[s.pie, { borderTopWidth: 0 }]}>
            <BotonSecundario testID="alta-recuperar-descartar" titulo="Descartar" onPress={() => {
              setAltaNoConsta(false); setAviso(null); void descartarAltaCategoria(p.almacen ?? almacenLocal());
            }} />
            <BotonPrimario testID="alta-recuperar-reintentar" titulo="Reintentar" onPress={() => {
              setAltaNoConsta(false); void reintentarAltaCategoria(p.cliente, p.almacen ?? almacenLocal()).then(avisoAlta);
            }} />
          </View>
        ) : null}
        {nodoNivel ? (
          <View style={s.tarjetas}>
            <Fila
              testID="ver-detalle-nivel"
              iconKey={nodoNivel.icon_key}
              titulo={`Ver detalle de «${nodoNivel.nombre}»`}
              enfasis
              onPress={() => setDetalleId(nodoNivel.id)}
            />
          </View>
        ) : null}
        {arbol && arbol.porId.size === 0 && !desdeCero ? (
          <OfertaOnboarding onSugeridas={() => setTarea({ tipo: 'ONBOARDING' })} onDesdeCero={() => setDesdeCero(true)} />
        ) : null}
        {carga.fase === 'OK' && filas.length === 0 && !nodoNivel && !(arbol && arbol.porId.size === 0 && !desdeCero) ? (
          <View testID="categorias-vacio" style={s.estado}>
            <Text style={[tipo.body, { color: c.textSecondary }]}>
              {filtro === 'ACTIVAS' ? 'No tienes categorías activas en este nivel.' : 'Aún no tienes categorías.'}
            </Text>
          </View>
        ) : null}
        <View style={s.tarjetas}>
        {filas.filter((n) => !rapida.oculta(n.id)).map((n) => {
          const nHijos = hijosVisibles(n.id).length;
          const sub = [
            n.enabled ? null : 'Desactivada',
            n.ambito === 'INGRESO' ? 'Ingreso' : n.ambito === 'AMBOS' ? 'Gasto e ingreso' : null,
            nHijos > 0 ? `${nHijos} ${nHijos === 1 ? 'subcategoría' : 'subcategorías'}` : null,
          ].filter(Boolean).join(' · ');
          return (
            <Fila
              key={n.id}
              testID={`fila-${n.id}`}
              iconKey={n.icon_key}
              titulo={n.nombre}
              subtitulo={sub || undefined}
              inactiva={!n.enabled}
              onPress={() => (nHijos > 0 ? setNivel(n.id) : setDetalleId(n.id))}
              alternativa={ladoDesactivar(n)}
            />
          );
        })}
        </View>
      </ScrollView>
      {rapida.avisos}
      <View style={[s.pie, { borderTopColor: c.separator }]}>
        {arbol && hijosDe(arbol, nivel).length > 1 ? (
          <BotonSecundario testID="editar-orden-abrir" titulo="Editar orden" onPress={() => { setAviso(null); setTarea({ tipo: 'ORDEN', padre: nivel }); }} />
        ) : null}
      </View>
    </View>
  );
}

function Fila(p: { testID: string; iconKey: string | null; titulo: string; subtitulo?: string; inactiva?: boolean; enfasis?: boolean; onPress: () => void; alternativa?: LadoSwipe }) {
  const { tipo } = useEscala();
  const { c } = useTema();
  const a11y = accesibilidadLados(undefined, p.alternativa);
  return (
    <FilaDeslizable id={p.testID} alternativa={p.alternativa}>
    <Pressable
      testID={p.testID}
      accessibilityRole="button"
      accessibilityLabel={[p.titulo, p.subtitulo].filter(Boolean).join('. ')}
      accessibilityActions={a11y.accessibilityActions}
      onAccessibilityAction={(e) => void a11y.ejecutar(e.nativeEvent.actionName)}
      onPress={p.onPress}
      style={({ pressed }) => [s.fila, s.filaTarjeta, { opacity: pressed ? 0.7 : 1 }]}
    >
      <IconoCategoriaVista iconKey={p.iconKey} />
      <View style={{ flex: 1, gap: 2 }}>
        <Text style={[tipo.body, { color: p.enfasis ? c.accentText : p.inactiva ? c.textSecondary : c.textPrimary, fontWeight: p.enfasis ? '600' : '400' }]}>{p.titulo}</Text>
        {p.subtitulo ? <Text style={[tipo.caption, { color: c.textSecondary }]}>{p.subtitulo}</Text> : null}
      </View>
      <Ionicons name="chevron-forward" size={18} color={c.textSecondary} />
    </Pressable>
    </FilaDeslizable>
  );
}

function FilaAccion(p: { testID: string; titulo: string; critica?: boolean; onPress: () => void }) {
  const { tipo } = useEscala();
  const { c } = useTema();
  return (
    <Pressable
      testID={p.testID}
      accessibilityRole="button"
      accessibilityLabel={p.titulo}
      onPress={p.onPress}
      style={({ pressed }) => [s.filaDato, { borderBottomColor: c.separator, opacity: pressed ? 0.7 : 1 }]}
    >
      <Text style={[tipo.body, { color: p.critica ? c.criticalText : c.textPrimary, flex: 1 }]}>{p.titulo}</Text>
      {p.critica ? null : <Ionicons name="chevron-forward" size={18} color={c.textSecondary} />}
    </Pressable>
  );
}

/** CAT-VIV (lámina SET-CAT S01–S05): textos literales de la fila «Asociada a vivienda». */
export const NOTA_VIVIENDA_SI = 'Al registrar un gasto con esta categoría tendrás que elegir la propiedad. Lo ya registrado no cambia.';
export const NOTA_VIVIENDA_SI_AMBOS =
  'Al registrar un gasto con esta categoría tendrás que elegir la propiedad. Los ingresos con esta categoría no cambian. Lo ya registrado no cambia.';
export const NOTA_VIVIENDA_NO = 'Márcala si sus gastos son siempre de una vivienda (comunidad, IBI…). Lo ya registrado no cambia.';
export const NOTA_VIVIENDA_INGRESO =
  'Las categorías de ingreso no se asocian a una vivienda. Los ingresos de una vivienda (el alquiler) llegarán con los contratos de alquiler.';

function FilaVivienda(p: { ambito: CategoriaNodo['ambito']; valor: boolean; guardando: boolean; onCambiar: (v: boolean) => void }) {
  const { tipo } = useEscala();
  const { c } = useTema();
  const nota = p.ambito === 'INGRESO' ? NOTA_VIVIENDA_INGRESO : p.valor ? (p.ambito === 'AMBOS' ? NOTA_VIVIENDA_SI_AMBOS : NOTA_VIVIENDA_SI) : NOTA_VIVIENDA_NO;
  return (
    <>
      {p.ambito !== 'INGRESO' ? (
        <Pressable
          testID="detalle-vivienda"
          accessibilityRole="switch"
          accessibilityState={{ checked: p.valor, disabled: p.guardando }}
          accessibilityLabel={`Asociada a vivienda: ${p.valor ? 'Sí' : 'No'}`}
          onPress={() => { if (!p.guardando) p.onCambiar(!p.valor); }}
          style={[s.filaDato, { borderBottomColor: c.separator }]}
        >
          <Text style={[tipo.body, { color: c.textSecondary, flex: 1 }]}>Asociada a vivienda</Text>
          <Ionicons testID={p.valor ? 'detalle-vivienda-casa-si' : 'detalle-vivienda-casa-no'} name={p.valor ? 'home' : 'home-outline'} size={18}
            color={p.valor ? c.accentText : c.textSecondary} />
          <Text testID="detalle-vivienda-valor" style={[tipo.body, { color: c.textPrimary }]}>{p.valor ? 'Sí' : 'No'}</Text>
        </Pressable>
      ) : null}
      <Text testID="detalle-vivienda-nota" style={[tipo.caption, s.nota, { color: c.textSecondary }]}>{nota}</Text>
    </>
  );
}

function FilaDato(p: { etiqueta: string; valor: string; testID: string }) {
  const { tipo } = useEscala();
  const { c } = useTema();
  return (
    <View testID={p.testID} accessible accessibilityLabel={`${p.etiqueta}: ${p.valor}`} style={[s.filaDato, { borderBottomColor: c.separator }]}>
      <Text style={[tipo.body, { color: c.textSecondary, flex: 1 }]}>{p.etiqueta}</Text>
      <Text style={[tipo.body, { color: c.textPrimary }]}>{p.valor}</Text>
    </View>
  );
}

const s = StyleSheet.create({
  filtro: { paddingHorizontal: espacio.l, paddingVertical: espacio.s },
  migas: { flexDirection: 'row', flexWrap: 'wrap', alignItems: 'center', paddingHorizontal: espacio.l, paddingVertical: espacio.m, borderBottomWidth: StyleSheet.hairlineWidth },
  fila: { flexDirection: 'row', alignItems: 'center', gap: espacio.m, minHeight: TACTIL_MIN + 8, paddingHorizontal: espacio.l, paddingVertical: espacio.s, borderBottomWidth: StyleSheet.hairlineWidth },
  filaTarjeta: { borderBottomWidth: 0, paddingHorizontal: espacio.m },
  tarjetas: { paddingHorizontal: espacio.l, paddingTop: espacio.s, gap: espacio.s },
  filaDato: { flexDirection: 'row', alignItems: 'center', gap: espacio.s, minHeight: TACTIL_MIN + 4, paddingHorizontal: espacio.l, borderBottomWidth: StyleSheet.hairlineWidth },
  cabDetalle: { flexDirection: 'row', alignItems: 'center', gap: espacio.m, padding: espacio.l },
  aviso: { flexDirection: 'row', alignItems: 'flex-start', gap: espacio.s, borderRadius: radio.m, padding: espacio.m, marginHorizontal: espacio.l, marginBottom: espacio.m },
  estado: { padding: espacio.l },
  seccion: { paddingHorizontal: espacio.l, paddingTop: espacio.l, paddingBottom: espacio.xs },
  nota: { paddingHorizontal: espacio.l, paddingTop: espacio.m },
  pie: { padding: espacio.l, gap: espacio.s, borderTopWidth: StyleSheet.hairlineWidth },
});
