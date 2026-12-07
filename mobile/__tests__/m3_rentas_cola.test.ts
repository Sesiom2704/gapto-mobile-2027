// ============================================================
// GAPTO MOBILE 2027
// Fichero: m3_rentas_cola.test.ts
// Ruta: mobile/__tests__/m3_rentas_cola.test.ts
// Descripción: F06-04a M3 · ruta `COBRO_RENTA` de COLA-AR y gesto B1 (contrato v0.4 §5.2, §5.4, §7.2, §7.3, §9.5–§9.8). Ejecuta contra la cola REAL los oráculos de `m3_rentas_cola_oraculos.ts` (cero POST en el plazo y al deshacer, confirmación solo tras el servidor, respuesta perdida con un solo hecho y reenvío idéntico, `modo` W3→W2 sin cambio visible, W6 primero con B10b, orden inverso, desfase ajeno, otra intención que cobró, relectura fallida, cambio de versión durante el envío, restauración cruzando la medianoche y flag apagado con una intención persistida) y prueba el gesto (`gestoCobroRenta`): admisión del día anterior → nueva consulta antes de fijar; cero POST al abrir el formulario; solo la fila 7 llega a la cola.
// Versión: 0.1.0 (F06-04a M3 (mandato 0e9c3045…, contrato v0.4 cc3e8185…))
// ============================================================

import type { Respuesta } from '../src/api/cliente';
import type { AdmisionCobro } from '../src/api/rentas';
import { ColaAccionRapida } from '../src/state/colaAccionRapida';
import { gestoCobroRenta, type AccionCobroRenta } from '../src/state/gestoRenta';
import { ORACULOS_COLA } from './m3_rentas_cola_oraculos';
import { admision, HOY, PREV } from './m3_rentas_fixtures';

describe('COBRO_RENTA con la cola real', () => {
  for (const [nombre, o] of Object.entries(ORACULOS_COLA)) {
    test(nombre, async () => {
      await o(ColaAccionRapida);
    });
  }
});

describe('gesto B1 (§9.5, §9.6)', () => {
  const fila = { id: PREV, concepto: 'Renta ALLE' };
  function deps(cache: Map<string, AdmisionCobro>, respuesta: Respuesta<AdmisionCobro>, dia = HOY) {
    const consultas: string[] = [];
    const lanzadas: AccionCobroRenta[] = [];
    return {
      consultas,
      lanzadas,
      d: {
        fila, cache, diaActual: dia,
        consultar: async (id: string) => {
          consultas.push(id);
          return respuesta;
        },
        lanzar: (a: AccionCobroRenta) => {
          lanzadas.push(a);
          return true;
        },
      },
    };
  }

  test('medianoche antes del gesto: la admisión de ayer obliga a consultar y la intención nace con la fecha de hoy', async () => {
    const ayer = admision({ dia_funcional: '2026-12-06', propuesta: { ...admision().propuesta!, fecha: '2026-12-06' } });
    const x = deps(new Map([[PREV, ayer]]), { tipo: 'OK', datos: admision() });
    const d = await gestoCobroRenta(x.d);
    expect(x.consultas).toEqual([PREV]);
    expect(d.fila).toBe(7);
    expect(x.lanzadas).toHaveLength(1);
    const payload = x.lanzadas[0].componer('i-1');
    expect(payload).toMatchObject({ intencion_id: 'i-1', fecha_cobro: HOY, prevision_row_version: 3, importe: '561.00' });
    expect(x.lanzadas[0]).toMatchObject({ clave: PREV, ruta: 'COBRO_RENTA', recursoId: PREV });
    expect(x.d.cache.get(PREV)?.dia_funcional).toBe(HOY);
  });

  test('con la admisión de hoy en caché no se consulta', async () => {
    const x = deps(new Map([[PREV, admision()]]), { tipo: 'INDETERMINADO', mensaje: '' });
    expect((await gestoCobroRenta(x.d)).fila).toBe(7);
    expect(x.consultas).toEqual([]);
  });

  test('si la nueva consulta falla: fila 1, B3b sin datos y aviso; nada a la cola', async () => {
    const x = deps(new Map([[PREV, admision({ dia_funcional: '2026-12-06' })]]), { tipo: 'INDETERMINADO', mensaje: '' });
    const d = await gestoCobroRenta(x.d);
    expect(d).toEqual({ fila: 1, accion: 'ABRIR_B3B', propuesta: null, aviso: 'No se ha podido comprobar el cobro' });
    expect(x.lanzadas).toEqual([]);
  });

  test.each([
    ['saldo parcial', { cubierto: '100.00', admisible: false, motivo: 'COBRO_PARCIAL' }, 3],
    ['no vencida', { fecha_esperada: '2027-01-01', admisible: false, motivo: 'NO_VENCIDA' }, 4],
    ['obligación de W3', { obligaciones_previstas: [{ actor_id: 'a', tercero_id: 't', nombre: 'Simón', importe: '189.00' }], admisible: false, motivo: 'CON_OBLIGACIONES' }, 5],
    ['pérdida de elegibilidad', { admisible: false, motivo: 'CUENTA_SIN_CAPACIDAD' }, 6],
    ['igualdad de W2 en la fecha del cobro', { admisible: false, motivo: 'CUENTA_REPARTO_DISTINTO' }, 6],
    ['igualdad de W2 en la fecha esperada', { admisible: false, motivo: 'REPARTO_PERIODO_DISTINTO' }, 6],
    ['no abierta', { estado: 'REALIZADA', admisible: false, motivo: 'NO_ABIERTA' }, 2],
  ] as const)('%s: el gesto no cobra (fila %#) y no llega nada a la cola', async (_n, cambios, filaEsperada) => {
    const x = deps(new Map(), { tipo: 'OK', datos: admision(cambios as Partial<AdmisionCobro>) });
    const d = await gestoCobroRenta(x.d);
    expect(d.fila).toBe(filaEsperada);
    expect(d.accion).not.toBe('COBRAR');
    expect(x.lanzadas).toEqual([]);
  });
});
