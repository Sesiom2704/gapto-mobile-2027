// ============================================================
// GAPTO MOBILE 2027
// Fichero: terceros_ficha_pestanas.test.tsx
// Ruta: mobile/__tests__/terceros_ficha_pestanas.test.tsx
// Descripción: Ficha de tercero con pestañas en Ajustes › Terceros (decisión 17bd; lámina 17bb v0.2, SHA-256 8234664d…920a). Cubre: selector General · Registros · Categorías · Clasificaciones (`Segmentado unaLinea`); pie fijo con solo «Guardar» únicamente en General y «Desactivar» al fondo de su contenido; tercero nuevo sin selector; cambios sin guardar conservados al cambiar de pestaña y señalados (punto ámbar y «Ir a General»), «¿Descartar cambios?» solo al salir; clasificaciones (lista con ★, «+ Añadir clasificación» solo añadir, ★ cambiable) y el riesgo VERSION_DESFASADA entre el row_version del tercero (sube con cada alta) y el de la lista que usa «Guardar». El doble del servidor aplica el control de versión como el real. Sin insignia de pendientes (el selector solo admite texto).
// Versión: 0.1.0 (F06 1220 TERC · decisión 17bd)
// Versión: 0.2.0 (F06 1220 INTEG11): TERC-18 reanclado: el selector `unaLinea` vive en components/FichaPestanas.tsx (componente común); la pantalla lo usa con testIDBase ajter-pestana.
// ============================================================

import './tiempos_rn';
import { act, fireEvent, render, screen, waitFor } from '@testing-library/react-native';
import React from 'react';
import { SafeAreaProvider } from 'react-native-safe-area-context';

import type { ClienteApi, Respuesta, Tercero } from '../src/api/cliente';
import type { ClienteContratos, FichaTercero } from '../src/api/contratos';
import {
  hayPestanas, mostrarNotaSinGuardar, mostrarPieGuardar, mostrarPuntoGeneral, pestanaEfectiva, PESTANAS_TERCERO,
} from '../src/domain/fichaTercero';
import { TercerosAjustesScreen } from '../src/screens/TercerosAjustesScreen';
import { ProveedorTema } from '../src/theme/tema';

jest.mock('expo-font', () => ({ ...jest.requireActual('expo-font'), isLoaded: () => true }));

const METRICAS = { frame: { x: 0, y: 0, width: 393, height: 852 }, insets: { top: 0, left: 0, right: 0, bottom: 0 } };
const ok = <T,>(datos: T) => ({ tipo: 'OK', datos }) as Respuesta<T>;
const rechazo = (codigo: string) => ({ tipo: 'RECHAZADO', codigo, mensaje: 'x' }) as Respuesta<never>;
const indeterminado = () => ({ tipo: 'INDETERMINADO', mensaje: 'x' }) as Respuesta<never>;
const pulsar = async (id: string) => act(async () => fireEvent.press(screen.getByTestId(id)));

const ID = 't-ana';
const CLASIFS = [
  { clasificacion_id: 'k1', nombre: 'Inquilinos', enabled: true, padre_id: null },
  { clasificacion_id: 'k2', nombre: 'Proveedores', enabled: true, padre_id: null },
  { clasificacion_id: 'k3', nombre: 'Gestoría', enabled: true, padre_id: null },
];

/** Servidor en memoria: UN row_version por tercero, que sube con cada escritura (alta de clasificación, cambio de ★, edición). */
function montarServidor(opciones: { clasifs?: { id: string; principal: boolean }[]; enabled?: boolean } = {}) {
  const st = {
    rv: 4, nombre: 'Ana Prueba', enabled: opciones.enabled ?? true,
    asign: opciones.clasifs ?? [{ id: 'k1', principal: true }],
  };
  const tercero = (): Tercero => ({ id: ID, nombre: st.nombre, naturaleza: 'PERSONA', enabled: st.enabled, row_version: st.rv });
  const cliente = {
    listarTerceros: jest.fn(async () => ok({ terceros: [tercero()] })),
    candidatosTercero: jest.fn(async () => ok({ terceros: [] })),
    altaTercero: jest.fn(async (c: { id: string; nombre: string }) => ok({ tercero: { ...tercero(), id: c.id, nombre: c.nombre, row_version: 1 }, idempotente: false })),
    editarTercero: jest.fn(async (_id: string, c: { row_version: number; nombre: string }) => {
      if (c.row_version !== st.rv) return rechazo('VERSION_DESFASADA');
      st.nombre = c.nombre; st.rv += 1;
      return ok({ tercero: tercero(), idempotente: false });
    }),
    desactivarTercero: jest.fn(async (_id: string, rv: number) => {
      if (rv !== st.rv) return rechazo('VERSION_DESFASADA');
      st.enabled = false; st.rv += 1;
      return ok({ tercero: tercero(), idempotente: false });
    }),
    reactivarTercero: jest.fn(),
    afinidadesTercero: jest.fn(async () => ok({ guardadas: [], segun_historial: [], total_registros: 0, tipo: 'GASTO' })),
    pendienteCon: jest.fn(async () => ok(null)),
  } as unknown as ClienteApi & Record<string, jest.Mock>;
  const ficha = (): FichaTercero => ({
    tercero: tercero(), roles: [], uso: [],
    clasificaciones: st.asign.map((a) => ({ clasificacion_id: a.id, nombre: CLASIFS.find((k) => k.clasificacion_id === a.id)!.nombre, principal: a.principal, enabled: true })),
  });
  const contratos = {
    fichaTercero: jest.fn(async () => ok(ficha())),
    clasificacionesTercero: jest.fn(async () => ok({ clasificaciones: CLASIFS })),
    anadirClasificacion: jest.fn(async (_id: string, c: { row_version_esperada: number; anadir: string[]; principal?: string }) => {
      if (c.row_version_esperada !== st.rv) return rechazo('VERSION_DESFASADA');
      for (const k of c.anadir) if (!st.asign.some((a) => a.id === k)) st.asign.push({ id: k, principal: false });
      if (c.principal) st.asign = st.asign.map((a) => ({ ...a, principal: a.id === c.principal }));
      st.rv += 1;
      return ok({ tercero: tercero(), idempotente: false });
    }),
    anadirRoles: jest.fn(async () => ok({})),
  } as unknown as jest.Mocked<ClienteContratos>;
  return { st, cliente, contratos };
}

async function abrir(s: ReturnType<typeof montarServidor>, pestana: 'GENERAL' | 'REGISTROS' | 'CATEGORIAS' | 'CLASIFICACIONES' = 'GENERAL') {
  let n = 0;
  const onCambios = jest.fn();
  render(
    <SafeAreaProvider initialMetrics={METRICAS}><ProveedorTema forzar="light">
      <TercerosAjustesScreen cliente={s.cliente} contratos={s.contratos} nuevoId={() => `id-${++n}`} onAtras={jest.fn()} onInmersiva={jest.fn()}
        onCambiosSinGuardar={onCambios} onVerRegistros={jest.fn()} />
    </ProveedorTema></SafeAreaProvider>,
  );
  await waitFor(() => screen.getByTestId(`ajter-fila-${ID}`));
  await pulsar(`ajter-fila-${ID}`);
  if (pestana !== 'GENERAL') await pulsar(`ajter-pestana-${pestana}`);
  return { onCambios };
}

// ------------------------------------------------------------------ dominio puro
test('dominio: pestañas, pie solo en General, nuevo sin selector, punto y nota solo con cambios fuera de General', () => {
  expect(PESTANAS_TERCERO.map((x) => x.etiqueta)).toEqual(['General', 'Registros', 'Categorías', 'Clasificaciones']);
  expect(mostrarPieGuardar('GENERAL', false)).toBe(true);
  expect(mostrarPieGuardar('GENERAL', true)).toBe(false);
  for (const p of ['REGISTROS', 'CATEGORIAS', 'CLASIFICACIONES'] as const) {
    expect(mostrarPieGuardar(p, false)).toBe(false);
    expect(mostrarPuntoGeneral(true, p)).toBe(true);
    expect(mostrarNotaSinGuardar(true, p)).toBe(true);
    expect(mostrarPuntoGeneral(false, p)).toBe(false);
    expect(pestanaEfectiva(p, true)).toBe('GENERAL');
    expect(pestanaEfectiva(p, false)).toBe(p);
  }
  expect(mostrarPuntoGeneral(true, 'GENERAL')).toBe(false);
  expect(mostrarNotaSinGuardar(true, 'GENERAL')).toBe(false);
  expect(hayPestanas(true)).toBe(false);
  expect(hayPestanas(false)).toBe(true);
});

// ------------------------------------------------------------------ pestañas y pie
test('TERC-1: la ficha abre en General con las cuatro pestañas, pie con solo «Guardar» y «Desactivar» al fondo del contenido', async () => {
  const s = montarServidor();
  await abrir(s);
  for (const p of ['GENERAL', 'REGISTROS', 'CATEGORIAS', 'CLASIFICACIONES']) expect(screen.getByTestId(`ajter-pestana-${p}`)).toBeTruthy();
  expect(screen.getByTestId('ajter-pestana-GENERAL').props.accessibilityState.selected).toBe(true);
  expect(screen.getByTestId('ajter-nombre').props.value).toBe('Ana Prueba');
  expect(screen.getByTestId('ajter-pie')).toBeTruthy();
  expect(screen.getByTestId('ajter-guardar')).toBeTruthy();
  expect(screen.getByTestId('ajter-desactivar')).toBeTruthy();
  expect(screen.queryByTestId('ajter-habituales')).toBeNull();
});

test('TERC-2: «Guardar» (pie) solo existe en General; Registros, Categorías y Clasificaciones no tienen pie', async () => {
  const s = montarServidor();
  await abrir(s);
  await pulsar('ajter-pestana-REGISTROS');
  expect(screen.queryByTestId('ajter-pie')).toBeNull();
  expect(screen.queryByTestId('ajter-guardar')).toBeNull();
  expect(screen.queryByTestId('ajter-desactivar')).toBeNull();
  expect(screen.getByTestId('ajter-uso-texto')).toBeTruthy();
  await pulsar('ajter-pestana-CATEGORIAS');
  await waitFor(() => screen.getByTestId('ajter-habituales'));
  expect(screen.queryByTestId('ajter-pie')).toBeNull();
  await pulsar('ajter-pestana-CLASIFICACIONES');
  expect(screen.queryByTestId('ajter-pie')).toBeNull();
  await pulsar('ajter-pestana-GENERAL');
  expect(screen.getByTestId('ajter-pie')).toBeTruthy();
});

test('TERC-3: tercero nuevo = solo General, sin selector, con la nota; las pestañas aparecen al guardar', async () => {
  const s = montarServidor();
  let n = 0;
  render(<SafeAreaProvider initialMetrics={METRICAS}><ProveedorTema forzar="light">
    <TercerosAjustesScreen cliente={s.cliente} contratos={s.contratos} nuevoId={() => `id-${++n}`} onAtras={jest.fn()} onInmersiva={jest.fn()} />
  </ProveedorTema></SafeAreaProvider>);
  await waitFor(() => screen.getByTestId('ajter-nuevo'));
  await pulsar('ajter-nuevo');
  expect(screen.queryByTestId('ajter-pestana-GENERAL')).toBeNull();
  expect(screen.queryByTestId('ajter-pestana-CLASIFICACIONES')).toBeNull();
  expect(screen.getByTestId('ajter-nuevo-nota')).toBeTruthy();
  expect(screen.getByTestId('ajter-guardar')).toBeTruthy();
  expect(screen.queryByTestId('ajter-desactivar')).toBeNull();
  fireEvent.changeText(screen.getByTestId('ajter-nombre'), 'Berta Nueva');
  await pulsar('ajter-guardar');
  expect(s.cliente.altaTercero).toHaveBeenCalledWith({ id: 'id-1', nombre: 'Berta Nueva', naturaleza: null });
  expect(s.contratos.fichaTercero).not.toHaveBeenCalled();          // nada que consultar de un tercero sin guardar
});

// ------------------------------------------------------------------ cambios sin guardar
test('TERC-4: cambiar de pestaña conserva lo tecleado y lo señala (punto y «Ir a General»); no pregunta', async () => {
  const s = montarServidor();
  await abrir(s);
  expect(screen.queryByTestId('ajter-pestana-punto', { includeHiddenElements: true })).toBeNull();
  fireEvent.changeText(screen.getByTestId('ajter-nombre'), 'Ana Prueba Gómez');
  expect(screen.queryByTestId('ajter-pestana-punto', { includeHiddenElements: true })).toBeNull();        // en General no hace falta señalarlo
  expect(screen.queryByTestId('ajter-sin-guardar')).toBeNull();
  await pulsar('ajter-pestana-CATEGORIAS');
  expect(screen.queryByTestId('descartar-cambios')).toBeNull();           // cambiar de pestaña NO pregunta
  expect(screen.getByTestId('ajter-pestana-punto', { includeHiddenElements: true })).toBeTruthy();   // decorativo: oculto a accesibilidad
  expect(screen.getByTestId('ajter-sin-guardar')).toBeTruthy();
  await pulsar('ajter-pestana-REGISTROS');
  expect(screen.getByTestId('ajter-sin-guardar')).toBeTruthy();
  await pulsar('ajter-ir-general');
  expect(screen.getByTestId('ajter-nombre').props.value).toBe('Ana Prueba Gómez');   // conservado
  expect(screen.queryByTestId('ajter-pestana-punto', { includeHiddenElements: true })).toBeNull();
});

test('TERC-5: sin cambios no hay punto ni nota; «¿Descartar cambios?» solo al salir con cambios, desde cualquier pestaña', async () => {
  const s = montarServidor();
  await abrir(s, 'CATEGORIAS');
  expect(screen.queryByTestId('ajter-sin-guardar')).toBeNull();
  await pulsar('ajter-pestana-GENERAL');
  fireEvent.changeText(screen.getByTestId('ajter-nombre'), 'Otro');
  await pulsar('ajter-pestana-REGISTROS');
  await pulsar('ajter-cancelar');
  expect(screen.getByTestId('descartar-cambios')).toBeTruthy();
  expect(screen.getByTestId('ajter-form')).toBeTruthy();                  // aún no ha salido
});

test('TERC-6: salir sin cambios no pregunta', async () => {
  const s = montarServidor();
  await abrir(s);
  await pulsar('ajter-pestana-CLASIFICACIONES');
  await pulsar('ajter-cancelar');
  expect(screen.queryByTestId('descartar-cambios')).toBeNull();
  expect(screen.getByTestId('pantalla-terceros')).toBeTruthy();
});

// ------------------------------------------------------------------ clasificaciones
test('TERC-7: Clasificaciones lista las del tercero con ★ y «Principal»; sin «Quitar»; carga la ficha solo al abrir la pestaña', async () => {
  const s = montarServidor({ clasifs: [{ id: 'k1', principal: true }, { id: 'k2', principal: false }] });
  await abrir(s);
  expect(s.contratos.fichaTercero).not.toHaveBeenCalled();
  await pulsar('ajter-pestana-CLASIFICACIONES');
  await waitFor(() => screen.getByTestId('tercero-etiquetas'));
  expect(s.contratos.fichaTercero).toHaveBeenCalledWith(ID);
  expect(screen.getByTestId('tercero-clasif-k1-titulo').props.children).toContain('★ ');
  expect(screen.getByTestId('tercero-clasif-k1-valor').props.children).toBe('Principal');
  expect(screen.getByTestId('tercero-clasif-k2-titulo').props.children).not.toContain('★');
  expect(screen.getByTestId('ajter-anadir-clasificacion')).toBeTruthy();
  expect(screen.queryByText('Quitar')).toBeNull();
  expect(screen.getByTestId('ajter-clasif-nota')).toBeTruthy();
});

test('TERC-8: «+ Añadir clasificación» abre la hoja con las ya asignadas bloqueadas y solo añade; guarda al añadir', async () => {
  const s = montarServidor();
  await abrir(s, 'CLASIFICACIONES');
  await waitFor(() => screen.getByTestId('ajter-anadir-clasificacion'));
  await pulsar('ajter-anadir-clasificacion');
  await waitFor(() => screen.getByTestId('tercero-clasificacion-k2'));
  expect(screen.getByTestId('tercero-clasificacion-k1-tiene')).toBeTruthy();       // «Ya la tiene»
  expect(screen.getByTestId('tercero-clasificacion-k1').props.accessibilityState.disabled).toBe(true);
  await pulsar('tercero-clasificacion-k2');
  await pulsar('tercero-clasificacion-guardar');
  await waitFor(() => expect(s.contratos.anadirClasificacion).toHaveBeenCalledTimes(1));
  expect(s.contratos.anadirClasificacion).toHaveBeenCalledWith(ID, { intencion_id: 'id-1', row_version_esperada: 4, anadir: ['k2'] });
  await waitFor(() => expect(screen.queryByTestId('tercero-clasificacion')).toBeNull());          // la hoja se cierra
  await waitFor(() => screen.getByTestId('tercero-clasif-k2'));                                     // y la etiqueta aparece (ficha releída)
});

test('TERC-9: tocar otra etiqueta la hace ★ principal; tocar la principal no hace nada', async () => {
  const s = montarServidor({ clasifs: [{ id: 'k1', principal: true }, { id: 'k2', principal: false }] });
  await abrir(s, 'CLASIFICACIONES');
  await waitFor(() => screen.getByTestId('tercero-clasif-k2'));
  await pulsar('tercero-clasif-k1');
  expect(s.contratos.anadirClasificacion).not.toHaveBeenCalled();
  await pulsar('tercero-clasif-k2');
  await waitFor(() => expect(s.contratos.anadirClasificacion).toHaveBeenCalledWith(ID, expect.objectContaining({ row_version_esperada: 4, anadir: [], principal: 'k2' })));
  await waitFor(() => expect(screen.getByTestId('tercero-clasif-k2-titulo').props.children).toContain('★ '));
  expect(screen.getByTestId('tercero-clasif-k1-titulo').props.children).not.toContain('★');
});

// ------------------------------------------------------------------ riesgo VERSION_DESFASADA
test('TERC-10: tras añadir una clasificación (sube el row_version del tercero), «Guardar» de General usa la versión NUEVA y lo tecleado no se pisa', async () => {
  const s = montarServidor();
  await abrir(s);
  fireEvent.changeText(screen.getByTestId('ajter-nombre'), 'Ana Prueba Gómez');
  await pulsar('ajter-pestana-CLASIFICACIONES');
  await waitFor(() => screen.getByTestId('ajter-anadir-clasificacion'));
  await pulsar('ajter-anadir-clasificacion');
  await waitFor(() => screen.getByTestId('tercero-clasificacion-k3'));
  await pulsar('tercero-clasificacion-k3');
  await pulsar('tercero-clasificacion-guardar');
  await waitFor(() => expect(s.st.rv).toBe(5));                                     // el alta subió la versión
  await waitFor(() => expect(screen.queryByTestId('tercero-clasificacion')).toBeNull());
  await pulsar('ajter-ir-general');
  expect(screen.getByTestId('ajter-nombre').props.value).toBe('Ana Prueba Gómez');  // no se pisó
  await pulsar('ajter-guardar');
  await waitFor(() => expect(s.cliente.editarTercero).toHaveBeenCalledTimes(1));
  expect(s.cliente.editarTercero).toHaveBeenCalledWith(ID, { row_version: 5, nombre: 'Ana Prueba Gómez', naturaleza: 'PERSONA' });   // NO la 4 vieja
  expect(s.st.nombre).toBe('Ana Prueba Gómez');
});

test('TERC-11: lo mismo tras cambiar la ★ principal', async () => {
  const s = montarServidor({ clasifs: [{ id: 'k1', principal: true }, { id: 'k2', principal: false }] });
  await abrir(s);
  fireEvent.changeText(screen.getByTestId('ajter-nombre'), 'Ana P.');
  await pulsar('ajter-pestana-CLASIFICACIONES');
  await waitFor(() => screen.getByTestId('tercero-clasif-k2'));
  await pulsar('tercero-clasif-k2');
  await waitFor(() => expect(s.st.rv).toBe(5));
  await waitFor(() => expect(screen.getByTestId('tercero-clasif-k2-titulo').props.children).toContain('★ '));
  await pulsar('ajter-ir-general');
  await pulsar('ajter-guardar');
  await waitFor(() => expect(s.cliente.editarTercero).toHaveBeenCalledWith(ID, expect.objectContaining({ row_version: 5, nombre: 'Ana P.' })));
});

test('TERC-12: VERSION_DESFASADA al añadir (otra sesión cambió el tercero): relee, avisa, NO reintenta solo; la siguiente pulsación ya usa la versión nueva', async () => {
  const s = montarServidor();
  await abrir(s, 'CLASIFICACIONES');
  await waitFor(() => screen.getByTestId('ajter-anadir-clasificacion'));
  await pulsar('ajter-anadir-clasificacion');
  await waitFor(() => screen.getByTestId('tercero-clasificacion-k2'));
  s.st.rv = 7;                                                                       // otra sesión lo cambió
  await pulsar('tercero-clasificacion-k2');
  await pulsar('tercero-clasificacion-guardar');
  await waitFor(() => expect(s.contratos.anadirClasificacion).toHaveBeenCalledTimes(1));
  await waitFor(() => expect(s.contratos.fichaTercero.mock.calls.length).toBeGreaterThanOrEqual(2));   // relectura
  expect(s.contratos.anadirClasificacion).toHaveBeenCalledTimes(1);                  // sin reintento automático
  expect(screen.getByTestId('tercero-clasificacion')).toBeTruthy();                  // la hoja sigue abierta con el aviso
  await waitFor(() => screen.getByTestId('tercero-aviso'));
  await pulsar('tercero-clasificacion-guardar');
  await waitFor(() => expect(s.contratos.anadirClasificacion).toHaveBeenCalledTimes(2));
  expect(s.contratos.anadirClasificacion.mock.calls[1][1]).toMatchObject({ row_version_esperada: 7, anadir: ['k2'] });
  await waitFor(() => expect(screen.queryByTestId('tercero-clasificacion')).toBeNull());
  expect(s.st.asign.map((a) => a.id)).toEqual(['k1', 'k2']);
});

test('TERC-13: INDETERMINADO al añadir: avisa y relee; la hoja no se cierra', async () => {
  const s = montarServidor();
  s.contratos.anadirClasificacion.mockImplementationOnce(async () => indeterminado());
  await abrir(s, 'CLASIFICACIONES');
  await waitFor(() => screen.getByTestId('ajter-anadir-clasificacion'));
  await pulsar('ajter-anadir-clasificacion');
  await waitFor(() => screen.getByTestId('tercero-clasificacion-k2'));
  await pulsar('tercero-clasificacion-k2');
  await pulsar('tercero-clasificacion-guardar');
  await waitFor(() => expect(screen.getByTestId('tercero-aviso')).toBeTruthy());
  expect(screen.getByTestId('tercero-clasificacion')).toBeTruthy();
});

test('TERC-14: «Guardar» de General sin alta previa sigue usando la versión de la lista (no cambia el flujo normal) y VERSION_DESFASADA propia recarga', async () => {
  const s = montarServidor();
  await abrir(s);
  s.st.rv = 9;                                                                       // otra sesión
  fireEvent.changeText(screen.getByTestId('ajter-nombre'), 'Ana X');
  await pulsar('ajter-guardar');
  await waitFor(() => expect(s.cliente.editarTercero).toHaveBeenCalledWith(ID, expect.objectContaining({ row_version: 4 })));
  await waitFor(() => screen.getByTestId('ajter-aviso'));
  expect(s.cliente.editarTercero).toHaveBeenCalledTimes(1);
});

test('TERC-15: un VERSION_DESFASADA de «Guardar» con la pestaña Clasificaciones ya abierta relee también la ficha de clasificaciones', async () => {
  const s = montarServidor();
  await abrir(s, 'CLASIFICACIONES');
  await waitFor(() => screen.getByTestId('ajter-anadir-clasificacion'));
  const antes = s.contratos.fichaTercero.mock.calls.length;
  await pulsar('ajter-pestana-GENERAL');
  s.st.rv = 9;                                                                       // otra sesión
  fireEvent.changeText(screen.getByTestId('ajter-nombre'), 'Ana Y');
  await pulsar('ajter-guardar');
  await waitFor(() => expect(s.contratos.fichaTercero.mock.calls.length).toBeGreaterThan(antes));
});

test('TERC-16: mientras se escribe una clasificación, «Guardar» de General no sale (evita mandar una versión vieja)', async () => {
  const s = montarServidor();
  let soltar: () => void = () => undefined;
  const lenta = new Promise<void>((r) => { soltar = r; });
  const real = s.contratos.anadirClasificacion.getMockImplementation()!;
  s.contratos.anadirClasificacion.mockImplementationOnce(async (...a: unknown[]) => { await lenta; return (real as (...x: unknown[]) => Promise<unknown>)(...a) as never; });
  await abrir(s);
  fireEvent.changeText(screen.getByTestId('ajter-nombre'), 'Ana Z');
  await pulsar('ajter-pestana-CLASIFICACIONES');
  await waitFor(() => screen.getByTestId('ajter-anadir-clasificacion'));
  await pulsar('ajter-anadir-clasificacion');
  await waitFor(() => screen.getByTestId('tercero-clasificacion-k2'));
  await pulsar('tercero-clasificacion-k2');
  await pulsar('tercero-clasificacion-guardar');                                     // queda en vuelo
  await pulsar('tercero-clasificacion-cerrar');                                       // cierra la hoja sin esperar
  await pulsar('ajter-pestana-GENERAL');
  await pulsar('ajter-guardar');
  expect(s.cliente.editarTercero).not.toHaveBeenCalled();
  await act(async () => { soltar(); await lenta; });
  await waitFor(() => expect(s.st.rv).toBe(5));
  await pulsar('ajter-guardar');
  await waitFor(() => expect(s.cliente.editarTercero).toHaveBeenCalledWith(ID, expect.objectContaining({ row_version: 5, nombre: 'Ana Z' })));
});

test('TERC-17: al volver de «Registros de» se reabre la ficha en la pestaña Registros', async () => {
  const s = montarServidor();
  render(<SafeAreaProvider initialMetrics={METRICAS}><ProveedorTema forzar="light">
    <TercerosAjustesScreen cliente={s.cliente} contratos={s.contratos} nuevoId={() => 'x'} onAtras={jest.fn()} onInmersiva={jest.fn()} volverA={ID} onVerRegistros={jest.fn()} />
  </ProveedorTema></SafeAreaProvider>);
  await waitFor(() => screen.getByTestId('ajter-uso-texto'));
  expect(screen.getByTestId('ajter-pestana-REGISTROS').props.accessibilityState.selected).toBe(true);
});

declare const __dirname: string;
const fs: { readFileSync(f: string, e: 'utf8'): string } = require('fs');
const path: { join(...p: string[]): string } = require('path');

test('TERC-18: el selector de pestañas es el Segmentado `unaLinea` de Patrimonio y Deuda (17av), sin rejilla propia', () => {
  const t = fs.readFileSync(path.join(__dirname, '..', 'src/screens/TercerosAjustesScreen.tsx'), 'utf8');
  // INTEG11 (17bf): el selector pasa al componente común FichaPestanas, que sigue siendo el Segmentado `unaLinea`.
  expect(t).toMatch(/<SelectorPestanas<PestanaTercero> testIDBase="ajter-pestana"/);
  const comun = fs.readFileSync(path.join(__dirname, '..', 'src/components/FichaPestanas.tsx'), 'utf8');
  expect(comun).toMatch(/<Segmentado<T> [^>]*\bunaLinea\b[^>]*\bpestanas\b/);
  expect(t).not.toMatch(/PESTANAS_TERCERO[^\n]*(vertical|columns)/);
});
