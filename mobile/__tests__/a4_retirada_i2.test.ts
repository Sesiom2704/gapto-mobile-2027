// ============================================================
// GAPTO MOBILE 2027
// Fichero: a4_retirada_i2.test.ts
// Ruta: mobile/__tests__/a4_retirada_i2.test.ts
// Descripción: F06 TU-F06 · AJ-TA-17 (contrato tanda A v0.2.2 §A4.3; decisión 13j-1): la superficie de la
//   iteración 2 de Fianzas NO existe en la rama de retirada `ta-a4-fianzas-sin-i2`. Discrimina, en el cliente:
//   - la partición de fianzas no lleva plazo propio (`CONFIG_FIANZA` sin `plazoMs`): conserva el plazo de
//     «Deshacer» de la v1 (PLAZO_DESHACER_MS) y no existe la ruta inmediata de plazo 0 (I2-D6/D12);
//   - la ficha conserva «Deshacer» y no tiene «Buscar otra persona» (I2-D2), atajos del acreedor (I2-D8) ni panel de
//     descarte (I2-D4/D10);
//   - el dominio no exporta `atajosAcreedor` ni el texto «Enviando…» de I2;
//   y en el servidor, por bytes: `fianza.py` no contiene la condición DEF-01 `inicio_ok` (I2-D1). La identidad completa
//   de fianza.py con la v1 la fija test_320 (huella L-06 64178a6a…). Los artefactos de prueba de I2 (batería T0a–T9 y
//   arneses de mutantes) no están en el árbol.
//   Sobre `ta-a4-fianzas` (8aa1a86, con I2) estos casos FALLAN; sobre la rama de retirada, PASAN.
// Versión: 0.1.0 (F06 TU-F06 · retirada de I2 preparada, AJ-TA-17; decisión 13j-1)
// Versión: 0.1.1 (ídem): fs/path por `require` con tipos locales, como ds_conformidad (tsc sin @types/node).
// ============================================================

import { CONFIG_FIANZA, PLAZO_DESHACER_MS } from '../src/state/colaAccionRapida';
import * as dominioFianza from '../src/domain/fianza';

// Sin @types/node en el proyecto: mismas declaraciones locales que ds_conformidad.test.ts.
declare const __dirname: string;
declare function require(m: string): unknown;
const fs = require('fs') as { readFileSync(f: string, e: 'utf8'): string; existsSync(f: string): boolean };
const path = require('path') as { join(...p: string[]): string; resolve(...p: string[]): string };

const RAIZ = path.resolve(__dirname, '..', '..');
const leer = (rel: string) => fs.readFileSync(path.join(RAIZ, rel), 'utf8');
const existe = (rel: string) => fs.existsSync(path.join(RAIZ, rel));

test('R-I2-01: la partición de fianzas no tiene plazo propio (sin ruta inmediata de plazo 0)', () => {
  expect('plazoMs' in CONFIG_FIANZA).toBe(false);
  expect(PLAZO_DESHACER_MS).toBe(5000);
  expect(leer('mobile/src/state/colaAccionRapida.ts')).not.toMatch(/plazoMs/);
});

test('R-I2-02: la ficha conserva «Deshacer» y no tiene «Buscar otra persona», atajos ni panel de descarte', () => {
  const ficha = leer('mobile/src/screens/FianzaScreen.tsx');
  expect(ficha).toMatch(/titulo="Deshacer"/);
  expect(ficha).not.toMatch(/fianza-buscar-otra/);
  expect(ficha).not.toMatch(/fianza-atajo-/);
  expect(ficha).not.toMatch(/hojaDescartar|usarCambiosSinGuardar/);
});

test('R-I2-03: el dominio de la fianza no exporta la superficie de I2', () => {
  expect((dominioFianza as Record<string, unknown>).atajosAcreedor).toBeUndefined();
  expect((dominioFianza as Record<string, unknown>).TEXTO_ENVIANDO).toBeUndefined();
});

test('R-I2-04: el servidor no contiene DEF-01 (I2-D1) en la ficha', () => {
  const py = leer('backend/app/contratos/fianza.py');
  expect(py).not.toMatch(/inicio_ok/);
  expect(py).not.toMatch(/DEF-01/);
});

test('R-I2-05: los artefactos de prueba de I2 no están en el árbol', () => {
  expect(existe('mobile/__tests__/a4_i2_fianza.test.tsx')).toBe(false);
  expect(existe('scripts/dev/mutantes_a4_i2.py')).toBe(false);
  expect(existe('scripts/mutantes/f06_0912l_a4.py')).toBe(false);
});
