// ============================================================
// GAPTO MOBILE 2027
// Fichero: OpcionesBotonA.tsx
// Ruta: mobile/src/components/OpcionesBotonA.tsx
// Descripción: «Botón de opción A» (decisiones 17bn y 17bo; lámina INV v0.12, sección «0 · Botón de opción A en los formularios», E2): selector de opciones DENTRO de formularios.
//   Rectángulo de esquinas suaves, fondo claro, borde de acento y «✓ » en el seleccionado; las opciones que no caben en una fila pasan a la siguiente (2–3 filas).
//   `OpcionBotonA` es la opción suelta (misma API que `Chip`: etiqueta, seleccionado, onPress, testID, accesibilidad, deshabilitado) para los grupos que cada pantalla ya compone.
//   `OpcionesBotonA` es el grupo con la API de `Segmentado` (opciones, valor, onCambiar, testIDBase, etiquetaGrupo): `${testIDBase}-${valor}` por opción, rol radiogroup/radio.
//   NO es para filtros, chips de periodo ni pestañas (esos siguen en `Chip`/`FilaChips`/`Segmentado`/`SelectorPestanas`), ni para botones de acción.
//   Solo tokens del Design System (theme/tokens, theme/tema); sin literales de color.
// Versión: 0.1.0 (F06 1221 BOTON-A · decisiones 17bn y 17bo)
// ============================================================

import React from 'react';
import { Pressable, StyleSheet, Text, View } from 'react-native';

import { useEscala, useTema } from '../theme/tema';
import { espacio, radio, TACTIL_MIN } from '../theme/tokens';

/** Marca del seleccionado (la misma «✓ » del `Chip`, para que los textos de las pantallas no cambien). */
export const MARCA_BOTON_A = '✓ ';

export function OpcionBotonA(p: {
  etiqueta: string;
  seleccionado: boolean;
  onPress: () => void;
  testID?: string;
  accesibilidad?: string;
  deshabilitado?: boolean;
  /** `checkbox` (por defecto, como `Chip`) o `radio` (dentro de `OpcionesBotonA`). */
  rol?: 'checkbox' | 'radio';
  /** Dentro de `OpcionesBotonA`: reparte el ancho sobrante de la fila. */
  crecer?: boolean;
}) {
  const { tipo } = useEscala();
  const { c } = useTema();
  const rol = p.rol ?? 'checkbox';
  return (
    <Pressable
      testID={p.testID}
      accessibilityRole={rol}
      accessibilityState={rol === 'radio' ? { selected: p.seleccionado, checked: p.seleccionado, disabled: !!p.deshabilitado } : { checked: p.seleccionado, disabled: !!p.deshabilitado }}
      accessibilityLabel={p.accesibilidad ?? p.etiqueta}
      disabled={p.deshabilitado}
      onPress={p.onPress}
      style={[
        s.opcion,
        p.crecer && s.crece,
        {
          borderColor: p.seleccionado ? c.accent : c.borderStandard,
          borderWidth: p.seleccionado ? 1.5 : 1,
          backgroundColor: p.seleccionado ? c.accentSurface : c.surfacePrimary,
          opacity: p.deshabilitado ? 0.5 : 1,
        },
      ]}
    >
      <Text style={[tipo.subheadline, s.texto, { color: p.seleccionado ? c.accentText : c.textPrimary, fontWeight: p.seleccionado ? '600' : '400' }]}>
        {p.seleccionado ? MARCA_BOTON_A : ''}
        {p.etiqueta}
      </Text>
    </Pressable>
  );
}

/** Grupo de opciones (API de `Segmentado`): ninguna opción preseleccionada si `valor` es null. */
export function OpcionesBotonA<T extends string | boolean>(p: {
  opciones: { valor: T; etiqueta: string; deshabilitada?: boolean }[];
  valor: T | null;
  onCambiar: (v: T) => void;
  testIDBase: string;
  etiquetaGrupo: string;
}) {
  return (
    <View accessibilityRole="radiogroup" accessibilityLabel={p.etiquetaGrupo} style={s.grupo}>
      {p.opciones.map((o) => (
        <OpcionBotonA
          key={String(o.valor)}
          testID={`${p.testIDBase}-${String(o.valor)}`}
          rol="radio"
          crecer
          etiqueta={o.etiqueta}
          seleccionado={p.valor === o.valor}
          deshabilitado={o.deshabilitada}
          onPress={() => p.onCambiar(o.valor)}
        />
      ))}
    </View>
  );
}

const s = StyleSheet.create({
  grupo: { flexDirection: 'row', flexWrap: 'wrap', gap: espacio.s },
  opcion: { minHeight: TACTIL_MIN, borderRadius: radio.s, paddingHorizontal: espacio.m, paddingVertical: espacio.xs, justifyContent: 'center', alignSelf: 'flex-start', maxWidth: '100%' },
  crece: { flexGrow: 1, alignItems: 'center' },
  texto: { flexShrink: 1 },
});
