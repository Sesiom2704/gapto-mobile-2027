// ============================================================
// GAPTO MOBILE 2027
// Fichero: apariencia_escala.test.tsx
// Ruta: mobile/__tests__/apariencia_escala.test.tsx
// Descripción: AJ-SET-APA-04 (ADENDA_13 C; «Z1 a» de Moisés del 27-11 18:13): la escala de texto es del PROVEEDOR, no
//   global. Casos: dos proveedores a la vez (hermanos y anidados), cambios sucesivos, consumidor memoizado (repinta al
//   cambiar el tamaño y no al cambiar el acento), `escalarTexto` para estilos literales, escalas congeladas, y la guardia
//   que impide importar `tipo`/`importe` (o `escalaDe`) como valor fuera de src/theme/. Cada guarda tiene su mutante en
//   scripts/dev/mutantes_t6_apariencia_escala.py.
// Versión: 0.1.0 (ADENDA_13 C; rama t6-apariencia-escala, sin integrar)
// ============================================================

import { act, fireEvent, render, screen } from '@testing-library/react-native';
import React from 'react';
import { Dimensions, Pressable, Text } from 'react-native';

import { ProveedorTema, useApariencia, useEscala } from '../src/theme/tema';
import * as tokens from '../src/theme/tokens';
import { escalaDe } from '../src/theme/tokens';

const FS = Dimensions.get('window').fontScale;
/** Tamaño visible (base × factor × fontScale del sistema). */
const visible = (id: string) => (screen.getByTestId(id).props.style as { fontSize: number }).fontSize * FS;

function Sonda({ id }: { id: string }) {
  const { tipo, importe, escalarTexto } = useEscala();
  // Repintar SOLO este consumidor (sin repintar su proveedor): con una escala global, leería la del último proveedor.
  const [, setN] = React.useState(0);
  return (
    <>
      <Pressable testID={`${id}-repintar`} onPress={() => setN((n) => n + 1)} />
      <Text testID={`${id}-body`} style={tipo.body}>x</Text>
      <Text testID={`${id}-hero`} style={importe.hero}>1</Text>
      <Text testID={`${id}-literal`} style={{ fontSize: escalarTexto(14) }}>l</Text>
    </>
  );
}

describe('dos proveedores a la vez', () => {
  it('hermanos con tamaños distintos: cada uno pinta con SU escala (no gana el último), también al repintar uno solo', () => {
    render(
      <>
        <ProveedorTema inicial={{ tema: 'CLARO', acento: 'VERDE', tamano: 'NORMAL' }}><Sonda id="a" /></ProveedorTema>
        <ProveedorTema inicial={{ tema: 'CLARO', acento: 'VERDE', tamano: 'MUY_GRANDE' }}><Sonda id="b" /></ProveedorTema>
      </>,
    );
    fireEvent.press(screen.getByTestId('a-repintar'));
    expect(visible('a-body')).toBeCloseTo(17, 1);
    expect(visible('b-body')).toBeCloseTo(17 * 1.35, 1);
    expect(visible('a-hero')).toBeCloseTo(34, 1);
    expect(visible('b-hero')).toBeCloseTo(34 * 1.35, 1);
    expect(visible('a-literal')).toBeCloseTo(14, 1);
    expect(visible('b-literal')).toBeCloseTo(14 * 1.35, 1);
  });
  it('anidados: manda el proveedor más cercano', () => {
    render(
      <ProveedorTema inicial={{ tema: 'CLARO', acento: 'VERDE', tamano: 'GRANDE' }}>
        <Sonda id="fuera" />
        <ProveedorTema inicial={{ tema: 'OSCURO', acento: 'AZUL', tamano: 'NORMAL' }}><Sonda id="dentro" /></ProveedorTema>
      </ProveedorTema>,
    );
    expect(visible('fuera-body')).toBeCloseTo(17 * 1.15, 1);
    expect(visible('dentro-body')).toBeCloseTo(17, 1);
  });
  it('sin proveedor: la escala de factor 1 (tamaños DS-02)', () => {
    render(<Sonda id="s" />);
    expect((screen.getByTestId('s-body').props.style as { fontSize: number }).fontSize).toBe(17);
  });
});

let api: ReturnType<typeof useApariencia>;
function Mando() {
  api = useApariencia();
  return null;
}

describe('cambios sucesivos', () => {
  it('Grande → Muy grande → Normal → Como el iPhone → Grande: cada cambio se ve y la escala es la memorizada del factor', () => {
    render(<ProveedorTema inicial={{ tema: 'CLARO', acento: 'VERDE', tamano: 'GRANDE' }}><Mando /><Sonda id="c" /></ProveedorTema>);
    const pasos: [Parameters<typeof api.cambiar>[0]['tamano'], number][] = [['MUY_GRANDE', 1.35], ['NORMAL', 1], ['IPHONE', FS], ['GRANDE', 1.15]];
    expect(visible('c-body')).toBeCloseTo(17 * 1.15, 1);
    for (const [tamano, f] of pasos) {
      act(() => api.cambiar({ tamano }));
      expect(visible('c-body')).toBeCloseTo(17 * f, 1);
      expect(visible('c-literal')).toBeCloseTo(14 * f, 1);
    }
  });
});

let pintadas = 0;
const Memo = React.memo(function Memo() {
  pintadas++;
  const { tipo } = useEscala();
  return <Text testID="m" style={tipo.body}>m</Text>;
});

describe('consumidor memoizado', () => {
  it('repinta al cambiar el tamaño y no al cambiar el acento (la escala conserva su identidad por factor)', () => {
    pintadas = 0;
    render(<ProveedorTema inicial={{ tema: 'CLARO', acento: 'VERDE', tamano: 'NORMAL' }}><Mando /><Memo /></ProveedorTema>);
    const inicio = pintadas;
    act(() => api.cambiar({ acento: 'AZUL' }));
    act(() => api.cambiar({ tema: 'OSCURO' }));
    expect(pintadas).toBe(inicio);
    act(() => api.cambiar({ tamano: 'MUY_GRANDE' }));
    expect(pintadas).toBe(inicio + 1);
    expect(visible('m')).toBeCloseTo(17 * 1.35, 1);
  });
});

describe('estilos literales y congelados', () => {
  it('escalarTexto pertenece a la escala de su factor', () => {
    expect(escalaDe(1).escalarTexto(14)).toBe(14);
    expect(escalaDe(1.35).escalarTexto(14)).toBeCloseTo(18.9, 2);
    expect(escalaDe(1.15).escalarTexto(10)).toBeCloseTo(11.5, 2);
  });
  it('cada escala y cada estilo están congelados; cambiar de factor no toca la escala anterior', () => {
    const uno = escalaDe(1);
    const copia = JSON.stringify(uno);
    escalaDe(1.35);
    escalaDe(1.15);
    expect(JSON.stringify(escalaDe(1))).toBe(copia);
    expect(escalaDe(1)).toBe(uno);
    for (const e of [escalaDe(1), escalaDe(1.15), escalaDe(1.35)]) {
      expect(Object.isFrozen(e)).toBe(true);
      for (const v of [...Object.values(e.tipo), ...Object.values(e.importe)]) expect(Object.isFrozen(v)).toBe(true);
    }
  });
  it('tamanoBase da el DS-02 sin factor', () => {
    expect(tokens.tamanoBase('body')).toBe(17);
    expect(tokens.tamanoBase('subheadline')).toBe(15);
  });
});

// ------------------------------------------------------------------ guardia
declare const __dirname: string;
type Entrada = { name: string; isDirectory(): boolean };
// eslint-disable-next-line @typescript-eslint/no-require-imports
const fs: { readdirSync(d: string, o: { withFileTypes: true }): Entrada[]; readFileSync(f: string, e: 'utf8'): string } = require('fs');
// eslint-disable-next-line @typescript-eslint/no-require-imports
const path: { join(...p: string[]): string; resolve(...p: string[]): string; relative(a: string, b: string): string; sep: string } = require('path');
const MOBILE = path.resolve(__dirname, '..');
const PROHIBIDOS = ['tipo', 'importe', 'escalaDe'];
function fuentes(d: string): string[] {
  let r: string[] = [];
  for (const e of fs.readdirSync(d, { withFileTypes: true })) {
    const p = path.join(d, e.name);
    if (e.isDirectory()) r = r.concat(fuentes(p));
    else if (/\.(ts|tsx)$/.test(e.name)) r.push(p);
  }
  return r;
}

describe('guardia: tipo/importe no se importan como valor fuera de theme/', () => {
  it('ningún fichero de src/ (fuera de src/theme/) ni App.tsx importa tipo, importe ni escalaDe de theme/tokens', () => {
    const lista = fuentes(path.join(MOBILE, 'src')).concat([path.join(MOBILE, 'App.tsx')])
      .filter((p) => !p.startsWith(path.join(MOBILE, 'src', 'theme') + path.sep));
    expect(lista.length).toBeGreaterThan(80);
    const infractores: string[] = [];
    const reImport = /import\s+(type\s+)?\{([^}]*)\}\s+from\s+'([^']*)'/g;
    for (const f of lista) {
      const t = fs.readFileSync(f, 'utf8');
      for (const m of t.matchAll(reImport)) {
        if (m[1] || !/(^|\/)tokens$/.test(m[3])) continue;
        for (const el of m[2].split(',').map((x: string) => x.trim()).filter(Boolean)) {
          if (el.startsWith('type ')) continue;
          const original = el.split(/\s+as\s+/)[0].trim();
          if (PROHIBIDOS.includes(original)) infractores.push(`${path.relative(MOBILE, f)}: ${el}`);
        }
      }
      if (/require\([^)]*theme\/tokens['"]\)/.test(t)) infractores.push(`${path.relative(MOBILE, f)}: require de tokens`);
    }
    expect(infractores).toEqual([]);
  });
  it('tokens ya no exporta una escala global ni su selector', () => {
    const exportados = Object.keys(tokens);
    for (const x of ['tipo', 'importe', 'aplicarFactorTexto', 'escalarTexto']) expect(exportados).not.toContain(x);
  });
});

// Un toque real (no solo act sobre la API): la pantalla repinta con el tamaño nuevo.
function ConBoton() {
  const { cambiar } = useApariencia();
  return <Pressable testID="grande" onPress={() => cambiar({ tamano: 'GRANDE' })} />;
}
it('un toque en el selector cambia la escala de los consumidores', () => {
  render(<ProveedorTema inicial={{ tema: 'CLARO', acento: 'VERDE', tamano: 'NORMAL' }}><ConBoton /><Sonda id="t" /></ProveedorTema>);
  fireEvent.press(screen.getByTestId('grande'));
  expect(visible('t-body')).toBeCloseTo(17 * 1.15, 1);
});
