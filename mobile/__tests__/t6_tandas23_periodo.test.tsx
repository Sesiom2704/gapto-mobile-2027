// ============================================================
// GAPTO MOBILE 2027
// Fichero: t6_tandas23_periodo.test.tsx
// Ruta: mobile/__tests__/t6_tandas23_periodo.test.tsx
// Descripción: Tandas 2-3 · formato común BUS-PER v0.4, SEL-MES y fechas exactas, y Pendientes (PEND v0.4 B1–B7). Lógica pura
//   (chips, tramo, recuentos, meses elegibles, calendario, dos toques; periodo, búsqueda, naturaleza, vencidas anteriores,
//   agrupación con recuento = filas, cabecera) y pantalla de Pendientes (por defecto «Últimos 30 días» con el aviso de
//   anteriores y «Ver»; tocar una tarjeta filtra; al buscar, «Todo» y sin cabecera; SEL-MES con recuentos y meses vacíos
//   atenuados; Mes y Fechas no se combinan; grupo de cuotas desplegable; la cabecera no cambia con los filtros).
// Versión: 0.1.0 (F06 T6 · tandas 2-3)
// ============================================================

import './tiempos_rn';
import { act, fireEvent, render, screen, within } from '@testing-library/react-native';
import React from 'react';
import { SafeAreaProvider } from 'react-native-safe-area-context';

import type { ClienteApi, FilaPrevision } from '../src/api/cliente';
import {
  agruparCuotas, cabeceraNaturaleza, fechaVencimiento, recuentosPendientes, textoAnteriores, vistaPendientes,
} from '../src/domain/pendientes_filtro';
import {
  calendarioMes, diasTramo, etiquetaChipFechas, etiquetaChipMes, mesElegible, recuentoPorMes, textoTramo, tocarDia,
} from '../src/domain/periodo_comun';
import { PendientesScreen } from '../src/screens/PendientesScreen';
import { ProveedorTema } from '../src/theme/tema';

jest.mock('expo-font', () => ({ ...jest.requireActual('expo-font'), isLoaded: () => true }));

const HOY = '2026-11-25';
function fila(o: Partial<FilaPrevision> = {}): FilaPrevision {
  return {
    id: 'x', row_version: 1, estado: 'ABIERTA', tipo: 'GASTO', naturaleza: 'POR_PAGAR', concepto: 'Isa Limpiadora', tercero: { id: 't', nombre: 'Isa' },
    categoria: { id: 'c', nombre: 'Limpieza', ruta: 'Hogar › Limpieza' }, fecha_desde: '2026-11-20', fecha_hasta: '2026-11-20', moneda: 'EUR',
    importe_esperado: '24.00', cubierto: '0.00', queda: '24.00', desviacion: null, con_realidad: false, pagos: 0, vencida: true,
    cuenta_salida: null, cuenta_entrada: null, origen: 'MANUAL', presupuestable: true, ...o,
  };
}
const cuota = (n: number, venc: string, fin = 'fin-120') => fila({
  id: `q${fin}-${n}`, concepto: `Cuota ${n}/120 · Hipoteca`, tercero: null, categoria: null, fecha_desde: venc, fecha_hasta: venc,
  importe_esperado: '1508.32', queda: '1508.32', codigo: 'PREVISION_DE_CUOTA',
  cuota: { financiacion_id: fin, numero: n, financiacion_row_version: 1, fecha_vencimiento: venc, cuenta_cargo: null, propuesta_atribucion: null, swipe_disponible: false, sin_dudas: false },
});
const RENTA = fila({ id: 'renta', tipo: 'INGRESO', naturaleza: 'POR_COBRAR', concepto: 'Renta ALLE · noviembre', categoria: null, fecha_desde: '2026-11-05', fecha_hasta: '2026-11-05', importe_esperado: '700.00', queda: '700.00' });
const LIMPIEZA = fila({ id: 'limpieza' });
const VIEJAS = [cuota(2, '2026-03-15'), cuota(3, '2026-04-15'), cuota(4, '2026-05-15')];
const RECIENTES = [cuota(8, '2026-11-15'), cuota(9, '2026-11-01', 'fin-360')];
const SECCIONES = { vencidas: [...VIEJAS, ...RECIENTES, LIMPIEZA, RENTA], con_pago_parcial: [], sin_fecha: [fila({ id: 'sinfecha', fecha_desde: null, fecha_hasta: null })] };

// ------------------------------------------------------------------ periodo común
test('chips y tramo: «Oct 2026», «3–17 oct», «28 dic – 5 ene» y «3–17 oct 2026 · 15 días»', () => {
  expect(etiquetaChipMes(2026, 10)).toBe('Oct 2026');
  expect(etiquetaChipFechas('2026-10-03', '2026-10-17')).toBe('3–17 oct');
  expect(etiquetaChipFechas('2026-12-28', '2027-01-05')).toBe('28 dic – 5 ene');
  expect(textoTramo('2026-10-03', '2026-10-17')).toBe('3–17 oct 2026');
  expect(textoTramo('2026-12-28', '2027-01-05')).toBe('28 dic 2026 – 5 ene 2027');
  expect(diasTramo('2026-10-03', '2026-10-17')).toBe(15);
});

test('SEL-MES: con recuentos solo los meses con algo; sin recuentos, hasta el mes en curso', () => {
  const r = recuentoPorMes(['2026-10-01', '2026-10-20', '2027-01-02', null]);
  expect(r).toEqual({ '2026-10': 2, '2027-01': 1 });
  expect([mesElegible(2026, 10, HOY, r), mesElegible(2026, 9, HOY, r), mesElegible(2027, 1, HOY, r)]).toEqual([true, false, true]);
  expect([mesElegible(2026, 11, HOY, null), mesElegible(2026, 12, HOY, null)]).toEqual([true, false]);
});

test('calendario de lunes a domingo y tramo de dos toques (se ordena si el segundo es anterior)', () => {
  const s = calendarioMes(2026, 10); // 1 oct 2026 es jueves
  expect(s[0]).toEqual([null, null, null, '2026-10-01', '2026-10-02', '2026-10-03', '2026-10-04']);
  let t = tocarDia({ desde: null, hasta: null, editando: 'DESDE' }, '2026-10-17');
  expect(t).toEqual({ desde: '2026-10-17', hasta: null, editando: 'HASTA' });
  t = tocarDia(t, '2026-10-03');
  expect(t).toEqual({ desde: '2026-10-03', hasta: '2026-10-17', editando: 'DESDE' });
});

// ------------------------------------------------------------------ Pendientes · lógica
test('periodo «Últimos 30 días»: anteriores con su fecha; sin fecha solo en «Todo»; al buscar, «Todo»', () => {
  const v = vistaPendientes(SECCIONES, { periodo: { tipo: 'ATAJO', clave: 'U30' }, busqueda: '', naturaleza: null, hoyIso: HOY });
  expect(v.vencidas.map((f) => f.id)).toEqual([RECIENTES[0].id, RECIENTES[1].id, 'limpieza', 'renta']);
  expect(v.sinFecha).toEqual([]);
  expect(v.anteriores).toEqual({ n: 3, desde: '2026-03-15' });
  expect(textoAnteriores(v.anteriores!, null)).toBe('Hay 3 vencidas anteriores (desde el 15 mar)');
  const b = vistaPendientes(SECCIONES, { periodo: { tipo: 'ATAJO', clave: 'U30' }, busqueda: 'hipoteca', naturaleza: null, hoyIso: HOY });
  expect(b.n).toBe(5);
  expect(b.anteriores).toBeNull();
  const todo = vistaPendientes(SECCIONES, { periodo: { tipo: 'ATAJO', clave: 'TODO' }, busqueda: '', naturaleza: null, hoyIso: HOY });
  expect(todo.n).toBe(8);
});

test('mes por vencimiento, naturaleza y búsqueda sin tildes; recuentos de SEL-MES con la naturaleza', () => {
  const oct = vistaPendientes(SECCIONES, { periodo: { tipo: 'MES', anio: 2026, mes: 11 }, busqueda: '', naturaleza: 'POR_COBRAR', hoyIso: HOY });
  expect(oct.vencidas.map((f) => f.id)).toEqual(['renta']);
  expect(textoAnteriores({ n: 3, desde: '2026-03-15' }, 'POR_PAGAR')).toBe('Hay 3 vencidas anteriores por pagar (desde el 15 mar)');
  const busca = vistaPendientes(SECCIONES, { periodo: { tipo: 'ATAJO', clave: 'U30' }, busqueda: 'LIMPIÉZA', naturaleza: null, hoyIso: HOY });
  expect(busca.vencidas.map((f) => f.id)).toEqual(['limpieza']);
  expect(busca.sinFecha.map((f) => f.id)).toEqual(['sinfecha']);                  // al buscar, «Todo»: también sin fecha
  expect(recuentosPendientes(SECCIONES.vencidas, 'POR_PAGAR')).toEqual({ '2026-03': 1, '2026-04': 1, '2026-05': 1, '2026-11': 3 });
  expect(fechaVencimiento(cuota(1, '2026-02-15'))).toBe('2026-02-15');
});

test('agrupación: las cuotas de una financiación (2 o más) en una fila; el recuento es el de sus filas', () => {
  const g = agruparCuotas([...VIEJAS, LIMPIEZA, RECIENTES[1]]);
  expect(g.map((x) => x.tipo)).toEqual(['GRUPO', 'FILA', 'FILA']);
  const grupo = g[0] as Extract<(typeof g)[number], { tipo: 'GRUPO' }>;
  expect(grupo.filas).toHaveLength(3);
  expect(grupo.desde).toBe('2026-03-15');
  expect(grupo.total).toBe('4524.96');
});

test('cabecera: importe en una línea, «aprox. · N previsiones» y «y N sin importe» aparte', () => {
  expect(cabeceraNaturaleza({ importe: '26530.68', n: 25, desconocidos: 1 }, 'POR_PAGAR'))
    .toEqual({ importe: '26.530,68 €', linea: 'aprox. · 24 previsiones', sinImporte: 'y 1 sin importe' });
  expect(cabeceraNaturaleza({ importe: '2100.00', n: 3, desconocidos: 0 }, 'POR_COBRAR').importe).toBe('+2.100,00 €');
});

// ------------------------------------------------------------------ Pendientes · pantalla
function montar() {
  const c = {
    pendientesPrevisiones: jest.fn(async () => ({ tipo: 'OK', datos: { hoy: HOY, n: 8,
      por_pagar: { importe: '7578.28', n: 7, desconocidos: 0 }, por_cobrar: { importe: '700.00', n: 1, desconocidos: 0 }, secciones: SECCIONES } })),
  } as unknown as ClienteApi;
  render(
    <SafeAreaProvider initialMetrics={{ frame: { x: 0, y: 0, width: 393, height: 852 }, insets: { top: 0, left: 0, right: 0, bottom: 0 } }}>
      <ProveedorTema forzar="light">
        <PendientesScreen cliente={c} nuevoId={() => 'id'} ahora={() => new Date(2026, 10, 25, 10)} refresco={0} onAtras={jest.fn()} onDetalle={jest.fn()}
          onFormularioCompleto={jest.fn()} onCambios={jest.fn()} />
      </ProveedorTema>
    </SafeAreaProvider>,
  );
}

test('Pendientes por defecto: últimos 30 días, aviso de anteriores con «Ver», cuotas viejas fuera y resumen', async () => {
  montar();
  expect(await screen.findByTestId('pend-bp')).toBeTruthy();
  expect(screen.getByTestId('pend-bp-atajo-U30').props.accessibilityState.checked).toBe(true);
  expect(screen.getByTestId('pendientes-anteriores-texto').props.children).toBe('Hay 3 vencidas anteriores (desde el 15 mar)');
  expect(screen.getByTestId('pend-bp-resumen').props.children).toBe('Últimos 30 días · 4 pendientes');
  expect(screen.queryByTestId('pendiente-grupo-fin-120')).toBeNull();
  await act(async () => fireEvent.press(screen.getByTestId('pendientes-anteriores-ver')));
  expect(screen.getByTestId('pend-bp-atajo-TODO').props.accessibilityState.checked).toBe(true);
  expect(screen.getByTestId('pendiente-grupo-fin-120-titulo').props.children).toBe('Hipoteca · 4 cuotas vencidas');
  expect(screen.queryByTestId(`pendiente-${VIEJAS[0].id}`)).toBeNull();          // plegado
  await act(async () => fireEvent.press(screen.getByTestId('pendiente-grupo-fin-120-cabecera')));
  expect(within(screen.getByTestId('pendiente-grupo-fin-120')).getAllByTestId(/^pendiente-qfin-120-\d+$/)).toHaveLength(4); // recuento = filas
});

test('tocar «Por cobrar» filtra la lista (la otra tarjeta se atenúa) y la cabecera no cambia', async () => {
  montar();
  await screen.findByTestId('pend-bp');
  await act(async () => fireEvent.press(screen.getByTestId('tarjeta-por-cobrar')));
  expect(screen.getByText('Por cobrar · filtrando ✕')).toBeTruthy();
  expect(screen.getByTestId('pendiente-renta')).toBeTruthy();
  expect(screen.queryByTestId('pendiente-limpieza')).toBeNull();
  expect(screen.getByTestId('por-pagar').props.children).toBe('7.578,28 €');
  expect(screen.getByTestId('tarjeta-por-pagar').props.style.opacity ?? 0.5).toBe(0.5);
  await act(async () => fireEvent.press(screen.getByTestId('pend-bp-limpiar')));
  expect(screen.getByTestId('pendiente-limpieza')).toBeTruthy();
});

test('buscar: el periodo pasa a «Todo», se oculta la cabecera y aparece «Buscando en …»', async () => {
  montar();
  await screen.findByTestId('pend-bp');
  await act(async () => fireEvent.changeText(screen.getByTestId('pend-bp-buscar'), 'hipoteca'));
  expect(screen.queryByTestId('tarjeta-por-pagar')).toBeNull();
  expect(screen.queryByTestId('pend-bp-atajo-U30')).toBeNull();
  expect(screen.getByTestId('pend-bp-buscando-en').props.children).toBe('Buscando en todo lo pendiente · 5 resultados');
  await act(async () => fireEvent.press(screen.getByTestId('pend-bp-borrar')));
  expect(screen.getByTestId('tarjeta-por-pagar')).toBeTruthy();
});

test('SEL-MES de Pendientes: recuentos por vencimiento, vacíos atenuados; elegir un mes y Fechas no se combinan', async () => {
  montar();
  await screen.findByTestId('pend-bp');
  await act(async () => fireEvent.press(screen.getByTestId('pend-bp-mes')));
  expect(screen.getByTestId('pend-sel-mes-2026-11-n').props.children).toBe(4);
  expect(screen.getByTestId('pend-sel-mes-2026-06').props.accessibilityState.disabled).toBe(true);
  await act(async () => fireEvent.press(screen.getByTestId('pend-sel-mes-2026-03')));
  expect(screen.getByTestId('pend-bp-mes').props.accessibilityLabel).toBe('Mar 2026. Quitar el mes');
  expect(screen.getByTestId('pend-bp-resumen').props.children).toBe('Marzo 2026 · 1 pendiente');
  await act(async () => fireEvent.press(screen.getByTestId('pend-bp-fechas')));
  for (let i = 0; i < 8; i++) await act(async () => fireEvent.press(screen.getByTestId('pend-fechas-mes-anterior'))); // nov → mar
  await act(async () => fireEvent.press(screen.getByTestId('pend-fechas-dia-2026-03-01')));
  await act(async () => fireEvent.press(screen.getByTestId('pend-fechas-dia-2026-03-31')));
  await act(async () => fireEvent.press(screen.getByTestId('pend-fechas-aplicar')));
  expect(screen.getByTestId('pend-bp-mes').props.accessibilityLabel).toBe('Mes ▾');
  expect(screen.getByTestId('pend-bp-fechas').props.accessibilityLabel).toBe('1–31 mar 2026. Quitar las fechas');
  await act(async () => fireEvent.press(screen.getByTestId('pend-bp-fechas')));
  expect(screen.getByTestId('pend-bp-atajo-U30').props.accessibilityState.checked).toBe(true);
});
