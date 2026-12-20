// ============================================================
// GAPTO MOBILE 2027
// Fichero: b3ui_pat_diseno.test.tsx
// Ruta: mobile/__tests__/b3ui_pat_diseno.test.tsx
// Descripción: Diseño del módulo de Patrimonio tras S-PROX (decisión 14t; mandato 8fd100dc…):
//   - D1: la pestaña abre el Resumen de patrimonio (raíz, sin «atrás»).
//   - D2 / inventario: TODAS las funciones de la lista y la ficha antiguas tienen camino desde la nueva (alta en Mis viviendas,
//     «Otras propiedades», datos y acciones de gestión en la pestaña Más de la única ficha por vivienda).
//   - R15: las acciones de gestión vuelven a la misma ficha, pestaña Más, y la pila de Patrimonio se conserva.
//   - R3: fila fija «Qué falta ›» con el neto completo. D4: deslizar para actualizar relee el resumen sin vaciar la pantalla.
//   - R7: el contenedor de cada barra se estira al ancho de su columna; sin dato, no hay barra.
//   - D3/D6: prueba de conformidad del sistema de diseño. Mecanismo (Jest no calcula la maquetación): en cada `Tarjeta` del
//     módulo, todo texto debe tener, sumando el relleno y el margen horizontal de sus antepasados hasta la Tarjeta, al menos
//     `espacio.m` (el relleno de FilaLista / ef.filaTarjeta). Así ningún texto ni icono toca el borde del cuadro.
// Versión: 0.1.0 (F06 B3-UI diseño tras S-PROX, rama b3-ui-pat-diseno)
// Versión: 0.1.1 (F06 1220 PROP · decisión 17bf): R15 pasa por la ficha con pestañas (`prop-editar-cancelar` en lugar de los «atrás» de Titularidad e Histórico).
// ============================================================

import './tiempos_rn';
import { act, fireEvent, render, screen, waitFor, within } from '@testing-library/react-native';
import React from 'react';
import { StyleSheet } from 'react-native';
import { SafeAreaProvider } from 'react-native-safe-area-context';

import type { ClienteApi, Respuesta } from '../src/api/cliente';
import type { ClienteContratos } from '../src/api/contratos';
import type { ClientePat } from '../src/api/patrimonio_pat';
import type { ClientePropiedades, FilaPropiedad, VistaPropiedad } from '../src/api/propiedades';
import { Tarjeta } from '../src/components/Formulario';
import { BarrasSerie } from '../src/components/Pat';
import { puntosNoi } from '../src/domain/pat_vista';
import { FichaDeudaScreen, MisDeudasScreen } from '../src/screens/DeudasScreens';
import { CompararScreen, EvolucionScreen, FichaViviendaScreen, MisViviendasScreen, ResumenPatrimonioScreen } from '../src/screens/PatrimonioScreens';
import { PropiedadesScreen } from '../src/screens/PropiedadesScreen';
import { ProveedorTema } from '../src/theme/tema';
import { espacio } from '../src/theme/tokens';
import { ALFA, BETA, CTA_2, CUENTA_NUEVA, D_HIPO, D_PERSONAL, deudas, fichaDeuda, GAMMA, HIPO, HOY, PERSONAL, resumen, serie } from './b3ui_pat_fixtures';
import { hipoteca } from './hipoteca_fixtures';

const METRICAS = { frame: { x: 0, y: 0, width: 393, height: 852 }, insets: { top: 59, left: 0, right: 0, bottom: 34 } };
const ok = <T,>(datos: T) => ({ tipo: 'OK', datos }) as Respuesta<T>;
const fallo = () => ({ tipo: 'INDETERMINADO', mensaje: 'No hay conexión con el servidor.' }) as Respuesta<never>;
let n = 0;
const nuevoId = () => `b3d00000-0000-4000-8000-${String(++n).padStart(12, '0')}`;
const AHORA = () => new Date(2026, 11, 13, 10);
const OTRA_PROP = 'b3d00000-0000-4000-8000-0000000000aa';
const INACTIVA = 'b3d00000-0000-4000-8000-0000000000bb';

function cliPat(over: Partial<ClientePat> = {}): { [K in keyof ClientePat]: jest.Mock } {
  return {
    resumen: jest.fn(async () => ok(resumen())),
    ocupacion: jest.fn(async () => ok(resumen().ocupacion)),
    series: jest.fn(async () => ok(serie())),
    deudas: jest.fn(async () => ok(deudas())),
    deuda: jest.fn(async (id: string) => ok(fichaDeuda(id === PERSONAL ? D_PERSONAL : D_HIPO))),
    bancoNombre: jest.fn(async () => ok({ financiacion_id: HIPO, row_version: 4, idempotente: false })),
    cuentaCargo: jest.fn(async () => ok({ financiacion_id: HIPO, row_version: 4, idempotente: false })),
    ...over,
  } as never;
}

function vista(id: string, nombre: string, extra: Partial<VistaPropiedad> = {}): VistaPropiedad {
  return {
    id, nombre, enabled: true, row_version: 1, tipo_propiedad: 'VIVIENDA', fecha_adquisicion: null, superficie_m2: null, superficie_construida_m2: null,
    habitaciones: null, banos: null, tiene_garaje: null, tiene_trastero: null, referencia_catastral: null, incluir_en_rentabilidad: true, notas: null,
    fecha_consulta: HOY, titularidad: { modo: 'DESCONOCIDA', desde: null, partes: [] }, cambio_programado: null, valor_estimado: null,
    referencia_fiscal: null, valor_compra: null, cuota_segun_titularidad: null, valoraciones: [],
    inicio_titularidad: { inicio: '2026-09-01', inicio_corregible: true, primera_version: [] },
    ...extra,
  } as unknown as VistaPropiedad;
}
const fila = (id: string, nombre: string, enabled = true): FilaPropiedad =>
  ({ id, nombre, enabled, row_version: 1, tipo_propiedad: 'VIVIENDA', modo_titularidad: 'SOLO_MIA', valor_estimado: null }) as FilaPropiedad;

const COSTE_SIN_COMPRA = { ADQUISICION: { estado: 'NO_DISPONIBLE', total: null, tu_parte: { estado: 'NO_DISPONIBLE', importe: null } }, MEJORAS: { estado: 'NO_DISPONIBLE', total: null }, PERMANECE: { estado: 'NO_DISPONIBLE', total: null } };

/** La pestaña Patrimonio tal como la monta la app (sin `inicio`): Resumen como raíz. */
function montarPatrimonio(opc: { pat?: ClientePat; conHipoteca?: boolean } = {}) {
  const vistas: Record<string, VistaPropiedad> = {
    [BETA]: vista(BETA, 'BETA'), [ALFA]: vista(ALFA, 'ALFA'), [GAMMA]: vista(GAMMA, 'GAMMA'),
    [OTRA_PROP]: vista(OTRA_PROP, 'Garaje Centro'), [INACTIVA]: vista(INACTIVA, 'Piso vendido', { enabled: false } as Partial<VistaPropiedad>),
  };
  const propiedades = {
    listarPropiedades: jest.fn(async () => ok({ propiedades: [fila(ALFA, 'ALFA'), fila(BETA, 'BETA'), fila(GAMMA, 'GAMMA'), fila(OTRA_PROP, 'Garaje Centro'), fila(INACTIVA, 'Piso vendido', false)] })),
    leerPropiedad: jest.fn(async (id: string) => ok({ propiedad: vistas[id] })),
  } as unknown as ClientePropiedades & { leerPropiedad: jest.Mock; listarPropiedades: jest.Mock };
  const patrimonio = { leerCoste: jest.fn(async () => ok({ coste: COSTE_SIN_COMPRA })) } as never;
  const cliente = {
    hipotecaDePropiedad: jest.fn(async (id: string) => ok({ hipoteca: opc.conHipoteca !== false && id === BETA ? hipoteca() : null })),
    listarTerceros: jest.fn(async () => ok({ terceros: [] })),
    cuentasElegibles: jest.fn(async () => ok({ operacion: 'GASTO', cuentas: [{ cuenta_id: CTA_2, nombre: 'Compartida', moneda: 'EUR' }, { cuenta_id: CUENTA_NUEVA, nombre: 'Nueva', moneda: 'EUR' }] })),
  } as unknown as ClienteApi;
  const contratos = { listarContratos: jest.fn(async () => ok({ contratos: [] })) } as unknown as ClienteContratos;
  const pat = opc.pat ?? cliPat();
  const onInmersiva = jest.fn();
  envolver(<PropiedadesScreen cliente={cliente} propiedades={propiedades} nuevoId={nuevoId} ahora={AHORA} onInmersiva={onInmersiva} patrimonio={patrimonio} contratos={contratos} pat={pat} />);
  return { propiedades, pat, onInmersiva };
}

const envolver = (el: React.ReactElement) =>
  render(
    <SafeAreaProvider initialMetrics={METRICAS}>
      <ProveedorTema forzar="light">{el}</ProveedorTema>
    </SafeAreaProvider>,
  );
const pulsar = async (id: string) => {
  const el = await screen.findByTestId(id);
  await act(async () => { fireEvent.press(el); });
};

/** Abre la ficha de BETA (Resumen › Viviendas › BETA) y su pestaña Más, con la gestión ya cargada. */
async function abrirMasDeBeta() {
  await pulsar('pat-linea-viviendas');
  await pulsar(`vivienda-${BETA}`);
  await pulsar('pat-ficha-pestana-MAS');
  await screen.findByTestId('prop-accion-editar');
}

// ------------------------------------------------------------------ D1
describe('D1 · la pestaña Patrimonio abre el Resumen de patrimonio', () => {
  test('raíz: Resumen, sin «atrás» y sin la lista antigua', async () => {
    montarPatrimonio();
    expect(await screen.findByTestId('pat-resumen')).toBeTruthy();
    expect(screen.queryByTestId('pat-resumen-atras')).toBeNull();
    expect(screen.queryByTestId('pantalla-propiedades')).toBeNull();
    expect(screen.queryByTestId('prop-resumen-patrimonio')).toBeNull();
  });
});

// ------------------------------------------------------------------ D2 · inventario
describe('D2 · inventario: cada función de la pantalla antigua tiene camino en la nueva', () => {
  test('alta: «+ Nueva propiedad» en la cabecera de Mis viviendas abre la tarea de alta (inmersiva)', async () => {
    const { onInmersiva } = montarPatrimonio();
    await pulsar('pat-linea-viviendas');
    await pulsar('pat-viviendas-nueva');
    expect(await screen.findByTestId('prop-alta-cancelar')).toBeTruthy();
    expect(onInmersiva).toHaveBeenLastCalledWith(true);
    await pulsar('prop-alta-cancelar');
    expect(await screen.findByTestId('pat-viviendas')).toBeTruthy();
  });
  test('lista: las propiedades sin fila en el análisis (otra y apagada) salen en «Otras propiedades» y abren la misma ficha', async () => {
    const { propiedades } = montarPatrimonio();
    await pulsar('pat-linea-viviendas');
    const otras = await screen.findByTestId('pat-viviendas-otras');
    expect(within(otras).getByText('Garaje Centro')).toBeTruthy();
    expect(within(otras).getByText('Piso vendido')).toBeTruthy();
    expect(within(otras).queryByText('BETA')).toBeNull();
    await pulsar(`pat-otra-${OTRA_PROP}`);
    await pulsar('pat-ficha-pestana-MAS');
    await waitFor(() => expect(propiedades.leerPropiedad).toHaveBeenCalledWith(OTRA_PROP));
    expect(await screen.findByTestId('prop-accion-editar')).toBeTruthy();
  });
  test('ficha: la pestaña Más tiene los datos y TODAS las acciones de la antigua ficha (una sola ficha)', async () => {
    montarPatrimonio();
    await abrirMasDeBeta();
    for (const id of ['prop-ficha-tipo', 'prop-valor-estimado', 'prop-coste', 'prop-inversion', 'prop-tu-titularidad', 'prop-cuota',
      'prop-accion-compra', 'prop-accion-hipoteca', 'prop-accion-contratos', 'prop-accion-gastos', 'prop-accion-valor',
      'prop-accion-historico', 'prop-accion-titularidad', 'prop-accion-inicio', 'prop-accion-editar']) {
      expect(screen.getByTestId(id)).toBeTruthy();
    }
    expect(screen.queryByTestId('prop-ficha')).toBeNull();
  });
  test('si el resumen no llega, «Mis viviendas» y todas las propiedades siguen alcanzables para gestionarlas', async () => {
    montarPatrimonio({ pat: cliPat({ resumen: jest.fn(async () => fallo()) }) });
    await pulsar('pat-resumen-viviendas');
    const otras = await screen.findByTestId('pat-viviendas-otras');
    expect(within(otras).getByText('BETA')).toBeTruthy();
    expect(within(otras).getByText('Garaje Centro')).toBeTruthy();
    expect(screen.getByTestId('pat-viviendas-nueva')).toBeTruthy();
  });
});

// ------------------------------------------------------------------ R15
describe('R15 · las acciones de gestión vuelven a la misma ficha, pestaña Más', () => {
  test('Historial de valoraciones › atrás: la ficha de BETA en Más; y atrás otra vez: Mis viviendas (la pila se conserva)', async () => {
    montarPatrimonio();
    await abrirMasDeBeta();
    await pulsar('prop-accion-historico');
    expect(await screen.findByTestId('prop-pestana-VALOR')).toBeTruthy();   // 17bf: el histórico es la pestaña Valor de la ficha
    await pulsar('prop-editar-cancelar');
    expect(await screen.findByTestId('pat-ficha-mas')).toBeTruthy();
    expect(screen.queryByTestId('prop-ficha')).toBeNull();
    expect(screen.queryByTestId('pantalla-propiedades')).toBeNull();
    await pulsar('pat-ficha-atras');
    expect(await screen.findByTestId('pat-viviendas')).toBeTruthy();
    await pulsar('pat-viviendas-atras');
    expect(await screen.findByTestId('pat-resumen')).toBeTruthy();
  });
  test.each([
    ['prop-accion-valor', 'prop-editar-cancelar'],
    ['prop-accion-editar', 'prop-editar-cancelar'],
    ['prop-accion-inicio', 'prop-inicio-cancelar'],
  ])('%s › cancelar: vuelve a la ficha de BETA en Más', async (accion, cancelar) => {
    montarPatrimonio();
    await abrirMasDeBeta();
    await pulsar(accion);
    await pulsar(cancelar);
    expect(await screen.findByTestId('pat-ficha-mas')).toBeTruthy();
    expect(screen.getByTestId('pat-ficha')).toBeTruthy();
  });
  test('Titularidad › atrás: vuelve a la ficha de BETA en Más', async () => {
    montarPatrimonio();
    await abrirMasDeBeta();
    await pulsar('prop-accion-titularidad');
    await pulsar('prop-editar-cancelar');
    expect(await screen.findByTestId('pat-ficha-mas')).toBeTruthy();
  });
});

// ------------------------------------------------------------------ R3 y D4
describe('R3 · «Qué falta» y D4 · deslizar para actualizar', () => {
  const montar = (pat: ClientePat) =>
    envolver(<ResumenPatrimonioScreen pat={pat} hoy={HOY} base="MI_PARTE" onBase={jest.fn()} onViviendas={jest.fn()} onDeudas={jest.fn()} onEvolucion={jest.fn()} />);
  test('R3: con el neto completo (sin etiqueta) la fila «Qué falta ›» está y abre la hoja con los motivos', async () => {
    montar(cliPat({ resumen: jest.fn(async () => ok(resumen({ completo: true }))) }));
    await screen.findByTestId('pat-neto-texto');
    expect(screen.queryByTestId('pat-neto-que-falta')).toBeNull();
    fireEvent.press(screen.getByTestId('pat-que-falta'));
    expect(within(screen.getByTestId('hoja-que-falta')).getByText('Tarjeta Visa · no incluida')).toBeTruthy();
  });
  test('R3: con el neto parcial la fila también está', async () => {
    montar(cliPat());
    expect(await screen.findByTestId('pat-que-falta')).toBeTruthy();
  });
  test('D4: deslizar relee el resumen una vez, con indicador, sin vaciar la pantalla', async () => {
    let soltar: (v: Respuesta<ReturnType<typeof resumen>>) => void = () => undefined;
    const pat = cliPat({ resumen: jest.fn().mockResolvedValueOnce(ok(resumen())).mockImplementationOnce(() => new Promise((r) => { soltar = r; })) });
    montar(pat);
    await screen.findByTestId('pat-neto-texto');
    const rc = () => screen.getByTestId('pat-resumen-scroll').props.refreshControl;
    expect(rc().props.refreshing).toBe(false);
    act(() => { rc().props.onRefresh(); });
    await waitFor(() => expect(rc().props.refreshing).toBe(true));
    expect(screen.getByTestId('pat-neto-texto')).toBeTruthy();
    expect(pat.resumen).toHaveBeenCalledTimes(2);
    await act(async () => soltar(ok(resumen({ completo: true }))));
    await waitFor(() => expect(rc().props.refreshing).toBe(false));
    expect(screen.queryByTestId('pat-neto-etiqueta')).toBeNull();
  });
});

// ------------------------------------------------------------------ R7
describe('R7 · barras con ancho', () => {
  test('con valor: el contenedor se estira al ancho de la columna y la barra mide 70 % y alto > 0; sin dato: sin barra', () => {
    const puntos = puntosNoi(serie().puntos, 'MI_PARTE');
    envolver(<BarrasSerie testID="b" titulo="NOI" puntos={puntos} onVerDatos={jest.fn()} />);
    const conValor = puntos.filter((p) => p.numero !== null);
    const sinDato = puntos.filter((p) => p.numero === null);
    expect(conValor.length).toBeGreaterThan(0);
    expect(sinDato.length).toBeGreaterThan(0);
    for (const p of conValor) {
      const cont = StyleSheet.flatten(screen.getByTestId(`b-contenedor-${p.mes}`).props.style);
      expect(cont.alignSelf).toBe('stretch');
      const barra = StyleSheet.flatten(screen.getByTestId(`b-barra-${p.mes}`).props.style);
      expect(barra.width).toBe('70%');
      expect(barra.height).toBeGreaterThan(0);
    }
    for (const p of sinDato) {
      expect(screen.queryByTestId(`b-barra-${p.mes}`)).toBeNull();
      expect(screen.getByTestId(`b-hueco-${p.mes}`)).toBeTruthy();
    }
  });
});

// ------------------------------------------------------------------ D3 / D6 · conformidad del sistema de diseño
type Nodo = ReturnType<typeof screen.UNSAFE_queryAllByType>[number];
const insetIzq = (estilo: unknown): number => {
  const s = (StyleSheet.flatten(estilo as never) ?? {}) as Record<string, unknown>;
  const num = (...ks: string[]) => { for (const k of ks) if (typeof s[k] === 'number') return s[k] as number; return 0; };
  return num('paddingLeft', 'paddingStart', 'paddingHorizontal', 'padding') + num('marginLeft', 'marginStart', 'marginHorizontal', 'margin');
};
/** Textos de cada Tarjeta cuyo relleno horizontal acumulado hasta la Tarjeta es menor que espacio.m. */
function textosPegadosAlBorde(): string[] {
  const malos: string[] = [];
  for (const t of screen.UNSAFE_queryAllByType(Tarjeta)) {
    const textos = t.findAll((x: Nodo) => x.type === 'Text');
    for (const x of textos) {
      let suma = insetIzq(x.props.style);
      let anidado = false;
      for (let a: Nodo | null = x.parent; a && a !== t; a = a.parent) {
        if (a.type === 'Text') anidado = true;
        if (typeof a.type === 'string') suma += insetIzq(a.props.style);
      }
      if (!anidado && suma < espacio.m) {
        const contenido = ([] as unknown[]).concat(x.props.children).filter((c) => typeof c === 'string' || typeof c === 'number').join('');
        malos.push(`${t.props.testID ?? 'Tarjeta'}: «${contenido}» (${suma})`);
      }
    }
  }
  return malos;
}

describe('D3/D6 · todo texto de una Tarjeta del módulo lleva el relleno del sistema (espacio.m)', () => {
  test('Resumen (con «Qué falta», Evolución y la hoja Cuentas)', async () => {
    envolver(<ResumenPatrimonioScreen pat={cliPat()} hoy={HOY} base="MI_PARTE" onBase={jest.fn()} onViviendas={jest.fn()} onDeudas={jest.fn()} onEvolucion={jest.fn()} />);
    await screen.findByTestId('pat-neto-texto');
    expect(textosPegadosAlBorde()).toEqual([]);
  });
  test('Mis viviendas (con Comparar y Otras propiedades)', async () => {
    envolver(<MisViviendasScreen pat={cliPat()} hoy={HOY} base="MI_PARTE" onBase={jest.fn()} onAtras={jest.fn()} onAbrir={jest.fn()} onComparar={jest.fn()}
      onNueva={jest.fn()} otras={[{ id: OTRA_PROP, nombre: 'Garaje Centro', detalle: 'Garaje', apagada: false }]} />);
    await screen.findByTestId('pat-viviendas-otras');
    expect(textosPegadosAlBorde()).toEqual([]);
  });
  test('Ficha de vivienda: Resumen, Rendim. (con la gráfica), Actividad y Más', async () => {
    envolver(<FichaViviendaScreen pat={cliPat()} hoy={HOY} id={BETA} nombre="BETA" baseInicial="MI_PARTE" onAtras={jest.fn()} onGestionar={jest.fn()} />);
    await screen.findByTestId('pat-ficha-valor');
    expect(textosPegadosAlBorde()).toEqual([]);
    fireEvent.press(screen.getByTestId('pat-ficha-pestana-RENDIMIENTO'));
    await pulsar('pat-ver-graficas');
    await screen.findByTestId('pat-serie-noi');
    expect(textosPegadosAlBorde()).toEqual([]);
    fireEvent.press(screen.getByTestId('pat-ficha-pestana-ACTIVIDAD'));
    expect(textosPegadosAlBorde()).toEqual([]);
    fireEvent.press(screen.getByTestId('pat-ficha-pestana-MAS'));
    expect(textosPegadosAlBorde()).toEqual([]);
  });
  test('Ficha de vivienda › Más con la gestión de la antigua ficha', async () => {
    montarPatrimonio();
    await abrirMasDeBeta();
    expect(textosPegadosAlBorde()).toEqual([]);
  });
  test('Comparar y Evolución', async () => {
    const r = envolver(<CompararScreen pat={cliPat()} hoy={HOY} base="MI_PARTE" onBase={jest.fn()} onAtras={jest.fn()} />);
    await screen.findByTestId('pat-comparar-tabla');
    expect(textosPegadosAlBorde()).toEqual([]);
    r.unmount();
    envolver(<EvolucionScreen pat={cliPat()} hoy={HOY} base="MI_PARTE" onBase={jest.fn()} onAtras={jest.fn()} />);
    await screen.findByTestId('serie-neto');
    expect(textosPegadosAlBorde()).toEqual([]);
  });
  test('Mis deudas y la ficha de una deuda (todas sus pestañas)', async () => {
    const pat = cliPat();
    const r = envolver(<MisDeudasScreen pat={pat} base="MI_PARTE" onBase={jest.fn()} onAtras={jest.fn()} onAbrir={jest.fn()} />);
    await screen.findByTestId(`deuda-${HIPO}`);
    expect(textosPegadosAlBorde()).toEqual([]);
    r.unmount();
    envolver(<FichaDeudaScreen pat={pat} cliente={{ cuentasElegibles: jest.fn(async () => ok({ operacion: 'GASTO', cuentas: [] })) } as unknown as ClienteApi}
      contratos={{} as ClienteContratos} nuevoId={nuevoId} id={HIPO} baseInicial="MI_PARTE" etiquetaAtras="Mis deudas" onAtras={jest.fn()} />);
    await screen.findByTestId('pat-deuda-resumen');
    expect(textosPegadosAlBorde()).toEqual([]);
    for (const pestana of ['CUOTAS', 'ACTIVIDAD', 'MAS']) {
      fireEvent.press(screen.getByTestId(`pat-deuda-pestana-${pestana}`));
      expect(textosPegadosAlBorde()).toEqual([]);
    }
  });
});
