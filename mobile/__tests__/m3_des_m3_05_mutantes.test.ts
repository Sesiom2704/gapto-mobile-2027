// ============================================================
// GAPTO MOBILE 2027
// Fichero: m3_des_m3_05_mutantes.test.ts
// Ruta: mobile/__tests__/m3_des_m3_05_mutantes.test.ts
// Descripción: Arnés de mutantes de DES-M3-05 (contrato M3 v0.4.1 §9.6 y §9.12; mandato 997f5115…, decisión 09b-1) con la técnica
//   de m3_rentas_mutantes.test.ts: lee el fuente REAL (`src/domain/rentas.ts` y `src/state/gestoRenta.ts`), exige el texto del
//   mutante exactamente una vez, lo aplica EN MEMORIA (transpileModule) y ejecuta los oráculos conductuales de la zona contra el
//   gesto así cargado; el mutante tiene que hacer fallar al menos uno. Nada se escribe en disco.
//   M-Z1 sin renovación por zona distinta (a); M-Z1b zona comparada siempre igual (a); M-Z2 día local del dispositivo en lugar del
//   del propietario (b); M-Z3 renovación en bucle mientras el día devuelto ≠ el local (c, «sin bucle»); M-Z4 caché antigua sin zona
//   no consulta; M-Z5 renovación fallida que recae en la caché (D).
// Versión: 0.1.0 (F06-04a M3 subsanación P3, mandato 997f5115…, decisión 09b-1)
// Versión: 0.2.0 (F06-04a M3 cola 0912H, mandato 90f4fa28…, AJ-M3-DELTA-02): oráculos de los casos 1-7 de la revisora (cambio de
//   día con la misma zona, dispositivo por delante del propietario, horario de verano de Europe/Madrid en marzo y octubre de
//   2027, admisión obsoleta con renovación fallida, respuestas fuera de orden, sin bucle con zona inválida, zona del propietario
//   ausente o inválida sin gesto) y mutantes M-Z6 (desfase fijo, sin horario de verano), M-Z7/M-Z7b (respuesta vieja pisa a
//   la nueva), M-Z8 (zona inválida cae en el gesto) y M-Z9 (sin renovación por cambio de día).
// ============================================================

import type { Respuesta } from '../src/api/cliente';
import type { AdmisionCobro } from '../src/api/rentas';
import { admision } from './m3_rentas_fixtures';

declare const __dirname: string;
const fs: { readFileSync(f: string, e: 'utf8'): string } = require('fs');
const path: { join(...p: string[]): string; dirname(p: string): string; resolve(...p: string[]): string } = require('path');
const ts: { transpileModule(s: string, o: unknown): { outputText: string }; ModuleKind: { CommonJS: number }; ScriptTarget: { ES2019: number } } = require('typescript');

const DOMINIO = path.join(__dirname, '..', 'src', 'domain', 'rentas.ts');
const GESTO = path.join(__dirname, '..', 'src', 'state', 'gestoRenta.ts');
const LF = String.fromCharCode(10);
const leerFuente = (f: string) => fs.readFileSync(f, 'utf8').split(String.fromCharCode(13) + LF).join(LF);

function transpilar(fichero: string, fuente: string, req: (s: string) => unknown): Record<string, unknown> {
  const salida = ts.transpileModule(fuente, { fileName: fichero, compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2019, esModuleInterop: true } }).outputText;
  const mod: { exports: Record<string, unknown> } = { exports: {} };
  // eslint-disable-next-line no-new-func
  new Function('exports', 'require', 'module', salida)(mod.exports, req, mod);
  return mod.exports;
}

type Gesto = (d: Record<string, unknown>) => Promise<{ accion: string }>;

/** gestoCobroRenta cargado en memoria con el dominio y el gesto dados (fuentes, mutados o no). */
function cargarGesto(fuenteDominio: string, fuenteGesto: string): Gesto {
  const dirD = path.dirname(DOMINIO);
  const dominio = transpilar(DOMINIO, fuenteDominio, (s) => (s.startsWith('.') ? require(path.resolve(dirD, s)) : require(s)));
  const dirG = path.dirname(GESTO);
  const gesto = transpilar(GESTO, fuenteGesto, (s) => {
    if (s === '../domain/rentas') return dominio;
    return s.startsWith('.') ? require(path.resolve(dirG, s)) : require(s);
  });
  const g = gesto.gestoCobroRenta as Gesto;
  (g as unknown as { dominio: Record<string, unknown> }).dominio = dominio;
  return g;
}

// ---------------------------------------------------------------- escenario (los mismos que m3_des_m3_05_zona.test.ts)
const MADRID = 'Europe/Madrid';
const NY = 'America/New_York';
function diaEn(instante: Date, zona: string): string {
  const p = new Intl.DateTimeFormat('en-CA', { timeZone: zona, year: 'numeric', month: '2-digit', day: '2-digit' }).formatToParts(instante);
  const v = (t: string) => p.find((x) => x.type === t)?.value ?? '';
  return `${v('year')}-${v('month')}-${v('day')}`;
}
function servidor(instante: Date, zona = MADRID, cambios: Partial<AdmisionCobro> = {}): AdmisionCobro {
  const dia = diaEn(instante, zona);
  const b = admision({ dia_funcional: dia, fecha_esperada: '2026-12-01', zona_propietario: zona });
  return { ...b, propuesta: b.propuesta ? { ...b.propuesta, fecha: dia } : null, ...cambios };
}
const CRUCE = new Date('2026-12-08T23:30:00Z');
const ANTES = new Date('2026-12-08T20:00:00Z');
const MISMO = new Date('2026-12-08T12:00:00Z');

async function correr(g: Gesto, cache: AdmisionCobro | null, instante: Date, resp: () => Respuesta<AdmisionCobro>, zonaDisp: string, diaLocal?: string) {
  const c = new Map<string, AdmisionCobro>();
  if (cache) c.set(cache.prevision_id, cache);
  const n = { consultas: 0, lanzadas: [] as { componer: (id: string) => { fecha_cobro: string } }[] };
  const d = await g({
    fila: { id: admision().prevision_id, concepto: 'Renta' }, cache: c, diaActual: diaLocal ?? diaEn(instante, zonaDisp), ahora: instante,
    zonaDispositivo: zonaDisp, consultar: async () => { n.consultas += 1; return resp(); },
    lanzar: (a: { componer: (id: string) => { fecha_cobro: string } }) => { n.lanzadas.push(a); return true; },
  });
  return { d, ...n };
}
const ok = (a: AdmisionCobro) => () => ({ tipo: 'OK', datos: a }) as Respuesta<AdmisionCobro>;
const falla = () => ({ tipo: 'INDETERMINADO', mensaje: 'x' }) as Respuesta<AdmisionCobro>;
function cierto(c: boolean, m: string) { if (!c) throw new Error(m); }

const ORACULOS: Record<string, (g: Gesto) => Promise<void>> = {
  'A · cruce de día: consulta y día del propietario': async (g) => {
    const r = await correr(g, servidor(ANTES), CRUCE, ok(servidor(CRUCE)), NY);
    cierto(r.consultas === 1 && r.d.accion === 'COBRAR' && r.lanzadas[0]?.componer('i').fecha_cobro === '2026-12-09', 'A');
  },
  'B · zonas distintas, mismo día: consulta en cada gesto': async (g) => {
    const r = await correr(g, servidor(MISMO), MISMO, ok(servidor(MISMO)), NY);
    cierto(r.consultas === 1, 'B');
  },
  'C · día devuelto distinto del local: una sola consulta': async (g) => {
    const r = await correr(g, null, CRUCE, ok(servidor(CRUCE)), NY);
    cierto(r.consultas === 1 && r.d.accion === 'COBRAR' && Object.isFrozen(r.lanzadas[0]?.componer('i')), 'C');
  },
  'D · renovación fallida con caché: ninguna intención': async (g) => {
    const r = await correr(g, servidor(ANTES), CRUCE, falla, NY);
    cierto(r.d.accion !== 'COBRAR' && r.lanzadas.length === 0, 'D');
  },
  'D3 · renovación que deja de admitir: ninguna intención': async (g) => {
    const r = await correr(g, servidor(ANTES), CRUCE, ok(servidor(CRUCE, MADRID, { admisible: false, motivo: 'NO_ABIERTA', estado: 'CERRADA' })), NY);
    cierto(r.d.accion !== 'COBRAR' && r.lanzadas.length === 0, 'D3');
  },
  'misma zona y caché válida: sin consulta': async (g) => {
    const r = await correr(g, servidor(MISMO), MISMO, ok(servidor(MISMO)), MADRID);
    cierto(r.consultas === 0 && r.d.accion === 'COBRAR', 'normal');
  },
  'caché antigua sin zona: consulta': async (g) => {
    const vieja = { ...servidor(MISMO) } as Partial<AdmisionCobro>;
    delete vieja.zona_propietario;
    const r = await correr(g, vieja as AdmisionCobro, MISMO, ok(servidor(MISMO)), MADRID);
    cierto(r.consultas === 1, 'antigua');
  },
  'día del propietario, no el reloj local': async (g) => {
    const K = 'Pacific/Kiritimati';
    const r = await correr(g, servidor(MISMO, K), MISMO, ok(servidor(MISMO, K)), K, '2026-12-08');
    cierto(r.consultas === 0 && r.lanzadas[0]?.componer('i').fecha_cobro === '2026-12-09', 'propietario');
  },
};

// ---------------------------------------------------------------- casos 1-7 de la revisora (cola 0912H, AJ-M3-DELTA-02)
type Dominio = { marcarConsulta: (c: Map<string, AdmisionCobro>, id: string) => number; aplicarAdmision: (c: Map<string, AdmisionCobro>, id: string, n: number, a: AdmisionCobro | null) => boolean };
function diferido<T>() {
  let resolver: (v: T) => void = () => undefined;
  const p = new Promise<T>((r) => { resolver = r; });
  return { p, resolver };
}
const MAR_ANTES = new Date('2027-03-27T22:59:00Z');   // 23:59 CET del sábado 27 (cambio a CEST a las 01:00 UTC del 28)
const MAR_DESPUES = new Date('2027-03-27T23:00:00Z'); // 00:00 del domingo 28 en Madrid
const OCT_ANTES = new Date('2027-10-30T21:59:00Z');   // 23:59 CEST del sábado 30
const OCT_DESPUES = new Date('2027-10-30T22:00:00Z'); // 00:00 CEST del domingo 31 (el cambio a CET es a las 01:00 UTC del 31)
const OCT_FIN = new Date('2027-10-31T23:00:00Z');     // 00:00 CET del lunes 1 de noviembre (ya +1)
Object.assign(ORACULOS, {
  'caso 1 · misma zona, cambio de día entre admisión y gesto: una consulta y día nuevo': async (g: Gesto) => {
    const r = await correr(g, servidor(new Date('2026-12-08T22:59:00Z')), new Date('2026-12-08T23:00:00Z'), ok(servidor(new Date('2026-12-08T23:00:00Z'))), MADRID);
    cierto(r.consultas === 1 && r.lanzadas[0]?.componer('i').fecha_cobro === '2026-12-09', 'caso 1');
  },
  'caso 2 · dispositivo ya en el día siguiente y propietario aún no: consulta y día del propietario': async (g: Gesto) => {
    const T = new Date('2026-12-08T16:00:00Z'); // Tokio 01:00 del 9; Madrid 17:00 del 8
    const r = await correr(g, servidor(T), T, ok(servidor(T)), 'Asia/Tokyo');
    cierto(r.consultas === 1 && r.lanzadas[0]?.componer('i').fecha_cobro === '2026-12-08', 'caso 2');
  },
  'caso 3 · marzo (CET→CEST): 23:59 sin consulta, 00:00 con consulta y día 28': async (g: Gesto) => {
    const a = await correr(g, servidor(MAR_ANTES), MAR_ANTES, ok(servidor(MAR_ANTES)), MADRID);
    const b = await correr(g, servidor(MAR_ANTES), MAR_DESPUES, ok(servidor(MAR_DESPUES)), MADRID);
    cierto(a.consultas === 0 && b.consultas === 1 && b.lanzadas[0]?.componer('i').fecha_cobro === '2027-03-28', 'caso 3 marzo');
  },
  'caso 3 · octubre (CEST→CET): 31 a las 00:00 CEST y 1 a las 00:00 CET': async (g: Gesto) => {
    const a = await correr(g, servidor(OCT_ANTES), OCT_ANTES, ok(servidor(OCT_ANTES)), MADRID);
    const b = await correr(g, servidor(OCT_ANTES), OCT_DESPUES, ok(servidor(OCT_DESPUES)), MADRID);
    const c = await correr(g, servidor(OCT_DESPUES), OCT_FIN, ok(servidor(OCT_FIN)), MADRID);
    cierto(a.consultas === 0 && b.consultas === 1 && b.lanzadas[0]?.componer('i').fecha_cobro === '2027-10-31'
      && c.consultas === 1 && c.lanzadas[0]?.componer('i').fecha_cobro === '2027-11-01', 'caso 3 octubre');
  },
  'caso 4 · admisión obsoleta (misma zona) y renovación fallida: ninguna intención': async (g: Gesto) => {
    const r = await correr(g, servidor(ANTES), new Date('2026-12-09T10:00:00Z'), falla, MADRID);
    cierto(r.consultas === 1 && r.d.accion !== 'COBRAR' && r.lanzadas.length === 0, 'caso 4');
  },
  'caso 5 · gesto viejo que responde después del nuevo no lo pisa': async (g: Gesto) => {
    const c = new Map<string, AdmisionCobro>();
    const id = admision().prevision_id;
    const vieja = servidor(MISMO, MADRID, { row_version: 1 } as Partial<AdmisionCobro>);
    const nueva = servidor(MISMO, MADRID, { row_version: 2 } as Partial<AdmisionCobro>);
    const lento = diferido<Respuesta<AdmisionCobro>>();
    const base = { fila: { id, concepto: 'Renta' }, cache: c, diaActual: diaEn(MISMO, NY), ahora: MISMO, zonaDispositivo: NY, lanzar: () => true };
    const g1 = g({ ...base, consultar: () => lento.p });
    await g({ ...base, consultar: async () => ({ tipo: 'OK', datos: nueva }) as Respuesta<AdmisionCobro> });
    lento.resolver({ tipo: 'OK', datos: vieja } as Respuesta<AdmisionCobro>);
    await g1;
    cierto((c.get(id) as unknown as { row_version: number }).row_version === 2, 'caso 5 gestos');
  },
  'caso 5 · carga de la lista que responde después de un gesto no lo pisa': async (g: Gesto) => {
    const dom = (g as unknown as { dominio: Dominio }).dominio;
    const c = new Map<string, AdmisionCobro>();
    const id = admision().prevision_id;
    const ordenCarga = dom.marcarConsulta(c, id);                    // la carga pide primero
    await g({ fila: { id, concepto: 'Renta' }, cache: c, diaActual: diaEn(MISMO, NY), ahora: MISMO, zonaDispositivo: NY, lanzar: () => true,
      consultar: async () => ({ tipo: 'OK', datos: servidor(MISMO, MADRID, { row_version: 2 } as Partial<AdmisionCobro>) }) as Respuesta<AdmisionCobro> });
    const aplicada = dom.aplicarAdmision(c, id, ordenCarga, servidor(MISMO, MADRID, { row_version: 1 } as Partial<AdmisionCobro>));
    cierto(!aplicada && (c.get(id) as unknown as { row_version: number }).row_version === 2, 'caso 5 carga');
  },
  'caso 6 · zona inválida en cada respuesta: una consulta por gesto, sin bucle': async (g: Gesto) => {
    const r = await correr(g, null, MISMO, ok(servidor(MISMO, MADRID, { zona_propietario: 'Marte/Olimpo' })), NY);
    cierto(r.consultas === 1, 'caso 6');
  },
  'caso 7 · zona del propietario ausente: sin gesto, aviso de comprobación': async (g: Gesto) => {
    const sin = { ...servidor(MISMO) } as Partial<AdmisionCobro>;
    delete sin.zona_propietario;
    const r = await correr(g, null, MISMO, ok(sin as AdmisionCobro), NY);
    cierto(r.d.accion !== 'COBRAR' && r.lanzadas.length === 0 && (r.d as unknown as { fila: number }).fila === 1, 'caso 7 ausente');
  },
  'caso 7 · zona del propietario inválida: sin gesto aunque coincida el día del dispositivo': async (g: Gesto) => {
    const r = await correr(g, null, MISMO, ok(servidor(MISMO, MADRID, { zona_propietario: 'Marte/Olimpo' })), MADRID);
    cierto(r.d.accion !== 'COBRAR' && r.lanzadas.length === 0 && (r.d as unknown as { fila: number }).fila === 1, 'caso 7 inválida');
  },
});

async function queFallan(g: Gesto): Promise<string[]> {
  const f: string[] = [];
  for (const [n, o] of Object.entries(ORACULOS)) {
    try { await o(g); } catch { f.push(n); }
  }
  return f;
}

interface Mutante { id: string; condicion: string; fichero: string; original: string; mutado: string }
const M: Mutante[] = [
  { id: 'M-Z1', condicion: '(a) se suprime la renovación por zona distinta', fichero: DOMINIO,
    original: '  if (renovarPorZona(cache, zonaDispositivo)) return consultarUnaVez(consultar);\n', mutado: '' },
  { id: 'M-Z1b', condicion: '(a) la zona del dispositivo se da siempre por igual a la del propietario', fichero: DOMINIO,
    original: '  return cache.zona_propietario !== zonaDispositivo;', mutado: '  return false;' },
  { id: 'M-Z2', condicion: '(b) día local del dispositivo en lugar del día funcional del propietario', fichero: GESTO,
    original: '  const diaActual = (d.ahora ? diaFuncionalPropietario(cache, d.ahora) : null) ?? d.diaActual;', mutado: '  const diaActual = d.diaActual;' },
  { id: 'M-Z3', condicion: '(c) «sin bucle»: se vuelve a consultar mientras el día devuelto ≠ el día actual', fichero: DOMINIO,
    original: '  if (renovarPorZona(cache, zonaDispositivo)) return consultarUnaVez(consultar);',
    mutado: "  if (renovarPorZona(cache, zonaDispositivo)) { let l = await consultarUnaVez(consultar); for (let i = 0; i < 3 && l.tipo === 'OK' && l.datos.dia_funcional !== diaActual; i++) l = await consultarUnaVez(consultar); return l; }" },
  { id: 'M-Z4', condicion: 'caché antigua sin zona_propietario: no se consulta', fichero: DOMINIO,
    original: '  if (cache === null || !cache.zona_propietario) return true;', mutado: '  if (cache === null) return true;\n  if (!cache.zona_propietario) return false;' },
  { id: 'M-Z5', condicion: '(D) la renovación fallida recae en la admisión de la caché', fichero: DOMINIO,
    original: '  if (renovarPorZona(cache, zonaDispositivo)) return consultarUnaVez(consultar);',
    mutado: "  if (renovarPorZona(cache, zonaDispositivo)) { const l = await consultarUnaVez(consultar); return l.tipo === 'OK' || cache === null ? l : { tipo: 'OK', datos: cache }; }" },
  { id: 'M-Z6', condicion: 'caso 3: día con un desfase fijo +1 (sin horario de verano) en lugar de la zona IANA', fichero: DOMINIO,
    original: 'timeZone: zona,', mutado: "timeZone: 'Etc/GMT-1'," },
  { id: 'M-Z7', condicion: 'caso 5: una respuesta de una consulta anterior pisa la aplicada', fichero: DOMINIO,
    original: '  if (orden < (o.aplicada.get(id) ?? 0)) return false;\n', mutado: '' },
  { id: 'M-Z7b', condicion: 'caso 5: el gesto escribe la caché sin el orden de emisión', fichero: GESTO,
    original: '  if (l.tipo === \'OK\' && orden > 0) aplicarAdmision(d.cache, d.fila.id, orden, l.datos);', mutado: "  if (l.tipo === 'OK') d.cache.set(d.fila.id, l.datos);" },
  { id: 'M-Z8', condicion: 'caso 7: zona del propietario ausente o inválida no impide el gesto', fichero: GESTO,
    original: "  if (l.tipo === 'OK' && d.zonaDispositivo !== undefined && !zonaValida(l.datos.zona_propietario, d.ahora ?? new Date())) l = { tipo: 'FALLO' };\n", mutado: '' },
  { id: 'M-Z9', condicion: 'caso 1: sin renovación por cambio de día (misma zona)', fichero: DOMINIO,
    original: '  return cache.dia_funcional !== diaActual;', mutado: '  return false;' },
];

jest.setTimeout(120000);
const informe: { id: string; condicion: string; matan: string[] }[] = [];

test('original: todos los oráculos pasan sobre el fuente sin mutar (cargado igual que los mutantes)', async () => {
  expect(await queFallan(cargarGesto(leerFuente(DOMINIO), leerFuente(GESTO)))).toEqual([]);
});

describe('mutantes DES-M3-05: texto único y muerto por al menos un oráculo', () => {
  for (const mu of M) {
    test(`${mu.id} · ${mu.condicion}`, async () => {
      const fD = leerFuente(DOMINIO);
      const fG = leerFuente(GESTO);
      const fuente = mu.fichero === DOMINIO ? fD : fG;
      expect(fuente.split(mu.original).length - 1).toBe(1);
      const mutado = fuente.replace(mu.original, mu.mutado);
      expect(mutado).not.toBe(fuente);
      let fallan: string[];
      try {
        fallan = await queFallan(mu.fichero === DOMINIO ? cargarGesto(mutado, fG) : cargarGesto(fD, mutado));
      } catch (e) {
        fallan = [`(carga) ${String(e)}`];
      }
      informe.push({ id: mu.id, condicion: mu.condicion, matan: fallan });
      expect(fallan.length).toBeGreaterThan(0);
    });
  }
  afterAll(() => {
    const ruta = (globalThis as { process?: { env: Record<string, string | undefined> } }).process?.env.GAPTO_M3_DES05_MUTANTES_INFORME;
    if (ruta) require('fs').writeFileSync(ruta, JSON.stringify(informe, null, 2), 'utf8');
  });
});
