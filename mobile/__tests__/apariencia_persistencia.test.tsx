// ============================================================
// GAPTO MOBILE 2027
// Fichero: apariencia_persistencia.test.tsx
// Ruta: mobile/__tests__/apariencia_persistencia.test.tsx
// Descripción: AJ-SET-APA-06 (ADENDA_10 Z2): persistencia local de Apariencia. Guardador ordenado y coalescido (gana la
//   última), fallo de escritura visible con «Reintentar», actualizador puro (Strict Mode: una sola escritura por toque),
//   hidratación tardía que no pisa una elección temprana, cambios rápidos, remontaje y reinicio. Deterministas: las
//   escrituras y lecturas se controlan con promesas diferidas, sin esperas por tiempo.
// Versión: 0.1.0 (rama t6-apariencia; sin integrar)
// Versión: 0.2.0 (ADENDA_13 C; AJ-SET-APA-04): sin aplicarFactorTexto (la escala ya no es global).
// ============================================================

import AsyncStorage from '@react-native-async-storage/async-storage';
import { act, fireEvent, render, screen } from '@testing-library/react-native';
import React from 'react';
import { SafeAreaProvider } from 'react-native-safe-area-context';

import { AparienciaOpcionScreen, TEXTO_GUARDADO_FALLIDO } from '../src/screens/AparienciaScreen';
import { Apariencia, APARIENCIA_INICIAL, CLAVE_APARIENCIA, crearGuardador, EstadoGuardado } from '../src/state/apariencia';
import { ProveedorTema, useApariencia } from '../src/theme/tema';

const METRICAS = { frame: { x: 0, y: 0, width: 393, height: 852 }, insets: { top: 59, left: 0, right: 0, bottom: 34 } };

function diferido<T>() {
  let resolver!: (v: T) => void;
  const promesa = new Promise<T>((r) => { resolver = r; });
  return { promesa, resolver };
}
const vaciar = () => act(async () => { await Promise.resolve(); await Promise.resolve(); await Promise.resolve(); });

// El mock de AsyncStorage es un jest.fn compartido: sus llamadas se limpian antes de cada prueba.
beforeEach(() => jest.clearAllMocks());
afterEach(async () => {
  jest.restoreAllMocks();
  await AsyncStorage.clear();
});

let api: ReturnType<typeof useApariencia>;
function Sonda() {
  api = useApariencia();
  return null;
}

describe('guardador: orden, coalescencia y fallo (AJ-06)', () => {
  const A: Apariencia = { ...APARIENCIA_INICIAL, tema: 'OSCURO' };
  const B: Apariencia = { ...APARIENCIA_INICIAL, acento: 'AZUL' };
  const C: Apariencia = { ...APARIENCIA_INICIAL, tamano: 'GRANDE' };

  it('Z2-orden: tres elecciones seguidas con la primera en curso → se escriben A y luego C (gana la última), nunca a la vez', async () => {
    const escritas: Apariencia[] = [];
    let enVuelo = 0;
    let maxEnVuelo = 0;
    const pendientes: Array<(ok: boolean) => void> = [];
    const g = crearGuardador(() => undefined, (a) => {
      escritas.push(a); enVuelo += 1; maxEnVuelo = Math.max(maxEnVuelo, enVuelo);
      return new Promise<boolean>((r) => pendientes.push((ok) => { enVuelo -= 1; r(ok); }));
    });
    g.guardar(A); g.guardar(B); g.guardar(C);
    expect(escritas).toEqual([A]);
    pendientes.shift()!(true);
    await vaciar();
    expect(escritas).toEqual([A, C]);
    pendientes.shift()!(true);
    await vaciar();
    expect(maxEnVuelo).toBe(1);
    expect(g.estado()).toBe('GUARDADO');
  });

  it('Z2-error: un fallo no se da por guardado (ERROR) y «reintentar» escribe la ÚLTIMA elección', async () => {
    const estados: EstadoGuardado[] = [];
    let ok = false;
    const escritas: Apariencia[] = [];
    const g = crearGuardador((e) => estados.push(e), async (a) => { escritas.push(a); return ok; });
    g.guardar(A);
    await vaciar();
    expect(g.estado()).toBe('ERROR');
    ok = true;
    g.reintentar();
    await vaciar();
    expect(escritas).toEqual([A, A]);
    expect(g.estado()).toBe('GUARDADO');
    expect(estados).toEqual(['GUARDANDO', 'ERROR', 'GUARDANDO', 'GUARDADO']);
  });

  it('Z2-error-seguido: falla A pero B, elegida después, se guarda → GUARDADO (lo que ve el usuario está guardado)', async () => {
    const respuestas = [false, true];
    const g = crearGuardador(() => undefined, async () => respuestas.shift()!);
    g.guardar(A);
    await vaciar();
    g.guardar(B);
    await vaciar();
    expect(g.estado()).toBe('GUARDADO');
  });
});

describe('proveedor: hidratación, Strict Mode, fallo visible, remontaje (AJ-06)', () => {
  it('Z2-hidratacion: una lectura tardía NO pisa una elección hecha antes de terminar la carga', async () => {
    const lectura = diferido<string | null>();
    jest.spyOn(AsyncStorage, 'getItem').mockReturnValueOnce(lectura.promesa);
    render(<ProveedorTema><Sonda /></ProveedorTema>);
    act(() => api.cambiar({ acento: 'AZUL' }));
    await act(async () => { lectura.resolver(JSON.stringify({ tema: 'OSCURO', acento: 'TEAL', tamano: 'GRANDE' })); await lectura.promesa; });
    await vaciar();
    expect(api.apariencia.acento).toBe('AZUL');
    expect(api.apariencia.tema).toBe('SISTEMA');
    expect(JSON.parse((await AsyncStorage.getItem(CLAVE_APARIENCIA))!)).toMatchObject({ acento: 'AZUL' });
  });

  it('Z2-hidratacion sin elección: la lectura tardía SÍ se aplica', async () => {
    await AsyncStorage.setItem(CLAVE_APARIENCIA, JSON.stringify({ tema: 'OSCURO', acento: 'TEAL', tamano: 'GRANDE' }));
    render(<ProveedorTema><Sonda /></ProveedorTema>);
    await vaciar();
    expect(api.apariencia).toEqual({ tema: 'OSCURO', acento: 'TEAL', tamano: 'GRANDE' });
  });

  it('Z2-strict: en Strict Mode, un toque = una escritura (el actualizador de estado es puro)', async () => {
    const set = jest.spyOn(AsyncStorage, 'setItem');
    render(<React.StrictMode><ProveedorTema><Sonda /></ProveedorTema></React.StrictMode>);
    await vaciar();
    act(() => api.cambiar({ tema: 'OSCURO' }));
    await vaciar();
    expect(set).toHaveBeenCalledTimes(1);
  });

  it('Z2-rapidos: tres cambios seguidos en el proveedor → estado y almacenamiento acaban en la combinación de los tres', async () => {
    render(<ProveedorTema><Sonda /></ProveedorTema>);
    await vaciar();
    act(() => { api.cambiar({ tema: 'OSCURO' }); api.cambiar({ acento: 'INDIGO' }); api.cambiar({ tamano: 'MUY_GRANDE' }); });
    await vaciar();
    await vaciar();
    const final = { tema: 'OSCURO', acento: 'INDIGO', tamano: 'MUY_GRANDE' };
    expect(api.apariencia).toEqual(final);
    expect(JSON.parse((await AsyncStorage.getItem(CLAVE_APARIENCIA))!)).toEqual(final);
    expect(api.estadoGuardado).toBe('GUARDADO');
  });

  it('Z2-aviso: si la escritura falla, la pantalla lo dice y «Reintentar» lo guarda', async () => {
    const set = jest.spyOn(AsyncStorage, 'setItem').mockRejectedValueOnce(new Error('disco lleno'));
    render(
      <SafeAreaProvider initialMetrics={METRICAS}>
        <ProveedorTema><Sonda /><AparienciaOpcionScreen que="TEMA" onAtras={() => undefined} /></ProveedorTema>
      </SafeAreaProvider>,
    );
    await vaciar();
    expect(screen.queryByTestId('apariencia-aviso-guardado')).toBeNull();
    act(() => api.cambiar({ tema: 'OSCURO' }));
    await vaciar();
    expect(screen.getByText(TEXTO_GUARDADO_FALLIDO)).toBeTruthy();
    fireEvent.press(screen.getByTestId('apariencia-reintentar'));
    await vaciar();
    expect(set).toHaveBeenCalledTimes(2);
    expect(screen.queryByTestId('apariencia-aviso-guardado')).toBeNull();
    expect(JSON.parse((await AsyncStorage.getItem(CLAVE_APARIENCIA))!)).toMatchObject({ tema: 'OSCURO' });
  });

  it('Z2-reinicio: elegir, desmontar y volver a montar (reinicio de la app) → se lee lo elegido', async () => {
    const r1 = render(<ProveedorTema><Sonda /></ProveedorTema>);
    await vaciar();
    act(() => api.cambiar({ acento: 'TEAL', tamano: 'GRANDE' }));
    await vaciar();
    r1.unmount();
    render(<ProveedorTema><Sonda /></ProveedorTema>);
    await vaciar();
    expect(api.apariencia).toEqual({ tema: 'SISTEMA', acento: 'TEAL', tamano: 'GRANDE' });
  });
});
