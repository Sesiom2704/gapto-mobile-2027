// ============================================================
// GAPTO MOBILE 2027
// Fichero: pat_vista_17ay_causa.test.ts
// Ruta: mobile/__tests__/pat_vista_17ay_causa.test.ts
// Descripción: F06 1220 INTERESES · decisión 17ay-a. «Intereses 12 m» puede venir PARCIAL con la causa nueva
//   CUOTA_VENCIDA_SIN_PAGO_REGISTRADO (cuota del cuadro vencida de la que no consta el pago): el cliente la traduce a una
//   frase sin códigos y no la cae en el genérico «Falta un dato» (nunca se oculta).
// Versión: 0.1.0 (F06 1220 INTERESES · 17ay-a)
// ============================================================
import { causa, textoMotivo } from '../src/domain/pat_vista';

describe('17ay-a · causa de Intereses 12 m', () => {
  it('traduce CUOTA_VENCIDA_SIN_PAGO_REGISTRADO a una frase propia', () => {
    const t = textoMotivo('CUOTA_VENCIDA_SIN_PAGO_REGISTRADO');
    expect(t).toBe('Hay una cuota vencida de la que no consta el pago.');
    expect(t).not.toBe(textoMotivo('CODIGO_QUE_NO_EXISTE'));
    expect(t).not.toMatch(/_/);
  });

  it('la lista de motivos de un PARCIAL la incluye', () => {
    expect(causa(['CUOTA_VENCIDA_SIN_PAGO_REGISTRADO'])).toBe('Hay una cuota vencida de la que no consta el pago.');
  });
});
