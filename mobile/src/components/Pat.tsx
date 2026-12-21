// ============================================================
// GAPTO MOBILE 2027
// Fichero: Pat.tsx
// Ruta: mobile/src/components/Pat.tsx
// Descripción: Piezas comunes de B3-UI · Patrimonio y Mis deudas (lámina F06-06 PAT v0.18): cifra con su estado (etiqueta «parcial», «sin dato», «no aplica», «más adelante» o «no incluida», rótulo «Subtotal conocido» y causa en una línea; DS-RULE-39/40), fila etiqueta–cifra, selector Mi parte / Total, hoja con ✕ que se cierra también tocando fuera (patrón de HojaTipos), barras de una serie calculada con sus huecos (sin interpolar ni dibujar 0) y su tabla «Ver datos» (C6). Reutiliza Velo, Segmentado y los tokens del Design System; iconos Ionicons outline.
// Versión: 0.1.0 (F06 TU-F06 B3-UI, rama b3-ui-pat; mandato de auditoría y B3-UI v1.0, PARTE 2; decisión 13g)
// Versión: 0.2.0 (F06 B3-UI diseño tras S-PROX, rama b3-ui-pat-diseno; decisión 14t-3/14t-4): D3/D6 la fila etiqueta–cifra lleva el
// Versión: 0.3.0 (F06 1221 BOTON-A · decisiones 17bn y 17bo): etiqueta de estado solo con color, sin fondo ni borde.
//   relleno horizontal del sistema (espacio.m, como FilaLista y ef.filaTarjeta) y hay una fila de navegación común (FilaNav)
//   sobre ef.filaTarjeta; R7 el contenedor de cada barra se estira al ancho de su columna (antes medía 0 y la barra no se veía).
// ============================================================

import { Ionicons } from '@expo/vector-icons';
import React from 'react';
import { KeyboardAvoidingView, Platform, Pressable, ScrollView, StyleSheet, Text, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import type { BasePat } from '../api/patrimonio_pat';
import { alturas, Cifra, PuntoDibujo, ROTULO_HUECO, ROTULO_SERIE, TEXTO_BASE } from '../domain/pat_vista';
import { useEscala, useTema } from '../theme/tema';
import { espacio, radio, TACTIL_MIN } from '../theme/tokens';
import { Segmentado, Velo } from './Basicos';
import { estilosFormulario as ef } from './Formulario';

/** Chip del estado de una cifra (neutro, no de error). */
export function EtiquetaEstado({ cifra, testID }: { cifra: Cifra; testID?: string }) {
  const { tipo } = useEscala();
  const { c } = useTema();
  if (!cifra.etiqueta) return null;
  // 17bn: la etiqueta de estado lleva solo color (sin fondo ni borde).
  const color = cifra.etiqueta === 'parcial' ? c.warningText : c.textSecondary;
  return (
    <View testID={testID} style={s.chip}>
      <Text style={[tipo.caption, { color }]}>{cifra.etiqueta}</Text>
    </View>
  );
}

/** Una cifra grande o normal con su estado; tocar la etiqueta abre «Qué falta» si se da `onQueFalta`. */
export function CifraVista(p: { cifra: Cifra; testID: string; grande?: boolean; centrada?: boolean; onQueFalta?: () => void }) {
  const { tipo, importe } = useEscala();
  const { c } = useTema();
  const estilo = p.grande ? importe.hero : importe.secondary;
  const etiqueta = <EtiquetaEstado cifra={p.cifra} testID={`${p.testID}-etiqueta`} />;
  return (
    <View testID={p.testID} accessible accessibilityLabel={[p.cifra.texto, p.cifra.rotulo, p.cifra.etiqueta, p.cifra.causa].filter(Boolean).join('. ')}
      style={{ alignItems: p.centrada ? 'center' : 'flex-end', gap: 2 }}>
      {p.cifra.rotulo ? <Text testID={`${p.testID}-rotulo`} style={[tipo.caption, { color: c.textSecondary }]}>{p.cifra.rotulo}</Text> : null}
      <View style={{ flexDirection: 'row', alignItems: 'center', gap: espacio.s }}>
        <Text testID={`${p.testID}-texto`} numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.6}
          style={[estilo, { color: p.cifra.atenuada ? c.textSecondary : c.textPrimary }]}>{p.cifra.texto}</Text>
        {p.onQueFalta && p.cifra.etiqueta ? (
          <Pressable testID={`${p.testID}-que-falta`} accessibilityRole="button" accessibilityLabel="Qué falta" onPress={p.onQueFalta} hitSlop={10}>
            {etiqueta}
          </Pressable>
        ) : etiqueta}
      </View>
      {p.cifra.causa ? <Text testID={`${p.testID}-causa`} style={[tipo.caption, { color: c.textSecondary, textAlign: p.centrada ? 'center' : 'right' }]}>{p.cifra.causa}</Text> : null}
    </View>
  );
}

/** Fila «Etiqueta ............ cifra». */
export function FilaCifra(p: { etiqueta: string; cifra: Cifra; testID: string; onPress?: () => void; ultima?: boolean; nota?: string }) {
  const { tipo } = useEscala();
  const { c } = useTema();
  const cuerpo = (
    <View style={[s.filaCifra, !p.ultima && { borderBottomColor: c.borderDefault, borderBottomWidth: StyleSheet.hairlineWidth }]}>
      <View style={{ flex: 1, gap: 2 }}>
        <Text style={[tipo.body, { color: c.textPrimary }]}>{p.etiqueta}</Text>
        {p.nota ? <Text style={[tipo.caption, { color: c.textSecondary }]}>{p.nota}</Text> : null}
      </View>
      <View style={{ flexShrink: 1, maxWidth: '60%' }}>
        <CifraVista cifra={p.cifra} testID={`${p.testID}-cifra`} />
      </View>
      {p.onPress ? <Ionicons name="chevron-forward" size={18} color={c.textSecondary} /> : null}
    </View>
  );
  if (!p.onPress) return <View testID={p.testID}>{cuerpo}</View>;
  return (
    <Pressable testID={p.testID} accessibilityRole="button" accessibilityLabel={`${p.etiqueta}. ${p.cifra.texto}`} onPress={p.onPress} style={({ pressed }) => ({ opacity: pressed ? 0.7 : 1 })}>
      {cuerpo}
    </Pressable>
  );
}

/** Fila de navegación dentro de una `Tarjeta`, con las medidas de `FilaLista` (ef.filaTarjeta): icono opcional, título, detalle y «›». */
export function FilaNav(p: {
  testID: string;
  titulo: string;
  onPress: () => void;
  icono?: React.ComponentProps<typeof Ionicons>['name'];
  detalle?: string;
  ultima?: boolean;
  apagada?: boolean;
}) {
  const { tipo } = useEscala();
  const { c } = useTema();
  return (
    <Pressable testID={p.testID} accessibilityRole="button" accessibilityLabel={[p.titulo, p.detalle].filter(Boolean).join('. ')} onPress={p.onPress}
      style={({ pressed }) => [ef.filaTarjeta, s.filaNav, !p.ultima && { borderBottomColor: c.borderDefault, borderBottomWidth: StyleSheet.hairlineWidth }, { opacity: pressed ? 0.7 : p.apagada ? 0.5 : 1 }]}>
      {p.icono ? <Ionicons name={p.icono} size={22} color={c.accentText} /> : null}
      <View style={{ flex: 1, gap: 2 }}>
        <Text style={[tipo.body, { color: c.textPrimary }]}>{p.titulo}</Text>
        {p.detalle ? <Text testID={`${p.testID}-detalle`} style={[tipo.caption, { color: c.textSecondary }]}>{p.detalle}</Text> : null}
      </View>
      <Ionicons name="chevron-forward" size={18} color={c.textSecondary} />
    </Pressable>
  );
}

export function SelectorBase(p: { valor: BasePat; onCambiar: (b: BasePat) => void; testIDBase: string }) {
  return (
    <Segmentado<BasePat>
      opciones={[{ valor: 'MI_PARTE', etiqueta: TEXTO_BASE.MI_PARTE }, { valor: 'TOTAL', etiqueta: TEXTO_BASE.TOTAL }]}
      valor={p.valor}
      onCambiar={p.onCambiar}
      testIDBase={p.testIDBase}
      etiquetaGrupo="Perspectiva"
    />
  );
}

/** Hoja inferior con ✕; se cierra también tocando fuera. Con teclado abierto, el contenido sube y los botones siguen accesibles. */
export function HojaPat(p: { titulo: string; testID: string; onCerrar: () => void; children: React.ReactNode }) {
  const { tipo } = useEscala();
  const { c } = useTema();
  const inset = useSafeAreaInsets();
  return (
    <View style={StyleSheet.absoluteFill}>
      <Velo />
      <KeyboardAvoidingView behavior={Platform.OS === 'ios' ? 'padding' : undefined} style={s.contenedor}>
        <Pressable testID={`${p.testID}-fuera`} accessibilityRole="button" accessibilityLabel="Cerrar" onPress={p.onCerrar} style={StyleSheet.absoluteFill} />
        <View testID={p.testID} accessibilityViewIsModal onAccessibilityEscape={p.onCerrar}
          style={[s.hoja, { backgroundColor: c.background, paddingBottom: inset.bottom + espacio.l }]}>
          <View style={[s.asa, { backgroundColor: c.borderStandard }]} />
          <View style={{ flexDirection: 'row', alignItems: 'center' }}>
            <Text accessibilityRole="header" style={[tipo.titleSmall, { color: c.textPrimary, flex: 1 }]}>{p.titulo}</Text>
            <Pressable testID={`${p.testID}-cerrar`} accessibilityRole="button" accessibilityLabel="Cerrar" hitSlop={12} onPress={p.onCerrar}>
              <Ionicons name="close" size={24} color={c.textSecondary} />
            </Pressable>
          </View>
          <ScrollView keyboardShouldPersistTaps="handled" contentContainerStyle={{ gap: espacio.m }}>{p.children}</ScrollView>
        </View>
      </KeyboardAvoidingView>
    </View>
  );
}

/** Barras de una serie calculada (G-06): rótulo fijo, huecos marcados «Sin dato», sin interpolar ni dibujar 0. */
export function BarrasSerie(p: { titulo: string; puntos: PuntoDibujo[]; testID: string; onVerDatos: () => void; onTocarMes?: (pt: PuntoDibujo) => void; seleccionado?: string | null }) {
  const { tipo } = useEscala();
  const { c } = useTema();
  const h = alturas(p.puntos);
  const ALTO = 120;
  return (
    <View testID={p.testID} style={{ gap: espacio.s }}>
      <Text style={[tipo.bodyEmphasis, { color: c.textPrimary }]}>{p.titulo}</Text>
      <Text testID={`${p.testID}-rotulo`} style={[tipo.caption, { color: c.textSecondary }]}>{ROTULO_SERIE}</Text>
      <View style={[s.barras, { height: ALTO + 24 }]}>
        {p.puntos.map((pt, i) => {
          const alto = h[i];
          const negativo = pt.numero !== null && pt.numero < 0;
          return (
            <Pressable key={pt.mes} testID={`${p.testID}-mes-${pt.mes}`} accessibilityRole="button"
              accessibilityLabel={`${pt.etiqueta}: ${alto === null ? ROTULO_HUECO : pt.cifra.texto}`}
              onPress={() => p.onTocarMes?.(pt)} style={s.columna}>
              <View testID={`${p.testID}-contenedor-${pt.mes}`} style={{ height: ALTO, alignSelf: 'stretch', justifyContent: 'flex-end', alignItems: 'center' }}>
                {alto === null ? (
                  <Text testID={`${p.testID}-hueco-${pt.mes}`} style={[tipo.caption, { color: c.textSecondary }]}>·</Text>
                ) : (
                  <View testID={`${p.testID}-barra-${pt.mes}`}
                    style={{ width: '70%', height: Math.max(2, alto * ALTO), borderRadius: radio.xs,
                      backgroundColor: negativo ? c.critical : c.accent, opacity: p.seleccionado && p.seleccionado !== pt.mes ? 0.5 : 1 }} />
                )}
              </View>
              <Text numberOfLines={1} style={[tipo.caption, { color: c.textSecondary }]}>{pt.etiqueta.slice(0, 3)}</Text>
            </Pressable>
          );
        })}
      </View>
      <View style={{ flexDirection: 'row', gap: espacio.m, alignItems: 'center' }}>
        <View style={[s.leyenda, { backgroundColor: c.accent }]} /><Text style={[tipo.caption, { color: c.textSecondary }]}>Positivo</Text>
        <View style={[s.leyenda, { backgroundColor: c.critical }]} /><Text style={[tipo.caption, { color: c.textSecondary }]}>Negativo</Text>
        <Text style={[tipo.caption, { color: c.textSecondary }]}>· = {ROTULO_HUECO.toLowerCase()}</Text>
      </View>
      <Pressable testID={`${p.testID}-ver-datos`} accessibilityRole="button" onPress={p.onVerDatos} style={{ minHeight: TACTIL_MIN, justifyContent: 'center' }}>
        <Text style={[tipo.body, { color: c.accentText }]}>Ver datos</Text>
      </Pressable>
    </View>
  );
}

/** C6: la gráfica en tabla. Un hueco dice «Sin dato» con su causa. */
export function TablaSerie(p: { puntos: PuntoDibujo[]; testID: string }) {
  const { tipo } = useEscala();
  const { c } = useTema();
  return (
    <View testID={p.testID}>
      {p.puntos.map((pt) => (
        <View key={pt.mes} style={[s.filaCifra, { borderBottomColor: c.borderDefault, borderBottomWidth: StyleSheet.hairlineWidth }]}>
          <Text style={[tipo.body, { color: c.textPrimary, flex: 1 }]}>{pt.etiqueta}</Text>
          <View style={{ maxWidth: '65%' }}>
            <CifraVista cifra={pt.numero === null ? { ...pt.cifra, texto: ROTULO_HUECO } : pt.cifra} testID={`${p.testID}-${pt.mes}`} />
          </View>
        </View>
      ))}
    </View>
  );
}

const s = StyleSheet.create({
  chip: { paddingVertical: 2 },
  filaCifra: { flexDirection: 'row', alignItems: 'center', gap: espacio.m, minHeight: TACTIL_MIN, paddingVertical: espacio.s, paddingHorizontal: espacio.m },
  filaNav: { justifyContent: 'flex-start', gap: espacio.m },
  contenedor: { flex: 1, justifyContent: 'flex-end' },
  hoja: { borderTopLeftRadius: radio.xl, borderTopRightRadius: radio.xl, padding: espacio.l, gap: espacio.m, maxHeight: '85%' },
  asa: { alignSelf: 'center', width: 36, height: 5, borderRadius: 3 },
  barras: { flexDirection: 'row', alignItems: 'flex-end', gap: 2 },
  columna: { flex: 1, alignItems: 'center', gap: 4 },
  leyenda: { width: 10, height: 10, borderRadius: 2 },
});
