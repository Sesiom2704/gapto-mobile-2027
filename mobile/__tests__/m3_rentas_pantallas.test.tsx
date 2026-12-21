// ============================================================
// GAPTO MOBILE 2027
// Fichero: m3_rentas_pantallas.test.tsx
// Ruta: mobile/__tests__/m3_rentas_pantallas.test.tsx
// Descripción: F06-04a M3 · pantallas de rentas (contrato v0.4 §5, §9.1, §9.3, §9.5, §9.7, §9.8; lámina REN v0.23 con enmiendas). Frontera del cliente con el flag (sonda 404 o 200): sin rentas no hay navegación, CTA ni gesto (la ficha sigue con TEXTO_RENTA_REGISTRADA y C3b); con rentas, A9 («Lleva … · desde el inicio», «Prorrogar» siempre visible), tareas en Pendientes que solo navegan, fila de renta sin swipe genérico ni «No hubo», gesto B1 que abre B3b sin POST cuando la previsión no vence, el cobro directo (fila 7) por la cola con «Deshacer» y cero POST en el plazo. B3b/B5: cero POST al abrir; resultado desconocido «Comprobando el cobro…» con el formulario bloqueado y el MISMO payload al comprobar; resultado con «Le debes a Simón» sacado de las obligaciones (no de `modo`); B10 solo con CANCELADA_POR_TERMINACION; B4b con los dos repartos. B8/B9 con «Falta: el motivo». A10/A10b/A10c: fecha futura atenuada, estimación etiquetada, hoja con ✕ y sin «Cancelar», W6 confirmada con el motivo propuesto y el resultado del servidor. A12: W5 con el último día del mes.
// Versión: 0.1.0 (F06-04a M3 (mandato 0e9c3045…, contrato v0.4 cc3e8185…))
// ============================================================

import './tiempos_rn';
import AsyncStorage from '@react-native-async-storage/async-storage';
import { act, fireEvent, render, screen } from '@testing-library/react-native';
import React from 'react';
import { SafeAreaProvider } from 'react-native-safe-area-context';

import type { ClienteApi, FilaPrevision } from '../src/api/cliente';
import type { ClienteContratos, ContratoDetalle } from '../src/api/contratos';
import type { ClienteRentas } from '../src/api/rentas';
import { ContratoDetalleScreen } from '../src/screens/ContratosScreen';
import { PendientesScreen } from '../src/screens/PendientesScreen';
import { RentasFlujo, type DestinoRenta } from '../src/screens/RentasScreens';
import { PLAZO_DESHACER_MS } from '../src/state/colaAccionRapida';
import { asociarRentas } from '../src/state/rentasApp';
import { ProveedorTema } from '../src/theme/tema';
import { TEXTO_RENTA_REGISTRADA } from '../src/domain/contratos';

import { clienteCategoriasStub } from './fixtures_categorias';
import { admision, CONTRATO, CUENTA, HOY, prevision, PREV, renta } from './m3_rentas_fixtures';

jest.mock('expo-font', () => ({ ...jest.requireActual('expo-font'), isLoaded: () => true }));
jest.mock('expo-haptics', () => ({
  impactAsync: jest.fn(() => Promise.resolve()),
  ImpactFeedbackStyle: { Light: 'light', Medium: 'medium', Heavy: 'heavy' },
}));

const AHORA = () => new Date(2026, 11, 7, 10, 0, 0);
let n = 0;
const nuevoId = () => `00000000-0000-4000-8000-${String(++n).padStart(12, '0')}`;
const ok = (datos: unknown) => ({ tipo: 'OK', datos }) as any;
const INDET = { tipo: 'INDETERMINADO', mensaje: '' } as any;
const asentar = async () => {
  for (let i = 0; i < 12; i++) await act(async () => undefined);
};
const pulsar = async (id: string) => {
  fireEvent.press(screen.getByTestId(id));
  await asentar();
};
const accion = (testID: string, nombre: string) => fireEvent(screen.getByTestId(testID), 'accessibilityAction', { nativeEvent: { actionName: nombre } });

function contrato(o: Partial<ContratoDetalle> & Record<string, unknown> = {}): ContratoDetalle & Record<string, unknown> {
  return {
    contrato_id: CONTRATO, row_version: 2, nombre: 'ALLE', propiedad_id: 'prop', propiedad_nombre: 'Allende 3', tipo: 'VIVIENDA_COMPLETA', habitacion: null,
    estado_documental: 'FORMALIZADO', situacion: 'VIGENTE', fecha_inicio: '2024-09-01', fecha_fin_prevista: '2027-08-31', fecha_fin_real: null,
    fin_previsto_vencido: false, notas: null, renta_registrada: true, personas: [], clausula: null, servicios: [],
    terminable: { terminable: false, motivo: 'RENTA_PENDIENTE_DE_F06_04' }, ...o,
  } as ContratoDetalle & Record<string, unknown>;
}

function rentasFalsas(o: Partial<Record<keyof ClienteRentas, jest.Mock>> = {}, sonda = true) {
  return {
    sonda: jest.fn(async () => sonda),
    renta: jest.fn(async () => ok(renta())),
    admisionCobro: jest.fn(async () => ok(admision())),
    tareas: jest.fn(async () => ok({ dia_funcional: HOY, tareas: [] })),
    repartoCuenta: jest.fn(async () => INDET),
    altaRenta: jest.fn(async () => INDET),
    cobrar: jest.fn(async () => INDET),
    perdonar: jest.fn(async () => INDET),
    prorrogar: jest.fn(async () => INDET),
    terminar: jest.fn(async () => INDET),
    ...o,
  } as unknown as ClienteRentas & Record<keyof ClienteRentas, jest.Mock>;
}
const contratosFalsos = (ct = contrato()) => ({ contrato: jest.fn(async () => ok({ contrato: ct })) }) as unknown as ClienteContratos;

function filaRenta(o: Partial<FilaPrevision> = {}): FilaPrevision {
  return {
    id: PREV, row_version: 3, estado: 'ABIERTA', tipo: 'INGRESO', naturaleza: null, concepto: 'Renta ALLE · diciembre', tercero: null, categoria: null,
    fecha_desde: '2026-12-01', fecha_hasta: '2026-12-01', moneda: 'EUR', importe_esperado: '561.00', cubierto: '0.00', queda: '561.00', desviacion: null,
    con_realidad: false, pagos: 0, vencida: true, cuenta_salida: null, cuenta_entrada: { id: CUENTA, nombre: 'Sabadell' }, origen: 'REGLA', presupuestable: true,
    codigo: 'PREVISION_DE_RENTA', contrato_id: CONTRATO, ...o,
  };
}
function clientePendientes(filas: FilaPrevision[]) {
  return {
    ...clienteCategoriasStub(),
    yo: jest.fn(async () => ok({ nombre: 'Moisés' })),
    pendientesPrevisiones: jest.fn(async () => ok({ hoy: HOY, n: filas.length, por_pagar: { importe: '0.00', n: 0, desconocidos: 0 },
      por_cobrar: { importe: '561.00', n: 1, desconocidos: 0 }, secciones: { vencidas: filas, con_pago_parcial: [], sin_fecha: [] } })),
    cuentasPago: jest.fn(async () => ok({ cuentas: [] })),
    cuentasElegibles: jest.fn(async (op: string) => ok({ operacion: op, cuentas: [{ cuenta_id: CUENTA, nombre: 'Sabadell', moneda: 'EUR' }] })),
    registrarIngresoCobrado: jest.fn(async () => INDET),
    omitirPrevision: jest.fn(async () => INDET),
  } as unknown as ClienteApi;
}

const Marco = ({ children }: { children: React.ReactNode }) => (
  <SafeAreaProvider initialMetrics={{ frame: { x: 0, y: 0, width: 393, height: 852 }, insets: { top: 0, left: 0, right: 0, bottom: 0 } }}>
    <ProveedorTema>{children}</ProveedorTema>
  </SafeAreaProvider>
);

beforeEach(async () => {
  n = 0;
  await AsyncStorage.clear();
});

// ---------------------------------------------------------------- §9.7 · frontera del cliente
describe('flag apagado (sonda 404): nada de rentas en el cliente', () => {
  test('ficha del contrato sin cambios: TEXTO_RENTA_REGISTRADA, C3b y sin bloque de renta', async () => {
    const rentas = rentasFalsas({}, false);
    render(<Marco><ContratoDetalleScreen contratos={contratosFalsos()} contratoId={CONTRATO} nuevoId={nuevoId} ahora={AHORA} onAtras={jest.fn()} rentas={rentas} onRentas={jest.fn()} /></Marco>);
    await asentar();
    expect(screen.getByTestId('contrato-renta-registrada').props.children).toBe(TEXTO_RENTA_REGISTRADA);
    await pulsar('contrato-mas'); // 17bl: C3b vive en «Más» del pie
    expect(screen.getByTestId('contrato-terminacion-bloqueada')).toBeTruthy();
    await pulsar('contrato-pestana-CONDICIONES');
    expect(screen.queryByTestId('renta-bloque')).toBeNull();
    expect(rentas.renta).not.toHaveBeenCalled();
  });
  test('Pendientes: sin tareas, sin gesto en la fila de renta; tocarla va al detalle genérico de siempre', async () => {
    const c = clientePendientes([filaRenta()]);
    const rentas = rentasFalsas({}, false);
    asociarRentas(c, { rentas, contratos: contratosFalsos() });
    const onDetalle = jest.fn();
    render(<Marco><PendientesScreen cliente={c} nuevoId={nuevoId} ahora={AHORA} refresco={0} onAtras={jest.fn()} onDetalle={onDetalle} onFormularioCompleto={jest.fn()} onCambios={jest.fn()} /></Marco>);
    await asentar();
    expect(screen.queryByTestId('pendientes-tareas')).toBeNull();
    expect(screen.getByTestId(`pendiente-${PREV}`).props.accessibilityActions).toBeUndefined();
    await pulsar(`pendiente-${PREV}`);
    expect(onDetalle).toHaveBeenCalled();
    expect(rentas.tareas).not.toHaveBeenCalled();
    expect(rentas.admisionCobro).not.toHaveBeenCalled();
  });
});

describe('flag encendido', () => {
  test('A9: «Lleva … · desde el inicio», fin actual y «Prorrogar» siempre visible; sin C3b', async () => {
    const rentas = rentasFalsas();
    const onRentas = jest.fn();
    const ct = contrato({ duracion: { modo: 'LLEVA', desde: '2024-09-01', hasta: HOY, anios: 2, meses: 3, dias: 6 }, fin_actual: '2027-08-31' });
    render(<Marco><ContratoDetalleScreen contratos={contratosFalsos(ct)} contratoId={CONTRATO} nuevoId={nuevoId} ahora={AHORA} onAtras={jest.fn()} rentas={rentas} onRentas={onRentas} /></Marco>);
    await asentar();
    expect(screen.queryByTestId('contrato-renta-registrada')).toBeNull();
    expect(screen.queryByTestId('contrato-pie')).toBeNull(); // con la renta registrada manda su bloque: el pie no ofrece nada
    await pulsar('contrato-pestana-CONDICIONES');
    expect(screen.getByTestId('renta-bloque')).toBeTruthy();
    expect(screen.getByText('2 años y 3 meses · desde el inicio')).toBeTruthy();
    expect(screen.queryByTestId('contrato-terminacion-bloqueada')).toBeNull();
    await pulsar('renta-prorrogar');
    expect(onRentas).toHaveBeenCalledWith({ t: 'A12' });
    await pulsar('renta-terminar');
    expect(onRentas).toHaveBeenCalledWith({ t: 'A10' });
  });

  test('Pendientes: tareas que solo navegan; la renta sin «No hubo"; no vencida → B3b sin POST', async () => {
    const fila = filaRenta({ vencida: false, fecha_desde: '2027-01-01', fecha_hasta: '2027-01-01' });
    const c = clientePendientes([fila]);
    const rentas = rentasFalsas({
      admisionCobro: jest.fn(async () => ok(admision({ fecha_esperada: '2027-01-01', admisible: false, motivo: 'NO_VENCIDA' }))),
      tareas: jest.fn(async () => ok({ dia_funcional: HOY, tareas: [{ clave: 'k1', tipo: 'FIN_CONTRATO', contrato_id: CONTRATO, contrato_nombre: 'FUEN Hab. 1', propiedad_nombre: 'F', fecha_fin_prevista: '2027-01-31', aviso: '2026-12-01', dias_restantes: 55 }] })),
      renta: jest.fn(async () => ok(renta([prevision({ fecha_esperada: '2027-01-01', clave_mes: '2027-01', vencida: false })]))),
    });
    asociarRentas(c, { rentas, contratos: contratosFalsos() });
    render(<Marco><PendientesScreen cliente={c} nuevoId={nuevoId} ahora={AHORA} refresco={0} onAtras={jest.fn()} onDetalle={jest.fn()} onFormularioCompleto={jest.fn()} onCambios={jest.fn()} /></Marco>);
    await asentar();
    expect(screen.getByTestId('pendientes-tareas')).toBeTruthy();
    expect(screen.getByText('Termina el contrato · FUEN Hab. 1')).toBeTruthy();
    expect(screen.getByTestId(`pendiente-${PREV}`).props.accessibilityActions).toEqual([{ name: 'activate' }, { name: 'izquierda', label: 'Cobrado' }]);
    accion(`pendiente-${PREV}`, 'izquierda');
    await asentar();
    expect(screen.getByTestId('renta-cobro')).toBeTruthy();
    expect(screen.getByTestId('renta-cobro-anticipo')).toBeTruthy();
    expect(rentas.cobrar).not.toHaveBeenCalled();
    expect(c.registrarIngresoCobrado).not.toHaveBeenCalled();
    expect(c.omitirPrevision).not.toHaveBeenCalled();
  });

  test('Pendientes: fila 7 → cola COBRO_RENTA; cero POST en los 5 s y el POST sale al vencer con el payload congelado', async () => {
    jest.useFakeTimers();
    try {
      const c = clientePendientes([filaRenta()]);
      const rentas = rentasFalsas({ cobrar: jest.fn(async (pl: any) => ok({ hecho_id: pl.intencion_id, prevision_id: PREV, modo: 'W3', idempotente: false, atribuciones: [{ actor_id: 'yo', importe: '561.00' }], obligaciones: [] })) });
      asociarRentas(c, { rentas, contratos: contratosFalsos() });
      render(<Marco><PendientesScreen cliente={c} nuevoId={nuevoId} ahora={AHORA} refresco={0} onAtras={jest.fn()} onDetalle={jest.fn()} onFormularioCompleto={jest.fn()} onCambios={jest.fn()} /></Marco>);
      await asentar();
      accion(`pendiente-${PREV}`, 'izquierda');
      await asentar();
      expect(screen.queryByTestId('renta-cobro')).toBeNull();
      await act(async () => {
        jest.advanceTimersByTime(PLAZO_DESHACER_MS - 100);
      });
      await asentar();
      expect(rentas.cobrar).not.toHaveBeenCalled();
      await act(async () => {
        jest.advanceTimersByTime(200);
      });
      await asentar();
      expect(rentas.cobrar).toHaveBeenCalledTimes(1);
      expect(rentas.cobrar.mock.calls[0][0]).toMatchObject({ contrato_id: CONTRATO, prevision_id: PREV, prevision_row_version: 3, cuenta_id: CUENTA, fecha_cobro: HOY, importe: '561.00', obligaciones: [] });
    } finally {
      jest.useRealTimers();
    }
  });
});

// ---------------------------------------------------------------- B3b / B5 · registrar cobro
function flujo(inicial: DestinoRenta, rentas = rentasFalsas(), cliente: ClienteApi = clientePendientes([]), onPendienteCon = jest.fn(), ct = contrato()) {
  render(<Marco><RentasFlujo cliente={cliente} rentas={rentas} contratos={contratosFalsos(ct)} contratoId={CONTRATO} inicial={inicial} nuevoId={nuevoId} ahora={AHORA}
    etiquetaOrigen="Pendientes" onSalir={jest.fn()} onPendienteCon={onPendienteCon} /></Marco>);
}

describe('B3b · registrar cobro', () => {
  test('abrir el formulario no hace POST; desconocido → «Comprobando el cobro…», bloqueado y el MISMO payload al comprobar', async () => {
    const respuestas = [INDET, ok({ hecho_id: 'h', prevision_id: PREV, modo: 'W2', idempotente: true,
      atribuciones: [{ actor_id: 'yo', importe: '280.50' }, { actor_id: 'sim', importe: '280.50' }], obligaciones: [{ actor_id: 'sim', importe: '280.50' }],
      actores: [{ actor_id: 'yo', propio: true, tercero_id: null, nombre: 'Tú' }, { actor_id: 'sim', propio: false, tercero_id: 't-sim', nombre: 'Simón' }] })];
    const rentas = rentasFalsas({ cobrar: jest.fn(async () => respuestas.shift()) });
    const onPendienteCon = jest.fn();
    flujo({ t: 'COBRO', previsionId: PREV, decision: null }, rentas, clientePendientes([]), onPendienteCon);
    await asentar();
    expect(screen.getByTestId('renta-cobro')).toBeTruthy();
    expect(rentas.cobrar).not.toHaveBeenCalled();
    await pulsar('renta-cobro-registrar');
    expect(screen.getByTestId('renta-cobro-comprobando')).toBeTruthy();
    expect(screen.queryByText(/No se ha registrado/)).toBeNull();
    expect(screen.queryByTestId('renta-cobro-importe')).toBeNull(); // bloqueado
    await pulsar('renta-cobro-comprobar');
    expect(rentas.cobrar).toHaveBeenCalledTimes(2);
    expect(rentas.cobrar.mock.calls[1][0]).toEqual(rentas.cobrar.mock.calls[0][0]);
    expect(screen.getByTestId('renta-cobro-hecho')).toBeTruthy();
    expect(screen.getByText('Le debes a Simón')).toBeTruthy();
    await pulsar('renta-hecho-debes-0');
    expect(onPendienteCon).toHaveBeenCalledWith({ terceroId: 't-sim', nombre: 'Simón' });
  });

  test('VERSION_DESFASADA + relectura con CANCELADA_POR_TERMINACION → B10; sin reenvío', async () => {
    const leidas = [renta(), renta([prevision({ estado: 'CANCELADA', rama_cierre: 'CANCELADA_POR_TERMINACION', acciones: [] })])];
    const rentas = rentasFalsas({
      renta: jest.fn(async () => ok(leidas.length > 1 ? leidas.shift() : leidas[0])),
      cobrar: jest.fn(async () => ({ tipo: 'RECHAZADO', codigo: 'VERSION_DESFASADA', mensaje: 'Este registro ha cambiado mientras lo corregías. Tus cambios no se han aplicado.' })),
    });
    flujo({ t: 'COBRO', previsionId: PREV, decision: null }, rentas, clientePendientes([]), jest.fn(), contrato({ fecha_fin_real: '2027-05-31' }));
    await asentar();
    await pulsar('renta-cobro-registrar');
    expect(screen.getByTestId('renta-b10')).toBeTruthy();
    expect(screen.getByText(/El contrato de ALLE terminó el 31 may 2027/)).toBeTruthy();
    expect(rentas.cobrar).toHaveBeenCalledTimes(1);
    expect(screen.queryByText(/[Pp]erd/)).toBeNull();
  });

  test('VERSION_DESFASADA + relectura con CANCELADA_OTRA → «No se ha registrado este cobro» con el estado, nunca B10', async () => {
    const leidas = [renta(), renta([prevision({ estado: 'CANCELADA', rama_cierre: 'CANCELADA_OTRA', acciones: [] })])];
    const rentas = rentasFalsas({
      renta: jest.fn(async () => ok(leidas.length > 1 ? leidas.shift() : leidas[0])),
      cobrar: jest.fn(async () => ({ tipo: 'RECHAZADO', codigo: 'VERSION_DESFASADA', mensaje: 'x' })),
    });
    flujo({ t: 'COBRO', previsionId: PREV, decision: null }, rentas);
    await asentar();
    await pulsar('renta-cobro-registrar');
    expect(screen.getByTestId('renta-no-registrado')).toBeTruthy();
    expect(screen.queryByTestId('renta-b10')).toBeNull();
    expect(screen.getByText('Cancelado')).toBeTruthy();
  });

  test('B4b: REPARTO_PERIODO_DISTINTO muestra el literal, los dos repartos y «Falta: elegir otra cuenta»', async () => {
    const parte = (pc: string, propio: boolean, nombre: string) => ({ actor_id: nombre, porcentaje: pc, propio, tercero_id: null, nombre });
    const rentas = rentasFalsas({
      cobrar: jest.fn(async () => ({ tipo: 'RECHAZADO', codigo: 'REPARTO_PERIODO_DISTINTO', mensaje: 'El reparto de la vivienda en el mes de esta renta no es el de la cuenta. Cóbrala en una cuenta solo tuya. No se ha guardado nada.',
        detalle: { cuenta: { fecha: HOY, partes: [parte('60.0000', true, 'Tú'), parte('40.0000', false, 'Simón')] }, vivienda: { fecha: '2026-11-01', partes: [parte('50.0000', true, 'Tú'), parte('50.0000', false, 'Simón')] } } })),
    });
    flujo({ t: 'COBRO', previsionId: PREV, decision: null }, rentas);
    await asentar();
    await pulsar('renta-cobro-registrar');
    expect(screen.getByText(/^No se ha registrado\. El reparto de la vivienda/)).toBeTruthy();
    expect(screen.getByText('50 % tú · 50 % Simón')).toBeTruthy();
    expect(screen.getByText('60 % tú · 40 % Simón')).toBeTruthy();
    expect(screen.getByTestId('renta-cobro-falta').props.children).toBe('Falta: elegir otra cuenta');
  });

  test('fila 1 (L-REN-03 falló): B3b sin datos propuestos y con el aviso', async () => {
    const rentas = rentasFalsas();
    flujo({ t: 'COBRO', previsionId: PREV, decision: { fila: 1, accion: 'ABRIR_B3B', propuesta: null, aviso: 'No se ha podido comprobar el cobro' } }, rentas);
    await asentar();
    expect(screen.getByTestId('renta-cobro-aviso-lectura')).toBeTruthy();
    expect(screen.getByText('Elegir la cuenta ›')).toBeTruthy();
    expect(rentas.cobrar).not.toHaveBeenCalled();
  });
});

describe('B7/B8/B9', () => {
  test('sin cobros: «No se cobró este mes» (botón) y B9 con «Falta: el motivo»; W4 con el motivo', async () => {
    const rentas = rentasFalsas({ perdonar: jest.fn(async () => ok({ prevision_id: PREV, estado: 'OMITIDA', idempotente: false })) });
    flujo({ t: 'B7', previsionId: PREV }, rentas);
    await asentar();
    expect(screen.queryByTestId('renta-b7-perdonar')).toBeNull();
    await pulsar('renta-b7-no-cobrada');
    expect(screen.getByTestId('renta-w4-falta-motivo').props.children).toBe('Falta: el motivo');
    expect(screen.getByTestId('renta-w4-enviar').props.accessibilityState.disabled).toBe(true);
    fireEvent.changeText(screen.getByTestId('renta-w4-motivo'), 'Se fue antes');
    await pulsar('renta-w4-enviar');
    expect(rentas.perdonar).toHaveBeenCalledWith(expect.objectContaining({ prevision_id: PREV, prevision_row_version: 3, motivo: 'Se fue antes', contrato_id: CONTRATO }));
  });
  test('con cobro parcial: «Perdonar lo que falta» y nunca «No se cobró»', async () => {
    const rentas = rentasFalsas({ renta: jest.fn(async () => ok(renta([prevision({ cubierto: '561.00', queda: '13.00', importe_esperado: '574.00', acciones: ['COBRAR', 'PERDONAR'] })]))) });
    flujo({ t: 'B7', previsionId: PREV }, rentas);
    await asentar();
    expect(screen.getByTestId('renta-b7-perdonar')).toBeTruthy();
    expect(screen.queryByTestId('renta-b7-no-cobrada')).toBeNull();
  });
});

describe('A10 · terminar', () => {
  test('fecha futura atenuada; estimación etiquetada; hoja ✕ sin «Cancelar»; W6 confirmada y resultado del servidor', async () => {
    const r = renta([prevision({ id: 'ene', clave_mes: '2027-01', fecha_esperada: '2027-01-01' }), prevision({ id: 'feb', clave_mes: '2027-02', fecha_esperada: '2027-02-01' })]);
    const rentas = rentasFalsas({
      renta: jest.fn(async () => ok(r)),
      terminar: jest.fn(async () => ok({ contrato_id: CONTRATO, regla_id: 'r', fecha_fin_real: '2026-11-30', canceladas: ['ene', 'feb', 'dic'], idempotente: false, modificadas: [] })),
    });
    flujo({ t: 'A10' }, rentas);
    await asentar();
    // Propuesta: último día del mes anterior (30 nov 2026), con la estimación separada.
    expect(screen.getByTestId('renta-a10-podrian').props.children).toBe('Podrían dejar de preverse: 2 meses');
    expect(screen.getByText('ESTIMACIÓN')).toBeTruthy();
    fireEvent.changeText(screen.getByTestId('renta-a10-fecha'), '31/12/2026');
    await asentar();
    expect(screen.getByTestId('renta-a10-falta').props.children).toBe('Falta: un último día de hoy o anterior');
    expect(screen.getByTestId('renta-a10-terminar').props.accessibilityState.disabled).toBe(true);
    fireEvent.changeText(screen.getByTestId('renta-a10-fecha'), '30/11/2026');
    await asentar();
    await pulsar('renta-a10-terminar');
    expect(screen.getByTestId('renta-a10c')).toBeTruthy();
    expect(screen.getByTestId('renta-a10c-cerrar')).toBeTruthy();
    expect(screen.queryByText('Cancelar')).toBeNull();
    expect(rentas.terminar).not.toHaveBeenCalled();
    await pulsar('renta-a10c-si');
    expect(rentas.terminar).toHaveBeenCalledWith(expect.objectContaining({ contrato_id: CONTRATO, fecha_fin_real: '2026-11-30', motivo: 'Fin de contrato', confirmada: true }));
    expect(screen.getByTestId('renta-a10-resultado')).toBeTruthy();
    expect(screen.getByText('Cobros previstos quitados: 3')).toBeTruthy(); // lo que dice el servidor, no la estimación (2)
  });
});

describe('A12 · prorrogar', () => {
  test('W5 siempre con el último día del mes y el motivo propuesto', async () => {
    const rentas = rentasFalsas({ prorrogar: jest.fn(async () => ok({ contrato_id: CONTRATO, regla_id: 'r', fecha_fin_prevista: '2028-06-30', nuevas: ['a'], idempotente: false })) });
    flujo({ t: 'A12' }, rentas, clientePendientes([]), jest.fn(), contrato({ fecha_fin_prevista: '2027-06-15', fin_actual: '2027-06-15' }));
    await asentar();
    await pulsar('renta-a12-prorrogar');
    expect(rentas.prorrogar).toHaveBeenCalledWith(expect.objectContaining({ nueva_fecha_fin: '2028-06-30', motivo: 'Prórroga anual' }));
    expect(screen.getByText('Cobros previstos creados: 1')).toBeTruthy();
  });
});
