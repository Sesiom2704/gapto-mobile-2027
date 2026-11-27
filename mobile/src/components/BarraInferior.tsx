// ============================================================
// GAPTO MOBILE 2027
// Fichero: BarraInferior.tsx
// Ruta: mobile/src/components/BarraInferior.tsx
// Descripción: Barra inferior con los cinco destinos estables de F09 BLOQUE A (Inicio, Día a día, Mes, Patrimonio, Más). Silenciosa (HOME-01 §6). Se oculta en tareas CREATE/EDIT: la oculta App, no este componente.
// Versión: 0.1.0
// Versión: 0.2.0 (F05-05 K3 §2.8; F05 §49.4 A12): el icono de «Mes» se alinea con HOME-01 v0.3 (calendario: `calendar-outline` / `calendar`) en lugar de `stats-chart`.
// Versión: 0.3.0 (F06-M1 Tokens, V1 con anillo (F06-D003; dictamen PT-01..PT-12 del 2026-11-05)): el destino activo (icono y texto) usa `accentText`; el subrayado de la pestaña conserva `accent`.
// Versión: 0.3.1 (ADENDA_13 C; AJ-SET-APA-04): `tipo`/`importe`/`escalarTexto` se leen con useEscala() (escala del proveedor, no global); migración mecánica, sin cambio de tamaños.
// ============================================================

import { Ionicons } from '@expo/vector-icons';
import React from 'react';
import { Pressable, StyleSheet, Text, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { useEscala, useTema } from '../theme/tema';
import { espacio, TACTIL_MIN } from '../theme/tokens';

export type Destino = 'INICIO' | 'DIA' | 'MES' | 'PATRIMONIO' | 'MAS';

const DESTINOS: { id: Destino; etiqueta: string; icono: keyof typeof Ionicons.glyphMap; activo: keyof typeof Ionicons.glyphMap }[] = [
  { id: 'INICIO', etiqueta: 'Inicio', icono: 'home-outline', activo: 'home' },
  { id: 'DIA', etiqueta: 'Día a día', icono: 'list-outline', activo: 'list' },
  { id: 'MES', etiqueta: 'Mes', icono: 'calendar-outline', activo: 'calendar' },
  { id: 'PATRIMONIO', etiqueta: 'Patrimonio', icono: 'pie-chart-outline', activo: 'pie-chart' },
  { id: 'MAS', etiqueta: 'Más', icono: 'ellipsis-horizontal', activo: 'ellipsis-horizontal' },
];

export function BarraInferior({ actual, onCambiar }: { actual: Destino; onCambiar: (d: Destino) => void }) {
  const { tipo } = useEscala();
  const { c } = useTema();
  const inset = useSafeAreaInsets();
  return (
    <View
      accessibilityRole="tablist"
      style={[s.barra, { backgroundColor: c.surfacePrimary, borderTopColor: c.borderDefault, paddingBottom: Math.max(inset.bottom, espacio.s) }]}
    >
      {DESTINOS.map((d) => {
        const sel = d.id === actual;
        const color = sel ? c.accentText : c.textSecondary;
        return (
          <Pressable
            key={d.id}
            testID={`tab-${d.id}`}
            accessibilityRole="tab"
            accessibilityState={{ selected: sel }}
            accessibilityLabel={d.etiqueta}
            onPress={() => onCambiar(d.id)}
            style={s.item}
          >
            <Ionicons name={sel ? d.activo : d.icono} size={22} color={color} />
            <Text style={[tipo.caption, { color, fontWeight: sel ? '600' : '400' }]} numberOfLines={1}>
              {d.etiqueta}
            </Text>
          </Pressable>
        );
      })}
    </View>
  );
}

const s = StyleSheet.create({
  barra: { flexDirection: 'row', borderTopWidth: StyleSheet.hairlineWidth, paddingTop: espacio.s },
  item: { flex: 1, alignItems: 'center', justifyContent: 'center', minHeight: TACTIL_MIN, gap: 2 },
});
