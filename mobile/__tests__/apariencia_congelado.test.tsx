// ============================================================
// GAPTO MOBILE 2027
// Fichero: apariencia_congelado.test.tsx
// Ruta: mobile/__tests__/apariencia_congelado.test.tsx
// Descripción: Regresión del fallo del iPhone del 27-11 a las 12:56 (rama t6-apariencia): «You attempted to set the key
//   `fontSize` with the value `17` on an object that is meant to be immutable and has been frozen» (tokens.ts, bucle de
//   aplicarFactorTexto). React Native congela en desarrollo los estilos que recibe; aquí se congelan EN PROFUNDIDAD los
//   estilos vigentes de `tipo` e `importe` con deepFreezeAndThrowOnMutationInDev de React Native (como en el iPhone) y se cambia el tamaño: con la versión que mutaba en su sitio,
//   el cambio lanza TypeError (reproducido en scripts/dev/mutantes_t6_apariencia.py); con la escala inmutable, no.
// Versión: 0.1.0 (F06 T6 · W2 Apariencia, corrección del fallo del iPhone)
// ============================================================

import { fireEvent, render, screen } from '@testing-library/react-native';
import React from 'react';
import { Dimensions, Pressable, Text } from 'react-native';

import { ProveedorTema, useApariencia, useTema } from '../src/theme/tema';
import { aplicarFactorTexto, escalaDe, importe, tipo } from '../src/theme/tokens';

function congelarEnProfundidad<T>(o: T): T {
  if (o && typeof o === 'object' && !Object.isFrozen(o)) {
    Object.freeze(o);
    for (const v of Object.values(o as Record<string, unknown>)) congelarEnProfundidad(v);
  }
  return o;
}

// La MISMA función con la que React Native congela en desarrollo los estilos que recibe: sustituye cada propiedad por un
// setter que lanza «You attempted to set the key … frozen» (Object.freeze solo, en Jest, falla en silencio).
// eslint-disable-next-line @typescript-eslint/no-require-imports
const deepFreezeRN: (o: object) => void = require('react-native/Libraries/Utilities/deepFreezeAndThrowOnMutationInDev').default;

/** Congela lo que RN congelaría: cada estilo de `tipo` e `importe` que la app ha pasado a un <Text>. */
function congelarComoRN() {
  for (const k of Object.keys(tipo)) if (!Object.isFrozen(tipo[k])) deepFreezeRN(tipo[k] as object);
  for (const k of Object.keys(importe)) if (!Object.isFrozen(importe[k])) deepFreezeRN(importe[k] as object);
  for (const k of Object.keys(tipo)) congelarEnProfundidad(tipo[k]);
}

afterEach(() => aplicarFactorTexto(1));

test('con los estilos vigentes congelados en profundidad, cambiar el tamaño no lanza y da tamaños nuevos', () => {
  aplicarFactorTexto(1);
  congelarComoRN();
  const antes = tipo.body;
  expect(() => aplicarFactorTexto(1.35)).not.toThrow();
  expect(tipo.body.fontSize).toBeCloseTo(17 * 1.35, 2);
  expect(importe.hero.fontSize).toBeCloseTo(34 * 1.35, 2);
  expect(antes.fontSize).toBe(17); // el estilo anterior no se ha tocado
  expect(tipo.body).not.toBe(antes); // es un objeto nuevo
  congelarComoRN();
  expect(() => aplicarFactorTexto(1.15)).not.toThrow();
  expect(() => aplicarFactorTexto(1)).not.toThrow();
  expect(tipo.body).toBe(antes); // memorizado por factor
});

test('las escalas son inmutables y memorizadas; `tipo` es de solo lectura', () => {
  const e = escalaDe(1.15);
  expect(escalaDe(1.15)).toBe(e);
  expect(Object.isFrozen(e.tipo.body)).toBe(true);
  expect(Object.isFrozen(tipo)).toBe(true);
  const vigente = tipo.body;
  try {
    (tipo as Record<string, unknown>).body = { fontSize: 1 };
  } catch {
    // en modo estricto lanza; en cualquier caso no cambia
  }
  expect(tipo.body).toBe(vigente);
});

function Sonda() {
  useTema();
  const { cambiar } = useApariencia();
  return (
    <>
      <Text testID="t" style={tipo.body}>x</Text>
      <Pressable testID="muy-grande" onPress={() => cambiar({ tamano: 'MUY_GRANDE' })} />
    </>
  );
}

test('ruta del iPhone: pintar, congelar (como RN) y elegir Muy grande no rompe y el texto crece', () => {
  render(<ProveedorTema inicial={{ tema: 'CLARO', acento: 'VERDE', tamano: 'IPHONE' }}><Sonda /></ProveedorTema>);
  congelarComoRN();
  expect(() => fireEvent.press(screen.getByTestId('muy-grande'))).not.toThrow();
  const fs = Dimensions.get('window').fontScale;
  expect((screen.getByTestId('t').props.style as { fontSize: number }).fontSize * fs).toBeCloseTo(17 * 1.35, 1);
});
