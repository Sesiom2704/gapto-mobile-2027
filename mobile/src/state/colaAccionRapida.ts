// ============================================================
// GAPTO MOBILE 2027
// Fichero: colaAccionRapida.ts
// Ruta: mobile/src/state/colaAccionRapida.ts
// Descripción: COLA-AR v1.0 (F05 §70.A; AJ-F0507G7-01..06): cola de las acciones rápidas FINANCIERAS a nivel de app, fuera de cualquier componente. Una intención nace al soltar el swipe con un `intencion_id` único que se persiste y se reutiliza en todo reenvío y reconciliación; nunca se genera otro para el mismo swipe (A.2). Estados de A.3: EN_PLAZO (0–5 s, se puede deshacer), CANCELADA (nunca se envía), PENDIENTE_DE_ENVIO, ENVIADA, CONFIRMADA (2xx: la API responde tras el COMMIT), RECHAZADA (4xx definitivo con su motivo), NO_ENVIADA (la comprobación de conexión previa a la escritura falló: la escritura no se intentó) y RESULTADO_DESCONOCIDO (se envió y no hubo respuesta). Ciclo de vida de A.4: desmontar o navegar en EN_PLAZO no cancela ni adelanta nada (la intención vive aquí); NUNCA se envía antes del plazo; en segundo plano no se envía nada y, al volver a la MISMA instancia, si el plazo no ha vencido sigue la cuenta atrás y si ha vencido se PREGUNTA «Enviar / Descartar» (nunca envío automático tras una ausencia); al REABRIR (instancia nueva tras cierre o muerte del proceso), toda intención restaurada aún no enviada se PREGUNTA siempre, aunque conserve plazo (enmienda de §70.A.4, decisión de Moisés del 2026-10-29); RESULTADO_DESCONOCIDO se reconcilia con la misma identidad, en primer plano, por reenvío idempotente, y nunca se presenta como éxito ni como fallo antes de reconciliar; NO_ENVIADA ofrece «Reintentar» con la misma identidad, sin reintento automático. «No hubo» (omitir, decisión 1 de Moisés del 2026-10-29, sin tocar el servidor): el servidor no tiene replay de éxito, así que ante un 409 de un reintento (o del reenvío de una reconciliación) se LEE la previsión: OMITIDA → CONFIRMADA; cualquier otro estado → RECHAZADA con su motivo; si la lectura no responde, sigue en RESULTADO_DESCONOCIDO. La lectura se hace DESPUÉS de la respuesta del reenvío (recorrido real del servidor, AJ-F0507G8-16: `omitir` → `_terminar` → `_tocar` → `tocar_prevision`, un UPDATE condicionado por `row_version` que toma el bloqueo de fila): si un envío anterior ya tocó la fila, el reenvío espera a que termine y responde VERSION_DESFASADA o ESTADO_PREVISION_INCOMPATIBLE; si el anterior llega después, es él quien recibe el 409 sin escribir. La lectura ve así el estado tras ambos envíos; no garantiza nada frente a cambios posteriores de otra sesión. Persistencia mínima en el dispositivo (A.4): tipo, ids, importe, cuenta, payload de la petición, `intencion_id`, instante y estado; nunca tokens ni secretos.
// Versión: 0.1.0 (F05-D056 paso 2, COLA-AR v1.0)
// Versión: 0.2.0 (pre-S2, AJ-F0507G8-01/02, cumplimiento de §70.A): (1) la persistencia de PENDIENTE_DE_ENVIO y de ENVIADA se ESPERA antes de enviar; si no se puede guardar, NO_ENVIADA y no se envía (antes se escribía sin esperar y un cierre justo tras el POST podía dejar EN_PLAZO guardado). (2) La cola es POR IDENTIDAD: `ejecutor.identidad()` (URL base + owner servido, de `GET /v1/yo`) sustituye a la comprobación de conexión y da la clave de almacén `gapto.cola_ar.v2:<identidad>`; nunca se restaura ni se envía una intención de otra identidad. Si la identidad servida cambia (al enviar, al reconciliar o al volver a primer plano), las intenciones vivas se guardan con la suya (las aún no enviadas, como pregunta «Enviar / Descartar») y se cargan las de la nueva. Sin identidad no se restaura nada ni se envía.
// Versión: 0.3.1 (pre-S2, AJ-F0507G8-16): solo comentario; la justificación de la lectura de «No hubo» se ajusta al recorrido real del servidor (`_tocar`/`tocar_prevision`, no `bloquear_prevision`).
// Versión: 0.5.0 (pre-S2, dictamen de la consulta 10, AJ-F0507G10-01; enmienda prospectiva de §70.A.4, decisión de Moisés del 2026-10-29): toda intención cargada del almacén (de una instancia anterior de la app o de otro owner) y aún no enviada —EN_PLAZO, con o sin plazo, y PENDIENTE_DE_ENVIO, que nunca llegó al POST porque ENVIADA se guarda antes— queda como pregunta «Enviar / Descartar»: nunca reanuda la cuenta atrás ni sale sola. Así, un «Deshacer» cuyo guardado se perdió al morir la app solo hace reaparecer la pregunta. «Enviar» sobre una restaurada que aún conserva plazo reanuda la cuenta atrás (con «Deshacer») y sale al vencer, nunca antes. ENVIADA (pudo salir) sigue como RESULTADO_DESCONOCIDO y se reconcilia. El retorno desde segundo plano en la misma instancia no cambia.
// Versión: 0.4.0 (pre-S2, dictamen de la consulta 9, AJ-F0507G9-01, BLOQUEANTE; hallazgos del explorador de intercalaciones de la consulta 10): (1) una reconciliación nunca se queda sin temporizador: si la app volvió durante una espera, el temporizador que programó `alPrimerPlano()` podía vencer con la reconciliación anterior aún en vuelo y perderse; ahora, al terminar cada `reconciliar()`, si la intención sigue en RESULTADO_DESCONOCIDO con la app delante, sin temporizador y sin nada en vuelo, se vuelve a programar (`seguirSiParada`). (2) La identidad se adopta SOLO tras leer lo guardado: si la lectura falla no se adopta (antes se tomaba por lista vacía y la siguiente escritura borraba lo guardado), y mientras se lee no se escribe nada con esa identidad. (3) Al cargar lo guardado, una intención viva guardada prevalece sobre una de la misma fila lanzada antes de la carga y aún sin enviar (antes se saltaba la guardada y la siguiente escritura la borraba). (4) «En vuelo» es por intención, no por fila: un envío de la intención desplazada en (3) que aún espera no bloquea el plazo, la pregunta ni la reconciliación de la guardada (nunca sale: su guarda previa al POST ve que ya no es la vigente). (5) Un cambio de owner servido interrumpe desde su primera línea, como una ausencia, todo envío o reconciliación en curso: antes, un envío que esperaba el guardado de PENDIENTE_DE_ENVIO seguía (la identidad aún no se había soltado), guardaba ENVIADA con la pregunta puesta y, al volver con el owner, se reconciliaba y salía sin preguntar.
// Versión: 0.6.0 (F06 T4 · D-C7-10, mandato 7041970a…; Q3-Hd v1.2 candidato): ruta `PAGO_CUOTA` (W-HIP-02). Se reconcilia SOLO por identidad: el reenvío con la misma intención y el mismo payload confirma con el 2xx propio (`idempotente: true`); un rechazo (`CUOTA_NO_PENDIENTE`, `VERSION_DESFASADA`…) es RECHAZADA con su texto aunque la cuota conste pagada por otra intención; nunca se lee la previsión para confirmar (AJ-DC710-03).
// Versión: 0.7.0 (F06-04a M3 (mandato 0e9c3045…, contrato v0.4 cc3e8185…)): ruta `COBRO_RENTA` (W2/W3, cola exclusiva de X-02) que sigue a `PAGO_CUOTA`: misma intención y mismo payload congelados en todo reenvío; se reconcilia SOLO por identidad (un 2xx, también `idempotente: true`, confirma). Un rechazo tipado es la situación A de §9.8: nunca se reenvía ni se crea otra intención; ante `VERSION_DESFASADA`, `ESTADO_PREVISION_INCOMPATIBLE` o `PREVISION_DE_RENTA` se relee la renta y el contrato (`ejecutor.releerRenta`) y el aviso dice lo de §5.4 (B10b SOLO con `CANCELADA_POR_TERMINACION` de esa previsión; si no, «No se ha registrado este cobro» con el estado observado, que nunca confirma la intención; relectura fallida: «Volver a cargar»). `RUTA_NO_DISPONIBLE` (ruta inexistente con el flag apagado, §9.7.5): «No disponible», sin reintento. Un resultado desconocido sigue siendo RESULTADO_DESCONOCIDO («Comprobando el cobro…»), nunca «No se ha registrado».
// Versión: 0.8.0 (F06-17 KO-SWIPE, decisión 17i; enmienda C1 «solo ACTIVAS» v0.9, frontera R1): SOLO en la ruta `PAGO_CUOTA`. LR-KS-E (relectura de la misma lista de origen antes de encolar; respuestas de peticiones superadas descartadas, R1-a), LR-KS-T (antes de cruzar la frontera; negativa semántica → RECHAZADA local terminal, fallo técnico → NO_ENVIADA), origen de lista guardado con la intención (`origenLista`), `motivoLocal`, RECHAZADA persistida y restaurada, fallo de persistir ENVIADA = posiblemente enviada salvo almacén que declare `excluyeEscrituraTardia` (R1-12a/b/c), monotonía durable (esperar las escrituras pendientes antes de reclasificar o reconciliar; R1-12d). Las demás rutas conservan su conducta.
// Versión: 0.7.0-OP8 [numeración de la rama t6-t5-e5-op8; integrada en la 0.8.0] (F06 T5 · E5 op 8 mínima, parte B, B7; CONTRATO_E5_OP8_MIN v0.2.3 §3.6 y decisión C-6; precisiones PE-V023-01..03 del dictamen v023): extensión NOMINAL para las rutas `FIANZA_R`, `FIANZA_D` y `FIANZA_V`, SOLO en una instancia configurada con `CONFIG_FIANZA` (partición propia `gapto.cola_ar.fianza.v1:<identidad>`, clave de fila `<ruta>:<contrato_id>`). En esa partición: (A) estado `BLOQUEADA` durable (se guarda y se restaura con su identidad; `lanzar()` no admite otra intención en la fila; `cerrar()` y `descartar()` no la quitan; solo sale por una respuesta concluyente a un reenvío de la MISMA intención); (B) almacén ilegible bloqueante: un error de lectura, un JSON inválido o un JSON válido con estructura inválida (no es lista, estado desconocido, campos esenciales ausentes o claves de fila duplicadas) no se adopta, no se sobrescribe y no deja enviar nada (`ilegible()`); (C) clasificación de las respuestas: 2xx → CONFIRMADA; rechazo tipado con UN solo envío acreditado (`envios = 1` y sin duda: sin reinicio, restauración ni fallo de persistencia de por medio) → RECHAZADA; tras un resultado desconocido, solo los concluyentes (FIANZA_YA_EXISTE, DEPOSITO_YA_EXISTE, DEPOSITO_LIQUIDADO, RECUPERACION_SUPERA_DEPOSITO, IMPORTE_NO_VALIDO, ENTRADA_INVALIDA) → RECHAZADA y cualquier otro tipado → BLOQUEADA (M-14); FIANZA_INCONSISTENTE e IDENTIDAD_REUTILIZADA_CON_OTRA_INTENCION → BLOQUEADA siempre; sin código tipado → RESULTADO_DESCONOCIDO. PE-V023-01: la persistencia se ESPERA antes de CADA POST, también en los reenvíos de la reconciliación y de «Reintentar» sobre una BLOQUEADA (si falla, ese POST no sale y la intención se conserva en su estado; una ya enviada nunca vuelve a ser descartable) y las escrituras del almacén se serializan (una antigua no pisa una más nueva). La instancia histórica (sin configuración, `gapto.cola_ar.v2`) y sus rutas no cambian; el tratamiento de JSON ilegible de la partición histórica tampoco (riesgo existente fuera de alcance, R-CON-07).
// Versión: 0.9.0 (F06 1217t B4 [F06-27]; rebase de cand/1217i-b4 sobre main 202f333 + C1B): une KO-SWIPE (0.8.0: LR-KS, RECHAZADA local de PAGO_CUOTA) con la op 8 fianza (0.7.0-OP8 a 0.8.0 de A4: partición nominal, C-6, H-MAP-01, PE-V023); `lanzar` aplica primero las guardas de la partición (retirada, almacén ilegible) y después el encolado de KO-SWIPE; sin otro cambio que la unión.
// Versión: 0.10.0 (F06 1219 B4-GUARDA-01 [F06-27], decisión 17aj; contrato B4 v0.4 §2, §2.1, §2.2, §2.4): guarda bilateral de partición. (1) `lanzar` y `encolar` rechazan (`false`, antes de persistir o enviar) toda ruta que no esté en la lista cerrada de su partición (`colaParticion.ts`; marcador `GUARDA-01`). (2) `adoptar` clasifica el almacén en los siete estados de §2.1 en las DOS particiones: los estados 4-6 (JSON inválido, estructura incompatible o no canónica, error de lectura) marcan la partición ilegible, no se adoptan y nunca se sobrescriben (ILEGIBLE ≠ VACÍO, también en la histórica: antes `catch { guardadas = []; }` vaciaba y sobrescribía, H-B4v3-02); en el estado 3 solo los registros propios válidos entran en la lista y los ajenos o desconocidos se CONSERVAN como subcadena exacta (`conservados`), sin estado, plazo ni POST. (3) `escribirAhora` reescribe los conservados literalmente delante de los propios y no escribe si la partición es ilegible (§2.2). Sin migración, reparación ni heurística; la partición de fianzas conserva su rechazo de un propio con estructura inválida. La relectura de `relecturaAcreditaFallo` y las guardas de B4-S4 no cambian.
// Versión: 0.3.0 (pre-S2, dictamen de la consulta 8 v1.1, AJ-F0507G8-13, BLOQUEANTE; cumplimiento de §70.A.4): corrige la carrera reproducida por la revisora (vence el plazo en primer plano → `enviar()` espera la identidad → la app pasa a segundo plano → la identidad llega → se enviaba igual). Ahora se cuentan las ausencias (`alSegundoPlano`, también «inactive» de iOS en el adaptador) y, tras CADA espera (identidad, guardado de PENDIENTE_DE_ENVIO, guardado de ENVIADA) y justo ANTES del POST, se recomprueban primer plano, que no haya habido ausencia desde que empezó el envío, la vigencia de la intención y la identidad. Si hubo ausencia antes de enviar, la intención se conserva y queda como pregunta «Enviar / Descartar» al volver; nunca se envía en segundo plano. La reconciliación hace lo mismo antes de cada reenvío y, si hubo ausencia, espera a volver a primer plano.
// Versión: 0.7.1-OP8 [numeración de la rama t6-t5-e5-op8; integrada en la 0.8.0] (F06 T5 · op 8, H-MAP-01; PROPUESTA_HMAP01 v0.1, pendiente de mandato N1): `retirar()` deja la instancia sin autoridad sobre su partición (no envía, no reconcilia, no adopta y no encola escrituras; las ya encoladas terminan y la promesa se resuelve con la cadena vacía) y `esperarAntes(p)` hace que la adopción del almacén de la partición bloqueante espere a `p`. Sin retirar, nada cambia.
// Versión: 0.8.0 (F06 0912L tanda A · A4, rama ta-a4-fianzas, mandato 7c343d8b…; contrato §A4.1 bis): integra la op 8 v1 (ac821b5) con la ruta `COBRO_RENTA` de M3. Resolución FUNCIONAL y solo de unión: `RutaCola` reúne `COBRO_RENTA` y `FIANZA_R/D/V`; la partición de fianzas (instancia con `CONFIG_FIANZA`, rama `bloqueante` de `resolver`, evaluada ANTES) y la cola COBRO_RENTA (instancia histórica, `rechazoCobroRenta`) no comparten almacén ni rama de decisión. Coexistencia demostrada en `__tests__/a4_coexistencia_cola_ar.test.ts`. Ninguna lógica de ninguna de las dos cambia.
// ============================================================

import type { Respuesta } from '../api/cliente';
import { CODIGO_RUTA_NO_DISPONIBLE, TEXTO_NO_DISPONIBLE } from '../api/rentas';
import { diaMesAnioIso } from '../domain/fechas';
import { exigeRelectura, recuperarTrasRechazo, textoRechazo, type Relectura } from '../domain/rentas';
import { admite, clasificarAlmacen, TIPOS_POR_PARTICION } from './colaParticion';

/** Plazo de «Deshacer» (SWIPE-RULE, F05 §60.4: 5 s). */
export const PLAZO_DESHACER_MS = 5000;
/** Esperas entre reconciliaciones de un resultado desconocido (en primer plano). */
export const ESPERAS_RECONCILIACION_MS = [2000, 5000, 15000, 30000];
/** Prefijo de la clave de la persistencia en el dispositivo; la clave lleva la identidad (AJ-F0507G8-02). */
export const CLAVE_ALMACEN = 'gapto.cola_ar.v2';
/** Lista de la que salió el gesto de una cuota (LR-KS relee esa misma lista; no viaja en el payload ni en la huella). */
export type OrigenLista = 'INICIO' | 'PENDIENTES';
/** Fila mínima de una lista de previsiones que LR-KS necesita (la fila completa es `FilaPrevision`). */
export interface FilaLrKs {
  id: string;
  cuota?: { financiacion_id: string | null; swipe_disponible: boolean; sin_dudas: boolean } | null;
}
/** Resultado de releer la lista: TODAS las secciones aplanadas, o fallo técnico (timeout, transporte, forma inválida). */
export type LecturaLista = { tipo: 'OK'; filas: FilaLrKs[] } | { tipo: 'FALLO' };
export type VeredictoLrKs = 'POSITIVA' | 'NEGATIVA' | 'TECNICO';
/** Motivos locales distintos entre sí y del rechazo del servidor (R1-19, R1-22; literales a fijar por el mandato). */
export const MOTIVO_LOCAL_NO_DISPONIBLE = 'NO_DISPONIBLE_AL_TRANSMITIR';
export const MOTIVO_LOCAL_ORIGEN = 'ORIGEN_NO_ACREDITADO';
export const MENSAJE_GESTO_NO_DISPONIBLE = 'Este pago ya no se puede hacer con el gesto. Ábrelo desde la cuota.';
export const MENSAJE_GESTO_NO_COMPROBADO = 'No se ha podido comprobar la cuota. Inténtalo de nuevo.';

/**
 * R1-b y condiciones 7-8 de §3.6: exactamente UNA fila con el `prevision_id` del gesto en toda la respuesta, la misma
 * financiación, `swipe_disponible === true` y `sin_dudas === true`. Ausente, duplicada o distinta = negativa (fail-closed);
 * lectura fallida o de forma inválida = técnico (ni autoriza ni acredita indisponibilidad, R1-21).
 */
export function evaluarLrKs(lec: LecturaLista, previsionId: string, financiacionId: string): VeredictoLrKs {
  if (!lec || lec.tipo !== 'OK' || !Array.isArray(lec.filas)) return 'TECNICO';
  const filas = lec.filas.filter((f) => f && f.id === previsionId);
  if (filas.length !== 1) return 'NEGATIVA';
  const q = filas[0].cuota;
  if (!q || !financiacionId || q.financiacion_id !== financiacionId) return 'NEGATIVA';
  return q.swipe_disponible === true && q.sin_dudas === true ? 'POSITIVA' : 'NEGATIVA';
}

export const claveDe = (identidad: string) => `${CLAVE_ALMACEN}:${identidad}`;
/** C-6: partición propia de las fianzas (op 8). */
export const CLAVE_ALMACEN_FIANZA = 'gapto.cola_ar.fianza.v1';

/** C-6: configuración de una instancia de la cola. Sin ella, la cola histórica sin cambios. */
export interface ConfigCola {
  /** Prefijo de la clave del almacén (la clave lleva además la identidad). */
  prefijo: string;
  /** Partición bloqueante (fianzas): BLOQUEADA durable, almacén ilegible bloqueante y clasificación de §3.6 C. */
  bloqueante: boolean;
  /** B4-GUARDA-01: lista cerrada de rutas de la partición. Ausente: la de su partición (`bloqueante` = fianzas; si no, la histórica). */
  tipos?: readonly RutaCola[];
}
export const CONFIG_FIANZA: ConfigCola = { prefijo: CLAVE_ALMACEN_FIANZA, bloqueante: true, tipos: TIPOS_POR_PARTICION.fianzas };

/** Rutas de la partición de fianzas. */
export const RUTAS_FIANZA: readonly RutaCola[] = ['FIANZA_R', 'FIANZA_D', 'FIANZA_V'];
/** §3.6 C: rechazos tipados que, tras un resultado desconocido, prueban que la original ya no puede confirmar. */
export const CONCLUYENTES_FIANZA: readonly string[] = [
  'FIANZA_YA_EXISTE', 'DEPOSITO_YA_EXISTE', 'DEPOSITO_LIQUIDADO', 'RECUPERACION_SUPERA_DEPOSITO', 'IMPORTE_NO_VALIDO',
  'ENTRADA_INVALIDA',
];
/** §3.6 C y PE-V023-02: siempre BLOQUEADA, en cualquier envío. */
export const SIEMPRE_BLOQUEAN_FIANZA: readonly string[] = ['FIANZA_INCONSISTENTE', 'IDENTIDAD_REUTILIZADA_CON_OTRA_INTENCION'];
/** Códigos tipados de §6.4 (MIN v0.2.3) y del DTO. Cualquier otro código no resuelve: sigue en resultado desconocido. */
export const TIPADOS_FIANZA: readonly string[] = [
  ...CONCLUYENTES_FIANZA, ...SIEMPRE_BLOQUEAN_FIANZA, 'CONTRATO_NO_ENCONTRADO', 'CONTRATO_ORIGEN_NO_ADMITIDO',
  'CONTRATO_NO_ADMITE_FIANZA', 'FECHA_FUERA_DE_CONTRATO', 'FIANZA_INEXISTENTE', 'DEPOSITO_SUPERA_FIANZA',
  'DEPOSITO_INEXISTENTE', 'SALDO_INDETERMINADO', 'CUENTA_NO_EXCLUSIVA', 'CUENTA_SIN_REPARTO_ACREDITADO',
  'CUENTA_NO_ADMITIDA', 'CUENTA_SIN_CAPACIDAD', 'PROPIEDAD_NO_EXCLUSIVA', 'TITULARIDAD_CAMBIADA',
  'CONTINUIDAD_NO_ACREDITADA', 'CONTRAPARTE_NO_VALIDA', 'TERCERO_NO_DISPONIBLE', 'FECHA_NO_ADMITIDA', 'VERSION_DESFASADA',
];

export type EstadoCola =
  | 'EN_PLAZO'
  | 'CANCELADA'
  | 'PENDIENTE_DE_ENVIO'
  | 'ENVIADA'
  | 'CONFIRMADA'
  | 'RECHAZADA'
  | 'NO_ENVIADA'
  | 'RESULTADO_DESCONOCIDO'
  /** C-6 (solo en la partición de fianzas): pendiente y bloqueante, durable; solo la resuelve un reenvío concluyente. */
  | 'BLOQUEADA';

/** Ruta de escritura de una acción financiera (A.1: F1–F5 del inventario del paso 1). */
export type RutaCola = 'COBRO_POSICION' | 'PAGO_POSICION' | 'ABONO' | 'GASTO' | 'INGRESO' | 'TRANSFERENCIA' | 'NO_HUBO' | 'PAGO_CUOTA' | 'COBRO_RENTA'
  | 'FIANZA_R' | 'FIANZA_D' | 'FIANZA_V';

/** Textos de la intención, fijados al soltar (A.5). */
export interface TextosCola {
  /** «Cobrando… · Tania · 15,00 €» (antes de la confirmación). */
  enCurso: string;
  /** «Cobro registrado · Tania · 15,00 €». */
  confirmada: string;
  /** «Comprobando el cobro…». */
  comprobando: string;
  /** «Cobro pendiente: Cobrado de Tania · 15,00 €» (pregunta tras una ausencia). */
  pendiente: string;
}

/** Lo que el swipe entrega a la cola: la petición ya compuesta con la identidad de la intención. */
export interface NuevaIntencion {
  clave: string;
  ruta: RutaCola;
  /** Id del recurso de la URL (posición, devolución o previsión); null en las intenciones de registro. */
  recursoId: string | null;
  payload: Record<string, unknown> & { intencion_id: string };
  textos: TextosCola;
  /** Solo `PAGO_CUOTA`: lista de la que salió el gesto (LR-KS relee esa lista). Ausente = origen no acreditado (R1-22). */
  origenLista?: OrigenLista | null;
}

export interface IntencionCola extends NuevaIntencion {
  intencionId: string;
  /** Instante del swipe (ms). */
  instante: number;
  /** Fin del plazo de «Deshacer» (ms). */
  vence: number;
  estado: EstadoCola;
  /** Envíos hechos con esta identidad (1 = el primero). */
  envios: number;
  /** Intentos de envío pedidos (el vencimiento, «Enviar» o «Reintentar»), haya llegado a escribirse o no. */
  intentos: number;
  /** Tras una ausencia con el plazo vencido: se pregunta «Enviar / Descartar». */
  pregunta: boolean;
  /** Texto final o del motivo (CONFIRMADA, RECHAZADA, NO_ENVIADA, BLOQUEADA). */
  mensaje: string | null;
  /** Solo `RECHAZADA` local de `PAGO_CUOTA` (R1-19, R1-22); ausente en el rechazo del servidor y en las demás rutas. */
  motivoLocal?: string;
  /** C-6: código del motivo de una BLOQUEADA. */
  motivo?: string | null;
  /** PE-V023-02: no se puede acreditar que hubo UN solo envío (reinicio, restauración o fallo de persistencia). */
  dudoso?: boolean;
}

/** Envía cada ruta con el cliente de la app. */
export interface EjecutorCola {
  enviar(i: IntencionCola): Promise<Respuesta<unknown>>;
  /**
   * Identidad servida (URL base + owner), con una lectura sin escritura. null si no hay conexión o no se sabe: entonces la
   * escritura no se intenta (NO_ENVIADA) y no se restaura nada.
   */
  identidad(): Promise<string | null>;
  /** Estado actual de una previsión (reconciliación de «No hubo»); null si no se pudo leer. */
  estadoPrevision(previsionId: string): Promise<string | null>;
  /** F06-04a M3 · §5.4: relectura de la renta (L-REN-01) y del contrato tras un rechazo A de `COBRO_RENTA`. */
  releerRenta?(contratoId: string): Promise<Relectura>;
  /** KO-SWIPE · LR-KS: relectura SIN caché de la lista de origen (Inicio o Pendientes) con el bloque `cuota` de sus filas. */
  releerLista?(origen: OrigenLista): Promise<LecturaLista>;
}

export interface AlmacenCola {
  leer(clave: string): Promise<string | null>;
  escribir(clave: string, texto: string): Promise<void>;
  /**
   * KO-SWIPE (R1-12a/c): true SOLO si el almacén garantiza que una escritura cuya promesa se rechazó ya no se aplicará más
   * tarde. AsyncStorage no lo garantiza: sin este indicador, un fallo al persistir `ENVIADA` es SIEMPRE «posiblemente enviada».
   */
  readonly excluyeEscrituraTardia?: boolean;
}

export interface Temporizadores {
  ahora(): number;
  programar(fn: () => void, ms: number): unknown;
  cancelar(t: unknown): void;
}

const ACTIVOS: EstadoCola[] = ['EN_PLAZO', 'PENDIENTE_DE_ENVIO', 'ENVIADA', 'RESULTADO_DESCONOCIDO', 'NO_ENVIADA', 'BLOQUEADA'];
const ESTADOS: EstadoCola[] = [...ACTIVOS, 'CANCELADA', 'CONFIRMADA', 'RECHAZADA'];

/** PE-V023-03: estructura válida de lo guardado en la partición de fianzas (nunca se adopta otra cosa como vacía). */
export function estructuraFianzaValida(v: unknown): v is IntencionCola[] {
  if (!Array.isArray(v)) return false;
  const claves = new Set<string>();
  for (const x of v) {
    const i = x as Partial<IntencionCola> | null;
    if (!i || typeof i !== 'object') return false;
    if (typeof i.clave !== 'string' || typeof i.intencionId !== 'string' || typeof i.ruta !== 'string'
      || !RUTAS_FIANZA.includes(i.ruta as RutaCola) || !ESTADOS.includes(i.estado as EstadoCola)
      || typeof i.envios !== 'number' || !i.payload || typeof i.payload !== 'object'
      || (i.payload as { intencion_id?: unknown }).intencion_id !== i.intencionId || !i.textos) return false;
    if (claves.has(i.clave)) return false;
    claves.add(i.clave);
  }
  return true;
}
/**
 * B4-GUARDA-01: un registro de ruta propia es restaurable si conserva los campos esenciales (los de PE-V023-03, por registro
 * y no por lista). En la partición histórica uno que no lo cumple se CONSERVA sin ejecutarse; en la de fianzas, como hasta
 * ahora, marca el almacén (estado 5).
 */
export function registroPropioValido(x: unknown): boolean {
  const i = x as Partial<IntencionCola> | null;
  if (!i || typeof i !== 'object') return false;
  return typeof i.clave === 'string' && typeof i.intencionId === 'string' && typeof i.ruta === 'string'
    && ESTADOS.includes(i.estado as EstadoCola) && typeof i.envios === 'number' && !!i.payload && typeof i.payload === 'object'
    && (i.payload as { intencion_id?: unknown }).intencion_id === i.intencionId && !!i.textos;
}
/**
 * B4-GUARDA-01: validez mínima de un registro de ruta propia en la partición HISTÓRICA (no cambia lo que se restauraba: solo
 * deja de perderse en silencio lo que no se podía restaurar). Clave y estado conocido; el resto no se exige.
 */
export function registroHistoricoValido(x: unknown): boolean {
  const i = x as Partial<IntencionCola> | null;
  return !!i && typeof i === 'object' && typeof i.clave === 'string' && ESTADOS.includes(i.estado as EstadoCola);
}
/** Códigos con los que `omitir` responde 409 a un reintento (estado releído en `detalle`). */
const CODIGOS_409_OMITIR = ['ESTADO_PREVISION_INCOMPATIBLE', 'VERSION_DESFASADA'];

export const MENSAJE_NO_ENVIADA = 'No se ha guardado · Reintentar';

/** Motivo llano de una previsión que no quedó omitida (reconciliación de «No hubo»). */
export function motivoPrevisionNoOmitida(estado: string): string {
  if (estado === 'REALIZADA') return 'No se ha marcado «No hubo»: la previsión ya consta como cubierta.';
  if (estado === 'CANCELADA') return 'No se ha marcado «No hubo»: la previsión ya no está disponible.';
  if (estado === 'ABIERTA') return 'No se ha marcado «No hubo»: la previsión sigue pendiente.';
  return `No se ha marcado «No hubo»: la previsión está en otro estado (${estado}).`;
}

/** Texto final de una confirmación: «Saldado» solo si el servidor confirma que el saldo conocido queda a cero (A.5). */
export function textoConfirmada(i: IntencionCola, datos: unknown): string {
  if (i.ruta === 'COBRO_POSICION' || i.ruta === 'PAGO_POSICION') {
    const d = (datos ?? {}) as { saldo?: string | null; apertura_indeterminada?: boolean };
    if (d.saldo !== null && d.saldo !== undefined && Number(d.saldo) === 0 && d.apertura_indeterminada !== true) {
      return i.ruta === 'COBRO_POSICION' ? 'Saldado · no cuenta como ingreso' : 'Saldado';
    }
  }
  return i.textos.confirmada;
}

export type Oyente = (l: IntencionCola[]) => void;
export type OyenteConfirmada = (i: IntencionCola) => void;

export class ColaAccionRapida {
  private lista = new Map<string, IntencionCola>();
  private plazos = new Map<string, unknown>();
  private reconciliaciones = new Map<string, unknown>();
  /** Intenciones con un envío o una reconciliación en curso (por intención, no por fila: AJ-F0507G9-01). */
  private enVuelo = new Set<IntencionCola>();
  private oyentes = new Set<Oyente>();
  private alConfirmar = new Set<OyenteConfirmada>();
  private primerPlano = true;
  /** Ausencias (segundo plano o «inactive») desde el arranque: un envío que empezó antes de una ausencia no sale (AJ-13). */
  private ausencias = 0;
  /** Identidad cuyas intenciones están en memoria y con la que se guarda (AJ-F0507G8-02). */
  private identidad: string | null = null;
  /** KO-SWIPE: número de gesto/petición LR-KS vigente por clave (R1-a: una petición posterior descarta las anteriores). */
  private seqKs = 0;
  private gestosKs = new Map<string, number>();
  private alNoDisponible = new Set<(clave: string, mensaje: string) => void>();
  /** KO-SWIPE: escrituras al almacén en vuelo (R1-12d) y RECHAZADAS de `PAGO_CUOTA` aún sin persistencia confirmada. */
  private escrituras = new Set<Promise<void>>();
  private rechazoSinConfirmar = new Set<string>();
  /** C-6 B: identidad cuya partición no se pudo leer o no tiene estructura válida (no se adopta ni se envía). */
  private ilegibleDe: string | null = null;
  /** PE-V023-01: cadena de escrituras del almacén de la partición de fianzas (una antigua no pisa una más nueva). */
  private cadena: Promise<unknown> = Promise.resolve();
  /** H-MAP-01: la instancia ya no es la autoridad de su partición (otra la sustituyó): no envía ni escribe nada nuevo. */
  private retirada = false;
  /** B4-GUARDA-01: registros ajenos o desconocidos del almacén legible, como subcadena exacta; se reescriben tal cual (§2.2). */
  private conservados: string[] = [];

  constructor(
    private ejecutor: EjecutorCola,
    private almacen: AlmacenCola,
    private t: Temporizadores,
    private config: ConfigCola | null = null,
  ) {}

  private get bloqueante(): boolean {
    return this.config?.bloqueante === true;
  }

  /** B4-GUARDA-01: lista cerrada de rutas de esta partición. */
  private get tipos(): readonly RutaCola[] {
    return this.config?.tipos ?? (this.bloqueante ? TIPOS_POR_PARTICION.fianzas : TIPOS_POR_PARTICION.historica);
  }

  private claveAlmacen(id: string): string {
    return this.config ? `${this.config.prefijo}:${id}` : claveDe(id);
  }

  /** C-6 B: la partición no se pudo leer o no es válida; se muestra y no se registra nada hasta revisarlo. */
  ilegible(): boolean {
    return this.ilegibleDe !== null;
  }

  // ---------------------------------------------------------------- lectura
  intenciones(): IntencionCola[] {
    return [...this.lista.values()];
  }
  get(clave: string): IntencionCola | undefined {
    return this.lista.get(clave);
  }
  /** La fila sale de la lista mientras su intención está viva o recién confirmada. */
  oculta(clave: string): boolean {
    const i = this.lista.get(clave);
    return !!i && (ACTIVOS.includes(i.estado) || i.estado === 'CONFIRMADA');
  }
  /** KO-SWIPE: aviso de un gesto de cuota que no llegó a encolarse (LR-KS-E negativa o no comprobada; R1-02, R1-03). */
  alGestoNoDisponible(o: (clave: string, mensaje: string) => void): () => void {
    this.alNoDisponible.add(o);
    return () => this.alNoDisponible.delete(o);
  }
  suscribir(o: Oyente): () => void {
    this.oyentes.add(o);
    return () => this.oyentes.delete(o);
  }
  alConfirmarse(o: OyenteConfirmada): () => void {
    this.alConfirmar.add(o);
    return () => this.alConfirmar.delete(o);
  }

  // ---------------------------------------------------------------- swipe
  /** Al soltar: nace la intención en EN_PLAZO. Un segundo gesto sobre la misma clave viva no crea otra. */
  lanzar(n: NuevaIntencion): boolean {
    if (this.retirada) return false; // H-MAP-01
    if (this.bloqueante && this.ilegibleDe !== null) return false; // C-6 B: almacén ilegible
    if (!admite(n.ruta, this.tipos)) return false; // GUARDA-01 lanzar: ruta ajena o desconocida, antes de persistir o enviar
    if (!this.bloqueante && this.ilegibleDe !== null) return false; // GUARDA-01 ilegible: partición histórica, ILEGIBLE ≠ VACÍO
    if (n.ruta === 'PAGO_CUOTA') return this.lanzarPagoCuota(n);
    return this.encolar(n);
  }

  /** KO-SWIPE: el gesto de una cuota solo encola tras una LR-KS-E positiva (R1-a, R1-b); hasta entonces no hay intención. */
  private lanzarPagoCuota(n: NuevaIntencion): boolean {
    const previa = this.lista.get(n.clave);
    if (previa && ACTIVOS.includes(previa.estado)) return false;
    if (this.rechazoSinConfirmar.has(n.clave)) return false; // RECHAZADA sin persistencia confirmada: no hay gesto nuevo
    const gesto = ++this.seqKs;
    this.gestosKs.set(n.clave, gesto); // desde aquí toda petición anterior del gesto queda descartada, haya respondido o no
    void this.lrKsEncolar(n, gesto);
    return true;
  }

  private async lrKsEncolar(n: NuevaIntencion, gesto: number): Promise<void> {
    const ausencias0 = this.ausencias;
    const identidad0 = this.identidad;
    const vigente = () => this.gestosKs.get(n.clave) === gesto && this.primerPlano && this.ausencias === ausencias0
      && this.identidad === identidad0;
    const origen = n.origenLista ?? null;
    const lec: LecturaLista | null = origen ? await this.releerKs(origen) : null;
    if (!vigente()) return; // petición superada, ausencia o cambio de identidad: ninguna respuesta autoriza
    this.gestosKs.delete(n.clave);
    const v: VeredictoLrKs = lec === null ? 'NEGATIVA' : evaluarLrKs(lec, n.clave, n.recursoId?.split('/')[0] ?? '');
    if (v === 'POSITIVA') {
      if (!this.encolar(n)) this.avisarNoDisponible(n.clave, MENSAJE_GESTO_NO_DISPONIBLE);
      return;
    }
    this.avisarNoDisponible(n.clave, v === 'NEGATIVA' ? MENSAJE_GESTO_NO_DISPONIBLE : MENSAJE_GESTO_NO_COMPROBADO);
  }

  private avisarNoDisponible(clave: string, mensaje: string): void {
    for (const o of [...this.alNoDisponible]) o(clave, mensaje);
  }

  /** Relectura de la lista de origen; cualquier excepción o ausencia de capacidad es fallo técnico. */
  private async releerKs(origen: OrigenLista): Promise<LecturaLista> {
    try {
      if (!this.ejecutor.releerLista) return { tipo: 'FALLO' };
      return await this.ejecutor.releerLista(origen);
    } catch {
      return { tipo: 'FALLO' };
    }
  }

  /** Nace la intención en EN_PLAZO (cuerpo original de `lanzar`; la cuota llega aquí solo tras LR-KS-E positiva). */
  private encolar(n: NuevaIntencion): boolean {
    if (this.retirada) return false; // H-MAP-01
    if (this.bloqueante && this.ilegibleDe !== null) return false; // C-6 B: almacén ilegible
    const previa = this.lista.get(n.clave);
    if (previa && ACTIVOS.includes(previa.estado)) return false;
    const ahora = this.t.ahora();
    if (!admite(n.ruta, this.tipos)) return false; // GUARDA-01 encolar: defensa en profundidad (la LR-KS llega aquí sin pasar por `lanzar`)
    if (!this.bloqueante && this.ilegibleDe !== null) return false; // GUARDA-01 ilegible encolar
    const i: IntencionCola = {
      ...n, intencionId: n.payload.intencion_id, instante: ahora, vence: ahora + PLAZO_DESHACER_MS,
      estado: 'EN_PLAZO', envios: 0, intentos: 0, pregunta: false, mensaje: null,
      ...(n.ruta === 'PAGO_CUOTA' ? { origenLista: n.origenLista ?? null } : {}),
    };
    this.lista.set(n.clave, i);
    this.programarPlazo(i);
    this.cambio();
    return true;
  }

  /** «Deshacer» dentro del plazo: CANCELADA, nunca se envía. */
  deshacer(clave: string): void {
    const i = this.lista.get(clave);
    if (!i || i.estado !== 'EN_PLAZO') return;
    this.cancelarPlazo(clave);
    this.lista.delete(clave);
    this.cambio();
  }

  /**
   * Pregunta tras una ausencia o al reabrir: «Enviar» con la misma identidad. AJ-F0507G10-01: si la intención restaurada
   * aún conserva plazo, el gesto reanuda la cuenta atrás (con «Deshacer») y sale al vencer; nunca antes del plazo.
   */
  enviarTrasAusencia(clave: string): void {
    const i = this.lista.get(clave);
    if (!i || i.estado !== 'EN_PLAZO' || !i.pregunta) return;
    i.pregunta = false;
    if (this.t.ahora() < i.vence) {
      this.programarPlazo(i);
      return this.cambio();
    }
    void this.enviar(clave);
  }

  /** Pregunta tras una ausencia («Descartar») o NO_ENVIADA cerrada: se cancela sin envío. */
  descartar(clave: string): void {
    const i = this.lista.get(clave);
    if (!i || !((i.estado === 'EN_PLAZO' && i.pregunta) || i.estado === 'NO_ENVIADA')) return;
    if (this.bloqueante && (i.envios > 0 || i.dudoso)) return; // PE-V023-01: lo que pudo salir nunca es descartable
    this.cancelarPlazo(clave);
    this.lista.delete(clave);
    this.cambio();
  }

  /** «Reintentar» tras NO_ENVIADA: la MISMA identidad. */
  reintentar(clave: string): void {
    const i = this.lista.get(clave);
    if (i && this.bloqueante && i.estado === 'BLOQUEADA') return void this.reenviarBloqueada(clave);
    if (i && this.bloqueante && i.estado === 'RESULTADO_DESCONOCIDO') {
      // §7 A6: «Reintentar» reconcilia YA con la misma intención (no espera al temporizador).
      this.cancelarReconciliacion(clave);
      return void this.reconciliar(clave, 0);
    }
    if (!i || i.estado !== 'NO_ENVIADA') return;
    void this.enviar(clave);
  }

  /** Cierra el aviso de una intención terminada (CONFIRMADA o RECHAZADA). */
  cerrar(clave: string): void {
    const i = this.lista.get(clave);
    if (!i || (i.estado !== 'CONFIRMADA' && i.estado !== 'RECHAZADA')) return;
    this.lista.delete(clave);
    this.cambio();
  }

  // ---------------------------------------------------------------- ciclo de vida de la app
  alSegundoPlano(): void {
    this.primerPlano = false;
    this.ausencias += 1;
    // Nada se envía en segundo plano: se paran los plazos y las reconciliaciones.
    for (const c of [...this.plazos.keys()]) this.cancelarPlazo(c);
    for (const c of [...this.reconciliaciones.keys()]) this.cancelarReconciliacion(c);
  }

  alPrimerPlano(): void {
    if (this.retirada) return; // H-MAP-01: una instancia retirada no reanuda ni reescribe el almacén
    this.primerPlano = true;
    for (const i of this.lista.values()) this.reanudar(i);
    this.cambio();
    void this.revisarIdentidad(); // si al volver sirve otro owner, se cambia de cola
  }

  /** Al abrir la app: con la identidad servida se cargan SOLO sus intenciones. Devuelve si se conoce la identidad. */
  async restaurar(): Promise<boolean> {
    return this.revisarIdentidad();
  }

  /**
   * H-MAP-01: la instancia deja de ser la autoridad de escritura de su partición. Cancela plazos y reconciliaciones, no
   * envía, no adopta y no encola escrituras nuevas; las ya encoladas terminan y la promesa se resuelve con la cadena
   * vacía. Lo guardado no se toca: la sucesora lo restaura y reconcilia con la MISMA intención.
   */
  retirar(): Promise<void> {
    this.retirada = true;
    for (const c of [...this.plazos.keys()]) this.cancelarPlazo(c);
    for (const c of [...this.reconciliaciones.keys()]) this.cancelarReconciliacion(c);
    this.oyentes.clear();
    this.alConfirmar.clear();
    return this.cadena.then(() => undefined);
  }

  /** H-MAP-01: la adopción del almacén (partición bloqueante) espera a `p` (la retirada de la autoridad anterior). */
  esperarAntes(p: Promise<unknown>): void {
    this.cadena = this.cadena.then(() => p).catch(() => undefined);
  }

  /** Identidad actual (pruebas y diagnóstico). */
  identidadActual(): string | null {
    return this.identidad;
  }

  private async leerIdentidad(): Promise<string | null> {
    try {
      return await this.ejecutor.identidad();
    } catch {
      return null;
    }
  }

  /** Lee la identidad servida y, si es otra que la de la memoria, cambia de cola. */
  private async revisarIdentidad(): Promise<boolean> {
    if (this.retirada) return false;
    const id = await this.leerIdentidad();
    if (!id) return this.identidad !== null;
    if (this.identidad === null) return this.adoptar(id);
    if (id !== this.identidad) await this.cambiarIdentidad(id);
    return true;
  }

  /**
   * Carga las intenciones guardadas de la identidad y, SOLO entonces, la fija (nunca las de otra). AJ-F0507G9-01: si la
   * lectura falla no se adopta (sin identidad no se guarda nada, así que lo guardado no se pisa); se reintenta en la
   * siguiente lectura de identidad. Devuelve si la identidad quedó adoptada.
   */
  private async adoptar(id: string): Promise<boolean> {
    if (this.bloqueante) await this.cadena; // H-MAP-01: nunca leer mientras la autoridad anterior aún escribe
    if (this.retirada) return false;
    let texto: string | null = null;
    try {
      texto = await this.almacen.leer(this.claveAlmacen(id));
    } catch {
      this.marcarIlegible(id); // GUARDA-01 estado 6: error de lectura, partición no acreditable (antes solo la de fianzas)
      return false;
    }
    // B4-GUARDA-01 (§2.1): siete estados en las DOS particiones. 4-6 no se adoptan ni se sobrescriben; 3 = restauración parcial.
    const clas = clasificarAlmacen<IntencionCola>(
      texto, this.tipos, this.bloqueante ? registroPropioValido : registroHistoricoValido, { estricta: this.bloqueante },
    );
    if (clas.estado >= 4) {
      this.marcarIlegible(id);
      return false;
    }
    const guardadas = clas.propios;
    this.ilegibleDe = null;
    if (this.identidad !== null) return this.identidad === id; // otra llamada ya la adoptó (o adoptó otra)
    this.identidad = id;
    this.conservados = clas.conservados; // GUARDA-01: ajenos y desconocidos, sin estado ni POST; se reescriben literalmente
    for (const g of guardadas) {
      if (!ACTIVOS.includes(g.estado) && !(g.ruta === 'PAGO_CUOTA' && g.estado === 'RECHAZADA')) continue;
      const enMemoria = this.lista.get(g.clave);
      if (enMemoria) {
        // Swipe sobre la misma fila antes de la carga: nunca salió (sin identidad no se envía); prevalece la guardada.
        if (enMemoria.envios > 0) continue;
        this.cancelarPlazo(g.clave);
      }
      // AJ-F0507G10-01: lo que nunca llegó al POST (EN_PLAZO o PENDIENTE_DE_ENVIO: ENVIADA se guarda ANTES del POST) se
      // pregunta siempre al cargarlo, aunque conserve plazo; nunca reanuda la cuenta atrás ni sale solo.
      if (g.estado === 'EN_PLAZO' || g.estado === 'PENDIENTE_DE_ENVIO') {
        g.estado = 'EN_PLAZO';
        g.pregunta = true;
      }
      // La app se cerró con el envío en curso: pudo salir; se reconcilia con la misma identidad.
      if (g.estado === 'ENVIADA') g.estado = 'RESULTADO_DESCONOCIDO';
      // R1-22: `PAGO_CUOTA` NUEVA sin origen de lista acreditado: rechazo local terminal, sin LR-KS ni origen inventado.
      // Las posiblemente enviadas (ENVIADA, RESULTADO_DESCONOCIDO) no lo necesitan: se reconcilian por identidad.
      const sinOrigen = g.ruta === 'PAGO_CUOTA' && g.origenLista !== 'INICIO' && g.origenLista !== 'PENDIENTES'
        && (g.estado === 'EN_PLAZO' || g.estado === 'NO_ENVIADA');
      if (sinOrigen) {
        g.estado = 'RECHAZADA';
        g.motivoLocal = MOTIVO_LOCAL_ORIGEN;
        g.mensaje = MENSAJE_GESTO_NO_DISPONIBLE;
        g.pregunta = false;
      }
      // PE-V023-02: tras un reinicio no se puede acreditar un único envío de lo que pudo salir.
      if (this.bloqueante && g.envios > 0) g.dudoso = true;
      this.lista.set(g.clave, g);
      if (sinOrigen) void this.confirmarRechazo(g);
      if (this.primerPlano) this.reanudar(g);
    }
    this.cambio();
    return true;
  }

  /**
   * La identidad servida cambió: las intenciones vivas se guardan con la suya (la que aún no se envió, como pregunta
   * «Enviar / Descartar», nunca como enviada) y salen de la memoria; después se cargan las de la nueva.
   */
  private async cambiarIdentidad(id: string): Promise<void> {
    this.ausencias += 1; // AJ-F0507G9-01: interrumpe como una ausencia lo que esté en curso (no sale; queda como pregunta)
    for (const c of [...this.plazos.keys()]) this.cancelarPlazo(c);
    for (const c of [...this.reconciliaciones.keys()]) this.cancelarReconciliacion(c);
    for (const i of this.lista.values()) {
      if (i.estado === 'PENDIENTE_DE_ENVIO' || (i.estado === 'EN_PLAZO')) {
        i.estado = 'EN_PLAZO';
        i.pregunta = true;
      }
    }
    await this.persistir();
    this.lista.clear();
    this.enVuelo.clear();
    this.identidad = null;
    this.conservados = []; // GUARDA-01: cada identidad conserva los suyos en su clave
    this.notificar();
    await this.adoptar(id);
  }

  private reanudar(i: IntencionCola): void {
    if (i.estado === 'EN_PLAZO' && !i.pregunta) {
      // Plazo vigente: sigue la cuenta atrás; vencido durante la ausencia: se pregunta, nunca se envía solo.
      if (this.t.ahora() < i.vence) this.programarPlazo(i);
      else i.pregunta = true;
    } else if (i.estado === 'RESULTADO_DESCONOCIDO') {
      this.programarReconciliacion(i, 0);
    }
  }

  // ---------------------------------------------------------------- envío
  private programarPlazo(i: IntencionCola): void {
    this.cancelarPlazo(i.clave);
    const resto = Math.max(0, i.vence - this.t.ahora());
    this.plazos.set(i.clave, this.t.programar(() => this.vencer(i.clave), resto));
  }

  private vencer(clave: string): void {
    this.plazos.delete(clave);
    const i = this.lista.get(clave);
    if (!i || i.estado !== 'EN_PLAZO') return;
    if (this.t.ahora() < i.vence) return this.programarPlazo(i); // nunca antes del plazo
    if (!this.primerPlano) {
      i.pregunta = true;
      return this.cambio();
    }
    void this.enviar(clave);
  }

  private async enviar(clave: string): Promise<void> {
    const i = this.lista.get(clave);
    if (!i || this.enVuelo.has(i)) return;
    if (i.estado === 'EN_PLAZO' && this.t.ahora() < i.vence) return; // nunca antes del plazo
    this.enVuelo.add(i);
    const ausencias0 = this.ausencias;
    try {
      i.intentos += 1;
      i.estado = 'PENDIENTE_DE_ENVIO';
      i.mensaje = null;
      this.notificar();
      // Lectura sin escritura: identidad servida (y, con ella, conexión). Sin ella, la escritura no se intenta.
      const id = await this.leerIdentidad();
      if (this.ausente(i, ausencias0)) return this.aplazarPorAusencia(i);
      if (!id) return this.noEnviada(i);
      if (this.identidad === null) await this.adoptar(id);
      else if (id !== this.identidad) return void (await this.cambiarIdentidad(id)); // es de otro owner: queda con el suyo
      // KO-SWIPE (R1-12d): en `PAGO_CUOTA` ninguna escritura anterior pendiente puede aplicarse después de las de la frontera.
      if (i.ruta === 'PAGO_CUOTA') await this.esperarEscrituras();
      // AJ-F0507G8-01: PENDIENTE_DE_ENVIO y ENVIADA se guardan ANTES de enviar; si no se puede, no se envía.
      if (!(await this.persistir())) return this.noEnviada(i);
      if (this.ausente(i, ausencias0, id)) return this.aplazarPorAusencia(i);
      if (i.ruta === 'PAGO_CUOTA' && i.envios === 0) {
        const t = await this.lrKsTransmitir(i, ausencias0, id);
        if (t === 'AUSENTE') return this.aplazarPorAusencia(i);
        if (t === 'TERMINADA') return;
      }
      i.estado = 'ENVIADA';
      i.envios += 1;
      this.notificar();
      if (!(await this.persistir())) {
        if (i.ruta === 'PAGO_CUOTA') return this.fallaEnviada(i);
        i.envios -= 1;
        return this.noEnviada(i);
      }
      // AJ-F0507G8-13: guarda final, justo antes del POST.
      if (this.ausente(i, ausencias0, id)) {
        if (i.ruta === 'PAGO_CUOTA') return this.reclasificarTrasAusencia(i);
        i.envios -= 1;
        return this.aplazarPorAusencia(i);
      }
      const r = await this.enviarSeguro(i);
      await this.resolver(i, r);
    } finally {
      this.enVuelo.delete(i);
    }
  }

  /**
   * AJ-F0507G8-13: true si desde que empezó el envío hubo una ausencia (o la app no está en primer plano), la
   * intención dejó de ser la vigente o cambió la identidad.
   */
  private ausente(i: IntencionCola, ausencias0: number, id?: string): boolean {
    return this.retirada || !this.primerPlano || this.ausencias !== ausencias0 || this.lista.get(i.clave) !== i
      || (id !== undefined && this.identidad !== id);
  }

  /** Hubo ausencia antes de enviar: nada salió; la intención se conserva y al volver se pregunta «Enviar / Descartar». */
  private aplazarPorAusencia(i: IntencionCola): void {
    if (this.lista.get(i.clave) !== i) return;
    i.estado = 'EN_PLAZO';
    i.pregunta = true;
    i.mensaje = null;
    this.cambio();
  }

  private noEnviada(i: IntencionCola): void {
    i.estado = 'NO_ENVIADA';
    i.mensaje = MENSAJE_NO_ENVIADA;
    this.cambio();
  }

  private async enviarSeguro(i: IntencionCola): Promise<Respuesta<unknown>> {
    try {
      return await this.ejecutor.enviar(i);
    } catch {
      return { tipo: 'INDETERMINADO', mensaje: '' };
    }
  }

  private async resolver(i: IntencionCola, r: Respuesta<unknown>): Promise<void> {
    if (this.lista.get(i.clave) !== i) return;
    if (r.tipo === 'OK') return this.confirmar(i, r.datos);
    if (this.bloqueante && r.tipo === 'RECHAZADO') return this.resolverFianza(i, r);
    if (r.tipo === 'INDETERMINADO') {
      // Se envió y no hay respuesta: ni éxito ni fallo hasta reconciliar.
      i.estado = 'RESULTADO_DESCONOCIDO';
      i.mensaje = null;
      this.cambio();
      return this.programarReconciliacion(i, 0);
    }
    // F06-04a M3 · COBRO_RENTA: todo rechazo tipado es A (§9.8): no se reenvía; con los códigos de §5.4 se relee.
    if (i.ruta === 'COBRO_RENTA') return this.rechazoCobroRenta(i, r.codigo, r.mensaje, r.detalle);
    // «No hubo»: el 409 de un reintento (reenvío de una reconciliación o «Reintentar») se reconcilia LEYENDO.
    const reintento = i.envios > 1 || i.intentos > 1;
    if (i.ruta === 'NO_HUBO' && reintento && CODIGOS_409_OMITIR.includes(r.codigo)) return this.leerPrevision(i);
    i.estado = 'RECHAZADA';
    i.mensaje = r.mensaje;
    this.cambio();
    if (i.ruta === 'PAGO_CUOTA') await this.confirmarRechazo(i); // R1-20: terminal también tras reiniciar
  }

  /**
   * F06-04a M3 · situación A de §9.8 en `COBRO_RENTA`: RECHAZADA y nunca otro envío ni otra intención. Con
   * `VERSION_DESFASADA`, `ESTADO_PREVISION_INCOMPATIBLE` o `PREVISION_DE_RENTA` se relee y se aplica §5.4 (el estado
   * observado informa; nunca convierte el rechazo en una confirmación). `RUTA_NO_DISPONIBLE`: «No disponible» (§9.7.5).
   */
  private async rechazoCobroRenta(i: IntencionCola, codigo: string, mensaje: string, detalle?: Record<string, unknown>): Promise<void> {
    let texto: string;
    if (codigo === CODIGO_RUTA_NO_DISPONIBLE) texto = `${TEXTO_NO_DISPONIBLE} · el cobro de rentas no está activo. No se ha guardado nada.`;
    else if (exigeRelectura(codigo)) {
      const p = i.payload as { contrato_id?: string; prevision_id?: string };
      let rl: Relectura = { tipo: 'FALLO' };
      try {
        if (this.ejecutor.releerRenta && p.contrato_id) rl = await this.ejecutor.releerRenta(p.contrato_id);
      } catch {
        rl = { tipo: 'FALLO' };
      }
      if (this.lista.get(i.clave) !== i) return;
      texto = recuperarTrasRechazo(p.prevision_id ?? '', rl, diaMesAnioIso).pildora;
    } else texto = textoRechazo('COBRO', codigo, mensaje, detalle).caja;
    i.estado = 'RECHAZADA';
    i.mensaje = texto;
    this.cambio();
  }

  private async leerPrevision(i: IntencionCola): Promise<void> {
    let estado: string | null = null;
    try {
      estado = await this.ejecutor.estadoPrevision(i.recursoId ?? '');
    } catch {
      estado = null;
    }
    if (this.lista.get(i.clave) !== i) return;
    if (estado === null) {
      // Sin lectura no hay veredicto: nunca un fallo sin haber leído.
      i.estado = 'RESULTADO_DESCONOCIDO';
      this.cambio();
      return this.programarReconciliacion(i, 1);
    }
    if (estado === 'OMITIDA') return this.confirmar(i, null);
    i.estado = 'RECHAZADA';
    i.mensaje = motivoPrevisionNoOmitida(estado);
    this.cambio();
  }

  private confirmar(i: IntencionCola, datos: unknown): void {
    i.estado = 'CONFIRMADA';
    i.mensaje = textoConfirmada(i, datos);
    this.cambio();
    for (const o of [...this.alConfirmar]) o(i);
  }

  // ---------------------------------------------------------------- reconciliación del resultado desconocido
  private programarReconciliacion(i: IntencionCola, paso: number): void {
    this.cancelarReconciliacion(i.clave);
    if (!this.primerPlano) return;
    const ms = ESPERAS_RECONCILIACION_MS[Math.min(paso, ESPERAS_RECONCILIACION_MS.length - 1)];
    this.reconciliaciones.set(i.clave, this.t.programar(() => void this.reconciliar(i.clave, paso), ms));
  }

  private async reconciliar(clave: string, paso: number): Promise<void> {
    this.reconciliaciones.delete(clave);
    const i = this.lista.get(clave);
    if (!i || i.estado !== 'RESULTADO_DESCONOCIDO' || this.enVuelo.has(i) || !this.primerPlano) return;
    this.enVuelo.add(i);
    const ausencias0 = this.ausencias;
    try {
      // Antes de reenviar: la identidad servida debe ser la de la intención (AJ-F0507G8-02).
      const id = await this.leerIdentidad();
      if (this.lista.get(clave) !== i) return;
      // AJ-F0507G8-13: si hubo ausencia durante la espera, no se reenvía; al volver, reanudar() la programa otra vez.
      if (this.ausente(i, ausencias0)) return;
      if (!id) {
        this.cambio();
        return this.programarReconciliacion(i, paso + 1);
      }
      if (id !== this.identidad) {
        this.enVuelo.delete(i);
        return void (await this.cambiarIdentidad(id));
      }
      // KO-SWIPE (R1-12b, R1-12d): antes del POST de `PAGO_CUOTA` hay evidencia durable CONFIRMADA de la clasificación
      // conservadora (ENVIADA o RESULTADO_DESCONOCIDO) y ninguna escritura anterior pendiente capaz de degradarla.
      if (i.ruta === 'PAGO_CUOTA') {
        await this.esperarEscrituras();
        if (this.lista.get(clave) !== i) return;
        if (!(await this.persistir())) {
          this.cambio();
          return this.programarReconciliacion(i, paso + 1);
        }
        if (this.lista.get(clave) !== i || this.ausente(i, ausencias0)) return;
      }
      // Reenvío con la MISMA identidad: idempotente en F1–F4; en «No hubo», su 409 lleva a la lectura.
      i.envios += 1;
      if (this.bloqueante) {
        // PE-V023-01: el reenvío también exige la persistencia HECHA antes del POST; si falla, no sale (se reintenta).
        if (!(await this.persistir())) {
          i.envios -= 1;
          i.dudoso = true;
          this.cambio();
          return this.programarReconciliacion(i, paso + 1);
        }
        if (this.lista.get(clave) !== i || this.ausente(i, ausencias0, id)) return;
      }
      this.cambio();
      const r = await this.enviarSeguro(i);
      if (this.lista.get(clave) !== i) return;
      if (r.tipo === 'INDETERMINADO') {
        this.cambio();
        return this.programarReconciliacion(i, paso + 1);
      }
      await this.resolver(i, r);
    } finally {
      this.enVuelo.delete(i);
      this.seguirSiParada(i, paso);
    }
  }

  /**
   * AJ-F0507G9-01: tras liberar `enVuelo`, un resultado desconocido con la app delante nunca se queda sin reconciliación.
   * Cubre el temporizador que venció mientras la reconciliación anterior seguía en vuelo y se descartó. No envía
   * nada: solo programa; en segundo plano no programa (lo hará `alPrimerPlano()`).
   */
  private seguirSiParada(i: IntencionCola, paso: number): void {
    if (this.lista.get(i.clave) !== i || i.estado !== 'RESULTADO_DESCONOCIDO' || !this.primerPlano) return;
    if (this.enVuelo.has(i) || this.reconciliaciones.has(i.clave)) return;
    this.programarReconciliacion(i, paso);
  }

  // ---------------------------------------------------------------- C-6: partición de fianzas
  /**
   * §3.6 C con PE-V023-02. Un rechazo tipado con UN solo envío acreditado es definitivo (no hay otra petición con ese
   * ID); tras un resultado desconocido solo lo es si la original ya no puede confirmar nunca (concluyentes). El resto de
   * rechazos tipados bloquea la fila (M-14). La inconsistencia y la colisión de identidad bloquean siempre. Un código no
   * tipado no resuelve nada.
   */
  private async resolverFianza(i: IntencionCola, r: { codigo: string; mensaje: string }): Promise<void> {
    if (SIEMPRE_BLOQUEAN_FIANZA.includes(r.codigo)) return this.bloquear(i, r);
    if (!TIPADOS_FIANZA.includes(r.codigo)) {
      i.estado = 'RESULTADO_DESCONOCIDO';
      i.mensaje = null;
      this.cambio();
      return this.programarReconciliacion(i, 1);
    }
    const unico = i.envios === 1 && i.intentos === 1 && !i.dudoso;
    if (unico || CONCLUYENTES_FIANZA.includes(r.codigo)) {
      i.estado = 'RECHAZADA';
      i.mensaje = r.mensaje;
      i.motivo = r.codigo;
      this.cambio();
      return;
    }
    return this.bloquear(i, r);
  }

  private async bloquear(i: IntencionCola, r: { codigo: string; mensaje: string }): Promise<void> {
    i.estado = 'BLOQUEADA';
    i.mensaje = r.mensaje;
    i.motivo = r.codigo;
    this.notificar();
    await this.persistir();
  }

  /** «Reintentar» sobre una BLOQUEADA: la MISMA intención; si falla antes del POST, se conserva BLOQUEADA. */
  private async reenviarBloqueada(clave: string): Promise<void> {
    const i = this.lista.get(clave);
    if (!i || i.estado !== 'BLOQUEADA' || this.enVuelo.has(i) || !this.primerPlano) return;
    this.enVuelo.add(i);
    const ausencias0 = this.ausencias;
    try {
      const id = await this.leerIdentidad();
      if (!id || id !== this.identidad || this.ausente(i, ausencias0, id)) return;
      i.envios += 1;
      i.intentos += 1;
      if (!(await this.persistir()) || this.ausente(i, ausencias0, id)) {
        i.envios -= 1;
        i.dudoso = true;
        return this.notificar();
      }
      const r = await this.enviarSeguro(i);
      if (this.lista.get(clave) !== i) return;
      if (r.tipo === 'OK') return this.confirmar(i, r.datos);
      if (r.tipo === 'INDETERMINADO') {
        i.estado = 'RESULTADO_DESCONOCIDO';
        i.mensaje = null;
        this.cambio();
        return this.programarReconciliacion(i, 0);
      }
      await this.resolverFianza(i, r);
    } finally {
      this.enVuelo.delete(i);
    }
  }

  private marcarIlegible(id: string): void {
    this.ilegibleDe = id;
    this.notificar();
  }

  // ---------------------------------------------------------------- internos
  private cancelarPlazo(clave: string): void {
    const t = this.plazos.get(clave);
    if (t !== undefined) this.t.cancelar(t);
    this.plazos.delete(clave);
  }
  private cancelarReconciliacion(clave: string): void {
    const t = this.reconciliaciones.get(clave);
    if (t !== undefined) this.t.cancelar(t);
    this.reconciliaciones.delete(clave);
  }

  /** Guarda las intenciones vivas con la identidad actual; false si no hay identidad o la escritura falla. */
  private async persistir(): Promise<boolean> {
    if (this.retirada) return false; // H-MAP-01: una retirada no encola escrituras (las ya encoladas terminan)
    if (this.bloqueante) {
      // PE-V023-01: en serie; cada escritura toma el estado de SU turno, así que la última es la más nueva.
      const turno = this.cadena.then(() => this.escribirAhora());
      this.cadena = turno.catch(() => undefined);
      return turno;
    }
    return this.escribirAhora();
  }

  private async escribirAhora(): Promise<boolean> {
    const id = this.identidad;
    if (!id) return false;
    if (this.ilegibleDe !== null) return false; // GUARDA-01: partición ilegible, nunca se escribe
    // KO-SWIPE: la RECHAZADA de `PAGO_CUOTA` es terminal y se restaura como tal (R1-20); las demás rutas no cambian.
    const vivas = [...this.lista.values()].filter((i) => ACTIVOS.includes(i.estado) || (i.ruta === 'PAGO_CUOTA' && i.estado === 'RECHAZADA'));
    let w: Promise<void> | null = null;
    try {
      // GUARDA-01 (§2.2): los conservados aparecen literalmente; nada se reinterpreta, migra ni regenera.
      w = this.almacen.escribir(this.claveAlmacen(id), '[' + [...this.conservados, ...vivas.map((i) => JSON.stringify(i))].join(',') + ']');
      this.escrituras.add(w);
      await w;
      return true;
    } catch {
      return false;
    } finally {
      if (w) this.escrituras.delete(w);
    }
  }

  /** KO-SWIPE (R1-12d): espera a que termine toda escritura en vuelo; ninguna anterior puede degradar lo ya consolidado. */
  private async esperarEscrituras(): Promise<void> {
    await Promise.allSettled([...this.escrituras]);
  }

  /** RECHAZADA de `PAGO_CUOTA` con persistencia confirmada; mientras no se confirme no hay gesto nuevo sobre la cuota. */
  private async confirmarRechazo(i: IntencionCola): Promise<void> {
    await this.esperarEscrituras();
    const ok = await this.persistir();
    if (ok) this.rechazoSinConfirmar.delete(i.clave);
    else this.rechazoSinConfirmar.add(i.clave);
  }

  /** R1-12b / R1-12d: posiblemente enviada; 0 POST de este intento hasta tener evidencia durable confirmada. */
  private async consolidarDesconocido(i: IntencionCola): Promise<void> {
    i.estado = 'RESULTADO_DESCONOCIDO';
    i.mensaje = null;
    this.notificar();
    await this.esperarEscrituras();
    if (this.lista.get(i.clave) !== i) return;
    await this.persistir(); // si no se confirma, `reconciliar` lo reintenta ANTES del POST
    if (this.lista.get(i.clave) !== i) return;
    this.programarReconciliacion(i, 0);
  }

  /** R1-12a: la relectura ACREDITA el fallo (cinco condiciones) y el almacén excluye la escritura tardía. */
  private async relecturaAcreditaFallo(i: IntencionCola): Promise<boolean> {
    if (this.almacen.excluyeEscrituraTardia !== true || !this.identidad) return false;
    await this.esperarEscrituras();
    if (this.escrituras.size > 0) return false;
    try {
      const texto = await this.almacen.leer(this.claveAlmacen(this.identidad));
      const g = (texto ? JSON.parse(texto) : []) as IntencionCola[];
      if (!Array.isArray(g)) return false;
      const r = g.find((x) => x && x.intencionId === i.intencionId);
      return !!r && JSON.stringify(r.payload) === JSON.stringify(i.payload) && r.estado === 'PENDIENTE_DE_ENVIO';
    } catch {
      return false;
    }
  }

  /** Fallo al persistir `ENVIADA` en `PAGO_CUOTA`: nueva solo si se acredita (R1-12a); si no, posiblemente enviada (R1-12b). */
  private async fallaEnviada(i: IntencionCola): Promise<void> {
    if (await this.relecturaAcreditaFallo(i)) {
      if (this.lista.get(i.clave) !== i) return;
      i.envios -= 1;
      return this.noEnviada(i);
    }
    return this.consolidarDesconocido(i);
  }

  /** Ausencia tras persistir `ENVIADA` en `PAGO_CUOTA` (R1-15): solo es «nueva» con la reclasificación persistida y confirmada. */
  private async reclasificarTrasAusencia(i: IntencionCola): Promise<void> {
    await this.esperarEscrituras();
    if (this.lista.get(i.clave) !== i) return;
    i.estado = 'EN_PLAZO';
    i.pregunta = false; // «Enviar» no se ofrece hasta confirmar la reclasificación (R1-15; M-KS-19)
    i.mensaje = null;
    i.envios -= 1;
    const ok = await this.persistir();
    if (this.lista.get(i.clave) !== i) return;
    if (ok) {
      i.pregunta = true;
      return this.notificar();
    }
    i.envios += 1; // no confirmada: lo durable sigue siendo ENVIADA → prevalece R1-13 (R1-15b)
    return this.consolidarDesconocido(i);
  }

  /** RECHAZADA local terminal de `PAGO_CUOTA` (R1-19, R1-22): sin POST, `envios` sin cambio, sin «Reintentar». */
  private async rechazoLocal(i: IntencionCola, motivo: string): Promise<void> {
    i.estado = 'RECHAZADA';
    i.motivoLocal = motivo;
    i.mensaje = MENSAJE_GESTO_NO_DISPONIBLE;
    i.pregunta = false;
    this.notificar();
    await this.confirmarRechazo(i);
  }

  /**
   * LR-KS-T (R1-c): antes de que una intención NUEVA cruce la frontera de `ENVIADA`. Conservador (§3.1): se aplica siempre
   * que `envios === 0`. `AUSENTE` si hubo ausencia o cambio de identidad desde que empezó el envío (nada sale).
   */
  private async lrKsTransmitir(i: IntencionCola, ausencias0: number, id: string): Promise<'SIGUE' | 'TERMINADA' | 'AUSENTE'> {
    if (i.origenLista !== 'INICIO' && i.origenLista !== 'PENDIENTES') {
      await this.rechazoLocal(i, MOTIVO_LOCAL_ORIGEN); // sin origen no hay LR-KS posible ni se inventa uno (R1-22)
      return 'TERMINADA';
    }
    const lec = await this.releerKs(i.origenLista);
    if (this.ausente(i, ausencias0, id)) return 'AUSENTE';
    const v = evaluarLrKs(lec, i.clave, i.recursoId?.split('/')[0] ?? '');
    if (v === 'POSITIVA') return 'SIGUE';
    if (v === 'NEGATIVA') {
      await this.rechazoLocal(i, MOTIVO_LOCAL_NO_DISPONIBLE);
      return 'TERMINADA';
    }
    this.noEnviada(i); // fallo técnico: ni POST ni rechazo; reintentable con otra LR-KS-T (R1-21)
    return 'TERMINADA';
  }

  private notificar(): void {
    const l = this.intenciones();
    for (const o of [...this.oyentes]) o(l);
  }

  /** Cambio sin envío detrás: se avisa y se guarda sin esperar (el envío es el único que exige la escritura hecha). */
  private cambio(): void {
    void this.persistir();
    this.notificar();
  }
}
