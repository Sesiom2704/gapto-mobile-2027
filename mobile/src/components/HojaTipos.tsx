// ============================================================
// GAPTO MOBILE 2027
// Fichero: HojaTipos.tsx
// Ruta: mobile/src/components/HojaTipos.tsx
// Descripción: Hoja «¿Qué quieres registrar?» (F05-04 J2 §2.2; F05 §46.3 A1; lámina REG-DYN T01): Gasto, Ingreso y Entre cuentas, SIN preselección; nota de devolución y «Cancelar». La abre «Registrar» de Inicio y el botón «Tipo» del formulario antes del primer envío.
// Versión: 0.1.0 (F05-03/F05-04 J2 §2.2)
// Versión: 0.1.1 (F06-M1 Tokens, V1 con anillo (F06-D003; dictamen PT-01..PT-12 del 2026-11-05)): el texto y los iconos con significado usan los tokens de rol (`accentText`, `criticalText`, `positiveText`, `warningText`); los rellenos semánticos siguen solo como relleno, borde o fondo.
// Versión: 0.2.0 (F06 T6 · 8b, W1′ de ADENDA_06; checklist B, B4/B5 estándar de hojas): «¿Qué quieres registrar?» se cierra también con «✕» en la cabecera y tocando fuera, sin cambiar de tipo («Cancelar» se conserva).
// Versión: 0.2.1 (ADENDA_13 C; AJ-SET-APA-04): `tipo`/`importe`/`escalarTexto` se leen con useEscala() (escala del proveedor, no global); migración mecánica, sin cambio de tamaños.
// Versión: 0.3.0 (F06 UXF N3 D3–D5, CONTRATO_N3_D3_D5_v0.4 (d3d0d3cf…2a5a) + ADENDA_CONTRATO_N3_v0.4-A (fcdba7cd…d61b); rama t6-n3-d3d5, sin integrar): N3 D3 (F3): se retira «Cancelar» (`tipos-cancelar`); la hoja ya se cerraba con ✕ y tocando fuera (`onCancelar`). Se añade `onAccessibilityEscape` con el mismo `onCancelar`.
// ============================================================

import { Ionicons } from '@expo/vector-icons';
import React from 'react';
import { Pressable, StyleSheet, Text, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { NOTA_DEVOLUCION, TipoRegistro, TIPOS_REGISTRO } from '../domain/registro';
import { useEscala, useTema } from '../theme/tema';
import { espacio, radio, TACTIL_MIN } from '../theme/tokens';
import { Velo } from './Basicos';

const ICONO: Record<TipoRegistro, React.ComponentProps<typeof Ionicons>['name']> = {
  GASTO: 'arrow-up-circle-outline',
  INGRESO: 'arrow-down-circle-outline',
  TRANSFERENCIA: 'swap-horizontal-outline',
};

export function HojaTipos(p: { actual?: TipoRegistro | null; onElegir: (t: TipoRegistro) => void; onCancelar: () => void }) {
  const { tipo } = useEscala();
  const { c } = useTema();
  const inset = useSafeAreaInsets();
  return (
    <View style={StyleSheet.absoluteFill}>
      <Velo />
      <View style={s.contenedor}>
        <Pressable testID="hoja-tipos-fuera" accessibilityRole="button" accessibilityLabel="Cerrar sin cambiar" onPress={p.onCancelar} style={StyleSheet.absoluteFill} />
        <View testID="hoja-tipos" accessibilityViewIsModal onAccessibilityEscape={p.onCancelar} style={[s.hoja, { backgroundColor: c.background, paddingBottom: inset.bottom + espacio.l }]}>
          <View style={[s.asa, { backgroundColor: c.borderStandard }]} />
          <View style={{ flexDirection: 'row', alignItems: 'center' }}>
            <Text accessibilityRole="header" style={[tipo.titleSmall, { color: c.textPrimary, flex: 1 }]}>¿Qué quieres registrar?</Text>
            <Pressable testID="hoja-tipos-cerrar" accessibilityRole="button" accessibilityLabel="Cerrar sin cambiar" hitSlop={12} onPress={p.onCancelar}>
              <Ionicons name="close" size={24} color={c.textSecondary} />
            </Pressable>
          </View>
          {TIPOS_REGISTRO.map((t) => (
            <Pressable
              key={t.tipo}
              testID={`tipo-${t.tipo}`}
              accessibilityRole="button"
              accessibilityLabel={`${t.titulo}. ${t.subtitulo}`}
              accessibilityState={{ selected: p.actual === t.tipo }}
              onPress={() => p.onElegir(t.tipo)}
              style={({ pressed }) => [s.fila, { backgroundColor: c.surfacePrimary, borderColor: c.borderDefault, opacity: pressed ? 0.8 : 1 }]}
            >
              <Ionicons name={ICONO[t.tipo]} size={26} color={c.accentText} />
              <View style={{ flex: 1 }}>
                <Text style={[tipo.bodyEmphasis, { color: c.textPrimary }]}>{t.titulo}</Text>
                <Text style={[tipo.footnote, { color: c.textSecondary }]}>{t.subtitulo}</Text>
              </View>
              <Ionicons name="chevron-forward" size={18} color={c.textSecondary} />
            </Pressable>
          ))}
          <Text testID="nota-devolucion" style={[tipo.footnote, { color: c.textSecondary }]}>{NOTA_DEVOLUCION}</Text>
        </View>
      </View>
    </View>
  );
}

const s = StyleSheet.create({
  contenedor: { flex: 1, justifyContent: 'flex-end' },
  hoja: { borderTopLeftRadius: radio.xl, borderTopRightRadius: radio.xl, padding: espacio.l, gap: espacio.m },
  asa: { alignSelf: 'center', width: 36, height: 5, borderRadius: 3 },
  fila: { flexDirection: 'row', alignItems: 'center', gap: espacio.m, borderRadius: radio.m, borderWidth: StyleSheet.hairlineWidth, padding: espacio.m, minHeight: TACTIL_MIN + 16 },
});
