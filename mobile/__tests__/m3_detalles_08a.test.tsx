// ============================================================
// GAPTO MOBILE 2027
// Fichero: m3_detalles_08a.test.tsx
// Ruta: mobile/__tests__/m3_detalles_08a.test.tsx
// Descripción: F06-04a M3 · los 5 detalles de diseño de la prueba en el iPhone (decisión 08a, N3; sin impacto en los datos), con el estilo efectivo de cada elemento (StyleSheet.flatten): (1) «Parte de Simón» con el mismo espacio que las demás líneas del detalle; (2) «Terminar contrato» de A9 centrado; (3) sangrías de PERSONAS (espacio.m) en CONDICIONES y en RENTA; (4) «No se cobró este mes» centrado y en rojo; (5) el aviso «Sin importes» con la sangría de las filas. Controles: sin `sangria` ni `centrado`, FilaInfo y BotonTexto quedan como antes.
// Versión: 0.1.0 (F06-04a M3 · rebase sobre integ-m2-h4-pc (reanudación 0808, mandato 7fea013a…; decisión 08a, N3))
// ============================================================

import './tiempos_rn';
import AsyncStorage from '@react-native-async-storage/async-storage';
import { act, fireEvent, render, screen } from '@testing-library/react-native';
import React from 'react';
import { StyleSheet } from 'react-native';
import { SafeAreaProvider } from 'react-native-safe-area-context';

import type { ClienteApi, DetalleActividad, FilaActividad } from '../src/api/cliente';
import type { ClienteContratos, ContratoDetalle } from '../src/api/contratos';
import type { ClienteRentas } from '../src/api/rentas';
import { BotonTexto } from '../src/components/Basicos';
import { FilaInfo } from '../src/components/OpcionesContrato';
import { ActividadScreen } from '../src/screens/ActividadScreen';
import { ContratoDetalleScreen, ContratosListaScreen } from '../src/screens/ContratosScreen';
import { RentasFlujo } from '../src/screens/RentasScreens';
import { ProveedorTema } from '../src/theme/tema';
import { colores, espacio } from '../src/theme/tokens';

import { clienteContratos, vista } from './contratos_fixtures';
import { clienteCategoriasStub } from './fixtures_categorias';
import { admision, CONTRATO, CUENTA, HOY, prevision, PREV, renta } from './m3_rentas_fixtures';

jest.mock('expo-font', () => ({ ...jest.requireActual('expo-font'), isLoaded: () => true }));
jest.mock('expo-haptics', () => ({ impactAsync: jest.fn(() => Promise.resolve()), ImpactFeedbackStyle: { Light: 'light', Medium: 'medium', Heavy: 'heavy' } }));

const AHORA = () => new Date(2026, 11, 7, 10, 0, 0);
let n = 0;
const nuevoId = () => `00000000-0000-4000-8000-${String(++n).padStart(12, '0')}`;
const ok = (datos: unknown) => ({ tipo: 'OK', datos }) as any;
const INDET = { tipo: 'INDETERMINADO', mensaje: '' } as any;
const asentar = async () => {
  for (let i = 0; i < 12; i++) await act(async () => undefined);
};
const plano = (id: string) => StyleSheet.flatten(screen.getByTestId(id).props.style) as Record<string, unknown>;
const Marco = ({ children }: { children: React.ReactNode }) => (
  <SafeAreaProvider initialMetrics={{ frame: { x: 0, y: 0, width: 393, height: 852 }, insets: { top: 0, left: 0, right: 0, bottom: 0 } }}>
    <ProveedorTema>{children}</ProveedorTema>
  </SafeAreaProvider>
);

function rentasFalsas(o: Partial<Record<keyof ClienteRentas, jest.Mock>> = {}) {
  return {
    sonda: jest.fn(async () => true), renta: jest.fn(async () => ok(renta())), admisionCobro: jest.fn(async () => ok(admision())),
    tareas: jest.fn(async () => ok({ dia_funcional: HOY, tareas: [] })), repartoCuenta: jest.fn(async () => INDET), altaRenta: jest.fn(async () => INDET),
    cobrar: jest.fn(async () => INDET), perdonar: jest.fn(async () => INDET), prorrogar: jest.fn(async () => INDET), terminar: jest.fn(async () => INDET), ...o,
  } as unknown as ClienteRentas;
}
function contrato(o: Record<string, unknown> = {}): ContratoDetalle & Record<string, unknown> {
  return {
    contrato_id: CONTRATO, row_version: 2, nombre: 'ALLE', propiedad_id: 'prop', propiedad_nombre: 'Allende 3', tipo: 'VIVIENDA_COMPLETA', habitacion: null,
    estado_documental: 'FORMALIZADO', situacion: 'VIGENTE', fecha_inicio: '2024-09-01', fecha_fin_prevista: '2027-08-31', fecha_fin_real: null,
    fin_previsto_vencido: false, notas: null, renta_registrada: true, personas: [],
    clausula: { version_id: 'cv1', tipo: 'IPC', indice_referencia: null, periodicidad_meses: 12, fecha_primera_revision: '2025-09-01', porcentaje_fijo: null, vigente_desde: '2024-09-01', vigente_hasta: null }, servicios: [],
    terminable: { terminable: false, motivo: 'RENTA_PENDIENTE_DE_F06_04' },
    duracion: { modo: 'LLEVA', desde: '2024-09-01', hasta: HOY, anios: 2, meses: 3, dias: 6 }, fin_actual: '2027-08-31', ...o,
  } as unknown as ContratoDetalle & Record<string, unknown>;
}
const contratosFalsos = (ct: ContratoDetalle) => ({ contrato: jest.fn(async () => ok({ contrato: ct })) }) as unknown as ClienteContratos;

beforeEach(async () => {
  n = 0;
  await AsyncStorage.clear();
});

describe('controles: sin las opciones nuevas, nada cambia', () => {
  test('FilaInfo sin `sangria` no lleva padding horizontal; con ella, espacio.m', () => {
    render(<Marco><FilaInfo testID="a" etiqueta="A" valor="1" /><FilaInfo testID="b" etiqueta="B" valor="2" sangria /></Marco>);
    expect(plano('a').paddingHorizontal).toBeUndefined();
    expect(plano('b').paddingHorizontal).toBe(espacio.m);
  });
  test('BotonTexto sin `centrado` no centra; con él, alignItems center', () => {
    render(<Marco><BotonTexto testID="a" titulo="A" onPress={jest.fn()} /><BotonTexto testID="b" titulo="B" centrado onPress={jest.fn()} /></Marco>);
    expect(plano('a').alignItems).toBeUndefined();
    expect(plano('b').alignItems).toBe('center');
  });
});

describe('ficha del contrato con rentas (08a 2 y 3)', () => {
  test('CONDICIONES y RENTA con la sangría de PERSONAS; «Terminar contrato» centrado y crítico', async () => {
    render(<Marco><ContratoDetalleScreen contratos={contratosFalsos(contrato())} contratoId={CONTRATO} nuevoId={nuevoId} ahora={AHORA} onAtras={jest.fn()}
      rentas={rentasFalsas()} onRentas={jest.fn()} /></Marco>);
    await asentar();
    await act(async () => fireEvent.press(screen.getByTestId('contrato-pestana-CONDICIONES')));
    await asentar();
    for (const id of ['contrato-clausula', 'contrato-clausula-primera', 'renta-lleva', 'renta-fin-actual', 'renta-importe']) {
      expect([id, plano(id).paddingHorizontal]).toEqual([id, espacio.m]);
    }
    expect(plano('renta-terminar').alignItems).toBe('center');
    expect(StyleSheet.flatten(screen.getByText('Terminar contrato').props.style).color).toBe(colores.light.criticalText);
  });
});

describe('B7 · «No se cobró este mes» (08a 4)', () => {
  test('centrado y en rojo, como «Terminar contrato»', async () => {
    render(<Marco><RentasFlujo cliente={clienteCategoriasStub() as unknown as ClienteApi} rentas={rentasFalsas()} contratos={contratosFalsos(contrato())}
      contratoId={CONTRATO} inicial={{ t: 'B7', previsionId: PREV }} nuevoId={nuevoId} ahora={AHORA} etiquetaOrigen="Contrato" onSalir={jest.fn()} /></Marco>);
    await asentar();
    expect(plano('renta-b7-no-cobrada').alignItems).toBe('center');
    expect(StyleSheet.flatten(screen.getByText('No se cobró este mes').props.style).color).toBe(colores.light.criticalText);
  });
});

describe('Día a día · «Parte de Simón» (08a 1)', () => {
  const FILA = {
    id: 'h1', fecha_hecho: '2026-12-02', tipo: 'INGRESO', nota: 'Cobro de renta 2026-12', moneda: 'EUR', importe_total: '378.00', tercero: null,
    categoria: { id: 'alq', nombre: 'Alquileres', ruta: 'Alquileres', enabled: true }, varias: false, contexto: null,
    cuentas: [{ cuenta_id: CUENTA, nombre: 'Personal', rol: 'COBRO', enabled: true }], estado_reparto: 'COMPLETA', tu_parte: '189.00',
    pendiente: null, maestros_desactivados: [], devolucion_de: null, abono: null,
  } as unknown as FilaActividad;
  test('el bloque de partes se separa de «Nota» como las demás líneas (gap espacio.s del detalle)', async () => {
    const actores: DetalleActividad['actores'] = [{ actor_id: 'yo', propio: true, tercero_id: null, nombre: 'Tú' }, { actor_id: 'sim', propio: false, tercero_id: 't-sim', nombre: 'Simón' }];
    const c = {
      ...clienteCategoriasStub(),
      actividad: jest.fn(async () => ok({ filas: [FILA], siguiente: null, total: 1 })),
      detalleActividad: jest.fn(async () => ok({ ...FILA, presupuestable: true, magnitudes: [], devoluciones: null, actores })),
      repartoDeHecho: jest.fn(async () => INDET),
    } as unknown as ClienteApi;
    render(<Marco><ActividadScreen cliente={c} ahora={AHORA} nuevoId={nuevoId} onPendienteCon={jest.fn()} /></Marco>);
    fireEvent.press(await screen.findByTestId('fila-h1'));
    await screen.findByTestId('detalle-partes-renta');
    const entreLineas = plano('detalle-contenido').gap;
    expect(entreLineas).toBe(espacio.s);
    expect(plano('detalle-partes-renta').marginTop).toBe(entreLineas);
    expect(plano('detalle-partes-renta').gap).toBe(entreLineas);
  });
});

describe('lista de Contratos · aviso «Sin importes» (08a 5)', () => {
  test('con la misma sangría que el nombre de cada fila y que «Servicios de la propiedad» (FilaLista, espacio.m)', async () => {
    render(<Marco><ContratosListaScreen contratos={clienteContratos()} propiedad={vista()} onAtras={jest.fn()} onNuevo={jest.fn()} onAbrir={jest.fn()} onServicios={jest.fn()} /></Marco>);
    await screen.findByTestId('contratos-sin-importes');
    const fila = plano('contratos-servicios');
    expect(fila.paddingHorizontal).toBe(espacio.m);
    expect(plano('contratos-sin-importes').paddingHorizontal).toBe(fila.paddingHorizontal);
  });
});
