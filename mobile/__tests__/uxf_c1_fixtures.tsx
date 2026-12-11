// ============================================================
// GAPTO MOBILE 2027
// Fichero: uxf_c1_fixtures.tsx
// Ruta: mobile/__tests__/uxf_c1_fixtures.tsx
// Descripción: Datos sintéticos y dobles para las pruebas de P11 (UXF C1, contrato v0.9). Los DTO del detalle tienen la forma REAL del servidor del candidato: la cuota (`DetallePrevisionCuota`: las seis acciones genéricas no disponibles con PREVISION_DE_CUOTA y su texto, `pagar_cuota` {disponible, motivo, codigo} y `cuota_ref`), la ordinaria (sin ninguno de los dos) y la renta de M3 (`_ampliar_rentas`: `codigo`/`contrato_id` en la fila y TODAS las claves de `acciones` no disponibles con PREVISION_DE_RENTA). `rentaFrontera` aplica esa MISMA regla de `_ampliar_rentas` a un DTO de cuota: es un DTO de FRONTERA (la regla del servidor lo produciría si una previsión fuese a la vez renta y cuota), no un estado alcanzable con los datos normales, y así se declara en cada prueba que lo usa. Los fixtures marcados «sintético de frontera del cliente» (§20.1 R24a) prueban guardas defensivas. La hipoteca sale de `hipoteca_fixtures` con la titularidad del préstamo (N-30) para que el formulario de pago proponga el reparto.
// Versión: 0.1.0 (F06 TU-F06 B7 · UXF C1 · P11; contrato C1 v0.9, mandato C1 v1.1)
// ============================================================

import { render } from '@testing-library/react-native';
import React from 'react';
import { SafeAreaProvider } from 'react-native-safe-area-context';

import type { AccionPagarCuota, AccionPrevision, ClienteApi, CuotaRef, DetallePrevision, FilaPrevision, Respuesta } from '../src/api/cliente';
import type { Hipoteca } from '../src/api/hipoteca';
import { PrevisionDetalleScreen } from '../src/screens/PrevisionDetalleScreen';
import { ProveedorTema } from '../src/theme/tema';

import { clienteCategoriasStub } from './fixtures_categorias';
import { CTA, FID, hipoteca, YO } from './hipoteca_fixtures';

export { CTA, FID, YO };
export const AHORA = () => new Date(2026, 6, 10, 10, 0, 0); // hoy = 2026-07-10
export const ID = 'cuota-3';
export const OTRA_FID = 'e0000000-0000-4000-8000-0000000000e2';
export const MOTIVO_CUOTA = 'Esta previsión es una cuota de una financiación (hipoteca o préstamo): se paga desde la financiación, no desde aquí.';
export const MOTIVO_RENTA = 'Esta previsión es la renta de un contrato: se cobra o se perdona desde el contrato, no desde aquí.';
export const MOTIVO_TERMINAL = 'Esta previsión ya no está pendiente: aquí solo se consulta.';
export const MOTIVO_SIN_IDENTIDAD = 'No se puede abrir el pago de esta cuota ahora.';
export const MOTIVO_NO_ADMITE = 'Esta hipoteca no admite pagos ahora.';
export const TEXTO_NO_MUEVE = 'Es una previsión: no ha movido dinero.';
export const CONTRATO = 'c0000000-0000-4000-8000-000000000001';

export const ok = <T,>(datos: T) => ({ tipo: 'OK', datos }) as Respuesta<T>;
export const rechazo = (codigo: string, mensaje = '') => ({ tipo: 'RECHAZADO', codigo, mensaje }) as Respuesta<never>;
export const INDET = { tipo: 'INDETERMINADO', mensaje: 'Sin respuesta' } as Respuesta<never>;

const GENERICAS = ['registrar', 'ya_lo_registre', 'omitir', 'swipe', 'dar_por_cubierta', 'reabrir'] as const;

export const PAGAR_DISPONIBLE: AccionPagarCuota = { disponible: true, motivo: null, codigo: null };
export const PAGAR_TERMINAL: AccionPagarCuota = { disponible: false, motivo: MOTIVO_TERMINAL, codigo: 'PREVISION_TERMINAL' };
export const PAGAR_SIN_IDENTIDAD: AccionPagarCuota = { disponible: false, motivo: MOTIVO_SIN_IDENTIDAD, codigo: 'IDENTIDAD_NO_ACREDITADA' };
export const PAGAR_VARIAS: AccionPagarCuota = { disponible: false, motivo: MOTIVO_SIN_IDENTIDAD, codigo: 'VARIAS_HIPOTECAS' };
export const pagarAnterior = (motivo: string): AccionPagarCuota => ({ disponible: false, motivo, codigo: 'CUOTA_ANTERIOR_PENDIENTE' });

export function accionesCuota(pagar: AccionPagarCuota): DetallePrevision['acciones'] {
  const a = Object.fromEntries(GENERICAS.map((k) => [k, { disponible: false, motivo: MOTIVO_CUOTA, codigo: 'PREVISION_DE_CUOTA' }])) as Record<string, AccionPrevision>;
  return { ...a, pagar_cuota: pagar } as DetallePrevision['acciones'];
}
export const ACCIONES_OK: DetallePrevision['acciones'] = {
  registrar: { disponible: true, motivo: null }, ya_lo_registre: { disponible: true, motivo: null }, omitir: { disponible: true, motivo: null },
  swipe: { disponible: true, motivo: null }, dar_por_cubierta: { disponible: false, motivo: 'No está parcialmente cubierta.' },
  reabrir: { disponible: false, motivo: 'Solo se reabre una previsión cerrada.' },
};

export function ref(o: Partial<CuotaRef> = {}): CuotaRef {
  return {
    financiacion_id: FID, numero_cuota: 3, vencimiento_cuota: '2026-06-20', numero_cuotas: 6, propiedad_id: 'p1', financiacion_row_version: 3,
    primera_no_realizada: 3, vencimiento_primera_no_realizada: '2026-06-20', ...o,
  };
}

function filaBase(o: Partial<FilaPrevision> = {}): FilaPrevision {
  return {
    id: ID, row_version: 7, estado: 'ABIERTA', tipo: 'GASTO', naturaleza: 'POR_PAGAR', concepto: 'Cuota 3 hipoteca', tercero: { id: 'banco', nombre: 'Banco Ejemplo' },
    categoria: null, fecha_desde: '2026-06-20', fecha_hasta: '2026-06-20', moneda: 'EUR', importe_esperado: '1000.00', cubierto: '0.00', queda: '1000.00',
    desviacion: null, con_realidad: false, pagos: 0, vencida: true, cuenta_salida: { id: CTA, nombre: 'Cuenta común' }, cuenta_entrada: null, origen: 'REGLA',
    presupuestable: true, ...o,
  };
}

/** Detalle REAL de la previsión de una cuota (variante `DetallePrevisionCuota`). */
export function cuota(o: Partial<DetallePrevision> = {}, pagar: AccionPagarCuota = PAGAR_DISPONIBLE): DetallePrevision {
  return {
    ...filaBase(), estado_derivado: null, vinculos: [], acciones: accionesCuota(pagar), pendiente: '1000.00', recalculable: false, sucesor: null,
    cuota_ref: ref(), ...o,
  };
}
export const vinculo = (hechoId: string) => ({ vinculo_id: `v-${hechoId}`, hecho_id: hechoId, importe_asignado: '1000.00', fecha_hecho: '2026-06-20', concepto: 'Cuota 3', importe_total: '1000.00' });

/** Cuota REALIZADA con realidad activa (vínculo activo del hecho dado). */
export function cuotaPagada(hechoId: string, o: Partial<DetallePrevision> = {}): DetallePrevision {
  return cuota({
    row_version: 8, estado: 'REALIZADA', cubierto: '1000.00', queda: '0.00', con_realidad: true, pagos: 1, pendiente: '0.00', vinculos: [vinculo(hechoId)],
    cuota_ref: ref({ primera_no_realizada: 4, vencimiento_primera_no_realizada: '2026-07-20' }), ...o,
  }, PAGAR_TERMINAL);
}
/** REALIZADA_SIN_REALIDAD_ACTIVA tal como la da el servidor: sin vínculos activos ni realidad. */
export function cuotaSinRealidad(o: Partial<DetallePrevision> = {}): DetallePrevision {
  return cuota({ row_version: 9, estado: 'REALIZADA', estado_derivado: 'REALIZADA_SIN_REALIDAD_ACTIVA', cubierto: '0.00', con_realidad: false, pagos: 0, vinculos: [], ...o }, PAGAR_TERMINAL);
}

/** Previsión ORDINARIA (variante `DetallePrevisionOrdinaria`, byte a byte la de siempre). */
export function ordinaria(o: Partial<DetallePrevision> = {}): DetallePrevision {
  return {
    ...filaBase({ id: 'luz', concepto: 'Electricidad', tercero: { id: 'iber', nombre: 'Iberdrola' }, importe_esperado: '74.00', queda: '74.00', origen: 'V3' }),
    estado_derivado: null, vinculos: [], acciones: ACCIONES_OK, pendiente: '74.00', recalculable: false, sucesor: null, ...o,
  };
}

/** Regla de `_ampliar_rentas` (backend/app/api/app.py, detalle=True): marca de la fila y TODAS las acciones apagadas con su código. */
export function aplicarAmpliarRentas(d: DetallePrevision, contratoId: string | null): DetallePrevision {
  const acciones = Object.fromEntries(Object.keys(d.acciones).map((k) => [k, { disponible: false, motivo: MOTIVO_RENTA, codigo: 'PREVISION_DE_RENTA' }]));
  return { ...d, codigo: 'PREVISION_DE_RENTA', contrato_id: contratoId, acciones: acciones as DetallePrevision['acciones'] };
}
/** Renta REAL de M3: el detalle ordinario (una renta no tiene filas de cuota) con la regla de `_ampliar_rentas`. Sin `pagar_cuota`. */
export function rentaReal(contratoId: string | null = CONTRATO): DetallePrevision {
  return aplicarAmpliarRentas(ordinaria({ id: 'renta-dic', tipo: 'INGRESO', naturaleza: null, concepto: 'Renta ALLE · diciembre', cuenta_salida: null,
    cuenta_entrada: { id: CTA, nombre: 'Sabadell' }, importe_esperado: '561.00', queda: '561.00', pendiente: '561.00' }), contratoId);
}
/** DTO de FRONTERA (§21.5 T-C1-40a3): la regla real de `_ampliar_rentas` aplicada a un detalle de cuota; deja `pagar_cuota` deshabilitada y `cuota_ref`. */
export function rentaFrontera(contratoId: string | null = CONTRATO): DetallePrevision {
  return aplicarAmpliarRentas(cuota({ id: 'renta-dic', tipo: 'INGRESO', concepto: 'Renta ALLE · diciembre' }), contratoId);
}

export const TITULARIDAD = [{ actor_id: YO, porcentaje: '100.0000', yo: true, tercero_id: null, nombre: null, vigente_desde: '2026-03-20', vigente_hasta: null }];
/** L-HIP de la propiedad p1: cuota 3 (2026-06-20) próxima, versión 3. */
export const hip = (o: Partial<Hipoteca> = {}): Hipoteca => hipoteca({ titularidad_prestamo: TITULARIDAD, ...o });

export function diferido<T>() {
  let resolver!: (v: T) => void;
  const promesa = new Promise<T>((r) => {
    resolver = r;
  });
  return { promesa, resolver };
}

const ESCRITURAS = ['registrarGastoPagado', 'omitirPrevision', 'vincularPrevision', 'darPorCubiertaPrevision', 'reabrirPrevision', 'registrarIngresoCobrado',
  'registrarTransferencia', 'registrarGastoCompartido'] as const;

export interface OpcionesCliente {
  /** Secuencia de lecturas del detalle de `ID` (la última se repite). */
  detalles: DetallePrevision[];
  /** Secuencia de L-HIP (la última se repite). */
  hipotecas?: (Hipoteca | null)[];
  /** Secuencia del owner servido por `GET /v1/yo` (la última se repite). */
  owners?: (string | null)[];
  pagar?: jest.Mock;
}

/** Doble del cliente: lecturas por secuencia; TODAS las escrituras ajenas a W-HIP-02 son espías que no deberían llamarse. */
export function clienteC1(o: OpcionesCliente) {
  let iD = 0;
  let iH = 0;
  let iY = 0;
  const sig = <T,>(xs: T[], i: number): T => xs[Math.min(i, xs.length - 1)];
  const hipotecas = o.hipotecas ?? [hip()];
  const owners = o.owners ?? ['Moisés'];
  const escrituras = Object.fromEntries(ESCRITURAS.map((k) => [k, jest.fn(async () => rechazo('NO_ESPERADA'))]));
  const api = {
    ...clienteCategoriasStub(),
    ...escrituras,
    yo: jest.fn(async () => {
      const x = sig(owners, iY++);
      return x === null ? INDET : ok({ nombre: x });
    }),
    detallePrevision: jest.fn(async (id: string) => (id === ID ? ok(sig(o.detalles, iD++)) : ok(ordinaria({ id })))),
    hipotecaDePropiedad: jest.fn(async () => ok({ hipoteca: sig(hipotecas, iH++) })),
    cuentasElegibles: jest.fn(async (op: string) => ok({ operacion: op, cuentas: [{ cuenta_id: CTA, nombre: 'Cuenta común', moneda: 'EUR' }] })),
    pagarCuotaHipoteca: o.pagar ?? jest.fn(async (_f: string, _n: number, pl: { intencion_id: string }) => ok({ idempotente: false, hecho_id: pl.intencion_id, hipoteca: hip({ cuotas_pagadas: 3 }) })),
  };
  return api as typeof api & ClienteApi;
}

/** Llamadas de escritura hechas (todas: también W-HIP-02). */
export function escriturasHechas(c: ReturnType<typeof clienteC1>): number {
  const r = c as unknown as Record<string, jest.Mock | undefined>;
  return [...ESCRITURAS, 'pagarCuotaHipoteca'].reduce((n, k) => n + (r[k]?.mock.calls.length ?? 0), 0);
}

export const METRICAS = { frame: { x: 0, y: 0, width: 393, height: 852 }, insets: { top: 0, left: 0, right: 0, bottom: 0 } };
let n = 0;
export const nuevoId = () => `00000000-0000-4000-8000-${String(++n).padStart(12, '0')}`;
export const reiniciarIds = () => {
  n = 0;
};

export function Detalle(p: { cliente: ClienteApi; previsionId?: string; autenticacion?: () => string | null; onCerrar?: (c: boolean) => void }) {
  return (
    <SafeAreaProvider initialMetrics={METRICAS}>
      <ProveedorTema forzar="light">
        <PrevisionDetalleScreen cliente={p.cliente} nuevoId={nuevoId} ahora={AHORA} previsionId={p.previsionId ?? ID} onCerrar={p.onCerrar ?? jest.fn()}
          autenticacion={p.autenticacion} />
      </ProveedorTema>
    </SafeAreaProvider>
  );
}
export const montar = (cliente: ClienteApi, o: { previsionId?: string; autenticacion?: () => string | null } = {}) => render(<Detalle cliente={cliente} {...o} />);
