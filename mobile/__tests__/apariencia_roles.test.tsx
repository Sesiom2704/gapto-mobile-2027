// ============================================================
// GAPTO MOBILE 2027
// Fichero: apariencia_roles.test.tsx
// Ruta: mobile/__tests__/apariencia_roles.test.tsx
// Descripción: AJ-SET-APA-02 y AJ-SET-APA-03 (ADENDA_10 Z3 y Z4).
//   Z3: los ocho pares tema/acento. `accentText` se mide DIRECTAMENTE (no a través de `accent`) sobre las cuatro superficies
//   efectivas; `onAccent` sobre `accent`; `accent` como borde o indicador no textual (≥ 3:1, WCAG 1.4.11) sobre las
//   superficies donde se pinta (chip seleccionado, círculo del ✓); anillo `onAccent` del aviso (V1 con anillo) frente al
//   relleno y frente a la píldora invertida. Tokens NO variables iguales a la base anterior a Apariencia (d12ea3b).
//   Estados: seleccionado (borde, relleno, texto, ✓ y `checked`) y deshabilitado (`disabled` y opacidad) en los 8 pares; el
//   estado nunca va solo por color.
//   Z4: guardia de que `info` NO tiene uso funcional en src (reservado hasta revisión nominal; Q3a) e inventario de usos de
//   `info`, `positive`, `positiveText` y del acento (se imprime para el handoff). No se crea un rol de texto `info`.
//   El contraste aislado NO certifica componentes (el gate nativo es #156).
// Versión: 0.1.0 (rama t6-apariencia; sin integrar)
// Versión: 0.1.1 (F06 1217r2 INTEG2): se revisa el uso nuevo de positiveText de HojaEditarCategoria (O-B5-08, sobre surfacePrimary) y se añade a la lista.
// ============================================================

import { render, screen } from '@testing-library/react-native';
import React from 'react';
import { StyleSheet } from 'react-native';

import { Chip } from '../src/components/Basicos';
import { contraste } from '../src/theme/contraste';
import { ProveedorTema } from '../src/theme/tema';
import { Acento, ACENTOS, Colores, coloresDe, Esquema } from '../src/theme/tokens';

declare const __dirname: string;
const fs: { readdirSync(d: string, o: { withFileTypes: true }): Array<{ name: string; isDirectory(): boolean }>; readFileSync(f: string, e: 'utf8'): string } = require('fs');
const path: { join(...p: string[]): string; relative(a: string, b: string): string } = require('path');

const ESQUEMAS: Esquema[] = ['light', 'dark'];
const PARES: Array<[Esquema, Acento]> = ESQUEMAS.flatMap((e) => ACENTOS.map((a) => [e, a] as [Esquema, Acento]));
const VARIABLES = ['accent', 'accentText', 'accentSurface', 'onAccent'] as const;
const superficies = (c: Colores) => ({ background: c.background, surfacePrimary: c.surfacePrimary, surfaceSecondary: c.surfaceSecondary, accentSurface: c.accentSurface });

// Base anterior a Apariencia: tokens.ts en d12ea3b (F06-M1 V1 con anillo), sin los cuatro tokens variables.
const BASE_ANTERIOR: Record<Esquema, Record<string, string>> = {
  light: {
    background: '#FAFAF8', surfacePrimary: '#FFFFFF', surfaceSecondary: '#F4F5F4', textPrimary: '#1A1A1A', textSecondary: '#363940',
    borderDefault: '#E3E6E2', borderStandard: '#848E9F', separator: '#F1F3F4', criticalText: '#8D1717', positiveText: '#12843C',
    warningText: '#552F02', positive: '#16A34A', warning: '#B16105', critical: '#CA2121', info: '#3B82F6', unknownSurface: '#F3F4F3',
    partialSurface: '#FDF3E6',
  },
  dark: {
    background: '#0F1412', surfacePrimary: '#1A1F1D', surfaceSecondary: '#232A27', textPrimary: '#F4F6F5', textSecondary: '#AAB3AF',
    borderDefault: '#33413B', borderStandard: '#60766B', separator: '#232A27', criticalText: '#F98C8C', positiveText: '#4ADE80',
    warningText: '#FBBF24', positive: '#4ADE80', warning: '#FBBF24', critical: '#F87171', info: '#60A5FA', unknownSurface: '#232A27',
    partialSurface: '#2E2618',
  },
};

describe('Z3 · ocho pares tema/acento (AJ-SET-APA-02)', () => {
  const filas: string[] = [];
  afterAll(() => {
    // eslint-disable-next-line no-console
    console.log(['par | onAccent/accent | accentText mín. 4 sup. | accent (indicador) mín. | anillo/accent | anillo/píldora', ...filas].join('\n'));
  });

  for (const [e, a] of PARES) {
    it(`${e} · ${a}: roles medidos directamente sobre las superficies efectivas`, () => {
      const c = coloresDe(e, a);
      const sup = Object.values(superficies(c));
      const sobreAcento = contraste(c.onAccent, c.accent);
      const texto = Math.min(...sup.map((x) => contraste(c.accentText, x)));
      // Indicador no textual: borde del chip seleccionado (sobre accentSurface y junto a surfacePrimary) y círculo del ✓.
      const indicador = Math.min(contraste(c.accent, c.accentSurface), contraste(c.accent, c.surfacePrimary), contraste(c.accent, c.background));
      const anilloRelleno = contraste(c.onAccent, c.accent);
      const anilloPildora = contraste(c.onAccent, c.textPrimary); // la píldora del aviso pinta textPrimary (colores invertidos)
      filas.push(`${e}·${a} | ${[sobreAcento, texto, indicador, anilloRelleno, anilloPildora].map((x) => x.toFixed(2)).join(' | ')}`);
      expect(sobreAcento).toBeGreaterThanOrEqual(4.5);
      expect(texto).toBeGreaterThanOrEqual(4.5);
      expect(indicador).toBeGreaterThanOrEqual(3);
      expect(anilloRelleno).toBeGreaterThanOrEqual(3);
      expect(anilloPildora).toBeGreaterThanOrEqual(3);
    });

    it(`${e} · ${a}: los tokens NO variables son los de la base anterior (d12ea3b)`, () => {
      const c = coloresDe(e, a) as unknown as Record<string, string>;
      const noVariables = Object.fromEntries(Object.entries(c).filter(([k]) => !(VARIABLES as readonly string[]).includes(k)));
      expect(noVariables).toEqual(BASE_ANTERIOR[e]);
    });

    it(`${e} · ${a}: chip seleccionado y deshabilitado (estado por forma, texto y accesibilidad, no solo color)`, () => {
      const c = coloresDe(e, a);
      render(
        <ProveedorTema forzar={e} inicial={{ tema: e === 'dark' ? 'OSCURO' : 'CLARO', acento: a, tamano: 'NORMAL' }}>
          <Chip testID="sel" etiqueta="Luz" seleccionado onPress={() => undefined} />
          <Chip testID="off" etiqueta="Agua" seleccionado={false} deshabilitado onPress={() => undefined} />
        </ProveedorTema>,
      );
      const sel = screen.getByTestId('sel');
      const st = StyleSheet.flatten(sel.props.style);
      expect(st.borderColor).toBe(c.accent);
      expect(st.backgroundColor).toBe(c.accentSurface);
      expect(sel.props.accessibilityState).toMatchObject({ checked: true });
      expect(screen.getByText('✓ Luz', { exact: false })).toBeTruthy();
      const textoSel = StyleSheet.flatten(screen.getByText('Luz', { exact: false }).props.style);
      expect(textoSel.color).toBe(c.accentText);
      const off = screen.getByTestId('off');
      expect(off.props.accessibilityState).toMatchObject({ disabled: true, checked: false });
      expect(StyleSheet.flatten(off.props.style).opacity).toBe(0.5);
    });
  }
});

// ------------------------------------------------------------------ Z4
const RAIZ = path.join(__dirname, '..', 'src');
function ficheros(d: string): string[] {
  return fs.readdirSync(d, { withFileTypes: true }).flatMap((x) => {
    const p = path.join(d, x.name);
    return x.isDirectory() ? ficheros(p) : /\.(tsx?|jsx?)$/.test(x.name) ? [p] : [];
  });
}
const usos = (re: RegExp) =>
  ficheros(RAIZ).filter((f) => !f.endsWith(path.join('theme', 'tokens.ts'))).flatMap((f) =>
    fs.readFileSync(f, 'utf8').split('\n').map((l, i) => ({ f: path.relative(RAIZ, f), i: i + 1, l })).filter((x) => re.test(x.l)));

describe('Z4 · separación semántica (AJ-SET-APA-03)', () => {
  it('`info` no tiene uso funcional en src (reservado hasta revisión nominal; Q3a)', () => {
    // Cualquier lectura del token: c.info, colores.x.info, ['info'], o desestructurar `info` de los colores del tema.
    const re = /\b(c|colores\.(light|dark)|coloresDe\([^)]*\))\.info\b|\[\s*['"]info['"]\s*\]|\{[^}]*\binfo\b[^}]*\}\s*=\s*(c|useTema\(\)\.c|coloresDe)/;
    expect(usos(re)).toEqual([]);
  });

  it('no existe un rol de texto `infoText` (no se crea por analogía)', () => {
    expect(Object.keys(coloresDe('light'))).not.toContain('infoText');
    expect(Object.keys(coloresDe('dark'))).not.toContain('infoText');
  });

  it('inventario de usos reales: positive, positiveText y acento (se imprime para el handoff)', () => {
    const inv = ['positive', 'positiveText', 'accent', 'accentText', 'accentSurface', 'onAccent'].map((t) => {
      const u = usos(new RegExp(`\\bc\\.${t}\\b`));
      return `${t}: ${u.length} usos en ${new Set(u.map((x) => x.f)).size} ficheros${t.startsWith('positive') ? ' → ' + u.map((x) => `${x.f}:${x.i}`).join(', ') : ''}`;
    });
    // eslint-disable-next-line no-console
    console.log(['INVENTARIO Z4', ...inv].join('\n'));
    // positive (relleno) no se usa; positiveText solo en el resultado positivo de Inicio (signo/resultado, no acción).
    expect(usos(/\bc\.positive\b/)).toEqual([]);
    expect(usos(/\bc\.positiveText\b/).map((x) => x.f)).toEqual([path.join('components', 'HojaEditarCategoria.tsx'), path.join('screens', 'HomeScreen.tsx')]);
  });
});
