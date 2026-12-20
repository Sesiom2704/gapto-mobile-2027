// ============================================================
// GAPTO MOBILE 2027
// Fichero: b3ui_pat_pantallas.test.tsx
// Ruta: mobile/__tests__/b3ui_pat_pantallas.test.tsx
// Descripción: Pantallas de B3-UI (lámina F06-06 PAT v0.18, A–E y E14) por estado: CONOCIDO, PARCIAL (subtotal conocido), DESCONOCIDO («—» con causa), MAS_ADELANTE, tarjeta «no incluida», Mi parte / Total, error con reintento, serie calculada con huecos, hojas con ✕ que se cierran tocando fuera, W-E11 y W-E13 (OK, rechazo con el mensaje del servidor) y el enganche desde Patrimonio (fila «Resumen de patrimonio» y acciones de E14 hacia la ficha de gestión). Escena sintética de b3ui_pat_fixtures.ts.
// Versión: 0.1.0 (F06 TU-F06 B3-UI, rama b3-ui-pat; mandato de auditoría y B3-UI v1.0, PARTE 2; decisión 13g)
// Versión: 0.1.1 (F06 TU-F06 B3-UI): solo tipos del doble `cliPat` (mapa de jest.Mock) y `as const` en el neto NO_APLICA, para tsc 0; ninguna aserción cambia.
// Versión: 0.2.0 (F06 S-AUD-1 fase 2 · B3 · O-E4-01; decisión 13p-3, cambio de oráculo LEGÍTIMO POR DECISIÓN): D4 espera la causa genérica «Hay saldos que aún no se muestran.» y, además, que el texto no diga «rentas» ni muestre un recuento.
// Versión: 0.2.1 (F06 B3-UI diseño tras S-PROX, rama b3-ui-pat-diseno; decisión 14t-1/14t-2): la pantalla monta la lista antigua en su modo
// Versión: 0.3.0 (F06 1220 UI · diagnóstico 17z): con el neto «no aplica» el pie con la fecha sale igualmente; las causas dicen «el dd-mm-aaaa» en lugar de «esa fecha». Datos sintéticos.
// Versión: 0.3.1 (F06 1220 UI · 17ae): orden Cuotas pagadas, Intereses 12 m, Fin bajo cada deuda; sin dato «—» con «Sin dato»; con dato «n de N».
//   RETIRADO (`inicio="LISTA"`): la app ya abre el Resumen de patrimonio y estas pruebas siguen cubriendo las tareas, que la nueva ficha
//   reutiliza. Ninguna aserción cambia.
// ============================================================

import './tiempos_rn';
import { fireEvent, render, screen, waitFor, within } from '@testing-library/react-native';
import React from 'react';
import { SafeAreaProvider } from 'react-native-safe-area-context';

import type { ClienteApi, Respuesta } from '../src/api/cliente';
import type { ClienteContratos } from '../src/api/contratos';
import type { ClientePat } from '../src/api/patrimonio_pat';
import type { ClientePropiedades, VistaPropiedad } from '../src/api/propiedades';
import { cuotasPagadasDeuda } from '../src/domain/pat_vista';
import { FichaDeudaScreen, MisDeudasScreen } from '../src/screens/DeudasScreens';
import { CompararScreen, EvolucionScreen, FichaViviendaScreen, MisViviendasScreen, PatrimonioFlujo, ResumenPatrimonioScreen } from '../src/screens/PatrimonioScreens';
import { PropiedadesScreen } from '../src/screens/PropiedadesScreen';
import { ProveedorTema } from '../src/theme/tema';
import {
  ALFA, BETA, CTA_2, CUENTA_NUEVA, D_HIPO, D_PERSONAL, deudas, fichaDeuda, GAMMA, HIPO, HOY, PERSONAL, resumen, serie, SINAPER, TARJETA, TERMINADA,
} from './b3ui_pat_fixtures';

const METRICAS = { frame: { x: 0, y: 0, width: 393, height: 852 }, insets: { top: 59, left: 0, right: 0, bottom: 34 } };
const ok = <T,>(datos: T) => ({ tipo: 'OK', datos }) as Respuesta<T>;
const fallo = (mensaje = 'No hay conexión con el servidor.') => ({ tipo: 'INDETERMINADO', mensaje }) as Respuesta<never>;
const rechazo = (codigo: string, mensaje: string) => ({ tipo: 'RECHAZADO', codigo, mensaje }) as Respuesta<never>;
let n = 0;
const nuevoId = () => `b3000000-0000-4000-8000-${String(++n).padStart(12, '0')}`;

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
const cliApi = () => ({ cuentasElegibles: jest.fn(async () => ok({ operacion: 'GASTO', cuentas: [{ cuenta_id: CTA_2, nombre: 'Compartida', moneda: 'EUR' }, { cuenta_id: CUENTA_NUEVA, nombre: 'Nueva', moneda: 'EUR' }] })) }) as unknown as ClienteApi;
const contratos = {} as ClienteContratos;

const envolver = (el: React.ReactElement) =>
  render(
    <SafeAreaProvider initialMetrics={METRICAS}>
      <ProveedorTema forzar="light">{el}</ProveedorTema>
    </SafeAreaProvider>,
  );
const texto = (id: string) => screen.getByTestId(id).props.children;

// ------------------------------------------------------------------ A1 / A2
describe('A1/A2 · Resumen de patrimonio', () => {
  const montar = (pat: ClientePat, base: 'MI_PARTE' | 'TOTAL' = 'MI_PARTE') => {
    const onBase = jest.fn();
    envolver(<ResumenPatrimonioScreen pat={pat} hoy={HOY} base={base} onBase={onBase} onAtras={jest.fn()} onViviendas={jest.fn()} onDeudas={jest.fn()} onEvolucion={jest.fn()} />);
    return { onBase };
  };
  test('PARCIAL: subtotal conocido con su etiqueta y causa, una sola lectura con foto', async () => {
    const pat = cliPat();
    montar(pat);
    expect(await screen.findByTestId('pat-neto-texto')).toHaveTextContent('212.040,00 €', { exact: false });
    expect(screen.getByTestId('pat-neto-rotulo')).toHaveTextContent('Subtotal conocido', { exact: false });
    expect(screen.getByTestId('pat-neto-etiqueta')).toHaveTextContent('parcial', { exact: false });
    expect(screen.getByTestId('pat-neto-causa')).toHaveTextContent('Falta el saldo inicial. Sin valoración.', { exact: false });
    expect(pat.resumen).toHaveBeenCalledTimes(1);
    expect(pat.resumen).toHaveBeenCalledWith('2025-12-14', '2026-12-14');
  });
  test('Total: cifras al 100 % y nota de la anulación entre cotitulares', async () => {
    montar(cliPat(), 'TOTAL');
    expect(await screen.findByTestId('pat-neto-texto')).toHaveTextContent('253.200,00 €', { exact: false });
    expect(screen.getByTestId('pat-nota-total')).toBeTruthy();
    expect(screen.getByTestId('pat-linea-te-deben-cifra-texto')).toHaveTextContent('—', { exact: false });
    expect(screen.getByTestId('pat-linea-te-deben-cifra-etiqueta')).toHaveTextContent('no aplica', { exact: false });
  });
  test('Mi parte: sin la nota de Total', async () => {
    montar(cliPat());
    await screen.findByTestId('pat-neto-texto');
    expect(screen.queryByTestId('pat-nota-total')).toBeNull();
  });
  test('CONOCIDO completo: sin rótulo ni etiqueta', async () => {
    montar(cliPat({ resumen: jest.fn(async () => ok(resumen({ completo: true }))) }));
    await screen.findByTestId('pat-neto-texto');
    expect(screen.queryByTestId('pat-neto-rotulo')).toBeNull();
    expect(screen.queryByTestId('pat-neto-etiqueta')).toBeNull();
  });
  test('«parcial» abre «Qué falta» (A4); ✕ y tocar fuera la cierran', async () => {
    montar(cliPat());
    fireEvent.press(await screen.findByTestId('pat-neto-que-falta'));
    expect(within(screen.getByTestId('hoja-que-falta')).getByText('GAMMA')).toBeTruthy();
    expect(within(screen.getByTestId('hoja-que-falta')).getByText('Tarjeta Visa · no incluida')).toBeTruthy();
    fireEvent.press(screen.getByTestId('hoja-que-falta-cerrar'));
    expect(screen.queryByTestId('hoja-que-falta')).toBeNull();
    fireEvent.press(screen.getByTestId('pat-neto-que-falta'));
    fireEvent.press(screen.getByTestId('hoja-que-falta-fuera', { includeHiddenElements: true }));
    expect(screen.queryByTestId('hoja-que-falta')).toBeNull();
  });
  test('A10 Cuentas: la tarjeta sale aparte como «No incluida»', async () => {
    montar(cliPat());
    fireEvent.press(await screen.findByTestId('pat-linea-cuentas'));
    expect(screen.getByTestId(`cuenta-no-incluida-${TARJETA}-cifra-texto`)).toHaveTextContent('No incluida', { exact: false });
    expect(screen.queryByTestId(`cuenta-${TARJETA}`)).toBeNull();
    expect(screen.getByTestId('pat-no-incluidas')).toHaveTextContent('Tarjeta Visa', { exact: false });
  });
  test('D4 Te deben y debes: por contraparte y no exhaustivo', async () => {
    montar(cliPat());
    fireEvent.press(await screen.findByTestId('pat-linea-te-deben'));
    expect(screen.getByTestId('debes-total-cifra-texto')).toHaveTextContent('−160,00 €', { exact: false });
    expect(screen.getByTestId('te-deben-no-exhaustivo')).toHaveTextContent('Hay saldos que aún no se muestran.', { exact: false });
    expect(screen.getByTestId('te-deben-no-exhaustivo')).not.toHaveTextContent(/rentas|\d/);
  });
  test('error de carga: aviso y reintento', async () => {
    const pat = cliPat({ resumen: jest.fn().mockResolvedValueOnce(fallo()).mockResolvedValueOnce(ok(resumen())) });
    montar(pat);
    fireEvent.press(await screen.findByTestId('pat-resumen-error'));
    expect(await screen.findByTestId('pat-neto-texto')).toHaveTextContent('212.040,00 €', { exact: false });
  });
  test('NO_APLICA (fecha no observada): sin cifra', async () => {
    montar(cliPat({ resumen: jest.fn(async () => ok({ ...resumen(), neto: { fecha: HOY, hoy: HOY, reglas: 'x', estado: 'NO_APLICA' as const, motivo: 'NO_OBSERVADO' } })) }));
    expect(await screen.findByTestId('pat-resumen-no-aplica')).toBeTruthy();
    expect(screen.queryByTestId('pat-neto')).toBeNull();
  });
  test('17z: con el neto «no aplica» el pie dice la fecha y la causa no dice «esa fecha» sin decir cuál', async () => {
    montar(cliPat({ resumen: jest.fn(async () => ok({ ...resumen(), neto: { fecha: HOY, hoy: HOY, reglas: 'x', estado: 'NO_APLICA' as const, motivo: 'PARTICIPACION_DESCONOCIDA' } })) }));
    expect(await screen.findByTestId('pat-resumen-no-aplica')).toBeTruthy();
    const f = HOY.split('-').reverse().join('-');
    expect(screen.getByTestId('pat-resumen-pie')).toHaveTextContent(`A ${f} · calculado al abrir.`);
    expect(screen.getByTestId('pat-resumen-no-aplica')).toHaveTextContent(`No se sabe de quién es el ${f}.`, { exact: false });
    expect(screen.queryByText(/esa fecha/)).toBeNull();
  });
  test('17z: con el neto calculado el pie con la fecha sigue saliendo (una sola vez)', async () => {
    montar(cliPat());
    await screen.findByTestId('pat-neto');
    expect(screen.getAllByTestId('pat-resumen-pie')).toHaveLength(1);
    expect(screen.getByTestId('pat-resumen-pie')).toHaveTextContent(`A ${HOY.split('-').reverse().join('-')} · calculado al abrir.`);
  });
  test('el selector cambia la base', async () => {
    const { onBase } = montar(cliPat());
    await screen.findByTestId('pat-neto');
    fireEvent.press(screen.getByTestId('pat-resumen-base-TOTAL'));
    expect(onBase).toHaveBeenCalledWith('TOTAL');
  });
});

// ------------------------------------------------------------------ A5–A9
describe('A5–A9 · Mis viviendas', () => {
  const montar = (base: 'MI_PARTE' | 'TOTAL' = 'MI_PARTE', pat = cliPat()) => {
    const onAbrir = jest.fn();
    envolver(<MisViviendasScreen pat={pat} hoy={HOY} base={base} onBase={jest.fn()} onAtras={jest.fn()} onAbrir={onAbrir} onComparar={jest.fn()} />);
    return { onAbrir };
  };
  test('Mi parte: valor por tu parte, NOI 12 m, rentabilidad y neto «Más adelante»', async () => {
    montar();
    expect(await screen.findByTestId(`vivienda-${BETA}-valor-texto`)).toHaveTextContent('70.000,00 €', { exact: false });
    expect(texto(`vivienda-${BETA}-noi-texto`)).toBe('1.400,00 €');
    expect(texto(`vivienda-${BETA}-rent-texto`)).toBe('2,00 %');
    expect(texto(`vivienda-${BETA}-neto-texto`)).toBe('Más adelante');
    expect(screen.getByTestId(`vivienda-${BETA}-pct`)).toHaveTextContent('50 % tuya', { exact: false });
    expect(screen.queryByTestId(`vivienda-${ALFA}-pct`)).toBeNull();
  });
  test('Total: la parte no se muestra como total', async () => {
    montar('TOTAL');
    expect(await screen.findByTestId(`vivienda-${BETA}-valor-texto`)).toHaveTextContent('140.000,00 €', { exact: false });
    expect(texto(`vivienda-${BETA}-noi-texto`)).toBe('2.800,00 €');
  });
  test('DESCONOCIDO: GAMMA sin valoración «—» con causa y al final', async () => {
    montar();
    expect(await screen.findByTestId(`vivienda-${GAMMA}-valor-texto`)).toHaveTextContent('—', { exact: false });
    expect(screen.getByTestId(`vivienda-${GAMMA}-causa`)).toHaveTextContent('Sin valoración.', { exact: false });
    const ids = screen.getAllByTestId(/^vivienda-[^-]+-[^-]+-[^-]+-[^-]+-[^-]+$/).map((x) => x.props.testID);
    expect(ids).toEqual([`vivienda-${ALFA}`, `vivienda-${BETA}`, `vivienda-${GAMMA}`]);
  });
  test('A7 Ordenar: hoja con ✕, «Flujo después de la financiación» atenuado', async () => {
    montar();
    fireEvent.press(await screen.findByTestId('pat-viviendas-ordenar'));
    expect(within(screen.getByTestId('ordenar-FLUJO_FINANCIACION')).getByText('Más adelante')).toBeTruthy();
    fireEvent.press(screen.getByTestId('ordenar-NOI'));
    expect(screen.queryByTestId('hoja-ordenar-viviendas')).toBeNull();
  });
  test('A5b: «Lo invertido» atenuado con su causa', async () => {
    montar();
    expect((await screen.findByTestId('pat-viviendas-invertido')).props.accessibilityLabel).toMatch(/aún no lo recibe/);
  });
  test('tocar una vivienda la abre', async () => {
    const { onAbrir } = montar();
    fireEvent.press(await screen.findByTestId(`vivienda-${ALFA}`));
    expect(onAbrir).toHaveBeenCalledWith(ALFA, 'ALFA');
  });
  test('error: reintento', async () => {
    montar('MI_PARTE', cliPat({ resumen: jest.fn().mockResolvedValueOnce(fallo()).mockResolvedValueOnce(ok(resumen())) }));
    fireEvent.press(await screen.findByTestId('pat-viviendas-error'));
    expect(await screen.findByTestId(`vivienda-${ALFA}`)).toBeTruthy();
  });
});

// ------------------------------------------------------------------ B · ficha de vivienda
describe('B · ficha de vivienda', () => {
  const montar = (id = BETA, nombre = 'BETA', pat = cliPat()) => {
    const onGestionar = jest.fn();
    envolver(<FichaViviendaScreen pat={pat} hoy={HOY} id={id} nombre={nombre} baseInicial="MI_PARTE" onAtras={jest.fn()} onGestionar={onGestionar} />);
    return { onGestionar, pat };
  };
  test('B1 Resumen compartida: «Propiedad: 50 % tuya», selector, valor por base y deuda «Más adelante»', async () => {
    montar();
    expect(await screen.findByTestId('pat-ficha-valor-texto')).toHaveTextContent('70.000,00 €', { exact: false });
    expect(screen.getByTestId('pat-ficha-propiedad')).toHaveTextContent('Propiedad: 50 % tuya', { exact: false });
    expect(screen.getByTestId('pat-ficha-deuda-cifra-texto')).toHaveTextContent('Más adelante', { exact: false });
    fireEvent.press(screen.getByTestId('pat-ficha-base-TOTAL'));
    expect(screen.getByTestId('pat-ficha-valor-texto')).toHaveTextContent('140.000,00 €', { exact: false });
  });
  test('100 % tuya: sin selector Mi parte / Total', async () => {
    montar(ALFA, 'ALFA');
    await screen.findByTestId('pat-ficha-valor-texto');
    expect(screen.queryByTestId('pat-ficha-base-TOTAL')).toBeNull();
  });
  test('B3/B5 Rendimiento: periodo «Este año», NOI, costes aparte, después de préstamos «Más adelante», ocupación', async () => {
    const { pat } = montar();
    fireEvent.press(await screen.findByTestId('pat-ficha-pestana-RENDIMIENTO'));
    await waitFor(() => expect(pat.resumen).toHaveBeenLastCalledWith('2026-01-01', '2026-12-14'));
    expect(await screen.findByTestId('pat-rend-noi-cifra-texto')).toHaveTextContent('1.400,00 €', { exact: false });
    expect(screen.getByTestId('pat-rend-prestamos-cifra-texto')).toHaveTextContent('750,00 €', { exact: false });
    expect(screen.getByTestId('pat-rend-despues-cifra-texto')).toHaveTextContent('Más adelante', { exact: false });
    fireEvent.press(screen.getByTestId('pat-rend-ocupacion'));
    expect(screen.getByTestId('ocupacion-dias')).toHaveTextContent('912 de 1460 días-habitación (4 habitaciones)', { exact: false });
    expect(screen.getByTestId('ocupacion-sin-confirmar')).toBeTruthy();
  });
  test('B6/B7 indicadores con su «i»: fórmula con las cifras', async () => {
    montar();
    fireEvent.press(await screen.findByTestId('pat-ficha-pestana-RENDIMIENTO'));
    expect(await screen.findByTestId('kpi-neta-texto')).toHaveTextContent('2,00 %', { exact: false });
    fireEvent.press(screen.getByTestId('kpi-neta-info'));
    expect(screen.getByTestId('indicador-formula')).toHaveTextContent('NOI ÷ valor actual × 100 = 1.400,00 € ÷ 70.000,00 € = 2,00 %', { exact: false });
    fireEvent.press(screen.getByTestId('hoja-indicador-fuera', { includeHiddenElements: true }));
    expect(screen.queryByTestId('hoja-indicador')).toBeNull();
  });
  test('Rendimiento DESCONOCIDO (GAMMA, mi parte sin atribuir): «—» y rentabilidad sin dato', async () => {
    montar(GAMMA, 'GAMMA');
    fireEvent.press(await screen.findByTestId('pat-ficha-pestana-RENDIMIENTO'));
    expect(await screen.findByTestId('pat-rend-noi-cifra-texto')).toHaveTextContent('—', { exact: false });
    expect(screen.getByTestId('pat-rend-noi-cifra-causa')).toHaveTextContent('Hay importes sin saber de quién son.', { exact: false });
    expect(screen.getByTestId('kpi-neta-texto')).toHaveTextContent('—', { exact: false });
  });
  test('B8 Otro periodo: un año completo', async () => {
    const { pat } = montar();
    fireEvent.press(await screen.findByTestId('pat-ficha-pestana-RENDIMIENTO'));
    fireEvent.press(await screen.findByTestId('pat-periodo-OTRO'));
    fireEvent.press(screen.getByTestId('periodo-anio-2025'));
    await waitFor(() => expect(pat.resumen).toHaveBeenLastCalledWith('2025-01-01', '2026-01-01'));
  });
  test('C1/C2/C6 gráfica: serie calculada rotulada, hueco sin barra, tocar un mes y «Ver datos»', async () => {
    const { pat } = montar();
    fireEvent.press(await screen.findByTestId('pat-ficha-pestana-RENDIMIENTO'));
    fireEvent.press(await screen.findByTestId('pat-ver-graficas'));
    expect(await screen.findByTestId('pat-serie-noi-rotulo')).toHaveTextContent('Serie calculada al pedirla: no es un histórico guardado.', { exact: false });
    expect(pat.series).toHaveBeenCalledWith('2026-01-01', '2026-12-13', BETA);
    expect(screen.getByTestId('pat-serie-noi-hueco-2026-11')).toBeTruthy();
    expect(screen.queryByTestId('pat-serie-noi-barra-2026-11')).toBeNull();
    fireEvent.press(screen.getByTestId('pat-serie-noi-mes-2026-10'));
    expect(screen.getByTestId('mes-noi-cifra-texto')).toHaveTextContent('700,00 €', { exact: false });
    fireEvent.press(screen.getByTestId('hoja-mes-cerrar'));
    fireEvent.press(screen.getByTestId('pat-serie-noi-ver-datos'));
    expect(screen.getByTestId('tabla-noi-2026-11-texto')).toHaveTextContent('Sin dato', { exact: false });
  });
  test('D2 Actividad: «no disponible» con su causa', async () => {
    montar();
    fireEvent.press(await screen.findByTestId('pat-ficha-pestana-ACTIVIDAD'));
    expect(screen.getByTestId('pat-ficha-actividad')).toHaveTextContent(/aún no la recibe|aún no lo recibe/);
  });
  test('E14 Más: cada fila pide su acción', async () => {
    const { onGestionar } = montar();
    fireEvent.press(await screen.findByTestId('pat-ficha-pestana-MAS'));
    for (const a of ['EDITAR', 'VALOR', 'TITULARIDAD', 'LO_INVERTIDO', 'CONTRATOS', 'FINANCIACION', 'HISTORICO']) fireEvent.press(screen.getByTestId(`pat-mas-${a}`));
    expect(onGestionar.mock.calls.map((x) => x[0])).toEqual(['EDITAR', 'VALOR', 'TITULARIDAD', 'LO_INVERTIDO', 'CONTRATOS', 'FINANCIACION', 'HISTORICO']);
  });
});

// ------------------------------------------------------------------ C4 / C5
describe('C4 Evolución y C5 Comparar', () => {
  test('C4: dos series calculadas, rotuladas, con hueco y reglas', async () => {
    const pat = cliPat();
    envolver(<EvolucionScreen pat={pat} hoy={HOY} base="MI_PARTE" onBase={jest.fn()} onAtras={jest.fn()} />);
    expect(await screen.findByTestId('serie-neto-rotulo')).toHaveTextContent('Serie calculada', { exact: false });
    expect(screen.getByTestId('serie-noi-rotulo')).toHaveTextContent('Serie calculada', { exact: false });
    expect(screen.getByTestId('serie-neto-hueco-2026-11')).toBeTruthy();
    expect(pat.series).toHaveBeenCalledWith('2026-01-01', HOY);
    fireEvent.press(screen.getByTestId('serie-neto-ver-datos'));
    expect(screen.getByTestId('tabla-neto-2026-11-texto')).toHaveTextContent('Sin dato', { exact: false });
    expect(screen.getByTestId('tabla-neto-2026-11-causa')).toHaveTextContent('La cuenta no tiene movimientos registrados en esa fecha.', { exact: false });
  });
  test('C4 error: reintento', async () => {
    envolver(<EvolucionScreen pat={cliPat({ series: jest.fn().mockResolvedValueOnce(fallo()).mockResolvedValueOnce(ok(serie())) })} hoy={HOY} base="MI_PARTE" onBase={jest.fn()} onAtras={jest.fn()} />);
    fireEvent.press(await screen.findByTestId('pat-evolucion-error'));
    expect(await screen.findByTestId('serie-neto')).toBeTruthy();
  });
  test('C5: una métrica, rotulada; sin dato al final', async () => {
    envolver(<CompararScreen pat={cliPat()} hoy={HOY} base="MI_PARTE" onBase={jest.fn()} onAtras={jest.fn()} />);
    expect(await screen.findByTestId(`comparar-${ALFA}-valor`)).toHaveTextContent('8.000,00 €', { exact: false });
    expect(screen.getByTestId(`comparar-${GAMMA}-sin-dato`)).toBeTruthy();
    expect(screen.getByTestId('pat-comparar-rotulo')).toHaveTextContent('Mi parte', { exact: false });
    fireEvent.press(screen.getByTestId('pat-comparar-metrica-OCUPACION'));
    expect(screen.getByTestId(`comparar-${BETA}-valor`)).toHaveTextContent('62,5 %', { exact: false });
    expect(screen.getByTestId('pat-comparar-rotulo')).toHaveTextContent('ocupación física', { exact: false });
  });
});

// ------------------------------------------------------------------ E1–E5
describe('E1–E5 · Mis deudas', () => {
  const montar = (base: 'MI_PARTE' | 'TOTAL' = 'MI_PARTE', pat = cliPat()) => {
    const onAbrir = jest.fn();
    envolver(<MisDeudasScreen pat={pat} base={base} onBase={jest.fn()} onAtras={jest.fn()} onAbrir={onAbrir} />);
    return { onAbrir };
  };
  test('E1 Mi parte: total parcial, tarjetas por tu parte, ordenadas, la desconocida al final con «—»', async () => {
    montar();
    expect(await screen.findByTestId('pat-deudas-total-texto')).toHaveTextContent('69.800,00 €', { exact: false });
    expect(screen.getByTestId('pat-deudas-total-etiqueta')).toHaveTextContent('parcial', { exact: false });
    expect(texto(`deuda-${HIPO}-pendiente-texto`)).toBe('31.000,00 €');
    expect(texto(`deuda-${HIPO}-intereses-texto`)).toBe('410,20 €');
    expect(texto(`deuda-${SINAPER}-pendiente-texto`)).toBe('—');
    expect(screen.getByTestId(`deuda-${SINAPER}-pendiente-causa`)).toHaveTextContent('Falta el saldo inicial.', { exact: false });
    const orden = screen.getAllByTestId(/^deuda-[0-9a-f-]{36}$/).map((x) => x.props.testID);
    expect(orden).toEqual([`deuda-${PERSONAL}`, `deuda-${HIPO}`, `deuda-${SINAPER}`]);
    expect(screen.getByTestId('pat-deudas-tarjetas')).toHaveTextContent('no se incluyen todavía', { exact: false });
  });
  test('17ae: bajo cada deuda el orden es Cuotas pagadas, Intereses 12 m y Fin; sin dato «—» con causa', async () => {
    montar();
    await screen.findByTestId(`deuda-${HIPO}`);
    const t = screen.getByTestId(`deuda-${HIPO}`);
    const datos = within(t).getAllByTestId(/-(cuotas|intereses|fin)$/).map((x) => String(x.props.testID).split('-').pop());
    expect(datos).toEqual(['cuotas', 'intereses', 'fin']);
    expect(texto(`deuda-${HIPO}-cuotas-texto`)).toBe('—');
    expect(screen.getByTestId(`deuda-${HIPO}-cuotas-etiqueta`)).toHaveTextContent('Sin dato');
    expect(within(screen.getByTestId(`deuda-${HIPO}-cuotas`)).getByText('Cuotas pagadas')).toBeTruthy();
  });
  test('17ae: con el dato, «n de N» (o «n» sin total)', () => {
    const d = (q: any) => ({ cuotas_pagadas: q }) as any;
    expect(cuotasPagadasDeuda(d({ pagadas: 24, total: 360 }))).toEqual({ texto: '24 de 360', etiqueta: null });
    expect(cuotasPagadasDeuda(d({ pagadas: 3, total: null }))).toEqual({ texto: '3', etiqueta: null });
    expect(cuotasPagadasDeuda(d(undefined)).texto).toBe('—');
    expect(cuotasPagadasDeuda(d({ pagadas: 0, total: 12 })).texto).toBe('0 de 12');
  });
  test('E2 Total: hipoteca entera y «Tu parte» bajo el total', async () => {
    montar('TOTAL');
    expect(await screen.findByTestId(`deuda-${HIPO}-pendiente-texto`)).toHaveTextContent('62.000,00 €', { exact: false });
    expect(screen.getByTestId('pat-deudas-tu-parte')).toHaveTextContent('Tu parte: 69.800,00 €', { exact: false });
  });
  test('E3: «parcial» abre lo que falta', async () => {
    montar();
    fireEvent.press(await screen.findByTestId('pat-deudas-total-que-falta'));
    expect(within(screen.getByTestId('hoja-que-falta-deudas')).getByText('Préstamo sin saldo inicial')).toBeTruthy();
    fireEvent.press(screen.getByTestId('hoja-que-falta-deudas-fuera', { includeHiddenElements: true }));
    expect(screen.queryByTestId('hoja-que-falta-deudas')).toBeNull();
  });
  test('E4 Ordenar por intereses', async () => {
    montar();
    fireEvent.press(await screen.findByTestId('pat-deudas-ordenar'));
    fireEvent.press(screen.getByTestId('ordenar-deuda-INTERESES'));
    const orden = screen.getAllByTestId(/^deuda-[0-9a-f-]{36}$/).map((x) => x.props.testID);
    expect(orden).toEqual([`deuda-${HIPO}`, `deuda-${PERSONAL}`, `deuda-${SINAPER}`]);
  });
  test('E5 Terminadas', async () => {
    const { onAbrir } = montar();
    fireEvent.press(await screen.findByTestId('pat-deudas-vista-TERMINADAS'));
    fireEvent.press(screen.getByTestId(`deuda-${TERMINADA}`));
    expect(onAbrir).toHaveBeenCalledWith(TERMINADA);
  });
  test('error: reintento', async () => {
    montar('MI_PARTE', cliPat({ deudas: jest.fn().mockResolvedValueOnce(fallo()).mockResolvedValueOnce(ok(deudas())) }));
    fireEvent.press(await screen.findByTestId('pat-deudas-error'));
    expect(await screen.findByTestId('pat-deudas-total')).toBeTruthy();
  });
});

// ------------------------------------------------------------------ E8–E13
describe('E8–E13 · ficha de la deuda', () => {
  const montar = (id = HIPO, pat = cliPat(), api = cliApi()) => {
    envolver(<FichaDeudaScreen pat={pat} cliente={api} contratos={contratos} nuevoId={nuevoId} id={id} baseInicial="MI_PARTE" etiquetaAtras="Mis deudas" onAtras={jest.fn()} />);
    return { pat, api };
  };
  test('E8 compartida: «Préstamo: 50 % tuyo», selector, pendiente por base, vivienda «Más adelante»', async () => {
    montar();
    expect(await screen.findByTestId('pat-deuda-pendiente-texto')).toHaveTextContent('31.000,00 €', { exact: false });
    expect(screen.getByTestId('pat-ficha-deuda-linea')).toHaveTextContent('Préstamo: 50 % tuyo', { exact: false });
    expect(screen.getByTestId('pat-deuda-vivienda-cifra-texto')).toHaveTextContent('Más adelante', { exact: false });
    expect(screen.getByTestId('pat-deuda-pagadas')).toHaveTextContent('1 de 3', { exact: false });
    fireEvent.press(screen.getByTestId('pat-deuda-base-TOTAL'));
    expect(screen.getByTestId('pat-deuda-pendiente-texto')).toHaveTextContent('62.000,00 €', { exact: false });
  });
  test('E12 100 % tuya: sin selector', async () => {
    montar(PERSONAL);
    await screen.findByTestId('pat-deuda-pendiente-texto');
    expect(screen.queryByTestId('pat-deuda-base-TOTAL')).toBeNull();
  });
  test('Cuotas: solo lectura (E9 fuera)', async () => {
    montar();
    fireEvent.press(await screen.findByTestId('pat-deuda-pestana-CUOTAS'));
    expect(screen.getByTestId('cuota-7')).toHaveTextContent(/Vencida/);
    expect(screen.queryByText('Pagado')).toBeNull();
  });
  test('E10 Actividad: pago de cuota con capital e intereses', async () => {
    montar();
    fireEvent.press(await screen.findByTestId('pat-deuda-pestana-ACTIVIDAD'));
    expect(screen.getByTestId('actividad-h6')).toHaveTextContent(/Cuota 6.*capital 157,70 €.*intereses 118,00 €/);
  });
  test('W-E11: guarda el nombre con la versión leída y relee la ficha', async () => {
    const { pat } = montar();
    fireEvent.press(await screen.findByTestId('pat-deuda-pestana-MAS'));
    expect(screen.getByTestId('pat-deuda-banco')).toHaveTextContent('Banco: Banco Ejemplo', { exact: false });
    fireEvent.press(screen.getByTestId('pat-deuda-banco-nombre'));
    fireEvent.changeText(screen.getByTestId('banco-nombre-nombre'), 'Hipoteca de BETA');
    fireEvent.press(screen.getByTestId('banco-nombre-guardar'));
    await waitFor(() => expect(pat.bancoNombre).toHaveBeenCalledTimes(1));
    expect(pat.bancoNombre.mock.calls[0][1]).toMatchObject({ row_version: 3, nombre: 'Hipoteca de BETA' });
    expect(pat.bancoNombre.mock.calls[0][1]).not.toHaveProperty('banco_tercero_id');
    expect(await screen.findByTestId('pat-ficha-deuda-aviso')).toHaveTextContent('Guardado.', { exact: false });
    expect(pat.deuda).toHaveBeenCalledTimes(2);
  });
  test('W-E11 rechazo: mensaje del servidor y la hoja sigue abierta', async () => {
    montar(HIPO, cliPat({ bancoNombre: jest.fn(async () => rechazo('VERSION_DESFASADA', 'La deuda ha cambiado desde que la abriste. Vuelve a cargarla.')) }));
    fireEvent.press(await screen.findByTestId('pat-deuda-pestana-MAS'));
    fireEvent.press(screen.getByTestId('pat-deuda-banco-nombre'));
    fireEvent.changeText(screen.getByTestId('banco-nombre-nombre'), 'Otro');
    fireEvent.press(screen.getByTestId('banco-nombre-guardar'));
    expect(await screen.findByTestId('banco-nombre-error')).toHaveTextContent('La deuda ha cambiado', { exact: false });
    expect(screen.getByTestId('hoja-banco-nombre')).toBeTruthy();
  });
  test('W-E13: desde la primera cuota por pagar, cuentas en su fecha, guarda y relee', async () => {
    const { pat, api } = montar();
    fireEvent.press(await screen.findByTestId('pat-deuda-pestana-MAS'));
    fireEvent.press(screen.getByTestId('pat-deuda-cuenta-cargo'));
    expect(screen.getByTestId('cuenta-cargo-desde')).toHaveTextContent('Nº 7', { exact: false });
    await waitFor(() => expect(api.cuentasElegibles).toHaveBeenCalledWith('GASTO', '2026-12-01'));
    fireEvent.press(screen.getByTestId('cuenta-cargo-siguiente'));
    expect(screen.getByTestId('cuenta-cargo-desde')).toHaveTextContent('Nº 8', { exact: false });
    fireEvent.press(await screen.findByTestId(`cuenta-cargo-${CUENTA_NUEVA}`));
    fireEvent.press(screen.getByTestId('cuenta-cargo-guardar'));
    await waitFor(() => expect(pat.cuentaCargo).toHaveBeenCalledTimes(1));
    expect(pat.cuentaCargo.mock.calls[0][1]).toMatchObject({ row_version: 3, desde_cuota: 8, cuenta_id: CUENTA_NUEVA });
    expect(await screen.findByTestId('pat-ficha-deuda-aviso')).toHaveTextContent('desde la 8', { exact: false });
  });
  test('W-E13 rechazo: mensaje del servidor', async () => {
    montar(HIPO, cliPat({ cuentaCargo: jest.fn(async () => rechazo('CUENTA_NO_VALIDA_EN_FECHA', 'Esa cuenta no se puede usar para pagar estas cuotas.')) }));
    fireEvent.press(await screen.findByTestId('pat-deuda-pestana-MAS'));
    fireEvent.press(screen.getByTestId('pat-deuda-cuenta-cargo'));
    fireEvent.press(await screen.findByTestId(`cuenta-cargo-${CUENTA_NUEVA}`));
    fireEvent.press(screen.getByTestId('cuenta-cargo-guardar'));
    expect(await screen.findByTestId('cuenta-cargo-error')).toHaveTextContent('Esa cuenta no se puede usar', { exact: false });
  });
  test('error de carga: reintento', async () => {
    montar(HIPO, cliPat({ deuda: jest.fn().mockResolvedValueOnce(fallo()).mockResolvedValueOnce(ok(fichaDeuda())) }));
    fireEvent.press(await screen.findByTestId('pat-ficha-deuda-error'));
    expect(await screen.findByTestId('pat-deuda-pendiente')).toBeTruthy();
  });
});

// ------------------------------------------------------------------ pila y enganche
describe('Pila de Patrimonio y enganche desde Propiedades', () => {
  test('A1 → Deudas → ficha → atrás', async () => {
    const onSalir = jest.fn();
    envolver(<PatrimonioFlujo pat={cliPat()} cliente={cliApi()} contratos={contratos} nuevoId={nuevoId} ahora={() => new Date(2026, 11, 13, 10)} onSalir={onSalir} onGestionar={jest.fn()} />);
    fireEvent.press(await screen.findByTestId('pat-linea-deudas'));
    fireEvent.press(await screen.findByTestId(`deuda-${HIPO}`));
    expect(await screen.findByTestId('pat-ficha-deuda')).toBeTruthy();
    fireEvent.press(screen.getByTestId('pat-ficha-deuda-atras'));
    expect(await screen.findByTestId('pat-deudas')).toBeTruthy();
    fireEvent.press(screen.getByTestId('pat-deudas-atras'));
    fireEvent.press(await screen.findByTestId('pat-resumen-atras'));
    expect(onSalir).toHaveBeenCalled();
  });
  test('Propiedades: «Resumen de patrimonio» abre A1 y E14 «Editar datos» abre la tarea en la ficha de gestión', async () => {
    const vista: VistaPropiedad = {
      id: BETA, nombre: 'BETA', enabled: true, row_version: 1, tipo_propiedad: 'VIVIENDA', fecha_adquisicion: null, superficie_m2: null, superficie_construida_m2: null,
      habitaciones: null, banos: null, tiene_garaje: null, tiene_trastero: null, referencia_catastral: null, incluir_en_rentabilidad: true, notas: null,
      fecha_consulta: HOY, titularidad: { modo: 'DESCONOCIDA', desde: null, partes: [] }, cambio_programado: null, valor_estimado: null,
      referencia_fiscal: null, valor_compra: null, cuota_segun_titularidad: null, valoraciones: [],
    } as unknown as VistaPropiedad;
    const propiedades = {
      listarPropiedades: jest.fn(async () => ok({ propiedades: [] })),
      leerPropiedad: jest.fn(async () => ok({ propiedad: vista })),
    } as unknown as ClientePropiedades;
    const patrimonio = { leerCoste: jest.fn(async () => ok({ coste: null })) } as never;
    envolver(<PropiedadesScreen inicio="LISTA" cliente={cliApi()} propiedades={propiedades} nuevoId={nuevoId} ahora={() => new Date(2026, 11, 13, 10)} onInmersiva={jest.fn()} patrimonio={patrimonio} contratos={contratos} pat={cliPat()} />);
    fireEvent.press(await screen.findByTestId('prop-resumen-patrimonio'));
    fireEvent.press(await screen.findByTestId('pat-linea-viviendas'));
    fireEvent.press(await screen.findByTestId(`vivienda-${BETA}`));
    fireEvent.press(await screen.findByTestId('pat-ficha-pestana-MAS'));
    fireEvent.press(screen.getByTestId('pat-mas-EDITAR'));
    await waitFor(() => expect(propiedades.leerPropiedad).toHaveBeenCalledWith(BETA));
    expect(screen.queryByTestId('pat-ficha')).toBeNull();
  });
});
