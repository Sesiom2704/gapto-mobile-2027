// ============================================================
// GAPTO MOBILE 2027
// Fichero: cat_viv_rama.test.tsx
// Ruta: mobile/__tests__/cat_viv_rama.test.tsx
// Descripción: F06 1220 UI2 · 17y, cliente de la cascada «Asociada a vivienda»: padre con subcategorías a «Sí» → confirmación previa y UNA llamada a
//   POST /v1/categorias/{id}/vivienda-rama (con su `aviso`); cancelar no escribe; padre a «No» solo cambia el padre (con aviso); ruta inexistente (404)
//   → mensaje claro y ningún segundo POST; la ruta HTTP y su cuerpo. Cliente HTTP doble: el servidor (cand/1220-SRV) aún no está en main.
// Versión: 0.1.0 (F06 1220 UI2, 17y)
// ============================================================

import './tiempos_rn';
import { act, fireEvent, render, screen, waitFor } from '@testing-library/react-native';
import React from 'react';
import { SafeAreaProvider } from 'react-native-safe-area-context';

import { type ClienteApi, crearCliente, type Respuesta } from '../src/api/cliente';
import type { CategoriaNodo } from '../src/domain/categoria';
import { CategoriasAjustesScreen } from '../src/screens/CategoriasAjustesScreen';
import { ProveedorTema } from '../src/theme/tema';
import { clienteCategoriasStub, nodo } from './fixtures_categorias';
import { actVer, ver, verPronto } from './form_agil';
import { METRICAS, nuevoId } from './contratos_fixtures';

jest.mock('expo-font', () => ({ ...jest.requireActual('expo-font'), isLoaded: () => true }));

const ok = <T,>(datos: T) => ({ tipo: 'OK', datos }) as Respuesta<T>;

function clienteRama(lista0: CategoriaNodo[], o: { rama?: 'OK' | 'AVISO' | 'SIN_RUTA' | 'AUSENTE' } = {}) {
  let lista = lista0;
  const arbol = jest.fn(async () => ok({ categorias: lista }));
  const cat = (id: string) => { const { magnitudes: _m, capturable: _c, motivo_no_capturable: _mc, ...x } = lista.find((n) => n.id === id)!; return x; };
  const vivienda = jest.fn(async (id: string, c: { row_version: number; asociada_vivienda: boolean }) => {
    lista = lista.map((x) => (x.id === id ? { ...x, asociada_vivienda: c.asociada_vivienda, row_version: x.row_version + 1 } : x));
    return ok({ categoria: cat(id), idempotente: false, modificadas: [id] }) as any;
  });
  const rama = jest.fn(async (id: string, _c: { row_version: number }) => {
    if (o.rama === 'SIN_RUTA') return { tipo: 'RECHAZADO', codigo: 'RUTA_NO_DISPONIBLE', mensaje: 'Este servidor todavía no admite marcar la vivienda en una categoría con sus subcategorías.' } as any;
    const mod = lista.filter((x) => x.id === id || (x.parent_id === id && x.ambito !== 'INGRESO')).map((x) => x.id);
    lista = lista.map((x) => (mod.includes(x.id) ? { ...x, asociada_vivienda: true, row_version: x.row_version + 1 } : x));
    return ok({ categoria: cat(id), idempotente: false, modificadas: mod, aviso: o.rama === 'AVISO' ? 'No se han marcado 1 subcategoría de ingreso.' : null }) as any;
  });
  const base = { ...clienteCategoriasStub(lista), arbolCategorias: arbol, viviendaCategoria: vivienda } as unknown as ClienteApi;
  const c = o.rama === 'AUSENTE' ? base : ({ ...base, viviendaRamaCategoria: rama } as unknown as ClienteApi);
  return { c, vivienda, rama };
}
async function abrir(c: ClienteApi, id: string) {
  render(
    <SafeAreaProvider initialMetrics={METRICAS}>
      <ProveedorTema forzar="light"><CategoriasAjustesScreen cliente={c} nuevoId={nuevoId} onAtras={jest.fn()} onInmersiva={jest.fn()} /></ProveedorTema>
    </SafeAreaProvider>,
  );
  await act(async () => { await new Promise((r) => setTimeout(r, 0)); });
  await act(async () => fireEvent.press(await verPronto(`fila-${id}`)));
  // Un padre con subcategorías entra en su nivel: el detalle está en «Ver detalle de …».
  if (screen.queryByTestId('ver-detalle-nivel')) await act(async () => fireEvent.press(screen.getByTestId('ver-detalle-nivel')));
}
const PADRE = () => [
  nodo({ id: 'viv', nombre: 'Vivienda y hogar', row_version: 2 }),
  nodo({ id: 'h1', nombre: 'Comunidad', parent_id: 'viv', row_version: 5 }),
  nodo({ id: 'h2', nombre: 'Alquiler cobrado', parent_id: 'viv', ambito: 'INGRESO', orden: 1, row_version: 7 }),
];
const tocarVivienda = () => actVer('detalle-vivienda', async () => fireEvent.press(ver('detalle-vivienda')));
const pulsar = (id: string) => act(async () => fireEvent.press(screen.getByTestId(id)));

test('17y: padre con subcategorías a «Sí» pide confirmación antes de escribir; tras confirmar, UNA llamada a la ruta de rama y ninguna a /vivienda', async () => {
  const { c, vivienda, rama } = clienteRama(PADRE());
  await abrir(c, 'viv');
  await tocarVivienda();
  expect(screen.getByTestId('hoja-vivienda-rama')).toBeTruthy();
  expect(screen.getByTestId('vivienda-rama-texto').props.children).toMatch(/Se marcarán también las subcategorías \(1\)/);
  expect(rama).not.toHaveBeenCalled();
  expect(vivienda).not.toHaveBeenCalled();
  await pulsar('vivienda-rama-confirmar');
  await waitFor(() => expect(rama).toHaveBeenCalledTimes(1));
  expect(rama).toHaveBeenCalledWith('viv', { row_version: 2 });
  expect(vivienda).not.toHaveBeenCalled();
  await waitFor(() => expect(ver('detalle-vivienda-valor').props.children).toBe('Sí'));
});

test('17y: cancelar la confirmación no escribe nada y la fila sigue en «No»', async () => {
  const { c, vivienda, rama } = clienteRama(PADRE());
  await abrir(c, 'viv');
  await tocarVivienda();
  await pulsar('hoja-vivienda-rama-cerrar');
  await waitFor(() => expect(screen.queryByTestId('hoja-vivienda-rama')).toBeNull());
  expect(rama).not.toHaveBeenCalled();
  expect(vivienda).not.toHaveBeenCalled();
  expect(ver('detalle-vivienda-valor').props.children).toBe('No');
});

test('17y: el `aviso` del servidor (omite subcategorías de ingreso) se muestra', async () => {
  const { c } = clienteRama(PADRE(), { rama: 'AVISO' });
  await abrir(c, 'viv');
  await tocarVivienda();
  await pulsar('vivienda-rama-confirmar');
  await waitFor(() => expect(ver('detalle-aviso')).toBeTruthy());
  expect(screen.getByText(/No se han marcado 1 subcategoría de ingreso\./)).toBeTruthy();
});

test('17y: si la ruta no existe en el servidor, mensaje claro y ningún segundo POST (ni /vivienda)', async () => {
  const { c, vivienda, rama } = clienteRama(PADRE(), { rama: 'SIN_RUTA' });
  await abrir(c, 'viv');
  await tocarVivienda();
  await pulsar('vivienda-rama-confirmar');
  await waitFor(() => expect(ver('detalle-aviso')).toBeTruthy());
  expect(screen.getByText(/todavía no admite marcar la vivienda/)).toBeTruthy();
  expect(rama).toHaveBeenCalledTimes(1);
  expect(vivienda).not.toHaveBeenCalled();
  expect(ver('detalle-vivienda-valor').props.children).toBe('No');
});

test('17y: un padre SIN subcategorías, o un cliente sin la ruta nueva, sigue por /vivienda como hoy (sin confirmación)', async () => {
  const solo = clienteRama([nodo({ id: 'super', nombre: 'Supermercado', row_version: 4 })]);
  await abrir(solo.c, 'super');
  await tocarVivienda();
  expect(screen.queryByTestId('hoja-vivienda-rama')).toBeNull();
  expect(solo.vivienda).toHaveBeenCalledWith('super', { row_version: 4, asociada_vivienda: true });
  expect(solo.rama).not.toHaveBeenCalled();
});

test('17y: padre a «No» NO cascada: solo se escribe el padre y se avisa de que sus subcategorías siguen en «Sí»', async () => {
  const lista = [nodo({ id: 'viv', nombre: 'Vivienda y hogar', row_version: 2, asociada_vivienda: true }),
    nodo({ id: 'h1', nombre: 'Comunidad', parent_id: 'viv', row_version: 5, asociada_vivienda: true })];
  const { c, vivienda, rama } = clienteRama(lista);
  await abrir(c, 'viv');
  await tocarVivienda();
  expect(screen.queryByTestId('hoja-vivienda-rama')).toBeNull();
  expect(vivienda).toHaveBeenCalledTimes(1);
  expect(vivienda).toHaveBeenCalledWith('viv', { row_version: 2, asociada_vivienda: false });
  expect(rama).not.toHaveBeenCalled();
  await waitFor(() => expect(ver('detalle-aviso')).toBeTruthy());
  expect(screen.getByText(/Su subcategoría sigue asociada a vivienda/)).toBeTruthy();
});

describe('cliente HTTP de la ruta de rama', () => {
  const cfg = { baseUrl: 'http://api', token: 't', timeoutMs: 1000 };
  const resp = (status: number, cuerpo: unknown) => ({ ok: status >= 200 && status < 300, status, json: async () => cuerpo });
  test('POST /v1/categorias/{id}/vivienda-rama con {row_version}; devuelve el aviso', async () => {
    const f = jest.fn(async () => resp(200, { categoria: {}, idempotente: false, modificadas: ['a'], aviso: 'x' }));
    const r = await crearCliente(cfg, f as unknown as typeof fetch).viviendaRamaCategoria!('abc', { row_version: 3 });
    expect(r.tipo).toBe('OK');
    const [url, init] = f.mock.calls[0] as unknown as [string, { method: string; body: string }];
    expect(url).toBe('http://api/v1/categorias/abc/vivienda-rama');
    expect(init.method).toBe('POST');
    expect(JSON.parse(init.body)).toEqual({ row_version: 3 });
    if (r.tipo === 'OK') expect(r.datos.aviso).toBe('x');
  });
  test('404 sin código → RECHAZADO RUTA_NO_DISPONIBLE, una sola llamada; 500 sigue siendo INDETERMINADO', async () => {
    const f404 = jest.fn(async () => resp(404, { detail: 'Not Found' }));
    const r = await crearCliente(cfg, f404 as unknown as typeof fetch).viviendaRamaCategoria!('abc', { row_version: 3 });
    expect(r).toMatchObject({ tipo: 'RECHAZADO', codigo: 'RUTA_NO_DISPONIBLE' });
    expect(f404).toHaveBeenCalledTimes(1);
    const f500 = jest.fn(async () => resp(500, { detail: 'x' }));
    expect((await crearCliente(cfg, f500 as unknown as typeof fetch).viviendaRamaCategoria!('abc', { row_version: 3 })).tipo).toBe('INDETERMINADO');
  });
});
