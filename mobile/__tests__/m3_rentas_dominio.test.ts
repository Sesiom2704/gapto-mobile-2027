// ============================================================
// GAPTO MOBILE 2027
// Fichero: m3_rentas_dominio.test.ts
// Ruta: mobile/__tests__/m3_rentas_dominio.test.ts
// Descripción: F06-04a M3 · lógica pura de rentas (`src/domain/rentas.ts`; contrato v0.4 §9). Ejecuta contra el módulo REAL todos los oráculos discriminantes de `m3_rentas_oraculos.ts` (§9.5 fila a fila y precedencia, §9.6 día funcional y congelación, §5.4/§9.8 A/B/C) y añade los casos sin mutante: estimación de A10/A12 separada del resultado (§9.1), L2 «Lleva / Duró · desde el inicio» (§9.4), prórroga siempre a fin de mes (§5.1), textos de la sección D y resumen del cobro que no depende de `modo` (contrato §3).
// Versión: 0.1.0 (F06-04a M3 (mandato 0e9c3045…, contrato v0.4 cc3e8185…))
// ============================================================

import * as m from '../src/domain/rentas';
import { prevision, renta } from './m3_rentas_fixtures';
import { ORACULOS } from './m3_rentas_oraculos';

describe('oráculos discriminantes contra el módulo real', () => {
  for (const [nombre, o] of Object.entries(ORACULOS)) {
    test(nombre, async () => {
      await o(m);
    });
  }
});

describe('§9.1 · estimación (antes) y resultado (después)', () => {
  const r = renta([
    prevision({ id: 'mayo', clave_mes: '2027-05', fecha_esperada: '2027-05-01' }),
    prevision({ id: 'junio', clave_mes: '2027-06', fecha_esperada: '2027-06-01' }),
    prevision({ id: 'julio', clave_mes: '2027-07', fecha_esperada: '2027-07-01' }),
    prevision({ id: 'agosto', clave_mes: '2027-08', fecha_esperada: '2027-08-01', cubierto: '100.00', queda: '461.00' }),
    prevision({ id: 'sept-cobrada', clave_mes: '2027-09', fecha_esperada: '2027-09-01', estado: 'REALIZADA', rama_cierre: 'COBRADA', cubierto: '561.00', queda: '0.00' }),
  ]);
  test('solo abiertas sin cobros con fecha posterior al nuevo fin; las parcialmente cubiertas aparte', () => {
    const e = m.estimarFin(r, '2027-05-31')!;
    expect(e.podrianDejar.map((p) => p.id)).toEqual(['junio', 'julio']);
    expect(e.conCobros.map((p) => p.id)).toEqual(['agosto']);
    expect(m.textoPodrianDejar(e.podrianDejar.length)).toBe('Podrían dejar de preverse: 2 meses');
    expect(m.textoPodrianDejar(1)).toBe('Podrían dejar de preverse: 1 mes');
    expect(m.TEXTO_ESTIMACION).toBe('Estimación');
    expect(m.TEXTO_CON_COBROS).toBe('Con cobros: se revisarán');
  });
  test('sin L-REN-01, sin fecha o con renta inconsistente: no se muestra', () => {
    expect(m.estimarFin(null, '2027-05-31')).toBeNull();
    expect(m.estimarFin(r, null)).toBeNull();
    expect(m.estimarFin({ ...r, estado_renta: 'INCONSISTENTE' }, '2027-05-31')).toBeNull();
  });
  test('resultado de W6: de la respuesta; en un replay (canceladas vacías), de la relectura; nunca la estimación', () => {
    const resp = { contrato_id: 'c', regla_id: 'r', fecha_fin_real: '2027-05-31', canceladas: ['a', 'b', 'c'], idempotente: false, modificadas: ['x'] };
    expect(m.resultadoTerminacion(resp, null)).toMatchObject({ canceladas: 3, modificadas: 1, fuente: 'RESPUESTA' });
    const rel = renta([prevision({ id: 'a', rama_cierre: 'CANCELADA_POR_TERMINACION', estado: 'CANCELADA' }), prevision({ id: 'b' })]);
    expect(m.resultadoTerminacion({ ...resp, canceladas: [], idempotente: true }, rel)).toMatchObject({ canceladas: 1, conservadas: 1, fuente: 'RELECTURA' });
    expect(m.resultadoTerminacion({ ...resp, canceladas: [], idempotente: true }, null).fuente).toBe('DESCONOCIDA');
    expect(m.lineasResultado(m.resultadoTerminacion(resp, rel))).toEqual(['Cobros previstos quitados: 3', 'Cobros previstos que se conservan: 1', 'Cobros previstos modificados: 1']);
  });
  test('resultado de W5: lo creado según la respuesta', () => {
    expect(m.lineasResultado(m.resultadoProrroga({ contrato_id: 'c', regla_id: 'r', fecha_fin_prevista: '2028-06-30', nuevas: ['1', '2'], idempotente: false }))).toEqual(['Cobros previstos creados: 2']);
  });
});

describe('§9.4 · L2', () => {
  test('«Lleva» vigente y «Duró» finalizado, siempre «desde el inicio»', () => {
    expect(m.textoDuracion({ modo: 'LLEVA', desde: '2024-09-01', hasta: '2026-11-07', anios: 2, meses: 2, dias: 6 })).toEqual({ etiqueta: 'Lleva', valor: '2 años y 2 meses · desde el inicio' });
    expect(m.textoDuracion({ modo: 'DURO', desde: '2025-07-01', hasta: '2026-07-31', anios: 1, meses: 0, dias: 30 })).toEqual({ etiqueta: 'Duró', valor: '1 año · desde el inicio' });
    expect(m.textoDuracion({ modo: 'DURO', desde: '2026-07-01', hasta: '2026-07-01', anios: 0, meses: 0, dias: 0 })?.valor).toBe('0 días · desde el inicio');
    expect(m.textoDuracion({ modo: 'LLEVA', desde: '2026-12-01', hasta: '2026-12-07', anios: 0, meses: 0, dias: 6 })?.valor).toBe('6 días · desde el inicio');
  });
  test('inicio desconocido o futuro (null): la línea no se muestra', () => {
    expect(m.textoDuracion(null)).toBeNull();
    expect(m.textoDuracion(undefined)).toBeNull();
  });
});

describe('§5.1 · prórroga a fin de mes y último día de la terminación', () => {
  test('«Prorrogar un año» siempre el último día del mes (nunca el 15)', () => {
    expect(m.finProrrogaUnAnio('2027-06-15')).toBe('2028-06-30');
    expect(m.finProrrogaUnAnio('2027-08-31')).toBe('2028-08-31');
    expect(m.finProrrogaUnAnio('2027-02-28')).toBe('2028-02-29');
    expect(m.finProrrogaUnAnio('2028-02-29')).toBe('2029-02-28');
    expect(m.finProrrogaUnAnio('2027-04-30')).toBe('2028-04-30');
  });
  test('«Fin de mes / Día 15» y propuesta del último día', () => {
    expect(m.ajustarDia('2027-05-10', 'FIN_DE_MES')).toBe('2027-05-31');
    expect(m.ajustarDia('2027-02-10', 'FIN_DE_MES')).toBe('2027-02-28');
    expect(m.ajustarDia('2027-05-31', 'DIA_15')).toBe('2027-05-15');
    expect(m.ultimoDiaPropuesto('2027-06-01')).toBe('2027-05-31');
    expect(m.ultimoDiaPropuesto('2027-01-10')).toBe('2026-12-31');
    expect(m.ultimoDiaPropuesto('2027-06-30')).toBe('2027-06-30');
  });
});

describe('sección D y textos', () => {
  test('literal del servidor con su encabezado y la acción', () => {
    const t = m.textoRechazo('COBRO', 'CUENTA_DESCONOCIDA', 'Esa cuenta no puede recibir este cobro. No se ha guardado nada.');
    expect(t).toEqual({ caja: 'No se ha registrado. Esa cuenta no puede recibir este cobro. No se ha guardado nada.', accion: 'ELEGIR_OTRA_CUENTA', falta: 'Falta: elegir otra cuenta' });
    expect(m.textoRechazo('TERMINACION', 'CONTRATO_PERIODO_CERRADO', 'Algún mes afectado ya está cerrado. No se ha guardado nada.', { meses: ['2027-05'] }).caja)
      .toBe('No se ha terminado. Algún mes afectado ya está cerrado. No se ha guardado nada. Meses cerrados: 2027-05.');
    expect(m.textoRechazo('PRORROGA', 'PRORROGA_NO_CLASIFICABLE', 'x').accion).toBe('VER_COBROS_MES');
    expect(m.textoRechazo('COBRO', 'COBRO_SIN_PARTICIPACION_PROPIA', 'x').falta).toBe('No se puede cobrar esta renta');
  });
  test('una cancelación nunca se llama perdón', () => {
    expect(m.textoEstadoObservado({ estado: 'CANCELADA', rama_cierre: 'CANCELADA_POR_TERMINACION' })).toBe('Cancelado · contrato terminado');
    expect(m.textoEstadoObservado({ estado: 'CANCELADA', rama_cierre: 'CANCELADA_OTRA' })).toBe('Cancelado');
    expect(m.textoEstadoObservado({ estado: 'OMITIDA', rama_cierre: 'NO_COBRADA' })).toBe('No se cobró');
    expect(m.textoEstadoObservado({ estado: 'REALIZADA', rama_cierre: 'PERDONADA' })).toBe('Perdonado');
  });
  test('detalle de E-M3-02 (B4/B4b): los dos repartos con su fecha', () => {
    const d = m.detalleRepartos({
      cuenta: { fecha: '2028-01-03', partes: [{ actor_id: 'a', porcentaje: '60.0000', propio: true, tercero_id: null, nombre: 'Tú' }, { actor_id: 'b', porcentaje: '40.0000', propio: false, tercero_id: 't', nombre: 'Simón' }] },
      vivienda: { fecha: '2027-11-01', partes: [{ actor_id: 'a', porcentaje: '50.0000', propio: true, tercero_id: null, nombre: 'Tú' }, { actor_id: 'b', porcentaje: '50.0000', propio: false, tercero_id: 't', nombre: 'Simón' }] },
    })!;
    expect(m.textoPartes(d.cuenta.partes)).toBe('60 % tú · 40 % Simón');
    expect(m.textoPartes(d.vivienda.partes)).toBe('50 % tú · 50 % Simón');
    expect(m.detalleRepartos(undefined)).toBeNull();
  });
  test('C1: primer y segundo aviso', () => {
    const t = { clave: 'k', tipo: 'FIN_CONTRATO' as const, contrato_id: 'c', contrato_nombre: 'FUEN Hab. 1', propiedad_nombre: 'F', fecha_fin_prevista: '2027-06-30', aviso: '2027-05-01', dias_restantes: 40 };
    expect(m.textoAviso(t)).toBe('1.er aviso');
    expect(m.textoAviso({ ...t, aviso: '2027-06-01' })).toBe('2.º aviso');
    expect(m.tituloTarea(t)).toBe('Termina el contrato · FUEN Hab. 1');
  });
  test('títulos de los cobros previstos (mes, medio mes y resto del mes)', () => {
    expect(m.tituloPrevision({ clave_mes: '2026-12', tipo: 'MES' })).toBe('Renta diciembre 2026');
    expect(m.tituloPrevision({ clave_mes: '2027-06', tipo: 'MEDIO_MES' })).toBe('Renta junio 2027 · medio mes');
    expect(m.tituloPrevision({ clave_mes: '2027-06', tipo: 'COMPLEMENTARIA' })).toBe('Renta junio 2027 · resto del mes');
  });
});

describe('contrato §3 · `modo` W3 → W2 en el replay no cambia nada visible', () => {
  const base = {
    hecho_id: 'h', prevision_id: 'p', idempotente: false,
    atribuciones: [{ actor_id: 'yo', importe: '561.00' }], obligaciones: [],
    actores: [{ actor_id: 'yo', propio: true, tercero_id: null, nombre: 'Tú' }],
  };
  test('mismo resumen con modo W3 (primera respuesta) y W2 (replay)', () => {
    const primera = m.resumenCobro({ ...base, modo: 'W3' });
    const replay = m.resumenCobro({ ...base, modo: 'W2', idempotente: true });
    expect(replay).toEqual(primera);
    expect(primera).toEqual({ total: '561.00', tuParte: '561.00', otras: [], debes: [] });
  });
  test('las deudas salen de la lista de obligaciones (B3c «Le debes a Simón»)', () => {
    const r = m.resumenCobro({
      ...base, modo: 'W3',
      atribuciones: [{ actor_id: 'yo', importe: '189.00' }, { actor_id: 'sim', importe: '189.00' }],
      obligaciones: [{ actor_id: 'sim', importe: '189.00' }],
      actores: [{ actor_id: 'yo', propio: true, tercero_id: null, nombre: 'Tú' }, { actor_id: 'sim', propio: false, tercero_id: 't-sim', nombre: 'Simón' }],
    });
    expect(r).toEqual({ total: '378.00', tuParte: '189.00', otras: [{ nombre: 'Simón', importe: '189.00' }], debes: [{ nombre: 'Simón', importe: '189.00', tercero_id: 't-sim' }] });
  });
});
