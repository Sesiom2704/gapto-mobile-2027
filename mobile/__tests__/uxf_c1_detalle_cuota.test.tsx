// ============================================================
// GAPTO MOBILE 2027
// Fichero: uxf_c1_detalle_cuota.test.tsx
// Ruta: mobile/__tests__/uxf_c1_detalle_cuota.test.tsx
// Descripción: P11 «pagar la cuota desde su previsión» en el cliente (UXF C1, contrato v0.9; manda §21; mandato C1 v1.1). Pruebas de COMPORTAMIENTO con el DTO real del detalle (uxf_c1_fixtures) y la `PagarCuotaScreen` real, sin cambios: (A) despacho y vista de la cuota (R2, R8, R8b, R10, R32, R33, R41, R42, R43; T-C1-30, 31, 32, 32b, 32c, 36, 37, 38, 39f, 40c, 40d, 40e); (B) coexistencia renta/cuota (§21.5; T-C1-40a1, 40a2, 40a3, casos a–f del punto 3 del mandato); (C) navegación con relectura doble y fail-closed (R3, R3b, R6, R28–R31, R36a/b/c, R37, R38, R39, R44; T-C1-20, 26, 27, 28, 39d, 39e, 39g); (D) sesión de pago y éxito acreditado (R7, R12, R23a/b, R24a/b, R25, R26, R27, R34-o/u; T-C1-13..19, 21a/b, 22a/b, 23, 24, 25, 33o, 33u, 38b) y la política heredada de `onRecargar`. Pulsar «Registrar pago» hace 0 escrituras.
// Versión: 0.1.0 (F06 TU-F06 B7 · UXF C1 · P11; contrato C1 v0.9, mandato C1 v1.1)
// Versión: 0.2.0 (S-AUD-1 cierre por delta · B7 · decisión 14a-2): CAMBIO DE DATOS POR DECISIÓN solo en R36c: la variante «la hipoteca no está ACTIVA» lleva lo que el servidor envía en ese estado (`pago_admitido: false` en la próxima cuota), porque el cliente ya no evalúa el estado. Mismo aserto.
// ============================================================

import './tiempos_rn';
import { act, fireEvent, screen, waitFor } from '@testing-library/react-native';
import React from 'react';
import { AccessibilityInfo } from 'react-native';

import type { ClienteContratos } from '../src/api/contratos';
import type { ClienteRentas } from '../src/api/rentas';
import { asociarRentas } from '../src/state/rentasApp';

import {
  CONTRATO, cuota, Detalle, nuevoId, cuotaPagada, cuotaSinRealidad, clienteC1, diferido, escriturasHechas, FID, hip, ID, INDET, montar, MOTIVO_CUOTA, MOTIVO_RENTA,
  MOTIVO_SIN_IDENTIDAD, MOTIVO_TERMINAL, ok, ordinaria, OTRA_FID, PAGAR_DISPONIBLE, PAGAR_SIN_IDENTIDAD, PAGAR_TERMINAL, PAGAR_VARIAS, pagarAnterior, ref,
  rechazo, reiniciarIds, rentaFrontera, rentaReal, TEXTO_NO_MUEVE, vinculo,
} from './uxf_c1_fixtures';
import { renta } from './m3_rentas_fixtures';

jest.mock('expo-font', () => ({ ...jest.requireActual('expo-font'), isLoaded: () => true }));
jest.mock('expo-haptics', () => ({
  impactAsync: jest.fn(() => Promise.resolve()),
  ImpactFeedbackStyle: { Light: 'light', Medium: 'medium', Heavy: 'heavy' },
}));

// Exposición del pago: el módulo real vale true (N-40); aquí se prueban los dos valores sin tocar entorno ni configuración.
let mockExpuesto = true;
jest.mock('../src/domain/hipoteca', () => {
  const m = Object.assign({}, jest.requireActual('../src/domain/hipoteca'));
  Object.defineProperty(m, '__esModule', { value: true });
  Object.defineProperty(m, 'PAGO_CUOTA_EXPUESTO', { get: () => mockExpuesto, enumerable: true });
  return m;
});
const dominioReal = jest.requireActual('../src/domain/hipoteca');

const BOTON = 'prevision-accion-pagar-cuota';
let anuncios: jest.SpyInstance;
beforeEach(() => {
  reiniciarIds();
  mockExpuesto = true;
  anuncios = jest.spyOn(AccessibilityInfo, 'announceForAccessibility').mockImplementation(() => undefined);
});
afterEach(() => anuncios.mockRestore());

const asentar = async () => {
  for (let i = 0; i < 12; i++) await act(async () => undefined);
};
const pulsar = async (id: string) => {
  await act(async () => {
    fireEvent.press(screen.getByTestId(id));
  });
  await asentar();
};
/** Publicaciones del éxito «Cuota N pagada.» (se cuentan las llamadas, no el último texto pintado). */
const publicaciones = () => anuncios.mock.calls.filter((c) => /^Cuota \d+ pagada\.$/.test(String(c[0]))).length;
const sinAccionesOrdinarias = () => {
  expect(screen.queryByTestId('prevision-accion-ya')).toBeNull();
  expect(screen.queryByTestId('prevision-accion-omitir')).toBeNull();
  expect(screen.queryByTestId('prevision-accion-registrar')).toBeNull();
  expect(screen.queryByTestId('prevision-accion-dar-por-cubierta')).toBeNull();
  expect(screen.queryByText('Ya lo registré')).toBeNull();
  expect(screen.queryByText('No hubo este mes')).toBeNull();
};
const abrirDetalle = async (c: ReturnType<typeof clienteC1>, o: { autenticacion?: () => string | null; previsionId?: string } = {}) => {
  const r = montar(c, o);
  await screen.findByTestId('prevision-detalle');
  await asentar();
  return r;
};
/** Del detalle al formulario de pago: pulsar «Registrar pago» y esperar a `PagarCuotaScreen` con la propuesta cargada. */
const abrirPago = async () => {
  await pulsar(BOTON);
  await screen.findByTestId('hip-pago');
  await waitFor(() => expect(screen.getByTestId('hip-pago-confirmar').props.accessibilityState).toMatchObject({ disabled: false }));
};

// ================================================================ (A) despacho y vista de la cuota
describe('A · rama de cuota del detalle', () => {
  test('R8 · cuota con identidad: un único botón «Registrar pago», activo; nunca «Ya lo registré», «No hubo este mes», «Dar por cubierta» ni «Más»', async () => {
    await abrirDetalle(clienteC1({ detalles: [cuota()] }));
    expect(screen.getByTestId(BOTON)).toBeEnabled();
    expect(screen.getAllByText('Registrar pago')).toHaveLength(1);
    sinAccionesOrdinarias();
    expect(screen.queryByTestId('prevision-mas')).toBeNull();
    expect(screen.getByTestId('prevision-estado')).toHaveTextContent('Previsto');
    expect(screen.queryByTestId('detalle-cuota-terminal')).toBeNull();
    expect(screen.getByText(TEXTO_NO_MUEVE)).toBeTruthy(); // cuota no cubierta: la frase se conserva
  });

  test('R8b · T-C1-36b · cuota AMBIGUA (cuota_ref null) no terminal: sin acciones ordinarias y «Registrar pago» atenuado con el motivo del servidor', async () => {
    await abrirDetalle(clienteC1({ detalles: [cuota({ cuota_ref: null }, PAGAR_SIN_IDENTIDAD)] }));
    expect(screen.getByTestId(BOTON)).toBeDisabled();
    expect(screen.getByTestId(`${BOTON}-motivo`)).toHaveTextContent(MOTIVO_SIN_IDENTIDAD);
    sinAccionesOrdinarias();
  });

  test('R41 · T-C1-36 · cuota ambigua Y terminal: sin CTA ni atenuado, con la línea terminal', async () => {
    await abrirDetalle(clienteC1({ detalles: [cuota({ cuota_ref: null, estado: 'OMITIDA' }, PAGAR_TERMINAL)] }));
    expect(screen.queryByTestId(BOTON)).toBeNull();
    expect(screen.queryByText('Registrar pago')).toBeNull();
    expect(screen.getByTestId('detalle-cuota-terminal')).toHaveTextContent(MOTIVO_TERMINAL);
    sinAccionesOrdinarias();
  });

  test('R32 · T-C1-30 · cuota anterior pendiente: atenuado con el motivo del servidor TAL CUAL («vence el», «venció el» o sin fecha)', async () => {
    for (const motivo of ['Antes hay que pagar la cuota 2 (vence el 20/07/2026).', 'Antes hay que pagar la cuota 2 (venció el 20/05/2026).', 'Antes hay que pagar la cuota 2.']) {
      const r = await abrirDetalle(clienteC1({ detalles: [cuota({ cuota_ref: ref({ primera_no_realizada: 2 }) }, pagarAnterior(motivo))] }));
      expect(screen.getByTestId(BOTON)).toBeDisabled();
      expect(screen.getByTestId(`${BOTON}-motivo`)).toHaveTextContent(motivo);
      sinAccionesOrdinarias();
      r.unmount();
    }
  });

  test('T-C1-31 · motivos de hipoteca no ACTIVA y de varias hipotecas, mostrados tal cual (no terminal)', async () => {
    for (const pagar of [{ disponible: false, motivo: MOTIVO_SIN_IDENTIDAD, codigo: 'VARIAS_HIPOTECAS' }, { disponible: false, motivo: 'Esta hipoteca no admite pagos ahora.', codigo: 'HIPOTECA_NO_ADMITE_PAGOS' }]) {
      const r = await abrirDetalle(clienteC1({ detalles: [cuota({}, pagar)] }));
      expect(screen.getByTestId(BOTON)).toBeDisabled();
      expect(screen.getByTestId(`${BOTON}-motivo`)).toHaveTextContent(pagar.motivo);
      r.unmount();
    }
  });

  test('R33 · R43 · T-C1-38 · T-C1-40d · terminales (REALIZADA con realidad, REALIZADA_SIN_REALIDAD_ACTIVA, OMITIDA, CANCELADA): sin CTA y con los literales exactos', async () => {
    const casos: [ReturnType<typeof cuota>, string][] = [
      [cuotaPagada('h-otro'), 'Cubierta'],
      [cuotaSinRealidad(), 'Pagada, sin pago registrado'],
      [cuota({ estado: 'OMITIDA' }, PAGAR_TERMINAL), 'Omitida'],
      [cuota({ estado: 'CANCELADA' }, PAGAR_TERMINAL), 'Cancelada'],
    ];
    for (const [d, estado] of casos) {
      const r = await abrirDetalle(clienteC1({ detalles: [d] }));
      expect(screen.getByTestId('prevision-estado')).toHaveTextContent(estado);
      expect(screen.getByTestId('detalle-cuota-terminal')).toHaveTextContent('Esta previsión ya no está pendiente: aquí solo se consulta.');
      expect(screen.queryByTestId(BOTON)).toBeNull();
      expect(screen.queryByText('Registrar pago')).toBeNull();
      expect(screen.queryByTestId('prevision-mas')).toBeNull();
      sinAccionesOrdinarias();
      r.unmount();
    }
  });

  test('R43 · T-C1-38 · REALIZADA_SIN_REALIDAD_ACTIVA nunca es «Cubierta»', async () => {
    await abrirDetalle(clienteC1({ detalles: [cuotaSinRealidad()] }));
    expect(screen.getByTestId('prevision-estado')).toHaveTextContent('Pagada, sin pago registrado');
    expect(screen.queryByText(/Cubierta/)).toBeNull();
  });

  test('R42 · T-C1-37 · REALIZADA_SIN_REALIDAD_ACTIVA con la identidad NO acreditada (cuota_ref null): tampoco es «Cubierta»', async () => {
    await abrirDetalle(clienteC1({ detalles: [cuotaSinRealidad({ cuota_ref: null })] }));
    expect(screen.getByTestId('prevision-estado')).toHaveTextContent('Pagada, sin pago registrado');
    expect(screen.queryByText(/Cubierta/)).toBeNull();
    expect(screen.queryByTestId(BOTON)).toBeNull();
  });

  test('T-C1-32 · la cuota cubierta con pago real NO muestra «Es una previsión: no ha movido dinero.»', async () => {
    await abrirDetalle(clienteC1({ detalles: [cuotaPagada('h-1')] }));
    expect(screen.getByTestId('prevision-estado')).toHaveTextContent('Cubierta');
    expect(screen.queryByText(TEXTO_NO_MUEVE)).toBeNull();
  });

  test('T-C1-32c · la cuota REALIZADA_SIN_REALIDAD_ACTIVA conserva la frase (no se suprime en toda terminal)', async () => {
    await abrirDetalle(clienteC1({ detalles: [cuotaSinRealidad()] }));
    expect(screen.getByText(TEXTO_NO_MUEVE)).toBeTruthy();
  });

  test('T-C1-32b · regresión: la ORDINARIA con cobertura conserva la frase y sus acciones', async () => {
    const c = clienteC1({ detalles: [cuota()] });
    c.detallePrevision.mockImplementation(async () => ok(ordinaria({ id: 'seguro', cubierto: '40.00', queda: '34.00', con_realidad: true, pagos: 1 })));
    await abrirDetalle(c, { previsionId: 'seguro' });
    expect(screen.getAllByText(TEXTO_NO_MUEVE).length).toBeGreaterThan(0);
  });

  test('R10 · PAGO_CUOTA_EXPUESTO = false → sin botón; la constante real vale true (N-40)', async () => {
    expect(dominioReal.PAGO_CUOTA_EXPUESTO).toBe(true);
    mockExpuesto = false;
    await abrirDetalle(clienteC1({ detalles: [cuota()] }));
    expect(screen.queryByTestId(BOTON)).toBeNull();
    sinAccionesOrdinarias();
  });

  test('M-C1-41 (frontera sintética del cliente) · `disponible: true` con `cuota_ref` null: el botón NO se habilita (cardinalidad desconocida no es válida)', async () => {
    // DTO imposible en el servidor del candidato (boton_cuota da disponible solo con identidad): prueba la guarda defensiva del cliente.
    await abrirDetalle(clienteC1({ detalles: [cuota({ cuota_ref: null }, PAGAR_DISPONIBLE)] }));
    expect(screen.getByTestId(BOTON)).toBeDisabled();
    expect(screen.getByTestId(`${BOTON}-motivo`)).toHaveTextContent(MOTIVO_SIN_IDENTIDAD);
  });

  test('T-C1-39f · cuota terminal en una propiedad con varias financiaciones (cuota_ref null): sin CTA', async () => {
    await abrirDetalle(clienteC1({ detalles: [cuota({ cuota_ref: null, estado: 'REALIZADA', con_realidad: true, vinculos: [vinculo('h-x')] }, PAGAR_TERMINAL)] }));
    expect(screen.queryByTestId(BOTON)).toBeNull();
    sinAccionesOrdinarias();
  });
});

// ================================================================ (B) coexistencia renta / cuota / ordinaria (§21.5)
function rentasFalsas(disponibles: boolean) {
  const rentas = {
    sonda: jest.fn(async () => disponibles), renta: jest.fn(async () => ok(renta())), admisionCobro: jest.fn(async () => INDET),
    tareas: jest.fn(async () => ok({ dia_funcional: '2026-12-07', tareas: [] })), repartoCuenta: jest.fn(async () => INDET), altaRenta: jest.fn(async () => INDET),
    cobrar: jest.fn(async () => INDET), perdonar: jest.fn(async () => INDET), prorrogar: jest.fn(async () => INDET), terminar: jest.fn(async () => INDET),
  } as unknown as ClienteRentas;
  const contratos = { contrato: jest.fn(async () => INDET) } as unknown as ClienteContratos;
  return { rentas, contratos };
}
const conRenta = (d: ReturnType<typeof cuota>, b7: boolean | null) => {
  const c = clienteC1({ detalles: [cuota()] });
  c.detallePrevision.mockImplementation(async () => ok(d));
  if (b7 !== null) asociarRentas(c, rentasFalsas(b7));
  return c;
};

describe('B · precedencia renta/cuota (casos a–f del punto 3 del mandato)', () => {
  test('a) T-C1-40a1 · renta REAL con su flujo B7 disponible: abre B7, nunca el pago de una cuota', async () => {
    const c = conRenta(rentaReal(), true);
    montar(c, { previsionId: 'renta-dic' });
    expect(await screen.findByTestId('renta-b7')).toBeTruthy();
    expect(screen.queryByTestId(BOTON)).toBeNull();
    expect(c.hipotecaDePropiedad).not.toHaveBeenCalled();
    expect(escriturasHechas(c)).toBe(0);
  });

  test('a) T-C1-40a1 (frontera) · renta con `pagar_cuota` deshabilitada y B7 disponible: abre B7', async () => {
    const c = conRenta(rentaFrontera(), true);
    montar(c, { previsionId: 'renta-dic' });
    expect(await screen.findByTestId('renta-b7')).toBeTruthy();
    expect(screen.queryByTestId(BOTON)).toBeNull();
  });

  test('b) T-C1-40a2 · renta REAL sin B7 (rentas no disponibles): sin pago de cuota y sin recuperar acciones genéricas (todas atenuadas con su motivo)', async () => {
    for (const b7 of [false, null]) {
      const c = conRenta(rentaReal(), b7);
      const r = await abrirDetalle(c, { previsionId: 'renta-dic' });
      expect(screen.queryByTestId('renta-b7')).toBeNull();
      expect(screen.queryByTestId(BOTON)).toBeNull();
      expect(screen.getByTestId('prevision-accion-registrar')).toBeDisabled();
      expect(screen.getByTestId('prevision-accion-ya')).toBeDisabled();
      expect(screen.getByTestId('prevision-accion-omitir')).toBeDisabled();
      expect(screen.getByTestId('prevision-accion-ya-motivo')).toHaveTextContent(MOTIVO_RENTA);
      r.unmount();
    }
  });

  test('c) T-C1-40a3 · el DTO REAL de una renta no lleva `pagar_cuota` ni `cuota_ref` (inalcanzable con datos normales: una renta no tiene filas de cuota)', () => {
    const d = rentaReal();
    expect('pagar_cuota' in d.acciones).toBe(false);
    expect('cuota_ref' in d).toBe(false);
  });

  test('c) T-C1-40a3 (DTO de FRONTERA de la regla real de `_ampliar_rentas`) · renta con `pagar_cuota` presente pero deshabilitada, sin B7: NO entra en la rama de cuota', async () => {
    for (const contrato of [CONTRATO, null]) {
      const d = rentaFrontera(contrato);
      expect(d.acciones.pagar_cuota).toEqual({ disponible: false, motivo: MOTIVO_RENTA, codigo: 'PREVISION_DE_RENTA' });
      const r = await abrirDetalle(conRenta(d, null), { previsionId: 'renta-dic' });
      expect(screen.queryByTestId(BOTON)).toBeNull();
      // Se pinta como la renta de siempre: las genéricas, todas atenuadas con el motivo de la renta.
      expect(screen.getByTestId('prevision-accion-ya')).toBeDisabled();
      expect(screen.getByTestId('prevision-accion-ya-motivo')).toHaveTextContent(MOTIVO_RENTA);
      r.unmount();
    }
  });

  test('d) cuota auténtica ambigua (cuota_ref null), aunque haya rentas disponibles: sigue en el tratamiento seguro de cuota ambigua', async () => {
    await abrirDetalle(conRenta(cuota({ cuota_ref: null }, PAGAR_SIN_IDENTIDAD), true));
    expect(screen.queryByTestId('renta-b7')).toBeNull();
    expect(screen.getByTestId(BOTON)).toBeDisabled();
    sinAccionesOrdinarias();
  });

  test('e) T-C1-40c · la cuota (también terminal) no entra en RentasFlujo con las rentas disponibles', async () => {
    let r = await abrirDetalle(conRenta(cuota(), true));
    expect(screen.queryByTestId('renta-b7')).toBeNull();
    expect(screen.getByTestId(BOTON)).toBeEnabled();
    r.unmount();
    r = await abrirDetalle(conRenta(cuotaPagada('h-1'), true));
    expect(screen.queryByTestId('renta-b7')).toBeNull();
    expect(screen.queryByTestId(BOTON)).toBeNull();
    expect(screen.getByTestId('detalle-cuota-terminal')).toBeTruthy();
  });

  test('f) R2 · T-C1-40e · la ORDINARIA conserva sus acciones y no pinta nada de la cuota', async () => {
    const c = clienteC1({ detalles: [cuota()] });
    c.detallePrevision.mockImplementation(async () => ok(ordinaria()));
    await abrirDetalle(c, { previsionId: 'luz' });
    expect(screen.getByTestId('prevision-accion-registrar')).toBeEnabled();
    expect(screen.getByTestId('prevision-accion-ya')).toBeEnabled();
    expect(screen.getByTestId('prevision-accion-omitir')).toBeEnabled();
    expect(screen.queryByTestId(BOTON)).toBeNull();
    expect(screen.queryByTestId('detalle-cuota-terminal')).toBeNull();
    expect(screen.getByText(TEXTO_NO_MUEVE)).toBeTruthy();
    expect(screen.getByTestId('prevision-estado')).toHaveTextContent('Previsto');
  });
});

// ================================================================ (C) navegación
describe('C · «Registrar pago» relee, reevalúa y solo navega', () => {
  test('T-C1-20 · R6 · abre `PagarCuotaScreen` (no el cuadro) con la cuota 3, con 0 escrituras; «Cancelar» vuelve al detalle y relee', async () => {
    const c = clienteC1({ detalles: [cuota()] });
    await abrirDetalle(c);
    await abrirPago();
    expect(screen.getByText('Cuota 3 de 6')).toBeTruthy();
    expect(screen.queryByTestId('hip-cuadro')).toBeNull();
    expect(c.hipotecaDePropiedad).toHaveBeenCalledWith('p1');
    expect(c.detallePrevision).toHaveBeenCalledTimes(2); // la carga y la relectura al pulsar
    expect(escriturasHechas(c)).toBe(0);
    await pulsar('hip-pago-cancelar');
    expect(await screen.findByTestId('prevision-detalle')).toBeTruthy();
    expect(c.detallePrevision).toHaveBeenCalledTimes(3);
    expect(escriturasHechas(c)).toBe(0);
  });

  test('T-C1-26 · R28 · la disponibilidad se pierde en la relectura (la cuota anterior queda pendiente): no se abre', async () => {
    const motivo = 'Antes hay que pagar la cuota 2 (venció el 20/05/2026).';
    const c = clienteC1({ detalles: [cuota(), cuota({ cuota_ref: ref({ primera_no_realizada: 2 }) }, pagarAnterior(motivo))] });
    await abrirDetalle(c);
    await pulsar(BOTON);
    expect(screen.queryByTestId('hip-pago')).toBeNull();
    expect(screen.getByTestId('detalle-cuota-aviso')).toHaveTextContent(/^No se puede abrir el pago de esta cuota ahora\./);
    expect(screen.getByTestId(`${BOTON}-motivo`)).toHaveTextContent(motivo); // se pinta la lectura nueva
    expect(escriturasHechas(c)).toBe(0);
  });

  test('T-C1-39g · la segunda lectura acredita multiplicidad (VARIAS_HIPOTECAS): no se navega ni se reutiliza la elegibilidad antigua', async () => {
    const c = clienteC1({ detalles: [cuota(), cuota({}, PAGAR_VARIAS)] });
    await abrirDetalle(c);
    await pulsar(BOTON);
    expect(screen.queryByTestId('hip-pago')).toBeNull();
    expect(screen.getByTestId('detalle-cuota-aviso')).toBeTruthy();
  });

  test('T-C1-39g · la segunda lectura acredita una identidad DISTINTA (otra cuota, con L-HIP compatible): no se navega', async () => {
    const c = clienteC1({ detalles: [cuota(), cuota({ cuota_ref: ref({ numero_cuota: 4, vencimiento_cuota: '2026-07-20' }) })] });
    await abrirDetalle(c);
    await pulsar(BOTON);
    expect(screen.queryByTestId('hip-pago')).toBeNull();
    expect(screen.getByTestId('detalle-cuota-aviso')).toBeTruthy();
  });

  test('T-C1-39e · la relectura da la identidad ambigua (cuota_ref null): no se navega y solo el aviso seguro (R39: sin la segunda frase)', async () => {
    const c = clienteC1({ detalles: [cuota(), cuota({ cuota_ref: null }, PAGAR_SIN_IDENTIDAD)] });
    await abrirDetalle(c);
    await pulsar(BOTON);
    expect(screen.queryByTestId('hip-pago')).toBeNull();
    expect(screen.getByTestId('detalle-cuota-aviso')).toHaveTextContent(/^No se puede abrir el pago de esta cuota ahora\.$/);
  });

  test('T-C1-27 · R29 · el usuario cambia de detalle durante la relectura: no se abre', async () => {
    const c = clienteC1({ detalles: [cuota()] });
    const pendiente = diferido<ReturnType<typeof ok>>();
    const r = await abrirDetalle(c);
    c.hipotecaDePropiedad.mockImplementationOnce(() => pendiente.promesa as never);
    await act(async () => {
      fireEvent.press(screen.getByTestId(BOTON));
    });
    r.rerender(<Detalle cliente={c} previsionId="luz" />);
    await asentar();
    expect(screen.getByTestId('prevision-accion-ya')).toBeTruthy(); // el detalle visible es ya el de la ordinaria
    await act(async () => pendiente.resolver(ok({ hipoteca: hip() })));
    await asentar();
    expect(screen.queryByTestId('hip-pago')).toBeNull();
    expect(escriturasHechas(c)).toBe(0);
  });

  test('T-C1-39d · M-C1-03a · L-HIP devuelve OTRA financiación (LIMIT 1), con fila y versión compatibles: no se navega', async () => {
    const c = clienteC1({ detalles: [cuota()], hipotecas: [hip({ financiacion_id: OTRA_FID })] });
    await abrirDetalle(c);
    await pulsar(BOTON);
    expect(screen.queryByTestId('hip-pago')).toBeNull();
    expect(screen.getByTestId('detalle-cuota-aviso')).toHaveTextContent(/^No se puede abrir el pago de esta cuota ahora\.$/); // R37: sin la segunda frase
  });

  test('M-C1-03b · el NÚMERO de la fila de L-HIP no coincide (mismo vencimiento): no se navega', async () => {
    const h = hip();
    const c = clienteC1({ detalles: [cuota()], hipotecas: [{ ...h, cuotas: h.cuotas.map((q) => (q.numero === 3 ? { ...q, numero: 30 } : q)) }] });
    await abrirDetalle(c);
    await pulsar(BOTON);
    expect(screen.queryByTestId('hip-pago')).toBeNull();
  });

  test('M-C1-03d · el VENCIMIENTO de la fila de L-HIP no coincide (mismo número): no se navega', async () => {
    const h = hip();
    const c = clienteC1({ detalles: [cuota()], hipotecas: [{ ...h, cuotas: h.cuotas.map((q) => (q.numero === 3 ? { ...q, vencimiento: '2026-06-21' } : q)) }] });
    await abrirDetalle(c);
    await pulsar(BOTON);
    expect(screen.queryByTestId('hip-pago')).toBeNull();
  });

  test('T-C1-28 · R30 · M-C1-26 · L-HIP con DOS filas compatibles: falla cerrado (nunca la primera)', async () => {
    const h = hip();
    const c = clienteC1({ detalles: [cuota()], hipotecas: [{ ...h, cuotas: [...h.cuotas, { ...h.cuotas[2], version_id: 'dup' }] }] });
    await abrirDetalle(c);
    await pulsar(BOTON);
    expect(screen.queryByTestId('hip-pago')).toBeNull();
    expect(screen.getByTestId('detalle-cuota-aviso')).toHaveTextContent(/^No se puede abrir el pago de esta cuota ahora\.$/); // R36b
  });

  test('R3b · M-C1-11 · versión distinta en la primera pareja: se releen LAS DOS y, con el detalle NUEVO, se abre', async () => {
    const c = clienteC1({ detalles: [cuota(), cuota(), cuota({ cuota_ref: ref({ financiacion_row_version: 4 }) })], hipotecas: [hip({ row_version: 4 })] });
    await abrirDetalle(c);
    await abrirPago();
    expect(c.detallePrevision).toHaveBeenCalledTimes(3);
    expect(c.hipotecaDePropiedad).toHaveBeenCalledTimes(2);
    expect(escriturasHechas(c)).toBe(0);
  });

  test('M-C1-03c · R38 · la versión sigue sin coincidir tras releer las dos: no se navega; con evidencia positiva, «Ábrela desde la hipoteca.»', async () => {
    const c = clienteC1({ detalles: [cuota()], hipotecas: [hip({ row_version: 4 })] });
    await abrirDetalle(c);
    await pulsar(BOTON);
    expect(screen.queryByTestId('hip-pago')).toBeNull();
    expect(c.detallePrevision).toHaveBeenCalledTimes(3); // carga + dos relecturas, nunca más
    expect(c.hipotecaDePropiedad).toHaveBeenCalledTimes(2);
    expect(screen.getByTestId('detalle-cuota-aviso')).toHaveTextContent('No se puede abrir el pago de esta cuota ahora. Ábrela desde la hipoteca.');
  });

  test('R36a · M-C1-33 · misma financiación pero la fila objetivo no es alcanzable (ausente): sin la segunda frase', async () => {
    const h = hip({ row_version: 4 });
    const c = clienteC1({ detalles: [cuota()], hipotecas: [{ ...h, cuotas: h.cuotas.filter((q) => q.numero !== 3) }] });
    await abrirDetalle(c);
    await pulsar(BOTON);
    expect(screen.getByTestId('detalle-cuota-aviso')).toHaveTextContent(/^No se puede abrir el pago de esta cuota ahora\.$/);
  });

  test('R36b · M-C1-33b · identidad ambigua en L-HIP (dos filas compatibles, la próxima es una de ellas): sin la segunda frase', async () => {
    const h = hip({ row_version: 4 });
    const c = clienteC1({ detalles: [cuota()], hipotecas: [{ ...h, cuotas: [...h.cuotas, { ...h.cuotas[2], version_id: 'dup' }] }] });
    await abrirDetalle(c);
    await pulsar(BOTON);
    expect(screen.getByTestId('detalle-cuota-aviso')).toHaveTextContent(/^No se puede abrir el pago de esta cuota ahora\.$/);
  });

  test('R36c · M-C1-33c · la vía no permite abrir el pago de ESA cuota (el cuadro ofrece otra próxima o la hipoteca no está ACTIVA): sin la segunda frase', async () => {
    const h = hip({ row_version: 4 });
    for (const variante of [{ ...h, proxima_cuota: h.cuotas[3] }, { ...h, estado: 'CANCELADA', proxima_cuota: { ...h.proxima_cuota!, pago_admitido: false } }]) {
      const c = clienteC1({ detalles: [cuota()], hipotecas: [variante] });
      const r = await abrirDetalle(c);
      await pulsar(BOTON);
      expect(screen.getByTestId('detalle-cuota-aviso')).toHaveTextContent(/^No se puede abrir el pago de esta cuota ahora\.$/);
      r.unmount();
    }
  });
});


// ================================================================ (D) sesión de pago y éxito acreditado
type Pago = { intencion_id: string };
const intencionDe = (c: ReturnType<typeof clienteC1>, i = 0) => (c.pagarCuotaHipoteca.mock.calls[i] as unknown as [string, number, Pago])[2].intencion_id;

/** Cliente cuyo pago queda pendiente hasta que la prueba lo resuelve. */
function conPagoPendiente(detallesTras: (i: string) => ReturnType<typeof cuota>[], extra: Partial<Parameters<typeof clienteC1>[0]> = {}) {
  const pendientes: { pl: Pago; d: ReturnType<typeof diferido<unknown>> }[] = [];
  const pagar = jest.fn((_f: string, _n: number, pl: Pago) => {
    const d = diferido<unknown>();
    pendientes.push({ pl, d });
    return d.promesa;
  });
  const c = clienteC1({ detalles: [cuota()], pagar, ...extra });
  const tras = (i: string) => {
    const seq = detallesTras(i);
    let k = 0;
    c.detallePrevision.mockImplementation(async (id: string) => (id === ID ? ok(seq[Math.min(k++, seq.length - 1)]) : ok(ordinaria({ id }))));
  };
  return { c, pendientes, tras };
}
const okPago = (hechoId: string, idempotente = false) => ok({ idempotente, hecho_id: hechoId, hipoteca: hip({ cuotas_pagadas: 3 }) });

describe('D · sesión de pago (§13, §18.1, §19.1, §20.1, §21.2)', () => {
  test('R7 · T-C1-25 · éxito acreditado: «Cubierta» y «Cuota 3 pagada.» UNA vez; al reabrir el detalle, «Cubierta» sin «pagada»', async () => {
    const { c, pendientes, tras } = conPagoPendiente((i) => [cuotaPagada(i)]);
    const r = await abrirDetalle(c);
    await abrirPago();
    await pulsar('hip-pago-confirmar');
    const i = pendientes[0].pl.intencion_id;
    tras(i);
    await act(async () => pendientes[0].d.resolver(okPago(i)));
    await asentar();
    expect(await screen.findByTestId('detalle-cuota-pagada')).toHaveTextContent('Cuota 3 pagada.');
    expect(screen.getByTestId('prevision-estado')).toHaveTextContent('Cubierta');
    expect(publicaciones()).toBe(1);
    expect(c.pagarCuotaHipoteca).toHaveBeenCalledTimes(1);
    expect(c.pagarCuotaHipoteca).toHaveBeenCalledWith(FID, 3, expect.objectContaining({ intencion_id: i }));
    r.unmount();
    await abrirDetalle(c);
    expect(screen.getByTestId('prevision-estado')).toHaveTextContent('Cubierta');
    expect(screen.queryByTestId('detalle-cuota-pagada')).toBeNull();
    expect(publicaciones()).toBe(1);
  });

  test('T-C1-16 · replay idempotente de la MISMA intención (idempotente: true): éxito una sola vez', async () => {
    const { c, pendientes, tras } = conPagoPendiente((i) => [cuotaPagada(i)]);
    await abrirDetalle(c);
    await abrirPago();
    await pulsar('hip-pago-confirmar');
    const i = pendientes[0].pl.intencion_id;
    tras(i);
    await act(async () => pendientes[0].d.resolver(okPago(i, true)));
    await asentar();
    expect(screen.getByTestId('detalle-cuota-pagada')).toHaveTextContent('Cuota 3 pagada.');
    expect(publicaciones()).toBe(1);
  });

  test('T-C1-15 · INDETERMINADO: la pantalla reenvía con la MISMA intención; el éxito solo llega con el OK correlacionado', async () => {
    const respuestas: unknown[] = [INDET];
    const pagar = jest.fn(async (_f: string, _n: number, pl: Pago) => (respuestas.length ? respuestas.shift() : okPago(pl.intencion_id)));
    const c = clienteC1({ detalles: [cuota()], pagar });
    await abrirDetalle(c);
    await abrirPago();
    await pulsar('hip-pago-confirmar');
    expect(screen.getByTestId('hip-pago-aviso')).toBeTruthy();
    expect(publicaciones()).toBe(0);
    const i = intencionDe(c);
    c.detallePrevision.mockImplementation(async () => ok(cuotaPagada(i)));
    await pulsar('hip-pago-confirmar');
    expect(intencionDe(c, 1)).toBe(i);
    expect(await screen.findByTestId('detalle-cuota-pagada')).toHaveTextContent('Cuota 3 pagada.');
    expect(publicaciones()).toBe(1);
  });

  test('T-C1-13 · M-C1-16 · «Cancelar» con el pago en vuelo: la respuesta tardía NO declara éxito, pero sí dispara la relectura', async () => {
    const { c, pendientes, tras } = conPagoPendiente((i) => [cuotaPagada(i)]);
    await abrirDetalle(c);
    await abrirPago();
    await act(async () => {
      fireEvent.press(screen.getByTestId('hip-pago-confirmar'));
    });
    await pulsar('hip-pago-cancelar');
    expect(screen.getByTestId('prevision-detalle')).toBeTruthy();
    const i = pendientes[0].pl.intencion_id;
    tras(i);
    const antes = c.detallePrevision.mock.calls.length;
    await act(async () => pendientes[0].d.resolver(okPago(i)));
    await asentar();
    expect(c.detallePrevision.mock.calls.length).toBeGreaterThan(antes);
    expect(screen.getByTestId('prevision-estado')).toHaveTextContent('Cubierta');
    expect(screen.queryByTestId('detalle-cuota-pagada')).toBeNull();
    expect(publicaciones()).toBe(0);
  });

  test('T-C1-14 · respuesta tardía tras cambiar a otro detalle: sin éxito', async () => {
    const { c, pendientes, tras } = conPagoPendiente((i) => [cuotaPagada(i)]);
    const r = await abrirDetalle(c);
    await abrirPago();
    await act(async () => {
      fireEvent.press(screen.getByTestId('hip-pago-confirmar'));
    });
    const i = pendientes[0].pl.intencion_id;
    tras(i);
    // En la app, abrir otra previsión monta un detalle NUEVO (clave nueva): el anterior se desmonta.
    r.unmount();
    await abrirDetalle(c, { previsionId: 'luz' });
    expect(screen.getByTestId('prevision-accion-ya')).toBeTruthy();
    await act(async () => pendientes[0].d.resolver(okPago(i)));
    await asentar();
    expect(publicaciones()).toBe(0);
  });

  test('T-C1-14b · el detalle visible CAMBIA mientras se espera la relectura (misma pantalla montada, sesión aún abierta): sin éxito', async () => {
    const { c, pendientes } = conPagoPendiente(() => [cuota()]);
    const r = await abrirDetalle(c);
    await abrirPago();
    await act(async () => {
      fireEvent.press(screen.getByTestId('hip-pago-confirmar'));
    });
    const i = pendientes[0].pl.intencion_id;
    const relectura = diferido<unknown>();
    c.detallePrevision.mockImplementation((id: string) => (id === ID ? (relectura.promesa as never) : Promise.resolve(ok(ordinaria({ id })))));
    await act(async () => pendientes[0].d.resolver(okPago(i)));
    await asentar();
    r.rerender(<Detalle cliente={c} previsionId="luz" />);
    await asentar();
    await act(async () => relectura.resolver(ok(cuotaPagada(i))));
    await asentar();
    expect(publicaciones()).toBe(0);
  });

  test('T-C1-23 · M-C1-22 · el detalle se CIERRA mientras se espera la relectura: sin éxito (vigencia comprobada después de la espera)', async () => {
    const { c, pendientes } = conPagoPendiente(() => [cuota()]);
    const r = await abrirDetalle(c);
    await abrirPago();
    await act(async () => {
      fireEvent.press(screen.getByTestId('hip-pago-confirmar'));
    });
    const i = pendientes[0].pl.intencion_id;
    const relectura = diferido<unknown>();
    c.detallePrevision.mockImplementation(() => relectura.promesa as never);
    await act(async () => pendientes[0].d.resolver(okPago(i)));
    await asentar();
    r.unmount(); // «Atrás» durante la espera de la relectura
    await act(async () => relectura.resolver(ok(cuotaPagada(i))));
    await asentar();
    expect(publicaciones()).toBe(0);
  });

  test('T-C1-17 · REALIZADA por otra vía (realidad preexistente): «Cubierta», nunca «pagada»', async () => {
    await abrirDetalle(clienteC1({ detalles: [cuotaPagada('h-del-cuadro')] }));
    expect(screen.getByTestId('prevision-estado')).toHaveTextContent('Cubierta');
    expect(screen.queryByTestId('detalle-cuota-pagada')).toBeNull();
    expect(publicaciones()).toBe(0);
  });

  test('T-C1-38b · M-C1-38b · OK de I, pero la relectura acredita la realidad PREEXISTENTE de otro hecho: «Cubierta» sin «Cuota N pagada.»', async () => {
    const { c, pendientes, tras } = conPagoPendiente(() => [cuotaPagada('h-preexistente')]);
    await abrirDetalle(c);
    await abrirPago();
    await pulsar('hip-pago-confirmar');
    tras('');
    const i = pendientes[0].pl.intencion_id;
    await act(async () => pendientes[0].d.resolver(okPago(i)));
    await asentar();
    expect(screen.getByTestId('prevision-estado')).toHaveTextContent('Cubierta');
    expect(publicaciones()).toBe(0);
  });

  test('T-C1-18 · M-C1-18 · reversión: OK de I y la relectura ya no está REALIZADA (vínculo de I presente): sin éxito', async () => {
    const { c, pendientes, tras } = conPagoPendiente((i) => [cuota({ con_realidad: true, vinculos: [vinculo(i)] })]);
    await abrirDetalle(c);
    await abrirPago();
    await pulsar('hip-pago-confirmar');
    const i = pendientes[0].pl.intencion_id;
    tras(i);
    await act(async () => pendientes[0].d.resolver(okPago(i)));
    await asentar();
    expect(publicaciones()).toBe(0);
  });

  test('R23a · T-C1-21a · M-C1-20a · OK con `hecho_id` = J (≠ intención enviada I) y realidad activa de J: sin «pagada»', async () => {
    const { c, pendientes, tras } = conPagoPendiente(() => [cuotaPagada('hecho-J')]);
    await abrirDetalle(c);
    await abrirPago();
    await pulsar('hip-pago-confirmar');
    tras('');
    await act(async () => pendientes[0].d.resolver(okPago('hecho-J')));
    await asentar();
    expect(publicaciones()).toBe(0);
  });

  test('R26 · T-C1-24 · un id GENERADO en un render y no enviado no cuenta: OK con ese id y su vínculo → sin éxito', async () => {
    const { c, pendientes, tras } = conPagoPendiente(() => [cuota()]);
    await abrirDetalle(c);
    await abrirPago();
    await pulsar('hip-pago-confirmar');
    const enviada = pendientes[0].pl.intencion_id;
    // `PagarCuotaScreen` evalúa `useRef(p.nuevoId())` en cada render: el último id generado NO se ha enviado.
    const generado = nuevoId();
    expect(generado).not.toBe(enviada);
    tras('');
    c.detallePrevision.mockImplementation(async (id: string) => ok(id === ID ? cuotaPagada(generado) : ordinaria({ id })));
    await act(async () => pendientes[0].d.resolver(okPago(generado)));
    await asentar();
    expect(publicaciones()).toBe(0);
  });

  test('R23b · T-C1-21b · M-C1-20b · OK de I (`hecho_id` = I) pero el vínculo activo es de J: sin «pagada»', async () => {
    const { c, pendientes, tras } = conPagoPendiente(() => [cuotaPagada('hecho-J')]);
    await abrirDetalle(c);
    await abrirPago();
    await pulsar('hip-pago-confirmar');
    const i = pendientes[0].pl.intencion_id;
    tras(i);
    await act(async () => pendientes[0].d.resolver(okPago(i)));
    await asentar();
    expect(publicaciones()).toBe(0);
  });

  test('R24a · T-C1-22a · M-C1-21a · (frontera sintética del cliente) REALIZADA sin derivado y SIN vínculo activo: sin «pagada»', async () => {
    // Combinación que una instantánea SQL válida no da (REALIZADA sin derivado implica realidad): fixture sintético de frontera (§20.1).
    const { c, pendientes, tras } = conPagoPendiente(() => [cuotaPagada('x', { vinculos: [] })]);
    await abrirDetalle(c);
    await abrirPago();
    await pulsar('hip-pago-confirmar');
    const i = pendientes[0].pl.intencion_id;
    tras(i);
    await act(async () => pendientes[0].d.resolver(okPago(i)));
    await asentar();
    expect(publicaciones()).toBe(0);
  });

  test('R24b · T-C1-22b · M-C1-21b · vínculo activo de I presente pero el derivado es incompatible: sin «pagada»', async () => {
    const { c, pendientes, tras } = conPagoPendiente((i) => [cuotaPagada(i, { estado_derivado: 'REQUIERE_REVISION' })]);
    await abrirDetalle(c);
    await abrirPago();
    await pulsar('hip-pago-confirmar');
    const i = pendientes[0].pl.intencion_id;
    tras(i);
    await act(async () => pendientes[0].d.resolver(okPago(i)));
    await asentar();
    expect(publicaciones()).toBe(0);
  });

  test('mismo `cuota_ref` · la relectura acredita el pago de I pero en OTRA cuota de la referencia: sin «pagada»', async () => {
    const { c, pendientes, tras } = conPagoPendiente((i) => [cuotaPagada(i, { cuota_ref: ref({ numero_cuota: 4, vencimiento_cuota: '2026-07-20' }) })]);
    await abrirDetalle(c);
    await abrirPago();
    await pulsar('hip-pago-confirmar');
    const i = pendientes[0].pl.intencion_id;
    tras(i);
    await act(async () => pendientes[0].d.resolver(okPago(i)));
    await asentar();
    expect(publicaciones()).toBe(0);
  });

  test('R34-o · T-C1-33o · M-C1-31o · cambia SOLO el owner durante la espera: sin éxito', async () => {
    const { c, pendientes, tras } = conPagoPendiente((i) => [cuotaPagada(i)], { owners: ['Moisés', 'Otra persona'] });
    await abrirDetalle(c);
    await abrirPago();
    await pulsar('hip-pago-confirmar');
    const i = pendientes[0].pl.intencion_id;
    tras(i);
    await act(async () => pendientes[0].d.resolver(okPago(i)));
    await asentar();
    expect(c.yo).toHaveBeenCalledTimes(2);
    expect(publicaciones()).toBe(0);
  });

  test('R34-u · T-C1-33u · M-C1-31u · cambia SOLO la autenticación durante la espera: sin éxito', async () => {
    let auth = 'CONECTADA#3';
    const { c, pendientes, tras } = conPagoPendiente((i) => [cuotaPagada(i)]);
    await abrirDetalle(c, { autenticacion: () => auth });
    await abrirPago();
    await pulsar('hip-pago-confirmar');
    const i = pendientes[0].pl.intencion_id;
    tras(i);
    auth = 'CONECTADA#5'; // desconexión y reconexión durante la espera
    await act(async () => pendientes[0].d.resolver(okPago(i)));
    await asentar();
    expect(publicaciones()).toBe(0);
  });

  test('control de R34 · con owner y autenticación sin cambiar, el mismo recorrido SÍ publica el éxito', async () => {
    const auth = 'CONECTADA#3';
    const { c, pendientes, tras } = conPagoPendiente((i) => [cuotaPagada(i)], { owners: ['Moisés', 'Moisés'] });
    await abrirDetalle(c, { autenticacion: () => auth });
    await abrirPago();
    await pulsar('hip-pago-confirmar');
    const i = pendientes[0].pl.intencion_id;
    tras(i);
    await act(async () => pendientes[0].d.resolver(okPago(i)));
    await asentar();
    expect(publicaciones()).toBe(1);
  });

  test('T-C1-19 · dos sesiones: la cancelada no contamina la nueva; la nueva publica una vez', async () => {
    const { c, pendientes, tras } = conPagoPendiente(() => [cuota()]);
    await abrirDetalle(c);
    await abrirPago();
    await act(async () => {
      fireEvent.press(screen.getByTestId('hip-pago-confirmar'));
    });
    await pulsar('hip-pago-cancelar');
    await asentar();
    c.detallePrevision.mockImplementation(async (id: string) => ok(id === ID ? cuota() : ordinaria({ id })));
    await abrirPago(); // sesión nueva
    await act(async () => {
      fireEvent.press(screen.getByTestId('hip-pago-confirmar'));
    });
    const [a, b] = [pendientes[0].pl.intencion_id, pendientes[1].pl.intencion_id];
    expect(b).not.toBe(a);
    // La respuesta tardía de la sesión cancelada llega primero: su realidad es la de A.
    tras(a);
    c.detallePrevision.mockImplementation(async (id: string) => ok(id === ID ? cuotaPagada(a) : ordinaria({ id })));
    await act(async () => pendientes[0].d.resolver(okPago(a)));
    await asentar();
    expect(publicaciones()).toBe(0);
    c.detallePrevision.mockImplementation(async (id: string) => ok(id === ID ? cuotaPagada(b) : ordinaria({ id })));
    await act(async () => pendientes[1].d.resolver(okPago(b)));
    await asentar();
    expect(publicaciones()).toBe(1);
  });

  test('§19.1 punto 5 · `onRecargar` (VERSION_DESFASADA): vuelve al detalle con el aviso de recarga y relee; reabrir es una sesión nueva con intención nueva', async () => {
    const respuestas: unknown[] = [rechazo('VERSION_DESFASADA', 'x')];
    const pagar = jest.fn(async (_f: string, _n: number, pl: Pago) => (respuestas.length ? respuestas.shift() : okPago(pl.intencion_id)));
    const c = clienteC1({ detalles: [cuota()], pagar });
    await abrirDetalle(c);
    await abrirPago();
    await pulsar('hip-pago-confirmar');
    expect(await screen.findByTestId('prevision-detalle')).toBeTruthy();
    expect(screen.getByTestId('detalle-cuota-aviso')).toHaveTextContent('La hipoteca había cambiado y se ha vuelto a cargar. Revisa los datos antes de repetir.');
    const primera = intencionDe(c);
    await abrirPago();
    const i2Antes = c.pagarCuotaHipoteca.mock.calls.length;
    c.detallePrevision.mockImplementation(async (id: string) => ok(id === ID ? cuotaPagada('pendiente') : ordinaria({ id })));
    await pulsar('hip-pago-confirmar');
    const segunda = intencionDe(c, i2Antes);
    expect(segunda).not.toBe(primera);
    expect(publicaciones()).toBe(0); // la relectura no trae el vínculo de la segunda intención
  });

  test('R6 · pulsar «Registrar pago» no escribe nada en ningún caso (abre, falla cerrado o cambia de detalle)', async () => {
    for (const hipotecas of [[hip()], [hip({ financiacion_id: OTRA_FID })], [null]]) {
      const c = clienteC1({ detalles: [cuota()], hipotecas });
      const r = await abrirDetalle(c);
      await pulsar(BOTON);
      expect(escriturasHechas(c)).toBe(0);
      r.unmount();
    }
  });
});

void MOTIVO_CUOTA;
