// ============================================================
// GAPTO MOBILE 2027
// Fichero: cuentas_ux4.test.tsx
// Ruta: mobile/__tests__/cuentas_ux4.test.tsx
// Descripción: F06 0912N · UX-4 Cuentas en el cliente (lámina CUE v0.7 K2, K4, K5 y K9 reducida; CONTRATO_F06-UX4_CUENTAS_v0.8 §2-§3). Dominio: tipos con «Tarjeta de crédito», saldo de partida (vacío = desconocido, 0 conocido, negativo solo en tarjeta), porcentajes, «Falta: …», payload del alta (propuesta editable; se envía lo confirmado) y de la edición (solo lo cambiado; Efectivo sin banco). Pantallas: «Nueva cuenta» (ningún tipo marcado, banco con el buscador de bancos, compartida, saldo desconocido visible, intención estable en el reintento), «Editar cuenta» (solo nombre y banco; tipo y saldo en solo lectura; conflicto de versión) y la puerta `altaCuentas` de Ajustes › Cuentas (sin ella, nada cambia). Ninguna pantalla muestra «Cerrar cuenta», «Ajustar saldo» ni «Deshacer ajuste».
// Versión: 0.1.0 (F06 0912N, rama ta-cuentas-o1o3)
// ============================================================

import './tiempos_rn';
import { act, fireEvent, render, screen, waitFor } from '@testing-library/react-native';
import React from 'react';
import { SafeAreaProvider } from 'react-native-safe-area-context';

import type { ClienteApi, Respuesta } from '../src/api/cliente';
import type { ClienteCuentas, FichaCuenta, OpcionesAlta, PayloadAltaCuenta, PayloadEdicionCuenta } from '../src/api/cuentas';
import {
  alternarCapacidad, borradorInicial, BorradorCuenta, elegirTipo, faltas, formatearSaldoAlTeclear, parsearPorcentaje, parsearSaldoPartida,
  payloadAlta, payloadEdicion, TEXTO_SALDO_DESCONOCIDO, TEXTO_VERSION, textoFaltas, textoSaldoPartida, TIPOS,
} from '../src/domain/cuentas_alta';
import { CuentasCapacidadesScreen } from '../src/screens/CuentasCapacidadesScreen';
import { EditarCuentaScreen } from '../src/screens/EditarCuentaScreen';
import { NuevaCuentaScreen } from '../src/screens/NuevaCuentaScreen';
import { ProveedorTema } from '../src/theme/tema';

const AHORA = () => new Date(2026, 9, 20, 10, 0, 0);
const HOY = '2026-10-20';
const YO = 'a0000000-0000-4000-8000-000000000001';
const SIMON = 'a0000000-0000-4000-8000-000000000002';
const BANCO = 'b0000000-0000-4000-8000-000000000001';
const OTRO_BANCO = 'b0000000-0000-4000-8000-000000000002';
const CUENTA = 'c0000000-0000-4000-8000-000000000001';

const ok = <T,>(datos: T) => ({ tipo: 'OK', datos }) as Respuesta<T>;
const OPCIONES: OpcionesAlta = {
  tipos: [
    { tipo: 'CORRIENTE', naturaleza: 'ACTIVO', computa_liquidez: true, computa_patrimonio: true, permite_negativo: false, banco: 'OBLIGATORIO',
      capacidades_propuestas: ['PAGAR_GASTO', 'RECIBIR_INGRESO', 'TRANSFERIR_SALIDA', 'TRANSFERIR_ENTRADA'] },
    { tipo: 'AHORRO', naturaleza: 'ACTIVO', computa_liquidez: true, computa_patrimonio: true, permite_negativo: false, banco: 'OBLIGATORIO',
      capacidades_propuestas: ['TRANSFERIR_SALIDA', 'TRANSFERIR_ENTRADA'] },
    { tipo: 'EFECTIVO', naturaleza: 'ACTIVO', computa_liquidez: true, computa_patrimonio: true, permite_negativo: false, banco: 'NO_ADMITE',
      capacidades_propuestas: ['PAGAR_GASTO'] },
    { tipo: 'CREDITO', naturaleza: 'PASIVO', computa_liquidez: false, computa_patrimonio: false, permite_negativo: true, banco: 'OBLIGATORIO',
      capacidades_propuestas: ['PAGAR_GASTO', 'TRANSFERIR_ENTRADA'] },
  ],
  bancos: [{ tercero_id: BANCO, nombre: 'Banco Sabadell' }],
  actores: [{ actor_id: YO, yo: true, nombre: 'Tú' }, { actor_id: SIMON, yo: false, nombre: 'Simón Valenzuela' }],
};
const TIPOS_OP = OPCIONES.tipos;

function ficha(o: Partial<FichaCuenta> = {}): FichaCuenta {
  return {
    cuenta_id: CUENTA, nombre: 'Gastos Generales', tipo: 'CORRIENTE', naturaleza: 'ACTIVO', moneda: 'EUR', saldo_apertura: null,
    fecha_apertura: null, computa_liquidez: true, computa_patrimonio: true, permite_negativo: false, estado: 'ACTIVA', row_version: 3,
    banco: { tercero_id: BANCO, nombre: 'Banco Sabadell' }, participaciones: [], capacidades: ['PAGAR_GASTO'], ...o,
  };
}

function fakeCuentas(o: { alta?: (p: PayloadAltaCuenta) => Respuesta<any>; editar?: (p: PayloadEdicionCuenta) => Respuesta<any>; f?: FichaCuenta } = {}) {
  const altas: PayloadAltaCuenta[] = [];
  const ediciones: PayloadEdicionCuenta[] = [];
  const api: ClienteCuentas = {
    opcionesAlta: jest.fn(async () => ok(OPCIONES)),
    fichaCuenta: jest.fn(async () => ok(o.f ?? ficha())),
    altaCuenta: jest.fn(async (p) => { altas.push(p); return o.alta ? o.alta(p) : ok({ cuenta: ficha({ nombre: p.nombre }), idempotente: false }); }),
    editarCuenta: jest.fn(async (_id, p) => { ediciones.push(p); return o.editar ? o.editar(p) : ok({ cuenta: ficha({ nombre: p.nombre ?? 'x' }), idempotente: false }); }),
  };
  return { api, altas, ediciones };
}

const TERCEROS = [
  { id: BANCO, nombre: 'Banco Sabadell', naturaleza: 'EMPRESA', enabled: true, row_version: 1 },
  { id: OTRO_BANCO, nombre: 'Banco Mediolanum', naturaleza: 'EMPRESA', enabled: true, row_version: 1 },
];
const clienteApi = (): ClienteApi => ({
  listarTerceros: jest.fn(async () => ok({ terceros: TERCEROS })),
  buscarTerceros: jest.fn(async () => ok({ terceros: [] })),
  senalesTerceros: jest.fn(async () => ok({ terceros: [] })),
  listarCapacidades: jest.fn(async () => ok({ cuentas: [capCuenta()], sin_configurar: 0 })),
  detalleCapacidades: jest.fn(async () => ok(capCuenta())),
} as unknown as ClienteApi);
const contratos = () => ({ anadirRoles: jest.fn(async () => ok({})) }) as any;

function capCuenta() {
  const registro = ['PAGAR_GASTO', 'RECIBIR_INGRESO', 'TRANSFERIR_SALIDA', 'TRANSFERIR_ENTRADA'];
  return {
    cuenta_id: CUENTA, nombre: 'Gastos Generales', estado: 'ACTIVA', row_version: 3, origen_v3: false, sin_configurar: false,
    capacidades: registro.map((k) => ({ codigo: k, etiqueta: k, efecto: 'x', permitida: k === 'PAGAR_GASTO', editable: true })),
    otras: ['COMPRA_TARJETA', 'DOMICILIAR'].map((k) => ({ codigo: k, etiqueta: k, efecto: 'x', permitida: false, editable: false })),
  };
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

// ================================================================== dominio
describe('dominio de Cuentas UX-4', () => {
  test('cuatro tipos con «Tarjeta de crédito» y ninguno elegido al entrar', () => {
    expect(TIPOS.map((t) => t.titulo)).toEqual(['Corriente', 'Ahorro', 'Efectivo', 'Tarjeta de crédito']);
    expect(TIPOS.find((t) => t.titulo === 'Tarjeta de crédito')!.tipo).toBe('CREDITO');
    expect(borradorInicial().tipo).toBeNull();
  });

  test('saldo de partida: vacío desconocido, 0 conocido, signo y miles', () => {
    expect(parsearSaldoPartida('')).toEqual({ ok: false, motivo: 'VACIO' });
    expect(parsearSaldoPartida('−')).toEqual({ ok: false, motivo: 'VACIO' });
    expect(parsearSaldoPartida('0')).toEqual({ ok: true, valor: '0.00' });
    expect(parsearSaldoPartida('−0')).toEqual({ ok: true, valor: '0.00' });
    expect(parsearSaldoPartida('−120,5')).toEqual({ ok: true, valor: '-120.50' });
    expect(parsearSaldoPartida('1.234,56')).toEqual({ ok: true, valor: '1234.56' });
    expect(parsearSaldoPartida('1,234')).toEqual({ ok: false, motivo: 'DECIMALES' });
    expect(parsearSaldoPartida('abc')).toEqual({ ok: false, motivo: 'FORMATO' });
    expect(formatearSaldoAlTeclear('−1234', '−123')).toBe('−1.234');
    expect(formatearSaldoAlTeclear('1234', '123')).toBe('1.234');
  });

  test('porcentajes > 0 con dos decimales como mucho', () => {
    expect(parsearPorcentaje('50')).toBe('50.00');
    expect(parsearPorcentaje('33,33')).toBe('33.33');
    expect(parsearPorcentaje('33,333')).toBeNull();
    expect(parsearPorcentaje('0')).toBeNull();
    expect(parsearPorcentaje('-5')).toBeNull();
  });

  const base = (o: Partial<BorradorCuenta> = {}): BorradorCuenta => ({
    ...borradorInicial(), tipo: 'CORRIENTE', banco: { tercero_id: BANCO, nombre: 'Banco Sabadell' }, nombre: 'Principal',
    partes: [{ actor_id: YO, nombre: 'Tú', yo: true, porcentaje: '100' }], ...o,
  });

  test('«Falta: …» de K4: fecha del saldo y negativo fuera de tarjeta', () => {
    expect(faltas(base(), TIPOS_OP, HOY)).toEqual([]);
    const f = faltas(base({ saldo: '−120,00' }), TIPOS_OP, HOY);
    expect(textoFaltas(f)).toBe('Falta: la fecha del saldo · El saldo solo puede ser negativo en una tarjeta de crédito');
    expect(faltas(base({ tipo: 'CREDITO', saldo: '−350', fechaIso: HOY }), TIPOS_OP, HOY)).toEqual([]);
    expect(faltas(base({ fechaIso: HOY }), TIPOS_OP, HOY)).toEqual(['el saldo de partida']);
    expect(faltas(base({ saldo: '1', fechaIso: '2026-10-21' }), TIPOS_OP, HOY)).toEqual(['una fecha que no sea futura']);
    expect(faltas(base({ tipo: null, banco: null, nombre: ' ' }), TIPOS_OP, HOY)).toEqual(['elegir el tipo', 'el nombre']);
    expect(faltas(base({ banco: null }), TIPOS_OP, HOY)).toEqual(['el banco']);
    expect(faltas(base({ tipo: 'EFECTIVO', banco: null }), TIPOS_OP, HOY)).toEqual([]);
  });

  test('reparto: suma 100, tu parte, porcentajes válidos', () => {
    const p = (yo: string, otro: string) => [{ actor_id: YO, nombre: 'Tú', yo: true, porcentaje: yo }, { actor_id: SIMON, nombre: 'Simón', yo: false, porcentaje: otro }];
    expect(faltas(base({ compartida: true, partes: p('50', '50') }), TIPOS_OP, HOY)).toEqual([]);
    expect(faltas(base({ compartida: true, partes: p('60', '30') }), TIPOS_OP, HOY)).toEqual(['que el reparto sume 100 %']);
    expect(faltas(base({ compartida: true, partes: p('33,333', '66,667') }), TIPOS_OP, HOY)).toEqual(['revisar los porcentajes']);
    expect(faltas(base({ compartida: true, partes: [{ actor_id: SIMON, nombre: 'Simón', yo: false, porcentaje: '100' }] }), TIPOS_OP, HOY))
      .toEqual(['tu parte en el reparto']);
    expect(faltas(base({ partes: [] }), TIPOS_OP, HOY)).toEqual(['de quién es']);
  });

  test('payload del alta: lo confirmado, sin saldo = sin campos, Efectivo sin banco', () => {
    const b = base();
    expect(payloadAlta(b, TIPOS_OP, 'I')).toEqual({
      intencion_id: 'I', nombre: 'Principal', tipo: 'CORRIENTE', banco_tercero_id: BANCO,
      participaciones: [{ actor_id: YO, porcentaje: '100.00' }],
      capacidades: ['PAGAR_GASTO', 'RECIBIR_INGRESO', 'TRANSFERIR_SALIDA', 'TRANSFERIR_ENTRADA'],
    });
    const quitado = alternarCapacidad(b, TIPOS_OP, 'RECIBIR_INGRESO');
    expect(payloadAlta(quitado, TIPOS_OP, 'I').capacidades).toEqual(['PAGAR_GASTO', 'TRANSFERIR_SALIDA', 'TRANSFERIR_ENTRADA']);
    const efectivo = elegirTipo(quitado, 'EFECTIVO');
    expect(efectivo.capacidades).toBeNull();
    expect(efectivo.banco).toBeNull();
    const pe = payloadAlta({ ...efectivo, saldo: '0', fechaIso: HOY }, TIPOS_OP, 'I');
    expect(pe.banco_tercero_id).toBeUndefined();
    expect(pe.capacidades).toEqual(['PAGAR_GASTO']);
    expect([pe.saldo_apertura, pe.fecha_apertura]).toEqual(['0.00', HOY]);
  });

  test('payload de la edición: solo lo cambiado; sin cambios = nada; Efectivo nunca banco', () => {
    const f = ficha();
    expect(payloadEdicion(f, { nombre: ' Gastos  Generales ', banco: f.banco }, 'I')).toBeNull();
    expect(payloadEdicion(f, { nombre: 'Casa', banco: f.banco }, 'I')).toEqual({ intencion_id: 'I', row_version: 3, nombre: 'Casa' });
    expect(payloadEdicion(f, { nombre: f.nombre, banco: { tercero_id: OTRO_BANCO, nombre: 'M' } }, 'I'))
      .toEqual({ intencion_id: 'I', row_version: 3, banco_tercero_id: OTRO_BANCO });
    const e = ficha({ tipo: 'EFECTIVO', banco: null });
    expect(payloadEdicion(e, { nombre: e.nombre, banco: { tercero_id: OTRO_BANCO, nombre: 'M' } }, 'I')).toBeNull();
  });

  test('saldo de partida en la ficha: desconocido nunca es 0', () => {
    expect(textoSaldoPartida({ saldo_apertura: null, fecha_apertura: null })).toBe(TEXTO_SALDO_DESCONOCIDO);
    expect(textoSaldoPartida({ saldo_apertura: '-350.0000', fecha_apertura: '2026-10-01' })).toBe('−350,00 € a 01/10/2026');
    expect(textoSaldoPartida({ saldo_apertura: '0.0000', fecha_apertura: '2026-10-01' })).toBe('0,00 € a 01/10/2026');
  });
});

// ================================================================== Nueva cuenta
const PROHIBIDOS = [/Cerrar cuenta/, /Ajustar saldo/, /Deshacer/];

async function abrirNueva(fc = fakeCuentas()) {
  const onCerrar = jest.fn();
  envolver(<NuevaCuentaScreen cuentas={fc.api} cliente={clienteApi()} contratos={contratos()} nuevoId={nuevoId} ahora={AHORA} onCerrar={onCerrar} />);
  await screen.findByTestId('cuenta-nueva');
  return { ...fc, onCerrar };
}

describe('Nueva cuenta (K2, K4, K5)', () => {
  test('ningún tipo marcado, «Tarjeta de crédito» visible y nada de cerrar, ajustar ni deshacer', async () => {
    await abrirNueva();
    for (const t of ['CORRIENTE', 'AHORRO', 'EFECTIVO', 'CREDITO']) {
      expect(screen.getByTestId(`cuenta-tipo-${t}`).props.accessibilityState.selected).toBe(false);
    }
    expect(screen.getByText('Tarjeta de crédito')).toBeTruthy();
    expect(screen.queryByTestId('cuenta-podra')).toBeNull();
    expect(screen.getByText(/Falta: elegir el tipo/)).toBeTruthy();
    for (const r of PROHIBIDOS) expect(screen.queryByText(r)).toBeNull();
  });

  test('la propuesta de la tarjeta es editable y se envía lo confirmado', async () => {
    const f = await abrirNueva();
    fireEvent.press(screen.getByTestId('cuenta-tipo-CREDITO'));
    fireEvent.press(screen.getByTestId('cuenta-nueva-pestana-PODRA'));   // 17bp-a: «Podrá» tiene su pestaña
    expect(screen.getByTestId('cuenta-podra-PAGAR_GASTO').props.value).toBe(true);
    expect(screen.getByTestId('cuenta-podra-TRANSFERIR_ENTRADA').props.value).toBe(true);
    expect(screen.getByTestId('cuenta-podra-RECIBIR_INGRESO').props.value).toBe(false);
    fireEvent(screen.getByTestId('cuenta-podra-TRANSFERIR_ENTRADA'), 'valueChange', false);
    fireEvent.press(screen.getByTestId('cuenta-nueva-pestana-DATOS'));
    fireEvent.press(screen.getByTestId('cuenta-banco'));
    fireEvent.press(await screen.findByTestId(`tercero-${OTRO_BANCO}`));
    fireEvent.changeText(screen.getByTestId('cuenta-nombre'), 'Tarjeta Crédito');
    await act(async () => { fireEvent.press(screen.getByTestId('cuenta-crear')); });
    expect(f.altas).toHaveLength(1);
    expect(f.altas[0]).toMatchObject({ tipo: 'CREDITO', banco_tercero_id: OTRO_BANCO, capacidades: ['PAGAR_GASTO'], nombre: 'Tarjeta Crédito' });
    expect(await screen.findByTestId('cuenta-nueva-hecho')).toBeTruthy();
  });

  test('Efectivo no pide banco y sin saldo se crea con el saldo desconocido (sin campos de apertura)', async () => {
    const f = await abrirNueva();
    fireEvent.press(screen.getByTestId('cuenta-tipo-EFECTIVO'));
    expect(screen.queryByTestId('cuenta-banco')).toBeNull();
    expect(screen.getByText(/el saldo quedará como desconocido, nunca 0/)).toBeTruthy();
    fireEvent.changeText(screen.getByTestId('cuenta-nombre'), 'Efectivo');
    await act(async () => { fireEvent.press(screen.getByTestId('cuenta-crear')); });
    expect(f.altas[0]).not.toHaveProperty('saldo_apertura');
    expect(f.altas[0]).not.toHaveProperty('fecha_apertura');
    expect(f.altas[0]).not.toHaveProperty('banco_tercero_id');
  });

  test('K4: negativo en corriente y saldo sin fecha, en ámbar; «Hoy» completa la fecha', async () => {
    const f = await abrirNueva();
    fireEvent.press(screen.getByTestId('cuenta-tipo-CORRIENTE'));
    fireEvent.press(screen.getByTestId('cuenta-banco'));
    fireEvent.press(await screen.findByTestId(`tercero-${BANCO}`));
    fireEvent.changeText(screen.getByTestId('cuenta-nombre'), 'Gastos Generales');
    fireEvent.press(screen.getByTestId('cuenta-saldo-signo'));
    fireEvent.changeText(screen.getByTestId('cuenta-saldo'), '−120');
    expect(screen.getByText('Falta: la fecha del saldo · El saldo solo puede ser negativo en una tarjeta de crédito')).toBeTruthy();
    fireEvent.press(screen.getByTestId('cuenta-fecha-hoy'));
    expect(screen.getByText('Falta: El saldo solo puede ser negativo en una tarjeta de crédito')).toBeTruthy();
    fireEvent.press(screen.getByTestId('cuenta-saldo-signo'));
    await act(async () => { fireEvent.press(screen.getByTestId('cuenta-crear')); });
    expect(f.altas[0]).toMatchObject({ saldo_apertura: '120.00', fecha_apertura: HOY });
  });

  test('K5: compartida con Simón 50/50; 60/30 no deja crear', async () => {
    const f = await abrirNueva();
    fireEvent.press(screen.getByTestId('cuenta-tipo-AHORRO'));
    fireEvent.press(screen.getByTestId('cuenta-banco'));
    fireEvent.press(await screen.findByTestId(`tercero-${BANCO}`));
    fireEvent.changeText(screen.getByTestId('cuenta-nombre'), 'Alquileres');
    fireEvent.press(screen.getByTestId('cuenta-reparto-true'));
    fireEvent.press(screen.getByTestId(`cuenta-anadir-${SIMON}`));
    fireEvent.changeText(screen.getByTestId(`cuenta-parte-${YO}`), '60');
    fireEvent.changeText(screen.getByTestId(`cuenta-parte-${SIMON}`), '30');
    expect(screen.getByText(/que el reparto sume 100 %/)).toBeTruthy();
    fireEvent.changeText(screen.getByTestId(`cuenta-parte-${YO}`), '50');
    fireEvent.changeText(screen.getByTestId(`cuenta-parte-${SIMON}`), '50');
    await act(async () => { fireEvent.press(screen.getByTestId('cuenta-crear')); });
    expect(f.altas[0].participaciones).toEqual([{ actor_id: YO, porcentaje: '50.00' }, { actor_id: SIMON, porcentaje: '50.00' }]);
  });

  test('indeterminado: el reintento repite la intención; si cambia el contenido, intención nueva', async () => {
    let veces = 0;
    const f = await abrirNueva(fakeCuentas({ alta: (p) => (++veces < 3 ? { tipo: 'INDETERMINADO', mensaje: '' } : ok({ cuenta: ficha({ nombre: p.nombre }), idempotente: true })) }));
    fireEvent.press(screen.getByTestId('cuenta-tipo-EFECTIVO'));
    fireEvent.changeText(screen.getByTestId('cuenta-nombre'), 'Caja');
    await act(async () => { fireEvent.press(screen.getByTestId('cuenta-crear')); });
    await act(async () => { fireEvent.press(screen.getByTestId('cuenta-crear')); });
    expect(f.altas[1].intencion_id).toBe(f.altas[0].intencion_id);
    expect(screen.getByTestId('cuenta-nueva-aviso')).toBeTruthy();
    fireEvent.changeText(screen.getByTestId('cuenta-nombre'), 'Caja fuerte');
    await act(async () => { fireEvent.press(screen.getByTestId('cuenta-crear')); });
    expect(f.altas[2].intencion_id).not.toBe(f.altas[0].intencion_id);
  });

  test('rechazo del servidor: su mensaje, sin cerrar el formulario', async () => {
    await abrirNueva(fakeCuentas({ alta: () => ({ tipo: 'RECHAZADO', codigo: 'BANCO_NO_VALIDO', mensaje: 'Elige un banco de la lista.' }) }));
    fireEvent.press(screen.getByTestId('cuenta-tipo-EFECTIVO'));
    fireEvent.changeText(screen.getByTestId('cuenta-nombre'), 'Caja');
    await act(async () => { fireEvent.press(screen.getByTestId('cuenta-crear')); });
    expect(screen.getByText('Elige un banco de la lista.')).toBeTruthy();
    expect(screen.getByTestId('cuenta-nueva')).toBeTruthy();
  });
});

// ================================================================== Editar cuenta
async function abrirEditar(f: FichaCuenta, fc = fakeCuentas({ f })) {
  const onCerrar = jest.fn();
  envolver(<EditarCuentaScreen ficha={f} cuentas={fc.api} cliente={clienteApi()} contratos={contratos()} nuevoId={nuevoId} onCerrar={onCerrar} />);
  await screen.findByTestId('cuenta-editar');
  return { ...fc, onCerrar };
}

describe('Editar cuenta (O3: nombre y banco)', () => {
  test('tipo y saldo en solo lectura (desconocido visible), sin cambios no se guarda, nada de cerrar ni ajustar', async () => {
    await abrirEditar(ficha());
    expect(screen.getByTestId('cuenta-editar-tipo').props.children).toBe('Corriente');
    expect(screen.getByTestId('cuenta-editar-saldo').props.children).toBe(TEXTO_SALDO_DESCONOCIDO);
    expect(screen.getByTestId('cuenta-editar-guardar').props.accessibilityState.disabled).toBe(true);
    for (const r of PROHIBIDOS) expect(screen.queryByText(r)).toBeNull();
  });

  test('cambiar el nombre envía solo el nombre con la versión', async () => {
    const f = await abrirEditar(ficha());
    fireEvent.changeText(screen.getByTestId('cuenta-editar-nombre'), 'Casa');
    await act(async () => { fireEvent.press(screen.getByTestId('cuenta-editar-guardar')); });
    expect(f.ediciones).toEqual([{ intencion_id: expect.any(String), row_version: 3, nombre: 'Casa' }]);
    expect(f.onCerrar).toHaveBeenCalledWith(expect.objectContaining({ nombre: 'Casa' }));
  });

  test('cambiar el banco con el buscador de bancos', async () => {
    const f = await abrirEditar(ficha());
    fireEvent.press(screen.getByTestId('cuenta-editar-banco'));
    fireEvent.press(await screen.findByTestId(`tercero-${OTRO_BANCO}`));
    await act(async () => { fireEvent.press(screen.getByTestId('cuenta-editar-guardar')); });
    expect(f.ediciones[0]).toEqual({ intencion_id: expect.any(String), row_version: 3, banco_tercero_id: OTRO_BANCO });
  });

  test('Efectivo: sin banco editable', async () => {
    await abrirEditar(ficha({ tipo: 'EFECTIVO', banco: null }));
    expect(screen.queryByTestId('cuenta-editar-banco')).toBeNull();
    expect(screen.getByTestId('cuenta-editar-tipo').props.children).toBe('Efectivo');
  });

  test('conflicto de versión: aviso sin pisar', async () => {
    const f = await abrirEditar(ficha(), fakeCuentas({ editar: () => ({ tipo: 'RECHAZADO', codigo: 'VERSION_DESFASADA', mensaje: 'x' }) }));
    fireEvent.changeText(screen.getByTestId('cuenta-editar-nombre'), 'Casa');
    await act(async () => { fireEvent.press(screen.getByTestId('cuenta-editar-guardar')); });
    expect(screen.getByText(TEXTO_VERSION)).toBeTruthy();
    expect(f.onCerrar).not.toHaveBeenCalled();
  });
});

// ================================================================== puerta `altaCuentas` (no expuesto)
describe('Ajustes › Cuentas: la puerta altaCuentas', () => {
  test('sin la prop no hay «+ Nueva cuenta» ni «Editar»', async () => {
    envolver(<CuentasCapacidadesScreen cliente={clienteApi()} etiquetaAtras="Ajustes" onAtras={() => {}} />);
    await screen.findByTestId(`cap-fila-${CUENTA}`);
    expect(screen.queryByTestId('cap-nueva-cuenta')).toBeNull();
    fireEvent.press(screen.getByTestId(`cap-fila-${CUENTA}`));
    await screen.findByTestId('cap-registro');
    expect(screen.queryByTestId('cap-editar-cuenta')).toBeNull();
  });

  test('con la prop: «+ Nueva cuenta» abre el alta y «Editar» abre la edición con la ficha', async () => {
    const fc = fakeCuentas();
    const alta = { cuentas: fc.api, contratos: contratos(), nuevoId, ahora: AHORA };
    envolver(<CuentasCapacidadesScreen cliente={clienteApi()} etiquetaAtras="Ajustes" onAtras={() => {}} altaCuentas={alta} />);
    fireEvent.press(await screen.findByTestId('cap-nueva-cuenta'));
    expect(await screen.findByTestId('cuenta-nueva')).toBeTruthy();
    fireEvent.press(screen.getByTestId('cuenta-nueva-cancelar'));
    fireEvent.press(await screen.findByTestId(`cap-fila-${CUENTA}`));
    await screen.findByTestId('cap-registro');
    await act(async () => { fireEvent.press(screen.getByTestId('cap-editar-cuenta')); });
    expect(await screen.findByTestId('cuenta-editar')).toBeTruthy();
    expect(fc.api.fichaCuenta).toHaveBeenCalledWith(CUENTA);
    await waitFor(() => expect(screen.getByTestId('cuenta-editar-nombre').props.value).toBe('Gastos Generales'));
  });
});
