// ============================================================
// GAPTO MOBILE 2027
// Fichero: App.tsx
// Ruta: mobile/App.tsx
// Descripción: Raíz del cliente. Navegación mínima propia de VS-01 (decisión de ejecución: sin librería de navegación hasta F11-00): cinco destinos persistentes montados (conservan su contexto al cambiar de pestaña) y una tarea inmersiva CREATE superpuesta que oculta la barra inferior (F09 BLOQUE A). Tras un registro confirmado, Inicio vuelve a leer del backend (sin optimistic update).
// v0.2.0 (F05-01 S6-WIRE+UI (este mandato); D-UI-03, F09 §12.91.1/§12.97.4): el destino MAS deja de ser territorio pendiente: Más → Ajustes (10 secciones; solo Categorías operativa) → Categorías. Las listas conservan la barra inferior; las tareas inmersivas de Ajustes (alta CREATE-M y selectores) la ocultan, igual que la tarea de registro. «Atrás» vuelve al nivel anterior real; la pila de Más conserva su contexto al cambiar de pestaña. Los otros tres territorios siguen pendientes.
// v0.3.0 (F05-02 B3, A1; D-B3-01): Ajustes › «Preferencias financieras» abre Ajustes › Preferencias (PreferenciasAjustesScreen) en la pila de Más, como Categorías; sus formularios y el selector de categoría son tareas inmersivas (ocultan la barra inferior).
// v0.4.0 (F05-03/F05-04 J2 §2.5): Ajustes › Terceros, Contextos y Plantillas en la pila de Más, como Preferencias; sus formularios y selectores son tareas inmersivas.
// v0.5.0 (F05-03/F05-04 J2+J3 §2.1–§2.4): «Registrar» de Inicio abre la hoja de tipos (sin preselección); Gasto e Ingreso abren el registro con ese tipo, «Entre cuentas» la pantalla de transferencia. Un acceso de Inicio abre el registro del tipo de su plantilla con la plantilla aplicada. El cambio de tipo antes del primer envío que cruza a/desde «Entre cuentas» cambia de pantalla conservando importe y fecha (y su aviso T02). «Editar» / «Añadir acceso» llevan a Ajustes › Plantillas.
// v0.6.0 (F05-05 K3 §2.5/§2.6; F05 §49.4 A7/A8, D-SRCH-06/12): «Día a día» deja de ser territorio pendiente: monta la Actividad v0 (ActividadScreen) de forma PERSISTENTE, como Más (conserva periodo, filtros y scroll al cambiar de pestaña); sus hojas son inmersivas (el velo cubre la barra inferior). Tras un registro confirmado la Actividad vuelve a leer. Ajustes › Terceros › «Ver sus registros» abre en la pila de Más la Actividad filtrada por el tercero con todo el historial («‹ <tercero>» vuelve a la ficha). Mes y Patrimonio siguen pendientes.
// v0.7.0 (F05-06 M4 §3; F09 §12.105 CAP): Ajustes › «Cuentas» (capacidades de cuenta, entrada provisional junto a Preferencias financieras) en la pila de Más; su hoja de confirmación es inmersiva (oculta la barra inferior).
// v0.8.0 (F05-06 M2-B §B1; lámina DEV, D-DEV-01/06): «Registrar devolución» del detalle de un gasto en la Actividad abre la tarea inmersiva de devolución (DevolucionScreen) sobre la compra; al terminar, Día a día y Inicio vuelven a leer y «Ver la devolución» / «Ver la compra» abren ese detalle en Día a día (ida y vuelta). La Actividad recibe `nuevoId` para «Registrar abono».
// v0.9.0 (F05-06 M3 §B1; lámina REP v0.2): «Repartir» u «Otra persona» en el registro de un gasto abren el gasto compartido (GastoCompartidoScreen) ENCIMA del registro, que sigue montado y conserva lo común («Cambiar» vuelve a él). «Pendiente con <persona>» (PendienteConScreen) se abre desde el éxito del gasto compartido, el detalle de un gasto en la Actividad y la ficha del tercero; «Corregir reparto» (CorregirRepartoScreen), desde el detalle. Todas son tareas inmersivas (ocultan la barra inferior); al terminar con cambios, Día a día e Inicio vuelven a leer.
// v0.10.0 (F05-06 M5 §B1; láminas PREV v0.2 y HOME-01 v0.4): la campana y «Ver todos ›» de Inicio abren «Pendientes» (PendientesScreen) y una fila de Inicio o de la lista abre el detalle de la previsión (PrevisionDetalleScreen), que contiene sus salidas («Registrar pago/cobro», «Ya lo registré», «No hubo este mes»); el swipe «Abrir el formulario completo» abre el detalle directamente en el registro con el importe escrito. Son tareas superpuestas (ocultan la barra inferior); al terminar con cambios, Inicio, «Pendientes» y Día a día vuelven a leer.
// v0.11.0 (F05-06 M1; lámina EDIT-HECHO v0.1): «Corregir» desde «Más» del detalle de un hecho en Día a día abre la tarea inmersiva CorregirHechoScreen; al terminar con cambios, Día a día e Inicio vuelven a leer y el detalle se reabre (rastro visible). «Anular por duplicado» vive en la propia Actividad.
// v0.12.0 (F05-07 G1, F05-D050 §64.1): «Registrar» y los accesos de plantilla de Inicio abren el ensayo G1 (`dev/g1`, solo `__DEV__`) y el cliente usa `g1Fetch(fetch)`, que fuera de `__DEV__` es el `fetch` sin envolver; sin cambios de navegación.
// v0.13.0 (F05-D051 paso 9.1 · G1 v2): instrumentación por paso, solo `__DEV__`: `trazaG1` (= `g1Traza` en desarrollo, `undefined` en producción) llega por prop al registro y a la transferencia; hitos `hoja_tipos` y `tipo:<TIPO>` aquí, y teclado y AppState con `g1Suscribir` (sin suscripción fuera de `__DEV__`). Sin cambios de navegación ni de comportamiento.
// v0.14.0 (F05-D052 paso 2 · C-03, §66.A.8): «Pendiente con…» recibe además el `entidad_id` del derecho elegido en el detalle del gasto y lo abre directamente.
// v0.15.0 (F05-D056 paso 2, COLA-AR v1.0, F05 §70.A.4): la raíz monta el aviso GLOBAL de la cola de acciones rápidas financieras (`AvisosCola global`), encima de cualquier pantalla o tarea: «Cobrando… · Deshacer» con el tiempo restante sigue visible al navegar. Sin cambios de navegación ni de los recorridos de registro.
// v0.16.0 (F06 Lote 12 · B1 Propiedad, N1; láminas F06-01 v0.9 A1–A3, D1–D3 y v0.1 C1–C2, D3–D4): «Patrimonio» deja de ser territorio pendiente: monta Patrimonio › Propiedades (PropiedadesScreen) de forma PERSISTENTE desde la primera visita, como Más (conserva el nivel al cambiar de pestaña); sus tareas (alta, nuevo reparto, valoración, edición) son inmersivas y ocultan la barra inferior. El cliente de propiedades (`api/propiedades`) va aparte de `ClienteApi` y llega por prop opcional (por defecto, el de `configApi`). «Mes» sigue pendiente.
// v0.17.0 (F06 T1 UX-1 · M-03 y M-09): la barra inferior pasa por `accionBarra`: «Más» estando en «Más» vuelve al menú, o pregunta «¿Descartar cambios?» (Descartar / Seguir editando) si un formulario de la pila de «Más» publica cambios sin guardar (Q-UX-06); cambiar de pestaña conserva la pila. El registro recibe `onPendienteCon`: «Pendiente con X» se abre ENCIMA del formulario, que sigue montado.
// v0.18.0 (F06 LOTE30 punto 1 b, observación de Moisés en ENV-DEV e1d2386; N3 de cliente): Patrimonio › Propiedades avisa con `onCambios` cuando guarda hechos (compra, gasto de la compra, obras y gastos) y la raíz sube `refresco`: Día a día (Actividad, montada de forma persistente) e Inicio vuelven a leer y la reforma aparece sin cambiar de periodo. Nada más cambia.
// v0.19.0 (F06 T4 · token BETA_LOCAL, mandato 4f0e40af… §2.1–§2.3; dictamen AJ-TOK-01/02/06): la app por defecto lee primero la credencial del llavero (`proveedorCredencial.iniciar()`) y solo monta `Raiz` con la credencial CONECTADA; en cualquier otro estado muestra «Conectar con tu PC». Un 401 en uso o «Desconectar este iPhone» (Ajustes, `onDesconectar`, opcional en `Raiz`) vuelven a esa pantalla; el cliente y la cola de la app no cambian (misma instancia al reconectar: lo pendiente se conserva con su intención). `Raiz` y su uso en las pruebas no cambian.
// v0.20.0 (F06-04a M3 (mandato 0e9c3045…, contrato v0.4 cc3e8185…)): la app asocia a su cliente los de rentas y contratos (`asociarRentas`), que usan la cola (`COBRO_RENTA`) y las pantallas; lo que se ve de rentas depende de la sonda de §9.7. «Pendientes» recibe `onPendienteCon` para «Le debes a … ›» (B3c). `Raiz` no cambia para las pruebas existentes (sin recursos asociados, sin rentas).
// v0.21.0 (F06-04a M3 noche 07→08 (mandato f65023a8…, contrato v0.4.1 a82d4fd7…, decisión 07l)): capa de rentas de la raíz (`RentasFlujo`): la abre el gesto de una fila de renta de Inicio cuando no cobra directamente (B3b/B5) y «Completar la renta» de A11 en el registro de ingresos (A1). «Crear el contrato» de A11 cierra el registro y lleva a Patrimonio. Sin rentas asociadas o con el flag apagado nada de esto aparece.
// Versión: 0.21.0
// Versión: 0.19.0
// v0.20.0 (F06 T6 · Apariencia, lámina SET-APA v0.2; rama t6-apariencia, sin integrar): Ajustes › Apariencia y personalización (menú y subpantallas Tema, Acento y Tamaño de texto) en la pila de Más; el proveedor de tema aplica las preferencias guardadas en el dispositivo.
// Versión: 0.20.0
// Versión: 0.22.0 (F06 0912D · integ-tren-b, mandato 190381b7…): integra el historial de M3 y el de t6-apariencia; sin otro cambio que la unión.
// Versión: 0.23.0 (F06 TU-F06 B7 · UXF C1 · P11; contrato C1 v0.9 §19.1 punto 2, §20.1 R34-u; mandato C1 v1.1): `AppConCredencial` da a `Raiz` la época de la autenticación (`autenticacion()`: contador de cambios de estado del proveedor de la credencial, null fuera de CONECTADA) y `Raiz` la pasa al detalle de la previsión, cuya sesión de pago de una cuota se invalida si cambia. `Raiz` sin la prop (pruebas existentes) no cambia. Nada más cambia.
// Versión: 0.23.0 (F06 TU-F06 S-AUD-1 fase 2 · B6; decisión 13p-4): Patrimonio › Propiedades recibe `onIrActividad` («Ver en Actividad» de la compra confirmada o indeterminada): cambia a Día a día. Nada más cambia.
// Versión: 0.24.0 (ENSAYO SAUD1 F5 · AJ-C25-21; regla P7): une la 0.23.0 de B7 (UXF C1 · P11) y la 0.23.0 de B6 (S-AUD-1 fase 2, decisión 13p-4); sin otro cambio que la unión.
// Versión: 0.25.0 (F06 C1-A1 bloque B · F06-18; decisión 17i, base apilada sobre KO-SWIPE): ruta del detalle canónico desde el cuadro de la hipoteca: `onAbrirCuota` abre PrevisionDetalleScreen (etiqueta de retorno «Hipoteca») y al cerrarlo sube `retornoCuota`, que hace releer la hipoteca (G-ID-RETORNO).
// Versión: 0.26.0 (F06-19 · 1217i A2; integración INTEG: sobre 0.25.0 de C1-A1): A2 «Saldar» oculto: `SaldarScreen` solo se monta con `rutaSaldarMontable()` (`SALDAR_EXPUESTO = false`); `abrirSaldar` ignora la apertura con el flag apagado (F-02/F-03). Sin llamadas a /saldar.
// Versión: 0.28.0 (F06 1221 UI-1221B T2 · decisión 17bl): la pantalla Ajustes › Cuentas (`pantallaMas === 'CUENTAS'`) recibe `altaCuentas`: «+ Nueva cuenta» y la ficha de cuenta con pestañas (Datos · Podrá · Historial). Es el ÚNICO sitio que la pasa (la lista del formulario de registro y Patrimonio no); prop opcional `cuentasAlta` de `Raiz` para las pruebas (por defecto, el cliente de `configApi`).
// Versión: 0.27.0 (F06 1221 CLI · decisiones 17aa y 17w, regla 17ao): Patrimonio recibe `onSaldar={abrirSaldar}` para «Liquidar» desde la ficha de contraparte; con `SALDAR_EXPUESTO = false` ni se ofrece ni abre nada (`abrirSaldar` ignora la apertura). Sin otro cambio.
// Versión: 0.27.0 (F06 B3-UI diseño tras S-PROX, rama b3-ui-pat-diseno; decisión 14t-1; integración PAT v2, decisión 17af): la pestaña Patrimonio abre el Resumen de
//   patrimonio (lo decide PropiedadesScreen 0.11.0). SOLO aditivo aquí: prop opcional `pat` (cliente de las vistas patrimoniales,
//   para las pruebas de la raíz), que se pasa a Patrimonio.
// Versión: 0.28.0 (F06 1219 T-B4INV-01 [F06-26, F06-27]; contrato B5 v0.4 §2.4): entrada SOLO de desarrollo (`__DEV__`) del inventario de solo lectura del almacén (`dev/InventarioAlmacenDev`): botón «INV» y panel con contadores y booleanos; en producción no se monta. Nada más cambia.
// ============================================================

import * as Crypto from 'expo-crypto';
import { StatusBar } from 'expo-status-bar';
import React, { useCallback, useEffect, useMemo, useRef, useState, useSyncExternalStore } from 'react';
import { AppState, Keyboard, StyleSheet, View } from 'react-native';
import { SafeAreaProvider } from 'react-native-safe-area-context';

import { ClienteApi, crearCliente } from './src/api/cliente';
import type { ClientePat } from './src/api/patrimonio_pat';
import { ClientePropiedades, crearClientePropiedades } from './src/api/propiedades';
import { crearClienteContratos } from './src/api/contratos';
import { ClienteCuentas, crearClienteCuentas } from './src/api/cuentas';
import { crearClienteRentas } from './src/api/rentas';
import { asociarRentas, rentasAsociadas } from './src/state/rentasApp';
import { RentasFlujo, type DestinoRenta } from './src/screens/RentasScreens';
import { configApi, proveedorCredencial } from './src/api/config';
import type { ProveedorCredencial } from './src/api/credencial';
import { ConectarScreen } from './src/screens/ConectarScreen';
import { g1Abrir, g1Fetch, g1Suscribir, g1Traza } from './src/dev/g1';
import { InventarioAlmacenDev } from './src/dev/InventarioAlmacenDev';
import { BarraInferior, Destino } from './src/components/BarraInferior';
import { accionBarra, HojaDescartarCambios } from './src/components/CambiosSinGuardar';
import { AvisosCola, colaDe } from './src/components/ColaAccionRapida';
import { HojaTipos } from './src/components/HojaTipos';
import type { TipoRegistro } from './src/domain/registro';
import type { BaseCompartido } from './src/domain/reparto';
import { CategoriasAjustesScreen } from './src/screens/CategoriasAjustesScreen';
import { ContextosAjustesScreen } from './src/screens/ContextosAjustesScreen';
import { CuentasCapacidadesScreen } from './src/screens/CuentasCapacidadesScreen';
import { PlantillasAjustesScreen } from './src/screens/PlantillasAjustesScreen';
import { TercerosAjustesScreen } from './src/screens/TercerosAjustesScreen';
import { PreferenciasAjustesScreen } from './src/screens/PreferenciasAjustesScreen';
import { HomeScreen } from './src/screens/HomeScreen';
import { AjustesScreen, MasScreen } from './src/screens/MasScreen';
import { AparienciaOpcionScreen, AparienciaScreen } from './src/screens/AparienciaScreen';
import { ActividadScreen } from './src/screens/ActividadScreen';
import { CorregirHechoScreen } from './src/screens/CorregirHechoScreen';
import { CorregirRepartoScreen } from './src/screens/CorregirRepartoScreen';
import { DevolucionScreen } from './src/screens/DevolucionScreen';
import { GastoCompartidoScreen } from './src/screens/GastoCompartidoScreen';
import { PendienteConScreen } from './src/screens/PendienteConScreen';
import { crearClienteSaldar } from './src/api/saldar';
import { rutaSaldarMontable } from './src/domain/saldar';
import { SaldarScreen } from './src/screens/SaldarScreen';
import { PendientesScreen } from './src/screens/PendientesScreen';
import { PropiedadesScreen } from './src/screens/PropiedadesScreen';
import { PrevisionDetalleScreen } from './src/screens/PrevisionDetalleScreen';
import { RegistroGastoScreen } from './src/screens/RegistroGastoScreen';
import { TerritorioPendiente } from './src/screens/TerritorioPendiente';
import { TransferenciaScreen } from './src/screens/TransferenciaScreen';
import { ProveedorTema, useTema } from './src/theme/tema';

const TITULOS: Record<Exclude<Destino, 'INICIO' | 'MAS' | 'DIA' | 'PATRIMONIO'>, string> = { MES: 'Mes' };

type PantallaMas = 'MAS' | 'AJUSTES' | 'CATEGORIAS' | 'PREFERENCIAS' | 'TERCEROS' | 'CONTEXTOS' | 'PLANTILLAS' | 'CUENTAS' | 'REGISTROS_TERCERO' | 'APARIENCIA' | 'APARIENCIA_TEMA' | 'APARIENCIA_ACENTO' | 'APARIENCIA_TAMANO';

/** Tarea inmersiva de registro (F05-04): tipo, plantilla del acceso y lo conservado de otro tipo. */
type TareaRegistro = {
  tipo: TipoRegistro;
  plantilla?: { id: string; nombre: string } | null;
  inicial?: { importeTexto: string; fechaHecho: string; aviso: string | null } | null;
  clave: number;
};

export function Raiz(p: {
  cliente: ClienteApi;
  nuevoId: () => string;
  ahora: () => Date;
  propiedades?: ClientePropiedades;
  /** B3-UI: cliente de las vistas patrimoniales (por prop en tests; por defecto, el de `configApi` dentro de Patrimonio). */
  pat?: ClientePat;
  /** 17bl: cliente de cuentas del alta y la ficha de Ajustes › Cuentas (por prop en tests; por defecto, el de `configApi`). */
  cuentasAlta?: ClienteCuentas;
  onDesconectar?: () => void;
  /** UXF C1 §19.1 punto 2: época de la autenticación vigente (la da `AppConCredencial`). */
  autenticacion?: () => string | null;
}) {
  const { c, esquema } = useTema();
  /** B1: cliente de propiedades (por prop en tests; por defecto, el de `configApi`). */
  const propiedades = useMemo(() => p.propiedades ?? crearClientePropiedades(configApi, g1Fetch(fetch)), [p.propiedades]);
  /** Patrimonio se monta en la primera visita y después se conserva (como Más). */
  const [patrimonioVisto, setPatrimonioVisto] = useState(false);
  const [inmersivaPat, setInmersivaPat] = useState(false);

  /** G1 v2 (F05-D051 9.1): traza por paso solo en desarrollo; en producción, `undefined` (las pantallas no trazan nada). */
  const trazaG1 = __DEV__ ? g1Traza : undefined;
  const [destino, setDestino] = useState<Destino>('INICIO');
  useEffect(() => {
    if (destino === 'PATRIMONIO') setPatrimonioVisto(true);
  }, [destino]);
  const [tarea, setTarea] = useState<TareaRegistro | null>(null);
  const [hojaTipos, setHojaTipos] = useState(false);
  const [refresco, setRefresco] = useState(0);
  const [pantallaMas, setPantallaMas] = useState<PantallaMas>('MAS');
  const [inmersivaMas, setInmersivaMas] = useState(false);
  /** UX-1 M-03 (Q-UX-06): un formulario de la pila de «Más» con cambios sin guardar y la hoja «¿Descartar cambios?». */
  const [cambiosMas, setCambiosMas] = useState(false);
  const [descartarMas, setDescartarMas] = useState(false);
  const pulsarBarra = (d: Destino) => {
    const a = accionBarra(d, destino, pantallaMas === 'MAS', cambiosMas);
    if (a.tipo === 'IR') return setDestino(a.destino);
    if (a.tipo === 'MENU_MAS') return setPantallaMas('MAS');
    setDescartarMas(true);
  };
  const [inmersivaDia, setInmersivaDia] = useState(false);
  /** C4: tercero cuyos registros se ven desde Ajustes › Terceros. */
  const [registrosDe, setRegistrosDe] = useState<{ id: string; nombre: string } | null>(null);
  /** F05-06 M2: tarea de devolución sobre una compra y detalle que abrir en Día a día al volver. */
  const [devolucionDe, setDevolucionDe] = useState<{ origenId: string; clave: number } | null>(null);
  const [abrirEnDia, setAbrirEnDia] = useState<{ id: string; clave: number } | null>(null);
  const registrarDevolucion = useCallback((origenId: string) => setDevolucionDe({ origenId, clave: Date.now() }), []);
  /** F05-06 M3: gasto compartido encima del registro; «Pendiente con» y «Corregir reparto». */
  const [compartido, setCompartido] = useState<{ base: BaseCompartido; inicial: { repartir: boolean; otraPersona: boolean }; clave: number } | null>(null);
  const [pendienteDe, setPendienteDe] = useState<{ terceroId: string; nombre: string; entidadId?: string; clave: number } | null>(null);
  const [corregirDe, setCorregirDe] = useState<{ hechoId: string; clave: number } | null>(null);
  // F06-19 (1217i A2): A2 «Saldar» OCULTO. Sin `SALDAR_EXPUESTO` no hay boton, no se monta la ruta y no se crea la intencion de abrirla (F-02/F-03).
  const clienteSaldar = useMemo(() => crearClienteSaldar(configApi, g1Fetch(fetch)), []);
  const [saldarDe, setSaldarDe] = useState<{ terceroId: string; nombre: string; clave: number } | null>(null);
  const abrirSaldar = useCallback((t: { terceroId: string; nombre: string }) => { if (rutaSaldarMontable()) setSaldarDe({ ...t, clave: Date.now() }); }, []);
  const abrirPendiente = useCallback((t: { terceroId: string; nombre: string; entidadId?: string }) => setPendienteDe({ ...t, clave: Date.now() }), []);
  const abrirCorregir = useCallback((hechoId: string) => setCorregirDe({ hechoId, clave: Date.now() }), []);
  /** F05-06 M1: «Corregir» un registro (OP-21P / OP-21T). */
  const [corregirHecho, setCorregirHecho] = useState<{ hechoId: string; titulo: string; clave: number } | null>(null);
  const abrirCorregirHecho = useCallback((hechoId: string, titulo: string) => setCorregirHecho({ hechoId, titulo, clave: Date.now() }), []);
  /** F05-06 M5: lista «Pendientes» y detalle de una previsión (con su registro, «Ya lo registré» y omitir). */
  const [pendientes, setPendientes] = useState(false);
  const [prevision, setPrevision] = useState<{ id: string; abrirRegistro: { importe: string | null } | null; desde: string; clave: number } | null>(null);
  /** F06-04a M3 (D-M3-08): pantallas de rentas abiertas desde Inicio (gesto) o desde A11 (registro de ingresos). */
  const [rentaApp, setRentaApp] = useState<{ contratoId: string; inicial: DestinoRenta; clave: number } | null>(null);
  const abrirRenta = useCallback((contratoId: string, inicial: DestinoRenta) => setRentaApp({ contratoId, inicial, clave: Date.now() }), []);
  const recRentas = rentasAsociadas(p.cliente);
  /** 17bl: alta y ficha de cuenta con pestañas; solo se le pasa a Ajustes › Cuentas. */
  const altaCuentas = useMemo(
    () => ({ cuentas: p.cuentasAlta ?? crearClienteCuentas(configApi, g1Fetch(fetch)), contratos: recRentas?.contratos ?? crearClienteContratos(configApi, g1Fetch(fetch)), nuevoId: p.nuevoId, ahora: p.ahora }),
    [p.cuentasAlta, recRentas?.contratos, p.nuevoId, p.ahora],
  );
  const [retornoCuota, setRetornoCuota] = useState(0);
  const abrirPrevision = useCallback((id: string, desde: string, abrirRegistro: { importe: string | null } | null = null) =>
    setPrevision({ id, abrirRegistro, desde, clave: Date.now() }), []);

  const cerrarTarea = useCallback((registrado: boolean) => {
    setTarea(null);
    setDestino('INICIO'); // Atrás vuelve al origen real (Home)
    if (registrado) setRefresco((n) => n + 1);
  }, []);

  return (
    <View style={[s.raiz, { backgroundColor: c.background }]}>
      <StatusBar style={esquema === 'dark' ? 'light' : 'dark'} />
      <View style={s.raiz}>
        <View style={[s.raiz, destino !== 'INICIO' && s.oculto]}>
          <HomeScreen
            cliente={p.cliente}
            ahora={p.ahora}
            refresco={refresco}
            onRegistrar={() => {
              g1Abrir('inicio:registrar');
              trazaG1?.('hoja_tipos');
              setHojaTipos(true);
            }}
            onAcceso={(pl) => {
              g1Abrir('inicio:plantilla');
              setTarea({ tipo: pl.tipo ?? 'GASTO', plantilla: { id: pl.id, nombre: pl.nombre }, clave: Date.now() });
            }}
            onEditarAccesos={() => {
              setPantallaMas('PLANTILLAS');
              setDestino('MAS');
            }}
            nuevoId={p.nuevoId}
            onPendientes={() => setPendientes(true)}
            onPrevision={(f) => abrirPrevision(f.id, 'Inicio')}
            onFormularioCompleto={(f, importe) => abrirPrevision(f.id, 'Inicio', { importe })}
            onRenta={recRentas ? abrirRenta : undefined}
          />
        </View>
        {/* Día a día: Actividad v0 montada de forma persistente (conserva periodo, filtros y scroll). */}
        <View style={[s.raiz, destino !== 'DIA' && s.oculto]}>
          <ActividadScreen cliente={p.cliente} ahora={p.ahora} refresco={refresco} onRegistrar={() => setHojaTipos(true)} onInmersiva={setInmersivaDia}
            onRegistrarDevolucion={registrarDevolucion} nuevoId={p.nuevoId} abrir={abrirEnDia} onCorregirReparto={abrirCorregir} onPendienteCon={abrirPendiente} onCorregirHecho={abrirCorregirHecho} />
        </View>
        {(Object.keys(TITULOS) as (keyof typeof TITULOS)[]).map((d) =>
          destino === d ? <TerritorioPendiente key={d} titulo={TITULOS[d]} /> : null,
        )}
        {/* Patrimonio › Propiedades (B1): pila propia, montada desde la primera visita. */}
        {patrimonioVisto ? (
          <View style={[s.raiz, destino !== 'PATRIMONIO' && s.oculto]}>
            <PropiedadesScreen cliente={p.cliente} propiedades={propiedades} nuevoId={p.nuevoId} ahora={p.ahora} onInmersiva={setInmersivaPat}
              onCambios={() => setRefresco((n) => n + 1)} onIrActividad={() => setDestino('DIA')} pat={p.pat} onSaldar={abrirSaldar}
              onAbrirCuota={(id) => abrirPrevision(id, 'Hipoteca')} retornoCuota={retornoCuota} />
          </View>
        ) : null}
        {/* Más: pila propia montada (conserva el nivel al cambiar de pestaña). */}
        <View style={[s.raiz, destino !== 'MAS' && s.oculto]}>
          {pantallaMas === 'MAS' ? <MasScreen onAjustes={() => setPantallaMas('AJUSTES')} /> : null}
          {pantallaMas === 'AJUSTES' ? (
            <AjustesScreen
              onAtras={() => setPantallaMas('MAS')}
              onCategorias={() => setPantallaMas('CATEGORIAS')}
              onPreferencias={() => setPantallaMas('PREFERENCIAS')}
              onTerceros={() => setPantallaMas('TERCEROS')}
              onContextos={() => setPantallaMas('CONTEXTOS')}
              onPlantillas={() => setPantallaMas('PLANTILLAS')}
              onCuentas={() => setPantallaMas('CUENTAS')}
              onApariencia={() => setPantallaMas('APARIENCIA')}
              onDesconectar={p.onDesconectar}
            />
          ) : null}
          {pantallaMas === 'APARIENCIA' ? (
            <AparienciaScreen onAtras={() => setPantallaMas('AJUSTES')} onAbrir={(que) => setPantallaMas(`APARIENCIA_${que}`)} />
          ) : null}
          {pantallaMas === 'APARIENCIA_TEMA' || pantallaMas === 'APARIENCIA_ACENTO' || pantallaMas === 'APARIENCIA_TAMANO' ? (
            <AparienciaOpcionScreen que={pantallaMas === 'APARIENCIA_TEMA' ? 'TEMA' : pantallaMas === 'APARIENCIA_ACENTO' ? 'ACENTO' : 'TAMANO'} onAtras={() => setPantallaMas('APARIENCIA')} />
          ) : null}
          {pantallaMas === 'CATEGORIAS' ? (
            <CategoriasAjustesScreen
              cliente={p.cliente}
              nuevoId={p.nuevoId}
              onCambiosSinGuardar={setCambiosMas}
              onAtras={() => setPantallaMas('AJUSTES')}
              onInmersiva={setInmersivaMas}
            />
          ) : null}
          {pantallaMas === 'TERCEROS' ? (
            <TercerosAjustesScreen
              cliente={p.cliente}
              nuevoId={p.nuevoId}
              onCambiosSinGuardar={setCambiosMas}
              ahora={p.ahora}
              onAtras={() => setPantallaMas('AJUSTES')}
              onInmersiva={setInmersivaMas}
              volverA={registrosDe?.id ?? null}
              onPendienteCon={abrirPendiente}
              onVerRegistros={(t) => {
                setRegistrosDe(t);
                setPantallaMas('REGISTROS_TERCERO');
              }}
            />
          ) : null}
          {pantallaMas === 'REGISTROS_TERCERO' && registrosDe ? (
            <ActividadScreen
              cliente={p.cliente}
              ahora={p.ahora}
              refresco={refresco}
              onInmersiva={setInmersivaMas}
              onRegistrarDevolucion={registrarDevolucion}
              nuevoId={p.nuevoId}
              tercero={{
                ...registrosDe,
                onAtras: () => setPantallaMas('TERCEROS'),
                onLimpiar: () => {
                  setPantallaMas('TERCEROS');
                  setDestino('DIA');
                },
              }}
            />
          ) : null}
          {pantallaMas === 'CONTEXTOS' ? (
            <ContextosAjustesScreen cliente={p.cliente} nuevoId={p.nuevoId} onAtras={() => setPantallaMas('AJUSTES')} onInmersiva={setInmersivaMas} onCambiosSinGuardar={setCambiosMas} />
          ) : null}
          {pantallaMas === 'PLANTILLAS' ? (
            <PlantillasAjustesScreen
              cliente={p.cliente}
              nuevoId={p.nuevoId}
              onCambiosSinGuardar={setCambiosMas}
              ahora={p.ahora}
              onAtras={() => setPantallaMas('AJUSTES')}
              onInmersiva={setInmersivaMas}
            />
          ) : null}
          {pantallaMas === 'CUENTAS' ? (
            <CuentasCapacidadesScreen cliente={p.cliente} etiquetaAtras="Ajustes" onAtras={() => setPantallaMas('AJUSTES')} onInmersiva={setInmersivaMas} altaCuentas={altaCuentas} />
          ) : null}
          {pantallaMas === 'PREFERENCIAS' ? (
            <PreferenciasAjustesScreen
              cliente={p.cliente}
              nuevoId={p.nuevoId}
              onCambiosSinGuardar={setCambiosMas}
              ahora={p.ahora}
              onAtras={() => setPantallaMas('AJUSTES')}
              onInmersiva={setInmersivaMas}
            />
          ) : null}
        </View>
        {tarea && tarea.tipo !== 'TRANSFERENCIA' ? (
          <View style={[StyleSheet.absoluteFill, { backgroundColor: c.background }]}>
            <RegistroGastoScreen
              key={tarea.clave}
              cliente={p.cliente}
              nuevoId={p.nuevoId}
              ahora={p.ahora}
              onCerrar={cerrarTarea}
              tipo={tarea.tipo}
              plantilla={tarea.plantilla ?? null}
              inicial={tarea.inicial ?? null}
              onCambiarTipo={(t, conservar) => setTarea({ tipo: t, inicial: conservar, clave: tarea.clave + 1 })}
              traza={trazaG1}
              onGastoCompartido={(base, inicial) => setCompartido({ base, inicial, clave: Date.now() })}
              onPendienteCon={abrirPendiente}
              onCrearContrato={() => { setTarea(null); setDestino('PATRIMONIO'); }}
              onCompletarRenta={(contratoId) => { setTarea(null); abrirRenta(contratoId, { t: 'A1' }); }}
            />
          </View>
        ) : null}
        {tarea && compartido ? (
          <View style={[StyleSheet.absoluteFill, { backgroundColor: c.background }]}>
            <GastoCompartidoScreen
              key={compartido.clave}
              cliente={p.cliente}
              nuevoId={p.nuevoId}
              base={compartido.base}
              inicial={compartido.inicial}
              onVolver={() => setCompartido(null)}
              onCerrar={(registrado, ver) => {
                setCompartido(null);
                if (registrado || !ver) cerrarTarea(registrado);
                if (ver) abrirPendiente(ver);
              }}
            />
          </View>
        ) : null}
        {tarea && tarea.tipo === 'TRANSFERENCIA' ? (
          <View style={[StyleSheet.absoluteFill, { backgroundColor: c.background }]}>
            <TransferenciaScreen
              key={tarea.clave}
              cliente={p.cliente}
              nuevoId={p.nuevoId}
              ahora={p.ahora}
              onCerrar={cerrarTarea}
              inicial={tarea.inicial ?? null}
              onCambiarTipo={(t, conservar) => setTarea({ tipo: t, inicial: conservar, clave: tarea.clave + 1 })}
              traza={trazaG1}
            />
          </View>
        ) : null}
        {devolucionDe ? (
          <View style={[StyleSheet.absoluteFill, { backgroundColor: c.background }]}>
            <DevolucionScreen
              key={devolucionDe.clave}
              cliente={p.cliente}
              nuevoId={p.nuevoId}
              ahora={p.ahora}
              origenId={devolucionDe.origenId}
              onCerrar={(registrado, ver) => {
                setDevolucionDe(null);
                if (registrado) setRefresco((n) => n + 1);
                if (ver) {
                  setDestino('DIA');
                  setAbrirEnDia({ id: ver, clave: Date.now() });
                }
              }}
            />
          </View>
        ) : null}
        {corregirDe ? (
          <View style={[StyleSheet.absoluteFill, { backgroundColor: c.background }]}>
            <CorregirRepartoScreen
              key={corregirDe.clave}
              cliente={p.cliente}
              hechoId={corregirDe.hechoId}
              onCerrar={(cambios) => {
                const id = corregirDe.hechoId;
                setCorregirDe(null);
                if (cambios) {
                  setRefresco((n) => n + 1);
                  setAbrirEnDia({ id, clave: Date.now() });
                }
              }}
            />
          </View>
        ) : null}
        {corregirHecho ? (
          <View style={[StyleSheet.absoluteFill, { backgroundColor: c.background }]}>
            <CorregirHechoScreen
              key={corregirHecho.clave}
              cliente={p.cliente}
              nuevoId={p.nuevoId}
              ahora={p.ahora}
              hechoId={corregirHecho.hechoId}
              titulo={corregirHecho.titulo}
              onCerrar={(cambios) => {
                const id = corregirHecho.hechoId;
                setCorregirHecho(null);
                if (cambios) {
                  setRefresco((n) => n + 1);
                  setAbrirEnDia({ id, clave: Date.now() });
                }
              }}
            />
          </View>
        ) : null}
        {pendienteDe ? (
          <View style={[StyleSheet.absoluteFill, { backgroundColor: c.background }]}>
            <PendienteConScreen
              key={pendienteDe.clave}
              cliente={p.cliente}
              nuevoId={p.nuevoId}
              ahora={p.ahora}
              terceroId={pendienteDe.terceroId}
              nombre={pendienteDe.nombre}
              entidadId={pendienteDe.entidadId ?? null}
              saldar={clienteSaldar}
              onSaldar={() => abrirSaldar({ terceroId: pendienteDe.terceroId, nombre: pendienteDe.nombre })}
              onCerrar={(cambios) => {
                setPendienteDe(null);
                if (cambios) setRefresco((n) => n + 1);
              }}
              onVerHecho={(id) => {
                setPendienteDe(null);
                setDestino('DIA');
                setAbrirEnDia({ id, clave: Date.now() });
              }}
            />
          </View>
        ) : null}
        {saldarDe && rutaSaldarMontable() ? (
          <View style={[StyleSheet.absoluteFill, { backgroundColor: c.background }]}>
            <SaldarScreen
              key={saldarDe.clave}
              cliente={p.cliente}
              saldar={clienteSaldar}
              nuevoId={p.nuevoId}
              ahora={p.ahora}
              terceroId={saldarDe.terceroId}
              nombre={saldarDe.nombre}
              onCerrar={(cambios) => {
                setSaldarDe(null);
                if (cambios) setRefresco((n) => n + 1);
              }}
            />
          </View>
        ) : null}
        {pendientes ? (
          <View style={[StyleSheet.absoluteFill, { backgroundColor: c.background }]}>
            <PendientesScreen
              cliente={p.cliente}
              nuevoId={p.nuevoId}
              ahora={p.ahora}
              refresco={refresco}
              onAtras={() => setPendientes(false)}
              onDetalle={(f) => abrirPrevision(f.id, 'Pendientes')}
              onFormularioCompleto={(f, importe) => abrirPrevision(f.id, 'Pendientes', { importe })}
              onCambios={() => setRefresco((n) => n + 1)}
              onPendienteCon={(t) => { setPendientes(false); abrirPendiente(t); }}
            />
          </View>
        ) : null}
        {prevision ? (
          <View style={[StyleSheet.absoluteFill, { backgroundColor: c.background }]}>
            <PrevisionDetalleScreen
              key={prevision.clave}
              cliente={p.cliente}
              nuevoId={p.nuevoId}
              ahora={p.ahora}
              previsionId={prevision.id}
              abrirRegistro={prevision.abrirRegistro}
              etiquetaAtras={prevision.desde}
              autenticacion={p.autenticacion}
              onCerrar={(cambios) => {
                const desdeHipoteca = prevision.desde === 'Hipoteca';
                setPrevision(null);
                if (cambios) setRefresco((n) => n + 1);
                if (desdeHipoteca) setRetornoCuota((n) => n + 1);
              }}
            />
          </View>
        ) : null}
        {rentaApp && recRentas ? (
          <View style={[StyleSheet.absoluteFill, { backgroundColor: c.background }]}>
            <RentasFlujo key={rentaApp.clave} cliente={p.cliente} rentas={recRentas.rentas} contratos={recRentas.contratos} contratoId={rentaApp.contratoId}
              inicial={rentaApp.inicial} nuevoId={p.nuevoId} ahora={p.ahora} etiquetaOrigen="Inicio" onPendienteCon={abrirPendiente}
              onSalir={(cambios) => { setRentaApp(null); if (cambios) setRefresco((n) => n + 1); }} />
          </View>
        ) : null}
        {hojaTipos ? (
          <HojaTipos
            onElegir={(t) => {
              trazaG1?.(`tipo:${t}`);
              setHojaTipos(false);
              setTarea({ tipo: t, clave: Date.now() });
            }}
            onCancelar={() => setHojaTipos(false)}
          />
        ) : null}
        {descartarMas ? (
          <HojaDescartarCambios
            onDescartar={() => {
              setDescartarMas(false);
              setCambiosMas(false);
              setPantallaMas('MAS');
            }}
            onSeguir={() => setDescartarMas(false)}
          />
        ) : null}
        {/* COLA-AR: aviso global de las acciones rápidas financieras, encima de todo (§70.A.4). */}
        <AvisosCola cola={colaDe(p.cliente)} global />
        {/* T-B4INV-01: inventario de SOLO LECTURA del almacén, solo en desarrollo; en producción no se monta. */}
        {__DEV__ ? <InventarioAlmacenDev /> : null}
      </View>
      {tarea === null && devolucionDe === null && pendienteDe === null && corregirDe === null && corregirHecho === null && !pendientes && prevision === null && rentaApp === null && !hojaTipos && !(destino === 'MAS' && inmersivaMas) && !(destino === 'DIA' && inmersivaDia) && !(destino === 'PATRIMONIO' && inmersivaPat) ? <BarraInferior actual={destino} onCambiar={pulsarBarra} /> : null}
    </View>
  );
}

// Funciones estables (identidad fija): evitan relecturas en bucle por dependencias de efectos.
const nuevoIdSeguro = () => Crypto.randomUUID();
const ahoraDispositivo = () => new Date();

/** Estado de la credencial como estado de React (token BETA_LOCAL). */
export function useEstadoCredencial(proveedor: ProveedorCredencial) {
  return useSyncExternalStore(
    (f) => proveedor.suscribir(f),
    () => proveedor.estado(),
  );
}

/** Puerta de la credencial: «Conectar con tu PC» hasta CONECTADA; después, la app. */
export function AppConCredencial(p: {
  proveedor: ProveedorCredencial;
  cliente: ClienteApi;
  nuevoId: () => string;
  ahora: () => Date;
  /** Solo pruebas: contenido en lugar de `Raiz` con la credencial CONECTADA. */
  contenido?: (onDesconectar: () => void) => React.ReactNode;
}) {
  const estado = useEstadoCredencial(p.proveedor);
  /** UXF C1: cada cambio de estado de la credencial es una autenticación nueva (la sesión de pago de una cuota no la cruza). */
  const epoca = useRef(0);
  useEffect(() => p.proveedor.suscribir(() => {
    epoca.current += 1;
  }), [p.proveedor]);
  const autenticacion = useCallback(() => (p.proveedor.estado().tipo === 'CONECTADA' ? `CONECTADA#${epoca.current}` : null), [p.proveedor]);
  useEffect(() => {
    void p.proveedor.iniciar();
  }, [p.proveedor]);
  const desconectar = useCallback(() => void p.proveedor.desconectar(), [p.proveedor]);
  if (estado.tipo !== 'CONECTADA') {
    return (
      <ConectarScreen
        estado={estado}
        onConectar={(codigo) => void p.proveedor.conectar(codigo)}
        onReintentar={() => void p.proveedor.reintentar()}
        onDesconectar={desconectar}
      />
    );
  }
  if (p.contenido) return <>{p.contenido(desconectar)}</>;
  return <Raiz cliente={p.cliente} nuevoId={p.nuevoId} ahora={p.ahora} onDesconectar={desconectar} autenticacion={autenticacion} />;
}

export default function App() {
  const cliente = useMemo(() => {
    const cl = crearCliente(configApi, g1Fetch(fetch));
    // F06-04a M3: rentas y contratos del mismo servidor; lo visible depende de la sonda (§9.7).
    asociarRentas(cl, { rentas: crearClienteRentas(configApi, g1Fetch(fetch)), contratos: crearClienteContratos(configApi, g1Fetch(fetch)) });
    return cl;
  }, []);
  // G1 v2: teclado y AppState como hitos del ensayo abierto; fuera de `__DEV__` no se suscribe a nada.
  useEffect(() => g1Suscribir({ Keyboard, AppState }), []);
  return (
    <SafeAreaProvider>
      <ProveedorTema>
        <AppConCredencial proveedor={proveedorCredencial} cliente={cliente} nuevoId={nuevoIdSeguro} ahora={ahoraDispositivo} />
      </ProveedorTema>
    </SafeAreaProvider>
  );
}

const s = StyleSheet.create({
  raiz: { flex: 1 },
  oculto: { display: 'none' },
});
