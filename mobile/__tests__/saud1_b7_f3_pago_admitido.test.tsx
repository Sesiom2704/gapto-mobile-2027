// ============================================================
// GAPTO MOBILE 2027
// Fichero: saud1_b7_f3_pago_admitido.test.tsx
// Ruta: mobile/__tests__/saud1_b7_f3_pago_admitido.test.tsx
// Descripción: S-AUD-1 cierre por delta · B7 · decisiones 14a-1 y 14a-2 (STOP-B7-F2-Q y STOP-B7-F2-C1), lado CLIENTE. El servidor dice en L-HIP si una cuota se puede pagar (`pago_admitido`, mismo predicado de estado que W-HIP-02) y su causa D14 (`bloqueada_por`). El cliente SOLO lee esos campos: (1) `ofrecePagoCuota` = exposición && próxima cuota con `pago_admitido === true` y sin `bloqueada_por`, sin mirar estado ni deuda de la hipoteca; campo ausente = no admitido (fail-closed); (2) el cuadro no ofrece pagar sin `pago_admitido` y, en bloqueo (14a-1), lo explica; (3) `alternativaAlcanzable` sigue el mismo campo. La parte de servidor está en tests/api/test_407.
// Versión: 0.1.0 (S-AUD-1 cierre por delta · B7 · decisiones 14a-1 y 14a-2)
// ============================================================

import './tiempos_rn';
import { render, screen, waitFor } from '@testing-library/react-native';
import React from 'react';
import { SafeAreaProvider } from 'react-native-safe-area-context';

import type { ClienteApi } from '../src/api/cliente';
import type { CuotaHipoteca, Hipoteca } from '../src/api/hipoteca';
import { alternativaAlcanzable } from '../src/domain/cuota_detalle';
import { ofrecePagoCuota } from '../src/domain/hipoteca';
import { HipotecaCuadroScreen } from '../src/screens/HipotecaCuadroScreen';
import { ProveedorTema } from '../src/theme/tema';
import { CTA, hipoteca as hipotecaBase } from './hipoteca_fixtures';
import { METRICAS, nuevoId, ok, ref } from './uxf_c1_fixtures';

jest.mock('expo-font', () => ({ ...jest.requireActual('expo-font'), isLoaded: () => true }));

/** L-HIP con la próxima cuota (3) con el `pago_admitido` y el `bloqueada_por` dados, en el estado de hipoteca dado. */
function conProxima(pago: boolean | undefined, bloqueadaPor: number | null, cambios: Partial<Hipoteca> = {}): Hipoteca {
  const h = hipotecaBase(cambios);
  const cuotas: CuotaHipoteca[] = h.cuotas.map((q) => {
    if (q.numero !== 3) return { ...q, pago_admitido: false, bloqueada_por: null };
    const { pago_admitido: _fuera, ...resto } = q;
    return pago === undefined ? { ...resto, bloqueada_por: bloqueadaPor } : { ...resto, pago_admitido: pago, bloqueada_por: bloqueadaPor };
  });
  return { ...h, cuotas, proxima_cuota: cuotas[2] };
}

/** 14a-1 tal como lo sirve el servidor: la 2 OMITIDA bloquea; la 3 es la próxima, bloqueada por la 2 y SIN pago admitido. */
function bloqueoServidor(): Hipoteca {
  const h = hipotecaBase();
  const cuotas: CuotaHipoteca[] = h.cuotas.map((q) => (q.numero === 2 ? { ...q, estado: 'OMITIDA', hecho_pago_id: null, bloqueada_por: null, pago_admitido: false }
    : { ...q, bloqueada_por: q.numero > 2 ? 2 : null, pago_admitido: false }));
  return { ...h, cuotas, cuotas_pagadas: 1, proxima_cuota: cuotas[2] };
}

function montar(h: Hipoteca) {
  const cli = {
    hipotecaDePropiedad: jest.fn(async () => ok({ hipoteca: h })),
    cuentasElegibles: jest.fn(async (op: string) => ok({ operacion: op, cuentas: [{ cuenta_id: CTA, nombre: 'Cuenta', moneda: 'EUR' }] })),
    pagarCuotaHipoteca: jest.fn(),
  } as unknown as ClienteApi;
  render(
    <SafeAreaProvider initialMetrics={METRICAS}>
      <ProveedorTema forzar="light">
        <HipotecaCuadroScreen cliente={cli} propiedadId="p1" ahora={() => new Date(2026, 5, 25, 10)} nuevoId={nuevoId} onCerrar={jest.fn()} />
      </ProveedorTema>
    </SafeAreaProvider>,
  );
  return cli;
}
const textoDe = (n: { props: { children?: unknown } }): string => {
  const plano = (c: unknown): string => (typeof c === 'string' || typeof c === 'number' ? String(c) : Array.isArray(c) ? c.map(plano).join('') : '');
  return plano(n.props.children);
};

describe('14a-2 · `pago_admitido` lo evalúa el servidor; el cliente solo lo lee', () => {
  test('[p-solo-lee] el resultado depende SOLO de exposición, `pago_admitido` y `bloqueada_por`; nunca del estado ni de la deuda de la hipoteca', () => {
    for (const estado of ['ACTIVA', 'CERRADA', 'CANCELADA'])
      for (const indeterminada of [false, true])
        for (const pago of [true, false, undefined])
          for (const bloqueo of [null, 1])
            for (const expuesto of [true, false]) {
              const h = conProxima(pago, bloqueo, { estado, deuda_indeterminada: indeterminada, deuda_pendiente: indeterminada ? null : '98498.13' });
              const esperado = expuesto && pago === true && bloqueo === null;
              expect([estado, indeterminada, pago, bloqueo, expuesto, ofrecePagoCuota(h, expuesto)]).toEqual([estado, indeterminada, pago, bloqueo, expuesto, esperado]);
            }
  });

  test('[p-ausente] sin `pago_admitido` (servidor anterior) no se ofrece el pago: fail-closed', () => {
    expect(ofrecePagoCuota(conProxima(undefined, null), true)).toBe(false);
    expect(ofrecePagoCuota(conProxima(true, null), true)).toBe(true);
  });

  test('[p-cuadro-no-admitida] sin `pago_admitido` y sin bloqueo D14 (p. ej. hipoteca no ACTIVA según el servidor): ni «Pagar la cuota» ni texto de bloqueo', async () => {
    montar(conProxima(false, null));
    await waitFor(() => screen.getByTestId('hip-cuadro'));
    expect(screen.queryByTestId('hip-pagar')).toBeNull();
    expect(screen.queryByTestId('hip-bloqueo')).toBeNull();
  });

  test('[p-cuadro-admitida] con `pago_admitido` el cuadro ofrece «Pagar la cuota 3» aunque el estado de la hipoteca diga otra cosa (el cliente no lo evalúa)', async () => {
    montar(conProxima(true, null, { estado: 'CERRADA' }));
    await waitFor(() => screen.getByTestId('hip-pagar'));
    expect(screen.queryByTestId('hip-bloqueo')).toBeNull();
  });
});

describe('14a-1 · en bloqueo L-HIP no ofrece ninguna cuota pagable y el cuadro lo explica', () => {
  test('[b1-cuadro] bloqueo servido: sin «Pagar la cuota», «Cuota 3 · Bloqueada por la cuota 2.» y ninguna cuota con pago admitido', async () => {
    const h = bloqueoServidor();
    expect(h.cuotas.filter((q) => q.pago_admitido === true)).toEqual([]);
    montar(h);
    await waitFor(() => screen.getByTestId('hip-cuadro'));
    expect(screen.queryByTestId('hip-pagar')).toBeNull();
    expect(textoDe(screen.getByTestId('hip-bloqueo'))).toBe('Cuota 3 · Bloqueada por la cuota 2.');
  });

  test('[b1-alternativa] alternativaAlcanzable sigue a `pago_admitido`: false sin él (también en bloqueo), true con él', () => {
    const r3 = ref({ numero_cuota: 3, vencimiento_cuota: '2026-06-20' });
    const con = (h: Hipoteca) => ({ ...h, financiacion_id: r3.financiacion_id });
    expect(alternativaAlcanzable(r3, con(conProxima(true, null)), true, true)).toBe(true);
    expect(alternativaAlcanzable(r3, con(conProxima(true, null, { estado: 'CANCELADA' })), true, true)).toBe(true);
    expect(alternativaAlcanzable(r3, con(conProxima(false, null)), true, true)).toBe(false);
    expect(alternativaAlcanzable(r3, con(conProxima(undefined, null)), true, true)).toBe(false);
    expect(alternativaAlcanzable(r3, con(bloqueoServidor()), true, true)).toBe(false);
  });
});
