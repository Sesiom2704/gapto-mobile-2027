// ============================================================
// GAPTO MOBILE 2027
// Fichero: cli_17aa_dominio.test.ts
// Ruta: mobile/__tests__/cli_17aa_dominio.test.ts
// Descripción: Lógica pura de «Te deben y debes» como menú (src/domain/te_deben_vista.ts; decisiones 17aa y 17as). Cada guarda tiene aquí la prueba que mata su mutante en scripts/dev/mutantes_cli.py: contrapartes por lado (no aplica no entra), «Sin dato» señalada, orden por importe descendente con lo desconocido al final (nunca como 0), búsqueda sin tildes, umbral de 90 días fijo y solo con fecha, posición neta que no se calcula si algo es indeterminado o la lectura no es exhaustiva, lado de una posición por su tipo, «Liquidar» solo con flag, acción y tercero. Datos sintéticos.
// Versión: 0.1.0 (F06 1221 CLI · decisiones 17aa y 17as, regla 17ao)
// ============================================================

import type { AgregadoPat, ComponentePat, TeDebenPat } from '../src/api/patrimonio_pat';
import {
  entradaMenu, esAntigua, fechaOrigen, hayAntiguedad, ladoDePosicion, ladoPrincipal, listadoContrapartes, notaOtroLado, posicionesDelLado, posicionNeta,
  puedeLiquidar, textoHace, textoPosicionNeta, textoRecuento, diasDesde, filasPosiciones, UMBRAL_ANTIGUO_DIAS,
} from '../src/domain/te_deben_vista';

const HOY = '2026-12-20';
const ag = (estado: AgregadoPat['estado'], importe: string | null, extra: Partial<AgregadoPat> = {}): AgregadoPat => ({ estado, importe, motivos: [], faltan: [], no_incluidos: [], ...extra });
const NA = ag('NO_APLICA', null, { motivos: ['SIN_COMPONENTES'] });
const par = (a: AgregadoPat, b: AgregadoPat = a) => ({ MI_PARTE: a, TOTAL: b });
const pos = (id: string, tipo: string | null, total: string | null, fecha?: string, nombre = id): ComponentePat => ({
  tipo: 'POSICION', id, nombre, moneda: 'EUR', estado: total === null ? 'DESCONOCIDO' : 'CONOCIDO', total, mi_parte: total, porcentaje_propio: '100.0000', motivos: total === null ? ['APERTURA_DESCONOCIDA'] : [],
  detalle: { ...(tipo ? { tipo } : {}), ...(fecha ? { fecha_origen: fecha } : {}) },
});
const cp = (actor: string | null, nombre: string | null, teDebe: AgregadoPat, debes: AgregadoPat, posiciones: ComponentePat[] = []) =>
  ({ actor_id: actor, nombre, te_debe: par(teDebe), debes: par(debes), posiciones });
const t = (contrapartes: TeDebenPat['contrapartes'], over: Partial<TeDebenPat> = {}): TeDebenPat => ({
  hoy: HOY, moneda: 'EUR', reglas: 'x', exhaustivo: true, motivos_no_exhaustivo: [], te_deben: par(ag('CONOCIDO', '5250.00')), debes: par(ag('CONOCIDO', '-1600.00')),
  contrapartes, deduplicadas: [], ...over,
});

const ANA = cp('a1', 'Ana Prueba', ag('CONOCIDO', '1500.00'), ag('CONOCIDO', '-200.00'), [
  pos('p1', 'DERECHO_COBRO', '600.00', '2026-07-15', 'Cena'), pos('p2', 'DERECHO_COBRO', '700.00', '2026-10-02', 'Viaje'), pos('p3', 'DERECHO_COBRO', '200.00', '2026-12-12', 'Compra'),
  pos('p4', 'OBLIGACION_PAGO', '-200.00', '2026-12-01', 'Entradas'),
]);
const MARTA = cp('m1', 'Marta Demo', ag('CONOCIDO', '3000.00'), NA, [pos('q1', 'DERECHO_COBRO', '3000.00')]);
const LUIS = cp('l1', 'Luis Ejemplo', ag('CONOCIDO', '450.00'), NA);
const SIN = cp(null, null, ag('CONOCIDO', '300.00'), NA);
const PEPE = cp('p9', 'José Débito', NA, ag('CONOCIDO', '-1400.00'));
const DESC = cp('d1', 'Zoe Desconocida', ag('DESCONOCIDO', null, { motivos: ['APERTURA_DESCONOCIDA'] }), NA);

describe('17aa · menú: lados y recuentos', () => {
  const tt = t([ANA, MARTA, LUIS, SIN, PEPE, DESC]);
  test('«no aplica» no entra en el lado; el recuento cuenta solo las del lado', () => {
    expect(entradaMenu(tt, 'TE_DEBEN', 'MI_PARTE').nContrapartes).toBe(5);
    expect(entradaMenu(tt, 'DEBES', 'MI_PARTE').nContrapartes).toBe(2);
  });
  test('«Sin dato» (contraparte sin actor) se señala en su lado', () => {
    expect(entradaMenu(tt, 'TE_DEBEN', 'MI_PARTE').sinDato).toBe(1);
    expect(entradaMenu(tt, 'DEBES', 'MI_PARTE').sinDato).toBe(0);
  });
  test('el total sale del agregado del lado en la base elegida', () => {
    const e = entradaMenu(t([ANA], { te_deben: { MI_PARTE: ag('CONOCIDO', '10.00'), TOTAL: ag('CONOCIDO', '20.00') } }), 'TE_DEBEN', 'TOTAL');
    expect(e.cifra.texto).toBe('20,00 €');
  });
  test('recuento en singular y plural', () => {
    expect(textoRecuento(1)).toBe('1 contraparte');
    expect(textoRecuento(4)).toBe('4 contrapartes');
  });
});

describe('17aa · listado: orden, búsqueda y desconocido', () => {
  const tt = t([LUIS, ANA, MARTA, SIN, DESC]);
  const nombres = (f: { nombre: string }[]) => f.map((x) => x.nombre);
  test('por defecto, importe de mayor a menor (17as P4) y lo desconocido al final, nunca como 0', () => {
    const l = listadoContrapartes(tt, 'TE_DEBEN', 'MI_PARTE', HOY, '', 'IMPORTE');
    expect(nombres(l)).toEqual(['Marta Demo', 'Ana Prueba', 'Luis Ejemplo', 'Sin dato', 'Zoe Desconocida']);
    expect(l[4].magnitud).toBeNull();
    expect(l[4].cifra.texto).toBe('—');
  });
  test('en «Debes» el orden es por valor absoluto (los importes vienen en negativo)', () => {
    const l = listadoContrapartes(t([ANA, PEPE]), 'DEBES', 'MI_PARTE', HOY, '', 'IMPORTE');
    expect(nombres(l)).toEqual(['José Débito', 'Ana Prueba']);
    expect(l[0].cifra.texto).toBe('−1.400,00 €');
  });
  test('la búsqueda ignora tildes y mayúsculas y encuentra «Sin dato»', () => {
    expect(nombres(listadoContrapartes(t([PEPE, ANA]), 'DEBES', 'MI_PARTE', HOY, 'jose', 'IMPORTE'))).toEqual(['José Débito']);
    expect(nombres(listadoContrapartes(tt, 'TE_DEBEN', 'MI_PARTE', HOY, 'SIN DAT', 'IMPORTE'))).toEqual(['Sin dato']);
    expect(listadoContrapartes(tt, 'TE_DEBEN', 'MI_PARTE', HOY, 'zzz', 'IMPORTE')).toEqual([]);
  });
});

describe('17aa · antigüedad: 90 días fijos y solo con fecha', () => {
  test('el umbral es 90 días y la marca es «más de»', () => {
    expect(UMBRAL_ANTIGUO_DIAS).toBe(90);
    expect(esAntigua(90)).toBe(false);
    expect(esAntigua(91)).toBe(true);
    expect(esAntigua(null)).toBe(false);
  });
  test('sin fecha de origen no hay marca ni «Antigüedad»; con ella, sí', () => {
    const sinFecha = listadoContrapartes(t([MARTA]), 'TE_DEBEN', 'MI_PARTE', HOY, '', 'IMPORTE');
    expect(sinFecha[0].diasMasAntigua).toBeNull();
    expect(sinFecha[0].antigua).toBe(false);
    expect(hayAntiguedad(sinFecha)).toBe(false);
    const con = listadoContrapartes(t([ANA]), 'TE_DEBEN', 'MI_PARTE', HOY, '', 'IMPORTE');
    expect(con[0].diasMasAntigua).toBe(158);
    expect(con[0].antigua).toBe(true);
    expect(hayAntiguedad(con)).toBe(true);
  });
  test('ordenar por antigüedad pone antes a la más antigua y al final a la que no tiene fecha', () => {
    const joven = cp('j1', 'Joven', ag('CONOCIDO', '9000.00'), NA, [pos('j', 'DERECHO_COBRO', '9000.00', '2026-12-18')]);
    const l = listadoContrapartes(t([MARTA, joven, ANA]), 'TE_DEBEN', 'MI_PARTE', HOY, '', 'ANTIGUEDAD');
    expect(l.map((x) => x.nombre)).toEqual(['Ana Prueba', 'Joven', 'Marta Demo']);
  });
  test('fecha de origen: solo ISO válida; días nunca negativos', () => {
    expect(fechaOrigen(pos('x', null, '1.00', '2026-12-01'))).toBe('2026-12-01');
    expect(fechaOrigen({ ...pos('x', null, '1.00'), detalle: { fecha_origen: '01/12/2026' } })).toBeNull();
    expect(diasDesde('2026-12-25', HOY)).toBe(0);
    expect(diasDesde('2026-12-01', HOY)).toBe(19);
  });
  test('textos de «hace»', () => {
    expect(textoHace(0)).toBe('hoy');
    expect(textoHace(3)).toBe('hace 3 días');
    expect(textoHace(14)).toBe('hace 2 semanas');
    expect(textoHace(158)).toBe('hace 5 meses');
  });
});

describe('17aa · posiciones de la ficha', () => {
  test('el lado de una posición sale de su tipo y, sin él, del signo conocido', () => {
    expect(ladoDePosicion(pos('a', 'DERECHO_COBRO', '10.00'))).toBe('TE_DEBEN');
    expect(ladoDePosicion(pos('b', 'OBLIGACION_PAGO', '-10.00'))).toBe('DEBES');
    expect(ladoDePosicion(pos('c', null, '-10.00'))).toBe('DEBES');
    expect(ladoDePosicion(pos('d', null, '10.00'))).toBe('TE_DEBEN');
    expect(ladoDePosicion(pos('e', null, null))).toBeNull();
  });
  test('solo las del lado, de la más antigua a la más reciente', () => {
    expect(posicionesDelLado(ANA, 'TE_DEBEN', HOY).map((k) => k.id)).toEqual(['p1', 'p2', 'p3']);
    expect(posicionesDelLado(ANA, 'DEBES', HOY).map((k) => k.id)).toEqual(['p4']);
  });
  test('cada fila trae su «hace» y su marca solo con fecha', () => {
    const f = filasPosiciones(ANA, 'TE_DEBEN', 'MI_PARTE', HOY);
    expect(f[0]).toMatchObject({ id: 'p1', hace: 'hace 5 meses', antigua: true });
    expect(f[2]).toMatchObject({ id: 'p3', antigua: false });
    expect(filasPosiciones(MARTA, 'TE_DEBEN', 'MI_PARTE', HOY)[0]).toMatchObject({ hace: null, antigua: false });
  });
  test('el lado principal es el único que existe o, con los dos, el de más importe', () => {
    expect(ladoPrincipal(PEPE, 'MI_PARTE')).toBe('DEBES');
    expect(ladoPrincipal(ANA, 'MI_PARTE')).toBe('TE_DEBEN');
  });
  test('la nota del otro lado dice cuánto y que no salda', () => {
    expect(notaOtroLado(ANA, 'TE_DEBEN', 'MI_PARTE')).toBe('También le debes 200,00 €.');
    expect(notaOtroLado(MARTA, 'TE_DEBEN', 'MI_PARTE')).toBeNull();
  });
});

describe('17aa · posición neta (D-REP-07 y D-REP-09)', () => {
  test('suma exacta en céntimos cuando todo es conocido', () => {
    expect(posicionNeta(t([]), 'MI_PARTE')).toBe('3650.00');
    expect(textoPosicionNeta(t([]), 'MI_PARTE')).toBe('3.650,00 €');
  });
  test('sin posiciones de un lado («no aplica»), cuenta como nada; del otro, su importe', () => {
    const tt = t([], { te_deben: par(NA), debes: par(ag('CONOCIDO', '-160.00')) });
    expect(posicionNeta(tt, 'MI_PARTE')).toBe('-160.00');
  });
  test('con algo parcial o desconocido no se calcula: «Sin determinar», nunca 0,00 €', () => {
    expect(posicionNeta(t([], { te_deben: par(ag('PARCIAL', '10.00')) }), 'MI_PARTE')).toBeNull();
    expect(posicionNeta(t([], { debes: par(ag('DESCONOCIDO', null)) }), 'MI_PARTE')).toBeNull();
    expect(textoPosicionNeta(t([], { debes: par(ag('DESCONOCIDO', null)) }), 'MI_PARTE')).toBe('Sin determinar');
  });
  test('con la lectura no exhaustiva tampoco se calcula', () => {
    expect(posicionNeta(t([], { exhaustivo: false }), 'MI_PARTE')).toBeNull();
  });
  test('céntimos exactos sin pasar por coma flotante', () => {
    const tt = t([], { te_deben: par(ag('CONOCIDO', '0.10')), debes: par(ag('CONOCIDO', '-0.30')) });
    expect(posicionNeta(tt, 'MI_PARTE')).toBe('-0.20');
  });
});

describe('17aa · Liquidar solo con flag, acción y tercero', () => {
  test('cualquiera que falte lo apaga', () => {
    expect(puedeLiquidar(true, true, 't1', 'TE_DEBEN')).toBe(true);
    expect(puedeLiquidar(false, true, 't1', 'TE_DEBEN')).toBe(false);
    expect(puedeLiquidar(true, false, 't1', 'TE_DEBEN')).toBe(false);
    expect(puedeLiquidar(true, true, null, 'TE_DEBEN')).toBe(false);
    expect(puedeLiquidar(true, true, undefined, 'TE_DEBEN')).toBe(false);
  });
  test('solo se cobra: «Debes» no se liquida desde aquí', () => {
    expect(puedeLiquidar(true, true, 't1', 'DEBES')).toBe(false);
  });
});
