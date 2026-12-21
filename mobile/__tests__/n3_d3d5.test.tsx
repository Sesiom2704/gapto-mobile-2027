// ============================================================
// GAPTO MOBILE 2027
// Fichero: n3_d3d5.test.tsx
// Ruta: mobile/__tests__/n3_d3d5.test.tsx
// Descripción: N3 D3–D5 (CONTRATO_N3_D3_D5_v0.4 + v0.4-A (d3d0d3cf…2a5a, fcdba7cd…d61b), §7) en las piezas compartidas, por propiedad y no por
//   snapshot:
//   - D3 · `Hoja`: sin `onCerrar` no hay ✕, ni velo, ni escape (las hojas X); con `onCerrar`, el ✕, el velo y el escape
//     llaman UNA vez al mismo callback; etiqueta por defecto «Cerrar sin aplicar» y `etiquetaCerrar` veraz.
//   - D3 · `HojaBase` (vía `HojaMas`): el ✕, el velo (conserva `-velo`) y el escape llaman a `onCerrar`; vista modal;
//     sin «Cancelar».
//   - D3 · `HojaDescartarCambios`: el ✕, el velo y el escape equivalen a «Seguir editando», NUNCA a «Descartar».
//   - D5 = (b) · `Segmentado`: borde `borderStandard` en la no elegida SOLO con 2 opciones; con 3 y con 4 o más, como
//     en B (`transparent`).
//   - D5 · `Chip`: sin `variante`, idéntico a B (píldora, `accentSurface`, «✓ »); con `variante="segmento"`, sin «✓ »,
//     borde de acento 1.5 o `borderStandard` 1, y el mismo rol, estado y callback.
//   - D5 · `QuedaCubierta`: nulo inicial sin selección y la variante en los dos chips.
//   Los recorridos de pantalla (Abono en ENVIANDO, destructivas, cola D4 y wire) van en las suites de cada pantalla.
// Versión: 0.1.0 (F06 UXF N3 D3–D5, CONTRATO_N3_D3_D5_v0.4 (d3d0d3cf…2a5a) + ADENDA_CONTRATO_N3_v0.4-A (fcdba7cd…d61b); rama t6-n3-d3d5, sin integrar)
// Versión: 0.2.0 (F06 1221 BOTON-A · 17bn: ajuste mínimo por el botón A en formularios)
// ============================================================

import { fireEvent, render, screen } from '@testing-library/react-native';
import React from 'react';
import { StyleSheet, Text } from 'react-native';
import { SafeAreaProvider } from 'react-native-safe-area-context';

import { Chip, FilaChips, Segmentado } from '../src/components/Basicos';
import { HojaDescartarCambios } from '../src/components/CambiosSinGuardar';
import { Hoja } from '../src/components/HojasCategoria';
import { HojaMas, QuedaCubierta } from '../src/components/Prevision';
import { ProveedorTema } from '../src/theme/tema';
import { coloresDe, Esquema } from '../src/theme/tokens';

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

describe('D3 · Hoja', () => {
  it('sin onCerrar (hojas X): ni ✕, ni velo táctil, ni escape', () => {
    pintar('light', <Hoja titulo="T" testID="h"><Text>x</Text></Hoja>);
    expect(screen.queryByTestId('h-cerrar')).toBeNull();
    expect(screen.queryByTestId('h-fuera', { includeHiddenElements: true })).toBeNull();
    expect(screen.getByTestId('h').props.onAccessibilityEscape).toBeUndefined();
    expect(screen.getByTestId('h').props.accessibilityViewIsModal).toBe(true);
  });

  it('con onCerrar: ✕, velo y escape llaman UNA vez al mismo callback; etiqueta por defecto de W1′', () => {
    const cerrar = jest.fn();
    pintar('light', <Hoja titulo="T" testID="h" onCerrar={cerrar}><Text>x</Text></Hoja>);
    expect(screen.getByTestId('h-cerrar').props.accessibilityLabel).toBe('Cerrar sin aplicar');
    expect(screen.getByTestId('h-fuera', { includeHiddenElements: true }).props.accessibilityLabel).toBe('Cerrar sin aplicar');
    fireEvent.press(screen.getByTestId('h-cerrar'));
    expect(cerrar).toHaveBeenCalledTimes(1);
    fireEvent.press(screen.getByTestId('h-fuera', { includeHiddenElements: true }));
    expect(cerrar).toHaveBeenCalledTimes(2);
    screen.getByTestId('h').props.onAccessibilityEscape();
    expect(cerrar).toHaveBeenCalledTimes(3);
    expect(cerrar.mock.calls.every((a) => a.length === 0)).toBe(true);
  });

  it('etiquetaCerrar veraz («Cerrar» en lecturas y resultados ya aplicados)', () => {
    pintar('light', <Hoja titulo="T" testID="h" onCerrar={() => undefined} etiquetaCerrar="Cerrar"><Text>x</Text></Hoja>);
    expect(screen.getByTestId('h-cerrar').props.accessibilityLabel).toBe('Cerrar');
    expect(screen.getByTestId('h-fuera', { includeHiddenElements: true }).props.accessibilityLabel).toBe('Cerrar');
  });
});

describe('D3 · HojaBase (HojaMas)', () => {
  it('✕ nuevo, velo `-velo` conservado y escape con el mismo onCerrar; sin «Cancelar»; vista modal', () => {
    const cerrar = jest.fn();
    const reabrir = jest.fn();
    pintar('light', <HojaMas reabrir={{ disponible: true, motivo: null }} onReabrir={reabrir} onCerrar={cerrar} />);
    expect(screen.queryByTestId('mas-cancelar')).toBeNull();
    expect(screen.getByTestId('hoja-mas').props.accessibilityViewIsModal).toBe(true);
    fireEvent.press(screen.getByTestId('hoja-mas-cerrar'));
    fireEvent.press(screen.getByTestId('hoja-mas-velo', { includeHiddenElements: true }));
    screen.getByTestId('hoja-mas').props.onAccessibilityEscape();
    expect(cerrar).toHaveBeenCalledTimes(3);
    expect(reabrir).not.toHaveBeenCalled();
    expect(screen.getByTestId('hoja-mas-cerrar').props.accessibilityLabel).toBe('Cerrar');
  });
});

describe('D3 · HojaDescartarCambios', () => {
  it('✕, velo y escape = «Seguir editando»; nunca «Descartar»', () => {
    const descartar = jest.fn();
    const seguir = jest.fn();
    pintar('light', <HojaDescartarCambios onDescartar={descartar} onSeguir={seguir} />);
    fireEvent.press(screen.getByTestId('descartar-cambios-cerrar'));
    fireEvent.press(screen.getByTestId('descartar-cambios-fuera', { includeHiddenElements: true }));
    expect(screen.getByTestId('descartar-cambios-cerrar').props.accessibilityLabel).toBe('Seguir editando');
    expect(screen.getByTestId('descartar-cambios-fuera', { includeHiddenElements: true }).props.accessibilityLabel).toBe('Seguir editando');
    expect(seguir).toHaveBeenCalledTimes(2);
    expect(descartar).not.toHaveBeenCalled();
    expect(screen.getByTestId('descartar-cambios-descartar')).toBeTruthy();
    expect(screen.getByTestId('descartar-cambios-seguir')).toBeTruthy();
  });
});

describe('D5 = (b) · Segmentado', () => {
  for (const e of ESQUEMAS) {
    it(`${e}: con 2 opciones, la no elegida lleva borderStandard 1 y la elegida accent 1.5`, () => {
      const c = colores(e);
      pintar(e, <Segmentado<boolean> testIDBase="p" etiquetaGrupo="G" opciones={[{ valor: true, etiqueta: 'Sí' }, { valor: false, etiqueta: 'No' }]} valor={true} onCambiar={() => undefined} />);
      expect(estilo('p-false')).toMatchObject({ borderColor: c.borderStandard, borderWidth: 1 });
      expect(estilo('p-true')).toMatchObject({ borderColor: c.accent, borderWidth: 1.5, backgroundColor: c.surfacePrimary });
      expect(screen.getByTestId('p-true').props.accessibilityRole).toBe('radio');
      expect(screen.getByTestId('p-true').props.accessibilityState).toMatchObject({ selected: true, checked: true });
    });
    it(`${e}: con 2 opciones y nulo, ninguna elegida y las dos con borde fino`, () => {
      const c = colores(e);
      pintar(e, <Segmentado<boolean> testIDBase="p" etiquetaGrupo="G" opciones={[{ valor: true, etiqueta: 'Sí' }, { valor: false, etiqueta: 'No' }]} valor={null} onCambiar={() => undefined} />);
      for (const id of ['p-true', 'p-false']) {
        expect(estilo(id).borderColor).toBe(c.borderStandard);
        expect(screen.getByTestId(id).props.accessibilityState).toMatchObject({ selected: false });
      }
    });
  }
  it('negativo: con 3 opciones (filtro de Terceros) la no elegida sigue transparente', () => {
    pintar('light', <Segmentado<string> testIDBase="t" etiquetaGrupo="G" opciones={['A', 'B', 'C'].map((v) => ({ valor: v, etiqueta: v }))} valor="A" onCambiar={() => undefined} />);
    expect(estilo('t-B').borderColor).toBe('transparent');
    expect(estilo('t-C').borderColor).toBe('transparent');
  });
  it('negativo: rejilla de 4 o más (R5) sin el borde nuevo', () => {
    pintar('light', <Segmentado<string> testIDBase="r" etiquetaGrupo="G" opciones={['0', '1', '2', '3'].map((v) => ({ valor: v, etiqueta: v }))} valor="0" onCambiar={() => undefined} />);
    for (const id of ['r-1', 'r-2', 'r-3']) expect(estilo(id).borderColor).toBe('transparent');
  });
});

describe('D5 · Chip', () => {
  for (const e of ESQUEMAS) {
    it(`${e}: sin variante, idéntico a B (píldora, accentSurface y «✓ »)`, () => {
      const c = colores(e);
      pintar(e, <Chip testID="ch" etiqueta="Luz" seleccionado onPress={() => undefined} />);
      expect(estilo('ch')).toMatchObject({ borderColor: c.accent, backgroundColor: c.accentSurface });
      expect(screen.getByText('✓ Luz', { exact: false })).toBeTruthy();
    });
    it(`${e}: variante segmento sin «✓ », con borde de acento 1.5 / borderStandard 1 y el mismo rol y callback`, () => {
      const c = colores(e);
      const si = jest.fn();
      pintar(e, (
        <>
          <Chip variante="segmento" testID="s1" etiqueta="Sí, me lo debe" seleccionado onPress={si} />
          <Chip variante="segmento" testID="s2" etiqueta="No, invitado" seleccionado={false} onPress={() => undefined} />
        </>
      ));
      expect(screen.queryByText('✓ ', { exact: false })).toBeNull();
      expect(estilo('s1')).toMatchObject({ borderColor: c.accent, borderWidth: 1.5, backgroundColor: c.surfacePrimary });
      expect(estilo('s2')).toMatchObject({ borderColor: c.borderStandard, borderWidth: 1 });
      expect(screen.getByTestId('s1').props.accessibilityRole).toBe('checkbox');
      expect(screen.getByTestId('s1').props.accessibilityState).toMatchObject({ checked: true, disabled: false });
      expect(screen.getByTestId('s2').props.accessibilityState).toMatchObject({ checked: false });
      fireEvent.press(screen.getByTestId('s1'));
      expect(si).toHaveBeenCalledTimes(1);
    });
  }
  it('variante deshabilitada: estado disabled y sin llamada', () => {
    const f = jest.fn();
    pintar('light', <Chip variante="segmento" testID="d" etiqueta="X" seleccionado={false} deshabilitado onPress={f} />);
    expect(screen.getByTestId('d').props.accessibilityState).toMatchObject({ disabled: true });
    fireEvent.press(screen.getByTestId('d'));
    expect(f).not.toHaveBeenCalled();
  });
});

describe('D5 · QuedaCubierta', () => {
  it('nulo inicial: ninguna elegida; elegir llama con el valor real', () => {
    const f = jest.fn();
    const c = colores('light');
    pintar('light', <QuedaCubierta valor={null} onCambiar={f} />);
    expect(screen.getByTestId('cubierta-si').props.accessibilityState).toMatchObject({ checked: false });
    expect(screen.getByTestId('cubierta-no').props.accessibilityState).toMatchObject({ checked: false });
    expect(estilo('cubierta-si').borderColor).toBe(c.borderStandard);
    expect(screen.queryByText('✓ ', { exact: false })).toBeNull();
    fireEvent.press(screen.getByTestId('cubierta-no'));
    expect(f).toHaveBeenCalledWith(false);
  });
});

describe('D5 · negativos de §7.4 (lo que N3 no toca)', () => {
  it('Chip ordinario dentro de FilaChips: idéntico a B («✓ », accentSurface), sin la forma de segmento', () => {
    const c = colores('light');
    pintar('light', (
      <FilaChips etiquetas={['Luz', 'Agua']} testID="fila">
        {(relleno) => (
          <>
            <Chip testID="f1" etiqueta="Luz" seleccionado relleno={relleno} onPress={() => undefined} />
            <Chip testID="f2" etiqueta="Agua" seleccionado={false} relleno={relleno} onPress={() => undefined} />
          </>
        )}
      </FilaChips>
    ));
    expect(estilo('f1')).toMatchObject({ borderColor: c.accent, backgroundColor: c.accentSurface });
    expect(estilo('f1').borderRadius).not.toBe(8);
    expect(screen.getByText('✓ Luz', { exact: false })).toBeTruthy();
  });
  it('BloquePropiedad (columna, D5 = b) y las listas variables (ListaCuentas) no pasan la variante (fuente)', () => {
    const fs: { readFileSync(f: string, e: 'utf8'): string } = require('fs');
    const path: { join(...p: string[]): string } = require('path');
    const fuente = (rel: string) => fs.readFileSync(path.join(__dirname, '..', rel), 'utf8');
    expect(fuente('src/components/BloquePropiedad.tsx')).not.toContain('variante=');
    expect(fuente('src/screens/PrevisionRegistroScreen.tsx')).not.toContain('variante=');
    const usos = ['src/screens/GastoCompartidoScreen.tsx', 'src/screens/GastoPropiedadScreen.tsx', 'src/components/Prevision.tsx']
      .map((f) => (fuente(f).match(/variante="segmento"/g) ?? []).length);
    expect(usos).toEqual([0, 0, 0]); // 17bn: los tres pares Sí/No pasan al botón A (ya no hay variante `segmento` en pantallas)
  });
});
