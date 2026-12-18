// ============================================================
// GAPTO MOBILE 2027
// Fichero: apariencia.test.tsx
// Ruta: mobile/__tests__/apariencia.test.tsx
// Descripción: Ajustes › Apariencia (lámina SET-APA v0.2): (1) contraste WCAG de cada acento en los dos temas sobre las
//   cuatro superficies (mínimo 4,5:1; los valores se imprimen para el handoff y la consulta F09, sin decidir aquí si son
//   aceptables); (2) persistencia en el dispositivo (lectura tolerante, valores fuera del catálogo, fallo de escritura);
//   (3) aplicación del tema, del acento (solo accent/accentText/accentSurface/onAccent; los estados semánticos no cambian)
//   y del tamaño de texto (factor efectivo con y sin fontScale del sistema); (4) selector: A1 navegable, A2 con los valores
//   actuales, A3–A5 aplican al tocar y guardan; (5) los botones no crecen (una línea, se reducen si no caben).
// Versión: 0.1.0 (F06 T6 · Apariencia, rama t6-apariencia; sin integrar)
// Versión: 0.2.0 (ADENDA_13 C; AJ-SET-APA-04): la sonda lee la escala con useEscala() (ya no hay `tipo` global ni aplicarFactorTexto).
// ============================================================

import AsyncStorage from '@react-native-async-storage/async-storage';
import { act, fireEvent, render, screen, waitFor } from '@testing-library/react-native';
import React from 'react';
import { Dimensions, Text } from 'react-native';
import { SafeAreaProvider } from 'react-native-safe-area-context';

import { BotonPrimario, ESCALA_MINIMA_BOTON } from '../src/components/Basicos';
import { AjustesScreen } from '../src/screens/MasScreen';
import { AparienciaOpcionScreen, AparienciaScreen, TEXTO_GUARDADO_LOCAL } from '../src/screens/AparienciaScreen';
import { APARIENCIA_INICIAL, cargarApariencia, CLAVE_APARIENCIA, guardarApariencia, normalizar } from '../src/state/apariencia';
import { contraste } from '../src/theme/contraste';
import { ProveedorTema, useApariencia, useEscala, useTema } from '../src/theme/tema';
import { ACENTOS, colores, coloresDe, factorEfectivo, PALETA_ACENTOS } from '../src/theme/tokens';

const METRICAS = { frame: { x: 0, y: 0, width: 393, height: 852 }, insets: { top: 59, left: 0, right: 0, bottom: 34 } };
const SA = ({ children }: { children: React.ReactNode }) => <SafeAreaProvider initialMetrics={METRICAS}>{children}</SafeAreaProvider>;

afterEach(async () => {
  await AsyncStorage.clear();
  jest.restoreAllMocks();
});

// ------------------------------------------------------------------ (1) contraste
describe('contraste de los acentos (SET-APA B; PENDIENTE DE DICTAMEN F09)', () => {
  const filas: string[] = [];
  afterAll(() => {
    // Tabla para el handoff y la consulta F09 (valores medidos; no se decide aquí si son aceptables).
    // eslint-disable-next-line no-console
    console.log(['acento | claro onAccent/accent | claro accentText mín. 4 sup. | oscuro onAccent/accent | oscuro accent mín. 4 sup.', ...filas].join('\n'));
  });
  for (const a of ACENTOS) {
    it(`${a}: ≥ 4,5:1 en los dos temas`, () => {
      const L = coloresDe('light', a);
      const D = coloresDe('dark', a);
      const supL = [L.background, L.surfacePrimary, L.surfaceSecondary, L.accentSurface];
      const supD = [D.background, D.surfacePrimary, D.surfaceSecondary, D.accentSurface];
      const v = [contraste(L.onAccent, L.accent), Math.min(...supL.map((x) => contraste(L.accentText, x))),
        contraste(D.onAccent, D.accent), Math.min(...supD.map((x) => contraste(D.accent, x)))];
      filas.push(`${a} | ${v.map((x) => x.toFixed(2)).join(' | ')}`);
      for (const x of v) expect(x).toBeGreaterThanOrEqual(4.5);
    });
  }
  it('verde = valores de la lámina (claro sin cambio; oscuro suavizado #71C095)', () => {
    expect(PALETA_ACENTOS.VERDE.light).toEqual({ accent: '#1E6D48', accentText: '#13432C', accentSurface: '#F0F5F1', onAccent: '#FFFFFF' });
    expect(colores.dark.accent).toBe('#71C095');
    expect(colores.dark.accentText).toBe('#71C095');
  });
});

// ------------------------------------------------------------------ (2) persistencia
describe('persistencia en el dispositivo', () => {
  it('sin nada guardado: Sistema, Verde y Como el iPhone', async () => {
    expect(await cargarApariencia()).toEqual({ tema: 'SISTEMA', acento: 'VERDE', tamano: 'IPHONE' });
  });
  it('guarda y vuelve a leer', async () => {
    expect(await guardarApariencia({ tema: 'OSCURO', acento: 'INDIGO', tamano: 'MUY_GRANDE' })).toBe(true);
    expect(await cargarApariencia()).toEqual({ tema: 'OSCURO', acento: 'INDIGO', tamano: 'MUY_GRANDE' });
  });
  it('JSON ilegible o valores fuera del catálogo: vuelve a lo inicial, campo a campo', async () => {
    await AsyncStorage.setItem(CLAVE_APARIENCIA, '{no es json');
    expect(await cargarApariencia()).toEqual(APARIENCIA_INICIAL);
    expect(normalizar({ tema: 'OSCURO', acento: 'ROJO', tamano: 'ENORME' })).toEqual({ tema: 'OSCURO', acento: 'VERDE', tamano: 'IPHONE' });
  });
  it('fallo de lectura o de escritura: no rompe', async () => {
    jest.spyOn(AsyncStorage, 'getItem').mockRejectedValueOnce(new Error('x'));
    expect(await cargarApariencia()).toEqual(APARIENCIA_INICIAL);
    jest.spyOn(AsyncStorage, 'setItem').mockRejectedValueOnce(new Error('x'));
    expect(await guardarApariencia({ tema: 'CLARO', acento: 'TEAL', tamano: 'GRANDE' })).toBe(false);
  });
});

// ------------------------------------------------------------------ (3) aplicación
function Sonda() {
  const { c, esquema, factorTexto } = useTema();
  const { tipo } = useEscala();
  return <Text testID="sonda">{JSON.stringify({ accent: c.accent, onAccent: c.onAccent, positive: c.positive, info: c.info, critical: c.critical, warning: c.warning, esquema, factorTexto, body: tipo.body.fontSize })}</Text>;
}
const leer = () => JSON.parse(String(screen.getByTestId('sonda').props.children));

describe('aplicación del tema, el acento y el tamaño', () => {
  it('Oscuro + Azul + Grande: acento azul oscuro, estados semánticos intactos y texto ×1,15', () => {
    render(<ProveedorTema inicial={{ tema: 'OSCURO', acento: 'AZUL', tamano: 'GRANDE' }}><Sonda /></ProveedorTema>);
    const x = leer();
    expect(x.esquema).toBe('dark');
    expect(x.accent).toBe('#7DB0EA');
    expect([x.positive, x.info, x.critical, x.warning]).toEqual([colores.dark.positive, colores.dark.info, colores.dark.critical, colores.dark.warning]);
    // En Jest, fontScale del sistema = Dimensions.get('window').fontScale: el tamaño visible (base × factor × fontScale) es 17 × 1,15.
    const fs = Dimensions.get('window').fontScale;
    expect(x.factorTexto).toBeCloseTo(1.15 / fs, 5);
    expect(x.body * fs).toBeCloseTo(17 * 1.15, 1);
  });
  it('Claro + Índigo + Como el iPhone: tamaños base (manda el sistema)', () => {
    render(<ProveedorTema inicial={{ tema: 'CLARO', acento: 'INDIGO', tamano: 'IPHONE' }}><Sonda /></ProveedorTema>);
    const x = leer();
    expect(x.esquema).toBe('light');
    expect(x.accent).toBe('#535592');
    expect(x.onAccent).toBe('#FFFFFF');
    expect(x.body).toBe(17);
  });
  it('factor efectivo: compensa la escala del sistema en las opciones fijas', () => {
    expect(factorEfectivo('IPHONE', 1.3)).toBe(1);
    expect(factorEfectivo('NORMAL', 1.3)).toBeCloseTo(1 / 1.3, 5);
    expect(factorEfectivo('MUY_GRANDE', 1)).toBeCloseTo(1.35, 5);
    expect(factorEfectivo('GRANDE', 0)).toBeCloseTo(1.15, 5);
  });
  it('Sistema sigue al esquema del sistema; `forzar` manda en las pruebas', () => {
    render(<ProveedorTema forzar="dark" inicial={{ tema: 'CLARO', acento: 'VERDE', tamano: 'IPHONE' }}><Sonda /></ProveedorTema>);
    expect(leer().esquema).toBe('dark');
  });
});

// ------------------------------------------------------------------ (4) selector
function Pila() {
  const [que, setQue] = React.useState<null | 'TEMA' | 'ACENTO' | 'TAMANO'>(null);
  const { apariencia } = useApariencia();
  return (
    <>
      <Text testID="estado">{JSON.stringify(apariencia)}</Text>
      {que ? <AparienciaOpcionScreen que={que} onAtras={() => setQue(null)} /> : <AparienciaScreen onAtras={() => undefined} onAbrir={setQue} />}
    </>
  );
}

describe('selector (A1–A9)', () => {
  it('A1: Ajustes › «Apariencia y personalización» es navegable si llega onApariencia', () => {
    const onApariencia = jest.fn();
    render(<SA><ProveedorTema forzar="light"><AjustesScreen onAtras={jest.fn()} onCategorias={jest.fn()} onPreferencias={jest.fn()} onApariencia={onApariencia} /></ProveedorTema></SA>);
    fireEvent.press(screen.getByTestId('ajustes-apariencia'));
    expect(onApariencia).toHaveBeenCalled();
    expect(screen.queryByTestId('ajustes-seccion-Apariencia y personalización')).toBeNull();
  });
  it('A1 sin onApariencia: sigue «No disponible»', () => {
    render(<SA><ProveedorTema forzar="light"><AjustesScreen onAtras={jest.fn()} onCategorias={jest.fn()} onPreferencias={jest.fn()} /></ProveedorTema></SA>);
    expect(screen.getByTestId('ajustes-seccion-Apariencia y personalización')).toBeTruthy();
  });
  it('A2 → A3/A4/A5: muestra los valores, aplica al tocar y guarda en el dispositivo', async () => {
    render(<SA><ProveedorTema forzar="light"><Pila /></ProveedorTema></SA>);
    await waitFor(() => expect(screen.getByTestId('apariencia-tema')).toBeTruthy());
    expect(screen.getByText(TEXTO_GUARDADO_LOCAL)).toBeTruthy();
    expect(screen.getByLabelText('Tema: Sistema')).toBeTruthy();
    expect(screen.getByLabelText('Acento: Verde')).toBeTruthy();
    expect(screen.getByLabelText('Tamaño de texto: Como el iPhone')).toBeTruthy();

    fireEvent.press(screen.getByTestId('apariencia-tema'));
    expect(screen.getByTestId('apariencia-tema-SISTEMA').props.accessibilityState.checked).toBe(true);
    expect(screen.getByText('Ahora: claro')).toBeTruthy();
    fireEvent.press(screen.getByTestId('apariencia-tema-OSCURO'));
    expect(screen.getByTestId('apariencia-tema-OSCURO').props.accessibilityState.checked).toBe(true);
    fireEvent.press(screen.getByTestId('apariencia-opcion-atras'));

    fireEvent.press(screen.getByTestId('apariencia-acento'));
    expect(screen.getByTestId('apariencia-vista-previa')).toBeTruthy();
    for (const a of ACENTOS) expect(screen.getByTestId(`apariencia-acento-${a}`)).toBeTruthy();
    fireEvent.press(screen.getByTestId('apariencia-acento-AZUL'));
    expect(screen.getByTestId('apariencia-acento-AZUL').props.accessibilityState.checked).toBe(true);
    fireEvent.press(screen.getByTestId('apariencia-opcion-atras'));

    fireEvent.press(screen.getByTestId('apariencia-tamano'));
    fireEvent.press(screen.getByTestId('apariencia-tamano-MUY_GRANDE'));
    expect(screen.getByTestId('apariencia-vista-previa-tamano').props.children).toBe('Muy grande');
    fireEvent.press(screen.getByTestId('apariencia-opcion-atras'));

    expect(screen.getByLabelText('Tema: Oscuro')).toBeTruthy();
    expect(screen.getByLabelText('Acento: Azul')).toBeTruthy();
    expect(screen.getByLabelText('Tamaño de texto: Muy grande')).toBeTruthy();
    await waitFor(async () => expect(JSON.parse(String(await AsyncStorage.getItem(CLAVE_APARIENCIA)))).toEqual({ tema: 'OSCURO', acento: 'AZUL', tamano: 'MUY_GRANDE' }));
  });
  it('al arrancar, el proveedor lee lo guardado', async () => {
    await AsyncStorage.setItem(CLAVE_APARIENCIA, JSON.stringify({ tema: 'CLARO', acento: 'TEAL', tamano: 'GRANDE' }));
    render(<SA><ProveedorTema><Pila /></ProveedorTema></SA>);
    await waitFor(() => expect(JSON.parse(String(screen.getByTestId('estado').props.children))).toEqual({ tema: 'CLARO', acento: 'TEAL', tamano: 'GRANDE' }));
    await act(async () => undefined);
  });
});

// ------------------------------------------------------------------ (5) botones
describe('texto grande: los botones no crecen', () => {
  it('BotonPrimario con Muy grande: una línea y se reduce si no cabe', () => {
    render(<ProveedorTema forzar="light" inicial={{ tema: 'CLARO', acento: 'VERDE', tamano: 'MUY_GRANDE' }}><BotonPrimario testID="b" titulo="Registrar este gasto ahora" onPress={jest.fn()} /></ProveedorTema>);
    const t = screen.getByText('Registrar este gasto ahora');
    expect(t.props.numberOfLines).toBe(1);
    expect(t.props.adjustsFontSizeToFit).toBe(true);
    expect(t.props.minimumFontScale).toBe(ESCALA_MINIMA_BOTON);
  });
});
