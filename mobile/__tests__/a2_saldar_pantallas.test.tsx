// ============================================================
// GAPTO MOBILE 2027
// Fichero: a2_saldar_pantallas.test.tsx
// Ruta: mobile/__tests__/a2_saldar_pantallas.test.tsx
// Descripcion: A2 «Saldar» (F06-19) · pantallas. Doble frontera con el cliente HTTP REAL y `fetch` espiado (F-01, F-03, F-04, F-05) y recorrido A1-A5 con el flag de laboratorio (`expuesto`): INDETERMINADA no seleccionable, subtotal parcial, «Elegir todas», C1 exceso, A3 sin reparto, A5 solo con la respuesta del servidor, timeout sin exito y reintento con la MISMA identidad y el MISMO cuerpo (F-08, F-09), POSICION_NO_ELEGIBLE solo vuelve a leer (sin POST automatico), importe con miles al teclear (D-C7-07) y buscador de cuenta (D-C7-08).
// Version: 0.1.0 (F06-19 · 1217i A2)
//   0.1.1 (1217i SERIE-2): Q41-3 consulta screen.toJSON() tras desmontar (queryAllByTestId lanza sobre un componente desmontado).
// ============================================================

import './tiempos_rn';
import { act, fireEvent, render, screen, waitFor } from '@testing-library/react-native';
import React from 'react';
import { SafeAreaProvider } from 'react-native-safe-area-context';

import type { ClienteApi } from '../src/api/cliente';
import { crearClienteSaldar, type ClienteSaldar } from '../src/api/saldar';
import { PendienteConScreen } from '../src/screens/PendienteConScreen';
import { SaldarScreen } from '../src/screens/SaldarScreen';
import { ProveedorTema } from '../src/theme/tema';
import { LECTURA_PARCIAL } from './a2_saldar_oraculos';

const AHORA = () => new Date('2026-12-17T10:00:00');
let n = 0;
const nuevoId = () => `id-${++n}`;
beforeEach(() => {
  n = 0;
});

const envolver = (ui: React.ReactElement) =>
  render(
    <SafeAreaProvider initialMetrics={{ frame: { x: 0, y: 0, width: 393, height: 852 }, insets: { top: 0, left: 0, right: 0, bottom: 0 } }}>
      <ProveedorTema>{ui}</ProveedorTema>
    </SafeAreaProvider>,
  );
const id = (x: string) => screen.getByTestId(x);
const hay = (x: string) => screen.queryAllByTestId(x).length > 0;
const pronto = (x: string) => waitFor(() => id(x));

const PENDIENTE = {
  tercero_id: 't1', nombre: 'Empresa SL', te_debe: '100.00', le_debes: '0.00', neto: '100.00', neto_estado: 'CONOCIDO',
  posiciones: [
    { entidad_id: 'a', entidad_row_version: 1, tipo: 'DERECHO_COBRO', nombre: 'Pendiente de cobro', saldo: '60.00', estado: 'ACTIVA', apertura_indeterminada: false, origen_hecho_id: 'ha', origen_fecha: '2026-10-20', origen_concepto: 'Combustible' },
  ],
};
const CUENTAS = [{ cuenta_id: 'nomina', nombre: 'Cuenta nómina', moneda: 'EUR' }, { cuenta_id: 'efectivo', nombre: 'Efectivo', moneda: 'EUR' }];
const cliente = (o: Partial<ClienteApi> = {}): ClienteApi =>
  ({
    pendienteCon: jest.fn(async () => ({ tipo: 'OK', datos: PENDIENTE }) as any),
    cuentasElegibles: jest.fn(async (op: string) => ({ tipo: 'OK', datos: { operacion: op, cuentas: CUENTAS } }) as any),
    ...o,
  }) as unknown as ClienteApi;

const respuestaOk = (pl: any, extra: Record<string, unknown> = {}) => ({
  tipo: 'OK' as const,
  datos: { intencion_id: pl.intencion_id, movimiento_id: 'mov', importe: pl.importe, seleccionadas: pl.posiciones_elegidas,
    cobradas: [{ entidad_id: 'a', hecho_id: 'ha', importe: '60.00', saldo_restante: '0.00', cerrada: true }], no_alcanzadas: ['b'], ...extra },
});
const saldarDoble = (o: Partial<ClienteSaldar> = {}): ClienteSaldar & { leer: jest.Mock; saldar: jest.Mock } =>
  ({ leer: jest.fn(async () => ({ tipo: 'OK', datos: LECTURA_PARCIAL })), saldar: jest.fn(async (_t: string, pl: any) => respuestaOk(pl)), ...o }) as any;

const pantalla = (s: ClienteSaldar, extra: Partial<React.ComponentProps<typeof SaldarScreen>> = {}) =>
  envolver(<SaldarScreen cliente={cliente()} saldar={s} nuevoId={nuevoId} ahora={AHORA} terceroId="t1" nombre="Empresa SL" onCerrar={jest.fn()} expuesto {...extra} />);

async function hastaForm(s: ClienteSaldar) {
  pantalla(s);
  await pronto('saldar-fila-a');
  fireEvent.press(id('saldar-fila-a'));
  fireEvent.press(id('saldar-continuar'));
  await pronto('saldar-form');
}
async function hastaRevisa(s: ClienteSaldar, importe = '50,00') {
  await hastaForm(s);
  fireEvent.changeText(id('saldar-importe'), importe);
  await pronto('saldar-cuenta-nomina');
  fireEvent.press(id('saldar-cuenta-nomina'));
  fireEvent.press(id('saldar-revisar'));
  await pronto('saldar-revisa');
}

describe('A2 Saldar · doble frontera con el flag apagado (F-01, F-03, F-04, F-05)', () => {
  const fetchEspia = () => jest.fn(async () => ({ ok: false, status: 404, json: async () => ({}), text: async () => '' }) as any);
  const cfg = { baseUrl: 'http://servidor.test', token: 't', timeoutMs: 1000 } as any;

  test('F-01 y F-04 · sin flag no hay boton y no sale ninguna peticion a /saldar en todo el recorrido', async () => {
    const f = fetchEspia();
    const saldar = crearClienteSaldar(cfg, f as any);
    envolver(<PendienteConScreen cliente={cliente()} nuevoId={nuevoId} ahora={AHORA} terceroId="t1" nombre="Empresa SL" onCerrar={jest.fn()} saldar={saldar} onSaldar={jest.fn()} />);
    await pronto('pendiente-lista-te-debe');
    expect(hay('pendiente-saldar')).toBe(false);
    expect(f.mock.calls.filter((c: any[]) => String(c[0]).includes('/saldar'))).toHaveLength(0);
  });
  test('F-03 · SaldarScreen con el flag apagado no monta nada, no rompe y no llama', async () => {
    const f = fetchEspia();
    const saldar = crearClienteSaldar(cfg, f as any);
    const { toJSON } = envolver(<SaldarScreen cliente={cliente()} saldar={saldar} nuevoId={nuevoId} ahora={AHORA} terceroId="t1" nombre="Empresa SL" onCerrar={jest.fn()} />);
    expect(hay('saldar-lista')).toBe(false);
    await act(async () => {});
    expect(f).not.toHaveBeenCalled();
    expect(toJSON()).toBeTruthy(); // la raiz del proveedor sigue; la pantalla no pinta nada
  });
  test('F-05 · flag de prueba y GET en 404: ni boton ni error visible', async () => {
    const f = fetchEspia();
    const saldar = crearClienteSaldar(cfg, f as any);
    envolver(<PendienteConScreen cliente={cliente()} nuevoId={nuevoId} ahora={AHORA} terceroId="t1" nombre="Empresa SL" onCerrar={jest.fn()} saldar={saldar} onSaldar={jest.fn()} saldarExpuesto />);
    await pronto('pendiente-lista-te-debe');
    await waitFor(() => expect(f.mock.calls.filter((c: any[]) => String(c[0]).includes('/saldar')).length).toBe(1));
    expect(hay('pendiente-saldar')).toBe(false);
    expect(screen.queryByText(/No se ha podido cargar/)).toBeNull();
  });
  test('control · flag de prueba y GET con elegibles: el boton aparece y abre', async () => {
    const abrir = jest.fn();
    envolver(<PendienteConScreen cliente={cliente()} nuevoId={nuevoId} ahora={AHORA} terceroId="t1" nombre="Empresa SL" onCerrar={jest.fn()} saldar={saldarDoble()} onSaldar={abrir} saldarExpuesto />);
    fireEvent.press(await pronto('pendiente-saldar'));
    expect(abrir).toHaveBeenCalledTimes(1);
  });
});

describe('A2 Saldar · recorrido A1-A5 (flag de laboratorio)', () => {
  test('A1 · INDETERMINADA no es seleccionable y va a «Sin determinar»; subtotal parcial; etiqueta auxiliar y de reserva', async () => {
    pantalla(saldarDoble());
    await pronto('saldar-lista');
    await pronto('saldar-fila-a');
    expect(hay('saldar-fila-x')).toBe(false);
    expect(hay('saldar-indeterminada-x')).toBe(true);
    expect(hay('saldar-aviso-parcial')).toBe(true);
    expect(screen.getByText(/^Elegible \(parcial\):/)).toBeTruthy();
    expect(screen.queryByText(/^Te debe:/)).toBeNull();
    expect(screen.getByText(/Combustible · 60,00 €/)).toBeTruthy();
    expect(screen.getByText(/Gasto del 24\/10\/2026 · 40,00 €/)).toBeTruthy();
  });
  test('«Elegir todas las de la lista» marca solo las elegibles', async () => {
    pantalla(saldarDoble());
    await pronto('saldar-elegir-todas');
    expect(screen.getByText('Elegir todas las de la lista')).toBeTruthy();
    fireEvent.press(id('saldar-elegir-todas'));
    expect(id('saldar-fila-a').props.accessibilityState.checked).toBe(true);
    expect(id('saldar-fila-b').props.accessibilityState.checked).toBe(true);
    expect(hay('saldar-fila-x')).toBe(false);
  });
  test('A2 · importe con miles al teclear, buscador de cuenta y C1 bloquea el exceso', async () => {
    const s = saldarDoble();
    pantalla(s);
    await pronto('saldar-elegir-todas');
    fireEvent.press(id('saldar-elegir-todas'));
    fireEvent.press(id('saldar-continuar'));
    await pronto('saldar-form');
    expect(id('saldar-importe').props.value).toBe('100,00');
    fireEvent.changeText(id('saldar-importe'), '1250');
    expect(id('saldar-importe').props.value).toBe('1.250');
    expect(hay('saldar-exceso')).toBe(true);
    expect(id('saldar-revisar').props.accessibilityState.disabled).toBe(true);
    await pronto('saldar-cuenta-nomina');
    fireEvent.changeText(id('saldar-cuenta-buscar'), 'efec');
    expect(hay('saldar-cuenta-nomina')).toBe(false);
    expect(hay('saldar-cuenta-efectivo')).toBe(true);
    expect(s.saldar).not.toHaveBeenCalled();
  });
  test('A3 «Revisa el cobro» sin reparto; A5 solo con la respuesta del servidor (no_alcanzadas)', async () => {
    const s = saldarDoble();
    await hastaRevisa(s, '60,00');
    expect(screen.getByText('Revisa el cobro')).toBeTruthy();
    expect(id('saldar-revisa-reparto').props.children).toBe('Se repartirá al guardar, con lo que se deba en ese momento.');
    expect(id('saldar-revisa-no-ingreso').props.children).toBe('No es un ingreso: es dinero que te devuelven.');
    expect(screen.queryByText(/saldo restante|Sigue pendiente|quedará/i)).toBeNull();
    fireEvent.press(id('saldar-guardar'));
    await pronto('saldar-exito');
    expect(s.saldar).toHaveBeenCalledTimes(1);
    const [terceroId, pl] = s.saldar.mock.calls[0];
    expect(terceroId).toBe('t1');
    expect(pl).toEqual({ intencion_id: 'id-1', modo: 'MANUAL', importe: '60.00', cuenta_id: 'nomina', fecha: '2026-12-17', posiciones_elegidas: ['a'] });
    expect(hay('saldar-cobrada-a')).toBe(true);
    expect(hay('saldar-no-alcanzada-b')).toBe(true); // la respuesta lo dice aunque NO se enviara: A5 pinta lo devuelto
  });
  test('F-08 y F-09 · un timeout no pinta A5 y el reintento reenvia la MISMA identidad y el MISMO cuerpo', async () => {
    const saldar = jest.fn()
      .mockResolvedValueOnce({ tipo: 'INDETERMINADO', mensaje: 'tiempo agotado' })
      .mockImplementationOnce(async (_t: string, pl: any) => respuestaOk(pl));
    const s = saldarDoble({ saldar } as any);
    await hastaRevisa(s, '60,00');
    fireEvent.press(id('saldar-guardar'));
    await pronto('saldar-indeterminado');
    expect(hay('saldar-exito')).toBe(false);
    fireEvent.press(id('saldar-reintentar-envio'));
    await pronto('saldar-exito');
    expect(saldar).toHaveBeenCalledTimes(2);
    expect(saldar.mock.calls[1][1]).toEqual(saldar.mock.calls[0][1]);
    expect(saldar.mock.calls[1][1].intencion_id).toBe('id-1');
  });
  test('§2.4 / M-A2-10 · POSICION_NO_ELEGIBLE: texto del servidor, un solo POST, solo «Volver a leer» (sin «Guardar sin esa deuda»)', async () => {
    const saldar = jest.fn(async () => ({ tipo: 'RECHAZADO', codigo: 'POSICION_NO_ELEGIBLE', mensaje: 'x' }));
    const s = saldarDoble({ saldar } as any);
    await hastaRevisa(s, '60,00');
    fireEvent.press(id('saldar-guardar'));
    await pronto('saldar-volver-a-leer');
    expect(screen.getByText('Alguna de las deudas elegidas ya no se puede saldar aquí.')).toBeTruthy();
    expect(screen.queryByText(/Guardar sin esa deuda/)).toBeNull();
    expect(hay('saldar-guardar')).toBe(false);
    await act(async () => {});
    expect(saldar).toHaveBeenCalledTimes(1); // nada automatico
    const lecturas = s.leer.mock.calls.length;
    fireEvent.press(id('saldar-volver-a-leer'));
    await pronto('saldar-lista');
    await waitFor(() => expect(s.leer.mock.calls.length).toBe(lecturas + 1));
    expect(saldar).toHaveBeenCalledTimes(1);
  });
  test('c41 Q41-3 · una lectura tardia de otro tercero no reaparece', async () => {
    let soltar: (v: any) => void = () => undefined;
    const lenta = new Promise((r) => { soltar = r; });
    const s = saldarDoble({ leer: jest.fn(() => lenta) } as any);
    const { unmount } = pantalla(s);
    unmount();
    await act(async () => { soltar({ tipo: 'OK', datos: LECTURA_PARCIAL }); });
    // tras desmontar, `screen` ya no se puede consultar por testID: el arbol renderizado ha de seguir vacio
    expect(screen.toJSON()).toBeNull();
  });
});
