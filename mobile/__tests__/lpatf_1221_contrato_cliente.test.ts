// ============================================================
// GAPTO MOBILE 2027
// Fichero: lpatf_1221_contrato_cliente.test.ts
// Ruta: mobile/__tests__/lpatf_1221_contrato_cliente.test.ts
// Descripción: Contrato de cliente de L-PAT-F tras F06 1221 LPATF: con la forma exacta que envía el servidor (0.3.0: `contrapartes[].tercero_id` al final y, por posición, `detalle.tercero_id` y `detalle.fecha_origen` al final del detalle) el dominio da «+90 días», el orden por antigüedad y «Liquidar»; con los campos a null («Sin dato», apertura desconocida) no inventa nada; un payload anterior sin los campos sigue valiendo (aditivo). Sin pantallas.
// Versión: 0.1.0 (F06 1221 LPATF)
// ============================================================

import type { DetallePosicionTeDeben, TeDebenPat } from '../src/api/patrimonio_pat';
import { fechaOrigen, hayAntiguedad, listadoContrapartes, puedeLiquidar } from '../src/domain/te_deben_vista';

const HOY = '2026-10-10';
const ag = (importe: string | null) => ({ estado: importe === null ? 'NO_APLICA' : 'CONOCIDO', importe, motivos: importe === null ? ['SIN_COMPONENTES'] : [], faltan: [], no_incluidos: [] }) as never;
const par = (a: unknown) => ({ MI_PARTE: a, TOTAL: a }) as never;

const posicion = (id: string, tipo: 'DERECHO_COBRO' | 'OBLIGACION_PAGO', total: string, actor: string | null, extra: Partial<DetallePosicionTeDeben>) => ({
  tipo: 'POSICION' as const, id, nombre: 'posicion', moneda: 'EUR', estado: 'CONOCIDO' as const, total, mi_parte: total, porcentaje_propio: '100',
  motivos: [], detalle: { tipo, contraparte_actor_id: actor, ...extra } as Record<string, unknown>,
});

// Forma del servidor 0.3.0: tercero_id de la contraparte tras `posiciones`; en cada posición, tercero_id y fecha_origen al final del detalle.
const SERVIDOR: TeDebenPat = {
  hoy: HOY, moneda: 'EUR', reglas: 'x', exhaustivo: true, motivos_no_exhaustivo: [], te_deben: par(ag('105.00')), debes: par(ag('-30.00')),
  contrapartes: [
    { actor_id: 'actor-ana', nombre: 'Ana', te_debe: par(ag('100.00')), debes: par(ag(null)), posiciones: [posicion('p1', 'DERECHO_COBRO', '100.00', 'actor-ana', { tercero_id: 'ter-ana', fecha_origen: '2026-03-05' })], tercero_id: 'ter-ana' },
    { actor_id: 'actor-berta', nombre: 'Berta', te_debe: par(ag(null)), debes: par(ag('-30.00')), posiciones: [posicion('p2', 'OBLIGACION_PAGO', '-30.00', 'actor-berta', { tercero_id: 'ter-berta', fecha_origen: '2026-07-20' })], tercero_id: 'ter-berta' },
    { actor_id: null, nombre: null, te_debe: par(ag('5.00')), debes: par(ag(null)), posiciones: [posicion('p3', 'DERECHO_COBRO', '5.00', null, { tercero_id: null, fecha_origen: null })], tercero_id: null },
  ],
  deduplicadas: [],
};

describe('LPATF 1221 · contrato de cliente de L-PAT-F con tercero_id y fecha_origen', () => {
  test('la fecha de origen del servidor da «+90 días» solo a la posición antigua', () => {
    const l = listadoContrapartes(SERVIDOR, 'TE_DEBEN', 'MI_PARTE', HOY, '', 'IMPORTE');
    const ana = l.find((x) => x.nombre === 'Ana');
    expect(ana?.diasMasAntigua).toBe(219);
    expect(ana?.antigua).toBe(true);
    expect(hayAntiguedad(l)).toBe(true);
  });
  test('«Sin dato» y apertura desconocida (fecha null) no inventan antigüedad', () => {
    const sin = SERVIDOR.contrapartes[2];
    expect(fechaOrigen(sin.posiciones[0])).toBeNull();
    const l = listadoContrapartes({ ...SERVIDOR, contrapartes: [sin] }, 'TE_DEBEN', 'MI_PARTE', HOY, '', 'IMPORTE');
    expect(l[0].diasMasAntigua).toBeNull();
    expect(l[0].antigua).toBe(false);
    expect(hayAntiguedad(l)).toBe(false);
  });
  test('«Liquidar» solo con el tercero de la contraparte; «Sin dato» no liquida', () => {
    const [ana, , sin] = SERVIDOR.contrapartes;
    expect(puedeLiquidar(true, true, ana.tercero_id, 'TE_DEBEN')).toBe(true);
    expect(puedeLiquidar(true, true, sin.tercero_id, 'TE_DEBEN')).toBe(false);
  });
  test('cada contraparte conserva su tercero y el de la posición coincide con el suyo (sin cruces)', () => {
    for (const k of SERVIDOR.contrapartes) {
      for (const p of k.posiciones) expect((p.detalle as DetallePosicionTeDeben).tercero_id).toBe(k.tercero_id);
    }
    expect(SERVIDOR.contrapartes[0].tercero_id).not.toBe(SERVIDOR.contrapartes[1].tercero_id);
  });
  test('aditivo: un payload anterior, sin los campos nuevos, sigue valiendo y no marca antigüedad', () => {
    const antiguo: TeDebenPat = { ...SERVIDOR, contrapartes: [{ actor_id: 'a', nombre: 'Ana', te_debe: par(ag('1.00')), debes: par(ag(null)), posiciones: [posicion('x', 'DERECHO_COBRO', '1.00', 'a', {})] }] };
    const l = listadoContrapartes(antiguo, 'TE_DEBEN', 'MI_PARTE', HOY, '', 'ANTIGUEDAD');
    expect(l).toHaveLength(1);
    expect(l[0].antigua).toBe(false);
    expect(puedeLiquidar(true, true, antiguo.contrapartes[0].tercero_id, 'TE_DEBEN')).toBe(false);
  });
});
