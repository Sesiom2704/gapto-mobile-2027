// ============================================================
// GAPTO MOBILE 2027
// Fichero: t6_8b_w1b.test.tsx
// Ruta: mobile/__tests__/t6_8b_w1b.test.tsx
// Descripción: W1′ de ADENDA_06 (checklist B de Moisés): (1) el panel de descarte común conserva el formato de gasto e
//   ingreso y sus textos; (2) estándar de hojas selectoras (B4/B5): «¿Qué quieres registrar?» y «Fechas exactas» se
//   cierran con «✕» y tocando fuera, sin aplicar.
// Versión: 0.1.0 (F06 T6 · 8b, W1′)
// ============================================================

import { fireEvent, render, screen } from '@testing-library/react-native';
import React from 'react';
import { SafeAreaProvider } from 'react-native-safe-area-context';

import { HojaFechas } from '../src/components/BuscadorPeriodo';
import { HojaTipos } from '../src/components/HojaTipos';
import { PanelDescartar, textoDescartar } from '../src/components/PanelDescartar';
import { ProveedorTema } from '../src/theme/tema';

const M = { frame: { x: 0, y: 0, width: 393, height: 852 }, insets: { top: 59, left: 0, right: 0, bottom: 34 } };
const env = (ui: React.ReactElement) => render(<SafeAreaProvider initialMetrics={M}><ProveedorTema forzar="light">{ui}</ProveedorTema></SafeAreaProvider>);

test('panel común: texto «¿Descartar <objeto>? Los datos introducidos se perderán.» y «Seguir aquí» / «Salir»', () => {
  expect(textoDescartar('esta propiedad')).toBe('¿Descartar esta propiedad? Los datos introducidos se perderán.');
  const seguir = jest.fn(); const salir = jest.fn();
  env(<PanelDescartar texto={textoDescartar('este gasto')} onSeguir={seguir} onSalir={salir} />);
  expect(screen.getByTestId('confirmar-salida')).toBeTruthy();
  fireEvent.press(screen.getByTestId('seguir'));
  fireEvent.press(screen.getByTestId('descartar'));
  expect(seguir).toHaveBeenCalledTimes(1);
  expect(salir).toHaveBeenCalledTimes(1);
  expect(screen.getByText('Seguir aquí')).toBeTruthy();
  expect(screen.getByText('Salir')).toBeTruthy();
});

test('HojaTipos: «✕» y tocar fuera cierran sin elegir', () => {
  const elegir = jest.fn(); const cancelar = jest.fn();
  env(<HojaTipos actual="GASTO" onElegir={elegir} onCancelar={cancelar} />);
  fireEvent.press(screen.getByTestId('hoja-tipos-cerrar'));
  fireEvent.press(screen.getByTestId('hoja-tipos-fuera', { includeHiddenElements: true }));
  expect(cancelar).toHaveBeenCalledTimes(2);
  expect(elegir).not.toHaveBeenCalled();
});

test('HojaFechas: «✕» y tocar fuera cierran sin aplicar', () => {
  const aplicar = jest.fn(); const cerrar = jest.fn();
  env(<HojaFechas testID="hf" hoyIso="2026-11-27" inicial={null} onAplicar={aplicar} onCerrar={cerrar} />);
  fireEvent.press(screen.getByTestId('hf-cerrar'));
  fireEvent.press(screen.getByTestId('hf-fuera', { includeHiddenElements: true }));
  expect(cerrar).toHaveBeenCalledTimes(2);
  expect(aplicar).not.toHaveBeenCalled();
});
