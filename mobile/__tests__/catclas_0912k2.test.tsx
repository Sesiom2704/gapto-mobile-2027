// ============================================================
// GAPTO MOBILE 2027
// Fichero: catclas_0912k2.test.tsx
// Ruta: mobile/__tests__/catclas_0912k2.test.tsx
// Descripción: F06 0912K2 · CAT-CLAS, delta v0.3 en el cliente contra dobles en memoria: D-02 (persistencia antes del
//   primer envío, salidas A–F de la recuperación, sin UUID nuevo, identidad de servidor y owner), D-03 (comando sellado
//   nunca reenviado con otra versión; STOP y aviso ante una evolución ajena, también con ABA) y BINT-V21-06..10 y 14
//   (dictamen 10 AJ-V21-05). Cada test nombra el mutante de cliente que lo discrimina (arnés
//   scripts/mutantes/f06_catclas_jest.py, M-CJ-V21-xx).
// Versión: 0.1.0 (F06 0912K2 CAT-CLAS, contrato v0.3; implementación a riesgo, decisión 09w)
// ============================================================

import './tiempos_rn';
import { act, render, screen, waitFor } from '@testing-library/react-native';
import React from 'react';
import { SafeAreaProvider } from 'react-native-safe-area-context';

import type { AltaCategoria, ClienteApi } from '../src/api/cliente';
import type { ClasificacionTercero } from '../src/api/contratos';
import { ClasificacionesAjustesScreen } from '../src/screens/ClasificacionesAjustesScreen';
import { TerceroFichaScreen } from '../src/screens/TerceroFichaScreen';
import {
  type Almacen, CLAVE_ALTA_CATEGORIA, crearCategoriaConVivienda, type Identidad, recuperarAltaCategoria, reintentarAltaCategoria,
  TEXTO_ALTA_NO_CONSTA, TEXTO_CAMBIADA, TEXTO_INCOMPATIBLE,
} from '../src/state/altaCategoriaRecuperable';
import { invalidarSiProcede } from '../src/state/invalidacionClasificaciones';
import { ProveedorTema } from '../src/theme/tema';
import { clienteContratos, ficha, indeterminado, METRICAS, nuevoId, ok, rechazo, reiniciarIds, T_CARLOS } from './contratos_fixtures';

jest.mock('expo-font', () => ({ ...jest.requireActual('expo-font'), isLoaded: () => true }));

const envolver = (h: React.ReactNode) => <SafeAreaProvider initialMetrics={METRICAS}><ProveedorTema forzar="light">{h}</ProveedorTema></SafeAreaProvider>;
beforeEach(() => reiniciarIds());

// ------------------------------------------------------------------ dobles
function almacen(inicial: Record<string, string> = {}, falla = false): Almacen & { datos: Record<string, string> } {
  const datos = { ...inicial };
  return {
    datos,
    leer: async (k: string) => datos[k] ?? null,
    escribir: async (k: string, v: string) => { if (falla) throw new Error('disco'); datos[k] = v; },
  };
}
const YO = 'http://api|Moisés';
const identidadFija = (...valores: (string | null)[]): Identidad => {
  let i = 0;
  return async () => valores[Math.min(i++, valores.length - 1)];
};
const ALTA: AltaCategoria = Object.freeze({ id: 'cat-1', nombre: 'Fruterías', parent_id: null, ambito: 'GASTO', presupuestable_default: true, icon_key: null });
const nodoCat = (o: Record<string, unknown> = {}) => ({ id: 'cat-1', parent_id: null, nombre: 'Fruterías', codigo: null, ambito: 'GASTO', enabled: true, orden: 0, icon_key: null,
  presupuestable_default: true, row_version: 1, magnitudes: [], capturable: true, motivo_no_capturable: null, asociada_vivienda: false, ...o });
function clienteCat(o: Partial<Record<keyof ClienteApi, unknown>> = {}) {
  return {
    crearCategoria: jest.fn(async () => ok({ categoria: nodoCat(), idempotente: false, modificadas: ['cat-1'] })),
    viviendaCategoria: jest.fn(async () => ok({ categoria: nodoCat({ asociada_vivienda: true, row_version: 2 }), idempotente: false, modificadas: ['cat-1'] })),
    arbolCategorias: jest.fn(async () => ok({ categorias: [nodoCat()] })),
    usoCategoria: jest.fn(async (id: string) => ok({ categoria_id: id, ambito: 'GASTO', efectos_activos: {} })),
    yo: jest.fn(async () => ok({ nombre: 'Moisés' })),
    ...o,
  } as unknown as jest.Mocked<ClienteApi>;
}
const flujo = (o: Record<string, unknown> = {}) => JSON.stringify({
  version: 2, identidad: YO, flujo: 'cat-1', pasos: { crear: 'cat-1:CREATE-M', vivienda: null }, categoriaId: 'cat-1',
  alta: ALTA, vivienda: true, viviendaInicial: false, rvSellada: 1, paso: 'ALTA_OK', ...o,
});
const guardado = (al: { datos: Record<string, string> }) => (al.datos[CLAVE_ALTA_CATEGORIA] ? JSON.parse(al.datos[CLAVE_ALTA_CATEGORIA]) : null);
const escrituras = (cl: jest.Mocked<ClienteApi>) => cl.crearCategoria.mock.calls.length + ((cl.viviendaCategoria as jest.Mock | undefined)?.mock.calls.length ?? 0);

// ================================================================== D-02 · persistencia antes del primer envío
describe('D-02 · el flujo se guarda ANTES del primer comando', () => {
  test('identidad de servidor y owner, flujo, pasos, contenido, valores de vivienda y estado, ya guardados al enviar CREATE-M (M-CJ-V21-01)', async () => {
    const al = almacen();
    let visto: unknown = null;
    const cl = clienteCat({ crearCategoria: jest.fn(async () => { visto = guardado(al); return indeterminado(); }) });
    await crearCategoriaConVivienda(cl, ALTA, true, al, identidadFija(YO));
    expect(visto).toEqual({
      version: 2, identidad: YO, flujo: 'cat-1', pasos: { crear: 'cat-1:CREATE-M', vivienda: null }, categoriaId: 'cat-1',
      alta: ALTA, vivienda: true, viviendaInicial: false, rvSellada: 1, paso: 'ALTA_ENVIADA',
    });
  });

  test('si no se puede guardar, o no hay identidad, no sale ningún comando (M-CJ-V21-02)', async () => {
    const cl = clienteCat();
    expect(await crearCategoriaConVivienda(cl, ALTA, true, almacen({}, true), identidadFija(YO))).toMatchObject({ estado: 'NO_ENVIADA' });
    expect(await crearCategoriaConVivienda(cl, ALTA, true, almacen(), identidadFija(null))).toMatchObject({ estado: 'NO_ENVIADA' });
    expect(escrituras(cl)).toBe(0);
  });

  test('C-CAT-VIV se sella con la versión del alta y su paso queda guardado antes de enviarlo', async () => {
    const al = almacen();
    let visto: { paso?: string; pasos?: { vivienda: string | null }; rvSellada?: number } | null = null;
    const cl = clienteCat({
      crearCategoria: jest.fn(async () => ok({ categoria: nodoCat({ row_version: 1 }), idempotente: false, modificadas: [] })),
      viviendaCategoria: jest.fn(async () => { visto = guardado(al); return indeterminado(); }),
    });
    expect(await crearCategoriaConVivienda(cl, ALTA, true, al, identidadFija(YO))).toMatchObject({ estado: 'PENDIENTE' });
    expect(visto).toMatchObject({ paso: 'VIV_ENVIADA', pasos: { vivienda: 'cat-1:C-CAT-VIV:rv1' }, rvSellada: 1 });
  });
});

// ================================================================== BINT-V21-06..10 · recuperación
describe('BINT-V21-06..10 · salidas A–F', () => {
  test('BINT-V21-06 (E): CREATE-M indeterminado y ausencia confirmada (404 del owner) → no consta; el reintento es la MISMA intención, nunca un id nuevo (M-CJ-V21-03)', async () => {
    const al = almacen();
    const cl = clienteCat({ crearCategoria: jest.fn(async () => indeterminado()), usoCategoria: jest.fn(async () => rechazo('AGREGADO_NO_ENCONTRADO')) });
    await crearCategoriaConVivienda(cl, ALTA, true, al, identidadFija(YO));
    expect(await recuperarAltaCategoria(cl, al, identidadFija(YO))).toEqual({ estado: 'ALTA_NO_CONSTA', texto: TEXTO_ALTA_NO_CONSTA });
    expect(cl.crearCategoria).toHaveBeenCalledTimes(1);                                  // la recuperación no reintenta sola
    await reintentarAltaCategoria(cl, al, identidadFija(YO));
    expect(cl.crearCategoria).toHaveBeenCalledTimes(2);
    expect(cl.crearCategoria.mock.calls[1][0]).toEqual(ALTA);                             // mismo id, mismo contenido
    expect(guardado(al)).toMatchObject({ flujo: 'cat-1', categoriaId: 'cat-1' });
  });

  test('F: un 404 sin código de ausencia, o cualquier otro fallo de la lectura por id, NO es ausencia: INDETERMINADO sin escribir (M-CJ-V21-04)', async () => {
    for (const uso of [rechazo('ENTRADA_INVALIDA'), indeterminado()]) {
      const al = almacen({ [CLAVE_ALTA_CATEGORIA]: flujo({ paso: 'ALTA_ENVIADA' }) });
      const cl = clienteCat({ usoCategoria: jest.fn(async () => uso) });
      expect(await recuperarAltaCategoria(cl, al, identidadFija(YO))).toMatchObject({ estado: 'PENDIENTE' });
      expect(escrituras(cl)).toBe(0);
      expect(guardado(al)).toMatchObject({ paso: 'ALTA_ENVIADA' });
    }
  });

  test('BINT-V21-07 (A/C): CREATE-M confirmado y la app murió antes de C-CAT-VIV → se recupera el segundo paso con la versión sellada; el alta no se repite', async () => {
    const al = almacen({ [CLAVE_ALTA_CATEGORIA]: flujo({ paso: 'ALTA_OK', rvSellada: 1 }) });
    const cl = clienteCat();
    expect(await recuperarAltaCategoria(cl, al, identidadFija(YO))).toEqual({ estado: 'CREADA', categoriaId: 'cat-1', marcada: true });
    expect(cl.crearCategoria).not.toHaveBeenCalled();
    expect(cl.viviendaCategoria).toHaveBeenCalledWith('cat-1', { row_version: 1, asociada_vivienda: true });
  });

  test('BINT-V21-08 (B): C-CAT-VIV confirmado y respuesta perdida → ni CREATE-M ni otra escritura del valor ya confirmado (M-CJ-V21-05)', async () => {
    const al = almacen({ [CLAVE_ALTA_CATEGORIA]: flujo({ paso: 'VIV_ENVIADA', rvSellada: 1 }) });
    const cl = clienteCat({ arbolCategorias: jest.fn(async () => ok({ categorias: [nodoCat({ asociada_vivienda: true, row_version: 2 })] })) });
    expect(await recuperarAltaCategoria(cl, al, identidadFija(YO))).toEqual({ estado: 'CREADA', categoriaId: 'cat-1', marcada: true });
    expect(escrituras(cl)).toBe(0);
  });

  test('BINT-V21-09 (F): lectura de recuperación no concluyente (árbol caído, nodo ausente del árbol, sin identidad) → ninguna escritura', async () => {
    const casos: [Partial<Record<keyof ClienteApi, unknown>>, Identidad][] = [
      [{ arbolCategorias: jest.fn(async () => indeterminado()) }, identidadFija(YO)],
      [{ arbolCategorias: jest.fn(async () => ok({ categorias: [] })) }, identidadFija(YO)],
      [{}, identidadFija(null)],
    ];
    for (const [o, id] of casos) {
      const al = almacen({ [CLAVE_ALTA_CATEGORIA]: flujo() });
      const cl = clienteCat(o);
      expect(await recuperarAltaCategoria(cl, al, id)).toMatchObject({ estado: 'PENDIENTE' });
      expect(escrituras(cl)).toBe(0);
      expect(guardado(al)).toMatchObject({ paso: 'ALTA_OK' });
    }
  });

  test('BINT-V21-10: intención de otro owner u otro servidor → ni se restaura ni se envía; y si cambia mientras se lee, tampoco (M-CJ-V21-06)', async () => {
    for (const otra of ['http://api|Otra persona', 'http://otro-servidor|Moisés']) {
      const al = almacen({ [CLAVE_ALTA_CATEGORIA]: flujo() });
      const cl = clienteCat();
      expect(await recuperarAltaCategoria(cl, al, identidadFija(otra))).toBeNull();
      expect(await reintentarAltaCategoria(cl, al, identidadFija(otra))).toBeNull();
      expect(escrituras(cl)).toBe(0);
      expect(cl.usoCategoria).not.toHaveBeenCalled();
      expect(guardado(al)).toMatchObject({ identidad: YO });                                // la ajena se conserva
    }
    const al = almacen({ [CLAVE_ALTA_CATEGORIA]: flujo() });
    const cl = clienteCat();
    expect(await recuperarAltaCategoria(cl, al, identidadFija(YO, 'http://api|Otra persona'))).toMatchObject({ estado: 'PENDIENTE' });
    expect(escrituras(cl)).toBe(0);
  });

  test('D: existe con la versión del alta y otro contenido, o falta tras un alta confirmada → STOP y aviso, sin escribir (M-CJ-V21-07)', async () => {
    const al = almacen({ [CLAVE_ALTA_CATEGORIA]: flujo({ paso: 'ALTA_ENVIADA' }) });
    const cl = clienteCat({ arbolCategorias: jest.fn(async () => ok({ categorias: [nodoCat({ nombre: 'Otra cosa', row_version: 1 })] })) });
    expect(await recuperarAltaCategoria(cl, al, identidadFija(YO))).toEqual({ estado: 'DETENIDA', categoriaId: 'cat-1', texto: TEXTO_INCOMPATIBLE });
    expect(escrituras(cl)).toBe(0);
    const al2 = almacen({ [CLAVE_ALTA_CATEGORIA]: flujo({ paso: 'ALTA_OK' }) });
    const cl2 = clienteCat({ usoCategoria: jest.fn(async () => rechazo('AGREGADO_NO_ENCONTRADO')) });
    expect(await recuperarAltaCategoria(cl2, al2, identidadFija(YO))).toMatchObject({ estado: 'DETENIDA', texto: TEXTO_INCOMPATIBLE });
    expect(escrituras(cl2)).toBe(0);
  });
});

// ================================================================== D-03 · reconciliación de C-CAT-VIV
describe('D-03 · C-CAT-VIV sellado (10i-3)', () => {
  test('respuesta perdida y nada cambió → se reenvía EL MISMO comando (misma versión) (M-CJ-V21-08)', async () => {
    const al = almacen({ [CLAVE_ALTA_CATEGORIA]: flujo({ paso: 'VIV_ENVIADA', rvSellada: 1 }) });
    const cl = clienteCat();
    expect(await recuperarAltaCategoria(cl, al, identidadFija(YO))).toMatchObject({ estado: 'CREADA', marcada: true });
    expect(cl.viviendaCategoria).toHaveBeenCalledWith('cat-1', { row_version: 1, asociada_vivienda: true });
  });

  test('ABA: la vivienda sigue en su valor inicial pero la versión evolucionó por algo ajeno → STOP y aviso, sin reenviar con otra versión (M-CJ-V21-09)', async () => {
    const al = almacen({ [CLAVE_ALTA_CATEGORIA]: flujo({ paso: 'VIV_ENVIADA', rvSellada: 1 }) });
    const cl = clienteCat({ arbolCategorias: jest.fn(async () => ok({ categorias: [nodoCat({ row_version: 3, asociada_vivienda: false })] })) });
    expect(await recuperarAltaCategoria(cl, al, identidadFija(YO))).toEqual({ estado: 'DETENIDA', categoriaId: 'cat-1', texto: TEXTO_CAMBIADA });
    expect(cl.viviendaCategoria).not.toHaveBeenCalled();
  });

  test('el reenvío sellado responde VERSION_DESFASADA → STOP y aviso (no se vuelve a intentar con la versión nueva)', async () => {
    const al = almacen({ [CLAVE_ALTA_CATEGORIA]: flujo({ paso: 'VIV_ENVIADA', rvSellada: 1 }) });
    const cl = clienteCat({ viviendaCategoria: jest.fn(async () => rechazo('VERSION_DESFASADA')) });
    expect(await recuperarAltaCategoria(cl, al, identidadFija(YO))).toMatchObject({ estado: 'DETENIDA', texto: TEXTO_CAMBIADA });
    expect(cl.viviendaCategoria).toHaveBeenCalledTimes(1);
  });
});

// ================================================================== BINT-V21-14 · respuesta tardía
const ARBOL = (nombre: string): ClasificacionTercero[] => [{ clasificacion_id: 'sum', nombre, padre_id: null, enabled: true, row_version: 1 }];
function diferida<T>() {
  let soltar: (v: T) => void = () => undefined;
  const promesa = new Promise<T>((r) => { soltar = r; });
  return { promesa, soltar };
}

describe('BINT-V21-14 · una lectura anterior a la escritura que llega tarde no se reinstala', () => {
  test('árbol de clasificaciones (M-CJ-V21-10)', async () => {
    const vieja = diferida<unknown>();
    let n = 0;
    const contratos = clienteContratos({
      clasificacionesTercero: jest.fn(() => (++n === 1 ? vieja.promesa : Promise.resolve(ok({ clasificaciones: ARBOL('Suministros nuevos') })))),
    });
    render(envolver(<ClasificacionesAjustesScreen contratos={contratos} nuevoId={nuevoId} onAtras={jest.fn()} />));
    await act(async () => invalidarSiProcede('OK'));                                        // escritura en el árbol
    await waitFor(() => expect(screen.getByTestId('clas-fila-sum')).toBeTruthy());
    await act(async () => vieja.soltar(ok({ clasificaciones: ARBOL('Suministros viejos') })));
    expect(screen.queryByText('Suministros viejos')).toBeNull();
    expect(screen.getByText('Suministros nuevos')).toBeTruthy();
  });

  test('ficha del tercero (M-CJ-V21-11)', async () => {
    const vieja = diferida<unknown>();
    let n = 0;
    const asig = (nombre: string) => [{ clasificacion_id: 'sum', nombre, principal: true, enabled: true, ancestro_inactivo: false }];
    const contratos = clienteContratos({
      clasificacionesTercero: jest.fn(async () => ok({ clasificaciones: ARBOL('Suministros') })),
      fichaTercero: jest.fn(() => (++n === 1 ? vieja.promesa : Promise.resolve(ok(ficha({ clasificaciones: asig('Nueva') }))))),
    });
    render(envolver(<TerceroFichaScreen contratos={contratos} terceroId={T_CARLOS} nuevoId={nuevoId} onAtras={jest.fn()} />));
    await act(async () => invalidarSiProcede('OK'));
    await waitFor(() => expect(contratos.fichaTercero).toHaveBeenCalledTimes(2));
    await waitFor(() => screen.getByTestId('tercero-clasif-sum'));
    await act(async () => vieja.soltar(ok(ficha({ clasificaciones: [{ clasificacion_id: 'vieja', nombre: 'Vieja', principal: true, enabled: true, ancestro_inactivo: false }] }))));
    expect(screen.queryByTestId('tercero-clasif-vieja')).toBeNull();
    expect(screen.getByTestId('tercero-clasif-sum')).toBeTruthy();
  });
});
