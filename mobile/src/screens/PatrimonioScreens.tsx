// ============================================================
// GAPTO MOBILE 2027
// Fichero: PatrimonioScreens.tsx
// Ruta: mobile/src/screens/PatrimonioScreens.tsx
// Descripción: B3-UI · vistas patrimoniales A–D y E14 (lámina F06-06 PAT v0.18; contrato tanda A v0.2.2 §A3.2 bis; C-03; decisiones 04h, 04i y 09r). Pila propia, montada desde Patrimonio (PropiedadesScreen):
//   A1/A2 Resumen (Mi parte / Total; neto parcial como subtotal conocido; hojas A4 «Qué falta», A10 «Cuentas» con la tarjeta «no incluida» y D4 «Te deben y debes»);
//   A5–A9 Mis viviendas (Neto · NOI 12 m · Rent. neta; deuda y neto por vivienda «Más adelante», A6; hoja A7 «Ordenar por»; fila «Comparar viviendas»);
//   B1/B3/B5/B6/B7/B8 ficha de vivienda (Resumen, Rendimiento con periodos e indicadores con su «i», Actividad, Más = E14);
//   C1/C2/C4/C5/C6 gráficas como serie calculada (rotulada, sin interpolar huecos), «Ver datos» y Comparar; D1 ocupación (resumen por vivienda).
// Cada pantalla compuesta usa UNA lectura con foto: el resumen (/v1/patrimonio/resumen: neto, te deben, flujos y ocupación con un solo «hoy») o la serie (/v1/patrimonio/series). No cambia el servidor. Lo que la lámina dibuja y ningún lector expone se declara en el handoff (STOP de esa pieza) y aquí se muestra con su causa, nunca como 0.
// Versión: 0.1.0 (F06 TU-F06 B3-UI, rama b3-ui-pat; mandato de auditoría y B3-UI v1.0, PARTE 2; decisión 13g)
// Versión: 0.1.1 (F06 1217q PAT500 · F06-91): clave y testID de la contraparte sin actor_id (null) = «sin-contraparte».
// Versión: 0.2.0 (F06 B3-UI diseño tras S-PROX, rama b3-ui-pat-diseno; mandato 8fd100dc…, decisión 14t): D1 el Resumen es la raíz
//   de la pestaña (sin «atrás» si no hay `onSalir`); la pila puede ser controlada por el contenedor (`pila`/`onPila`) para que
//   sobreviva a las acciones de gestión (R15: al volver se está en la misma ficha, pestaña Más); D2 «+ Nueva propiedad» en la
//   cabecera de Mis viviendas y sección «Otras propiedades» (las de la lista de propiedades sin fila en el análisis) para que
//   ninguna quede inalcanzable; la pestaña Más de la ficha muestra la gestión que le pasa el contenedor (`gestion`), una sola
//   ficha por vivienda; D4 deslizar para actualizar en el Resumen (relee la lectura única del resumen); R3 fila fija «Qué falta ›»
//   bajo las líneas; D3/D6 filas con FilaNav / relleno del sistema. Sin cambio de lecturas ni de semántica.
// Versión: 0.2.1 (F06 B3-UI · OBS-01 del acta S-PATV2 v1.2, decisión 16d-6; cola 1216d T4, N3): el Resumen como raíz de la
//   pestaña (sin `onAtras`) usa la cabecera de «Día a día»: título `titleLarge` alineado a la izquierda, sin la línea inferior de
//   `CabeceraNavegacion`. Con `onAtras` (abierto desde Propiedades) conserva la cabecera de navegación con «‹ Propiedades». Sin
//   cambio de lógica ni de datos.
// Versión: 0.2.1 (F06 1219 PATv2 · integración local sobre main 202f333, decisión 17af; F06-33): une 0.1.1 (PAT500 de main: clave «sin-contraparte») con la UI v2 (0.2.0); el arreglo del 500 ya estaba en main, sin cambio de código.
// Versión: 0.2.2 (F06 1220 UI · diagnóstico 17z, prueba iPhone PAT-02): el pie «A dd-mm-aaaa · calculado al abrir.» sale SIEMPRE que hay lectura (antes solo con neto calculable: con el neto «no aplica» no había fecha) y las causas del Resumen («No se sabe de quién es el dd-mm-aaaa.») dicen la fecha en lugar de «esa fecha».
// Versión: 0.2.3 (F06 1220 UI3 · MOCK2, decisión 17as, regla 17ao): las pestañas de la ficha de vivienda van en UNA sola línea (`Segmentado unaLinea`).
// Versión: 0.3.0 (F06 1221 CLI · decisiones 17aa, 17as, 17w y 17at, regla 17ao): «Te deben y debes» y «Cuentas» pasan de hoja a pantalla propia (TeDebenScreens, CuentasPatScreens) con ficha de contraparte y ficha de cuenta; el Resumen las abre con `onTeDeben` / `onCuentas` y, sin ellas, conserva las hojas de antes. Niveles nuevos de la pila (TE_DEBEN, CONTRAPARTE, CUENTAS, CUENTA) y props opcionales `cuentas`, `movimientos`, `onSaldar` y `onInmersiva`. Sin cambio de lecturas ni de semántica.
// ============================================================

import { Ionicons } from '@expo/vector-icons';
import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { Pressable, RefreshControl, ScrollView, StyleSheet, Text, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import type { ClienteApi, Respuesta } from '../api/cliente';
import type { ClienteContratos } from '../api/contratos';
import type { BasePat, ClientePat, ResumenPat, SeriePat } from '../api/patrimonio_pat';
import { CabeceraNavegacion, EstadoDato, Segmentado } from '../components/Basicos';
import { estilosFormulario as ef, FilaLista, Tarjeta } from '../components/Formulario';
import { BarrasSerie, CifraVista, FilaCifra, FilaNav, HojaPat, SelectorBase, TablaSerie } from '../components/Pat';
import { isoLocal } from '../domain/fechas';
import {
  causa,
  fechaCorta,
  cifra,
  cifraAgregado,
  cifraSuma,
  ClaveOrdenViviendas,
  ClavePeriodo,
  cuentasDe,
  DEUDA_POR_VIVIENDA,
  filasViviendas,
  FilaVivienda,
  muestraSelectorBase,
  ORDEN_VIVIENDAS,
  ordenarPor,
  ordenarViviendas,
  Pct,
  Periodo,
  periodoAnio,
  periodoEntreMeses,
  periodoEsteAnio,
  periodoUltimos12,
  PuntoDibujo,
  puntosNeto,
  puntosNoi,
  queFalta,
  restarMeses,
  SIN_DATO,
  sumarDias,
  TEXTO_BASE,
  TEXTO_MAS_ADELANTE,
  textoMotivo,
  textoPorcentaje,
  textoRango,
} from '../domain/pat_vista';
import { useEscala, useTema } from '../theme/tema';
import { espacio, radio, TACTIL_MIN } from '../theme/tokens';
import type { ClienteCuentas } from '../api/cuentas';
import type { MovimientosCuenta } from '../api/patrimonio_b3';
import type { LadoDeuda } from '../domain/te_deben_vista';
import { CuentasPatScreen, FichaCuentaPatScreen } from './CuentasPatScreens';
import { FichaDeudaScreen, MisDeudasScreen } from './DeudasScreens';
import { ContraparteFichaScreen, TeDebenMenuScreen } from './TeDebenScreens';

type Carga<T> = { fase: 'CARGANDO' } | { fase: 'ERROR'; mensaje: string } | { fase: 'OK'; datos: T };

/** Acciones de E14 que viven en la ficha de gestión existente (F06-01 B1, B1-R, B2, F06-02/03, F06-01H). */
export type AccionGestion = 'EDITAR' | 'VALOR' | 'TITULARIDAD' | 'LO_INVERTIDO' | 'CONTRATOS' | 'FINANCIACION' | 'HISTORICO';

/** Un nivel de la pila de Patrimonio. La ficha recuerda la pestaña a la que se vuelve (R15: «Más» tras una gestión). */
export type NivelPat =
  | { n: 'RESUMEN' }
  | { n: 'VIVIENDAS' }
  | { n: 'FICHA'; id: string; nombre: string; pestana?: Pestana }
  | { n: 'COMPARAR' }
  | { n: 'EVOLUCION' }
  | { n: 'DEUDAS' }
  | { n: 'DEUDA'; id: string; desde: 'DEUDAS' }
  | { n: 'TE_DEBEN' }
  | { n: 'CONTRAPARTE'; clave: string; lado: LadoDeuda }
  | { n: 'CUENTAS' }
  | { n: 'CUENTA'; id: string; nombre: string };
type Nivel = NivelPat;

/** Una propiedad de la lista de propiedades (L-PROP) que no tiene fila en el análisis: se gestiona desde «Otras propiedades». */
export type OtraPropiedad = { id: string; nombre: string; detalle: string; apagada: boolean };

/** Estado de carga con reintento, común a las pantallas. */
function EstadoCarga(p: { carga: { fase: 'CARGANDO' } | { fase: 'ERROR'; mensaje: string }; onReintentar: () => void; testID: string }) {
  return p.carga.fase === 'CARGANDO' ? (
    <EstadoDato testID={`${p.testID}-cargando`} estado="CARGANDO" />
  ) : (
    <Pressable testID={`${p.testID}-error`} accessibilityRole="button" onPress={p.onReintentar} style={{ minHeight: TACTIL_MIN }}>
      <EstadoDato estado="ERROR_CARGA" detalle={`${p.carga.mensaje} Tocar para reintentar.`} />
    </Pressable>
  );
}

function useResumen(pat: ClientePat, periodo: Periodo) {
  const [carga, setCarga] = useState<Carga<ResumenPat>>({ fase: 'CARGANDO' });
  const [refrescando, setRefrescando] = useState(false);
  const cargar = useCallback(async () => {
    setCarga({ fase: 'CARGANDO' });
    const r = await pat.resumen(periodo.desde, periodo.hastaExclusiva);
    setCarga(r.tipo === 'OK' ? { fase: 'OK', datos: r.datos } : { fase: 'ERROR', mensaje: r.mensaje });
  }, [pat, periodo.desde, periodo.hastaExclusiva]);
  /** D4: deslizar para actualizar. Relee la lectura única del resumen (neto, te deben, flujos y ocupación con un solo «hoy») sin vaciar la pantalla mientras llega. */
  const refrescar = useCallback(async () => {
    setRefrescando(true);
    const r = await pat.resumen(periodo.desde, periodo.hastaExclusiva);
    setCarga(r.tipo === 'OK' ? { fase: 'OK', datos: r.datos } : { fase: 'ERROR', mensaje: r.mensaje });
    setRefrescando(false);
  }, [pat, periodo.desde, periodo.hastaExclusiva]);
  useEffect(() => {
    void cargar();
  }, [cargar]);
  return { carga, cargar, refrescando, refrescar };
}

// ================================================================== raíz de la pila
export function PatrimonioFlujo(p: {
  pat: ClientePat;
  cliente: ClienteApi;
  contratos: ClienteContratos;
  nuevoId: () => string;
  ahora: () => Date;
  /** Sin `onSalir`, el Resumen es la raíz de la pestaña (D1) y no tiene «atrás». */
  onSalir?: () => void;
  onGestionar: (propiedadId: string, accion: AccionGestion) => void;
  /** Pila controlada por el contenedor (R15): sobrevive a las acciones de gestión. Sin ella, la pila es local. */
  pila?: NivelPat[];
  onPila?: (pila: NivelPat[]) => void;
  /** D2: la gestión de la vivienda abierta, para la pestaña Más de su ficha (una sola ficha por vivienda). */
  gestion?: (propiedadId: string) => React.ReactNode;
  /** D2: «+ Nueva propiedad» en la cabecera de Mis viviendas. */
  onNuevaPropiedad?: () => void;
  /** D2: propiedades de la lista de propiedades; las que no tienen fila en el análisis salen en «Otras propiedades». */
  otrasPropiedades?: OtraPropiedad[];
  /** 17w: ficha de cuenta (GET /v1/cuentas/{id}/ficha y edición de nombre y banco); sin él la ficha se ve sin «Editar». */
  cuentas?: ClienteCuentas;
  /** 17w: movimientos de una cuenta por página (L-MOV-CUENTA); sin él la pestaña dice que no están disponibles. */
  movimientos?: (cuentaId: string, pagina: number) => Promise<Respuesta<MovimientosCuenta>>;
  /** 17aa: abre A2 «Saldar» con el tercero (solo con `SALDAR_EXPUESTO`, que hoy está apagado). */
  onSaldar?: (t: { terceroId: string; nombre: string }) => void;
  /** 17w: la edición de la cuenta oculta la barra inferior. */
  onInmersiva?: (x: boolean) => void;
}) {
  const [pilaLocal, setPilaLocal] = useState<Nivel[]>([{ n: 'RESUMEN' }]);
  const pila = p.pila ?? pilaLocal;
  const setPila = (f: (s: Nivel[]) => Nivel[]) => (p.onPila ? p.onPila(f(pila)) : setPilaLocal(f));
  const [base, setBase] = useState<BasePat>('MI_PARTE');
  const hoy = isoLocal(p.ahora());
  const arriba = pila[pila.length - 1];
  const ir = (x: Nivel) => setPila((s) => [...s, x]);
  const atras = () => (pila.length === 1 ? p.onSalir?.() : setPila((s) => s.slice(0, -1)));

  if (arriba.n === 'VIVIENDAS')
    return (
      <MisViviendasScreen pat={p.pat} hoy={hoy} base={base} onBase={setBase} onAtras={atras} onAbrir={(id, nombre) => ir({ n: 'FICHA', id, nombre })}
        onComparar={() => ir({ n: 'COMPARAR' })} onNueva={p.onNuevaPropiedad} otras={p.otrasPropiedades} />
    );
  if (arriba.n === 'FICHA')
    return (
      <FichaViviendaScreen key={arriba.id} pat={p.pat} hoy={hoy} id={arriba.id} nombre={arriba.nombre} baseInicial={base} pestanaInicial={arriba.pestana}
        onAtras={atras} onGestionar={(a) => p.onGestionar(arriba.id, a)} gestion={p.gestion?.(arriba.id)} />
    );
  if (arriba.n === 'COMPARAR') return <CompararScreen pat={p.pat} hoy={hoy} base={base} onBase={setBase} onAtras={atras} />;
  if (arriba.n === 'EVOLUCION') return <EvolucionScreen pat={p.pat} hoy={hoy} base={base} onBase={setBase} onAtras={atras} />;
  if (arriba.n === 'DEUDAS')
    return <MisDeudasScreen pat={p.pat} base={base} onBase={setBase} onAtras={atras} onAbrir={(id) => ir({ n: 'DEUDA', id, desde: 'DEUDAS' })} />;
  if (arriba.n === 'TE_DEBEN')
    return <TeDebenMenuScreen pat={p.pat} hoy={hoy} base={base} onBase={setBase} onAtras={atras} onAbrir={(clave, lado) => ir({ n: 'CONTRAPARTE', clave, lado })} />;
  if (arriba.n === 'CONTRAPARTE')
    return <ContraparteFichaScreen key={arriba.clave} pat={p.pat} hoy={hoy} clave={arriba.clave} ladoInicial={arriba.lado} baseInicial={base} onAtras={atras} onLiquidar={p.onSaldar} />;
  if (arriba.n === 'CUENTAS')
    return <CuentasPatScreen pat={p.pat} hoy={hoy} base={base} onBase={setBase} onAtras={atras} onAbrir={(id, nombre) => ir({ n: 'CUENTA', id, nombre })} />;
  if (arriba.n === 'CUENTA')
    return <FichaCuentaPatScreen key={arriba.id} pat={p.pat} cliente={p.cliente} contratos={p.contratos} cuentas={p.cuentas} movimientos={p.movimientos} nuevoId={p.nuevoId}
      hoy={hoy} id={arriba.id} nombre={arriba.nombre} baseInicial={base} onAtras={atras} onInmersiva={p.onInmersiva} />;
  if (arriba.n === 'DEUDA')
    return <FichaDeudaScreen pat={p.pat} cliente={p.cliente} contratos={p.contratos} nuevoId={p.nuevoId} id={arriba.id} baseInicial={base} etiquetaAtras="Mis deudas" onAtras={atras} />;
  return (
    <ResumenPatrimonioScreen pat={p.pat} hoy={hoy} base={base} onBase={setBase} onAtras={p.onSalir}
      onViviendas={() => ir({ n: 'VIVIENDAS' })} onDeudas={() => ir({ n: 'DEUDAS' })} onEvolucion={() => ir({ n: 'EVOLUCION' })}
      onCuentas={() => ir({ n: 'CUENTAS' })} onTeDeben={() => ir({ n: 'TE_DEBEN' })} />
  );
}

// ================================================================== A1 / A2 · Resumen
type HojaResumen = null | 'QUE_FALTA' | 'CUENTAS' | 'TE_DEBEN';

export function ResumenPatrimonioScreen(p: {
  pat: ClientePat;
  hoy: string;
  base: BasePat;
  onBase: (b: BasePat) => void;
  /** Sin `onAtras`, el Resumen es la raíz de la pestaña Patrimonio (D1). */
  onAtras?: () => void;
  onViviendas: () => void;
  onDeudas: () => void;
  onEvolucion: () => void;
  /** 17w: abre «Cuentas» como pantalla. Sin él, la hoja de antes. */
  onCuentas?: () => void;
  /** 17aa: abre «Te deben y debes» como menú. Sin él, la hoja de antes. */
  onTeDeben?: () => void;
}) {
  const { tipo } = useEscala();
  const { c } = useTema();
  const inset = useSafeAreaInsets();
  const periodo = useMemo(() => periodoUltimos12(p.hoy), [p.hoy]);
  const { carga, cargar, refrescando, refrescar } = useResumen(p.pat, periodo);
  const [hoja, setHoja] = useState<HojaResumen>(null);
  const datos = carga.fase === 'OK' ? carga.datos : null;
  const b = datos?.neto.bases?.[p.base] ?? null;

  return (
    <View testID="pat-resumen" style={{ flex: 1, backgroundColor: c.background }}>
      {p.onAtras ? (
        <CabeceraNavegacion titulo="Patrimonio" atras={{ etiqueta: 'Propiedades', onPress: p.onAtras }} testIDAtras="pat-resumen-atras" />
      ) : (
        // OBS-01: como raíz de la pestaña, la cabecera de «Día a día» (ActividadScreen): título grande a la izquierda, sin línea.
        <View style={{ paddingTop: inset.top + espacio.s, paddingHorizontal: espacio.l }}>
          <Text testID="pat-resumen-titulo" accessibilityRole="header" style={[tipo.titleLarge, { color: c.textPrimary }]}>Patrimonio</Text>
        </View>
      )}
      <ScrollView testID="pat-resumen-scroll" contentContainerStyle={[ef.cuerpo, { paddingBottom: inset.bottom + espacio.xxl }]}
        refreshControl={<RefreshControl testID="pat-resumen-refresco" refreshing={refrescando} onRefresh={() => void refrescar()} />}>
        <SelectorBase valor={p.base} onCambiar={p.onBase} testIDBase="pat-resumen-base" />
        {carga.fase !== 'OK' ? <EstadoCarga carga={carga} onReintentar={() => void cargar()} testID="pat-resumen" /> : null}
        {carga.fase === 'ERROR' ? (
          <Tarjeta testID="pat-resumen-sin-datos">
            <FilaNav testID="pat-resumen-viviendas" titulo="Mis viviendas" detalle="Tus propiedades y su gestión" icono="home-outline" onPress={p.onViviendas} ultima />
          </Tarjeta>
        ) : null}
        {datos && datos.neto.estado === 'NO_APLICA' ? (
          <EstadoDato testID="pat-resumen-no-aplica" estado="NO_DISPONIBLE" detalle={textoMotivo(datos.neto.motivo ?? 'NO_OBSERVADO', datos.hoy)} />
        ) : null}
        {datos && b ? (
          <>
            <View style={{ alignItems: 'center', gap: espacio.xs }}>
              <Text style={[tipo.subheadline, { color: c.textSecondary }]}>Patrimonio neto · {TEXTO_BASE[p.base]}</Text>
              <CifraVista testID="pat-neto" cifra={cifraAgregado(b.neto)} grande centrada onQueFalta={() => setHoja('QUE_FALTA')} />
              {p.base === 'TOTAL' ? (
                <Text testID="pat-nota-total" style={[tipo.caption, { color: c.textSecondary, textAlign: 'center' }]}>
                  En Total, cada bien cuenta entero y lo que os debéis entre cotitulares se anula.
                </Text>
              ) : null}
            </View>
            <Tarjeta testID="pat-resumen-lineas">
              <FilaCifra testID="pat-linea-viviendas" etiqueta="Viviendas" cifra={cifraAgregado(b.propiedades)} onPress={p.onViviendas} />
              <FilaCifra testID="pat-linea-cuentas" etiqueta="Cuentas" cifra={cifraAgregado(b.cuentas)} onPress={() => (p.onCuentas ? p.onCuentas() : setHoja('CUENTAS'))} />
              <FilaCifra testID="pat-linea-deudas" etiqueta="Deudas" cifra={cifraAgregado(b.deudas)} onPress={p.onDeudas} />
              <FilaCifra testID="pat-linea-te-deben" etiqueta="Te deben y debes" cifra={cifraAgregado(b.posiciones)} onPress={() => (p.onTeDeben ? p.onTeDeben() : setHoja('TE_DEBEN'))} ultima />
            </Tarjeta>
            <Tarjeta testID="pat-resumen-que-falta">
              <FilaNav testID="pat-que-falta" titulo="Qué falta" detalle="Lo que aún no suma en tu patrimonio y por qué" onPress={() => setHoja('QUE_FALTA')} ultima />
            </Tarjeta>
            {b.neto.no_incluidos.length > 0 ? (
              <Text testID="pat-no-incluidas" style={[tipo.caption, { color: c.textSecondary }]}>
                No incluidas: {b.neto.no_incluidos.map((k) => k.nombre ?? SIN_DATO).join(', ')}. {causa(b.neto.no_incluidos.flatMap((k) => k.motivos), datos.hoy)}
              </Text>
            ) : null}
            <Tarjeta>
              <FilaNav testID="pat-evolucion" titulo="Evolución" icono="trending-up-outline" onPress={p.onEvolucion} ultima />
            </Tarjeta>
          </>
        ) : null}
        {datos ? (
          <Text testID="pat-resumen-pie" style={[tipo.caption, { color: c.textSecondary, textAlign: 'center' }]}>A {fechaCorta(datos.hoy)} · calculado al abrir.</Text>
        ) : null}
      </ScrollView>
      {hoja === 'QUE_FALTA' && datos ? (
        <HojaPat titulo="Qué falta" testID="hoja-que-falta" onCerrar={() => setHoja(null)}>
          {queFalta(datos.neto, p.base, datos.hoy).length === 0 ? (
            <Text style={[tipo.body, { color: c.textSecondary }]}>No falta nada: el neto está completo.</Text>
          ) : (
            queFalta(datos.neto, p.base, datos.hoy).map((x, i) => (
              <View key={`${x.nombre}-${i}`} testID={`que-falta-${i}`} style={{ gap: 2 }}>
                <Text style={[tipo.bodyEmphasis, { color: c.textPrimary }]}>{x.nombre}</Text>
                <Text style={[tipo.footnote, { color: c.textSecondary }]}>{x.causa}</Text>
              </View>
            ))
          )}
        </HojaPat>
      ) : null}
      {hoja === 'CUENTAS' && datos ? <HojaCuentas datos={datos} base={p.base} onCerrar={() => setHoja(null)} /> : null}
      {hoja === 'TE_DEBEN' && datos ? <HojaTeDeben datos={datos} base={p.base} onCerrar={() => setHoja(null)} /> : null}
    </View>
  );
}

/** A10: cuentas que suman (por tu parte o enteras) y, aparte, la tarjeta «no incluida» (G-05). */
function HojaCuentas(p: { datos: ResumenPat; base: BasePat; onCerrar: () => void }) {
  const { tipo } = useEscala();
  const { c } = useTema();
  const { incluidas, noIncluidas } = cuentasDe(p.datos.neto, p.base);
  return (
    <HojaPat titulo={`Cuentas · ${TEXTO_BASE[p.base]}`} testID="hoja-cuentas" onCerrar={p.onCerrar}>
      {incluidas.length === 0 ? <Text style={[tipo.body, { color: c.textSecondary }]}>Ninguna cuenta suma en tu patrimonio.</Text> : null}
      {incluidas.map(({ k, cifra: cf }, i) => (
        <FilaCifra key={k.id} testID={`cuenta-${k.id}`} etiqueta={k.nombre ?? SIN_DATO} cifra={cf}
          nota={k.porcentaje_propio && Number(k.porcentaje_propio) !== 100 ? `${textoPorcentaje(k.porcentaje_propio)} tuya` : undefined} ultima={i === incluidas.length - 1} />
      ))}
      {noIncluidas.length > 0 ? (
        <View testID="cuentas-no-incluidas" style={{ gap: espacio.s }}>
          <Text style={[tipo.footnote, { color: c.textSecondary }]}>No incluidas</Text>
          {noIncluidas.map(({ k, cifra: cf }) => (
            <FilaCifra key={k.id} testID={`cuenta-no-incluida-${k.id}`} etiqueta={k.nombre ?? SIN_DATO} cifra={cf} ultima />
          ))}
        </View>
      ) : null}
    </HojaPat>
  );
}

/** D4: lo que te deben y lo que debes, por contraparte. */
function HojaTeDeben(p: { datos: ResumenPat; base: BasePat; onCerrar: () => void }) {
  const { tipo } = useEscala();
  const { c } = useTema();
  const t = p.datos.te_deben;
  return (
    <HojaPat titulo="Te deben y debes" testID="hoja-te-deben" onCerrar={p.onCerrar}>
      <FilaCifra testID="te-deben-total" etiqueta="Te deben" cifra={cifraAgregado(t.te_deben[p.base])} />
      <FilaCifra testID="debes-total" etiqueta="Debes" cifra={cifraAgregado(t.debes[p.base])} ultima />
      {!t.exhaustivo ? (
        <Text testID="te-deben-no-exhaustivo" style={[tipo.caption, { color: c.textSecondary }]}>No están todos. {causa(t.motivos_no_exhaustivo, p.datos.hoy)}</Text>
      ) : null}
      {t.contrapartes.map((x) => (
        <View key={x.actor_id ?? 'sin-contraparte'} testID={`contraparte-${x.actor_id ?? 'sin-contraparte'}`} style={{ gap: espacio.xs }}>
          <Text style={[tipo.bodyEmphasis, { color: c.textPrimary }]}>{x.nombre ?? SIN_DATO}</Text>
          <FilaCifra testID={`contraparte-${x.actor_id ?? 'sin-contraparte'}-te-debe`} etiqueta="Te debe" cifra={cifraAgregado(x.te_debe[p.base])} />
          <FilaCifra testID={`contraparte-${x.actor_id ?? 'sin-contraparte'}-debes`} etiqueta="Le debes" cifra={cifraAgregado(x.debes[p.base])} ultima />
        </View>
      ))}
      {p.base === 'TOTAL' ? (
        <Text style={[tipo.caption, { color: c.textSecondary }]}>En Total, lo que os debéis entre cotitulares se anula.</Text>
      ) : null}
    </HojaPat>
  );
}

// ================================================================== A5–A9 · Mis viviendas
export function MisViviendasScreen(p: {
  pat: ClientePat;
  hoy: string;
  base: BasePat;
  onBase: (b: BasePat) => void;
  onAtras: () => void;
  onAbrir: (id: string, nombre: string) => void;
  onComparar: () => void;
  /** D2: «+ Nueva propiedad». */
  onNueva?: () => void;
  /** D2: las propiedades de la lista de propiedades; las que no tienen fila aquí salen en «Otras propiedades». */
  otras?: OtraPropiedad[];
}) {
  const { tipo } = useEscala();
  const { c } = useTema();
  const inset = useSafeAreaInsets();
  const periodo = useMemo(() => periodoUltimos12(p.hoy), [p.hoy]);
  const { carga, cargar } = useResumen(p.pat, periodo);
  const [orden, setOrden] = useState<ClaveOrdenViviendas>('VALOR');
  const [hojaOrden, setHojaOrden] = useState(false);
  const datos = carga.fase === 'OK' ? carga.datos : null;
  const filas = datos ? ordenarViviendas(filasViviendas(datos.neto, datos.flujos.viviendas, datos.ocupacion.viviendas, p.base), orden) : [];
  const cab = datos?.neto.bases?.[p.base]?.propiedades ?? null;
  /** Sin el resumen (error), todas las propiedades siguen alcanzables para gestionarlas. */
  const otras = datos ? (p.otras ?? []).filter((o) => !filas.some((f) => f.id === o.id)) : carga.fase === 'ERROR' ? p.otras ?? [] : [];

  return (
    <View testID="pat-viviendas" style={{ flex: 1, backgroundColor: c.background }}>
      <CabeceraNavegacion titulo="Mis viviendas" atras={{ etiqueta: 'Patrimonio', onPress: p.onAtras }} testIDAtras="pat-viviendas-atras"
        derecha={p.onNueva ? (
          <Pressable testID="pat-viviendas-nueva" accessibilityRole="button" accessibilityLabel="Nueva propiedad" hitSlop={8} onPress={p.onNueva} style={ef.mas}>
            <Ionicons name="add" size={26} color={c.accentText} />
          </Pressable>
        ) : undefined} />
      <ScrollView contentContainerStyle={[ef.cuerpo, { paddingBottom: inset.bottom + espacio.xxl }]}>
        <SelectorBase valor={p.base} onCambiar={p.onBase} testIDBase="pat-viviendas-base" />
        {carga.fase !== 'OK' ? <EstadoCarga carga={carga} onReintentar={() => void cargar()} testID="pat-viviendas" /> : null}
        {datos ? (
          <>
            <View style={{ alignItems: 'center', gap: espacio.xs }}>
              <Text style={[tipo.subheadline, { color: c.textSecondary }]}>Valor de tus viviendas · {TEXTO_BASE[p.base]}</Text>
              <CifraVista testID="pat-viviendas-cabecera" cifra={cifraAgregado(cab)} grande centrada />
              <Text style={[tipo.caption, { color: c.textSecondary }]}>NOI y rentabilidad: {periodo.etiqueta.toLowerCase()} ({textoRango(periodo)})</Text>
            </View>
            <View style={{ flexDirection: 'row', gap: espacio.s, alignItems: 'center' }}>
              <View style={[st.botonBase, { borderColor: c.accent, backgroundColor: c.surfacePrimary }]}>
                <Text style={[tipo.footnote, { color: c.accentText }]}>Valor actual</Text>
              </View>
              <View testID="pat-viviendas-invertido" accessible accessibilityState={{ disabled: true }} accessibilityLabel={`Lo invertido. ${textoMotivo('NO_LLEGA_EN_ESTA_LECTURA')}`}
                style={[st.botonBase, { borderColor: c.borderDefault, opacity: 0.5 }]}>
                <Text style={[tipo.footnote, { color: c.textSecondary }]}>Lo invertido</Text>
              </View>
              <Pressable testID="pat-viviendas-ordenar" accessibilityRole="button" accessibilityLabel="Ordenar" onPress={() => setHojaOrden(true)}
                style={[st.redondo, { borderColor: c.borderStandard }]}>
                <Ionicons name="swap-vertical-outline" size={20} color={c.accentText} />
              </Pressable>
            </View>
            {filas.length === 0 ? <Text testID="pat-viviendas-vacia" style={[tipo.body, { color: c.textSecondary }]}>No tienes viviendas con parte tuya.</Text> : null}
            {filas.map((f) => (
              <TarjetaVivienda key={f.id} f={f} base={p.base} onPress={() => p.onAbrir(f.id, f.nombre)} />
            ))}
            <Tarjeta>
              <FilaNav testID="pat-comparar" titulo="Comparar viviendas" icono="bar-chart-outline" onPress={p.onComparar} ultima />
            </Tarjeta>
          </>
        ) : null}
        {otras.length > 0 ? (
          <View testID="pat-viviendas-otras" style={{ gap: espacio.s }}>
            <Text style={[tipo.titleSmall, { color: c.textPrimary }]}>{datos ? 'Otras propiedades' : 'Tus propiedades'}</Text>
            <Text style={[tipo.caption, { color: c.textSecondary }]}>
              {datos ? 'Sin parte tuya hoy o sin datos para el análisis. Ábrelas para gestionarlas.' : 'Las cifras no han llegado; puedes abrirlas para gestionarlas.'}
            </Text>
            <Tarjeta>
              {otras.map((o, i) => (
                <FilaLista key={o.id} testID={`pat-otra-${o.id}`} titulo={o.nombre} detalle={o.detalle} apagada={o.apagada} ultima={i === otras.length - 1}
                  onPress={() => p.onAbrir(o.id, o.nombre)} />
              ))}
            </Tarjeta>
          </View>
        ) : null}
      </ScrollView>
      {hojaOrden ? (
        <HojaPat titulo="Ordenar por" testID="hoja-ordenar-viviendas" onCerrar={() => setHojaOrden(false)}>
          {ORDEN_VIVIENDAS.map((o) => (
            <Pressable key={o.clave} testID={`ordenar-${o.clave}`} accessibilityRole="radio" accessibilityState={{ selected: orden === o.clave }}
              onPress={() => { setOrden(o.clave); setHojaOrden(false); }} style={st.filaNav}>
              <Text style={[tipo.body, { color: c.textPrimary, flex: 1 }]}>{o.titulo}</Text>
              {orden === o.clave ? <Ionicons name="checkmark" size={20} color={c.accentText} /> : null}
            </Pressable>
          ))}
          <View testID="ordenar-FLUJO_FINANCIACION" style={[st.filaNav, { opacity: 0.5 }]}>
            <Text style={[tipo.body, { color: c.textSecondary, flex: 1 }]}>Flujo después de la financiación</Text>
            <Text style={[tipo.caption, { color: c.textSecondary }]}>{TEXTO_MAS_ADELANTE}</Text>
          </View>
          <Text style={[tipo.caption, { color: c.textSecondary }]}>Una vivienda sin dato va al final con «—».</Text>
        </HojaPat>
      ) : null}
    </View>
  );
}

function TarjetaVivienda({ f, base, onPress }: { f: FilaVivienda; base: BasePat; onPress: () => void }) {
  const { tipo } = useEscala();
  const { c } = useTema();
  const pct = textoPorcentaje(f.porcentaje);
  return (
    <Pressable testID={`vivienda-${f.id}`} accessibilityRole="button" accessibilityLabel={`${f.nombre}. Valor ${f.valor.texto}. NOI ${f.noi.texto}. Rentabilidad neta ${f.rentNeta.texto}`}
      onPress={onPress} style={({ pressed }) => [st.tarjeta, { backgroundColor: c.surfacePrimary, borderColor: c.borderDefault, opacity: pressed ? 0.8 : 1 }]}>
      <View style={{ flexDirection: 'row', alignItems: 'flex-start', gap: espacio.s }}>
        <View style={{ flex: 1 }}>
          <Text style={[tipo.bodyEmphasis, { color: c.textPrimary }]}>{f.nombre}</Text>
          {pct && Number(f.porcentaje) !== 100 ? <Text testID={`vivienda-${f.id}-pct`} style={[tipo.caption, { color: c.textSecondary }]}>{pct} tuya{base === 'TOTAL' ? ' · cifras al 100 %' : ''}</Text> : null}
        </View>
        <CifraVista testID={`vivienda-${f.id}-valor`} cifra={f.valor} />
      </View>
      <View style={st.tresDatos}>
        <Dato etiqueta="Neto" texto={DEUDA_POR_VIVIENDA.texto} testID={`vivienda-${f.id}-neto`} atenuado />
        <Dato etiqueta="NOI 12 m" texto={f.noi.texto} etiqueta2={f.noi.etiqueta} testID={`vivienda-${f.id}-noi`} />
        <Dato etiqueta="Rent. neta" texto={f.rentNeta.texto} etiqueta2={f.rentNeta.estado === 'PARCIAL' ? 'parcial' : null} testID={`vivienda-${f.id}-rent`} />
      </View>
      {f.valor.causa || f.noi.causa ? (
        <Text testID={`vivienda-${f.id}-causa`} style={[tipo.caption, { color: c.textSecondary }]}>{[f.valor.causa, f.noi.causa].filter(Boolean).join(' ')}</Text>
      ) : null}
    </Pressable>
  );
}

function Dato(p: { etiqueta: string; texto: string; testID: string; etiqueta2?: string | null; atenuado?: boolean }) {
  const { tipo } = useEscala();
  const { c } = useTema();
  return (
    <View testID={p.testID} style={{ flex: 1, alignItems: 'center', gap: 2 }}>
      <Text style={[tipo.caption, { color: c.textSecondary }]}>{p.etiqueta}</Text>
      <Text testID={`${p.testID}-texto`} numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.7}
        style={[tipo.footnote, { color: p.atenuado ? c.textSecondary : c.textPrimary, fontWeight: '600' }]}>{p.texto}</Text>
      {p.etiqueta2 ? <Text testID={`${p.testID}-etiqueta`} style={[tipo.caption, { color: c.textSecondary }]}>{p.etiqueta2}</Text> : null}
    </View>
  );
}

// ================================================================== B · ficha de vivienda
export type Pestana = 'RESUMEN' | 'RENDIMIENTO' | 'ACTIVIDAD' | 'MAS';
type HojaFicha = null | { h: 'PERIODO' } | { h: 'INDICADOR'; clave: 'BRUTA' | 'NETA' | 'OCUPACION' } | { h: 'OCUPACION' } | { h: 'DATOS' } | { h: 'MES'; pt: PuntoDibujo };

export function FichaViviendaScreen(p: {
  pat: ClientePat;
  hoy: string;
  id: string;
  nombre: string;
  baseInicial: BasePat;
  /** R15: la pestaña con la que se abre (al volver de una gestión, «Más»). */
  pestanaInicial?: Pestana;
  onAtras: () => void;
  onGestionar: (a: AccionGestion) => void;
  /** D2: la gestión de la vivienda (datos y acciones de la antigua ficha) para la pestaña Más. Sin ella, la lista de acciones de E14. */
  gestion?: React.ReactNode;
}) {
  const { tipo } = useEscala();
  const { c } = useTema();
  const inset = useSafeAreaInsets();
  const [pestana, setPestana] = useState<Pestana>(p.pestanaInicial ?? 'RESUMEN');
  const [base, setBase] = useState<BasePat>(p.baseInicial);
  const [periodo, setPeriodo] = useState<Periodo>(() => periodoEsteAnio(p.hoy));
  const { carga, cargar } = useResumen(p.pat, periodo);
  const [hoja, setHoja] = useState<HojaFicha>(null);
  const [serie, setSerie] = useState<Carga<SeriePat> | null>(null);
  const [mes, setMes] = useState<string | null>(null);
  const datos = carga.fase === 'OK' ? carga.datos : null;
  const comp = datos?.neto.componentes?.find((k) => k.tipo === 'PROPIEDAD' && k.id === p.id) ?? null;
  const fila = datos ? filasViviendas(datos.neto, datos.flujos.viviendas, datos.ocupacion.viviendas, base).find((f) => f.id === p.id) ?? null : null;
  const selector = muestraSelectorBase(comp?.porcentaje_propio);
  const baseEf: BasePat = selector ? base : 'MI_PARTE';

  const cargarSerie = async () => {
    setSerie({ fase: 'CARGANDO' });
    const r = await p.pat.series(periodo.desde, sumarDias(periodo.hastaExclusiva, -1), p.id);
    setSerie(r.tipo === 'OK' ? { fase: 'OK', datos: r.datos } : { fase: 'ERROR', mensaje: r.mensaje });
  };
  useEffect(() => setSerie(null), [periodo.desde, periodo.hastaExclusiva]);
  const puntos = serie?.fase === 'OK' ? puntosNoi(serie.datos.puntos, baseEf) : [];
  const f = fila?.flujo ?? null;
  const pct = textoPorcentaje(comp?.porcentaje_propio);
  const fechaVal = (comp?.detalle as { fecha_valoracion?: string } | undefined)?.fecha_valoracion;

  const cambiarPeriodo = (clave: ClavePeriodo) => {
    if (clave === 'ESTE_ANIO') setPeriodo(periodoEsteAnio(p.hoy));
    else if (clave === 'ULTIMOS_12') setPeriodo(periodoUltimos12(p.hoy));
    else setHoja({ h: 'PERIODO' });
  };

  return (
    <View testID="pat-ficha" style={{ flex: 1, backgroundColor: c.background }}>
      <CabeceraNavegacion titulo={p.nombre} atras={{ etiqueta: 'Mis viviendas', onPress: p.onAtras }} testIDAtras="pat-ficha-atras" />
      <ScrollView contentContainerStyle={[ef.cuerpo, { paddingBottom: inset.bottom + espacio.xxl }]}>
        {pct ? (
          <Text testID="pat-ficha-propiedad" style={[tipo.footnote, { color: c.textSecondary, textAlign: 'center' }]}>
            Propiedad: {Number(comp?.porcentaje_propio) === 100 ? '100 % tuya' : `${pct} tuya`}
          </Text>
        ) : null}
        <Segmentado<Pestana>
          opciones={[{ valor: 'RESUMEN', etiqueta: 'Resumen' }, { valor: 'RENDIMIENTO', etiqueta: 'Rendim.' }, { valor: 'ACTIVIDAD', etiqueta: 'Actividad' }, { valor: 'MAS', etiqueta: 'Más' }]}
          unaLinea valor={pestana} onCambiar={setPestana} testIDBase="pat-ficha-pestana" etiquetaGrupo="Pestañas" />
        {selector && pestana !== 'MAS' && pestana !== 'ACTIVIDAD' ? <SelectorBase valor={base} onCambiar={setBase} testIDBase="pat-ficha-base" /> : null}
        {carga.fase !== 'OK' && pestana !== 'MAS' ? <EstadoCarga carga={carga} onReintentar={() => void cargar()} testID="pat-ficha" /> : null}

        {pestana === 'RESUMEN' && datos ? (
          <View testID="pat-ficha-resumen" style={{ gap: espacio.m }}>
            {fila ? (
              <>
                <View style={{ alignItems: 'center', gap: espacio.xs }}>
                  <Text style={[tipo.subheadline, { color: c.textSecondary }]}>Valor actual · {TEXTO_BASE[baseEf]}</Text>
                  <CifraVista testID="pat-ficha-valor" cifra={fila.valor} grande centrada />
                  {fechaVal ? <Text style={[tipo.caption, { color: c.textSecondary }]}>Valoración del {fechaVal.split('-').reverse().join('-')}</Text> : null}
                </View>
                <Tarjeta>
                  <FilaCifra testID="pat-ficha-deuda" etiqueta="Deuda" cifra={DEUDA_POR_VIVIENDA} />
                  <FilaCifra testID="pat-ficha-posicion" etiqueta="Posición neta" cifra={DEUDA_POR_VIVIENDA} ultima
                    nota="La deuda de cada vivienda llegará más adelante. El total de tus deudas está en el resumen." />
                </Tarjeta>
              </>
            ) : (
              <EstadoDato testID="pat-ficha-fuera" estado="NO_DISPONIBLE" detalle="Hoy no tienes parte en esta vivienda." />
            )}
          </View>
        ) : null}

        {pestana === 'RENDIMIENTO' && datos ? (
          <View testID="pat-ficha-rendimiento" style={{ gap: espacio.m }}>
            <Segmentado<ClavePeriodo>
              opciones={[{ valor: 'ESTE_ANIO', etiqueta: 'Este año' }, { valor: 'ULTIMOS_12', etiqueta: 'Últ. 12 meses' }, { valor: 'OTRO', etiqueta: periodo.clave === 'OTRO' ? `${periodo.etiqueta} ▾` : 'Otro ▾' }]}
              valor={periodo.clave} onCambiar={cambiarPeriodo} testIDBase="pat-periodo" etiquetaGrupo="Periodo" />
            <Text testID="pat-periodo-rango" style={[tipo.caption, { color: c.textSecondary, textAlign: 'center' }]}>
              {textoRango({ desde: datos.flujos.desde, hastaExclusiva: datos.flujos.hasta_exclusiva })}
              {datos.flujos.rotulos.includes('HASTA_HOY') ? ' · hasta hoy' : ''}
            </Text>
            {datos.flujos.estado === 'NO_APLICA' ? (
              <EstadoDato testID="pat-rend-no-aplica" estado="NO_DISPONIBLE" detalle={textoMotivo('NO_OBSERVADO')} />
            ) : f ? (
              <>
                <Tarjeta testID="pat-rend-flujos">
                  <FilaCifra testID="pat-rend-rentas" etiqueta="Rentas" cifra={cifraSuma(f.rentas, baseEf)} />
                  <FilaCifra testID="pat-rend-gastos" etiqueta="Gastos operativos" cifra={cifraSuma(f.gastos_operativos, baseEf)} />
                  <FilaCifra testID="pat-rend-noi" etiqueta="NOI" cifra={cifraSuma(f.noi, baseEf)} nota="Rentas menos gastos operativos." />
                  <FilaCifra testID="pat-rend-prestamos" etiqueta="Costes ligados a préstamos" cifra={cifraSuma(f.costes_ligados_a_prestamos, baseEf)} nota="Aparte: no entran en el NOI." />
                  <FilaCifra testID="pat-rend-despues" etiqueta="Después de los préstamos" cifra={DEUDA_POR_VIVIENDA} ultima={!fila?.ocupacion} />
                  {fila?.ocupacion ? (
                    <FilaCifra testID="pat-rend-ocupacion" etiqueta="Ocupación" ultima onPress={() => setHoja({ h: 'OCUPACION' })}
                      cifra={{ ...cifra({ estado: fila.ocupacion.estado, importe: null, motivos: fila.ocupacion.motivos }), texto: fila.ocupacion.valor !== null ? `${textoPorcentaje(fila.ocupacion.valor)}` : SIN_DATO, numero: fila.ocupacion.valor !== null ? Number(fila.ocupacion.valor) : null }} />
                  ) : null}
                </Tarjeta>
                <Text style={[tipo.titleSmall, { color: c.textPrimary }]}>Indicadores</Text>
                <View style={{ flexDirection: 'row', gap: espacio.s }}>
                  <TarjetaIndicador testID="kpi-bruta" titulo="Rent. bruta" pct={fila!.rentBruta} onInfo={() => setHoja({ h: 'INDICADOR', clave: 'BRUTA' })} />
                  <TarjetaIndicador testID="kpi-neta" titulo="Rent. neta" pct={fila!.rentNeta} onInfo={() => setHoja({ h: 'INDICADOR', clave: 'NETA' })} />
                </View>
                <Text style={[tipo.caption, { color: c.textSecondary }]}>Sobre el valor actual, sin anualizar.</Text>
                <Text style={[tipo.titleSmall, { color: c.textPrimary }]}>Gráficas del periodo</Text>
                {serie === null ? (
                  <Pressable testID="pat-ver-graficas" accessibilityRole="button" onPress={() => void cargarSerie()} style={st.filaNav}>
                    <Ionicons name="bar-chart-outline" size={22} color={c.accentText} />
                    <Text style={[tipo.body, { color: c.accentText, flex: 1 }]}>Ver la gráfica del NOI por mes</Text>
                  </Pressable>
                ) : serie.fase !== 'OK' ? (
                  <EstadoCarga carga={serie} onReintentar={() => void cargarSerie()} testID="pat-serie" />
                ) : (
                  <>
                    <BarrasSerie testID="pat-serie-noi" titulo={`NOI por mes · ${TEXTO_BASE[baseEf]}`} puntos={puntos} seleccionado={mes}
                      onTocarMes={(pt) => { setMes(pt.mes); setHoja({ h: 'MES', pt }); }} onVerDatos={() => setHoja({ h: 'DATOS' })} />
                    <FilaCifra testID="pat-serie-deuda" etiqueta="Deuda pendiente por mes" cifra={DEUDA_POR_VIVIENDA} ultima />
                  </>
                )}
              </>
            ) : (
              <EstadoDato testID="pat-rend-sin-flujos" estado="NO_DISPONIBLE" detalle="No fue tuya en este periodo." />
            )}
          </View>
        ) : null}

        {pestana === 'ACTIVIDAD' ? (
          <View testID="pat-ficha-actividad" style={{ gap: espacio.s }}>
            <EstadoDato estado="NO_DISPONIBLE" detalle={textoMotivo('NO_LLEGA_EN_ESTA_LECTURA')} />
            <Text style={[tipo.footnote, { color: c.textSecondary }]}>Los gastos de la vivienda están en Más › Obras y gastos, y todo lo registrado, en Día a día.</Text>
          </View>
        ) : null}

        {pestana === 'MAS' && p.gestion ? (
          <View testID="pat-ficha-mas" style={{ gap: espacio.m }}>{p.gestion}</View>
        ) : null}
        {pestana === 'MAS' && !p.gestion ? (
          <View testID="pat-ficha-mas" style={{ gap: espacio.m }}>
            <Tarjeta>
              {([
                ['EDITAR', 'Editar datos', 'create-outline'],
                ['VALOR', 'Revisar el valor', 'pricetag-outline'],
                ['TITULARIDAD', 'De quién es', 'people-outline'],
                ['LO_INVERTIDO', 'Lo invertido', 'wallet-outline'],
                ['CONTRATOS', 'Contratos', 'document-text-outline'],
                ['FINANCIACION', 'Financiación', 'card-outline'],
              ] as [AccionGestion, string, React.ComponentProps<typeof Ionicons>['name']][]).map(([a, t, ic], i, arr) => (
                <FilaNav key={a} testID={`pat-mas-${a}`} titulo={t} icono={ic} onPress={() => p.onGestionar(a)} ultima={i === arr.length - 1} />
              ))}
            </Tarjeta>
            <Text style={[tipo.footnote, { color: c.textSecondary }]}>Solo lectura</Text>
            <Tarjeta>
              <FilaNav testID="pat-mas-HISTORICO" titulo="Historial de valoraciones" onPress={() => p.onGestionar('HISTORICO')} ultima />
            </Tarjeta>
          </View>
        ) : null}
      </ScrollView>

      {hoja?.h === 'PERIODO' ? <HojaPeriodo hoy={p.hoy} onElegir={(x) => { setPeriodo(x); setHoja(null); }} onCerrar={() => setHoja(null)} /> : null}
      {hoja?.h === 'INDICADOR' && fila ? <HojaIndicador clave={hoja.clave} fila={fila} base={baseEf} periodo={datos ? textoRango({ desde: datos.flujos.desde, hastaExclusiva: datos.flujos.hasta_exclusiva }) : ''} onCerrar={() => setHoja(null)} /> : null}
      {hoja?.h === 'OCUPACION' && fila?.ocupacion ? (
        <HojaPat titulo="Ocupación" testID="hoja-ocupacion" onCerrar={() => setHoja(null)}>
          <CifraVista testID="ocupacion-valor" centrada grande cifra={{ ...cifra({ estado: fila.ocupacion.estado, importe: null, motivos: fila.ocupacion.motivos }), texto: fila.ocupacion.valor !== null ? `${textoPorcentaje(fila.ocupacion.valor)}` : SIN_DATO }} />
          {fila.ocupacion.dias_disponibles !== undefined ? (
            <Text testID="ocupacion-dias" style={[tipo.body, { color: c.textPrimary, textAlign: 'center' }]}>
              {fila.ocupacion.por_habitaciones
                ? `${fila.ocupacion.dias_ocupados} de ${fila.ocupacion.dias_disponibles} días-habitación (${fila.ocupacion.habitaciones} habitaciones)`
                : `${fila.ocupacion.dias_ocupados} de ${fila.ocupacion.dias_disponibles} días`}
            </Text>
          ) : null}
          {fila.ocupacion.dias_sin_confirmar ? (
            <Text testID="ocupacion-sin-confirmar" style={[tipo.footnote, { color: c.textSecondary }]}>{fila.ocupacion.dias_sin_confirmar} días sin confirmar: no cuentan como ocupados.</Text>
          ) : null}
          <Text style={[tipo.caption, { color: c.textSecondary }]}>La ocupación es física: no cambia con Mi parte / Total.</Text>
        </HojaPat>
      ) : null}
      {hoja?.h === 'DATOS' ? (
        <HojaPat titulo="Ver datos · NOI por mes" testID="hoja-datos" onCerrar={() => setHoja(null)}>
          <TablaSerie testID="tabla-noi" puntos={puntos} />
        </HojaPat>
      ) : null}
      {hoja?.h === 'MES' ? (
        <HojaPat titulo={hoja.pt.etiqueta} testID="hoja-mes" onCerrar={() => { setHoja(null); setMes(null); }}>
          <FilaCifra testID="mes-noi" etiqueta="NOI" cifra={hoja.pt.cifra} ultima />
        </HojaPat>
      ) : null}
    </View>
  );
}

function TarjetaIndicador(p: { testID: string; titulo: string; pct: Pct; onInfo: () => void }) {
  const { tipo, importe } = useEscala();
  const { c } = useTema();
  return (
    <View testID={p.testID} style={[st.tarjeta, { flex: 1, backgroundColor: c.surfacePrimary, borderColor: c.borderDefault }]}>
      <View style={{ flexDirection: 'row', alignItems: 'center' }}>
        <Text style={[tipo.footnote, { color: c.textSecondary, flex: 1 }]}>{p.titulo}</Text>
        <Pressable testID={`${p.testID}-info`} accessibilityRole="button" accessibilityLabel={`Qué es ${p.titulo}`} hitSlop={10} onPress={p.onInfo}>
          <Ionicons name="information-circle-outline" size={20} color={c.accentText} />
        </Pressable>
      </View>
      <Text testID={`${p.testID}-texto`} style={[importe.secondary, { color: p.pct.estado === 'MAS_ADELANTE' ? c.textSecondary : c.textPrimary }]}>{p.pct.texto}</Text>
      {p.pct.estado === 'PARCIAL' ? <Text testID={`${p.testID}-parcial`} style={[tipo.caption, { color: c.textSecondary }]}>parcial</Text> : null}
      {p.pct.causa ? <Text testID={`${p.testID}-causa`} style={[tipo.caption, { color: c.textSecondary }]}>{p.pct.causa}</Text> : null}
    </View>
  );
}

/** B7: qué mide, la fórmula con las cifras de esta vivienda, la lectura y el periodo. */
function HojaIndicador(p: { clave: 'BRUTA' | 'NETA' | 'OCUPACION'; fila: FilaVivienda; base: BasePat; periodo: string; onCerrar: () => void }) {
  const { tipo } = useEscala();
  const { c } = useTema();
  const bruta = p.clave === 'BRUTA';
  const num = bruta ? p.fila.rentas : p.fila.noi;
  const pct = bruta ? p.fila.rentBruta : p.fila.rentNeta;
  return (
    <HojaPat titulo={bruta ? 'Rentabilidad bruta' : 'Rentabilidad neta'} testID="hoja-indicador" onCerrar={p.onCerrar}>
      <Text style={[tipo.body, { color: c.textPrimary }]}>
        {bruta ? 'Lo que rinden las rentas sobre el valor actual de la vivienda.' : 'Lo que deja la vivienda (rentas menos gastos operativos, el NOI) sobre su valor actual. Con el valor actual coincide con el «cap rate».'}
      </Text>
      <Text testID="indicador-formula" style={[tipo.body, { color: c.textPrimary }]}>
        {bruta ? 'Rentas' : 'NOI'} ÷ valor actual × 100 = {num.texto} ÷ {p.fila.valor.texto} = {pct.texto}
      </Text>
      <Text style={[tipo.footnote, { color: c.textSecondary }]}>
        {pct.numero === null ? `No se puede calcular. ${pct.causa ?? ''}` : `Por cada 100 € que vale, ${bruta ? 'ha cobrado' : 'le han quedado'} ${pct.texto.replace(' %', ' €')} en el periodo.`}
      </Text>
      <Text style={[tipo.caption, { color: c.textSecondary }]}>Periodo: {p.periodo} · {TEXTO_BASE[p.base]} · sin anualizar.</Text>
    </HojaPat>
  );
}

/** B8: un año completo o entre dos meses completos. El botón dice el periodo que se aplicará. */
function HojaPeriodo(p: { hoy: string; onElegir: (x: Periodo) => void; onCerrar: () => void }) {
  const { tipo } = useEscala();
  const { c } = useTema();
  const anioHoy = Number(p.hoy.slice(0, 4));
  const anios = [anioHoy - 3, anioHoy - 2, anioHoy - 1, anioHoy];
  const meses = Array.from({ length: 24 }, (_, i) => restarMeses(p.hoy, 23 - i).slice(0, 7));
  const [desde, setDesde] = useState<string>(meses[12]);
  const [hasta, setHasta] = useState<string>(meses[23]);
  const entre = periodoEntreMeses(desde, hasta);
  const paso = (m: string, d: -1 | 1) => meses[Math.min(meses.length - 1, Math.max(0, meses.indexOf(m) + d))];
  return (
    <HojaPat titulo="Otro periodo" testID="hoja-periodo" onCerrar={p.onCerrar}>
      <Text style={[tipo.footnote, { color: c.textSecondary }]}>Un año completo</Text>
      <View style={{ flexDirection: 'row', gap: espacio.s, flexWrap: 'wrap' }}>
        {anios.map((a) => (
          <Pressable key={a} testID={`periodo-anio-${a}`} accessibilityRole="button" onPress={() => p.onElegir(periodoAnio(a))} style={[st.botonBase, { borderColor: c.borderStandard }]}>
            <Text style={[tipo.body, { color: c.accentText }]}>{a}</Text>
          </Pressable>
        ))}
      </View>
      <Text style={[tipo.footnote, { color: c.textSecondary }]}>Entre dos meses (completos)</Text>
      {([['Desde', desde, setDesde], ['Hasta', hasta, setHasta]] as const).map(([t, v, set]) => (
        <View key={t} style={{ flexDirection: 'row', alignItems: 'center', gap: espacio.s }}>
          <Text style={[tipo.body, { color: c.textPrimary, width: 64 }]}>{t}</Text>
          <Pressable testID={`periodo-${t}-menos`} accessibilityRole="button" accessibilityLabel={`${t}: mes anterior`} onPress={() => set(paso(v, -1))} style={st.redondo}>
            <Ionicons name="chevron-back" size={18} color={c.accentText} />
          </Pressable>
          <Text testID={`periodo-${t}`} style={[tipo.body, { color: c.textPrimary, flex: 1, textAlign: 'center' }]}>{v}</Text>
          <Pressable testID={`periodo-${t}-mas`} accessibilityRole="button" accessibilityLabel={`${t}: mes siguiente`} onPress={() => set(paso(v, 1))} style={st.redondo}>
            <Ionicons name="chevron-forward" size={18} color={c.accentText} />
          </Pressable>
        </View>
      ))}
      <Pressable testID="periodo-aplicar" accessibilityRole="button" accessibilityState={{ disabled: !entre }} disabled={!entre} onPress={() => entre && p.onElegir(entre)}
        style={[st.botonAplicar, { backgroundColor: entre ? c.accent : c.surfaceSecondary }]}>
        <Text style={[tipo.bodyEmphasis, { color: entre ? c.onAccent : c.textSecondary }]}>{entre ? `Ver ${entre.etiqueta}` : 'El inicio va después del fin'}</Text>
      </Pressable>
    </HojaPat>
  );
}

// ================================================================== C5 · Comparar viviendas
type Metrica = 'NOI' | 'RENT_NETA' | 'OCUPACION';

export function CompararScreen(p: { pat: ClientePat; hoy: string; base: BasePat; onBase: (b: BasePat) => void; onAtras: () => void }) {
  const { tipo } = useEscala();
  const { c } = useTema();
  const inset = useSafeAreaInsets();
  const periodo = useMemo(() => periodoUltimos12(p.hoy), [p.hoy]);
  const { carga, cargar } = useResumen(p.pat, periodo);
  const [metrica, setMetrica] = useState<Metrica>('NOI');
  const datos = carga.fase === 'OK' ? carga.datos : null;
  const filas = datos ? filasViviendas(datos.neto, datos.flujos.viviendas, datos.ocupacion.viviendas, p.base) : [];
  const valor = (f: FilaVivienda): { numero: number | null; texto: string } =>
    metrica === 'NOI' ? f.noi : metrica === 'RENT_NETA' ? f.rentNeta
      : { numero: f.ocupacion?.valor != null ? Number(f.ocupacion.valor) : null, texto: f.ocupacion?.valor != null ? `${textoPorcentaje(f.ocupacion.valor)}` : SIN_DATO };
  const orden = ordenarPor(filas, (f) => valor(f).numero, (f) => f.nombre);
  const max = Math.max(0, ...orden.map((f) => Math.abs(valor(f).numero ?? 0)));
  return (
    <View testID="pat-comparar-pantalla" style={{ flex: 1, backgroundColor: c.background }}>
      <CabeceraNavegacion titulo="Comparar viviendas" atras={{ etiqueta: 'Mis viviendas', onPress: p.onAtras }} testIDAtras="pat-comparar-atras" />
      <ScrollView contentContainerStyle={[ef.cuerpo, { paddingBottom: inset.bottom + espacio.xxl }]}>
        <SelectorBase valor={p.base} onCambiar={p.onBase} testIDBase="pat-comparar-base" />
        <Segmentado<Metrica> opciones={[{ valor: 'NOI', etiqueta: 'NOI' }, { valor: 'RENT_NETA', etiqueta: 'Rent. neta' }, { valor: 'OCUPACION', etiqueta: 'Ocupación' }]}
          valor={metrica} onCambiar={setMetrica} testIDBase="pat-comparar-metrica" etiquetaGrupo="Métrica" />
        <Text testID="pat-comparar-rotulo" style={[tipo.caption, { color: c.textSecondary, textAlign: 'center' }]}>
          {periodo.etiqueta} ({textoRango(periodo)}) · {metrica === 'OCUPACION' ? 'ocupación física' : TEXTO_BASE[p.base]}
        </Text>
        {carga.fase !== 'OK' ? <EstadoCarga carga={carga} onReintentar={() => void cargar()} testID="pat-comparar" /> : null}
        {orden.map((f) => {
          const v = valor(f);
          return (
            <View key={f.id} testID={`comparar-${f.id}`} style={{ gap: 4 }}>
              <View style={{ flexDirection: 'row' }}>
                <Text style={[tipo.body, { color: c.textPrimary, flex: 1 }]}>{f.nombre}</Text>
                <Text testID={`comparar-${f.id}-valor`} style={[tipo.bodyEmphasis, { color: c.textPrimary }]}>{v.texto}</Text>
              </View>
              {v.numero === null ? (
                <Text testID={`comparar-${f.id}-sin-dato`} style={[tipo.caption, { color: c.textSecondary }]}>Sin dato: va al final.</Text>
              ) : (
                <View style={{ height: 8, borderRadius: radio.xs, backgroundColor: c.surfaceSecondary }}>
                  <View style={{ width: `${max === 0 ? 0 : (Math.abs(v.numero) / max) * 100}%`, height: 8, borderRadius: radio.xs, backgroundColor: v.numero < 0 ? c.critical : c.accent }} />
                </View>
              )}
              {f.ocupacion && f.ocupacion.estado === 'NO_APLICA' ? <Text style={[tipo.caption, { color: c.textSecondary }]}>{textoMotivo('VENTANA_VACIA')}</Text> : null}
            </View>
          );
        })}
        {orden.length > 0 ? (
          <Tarjeta testID="pat-comparar-tabla">
            {orden.map((f, i) => (
              <View key={f.id} style={[st.filaTabla, i < orden.length - 1 && { borderBottomColor: c.borderDefault, borderBottomWidth: StyleSheet.hairlineWidth }]}>
                <Text style={[tipo.footnote, { color: c.textPrimary, flex: 1.4 }]}>{f.nombre}</Text>
                <Text style={[tipo.footnote, { color: c.textPrimary, flex: 1, textAlign: 'right' }]}>{f.noi.texto}</Text>
                <Text style={[tipo.footnote, { color: c.textPrimary, flex: 0.8, textAlign: 'right' }]}>{f.rentNeta.texto}</Text>
                <Text style={[tipo.footnote, { color: c.textPrimary, flex: 0.8, textAlign: 'right' }]}>{f.ocupacion?.valor != null ? textoPorcentaje(f.ocupacion.valor) : SIN_DATO}</Text>
              </View>
            ))}
          </Tarjeta>
        ) : null}
      </ScrollView>
    </View>
  );
}

// ================================================================== C4 · Evolución
export function EvolucionScreen(p: { pat: ClientePat; hoy: string; base: BasePat; onBase: (b: BasePat) => void; onAtras: () => void }) {
  const { tipo } = useEscala();
  const { c } = useTema();
  const inset = useSafeAreaInsets();
  const desde = `${restarMeses(p.hoy, 11).slice(0, 7)}-01`;
  const [carga, setCarga] = useState<Carga<SeriePat>>({ fase: 'CARGANDO' });
  const [hoja, setHoja] = useState<null | 'NETO' | 'NOI' | { pt: PuntoDibujo; que: string }>(null);
  const cargar = useCallback(async () => {
    setCarga({ fase: 'CARGANDO' });
    const r = await p.pat.series(desde, p.hoy);
    setCarga(r.tipo === 'OK' ? { fase: 'OK', datos: r.datos } : { fase: 'ERROR', mensaje: r.mensaje });
  }, [p.pat, desde, p.hoy]);
  useEffect(() => {
    void cargar();
  }, [cargar]);
  const neto = carga.fase === 'OK' ? puntosNeto(carga.datos.puntos, p.base) : [];
  const noi = carga.fase === 'OK' ? puntosNoi(carga.datos.puntos, p.base) : [];
  return (
    <View testID="pat-evolucion-pantalla" style={{ flex: 1, backgroundColor: c.background }}>
      <CabeceraNavegacion titulo="Evolución" atras={{ etiqueta: 'Patrimonio', onPress: p.onAtras }} testIDAtras="pat-evolucion-atras" />
      <ScrollView contentContainerStyle={[ef.cuerpo, { paddingBottom: inset.bottom + espacio.xxl }]}>
        <SelectorBase valor={p.base} onCambiar={p.onBase} testIDBase="pat-evolucion-base" />
        {carga.fase !== 'OK' ? <EstadoCarga carga={carga} onReintentar={() => void cargar()} testID="pat-evolucion" /> : null}
        {carga.fase === 'OK' ? (
          <>
            <BarrasSerie testID="serie-neto" titulo={`Patrimonio neto al cierre de cada mes · ${TEXTO_BASE[p.base]}`} puntos={neto}
              onTocarMes={(pt) => setHoja({ pt, que: 'Patrimonio neto' })} onVerDatos={() => setHoja('NETO')} />
            <BarrasSerie testID="serie-noi" titulo={`NOI de tus viviendas por mes · ${TEXTO_BASE[p.base]}`} puntos={noi}
              onTocarMes={(pt) => setHoja({ pt, que: 'NOI' })} onVerDatos={() => setHoja('NOI')} />
            <Text testID="serie-reglas" style={[tipo.caption, { color: c.textSecondary }]}>Reglas: {carga.datos.reglas}.</Text>
          </>
        ) : null}
      </ScrollView>
      {hoja === 'NETO' || hoja === 'NOI' ? (
        <HojaPat titulo={`Ver datos · ${hoja === 'NETO' ? 'Patrimonio neto' : 'NOI'}`} testID="hoja-datos-evolucion" onCerrar={() => setHoja(null)}>
          <TablaSerie testID={`tabla-${hoja.toLowerCase()}`} puntos={hoja === 'NETO' ? neto : noi} />
        </HojaPat>
      ) : null}
      {hoja && typeof hoja === 'object' ? (
        <HojaPat titulo={hoja.pt.etiqueta} testID="hoja-mes-evolucion" onCerrar={() => setHoja(null)}>
          <FilaCifra testID="mes-evolucion" etiqueta={hoja.que} cifra={hoja.pt.cifra} ultima />
        </HojaPat>
      ) : null}
    </View>
  );
}

const st = StyleSheet.create({
  filaNav: { flexDirection: 'row', alignItems: 'center', gap: espacio.m, minHeight: TACTIL_MIN + 8 },
  tarjeta: { borderRadius: radio.l, borderWidth: StyleSheet.hairlineWidth, padding: espacio.m, gap: espacio.s },
  tresDatos: { flexDirection: 'row', gap: espacio.s },
  botonBase: { flex: 1, minHeight: TACTIL_MIN, borderRadius: radio.m, borderWidth: 1, alignItems: 'center', justifyContent: 'center', paddingHorizontal: espacio.s },
  redondo: { width: TACTIL_MIN, height: TACTIL_MIN, borderRadius: TACTIL_MIN / 2, borderWidth: StyleSheet.hairlineWidth, alignItems: 'center', justifyContent: 'center' },
  botonAplicar: { minHeight: 52, borderRadius: radio.m, alignItems: 'center', justifyContent: 'center' },
  filaTabla: { flexDirection: 'row', alignItems: 'center', gap: espacio.s, minHeight: TACTIL_MIN, paddingHorizontal: espacio.m },
});
