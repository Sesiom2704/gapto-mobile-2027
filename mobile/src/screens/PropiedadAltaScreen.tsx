// ============================================================
// GAPTO MOBILE 2027
// Fichero: PropiedadAltaScreen.tsx
// Ruta: mobile/src/screens/PropiedadAltaScreen.tsx
// Descripción: Alta de propiedad (F06-01 B1 · C-PROP-01; lámina F06-01 v0.9 A1–A3, desde Patrimonio «+»). Tarea inmersiva en tres pasos: A1 Datos (solo nombre y tipo obligatorios, tipo sin preseleccionar, fecha de adquisición opcional con «No la sé», «Más datos» plegados; garaje y trastero «No lo sé» = desconocido), A2 ¿De quién es? (cuatro modos, suma exacta del 100 %, «Desde» propuesta con la adquisición si se conoce) y A3 «Propiedad guardada» con los tres caminos (M-1): registrar la compra y la compra histórica llegan con B2 y aparecen como no disponibles; «Más tarde» deja el coste «no disponible». La `intencion_id` se sella al abrir: un reintento tras un resultado indeterminado reutiliza la MISMA (replay idéntico, sin duplicar). Sin dirección (B5 fuera de B1).
// Versión: 0.1.0 (F06 Lote 12 · B1 Propiedad, N1)
// Versión: 0.2.0 (F06 T1 UX-1 · M-07, DM-06: la fecha usa el componente único `CampoFecha` (chips, campo dd/mm/aaaa con máscara y calendario en JS); se conservan el estado, las reglas de cada campo, los testID y los textos de validación; adquisición con «No la sé» como opción del componente; vacía = desconocida).
// Versión: 0.4.0 (F06 T2-F06 · B1-R (L-01/L-01b), mandato §4.2 y §4.4): (N3 dentro del N1, Q-B1R-06) avisos A1 («Desde» posterior a la adquisición conocida, con «Usar la fecha de adquisición», que rellena «Desde») y A2 (adquisición «No la sé» con un modo con titularidad) bajo el editor de titularidad, solo presentación: no cambian el DTO, el valor por defecto ni el contrato del alta. (L-01b) Cota «Desde» ≤ hoy: con «Desde» futuro no se puede guardar y se muestra el mismo texto que el servidor (FECHA_FUTURA). Prop opcional `ahora` (por defecto, el reloj del dispositivo).
// Versión: 0.3.0 (F06 LOTE30 punto 1 a, observación de Moisés en ENV-DEV e1d2386; N3 de cliente): A3 dejaba «Registrar la compra» como no disponible («Llega con la compra»), resto de B1 cuando B2 aún no existía. Con `onRegistrarCompra` la fila es pulsable y abre la compra de B2 (CompraScreen) sobre la propiedad recién creada. «La compré hace tiempo» sigue sin estar en la app: queda como no disponible y un texto explica por qué y qué hacer. Nada más cambia.
// Versión: 0.5.0 (F06 T6 · tandas 2-3, REG-PASOS v0.5 A4): barra de pasos común («Datos», «¿De quién?»; la pantalla «Propiedad guardada» no es paso) en lugar del texto «Paso N de 2»; botones `BotonesPaso` («Continuar: ¿De quién es?» a todo el ancho; luego «‹ Atrás» y «Guardar»), con «Falta: …» en ámbar y la misma regla. Mismos testID del avance y del guardado; sin cambio de payload.
// Versión: 0.6.0 (F06 T6 · cola del 27-11, 8b; mejora general de las pruebas del iPhone del 27-11): salir con datos introducidos (Cancelar, Atrás o cerrar) pregunta «¿Descartar cambios?» («Descartar» / «Seguir editando») con `usarCambiosSinGuardar`, como Terceros, Preferencias y Categorías; sin datos, sale sin preguntar.
// Versión: 0.7.0 (F06 T6 · 8b, W1′ de ADENDA_06; checklist B de Moisés, B7/B9–B11 KO por formato): salir con cambios muestra el panel de gasto e ingreso, «¿Descartar esta propiedad?» con «Seguir aquí» / «Salir», arriba y con el teclado cerrado.
// Versión: 0.7.1 (ADENDA_13 C; AJ-SET-APA-04): `tipo`/`importe`/`escalarTexto` se leen con useEscala() (escala del proveedor, no global); migración mecánica, sin cambio de tamaños.
// Versión: 0.8.0 (F06 1220 INTEG11 · decisión 17bf punto 2): los botones del asistente pasan a un pie fijo (`PieFijo` de components/FichaPestanas): «Continuar: ¿De quién es?» en el paso 1 y «‹ Atrás» + «Crear» (antes «Guardar») en el paso 2; mismos testID, mismas reglas y payload; el contenido deja de margen el alto medido del pie. Sin selector de pestañas (la propiedad nueva no existe todavía).
// Versión: 0.9.0 (F06 1221 UI-1221B T1 · 17bk N6, corrección de Moisés): el aviso al descartar pasa al formato de Nuevo gasto: el panel «¿Descartar esta propiedad? Los datos introducidos se perderán.» («Seguir aquí» / «Salir», testIDs `confirmar-salida`/`seguir`/`descartar`) va al principio del contenido, como en el alta de gasto, y no como capa superior. Mismas reglas: sin datos sale sin preguntar; «Seguir aquí» no cierra ni pierde nada; «Salir» cierra con null.
// ============================================================

import { Ionicons } from '@expo/vector-icons';
import React, { useEffect, useRef, useState } from 'react';
import { Pressable, ScrollView, StyleSheet, Text, View, type ScrollViewInstance } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import type { ClienteApi } from '../api/cliente';
import type { ClientePropiedades, VistaPropiedad } from '../api/propiedades';
import { BotonPrimario, BotonTexto, EstadoDato } from '../components/Basicos';
import { OpcionBotonA } from '../components/OpcionesBotonA';
import { CampoFecha } from '../components/CampoFecha';
import { AvisoCaja, CabeceraTarea, Caja, Campo, CampoTexto, estilosFormulario as ef } from '../components/Formulario';
import { BarraPasos, BotonesPaso, estadosPasos, tituloAvance } from '../components/FormAgil';
import { EditorTitularidad } from '../components/Titularidad';
import { usarCambiosSinGuardar } from '../components/CambiosSinGuardar';
import { PieFijo, usarAltoPie } from '../components/FichaPestanas';
import { ddmmaaaaAIso, isoLocal } from '../domain/fechas';
import { avisoA1, avisoA2, desdeFuturo, TEXTO_DESDE_FUTURO } from '../domain/inicio_titularidad';
import {
  datosWire,
  faltaDatos,
  faltaTitularidad,
  FORM_DATOS_VACIO,
  FormDatos,
  FormTitularidad,
  TEXTO_INDETERMINADO_PROP,
  textoErrorB1,
  TIPOS_PROPIEDAD,
  titularidadWire,
  TriEstado,
} from '../domain/propiedad';
import { useEscala, useTema } from '../theme/tema';
import { espacio, radio, TACTIL_MIN } from '../theme/tokens';

type Paso = 'DATOS' | 'TITULARIDAD' | 'GUARDADA';
/** Tandas 2-3: los dos pasos de la barra (la pantalla «Propiedad guardada» no cuenta). */
export const PASOS_ALTA_PROPIEDAD = ['Datos', '¿De quién?'];

/** A3: por qué «La compré hace tiempo» no se puede elegir y qué hacer mientras tanto (lenguaje sencillo). */
export const TEXTO_HISTORICA_NO_DISPONIBLE =
  '«La compré hace tiempo» todavía no está en la app. Puedes registrar la compra con su precio y la fecha de la escritura, ahora o más tarde desde la ficha de la propiedad.';

export function PropiedadAltaScreen(p: {
  cliente: ClienteApi;
  propiedades: ClientePropiedades;
  nuevoId: () => string;
  onCerrar: (creada: VistaPropiedad | null) => void;
  /** A3 · «Registrar la compra»: abre la compra de B2 sobre la propiedad recién creada. Sin ella, la fila queda como no disponible. */
  onRegistrarCompra?: (creada: VistaPropiedad) => void;
  /** B1-R (L-01b): reloj para la cota «Desde» ≤ hoy (por defecto, el del dispositivo). */
  ahora?: () => Date;
}) {
  const { tipo } = useEscala();
  const { c } = useTema();
  const inset = useSafeAreaInsets();
  const [paso, setPaso] = useState<Paso>('DATOS');
  const [datos, setDatos] = useState<FormDatos>(FORM_DATOS_VACIO);
  const [masDatos, setMasDatos] = useState(false);
  const [tit, setTit] = useState<FormTitularidad>({ modo: null, partes: [], desde: '' });
  const [aviso, setAviso] = useState<AvisoCaja>(null);
  const [ocupado, setOcupado] = useState(false);
  const [creada, setCreada] = useState<VistaPropiedad | null>(null);
  /** Identidad del alta, sellada al abrir: el reintento usa la MISMA (C-PROP-01: intencion_id = entidades.id). */
  const idAlta = useRef<string>(p.nuevoId());
  const claves = useRef(0);
  const nuevaClave = () => `p${++claves.current}`;
  // 8b: datos del alta (no el paso ni los avisos) para «¿Descartar cambios?».
  const pie = usarAltoPie();
  const salida = usarCambiosSinGuardar(paso !== 'GUARDADA', { datos, tit }, undefined, 'esta propiedad', true);
  const scrollRef = useRef<ScrollViewInstance | null>(null);
  useEffect(() => {
    if (salida.preguntando) scrollRef.current?.scrollTo({ y: 0, animated: false });
  }, [salida.preguntando]);

  const faltasDatos = faltaDatos(datos);
  const adquisicion = datos.adquisicion.trim() ? ddmmaaaaAIso(datos.adquisicion) : null;
  const desdeIso = tit.desde.trim() ? ddmmaaaaAIso(tit.desde.trim()) : null;
  const futuro = tit.modo !== null && tit.modo !== 'DESCONOCIDA' && desdeFuturo(desdeIso, isoLocal((p.ahora ?? (() => new Date()))()));
  const faltasTit = faltaTitularidad(tit, adquisicion);
  const textoA1 = tit.modo !== null && tit.modo !== 'DESCONOCIDA' ? avisoA1(adquisicion, desdeIso) : null;
  const textoA2 = avisoA2(adquisicion, tit.modo);

  const continuarDatos = () => {
    if (faltasDatos.length > 0) return;
    // «Desde» se propone con la adquisición si se conoce (lámina A2: «fecha de adquisición»), a la vista y editable.
    if (!tit.desde.trim() && datos.adquisicion.trim()) setTit({ ...tit, desde: datos.adquisicion.trim() });
    setPaso('TITULARIDAD');
  };

  const guardar = async () => {
    if (ocupado || faltasTit.length > 0 || faltasDatos.length > 0 || futuro) return;
    setOcupado(true);
    setAviso(null);
    const r = await p.propiedades.altaPropiedad({ intencion_id: idAlta.current, ...datosWire(datos), titularidad: titularidadWire(tit) });
    setOcupado(false);
    if (r.tipo === 'OK') {
      setCreada(r.datos.propiedad);
      return setPaso('GUARDADA');
    }
    if (r.tipo === 'INDETERMINADO') return setAviso({ tipo: 'AVISO', texto: `${TEXTO_INDETERMINADO_PROP} Si vuelves a guardar sin cambiar nada, no se duplicará.` });
    setAviso({ tipo: 'AVISO', texto: textoErrorB1(r.codigo, r.mensaje) });
  };

  if (paso === 'GUARDADA' && creada) {
    return (
      <View testID="prop-alta-guardada" style={[StyleSheet.absoluteFill, { backgroundColor: c.background }]}>
        <CabeceraTarea titulo="Nueva propiedad" testIDCancelar="prop-alta-cerrar" onCancelar={() => p.onCerrar(creada)} />
        <ScrollView contentContainerStyle={[ef.cuerpo, { paddingBottom: inset.bottom + espacio.xxl }]}>
          <Text accessibilityRole="header" style={[tipo.titleMedium, { color: c.textPrimary }]}>Propiedad guardada</Text>
          <Text testID="prop-alta-guardada-texto" style={[tipo.body, { color: c.textPrimary }]}>{`«${creada.nombre}» ya está guardada.`}</Text>
          <Text style={[tipo.body, { color: c.textSecondary }]}>¿Quieres registrar ahora cómo la compraste?</Text>
          {p.onRegistrarCompra ? (
            <Pressable testID="prop-alta-camino-compra" accessibilityRole="button" accessibilityLabel="Registrar la compra. Precio, cómo se pagó y gastos (impuestos, notaría…)"
              onPress={() => p.onRegistrarCompra!(creada)}
              style={({ pressed }) => [s.camino, { borderColor: c.borderDefault, backgroundColor: c.surfacePrimary, opacity: pressed ? 0.7 : 1 }]}>
              <View style={{ flex: 1, gap: 2 }}>
                <Text style={[tipo.body, { color: c.textPrimary }]}>Registrar la compra</Text>
                <Text style={[tipo.caption, { color: c.textSecondary }]}>Precio, cómo se pagó y gastos (impuestos, notaría…)</Text>
              </View>
              <Ionicons name="chevron-forward" size={18} color={c.textSecondary} />
            </Pressable>
          ) : null}
          {[
            ...(p.onRegistrarCompra ? [] : [['compra', 'Registrar la compra', 'Precio, cómo se pagó y gastos (impuestos, notaría…)']]),
            ['historica', 'La compré hace tiempo', 'Anota el importe total sin detalle de pagos'],
          ].map(([k, t, d]) => (
            <View key={k} testID={`prop-alta-camino-${k}`} accessibilityState={{ disabled: true }} style={[s.camino, { borderColor: c.borderDefault, backgroundColor: c.surfacePrimary }]}>
              <View style={{ flex: 1, gap: 2 }}>
                <Text style={[tipo.body, { color: c.textSecondary }]}>{t}</Text>
                <Text style={[tipo.caption, { color: c.textSecondary }]}>{d}</Text>
              </View>
              <EstadoDato estado="NO_DISPONIBLE" detalle="Aún no está en la app" />
            </View>
          ))}
          <Text testID="prop-alta-historica-nota" style={[tipo.footnote, { color: c.textSecondary }]}>{TEXTO_HISTORICA_NO_DISPONIBLE}</Text>
          <View testID="prop-alta-camino-tarde" style={[s.camino, { borderColor: c.accent, backgroundColor: c.accentSurface }]}>
            <Ionicons name="radio-button-on" size={20} color={c.accentText} />
            <View style={{ flex: 1, gap: 2 }}>
              <Text style={[tipo.body, { color: c.textPrimary, fontWeight: '600' }]}>Más tarde</Text>
              <Text style={[tipo.caption, { color: c.textSecondary }]}>El coste quedará «no disponible»</Text>
            </View>
          </View>
          <Text style={[tipo.footnote, { color: c.textSecondary }]}>El valor de mercado o de tasación se añade aparte, en «Revisar valor».</Text>
          <BotonPrimario testID="prop-alta-continuar-final" titulo="Continuar" onPress={() => p.onCerrar(creada)} />
        </ScrollView>
      </View>
    );
  }

  const enDatos = paso === 'DATOS';
  return (
    <View testID="prop-alta" style={[StyleSheet.absoluteFill, { backgroundColor: c.background }]}>
      {enDatos ? (
        <CabeceraTarea titulo="Nueva propiedad" testIDCancelar="prop-alta-cancelar" onCancelar={() => salida.salir(() => p.onCerrar(null))} />
      ) : (
        <CabeceraAtras titulo="Nueva propiedad" onAtras={() => setPaso('DATOS')} />
      )}
      <ScrollView ref={scrollRef} contentContainerStyle={[ef.cuerpo, { paddingBottom: Math.max(pie.alto, espacio.xl) }]} keyboardShouldPersistTaps="handled">
        {/* 17bk N6: el aviso de Nuevo gasto («Seguir aquí» / «Salir»), al principio del contenido. */}
        {salida.panelEnLinea}
        {/* Tandas 2-3 (REG-PASOS A4): la barra común sustituye al texto «Paso 1 de 2 · Datos»; la pantalla final no es paso. */}
        <BarraPasos testID="prop-alta-paso" nombres={PASOS_ALTA_PROPIEDAD}
          estados={estadosPasos(2, enDatos ? 0 : 1, enDatos ? 0 : 1, [faltasDatos.length === 0, faltasTit.length === 0 && !futuro])}
          onIrA={(j) => { if (j === 0) setPaso('DATOS'); }} />
        {aviso ? <Caja testID="prop-alta-aviso" aviso={aviso} /> : null}
        {enDatos ? (
          <>
            <CamposDatos f={datos} onCambiar={setDatos} masDatos={masDatos} onMasDatos={() => setMasDatos(!masDatos)} prefijo="prop-alta" />
          </>
        ) : (
          <>
            <EditorTitularidad cliente={p.cliente} form={tit} onCambiar={setTit} nuevaClave={nuevaClave} ayudaDesde={adquisicion ? 'fecha de adquisición' : undefined} />
            {textoA1 ? (
              <View testID="prop-alta-aviso-a1" style={{ gap: espacio.xs }}>
                <Text testID="prop-alta-aviso-a1-texto" style={[tipo.footnote, { color: c.warningText }]}>{textoA1}</Text>
                <BotonTexto testID="prop-alta-usar-adquisicion" titulo="Usar la fecha de adquisición" onPress={() => setTit({ ...tit, desde: datos.adquisicion.trim() })} />
              </View>
            ) : null}
            {textoA2 ? <Text testID="prop-alta-aviso-a2" style={[tipo.footnote, { color: c.textSecondary }]}>{textoA2}</Text> : null}
            {futuro ? <Text testID="prop-alta-desde-futuro" style={[tipo.footnote, { color: c.warningText }]}>{TEXTO_DESDE_FUTURO}</Text> : null}
          </>
        )}
      </ScrollView>
      {/* 17bf punto 2: pie fijo (paso 1 «Continuar», paso 2 «Crear»); el contenido deja de margen el alto medido del pie. */}
      <PieFijo testID="prop-alta-pie" onLayout={pie.onLayout}>
        {enDatos ? (
          <BotonesPaso testIDAvance="prop-alta-continuar" titulo={tituloAvance('¿De quién es?', 'Guardar')} deshabilitado={faltasDatos.length > 0}
            onAvance={continuarDatos} testIDFaltas="prop-alta-falta" textoFalta={faltasDatos.length > 0 ? `Falta: ${faltasDatos.join(', ')}` : null} />
        ) : (
          <BotonesPaso testIDAvance="prop-alta-guardar" titulo={tituloAvance(null, 'Crear')} cargando={ocupado}
            deshabilitado={faltasTit.length > 0 || futuro} onAvance={() => void guardar()}
            testIDAtras="prop-alta-paso-atras" onAtras={() => setPaso('DATOS')}
            testIDFaltas="prop-alta-falta-tit" textoFalta={faltasTit.length > 0 ? `Falta: ${faltasTit.join(', ')}` : null} />
        )}
      </PieFijo>
    </View>
  );
}

/** Cabecera de un paso posterior de una tarea: «‹ Atrás» · título. */
export function CabeceraAtras(p: { titulo: string; onAtras: () => void; etiqueta?: string; testID?: string; derecha?: React.ReactNode }) {
  const { tipo } = useEscala();
  const { c } = useTema();
  const inset = useSafeAreaInsets();
  return (
    <View style={[s.cab, { paddingTop: inset.top + espacio.s, borderBottomColor: c.borderDefault }]}>
      <Pressable testID={p.testID ?? 'prop-atras'} accessibilityRole="button" accessibilityLabel={`Atrás: ${p.etiqueta ?? 'Atrás'}`} hitSlop={8} onPress={p.onAtras} style={s.atras}>
        <Ionicons name="chevron-back" size={18} color={c.accentText} />
        <Text style={[tipo.body, { color: c.accentText }]}>{p.etiqueta ?? 'Atrás'}</Text>
      </Pressable>
      <Text accessibilityRole="header" numberOfLines={1} style={[tipo.titleSmall, { color: c.textPrimary, flexShrink: 1 }]}>{p.titulo}</Text>
      <View style={{ minWidth: 72, alignItems: 'flex-end' }}>{p.derecha}</View>
    </View>
  );
}

/** Campos de datos de la propiedad (A1 y edición D3). «Más datos» pliega superficies, habitaciones, baños, garaje y trastero. */
export function CamposDatos(p: { f: FormDatos; onCambiar: (f: FormDatos) => void; masDatos: boolean; onMasDatos: () => void; prefijo: string; edicion?: boolean }) {
  const { tipo } = useEscala();
  const { c } = useTema();
  const f = p.f;
  const set = (x: Partial<FormDatos>) => p.onCambiar({ ...f, ...x });
  const sinFecha = !f.adquisicion.trim();
  return (
    <>
      <Campo etiqueta="Nombre">
        <CampoTexto testID={`${p.prefijo}-nombre`} etiqueta="Nombre" marcador="Ej.: Piso Calle Mayor" valor={f.nombre} maximo={160} onCambiar={(t) => set({ nombre: t })} />
      </Campo>
      <Campo etiqueta="Tipo">
        <View style={ef.chips}>
          {TIPOS_PROPIEDAD.map((t) => (
            <OpcionBotonA key={t.valor} testID={`${p.prefijo}-tipo-${t.valor}`} etiqueta={t.etiqueta} seleccionado={f.tipo === t.valor} onPress={() => set({ tipo: t.valor })} />
          ))}
        </View>
      </Campo>
      <Campo etiqueta="Fecha de adquisición" opcional>
        <CampoFecha
          testID={`${p.prefijo}-adquisicion`}
          etiqueta="Fecha de adquisición"
          texto={f.adquisicion}
          onTexto={(t) => set({ adquisicion: t })}
          opciones={[{ testID: `${p.prefijo}-adquisicion-nolase`, etiqueta: 'No la sé', seleccionado: sinFecha, onPress: () => set({ adquisicion: '' }) }]}
        />
      </Campo>
      <Pressable testID={`${p.prefijo}-mas-datos`} accessibilityRole="button" accessibilityState={{ expanded: p.masDatos }} onPress={p.onMasDatos} style={[s.mas, { borderColor: c.borderDefault, backgroundColor: c.surfacePrimary }]}>
        <View style={{ flex: 1 }}>
          <Text style={[tipo.body, { color: c.textPrimary }]}>Más datos</Text>
          <Text style={[tipo.caption, { color: c.textSecondary }]}>Superficies, habitaciones, baños, garaje, trastero</Text>
        </View>
        <Ionicons name={p.masDatos ? 'chevron-down' : 'chevron-forward'} size={18} color={c.textSecondary} />
      </Pressable>
      {p.masDatos ? (
        <View testID={`${p.prefijo}-mas-datos-cuerpo`} style={{ gap: espacio.l }}>
          <Campo etiqueta="Superficie útil (m²)" opcional>
            <CampoTexto testID={`${p.prefijo}-superficie`} etiqueta="Superficie útil" marcador="Ej.: 72,40" valor={f.superficie} onCambiar={(t) => set({ superficie: t })} />
          </Campo>
          <Campo etiqueta="Superficie construida (m²)" opcional>
            <CampoTexto testID={`${p.prefijo}-construida`} etiqueta="Superficie construida" marcador="Ej.: 85,00" valor={f.superficieConstruida} onCambiar={(t) => set({ superficieConstruida: t })} />
          </Campo>
          <View style={{ flexDirection: 'row', gap: espacio.m }}>
            <View style={{ flex: 1 }}>
              <Campo etiqueta="Habitaciones" opcional>
                <CampoTexto testID={`${p.prefijo}-habitaciones`} etiqueta="Habitaciones" marcador="—" valor={f.habitaciones} onCambiar={(t) => set({ habitaciones: t })} />
              </Campo>
            </View>
            <View style={{ flex: 1 }}>
              <Campo etiqueta="Baños" opcional>
                <CampoTexto testID={`${p.prefijo}-banos`} etiqueta="Baños" marcador="—" valor={f.banos} onCambiar={(t) => set({ banos: t })} />
              </Campo>
            </View>
          </View>
          <TriCampo etiqueta="Garaje" valor={f.garaje} onCambiar={(v) => set({ garaje: v })} testID={`${p.prefijo}-garaje`} />
          <TriCampo etiqueta="Trastero" valor={f.trastero} onCambiar={(v) => set({ trastero: v })} testID={`${p.prefijo}-trastero`} />
          {p.edicion ? (
            <Campo etiqueta="Referencia catastral" opcional>
              <CampoTexto testID={`${p.prefijo}-catastral`} etiqueta="Referencia catastral" marcador="20 caracteres" valor={f.referenciaCatastral} maximo={50} onCambiar={(t) => set({ referenciaCatastral: t })} />
            </Campo>
          ) : null}
        </View>
      ) : null}
    </>
  );
}

/** Sí / No / No lo sé: «No lo sé» se guarda como desconocido (null), no como «No». */
function TriCampo(p: { etiqueta: string; valor: TriEstado; onCambiar: (v: TriEstado) => void; testID: string }) {
  return (
    <Campo etiqueta={p.etiqueta} opcional>
      <View style={ef.chips}>
        {([[true, 'Sí'], [false, 'No'], [null, 'No lo sé']] as const).map(([v, e]) => (
          <OpcionBotonA key={e} testID={`${p.testID}-${v === null ? 'nolose' : v ? 'si' : 'no'}`} etiqueta={e} seleccionado={p.valor === v} onPress={() => p.onCambiar(v)} />
        ))}
      </View>
    </Campo>
  );
}

const s = StyleSheet.create({
  camino: { flexDirection: 'row', alignItems: 'center', gap: espacio.m, borderWidth: 1, borderRadius: radio.m, padding: espacio.m, minHeight: TACTIL_MIN + 8 },
  mas: { flexDirection: 'row', alignItems: 'center', gap: espacio.m, borderWidth: 1, borderRadius: radio.m, padding: espacio.m, minHeight: TACTIL_MIN + 8 },
  cab: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', paddingHorizontal: espacio.l, paddingBottom: espacio.s, borderBottomWidth: StyleSheet.hairlineWidth, gap: espacio.s },
  atras: { flexDirection: 'row', alignItems: 'center', minHeight: TACTIL_MIN, minWidth: 72 },
});
