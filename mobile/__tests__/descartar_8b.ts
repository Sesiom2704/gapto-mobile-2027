// ============================================================
// GAPTO MOBILE 2027
// Fichero: descartar_8b.ts
// Ruta: mobile/__tests__/descartar_8b.ts
// Descripción: Ayudas de test del punto 8b de la cola del 27-11 (mejora general de las pruebas del iPhone): salir de una
//   pantalla de creación. Sin datos, «Cancelar» cierra sin preguntar. Con datos, pregunta «¿Descartar cambios?»;
//   «Seguir editando» no cierra ni pierde nada y «Descartar» cierra con el valor de «sin guardar».
// Versión: 0.1.0 (F06 T6 · cola del 27-11, 8b)
// Versión: 0.2.0 (F06 T6 · 8b, W1′ de ADENDA_06): el panel tiene el formato de gasto e ingreso: «¿Descartar <objeto>? Los datos introducidos se perderán.» con «Seguir aquí» / «Salir», y al abrirlo se cierra el teclado. Mismos testIDs.
// Versión: 0.3.0 (F06 1221 UI-1221B T1 · 17bk N6): `salirConCambiosEnLinea`: el aviso en el formato de Nuevo gasto (panel al principio del contenido, testIDs `confirmar-salida`/`seguir`/`descartar`, sin capa superior `descartar-cambios`).
// ============================================================

import { act, fireEvent, screen } from '@testing-library/react-native';
import { Keyboard } from 'react-native';

const pulsar = async (id: string) => act(async () => fireEvent.press(screen.getByTestId(id)));

/** Sin datos introducidos: «Cancelar» cierra a la primera, sin la hoja. */
export async function salirSinCambios(cancelarId: string, onCerrar: jest.Mock, esperado: unknown) {
  await pulsar(cancelarId);
  expect(screen.queryByTestId('descartar-cambios')).toBeNull();
  expect(onCerrar).toHaveBeenCalledWith(esperado);
}

/** Con datos: pregunta; «Seguir editando» se queda en la pantalla; «Descartar» cierra con `esperado`. */
export async function salirConCambios(cancelarId: string, onCerrar: jest.Mock, esperado: unknown, pantallaId: string, objeto?: string) {
  const teclado = jest.spyOn(Keyboard, 'dismiss');
  await pulsar(cancelarId);
  expect(screen.getByTestId('descartar-cambios')).toBeTruthy();
  expect(teclado).toHaveBeenCalled();
  teclado.mockRestore();
  if (objeto) expect(screen.getByText(`¿Descartar ${objeto}? Los datos introducidos se perderán.`)).toBeTruthy();
  else expect(screen.getByText(/^¿Descartar .+\? Los datos introducidos se perderán\.$/)).toBeTruthy();
  expect(screen.getByText('Seguir aquí')).toBeTruthy();
  expect(screen.getByText('Salir')).toBeTruthy();
  expect(onCerrar).not.toHaveBeenCalled();
  await pulsar('descartar-cambios-seguir');
  expect(screen.queryByTestId('descartar-cambios')).toBeNull();
  expect(screen.getByTestId(pantallaId)).toBeTruthy();
  expect(onCerrar).not.toHaveBeenCalled();
  await pulsar(cancelarId);
  await pulsar('descartar-cambios-descartar');
  expect(onCerrar).toHaveBeenCalledWith(esperado);
}

/** El aviso de Nuevo gasto (17bk N6): `confirmar-salida` / `seguir` / `descartar`, dentro del contenido; no la capa superior. */
export async function salirConCambiosEnLinea(cancelarId: string, onCerrar: jest.Mock, esperado: unknown, pantallaId: string, objeto: string) {
  const teclado = jest.spyOn(Keyboard, 'dismiss');
  await pulsar(cancelarId);
  expect(screen.getByTestId('confirmar-salida')).toBeTruthy();
  expect(screen.queryByTestId('descartar-cambios')).toBeNull();
  expect(teclado).toHaveBeenCalled();
  teclado.mockRestore();
  expect(screen.getByText(`¿Descartar ${objeto}? Los datos introducidos se perderán.`)).toBeTruthy();
  expect(screen.getByText('Seguir aquí')).toBeTruthy();
  expect(screen.getByText('Salir')).toBeTruthy();
  expect(onCerrar).not.toHaveBeenCalled();
  await pulsar('seguir');
  expect(screen.queryByTestId('confirmar-salida')).toBeNull();
  expect(screen.getByTestId(pantallaId)).toBeTruthy();
  expect(onCerrar).not.toHaveBeenCalled();
  await pulsar(cancelarId);
  await pulsar('descartar');
  expect(onCerrar).toHaveBeenCalledWith(esperado);
}
