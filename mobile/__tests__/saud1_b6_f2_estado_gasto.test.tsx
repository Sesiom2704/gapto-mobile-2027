// ============================================================
// GAPTO MOBILE 2027
// Fichero: saud1_b6_f2_estado_gasto.test.tsx
// Ruta: mobile/__tests__/saud1_b6_f2_estado_gasto.test.tsx
// Descripción: F06 TU-F06 S-AUD-1 fase 2 · B6 (decisión 13q-2, STOP-B6-S1; 13p-4 extendido a C-COMPRA-03). Oráculos NUEVOS del gasto de la compra (el de la fase 1, `saud1_b6_replay_compra`, no se toca). Por el cliente HTTP REAL: ante CONFIRMADA, texto propio de gasto que dice que consta registrado; ante INDETERMINADA o sin estado, texto de gasto sin confirmar; nunca «compra» ni invitación a repetir; «Ver en Actividad»; el reenvío conserva la MISMA intención.
// Versión: 0.1.0 (F06 TU-F06 S-AUD-1 fase 2 · B6; decisión 13q-2)
// ============================================================
import './tiempos_rn';
import { act, fireEvent, render, screen, waitFor } from '@testing-library/react-native';
import React from 'react';
import { SafeAreaProvider } from 'react-native-safe-area-context';

import type { ClienteApi, Respuesta } from '../src/api/cliente';
import { crearClientePatrimonio } from '../src/api/patrimonio';
import type { ClientePatrimonio, ParteEnFecha } from '../src/api/patrimonio';
import type { VistaPropiedad } from '../src/api/propiedades';
import { TEXTO_GASTO_CONFIRMADO_SIN_RESPUESTA, TEXTO_GASTO_SIN_CONFIRMAR } from '../src/domain/compra';
import { GastoCompraScreen } from '../src/screens/CompraScreen';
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
  mensaje: 'El gasto de la compra está registrado, pero ahora no se puede calcular tu parte de la salida de dinero. No se ha podido reconstruir la respuesta: no lo repitas.' };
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
  const caja = screen.queryByTestId('compra03-aviso');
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

const COMPRA = /compra/i;

async function guardarGasto(srv: ReturnType<typeof servidor>, onIrActividad?: () => void) {
  render(
    <SafeAreaProvider initialMetrics={METRICAS}>
      <ProveedorTema forzar="light">
        <GastoCompraScreen cliente={cliente()} patrimonio={srv.api} vista={vista()} nuevoId={nuevoId} ahora={AHORA} onCerrar={jest.fn()} onRecargar={jest.fn()}
          onIrActividad={onIrActividad} />
      </ProveedorTema>
    </SafeAreaProvider>,
  );
  await escribir('compra03-fecha', '02/04/2026');
  await escribir('compra03-importe', '400');
  await pulsar(`compra03-cuenta-${C1}`);
  await escribir('compra03-pago', '02/04/2026');
  await waitFor(() => screen.getByTestId('compra03-atr-titularidad'));
  await pulsar('compra03-atr-titularidad');
  await pulsar('compra03-guardar');
  await waitFor(() => expect(screen.getByTestId('compra03-aviso')).toBeTruthy());
}

describe('GastoCompraScreen ante el estado de la operación (13q-2, 13p-4 en C-COMPRA-03)', () => {
  test('CONFIRMADA: texto de gasto que consta registrado, sin «compra» ni invitación a repetir, y lleva a Actividad', async () => {
    const srv = servidor(CONFIRMADA);
    const ir = jest.fn();
    await guardarGasto(srv, ir);
    const t = textoAviso();
    expect(t).toBe(TEXTO_GASTO_CONFIRMADO_SIN_RESPUESTA);
    expect(t).toMatch(/consta registrado/);
    expect(t).not.toMatch(COMPRA);
    expect(t).not.toMatch(FALSO);
    expect(t).not.toMatch(INVITA_A_REPETIR);
    await pulsar('compra03-ver-actividad');
    expect(ir).toHaveBeenCalledTimes(1);
  });

  test('INDETERMINADA: texto de gasto sin confirmar, sin «compra» ni invitación a repetir; el reenvío conserva la intención', async () => {
    const srv = servidor(INDETERMINADA);
    await guardarGasto(srv, jest.fn());
    const t = textoAviso();
    expect(t).toBe(TEXTO_GASTO_SIN_CONFIRMAR);
    expect(t).not.toMatch(COMPRA);
    expect(t).not.toMatch(INVITA_A_REPETIR);
    expect(screen.getByTestId('compra03-ver-actividad')).toBeTruthy();
    await pulsar('compra03-guardar');
    await waitFor(() => expect(srv.enviados).toHaveLength(2));
    expect(new Set(srv.enviados.map((x) => x.intencion_id)).size).toBe(1);
  });

  test('sin estado (otro 5xx): también texto de gasto sin confirmar, no el de la compra', async () => {
    const srv = servidor(SIN_ESTADO);
    await guardarGasto(srv);
    expect(textoAviso()).toBe(TEXTO_GASTO_SIN_CONFIRMAR);
    expect(screen.queryByTestId('compra03-ver-actividad')).toBeNull();
  });
});
