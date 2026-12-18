// ============================================================
// GAPTO MOBILE 2027
// Fichero: a2_saldar_dominio.test.ts
// Ruta: mobile/__tests__/a2_saldar_dominio.test.ts
// Descripcion: A2 «Saldar» (F06-19) · dominio puro contra el modulo REAL: todos los oraculos del contrato v0.3 (F-01..F-03, F-08, F-09, §2.2-§2.6, T-A2-L1..L7) y los textos de RECHAZOS (F-07). F-06 (prueba estructural): solo `api/saldar.ts` construye la URL `/saldar` y solo `domain/saldar.ts` compone el cuerpo MANUAL.
// Version: 0.1.0 (F06-19 · 1217i A2)
// ============================================================

import * as dominio from '../src/domain/saldar';
import { ORACULOS } from './a2_saldar_oraculos';

declare const __dirname: string;
const fs: { readFileSync(f: string, e: 'utf8'): string; readdirSync(d: string, o: { withFileTypes: true }): { name: string; isDirectory(): boolean }[] } = require('fs');
const path: { join(...p: string[]): string } = require('path');

describe('A2 Saldar · oraculos del contrato (modulo real)', () => {
  for (const [nombre, oraculo] of Object.entries(ORACULOS)) {
    test(nombre, () => oraculo(dominio as unknown as Record<string, unknown>));
  }
});

describe('A2 Saldar · F-07 errores tipados y estados', () => {
  test('cada codigo de RECHAZOS del servidor tiene su texto; el desconocido cae al generico o al mensaje del servidor', () => {
    const esperados = ['TERCERO_NO_ENCONTRADO', 'MODO_ANTIGUEDAD_NO_DISPONIBLE', 'POSICION_NO_ELEGIBLE', 'CUENTA_REPARTO_DISTINTO', 'FECHA_FUTURA', 'IDENTIDAD_REUTILIZADA',
      'MODO_NO_VALIDO', 'CAMPO_NO_ADMITIDO', 'SELECCION_VACIA', 'SELECCION_DUPLICADA', 'IMPORTE_NO_VALIDO', 'FECHA_NO_VALIDA', 'EXCESO'];
    expect(Object.keys(dominio.RECHAZOS_SALDAR).sort()).toEqual([...esperados].sort());
    for (const c of esperados) expect(dominio.textoRechazoSaldar(c).length).toBeGreaterThan(0);
    expect(dominio.textoRechazoSaldar('RARO')).toBe(dominio.TEXTO_RECHAZO_GENERICO);
    expect(dominio.textoRechazoSaldar('CUENTA_SIN_CAPACIDAD', 'Esa cuenta no puede.')).toBe('Esa cuenta no puede.');
  });
  test('el cuerpo MANUAL usa los campos cerrados del servidor y no inventa orden', () => {
    const pl = dominio.componerPayload({ intencionId: 'i', importe: '50.00', cuentaId: 'c', fecha: '2026-12-01', seleccion: ['b', 'a'] });
    expect(Object.keys(pl).sort()).toEqual(['cuenta_id', 'fecha', 'importe', 'intencion_id', 'modo', 'posiciones_elegidas']);
    expect(pl.modo).toBe('MANUAL');
  });
  test('literales aprobados (15a P-04 = a)', () => {
    expect(dominio.TEXTO_ELEGIR_TODAS).toBe('Elegir todas las de la lista');
    expect(dominio.TITULO_A3).toBe('Revisa el cobro');
    expect(dominio.TEXTO_REPARTO_AL_GUARDAR).toBe('Se repartirá al guardar, con lo que se deba en ese momento.');
  });
});

describe('A2 Saldar · F-06 estructural', () => {
  const SRC = path.join(__dirname, '..', 'src');
  const ficheros = (d: string): string[] =>
    fs.readdirSync(d, { withFileTypes: true }).flatMap((e) => (e.isDirectory() ? ficheros(path.join(d, e.name)) : /\.tsx?$/.test(e.name) ? [path.join(d, e.name)] : []));
  const sinComentarios = (t: string) => t.replace(/\/\*[\s\S]*?\*\//g, '').replace(/^\s*\/\/.*$/gm, '').replace(/\s\/\/ .*$/gm, '');
  const todos = [...ficheros(SRC), path.join(__dirname, '..', 'App.tsx')];

  test('solo api/saldar.ts construye una URL con /saldar', () => {
    const duenos = todos.filter((f) => /\/terceros\/[^'"`\n]*\/saldar/.test(sinComentarios(fs.readFileSync(f, 'utf8'))));
    expect(duenos.map((f) => f.replace(/\\/g, '/').split('/mobile/')[1] ?? f)).toEqual(['src/api/saldar.ts']);
  });
  test('solo domain/saldar.ts compone el cuerpo MANUAL (posiciones_elegidas)', () => {
    const duenos = todos.filter((f) => sinComentarios(fs.readFileSync(f, 'utf8')).includes('posiciones_elegidas'));
    expect(duenos.map((f) => f.replace(/\\/g, '/').split('/mobile/')[1] ?? f).sort()).toEqual(['src/domain/saldar.ts']);
  });
  test('F-02/F-03 · App monta SaldarScreen y abre la ruta solo bajo rutaSaldarMontable()', () => {
    const app = sinComentarios(fs.readFileSync(path.join(__dirname, '..', 'App.tsx'), 'utf8'));
    expect(app).toContain('if (rutaSaldarMontable()) setSaldarDe(');
    expect(app).toContain('{saldarDe && rutaSaldarMontable() ? (');
    expect(app.match(/<SaldarScreen/g)?.length).toBe(1);
  });
  test('el flag de codigo esta apagado', () => {
    expect(fs.readFileSync(path.join(SRC, 'domain', 'saldar.ts'), 'utf8')).toMatch(/^export const SALDAR_EXPUESTO = false;$/m);
  });
});
