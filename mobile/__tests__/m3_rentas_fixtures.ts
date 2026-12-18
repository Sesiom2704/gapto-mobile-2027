// ============================================================
// GAPTO MOBILE 2027
// Fichero: m3_rentas_fixtures.ts
// Ruta: mobile/__tests__/m3_rentas_fixtures.ts
// Descripción: Datos sintéticos de las pruebas de rentas de F06-04a M3: admisión L-REN-03, renta L-REN-01 (previsiones con su rama de cierre) y tareas L1, con valores de ejemplo de la lámina REN v0.23 (ALLE, FUEN). Sin datos reales.
// Versión: 0.1.0 (F06-04a M3 (mandato 0e9c3045…, contrato v0.4 cc3e8185…))
// Versión: 0.2.0 (F06-04a M3 cola 0912H (mandato 90f4fa28…, AJ-M3-DELTA-02)): `admision()` trae `zona_propietario` por defecto (Europe/Madrid), como el L-REN-03 vigente; sin ella el gesto no cobra (DES-M3-05 caso 7).
// ============================================================

import type { AdmisionCobro, PrevisionRenta, RentaContrato } from '../src/api/rentas';

export const HOY = '2026-12-07';
export const CONTRATO = 'c0000000-0000-4000-8000-000000000001';
export const PREV = 'p0000000-0000-4000-8000-000000000001';
export const CUENTA = 'k0000000-0000-4000-8000-000000000001';

/** Admisión de un cobro directo (fila 7): abierta, sin cobros, vencida, cuenta previa elegible y sin obligaciones. */
export function admision(cambios: Partial<AdmisionCobro> = {}): AdmisionCobro {
  return {
    prevision_id: PREV,
    contrato_id: CONTRATO,
    dia_funcional: HOY,
    admisible: true,
    motivo: null,
    estado: 'ABIERTA',
    cubierto: '0.00',
    queda: '561.00',
    fecha_esperada: '2026-12-01',
    propuesta: { prevision_id: PREV, row_version: 3, importe: '561.00', fecha: HOY, cuenta_id: CUENTA, cuenta_nombre: 'Sabadell' },
    modo_previsto: 'W3',
    obligaciones_previstas: [],
    zona_propietario: 'Europe/Madrid', // L-REN-03 v0.3.0 (DES-M3-05) la envía siempre; sin ella no hay gesto (0912H, caso 7)
    ...cambios,
  };
}

export function prevision(cambios: Partial<PrevisionRenta> = {}): PrevisionRenta {
  return {
    id: PREV,
    row_version: 3,
    estado: 'ABIERTA',
    clave_mes: '2026-12',
    fecha_esperada: '2026-12-01',
    importe_esperado: '561.00',
    cubierto: '0.00',
    queda: '561.00',
    tipo: 'MES',
    rama_cierre: null,
    vencida: true,
    acciones: ['COBRAR', 'NO_COBRADA'],
    ...cambios,
  };
}

export function renta(previsiones: PrevisionRenta[] = [prevision()], cambios: Partial<RentaContrato> = {}): RentaContrato {
  return {
    contrato_id: CONTRATO,
    dia_funcional: HOY,
    estado_renta: 'OK',
    codigo_inconsistencia: null,
    acciones: ['PRORROGAR', 'TERMINAR'],
    regla: { regla_id: 'r1', importe: '561.00', importe_medio_mes: '280.50', categoria_id: null },
    ultima_cuenta_cobro: { cuenta_id: CUENTA, nombre: 'Sabadell' },
    previsiones,
    ...cambios,
  };
}
