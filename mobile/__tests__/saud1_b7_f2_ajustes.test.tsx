// ============================================================
// GAPTO MOBILE 2027
// Fichero: saud1_b7_f2_ajustes.test.tsx
// Ruta: mobile/__tests__/saud1_b7_f2_ajustes.test.tsx
// Descripción: S-AUD-1 F2 · B7 (UXF C1) · pruebas de los tres ajustes de la decisión 13p-1 (STOP-19 cerrado con condiciones), lado CLIENTE. (a) el no envío local de `envolverPago` tiene tipo y texto propios: `NO_ENVIADO_LOCAL` (nunca RECHAZADO), sin `codigo` ni `mensaje` del servidor; `PagarCuotaScreen` lo muestra con TEXTO_PAGO_NO_ENVIADO_LOCAL, distinto de todo texto del servidor, y los rechazos del servidor siguen con su texto; el cliente HTTP real nunca devuelve ese tipo. (b) `hecho_id = intencion_id` como contrato: el envoltorio anota el `hecho_id` TAL COMO LO DA el servidor (no lo deduce de la intención); con el cliente REAL sobre un doble de `fetch`, el replay idempotente (hecho = intención) acredita «Cuota N pagada.» y un OK con otro `hecho_id` no, aunque la relectura tenga ese vínculo. (c) `acreditaExito` solo concluye con los campos del servidor: cada campo del servidor (OK.hecho_id, estado, estado_derivado, vínculos, cuota_ref) apaga el éxito por sí solo. La parte de servidor de (b) está en tests/api/test_405.
// Versión: 0.1.0 (S-AUD-1 F2 · B7 · decisión 13p-1)
// ============================================================

import './tiempos_rn';
import { act, fireEvent, render, screen, waitFor } from '@testing-library/react-native';
import React from 'react';
import { AccessibilityInfo } from 'react-native';
import { SafeAreaProvider } from 'react-native-safe-area-context';

import { crearCliente, MSG_SIN_CREDENCIAL, type ClienteApi, type DetallePrevision } from '../src/api/cliente';
import type { PayloadPagoCuota } from '../src/api/hipoteca';
import {
  abrirSesion, acreditaExito, CODIGO_SESION_NO_VIGENTE, envolverPago, TEXTO_NO_SE_PUEDE_ABRIR, TEXTO_PAGO_NO_ENVIADO_LOCAL,
} from '../src/domain/cuota_detalle';
import { TEXTO_INDETERMINADO, textoErrorHipoteca } from '../src/domain/hipoteca';
import { PagarCuotaScreen } from '../src/screens/PagarCuotaScreen';
import { PrevisionDetalleScreen } from '../src/screens/PrevisionDetalleScreen';
import { ProveedorTema } from '../src/theme/tema';

import {
  AHORA, CTA, cuota, cuotaPagada, FID, hip, ID, METRICAS, MOTIVO_CUOTA, MOTIVO_NO_ADMITE, MOTIVO_RENTA, MOTIVO_SIN_IDENTIDAD, MOTIVO_TERMINAL,
  nuevoId, OTRA_FID, ref, reiniciarIds, vinculo,
} from './uxf_c1_fixtures';

jest.mock('expo-font', () => ({ ...jest.requireActual('expo-font'), isLoaded: () => true }));
jest.mock('expo-haptics', () => ({
  impactAsync: jest.fn(() => Promise.resolve()),
  ImpactFeedbackStyle: { Light: 'light', Medium: 'medium', Heavy: 'heavy' },
}));

const BASE = 'http://pc.test';
const CODIGOS_W_HIP_02 = [
  'CUOTA_NO_PENDIENTE', 'CUOTA_ANTERIOR_PENDIENTE', 'VERSION_DESFASADA', 'FECHA_PAGO_INCOHERENTE', 'EXCEDE_SALDO_POSICION', 'CUENTA_DESCONOCIDA',
  'ATRIBUCION_PROPUESTA_DESFASADA', 'OPERACION_NO_PERMITIDA_EN_ESTADO', 'SALDO_PRINCIPAL_INDETERMINADO', 'IDENTIDAD_REUTILIZADA_CON_OTRA_INTENCION',
  'AGREGADO_NO_ENCONTRADO',
];
/** Todo texto que puede venir del servidor o de su clasificación en el cliente. */
const TEXTOS_SERVIDOR = [
  MOTIVO_SIN_IDENTIDAD, MOTIVO_TERMINAL, MOTIVO_NO_ADMITE, MOTIVO_CUOTA, MOTIVO_RENTA, TEXTO_NO_SE_PUEDE_ABRIR, TEXTO_INDETERMINADO,
  ...CODIGOS_W_HIP_02.map((c) => textoErrorHipoteca(c)).filter((t): t is string => t !== null),
];

let anuncios: jest.SpyInstance;
beforeEach(() => {
  reiniciarIds();
  anuncios = jest.spyOn(AccessibilityInfo, 'announceForAccessibility').mockImplementation(() => undefined);
});
afterEach(() => anuncios.mockRestore());

const asentar = async () => {
  for (let i = 0; i < 12; i++) await act(async () => undefined);
};
const pulsar = async (id: string) => {
  await act(async () => {
    fireEvent.press(screen.getByTestId(id));
  });
  await asentar();
};
const textoDe = (n: { props: { children?: unknown } }): string => {
  const plano = (c: unknown): string => (typeof c === 'string' || typeof c === 'number' ? String(c) : Array.isArray(c) ? c.map(plano).join('')
    : c && typeof c === 'object' && 'props' in (c as object) ? plano((c as { props: { children?: unknown } }).props.children) : '');
  return plano(n.props.children);
};

// ------------------------------------------------------------------ doble de fetch bajo el cliente REAL
interface Peticion { url: string; metodo: string; cuerpo: unknown }
const respuesta = (status: number, cuerpo: unknown) => ({ ok: status >= 200 && status < 300, status, json: async () => cuerpo }) as unknown as Response;
function fetchDoble(s: { detalle: (hecho: string | null) => DetallePrevision; pago?: (pl: PayloadPagoCuota, n: number) => { status: number; cuerpo: unknown; hecho: string | null } }) {
  const peticiones: Peticion[] = [];
  let hecho: string | null = null;
  let nPagos = 0;
  const f = jest.fn(async (url: string, init: RequestInit = {}) => {
    const metodo = (init.method ?? 'GET').toUpperCase();
    const cuerpo = init.body ? JSON.parse(String(init.body)) : null;
    peticiones.push({ url, metodo, cuerpo });
    const ruta = url.slice(BASE.length);
    if (metodo === 'GET' && ruta === '/v1/yo') return respuesta(200, { nombre: 'Moisés' });
    if (metodo === 'GET' && ruta === `/v1/previsiones/${ID}`) return respuesta(200, s.detalle(hecho));
    if (metodo === 'GET' && ruta === '/v1/propiedades/p1/hipoteca') return respuesta(200, { hipoteca: hip() });
    if (metodo === 'GET' && ruta.startsWith('/v1/cuentas/elegibles')) {
      return respuesta(200, { operacion: 'PAGAR_GASTO', cuentas: [{ cuenta_id: CTA, nombre: 'Cuenta común', moneda: 'EUR' }] });
    }
    if (metodo === 'POST' && /^\/v1\/hipotecas\/[^/]+\/cuotas\/\d+\/pago$/.test(ruta)) {
      const pl = cuerpo as PayloadPagoCuota;
      const r = s.pago ? s.pago(pl, nPagos++) : { status: 200, cuerpo: { idempotente: false, hecho_id: pl.intencion_id, hipoteca: hip({ cuotas_pagadas: 3 }) }, hecho: pl.intencion_id };
      hecho = r.hecho;
      return respuesta(r.status, r.cuerpo);
    }
    return respuesta(404, { codigo: 'NO_ESPERADA', mensaje: '' });
  });
  return { f, peticiones };
}
const clienteReal = (f: jest.Mock) => crearCliente({ baseUrl: BASE, token: 't', timeoutMs: 5000 }, f as unknown as typeof fetch);
const payload = (): PayloadPagoCuota => ({
  intencion_id: nuevoId(), row_version_esperada: 3, cuenta_id: CTA, fecha_pago: '2026-06-20', atribucion: { propuesta_vista: { partes: [] }, partes: [] },
});

function Pago(p: { cliente: ClienteApi; numero?: number }) {
  const h = hip();
  const q = h.cuotas.find((c) => c.numero === (p.numero ?? 3))!;
  return (
    <SafeAreaProvider initialMetrics={METRICAS}>
      <ProveedorTema forzar="light">
        <PagarCuotaScreen cliente={p.cliente} hipoteca={h} cuota={q} hoyIso="2026-07-10" nuevoId={nuevoId} onCancelar={jest.fn()} onPagada={jest.fn()}
          onRecargar={jest.fn()} />
      </ProveedorTema>
    </SafeAreaProvider>
  );
}
const confirmar = async () => {
  await screen.findByTestId('hip-pago');
  await waitFor(() => expect(screen.getByTestId('hip-pago-confirmar').props.accessibilityState).toMatchObject({ disabled: false }));
  await pulsar('hip-pago-confirmar');
  return textoDe(await screen.findByTestId('hip-pago-aviso'));
};

// ================================================================ (a)
describe('13p-1 (a) · el no envío local tiene tipo y texto propios', () => {
  const casos: [string, (s: ReturnType<typeof abrirSesion>) => void, string, number][] = [
    ['sesión CANCELADA', (s) => { s.estado = 'CANCELADA'; }, FID, 3],
    ['sesión CONSUMIDA', (s) => { s.estado = 'CONSUMIDA'; }, FID, 3],
    ['otra financiación', () => undefined, OTRA_FID, 3],
    ['otro número', () => undefined, FID, 4],
  ];
  test.each(casos)('[a-tipo] %s: NO_ENVIADO_LOCAL exacto, sin codigo ni mensaje del servidor', async (_n, preparar, f, numero) => {
    const { f: fetch_, peticiones } = fetchDoble({ detalle: () => cuota() });
    const s = abrirSesion('s1', ID, ref(), 'Moisés', 'a1');
    preparar(s);
    const r = await envolverPago(s, clienteReal(fetch_)).pagarCuotaHipoteca!(f, numero, payload());
    expect(r).toEqual({ tipo: 'NO_ENVIADO_LOCAL', causa: CODIGO_SESION_NO_VIGENTE });
    expect(r.tipo).not.toBe('RECHAZADO');
    expect('codigo' in r || 'mensaje' in r).toBe(false);
    expect(peticiones).toEqual([]);
  });

  test('[a-texto] TEXTO_PAGO_NO_ENVIADO_LOCAL no es ni contiene ningún texto del servidor y no es el aviso sin credencial', () => {
    expect(TEXTO_PAGO_NO_ENVIADO_LOCAL).not.toBe('');
    expect(TEXTOS_SERVIDOR.filter((t) => TEXTO_PAGO_NO_ENVIADO_LOCAL.includes(t) || t.includes(TEXTO_PAGO_NO_ENVIADO_LOCAL))).toEqual([]);
    expect(TEXTO_PAGO_NO_ENVIADO_LOCAL).not.toBe(MSG_SIN_CREDENCIAL);
    expect(TEXTO_PAGO_NO_ENVIADO_LOCAL).toMatch(/no se ha enviado nada/i);
  });

  test.each([['sesión CANCELADA', 3, true], ['otro número', 4, false]])(
    '[a-pantalla] %s: PagarCuotaScreen muestra EXACTAMENTE el texto local', async (_n, numero, cancelar) => {
      const { f, peticiones } = fetchDoble({ detalle: () => cuota() });
      const s = abrirSesion('s1', ID, ref(), 'Moisés', 'a1');
      if (cancelar) s.estado = 'CANCELADA';
      render(<Pago cliente={envolverPago(s, clienteReal(f))} numero={numero} />);
      expect(await confirmar()).toBe(TEXTO_PAGO_NO_ENVIADO_LOCAL);
      expect(peticiones.filter((p) => p.metodo !== 'GET')).toEqual([]);
    });

  test.each([['CUOTA_NO_PENDIENTE', 409], ['CUOTA_ANTERIOR_PENDIENTE', 409], ['FECHA_PAGO_INCOHERENTE', 422]])(
    '[a-servidor] con sesión ABIERTA, el rechazo %s del servidor se sigue mostrando con SU texto, no con el local', async (codigo, status) => {
      const { f } = fetchDoble({ detalle: () => cuota(), pago: () => ({ status, cuerpo: { codigo, mensaje: 'm' }, hecho: null }) });
      const s = abrirSesion('s1', ID, ref(), 'Moisés', 'a1');
      render(<Pago cliente={envolverPago(s, clienteReal(f))} />);
      const aviso = await confirmar();
      expect(aviso).toBe(textoErrorHipoteca(codigo));
      expect(aviso).not.toBe(TEXTO_PAGO_NO_ENVIADO_LOCAL);
    });

  test('[a-real] el cliente HTTP real nunca devuelve NO_ENVIADO_LOCAL (200, 409, 500, red caída)', async () => {
    const tipos: string[] = [];
    for (const r of [respuesta(200, { idempotente: false, hecho_id: 'x', hipoteca: hip() }), respuesta(409, { codigo: 'CUOTA_NO_PENDIENTE', mensaje: '' }),
      respuesta(500, { codigo: 'INTERNO', mensaje: '' })]) {
      tipos.push((await clienteReal(jest.fn(async () => r)).pagarCuotaHipoteca!(FID, 3, payload())).tipo);
    }
    tipos.push((await clienteReal(jest.fn(async () => { throw new TypeError('Network request failed'); })).pagarCuotaHipoteca!(FID, 3, payload())).tipo);
    expect(tipos).toEqual(['OK', 'RECHAZADO', 'INDETERMINADO', 'INDETERMINADO']);
  });
});

// ================================================================ (b)
describe('13p-1 (b) · hecho_id = intencion_id es contrato; el cliente no lo deduce', () => {
  test('[b-envoltorio] el OK se anota con el hecho_id que DEVUELVE el servidor (otro, o ausente), nunca con la intención', async () => {
    const vistos: (string | null)[] = [];
    for (const hecho of ['h-otro', undefined]) {
      const { f } = fetchDoble({
        detalle: () => cuota(),
        pago: () => ({ status: 200, cuerpo: { idempotente: false, ...(hecho ? { hecho_id: hecho } : {}), hipoteca: hip() }, hecho: hecho ?? null }),
      });
      const s = abrirSesion('s1', ID, ref(), 'Moisés', 'a1');
      const pl = payload();
      await envolverPago(s, clienteReal(f)).pagarCuotaHipoteca!(FID, 3, pl);
      expect(s.oks).toHaveLength(1);
      expect(s.oks[0].intencion).toBe(pl.intencion_id);
      vistos.push(s.oks[0].hecho_id);
    }
    expect(vistos).toEqual(['h-otro', null]);
  });

  function Detalle(p: { cliente: ClienteApi }) {
    return (
      <SafeAreaProvider initialMetrics={METRICAS}>
        <ProveedorTema forzar="light">
          <PrevisionDetalleScreen cliente={p.cliente} nuevoId={nuevoId} ahora={AHORA} previsionId={ID} onCerrar={jest.fn()} />
        </ProveedorTema>
      </SafeAreaProvider>
    );
  }
  const flujo = async (pago: (pl: PayloadPagoCuota, n: number) => { status: number; cuerpo: unknown; hecho: string | null }) => {
    const { f, peticiones } = fetchDoble({ detalle: (hecho) => (hecho ? cuotaPagada(hecho) : cuota()), pago });
    render(<Detalle cliente={clienteReal(f)} />);
    await screen.findByTestId('prevision-detalle');
    await asentar();
    await pulsar('prevision-accion-pagar-cuota');
    await screen.findByTestId('hip-pago');
    await waitFor(() => expect(screen.getByTestId('hip-pago-confirmar').props.accessibilityState).toMatchObject({ disabled: false }));
    await pulsar('hip-pago-confirmar');
    await asentar();
    return peticiones;
  };

  test('[b-replay] replay idempotente (hecho_id = intención): «Cuota 3 pagada.»', async () => {
    const ps = await flujo((pl) => ({ status: 200, cuerpo: { idempotente: true, hecho_id: pl.intencion_id, hipoteca: hip({ cuotas_pagadas: 3 }) }, hecho: pl.intencion_id }));
    expect(textoDe(await screen.findByTestId('detalle-cuota-pagada'))).toBe('Cuota 3 pagada.');
    expect(ps.filter((p) => p.metodo === 'POST')).toHaveLength(1);
  });

  test('[b-contrato] OK con hecho_id ≠ intención: sin «pagada», aunque la relectura tenga el vínculo de ese hecho', async () => {
    await flujo(() => ({ status: 200, cuerpo: { idempotente: false, hecho_id: 'h-otro', hipoteca: hip({ cuotas_pagadas: 3 }) }, hecho: 'h-otro' }));
    await asentar();
    expect(screen.queryByTestId('detalle-cuota-pagada')).toBeNull();
    expect(screen.getByTestId('prevision-detalle')).toBeTruthy();
  });
});

// ================================================================ (c)
describe('13p-1 (c) · acreditaExito solo concluye con campos del servidor', () => {
  const CTX = { visible: ID, autenticacion: 'a1' };
  const sesion = () => {
    const s = abrirSesion('s1', ID, ref(), 'Moisés', 'a1');
    s.enviadas.push('i-1');
    return s;
  };
  const OK = { intencion: 'i-1', hecho_id: 'i-1' };
  test('[c-base] con todos los campos del servidor coherentes, acredita', () => {
    expect(acreditaExito(sesion(), OK, cuotaPagada('i-1'), CTX, 'Moisés')).toBe(true);
  });
  const negaciones: [string, { hecho_id: string | null } | null, DetallePrevision][] = [
    ['OK sin hecho_id del servidor', { hecho_id: null }, cuotaPagada('i-1')],
    ['sin OK del servidor (solo la relectura)', null, cuotaPagada('i-1')],
    ['relectura aún ABIERTA (el OK no basta)', {} as { hecho_id: string }, cuota({ vinculos: [vinculo('i-1')], con_realidad: true })],
    ['relectura con estado_derivado', {} as { hecho_id: string }, cuotaPagada('i-1', { estado_derivado: 'REALIZADA_SIN_REALIDAD_ACTIVA' })],
    ['relectura sin el vínculo de ese hecho', {} as { hecho_id: string }, cuotaPagada('otro')],
    ['relectura sin vínculos', {} as { hecho_id: string }, cuotaPagada('i-1', { vinculos: [] })],
    ['relectura con otro cuota_ref', {} as { hecho_id: string }, cuotaPagada('i-1', { cuota_ref: ref({ numero_cuota: 4, vencimiento_cuota: '2026-07-20' }) })],
    ['relectura sin cuota_ref', {} as { hecho_id: string }, cuotaPagada('i-1', { cuota_ref: null })],
  ];
  test.each(negaciones)('[c-campo] %s: no acredita', (_n, ok, d) => {
    const okFinal = ok === null ? null : { ...OK, ...ok };
    expect(acreditaExito(sesion(), okFinal, d, CTX, 'Moisés')).toBe(false);
  });
});
