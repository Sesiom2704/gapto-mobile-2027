// ============================================================
// GAPTO MOBILE 2027
// Fichero: n3_excluidas.test.tsx
// Ruta: mobile/__tests__/n3_excluidas.test.tsx
// Descripción: N3 · exclusión funcional transitiva (CONTRATO_N3_D3_D5_v0.4 §1.1 y §7.6; ADENDA_CONTRATO_N3_v0.4-A §3.2):
//   - aviso global sobre una excluida: se entra en `HipotecaCuadroScreen` y en `PagarCuotaScreen` (su pantalla de pago) con
//     una CONFIRMADA pendiente de una acción F1–F5 anterior; la píldora se cierra por toque y por tiempo, solo esa clave;
//     fuera de la píldora el toque llega a la pantalla, cuya navegación no cambia;
//   - las excluidas no generan avisos de cola por ninguna vía: ni directa (fuente sin la cola ni `useAccionFinanciera`) ni
//     indirecta (con la cola REAL del cliente montada como aviso global, el pago completo de la cuota no encola nada);
//   - `Chip` por defecto dentro de una excluida (el reparto propuesto del pago) se pinta como en B: «✓ », `accentSurface`
//     y borde de acento, sin la variante `segmento`.
//   El diff vacío de los ficheros prohibidos y el cierre transitivo recalculado van en la evidencia de (ii) y (iii).
// Versión: 0.1.0 (F06 UXF N3 D3–D5, CONTRATO_N3_D3_D5_v0.4 (d3d0d3cf…2a5a) + ADENDA_CONTRATO_N3_v0.4-A (fcdba7cd…d61b); rama t6-n3-d3d5, sin integrar)
// Versión: 0.2.0 (F06 1221 BOTON-A · 17bn: ajuste mínimo por el botón A en formularios)
// ============================================================

import './tiempos_rn';
import AsyncStorage from '@react-native-async-storage/async-storage';
import { act, fireEvent, render, screen, waitFor } from '@testing-library/react-native';
import React from 'react';
import { StyleSheet, View } from 'react-native';
import { SafeAreaProvider } from 'react-native-safe-area-context';

import type { ClienteApi, Respuesta } from '../src/api/cliente';
import type { Hipoteca } from '../src/api/hipoteca';
import { AvisosCola, CIERRE_CONFIRMADA_MS, colaDe } from '../src/components/ColaAccionRapida';
import { HipotecaCuadroScreen } from '../src/screens/HipotecaCuadroScreen';
import type { ColaAccionRapida, IntencionCola } from '../src/state/colaAccionRapida';
import { ProveedorTema } from '../src/theme/tema';
import { coloresDe } from '../src/theme/tokens';
import { CTA, CTA2, hipoteca, PARTES } from './hipoteca_fixtures';

jest.mock('expo-font', () => ({ ...jest.requireActual('expo-font'), isLoaded: () => true }));

declare const __dirname: string;
const fs: { readFileSync(f: string, e: 'utf8'): string } = require('fs');
const path: { join(...p: string[]): string } = require('path');
const fuente = (rel: string) => fs.readFileSync(path.join(__dirname, '..', rel), 'utf8');

const METRICAS = { frame: { x: 0, y: 0, width: 393, height: 852 }, insets: { top: 59, left: 0, right: 0, bottom: 34 } };
const ok = <T,>(datos: T) => ({ tipo: 'OK', datos }) as Respuesta<T>;
const CUENTAS = [{ cuenta_id: CTA, nombre: 'Cuenta Nómina', moneda: 'EUR' }, { cuenta_id: CTA2, nombre: 'Cuenta Común', moneda: 'EUR' }];
let n = 0;
const nuevoId = () => `00000000-0000-4000-8000-${String(++n).padStart(12, '0')}`;
const hay = (id: string) => screen.queryByTestId(id) !== null;
const pulsar = async (id: string) => act(async () => fireEvent.press(screen.getByTestId(id)));

function clienteCuadro(inicial: Hipoteca = hipoteca()) {
  const api = {
    hipotecaDePropiedad: jest.fn(async () => ok({ hipoteca: inicial })),
    cuentasElegibles: jest.fn(async (op: string) => ok({ operacion: op, cuentas: CUENTAS })),
    pagarCuotaHipoteca: jest.fn(async () => ok({ idempotente: false, hecho_id: 'h3', hipoteca: hipoteca({ cuotas_pagadas: 3 }) })),
    revisarTipoHipoteca: jest.fn(async () => ok({ idempotente: false, hipoteca: hipoteca({ cuota_vigente: '1010.00' }) })),
  };
  return api as typeof api & ClienteApi;
}

/** Cola simulada con una CONFIRMADA de una acción anterior (F1, cobro en «Pendiente con»). */
class ColaFalsa {
  lista = new Map<string, IntencionCola>();
  private oyentes = new Set<(l: IntencionCola[]) => void>();
  cerrar = jest.fn((k: string) => {
    if (this.lista.get(k)?.estado !== 'CONFIRMADA') return;
    this.lista.delete(k);
    this.oyentes.forEach((o) => o(this.intenciones()));
  });
  deshacer = jest.fn();
  descartar = jest.fn();
  reintentar = jest.fn();
  enviarTrasAusencia = jest.fn();
  intenciones() {
    return [...this.lista.values()];
  }
  poner(...is: IntencionCola[]) {
    for (const i of is) this.lista.set(i.clave, i);
    this.oyentes.forEach((o) => o(this.intenciones()));
  }
  suscribir(o: (l: IntencionCola[]) => void) {
    this.oyentes.add(o);
    return () => {
      this.oyentes.delete(o);
    };
  }
}
function confirmada(clave: string): IntencionCola {
  const ahora = Date.now();
  return {
    clave, ruta: 'COBRO_POSICION', recursoId: clave, payload: { intencion_id: `i-${clave}` }, intencionId: `i-${clave}`, instante: ahora, vence: ahora + 5000,
    textos: { enCurso: 'Cobrando… · Tania · 15,00 €', confirmada: 'Cobro registrado · Tania · 15,00 €', comprobando: '', pendiente: '' },
    estado: 'CONFIRMADA', envios: 1, intentos: 1, pregunta: false, mensaje: 'Cobro registrado · Tania · 15,00 €',
  };
}

function montar(cli: ClienteApi, cola: ColaFalsa | ColaAccionRapida, onCerrar = jest.fn()) {
  render(
    <SafeAreaProvider initialMetrics={METRICAS}>
      <ProveedorTema forzar="light">
        <View style={{ flex: 1 }}>
          <HipotecaCuadroScreen cliente={cli} propiedadId="p1" ahora={() => new Date(2026, 5, 25, 10)} nuevoId={nuevoId} leerPropuesta={jest.fn(async () => PARTES)} onCerrar={onCerrar} />
          <AvisosCola cola={cola as unknown as ColaAccionRapida} global />
        </View>
      </ProveedorTema>
    </SafeAreaProvider>,
  );
  return onCerrar;
}
/** Cierra la CONFIRMADA por toque: el «Cerrar» de B o la píldora de la punta (el oráculo es el efecto). */
const cerrarConfirmada = async (k: string) => act(async () => fireEvent.press(screen.queryByTestId(`aviso-rapida-${k}-cerrar`) ?? screen.getByTestId(`aviso-rapida-${k}`)));

beforeEach(async () => {
  n = 0;
  await AsyncStorage.clear();
});

describe('§7.6 · aviso global sobre las excluidas (efecto visual de la superposición, no cambio de la excluida)', () => {
  test('HipotecaCuadroScreen: la píldora se cierra por toque, solo esa clave; fuera, la pantalla navega igual que en B', async () => {
    const cola = new ColaFalsa();
    const cli = clienteCuadro();
    const onCerrar = montar(cli, cola);
    await waitFor(() => screen.getByTestId('hip-cuadro'));
    // Las CONFIRMADA llegan con la excluida ya pintada (reloj real: así el cierre a 4000 ms no depende de la carga).
    await act(async () => cola.poner(confirmada('f1'), confirmada('f2')));
    expect([hay('aviso-rapida-f1'), hay('aviso-rapida-f2')]).toEqual([true, true]);
    await cerrarConfirmada('f1');
    expect(cola.cerrar.mock.calls).toEqual([['f1']]);
    expect([hay('aviso-rapida-f1'), hay('aviso-rapida-f2')]).toEqual([false, true]);
    expect(onCerrar).not.toHaveBeenCalled();
    expect(hay('hip-cuadro')).toBe(true);
    // Fuera de la píldora: el toque llega a la pantalla (navegación de B: «Pagar la cuota» abre el pago).
    await pulsar('hip-pagar');
    expect(hay('hip-pago')).toBe(true);
    expect(cola.cerrar.mock.calls).toEqual([['f1']]);
    for (const f of [cola.deshacer, cola.descartar, cola.reintentar, cola.enviarTrasAusencia]) expect(f).not.toHaveBeenCalled();
  });

  test('PagarCuotaScreen: con la CONFIRMADA visible, el pago funciona igual y la píldora se cierra sola a su tiempo', async () => {
    jest.useFakeTimers();
    try {
      const cola = new ColaFalsa();
      const cli = clienteCuadro();
      montar(cli, cola);
      await waitFor(() => screen.getByTestId('hip-pagar'));
      await pulsar('hip-pagar');
      expect(hay('hip-pago')).toBe(true);
      await waitFor(() => screen.getByTestId('hip-pago-reparto-propuesta'));
      await act(async () => cola.poner(confirmada('f1')));
      expect(hay('aviso-rapida-f1')).toBe(true);
      await act(async () => {
        jest.advanceTimersByTime(CIERRE_CONFIRMADA_MS - 1);
      });
      expect(hay('aviso-rapida-f1')).toBe(true);
      await act(async () => {
        jest.advanceTimersByTime(1);
      });
      expect(hay('aviso-rapida-f1')).toBe(false);
      expect(cola.cerrar.mock.calls).toEqual([['f1']]);
      expect(hay('hip-pago')).toBe(true); // la excluida sigue donde estaba
      expect(cli.pagarCuotaHipoteca).not.toHaveBeenCalled();
    } finally {
      jest.useRealTimers();
    }
  });
});

describe('§7.6 · las excluidas no encolan por ninguna vía', () => {
  test('directa: ni PagarCuotaScreen ni HipotecaCuadroScreen ni RevisarTipoScreen usan la cola ni useAccionFinanciera (fuente)', () => {
    for (const f of ['src/screens/PagarCuotaScreen.tsx', 'src/screens/HipotecaCuadroScreen.tsx', 'src/screens/RevisarTipoScreen.tsx']) {
      const t = fuente(f);
      expect(t).not.toMatch(/useAccionFinanciera|colaDe\(|ColaAccionRapida|AvisosCola/);
    }
  });
  test('indirecta: con la cola REAL del cliente montada como aviso global, entrar, pagar la cuota y volver no encola nada', async () => {
    const cli = clienteCuadro();
    const cola = colaDe(cli);
    montar(cli, cola);
    await waitFor(() => screen.getByTestId('hip-pagar'));
    await pulsar('hip-pagar');
    await waitFor(() => expect(screen.getByTestId('hip-pago-reparto-propuesta').props.accessibilityState).toMatchObject({ checked: true }));
    await pulsar('hip-pago-confirmar');
    expect(cli.pagarCuotaHipoteca).toHaveBeenCalledTimes(1);
    await waitFor(() => screen.getByTestId('hip-cuadro'));
    expect(cola.intenciones()).toEqual([]);
    expect(hay('avisos-rapida')).toBe(false);
  });
});

describe('§1.1 · Chip por defecto dentro de una excluida, idéntico a B', () => {
  test('el reparto propuesto del pago es un Chip ordinario: «✓ », accentSurface y borde de acento; ni rectángulo ni variante', async () => {
    const cli = clienteCuadro();
    montar(cli, new ColaFalsa());
    await waitFor(() => screen.getByTestId('hip-pagar'));
    await pulsar('hip-pagar');
    await waitFor(() => expect(screen.getByTestId('hip-pago-reparto-propuesta').props.accessibilityState).toMatchObject({ checked: true }));
    const st = StyleSheet.flatten(screen.getByTestId('hip-pago-reparto-propuesta').props.style);
    expect(st).toMatchObject({ borderColor: coloresDe('light').accent, backgroundColor: coloresDe('light').accentSurface });
    expect(st.borderRadius).toBe(8); // 17bn: dentro de un formulario el chip de opción es ya el botón A (rectángulo, radio.s)
    expect(screen.getByText(/^✓ Según la titularidad del préstamo/)).toBeTruthy();
    expect(fuente('src/screens/PagarCuotaScreen.tsx')).not.toContain('variante=');
    expect(fuente('src/screens/HipotecaCuadroScreen.tsx')).not.toContain('variante=');
  });
});
