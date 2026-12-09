// ============================================================
// GAPTO MOBILE 2027
// Fichero: t6_8b_filtros.test.tsx
// Ruta: mobile/__tests__/t6_8b_filtros.test.tsx
// Descripción: Punto 8b de la cola del 27-11 (pruebas del iPhone del 27-11).
//   Prueba 9: «Filtros» va DENTRO del buscador, a la derecha, en Día a día y en Pendientes; la línea 1 solo tiene el
//   buscador, así que el buscador y la fila de periodo ocupan todo el ancho en las dos pantallas. Sin buscador (Día a día
//   de un tercero), «Filtros» sigue fuera, a la derecha.
//   Prueba 11: la hoja «Filtros» se cierra SIN aplicar con «✕» o tocando fuera; los filtros quedan como antes de abrirla y
//   al volver a abrirla no queda nada del borrador. `Hoja` sin `onCerrar` no lleva ni «✕» ni cierre al tocar fuera.
//   Discriminantes (scripts/dev/mutantes_t6_8b.py): M-8B-01..04.
// Versión: 0.1.0 (F06 T6 · cola del 27-11, 8b)
// ============================================================

import './tiempos_rn';
import { act, fireEvent, render, screen, waitFor, within } from '@testing-library/react-native';
import React from 'react';
import { Text } from 'react-native';
import { SafeAreaProvider } from 'react-native-safe-area-context';

import { Raiz } from '../App';
import type { ClienteApi, FilaActividad } from '../src/api/cliente';
import { BuscadorPeriodo } from '../src/components/BuscadorPeriodo';
import { Hoja } from '../src/components/HojasCategoria';
import { ATAJOS_PENDIENTES } from '../src/domain/pendientes_filtro';
import { ProveedorTema } from '../src/theme/tema';

import { clienteCategoriasStub, nodo } from './fixtures_categorias';

jest.mock('expo-font', () => ({ ...jest.requireActual('expo-font'), isLoaded: () => true }));

const METRICAS = { frame: { x: 0, y: 0, width: 320, height: 800 }, insets: { top: 0, left: 0, right: 0, bottom: 0 } };
const ATAJOS_DIA = [{ clave: 'ESTE_MES', etiqueta: 'Este mes' }, { clave: 'MES_ANTERIOR', etiqueta: 'Mes anterior' }];
// «Tocar fuera» es un área táctil detrás de la hoja (`accessibilityViewIsModal` la oculta a VoiceOver, como debe): se busca
// incluyendo los elementos ocultos a la accesibilidad.
const pulsar = async (id: string) => act(async () => fireEvent.press(screen.getByTestId(id, { includeHiddenElements: id.endsWith('-fuera') })));

function pintar(variante: 'Pendientes' | 'Día a día' | 'Tercero', numero = 0) {
  const pend = variante === 'Pendientes';
  render(
    <SafeAreaProvider initialMetrics={METRICAS}>
      <ProveedorTema forzar="light">
        <BuscadorPeriodo testID="bp"
          {...(pend ? { busqueda: '', onBusqueda: () => undefined } : variante === 'Día a día' ? { onAbrirBusqueda: () => undefined } : { conBuscador: false })}
          filtros={{ etiqueta: numero ? `Filtros · ${numero}` : 'Filtros', activo: numero > 0, numero, onPress: () => undefined }}
          atajos={pend ? [...ATAJOS_PENDIENTES] : ATAJOS_DIA} seleccion={pend ? { tipo: 'ATAJO', clave: 'U30' } : { tipo: 'ATAJO', clave: 'ESTE_MES' }}
          onAtajo={() => undefined} onAbrirMes={() => undefined} onAbrirFechas={() => undefined} onQuitar={() => undefined} />
      </ProveedorTema>
    </SafeAreaProvider>,
  );
}

/** La línea 1 del componente: el primer hijo con estilo de fila dentro de `bp`. */
function hijosLinea1(): any[] {
  const raiz = screen.getByTestId('bp');
  const linea1 = raiz.children[0] as any;
  return (linea1.children ?? []).filter((h: any) => typeof h !== 'string');
}

// ------------------------------------------------------------------ prueba 9
test.each([['Día a día', 'bp-buscar'], ['Pendientes', 'bp-campo']] as const)('9 · %s: «Filtros» está dentro del buscador y la línea 1 solo tiene el buscador', (variante, buscadorId) => {
  pintar(variante, 2);
  const buscador = screen.getByTestId(buscadorId);
  expect(within(buscador).getByTestId('bp-filtros')).toBeTruthy();
  expect(screen.getByTestId('bp-filtros').props.accessibilityLabel).toBe('Filtros · 2');
  expect(within(buscador).getByTestId('bp-filtros-n')).toHaveTextContent('2');
  expect(hijosLinea1()).toHaveLength(1);
});

test('9 · sin filtros activos, el icono no pinta número', () => {
  pintar('Día a día', 0);
  expect(screen.getByTestId('bp-filtros').props.accessibilityLabel).toBe('Filtros');
  expect(screen.queryByTestId('bp-filtros-n')).toBeNull();
});

test('9 · sin buscador (Día a día de un tercero), «Filtros» sigue fuera, a la derecha, con su texto', () => {
  pintar('Tercero', 1);
  expect(screen.queryByTestId('bp-buscar')).toBeNull();
  expect(within(screen.getByTestId('bp-filtros')).getByText('Filtros · 1')).toBeTruthy();
});

// ------------------------------------------------------------------ prueba 11
function fila(p: Partial<FilaActividad> & { id: string }): FilaActividad {
  return {
    fecha_hecho: '2026-10-10', tipo: 'GASTO', nota: null, moneda: 'EUR', importe_total: '10.00', tercero: null, categoria: null, varias: false,
    contexto: null, cuentas: [{ cuenta_id: 'cta', nombre: 'Tarjeta BBVA', rol: 'PAGO', enabled: true }], estado_reparto: 'COMPLETA',
    tu_parte: '10.00', pendiente: null, maestros_desactivados: [], ...p,
  };
}

function cliente(): ClienteApi {
  const filas = [fila({ id: 'g1', nota: 'Compra semanal' })];
  return {
    ...clienteCategoriasStub([nodo({ id: 'alim', nombre: 'Alimentación' })]),
    registrarGastoPagado: jest.fn(async () => ({ tipo: 'INDETERMINADO' as const, mensaje: '' })),
    cuentasPago: jest.fn(async () => ({ tipo: 'OK' as const, datos: { cuentas: [] } })),
    gastoMes: jest.fn(async () => ({ tipo: 'INDETERMINADO' as const, mensaje: '' })),
    actividad: jest.fn(async () => ({ tipo: 'OK', datos: { filas, siguiente: null, total: filas.length } })) as any,
    listarTerceros: jest.fn(async () => ({ tipo: 'OK', datos: { terceros: [] } })) as any,
    yo: jest.fn(async () => ({ tipo: 'OK', datos: { nombre: 'Moisés' } })) as any,
    resultadoMes: jest.fn(async () => ({ tipo: 'INDETERMINADO', mensaje: '' })) as any,
  } as ClienteApi;
}

async function irADia(c: ClienteApi) {
  render(
    <SafeAreaProvider initialMetrics={{ frame: { x: 0, y: 0, width: 393, height: 852 }, insets: { top: 59, left: 0, right: 0, bottom: 34 } }}>
      <ProveedorTema forzar="light">
        <Raiz cliente={c} nuevoId={() => '00000000-0000-4000-8000-000000000001'} ahora={() => new Date(2026, 9, 10, 10, 0, 0)} />
      </ProveedorTema>
    </SafeAreaProvider>,
  );
  for (let i = 0; i < 3; i++) await act(async () => { await new Promise((r) => setTimeout(r, 0)); });
  await pulsar('tab-DIA');
  await waitFor(() => expect(screen.getByTestId('fila-g1')).toBeTruthy());
}

const consultas = (c: ClienteApi) => (c.actividad as jest.Mock).mock.calls.map((x) => x[0]).filter((q: any) => q.limite !== 1);

test.each([['«✕»', 'hoja-filtros-cerrar'], ['tocar fuera', 'hoja-filtros-fuera']])('11 · %s cierra la hoja sin aplicar: los filtros quedan como antes', async (_n, salida) => {
  const c = cliente();
  await irADia(c);
  const antes = consultas(c).length;
  await pulsar('actividad-filtros');
  await pulsar('filtro-tipo-GASTO');
  expect(screen.getByTestId('filtro-tipo-GASTO').props.accessibilityState.selected ?? screen.getByTestId('filtro-tipo-GASTO').props.accessibilityState.checked).toBe(true);
  await pulsar(salida);
  expect(screen.queryByTestId('hoja-filtros')).toBeNull();
  // Ninguna consulta nueva con el tipo marcado y el botón sigue sin filtros.
  expect(consultas(c).slice(antes).some((q: any) => (q.tipos ?? []).includes('GASTO'))).toBe(false);
  expect(screen.getByTestId('actividad-filtros').props.accessibilityLabel).toBe('Filtros');
  // Al volver a abrir, el borrador no conserva el tipo marcado.
  await pulsar('actividad-filtros');
  const chip = screen.getByTestId('filtro-tipo-GASTO').props.accessibilityState;
  expect(chip.selected ?? chip.checked).toBe(false);
});

test('11 · con filtros ya aplicados, salir sin aplicar los conserva tal cual', async () => {
  const c = cliente();
  await irADia(c);
  await pulsar('actividad-filtros');
  await pulsar('filtro-tipo-GASTO');
  await pulsar('filtros-ver');
  expect(screen.getByTestId('actividad-filtros').props.accessibilityLabel).toBe('Filtros · 1');
  await pulsar('actividad-filtros');
  await pulsar('filtro-tipo-INGRESO');
  await pulsar('hoja-filtros-cerrar');
  expect(screen.getByTestId('actividad-filtros').props.accessibilityLabel).toBe('Filtros · 1');
  await pulsar('actividad-filtros');
  const ing = screen.getByTestId('filtro-tipo-INGRESO').props.accessibilityState;
  const gas = screen.getByTestId('filtro-tipo-GASTO').props.accessibilityState;
  expect(ing.selected ?? ing.checked).toBe(false);
  expect(gas.selected ?? gas.checked).toBe(true);
});

test('11 · `Hoja` sin `onCerrar` no lleva «✕» ni cierre al tocar fuera; con `onCerrar`, los dos la cierran', async () => {
  render(<SafeAreaProvider initialMetrics={METRICAS}><ProveedorTema forzar="light"><Hoja titulo="X" testID="h"><Text>a</Text></Hoja></ProveedorTema></SafeAreaProvider>);
  expect(screen.queryByTestId('h-cerrar')).toBeNull();
  expect(screen.queryByTestId('h-fuera', { includeHiddenElements: true })).toBeNull();
  screen.unmount();
  const onCerrar = jest.fn();
  render(<SafeAreaProvider initialMetrics={METRICAS}><ProveedorTema forzar="light"><Hoja titulo="X" testID="h" onCerrar={onCerrar}><Text>a</Text></Hoja></ProveedorTema></SafeAreaProvider>);
  expect(screen.getByTestId('h-cerrar').props.accessibilityLabel).toBe('Cerrar sin aplicar');
  await pulsar('h-cerrar');
  await pulsar('h-fuera');
  expect(onCerrar).toHaveBeenCalledTimes(2);
});
