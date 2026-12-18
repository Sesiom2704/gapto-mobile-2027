// ============================================================
// GAPTO MOBILE 2027
// Fichero: t6_retoques_2.test.tsx
// Ruta: mobile/__tests__/t6_retoques_2.test.tsx
// Descripción: Retoques visuales, segunda tanda (mandato F06-T6 RETOQUES_2 v1.0; «Mejoras» puntos 5, 7, 8, 12 y 14). Solo
//   presentación: R5 segmentos del mismo tamaño y texto en una línea; R7 filas de «Categorías habituales» con la fila de
//   lista común; R8 valor de magnitud con el formato de la app; R12 indicador de pasos dinámico (actual, completados,
//   pendientes; al avanzar y al retroceder); R14 «Habitación» solo para viviendas.
// Versión: 0.1.0 (F06 T6 · Retoques 2)
// ============================================================

import './tiempos_rn';
import { act, fireEvent, render, screen, waitFor } from '@testing-library/react-native';
import React from 'react';
import { StyleSheet, Text } from 'react-native';
import { SafeAreaProvider } from 'react-native-safe-area-context';

import { Segmentado } from '../src/components/Basicos';
import { estadosPasos } from '../src/components/FormAgil';
import { textoValorMagnitud } from '../src/domain/magnitud';
import { ContratoAltaScreen, habitacionNoAplica, TEXTO_HABITACION_DESMARCADA } from '../src/screens/ContratoAltaScreen';
import { ProveedorTema } from '../src/theme/tema';
import { AHORA, clienteApi, clienteContratos, METRICAS, nuevoId, reiniciarIds, vista } from './contratos_fixtures';

declare const __dirname: string;
const fs: { readFileSync(f: string, e: 'utf8'): string } = require('fs');
const path: { join(...p: string[]): string } = require('path');

const pulsar = async (id: string) => act(async () => fireEvent.press(screen.getByTestId(id)));
const escribir = async (id: string, t: string) => act(async () => fireEvent.changeText(screen.getByTestId(id), t));
beforeEach(() => reiniciarIds());

function conTema(nodo: React.ReactElement) {
  return render(<SafeAreaProvider initialMetrics={METRICAS}><ProveedorTema forzar="light">{nodo}</ProveedorTema></SafeAreaProvider>);
}

// ------------------------------------------------------------------ R5
test('R5: con 4 opciones, los segmentos tienen el mismo tamaño (rejilla 2×2) y el texto va en una línea que se ajusta', () => {
  conTema(
    <Segmentado testIDBase="amb" etiquetaGrupo="Se aplica a" valor="GENERAL" onCambiar={() => undefined}
      opciones={[{ valor: 'GENERAL', etiqueta: 'Todos los gastos' }, { valor: 'INGRESOS', etiqueta: 'Todos los ingresos' },
        { valor: 'CATEGORIA', etiqueta: 'Una categoría' }, { valor: 'TERCERO', etiqueta: 'Un tercero' }]} />,
  );
  const anchos = ['GENERAL', 'INGRESOS', 'CATEGORIA', 'TERCERO'].map((v) => StyleSheet.flatten(screen.getByTestId(`amb-${v}`).props.style));
  for (const st of anchos) expect([st.flexBasis, st.width, st.flexGrow]).toEqual(['48%', '48%', 0]);
  for (const t of screen.UNSAFE_getAllByType(Text)) expect([t.props.numberOfLines, t.props.adjustsFontSizeToFit]).toEqual([1, true]);
});

test('R5: con 2 opciones sigue en una fila (flex 1), sin rejilla', () => {
  conTema(<Segmentado testIDBase="t" etiquetaGrupo="Tipo" valor="GASTO" onCambiar={() => undefined}
    opciones={[{ valor: 'GASTO', etiqueta: 'Gasto' }, { valor: 'INGRESO', etiqueta: 'Ingreso' }]} />);
  const st = StyleSheet.flatten(screen.getByTestId('t-GASTO').props.style);
  expect([st.flex, st.flexBasis]).toEqual([1, undefined]);
});

// ------------------------------------------------------------------ R7 (estático: la fila de lista común, no los chips)
test('R7: las filas de «Categorías habituales» y «Según tu historial» usan ef.filaTarjeta y la acción alineada (ef.accionFila)', () => {
  const src = fs.readFileSync(path.join(__dirname, '..', 'src', 'screens', 'TercerosAjustesScreen.tsx'), 'utf8');
  expect(src).toMatch(/testID=\{`habitual-\$\{g\.categoria_id\}`\} style=\{\[ef\.filaTarjeta/);
  expect(src).toMatch(/testID=\{`historial-\$\{h\.categoria_id\}`\} style=\{\[ef\.filaTarjeta/);
  expect(src).toMatch(/testID=\{`habitual-quitar-\$\{g\.categoria_id\}`\}[\s\S]{0,200}style=\{ef\.accionFila\}/);
  expect(src).not.toMatch(/habitual-\$\{g\.categoria_id\}`\} style=\{\[ef\.chips/);
});

// ------------------------------------------------------------------ R8
test.each([
  ['12.000000', '€', '12,00 €'],
  ['12.000000', '€/h', '12,00 €/h'],
  ['1234567.250000', 'EUR', '1.234.567,25 EUR'],
  ['85.500000', 'm²', '85,5 m²'],
  ['3.000000', 'h', '3 h'],
  ['0.125000', null, '0,125'],
  ['-4.500000', 'kg', '−4,5 kg'],
  ['12.3456789', '€', '12,3456789 €'], // nunca recorta decimales significativos
  ['abc', '€', 'abc €'], // lo que no es decimal canónico se muestra tal cual
])('R8: textoValorMagnitud(%s, %s) = %s', (valor, unidad, esperado) => {
  expect(textoValorMagnitud(valor, unidad)).toBe(esperado);
});

test('R8: el detalle de Día a día usa textoValorMagnitud (no el valor crudo «12.000000»)', () => {
  const src = fs.readFileSync(path.join(__dirname, '..', 'src', 'screens', 'ActividadScreen.tsx'), 'utf8');
  expect(src).toContain('kv.push([m.nombre, textoValorMagnitud(m.valor, m.unidad)]);');
  expect(src).not.toContain('`${m.valor}${m.unidad');
});

// ------------------------------------------------------------------ R12
test('R12: estadosPasos — actual, completados por la regla, visitados sin regla y pendientes', () => {
  expect(estadosPasos(5, 0, 0, [false, false, false, false, false])).toEqual(['ACTUAL', 'PENDIENTE', 'PENDIENTE', 'PENDIENTE', 'PENDIENTE']);
  expect(estadosPasos(5, 2, 2, [true, true, false, true, true])).toEqual(['COMPLETADO', 'COMPLETADO', 'ACTUAL', 'PENDIENTE', 'PENDIENTE']);
  // al retroceder, lo ya alcanzado conserva su estado según la regla
  expect(estadosPasos(5, 1, 3, [true, true, true, false, true])).toEqual(['COMPLETADO', 'ACTUAL', 'COMPLETADO', 'PENDIENTE', 'PENDIENTE']);
  // sin regla por paso: visitado (✓ gris)
  expect(estadosPasos(3, 2, 2, [null, null, null])).toEqual(['VISITADO', 'VISITADO', 'ACTUAL']);
});

function montarContrato(extra: Partial<React.ComponentProps<typeof ContratoAltaScreen>> = {}) {
  conTema(<ContratoAltaScreen cliente={clienteApi()} contratos={clienteContratos()} propiedad={vista()} nuevoId={nuevoId} ahora={AHORA} onCerrar={jest.fn()} {...extra} />);
}
const estado = (j: number) => screen.getByTestId(`contrato-pasos-${j}`).props.accessibilityValue.text;
const marca = (j: number) => screen.getByTestId(`contrato-pasos-${j}-marca`).props.children;

test('R12: «Nuevo contrato» marca el paso actual, pone ✓ al completado y se actualiza al avanzar y al retroceder', async () => {
  montarContrato();
  expect([0, 1, 2, 3, 4].map(estado)).toEqual(['ACTUAL', 'PENDIENTE', 'PENDIENTE', 'PENDIENTE', 'PENDIENTE']);
  expect(marca(1)).toBe('2');
  await pulsar('contrato-tipo-VIVIENDA_COMPLETA');
  await pulsar('contrato-continuar');
  await waitFor(() => screen.getByTestId('contrato-paso-fechas'));
  expect([0, 1].map(estado)).toEqual(['COMPLETADO', 'ACTUAL']);
  expect(marca(0)).toBe('✓');
  await escribir('contrato-inicio', '01/11/2026');
  await escribir('contrato-fin-previsto', '31/10/2027');
  await pulsar('contrato-estado-BORRADOR');
  await pulsar('contrato-continuar');
  await waitFor(() => screen.getByTestId('contrato-paso-personas'));
  expect([0, 1, 2].map(estado)).toEqual(['COMPLETADO', 'COMPLETADO', 'ACTUAL']);
  await pulsar('contrato-atras'); // ← Fechas
  await waitFor(() => screen.getByTestId('contrato-paso-fechas'));
  expect([0, 1, 2].map(estado)).toEqual(['COMPLETADO', 'ACTUAL', estado(2)]);
  expect(estado(2)).not.toBe('ACTUAL');
});

// ------------------------------------------------------------------ R14
test('R14: habitacionNoAplica solo con un tipo conocido distinto de Vivienda', () => {
  expect(['VIVIENDA', 'LOCAL', 'GARAJE', 'TERRENO', 'OTRO', null, undefined].map((t) => habitacionNoAplica(t as never)))
    .toEqual([false, true, true, true, true, false, false]);
});

test('R14: con un Local, «Habitación» aparece deshabilitada con «Solo para viviendas»', () => {
  montarContrato({ propiedad: vista({ tipo_propiedad: 'LOCAL' }) });
  const hab = screen.getByTestId('contrato-tipo-HABITACION');
  expect(hab.props.accessibilityState.disabled).toBe(true);
  expect(screen.getByTestId('contrato-tipo-HABITACION-nota').props.children).toBe('Habitación: solo para viviendas');
  expect(screen.getByTestId('contrato-tipo-VIVIENDA_COMPLETA').props.accessibilityState.disabled).toBe(false);
});

test('R14: con una Vivienda, «Habitación» se puede elegir y no hay nota', () => {
  montarContrato();
  expect(screen.getByTestId('contrato-tipo-HABITACION').props.accessibilityState.disabled).toBe(false);
  expect(screen.queryByTestId('contrato-tipo-HABITACION-nota')).toBeNull();
});

test('R14: si «Habitación» estaba elegida y se cambia a un Garaje, se desmarca y se avisa', async () => {
  const garaje = { id: 'p2', nombre: 'Garaje', enabled: true, tipo_propiedad: 'GARAJE' as const };
  montarContrato({ propiedades: [{ id: 'p1', nombre: 'Piso Ejemplo', enabled: true, habitaciones: 5, tipo_propiedad: 'VIVIENDA' }, garaje] });
  await pulsar('contrato-tipo-HABITACION');
  expect(screen.getByTestId('contrato-tipo-HABITACION').props.accessibilityState.checked).toBe(true);
  await pulsar('contrato-propiedad');
  await pulsar('contrato-propiedad-p2');
  expect(screen.getByTestId('contrato-tipo-HABITACION').props.accessibilityState).toEqual({ checked: false, disabled: true });
  expect(screen.getByText(TEXTO_HABITACION_DESMARCADA)).toBeTruthy();
});
