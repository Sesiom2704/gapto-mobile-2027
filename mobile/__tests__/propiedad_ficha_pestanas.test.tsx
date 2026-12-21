// ============================================================
// GAPTO MOBILE 2027
// Fichero: propiedad_ficha_pestanas.test.tsx
// Ruta: mobile/__tests__/propiedad_ficha_pestanas.test.tsx
// Descripción: Ficha de propiedad con pestañas (decisión 17bf; lámina 17be v0.1 bloque PROPIEDAD): selector Datos · Titularidad · Valor · Contratos con rol tablist; pie fijo «Guardar» solo en Datos y sin «Guardar» en la cabecera; cambios sin guardar de Datos conservados y señalados al cambiar de pestaña (punto con texto y «Ir a Datos»); «¿Descartar cambios?» solo al salir (Cancelar y atrás de Android); `row_version` compartida: tras un guardado parcial (valoración, reparto) el «Guardar» de Datos usa la versión NUEVA sin pisar lo tecleado, y VERSION_DESFASADA avisa antes de perder los cambios al recargar; pura: `vistaMasReciente`, `hayCambiosDatos` y las reglas de pie, punto y nota.
// Versión: 0.1.0 (F06 1220 PROP · decisión 17bf)
// Versión: 0.2.0 (F06 1221 CLI-17BU · decisión 17bu-5): el aviso de descarte tiene el formato de Nuevo gasto («¿Descartar los cambios de esta propiedad? …», «Seguir aquí» / «Salir»).
// ============================================================

import './tiempos_rn';
import { act, fireEvent, render, screen, waitFor } from '@testing-library/react-native';
import React from 'react';
import { BackHandler } from 'react-native';
import { SafeAreaProvider } from 'react-native-safe-area-context';

import type { ClienteApi, Respuesta } from '../src/api/cliente';
import type { ClientePropiedades, ResultadoPropiedad, VistaPropiedad } from '../src/api/propiedades';
import {
  hayCambiosDatos, hayPestanas, mostrarNotaSinGuardar, mostrarPieGuardar, mostrarPuntoDatos, pestanaEfectiva, PESTANAS_PROPIEDAD, vistaMasReciente,
} from '../src/domain/fichaPropiedad';
import { formDatosDe } from '../src/domain/propiedad';
import { PropiedadEditarScreen } from '../src/screens/PropiedadEditarScreen';
import { ProveedorTema } from '../src/theme/tema';

const HOY = '2026-11-06';
const AHORA = () => new Date(2026, 10, 6, 10);
const METRICAS = { frame: { x: 0, y: 0, width: 393, height: 852 }, insets: { top: 59, left: 0, right: 0, bottom: 34 } };
const ok = <T,>(datos: T) => ({ tipo: 'OK', datos }) as Respuesta<T>;

const VISTA: VistaPropiedad = {
  id: 'p1', nombre: 'Piso Ejemplo', enabled: true, row_version: 3, tipo_propiedad: 'VIVIENDA', fecha_adquisicion: '2023-10-15', superficie_m2: '72.40', superficie_construida_m2: null,
  habitaciones: 3, banos: null, tiene_garaje: null, tiene_trastero: null, referencia_catastral: null, incluir_en_rentabilidad: true, notas: null, fecha_consulta: HOY,
  titularidad: { modo: 'SOLO_MIA', desde: '2023-10-15', partes: [{ actor_id: 'yo', yo: true, tercero_id: null, nombre: null, porcentaje: '100.0000' }] },
  cambio_programado: null, valor_estimado: null, referencia_fiscal: null, valor_compra: null, cuota_segun_titularidad: null, valoraciones: [],
};

/** API simulada con `row_version` real: cada escritura sube la versión y devuelve la vista nueva; rechaza lo que no coincide. */
function api(inicial: VistaPropiedad = VISTA) {
  let v = inicial;
  const llamadas: { ruta: string; cuerpo: any }[] = [];
  let forzar: Respuesta<ResultadoPropiedad> | null = null;
  const escribir = (ruta: string, cuerpo: any, aplicar: () => VistaPropiedad): Respuesta<ResultadoPropiedad> => {
    llamadas.push({ ruta, cuerpo });
    if (forzar) { const r = forzar; forzar = null; return r; }
    if (cuerpo.row_version_esperada !== v.row_version) return { tipo: 'RECHAZADO', codigo: 'VERSION_DESFASADA', mensaje: '' } as Respuesta<ResultadoPropiedad>;
    v = aplicar();
    return ok({ propiedad: v, idempotente: false, modificadas: [v.id], avisos: [] });
  };
  const cli = {
    listarPropiedades: jest.fn(),
    leerPropiedad: jest.fn(async () => ok({ propiedad: v })),
    altaPropiedad: jest.fn(),
    editarPropiedad: jest.fn(async (_id: string, c: any) => escribir('editar', c, () => { const { intencion_id, row_version_esperada, motivo, ...cambios } = c; return { ...v, ...cambios, row_version: v.row_version + 1 }; })),
    cambiarTitularidad: jest.fn(),
    altaValoracion: jest.fn(async (_id: string, c: any) => escribir('valoracion', c, () => {
      const nueva = { id: c.intencion_id, valor_total: c.valor_total, fecha_valoracion: c.fecha_valoracion, metodo: c.metodo, fuente: c.fuente, notas: null, sin_fecha: false };
      return { ...v, row_version: v.row_version + 1, valoraciones: [...v.valoraciones, nueva], valor_estimado: nueva };
    })),
  } as unknown as ClientePropiedades;
  return { cli, llamadas, actual: () => v, forzar: (r: Respuesta<ResultadoPropiedad>) => (forzar = r), subirFuera: () => (v = { ...v, row_version: v.row_version + 1 }) };
}

let n = 0;
const nuevoId = () => `00000000-0000-4000-8000-${String(++n).padStart(12, '0')}`;
beforeEach(() => { n = 0; });
const pulsar = async (id: string) => act(async () => fireEvent.press(screen.getByTestId(id)));
const escribir = async (id: string, t: string) => act(async () => fireEvent.changeText(screen.getByTestId(id), t));

let atras: (() => boolean) | null = null;
beforeEach(() => {
  atras = null;
  jest.spyOn(BackHandler, 'addEventListener').mockImplementation(((_e: string, h: () => boolean) => { atras = h; return { remove: () => { atras = null; } }; }) as never);
});
afterEach(() => jest.restoreAllMocks());

function montar(a: ReturnType<typeof api>, extra: { onCerrar?: jest.Mock; onActualizada?: jest.Mock; pestanaInicial?: any } = {}) {
  const onCerrar = extra.onCerrar ?? jest.fn();
  const onActualizada = extra.onActualizada ?? jest.fn();
  render(
    <SafeAreaProvider initialMetrics={METRICAS}>
      <ProveedorTema forzar="light">
        <PropiedadEditarScreen propiedades={a.cli} cliente={{} as ClienteApi} vista={VISTA} nuevoId={nuevoId} ahora={AHORA} onCerrar={onCerrar} onActualizada={onActualizada}
          pestanaInicial={extra.pestanaInicial} renderContratos={(salir) => <></>} />
      </ProveedorTema>
    </SafeAreaProvider>,
  );
  return { onCerrar, onActualizada };
}

test('selector: rol tablist con las cuatro pestañas; Datos activa; pie «Guardar» solo en Datos y sin «Guardar» en la cabecera', async () => {
  montar(api());
  expect(screen.getByLabelText('Secciones de la propiedad').props.accessibilityRole).toBe('tablist');
  expect(PESTANAS_PROPIEDAD.map((x) => x.etiqueta)).toEqual(['Datos', 'Titularidad', 'Valor', 'Contratos']);
  expect(screen.getByTestId('prop-pestana-DATOS').props.accessibilityRole).toBe('tab');
  expect(screen.getByTestId('prop-pestana-DATOS').props.accessibilityState.selected).toBe(true);
  expect(screen.getByTestId('prop-editar-pie')).toBeTruthy();
  expect(screen.queryByTestId('prop-editar-guardar-cab')).toBeNull();
  for (const t of ['TITULARIDAD', 'VALOR', 'CONTRATOS']) {
    await pulsar(`prop-pestana-${t}`);
    expect(screen.queryByTestId('prop-editar-pie')).toBeNull();
    expect(screen.queryByTestId('prop-editar-guardar')).toBeNull();
  }
  await pulsar('prop-pestana-DATOS');
  expect(screen.getByTestId('prop-editar-pie')).toBeTruthy();
});

test('cambios sin guardar de Datos: se conservan al cambiar de pestaña y se señalan (punto y «Ir a Datos»)', async () => {
  montar(api());
  expect(screen.queryByTestId('prop-pestana-punto', { includeHiddenElements: true })).toBeNull();
  await escribir('prop-editar-nombre', 'Piso nuevo');
  expect(screen.queryByTestId('prop-pestana-punto', { includeHiddenElements: true })).toBeNull();              // en Datos no hace falta señalar
  await pulsar('prop-pestana-TITULARIDAD');
  expect(screen.getByTestId('prop-pestana-punto', { includeHiddenElements: true }).props.accessibilityLabel).toBe('Datos: cambios sin guardar');
  expect(screen.getByText('Tienes cambios sin guardar en Datos.')).toBeTruthy();
  await pulsar('prop-sin-guardar-ir');
  expect(screen.getByTestId('prop-editar-nombre').props.value).toBe('Piso nuevo');
  expect(screen.queryByTestId('prop-sin-guardar')).toBeNull();
});

test('VERSION_DESFASADA: tras guardar una valoración (versión 3 → 4) el «Guardar» de Datos envía la versión NUEVA y solo lo tecleado', async () => {
  const a = api();
  const { onActualizada } = montar(a);
  await escribir('prop-editar-nombre', 'Piso nuevo');
  await pulsar('prop-pestana-VALOR');
  await pulsar('prop-val-historico-nueva');
  await escribir('prop-val-valor', '250.000,00');
  await pulsar('prop-val-hoy');
  await pulsar('prop-val-metodo-TASACION');
  await pulsar('prop-val-guardar');
  expect(a.llamadas[0].cuerpo.row_version_esperada).toBe(3);
  expect(a.actual().row_version).toBe(4);
  expect(onActualizada).toHaveBeenCalledTimes(1);
  await waitFor(() => expect(screen.getByTestId('prop-valor-estimado-pestana')).toBeTruthy());
  expect(screen.getByTestId('prop-pestana-punto', { includeHiddenElements: true })).toBeTruthy();               // lo tecleado sigue pendiente
  await pulsar('prop-pestana-DATOS');
  expect(screen.getByTestId('prop-editar-nombre').props.value).toBe('Piso nuevo');
  await pulsar('prop-editar-guardar');
  expect(a.llamadas[1]).toEqual({ ruta: 'editar', cuerpo: { intencion_id: expect.any(String), row_version_esperada: 4, nombre: 'Piso nuevo' } });
  expect(screen.queryByTestId('prop-conflicto')).toBeNull();
  expect(screen.getByTestId('prop-editar-aviso-ok')).toBeTruthy();
  // un segundo guardado usa la versión 5 y una intención nueva
  await escribir('prop-editar-nombre', 'Piso otra vez');
  await pulsar('prop-editar-guardar');
  expect(a.llamadas[2].cuerpo.row_version_esperada).toBe(5);
  expect(a.llamadas[2].cuerpo.intencion_id).not.toBe(a.llamadas[1].cuerpo.intencion_id);
});

test('VERSION_DESFASADA real (otra sesión): «No se ha guardado»; avisa de los cambios que se perderían; Cancelar los conserva; Recargar los descarta', async () => {
  const a = api();
  montar(a);
  await escribir('prop-editar-nombre', 'Piso nuevo');
  a.subirFuera();
  await pulsar('prop-editar-guardar');
  expect(screen.getByTestId('prop-conflicto')).toBeTruthy();
  expect(screen.getByTestId('prop-conflicto-aviso').props.children).toBe('Tienes cambios sin guardar en Datos. Si recargas, se pierden.');
  await pulsar('prop-conflicto-cancelar');
  expect(screen.getByTestId('prop-editar-nombre').props.value).toBe('Piso nuevo');
  await pulsar('prop-editar-guardar');
  await pulsar('prop-conflicto-recargar');
  expect(screen.getByTestId('prop-editar-nombre').props.value).toBe('Piso Ejemplo');
  await escribir('prop-editar-nombre', 'Otro');
  await pulsar('prop-editar-guardar');
  expect(a.llamadas.at(-1)!.cuerpo.row_version_esperada).toBe(4);
});

test('«¿Descartar cambios?» solo al salir: sin cambios cierra; con cambios (en cualquier pestaña) pregunta; Seguir editando no sale', async () => {
  const { onCerrar } = montar(api());
  await pulsar('prop-editar-cancelar');
  expect(onCerrar).toHaveBeenCalledWith(null);
  onCerrar.mockClear();
  await escribir('prop-editar-nombre', 'Piso nuevo');
  await pulsar('prop-pestana-VALOR');
  expect(screen.queryByTestId('descartar-cambios')).toBeNull();                 // cambiar de pestaña no pregunta
  await pulsar('prop-editar-cancelar');
  expect(screen.getByText('¿Descartar los cambios de esta propiedad? Los datos introducidos se perderán.')).toBeTruthy(); // 17bu-5: aviso de Nuevo gasto
  await pulsar('descartar-cambios-seguir');
  expect(onCerrar).not.toHaveBeenCalled();
  await pulsar('prop-editar-cancelar');
  await pulsar('descartar-cambios-descartar');
  expect(onCerrar).toHaveBeenCalledWith(null);
});

test('atrás de Android: con cambios pregunta «¿Descartar cambios?»; sin cambios cierra', async () => {
  const { onCerrar } = montar(api());
  await act(async () => { expect(atras!()).toBe(true); });
  expect(onCerrar).toHaveBeenCalledWith(null);
  onCerrar.mockClear();
});

test('atrás de Android con cambios sin guardar: pregunta', async () => {
  const { onCerrar } = montar(api());
  await escribir('prop-editar-nombre', 'Piso nuevo');
  await act(async () => { expect(atras!()).toBe(true); });
  expect(screen.getByTestId('descartar-cambios')).toBeTruthy();
  expect(onCerrar).not.toHaveBeenCalled();
});

test('tras guardar Datos ya no hay cambios pendientes: Cancelar cierra con la vista guardada, sin preguntar', async () => {
  const { onCerrar } = montar(api());
  await escribir('prop-editar-nombre', 'Piso nuevo  ');                            // el servidor devuelve el nombre sin los espacios: el formulario se rebasa a lo guardado
  await pulsar('prop-editar-guardar');
  expect(screen.getByTestId('prop-editar-nombre').props.value).toBe('Piso nuevo');
  await pulsar('prop-editar-cancelar');
  expect(screen.queryByTestId('descartar-cambios')).toBeNull();
  expect(onCerrar).toHaveBeenCalledWith(expect.objectContaining({ nombre: 'Piso nuevo', row_version: 4 }));
});

test('pura: vistaMasReciente nunca retrocede la versión; hayCambiosDatos; reglas de pie, punto, nota y propiedad nueva', () => {
  const v4 = { ...VISTA, row_version: 4 };
  expect(vistaMasReciente(VISTA, v4)).toBe(v4);
  expect(vistaMasReciente(v4, VISTA)).toBe(v4);
  expect(vistaMasReciente(v4, { ...v4 })).not.toBe(v4);
  expect(hayCambiosDatos(VISTA, formDatosDe(VISTA))).toBe(false);
  expect(hayCambiosDatos(VISTA, { ...formDatosDe(VISTA), nombre: '' })).toBe(true);
  expect(mostrarPieGuardar('DATOS', false)).toBe(true);
  expect(mostrarPieGuardar('DATOS', true)).toBe(false);
  for (const p of ['TITULARIDAD', 'VALOR', 'CONTRATOS'] as const) {
    expect(mostrarPieGuardar(p, false)).toBe(false);
    expect(mostrarPuntoDatos(true, p)).toBe(true);
    expect(mostrarNotaSinGuardar(true, p)).toBe(true);
  }
  expect(mostrarPuntoDatos(true, 'DATOS')).toBe(false);
  expect(mostrarPuntoDatos(false, 'VALOR')).toBe(false);
  expect(mostrarNotaSinGuardar(false, 'VALOR')).toBe(false);
  expect(hayPestanas(true)).toBe(false);
  expect(hayPestanas(false)).toBe(true);
  expect(pestanaEfectiva('VALOR', true)).toBe('DATOS');
  expect(pestanaEfectiva('VALOR', false)).toBe('VALOR');
});

test('propiedad nueva: sin selector, solo Datos', () => {
  render(
    <SafeAreaProvider initialMetrics={METRICAS}>
      <ProveedorTema forzar="light">
        <PropiedadEditarScreen propiedades={api().cli} cliente={{} as ClienteApi} vista={VISTA} nuevoId={nuevoId} ahora={AHORA} onCerrar={jest.fn()} esNueva />
      </ProveedorTema>
    </SafeAreaProvider>,
  );
  expect(screen.queryByLabelText('Secciones de la propiedad')).toBeNull();
  expect(screen.getByTestId('prop-editar-pie')).toBeTruthy();
});
