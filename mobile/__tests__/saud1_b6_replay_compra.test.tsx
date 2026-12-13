// ============================================================
// GAPTO MOBILE 2027
// Fichero: saud1_b6_replay_compra.test.tsx
// Ruta: mobile/__tests__/saud1_b6_replay_compra.test.tsx
// Descripción: F06 TU-F06 S-AUD-1 fase 1 · B6 (E-2c de la enmienda B2 v1.2, AJ-C25-13, STOP-17 y AJ-C33-12), sin cambio de producto. El servidor responde al replay de una compra YA confirmada con el 500 real de `errores_http` (VIOLACION_INVARIANTE_FISICA, «Error interno. No se ha confirmado el registro.», reintentable false); aquí ese cuerpo llega por el cliente HTTP REAL (`crearClientePatrimonio` con un fetch doble), así que se prueba la clasificación de `crearLlamada` y la pantalla. Oráculos: ninguna pantalla muestra el texto falso del servidor ni invita a repetir una compra que puede estar confirmada; todos los envíos conservan la MISMA intención (ninguna segunda intención económica). Rojas donde hoy se induce a repetir (C-COMPRA-03: `TEXTO_INDETERMINADO_COMPRA`, «… antes de repetirla»).
// Versión: 0.1.0 (F06 TU-F06 S-AUD-1 fase 1 · B6; mandato consolidado S-AUD-1 v1.0, dictamen 33 AJ-C33-12/14)
// Versión: 0.1.1 (S-AUD-1 fase 1 · B6): se retira el recuento de llamadas a `nuevoId` como medida de intenciones (error de la prueba: `useRef(p.nuevoId())` lo llama en cada render); la intención se mide en la red. Oráculos sin cambio.
// ============================================================
import './tiempos_rn';
import { act, fireEvent, render, screen, waitFor } from '@testing-library/react-native';
import React from 'react';
import { SafeAreaProvider } from 'react-native-safe-area-context';

import type { ClienteApi, Respuesta } from '../src/api/cliente';
import { crearClientePatrimonio } from '../src/api/patrimonio';
import type { ClientePatrimonio, ParteEnFecha } from '../src/api/patrimonio';
import type { VistaPropiedad } from '../src/api/propiedades';
import { COMPROBACIONES_COMPRA } from '../src/domain/compra';
import { CompraScreen, GastoCompraScreen } from '../src/screens/CompraScreen';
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
/** Cuerpo EXACTO del 500 de replay hoy (`errores_http.traducir_error_motor`, l. 351-355). */
const CUERPO_500_REPLAY = { codigo: 'VIOLACION_INVARIANTE_FISICA', mensaje: 'Error interno. No se ha confirmado el registro.', reintentable: false };
const FALSO = /No se ha confirmado el registro/;
/** Invitaciones a repetir (no cuenta «No la repitas», que es lo contrario). */
const INVITA_A_REPETIR = /(antes de repetir|puedes reintentar|vuelve a intentar|int[ée]ntalo de nuevo|rep[ií]tel[ao]|repetir la compra)/i;

function vista(p: Partial<VistaPropiedad> = {}): VistaPropiedad {
  return {
    id: 'p1', nombre: 'Piso Ejemplo', enabled: true, row_version: 1, tipo_propiedad: 'VIVIENDA', fecha_adquisicion: '2026-03-20', superficie_m2: null,
    superficie_construida_m2: null, habitaciones: null, banos: null, tiene_garaje: null, tiene_trastero: null, referencia_catastral: null,
    incluir_en_rentabilidad: true, notas: null, fecha_consulta: '2026-10-10',
    titularidad: { modo: 'COMPARTIDA', desde: '2026-03-20', partes: [
      { actor_id: YO, yo: true, tercero_id: null, nombre: null, porcentaje: '60.0000' },
      { actor_id: ANA, yo: false, tercero_id: 't-ana', nombre: 'Ana', porcentaje: '40.0000' }] },
    cambio_programado: null, valor_estimado: null, referencia_fiscal: null, valor_compra: null, cuota_segun_titularidad: null, valoraciones: [], ...p,
  } as VistaPropiedad;
}

const METRICAS = { frame: { x: 0, y: 0, width: 393, height: 852 }, insets: { top: 59, left: 0, right: 0, bottom: 34 } };
let n = 0;
// `useRef(p.nuevoId())` evalúa el argumento en cada render: el número de llamadas a nuevoId NO mide intenciones; la
// intención se comprueba en lo que sale por la red (cuerpo y cabecera X-Gapto-Intencion-Id).
const nuevoId = () => `00000000-0000-4000-8000-${String(++n).padStart(12, '0')}`;
const pulsar = async (id: string) => act(async () => fireEvent.press(screen.getByTestId(id)));
const escribir = async (id: string, t: string) => act(async () => fireEvent.changeText(screen.getByTestId(id), t));
const cliente = () => ({ cuentasElegibles: jest.fn(async () => ok({ operacion: 'GASTO', cuentas: [{ cuenta_id: C1, nombre: 'Cuenta Nómina', moneda: 'EUR' }] })) }) as unknown as ClienteApi;

/** Escrituras de la compra por el cliente HTTP REAL contra un servidor que responde SIEMPRE el 500 de replay. */
function servidorReplay500() {
  const enviados: { ruta: string; cuerpo: any; intencionCabecera: string | undefined }[] = [];
  const f = jest.fn(async (url: string, init: RequestInit) => {
    const cab = init.headers as Record<string, string>;
    enviados.push({ ruta: url, cuerpo: JSON.parse(String(init.body)), intencionCabecera: cab['X-Gapto-Intencion-Id'] });
    return { ok: false, status: 500, json: async () => CUERPO_500_REPLAY } as unknown as Response;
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

function textosVisibles(): string {
  const caja = screen.queryByTestId('compra-aviso') ?? screen.queryByTestId('compra03-aviso');
  if (!caja) return '';
  const out: string[] = [];
  const rec = (x: any) => {
    if (x == null) return;
    if (typeof x === 'string') return void out.push(x);
    if (Array.isArray(x)) return x.forEach(rec);
    if (x.props) rec(x.props.children);
    if (x.children) rec(x.children);
  };
  rec(caja);
  return out.join(' ');
}

async function compraHastaResumen(srv: ReturnType<typeof servidorReplay500>) {
  render(
    <SafeAreaProvider initialMetrics={METRICAS}>
      <ProveedorTema forzar="light">
        <CompraScreen cliente={cliente()} patrimonio={srv.api} vista={vista()} nuevoId={nuevoId} ahora={AHORA} onCerrar={jest.fn()} onRecargar={jest.fn()} />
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
}

async function gastoPosteriorListo(srv: ReturnType<typeof servidorReplay500>) {
  render(
    <SafeAreaProvider initialMetrics={METRICAS}>
      <ProveedorTema forzar="light">
        <GastoCompraScreen cliente={cliente()} patrimonio={srv.api} vista={vista()} nuevoId={nuevoId} ahora={AHORA} onCerrar={jest.fn()} onRecargar={jest.fn()} />
      </ProveedorTema>
    </SafeAreaProvider>,
  );
  await escribir('compra03-fecha', '02/04/2026');
  await escribir('compra03-importe', '400');
  await pulsar(`compra03-cuenta-${C1}`);
  await escribir('compra03-pago', '02/04/2026');
  await waitFor(() => screen.getByTestId('compra03-atr-titularidad'));
  await pulsar('compra03-atr-titularidad');
}

const unaSolaIntencion = (srv: ReturnType<typeof servidorReplay500>) => {
  const ids = new Set(srv.enviados.map((x) => x.cuerpo.intencion_id));
  expect(ids.size).toBe(1);
  for (const x of srv.enviados) expect(x.intencionCabecera).toBe(x.cuerpo.intencion_id);
  for (const x of srv.enviados) expect(x.cuerpo).toEqual(srv.enviados[0].cuerpo);           // mismo contenido: replay, no compra nueva
};

// ================================================================== C-COMPRA-01 (CompraScreen)
describe('CompraScreen ante el 500 de replay de una compra confirmada (E-2c, AJ-C25-13)', () => {
  test('no muestra el texto falso del servidor ni invita a repetir; todos los envíos con la MISMA intención', async () => {
    const srv = servidorReplay500();
    await compraHastaResumen(srv);
    await pulsar('compra-guardar');
    await waitFor(() => expect(screen.getByTestId('compra-aviso')).toBeTruthy());
    const texto = textosVisibles();
    expect(texto).not.toMatch(FALSO);
    expect(texto).not.toMatch(INVITA_A_REPETIR);
    expect(srv.enviados).toHaveLength(1 + COMPROBACIONES_COMPRA);                            // sin reintento ilimitado
    unaSolaIntencion(srv);
    expect(screen.queryByTestId('compra-hecho')).toBeNull();
  });

  test('pulsar «Registrar» otra vez, o volver a un paso y regresar, no crea una segunda intención económica', async () => {
    const srv = servidorReplay500();
    await compraHastaResumen(srv);
    await pulsar('compra-guardar');
    await waitFor(() => expect(screen.getByTestId('compra-aviso')).toBeTruthy());
    await pulsar('compra-guardar');
    await waitFor(() => expect(srv.enviados).toHaveLength(2 * (1 + COMPROBACIONES_COMPRA)));
    await pulsar('compra-atras');
    await pulsar('compra-continuar');
    await pulsar('compra-guardar');
    await waitFor(() => expect(srv.enviados).toHaveLength(3 * (1 + COMPROBACIONES_COMPRA)));
    unaSolaIntencion(srv);
    expect(textosVisibles()).not.toMatch(INVITA_A_REPETIR);
  });
});

// ================================================================== C-COMPRA-03 (GastoCompraScreen)
describe('Gasto de la compra ante el 500 de replay de un gasto confirmado (E-2c, AJ-C25-13)', () => {
  test('no invita a repetir un gasto que puede estar confirmado (ROJA hoy: «… antes de repetirla»)', async () => {
    const srv = servidorReplay500();
    await gastoPosteriorListo(srv);
    await pulsar('compra03-guardar');
    await waitFor(() => expect(screen.getByTestId('compra03-aviso')).toBeTruthy());
    const texto = textosVisibles();
    expect(texto).not.toMatch(FALSO);
    expect(texto).not.toMatch(INVITA_A_REPETIR);
  });

  test('el reenvío conserva la MISMA intención (ninguna segunda intención económica)', async () => {
    const srv = servidorReplay500();
    await gastoPosteriorListo(srv);
    await pulsar('compra03-guardar');
    await waitFor(() => expect(screen.getByTestId('compra03-aviso')).toBeTruthy());
    await pulsar('compra03-guardar');
    await waitFor(() => expect(srv.enviados).toHaveLength(2));
    unaSolaIntencion(srv);
  });
});
