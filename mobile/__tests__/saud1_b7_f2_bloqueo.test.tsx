// ============================================================
// GAPTO MOBILE 2027
// Fichero: saud1_b7_f2_bloqueo.test.tsx
// Ruta: mobile/__tests__/saud1_b7_f2_bloqueo.test.tsx
// Descripción: S-AUD-1 F2 · B7 · decisión 13q-3 (STOP-B7-S1; 13d-3), lado CLIENTE. El bloqueo D14 lo da el servidor en L-HIP (`bloqueada_por` de cada cuota) y el cliente solo lo lee: (1) `ofrecePagoCuota` no ofrece pagar una próxima cuota bloqueada; (2) el cuadro no muestra «Pagar la cuota» y marca «Cuota X · Bloqueada por la cuota N.» y cada fila bloqueada con «Bloqueada por la cuota N»; sin bloqueo, el cuadro no cambia; (3) `alternativaAlcanzable` (13p-1 (c)) deja de sugerir «Ábrela desde la hipoteca.» cuando el servidor marca bloqueada la cuota. La parte de servidor está en tests/api/test_406.
// Versión: 0.1.0 (S-AUD-1 F2 · B7 · decisión 13q-3)
// ============================================================

import './tiempos_rn';
import { render, screen, waitFor } from '@testing-library/react-native';
import React from 'react';
import { SafeAreaProvider } from 'react-native-safe-area-context';

import type { ClienteApi } from '../src/api/cliente';
import type { CuotaHipoteca, Hipoteca } from '../src/api/hipoteca';
import { alternativaAlcanzable } from '../src/domain/cuota_detalle';
import { ofrecePagoCuota, PAGO_CUOTA_EXPUESTO, textoBloqueadaPor } from '../src/domain/hipoteca';
import { HipotecaCuadroScreen } from '../src/screens/HipotecaCuadroScreen';
import { ProveedorTema } from '../src/theme/tema';
import { CTA, hipoteca as hipotecaBase } from './hipoteca_fixtures';
import { METRICAS, nuevoId, ok, ref } from './uxf_c1_fixtures';

jest.mock('expo-font', () => ({ ...jest.requireActual('expo-font'), isLoaded: () => true }));

/** L-HIP con la cuota 2 OMITIDA: la 3 (próxima) y siguientes, `bloqueada_por: 2` según el servidor. */
function bloqueada(): Hipoteca {
  const h = hipotecaBase();
  const cuotas: CuotaHipoteca[] = h.cuotas.map((q) => (q.numero === 2 ? { ...q, estado: 'OMITIDA', hecho_pago_id: null, bloqueada_por: null }
    : { ...q, bloqueada_por: q.numero > 2 ? 2 : null }));
  return { ...h, cuotas, cuotas_pagadas: 1, proxima_cuota: cuotas[2] };
}
/** La misma, sin bloqueo (el servidor da `bloqueada_por: null`). */
function libre(): Hipoteca {
  const h = hipotecaBase();
  const cuotas = h.cuotas.map((q) => ({ ...q, bloqueada_por: null }));
  return { ...h, cuotas, proxima_cuota: cuotas[2] };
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

describe('13q-3 · el bloqueo D14 lo da el servidor; el cliente lo lee', () => {
  test('[q-regla] ofrecePagoCuota: false con la próxima bloqueada; true sin bloqueo (null o campo ausente de un servidor anterior)', () => {
    expect(PAGO_CUOTA_EXPUESTO).toBe(true);
    expect(ofrecePagoCuota(bloqueada(), true)).toBe(false);
    expect(ofrecePagoCuota(libre(), true)).toBe(true);
    expect(ofrecePagoCuota(hipotecaBase(), true)).toBe(true);
    expect(textoBloqueadaPor(2)).toBe('Bloqueada por la cuota 2');
  });

  test('[q-cuadro] con la próxima bloqueada: sin «Pagar la cuota», «Cuota 3 · Bloqueada por la cuota 2.» y las filas marcadas', async () => {
    montar(bloqueada());
    await waitFor(() => screen.getByTestId('hip-cuadro'));
    expect(screen.queryByTestId('hip-pagar')).toBeNull();
    expect(textoDe(screen.getByTestId('hip-bloqueo'))).toBe('Cuota 3 · Bloqueada por la cuota 2.');
    expect(textoDe(screen.getByTestId('hip-fila-3-bloqueada'))).toBe('Bloqueada por la cuota 2');
    expect(screen.queryByTestId('hip-fila-2-bloqueada')).toBeNull();
  });

  test('[q-cuadro-libre] sin bloqueo el cuadro no cambia: «Pagar la cuota 3» y ninguna marca', async () => {
    montar(libre());
    await waitFor(() => screen.getByTestId('hip-pagar'));
    expect(screen.queryByTestId('hip-bloqueo')).toBeNull();
    expect(screen.queryByTestId('hip-fila-3-bloqueada')).toBeNull();
  });

  test('[q-alternativa] alternativaAlcanzable no sugiere la vía del cuadro si el servidor marca bloqueada esa cuota', () => {
    const r3 = ref({ numero_cuota: 3, vencimiento_cuota: '2026-06-20' });
    const hb = { ...bloqueada(), financiacion_id: r3.financiacion_id };
    const hl = { ...libre(), financiacion_id: r3.financiacion_id };
    expect(alternativaAlcanzable(r3, hl, true, true)).toBe(true);
    expect(alternativaAlcanzable(r3, hb, true, true)).toBe(false);
  });
});
