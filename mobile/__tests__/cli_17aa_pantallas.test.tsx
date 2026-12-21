// ============================================================
// GAPTO MOBILE 2027
// Fichero: cli_17aa_pantallas.test.tsx
// Ruta: mobile/__tests__/cli_17aa_pantallas.test.tsx
// Descripción: «Te deben y debes» como menú de Patrimonio (decisiones 17aa y 17as; src/screens/TeDebenScreens.tsx y PatrimonioFlujo): el Resumen abre el menú; menú con las dos entradas (total y recuento, «Sin dato» señalada), posición neta que no salda nada, buscador, orden solo si hay fecha de origen, «+90 días» solo con fecha; ficha de contraparte con pestañas Posiciones · Histórico · Más; «Liquidar» solo con flag, acción y tercero; sin llamadas a /saldar con el flag apagado; sin el contenedor, el Resumen conserva la hoja de antes. Datos sintéticos; un solo cliente de lectura (resumen).
// Versión: 0.1.0 (F06 1221 CLI · decisiones 17aa y 17as, regla 17ao)
// ============================================================

import './tiempos_rn';
import { fireEvent, render, screen, within } from '@testing-library/react-native';
import React from 'react';
import { SafeAreaProvider } from 'react-native-safe-area-context';

import type { ClienteApi, Respuesta } from '../src/api/cliente';
import type { ClienteContratos } from '../src/api/contratos';
import type { AgregadoPat, ClientePat, ComponentePat, ResumenPat, TeDebenPat } from '../src/api/patrimonio_pat';
import { PatrimonioFlujo } from '../src/screens/PatrimonioScreens';
import { ContraparteFichaScreen, TeDebenMenuScreen } from '../src/screens/TeDebenScreens';
import { ProveedorTema } from '../src/theme/tema';
import { HOY, resumen } from './b3ui_pat_fixtures';

const METRICAS = { frame: { x: 0, y: 0, width: 393, height: 852 }, insets: { top: 59, left: 0, right: 0, bottom: 34 } };
const ok = <T,>(datos: T) => ({ tipo: 'OK', datos }) as Respuesta<T>;
const envolver = (el: React.ReactElement) => render(<SafeAreaProvider initialMetrics={METRICAS}><ProveedorTema forzar="light">{el}</ProveedorTema></SafeAreaProvider>);

const ag = (estado: AgregadoPat['estado'], importe: string | null, extra: Partial<AgregadoPat> = {}): AgregadoPat => ({ estado, importe, motivos: [], faltan: [], no_incluidos: [], ...extra });
const NA = ag('NO_APLICA', null, { motivos: ['SIN_COMPONENTES'] });
const par = (a: AgregadoPat, b: AgregadoPat = a) => ({ MI_PARTE: a, TOTAL: b });
const pos = (id: string, tipo: string, total: string, nombre: string, fecha?: string): ComponentePat => ({
  tipo: 'POSICION', id, nombre, moneda: 'EUR', estado: 'CONOCIDO', total, mi_parte: total, porcentaje_propio: '100.0000', motivos: [],
  detalle: { tipo, ...(fecha ? { fecha_origen: fecha } : {}) },
});
const cp = (actor: string | null, nombre: string | null, te: AgregadoPat, de: AgregadoPat, posiciones: ComponentePat[], tercero?: string) =>
  ({ actor_id: actor, nombre, ...(tercero ? { tercero_id: tercero } : {}), te_debe: par(te), debes: par(de), posiciones });

const CON_FECHA = [
  cp('a1', 'Ana Prueba', ag('CONOCIDO', '1300.00'), ag('CONOCIDO', '-200.00'),
    [pos('p1', 'DERECHO_COBRO', '600.00', 'Cena de cumpleaños', '2026-06-01'), pos('p2', 'DERECHO_COBRO', '700.00', 'Viaje Demo', '2026-12-01'), pos('p4', 'OBLIGACION_PAGO', '-200.00', 'Entradas', '2026-12-05')], 'ter-ana'),
  cp('m1', 'Marta Demo', ag('CONOCIDO', '3000.00'), NA, [pos('q1', 'DERECHO_COBRO', '3000.00', 'Alquiler prestado', '2026-12-10')]),
  cp(null, null, ag('CONOCIDO', '300.00'), NA, [pos('s1', 'DERECHO_COBRO', '300.00', 'Posición sin contraparte')]),
  cp('x1', 'José Débito', NA, ag('CONOCIDO', '-1400.00'), [pos('d1', 'OBLIGACION_PAGO', '-1400.00', 'Préstamo')]),
];
const SIN_FECHA = CON_FECHA.map((c) => ({ ...c, posiciones: c.posiciones.map((k) => ({ ...k, detalle: { tipo: (k.detalle as { tipo: string }).tipo } })) }));

function datosResumen(contrapartes: TeDebenPat['contrapartes'], over: Partial<TeDebenPat> = {}): ResumenPat {
  const r = resumen();
  return {
    ...r,
    te_deben: {
      ...r.te_deben, exhaustivo: true, motivos_no_exhaustivo: [], te_deben: par(ag('CONOCIDO', '5200.00')), debes: par(ag('CONOCIDO', '-1600.00')), contrapartes, ...over,
    },
  };
}
function cliPat(datos: ResumenPat) {
  return { resumen: jest.fn(async () => ok(datos)) } as unknown as { resumen: jest.Mock } & ClientePat;
}
const cliApi = {} as ClienteApi;
const contratos = {} as ClienteContratos;
let n = 0;
const nuevoId = () => `c1000000-0000-4000-8000-${String(++n).padStart(12, '0')}`;
const ahora = () => new Date(2026, 11, 13, 12);

const montarFlujo = (pat: ClientePat, extra: Partial<React.ComponentProps<typeof PatrimonioFlujo>> = {}) =>
  envolver(<PatrimonioFlujo pat={pat} cliente={cliApi} contratos={contratos} nuevoId={nuevoId} ahora={ahora} onGestionar={jest.fn()} {...extra} />);

describe('17aa · del Resumen al menú', () => {
  test('«Te deben y debes» del Resumen abre el menú propio (no la hoja)', async () => {
    montarFlujo(cliPat(datosResumen(CON_FECHA)));
    fireEvent.press(await screen.findByTestId('pat-linea-te-deben'));
    expect(await screen.findByTestId('te-deben')).toBeTruthy();
    expect(screen.queryByTestId('hoja-te-deben')).toBeNull();
    fireEvent.press(screen.getByTestId('te-deben-atras'));
    expect(await screen.findByTestId('pat-resumen')).toBeTruthy();
  });
});

describe('17aa · menú y listado', () => {
  const montar = (datos: ResumenPat, base: 'MI_PARTE' | 'TOTAL' = 'MI_PARTE') => {
    const pat = cliPat(datos);
    const onAbrir = jest.fn();
    const onBase = jest.fn();
    envolver(<TeDebenMenuScreen pat={pat} hoy={HOY} base={base} onBase={onBase} onAtras={jest.fn()} onAbrir={onAbrir} />);
    return { pat, onAbrir, onBase };
  };
  test('dos entradas con total y recuento; «Sin dato» señalada en Te deben', async () => {
    const { pat } = montar(datosResumen(CON_FECHA));
    expect(await screen.findByTestId('te-deben-menu-TE_DEBEN-cifra-texto')).toHaveTextContent('5.200,00 €');
    expect(screen.getByTestId('te-deben-menu-DEBES-cifra-texto')).toHaveTextContent('−1.600,00 €');
    expect(screen.getByTestId('te-deben-menu-TE_DEBEN-recuento')).toHaveTextContent('3 contrapartes · 1 sin dato');
    expect(screen.getByTestId('te-deben-menu-DEBES-recuento')).toHaveTextContent('2 contrapartes');
    expect(pat.resumen).toHaveBeenCalledTimes(1);
  });
  test('listado de Te deben por importe descendente, con «Sin dato» punteada y neutra', async () => {
    montar(datosResumen(CON_FECHA));
    const lista = await screen.findByTestId('te-deben-lista');
    const ids = within(lista).getAllByTestId(/^contraparte-(?:[^-]+|sin-contraparte)$/).map((x) => x.props.testID);
    expect(ids).toEqual(['contraparte-m1', 'contraparte-a1', 'contraparte-sin-contraparte']);
    expect(within(screen.getByTestId('contraparte-sin-contraparte-avatar')).getByText('?')).toBeTruthy();
    expect(within(screen.getByTestId('contraparte-sin-contraparte')).getByText('Sin dato')).toBeTruthy();
  });
  test('tocar «Debes» cambia el listado; abrir una fila pide la ficha de ese lado', async () => {
    const { onAbrir } = montar(datosResumen(CON_FECHA));
    fireEvent.press(await screen.findByTestId('te-deben-menu-DEBES'));
    expect(screen.queryByTestId('contraparte-m1')).toBeNull();
    fireEvent.press(screen.getByTestId('contraparte-x1'));
    expect(onAbrir).toHaveBeenCalledWith('x1', 'DEBES');
  });
  test('la posición neta es una lectura que no salda nada', async () => {
    montar(datosResumen(CON_FECHA));
    expect(await screen.findByTestId('te-deben-neto-texto')).toHaveTextContent('3.600,00 €');
    expect(within(screen.getByTestId('te-deben-neto')).getByText('Es una lectura: no salda nada.')).toBeTruthy();
  });
  test('con la lectura no exhaustiva la posición neta es «Sin determinar», nunca 0,00 €, y dice que no están todos', async () => {
    montar(datosResumen(CON_FECHA, { exhaustivo: false, motivos_no_exhaustivo: ['SALDOS_NO_EXPUESTOS'] }));
    expect(await screen.findByTestId('te-deben-neto-texto')).toHaveTextContent('Sin determinar');
    expect(screen.getByTestId('te-deben-no-exhaustivo')).toHaveTextContent('Hay saldos que aún no se muestran.', { exact: false });
  });
  test('el buscador filtra sin tildes y dice si nada coincide', async () => {
    montar(datosResumen([...CON_FECHA, cp('j1', 'Álvaro Pérez', ag('CONOCIDO', '10.00'), NA, [])]));
    fireEvent.changeText(await screen.findByTestId('te-deben-buscar'), 'alvaro');
    expect(screen.getByTestId('contraparte-j1')).toBeTruthy();
    expect(screen.queryByTestId('contraparte-m1')).toBeNull();
    fireEvent.changeText(screen.getByTestId('te-deben-buscar'), 'zzzz');
    expect(screen.getByTestId('te-deben-vacio')).toHaveTextContent('Ninguna contraparte coincide con la búsqueda.');
  });
  test('sin fecha de origen no hay «+90 días» ni selector de antigüedad', async () => {
    montar(datosResumen(SIN_FECHA));
    await screen.findByTestId('te-deben-lista');
    expect(screen.queryByTestId('contraparte-a1-antigua')).toBeNull();
    expect(screen.queryByTestId('te-deben-orden-ANTIGUEDAD')).toBeNull();
  });
  test('con fecha de origen: «+90 días» solo en la antigua y orden por antigüedad disponible', async () => {
    montar(datosResumen(CON_FECHA));
    await screen.findByTestId('te-deben-lista');
    expect(screen.getByTestId('contraparte-a1-antigua')).toHaveTextContent('+90 días');
    expect(screen.queryByTestId('contraparte-m1-antigua')).toBeNull();
    fireEvent.press(screen.getByTestId('te-deben-orden-ANTIGUEDAD'));
    const ids = within(screen.getByTestId('te-deben-lista')).getAllByTestId(/^contraparte-(?:[^-]+|sin-contraparte)$/).map((x) => x.props.testID);
    expect(ids[0]).toBe('contraparte-a1');
    expect(ids[ids.length - 1]).toBe('contraparte-sin-contraparte');
  });
  test('en Total se avisa de que lo que os debéis entre cotitulares se anula', async () => {
    montar(datosResumen(CON_FECHA), 'TOTAL');
    expect(await screen.findByTestId('te-deben-nota-total')).toBeTruthy();
  });
  test('error de carga: reintento', async () => {
    const pat = { resumen: jest.fn().mockResolvedValueOnce({ tipo: 'INDETERMINADO', mensaje: 'No hay conexión con el servidor.' }).mockResolvedValueOnce(ok(datosResumen(CON_FECHA))) } as unknown as ClientePat;
    envolver(<TeDebenMenuScreen pat={pat} hoy={HOY} base="MI_PARTE" onBase={jest.fn()} onAtras={jest.fn()} onAbrir={jest.fn()} />);
    fireEvent.press(await screen.findByTestId('te-deben-error'));
    expect(await screen.findByTestId('te-deben-lista')).toBeTruthy();
  });
});

describe('17aa · ficha de contraparte', () => {
  const montar = (datos: ResumenPat, clave: string, lado: 'TE_DEBEN' | 'DEBES', extra: Partial<React.ComponentProps<typeof ContraparteFichaScreen>> = {}) => {
    const pat = cliPat(datos);
    envolver(<ContraparteFichaScreen pat={pat} hoy={HOY} clave={clave} ladoInicial={lado} baseInicial="MI_PARTE" onAtras={jest.fn()} {...extra} />);
    return pat;
  };
  test('Posiciones: total, recuento, posiciones abiertas con «+90 días» y la nota del otro lado', async () => {
    montar(datosResumen(CON_FECHA), 'a1', 'TE_DEBEN');
    expect(await screen.findByTestId('contraparte-total-texto')).toHaveTextContent('1.300,00 €');
    expect(screen.getByTestId('contraparte-recuento')).toHaveTextContent('2 posiciones abiertas');
    expect(screen.getByTestId('posicion-p1-antigua')).toBeTruthy();
    expect(screen.queryByTestId('posicion-p2-antigua')).toBeNull();
    expect(screen.queryByTestId('posicion-p4')).toBeNull();
    expect(screen.getByTestId('contraparte-nota')).toHaveTextContent('También le debes 200,00 €.', { exact: false });
    expect(screen.getByTestId('contraparte-nota')).toHaveTextContent('no salda nada', { exact: false });
  });
  test('con los dos lados se puede cambiar de «Te debe» a «Le debes»', async () => {
    montar(datosResumen(CON_FECHA), 'a1', 'TE_DEBEN');
    fireEvent.press(await screen.findByTestId('contraparte-lado-DEBES'));
    expect(screen.getByTestId('contraparte-total-texto')).toHaveTextContent('−200,00 €');
    expect(screen.getByTestId('posicion-p4')).toBeTruthy();
  });
  test('Histórico y Notas dicen que llegarán más adelante (sin inventar)', async () => {
    montar(datosResumen(CON_FECHA), 'a1', 'TE_DEBEN');
    fireEvent.press(await screen.findByTestId('contraparte-pestana-HISTORICO'));
    expect(screen.getByTestId('contraparte-historico')).toHaveTextContent('El histórico de liquidaciones llegará más adelante.', { exact: false });
    fireEvent.press(screen.getByTestId('contraparte-pestana-MAS'));
    expect(screen.getByTestId('contraparte-notas')).toHaveTextContent('llegarán más adelante', { exact: false });
  });
  test('«Sin dato»: Más dice que asignar contraparte llegará más adelante (fuera de la v1)', async () => {
    montar(datosResumen(CON_FECHA), 'sin-contraparte', 'TE_DEBEN');
    fireEvent.press(await screen.findByTestId('contraparte-pestana-MAS'));
    expect(screen.getByTestId('contraparte-asignar')).toHaveTextContent('Asignar una contraparte', { exact: false });
  });
  test('una contraparte que ya no está dice que no aparece', async () => {
    montar(datosResumen(CON_FECHA), 'ya-no-existe', 'TE_DEBEN');
    expect(await screen.findByTestId('contraparte-no-encontrada')).toBeTruthy();
  });
  test('Liquidar: con el flag real (apagado) no hay botón aunque haya acción y tercero', async () => {
    const onLiquidar = jest.fn();
    montar(datosResumen(CON_FECHA), 'a1', 'TE_DEBEN', { onLiquidar });
    await screen.findByTestId('contraparte-total-texto');
    expect(screen.queryByTestId('contraparte-liquidar')).toBeNull();
    expect(onLiquidar).not.toHaveBeenCalled();
  });
  test('Liquidar: con flag, acción y tercero, abre A2 con el tercero y el nombre', async () => {
    const onLiquidar = jest.fn();
    montar(datosResumen(CON_FECHA), 'a1', 'TE_DEBEN', { onLiquidar, saldarVisible: true });
    fireEvent.press(await screen.findByTestId('contraparte-liquidar'));
    expect(onLiquidar).toHaveBeenCalledWith({ terceroId: 'ter-ana', nombre: 'Ana Prueba' });
  });
  test('Liquidar: sin tercero conocido (L-PAT-F aún no lo envía) no hay botón; tampoco en «Le debes»', async () => {
    const onLiquidar = jest.fn();
    montar(datosResumen(CON_FECHA), 'm1', 'TE_DEBEN', { onLiquidar, saldarVisible: true });
    await screen.findByTestId('contraparte-total-texto');
    expect(screen.queryByTestId('contraparte-liquidar')).toBeNull();
  });
  test('Liquidar: en «Le debes» no se ofrece cobrar', async () => {
    montar(datosResumen(CON_FECHA), 'a1', 'DEBES', { onLiquidar: jest.fn(), saldarVisible: true });
    await screen.findByTestId('contraparte-total-texto');
    expect(screen.queryByTestId('contraparte-liquidar')).toBeNull();
  });
});

describe('17aa · integración en la pila de Patrimonio', () => {
  test('Resumen → menú → ficha de contraparte → atrás → menú', async () => {
    const pat = cliPat(datosResumen(CON_FECHA));
    montarFlujo(pat);
    fireEvent.press(await screen.findByTestId('pat-linea-te-deben'));
    fireEvent.press(await screen.findByTestId('contraparte-a1'));
    expect(await screen.findByTestId('contraparte-ficha')).toBeTruthy();
    fireEvent.press(screen.getByTestId('contraparte-ficha-atras'));
    expect(await screen.findByTestId('te-deben')).toBeTruthy();
  });
  test('con el flag apagado el flujo nunca pinta Liquidar ni llama a saldar', async () => {
    const onSaldar = jest.fn();
    montarFlujo(cliPat(datosResumen(CON_FECHA)), { onSaldar });
    fireEvent.press(await screen.findByTestId('pat-linea-te-deben'));
    fireEvent.press(await screen.findByTestId('contraparte-a1'));
    await screen.findByTestId('contraparte-total-texto');
    expect(screen.queryByTestId('contraparte-liquidar')).toBeNull();
    expect(onSaldar).not.toHaveBeenCalled();
  });
});
