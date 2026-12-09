// ============================================================
// GAPTO MOBILE 2027
// Fichero: n3_d3_hojas.test.tsx
// Ruta: mobile/__tests__/n3_d3_hojas.test.tsx
// Descripción: N3 D3 (CONTRATO_N3_D3_D5_v0.4 §2 y §7.1; ADENDA_CONTRATO_N3_v0.4-A §3.5), hoja por hoja y por familia:
//   - cada hoja R e Y de componente (F1 `Hoja`, F2 `HojaBase`, F3 `HojaTipos` y F4) se cierra con el ✕, con el velo y con el
//     escape, ejecutando UNA sola acción por vía con su callback exacto y sus argumentos; su botón aparte ya no existe;
//   - las destructivas (5, 10, 11, 15, 17, 18 y F2 Omitir) no llaman a su escritor por ninguna de las tres vías;
//   - `AbonoHoja` en ENVIANDO no se cierra por ninguna vía (el negativo de la adenda §3.5); fuera de ENVIANDO,
//     `onCerrar(false)` exactamente;
//   - swipe (F2): cerrar no confirma ni abre el formulario;
//   - el velo no intercepta el interior (campo, botones) ni una segunda hoja superpuesta;
//   - las hojas X (19, 21 y 22) quedan como en B: sin ✕, sin velo y sin escape, con sus salidas;
//   - etiquetas veraces: «Cerrar» en 25, 26, 27 y en 7 con `terminado`; «Cerrar sin aplicar» en el resto de R;
//     «Seguir editando» en F4 (este último en `n3_d3d5.test.tsx`);
//   - las hojas de pantalla (25–27, 29, 30 y 32) pasan el callback literal de la tabla de §2.1 (fuente).
//   El foco real, el teclado abierto y VoiceOver son del iPhone (CHECKLIST_DOMINGO_v1.1, sección N): una prop en Jest no
//   prueba la accesibilidad física.
// Versión: 0.1.0 (F06 UXF N3 D3–D5, CONTRATO_N3_D3_D5_v0.4 (d3d0d3cf…2a5a) + ADENDA_CONTRATO_N3_v0.4-A (fcdba7cd…d61b); rama t6-n3-d3d5, sin integrar)
// ============================================================

import './tiempos_rn';
import { act, fireEvent, render, screen, waitFor } from '@testing-library/react-native';
import React from 'react';
import { Text, TextInput } from 'react-native';
import { SafeAreaProvider } from 'react-native-safe-area-context';

import type { ClienteApi } from '../src/api/cliente';
import { AbonoHoja } from '../src/components/AbonoHoja';
import { HojaFechas, SelectorMes } from '../src/components/BuscadorPeriodo';
import { HojaAnularDuplicado, HojaCorregirCategoria, HojaMasHecho } from '../src/components/EdicionHecho';
import { HojaTipos } from '../src/components/HojaTipos';
import { Hoja, HojaAmbito, HojaDesactivar, HojaReactivar, HojaRenombrar } from '../src/components/HojasCategoria';
import {
  HojaAnadirExistente, HojaAsociarPendiente, HojaConfirmarDeshabilitar, HojaDeshabilitar, HojaObligatoriedad, HojaQuitar, HojaRehabilitar,
  HojaRenombrarMagnitud,
} from '../src/components/HojasMagnitud';
import { AvisoEstadoActual, HojaDarPorCubierta, HojaMas, HojaOmitir, HojaReabrir, HojaSwipe } from '../src/components/Prevision';
import { ProveedorTema } from '../src/theme/tema';

import { clienteCategoriasStub, nodo } from './fixtures_categorias';

jest.mock('expo-font', () => ({ ...jest.requireActual('expo-font'), isLoaded: () => true }));

declare const __dirname: string;
const fs: { readFileSync(f: string, e: 'utf8'): string } = require('fs');
const path: { join(...p: string[]): string } = require('path');
const fuente = (rel: string) => fs.readFileSync(path.join(__dirname, '..', rel), 'utf8');

const METRICAS = { frame: { x: 0, y: 0, width: 393, height: 852 }, insets: { top: 59, left: 0, right: 0, bottom: 34 } };
function pintar(nodo: React.ReactElement) {
  return render(<SafeAreaProvider initialMetrics={METRICAS}><ProveedorTema forzar="light">{nodo}</ProveedorTema></SafeAreaProvider>);
}
const hay = (id: string) => screen.queryByTestId(id) !== null;
const NO = () => jest.fn();

/**
 * Las tres vías de cierre de una hoja: ✕ (`<id>-cerrar`), velo (`<id>-fuera` en F1 y F3; `<id>-velo` en F2) y el escape de
 * la vista modal (`<id>`). Cada una ejecuta UNA vez el callback, con sus argumentos exactos, y ningún escritor.
 */
/** §7.7: ningún `testID` duplicado entre los elementos pintados. */
function sinDuplicados() {
  const ids: string[] = [];
  const recorrer = (n: any) => {
    if (!n || typeof n !== 'object') return;
    if (Array.isArray(n)) return n.forEach(recorrer);
    if (n.props?.testID) ids.push(n.props.testID);
    (n.children ?? []).forEach(recorrer);
  };
  recorrer(screen.toJSON());
  expect(ids.filter((x, i) => ids.indexOf(x) !== i)).toEqual([]);
}
async function tresVias(id: string, cb: jest.Mock, args: unknown[], escritores: jest.Mock[], velo = `${id}-fuera`, etiqueta = 'Cerrar sin aplicar') {
  sinDuplicados();
  expect(screen.getByTestId(id).props.accessibilityViewIsModal).toBe(true);
  expect(screen.getByTestId(`${id}-cerrar`).props.accessibilityRole).toBe('button');
  expect(screen.getByTestId(`${id}-cerrar`).props.accessibilityLabel).toBe(etiqueta);
  expect(screen.getByTestId(`${id}-cerrar`).props.hitSlop).toBe(12);
  await act(async () => fireEvent.press(screen.getByTestId(`${id}-cerrar`)));
  expect(cb).toHaveBeenCalledTimes(1);
  // Sin doble foco (§2.2.5): el velo queda FUERA de la vista modal, oculto a la accesibilidad (VoiceOver no lo recorre),
  // pero sigue siendo táctil.
  expect(screen.queryByTestId(velo)).toBeNull();
  await act(async () => fireEvent.press(screen.getByTestId(velo, { includeHiddenElements: true })));
  expect(cb).toHaveBeenCalledTimes(2);
  await act(async () => screen.getByTestId(id).props.onAccessibilityEscape());
  expect(cb).toHaveBeenCalledTimes(3);
  for (const llamada of cb.mock.calls) expect(llamada).toEqual(args);
  for (const e of escritores) expect(e).not.toHaveBeenCalled();
}
const sinBoton = (...ids: string[]) => {
  for (const id of ids) expect(hay(id)).toBe(false);
};

const HOJA_NODO = nodo({ id: 'luz', nombre: 'Luz' });

// ------------------------------------------------------------------ F1 · HojasCategoria
describe('F1 · HojasCategoria (8–12)', () => {
  test('8 Renombrar (R): tres vías = onCancelar; sin «Cancelar»; el velo no intercepta el campo ni «Guardar»', async () => {
    const cancelar = jest.fn();
    const guardar = jest.fn();
    pintar(<HojaRenombrar nodo={HOJA_NODO} guardando={false} errorNombre={null} onLimpiarError={NO()} onGuardar={guardar} onCancelar={cancelar} />);
    sinBoton('renombrar-cancelar');
    fireEvent.changeText(screen.getByTestId('renombrar-nombre'), 'Electricidad');
    fireEvent.press(screen.getByTestId('renombrar-guardar'));
    expect(guardar).toHaveBeenCalledWith('Electricidad');
    expect(cancelar).not.toHaveBeenCalled();
    guardar.mockClear();
    await tresVias('hoja-renombrar', cancelar, [], [guardar]);
  });
  test('9 Cambiar ámbito (Y): se retira «Cancelar»; ✕ y velo de W1′ con onCancelar; sin confirmar', async () => {
    const cancelar = jest.fn();
    const confirmar = jest.fn();
    pintar(<HojaAmbito nodo={HOJA_NODO} uso={{ fase: 'OK', efectos: {} }} usoCambiado={false} guardando={false} onReintentarUso={NO()} onConfirmar={confirmar} onCancelar={cancelar} />);
    sinBoton('ambito-cancelar');
    await tresVias('hoja-ambito', cancelar, [], [confirmar]);
  });
  test('10 Desactivar con subcategorías (R, destructiva): tres vías = onCancelar; nunca desactiva', async () => {
    const cancelar = jest.fn();
    const desactivar = jest.fn();
    pintar(<HojaDesactivar nodo={HOJA_NODO} activas={[nodo({ id: 'h1', nombre: 'Hija' })]} guardando={false} onDesactivar={desactivar} onCancelar={cancelar} />);
    expect(hay('desactivar-subcategorias')).toBe(true);
    sinBoton('desactivar-cancelar');
    await tresVias('hoja-desactivar', cancelar, [], [desactivar]);
  });
  test('11 Desactivar simple (R, destructiva): tres vías = onCancelar; nunca desactiva', async () => {
    const cancelar = jest.fn();
    const desactivar = jest.fn();
    pintar(<HojaDesactivar nodo={HOJA_NODO} activas={[]} guardando={false} onDesactivar={desactivar} onCancelar={cancelar} />);
    expect(hay('desactivar-microcopy')).toBe(true);
    sinBoton('desactivar-cancelar');
    await tresVias('hoja-desactivar', cancelar, [], [desactivar]);
  });
  test('12 Reactivar (R): tres vías = onCancelar; sin reactivar', async () => {
    const cancelar = jest.fn();
    const reactivar = jest.fn();
    pintar(<HojaReactivar nodo={HOJA_NODO} inactivas={0} guardando={false} onReactivar={reactivar} onCancelar={cancelar} />);
    sinBoton('reactivar-cancelar');
    await tresVias('hoja-reactivar', cancelar, [], [reactivar]);
  });
  test('sin guardas nuevas: con `guardando` el ✕ sigue cerrando, como el «Cancelar» de B (H-N3-02, R-N3-05)', async () => {
    const cancelar = jest.fn();
    pintar(<HojaReactivar nodo={HOJA_NODO} inactivas={0} guardando onReactivar={NO()} onCancelar={cancelar} />);
    await act(async () => fireEvent.press(screen.getByTestId('hoja-reactivar-cerrar')));
    expect(cancelar).toHaveBeenCalledTimes(1);
  });
});

// ------------------------------------------------------------------ F1 · HojasMagnitud
describe('F1 · HojasMagnitud (13–20)', () => {
  const MAG = { id: 'm1', nombre: 'Litros', tipo: 'NUMERO', unidad: 'l', decimales: 2, estado: 'HABILITADA', row_version: 1 } as any;
  const CASOS: [string, string, string, (cb: jest.Mock, w: jest.Mock) => React.ReactElement][] = [
    ['13 Añadir', 'hoja-anadir-magnitud', 'anadir-cancelar', (cb, w) => <HojaAnadirExistente categoria="Gasolina" magnitud={MAG} guardando={false} onAnadir={w} onCancelar={cb} />],
    ['14 Obligatoriedad', 'hoja-obligatoriedad', 'obligatoriedad-cancelar', (cb, w) => <HojaObligatoriedad categoria="Gasolina" magnitud="Litros" obligatoria={false} guardando={false} onConfirmar={w} onCancelar={cb} />],
    ['15 Quitar (destructiva)', 'hoja-quitar', 'quitar-cancelar', (cb, w) => <HojaQuitar categoria="Gasolina" magnitud="Litros" nHechos={3} guardando={false} onQuitar={w} onCancelar={cb} />],
    ['16 Renombrar magnitud', 'hoja-renombrar-magnitud', 'renmag-cancelar', (cb, w) => <HojaRenombrarMagnitud magnitud="Litros" guardando={false} errorNombre={null} onLimpiarError={NO()} onGuardar={w} onCancelar={cb} />],
    ['17 Deshabilitar con impacto (destructiva)', 'hoja-deshabilitar', 'deshabilitar-cancelar', (cb, w) => <HojaDeshabilitar magnitud="Litros" filas={[]} cambiado={false} guardando={false} onDeshabilitar={w} onCancelar={cb} />],
    ['18 ¿Deshabilitar? (destructiva)', 'hoja-confirmar-deshabilitar', 'confirmar-deshabilitar-cancelar', (cb, w) => <HojaConfirmarDeshabilitar magnitud="Litros" guardando={false} onDeshabilitar={w} onCancelar={cb} />],
    ['20 Rehabilitar', 'hoja-rehabilitar', 'rehabilitar-cancelar', (cb, w) => <HojaRehabilitar magnitud="Litros" guardando={false} onRehabilitar={w} onCancelar={cb} />],
  ];
  for (const [nombre, id, viejo, hoja] of CASOS) {
    test(`${nombre} (R): tres vías = onCancelar; sin «Cancelar»; sin escritor`, async () => {
      const cb = jest.fn();
      const w = jest.fn();
      pintar(hoja(cb, w));
      sinBoton(viejo);
      await tresVias(id, cb, [], [w]);
    });
  }
  test('19 HojaAsociarPendiente (X): como en B, sin ✕, sin velo y sin escape; «Ahora no» y «Añadir» siguen', () => {
    const ahoraNo = jest.fn();
    const anadir = jest.fn();
    pintar(<HojaAsociarPendiente magnitud="Litros" categoria="Gasolina" guardando={false} onAnadir={anadir} onAhoraNo={ahoraNo} />);
    sinBoton('hoja-asociar-pendiente-cerrar', 'hoja-asociar-pendiente-fuera');
    expect(screen.getByTestId('hoja-asociar-pendiente').props.onAccessibilityEscape).toBeUndefined();
    expect(screen.getByTestId('pendiente-ahora-no')).toBeTruthy();
    fireEvent.press(screen.getByTestId('pendiente-ahora-no'));
    expect(ahoraNo).toHaveBeenCalledTimes(1);
    expect(anadir).not.toHaveBeenCalled();
  });
});

// ------------------------------------------------------------------ F1 · EdicionHecho, BuscadorPeriodo, Titularidad
describe('F1 · EdicionHecho (4–6), BuscadorPeriodo (2–3)', () => {
  test('4 «Más» (R): tres vías = onCerrar; sin «Cancelar»; no corrige ni anula', async () => {
    const cerrar = jest.fn();
    const corregir = jest.fn();
    const anular = jest.fn();
    const disp = { disponible: true, motivo: null } as any;
    pintar(<HojaMasHecho acciones={{ corregir: disp, anular_duplicado: disp }} onCorregir={corregir} onAnular={anular} onCerrar={cerrar} />);
    sinBoton('mas-hecho-cerrar');
    await tresVias('hoja-mas-hecho', cerrar, [], [corregir, anular]);
  });
  test('5 «¿Anular?» (R, destructiva): tres vías = onCerrar; nunca anula; sin «Cancelar»', async () => {
    const cerrar = jest.fn();
    const confirmar = jest.fn();
    pintar(<HojaAnularDuplicado titulo="Cena" declarado motivo="Duplicado" motivoOtro={false} onDeclarar={NO()} onMotivo={NO()} enviando={false} error={null} onConfirmar={confirmar} onCerrar={cerrar} />);
    sinBoton('anular-cancelar');
    await tresVias('hoja-anular-duplicado', cerrar, [], [confirmar]);
  });
  test('5 «¿Anular?» mientras se envía: el ✕ cierra como el «Cancelar» de B (sin guarda nueva) y no anula', async () => {
    const cerrar = jest.fn();
    const confirmar = jest.fn();
    pintar(<HojaAnularDuplicado titulo="Cena" declarado motivo="Duplicado" motivoOtro={false} onDeclarar={NO()} onMotivo={NO()} enviando error={null} onConfirmar={confirmar} onCerrar={cerrar} />);
    await act(async () => fireEvent.press(screen.getByTestId('hoja-anular-duplicado-cerrar')));
    expect(cerrar).toHaveBeenCalledTimes(1);
    expect(confirmar).not.toHaveBeenCalled();
  });
  test('6 «Corregir categoría» (Y): se retira «Cancelar»; tres vías = onCerrar; no guarda', async () => {
    const cerrar = jest.fn();
    const guardar = jest.fn();
    pintar(<HojaCorregirCategoria titulo="Cena" actual="Ocio" nueva="Restaurantes" onElegir={NO()} motivo="" motivoOtro={false} onMotivo={NO()} listo enviando={false} error={null} onGuardar={guardar} onCerrar={cerrar} />);
    sinBoton('categoria-cancelar');
    await tresVias('hoja-corregir-categoria', cerrar, [], [guardar]);
  });
  test('2 «Elegir mes» (R): el ✕ hereda el MISMO testID `${testID}-cerrar` (ya no es un botón aparte); tres vías = onCerrar', async () => {
    const cerrar = jest.fn();
    const elegir = jest.fn();
    pintar(<SelectorMes testID="mes" hoyIso="2026-10-10" recuentos={null} onElegir={elegir} onCerrar={cerrar} />);
    expect(screen.getAllByTestId('mes-cerrar')).toHaveLength(1);
    expect(screen.queryByText('Cerrar')).toBeNull(); // el «Cerrar» aparte de B ya no está
    await tresVias('mes', cerrar, [], [elegir]);
  });
  test('3 «Fechas exactas» (Y): se retira `${testID}-cancelar`; tres vías = onCerrar; no aplica', async () => {
    const cerrar = jest.fn();
    const aplicar = jest.fn();
    pintar(<HojaFechas testID="fechas" hoyIso="2026-10-10" onAplicar={aplicar} onCerrar={cerrar} />);
    sinBoton('fechas-cancelar');
    await tresVias('fechas', cerrar, [], [aplicar]);
  });
});

// ------------------------------------------------------------------ F1 · AbonoHoja (1)
describe('F1 · AbonoHoja (1): la única salida con guarda (ENVIANDO)', () => {
  const CTX = {
    origen_id: 'compra', fecha_hecho: '2026-08-20', nota: 'Abrigo', tercero: 'Zara', categoria_id: 'ropa', categoria: 'Ropa', importe_total: '120.00',
    devuelto: '0.00', queda: '120.00', neto: '120.00', devoluciones: [], disponible: true, motivo: null, atribucion_propuesta: 'SOLO_MIO', tuya_disponible: true,
    cuenta_compra: { cuenta_id: 'bbva', nombre: 'Tarjeta BBVA' },
  };
  const CUENTAS = [{ cuenta_id: 'bbva', nombre: 'Tarjeta BBVA', moneda: 'EUR', elegible: true, motivo: null }];
  function cliente(registrarAbono: jest.Mock): ClienteApi {
    return {
      ...clienteCategoriasStub(), registrarGastoPagado: jest.fn(), cuentasPago: jest.fn(), gastoMes: jest.fn(),
      contextoDevolucion: jest.fn(async () => ({ tipo: 'OK', datos: CTX })),
      cuentasElegibles: jest.fn(async (op: string) => ({ tipo: 'OK', datos: { operacion: op, cuentas: CUENTAS } })),
      registrarAbono,
    } as unknown as ClienteApi;
  }
  const DEV = { id: 'd', titulo: 'Abrigo · 20 ago', importe: '40.00', origenId: 'compra' };
  let n = 0;
  const nuevoId = () => `00000000-0000-4000-8000-${String(++n).padStart(12, '0')}`;
  test('fuera de ENVIANDO: tres vías = onCerrar(false) exactamente (sin propagar el evento); sin «Cancelar»', async () => {
    const cerrar = jest.fn();
    const registrar = jest.fn();
    pintar(<AbonoHoja cliente={cliente(registrar)} nuevoId={nuevoId} ahora={() => new Date(2026, 9, 10, 10)} devolucion={DEV} onCerrar={cerrar} />);
    await waitFor(() => expect(screen.getByTestId('abono-cuenta-compra').props.accessibilityState).toMatchObject({ checked: true }));
    sinBoton('abono-cancelar');
    await tresVias('hoja-abono', cerrar, [false], [registrar]);
  });
  test('en ENVIANDO: NINGUNA de las tres vías cierra (adenda §3.5, el negativo); al responder, se cierra con el resultado', async () => {
    let resolver!: (v: unknown) => void;
    const registrar = jest.fn(() => new Promise((r) => { resolver = r; }));
    const cerrar = jest.fn();
    pintar(<AbonoHoja cliente={cliente(registrar)} nuevoId={nuevoId} ahora={() => new Date(2026, 9, 10, 10)} devolucion={DEV} onCerrar={cerrar} />);
    await waitFor(() => expect(screen.getByTestId('abono-cuenta-compra').props.accessibilityState).toMatchObject({ checked: true }));
    await act(async () => fireEvent.press(screen.getByTestId('abono-confirmar')));
    expect(registrar).toHaveBeenCalledTimes(1);
    expect(screen.getByTestId('abono-confirmar')).toHaveTextContent('Guardando…');
    await act(async () => fireEvent.press(screen.getByTestId('hoja-abono-cerrar')));
    await act(async () => fireEvent.press(screen.getByTestId('hoja-abono-fuera', { includeHiddenElements: true })));
    await act(async () => screen.getByTestId('hoja-abono').props.onAccessibilityEscape());
    expect(cerrar).not.toHaveBeenCalled();
    expect(registrar).toHaveBeenCalledTimes(1);
    await act(async () => resolver({ tipo: 'OK', datos: { hecho_id: 'd', movimiento_id: 'm', idempotente: false, importe: '40.00', abono: 'COBRADO' } }));
    await waitFor(() => expect(cerrar).toHaveBeenCalledWith(true));
  });
});

// ------------------------------------------------------------------ F2 · HojaBase
describe('F2 · HojaBase: ✕ nuevo `-cerrar` («Cerrar»), el velo conserva `-velo` y escape, con el mismo onCerrar', () => {
  const FILA = {
    id: 'luz', row_version: 1, estado: 'ABIERTA', tipo: 'GASTO', naturaleza: 'POR_PAGAR', concepto: 'Electricidad', tercero: { id: 'i', nombre: 'Iberdrola' },
    categoria: null, fecha_desde: '2026-10-01', fecha_hasta: '2026-10-05', moneda: 'EUR', importe_esperado: '74.00', cubierto: '0.00', queda: '74.00',
    desviacion: null, con_realidad: false, pagos: 0, vencida: true, cuenta_salida: { id: 'nomina', nombre: 'Cuenta nómina' }, cuenta_entrada: null, origen: 'V3', presupuestable: true,
  } as any;
  const DET = { ...FILA, estado_derivado: null, vinculos: [], acciones: {}, pendiente: '74.00', recalculable: false, sucesor: null } as any;
  test('HojaSwipe: tres vías = onCerrar; no confirma ni abre el formulario (cero encolados)', async () => {
    const cerrar = jest.fn();
    const confirmar = jest.fn();
    const completo = jest.fn();
    pintar(<HojaSwipe fila={FILA} importeTexto="74,00" onImporte={NO()} cuenta={{ id: 'nomina', nombre: 'Cuenta nómina' }} fecha="2026-10-10" fechaTexto="Hoy"
      enviando={false} error={null} onConfirmar={confirmar} onFormularioCompleto={completo} onCerrar={cerrar} />);
    await tresVias('hoja-swipe', cerrar, [], [confirmar, completo], 'hoja-swipe-velo', 'Cerrar');
  });
  test('HojaOmitir (destructiva): tres vías = onCerrar; «Cancelar» retirado; nunca «No hubo»', async () => {
    const cerrar = jest.fn();
    const confirmar = jest.fn();
    pintar(<HojaOmitir fila={FILA} motivo="" onMotivo={NO()} enviando={false} error={null} onConfirmar={confirmar} onCerrar={cerrar} />);
    sinBoton('omitir-cancelar');
    await tresVias('hoja-omitir', cerrar, [], [confirmar], 'hoja-omitir-velo', 'Cerrar');
  });
  test('AvisoEstadoActual: el ✕ usa el MISMO onEntendido; «Entendido» se conserva', async () => {
    const entendido = jest.fn();
    pintar(<AvisoEstadoActual concepto="Luz" intervalo="1–5 oct" estado="ABIERTA" derivado={null} incierto={false} mensaje="Ha cambiado" onEntendido={entendido} />);
    expect(screen.getByText('Entendido')).toBeTruthy();
    await tresVias('aviso-estado-actual', entendido, [], [], 'aviso-estado-actual-velo', 'Cerrar');
  });
  test('HojaDarPorCubierta, HojaMas y HojaReabrir: tres vías = onCerrar; «Cancelar» retirado; sin confirmar', async () => {
    for (const [id, viejo, hoja] of [
      ['hoja-dar-por-cubierta', 'dar-cancelar', (cb: jest.Mock, w: jest.Mock) => <HojaDarPorCubierta detalle={DET} motivo="x" onMotivo={NO()} enviando={false} error={null} onConfirmar={w} onCerrar={cb} />],
      ['hoja-mas', 'mas-cancelar', (cb: jest.Mock, w: jest.Mock) => <HojaMas reabrir={{ disponible: true, motivo: null } as any} onReabrir={w} onCerrar={cb} />],
      ['hoja-reabrir', 'reabrir-cancelar', (cb: jest.Mock, w: jest.Mock) => <HojaReabrir detalle={DET} motivo="x" onMotivo={NO()} enviando={false} error={null} onConfirmar={w} onCerrar={cb} />],
    ] as const) {
      const cb = jest.fn();
      const w = jest.fn();
      const r = pintar(hoja(cb, w));
      sinBoton(viejo);
      await tresVias(id, cb, [], [w], `${id}-velo`, 'Cerrar');
      r.unmount();
    }
  });
});

// ------------------------------------------------------------------ F3 · HojaTipos
describe('F3 · HojaTipos', () => {
  test('se retira «Cancelar» (`tipos-cancelar`); ✕, velo y escape = onCancelar; no elige tipo', async () => {
    const cancelar = jest.fn();
    const elegir = jest.fn();
    pintar(<HojaTipos actual={null} onElegir={elegir} onCancelar={cancelar} />);
    sinBoton('tipos-cancelar');
    expect(screen.getByTestId('hoja-tipos').props.accessibilityViewIsModal).toBe(true);
    await act(async () => fireEvent.press(screen.getByTestId('hoja-tipos-cerrar')));
    expect(screen.queryByTestId('hoja-tipos-fuera')).toBeNull();
    await act(async () => fireEvent.press(screen.getByTestId('hoja-tipos-fuera', { includeHiddenElements: true })));
    await act(async () => screen.getByTestId('hoja-tipos').props.onAccessibilityEscape());
    expect(cancelar).toHaveBeenCalledTimes(3);
    expect(elegir).not.toHaveBeenCalled();
  });
});

// ------------------------------------------------------------------ velo, hojas superpuestas y X
describe('velo, segunda hoja y hojas X', () => {
  test('el velo no intercepta el interior: escribir, pulsar dentro y desplazar no cierran', () => {
    const cerrar = jest.fn();
    const dentro = jest.fn();
    pintar(
      <Hoja titulo="T" testID="h" onCerrar={cerrar}>
        <TextInput testID="h-campo" />
        <Text testID="h-dentro" onPress={dentro}>Dentro</Text>
      </Hoja>,
    );
    fireEvent.changeText(screen.getByTestId('h-campo'), 'abc');
    fireEvent.press(screen.getByTestId('h-dentro'));
    fireEvent(screen.getByTestId('h'), 'scroll', { nativeEvent: { contentOffset: { y: 10 } } });
    expect(dentro).toHaveBeenCalledTimes(1);
    expect(cerrar).not.toHaveBeenCalled();
  });
  test('con una segunda hoja encima, sus tres vías solo cierran ESA hoja', async () => {
    const primera = jest.fn();
    const segunda = jest.fn();
    pintar(
      <>
        <Hoja titulo="1" testID="h1" onCerrar={primera}><Text>a</Text></Hoja>
        <Hoja titulo="2" testID="h2" onCerrar={segunda}><Text>b</Text></Hoja>
      </>,
    );
    await tresVias('h2', segunda, [], [primera]);
  });
  test('hojas X 21 (SelectorParticipante, ficha) y 22 (SelectorTercero, duplicado): sin `onCerrar` en la fuente, como en B', () => {
    const participante = fuente('src/components/SelectorParticipante.tsx');
    const tercero = fuente('src/components/SelectorTercero.tsx');
    expect(participante).toMatch(/<Hoja\b[^>]*testID="participante-ficha"(?![^>]*onCerrar)[^>]*>/);
    expect(tercero).toMatch(/<Hoja\b[^>]*testID="tercero-duplicado"(?![^>]*onCerrar)[^>]*>/);
  });
});

// ------------------------------------------------------------------ hojas de pantalla: callback literal y etiqueta veraz
describe('hojas de pantalla (25–27, 29, 30 y 32): el callback literal de §2.1 y la etiqueta veraz', () => {
  const CASOS: [string, string, string, string | null][] = [
    ['src/screens/ActividadScreen.tsx', 'hoja-detalle', 'onCerrar={() => setHoja(null)}', 'etiquetaCerrar="Cerrar"'],
    ['src/screens/ActividadScreen.tsx', 'hoja-categoria-ok', 'onCerrar={() => setHoja(null)}', 'etiquetaCerrar="Cerrar"'],
    ['src/screens/ActividadScreen.tsx', 'hoja-anulado', 'onCerrar={() => setHoja(null)}', 'etiquetaCerrar="Cerrar"'],
    ['src/screens/ContratoAltaScreen.tsx', 'contrato-selector-propiedad', 'onCerrar={() => setElegirPropiedad(false)}', null],
    ['src/screens/CuentasCapacidadesScreen.tsx', "hoja.permitir ? 'cap-hoja-activar' : 'cap-hoja-desactivar'", 'onCerrar={() => setHoja(null)}', null],
    ['src/screens/TercerosAjustesScreen.tsx', 'ajter-quitar', 'onCerrar={() => setQuitar(null)}', null],
  ];
  for (const [fichero, id, callback, etiqueta] of CASOS) {
    test(`${fichero.split('/').pop()} · ${id}`, () => {
      const linea = fuente(fichero).split('\n').find((l) => l.includes('<Hoja ') && l.includes(id));
      expect(linea).toBeDefined();
      expect(linea).toContain(callback);
      if (etiqueta) expect(linea).toContain(etiqueta);
      else expect(linea).not.toContain('etiquetaCerrar');
    });
  }
  test('los botones aparte retirados de las pantallas ya no están en la fuente', () => {
    const ids = ['detalle-cerrar', 'categoria-ok-cerrar', 'anulado-cerrar', 'lista-cerrar', 'contrato-propiedad-cerrar', 'cap-hoja-cancelar', 'ajter-quitar-cancelar'];
    const todo = ['ActividadScreen', 'ContratoAltaScreen', 'CuentasCapacidadesScreen', 'TercerosAjustesScreen', 'ServiciosScreens'].map((f) => fuente(`src/screens/${f}.tsx`)).join('\n');
    for (const id of ids) expect(todo).not.toContain(`testID="${id}"`);
    const codigo = fuente('src/screens/ServiciosScreens.tsx').split('\n').filter((l) => !l.trimStart().startsWith('//')).join('\n');
    expect(codigo.match(/servicio-categorias-cerrar/g) ?? []).toHaveLength(0); // el duplicado de B desaparece (ya solo lo genera `Hoja`)
  });
  test('GuardarPlantilla (7): «Cerrar» con `terminado`; si no, «Cerrar sin aplicar» (fuente)', () => {
    expect(fuente('src/components/GuardarPlantilla.tsx')).toContain("onCerrar={p.onCerrar} etiquetaCerrar={terminado ? 'Cerrar' : undefined}");
  });
});
