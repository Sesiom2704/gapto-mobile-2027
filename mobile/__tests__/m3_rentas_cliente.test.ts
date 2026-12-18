// ============================================================
// GAPTO MOBILE 2027
// Fichero: m3_rentas_cliente.test.ts
// Ruta: mobile/__tests__/m3_rentas_cliente.test.ts
// Descripción: F06-04a M3 · cliente HTTP de rentas (`src/api/rentas.ts`) y sonda (`src/state/rentasApp.ts`). Sonda: solo un 200 `{rentas: true}` da DISPONIBLE; 404, otro cuerpo o fallo de red, NO disponible (§9.7). Cobro: un 404 SIN `codigo` (ruta inexistente con el flag apagado) es el rechazo `RUTA_NO_DISPONIBLE`, nunca INDETERMINADO (§9.7.5); un 404 tipado pasa tal cual; en las demás rutas un 404 sin `codigo` sigue siendo INDETERMINADO (clasificación vigente). Rutas, métodos, cuerpo y cabecera `X-Gapto-Intencion-Id` de W1–W6.
// Versión: 0.1.0 (F06-04a M3 (mandato 0e9c3045…, contrato v0.4 cc3e8185…))
// ============================================================

import { crearClienteRentas } from '../src/api/rentas';
import { SondaRentas } from '../src/state/rentasApp';

type Llamada = { url: string; init: RequestInit };
function servidor(responder: (l: Llamada) => { status: number; cuerpo: unknown } | 'RED') {
  const llamadas: Llamada[] = [];
  const f = (async (url: string, init: RequestInit) => {
    const l = { url, init };
    llamadas.push(l);
    const r = responder(l);
    if (r === 'RED') throw new Error('red');
    return { ok: r.status >= 200 && r.status < 300, status: r.status, json: async () => r.cuerpo };
  }) as unknown as typeof fetch;
  return { llamadas, cliente: crearClienteRentas({ baseUrl: 'http://pc', token: 't', timeoutMs: 1000 }, f) };
}
const NO_EXISTE = { status: 404, cuerpo: { detail: 'Not Found' } };
const COBRO = { intencion_id: 'i-1', contrato_id: 'c', prevision_id: 'p', prevision_row_version: 3, cuenta_id: 'k', fecha_cobro: '2026-12-07', importe: '561.00', obligaciones: [] };

describe('sonda (§9.7)', () => {
  test('200 {rentas: true} → disponible; 404, otro cuerpo o red → no', async () => {
    expect(await servidor(() => ({ status: 200, cuerpo: { rentas: true } })).cliente.sonda()).toBe(true);
    expect(await servidor(() => NO_EXISTE).cliente.sonda()).toBe(false);
    expect(await servidor(() => ({ status: 200, cuerpo: { rentas: false } })).cliente.sonda()).toBe(false);
    expect(await servidor(() => 'RED').cliente.sonda()).toBe(false);
    const s = servidor(() => ({ status: 200, cuerpo: { rentas: true } }));
    await s.cliente.sonda();
    expect(s.llamadas[0].url).toBe('http://pc/v1/alquileres/estado');
  });
  test('SondaRentas: DESCONOCIDO hasta saberlo, una sola consulta a la vez', async () => {
    let n = 0;
    const s = new SondaRentas({ sonda: async () => (n += 1) > 0 });
    expect(s.estado()).toBe('DESCONOCIDO');
    await Promise.all([s.comprobar(), s.comprobar()]);
    expect(n).toBe(1);
    expect(s.estado()).toBe('DISPONIBLE');
    const fallo = new SondaRentas({ sonda: async () => { throw new Error('x'); } });
    expect(await fallo.comprobar()).toBe('NO_DISPONIBLE');
  });
});

describe('§9.7.5 · ruta inexistente del cobro', () => {
  test('404 sin codigo en el cobro → RECHAZADO RUTA_NO_DISPONIBLE («No disponible»)', async () => {
    const s = servidor(() => NO_EXISTE);
    expect(await s.cliente.cobrar(COBRO)).toMatchObject({ tipo: 'RECHAZADO', codigo: 'RUTA_NO_DISPONIBLE', mensaje: 'No disponible' });
  });
  test('404 tipado en el cobro pasa tal cual', async () => {
    const s = servidor(() => ({ status: 404, cuerpo: { codigo: 'AGREGADO_NO_ENCONTRADO', mensaje: 'No encontrado.', reintentable: false } }));
    expect(await s.cliente.cobrar(COBRO)).toMatchObject({ tipo: 'RECHAZADO', codigo: 'AGREGADO_NO_ENCONTRADO' });
  });
  test('5xx y red en el cobro siguen siendo INDETERMINADO (resultado desconocido)', async () => {
    expect((await servidor(() => ({ status: 503, cuerpo: null })).cliente.cobrar(COBRO)).tipo).toBe('INDETERMINADO');
    expect((await servidor(() => 'RED').cliente.cobrar(COBRO)).tipo).toBe('INDETERMINADO');
  });
  test('en las demás rutas un 404 sin codigo sigue siendo INDETERMINADO (sin cambio de clasificación)', async () => {
    const s = servidor(() => NO_EXISTE);
    expect((await s.cliente.terminar({ intencion_id: 'i', contrato_id: 'c', fecha_fin_real: '2026-11-30', motivo: 'm', confirmada: true })).tipo).toBe('INDETERMINADO');
    expect((await s.cliente.renta('c')).tipo).toBe('INDETERMINADO');
  });
});

describe('rutas y cabeceras de W1–W6 y lecturas', () => {
  test('cada ruta con su método, cuerpo y la intención en la cabecera', async () => {
    const s = servidor(() => ({ status: 200, cuerpo: {} }));
    await s.cliente.cobrar(COBRO);
    await s.cliente.altaRenta('c 1', { intencion_id: 'i-a', importe: '561.00' });
    await s.cliente.perdonar({ intencion_id: 'i-p', contrato_id: 'c', prevision_id: 'p', prevision_row_version: 1, motivo: 'm' });
    await s.cliente.prorrogar({ intencion_id: 'i-r', contrato_id: 'c', nueva_fecha_fin: '2028-06-30', motivo: 'm' });
    await s.cliente.terminar({ intencion_id: 'i-t', contrato_id: 'c', fecha_fin_real: '2026-11-30', motivo: 'm', confirmada: true });
    await s.cliente.renta('c');
    await s.cliente.admisionCobro('p');
    await s.cliente.tareas();
    await s.cliente.repartoCuenta('k', '2026-12-07');
    expect(s.llamadas.map((l) => `${l.init.method} ${l.url.replace('http://pc', '')}`)).toEqual([
      'POST /v1/alquileres/cobro', 'POST /v1/contratos/c%201/renta', 'POST /v1/alquileres/perdon', 'POST /v1/alquileres/prorroga', 'POST /v1/alquileres/terminacion',
      'GET /v1/contratos/c/renta', 'GET /v1/previsiones/p/cobro-renta/admision', 'GET /v1/alquileres/tareas', 'GET /v1/cuentas/k/reparto?fecha=2026-12-07',
    ]);
    const cab = (i: number) => (s.llamadas[i].init.headers as Record<string, string>)['X-Gapto-Intencion-Id'];
    expect([cab(0), cab(1), cab(2), cab(3), cab(4), cab(5)]).toEqual(['i-1', 'i-a', 'i-p', 'i-r', 'i-t', undefined]);
    expect(JSON.parse(String(s.llamadas[0].init.body))).toEqual(COBRO);
  });
});
