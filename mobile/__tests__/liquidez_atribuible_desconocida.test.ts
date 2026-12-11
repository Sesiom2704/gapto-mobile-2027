// ============================================================
// GAPTO MOBILE 2027
// Fichero: liquidez_atribuible_desconocida.test.ts
// Ruta: mobile/__tests__/liquidez_atribuible_desconocida.test.ts
// Descripción: F06 TU-F06 B6 · 0912N paso 1 · enmienda B2 v1.2 E-3 (T-LIQ-18, T-CUE-14f; R-0912N-05): el cliente admite `liquidez_atribuible: null` con `liquidez_atribuible_causa: 'SIN_REPARTO_EN_FECHA'`, y ningún consumidor de `mobile/src` lee el campo para convertir `null` en 0 (hoy solo lo declara el tipo `ResultadoCompra`). Si mañana una pantalla lo lee, este inventario obliga a revisarla.
// Versión: 0.1.0 (F06 TU-F06 B6 · 0912N paso 1 · mandato 44c786f8…)
// ============================================================
import type { ResultadoCompra } from '../src/api/patrimonio';

// Módulos de Node disponibles en Jest; tipado mínimo local (como ds_conformidad) para no añadir @types/node.
declare const __dirname: string;
interface Entrada { name: string; isDirectory(): boolean }
interface Uso { f: string; i: number; l: string }
const fs: { readdirSync(d: string, o: { withFileTypes: true }): Entrada[]; readFileSync(f: string, e: 'utf8'): string } = require('fs');
const path: { join(...p: string[]): string } = require('path');

const SRC = path.join(__dirname, '..', 'src');

function ficheros(dir: string): string[] {
  return fs.readdirSync(dir, { withFileTypes: true }).flatMap((e: Entrada) => {
    const p = path.join(dir, e.name);
    return e.isDirectory() ? ficheros(p) : /\.(ts|tsx)$/.test(e.name) ? [p] : [];
  });
}

function relativo(f: string): string {
  return f.slice(SRC.length + 1).split('\\').join('/');
}

describe('liquidez atribuible desconocida (E-3)', () => {
  test('T-LIQ-18: el tipo admite el par desconocido y el par conocido', () => {
    const desconocida: ResultadoCompra['compra'] = {
      hechos: [], coste_adquisicion: null, sale_de_tus_cuentas: '-12000.00',
      liquidez_atribuible: null, liquidez_atribuible_causa: 'SIN_REPARTO_EN_FECHA', gasto_del_mes: '0.00', atribucion: null,
    };
    const conocida: ResultadoCompra['compra'] = { ...desconocida, liquidez_atribuible: '-20.00', liquidez_atribuible_causa: null };
    const antigua: ResultadoCompra['compra'] = { ...conocida };
    delete (antigua as { liquidez_atribuible_causa?: unknown }).liquidez_atribuible_causa;  // respuesta anterior: sin causa
    expect(desconocida.liquidez_atribuible).toBeNull();
    expect(conocida.liquidez_atribuible).toBe('-20.00');
    expect(antigua.liquidez_atribuible_causa).toBeUndefined();
  });

  test('T-CUE-14f: ningún consumidor de src lee el campo (solo el tipo) ni lo coacciona a 0', () => {
    const usos: Uso[] = ficheros(SRC).flatMap((f: string) => fs.readFileSync(f, 'utf8').split('\n')
      .map((l: string, i: number) => ({ f: relativo(f), i: i + 1, l }))
      .filter((x: Uso) => x.l.includes('liquidez_atribuible')));
    expect(usos.map((x: Uso) => x.f)).toEqual(['api/patrimonio.ts', 'api/patrimonio.ts', 'api/patrimonio.ts']);
    expect(usos.filter((x: Uso) => /\?\?\s*0|\|\|\s*0|Number\(|parseFloat\(/.test(x.l))).toEqual([]);
  });
});
