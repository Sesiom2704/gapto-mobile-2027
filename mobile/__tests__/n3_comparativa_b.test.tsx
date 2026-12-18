// ============================================================
// GAPTO MOBILE 2027
// Fichero: n3_comparativa_b.test.tsx
// Ruta: mobile/__tests__/n3_comparativa_b.test.tsx
// Descripción: N3 D3 (CONTRATO_N3_D3_D5_v0.4 §2.3.2 y §7.1, tercer punto): comparación ANTES/DESPUÉS, con resolución
//   asíncrona, de cerrar una hoja MIENTRAS se guarda y volver a entrar, en `CuentasCapacidades` (30), `GuardarPlantilla`
//   (7) y una hoja de `HojasCategoria` (Renombrar, 8): éxito, rechazo e indeterminado; sin envío duplicado, sin perder la
//   recuperación y sin éxito ficticio.
//   - Los MISMOS bytes se ejecutan sobre B y sobre la punta. La única diferencia admitida es el control de cierre: el
//     botón aparte de B o el ✕ de la punta (`cerrarHoja`, que toca el que exista). El callback es el mismo (§2.2.1).
//   - Además de las aserciones, cada caso registra lo observado; con `GAPTO_N3_OBS` (ruta de un directorio) lo escribe en
//     `<caso>.json`, y la evidencia compara los ficheros de B y de la punta byte a byte.
// Versión: 0.1.0 (F06 UXF N3 D3–D5, CONTRATO_N3_D3_D5_v0.4 (d3d0d3cf…2a5a) + ADENDA_CONTRATO_N3_v0.4-A (fcdba7cd…d61b); rama t6-n3-d3d5, sin integrar)
// Versión: 0.2.0 (F06 0912K CAT-CLAS, lámina v0.6 A5/A6): «Renombrar» pasa por «Editar» (`detalle-editar`, `editar-nombre`, `editar-guardar`, ✕ `hoja-editar-cerrar`); misma comparativa: cerrar mientras se guarda, respuesta tardía, volver a entrar sin otra orden.
// Versión: 0.3.0 (F06 1217i B5-a CAT-CLAS, contrato B5 v0.5 O-B5-13: se DECLARA N1 (test que sostiene gate; WM 13.3), reescrito en 0912K sin declararlo. Sin cambio de contenido.)
// ============================================================

import './tiempos_rn';
import { act, fireEvent, render, screen } from '@testing-library/react-native';
import React, { useState } from 'react';
import { Pressable, Text, View } from 'react-native';
import { SafeAreaProvider } from 'react-native-safe-area-context';

import { Raiz } from '../App';
import type { CapacidadNodo, ClienteApi, CuentaCapacidades, Respuesta, ResultadoComandoCategoria } from '../src/api/cliente';
import { GuardarPlantilla, TEXTO_PLANTILLA_ERROR, TEXTO_PLANTILLA_GUARDADA } from '../src/components/GuardarPlantilla';
import type { CategoriaNodo } from '../src/domain/categoria';
import { TEXTO_VERSION_CUENTA } from '../src/domain/capacidades';
import { ProveedorTema } from '../src/theme/tema';

import { clienteCategoriasStub, LISTA, nodo } from './fixtures_categorias';

jest.mock('expo-font', () => ({ ...jest.requireActual('expo-font'), isLoaded: () => true }));

const fs: { mkdirSync(d: string, o: { recursive: boolean }): void; writeFileSync(f: string, t: string): void } = require('fs');
const path: { join(...p: string[]): string } = require('path');
function registrar(caso: string, obs: Record<string, unknown>) {
  const dir = process.env.GAPTO_N3_OBS;
  if (!dir) return;
  fs.mkdirSync(dir, { recursive: true });
  fs.writeFileSync(path.join(dir, `${caso}.json`), `${JSON.stringify(obs, null, 2)}\n`);
}

const METRICAS = { frame: { x: 0, y: 0, width: 393, height: 852 }, insets: { top: 59, left: 0, right: 0, bottom: 34 } };
const hay = (id: string) => screen.queryByTestId(id) !== null;
/** El control de cierre de la hoja: el ✕ de la punta o el botón aparte de B. El oráculo es el efecto. */
const cerrarHoja = async (punta: string, b: string) => {
  const el = screen.queryByTestId(punta) ?? screen.getByTestId(b);
  await act(async () => fireEvent.press(el));
};
const pulsar = async (id: string) => act(async () => fireEvent.press(screen.getByTestId(id)));
function diferida<T>() {
  let resolver!: (v: T) => void;
  const promesa = new Promise<T>((r) => {
    resolver = r;
  });
  return { promesa, resolver };
}
const ok = <T,>(datos: T) => ({ tipo: 'OK', datos }) as Respuesta<T>;
const asentar = async () => {
  for (let i = 0; i < 10; i++) await act(async () => undefined);
};

// ------------------------------------------------------------------ CuentasCapacidades (30)
const AHORRO = 'c0000000-0000-4000-8000-00000000000c';
const nodoCap = (codigo: string, permitidas: string[], editable: boolean): CapacidadNodo =>
  ({ codigo, etiqueta: codigo, efecto: codigo, permitida: permitidas.includes(codigo), editable }) as CapacidadNodo;
function cuenta(id: string, nombre: string, permitidas: string[], o: Partial<CuentaCapacidades> = {}): CuentaCapacidades {
  const registro = ['PAGAR_GASTO', 'RECIBIR_INGRESO', 'TRANSFERIR_SALIDA', 'TRANSFERIR_ENTRADA'];
  return {
    cuenta_id: id, nombre, estado: 'ACTIVA', row_version: 1, origen_v3: false, sin_configurar: !registro.some((k) => permitidas.includes(k)),
    capacidades: registro.map((k) => nodoCap(k, permitidas, true)), otras: ['COMPRA_TARJETA', 'DOMICILIAR'].map((k) => nodoCap(k, permitidas, false)), ...o,
  };
}
function clienteCap(respuesta: Promise<Respuesta<any>>) {
  let actual = cuenta(AHORRO, 'Ahorro', ['TRANSFERIR_SALIDA']);
  const cambiar = jest.fn(async () => {
    const r = await respuesta;
    if (r.tipo === 'OK') actual = (r.datos as { cuenta: CuentaCapacidades }).cuenta;
    return r;
  });
  const cliente = {
    ...clienteCategoriasStub([nodo({ id: 'trabajo', nombre: 'Trabajo', ambito: 'INGRESO' })]),
    registrarGastoPagado: jest.fn(), cuentasPago: jest.fn(async () => ok({ cuentas: [] })), gastoMes: jest.fn(async () => ({ tipo: 'INDETERMINADO', mensaje: '' })),
    cuentasElegibles: jest.fn(async (operacion: string) => ok({ operacion, cuentas: [] })),
    listarCapacidades: jest.fn(async () => ok({ cuentas: [actual], sin_configurar: 0 })),
    cuentasSinConfigurar: jest.fn(async () => ok({ sin_configurar: 0 })),
    detalleCapacidades: jest.fn(async () => ok(actual)),
    historialCapacidades: jest.fn(async () => ok({ entradas: [] })),
    impactoCapacidad: jest.fn(async () => ok({ plantillas: [], preferencias: [] })),
    cambiarCapacidad: cambiar,
  } as unknown as ClienteApi;
  return { cliente, cambiar };
}
async function abrirAhorro(cliente: ClienteApi) {
  render(
    <SafeAreaProvider initialMetrics={METRICAS}>
      <ProveedorTema forzar="light">
        <Raiz cliente={cliente} nuevoId={() => 'n0000000-0000-4000-8000-000000000001'} ahora={() => new Date(2026, 9, 12, 10)} />
      </ProveedorTema>
    </SafeAreaProvider>,
  );
  await asentar();
  await pulsar('tab-MAS');
  await pulsar('mas-ajustes');
  await pulsar('ajustes-cuentas');
  await pulsar(`cap-fila-${AHORRO}`);
  await screen.findByTestId('cap-registro');
}
const interruptor = () => screen.getByTestId('cap-RECIBIR_INGRESO-interruptor');

describe('[B=punta] CuentasCapacidades · cerrar la hoja mientras se guarda y volver a entrar', () => {
  const CASOS: [string, () => Respuesta<any>][] = [
    ['exito', () => ok({ cuenta: cuenta(AHORRO, 'Ahorro', ['TRANSFERIR_SALIDA', 'RECIBIR_INGRESO'], { row_version: 2 }), idempotente: false })],
    ['rechazo', () => ({ tipo: 'RECHAZADO', codigo: 'VERSION_DESFASADA', mensaje: 'x' }) as Respuesta<never>],
    ['indeterminado', () => ({ tipo: 'INDETERMINADO', mensaje: '' }) as Respuesta<never>],
  ];
  for (const [caso, respuesta] of CASOS) {
    test(`respuesta tardía: ${caso}`, async () => {
      const d = diferida<Respuesta<any>>();
      const { cliente, cambiar } = clienteCap(d.promesa);
      await abrirAhorro(cliente);
      await act(async () => fireEvent(interruptor(), 'valueChange', true));
      expect(hay('cap-hoja-activar')).toBe(true);
      await pulsar('cap-hoja-confirmar');
      await pulsar('cap-hoja-confirmar'); // doble toque mientras se guarda: una sola escritura
      expect(cambiar).toHaveBeenCalledTimes(1);
      await cerrarHoja('cap-hoja-activar-cerrar', 'cap-hoja-cancelar'); // en B también cierra con `ocupado`
      const trasCerrar = { hoja: hay('cap-hoja-activar'), interruptor: interruptor().props.value, deshabilitado: !!interruptor().props.disabled };
      await act(async () => d.resolver(respuesta()));
      await asentar();
      const trasRespuesta = {
        hoja: hay('cap-hoja-activar'), interruptor: interruptor().props.value, aviso: hay('cap-aviso') ? screen.getByTestId('cap-aviso').props.aviso?.texto ?? 'sí' : null,
        llamadas: cambiar.mock.calls.length,
      };
      if (caso === 'rechazo') expect(screen.getByText(TEXTO_VERSION_CUENTA, { exact: false })).toBeTruthy(); // recuperación de B
      // Volver a entrar: el gesto abre otra hoja y nada se envía solo.
      if (!interruptor().props.value) await act(async () => fireEvent(interruptor(), 'valueChange', true));
      const reentrada = { hoja: hay('cap-hoja-activar'), llamadas: cambiar.mock.calls.length };
      expect(trasRespuesta.llamadas).toBe(1);
      expect(reentrada.llamadas).toBe(1);
      if (caso === 'exito') expect(trasRespuesta.interruptor).toBe(true);
      else expect(trasRespuesta.interruptor).toBe(false); // sin éxito ficticio
      registrar(`capacidades_${caso}`, { trasCerrar, trasRespuesta, reentrada, llamadas: cambiar.mock.calls });
    });
  }
});

// ------------------------------------------------------------------ GuardarPlantilla (7)
const VALORES = { categoriaId: 'super', categoriaNombre: 'Supermercado', cuentaId: 'tarjeta', cuentaNombre: 'Tarjeta', presupuestable: null,
  terceroId: null, terceroNombre: null, contextoId: null, contextoNombre: null };
function clientePlantilla(alta: Promise<Respuesta<any>>) {
  const altaPlantilla = jest.fn(async () => alta);
  const cliente = {
    ...clienteCategoriasStub(),
    listarPlantillas: jest.fn(async () => ok({ acciones: [], plantillas: [] })),
    listarPreferencias: jest.fn(async () => ok({ tipos: { GASTO: 't-gasto', INGRESO: 't-ingreso' }, preferencias: [] })),
    altaPlantilla, altaAccion: jest.fn(async () => ok({})),
  } as unknown as ClienteApi;
  return { cliente, altaPlantilla };
}
function Anfitrion(p: { cliente: ClienteApi }) {
  const [abierta, setAbierta] = useState(true);
  const [cierres, setCierres] = useState(0);
  let n = 0;
  return (
    <View style={{ flex: 1 }}>
      <Text testID="anfitrion-cierres">{String(cierres)}</Text>
      <Pressable testID="anfitrion-reabrir" onPress={() => setAbierta(true)}><Text>Reabrir</Text></Pressable>
      {abierta ? (
        <GuardarPlantilla cliente={p.cliente} nuevoId={() => `p0000000-0000-4000-8000-${String(++n).padStart(12, '0')}`} tipo="GASTO" valores={VALORES}
          onCerrar={() => { setCierres((x) => x + 1); setAbierta(false); }} />
      ) : null}
    </View>
  );
}
describe('[B=punta] GuardarPlantilla · cerrar mientras se guarda y volver a entrar', () => {
  const CASOS: [string, () => Respuesta<any>][] = [
    ['exito', () => ok({ plantilla: { id: 'x' } })],
    ['rechazo', () => ({ tipo: 'RECHAZADO', codigo: 'OTRO', mensaje: 'x' }) as Respuesta<never>],
    ['indeterminado', () => ({ tipo: 'INDETERMINADO', mensaje: '' }) as Respuesta<never>],
  ];
  for (const [caso, respuesta] of CASOS) {
    test(`respuesta tardía: ${caso}`, async () => {
      const d = diferida<Respuesta<any>>();
      const { cliente, altaPlantilla } = clientePlantilla(d.promesa);
      render(<SafeAreaProvider initialMetrics={METRICAS}><ProveedorTema forzar="light"><Anfitrion cliente={cliente} /></ProveedorTema></SafeAreaProvider>);
      await asentar();
      fireEvent.changeText(screen.getByTestId('plantilla-nombre'), 'Súper');
      await pulsar('plantilla-guardar');
      await pulsar('plantilla-guardar'); // doble toque mientras se guarda
      expect(altaPlantilla).toHaveBeenCalledTimes(1);
      await cerrarHoja('guardar-plantilla-cerrar', 'plantilla-cerrar'); // en B también cierra con `ocupado`
      const trasCerrar = { hoja: hay('guardar-plantilla'), cierres: screen.getByTestId('anfitrion-cierres').props.children };
      await act(async () => d.resolver(respuesta()));
      await asentar();
      const trasRespuesta = { hoja: hay('guardar-plantilla'), ok: screen.queryByText(TEXTO_PLANTILLA_GUARDADA) !== null, error: screen.queryByText(TEXTO_PLANTILLA_ERROR) !== null };
      await pulsar('anfitrion-reabrir');
      await asentar();
      const reentrada = {
        hoja: hay('guardar-plantilla'), nombre: screen.getByTestId('plantilla-nombre').props.value,
        ok: screen.queryByText(TEXTO_PLANTILLA_GUARDADA) !== null, error: screen.queryByText(TEXTO_PLANTILLA_ERROR) !== null, llamadas: altaPlantilla.mock.calls.length,
      };
      expect(trasCerrar).toEqual({ hoja: false, cierres: '1' });
      expect(trasRespuesta).toEqual({ hoja: false, ok: false, error: false });
      expect(reentrada).toEqual({ hoja: true, nombre: '', ok: false, error: false, llamadas: 1 }); // sin éxito ficticio ni reenvío
      registrar(`plantilla_${caso}`, { trasCerrar, trasRespuesta, reentrada, llamadas: altaPlantilla.mock.calls });
    });
  }
});

// ------------------------------------------------------------------ HojasCategoria · Renombrar (8)
function okCat(n: CategoriaNodo): Respuesta<ResultadoComandoCategoria> {
  const { magnitudes: _m, capturable: _c, motivo_no_capturable: _mc, ...cat } = n;
  return { tipo: 'OK', datos: { categoria: cat, idempotente: false, modificadas: [n.id] } };
}
function clienteCat(respuesta: Promise<Respuesta<any>>) {
  const renombrar = jest.fn(async () => respuesta);
  const cliente = {
    ...clienteCategoriasStub(LISTA),
    arbolCategorias: jest.fn(async () => ({ tipo: 'OK', datos: { categorias: LISTA } })),
    registrarGastoPagado: jest.fn(async () => ({ tipo: 'INDETERMINADO', mensaje: '' })),
    cuentasPago: jest.fn(async () => ({ tipo: 'OK', datos: { cuentas: [] } })),
    gastoMes: jest.fn(async () => ({ tipo: 'INDETERMINADO', mensaje: '' })),
    renombrarCategoria: renombrar,
  } as unknown as ClienteApi;
  return { cliente, renombrar };
}
describe('[B=punta] HojasCategoria · Renombrar: cerrar mientras se guarda y volver a entrar', () => {
  const luz = LISTA.find((x) => x.id === 'luz')!;
  const CASOS: [string, () => Respuesta<any>][] = [
    ['exito', () => okCat({ ...luz, nombre: 'Electricidad', row_version: luz.row_version + 1 })],
    ['rechazo', () => ({ tipo: 'RECHAZADO', codigo: 'VERSION_DESFASADA', mensaje: 'x' }) as Respuesta<never>],
    ['indeterminado', () => ({ tipo: 'INDETERMINADO', mensaje: '' }) as Respuesta<never>],
  ];
  for (const [caso, respuesta] of CASOS) {
    test(`respuesta tardía: ${caso}`, async () => {
      const d = diferida<Respuesta<any>>();
      const { cliente, renombrar } = clienteCat(d.promesa);
      render(
        <SafeAreaProvider initialMetrics={METRICAS}>
          <ProveedorTema forzar="light">
            <Raiz cliente={cliente} nuevoId={() => 'c0000000-0000-4000-8000-000000000001'} ahora={() => new Date(2026, 8, 24)} />
          </ProveedorTema>
        </SafeAreaProvider>,
      );
      fireEvent.press(screen.getByTestId('tab-MAS'));
      fireEvent.press(screen.getByTestId('mas-ajustes'));
      fireEvent.press(screen.getByTestId('ajustes-categorias'));
      fireEvent.press(await screen.findByTestId('fila-hogar'));
      fireEvent.press(screen.getByTestId('fila-luz'));
      await screen.findByTestId('detalle-categoria');
      fireEvent.press(screen.getByTestId('detalle-editar'));
      fireEvent.changeText(screen.getByTestId('editar-nombre'), 'Electricidad');
      await pulsar('editar-guardar');
      await pulsar('editar-guardar'); // doble toque mientras se guarda
      expect(renombrar).toHaveBeenCalledTimes(1);
      await cerrarHoja('hoja-editar-cerrar', 'hoja-editar-cerrar');
      const trasCerrar = { hoja: hay('hoja-editar'), detalle: hay('detalle-categoria') };
      await act(async () => d.resolver(respuesta()));
      await asentar();
      const aviso = hay('detalle-aviso') ? 'sí' : null;
      const trasRespuesta = { hoja: hay('hoja-editar'), detalle: hay('detalle-categoria'), aviso, llamadas: renombrar.mock.calls.length };
      if (hay('detalle-editar')) fireEvent.press(screen.getByTestId('detalle-editar'));
      const reentrada = { hoja: hay('hoja-editar'), llamadas: renombrar.mock.calls.length };
      expect(trasCerrar.hoja).toBe(false);
      expect(trasRespuesta.llamadas).toBe(1);
      expect(reentrada.llamadas).toBe(1);
      registrar(`renombrar_${caso}`, { trasCerrar, trasRespuesta, reentrada, llamadas: renombrar.mock.calls });
    });
  }
});
