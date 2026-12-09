// ============================================================
// GAPTO MOBILE 2027
// Fichero: t6_7g_fechas_y_numeros.test.tsx
// Ruta: mobile/__tests__/t6_7g_fechas_y_numeros.test.tsx
// Descripción: Punto 7g de la cola larga (decisiones A10 y A11 de Moisés del 2026-11-26).
//   A10: en Pendientes y en Día a día, «Fechas ▾» va en la misma fila que «Mes ▾», justo detrás, y la fila de chips mide
//   EXACTAMENTE el ancho del buscador (mismo borde izquierdo y mismo derecho), a 320 y a 430 pt; los chips crecen hasta
//   llenarla. A11: ningún bloque de «Más opciones» del formulario ágil pinta «N · »; queda solo la etiqueta.
//   Discriminantes (scripts/dev/mutantes_t6_7g.py): M-7G-01 la fila no toma el ancho del buscador; M-7G-02 la fila
//   mide el buscador más un hueco; M-7G-03 los chips no crecen; M-7G-04 vuelve el número del bloque.
// Versión: 0.1.0 (F06 T6 · cola larga 7g)
// ============================================================

import './tiempos_rn';
import { act, fireEvent, render, screen } from '@testing-library/react-native';
import React from 'react';
import { StyleSheet } from 'react-native';
import { SafeAreaProvider } from 'react-native-safe-area-context';

import { Raiz } from '../App';
import type { ClienteApi, CuentaPago, Respuesta } from '../src/api/cliente';
import { BuscadorPeriodo, type SeleccionPeriodo } from '../src/components/BuscadorPeriodo';
import { ATAJOS_PENDIENTES } from '../src/domain/pendientes_filtro';
import { ProveedorTema } from '../src/theme/tema';
import { espacio } from '../src/theme/tokens';

import { clienteCategoriasStub, nodo } from './fixtures_categorias';
import { ver, verPronto } from './form_agil';

jest.mock('expo-font', () => ({ ...jest.requireActual('expo-font'), isLoaded: () => true }));

const ATAJOS_DIA = [{ clave: 'ESTE_MES', etiqueta: 'Este mes' }, { clave: 'MES_ANTERIOR', etiqueta: 'Mes anterior' }];
const ANCHO_FILTROS = 52;   // «Filtros» a la derecha del buscador

/** Ancho del buscador en una pantalla de `pantalla` pt: márgenes de 16 a cada lado, hueco y «Filtros». */
const anchoBuscador = (pantalla: number) => pantalla - 2 * espacio.l - espacio.s - ANCHO_FILTROS;

type Variante = 'Pendientes' | 'Día a día';

function pintar(variante: Variante, pantalla: number, seleccion: SeleccionPeriodo) {
  const pend = variante === 'Pendientes';
  render(
    <SafeAreaProvider initialMetrics={{ frame: { x: 0, y: 0, width: pantalla, height: 800 }, insets: { top: 0, left: 0, right: 0, bottom: 0 } }}>
      <ProveedorTema>
        <BuscadorPeriodo testID="bp"
          {...(pend ? { busqueda: '', onBusqueda: () => undefined } : { onAbrirBusqueda: () => undefined })}
          filtros={{ etiqueta: 'Filtros', activo: false, onPress: () => undefined }}
          atajos={pend ? [...ATAJOS_PENDIENTES] : ATAJOS_DIA} seleccion={seleccion}
          onAtajo={() => undefined} onAbrirMes={() => undefined} onAbrirFechas={() => undefined} onQuitar={() => undefined} />
      </ProveedorTema>
    </SafeAreaProvider>,
  );
  // El buscador mide su ancho real (en Pendientes es el campo; en Día a día, el botón que abre la búsqueda).
  const buscador = screen.getByTestId(pend ? 'bp-campo' : 'bp-buscar');
  act(() => { fireEvent(buscador, 'layout', { nativeEvent: { layout: { x: 0, y: 0, width: anchoBuscador(pantalla), height: 44 } } }); });
  return pend ? [...ATAJOS_PENDIENTES].map((a) => a.clave) : ATAJOS_DIA.map((a) => a.clave);
}

/** testID de los hijos directos de la fila, en orden. */
function hijosDeLaFila(): string[] {
  const fila = screen.getByTestId('bp-fila-periodo');
  const ids: string[] = [];
  const recorrer = (n: any) => {
    for (const h of n.children ?? []) {
      if (typeof h === 'string') continue;
      if (typeof h.props?.testID === 'string' && h.props.testID.startsWith('bp-') && h.props.onPress) { if (!ids.includes(h.props.testID)) ids.push(h.props.testID); continue; }
      recorrer(h);
    }
  };
  recorrer(fila);
  return ids;
}

const CASOS: [Variante, number, SeleccionPeriodo][] = [
  ['Pendientes', 320, { tipo: 'ATAJO', clave: 'U30' }],
  ['Pendientes', 430, { tipo: 'ATAJO', clave: 'U30' }],
  ['Día a día', 320, { tipo: 'MES', anio: 2026, mes: 9 }],
  ['Día a día', 430, { tipo: 'FECHAS', desde: '2026-12-28', hasta: '2027-01-05' }],
];

describe('A10 · fila de periodo al ancho del buscador', () => {
  test.each(CASOS)('%s a %i pt: la fila mide exactamente lo que el buscador, desde su mismo borde izquierdo', (variante, pantalla, sel) => {
    pintar(variante, pantalla, sel);
    const estilo = StyleSheet.flatten(screen.getByTestId('bp-fila-periodo').props.style);
    expect(estilo.width).toBe(anchoBuscador(pantalla));
    // mismo borde izquierdo: la fila arranca donde el buscador (x = 0 en su columna), sin márgenes ni rellenos laterales
    expect(estilo.alignSelf).toBe('flex-start');
    for (const k of ['margin', 'marginLeft', 'marginHorizontal', 'marginStart', 'padding', 'paddingLeft', 'paddingHorizontal', 'paddingStart', 'left', 'maxWidth'] as const) {
      expect(estilo[k]).toBeUndefined();
    }
    expect(estilo.flexWrap).toBe('nowrap');
  });

  test.each(CASOS)('%s a %i pt: los chips llenan la fila hasta el borde derecho (crecen y encogen)', (variante, pantalla, sel) => {
    const atajos = pintar(variante, pantalla, sel);
    for (const id of [...atajos.map((a) => `bp-atajo-${a}`), 'bp-mes', 'bp-fechas']) {
      const ec = StyleSheet.flatten(screen.getByTestId(id).props.style);
      expect(ec.flexGrow).toBe(1);
      expect(ec.flexShrink).toBe(1);
    }
  });

  test.each(CASOS)('%s a %i pt: «Fechas» está en la misma fila que «Mes», justo detrás', (variante, pantalla, sel) => {
    const atajos = pintar(variante, pantalla, sel);
    expect(hijosDeLaFila()).toEqual([...atajos.map((a) => `bp-atajo-${a}`), 'bp-mes', 'bp-fechas']);
  });

  test('sin buscador (Día a día de un tercero) la fila no fija ancho: usa el del contenedor, como en 7a', () => {
    render(
      <ProveedorTema>
        <BuscadorPeriodo testID="bp" conBuscador={false} atajos={ATAJOS_DIA} seleccion={{ tipo: 'ATAJO', clave: 'ESTE_MES' }}
          onAtajo={() => undefined} onAbrirMes={() => undefined} onAbrirFechas={() => undefined} onQuitar={() => undefined} />
      </ProveedorTema>,
    );
    expect(StyleSheet.flatten(screen.getByTestId('bp-fila-periodo').props.style).width).toBeUndefined();
  });
});

// ---------------------------------------------------------------- A11
const CUENTA = 'c0000000-0000-4000-8000-000000000001';
let n = 0;
const nuevoId = () => `00000000-0000-4000-8000-${String(++n).padStart(12, '0')}`;

describe('A11 · bloques de «Más opciones» sin número', () => {
  test('el formulario de gasto: cada bloque lleva solo su etiqueta, sin «N · »', async () => {
    const cliente: ClienteApi = {
      ...clienteCategoriasStub([nodo({ id: 'mov', nombre: 'Movilidad' })]),
      cuentasPago: jest.fn(async () => ({ tipo: 'OK', datos: { cuentas: [
        { cuenta_id: CUENTA, nombre: 'Tarjeta BBVA', moneda: 'EUR', propuesta_financiacion: 'SELF_100' },
      ] } }) as Respuesta<{ cuentas: CuentaPago[] }>),
      gastoMes: jest.fn(async () => ({ tipo: 'INDETERMINADO' as const, mensaje: '' })),
      registrarGastoPagado: jest.fn(),
    };
    render(
      <SafeAreaProvider initialMetrics={{ frame: { x: 0, y: 0, width: 393, height: 852 }, insets: { top: 59, left: 0, right: 0, bottom: 34 } }}>
        <ProveedorTema forzar="light">
          <Raiz cliente={cliente} nuevoId={nuevoId} ahora={() => new Date(2026, 10, 26, 10, 0, 0)} />
        </ProveedorTema>
      </SafeAreaProvider>,
    );
    fireEvent.press(await verPronto('accion-registrar'));
    fireEvent.press(ver('tipo-GASTO'));
    await verPronto(`cuenta-${CUENTA}`);
    if (screen.queryAllByTestId('mas-opciones').length > 0) fireEvent.press(screen.getByTestId('mas-opciones'));
    const titulos = screen.getAllByTestId(/^bloque-.+-titulo$/);
    expect(titulos.length).toBeGreaterThanOrEqual(3);
    for (const t of titulos) {
      const texto = [t.props.children].flat().join('');
      expect(texto).not.toMatch(/^\s*\d+\s*·/);
      expect(texto.length).toBeGreaterThan(0);
    }
    // en ninguna parte de la pantalla queda un «N · Etiqueta» de bloque
    expect(screen.queryAllByText(/^\s*\d+ · \S/)).toHaveLength(0);
  });
});
