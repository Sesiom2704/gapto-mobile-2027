// ============================================================
// GAPTO MOBILE 2027
// Fichero: Basicos.tsx
// Ruta: mobile/src/components/Basicos.tsx
// Descripción: Componentes básicos derivados de DS-05 (botón primario/texto, sección, chip, control segmentado) y DS-06 §9 (estado del dato). Consumen solo tokens semánticos.
// v0.2.0 (F05 — VS-01 · Alineación visual, A1/A2): «Seccion» deja de ser tarjeta (sin superficie propia ni radio): se asienta sobre el fondo y se separa con una única línea estructural `separator` (F09 §6 «pocas tarjetas y pocos bordes»; sin HEX ni tokens nuevos). «BotonPrimario» declara `disabled` nativo y acepta `ayuda` (accessibilityHint) para decir qué falta (REG-SPEC-01 SPEC-08).
// v0.3.0 (F05-01 S6-WIRE+UI (este mandato)): «Velo» de las hojas modales (láminas REG-CAT R07 y SET-CAT S04/S05) como TRATAMIENTO de tokens existentes (tono oscuro del tema con opacidad), sin color físico ni token nuevo (DS-RULE-12, ds_conformidad). «CabeceraNavegacion» de pantallas de lista (‹ Atrás · título · acción), con «Atrás» al nivel anterior real (lámina SET-CAT S01/S03).
// v0.4.0 (F05-05 K3 §2.2; F05 §49.4 A2 bis, D-SRCH-11): `ChipAccion`, chip de ACCIÓN (rol botón, sin estado ni «✓»): un toque ejecuta la acción; nunca representa una selección vigente. Lo usan los chips de sugerencias bajo «Categoría».
// v0.4.1 (F06-M1 Tokens, V1 con anillo (F06-D003; dictamen PT-01..PT-12 del 2026-11-05)): el texto y los iconos con significado usan los tokens de rol (`accentText`, `criticalText`, `positiveText`, `warningText`); los rellenos semánticos siguen solo como relleno, borde o fondo.
// Versión: 0.4.1
// Versión: 0.4.2 (F06-04a M3 · rebase sobre integ-m2-h4-pc (reanudacion 0808, mandato 7fea013a…; decision 08a, N3)): `BotonTexto` admite `centrado` (acción de texto centrada en su línea); sin él, igual que antes.
// v0.5.0 (F06 T6 · S1 piezas comunes; F09 0.55 §12.107.1 punto 9, AJ-UX2-10): `BotonCritico` (antes en HojasCategoria.tsx, que lo reexporta) vive aquí con Principal y Texto; misma forma (alto 52, radio 12), sin cambio visual ni de comportamiento. `BotonSecundario` sigue en SelectorCategorias.tsx hasta S2: moverlo cambia los imports del camino categorial (test_154 I13-A), que solo se pueden ampliar en S2 (ver DESVIACIONES T6-D-03).
// v0.6.0 (F06 T6 · S2; F09 0.55 §12.107.1 punto 9): `BotonSecundario` (antes en SelectorCategorias.tsx, que lo reexporta) vive aquí; los cuatro botones (Principal, Secundario, Crítico y Texto) quedan juntos, sin cambio visual.
// Versión: 0.6.0
// Versión: 0.6.1 (F06 0912D · integ-tren-b, mandato 190381b7…): integra la 0.4.2 de M3 (`BotonTexto` con `centrado`) y la 0.5.0/0.6.0 de T6 S1–S2 (botones juntos en Basicos); sin cambio de código más allá de la unión.
// v0.7.0 (F06 T6 · Retoques 2 R5, «Mejoras» punto 5): `Segmentado` con 4 o más opciones pasa a rejilla de 2 columnas de igual tamaño; el texto de cada segmento va en una línea y reduce la letra si no cabe (sin cortes ni particiones irregulares). Con 2 o 3 opciones, igual que antes salvo esa línea única. (R14) `Chip` admite `deshabilitado` (atenuado, no se puede tocar, `accessibilityState.disabled`).
// v0.8.0 (F06 T6/T4 · inserción en la cola larga, punto 7a; acta del iPhone del 2026-11-26, puntos 14 y 19): `FilaChips`, fila de chips de periodo o filtro en UNA sola línea (sin salto ni scroll horizontal); mide su ancho y pasa a cada `Chip` el relleno de `rellenoFilaChips` (domain/fila_chips.ts). `Chip` admite `relleno`: dentro de la fila encoge (texto en una línea que reduce la letra hasta `ESCALA_MINIMA_CHIP`) y usa ese relleno horizontal.
// v0.9.0 (F06 T6 · cola larga 7g, decisión A10 de Moisés del 2026-11-26): `FilaChips` admite `ancho` (la fila mide exactamente ese ancho, p. ej. el del buscador) y `Chip` admite `crecer` (dentro de la fila reparte el ancho sobrante, para que el conjunto llegue a los dos bordes). Sin `ancho` ni `crecer`, igual que en 0.8.0.
// Versión: 0.9.0
// Versión: 0.10.0 (F06 T6 · Apariencia SET-APA v0.2; rama t6-apariencia, sin integrar): los botones (primario, secundario, crítico y de texto) y ChipAccion no crecen con el tamaño de texto: una línea y `adjustsFontSizeToFit` (ESCALA_MINIMA_BOTON); el título de Sección escala con `escalarTexto`.
// Versión: 0.11.0 (F06 0912D · integ-tren-b, mandato 190381b7…): integra el historial de M3 y el de t6-apariencia; sin otro cambio que la unión.
// Versión: 0.10.1 (ADENDA_13 C; AJ-SET-APA-04): `tipo`/`importe`/`escalarTexto` se leen con useEscala() (escala del proveedor, no global); migración mecánica, sin cambio de tamaños.
// Versión: 0.11.0 (F06 UXF N3 D3–D5, CONTRATO_N3_D3_D5_v0.4 (d3d0d3cf…2a5a) + ADENDA_CONTRATO_N3_v0.4-A (fcdba7cd…d61b); rama t6-n3-d3d5, sin integrar): N3 D5 = (b): `Segmentado` pinta la opción no elegida con borde `borderStandard` 1 SOLO cuando `opciones.length === 2` (con 3 o más, sin cambios). `Chip` admite `variante="segmento"` opcional (forma de segmento: `radio.s`, borde de acento 1.5 en la elegida y `borderStandard` 1 en la no elegida, sin «✓ », mismo rol `checkbox`, estado y callbacks); sin la prop, `Chip` no cambia. `FilaChips`, `ChipAccion` y los demás no cambian.
// Versión: 0.12.0 (F06 0912D · integ-tren-b, mandato 190381b7…): integra con t6-apariencia-escala (useEscala, AJ-SET-APA-04); el código nuevo de M3 lee `tipo`/`importe` de useEscala igual que el resto; sin otro cambio.
// Versión: 0.13.0 (F06 0912D · integ-tren-b, mandato 190381b7…): integra N3 D3–D5 (t6-n3-d3d5) con el historial ya integrado; sin otro cambio que la unión.
// Versión: 0.14.0 (F06 1220 UI3 · T1/T2 de MOCK2, decisión 17as, regla 17ao): `Segmentado` admite `unaLinea` (fila única con 4 o más opciones, sin rejilla, minimumFontScale 0,6 = ESCALA_MINIMA_CHIP) y `vertical` (lista vertical para etiquetas largas); sin ellas, sin cambios.
// Versión: 0.15.0 (F06 1220 UI4 · decisión 17av): `Segmentado unaLinea` ya no encoge hasta 0,6: con letra normal, fila única; si la etiqueta más larga no cabe a ESCALA_LEGIBLE_SEGMENTADO (0,75) (letra grande), pasa a rejilla 2x2 (2 filas de 2).
// Versión: 0.16.0 (F06 1220 PROP · decisión 17bf): `Segmentado` admite `pestanas` (opt-in): el grupo pasa a rol `tablist` y cada opción a rol `tab` con `selected`; sin la prop, `radiogroup`/`radio` como siempre.
// Versión: 0.17.0 (F06 1221 BOTON-A · decisiones 17bn y 17bo): etiqueta de estado solo con color, sin fondo ni borde.
// ============================================================

import { Ionicons } from '@expo/vector-icons';
import React, { useState } from 'react';
import { ActivityIndicator, Pressable, StyleSheet, Text, useWindowDimensions, View, ViewStyle } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { ESCALA_LEGIBLE_SEGMENTADO, ESCALA_MINIMA_CHIP, rellenoFilaChips, unaFilaLegible } from '../domain/fila_chips';
import { useEscala, useTema } from '../theme/tema';
import { espacio, radio, TACTIL_MIN } from '../theme/tokens';

/** SET-APA (texto grande): el texto de un botón nunca salta de línea ni hace crecer el botón; si no cabe, se reduce. */
export const ESCALA_MINIMA_BOTON = 0.7;

export function BotonPrimario(p: { titulo: string; onPress: () => void; cargando?: boolean; deshabilitado?: boolean; ayuda?: string; testID?: string }) {
  const { tipo } = useEscala();
  const { c } = useTema();
  const off = p.deshabilitado || p.cargando;
  return (
    <Pressable
      testID={p.testID}
      accessibilityRole="button"
      accessibilityState={{ disabled: !!off, busy: !!p.cargando }}
      accessibilityLabel={p.titulo}
      accessibilityHint={p.ayuda}
      disabled={!!off}
      onPress={off ? undefined : p.onPress}
      style={({ pressed }) => [s.primario, { backgroundColor: off ? c.surfaceSecondary : c.accent, opacity: pressed ? 0.85 : 1 }]}
    >
      {p.cargando ? <ActivityIndicator color={c.textSecondary} style={{ marginRight: espacio.s }} /> : null}
      <Text numberOfLines={1} adjustsFontSizeToFit minimumFontScale={ESCALA_MINIMA_BOTON} style={[tipo.bodyEmphasis, { color: off ? c.textSecondary : c.onAccent }]}>{p.titulo}</Text>
    </Pressable>
  );
}

/** Cabecera de navegación de lista: «‹ <atrás>» · título · acción opcional a la derecha. */
export function CabeceraNavegacion(p: {
  titulo: string;
  atras?: { etiqueta: string; onPress: () => void };
  derecha?: React.ReactNode;
  testIDAtras?: string;
}) {
  const { tipo } = useEscala();
  const { c } = useTema();
  const inset = useSafeAreaInsets();
  return (
    <View style={[s.cabNav, { paddingTop: inset.top + espacio.s, borderBottomColor: c.borderDefault, backgroundColor: c.background }]}>
      <View style={s.cabLado}>
        {p.atras ? (
          <Pressable testID={p.testIDAtras ?? 'atras'} accessibilityRole="button" accessibilityLabel={`Atrás: ${p.atras.etiqueta}`} onPress={p.atras.onPress} hitSlop={8} style={s.atras}>
            <Ionicons name="chevron-back" size={18} color={c.accentText} />
            <Text numberOfLines={1} style={[tipo.body, { color: c.accentText, flexShrink: 1 }]}>{p.atras.etiqueta}</Text>
          </Pressable>
        ) : null}
      </View>
      <Text accessibilityRole="header" numberOfLines={1} style={[tipo.titleSmall, { color: c.textPrimary, flexShrink: 1, textAlign: 'center' }]}>{p.titulo}</Text>
      <View style={[s.cabLado, { alignItems: 'flex-end' }]}>{p.derecha}</View>
    </View>
  );
}

/** Velo de hoja modal: tono oscuro del tema (textPrimary en claro, background en oscuro) con opacidad. */
export function Velo() {
  const { c, esquema } = useTema();
  return <View pointerEvents="none" style={[StyleSheet.absoluteFill, { backgroundColor: esquema === 'dark' ? c.background : c.textPrimary, opacity: esquema === 'dark' ? 0.7 : 0.35 }]} />;
}

export function BotonTexto(p: { titulo: string; onPress: () => void; testID?: string; critico?: boolean; centrado?: boolean }) {
  const { tipo } = useEscala();
  const { c } = useTema();
  return (
    <Pressable testID={p.testID} accessibilityRole="button" onPress={p.onPress} hitSlop={8} style={[s.texto, p.centrado && s.textoCentrado]}>
      <Text numberOfLines={1} adjustsFontSizeToFit minimumFontScale={ESCALA_MINIMA_BOTON} style={[tipo.body, { color: p.critico ? c.criticalText : c.accentText, fontWeight: '600' }]}>{p.titulo}</Text>
    </Pressable>
  );
}

export function BotonSecundario(p: { titulo: string; onPress: () => void; testID?: string; critico?: boolean }) {
  const { tipo } = useEscala();
  const { c } = useTema();
  return (
    <Pressable
      testID={p.testID}
      accessibilityRole="button"
      accessibilityLabel={p.titulo}
      onPress={p.onPress}
      style={({ pressed }) => [s.secundario, { borderColor: c.borderStandard, backgroundColor: c.surfacePrimary, opacity: pressed ? 0.85 : 1 }]}
    >
      <Text numberOfLines={1} adjustsFontSizeToFit minimumFontScale={ESCALA_MINIMA_BOTON} style={[tipo.bodyEmphasis, { color: p.critico ? c.criticalText : c.accentText }]}>{p.titulo}</Text>
    </Pressable>
  );
}

/** Acción destructiva de la hoja (lámina S05): superficie crítica con texto sobre acento. */
export function BotonCritico(p: { titulo: string; onPress: () => void; testID: string; deshabilitado?: boolean }) {
  const { tipo } = useEscala();
  const { c } = useTema();
  return (
    <Pressable
      testID={p.testID}
      accessibilityRole="button"
      accessibilityLabel={p.titulo}
      accessibilityState={{ disabled: !!p.deshabilitado }}
      disabled={p.deshabilitado}
      onPress={p.onPress}
      style={({ pressed }) => [s.critico, { backgroundColor: c.critical, opacity: p.deshabilitado ? 0.5 : pressed ? 0.85 : 1 }]}
    >
      <Text numberOfLines={1} adjustsFontSizeToFit minimumFontScale={ESCALA_MINIMA_BOTON} style={[tipo.bodyEmphasis, { color: c.onAccent }]}>{p.titulo}</Text>
    </Pressable>
  );
}

/**
 * Bloque de pantalla (F09 §6): sin tarjeta. Se asienta sobre el fondo y, cuando
 * sigue a otro bloque, se separa con una sola línea estructural `separator`.
 * `separada=false` cuando el bloque anterior ya delimita (p. ej. el hero).
 */
export function Seccion(p: { titulo: string; derecha?: React.ReactNode; children: React.ReactNode; testID?: string; estilo?: ViewStyle; separada?: boolean }) {
  const { tipo, escalarTexto } = useEscala();
  const { c } = useTema();
  const separada = p.separada ?? true;
  return (
    <View testID={p.testID} style={[s.seccion, separada && [s.seccionSeparada, { borderTopColor: c.separator }], p.estilo]}>
      <View style={s.cabSeccion}>
        <Text accessibilityRole="header" style={[tipo.titleSmall, { color: c.textPrimary, fontSize: escalarTexto(19) }]}>{p.titulo}</Text>
        {p.derecha}
      </View>
      {p.children}
    </View>
  );
}

export type EstadoConocimiento = 'NO_DISPONIBLE' | 'PARCIAL' | 'CARGANDO' | 'ERROR_CARGA';

/** DS-06 §9 / DS-RULE-39/40: estado del dato, nunca un 0 fabricado. */
export function EstadoDato({ estado, detalle, testID }: { estado: EstadoConocimiento; detalle?: string; testID?: string }) {
  const { tipo } = useEscala();
  const { c } = useTema();
  const etiqueta = { NO_DISPONIBLE: 'No disponible', PARCIAL: 'Parcial', CARGANDO: 'Cargando…', ERROR_CARGA: 'No se pudo cargar' }[estado];
  // 17bn: la etiqueta del estado lleva solo color (sin fondo ni borde).
  const color = estado === 'PARCIAL' ? c.warningText : c.textSecondary;
  return (
    <View testID={testID} accessible accessibilityLabel={`${etiqueta}${detalle ? `. ${detalle}` : ''}`} style={s.estadoFila}>
      <View style={s.chipEstado}>
        <Text style={[tipo.caption, { color }]}>{etiqueta}</Text>
      </View>
      {detalle ? <Text style={[tipo.caption, { color: c.textSecondary, flexShrink: 1 }]}>{detalle}</Text> : null}
    </View>
  );
}

export function Chip(p: { etiqueta: string; seleccionado: boolean; onPress: () => void; testID?: string; accesibilidad?: string; deshabilitado?: boolean; relleno?: number; crecer?: boolean; variante?: 'segmento' }) {
  const { tipo } = useEscala();
  const { c } = useTema();
  const enFila = p.relleno !== undefined;
  // N3 D5 (N3-Q5 a): variante OPT-IN con la forma de los segmentos de `Segmentado` para los pares de dos opciones
  // autorizados. Sin `variante`, el chip es exactamente el de siempre (píldora, `accentSurface`, «✓ »).
  if (p.variante === 'segmento') {
    return (
      <Pressable
        testID={p.testID}
        accessibilityRole="checkbox"
        accessibilityState={{ checked: p.seleccionado, disabled: !!p.deshabilitado }}
        accessibilityLabel={p.accesibilidad ?? p.etiqueta}
        disabled={p.deshabilitado}
        onPress={p.onPress}
        style={[s.chipSegmento, { borderColor: p.seleccionado ? c.accent : c.borderStandard, borderWidth: p.seleccionado ? 1.5 : 1, backgroundColor: c.surfacePrimary, opacity: p.deshabilitado ? 0.5 : 1 }]}
      >
        <Text style={[tipo.subheadline, { color: p.seleccionado ? c.accentText : c.textPrimary, fontWeight: p.seleccionado ? '600' : '400', textAlign: 'center' }]}>{p.etiqueta}</Text>
      </Pressable>
    );
  }
  return (
    <Pressable
      testID={p.testID}
      accessibilityRole="checkbox"
      accessibilityState={{ checked: p.seleccionado, disabled: !!p.deshabilitado }}
      accessibilityLabel={p.accesibilidad ?? p.etiqueta}
      disabled={p.deshabilitado}
      onPress={p.onPress}
      style={[s.chip, enFila && [s.chipEnFila, { paddingHorizontal: p.relleno }], enFila && p.crecer && s.chipCrece, { borderColor: p.seleccionado ? c.accent : c.borderStandard, backgroundColor: p.seleccionado ? c.accentSurface : c.surfacePrimary, opacity: p.deshabilitado ? 0.5 : 1 }]}
    >
      <Text numberOfLines={enFila ? 1 : undefined} adjustsFontSizeToFit={enFila} minimumFontScale={enFila ? ESCALA_MINIMA_CHIP : undefined}
        style={[tipo.subheadline, { color: p.seleccionado ? c.accentText : c.textPrimary, fontWeight: p.seleccionado ? '600' : '400' }]}>
        {p.seleccionado ? '✓ ' : ''}
        {p.etiqueta}
      </Text>
    </Pressable>
  );
}

/** Fila de chips de periodo o filtro: SIEMPRE una sola línea, sin salto ni scroll horizontal (acta del iPhone del
 *  2026-11-26, «para toda la app»). `etiquetas` son los textos que se pintan (con «✓ » en los seleccionados); la fila
 *  mide su ancho y da a los chips el relleno con el que caben (`rellenoFilaChips`); `children` recibe ese relleno. */
export function FilaChips(p: {
  etiquetas: readonly string[];
  testID?: string;
  /** 7g (A10): ancho exacto de la fila (el del buscador); `null`/ausente = el del contenedor. */
  ancho?: number | null;
  children: (relleno: number) => React.ReactNode;
}) {
  const ventana = useWindowDimensions();
  const [ancho, setAncho] = useState<number | null>(null);
  const fijo = typeof p.ancho === 'number' && p.ancho > 0 ? p.ancho : null;
  const relleno = rellenoFilaChips(p.etiquetas, fijo ?? ancho ?? ventana.width - 2 * espacio.l);
  return (
    <View testID={p.testID} style={[s.filaChips, fijo !== null && { width: fijo, alignSelf: 'flex-start' }]} onLayout={(e) => setAncho(e.nativeEvent.layout.width)}>
      {p.children(relleno)}
    </View>
  );
}

/** Chip de ACCIÓN (F05-05 A2 bis): rol botón, sin estado; tocarlo ejecuta `onPress`. */
export function ChipAccion(p: { etiqueta: string; onPress: () => void; testID?: string; accesibilidad?: string }) {
  const { tipo } = useEscala();
  const { c } = useTema();
  return (
    <Pressable
      testID={p.testID}
      accessibilityRole="button"
      accessibilityLabel={p.accesibilidad ?? p.etiqueta}
      onPress={p.onPress}
      style={({ pressed }) => [s.chip, { borderColor: c.borderStandard, backgroundColor: c.surfacePrimary, opacity: pressed ? 0.7 : 1 }]}
    >
      <Text numberOfLines={1} adjustsFontSizeToFit minimumFontScale={ESCALA_MINIMA_BOTON} style={[tipo.subheadline, { color: c.textPrimary }]}>{p.etiqueta}</Text>
    </Pressable>
  );
}

/** Control segmentado sin selección inicial: la ausencia de elección es visible (no default). */
export function Segmentado<T extends string | boolean>(p: {
  opciones: { valor: T; etiqueta: string }[];
  valor: T | null;
  onCambiar: (v: T) => void;
  testIDBase: string;
  etiquetaGrupo: string;
  /** UI3 T1 (17as): fila ÚNICA con 4 o más opciones mientras quepa a ESCALA_LEGIBLE_SEGMENTADO (UI4, 17av); con letra grande, rejilla 2x2. */
  unaLinea?: boolean;
  /** UI3 T2 (17as): lista vertical (una opción por línea, ancho completo) para etiquetas largas que no caben en una línea. */
  vertical?: boolean;
  /** 17bf: selector de pestañas de una ficha (rol tablist/tab). */
  pestanas?: boolean;
}) {
  const { tipo } = useEscala();
  const { c } = useTema();
  // Retoques 2 R5: con 4 o más opciones, rejilla de 2 columnas; todos los segmentos del mismo tamaño y el texto en
  // una sola línea (se reduce la letra si no cabe; nunca se parte ni se corta de forma irregular).
  // UI3: `unaLinea` y `vertical` (opt-in) sustituyen la rejilla; sin ellos, igual que antes.
  const vertical = p.vertical === true;
  // UI4 (17av): `unaLinea` es fila única mientras la etiqueta más larga quepa a ESCALA_LEGIBLE_SEGMENTADO; si no, rejilla 2x2.
  const [anchoMedido, setAnchoMedido] = useState<number | null>(null);
  const { width: anchoVentana, fontScale } = useWindowDimensions();
  // Tamaño REAL de la letra: `tipo` ya compensa fontScale (base x factor / fontScale) y RN lo reaplica al pintar.
  const letraPintada = ((tipo.body.fontSize as number) ?? 17) * (Number.isFinite(fontScale) && fontScale > 0 ? fontScale : 1);
  const pideUnaLinea = !vertical && p.unaLinea === true;
  const cabeUnaLinea = pideUnaLinea && unaFilaLegible(p.opciones.map((o) => o.etiqueta), anchoMedido ?? anchoVentana - 2 * espacio.l, letraPintada);
  const unaLinea = pideUnaLinea && cabeUnaLinea;
  const rejilla = !vertical && !unaLinea && p.opciones.length >= 4;
  // N3 D5 = (b): el borde fino de la opción no elegida, SOLO con exactamente dos opciones (con 3 o más, como siempre).
  const dos = p.opciones.length === 2;
  return (
    <View accessibilityRole={p.pestanas ? 'tablist' : 'radiogroup'} accessibilityLabel={p.etiquetaGrupo} onLayout={pideUnaLinea ? (e) => setAnchoMedido(e.nativeEvent.layout.width) : undefined} style={[s.segmentado, rejilla && s.segmentadoRejilla, vertical && s.segmentadoVertical, { backgroundColor: c.surfaceSecondary }]}>
      {p.opciones.map((o) => {
        const sel = p.valor === o.valor;
        return (
          <Pressable
            key={String(o.valor)}
            testID={`${p.testIDBase}-${String(o.valor)}`}
            accessibilityRole={p.pestanas ? 'tab' : 'radio'}
            accessibilityState={p.pestanas ? { selected: sel } : { selected: sel, checked: sel }}
            accessibilityLabel={o.etiqueta}
            onPress={() => p.onCambiar(o.valor)}
            style={[s.segmento, rejilla && s.segmentoRejilla, unaLinea && s.segmentoUnaLinea, vertical && s.segmentoVertical, dos && !sel && { borderColor: c.borderStandard }, sel && { backgroundColor: c.surfacePrimary, borderColor: c.accent, borderWidth: 1.5 }]}
          >
            <Text numberOfLines={1} adjustsFontSizeToFit minimumFontScale={ESCALA_LEGIBLE_SEGMENTADO}
              style={[tipo.body, { color: sel ? c.accentText : c.textPrimary, fontWeight: sel ? '600' : '400', textAlign: 'center' }]}>{o.etiqueta}</Text>
          </Pressable>
        );
      })}
    </View>
  );
}

const s = StyleSheet.create({
  cabNav: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', paddingHorizontal: espacio.l, paddingBottom: espacio.s, borderBottomWidth: StyleSheet.hairlineWidth, gap: espacio.s },
  cabLado: { flex: 1, minHeight: TACTIL_MIN, justifyContent: 'center' },
  atras: { flexDirection: 'row', alignItems: 'center', gap: 2, minHeight: TACTIL_MIN },
  secundario: { minHeight: 52, borderRadius: radio.m, borderWidth: 1, alignItems: 'center', justifyContent: 'center', paddingHorizontal: espacio.l },
  critico: { minHeight: 52, borderRadius: radio.m, alignItems: 'center', justifyContent: 'center', paddingHorizontal: espacio.l },
  primario: { minHeight: 52, borderRadius: radio.m, alignItems: 'center', justifyContent: 'center', flexDirection: 'row', paddingHorizontal: espacio.l },
  texto: { minHeight: TACTIL_MIN, justifyContent: 'center', paddingHorizontal: espacio.xs },
  textoCentrado: { alignItems: 'center' },
  seccion: { gap: espacio.m },
  seccionSeparada: { borderTopWidth: 1, paddingTop: espacio.l },
  cabSeccion: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between' },
  estadoFila: { flexDirection: 'row', alignItems: 'center', gap: espacio.s, flexWrap: 'wrap' },
  chipEstado: { paddingVertical: 2 },
  chip: { minHeight: TACTIL_MIN, borderRadius: radio.pill, borderWidth: 1, paddingHorizontal: espacio.l, justifyContent: 'center', alignSelf: 'flex-start' },
  chipEnFila: { flexShrink: 1, minWidth: 0, alignSelf: 'auto', alignItems: 'center' },
  chipCrece: { flexGrow: 1 },
  chipSegmento: { minHeight: TACTIL_MIN, borderRadius: radio.s, paddingHorizontal: espacio.m, paddingVertical: espacio.xs, alignItems: 'center', justifyContent: 'center', flexGrow: 1, flexBasis: '40%' },
  filaChips: { flexDirection: 'row', flexWrap: 'nowrap', alignItems: 'center', gap: espacio.s },
  segmentado: { flexDirection: 'row', borderRadius: radio.m, padding: espacio.xs, gap: espacio.xs },
  segmento: { flex: 1, minHeight: TACTIL_MIN, borderRadius: radio.s, alignItems: 'center', justifyContent: 'center', borderWidth: 1, borderColor: 'transparent', paddingHorizontal: espacio.xs },
  segmentadoRejilla: { flexWrap: 'wrap' },
  segmentoRejilla: { flexGrow: 0, flexShrink: 0, flexBasis: '48%', width: '48%' },
  segmentadoVertical: { flexDirection: 'column' },
  segmentoVertical: { flex: 0, alignSelf: 'stretch' },
  segmentoUnaLinea: { minWidth: 0 },
});
