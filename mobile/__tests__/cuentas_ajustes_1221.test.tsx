// ============================================================
// GAPTO MOBILE 2027
// Fichero: cuentas_ajustes_1221.test.tsx
// Ruta: mobile/__tests__/cuentas_ajustes_1221.test.tsx
// Descripción: Alta de cuentas y ficha de cuenta con pestañas (Datos · Podrá · Historial) expuestas SOLO desde Ajustes › Cuentas (decisión 17bl). En la app: Más › Ajustes › Cuentas ofrece «+ Nueva cuenta» y, en el detalle de una cuenta activa, «Editar» (la ficha con pestañas). Con el interruptor `cuentas_ux4` apagado (el servidor no responde) la lista dice que crear no está disponible y «Editar» se sustituye por una nota. La lista de cuentas del formulario de registro (PanelCuentas) no ofrece ni alta ni edición. Y solo App.tsx pasa `altaCuentas`, y solo a la pantalla de Ajustes.
// Versión: 0.1.0 (F06 1221 UI-1221B T2)
// ============================================================

import './tiempos_rn';
import { act, fireEvent, render, screen, waitFor } from '@testing-library/react-native';
import React from 'react';
import { SafeAreaProvider } from 'react-native-safe-area-context';

import { Raiz } from '../App';
import type { ClienteApi, Respuesta } from '../src/api/cliente';
import type { ClienteCuentas, FichaCuenta, OpcionesAlta } from '../src/api/cuentas';
import { PanelCuentas } from '../src/components/FaltaCuenta';
import { ProveedorTema } from '../src/theme/tema';

import { clienteCategoriasStub, nodo } from './fixtures_categorias';

// Módulos de Node disponibles en Jest; tipado mínimo local para no añadir @types/node al proyecto.
declare const __dirname: string;
interface Entrada { name: string; isDirectory(): boolean }
const fs: { readdirSync(d: string, o: { withFileTypes: true }): Entrada[]; readFileSync(f: string, e: 'utf8'): string } = require('fs');
const path: { join(...p: string[]): string; resolve(...p: string[]): string; basename(p: string): string } = require('path');

jest.mock('expo-font', () => ({ ...jest.requireActual('expo-font'), isLoaded: () => true }));

const METRICAS = { frame: { x: 0, y: 0, width: 393, height: 852 }, insets: { top: 59, left: 0, right: 0, bottom: 34 } };
const ok = <T,>(datos: T) => ({ tipo: 'OK', datos }) as Respuesta<T>;
const pulsar = async (id: string) => act(async () => fireEvent.press(screen.getByTestId(id)));
const YO = 'a0000000-0000-4000-8000-000000000001';
const BANCO = 'b0000000-0000-4000-8000-000000000001';
const CUENTA = 'c0000000-0000-4000-8000-000000000001';

const OPCIONES: OpcionesAlta = {
  tipos: [{ tipo: 'CORRIENTE', naturaleza: 'ACTIVO', computa_liquidez: true, computa_patrimonio: true, permite_negativo: false, banco: 'OBLIGATORIO', capacidades_propuestas: ['PAGAR_GASTO'] }],
  bancos: [{ tercero_id: BANCO, nombre: 'Banco Sabadell' }],
  actores: [{ actor_id: YO, yo: true, nombre: 'Tú' }],
};
const FICHA: FichaCuenta = {
  cuenta_id: CUENTA, nombre: 'Gastos Generales', tipo: 'CORRIENTE', naturaleza: 'ACTIVO', moneda: 'EUR', saldo_apertura: null, fecha_apertura: null,
  computa_liquidez: true, computa_patrimonio: true, permite_negativo: false, estado: 'ACTIVA', row_version: 3,
  banco: { tercero_id: BANCO, nombre: 'Banco Sabadell' }, participaciones: [], capacidades: ['PAGAR_GASTO'],
};
const sinRuta = { tipo: 'INDETERMINADO', mensaje: 'x' } as Respuesta<never>; // un 404 sin código llega como INDETERMINADO

function cuentasApi(encendido: boolean): ClienteCuentas {
  return {
    opcionesAlta: jest.fn(async () => (encendido ? ok(OPCIONES) : sinRuta)),
    fichaCuenta: jest.fn(async () => (encendido ? ok(FICHA) : sinRuta)),
    altaCuenta: jest.fn(),
    editarCuenta: jest.fn(),
  } as unknown as ClienteCuentas;
}

const capCuenta = () => ({
  cuenta_id: CUENTA, nombre: 'Gastos Generales', estado: 'ACTIVA', row_version: 3, origen_v3: false, sin_configurar: false,
  capacidades: ['PAGAR_GASTO', 'RECIBIR_INGRESO', 'TRANSFERIR_SALIDA', 'TRANSFERIR_ENTRADA'].map((k) => ({ codigo: k, etiqueta: k, efecto: 'x', permitida: k === 'PAGAR_GASTO', editable: true })),
  otras: ['COMPRA_TARJETA', 'DOMICILIAR'].map((k) => ({ codigo: k, etiqueta: k, efecto: 'x', permitida: false, editable: false })),
});

function cliente(): ClienteApi {
  const arbol = [nodo({ id: 'hogar', nombre: 'Hogar' })];
  return {
    ...clienteCategoriasStub(arbol),
    arbolCategorias: jest.fn(async () => ok({ categorias: arbol })),
    registrarGastoPagado: jest.fn(async () => ({ tipo: 'INDETERMINADO' as const, mensaje: '' })),
    cuentasPago: jest.fn(async () => ok({ cuentas: [] })),
    gastoMes: jest.fn(async () => ({ tipo: 'INDETERMINADO' as const, mensaje: '' })),
    listarTerceros: jest.fn(async () => ok({ terceros: [] })),
    buscarTerceros: jest.fn(async () => ok({ terceros: [] })),
    senalesTerceros: jest.fn(async () => ok({ terceros: [] })),
    listarCapacidades: jest.fn(async () => ok({ cuentas: [capCuenta()], sin_configurar: 0 })),
    detalleCapacidades: jest.fn(async () => ok(capCuenta())),
    historialCapacidades: jest.fn(async () => ok({ entradas: [] })),
    impactoCapacidad: jest.fn(async () => ok({ plantillas: [], preferencias: [] })),
  } as unknown as ClienteApi;
}

async function irACuentasDeAjustes(encendido: boolean) {
  const cuentasAlta = cuentasApi(encendido);
  render(
    <SafeAreaProvider initialMetrics={METRICAS}>
      <ProveedorTema forzar="light">
        <Raiz cliente={cliente()} nuevoId={() => 'i0000000-0000-4000-8000-000000000001'} ahora={() => new Date(2026, 10, 12, 10)} cuentasAlta={cuentasAlta} />
      </ProveedorTema>
    </SafeAreaProvider>,
  );
  for (let i = 0; i < 3; i++) await act(async () => { await new Promise((r) => setTimeout(r, 0)); });
  await pulsar('tab-MAS');
  await pulsar('mas-ajustes');
  await pulsar('ajustes-cuentas');
  await screen.findByTestId(`cap-fila-${CUENTA}`);
  return cuentasAlta;
}

describe('Ajustes › Cuentas: alta y ficha con pestañas (17bl)', () => {
  test('con el interruptor encendido: «+ Nueva cuenta» abre el alta y «Editar» la ficha con pestañas Datos · Podrá · Historial', async () => {
    const api = await irACuentasDeAjustes(true);
    expect(await screen.findByTestId('cap-nueva-cuenta')).toBeTruthy();
    expect(screen.queryByTestId('cap-nueva-cuenta-no')).toBeNull();
    expect(screen.getByTestId('tab-MAS')).toBeTruthy();
    await pulsar('cap-nueva-cuenta');
    expect(await screen.findByTestId('cuenta-nueva')).toBeTruthy();
    expect(screen.queryByTestId('tab-MAS')).toBeNull(); // el formulario oculta la barra inferior
    await pulsar('cuenta-nueva-cancelar');
    expect(screen.getByTestId('tab-MAS')).toBeTruthy();
    await pulsar(`cap-fila-${CUENTA}`);
    await screen.findByTestId('cap-registro');
    expect(await screen.findByTestId('cap-editar-cuenta')).toBeTruthy();
    expect(screen.queryByTestId('cap-editar-no')).toBeNull();
    await pulsar('cap-editar-cuenta');
    expect(await screen.findByTestId('cuenta-editar')).toBeTruthy();
    for (const k of ['DATOS', 'PODRA', 'HISTORIAL']) expect(screen.getByTestId(`cuenta-editar-pestana-${k}`)).toBeTruthy();
    expect(api.fichaCuenta).toHaveBeenCalledWith(CUENTA);
  });

  test('con el interruptor apagado: la lista lo dice, sin «+ Nueva cuenta»; el detalle se ve y «Editar» es una nota', async () => {
    await irACuentasDeAjustes(false);
    expect(await screen.findByTestId('cap-nueva-cuenta-no')).toBeTruthy();
    expect(screen.queryByTestId('cap-nueva-cuenta')).toBeNull();
    await pulsar(`cap-fila-${CUENTA}`);
    await screen.findByTestId('cap-registro'); // el detalle (capacidades) se ve
    expect(await screen.findByTestId('cap-editar-no')).toBeTruthy();
    expect(screen.queryByTestId('cap-editar-cuenta')).toBeNull();
  });
});

describe('La entrada existe solo desde Ajustes', () => {
  test('la lista de cuentas del formulario de registro (PanelCuentas) no ofrece alta ni edición', async () => {
    render(
      <SafeAreaProvider initialMetrics={METRICAS}>
        <ProveedorTema forzar="light">
          <PanelCuentas cliente={cliente()} etiquetaAtras="Gasto" onCerrar={() => {}} />
        </ProveedorTema>
      </SafeAreaProvider>,
    );
    fireEvent.press(await screen.findByTestId(`cap-fila-${CUENTA}`));
    await screen.findByTestId('cap-registro');
    expect(screen.queryByTestId('cap-nueva-cuenta')).toBeNull();
    expect(screen.queryByTestId('cap-nueva-cuenta-no')).toBeNull();
    expect(screen.queryByTestId('cap-editar-cuenta')).toBeNull();
    await waitFor(() => expect(screen.queryByTestId('cap-editar-no')).toBeNull());
  });

  test('en el código solo App.tsx pasa `altaCuentas`, y solo a la pantalla de Ajustes › Cuentas', () => {
    const raiz = path.resolve(__dirname, '..');
    const ficheros: string[] = [];
    const recorrer = (d: string) => {
      for (const e of fs.readdirSync(d, { withFileTypes: true })) {
        const p = path.join(d, e.name);
        if (e.isDirectory()) recorrer(p);
        else if (/\.tsx?$/.test(e.name)) ficheros.push(p);
      }
    };
    recorrer(path.join(raiz, 'src'));
    ficheros.push(path.join(raiz, 'App.tsx'));
    const pasan = ficheros.filter((f) => /\baltaCuentas=\{/.test(fs.readFileSync(f, 'utf8'))).map((f) => path.basename(f));
    expect(pasan).toEqual(['App.tsx']);
    const app = fs.readFileSync(path.join(raiz, 'App.tsx'), 'utf8');
    expect(app.match(/altaCuentas=\{/g)).toHaveLength(1);
    expect(app).toMatch(/pantallaMas === 'CUENTAS'[\s\S]{0,400}altaCuentas=\{altaCuentas\}/);
  });
});
