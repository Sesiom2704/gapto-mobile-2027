// ============================================================
// GAPTO MOBILE 2027
// Fichero: m3_des_m3_05_zona.test.ts
// Ruta: mobile/__tests__/m3_des_m3_05_zona.test.ts
// Descripción: Oráculos DES-M3-05-A..D (contrato M3 v0.4.1 §9.12; dictamen P3 v1.1 §6.1, AJ-CU3-07). Si la zona del
//   dispositivo difiere de la del propietario, en cada gesto se vuelve a consultar L-REN-03, sin bucle. Se simulan las
//   dos zonas sin tocar el reloj del sistema: el día local del dispositivo se calcula con Intl en la zona del dispositivo
//   (lo mismo que `FilasRenta` pasa como `diaActual = isoLocal(ahora())`) y el servidor responde con el día funcional del
//   propietario (Europe/Madrid). Se ejercita `gestoCobroRenta`, el gesto que usan Pendientes e Inicio.
// Versión: 0.1.0 (F06 · subsanación M3, AJ-CU3-07; mandato 4d67002b…, decisión 09a-2): fallaban contra 33d76b7 (STOP_M3_DES-M3-05).
// Versión: 0.2.0 (F06 · subsanación M3, mandato 997f5115…, decisión 09b-1): el gesto recibe `ahora` y la zona del dispositivo (como
//   `FilasRenta`) y la admisión trae `zona_propietario`. Casos nuevos: misma zona y caché válida → sin consulta; caché antigua sin
//   zona → consulta; día del PROPIETARIO y no el del reloj local del proceso (discrimina el mutante «día local»).
// ============================================================

import type { Respuesta } from '../src/api/cliente';
import type { AdmisionCobro } from '../src/api/rentas';
import { gestoCobroRenta, type AccionCobroRenta } from '../src/state/gestoRenta';
import { admision } from './m3_rentas_fixtures';

const ZONA_PROPIETARIO = 'Europe/Madrid';
const ZONA_DISPOSITIVO = 'America/New_York';

/** Día natural (YYYY-MM-DD) de un instante en una zona, sin depender de la zona del proceso. */
function diaEnZona(instante: Date, zona: string): string {
  const p = new Intl.DateTimeFormat('en-CA', { timeZone: zona, year: 'numeric', month: '2-digit', day: '2-digit' }).formatToParts(instante);
  const v = (t: string) => p.find((x) => x.type === t)?.value ?? '';
  return `${v('year')}-${v('month')}-${v('day')}`;
}

/** Admisión que el servidor devolvería al propietario en ese instante (día funcional y fecha de la propuesta). */
function admisionServidor(instante: Date, cambios: Partial<AdmisionCobro> = {}): AdmisionCobro {
  const dia = diaEnZona(instante, ZONA_PROPIETARIO);
  const base = admision({ dia_funcional: dia, fecha_esperada: '2026-12-01', zona_propietario: ZONA_PROPIETARIO });
  return { ...base, propuesta: base.propuesta ? { ...base.propuesta, fecha: dia } : null, ...cambios };
}

interface Montaje {
  consultas: number;
  lanzadas: AccionCobroRenta[];
  cache: Map<string, AdmisionCobro>;
}

function montaje(cacheInicial: AdmisionCobro | null): Montaje {
  const cache = new Map<string, AdmisionCobro>();
  if (cacheInicial) cache.set(cacheInicial.prevision_id, cacheInicial);
  return { consultas: 0, lanzadas: [], cache };
}

async function gesto(m: Montaje, instante: Date, servidor: () => Promise<Respuesta<AdmisionCobro>>, zonaDispositivo = ZONA_DISPOSITIVO) {
  const fila = { id: admision().prevision_id, concepto: 'Renta ALLE · diciembre' };
  return gestoCobroRenta({
    fila,
    cache: m.cache,
    diaActual: diaEnZona(instante, zonaDispositivo), // lo que FilasRenta pasa como respaldo: el día local del dispositivo
    ahora: instante,
    zonaDispositivo,
    consultar: () => {
      m.consultas += 1;
      return servidor();
    },
    lanzar: (a) => {
      m.lanzadas.push(a);
      return true;
    },
  });
}

// 2026-12-08T23:30Z: Madrid ya está en el día 9 (00:30); Nueva York sigue en el 8 (18:30).
const CRUCE = new Date('2026-12-08T23:30:00Z');
// Lectura anterior de la fila, cuando el propietario aún estaba en el día 8 (2026-12-08T20:00Z: Madrid 21:00).
const ANTES = new Date('2026-12-08T20:00:00Z');
// 2026-12-08T12:00Z: Madrid 13:00 y Nueva York 07:00, mismo día natural 8.
const MISMO_DIA = new Date('2026-12-08T12:00:00Z');

describe('DES-M3-05 · zona del dispositivo distinta de la del propietario (§9.12)', () => {
  test('precondición del escenario: las zonas y los días simulados son los previstos', () => {
    expect(diaEnZona(CRUCE, ZONA_PROPIETARIO)).toBe('2026-12-09');
    expect(diaEnZona(CRUCE, ZONA_DISPOSITIVO)).toBe('2026-12-08');
    expect(diaEnZona(MISMO_DIA, ZONA_PROPIETARIO)).toBe(diaEnZona(MISMO_DIA, ZONA_DISPOSITIVO));
  });

  test('DES-M3-05-A · diferencia de día natural: nueva consulta antes de la intención y día funcional autoritativo', async () => {
    const m = montaje(admisionServidor(ANTES)); // caché del día 8, coincide con el día local del dispositivo
    const d = await gesto(m, CRUCE, async () => ({ tipo: 'OK', datos: admisionServidor(CRUCE) }));
    expect(m.consultas).toBeGreaterThanOrEqual(1);
    expect(d.accion).toBe('COBRAR');
    expect(m.lanzadas).toHaveLength(1);
    const payload = m.lanzadas[0].componer('intencion-a');
    expect(payload.fecha_cobro).toBe('2026-12-09');
  });

  test('DES-M3-05-B · zonas distintas y mismo día natural: también se vuelve a consultar en cada gesto', async () => {
    const m = montaje(admisionServidor(MISMO_DIA));
    await gesto(m, MISMO_DIA, async () => ({ tipo: 'OK', datos: admisionServidor(MISMO_DIA) }));
    await gesto(m, MISMO_DIA, async () => ({ tipo: 'OK', datos: admisionServidor(MISMO_DIA) }));
    expect(m.consultas).toBe(2);
  });

  test('DES-M3-05-C · la nueva admisión trae un día funcional distinto del local: se completa sin bucle y la intención queda congelada', async () => {
    const m = montaje(null);
    const d = await gesto(m, CRUCE, async () => ({ tipo: 'OK', datos: admisionServidor(CRUCE) }));
    expect(m.consultas).toBe(1); // una sola consulta en el gesto, aunque el día funcional siga siendo distinto del local
    expect(d.accion).toBe('COBRAR');
    expect(m.lanzadas).toHaveLength(1);
    const p1 = m.lanzadas[0].componer('intencion-c');
    expect(Object.isFrozen(p1)).toBe(true);
    expect(p1.fecha_cobro).toBe('2026-12-09');
    // Un segundo gesto: una consulta más (cada gesto), nunca varias.
    await gesto(m, CRUCE, async () => ({ tipo: 'OK', datos: admisionServidor(CRUCE) }));
    expect(m.consultas).toBe(2);
  });

  test('DES-M3-05-D1 · la renovación falla (sin caché): no se crea ninguna intención', async () => {
    const m = montaje(null);
    const d = await gesto(m, CRUCE, async () => ({ tipo: 'INDETERMINADO', mensaje: 'sin conexión' }));
    expect(m.consultas).toBe(1);
    expect(d.accion).not.toBe('COBRAR');
    expect(m.lanzadas).toHaveLength(0);
  });

  test('DES-M3-05-D2 · la renovación falla con caché del mismo día local: no se crea ninguna intención con la admisión caducada', async () => {
    const m = montaje(admisionServidor(ANTES)); // caché del día 8; el propietario ya está en el 9
    const d = await gesto(m, CRUCE, async () => ({ tipo: 'INDETERMINADO', mensaje: 'sin conexión' }));
    expect(m.consultas).toBe(1);
    expect(d.accion).not.toBe('COBRAR');
    expect(m.lanzadas).toHaveLength(0);
  });

  test('DES-M3-05-D3 · la renovación deja de admitir el cobro: no se crea ninguna intención', async () => {
    const m = montaje(admisionServidor(ANTES));
    const d = await gesto(m, CRUCE, async () => ({ tipo: 'OK', datos: admisionServidor(CRUCE, { admisible: false, motivo: 'NO_ABIERTA', estado: 'CERRADA' }) }));
    expect(m.consultas).toBe(1);
    expect(d.accion).not.toBe('COBRAR');
    expect(m.lanzadas).toHaveLength(0);
  });
});

describe('DES-M3-05 · uso normal y caché antigua (decisión 09b-1)', () => {
  test('misma zona, mismo día y caché válida: no se consulta', async () => {
    const m = montaje(admisionServidor(MISMO_DIA));
    const d = await gesto(m, MISMO_DIA, async () => ({ tipo: 'OK', datos: admisionServidor(MISMO_DIA) }), ZONA_PROPIETARIO);
    expect(m.consultas).toBe(0);
    expect(d.accion).toBe('COBRAR');
    expect(m.lanzadas[0].componer('i').fecha_cobro).toBe(diaEnZona(MISMO_DIA, ZONA_PROPIETARIO));
  });

  test('misma zona y caché del día anterior del propietario: una consulta (§9.6)', async () => {
    const m = montaje(admisionServidor(ANTES));
    const d = await gesto(m, CRUCE, async () => ({ tipo: 'OK', datos: admisionServidor(CRUCE) }), ZONA_PROPIETARIO);
    expect(m.consultas).toBe(1);
    expect(m.lanzadas[0].componer('i').fecha_cobro).toBe('2026-12-09');
    expect(d.accion).toBe('COBRAR');
  });

  test('caché antigua sin zona_propietario: se consulta aunque el día coincida', async () => {
    const vieja = { ...admisionServidor(MISMO_DIA) } as AdmisionCobro;
    delete (vieja as Partial<AdmisionCobro>).zona_propietario;
    const m = montaje(vieja);
    await gesto(m, MISMO_DIA, async () => ({ tipo: 'OK', datos: admisionServidor(MISMO_DIA) }), ZONA_PROPIETARIO);
    expect(m.consultas).toBe(1);
  });

  test('el día es el del PROPIETARIO, no el del reloj local del proceso', async () => {
    // Propietario y dispositivo en Kiritimati (UTC+14): sin renovación por zona; la caché es de su día y es válida.
    const ZONA = 'Pacific/Kiritimati';
    const instante = new Date('2026-12-08T12:00:00Z'); // Kiritimati: 09-12 02:00
    const local = `${instante.getFullYear()}-${String(instante.getMonth() + 1).padStart(2, '0')}-${String(instante.getDate()).padStart(2, '0')}`;
    expect(diaEnZona(instante, ZONA)).toBe('2026-12-09');
    expect(local).not.toBe('2026-12-09'); // precondición: el reloj local del proceso no está en el día del propietario
    const base = admision({ dia_funcional: '2026-12-09', fecha_esperada: '2026-12-01', zona_propietario: ZONA });
    const cache = { ...base, propuesta: base.propuesta ? { ...base.propuesta, fecha: '2026-12-09' } : null };
    const m = montaje(cache);
    const d = await gestoCobroRenta({
      fila: { id: cache.prevision_id, concepto: 'Renta ALLE · diciembre' }, cache: m.cache, diaActual: local, ahora: instante,
      zonaDispositivo: ZONA, consultar: async () => { m.consultas += 1; return { tipo: 'OK', datos: cache }; },
      lanzar: (a) => { m.lanzadas.push(a); return true; },
    });
    expect(m.consultas).toBe(0);
    expect(d.accion).toBe('COBRAR');
    expect(m.lanzadas[0].componer('i').fecha_cobro).toBe('2026-12-09');
  });
});
