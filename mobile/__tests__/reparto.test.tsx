// ============================================================
// GAPTO MOBILE 2027
// Fichero: reparto.test.tsx
// Ruta: mobile/__tests__/reparto.test.tsx
// Descripción: Reparto, pagador real y posiciones (F05-06 M3 §B2; lámina REP v0.2; F05 §57). Dominio puro (partes iguales con el céntimo en la última fila, falta por repartir sin completar solo, lo que falta, payload sellado, deudas previstas, neto «Sin determinar», corrección solo de importes). Pantallas por estado: gasto pagado por otra persona (A1/A2: selector solo de personas E7, «Sí, le debo» / «No» / «No lo sé», revisión en cuatro bloques), cena repartida (B1–B4: «A partes iguales», «¿Te deben su parte?», revisión), reparto incompleto en oscuro (D1), envío (doble toque, INDETERMINADO con la MISMA identidad, rechazo), éxito con «Pendiente con»; «Pendiente con» (C1, C4, D2), cobro (C3), pago sin tercero (E8) y perdón; «Corregir reparto» (E6) con lo excluido atenuado y su motivo, revisión de impacto, motivo obligatorio, rechazos en lenguaje llano e INDETERMINADO sin reintento; detalle de la Actividad y registro («Repartir» / «Otra persona»).
// Versión: 0.8.0 (MANT D18, lote 40): se elimina el jest.setTimeout(30000) propio; el límite (90 s) lo fija solo tiempos_rn (R-TEST-TIMEOUT); sin cambios de aserciones.
//   previa: 0.1.0 (F05-06 M3 §B2)
// v0.1.1 (F05-06 M3 CORR-01, R-M3-05): dos personas con la misma parte; cada «Pendiente con» señala a su persona por el `tercero_id` del servidor, también con las posiciones en otro orden.
// Versión: 0.2.0 (MANT-M5-ARNESES, AJ-M5-CIERRE-06): importa `tiempos_rn` (30 s por test y 5 s de `waitFor`/`findBy`) contra la intermitencia en frío de las suites de pantalla; sin cambios de aserciones.
// Versión: 0.3.0 (F05-D051 paso 2; F05 §65.4 contrato HTTP Q4/Q4-H2): fixtures wire con `apertura_indeterminada` (y `estado` en PosicionDeParte); sin cambios de aserciones.
// Versión: 0.4.0 (F05-D051 paso 8; lámina B D-F0507L-03): bloque «Lámina B» con los tres estados de una posición (pendiente con saldo desconocido, CERRADA con importe inicial conocido y CERRADA con importe inicial desconocido) en «Corregir reparto» y en «Pendiente con» (lista y éxito), en claro y oscuro, con su etiqueta accesible; el éxito de una CERRADA pasa a «0,00 € · Saldado. Ya no queda nada pendiente.».
// Versión: 0.5.0 (F05-D052 paso 3 · lámina B, F05 §66.2, AJ-F0507G3-06): el texto es «Saldo inicial desconocido» (saldo con el que empezó el seguimiento, solo con `apertura_indeterminada`); C4: una pendiente con saldo desconocido ya no dice «Saldo inicial desconocido» (se derivaba de `saldo === null`).
// Versión: 0.6.0 (F05-D052 paso 2 · R6, F05 §66.A.10): bloque «R6»: igualdad con alguna parte sin indicar (aviso propio y «Revisar» bloqueado), exceso (su error) y suma incompleta (admitida) distinguidos; rechazo del servidor con el código estable explicado con el texto propio.
// Versión: 0.7.0 (F06 T1 UX-1 · M-08, Q-UX-04): en «Revisar» del gasto compartido, «Nueva obligación» → «Se lo tienes que devolver» y «Nuevo derecho de cobro» → «Te lo tiene que devolver»; aserción del título «Reparto» del bloque `revision-tu-parte` y de la maquetación de la fila de deuda (encoge: flexShrink 1, minWidth 0).
// Versión: 0.8.0 (F06 T6 · S2 FORM-AGIL; F09 0.55 §12.107.1 puntos 1 y 2): los controles se buscan con `ver`/`verPronto` (form_agil.ts), que tocan antes la línea de «Se registrará así», «Más opciones» o «‹ Exprés» como haría el usuario. Mismas aserciones; las de ausencia siguen con queryByTestId.
// Versión: 0.9.0 (F06 T6 · 8b, W1′ de ADENDA_06; D-8b-02): «Cancelar» del cobro de «Pendiente con…» solo pregunta si se ha cambiado algo, con el panel de gasto e ingreso.
// Versión: 0.10.0 (F06 UXF N3 D3–D5, CONTRATO_N3_D3_D5_v0.4 (d3d0d3cf…2a5a) + ADENDA_CONTRATO_N3_v0.4-A (fcdba7cd…d61b) §7.5; rama t6-n3-d3d5, sin integrar): se AÑADEN los oráculos de wire del par «Sí, me lo debe / No, invitado» (variante visual `segmento` de N3): nulo sin envío, alternancia y `me_debe` emitido. Solo usan `testID` que N3 no cambia: los mismos bytes se ejecutan sobre B y sobre la punta. Sin cambios en los tests existentes.
// ============================================================

import './tiempos_rn';
import { act, fireEvent, render, screen, waitFor, within } from '@testing-library/react-native';
import React from 'react';
import { StyleSheet } from 'react-native';
import { SafeAreaProvider } from 'react-native-safe-area-context';

import type { ClienteApi, DetalleActividad, FilaActividad } from '../src/api/cliente';
import {
  BaseCompartido,
  CODIGO_SIN_MARGEN,
  FALTA_SIN_MARGEN,
  MOTIVO_NO_CORREGIBLE,
  sinMargenParaDesconocido,
  TEXTO_REPARTO_SIN_MARGEN,
  componerCorreccion,
  componerPayload,
  deudasPrevistas,
  faltaCompartido,
  faltaCorreccion,
  FormularioCompartido,
  motivoRechazoCorreccion,
  partesIguales,
  PendienteConPersona,
  RepartoDeHecho,
  resumenReparto,
  TEXTO_SALDO_INICIAL_DESCONOCIDO,
  TEXTO_NETO_SIN_DETERMINAR,
  TEXTO_SIN_TERCERO_PAGA,
  TEXTO_SOLO_PERSONAS,
  textoNeto,
  textoPosicion,
} from '../src/domain/reparto';
import { ActividadScreen } from '../src/screens/ActividadScreen';
import { CorregirRepartoScreen } from '../src/screens/CorregirRepartoScreen';
import { GastoCompartidoScreen } from '../src/screens/GastoCompartidoScreen';
import { PendienteConScreen } from '../src/screens/PendienteConScreen';
import { RegistroGastoScreen } from '../src/screens/RegistroGastoScreen';
import { ProveedorTema } from '../src/theme/tema';
import { colores } from '../src/theme/tokens';

import { clienteCategoriasStub } from './fixtures_categorias';
import { ver, verPronto } from './form_agil';

jest.mock('expo-font', () => ({ ...jest.requireActual('expo-font'), isLoaded: () => true }));

const AHORA = () => new Date(2026, 9, 10, 10, 0, 0);
const HOY = '2026-10-10';

const BASE_CENA: BaseCompartido = {
  importe: '44.50', fechaHecho: '2026-10-09', presupuestable: true, categoria: { estado: 'CATEGORIA', categoria_id: 'rest', magnitudes: [] },
  categoriaNombre: 'Restaurantes', terceroId: 'tagliatella', terceroNombre: 'La Tagliatella', nota: 'Cena con amigos', cuentaId: null,
};
const BASE_PELU: BaseCompartido = { ...BASE_CENA, importe: '15.00', fechaHecho: '2026-10-03', categoriaNombre: 'Cuidado personal', terceroId: 'lola', terceroNombre: 'Peluquería Lola', nota: null };
const CUENTAS = [{ cuenta_id: 'bbva', nombre: 'Tarjeta BBVA', moneda: 'EUR' }, { cuenta_id: 'efectivo', nombre: 'Efectivo', moneda: 'EUR' }];
const TERCEROS = [
  { id: 'tania', nombre: 'Tania', naturaleza: 'PERSONA', enabled: true, row_version: 1, usos: 12 },
  { id: 'carlos', nombre: 'Carlos', naturaleza: 'PERSONA', enabled: true, row_version: 1, usos: 4 },
  { id: 'lola', nombre: 'Peluquería Lola', naturaleza: 'EMPRESA', enabled: true, row_version: 1, usos: 3 },
  { id: 'simon', nombre: 'Simón', naturaleza: 'PERSONA', enabled: false, row_version: 2, usos: 2 },
];

function cliente(o: Partial<ClienteApi> = {}): ClienteApi {
  return {
    ...clienteCategoriasStub(),
    registrarGastoPagado: jest.fn(),
    cuentasPago: jest.fn(),
    gastoMes: jest.fn(),
    cuentasElegibles: jest.fn(async (op: string) => ({ tipo: 'OK', datos: { operacion: op, cuentas: CUENTAS } }) as any),
    listarTerceros: jest.fn(async () => ({ tipo: 'OK', datos: { terceros: TERCEROS } }) as any),
    registrarGastoCompartido: jest.fn(async (pl: any) => ({ tipo: 'OK', datos: {
      intencion_id: pl.intencion_id, hecho_id: pl.intencion_id, idempotente: false, importe: pl.importe, moneda: 'EUR', estado_atribucion: 'COMPLETA',
      tu_parte: pl.reparto.modo === 'SOLO_MIO' ? pl.importe : pl.reparto.mi_parte, movimiento: pl.pagado_por.tipo === 'CUENTA' ? `-${pl.importe}` : null,
      posiciones: pl.pagado_por.tipo === 'PERSONA' && pl.pagado_por.le_debo === 'SI'
        ? [{ entidad_id: 'pos-o', tipo: 'OBLIGACION_PAGO', tercero_id: pl.pagado_por.tercero_id, importe: pl.importe }]
        : (pl.reparto.partes ?? []).filter((x: any) => x.me_debe === 'SI').map((x: any) => ({ entidad_id: `pos-${x.tercero_id}`, tipo: 'DERECHO_COBRO', tercero_id: x.tercero_id, importe: x.importe })),
      aviso: '' } }) as any),
    ...o,
  } as ClienteApi;
}

function envolver(ui: React.ReactElement, forzar?: 'dark' | 'light') {
  return render(
    <SafeAreaProvider initialMetrics={{ frame: { x: 0, y: 0, width: 393, height: 852 }, insets: { top: 0, left: 0, right: 0, bottom: 0 } }}>
      <ProveedorTema forzar={forzar}>{ui}</ProveedorTema>
    </SafeAreaProvider>,
  );
}

let n = 0;
const nuevoId = () => `00000000-0000-4000-8000-${String(++n).padStart(12, '0')}`;
const plano = () => JSON.stringify(screen.toJSON());

// ================================================================== dominio
describe('dominio', () => {
  const form = (o: Partial<FormularioCompartido> = {}): FormularioCompartido => ({
    modo: 'REPARTIR',
    filas: [
      { terceroId: null, nombre: 'Tú', importeTexto: '14,50', meDebe: null },
      { terceroId: 'tania', nombre: 'Tania', importeTexto: '15,00', meDebe: 'SI' },
      { terceroId: 'carlos', nombre: 'Carlos', importeTexto: '15,00', meDebe: 'NO' },
    ],
    pagador: { tipo: 'CUENTA', cuentaId: 'bbva' },
    ...o,
  });

  test('D-REP-04: a partes iguales con el céntimo sobrante en la última fila', () => {
    expect(partesIguales('44.50', 3)).toEqual(['14.83', '14.83', '14.84']);
    expect(partesIguales('10.00', 2)).toEqual(['5.00', '5.00']);
    expect(partesIguales('0.01', 2)).toEqual(['0.00', '0.01']);
  });

  test('D-REP-03 / G3: lo que falta queda sin indicar y nunca se completa solo; lo que excede se señala', () => {
    const f = form();
    f.filas[2].importeTexto = '';
    expect(resumenReparto('44.50', f.filas)).toEqual({ repartido: '29.50', falta: '15.00', sinIndicar: true, excede: false, invalidas: 0 });
    f.filas[2].importeTexto = '20';
    expect(resumenReparto('44.50', f.filas).excede).toBe(true);
    expect(faltaCompartido('44.50', f)).toContain('un reparto que no supere el total');
  });

  test('D-REP-05 / INV-04: sin respuesta no se revisa; «Sí» exige importe; con otra persona pagando no se pregunta', () => {
    const f = form();
    f.filas[1].meDebe = null;
    expect(faltaCompartido('44.50', f)).toEqual(['si Tania te debe su parte']);
    f.filas[1] = { ...f.filas[1], meDebe: 'SI', importeTexto: '' };
    expect(faltaCompartido('44.50', f)).toEqual(['la parte de Tania']);
    const g = form({ pagador: { tipo: 'PERSONA', terceroId: 'tania', nombre: 'Tania', leDebo: 'SI' } });
    g.filas[0].importeTexto = '';
    expect(faltaCompartido('44.50', g)).toEqual(['tu parte, para saber cuánto le debes']);
  });

  test('payload sellado: vacío = null (sin indicar), «me_debe» solo si pagué yo, comercio y nota', () => {
    const f = form();
    f.filas[2].importeTexto = '';
    f.filas[2].meDebe = 'NO';
    const pl = componerPayload(BASE_CENA, f, 'id-1');
    expect(pl).toEqual({
      intencion_id: 'id-1', importe: '44.50', moneda: 'EUR', fecha_hecho: '2026-10-09', presupuestable: true,
      categoria: BASE_CENA.categoria, tercero_id: 'tagliatella', nota: 'Cena con amigos',
      pagado_por: { tipo: 'CUENTA', cuenta_id: 'bbva' },
      reparto: { modo: 'REPARTIR', mi_parte: '14.50', partes: [{ tercero_id: 'tania', importe: '15.00', me_debe: 'SI' }, { tercero_id: 'carlos', importe: null, me_debe: 'NO' }] },
    });
    const pelu = componerPayload(BASE_PELU, form({ modo: 'SOLO_MIO', pagador: { tipo: 'PERSONA', terceroId: 'tania', nombre: 'Tania', leDebo: 'NO_LO_SE' } }), 'id-2');
    expect(pelu.reparto).toEqual({ modo: 'SOLO_MIO' });
    expect(pelu.pagado_por).toEqual({ tipo: 'PERSONA', tercero_id: 'tania', le_debo: 'NO_LO_SE' });
    expect('nota' in pelu).toBe(false);
    expect(() => componerPayload(BASE_CENA, form({ pagador: { tipo: 'CUENTA', cuentaId: null } }), 'x')).toThrow();
  });

  test('deudas previstas: solo con «Sí»', () => {
    expect(deudasPrevistas(BASE_CENA, form())).toEqual([{ quien: 'Tania', sentido: 'TE_DEBE', importe: '15.00' }]);
    const pelu = form({ modo: 'SOLO_MIO', pagador: { tipo: 'PERSONA', terceroId: 'tania', nombre: 'Tania', leDebo: 'SI' } });
    expect(deudasPrevistas(BASE_PELU, pelu)).toEqual([{ quien: 'Tania', sentido: 'LE_DEBES', importe: '15.00' }]);
    expect(deudasPrevistas(BASE_PELU, { ...pelu, pagador: { ...pelu.pagador, leDebo: 'NO_LO_SE' } as any })).toEqual([]);
  });

  test('D-REP-07/09: el neto no salda nada y con un saldo desconocido es «Sin determinar», nunca 0,00 €', () => {
    expect(textoNeto({ neto: '0.00', neto_estado: 'DETERMINADO' })).toBe('Neto: 0,00 €. Es un cálculo: no salda nada. Cada cosa sigue pendiente hasta que registres un cobro, un pago o la perdones.');
    expect(textoNeto({ neto: null, neto_estado: 'INDETERMINADO' })).toBe(TEXTO_NETO_SIN_DETERMINAR);
    expect(TEXTO_NETO_SIN_DETERMINAR).not.toContain('0,00');
  });

  test('corrección: solo importes de quien ya está, misma suma, nunca 0, motivo obligatorio', () => {
    const r: RepartoDeHecho = { hecho_id: 'h', row_version: 3, importe: '44.50', estado_atribucion: 'COMPLETA', corregible: true, motivo: null, partes: [
      { atribucion_id: 'a-yo', es_yo: true, tercero_id: null, nombre: 'Tú', importe: '14.50', posicion: null },
      { atribucion_id: 'a-tania', es_yo: false, tercero_id: 'tania', nombre: 'Tania', importe: '15.00', posicion: { entidad_id: 'p', tipo: 'DERECHO_COBRO', saldo: '15.00', estado: 'ACTIVA', apertura_indeterminada: false } },
      { atribucion_id: 'a-carlos', es_yo: false, tercero_id: 'carlos', nombre: 'Carlos', importe: '15.00', posicion: null },
    ] };
    expect(faltaCorreccion(r, { 'a-yo': '9,50' }, 'x')).toEqual(['que las partes sumen lo mismo que antes (44,50 €)']);
    expect(faltaCorreccion(r, { 'a-yo': '29,50', 'a-carlos': '0' }, 'x')[0]).toMatch(/importes válidos/);
    expect(faltaCorreccion(r, { 'a-yo': '9,50', 'a-tania': '20' }, ' ')).toEqual(['el motivo']);
    expect(componerCorreccion(r, { 'a-yo': '9,50', 'a-tania': '20', 'a-carlos': '15,00' }, ' Me equivoqué ')).toEqual({
      row_version: 3, motivo: 'Me equivoqué', partes: [{ atribucion_id: 'a-yo', importe: '9.50' }, { atribucion_id: 'a-tania', importe: '20.00' }],
    });
  });

  test('rechazos de la corrección en lenguaje llano, sin códigos', () => {
    expect(motivoRechazoCorreccion('REPARTO_NO_CORREGIBLE', { motivo: 'ORIGEN_IMPORTADO' })).toMatch(/versión anterior/);
    expect(motivoRechazoCorreccion('CORRECCION_AGREGADA_REQUERIDA', { motivo: 'REPARTO_CAMBIA_POSICIONES' })).toMatch(/todavía no se puede corregir aquí/);
    expect(motivoRechazoCorreccion('EXCEDE_SALDO_DEL_DERECHO')).toMatch(/por debajo de lo que ya se ha pagado/);
    expect(motivoRechazoCorreccion('LO_QUE_SEA')).not.toMatch(/[A-Z]{2,}_/);
  });
});

// ================================================================== A · peluquería
async function elegirPersona(nombre: string) {
  await verPronto('selector-persona');
  fireEvent.press(await screen.findByLabelText(nombre));
}

describe('A · pagado por otra persona', () => {
  test('A1: «Otra persona» pregunta quién pagó (solo personas activas) y si le debes; «No lo sé» no crea deuda', async () => {
    const c = cliente();
    envolver(<GastoCompartidoScreen cliente={c} nuevoId={nuevoId} base={BASE_PELU} inicial={{ repartir: false, otraPersona: true }} onVolver={jest.fn()} onCerrar={jest.fn()} />);
    expect(await screen.findByText('Peluquería Lola')).toBeTruthy();
    fireEvent.press(ver('pagador-persona'));
    await verPronto('selector-persona');
    expect(screen.getByText(TEXTO_SOLO_PERSONAS)).toBeTruthy();
    expect(screen.getByLabelText('Tania')).toBeTruthy();
    expect(screen.queryByTestId('persona-lola')).toBeNull(); // empresa
    expect(screen.queryByTestId('persona-simon')).toBeNull(); // desactivada
    fireEvent.press(screen.getByLabelText('Tania'));
    expect(await screen.findByText('¿Le debes este dinero a Tania?')).toBeTruthy();
    expect(screen.getByText('Sí, le debo 15,00 €')).toBeTruthy();
    expect(ver('pagador-no-sale-dinero')).toBeTruthy();
    expect(ver('compartido-revisar').props.accessibilityState?.disabled).toBe(true);
    fireEvent.press(ver('le-debo-no-lo-se'));
    expect(ver('le-debo-no-lo-se-texto')).toBeTruthy();
    fireEvent.press(ver('compartido-revisar'));
    expect(await verPronto('compartido-revision')).toBeTruthy();
    expect(screen.getByText('Pagó Tania')).toBeTruthy();
    expect(ver('revision-sin-deudas')).toBeTruthy();
  });

  test('A2: con «Sí», revisión en cuatro bloques y una sola llamada OP-22 con la obligación', async () => {
    const c = cliente();
    const onCerrar = jest.fn();
    envolver(<GastoCompartidoScreen cliente={c} nuevoId={nuevoId} base={BASE_PELU} inicial={{ repartir: false, otraPersona: true }} onVolver={jest.fn()} onCerrar={onCerrar} />);
    fireEvent.press(await verPronto('pagador-persona'));
    await elegirPersona('Tania');
    fireEvent.press(await verPronto('le-debo-si'));
    fireEvent.press(ver('compartido-revisar'));
    for (const b of ['revision-gasto', 'revision-tu-parte', 'revision-dinero', 'revision-deudas']) expect(await verPronto(b)).toBeTruthy();
    expect(screen.getByText('Le debes a Tania')).toBeTruthy();
    expect(screen.getByText('Se lo tienes que devolver')).toBeTruthy(); // UX-1 M-08 (Q-UX-04); antes «Nueva obligación»
    // UX-1 M-08: el bloque se titula «Reparto» (mismo testID) y la fila de la deuda encoge dentro de su fila (no se sale de la tarjeta).
    expect(within(ver('revision-tu-parte')).getByText('Reparto')).toBeTruthy();
    expect(within(ver('revision-tu-parte')).queryByText('Tu parte')).toBeNull();
    expect(StyleSheet.flatten(ver('revision-deuda-LE_DEBES').props.style)).toMatchObject({ flexShrink: 1, minWidth: 0 });
    expect(within(ver('revision-dinero')).getByText('No sale dinero de tus cuentas')).toBeTruthy();
    fireEvent.press(ver('registrar-compartido'));
    await verPronto('compartido-exito');
    expect(c.registrarGastoCompartido).toHaveBeenCalledTimes(1);
    expect((c.registrarGastoCompartido as jest.Mock).mock.calls[0][0]).toMatchObject({ pagado_por: { tipo: 'PERSONA', tercero_id: 'tania', le_debo: 'SI' }, reparto: { modo: 'SOLO_MIO' } });
    expect(screen.getByText('No sale dinero de tus cuentas')).toBeTruthy();
    fireEvent.press(ver('compartido-ver-pendiente-tania'));
    expect(onCerrar).toHaveBeenCalledWith(true, { terceroId: 'tania', nombre: 'Tania' });
  });

  test('E7: «+ Crear persona» da de alta un tercero PERSONA y lo elige', async () => {
    const altaTercero = jest.fn(async (x: any) => ({ tipo: 'OK', datos: { tercero: { ...x, enabled: true, row_version: 1 }, idempotente: false, modificadas: [] } }) as any);
    const c = cliente({ altaTercero });
    envolver(<GastoCompartidoScreen cliente={c} nuevoId={nuevoId} base={BASE_PELU} inicial={{ repartir: false, otraPersona: true }} onVolver={jest.fn()} onCerrar={jest.fn()} />);
    fireEvent.press(await verPronto('pagador-persona'));
    await verPronto('selector-persona');
    fireEvent.changeText(ver('selector-persona-buscar'), 'Marta');
    fireEvent.press(ver('selector-persona-crear'));
    expect(await screen.findByText('¿Le debes este dinero a Marta?')).toBeTruthy();
    expect(altaTercero).toHaveBeenCalledWith(expect.objectContaining({ nombre: 'Marta', naturaleza: 'PERSONA' }));
  });

  test('«Cambiar» vuelve al registro; «Cancelar» cierra sin registrar', async () => {
    const onVolver = jest.fn();
    const onCerrar = jest.fn();
    envolver(<GastoCompartidoScreen cliente={cliente()} nuevoId={nuevoId} base={BASE_PELU} inicial={{ repartir: false, otraPersona: true }} onVolver={onVolver} onCerrar={onCerrar} />);
    fireEvent.press(await verPronto('compartido-cambiar'));
    expect(onVolver).toHaveBeenCalled();
    fireEvent.press(ver('compartido-cancelar'));
    expect(onCerrar).toHaveBeenCalledWith(false);
  });
});

// ================================================================== B · cena
async function cenaHastaReparto(c: ClienteApi, forzar?: 'dark', onCerrar: jest.Mock = jest.fn()) {
  envolver(<GastoCompartidoScreen cliente={c} nuevoId={nuevoId} base={BASE_CENA} inicial={{ repartir: true, otraPersona: false }} onVolver={jest.fn()} onCerrar={onCerrar} />, forzar);
  await verPronto('compartido-reparto');
  for (const nombre of ['Tania', 'Carlos']) {
    fireEvent.press(ver('reparto-anadir'));
    await elegirPersona(nombre);
    await verPronto(`reparto-fila-${nombre.toLowerCase()}`);
  }
}

// ================================================================== R6 (F05 §66.A.10)
describe('R6 · sin margen para una parte sin indicar', () => {
  const filas = (yo: string, tania: string, carlos: string) => [
    { terceroId: null, nombre: 'Tú', importeTexto: yo, meDebe: null },
    { terceroId: 'tania', nombre: 'Tania', importeTexto: tania, meDebe: 'SI' as const },
    { terceroId: 'carlos', nombre: 'Carlos', importeTexto: carlos, meDebe: 'NO' as const },
  ];
  const form = (yo: string, tania: string, carlos: string): FormularioCompartido => ({ modo: 'REPARTIR', filas: filas(yo, tania, carlos), pagador: { tipo: 'CUENTA', cuentaId: 'bbva' } });

  test('dominio: igualdad con alguna sin indicar → R6; exceso → su error; suma incompleta → admitida', () => {
    // Igualdad: las indicadas suman el total y Carlos queda sin indicar.
    expect(sinMargenParaDesconocido('44.50', filas('14,50', '30', ''))).toBe(true);
    expect(faltaCompartido('44.50', form('14,50', '30', ''))).toEqual([FALTA_SIN_MARGEN]);
    // Basta con que la desconocida sea la tuya.
    expect(sinMargenParaDesconocido('44.50', filas('', '30', '14,50'))).toBe(true);
    // Exceso: conserva su error y no es R6.
    expect(sinMargenParaDesconocido('44.50', filas('20', '30', ''))).toBe(false);
    expect(faltaCompartido('44.50', form('20', '30', ''))).toEqual(['un reparto que no supere el total']);
    // Suma incompleta con alguna sin indicar: admitida (D-REP-03).
    expect(sinMargenParaDesconocido('44.50', filas('14,50', '15', ''))).toBe(false);
    expect(faltaCompartido('44.50', form('14,50', '15', ''))).toEqual([]);
    // Todas indicadas y sumando el total: no es R6.
    expect(sinMargenParaDesconocido('44.50', filas('14,50', '15', '15'))).toBe(false);
    expect(CODIGO_SIN_MARGEN).toBe('REPARTO_SIN_MARGEN_PARA_DESCONOCIDO');
  });

  test('texto propio: no sugiere poner 0 ni reutiliza los de «Corregir reparto»', () => {
    expect(TEXTO_REPARTO_SIN_MARGEN).not.toMatch(/0|cero|pon /i);
    expect(Object.values(MOTIVO_NO_CORREGIBLE)).not.toContain(TEXTO_REPARTO_SIN_MARGEN);
    expect(FALTA_SIN_MARGEN).not.toMatch(/0|cero/i);
  });

  test('pantalla: igualdad → aviso propio y «Revisar» bloqueado; exceso → «Supera el total» sin aviso R6; incompleta → sin aviso', async () => {
    await cenaHastaReparto(cliente());
    fireEvent.changeText(ver('reparto-importe-yo'), '14,50');
    fireEvent.changeText(ver('reparto-importe-tania'), '30');
    expect(ver('reparto-sin-margen')).toBeTruthy();
    expect(screen.getByText(TEXTO_REPARTO_SIN_MARGEN)).toBeTruthy();
    expect(ver('reparto-falta').props.children).toBe('0,00 €');
    fireEvent.changeText(ver('reparto-importe-tania'), '31');
    expect(screen.queryByTestId('reparto-sin-margen')).toBeNull();
    expect(ver('reparto-falta').props.children).toBe('Supera el total');
    fireEvent.changeText(ver('reparto-importe-tania'), '15');
    expect(screen.queryByTestId('reparto-sin-margen')).toBeNull();
    fireEvent.changeText(ver('reparto-importe-tania'), '30');
    fireEvent.press(ver('reparto-listo'));
    fireEvent.press(await verPronto('compartido-cuenta-bbva'));
    expect(ver('compartido-revisar').props.accessibilityState?.disabled).toBe(true);
    expect(ver('compartido-faltan').props.children).toBe(`Para revisar falta: ${FALTA_SIN_MARGEN}.`);
  });

  test('rechazo del servidor con el código estable: se explica con el texto propio, no con el mensaje libre', async () => {
    const c = cliente({ registrarGastoCompartido: jest.fn(async () => ({ tipo: 'RECHAZADO', codigo: CODIGO_SIN_MARGEN, mensaje: 'mensaje libre del servidor' })) as any });
    await cenaHastaReparto(c);
    fireEvent.changeText(ver('reparto-importe-yo'), '14,50');
    fireEvent.changeText(ver('reparto-importe-tania'), '15');
    fireEvent.changeText(ver('reparto-importe-carlos'), '15');
    fireEvent.press(ver('reparto-listo'));
    fireEvent.press(await verPronto('compartido-cuenta-bbva'));
    fireEvent.press(ver('compartido-revisar'));
    fireEvent.press(await verPronto('te-debe-tania-si'));
    fireEvent.press(ver('te-debe-carlos-no'));
    fireEvent.press(ver('te-deben-revisar'));
    await act(async () => fireEvent.press(await verPronto('registrar-compartido')));
    expect(await screen.findByText(`No se ha registrado. ${TEXTO_REPARTO_SIN_MARGEN}`)).toBeTruthy();
    expect(screen.queryByText(/mensaje libre/)).toBeNull();
  });
});

describe('B · cena repartida', () => {
  test('B2: «A partes iguales» rellena a la vista con el céntimo en la última fila; el total no cambia', async () => {
    await cenaHastaReparto(cliente());
    expect(ver('reparto-total').props.children).toBe('44,50 €');
    expect(ver('reparto-falta').props.children).toBe('44,50 € · sin indicar');
    fireEvent.press(ver('reparto-iguales'));
    expect(ver('reparto-importe-yo').props.value).toBe('14,83');
    expect(ver('reparto-importe-tania').props.value).toBe('14,83');
    expect(ver('reparto-importe-carlos').props.value).toBe('14,84');
    expect(ver('reparto-falta').props.children).toBe('0,00 €');
  });

  test('B1–B4: reparto, «¿Te deben su parte?» persona a persona, revisión y OP-22', async () => {
    const c = cliente();
    await cenaHastaReparto(c);
    fireEvent.changeText(ver('reparto-importe-yo'), '14,50');
    fireEvent.changeText(ver('reparto-importe-tania'), '15');
    fireEvent.changeText(ver('reparto-importe-carlos'), '15');
    fireEvent.press(ver('reparto-listo'));
    expect(await screen.findByText('3 personas · tú 14,50 €')).toBeTruthy();
    fireEvent.press(ver('compartido-cuenta-bbva'));
    fireEvent.press(ver('compartido-revisar'));
    expect(await verPronto('compartido-te-deben')).toBeTruthy();
    expect(ver('te-deben-revisar').props.accessibilityState?.disabled).toBe(true);
    fireEvent.press(ver('te-debe-tania-si'));
    fireEvent.press(ver('te-debe-carlos-no'));
    fireEvent.press(ver('te-deben-revisar'));
    await verPronto('compartido-revision');
    expect(screen.getByText('−44,50 €')).toBeTruthy();
    expect(screen.getByText('Tania te debe')).toBeTruthy();
    expect(screen.getByText('Te lo tiene que devolver')).toBeTruthy(); // UX-1 M-08 (Q-UX-04); antes «Nuevo derecho de cobro»
    expect(screen.queryByText('Carlos te debe')).toBeNull();
    fireEvent.press(ver('registrar-compartido'));
    await verPronto('compartido-exito');
    expect((c.registrarGastoCompartido as jest.Mock).mock.calls[0][0]).toMatchObject({
      pagado_por: { tipo: 'CUENTA', cuenta_id: 'bbva' },
      reparto: { modo: 'REPARTIR', mi_parte: '14.50', partes: [{ tercero_id: 'tania', importe: '15.00', me_debe: 'SI' }, { tercero_id: 'carlos', importe: '15.00', me_debe: 'NO' }] },
    });
    expect(ver('compartido-exito-dinero').props.children).toBe('Movimiento real: −44,50 €');
  });

  // CORR-01 (R-M3-05): el éxito empareja cada posición por el tercero_id que fija el servidor, nunca por importe.
  async function cenaPartesIguales(c: ClienteApi, onCerrar: jest.Mock = jest.fn()) {
    await cenaHastaReparto(c, undefined, onCerrar);
    fireEvent.changeText(ver('reparto-importe-yo'), '14,50');
    fireEvent.changeText(ver('reparto-importe-tania'), '15');
    fireEvent.changeText(ver('reparto-importe-carlos'), '15');
    fireEvent.press(ver('reparto-listo'));
    fireEvent.press(await verPronto('compartido-cuenta-bbva'));
    fireEvent.press(ver('compartido-revisar'));
    fireEvent.press(await verPronto('te-debe-tania-si'));
    fireEvent.press(ver('te-debe-carlos-si'));
    fireEvent.press(ver('te-deben-revisar'));
    await verPronto('compartido-revision');
    fireEvent.press(ver('registrar-compartido'));
    await verPronto('compartido-exito');
  }

  test('CORR-01: dos personas con la misma parte; cada «Pendiente con» señala a su persona', async () => {
    const onCerrar = jest.fn();
    await cenaPartesIguales(cliente(), onCerrar);
    expect(screen.getAllByTestId('compartido-ver-pendiente-tania')).toHaveLength(1);
    expect(screen.getAllByTestId('compartido-ver-pendiente-carlos')).toHaveLength(1);
    expect(screen.getByText('Pendiente con Tania')).toBeTruthy();
    expect(screen.getByText('Pendiente con Carlos')).toBeTruthy();
    fireEvent.press(ver('compartido-ver-pendiente-carlos'));
    expect(onCerrar).toHaveBeenLastCalledWith(true, { terceroId: 'carlos', nombre: 'Carlos' });
    fireEvent.press(ver('compartido-ver-pendiente-tania'));
    expect(onCerrar).toHaveBeenLastCalledWith(true, { terceroId: 'tania', nombre: 'Tania' });
  });

  test('CORR-01: el enlace sigue al tercero_id del servidor aunque el orden de las posiciones sea otro', async () => {
    const onCerrar = jest.fn();
    const registrarGastoCompartido = jest.fn(async (pl: any) => ({ tipo: 'OK', datos: {
      intencion_id: pl.intencion_id, hecho_id: pl.intencion_id, idempotente: false, importe: pl.importe, moneda: 'EUR', estado_atribucion: 'COMPLETA',
      tu_parte: pl.reparto.mi_parte, movimiento: `-${pl.importe}`,
      posiciones: [{ entidad_id: 'pos-c', tipo: 'DERECHO_COBRO', tercero_id: 'carlos', importe: '15.00' },
        { entidad_id: 'pos-t', tipo: 'DERECHO_COBRO', tercero_id: 'tania', importe: '15.00' }],
      aviso: '' } }) as any);
    await cenaPartesIguales(cliente({ registrarGastoCompartido }), onCerrar);
    fireEvent.press(ver('compartido-ver-pendiente-carlos'));
    expect(onCerrar).toHaveBeenLastCalledWith(true, { terceroId: 'carlos', nombre: 'Carlos' });
    fireEvent.press(ver('compartido-ver-pendiente-tania'));
    expect(onCerrar).toHaveBeenLastCalledWith(true, { terceroId: 'tania', nombre: 'Tania' });
  });

  test('D1: en oscuro, reparto incompleto: la parte vacía queda sin indicar y no se completa sola', async () => {
    await cenaHastaReparto(cliente(), 'dark');
    fireEvent.changeText(ver('reparto-importe-yo'), '14,50');
    fireEvent.changeText(ver('reparto-importe-tania'), '15');
    expect(ver('reparto-falta').props.children).toBe('15,00 € · sin indicar');
    expect(ver('reparto-texto').props.children).toBe('La parte de Carlos queda sin indicar. No cuenta como tuya ni como suya.');
    expect(ver('reparto-importe-carlos').props.value).toBe('');
    expect(plano()).toContain(colores.dark.background);
  });

  test('envío: doble toque = un POST; INDETERMINADO reintenta la MISMA identidad; rechazo libera la edición', async () => {
    let resolver: (x: any) => void = () => {};
    const registrar = jest.fn()
      .mockImplementationOnce(() => new Promise((r) => { resolver = r; }))
      .mockImplementationOnce(async () => ({ tipo: 'RECHAZADO', codigo: 'CUENTA_SIN_CAPACIDAD', mensaje: 'Esa cuenta no permite pagar gastos.' }));
    const c = cliente({ registrarGastoCompartido: registrar as any });
    envolver(<GastoCompartidoScreen cliente={c} nuevoId={nuevoId} base={BASE_PELU} inicial={{ repartir: false, otraPersona: false }} onVolver={jest.fn()} onCerrar={jest.fn()} />);
    fireEvent.press(await verPronto('compartido-cuenta-bbva'));
    fireEvent.press(ver('compartido-revisar'));
    fireEvent.press(await verPronto('registrar-compartido'));
    fireEvent.press(ver('registrar-compartido'));
    expect(registrar).toHaveBeenCalledTimes(1);
    await act(async () => resolver({ tipo: 'INDETERMINADO', mensaje: 'No se ha podido confirmar el registro. Puedes reintentar: no se duplicará.' }));
    fireEvent.press(await verPronto('compartido-reintentar'));
    await verPronto('compartido-error');
    expect(registrar.mock.calls[1][0].intencion_id).toBe(registrar.mock.calls[0][0].intencion_id);
    expect(screen.getByText(/Esa cuenta no permite pagar gastos\./)).toBeTruthy();
  });
});

// ================================================================== C · pendiente con
const PEND: PendienteConPersona = {
  tercero_id: 'tania', nombre: 'Tania', te_debe: '15.00', le_debes: '15.00', neto: '0.00', neto_estado: 'DETERMINADO',
  posiciones: [
    { entidad_id: 'd1', entidad_row_version: 1, tipo: 'DERECHO_COBRO', nombre: 'Gasto compartido', saldo: '15.00', estado: 'ACTIVA', apertura_indeterminada: false, origen_hecho_id: 'cena', origen_fecha: '2026-10-09', origen_concepto: 'Cena con amigos' },
    { entidad_id: 'o1', entidad_row_version: 1, tipo: 'OBLIGACION_PAGO', nombre: 'Gasto compartido', saldo: '15.00', estado: 'ACTIVA', apertura_indeterminada: false, origen_hecho_id: 'pelu', origen_fecha: '2026-10-03', origen_concepto: 'Peluquería', origen_tercero: 'Peluquería Lola' },
  ],
};
const resultadoPos = (pl: any, saldo: string | null = '5.00') =>
  ({ tipo: 'OK', datos: { intencion_id: pl.intencion_id, hecho_id: 'hx', entidad_id: 'd1', idempotente: false, importe: pl.importe, saldo, estado: saldo === '0.00' ? 'CERRADA' : 'ACTIVA', aviso: '' } }) as any;

function montarPendiente(c: ClienteApi, forzar?: 'dark') {
  return envolver(<PendienteConScreen cliente={c} nuevoId={nuevoId} ahora={AHORA} terceroId="tania" nombre="Tania" onCerrar={jest.fn()} />, forzar);
}

describe('C · Pendiente con', () => {
  test('C1/D2: lo que te debe y lo que le debes por separado, con su origen; el neto no salda nada; sin «Compensar»', async () => {
    montarPendiente(cliente({ pendienteCon: jest.fn(async () => ({ tipo: 'OK', datos: PEND }) as any) }), 'dark');
    expect(await verPronto('pendiente-lista-te-debe')).toBeTruthy();
    expect(within(ver('pendiente-lista-te-debe')).getByText('Cena con amigos')).toBeTruthy();
    expect(within(ver('pendiente-lista-le-debes')).getByText('Peluquería')).toBeTruthy();
    expect(within(ver('pendiente-lista-le-debes')).getByText('Peluquería Lola · 3 oct')).toBeTruthy();
    expect(ver('pendiente-neto').props.children).toMatch(/^Neto: 0,00 €\. Es un cálculo: no salda nada/);
    expect(plano()).not.toMatch(/Compensar/);
    expect(plano()).toContain(colores.dark.background);
  });

  test('C1: sin nota, el origen es el comercio del gasto', async () => {
    const p: PendienteConPersona = { ...PEND, posiciones: [{ ...PEND.posiciones[0], origen_concepto: null, origen_tercero: 'La Tagliatella' }] };
    montarPendiente(cliente({ pendienteCon: jest.fn(async () => ({ tipo: 'OK', datos: p }) as any) }));
    expect(await screen.findByText('La Tagliatella')).toBeTruthy();
    expect(screen.queryByText('Gasto compartido')).toBeNull();
  });

  test('C4: con un saldo desconocido, «Sin determinar» y el neto sin determinar, nunca 0,00 €', async () => {
    const p: PendienteConPersona = { ...PEND, nombre: 'Carlos', te_debe: '40.00', le_debes: null, neto: null, neto_estado: 'INDETERMINADO',
      posiciones: [{ ...PEND.posiciones[1], saldo: null, origen_concepto: 'Préstamo viaje' }] };
    montarPendiente(cliente({ pendienteCon: jest.fn(async () => ({ tipo: 'OK', datos: p }) as any) }));
    expect(await verPronto('pendiente-le-debes')).toBeTruthy();
    expect(ver('pendiente-le-debes').props.children).toBe('Sin determinar');
    expect(ver('pendiente-neto').props.children).toBe(TEXTO_NETO_SIN_DETERMINAR);
    // F05 §66.2: «Saldo inicial desconocido» solo con `apertura_indeterminada`; una pendiente con saldo desconocido
    // muestra su origen, no ese texto (antes se derivaba de `saldo === null`).
    expect(screen.queryByText('Saldo inicial desconocido')).toBeNull();
    expect(screen.getByText('Préstamo viaje')).toBeTruthy();
  });

  test('D-8b-02 (W1′): «Cancelar» del cobro sale sin preguntar si no se ha cambiado nada; con un importe escrito, panel de gasto e ingreso', async () => {
    const c = cliente({ pendienteCon: jest.fn(async () => ({ tipo: 'OK', datos: PEND }) as any) });
    montarPendiente(c);
    fireEvent.press(await verPronto('posicion-d1'));
    fireEvent.press(ver('posicion-cobrar'));
    await verPronto('accion-cobro');
    fireEvent.press(ver('accion-cancelar'));
    expect(screen.queryByTestId('descartar-cambios')).toBeNull();
    expect(screen.queryByTestId('accion-cobro')).toBeNull();
    fireEvent.press(await verPronto('posicion-d1'));
    fireEvent.press(ver('posicion-cobrar'));
    await verPronto('accion-cobro');
    fireEvent.changeText(ver('accion-importe'), '7');
    fireEvent.press(ver('accion-cancelar'));
    expect(screen.getByText('¿Descartar este cobro? Los datos introducidos se perderán.')).toBeTruthy();
    fireEvent.press(ver('descartar-cambios-seguir'));
    expect(ver('accion-cobro')).toBeTruthy();
    fireEvent.press(ver('accion-cancelar'));
    fireEvent.press(ver('descartar-cambios-descartar'));
    expect(screen.queryByTestId('accion-cobro')).toBeNull();
  });

  test('C2/C3: cobro con cuenta obligatoria (las que reciben dinero), parcial permitido, sin superar lo pendiente', async () => {
    const cobrar = jest.fn(async (_: string, pl: any) => resultadoPos(pl));
    const c = cliente({ pendienteCon: jest.fn(async () => ({ tipo: 'OK', datos: PEND }) as any), cobrarPosicion: cobrar as any });
    montarPendiente(c);
    fireEvent.press(await verPronto('posicion-d1'));
    expect(ver('posicion-perdonar')).toBeTruthy();
    fireEvent.press(ver('posicion-cobrar'));
    await verPronto('accion-cobro');
    expect(c.cuentasElegibles).toHaveBeenCalledWith('INGRESO', HOY);
    expect(ver('accion-explicacion').props.children).toMatch(/^No es un ingreso/);
    expect(ver('accion-enviar').props.accessibilityState?.disabled).toBe(true); // sin cuenta
    fireEvent.changeText(ver('accion-importe'), '20');
    fireEvent.press(await verPronto('accion-cuenta-efectivo'));
    expect(ver('accion-faltan').props.children).toMatch(/no supere lo pendiente/);
    fireEvent.changeText(ver('accion-importe'), '10');
    fireEvent.press(ver('accion-enviar'));
    await verPronto('posicion-exito');
    expect(cobrar).toHaveBeenCalledWith('d1', expect.objectContaining({ importe: '10.00', cuenta_id: 'efectivo', fecha: HOY }));
    expect(ver('posicion-exito-saldo').props.children).toBe('Sigue pendiente: 5,00 €');
  });

  test('E8: pago de una obligación solo con tus cuentas, sin «Lo pagó otra persona»; INDETERMINADO reintenta la MISMA identidad', async () => {
    const pagar = jest.fn().mockResolvedValueOnce({ tipo: 'INDETERMINADO', mensaje: 'No se ha podido confirmar el registro. Puedes reintentar: no se duplicará.' })
      .mockImplementationOnce(async (_: string, pl: any) => resultadoPos(pl, '0.00'));
    const c = cliente({ pendienteCon: jest.fn(async () => ({ tipo: 'OK', datos: PEND }) as any), pagarPosicion: pagar as any });
    montarPendiente(c);
    fireEvent.press(await verPronto('posicion-o1'));
    fireEvent.press(ver('posicion-pagar'));
    await verPronto('accion-pago');
    expect(c.cuentasElegibles).toHaveBeenCalledWith('GASTO', HOY);
    expect(ver('accion-sin-tercero').props.children).toBe(TEXTO_SIN_TERCERO_PAGA);
    expect(ver('accion-explicacion').props.children).toMatch(/^No es un gasto nuevo/);
    fireEvent.press(await verPronto('accion-cuenta-bbva'));
    fireEvent.press(ver('accion-enviar'));
    await verPronto('accion-indeterminado');
    fireEvent.press(ver('accion-enviar'));
    await verPronto('posicion-exito');
    expect(pagar.mock.calls[1][1].intencion_id).toBe(pagar.mock.calls[0][1].intencion_id);
    expect(ver('posicion-exito-saldo').props.children).toBe('0,00 € · Saldado. Ya no queda nada pendiente.');
  });

  test('perdonar no pide cuenta ni mueve dinero', async () => {
    const perdonar = jest.fn(async (_: string, pl: any) => resultadoPos(pl));
    const c = cliente({ pendienteCon: jest.fn(async () => ({ tipo: 'OK', datos: PEND }) as any), perdonarPosicion: perdonar as any });
    montarPendiente(c);
    fireEvent.press(await verPronto('posicion-d1'));
    fireEvent.press(ver('posicion-perdonar'));
    await verPronto('accion-perdon');
    expect(screen.queryByTestId('accion-cuenta-bbva')).toBeNull();
    expect(ver('accion-explicacion').props.children).toMatch(/no mueve dinero/);
    fireEvent.press(ver('accion-enviar'));
    await verPronto('posicion-exito');
    expect(perdonar.mock.calls[0][1]).toEqual({ intencion_id: expect.any(String), importe: '15.00', fecha: HOY });
  });

  test('sin posiciones: «No tienes nada pendiente» y 0,00 €, no «Sin determinar»', async () => {
    montarPendiente(cliente());
    expect(await verPronto('pendiente-nada')).toBeTruthy();
    expect(ver('pendiente-le-debes').props.children).toBe('0,00 €');
  });
});

// ================================================================== E6 · corregir reparto
const REPARTO: RepartoDeHecho = {
  hecho_id: 'cena', row_version: 4, importe: '44.50', estado_atribucion: 'COMPLETA', corregible: true, motivo: null, partes: [
    { atribucion_id: 'a-yo', es_yo: true, tercero_id: null, nombre: 'Tú', importe: '14.50', posicion: null },
    { atribucion_id: 'a-tania', es_yo: false, tercero_id: 'tania', nombre: 'Tania', importe: '15.00', posicion: { entidad_id: 'd1', tipo: 'DERECHO_COBRO', saldo: '15.00', estado: 'ACTIVA', apertura_indeterminada: false } },
    { atribucion_id: 'a-carlos', es_yo: false, tercero_id: 'carlos', nombre: 'Carlos', importe: '15.00', posicion: null },
  ],
};

function montarCorregir(c: ClienteApi, onCerrar = jest.fn()) {
  envolver(<CorregirRepartoScreen cliente={c} hechoId="cena" onCerrar={onCerrar} />);
  return onCerrar;
}

describe('E6 · Corregir reparto', () => {
  test('lo excluido por §57 se ve atenuado con su motivo; solo se editan importes', async () => {
    montarCorregir(cliente({ repartoDeHecho: jest.fn(async () => ({ tipo: 'OK', datos: REPARTO }) as any) }));
    await verPronto('corregir-form');
    for (const id of ['corregir-anadir', 'corregir-quitar-a-tania', 'corregir-quitar-a-carlos', 'corregir-deudor-a-invitado-a-tania', 'corregir-invitado-a-deudor-a-carlos', 'corregir-le-debo']) {
      expect(ver(id).props.accessibilityState).toEqual({ disabled: true });
      expect(ver(`${id}-motivo`).props.children).toMatch(/^(Todavía no|Si alguien|Para que)/);
    }
    expect(screen.queryByTestId('corregir-quitar-a-yo')).toBeNull();
    expect(ver('corregir-importe-a-yo').props.value).toBe('14,50');
  });

  test('revisión de impacto: parte a parte, deuda que cambia y tu gasto; motivo obligatorio; envía solo lo cambiado', async () => {
    const corregir = jest.fn(async () => ({ tipo: 'OK', datos: { hecho_id: 'cena', row_version: 5, tu_parte: '9.50', posiciones: [], aviso: '' } }) as any);
    const c = cliente({ repartoDeHecho: jest.fn(async () => ({ tipo: 'OK', datos: REPARTO }) as any), corregirReparto: corregir });
    const onCerrar = montarCorregir(c);
    await verPronto('corregir-form');
    fireEvent.changeText(ver('corregir-importe-a-yo'), '9,50');
    expect(ver('corregir-faltan').props.children).toMatch(/sumen lo mismo que antes \(44,50 €\)/);
    fireEvent.changeText(ver('corregir-importe-a-tania'), '20');
    fireEvent.press(ver('corregir-revisar'));
    await verPronto('corregir-revision');
    expect(screen.getByText('14,50 € → 9,50 €')).toBeTruthy();
    expect(screen.getByText('Lo que Tania te debe: 15,00 € → 20,00 €')).toBeTruthy();
    expect(within(ver('corregir-impacto-tu-gasto')).getByText('−5,00 €')).toBeTruthy();
    expect(ver('corregir-guardar').props.accessibilityState?.disabled).toBe(true);
    fireEvent.press(ver('corregir-motivo-0'));
    fireEvent.press(ver('corregir-guardar'));
    await verPronto('corregir-exito');
    expect(corregir).toHaveBeenCalledWith('cena', { row_version: 4, motivo: 'Me equivoqué al repartir',
      partes: [{ atribucion_id: 'a-yo', importe: '9.50' }, { atribucion_id: 'a-tania', importe: '20.00' }] });
    fireEvent.press(ver('corregir-hecho'));
    expect(onCerrar).toHaveBeenCalledWith(true);
  });

  test('rechazo en lenguaje llano; VERSION_DESFASADA recarga; INDETERMINADO pide volver a cargar, sin reintento', async () => {
    const leer = jest.fn(async () => ({ tipo: 'OK', datos: REPARTO }) as any);
    const corregir = jest.fn()
      .mockResolvedValueOnce({ tipo: 'RECHAZADO', codigo: 'CORRECCION_AGREGADA_REQUERIDA', mensaje: 'x', detalle: { motivo: 'REPARTO_CAMBIA_POSICIONES' } })
      .mockResolvedValueOnce({ tipo: 'RECHAZADO', codigo: 'VERSION_DESFASADA', mensaje: 'x' })
      .mockResolvedValueOnce({ tipo: 'INDETERMINADO', mensaje: 'No se ha podido confirmar el cambio. Vuelve a cargar antes de repetirlo.' });
    montarCorregir(cliente({ repartoDeHecho: leer, corregirReparto: corregir as any }));
    await verPronto('corregir-form');
    fireEvent.changeText(ver('corregir-importe-a-yo'), '9,50');
    fireEvent.changeText(ver('corregir-importe-a-tania'), '20');
    fireEvent.press(ver('corregir-revisar'));
    fireEvent.press(await verPronto('corregir-motivo-1'));
    fireEvent.press(ver('corregir-guardar'));
    expect((await verPronto('corregir-error')).props.children).toBeTruthy();
    expect(plano()).toMatch(/todavía no se puede corregir aquí/);
    expect(plano()).not.toMatch(/CORRECCION_AGREGADA_REQUERIDA|REPARTO_CAMBIA_POSICIONES/);
    fireEvent.press(ver('corregir-guardar'));
    await waitFor(() => expect(leer).toHaveBeenCalledTimes(2));
    // tras recargar se vuelve a la edición con el aviso y se escribe de nuevo el cambio
    await verPronto('corregir-form');
    expect(await verPronto('corregir-recargado')).toBeTruthy();
    fireEvent.changeText(ver('corregir-importe-a-yo'), '9,50');
    fireEvent.changeText(ver('corregir-importe-a-tania'), '20');
    fireEvent.press(ver('corregir-revisar'));
    fireEvent.press(await verPronto('corregir-motivo-1'));
    fireEvent.press(ver('corregir-guardar'));
    expect(await verPronto('corregir-recargar')).toBeTruthy();
    expect(screen.queryByTestId('corregir-guardar')).toBeNull();
    expect(corregir).toHaveBeenCalledTimes(3);
  });

  test('no corregible: se dice por qué y no se ofrece ninguna alternativa', async () => {
    montarCorregir(cliente({ repartoDeHecho: jest.fn(async () => ({ tipo: 'OK', datos: { ...REPARTO, corregible: false, motivo: 'ORIGEN_IMPORTADO' } }) as any) }));
    expect(await verPronto('corregir-no-corregible')).toBeTruthy();
    expect(plano()).toMatch(/versión anterior/);
    expect(screen.queryByTestId('corregir-form')).toBeNull();
    expect(plano()).not.toMatch(/[Aa]nular/);
  });
});

// ================================================================== integración
const CENA_FILA: FilaActividad = {
  id: 'cena', fecha_hecho: '2026-10-09', tipo: 'GASTO', nota: 'Cena con amigos', moneda: 'EUR', importe_total: '44.50',
  tercero: { id: 'tagliatella', nombre: 'La Tagliatella', enabled: true }, categoria: { id: 'rest', nombre: 'Restaurantes', ruta: 'Restaurantes', enabled: true }, varias: false,
  contexto: null, cuentas: [{ cuenta_id: 'bbva', nombre: 'Tarjeta BBVA', rol: 'PAGO', enabled: true }], estado_reparto: 'COMPLETA', tu_parte: '14.50',
  pendiente: null, maestros_desactivados: [], devolucion_de: null, abono: null,
};

describe('integración', () => {
  function actividad(o: Partial<ClienteApi>) {
    return cliente({
      actividad: jest.fn(async () => ({ tipo: 'OK', datos: { filas: [CENA_FILA], siguiente: null, total: 1 } }) as any),
      detalleActividad: jest.fn(async () => ({ tipo: 'OK', datos: { ...CENA_FILA, presupuestable: true, magnitudes: [], devoluciones: null } as DetalleActividad }) as any),
      ...o,
    });
  }

  test('detalle de un gasto: «Pendiente con Tania» y «Corregir reparto» si el servidor lo considera corregible', async () => {
    const onCorregir = jest.fn();
    const onPendiente = jest.fn();
    envolver(<ActividadScreen cliente={actividad({ repartoDeHecho: jest.fn(async () => ({ tipo: 'OK', datos: REPARTO }) as any) })} ahora={AHORA} nuevoId={nuevoId}
      onCorregirReparto={onCorregir} onPendienteCon={onPendiente} />);
    fireEvent.press(await verPronto('fila-cena'));
    fireEvent.press(await verPronto('detalle-pendiente-tania'));
    expect(onPendiente).toHaveBeenCalledWith({ terceroId: 'tania', nombre: 'Tania' });
    fireEvent.press(await verPronto('fila-cena'));
    fireEvent.press(await verPronto('detalle-corregir-reparto'));
    expect(onCorregir).toHaveBeenCalledWith('cena');
  });

  test('detalle de un gasto no corregible: sin «Corregir reparto»', async () => {
    envolver(<ActividadScreen cliente={actividad({ repartoDeHecho: jest.fn(async () => ({ tipo: 'OK', datos: { ...REPARTO, corregible: false, motivo: 'SIN_REPARTO', partes: [] } }) as any) })}
      ahora={AHORA} nuevoId={nuevoId} onCorregirReparto={jest.fn()} onPendienteCon={jest.fn()} />);
    fireEvent.press(await verPronto('fila-cena'));
    await verPronto('detalle-contenido');
    await waitFor(() => expect(screen.queryByTestId('detalle-corregir-reparto')).toBeNull());
  });

  test('registro: «Repartir» y «Otra persona» solo en gastos y solo con lo común completo', async () => {
    const onCompartido = jest.fn();
    const c = cliente({
      cuentasElegibles: jest.fn(async (op: string) => ({ tipo: 'OK', datos: { operacion: op, cuentas: [] } }) as any),
      cuentasPago: jest.fn(async () => ({ tipo: 'OK', datos: { cuentas: [] } }) as any),
    });
    const { unmount } = envolver(<RegistroGastoScreen cliente={c} nuevoId={nuevoId} ahora={AHORA} onCerrar={jest.fn()} onGastoCompartido={onCompartido} />);
    fireEvent.press(await verPronto('repartir'));
    expect(onCompartido).not.toHaveBeenCalled(); // falta importe, categoría y presupuesto
    expect(ver('otra-persona')).toBeTruthy();
    unmount();
    envolver(<RegistroGastoScreen cliente={c} nuevoId={nuevoId} ahora={AHORA} onCerrar={jest.fn()} tipo="INGRESO" onGastoCompartido={onCompartido} />);
    await verPronto('solo-mio'); // F06 T6 · S2: «¿De quién?» vive tras su línea; en «Más opciones» se comprueba la ausencia
    expect(screen.queryByTestId('repartir')).toBeNull();
    expect(screen.queryByTestId('otra-persona')).toBeNull();
  });
});

// ================================================================== lámina B · posiciones saldadas (D-F0507L-03)
describe('Lámina B · saldada frente a desconocida (D-F0507L-03)', () => {
  const ACTIVA_DESCONOCIDA = { saldo: null, estado: 'ACTIVA' as const, apertura_indeterminada: false };
  const CERRADA_CONOCIDA = { saldo: '0.00', estado: 'CERRADA' as const, apertura_indeterminada: false };
  const CERRADA_DESCONOCIDA = { saldo: '0.00', estado: 'CERRADA' as const, apertura_indeterminada: true };

  test('dominio: los tres estados; ninguna CERRADA dice «Sin determinar» y no hay valores por defecto', () => {
    expect(textoPosicion(ACTIVA_DESCONOCIDA)).toEqual({ saldo: 'Sin determinar', inicial: null });
    expect(textoPosicion({ ...ACTIVA_DESCONOCIDA, saldo: '15.00' })).toEqual({ saldo: '15,00 €', inicial: null });
    expect(textoPosicion(CERRADA_CONOCIDA)).toEqual({ saldo: '0,00 € · Saldado', inicial: null });
    expect(textoPosicion(CERRADA_DESCONOCIDA)).toEqual({ saldo: '0,00 € · Saldado', inicial: TEXTO_SALDO_INICIAL_DESCONOCIDO });
    expect(TEXTO_SALDO_INICIAL_DESCONOCIDO).toBe('Saldo inicial desconocido');
    // Una CERRADA sin saldo (fuera de contrato) tampoco se vuelve «Sin determinar» ni inventa un importe.
    expect(textoPosicion({ ...CERRADA_DESCONOCIDA, saldo: null })).toEqual({ saldo: 'Saldado', inicial: TEXTO_SALDO_INICIAL_DESCONOCIDO });
  });

  const TRES: RepartoDeHecho = {
    hecho_id: 'cena', row_version: 2, importe: '120.00', estado_atribucion: 'COMPLETA', corregible: true, motivo: null, partes: [
      { atribucion_id: 'a-yo', es_yo: true, tercero_id: null, nombre: 'Tú', importe: '30.00', posicion: null },
      { atribucion_id: 'a-simon', es_yo: false, tercero_id: 'simon', nombre: 'Simón', importe: '30.00', posicion: { entidad_id: 'ps', tipo: 'DERECHO_COBRO', ...ACTIVA_DESCONOCIDA } },
      { atribucion_id: 'a-tania', es_yo: false, tercero_id: 'tania', nombre: 'Tania', importe: '30.00', posicion: { entidad_id: 'pt', tipo: 'DERECHO_COBRO', ...CERRADA_CONOCIDA } },
      { atribucion_id: 'a-marta', es_yo: false, tercero_id: 'marta', nombre: 'Marta', importe: '30.00', posicion: { entidad_id: 'pm', tipo: 'DERECHO_COBRO', ...CERRADA_DESCONOCIDA } },
    ],
  };

  test.each(['light', 'dark'] as const)('Corregir reparto (%s): pendiente «Sin determinar»; saldadas «0,00 € · Saldado»; Marta además «Saldo inicial desconocido»', async (modo) => {
    envolver(<CorregirRepartoScreen cliente={cliente({ repartoDeHecho: jest.fn(async () => ({ tipo: 'OK', datos: TRES }) as any) })} hechoId="cena" onCerrar={jest.fn()} />, modo);
    await verPronto('corregir-form');
    const linea = (id: string) => ver(`corregir-posicion-saldo-${id}`).props.children;
    expect(linea('a-simon')).toBe('Te debe · pendiente Sin determinar');
    expect(linea('a-tania')).toBe('Te debe · 0,00 € · Saldado');
    expect(linea('a-marta')).toBe('Te debe · 0,00 € · Saldado');
    expect(screen.queryByTestId('corregir-posicion-inicial-a-simon')).toBeNull();
    expect(screen.queryByTestId('corregir-posicion-inicial-a-tania')).toBeNull();
    expect(ver('corregir-posicion-inicial-a-marta').props.children).toBe('Saldo inicial desconocido');
    // Accesibilidad: la etiqueta dice lo mismo que se ve.
    expect(ver('corregir-posicion-a-simon').props.accessibilityLabel).toBe('Te debe · pendiente Sin determinar');
    expect(ver('corregir-posicion-a-tania').props.accessibilityLabel).toBe('Te debe · 0,00 € · Saldado');
    expect(ver('corregir-posicion-a-marta').props.accessibilityLabel).toBe('Te debe · 0,00 € · Saldado. Saldo inicial desconocido');
    // Ninguna CERRADA dice «Sin determinar».
    for (const id of ['a-tania', 'a-marta']) expect(within(ver(`corregir-posicion-${id}`)).queryByText(/Sin determinar/)).toBeNull();
    expect(plano()).toContain(colores[modo].background);
  });

  test('Corregir reparto: una obligación saldada es «Le debes · 0,00 € · Saldado»', async () => {
    const r: RepartoDeHecho = { ...TRES, partes: [
      { atribucion_id: 'a-yo', es_yo: true, tercero_id: null, nombre: 'Tú', importe: '15.00', posicion: { entidad_id: 'po', tipo: 'OBLIGACION_PAGO', ...CERRADA_DESCONOCIDA } },
      { atribucion_id: 'a-tania', es_yo: false, tercero_id: 'tania', nombre: 'Tania', importe: '0.00', posicion: null },
    ] };
    envolver(<CorregirRepartoScreen cliente={cliente({ repartoDeHecho: jest.fn(async () => ({ tipo: 'OK', datos: r }) as any) })} hechoId="cena" onCerrar={jest.fn()} />);
    await verPronto('corregir-form');
    expect(ver('corregir-posicion-saldo-a-yo').props.children).toBe('Le debes · 0,00 € · Saldado');
    expect(ver('corregir-posicion-inicial-a-yo').props.children).toBe('Saldo inicial desconocido');
  });

  test('Pendiente con: la pendiente con saldo desconocido sigue en «Sin determinar»', async () => {
    const p: PendienteConPersona = { ...PEND, nombre: 'Simón', tercero_id: 'simon', te_debe: null, le_debes: null, neto: null, neto_estado: 'INDETERMINADO',
      posiciones: [{ ...PEND.posiciones[0], ...ACTIVA_DESCONOCIDA }] };
    montarPendiente(cliente({ pendienteCon: jest.fn(async () => ({ tipo: 'OK', datos: p }) as any) }));
    expect((await verPronto('posicion-saldo-d1')).props.children).toBe('Sin determinar');
    expect(screen.queryByText('Saldo inicial desconocido')).toBeNull();
  });

  const cobrarHasta = async (respuesta: object, modo?: 'dark') => {
    const cobrar = jest.fn(async (_: string, pl: any) => ({ tipo: 'OK', datos: { intencion_id: pl.intencion_id, hecho_id: 'hx', entidad_id: 'd1', idempotente: false, importe: pl.importe, aviso: '', ...respuesta } }) as any);
    montarPendiente(cliente({ pendienteCon: jest.fn(async () => ({ tipo: 'OK', datos: PEND }) as any), cobrarPosicion: cobrar as any }), modo);
    fireEvent.press(await verPronto('posicion-d1'));
    fireEvent.press(ver('posicion-cobrar'));
    await verPronto('accion-cobro');
    fireEvent.press(await verPronto('accion-cuenta-efectivo'));
    fireEvent.press(ver('accion-enviar'));
    await verPronto('posicion-exito');
  };

  test('Pendiente con · éxito: CERRADA con saldo inicial conocido → «0,00 € · Saldado», sin línea de saldo inicial', async () => {
    await cobrarHasta(CERRADA_CONOCIDA);
    expect(ver('posicion-exito-saldo').props.children).toBe('0,00 € · Saldado. Ya no queda nada pendiente.');
    expect(screen.queryByTestId('posicion-exito-inicial')).toBeNull();
    expect(ver('posicion-exito-estado').props.accessibilityLabel).toBe('0,00 € · Saldado. Ya no queda nada pendiente.');
    expect(plano()).not.toMatch(/Sin determinar/);
  });

  test('Pendiente con · éxito: CERRADA con saldo inicial desconocido → además «Saldo inicial desconocido» (oscuro)', async () => {
    await cobrarHasta(CERRADA_DESCONOCIDA, 'dark');
    expect(ver('posicion-exito-saldo').props.children).toBe('0,00 € · Saldado. Ya no queda nada pendiente.');
    expect(ver('posicion-exito-inicial').props.children).toBe('Saldo inicial desconocido');
    expect(ver('posicion-exito-estado').props.accessibilityLabel).toBe('0,00 € · Saldado. Ya no queda nada pendiente. Saldo inicial desconocido');
    expect(plano()).not.toMatch(/Sin determinar/);
    expect(plano()).toContain(colores.dark.background);
  });

  test('Pendiente con · éxito: ACTIVA que sigue sin saldo conocido → «Sigue pendiente: Sin determinar»', async () => {
    await cobrarHasta(ACTIVA_DESCONOCIDA);
    expect(ver('posicion-exito-saldo').props.children).toBe('Sigue pendiente: Sin determinar');
    expect(screen.queryByTestId('posicion-exito-inicial')).toBeNull();
  });
});

// ==================================================================
// N3 §7.5 · wire del par te-debe (solo cambia su aspecto; `meDebe` null → 'SI' / 'NO' con `editar`)
// ==================================================================
describe('N3 §7.5 · par «¿Te debe su parte?» (te-debe)', () => {
  async function hastaTeDeben(c: ClienteApi) {
    await cenaHastaReparto(c);
    fireEvent.changeText(ver('reparto-importe-yo'), '14,50');
    fireEvent.changeText(ver('reparto-importe-tania'), '15');
    fireEvent.changeText(ver('reparto-importe-carlos'), '15');
    fireEvent.press(ver('reparto-listo'));
    fireEvent.press(await verPronto('compartido-cuenta-bbva'));
    fireEvent.press(ver('compartido-revisar'));
    await verPronto('compartido-te-deben');
  }
  const marcado = (id: string) => !!ver(id).props.accessibilityState?.checked;
  test('nulo: nada marcado y no se puede revisar ni enviar hasta elegir en todas las personas', async () => {
    const c = cliente();
    await hastaTeDeben(c);
    for (const id of ['te-debe-tania-si', 'te-debe-tania-no', 'te-debe-carlos-si', 'te-debe-carlos-no']) expect(marcado(id)).toBe(false);
    expect(ver('te-deben-revisar').props.accessibilityState?.disabled).toBe(true);
    fireEvent.press(ver('te-debe-tania-si'));
    expect(ver('te-deben-revisar').props.accessibilityState?.disabled).toBe(true);
    fireEvent.press(ver('te-deben-revisar'));
    expect(screen.queryByTestId('compartido-revision')).toBeNull();
    expect(c.registrarGastoCompartido).not.toHaveBeenCalled();
  });
  test('alternancia: sí → no en Tania y no → sí en Carlos; una sola marcada por persona y se envía la ÚLTIMA', async () => {
    const c = cliente();
    await hastaTeDeben(c);
    fireEvent.press(ver('te-debe-tania-si'));
    fireEvent.press(ver('te-debe-tania-no'));
    fireEvent.press(ver('te-debe-carlos-no'));
    fireEvent.press(ver('te-debe-carlos-si'));
    expect([marcado('te-debe-tania-si'), marcado('te-debe-tania-no')]).toEqual([false, true]);
    expect([marcado('te-debe-carlos-si'), marcado('te-debe-carlos-no')]).toEqual([true, false]);
    fireEvent.press(ver('te-deben-revisar'));
    await verPronto('compartido-revision');
    fireEvent.press(ver('registrar-compartido'));
    await verPronto('compartido-exito');
    expect((c.registrarGastoCompartido as jest.Mock).mock.calls).toHaveLength(1);
    expect((c.registrarGastoCompartido as jest.Mock).mock.calls[0][0]).toMatchObject({
      reparto: { modo: 'REPARTIR', mi_parte: '14.50', partes: [{ tercero_id: 'tania', importe: '15.00', me_debe: 'NO' }, { tercero_id: 'carlos', importe: '15.00', me_debe: 'SI' }] },
    });
  });
});
