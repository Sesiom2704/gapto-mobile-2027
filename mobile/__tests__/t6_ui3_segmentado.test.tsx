// ============================================================
// GAPTO MOBILE 2027
// Fichero: t6_ui3_segmentado.test.tsx
// Ruta: mobile/__tests__/t6_ui3_segmentado.test.tsx
// Descripción: UI3 (decisión 17as, auditoría MOCK2; acta del iPhone del 2026-11-26, puntos 14 y 19: «una sola línea, para
//   toda la app»). `Segmentado unaLinea`: 4 o más opciones en UNA fila (sin rejilla ni flexWrap, segmentos flex 1, texto de
//   una línea que reduce la letra hasta 0,6), también con letra «Muy grande» (x1,35); `Segmentado vertical`: lista vertical
//   para etiquetas largas; sin ninguna de las dos, la rejilla 2x2 de R5 no cambia. Las pestañas de la ficha de vivienda y de
//   deuda y los «Decimales» usan `unaLinea`; «Se aplica a» y «Recordar para» usan `vertical`; `CampoFecha` no cambia (T3).
// Versión: 0.1.0 (F06 1220 UI3)
// ============================================================

import './tiempos_rn';
import { render, screen } from '@testing-library/react-native';
import React from 'react';
import { StyleSheet, Text } from 'react-native';
import { SafeAreaProvider } from 'react-native-safe-area-context';

import { Segmentado } from '../src/components/Basicos';
import { ESCALA_MINIMA_CHIP } from '../src/domain/fila_chips';
import { ProveedorTema } from '../src/theme/tema';
import { METRICAS } from './contratos_fixtures';

declare const __dirname: string;
const fs: { readFileSync(f: string, e: 'utf8'): string } = require('fs');
const path: { join(...p: string[]): string } = require('path');
const fuente = (...r: string[]) => fs.readFileSync(path.join(__dirname, '..', 'src', ...r), 'utf8');

const PESTANAS = [{ valor: 'R', etiqueta: 'Resumen' }, { valor: 'N', etiqueta: 'Rendim.' }, { valor: 'A', etiqueta: 'Actividad' }, { valor: 'M', etiqueta: 'Más' }];

function pintar(extra: { unaLinea?: boolean; vertical?: boolean }, tamano: 'NORMAL' | 'MUY_GRANDE' = 'NORMAL') {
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

describe.each([['NORMAL' as const], ['MUY_GRANDE' as const]])('unaLinea con letra %s', (tam) => {
  test('4 opciones en una sola fila: sin flexWrap, segmentos flex 1 sin base porcentual, texto en una línea hasta 0,6', () => {
    pintar({ unaLinea: true }, tam);
    expect(contenedor().flexDirection).toBe('row');
    expect(contenedor().flexWrap).toBeUndefined();
    for (const v of ['R', 'N', 'A', 'M']) {
      const st = estilo(`s-${v}`);
      expect([st.flex, st.flexBasis, st.width, st.minWidth]).toEqual([1, undefined, undefined, 0]);
    }
    const textos = screen.UNSAFE_getAllByType(Text);
    expect(textos).toHaveLength(4);
    for (const t of textos) expect([t.props.numberOfLines, t.props.adjustsFontSizeToFit, t.props.minimumFontScale]).toEqual([1, true, ESCALA_MINIMA_CHIP]);
  });
});

test('«Actividad» a x1,35 cabe en el segmento de 390 pt con el mínimo 0,6 (estimación DS: 9 car. x 0,55 x 17 x 1,35 x 0,6)', () => {
  const util = 390 - 2 * 16 - 8 - 3 * 4;                 // ancho del segmentado menos relleno y huecos = 338
  const segmento = util / 4 - 2 * 4 - 2;                  // menos relleno horizontal y borde
  const texto = 9 * 0.55 * 17 * 1.35 * ESCALA_MINIMA_CHIP;
  expect(texto).toBeLessThanOrEqual(segmento);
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

test('usos: pestañas de vivienda y deuda y Decimales en unaLinea; Se aplica a y Recordar para en vertical; CampoFecha intacto', () => {
  expect(fuente('screens', 'PatrimonioScreens.tsx')).toMatch(/unaLinea valor=\{pestana\} onCambiar=\{setPestana\} testIDBase="pat-ficha-pestana"/);
  expect(fuente('screens', 'DeudasScreens.tsx')).toMatch(/unaLinea valor=\{pestana\} onCambiar=\{setPestana\} testIDBase="pat-deuda-pestana"/);
  expect(fuente('components', 'NuevaMagnitud.tsx')).toMatch(/testIDBase="nuevamag-decimales"\s+unaLinea/);
  expect(fuente('screens', 'PreferenciasAjustesScreen.tsx')).toMatch(/testIDBase="ajpref-ambito"\s+vertical/);
  expect(fuente('components', 'GuardarPreferencia.tsx')).toMatch(/testIDBase="pref-ambito"\s+vertical/);
  expect(fuente('components', 'CampoFecha.tsx')).not.toMatch(/Segmentado|unaLinea/);
});
