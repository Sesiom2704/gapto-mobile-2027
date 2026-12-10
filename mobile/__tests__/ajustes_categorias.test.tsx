// ============================================================
// GAPTO MOBILE 2027
// Fichero: ajustes_categorias.test.tsx
// Ruta: mobile/__tests__/ajustes_categorias.test.tsx
// Descripción: Más → Ajustes → Categorías (D-UI-03; F09 §12.91.1, §12.97.4–12.97.6, §12.97.9 I01–I03; lámina SET-CAT v1.0), commit 1: diez secciones en orden con solo «Categorías» operativa y el resto «No disponible» no pulsable; lista por niveles con filtro Activas (por defecto) / Todas y desactivadas con texto; detalle en lectura SIN acciones EDIT-* (llegan en el commit 2) y fila «Icono» que guarda con el row_version vigente; conflicto de versión que recarga sin reintento; alta CREATE-M con acción desactivada hasta completar, sin preselección de ámbito ni presupuesto, aviso D-198 solo con padre, ubicación restringida a padres habilitados, id sellado y reutilizado en el reintento indeterminado, y tratamiento de los códigos de rechazo; tareas inmersivas sin barra inferior.
// Versión: 0.1.0 (F05-01 S6-WIRE+UI (este mandato))
// Versión: 0.2.0 (F05-01 S6-WIRE+UI (este mandato), commit 2): el detalle ya muestra las acciones EDIT-* (cubiertas en ajustes_edicion.test.tsx); aquí se comprueba que «Editar orden» es de la lista y no del detalle.
// Versión: 0.3.0 (F05-02 B3, A1): «Preferencias financieras» pasa de «No disponible» a navegable; las ocho restantes siguen «No disponible» y no pulsables.
// Versión: 0.4.0 (F05-03/F05-04 J2 §2.5; tabla «tests adaptados»): «Terceros» y «Contextos» también navegan y «Plantillas» aparece junto a «Preferencias financieras»; el árbol cerrado de diez secciones no cambia y las seis restantes siguen «No disponible» y no pulsables (antes ocho).
// Versión: 0.5.0 (F05-05 K3 §2.9; F05 §49.4 A13, AJ-S7MAGUI-06): sin avisos `act(`. Causas: (1) cada `Icon` de @expo/vector-icons carga su fuente de forma asíncrona y actualiza su estado fuera de `act` (en jest la fuente nunca consta como cargada): este fichero declara la fuente cargada (`expo-font.isLoaded`), cambio del ENTORNO de test, no de ninguna aserción; (2) las lecturas iniciales de los destinos persistentes (Inicio y, desde F05-05, Día a día) terminan después del montaje: `irACategorias` las deja terminar dentro de `act` antes de navegar. Mismos tests y mismas aserciones.
// Versión: 0.6.0 (F05-05 K4-E, hueco A13 de la matriz A/R): espía de console.error en cada test; el test falla si React avisa de una actualización «not wrapped in act». Los tests y sus aserciones no cambian.
// Versión: 0.7.0 (MANT-M5-ARNESES, AJ-M5-CIERRE-06): importa `tiempos_rn` (30 s por test y 5 s de `waitFor`/`findBy`) contra la intermitencia en frío de las suites de pantalla; sin cambios de aserciones.
// Versión: 0.8.0 (F06 T6 · tandas 2-3, REG-PASOS C «toque y listo»): el selector de iconos ya no tiene botón de aceptar (`iconos-accion`): el toque guarda (detalle) o usa el icono (alta). Mismos payloads y avisos.
// Versión: 0.9.0 (F06 T6 · Apariencia SET-APA v0.2 A1; rama t6-apariencia, sin integrar): «Apariencia y personalización» también navega (`ajustes-apariencia`); las cinco restantes siguen «No disponible» y no pulsables (antes seis).
// Versión: 0.10.0 (F06 0912K CAT-CLAS, lámina v0.6 A1/A5): crear es el «+» de arriba (`categorias-mas`; se retira «Nueva categoría» de abajo) y la ficha lleva «Editar» en lugar de la lista de acciones; mismas expectativas sobre el efecto.
// ============================================================

import './tiempos_rn';
import { act, fireEvent, render, screen, waitFor } from '@testing-library/react-native';
import React from 'react';
import { SafeAreaProvider } from 'react-native-safe-area-context';

import { Raiz } from '../App';
import type { AltaCategoria, ClienteApi, Respuesta, ResultadoComandoCategoria } from '../src/api/cliente';
import type { CategoriaNodo } from '../src/domain/categoria';
import { SECCIONES_AJUSTES } from '../src/screens/MasScreen';
import { ProveedorTema } from '../src/theme/tema';

import { clienteCategoriasStub, LISTA, nodo } from './fixtures_categorias';

// A13: la fuente de los iconos consta como cargada (sin carga asíncrona fuera de act).
jest.mock('expo-font', () => ({ ...jest.requireActual('expo-font'), isLoaded: () => true }));

function resultado(n: CategoriaNodo): Respuesta<ResultadoComandoCategoria> {
  const { magnitudes: _m, capturable: _c, motivo_no_capturable: _mc, ...cat } = n;
  return { tipo: 'OK', datos: { categoria: cat, idempotente: false, modificadas: [n.id] } };
}

function fake(lista: CategoriaNodo[] = LISTA) {
  let actual = lista;
  const cliente: ClienteApi = {
    ...clienteCategoriasStub(lista),
    arbolCategorias: jest.fn(async () => ({ tipo: 'OK', datos: { categorias: actual } }) as Respuesta<{ categorias: CategoriaNodo[] }>),
    registrarGastoPagado: jest.fn(async () => ({ tipo: 'INDETERMINADO' as const, mensaje: '' })),
    cuentasPago: jest.fn(async () => ({ tipo: 'OK' as const, datos: { cuentas: [] } })),
    gastoMes: jest.fn(async () => ({ tipo: 'INDETERMINADO' as const, mensaje: '' })),
  };
  return { cliente, fijarArbol: (l: CategoriaNodo[]) => { actual = l; } };
}

let n = 0;
const nuevoId = () => `c0000000-0000-4000-8000-${String(++n).padStart(12, '0')}`;

async function irACategorias(cliente: ClienteApi) {
  render(
    <SafeAreaProvider initialMetrics={{ frame: { x: 0, y: 0, width: 393, height: 852 }, insets: { top: 59, left: 0, right: 0, bottom: 34 } }}>
      <ProveedorTema forzar="light">
        <Raiz cliente={cliente} nuevoId={nuevoId} ahora={() => new Date(2026, 8, 24)} />
      </ProveedorTema>
    </SafeAreaProvider>,
  );
  // A13: las lecturas iniciales de Inicio y Día a día terminan dentro de act.
  for (let i = 0; i < 3; i++) await act(async () => { await new Promise((r) => setTimeout(r, 0)); });
  fireEvent.press(screen.getByTestId('tab-MAS'));
  fireEvent.press(screen.getByTestId('mas-ajustes'));
  fireEvent.press(screen.getByTestId('ajustes-categorias'));
  await screen.findByTestId('fila-hogar');
}

beforeEach(() => {
  n = 0;
});

// K4-E (A13): ningún aviso «not wrapped in act(...)» durante los tests de este fichero.
let errores: jest.SpyInstance;
beforeEach(() => {
  errores = jest.spyOn(console, 'error');
});
afterEach(() => {
  const act = errores.mock.calls.filter((a) => a.some((x: unknown) => typeof x === 'string' && /not wrapped in act/i.test(x)));
  errores.mockRestore();
  expect(act.map((a) => String(a[0]).slice(0, 160))).toEqual([]);
});
test('Más → Ajustes: 10 secciones de F09 §12.91.1 en orden; solo Categorías navega, el resto «No disponible»', async () => {
  const f = fake();
  render(
    <SafeAreaProvider initialMetrics={{ frame: { x: 0, y: 0, width: 393, height: 852 }, insets: { top: 59, left: 0, right: 0, bottom: 34 } }}>
      <ProveedorTema forzar="light">
        <Raiz cliente={f.cliente} nuevoId={nuevoId} ahora={() => new Date(2026, 8, 24)} />
      </ProveedorTema>
    </SafeAreaProvider>,
  );
  // A13: las lecturas iniciales de Inicio y Día a día terminan dentro de act.
  for (let i = 0; i < 3; i++) await act(async () => { await new Promise((r) => setTimeout(r, 0)); });
  fireEvent.press(screen.getByTestId('tab-MAS'));
  expect(screen.getByTestId('pantalla-mas')).toBeTruthy();
  expect(screen.getByTestId('tab-INICIO')).toBeTruthy(); // lista: conserva la barra
  fireEvent.press(screen.getByTestId('mas-ajustes'));
  expect(SECCIONES_AJUSTES).toEqual(['Terceros', 'Categorías', 'Etiquetas', 'Contextos', 'Reglas y recurrencias', 'Preferencias financieras',
    'Apariencia y personalización', 'Preferencias de uso', 'Datos y mantenimiento', 'Cuenta y sistema']);
  // F05-02 B3: «Preferencias financieras» también es operativa (cubierta en ajustes_preferencias.test.tsx).
  // F05-03/F05-04 J2 §2.5: «Terceros» y «Contextos» operativas; «Plantillas» junto a Preferencias (fuera del árbol cerrado).
  const operativas = ['Categorías', 'Preferencias financieras', 'Terceros', 'Contextos', 'Apariencia y personalización'];
  expect(screen.getByTestId('ajustes-terceros')).toBeTruthy();
  expect(screen.getByTestId('ajustes-contextos')).toBeTruthy();
  expect(screen.getByTestId('ajustes-plantillas')).toBeTruthy();
  expect(screen.getByTestId('ajustes-apariencia')).toBeTruthy();
  for (const sec of SECCIONES_AJUSTES.filter((x) => !operativas.includes(x))) {
    const fila = screen.getByTestId(`ajustes-seccion-${sec}`);
    expect(fila.props.accessibilityLabel).toBe(`${sec}. No disponible`);
    expect(fila.props.onPress).toBeUndefined(); // no pulsable
  }
  expect(screen.getAllByText('No disponible')).toHaveLength(5);
  fireEvent.press(screen.getByTestId('ajustes-atras'));
  expect(screen.getByTestId('pantalla-mas')).toBeTruthy(); // «Atrás» al nivel anterior real
});

test('lista: Activas por defecto, Todas muestra las desactivadas con texto; niveles, migas y «Atrás»', async () => {
  const f = fake();
  await irACategorias(f.cliente);
  expect(screen.getByTestId('filtro-ACTIVAS').props.accessibilityState.selected).toBe(true);
  expect(screen.queryByTestId('fila-viejo')).toBeNull();
  expect(screen.queryByTestId('fila-ocio')).toBeNull();
  fireEvent.press(screen.getByTestId('filtro-TODAS'));
  expect(screen.getByTestId('fila-viejo').props.accessibilityLabel).toBe('Viajes 2025. Desactivada');
  expect(screen.getByTestId('fila-trabajo').props.accessibilityLabel).toBe('Trabajo. Ingreso · 2 subcategorías');
  fireEvent.press(screen.getByTestId('fila-hogar'));
  expect(screen.getByTestId('categorias-migas')).toBeTruthy();
  expect(screen.getByTestId('fila-gas')).toBeTruthy();
  fireEvent.press(screen.getByTestId('categorias-atras'));
  expect(screen.getByTestId('fila-hogar')).toBeTruthy();
  fireEvent.press(screen.getByTestId('categorias-atras'));
  expect(screen.getByTestId('pantalla-ajustes')).toBeTruthy();
});

test('detalle: datos en lectura, «Editar» presente (A5) y «Editar orden» solo en la lista', async () => {
  const f = fake();
  await irACategorias(f.cliente);
  fireEvent.press(screen.getByTestId('fila-hogar'));
  fireEvent.press(screen.getByTestId('fila-luz'));
  expect(screen.getByTestId('detalle-categoria')).toBeTruthy();
  expect(screen.getByTestId('detalle-ambito').props.accessibilityLabel).toBe('Ámbito: Gasto');
  expect(screen.getByTestId('detalle-estado').props.accessibilityLabel).toBe('Estado: Activa');
  expect(screen.getByTestId('detalle-icono').props.accessibilityLabel).toBe('Icono: Luz. Cambiar icono');
  expect(screen.getByTestId('detalle-editar')).toBeTruthy();
  expect(screen.queryByText('Reactivar')).toBeNull();
  expect(screen.queryByText('Editar orden')).toBeNull();
  fireEvent.press(screen.getByTestId('detalle-atras'));
  fireEvent.press(screen.getByTestId('ver-detalle-nivel'));
  expect(screen.getByTestId('detalle-categoria')).toBeTruthy();
});

test('icono: guarda con el row_version vigente; permitido en desactivadas; sin barra inferior', async () => {
  const f = fake();
  const vistas: { id: string; c: { row_version: number; icon_key: string | null } }[] = [];
  (f.cliente as any).iconoCategoria = jest.fn(async (id: string, c: { row_version: number; icon_key: string | null }) => {
    vistas.push({ id, c });
    return resultado({ ...LISTA.find((x) => x.id === id)!, icon_key: c.icon_key, row_version: 2 });
  });
  await irACategorias(f.cliente);
  fireEvent.press(screen.getByTestId('filtro-TODAS'));
  fireEvent.press(screen.getByTestId('fila-viejo'));
  expect(screen.getByTestId('detalle-estado').props.accessibilityLabel).toBe('Estado: Desactivada');
  fireEvent.press(screen.getByTestId('detalle-icono'));
  expect(screen.getByTestId('selector-iconos')).toBeTruthy();
  expect(screen.queryByTestId('tab-INICIO')).toBeNull(); // tarea inmersiva
  expect(screen.queryByTestId('iconos-accion')).toBeNull(); // tandas 2-3: «toque y listo», sin botón de aceptar
  await act(async () => fireEvent.press(screen.getByTestId('icono-transporte.avion'))); // el toque guarda
  expect(vistas).toEqual([{ id: 'viejo', c: { row_version: 1, icon_key: 'transporte.avion' } }]);
  expect(await screen.findByTestId('detalle-categoria')).toBeTruthy();
  expect(screen.getByTestId('tab-INICIO')).toBeTruthy();
});

test('icono: «Sin icono» envía null', async () => {
  const f = fake();
  const iconos: (string | null)[] = [];
  (f.cliente as any).iconoCategoria = jest.fn(async (id: string, c: { row_version: number; icon_key: string | null }) => {
    iconos.push(c.icon_key);
    return resultado({ ...LISTA.find((x) => x.id === id)!, icon_key: c.icon_key, row_version: 2 });
  });
  await irACategorias(f.cliente);
  fireEvent.press(screen.getByTestId('fila-hogar'));
  fireEvent.press(screen.getByTestId('fila-luz'));
  fireEvent.press(screen.getByTestId('detalle-icono'));
  await act(async () => fireEvent.press(screen.getByTestId('icono-ninguno'))); // «toque y listo»
  expect(iconos).toEqual([null]);
});

test('VERSION_DESFASADA al guardar el icono: recarga y muestra el estado actual, sin reintento automático', async () => {
  const f = fake();
  const llamada = jest.fn(async () => ({ tipo: 'RECHAZADO' as const, codigo: 'VERSION_DESFASADA', mensaje: 'x' }));
  (f.cliente as any).iconoCategoria = llamada;
  await irACategorias(f.cliente);
  fireEvent.press(screen.getByTestId('fila-hogar'));
  fireEvent.press(screen.getByTestId('fila-luz'));
  f.fijarArbol(LISTA.map((x) => (x.id === 'luz' ? { ...x, icon_key: 'hogar.gas', row_version: 3 } : x)));
  fireEvent.press(screen.getByTestId('detalle-icono'));
  await act(async () => fireEvent.press(screen.getByTestId('icono-hogar.casa'))); // «toque y listo»
  expect(await screen.findByTestId('detalle-aviso')).toBeTruthy();
  await waitFor(() => expect(screen.getByTestId('detalle-icono').props.accessibilityLabel).toBe('Icono: Gas. Cambiar icono'));
  expect(llamada).toHaveBeenCalledTimes(1);
  expect(f.cliente.arbolCategorias).toHaveBeenCalledTimes(2);
});

async function abrirAlta(cliente: ClienteApi, dentroDe?: string) {
  await irACategorias(cliente);
  if (dentroDe) fireEvent.press(screen.getByTestId(`fila-${dentroDe}`));
  fireEvent.press(screen.getByTestId('categorias-mas'));
  await screen.findByTestId('nueva-categoria-pantalla');
}

test('alta: sin preselección, acción desactivada hasta completar y lo que falta indicado; sin barra inferior', async () => {
  const f = fake();
  await abrirAlta(f.cliente);
  expect(screen.queryByTestId('tab-INICIO')).toBeNull();
  expect(screen.getByTestId('alta-crear')).toBeDisabled();
  expect(screen.getByTestId('alta-faltan').props.children).toBe('Para crear falta: nombre, ámbito y si cuenta para el presupuesto.');
  for (const v of ['GASTO', 'INGRESO', 'AMBOS']) expect(screen.getByTestId(`alta-ambito-${v}`).props.accessibilityState.selected).toBe(false);
  expect(screen.getByTestId('alta-presupuesto-true').props.accessibilityState.selected).toBe(false);
  fireEvent.changeText(screen.getByTestId('alta-nombre'), 'Prueba raíz');
  fireEvent.press(screen.getByTestId('alta-ambito-GASTO'));
  expect(screen.getByTestId('alta-crear')).toBeDisabled();
  fireEvent.press(screen.getByTestId('alta-presupuesto-false'));
  expect(screen.getByTestId('alta-crear')).toBeEnabled();
});

test('aviso D-198 solo con padre (no en raíz); ubicación restringida a padres habilitados', async () => {
  const f = fake();
  await abrirAlta(f.cliente);
  expect(screen.queryByTestId('aviso-d198')).toBeNull();
  fireEvent.press(screen.getByTestId('alta-ubicacion'));
  expect(screen.getByTestId('selector-ubicacion')).toBeTruthy();
  expect(screen.queryByTestId('cat-ocio')).toBeNull(); // deshabilitado: no se ofrece
  expect(screen.queryByTestId('cat-viejo')).toBeNull();
  fireEvent.press(screen.getByTestId('cat-hogar'));
  fireEvent.press(screen.getByTestId('selector-usar'));
  expect(screen.getByTestId('aviso-d198')).toBeTruthy();
  expect(screen.getByText('Dentro de Hogar')).toBeTruthy();
  fireEvent.press(screen.getByTestId('alta-ubicacion'));
  fireEvent.press(screen.getByTestId('ubicacion-raiz'));
  expect(screen.queryByTestId('aviso-d198')).toBeNull();
});

test('alta dentro de un nivel: el padre es ese nivel y el payload es el exacto', async () => {
  const f = fake();
  const altas: AltaCategoria[] = [];
  (f.cliente as any).crearCategoria = jest.fn(async (a: AltaCategoria) => {
    altas.push(a);
    return resultado(nodo({ id: a.id, nombre: a.nombre, parent_id: a.parent_id }));
  });
  await abrirAlta(f.cliente, 'hogar');
  expect(screen.getByTestId('aviso-d198')).toBeTruthy();
  fireEvent.changeText(screen.getByTestId('alta-nombre'), '  Comunidad ');
  fireEvent.press(screen.getByTestId('alta-icono'));
  fireEvent.press(screen.getByTestId('icono-hogar.casa')); // «toque y listo»: lo usa y vuelve al alta
  fireEvent.press(screen.getByTestId('alta-ambito-GASTO'));
  fireEvent.press(screen.getByTestId('alta-presupuesto-true'));
  await act(async () => fireEvent.press(screen.getByTestId('alta-crear')));
  expect(altas).toEqual([{ id: 'c0000000-0000-4000-8000-000000000001', nombre: 'Comunidad', parent_id: 'hogar', ambito: 'GASTO', presupuestable_default: true, icon_key: 'hogar.casa' }]);
  expect(await screen.findByTestId('pantalla-categorias')).toBeTruthy();
});

test('alta INDETERMINADA: el reintento reenvía la MISMA petición con el MISMO id y el formulario queda bloqueado', async () => {
  const f = fake();
  const altas: AltaCategoria[] = [];
  let k = 0;
  (f.cliente as any).crearCategoria = jest.fn(async (a: AltaCategoria) => {
    altas.push(a);
    return ++k === 1 ? { tipo: 'INDETERMINADO', mensaje: 'x' } : resultado(nodo({ id: a.id, nombre: a.nombre }));
  });
  await abrirAlta(f.cliente);
  fireEvent.changeText(screen.getByTestId('alta-nombre'), 'Prueba raíz');
  fireEvent.press(screen.getByTestId('alta-ambito-AMBOS'));
  fireEvent.press(screen.getByTestId('alta-presupuesto-false'));
  await act(async () => fireEvent.press(screen.getByTestId('alta-crear')));
  expect(await screen.findByTestId('alta-indeterminado')).toBeTruthy();
  expect(screen.getByTestId('alta-nombre').props.editable).toBe(false);
  await act(async () => fireEvent.press(screen.getByTestId('alta-crear')));
  expect(altas).toHaveLength(2);
  expect(altas[1]).toEqual(altas[0]);
});

test('alta: CATEGORIA_NOMBRE_DUPLICADO junto al nombre y el siguiente envío usa id nuevo', async () => {
  const f = fake();
  const altas: AltaCategoria[] = [];
  let k = 0;
  (f.cliente as any).crearCategoria = jest.fn(async (a: AltaCategoria) => {
    altas.push(a);
    return ++k === 1 ? { tipo: 'RECHAZADO', codigo: 'CATEGORIA_NOMBRE_DUPLICADO', mensaje: 'x' } : resultado(nodo({ id: a.id, nombre: a.nombre }));
  });
  await abrirAlta(f.cliente);
  fireEvent.changeText(screen.getByTestId('alta-nombre'), 'Hogar');
  fireEvent.press(screen.getByTestId('alta-ambito-GASTO'));
  fireEvent.press(screen.getByTestId('alta-presupuesto-true'));
  await act(async () => fireEvent.press(screen.getByTestId('alta-crear')));
  expect(await screen.findByTestId('alta-error-nombre')).toBeTruthy();
  fireEvent.changeText(screen.getByTestId('alta-nombre'), 'Hogar 2');
  await act(async () => fireEvent.press(screen.getByTestId('alta-crear')));
  expect(altas[1].id).not.toBe(altas[0].id);
});

test('alta: CATEGORIA_PADRE_DESHABILITADO recarga el árbol y pide otra ubicación', async () => {
  const f = fake();
  (f.cliente as any).crearCategoria = jest.fn(async () => ({ tipo: 'RECHAZADO', codigo: 'CATEGORIA_PADRE_DESHABILITADO', mensaje: 'x' }));
  await abrirAlta(f.cliente, 'hogar');
  fireEvent.changeText(screen.getByTestId('alta-nombre'), 'Comunidad');
  fireEvent.press(screen.getByTestId('alta-ambito-GASTO'));
  fireEvent.press(screen.getByTestId('alta-presupuesto-true'));
  await act(async () => fireEvent.press(screen.getByTestId('alta-crear')));
  expect(await screen.findByTestId('alta-aviso')).toBeTruthy();
  expect(screen.getByText('Categoría principal (raíz)')).toBeTruthy();
  expect(f.cliente.arbolCategorias).toHaveBeenCalledTimes(2);
});
