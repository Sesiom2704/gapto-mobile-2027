// ============================================================
// GAPTO MOBILE 2027
// Fichero: catclas_u08.test.tsx
// Ruta: mobile/__tests__/catclas_u08.test.tsx
// Descripción: F06 1220 UI2 · U-08 (decisión 17ak): la ficha de una clasificación con subclasificaciones dentro lleva el rótulo literal de Moisés
//   «Subcategorías»: por ejemplo, Vivienda › Comunidad. y, sin ellas, no lo lleva. Los textos de rama «subclasificaciones» no cambian.
// Versión: 0.1.0 (F06 1220 UI2, 17ak)
// ============================================================

import './tiempos_rn';
import { act, fireEvent, render, screen, waitFor } from '@testing-library/react-native';
import React from 'react';
import { SafeAreaProvider } from 'react-native-safe-area-context';

import type { ClasificacionTercero } from '../src/api/contratos';
import { TEXTO_RAMA_CLASIF, TEXTO_U08_SUBCATEGORIAS } from '../src/domain/clasificaciones';
import { ClasificacionesAjustesScreen } from '../src/screens/ClasificacionesAjustesScreen';
import { ProveedorTema } from '../src/theme/tema';
import { clienteContratos, METRICAS, nuevoId, ok, reiniciarIds } from './contratos_fixtures';

jest.mock('expo-font', () => ({ ...jest.requireActual('expo-font'), isLoaded: () => true }));

const envolver = (h: React.ReactNode) => <SafeAreaProvider initialMetrics={METRICAS}><ProveedorTema forzar="light">{h}</ProveedorTema></SafeAreaProvider>;
const pulsar = async (id: string) => act(async () => fireEvent.press(screen.getByTestId(id)));
beforeEach(() => reiniciarIds());
const N = (id: string, nombre: string, padre: string | null): ClasificacionTercero => ({ clasificacion_id: id, nombre, padre_id: padre, enabled: true, row_version: 1 });
const ARBOL = [N('viv', 'Vivienda', null), N('com', 'Comunidad', 'viv'), N('sol', 'Solas', null)];

describe('U-08 (17ak) · rótulo de subcategorías', () => {
  test('el literal es exactamente el de Moisés y no toca el texto de rama', () => {
    expect(TEXTO_U08_SUBCATEGORIAS).toBe('«Subcategorías»: por ejemplo, Vivienda › Comunidad.');
    expect(TEXTO_RAMA_CLASIF).toBe('Desactivar también todas sus subclasificaciones activas');
  });

  test('la ficha con hijas lo muestra; la ficha sin hijas no', async () => {
    const contratos = clienteContratos({ clasificacionesTercero: jest.fn(async () => ok({ clasificaciones: ARBOL })) });
    render(envolver(<ClasificacionesAjustesScreen contratos={contratos} nuevoId={nuevoId} onAtras={jest.fn()} />));
    await waitFor(() => screen.getByTestId('clas-fila-viv'));
    await pulsar('clas-fila-viv');
    await pulsar('clas-ver-detalle');
    expect(screen.getByTestId('clas-ficha-u08').props.children).toBe('«Subcategorías»: por ejemplo, Vivienda › Comunidad.');
    await pulsar('clas-ficha-atras');
    await pulsar('clas-atras');
    await pulsar('clas-fila-sol');
    expect(screen.getByTestId('clas-ficha')).toBeTruthy();
    expect(screen.queryByTestId('clas-ficha-u08')).toBeNull();
  });
});
