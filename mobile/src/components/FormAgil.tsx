// ============================================================
// GAPTO MOBILE 2027
// Fichero: FormAgil.tsx
// Ruta: mobile/src/components/FormAgil.tsx
// Descripción: Piezas de la regla común FORM-AGIL (F06 T6 «UX ágil» S2; F09 0.55 §12.107.1 puntos 1, 2 y 4; lámina
//   REG-AGIL v0.8 «Gasto 1–4», «Ingreso 1–3», «Vivienda 1–4»):
//   - `RotuloSeRegistrara`: «SE REGISTRARÁ ASÍ · TOCA PARA CAMBIAR»;
//   - `LineaResumen`: línea tocable del exprés con la etiqueta, el valor y una nota (p. ej. «Por defecto»,
//     «Propuesta: …»); al tocarla se reabre su bloque;
//   - `BloqueNumerado`: bloque de «Más opciones» con su etiqueta (sin número desde 0.5.0; sin botón de avance: se navega
//     desplazándose);
//   - `ResumenExpres`: tarjeta de «Más opciones» con importe · tercero y categoría; se toca para volver al exprés.
//   Solo presentación: no conocen el borrador ni el wire.
// Versión: 0.2.0 (F06 T6 · ajustes visuales tras la prueba en iPhone, N3; mandato AJUSTES_VISUALES v1.0 A1/A2): fuera
//   los números de anotación de la lámina (mapa de toques V0) en las líneas del exprés y en las cabeceras de los
//   bloques; la numeración funcional «N · Etiqueta» se queda. Fuera «Continuar» de los bloques de «Más opciones»: elegir
//   un valor no cambia de bloque y se navega desplazándose. Las props `numero` y `onContinuar` se aceptan y se ignoran
//   (sin cambio de llamadores). Solo presentación.
// Versión: 0.1.0 (F06 T6 · S2)
// Versión: 0.3.0 (F06 T6 · Retoques 2 R12, «Mejoras» punto 12): `IndicadorPasosDinamico` y `estadosPasos`: el paso
//   actual resaltado, los completados con ✓ (regla que ya habilita el botón o escribe «Falta: …»), los visitados sin
//   regla por paso con ✓ gris y los pendientes neutros; se recalcula al avanzar y al retroceder. Solo presentación.
// Versión: 0.4.0 (F06 T6 · tandas 2-3, lámina REG-PASOS v0.5 A1–A7; decisión R-RT2-01 de Moisés del 25-11): `BarraPasos`
//   (círculos numerados unidos por una línea; completado relleno `accent` con ✓ en `onAccent` y unión en `accent`; actual con
//   anillo `accent`; pendiente gris y no tocable; «Paso N de M · Nombre» y «X de M completados»; un paso completado se puede
//   tocar para volver) y `BotonesPaso` («Continuar: <siguiente>» a todo el ancho en el primer paso; «‹ Atrás» y avance,
//   mitad y mitad, después; acción final con una palabra en el último; altura fija y una línea con la letra que se reduce;
//   «Falta: …» en ámbar). `IndicadorPasosDinamico` pasa a pintar `BarraPasos`. Solo presentación.
// Versión: 0.5.0 (F06 T6 · cola larga 7g, decisión A11 de Moisés del 2026-11-26): fuera la numeración visible «N · » de las
//   cabeceras de los bloques de «Más opciones»: queda solo la etiqueta. `orden` se acepta y se ignora (sin cambio de
//   llamadores). `BarraPasos` y sus círculos numerados no cambian. Solo presentación.
// Versión: 0.5.1 (ADENDA_13 C; AJ-SET-APA-04): `tipo`/`importe`/`escalarTexto` se leen con useEscala() (escala del proveedor, no global); migración mecánica, sin cambio de tamaños.
// ============================================================

import { Ionicons } from '@expo/vector-icons';
import React from 'react';
import { ActivityIndicator, Pressable, StyleSheet, Text, View, type LayoutChangeEvent } from 'react-native';

import { useEscala, useTema } from '../theme/tema';
import { espacio, radio, TACTIL_MIN } from '../theme/tokens';

export const TEXTO_SE_REGISTRARA = 'SE REGISTRARÁ ASÍ · TOCA PARA CAMBIAR';
export const TEXTO_TOCA_EDITAR = 'Toca para editar importe, tercero o categoría';

export function RotuloSeRegistrara() {
  const { tipo } = useEscala();
  const { c } = useTema();
  return (
    <Text testID="se-registrara" accessibilityRole="header" style={[tipo.caption, { color: c.textSecondary, letterSpacing: 0.6 }]}>{TEXTO_SE_REGISTRARA}</Text>
  );
}

export function LineaResumen(p: {
  testID: string;
  /** Ajustes visuales A1: número de anotación de la lámina, ya no se pinta (se acepta por compatibilidad). */
  numero?: number;
  etiqueta: string;
  valor: string;
  nota?: string | null;
  deshabilitada?: boolean;
  onPress: () => void;
  onLayout?: (e: LayoutChangeEvent) => void;
}) {
  const { tipo } = useEscala();
  const { c } = useTema();
  return (
    <Pressable
      testID={p.testID}
      accessibilityRole="button"
      accessibilityLabel={`${p.etiqueta}: ${p.valor}${p.nota ? `. ${p.nota}` : ''}`}
      accessibilityHint="Toca para cambiar"
      disabled={p.deshabilitada}
      onPress={p.onPress}
      onLayout={p.onLayout}
      style={[s.linea, { borderBottomColor: c.borderDefault }]}
    >
      <View style={{ flex: 1, gap: 2 }}>
        <Text style={[tipo.footnote, { color: c.textSecondary }]}>{p.etiqueta}</Text>
        <Text testID={`${p.testID}-valor`} style={[tipo.body, { color: c.textPrimary }]}>{p.valor}</Text>
        {p.nota ? <Text testID={`${p.testID}-nota`} style={[tipo.caption, { color: c.textSecondary }]}>{p.nota}</Text> : null}
      </View>
      <Ionicons name="chevron-forward" size={18} color={c.textSecondary} />
    </Pressable>
  );
}

export function BloqueNumerado(p: {
  testID: string;
  /** Ajustes visuales A1: número de anotación de la lámina, ya no se pinta (se acepta por compatibilidad). */
  numero?: number;
  /** 7g (A11): orden del bloque; ya no se pinta (se acepta por compatibilidad). */
  orden?: number;
  etiqueta: string;
  children: React.ReactNode;
  /** Ajustes visuales A2: «Continuar» ya no se pinta; se acepta por compatibilidad y se ignora. */
  onContinuar?: () => void;
  onLayout?: (e: LayoutChangeEvent) => void;
}) {
  const { tipo } = useEscala();
  const { c } = useTema();
  return (
    <View testID={p.testID} onLayout={p.onLayout} style={{ gap: espacio.m }}>
      <View style={s.cabBloque}>
        <Text testID={`${p.testID}-titulo`} accessibilityRole="header" style={[tipo.subheadline, { color: c.textPrimary, fontWeight: '600' }]}>{p.etiqueta}</Text>
      </View>
      {p.children}
    </View>
  );
}

export function ResumenExpres(p: { importe: string; tercero: string | null; categoria: string | null; onPress: () => void }) {
  const { tipo } = useEscala();
  const { c } = useTema();
  const linea1 = [p.importe, p.tercero].filter(Boolean).join(' · ');
  return (
    <Pressable testID="resumen-expres" accessibilityRole="button" accessibilityLabel={`${linea1}. ${p.categoria ?? 'Sin categoría'}. ${TEXTO_TOCA_EDITAR}`}
      onPress={p.onPress} style={[s.resumen, { backgroundColor: c.surfacePrimary }]}>
      <Text testID="resumen-expres-importe" style={[tipo.bodyEmphasis, { color: c.textPrimary }]}>{linea1}</Text>
      <Text testID="resumen-expres-categoria" style={[tipo.body, { color: c.textPrimary }]}>{p.categoria ?? 'Sin categoría'}</Text>
      <Text style={[tipo.caption, { color: c.textSecondary }]}>{TEXTO_TOCA_EDITAR}</Text>
    </Pressable>
  );
}

export type EstadoPaso = 'ACTUAL' | 'COMPLETADO' | 'VISITADO' | 'PENDIENTE';

/**
 * Retoques 2 R12: estado de cada paso de un indicador. `completo[j]` es la regla que YA usa el formulario para habilitar
 * su botón o escribir «Falta: …» (null = el formulario no tiene regla por paso: se marca VISITADO, ✓ gris). Un paso
 * solo cuenta como completado o visitado si ya se ha llegado a él (`alcanzado`); el actual siempre es ACTUAL.
 */
export function estadosPasos(n: number, actual: number, alcanzado: number, completo: (boolean | null)[]): EstadoPaso[] {
  return Array.from({ length: n }, (_, j) => {
    if (j === actual) return 'ACTUAL';
    if (j > Math.max(alcanzado, actual)) return 'PENDIENTE';
    const regla = completo[j];
    if (regla === null || regla === undefined) return 'VISITADO';
    return regla ? 'COMPLETADO' : 'PENDIENTE';
  });
}

/**
 * Tandas 2-3 · barra de pasos (lámina REG-PASOS v0.5 A1–A7; decisión R-RT2-01 de Moisés del 25-11): arriba, todos los pasos
 * con número y nombre. Completado: círculo relleno `accent` con ✓ en `onAccent` (el par del botón principal, que ya cumple
 * contraste ≥ 4,5 en los dos temas; `positiveText` no se usa: PT-04) y la línea hasta el siguiente en `accent`. Actual:
 * anillo `accent` y nombre en `accentText`. Pendiente: gris, no se puede tocar. Sin estado ámbar. Debajo, «Paso N de M ·
 * Nombre» y «X de M completados». Tocar un paso completado (o visitado) lleva a él (`onIrA`). La pantalla final no es paso.
 */
export function BarraPasos(p: { testID: string; nombres: string[]; estados: EstadoPaso[]; onIrA?: (j: number) => void }) {
  const { tipo } = useEscala();
  const { c } = useTema();
  const actual = p.estados.indexOf('ACTUAL');
  const hechos = p.estados.filter((e) => e === 'COMPLETADO').length;
  const n = p.nombres.length;
  return (
    <View testID={p.testID} style={{ gap: espacio.xs }}>
      <View style={s.pasos} accessibilityRole="list"
        accessibilityLabel={`Paso ${actual + 1} de ${n}, ${p.nombres[actual] ?? ''}. ${hechos} de ${n} completados`}>
        {p.nombres.map((nombre, j) => {
          const e = p.estados[j];
          const tocable = !!p.onIrA && (e === 'COMPLETADO' || e === 'VISITADO');
          const unidoIzq = j > 0 && p.estados[j - 1] === 'COMPLETADO';
          const unidoDer = j < n - 1 && e === 'COMPLETADO';
          const circulo = e === 'COMPLETADO'
            ? { backgroundColor: c.accent, borderColor: c.accent }
            : e === 'ACTUAL' ? { backgroundColor: c.surfacePrimary, borderColor: c.accent, borderWidth: 2 }
              : { backgroundColor: c.surfacePrimary, borderColor: e === 'VISITADO' ? c.textSecondary : c.borderStandard };
          const colorMarca = e === 'COMPLETADO' ? c.onAccent : e === 'ACTUAL' ? c.accentText : c.textSecondary;
          const marca = e === 'COMPLETADO' || e === 'VISITADO' ? '✓' : String(j + 1);
          return (
            <Pressable key={`${j}-${nombre}`} testID={`${p.testID}-${j}`} accessibilityValue={{ text: e }}
              accessibilityRole={tocable ? 'button' : undefined} accessibilityState={{ disabled: !tocable, selected: e === 'ACTUAL' }}
              accessibilityLabel={`${nombre}: ${e === 'COMPLETADO' ? 'completado' : e === 'ACTUAL' ? 'paso actual' : e === 'VISITADO' ? 'visitado' : 'pendiente'}`}
              disabled={!tocable} onPress={tocable ? () => p.onIrA?.(j) : undefined} style={s.paso}>
              <View style={s.filaCirculo}>
                <View testID={`${p.testID}-${j}-union-izq`} style={[s.union, { backgroundColor: j === 0 ? 'transparent' : unidoIzq ? c.accent : c.borderStandard }]} />
                <View testID={`${p.testID}-${j}-circulo`} style={[s.circulo, circulo]}>
                  <Text testID={`${p.testID}-${j}-marca`} style={[tipo.caption, { color: colorMarca, fontWeight: '700' }]}>{marca}</Text>
                </View>
                <View testID={`${p.testID}-${j}-union-der`} style={[s.union, { backgroundColor: j === n - 1 ? 'transparent' : unidoDer ? c.accent : c.borderStandard }]} />
              </View>
              <Text numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.7}
                style={[tipo.caption, { color: e === 'ACTUAL' ? c.accentText : e === 'COMPLETADO' ? c.textPrimary : c.textSecondary, fontWeight: e === 'ACTUAL' ? '700' : '400', textAlign: 'center' }]}>
                {nombre}
              </Text>
            </Pressable>
          );
        })}
      </View>
      <View style={s.pieBarra}>
        <Text testID={`${p.testID}-actual`} numberOfLines={1} style={[tipo.footnote, { color: c.textPrimary, flexShrink: 1 }]}>{`Paso ${actual + 1} de ${n} · ${p.nombres[actual] ?? ''}`}</Text>
        <Text testID={`${p.testID}-completados`} style={[tipo.footnote, { color: c.textSecondary }]}>{`${hechos} de ${n} completados`}</Text>
      </View>
    </View>
  );
}

/** R12 (retoques 2): nombre anterior de la barra; se conserva para los llamadores y los tests de R12. */
export function IndicadorPasosDinamico(p: { testID: string; nombres: string[]; estados: EstadoPaso[]; titulo?: string; onIrA?: (j: number) => void }) {
  return <BarraPasos testID={p.testID} nombres={p.nombres} estados={p.estados} onIrA={p.onIrA} />;
}

/** Texto del botón de avance de un paso: «Continuar: <siguiente>» o, en el último, la acción final con una palabra. */
export const tituloAvance = (siguiente: string | null, accionFinal: string) => (siguiente ? `Continuar: ${siguiente}` : accionFinal);

/**
 * Tandas 2-3 · botones de un formulario por pasos (REG-PASOS v0.5): en el primer paso, un solo botón a todo el ancho; del
 * paso 2 en adelante, «‹ Atrás» y el de avance, mitad y mitad. Altura fija y UNA línea: si el texto no cabe, la letra se
 * reduce (`adjustsFontSizeToFit`); el botón nunca crece. Si falta algo, el botón se atenúa y debajo pone «Falta: …» en
 * ámbar (`warningText`), con la regla que ya tenía el formulario.
 */
export function BotonesPaso(p: {
  testIDAvance: string; titulo: string; onAvance: () => void; deshabilitado?: boolean; cargando?: boolean;
  testIDAtras?: string; onAtras?: () => void; faltas?: string[]; testIDFaltas?: string;
  /** Texto ya redactado por el formulario (p. ej. «Elige la habitación.»); si se da, sustituye a «Falta: …». */
  textoFalta?: string | null;
}) {
  const { tipo } = useEscala();
  const { c } = useTema();
  const off = !!p.deshabilitado || !!p.cargando;
  const faltas = p.faltas ?? [];
  const falta = p.textoFalta !== undefined ? p.textoFalta : faltas.length > 0 ? `Falta: ${faltas.join(', ')}.` : null;
  return (
    <View style={{ gap: espacio.s }}>
      <View style={s.botones}>
        {p.onAtras ? (
          <Pressable testID={p.testIDAtras} accessibilityRole="button" accessibilityLabel="Atrás" onPress={p.onAtras}
            style={({ pressed }) => [s.boton, { borderWidth: 1, borderColor: c.borderStandard, backgroundColor: c.surfacePrimary, opacity: pressed ? 0.8 : 1 }]}>
            <Text numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.6} style={[tipo.bodyEmphasis, { color: c.textPrimary }]}>‹ Atrás</Text>
          </Pressable>
        ) : null}
        <Pressable testID={p.testIDAvance} accessibilityRole="button" accessibilityLabel={p.titulo}
          accessibilityState={{ disabled: off, busy: !!p.cargando }} accessibilityHint={falta ?? undefined}
          disabled={off} onPress={p.onAvance}
          style={({ pressed }) => [s.boton, { backgroundColor: off ? c.surfaceSecondary : c.accent, opacity: pressed ? 0.85 : 1 }]}>
          {p.cargando ? <ActivityIndicator color={c.textSecondary} /> : (
            <Text testID={`${p.testIDAvance}-texto`} numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.6}
              style={[tipo.bodyEmphasis, { color: off ? c.textSecondary : c.onAccent }]}>{p.titulo}</Text>
          )}
        </Pressable>
      </View>
      {falta ? <Text testID={p.testIDFaltas} style={[tipo.footnote, { color: c.warningText }]}>{falta}</Text> : null}
    </View>
  );
}

const s = StyleSheet.create({
  pasos: { flexDirection: 'row', alignItems: 'flex-start' },
  paso: { flex: 1, alignItems: 'center', gap: 2, minHeight: TACTIL_MIN },
  filaCirculo: { flexDirection: 'row', alignItems: 'center', alignSelf: 'stretch' },
  union: { flex: 1, height: 2 },
  circulo: { width: 26, height: 26, borderRadius: 13, borderWidth: 1, alignItems: 'center', justifyContent: 'center' },
  pieBarra: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center', gap: espacio.s },
  botones: { flexDirection: 'row', gap: espacio.s },
  boton: { flex: 1, height: 52, borderRadius: radio.m, alignItems: 'center', justifyContent: 'center', paddingHorizontal: espacio.m },
  linea: { flexDirection: 'row', alignItems: 'center', gap: espacio.m, minHeight: TACTIL_MIN + 8, borderBottomWidth: StyleSheet.hairlineWidth, paddingVertical: espacio.s },
  cabBloque: { flexDirection: 'row', alignItems: 'center', gap: espacio.s },
  resumen: { borderRadius: radio.m, padding: espacio.m, gap: 2 },
});
