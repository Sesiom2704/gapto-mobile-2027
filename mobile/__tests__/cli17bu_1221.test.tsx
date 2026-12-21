// ============================================================
// GAPTO MOBILE 2027
// Fichero: cli17bu_1221.test.tsx
// Ruta: mobile/__tests__/cli17bu_1221.test.tsx
// Descripción: CLI-17BU (decisión 17bu, puntos 3 y 5). (3) «Renta mensual» en el Resumen del detalle de contrato: sale con las rentas disponibles y la renta en estado OK
//   (dato que el cliente de rentas ya recibe), no sale sin rentas, sin regla o si la lectura falla; no se pide sin rentas. (5) El aviso al descartar cambios sin guardar de
//   Plantillas, Terceros, Preferencias, Categorías, Contextos y Editar propiedad tiene el formato de Nuevo gasto («¿Descartar <objeto>? Los datos introducidos se perderán.»,
//   «Seguir aquí» / «Salir»), al principio del contenido y con los testID de Ajustes (`descartar-cambios`, `-seguir`, `-descartar`); sin hoja inferior; «Seguir aquí» conserva
//   lo escrito y «Salir» sale.
// Versión: 0.1.0 (F06 1221 CLI-17BU)
// ============================================================

import './tiempos_rn';
import { act, fireEvent, render, screen } from '@testing-library/react-native';
import React, { useState } from 'react';
import { ScrollView, TextInput, View } from 'react-native';
import { SafeAreaProvider } from 'react-native-safe-area-context';

import type { ClienteRentas } from '../src/api/rentas';
import { FormularioContexto } from '../src/components/Contextos';
import { usarAvisoArriba, usarCambiosSinGuardar } from '../src/components/CambiosSinGuardar';
import { resumenRenta } from '../src/domain/contrato_pestanas';
import { ContratoDetalleScreen } from '../src/screens/ContratosScreen';
import { ProveedorTema } from '../src/theme/tema';
import { AHORA, clienteApi, clienteContratos, detalle, METRICAS, nuevoId, ok, reiniciarIds } from './contratos_fixtures';
import { renta } from './m3_rentas_fixtures';

declare const __dirname: string;
// eslint-disable-next-line @typescript-eslint/no-require-imports
const fs: { readFileSync(p: string, e: string): string } = require('fs');
// eslint-disable-next-line @typescript-eslint/no-require-imports
const path: { join(...p: string[]): string; resolve(...p: string[]): string } = require('path');

jest.mock('expo-font', () => ({ ...jest.requireActual('expo-font'), isLoaded: () => true }));

const asentar = async () => { for (let i = 0; i < 12; i++) await act(async () => undefined); };
const pulsar = async (id: string) => { fireEvent.press(screen.getByTestId(id)); await asentar(); };
const envolver = (hijo: React.ReactNode) => (
  <SafeAreaProvider initialMetrics={METRICAS}><ProveedorTema forzar="light">{hijo}</ProveedorTema></SafeAreaProvider>
);
beforeEach(() => reiniciarIds());

// ------------------------------------------------------------------ (3) Renta mensual en el Resumen
function rentasFalsas(o: Partial<Record<keyof ClienteRentas, jest.Mock>> = {}, sonda = true) {
  return {
    sonda: jest.fn(async () => sonda),
    renta: jest.fn(async () => ok(renta())),
    tareas: jest.fn(async () => ok({ dia_funcional: '2026-11-18', tareas: [] })),
    ...o,
  } as unknown as ClienteRentas & Record<keyof ClienteRentas, jest.Mock>;
}
async function montarContrato(rentas: ClienteRentas | undefined) {
  const contratos = clienteContratos({ contrato: jest.fn(async () => ok({ contrato: detalle() })) });
  render(envolver(<ContratoDetalleScreen contratos={contratos} contratoId="c1" nuevoId={nuevoId} ahora={AHORA} onAtras={jest.fn()} onCambios={jest.fn()}
    rentas={rentas} onRentas={rentas ? jest.fn() : undefined} />));
  await asentar();
}

describe('17bu-3 · «Renta mensual» en el Resumen del contrato', () => {
  test('dominio: solo con la renta en OK y con regla; si no, nada', () => {
    expect(resumenRenta(renta())).toBe('561,00 €');
    expect(resumenRenta(renta([], { regla: null }))).toBeNull();
    expect(resumenRenta(renta([], { estado_renta: 'SIN_RENTA' }))).toBeNull();
    expect(resumenRenta(renta([], { estado_renta: 'INCONSISTENTE' }))).toBeNull();
    expect(resumenRenta(null)).toBeNull();
  });

  test('con rentas disponibles el Resumen muestra «Renta mensual» con el importe de la regla', async () => {
    const rentas = rentasFalsas();
    await montarContrato(rentas);
    expect(screen.getByTestId('contrato-resumen-renta')).toBeTruthy();
    expect(screen.getByText('Renta mensual')).toBeTruthy();
    expect(screen.getByText('561,00 €')).toBeTruthy();
    expect(rentas.renta).toHaveBeenCalledWith('c1');
  });

  test('sin rentas disponibles (sonda apagada) no sale ni se pide', async () => {
    const rentas = rentasFalsas({}, false);
    await montarContrato(rentas);
    expect(screen.queryByTestId('contrato-resumen-renta')).toBeNull();
    expect(rentas.renta).not.toHaveBeenCalled();
  });

  test('sin cliente de rentas no sale', async () => {
    await montarContrato(undefined);
    expect(screen.queryByTestId('contrato-resumen-renta')).toBeNull();
  });

  test('renta no determinada o lectura fallida: no se inventa el importe', async () => {
    await montarContrato(rentasFalsas({ renta: jest.fn(async () => ok(renta([], { estado_renta: 'SIN_RENTA', regla: null }))) }));
    expect(screen.queryByTestId('contrato-resumen-renta')).toBeNull();
    await act(async () => undefined);
  });

  test('lectura que lanza: el Resumen sigue sin la fila', async () => {
    await montarContrato(rentasFalsas({ renta: jest.fn(async () => { throw new Error('red'); }) }));
    expect(screen.queryByTestId('contrato-resumen-renta')).toBeNull();
    expect(screen.getByTestId('contrato-resumen-personas')).toBeTruthy();
  });

  test('«Renta mensual» solo está en el Resumen: las otras pestañas no la duplican con ese testID', async () => {
    await montarContrato(rentasFalsas());
    await pulsar('contrato-pestana-PERSONAS');
    expect(screen.queryByTestId('contrato-resumen-renta')).toBeNull();
  });
});

// ------------------------------------------------------------------ (5) aviso de descarte unificado
function FormDePrueba(p: { onSalir: () => void }) {
  const [nombre, setNombre] = useState('Mercadona');
  const salida = usarCambiosSinGuardar(true, { nombre }, undefined, 'este contexto', 'CLASICOS');
  const ref = usarAvisoArriba(salida.preguntando);
  return (
    <View style={{ flex: 1 }}>
      {salida.hojaDescartar}
      <ScrollView ref={ref}>
        {salida.panelEnLinea}
        <TextInput testID="f-nombre" value={nombre} onChangeText={setNombre} />
        <View testID="f-cancelar" accessibilityRole="button" onTouchEnd={() => undefined} />
      </ScrollView>
      <View testID="f-salir" onStartShouldSetResponder={() => true} onResponderRelease={() => salida.salir(p.onSalir)} />
    </View>
  );
}

describe('17bu-5 · `usarCambiosSinGuardar` con enLinea «CLASICOS»', () => {
  test('con cambios: aviso de Nuevo gasto en línea con los testID de Ajustes y sin hoja inferior', async () => {
    const onSalir = jest.fn();
    render(envolver(<FormDePrueba onSalir={onSalir} />));
    await act(async () => fireEvent.changeText(screen.getByTestId('f-nombre'), 'Otro'));
    await act(async () => fireEvent(screen.getByTestId('f-salir'), 'responderRelease'));
    expect(screen.getByTestId('descartar-cambios')).toBeTruthy();
    expect(screen.getByText('¿Descartar este contexto? Los datos introducidos se perderán.')).toBeTruthy();
    expect(screen.getByText('Seguir aquí')).toBeTruthy();
    expect(screen.getByText('Salir')).toBeTruthy();
    expect(screen.queryByText('Seguir editando')).toBeNull();
    expect(screen.queryByTestId('descartar-cambios-cerrar')).toBeNull();
    expect(screen.queryByTestId('confirmar-salida')).toBeNull();
    expect(onSalir).not.toHaveBeenCalled();
    await pulsar('descartar-cambios-seguir');
    expect(screen.queryByTestId('descartar-cambios')).toBeNull();
    expect(screen.getByTestId('f-nombre').props.value).toBe('Otro');
    await act(async () => fireEvent(screen.getByTestId('f-salir'), 'responderRelease'));
    await pulsar('descartar-cambios-descartar');
    expect(onSalir).toHaveBeenCalledTimes(1);
  });

  test('sin cambios sale sin preguntar', async () => {
    const onSalir = jest.fn();
    render(envolver(<FormDePrueba onSalir={onSalir} />));
    await act(async () => fireEvent(screen.getByTestId('f-salir'), 'responderRelease'));
    expect(onSalir).toHaveBeenCalledTimes(1);
    expect(screen.queryByTestId('descartar-cambios')).toBeNull();
  });
});

describe('17bu-5 · Contextos (formulario real)', () => {
  test('«Cancelar» con cambios: aviso de Nuevo gasto en línea; «Seguir aquí» conserva; «Salir» sale', async () => {
    const onCancelar = jest.fn();
    render(envolver(<FormularioContexto cliente={clienteApi()} nuevoId={nuevoId} existente={null} tituloBoton="Guardar" onHecho={jest.fn()} onCancelar={onCancelar} />));
    await act(async () => fireEvent.changeText(screen.getByTestId('ctx-nombre'), 'Finde'));
    await pulsar('ctx-cancelar');
    expect(screen.getByTestId('descartar-cambios')).toBeTruthy();
    expect(screen.getByText('¿Descartar este contexto? Los datos introducidos se perderán.')).toBeTruthy();
    expect(screen.queryByText('Seguir editando')).toBeNull();
    expect(onCancelar).not.toHaveBeenCalled();
    await pulsar('descartar-cambios-seguir');
    expect(screen.getByTestId('ctx-nombre').props.value).toBe('Finde');
    await pulsar('ctx-cancelar');
    await pulsar('descartar-cambios-descartar');
    expect(onCancelar).toHaveBeenCalledTimes(1);
  });
});

describe('17bu-5 · las seis pantallas usan el aviso en línea (guarda estática)', () => {
  const raiz = path.resolve(__dirname, '..', 'src');
  const leer = (r: string) => fs.readFileSync(path.join(raiz, r), 'utf8');
  const CASOS: [string, string][] = [
    ['screens/PlantillasAjustesScreen.tsx', 'esta plantilla'],
    ['screens/TercerosAjustesScreen.tsx', 'este tercero'],
    ['screens/PreferenciasAjustesScreen.tsx', 'esta preferencia'],
    ['screens/NuevaCategoriaScreen.tsx', 'esta categoría'],
    ['components/Contextos.tsx', 'este contexto'],
    ['screens/PropiedadEditarScreen.tsx', 'los cambios de esta propiedad'],
  ];
  test.each(CASOS)('%s: objeto «%s», enLinea CLASICOS, panel al principio y sin hoja inferior', (rel, objeto) => {
    const t = leer(rel);
    expect(t).toContain(`'${objeto}', 'CLASICOS'`);
    expect(t).toContain('{salida.panelEnLinea}');
    expect(t).toContain('usarAvisoArriba(salida.preguntando)');
    expect(t).not.toContain('{salida.hojaDescartar}');
  });
});
