// ============================================================
// GAPTO MOBILE 2027
// Fichero: apariencia_congelado.test.tsx
// Ruta: mobile/__tests__/apariencia_congelado.test.tsx
// Descripción: Regresión del fallo del iPhone del 27-11 a las 12:56 (rama t6-apariencia): «You attempted to set the key
//   `fontSize` with the value `17` on an object that is meant to be immutable and has been frozen» (tokens.ts, bucle de
//   aplicarFactorTexto). React Native congela en desarrollo los estilos que recibe; aquí se congelan EN PROFUNDIDAD los
//   estilos de la escala vigente con deepFreezeAndThrowOnMutationInDev de React Native (como en el iPhone) y se cambia el
//   tamaño: con una escala que se reescribe en su sitio, el cambio lanza (REPRO en scripts/dev/mutantes_t6_apariencia.py);
//   con la escala inmutable, no.
// Versión: 0.1.0 (F06 T6 · W2 Apariencia, corrección del fallo del iPhone)
// Versión: 0.2.0 (ADENDA_13 C; AJ-SET-APA-04): la escala se lee de `escalaDe(factor)` y, en la ruta del iPhone, del
//   proveedor con useEscala(); ya no hay `tipo`/`importe` globales ni aplicarFactorTexto.
// ============================================================

import { fireEvent, render, screen } from '@testing-library/react-native';
import React from 'react';
import { Dimensions, Pressable, Text } from 'react-native';

import { ProveedorTema, useApariencia, useEscala } from '../src/theme/tema';
import { escalaDe, Escala } from '../src/theme/tokens';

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

/** Congela lo que RN congelaría: cada estilo de la escala que la app ha pasado a un <Text>. */
function congelarComoRN(e: Escala) {
  for (const k of Object.keys(e.tipo)) if (!Object.isFrozen(e.tipo[k])) deepFreezeRN(e.tipo[k] as object);
  for (const k of Object.keys(e.importe)) if (!Object.isFrozen(e.importe[k])) deepFreezeRN(e.importe[k] as object);
  for (const k of Object.keys(e.tipo)) congelarEnProfundidad(e.tipo[k]);
}

test('con los estilos vigentes congelados en profundidad, cambiar el tamaño no lanza y da tamaños nuevos', () => {
  const uno = escalaDe(1);
  congelarComoRN(uno);
  const antes = uno.tipo.body;
  let grande: Escala | null = null;
  expect(() => { grande = escalaDe(1.35); }).not.toThrow();
  expect(grande!.tipo.body.fontSize).toBeCloseTo(17 * 1.35, 2);
  expect(grande!.importe.hero.fontSize).toBeCloseTo(34 * 1.35, 2);
  expect(antes.fontSize).toBe(17); // el estilo anterior no se ha tocado
  expect(grande!.tipo.body).not.toBe(antes); // es un objeto nuevo
  congelarComoRN(grande!);
  expect(() => escalaDe(1.15)).not.toThrow();
  expect(() => escalaDe(1)).not.toThrow();
  expect(escalaDe(1).tipo.body).toBe(antes); // memorizado por factor
  expect(escalaDe(1).tipo.body.fontSize).toBe(17);
});

test('las escalas son inmutables y memorizadas', () => {
  const e = escalaDe(1.15);
  expect(escalaDe(1.15)).toBe(e);
  expect(Object.isFrozen(e)).toBe(true);
  expect(Object.isFrozen(e.tipo)).toBe(true);
  expect(Object.isFrozen(e.tipo.body)).toBe(true);
  const vigente = e.tipo.body;
  try {
    (e.tipo as Record<string, unknown>).body = { fontSize: 1 };
  } catch {
    // en modo estricto lanza; en cualquier caso no cambia
  }
  expect(e.tipo.body).toBe(vigente);
});

function Sonda() {
  const { tipo } = useEscala();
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
  congelarComoRN(escalaDe(1));
  deepFreezeRN(screen.getByTestId('t').props.style as object);
  expect(() => fireEvent.press(screen.getByTestId('muy-grande'))).not.toThrow();
  const fs = Dimensions.get('window').fontScale;
  expect((screen.getByTestId('t').props.style as { fontSize: number }).fontSize * fs).toBeCloseTo(17 * 1.35, 1);
});
