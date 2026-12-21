// ============================================================
// GAPTO MOBILE 2027
// Fichero: cli_17aa_flag.test.tsx
// Ruta: mobile/__tests__/cli_17aa_flag.test.tsx
// Descripción: «Liquidar» desde la ficha de contraparte con el flag del cliente ENCENDIDO (decisión 17aa; la app lo lleva apagado, SALDAR_EXPUESTO = false, hasta la decisión de cierre): se prueba con `botonSaldarVisible` simulado a verdadero que PatrimonioFlujo lleva la acción de A2 «Saldar» hasta la ficha y que «Liquidar» entrega el tercero y el nombre; sin `tercero_id` en L-PAT-F (hoy el servidor no lo envía) no hay botón. Un módulo aparte para no tocar el flag de las demás suites.
// Versión: 0.1.0 (F06 1221 CLI · decisión 17aa, regla 17ao)
// ============================================================

import './tiempos_rn';
import { fireEvent, render, screen } from '@testing-library/react-native';
import React from 'react';
import { SafeAreaProvider } from 'react-native-safe-area-context';

import type { ClienteApi, Respuesta } from '../src/api/cliente';
import type { ClienteContratos } from '../src/api/contratos';
import type { AgregadoPat, ClientePat, ComponentePat } from '../src/api/patrimonio_pat';
import { PatrimonioFlujo } from '../src/screens/PatrimonioScreens';
import { ProveedorTema } from '../src/theme/tema';
import { resumen } from './b3ui_pat_fixtures';

jest.mock('../src/domain/saldar', () => ({ ...jest.requireActual('../src/domain/saldar'), botonSaldarVisible: () => true }));

const METRICAS = { frame: { x: 0, y: 0, width: 393, height: 852 }, insets: { top: 59, left: 0, right: 0, bottom: 34 } };
const ok = <T,>(datos: T) => ({ tipo: 'OK', datos }) as Respuesta<T>;
const ag = (estado: AgregadoPat['estado'], importe: string | null): AgregadoPat => ({ estado, importe, motivos: [], faltan: [], no_incluidos: [] });
const par = (a: AgregadoPat) => ({ MI_PARTE: a, TOTAL: a });
const pos = (id: string): ComponentePat => ({ tipo: 'POSICION', id, nombre: 'Cena', moneda: 'EUR', estado: 'CONOCIDO', total: '600.00', mi_parte: '600.00', porcentaje_propio: '100.0000', motivos: [], detalle: { tipo: 'DERECHO_COBRO' } });
const NA = ag('NO_APLICA', null);

function montar(conTercero: boolean, onSaldar: jest.Mock) {
  const r = resumen();
  const datos = {
    ...r,
    te_deben: {
      ...r.te_deben, exhaustivo: true, motivos_no_exhaustivo: [], te_deben: par(ag('CONOCIDO', '600.00')), debes: par(NA),
      contrapartes: [{ actor_id: 'a1', nombre: 'Ana Prueba', ...(conTercero ? { tercero_id: 'ter-ana' } : {}), te_debe: par(ag('CONOCIDO', '600.00')), debes: par(NA), posiciones: [pos('p1')] }],
    },
  };
  const pat = { resumen: jest.fn(async () => ok(datos)) } as unknown as ClientePat;
  render(
    <SafeAreaProvider initialMetrics={METRICAS}>
      <ProveedorTema forzar="light">
        <PatrimonioFlujo pat={pat} cliente={{} as ClienteApi} contratos={{} as ClienteContratos} nuevoId={() => 'x'} ahora={() => new Date(2026, 11, 13, 12)} onGestionar={jest.fn()} onSaldar={onSaldar} />
      </ProveedorTema>
    </SafeAreaProvider>,
  );
}

describe('17aa · Liquidar con el flag encendido', () => {
  test('desde el flujo de Patrimonio, «Liquidar» entrega el tercero y el nombre a A2', async () => {
    const onSaldar = jest.fn();
    montar(true, onSaldar);
    fireEvent.press(await screen.findByTestId('pat-linea-te-deben'));
    fireEvent.press(await screen.findByTestId('contraparte-a1'));
    fireEvent.press(await screen.findByTestId('contraparte-liquidar'));
    expect(onSaldar).toHaveBeenCalledWith({ terceroId: 'ter-ana', nombre: 'Ana Prueba' });
  });
  test('sin tercero conocido no hay botón aunque el flag esté encendido', async () => {
    const onSaldar = jest.fn();
    montar(false, onSaldar);
    fireEvent.press(await screen.findByTestId('pat-linea-te-deben'));
    fireEvent.press(await screen.findByTestId('contraparte-a1'));
    await screen.findByTestId('contraparte-total-texto');
    expect(screen.queryByTestId('contraparte-liquidar')).toBeNull();
  });
});
