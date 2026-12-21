// ============================================================
// GAPTO MOBILE 2027
// Fichero: FichaPestanas.tsx
// Ruta: mobile/src/components/FichaPestanas.tsx
// Descripción: Piezas comunes del patrón de fichas con pestañas (decisiones 17bd y 17bf; lámina 17be v0.1): selector de pestañas (`Segmentado` con `pestanas` y `unaLinea`: una fila con letra normal, 2×2 con letra grande según `unaFilaLegible`, 17av) con punto ámbar opcional en la primera pestaña, nota «Tienes cambios sin guardar en <pestaña> · Ir a <pestaña>» y pie fijo con el botón principal. Creado mínimo por cand/1220-PROP y unificado en INTEG11: lo usan la ficha de propiedad y la de tercero. El punto va siempre con texto: la nota visible y la etiqueta accesible «cambios sin guardar» (nunca solo color). `usarAltoPie` mide el pie para que el contenido desplazable deje un margen inferior igual a su alto.
// Versión: 0.1.0 (F06 1220 PROP · decisión 17bf)
// Versión: 0.2.0 (F06 1220 INTEG11 · decisión 17bf): `PieFijo` admite `children` (pie del alta de propiedad con `BotonesPaso`); unificado con la ficha de tercero (TercerosAjustesScreen lo usa); `NotaSinGuardar` admite `testIDIr`; `SelectorPestanas` acepta `opciones` solo lectura; sin otro cambio.
// Versión: 0.3.0 (F06 1221 PIES-FIJOS-17bf): `PieFijo` admite `textoFalta` / `testIDFalta` («Falta: …» dentro del pie, bajo el botón) para los formularios de una pantalla (Plantillas, Nueva cuenta, Editar cuenta); sin otro cambio.
// Versión: 0.4.0 (F06 1221 PEST-4 · decisiones 17bp-b y 17bq-4): `SelectorPestanas` con 4 o más pestañas sigue la regla de `domain/pestanas_regla`: una fila, todas del mismo ancho, texto a 12 px con puntos suspensivos si no cabe; con letra grande, 2×2. Con 2 o 3 pestañas, sin cambios (mismos testID, roles y punto).
// ============================================================

import React, { useState } from 'react';
import { Pressable, StyleSheet, Text, useWindowDimensions, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { modoPestanas, TAMANO_PESTANA_FILA } from '../domain/pestanas_regla';
import { useEscala, useTema } from '../theme/tema';
import { espacio, radio, TACTIL_MIN } from '../theme/tokens';
import { BotonPrimario, Segmentado } from './Basicos';
import { Caja } from './Formulario';

/** Selector de pestañas; `puntoEn` = valor de la pestaña (la primera) que lleva el punto de «cambios sin guardar». */
export function SelectorPestanas<T extends string>(p: {
  testIDBase: string;
  etiquetaGrupo: string;
  opciones: readonly { valor: T; etiqueta: string }[];
  valor: T;
  onCambiar: (v: T) => void;
  /** Muestra el punto ámbar en la primera pestaña. */
  punto?: boolean;
  /** Texto accesible del punto («Cambios sin guardar»). */
  textoPunto?: string;
}) {
  const { c } = useTema();
  const { tipo } = useEscala();
  const { fontScale } = useWindowDimensions();
  // Tamaño REAL de la letra del cuerpo (`tipo` ya compensa fontScale y RN lo reaplica al pintar), como en `Segmentado`.
  const letraPintada = ((tipo.body.fontSize as number) ?? 17) * (Number.isFinite(fontScale) && fontScale > 0 ? fontScale : 1);
  const modo = modoPestanas(p.opciones.length, letraPintada);
  return (
    <View style={{ paddingHorizontal: espacio.l, paddingTop: espacio.s }}>
      <View>
        {modo === 'FILA' ? (
          <FilaPestanas<T> testIDBase={p.testIDBase} etiquetaGrupo={p.etiquetaGrupo} opciones={p.opciones} valor={p.valor} onCambiar={p.onCambiar} />
        ) : modo === 'REJILLA' ? (
          // 2×2 con letra grande: la rejilla de `Segmentado` (sin `unaLinea`).
          <Segmentado<T> testIDBase={p.testIDBase} etiquetaGrupo={p.etiquetaGrupo} pestanas opciones={[...p.opciones]} valor={p.valor} onCambiar={p.onCambiar} />
        ) : (
          <Segmentado<T> testIDBase={p.testIDBase} etiquetaGrupo={p.etiquetaGrupo} unaLinea pestanas opciones={[...p.opciones]} valor={p.valor} onCambiar={p.onCambiar} />
        )}
        {p.punto ? (
          <View testID={`${p.testIDBase}-punto`} pointerEvents="none" accessibilityElementsHidden importantForAccessibility="no"
            accessibilityLabel={p.textoPunto ?? 'Cambios sin guardar'}
            style={{ position: 'absolute', top: espacio.xs + 5, left: espacio.xs + 7, width: 9, height: 9, borderRadius: 5, backgroundColor: c.warning }} />
        ) : null}
      </View>
    </View>
  );
}

/** Fila única de 4 o más pestañas (17bp-b): mismo ancho (flex 1, base 0), texto a 12 px en una línea con puntos suspensivos. */
function FilaPestanas<T extends string>(p: {
  testIDBase: string;
  etiquetaGrupo: string;
  opciones: readonly { valor: T; etiqueta: string }[];
  valor: T;
  onCambiar: (v: T) => void;
}) {
  const { c } = useTema();
  return (
    <View accessibilityRole="tablist" accessibilityLabel={p.etiquetaGrupo} style={[f.fila, { backgroundColor: c.surfaceSecondary }]}>
      {p.opciones.map((o) => {
        const sel = p.valor === o.valor;
        return (
          <Pressable key={o.valor} testID={`${p.testIDBase}-${o.valor}`} accessibilityRole="tab" accessibilityState={{ selected: sel }} accessibilityLabel={o.etiqueta}
            onPress={() => p.onCambiar(o.valor)}
            style={[f.pestana, sel && { backgroundColor: c.surfacePrimary, borderColor: c.accent, borderWidth: 1.5 }]}>
            <Text numberOfLines={1} ellipsizeMode="tail" allowFontScaling={false}
              style={{ fontSize: TAMANO_PESTANA_FILA, color: sel ? c.accentText : c.textPrimary, fontWeight: sel ? '600' : '400', textAlign: 'center', alignSelf: 'stretch' }}>{o.etiqueta}</Text>
          </Pressable>
        );
      })}
    </View>
  );
}

const f = StyleSheet.create({
  fila: { flexDirection: 'row', borderRadius: radio.m, padding: espacio.xs, gap: espacio.xs },
  pestana: { flex: 1, flexBasis: 0, minWidth: 0, minHeight: TACTIL_MIN, borderRadius: radio.s, alignItems: 'center', justifyContent: 'center', borderWidth: 1, borderColor: 'transparent', paddingHorizontal: espacio.xs },
});

/** «Tienes cambios sin guardar en Datos.» + «Ir a Datos». */
export function NotaSinGuardar(p: { testID: string; /** testID del enlace (por omisión `<testID>-ir`). */ testIDIr?: string; texto: string; irA: string; onIr: () => void }) {
  const { tipo } = useEscala();
  const { c } = useTema();
  return (
    <View testID={p.testID} style={{ gap: espacio.xs }}>
      <Caja testID={`${p.testID}-aviso`} aviso={{ tipo: 'AVISO', texto: p.texto }} />
      <Pressable testID={p.testIDIr ?? `${p.testID}-ir`} accessibilityRole="button" onPress={p.onIr} style={{ minHeight: TACTIL_MIN, justifyContent: 'center' }}>
        <Text style={[tipo.body, { color: c.accentText }]}>{p.irA}</Text>
      </Pressable>
    </View>
  );
}

/** Alto del pie fijo medido (0 hasta la primera medida o sin pie). */
export function usarAltoPie(): { alto: number; onLayout: (e: { nativeEvent: { layout: { height: number } } }) => void } {
  const [alto, setAlto] = useState(0);
  return { alto, onLayout: (e) => setAlto(e.nativeEvent.layout.height) };
}

/** Pie fijo con el botón principal. */
export function PieFijo(p: {
  testID: string;
  testIDBoton?: string;
  titulo?: string;
  cargando?: boolean;
  deshabilitado?: boolean;
  ayuda?: string;
  /** «Falta: …» bajo el botón, dentro del pie (nada si null o vacío). */
  textoFalta?: string | null;
  testIDFalta?: string;
  onPress?: () => void;
  /** Contenido propio del pie (p. ej. `BotonesPaso` de un asistente) en lugar del botón principal. */
  children?: React.ReactNode;
  onLayout?: (e: { nativeEvent: { layout: { height: number } } }) => void;
}) {
  const { c } = useTema();
  const { tipo } = useEscala();
  const inset = useSafeAreaInsets();
  return (
    <View testID={p.testID} onLayout={p.onLayout}
      style={{ borderTopWidth: 1, borderTopColor: c.borderDefault, backgroundColor: c.background, paddingHorizontal: espacio.l, paddingTop: espacio.s, paddingBottom: inset.bottom + espacio.s }}>
      {p.children ?? <BotonPrimario testID={p.testIDBoton} titulo={p.titulo ?? ''} cargando={p.cargando} deshabilitado={p.deshabilitado} ayuda={p.ayuda} onPress={p.onPress ?? (() => undefined)} />}
      {p.textoFalta ? <Text testID={p.testIDFalta} style={[tipo.footnote, { color: c.warningText, marginTop: espacio.xs }]}>{p.textoFalta}</Text> : null}
    </View>
  );
}
