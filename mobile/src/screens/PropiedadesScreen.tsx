// =====================================================// GAPTO MOBILE 2027
// Fichero: PropiedadesScreen.tsx
// Ruta: mobile/src/screens/PropiedadesScreen.tsx
// Descripción: Territorio Patrimonio › Propiedades (F06-01 B1; láminas F06-01 v0.9 y v0.1, entradas PAT-02 «+» y PAT-03). Punto de entrada mínimo de B1: lista de propiedades (GET /v1/propiedades) con «+» (alta, A1–A3) y su ficha (D1/D2), y desde la ficha Titularidad (C1, C2), Revisar valor (D3), Histórico de valoraciones (B2) y Editar datos (D3, D4 de la v0.1). Pila propia montada de forma persistente, como Más: «Atrás» vuelve al nivel anterior real; las tareas (alta, nuevo reparto, valoración, edición) son inmersivas y ocultan la barra inferior. Tras una escritura la ficha muestra la vista que devuelve el servidor (sin optimistic update) y la lista se relee. El resto de Patrimonio (PAT-01, cuentas, inversiones) sigue fuera de este bloque.
// Versión: 0.1.0 (F06 Lote 12 · B1 Propiedad, N1)
// Versión: 0.2.0 (F06 T1-F06 B2 N1): la ficha lee también L-COSTE (cliente de patrimonio, por prop opcional; por defecto el de `configApi`) y abre las tareas inmersivas de B2: «Registrar la compra» (CompraScreen, B1–B6) y «Añadir un gasto de la compra» (GastoCompraScreen, C-COMPRA-03). Al cerrar con cambios, la ficha muestra la vista del servidor y relee el coste. Nada más cambia en B1.
// Versión: 0.3.0 (F06 T1-F06 B3 N1): SOLO aditivo: tarea inmersiva «Obras y gastos» (GastosPropiedadScreen de B3, con su cliente `patrimonioB3` por prop opcional; por defecto el de `configApi`). Al cerrar con cambios se relee el coste. Nada más cambia en B1 ni B2.
// Versión: 0.5.0 (F06 T2-F06 · B1-R (L-01/L-01b)): SOLO aditivo: tarea inmersiva «Corregir desde cuándo» (PropiedadInicioScreen, C-PROP-03bis) desde la ficha; al cerrar con cambios, la ficha muestra la vista del servidor. El alta recibe `ahora` para la cota «Desde» ≤ hoy (L-01b).
// Versión: 0.4.0 (F06 LOTE30 punto 1, observaciones de Moisés en ENV-DEV e1d2386; N3 de cliente): a) tras el alta la ficha no leía L-COSTE (el coste quedaba sin cargar, o era el de la propiedad abierta antes) y «Registrar la compra» no aparecía; ahora el alta relee el coste de la propiedad creada y A3 abre la compra de B2 directamente. b) Día a día (Actividad) e Inicio solo releían tras un registro de la hoja: la compra, el gasto de la compra y las obras y gastos guardados aquí no se veían hasta cambiar de periodo; ahora se avisa con `onCambios` (la raíz sube `refresco`). Nada más cambia.
// Versión: 0.6.0 (F06 T3-F06 bloque 2 F06-01H, paso 10): SOLO aditivo: la ficha lee también L-HIP (`cliente.hipotecaDePropiedad`, opcional; sin ella o sin hipoteca no hay fila) junto con el coste, y la fila «Hipoteca» abre el cuadro (HipotecaCuadroScreen) como tarea inmersiva. La propuesta del reparto de los intereses de una cuota se lee con `titularidadEnFecha` de la propiedad en el vencimiento (provisional: L-HIP no expone la titularidad del préstamo; el servidor rechaza una propuesta distinta con ATRIBUCION_PROPUESTA_DESFASADA). Al cerrar con cambios se releen la ficha, el coste y Día a día. Nada más cambia.
// Versión: 0.7.0 (F06 T3-F06 Bloque 3 F06-02/03, paso 5 cliente): SOLO aditivo: tarea inmersiva «Contratos» (ContratosFlujo de F06-02/03: lista, detalle, asistente de 5 pasos sin renta, servicios y ficha de tercero) desde la fila «Contratos» de la ficha, con su cliente `contratos` por prop opcional (por defecto, el de `configApi`). Nada más cambia.
// Versión: 0.8.0 (F06 T6 · Retoques 2 R14, «Mejoras» punto 14): las propiedades elegibles del asistente de contratos llevan su `tipo_propiedad` (ya presente en la fila de la lista), para deshabilitar «Habitación» fuera de una vivienda. Sin lectura nueva.
// Versión: 0.8.1 (ADENDA_13 C; AJ-SET-APA-04): `tipo`/`importe`/`escalarTexto` se leen con useEscala() (escala del proveedor, no global); migración mecánica, sin cambio de tamaños.
// Versión: 0.9.0 (F06 TU-F06 S-AUD-1 fase 2 · B6; decisión 13p-4): SOLO aditivo: prop opcional `onIrActividad`; «Ver en Actividad» de la compra (C-COMPRA-01 confirmada o indeterminada) cierra la tarea, avisa de cambios y lleva a Día a día. Nada más cambia.
// Versión: 0.9.1 (F06 TU-F06 S-AUD-1 fase 2 · B6; decisión 13q-2): «Ver en Actividad» también desde el gasto de la compra (C-COMPRA-03). Nada más cambia.
// Versión: 0.9.2 (F06 C1-A1 bloque B · F06-18; decisión 17i, base apilada sobre KO-SWIPE): SOLO aditivo: props opcionales `onAbrirCuota` y `retornoCuota`, pasadas a HipotecaCuadroScreen. Nada más cambia.
// Versión: 0.10.0 (F06 TU-F06 B3-UI, rama b3-ui-pat-reanclaje sobre c38a3ff; era 0.9.0 en b3-ui-pat, renumerada porque B6 ya usa 0.9.0/0.9.1; unión sin cambio de contenido; mandato de auditoría y B3-UI v1.0, PARTE 2; decisión 13g): SOLO aditivo: fila «Resumen de patrimonio» encima de la lista, que abre la pila de vistas patrimoniales y Mis deudas (PatrimonioFlujo, A–E de la lámina PAT v0.18) con su cliente `pat` por prop opcional (por defecto, el de `configApi`). Las acciones de «Más» de la vivienda (E14) abren aquí la ficha de gestión y, ya cargada, la tarea o el nivel pedido (editar, valor, titularidad, contratos, hipoteca, historial). Nada más cambia.
// Versión: 0.10.1 (F06 1217r2 INTEG2): integra 0.9.2 (C1-A1) con 0.10.0 (B3-UI); sin cambio de código.
// Versión: 0.11.0 (F06 B3-UI diseño tras S-PROX, rama b3-ui-pat-diseno; mandato 8fd100dc…, decisión 14t-1/14t-2; integración PAT v2 sobre main, decisión 17af): D1 la pestaña abre
//   el Resumen de patrimonio (`inicio` = 'PAT' por defecto). D2 «Mis viviendas» sustituye a la lista: el alta («+ Nueva propiedad»)
//   está en su cabecera, las propiedades sin fila en el análisis salen en «Otras propiedades», y la ficha de vivienda es la única
//   ficha: su pestaña Más muestra los datos y TODAS las acciones de la antigua ficha (CuerpoGestionPropiedad, mismos testID).
//   R15: la pila de PatrimonioFlujo vive aquí (`pilaPat`), así que las tareas y los niveles de gestión (titularidad, historial)
//   vuelven a la misma ficha, en la pestaña Más. La lista y la ficha antiguas quedan RETIRADAS: no se alcanzan desde la app y
//   su código se conserva (modo `inicio` = 'LISTA', solo para las pruebas de las tareas que ya existían). Sin lecturas nuevas.
// Versión: 0.12.0 (F06 1220 PROP · decisión 17bf; lámina 17be v0.1 bloque PROPIEDAD): «Editar datos», «Titularidad», «Revisar valor», «Histórico de valoraciones» y «Contratos» abren UNA ficha con pestañas Datos · Titularidad · Valor · Contratos (PropiedadEditarScreen, tarea inmersiva `FICHA` con su pestaña inicial) en lugar de cinco pantallas; cada guardado de la ficha devuelve la vista nueva del servidor (`onActualizada`: ficha, lista y coste se releen sin cerrarla). Los niveles TITULARIDAD e HISTORICO y las tareas EDITAR, REPARTO y VALOR sueltas ya no se alcanzan desde la app (sus pantallas se conservan). Sin lecturas nuevas.
// Versión: 0.13.0 (F06 1221 CLI · decisiones 17aa y 17w, regla 17ao): SOLO aditivo: pasa a PatrimonioFlujo el cliente de cuentas (`cuentas`, por prop opcional; por defecto el de `configApi`), los movimientos de una cuenta (`patrimonioB3.movimientosCuenta`), `onSaldar` (A2 «Saldar», oculto tras SALDAR_EXPUESTO) y `onInmersiva` para la ficha de cuenta. Nada más cambia.
// ============================================================

import { Ionicons } from '@expo/vector-icons';
import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { Pressable, ScrollView, Text, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import type { ClienteApi } from '../api/cliente';
import { ClienteContratos, crearClienteContratos } from '../api/contratos';
import { ClienteCuentas, crearClienteCuentas } from '../api/cuentas';
import type { Hipoteca } from '../api/hipoteca';
import { configApi } from '../api/config';
import { ClientePatrimonio, Coste, crearClientePatrimonio } from '../api/patrimonio';
import { ClientePatrimonioB3, crearClientePatrimonioB3 } from '../api/patrimonio_b3';
import { ClientePat, crearClientePat } from '../api/patrimonio_pat';
import type { ClientePropiedades, FilaPropiedad, VistaPropiedad } from '../api/propiedades';
import { EstadoDato } from '../components/Basicos';
import { estilosFormulario as ef, FilaLista, Tarjeta } from '../components/Formulario';
import { formatearEur } from '../domain/importe';
import { etiquetaTipo, MODOS_TITULARIDAD } from '../domain/propiedad';
import { useEscala, useTema } from '../theme/tema';
import { espacio, TACTIL_MIN } from '../theme/tokens';
import { CompraScreen, GastoCompraScreen } from './CompraScreen';
import { GastosPropiedadScreen } from './GastoPropiedadScreen';
import { HipotecaCuadroScreen } from './HipotecaCuadroScreen';
import { ContratosFlujo } from './ContratosScreen';
import { PropiedadAltaScreen } from './PropiedadAltaScreen';
import { PropiedadEditarScreen } from './PropiedadEditarScreen';
import { CuerpoGestionPropiedad, PropiedadFichaScreen } from './PropiedadFichaScreen';
import { PropiedadInicioScreen } from './PropiedadInicioScreen';
import { CambioTitularidadScreen, PropiedadTitularidadScreen } from './PropiedadTitularidadScreen';
import { HistoricoValoracionesScreen, ValoracionFormScreen } from './PropiedadValorScreen';
import { AccionGestion, NivelPat, PatrimonioFlujo } from './PatrimonioScreens';

type Lista = { fase: 'CARGANDO' } | { fase: 'ERROR' } | { fase: 'OK'; filas: FilaPropiedad[] };
type Ficha = { fase: 'CARGANDO'; id: string } | { fase: 'ERROR'; id: string } | { fase: 'OK'; vista: VistaPropiedad };
type Nivel = 'LISTA' | 'FICHA' | 'TITULARIDAD' | 'HISTORICO' | 'PAT';
type PestanaFicha = import('../domain/fichaPropiedad').PestanaPropiedad;
type Tarea = { t: 'ALTA' } | { t: 'FICHA'; pestana: PestanaFicha } | { t: 'EDITAR' } | { t: 'REPARTO' } | { t: 'VALOR' } | { t: 'COMPRA' } | { t: 'GASTO_COMPRA' } | { t: 'GASTOS' } | { t: 'INICIO' } | { t: 'HIPOTECA' } | { t: 'CONTRATOS' };

/** Detalle de la fila de la lista: «Vivienda · Compartida · 245.000,00 €». */
export function detalleFila(f: FilaPropiedad): string {
  const modo = MODOS_TITULARIDAD.find((m) => m.valor === f.modo_titularidad)?.titulo ?? '';
  return [etiquetaTipo(f.tipo_propiedad), modo === 'Aún no lo sé' ? 'Titularidad sin indicar' : modo, f.valor_estimado ? formatearEur(f.valor_estimado.valor_total) : 'Valor no disponible'].join(' · ');
}

export function PropiedadesScreen(p: {
  cliente: ClienteApi;
  propiedades: ClientePropiedades;
  nuevoId: () => string;
  ahora: () => Date;
  onInmersiva: (x: boolean) => void;
  /** C1-A1 B: abre el detalle canónico de la cuota desde el cuadro de la hipoteca (ruta del App). */
  onAbrirCuota?: (previsionId: string) => void;
  /** C1-A1 B: contador de retorno del detalle de la cuota. */
  retornoCuota?: number;
  /** B2: cliente de compra y coste (por prop en tests; por defecto, el de `configApi`). */
  patrimonio?: ClientePatrimonio;
  /** B3: cliente de obras y gastos (por prop en tests; por defecto, el de `configApi`). */
  patrimonioB3?: ClientePatrimonioB3;
  /** F06-02/03: cliente de contratos, servicios y terceros (por prop en tests; por defecto, el de `configApi`). */
  contratos?: ClienteContratos;
  /** Se guardó un hecho desde Patrimonio (compra, gasto de la compra, obras y gastos): Día a día e Inicio vuelven a leer. */
  onCambios?: () => void;
  /** 13p-4: «Ver en Actividad» desde la compra confirmada o indeterminada. */
  onIrActividad?: () => void;
  /** B3-UI: cliente de las vistas patrimoniales y Mis deudas (por prop en tests; por defecto, el de `configApi`). */
  pat?: ClientePat;
  /** 17w: cliente de la ficha de cuenta y la edición de nombre y banco (por prop en tests; por defecto, el de `configApi`). */
  cuentas?: ClienteCuentas;
  /** 17aa: abre A2 «Saldar» con el tercero (App lo cablea; con `SALDAR_EXPUESTO` apagado no se ofrece). */
  onSaldar?: (t: { terceroId: string; nombre: string }) => void;
  /** D1: 'PAT' (por defecto) abre el Resumen de patrimonio. 'LISTA' es el modo RETIRADO (lista y ficha antiguas), solo para pruebas. */
  inicio?: 'PAT' | 'LISTA';
}) {
  const raiz: 'PAT' | 'LISTA' = p.inicio === 'LISTA' ? 'LISTA' : 'PAT';
  const { tipo } = useEscala();
  const { c } = useTema();
  const inset = useSafeAreaInsets();
  const [lista, setLista] = useState<Lista>({ fase: 'CARGANDO' });
  const [nivel, setNivel] = useState<Nivel>(raiz);
  /** R15: la pila de Patrimonio vive en el contenedor y sobrevive a las tareas y niveles de gestión. */
  const [pilaPat, setPilaPat] = useState<NivelPat[]>([{ n: 'RESUMEN' }]);
  const arribaPat = pilaPat[pilaPat.length - 1];
  const fichaPatId = raiz === 'PAT' && arribaPat.n === 'FICHA' ? arribaPat.id : null;
  const [ficha, setFicha] = useState<Ficha | null>(null);
  const [tarea, setTarea] = useState<Tarea | null>(null);
  const patrimonio = useMemo(() => p.patrimonio ?? crearClientePatrimonio(configApi), [p.patrimonio]);
  const patrimonioB3 = useMemo(() => p.patrimonioB3 ?? crearClientePatrimonioB3(configApi), [p.patrimonioB3]);
  const contratos = useMemo(() => p.contratos ?? crearClienteContratos(configApi), [p.contratos]);
  const pat = useMemo(() => p.pat ?? crearClientePat(configApi), [p.pat]);
  const cuentasCli = useMemo(() => p.cuentas ?? crearClienteCuentas(configApi), [p.cuentas]);
  /** E14: acción pedida desde «Más» de la vivienda; se aplica cuando la ficha de gestión ya está cargada. */
  const [accionPendiente, setAccionPendiente] = useState<AccionGestion | null>(null);
  const [coste, setCoste] = useState<Coste | null | undefined>(undefined);
  /** F06-01H: L-HIP de la propiedad abierta (null: sin hipoteca, sin lectura o sin la llamada opcional). */
  const [hipoteca, setHipoteca] = useState<Hipoteca | null>(null);
  const cargarHipoteca = useCallback(
    async (id: string) => {
      setHipoteca(null);
      if (!p.cliente.hipotecaDePropiedad) return;
      const r = await p.cliente.hipotecaDePropiedad(id);
      setHipoteca(r.tipo === 'OK' ? r.datos.hipoteca : null);
    },
    [p.cliente],
  );
  const cargarCoste = useCallback(
    async (id: string) => {
      setCoste(undefined);
      void cargarHipoteca(id);
      const r = await patrimonio.leerCoste(id);
      setCoste(r.tipo === 'OK' ? r.datos.coste : null);
    },
    [patrimonio, cargarHipoteca],
  );

  const cargarLista = useCallback(
    async (silencioso = false) => {
      if (!silencioso) setLista({ fase: 'CARGANDO' });
      const r = await p.propiedades.listarPropiedades();
      if (r.tipo === 'OK') setLista({ fase: 'OK', filas: r.datos.propiedades });
      else if (!silencioso) setLista({ fase: 'ERROR' });
    },
    [p.propiedades],
  );
  const cargarFicha = useCallback(
    async (id: string) => {
      setFicha({ fase: 'CARGANDO', id });
      const r = await p.propiedades.leerPropiedad(id);
      setFicha(r.tipo === 'OK' ? { fase: 'OK', vista: r.datos.propiedad } : { fase: 'ERROR', id });
      void cargarCoste(id);
    },
    [p.propiedades, cargarCoste],
  );
  useEffect(() => {
    void cargarLista();
  }, [cargarLista]);
  /** D2: al abrir una ficha de vivienda se lee su gestión (L-PROP, L-COSTE y L-HIP), la misma que leía la ficha antigua. */
  useEffect(() => {
    if (fichaPatId && !(ficha && (ficha.fase === 'OK' ? ficha.vista.id : ficha.id) === fichaPatId)) void cargarFicha(fichaPatId);
  }, [fichaPatId]);
  /** R15: antes de una gestión, la ficha queda en la pestaña Más para volver a ella. */
  const enMas = (fn: () => void) => () => {
    setPilaPat((s) => s.map((x, i) => (i === s.length - 1 && x.n === 'FICHA' ? { ...x, pestana: 'MAS' as const } : x)));
    fn();
  };
  /** Vuelta de un nivel de gestión: a Patrimonio (la misma ficha) o, en el modo retirado, a la ficha antigua. */
  const volverDeGestion = () => setNivel(raiz === 'PAT' ? 'PAT' : 'FICHA');
  /** Tras un alta: su ficha (pestaña Más) encima de la pila de Patrimonio. */
  const abrirCreada = (creada: VistaPropiedad) => {
    void cargarLista(true);
    setFicha({ fase: 'OK', vista: creada });
    void cargarCoste(creada.id);
    if (raiz === 'PAT') {
      setPilaPat((s) => [...s, { n: 'FICHA', id: creada.id, nombre: creada.nombre, pestana: 'MAS' }]);
      setNivel('PAT');
    } else setNivel('FICHA');
  };
  useEffect(() => {
    p.onInmersiva(tarea !== null);
  }, [tarea]);
  useEffect(() => () => p.onInmersiva(false), []);

  const abrir = (id: string) => {
    setNivel('FICHA');
    void cargarFicha(id);
  };
  const gestionar = (id: string, accion: AccionGestion) => {
    setAccionPendiente(accion);
    abrir(id);
  };
  useEffect(() => {
    if (!accionPendiente || ficha?.fase !== 'OK') return;
    const a = accionPendiente;
    setAccionPendiente(null);
    if (a === 'EDITAR') setTarea({ t: 'FICHA', pestana: 'DATOS' });
    else if (a === 'VALOR' || a === 'HISTORICO') setTarea({ t: 'FICHA', pestana: 'VALOR' });
    else if (a === 'CONTRATOS') setTarea({ t: 'FICHA', pestana: 'CONTRATOS' });
    else if (a === 'TITULARIDAD') setTarea({ t: 'FICHA', pestana: 'TITULARIDAD' });
    // LO_INVERTIDO y FINANCIACION: la ficha de gestión muestra el coste y la fila «Hipoteca» (si la hay).
  }, [accionPendiente, ficha]);
  /** Cierre de una tarea: con la vista nueva del servidor, la ficha la muestra y la lista se relee. */
  const cerrarTarea = (actualizada: VistaPropiedad | null) => {
    const conHechos = tarea?.t === 'COMPRA' || tarea?.t === 'GASTO_COMPRA';
    setTarea(null);
    if (actualizada) {
      setFicha({ fase: 'OK', vista: actualizada });
      void cargarLista(true);
      void cargarCoste(actualizada.id);
      if (conHechos) p.onCambios?.();
    }
  };
  const recargar = () => {
    setTarea(null);
    if (ficha && ficha.fase === 'OK') void cargarFicha(ficha.vista.id);
  };
  const vista = ficha?.fase === 'OK' ? ficha.vista : null;

  /** D2: la pestaña Más de la ficha de vivienda: datos y todas las acciones de la antigua ficha, que vuelven a esta ficha. */
  const gestionDe = (id: string): React.ReactNode => {
    if (!ficha || (ficha.fase === 'OK' ? ficha.vista.id : ficha.id) !== id || ficha.fase === 'CARGANDO') return <EstadoDato testID="pat-gestion-cargando" estado="CARGANDO" />;
    if (ficha.fase === 'ERROR')
      return (
        <Pressable testID="pat-gestion-error" accessibilityRole="button" onPress={() => void cargarFicha(id)} style={{ minHeight: TACTIL_MIN }}>
          <EstadoDato estado="ERROR_CARGA" detalle="Tocar para reintentar" />
        </Pressable>
      );
    return (
      <CuerpoGestionPropiedad
        vista={ficha.vista}
        rotuloDatos="Datos de la propiedad"
        rotuloAcciones="Gestión"
        onRevisarValor={enMas(() => setTarea({ t: 'FICHA', pestana: 'VALOR' }))}
        onHistorico={enMas(() => setTarea({ t: 'FICHA', pestana: 'VALOR' }))}
        onTitularidad={enMas(() => setTarea({ t: 'FICHA', pestana: 'TITULARIDAD' }))}
        onEditar={enMas(() => setTarea({ t: 'FICHA', pestana: 'DATOS' }))}
        coste={coste}
        onRegistrarCompra={enMas(() => setTarea({ t: 'COMPRA' }))}
        onGastoCompra={enMas(() => setTarea({ t: 'GASTO_COMPRA' }))}
        onGastos={enMas(() => setTarea({ t: 'GASTOS' }))}
        onCorregirInicio={enMas(() => setTarea({ t: 'INICIO' }))}
        hipoteca={hipoteca}
        onHipoteca={enMas(() => setTarea({ t: 'HIPOTECA' }))}
        onContratos={enMas(() => setTarea({ t: 'FICHA', pestana: 'CONTRATOS' }))}
      />
    );
  };

  let tareaVista: React.ReactNode = null;
  if (tarea?.t === 'ALTA') {
    tareaVista = (
      <PropiedadAltaScreen
        cliente={p.cliente}
        propiedades={p.propiedades}
        nuevoId={p.nuevoId}
        ahora={p.ahora}
        onCerrar={(creada) => {
          setTarea(null);
          if (creada) abrirCreada(creada);
        }}
        onRegistrarCompra={(creada) => {
          abrirCreada(creada);
          setTarea({ t: 'COMPRA' });
        }}
      />
    );
  } else if (tarea && vista) {
    if (tarea.t === 'FICHA')
      tareaVista = (
        <PropiedadEditarScreen propiedades={p.propiedades} cliente={p.cliente} vista={vista} nuevoId={p.nuevoId} ahora={p.ahora} pestanaInicial={tarea.pestana}
          onActualizada={(a) => { setFicha({ fase: 'OK', vista: a }); void cargarLista(true); void cargarCoste(a.id); }}
          onCerrar={() => setTarea(null)}
          renderContratos={(salir) => (
            <ContratosFlujo cliente={p.cliente} contratos={contratos} propiedad={vista}
              propiedades={lista.fase === 'OK' ? lista.filas.map((f) => ({ id: f.id, nombre: f.nombre, enabled: f.enabled, tipo_propiedad: f.tipo_propiedad })) : undefined} nuevoId={p.nuevoId} ahora={p.ahora} etiquetaAtras={vista.nombre} onSalir={salir} />
          )} />
      );
    if (tarea.t === 'EDITAR') tareaVista = <PropiedadEditarScreen propiedades={p.propiedades} cliente={p.cliente} vista={vista} nuevoId={p.nuevoId} ahora={p.ahora} onCerrar={cerrarTarea} />;
    if (tarea.t === 'REPARTO')
      tareaVista = <CambioTitularidadScreen cliente={p.cliente} propiedades={p.propiedades} vista={vista} nuevoId={p.nuevoId} onCerrar={cerrarTarea} onRecargar={recargar} />;
    if (tarea.t === 'VALOR')
      tareaVista = (
        <ValoracionFormScreen propiedades={p.propiedades} vista={vista} nuevoId={p.nuevoId} ahora={p.ahora} onCerrar={cerrarTarea} onRecargar={recargar} />
      );
    if (tarea.t === 'COMPRA')
      tareaVista = <CompraScreen cliente={p.cliente} patrimonio={patrimonio} vista={vista} nuevoId={p.nuevoId} ahora={p.ahora} onCerrar={cerrarTarea} onRecargar={recargar}
        onIrActividad={p.onIrActividad ? () => { recargar(); p.onCambios?.(); p.onIrActividad?.(); } : undefined} />;
    if (tarea.t === 'GASTO_COMPRA')
      tareaVista = <GastoCompraScreen cliente={p.cliente} patrimonio={patrimonio} vista={vista} nuevoId={p.nuevoId} ahora={p.ahora} onCerrar={cerrarTarea} onRecargar={recargar}
        onIrActividad={p.onIrActividad ? () => { recargar(); p.onCambios?.(); p.onIrActividad?.(); } : undefined} />;
    if (tarea.t === 'INICIO')
      tareaVista = <PropiedadInicioScreen propiedades={p.propiedades} vista={vista} nuevoId={p.nuevoId} ahora={p.ahora} onCerrar={cerrarTarea} />;
    if (tarea.t === 'GASTOS')
      tareaVista = (
        <GastosPropiedadScreen cliente={p.cliente} patrimonio={patrimonioB3} vista={vista} nuevoId={p.nuevoId} ahora={p.ahora}
          onCerrar={(cambio) => { setTarea(null); if (cambio) { void cargarCoste(vista.id); p.onCambios?.(); } }} />
      );
    if (tarea.t === 'CONTRATOS')
      tareaVista = (
        <ContratosFlujo cliente={p.cliente} contratos={contratos} propiedad={vista}
          propiedades={lista.fase === 'OK' ? lista.filas.map((f) => ({ id: f.id, nombre: f.nombre, enabled: f.enabled, tipo_propiedad: f.tipo_propiedad })) : undefined} nuevoId={p.nuevoId} ahora={p.ahora} etiquetaAtras={vista.nombre} onSalir={() => setTarea(null)} />
      );
    if (tarea.t === 'HIPOTECA')
      tareaVista = (
        <HipotecaCuadroScreen cliente={p.cliente} propiedadId={vista.id} ahora={p.ahora} nuevoId={p.nuevoId}
          leerPropuesta={async (fecha) => { const r = await patrimonio.titularidadEnFecha(vista.id, fecha); return r.tipo === 'OK' ? r.datos.partes : null; }}
          onAbrirCuota={p.onAbrirCuota} retorno={p.retornoCuota}
          onCerrar={(cambio) => { setTarea(null); if (cambio) { void cargarFicha(vista.id); p.onCambios?.(); } }} />
      );
  }
  if (tareaVista) return <View style={{ flex: 1 }}>{tareaVista}</View>;

  if (nivel === 'PAT')
    return (
      <PatrimonioFlujo pat={pat} cliente={p.cliente} contratos={contratos} nuevoId={p.nuevoId} ahora={p.ahora}
        onSalir={raiz === 'LISTA' ? () => setNivel('LISTA') : undefined} onGestionar={gestionar}
        cuentas={cuentasCli} movimientos={patrimonioB3.movimientosCuenta ? (id, pagina) => patrimonioB3.movimientosCuenta!(id, pagina) : undefined}
        onSaldar={p.onSaldar} onInmersiva={p.onInmersiva}
        pila={raiz === 'PAT' ? pilaPat : undefined} onPila={raiz === 'PAT' ? setPilaPat : undefined}
        gestion={raiz === 'PAT' ? gestionDe : undefined}
        onNuevaPropiedad={raiz === 'PAT' ? () => setTarea({ t: 'ALTA' }) : undefined}
        otrasPropiedades={raiz === 'PAT' && lista.fase === 'OK' ? lista.filas.map((f) => ({ id: f.id, nombre: f.nombre, detalle: detalleFila(f), apagada: !f.enabled })) : undefined} />
    );

  if (nivel !== 'LISTA' && ficha && ficha.fase !== 'OK') {
    return (
      <View testID="prop-ficha-estado" style={{ flex: 1, backgroundColor: c.background, paddingTop: inset.top + espacio.l, paddingHorizontal: espacio.l, gap: espacio.m }}>
        <Pressable testID="prop-ficha-volver" accessibilityRole="button" onPress={() => setNivel(raiz)} style={{ minHeight: TACTIL_MIN, justifyContent: 'center' }}>
          <Text style={[tipo.body, { color: c.accentText }]}>‹ Propiedades</Text>
        </Pressable>
        {ficha.fase === 'CARGANDO' ? <EstadoDato estado="CARGANDO" /> : null}
        {ficha.fase === 'ERROR' ? (
          <Pressable testID="prop-ficha-error" accessibilityRole="button" onPress={() => void cargarFicha(ficha.id)} style={{ minHeight: TACTIL_MIN }}>
            <EstadoDato estado="ERROR_CARGA" detalle="Tocar para reintentar" />
          </Pressable>
        ) : null}
      </View>
    );
  }
  if (vista && nivel === 'FICHA')
    return (
      <PropiedadFichaScreen
        vista={vista}
        onAtras={() => setNivel('LISTA')}
        onRevisarValor={() => setTarea({ t: 'FICHA', pestana: 'VALOR' })}
        onHistorico={() => setTarea({ t: 'FICHA', pestana: 'VALOR' })}
        onTitularidad={() => setTarea({ t: 'FICHA', pestana: 'TITULARIDAD' })}
        onEditar={() => setTarea({ t: 'FICHA', pestana: 'DATOS' })}
        coste={coste}
        onRegistrarCompra={() => setTarea({ t: 'COMPRA' })}
        onGastoCompra={() => setTarea({ t: 'GASTO_COMPRA' })}
        onGastos={() => setTarea({ t: 'GASTOS' })}
        onCorregirInicio={() => setTarea({ t: 'INICIO' })}
        hipoteca={hipoteca}
        onHipoteca={() => setTarea({ t: 'HIPOTECA' })}
        onContratos={() => setTarea({ t: 'FICHA', pestana: 'CONTRATOS' })}
      />
    );
  if (vista && nivel === 'TITULARIDAD') return <PropiedadTitularidadScreen vista={vista} etiquetaAtras={raiz === 'PAT' ? vista.nombre : undefined} onAtras={volverDeGestion} onCambiar={() => setTarea({ t: 'REPARTO' })} />;
  if (vista && nivel === 'HISTORICO')
    return (
      <HistoricoValoracionesScreen
        vista={vista}
        etiquetaAtras={raiz === 'PAT' ? vista.nombre : undefined}
        onAtras={volverDeGestion}
        onNueva={() => setTarea({ t: 'VALOR' })}
      />
    );

  const filas = lista.fase === 'OK' ? lista.filas : [];
  return (
    <View testID="pantalla-propiedades" style={{ flex: 1, backgroundColor: c.background }}>
      <View style={{ paddingTop: inset.top + espacio.l, paddingHorizontal: espacio.l, flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between' }}>
        <Text accessibilityRole="header" style={[tipo.titleLarge, { color: c.textPrimary }]}>Patrimonio</Text>
        <Pressable testID="prop-nueva" accessibilityRole="button" accessibilityLabel="Nueva propiedad" hitSlop={8} onPress={() => setTarea({ t: 'ALTA' })} style={ef.mas}>
          <Ionicons name="add" size={26} color={c.accentText} />
        </Pressable>
      </View>
      <ScrollView contentContainerStyle={[ef.cuerpo, { paddingBottom: inset.bottom + espacio.xxl }]}>
        <Tarjeta>
          <FilaLista testID="prop-resumen-patrimonio" titulo="Resumen de patrimonio" detalle="Neto, viviendas, cuentas y deudas" ultima onPress={() => setNivel('PAT')} />
        </Tarjeta>
        <Text style={[tipo.titleSmall, { color: c.textPrimary }]}>Propiedades</Text>
        {lista.fase === 'CARGANDO' ? <EstadoDato testID="prop-lista-cargando" estado="CARGANDO" /> : null}
        {lista.fase === 'ERROR' ? (
          <Pressable testID="prop-lista-error" accessibilityRole="button" onPress={() => void cargarLista()} style={{ minHeight: TACTIL_MIN }}>
            <EstadoDato estado="ERROR_CARGA" detalle="Tocar para reintentar" />
          </Pressable>
        ) : null}
        {lista.fase === 'OK' && filas.length === 0 ? (
          <Text testID="prop-lista-vacia" style={[tipo.body, { color: c.textSecondary }]}>Aún no tienes propiedades. Añade la primera con «+».</Text>
        ) : null}
        {filas.length > 0 ? (
          <Tarjeta testID="prop-lista">
            {filas.map((f, i) => (
              <FilaLista key={f.id} testID={`prop-fila-${f.id}`} titulo={f.nombre} detalle={detalleFila(f)} apagada={!f.enabled} ultima={i === filas.length - 1} onPress={() => abrir(f.id)} />
            ))}
          </Tarjeta>
        ) : null}
      </ScrollView>
    </View>
  );
}
