// ============================================================
// GAPTO MOBILE 2027
// Fichero: cli_17w_pantallas.test.tsx
// Ruta: mobile/__tests__/cli_17w_pantallas.test.tsx
// Descripción: «Cuentas» como pantalla y ficha de cuenta de Patrimonio (decisiones 17w y 17at; src/screens/CuentasPatScreens.tsx y PatrimonioFlujo): el Resumen abre la lista (no la hoja); la tarjeta sale en «No incluidas»; cada fila abre su ficha con pestañas Resumen · Movimientos · Más (sin Evolución); la cuenta compartida dice el 100 % y mi parte; la tarjeta no inventa Deuda ni Disponible; Movimientos con página y error; Más con capacidades, historial y «Editar nombre y banco» solo con ficha ACTIVA del servidor; sin cliente de cuentas la ficha se ve sin «Editar». Datos sintéticos.
// Versión: 0.1.0 (F06 1221 CLI · decisiones 17w y 17at, regla 17ao)
// ============================================================

import './tiempos_rn';
import { fireEvent, render, screen, waitFor, within } from '@testing-library/react-native';
import React from 'react';
import { SafeAreaProvider } from 'react-native-safe-area-context';

import type { ClienteApi, Respuesta } from '../src/api/cliente';
import type { ClienteContratos } from '../src/api/contratos';
import type { ClienteCuentas, FichaCuenta } from '../src/api/cuentas';
import type { MovimientosCuenta } from '../src/api/patrimonio_b3';
import type { ClientePat } from '../src/api/patrimonio_pat';
import { CuentasPatScreen, FichaCuentaPatScreen } from '../src/screens/CuentasPatScreens';
import { PatrimonioFlujo } from '../src/screens/PatrimonioScreens';
import { PropiedadesScreen } from '../src/screens/PropiedadesScreen';
import type { ClientePropiedades } from '../src/api/propiedades';
import { ProveedorTema } from '../src/theme/tema';
import { CTA_1, CTA_2, HOY, resumen, TARJETA } from './b3ui_pat_fixtures';

const METRICAS = { frame: { x: 0, y: 0, width: 393, height: 852 }, insets: { top: 59, left: 0, right: 0, bottom: 34 } };
const ok = <T,>(datos: T) => ({ tipo: 'OK', datos }) as Respuesta<T>;
const fallo = (mensaje = 'No hay conexión con el servidor.') => ({ tipo: 'INDETERMINADO', mensaje }) as Respuesta<never>;
const rechazo = (codigo = 'NO_ENCONTRADO', mensaje = 'No existe.') => ({ tipo: 'RECHAZADO', codigo, mensaje }) as Respuesta<never>;
const envolver = (el: React.ReactElement) => render(<SafeAreaProvider initialMetrics={METRICAS}><ProveedorTema forzar="light">{el}</ProveedorTema></SafeAreaProvider>);

const cliPat = () => ({ resumen: jest.fn(async () => ok(resumen())) }) as unknown as { resumen: jest.Mock } & ClientePat;
const ficha = (id: string, over: Partial<FichaCuenta> = {}): FichaCuenta => ({
  cuenta_id: id, nombre: id === CTA_2 ? 'Compartida' : 'Corriente', tipo: 'CORRIENTE', naturaleza: 'ACTIVO', moneda: 'EUR', saldo_apertura: '0.00', fecha_apertura: '2027-01-01',
  computa_liquidez: true, computa_patrimonio: true, permite_negativo: false, estado: 'ACTIVA', row_version: 2, banco: { tercero_id: 'b1', nombre: 'Banco X' }, participaciones: [], capacidades: [], ...over,
});
const cuentasCli = (over: Partial<ClienteCuentas> = {}) =>
  ({ fichaCuenta: jest.fn(async (id: string) => ok(ficha(id))), editarCuenta: jest.fn(), opcionesAlta: jest.fn(), altaCuenta: jest.fn(), ...over }) as unknown as ClienteCuentas & { fichaCuenta: jest.Mock };
const caps = (id: string) => ({
  cuenta_id: id, nombre: 'x', estado: 'ACTIVA', row_version: 1, origen_v3: false, sin_configurar: false,
  capacidades: [
    { codigo: 'PAGAR_GASTO', etiqueta: 'Pagar gastos', efecto: '', permitida: true, editable: true },
    { codigo: 'RECIBIR_INGRESO', etiqueta: 'Recibir ingresos', efecto: '', permitida: false, editable: true },
  ],
  otras: [],
});
const cliApi = (over: Record<string, unknown> = {}) =>
  ({
    detalleCapacidades: jest.fn(async (id: string) => ok(caps(id))),
    historialCapacidades: jest.fn(async () => ok({ entradas: [{ cuando: '2026-12-01T10:00:00Z', accion: 'ACTIVAR', capacidad: 'PAGAR_GASTO', etiqueta: 'Pagar gastos', actor_tipo: 'USUARIO', actor_es_owner: true }] })),
    ...over,
  }) as unknown as ClienteApi & { detalleCapacidades: jest.Mock; historialCapacidades: jest.Mock };
const contratos = {} as ClienteContratos;
let n = 0;
const nuevoId = () => `c2000000-0000-4000-8000-${String(++n).padStart(12, '0')}`;
const ahora = () => new Date(2026, 11, 13, 12);
const mov = (id: string, importe: string, concepto: string): MovimientosCuenta['movimientos'][number] => ({
  movimiento_id: id, fecha: '2026-12-10', importe, descripcion: null, clase: 'GASTO', hechos: [{ hecho_id: `h-${id}`, concepto, tipo_hecho: 'GASTO', importe_asignado: importe.replace('-', '') }],
});
const pagina = (pag: number, hay_mas: boolean, movimientos: MovimientosCuenta['movimientos']): MovimientosCuenta => ({ cuenta_id: CTA_1, nombre: 'Corriente', moneda: 'EUR', pagina: pag, limite: 2, hay_mas, movimientos });

const montarFlujo = (extra: Partial<React.ComponentProps<typeof PatrimonioFlujo>> = {}, pat: ClientePat = cliPat()) =>
  envolver(<PatrimonioFlujo pat={pat} cliente={cliApi()} contratos={contratos} nuevoId={nuevoId} ahora={ahora} onGestionar={jest.fn()} {...extra} />);

describe('17w · Cuentas como pantalla', () => {
  test('el Resumen abre la pantalla (no la hoja); la tarjeta va en «No incluidas»', async () => {
    montarFlujo();
    fireEvent.press(await screen.findByTestId('pat-linea-cuentas'));
    expect(await screen.findByTestId('cuentas-pat')).toBeTruthy();
    expect(screen.queryByTestId('hoja-cuentas')).toBeNull();
    const lista = await screen.findByTestId('cuentas-pat-lista');
    expect(within(lista).getByTestId(`cuenta-${CTA_1}`)).toBeTruthy();
    expect(within(screen.getByTestId('cuentas-pat-no-incluidas')).getByTestId(`cuenta-${TARJETA}`)).toBeTruthy();
    expect(screen.getByTestId(`cuenta-${TARJETA}-cifra-texto`)).toHaveTextContent('No incluida');
    expect(screen.getByTestId('cuentas-pat-total-texto')).toHaveTextContent('12.000,00 €');
  });
  test('la compartida dice qué parte es tuya y el saldo entero; cambiar a Total cambia la cifra', async () => {
    const pat = cliPat();
    const onBase = jest.fn();
    envolver(<CuentasPatScreen pat={pat} hoy={HOY} base="MI_PARTE" onBase={onBase} onAtras={jest.fn()} onAbrir={jest.fn()} />);
    expect(await screen.findByTestId(`cuenta-${CTA_2}`)).toHaveTextContent('50 % tuya · saldo 4.000,00 €', { exact: false });
    expect(screen.getByTestId(`cuenta-${CTA_2}-cifra-texto`)).toHaveTextContent('2.000,00 €');
    fireEvent.press(screen.getByTestId('cuentas-pat-base-TOTAL'));
    expect(onBase).toHaveBeenCalledWith('TOTAL');
  });
  test('error de carga: reintento', async () => {
    const pat = { resumen: jest.fn().mockResolvedValueOnce(fallo()).mockResolvedValueOnce(ok(resumen())) } as unknown as ClientePat;
    envolver(<CuentasPatScreen pat={pat} hoy={HOY} base="MI_PARTE" onBase={jest.fn()} onAtras={jest.fn()} onAbrir={jest.fn()} />);
    fireEvent.press(await screen.findByTestId('cuentas-pat-error'));
    expect(await screen.findByTestId('cuentas-pat-lista')).toBeTruthy();
  });
  test('una fila abre su ficha y «Cuentas» vuelve a la lista', async () => {
    montarFlujo();
    fireEvent.press(await screen.findByTestId('pat-linea-cuentas'));
    fireEvent.press(await screen.findByTestId(`cuenta-${CTA_1}`));
    expect(await screen.findByTestId('cuenta-ficha')).toBeTruthy();
    fireEvent.press(screen.getByTestId('cuenta-ficha-atras'));
    expect(await screen.findByTestId('cuentas-pat')).toBeTruthy();
  });
});

describe('17w · ficha: pestañas y Resumen', () => {
  const montar = (id: string, extra: Partial<React.ComponentProps<typeof FichaCuentaPatScreen>> = {}) => {
    const pat = cliPat();
    const api = cliApi();
    envolver(<FichaCuentaPatScreen pat={pat} cliente={api} contratos={contratos} nuevoId={nuevoId} hoy={HOY} id={id} nombre="Nombre previo" baseInicial="MI_PARTE" onAtras={jest.fn()} {...extra} />);
    return { pat, api };
  };
  test('tres pestañas: Resumen, Movimientos y Más (Evolución queda fuera)', async () => {
    montar(CTA_1);
    await screen.findByTestId('cuenta-ficha-principal');
    expect(screen.getByTestId('cuenta-ficha-pestana-RESUMEN')).toBeTruthy();
    expect(screen.getByTestId('cuenta-ficha-pestana-MOVIMIENTOS')).toBeTruthy();
    expect(screen.getByTestId('cuenta-ficha-pestana-MAS')).toBeTruthy();
    expect(screen.queryByTestId('cuenta-ficha-pestana-EVOLUCION')).toBeNull();
  });
  test('cuenta toda tuya: saldo registrado, sin selector Mi parte / Total ni fila de mi parte', async () => {
    montar(CTA_1);
    expect(await screen.findByTestId('cuenta-ficha-principal-texto')).toHaveTextContent('10.000,00 €');
    expect(screen.queryByTestId('cuenta-ficha-base-TOTAL')).toBeNull();
    expect(screen.queryByTestId('cuenta-ficha-mi-parte')).toBeNull();
    expect(screen.getByTestId('cuenta-ficha-titular-valor')).toHaveTextContent('Solo tuya');
  });
  test('cuenta compartida: 100 %, mi parte con su porcentaje, titularidad y participación; Total cambia la principal', async () => {
    montar(CTA_2);
    expect(await screen.findByTestId('cuenta-ficha-principal-texto')).toHaveTextContent('2.000,00 €');
    expect(screen.getByTestId('cuenta-ficha-total-cifra-texto')).toHaveTextContent('4.000,00 €');
    expect(screen.getByTestId('cuenta-ficha-mi-parte')).toHaveTextContent('Mi parte (50 %)', { exact: false });
    expect(screen.getByTestId('cuenta-ficha-titular-valor')).toHaveTextContent('Compartida');
    expect(screen.getByTestId('cuenta-ficha-participacion-valor')).toHaveTextContent('50 %');
    fireEvent.press(screen.getByTestId('cuenta-ficha-base-TOTAL'));
    expect(screen.getByTestId('cuenta-ficha-principal-texto')).toHaveTextContent('4.000,00 €');
  });
  test('tarjeta de crédito: misma ficha, Deuda y Disponible «Más adelante» (no se inventan)', async () => {
    montar(TARJETA);
    const t = await screen.findByTestId('cuenta-ficha-tarjeta');
    expect(within(t).getByTestId('cuenta-ficha-deuda-cifra-texto')).toHaveTextContent('Más adelante');
    expect(within(t).getByTestId('cuenta-ficha-disponible-cifra-texto')).toHaveTextContent('Más adelante');
    expect(screen.queryByTestId('cuenta-ficha-principal')).toBeNull();
  });
  test('con la ficha del servidor: subtítulo con tipo y banco, y «Computa en…»', async () => {
    montar(CTA_2, { cuentas: cuentasCli() });
    expect(await screen.findByTestId('cuenta-ficha-subtitulo')).toHaveTextContent('Cuenta corriente · Banco X');
    expect(await screen.findByTestId('cuenta-ficha-liquidez-valor')).toHaveTextContent('Sí');
    expect(screen.getByTestId('cuenta-ficha-patrimonio-valor')).toHaveTextContent('Sí');
  });
  test('una cuenta que ya no aparece en el resumen lo dice', async () => {
    montar('inexistente');
    expect(await screen.findByTestId('cuenta-ficha-no-encontrada')).toBeTruthy();
  });
});

describe('17w · ficha: Movimientos', () => {
  const montar = (movimientos?: React.ComponentProps<typeof FichaCuentaPatScreen>['movimientos']) => {
    envolver(<FichaCuentaPatScreen pat={cliPat()} cliente={cliApi()} contratos={contratos} nuevoId={nuevoId} hoy={HOY} id={CTA_1} nombre="Corriente" baseInicial="MI_PARTE" onAtras={jest.fn()} movimientos={movimientos} />);
  };
  test('lista firmada, con página siguiente y anterior', async () => {
    const cargar = jest.fn(async (_id: string, pag: number) => ok(pag === 0 ? pagina(0, true, [mov('m1', '-82.40', 'Supermercado'), mov('m2', '2450.00', 'Nómina')]) : pagina(1, false, [mov('m3', '-12.35', 'Cuota')])));
    montar(cargar);
    fireEvent.press(await screen.findByTestId('cuenta-ficha-pestana-MOVIMIENTOS'));
    expect(await screen.findByTestId('cuenta-mov-m1-importe')).toHaveTextContent('−82,40 €');
    expect(screen.getByTestId('cuenta-mov-m2-importe')).toHaveTextContent('+2.450,00 €');
    expect(cargar).toHaveBeenCalledWith(CTA_1, 0);
    expect(screen.queryByTestId('cuenta-movs-anteriores')).toBeNull();
    fireEvent.press(screen.getByTestId('cuenta-movs-siguientes'));
    expect(await screen.findByTestId('cuenta-mov-m3')).toBeTruthy();
    expect(cargar).toHaveBeenCalledWith(CTA_1, 1);
    expect(screen.queryByTestId('cuenta-movs-siguientes')).toBeNull();
    fireEvent.press(screen.getByTestId('cuenta-movs-anteriores'));
    expect(await screen.findByTestId('cuenta-mov-m1')).toBeTruthy();
  });
  test('sin movimientos: lo dice; con error: aviso y reintento', async () => {
    const cargar = jest.fn().mockResolvedValueOnce(fallo()).mockResolvedValueOnce(ok(pagina(0, false, [])));
    montar(cargar);
    fireEvent.press(await screen.findByTestId('cuenta-ficha-pestana-MOVIMIENTOS'));
    fireEvent.press(await screen.findByTestId('cuenta-movs-error'));
    expect(await screen.findByTestId('cuenta-movs-vacio')).toHaveTextContent('Esta cuenta no tiene movimientos.');
  });
  test('sin lector de movimientos no se inventa nada', async () => {
    montar(undefined);
    fireEvent.press(await screen.findByTestId('cuenta-ficha-pestana-MOVIMIENTOS'));
    expect(await screen.findByTestId('cuenta-movs-no-disponible')).toBeTruthy();
  });
});

describe('17w · ficha: Más', () => {
  const montar = (cuentas?: ClienteCuentas, api = cliApi(), extra: Partial<React.ComponentProps<typeof FichaCuentaPatScreen>> = {}) => {
    envolver(<FichaCuentaPatScreen pat={cliPat()} cliente={api} contratos={contratos} cuentas={cuentas} nuevoId={nuevoId} hoy={HOY} id={CTA_2} nombre="Compartida" baseInicial="MI_PARTE" onAtras={jest.fn()} {...extra} />);
    return api;
  };
  test('participación de solo lectura y capacidades con Sí / No', async () => {
    const api = montar(cuentasCli());
    fireEvent.press(await screen.findByTestId('cuenta-ficha-pestana-MAS'));
    expect(await screen.findByTestId('cuenta-mas-participacion-valor')).toHaveTextContent('50 %');
    expect(await screen.findByTestId('cuenta-mas-cap-PAGAR_GASTO-valor')).toHaveTextContent('Sí');
    expect(screen.getByTestId('cuenta-mas-cap-RECIBIR_INGRESO-valor')).toHaveTextContent('No');
    expect(api.detalleCapacidades).toHaveBeenCalledWith(CTA_2);
  });
  test('lo que llegará más adelante se dice (Ajustar saldo, Cerrar cuenta, Notas, participación)', async () => {
    montar(cuentasCli());
    fireEvent.press(await screen.findByTestId('cuenta-ficha-pestana-MAS'));
    expect(screen.getByTestId('cuenta-mas-tren2')).toHaveTextContent('Ajustar saldo, Cerrar cuenta, Notas', { exact: false });
    expect(screen.queryByText('Cerrar cuenta')).toBeNull();
    expect(screen.queryByText('Ajustar saldo')).toBeNull();
  });
  test('«Editar nombre y banco» solo con la ficha ACTIVA del servidor', async () => {
    montar(cuentasCli());
    fireEvent.press(await screen.findByTestId('cuenta-ficha-pestana-MAS'));
    expect(await screen.findByTestId('cuenta-mas-editar')).toBeTruthy();
  });
  test('con el servidor sin la ruta (rechazo) o sin cliente: se ve la ficha y se dice que editar no está disponible', async () => {
    montar(cuentasCli({ fichaCuenta: jest.fn(async () => rechazo()) } as never));
    fireEvent.press(await screen.findByTestId('cuenta-ficha-pestana-MAS'));
    expect(await screen.findByTestId('cuenta-mas-editar-no')).toBeTruthy();
    expect(screen.queryByTestId('cuenta-mas-editar')).toBeNull();
  });
  test('una cuenta cerrada se ve pero no se edita', async () => {
    montar(cuentasCli({ fichaCuenta: jest.fn(async (id: string) => ok(ficha(id, { estado: 'CERRADA' }))) } as never));
    fireEvent.press(await screen.findByTestId('cuenta-ficha-pestana-MAS'));
    await waitFor(() => expect(screen.getByTestId('cuenta-mas-editar-no')).toBeTruthy());
    expect(screen.queryByTestId('cuenta-mas-editar')).toBeNull();
  });
  test('editar abre la pantalla de edición (oculta la barra) y cancelar vuelve a la ficha', async () => {
    const onInmersiva = jest.fn();
    montar(cuentasCli(), cliApi(), { onInmersiva });
    fireEvent.press(await screen.findByTestId('cuenta-ficha-pestana-MAS'));
    fireEvent.press(await screen.findByTestId('cuenta-mas-editar'));
    expect(await screen.findByTestId('cuenta-editar')).toBeTruthy();
    expect(onInmersiva).toHaveBeenLastCalledWith(true);
    fireEvent.press(screen.getByTestId('cuenta-editar-cancelar'));
    expect(await screen.findByTestId('cuenta-ficha')).toBeTruthy();
    expect(onInmersiva).toHaveBeenLastCalledWith(false);
  });
  test('el historial de cambios abre una lista y vuelve a la ficha', async () => {
    const api = montar(cuentasCli());
    fireEvent.press(await screen.findByTestId('cuenta-ficha-pestana-MAS'));
    fireEvent.press(await screen.findByTestId('cuenta-mas-historial'));
    expect(await screen.findByTestId('cuenta-historial-lista')).toBeTruthy();
    expect(api.historialCapacidades).toHaveBeenCalledWith(CTA_2);
    fireEvent.press(screen.getByTestId('cuenta-historial-atras'));
    expect(await screen.findByTestId('cuenta-ficha')).toBeTruthy();
  });
  test('historial vacío o con error se dice', async () => {
    montar(cuentasCli(), cliApi({ historialCapacidades: jest.fn().mockResolvedValueOnce(fallo()).mockResolvedValueOnce(ok({ entradas: [] })) }));
    fireEvent.press(await screen.findByTestId('cuenta-ficha-pestana-MAS'));
    fireEvent.press(await screen.findByTestId('cuenta-mas-historial'));
    fireEvent.press(await screen.findByTestId('cuenta-historial-error'));
    expect(await screen.findByTestId('cuenta-historial-vacio')).toBeTruthy();
  });
});

describe('17w · cableado desde Patrimonio (PropiedadesScreen)', () => {
  const montar = () => {
    const propiedades = { listarPropiedades: jest.fn(async () => ok({ propiedades: [] })), leerPropiedad: jest.fn() } as unknown as ClientePropiedades;
    const cuentas = cuentasCli();
    const patrimonioB3 = { movimientosCuenta: jest.fn(async (_id: string, pag: number) => ok(pagina(pag, false, [mov('w1', '-5.00', 'Café')]))) } as never;
    const cliente = { ...cliApi(), listarTerceros: jest.fn(async () => ok({ terceros: [] })) } as unknown as ClienteApi;
    const onInmersiva = jest.fn();
    envolver(<PropiedadesScreen cliente={cliente} propiedades={propiedades} nuevoId={nuevoId} ahora={ahora} onInmersiva={onInmersiva} patrimonio={{ leerCoste: jest.fn() } as never}
      patrimonioB3={patrimonioB3} contratos={contratos} pat={cliPat()} cuentas={cuentas} />);
    return { cuentas, patrimonioB3: patrimonioB3 as unknown as { movimientosCuenta: jest.Mock }, onInmersiva };
  };
  test('la ficha de cuenta lee la ficha del cliente de cuentas y los movimientos del cliente de patrimonio', async () => {
    const { cuentas, patrimonioB3 } = montar();
    fireEvent.press(await screen.findByTestId('pat-linea-cuentas'));
    fireEvent.press(await screen.findByTestId(`cuenta-${CTA_1}`));
    await waitFor(() => expect(cuentas.fichaCuenta).toHaveBeenCalledWith(CTA_1));
    fireEvent.press(await screen.findByTestId('cuenta-ficha-pestana-MOVIMIENTOS'));
    expect(await screen.findByTestId('cuenta-mov-w1-importe')).toHaveTextContent('−5,00 €');
    expect(patrimonioB3.movimientosCuenta).toHaveBeenCalledWith(CTA_1, 0);
  });
  test('editar una cuenta avisa a la app para ocultar la barra inferior', async () => {
    const { onInmersiva } = montar();
    fireEvent.press(await screen.findByTestId('pat-linea-cuentas'));
    fireEvent.press(await screen.findByTestId(`cuenta-${CTA_1}`));
    fireEvent.press(await screen.findByTestId('cuenta-ficha-pestana-MAS'));
    fireEvent.press(await screen.findByTestId('cuenta-mas-editar'));
    await screen.findByTestId('cuenta-editar');
    expect(onInmersiva).toHaveBeenCalledWith(true);
  });
});
