// ============================================================
// GAPTO MOBILE 2027
// Fichero: t6_fila_chips.test.tsx
// Ruta: mobile/__tests__/t6_fila_chips.test.tsx
// Descripción: Punto 7a de la cola larga (acta del iPhone del 2026-11-26, puntos 14 y 19; «para toda la app»): la fila de
//   chips de periodo («Últimos 30 días · Todo · Mes · Fechas» en Pendientes y «Este mes · Mes anterior · Mes · Fechas» en
//   Día a día) y la fila de filtro van en UNA sola línea, sin salto ni scroll horizontal, en el ancho más estrecho
//   soportado (320 pt). Regla pura (`rellenoFilaChips`: el texto encoge hasta la escala mínima y, si aún no cabe, se
//   reduce el relleno) y pantalla (`BuscadorPeriodo` a 320 pt: fila `nowrap`, todos los chips en ella, texto de una
//   línea que encoge y relleno reducido). Mutante M-7A-01: `filaChips` vuelve a `flexWrap: 'wrap'` -> este test muere.
// Versión: 0.1.0 (F06 T6/T4 · inserción en la cola larga, punto 7a)
// ============================================================

import './tiempos_rn';
import { act, fireEvent, render, screen } from '@testing-library/react-native';
import React from 'react';
import { ScrollView, StyleSheet, Text } from 'react-native';
import { SafeAreaProvider } from 'react-native-safe-area-context';

import { BuscadorPeriodo, type SeleccionPeriodo } from '../src/components/BuscadorPeriodo';
import { anchoFilaChips, ESCALA_MINIMA_CHIP, RELLENOS_CHIP, rellenoFilaChips } from '../src/domain/fila_chips';
import { ATAJOS_PENDIENTES } from '../src/domain/pendientes_filtro';
import { ProveedorTema } from '../src/theme/tema';
import { espacio } from '../src/theme/tokens';

jest.mock('expo-font', () => ({ ...jest.requireActual('expo-font'), isLoaded: () => true }));

const ANCHO_MINIMO = 320;
const UTIL_320 = ANCHO_MINIMO - 2 * espacio.l;   // la pantalla deja 16 pt a cada lado
const ATAJOS_DIA = [{ clave: 'ESTE_MES', etiqueta: 'Este mes' }, { clave: 'MES_ANTERIOR', etiqueta: 'Mes anterior' }];

// Los textos tal como se pintan, con el «✓ » del seleccionado y los chips de mes y fechas ya elegidos (los más largos).
const FILAS: [string, string[]][] = [
  ['Pendientes, por defecto', ['✓ Últimos 30 días', 'Todo', 'Mes ▾', 'Fechas ▾']],
  ['Pendientes, con fechas', ['Últimos 30 días', 'Todo', 'Mes ▾', '✓ 28 dic – 5 ene ✕']],
  ['Día a día, por defecto', ['✓ Este mes', 'Mes anterior', 'Mes ▾', 'Fechas ▾']],
  ['Día a día, con mes', ['Este mes', 'Mes anterior', '✓ Sept 2026 ✕', 'Fechas ▾']],
  ['Filtro de tipo, todos elegidos', ['✓ Gastos', '✓ Ingresos', '✓ Transferencias']],
];

test.each(FILAS)('regla: %s cabe en una línea a 320 pt con el texto al mínimo', (_n, etiquetas) => {
  const r = rellenoFilaChips(etiquetas, UTIL_320);
  expect(RELLENOS_CHIP).toContain(r);
  expect(anchoFilaChips(etiquetas, r, ESCALA_MINIMA_CHIP)).toBeLessThanOrEqual(UTIL_320);
});

test('regla: primero encoge el texto y solo al mínimo se reduce el relleno; con sitio, el relleno de siempre', () => {
  const pend = FILAS[0][1];
  expect(rellenoFilaChips(pend, 430 - 2 * espacio.l)).toBe(espacio.l);           // iPhone grande: sin cambios
  expect(rellenoFilaChips(pend, UTIL_320)).toBeLessThan(espacio.l);               // 320: el relleno baja
  // el relleno elegido es el MAYOR con el que cabe (no se reduce de más)
  const r = rellenoFilaChips(pend, UTIL_320);
  const mayores = RELLENOS_CHIP.filter((x) => x > r);
  for (const m of mayores) expect(anchoFilaChips(pend, m)).toBeGreaterThan(UTIL_320);
});

function pintar(seleccion: SeleccionPeriodo, atajos = [...ATAJOS_PENDIENTES] as { clave: string; etiqueta: string }[]) {
  return render(
    <SafeAreaProvider initialMetrics={{ frame: { x: 0, y: 0, width: ANCHO_MINIMO, height: 640 }, insets: { top: 0, left: 0, right: 0, bottom: 0 } }}>
      <ProveedorTema>
        <BuscadorPeriodo testID="bp" busqueda="" onBusqueda={() => undefined} atajos={atajos} seleccion={seleccion}
          onAtajo={() => undefined} onAbrirMes={() => undefined} onAbrirFechas={() => undefined} onQuitar={() => undefined} />
      </ProveedorTema>
    </SafeAreaProvider>,
  );
}

describe('pantalla a 320 pt', () => {
  test.each([
    ['Pendientes', { tipo: 'ATAJO', clave: 'U30' } as SeleccionPeriodo, [...ATAJOS_PENDIENTES] as { clave: string; etiqueta: string }[]],
    ['Día a día', { tipo: 'FECHAS', desde: '2026-12-28', hasta: '2027-01-05' } as SeleccionPeriodo, ATAJOS_DIA],
  ])('%s: la fila de periodo NO admite salto de línea ni scroll y lleva todos sus chips', (_n, sel, atajos) => {
    pintar(sel, atajos);
    // la fila mide su ancho real: 320 pt menos los márgenes de la pantalla
    act(() => { fireEvent(screen.getByTestId('bp-fila-periodo'), 'layout', { nativeEvent: { layout: { x: 0, y: 0, width: UTIL_320, height: 44 } } }); });
    const fila = screen.getByTestId('bp-fila-periodo');
    const estilo = StyleSheet.flatten(fila.props.style);
    expect(estilo.flexDirection).toBe('row');
    expect(estilo.flexWrap).toBe('nowrap');
    // sin scroll horizontal: ningún ScrollView por encima de la fila
    expect(screen.UNSAFE_queryAllByType(ScrollView)).toHaveLength(0);
    // todos los chips del periodo están en esa fila
    const ids = [...atajos.map((a) => `bp-atajo-${a.clave}`), 'bp-mes', 'bp-fechas'];
    for (const id of ids) {
      let n = screen.getByTestId(id).parent;
      while (n && n.props.testID !== 'bp-fila-periodo') n = n.parent;
      expect(n).not.toBeNull();
    }
    // cada chip encoge: una línea, la letra se reduce y el relleno baja a 320 pt
    for (const id of ids) {
      const chip = screen.getByTestId(id);
      const ec = StyleSheet.flatten(chip.props.style);
      expect(ec.flexShrink).toBe(1);
      expect(ec.paddingHorizontal).toBeLessThan(espacio.l);
      const texto = chip.findByType(Text);
      expect(texto.props.numberOfLines).toBe(1);
      expect(texto.props.adjustsFontSizeToFit).toBe(true);
      expect(texto.props.minimumFontScale).toBe(ESCALA_MINIMA_CHIP);
    }
  });
});
