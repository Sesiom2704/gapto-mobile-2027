// ============================================================
// GAPTO MOBILE 2027
// Fichero: cli_17w_dominio.test.ts
// Ruta: mobile/__tests__/cli_17w_dominio.test.ts
// Descripción: Lógica pura de «Cuentas» como pantalla y de la ficha de cuenta (src/domain/cuentas_vista.ts; decisiones 17w y 17at). Cada guarda tiene aquí la prueba que mata su mutante en scripts/dev/mutantes_cli.py: la tarjeta sale aparte («No incluidas»), la cuenta sin saldo es «—» y no 0, el saldo de una cuenta compartida dice la parte y el 100 %, la tarjeta no inventa Deuda ni Disponible, solo se edita una cuenta activa y las pestañas de la v1 son tres (sin Evolución). Datos sintéticos.
// Versión: 0.1.0 (F06 1221 CLI · decisiones 17w y 17at, regla 17ao)
// ============================================================

import type { FichaCuenta } from '../src/api/cuentas';
import type { ComponentePat, NetoPat } from '../src/api/patrimonio_pat';
import {
  cifraCuentas, componenteCuenta, esCompartida, filasCuentas, NOMBRE_TIPO_CUENTA, notaCuenta, PESTANAS_CUENTA, puedeEditar, resumenCuenta, subtituloCuenta, textoSiNo,
} from '../src/domain/cuentas_vista';

const k = (x: Partial<ComponentePat> & Pick<ComponentePat, 'id' | 'nombre' | 'estado'>): ComponentePat => ({
  tipo: 'CUENTA', moneda: 'EUR', total: null, mi_parte: null, porcentaje_propio: '100.0000', motivos: [], ...x,
});
const PRINCIPAL = k({ id: 'c1', nombre: 'Cuenta principal', estado: 'CONOCIDO', total: '8420.00', mi_parte: '8420.00' });
const CONJUNTA = k({ id: 'c2', nombre: 'Cuenta conjunta', estado: 'CONOCIDO', total: '12000.00', mi_parte: '6000.00', porcentaje_propio: '50.0000' });
const VIAJE = k({ id: 'c3', nombre: 'Cuenta viaje', estado: 'DESCONOCIDO', motivos: ['SALDO_APERTURA_DESCONOCIDO'] });
const VISA = k({ id: 'c4', nombre: 'Visa', estado: 'MAS_ADELANTE', motivos: ['TARJETA_FUERA_HASTA_F07'] });
const ag = (importe: string) => ({ estado: 'CONOCIDO' as const, importe, motivos: [], faltan: [], no_incluidos: [] });
const neto = (): NetoPat => ({
  fecha: '2026-12-20', hoy: '2026-12-20', reglas: 'x', moneda: 'EUR', componentes: [PRINCIPAL, CONJUNTA, VIAJE, VISA],
  bases: {
    MI_PARTE: { neto: ag('0'), propiedades: ag('0'), cuentas: ag('14420.00'), deudas: ag('0'), posiciones: ag('0') },
    TOTAL: { neto: ag('0'), propiedades: ag('0'), cuentas: ag('20420.00'), deudas: ag('0'), posiciones: ag('0') },
  },
});
const ficha = (over: Partial<FichaCuenta> = {}): FichaCuenta => ({
  cuenta_id: 'c2', nombre: 'Cuenta conjunta', tipo: 'CORRIENTE', naturaleza: 'ACTIVO', moneda: 'EUR', saldo_apertura: '0.00', fecha_apertura: '2027-01-01', computa_liquidez: true,
  computa_patrimonio: true, permite_negativo: false, estado: 'ACTIVA', row_version: 3, banco: { tercero_id: 'b1', nombre: 'Banco X' }, participaciones: [], capacidades: [], ...over,
});

describe('17w · lista de cuentas', () => {
  test('la tarjeta sale aparte como «No incluida» y no suma; las demás suman', () => {
    const { incluidas, noIncluidas } = filasCuentas(neto(), 'MI_PARTE');
    expect(incluidas.map((f) => f.id)).toEqual(['c1', 'c2', 'c3']);
    expect(noIncluidas.map((f) => f.id)).toEqual(['c4']);
    expect(noIncluidas[0].cifra.texto).toBe('No incluida');
    expect(noIncluidas[0].incluida).toBe(false);
  });
  test('una cuenta sin saldo inicial es «—» con su causa, nunca 0,00 €', () => {
    const f = filasCuentas(neto(), 'MI_PARTE').incluidas.find((x) => x.id === 'c3');
    expect(f?.cifra.texto).toBe('—');
    expect(f?.cifra.etiqueta).toBe('sin dato');
    expect(f?.cifra.causa).toBe('Falta el saldo inicial.');
  });
  test('Mi parte lee la parte y Total el 100 %', () => {
    expect(filasCuentas(neto(), 'MI_PARTE').incluidas[1].cifra.texto).toBe('6.000,00 €');
    expect(filasCuentas(neto(), 'TOTAL').incluidas[1].cifra.texto).toBe('12.000,00 €');
  });
  test('la nota de una compartida dice la parte tuya y, mirando Mi parte, el saldo entero', () => {
    expect(esCompartida(CONJUNTA)).toBe(true);
    expect(esCompartida(PRINCIPAL)).toBe(false);
    expect(notaCuenta(CONJUNTA, 'MI_PARTE')).toBe('50 % tuya · saldo 12.000,00 €');
    expect(notaCuenta(CONJUNTA, 'TOTAL')).toBe('50 % tuya');
    expect(notaCuenta(PRINCIPAL, 'MI_PARTE')).toBeNull();
  });
  test('la cabecera es lo que suman las cuentas en la base elegida', () => {
    expect(cifraCuentas(neto(), 'MI_PARTE').texto).toBe('14.420,00 €');
    expect(cifraCuentas(neto(), 'TOTAL').texto).toBe('20.420,00 €');
  });
  test('se encuentra el componente por id y solo si es una cuenta', () => {
    expect(componenteCuenta(neto(), 'c2')?.nombre).toBe('Cuenta conjunta');
    expect(componenteCuenta(neto(), 'nada')).toBeNull();
  });
});

describe('17w · ficha: Resumen', () => {
  test('cuenta compartida: saldo registrado 100 %, mi parte con su porcentaje y selector Mi parte / Total', () => {
    const r = resumenCuenta(CONJUNTA, 'MI_PARTE');
    expect(r.selectorBase).toBe(true);
    expect(r.total.texto).toBe('12.000,00 €');
    expect(r.miParte?.texto).toBe('6.000,00 €');
    expect(r.tituloMiParte).toBe('Mi parte (50 %)');
    expect(r.principal.texto).toBe('6.000,00 €');
    expect(resumenCuenta(CONJUNTA, 'TOTAL').principal.texto).toBe('12.000,00 €');
    expect(r.titularidad).toBe('Compartida');
    expect(r.participacion).toBe('50 %');
  });
  test('cuenta toda tuya: sin selector, sin fila de mi parte, base siempre Mi parte', () => {
    const r = resumenCuenta(PRINCIPAL, 'TOTAL');
    expect(r.selectorBase).toBe(false);
    expect(r.miParte).toBeNull();
    expect(r.principal.texto).toBe('8.420,00 €');
    expect(r.titularidad).toBe('Solo tuya');
  });
  test('tarjeta de crédito: misma ficha, sin inventar la deuda (Más adelante con su causa)', () => {
    const r = resumenCuenta(VISA, 'MI_PARTE');
    expect(r.tarjeta).toBe(true);
    expect(r.causaTarjeta).toBe('Las tarjetas aún no se suman: llegarán más adelante.');
    expect(resumenCuenta(PRINCIPAL, 'MI_PARTE').tarjeta).toBe(false);
  });
  test('participación desconocida: titularidad «—», nunca «Solo tuya»', () => {
    const r = resumenCuenta({ ...PRINCIPAL, porcentaje_propio: null }, 'MI_PARTE');
    expect(r.titularidad).toBe('—');
    expect(r.participacion).toBeNull();
  });
});

describe('17w · ficha: pestañas y edición', () => {
  test('v1: Resumen, Movimientos y Más; Evolución queda fuera (17at P1)', () => {
    expect(PESTANAS_CUENTA.map((p) => p.valor)).toEqual(['RESUMEN', 'MOVIMIENTOS', 'MAS']);
  });
  test('solo se edita una cuenta ACTIVA con ficha leída', () => {
    expect(puedeEditar(ficha())).toBe(true);
    expect(puedeEditar(ficha({ estado: 'CERRADA' }))).toBe(false);
    expect(puedeEditar(ficha({ estado: 'DESHABILITADA' }))).toBe(false);
    expect(puedeEditar(null)).toBe(false);
  });
  test('el subtítulo dice tipo y banco; sin ficha, nada', () => {
    expect(subtituloCuenta(ficha())).toBe('Cuenta corriente · Banco X');
    expect(subtituloCuenta(ficha({ tipo: 'EFECTIVO', banco: null }))).toBe('Dinero en efectivo');
    expect(subtituloCuenta(null)).toBeNull();
    expect(NOMBRE_TIPO_CUENTA.CREDITO).toBe('Tarjeta de crédito');
  });
  test('Sí / No', () => {
    expect(textoSiNo(true)).toBe('Sí');
    expect(textoSiNo(false)).toBe('No');
  });
});
