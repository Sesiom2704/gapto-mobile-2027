// ============================================================
// GAPTO MOBILE 2027
// Fichero: saud1_b7_stop19_frontera.test.tsx
// Ruta: mobile/__tests__/saud1_b7_stop19_frontera.test.tsx
// Descripción: S-AUD-1 fase 1 ampliada · B7 (UXF C1) · pruebas de frontera de STOP-19, lado CLIENTE (análisis evidencia_saud1/fase0/ANALISIS_CUOTA_DETALLE_v1.0.md, fuera del repo, 784031d4…f53f, §6; oráculos tal cual). Sin tocar producto (ni `cuota_detalle.ts` ni `PagarCuotaScreen`). PF-19-02 (el RECHAZADO local no sale a la red: doble de `fetch` bajo el cliente REAL), PF-19-03 (el aviso visible del rechazo local se distingue de los textos del servidor: HOY ROJA, texto idéntico a MOTIVO_SIN_IDENTIDAD), PF-19-04 (con sesión ABIERTA y objetivo igual el envoltorio envía y devuelve el RECHAZADO del servidor sin alterarlo), PF-19-05 (cliente: un OK con `hecho_id` distinto de la intención apaga el éxito), PF-19-06 (cliente: `alternativaAlcanzable` y la cuota de L-HIP), PF-19-07 (el cliente no amplía la elegibilidad), PF-19-08 (en todo el flujo de C1, la única escritura es el POST de W-HIP-02 del objetivo de la sesión), PF-19-09 (motivo del servidor byte a byte), PF-19-10 (estado mostrado = función de campos del servidor). PF-19-01 y la parte de servidor de PF-19-05/06/10 están en tests/api/test_390.
// Versión: 0.1.0 (S-AUD-1 fase 1 ampliada · B7 · STOP-19; mandato SAUD1 consolidado v1.0, decisión 13k)
// Versión: 0.2.0 (S-AUD-1 F2 · B7 · decisión 13p-1 (a)): CAMBIO DE ORÁCULO POR DECISIÓN solo en PF-19-02 (la forma del no envío: `{ tipo: 'NO_ENVIADO_LOCAL', causa: SESION_DE_PAGO_NO_VIGENTE }` en lugar de un RECHAZADO con el texto de MOTIVO_SIN_IDENTIDAD, que era justo el defecto); su oráculo principal (0 peticiones) no cambia. PF-19-03 y las demás, sin modificar.
// Versión: 0.2.1 (S-AUD-1 cierre por delta · B7 · decisión 14a-3.1, STOP-GATE-01): la ruta del análisis en la cabecera pasa a relativa (test_rv3_000). Sin cambio de pruebas ni de oráculos.
// ============================================================

import './tiempos_rn';
import { act, fireEvent, render, screen, waitFor } from '@testing-library/react-native';
import React from 'react';
import { AccessibilityInfo } from 'react-native';
import { SafeAreaProvider } from 'react-native-safe-area-context';

import { crearCliente, type ClienteApi, type DetallePrevision, type Respuesta } from '../src/api/cliente';
import type { Hipoteca, PayloadPagoCuota } from '../src/api/hipoteca';
import {
  abrirSesion, acreditaExito, alternativaAlcanzable, CODIGO_SESION_NO_VIGENTE, ctaCuota, envolverPago, ESTADO_CUBIERTA, ESTADO_PAGADA_SIN_PAGO,
  ESTADO_PREVISTO, estadoCuota,
} from '../src/domain/cuota_detalle';
import { textoErrorHipoteca } from '../src/domain/hipoteca';
import { estadoLegible } from '../src/domain/prevision';
import { PagarCuotaScreen } from '../src/screens/PagarCuotaScreen';
import { PrevisionDetalleScreen } from '../src/screens/PrevisionDetalleScreen';
import { ProveedorTema } from '../src/theme/tema';

import {
  AHORA, CTA, cuota, cuotaPagada, FID, hip, ID, METRICAS, MOTIVO_CUOTA, MOTIVO_NO_ADMITE, MOTIVO_SIN_IDENTIDAD, MOTIVO_TERMINAL, nuevoId, OTRA_FID,
  PAGAR_DISPONIBLE, PAGAR_TERMINAL, pagarAnterior, ref, reiniciarIds,
} from './uxf_c1_fixtures';

jest.mock('expo-font', () => ({ ...jest.requireActual('expo-font'), isLoaded: () => true }));
jest.mock('expo-haptics', () => ({
  impactAsync: jest.fn(() => Promise.resolve()),
  ImpactFeedbackStyle: { Light: 'light', Medium: 'medium', Heavy: 'heavy' },
}));

const BOTON = 'prevision-accion-pagar-cuota';
const BASE = 'http://pc.test';
const RUTA_PAGO = (f: string, n: number) => `${BASE}/v1/hipotecas/${encodeURIComponent(f)}/cuotas/${n}/pago`;
/** Rechazos de W-HIP-02 (análisis §2 y §6 PF-19-04) con un status 4xx representativo. */
const RECHAZOS_W_HIP_02: [string, number][] = [
  ['CUOTA_NO_PENDIENTE', 409], ['CUOTA_ANTERIOR_PENDIENTE', 409], ['VERSION_DESFASADA', 409], ['FECHA_PAGO_INCOHERENTE', 422],
  ['EXCEDE_SALDO_POSICION', 422], ['CUENTA_DESCONOCIDA', 422], ['ATRIBUCION_PROPUESTA_DESFASADA', 409], ['OPERACION_NO_PERMITIDA_EN_ESTADO', 409],
  ['SALDO_PRINCIPAL_INDETERMINADO', 409],
];
/** Textos de motivo de la lectura del servidor (boton_cuota.py y lecturas.py). */
const MOTIVOS_SERVIDOR = [MOTIVO_SIN_IDENTIDAD, MOTIVO_TERMINAL, MOTIVO_NO_ADMITE, MOTIVO_CUOTA];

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

interface Servidor {
  detalles: (pagada: string | null, n: number) => DetallePrevision;
  hipotecas?: Hipoteca[];
  pago?: (pl: PayloadPagoCuota) => Response;
}
function fetchDoble(s: Servidor) {
  const peticiones: Peticion[] = [];
  let pagada: string | null = null;
  let nD = 0;
  let nH = 0;
  const hs = s.hipotecas ?? [hip()];
  const f = jest.fn(async (url: string, init: RequestInit = {}) => {
    const metodo = (init.method ?? 'GET').toUpperCase();
    const cuerpo = init.body ? JSON.parse(String(init.body)) : null;
    peticiones.push({ url, metodo, cuerpo });
    const ruta = url.slice(BASE.length);
    if (metodo === 'GET' && ruta === '/v1/yo') return respuesta(200, { nombre: 'Moisés' });
    if (metodo === 'GET' && ruta === `/v1/previsiones/${ID}`) return respuesta(200, s.detalles(pagada, nD++));
    if (metodo === 'GET' && ruta === '/v1/propiedades/p1/hipoteca') return respuesta(200, { hipoteca: hs[Math.min(nH++, hs.length - 1)] });
    if (metodo === 'GET' && ruta.startsWith('/v1/cuentas/elegibles')) {
      return respuesta(200, { operacion: 'PAGAR_GASTO', cuentas: [{ cuenta_id: CTA, nombre: 'Cuenta común', moneda: 'EUR' }] });
    }
    if (metodo === 'POST' && /^\/v1\/hipotecas\/[^/]+\/cuotas\/\d+\/pago$/.test(ruta)) {
      const pl = cuerpo as PayloadPagoCuota;
      if (s.pago) return s.pago(pl);
      pagada = pl.intencion_id;
      return respuesta(200, { idempotente: false, hecho_id: pl.intencion_id, hipoteca: hip({ cuotas_pagadas: 3 }) });
    }
    return respuesta(404, { codigo: 'NO_ESPERADA', mensaje: '' });
  });
  return { f, peticiones };
}
const clienteReal = (f: jest.Mock) => crearCliente({ baseUrl: BASE, token: 't', timeoutMs: 5000 }, f as unknown as typeof fetch);
const payload = (): PayloadPagoCuota => ({
  intencion_id: nuevoId(), row_version_esperada: 3, cuenta_id: CTA, fecha_pago: '2026-06-20',
  atribucion: { propuesta_vista: { partes: [] }, partes: [] },
});
const escrituras = (ps: Peticion[]) => ps.filter((p) => p.metodo !== 'GET');

// ================================================================ PF-19-02
describe('PF-19-02 · el RECHAZADO local no sale a la red', () => {
  const casos: [string, (s: ReturnType<typeof abrirSesion>) => void, string, number][] = [
    ['sesión CANCELADA', (s) => { s.estado = 'CANCELADA'; }, FID, 3],
    ['sesión CONSUMIDA', (s) => { s.estado = 'CONSUMIDA'; }, FID, 3],
    ['otra financiación', () => undefined, OTRA_FID, 3],
    ['otro número', () => undefined, FID, 4],
  ];
  test.each(casos)('%s: 0 peticiones a /v1/hipotecas/*/cuotas/*/pago', async (_n, preparar, f, numero) => {
    const { f: fetch_, peticiones } = fetchDoble({ detalles: () => cuota() });
    const s = abrirSesion('s1', ID, ref(), 'Moisés', 'a1');
    preparar(s);
    const r = await envolverPago(s, clienteReal(fetch_)).pagarCuotaHipoteca!(f, numero, payload());
    expect(r).toEqual({ tipo: 'NO_ENVIADO_LOCAL', causa: CODIGO_SESION_NO_VIGENTE });       // 13p-1 (a): oráculo cambiado por decisión
    expect(peticiones.filter((p) => /\/cuotas\/\d+\/pago$/.test(p.url))).toHaveLength(0);
    expect(peticiones).toHaveLength(0);
    expect(s.enviadas).toEqual([]);
  });
});

// ================================================================ PF-19-03
function PagoForzado(p: { cliente: ClienteApi; numero: number }) {
  const h = hip();
  const q = h.cuotas.find((c) => c.numero === p.numero)!;
  return (
    <SafeAreaProvider initialMetrics={METRICAS}>
      <ProveedorTema forzar="light">
        <PagarCuotaScreen cliente={p.cliente} hipoteca={h} cuota={q} hoyIso="2026-07-10" nuevoId={nuevoId} onCancelar={jest.fn()} onPagada={jest.fn()}
          onRecargar={jest.fn()} />
      </ProveedorTema>
    </SafeAreaProvider>
  );
}
describe('PF-19-03 · distinción local/contractual en la interfaz (guarda forzada)', () => {
  /** `PrevisionDetalleScreen` monta `PagarCuotaScreen` con `envolverPago(sesion, cliente)`; aquí se monta ESA pantalla con ESE
   *  envoltorio y la guarda forzada (la sesión no se puede cancelar desde la interfaz con la pantalla de pago visible: §4.5). */
  test.each([['sesión CANCELADA', 3, true], ['otro número (sesión de la 3, pantalla de la 4)', 4, false]])(
    '%s: el aviso visible no es ningún texto del servidor ni MOTIVO_SIN_IDENTIDAD', async (_n, numero, cancelar) => {
      const { f, peticiones } = fetchDoble({ detalles: () => cuota() });
      const s = abrirSesion('s1', ID, ref(), 'Moisés', 'a1');
      if (cancelar) s.estado = 'CANCELADA';
      render(<PagoForzado cliente={envolverPago(s, clienteReal(f))} numero={numero} />);
      await screen.findByTestId('hip-pago');
      await waitFor(() => expect(screen.getByTestId('hip-pago-confirmar').props.accessibilityState).toMatchObject({ disabled: false }));
      await pulsar('hip-pago-confirmar');
      expect(escrituras(peticiones)).toEqual([]);                        // no se envió nada (PF-19-02 en la interfaz)
      const aviso = textoDe(await screen.findByTestId('hip-pago-aviso'));
      const delServidor = [...RECHAZOS_W_HIP_02.map(([c]) => textoErrorHipoteca(c)), ...MOTIVOS_SERVIDOR].filter((t): t is string => t !== null);
      expect(aviso).not.toBe('');
      expect(delServidor.filter((t) => aviso.includes(t))).toEqual([]);  // HOY ROJA: el aviso es MOTIVO_SIN_IDENTIDAD
      expect(aviso.includes(MOTIVO_SIN_IDENTIDAD)).toBe(false);
    });
});

// ================================================================ PF-19-04
describe('PF-19-04 · la guarda no sustituye al servidor: con sesión ABIERTA y objetivo igual, envía y devuelve el rechazo tal cual', () => {
  test.each(RECHAZOS_W_HIP_02)('%s (%i)', async (codigo, status) => {
    const cuerpo = { codigo, mensaje: `Mensaje del servidor para ${codigo}`, detalle: { origen: 'W-HIP-02', codigo } };
    const { f, peticiones } = fetchDoble({ detalles: () => cuota(), pago: () => respuesta(status, cuerpo) });
    const directo = await clienteReal(f).pagarCuotaHipoteca!(FID, 3, payload());
    const s = abrirSesion('s1', ID, ref(), 'Moisés', 'a1');
    const pl = payload();
    const envuelto = await envolverPago(s, clienteReal(f)).pagarCuotaHipoteca!(FID, 3, pl);
    expect(envuelto).toEqual(directo);
    expect(envuelto).toEqual({ tipo: 'RECHAZADO', codigo, mensaje: cuerpo.mensaje, detalle: cuerpo.detalle } as Respuesta<never>);
    expect(peticiones.map((p) => [p.metodo, p.url])).toEqual([['POST', RUTA_PAGO(FID, 3)], ['POST', RUTA_PAGO(FID, 3)]]);
    expect(s.enviadas).toEqual([pl.intencion_id]);
    expect(s.estado).toBe('ABIERTA');
  });
});

// ================================================================ PF-19-05 (cliente)
describe('PF-19-05 · el éxito depende de hecho_id = intención (W-HIP-02)', () => {
  test('OK con hecho_id = intención: acredita; con otro hecho_id: no acredita aunque la relectura tenga ese vínculo', () => {
    const s = abrirSesion('s1', ID, ref(), 'Moisés', 'a1');
    s.enviadas.push('i-1');
    const ctx = { visible: ID, autenticacion: 'a1' };
    expect(acreditaExito(s, { intencion: 'i-1', hecho_id: 'i-1' }, cuotaPagada('i-1'), ctx, 'Moisés')).toBe(true);
    expect(acreditaExito(s, { intencion: 'i-1', hecho_id: 'otro' }, cuotaPagada('otro'), ctx, 'Moisés')).toBe(false);
  });
});

// ================================================================ PF-19-06 (cliente)
describe('PF-19-06 · alternativaAlcanzable y la próxima cuota de L-HIP', () => {
  test('con CUOTA_ANTERIOR_PENDIENTE, la alternativa solo es true si L-HIP ofrece EXACTAMENTE esa cuota', () => {
    const h = hip();
    const r3 = ref();                                                   // L-HIP: próxima = 3
    const r4 = ref({ numero_cuota: 4, vencimiento_cuota: '2026-07-20', primera_no_realizada: 3, vencimiento_primera_no_realizada: '2026-06-20' });
    expect(alternativaAlcanzable(r4, h, true, true)).toBe(false);        // L-HIP no ofrece la 4
    expect(alternativaAlcanzable(r3, h, true, true)).toBe(true);
    const otraVenc = ref({ vencimiento_cuota: '2026-06-21' });
    expect(alternativaAlcanzable(otraVenc, h, true, true)).toBe(false);
    for (const r of [r3, r4]) {
      const d = cuota({ cuota_ref: r }, r === r4 ? pagarAnterior('Antes hay que pagar la cuota 3 (venció el 20/06/2026).') : PAGAR_DISPONIBLE);
      const pc = (d.acciones as { pagar_cuota: { codigo: string | null } }).pagar_cuota;
      if (pc.codigo === 'CUOTA_ANTERIOR_PENDIENTE') {
        expect(alternativaAlcanzable(d.cuota_ref!, h, true, true)).toBe(h.proxima_cuota!.numero === d.cuota_ref!.numero_cuota);
      }
    }
  });
});

// ================================================================ PF-19-07
describe('PF-19-07 · el cliente no amplía la elegibilidad del servidor', () => {
  const pagares = [PAGAR_DISPONIBLE, { disponible: false, motivo: MOTIVO_SIN_IDENTIDAD, codigo: 'IDENTIDAD_NO_ACREDITADA' },
    { disponible: false, motivo: 'Motivo literal del servidor', codigo: 'CUOTA_ANTERIOR_PENDIENTE' }, PAGAR_TERMINAL];
  test('disponible ⇒ pagar_cuota.disponible; y sin disponibilidad, el motivo es el del servidor', () => {
    let n = 0;
    for (const pc of pagares) {
      for (const r of [ref(), null]) {
        for (const estado of ['ABIERTA', 'REALIZADA', 'OMITIDA', 'CANCELADA']) {
          for (const expuesto of [true, false]) {
            const d = cuota({ estado, cuota_ref: r }, pc);
            const cta = ctaCuota(d, expuesto);
            n++;
            if (cta?.disponible) expect(pc.disponible).toBe(true);
            if (cta && !pc.disponible) expect(cta.motivo).toBe(pc.motivo);
            if (cta?.disponible) expect(r).not.toBeNull();
          }
        }
      }
    }
    expect(n).toBe(64);
  });
});

// ================================================================ PF-19-08
function Detalle(p: { cliente: ClienteApi }) {
  return (
    <SafeAreaProvider initialMetrics={METRICAS}>
      <ProveedorTema forzar="light">
        <PrevisionDetalleScreen cliente={p.cliente} nuevoId={nuevoId} ahora={AHORA} previsionId={ID} onCerrar={jest.fn()} />
      </ProveedorTema>
    </SafeAreaProvider>
  );
}
const abrirDetalle = async (c: ClienteApi) => {
  const r = render(<Detalle cliente={c} />);
  await screen.findByTestId('prevision-detalle');
  await asentar();
  return r;
};
describe('PF-19-08 · en todo el flujo de C1 la única escritura es el POST de W-HIP-02 del objetivo de la sesión', () => {
  const soloPago = (ps: Peticion[]) => expect(escrituras(ps).map((p) => [p.metodo, p.url])).toEqual([['POST', RUTA_PAGO(FID, 3)]]);

  test('abrir → pagar → volver (éxito)', async () => {
    const { f, peticiones } = fetchDoble({ detalles: (pagada) => (pagada ? cuotaPagada(pagada) : cuota()) });
    await abrirDetalle(clienteReal(f));
    await pulsar(BOTON);
    await screen.findByTestId('hip-pago');
    await waitFor(() => expect(screen.getByTestId('hip-pago-confirmar').props.accessibilityState).toMatchObject({ disabled: false }));
    await pulsar('hip-pago-confirmar');
    await asentar();
    expect(await screen.findByTestId('detalle-cuota-pagada')).toBeTruthy();
    soloPago(peticiones);
  });

  test('VERSION (relee las dos una vez) → pagar', async () => {
    const { f, peticiones } = fetchDoble({ detalles: (pagada) => (pagada ? cuotaPagada(pagada) : cuota()), hipotecas: [hip({ row_version: 4 }), hip()] });
    await abrirDetalle(clienteReal(f));
    await pulsar(BOTON);
    await screen.findByTestId('hip-pago');
    await waitFor(() => expect(screen.getByTestId('hip-pago-confirmar').props.accessibilityState).toMatchObject({ disabled: false }));
    await pulsar('hip-pago-confirmar');
    soloPago(peticiones);
  });

  test('NO (la relectura cambia la identidad): aviso y ninguna escritura', async () => {
    const { f, peticiones } = fetchDoble({ detalles: (_p, n) => (n === 0 ? cuota() : cuota({ cuota_ref: ref({ financiacion_id: OTRA_FID }) })) });
    await abrirDetalle(clienteReal(f));
    await pulsar(BOTON);
    expect(screen.queryByTestId('hip-pago')).toBeNull();
    expect(await screen.findByTestId('detalle-cuota-aviso')).toBeTruthy();
    expect(escrituras(peticiones)).toEqual([]);
  });
});

// ================================================================ PF-19-09
describe('PF-19-09 · el motivo visible es el del servidor byte a byte (o sin CTA en terminal)', () => {
  const casos: [string, string, Partial<DetallePrevision>][] = [
    ['IDENTIDAD_NO_ACREDITADA', MOTIVO_SIN_IDENTIDAD, { cuota_ref: null }],
    ['VARIAS_HIPOTECAS', MOTIVO_SIN_IDENTIDAD, {}],
    ['HIPOTECA_NO_ADMITE_PAGOS', MOTIVO_NO_ADMITE, {}],
    ['CUOTA_ANTERIOR_PENDIENTE', 'Antes hay que pagar la cuota 2 (venció el 20/05/2026).', { cuota_ref: ref({ primera_no_realizada: 2 }) }],
    ['CUOTA_ANTERIOR_PENDIENTE', 'Texto arbitrario del servidor: el cliente no lo recalcula.', {}],
  ];
  test.each(casos)('%s: «%s»', async (codigo, motivo, o) => {
    const { f, peticiones } = fetchDoble({ detalles: () => cuota(o, { disponible: false, motivo, codigo }) });
    await abrirDetalle(clienteReal(f));
    expect(screen.getByTestId(BOTON)).toBeDisabled();
    expect(textoDe(screen.getByTestId(`${BOTON}-motivo`))).toBe(motivo);
    expect(escrituras(peticiones)).toEqual([]);
  });
  test('PREVISION_TERMINAL: sin CTA y con la línea terminal', async () => {
    const { f } = fetchDoble({ detalles: () => cuota({ estado: 'OMITIDA' }, PAGAR_TERMINAL) });
    await abrirDetalle(clienteReal(f));
    expect(screen.queryByTestId(BOTON)).toBeNull();
    expect(textoDe(screen.getByTestId('detalle-cuota-terminal'))).toBe(MOTIVO_TERMINAL);
  });
});

// ================================================================ PF-19-10 (cliente)
describe('PF-19-10 · estado mostrado = función de campos del servidor (combinaciones de _derivado)', () => {
  const tabla: [string, string | null, boolean, string][] = [
    ['ABIERTA', null, false, ESTADO_PREVISTO],
    ['REALIZADA', null, true, ESTADO_CUBIERTA],
    ['REALIZADA', 'REALIZADA_SIN_REALIDAD_ACTIVA', false, ESTADO_PAGADA_SIN_PAGO],
    ['OMITIDA', null, false, estadoLegible('OMITIDA', null)],
    ['OMITIDA', 'REQUIERE_REVISION', true, estadoLegible('OMITIDA', 'REQUIERE_REVISION')],
    ['CANCELADA', null, false, estadoLegible('CANCELADA', null)],
    ['CANCELADA', 'REQUIERE_REVISION', true, estadoLegible('CANCELADA', 'REQUIERE_REVISION')],
  ];
  test.each(tabla)('%s · %s · con_realidad=%s → «%s»', (estado, derivado, conRealidad, esperado) => {
    expect(estadoCuota({ estado, estado_derivado: derivado, con_realidad: conRealidad } as DetallePrevision)).toBe(esperado);
  });
});
