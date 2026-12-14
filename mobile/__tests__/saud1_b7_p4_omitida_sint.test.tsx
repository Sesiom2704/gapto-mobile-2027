// ============================================================
// GAPTO MOBILE 2027
// Fichero: saud1_b7_p4_omitida_sint.test.tsx
// Ruta: mobile/__tests__/saud1_b7_p4_omitida_sint.test.tsx
// Descripción: F06 Tanda I · B7 (UXF C1 v0.9 §18.4, §19.3, §21.1) · P4 como FRONTERA SINTÉTICA (decisión 14n-3; dictamen 37 AJ-C37-03). Detalle de una cuota OMITIDA en el cliente. El estado OMITIDA de una cuota no es alcanzable por runtime (el servidor rechaza «No hubo este mes» en una cuota: PREVISION_DE_CUOTA), así que el DTO es SINTÉTICO y se declara como tal: es el que serviría el servidor real para una cuota OMITIDA (estado OMITIDA, sin realidad, sin vínculos, las seis genéricas apagadas con PREVISION_DE_CUOTA y `pagar_cuota` = PREVISION_TERMINAL), más una frontera defensiva en la que el servidor ofreciera el pago. Cuatro casos discriminantes, uno por invariante: [p4-cta] sin CTA de pago (ni atenuado); [p4-cubierta] nunca «Cubierta»; [p4-genericas] sin acciones genéricas; [p4-abierta] la OMITIDA no se trata como ABIERTA (línea terminal, estado «Omitida», no «Previsto»). Mutantes en scripts/mutantes/f06_b7_p4_omitida_sint.py (grupo cliente). Esta prueba NO cuenta como OK del iPhone (14n-3).
// Versión: 0.1.0 (F06 Tanda I · B7 · P4 sintética; mandato S-1214b adenda 1 §4, decisión 14n-3)
// ============================================================

import './tiempos_rn';
import { act, screen } from '@testing-library/react-native';
import React from 'react';
import { AccessibilityInfo } from 'react-native';

import { clienteC1, cuota, escriturasHechas, montar, MOTIVO_CUOTA, MOTIVO_TERMINAL, PAGAR_DISPONIBLE, PAGAR_TERMINAL, ref, reiniciarIds, TEXTO_NO_MUEVE } from './uxf_c1_fixtures';

jest.mock('expo-font', () => ({ ...jest.requireActual('expo-font'), isLoaded: () => true }));
jest.mock('expo-haptics', () => ({
  impactAsync: jest.fn(() => Promise.resolve()),
  ImpactFeedbackStyle: { Light: 'light', Medium: 'medium', Heavy: 'heavy' },
}));

const BOTON = 'prevision-accion-pagar-cuota';
let anuncios: jest.SpyInstance;
beforeEach(() => {
  reiniciarIds();
  anuncios = jest.spyOn(AccessibilityInfo, 'announceForAccessibility').mockImplementation(() => undefined);
});
afterEach(() => anuncios.mockRestore());

const asentar = async () => {
  for (let i = 0; i < 12; i++) await act(async () => undefined);
};

/**
 * SINTÉTICO (declarado, 14n-3): cuota 3 OMITIDA tal como la serviría el servidor de c38a3ff. La omitida cuenta como no
 * realizada para D14 (HALLAZGO-C1-01, 13d-3): `primera_no_realizada` = 3, su propio número. Sin realidad ni vínculos.
 */
const omitida = (pagar = PAGAR_TERMINAL) =>
  cuota({ row_version: 8, estado: 'OMITIDA', estado_derivado: null, cubierto: '0.00', con_realidad: false, pagos: 0, vinculos: [], cuota_ref: ref() }, pagar);

/** Frontera defensiva del cliente: el servidor ofrecería el pago de una OMITIDA (no lo hace; §19.3: la terminalidad prevalece). */
const omitidaConPagoOfrecido = () => omitida(PAGAR_DISPONIBLE);

const abrir = async (d: ReturnType<typeof cuota>) => {
  const c = clienteC1({ detalles: [d] });
  const r = montar(c);
  await screen.findByTestId('prevision-detalle');
  await asentar();
  return { c, r };
};

describe('P4 sintética · detalle de una cuota OMITIDA (C1 v0.9 §18.4, §19.3, §21.1)', () => {
  test('[p4-cta] sin CTA de pago: ni «Registrar pago» habilitado ni atenuado, tampoco si el servidor lo ofreciera; 0 escrituras', async () => {
    for (const d of [omitida(), omitidaConPagoOfrecido()]) {
      const { c, r } = await abrir(d);
      expect(screen.queryByTestId(BOTON)).toBeNull();
      expect(screen.queryByText('Registrar pago')).toBeNull();
      expect(screen.queryByText(MOTIVO_TERMINAL, { exact: true })).not.toBeNull(); // solo la línea, nunca un motivo de botón
      expect(screen.queryAllByText(MOTIVO_TERMINAL)).toHaveLength(1);
      expect(escriturasHechas(c)).toBe(0);
      r.unmount();
    }
  });

  test('[p4-cubierta] nunca «Cubierta» ni «Cuota N pagada.»: el estado es «Omitida»', async () => {
    for (const d of [omitida(), omitidaConPagoOfrecido()]) {
      const { r } = await abrir(d);
      expect(screen.getByTestId('prevision-estado')).toHaveTextContent('Omitida');
      expect(screen.queryByText(/Cubierta/)).toBeNull();
      expect(screen.queryByText(/Pagada/)).toBeNull();
      expect(screen.queryByTestId('detalle-cuota-pagada')).toBeNull();
      expect(screen.queryByText(/^Cuota \d+ pagada\.$/)).toBeNull();
      // Sin realidad activa la frase de «no ha movido dinero» se conserva (T-C1-32c): solo se suprime en la cubierta con pago real.
      expect(screen.getByText(TEXTO_NO_MUEVE)).toBeTruthy();
      r.unmount();
    }
  });

  test('[p4-genericas] sin acciones genéricas: ni registrar, ni «Ya lo registré», ni «No hubo este mes», ni «Dar por cubierta», ni «Más»/reabrir', async () => {
    for (const d of [omitida(), omitidaConPagoOfrecido()]) {
      const { r } = await abrir(d);
      for (const id of ['prevision-accion-registrar', 'prevision-accion-ya', 'prevision-accion-omitir', 'prevision-accion-dar-por-cubierta', 'prevision-mas']) {
        expect(screen.queryByTestId(id)).toBeNull();
      }
      for (const t of ['Ya lo registré', 'No hubo este mes', 'Dar por cubierta', 'Reabrir']) expect(screen.queryByText(t)).toBeNull();
      expect(screen.queryByText(MOTIVO_CUOTA)).toBeNull(); // el motivo genérico de cuota no se pinta como acción
      r.unmount();
    }
  });

  test('[p4-abierta] la OMITIDA no se trata como ABIERTA: línea terminal literal y estado distinto de «Previsto»', async () => {
    for (const d of [omitida(), omitidaConPagoOfrecido()]) {
      const { r } = await abrir(d);
      expect(screen.getByTestId('detalle-cuota-terminal')).toHaveTextContent('Esta previsión ya no está pendiente: aquí solo se consulta.');
      expect(screen.getByTestId('prevision-estado')).not.toHaveTextContent('Previsto');
      expect(screen.queryByTestId('detalle-cuota-aviso')).toBeNull();
      r.unmount();
    }
  });
});
