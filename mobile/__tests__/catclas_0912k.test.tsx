// ============================================================
// GAPTO MOBILE 2027
// Fichero: catclas_0912k.test.tsx
// Ruta: mobile/__tests__/catclas_0912k.test.tsx
// Descripción: F06 0912K · Categorías y Clasificaciones unificadas, cliente (contrato CAT-CLAS v0.1 U-01..U-08 y v0.2
//   U-10..U-12; BINT-AJ08/AJ09/AJ10 de cliente; lámina v0.6 B1–B6 y C1–C4) contra dobles en memoria. Cada test nombra el
//   requisito y el mutante de cliente que lo discrimina (arnés scripts/mutantes/f06_catclas_jest.py, M-CJ-xx).
// Versión: 0.1.0 (F06 0912K CAT-CLAS, implementación a riesgo; decisión 09w)
// Versión: 0.1.1 (F06 0912K, M-CJ-13 vivo en la tirada 1): C3 toca otra etiqueta elegible con la orden en vuelo (la doble pulsación sobre la misma ya la frena «tocar la principal no hace nada»).
// Versión: 0.2.0 (F06 0912K2, contrato v0.3 D-02/D-03): el almacén es el de COLA-AR (leer/escribir) y el flujo guardado lleva identidad (v2);
//   la recuperación lee por id (`usoCategoria`) y el caso «cambiada entre medias con la vivienda inicial» pasa a STOP y aviso (D-03, 10i-3).
//   Los casos BINT-V21 de cliente están en catclas_0912k2.test.tsx.
// Versión: 0.3.0 (F06 1217i B5-a CAT-CLAS, O-B5-05): el texto de rama dice «subclasificaciones» (contrato, no lámina).
// ============================================================

import './tiempos_rn';
import { act, fireEvent, render, screen, waitFor } from '@testing-library/react-native';
import React from 'react';
import { SafeAreaProvider } from 'react-native-safe-area-context';

import type { AltaCategoria, ClienteApi } from '../src/api/cliente';
import type { ClasificacionTercero } from '../src/api/contratos';
import {
  candidatasPrincipal, construirArbolClasificaciones, descendientesActivosClasificacion, elegibleComoPrincipal, subtituloEtiqueta, textoAnadir,
} from '../src/domain/clasificaciones';
import { ejecutarEdicion, planEdicion, type RespuestaPaso, textoGuardadoAMedias } from '../src/domain/edicionSecuencial';
import { CategoriasAjustesScreen } from '../src/screens/CategoriasAjustesScreen';
import { ClasificacionesAjustesScreen } from '../src/screens/ClasificacionesAjustesScreen';
import { TerceroFichaScreen } from '../src/screens/TerceroFichaScreen';
import {
  type Almacen, CLAVE_ALTA_CATEGORIA, crearCategoriaConVivienda, flujoPendiente, recuperarAltaCategoria, reintentarAltaCategoria, TEXTO_ALTA_NO_CONSTA, TEXTO_CAMBIADA, TEXTO_SIN_VIVIENDA,
} from '../src/state/altaCategoriaRecuperable';
import { generacionClasificaciones, invalidarSiProcede } from '../src/state/invalidacionClasificaciones';
import { ProveedorTema } from '../src/theme/tema';
import { configApi } from '../src/api/config';
import { clienteContratos, ficha, indeterminado, METRICAS, nuevoId, ok, rechazo, reiniciarIds, T_CARLOS } from './contratos_fixtures';
import { clienteCategoriasStub, LISTA as LISTA_CAT } from './fixtures_categorias';

jest.mock('expo-font', () => ({ ...jest.requireActual('expo-font'), isLoaded: () => true }));

const envolver = (h: React.ReactNode) => <SafeAreaProvider initialMetrics={METRICAS}><ProveedorTema forzar="light">{h}</ProveedorTema></SafeAreaProvider>;
const pulsar = async (id: string) => act(async () => fireEvent.press(screen.getByTestId(id)));
const escribir = async (id: string, t: string) => act(async () => fireEvent.changeText(screen.getByTestId(id), t));
beforeEach(() => reiniciarIds());

// ------------------------------------------------------------------ árbol de ejemplo (lámina B1)
const N = (id: string, nombre: string, padre: string | null, enabled = true, row_version = 1): ClasificacionTercero =>
  ({ clasificacion_id: id, nombre, padre_id: padre, enabled, row_version });
const ARBOL = [
  N('sum', 'Suministros', null), N('luz', 'Luz', 'sum'), N('gas', 'Gas', 'sum'), N('agua', 'Agua', 'sum', false),
  N('pro', 'Profesionales', null), N('fon', 'Fontanería', 'pro'), N('seg', 'Seguros antiguos', null, false), N('vie', 'Hogar', 'seg'),
];

// ================================================================== U-02 · edición secuencial (dominio)
describe('U-02 · «Guardar» en serie: mover → renombrar → ámbito', () => {
  test('plan: solo lo cambiado y en el orden fijo (M-CJ-01)', () => {
    const base = { parent_id: 'a', nombre: 'Comunidad', ambito: 'GASTO' };
    expect(planEdicion(base, { parent_id: 'b', nombre: 'Gastos de comunidad', ambito: 'AMBOS' })).toEqual(['MOVER', 'RENOMBRAR', 'AMBITO']);
    expect(planEdicion(base, { parent_id: 'a', nombre: ' Comunidad ', ambito: 'AMBOS' })).toEqual(['AMBITO']);
    expect(planEdicion(base, { ...base })).toEqual([]);
  });

  test('propagación del row_version que devolvió la anterior (M-CJ-02)', async () => {
    const vistos: [string, number][] = [];
    const r = await ejecutarEdicion(['MOVER', 'RENOMBRAR', 'AMBITO'], 5, async (paso, rv): Promise<RespuestaPaso> => { vistos.push([paso, rv]); return { tipo: 'OK', rowVersion: rv + 1 }; });
    expect(vistos).toEqual([['MOVER', 5], ['RENOMBRAR', 6], ['AMBITO', 7]]);
    expect(r).toEqual({ estado: 'COMPLETO', hechos: ['MOVER', 'RENOMBRAR', 'AMBITO'], rowVersion: 8 });
  });

  test('parada al primer rechazo definitivo con lo guardado y lo que falta (A9; M-CJ-03)', async () => {
    const enviados: string[] = [];
    const r = await ejecutarEdicion(['MOVER', 'RENOMBRAR', 'AMBITO'], 1, async (paso, rv): Promise<RespuestaPaso> => {
      enviados.push(paso);
      return paso === 'RENOMBRAR' ? { tipo: 'RECHAZADO', codigo: 'CATEGORIA_NOMBRE_DUPLICADO', mensaje: 'x' } : { tipo: 'OK', rowVersion: rv + 1 };
    });
    expect(enviados).toEqual(['MOVER', 'RENOMBRAR']);
    expect(r).toMatchObject({ estado: 'RECHAZADO', hechos: ['MOVER'], fallido: 'RENOMBRAR', faltan: ['AMBITO'], rowVersion: 2 });
    const t = textoGuardadoAMedias(r as never, { motivo: 'Ya hay una «Gastos de comunidad» activa en «Vivienda».' });
    expect(t).toEqual({ hecho: '✓ La ubicación se ha actualizado.',
      pendiente: 'No se ha podido cambiar el nombre: ya hay una «Gastos de comunidad» activa en «Vivienda». Puedes corregirlo y volver a guardar. Lo demás no se ha aplicado.' });
  });

  test('INDETERMINADO para y no sigue ni reintenta (M-CJ-04)', async () => {
    const enviados: string[] = [];
    const r = await ejecutarEdicion(['MOVER', 'RENOMBRAR'], 1, async (paso): Promise<RespuestaPaso> => { enviados.push(paso); return { tipo: 'INDETERMINADO', mensaje: 'x' }; });
    expect(enviados).toEqual(['MOVER']);
    expect(r).toMatchObject({ estado: 'INDETERMINADO', hechos: [], enCurso: 'MOVER', faltan: ['RENOMBRAR'] });
  });

  test('U-04: cancelar la confirmación de ámbito deja guardado lo anterior', async () => {
    const r = await ejecutarEdicion(['MOVER', 'AMBITO'], 1, async (paso, rv): Promise<RespuestaPaso> => (paso === 'AMBITO' ? { tipo: 'CANCELADO' } : { tipo: 'OK', rowVersion: rv + 1 }));
    expect(r).toMatchObject({ estado: 'CANCELADO', hechos: ['MOVER'], cancelado: 'AMBITO', rowVersion: 2 });
  });
});

// ================================================================== U-05 / U-11 · alta con vivienda recuperable
function almacen(inicial: Record<string, string> = {}): Almacen & { datos: Record<string, string> } {
  const datos = { ...inicial };
  return {
    datos,
    leer: async (k: string) => datos[k] ?? null,
    escribir: async (k: string, v: string) => { datos[k] = v; },
  };
}
const IDENTIDAD = `${configApi.baseUrl}|`;
const flujoV2 = (alta: AltaCategoria, vivienda: boolean, paso: string, rvSellada = 1) => JSON.stringify({
  version: 2, identidad: IDENTIDAD, flujo: alta.id, pasos: { crear: `${alta.id}:CREATE-M`, vivienda: null }, categoriaId: alta.id,
  alta, vivienda, viviendaInicial: false, rvSellada, paso,
});
const ALTA: AltaCategoria = Object.freeze({ id: 'cat-1', nombre: 'Fruterías', parent_id: null, ambito: 'GASTO', presupuestable_default: true, icon_key: null });
const nodoCat = (o: Record<string, unknown> = {}) => ({ id: 'cat-1', parent_id: null, nombre: 'Fruterías', codigo: null, ambito: 'GASTO', enabled: true, orden: 0, icon_key: null,
  presupuestable_default: true, row_version: 1, magnitudes: [], capturable: true, motivo_no_capturable: null, asociada_vivienda: false, ...o });
function clienteCat(o: Partial<Record<keyof ClienteApi, unknown>> = {}) {
  return {
    crearCategoria: jest.fn(async () => ok({ categoria: nodoCat(), idempotente: false, modificadas: ['cat-1'] })),
    viviendaCategoria: jest.fn(async () => ok({ categoria: nodoCat({ asociada_vivienda: true, row_version: 2 }), idempotente: false, modificadas: ['cat-1'] })),
    arbolCategorias: jest.fn(async () => ok({ categorias: [nodoCat()] })),
    yo: jest.fn(async () => ok({ nombre: null })),
    usoCategoria: jest.fn(async (id: string) => ok({ categoria_id: id, ambito: 'GASTO', efectos_activos: {} })),
    ...o,
  } as unknown as jest.Mocked<ClienteApi>;
}

describe('U-05 / U-11 · alta y después C-CAT-VIV', () => {
  test('orden: el alta primero; la marca SOLO con el alta confirmada y con row_version 1 (M-CJ-05)', async () => {
    const orden: string[] = [];
    const cl = clienteCat({
      crearCategoria: jest.fn(async () => { orden.push('ALTA'); return ok({ categoria: nodoCat(), idempotente: false, modificadas: [] }); }),
      viviendaCategoria: jest.fn(async (_id: string, c: unknown) => { orden.push(`VIV ${JSON.stringify(c)}`); return ok({ categoria: nodoCat(), idempotente: false, modificadas: [] }); }),
    });
    const al = almacen();
    expect(await crearCategoriaConVivienda(cl, ALTA, true, al)).toEqual({ estado: 'CREADA', categoriaId: 'cat-1', marcada: true });
    expect(orden).toEqual(['ALTA', 'VIV {"row_version":1,"asociada_vivienda":true}']);
    expect(al.datos[CLAVE_ALTA_CATEGORIA]).toBeFalsy();
  });

  test('alta rechazada: no se marca nunca', async () => {
    const cl = clienteCat({ crearCategoria: jest.fn(async () => rechazo('CATEGORIA_NOMBRE_DUPLICADO')) });
    expect(await crearCategoriaConVivienda(cl, ALTA, true, almacen())).toMatchObject({ estado: 'RECHAZADA', codigo: 'CATEGORIA_NOMBRE_DUPLICADO' });
    expect(cl.viviendaCategoria).not.toHaveBeenCalled();
  });

  test('C-CAT-VIV rechazado: la categoría queda creada y se dice (U-05)', async () => {
    const cl = clienteCat({ viviendaCategoria: jest.fn(async () => rechazo('AMBITO_NO_ADMITE_VIVIENDA')) });
    expect(await crearCategoriaConVivienda(cl, ALTA, true, almacen())).toEqual({ estado: 'CREADA_SIN_VIVIENDA', categoriaId: 'cat-1', texto: TEXTO_SIN_VIVIENDA });
  });

  test('AJ09 (1,2): alta INDETERMINADA → paso guardado; al recuperar existe → el alta NUNCA se repite y se marca con la versión leída (M-CJ-06)', async () => {
    const al = almacen();
    const cl = clienteCat({ crearCategoria: jest.fn(async () => indeterminado()) });
    expect(await crearCategoriaConVivienda(cl, ALTA, true, al)).toMatchObject({ estado: 'PENDIENTE' });
    expect(JSON.parse(al.datos[CLAVE_ALTA_CATEGORIA])).toMatchObject({ paso: 'ALTA_ENVIADA', vivienda: true, alta: { id: 'cat-1' } });
    expect(cl.crearCategoria).toHaveBeenCalledTimes(1);
    cl.arbolCategorias.mockResolvedValue(ok({ categorias: [nodoCat({ row_version: 1 })] }) as never);
    expect(await recuperarAltaCategoria(cl, al)).toEqual({ estado: 'CREADA', categoriaId: 'cat-1', marcada: true });
    expect(cl.crearCategoria).toHaveBeenCalledTimes(1);                                   // nunca se repite
    expect(cl.viviendaCategoria).toHaveBeenCalledWith('cat-1', { row_version: 1, asociada_vivienda: true });
    expect(await flujoPendiente(al)).toBeNull();
  });

  test('AJ09: al recuperar ya está marcada → se termina sin enviar nada', async () => {
    const al = almacen({ [CLAVE_ALTA_CATEGORIA]: flujoV2(ALTA, true, 'VIV_ENVIADA') });
    const cl = clienteCat({ arbolCategorias: jest.fn(async () => ok({ categorias: [nodoCat({ asociada_vivienda: true, row_version: 2 })] })) });
    expect(await recuperarAltaCategoria(cl, al)).toEqual({ estado: 'CREADA', categoriaId: 'cat-1', marcada: true });
    expect(cl.crearCategoria).not.toHaveBeenCalled();
    expect(cl.viviendaCategoria).not.toHaveBeenCalled();
  });

  test('AJ08 (3) → D-03 (v0.3, 10i-3): cambiada entre medias con la vivienda en su valor inicial → STOP y aviso, sin escribir (M-CJ-07)', async () => {
    const al = almacen({ [CLAVE_ALTA_CATEGORIA]: flujoV2(ALTA, true, 'ALTA_OK') });
    const cl = clienteCat({ arbolCategorias: jest.fn(async () => ok({ categorias: [nodoCat({ nombre: 'Fruterías y verdulerías', row_version: 3 })] })) });
    expect(await recuperarAltaCategoria(cl, al)).toEqual({ estado: 'DETENIDA', categoriaId: 'cat-1', texto: TEXTO_CAMBIADA });
    expect(cl.viviendaCategoria).not.toHaveBeenCalled();
  });

  test('no consta el alta: se informa y NO se reintenta sola; el reintento decidido usa la MISMA petición (M-CJ-08)', async () => {
    const al = almacen({ [CLAVE_ALTA_CATEGORIA]: flujoV2(ALTA, false, 'ALTA_ENVIADA') });
    const cl = clienteCat({ usoCategoria: jest.fn(async () => rechazo('AGREGADO_NO_ENCONTRADO')) });
    expect(await recuperarAltaCategoria(cl, al)).toMatchObject({ estado: 'ALTA_NO_CONSTA' });
    expect(cl.crearCategoria).not.toHaveBeenCalled();
    expect(await reintentarAltaCategoria(cl, al)).toMatchObject({ estado: 'CREADA' });
    expect(cl.crearCategoria).toHaveBeenCalledWith(ALTA);
  });

  test('la marca INDETERMINADA no se reenvía sola', async () => {
    const al = almacen();
    const cl = clienteCat({ viviendaCategoria: jest.fn(async () => indeterminado()) });
    expect(await crearCategoriaConVivienda(cl, ALTA, true, al)).toMatchObject({ estado: 'PENDIENTE' });
    expect(cl.viviendaCategoria).toHaveBeenCalledTimes(1);
    expect(JSON.parse(al.datos[CLAVE_ALTA_CATEGORIA]).paso).toBe('VIV_ENVIADA');
  });
});

// ================================================================== U-10 / U-12 · dominio
describe('U-10 / U-12 · dominio', () => {
  test('U-10: invalidan OK e INDETERMINADO; un rechazo no (M-CJ-09)', () => {
    const g = generacionClasificaciones();
    invalidarSiProcede('RECHAZADO');
    expect(generacionClasificaciones()).toBe(g);
    invalidarSiProcede('OK');
    invalidarSiProcede('INDETERMINADO');
    expect(generacionClasificaciones()).toBe(g + 2);
  });

  test('U-12: candidatas = asignadas activas con su cadena activa; subtítulos C1/C4 (M-CJ-10)', () => {
    const asignadas = [
      { clasificacion_id: 'a', nombre: 'A', principal: true, enabled: false, ancestro_inactivo: false },
      { clasificacion_id: 'b', nombre: 'B', principal: false, enabled: true, ancestro_inactivo: true },
      { clasificacion_id: 'c', nombre: 'C', principal: false, enabled: true, ancestro_inactivo: false },
    ];
    expect(candidatasPrincipal(asignadas).map((x) => x.clasificacion_id)).toEqual(['c']);
    expect(elegibleComoPrincipal(asignadas[1])).toBe(false);
    expect(asignadas.map(subtituloEtiqueta)).toEqual(['Principal · Desactivada', 'Desactivada', null]);
  });

  test('B5: activas dentro a cualquier profundidad, también bajo intermedias desactivadas', () => {
    const a = construirArbolClasificaciones([N('r', 'R', null), N('x', 'X', 'r', false), N('y', 'Y', 'x'), N('z', 'Z', 'r')]);
    expect(descendientesActivosClasificacion(a, 'r')).toBe(2);
    expect(textoAnadir(['Gas'])).toBe('Al guardar se añade «Gas». No podrás quitarla después.');
  });
});

// ================================================================== B1–B6 · pantalla de clasificaciones
function clienteClas(o: Record<string, unknown> = {}) {
  const res = (id: string, rv = 2) => ok({ clasificacion: { id, parent_id: null, nombre: id, enabled: true, row_version: rv }, row_version: rv, idempotente: false, modificadas: [id] });
  return clienteContratos({
    clasificacionesTercero: jest.fn(async () => ok({ clasificaciones: ARBOL })),
    altaClasificacion: jest.fn(async (p: { intencion_id: string }) => res(p.intencion_id, 1)),
    renombrarClasificacion: jest.fn(async (id: string) => res(id, 3)),
    moverClasificacion: jest.fn(async (id: string) => res(id, 2)),
    desactivarClasificacion: jest.fn(async (id: string) => res(id, 2)),
    reactivarClasificacion: jest.fn(async (id: string) => res(id, 2)),
    ...o,
  });
}
const montarClas = (contratos = clienteClas()) => {
  render(envolver(<ClasificacionesAjustesScreen contratos={contratos} nuevoId={nuevoId} onAtras={jest.fn()} />));
  return contratos;
};

describe('B1–B6 · Ajustes › Terceros › Clasificaciones', () => {
  test('B1: lista con carpeta, filtro Activas/Todas, «Desactivada» y entrada por niveles', async () => {
    montarClas();
    await waitFor(() => screen.getByTestId('clas-fila-sum'));
    expect(screen.getByTestId('clas-fila-sum-sub').props.children).toBe('2 clasificaciones');
    expect(screen.queryByTestId('clas-fila-seg')).toBeNull();
    await pulsar('clas-filtro-TODAS');
    expect(screen.getByTestId('clas-fila-seg-sub').props.children).toBe('1 clasificación · Desactivada');
    await pulsar('clas-fila-sum');
    expect(screen.getByTestId('clas-migas').props.children).toBe('Clasificaciones › Suministros');
    expect(screen.getByTestId('clas-ver-detalle')).toBeTruthy();
  });

  test('B2: nombre repetido entre hermanas activas avisa y no envía', async () => {
    const contratos = montarClas();
    await waitFor(() => screen.getByTestId('clas-fila-pro'));
    await pulsar('clas-fila-pro');
    await pulsar('clas-nueva-abrir');
    await escribir('clas-nueva-nombre', 'fontanería');
    expect(screen.getByTestId('clas-nueva-repetida').props.children).toBe('Ya existe «fontanería» dentro de «Profesionales».');
    await pulsar('clas-nueva-crear');
    expect(contratos.altaClasificacion).not.toHaveBeenCalled();
    await escribir('clas-nueva-nombre', 'Electricistas');
    await pulsar('clas-nueva-crear');
    await waitFor(() => expect(contratos.altaClasificacion).toHaveBeenCalledWith({ intencion_id: expect.any(String), nombre: 'Electricistas', parent_id: 'pro' }));
  });

  test('B5: con activas dentro, el único botón es RAMA; sin ellas, SOLO (M-CJ-11)', async () => {
    const contratos = montarClas();
    await waitFor(() => screen.getByTestId('clas-fila-sum'));
    await pulsar('clas-fila-sum');
    await pulsar('clas-ver-detalle');
    await pulsar('clas-ficha-editar');
    await pulsar('clas-editar-desactivar');
    expect(screen.getByTestId('clas-desactivar-dentro').props.children).toBe('Dentro hay 2 subclasificaciones activas ahora mismo. Se desactivan también, y las que se hayan creado mientras tanto.');
    expect(screen.queryByTestId('clas-desactivar-solo')).toBeNull();
    await pulsar('clas-desactivar-rama');
    await waitFor(() => expect(contratos.desactivarClasificacion).toHaveBeenCalledWith('sum', { intencion_id: expect.any(String), row_version_esperada: 1, modo: 'RAMA' }));
  });

  test('B5: hoja sin activas dentro → SOLO', async () => {
    const contratos = montarClas();
    await waitFor(() => screen.getByTestId('clas-fila-sum'));
    await pulsar('clas-fila-sum');
    await pulsar('clas-fila-luz');
    await pulsar('clas-ficha-editar');
    await pulsar('clas-editar-desactivar');
    await pulsar('clas-desactivar-solo');
    await waitFor(() => expect(contratos.desactivarClasificacion).toHaveBeenCalledWith('luz', expect.objectContaining({ modo: 'SOLO_SI_SIN_HIJOS_ACTIVOS' })));
  });

  test('B7: reactivar con el grupo desactivado → «primero reactiva «X»» y sin envío (M-CJ-12)', async () => {
    const contratos = montarClas(clienteClas({ clasificacionesTercero: jest.fn(async () => ok({ clasificaciones: [...ARBOL.slice(0, 7), N('vie', 'Hogar', 'seg', false)] })) }));
    await waitFor(() => screen.getByTestId('clas-filtro-TODAS'));
    await pulsar('clas-filtro-TODAS');
    await pulsar('clas-fila-seg');
    await pulsar('clas-fila-vie');
    await pulsar('clas-ficha-editar');
    expect(screen.getByTestId('clas-reactivar-cadena').props.children).toBe('Para reactivar «Hogar», primero reactiva «Seguros antiguos», que está desactivada. Reactivar no reactiva las de dentro.');
    await pulsar('clas-reactivar');
    expect(contratos.reactivarClasificacion).not.toHaveBeenCalled();
  });

  test('B4 / U-02: mover y renombrar en serie con la versión devuelta; rechazo del segundo → se dice qué quedó (A9)', async () => {
    const contratos = montarClas(clienteClas({ renombrarClasificacion: jest.fn(async () => rechazo('CLASIFICACION_NOMBRE_REPETIDO', 'Ya hay una clasificación con ese nombre en ese nivel.')) }));
    await waitFor(() => screen.getByTestId('clas-fila-sum'));
    await pulsar('clas-fila-sum');
    await pulsar('clas-fila-luz');
    await pulsar('clas-ficha-editar');
    await escribir('clas-editar-nombre', 'Electricidad');
    await pulsar('clas-editar-ubicacion');
    await pulsar('clas-ubicacion-pro');
    await pulsar('clas-editar-guardar');
    await waitFor(() => screen.getByTestId('clas-aviso'));
    expect(contratos.moverClasificacion).toHaveBeenCalledWith('luz', { intencion_id: expect.any(String), row_version_esperada: 1, parent_id: 'pro' });
    expect(contratos.renombrarClasificacion).toHaveBeenCalledWith('luz', { intencion_id: expect.any(String), row_version_esperada: 2, nombre: 'Electricidad' });
    expect(screen.getByTestId('clas-aviso').props.children.props.children)
      .toBe('✓ La ubicación se ha actualizado.\nNo se ha podido cambiar el nombre: ya hay una clasificación con ese nombre en ese nivel. Puedes corregirlo y volver a guardar.');
  });

  test('U-10: una orden OK relee el árbol (M-CJ-09)', async () => {
    const contratos = montarClas();
    await waitFor(() => screen.getByTestId('clas-fila-sum'));
    const antes = contratos.clasificacionesTercero.mock.calls.length;
    await pulsar('clas-nueva-abrir');
    await escribir('clas-nueva-nombre', 'Bancos');
    await pulsar('clas-nueva-crear');
    await waitFor(() => expect(contratos.clasificacionesTercero.mock.calls.length).toBeGreaterThan(antes));
  });
});

// ================================================================== C1–C4 · ficha del tercero
const ASIG = [
  { clasificacion_id: 'luz', nombre: 'Luz', principal: true, enabled: true, ancestro_inactivo: false },
  { clasificacion_id: 'pro', nombre: 'Profesionales', principal: false, enabled: true, ancestro_inactivo: false },
  { clasificacion_id: 'vie', nombre: 'Hogar', principal: false, enabled: true, ancestro_inactivo: true },
];
function montarFicha(o: Record<string, unknown> = {}, asignadas = ASIG) {
  const contratos = clienteClas({ fichaTercero: jest.fn(async () => ok(ficha({ clasificaciones: asignadas }))), ...o });
  render(envolver(<TerceroFichaScreen contratos={contratos} terceroId={T_CARLOS} nuevoId={nuevoId} onAtras={jest.fn()} />));
  return contratos;
}

describe('C1–C4 · clasificaciones en la ficha del tercero', () => {
  test('C1/C4: ★ y «Principal»; ruta completa; la desactivada atenuada con «Desactivada»', async () => {
    montarFicha({}, [{ ...ASIG[0], enabled: false }, ASIG[1], ASIG[2]]);
    await waitFor(() => screen.getByTestId('tercero-clasif-luz'));
    await waitFor(() => expect(screen.getByTestId('tercero-clasif-luz-titulo').props.children).toBe('★ Suministros › Luz'));
    expect(screen.getByTestId('tercero-clasif-luz-valor').props.children).toBe('Principal · Desactivada');
    expect(screen.getByTestId('tercero-clasif-vie-valor').props.children).toBe('Desactivada');
    expect(screen.queryByTestId('tercero-clasif-pro-valor')).toBeNull();
  });

  test('C3 / U-06: tocar otra activa la hace principal al momento y envía la orden con `principal` (M-CJ-13)', async () => {
    let soltar: (v: unknown) => void = () => undefined;
    const contratos = montarFicha({ anadirClasificacion: jest.fn(() => new Promise((r) => { soltar = r; })) });
    await waitFor(() => screen.getByTestId('tercero-clasif-pro'));
    await pulsar('tercero-clasif-pro');
    expect(screen.getByTestId('tercero-clasif-pro-valor').props.children).toBe('Principal');            // optimista (VP-1)
    await pulsar('tercero-clasif-pro');                                                               // doble pulsación
    await pulsar('tercero-clasif-luz');                                                               // otra elegible en vuelo
    expect(contratos.anadirClasificacion).toHaveBeenCalledTimes(1);
    expect(contratos.anadirClasificacion).toHaveBeenCalledWith(T_CARLOS, { intencion_id: expect.any(String), row_version_esperada: 4, anadir: [], principal: 'pro' });
    await act(async () => soltar(ok({ tercero: ficha().tercero, idempotente: false })));
  });

  test('U-06: rechazo definitivo → se revierte la principal optimista (M-CJ-14)', async () => {
    montarFicha({ anadirClasificacion: jest.fn(async () => rechazo('ENTRADA_INVALIDA', 'Revisa los datos.')) });
    await waitFor(() => screen.getByTestId('tercero-clasif-pro'));
    await pulsar('tercero-clasif-pro');
    await waitFor(() => screen.getByTestId('tercero-aviso'));
    expect(screen.getByTestId('tercero-clasif-luz-valor').props.children).toBe('Principal');
    expect(screen.queryByTestId('tercero-clasif-pro-valor')).toBeNull();
  });

  test('U-06: INDETERMINADO o conflicto de versión → se relee la ficha, sin reintentar (M-CJ-15)', async () => {
    for (const r of [indeterminado(), rechazo('VERSION_DESFASADA')]) {
      const contratos = montarFicha({ anadirClasificacion: jest.fn(async () => r) });
      await waitFor(() => screen.getByTestId('tercero-clasif-pro'));
      const lecturas = contratos.fichaTercero.mock.calls.length;
      await pulsar('tercero-clasif-pro');
      await waitFor(() => expect(contratos.fichaTercero.mock.calls.length).toBe(lecturas + 1));
      expect(contratos.anadirClasificacion).toHaveBeenCalledTimes(1);
      screen.unmount();
    }
  });

  test('U-12: CLASIFICACION_PRINCIPAL_NO_ELEGIBLE → relee y muestra el estado real', async () => {
    const contratos = montarFicha({ anadirClasificacion: jest.fn(async () => rechazo('CLASIFICACION_PRINCIPAL_NO_ELEGIBLE', 'Esa clasificación no puede ser la principal.')) });
    await waitFor(() => screen.getByTestId('tercero-clasif-pro'));
    await pulsar('tercero-clasif-pro');
    await waitFor(() => expect(contratos.fichaTercero).toHaveBeenCalledTimes(2));
    expect(screen.getByTestId('tercero-clasif-luz-valor').props.children).toBe('Principal');
  });

  test('P9 / U-12: tocar la principal o una no elegible (cadena inactiva) no envía nada (M-CJ-10)', async () => {
    const contratos = montarFicha();
    await waitFor(() => screen.getByTestId('tercero-clasif-luz'));
    await pulsar('tercero-clasif-luz');
    await pulsar('tercero-clasif-vie');
    expect(contratos.anadirClasificacion).not.toHaveBeenCalled();
  });

  test('AJ10 / U-10: una orden del árbol con éxito hace releer la ficha montada (M-CJ-09)', async () => {
    const contratos = montarFicha();
    await waitFor(() => screen.getByTestId('tercero-clasif-luz'));
    const lecturas = contratos.fichaTercero.mock.calls.length;
    await act(async () => invalidarSiProcede('OK'));
    await waitFor(() => expect(contratos.fichaTercero.mock.calls.length).toBe(lecturas + 1));
  });
});

// ================================================================== A1–A11 · Ajustes › Categorías (pantalla)
function clienteCatPantalla(o: Partial<Record<keyof ClienteApi, unknown>> = {}) {
  const base = clienteCategoriasStub(LISTA_CAT) as unknown as Record<string, unknown>;
  const conRv = (id: string, rv: number) => ({ tipo: 'OK', datos: { categoria: { ...LISTA_CAT.find((x) => x.id === id), row_version: rv }, idempotente: false, modificadas: [id] } });
  return {
    ...base,
    arbolCategorias: jest.fn(async () => ok({ categorias: LISTA_CAT })),
    crearCategoria: jest.fn(async (a: AltaCategoria) => ok({ categoria: { ...nodoCat({ id: a.id, nombre: a.nombre }) }, idempotente: false, modificadas: [a.id] })),
    viviendaCategoria: jest.fn(async (id: string, c: { row_version: number }) => conRv(id, c.row_version + 1)),
    moverCategoria: jest.fn(async (id: string, c: { row_version: number }) => conRv(id, c.row_version + 1)),
    renombrarCategoria: jest.fn(async (id: string, c: { row_version: number }) => conRv(id, c.row_version + 1)),
    usoCategoria: jest.fn(async (id: string) => (LISTA_CAT.some((x) => x.id === id) ? ok({ categoria_id: id, ambito: 'GASTO', efectos_activos: {} }) : rechazo('AGREGADO_NO_ENCONTRADO'))),
    ...o,
  } as unknown as jest.Mocked<ClienteApi>;
}
function montarCat(cliente: ClienteApi, al: Almacen = almacen()) {
  render(envolver(<CategoriasAjustesScreen cliente={cliente} nuevoId={nuevoId} onAtras={jest.fn()} onInmersiva={jest.fn()} almacen={al} />));
}

describe('A1–A11 · Categorías', () => {
  test('A1: solo «+» arriba para crear; abajo se queda «Editar orden»', async () => {
    montarCat(clienteCatPantalla());
    await waitFor(() => screen.getByTestId('fila-hogar'));
    expect(screen.queryByTestId('nueva-categoria')).toBeNull();
    expect(screen.getByTestId('editar-orden-abrir')).toBeTruthy();
    await pulsar('categorias-mas');
    expect(screen.getByTestId('nueva-categoria-pantalla')).toBeTruthy();
  });

  test('A3/A4 · U-05: con «Sí», el alta primero y la marca después con row_version 1; con Ingreso no hay vivienda (M-CJ-05)', async () => {
    const orden: string[] = [];
    const cl = clienteCatPantalla({
      crearCategoria: jest.fn(async (a: AltaCategoria) => { orden.push('ALTA'); return ok({ categoria: nodoCat({ id: a.id }), idempotente: false, modificadas: [] }); }),
      viviendaCategoria: jest.fn(async (id: string, c: unknown) => { orden.push(`VIV ${id} ${JSON.stringify(c)}`); return ok({ categoria: nodoCat({ id }), idempotente: false, modificadas: [] }); }),
    });
    const al = almacen();
    montarCat(cl, al);
    await waitFor(() => screen.getByTestId('fila-hogar'));
    await pulsar('categorias-mas');
    expect(screen.getByTestId('alta-vivienda-valor').props.children).toBe('No, sin asociación a viviendas');
    await escribir('alta-nombre', 'Fruterías');
    await pulsar('alta-ambito-INGRESO');
    expect(screen.queryByTestId('alta-vivienda')).toBeNull();
    await pulsar('alta-ambito-GASTO');
    await pulsar('alta-presupuesto-true');
    await pulsar('alta-vivienda');
    expect(screen.getByTestId('alta-vivienda-valor').props.children).toBe('Sí, asociada a viviendas');
    await pulsar('alta-crear');
    await waitFor(() => expect(orden).toHaveLength(2));
    expect(orden[0]).toBe('ALTA');
    expect(orden[1]).toMatch(/^VIV \S+ \{"row_version":1,"asociada_vivienda":true\}$/);
    expect(al.datos[CLAVE_ALTA_CATEGORIA]).toBeFalsy();
  });

  test('U-05: la marca falla → la categoría queda creada y se dice', async () => {
    montarCat(clienteCatPantalla({ viviendaCategoria: jest.fn(async () => rechazo('AMBITO_NO_ADMITE_VIVIENDA')) }));
    await waitFor(() => screen.getByTestId('fila-hogar'));
    await pulsar('categorias-mas');
    await escribir('alta-nombre', 'Fruterías');
    await pulsar('alta-ambito-GASTO');
    await pulsar('alta-presupuesto-true');
    await pulsar('alta-vivienda');
    await pulsar('alta-crear');
    await waitFor(() => screen.getByTestId('lista-aviso'));
    expect(screen.getByText(TEXTO_SIN_VIVIENDA)).toBeTruthy();
  });

  test('U-11 al abrir: alta confirmada y marca pendiente → relee por id, marca con la versión leída y nunca repite el alta (M-CJ-06)', async () => {
    const al = almacen({ [CLAVE_ALTA_CATEGORIA]: flujoV2({ ...ALTA, id: 'hogar', nombre: 'Hogar' }, true, 'ALTA_OK') });
    const cl = clienteCatPantalla();
    montarCat(cl, al);
    await waitFor(() => expect(cl.viviendaCategoria).toHaveBeenCalledWith('hogar', { row_version: 1, asociada_vivienda: true }));
    expect(cl.crearCategoria).not.toHaveBeenCalled();
  });

  test('U-11 al abrir: el alta no consta → se dice y SOLO la persona reintenta, con la misma petición (M-CJ-08)', async () => {
    const al = almacen({ [CLAVE_ALTA_CATEGORIA]: flujoV2(ALTA, false, 'ALTA_ENVIADA') });
    const cl = clienteCatPantalla();
    montarCat(cl, al);
    await waitFor(() => screen.getByTestId('alta-recuperar-reintentar'));
    expect(screen.getByText(TEXTO_ALTA_NO_CONSTA)).toBeTruthy();
    expect(cl.crearCategoria).not.toHaveBeenCalled();
    await pulsar('alta-recuperar-reintentar');
    await waitFor(() => expect(cl.crearCategoria).toHaveBeenCalledWith(ALTA));
  });

  test('A6/A9 · U-02 en pantalla: mover y renombrar en serie con la versión devuelta; el rechazo del segundo se dice en la hoja (M-CJ-02/03)', async () => {
    const cl = clienteCatPantalla({ renombrarCategoria: jest.fn(async () => rechazo('CATEGORIA_NOMBRE_DUPLICADO')) });
    montarCat(cl);
    await waitFor(() => screen.getByTestId('fila-hogar'));
    await pulsar('fila-hogar');
    await pulsar('fila-luz');
    await pulsar('detalle-editar');
    await escribir('editar-nombre', 'Agua');
    await pulsar('editar-ubicacion');
    await pulsar('mover-raiz');
    await pulsar('editar-guardar');
    await waitFor(() => screen.getByTestId('editar-resultado-pendiente'));
    expect(cl.moverCategoria).toHaveBeenCalledWith('luz', { row_version: 1, parent_id: null });
    expect(cl.renombrarCategoria).toHaveBeenCalledWith('luz', { row_version: 2, nombre: 'Agua' });
    expect(screen.getByTestId('editar-resultado-hecho').props.children).toBe('✓ La ubicación se ha actualizado.');
    expect(screen.getByTestId('editar-resultado-pendiente').props.children)
      .toBe('No se ha podido cambiar el nombre: ya hay una «Agua» activa en el nivel de arriba. Puedes corregirlo y volver a guardar.');
  });
});
