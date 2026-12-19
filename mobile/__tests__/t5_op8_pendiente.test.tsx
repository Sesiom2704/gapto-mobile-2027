// ============================================================
// GAPTO MOBILE 2027
// Fichero: t5_op8_pendiente.test.tsx
// Ruta: mobile/__tests__/t5_op8_pendiente.test.tsx
// Descripción: F06 T5 · E5 op 8 mínima · contención en los tres consumidores de «Pendiente con» (CONTENCION v0.1.3 §4, G-CON-10; PE-V023-05): `PendienteConScreen`, `PendienteCompacto` y la ficha de tercero de Ajustes. Tres estados distintos: sin posiciones de ningún tipo («No hay pendientes» solo aquí); solo fianzas (nunca «No tienes nada pendiente», «Te debe» / «Le debes» 0,00 €); con ambas (subtotales del servidor, solo de lo compensable). El bloque de fianzas va en su dirección, sin swipe ni acción, con la nota; NO_FIABLE y saldo desconocido como «Pendiente sin calcular»; INCONSISTENTE sin cifra.
// Versión: 0.1.0 (F06 T5 E5 op 8 mínima, parte B, B8)
// ============================================================

import './tiempos_rn';
import { act, render, screen } from '@testing-library/react-native';
import React from 'react';
import { SafeAreaProvider } from 'react-native-safe-area-context';

import type { ClienteApi, Respuesta } from '../src/api/cliente';
import { hayPendiente, PendienteCompacto } from '../src/components/PendienteCompacto';
import { hayPendiente as hayPendienteFicha, textoNoCompensable, TEXTO_FIANZAS_APARTE, type PendienteConPersona,
  type PosicionNoCompensable, type PosicionPendiente } from '../src/domain/reparto';
import { PendienteConScreen } from '../src/screens/PendienteConScreen';
import { ProveedorTema } from '../src/theme/tema';

const METRICAS = { frame: { x: 0, y: 0, width: 393, height: 852 }, insets: { top: 59, left: 0, right: 0, bottom: 34 } };
const R: PosicionNoCompensable = { entidad_id: 'r1', contrato_id: 'c1', naturaleza: 'FIANZA_RECIBIDA', direccion: 'LE_DEBES', saldo: '600.00', moneda: 'EUR', estado: 'SANA', motivo: null };
const D: PosicionNoCompensable = { entidad_id: 'd1', contrato_id: 'c1', naturaleza: 'DEPOSITO_FIANZA', direccion: 'TE_DEBE', saldo: '450.00', moneda: 'EUR', estado: 'SANA', motivo: null };
const pos = (id: string, saldo: string): PosicionPendiente => ({
  entidad_id: id, entidad_row_version: 1, tipo: 'DERECHO_COBRO', nombre: null, saldo, estado: 'ACTIVA', apertura_indeterminada: false,
  origen_hecho_id: `h-${id}`, origen_fecha: '2026-10-01', origen_concepto: `Gasto ${id}`, origen_tercero: null,
});
const vacio: PendienteConPersona = { tercero_id: 'luis', nombre: 'Luis', te_debe: null, le_debes: null, neto: null, neto_estado: 'SIN_POSICIONES', posiciones: [] };
const soloFianzas: PendienteConPersona = { ...vacio, no_compensables: [R] };
const ambas: PendienteConPersona = { ...vacio, te_debe: '40.00', le_debes: '0.00', neto: '40.00', neto_estado: 'DETERMINADO', posiciones: [pos('o1', '40.00')], no_compensables: [R] };

const ok = (datos: PendienteConPersona): Respuesta<PendienteConPersona> => ({ tipo: 'OK', datos });
const esperar = async () => {
  for (let i = 0; i < 6; i++) await act(async () => { await new Promise((r) => setTimeout(r, 0)); });
};
function envolver(nodo: React.ReactElement) {
  render(<SafeAreaProvider initialMetrics={METRICAS}><ProveedorTema forzar="light">{nodo}</ProveedorTema></SafeAreaProvider>);
}
function clientePendiente(p: PendienteConPersona) {
  return { pendienteCon: jest.fn(async () => ok(p)), cuentasElegibles: jest.fn(async () => ({ tipo: 'OK', datos: { operacion: 'INGRESO', cuentas: [] } })) } as unknown as ClienteApi;
}

// ================================================================== dominio
test('textos de las fianzas: dirección, cifra solo si es fiable, inconsistente sin cifra', () => {
  expect(textoNoCompensable(R)).toBe('Le debes 600,00 € · fianza');
  expect(textoNoCompensable(D)).toBe('Te debe 450,00 € · depósito de fianza');
  expect(textoNoCompensable({ ...D, saldo: null, estado: 'NO_FIABLE', motivo: 'LECTURA_CONCURRENTE' })).toBe('Te debe · depósito de fianza · Pendiente sin calcular');
  expect(textoNoCompensable({ ...R, saldo: null, estado: 'INCONSISTENTE', motivo: 'SIN_K' })).toBe('Le debes · fianza · Los datos de esta fianza no cuadran');
  expect(hayPendiente(vacio)).toBe(false);
  expect(hayPendiente(soloFianzas)).toBe(true);
  expect(hayPendienteFicha(soloFianzas)).toBe(true);
  expect(hayPendienteFicha(vacio)).toBe(false);
});

// ================================================================== PendienteConScreen
async function pantalla(p: PendienteConPersona) {
  envolver(<PendienteConScreen cliente={clientePendiente(p)} nuevoId={() => 'x'} ahora={() => new Date(2026, 10, 20, 10)} terceroId="luis"
    nombre="Luis" entidadId={null} onCerrar={jest.fn()} />);
  await esperar();
}

test('PendienteCon · sin nada: «No tienes nada pendiente» y sin bloque de fianzas', async () => {
  await pantalla(vacio);
  expect(screen.getByTestId('pendiente-nada')).toBeTruthy();
  expect(screen.queryByTestId('pendiente-fianzas')).toBeNull();
});

test('PendienteCon · solo fianzas: nunca «nada pendiente»; 0,00 € de compensables y el bloque con su nota, sin swipe', async () => {
  await pantalla(soloFianzas);
  expect(screen.queryByTestId('pendiente-nada')).toBeNull();
  expect(screen.getByTestId('pendiente-te-debe').props.children).toBe('0,00 €');
  expect(screen.getByTestId('pendiente-fianzas-r1').props.children).toBe('Le debes 600,00 € · fianza');
  expect(screen.getByText(TEXTO_FIANZAS_APARTE)).toBeTruthy();
  expect(screen.queryByTestId('posicion-r1')).toBeNull();                 // no es una fila deslizable ni pulsable
});

test('PendienteCon · ambas: subtotales y neto del servidor (solo compensables) y la fianza aparte', async () => {
  await pantalla(ambas);
  expect(screen.getByTestId('pendiente-te-debe').props.children).toBe('40,00 €');
  expect(screen.getByTestId('posicion-o1')).toBeTruthy();
  expect(screen.getByTestId('pendiente-fianzas-r1')).toBeTruthy();
});

test('PendienteCon · NO_FIABLE: «Pendiente sin calcular», sin cifra', async () => {
  await pantalla({ ...soloFianzas, no_compensables: [{ ...D, saldo: null, estado: 'NO_FIABLE', motivo: 'LECTURA_CONCURRENTE' }] });
  expect(screen.getByTestId('pendiente-fianzas-d1').props.children).toContain('Pendiente sin calcular');
});

// ================================================================== PendienteCompacto
async function compacto(p: PendienteConPersona) {
  const onVisible = jest.fn();
  envolver(<PendienteCompacto cliente={clientePendiente(p)} terceroId="luis" nombre="Luis" onAbrir={jest.fn()} onVisible={onVisible} />);
  await esperar();
  return onVisible;
}

test('Compacto · sin nada: no aparece', async () => {
  const v = await compacto(vacio);
  expect(screen.queryByTestId('pendiente-compacto-luis')).toBeNull();
  expect(v).toHaveBeenCalledWith(false);
});

test('Compacto · solo fianzas: aparece (nunca se oculta una fianza), 0,00 € y el bloque con su nota', async () => {
  const v = await compacto(soloFianzas);
  expect(v).toHaveBeenCalledWith(true);
  expect(screen.getByTestId('pendiente-compacto-luis-te-debe').props.children).toBe('0,00 €');
  expect(screen.getByTestId('pendiente-compacto-luis-fianzas-r1').props.children).toBe('Le debes 600,00 € · fianza');
  expect(screen.getByText(TEXTO_FIANZAS_APARTE)).toBeTruthy();
});

test('Compacto · ambas: los totales del servidor tal cual y la fianza aparte', async () => {
  await compacto(ambas);
  expect(screen.getByTestId('pendiente-compacto-luis-te-debe').props.children).toBe('40,00 €');
  expect(screen.getByTestId('pendiente-compacto-luis-partida-o1')).toBeTruthy();
  expect(screen.getByTestId('pendiente-compacto-luis-fianzas-r1')).toBeTruthy();
});

test('Compacto · NO_FIABLE soportado', async () => {
  await compacto({ ...soloFianzas, no_compensables: [{ ...R, saldo: null, estado: 'NO_FIABLE', motivo: 'LECTURA_CONCURRENTE' }] });
  expect(screen.getByTestId('pendiente-compacto-luis-fianzas-r1').props.children).toContain('Pendiente sin calcular');
});

// ================================================================== ficha de tercero (Ajustes › Terceros)
async function ficha(p: PendienteConPersona) {
  const { TercerosAjustesScreen } = require('../src/screens/TercerosAjustesScreen');
  const { clienteCategoriasStub } = require('./fixtures_categorias');
  const okR = <T,>(datos: T) => ({ tipo: 'OK', datos });
  const cliente = {
    ...clienteCategoriasStub(),
    listarTerceros: jest.fn(async () => okR({ terceros: [{ id: 'luis', nombre: 'Luis', naturaleza: 'PERSONA', enabled: true, row_version: 1, usos: 1 }] })),
    afinidadesTercero: jest.fn(async () => okR({ tercero_id: 'luis', tipo: 'GASTO', guardadas: [], segun_historial: [], total_registros: 0 })),
    pendienteCon: jest.fn(async () => okR(p)),
  } as unknown as ClienteApi;
  envolver(<TercerosAjustesScreen cliente={cliente} nuevoId={() => 'x'} ahora={() => new Date(2026, 10, 20, 10)} onAtras={jest.fn()}
    onInmersiva={jest.fn()} volverA="luis" onPendienteCon={jest.fn()} />);
  await esperar();
}

test('Ficha de tercero · sin nada: sin acceso «Pendiente con»', async () => {
  await ficha(vacio);
  expect(screen.queryByTestId('ajter-pendiente')).toBeNull();
});

test('Ficha de tercero · solo fianzas: el acceso aparece con 0,00 € de compensables y el bloque con su nota', async () => {
  await ficha(soloFianzas);
  expect(screen.getByTestId('ajter-pendiente-texto').props.children).toBe('Te debe 0,00 € · Le debes 0,00 €');
  expect(screen.getByTestId('ajter-fianzas-r1').props.children).toBe('Le debes 600,00 € · fianza');
  expect(screen.getByTestId('ajter-fianzas-nota')).toBeTruthy();
});

test('Ficha de tercero · ambas y NO_FIABLE: totales del servidor y la fianza sin cifra', async () => {
  await ficha({ ...ambas, no_compensables: [{ ...R, saldo: null, estado: 'NO_FIABLE', motivo: 'LECTURA_CONCURRENTE' }] });
  expect(screen.getByTestId('ajter-pendiente-texto').props.children).toBe('Te debe 40,00 € · Le debes 0,00 €');
  expect(screen.getByTestId('ajter-fianzas-r1').props.children).toContain('Pendiente sin calcular');
});
