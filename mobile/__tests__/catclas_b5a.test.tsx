// ============================================================
// GAPTO MOBILE 2027
// Fichero: catclas_b5a.test.tsx
// Ruta: mobile/__tests__/catclas_b5a.test.tsx
// Descripción: F06 1217i B5-a · CAT-CLAS (contrato B5 v0.5 §3.3-§3.7 y §3.9) contra dobles en memoria, sin servidor:
//   O-B5-03 «Repetir» como comando nuevo con `flujo_origen` (casos a–g, M-B5-05/06/07, 18a/18b, 27), O-B5-05 literal «subclasificaciones»,
//   O-B5-06 retirada del paso de vivienda y flujos históricos intactos (M-B5-20a/b/c), O-B5-07 relectura al ganar el foco (M-B5-10),
//   O-B5-08 `positiveText` (PT-04), O-B5-09 recuento de clasificaciones activas (M-B5-11, 19a, 19b) y O-B5-14 (B0, B6). Cada test nombra el
//   mutante que lo discrimina (arnés scripts/mutantes/f06_catclas_jest.py, M-B5-xx).
// Versión: 0.1.0 (F06 1217i B5-a CAT-CLAS; sin ejecutar al escribirlo: la primera tirada es de la orden de ejecución del handoff)
//   0.1.1 (1217i SERIE-2): fs/path con tipos locales (TS2591 sin @types/node).
//   0.1.2 (1217r2 INTEG2, 17r-2): `leer` del doble captura el valor antes del retardo, para que la doble pulsacion discrimine M-B5-18b.
// ============================================================

import './tiempos_rn';
import { act, render, screen, waitFor } from '@testing-library/react-native';
import React from 'react';
import { AppState } from 'react-native';
import { SafeAreaProvider } from 'react-native-safe-area-context';

import type { ClienteApi } from '../src/api/cliente';
import type { ClasificacionTercero } from '../src/api/contratos';
import {
  contarClasificacionesActivas, TEXTO_RAMA_CLASIF, textoDentroActivas,
} from '../src/domain/clasificaciones';
import { ORDEN_PASOS, planEdicion, textoGuardadoAMedias } from '../src/domain/edicionSecuencial';
import { TercerosAjustesScreen } from '../src/screens/TercerosAjustesScreen';
import { TerceroFichaScreen } from '../src/screens/TerceroFichaScreen';
import { CLAVE_ALTA_CATEGORIA } from '../src/state/altaCategoriaRecuperable';
import {
  archivarHistorico, CLAVE_FLUJOS, ejecutable, limpiarFlujos, listarFlujos, marcarFlujo, registrarFlujo, repetirFlujo, restaurarFlujos,
  type EntradaFlujo,
} from '../src/state/flujosAltaCategoria';
import { ProveedorTema } from '../src/theme/tema';
import { clienteContratos, ficha, METRICAS, nuevoId, ok, rechazo, reiniciarIds, T_CARLOS } from './contratos_fixtures';

jest.mock('expo-font', () => ({ ...jest.requireActual('expo-font'), isLoaded: () => true }));

const envolver = (h: React.ReactNode) => <SafeAreaProvider initialMetrics={METRICAS}><ProveedorTema forzar="light">{h}</ProveedorTema></SafeAreaProvider>;
beforeEach(() => reiniciarIds());
// tsc sin @types/node: tipos locales (patron de apariencia_escala.test.tsx)
declare const __dirname: string;
const fs: { readFileSync(f: string, e: 'utf8'): string } = require('fs');
const path: { join(...p: string[]): string } = require('path');

const YO = 'http://api|Moisés';
type Almacen = { leer(k: string): Promise<string | null>; escribir(k: string, v: string): Promise<void> };
function almacen(inicial: Record<string, string> = {}, opciones: { fallaEscritura?: 'SIN_PERSISTIR' | 'PERSISTE_Y_FALLA'; fallaLectura?: boolean; retardoLectura?: number } = {}):
  Almacen & { datos: Record<string, string>; escrituras: number; opciones: typeof opciones } {
  const datos = { ...inicial };
  const a = {
    datos, escrituras: 0, opciones,
    leer: async (k: string) => {
      // El valor se captura ANTES del retardo (lectura obsoleta): sin la cola de exclusion, dos «Repetir» concurrentes
      // leen el mismo estado y las dos crean sustituto (M-B5-18b, 17r-2).
      const valor = datos[k] ?? null;
      if (a.opciones.retardoLectura) await new Promise((r) => setTimeout(r, a.opciones.retardoLectura));
      if (a.opciones.fallaLectura) throw new Error('lectura');
      return valor;
    },
    escribir: async (k: string, v: string) => {
      a.escrituras += 1;
      if (a.opciones.fallaEscritura === 'SIN_PERSISTIR') throw new Error('disco');
      datos[k] = v;
      if (a.opciones.fallaEscritura === 'PERSISTE_Y_FALLA') throw new Error('resultado indeterminado');
    },
  };
  return a;
}

const ALTA = { id: 'cat-1', nombre: 'Fruterías', parent_id: null, ambito: 'GASTO', presupuestable_default: true, icon_key: null };
const contenidoV2 = (id = 'cat-1') => ({
  version: 2, identidad: YO, flujo: id, pasos: { crear: `${id}:CREATE-M`, vivienda: null }, categoriaId: id,
  alta: { ...ALTA, id }, vivienda: true, viviendaInicial: false, rvSellada: 1, paso: 'ALTA_OK',
});
const detenido = (id = 'cat-1'): EntradaFlujo => ({ flujo_id: id, intencion_id: id, identidad: YO, estado: 'DETENIDO', contenido: contenidoV2(id) });
const secuencia = (...ids: string[]) => { let i = 0; return () => ids[Math.min(i++, ids.length - 1)]; };

// ================================================================== O-B5-03 · Repetir (§3.3)
describe('O-B5-03 · Repetir = comando nuevo con flujo_origen; el original queda SUSTITUIDO', () => {
  test('(e) crea flujo e intención NUEVOS, enlaza flujo_origen y deja el original SUSTITUIDO con sustituido_por (M-B5-05, M-B5-06, M-B5-07)', async () => {
    const al = almacen();
    await registrarFlujo(al, detenido());
    const r = await repetirFlujo(al, 'cat-1', YO, secuencia('cat-2'));
    expect(r.tipo).toBe('NUEVO');
    const todos = (await listarFlujos(al))!;
    const original = todos.find((x) => x.flujo_id === 'cat-1')!;
    const sustituto = todos.find((x) => x.flujo_id === 'cat-2')!;
    expect(sustituto.intencion_id).toBe('cat-2');                                         // M-B5-05: nunca el id sellado del original
    expect(sustituto.intencion_id).not.toBe(original.intencion_id);
    expect(sustituto.flujo_origen).toBe('cat-1');                                         // M-B5-06
    expect(original.estado).toBe('SUSTITUIDO');                                           // M-B5-07
    expect(original.sustituido_por).toBe('cat-2');
    expect((sustituto.contenido as { alta: { id: string } }).alta.id).toBe('cat-2');
    expect(todos.filter((x) => x.estado === 'ACTIVO' || x.estado === 'DETENIDO')).toHaveLength(1);   // un solo vivo
  });

  test('(c) reinicio después de persistir la sustitución: un registro nuevo sobre el mismo almacén conserva el enlace y «Repetir» abre el sustituto', async () => {
    const al = almacen();
    await registrarFlujo(al, detenido());
    await repetirFlujo(al, 'cat-1', YO, secuencia('cat-2'));
    const r = await repetirFlujo(al, 'cat-1', YO, secuencia('cat-3'));                    // sesión nueva: nada en memoria
    expect(r).toMatchObject({ tipo: 'ABRE_SUSTITUTO', sustituto: { flujo_id: 'cat-2' } });
    expect((await listarFlujos(al))!.some((x) => x.flujo_id === 'cat-3')).toBe(false);
  });

  test('(a) y (b) dos pulsaciones concurrentes de «Repetir» sobre el mismo original: un solo sustituto vivo (M-B5-18b)', async () => {
    const al = almacen({}, { retardoLectura: 15 });
    await registrarFlujo(al, detenido());
    const ids = secuencia('cat-2', 'cat-3');
    const [r1, r2] = await Promise.all([repetirFlujo(al, 'cat-1', YO, ids), repetirFlujo(al, 'cat-1', YO, ids)]);
    expect([r1.tipo, r2.tipo].sort()).toEqual(['ABRE_SUSTITUTO', 'NUEVO']);
    const vivos = (await listarFlujos(al))!.filter((x) => x.estado === 'ACTIVO');
    expect(vivos).toHaveLength(1);
    expect((await listarFlujos(al))!.filter((x) => x.flujo_origen === 'cat-1')).toHaveLength(1);
  });

  test('(b) la sustitución es UNA sola escritura del registro completo (M-B5-18a)', async () => {
    const al = almacen();
    await registrarFlujo(al, detenido());
    const antes = al.escrituras;
    await repetirFlujo(al, 'cat-1', YO, secuencia('cat-2'));
    expect(al.escrituras - antes).toBe(1);
  });

  test('(d) fallo de persistencia confirmado sin persistir: estado intacto e informe (no hay sustituto)', async () => {
    const al = almacen();
    await registrarFlujo(al, detenido());
    al.opciones.fallaEscritura = 'SIN_PERSISTIR';
    const antes = al.datos[CLAVE_FLUJOS];
    expect(await repetirFlujo(al, 'cat-1', YO, secuencia('cat-2'))).toEqual({ tipo: 'FALLO_SIN_PERSISTENCIA' });
    expect(al.datos[CLAVE_FLUJOS]).toBe(antes);
  });

  test('(f) un SUSTITUIDO nunca se reenvía ni se restaura vivo; el sustituto sí (el comando sellado no se puede volver a ejecutar)', async () => {
    const al = almacen();
    await registrarFlujo(al, detenido());
    await repetirFlujo(al, 'cat-1', YO, secuencia('cat-2'));
    const todos = (await listarFlujos(al))!;
    expect(ejecutable(todos.find((x) => x.flujo_id === 'cat-1')!)).toBe(false);
    expect((await restaurarFlujos(al, YO)).map((x) => x.flujo_id)).toEqual(['cat-2']);
    expect(await repetirFlujo(al, 'cat-1', 'http://otro|Otro', secuencia('cat-9'))).toEqual({ tipo: 'NO_REPETIBLE', motivo: 'OTRA_IDENTIDAD' });
  });

  test('(g) persistencia indeterminada: el almacén falla DESPUÉS de guardar → se relee, no se crea otro sustituto (M-B5-27)', async () => {
    const al = almacen();
    await registrarFlujo(al, detenido());
    al.opciones.fallaEscritura = 'PERSISTE_Y_FALLA';
    const r1 = await repetirFlujo(al, 'cat-1', YO, secuencia('cat-2'));
    expect(r1).toMatchObject({ tipo: 'ABRE_SUSTITUTO', sustituto: { flujo_id: 'cat-2' } });    // persistencia confirmada por la relectura
    al.opciones.fallaEscritura = undefined;
    const r2 = await repetirFlujo(al, 'cat-1', YO, secuencia('cat-3'));
    expect(r2).toMatchObject({ tipo: 'ABRE_SUSTITUTO', sustituto: { flujo_id: 'cat-2' } });
    expect((await listarFlujos(al))!.some((x) => x.flujo_id === 'cat-3')).toBe(false);
  });

  test('(g) resultado indeterminado y relectura imposible: flujo BLOQUEADO para reconciliación, sin intencion_id nuevo (M-B5-27)', async () => {
    const al = almacen();
    await registrarFlujo(al, detenido());
    al.opciones.fallaEscritura = 'PERSISTE_Y_FALLA';
    al.opciones.fallaLectura = false;
    const leerReal = al.leer;
    let lecturas = 0;
    al.leer = async (k) => { lecturas += 1; if (lecturas >= 2) throw new Error('lectura'); return leerReal(k); };   // la 1.ª (decisión) pasa; la relectura falla
    const generados: string[] = [];
    const r = await repetirFlujo(al, 'cat-1', YO, () => { generados.push('cat-2'); return 'cat-2'; });
    expect(r).toEqual({ tipo: 'BLOQUEADO_RECONCILIACION' });
    expect(generados).toHaveLength(1);                                                       // no se pide otra identidad
    al.leer = async () => { throw new Error('lectura'); };
    expect(await repetirFlujo(al, 'cat-1', YO, () => { generados.push('cat-3'); return 'cat-3'; })).toEqual({ tipo: 'BLOQUEADO_RECONCILIACION' });
    expect(generados).toHaveLength(1);
  });
});

// ================================================================== O-B5-05 · literal «subclasificaciones»
describe('O-B5-05 (U-08) · textos de rama del contrato', () => {
  test('el botón y el aviso de rama dicen «subclasificaciones» (no «clasificaciones activas» de la lámina)', () => {
    expect(TEXTO_RAMA_CLASIF).toBe('Desactivar también todas sus subclasificaciones activas');
    expect(textoDentroActivas(1)).toContain('1 subclasificación activa');
    expect(textoDentroActivas(3)).toContain('3 subclasificaciones activas');
  });
});

// ================================================================== O-B5-06 · retirada del paso de vivienda (§3.4)
describe('O-B5-06 · retirada del 4.º paso y flujos históricos', () => {
  test('la secuencia es mover → renombrar → ámbito y la vivienda ya no es un paso (M-B5-20a)', () => {
    expect([...ORDEN_PASOS]).toEqual(['MOVER', 'RENOMBRAR', 'AMBITO']);
    const base = { parent_id: 'a', nombre: 'X', ambito: 'GASTO' };
    expect(planEdicion({ ...base, asociada_vivienda: false } as never, { ...base, asociada_vivienda: true } as never)).toEqual([]);
    const r = textoGuardadoAMedias({ estado: 'INDETERMINADO', hechos: ['MOVER'], enCurso: 'RENOMBRAR', faltan: ['AMBITO'], rowVersion: 2 }, {});
    expect(r.hecho).toBe('✓ La ubicación se ha actualizado.');
  });

  test('un flujo histórico (formato 0912K) sigue intacto después de restaurar, de sustituir OTRO flujo y de limpiar (M-B5-20b, M-B5-20c)', async () => {
    const v2 = JSON.stringify(contenidoV2('hist-1'));
    const al = almacen({ [CLAVE_ALTA_CATEGORIA]: v2 });
    expect(await archivarHistorico(al, contenidoV2('hist-1'))).toBe(true);
    await registrarFlujo(al, detenido('otro-1'));
    const historico = () => ((al.datos[CLAVE_FLUJOS] && JSON.parse(al.datos[CLAVE_FLUJOS]).flujos) as EntradaFlujo[]).find((x) => x.flujo_id === 'hist-1');
    const inicial = JSON.stringify(historico());

    expect((await restaurarFlujos(al, YO)).map((x) => x.flujo_id)).toEqual(['otro-1']);        // no se reanuda el histórico (M-B5-20b)
    expect(JSON.stringify(historico())).toBe(inicial);

    await repetirFlujo(al, 'otro-1', YO, secuencia('otro-2'));                                  // sustituir OTRO flujo
    expect(JSON.stringify(historico())).toBe(inicial);
    expect(await repetirFlujo(al, 'hist-1', YO, secuencia('x'))).toEqual({ tipo: 'NO_REPETIBLE', motivo: 'HISTORICO' });

    await marcarFlujo(al, 'otro-2', 'COMPLETADO');
    await limpiarFlujos(al);                                                                    // limpiar (M-B5-20c)
    expect(JSON.stringify(historico())).toBe(inicial);
    const ids = ((await listarFlujos(al)) ?? []).map((x) => x.flujo_id).sort();
    expect(ids).toEqual(['hist-1', 'otro-1']);                                                   // el SUSTITUIDO no se borra; el COMPLETADO sí
    expect(al.datos[CLAVE_ALTA_CATEGORIA]).toBe(v2);                                             // la clave v2 no se toca nunca
    expect(ejecutable(historico()!)).toBe(false);
  });
});

// ================================================================== O-B5-09 · recuento (§3.7)
const C = (id: string, enabled = true, padre: string | null = null): ClasificacionTercero => ({ clasificacion_id: id, nombre: id, enabled, padre_id: padre });
describe('O-B5-09 (B0) · recuento de clasificaciones efectivamente activas', () => {
  test('lista vacía → 0', () => { expect(contarClasificacionesActivas([])).toEqual({ tipo: 'NUMERO', n: 0 }); });
  test('lista no vacía con todas desactivadas → 0, no «sin dato» (M-B5-11, M-B5-19a)', () => {
    expect(contarClasificacionesActivas([C('a', false), C('b', false)])).toEqual({ tipo: 'NUMERO', n: 0 });
  });
  test('hija habilitada con un ancestro desactivado → no cuenta (M-B5-19b)', () => {
    expect(contarClasificacionesActivas([C('a', false), C('b', true, 'a'), C('c')])).toEqual({ tipo: 'NUMERO', n: 1 });
  });
  test('varios niveles de ancestros: se evalúa la cadena completa (M-B5-19b)', () => {
    expect(contarClasificacionesActivas([C('a'), C('b', true, 'a'), C('c', false, 'b'), C('d', true, 'c'), C('e', true, 'b')])).toEqual({ tipo: 'NUMERO', n: 3 });
  });
  test('error de lectura → sin número (neutro), nunca 0 (M-B5-11)', () => {
    expect(contarClasificacionesActivas(null)).toEqual({ tipo: 'NEUTRO', motivo: 'SIN_LECTURA' });
  });
  test('jerarquía no verificable (padre inexistente o ciclo) → sin número y con diagnóstico', () => {
    expect(contarClasificacionesActivas([C('a', true, 'no-existe')])).toMatchObject({ tipo: 'NEUTRO', motivo: 'JERARQUIA_NO_VERIFICABLE' });
    expect(contarClasificacionesActivas([C('a', true, 'b'), C('b', true, 'a')])).toMatchObject({ tipo: 'NEUTRO', motivo: 'JERARQUIA_NO_VERIFICABLE', diagnostico: expect.stringContaining('ciclo') });
  });
});

describe('O-B5-14 (B0) · la fila «Clasificaciones» de Ajustes › Terceros muestra el recuento', () => {
  const cliente = () => ({ listarTerceros: jest.fn(async () => ok({ terceros: [] })) }) as unknown as ClienteApi;
  const montar = (contratos: ReturnType<typeof clienteContratos>) =>
    render(envolver(<TercerosAjustesScreen cliente={cliente()} contratos={contratos} nuevoId={nuevoId} onAtras={jest.fn()} onInmersiva={jest.fn()} />));

  test('con una lectura correcta muestra N de las activas (M-B5-11)', async () => {
    montar(clienteContratos({ clasificacionesTercero: jest.fn(async () => ok({ clasificaciones: [C('a'), C('b', false), C('c', true, 'b')] })) }));
    await waitFor(() => expect(screen.getByTestId('ajter-clasificaciones-detalle').props.children).toBe('Tu forma de agrupar personas y empresas · 1 clasificación'));
  });
  test('con la lista de origen toda inactiva muestra 0 (M-B5-19a)', async () => {
    montar(clienteContratos({ clasificacionesTercero: jest.fn(async () => ok({ clasificaciones: [C('a', false)] })) }));
    await waitFor(() => expect(screen.getByTestId('ajter-clasificaciones-detalle').props.children).toContain('0 clasificaciones'));
  });
  test('si la lectura falla no hay número (M-B5-11)', async () => {
    const contratos = clienteContratos({ clasificacionesTercero: jest.fn(async () => rechazo('ERROR_INTERNO')) });
    montar(contratos);
    await waitFor(() => expect(contratos.clasificacionesTercero).toHaveBeenCalled());
    expect(screen.getByTestId('ajter-clasificaciones-detalle').props.children).toBe('Tu forma de agrupar personas y empresas');
  });
});

// ================================================================== O-B5-07 · relectura al ganar el foco (§3.5)
describe('O-B5-07 (U-10) · la ficha del tercero relee al ganar el foco', () => {
  test('AppState pasa a active con la ficha visible → nueva lectura (M-B5-10); otros estados no', async () => {
    let oyente: ((e: string) => void) | null = null;
    const remove = jest.fn();
    const espia = jest.spyOn(AppState, 'addEventListener').mockImplementation(((_: string, h: (e: string) => void) => { oyente = h; return { remove }; }) as never);
    const contratos = clienteContratos({
      clasificacionesTercero: jest.fn(async () => ok({ clasificaciones: [] })),
      fichaTercero: jest.fn(async () => ok(ficha())),
    });
    const { unmount } = render(envolver(<TerceroFichaScreen contratos={contratos} terceroId={T_CARLOS} nuevoId={nuevoId} onAtras={jest.fn()} />));
    await waitFor(() => expect(contratos.fichaTercero).toHaveBeenCalledTimes(1));
    await act(async () => oyente?.('background'));
    expect(contratos.fichaTercero).toHaveBeenCalledTimes(1);
    await act(async () => oyente?.('active'));
    await waitFor(() => expect(contratos.fichaTercero).toHaveBeenCalledTimes(2));
    unmount();
    expect(remove).toHaveBeenCalled();
    espia.mockRestore();
  });
});

// ================================================================== O-B5-08 · positiveText (PT-04)
describe('O-B5-08 (PT-04) · HojaEditarCategoria usa positiveText para el «✓ …» del guardado a medias', () => {
  test('el texto de lo hecho no usa textPrimary 600 y no queda el paso de vivienda en la hoja', () => {
    const fuente = fs.readFileSync(path.join(__dirname, '..', 'src', 'components', 'HojaEditarCategoria.tsx'), 'utf8');
    expect(fuente).toMatch(/testID="editar-resultado-hecho"[^\n]*c\.positiveText/);
    expect(fuente).not.toMatch(/editar-resultado-hecho"[^\n]*c\.textPrimary/);
    expect(fuente).not.toContain('editar-vivienda');
  });
});
