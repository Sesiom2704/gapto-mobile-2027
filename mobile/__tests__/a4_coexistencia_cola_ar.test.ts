// ============================================================
// GAPTO MOBILE 2027
// Fichero: a4_coexistencia_cola_ar.test.ts
// Ruta: mobile/__tests__/a4_coexistencia_cola_ar.test.ts
// Descripción: F06 0912L tanda A · A4 (contrato §A4.1 y §A4.1 bis; mandato 7c343d8b… punto 2): coexistencia FUNCIONAL
//   en `colaAccionRapida.ts` de la partición de fianzas de la op 8 (C-6, H-MAP-01) y la ruta COBRO_RENTA de M3, en el
//   mismo proceso, con el mismo almacén físico, el mismo reloj y el mismo ejecutor. Discrimina:
//   - mismo código tipado, dos políticas: en la partición de fianzas BLOQUEADA (siempre bloquean); en COBRO_RENTA,
//     RECHAZADA sin reenvío ni intención nueva (situación A de §9.8) y nunca BLOQUEADA;
//   - almacenes disjuntos: cada instancia escribe solo su clave; la histórica nunca adopta filas de fianza ni la de
//     fianzas una de COBRO_RENTA (la ve como estructura inválida en SU clave, no en la otra);
//   - exclusión por intención en cada cola (otra intención sobre la misma fila no entra);
//   - autoridad: retirar la de fianzas no detiene la histórica, y la sucesora adopta solo la partición de fianzas;
//   - recuperación durable: reiniciar las dos instancias restaura cada una lo suyo (BLOQUEADA y RECHAZADA).
//   El plazo 0 de I2 no existe aún en este árbol (I2 va en commits aparte, AJ-TA-17); se añadirá con I2.
// Versión: 0.1.0 (F06 0912L tanda A · A4)
// Versión: 0.2.0 (F06 1219 B4-GUARDA-01 [F06-27]): la fila COBRO_RENTA en la clave de fianzas pasa de «estructura inválida» a «registro ajeno conservado» (contrato B4 v0.4 §2, M-B4-G6).
// ============================================================
import type { Respuesta } from '../src/api/cliente';
import { claveFila, textosCola } from '../src/domain/fianza';
import {
  CLAVE_ALMACEN_FIANZA,
  ColaAccionRapida,
  CONFIG_FIANZA,
  PLAZO_DESHACER_MS,
  claveDe,
  type AlmacenCola,
  type EjecutorCola,
  type IntencionCola,
  type NuevaIntencion,
  type Temporizadores,
} from '../src/state/colaAccionRapida';

class Reloj implements Temporizadores {
  t = 0;
  private cola: { id: number; en: number; fn: () => void }[] = [];
  private sig = 0;
  ahora = () => this.t;
  programar = (fn: () => void, ms: number) => {
    const id = ++this.sig;
    this.cola.push({ id, en: this.t + ms, fn });
    return id;
  };
  cancelar = (id: unknown) => {
    this.cola = this.cola.filter((x) => x.id !== id);
  };
  async avanzar(ms: number) {
    const fin = this.t + ms;
    for (;;) {
      this.cola.sort((a, b) => a.en - b.en);
      const x = this.cola[0];
      if (!x || x.en > fin) break;
      this.cola.shift();
      this.t = x.en;
      x.fn();
      await asentar();
    }
    this.t = fin;
    await asentar();
  }
}
const asentar = async () => {
  for (let i = 0; i < 40; i++) await Promise.resolve();
};

const IDENT = 'A';
const CONTRATO = 'c1';
const PREV = 'p-renta-1';

/** Un solo almacén físico; cada instancia lo ve entero (como AsyncStorage) y se registra quién escribe qué clave. */
class Fisico {
  datos = new Map<string, string>();
  escrituras: { quien: string; clave: string }[] = [];
  vista(quien: string): AlmacenCola {
    return {
      leer: async (k) => this.datos.get(k) ?? null,
      escribir: async (k, t) => {
        this.escrituras.push({ quien, clave: k });
        this.datos.set(k, t);
      },
    };
  }
}

type Resp = Respuesta<unknown>;
class Servidor {
  llamadas: IntencionCola[] = [];
  /** Respuesta por ruta (la primera de su lista); sin guion: OK. */
  guion: Record<string, Resp[]> = {};
  relecturas: string[] = [];
  ejecutor(): EjecutorCola {
    return {
      enviar: async (i) => {
        this.llamadas.push(JSON.parse(JSON.stringify(i)));
        return this.guion[i.ruta]?.shift() ?? { tipo: 'OK', datos: { idempotente: false } };
      },
      identidad: async () => IDENT,
      estadoPrevision: async () => null,
      releerRenta: async (contratoId: string) => {
        this.relecturas.push(contratoId);
        return { tipo: 'FALLO' } as never;
      },
    };
  }
}
const rechazo = (codigo: string): Resp => ({ tipo: 'RECHAZADO', codigo, mensaje: `Motivo ${codigo}` });

let n = 0;
const id = () => `00000000-0000-4000-8000-${String(++n).padStart(12, '0')}`;
const fianzaD = (): NuevaIntencion => ({
  clave: claveFila('FIANZA_D', CONTRATO), ruta: 'FIANZA_D', recursoId: CONTRATO,
  payload: { intencion_id: id(), importe: '900.00', fecha: '2026-11-10', cuenta_id: 'cta', fianza_row_version: 1 } as never,
  textos: textosCola('FIANZA_D', '900.00'),
});
const cobroRenta = (): NuevaIntencion => ({
  clave: PREV, ruta: 'COBRO_RENTA', recursoId: PREV,
  payload: { intencion_id: id(), prevision_id: PREV, contrato_id: CONTRATO, importe: '561.00', fecha_cobro: '2026-12-07',
             cuenta_id: 'cta', prevision_row_version: 3 } as never,
  textos: { pildora: 'Cobro de renta', deshacer: 'Deshacer' } as never,
});

function montar(f = new Fisico(), srv = new Servidor(), reloj = new Reloj()) {
  const historica = new ColaAccionRapida(srv.ejecutor(), f.vista('historica'), reloj);
  const fianzas = new ColaAccionRapida(srv.ejecutor(), f.vista('fianzas'), reloj, CONFIG_FIANZA);
  return { f, srv, reloj, historica, fianzas };
}
const CLAVE_FIANZAS = `${CLAVE_ALMACEN_FIANZA}:${IDENT}`;

test('mismo código tipado, dos políticas: BLOQUEADA en la partición de fianzas, RECHAZADA (A de §9.8) en COBRO_RENTA', async () => {
  const { srv, reloj, historica, fianzas } = montar();
  await historica.restaurar();
  await fianzas.restaurar();
  srv.guion = { FIANZA_D: [rechazo('IDENTIDAD_REUTILIZADA_CON_OTRA_INTENCION')],
                COBRO_RENTA: [rechazo('IDENTIDAD_REUTILIZADA_CON_OTRA_INTENCION')] };
  expect(fianzas.lanzar(fianzaD())).toBe(true);
  expect(historica.lanzar(cobroRenta())).toBe(true);
  await reloj.avanzar(PLAZO_DESHACER_MS + 1000);
  expect(fianzas.get(claveFila('FIANZA_D', CONTRATO))!.estado).toBe('BLOQUEADA');
  expect(historica.get(PREV)!.estado).toBe('RECHAZADA');
  // ni reenvío ni intención nueva en ninguna de las dos
  expect(srv.llamadas.map((x) => x.ruta).sort()).toEqual(['COBRO_RENTA', 'FIANZA_D']);
  await reloj.avanzar(60_000);
  expect(srv.llamadas).toHaveLength(2);
});

test('COBRO_RENTA con un código de relectura relee la renta; la fianza no lo conoce y no relee nada', async () => {
  const { srv, reloj, historica, fianzas } = montar();
  await historica.restaurar();
  await fianzas.restaurar();
  srv.guion = { COBRO_RENTA: [rechazo('VERSION_DESFASADA')], FIANZA_D: [{ tipo: 'OK', datos: {} }] };
  historica.lanzar(cobroRenta());
  fianzas.lanzar(fianzaD());
  await reloj.avanzar(PLAZO_DESHACER_MS + 1000);
  expect(srv.relecturas).toEqual([CONTRATO]);
  expect(historica.get(PREV)!.estado).toBe('RECHAZADA');
  expect(fianzas.get(claveFila('FIANZA_D', CONTRATO))?.estado ?? 'CONFIRMADA').not.toBe('BLOQUEADA');
});

test('almacenes disjuntos y recuperación durable: cada instancia escribe y restaura solo lo suyo', async () => {
  const m = montar();
  await m.historica.restaurar();
  await m.fianzas.restaurar();
  m.srv.guion = { FIANZA_D: [rechazo('FIANZA_INCONSISTENTE')], COBRO_RENTA: [rechazo('NO_ABIERTA')] };
  m.fianzas.lanzar(fianzaD());
  m.historica.lanzar(cobroRenta());
  await m.reloj.avanzar(PLAZO_DESHACER_MS + 1000);
  expect(m.f.escrituras.filter((e) => e.quien === 'fianzas').every((e) => e.clave === CLAVE_FIANZAS)).toBe(true);
  expect(m.f.escrituras.filter((e) => e.quien === 'historica').every((e) => e.clave === claveDe(IDENT))).toBe(true);
  expect(m.f.datos.get(claveDe(IDENT))).not.toContain('FIANZA_');
  expect(m.f.datos.get(CLAVE_FIANZAS)).not.toContain('COBRO_RENTA');
  // reinicio (cambio de estado de la app): dos instancias nuevas sobre el mismo almacén físico
  const r = montar(m.f, new Servidor(), new Reloj());
  await r.historica.restaurar();
  await r.fianzas.restaurar();
  expect(r.fianzas.ilegible()).toBe(false);
  expect(r.fianzas.intenciones().map((x) => [x.ruta, x.estado])).toEqual([['FIANZA_D', 'BLOQUEADA']]);
  expect(r.historica.intenciones().map((x) => x.ruta)).not.toContain('FIANZA_D');
});

test('una fila COBRO_RENTA en la clave de fianzas es de otra partición (B4-GUARDA-01): se CONSERVA sin ejecutarse, no bloquea ni toca la histórica', async () => {
  const f = new Fisico();
  const ajena = JSON.stringify({ clave: PREV, ruta: 'COBRO_RENTA', estado: 'RECHAZADA' });
  f.datos.set(CLAVE_FIANZAS, '[' + ajena + ']');
  const m = montar(f);
  await m.historica.restaurar();
  await m.fianzas.restaurar();
  expect(m.fianzas.ilegible()).toBe(false);
  expect(m.fianzas.intenciones()).toEqual([]);
  expect(m.fianzas.lanzar(fianzaD())).toBe(true);
  expect(m.historica.lanzar(cobroRenta())).toBe(true);
  await m.reloj.avanzar(PLAZO_DESHACER_MS + 1000);
  expect(m.srv.llamadas.map((x) => x.ruta).sort()).toEqual(['COBRO_RENTA', 'FIANZA_D']);
  expect(f.datos.get(CLAVE_FIANZAS)).toContain(ajena);   // la fila ajena sigue literal tras varias escrituras
});

test('exclusión por intención en cada cola: otra intención sobre la misma fila no entra', async () => {
  const { historica, fianzas } = montar();
  await historica.restaurar();
  await fianzas.restaurar();
  expect(fianzas.lanzar(fianzaD())).toBe(true);
  expect(fianzas.lanzar(fianzaD())).toBe(false);
  expect(historica.lanzar(cobroRenta())).toBe(true);
  expect(historica.lanzar(cobroRenta())).toBe(false);
});

test('autoridad: retirar la de fianzas no detiene COBRO_RENTA; la sucesora adopta solo la partición de fianzas', async () => {
  const m = montar();
  await m.historica.restaurar();
  await m.fianzas.restaurar();
  m.srv.guion = { FIANZA_D: [rechazo('FIANZA_INCONSISTENTE')] };
  m.fianzas.lanzar(fianzaD());
  await m.reloj.avanzar(PLAZO_DESHACER_MS + 1000);
  await m.fianzas.retirar();
  m.historica.lanzar(cobroRenta());
  await m.reloj.avanzar(PLAZO_DESHACER_MS + 1000);
  expect(m.srv.llamadas.map((x) => x.ruta)).toEqual(['FIANZA_D', 'COBRO_RENTA']);
  expect(m.fianzas.lanzar(fianzaD())).toBe(false);                  // retirada: ya no escribe
  const sucesora = new ColaAccionRapida(m.srv.ejecutor(), m.f.vista('sucesora'), m.reloj, CONFIG_FIANZA);
  await sucesora.restaurar();
  expect(sucesora.intenciones().map((x) => [x.ruta, x.estado])).toEqual([['FIANZA_D', 'BLOQUEADA']]);
  expect(m.historica.get(PREV)!.estado).toBe('CONFIRMADA');
});
