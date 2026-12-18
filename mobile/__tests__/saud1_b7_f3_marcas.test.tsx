// ============================================================
// GAPTO MOBILE 2027
// Fichero: saud1_b7_f3_marcas.test.tsx
// Ruta: mobile/__tests__/saud1_b7_f3_marcas.test.tsx
// Descripción: S-AUD-1 cierre por delta · B7 · adenda 1 · decisión de Moisés sobre STOP-B7-F3-01 («bloqueo solo si la bloqueante no es pagable»), lado CLIENTE. Con L-HIP tal como lo sirve ahora el servidor: (1) cuadro normal (bloqueante ABIERTA): ninguna fila marcada, ningún texto de bloqueo y «Pagar la cuota» de la próxima; (2) con la cuota 2 OMITIDA, CANCELADA o sin previsión: la 3 y siguientes marcadas «Bloqueada por la cuota 2», «Cuota 3 · Bloqueada por la cuota 2.» y sin «Pagar la cuota». El cliente solo lee `bloqueada_por` y `pago_admitido`; la parte de servidor está en tests/api/test_406 (`[406-vector]`, `[406-normal]`).
// Versión: 0.1.0 (S-AUD-1 cierre por delta · B7 · adenda 1)
// ============================================================

import './tiempos_rn';
import { render, screen, waitFor } from '@testing-library/react-native';
import React from 'react';
import { SafeAreaProvider } from 'react-native-safe-area-context';

import type { ClienteApi } from '../src/api/cliente';
import type { CuotaHipoteca, Hipoteca } from '../src/api/hipoteca';
import { HipotecaCuadroScreen } from '../src/screens/HipotecaCuadroScreen';
import { ProveedorTema } from '../src/theme/tema';
import { CTA, hipoteca as hipotecaBase } from './hipoteca_fixtures';
import { METRICAS, nuevoId, ok } from './uxf_c1_fixtures';

jest.mock('expo-font', () => ({ ...jest.requireActual('expo-font'), isLoaded: () => true }));

/** Cuadro normal servido: la 3 (VENCIDA) es la bloqueante según D14 pero es pagable; ninguna cuota lleva `bloqueada_por`. */
function normalServidor(): Hipoteca {
  const h = hipotecaBase();
  const cuotas: CuotaHipoteca[] = h.cuotas.map((q) => ({ ...q, bloqueada_por: null }));
  return { ...h, cuotas, proxima_cuota: cuotas[2] };
}

/** Bloqueo servido: la 2 en `estado` (no pagable) bloquea la 3 y siguientes; ninguna con pago admitido. */
function bloqueoServidor(estado: string): Hipoteca {
  const h = hipotecaBase();
  const cuotas: CuotaHipoteca[] = h.cuotas.map((q) => (q.numero === 2 ? { ...q, estado, hecho_pago_id: null, bloqueada_por: null, pago_admitido: false }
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
}
const textoDe = (n: { props: { children?: unknown } }): string => {
  const plano = (c: unknown): string => (typeof c === 'string' || typeof c === 'number' ? String(c) : Array.isArray(c) ? c.map(plano).join('') : '');
  return plano(n.props.children);
};

describe('STOP-B7-F3-01 · marcas solo si la bloqueante no es pagable (lo decide el servidor)', () => {
  test('[m-normal] cuadro normal: ninguna fila marcada, sin texto de bloqueo y «Pagar la cuota 3»', async () => {
    montar(normalServidor());
    await waitFor(() => screen.getByTestId('hip-pagar'));
    expect(screen.queryByTestId('hip-bloqueo')).toBeNull();
    for (let n = 1; n <= 6; n += 1) expect(screen.queryByTestId(`hip-fila-${n}-bloqueada`)).toBeNull();
  });

  test.each(['OMITIDA', 'CANCELADA', 'SIN_PREVISION'])('[m-bloqueo] la 2 %s: la 3 y siguientes marcadas, el bloqueo explicado y sin «Pagar la cuota»', async (estado) => {
    montar(bloqueoServidor(estado));
    await waitFor(() => screen.getByTestId('hip-cuadro'));
    expect(screen.queryByTestId('hip-pagar')).toBeNull();
    expect(textoDe(screen.getByTestId('hip-bloqueo'))).toBe('Cuota 3 · Bloqueada por la cuota 2.');
    expect(screen.queryByTestId('hip-fila-2-bloqueada')).toBeNull();
    for (let n = 3; n <= 6; n += 1) expect(textoDe(screen.getByTestId(`hip-fila-${n}-bloqueada`))).toBe('Bloqueada por la cuota 2');
  });
});
