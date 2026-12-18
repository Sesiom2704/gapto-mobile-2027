// ============================================================
// GAPTO MOBILE 2027
// Fichero: b3ui_pat_dominio.test.ts
// Ruta: mobile/__tests__/b3ui_pat_dominio.test.ts
// Descripción: Guardas de presentación de B3-UI (src/domain/pat_vista.ts, G-01..G-08) y periodos de la lámina PAT v0.18 (B3/B8). Cada guarda tiene aquí la prueba que mata su mutante en scripts/dev/mutantes_b3ui.py.
// Versión: 0.1.0 (F06 TU-F06 B3-UI, rama b3-ui-pat; mandato de auditoría y B3-UI v1.0, PARTE 2; decisión 13g)
// ============================================================

import {
  alturas,
  cifra,
  cifraComponente,
  cuentasDe,
  filasViviendas,
  interesesDeuda,
  muestraSelectorBase,
  ordenarDeudas,
  ordenarViviendas,
  pendienteDeuda,
  periodoAnio,
  periodoEntreMeses,
  periodoEsteAnio,
  periodoUltimos12,
  porcentajeDe,
  puntosNeto,
  queFalta,
  restarMeses,
  ROTULO_SUBTOTAL,
  textoMotivo,
  textoRango,
} from '../src/domain/pat_vista';
import { ALFA, BETA, COMPONENTES, D_HIPO, D_PERSONAL, D_SINAPER, GAMMA, neto, resumen, serie, TARJETA } from './b3ui_pat_fixtures';

describe('G-01 · sin importe nunca es 0', () => {
  test('DESCONOCIDO sin importe: «—», etiqueta «sin dato» y causa', () => {
    const c = cifra({ estado: 'DESCONOCIDO', importe: null, motivos: ['SIN_VALORACION_DE_MERCADO'] });
    expect(c.texto).toBe('—');
    expect(c.texto).not.toMatch(/0,00/);
    expect(c.etiqueta).toBe('sin dato');
    expect(c.causa).toBe('Sin valoración.');
    expect(c.numero).toBeNull();
  });
  test('NO_APLICA: «—» atenuado con «no aplica»', () => {
    const c = cifra({ estado: 'NO_APLICA', importe: null, motivos: ['SIN_COMPONENTES'] });
    expect([c.texto, c.etiqueta, c.atenuada]).toEqual(['—', 'no aplica', true]);
  });
  test('un 0 conocido sí se escribe 0,00 €', () => {
    expect(cifra({ estado: 'CONOCIDO', importe: '0.00', motivos: [] }).texto).toBe('0,00 €');
  });
  test('motivo desconocido: «Falta un dato.» (nunca se oculta)', () => {
    expect(textoMotivo('OTRO_CODIGO')).toBe('Falta un dato.');
  });
});

describe('G-02 · PARCIAL es subtotal conocido', () => {
  test('rótulo, etiqueta y causa', () => {
    const c = cifra({ estado: 'PARCIAL', importe: '212040.00', motivos: ['SIN_VALORACION_DE_MERCADO'] });
    expect(c.texto).toBe('212.040,00 €');
    expect(c.rotulo).toBe(ROTULO_SUBTOTAL);
    expect(c.etiqueta).toBe('parcial');
    expect(c.conocida).toBe(false);
  });
});

describe('G-03 · MAS_ADELANTE', () => {
  test('dice «Más adelante» con causa y sin importe', () => {
    const c = cifra({ estado: 'MAS_ADELANTE', importe: '5.00', motivos: ['PAT_D_TREN_2'] });
    expect([c.texto, c.etiqueta, c.atenuada, c.numero]).toEqual(['Más adelante', 'más adelante', true, null]);
    expect(c.causa).toBe('La vivienda de cada deuda llegará más adelante.');
  });
});

describe('G-04 · la base elige la cifra', () => {
  const beta = COMPONENTES.find((k) => k.id === BETA)!;
  test('Mi parte lee mi_parte y Total lee total', () => {
    expect(cifraComponente(beta, 'MI_PARTE').texto).toBe('70.000,00 €');
    expect(cifraComponente(beta, 'TOTAL').texto).toBe('140.000,00 €');
  });
  test('deudas: pendiente e intereses por base', () => {
    expect(pendienteDeuda(D_HIPO, 'MI_PARTE').texto).toBe('31.000,00 €');
    expect(pendienteDeuda(D_HIPO, 'TOTAL').texto).toBe('62.000,00 €');
    expect(interesesDeuda(D_HIPO, 'MI_PARTE').texto).toBe('410,20 €');
    expect(interesesDeuda(D_HIPO, 'TOTAL').texto).toBe('820,40 €');
  });
  test('intereses sin mi_parte (desconocidos): «—»', () => {
    expect(interesesDeuda(D_SINAPER, 'MI_PARTE').texto).toBe('—');
  });
  test('vivienda: valor y NOI por base', () => {
    const r = resumen();
    const mi = filasViviendas(r.neto, r.flujos.viviendas, r.ocupacion.viviendas, 'MI_PARTE').find((f) => f.id === BETA)!;
    const tot = filasViviendas(r.neto, r.flujos.viviendas, r.ocupacion.viviendas, 'TOTAL').find((f) => f.id === BETA)!;
    expect([mi.valor.texto, mi.noi.texto]).toEqual(['70.000,00 €', '1.400,00 €']);
    expect([tot.valor.texto, tot.noi.texto]).toEqual(['140.000,00 €', '2.800,00 €']);
  });
});

describe('G-05 · tarjeta no incluida', () => {
  test('las cuentas listan la tarjeta aparte y no suma', () => {
    const { incluidas, noIncluidas } = cuentasDe(neto(), 'MI_PARTE');
    expect(incluidas.map((x) => x.k.id)).not.toContain(TARJETA);
    expect(noIncluidas.map((x) => x.k.id)).toEqual([TARJETA]);
    expect(noIncluidas[0].cifra.texto).toBe('No incluida');
    expect(noIncluidas[0].cifra.numero).toBeNull();
  });
  test('«Qué falta» incluye lo que falta y lo no incluido', () => {
    const q = queFalta(neto(), 'MI_PARTE');
    expect(q.map((x) => x.nombre)).toEqual(['GAMMA', 'Préstamo sin saldo inicial', 'Tarjeta Visa · no incluida']);
  });
});

describe('G-06 · serie con huecos', () => {
  test('el mes sin dato queda null y no se dibuja como 0', () => {
    const pts = puntosNeto(serie().puntos, 'MI_PARTE');
    expect(pts.map((p) => p.numero)).toEqual([210000, null, 212040]);
    const h = alturas(pts);
    expect(h[1]).toBeNull();
    expect(h[2]).toBe(1);
  });
});

describe('G-07 · ordenar deja al final lo que no tiene dato', () => {
  test('viviendas por valor: GAMMA (sin valoración) al final', () => {
    const r = resumen();
    const filas = filasViviendas(r.neto, r.flujos.viviendas, r.ocupacion.viviendas, 'MI_PARTE');
    expect(ordenarViviendas(filas, 'VALOR').map((f) => f.id)).toEqual([ALFA, BETA, GAMMA]);
    expect(ordenarViviendas(filas, 'NOI').map((f) => f.id)).toEqual([ALFA, BETA, GAMMA]);
  });
  test('deudas por pendiente: la desconocida al final', () => {
    expect(ordenarDeudas([D_SINAPER, D_HIPO, D_PERSONAL], 'PENDIENTE', 'MI_PARTE').map((d) => d.nombre)).toEqual(['Préstamo personal', 'Hipoteca BETA', 'Préstamo sin saldo inicial']);
    expect(ordenarDeudas([D_SINAPER, D_HIPO, D_PERSONAL], 'FIN', 'MI_PARTE').map((d) => d.nombre)).toEqual(['Préstamo personal', 'Hipoteca BETA', 'Préstamo sin saldo inicial']);
  });
});

describe('G-08 · porcentajes', () => {
  const v = (imp: string | null, estado: 'CONOCIDO' | 'PARCIAL' | 'DESCONOCIDO' = 'CONOCIDO') => cifra({ estado, importe: imp, motivos: estado === 'CONOCIDO' ? [] : ['SIN_VALORACION_DE_MERCADO'] });
  test('NOI / valor', () => expect(porcentajeDe(v('8000.00'), v('200000.00')).texto).toBe('4,00 %'));
  test('sin valor: «—»', () => expect(porcentajeDe(v('8000.00'), v(null, 'DESCONOCIDO')).texto).toBe('—'));
  test('valor 0: no aplica', () => expect(porcentajeDe(v('8000.00'), v('0.00')).estado).toBe('NO_APLICA'));
  test('parcial si una cifra es parcial', () => expect(porcentajeDe(v('8000.00', 'PARCIAL'), v('200000.00')).estado).toBe('PARCIAL'));
  test('deuda por vivienda (más adelante): el porcentaje sale «Más adelante»', () =>
    expect(porcentajeDe(v('8000.00'), cifra({ estado: 'MAS_ADELANTE', importe: null, motivos: [] })).texto).toBe('Más adelante'));
});

describe('Mi parte / Total solo si no es 100 % tuya (QB1)', () => {
  test.each([
    ['100.0000', false],
    ['50.0000', true],
    [null, true],
  ])('%s → %s', (p, esperado) => expect(muestraSelectorBase(p)).toBe(esperado));
});

describe('Periodos (QB2, QB7)', () => {
  test('Este año', () => expect(periodoEsteAnio('2026-12-13')).toMatchObject({ desde: '2026-01-01', hastaExclusiva: '2026-12-14' }));
  test('Últimos 12 meses = (hoy − 12 m, hoy]', () => expect(periodoUltimos12('2026-12-13')).toMatchObject({ desde: '2025-12-14', hastaExclusiva: '2026-12-14' }));
  test('recorte al último día válido', () => expect(restarMeses('2028-02-29', 12)).toBe('2027-02-28'));
  test('un año completo', () => expect(periodoAnio(2025)).toMatchObject({ desde: '2025-01-01', hastaExclusiva: '2026-01-01' }));
  test('entre dos meses', () => expect(periodoEntreMeses('2025-06', '2026-01')).toMatchObject({ desde: '2025-06-01', hastaExclusiva: '2026-02-01' }));
  test('orden inválido', () => expect(periodoEntreMeses('2026-02', '2026-01')).toBeNull());
  test('rango visible', () => expect(textoRango({ desde: '2026-01-01', hastaExclusiva: '2026-12-14' })).toBe('1 ene 2026 – 13 dic 2026'));
});
