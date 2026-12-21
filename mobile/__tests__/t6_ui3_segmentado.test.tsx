// ============================================================
// GAPTO MOBILE 2027
// Fichero: t6_ui3_segmentado.test.tsx
// Ruta: mobile/__tests__/t6_ui3_segmentado.test.tsx
// Descripción: UI3 (decisión 17as, auditoría MOCK2; acta del iPhone del 2026-11-26, puntos 14 y 19: «una sola línea, para
//   toda la app»). `Segmentado unaLinea`: 4 o más opciones en UNA fila (sin rejilla ni flexWrap, segmentos flex 1, texto de
//   una línea que reduce la letra hasta 0,6), también con letra «Muy grande» (x1,35); `Segmentado vertical`: lista vertical
//   para etiquetas largas; sin ninguna de las dos, la rejilla 2x2 de R5 no cambia. Las pestañas de la ficha de vivienda y de
//   deuda y los «Decimales» usan `unaLinea`; «Se aplica a» y «Recordar para» NO usan `vertical` (17ba); `CampoFecha` no cambia (T3).
// Versión: 0.1.0 (F06 1220 UI3)
// Versión: 0.2.0 (F06 1220 UI4, decisión 17av): `unaLinea` = fila única con letra normal; con letra grande (la etiqueta más larga no cabe a ESCALA_LEGIBLE_SEGMENTADO, 0,75) pasa a rejilla 2x2 (2 filas de 2). Casos: x1,00, x1,15, x1,35 (máximo de la app), 320 pt, targets táctiles y función pura.
// Versión: 0.3.0 (F06 1220 PREF, decisión 17ba): «Se aplica a» y «Recordar para» ya no son `vertical` (prueba de uso invertida; el soporte `vertical` de Segmentado no cambia).
// Versión: 0.4.0 (F06 1221 BOTON-A · 17bn: ajuste mínimo por el botón A en formularios)
// ============================================================

import './tiempos_rn';
import { fireEvent, render, screen } from '@testing-library/react-native';
import React from 'react';
import { StyleSheet, Text } from 'react-native';
import { SafeAreaProvider } from 'react-native-safe-area-context';

import { Segmentado } from '../src/components/Basicos';
import { ESCALA_LEGIBLE_SEGMENTADO, unaFilaLegible } from '../src/domain/fila_chips';
import { ProveedorTema } from '../src/theme/tema';
import { FACTOR_TAMANO, TACTIL_MIN } from '../src/theme/tokens';
import { METRICAS } from './contratos_fixtures';

declare const __dirname: string;
const fs: { readFileSync(f: string, e: 'utf8'): string } = require('fs');
const path: { join(...p: string[]): string } = require('path');
const fuente = (...r: string[]) => fs.readFileSync(path.join(__dirname, '..', 'src', ...r), 'utf8');

const PESTANAS = [{ valor: 'R', etiqueta: 'Resumen' }, { valor: 'N', etiqueta: 'Rendim.' }, { valor: 'A', etiqueta: 'Actividad' }, { valor: 'M', etiqueta: 'Más' }];

function pintar(extra: { unaLinea?: boolean; vertical?: boolean }, tamano: 'NORMAL' | 'GRANDE' | 'MUY_GRANDE' = 'NORMAL') {
  return render(
    <SafeAreaProvider initialMetrics={METRICAS}>
      <ProveedorTema inicial={{ tema: 'CLARO', acento: 'VERDE', tamano }}>
        <Segmentado testIDBase="s" etiquetaGrupo="Pestañas" valor="R" onCambiar={() => undefined} opciones={PESTANAS} {...extra} />
      </ProveedorTema>
    </SafeAreaProvider>,
  );
}
const estilo = (id: string) => StyleSheet.flatten(screen.getByTestId(id).props.style);
const contenedor = () => StyleSheet.flatten(screen.getByLabelText('Pestañas').props.style);

const ANCHO_390 = 390 - 2 * 16;   // ancho del segmentado en un teléfono de 390 pt (márgenes de pantalla de 16)
const medir = (ancho: number) => fireEvent(screen.getByLabelText('Pestañas'), 'layout', { nativeEvent: { layout: { width: ancho, height: 52, x: 0, y: 0 } } });

describe('unaLinea con letra normal: una sola fila de 4', () => {
  test.each([['NORMAL' as const], ['GRANDE' as const]])('letra %s: sin flexWrap, segmentos flex 1, texto en una línea hasta 0,75', (tam) => {
    pintar({ unaLinea: true }, tam);
    medir(ANCHO_390);
    expect(contenedor().flexDirection).toBe('row');
    expect(contenedor().flexWrap).toBeUndefined();
    for (const v of ['R', 'N', 'A', 'M']) {
      const st = estilo(`s-${v}`);
      expect([st.flex, st.flexBasis, st.width, st.minWidth]).toEqual([1, undefined, undefined, 0]);
      expect(st.minHeight).toBeGreaterThanOrEqual(TACTIL_MIN);
    }
    const textos = screen.UNSAFE_getAllByType(Text);
    expect(textos).toHaveLength(4);
    for (const t of textos) expect([t.props.numberOfLines, t.props.adjustsFontSizeToFit, t.props.minimumFontScale]).toEqual([1, true, ESCALA_LEGIBLE_SEGMENTADO]);
  });
});

describe('unaLinea con letra grande: rejilla 2x2 (dos filas de dos)', () => {
  test('x1,35 (máximo de la app) en 390 pt: flexWrap con segmentos del 48 % (2 por fila), sin encoger por debajo de 0,75, targets >= 44', () => {
    expect(FACTOR_TAMANO.MUY_GRANDE).toBe(1.35);
    pintar({ unaLinea: true }, 'MUY_GRANDE');
    medir(ANCHO_390);
    expect(contenedor().flexWrap).toBe('wrap');
    const anchos = ['R', 'N', 'A', 'M'].map((v) => { const st = estilo(`s-${v}`); expect(st.minHeight).toBeGreaterThanOrEqual(TACTIL_MIN); return [st.flexBasis, st.width, st.flexGrow]; });
    expect(anchos).toEqual(Array(4).fill(['48%', '48%', 0]));         // 48 % + 48 % + huecos = 2 por fila: 4 opciones = 2 filas
    for (const t of screen.UNSAFE_getAllByType(Text)) expect(t.props.minimumFontScale).toBe(ESCALA_LEGIBLE_SEGMENTADO);
  });
  test('x1,35 con 320 pt medidos: 2x2', () => {
    pintar({ unaLinea: true }, 'MUY_GRANDE');
    medir(320);
    expect(contenedor().flexWrap).toBe('wrap');
  });
});

describe('unaFilaLegible (criterio declarado: ESCALA_LEGIBLE_SEGMENTADO = 0,75)', () => {
  const E = PESTANAS.map((p) => p.etiqueta);
  test('«Actividad» en 358 pt: x1,00 y x1,15 caben en una fila; x1,35 no', () => {
    expect(ESCALA_LEGIBLE_SEGMENTADO).toBe(0.75);
    expect(unaFilaLegible(E, ANCHO_390, 17 * 1.0)).toBe(true);
    expect(unaFilaLegible(E, ANCHO_390, 17 * FACTOR_TAMANO.GRANDE)).toBe(true);
    expect(unaFilaLegible(E, ANCHO_390, 17 * FACTOR_TAMANO.MUY_GRANDE)).toBe(false);
  });
  test('«Decimales» (0 a 6, un carácter) cabe siempre; una etiqueta larga no cabe ni con letra normal en 320 pt', () => {
    expect(unaFilaLegible(['0', '1', '2', '3', '4', '5', '6'], 320, 17 * 1.35)).toBe(true);
    expect(unaFilaLegible(['Resumen financiero', 'Rendimientos', 'Actividad', 'Más'], 320, 17)).toBe(false);
  });
});

test('sin unaLinea ni vertical, 4 opciones siguen en rejilla 2x2 (R5 intacto) y con 0,75', () => {
  pintar({});
  expect(contenedor().flexWrap).toBe('wrap');
  expect(estilo('s-R').flexBasis).toBe('48%');
  for (const t of screen.UNSAFE_getAllByType(Text)) expect(t.props.minimumFontScale).toBe(0.75);
});

test('vertical: una opción por línea, ancho completo, sin rejilla', () => {
  pintar({ vertical: true });
  expect(contenedor().flexDirection).toBe('column');
  expect(contenedor().flexWrap).toBeUndefined();
  for (const v of ['R', 'N', 'A', 'M']) {
    const st = estilo(`s-${v}`);
    expect([st.alignSelf, st.flexBasis, st.width]).toEqual(['stretch', undefined, undefined]);
  }
});

test('usos: pestañas de vivienda y deuda y Decimales en unaLinea; Se aplica a y Recordar para YA NO vertical (17ba); CampoFecha intacto', () => {
  expect(fuente('screens', 'PatrimonioScreens.tsx')).toMatch(/unaLinea valor=\{pestana\} onCambiar=\{setPestana\} testIDBase="pat-ficha-pestana"/);
  expect(fuente('screens', 'DeudasScreens.tsx')).toMatch(/unaLinea valor=\{pestana\} onCambiar=\{setPestana\} testIDBase="pat-deuda-pestana"/);
  expect(fuente('components', 'NuevaMagnitud.tsx')).toMatch(/<OpcionesBotonA<string>\s+testIDBase="nuevamag-decimales"/);
  expect(fuente('screens', 'PreferenciasAjustesScreen.tsx')).toMatch(/testIDBase="ajpref-ambito"/);
  expect(fuente('screens', 'PreferenciasAjustesScreen.tsx')).not.toMatch(/testIDBase="ajpref-ambito"\s+vertical/);
  expect(fuente('components', 'GuardarPreferencia.tsx')).toMatch(/testIDBase="pref-ambito"/);
  expect(fuente('components', 'GuardarPreferencia.tsx')).not.toMatch(/testIDBase="pref-ambito"\s+vertical/);
  expect(fuente('components', 'CampoFecha.tsx')).not.toMatch(/Segmentado|unaLinea/);
});
