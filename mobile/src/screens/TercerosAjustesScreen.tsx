// ============================================================
// GAPTO MOBILE 2027
// Fichero: TercerosAjustesScreen.tsx
// Ruta: mobile/src/screens/TercerosAjustesScreen.tsx
// Descripción: Ajustes › Terceros (F05-03 J2 §2.5; F05 §46.3 A5, §46.4 R5; lámina REG-DYN / SET-TH / SET-CTX v0.1 S01, S02, P02). Lista con «Todos / Activos / Inactivos» y filtro LOCAL por nombre (normalización C06); fila nombre + naturaleza, «Inactivo» en los desactivados. Alta y edición (S02): Nombre y Naturaleza (Persona, Empresa, Organismo, Otro o «No lo sé»); «Los gastos ya registrados no cambian…». Antes del alta se consultan los posibles duplicados (P02: «Usar el existente», «Reactivar» o «Crear otro»; homónimos válidos, sin fusión). Desactivar / reactivar con row_version y sin borrado. VERSION_DESFASADA → recarga y aviso, sin reintento automático; INDETERMINADO → recarga; el alta reutiliza su UUID.
// Versión: 0.1.0 (F05-03/F05-04 J2 §2.5)
// Versión: 0.2.0 (F05-05 K3 §2.5; F05 §49.4 A5/A8, D-SRCH-10/12; lámina SRCH-ACT-AFI C1–C3): en la ficha del tercero (la misma vista de edición, para no cambiar la navegación de F05-04), «Uso en Gapto · N registros · último <fecha>» con «Ver sus registros ›» (Actividad filtrada por el tercero, todo el historial); «Categorías habituales» (afinidades guardadas: «Quitar» con confirmación C3, o «No disponible» si la categoría está desactivada; «+ Añadir categoría» con el selector jerárquico y búsqueda, solo activas, la ya habitual marcada «Ya es habitual»); «Según tu historial» con «Guardar» («N de tus M gastos en <tercero>»). Cada alta o retirada es una escritura independiente con su UUID; los errores se muestran y se recarga, sin reintento automático.
// Versión: 0.3.0 (F05-06 M3 §B1; lámina REP v0.2 E5, P-REP-03): en la ficha de una persona, encima de «Ver sus registros», «Pendiente con <persona> · Te debe X · Le debes Y ›» (GET /v1/terceros/{id}/pendiente, solo si la raíz pasa `onPendienteCon`); solo aparece si hay algo pendiente. Con un saldo desconocido dice «Sin determinar», nunca 0,00 €.
// Versión: 0.4.0 (F05-06 M5 SWIPE2; lámina SWIPE-01 v0.2 S9; SWIPE-RULE): cada tercero va en tarjeta; deslizar a la izquierda un tercero ACTIVO es «Desactivar» (tono de aviso, nunca rojo): aviso «<Nombre> desactivado · Deshacer» y, a los 5 s, la misma ruta que el botón «Desactivar» del detalle. Se puede reactivar después; nunca borra registros.
// Versión: 0.5.0 (swipe (F05-06 M5 SWIPE3; lámina SWIPE-01 v0.3): lados `principal` / `alternativa` del componente común (principal a la izquierda); la raíz y el scroll cierran la fila abierta a medias (`propsZonaSwipe`, `propsScrollSwipe`).)
// Versión: 0.5.1 (F06-M1 Tokens, V1 con anillo (F06-D003; dictamen PT-01..PT-12 del 2026-11-05)): el texto y los iconos con significado usan los tokens de rol (`accentText`, `criticalText`, `positiveText`, `warningText`); los rellenos semánticos siguen solo como relleno, borde o fondo.
// Versión: 0.6.0 (F06 T1 UX-1 · M-03, Q-UX-06: publica la señal «hay cambios sin guardar» de su formulario (`usarCambiosSinGuardar`; prop opcional `onCambiosSinGuardar`); sin cambios de escritura).
// Versión: 0.7.0 (F06 T1 UX-1 · DUD-UX1-01, decisión de Moisés del lote 26): salir del formulario con cambios por «Cancelar» pregunta «¿Descartar cambios?» (Descartar / Seguir editando, `salir` de `usarCambiosSinGuardar`); sin cambios sale sin preguntar.
// Versión: 0.8.0 (F06 T6 · Retoques 2 R7, «Mejoras» punto 7): las filas de «Categorías habituales» y de «Según tu historial» usan la fila de lista de las demás fichas (`ef.filaTarjeta`: altura, márgenes) y la acción («Quitar», «Guardar») alineada a la derecha (`ef.accionFila`); sin cambios de lectura ni de escritura.
// Versión: 0.8.1 (ADENDA_13 C; AJ-SET-APA-04): `tipo`/`importe`/`escalarTexto` se leen con useEscala() (escala del proveedor, no global); migración mecánica, sin cambio de tamaños.
// Versión: 0.9.0 (F06 UXF N3 D3–D5, CONTRATO_N3_D3_D5_v0.4 (d3d0d3cf…2a5a) + ADENDA_CONTRATO_N3_v0.4-A (fcdba7cd…d61b); rama t6-n3-d3d5, sin integrar): D3: «¿Quitar…?» recibe `onCerrar` = `setQuitar(null)` (el callback exacto de su «Cancelar», que se retira); cerrar no quita.
// Versión: 0.8.0-T6 [numeración de la rama t6-ux-agil; integrada en la 0.10.0] (F06 T6 · S7-A N2; DP-09, DT-04): casilla «Es banco o entidad financiera» en el alta y la edición; al guardar añade el rol ENTIDAD_FINANCIERA (`anadirRoles`, solo añade: el contrato C-TER-01 no admite quitar roles). Si el rol no se escribe, se avisa.
// Versión: 0.10.0 (F06 0912D · integ-tren-b, mandato 190381b7…): integra t6-ux-agil (S4–S7-A y fila 76) con la pila ya integrada (S1–S3, apariencia, escala, N3 D3–D5) y M3; historiales unidos, sin otro cambio que la unión.
// Versión: 0.11.0 (F06 0912K CAT-CLAS; lámina v0.6 B0): entrada «Clasificaciones» arriba de la lista (Ajustes › Terceros › Clasificaciones) que abre
//   ClasificacionesAjustesScreen; no es una tarea inmersiva. Sin recuento en la fila (no se añade ninguna lectura a esta pantalla).
// Versión: 0.12.0 (F06 1217i B5-a CAT-CLAS, contrato B5 v0.5 O-B5-09): la fila «Clasificaciones» muestra el recuento de las clasificaciones EFECTIVAMENTE activas tras una lectura correcta y exhaustiva de GET /v1/clasificaciones-tercero; si la lectura falla o la jerarquía no es verificable, sin número (neutro). Se relee al volver a la lista y al cambiar el árbol (U-10).
// Versión: 0.10.0-OP8 [numeración de la rama t6-t5-e5-op8; integrada en la 0.11.0] (F06 T5 · E5 op 8 mínima, parte B, B7; CONTENCION v0.1.3 §4): el acceso «Pendiente con X» de la ficha también aparece con solo fianzas (`hayPendiente` las cuenta), con «Te debe» / «Le debes» de lo compensable (0,00 € sin compensables) y el bloque de fianzas con su nota debajo.
// Versión: 0.11.0 (F06 0912L tanda A · A4, rama ta-a4-fianzas, mandato 7c343d8b…; contrato §A4.1 bis): integra la op 8 v1 (ac821b5) con el historial de integ-tren-b @ 49b7048; historiales unidos, sin otro cambio que la unión.
// Versión: 0.13.0 (F06 1217t B4 [F06-27]; rebase de cand/1217i-b4 sobre main 202f333 + C1B): une las historias de main y de la rama B4 (op 8 fianza); sin otro cambio que la union.
// Versión: 0.14.0 (F06 1220 TERC · decisión 17bd; lámina 17bb v0.2 validada, SHA-256 8234664d…920a): la ficha de un tercero guardado pasa a PESTAÑAS General · Registros · Categorías · Clasificaciones (`Segmentado unaLinea`: una fila con letra normal, 2×2 con letra grande, 17av; la misma regla `unaFilaLegible` que Patrimonio y Deuda). General = nombre, naturaleza y «Es banco…», con pie fijo de solo «Guardar» (solo en General) y «Desactivar»/«Reactivar» al fondo de su contenido. Registros = «Uso en Gapto», «Pendiente con» y «Ver sus registros». Categorías = «Categorías habituales» y «Según tu historial» como antes (guardan al añadir o quitar). Clasificaciones (nueva) = las del tercero con ★ principal cambiable tocando otra etiqueta y «+ Añadir clasificación» (solo añadir; la hoja se extrae a components/ClasificarTercero.tsx). Cambiar de pestaña conserva lo tecleado y lo señala (punto ámbar en «General» y nota «Ir a General» en las demás); «¿Descartar cambios?» solo al salir. Tercero nuevo: solo General, sin selector, hasta guardarse. VERSION_DESFASADA: cada alta o cambio de principal relee la ficha y la lista (el row_version del tercero sube) sin tocar lo tecleado. Sin insignia de pendientes en «Registros»: `Segmentado` solo admite etiquetas de texto y no se modifica (17bd). Sin cambios de servidor.
// Versión: 0.15.0 (F06 1220 INTEG11 · decisión 17bf): el selector de pestañas, la nota «Ir a General» y el pie fijo «Guardar» pasan al componente común components/FichaPestanas.tsx (el mismo de la ficha de propiedad); mismos textos, testID y comportamiento (el selector pasa a rol tablist/tab de accesibilidad).
// Versión: 0.16.0 (F06 1221 BOTON-A · decisiones 17bn y 17bo): los selectores de opciones de formulario usan el botón de opción A (`OpcionesBotonA`/`OpcionBotonA`); etiquetas «parcial» solo con color donde aplica.
// Versión: 0.17.0 (F06 1221 CLI-17BU · decisión 17bu-5): el aviso al descartar cambios sin guardar pasa al formato de Nuevo gasto («¿Descartar este tercero? Los datos introducidos se perderán.», «Seguir aquí» / «Salir») al principio del contenido (`usarCambiosSinGuardar` con `enLinea` 'CLASICOS' y `panelEnLinea`; mismos testID `descartar-cambios`, `-seguir`, `-descartar`); sin cambiar reglas de guardado.
// ============================================================

import { Ionicons } from '@expo/vector-icons';
import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { Pressable, ScrollView, Text, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { propsScrollSwipe, propsZonaSwipe, useAccionRapida, type LadoSwipe } from '../components/AccionRapida';

import type { ClienteApi, DetalleAfinidades, NaturalezaTercero, Respuesta, ResultadoComandoTercero, Tercero } from '../api/cliente';
import { BotonPrimario, CabeceraNavegacion, EstadoDato, Segmentado } from '../components/Basicos';
import { OpcionBotonA } from '../components/OpcionesBotonA';
import { EtiquetasClasificacion, HojaClasificarTercero } from '../components/ClasificarTercero';
import { AvisoCaja, CabeceraTarea, Caja, Campo, CampoTexto, estilosFormulario as ef, FilaLista, Tarjeta } from '../components/Formulario';
import { usarAvisoArriba, usarCambiosSinGuardar } from '../components/CambiosSinGuardar';
import { NotaSinGuardar, PieFijo, SelectorPestanas } from '../components/FichaPestanas';
import { BotonCritico, Hoja } from '../components/HojasCategoria';
import { configApi } from '../api/config';
import { ClasificacionesAjustesScreen } from './ClasificacionesAjustesScreen';
import { contarClasificacionesActivas, textoCuantas, type RecuentoClasificaciones } from '../domain/clasificaciones';
import { lectorVigente, useGeneracionClasificaciones } from '../state/invalidacionClasificaciones';
import { type ClienteContratos, crearClienteContratos } from '../api/contratos';
import { TEXTO_DUPLICADO, TEXTO_INACTIVO } from '../components/SelectorTercero';
import { BotonSecundario, CargaArbol, SelectorCategorias } from '../components/SelectorCategorias';
import { construirArbol } from '../domain/categoria';
import { construirArbolClasificaciones, TEXTO_ETIQUETAS_FIJAS } from '../domain/clasificaciones';
import {
  hayPestanas, mostrarNotaSinGuardar, mostrarPieGuardar, mostrarPuntoGeneral, pestanaEfectiva, PESTANAS_TERCERO, type PestanaTercero,
  TEXTO_SIN_GUARDAR_GENERAL, TEXTO_TERCERO_NUEVO_PESTANAS,
} from '../domain/fichaTercero';
import { usarClasificacionesTercero } from '../state/useClasificacionesTercero';
import { diaMesIso, isoLocal } from '../domain/fechas';
import { detalleTercero, filtrar, NATURALEZAS } from '../domain/maestros';
import { conTotalesCompensables, fianzasDe, hayPendiente, PendienteConPersona, textoSaldo } from '../domain/reparto';
import { FianzasNoCompensables } from '../components/FianzasNoCompensables';
import { useEscala, useTema } from '../theme/tema';
import { espacio, TACTIL_MIN } from '../theme/tokens';

export const TEXTO_S02 = 'Los gastos ya registrados no cambian: el tercero se muestra con su nombre actual.';
/** DERIVADO. */
export const TEXTO_DESACTIVADO = 'Desactivado: deja de ofrecerse al registrar. Lo ya registrado no cambia.';
/** DERIVADO. */
export const TEXTO_REACTIVADO = 'Reactivado: vuelve a ofrecerse al registrar.';
export const TEXTO_VERSION = 'Este tercero ha cambiado mientras lo editabas. Hemos cargado la versión actual. Revisa y guarda de nuevo.';
export const TEXTO_INDETERMINADO = 'No se ha podido confirmar el cambio. Revisa el estado actual antes de repetirlo.';
/** DERIVADO. */
export const TEXTO_VACIO = 'Aún no tienes terceros. Se crean al registrar o desde aquí.';

type Filtro = 'TODOS' | 'ACTIVOS' | 'INACTIVOS';
type Carga = { fase: 'CARGANDO' } | { fase: 'ERROR' } | { fase: 'OK'; lista: Tercero[] };
type Vista = { v: 'LISTA' } | { v: 'NUEVO' } | { v: 'EDITAR'; id: string } | { v: 'CLASIFICACIONES' };
interface Form {
  nombre: string;
  naturaleza: NaturalezaTercero | null;
  /** F06 T6 · S7-A: marcar como banco o entidad financiera al guardar (solo añade: el rol no se quita). */
  banco?: boolean;
}

export const TEXTO_HABITUALES = (t: string) => `Las categorías habituales se sugieren primero al registrar con ${t}. Nunca se eligen solas.`;
export const TEXTO_QUITAR = (t: string) => `Dejará de sugerirse como guardada. Puede seguir apareciendo si la usas a menudo con ${t}. Tus registros no cambian.`;

/** F06 T6 · S7-A: ayuda de la casilla de banco (el rol solo se añade; la ruta de roles no admite quitarlo). */
export const TEXTO_BANCO_AYUDA = 'Aparecerá al elegir el banco de una hipoteca. Una vez marcado no se puede desmarcar.';
export const TEXTO_BANCO_NO_MARCADO = 'Se ha guardado, pero no se ha podido marcar como banco. Vuelve a intentarlo.';

export function TercerosAjustesScreen(p: {
  /** F06 T6 · S7-A: cliente de roles de tercero (por defecto, el de `configApi`). */
  contratos?: ClienteContratos;
  cliente: ClienteApi;
  nuevoId: () => string;
  onAtras: () => void;
  onInmersiva: (x: boolean) => void;
  /** UX-1 M-03: publica si su formulario tiene cambios sin guardar (Q-UX-06). */
  onCambiosSinGuardar?: (hay: boolean) => void;
  /** F05-05: fecha funcional (ventana del historial) y «Ver sus registros». */
  ahora?: () => Date;
  onVerRegistros?: (t: { id: string; nombre: string }) => void;
  /** F05-05: al volver de «Registros de», reabre la ficha de este tercero. */
  volverA?: string | null;
  /** F05-06 M3: «Pendiente con <persona>» (E5). */
  onPendienteCon?: (t: { terceroId: string; nombre: string }) => void;
}) {
  const { tipo } = useEscala();
  const { c } = useTema();
  const inset = useSafeAreaInsets();
  const [carga, setCarga] = useState<Carga>({ fase: 'CARGANDO' });
  const [vista, setVista] = useState<Vista>({ v: 'LISTA' });
  // O-B5-09: recuento de clasificaciones efectivamente activas (null = sin lectura acreditada → neutro)
  const [recuento, setRecuento] = useState<RecuentoClasificaciones>({ tipo: 'NEUTRO', motivo: 'SIN_LECTURA' });
  const generacionClasif = useGeneracionClasificaciones();
  const lectorRecuento = useRef(lectorVigente());
  const contratosRecuento = p.contratos;
  const [filtro, setFiltro] = useState<Filtro>('TODOS');
  const [texto, setTexto] = useState('');
  const [form, setForm] = useState<Form>({ nombre: '', naturaleza: null });
  const salida = usarCambiosSinGuardar(vista.v === 'NUEVO' || vista.v === 'EDITAR', form, p.onCambiosSinGuardar, 'este tercero', 'CLASICOS');
  const refArriba = usarAvisoArriba(salida.preguntando);
  const [idAlta, setIdAlta] = useState<string | null>(null);
  const [aviso, setAviso] = useState<AvisoCaja>(null);
  const [candidatos, setCandidatos] = useState<Tercero[] | null>(null);
  const [ocupado, setOcupado] = useState(false);
  const [afinidades, setAfinidades] = useState<{ fase: 'CARGANDO' } | { fase: 'ERROR' } | { fase: 'OK'; d: DetalleAfinidades }>({ fase: 'CARGANDO' });
  const [quitar, setQuitar] = useState<{ id: string; nombre: string } | null>(null);
  const [anadir, setAnadir] = useState(false);
  const [pestana, setPestana] = useState<PestanaTercero>('GENERAL');
  const [clasifAbierta, setClasifAbierta] = useState(false);
  const [hojaClasif, setHojaClasif] = useState(false);
  const [arbol, setArbol] = useState<CargaArbol>({ fase: 'CARGANDO' });
  const contratosApi = useMemo(() => p.contratos ?? crearClienteContratos(configApi), [p.contratos]);
  const hoyIso = isoLocal((p.ahora ?? (() => new Date()))());

  const cargar = useCallback(
    async (silencioso = false): Promise<Tercero[] | null> => {
      if (!silencioso) setCarga({ fase: 'CARGANDO' });
      const r = await p.cliente.listarTerceros();
      if (r.tipo !== 'OK') {
        if (!silencioso) setCarga({ fase: 'ERROR' });
        return null;
      }
      setCarga({ fase: 'OK', lista: r.datos.terceros });
      return r.datos.terceros;
    },
    [p.cliente],
  );
  useEffect(() => {
    void cargar();
  }, [cargar]);
  useEffect(() => {
    if (vista.v !== 'LISTA') return;
    const vigente = lectorRecuento.current.empezar();
    const api = contratosRecuento ?? crearClienteContratos(configApi);
    void api.clasificacionesTercero().then((r) => {
      if (!vigente()) return;                                                   // respuesta tardia: no se instala
      setRecuento(r.tipo === 'OK' ? contarClasificacionesActivas(r.datos.clasificaciones) : contarClasificacionesActivas(null));
    }, () => { if (vigente()) setRecuento(contarClasificacionesActivas(null)); });
  }, [vista.v, generacionClasif, contratosRecuento]);
  useEffect(() => {
    p.onInmersiva(vista.v !== 'LISTA' && vista.v !== 'CLASIFICACIONES');
  }, [vista.v]);
  useEffect(() => () => p.onInmersiva(false), []);

  const lista = carga.fase === 'OK' ? carga.lista : [];
  const visibles = useMemo(() => {
    const base = lista.filter((t) => (filtro === 'TODOS' ? true : filtro === 'ACTIVOS' ? t.enabled : !t.enabled));
    return filtrar(base, texto).sort((a, b) => a.nombre.localeCompare(b.nombre, 'es') || (a.id < b.id ? -1 : 1));
  }, [lista, filtro, texto]);
  const actual = vista.v === 'EDITAR' ? lista.find((t) => t.id === vista.id) ?? null : null;

  // F05-05 (C1): afinidades del tercero de la ficha.
  const cargarAfinidades = useCallback(
    async (id: string) => {
      setAfinidades({ fase: 'CARGANDO' });
      const r = await p.cliente.afinidadesTercero(id, hoyIso);
      setAfinidades(r.tipo === 'OK' ? { fase: 'OK', d: r.datos } : { fase: 'ERROR' });
    },
    [p.cliente, hoyIso],
  );
  const idFicha = vista.v === 'EDITAR' ? vista.id : null;
  useEffect(() => {
    if (idFicha) void cargarAfinidades(idFicha);
  }, [idFicha]);
  // 17bd: pestaña «Clasificaciones» (ficha del tercero, lista de clasificaciones y escrituras; relee la lista de terceros tras cada una).
  const clasif = usarClasificacionesTercero({
    contratos: contratosApi, terceroId: idFicha, activa: clasifAbierta && idFicha !== null, nuevoId: p.nuevoId, onTerceroCambiado: () => cargar(true),
  });
  const arbolClasif = clasif.lista ? construirArbolClasificaciones(clasif.lista) : null;
  const elegirPestana = (v: PestanaTercero) => {
    setPestana(v);
    if (v === 'CLASIFICACIONES') setClasifAbierta(true);
  };
  // F05-06 M3 (E5): lo pendiente con la persona de la ficha.
  const [pendiente, setPendiente] = useState<PendienteConPersona | null>(null);
  useEffect(() => {
    setPendiente(null);
    if (!idFicha || !p.onPendienteCon) return;
    let vivo = true;
    void p.cliente.pendienteCon(idFicha).then((r) => {
      if (vivo && r.tipo === 'OK') setPendiente(r.datos);
    });
    return () => {
      vivo = false;
    };
  }, [idFicha]);
  // Al volver de «Registros de <tercero>», se reabre su ficha una vez.
  const reabierto = useRef(false);
  useEffect(() => {
    if (reabierto.current || !p.volverA || carga.fase !== 'OK') return;
    reabierto.current = true;
    const t = carga.lista.find((x) => x.id === p.volverA);
    if (t) abrirEditar(t, null, 'REGISTROS');
  }, [carga]);

  const escribirAfinidad = async (accion: () => Promise<Respuesta<unknown>>) => {
    if (!actual || ocupado) return;
    setOcupado(true);
    setAviso(null);
    const r = await accion();
    setOcupado(false);
    if (r.tipo === 'INDETERMINADO') setAviso({ tipo: 'AVISO', texto: TEXTO_INDETERMINADO });
    else if (r.tipo === 'RECHAZADO') setAviso({ tipo: 'AVISO', texto: r.mensaje || TEXTO_INDETERMINADO });
    await cargarAfinidades(actual.id);
  };
  const guardarAfinidad = (categoriaId: string) =>
    escribirAfinidad(() => p.cliente.altaAfinidad({ id: p.nuevoId(), tercero_id: actual!.id, categoria_id: categoriaId }));
  const abrirAnadir = async () => {
    setAnadir(true);
    if (arbol.fase !== 'OK') {
      const r = await p.cliente.arbolCategorias();
      setArbol(r.tipo === 'OK' ? { fase: 'OK', arbol: construirArbol(r.datos.categorias) } : { fase: 'ERROR' });
    }
  };

  const abrirNuevo = () => {
    setForm({ nombre: '', naturaleza: null });
    setIdAlta(p.nuevoId()); // UUID sellado al abrir: el reintento usa el MISMO
    setAviso(null);
    setCandidatos(null);
    setPestana('GENERAL');
    setClasifAbierta(false);
    setHojaClasif(false);
    setVista({ v: 'NUEVO' });
  };
  const abrirEditar = (t: Tercero, a: AvisoCaja = null, pest: PestanaTercero = 'GENERAL') => {
    setForm({ nombre: t.nombre, naturaleza: t.naturaleza });
    setAviso(a);
    setCandidatos(null);
    setPestana(pest);
    setClasifAbierta(pest === 'CLASIFICACIONES');
    setHojaClasif(false);
    setVista({ v: 'EDITAR', id: t.id });
  };

  const tratar = async (r: Respuesta<ResultadoComandoTercero>, base: Tercero | null, ok: string | null) => {
    const l = await cargar(true);
    if (clasifAbierta && base) void clasif.recargar();                          // 17bd: el row_version del tercero pudo cambiar
    if (r.tipo === 'OK') {
      if (ok) return abrirEditar(r.datos.tercero, { tipo: 'OK', texto: ok });
      return setVista({ v: 'LISTA' });
    }
    if (r.tipo === 'INDETERMINADO') {
      if (!base && l?.some((t) => t.id === idAlta)) return setVista({ v: 'LISTA' });
      return setAviso({ tipo: 'AVISO', texto: TEXTO_INDETERMINADO });
    }
    if (r.codigo === 'VERSION_DESFASADA' && base) {
      const x = l?.find((t) => t.id === base.id);
      if (x) setForm({ nombre: x.nombre, naturaleza: x.naturaleza });
      return setAviso({ tipo: 'AVISO', texto: TEXTO_VERSION });
    }
    if (r.codigo === 'TERCERO_NO_ENCONTRADO') return setVista({ v: 'LISTA' });
    setAviso({ tipo: 'AVISO', texto: r.mensaje || TEXTO_INDETERMINADO });
  };

  const guardar = async (forzar = false) => {
    const nombre = form.nombre.trim();
    if (ocupado || clasif.escribiendo || !nombre) return;
    setOcupado(true);
    setAviso(null);
    if (!actual && !forzar) {
      const cand = await p.cliente.candidatosTercero(nombre);
      if (cand.tipo === 'OK' && cand.datos.terceros.length > 0) {
        setOcupado(false);
        return setCandidatos(cand.datos.terceros);
      }
    }
    setCandidatos(null);
    const r = actual
      ? await p.cliente.editarTercero(actual.id, { row_version: actual.row_version, nombre, naturaleza: form.naturaleza })
      : await p.cliente.altaTercero({ id: idAlta!, nombre, naturaleza: form.naturaleza });
    // F06 T6 · S7-A (DP-09): «Es banco o entidad financiera» añade el rol ENTIDAD_FINANCIERA con la ruta de roles de siempre.
    if (r.tipo === 'OK' && form.banco) {
      const api = p.contratos ?? crearClienteContratos(configApi);
      const m = await api.anadirRoles(r.datos.tercero.id, { intencion_id: p.nuevoId(), row_version_esperada: r.datos.tercero.row_version, anadir: ['ENTIDAD_FINANCIERA'] });
      if (m.tipo !== 'OK') {
        await cargar(true);
        if (clasifAbierta) void clasif.recargar();
        setOcupado(false);
        return setAviso({ tipo: 'AVISO', texto: TEXTO_BANCO_NO_MARCADO });
      }
    }
    await tratar(r, actual, null);
    setOcupado(false);
  };

  const cambiarEstado = async (t: Tercero, accion: 'DESACTIVAR' | 'REACTIVAR') => {
    if (ocupado) return;
    setOcupado(true);
    setAviso(null);
    const r = accion === 'DESACTIVAR' ? await p.cliente.desactivarTercero(t.id, t.row_version) : await p.cliente.reactivarTercero(t.id, t.row_version);
    await tratar(r, t, accion === 'DESACTIVAR' ? TEXTO_DESACTIVADO : TEXTO_REACTIVADO);
    setOcupado(false);
  };

  // ---------------------------------------------------------------- swipe «Desactivar» (SWIPE-RULE)
  const rapida = useAccionRapida({ nuevoId: p.nuevoId, onHecha: async () => { await cargar(true); } });
  const ladoDesactivar = (t: Tercero): LadoSwipe | undefined =>
    t.enabled
      ? { etiqueta: 'Desactivar', icono: 'pause-circle-outline', tono: 'aviso', onEjecutar: () => void rapida.lanzar({
          clave: t.id, texto: `${t.nombre} desactivado`, enviar: () => p.cliente.desactivarTercero(t.id, t.row_version) }) }
      : undefined;

  // ---------------------------------------------------------------- formulario (S02 / P02)
  if (vista.v === 'CLASIFICACIONES') {
    return <ClasificacionesAjustesScreen contratos={p.contratos ?? crearClienteContratos(configApi)} nuevoId={p.nuevoId} etiquetaAtras="Terceros" onAtras={() => setVista({ v: 'LISTA' })} />;
  }
  if (vista.v !== 'LISTA') {
    const nombre = form.nombre.trim();
    const esNuevo = !actual;
    const pest = pestanaEfectiva(pestana, esNuevo);
    const puntoGeneral = mostrarPuntoGeneral(salida.hay, pest);
    return (
      <View testID="ajter-form" style={{ flex: 1, backgroundColor: c.background }}>
        <CabeceraTarea titulo={actual ? 'Editar tercero' : 'Nuevo tercero'} testIDCancelar="ajter-cancelar" onCancelar={() => salida.salir(() => setVista({ v: 'LISTA' }))} />
        {hayPestanas(esNuevo) ? (
          <SelectorPestanas<PestanaTercero> testIDBase="ajter-pestana" etiquetaGrupo="Secciones del tercero" opciones={PESTANAS_TERCERO} valor={pest} onCambiar={elegirPestana}
            punto={puntoGeneral} />
        ) : null}
        <ScrollView ref={refArriba} contentContainerStyle={[ef.cuerpo, { paddingBottom: pest === 'GENERAL' ? espacio.xxl : inset.bottom + espacio.xxl }]} keyboardShouldPersistTaps="handled">
          {salida.panelEnLinea}
          {aviso ? <Caja testID={aviso.tipo === 'OK' ? 'ajter-aviso-ok' : 'ajter-aviso'} aviso={aviso} /> : null}
          {mostrarNotaSinGuardar(salida.hay, pest) ? (
            <NotaSinGuardar testID="ajter-sin-guardar" testIDIr="ajter-ir-general" texto={TEXTO_SIN_GUARDAR_GENERAL} irA="Ir a General" onIr={() => elegirPestana('GENERAL')} />
          ) : null}

          {pest === 'GENERAL' ? (
            <>
              <Campo etiqueta="Nombre">
                <CampoTexto testID="ajter-nombre" etiqueta="Nombre" valor={form.nombre} maximo={120} onCambiar={(t) => { setForm({ ...form, nombre: t }); setCandidatos(null); }} />
              </Campo>
              <Campo etiqueta="Naturaleza">
                <View style={ef.chips}>
                  {NATURALEZAS.map((n) => (
                    <OpcionBotonA key={n.etiqueta} testID={`ajter-nat-${n.valor ?? 'NS'}`} etiqueta={n.etiqueta} seleccionado={form.naturaleza === n.valor}
                      onPress={() => setForm({ ...form, naturaleza: n.valor })} />
                  ))}
                </View>
              </Campo>
              <OpcionBotonA testID="ajter-banco" etiqueta="Es banco o entidad financiera" seleccionado={!!form.banco} onPress={() => setForm({ ...form, banco: !form.banco })} />
              <Text testID="ajter-banco-ayuda" style={[tipo.footnote, { color: c.textSecondary }]}>{TEXTO_BANCO_AYUDA}</Text>
              {actual ? <Text style={[tipo.footnote, { color: c.textSecondary }]}>{TEXTO_S02}</Text> : null}
              {esNuevo ? <Text testID="ajter-nuevo-nota" style={[tipo.footnote, { color: c.textSecondary }]}>{TEXTO_TERCERO_NUEVO_PESTANAS}</Text> : null}
              {candidatos ? (
                <View testID="ajter-duplicado" style={{ gap: espacio.s }}>
                  <Caja testID="ajter-duplicado-aviso" aviso={{ tipo: 'AVISO', texto: TEXTO_DUPLICADO }} />
                  <Tarjeta>
                    {candidatos.map((t, i) => (
                      <FilaLista key={t.id} testID={`ajter-candidato-${t.id}`} titulo={t.nombre} ultima={i === candidatos.length - 1}
                        detalle={t.enabled ? detalleTercero(t) : `Inactivo · ${TEXTO_INACTIVO}`} apagada={!t.enabled}
                        onPress={() => abrirEditar(t)} />
                    ))}
                  </Tarjeta>
                  {candidatos.filter((t) => !t.enabled).slice(0, 1).map((t) => (
                    <BotonPrimario key="r" testID="ajter-reactivar-candidato" titulo="Reactivar" cargando={ocupado} onPress={() => void cambiarEstado(t, 'REACTIVAR')} />
                  ))}
                  {candidatos.filter((t) => t.enabled).slice(0, 1).map((t) => (
                    <BotonSecundario key="u" testID="ajter-usar-existente" titulo="Usar el existente" onPress={() => abrirEditar(t)} />
                  ))}
                  <BotonSecundario testID="ajter-crear-otro" titulo={`Crear otro «${nombre}»`} onPress={() => void guardar(true)} />
                </View>
              ) : null}
              {actual ? (
                <View style={{ gap: espacio.s, marginTop: espacio.m }}>
                  {actual.enabled ? (
                    <BotonSecundario testID="ajter-desactivar" titulo="Desactivar" critico onPress={() => void cambiarEstado(actual, 'DESACTIVAR')} />
                  ) : (
                    <BotonSecundario testID="ajter-reactivar" titulo="Reactivar" onPress={() => void cambiarEstado(actual, 'REACTIVAR')} />
                  )}
                  <Text style={[tipo.caption, { color: c.textSecondary, textAlign: 'center' }]}>{actual.enabled ? 'Reversible: se puede reactivar. Los registros no cambian.' : 'Vuelve a ofrecerse al registrar.'}</Text>
                </View>
              ) : null}
            </>
          ) : null}

          {pest === 'REGISTROS' && actual ? (
            <View testID="ajter-uso" style={{ gap: espacio.xs }}>
              <Text style={[tipo.footnote, { color: c.textSecondary, fontWeight: '600' }]}>Uso en Gapto</Text>
              <Text testID="ajter-uso-texto" style={[tipo.body, { color: c.textPrimary }]}>
                {actual.usos ? `${actual.usos} ${actual.usos === 1 ? 'registro' : 'registros'}${actual.ultimo_uso ? ` · último ${diaMesIso(actual.ultimo_uso)}` : ''}` : 'Sin registros'}
              </Text>
              {pendiente && pendiente.tercero_id === actual.id && hayPendiente(pendiente) && p.onPendienteCon ? (
                <Pressable testID="ajter-pendiente" accessibilityRole="link" onPress={() => p.onPendienteCon?.({ terceroId: actual.id, nombre: actual.nombre })}
                  style={{ minHeight: TACTIL_MIN, justifyContent: 'center' }}>
                  <Text style={[tipo.body, { color: c.accentText }]}>{`Pendiente con ${actual.nombre} ›`}</Text>
                  <Text testID="ajter-pendiente-texto" style={[tipo.footnote, { color: c.textSecondary }]}>
                    {`Te debe ${textoSaldo(conTotalesCompensables(pendiente).te_debe)} · Le debes ${textoSaldo(conTotalesCompensables(pendiente).le_debes)}`}
                  </Text>
                  <FianzasNoCompensables filas={fianzasDe(pendiente)} testID="ajter-fianzas" compacto />
                </Pressable>
              ) : null}
              {p.onVerRegistros ? (
                <Pressable testID="ajter-ver-registros" accessibilityRole="link" onPress={() => p.onVerRegistros?.({ id: actual.id, nombre: actual.nombre })}
                  style={{ minHeight: TACTIL_MIN, justifyContent: 'center' }}>
                  <Text style={[tipo.body, { color: c.accentText }]}>Ver sus registros ›</Text>
                </Pressable>
              ) : null}
            </View>
          ) : null}

          {pest === 'CATEGORIAS' && actual ? (
            <View testID="ajter-habituales" style={{ gap: espacio.s }}>
              <Text accessibilityRole="header" style={[tipo.footnote, { color: c.textSecondary, fontWeight: '600' }]}>Categorías habituales</Text>
              {afinidades.fase === 'CARGANDO' ? <EstadoDato estado="CARGANDO" /> : null}
              {afinidades.fase === 'ERROR' ? (
                <Pressable testID="ajter-habituales-error" accessibilityRole="button" onPress={() => void cargarAfinidades(actual.id)} style={{ minHeight: TACTIL_MIN }}>
                  <EstadoDato estado="ERROR_CARGA" detalle="Tocar para reintentar" />
                </Pressable>
              ) : null}
              {afinidades.fase === 'OK' ? (
                <>
                  {afinidades.d.guardadas.length > 0 ? (
                    <Tarjeta>
                      {afinidades.d.guardadas.map((g, i) => (
                        <View key={g.id} testID={`habitual-${g.categoria_id}`} style={[ef.filaTarjeta, {
                          borderBottomWidth: i === afinidades.d.guardadas.length - 1 ? 0 : 1, borderBottomColor: c.separator }]}>
                          <View style={{ flex: 1, minWidth: 0 }}>
                            <Text numberOfLines={1} style={[tipo.body, { color: g.disponible ? c.textPrimary : c.textSecondary }]}>{g.nombre}</Text>
                            <Text numberOfLines={1} style={[tipo.caption, { color: c.textSecondary }]}>{g.ruta}</Text>
                          </View>
                          {g.disponible ? (
                            <Pressable testID={`habitual-quitar-${g.categoria_id}`} accessibilityRole="button" accessibilityLabel={`Quitar ${g.nombre}`}
                              onPress={() => setQuitar({ id: g.id, nombre: g.nombre })} style={ef.accionFila}>
                              <Text style={[tipo.subheadline, { color: c.criticalText }]}>Quitar</Text>
                            </Pressable>
                          ) : (
                            <View style={ef.accionFila}>
                              <Text testID={`habitual-no-disponible-${g.categoria_id}`} style={[tipo.caption, { color: c.warningText }]}>No disponible</Text>
                            </View>
                          )}
                        </View>
                      ))}
                    </Tarjeta>
                  ) : null}
                  <Pressable testID="ajter-anadir-categoria" accessibilityRole="button" onPress={() => void abrirAnadir()} style={{ minHeight: TACTIL_MIN, justifyContent: 'center' }}>
                    <Text style={[tipo.body, { color: c.accentText }]}>+ Añadir categoría</Text>
                  </Pressable>
                  {afinidades.d.segun_historial.length > 0 ? (
                    <View testID="ajter-historial" style={{ gap: espacio.xs }}>
                      <Text style={[tipo.footnote, { color: c.textSecondary, fontWeight: '600' }]}>Según tu historial</Text>
                      <Tarjeta>
                      {afinidades.d.segun_historial.map((h, i) => (
                        <View key={h.categoria_id} testID={`historial-${h.categoria_id}`} style={[ef.filaTarjeta, {
                          borderBottomWidth: i === afinidades.d.segun_historial.length - 1 ? 0 : 1, borderBottomColor: c.separator }]}>
                          <View style={{ flex: 1, minWidth: 0 }}>
                            <Text style={[tipo.body, { color: c.textPrimary }]}>{h.nombre}</Text>
                            <Text style={[tipo.caption, { color: c.textSecondary }]}>
                              {`${h.usos} de tus ${afinidades.d.total_registros} ${afinidades.d.tipo === 'INGRESO' ? 'ingresos' : 'gastos'} en ${actual.nombre}`}
                            </Text>
                          </View>
                          <Pressable testID={`historial-guardar-${h.categoria_id}`} accessibilityRole="button" accessibilityLabel={`Guardar ${h.nombre}`}
                            onPress={() => void guardarAfinidad(h.categoria_id)} style={ef.accionFila}>
                            <Text style={[tipo.subheadline, { color: c.accentText }]}>Guardar</Text>
                          </Pressable>
                        </View>
                      ))}
                      </Tarjeta>
                    </View>
                  ) : null}
                  <Text style={[tipo.caption, { color: c.textSecondary }]}>{TEXTO_HABITUALES(actual.nombre)}</Text>
                </>
              ) : null}
            </View>
          ) : null}

          {pest === 'CLASIFICACIONES' && actual ? (
            <View testID="ajter-clasif" style={{ gap: espacio.s }}>
              <Text accessibilityRole="header" style={[tipo.footnote, { color: c.textSecondary, fontWeight: '600' }]}>Clasificaciones</Text>
              {clasif.ficha.fase === 'CARGANDO' ? <EstadoDato estado="CARGANDO" testID="ajter-clasif-cargando" /> : null}
              {clasif.ficha.fase === 'ERROR' ? (
                <Pressable testID="ajter-clasif-error" accessibilityRole="button" onPress={() => void clasif.recargar()} style={{ minHeight: TACTIL_MIN }}>
                  <EstadoDato estado="ERROR_CARGA" detalle="Tocar para reintentar" />
                </Pressable>
              ) : null}
              {clasif.aviso && !hojaClasif ? <Caja testID="ajter-clasif-aviso" aviso={clasif.aviso} /> : null}
              {clasif.ficha.fase === 'OK' ? (
                <>
                  <EtiquetasClasificacion clasificaciones={clasif.ficha.f.clasificaciones} arbol={arbolClasif} optimista={clasif.optimista} onTocar={(id) => void clasif.hacerPrincipal(id)} />
                  {clasif.ficha.f.clasificaciones.length === 0 ? <Text testID="ajter-clasif-vacia" style={[tipo.footnote, { color: c.textSecondary }]}>Sin clasificaciones todavía.</Text> : null}
                  {clasif.ficha.f.clasificaciones.length > 1 ? <Text testID="ajter-clasif-ayuda" style={[tipo.caption, { color: c.textSecondary }]}>Toca otra etiqueta para hacerla principal ★.</Text> : null}
                  <Pressable testID="ajter-anadir-clasificacion" accessibilityRole="button" onPress={() => { clasif.limpiarAviso(); setHojaClasif(true); }} style={{ minHeight: TACTIL_MIN, justifyContent: 'center' }}>
                    <Text style={[tipo.body, { color: c.accentText }]}>+ Añadir clasificación</Text>
                  </Pressable>
                  <Text testID="ajter-clasif-nota" style={[tipo.footnote, { color: c.textSecondary }]}>{TEXTO_ETIQUETAS_FIJAS}</Text>
                </>
              ) : null}
            </View>
          ) : null}
        </ScrollView>
        {mostrarPieGuardar(pest, !!candidatos) ? (
          <PieFijo testID="ajter-pie" testIDBoton="ajter-guardar" titulo={ocupado ? 'Guardando…' : 'Guardar'} cargando={ocupado} deshabilitado={!nombre}
            ayuda={nombre ? undefined : 'Falta: nombre'} onPress={() => void guardar()} />
        ) : null}
        {quitar && actual ? (
          <Hoja titulo={`¿Quitar ${quitar.nombre} de ${actual.nombre}?`} testID="ajter-quitar" onCerrar={() => setQuitar(null)}>
            <Text style={[tipo.subheadline, { color: c.textPrimary }]}>{TEXTO_QUITAR(actual.nombre)}</Text>
            <BotonCritico testID="ajter-quitar-confirmar" titulo="Quitar"
              onPress={() => { const id = quitar.id; setQuitar(null); void escribirAfinidad(() => p.cliente.retirarAfinidad(id)); }} />
          </Hoja>
        ) : null}
        {anadir && actual ? (
          <SelectorCategorias
            titulo="Añadir categoría"
            modo="AJUSTES"
            carga={arbol}
            esVisible={(n) => n.enabled}
            esSeleccionable={(n) => n.enabled && !(afinidades.fase === 'OK' && afinidades.d.guardadas.some((g) => g.categoria_id === n.id))}
            motivo={(n) => (afinidades.fase === 'OK' && afinidades.d.guardadas.some((g) => g.categoria_id === n.id) ? 'Ya es habitual' : n.enabled ? null : 'Desactivada')}
            seleccionadaId={null}
            onElegir={(n) => { setAnadir(false); void guardarAfinidad(n.id); }}
            onCerrar={() => setAnadir(false)}
            buscar
          />
        ) : null}
        {hojaClasif && actual && clasif.ficha.fase === 'OK' ? (
          <HojaClasificarTercero
            nombreTercero={actual.nombre}
            lista={clasif.lista}
            asignadas={clasif.ficha.f.clasificaciones.map((x) => x.clasificacion_id)}
            aviso={clasif.aviso}
            ocupado={clasif.escribiendo}
            textoBoton="Añadir"
            onGuardar={(ids) => void clasif.anadir(ids).then((ok) => { if (ok) setHojaClasif(false); })}
            onCerrar={() => { setHojaClasif(false); clasif.limpiarAviso(); }}
          />
        ) : null}
      </View>
    );
  }

  // ---------------------------------------------------------------- lista (S01)
  return (
    <View testID="pantalla-terceros" style={{ flex: 1, backgroundColor: c.background }} {...propsZonaSwipe}>
      <CabeceraNavegacion
        titulo="Terceros"
        atras={{ etiqueta: 'Ajustes', onPress: p.onAtras }}
        testIDAtras="ajter-atras"
        derecha={
          <Pressable testID="ajter-nuevo" accessibilityRole="button" accessibilityLabel="Nuevo tercero" hitSlop={8} onPress={abrirNuevo} style={ef.mas}>
            <Ionicons name="add" size={24} color={c.accentText} />
          </Pressable>
        }
      />
      <ScrollView {...propsScrollSwipe} contentContainerStyle={[ef.cuerpo, { paddingBottom: inset.bottom + espacio.xxl }]} keyboardShouldPersistTaps="handled">
        <Segmentado<Filtro>
          testIDBase="ajter-filtro"
          etiquetaGrupo="Mostrar"
          opciones={[
            { valor: 'TODOS', etiqueta: 'Todos' },
            { valor: 'ACTIVOS', etiqueta: 'Activos' },
            { valor: 'INACTIVOS', etiqueta: 'Inactivos' },
          ]}
          valor={filtro}
          onCambiar={setFiltro}
        />
        <FilaLista testID="ajter-clasificaciones" titulo="Clasificaciones" detalle={recuento.tipo === 'NUMERO' ? `Tu forma de agrupar personas y empresas · ${textoCuantas(recuento.n)}` : 'Tu forma de agrupar personas y empresas'} onPress={() => setVista({ v: 'CLASIFICACIONES' })} enTarjeta />
        <CampoTexto testID="ajter-buscar" etiqueta="Filtrar por nombre" marcador="Filtrar por nombre" valor={texto} onCambiar={setTexto} />
        {carga.fase === 'CARGANDO' ? <EstadoDato testID="ajter-cargando" estado="CARGANDO" /> : null}
        {carga.fase === 'ERROR' ? (
          <Pressable testID="ajter-error" accessibilityRole="button" onPress={() => void cargar()} style={{ minHeight: TACTIL_MIN }}>
            <EstadoDato estado="ERROR_CARGA" detalle="Tocar para reintentar" />
          </Pressable>
        ) : null}
        {carga.fase === 'OK' && lista.length === 0 ? (
          <Text testID="ajter-vacio" style={[tipo.footnote, { color: c.textSecondary }]}>{TEXTO_VACIO}</Text>
        ) : null}
        {visibles.length > 0 ? (
          <View testID="ajter-lista" style={{ gap: espacio.s }}>
            {visibles.filter((t) => !rapida.oculta(t.id)).map((t, i) => (
              <FilaLista key={t.id} testID={`ajter-fila-${t.id}`} titulo={t.nombre} apagada={!t.enabled} ultima={i === visibles.length - 1}
                detalle={[t.naturaleza ? detalleTercero({ naturaleza: t.naturaleza }) : null, t.enabled ? null : 'Inactivo'].filter(Boolean).join(' · ')}
                onPress={() => abrirEditar(t)} enTarjeta alternativa={ladoDesactivar(t)} />
            ))}
          </View>
        ) : null}
      </ScrollView>
      {rapida.avisos}
    </View>
  );
}
