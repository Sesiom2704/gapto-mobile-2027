// ============================================================
// GAPTO MOBILE 2027
// Fichero: ActividadScreen.tsx
// Ruta: mobile/src/screens/ActividadScreen.tsx
// Descripción: Día a día › Actividad v0 (F05 §49.4 A7/A8, §49.5 R11/R12; D-SRCH-06..09, 12, 13; P-ACT-01..03; F09 DAY-01; lámina SRCH-ACT-AFI v0.2 B1–B13 y C4). Solo lectura. Cabecera «Día a día» con pestañas Actividad / Estadísticas («Próximamente», atenuada), periodo ▾ (este mes por defecto; mes anterior, otro mes, entre fechas), búsqueda y Filtros (recuento de grupos). Lista agrupada por día con el título calculado en la línea principal, la secundaria con lo que el título no dice, el importe con signo solo si describe la magnitud (ingresos «+» neutros, transferencia sin signo) y «Total · reparto sin indicar | parcial» cuando procede; sin hora. Búsqueda en todo el historial con el alcance explícito, agrupada por mes y con el motivo de la coincidencia cuando no es evidente; «Cancelar» restaura periodo, filtros y scroll (DAY-Q08). Filtros por tipo, categoría (con subcategorías), cuenta, tercero y contexto con «Limpiar» y «Ver N resultados»; línea de filtros activos con «Limpiar». Detalle rápido de solo lectura (gasto, ingreso, transferencia) con altura estable. Estados de carga (barras), error con «Reintentar» (nunca «no hay registros») y vacío. Modo «Registros de <tercero>» (C4): filtrada por el tercero, todo el historial y sin totales. Las hojas son inmersivas (`onInmersiva`): el velo cubre la barra inferior.
// Versión: 0.1.0 (F05-05 K3 §2.6)
// Versión: 0.2.0 (F05-05 K4-C; acta K4-A2 P12, deuda K-1, CC-05-8 / DAY-Q08): «Cancelar» restaura el desplazamiento cuando la lista posterior a la cancelación ya está cargada (`onContentSizeChange` con la ref `restaurarY`), en lugar de un `setTimeout` que actuaba sobre el esqueleto y se recortaba a 0. Un solo intento; la carga, los filtros y el contrato no cambian.
// Versión: 0.3.0 (F05-06 K-7; F05 §51.8, F09 §12.104 B1/B4): la fila y la cabecera del detalle muestran el icono de la categoría (`categoria.icon_key`); transferencia con el icono de intercambio; «Varias» y sin categoría, icono de reserva. Fondo neutro (tinte C3b pendiente). Nada más cambia.
// Versión: 0.4.0 (F05-06 M2-B §B1; lámina DEV A3, A4, B1, B2; D-DEV-01, 06, 07; P-DEV-03, 04): devolución contextual. El detalle de un gasto que no es devolución ofrece «Registrar devolución» (abre la tarea de devolución, `onRegistrarDevolucion`); el de una compra con devoluciones las lista (tocar abre la devolución) con lo devuelto y el neto derivado; el de una devolución muestra «Devolución de: <compra> ›» (vuelve a la compra), el abono (recibido en <cuenta> o pendiente) y, si está pendiente, «Registrar abono» (hoja B2). La fila de una devolución con el abono pendiente admite el swipe «Cobrado» (en un contenedor que captura el movimiento horizontal, para que el Pressable de la fila no se quede el gesto) y la acción de accesibilidad «Cobrado»; los dos abren la misma hoja con confirmación de cuenta y fecha. `abrir` abre el detalle de un hecho desde fuera (ida y vuelta tras registrar). Tras un abono se recargan la lista y el detalle.
// Versión: 0.5.0 (F05-06 M2-C; acta M2 iPhone O-1; P-DEV-04): pista visual del swipe «Cobrado». Al arrastrar a la izquierda la fila sigue al dedo (con tope `TOPE_SWIPE`) y deja ver detrás la franja «Confirmar abono»; al superar `UMBRAL_SWIPE` la franja pasa al color de acento. Al soltar, la fila vuelve con animación; por encima del umbral se abre la misma hoja de siempre. La franja es decorativa (oculta a VoiceOver); el toque, el scroll vertical, la acción accesible «Cobrado» y las demás filas no cambian.
// Versión: 0.6.0 (F05-06 M3 §B1; lámina REP v0.2 E5/E6, P-REP-03/04): el detalle de un gasto que no es devolución lee su reparto (GET /v1/hechos/{id}/reparto, solo si la raíz pasa `onCorregirReparto`) y ofrece «Pendiente con <persona>» por cada parte con deuda y «Corregir reparto» cuando el servidor lo considera corregible; si no lo es, no se ofrece nada que el motor no admita. Ambos se abren fuera de la pantalla (tareas inmersivas de la raíz).
// Versión: 0.7.0 (F05-06 M5 SWIPE; regla de Moisés del 2026-10-22, sustituye a DAY-RULE-03 en lo que contradiga): el swipe «Cobrado» de una devolución con el abono pendiente es una acción rápida cuando es inequívoca: importe de la devolución, cuenta ORIGINAL demostrable de la compra (P-DEV-02 con M2-D; el servidor la admite sin capacidad) y fecha de hoy. La fila sale, el aviso «Devolución de <compra> cobrada · Deshacer» dura 5 s y después se registra el abono (useAccionRapida). La cuenta original se lee con la lista, nunca en el gesto. Sin cuenta original (o sin poder leerla) el gesto abre la hoja de siempre. El gesto y la franja son los comunes (FilaDeslizable); la franja dice «Cobrado». «Registrar abono» del detalle sigue abriendo la hoja.
// Versión: 0.8.0 (F05-06 M5 SWIPE2; lámina SWIPE-01 v0.2 S7/S8; SWIPE-RULE): cada fila va en tarjeta con los dos lados. Derecha: «Recibido» en una devolución con el abono pendiente (acción rápida solo con la cuenta original demostrable; si no, la hoja) o «Repetir hoy» cuando el registro se puede reconstruir (`repetibleHoy`): al soltar se leen su detalle y las capacidades de hoy y, sin dudas, aviso «Repetido hoy: <registro> · <importe> · Deshacer» y a los 5 s una intención NUEVA con fecha de hoy por la ruta de registro del tipo; con dudas abre el detalle. La fila original no sale (es otra intención). Izquierda: «Más» (abre el detalle). Nunca anular, borrar ni corregir por swipe.
// Versión: 0.9.0 (F05-06 M5 SWIPE3; lámina SWIPE-01 v0.3): lados `principal` («Recibido» / «Repetir hoy», se desliza a la izquierda) y `alternativa` («Más», a la derecha), del componente común. El scroll cierra la fila abierta.
// Versión: 0.10.0 (F05-06 M1; lámina EDIT-HECHO v0.1 D-EDIT-01, 06, 07; CONTRATO_M1 v0.1 §2): el detalle ofrece «Más» (si la raíz pasa `onCorregirHecho`): lee la elegibilidad del servidor (GET …/edicion) y abre la hoja con «Corregir» (tarea inmersiva fuera de la pantalla) y «Anular por duplicado» (hoja B1 con la declaración explícita y el motivo), atenuadas con su motivo cuando no se admiten. Anular no borra: tras confirmar, «Registro anulado» y la lista vuelve a leer. Un reintento tras un fallo de conexión usa la MISMA intención. Sin swipe de editar ni anular.
// Versión: 0.11.0 (F05-06 M1 v1.1; Q9 opción (a)): en un registro de V3, «Más › Corregir categoría» (solo si el servidor trae la acción): hoja con lo que no cambia, categoría actual → nueva (selector del registro con la naturaleza del efecto), motivo y «Guardar categoría». Al guardar, «Categoría corregida» y la lista vuelve a leer; «Ver registro» reabre el detalle. Un reintento tras un fallo de conexión usa la MISMA intención. Corregir y anular de V3 siguen atenuados con su motivo.
// Versión: 0.11.1 (F05-07 G1 SDK 58, decisión de Moisés del 2026-10-25): la ref del scroll se tipa con `ScrollViewInstance` (RN 0.88). Solo tipos; nada más cambia.
// Versión: 0.12.0 (F05-D052 paso 2 · C-03, §66.A.8): el detalle de un gasto con `posiciones_vinculadas` ACTIVAS ofrece «Pendiente con <quién>» por cada derecho (separadas de las partes del reparto, sin duplicar) y pasa su `entidad_id`.
// Versión: 0.13.0 (F05-D056 §70.2, H-DIAG-02): el subtítulo del detalle usa `nombreTipoFila` (un cobro de posición ya no dice «Entre cuentas») y la cuenta de una liquidación se rotula por su papel («Cobrado en» / «Pagado con»).
// Versión: 0.13.1 (F05-D056, decisión 2 de Moisés del 2026-10-29): los títulos de la lista, del detalle, de «Más» y del aviso de «Repetir hoy» salen de `domain/titulos_dia.ts` (`tituloFilaDia`, `nombreTipoFila`), módulo propio de Día a día; `actividad.ts` y `registro.ts` vuelven a ser los de 9c62d69.
// Versión: 0.14.0 (F05-D056 paso 2, COLA-AR v1.0, F05 §70.A): «Recibido» (F2, abono) y «Repetir hoy» (F3) son acciones de la cola de la app (`useAccionFinanciera`): la petición se compone al soltar con la identidad del swipe y sobrevive a la navegación y a cerrar la app; el aviso dice «Registrando…» hasta el 2xx. Sin `nuevoId` no hay acción rápida (se retira el `?? (() => '')`, que habría enviado una identidad vacía).
// Versión: 0.14.1 (F06-M1 Tokens, V1 con anillo (F06-D003; dictamen PT-01..PT-12 del 2026-11-05)): el texto y los iconos con significado usan los tokens de rol (`accentText`, `criticalText`, `positiveText`, `warningText`); los rellenos semánticos siguen solo como relleno, borde o fondo.
// Versión: 0.15.0 (F06 T1 UX-1 · M-07, DM-06: la fecha usa el componente único `CampoFecha` (chips, campo dd/mm/aaaa con máscara y calendario en JS); se conservan el estado, las reglas de cada campo, los testID y los textos de validación; «Entre fechas»: solo fechas que existen y d ≤ h; el servidor ya rechaza 31/02, dt.date).
// Versión: 0.16.0 (F06 T1-F06 B3 · fila patrimonial de Actividad, R1 v0.8 §II.5 y lámina L-6; autorizada en lista cerrada por la decisión de Moisés afaac92d…, solo presentación): la fila de un hecho ADQUISICION_PATRIMONIAL o MEJORA_PATRIMONIAL lleva el icono de propiedad (`iconoPatrimonial`, por el tipo del HECHO, HF-14). Nada más cambia.
// Versión: 0.17.0 (F06 T2-F06 PAG, §1.5 del mandato; lista cerrada de F05 autorizada por el párrafo 3 del literal de PAG (decisión 3 del lote 35, bfbba1e6…); Q-VP-03): la fila de una reforma pinta, bajo la secundaria, las líneas de `lineasReforma` («Salió de tu cuenta: −N €» si difiere de tu parte y la posición en su sentido). Nada más cambia.
// Versión: 0.18.0 (F06 T2-F06 CAT-VIV N1 (L-04, lámina SET-CAT/REG-CAT v1.0) R07; OBL-VIV-01.6, D-CV-01): el detalle de un gasto con `aviso_vivienda_sin_propiedad` muestra el aviso «Categoría asociada a vivienda, sin propiedad» con su explicación, SIN acción (no ofrece asociar una propiedad). Nada más cambia.
// Versión: 0.19.0 (F06 T3-F06 bloque 2 F06-01H; literal F05 Q3-Hd v1.1): HD-C4: el detalle rápido dice «Recibido en» para el rol `PRESTAMO_RECIBIDO`.
// Versión: 0.20.0 (F06 T3 · cadena de noche 21->22-11, T-D MANT N3 cliente; D-C7-09 / OBS-03): la «Nota» del detalle presenta el concepto del desembolso como «Préstamo recibido» (`conceptoPresentado`).
// Versión: 0.21.0 (F06-04a M3 noche 07→08 (mandato f65023a8…, contrato v0.4.1 a82d4fd7…, decisión 07l)): B2/B3 «Parte de ‹persona›» (D-M3-08). Si el detalle de un cobro trae `actores` (L-ACT, solo en cobros de renta y con el flag), muestra «Tu parte» y «Parte de ‹cotitular›» y, con las obligaciones activas del reparto del hecho, «Le debes a ‹persona› ‹saldo› ›», que abre «Pendiente con». Solo lectura y navegación; sin `actores` el detalle no cambia.
// Versión: 0.22.0 (F06-04a M3 · rebase sobre integ-m2-h4-pc (reanudacion 0808, mandato 7fea013a…; decision 08a, N3)): B3: «Parte de ‹persona›» con el mismo espacio que las demás líneas del detalle (tras «Nota»).
// Versión: 0.23.0 (F06 1220 UI · decisión 17v de Moisés del 2026-12-19, prueba iPhone V-03; tarjeta aplicada por 17ao): «Día a día» se abre SIN mes seleccionado (periodo `TODO`): todos los registros en scroll, más recientes primero, y el filtro de mes se aplica al tocarlo; tocar de nuevo el atajo marcado lo quita. Resueltos con la recomendada: (1) rendimiento: se mantiene la paginación del servidor y la lista carga la página siguiente sola al acercarse al final (el botón «Cargar más» queda de respaldo); (2) el filtro se recuerda mientras la app está abierta porque la pantalla es persistente (no se guarda en disco: al reabrir la app vuelve a todo); (3) separadores de mes entre los grupos de día cuando el periodo abarca varios meses (`conSeparadoresMes`).
// Versión: 0.21.0 (F06 T6 · Retoques 2 R8, «Mejoras» punto 8): el valor de cada magnitud del detalle se presenta con `textoValorMagnitud` («12.000000 €» → «12,00 €»); solo presentación.
// Versión: 0.22.0 (F06 T6 · tandas 2-3, DAY-MES v0.2 + BUS-PER v0.4): el desplegable de periodo («Este mes», «Mes anterior», «Otro mes», «Entre fechas») pasa a la fila común `BuscadorPeriodo`: buscador (abre la búsqueda de siempre, en todo el historial, con «Cancelar») y «Filtros» a la derecha; chips «Este mes» (por defecto), «Mes anterior», «Mes ▾» (SEL-MES por fecha del registro, SIN recuentos: no hay lectura que los dé sin backend nuevo; meses hasta el actual) y «Fechas ▾» (desde/hasta con calendario); resumen «<periodo> · N registros». Se conservan las cuatro opciones; lista, filas, filtros, búsqueda y «Cancelar» no cambian.
// Versión: 0.22.1 (F06 T6/T4 · inserción en la cola larga, punto 7a; acta del iPhone del 2026-11-26, punto 19): la fila de periodo (vía `BuscadorPeriodo`) y la fila de filtro «Tipo» de la hoja de filtros van en `FilaChips`: una sola línea siempre, sin salto ni scroll horizontal.
// Versión: 0.23.0 (F06 T6 · cola del 27-11, 8b; pruebas 9 y 11 del iPhone del 27-11): «Filtros» pasa a un icono dentro del buscador (con el número de filtros), así que el buscador y la fila de periodo miden lo mismo que en Pendientes; la hoja «Filtros» se cierra SIN aplicar con «✕» o tocando fuera: el borrador se descarta y los filtros quedan como estaban al abrirla.
// Versión: 0.24.0 (F06 T6 · 8b, W1′ de ADENDA_06; checklist B, B4/B5 estándar de hojas): las listas del filtro (tipo, categoría, cuenta…) se cierran con «✕» y tocando fuera, sin aplicar.
// Versión: 0.25.0 (F06 0912D · integ-tren-b, mandato 190381b7…): integra el historial de M3 y el de t6-apariencia; sin otro cambio que la unión.
// Versión: 0.24.1 (ADENDA_13 C; AJ-SET-APA-04): `tipo`/`importe`/`escalarTexto` se leen con useEscala() (escala del proveedor, no global); migración mecánica, sin cambio de tamaños.
// Versión: 0.25.0 (F06 UXF N3 D3–D5, CONTRATO_N3_D3_D5_v0.4 (d3d0d3cf…2a5a) + ADENDA_CONTRATO_N3_v0.4-A (fcdba7cd…d61b); rama t6-n3-d3d5, sin integrar): D3: «Detalle», «Categoría corregida» y «Anulado» reciben `onCerrar` = `setHoja(null)` (el callback exacto de su «Cerrar», que se retira), con la etiqueta veraz «Cerrar» (lectura o resultado ya aplicado; AJ-N3-03). `hoja-lista-filtro` retira su «Cerrar» aparte (ya tenía ✕ y fuera). «Filtros» no cambia.
// Versión: 0.26.0 (F06 0912D · integ-tren-b, mandato 190381b7…): integra con t6-apariencia-escala (useEscala, AJ-SET-APA-04); el código nuevo de M3 lee `tipo`/`importe` de useEscala igual que el resto; sin otro cambio.
// Versión: 0.27.0 (F06 0912D · integ-tren-b, mandato 190381b7…): integra N3 D3–D5 (t6-n3-d3d5) con el historial ya integrado; sin otro cambio que la unión.
// ============================================================

import { Ionicons } from '@expo/vector-icons';
import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { Pressable, ScrollView, StyleSheet, Text, TextInput, View, type ScrollViewInstance } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import type { ClienteApi, DetalleActividad, EdicionHecho, FilaActividad, TipoActividad } from '../api/cliente';
import { AbonoHoja } from '../components/AbonoHoja';
import { HojaAnularDuplicado, HojaCorregirCategoria, HojaMasHecho } from '../components/EdicionHecho';
import { usarIntencion } from '../components/Prevision';
import { accesibilidadLados, FilaDeslizable, propsScrollSwipe, propsZonaSwipe, type LadoSwipe } from '../components/AccionRapida';
import { useAccionFinanciera } from '../components/ColaAccionRapida';
import { BotonPrimario, BotonTexto, Chip, FilaChips } from '../components/Basicos';
import { BuscadorPeriodo, HojaFechas, SelectorMes, type SeleccionPeriodo } from '../components/BuscadorPeriodo';
import { CampoFecha } from '../components/CampoFecha';
import { Hoja } from '../components/HojasCategoria';
import { BotonSecundario, CargaArbol, IconoCategoriaVista, SelectorCategorias } from '../components/SelectorCategorias';
import {
  cercaDelFinal,
  conSeparadoresMes,
  agrupar,
  consulta,
  etiquetasFiltros,
  Filtros,
  gruposActivos,
  importeFila,
  lineasReforma,
  marcaReparto,
  mesDelPeriodo,
  NOMBRE_FILTRO_TIPO,
  Periodo,
  secundariaFila,
  SIN_FILTROS,
  textoAlcance,
  textoCoincidencia,
  textoPeriodo,
  textoTuParte,
  tituloTransferencia,
} from '../domain/actividad';
import { textosAbono, textosRepetir } from '../domain/textosCola';
import { conceptoPresentado, nombreTipoFila, tituloFilaDia } from '../domain/titulos_dia';

/** Sin `nuevoId` la pantalla no ofrece acciones rápidas: nunca se compone una intención sin identidad. */
const sinIdentidad = (): string => {
  throw new Error('ActividadScreen sin nuevoId: no hay acción rápida');
};
import { construirArbol, elegible, motivoNoSeleccionable, visibleEnRegistro } from '../domain/categoria';
import { nombreCorto, ofreceRegistrarAbono, ofreceRegistrarDevolucion, TEXTO_NETO, textoDevolucionDe } from '../domain/devolucion';
import { ayer, ddmmaaaaAIso, diaMesAnioIso, diaMesIso, isoLocal, mesAnioIso, mesDesplazadoIso } from '../domain/fechas';
import { formatearEur } from '../domain/importe';
import { textoValorMagnitud } from '../domain/magnitud';
import { claveMes, textoTramo } from '../domain/periodo_comun';
import { iconoPatrimonial } from '../domain/compra';
import { esFechaIso } from '../domain/intencion';
import { categoriaLista, componerAnulacion, componerCorreccionCategoria, TEXTO_ANULADO, TEXTO_CATEGORIA_CORREGIDA } from '../domain/edicion';
import { componerRepetir, repetibleHoy, type CapacidadesRepetir } from '../domain/repetir';
import type { RepartoDeHecho } from '../domain/reparto';
import { partesCobroRenta } from '../domain/rentas';
import { filtrar } from '../domain/maestros';
import { TEXTO_AVISO_VIVIENDA, TEXTO_AVISO_VIVIENDA_DETALLE } from '../domain/propiedad_registro';
import { useEscala, useTema } from '../theme/tema';
import { espacio, radio, TACTIL_MIN } from '../theme/tokens';

type Carga = { fase: 'CARGANDO' } | { fase: 'ERROR' } | { fase: 'OK'; filas: FilaActividad[]; siguiente: string | null; total: number };
type HojaAbierta =
  | null
  | { h: 'SEL_MES' }
  | { h: 'FECHAS' }
  | { h: 'FILTROS' }
  | { h: 'F_CATEGORIA' }
  | { h: 'F_LISTA'; campo: 'cuenta' | 'tercero' | 'contexto' }
  | { h: 'DETALLE'; id: string }
  | { h: 'ABONO'; dev: { id: string; titulo: string; importe: string; origenId: string }; volverA: string | null }
  | { h: 'MAS'; id: string; titulo: string; e: EdicionHecho }
  | { h: 'ANULAR'; id: string; titulo: string; e: EdicionHecho }
  | { h: 'ANULADO'; titulo: string }
  | { h: 'CATEGORIA'; id: string; titulo: string; e: EdicionHecho }
  | { h: 'CATEGORIA_ELEGIR'; id: string; titulo: string; e: EdicionHecho }
  | { h: 'CATEGORIA_OK'; id: string; titulo: string };
type Opcion = { id: string; nombre: string; detalle?: string };

export const TEXTO_ERROR = 'No se ha podido cargar la actividad';
export const TEXTO_ERROR_DETALLE = 'Revisa la conexión. Tus registros no se han perdido.';
export const TEXTO_EDICION = 'Para cambiar este registro hará falta la edición (prevista en F05-06).';
export const TEXTO_ENTRE_CUENTAS_DETALLE = 'No es un gasto ni un ingreso: tu dinero cambia de cuenta.';
export const TEXTO_MES_NATURAL = 'El mes es el natural mientras F08 no defina el mes financiero (día de inicio en Ajustes).';
const PAUSA_MS = 300;

/** Tandas 2-3 (DAY-MES + BUS-PER): selección común del periodo de Día a día. «Otro mes» del mes en curso o del anterior se
 *  pinta en su atajo («Este mes», «Mes anterior»); el resto, como «Oct 2026 ✕». */
export function seleccionDe(per: Periodo, hoyIso: string): SeleccionPeriodo {
  if (per.tipo === 'OTRO_MES') {
    if (per.mes.slice(0, 7) === hoyIso.slice(0, 7)) return { tipo: 'ATAJO', clave: 'ESTE_MES' };
    if (per.mes.slice(0, 7) === mesDesplazadoIso(hoyIso, -1).slice(0, 7)) return { tipo: 'ATAJO', clave: 'MES_ANTERIOR' };
    return { tipo: 'MES', anio: Number(per.mes.slice(0, 4)), mes: Number(per.mes.slice(5, 7)) };
  }
  if (per.tipo === 'ENTRE_FECHAS') return { tipo: 'FECHAS', desde: per.desde, hasta: per.hasta };
  return { tipo: 'ATAJO', clave: per.tipo };
}

/** Mes elegido en SEL-MES → periodo de Día a día (el mes en curso y el anterior, a sus atajos). */
export function periodoDeMes(anio: number, mes: number, hoyIso: string): Periodo {
  const iso = `${claveMes(anio, mes)}-01`;
  if (iso.slice(0, 7) === hoyIso.slice(0, 7)) return { tipo: 'ESTE_MES' };
  if (iso.slice(0, 7) === mesDesplazadoIso(hoyIso, -1).slice(0, 7)) return { tipo: 'MES_ANTERIOR' };
  return { tipo: 'OTRO_MES', mes: iso };
}

/** Línea 3 de BUS-PER: «Noviembre 2026», «3–17 oct 2026» o «Todo el historial». */
export function resumenPeriodo(per: Periodo, hoyIso: string): string {
  const mayus = (t: string) => (t ? t[0].toUpperCase() + t.slice(1) : t);
  if (per.tipo === 'ESTE_MES') return mayus(mesAnioIso(hoyIso));
  if (per.tipo === 'MES_ANTERIOR') return mayus(mesAnioIso(mesDesplazadoIso(hoyIso, -1)));
  if (per.tipo === 'OTRO_MES') return mayus(mesAnioIso(per.mes));
  if (per.tipo === 'ENTRE_FECHAS') return textoTramo(per.desde, per.hasta);
  return 'Todo el historial';
}

export function ActividadScreen(p: {
  cliente: ClienteApi;
  ahora: () => Date;
  refresco?: number;
  onRegistrar?: () => void;
  onInmersiva?: (x: boolean) => void;
  /** C4: «Registros de <tercero>» (filtrada por el tercero, todo el historial, sin totales). */
  tercero?: { id: string; nombre: string; onAtras: () => void; onLimpiar?: () => void } | null;
  /** F05-06 M2: «Registrar devolución» desde el detalle de un gasto (tarea inmersiva fuera de la pantalla). */
  onRegistrarDevolucion?: (origenId: string) => void;
  /** F05-06 M2: identidad nueva para «Registrar abono». */
  nuevoId?: () => string;
  /** F05-06 M2: abre el detalle de un hecho desde fuera (ida y vuelta tras registrar una devolución). */
  abrir?: { id: string; clave: number } | null;
  /** F05-06 M3: «Corregir reparto» y «Pendiente con <persona>» desde el detalle de un gasto. */
  onCorregirReparto?: (hechoId: string) => void;
  /** `entidadId` (C-03, §66.A.8): el derecho concreto elegido en el detalle. */
  onPendienteCon?: (t: { terceroId: string; nombre: string; entidadId?: string }) => void;
  /** F05-06 M1: «Corregir» desde «Más» del detalle (tarea inmersiva fuera de la pantalla). */
  onCorregirHecho?: (hechoId: string, titulo: string) => void;
}) {
  const { tipo } = useEscala();
  const { c } = useTema();
  const inset = useSafeAreaInsets();
  const hoy = useMemo(() => p.ahora(), [p.ahora]);
  const hoyIso = isoLocal(hoy);
  const ayerIso = isoLocal(ayer(hoy));
  const inicialFiltros: Filtros = p.tercero ? { ...SIN_FILTROS, tercero: { id: p.tercero.id, nombre: p.tercero.nombre } } : SIN_FILTROS;
  const inicialPeriodo: Periodo = { tipo: 'TODO' };
  // El primer atajo es el periodo inicial: la ✕ del mes o de las fechas vuelve a él.
  const atajosActividad = [
    ...(p.tercero ? [{ clave: 'TODO', etiqueta: 'Todo' }] : []),
    { clave: 'ESTE_MES', etiqueta: 'Este mes' }, { clave: 'MES_ANTERIOR', etiqueta: 'Mes anterior' },
  ];
  const [periodo, setPeriodo] = useState<Periodo>(inicialPeriodo);
  const [filtros, setFiltros] = useState<Filtros>(inicialFiltros);
  const [buscando, setBuscando] = useState(false);
  const [texto, setTexto] = useState('');
  const [textoVigente, setTextoVigente] = useState('');
  const [carga, setCarga] = useState<Carga>({ fase: 'CARGANDO' });
  const [hoja, setHoja] = useState<HojaAbierta>(null);
  const [borrador, setBorrador] = useState<Filtros>(inicialFiltros);
  const [recuento, setRecuento] = useState<number | null>(null);
  const [arbol, setArbol] = useState<CargaArbol>({ fase: 'CARGANDO' });
  const [opciones, setOpciones] = useState<{ cuenta: Opcion[]; tercero: Opcion[]; contexto: Opcion[] } | null>(null);
  const [reparto, setReparto] = useState<RepartoDeHecho | null>(null);
  /** F06-04a M3 (D-M3-08) · B2/B3: deudas del cobro de una renta (solo lectura: «Le debes a … ›» → «Pendiente con»). */
  const [deudasRenta, setDeudasRenta] = useState<{ hechoId: string; filas: NonNullable<RepartoDeHecho['posiciones_vinculadas']> } | null>(null);
  const [detalle, setDetalle] = useState<{ fase: 'CARGANDO' } | { fase: 'ERROR' } | { fase: 'OK'; d: DetalleActividad }>({ fase: 'CARGANDO' });
  const [cargandoMas, setCargandoMas] = useState(false);
  const peticion = useRef(0);
  const scroll = useRef<ScrollViewInstance | null>(null);
  const desplazamiento = useRef(0);
  const guardado = useRef<{ periodo: Periodo; filtros: Filtros; y: number } | null>(null);
  // K4-C (P12): desplazamiento pendiente de restaurar tras «Cancelar», y la petición vigente al cancelar. Se aplica
  // una sola vez cuando la lista POSTERIOR a la cancelación ya está cargada (nunca sobre el esqueleto ni sobre los
  // resultados de la búsqueda que aún se ven hasta que se relanza la carga).
  const restaurarY = useRef<{ y: number; desde: number } | null>(null);

  useEffect(() => {
    p.onInmersiva?.(hoja !== null);
  }, [hoja]);
  useEffect(() => () => p.onInmersiva?.(false), []);

  // Búsqueda: tras una pausa se aplica el texto vigente.
  useEffect(() => {
    const t = setTimeout(() => setTextoVigente(buscando ? texto.trim() : ''), PAUSA_MS);
    return () => clearTimeout(t);
  }, [texto, buscando]);

  const cargar = useCallback(async () => {
    const n = ++peticion.current;
    setCarga({ fase: 'CARGANDO' });
    if (buscando && textoVigente === '') return setCarga({ fase: 'OK', filas: [], siguiente: null, total: 0 });
    const r = await p.cliente.actividad(consulta(periodo, filtros, hoyIso, buscando ? textoVigente : null));
    if (n !== peticion.current) return;
    setCarga(r.tipo === 'OK' ? { fase: 'OK', filas: r.datos.filas, siguiente: r.datos.siguiente, total: r.datos.total } : { fase: 'ERROR' });
  }, [p.cliente, periodo, filtros, buscando, textoVigente, hoyIso]);
  useEffect(() => {
    void cargar();
  }, [cargar, p.refresco]);

  const cargarMas = async () => {
    if (carga.fase !== 'OK' || !carga.siguiente || cargandoMas) return;
    setCargandoMas(true);
    const n = peticion.current;
    const r = await p.cliente.actividad({ ...consulta(periodo, filtros, hoyIso, buscando ? textoVigente : null), cursor: carga.siguiente });
    setCargandoMas(false);
    if (n !== peticion.current || r.tipo !== 'OK') return;
    setCarga({ fase: 'OK', filas: [...carga.filas, ...r.datos.filas], siguiente: r.datos.siguiente, total: r.datos.total });
  };

  // ---------------------------------------------------------------- búsqueda (DAY-Q08)
  const abrirBusqueda = () => {
    guardado.current = { periodo, filtros, y: desplazamiento.current };
    restaurarY.current = null;
    setTexto('');
    setTextoVigente('');
    setBuscando(true);
  };
  const cancelarBusqueda = () => {
    const g = guardado.current;
    setBuscando(false);
    setTexto('');
    setTextoVigente('');
    if (g) {
      setPeriodo(g.periodo);
      setFiltros(g.filtros);
      restaurarY.current = { y: g.y, desde: peticion.current };
    }
  };
  // Un solo intento sobre la lista ya cargada; si el contenido es más corto que y, el ScrollView recorta.
  const restaurarDesplazamiento = () => {
    const r = restaurarY.current;
    if (!r || carga.fase !== 'OK' || peticion.current <= r.desde) return;
    restaurarY.current = null;
    scroll.current?.scrollTo({ y: r.y, animated: false });
  };

  // ---------------------------------------------------------------- filtros (DAY-Q09)
  const abrirFiltros = async () => {
    setBorrador(filtros);
    setHoja({ h: 'FILTROS' });
    if (opciones === null) {
      const [cu1, cu2, cu3, te, cx] = await Promise.all([
        p.cliente.cuentasElegibles('GASTO', hoyIso),
        p.cliente.cuentasElegibles('INGRESO', hoyIso),
        p.cliente.cuentasElegibles('TRANSFERENCIA_ORIGEN', hoyIso),
        p.cliente.listarTerceros(),
        p.cliente.listarContextos(),
      ]);
      const cuentas = new Map<string, Opcion>();
      for (const r of [cu1, cu2, cu3]) if (r.tipo === 'OK') for (const x of r.datos.cuentas) cuentas.set(x.cuenta_id, { id: x.cuenta_id, nombre: x.nombre });
      setOpciones({
        cuenta: [...cuentas.values()],
        tercero: te.tipo === 'OK' ? te.datos.terceros.map((t) => ({ id: t.id, nombre: t.nombre, detalle: t.enabled ? undefined : 'Inactivo' })) : [],
        contexto: cx.tipo === 'OK' ? cx.datos.contextos.map((x) => ({ id: x.id, nombre: x.nombre, detalle: x.enabled ? undefined : 'Desactivado' })) : [],
      });
    }
  };
  useEffect(() => {
    if (hoja?.h !== 'FILTROS') return;
    let vivo = true;
    setRecuento(null);
    void (async () => {
      const r = await p.cliente.actividad({ ...consulta(periodo, borrador, hoyIso, null), limite: 1 });
      if (vivo && r.tipo === 'OK') setRecuento(r.datos.total);
    })();
    return () => {
      vivo = false;
    };
  }, [hoja?.h, borrador, periodo]);
  const abrirCategoria = async () => {
    setHoja({ h: 'F_CATEGORIA' });
    if (arbol.fase !== 'OK') {
      const r = await p.cliente.arbolCategorias();
      setArbol(r.tipo === 'OK' ? { fase: 'OK', arbol: construirArbol(r.datos.categorias) } : { fase: 'ERROR' });
    }
  };
  const aplicarFiltros = () => {
    setFiltros(borrador);
    setHoja(null);
  };
  // 8b (prueba 11): salir sin aplicar. El borrador se descarta; `filtros` sigue como al abrir la hoja.
  const cancelarFiltros = () => {
    setBorrador(filtros);
    setHoja(null);
  };
  // C4: «Limpiar» deja la Actividad normal (Día a día sin filtros); si no, quita los filtros.
  const limpiar = () => (p.tercero?.onLimpiar ? p.tercero.onLimpiar() : setFiltros(p.tercero ? inicialFiltros : SIN_FILTROS));

  // ---------------------------------------------------------------- detalle (DAY-RULE-01/02)
  const abrirDetalle = async (id: string) => {
    setHoja({ h: 'DETALLE', id });
    setDetalle({ fase: 'CARGANDO' });
    setReparto(null);
    setDeudasRenta(null);
    const r = await p.cliente.detalleActividad(id);
    setDetalle(r.tipo === 'OK' ? { fase: 'OK', d: r.datos } : { fase: 'ERROR' });
    // F06-04a M3 · B3: un cobro de renta (L-ACT presente solo con el flag) lee sus obligaciones con el reparto del hecho.
    if (r.tipo === 'OK' && actoresDe(r.datos) && p.onPendienteCon) {
      const rep = await p.cliente.repartoDeHecho(id).catch(() => null);
      if (rep && rep.tipo === 'OK') setDeudasRenta({ hechoId: id, filas: (rep.datos.posiciones_vinculadas ?? []).filter((x) => x.estado === 'ACTIVA' && x.tipo === 'OBLIGACION_PAGO') });
    }
    if (r.tipo === 'OK' && p.onCorregirReparto && ofreceRegistrarDevolucion(r.datos)) {
      const rep = await p.cliente.repartoDeHecho(id);
      if (rep.tipo === 'OK') setReparto(rep.datos);
    }
  };
  useEffect(() => {
    if (p.abrir) void abrirDetalle(p.abrir.id);
  }, [p.abrir?.clave]);

  // ---------------------------------------------------------------- abono (D-DEV-07, P-DEV-04)
  const abrirAbono = (f: FilaActividad, volverA: string | null) => {
    if (!ofreceRegistrarAbono(f) || !f.devolucion_de) return;
    setHoja({ h: 'ABONO', volverA, dev: { id: f.id, titulo: textoDevolucionDe(f.devolucion_de), importe: f.importe_total ?? '0', origenId: f.devolucion_de.hecho_id } });
  };
  // Acción rápida (regla del 2026-10-22): la cuenta original demostrable de cada devolución pendiente se lee con la
  // lista (undefined = sin leer o fallo; null = no hay original), para que ni el gesto ni «Deshacer» toquen el servidor.
  const [compras, setCompras] = useState<Record<string, { cuenta_id: string; nombre: string } | null>>({});
  const origenesPendientes = carga.fase === 'OK' && p.nuevoId
    ? [...new Set(carga.filas.filter(ofreceRegistrarAbono).map((f) => f.devolucion_de!.hecho_id))].sort().join('|') : '';
  useEffect(() => {
    let vigente = true;
    for (const id of origenesPendientes ? origenesPendientes.split('|') : []) {
      void p.cliente.contextoDevolucion(id).then(
        (r) => { if (vigente && r.tipo === 'OK') setCompras((m) => ({ ...m, [id]: r.datos.cuenta_compra })); },
        () => undefined,
      );
    }
    return () => {
      vigente = false;
    };
  }, [origenesPendientes, p.cliente]);
  // COLA-AR (§70.A): sin `nuevoId` no hay acción rápida (nunca una identidad vacía); la pantalla lo recibe siempre de la app.
  const rapida = useAccionFinanciera({ cliente: p.cliente, nuevoId: p.nuevoId ?? sinIdentidad, onHecha: () => cargar() });
  const deslizarAbono = (f: FilaActividad) => {
    const cuenta = f.devolucion_de ? compras[f.devolucion_de.hecho_id] : undefined;
    if (!p.nuevoId || !ofreceRegistrarAbono(f) || !f.devolucion_de || !f.importe_total || !cuenta) return abrirAbono(f, null);
    rapida.lanzar({
      clave: f.id,
      ruta: 'ABONO',
      recursoId: f.id,
      textos: textosAbono(nombreCorto(f.devolucion_de), f.importe_total),
      componer: (id) => ({ intencion_id: id, cuenta_id: cuenta.cuenta_id, fecha: hoyIso }),
    });
  };
  // «Repetir hoy»: el detalle y las capacidades de hoy se leen al soltar; tras el aviso no hay ninguna petición hasta los 5 s.
  const preparando = useRef(new Set<string>());
  const repetir = async (f: FilaActividad) => {
    if (!p.nuevoId || preparando.current.has(f.id) || rapida.oculta(`repetir-${f.id}`)) return;
    preparando.current.add(f.id);
    try {
      const op = (o: 'INGRESO' | 'TRANSFERENCIA_ORIGEN' | 'TRANSFERENCIA_DESTINO') =>
        p.cliente.cuentasElegibles(o, hoyIso).then((r) => (r.tipo === 'OK' ? r.datos.cuentas : null), () => null);
      const [d, pago, ingreso, origen, destino] = await Promise.all([
        p.cliente.detalleActividad(f.id).then((r) => (r.tipo === 'OK' ? r.datos : null), () => null),
        f.tipo === 'GASTO' ? p.cliente.cuentasPago(hoyIso).then((r) => (r.tipo === 'OK' ? r.datos.cuentas : null), () => null) : Promise.resolve(null),
        f.tipo === 'INGRESO' ? op('INGRESO') : Promise.resolve(null),
        f.tipo === 'TRANSFERENCIA' ? op('TRANSFERENCIA_ORIGEN') : Promise.resolve(null),
        f.tipo === 'TRANSFERENCIA' ? op('TRANSFERENCIA_DESTINO') : Promise.resolve(null),
      ]);
      const cap: CapacidadesRepetir = { pago, ingreso, origen, destino };
      // Comprobación previa con una identidad de prueba: el payload real se compone con la identidad de la intención.
      if (!d || !componerRepetir(f, d, cap, hoyIso, 'x')) return void abrirDetalle(f.id);
      const ruta = componerRepetir(f, d, cap, hoyIso, 'x')!.ruta;
      rapida.lanzar({
        clave: `repetir-${f.id}`,
        ruta: ruta === 'GASTO' ? 'GASTO' : ruta === 'INGRESO' ? 'INGRESO' : 'TRANSFERENCIA',
        recursoId: null,
        textos: textosRepetir(tituloTransferencia(f) ?? tituloFilaDia(f), f),
        componer: (id) => componerRepetir(f, d, cap, hoyIso, id)!.payload as Record<string, unknown> & { intencion_id: string },
      });
    } finally {
      preparando.current.delete(f.id);
    }
  };
  /** Lados de la fila (SWIPE-RULE): principal «Recibido» o «Repetir hoy»; alternativa «Más». */
  const lados = (f: FilaActividad): { principal?: LadoSwipe; alternativa?: LadoSwipe } => {
    const mas: LadoSwipe = { etiqueta: 'Más', icono: 'ellipsis-horizontal', tono: 'neutro', onEjecutar: () => void abrirDetalle(f.id) };
    if (!p.nuevoId) return { alternativa: mas };
    if (ofreceRegistrarAbono(f)) return { principal: { etiqueta: TEXTO_FRANJA_COBRADO, icono: 'checkmark', tono: 'confirmar', onEjecutar: () => deslizarAbono(f) }, alternativa: mas };
    if (repetibleHoy(f)) return { principal: { etiqueta: 'Repetir hoy', icono: 'repeat', tono: 'confirmar', onEjecutar: () => void repetir(f) }, alternativa: mas };
    return { alternativa: mas };
  };

  // ---------------------------------------------------------------- «Más»: corregir y anular (EDIT-HECHO v0.1)
  const [mas, setMas] = useState<{ cargando: boolean; error: boolean }>({ cargando: false, error: false });
  const [anular, setAnular] = useState({ declarado: false, motivo: '', otro: false, enviando: false, error: null as string | null });
  const intencionAnular = usarIntencion(p.nuevoId ?? (() => ''));
  const abrirMas = async (d: DetalleActividad) => {
    setMas({ cargando: true, error: false });
    const r = await p.cliente.edicionHecho(d.id);
    if (r.tipo !== 'OK') return setMas({ cargando: false, error: true });
    setMas({ cargando: false, error: false });
    setHoja({ h: 'MAS', id: d.id, titulo: tituloTransferencia(d) ?? tituloFilaDia(d), e: r.datos });
  };
  const confirmarAnular = async (h: { id: string; titulo: string; e: EdicionHecho }) => {
    if (!anular.declarado || !anular.motivo.trim() || anular.enviando) return;
    setAnular({ ...anular, enviando: true, error: null });
    const r = await p.cliente.anularDuplicado(h.id, componerAnulacion(h.e, anular.motivo, anular.declarado, intencionAnular.actual()));
    if (r.tipo === 'OK') {
      intencionAnular.liberar();
      setHoja({ h: 'ANULADO', titulo: h.titulo });
      return void cargar();
    }
    if (r.tipo === 'INDETERMINADO') return setAnular({ ...anular, enviando: false, error: `${r.mensaje} Puedes reintentar: no se anulará dos veces.` });
    intencionAnular.liberar();
    setAnular({ ...anular, enviando: false, error: r.mensaje });
  };

  // ---------------------------------------------------------------- «Corregir categoría» de V3 (Q9 opción (a))
  const SIN_CAT = { nueva: null as { id: string; nombre: string } | null, motivo: '', otro: false, enviando: false, error: null as string | null };
  const [cat, setCat] = useState(SIN_CAT);
  const intencionCategoria = usarIntencion(p.nuevoId ?? (() => ''));
  const elegirCategoria = async (h: { id: string; titulo: string; e: EdicionHecho }) => {
    setHoja({ ...h, h: 'CATEGORIA_ELEGIR' });
    if (arbol.fase !== 'OK') {
      const r = await p.cliente.arbolCategorias();
      setArbol(r.tipo === 'OK' ? { fase: 'OK', arbol: construirArbol(r.datos.categorias) } : { fase: 'ERROR' });
    }
  };
  const guardarCategoria = async (h: { id: string; titulo: string; e: EdicionHecho }) => {
    if (!cat.nueva || !categoriaLista(h.e, cat.nueva.id, cat.motivo) || cat.enviando) return;
    setCat({ ...cat, enviando: true, error: null });
    const r = await p.cliente.corregirCategoria(h.id, componerCorreccionCategoria(h.e, cat.nueva.id, cat.motivo, intencionCategoria.actual()));
    if (r.tipo === 'OK') {
      intencionCategoria.liberar();
      setHoja({ h: 'CATEGORIA_OK', id: h.id, titulo: h.titulo });
      return void cargar();
    }
    if (r.tipo === 'INDETERMINADO') return setCat({ ...cat, enviando: false, error: `${r.mensaje} Puedes reintentar: no se cambiará dos veces.` });
    intencionCategoria.liberar();
    setCat({ ...cat, enviando: false, error: r.mensaje });
  };

  const cerrarAbono = (registrado: boolean, volverA: string | null) => {
    if (registrado) void cargar();
    if (volverA) void abrirDetalle(volverA);
    else setHoja(null);
  };

  const nGrupos = gruposActivos(filtros) - (p.tercero ? 1 : 0);
  const etiquetas = etiquetasFiltros(filtros);
  const grupos = carga.fase === 'OK' ? agrupar(carga.filas.filter((f) => !rapida.oculta(f.id)), buscando ? 'MES' : 'DIA', hoyIso, ayerIso) : [];

  return (
    <View testID="pantalla-actividad" style={{ flex: 1, backgroundColor: c.background }} {...propsZonaSwipe}>
      <View style={{ paddingTop: inset.top + espacio.s, paddingHorizontal: espacio.l, gap: espacio.s }}>
        {p.tercero ? (
          <View style={s.filaCabecera}>
            <BotonTexto testID="actividad-atras" titulo={`‹ ${p.tercero.nombre}`} onPress={p.tercero.onAtras} />
            <Text accessibilityRole="header" style={[tipo.titleSmall, { color: c.textPrimary }]}>{`Registros de ${p.tercero.nombre}`}</Text>
            <View style={{ width: 72 }} />
          </View>
        ) : buscando ? null : (
          <>
            <Text accessibilityRole="header" style={[tipo.titleLarge, { color: c.textPrimary }]}>Día a día</Text>
            <View style={s.pestanas}>
              <View testID="pestana-actividad" accessibilityRole="tab" accessibilityState={{ selected: true }} style={[s.pestana, { borderBottomColor: c.accent }]}>
                <Text style={[tipo.subheadline, { color: c.accentText, fontWeight: '600' }]}>Actividad</Text>
              </View>
              <View testID="pestana-estadisticas" accessibilityRole="tab" accessibilityState={{ disabled: true, selected: false }} style={s.pestana}>
                <Text style={[tipo.subheadline, { color: c.textSecondary }]}>Estadísticas · Próximamente</Text>
              </View>
            </View>
          </>
        )}
        {buscando ? (
          <View style={s.filaCabecera}>
            <TextInput
              testID="actividad-busqueda"
              accessibilityLabel="Buscar en la actividad"
              autoFocus
              value={texto}
              onChangeText={setTexto}
              placeholder="Tercero, categoría, contexto, nota o importe"
              placeholderTextColor={c.textSecondary}
              autoCorrect={false}
              style={[tipo.body, s.campo, { color: c.textPrimary, backgroundColor: c.surfaceSecondary }]}
            />
            <BotonTexto testID="actividad-cancelar-busqueda" titulo="Cancelar" onPress={cancelarBusqueda} />
          </View>
        ) : (
          // Tandas 2-3 (DAY-MES v0.2 + BUS-PER v0.4): el desplegable de periodo pasa a la fila común: buscador (abre la
          // búsqueda de siempre, en todo el historial) y «Filtros» a la derecha; «Este mes», «Mes anterior», «Mes ▾» (SEL-MES,
          // por fecha del registro; sin recuentos: no hay lectura que los dé) y «Fechas ▾»; resumen «<periodo> · N registros».
          <BuscadorPeriodo testID="actividad-bp" onAbrirBusqueda={p.tercero ? undefined : abrirBusqueda} conBuscador={!p.tercero}
            filtros={{ testID: 'actividad-filtros', activo: nGrupos > 0, onPress: () => void abrirFiltros(),
              etiqueta: nGrupos + (p.tercero ? 1 : 0) > 0 ? `Filtros · ${nGrupos + (p.tercero ? 1 : 0)}` : 'Filtros', numero: nGrupos + (p.tercero ? 1 : 0) }}
            atajos={atajosActividad} seleccion={seleccionDe(periodo, hoyIso)}
            onAtajo={(k) => setPeriodo(periodo.tipo === k ? inicialPeriodo : { tipo: k as 'ESTE_MES' | 'MES_ANTERIOR' | 'TODO' })}
            onAbrirMes={() => setHoja({ h: 'SEL_MES' })} onAbrirFechas={() => setHoja({ h: 'FECHAS' })}
            onQuitar={() => setPeriodo(inicialPeriodo)}
            resumen={carga.fase === 'OK' ? `${resumenPeriodo(periodo, hoyIso)} · ${carga.total} ${carga.total === 1 ? 'registro' : 'registros'}` : resumenPeriodo(periodo, hoyIso)} />
        )}
        {etiquetas.length > 0 && !buscando ? (
          <View testID="actividad-linea-filtros" style={s.lineaFiltros}>
            <Text style={[tipo.footnote, { color: c.textSecondary, flex: 1 }]} numberOfLines={1}>{etiquetas.join(' · ')}</Text>
            <BotonTexto testID="actividad-limpiar" titulo="Limpiar" onPress={limpiar} />
          </View>
        ) : null}
        {buscando && textoVigente !== '' ? (
          <View testID="actividad-alcance" style={[s.alcance, { backgroundColor: c.surfaceSecondary }]}>
            <Text style={[tipo.footnote, { color: c.textSecondary }]}>{textoAlcance(textoVigente, carga.fase === 'OK' ? carga.total : null)}</Text>
          </View>
        ) : null}
      </View>

      <ScrollView
        ref={scroll}
        testID="actividad-lista"
        {...propsScrollSwipe}
        onScroll={(e) => {
          desplazamiento.current = e.nativeEvent.contentOffset.y;
          const m = e.nativeEvent;
          // 17v: la página siguiente se pide sola al acercarse al final (el botón «Cargar más» queda de respaldo).
          if (cercaDelFinal(m.contentOffset.y, m.layoutMeasurement?.height ?? 0, m.contentSize?.height ?? 0)) void cargarMas();
        }}
        scrollEventThrottle={64}
        onContentSizeChange={restaurarDesplazamiento}
        contentContainerStyle={{ padding: espacio.l, paddingBottom: inset.bottom + espacio.xxl, gap: espacio.m }}
      >
        {carga.fase === 'CARGANDO' ? (
          <View testID="actividad-cargando" accessibilityLabel="Cargando" style={{ gap: espacio.s }}>
            {[0, 1, 2, 3].map((i) => (
              <View key={i} style={[s.barra, { backgroundColor: c.surfaceSecondary }]} />
            ))}
          </View>
        ) : null}
        {carga.fase === 'ERROR' ? (
          <View testID="actividad-error" accessibilityRole="alert" style={[s.tarjetaError, { backgroundColor: c.partialSurface }]}>
            <Text style={[tipo.bodyEmphasis, { color: c.textPrimary }]}>{TEXTO_ERROR}</Text>
            <Text style={[tipo.footnote, { color: c.textSecondary }]}>{TEXTO_ERROR_DETALLE}</Text>
            <BotonSecundario testID="actividad-reintentar" titulo="Reintentar" onPress={() => void cargar()} />
          </View>
        ) : null}
        {carga.fase === 'OK' && carga.filas.length === 0 && !(buscando && textoVigente === '') ? (
          <View testID="actividad-vacio" style={s.vacio}>
            {buscando ? (
              <>
                <Text style={[tipo.bodyEmphasis, { color: c.textPrimary, textAlign: 'center' }]}>{`Nada coincide con «${textoVigente}»`}</Text>
                <Text style={[tipo.footnote, { color: c.textSecondary, textAlign: 'center' }]}>
                  Busca por tercero, categoría, contexto, nota o importe (por ejemplo, 48,72).
                </Text>
              </>
            ) : nGrupos > 0 ? (
              <>
                <Text style={[tipo.bodyEmphasis, { color: c.textPrimary, textAlign: 'center' }]}>Nada coincide con los filtros</Text>
                <BotonTexto testID="actividad-vacio-limpiar" titulo="Limpiar" onPress={limpiar} />
              </>
            ) : (
              <>
                <Text style={[tipo.bodyEmphasis, { color: c.textPrimary, textAlign: 'center' }]}>
                  {mesDelPeriodo(periodo, hoyIso) ? `No hay registros en ${mesDelPeriodo(periodo, hoyIso)}` : 'No hay registros en este periodo'}
                </Text>
                {p.onRegistrar && !p.tercero ? <BotonPrimario testID="actividad-registrar" titulo="Registrar" onPress={p.onRegistrar} /> : null}
              </>
            )}
          </View>
        ) : null}
        {conSeparadoresMes(grupos, !buscando && periodo.tipo !== 'ESTE_MES' && periodo.tipo !== 'MES_ANTERIOR' && periodo.tipo !== 'OTRO_MES').map((g) => (
          <View key={g.clave} testID={`grupo-${g.clave}`} style={{ gap: espacio.xs }}>
            {g.separadorMes ? (
              <Text testID={`separador-mes-${g.clave.slice(0, 7)}`} accessibilityRole="header" style={[tipo.subheadline, { color: c.textPrimary, fontWeight: '700', marginTop: espacio.s }]}>{g.separadorMes}</Text>
            ) : null}
            <Text accessibilityRole="header" style={[tipo.footnote, { color: c.textSecondary, fontWeight: '600' }]}>{g.titulo}</Text>
            <View style={{ gap: espacio.s }}>
              {g.filas.map((f) => (
                <FilaVista key={f.id} f={f} conFecha={buscando || !!p.tercero} onPress={() => void abrirDetalle(f.id)} {...lados(f)} />
              ))}
            </View>
          </View>
        ))}
        {carga.fase === 'OK' && carga.siguiente ? (
          <BotonSecundario testID="actividad-mas" titulo={cargandoMas ? 'Cargando…' : 'Cargar más'} onPress={() => void cargarMas()} />
        ) : null}
      </ScrollView>

      {hoja?.h === 'SEL_MES' ? (
        // DAY-MES D2: SEL-MES por fecha del registro. Sin recuentos (la app lee un periodo cada vez y no hay lectura de
        // recuentos por mes): todos los meses hasta el actual se pueden elegir; los futuros, atenuados.
        <SelectorMes testID="actividad-sel-mes" hoyIso={hoyIso} recuentos={null}
          nota={`Por fecha del registro. ${TEXTO_MES_NATURAL}`}
          seleccion={(() => { const sel = seleccionDe(periodo, hoyIso); return sel.tipo === 'MES' ? sel : null; })()}
          onElegir={(anio, mes) => { setPeriodo(periodoDeMes(anio, mes, hoyIso)); setHoja(null); }} onCerrar={() => setHoja(null)} />
      ) : null}

      {hoja?.h === 'FECHAS' ? (
        <HojaFechas testID="actividad-fechas" hoyIso={hoyIso} inicial={periodo.tipo === 'ENTRE_FECHAS' ? periodo : null}
          onAplicar={(desde, hasta) => { setPeriodo({ tipo: 'ENTRE_FECHAS', desde, hasta }); setHoja(null); }} onCerrar={() => setHoja(null)} />
      ) : null}

      {hoja?.h === 'FILTROS' ? (
        <Hoja titulo="Filtros" testID="hoja-filtros" onCerrar={cancelarFiltros}>
          <Text style={[tipo.footnote, { color: c.textSecondary, fontWeight: '600' }]}>Tipo</Text>
          <FilaChips testID="filtro-tipo-fila"
            etiquetas={TIPOS_FILTRO.map((t) => (borrador.tipos.includes(t) ? `✓ ${NOMBRE_FILTRO_TIPO[t]}` : NOMBRE_FILTRO_TIPO[t]))}>
            {(relleno) => TIPOS_FILTRO.map((t) => (
              <Chip key={t} relleno={relleno} testID={`filtro-tipo-${t}`} etiqueta={NOMBRE_FILTRO_TIPO[t]} seleccionado={borrador.tipos.includes(t)}
                onPress={() => setBorrador({ ...borrador, tipos: borrador.tipos.includes(t) ? borrador.tipos.filter((x) => x !== t) : [...borrador.tipos, t] })} />
            ))}
          </FilaChips>
          <CampoFiltro testID="filtro-categoria" etiqueta="Categoría" valor={borrador.categoria ? `${borrador.categoria.nombre} (con subcategorías)` : 'Todas'}
            onPress={() => void abrirCategoria()} />
          <CampoFiltro testID="filtro-cuenta" etiqueta="Cuenta" valor={borrador.cuenta?.nombre ?? 'Todas'} onPress={() => setHoja({ h: 'F_LISTA', campo: 'cuenta' })} />
          {p.tercero ? null : (
            <CampoFiltro testID="filtro-tercero" etiqueta="Tercero" valor={borrador.tercero?.nombre ?? 'Todos'} onPress={() => setHoja({ h: 'F_LISTA', campo: 'tercero' })} />
          )}
          <CampoFiltro testID="filtro-contexto" etiqueta="Contexto" valor={borrador.contexto?.nombre ?? 'Todos'} onPress={() => setHoja({ h: 'F_LISTA', campo: 'contexto' })} />
          <View style={s.filaCabecera}>
            <BotonTexto testID="filtros-limpiar" titulo="Limpiar" onPress={() => setBorrador(p.tercero ? inicialFiltros : SIN_FILTROS)} />
            <View style={{ flex: 1 }}>
              <BotonPrimario testID="filtros-ver" titulo={recuento === null ? 'Ver resultados' : `Ver ${recuento} ${recuento === 1 ? 'resultado' : 'resultados'}`} onPress={aplicarFiltros} />
            </View>
          </View>
        </Hoja>
      ) : null}

      {hoja?.h === 'F_CATEGORIA' ? (
        <SelectorCategorias
          titulo="Categoría"
          modo="AJUSTES"
          carga={arbol}
          esVisible={() => true}
          esSeleccionable={() => true}
          motivo={() => null}
          seleccionadaId={borrador.categoria?.id ?? null}
          opcionRaiz={{ etiqueta: 'Todas', subtitulo: 'Sin filtrar por categoría', seleccionada: !borrador.categoria, testID: 'filtro-categoria-todas',
            onPress: () => { setBorrador({ ...borrador, categoria: null }); setHoja({ h: 'FILTROS' }); } }}
          onElegir={(n) => { setBorrador({ ...borrador, categoria: { id: n.id, nombre: n.nombre } }); setHoja({ h: 'FILTROS' }); }}
          onCerrar={() => setHoja({ h: 'FILTROS' })}
          onReintentar={() => void abrirCategoria()}
          buscar
        />
      ) : null}

      {hoja?.h === 'F_LISTA' ? (
        <HojaLista
          titulo={{ cuenta: 'Cuenta', tercero: 'Tercero', contexto: 'Contexto' }[hoja.campo]}
          todas={hoja.campo === 'cuenta' ? 'Todas' : 'Todos'}
          opciones={opciones?.[hoja.campo] ?? null}
          seleccionada={borrador[hoja.campo]?.id ?? null}
          onElegir={(o) => { setBorrador({ ...borrador, [hoja.campo]: o }); setHoja({ h: 'FILTROS' }); }}
          onCerrar={() => setHoja({ h: 'FILTROS' })}
        />
      ) : null}

      {hoja?.h === 'DETALLE' ? (
        <Hoja titulo={detalle.fase === 'OK' ? tituloTransferencia(detalle.d) ?? tituloFilaDia(detalle.d) : 'Detalle'} testID="hoja-detalle" onCerrar={() => setHoja(null)} etiquetaCerrar="Cerrar">
          <ScrollView style={{ maxHeight: 420 }} testID="detalle-scroll">
            {detalle.fase === 'CARGANDO' ? <View style={[s.barra, { backgroundColor: c.surfaceSecondary }]} /> : null}
            {detalle.fase === 'ERROR' ? (
              <View style={{ gap: espacio.s }}>
                <Text style={[tipo.subheadline, { color: c.textPrimary }]}>No se ha podido cargar el detalle.</Text>
                <BotonSecundario testID="detalle-reintentar" titulo="Reintentar" onPress={() => void abrirDetalle(hoja.id)} />
              </View>
            ) : null}
            {detalle.fase === 'OK' ? <DetalleVista d={detalle.d} onAbrir={(id) => void abrirDetalle(id)} /> : null}
            {detalle.fase === 'OK' && actoresDe(detalle.d) ? (
              <View testID="detalle-partes-renta" style={s.partesRenta}>
                {partesCobroRenta(detalle.d.importe_total ?? null, detalle.d.tu_parte ?? null, actoresDe(detalle.d)).slice(1).map((x, i) => (
                  <View key={i} testID={`detalle-parte-renta-${i}`} style={s.kv}>
                    <Text style={[tipo.subheadline, { color: c.textSecondary }]}>{x.etiqueta}</Text>
                    <Text style={[tipo.subheadline, { color: c.textPrimary, fontWeight: '600' }]}>{formatearEur(x.importe)}</Text>
                  </View>
                ))}
              </View>
            ) : null}
          </ScrollView>
          {detalle.fase === 'OK' && ofreceRegistrarDevolucion(detalle.d) && p.onRegistrarDevolucion ? (
            <BotonSecundario testID="detalle-registrar-devolucion" titulo="Registrar devolución"
              onPress={() => { const id = detalle.d.id; setHoja(null); p.onRegistrarDevolucion!(id); }} />
          ) : null}
          {detalle.fase === 'OK' && reparto && reparto.hecho_id === detalle.d.id && p.onPendienteCon
            ? reparto.partes.filter((x) => x.posicion && x.tercero_id).map((x) => (
                <BotonSecundario key={x.atribucion_id} testID={`detalle-pendiente-${x.tercero_id}`} titulo={`Pendiente con ${x.nombre}`}
                  onPress={() => { setHoja(null); p.onPendienteCon!({ terceroId: x.tercero_id!, nombre: x.nombre }); }} />
              ))
            : null}
          {detalle.fase === 'OK' && reparto && reparto.hecho_id === detalle.d.id && p.onPendienteCon
            ? (reparto.posiciones_vinculadas ?? []).filter((x) => x.estado === 'ACTIVA').map((x) => (
                // C-03 (§66.A.8): derechos que no cuelgan de ninguna parte; se pasa el `entidad_id` del elegido.
                <BotonSecundario key={x.entidad_id} testID={`detalle-vinculada-${x.entidad_id}`} titulo={`Pendiente con ${x.contraparte_nombre}`}
                  onPress={() => { setHoja(null); p.onPendienteCon!({ terceroId: x.contraparte_tercero_id, nombre: x.contraparte_nombre, entidadId: x.entidad_id }); }} />
              ))
            : null}
          {detalle.fase === 'OK' && deudasRenta && deudasRenta.hechoId === detalle.d.id && p.onPendienteCon
            ? deudasRenta.filas.map((x) => (
                <BotonSecundario key={x.entidad_id} testID={`detalle-debes-${x.contraparte_tercero_id}`} titulo={`Le debes a ${x.contraparte_nombre} ${x.saldo === null ? '(sin determinar)' : formatearEur(x.saldo)} ›`}
                  onPress={() => { setHoja(null); p.onPendienteCon!({ entidadId: x.entidad_id, terceroId: x.contraparte_tercero_id, nombre: x.contraparte_nombre }); }} />
              ))
            : null}
          {detalle.fase === 'OK' && reparto && reparto.hecho_id === detalle.d.id && reparto.corregible && p.onCorregirReparto ? (
            <BotonSecundario testID="detalle-corregir-reparto" titulo="Corregir reparto"
              onPress={() => { const id = detalle.d.id; setHoja(null); p.onCorregirReparto!(id); }} />
          ) : null}
          {detalle.fase === 'OK' && ofreceRegistrarAbono(detalle.d) && p.nuevoId ? (
            <BotonSecundario testID="detalle-registrar-abono" titulo="Registrar abono" onPress={() => abrirAbono(detalle.d, detalle.d.id)} />
          ) : null}
          {detalle.fase === 'OK' && p.onCorregirHecho && p.nuevoId ? (
            <>
              <BotonSecundario testID="detalle-mas" titulo={mas.cargando ? 'Cargando…' : 'Más'} onPress={() => void abrirMas(detalle.d)} />
              {mas.error ? <Text testID="detalle-mas-error" style={[tipo.caption, { color: c.criticalText }]}>No se han podido cargar las acciones. Vuelve a intentarlo.</Text> : null}
            </>
          ) : (
            <Text style={[tipo.caption, { color: c.textSecondary }]}>{TEXTO_EDICION}</Text>
          )}
        </Hoja>
      ) : null}

      {hoja?.h === 'MAS' ? (
        <HojaMasHecho acciones={hoja.e.acciones} onCerrar={() => void abrirDetalle(hoja.id)}
          onCorregir={() => { const { id, titulo } = hoja; setHoja(null); p.onCorregirHecho?.(id, titulo); }}
          onAnular={() => { setAnular({ declarado: false, motivo: '', otro: false, enviando: false, error: null }); setHoja({ ...hoja, h: 'ANULAR' }); }}
          onCorregirCategoria={() => { setCat(SIN_CAT); setHoja({ ...hoja, h: 'CATEGORIA' }); }} />
      ) : null}
      {hoja?.h === 'CATEGORIA' ? (
        <HojaCorregirCategoria titulo={hoja.titulo} actual={hoja.e.categoria?.nombre ?? null} nueva={cat.nueva?.nombre ?? null}
          onElegir={() => void elegirCategoria(hoja)} motivo={cat.motivo} motivoOtro={cat.otro}
          onMotivo={(t, otro) => setCat({ ...cat, motivo: t, otro })} listo={categoriaLista(hoja.e, cat.nueva?.id ?? null, cat.motivo)}
          enviando={cat.enviando} error={cat.error} onGuardar={() => void guardarCategoria(hoja)} onCerrar={() => void abrirDetalle(hoja.id)} />
      ) : null}
      {hoja?.h === 'CATEGORIA_ELEGIR' ? (
        <SelectorCategorias
          titulo="Elegir categoría"
          modo="REGISTRO"
          carga={arbol}
          naturaleza={hoja.e.categoria?.naturaleza ?? 'GASTO'}
          esVisible={(n) => (arbol.fase === 'OK' ? visibleEnRegistro(arbol.arbol, n, hoja.e.categoria?.naturaleza ?? 'GASTO') : false)}
          esSeleccionable={(n) => elegible(n, hoja.e.categoria?.naturaleza ?? 'GASTO')}
          motivo={(n) => motivoNoSeleccionable(n, hoja.e.categoria?.naturaleza ?? 'GASTO')}
          seleccionadaId={cat.nueva?.id ?? hoja.e.categoria?.categoria_id ?? null}
          onElegir={(n) => { setCat({ ...cat, nueva: { id: n.id, nombre: n.nombre }, error: null }); setHoja({ ...hoja, h: 'CATEGORIA' }); }}
          onCerrar={() => setHoja({ ...hoja, h: 'CATEGORIA' })}
          onReintentar={() => void elegirCategoria(hoja)}
          buscar
          testID="selector-categoria-v3"
        />
      ) : null}
      {hoja?.h === 'CATEGORIA_OK' ? (
        <Hoja titulo={hoja.titulo} testID="hoja-categoria-ok" onCerrar={() => setHoja(null)} etiquetaCerrar="Cerrar">
          <Text testID="categoria-ok-texto" style={[tipo.body, { color: c.textPrimary }]}>{TEXTO_CATEGORIA_CORREGIDA}</Text>
          <BotonSecundario testID="categoria-ok-ver" titulo="Ver registro" onPress={() => void abrirDetalle(hoja.id)} />
        </Hoja>
      ) : null}
      {hoja?.h === 'ANULAR' ? (
        <HojaAnularDuplicado titulo={hoja.titulo} declarado={anular.declarado} onDeclarar={(v) => setAnular({ ...anular, declarado: v })}
          motivo={anular.motivo} motivoOtro={anular.otro} onMotivo={(t, otro) => setAnular({ ...anular, motivo: t, otro })}
          enviando={anular.enviando} error={anular.error} onConfirmar={() => void confirmarAnular(hoja)} onCerrar={() => void abrirDetalle(hoja.id)} />
      ) : null}
      {hoja?.h === 'ANULADO' ? (
        <Hoja titulo={hoja.titulo} testID="hoja-anulado" onCerrar={() => setHoja(null)} etiquetaCerrar="Cerrar">
          <Text testID="anulado-texto" style={[tipo.body, { color: c.textPrimary }]}>{TEXTO_ANULADO}</Text>
        </Hoja>
      ) : null}

      {rapida.avisos}
      {hoja?.h === 'ABONO' && p.nuevoId ? (
        <AbonoHoja cliente={p.cliente} nuevoId={p.nuevoId} ahora={p.ahora} devolucion={hoja.dev} onCerrar={(r) => cerrarAbono(r, hoja.volverA)} />
      ) : null}
    </View>
  );
}

/** Umbral y tope del swipe «Cobrado»: los comunes de la acción rápida (P-DEV-04, O-1). */
export { TOPE_SWIPE, UMBRAL_SWIPE } from '../components/AccionRapida';
/** Etiqueta del lado derecho de una devolución con el abono pendiente (lámina SWIPE-01 S7). */
export const TEXTO_FRANJA_COBRADO = 'Recibido';

function FilaVista(p: { f: FilaActividad; conFecha: boolean; onPress: () => void; principal?: LadoSwipe; alternativa?: LadoSwipe }) {
  const { tipo } = useEscala();
  const { c } = useTema();
  const f = p.f;
  const titulo = tituloTransferencia(f) ?? tituloFilaDia(f);
  const secundaria = textoCoincidencia(f) ?? secundariaFila(f);
  const marca = marcaReparto(f);
  const a11y = accesibilidadLados(p.principal, p.alternativa);
  const fila = (
    <Pressable
      testID={`fila-${f.id}`}
      accessibilityRole="button"
      accessibilityLabel={[titulo, secundaria, importeFila(f), marca].filter(Boolean).join('. ')}
      accessibilityActions={a11y.accessibilityActions}
      onAccessibilityAction={(e) => void a11y.ejecutar(e.nativeEvent.actionName)}
      onPress={p.onPress}
      style={({ pressed }) => [s.fila, { opacity: pressed ? 0.7 : 1 }]}
    >
      <IconoFila f={f} testID={`actividad-icono-${f.id}`} />
      <View style={{ flex: 1, gap: 2 }}>
        <Text style={[tipo.body, { color: c.textPrimary }]} numberOfLines={1}>{titulo}</Text>
        {secundaria ? <Text style={[tipo.caption, { color: c.textSecondary }]} numberOfLines={1}>{secundaria}</Text> : null}
        {lineasReforma(f).map((l, i) => (
          <Text key={i} testID={`fila-${f.id}-reforma-${i}`} style={[tipo.caption, { color: c.textSecondary }]} numberOfLines={1}>{l}</Text>
        ))}
      </View>
      <View style={{ alignItems: 'flex-end', gap: 2 }}>
        <Text style={[tipo.body, { color: c.textPrimary, fontVariant: ['tabular-nums'] }]}>{importeFila(f)}</Text>
        {marca ? <Text style={[tipo.caption, { color: c.textSecondary }]}>{marca}</Text> : null}
        {p.conFecha ? <Text style={[tipo.caption, { color: c.textSecondary }]}>{diaMesIso(f.fecha_hecho)}</Text> : null}
      </View>
    </Pressable>
  );
  return (
    <FilaDeslizable id={f.id} principal={p.principal} alternativa={p.alternativa}>
      {fila}
    </FilaDeslizable>
  );
}

function IconoFila({ f, testID }: { f: FilaActividad; testID: string }) {
  const { c } = useTema();
  if (f.tipo === 'TRANSFERENCIA') {
    return (
      <View testID={testID} style={[s.icono, { backgroundColor: c.surfaceSecondary }]}>
        <Ionicons name="swap-horizontal" size={18} color={c.textSecondary} />
      </View>
    );
  }
  const patrimonial = iconoPatrimonial(f.tipo);
  if (patrimonial) {
    return (
      <View testID={testID} style={[s.icono, { backgroundColor: c.surfaceSecondary }]} accessibilityElementsHidden importantForAccessibility="no">
        <Ionicons testID={`${testID}-propiedad`} name={patrimonial as 'home-outline'} size={18} color={c.textSecondary} />
      </View>
    );
  }
  return <IconoCategoriaVista testID={testID} iconKey={f.varias ? null : f.categoria?.icon_key ?? null} />;
}

function DetalleVista({ d, onAbrir }: { d: DetalleActividad; onAbrir: (id: string) => void }) {
  const { tipo } = useEscala();
  const { c } = useTema();
  const kv: [string, string][] = [];
  const nombreTipo = d.devolucion_de ? 'Devolución' : nombreTipoFila(d);
  if (d.devolucion_de) {
    // A4: lo devuelto, el abono, la categoría y tu parte (sin signo: no es un ingreso).
    kv.push(['Devuelto', formatearEur(d.importe_total ?? '0')]);
    const cobro = d.cuentas.find((x) => x.rol === 'COBRO');
    kv.push(['Abono', d.abono === 'COBRADO' ? `Recibido en ${cobro?.nombre ?? 'la cuenta'}` : 'Pendiente']);
    kv.push(['Categoría', d.categoria ? `${d.categoria.ruta}${d.categoria.enabled ? '' : ' (desactivada)'}` : 'Sin categoría']);
    kv.push(['Tu parte', d.estado_reparto === 'COMPLETA' && d.tu_parte !== null ? formatearEur(d.tu_parte.replace('-', '')) : 'Sin indicar']);
  } else if (d.tipo === 'TRANSFERENCIA') {
    kv.push(['Importe', formatearEur(d.importe_total ?? '0')]);
    kv.push(['Desde', d.cuentas.find((x) => x.rol === 'ORIGEN')?.nombre ?? '—']);
    kv.push(['A', d.cuentas.find((x) => x.rol === 'DESTINO')?.nombre ?? '—']);
  } else {
    kv.push(['Total del hecho', `${d.tipo === 'INGRESO' ? '+' : ''}${formatearEur(d.importe_total ?? '0')}`]);
    kv.push(['Tu parte', textoTuParte(d)]);
    kv.push([d.cuentas[0]?.rol === 'PRESTAMO_RECIBIDO' ? 'Recibido en' : d.tipo === 'INGRESO' || (d.tipo !== 'GASTO' && d.cuentas[0]?.rol === 'COBRO') ? 'Cobrado en' : 'Pagado con', d.cuentas[0]?.nombre ?? '—']);
    kv.push(['Categoría', d.varias ? 'Varias' : d.categoria ? `${d.categoria.ruta}${d.categoria.enabled ? '' : ' (desactivada)'}` : 'Sin categoría']);
    if (d.tercero) kv.push([d.tipo === 'INGRESO' ? 'De' : 'Tercero', `${d.tercero.nombre}${d.tercero.enabled ? '' : ' (desactivado)'}`]);
    if (d.contexto) kv.push(['Contexto', `${d.contexto.nombre}${d.contexto.enabled ? '' : ' (desactivado)'}`]);
    for (const m of d.magnitudes) kv.push([m.nombre, textoValorMagnitud(m.valor, m.unidad)]);
    kv.push(['Presupuesto', d.presupuestable ? 'Sí' : 'No']);
  }
  kv.push(['Nota', (conceptoPresentado(d.nota, d.cuentas[0]?.rol ?? null) ?? '').trim() || '—']); // D-C7-09
  const origen = d.devolucion_de;
  const devs = d.devoluciones;
  return (
    <View testID="detalle-contenido" style={{ gap: espacio.s }}>
      <View style={{ flexDirection: 'row', alignItems: 'center', gap: espacio.s }}>
        <IconoFila f={d} testID="detalle-icono" />
        <Text testID="detalle-subtitulo" style={[tipo.footnote, { color: c.textSecondary }]}>{`${nombreTipo} · ${diaMesAnioIso(d.fecha_hecho)}`}</Text>
      </View>
      {d.aviso_vivienda_sin_propiedad ? (
        <View testID="detalle-aviso-vivienda" style={[s.avisoVivienda, { backgroundColor: c.partialSurface }]}>
          <Text style={[tipo.subheadline, { color: c.textPrimary, fontWeight: '600' }]}>{TEXTO_AVISO_VIVIENDA}</Text>
          <Text style={[tipo.footnote, { color: c.textSecondary }]}>{TEXTO_AVISO_VIVIENDA_DETALLE}</Text>
        </View>
      ) : null}
      {kv.map(([k, v]) => (
        <View key={k} testID={`kv-${k}`} style={s.kv}>
          <Text style={[tipo.subheadline, { color: c.textSecondary }]}>{k}</Text>
          <Text style={[tipo.subheadline, { color: c.textPrimary, flexShrink: 1, textAlign: 'right' }]}>{v}</Text>
        </View>
      ))}
      {d.tipo === 'TRANSFERENCIA' ? <Text style={[tipo.footnote, { color: c.textSecondary }]}>{TEXTO_ENTRE_CUENTAS_DETALLE}</Text> : null}
      {origen ? (
        <Pressable testID="detalle-devolucion-de" accessibilityRole="link" accessibilityLabel={`Devolución de ${textoDevolucionDe(origen)}`}
          onPress={() => onAbrir(origen.hecho_id)} style={s.kv}>
          <Text style={[tipo.subheadline, { color: c.textSecondary }]}>Devolución de</Text>
          <Text style={[tipo.subheadline, { color: c.accentText }]}>{`${nombreCorto(origen)} · ${diaMesIso(origen.fecha_hecho)} ›`}</Text>
        </Pressable>
      ) : null}
      {devs ? (
        <View testID="detalle-devoluciones" style={{ gap: espacio.xs }}>
          {devs.items.map((x) => (
            <Pressable key={x.hecho_id} testID={`detalle-devolucion-${x.hecho_id}`} accessibilityRole="link" onPress={() => onAbrir(x.hecho_id)} style={s.kv}>
              <Text style={[tipo.subheadline, { color: c.textSecondary }]}>Devolución</Text>
              <Text style={[tipo.subheadline, { color: c.accentText }]}>
                {`${formatearEur(x.importe)} · ${diaMesIso(x.fecha_hecho)}${x.abono === 'PENDIENTE' ? ' · abono pendiente' : ''} ›`}
              </Text>
            </Pressable>
          ))}
          <View testID="detalle-neto" style={s.kv}>
            <Text style={[tipo.subheadline, { color: c.textSecondary }]}>Neto tras devoluciones</Text>
            <Text style={[tipo.subheadline, { color: c.textPrimary, fontWeight: '600' }]}>{formatearEur(devs.neto)}</Text>
          </View>
          <Text style={[tipo.caption, { color: c.textSecondary }]}>{`Queda por devolver ${formatearEur(devs.queda)}. El neto ${TEXTO_NETO.toLowerCase()}`}</Text>
        </View>
      ) : null}
    </View>
  );
}

function Opcion(p: { testID: string; titulo: string; detalle?: string; radio?: boolean; seleccionada?: boolean; chevron?: boolean; onPress: () => void }) {
  const { tipo } = useEscala();
  const { c } = useTema();
  return (
    <Pressable testID={p.testID} accessibilityRole="radio" accessibilityState={{ checked: !!p.seleccionada }} onPress={p.onPress}
      style={[s.opcion, { borderBottomColor: c.separator }]}>
      <Ionicons name={p.seleccionada ? 'radio-button-on' : 'radio-button-off'} size={20} color={p.seleccionada ? c.accentText : c.textSecondary} />
      <Text style={[tipo.body, { color: c.textPrimary, flex: 1 }]}>{p.titulo}</Text>
      {p.detalle ? <Text style={[tipo.footnote, { color: c.textSecondary }]}>{p.detalle}</Text> : null}
      {p.chevron ? <Ionicons name="chevron-forward" size={18} color={c.textSecondary} /> : null}
    </Pressable>
  );
}

function CampoFiltro(p: { testID: string; etiqueta: string; valor: string; onPress: () => void }) {
  const { tipo } = useEscala();
  const { c } = useTema();
  return (
    <Pressable testID={p.testID} accessibilityRole="button" accessibilityLabel={`${p.etiqueta}: ${p.valor}`} onPress={p.onPress}
      style={[s.opcion, { borderBottomColor: c.separator }]}>
      <Text style={[tipo.body, { color: c.textPrimary, flex: 1 }]}>{p.etiqueta}</Text>
      <Text style={[tipo.subheadline, { color: c.textSecondary }]}>{p.valor}</Text>
      <Ionicons name="chevron-forward" size={18} color={c.textSecondary} />
    </Pressable>
  );
}

function HojaLista(p: { titulo: string; todas: string; opciones: Opcion[] | null; seleccionada: string | null; onElegir: (o: Opcion | null) => void; onCerrar: () => void }) {
  const { tipo } = useEscala();
  const { c } = useTema();
  const [f, setF] = useState('');
  const lista = p.opciones ? filtrar(p.opciones, f) : [];
  return (
    <Hoja titulo={p.titulo} testID="hoja-lista-filtro" onCerrar={p.onCerrar}>
      <TextInput testID="lista-filtro" accessibilityLabel="Filtrar por nombre" value={f} onChangeText={setF} placeholder="Filtrar por nombre"
        placeholderTextColor={c.textSecondary} style={[tipo.body, s.campo, { color: c.textPrimary, backgroundColor: c.surfaceSecondary }]} />
      <ScrollView style={{ maxHeight: 320 }} keyboardShouldPersistTaps="handled">
        <Opcion testID="lista-todas" titulo={p.todas} radio seleccionada={p.seleccionada === null} onPress={() => p.onElegir(null)} />
        {p.opciones === null ? <Text style={[tipo.footnote, { color: c.textSecondary }]}>Cargando…</Text> : null}
        {lista.map((o) => (
          <Opcion key={o.id} testID={`lista-${o.id}`} titulo={o.nombre} detalle={o.detalle} radio seleccionada={p.seleccionada === o.id}
            onPress={() => p.onElegir({ id: o.id, nombre: o.nombre })} />
        ))}
      </ScrollView>
    </Hoja>
  );
}

/** F06-04a M3 · L-ACT: actores del cobro de una renta (ausente en el resto de hechos y con el flag apagado). */
const actoresDe = (d: DetalleActividad) => (d.actores && d.actores.length > 0 ? d.actores : undefined);

const TIPOS_FILTRO: TipoActividad[] = ['GASTO', 'INGRESO', 'TRANSFERENCIA'];

const s = StyleSheet.create({
  avisoVivienda: { borderRadius: radio.m, padding: espacio.m, gap: espacio.xs },
  filaCabecera: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', gap: espacio.s, minHeight: TACTIL_MIN },
  pestanas: { flexDirection: 'row', gap: espacio.l },
  pestana: { paddingVertical: espacio.xs, borderBottomWidth: 2, borderBottomColor: 'transparent' },
  boton: { minHeight: TACTIL_MIN, justifyContent: 'center' },
  campo: { flex: 1, minHeight: TACTIL_MIN, borderRadius: radio.m, paddingHorizontal: espacio.m },
  lineaFiltros: { flexDirection: 'row', alignItems: 'center', gap: espacio.s },
  alcance: { borderRadius: radio.s, paddingHorizontal: espacio.m, paddingVertical: espacio.xs },
  barra: { height: 56, borderRadius: radio.m },
  tarjetaError: { borderRadius: radio.m, padding: espacio.l, gap: espacio.s },
  vacio: { alignItems: 'center', gap: espacio.s, paddingVertical: espacio.xxl },
  tarjeta: { borderRadius: radio.m, overflow: 'hidden' },
  fila: { flexDirection: 'row', alignItems: 'center', gap: espacio.m, paddingHorizontal: espacio.m, paddingVertical: espacio.s, minHeight: TACTIL_MIN + 12 },
  icono: { width: 32, height: 32, borderRadius: radio.s, alignItems: 'center', justifyContent: 'center' },
  opcion: { flexDirection: 'row', alignItems: 'center', gap: espacio.m, minHeight: TACTIL_MIN + 4, borderBottomWidth: StyleSheet.hairlineWidth },
  kv: { flexDirection: 'row', justifyContent: 'space-between', gap: espacio.m },
  // 08a (1): mismo espacio que entre las lineas del detalle (gap espacio.s de DetalleVista), tambien tras «Nota».
  partesRenta: { gap: espacio.s, marginTop: espacio.s },
});

