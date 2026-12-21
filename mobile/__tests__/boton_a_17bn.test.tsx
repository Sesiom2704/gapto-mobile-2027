// ============================================================
// GAPTO MOBILE 2027
// Fichero: boton_a_17bn.test.tsx
// Ruta: mobile/__tests__/boton_a_17bn.test.tsx
// Descripción: «Botón de opción A» (decisiones 17bn y 17bo; lámina INV v0.12, E2). Por propiedad, en claro y oscuro:
//   - `OpcionBotonA`: rectángulo de esquinas suaves (radio.s, no píldora), fondo claro (accentSurface) y borde de acento 1,5 con «✓ » en el seleccionado;
//     borde fino `borderStandard` y fondo de superficie en el no seleccionado; rol/estado/callback como `Chip` (checkbox) y como `Segmentado` (radio) en el grupo.
//   - `OpcionesBotonA`: API de `Segmentado` (testID `${base}-${valor}`, radiogroup, sin preselección con `null`), las opciones pasan a la fila siguiente (`flexWrap`).
//   - Etiqueta «parcial»: solo color, sin fondo ni borde (`EtiquetaEstado` y `EstadoDato`).
//   - Alcance por fuente: las pantallas de formulario usan el componente; filtros, chips de periodo y pestañas NO.
// Versión: 0.1.0 (F06 1221 BOTON-A · decisiones 17bn y 17bo)
// ============================================================

import { fireEvent, render, screen } from '@testing-library/react-native';
import React from 'react';
import { StyleSheet } from 'react-native';
import { SafeAreaProvider } from 'react-native-safe-area-context';

import { EstadoDato } from '../src/components/Basicos';
import { OpcionBotonA, OpcionesBotonA } from '../src/components/OpcionesBotonA';
import { EtiquetaEstado } from '../src/components/Pat';
import { ProveedorTema } from '../src/theme/tema';
import { coloresDe, Esquema, radio } from '../src/theme/tokens';

declare const __dirname: string;
const ESQUEMAS: Esquema[] = ['light', 'dark'];
const METRICAS = { frame: { x: 0, y: 0, width: 393, height: 852 }, insets: { top: 59, left: 0, right: 0, bottom: 34 } };

function pintar(e: Esquema, nodo: React.ReactElement) {
  return render(
    <SafeAreaProvider initialMetrics={METRICAS}>
      <ProveedorTema forzar={e} inicial={{ tema: e === 'dark' ? 'OSCURO' : 'CLARO', acento: 'VERDE', tamano: 'NORMAL' }}>{nodo}</ProveedorTema>
    </SafeAreaProvider>,
  );
}
const estilo = (id: string) => StyleSheet.flatten(screen.getByTestId(id).props.style);
const colores = (e: Esquema) => coloresDe(e, 'VERDE');
const fs: { readFileSync(p: string, e: string): string } = require('fs');
const path: { join(...p: string[]): string } = require('path');
const fuente = (rel: string) => fs.readFileSync(path.join(__dirname, '..', 'src', rel), 'utf8');

describe('OpcionBotonA (opción suelta)', () => {
  for (const e of ESQUEMAS) {
    it(`${e}: seleccionado = esquinas suaves, fondo claro, borde de acento 1,5 y «✓ »`, () => {
      const c = colores(e);
      pintar(e, <OpcionBotonA testID="o" etiqueta="Luz" seleccionado onPress={() => undefined} />);
      expect(estilo('o')).toMatchObject({ borderColor: c.accent, borderWidth: 1.5, backgroundColor: c.accentSurface, borderRadius: radio.s });
      expect(estilo('o').borderRadius).toBeLessThan(radio.pill);
      expect(screen.getByText('✓ Luz')).toBeTruthy();
      expect(screen.getByTestId('o').props.accessibilityLabel).toBe('Luz');
    });
    it(`${e}: no seleccionado = borde fino, superficie y sin «✓»`, () => {
      const c = colores(e);
      pintar(e, <OpcionBotonA testID="o" etiqueta="Luz" seleccionado={false} onPress={() => undefined} />);
      expect(estilo('o')).toMatchObject({ borderColor: c.borderStandard, borderWidth: 1, backgroundColor: c.surfacePrimary });
      expect(screen.queryByText('✓', { exact: false })).toBeNull();
    });
  }
  it('rol checkbox por defecto, estado y callback; deshabilitado no llama', () => {
    const f = jest.fn();
    pintar('light', (<><OpcionBotonA testID="a" etiqueta="A" seleccionado onPress={f} /><OpcionBotonA testID="b" etiqueta="B" seleccionado={false} deshabilitado onPress={f} /></>));
    expect(screen.getByTestId('a').props.accessibilityRole).toBe('checkbox');
    expect(screen.getByTestId('a').props.accessibilityState).toMatchObject({ checked: true, disabled: false });
    fireEvent.press(screen.getByTestId('a'));
    expect(f).toHaveBeenCalledTimes(1);
    expect(screen.getByTestId('b').props.accessibilityState).toMatchObject({ disabled: true });
    fireEvent.press(screen.getByTestId('b'));
    expect(f).toHaveBeenCalledTimes(1);
  });
});

describe('OpcionesBotonA (grupo)', () => {
  it('testID por opción, radiogroup/radio, sin preselección con null y onCambiar con el valor', () => {
    const f = jest.fn();
    pintar('light', <OpcionesBotonA<boolean> testIDBase="g" etiquetaGrupo="¿Presupuesto?" opciones={[{ valor: true, etiqueta: 'Sí' }, { valor: false, etiqueta: 'No' }]} valor={null} onCambiar={f} />);
    expect(screen.getByLabelText('¿Presupuesto?').props.accessibilityRole).toBe('radiogroup');
    for (const id of ['g-true', 'g-false']) {
      expect(screen.getByTestId(id).props.accessibilityRole).toBe('radio');
      expect(screen.getByTestId(id).props.accessibilityState).toMatchObject({ selected: false, checked: false });
    }
    expect(screen.queryByText('✓', { exact: false })).toBeNull();
    fireEvent.press(screen.getByTestId('g-false'));
    expect(f).toHaveBeenCalledWith(false);
  });
  it('el elegido lleva «✓ », borde de acento y selected; el otro no', () => {
    const c = colores('light');
    pintar('light', <OpcionesBotonA<string> testIDBase="t" etiquetaGrupo="Tipo" opciones={[{ valor: 'GASTO', etiqueta: 'Gasto' }, { valor: 'INGRESO', etiqueta: 'Ingreso' }]} valor="INGRESO" onCambiar={() => undefined} />);
    expect(screen.getByText('✓ Ingreso')).toBeTruthy();
    expect(estilo('t-INGRESO').borderColor).toBe(c.accent);
    expect(estilo('t-GASTO').borderColor).toBe(c.borderStandard);
    expect(screen.getByTestId('t-INGRESO').props.accessibilityState).toMatchObject({ selected: true, checked: true });
  });
  it('las opciones que no caben pasan a la fila siguiente (flexWrap) y con 7 opciones sigue siendo un grupo', () => {
    pintar('light', <OpcionesBotonA<string> testIDBase="d" etiquetaGrupo="Decimales" opciones={['0', '1', '2', '3', '4', '5', '6'].map((v) => ({ valor: v, etiqueta: v }))} valor="2" onCambiar={() => undefined} />);
    const g = StyleSheet.flatten(screen.getByLabelText('Decimales').props.style);
    expect(g.flexWrap).toBe('wrap');
    expect(g.flexDirection).toBe('row');
    expect(screen.getAllByRole('radio')).toHaveLength(7);
  });
});

describe('Etiqueta «parcial»: solo color, sin borde ni fondo', () => {
  for (const e of ESQUEMAS) {
    it(`${e}: EtiquetaEstado`, () => {
      const c = colores(e);
      pintar(e, <EtiquetaEstado testID="et" cifra={{ texto: '1,00 €', etiqueta: 'parcial' } as never} />);
      const st = estilo('et');
      expect(st.backgroundColor).toBeUndefined();
      expect(st.borderWidth ?? 0).toBe(0);
      const t = StyleSheet.flatten(screen.getByText('parcial').props.style);
      expect(t.color).toBe(c.warningText);
    });
    it(`${e}: EstadoDato PARCIAL`, () => {
      const c = colores(e);
      pintar(e, <EstadoDato testID="ed" estado="PARCIAL" />);
      const txt = screen.getByText('Parcial');
      // Todos los ancestros hasta el contenedor `ed`: ninguno con fondo ni borde.
      let n = txt.parent;
      let vistos = 0;
      while (n && n.props?.testID !== 'ed') {
        const st = StyleSheet.flatten(n.props?.style) ?? {};
        expect(st.backgroundColor).toBeUndefined();
        expect(st.borderWidth ?? 0).toBe(0);
        vistos += 1;
        n = n.parent;
      }
      expect(vistos).toBeGreaterThan(0);
      expect(StyleSheet.flatten(txt.props.style).color).toBe(c.warningText);
    });
  }
});

describe('Alcance por fuente (17bn §2–3)', () => {
  const FORMULARIOS = [
    'screens/RegistroGastoScreen.tsx', 'screens/NuevaCuentaScreen.tsx', 'screens/NuevaCategoriaScreen.tsx', 'screens/PlantillasAjustesScreen.tsx',
    'screens/PreferenciasAjustesScreen.tsx', 'screens/PrevisionRegistroScreen.tsx', 'screens/RentasScreens.tsx', 'screens/ContratoAltaScreen.tsx',
    'screens/PropiedadAltaScreen.tsx', 'screens/TercerosAjustesScreen.tsx', 'screens/TransferenciaScreen.tsx', 'screens/SaldarScreen.tsx',
    'components/GuardarPlantilla.tsx', 'components/GuardarPreferencia.tsx', 'components/HojaEditarCategoria.tsx', 'components/NuevaMagnitud.tsx', 'components/CampoFecha.tsx',
  ];
  for (const f of FORMULARIOS) it(`${f} usa el botón A`, () => expect(fuente(f)).toMatch(/OpcionesBotonA|OpcionBotonA/));
  const SELECTORES: [string, string][] = [
    ['screens/RegistroGastoScreen.tsx', 'presupuestable'], ['screens/NuevaCuentaScreen.tsx', 'cuenta-reparto'], ['screens/PlantillasAjustesScreen.tsx', 'ajplt-tipo'],
    ['screens/PlantillasAjustesScreen.tsx', 'ajplt-inicio'], ['screens/NuevaCategoriaScreen.tsx', 'alta-ambito'], ['screens/NuevaCategoriaScreen.tsx', 'alta-presupuesto'],
    ['screens/PreferenciasAjustesScreen.tsx', 'ajpref-ambito'], ['screens/PreferenciasAjustesScreen.tsx', 'ajpref-tipo'], ['components/GuardarPreferencia.tsx', 'pref-ambito'],
    ['components/GuardarPlantilla.tsx', 'plantilla-inicio'], ['components/NuevaMagnitud.tsx', 'nuevamag-obligatoria'], ['components/NuevaMagnitud.tsx', 'nuevamag-decimales'],
    ['components/HojaEditarCategoria.tsx', 'editar-ambito'], ['components/HojasCategoria.tsx', 'ambito-nuevo'], ['components/HojasMagnitud.tsx', 'anadir-obligatoria'],
    ['screens/PrevisionRegistroScreen.tsx', 'prevision-presupuestable'], ['screens/RentasScreens.tsx', 'renta-a10-dia'],
  ];
  for (const [f, id] of SELECTORES) it(`${f}: el selector «${id}» es OpcionesBotonA`, () => expect(fuente(f)).toMatch(new RegExp(`<OpcionesBotonA(<[^>]*>)?\\s+testIDBase="${id}"`)));
  const NO_BOTON_A = [
    'components/BuscadorPeriodo.tsx', 'components/FichaPestanas.tsx', 'components/Pat.tsx', 'screens/ActividadScreen.tsx', 'screens/CategoriasAjustesScreen.tsx',
    'screens/ClasificacionesAjustesScreen.tsx', 'screens/CuentasPatScreens.tsx', 'screens/DeudasScreens.tsx', 'screens/PatrimonioScreens.tsx', 'screens/TeDebenScreens.tsx',
  ];
  for (const f of NO_BOTON_A) it(`${f} (filtro, periodo o pestañas) NO usa el botón A`, () => expect(fuente(f)).not.toMatch(/OpcionesBotonA|OpcionBotonA/));
  it('TercerosAjustesScreen: el filtro de la lista sigue en Segmentado', () => expect(fuente('screens/TercerosAjustesScreen.tsx')).toMatch(/<Segmentado<Filtro>/));
});
