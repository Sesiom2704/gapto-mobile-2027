// ============================================================
// GAPTO MOBILE 2027
// Fichero: ko_swipe_g_id_pago.test.ts
// Ruta: mobile/__tests__/ko_swipe_g_id_pago.test.ts
// Descripcion: F06-17 KO-SWIPE · oraculo 10 de AJ-C31-04 (S-08, G-ID-PAGO; enmienda C1 «solo ACTIVAS» v0.9 §1.6). Al ir a
//   abrir `PagarCuotaScreen`, la L-HIP efectiva debe traer la MISMA financiacion que la cuota (ids no vacios e iguales);
//   si no, no se abre y el motivo es IDENTIDAD_NO_ACREDITADA. NO lo sustituyen T-A1-18 ni T-A1-06f (G-ID-RETORNO).
//   Mata M-KS-08.
// Version: 0.1.0 (F06-17 KO-SWIPE, decision 17i)
// ============================================================

import { evaluarApertura, identidadPagoAcreditada } from '../src/domain/cuota_detalle';
import { cuota, hip, ID, OTRA_FID } from './uxf_c1_fixtures';

test('10 · G-ID-PAGO: control, la misma financiacion abre', () => {
  const d = cuota();
  expect(evaluarApertura(ID, d.cuota_ref!, d, hip(), true, true).tipo).toBe('ABRIR');
});

test('10 · G-ID-PAGO: otra financiacion en la L-HIP efectiva (LIMIT 1 eligio otra) no abre y da IDENTIDAD_NO_ACREDITADA', () => {
  const d = cuota();
  const r = evaluarApertura(ID, d.cuota_ref!, d, hip({ financiacion_id: OTRA_FID }), true, true);
  expect(r).toMatchObject({ tipo: 'NO', motivo: 'IDENTIDAD_NO_ACREDITADA' });
});

test('10 · G-ID-PAGO: ids vacios o ausentes no acreditan identidad (dos undefined no son iguales)', () => {
  expect(identidadPagoAcreditada(undefined, undefined)).toBe(false);
  expect(identidadPagoAcreditada('', '')).toBe(false);
  expect(identidadPagoAcreditada('a', '')).toBe(false);
  expect(identidadPagoAcreditada('a', 'b')).toBe(false);
  expect(identidadPagoAcreditada('a', 'a')).toBe(true);
  const d = cuota();
  const r = evaluarApertura(ID, d.cuota_ref!, d, hip({ financiacion_id: '' }), true, true);
  expect(r).toMatchObject({ tipo: 'NO', motivo: 'IDENTIDAD_NO_ACREDITADA' });
});
