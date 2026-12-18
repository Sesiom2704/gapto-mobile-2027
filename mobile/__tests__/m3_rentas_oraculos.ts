// ============================================================
// GAPTO MOBILE 2027
// Fichero: m3_rentas_oraculos.ts
// Ruta: mobile/__tests__/m3_rentas_oraculos.ts
// Descripción: Oráculos discriminantes del módulo puro `src/domain/rentas.ts` (F06-04a M3; contrato v0.4 §9.5, §9.6, §5.4 y §9.8). Cada oráculo recibe el MÓDULO (el real o uno mutado por el arnés de `m3_rentas_mutantes.test.ts`) y lanza un error si no se cumple. Los usan la suite de dominio (contra el módulo real: todos pasan) y el arnés de mutantes (contra cada mutante: alguno debe fallar). Sin red ni estado.
// Versión: 0.1.0 (F06-04a M3 (mandato 0e9c3045…, contrato v0.4 cc3e8185…))
// Versión: 0.2.0 (F06-04a M3 noche 07→08 (mandato f65023a8…, contrato v0.4.1 a82d4fd7…, decisión 07l)): oráculos del gesto común de las filas de renta (`ofreceGestoRenta`), de A11/A11b por código a cualquier profundidad (`esRamaAlquiler`, `raizAlquiler`, `bloqueoAlquilerSinContrato`), de A2 (vivienda, cuenta y tu parte) y de B3 (`partesCobroRenta`).
// ============================================================

import type { Respuesta } from '../src/api/cliente';
import type * as Dominio from '../src/domain/rentas';
import { admision, HOY, prevision, PREV, renta } from './m3_rentas_fixtures';

export type ModuloRentas = typeof Dominio;

function igual(a: unknown, b: unknown, que: string): void {
  if (JSON.stringify(a) !== JSON.stringify(b)) throw new Error(`${que}: esperado ${JSON.stringify(b)}, obtenido ${JSON.stringify(a)}`);
}
function cierto(c: boolean, que: string): void {
  if (!c) throw new Error(que);
}

const fila = (m: ModuloRentas, a: Parameters<ModuloRentas['decidirGesto']>[0]) => m.decidirGesto(a).fila;
const ok = (cambios: Parameters<typeof admision>[0] = {}) => ({ tipo: 'OK' as const, datos: admision(cambios) });

/** Oráculos con nombre (el arnés informa qué oráculo mata cada mutante). */
export const ORACULOS: Record<string, (m: ModuloRentas) => void | Promise<void>> = {
  // ---------------------------------------------------------------- §9.5, una fila cada uno
  'F1 · fallo de L-REN-03 → B3b sin datos y aviso': (m) => {
    const d = m.decidirGesto({ tipo: 'FALLO' });
    igual(d.fila, 1, 'fila');
    igual(d.accion, 'ABRIR_B3B', 'acción');
    igual((d as { propuesta: unknown }).propuesta, null, 'sin datos propuestos');
    igual((d as { aviso: string }).aviso, 'No se ha podido comprobar el cobro', 'aviso');
  },
  'F2 · no abierta → ninguna acción': (m) => {
    igual(fila(m, ok({ estado: 'REALIZADA', admisible: false, motivo: 'NO_ABIERTA' })), 2, 'REALIZADA');
    igual(fila(m, ok({ estado: 'CANCELADA', admisible: false, motivo: null })), 2, 'CANCELADA sin motivo');
    igual(m.decidirGesto(ok({ estado: 'CANCELADA', admisible: false, motivo: 'NO_ABIERTA' })).accion, 'NINGUNA', 'acción');
  },
  'F2 · INCONSISTENTE → ninguna acción': (m) => {
    const d = m.decidirGesto(ok({ estado: 'ABIERTA', admisible: false, motivo: 'INCONSISTENTE' }));
    igual(d.fila, 2, 'fila');
    igual((d as { estado: string }).estado, 'INCONSISTENTE', 'estado mostrado');
  },
  'F3 · cubierto > 0 → B5': (m) => {
    const d = m.decidirGesto(ok({ cubierto: '100.00', queda: '461.00', admisible: false, motivo: 'COBRO_PARCIAL' }));
    igual(d.fila, 3, 'fila');
    igual(d.accion, 'ABRIR_B5', 'acción');
    // Un céntimo cobrado ya es saldo parcial.
    igual(fila(m, ok({ cubierto: '0.01', admisible: false, motivo: 'COBRO_PARCIAL' })), 3, 'un céntimo');
  },
  'F4 · no vencida → B3b con la fecha editable (anticipo)': (m) => {
    const d = m.decidirGesto(ok({ fecha_esperada: '2027-01-01', admisible: false, motivo: 'NO_VENCIDA' }));
    igual(d.fila, 4, 'fila');
    igual((d as { fechaEditable: boolean }).fechaEditable, true, 'fecha editable');
    // El mismo día funcional sí vence (≤ hoy).
    igual(fila(m, ok({ fecha_esperada: HOY })), 7, 'vence hoy');
  },
  'F5 · obligaciones previstas → B3b con las obligaciones': (m) => {
    const ob = [{ actor_id: 'a2', tercero_id: 't2', nombre: 'Simón', importe: '189.00' }];
    const d = m.decidirGesto(ok({ obligaciones_previstas: ob, admisible: false, motivo: 'CON_OBLIGACIONES' }));
    igual(d.fila, 5, 'fila');
    igual((d as { obligaciones: unknown }).obligaciones, ob, 'obligaciones mostradas');
    // Aunque el servidor dijera admisible, con obligaciones no cobra (el gesto exige la lista vacía).
    igual(fila(m, ok({ obligaciones_previstas: ob, admisible: true })), 5, 'admisible con obligaciones');
  },
  'F6 · sin cuenta previa → B3b con la cuenta por elegir': (m) => {
    const d = m.decidirGesto(ok({ propuesta: null, admisible: false, motivo: 'SIN_CUENTA_PREVIA' }));
    igual(d.fila, 6, 'fila');
    igual((d as { motivo: string }).motivo, 'SIN_CUENTA_PREVIA', 'motivo');
    igual(fila(m, ok({ propuesta: null, admisible: true, motivo: null })), 6, 'sin propuesta aunque diga admisible');
  },
  'F6 · cuenta no elegible (cada motivo de cuenta) → B3b': (m) => {
    for (const motivo of ['CUENTA_DESCONOCIDA', 'CUENTA_SIN_CAPACIDAD', 'CUENTA_REPARTO_DISTINTO', 'REPARTO_PERIODO_DISTINTO']) {
      igual(fila(m, ok({ admisible: false, motivo })), 6, motivo);
    }
  },
  'F7 · admisible → cobra': (m) => {
    const d = m.decidirGesto(ok());
    igual(d.fila, 7, 'fila');
    igual(d.accion, 'COBRAR', 'acción');
  },
  'F7 · no admisible sin motivo de cuenta → nunca cobra (B3b)': (m) => {
    igual(fila(m, ok({ admisible: false, motivo: 'TITULARIDAD_NO_DETERMINADA' })), 0, 'titularidad');
    igual(fila(m, ok({ admisible: false, motivo: 'COBRO_SIN_PARTICIPACION_PROPIA' })), 0, 'sin participación');
    igual(fila(m, ok({ admisible: false, motivo: null })), 0, 'no admisible sin motivo');
    igual(m.decidirGesto(ok({ admisible: false, motivo: 'IMPORTE_DESCONOCIDO' })).accion, 'ABRIR_B3B', 'importe desconocido');
  },
  // ---------------------------------------------------------------- §9.5, precedencia (conflictos)
  'P · no abierta gana a cubierto > 0, no vencida, obligaciones y cuenta': (m) => {
    igual(fila(m, ok({ estado: 'REALIZADA', admisible: false, motivo: 'NO_ABIERTA', cubierto: '561.00', fecha_esperada: '2027-01-01', propuesta: null,
      obligaciones_previstas: [{ actor_id: 'a', tercero_id: null, nombre: 'S', importe: '1.00' }] })), 2, 'todo a la vez');
  },
  'P · cubierto > 0 y no vencida → B5 (fila 3 antes que 4)': (m) => {
    igual(fila(m, ok({ cubierto: '100.00', fecha_esperada: '2027-01-01', admisible: false, motivo: 'COBRO_PARCIAL' })), 3, 'parcial y anticipo');
  },
  'P · cubierto > 0 con obligaciones y sin cuenta → B5': (m) => {
    igual(fila(m, ok({ cubierto: '1.00', propuesta: null, obligaciones_previstas: [{ actor_id: 'a', tercero_id: null, nombre: 'S', importe: '1.00' }], admisible: false, motivo: 'COBRO_PARCIAL' })), 3, 'parcial');
  },
  'P · no vencida con obligaciones y sin cuenta → anticipo (fila 4)': (m) => {
    igual(fila(m, ok({ fecha_esperada: '2027-02-01', propuesta: null, obligaciones_previstas: [{ actor_id: 'a', tercero_id: null, nombre: 'S', importe: '1.00' }], admisible: false, motivo: 'NO_VENCIDA' })), 4, 'anticipo');
  },
  'P · obligaciones y sin cuenta → obligaciones (fila 5 antes que 6)': (m) => {
    igual(fila(m, ok({ propuesta: null, obligaciones_previstas: [{ actor_id: 'a', tercero_id: null, nombre: 'S', importe: '1.00' }], admisible: false, motivo: 'CON_OBLIGACIONES' })), 5, 'obligaciones');
  },
  'P · fallo de lectura gana a todo': (m) => {
    igual(fila(m, { tipo: 'FALLO' }), 1, 'fallo');
  },
  // ---------------------------------------------------------------- §9.6
  'D · admisión del día anterior → nueva consulta': async (m) => {
    cierto(m.requiereNuevaAdmision(admision({ dia_funcional: '2026-12-06' }), HOY) === true, 'caché de ayer exige consulta');
    cierto(m.requiereNuevaAdmision(admision(), HOY) === false, 'caché de hoy no exige consulta');
    cierto(m.requiereNuevaAdmision(null, HOY) === true, 'sin caché, consulta');
    let consultas = 0;
    const nueva = admision({ dia_funcional: HOY, propuesta: { prevision_id: PREV, row_version: 4, importe: '561.00', fecha: HOY, cuenta_id: 'k', cuenta_nombre: 'S' } });
    const l = await m.admisionVigente(admision({ dia_funcional: '2026-12-06' }), HOY, async () => {
      consultas += 1;
      return { tipo: 'OK', datos: nueva } as Respuesta<typeof nueva>;
    });
    igual(consultas, 1, 'una consulta nueva');
    igual(l.tipo === 'OK' ? l.datos.propuesta?.fecha : null, HOY, 'la intención nace con la fecha de hoy');
    let otra = 0;
    await m.admisionVigente(admision(), HOY, async () => {
      otra += 1;
      return { tipo: 'OK', datos: nueva } as Respuesta<typeof nueva>;
    });
    igual(otra, 0, 'con la admisión de hoy no se consulta');
    const fallo = await m.admisionVigente(admision({ dia_funcional: '2026-12-06' }), HOY, async () => ({ tipo: 'INDETERMINADO', mensaje: '' }));
    igual(fallo.tipo, 'FALLO', 'consulta fallida → fila 1');
  },
  'D · la intención congelada no cambia nunca': (m) => {
    const p = m.congelarCobro(admision(), 'i-1');
    cierto(p !== null, 'fila 7 congela');
    igual(p, { intencion_id: 'i-1', contrato_id: admision().contrato_id, prevision_id: PREV, prevision_row_version: 3, cuenta_id: admision().propuesta!.cuenta_id,
      fecha_cobro: HOY, importe: '561.00', obligaciones: [] }, 'payload exacto');
    cierto(Object.isFrozen(p) && Object.isFrozen((p as { obligaciones: unknown }).obligaciones), 'inmutable');
    try {
      (p as { fecha_cobro: string }).fecha_cobro = '2026-12-08';
    } catch {
      /* modo estricto */
    }
    igual((p as { fecha_cobro: string }).fecha_cobro, HOY, 'la fecha fijada se conserva');
    igual(m.congelarCobro(admision({ admisible: false, motivo: 'COBRO_PARCIAL' }), 'i'), null, 'fuera de la fila 7 no hay intención');
    igual(m.congelarCobro(admision({ obligaciones_previstas: [{ actor_id: 'a', tercero_id: null, nombre: 'S', importe: '1.00' }] }), 'i'), null, 'con obligaciones no hay intención');
  },
  // ---------------------------------------------------------------- §9.8 A / B / C
  'R · A, B y confirmado se separan': (m) => {
    igual(m.clasificarRespuestaCobro({ tipo: 'OK', datos: {} }), 'CONFIRMADO', 'OK');
    igual(m.clasificarRespuestaCobro({ tipo: 'RECHAZADO', codigo: 'VERSION_DESFASADA', mensaje: '' }), 'A', 'rechazo tipado');
    igual(m.clasificarRespuestaCobro({ tipo: 'INDETERMINADO', mensaje: '' }), 'B', 'sin respuesta / 5xx');
    for (const c of ['VERSION_DESFASADA', 'ESTADO_PREVISION_INCOMPATIBLE', 'PREVISION_DE_RENTA']) cierto(m.exigeRelectura(c), `relee ${c}`);
    cierto(!m.exigeRelectura('CUENTA_DESCONOCIDA'), 'otros códigos no releen');
  },
  'R · B10 solo con CANCELADA_POR_TERMINACION de esa previsión (W6 primero)': (m) => {
    const rl = { tipo: 'OK' as const, renta: renta([prevision({ estado: 'CANCELADA', rama_cierre: 'CANCELADA_POR_TERMINACION', acciones: [] })]), contrato: { nombre: 'ALLE', fecha_fin_real: '2027-05-31' } };
    const r = m.recuperarTrasRechazo(PREV, rl);
    igual(r.pantalla, 'B10', 'B10');
    cierto(r.pildora.startsWith('Cobro no registrado · el contrato de ALLE terminó'), `píldora B10b: ${r.pildora}`);
    cierto(!/perd/i.test(r.titulo + r.pildora + (r.estado ?? '')), 'nunca perdón');
  },
  'R · cancelada por otra causa no se atribuye a W6': (m) => {
    const r = m.recuperarTrasRechazo(PREV, { tipo: 'OK', renta: renta([prevision({ estado: 'CANCELADA', rama_cierre: 'CANCELADA_OTRA', acciones: [] })]), contrato: null });
    igual(r.pantalla, 'NO_REGISTRADO', 'no es B10');
    igual(r.titulo, 'No se ha registrado este cobro', 'texto A');
    cierto(!/termin/i.test(r.pildora), 'sin atribución a la terminación');
    cierto(!/perd/i.test(r.pildora + (r.estado ?? '')), 'nunca perdón');
  },
  'R · B10 de OTRA previsión no vale para esta': (m) => {
    const otras = renta([prevision(), prevision({ id: 'otra', estado: 'CANCELADA', rama_cierre: 'CANCELADA_POR_TERMINACION', acciones: [] })]);
    const r = m.recuperarTrasRechazo(PREV, { tipo: 'OK', renta: otras, contrato: { nombre: 'ALLE', fecha_fin_real: '2027-05-31' } });
    igual(r.pantalla, 'NO_REGISTRADO', 'la nuestra sigue abierta');
    igual(r.accion, 'VOLVER_A_COBRAR', 'se puede volver a cobrar desde la pantalla');
  },
  'R · C: cobrada por otra intención informa y no confirma': (m) => {
    const r = m.recuperarTrasRechazo(PREV, { tipo: 'OK', renta: renta([prevision({ estado: 'REALIZADA', rama_cierre: 'COBRADA', cubierto: '561.00', queda: '0.00', acciones: [] })]), contrato: null });
    igual(r.pantalla, 'NO_REGISTRADO', 'nunca confirmación');
    igual(r.titulo, 'No se ha registrado este cobro', 'texto A');
    igual(r.estado, 'Consta cobrado', 'estado observado');
    igual(r.accion, 'NINGUNA', 'sin acción de cobro');
  },
  // ---------------------------------------------------------------- noche 07→08 (D-M3-08)
  'G · gesto de la fila de renta (Pendientes e Inicio)': (m) => {
    const f = { codigo: 'PREVISION_DE_RENTA', contrato_id: 'k', estado: 'ABIERTA' };
    cierto(m.ofreceGestoRenta(f, true, admision()), 'renta abierta y admisible: gesto');
    cierto(m.ofreceGestoRenta(f, true, undefined), 'sin admisión aún: gesto (decide al deslizar)');
    cierto(m.ofreceGestoRenta(f, true, admision({ cubierto: '1.00', admisible: false, motivo: 'COBRO_PARCIAL' })), 'saldo parcial: gesto que abre B5');
    cierto(!m.ofreceGestoRenta(f, false, admision()), 'flag apagado: sin gesto');
    cierto(!m.ofreceGestoRenta({ ...f, contrato_id: null }, true, admision()), 'sin contrato: sin gesto');
    cierto(!m.ofreceGestoRenta({ ...f, estado: 'REALIZADA' }, true, admision()), 'no abierta: sin gesto');
    cierto(!m.ofreceGestoRenta({ ...f, codigo: 'PREVISION_DE_CUOTA' }, true, admision()), 'una cuota no es una renta');
    cierto(!m.ofreceGestoRenta({ ...f, codigo: undefined as unknown as string }, true, admision()), 'fila genérica: no es renta');
    cierto(!m.ofreceGestoRenta(f, true, admision({ estado: 'ABIERTA', admisible: false, motivo: 'INCONSISTENTE' })), 'fila 2 (INCONSISTENTE): gesto deshabilitado');
  },
  'A11 · rama de alquileres por código, a cualquier profundidad': (m) => {
    const n = (id: string, parent_id: string | null, codigo: string | null = null, nombre = id) => ({ id, parent_id, codigo, nombre });
    const porId = new Map([n('alq', null, 'ALQUILER', 'Alquileres'), n('hab', 'alq'), n('hab3', 'hab'), n('h3b', 'hab3'), n('otro', null, null, 'Alquileres'), n('sub', 'otro')].map((x) => [x.id, x]));
    for (const id of ['alq', 'hab', 'hab3', 'h3b']) cierto(m.esRamaAlquiler(porId, id), `rama de alquileres: ${id}`);
    cierto(!m.esRamaAlquiler(porId, 'otro'), 'por nombre «Alquileres» NO');
    cierto(!m.esRamaAlquiler(porId, 'sub'), 'subcategoría de una que solo se llama así: NO');
    igual(m.raizAlquiler(porId, 'h3b')?.id, 'alq', 'raíz para el texto de A11b');
    igual(m.bloqueoAlquilerSinContrato(true, 'INGRESO', porId, 'h3b')?.id, 'alq', 'ingreso de la rama con rentas: bloquea');
    igual(m.bloqueoAlquilerSinContrato(false, 'INGRESO', porId, 'h3b'), null, 'flag apagado: nunca bloquea');
    igual(m.bloqueoAlquilerSinContrato(true, 'GASTO', porId, 'h3b'), null, 'un gasto no es un alquiler');
    igual(m.bloqueoAlquilerSinContrato(true, 'INGRESO', porId, 'otro'), null, 'ingreso de otra rama: no bloquea');
    igual(m.bloqueoAlquilerSinContrato(true, 'INGRESO', null, 'h3b'), null, 'sin árbol: no bloquea');
  },
  'A2 · vivienda, cuenta y tu parte (null = la línea no se muestra)': (m) => {
    const partes = [{ propio: true, nombre: 'Tú', porcentaje: '50.0000' }, { propio: false, nombre: 'Simón', porcentaje: '50.0000' }];
    igual(m.textoRepartoVivienda(partes), '50 % tuya · 50 % Simón', 'vivienda');
    igual(m.textoRepartoCuenta(partes), '50 % tú · 50 % Simón', 'cuenta');
    igual(m.textoRepartoCuenta([{ propio: true, nombre: 'Tú', porcentaje: '100.0000' }]), 'solo tuya', 'cuenta solo tuya');
    igual(m.textoRepartoCuenta(null), null, 'sin reparto conocido');
    cierto((m.textoTuParte('190.00', '380.00') ?? '').startsWith('190,00') && (m.textoTuParte('190.00', '380.00') ?? '').includes('de 380,00'), `tu parte: ${m.textoTuParte('190.00', '380.00')}`);
    igual(m.textoTuParte(null, '380.00'), null, 'tu parte desconocida');
    igual(m.textoTuParte(undefined, '380.00'), null, 'tu parte ausente (flag apagado)');
    igual(m.textoTuParte('190.00', null), null, 'esperado desconocido');
  },
  'B3 · parte de cada cotitular con L-ACT': (m) => {
    const yo = { propio: true, nombre: 'Tú' };
    igual(m.partesCobroRenta('378.00', '189.00', [yo, { propio: false, nombre: 'Simón' }]), [{ etiqueta: 'Tu parte', importe: '189.00' }, { etiqueta: 'Parte de Simón', importe: '189.00' }], 'un cotitular');
    igual(m.partesCobroRenta('561.00', '561.00', [yo]), [{ etiqueta: 'Tu parte', importe: '561.00' }], 'solo tuya');
    igual(m.partesCobroRenta('600.00', '300.00', undefined), [], 'sin L-ACT: nada');
    igual(m.partesCobroRenta('600.00', '200.00', [yo, { propio: false, nombre: 'Ana' }, { propio: false, nombre: 'Luis' }]), [{ etiqueta: 'Tu parte', importe: '200.00' }, { etiqueta: 'Parte de los demás', importe: '400.00' }], 'varios cotitulares');
  },
  'R · relectura fallida → No se ha registrado y Volver a cargar': (m) => {
    const r = m.recuperarTrasRechazo(PREV, { tipo: 'FALLO' });
    igual([r.pantalla, r.titulo, r.accion, r.estado], ['NO_REGISTRADO', 'No se ha registrado este cobro', 'VOLVER_A_CARGAR', null], 'fallo');
  },
};
