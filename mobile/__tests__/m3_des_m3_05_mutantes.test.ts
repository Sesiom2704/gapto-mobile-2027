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
  return gesto.gestoCobroRenta as Gesto;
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
