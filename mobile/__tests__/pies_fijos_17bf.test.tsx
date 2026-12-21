// ============================================================
// GAPTO MOBILE 2027
// Fichero: pies_fijos_17bf.test.tsx
// Ruta: mobile/__tests__/pies_fijos_17bf.test.tsx
// Descripción: Pie fijo «Guardar» / «Crear» en los formularios de una pantalla (decisión 17bf punto 2; lámina 17be v0.1, SHA-256 787816be…b13eb548) y ficha de cuenta con pestañas Datos · Podrá · Historial (17bf punto 3). Cubre: Plantillas («Guardar»), Nueva cuenta («Crear cuenta») y Editar cuenta con el botón en el pie fijo (mismos testID, mismas reglas y mismo payload que antes); «Falta: …» dentro del pie; cambios sin guardar conservados y señalados (punto ámbar y «Ir a Datos») al cambiar de pestaña, «¿Descartar cambios?» solo al salir; el pie con «Guardar» existe solo en Datos; el cambio de «Podrá» sube la row_version de la cuenta y el «Guardar» de Datos envía la vigente (PD-1: sin VERSION_DESFASADA); Historial se carga al abrir su pestaña. Sin servidor: dobles en memoria.
// Versión: 0.1.0 (F06 1221 PIES-FIJOS-17bf)
// ============================================================

import './tiempos_rn';
import { act, fireEvent, render, screen, waitFor } from '@testing-library/react-native';
import React from 'react';
import { SafeAreaProvider } from 'react-native-safe-area-context';

import type { ClienteApi, Respuesta } from '../src/api/cliente';
import type { ClienteCuentas, FichaCuenta, OpcionesAlta, PayloadEdicionCuenta } from '../src/api/cuentas';
import { PieFijo } from '../src/components/FichaPestanas';
import {
  mostrarNotaSinGuardarCuenta, mostrarPieGuardarCuenta, mostrarPuntoDatos, PESTANAS_CUENTA, versionVigente,
} from '../src/domain/fichaCuenta';
import { CuentasCapacidadesScreen } from '../src/screens/CuentasCapacidadesScreen';
import { EditarCuentaScreen } from '../src/screens/EditarCuentaScreen';
import { NuevaCuentaScreen } from '../src/screens/NuevaCuentaScreen';
import { PlantillasAjustesScreen } from '../src/screens/PlantillasAjustesScreen';
import { ProveedorTema } from '../src/theme/tema';

import { clienteCategoriasStub, nodo } from './fixtures_categorias';

jest.mock('expo-font', () => ({ ...jest.requireActual('expo-font'), isLoaded: () => true }));

const ok = <T,>(datos: T) => ({ tipo: 'OK', datos }) as Respuesta<T>;
const pulsar = async (id: string) => act(async () => fireEvent.press(screen.getByTestId(id)));
const AHORA = () => new Date(2026, 9, 20, 10, 0, 0);
const YO = 'a0000000-0000-4000-8000-000000000001';
const BANCO = 'b0000000-0000-4000-8000-000000000001';
const CUENTA = 'c0000000-0000-4000-8000-000000000001';
let n = 0;
const nuevoId = () => `i0000000-0000-4000-8000-${String(++n).padStart(12, '0')}`;
beforeEach(() => { n = 0; });

function envolver(nodoReact: React.ReactElement) {
  return render(
    <SafeAreaProvider initialMetrics={{ frame: { x: 0, y: 0, width: 393, height: 852 }, insets: { top: 59, left: 0, right: 0, bottom: 34 } }}>
      <ProveedorTema forzar="light">{nodoReact}</ProveedorTema>
    </SafeAreaProvider>,
  );
}

// ------------------------------------------------------------------ dominio y componente común
describe('dominio de la ficha de cuenta (17bf)', () => {
  test('tres pestañas Datos · Podrá · Historial; el pie con «Guardar» solo en Datos', () => {
    expect(PESTANAS_CUENTA.map((x) => x.etiqueta)).toEqual(['Datos', 'Podrá', 'Historial']);
    expect(mostrarPieGuardarCuenta('DATOS')).toBe(true);
    expect(mostrarPieGuardarCuenta('PODRA')).toBe(false);
    expect(mostrarPieGuardarCuenta('HISTORIAL')).toBe(false);
  });

  test('punto ámbar y nota «Ir a Datos» solo con cambios y fuera de Datos', () => {
    expect(mostrarPuntoDatos(true, 'PODRA')).toBe(true);
    expect(mostrarPuntoDatos(true, 'DATOS')).toBe(false);
    expect(mostrarPuntoDatos(false, 'HISTORIAL')).toBe(false);
    expect(mostrarNotaSinGuardarCuenta(true, 'HISTORIAL')).toBe(true);
    expect(mostrarNotaSinGuardarCuenta(true, 'DATOS')).toBe(false);
    expect(mostrarNotaSinGuardarCuenta(false, 'PODRA')).toBe(false);
  });

  test('versión vigente: la mayor entre la ficha y la devuelta tras «Podrá»; nunca retrocede', () => {
    expect(versionVigente(3, null)).toBe(3);
    expect(versionVigente(3, undefined)).toBe(3);
    expect(versionVigente(3, 4)).toBe(4);
    expect(versionVigente(5, 4)).toBe(5);
  });
});

describe('PieFijo con «Falta: …»', () => {
  test('el texto de lo que falta va dentro del pie con su testID, bajo el botón', () => {
    const onPress = jest.fn();
    envolver(<PieFijo testID="p-pie" testIDBoton="p-boton" titulo="Crear" deshabilitado textoFalta="Falta: nombre" testIDFalta="p-falta" onPress={onPress} />);
    expect(screen.getByTestId('p-pie')).toBeTruthy();
    expect(screen.getByTestId('p-boton').props.accessibilityState.disabled).toBe(true);
    expect(screen.getByTestId('p-falta').props.children).toBe('Falta: nombre');
  });
  test('sin texto de falta no hay línea', () => {
    envolver(<PieFijo testID="p-pie" testIDBoton="p-boton" titulo="Guardar" testIDFalta="p-falta" textoFalta={null} />);
    expect(screen.queryByTestId('p-falta')).toBeNull();
  });
});

// ------------------------------------------------------------------ Plantillas
const ARBOL = [nodo({ id: 'alim', nombre: 'Alimentación' }), nodo({ id: 'super', nombre: 'Supermercado', parent_id: 'alim' })];
function clientePlantillas() {
  const altas: unknown[] = [];
  const cliente = {
    ...clienteCategoriasStub(ARBOL),
    listarPlantillas: jest.fn(async () => ok({ plantillas: [], acciones: [] })),
    listarPreferencias: jest.fn(async () => ok({ tipos: { GASTO: 't-gasto', INGRESO: 't-ingreso' } })),
    listarTerceros: jest.fn(async () => ok({ terceros: [] })),
    listarContextos: jest.fn(async () => ok({ contextos: [] })),
    cuentasPago: jest.fn(async () => ok({ cuentas: [] })),
    cuentasElegibles: jest.fn(async () => ok({ cuentas: [] })),
    altaPlantilla: jest.fn(async (c: { id: string }) => {
      altas.push(c);
      return ok({ plantilla: { id: c.id, nombre: 'x', tipo_hecho_id: 't-gasto', categoria_id: null, tercero_id: null, entidad_id: null, cuenta_default_id: null,
        presupuestable_default: true, enabled: true, row_version: 1, tipo: 'GASTO', avisos: [] }, idempotente: false, modificadas: [c.id] });
    }),
    altaAccion: jest.fn(),
  } as unknown as ClienteApi;
  return { cliente, altas };
}

async function abrirFormPlantilla() {
  const c = clientePlantillas();
  envolver(<PlantillasAjustesScreen cliente={c.cliente} nuevoId={nuevoId} ahora={AHORA} onAtras={() => {}} onInmersiva={() => {}} />);
  await screen.findByTestId('ajplt-nueva');
  await pulsar('ajplt-nueva');
  await screen.findByTestId('ajplt-form');
  return c;
}

describe('Plantillas: pie fijo «Guardar» (17bf)', () => {
  test('el botón vive en el pie fijo con sus testID de siempre y «Falta: …» dentro del pie', async () => {
    await abrirFormPlantilla();
    expect(screen.getByTestId('ajplt-pie')).toBeTruthy();
    expect(screen.getByTestId('ajplt-guardar').props.accessibilityState.disabled).toBe(true);
    expect(screen.getByTestId('ajplt-falta').props.children).toBe('Falta: nombre y tipo');
  });

  test('mismas reglas y payload: al completar se guarda con el mismo contenido', async () => {
    const c = await abrirFormPlantilla();
    fireEvent.changeText(screen.getByTestId('ajplt-nombre'), 'Súper semanal');
    fireEvent.press(screen.getByTestId('ajplt-tipo-GASTO'));
    fireEvent.press(screen.getByTestId('ajplt-presu-true'));
    expect(screen.getByTestId('ajplt-guardar').props.accessibilityState.disabled).toBe(false);
    expect(screen.queryByTestId('ajplt-falta')).toBeNull();
    await pulsar('ajplt-guardar');
    expect(c.altas).toEqual([{ id: expect.any(String), nombre: 'Súper semanal', tipo_hecho_id: 't-gasto', categoria_id: null, tercero_id: null, entidad_id: null,
      cuenta_default_id: null, presupuestable_default: true }]);
  });

  test('«¿Descartar cambios?» solo al salir con cambios; sin cambios sale sin preguntar', async () => {
    await abrirFormPlantilla();
    await pulsar('ajplt-cancelar');
    expect(screen.queryByTestId('descartar-cambios')).toBeNull();
    expect(screen.getByTestId('pantalla-plantillas')).toBeTruthy();
    await pulsar('ajplt-nueva');
    fireEvent.changeText(screen.getByTestId('ajplt-nombre'), 'Algo');
    expect(screen.queryByTestId('descartar-cambios')).toBeNull(); // teclear no pregunta
    await pulsar('ajplt-cancelar');
    expect(screen.getByTestId('descartar-cambios')).toBeTruthy();
    await pulsar('descartar-cambios-seguir');
    expect(screen.getByTestId('ajplt-nombre').props.value).toBe('Algo'); // conservado
    await pulsar('ajplt-cancelar');
    await pulsar('descartar-cambios-descartar');
    expect(await screen.findByTestId('pantalla-plantillas')).toBeTruthy();
  });
});

// ------------------------------------------------------------------ Nueva cuenta
const OPCIONES: OpcionesAlta = {
  tipos: [
    { tipo: 'CORRIENTE', naturaleza: 'ACTIVO', computa_liquidez: true, computa_patrimonio: true, permite_negativo: false, banco: 'OBLIGATORIO',
      capacidades_propuestas: ['PAGAR_GASTO'] },
  ],
  bancos: [{ tercero_id: BANCO, nombre: 'Banco Sabadell' }],
  actores: [{ actor_id: YO, yo: true, nombre: 'Tú' }],
};

function ficha(o: Partial<FichaCuenta> = {}): FichaCuenta {
  return {
    cuenta_id: CUENTA, nombre: 'Gastos Generales', tipo: 'CORRIENTE', naturaleza: 'ACTIVO', moneda: 'EUR', saldo_apertura: null,
    fecha_apertura: null, computa_liquidez: true, computa_patrimonio: true, permite_negativo: false, estado: 'ACTIVA', row_version: 3,
    banco: { tercero_id: BANCO, nombre: 'Banco Sabadell' }, participaciones: [], capacidades: ['PAGAR_GASTO'], ...o,
  };
}

function fakeCuentas(editar?: (p: PayloadEdicionCuenta) => Respuesta<any>) {
  const altas: unknown[] = [];
  const ediciones: PayloadEdicionCuenta[] = [];
  const api: ClienteCuentas = {
    opcionesAlta: jest.fn(async () => ok(OPCIONES)),
    fichaCuenta: jest.fn(async () => ok(ficha())),
    altaCuenta: jest.fn(async (p) => { altas.push(p); return ok({ cuenta: ficha({ nombre: p.nombre }), idempotente: false }); }),
    editarCuenta: jest.fn(async (_id, p) => { ediciones.push(p); return editar ? editar(p) : ok({ cuenta: ficha({ nombre: p.nombre ?? 'x', row_version: p.row_version + 1 }), idempotente: false }); }),
  };
  return { api, altas, ediciones };
}

const TERCEROS = [{ id: BANCO, nombre: 'Banco Sabadell', naturaleza: 'EMPRESA', enabled: true, row_version: 1 }];
function capCuenta(rv = 3, recibe = false) {
  const registro = ['PAGAR_GASTO', 'RECIBIR_INGRESO', 'TRANSFERIR_SALIDA', 'TRANSFERIR_ENTRADA'];
  return {
    cuenta_id: CUENTA, nombre: 'Gastos Generales', estado: 'ACTIVA', row_version: rv, origen_v3: false, sin_configurar: false,
    capacidades: registro.map((k) => ({ codigo: k, etiqueta: k, efecto: 'x', permitida: k === 'PAGAR_GASTO' || (recibe && k === 'RECIBIR_INGRESO'), editable: true })),
    otras: ['COMPRA_TARJETA', 'DOMICILIAR'].map((k) => ({ codigo: k, etiqueta: k, efecto: 'x', permitida: false, editable: false })),
  };
}
function clienteCuentas() {
  const st = { rv: 3, recibe: false };
  const cliente = {
    listarTerceros: jest.fn(async () => ok({ terceros: TERCEROS })),
    buscarTerceros: jest.fn(async () => ok({ terceros: [] })),
    senalesTerceros: jest.fn(async () => ok({ terceros: [] })),
    listarCapacidades: jest.fn(async () => ok({ cuentas: [capCuenta(st.rv, st.recibe)], sin_configurar: 0 })),
    detalleCapacidades: jest.fn(async () => ok(capCuenta(st.rv, st.recibe))),
    cambiarCapacidad: jest.fn(async (_id: string, _k: string, _permitir: boolean, rv: number) => {
      if (rv !== st.rv) return { tipo: 'RECHAZADO', codigo: 'VERSION_DESFASADA', mensaje: 'x' } as Respuesta<never>;
      st.rv += 1; st.recibe = true; // un cambio de «Podrá» sube la row_version de la cuenta (PD-1)
      return ok({ cuenta: capCuenta(st.rv, st.recibe), idempotente: false });
    }),
    historialCapacidades: jest.fn(async () => ok({ entradas: [{ cuando: '2026-10-01T10:00:00Z', capacidad: 'PAGAR_GASTO', permitida: true, origen: 'ALTA' }] })),
    impactoCapacidad: jest.fn(async () => ok({ plantillas: [], preferencias: [] })),
  } as unknown as ClienteApi;
  return { cliente, st };
}
const contratos = () => ({ anadirRoles: jest.fn(async () => ok({})) }) as any;

async function abrirNueva() {
  const fc = fakeCuentas();
  const onCerrar = jest.fn();
  envolver(<NuevaCuentaScreen cuentas={fc.api} cliente={clienteCuentas().cliente} contratos={contratos()} nuevoId={nuevoId} ahora={AHORA} onCerrar={onCerrar} />);
  await screen.findByTestId('cuenta-nueva');
  return { ...fc, onCerrar };
}

describe('Nueva cuenta: pie fijo «Crear cuenta» (17bf)', () => {
  test('«Crear cuenta» en el pie fijo, deshabilitado con «Falta: …» dentro del pie', async () => {
    await abrirNueva();
    expect(screen.getByTestId('cuenta-nueva-pie')).toBeTruthy();
    expect(screen.getByTestId('cuenta-crear').props.accessibilityState.disabled).toBe(true);
    expect(screen.getByTestId('cuenta-nueva-faltas').props.children).toMatch(/^Falta:/);
  });

  test('sin cambios al abrir, «Cancelar» sale sin preguntar', async () => {
    const f = await abrirNueva();
    await pulsar('cuenta-nueva-cancelar');
    expect(f.onCerrar).toHaveBeenCalledWith(null);
    expect(screen.queryByTestId('descartar-cambios')).toBeNull();
  });

  test('con datos introducidos, «Cancelar» pregunta «¿Descartar cambios?» y «Seguir editando» conserva todo', async () => {
    const f = await abrirNueva();
    fireEvent.press(screen.getByTestId('cuenta-tipo-CORRIENTE'));
    fireEvent.changeText(screen.getByTestId('cuenta-nombre'), 'Casa');
    await pulsar('cuenta-nueva-cancelar');
    expect(f.onCerrar).not.toHaveBeenCalled();
    await waitFor(() => expect(screen.getByTestId('descartar-cambios')).toBeTruthy());
    await pulsar('descartar-cambios-seguir');
    expect(screen.getByTestId('cuenta-nombre').props.value).toBe('Casa');
  });

  test('al completar los datos el botón del pie se habilita, crea con la intención y el pie desaparece al mostrar «Hecho»', async () => {
    const f = await abrirNueva();
    fireEvent.press(screen.getByTestId('cuenta-tipo-CORRIENTE'));
    fireEvent.press(screen.getByTestId('cuenta-banco'));
    fireEvent.press(await screen.findByTestId(`tercero-${BANCO}`));
    fireEvent.changeText(screen.getByTestId('cuenta-nombre'), 'Casa');
    expect(screen.getByTestId('cuenta-crear').props.accessibilityState.disabled).toBe(false);
    expect(screen.queryByTestId('cuenta-nueva-faltas')).toBeNull();
    await pulsar('cuenta-crear');
    expect(f.altas).toHaveLength(1);
    expect(await screen.findByTestId('cuenta-nueva-hecho')).toBeTruthy();
    expect(screen.queryByTestId('cuenta-nueva-pie')).toBeNull();
  });
});

// ------------------------------------------------------------------ Editar cuenta (sola, sin pestañas)
async function abrirEditarSola(f = ficha(), fc = fakeCuentas()) {
  const onCerrar = jest.fn();
  envolver(<EditarCuentaScreen ficha={f} cuentas={fc.api} cliente={clienteCuentas().cliente} contratos={contratos()} nuevoId={nuevoId} onCerrar={onCerrar} />);
  await screen.findByTestId('cuenta-editar');
  return { ...fc, onCerrar };
}

describe('Editar cuenta: pie fijo «Guardar» (17bf)', () => {
  test('sin pestañas (uso suelto) el botón vive en el pie fijo y no hay selector', async () => {
    await abrirEditarSola();
    expect(screen.getByTestId('cuenta-editar-pie')).toBeTruthy();
    expect(screen.queryByTestId('cuenta-editar-pestana-DATOS')).toBeNull();
    expect(screen.getByTestId('cuenta-editar-guardar').props.accessibilityState.disabled).toBe(true);
  });

  test('vaciar el nombre muestra «Falta: el nombre» en el pie y no deja guardar', async () => {
    await abrirEditarSola();
    fireEvent.changeText(screen.getByTestId('cuenta-editar-nombre'), '');
    expect(screen.getByTestId('cuenta-editar-faltas').props.children).toMatch(/nombre/);
    expect(screen.getByTestId('cuenta-editar-guardar').props.accessibilityState.disabled).toBe(true);
  });
});

// ------------------------------------------------------------------ Ficha de cuenta con pestañas (Datos · Podrá · Historial)
async function abrirFicha() {
  const cc = clienteCuentas();
  const fc = fakeCuentas();
  const alta = { cuentas: fc.api, contratos: contratos(), nuevoId, ahora: AHORA };
  envolver(<CuentasCapacidadesScreen cliente={cc.cliente} etiquetaAtras="Ajustes" onAtras={() => {}} altaCuentas={alta} />);
  fireEvent.press(await screen.findByTestId(`cap-fila-${CUENTA}`));
  await screen.findByTestId('cap-registro');
  await act(async () => { fireEvent.press(screen.getByTestId('cap-editar-cuenta')); });
  await screen.findByTestId('cuenta-editar');
  await waitFor(() => expect(screen.getByTestId('cuenta-editar-nombre').props.value).toBe('Gastos Generales'));
  return { cc, fc };
}

describe('Ficha de cuenta con pestañas (17bf punto 3)', () => {
  test('selector Datos · Podrá · Historial, Datos seleccionada y el pie «Guardar» solo en Datos', async () => {
    await abrirFicha();
    for (const p of ['DATOS', 'PODRA', 'HISTORIAL']) expect(screen.getByTestId(`cuenta-editar-pestana-${p}`)).toBeTruthy();
    expect(screen.getByTestId('cuenta-editar-pestana-DATOS').props.accessibilityState.selected).toBe(true);
    expect(screen.getByTestId('cuenta-editar-pie')).toBeTruthy();
    await pulsar('cuenta-editar-pestana-PODRA');
    expect(screen.queryByTestId('cuenta-editar-pie')).toBeNull();
    expect(screen.getByTestId('cap-registro')).toBeTruthy();
    await pulsar('cuenta-editar-pestana-HISTORIAL');
    expect(screen.queryByTestId('cuenta-editar-pie')).toBeNull();
    expect(await screen.findByTestId('cap-historial-lista')).toBeTruthy();
  });

  test('cambios sin guardar de Datos conservados y señalados al cambiar de pestaña; «Ir a Datos» vuelve y los conserva', async () => {
    await abrirFicha();
    fireEvent.changeText(screen.getByTestId('cuenta-editar-nombre'), 'Casa');
    expect(screen.queryByTestId('cuenta-editar-pestana-punto', { includeHiddenElements: true })).toBeNull(); // en Datos no hace falta señal
    await pulsar('cuenta-editar-pestana-PODRA');
    expect(screen.getByTestId('cuenta-editar-pestana-punto', { includeHiddenElements: true })).toBeTruthy();
    expect(screen.getByTestId('cuenta-editar-sin-guardar')).toBeTruthy();
    expect(screen.queryByTestId('descartar-cambios')).toBeNull(); // cambiar de pestaña nunca pregunta
    await pulsar('cuenta-editar-ir-datos');
    expect(screen.getByTestId('cuenta-editar-nombre').props.value).toBe('Casa');
    expect(screen.queryByTestId('cuenta-editar-pestana-punto', { includeHiddenElements: true })).toBeNull();
    expect(screen.queryByTestId('cuenta-editar-sin-guardar')).toBeNull();
  });

  test('«¿Descartar cambios?» solo al salir y con cambios en cualquier pestaña', async () => {
    await abrirFicha();
    await pulsar('cuenta-editar-cancelar');
    expect(screen.queryByTestId('descartar-cambios')).toBeNull(); // sin cambios sale sin preguntar
    await pulsar('cap-editar-cuenta');
    await screen.findByTestId('cuenta-editar');
    fireEvent.changeText(screen.getByTestId('cuenta-editar-nombre'), 'Casa');
    await pulsar('cuenta-editar-pestana-HISTORIAL');
    await pulsar('cuenta-editar-cancelar');
    expect(screen.getByTestId('descartar-cambios')).toBeTruthy();
    await pulsar('descartar-cambios-seguir');
    await pulsar('cuenta-editar-pestana-DATOS');
    expect(screen.getByTestId('cuenta-editar-nombre').props.value).toBe('Casa');
  });

  test('un cambio de «Podrá» sube la row_version y el «Guardar» de Datos envía la vigente, con los cambios de Datos conservados', async () => {
    const { cc, fc } = await abrirFicha();
    fireEvent.changeText(screen.getByTestId('cuenta-editar-nombre'), 'Casa');
    await pulsar('cuenta-editar-pestana-PODRA');
    fireEvent(screen.getByTestId('cap-RECIBIR_INGRESO-interruptor'), 'valueChange', true);
    await pulsar('cap-hoja-confirmar');
    expect(cc.cliente.cambiarCapacidad).toHaveBeenCalledWith(CUENTA, 'RECIBIR_INGRESO', true, 3);
    await pulsar('cuenta-editar-ir-datos');
    expect(screen.getByTestId('cuenta-editar-nombre').props.value).toBe('Casa');
    await pulsar('cuenta-editar-guardar');
    expect(fc.ediciones).toEqual([{ intencion_id: expect.any(String), row_version: 4, nombre: 'Casa' }]);
  });

  test('el cambio de «Podrá» sin tocar Datos no marca cambios sin guardar', async () => {
    await abrirFicha();
    await pulsar('cuenta-editar-pestana-PODRA');
    fireEvent(screen.getByTestId('cap-RECIBIR_INGRESO-interruptor'), 'valueChange', true);
    await pulsar('cap-hoja-confirmar');
    expect(screen.queryByTestId('cuenta-editar-pestana-punto', { includeHiddenElements: true })).toBeNull();
    await pulsar('cuenta-editar-cancelar');
    expect(screen.queryByTestId('descartar-cambios')).toBeNull();
  });
});
