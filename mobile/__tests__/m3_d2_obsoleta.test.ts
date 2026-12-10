// ============================================================
// GAPTO MOBILE 2027
// Fichero: m3_d2_obsoleta.test.ts
// Ruta: mobile/__tests__/m3_d2_obsoleta.test.ts
// Descripción: Oráculos AJ-M3-D2-03 (dictamen M3 delta 2 v1.2, §4) de H-M3-D2-01 y H-M3-D2-02: una respuesta L-REN-03 anterior
//   a la vigente no decide ni lanza ninguna intención, y la invalidación (fallo, zona ausente o inválida) es la misma para el
//   gesto (`gestoCobroRenta`) y para la carga de la lista de `FilasRenta` (`cargarAdmisionLista`). Casos a) a e) del
//   dictamen; cada oráculo cuenta las intenciones lanzadas y, cuando hay una válida, comprueba su payload entero (no solo la
//   caché). Contraste contra 2e8e7c7: allí no existe `cargarAdmisionLista`; el test reproduce entonces la carga de
//   `FilasRenta` 0.3.0 tal cual (marcarConsulta → admisionCobro → aplicarAdmision con null si falla) para que la comparación
//   sea de comportamiento y no un fallo de importación.
// Versión: 0.1.0 (F06-04a M3 cola 0912M, mandato d86a545b…, dictamen c485835e…; AJ-M3-D2-01..03)
// ============================================================

import type { Respuesta } from '../src/api/cliente';
import type { AdmisionCobro } from '../src/api/rentas';
import * as dominio from '../src/domain/rentas';
import * as estado from '../src/state/gestoRenta';
import { admision } from './m3_rentas_fixtures';

type Lanzada = { clave: string; ruta: string; recursoId: string | null; componer: (id: string) => Record<string, unknown> };
type Leer = (id: string) => Promise<Respuesta<AdmisionCobro>>;

const MADRID = 'Europe/Madrid';
const NY = 'America/New_York';
const AHORA = new Date('2026-12-08T12:00:00Z'); // Madrid 13:00 y Nueva York 07:00: mismo día natural 8
const DIA = '2026-12-08';
const ID = admision().prevision_id;

/** Admisión del servidor del día 8 con la versión `rv` de la previsión (la propuesta la lleva). */
function adm(rv: number, cambios: Partial<AdmisionCobro> = {}): AdmisionCobro {
  const b = admision({ dia_funcional: DIA, fecha_esperada: '2026-12-01', zona_propietario: MADRID });
  return { ...b, propuesta: b.propuesta ? { ...b.propuesta, fecha: DIA, row_version: rv } : null, ...cambios };
}
const DESFAVORABLE = (rv: number) => adm(rv, { admisible: false, motivo: 'NO_ABIERTA', estado: 'CERRADA' });
const ok = (a: AdmisionCobro): Respuesta<AdmisionCobro> => ({ tipo: 'OK', datos: a }) as Respuesta<AdmisionCobro>;
const FALLA: Respuesta<AdmisionCobro> = { tipo: 'INDETERMINADO', mensaje: 'x' } as Respuesta<AdmisionCobro>;

function diferido<T>() {
  let resolver: (v: T) => void = () => undefined;
  const p = new Promise<T>((r) => { resolver = r; });
  return { p, resolver };
}

/** Un gesto de B1 sobre la caché compartida; `lanzadas` acumula las intenciones que la cola recibiría. */
function gesto(cache: Map<string, AdmisionCobro>, lanzadas: Lanzada[], consultar: () => Promise<Respuesta<AdmisionCobro>>, zona = MADRID) {
  return estado.gestoCobroRenta({
    fila: { id: ID, concepto: 'Renta ALLE · diciembre' }, cache, diaActual: DIA, ahora: AHORA, zonaDispositivo: zona,
    consultar: () => consultar(),
    lanzar: (a) => { lanzadas.push(a as unknown as Lanzada); return true; },
  });
}

/** La carga de la lista de FilasRenta (la vigente; en 2e8e7c7, la de FilasRenta 0.3.0, reproducida). */
async function cargaLista(cache: Map<string, AdmisionCobro>, leer: Leer): Promise<void> {
  const m = estado as unknown as { cargarAdmisionLista?: (c: Map<string, AdmisionCobro>, id: string, l: Leer, ahora: Date) => Promise<unknown> };
  if (m.cargarAdmisionLista) {
    await m.cargarAdmisionLista(cache, ID, leer, AHORA);
    return;
  }
  const orden = dominio.marcarConsulta(cache, ID);
  const r = await leer(ID).catch(() => null);
  dominio.aplicarAdmision(cache, ID, orden, r && r.tipo === 'OK' ? r.datos : null);
}

/** Payload congelado esperado de una intención válida (e). */
function payloadEsperado(a: AdmisionCobro, intencion: string) {
  const p = a.propuesta as NonNullable<AdmisionCobro['propuesta']>;
  return { intencion_id: intencion, contrato_id: a.contrato_id, prevision_id: p.prevision_id, prevision_row_version: p.row_version,
    cuenta_id: p.cuenta_id, fecha_cobro: p.fecha, importe: p.importe, obligaciones: [] };
}

describe('AJ-M3-D2-01 · una respuesta anterior a la vigente no decide ni lanza', () => {
  test('a) gesto antiguo favorable que llega después de una admisión nueva desfavorable: 0 intenciones y la caché sigue desfavorable', async () => {
    const cache = new Map<string, AdmisionCobro>();
    const lanzadas: Lanzada[] = [];
    const lento = diferido<Respuesta<AdmisionCobro>>();
    const g1 = gesto(cache, lanzadas, () => lento.p);
    const d2 = await gesto(cache, lanzadas, async () => ok(DESFAVORABLE(2)));
    lento.resolver(ok(adm(1)));
    const d1 = await g1;
    expect(lanzadas).toHaveLength(0);
    expect(d2.accion).toBe('NINGUNA');
    expect(d1).toEqual({ fila: 2, accion: 'NINGUNA', estado: 'OBSOLETA' });
    expect(cache.get(ID)?.estado).toBe('CERRADA');
  });

  test('b) gesto antiguo favorable que llega después de una carga de lista más reciente y desfavorable: 0 intenciones', async () => {
    const cache = new Map<string, AdmisionCobro>();
    const lanzadas: Lanzada[] = [];
    const lento = diferido<Respuesta<AdmisionCobro>>();
    const g1 = gesto(cache, lanzadas, () => lento.p);
    await cargaLista(cache, async () => ok(DESFAVORABLE(2)));
    lento.resolver(ok(adm(1)));
    const d1 = await g1;
    expect(lanzadas).toHaveLength(0);
    expect(d1).toEqual({ fila: 2, accion: 'NINGUNA', estado: 'OBSOLETA' });
    expect(cache.get(ID)?.estado).toBe('CERRADA');
  });
});

describe('AJ-M3-D2-02 · invalidación coherente (fallo y zona) para el gesto y la lista', () => {
  test('c1) gesto antiguo favorable después de una renovación de gesto más reciente fallida: 0 intenciones y sin admisión en caché', async () => {
    const cache = new Map<string, AdmisionCobro>([[ID, adm(1)]]);
    const lanzadas: Lanzada[] = [];
    const lento = diferido<Respuesta<AdmisionCobro>>();
    const g1 = gesto(cache, lanzadas, () => lento.p, NY);           // zona distinta: consulta en cada gesto
    const d2 = await gesto(cache, lanzadas, async () => FALLA, NY);
    lento.resolver(ok(adm(1)));
    const d1 = await g1;
    expect(lanzadas).toHaveLength(0);
    expect(d2).toMatchObject({ fila: 1, accion: 'ABRIR_B3B' });
    expect(d1).toEqual({ fila: 2, accion: 'NINGUNA', estado: 'OBSOLETA' });
    expect(cache.has(ID)).toBe(false);
  });

  test('c2) carga de lista antigua favorable después de un gesto más reciente fallido: no vuelve a habilitar la admisión', async () => {
    const cache = new Map<string, AdmisionCobro>();
    const lanzadas: Lanzada[] = [];
    const lento = diferido<Respuesta<AdmisionCobro>>();
    const carga = cargaLista(cache, () => lento.p);
    await gesto(cache, lanzadas, async () => FALLA);
    lento.resolver(ok(adm(1)));
    await carga;
    expect(cache.has(ID)).toBe(false);
    // Gesto siguiente (misma zona y mismo día): sin caché vuelve a consultar; la consulta falla → ninguna intención.
    let consultas = 0;
    const d3 = await gesto(cache, lanzadas, async () => { consultas += 1; return FALLA; });
    expect(consultas).toBe(1);
    expect(d3.accion).not.toBe('COBRAR');
    expect(lanzadas).toHaveLength(0);
  });

  test('c3) gesto antiguo favorable después de una carga de lista más reciente fallida: 0 intenciones', async () => {
    const cache = new Map<string, AdmisionCobro>();
    const lanzadas: Lanzada[] = [];
    const lento = diferido<Respuesta<AdmisionCobro>>();
    const g1 = gesto(cache, lanzadas, () => lento.p);
    await cargaLista(cache, async () => FALLA);
    lento.resolver(ok(adm(1)));
    const d1 = await g1;
    expect(lanzadas).toHaveLength(0);
    expect(d1).toEqual({ fila: 2, accion: 'NINGUNA', estado: 'OBSOLETA' });
    expect(cache.has(ID)).toBe(false);
  });

  test('d1) respuesta del gesto con zona inválida: sin gesto y la caché no conserva una admisión utilizable', async () => {
    const cache = new Map<string, AdmisionCobro>([[ID, adm(1)]]);
    const lanzadas: Lanzada[] = [];
    const d = await gesto(cache, lanzadas, async () => ok(adm(2, { zona_propietario: 'Marte/Olimpo' })), NY);
    expect(lanzadas).toHaveLength(0);
    expect(d).toMatchObject({ fila: 1, accion: 'ABRIR_B3B' });
    expect(cache.has(ID)).toBe(false);
  });

  test('d2) carga de lista con zona ausente: la caché no conserva la admisión y el gesto siguiente vuelve a consultar', async () => {
    const cache = new Map<string, AdmisionCobro>([[ID, adm(1)]]);
    const lanzadas: Lanzada[] = [];
    const sin = adm(2) as Partial<AdmisionCobro>;
    delete sin.zona_propietario;
    await cargaLista(cache, async () => ok(sin as AdmisionCobro));
    expect(cache.has(ID)).toBe(false);
    let consultas = 0;
    const d = await gesto(cache, lanzadas, async () => { consultas += 1; return FALLA; });
    expect(consultas).toBe(1);
    expect(d.accion).not.toBe('COBRAR');
    expect(lanzadas).toHaveLength(0);
  });
});

describe('D3 · una admisión nueva no favorable impide la intención (discriminante propio: M-D3, M-D3b)', () => {
  test('D3b) la renovación trae admisible = false sin motivo: 0 intenciones aunque la caché anterior fuera favorable', async () => {
    const cache = new Map<string, AdmisionCobro>([[ID, adm(1)]]);
    const lanzadas: Lanzada[] = [];
    const d = await gesto(cache, lanzadas, async () => ok(adm(2, { admisible: false, motivo: null })), NY);
    expect(d.accion).not.toBe('COBRAR');
    expect(lanzadas).toHaveLength(0);
  });
});

describe('e) recuento de intenciones y payload de la intención válida', () => {
  test('e1) gesto nuevo favorable con una carga de lista antigua que responde después: 1 intención con el payload de la respuesta del gesto', async () => {
    const cache = new Map<string, AdmisionCobro>();
    const lanzadas: Lanzada[] = [];
    const lento = diferido<Respuesta<AdmisionCobro>>();
    const carga = cargaLista(cache, () => lento.p);
    const d = await gesto(cache, lanzadas, async () => ok(adm(2)));
    lento.resolver(ok(DESFAVORABLE(1)));
    await carga;
    expect(d.accion).toBe('COBRAR');
    expect(lanzadas).toHaveLength(1);
    expect(lanzadas[0]).toMatchObject({ clave: ID, ruta: 'COBRO_RENTA', recursoId: ID });
    const payload = lanzadas[0].componer('int-1');
    expect(payload).toEqual(payloadEsperado(adm(2), 'int-1'));
    expect(Object.isFrozen(payload)).toBe(true);
    expect(cache.get(ID)?.propuesta?.row_version).toBe(2);
  });

  test('e2) dos gestos favorables en orden: cada uno lanza la suya con su versión (no se fabrica otra intención)', async () => {
    const cache = new Map<string, AdmisionCobro>();
    const lanzadas: Lanzada[] = [];
    await gesto(cache, lanzadas, async () => ok(adm(2)), NY);
    await gesto(cache, lanzadas, async () => ok(adm(3)), NY);
    expect(lanzadas).toHaveLength(2);
    expect(lanzadas.map((x) => x.componer('i').prevision_row_version)).toEqual([2, 3]);
  });

  test('e3) en a), b) y c) la salida obsoleta no consulta otra vez (sin reintento): una consulta por gesto', async () => {
    const cache = new Map<string, AdmisionCobro>();
    const lanzadas: Lanzada[] = [];
    let consultas = 0;
    const lento = diferido<Respuesta<AdmisionCobro>>();
    const g1 = gesto(cache, lanzadas, () => { consultas += 1; return lento.p; });
    await gesto(cache, lanzadas, async () => { consultas += 1; return ok(DESFAVORABLE(2)); });
    lento.resolver(ok(adm(1)));
    await g1;
    expect(consultas).toBe(2);
    expect(lanzadas).toHaveLength(0);
  });
});
