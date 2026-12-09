// ============================================================
// GAPTO MOBILE 2027
// Fichero: tokens.ts
// Ruta: mobile/src/theme/tokens.ts
// Descripción: Tokens del Design System F09 (DS-01 color, DS-02 tipografía, DS-03 geometría). Capa física -> semántica; los componentes consumen solo semántica (DS-RULE-12). HEX extraídos de la lámina DS-01 v1.0 y verificados por contraste en __tests__/dominio.test.ts antes de usarse (F09 §12.92.8). 'accentSurface' es DERIVADO (tinte del hero HOME-01), no figura en DS-01.
// v0.1.1: corrección editorial de la referencia al test de contraste (dominio.test.ts); sin cambio de valores.
// v0.2.0 (F06-M1 Tokens, V1 con anillo (F06-D003; dictamen PT-01..PT-12 del 2026-11-05)): cuatro tokens de rol de texto e icono por tema (`accentText`, `criticalText`, `positiveText`, `warningText`; 21 tokens por tema) y ajustes V1 de `textSecondary`, `borderDefault`, `borderStandard`, `accent`, `warning` y `critical` (claro) y de `textSecondary` y `borderStandard` (oscuro). `positiveText` claro solo sobre `background` y `surfacePrimary` (PT-04; control en __tests__/ds_rol_superficies.test.tsx).
// Versión: 0.2.0
// v0.3.0 (F06 T6 · Apariencia, lámina SET-APA v0.2 validada; decisión F06-00_Decisiones_Moises_2026-11-27_T6_8b_y_SET-APA_v1.0):
//   catálogo cerrado de acentos (verde por defecto, teal, azul, índigo) con sus valores claro y oscuro, verde oscuro
//   suavizado #71C095 (C3a; antes #34D399), `coloresDe(esquema, acento)` y escala de texto ajustable (`aplicarFactorTexto`,
//   `escalarTexto`; factores ×1,00 / ×1,15 / ×1,35). PENDIENTE DE DICTAMEN F09: el catálogo de acentos, las cuatro variantes
//   oscuras y los factores de tamaño son PROPUESTA de la lámina (C3a; DS-RULE-14/17/18; deuda #156) y requieren decisión F09,
//   revisión independiente y DS-01 v1.2 antes de integrarse. Rama t6-apariencia, sin integrar.
// Versión: 0.3.0
// v0.3.1 (fallo en el iPhone del 27-11 12:56, «You attempted to set the key `fontSize` … frozen»): la escala de texto ya NO
//   muta objetos: por cada factor se construye una escala nueva, congelada y memorizada (`escalaDe`); `tipo` e `importe`
//   son vistas de solo lectura (getters) sobre la escala vigente. React Native congela en desarrollo los estilos que recibe.
// Versión: 0.3.1
// v0.3.2 (ADENDA_10 Z5; comentarios de AJ-SET-APA-01): corrección de comentarios obsoletos que hablaban de reescribir
//   los estilos «en su sitio». Sin cambio de valores ni de API. La selección de escala sigue siendo GLOBAL de módulo
//   (`escalaActual`, `factorActual`): AJ-SET-APA-04 en STOP de la Adenda 10 (ver handoff).
// Versión: 0.3.2
// v0.4.0 (ADENDA_13 C; AJ-SET-APA-04, decisión de Moisés del 27-11 18:13 «Z1 a»): la escala de texto deja de ser una
//   selección GLOBAL de módulo. Se retiran `tipo`, `importe`, `aplicarFactorTexto`, `escalarTexto`, `escalaActual` y
//   `factorActual`. Cada escala (`escalaDe(factor)`) es inmutable, memorizada por factor y lleva su propio `escalarTexto`;
//   la entrega el proveedor de tema por contexto (`useEscala()` en tema.tsx), así que dos proveedores con factores
//   distintos no se pisan. `tamanoBase` da los tamaños DS-02 sin factor para las pocas medidas de módulo.
//   Guardia: __tests__/apariencia_escala.test.tsx impide importar `tipo`/`importe` como valor fuera de theme/.
// Versión: 0.4.0
// ============================================================

import { TextStyle } from 'react-native';

export type Esquema = 'light' | 'dark';

export interface Colores {
  background: string;
  surfacePrimary: string;
  surfaceSecondary: string;
  accentSurface: string;
  textPrimary: string;
  textSecondary: string;
  borderDefault: string;
  borderStandard: string;
  separator: string;
  accent: string;
  // Tokens de rol (F06-M1, F06-D003): texto e iconos con significado. Los rellenos semanticos
  // (accent, critical, positive, warning) solo rellenan, bordean o marcan; nunca son color de texto o icono (PT-01.4).
  accentText: string;
  criticalText: string;
  // positiveText claro solo sobre background y surfacePrimary (PT-04): ds_rol_superficies.test.tsx lo comprueba.
  positiveText: string;
  warningText: string;
  onAccent: string;
  positive: string;
  warning: string;
  critical: string;
  info: string;
  // Estado de conocimiento (DS-RULE-39): tratamiento neutro, no de error.
  unknownSurface: string;
  partialSurface: string;
}

export const colores: Record<Esquema, Colores> = {
  light: {
    background: '#FAFAF8',
    surfacePrimary: '#FFFFFF',
    surfaceSecondary: '#F4F5F4',
    accentSurface: '#F0F5F1',
    textPrimary: '#1A1A1A',
    textSecondary: '#363940',
    borderDefault: '#E3E6E2',
    borderStandard: '#848E9F',
    separator: '#F1F3F4',
    accent: '#1E6D48',
    onAccent: '#FFFFFF',
    accentText: '#13432C',
    criticalText: '#8D1717',
    positiveText: '#12843C',
    warningText: '#552F02',
    positive: '#16A34A',
    warning: '#B16105',
    critical: '#CA2121',
    info: '#3B82F6',
    unknownSurface: '#F3F4F3',
    partialSurface: '#FDF3E6',
  },
  dark: {
    background: '#0F1412',
    surfacePrimary: '#1A1F1D',
    surfaceSecondary: '#232A27',
    accentSurface: '#1C2B24',
    textPrimary: '#F4F6F5',
    textSecondary: '#AAB3AF',
    borderDefault: '#33413B',
    borderStandard: '#60766B',
    separator: '#232A27',
    // C3a (PENDIENTE DE DICTAMEN F09): verde oscuro suavizado; antes #34D399.
    accent: '#71C095',
    onAccent: '#0F1412',
    accentText: '#71C095',
    criticalText: '#F98C8C',
    positiveText: '#4ADE80',
    warningText: '#FBBF24',
    positive: '#4ADE80',
    warning: '#FBBF24',
    critical: '#F87171',
    info: '#60A5FA',
    unknownSurface: '#232A27',
    partialSurface: '#2E2618',
  },
};

// ------------------------------------------------------------------ Acentos (SET-APA v0.2; PENDIENTE DE DICTAMEN F09)
/** Catálogo cerrado de acentos (DS-RULE-14): solo cambian `accent`, `accentText`, `accentSurface` y `onAccent`.
 *  Los estados semánticos (positive, warning, critical, info) no cambian nunca con el acento (DS-RULE-02/18). */
export type Acento = 'VERDE' | 'TEAL' | 'AZUL' | 'INDIGO';
export const ACENTOS: readonly Acento[] = ['VERDE', 'TEAL', 'AZUL', 'INDIGO'];
export const ACENTO_POR_DEFECTO: Acento = 'VERDE';
export const NOMBRE_ACENTO: Record<Acento, string> = { VERDE: 'Verde', TEAL: 'Teal', AZUL: 'Azul', INDIGO: 'Índigo' };
type ParteAcento = Pick<Colores, 'accent' | 'accentText' | 'accentSurface' | 'onAccent'>;
export const PALETA_ACENTOS: Record<Acento, Record<Esquema, ParteAcento>> = {
  VERDE: {
    light: { accent: '#1E6D48', accentText: '#13432C', accentSurface: '#F0F5F1', onAccent: '#FFFFFF' },
    dark: { accent: '#71C095', accentText: '#71C095', accentSurface: '#1C2B24', onAccent: '#0F1412' },
  },
  TEAL: {
    light: { accent: '#006D6E', accentText: '#004343', accentSurface: '#EEF5F5', onAccent: '#FFFFFF' },
    dark: { accent: '#52C0C0', accentText: '#52C0C0', accentSurface: '#192B2B', onAccent: '#0F1412' },
  },
  AZUL: {
    light: { accent: '#305F92', accentText: '#1D3A5A', accentSurface: '#F0F4F8', onAccent: '#FFFFFF' },
    dark: { accent: '#7DB0EA', accentText: '#7DB0EA', accentSurface: '#1F2833', onAccent: '#0F1412' },
  },
  INDIGO: {
    light: { accent: '#535592', accentText: '#32345A', accentSurface: '#F2F3F8', onAccent: '#FFFFFF' },
    dark: { accent: '#A0A5EB', accentText: '#A0A5EB', accentSurface: '#252633', onAccent: '#0F1412' },
  },
};

/** Colores del tema con el acento elegido (el resto de tokens, idénticos). */
export function coloresDe(esquema: Esquema, acento: Acento = ACENTO_POR_DEFECTO): Colores {
  return { ...colores[esquema], ...PALETA_ACENTOS[acento][esquema] };
}

// DS-03: base 8 pt, 4 pt para microespaciado.
export const espacio = { xs: 4, s: 8, m: 12, l: 16, xl: 24, xxl: 32, xxxl: 48 } as const;

// DS-03: radios por jerarquía.
export const radio = { xs: 4, s: 8, m: 12, l: 16, xl: 20, xxl: 28, pill: 999 } as const;

// DS-04 / F09: objetivo táctil mínimo (44 pt, guía iOS).
export const TACTIL_MIN = 44;

// DS-02: escala tipográfica (tamaños base; Dynamic Type los escala). Desde v0.3.1 ningún estilo se reescribe: por cada
// factor se construye una escala nueva, congelada y memorizada (`escalaDe`); desde v0.4.0 la entrega el proveedor por contexto.
// TIPO_BASE e IMPORTE_BASE conservan los tamaños de DS-02.
const TIPO_BASE: Record<string, TextStyle> = {
  display: { fontSize: 34, fontWeight: '600' },
  titleLarge: { fontSize: 28, fontWeight: '700' },
  titleMedium: { fontSize: 22, fontWeight: '600' },
  titleSmall: { fontSize: 17, fontWeight: '600' },
  body: { fontSize: 17, fontWeight: '400' },
  bodyEmphasis: { fontSize: 17, fontWeight: '600' },
  callout: { fontSize: 16, fontWeight: '400' },
  subheadline: { fontSize: 15, fontWeight: '400' },
  footnote: { fontSize: 13, fontWeight: '400' },
  caption: { fontSize: 12, fontWeight: '400' },
};

// DS-02 §4: importes con cifras tabulares cuando mejoran la alineación.
const IMPORTE_BASE: Record<string, TextStyle> = {
  hero: { fontSize: 34, fontWeight: '600', fontVariant: ['tabular-nums'] },
  primary: { fontSize: 22, fontWeight: '600', fontVariant: ['tabular-nums'] },
  secondary: { fontSize: 17, fontWeight: '600', fontVariant: ['tabular-nums'] },
  compact: { fontSize: 15, fontWeight: '400', fontVariant: ['tabular-nums'] },
};

Object.values(TIPO_BASE).forEach((x) => Object.freeze(x));
Object.values(IMPORTE_BASE).forEach((x) => Object.freeze(x));
Object.freeze(TIPO_BASE);
Object.freeze(IMPORTE_BASE);

/** Escala de texto de un factor: inmutable y compartida por todos los consumidores de ese factor. */
export interface Escala {
  readonly factor: number;
  readonly tipo: Readonly<Record<string, TextStyle>>;
  readonly importe: Readonly<Record<string, TextStyle>>;
  /** Para los pocos `fontSize` literales fuera de la escala DS-02: el mismo factor que `tipo`. */
  readonly escalarTexto: (n: number) => number;
}

/** Estilo NUEVO (nunca se toca el base) con fontSize = base × factor, a dos decimales; congelado. */
const estiloEscalado = (b: TextStyle, f: number): TextStyle => Object.freeze({ ...b, fontSize: Math.round((b.fontSize as number) * f * 100) / 100 });
const escalar = (base: Record<string, TextStyle>, f: number) =>
  Object.freeze(Object.fromEntries(Object.entries(base).map(([k, v]) => [k, estiloEscalado(v, f)])));
const cacheEscalas = new Map<number, Escala>();

/** Escala inmutable y memorizada por factor (el tamaño no depende del tema). */
export function escalaDe(factor: number): Escala {
  const f = Number.isFinite(factor) && factor > 0 ? Math.round(factor * 10000) / 10000 : 1;
  let e = cacheEscalas.get(f);
  if (!e) {
    e = Object.freeze({
      factor: f,
      tipo: escalar(TIPO_BASE, f),
      importe: escalar(IMPORTE_BASE, f),
      escalarTexto: (n: number) => Math.round(n * f * 100) / 100,
    });
    cacheEscalas.set(f, e);
  }
  return e;
}

/** Tamaño base DS-02 (sin factor) de un estilo de `tipo`: solo para medidas de módulo que no dependen del tamaño elegido. */
export function tamanoBase(clave: keyof typeof TIPO_BASE): number {
  return TIPO_BASE[clave].fontSize as number;
}

/** Tamaño de texto (SET-APA A5; PENDIENTE DE DICTAMEN F09 los factores): «Como el iPhone» deja que Dynamic Type escale los
 *  tamaños base; las otras tres opciones fijan el tamaño en la app (base × factor), con independencia del ajuste del iPhone. */
export type TamanoTexto = 'IPHONE' | 'NORMAL' | 'GRANDE' | 'MUY_GRANDE';
export const TAMANOS_TEXTO: readonly TamanoTexto[] = ['IPHONE', 'NORMAL', 'GRANDE', 'MUY_GRANDE'];
export const NOMBRE_TAMANO: Record<TamanoTexto, string> = { IPHONE: 'Como el iPhone', NORMAL: 'Normal', GRANDE: 'Grande', MUY_GRANDE: 'Muy grande' };
export const FACTOR_TAMANO: Record<TamanoTexto, number> = { IPHONE: 1, NORMAL: 1, GRANDE: 1.15, MUY_GRANDE: 1.35 };

/** Factor que hay que aplicar a los tamaños base para que, tras la escala del sistema (`fontScale`), el texto mida
 *  base × FACTOR_TAMANO. Con «Como el iPhone», 1 (manda el sistema). */
export function factorEfectivo(tamano: TamanoTexto, fontScale: number): number {
  if (tamano === 'IPHONE') return 1;
  const fs = Number.isFinite(fontScale) && fontScale > 0 ? fontScale : 1;
  return FACTOR_TAMANO[tamano] / fs;
}

// DS-02 §10: serif SOLO para la marca, nunca para la interfaz financiera.
export const FUENTE_MARCA = 'Georgia';
