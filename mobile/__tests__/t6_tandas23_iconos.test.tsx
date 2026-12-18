// ============================================================
// GAPTO MOBILE 2027
// Fichero: t6_tandas23_iconos.test.tsx
// Ruta: mobile/__tests__/t6_tandas23_iconos.test.tsx
// Descripción: Tandas 2-3 · selector de iconos «toque y listo» con buscador (mandato F06-T6 TANDAS_2_3 v1.1 §3; lámina
//   REG-PASOS v0.5 C). Tocar un icono llama a la acción del llamador con esa clave; tocar el actual solo cierra; no hay botón
//   de aceptar; el buscador filtra por nombre y palabras clave sin tildes ni mayúsculas; la rejilla va agrupada y el actual,
//   marcado. Con la biblioteca que tenga la rama (v1 en la servida).
// Versión: 0.1.0 (F06 T6 · tandas 2-3)
// ============================================================

import './tiempos_rn';
import { act, fireEvent, render, screen } from '@testing-library/react-native';
import React from 'react';
import { SafeAreaProvider } from 'react-native-safe-area-context';

import { SelectorIconos } from '../src/components/SelectorIconos';
import { ProveedorTema } from '../src/theme/tema';
import { ICONOS_CATEGORIA, iconosActivosPorGrupo, sinTildes } from '../src/theme/iconosCategoria';

jest.mock('expo-font', () => ({ ...jest.requireActual('expo-font'), isLoaded: () => true }));

const METRICAS = { frame: { x: 0, y: 0, width: 393, height: 852 }, insets: { top: 59, left: 0, right: 0, bottom: 34 } };
function montar(inicial: string | null = 'hogar.gas') {
  const onAccion = jest.fn();
  const onCerrar = jest.fn();
  render(
    <SafeAreaProvider initialMetrics={METRICAS}>
      <ProveedorTema forzar="light">
        <SelectorIconos nombreCategoria="Gas" inicial={inicial} accion="Guardar icono" onAccion={onAccion} onCerrar={onCerrar} />
      </ProveedorTema>
    </SafeAreaProvider>,
  );
  return { onAccion, onCerrar };
}

test('toque y listo: tocar un icono llama a la acción con esa clave; no hay botón de aceptar', async () => {
  const { onAccion, onCerrar } = montar();
  expect(screen.queryByTestId('iconos-accion')).toBeNull();
  await act(async () => fireEvent.press(screen.getByTestId('icono-transporte.coche')));
  expect(onAccion).toHaveBeenCalledWith('transporte.coche');
  expect(onCerrar).not.toHaveBeenCalled();
});

test('tocar el icono actual solo cierra; «Sin icono» envía null', async () => {
  const { onAccion, onCerrar } = montar();
  expect(screen.getByTestId('icono-hogar.gas').props.accessibilityLabel).toBe('Gas. Elegido');
  await act(async () => fireEvent.press(screen.getByTestId('icono-hogar.gas')));
  expect(onCerrar).toHaveBeenCalledTimes(1);
  expect(onAccion).not.toHaveBeenCalled();
  await act(async () => fireEvent.press(screen.getByTestId('icono-ninguno')));
  expect(onAccion).toHaveBeenCalledWith(null);
});

test('buscador: por nombre o palabra clave, sin tildes ni mayúsculas; ✕ vuelve a la rejilla completa', async () => {
  montar();
  await act(async () => fireEvent.changeText(screen.getByTestId('iconos-buscar'), 'LUZ'));
  expect(screen.getByTestId('icono-hogar.luz')).toBeTruthy();
  expect(screen.queryByTestId('icono-transporte.coche')).toBeNull();
  expect(screen.queryByTestId('icono-ninguno')).toBeNull();
  await act(async () => fireEvent.changeText(screen.getByTestId('iconos-buscar'), 'gasolina'));     // palabra clave
  expect(screen.getByTestId('icono-transporte.coche')).toBeTruthy();
  await act(async () => fireEvent.changeText(screen.getByTestId('iconos-buscar'), 'cafe'));         // «Café» sin tilde
  expect(screen.getByTestId('icono-comida.cafe')).toBeTruthy();
  await act(async () => fireEvent.changeText(screen.getByTestId('iconos-buscar'), 'zzzz'));
  expect(screen.getByTestId('iconos-sin-resultados')).toBeTruthy();
  await act(async () => fireEvent.press(screen.getByTestId('iconos-buscar-borrar')));
  expect(screen.getByTestId('icono-ninguno')).toBeTruthy();
  expect(screen.getAllByTestId(/^icono-[a-z]+\.[a-z_]+$/)).toHaveLength(ICONOS_CATEGORIA.filter((i) => i.activa).length);
});

test('palabras clave: cada icono tiene alguna, en minúsculas y sin tildes', () => {
  for (const i of ICONOS_CATEGORIA) {
    expect(i.palabras.trim().length).toBeGreaterThan(0);
    expect(i.palabras).toBe(sinTildes(i.palabras));
  }
  expect(iconosActivosPorGrupo('').reduce((n, g) => n + g.iconos.length, 0)).toBe(ICONOS_CATEGORIA.filter((i) => i.activa).length);
});
