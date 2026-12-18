// ============================================================
// GAPTO MOBILE 2027
// Fichero: m3_rentas_noche.test.tsx
// Ruta: mobile/__tests__/m3_rentas_noche.test.tsx
// Descripción: F06-04a M3 noche 07→08 (D-M3-08, DES-M3-02/03). Pantallas: (1) gesto de las filas de renta en INICIO con la misma precedencia que Pendientes (hook común): «Cobrado» solo con el flag, sin «No hubo», fila 4 → abre B3b por `onRenta` sin POST, fila 7 → cola COBRO_RENTA; sin flag, la fila no cambia. (2) A11/A11b en el registro de INGRESOS: categoría raíz de alquileres y nieta (por código) → «Registrar ingreso» atenuado, «Falta: el contrato», «Crear el contrato» y «Completar la renta · PRADO» (solo navegan, ninguna escritura); otra categoría de ingresos, nada; con el flag apagado, el formulario es idéntico al de sin rentas. (3) A2 «Vivienda / Tu parte» y su ausencia con null. (4) B3 en Día a día: «Parte de Simón» con L-ACT y «Le debes a Simón ›» → «Pendiente con». (5) DES-M3-02: la píldora P11 (sin «Cerrar») solo en COBRO_RENTA, con el mes en el texto; PAGO_CUOTA sigue en la caja con «Cerrar».
// Versión: 0.1.0 (F06-04a M3 noche 07→08 (mandato f65023a8…, contrato v0.4.1 a82d4fd7…, decisión 07l))
// Versión: 0.1.2 (INTEG 1217i [F06-16]): PAGO_CUOTA nace tras LR-KS positiva (KO-SWIPE): `colaCon` aporta `releerLista`, el gesto lleva `origenLista` y se asienta antes de forzar el vencimiento; el oráculo no cambia.
// Versión: 0.1.1 (F06 0912D · integ-tren-b, mandato 190381b7…; adaptación declarada, regla de T1-F06): «PAGO_CUOTA confirmado» deja de exigir la caja con «Cerrar» de antes de N3 D4 y exige el CONFIRMADA común de D4 (píldora pulsable «<texto>. Cerrar aviso» que cierra); el discriminante de DES-M3-02 (P11 solo en COBRO_RENTA) se conserva.
// ============================================================

import './tiempos_rn';
import AsyncStorage from '@react-native-async-storage/async-storage';
import { act, fireEvent, render, screen } from '@testing-library/react-native';
import React from 'react';
import { SafeAreaProvider } from 'react-native-safe-area-context';

import type { ClienteApi, DetalleActividad, FilaActividad, FilaPrevision } from '../src/api/cliente';
import type { ClienteContratos } from '../src/api/contratos';
import type { ClienteRentas } from '../src/api/rentas';
import { AvisosCola } from '../src/components/ColaAccionRapida';
import type { CategoriaNodo } from '../src/domain/categoria';
import { textosCobroRenta, textosPagoCuota } from '../src/domain/textosCola';
import { ActividadScreen } from '../src/screens/ActividadScreen';
import { HomeScreen } from '../src/screens/HomeScreen';
import { RegistroGastoScreen } from '../src/screens/RegistroGastoScreen';
import { RentasFlujo } from '../src/screens/RentasScreens';
import { ColaAccionRapida, PLAZO_DESHACER_MS, type AlmacenCola, type Temporizadores } from '../src/state/colaAccionRapida';
import { asociarRentas } from '../src/state/rentasApp';
import { ProveedorTema } from '../src/theme/tema';

import { clienteCategoriasStub, nodo } from './fixtures_categorias';
import { admision, CONTRATO, CUENTA, HOY, prevision, PREV, renta } from './m3_rentas_fixtures';

jest.mock('expo-font', () => ({ ...jest.requireActual('expo-font'), isLoaded: () => true }));
jest.mock('expo-haptics', () => ({ impactAsync: jest.fn(() => Promise.resolve()), ImpactFeedbackStyle: { Light: 'light', Medium: 'medium', Heavy: 'heavy' } }));

const AHORA = () => new Date(2026, 11, 7, 10, 0, 0);
let n = 0;
const nuevoId = () => `00000000-0000-4000-8000-${String(++n).padStart(12, '0')}`;
const ok = (datos: unknown) => ({ tipo: 'OK', datos }) as any;
const INDET = { tipo: 'INDETERMINADO', mensaje: '' } as any;
const asentar = async () => {
  for (let i = 0; i < 12; i++) await act(async () => undefined);
};
const accion = (testID: string, nombre: string) => fireEvent(screen.getByTestId(testID), 'accessibilityAction', { nativeEvent: { actionName: nombre } });
const Marco = ({ children }: { children: React.ReactNode }) => (
  <SafeAreaProvider initialMetrics={{ frame: { x: 0, y: 0, width: 393, height: 852 }, insets: { top: 0, left: 0, right: 0, bottom: 0 } }}>
    <ProveedorTema>{children}</ProveedorTema>
  </SafeAreaProvider>
);

function rentasFalsas(o: Partial<Record<keyof ClienteRentas, jest.Mock>> = {}, sonda = true) {
  return {
    sonda: jest.fn(async () => sonda), renta: jest.fn(async () => ok(renta())), admisionCobro: jest.fn(async () => ok(admision())),
    tareas: jest.fn(async () => ok({ dia_funcional: HOY, tareas: [] })), repartoCuenta: jest.fn(async () => INDET), altaRenta: jest.fn(async () => INDET),
    cobrar: jest.fn(async () => INDET), perdonar: jest.fn(async () => INDET), prorrogar: jest.fn(async () => INDET), terminar: jest.fn(async () => INDET), ...o,
  } as unknown as ClienteRentas & Record<keyof ClienteRentas, jest.Mock>;
}
const contratosFalsos = () => ({ contrato: jest.fn(async () => ok({ contrato: { nombre: 'ALLE', fecha_fin_real: null, fecha_fin_prevista: '2027-06-30', fecha_inicio: '2026-07-01' } })) }) as unknown as ClienteContratos;

function filaRenta(o: Partial<FilaPrevision> = {}): FilaPrevision {
  return {
    id: PREV, row_version: 3, estado: 'ABIERTA', tipo: 'INGRESO', naturaleza: null, concepto: 'ocurrencia de regla', tercero: null, categoria: null,
    fecha_desde: '2026-11-01', fecha_hasta: '2026-11-01', moneda: 'EUR', importe_esperado: '561.00', cubierto: '0.00', queda: '561.00', desviacion: null,
    con_realidad: false, pagos: 0, vencida: true, cuenta_salida: null, cuenta_entrada: null, origen: 'REGLA', presupuestable: true,
    codigo: 'PREVISION_DE_RENTA', contrato_id: CONTRATO, ...o,
  };
}

beforeEach(async () => {
  n = 0;
  await AsyncStorage.clear();
});

// ---------------------------------------------------------------- (1) Inicio
describe('gesto de las filas de renta en Inicio (misma precedencia que Pendientes)', () => {
  function clienteInicio(filas: FilaPrevision[]) {
    return {
      ...clienteCategoriasStub(),
      yo: jest.fn(async () => ok({ nombre: 'Moisés' })),
      gastoMes: jest.fn(async () => INDET),
      inicioPrevisiones: jest.fn(async () => ok({ hoy: HOY, requiere_atencion: { n: filas.length, primeras: filas }, proximos: [] })),
      cuentasPago: jest.fn(async () => ok({ cuentas: [] })),
      cuentasElegibles: jest.fn(async (op: string) => ok({ operacion: op, cuentas: [] })),
      registrarIngresoCobrado: jest.fn(async () => INDET),
      omitirPrevision: jest.fn(async () => INDET),
    } as unknown as ClienteApi;
  }
  const montar = async (c: ClienteApi, onRenta: jest.Mock | undefined) => {
    render(<Marco><HomeScreen cliente={c} ahora={AHORA} refresco={0} onRegistrar={jest.fn()} nuevoId={nuevoId} onPendientes={jest.fn()} onPrevision={jest.fn()} onRenta={onRenta} /></Marco>);
    await asentar();
  };

  test('con el flag: solo «Cobrado», título de la renta y, en la fila 4 (no vencida), abre B3b por onRenta sin POST', async () => {
    const c = clienteInicio([filaRenta()]);
    const rentas = rentasFalsas({ admisionCobro: jest.fn(async () => ok(admision({ fecha_esperada: '2027-01-01', admisible: false, motivo: 'NO_VENCIDA' }))) });
    asociarRentas(c, { rentas, contratos: contratosFalsos() });
    const onRenta = jest.fn();
    await montar(c, onRenta);
    expect(screen.getByTestId(`atencion-${PREV}`).props.accessibilityActions).toEqual([{ name: 'activate' }, { name: 'izquierda', label: 'Cobrado' }]);
    expect(screen.getByText('Renta ALLE · noviembre')).toBeTruthy();
    accion(`atencion-${PREV}`, 'izquierda');
    await asentar();
    expect(onRenta).toHaveBeenCalledWith(CONTRATO, expect.objectContaining({ t: 'COBRO', previsionId: PREV, decision: expect.objectContaining({ fila: 4 }) }));
    expect(rentas.cobrar).not.toHaveBeenCalled();
    expect(c.registrarIngresoCobrado).not.toHaveBeenCalled();
    expect(c.omitirPrevision).not.toHaveBeenCalled();
  });

  test('con el flag: fila 7 → la cola COBRO_RENTA; cero POST en el plazo y el payload congelado al vencer', async () => {
    jest.useFakeTimers();
    try {
      const c = clienteInicio([filaRenta()]);
      const rentas = rentasFalsas({ cobrar: jest.fn(async (pl: any) => ok({ hecho_id: pl.intencion_id, prevision_id: PREV, modo: 'W2', idempotente: false, atribuciones: [], obligaciones: [] })) });
      asociarRentas(c, { rentas, contratos: contratosFalsos() });
      const onRenta = jest.fn();
      await montar(c, onRenta);
      accion(`atencion-${PREV}`, 'izquierda');
      await asentar();
      await act(async () => { jest.advanceTimersByTime(PLAZO_DESHACER_MS - 100); });
      await asentar();
      expect(rentas.cobrar).not.toHaveBeenCalled();
      await act(async () => { jest.advanceTimersByTime(200); });
      await asentar();
      expect(rentas.cobrar).toHaveBeenCalledTimes(1);
      expect(rentas.cobrar.mock.calls[0][0]).toMatchObject({ prevision_id: PREV, prevision_row_version: 3, cuenta_id: CUENTA, fecha_cobro: HOY, importe: '561.00' });
      expect(onRenta).not.toHaveBeenCalled();
    } finally {
      jest.useRealTimers();
    }
  });

  test('con el flag apagado (sonda 404): la fila de renta no tiene gesto y no se consulta nada de rentas', async () => {
    const c = clienteInicio([filaRenta()]);
    const rentas = rentasFalsas({}, false);
    asociarRentas(c, { rentas, contratos: contratosFalsos() });
    await montar(c, jest.fn());
    expect(screen.getByTestId(`atencion-${PREV}`).props.accessibilityActions).toBeUndefined();
    expect(rentas.admisionCobro).not.toHaveBeenCalled();
    expect(screen.getByText('ocurrencia de regla')).toBeTruthy();
  });
});

// ---------------------------------------------------------------- (2) A11 / A11b
describe('A11/A11b · registro de ingresos con una categoría de alquileres', () => {
  const ARBOL: CategoriaNodo[] = [
    nodo({ id: 'alq', nombre: 'Alquileres', codigo: 'ALQUILER', ambito: 'INGRESO' }),
    nodo({ id: 'hab', nombre: 'Habitaciones', parent_id: 'alq', ambito: 'INGRESO' }),
    nodo({ id: 'hab3', nombre: 'Hab. 3', parent_id: 'hab', ambito: 'INGRESO' }),
    nodo({ id: 'falsa', nombre: 'Alquileres viejos', ambito: 'INGRESO', orden: 1 }),
    nodo({ id: 'nomina', nombre: 'Nómina', ambito: 'INGRESO', orden: 2 }),
  ];
  function cliente() {
    return {
      ...clienteCategoriasStub(ARBOL),
      cuentasElegibles: jest.fn(async (op: string) => ok({ operacion: op, cuentas: [{ cuenta_id: CUENTA, nombre: 'Personal', moneda: 'EUR' }] })),
      registrarIngresoCobrado: jest.fn(async () => INDET),
      gastoMes: jest.fn(async () => INDET),
    } as unknown as ClienteApi;
  }
  const tareaPrado = { clave: 'k', tipo: 'COMPLETA_RENTA', contrato_id: 'prado', contrato_nombre: 'PRADO', propiedad_nombre: 'Prado 5' };
  async function formulario(c: ClienteApi, ruta: string[], extra: Partial<React.ComponentProps<typeof RegistroGastoScreen>> = {}) {
    render(<Marco><RegistroGastoScreen cliente={c} nuevoId={nuevoId} ahora={AHORA} onCerrar={jest.fn()} tipo="INGRESO" {...extra} /></Marco>);
    await asentar();
    fireEvent.changeText(screen.getByTestId('campo-importe'), '320');
    fireEvent.press(screen.getByTestId('campo-categoria'));
    for (const id of ruta) await act(async () => fireEvent.press(screen.getByTestId(`cat-${id}`)));
    await asentar();
  }
  const ids = (raiz: any): string[] => {
    const out: string[] = [];
    const recorrer = (x: any) => {
      if (!x || typeof x !== 'object') return;
      if (Array.isArray(x)) return x.forEach(recorrer);
      if (x.props?.testID) out.push(x.props.testID);
      recorrer(x.children);
    };
    recorrer(raiz);
    return out.sort();
  };

  test('nieta de «Alquileres» (por código): «Registrar» atenuado, «Falta: el contrato», A11b y solo navegación', async () => {
    const c = cliente();
    asociarRentas(c, { rentas: rentasFalsas({ tareas: jest.fn(async () => ok({ dia_funcional: HOY, tareas: [tareaPrado] })) }), contratos: contratosFalsos() });
    const onCrearContrato = jest.fn();
    const onCompletarRenta = jest.fn();
    await formulario(c, ['alq', 'hab', 'hab3'], { onCrearContrato, onCompletarRenta });
    expect(screen.getByTestId('a11')).toBeTruthy();
    expect(screen.getByTestId('a11-texto').props.children).toContain('«Hab. 3» está dentro de «Alquileres»');
    expect(screen.getByTestId('a11-falta').props.children).toBe('Falta: el contrato');
    expect(screen.getByTestId('registrar').props.accessibilityState?.disabled).toBe(true);
    await act(async () => fireEvent.press(screen.getByTestId('registrar')));
    expect(c.registrarIngresoCobrado).not.toHaveBeenCalled();
    fireEvent.press(screen.getByTestId('a11-completar-prado'));
    expect(onCompletarRenta).toHaveBeenCalledWith('prado');
    fireEvent.press(screen.getByTestId('a11-crear'));
    expect(onCrearContrato).toHaveBeenCalled();
    expect(c.registrarIngresoCobrado).not.toHaveBeenCalled();
  });

  test('otra categoría de ingresos (aunque se llame «Alquileres viejos»): sin bloqueo', async () => {
    const c = cliente();
    asociarRentas(c, { rentas: rentasFalsas(), contratos: contratosFalsos() });
    await formulario(c, ['falsa']);
    expect(screen.queryByTestId('a11')).toBeNull();
  });

  test('flag apagado: el formulario es idéntico al de una app sin rentas (ni un testID de más)', async () => {
    const sin = cliente();
    await formulario(sin, ['alq', 'hab', 'hab3']);
    const antes = ids(screen.toJSON());
    const disAntes = screen.getByTestId('registrar').props.accessibilityState?.disabled;
    screen.unmount();
    const c = cliente();
    asociarRentas(c, { rentas: rentasFalsas({}, false), contratos: contratosFalsos() });
    await formulario(c, ['alq', 'hab', 'hab3']);
    expect(ids(screen.toJSON())).toEqual(antes);
    expect(screen.getByTestId('registrar').props.accessibilityState?.disabled).toBe(disAntes);
    expect(screen.queryByTestId('a11')).toBeNull();
  });
});

// ---------------------------------------------------------------- (3) A2
describe('A2 · Vivienda / Tu parte', () => {
  const VIV = { propiedad_id: 'p', nombre: 'FUEN', partes: [
    { actor_id: 'yo', propio: true, tercero_id: null, nombre: 'Tú', porcentaje: '50.0000' },
    { actor_id: 'sim', propio: false, tercero_id: 't', nombre: 'Simón', porcentaje: '50.0000' }] };
  const montar = (rentas: ClienteRentas) => render(<Marco><RentasFlujo cliente={clienteCategoriasStub() as unknown as ClienteApi} rentas={rentas} contratos={contratosFalsos()}
    contratoId={CONTRATO} inicial={{ t: 'A2' }} nuevoId={nuevoId} ahora={AHORA} etiquetaOrigen="Contrato" onSalir={jest.fn()} /></Marco>);

  test('con los campos del servidor: vivienda, cuenta con su reparto, tu parte y la nota', async () => {
    montar(rentasFalsas({
      renta: jest.fn(async () => ok({ ...renta([prevision({ importe_esperado: '380.00', queda: '380.00', tu_parte: '190.00' })]), vivienda: VIV, ultima_cuenta_cobro: { cuenta_id: CUENTA, nombre: 'Santander' } })),
      repartoCuenta: jest.fn(async () => ok({ cuenta_id: CUENTA, nombre: 'Santander', fecha: HOY, reparto: VIV.partes })),
    }));
    await asentar();
    expect(screen.getByText('Vivienda FUEN')).toBeTruthy();
    expect(screen.getByText('50 % tuya · 50 % Simón')).toBeTruthy();
    expect(screen.getByText('Santander · 50 % tú · 50 % Simón')).toBeTruthy();
    expect(screen.getByText('190,00 € de 380,00 €')).toBeTruthy();
    expect(screen.getByText(/El cobro entra entero en Santander/)).toBeTruthy();
  });

  test('sin los campos (null o ausentes): las líneas no se muestran', async () => {
    montar(rentasFalsas({ renta: jest.fn(async () => ok({ ...renta([prevision({ tu_parte: null })]), vivienda: null })) }));
    await asentar();
    expect(screen.queryByTestId('renta-a2-vivienda')).toBeNull();
    expect(screen.queryByTestId('renta-a2-tu-parte')).toBeNull();
  });
});

// ---------------------------------------------------------------- (4) B3 en Día a día
describe('B3 · «Parte de Simón» con L-ACT en el detalle del cobro', () => {
  const FILA: FilaActividad = {
    id: 'h1', fecha_hecho: '2026-12-02', tipo: 'INGRESO', nota: 'Cobro de renta 2026-12', moneda: 'EUR', importe_total: '378.00', tercero: null,
    categoria: { id: 'alq', nombre: 'Alquileres', ruta: 'Alquileres', enabled: true }, varias: false, contexto: null,
    cuentas: [{ cuenta_id: CUENTA, nombre: 'Personal', rol: 'COBRO', enabled: true }], estado_reparto: 'COMPLETA', tu_parte: '189.00',
    pendiente: null, maestros_desactivados: [], devolucion_de: null, abono: null,
  } as FilaActividad;
  function cliente(actores: DetalleActividad['actores']) {
    return {
      ...clienteCategoriasStub(),
      actividad: jest.fn(async () => ok({ filas: [FILA], siguiente: null, total: 1 })),
      detalleActividad: jest.fn(async () => ok({ ...FILA, presupuestable: true, magnitudes: [], devoluciones: null, ...(actores ? { actores } : {}) })),
      repartoDeHecho: jest.fn(async () => ok({ hecho_id: 'h1', row_version: 1, importe: '378.00', estado_atribucion: 'NO_DISPONIBLE', corregible: false, motivo: 'TIPO_NO_ADMITIDO', partes: [],
        posiciones_vinculadas: [{ entidad_id: 'pos', contraparte_tercero_id: 't-sim', contraparte_nombre: 'Simón', tipo: 'OBLIGACION_PAGO', saldo: '189.00', estado: 'ACTIVA', apertura_indeterminada: false }] })),
    } as unknown as ClienteApi;
  }
  test('con actores: «Parte de Simón 189,00 €» y «Le debes a Simón 189,00 € ›» abre «Pendiente con»', async () => {
    const onPendienteCon = jest.fn();
    const c = cliente([{ actor_id: 'yo', propio: true, tercero_id: null, nombre: 'Tú' }, { actor_id: 'sim', propio: false, tercero_id: 't-sim', nombre: 'Simón' }]);
    render(<Marco><ActividadScreen cliente={c} ahora={AHORA} nuevoId={nuevoId} onPendienteCon={onPendienteCon} /></Marco>);
    fireEvent.press(await screen.findByTestId('fila-h1'));
    await screen.findByTestId('detalle-partes-renta');
    expect(screen.getByText('Parte de Simón')).toBeTruthy();
    expect(screen.getAllByText('189,00 €').length).toBeGreaterThan(0);
    fireEvent.press(await screen.findByTestId('detalle-debes-t-sim'));
    expect(onPendienteCon).toHaveBeenCalledWith({ terceroId: 't-sim', nombre: 'Simón', entidadId: 'pos' });
  });
  test('sin actores (otro hecho o flag apagado): el detalle no cambia', async () => {
    const c = cliente(undefined);
    render(<Marco><ActividadScreen cliente={c} ahora={AHORA} nuevoId={nuevoId} onPendienteCon={jest.fn()} /></Marco>);
    fireEvent.press(await screen.findByTestId('fila-h1'));
    await screen.findByTestId('detalle-contenido');
    await asentar();
    expect(screen.queryByTestId('detalle-partes-renta')).toBeNull();
    expect(screen.queryByTestId('detalle-debes-t-sim')).toBeNull();
    expect(c.repartoDeHecho).not.toHaveBeenCalled();
  });
});

// ---------------------------------------------------------------- (5) DES-M3-02 · píldora P11
describe('DES-M3-02 · píldora P11 solo en COBRO_RENTA; PAGO_CUOTA intacto', () => {
  class Reloj implements Temporizadores {
    t = 0;
    ahora = () => this.t;
    programar = () => 0;
    cancelar = () => undefined;
  }
  const almacen: AlmacenCola = { leer: async () => null, escribir: async () => undefined };
  function colaCon(ejecutor: { enviar: jest.Mock }) {
    // KO-SWIPE (INTEG 1217i): la cuota nace tras una LR-KS positiva; el ejecutor la aporta (fila `q` de la financiación `f`).
    const releerLista = async () => ({ tipo: 'OK' as const, filas: [{ id: 'q', cuota: { financiacion_id: 'f', swipe_disponible: true, sin_dudas: true } }] });
    return new ColaAccionRapida({ enviar: ejecutor.enviar, identidad: async () => 'x|A', estadoPrevision: async () => null, releerLista }, almacen, new Reloj());
  }
  test('COBRO_RENTA confirmado: píldora con ✓ y el mes en el texto, sin «Cerrar»', async () => {
    const cola = colaCon({ enviar: jest.fn(async () => ok({})) });
    await cola.restaurar();
    cola.lanzar({ clave: 'r', ruta: 'COBRO_RENTA', recursoId: 'r', textos: textosCobroRenta('Renta ALLE · noviembre', '561.00'), payload: { intencion_id: 'i' } });
    (cola.get('r') as any).vence = 0;
    await act(async () => { await (cola as any).enviar('r'); });
    render(<Marco><AvisosCola cola={cola} /></Marco>);
    expect(cola.get('r')?.estado).toBe('CONFIRMADA');
    expect(screen.getByTestId('aviso-rapida-r-texto').props.children).toBe('Renta ALLE · noviembre cobrada · 561,00 €');
    expect(screen.getByTestId('aviso-rapida-r-ok')).toBeTruthy();
    expect(screen.queryByTestId('aviso-rapida-r-cerrar')).toBeNull();
  });
  test('COBRO_RENTA rechazado («No disponible»): píldora con «!» que se cierra al tocarla; sin «Cerrar»', async () => {
    const cola = colaCon({ enviar: jest.fn(async () => ({ tipo: 'RECHAZADO', codigo: 'RUTA_NO_DISPONIBLE', mensaje: 'No disponible' })) });
    await cola.restaurar();
    cola.lanzar({ clave: 'r', ruta: 'COBRO_RENTA', recursoId: 'r', textos: textosCobroRenta('Renta ALLE · noviembre', '561.00'), payload: { intencion_id: 'i' } });
    (cola.get('r') as any).vence = 0;
    await act(async () => { await (cola as any).enviar('r'); });
    render(<Marco><AvisosCola cola={cola} /></Marco>);
    expect(cola.get('r')?.estado).toBe('RECHAZADA');
    expect(screen.getByTestId('aviso-rapida-r-rechazo')).toBeTruthy();
    expect(screen.queryByTestId('aviso-rapida-r-cerrar')).toBeNull();
    await act(async () => fireEvent.press(screen.getByTestId('aviso-rapida-r')));
    expect(cola.get('r')).toBeUndefined();
  });
  // 0912D (adaptación declarada): con N3 D4 el CONFIRMADA común es la píldora clara pulsable «<texto>. Cerrar aviso»,
  // sin «Cerrar». El discriminante de DES-M3-02 se conserva: PAGO_CUOTA va por el camino COMÚN (Pressable con esa
  // etiqueta, que cierra al tocarlo), no por PildoraP11 (View sin etiqueta ni toque en CONFIRMADA).
  test('PAGO_CUOTA confirmado: el aviso CONFIRMADA común (N3 D4), no la píldora P11', async () => {
    const cola = colaCon({ enviar: jest.fn(async () => ok({})) });
    await cola.restaurar();
    cola.lanzar({ clave: 'q', ruta: 'PAGO_CUOTA', recursoId: 'f/1', textos: textosPagoCuota({ concepto: 'Cuota 2', importe_esperado: '632.19' }), payload: { intencion_id: 'j' }, origenLista: 'INICIO' });
    await asentar();
    (cola.get('q') as any).vence = 0;
    await act(async () => { await (cola as any).enviar('q'); });
    render(<Marco><AvisosCola cola={cola} /></Marco>);
    expect(cola.get('q')?.estado).toBe('CONFIRMADA');
    const aviso = screen.getByTestId('aviso-rapida-q');
    expect(aviso.props.accessibilityLabel).toBe(`${screen.getByTestId('aviso-rapida-q-texto').props.children}. Cerrar aviso`);
    expect(aviso.props.accessibilityRole).toBe('button');
    expect(screen.getByTestId('aviso-rapida-q-ok')).toBeTruthy();
    expect(screen.queryByTestId('aviso-rapida-q-rechazo')).toBeNull();
    await act(async () => fireEvent.press(aviso));
    expect(cola.get('q')).toBeUndefined();
  });
});
