// ============================================================
// GAPTO MOBILE 2027
// Fichero: pest4_pestanas_1221.test.tsx
// Ruta: mobile/__tests__/pest4_pestanas_1221.test.tsx
// Descripción: PEST-4 (decisiones 17bp-a, 17bp-b y 17bq-4). (1) Regla visual de 4 o más pestañas en `SelectorPestanas`: una fila, todas del MISMO ancho (flex 1, base 0), texto a 12 px en
//   una línea con puntos suspensivos si no cabe (sin encoger la letra); con letra grande (Muy grande), 2×2; con 2–3 pestañas el aspecto de siempre (`Segmentado unaLinea`). La heredan el detalle
//   del contrato (Resumen · Personas · Condiciones · Fianza) y cualquier ficha con 4 (una cuenta con una cuarta pestaña). (2) El ALTA de cuenta con el formato de la ficha: pestañas Datos · Podrá;
//   Historial solo en la ficha de una cuenta ya creada; «Condiciones» (F07) no existe en el alta; el pie «Crear cuenta» solo en Datos; el borrador es uno y se conserva al cambiar de pestaña.
// Versión: 0.1.0 (F06 1221 PEST-4)
// ============================================================

import './tiempos_rn';
import { act, fireEvent, render, screen } from '@testing-library/react-native';
import React from 'react';
import { Dimensions, StyleSheet, Text } from 'react-native';
import { SafeAreaProvider } from 'react-native-safe-area-context';

import type { Respuesta } from '../src/api/cliente';
import type { ClienteCuentas, OpcionesAlta, PayloadAltaCuenta } from '../src/api/cuentas';
import { SelectorPestanas } from '../src/components/FichaPestanas';
import { PESTANAS_CONTRATO } from '../src/domain/contrato_pestanas';
import { mostrarPieCrearCuenta, PESTANAS_ALTA_CUENTA, PESTANAS_CUENTA } from '../src/domain/fichaCuenta';
import { LETRA_GRANDE_DESDE, modoPestanas, TAMANO_PESTANA_FILA } from '../src/domain/pestanas_regla';
import { ContratoDetalleScreen } from '../src/screens/ContratosScreen';
import { NuevaCuentaScreen } from '../src/screens/NuevaCuentaScreen';
import { ProveedorTema } from '../src/theme/tema';
import { TACTIL_MIN } from '../src/theme/tokens';
import { AHORA, clienteContratos, detalle, METRICAS, nuevoId, ok, reiniciarIds } from './contratos_fixtures';

type Tamano = 'NORMAL' | 'GRANDE' | 'MUY_GRANDE';
const envolver = (hijo: React.ReactNode, tamano: Tamano = 'NORMAL') => (
  <SafeAreaProvider initialMetrics={METRICAS}><ProveedorTema inicial={{ tema: 'CLARO', acento: 'VERDE', tamano }}>{hijo}</ProveedorTema></SafeAreaProvider>
);
const estilo = (id: string) => StyleSheet.flatten(screen.getByTestId(id).props.style);
const grupo = (etiqueta: string) => StyleSheet.flatten(screen.getByLabelText(etiqueta).props.style);
const textoDe = (id: string) => screen.getByTestId(id).findByType(Text);
const pulsar = async (id: string) => act(async () => fireEvent.press(screen.getByTestId(id)));

const CUATRO = [{ valor: 'A', etiqueta: 'Datos' }, { valor: 'B', etiqueta: 'Podrá' }, { valor: 'C', etiqueta: 'Condiciones de la póliza muy largas' }, { valor: 'D', etiqueta: 'Historial' }] as const;
const TRES = [{ valor: 'A', etiqueta: 'Datos' }, { valor: 'B', etiqueta: 'Podrá' }, { valor: 'C', etiqueta: 'Historial' }];

function selector(opciones: readonly { valor: string; etiqueta: string }[], tamano: Tamano = 'NORMAL') {
  return render(envolver(<SelectorPestanas<string> testIDBase="p" etiquetaGrupo="Secciones" opciones={opciones} valor="A" onCambiar={() => undefined} />, tamano));
}

// ------------------------------------------------------------------ dominio
describe('PEST4 · regla de dominio', () => {
  test('4 o más: fila con letra normal o «Grande»; 2×2 con letra «Muy grande»; 2–3: aspecto de siempre; texto a 12 px', () => {
    expect(TAMANO_PESTANA_FILA).toBe(12);
    expect(modoPestanas(4, 17)).toBe('FILA');
    expect(modoPestanas(4, 17 * 1.15)).toBe('FILA');
    expect(modoPestanas(4, 17 * 1.35)).toBe('REJILLA');
    expect(modoPestanas(5, 17)).toBe('FILA');
    expect(modoPestanas(3, 17)).toBe('ESTANDAR');
    expect(modoPestanas(2, 17 * 1.35)).toBe('ESTANDAR');
    expect(LETRA_GRANDE_DESDE).toBeGreaterThan(17 * 1.15);
    expect(LETRA_GRANDE_DESDE).toBeLessThan(17 * 1.35);
  });

  test('alta de cuenta: Datos · Podrá, sin Historial ni Condiciones; la ficha ya creada conserva Datos · Podrá · Historial; el pie solo en Datos', () => {
    expect(PESTANAS_ALTA_CUENTA.map((x) => x.etiqueta)).toEqual(['Datos', 'Podrá']);
    expect(PESTANAS_CUENTA.map((x) => x.etiqueta)).toEqual(['Datos', 'Podrá', 'Historial']);
    expect(mostrarPieCrearCuenta('DATOS')).toBe(true);
    expect(mostrarPieCrearCuenta('PODRA')).toBe(false);
  });
});

// ------------------------------------------------------------------ selector
describe('PEST4 · SelectorPestanas con 4 pestañas', () => {
  test('letra normal: una fila de 4, todas del MISMO ancho (flex 1, base 0, minWidth 0), sin rejilla', () => {
    selector(CUATRO);
    const g = grupo('Secciones');
    expect(g.flexDirection).toBe('row');
    expect(g.flexWrap).toBeUndefined();
    const med = ['A', 'B', 'C', 'D'].map((v) => { const st = estilo(`p-${v}`); expect(st.minHeight).toBeGreaterThanOrEqual(TACTIL_MIN); return [st.flex, st.flexBasis, st.minWidth, st.width, st.flexGrow]; });
    expect(med).toEqual(Array(4).fill([1, 0, 0, undefined, undefined]));
  });

  test('texto a 12 px, una línea, con puntos suspensivos y sin encoger la letra ni escalarla con el sistema', () => {
    selector(CUATRO);
    for (const v of ['A', 'B', 'C', 'D']) {
      const t = textoDe(`p-${v}`);
      expect(StyleSheet.flatten(t.props.style).fontSize).toBe(12);
      expect([t.props.numberOfLines, t.props.ellipsizeMode, t.props.allowFontScaling]).toEqual([1, 'tail', false]);
      expect(t.props.adjustsFontSizeToFit).toBeUndefined();
    }
  });

  test('letra «Grande» sigue en una fila a 12 px', () => {
    selector(CUATRO, 'GRANDE');
    expect(grupo('Secciones').flexWrap).toBeUndefined();
    expect(StyleSheet.flatten(textoDe('p-A').props.style).fontSize).toBe(12);
  });

  test('letra «Muy grande» (x1,35): 2×2 con letra grande (rejilla del 48 %), sin los 12 px', () => {
    selector(CUATRO, 'MUY_GRANDE');
    expect(grupo('Secciones').flexWrap).toBe('wrap');
    for (const v of ['A', 'B', 'C', 'D']) {
      const st = estilo(`p-${v}`);
      expect([st.flexBasis, st.width]).toEqual(['48%', '48%']);
      expect(StyleSheet.flatten(textoDe(`p-${v}`).props.style).fontSize * Dimensions.get('window').fontScale).toBeGreaterThan(12);   // tamaño pintado
    }
  });

  test('roles: tablist y tab con selected; la elegida con borde de acento', () => {
    selector(CUATRO);
    expect(screen.getByLabelText('Secciones').props.accessibilityRole).toBe('tablist');
    expect(screen.getByTestId('p-A').props.accessibilityRole).toBe('tab');
    expect(screen.getByTestId('p-A').props.accessibilityState.selected).toBe(true);
    expect(screen.getByTestId('p-B').props.accessibilityState.selected).toBe(false);
  });

  test('con 3 pestañas conserva su aspecto (Segmentado de una fila, letra del cuerpo que se ajusta, sin puntos suspensivos)', () => {
    selector(TRES);
    const st = estilo('p-A');
    expect([st.flex, st.flexBasis, st.minWidth]).toEqual([1, undefined, 0]);
    const t = textoDe('p-A');
    expect([t.props.adjustsFontSizeToFit, t.props.ellipsizeMode]).toEqual([true, undefined]);
    expect(StyleSheet.flatten(t.props.style).fontSize).not.toBe(12);
  });

  test('una ficha de cuenta que llegue a 4 pestañas hereda la regla (Datos · Podrá · Historial + una cuarta)', () => {
    selector([...PESTANAS_CUENTA, { valor: 'EXTRA', etiqueta: 'Otra' }]);
    expect(StyleSheet.flatten(textoDe('p-DATOS').props.style).fontSize).toBe(12);
    expect(estilo('p-EXTRA').flexBasis).toBe(0);
  });
});

describe('PEST4 · el detalle del contrato hereda la regla', () => {
  test('Resumen · Personas · Condiciones · Fianza: misma fila, mismo ancho, 12 px y puntos suspensivos', () => {
    reiniciarIds();
    const cliente = clienteContratos({ contrato: jest.fn(async () => ok({ contrato: detalle() })) });
    render(envolver(<ContratoDetalleScreen contratos={cliente} contratoId="c1" nuevoId={nuevoId} ahora={AHORA}
      onAtras={jest.fn()} onCambios={jest.fn()} onTercero={jest.fn()} onSucesor={jest.fn()} onTratamientos={jest.fn()} onFianza={jest.fn()} />));
    return screen.findByTestId('contrato-pestana-RESUMEN').then(() => {
      for (const x of PESTANAS_CONTRATO) {
        const st = estilo(`contrato-pestana-${x.valor}`);
        expect([st.flex, st.flexBasis, st.minWidth]).toEqual([1, 0, 0]);
        const t = textoDe(`contrato-pestana-${x.valor}`);
        expect([StyleSheet.flatten(t.props.style).fontSize, t.props.numberOfLines, t.props.ellipsizeMode]).toEqual([12, 1, 'tail']);
      }
    });
  });
});

// ------------------------------------------------------------------ alta de cuenta
const YO = 'a0000000-0000-4000-8000-000000000001';
const OPCIONES: OpcionesAlta = {
  tipos: [
    { tipo: 'CORRIENTE', naturaleza: 'ACTIVO', computa_liquidez: true, computa_patrimonio: true, permite_negativo: false, banco: 'OBLIGATORIO', capacidades_propuestas: ['PAGAR_GASTO', 'TRANSFERIR_ENTRADA'] },
    { tipo: 'EFECTIVO', naturaleza: 'ACTIVO', computa_liquidez: true, computa_patrimonio: true, permite_negativo: false, banco: 'NO_ADMITE', capacidades_propuestas: ['PAGAR_GASTO'] },
  ],
  bancos: [],
  actores: [{ actor_id: YO, yo: true, nombre: 'Tú' }],
};
async function abrirAlta() {
  const altas: PayloadAltaCuenta[] = [];
  const cuentas = {
    opcionesAlta: jest.fn(async () => ({ tipo: 'OK', datos: OPCIONES }) as Respuesta<OpcionesAlta>),
    altaCuenta: jest.fn(async (c: PayloadAltaCuenta) => { altas.push(c); return { tipo: 'OK', datos: { cuenta: { cuenta_id: 'c1', nombre: 'Efectivo' }, idempotente: false } } as unknown as Respuesta<never>; }),
  } as unknown as ClienteCuentas;
  render(envolver(<NuevaCuentaScreen cuentas={cuentas} cliente={{} as never} contratos={{ anadirRoles: jest.fn() } as never} nuevoId={nuevoId} ahora={AHORA} onCerrar={jest.fn()} />));
  await screen.findByTestId('cuenta-nueva');
  return { altas };
}

describe('PEST4 · alta de cuenta con el formato de la ficha (17bp-a)', () => {
  test('pestañas Datos · Podrá, Datos por defecto; sin Historial ni Condiciones', async () => {
    reiniciarIds();
    await abrirAlta();
    expect(screen.getByTestId('cuenta-nueva-pestana-DATOS').props.accessibilityState.selected).toBe(true);
    expect(screen.getByTestId('cuenta-nueva-pestana-PODRA')).toBeTruthy();
    expect(screen.queryByTestId('cuenta-nueva-pestana-HISTORIAL')).toBeNull();
    expect(screen.queryByTestId('cuenta-nueva-pestana-CONDICIONES')).toBeNull();
    expect(screen.queryByText('Historial')).toBeNull();
    expect(screen.queryByText('Condiciones')).toBeNull();
    expect(screen.getByTestId('cuenta-tipo-EFECTIVO')).toBeTruthy();
    expect(screen.queryByTestId('cuenta-podra')).toBeNull();
  });

  test('Podrá: su cuerpo solo en su pestaña, sin pie «Crear cuenta»; sin tipo, la indicación de elegirlo en Datos', async () => {
    await abrirAlta();
    expect(screen.getByTestId('cuenta-crear')).toBeTruthy();
    await pulsar('cuenta-nueva-pestana-PODRA');
    expect(screen.queryByTestId('cuenta-crear')).toBeNull();
    expect(screen.queryByTestId('cuenta-nueva-pie')).toBeNull();
    expect(screen.queryByTestId('cuenta-tipo-EFECTIVO')).toBeNull();
    expect(screen.getByTestId('cuenta-podra-sin-tipo')).toBeTruthy();
    await pulsar('cuenta-nueva-pestana-DATOS');
    await pulsar('cuenta-tipo-EFECTIVO');
    expect(screen.queryByTestId('cuenta-podra')).toBeNull();   // con tipo elegido, «Podrá» sigue fuera de Datos
    await pulsar('cuenta-nueva-pestana-PODRA');
    expect(screen.getByTestId('cuenta-podra')).toBeTruthy();
    expect(screen.getByTestId('cuenta-podra-PAGAR_GASTO').props.value).toBe(true);
    expect(screen.queryByTestId('cuenta-podra-sin-tipo')).toBeNull();
  });

  test('el borrador es UNO: lo tecleado en Datos y lo cambiado en Podrá se conservan y se envían al crear (mismo payload)', async () => {
    const { altas } = await abrirAlta();
    await pulsar('cuenta-tipo-EFECTIVO');
    fireEvent.changeText(screen.getByTestId('cuenta-nombre'), 'Efectivo');
    await pulsar('cuenta-nueva-pestana-PODRA');
    await act(async () => { fireEvent(screen.getByTestId('cuenta-podra-PAGAR_GASTO'), 'valueChange', false); });
    await pulsar('cuenta-nueva-pestana-DATOS');
    expect(screen.getByTestId('cuenta-nombre').props.value).toBe('Efectivo');
    expect(screen.getByTestId('cuenta-crear').props.accessibilityState.disabled).toBe(false);
    await pulsar('cuenta-crear');
    expect(altas).toHaveLength(1);
    expect(altas[0]).toMatchObject({ tipo: 'EFECTIVO', nombre: 'Efectivo', capacidades: [] });
    expect(await screen.findByTestId('cuenta-nueva-hecho')).toBeTruthy();
  });

  test('las pestañas del alta van en la fila de 2 (aspecto de siempre), no en la regla de 4', async () => {
    await abrirAlta();
    const t = textoDe('cuenta-nueva-pestana-DATOS');
    expect(t.props.adjustsFontSizeToFit).toBe(true);
    expect(StyleSheet.flatten(t.props.style).fontSize).not.toBe(12);
  });
});
