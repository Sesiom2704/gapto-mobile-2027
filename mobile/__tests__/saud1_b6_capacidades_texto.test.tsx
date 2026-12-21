// ============================================================
// GAPTO MOBILE 2027
// Fichero: saud1_b6_capacidades_texto.test.tsx
// Ruta: mobile/__tests__/saud1_b6_capacidades_texto.test.tsx
// Descripción: F06 TU-F06 S-AUD-1 fase 1 · B6 (STOP-18 / B6-CTR-37; contrato UX-4 Cuentas v0.8 l. 123), sin cambio de producto. Con la puerta `altaCuentas` (alta O1), «Nueva cuenta» propone «Podrá» SEGÚN EL TIPO (la propuesta llega del servidor por tipo). Si el usuario desmarca las cuatro capacidades del registro, la cuenta nueva queda `sin_configurar` (semántica de `capacidades/lecturas.py`: ninguna de las cuatro) y el detalle muestra `TEXTO_NO_DEDUCE` («Todo empieza desactivado: Gapto no lo deduce del tipo de cuenta.», `capacidades.ts:32`, `CuentasCapacidadesScreen.tsx:257`), que es falso para esa cuenta: no empezó desactivada y Gapto sí propuso por tipo. ROJA hoy. La segunda prueba fija el contexto (con la propuesta intacta la cuenta no está sin configurar y el texto no aparece; verde) y la tercera, que sin `altaCuentas` el texto sigue para las cuentas existentes (verde; no se decide aquí su redacción).
// Versión: 0.1.0 (F06 TU-F06 S-AUD-1 fase 1 · B6; mandato consolidado S-AUD-1 v1.0, dictamen 33 STOP-18)
// ============================================================
import './tiempos_rn';
import { act, fireEvent, render, screen } from '@testing-library/react-native';
import React from 'react';
import { SafeAreaProvider } from 'react-native-safe-area-context';

import type { ClienteApi, Respuesta } from '../src/api/cliente';
import type { ClienteCuentas, FichaCuenta, OpcionesAlta, PayloadAltaCuenta } from '../src/api/cuentas';
import { TEXTO_NO_DEDUCE } from '../src/domain/capacidades';
import { CuentasCapacidadesScreen } from '../src/screens/CuentasCapacidadesScreen';
import { ProveedorTema } from '../src/theme/tema';

const AHORA = () => new Date(2026, 9, 20, 10, 0, 0);
const YO = 'a0000000-0000-4000-8000-000000000001';
const BANCO = 'b0000000-0000-4000-8000-000000000001';
const NUEVA = 'c0000000-0000-4000-8000-0000000000n1';
const REGISTRO = ['PAGAR_GASTO', 'RECIBIR_INGRESO', 'TRANSFERIR_SALIDA', 'TRANSFERIR_ENTRADA'] as const;
const FALSO_ALTA_NUEVA = /(no lo deduce del tipo|Todo empieza desactivado)/;

const ok = <T,>(datos: T) => ({ tipo: 'OK', datos }) as Respuesta<T>;
const OPCIONES: OpcionesAlta = {
  tipos: [
    { tipo: 'CORRIENTE', naturaleza: 'ACTIVO', computa_liquidez: true, computa_patrimonio: true, permite_negativo: false, banco: 'OBLIGATORIO',
      capacidades_propuestas: [...REGISTRO] },
  ],
  bancos: [{ tercero_id: BANCO, nombre: 'Banco Sabadell' }],
  actores: [{ actor_id: YO, yo: true, nombre: 'Tú' }],
} as OpcionesAlta;

function ficha(nombre: string, capacidades: string[]): FichaCuenta {
  return {
    cuenta_id: NUEVA, nombre, tipo: 'CORRIENTE', naturaleza: 'ACTIVO', moneda: 'EUR', saldo_apertura: null, fecha_apertura: null,
    computa_liquidez: true, computa_patrimonio: true, permite_negativo: false, estado: 'ACTIVA', row_version: 1,
    banco: { tercero_id: BANCO, nombre: 'Banco Sabadell' }, participaciones: [{ actor_id: YO, porcentaje: '100.00' }], capacidades,
  } as unknown as FichaCuenta;
}

/** Servidor doble coherente: lo que se crea es lo que se lista y se detalla (sin_configurar = ninguna de las cuatro). */
function servidor() {
  const altas: PayloadAltaCuenta[] = [];
  const creadas: { nombre: string; capacidades: string[] }[] = [];
  const capCuenta = (x: { nombre: string; capacidades: string[] }) => ({
    cuenta_id: NUEVA, nombre: x.nombre, estado: 'ACTIVA', row_version: 1, origen_v3: false,
    sin_configurar: !REGISTRO.some((k) => x.capacidades.includes(k)),
    capacidades: REGISTRO.map((k) => ({ codigo: k, etiqueta: k, efecto: 'x', permitida: x.capacidades.includes(k), editable: true })),
    otras: [],
  });
  const cuentas: ClienteCuentas = {
    opcionesAlta: jest.fn(async () => ok(OPCIONES)),
    fichaCuenta: jest.fn(async () => ok(ficha(creadas[0]?.nombre ?? 'x', creadas[0]?.capacidades ?? []))),
    altaCuenta: jest.fn(async (p: PayloadAltaCuenta) => {
      altas.push(p);
      creadas.push({ nombre: p.nombre, capacidades: [...(p.capacidades ?? [])] });
      return ok({ cuenta: ficha(p.nombre, [...(p.capacidades ?? [])]), idempotente: false });
    }),
    editarCuenta: jest.fn(async () => ok({ cuenta: ficha('x', []), idempotente: false })),
  } as unknown as ClienteCuentas;
  const cliente = {
    listarTerceros: jest.fn(async () => ok({ terceros: [{ id: BANCO, nombre: 'Banco Sabadell', naturaleza: 'EMPRESA', enabled: true, row_version: 1 }] })),
    buscarTerceros: jest.fn(async () => ok({ terceros: [] })),
    senalesTerceros: jest.fn(async () => ok({ terceros: [] })),
    listarCapacidades: jest.fn(async () => ok({ cuentas: creadas.map(capCuenta), sin_configurar: creadas.map(capCuenta).filter((x) => x.sin_configurar).length })),
    detalleCapacidades: jest.fn(async () => ok(capCuenta(creadas[0]))),
  } as unknown as ClienteApi;
  return { cuentas, cliente, altas };
}

function envolver(nodo: React.ReactElement) {
  return render(
    <SafeAreaProvider initialMetrics={{ frame: { x: 0, y: 0, width: 393, height: 852 }, insets: { top: 59, left: 0, right: 0, bottom: 34 } }}>
      <ProveedorTema forzar="light">{nodo}</ProveedorTema>
    </SafeAreaProvider>,
  );
}

let n = 0;
const nuevoId = () => `i0000000-0000-4000-8000-${String(++n).padStart(12, '0')}`;

async function altaCorriente(srv: ReturnType<typeof servidor>, desmarcarTodo: boolean) {
  const alta = { cuentas: srv.cuentas, contratos: { anadirRoles: jest.fn(async () => ok({})) } as any, nuevoId, ahora: AHORA };
  envolver(<CuentasCapacidadesScreen cliente={srv.cliente} etiquetaAtras="Ajustes" onAtras={() => {}} altaCuentas={alta} />);
  fireEvent.press(await screen.findByTestId('cap-nueva-cuenta'));
  await screen.findByTestId('cuenta-nueva');
  fireEvent.press(screen.getByTestId('cuenta-tipo-CORRIENTE'));
  fireEvent.press(screen.getByTestId('cuenta-nueva-pestana-PODRA'));   // 17bp-a: «Podrá» tiene su pestaña en el alta
  for (const k of REGISTRO) expect(screen.getByTestId(`cuenta-podra-${k}`).props.value).toBe(true);   // Gapto propone por tipo
  if (desmarcarTodo) for (const k of REGISTRO) fireEvent(screen.getByTestId(`cuenta-podra-${k}`), 'valueChange', false);
  fireEvent.press(screen.getByTestId('cuenta-nueva-pestana-DATOS'));
  fireEvent.press(screen.getByTestId('cuenta-banco'));
  fireEvent.press(await screen.findByTestId(`tercero-${BANCO}`));
  fireEvent.changeText(screen.getByTestId('cuenta-nombre'), 'Nueva corriente');
  await act(async () => { fireEvent.press(screen.getByTestId('cuenta-crear')); });
  expect(srv.altas).toHaveLength(1);
  expect(srv.altas[0].capacidades).toEqual(desmarcarTodo ? [] : [...REGISTRO]);
  await act(async () => { fireEvent.press(await screen.findByTestId('cuenta-nueva-hecho-ok')); });
  fireEvent.press(await screen.findByTestId(`cap-fila-${NUEVA}`));
  await screen.findByTestId('cap-registro');
}

describe('STOP-18: «Todo empieza desactivado…» frente al alta nueva (O1)', () => {
  test('cuenta creada por el alta nuevo con la propuesta desmarcada: el detalle no dice que Gapto no deduce del tipo (ROJA hoy)', async () => {
    const srv = servidor();
    await altaCorriente(srv, true);
    expect(screen.queryByText(FALSO_ALTA_NUEVA)).toBeNull();
  });

  test('contexto: con la propuesta del tipo intacta la cuenta no está sin configurar y el texto no aparece', async () => {
    const srv = servidor();
    await altaCorriente(srv, false);
    expect(screen.queryByTestId('cap-no-deduce')).toBeNull();
  });

  test('contexto: sin `altaCuentas` (cuentas existentes) el texto se muestra tal cual en una cuenta sin configurar', async () => {
    const srv = servidor();
    await act(async () => { await srv.cuentas.altaCuenta({ nombre: 'Existente', capacidades: [] } as any); });
    envolver(<CuentasCapacidadesScreen cliente={srv.cliente} etiquetaAtras="Ajustes" onAtras={() => {}} />);
    fireEvent.press(await screen.findByTestId(`cap-fila-${NUEVA}`));
    await screen.findByTestId('cap-registro');
    expect(screen.getByTestId('cap-no-deduce').props.children).toBe(TEXTO_NO_DEDUCE);
  });
});
