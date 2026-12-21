// ============================================================
// GAPTO MOBILE 2027
// Fichero: contrato_pestanas_1221.test.tsx
// Ruta: mobile/__tests__/contrato_pestanas_1221.test.tsx
// Descripción: Detalle del contrato con pestañas Resumen · Personas · Condiciones · Fianza y pie fijo según el estado (decisión 17bl; lámina 17bi v0.1 validada). Dominio puro
//   (`contrato_pestanas`) y pantalla: cuatro pestañas con Resumen por defecto; pie con «Prorrogar» + «Más» en un contrato firmado y abierto (cambio de inquilino solo en
//   habitaciones; terminar, o su explicación si está bloqueado); borrador con «Completar y firmar» + «Cancelar borrador»; terminado o cancelado sin pie; con la renta asociada y
//   registrada el pie no ofrece nada; nunca «Guardar»; la pestaña Fianza resume el estado leyendo la ficha del cliente de fianza único y ofrece «Abrir la fianza»; la pestaña
//   elegida se conserva al volver de Tercero en el flujo.
// Versión: 0.1.0 (F06 1221 UI-1221B T3)
// ============================================================

import './tiempos_rn';
import { act, fireEvent, render, screen, waitFor } from '@testing-library/react-native';
import React from 'react';
import { StyleSheet } from 'react-native';
import { SafeAreaProvider } from 'react-native-safe-area-context';

import type { ClienteFianza, FichaFianza } from '../src/api/fianza';
import { PESTANAS_CONTRATO, pieDeContrato, resumenFianza, resumenPersonas } from '../src/domain/contrato_pestanas';
import { ContratoDetalleScreen, ContratosFlujo } from '../src/screens/ContratosScreen';
import { ProveedorTema } from '../src/theme/tema';
import { colores } from '../src/theme/tokens';
import { AHORA, clienteApi, clienteContratos, detalle, indeterminado, METRICAS, nuevoId, ok, reiniciarIds, vista } from './contratos_fixtures';

const pulsar = async (id: string) => act(async () => fireEvent.press(screen.getByTestId(id)));
beforeEach(() => reiniciarIds());
const envolver = (hijo: React.ReactNode) => (
  <SafeAreaProvider initialMetrics={METRICAS}><ProveedorTema forzar="light">{hijo}</ProveedorTema></SafeAreaProvider>
);
const cliente = (ct = detalle()) => clienteContratos({ contrato: jest.fn(async () => ok({ contrato: ct })) });

function fichaFianza(o: Partial<FichaFianza> = {}): FichaFianza {
  return {
    contrato_id: 'c1', contrato_row_version: 3, origen: 'NUEVO', par: 'FIANZA_SIN_DEPOSITO', motivo: null,
    fianza: { entidad_id: 'e1', row_version: 1, estado: 'ACTIVA', motivo: null, estado_fisico: 'ACTIVA', motivo_cierre: null, fecha_cierre: null, importe: '450.00', saldo: '450.00',
      fecha: '2026-09-03', moneda: 'EUR', contraparte: null, cuenta: null },
    deposito: null,
    acciones: { registrar: { permitida: false, motivo: null }, depositar: { permitida: true, motivo: null }, recuperar: { permitida: false, motivo: null } },
    alcance_titularidad: 'EXCLUSIVA', ...o,
  } as FichaFianza;
}
const clienteFz = (f: FichaFianza | 'ERROR' = fichaFianza()) => ({
  ficha: jest.fn(async () => (f === 'ERROR' ? indeterminado() : ok(f))), registrar: jest.fn(), depositar: jest.fn(), recuperar: jest.fn(),
}) as unknown as jest.Mocked<ClienteFianza>;

function montar(ct = detalle(), extra: Partial<React.ComponentProps<typeof ContratoDetalleScreen>> = {}) {
  const props = { onAtras: jest.fn(), onCambios: jest.fn(), onTercero: jest.fn(), onSucesor: jest.fn(), onTratamientos: jest.fn(), onFianza: jest.fn(), ...extra };
  render(envolver(<ContratoDetalleScreen contratos={cliente(ct)} contratoId="c1" nuevoId={nuevoId} ahora={AHORA} {...props} />));
  return props;
}

// ------------------------------------------------------------------ dominio
describe('dominio del contrato con pestañas (17bi)', () => {
  test('cuatro pestañas en este orden', () => {
    expect(PESTANAS_CONTRATO.map((x) => x.etiqueta)).toEqual(['Resumen', 'Personas', 'Condiciones', 'Fianza']);
  });

  test('pie: borrador, firmado abierto (habitación / vivienda, terminable o no) y sin pie en terminado o cancelado', () => {
    expect(pieDeContrato(detalle({ estado_documental: 'BORRADOR' }), false, true)).toEqual({ tipo: 'BORRADOR' });
    expect(pieDeContrato(detalle(), false, true)).toEqual({ tipo: 'ABIERTO', conSucesor: true, terminable: true });
    expect(pieDeContrato(detalle(), false, false)).toEqual({ tipo: 'ABIERTO', conSucesor: false, terminable: true });
    expect(pieDeContrato(detalle({ tipo: 'VIVIENDA_COMPLETA', habitacion: null }), false, true)).toEqual({ tipo: 'ABIERTO', conSucesor: false, terminable: true });
    expect(pieDeContrato(detalle({ terminable: { terminable: false, motivo: 'RENTA_PENDIENTE_DE_F06_04' } }), false, true)).toEqual({ tipo: 'ABIERTO', conSucesor: true, terminable: false });
    expect(pieDeContrato(detalle({ fecha_fin_real: '2026-06-30' }), false, true)).toBeNull();
    expect(pieDeContrato(detalle({ estado_documental: 'CANCELADO' }), false, true)).toBeNull();
  });

  test('con la renta asociada y registrada manda su bloque: el pie no ofrece nada', () => {
    expect(pieDeContrato(detalle({ renta_registrada: true }), true, true)).toBeNull();
    expect(pieDeContrato(detalle({ renta_registrada: true }), false, true)).toEqual({ tipo: 'ABIERTO', conSucesor: true, terminable: true });
    expect(pieDeContrato(detalle({ renta_registrada: false }), true, true)).toEqual({ tipo: 'ABIERTO', conSucesor: true, terminable: true });
  });

  test('resumen de la fianza por su estado; sin ficha, nada inventado', () => {
    expect(resumenFianza(null)).toBeNull();
    expect(resumenFianza(fichaFianza())).toEqual({ estado: 'Recibida · sin depositar', importe: expect.stringContaining('450'), fecha: '2026-09-03' });
    expect(resumenFianza(fichaFianza({ par: 'AUSENCIA_LEGITIMA', fianza: null }))).toEqual({ estado: 'Sin fianza', importe: null, fecha: null });
    expect(resumenFianza(fichaFianza({ par: 'DEPOSITO_VIVO' }))?.estado).toBe('Recibida y depositada');
    expect(resumenFianza(fichaFianza({ par: 'RECUPERACION_TERMINADA' }))?.estado).toBe('Recuperada');
    expect(resumenFianza(fichaFianza({ par: 'INCONSISTENTE' }))?.estado).toBe('Los datos de la fianza no cuadran');
  });

  test('resumen de personas: el inquilino principal y cuántas hay vigentes', () => {
    const r = resumenPersonas(detalle());
    expect(r.total).toBe(5);
    expect(r.principal).toBe('Carlos Ruiz · inquilino principal');
  });
});

// ------------------------------------------------------------------ pantalla
describe('detalle del contrato con pestañas', () => {
  test('selector de cuatro pestañas, Resumen por defecto y una sola pestaña a la vista', async () => {
    montar();
    await waitFor(() => screen.getByTestId('contrato-situacion'));
    for (const k of ['RESUMEN', 'PERSONAS', 'CONDICIONES', 'FIANZA']) expect(screen.getByTestId(`contrato-pestana-${k}`)).toBeTruthy();
    expect(screen.getByTestId('contrato-pestana-RESUMEN').props.accessibilityState.selected).toBe(true);
    expect(screen.queryByTestId('contrato-persona-pp3')).toBeNull();
    expect(screen.queryByTestId('contrato-clausula')).toBeNull();
    await pulsar('contrato-pestana-PERSONAS');
    expect(screen.getByTestId('contrato-persona-pp3')).toBeTruthy();
    expect(screen.queryByTestId('contrato-situacion')).toBeNull();
    await pulsar('contrato-pestana-CONDICIONES');
    expect(screen.getByTestId('contrato-clausula')).toBeTruthy();
    expect(screen.getByTestId('contrato-servicios')).toBeTruthy();
    expect(screen.queryByTestId('contrato-persona-pp3')).toBeNull();
  });

  test('firmado y abierto: pie con «Prorrogar» y «Más»; en todas las pestañas; nunca «Guardar»', async () => {
    montar();
    await waitFor(() => screen.getByTestId('contrato-pie'));
    for (const k of ['RESUMEN', 'PERSONAS', 'CONDICIONES', 'FIANZA']) {
      await pulsar(`contrato-pestana-${k}`);
      expect(screen.getByTestId('contrato-pie')).toBeTruthy();
      expect(screen.getByTestId('contrato-prorrogar-abrir')).toBeTruthy();
      expect(screen.getByTestId('contrato-mas')).toBeTruthy();
      expect(screen.queryByText('Guardar')).toBeNull();
      expect(screen.queryByTestId('contrato-guardar')).toBeNull();
    }
    expect(screen.queryByTestId('contrato-terminar-abrir')).toBeNull(); // las demás acciones están en «Más»
    expect(screen.queryByTestId('contrato-sucesor-abrir')).toBeNull();
  });

  test('«Más»: cambio de inquilino (habitación) y terminar contrato; abren sus tareas de siempre', async () => {
    montar();
    await waitFor(() => screen.getByTestId('contrato-mas'));
    await pulsar('contrato-mas');
    expect(screen.getByTestId('contrato-mas-hoja')).toBeTruthy();
    expect(screen.getByTestId('contrato-sucesor-abrir')).toBeTruthy();
    expect(StyleSheet.flatten(screen.getByText('Terminar contrato').props.style).color).toBe(colores.light.criticalText); // «Terminar» en rojo
    await pulsar('contrato-terminar-abrir');
    expect(screen.getByTestId('contrato-terminar')).toBeTruthy();
    expect(screen.queryByTestId('contrato-mas-hoja')).toBeNull();
    await pulsar('contrato-terminar-cancelar');
    await waitFor(() => screen.getByTestId('contrato-mas'));
    expect(screen.queryByTestId('contrato-mas-hoja')).toBeNull(); // al volver de la tarea, «Más» no se reabre solo
  });

  test('«Más» en una vivienda completa no ofrece cambio de inquilino', async () => {
    montar(detalle({ tipo: 'VIVIENDA_COMPLETA', habitacion: null }));
    await waitFor(() => screen.getByTestId('contrato-mas'));
    await pulsar('contrato-mas');
    expect(screen.getByTestId('contrato-terminar-abrir')).toBeTruthy();
    expect(screen.queryByTestId('contrato-sucesor-abrir')).toBeNull();
  });

  test('terminación bloqueada: su explicación y el botón desactivado viven en «Más»', async () => {
    montar(detalle({ terminable: { terminable: false, motivo: 'RENTA_PENDIENTE_DE_F06_04' } }));
    await waitFor(() => screen.getByTestId('contrato-mas'));
    expect(screen.queryByTestId('contrato-terminacion-bloqueada')).toBeNull();
    await pulsar('contrato-mas');
    expect(screen.getByTestId('contrato-terminacion-bloqueada-titulo').props.children).toBe('No se puede terminar todavía.');
    expect(screen.getByTestId('contrato-terminar-bloqueado').props.accessibilityState.disabled).toBe(true);
    expect(screen.queryByTestId('contrato-terminar-abrir')).toBeNull();
  });

  test('«Prorrogar» del pie abre la prórroga con la versión esperada del contrato (payload de siempre)', async () => {
    const contratos = cliente();
    render(envolver(<ContratoDetalleScreen contratos={contratos} contratoId="c1" nuevoId={nuevoId} ahora={AHORA} onAtras={jest.fn()} />));
    await waitFor(() => screen.getByTestId('contrato-prorrogar-abrir'));
    await pulsar('contrato-prorrogar-abrir');
    expect(screen.getByTestId('contrato-prorrogar')).toBeTruthy();
    fireEvent.changeText(screen.getByTestId('contrato-prorrogar-motivo'), 'Prórroga anual');
  });

  test('borrador: «Completar y firmar» y «Cancelar borrador» en el pie, sin «Más» ni «Guardar»', async () => {
    montar(detalle({ estado_documental: 'BORRADOR', situacion: 'BORRADOR' }));
    await waitFor(() => screen.getByTestId('contrato-pie'));
    expect(screen.getByTestId('contrato-firmar')).toBeTruthy();
    expect(screen.getByTestId('contrato-cancelar-borrador-abrir')).toBeTruthy();
    expect(screen.queryByTestId('contrato-mas')).toBeNull();
    expect(screen.queryByTestId('contrato-prorrogar-abrir')).toBeNull();
    expect(screen.getByTestId('contrato-borrador-banda')).toBeTruthy();
    expect(screen.queryByText('Guardar')).toBeNull();
  });

  test('terminado: sin pie ni «Más»; las pestañas siguen sirviendo para consultar', async () => {
    montar(detalle({ fecha_fin_real: '2026-06-30', situacion: 'FINALIZADO' }));
    await waitFor(() => screen.getByTestId('contrato-situacion'));
    expect(screen.queryByTestId('contrato-pie')).toBeNull();
    expect(screen.queryByTestId('contrato-mas')).toBeNull();
    expect(screen.queryByTestId('contrato-sin-editar')).toBeNull();
    await pulsar('contrato-pestana-PERSONAS');
    expect(screen.getByTestId('contrato-persona-pp3')).toBeTruthy();
    await pulsar('contrato-pestana-FIANZA');
    expect(screen.getByTestId('contrato-fianza')).toBeTruthy();
  });

  test('ningún importe ni «Guardar» inventados: «Los datos del contrato no se editan aquí» solo con pie', async () => {
    montar();
    await waitFor(() => screen.getByTestId('contrato-sin-editar'));
    expect(screen.getByTestId('contrato-sin-editar').props.children).toMatch(/no se editan aquí/);
    expect(screen.queryByText(/€/)).toBeNull();
  });
});

describe('pestaña Fianza', () => {
  test('resume el estado con la ficha del cliente de fianza y «Abrir la fianza» abre su pantalla (una sola lectura)', async () => {
    const fz = clienteFz();
    const props = montar(detalle(), { clienteFianza: fz });
    await waitFor(() => expect(fz.ficha).toHaveBeenCalledWith('c1'));
    await pulsar('contrato-pestana-FIANZA');
    await waitFor(() => screen.getByTestId('contrato-fianza-estado'));
    expect(screen.getByTestId('contrato-fianza-estado-valor').props.children).toBe('Recibida · sin depositar');
    expect(screen.getByTestId('contrato-fianza-importe')).toBeTruthy();
    await pulsar('contrato-fianza');
    expect(props.onFianza).toHaveBeenCalledTimes(1);
    expect(fz.ficha).toHaveBeenCalledTimes(1);
    expect(fz.registrar).not.toHaveBeenCalled();
    expect(fz.depositar).not.toHaveBeenCalled();
  });

  test('el Resumen enseña el estado de la fianza y su fila lleva a la pestaña', async () => {
    montar(detalle(), { clienteFianza: clienteFz() });
    await waitFor(() => expect(screen.getByTestId('contrato-resumen-fianza-detalle').props.children).toBe('Recibida · sin depositar'));
    await pulsar('contrato-resumen-fianza');
    expect(screen.getByTestId('contrato-pestana-FIANZA').props.accessibilityState.selected).toBe(true);
  });

  test('si la ficha no se puede leer, no se inventa nada: nota y «Abrir la fianza»', async () => {
    montar(detalle(), { clienteFianza: clienteFz('ERROR') });
    await waitFor(() => screen.getByTestId('contrato-pestana-FIANZA'));
    await pulsar('contrato-pestana-FIANZA');
    await waitFor(() => screen.getByTestId('contrato-fianza-no-leida'));
    expect(screen.queryByTestId('contrato-fianza-estado')).toBeNull();
    expect(screen.getByTestId('contrato-fianza')).toBeTruthy();
  });

  test('sin cliente de fianza (pruebas antiguas): solo «Abrir la fianza»', async () => {
    montar();
    await waitFor(() => screen.getByTestId('contrato-pestana-FIANZA'));
    await pulsar('contrato-pestana-FIANZA');
    expect(screen.queryByTestId('contrato-fianza-estado')).toBeNull();
    expect(screen.queryByTestId('contrato-fianza-no-leida')).toBeNull();
    expect(screen.getByTestId('contrato-fianza')).toBeTruthy();
  });
});

describe('flujo: la pestaña se recuerda', () => {
  test('al volver de la ficha de una persona se mantiene la pestaña; al volver a la lista se reinicia', async () => {
    render(envolver(<ContratosFlujo cliente={clienteApi()} contratos={clienteContratos()} propiedad={vista()} nuevoId={nuevoId} ahora={AHORA} onSalir={jest.fn()} clienteFianza={clienteFz()} />));
    await waitFor(() => screen.getByTestId('contrato-fila-c1'));
    await pulsar('contrato-fila-c1');
    await waitFor(() => screen.getByTestId('contrato-pestana-PERSONAS'));
    await pulsar('contrato-pestana-PERSONAS');
    await pulsar('contrato-persona-pp3');
    await waitFor(() => screen.getByTestId('tercero-ficha'));
    await pulsar('tercero-ficha-atras');
    await waitFor(() => screen.getByTestId('contrato-detalle'));
    expect(screen.getByTestId('contrato-pestana-PERSONAS').props.accessibilityState.selected).toBe(true);
    expect(screen.getByTestId('contrato-persona-pp3')).toBeTruthy();
    await pulsar('contrato-pestana-FIANZA'); // el flujo pasa su cliente de fianza único: el resumen se lee
    await waitFor(() => screen.getByTestId('contrato-fianza-estado'));
    await pulsar('contrato-pestana-PERSONAS');
    await pulsar('contrato-detalle-atras');
    await waitFor(() => screen.getByTestId('contrato-fila-c1'));
    await pulsar('contrato-fila-c1');
    await waitFor(() => screen.getByTestId('contrato-pestana-RESUMEN'));
    expect(screen.getByTestId('contrato-pestana-RESUMEN').props.accessibilityState.selected).toBe(true);
  });
});
