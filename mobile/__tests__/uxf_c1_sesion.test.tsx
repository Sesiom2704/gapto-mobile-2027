// ============================================================
// GAPTO MOBILE 2027
// Fichero: uxf_c1_sesion.test.tsx
// Ruta: mobile/__tests__/uxf_c1_sesion.test.tsx
// Descripción: P11 (UXF C1, contrato v0.9) · sesión de pago y despacho, con la lógica pura de domain/cuota_detalle y con el contenedor real del detalle. (1) Despacho §21.5: la renta (real y de frontera) se excluye ANTES de clasificar la cuota. (2) Envoltorio de `pagarCuotaHipoteca` (§13 puntos 2-3): solo cuenta lo ENVIADO; con otra financiación u otro número, o con la sesión cerrada, no envía. (3) R27b · T-C1-25b: dos callbacks que superan la espera en la MISMA sesión → UNA publicación (se cuentan las publicaciones, no el último texto), en el dominio y en la pantalla (con `PagarCuotaScreen` sustituida por un doble que invoca `onPagada` dos veces seguidas; la pantalla real no cambia y se prueba en uxf_c1_detalle_cuota).
// Versión: 0.1.0 (F06 TU-F06 B7 · UXF C1 · P11; contrato C1 v0.9, mandato C1 v1.1)
// Versión: 0.2.0 (S-AUD-1 F2 · B7 · decisión 13p-1 (a)): CAMBIO DE ORÁCULO POR DECISIÓN. El no envío del envoltorio ya no es `{ tipo: 'RECHAZADO', codigo: SESION_DE_PAGO_NO_VIGENTE }` sino exactamente `{ tipo: 'NO_ENVIADO_LOCAL', causa: SESION_DE_PAGO_NO_VIGENTE }` (aserción más estricta: toEqual). El resto del fichero no cambia.
// ============================================================

import './tiempos_rn';
import { act, fireEvent, screen } from '@testing-library/react-native';
import React from 'react';
import { AccessibilityInfo } from 'react-native';

import type { ClienteApi } from '../src/api/cliente';
import {
  abrirSesion, acreditaExito, cerrarSesion, clasificarDetalle, CODIGO_SESION_NO_VIGENTE, consumirExito, envolverPago,
} from '../src/domain/cuota_detalle';

import { cuota, cuotaPagada, clienteC1, FID, hip, ID, INDET, montar, ok, ordinaria, PAGAR_SIN_IDENTIDAD, ref, rentaFrontera, rentaReal } from './uxf_c1_fixtures';

jest.mock('expo-font', () => ({ ...jest.requireActual('expo-font'), isLoaded: () => true }));

// Doble de `PagarCuotaScreen` SOLO en este fichero: captura sus props para invocar `onPagada` dos veces en la misma sesión.
let mockProps: { cliente: ClienteApi; onPagada: (h: unknown) => void } | null = null;
jest.mock('../src/screens/PagarCuotaScreen', () => ({
  PagarCuotaScreen: (props: { cliente: ClienteApi; onPagada: (h: unknown) => void }) => {
    mockProps = props;
    const R = jest.requireActual('react');
    const { View: V } = jest.requireActual('react-native');
    return R.createElement(V, { testID: 'pago-doble' });
  },
}));

const payload = (intencion: string) => ({ intencion_id: intencion, row_version_esperada: 3, cuenta_id: 'c', fecha_pago: '2026-06-20', atribucion: { propuesta_vista: { partes: [] }, partes: [] } });
const okPago = (hechoId: string) => ok({ idempotente: false, hecho_id: hechoId, hipoteca: hip() });
const CTX = { visible: ID, autenticacion: 'A' };

describe('despacho (§21.5): renta antes que cuota', () => {
  test('renta real y renta de FRONTERA (con `pagar_cuota` de `_ampliar_rentas`) → RENTA; cuota (también ambigua) → CUOTA; ordinaria → ORDINARIA', () => {
    expect(clasificarDetalle(rentaReal())).toBe('RENTA');
    expect(clasificarDetalle(rentaReal(null))).toBe('RENTA');
    expect(clasificarDetalle(rentaFrontera())).toBe('RENTA');
    expect(clasificarDetalle(rentaFrontera(null))).toBe('RENTA');
    expect(clasificarDetalle(cuota())).toBe('CUOTA');
    expect(clasificarDetalle(cuota({ cuota_ref: null }, PAGAR_SIN_IDENTIDAD))).toBe('CUOTA');
    expect(clasificarDetalle(ordinaria())).toBe('ORDINARIA');
  });
});

describe('envoltorio de la sesión (§13 puntos 2 y 3)', () => {
  test('solo cuenta las intenciones ENVIADAS y anota el OK con su intención', async () => {
    const c = clienteC1({ detalles: [cuota()] });
    const s = abrirSesion('s1', ID, ref(), 'Moisés', 'A');
    const e = envolverPago(s, c);
    expect(s.enviadas).toEqual([]);
    const r = await e.pagarCuotaHipoteca!(FID, 3, payload('I-1'));
    expect(r.tipo).toBe('OK');
    expect(s.enviadas).toEqual(['I-1']);
    expect(s.oks).toEqual([{ intencion: 'I-1', hecho_id: 'I-1' }]);
  });

  test('con otra financiación u otro número, o con la sesión cerrada, NO envía (fail-closed)', async () => {
    const c = clienteC1({ detalles: [cuota()] });
    const s = abrirSesion('s1', ID, ref(), 'Moisés', 'A');
    const e = envolverPago(s, c);
    for (const [f, n] of [['otra', 3], [FID, 4]] as [string, number][]) {
      const r = await e.pagarCuotaHipoteca!(f, n, payload('I-x'));
      expect(r).toEqual({ tipo: 'NO_ENVIADO_LOCAL', causa: CODIGO_SESION_NO_VIGENTE });             // 13p-1 (a)
    }
    cerrarSesion(s);
    expect(await e.pagarCuotaHipoteca!(FID, 3, payload('I-y'))).toEqual({ tipo: 'NO_ENVIADO_LOCAL', causa: CODIGO_SESION_NO_VIGENTE }); // 13p-1 (a)
    expect(c.pagarCuotaHipoteca).not.toHaveBeenCalled();
    expect(s.enviadas).toEqual([]);
  });

  test('INDETERMINADO: la intención cuenta como enviada pero no hay OK que acredite nada', async () => {
    const c = clienteC1({ detalles: [cuota()], pagar: jest.fn(async () => INDET) });
    const s = abrirSesion('s1', ID, ref(), 'Moisés', 'A');
    await envolverPago(s, c).pagarCuotaHipoteca!(FID, 3, payload('I-1'));
    expect(s.enviadas).toEqual(['I-1']);
    expect(s.oks).toEqual([]);
    expect(acreditaExito(s, null, cuotaPagada('I-1'), CTX, 'Moisés')).toBe(false);
  });
});

describe('R27b · T-C1-25b · consumo único indivisible', () => {
  test('dominio: dos callbacks seguidos en la MISMA sesión → UNA publicación', () => {
    const s = abrirSesion('s1', ID, ref(), 'Moisés', 'A');
    s.enviadas.push('I-1');
    const ok1 = { intencion: 'I-1', hecho_id: 'I-1' };
    const publicar = jest.fn();
    const d = cuotaPagada('I-1');
    consumirExito(s, ok1, d, CTX, 'Moisés', publicar);
    consumirExito(s, ok1, d, CTX, 'Moisés', publicar);
    expect(publicar).toHaveBeenCalledTimes(1);
    expect(publicar).toHaveBeenCalledWith('Cuota 3 pagada.');
    expect(s.estado).toBe('CONSUMIDA');
  });

  test('pantalla: `onPagada` invocada dos veces en la misma sesión → una sola publicación del éxito', async () => {
    const anuncios = jest.spyOn(AccessibilityInfo, 'announceForAccessibility').mockImplementation(() => undefined);
    try {
      const c = clienteC1({ detalles: [cuota()] });
      montar(c);
      await screen.findByTestId('prevision-accion-pagar-cuota');
      await act(async () => {
        fireEvent.press(screen.getByTestId('prevision-accion-pagar-cuota'));
      });
      await screen.findByTestId('pago-doble');
      const props = mockProps!;
      await act(async () => {
        await props.cliente.pagarCuotaHipoteca!(FID, 3, payload('I-1'));
      });
      c.detallePrevision.mockImplementation(async (id: string) => ok(id === ID ? cuotaPagada('I-1') : ordinaria({ id })));
      await act(async () => {
        props.onPagada(hip());
        props.onPagada(hip());
      });
      for (let i = 0; i < 12; i++) await act(async () => undefined);
      expect(anuncios.mock.calls.filter((x) => x[0] === 'Cuota 3 pagada.')).toHaveLength(1);
      expect(screen.getByTestId('detalle-cuota-pagada')).toHaveTextContent('Cuota 3 pagada.');
    } finally {
      anuncios.mockRestore();
    }
  });
});
