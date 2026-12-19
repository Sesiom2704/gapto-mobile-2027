// ============================================================
// GAPTO MOBILE 2027
// Fichero: t1217i_b4_fianza_buscador.test.tsx
// Ruta: mobile/__tests__/t1217i_b4_fianza_buscador.test.tsx
// Descripcion: F06 1217i B4 · FIA-BUSC (H-V04-01): buscador del selector de acreedor (FIANZA_R) y de organismo (FIANZA_D) de la ficha de la fianza. Filtro local por nombre (normalizado, sin acentos ni mayusculas), el elegido sigue visible, «Ningun resultado», respeta la naturaleza (M-13) y se limpia al reabrir. Reutiliza el arnes de red de t5_op8_fianza (cliente simulado, cola en memoria).
// Version: 0.1.0 (F06 1217i B4)
//   0.1.1 (1217i SERIE-2): par DEPOSITO_VIVO (FIANZA_CON_DEPOSITO no es un ParFianza; error TS2820).
// ============================================================

import './tiempos_rn';
import { act, fireEvent, render, screen } from '@testing-library/react-native';
import React from 'react';
import { SafeAreaProvider } from 'react-native-safe-area-context';

import type { ClienteApi, Respuesta } from '../src/api/cliente';
import type { ClienteFianza, FichaFianza } from '../src/api/fianza';
import { FianzaScreen } from '../src/screens/FianzaScreen';
import { ColaAccionRapida, CONFIG_FIANZA, type AlmacenCola, type EjecutorCola, type Temporizadores } from '../src/state/colaAccionRapida';
import { ProveedorTema } from '../src/theme/tema';

const METRICAS = { frame: { x: 0, y: 0, width: 393, height: 852 }, insets: { top: 59, left: 0, right: 0, bottom: 34 } };
const ok = <T,>(datos: T): Respuesta<T> => ({ tipo: 'OK', datos });
const CONTRATO = 'c-1';

const reloj: Temporizadores = { ahora: () => 0, programar: () => 0, cancelar: () => undefined };
const datos = new Map<string, string>();
const almacen: AlmacenCola = { leer: async (k) => datos.get(k) ?? null, escribir: async (k, t) => { datos.set(k, t); } };
const ejecutor: EjecutorCola = {
  enviar: async () => ({ tipo: 'OK', datos: {} }),
  identidad: async () => 'A',
  estadoPrevision: async () => null,
};
const nuevaCola = () => new ColaAccionRapida(ejecutor, almacen, reloj, CONFIG_FIANZA);

const ficha = (x: Partial<FichaFianza> = {}): FichaFianza => ({
  contrato_id: CONTRATO, contrato_row_version: 1, origen: 'NUEVO', par: 'AUSENCIA_LEGITIMA', motivo: null, fianza: null,
  deposito: null, alcance_titularidad: 'EXCLUSIVA',
  acciones: { registrar: { permitida: true, motivo: null }, depositar: { permitida: false, motivo: 'FIANZA_INEXISTENTE' },
    recuperar: { permitida: false, motivo: 'FIANZA_INEXISTENTE' } }, ...x,
});
const TERCEROS = [
  { id: 't1', nombre: 'Luis Acreedor', naturaleza: 'PERSONA', enabled: true, row_version: 1 },
  { id: 't2', nombre: 'Inmobiliaria Ñandú SL', naturaleza: 'EMPRESA', enabled: true, row_version: 1 },
  { id: 't3', nombre: 'Marta Pérez', naturaleza: 'PERSONA', enabled: true, row_version: 1 },
  { id: 't4', nombre: 'Luis Inactivo', naturaleza: 'PERSONA', enabled: false, row_version: 1 },
  { id: 'o1', nombre: 'IVIMA', naturaleza: 'ORGANISMO', enabled: true, row_version: 1 },
  { id: 'o2', nombre: 'Agencia de Vivienda', naturaleza: 'ORGANISMO', enabled: true, row_version: 1 },
];
const esperar = async () => {
  for (let i = 0; i < 6; i++) await act(async () => { await new Promise((r) => setTimeout(r, 0)); });
};
async function montar(f: FichaFianza) {
  const fianza = { ficha: jest.fn(async () => ok(f)), registrar: jest.fn(), depositar: jest.fn(), recuperar: jest.fn() } as unknown as ClienteFianza;
  const cliente = {
    cuentasElegibles: jest.fn(async () => ok({ operacion: 'INGRESO', cuentas: [{ cuenta_id: 'cta', nombre: 'Cuenta solo mía', moneda: 'EUR' }] })),
    listarTerceros: jest.fn(async () => ok({ terceros: TERCEROS })),
  } as unknown as ClienteApi;
  const cola = nuevaCola();
  await cola.restaurar();
  render(
    <SafeAreaProvider initialMetrics={METRICAS}>
      <ProveedorTema forzar="light">
        <FianzaScreen cliente={cliente} fianza={fianza} cola={cola} contratoId={CONTRATO} contratoNombre="26-HAB1" nuevoId={() => 'nuevo-id'}
          ahora={() => new Date(2026, 10, 20, 10)} onAtras={jest.fn()} />
      </ProveedorTema>
    </SafeAreaProvider>,
  );
  await esperar();
}
const abrirR = async () => { await montar(ficha()); fireEvent.press(screen.getByTestId('fianza-registrar')); await esperar(); };
const filtro = () => screen.getByTestId('fianza-tercero-filtro');

test('FIA-BUSC-1: el acreedor tiene buscador; sin escribir se ven los candidatos activos de su naturaleza', async () => {
  await abrirR();
  expect(filtro()).toBeTruthy();
  expect(screen.getByTestId('fianza-tercero-t1')).toBeTruthy();
  expect(screen.getByTestId('fianza-tercero-t2')).toBeTruthy();
  expect(screen.queryByTestId('fianza-tercero-t4')).toBeNull();   // inactivo
  expect(screen.queryByTestId('fianza-tercero-o1')).toBeNull();   // organismo no es acreedor (M-13)
});

test('FIA-BUSC-2: escribir filtra por nombre sin distinguir mayusculas ni acentos', async () => {
  await abrirR();
  fireEvent.changeText(filtro(), 'PEREZ');
  expect(screen.getByTestId('fianza-tercero-t3')).toBeTruthy();
  expect(screen.queryByTestId('fianza-tercero-t1')).toBeNull();
  fireEvent.changeText(filtro(), 'nandu');
  expect(screen.getByTestId('fianza-tercero-t2')).toBeTruthy();
  expect(screen.queryByTestId('fianza-tercero-t3')).toBeNull();
});

test('FIA-BUSC-3: sin coincidencias, «Ningun resultado»; al borrar el filtro vuelve la lista', async () => {
  await abrirR();
  fireEvent.changeText(filtro(), 'zzz');
  expect(screen.getByTestId('fianza-terceros-sin-resultado')).toBeTruthy();
  expect(screen.queryByTestId('fianza-tercero-t1')).toBeNull();
  fireEvent.changeText(filtro(), '');
  expect(screen.queryByTestId('fianza-terceros-sin-resultado')).toBeNull();
  expect(screen.getByTestId('fianza-tercero-t1')).toBeTruthy();
});

test('FIA-BUSC-4: el tercero elegido sigue visible y seleccionado aunque el filtro ya no lo coincida', async () => {
  await abrirR();
  fireEvent.press(screen.getByTestId('fianza-tercero-t1'));
  fireEvent.changeText(filtro(), 'marta');
  expect(screen.getByTestId('fianza-tercero-t1').props.accessibilityState.selected).toBe(true);
  expect(screen.getByTestId('fianza-tercero-t3').props.accessibilityState.selected).toBe(false);
});

test('FIA-BUSC-5: el organismo del deposito tiene su buscador y solo busca entre organismos', async () => {
  const r = { entidad_id: 'r', row_version: 1, estado: 'ACTIVA', motivo: null, estado_fisico: 'ACTIVA' as const, motivo_cierre: null,
    fecha_cierre: null, importe: '600.00', saldo: '600.00', fecha: '2026-09-01', moneda: 'EUR',
    contraparte: { tercero_id: 't1', nombre: 'Luis Acreedor' }, cuenta: { cuenta_id: 'cta', nombre: 'Cuenta solo mía' } };
  await montar(ficha({ par: 'FIANZA_SIN_DEPOSITO', fianza: r, acciones: { registrar: { permitida: false, motivo: 'FIANZA_YA_EXISTE' },
    depositar: { permitida: true, motivo: null }, recuperar: { permitida: false, motivo: 'DEPOSITO_INEXISTENTE' } } }));
  fireEvent.press(screen.getByTestId('fianza-mas-opciones'));
  fireEvent.press(screen.getByTestId('fianza-depositar'));
  await esperar();
  fireEvent.changeText(filtro(), 'vivienda');
  expect(screen.getByTestId('fianza-tercero-o2')).toBeTruthy();
  expect(screen.queryByTestId('fianza-tercero-o1')).toBeNull();
  fireEvent.changeText(filtro(), 'luis');                           // una persona no se ofrece como organismo
  expect(screen.getByTestId('fianza-terceros-sin-resultado')).toBeTruthy();
});

test('FIA-BUSC-6: el formulario de recuperar el deposito no tiene buscador (no hay tercero)', async () => {
  const d = { entidad_id: 'd', row_version: 1, estado: 'ACTIVA', motivo: null, estado_fisico: 'ACTIVA' as const, motivo_cierre: null,
    fecha_cierre: null, importe: '600.00', saldo: '400.00', fecha: '2026-09-01', moneda: 'EUR',
    contraparte: { tercero_id: 'o1', nombre: 'IVIMA' }, cuenta: { cuenta_id: 'cta', nombre: 'Cuenta solo mía' }, recuperaciones: [] };
  await montar(ficha({ par: 'DEPOSITO_VIVO', deposito: d as never, acciones: { registrar: { permitida: false, motivo: 'FIANZA_YA_EXISTE' },
    depositar: { permitida: false, motivo: 'DEPOSITO_YA_EXISTE' }, recuperar: { permitida: true, motivo: null } } }));
  fireEvent.press(screen.getByTestId('fianza-recuperar'));
  await esperar();
  expect(screen.queryByTestId('fianza-tercero-filtro')).toBeNull();
});

test('FIA-BUSC-7: al cerrar y reabrir el formulario el filtro vuelve vacio', async () => {
  await abrirR();
  fireEvent.changeText(filtro(), 'marta');
  fireEvent.press(screen.getByTestId('fianza-cancelar'));
  fireEvent.press(screen.getByTestId('fianza-registrar'));
  await esperar();
  expect(filtro().props.value).toBe('');
  expect(screen.getByTestId('fianza-tercero-t1')).toBeTruthy();
});
