// ============================================================
// GAPTO MOBILE 2027
// Fichero: a2_saldar_mutantes.test.ts
// Ruta: mobile/__tests__/a2_saldar_mutantes.test.ts
// Descripcion: A2 «Saldar» (F06-19) · arnes de mutantes M-A2-01..10 y M-A2-L1..L3 (contrato v0.3 §3 y §4). Lee el fuente REAL de `domain/saldar.ts`, normaliza a LF, aplica cada mutante de texto exacto EN MEMORIA (no escribe ficheros), lo transpila y lo evalua contra su oraculo. Clasificacion: MUERTO (el oraculo falla), NO DISCRIMINADO (pasa), INVALIDO (el texto no aparece exactamente una vez o no compila). Control en verde: el fuente sin mutar pasa TODOS los oraculos. «MUERTO POR OTRO» no se distingue aqui: cada mutante se evalua solo contra su oraculo asignado.
// Version: 0.1.0 (F06-19 · 1217i A2)
// ============================================================

import { MATA, ORACULOS } from './a2_saldar_oraculos';

declare const __dirname: string;
const fs: { readFileSync(f: string, e: 'utf8'): string } = require('fs');
const path: { join(...p: string[]): string } = require('path');
const ts: { transpileModule(s: string, o: unknown): { outputText: string }; ModuleKind: { CommonJS: number }; ScriptTarget: { ES2019: number } } = require('typescript');

const FUENTE = fs.readFileSync(path.join(__dirname, '..', 'src', 'domain', 'saldar.ts'), 'utf8').replace(/\r\n/g, '\n');

interface Mutante { id: string; original: string; mutado: string }
const M: Mutante[] = [
  { id: 'M-A2-01', original: 'export function botonSaldarVisible(flag: boolean = SALDAR_EXPUESTO): boolean {\n  return flag === true;', mutado: 'export function botonSaldarVisible(flag: boolean = SALDAR_EXPUESTO): boolean {\n  return true;' },
  { id: 'M-A2-01b', original: 'export const SALDAR_EXPUESTO = false;', mutado: 'export const SALDAR_EXPUESTO = true;' },
  { id: 'M-A2-02', original: 'export function rutaSaldarMontable(flag: boolean = SALDAR_EXPUESTO): boolean {\n  return flag === true;', mutado: 'export function rutaSaldarMontable(flag: boolean = SALDAR_EXPUESTO): boolean {\n  return true;' },
  { id: 'M-A2-03', original: 'return l.posiciones.map((x) => x.entidad_id);', mutado: 'return [...l.posiciones.map((x) => x.entidad_id), ...l.excluidas.map((x) => x.entidad_id)];' },
  { id: 'M-A2-04', original: 'return centimos(importe) > sumaSeleccion(l, sel);', mutado: 'return false;' },
  { id: 'M-A2-05', original: "    cobradas: r.cobradas.map((c) => ({ entidad_id: c.entidad_id, importe: c.importe, saldo_restante: c.saldo_restante, cerrada: c.cerrada })),",
    mutado: "    cobradas: r.seleccionadas.map((id) => ({ entidad_id: id, importe: r.importe, saldo_restante: '0.00', cerrada: true })),\n    // mutado" },
  { id: 'M-A2-06', original: "return l.estado === 'PARCIAL';", mutado: 'return false;' },
  { id: 'M-A2-07', original: "  return { paso: 'INDETERMINADO', mensaje: r.mensaje || TEXTO_INDETERMINADO, reutilizarIdentidad: true };", mutado: "  return { paso: 'A5', resultado: {} as ResultadoSaldar };" },
  { id: 'M-A2-08', original: 'return sellada ?? nuevoId();', mutado: 'return nuevoId();' },
  { id: 'M-A2-09', original: '    aviso: TEXTO_NO_ES_INGRESO, avisoReparto: TEXTO_REPARTO_AL_GUARDAR, segunLectura: TEXTO_SEGUN_LECTURA,', mutado: '    aviso: TEXTO_NO_ES_INGRESO, avisoReparto: TEXTO_REPARTO_AL_GUARDAR, segunLectura: TEXTO_SEGUN_LECTURA, reparto: p.filas.map((f) => ({ entidad_id: f.entidad_id, saldo_restante: "0.00" })),' },
  { id: 'M-A2-10', original: 'reenviarAutomatico: false,', mutado: 'reenviarAutomatico: true,' },
  { id: 'M-A2-L1', original: "etiqueta: concepto && concepto.length > 0 ? concepto : etiquetaReserva(x.origen_fecha) };\n  });", mutado: "etiqueta: concepto && concepto.length > 0 ? concepto : etiquetaReserva(x.origen_fecha) };\n  }).filter((f, i, a) => a.findIndex((g) => g.etiqueta === f.etiqueta) === i);" },
  { id: 'M-A2-L2', original: 'saldo: x.saldo, origen_fecha: x.origen_fecha, etiqueta:', mutado: 'saldo: (aux as unknown as { saldo?: string } | undefined)?.saldo ?? x.saldo, origen_fecha: x.origen_fecha, etiqueta:' },
  { id: 'M-A2-L3', original: 'return l.posiciones.map((x) => {\n    const aux', mutado: "return [...l.posiciones, ...validas.filter((y) => !l.posiciones.some((x) => x.entidad_id === y.entidad_id)).map((y) => ({ entidad_id: y.entidad_id, saldo: '0.00', origen_fecha: y.origen_fecha, origen_hecho_id: '' }))].map((x) => {\n    const aux" },
];

function cargar(fuente: string): Record<string, unknown> {
  const js = ts.transpileModule(fuente, { compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2019 } }).outputText;
  const mod = { exports: {} as Record<string, unknown> };
  const req = (n: string) => {
    if (n === './importe') return require('../src/domain/importe');
    throw new Error(`require inesperado: ${n}`);
  };
  new Function('require', 'module', 'exports', js)(req, mod, mod.exports);
  return mod.exports;
}
const pasa = (m: Record<string, unknown>, oraculo: string): boolean => {
  try {
    ORACULOS[oraculo](m);
    return true;
  } catch {
    return false;
  }
};

describe('A2 Saldar · mutantes', () => {
  test('control: el fuente sin mutar pasa todos los oraculos', () => {
    const m = cargar(FUENTE);
    for (const o of Object.keys(ORACULOS)) expect([o, pasa(m, o)]).toEqual([o, true]);
  });
  test('todos los mutantes del contrato estan definidos y tienen oraculo', () => {
    expect(M.map((x) => x.id).sort()).toEqual(Object.keys(MATA).sort());
    for (const o of Object.values(MATA)) expect(Object.keys(ORACULOS)).toContain(o);
  });
  for (const mu of M) {
    test(`${mu.id}: MUERTO por «${MATA[mu.id]}»`, () => {
      expect([mu.id, 'apariciones', FUENTE.split(mu.original).length - 1]).toEqual([mu.id, 'apariciones', 1]); // si no: INVALIDO
      const m = cargar(FUENTE.replace(mu.original, () => mu.mutado));
      expect([mu.id, pasa(m, MATA[mu.id])]).toEqual([mu.id, false]); // si pasa: NO DISCRIMINADO
    });
  }
});
