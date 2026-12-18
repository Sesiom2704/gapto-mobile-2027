// ============================================================
// GAPTO MOBILE 2027
// Fichero: saud1_b6_f2_estado_compra.test.tsx
// Ruta: mobile/__tests__/saud1_b6_f2_estado_compra.test.tsx
// Descripción: F06 TU-F06 S-AUD-1 fase 2 · B6 (STOP-17, AJ-C33-12; decisión 13p-4; E-2c y AJ-C25-13). Oráculos NUEVOS de la corrección del cliente (los de la fase 1, `saud1_b6_replay_compra`, no se tocan). Por el cliente HTTP REAL (`crearClientePatrimonio` con un fetch doble): el 5xx con `estado_operacion` llega como INDETERMINADO con `estado`; CompraScreen ante CONFIRMADA muestra que la compra consta registrada, no la reenvía ni invita a repetirla y ofrece «Ver en Actividad»; ante INDETERMINADA (o sin estado) conserva la comprobación con la MISMA intención, no invita a repetir y ofrece «Ver en Actividad». `estadoOperacion` solo lee estados válidos de un 5xx.
// Versión: 0.1.0 (F06 TU-F06 S-AUD-1 fase 2 · B6; mandato consolidado S-AUD-1 v1.0, decisión 13p-4)
// ============================================================
import './tiempos_rn';
import { act, fireEvent, render, screen, waitFor } from '@testing-library/react-native';
import React from 'react';
import { SafeAreaProvider } from 'react-native-safe-area-context';

import { estadoOperacion } from '../src/api/cliente';
import type { ClienteApi, Respuesta } from '../src/api/cliente';
import { crearClientePatrimonio } from '../src/api/patrimonio';
import type { ClientePatrimonio, ParteEnFecha } from '../src/api/patrimonio';
import type { VistaPropiedad } from '../src/api/propiedades';
import { COMPROBACIONES_COMPRA, TEXTO_COMPRA_CONFIRMADA_SIN_RESPUESTA, TEXTO_COMPRA_SIN_CONFIRMAR } from '../src/domain/compra';
import { CompraScreen } from '../src/screens/CompraScreen';
import { ProveedorTema } from '../src/theme/tema';

const YO = 'f0000000-0000-4000-8000-0000000000ff';
const ANA = 'a0000000-0000-4000-8000-0000000000a1';
const C1 = 'c0000000-0000-4000-8000-0000000000c1';
const AHORA = () => new Date(2026, 9, 10, 10);
const ok = <T,>(datos: T) => ({ tipo: 'OK', datos }) as Respuesta<T>;
const PARTES: ParteEnFecha[] = [
  { actor_id: ANA, porcentaje: '40.0000', yo: false, tercero_id: 't-ana', nombre: 'Ana' },
  { actor_id: YO, porcentaje: '60.0000', yo: true, tercero_id: null, nombre: null },
];
const base = { codigo: 'VIOLACION_INVARIANTE_FISICA', reintentable: false };
const CONFIRMADA = { ...base, estado_operacion: 'CONFIRMADA',
  mensaje: 'La compra está registrada, pero ahora no se puede calcular tu parte de la salida de dinero. No se ha podido reconstruir la respuesta: no la repitas.' };
const INDETERMINADA = { ...base, estado_operacion: 'INDETERMINADA', mensaje: 'Error interno. No se ha podido confirmar si se ha registrado: no lo repitas.' };
const SIN_ESTADO = { ...base, mensaje: 'Error interno. No se ha confirmado el registro.' };
const INVITA_A_REPETIR = /(antes de repetir|puedes reintentar|vuelve a intentar|int[ée]ntalo de nuevo|rep[ií]tel[ao]|repetir la compra)/i;
const FALSO = /No se ha confirmado el registro/;

function vista(): VistaPropiedad {
  return {
    id: 'p1', nombre: 'Piso Ejemplo', enabled: true, row_version: 1, tipo_propiedad: 'VIVIENDA', fecha_adquisicion: '2026-03-20', superficie_m2: null,
    superficie_construida_m2: null, habitaciones: null, banos: null, tiene_garaje: null, tiene_trastero: null, referencia_catastral: null,
    incluir_en_rentabilidad: true, notas: null, fecha_consulta: '2026-10-10',
    titularidad: { modo: 'COMPARTIDA', desde: '2026-03-20', partes: [
      { actor_id: YO, yo: true, tercero_id: null, nombre: null, porcentaje: '60.0000' },
      { actor_id: ANA, yo: false, tercero_id: 't-ana', nombre: 'Ana', porcentaje: '40.0000' }] },
    cambio_programado: null, valor_estimado: null, referencia_fiscal: null, valor_compra: null, cuota_segun_titularidad: null, valoraciones: [],
  } as VistaPropiedad;
}

const METRICAS = { frame: { x: 0, y: 0, width: 393, height: 852 }, insets: { top: 59, left: 0, right: 0, bottom: 34 } };
let n = 0;
const nuevoId = () => `00000000-0000-4000-8000-${String(++n).padStart(12, '0')}`;
const pulsar = async (id: string) => act(async () => fireEvent.press(screen.getByTestId(id)));
const escribir = async (id: string, t: string) => act(async () => fireEvent.changeText(screen.getByTestId(id), t));
const cliente = () => ({ cuentasElegibles: jest.fn(async () => ok({ operacion: 'GASTO', cuentas: [{ cuenta_id: C1, nombre: 'Cuenta Nómina', moneda: 'EUR' }] })) }) as unknown as ClienteApi;

function servidor(cuerpo500: object) {
  const enviados: any[] = [];
  const f = jest.fn(async (_url: string, init: RequestInit) => {
    enviados.push(JSON.parse(String(init.body)));
    return { ok: false, status: 500, json: async () => cuerpo500 } as unknown as Response;
  });
  const real = crearClientePatrimonio({ baseUrl: 'http://x', token: 't', timeoutMs: 10000 } as any, f as unknown as typeof fetch);
  const api: ClientePatrimonio = {
    registrarCompra: real.registrarCompra,
    gastoCompraPosterior: real.gastoCompraPosterior,
    leerCoste: jest.fn(async () => ok({ coste: null as any })),
    titularidadEnFecha: jest.fn(async (_id, fecha) => ok({ fecha, partes: fecha >= '2026-03-20' ? PARTES : [] })),
  };
  return { api, enviados };
}

function textoAviso(): string {
  const caja = screen.queryByTestId('compra-aviso');
  const out: string[] = [];
  const rec = (x: any) => {
    if (x == null) return;
    if (typeof x === 'string') return void out.push(x);
    if (Array.isArray(x)) return x.forEach(rec);
    if (x.props) rec(x.props.children);
  };
  rec(caja);
  return out.join(' ');
}

async function guardarCompra(srv: ReturnType<typeof servidor>, onIrActividad?: () => void) {
  render(
    <SafeAreaProvider initialMetrics={METRICAS}>
      <ProveedorTema forzar="light">
        <CompraScreen cliente={cliente()} patrimonio={srv.api} vista={vista()} nuevoId={nuevoId} ahora={AHORA} onCerrar={jest.fn()} onRecargar={jest.fn()}
          onIrActividad={onIrActividad} />
      </ProveedorTema>
    </SafeAreaProvider>,
  );
  await escribir('compra-precio', '1000,00');
  await escribir('compra-escritura', '20/03/2026');
  await pulsar('compra-continuar');
  await waitFor(() => screen.getByTestId(`compra-pago-0-cuenta-${C1}`));
  await pulsar(`compra-pago-0-cuenta-${C1}`);
  await escribir('compra-pago-0-importe', '1000');
  await pulsar('compra-continuar');
  await pulsar('compra-continuar');
  await waitFor(() => screen.getByTestId('compra-atr-titularidad'));
  await pulsar('compra-atr-titularidad');
  await pulsar('compra-continuar');
  expect(screen.getByTestId('compra-paso-resumen')).toBeTruthy();
  await pulsar('compra-guardar');
  await waitFor(() => expect(screen.getByTestId('compra-aviso')).toBeTruthy());
}

describe('cliente: estado de la operación de un 5xx (13p-4)', () => {
  test('solo un 5xx con un estado válido', () => {
    expect(estadoOperacion(500, CONFIRMADA)).toBe('CONFIRMADA');
    expect(estadoOperacion(500, INDETERMINADA)).toBe('INDETERMINADA');
    expect(estadoOperacion(500, { estado_operacion: 'NO_CONFIRMADA' })).toBe('NO_CONFIRMADA');
    expect(estadoOperacion(503, { estado_operacion: 'INDETERMINADA' })).toBe('INDETERMINADA');
    expect(estadoOperacion(409, CONFIRMADA)).toBeNull();
    expect(estadoOperacion(500, { estado_operacion: 'OTRO' })).toBeNull();
    expect(estadoOperacion(500, SIN_ESTADO)).toBeNull();
    expect(estadoOperacion(500, null)).toBeNull();
  });

  test('registrarCompra entrega INDETERMINADO con `estado`', async () => {
    const srv = servidor(CONFIRMADA);
    const r = await srv.api.registrarCompra('p1', { intencion_id: 'i1' } as any);
    expect(r).toEqual(expect.objectContaining({ tipo: 'INDETERMINADO', estado: 'CONFIRMADA' }));
  });
});

describe('CompraScreen ante el estado de la operación (13p-4, E-2c, AJ-C25-13)', () => {
  test('CONFIRMADA: dice que consta registrada, no la reenvía ni invita a repetirla y lleva a Actividad', async () => {
    const srv = servidor(CONFIRMADA);
    const ir = jest.fn();
    await guardarCompra(srv, ir);
    const t = textoAviso();
    expect(t).toBe(TEXTO_COMPRA_CONFIRMADA_SIN_RESPUESTA);
    expect(t).toMatch(/consta registrada/);
    expect(t).not.toMatch(FALSO);
    expect(t).not.toMatch(INVITA_A_REPETIR);
    expect(srv.enviados).toHaveLength(1);                                                     // sin comprobaciones
    expect(screen.queryByTestId('compra-hecho')).toBeNull();
    await pulsar('compra-ver-actividad');
    expect(ir).toHaveBeenCalledTimes(1);
  });

  test('INDETERMINADA: comprueba con la MISMA intención, no invita a repetir y lleva a Actividad', async () => {
    const srv = servidor(INDETERMINADA);
    const ir = jest.fn();
    await guardarCompra(srv, ir);
    expect(textoAviso()).toBe(TEXTO_COMPRA_SIN_CONFIRMAR);
    expect(textoAviso()).not.toMatch(INVITA_A_REPETIR);
    expect(srv.enviados).toHaveLength(1 + COMPROBACIONES_COMPRA);
    expect(new Set(srv.enviados.map((x) => x.intencion_id)).size).toBe(1);
    await pulsar('compra-ver-actividad');
    expect(ir).toHaveBeenCalledTimes(1);
  });

  test('sin estado (otro 5xx): comportamiento anterior y también «Ver en Actividad»', async () => {
    const srv = servidor(SIN_ESTADO);
    await guardarCompra(srv, jest.fn());
    expect(textoAviso()).toBe(TEXTO_COMPRA_SIN_CONFIRMAR);
    expect(srv.enviados).toHaveLength(1 + COMPROBACIONES_COMPRA);
    expect(screen.getByTestId('compra-ver-actividad')).toBeTruthy();
  });

  test('sin `onIrActividad` no se ofrece el botón', async () => {
    const srv = servidor(CONFIRMADA);
    await guardarCompra(srv);
    expect(textoAviso()).toBe(TEXTO_COMPRA_CONFIRMADA_SIN_RESPUESTA);
    expect(screen.queryByTestId('compra-ver-actividad')).toBeNull();
  });
});
