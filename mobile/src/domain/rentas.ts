// ============================================================
// GAPTO MOBILE 2027
// Fichero: rentas.ts
// Ruta: mobile/src/domain/rentas.ts
// Descripción: Lógica pura de las rentas de F06-04a M3 (contrato v0.4; §9 prevalece). (a) `decidirGesto`: precedencia del gesto de cobro (§9.5), en este orden y con el PRIMERO que aplique: 1 L-REN-03 falla → B3b SIN datos propuestos y aviso «No se ha podido comprobar el cobro»; 2 previsión no abierta o INCONSISTENTE → ninguna acción (gesto deshabilitado, se muestra el estado); 3 `cubierto > 0` → B5; 4 `fecha_esperada > hoy` → B3b con la fecha de hoy editable (anticipo); 5 `obligaciones_previstas` no vacía → B3b con las obligaciones; 6 sin cuenta previa o cuenta no elegible → B3b con la cuenta por elegir y el motivo; 7 `admisible = true` → cobra. Cualquier otro caso abre B3b (§5.2). (b) Día funcional y congelación (§9.6): `admisionVigente` exige una admisión del día funcional actual (si la de la caché es de otro día, se vuelve a consultar ANTES de fijar la intención); `congelarCobro` fija la intención (fecha, importe, versión, cuenta e identidad) en un objeto inmutable que no cambia nunca: ni durante Deshacer, ni en la restauración, ni en un reenvío. (c) Recuperación (§5.4 y §9.8): A rechazo tipado 4xx (no se reenvía; con `VERSION_DESFASADA`, `ESTADO_PREVISION_INCOMPATIBLE` o `PREVISION_DE_RENTA` se relee y B10/B10b SOLO si la relectura da `CANCELADA_POR_TERMINACION` para esa previsión; si no, «No se ha registrado este cobro» con el estado observado y su acción; si la relectura falla, «Volver a cargar»); B resultado desconocido (misma intención y mismo payload, «Comprobando el cobro…», nunca «No se ha registrado»); C estado observado: informa, nunca confirma una intención; una cancelación nunca se presenta como perdón. (d) Estimación de A10/A12 (§9.1): «Podrían dejar de preverse: n meses» (solo abiertas con `cubierto = 0` y `fecha_esperada` posterior al nuevo fin) y «Con cobros: se revisarán» (parcialmente cubiertas), separada del resultado del servidor. (e) L2: «Lleva X / Duró X · desde el inicio». Textos de la sección D. Los textos nunca salen de `modo` (contrato §3). Sin estado ni red.
// Versión: 0.1.0 (F06-04a M3 (mandato 0e9c3045…, contrato v0.4 cc3e8185…))
// Versión: 0.2.0 (F06-04a M3 F3, laboratorio): `tituloFilaRenta` («Renta ALLE · diciembre»): el servidor manda en la fila el concepto genérico de la regla («ocurrencia de regla»), que no dice de qué renta se trata.
// Versión: 0.5.0 (F06-04a M3 cola 0912H (mandato 90f4fa28…, AJ-M3-DELTA-02)): DES-M3-05 casos 5 y 7. `marcarConsulta`/`aplicarAdmision`: una admisión pedida ANTES que otra ya aplicada no la pisa (respuestas fuera de orden, por previsión y caché); `zonaValida`: la zona del propietario ausente o no reconocida por Intl no se suple con la del dispositivo.
// Versión: 0.4.0 (F06-04a M3 subsanación P3 (mandato 997f5115…, decisión 09b-1; DES-M3-05, AJ-CU3-07)): DES-M3-05. `renovarPorZona` (zona del dispositivo distinta de `zona_propietario`, o caché sin ella → una consulta por gesto, sin bucle), `diaFuncionalPropietario` y `diaEnZona` (Intl), `zonaDelDispositivo`; `admisionVigente` acepta la zona del dispositivo (opcional).
// Versión: 0.3.0 (F06-04a M3 noche 07→08 (mandato f65023a8…, contrato v0.4.1 a82d4fd7…, decisión 07l)): `esFilaRenta` y `ofreceGestoRenta` (el gesto B1 de una fila de renta, común a Pendientes e Inicio); `esRamaAlquiler` (A11/A11b: la categoría es la raíz de alquileres o está dentro, a cualquier profundidad, por su código y nunca por su nombre) y sus textos; A2 «Vivienda / Tu parte» (`textoRepartoVivienda`, `textoRepartoCuenta`, `textoTuParte`); B2/B3 «Parte de ‹persona›» con L-ACT (`partesCobroRenta`).
// Versión: 0.6.0 (F06-04a M3 cola 0912M (mandato d86a545b…, dictamen M3 delta 2 v1.2 c485835e…; AJ-M3-D2-01/02)): una sola semántica para aplicar una respuesta L-REN-03 a la caché, común al gesto y a la carga de la lista (`aplicarLectura`): la zona del propietario se valida ANTES de aplicar (ausente o inválida = invalida, como un fallo), un fallo se aplica como null con su orden, y una respuesta anterior a la vigente sale como OBSOLETA, nunca como admisión utilizable. `aplicarAdmision` no cambia: una respuesta antigua no reactiva lo que otra posterior invalidó.
// ============================================================

import type {
  AdmisionCobro,
  DuracionContrato,
  ObligacionPrevista,
  PayloadCobroRenta,
  PrevisionRenta,
  RamaCierre,
  RentaContrato,
  ResultadoCobroRenta,
  ResultadoProrrogaRenta,
  ResultadoTerminacionRenta,
  TareaAlquiler,
} from '../api/rentas';
import type { Respuesta } from '../api/cliente';

// ================================================================ textos
export const TEXTO_NO_COMPROBADO = 'No se ha podido comprobar el cobro';
export const TEXTO_COMPROBANDO = 'Comprobando el cobro…';
export const TEXTO_NO_REGISTRADO = 'No se ha registrado este cobro';
export const TEXTO_VOLVER_A_CARGAR = 'Volver a cargar';
export const TEXTO_ESTIMACION = 'Estimación';
export const TEXTO_CON_COBROS = 'Con cobros: se revisarán';
export const TEXTO_FALTA_MOTIVO = 'Falta: el motivo';
export const TEXTO_FALTA_FIN_PASADO = 'Falta: un último día de hoy o anterior';
export const TEXTO_FIN_FUTURO =
  'Esa fecha aún no ha llegado. Un contrato se termina el día que el inquilino se va, o después. Hasta entonces sigue vigente y sus cobros siguen previstos.';
export const MOTIVO_TERMINAR_PROPUESTO = 'Fin de contrato';
export const MOTIVO_PRORROGA_PROPUESTO = 'Prórroga anual';
export const TEXTO_ALTA_NOTA = 'Se crearán los cobros previstos hasta el fin del contrato. No son ingresos hasta que los cobras. La cuenta se elige al cobrar.';
export const TEXTO_PRORROGA_FIN_DE_MES = 'Una prórroga termina siempre a fin de mes.';
export const TEXTO_TERMINAR_NOTA = 'Termina el contrato cuando el inquilino ya se ha ido: el último día es hoy o antes.';
export const TEXTO_SIN_GESTO = 'Sin gesto: toca la fila para ver sus opciones.';

// ================================================================ (a) §9.5 · precedencia del gesto
/** Resultado de la lectura L-REN-03 tal y como la ve el gesto. */
export type LecturaAdmision = { tipo: 'OK'; datos: AdmisionCobro } | { tipo: 'FALLO' };

/** Motivos de L-REN-03 que significan «sin cuenta previa o cuenta no elegible» (fila 6). */
export const MOTIVOS_CUENTA: readonly string[] = [
  'SIN_CUENTA_PREVIA',
  'CUENTA_DESCONOCIDA',
  'CUENTA_SIN_CAPACIDAD',
  'CUENTA_REPARTO_DISTINTO',
  'REPARTO_PERIODO_DISTINTO',
];

export type DecisionGesto =
  /** Fila 1: B3b sin datos propuestos y aviso. */
  | { fila: 1; accion: 'ABRIR_B3B'; propuesta: null; aviso: string }
  /** Fila 2: ninguna acción; el gesto queda deshabilitado y se muestra el estado. */
  | { fila: 2; accion: 'NINGUNA'; estado: string }
  /** Fila 3: B5 (saldo de un cobro parcial). */
  | { fila: 3; accion: 'ABRIR_B5'; admision: AdmisionCobro }
  /** Fila 4: B3b con la fecha de hoy editable (anticipo). */
  | { fila: 4; accion: 'ABRIR_B3B'; admision: AdmisionCobro; fechaEditable: true }
  /** Fila 5: B3b mostrando las obligaciones que se constituirán. */
  | { fila: 5; accion: 'ABRIR_B3B'; admision: AdmisionCobro; obligaciones: ObligacionPrevista[] }
  /** Fila 6: B3b con la cuenta por elegir y el motivo. */
  | { fila: 6; accion: 'ABRIR_B3B'; admision: AdmisionCobro; cuentaPorElegir: true; motivo: string }
  /** Fila 7: cobra (intención congelada, Deshacer 5 s). */
  | { fila: 7; accion: 'COBRAR'; admision: AdmisionCobro }
  /** Cualquier otro caso (§5.2): B3b con los datos propuestos, sin escritura. */
  | { fila: 0; accion: 'ABRIR_B3B'; admision: AdmisionCobro; motivo: string | null };

const positivo = (v: string | null | undefined) => v !== null && v !== undefined && Number(v) > 0;

/** §9.5: evalúa en orden 1..7 y se queda con el primero que aplica. `hoy` es el día funcional de la admisión. */
export function decidirGesto(l: LecturaAdmision): DecisionGesto {
  if (l.tipo !== 'OK') return { fila: 1, accion: 'ABRIR_B3B', propuesta: null, aviso: TEXTO_NO_COMPROBADO };
  const a = l.datos;
  const hoy = a.dia_funcional;
  if (a.estado !== 'ABIERTA' || a.motivo === 'NO_ABIERTA' || a.motivo === 'INCONSISTENTE') return { fila: 2, accion: 'NINGUNA', estado: a.motivo === 'INCONSISTENTE' ? 'INCONSISTENTE' : a.estado };
  if (positivo(a.cubierto)) return { fila: 3, accion: 'ABRIR_B5', admision: a };
  if (a.fecha_esperada > hoy) return { fila: 4, accion: 'ABRIR_B3B', admision: a, fechaEditable: true };
  if (a.obligaciones_previstas.length > 0) return { fila: 5, accion: 'ABRIR_B3B', admision: a, obligaciones: a.obligaciones_previstas };
  if (a.propuesta === null || (a.motivo !== null && MOTIVOS_CUENTA.includes(a.motivo))) return { fila: 6, accion: 'ABRIR_B3B', admision: a, cuentaPorElegir: true, motivo: a.motivo ?? 'SIN_CUENTA_PREVIA' };
  if (a.admisible === true && a.motivo === null) return { fila: 7, accion: 'COBRAR', admision: a };
  return { fila: 0, accion: 'ABRIR_B3B', admision: a, motivo: a.motivo };
}

/** Texto llano del motivo de la fila 6 (y del resto, en B3b). */
export function textoMotivoAdmision(motivo: string | null): string | null {
  if (motivo === null) return null;
  return ({
    SIN_CUENTA_PREVIA: 'Es el primer cobro de esta renta: elige la cuenta.',
    CUENTA_DESCONOCIDA: 'La última cuenta usada no puede recibir este cobro: elige otra.',
    CUENTA_SIN_CAPACIDAD: 'La última cuenta usada no puede recibir cobros: elige otra.',
    CUENTA_REPARTO_DISTINTO: 'La última cuenta usada no tiene el mismo reparto que la vivienda: elige otra.',
    REPARTO_PERIODO_DISTINTO: 'La última cuenta usada no tiene el reparto de la vivienda en el mes de la renta: elige otra.',
    IMPORTE_DESCONOCIDO: 'No se sabe cuánto queda por cobrar: escribe el importe.',
    TITULARIDAD_NO_DETERMINADA: 'No consta de quién es la vivienda en esas fechas.',
    COBRO_SIN_PARTICIPACION_PROPIA: 'No eres propietario de esta vivienda en el periodo de esta renta.',
    FECHA_FUTURA: 'La fecha del cobro no puede ser posterior a hoy.',
  } as Record<string, string>)[motivo] ?? null;
}

// ================================================================ (b) §9.6 · día funcional y congelación
/** true si hay que volver a consultar L-REN-03 antes de fijar la intención (sin caché o caché de otro día funcional). */
export function requiereNuevaAdmision(cache: AdmisionCobro | null, diaActual: string): boolean {
  if (cache === null) return true;
  return cache.dia_funcional !== diaActual;
}

/** Día natural (YYYY-MM-DD) de un instante en una zona IANA, con Intl; null si la zona no se reconoce o Intl falla. */
export function diaEnZona(instante: Date, zona: string): string | null {
  try {
    const p = new Intl.DateTimeFormat('en-CA', { timeZone: zona, year: 'numeric', month: '2-digit', day: '2-digit' }).formatToParts(instante);
    const v = (t: string) => p.find((x) => x.type === t)?.value ?? '';
    const dia = `${v('year')}-${v('month')}-${v('day')}`;
    return /^\d{4}-\d{2}-\d{2}$/.test(dia) ? dia : null;
  } catch {
    return null;
  }
}

/** DES-M3-05 caso 7: zona del propietario utilizable (no vacía y reconocida por Intl). Sin ella no hay gesto de cobro. */
export function zonaValida(zona: string | null | undefined, instante: Date): boolean {
  return typeof zona === 'string' && zona !== '' && diaEnZona(instante, zona) !== null;
}

/** DES-M3-05 caso 5: orden de emisión de las consultas L-REN-03 por caché y previsión. */
const ordenConsultas = new WeakMap<Map<string, AdmisionCobro>, { emitida: Map<string, number>; aplicada: Map<string, number> }>();

function ordenDe(cache: Map<string, AdmisionCobro>) {
  let o = ordenConsultas.get(cache);
  if (!o) {
    o = { emitida: new Map(), aplicada: new Map() };
    ordenConsultas.set(cache, o);
  }
  return o;
}

/** Marca la emisión de una consulta L-REN-03 de `id` y devuelve su número de orden (creciente por caché y previsión). */
export function marcarConsulta(cache: Map<string, AdmisionCobro>, id: string): number {
  const o = ordenDe(cache);
  const n = (o.emitida.get(id) ?? 0) + 1;
  o.emitida.set(id, n);
  return n;
}

/**
 * Aplica a la caché la respuesta de la consulta `orden` (null = la consulta falló: se retira la entrada). Una respuesta de
 * una consulta EMITIDA antes que la última aplicada no la pisa (devuelve false).
 */
export function aplicarAdmision(cache: Map<string, AdmisionCobro>, id: string, orden: number, datos: AdmisionCobro | null): boolean {
  const o = ordenDe(cache);
  if (orden < (o.aplicada.get(id) ?? 0)) return false;
  o.aplicada.set(id, orden);
  if (datos) cache.set(id, datos);
  else cache.delete(id);
  return true;
}

/**
 * AJ-M3-D2-02: lectura con la que se puede decidir. Con `exigirZona` (el consumidor aporta la zona del dispositivo), una
 * admisión sin `zona_propietario` o con una zona que Intl no reconoce vale lo mismo que un fallo (DES-M3-05 caso 7).
 */
export function normalizarLectura(l: LecturaAdmision, instante: Date, exigirZona: boolean): LecturaAdmision {
  if (l.tipo === 'OK' && exigirZona && !zonaValida(l.datos.zona_propietario, instante)) return { tipo: 'FALLO' };
  return l;
}

/** Resultado de aplicar una respuesta: la lectura aplicada (OK o FALLO) u OBSOLETA (había una posterior ya aplicada). */
export type LecturaAplicada = LecturaAdmision | { tipo: 'OBSOLETA' };

/**
 * AJ-M3-D2-01/02: semántica ÚNICA de una respuesta L-REN-03 de la consulta `orden`, para el gesto y para la carga de la
 * lista. (1) Se normaliza ANTES de tocar la caché (zona ausente o inválida = FALLO). (2) Un FALLO se aplica como null:
 * retira la entrada y registra su orden, igual que una OK registra la suya. (3) Si una consulta posterior ya se aplicó, la
 * respuesta es OBSOLETA: no cambia la caché y no se puede usar para decidir (el llamador sale sin cobro). Sin reintentos.
 */
export function aplicarLectura(cache: Map<string, AdmisionCobro>, id: string, orden: number, l: LecturaAdmision, instante: Date, exigirZona: boolean): LecturaAplicada {
  const n = normalizarLectura(l, instante, exigirZona);
  if (!aplicarAdmision(cache, id, orden, n.tipo === 'OK' ? n.datos : null)) return { tipo: 'OBSOLETA' };
  return n;
}

/** Zona IANA del dispositivo (Intl); '' si no se puede saber (cuenta como distinta de la del propietario). */
export function zonaDelDispositivo(): string {
  try {
    return Intl.DateTimeFormat().resolvedOptions().timeZone ?? '';
  } catch {
    return '';
  }
}

/**
 * DES-M3-05 (§9.12; decisión 09b-1): true si hay que volver a consultar L-REN-03 en ESTE gesto por la zona: sin caché,
 * caché sin `zona_propietario` (antigua) o zona del dispositivo distinta de la del propietario. `undefined` = el llamador
 * no aporta la zona del dispositivo (solo regla de día, §9.6).
 */
export function renovarPorZona(cache: AdmisionCobro | null, zonaDispositivo?: string): boolean {
  if (zonaDispositivo === undefined) return false;
  if (cache === null || !cache.zona_propietario) return true;
  return cache.zona_propietario !== zonaDispositivo;
}

/** Día funcional del propietario en `ahora` (zona de la caché); null si no se puede calcular (se consultará). */
export function diaFuncionalPropietario(cache: AdmisionCobro | null, ahora: Date): string | null {
  if (cache === null || !cache.zona_propietario) return null;
  return diaEnZona(ahora, cache.zona_propietario);
}

/** UNA sola consulta a L-REN-03 (sin bucle aunque el día devuelto sea otro): OK o FALLO (fila 1 de §9.5). */
async function consultarUnaVez(consultar: () => Promise<Respuesta<AdmisionCobro>>): Promise<LecturaAdmision> {
  try {
    const r = await consultar();
    return r.tipo === 'OK' ? { tipo: 'OK', datos: r.datos } : { tipo: 'FALLO' };
  } catch {
    return { tipo: 'FALLO' };
  }
}

/**
 * Admisión con la que decide el gesto: la de la caché si es del día funcional actual y (DES-M3-05) la zona del
 * dispositivo es la del propietario; si no, UNA nueva consulta (§9.6, §9.12). Si la consulta falla, la lectura es FALLO
 * (fila 1 de §9.5).
 */
export async function admisionVigente(cache: AdmisionCobro | null, diaActual: string, consultar: () => Promise<Respuesta<AdmisionCobro>>, zonaDispositivo?: string): Promise<LecturaAdmision> {
  if (renovarPorZona(cache, zonaDispositivo)) return consultarUnaVez(consultar);
  if (!requiereNuevaAdmision(cache, diaActual)) return { tipo: 'OK', datos: cache as AdmisionCobro };
  return consultarUnaVez(consultar);
}

function congelarProfundo<T>(o: T): T {
  if (o && typeof o === 'object') {
    for (const v of Object.values(o as Record<string, unknown>)) congelarProfundo(v);
    Object.freeze(o);
  }
  return o;
}

/**
 * Intención del gesto (fila 7), fijada al deslizar: previsión, versión, importe, fecha funcional de ese momento, cuenta e
 * identidad. Inmutable. null si la admisión no es la de un cobro directo (nunca se cobra fuera de la fila 7).
 */
export function congelarCobro(a: AdmisionCobro, intencionId: string): Readonly<PayloadCobroRenta> | null {
  const p = a.propuesta;
  if (!p || a.admisible !== true || a.obligaciones_previstas.length > 0) return null;
  return congelarProfundo({
    intencion_id: intencionId,
    contrato_id: a.contrato_id,
    prevision_id: p.prevision_id,
    prevision_row_version: p.row_version,
    cuenta_id: p.cuenta_id,
    fecha_cobro: p.fecha,
    importe: p.importe,
    obligaciones: [] as { actor_id: string; importe: string }[],
  });
}

// ================================================================ (c) §5.4 / §9.8 · recuperación
/** Códigos que obligan a releer (§5.4). */
export const CODIGOS_RECUPERACION: readonly string[] = ['VERSION_DESFASADA', 'ESTADO_PREVISION_INCOMPATIBLE', 'PREVISION_DE_RENTA'];

export type ClaseResultadoCobro = 'CONFIRMADO' | 'A' | 'B';

/** §9.8: A rechazo tipado definitivo; B resultado desconocido (sin respuesta, timeout, 5xx sin cuerpo); confirmado (2xx). */
export function clasificarRespuestaCobro(r: Respuesta<unknown>): ClaseResultadoCobro {
  if (r.tipo === 'OK') return 'CONFIRMADO';
  if (r.tipo === 'RECHAZADO') return 'A';
  return 'B';
}

/** true si un rechazo A obliga a releer la previsión y el contrato (§5.4). */
export function exigeRelectura(codigo: string): boolean {
  return CODIGOS_RECUPERACION.includes(codigo);
}

/** Estado observado de una previsión, en palabras. Una cancelación NUNCA se llama perdón (§5.4.7). */
export function textoEstadoObservado(p: Pick<PrevisionRenta, 'estado' | 'rama_cierre'> | null): string {
  if (p === null) return 'El cobro previsto ya no existe';
  const r: RamaCierre | null = p.rama_cierre;
  if (r === null) return 'Sigue abierto';
  if (r === 'COBRADA') return 'Consta cobrado';
  if (r === 'PERDONADA') return 'Perdonado';
  if (r === 'NO_COBRADA') return 'No se cobró';
  if (r === 'CANCELADA_POR_TERMINACION') return 'Cancelado · contrato terminado';
  if (r === 'CANCELADA_OTRA') return 'Cancelado';
  return 'Cerrado';
}

export type AccionRecuperacion = 'VER_CONTRATO' | 'VOLVER_A_COBRAR' | 'VOLVER_A_CARGAR' | 'NINGUNA';

export interface Recuperacion {
  /** B10: «Cobro no registrado: el contrato terminó» (solo con cancelación atribuida a W6). */
  pantalla: 'B10' | 'NO_REGISTRADO';
  titulo: string;
  /** Estado observado tras releer (C: informa, nunca confirma). null si la relectura falló. */
  estado: string | null;
  accion: AccionRecuperacion;
  /** Píldora de la cola (B10b) o aviso corto. */
  pildora: string;
}

/** Relectura de §5.4: la renta del contrato (L-REN-01) y su contrato (nombre y fin real). */
export type Relectura = { tipo: 'OK'; renta: RentaContrato; contrato: { nombre: string; fecha_fin_real: string | null } | null } | { tipo: 'FALLO' };

/**
 * §5.4 tras un rechazo A con relectura: B10 SOLO si la relectura da `CANCELADA_POR_TERMINACION` para ESA previsión;
 * cualquier otro estado observado es «No se ha registrado este cobro» con ese estado y su acción (nunca una confirmación
 * de la intención rechazada); relectura fallida: «Volver a cargar».
 */
export function recuperarTrasRechazo(previsionId: string, rl: Relectura, fechaTexto: (iso: string) => string = (x) => x): Recuperacion {
  if (rl.tipo !== 'OK') {
    return { pantalla: 'NO_REGISTRADO', titulo: TEXTO_NO_REGISTRADO, estado: null, accion: 'VOLVER_A_CARGAR', pildora: `${TEXTO_NO_REGISTRADO} · ${TEXTO_VOLVER_A_CARGAR}` };
  }
  const p = rl.renta.previsiones.find((x) => x.id === previsionId) ?? null;
  const estado = textoEstadoObservado(p);
  if (p !== null && p.rama_cierre === 'CANCELADA_POR_TERMINACION') {
    const nombre = rl.contrato?.nombre ?? null;
    const fin = rl.contrato?.fecha_fin_real ?? null;
    const quien = nombre ? `el contrato de ${nombre}` : 'el contrato';
    const cuando = fin ? ` el ${fechaTexto(fin)}` : '';
    return {
      pantalla: 'B10',
      titulo: `No se ha registrado el cobro. ${quien.charAt(0).toUpperCase()}${quien.slice(1)} terminó${cuando} y este cobro previsto ya no existe: se quitó al terminar el contrato. No se ha guardado nada.`,
      estado,
      accion: 'VER_CONTRATO',
      pildora: `Cobro no registrado · ${quien} terminó${cuando}`,
    };
  }
  const abierta = p !== null && p.rama_cierre === null && p.acciones.includes('COBRAR');
  return {
    pantalla: 'NO_REGISTRADO',
    titulo: TEXTO_NO_REGISTRADO,
    estado,
    accion: abierta ? 'VOLVER_A_COBRAR' : 'NINGUNA',
    pildora: `${TEXTO_NO_REGISTRADO} · ${estado}`,
  };
}

// ================================================================ sección D · rechazos (literal del servidor + acción)
export type AccionRechazo =
  | 'ELEGIR_OTRA_CUENTA' | 'FECHA_HOY_O_ANTERIOR' | 'RELEER_QUEDA' | 'SIN_SALIDA' | 'VER_PROPIETARIOS' | 'LE_DEBES'
  | 'FIN_DE_MES' | 'VER_COBROS_MES' | 'MESES_CERRADOS' | 'VER_COBROS_RENTA' | 'OTRO_ULTIMO_DIA' | 'SOLO_INFORMA'
  | 'FIN_PASADO' | 'MOTIVO' | 'NINGUNA';

const ACCION_RECHAZO: Record<string, { accion: AccionRechazo; falta: string | null }> = {
  CUENTA_DESCONOCIDA: { accion: 'ELEGIR_OTRA_CUENTA', falta: 'Falta: elegir otra cuenta' },
  CUENTA_SIN_CAPACIDAD: { accion: 'ELEGIR_OTRA_CUENTA', falta: 'Falta: elegir otra cuenta' },
  CUENTA_REPARTO_DISTINTO: { accion: 'ELEGIR_OTRA_CUENTA', falta: 'Falta: elegir otra cuenta' },
  REPARTO_PERIODO_DISTINTO: { accion: 'ELEGIR_OTRA_CUENTA', falta: 'Falta: elegir otra cuenta' },
  FECHA_FUTURA: { accion: 'FECHA_HOY_O_ANTERIOR', falta: 'Falta: una fecha de hoy o anterior' },
  IMPORTE_SUPERA_PENDIENTE: { accion: 'RELEER_QUEDA', falta: null },
  COBRO_SIN_PARTICIPACION_PROPIA: { accion: 'SIN_SALIDA', falta: 'No se puede cobrar esta renta' },
  TITULARIDAD_NO_DETERMINADA: { accion: 'VER_PROPIETARIOS', falta: null },
  OBLIGACION_COTITULAR_REQUERIDA: { accion: 'LE_DEBES', falta: null },
  PRORROGA_FIN_15_NO_ADMITIDO: { accion: 'FIN_DE_MES', falta: 'Falta: un fin de mes' },
  PRORROGA_NO_CLASIFICABLE: { accion: 'VER_COBROS_MES', falta: null },
  CONTRATO_PERIODO_CERRADO: { accion: 'MESES_CERRADOS', falta: null },
  TERMINACION_CON_COBROS_POSTERIORES: { accion: 'OTRO_ULTIMO_DIA', falta: 'Falta: un último día posterior al último cobro' },
  TERMINACION_MES_CONGELADO: { accion: 'VER_COBROS_RENTA', falta: null },
  TERMINACION_CON_VERSION_FUTURA: { accion: 'SOLO_INFORMA', falta: null },
  TERMINACION_NO_CLASIFICABLE: { accion: 'VER_COBROS_RENTA', falta: null },
  FIN_REAL_FUTURO: { accion: 'FIN_PASADO', falta: TEXTO_FALTA_FIN_PASADO },
  MOTIVO_AUSENTE: { accion: 'MOTIVO', falta: TEXTO_FALTA_MOTIVO },
};

export interface TextoRechazo {
  /** Caja roja: «No se ha …» y el literal del servidor. */
  caja: string;
  accion: AccionRechazo;
  /** Lo que falta bajo el botón (atenuado). */
  falta: string | null;
}

export type OperacionRenta = 'COBRO' | 'PERDON' | 'NO_COBRADA' | 'PRORROGA' | 'TERMINACION' | 'ALTA';

const ENCABEZADO: Record<OperacionRenta, string> = {
  COBRO: 'No se ha registrado.',
  PERDON: 'No se ha perdonado.',
  NO_COBRADA: 'No se ha guardado.',
  PRORROGA: 'No se ha prorrogado.',
  TERMINACION: 'No se ha terminado.',
  ALTA: 'No se ha guardado la renta.',
};

/** Sección D: literal del servidor + acción de la app. El rechazo descarta la intención (contrato §5.1). */
export function textoRechazo(op: OperacionRenta, codigo: string, mensaje: string, detalle?: Record<string, unknown>): TextoRechazo {
  const a = ACCION_RECHAZO[codigo] ?? { accion: 'NINGUNA' as AccionRechazo, falta: null };
  let extra = '';
  if (codigo === 'CONTRATO_PERIODO_CERRADO') {
    const meses = Array.isArray(detalle?.meses) ? (detalle?.meses as unknown[]).map(String) : [];
    if (meses.length > 0) extra = ` Meses cerrados: ${meses.join(', ')}.`;
  }
  return { caja: `${ENCABEZADO[op]} ${mensaje}${extra}`.trim(), accion: a.accion, falta: a.falta };
}

// ================================================================ B4 / B4b · detalle de E-M3-02
export interface DetalleRepartos {
  cuenta: { fecha: string; partes: { nombre: string; porcentaje: string; propio: boolean }[] };
  vivienda: { fecha: string; partes: { nombre: string; porcentaje: string; propio: boolean }[] };
}

export function detalleRepartos(d: Record<string, unknown> | undefined): DetalleRepartos | null {
  const c = d?.cuenta as DetalleRepartos['cuenta'] | undefined;
  const v = d?.vivienda as DetalleRepartos['vivienda'] | undefined;
  if (!c || !v || !Array.isArray(c.partes) || !Array.isArray(v.partes)) return null;
  return { cuenta: c, vivienda: v };
}

/** «50 % tú · 50 % Simón». */
export function textoPartes(partes: { nombre: string; porcentaje: string; propio: boolean }[]): string {
  return partes.map((x) => `${Number(x.porcentaje).toLocaleString('es-ES', { maximumFractionDigits: 2 })} % ${x.propio ? 'tú' : x.nombre}`).join(' · ');
}

// ================================================================ (d) §9.1 · estimación (A10, A12) y resultado
export interface Estimacion {
  /** «Podrían dejar de preverse: n meses»: abiertas, sin cobros y con fecha esperada posterior al nuevo fin. */
  podrianDejar: PrevisionRenta[];
  /** «Con cobros: se revisarán»: abiertas parcialmente cubiertas posteriores al nuevo fin. */
  conCobros: PrevisionRenta[];
}

/** §9.1: solo con L-REN-01. Si no se puede determinar (sin lectura o sin fecha), null y la línea no se muestra. */
export function estimarFin(renta: RentaContrato | null, nuevoFin: string | null): Estimacion | null {
  if (!renta || !nuevoFin || renta.estado_renta !== 'OK') return null;
  const abiertas = renta.previsiones.filter((p) => p.estado === 'ABIERTA' && p.rama_cierre === null && p.fecha_esperada > nuevoFin);
  return {
    podrianDejar: abiertas.filter((p) => Number(p.cubierto) === 0),
    conCobros: abiertas.filter((p) => Number(p.cubierto) > 0),
  };
}

export function textoPodrianDejar(n: number): string {
  return `Podrían dejar de preverse: ${n} ${n === 1 ? 'mes' : 'meses'}`;
}

/** Resultado (§9.1, después de confirmar): lo que el servidor ha hecho, nunca la estimación. */
export interface ResultadoServidor {
  canceladas: number | null;
  conservadas: number | null;
  modificadas: number | null;
  creadas: number | null;
  /** De dónde sale: la respuesta de W5/W6 o la relectura de L-REN-01. */
  fuente: 'RESPUESTA' | 'RELECTURA' | 'DESCONOCIDA';
}

const longitud = (v: unknown): number | null => (Array.isArray(v) ? v.length : null);

/** W6: la respuesta trae `canceladas` salvo en un replay (vacías, `idempotente`); entonces manda la relectura. */
export function resultadoTerminacion(r: ResultadoTerminacionRenta, relectura: RentaContrato | null): ResultadoServidor {
  const conservadas = relectura ? relectura.previsiones.filter((p) => p.rama_cierre !== 'CANCELADA_POR_TERMINACION').length : null;
  if (!r.idempotente && Array.isArray(r.canceladas)) {
    return { canceladas: r.canceladas.length, conservadas, modificadas: longitud(r.modificadas), creadas: null, fuente: 'RESPUESTA' };
  }
  if (relectura) {
    const canceladas = relectura.previsiones.filter((p) => p.rama_cierre === 'CANCELADA_POR_TERMINACION').length;
    return { canceladas, conservadas, modificadas: null, creadas: null, fuente: 'RELECTURA' };
  }
  return { canceladas: null, conservadas: null, modificadas: null, creadas: null, fuente: 'DESCONOCIDA' };
}

export function resultadoProrroga(r: ResultadoProrrogaRenta): ResultadoServidor {
  return { canceladas: null, conservadas: null, modificadas: longitud(r.modificadas), creadas: longitud(r.nuevas), fuente: 'RESPUESTA' };
}

export function lineasResultado(r: ResultadoServidor): string[] {
  const l: string[] = [];
  if (r.creadas !== null) l.push(`Cobros previstos creados: ${r.creadas}`);
  if (r.canceladas !== null) l.push(`Cobros previstos quitados: ${r.canceladas}`);
  if (r.conservadas !== null) l.push(`Cobros previstos que se conservan: ${r.conservadas}`);
  if (r.modificadas !== null) l.push(`Cobros previstos modificados: ${r.modificadas}`);
  if (l.length === 0) l.push('Hecho. Vuelve a cargar el contrato para ver sus cobros.');
  return l;
}

// ================================================================ (e) L2 · «Lleva / Duró»
function plural(n: number, uno: string, varios: string): string {
  return `${n} ${n === 1 ? uno : varios}`;
}

/** «2 años y 2 meses», «5 meses», «6 días». */
export function textoTiempo(d: Pick<DuracionContrato, 'anios' | 'meses' | 'dias'>): string {
  const partes: string[] = [];
  if (d.anios > 0) partes.push(plural(d.anios, 'año', 'años'));
  if (d.meses > 0) partes.push(plural(d.meses, 'mes', 'meses'));
  if (partes.length === 0) return plural(d.dias, 'día', 'días');
  return partes.join(' y ');
}

/** L2 (§9.4): «Lleva X · desde el inicio» (vigente) o «Duró X · desde el inicio» (finalizado); null = la línea no se muestra. */
export function textoDuracion(d: DuracionContrato | null | undefined): { etiqueta: string; valor: string } | null {
  if (!d) return null;
  return { etiqueta: d.modo === 'DURO' ? 'Duró' : 'Lleva', valor: `${textoTiempo(d)} · desde el inicio` };
}

// ================================================================ filas de renta, A11, A2 y B3 (D-M3-08)
/** L-REN-02: la fila es la previsión de una renta. */
export const esFilaRenta = (f: { codigo?: string | null }): boolean => f.codigo === 'PREVISION_DE_RENTA';

/**
 * B1 en Pendientes e Inicio: la fila de renta ofrece «Cobrado» solo con las rentas disponibles, el contrato conocido y la
 * previsión abierta; si la admisión leída con las filas cae en la fila 2 de §9.5, el gesto queda deshabilitado. La
 * decisión de lo que hace el gesto sigue siendo `decidirGesto` en el momento de deslizar.
 */
export function ofreceGestoRenta(f: { codigo?: string | null; contrato_id?: string | null; estado: string }, conRentas: boolean, cache?: AdmisionCobro): boolean {
  if (!esFilaRenta(f)) return false;
  if (!conRentas) return false;
  if (!f.contrato_id) return false;
  if (f.estado !== 'ABIERTA') return false;
  if (cache && decidirGesto({ tipo: 'OK', datos: cache }).fila === 2) return false;
  return true;
}

/** Código interno de la categoría fija de las rentas (G2): la app la reconoce por código, nunca por nombre. */
export const CODIGO_ALQUILER = 'ALQUILER';

/** A11/A11b: la categoría es la raíz de alquileres o está dentro de ella, a cualquier profundidad. */
export function esRamaAlquiler(porId: ReadonlyMap<string, { id: string; parent_id: string | null; codigo: string | null }>, id: string): boolean {
  return raizAlquiler(porId, id) !== null;
}

/** El nodo de la rama (la propia categoría o un antepasado) que lleva el código de alquileres; null si no lo hay. */
export function raizAlquiler<N extends { id: string; parent_id: string | null; codigo: string | null }>(porId: ReadonlyMap<string, N>, id: string): N | null {
  let n = porId.get(id);
  for (let pasos = 0; n && pasos < 64; pasos += 1) {
    if (n.codigo === CODIGO_ALQUILER) return n;
    n = n.parent_id ? porId.get(n.parent_id) : undefined;
  }
  return null;
}

/**
 * A11/A11b: con las rentas disponibles, un INGRESO cuya categoría es de la rama de alquileres no se registra sin contrato.
 * Devuelve el nodo raíz de alquileres (para el texto de A11b) o null si no hay bloqueo. Con el flag apagado, nunca bloquea.
 */
export function bloqueoAlquilerSinContrato<N extends { id: string; parent_id: string | null; codigo: string | null }>(conRentas: boolean, tipo: string, porId: ReadonlyMap<string, N> | null, categoriaId: string | null): N | null {
  if (!conRentas) return null;
  if (tipo !== 'INGRESO') return null;
  if (!porId || !categoriaId) return null;
  return raizAlquiler(porId, categoriaId);
}

export const TEXTO_A11 = 'Un alquiler solo se registra con su contrato. Esta categoría es la de las rentas. Crea el contrato y el cobro saldrá en Pendientes.';
export const TEXTO_A11_FALTA = 'Falta: el contrato';
/** A11b: «“Habitaciones” está dentro de “Alquileres”, así que también es un alquiler.» */
export function textoA11b(sub: string, raiz: string): string {
  return `«${sub}» está dentro de «${raiz}», así que también es un alquiler. Un alquiler solo se registra con su contrato. Crea el contrato y el cobro saldrá en Pendientes.`;
}

/** La parte propia primero (como la lámina: «50 % tuya · 50 % Simón»); el resto en el orden del servidor. */
const propioPrimero = <T extends { propio: boolean }>(partes: T[]): T[] => [...partes.filter((x) => x.propio), ...partes.filter((x) => !x.propio)];
const pct = (v: string) => `${Number(v).toLocaleString('es-ES', { maximumFractionDigits: 2 })} %`;

/** A2 · «50 % tuya · 50 % Simón» (titularidad de la vivienda). */
export function textoRepartoVivienda(partes: { propio: boolean; nombre: string; porcentaje: string }[]): string {
  return propioPrimero(partes).map((x) => `${pct(x.porcentaje)} ${x.propio ? 'tuya' : x.nombre}`).join(' · ');
}

/** A2 · «50 % tú · 50 % Simón» (participaciones de la cuenta); «solo tuya» si es toda tuya. */
export function textoRepartoCuenta(partes: { propio: boolean; nombre: string; porcentaje: string }[] | null): string | null {
  if (!partes || partes.length === 0) return null;
  if (partes.length === 1 && partes[0].propio) return 'solo tuya';
  return propioPrimero(partes).map((x) => `${pct(x.porcentaje)} ${x.propio ? 'tú' : x.nombre}`).join(' · ');
}

/** A2 · «190,00 € de 380,00 €»; null si el servidor no lo determina (la línea no se muestra). */
export function textoTuParte(tuParte: string | null | undefined, esperado: string | null): string | null {
  if (tuParte === null || tuParte === undefined || esperado === null) return null;
  return `${eurTexto(tuParte)} de ${eurTexto(esperado)}`;
}

const eurTexto = (v: string) => `${Number(v).toLocaleString('es-ES', { minimumFractionDigits: 2, maximumFractionDigits: 2 })} €`;

/**
 * B2/B3 · partes de un cobro de renta en Día a día con L-ACT (`actores` del detalle) y la parte propia del detalle: «Tu
 * parte» y «Parte de ‹nombre›». Con un solo cotitular su parte es el total menos la tuya (exacta al céntimo); con varios,
 * el detalle no trae el reparto entre ellos y se da una sola línea «Parte de los demás». Sin `actores`, nada.
 */
export function partesCobroRenta(total: string | null, tuParte: string | null, actores: { propio: boolean; nombre: string }[] | undefined): { etiqueta: string; importe: string }[] {
  if (!actores || actores.length === 0 || total === null || tuParte === null) return [];
  const otros = [...new Map(actores.filter((a) => !a.propio).map((a) => [a.nombre, a])).values()];
  const resto = ((Math.round(Number(total) * 100) - Math.round(Number(tuParte) * 100)) / 100).toFixed(2);
  const filas = [{ etiqueta: 'Tu parte', importe: tuParte }];
  if (otros.length === 1) filas.push({ etiqueta: `Parte de ${otros[0].nombre}`, importe: resto });
  else if (otros.length > 1 && Number(resto) !== 0) filas.push({ etiqueta: 'Parte de los demás', importe: resto });
  return filas;
}

// ================================================================ fechas de prórroga y terminación
function ultimoDiaDelMes(anio: number, mes: number): number {
  return new Date(Date.UTC(anio, mes, 0)).getUTCDate();
}
const iso = (a: number, m: number, d: number) => `${String(a).padStart(4, '0')}-${String(m).padStart(2, '0')}-${String(d).padStart(2, '0')}`;

/** «Prorrogar un año»: SIEMPRE el último día del mes, un año después del fin actual (W5 explícita; nunca el día 15). */
export function finProrrogaUnAnio(finActual: string): string {
  const [a, m] = finActual.split('-').map(Number);
  return iso(a + 1, m, ultimoDiaDelMes(a + 1, m));
}

export function esUltimoDiaDelMes(f: string): boolean {
  const [a, m, d] = f.split('-').map(Number);
  return d === ultimoDiaDelMes(a, m);
}

/** «Fin de mes / Día 15» (A10): el día elegido dentro del mes de la fecha. */
export function ajustarDia(f: string, opcion: 'FIN_DE_MES' | 'DIA_15'): string {
  const [a, m] = f.split('-').map(Number);
  return opcion === 'DIA_15' ? iso(a, m, 15) : iso(a, m, ultimoDiaDelMes(a, m));
}

/** Último día propuesto al terminar: hoy si es fin de mes; si no, el último día del mes anterior. */
export function ultimoDiaPropuesto(hoy: string): string {
  if (esUltimoDiaDelMes(hoy)) return hoy;
  const [a, m] = hoy.split('-').map(Number);
  const am = m === 1 ? a - 1 : a;
  const mm = m === 1 ? 12 : m - 1;
  return iso(am, mm, ultimoDiaDelMes(am, mm));
}

// ================================================================ filas, tareas y textos de pantalla
const MESES = ['enero', 'febrero', 'marzo', 'abril', 'mayo', 'junio', 'julio', 'agosto', 'septiembre', 'octubre', 'noviembre', 'diciembre'];

/** «2026-12» → «diciembre 2026». */
export function textoMes(claveMes: string): string {
  const [a, m] = claveMes.split('-').map(Number);
  return `${MESES[m - 1] ?? claveMes} ${a}`;
}

/** Fila de renta en Pendientes (B1/B6): «Renta ALLE · diciembre» con el nombre del contrato y el mes de la ocurrencia. */
export function tituloFilaRenta(contrato: string, fecha: string | null): string {
  const mes = fecha ? MESES[Number(fecha.slice(5, 7)) - 1] : null;
  return mes ? `Renta ${contrato} · ${mes}` : `Renta ${contrato}`;
}

/** Título de un cobro previsto: «Renta diciembre 2026», «Renta junio 2027 · medio mes», «… · resto del mes». */
export function tituloPrevision(p: Pick<PrevisionRenta, 'clave_mes' | 'tipo'>): string {
  const base = `Renta ${textoMes(p.clave_mes)}`;
  if (p.tipo === 'MEDIO_MES') return `${base} · medio mes`;
  if (p.tipo === 'COMPLEMENTARIA') return `${base} · resto del mes`;
  return base;
}

/** Estado de un cobro previsto en A2 / B7 (cerrado: su rama; abierto: lo que queda). */
export function lineaPrevision(p: PrevisionRenta, fechaTexto: (iso: string) => string = (x) => x): string {
  if (p.rama_cierre !== null) return textoEstadoObservado(p);
  const vence = `${p.vencida ? 'Venció' : 'Vence'} el ${fechaTexto(p.fecha_esperada)}`;
  if (Number(p.cubierto) > 0 && p.importe_esperado !== null) return `Cobrado ${p.cubierto} de ${p.importe_esperado} · ${vence.toLowerCase()}`;
  return vence;
}

/** C1: «1.er aviso» (día 1 del mes anterior al último día) o «2.º aviso» (día 1 del mes del último día). */
export function textoAviso(t: Extract<TareaAlquiler, { tipo: 'FIN_CONTRATO' }>): string {
  return t.aviso.slice(0, 7) === t.fecha_fin_prevista.slice(0, 7) ? '2.º aviso' : '1.er aviso';
}

export function tituloTarea(t: TareaAlquiler): string {
  return t.tipo === 'FIN_CONTRATO' ? `Termina el contrato · ${t.contrato_nombre}` : `Completa la renta · ${t.contrato_nombre}`;
}

/**
 * Lo que dice el resultado de un cobro (B1b, B3c): sale del hecho y de la lista de obligaciones de la respuesta, NUNCA de
 * `modo` (contrato §3: W3 → W2 en el replay sin cambio visible).
 */
export function resumenCobro(r: ResultadoCobroRenta): { total: string; tuParte: string | null; otras: { nombre: string; importe: string }[]; debes: { nombre: string; importe: string; tercero_id: string | null }[] } {
  const actores = new Map((r.actores ?? []).map((a) => [a.actor_id, a]));
  const total = r.atribuciones.reduce((s, x) => s + Math.round(Number(x.importe) * 100), 0);
  const propias = r.atribuciones.filter((x) => actores.get(x.actor_id)?.propio === true);
  const tuParte = propias.length > 0 ? (propias.reduce((s, x) => s + Math.round(Number(x.importe) * 100), 0) / 100).toFixed(2) : null;
  const otras = r.atribuciones.filter((x) => actores.get(x.actor_id)?.propio !== true).map((x) => ({ nombre: actores.get(x.actor_id)?.nombre ?? 'Otra persona', importe: x.importe }));
  const debes = r.obligaciones.map((o) => ({ nombre: actores.get(o.actor_id)?.nombre ?? 'Otra persona', importe: o.importe, tercero_id: actores.get(o.actor_id)?.tercero_id ?? null }));
  return { total: (total / 100).toFixed(2), tuParte, otras, debes };
}
