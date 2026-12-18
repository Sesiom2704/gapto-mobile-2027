// ============================================================
// GAPTO MOBILE 2027
// Fichero: c1a1_b_detalle_desde_cuadro.test.tsx
// Ruta: mobile/__tests__/c1a1_b_detalle_desde_cuadro.test.tsx
// Descripcion: C1-A1 bloque B (F06-18), lado CLIENTE. La fila del cuadro de la hipoteca registrada abre el detalle canonico de la cuota solo con `prevision_id` valido dado por el servidor (L-HIP, E-6); sin el campo (servidor anterior) o con un valor no UUID la fila no es navegable (fail-closed). Al volver se relee la hipoteca y, si la prevision abierta ya no esta, aviso G-ID-RETORNO. No hay campos de entrada: miles al teclear y buscador de terceros no aplican.
// Version: 0.1.0 (F06 C1-A1 bloque B; decision 17i)
//   0.1.1 (1217i SERIE-2): sin JSON.stringify de props.children (estructura circular); el aviso se busca en screen.toJSON().
// ============================================================

import './tiempos_rn';
import { fireEvent, render, screen, waitFor } from '@testing-library/react-native';
import React from 'react';
import { SafeAreaProvider } from 'react-native-safe-area-context';

import type { ClienteApi } from '../src/api/cliente';
import type { Hipoteca } from '../src/api/hipoteca';
import { previsionesDe, previsionIdDeCuota, retornoCoherente, TEXTO_HIPOTECA_CAMBIADA } from '../src/domain/hipoteca';
import { HipotecaCuadroScreen } from '../src/screens/HipotecaCuadroScreen';
import { ProveedorTema } from '../src/theme/tema';
import { hipoteca as hipotecaBase } from './hipoteca_fixtures';
import { METRICAS, nuevoId, ok } from './uxf_c1_fixtures';

jest.mock('expo-font', () => ({ ...jest.requireActual('expo-font'), isLoaded: () => true }));

const uuid = (n: number) => `00000000-0000-4000-8000-${String(n).padStart(12, '0')}`;

/** L-HIP con `prevision_id` por fila (servidor con E-6), salvo las que se indiquen sin id. */
function conIds(sin: number[] = [], desplazar = 0): Hipoteca {
  const h = hipotecaBase();
  const cuotas = h.cuotas.map((q) => (sin.includes(q.numero) ? { ...q, prevision_id: null } : { ...q, prevision_id: uuid(q.numero + desplazar) }));
  return { ...h, cuotas, proxima_cuota: cuotas.find((q) => q.numero === h.proxima_cuota?.numero) ?? null };
}

function montar(lecturas: Hipoteca[], conAbrir = true) {
  let i = 0;
  const cli = {
    hipotecaDePropiedad: jest.fn(async () => ok({ hipoteca: lecturas[Math.min(i++, lecturas.length - 1)] })),
  } as unknown as ClienteApi;
  const onAbrirCuota = jest.fn();
  const ui = (retorno: number) => (
    <SafeAreaProvider initialMetrics={METRICAS}>
      <ProveedorTema forzar="light">
        <HipotecaCuadroScreen cliente={cli} propiedadId="p1" ahora={() => new Date(2026, 5, 25, 10)} nuevoId={nuevoId} onCerrar={jest.fn()}
          onAbrirCuota={conAbrir ? onAbrirCuota : undefined} retorno={retorno} />
      </ProveedorTema>
    </SafeAreaProvider>
  );
  const r = render(ui(0));
  return { cli, onAbrirCuota, volver: (n: number) => r.rerender(ui(n)) };
}

describe('C1-A1 B · dominio puro', () => {
  test('[b-dom-id] previsionIdDeCuota: UUID valido si; ausente, null, vacio o no UUID no', () => {
    expect(previsionIdDeCuota({ prevision_id: uuid(1) })).toBe(uuid(1));
    expect(previsionIdDeCuota({ prevision_id: uuid(1).toUpperCase() })).toBe(uuid(1));
    expect(previsionIdDeCuota({})).toBeNull();
    expect(previsionIdDeCuota({ prevision_id: null })).toBeNull();
    expect(previsionIdDeCuota({ prevision_id: '' })).toBeNull();
    expect(previsionIdDeCuota({ prevision_id: 'cuota-3' })).toBeNull();
  });
  test('[b-dom-retorno] retornoCoherente: solo si la prevision sigue en la hipoteca releida', () => {
    const h = conIds();
    expect(previsionesDe(h).length).toBe(h.cuotas.length);
    expect(retornoCoherente(h, uuid(3))).toBe(true);
    expect(retornoCoherente(conIds([3]), uuid(3))).toBe(false);
    expect(retornoCoherente(conIds([], 500), uuid(3))).toBe(false);
    expect(retornoCoherente(null, uuid(3))).toBe(false);
  });
  test('[b-dom-texto] el aviso de retorno es el del borrador del mandato', () => {
    expect(TEXTO_HIPOTECA_CAMBIADA).toBe('La hipoteca de esta propiedad ha cambiado. Vuelve a abrirla.');
  });
});

describe('C1-A1 B · cuadro de la hipoteca', () => {
  test('[b-nav] con prevision_id valido, pulsar la fila abre el detalle de ESA prevision (terminal, realizada y abierta)', async () => {
    const h = conIds();
    const { onAbrirCuota } = montar([h]);
    await waitFor(() => screen.getByTestId('hip-cuadro'));
    for (const q of h.cuotas.filter((x) => screen.queryByTestId(`hip-fila-${x.numero}`))) {
      fireEvent.press(screen.getByTestId(`hip-fila-${q.numero}`));
      expect(onAbrirCuota).toHaveBeenLastCalledWith(uuid(q.numero));
    }
    expect(onAbrirCuota).toHaveBeenCalled();
  });

  test('[b-fail-closed] sin prevision_id (servidor anterior) o sin onAbrirCuota la fila no navega', async () => {
    const h = conIds([3]);
    const { onAbrirCuota } = montar([h]);
    await waitFor(() => screen.getByTestId('hip-cuadro'));
    fireEvent.press(screen.getByTestId('hip-fila-3'));
    expect(onAbrirCuota).not.toHaveBeenCalled();
    expect(screen.getByTestId('hip-fila-3').props.accessibilityRole).not.toBe('button');
  });

  test('[b-sin-prop] sin la prop onAbrirCuota el cuadro es el de siempre', async () => {
    const { onAbrirCuota } = montar([conIds()], false);
    await waitFor(() => screen.getByTestId('hip-cuadro'));
    fireEvent.press(screen.getByTestId('hip-fila-3'));
    expect(onAbrirCuota).not.toHaveBeenCalled();
  });

  test('[b-retorno-ok] al volver con la prevision aun en la hipoteca: se relee y no hay aviso', async () => {
    const { cli, onAbrirCuota, volver } = montar([conIds(), conIds()]);
    await waitFor(() => screen.getByTestId('hip-cuadro'));
    fireEvent.press(screen.getByTestId('hip-fila-3'));
    expect(onAbrirCuota).toHaveBeenCalledWith(uuid(3));
    volver(1);
    await waitFor(() => expect((cli.hipotecaDePropiedad as jest.Mock).mock.calls.length).toBe(2));
    await waitFor(() => screen.getByTestId('hip-cuadro'));
    expect(screen.queryByTestId('hip-aviso')).toBeNull();
  });

  test('[b-retorno-cambiada] al volver con la prevision ya fuera de la hipoteca: aviso G-ID-RETORNO', async () => {
    const { volver } = montar([conIds(), conIds([], 500)]);
    await waitFor(() => screen.getByTestId('hip-cuadro'));
    fireEvent.press(screen.getByTestId('hip-fila-3'));
    volver(1);
    await waitFor(() => screen.getByTestId('hip-aviso'));
    expect(JSON.stringify(screen.toJSON())).toContain(TEXTO_HIPOTECA_CAMBIADA);
  });

  test('[b-sin-swipe] las filas siguen sin swipe ni campos de entrada', async () => {
    montar([conIds()]);
    await waitFor(() => screen.getByTestId('hip-cuadro'));
    expect(screen.queryAllByTestId(/^swipe-/).length).toBe(0);
    expect(screen.queryAllByTestId(/-input$/).length).toBe(0);
  });
});
