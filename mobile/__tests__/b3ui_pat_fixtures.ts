// ============================================================
// GAPTO MOBILE 2027
// Fichero: b3ui_pat_fixtures.ts
// Ruta: mobile/__tests__/b3ui_pat_fixtures.ts
// Descripción: Escena SINTÉTICA de B3-UI (sin datos V3): tres viviendas (ALFA 100 % tuya; BETA 50 % con Otra Persona; GAMMA sin valoración), cuentas (una compartida al 50 % y una tarjeta «no incluida»), posiciones con un cotitular, tres deudas (hipoteca de BETA al 50 %, préstamo personal 100 % tuyo y una con saldo inicial desconocido) y una terminada, series con un mes sin dato. Los JSON imitan la salida de `backend/app/patrimonio/vistas/*.py` (C-03: el neto PARCIAL es el subtotal de lo conocido). La misma escena sirve de guion para la prueba futura en el iPhone (evidencia_b3ui\laboratorio).
// Versión: 0.1.0 (F06 TU-F06 B3-UI, rama b3-ui-pat; mandato de auditoría y B3-UI v1.0, PARTE 2; decisión 13g)
// Versión: 0.2.0 (F06 S-AUD-1 fase 2 · B3 · O-E4-01; decisión 13p-3): L-PAT-F sin `ocultas` y con la causa genérica SALDOS_NO_EXPUESTOS (DTO del servidor).
// ============================================================

import type {
  AgregadoPat,
  BasePat,
  ComponentePat,
  DeudaPat,
  FichaDeudaPat,
  ListaDeudasPat,
  NetoPat,
  ResumenPat,
  SeriePat,
  SumaPat,
} from '../src/api/patrimonio_pat';

export const HOY = '2026-12-13';
export const ALFA = 'b3000000-0000-4000-8000-00000000a1fa';
export const BETA = 'b3000000-0000-4000-8000-00000000be7a';
export const GAMMA = 'b3000000-0000-4000-8000-0000000066aa';
export const CTA_1 = 'b3000000-0000-4000-8000-0000000000c1';
export const CTA_2 = 'b3000000-0000-4000-8000-0000000000c2';
export const TARJETA = 'b3000000-0000-4000-8000-0000000000c3';
export const HIPO = 'b3000000-0000-4000-8000-0000000000d1';
export const PERSONAL = 'b3000000-0000-4000-8000-0000000000d2';
export const SINAPER = 'b3000000-0000-4000-8000-0000000000d3';
export const TERMINADA = 'b3000000-0000-4000-8000-0000000000d4';
export const OTRA = 'b3000000-0000-4000-8000-0000000000e1';
export const CUENTA_NUEVA = 'b3000000-0000-4000-8000-0000000000f1';

const k = (x: Partial<ComponentePat> & Pick<ComponentePat, 'tipo' | 'id' | 'nombre' | 'estado'>): ComponentePat => ({
  moneda: 'EUR', total: null, mi_parte: null, porcentaje_propio: '100.0000', motivos: [], ...x,
});

export const COMPONENTES: ComponentePat[] = [
  k({ tipo: 'PROPIEDAD', id: ALFA, nombre: 'ALFA', estado: 'CONOCIDO', total: '200000.00', mi_parte: '200000.00', detalle: { fecha_valoracion: '2026-01-15' } }),
  k({ tipo: 'PROPIEDAD', id: BETA, nombre: 'BETA', estado: 'CONOCIDO', total: '140000.00', mi_parte: '70000.00', porcentaje_propio: '50.0000', detalle: { fecha_valoracion: '2026-04-28' } }),
  k({ tipo: 'PROPIEDAD', id: GAMMA, nombre: 'GAMMA', estado: 'DESCONOCIDO', motivos: ['SIN_VALORACION_DE_MERCADO'] }),
  k({ tipo: 'CUENTA', id: CTA_1, nombre: 'Corriente', estado: 'CONOCIDO', total: '10000.00', mi_parte: '10000.00' }),
  k({ tipo: 'CUENTA', id: CTA_2, nombre: 'Compartida', estado: 'CONOCIDO', total: '4000.00', mi_parte: '2000.00', porcentaje_propio: '50.0000' }),
  k({ tipo: 'CUENTA', id: TARJETA, nombre: 'Tarjeta Visa', estado: 'MAS_ADELANTE', motivos: ['TARJETA_FUERA_HASTA_F07'] }),
  k({ tipo: 'FINANCIACION', id: HIPO, nombre: 'Hipoteca BETA', estado: 'CONOCIDO', total: '-62000.00', mi_parte: '-31000.00', porcentaje_propio: '50.0000' }),
  k({ tipo: 'FINANCIACION', id: PERSONAL, nombre: 'Préstamo personal', estado: 'CONOCIDO', total: '-38800.00', mi_parte: '-38800.00' }),
  k({ tipo: 'FINANCIACION', id: SINAPER, nombre: 'Préstamo sin saldo inicial', estado: 'DESCONOCIDO', motivos: ['SALDO_APERTURA_DESCONOCIDO'] }),
  k({ tipo: 'POSICION', id: 'b3000000-0000-4000-8000-0000000000p1', nombre: 'Otra Persona', estado: 'CONOCIDO', total: '-160.00', mi_parte: '-160.00', detalle: { tipo: 'OBLIGACION_PAGO', contraparte_actor_id: OTRA, eliminada_en_total: true } }),
];

const ag = (estado: AgregadoPat['estado'], importe: string | null, extra: Partial<AgregadoPat> = {}): AgregadoPat => ({
  estado, importe, motivos: [], faltan: [], no_incluidos: [], ...(estado === 'PARCIAL' ? { rotulo: 'SUBTOTAL_CONOCIDO' as const } : {}), ...extra,
});
const tarjeta = COMPONENTES.filter((x) => x.estado === 'MAS_ADELANTE');
const faltan = [
  { tipo: 'PROPIEDAD', id: GAMMA, nombre: 'GAMMA', motivos: ['SIN_VALORACION_DE_MERCADO'] },
  { tipo: 'FINANCIACION', id: SINAPER, nombre: 'Préstamo sin saldo inicial', motivos: ['SALDO_APERTURA_DESCONOCIDO'] },
];
const motivosNeto = ['SALDO_APERTURA_DESCONOCIDO', 'SIN_VALORACION_DE_MERCADO'];

/** Mi parte: 200.000 + 70.000 + 10.000 + 2.000 − 31.000 − 38.800 − 160 = 212.040. Total: 200.000 + 140.000 + 14.000 − 100.800 = 253.200 (la posición se anula). */
export function neto(opc: { completo?: boolean } = {}): NetoPat {
  const p = opc.completo ? 'CONOCIDO' : 'PARCIAL';
  const base = (b: BasePat) => ({
    neto: ag(p, b === 'MI_PARTE' ? '212040.00' : '253200.00', opc.completo ? { no_incluidos: tarjeta } : { motivos: motivosNeto, faltan, no_incluidos: tarjeta }),
    propiedades: ag(p, b === 'MI_PARTE' ? '270000.00' : '340000.00', opc.completo ? {} : { motivos: ['SIN_VALORACION_DE_MERCADO'], faltan: [faltan[0]] }),
    cuentas: ag('CONOCIDO', b === 'MI_PARTE' ? '12000.00' : '14000.00', { no_incluidos: tarjeta }),
    deudas: ag(p, b === 'MI_PARTE' ? '-69800.00' : '-100800.00', opc.completo ? {} : { motivos: ['SALDO_APERTURA_DESCONOCIDO'], faltan: [faltan[1]] }),
    posiciones: b === 'MI_PARTE' ? ag('CONOCIDO', '-160.00') : ag('NO_APLICA', null, { motivos: ['SIN_COMPONENTES'] }),
  });
  return {
    fecha: HOY, hoy: HOY, reglas: 'PAT-A v0.1.0', moneda: 'EUR', bases: { MI_PARTE: base('MI_PARTE'), TOTAL: base('TOTAL') },
    componentes: opc.completo ? COMPONENTES.filter((x) => x.id !== GAMMA && x.id !== SINAPER) : COMPONENTES, deduplicadas: [],
  };
}

const s = (estado: SumaPat['total']['estado'], total: string | null, mi: string | null, estadoMi = estado, motivos: string[] = []): SumaPat => ({
  total: { estado, importe: total, motivos }, mi_parte: { estado: estadoMi, importe: mi, motivos },
});

export function resumen(opc: { completo?: boolean; desde?: string; hasta?: string } = {}): ResumenPat {
  return {
    hoy: HOY,
    neto: neto(opc),
    te_deben: {
      hoy: HOY, moneda: 'EUR', reglas: 'PAT-A v0.1.0', exhaustivo: false, motivos_no_exhaustivo: ['SALDOS_NO_EXPUESTOS'],
      te_deben: { MI_PARTE: ag('NO_APLICA', null, { motivos: ['SIN_COMPONENTES'] }), TOTAL: ag('NO_APLICA', null, { motivos: ['SIN_COMPONENTES'] }) },
      debes: { MI_PARTE: ag('CONOCIDO', '-160.00'), TOTAL: ag('NO_APLICA', null, { motivos: ['SIN_COMPONENTES'] }) },
      contrapartes: [{
        actor_id: OTRA, nombre: 'Otra Persona',
        te_debe: { MI_PARTE: ag('NO_APLICA', null), TOTAL: ag('NO_APLICA', null) },
        debes: { MI_PARTE: ag('CONOCIDO', '-160.00'), TOTAL: ag('NO_APLICA', null) },
        posiciones: [],
      }],
      deduplicadas: [],
    },
    flujos: {
      desde: opc.desde ?? '2025-12-14', hasta_exclusiva: opc.hasta ?? '2026-12-14', hoy: HOY, rotulos: [], reglas: 'PAT-B v0.1.0', moneda: 'EUR', estado: 'CONOCIDO',
      viviendas: [
        { propiedad_id: ALFA, nombre: 'ALFA', rentas: s('CONOCIDO', '9000.00', '9000.00'), gastos_operativos: s('CONOCIDO', '1000.00', '1000.00'),
          costes_ligados_a_prestamos: s('CONOCIDO', '0.00', '0.00'), noi: s('CONOCIDO', '8000.00', '8000.00') },
        { propiedad_id: BETA, nombre: 'BETA', rentas: s('CONOCIDO', '4000.00', '2000.00'), gastos_operativos: s('CONOCIDO', '1200.00', '600.00'),
          costes_ligados_a_prestamos: s('CONOCIDO', '1500.00', '750.00'), noi: s('CONOCIDO', '2800.00', '1400.00') },
        { propiedad_id: GAMMA, nombre: 'GAMMA', rentas: s('CONOCIDO', '3000.00', null, 'DESCONOCIDO', ['ATRIBUCION_NO_DISPONIBLE']),
          gastos_operativos: s('CONOCIDO', '0.00', '0.00'), costes_ligados_a_prestamos: s('CONOCIDO', '0.00', '0.00'),
          noi: s('CONOCIDO', '3000.00', null, 'DESCONOCIDO', ['ATRIBUCION_NO_DISPONIBLE']) },
      ],
      agregado: null, sin_imputar: [],
    },
    ocupacion: {
      desde: '2025-12-14', hasta_exclusiva: '2026-12-14', hoy: HOY, rotulos: [], estado: 'CONOCIDO',
      viviendas: [
        { propiedad_id: ALFA, nombre: 'ALFA', estado: 'CONOCIDO', valor: '100.00', motivos: [], dias_ocupados: 365, dias_disponibles: 365, dias_sin_confirmar: 0, habitaciones: null, por_habitaciones: false },
        { propiedad_id: BETA, nombre: 'BETA', estado: 'PARCIAL', valor: '62.50', motivos: ['DIAS_SIN_CONFIRMAR_TRAS_FIN_PREVISTO'], dias_ocupados: 912, dias_disponibles: 1460, dias_sin_confirmar: 30, habitaciones: 4, por_habitaciones: true },
      ],
    },
  };
}

/** Serie de 3 meses con un hueco en noviembre (DESCONOCIDO, sin importe). */
export function serie(): SeriePat {
  const punto = (mes: string, mi: string | null, total: string | null, estado: AgregadoPat['estado'] = 'CONOCIDO') => ({
    mes, fecha_stock: `${mes}-28`,
    neto: { MI_PARTE: ag(estado, mi, estado === 'DESCONOCIDO' ? { motivos: ['ANTES_DEL_INICIO_DEL_LEDGER'] } : {}), TOTAL: ag(estado, total) },
    noi: s(estado === 'DESCONOCIDO' ? 'DESCONOCIDO' : 'CONOCIDO', estado === 'DESCONOCIDO' ? null : '900.00', estado === 'DESCONOCIDO' ? null : '700.00'),
  });
  return {
    naturaleza: 'SERIE_CALCULADA', reglas: 'PAT-A v0.1.0; PAT-B v0.1.0', hoy: HOY, desde: '2026-10-01', hasta: HOY, moneda: 'EUR',
    puntos: [punto('2026-10', '210000.00', '250000.00'), punto('2026-11', null, null, 'DESCONOCIDO'), punto('2026-12', '212040.00', '253200.00')],
  };
}

const deuda = (x: Partial<DeudaPat> & Pick<DeudaPat, 'financiacion_id' | 'nombre'>): DeudaPat => ({
  row_version: 3, tipo_financiacion: 'PRESTAMO', estado: 'ACTIVA', terminada: false, moneda: 'EUR', financiador: null, capital_contratado: null,
  fecha_inicio: '2024-01-01', fecha_fin_prevista: '2050-01-01', porcentaje_propio: '100.0000',
  deuda: { estado: 'CONOCIDO', total: '0.00', motivos: [], mi_parte: { estado: 'CONOCIDO', importe: '0.00', motivos: [] } },
  intereses_12m: { estado: 'CONOCIDO', total: '0.00', motivos: [], mi_parte: { estado: 'CONOCIDO', importe: '0.00', motivos: [] }, pagos: 0, ventana: ['2025-12-13', HOY] },
  vivienda: { estado: 'MAS_ADELANTE', motivo: 'PAT_D_TREN_2' }, ...x,
});

export const D_HIPO = deuda({
  financiacion_id: HIPO, nombre: 'Hipoteca BETA', tipo_financiacion: 'HIPOTECA', porcentaje_propio: '50.0000', capital_contratado: '63000.00',
  financiador: { actor_id: 'b3000000-0000-4000-8000-0000000000aa', tercero_id: 'b3000000-0000-4000-8000-0000000000ab', nombre: 'Banco Ejemplo' },
  fecha_fin_prevista: '2051-05-01',
  deuda: { estado: 'CONOCIDO', total: '62000.00', motivos: [], mi_parte: { estado: 'CONOCIDO', importe: '31000.00', motivos: [] } },
  intereses_12m: { estado: 'CONOCIDO', total: '820.40', motivos: [], mi_parte: { estado: 'CONOCIDO', importe: '410.20', motivos: [] }, pagos: 6, ventana: ['2025-12-13', HOY] },
});
export const D_PERSONAL = deuda({
  financiacion_id: PERSONAL, nombre: 'Préstamo personal', fecha_fin_prevista: '2029-09-01',
  deuda: { estado: 'CONOCIDO', total: '38800.00', motivos: [], mi_parte: { estado: 'CONOCIDO', importe: '38800.00', motivos: [] } },
});
export const D_SINAPER = deuda({
  financiacion_id: SINAPER, nombre: 'Préstamo sin saldo inicial', fecha_fin_prevista: null,
  deuda: { estado: 'DESCONOCIDO', total: null, motivos: ['SALDO_APERTURA_DESCONOCIDO'], mi_parte: { estado: 'DESCONOCIDO', importe: null, motivos: ['SALDO_APERTURA_DESCONOCIDO'] } },
  intereses_12m: { estado: 'DESCONOCIDO', total: null, motivos: ['SEGUIMIENTO_DESCONOCIDO'], mi_parte: null, ventana: ['2025-12-13', HOY] },
});
export const D_TERMINADA = deuda({ financiacion_id: TERMINADA, nombre: 'Préstamo coche', estado: 'CERRADA', terminada: true, fecha_fin_prevista: '2025-03-01' });

export function deudas(): ListaDeudasPat {
  const parcial = (imp: string) => ag('PARCIAL', imp, { motivos: ['SALDO_APERTURA_DESCONOCIDO'], faltan: [faltan[1]] });
  return { hoy: HOY, moneda: 'EUR', total_deuda: { MI_PARTE: parcial('69800.00'), TOTAL: parcial('100800.00') }, financiaciones: [D_HIPO, D_PERSONAL, D_SINAPER], terminadas: [D_TERMINADA] };
}

export function fichaDeuda(d: DeudaPat = D_HIPO): FichaDeudaPat {
  return {
    ...d,
    cuotas: [
      { numero: 6, vencimiento: '2026-11-01', cuota: '275.70', interes: '118.00', capital: '157.70', estado: 'PAGADA', prevision_id: 'p6', cuenta_cargo_id: CTA_2, hecho_pago_id: 'h6' },
      { numero: 7, vencimiento: '2026-12-01', cuota: '275.70', interes: '117.70', capital: '158.00', estado: 'VENCIDA', prevision_id: 'p7', cuenta_cargo_id: CTA_2, hecho_pago_id: null },
      { numero: 8, vencimiento: '2027-01-01', cuota: '275.70', interes: '117.40', capital: '158.30', estado: 'PENDIENTE', prevision_id: 'p8', cuenta_cargo_id: CTA_2, hecho_pago_id: null },
    ],
    actividad: [{ hecho_id: 'h6', fecha: '2026-11-01', concepto: null, importe: '275.70', tipo_hecho: 'GASTO' }],
    mas: {
      banco: d.financiador, nombre: d.nombre, row_version: d.row_version,
      titularidad: d.porcentaje_propio === '50.0000'
        ? [{ actor_id: 'yo', porcentaje: '50.0000', yo: true }, { actor_id: OTRA, porcentaje: '50.0000', yo: false, nombre: 'Otra Persona' }]
        : [{ actor_id: 'yo', porcentaje: '100.0000', yo: true }],
      condiciones: [],
    },
  };
}
