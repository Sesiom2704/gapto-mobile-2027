// ============================================================
// GAPTO MOBILE 2027
// Fichero: t6_tandas23_pasos.test.tsx
// Ruta: mobile/__tests__/t6_tandas23_pasos.test.tsx
// Descripción: Tandas 2-3 · barra de pasos y botones (mandato F06-T6 TANDAS_2_3 v1.1 §2; lámina REG-PASOS v0.5 A1–A7; decisión
//   R-RT2-01 de Moisés del 25-11). Barra: completado relleno `accent` con ✓ en `onAccent` y unión en `accent`; actual con anillo
//   `accent`; pendiente gris y no tocable; «Paso N de M · Nombre» y «X de M completados»; tocar un completado lleva a él.
//   Botones: un botón a todo el ancho en el primer paso, «‹ Atrás» y avance mitad y mitad después, acción final con una palabra,
//   altura fija y una línea que reduce la letra; «Falta: …» en ámbar. Recorridos en contrato, propiedad, compra y reforma.
// Versión: 0.1.0 (F06 T6 · tandas 2-3)
// ============================================================

import './tiempos_rn';
import { act, fireEvent, render, screen, waitFor } from '@testing-library/react-native';
import React from 'react';
import { StyleSheet, Text } from 'react-native';
import { SafeAreaProvider } from 'react-native-safe-area-context';

import { BarraPasos, BotonesPaso, estadosPasos, tituloAvance } from '../src/components/FormAgil';
import { ContratoAltaScreen } from '../src/screens/ContratoAltaScreen';
import { ProveedorTema } from '../src/theme/tema';
import { colores } from '../src/theme/tokens';
import { AHORA, clienteApi, clienteContratos, METRICAS, nuevoId, reiniciarIds, vista } from './contratos_fixtures';

jest.mock('expo-font', () => ({ ...jest.requireActual('expo-font'), isLoaded: () => true }));
declare const __dirname: string;

const c = colores.light;
const pulsar = async (id: string) => act(async () => fireEvent.press(screen.getByTestId(id)));
const escribir = async (id: string, t: string) => act(async () => fireEvent.changeText(screen.getByTestId(id), t));
beforeEach(() => reiniciarIds());
const conTema = (nodo: React.ReactElement) =>
  render(<SafeAreaProvider initialMetrics={METRICAS}><ProveedorTema forzar="light">{nodo}</ProveedorTema></SafeAreaProvider>);
const estilo = (id: string) => StyleSheet.flatten(screen.getByTestId(id).props.style);
const circulo = (id: string) => estilo(`${id}-circulo`);

function luminancia(hex: string): number {
  const v = [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16) / 255).map((x) => (x <= 0.03928 ? x / 12.92 : ((x + 0.055) / 1.055) ** 2.4));
  return 0.2126 * v[0] + 0.7152 * v[1] + 0.0722 * v[2];
}
const contraste = (a: string, b: string) => { const [x, y] = [luminancia(a), luminancia(b)].sort((m, n) => n - m); return (x + 0.05) / (y + 0.05); };

test('R-RT2-01: el par del completado (✓ onAccent sobre accent) pasa 4,5:1 en los dos temas; no se usa positiveText', () => {
  for (const t of ['light', 'dark'] as const) expect(contraste(colores[t].onAccent, colores[t].accent)).toBeGreaterThanOrEqual(4.5);
  const fuente: string = require('fs').readFileSync(require('path').join(__dirname, '..', 'src', 'components', 'FormAgil.tsx'), 'utf8');
  expect(fuente.replace(/\/\/.*$|\/\*[\s\S]*?\*\//gm, '')).not.toMatch(/positiveText/);
});

test('barra: completado relleno accent con ✓ onAccent y unión accent; actual con anillo; pendiente gris y no tocable; pie con paso y completados', async () => {
  const ir = jest.fn();
  conTema(<BarraPasos testID="b" nombres={['Qué', 'Fechas', 'Personas']} estados={estadosPasos(3, 1, 1, [true, false, false])} onIrA={ir} />);
  expect(circulo('b-0')).toMatchObject({ backgroundColor: c.accent, borderColor: c.accent });
  expect(screen.getByTestId('b-0-marca').props.children).toBe('✓');
  expect(StyleSheet.flatten(screen.getByTestId('b-0-marca').props.style).color).toBe(c.onAccent);
  expect(circulo('b-1')).toMatchObject({ borderColor: c.accent, borderWidth: 2 });
  expect(screen.getByTestId('b-1-marca').props.children).toBe('2');
  expect(circulo('b-2')).toMatchObject({ borderColor: c.borderStandard });
  // la unión que sale del completado va en accent (y llega al actual); la del actual al pendiente, no
  expect(estilo('b-0-union-der').backgroundColor).toBe(c.accent);
  expect(estilo('b-1-union-izq').backgroundColor).toBe(c.accent);
  expect(estilo('b-1-union-der').backgroundColor).toBe(c.borderStandard);
  expect(screen.getByTestId('b-actual').props.children).toBe('Paso 2 de 3 · Fechas');
  expect(screen.getByTestId('b-completados').props.children).toBe('1 de 3 completados');
  await pulsar('b-0');
  expect(ir).toHaveBeenCalledWith(0);
  expect(screen.getByTestId('b-2').props.accessibilityState.disabled).toBe(true);
  await pulsar('b-2');
  expect(ir).toHaveBeenCalledTimes(1);
});

test('botones: primer paso a todo el ancho; luego «‹ Atrás» y avance mitad y mitad; altura fija, una línea que reduce la letra; «Falta: …» en ámbar', () => {
  const { rerender } = conTema(<BotonesPaso testIDAvance="av" titulo={tituloAvance('Fechas', 'Guardar')} onAvance={jest.fn()} deshabilitado faltas={['elegir la habitación']} testIDFaltas="f" />);
  expect(screen.queryByText('‹ Atrás')).toBeNull();
  expect(screen.getByTestId('av-texto').props.children).toBe('Continuar: Fechas');
  expect([screen.getByTestId('av-texto').props.numberOfLines, screen.getByTestId('av-texto').props.adjustsFontSizeToFit]).toEqual([1, true]);
  expect(estilo('av')).toMatchObject({ height: 52, flex: 1, backgroundColor: c.surfaceSecondary });
  expect(screen.getByTestId('av').props.accessibilityState.disabled).toBe(true);
  expect(screen.getByTestId('f').props.children).toBe('Falta: elegir la habitación.');
  expect(StyleSheet.flatten(screen.getByTestId('f').props.style).color).toBe(c.warningText);
  rerender(<SafeAreaProvider initialMetrics={METRICAS}><ProveedorTema forzar="light">
    <BotonesPaso testIDAvance="av" titulo={tituloAvance(null, 'Registrar')} onAvance={jest.fn()} testIDAtras="at" onAtras={jest.fn()} />
  </ProveedorTema></SafeAreaProvider>);
  expect(screen.getByTestId('av-texto').props.children).toBe('Registrar');
  expect(estilo('at')).toMatchObject({ height: 52, flex: 1 });
  expect(estilo('av')).toMatchObject({ height: 52, flex: 1, backgroundColor: c.accent });
  for (const t of screen.UNSAFE_getAllByType(Text)) expect(t.props.numberOfLines).toBe(1);
});

test('contrato: la barra avanza y retrocede, el botón dice adónde va y tocar un paso completado vuelve a él', async () => {
  conTema(<ContratoAltaScreen cliente={clienteApi()} contratos={clienteContratos()} propiedad={vista()} nuevoId={nuevoId} ahora={AHORA} onCerrar={jest.fn()} />);
  expect(screen.getByTestId('contrato-continuar-texto').props.children).toBe('Continuar: Fechas');
  expect(screen.queryByTestId('contrato-paso-atras')).toBeNull();                    // primer paso: un solo botón
  expect(screen.getByTestId('contrato-faltas').props.children).toBe('Elige qué se alquila.');
  await pulsar('contrato-tipo-VIVIENDA_COMPLETA');
  await pulsar('contrato-continuar');
  await waitFor(() => screen.getByTestId('contrato-paso-fechas'));
  expect(screen.getByTestId('contrato-continuar-texto').props.children).toBe('Continuar: Personas');
  expect(screen.getByTestId('contrato-paso-atras')).toBeTruthy();
  expect(screen.getByTestId('contrato-pasos-completados').props.children).toBe('1 de 5 completados');
  await pulsar('contrato-pasos-0');                                                // volver a «Qué» tocando la barra
  expect(screen.getByTestId('contrato-paso-que')).toBeTruthy();
  expect(screen.getByTestId('contrato-pasos-actual').props.children).toBe('Paso 1 de 5 · Qué');
});

test('fuentes: los cuatro formularios usan la barra y los botones comunes', () => {
  const leer = (f: string): string => require('fs').readFileSync(require('path').join(__dirname, '..', 'src', 'screens', f), 'utf8');
  for (const f of ['ContratoAltaScreen.tsx', 'PropiedadAltaScreen.tsx', 'CompraScreen.tsx', 'GastoPropiedadScreen.tsx']) expect(leer(f)).toMatch(/BotonesPaso/);
  for (const f of ['PropiedadAltaScreen.tsx', 'CompraScreen.tsx', 'GastoPropiedadScreen.tsx']) expect(leer(f)).toMatch(/<BarraPasos /);
  expect(leer('CompraScreen.tsx')).not.toMatch(/>\d de 3 · /);
});
