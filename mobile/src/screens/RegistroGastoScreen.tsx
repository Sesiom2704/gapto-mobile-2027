// ============================================================
// GAPTO MOBILE 2027
// Fichero: RegistroGastoScreen.tsx
// Ruta: mobile/src/screens/RegistroGastoScreen.tsx
// Descripción: FORM-VS01 — implementación funcional PROVISIONAL sobre Design System F09 (no es mockup aprobado). Tarea inmersiva CREATE: cabecera de tarea, sin barra inferior (F09 BLOQUE A). Pantalla corta: importe, concepto, ¿cuenta para presupuesto? (Sí/No sin preselección), «Solo mío» explícito, cuenta de pago, fecha visible. Cada valor muestra su origen: decisión, inferido visible o pendiente (mandato §8).
// v0.2.0 (F05-D003 REG-01): fecha común gasto/pago editable (Hoy · Ayer · Otra, ≤ hoy) con propuesta recargada por fecha; financiación visible y sellada: «Financiado por ti · cuenta 100 % tuya» (aceptación implícita, con vía «No es así») o «Financiación no determinada»; un rechazo por propuesta obsoleta recarga la propuesta.
// v0.3.0 (F05 — VS-01 · Alineación visual, A2 — aplicación prospectiva de REG-SPEC-01 SPEC-08, no corrección retrospectiva de VS-01): «Registrar gasto» permanece desactivado mientras falte una decisión bloqueante de REG-01 (importe válido, concepto, presupuestable, cuenta de pago —incluido «Cargando…»— o fecha válida ≤ hoy) y la pantalla indica, de forma visible y accesible, qué falta sin necesidad de pulsar. Los errores de formato de importe y fecha se muestran al escribir. La atribución sin respuesta no bloquea. Payload, API y validación del servidor sin cambios.
// v0.4.0 (F05-01 S6-WIRE+UI (este mandato); F09 §12.97.1–12.97.3, lámina REG-CAT v1.0 R01–R10): campo «Categoría» inmediatamente después de «Concepto» con tres estados visibles (Pendiente «Elige categoría» · Categoría con icono, nombre y ruta · «Sin categoría»), sin preselección; mientras esté Pendiente «Registrar gasto» sigue desactivado y `faltan` lo nombra (misma `validar` del sellado). El árbol se carga al abrir el formulario y el selector jerárquico filtra con `visibleEnRegistro`; un error de carga nunca selecciona «Sin categoría» (AJ-09). Sección «Datos de <categoría>» con las magnitudes habilitadas: obligatorias sin valor por defecto y con unidad, opcionales «(opcional)», teclado decimal, coma o punto. Al cambiar de categoría se conservan las magnitudes comunes y se confirma antes de descartar valores informados (también al elegir «Sin categoría»). `presupuestable_default` NO rellena «¿Cuenta para el presupuesto?». Rechazo definitivo de categoría o magnitudes tras confirmar: la intención sellada no se reenvía; se conservan las demás decisiones, se recarga el árbol, la categoría queda marcada como no válida con texto y se pide otra; la nueva intención tendrá UUID nuevo.
// v0.5.0 (F05-02 B2; F05-D026 §41.3/§41.4, E1/E2/E3; F05-D027 §42.7; lámina SET-PREF / REG-PREF v0.1 R01–R07): propuesta de preferencias por campo. Tras cargar las cuentas, y en cada cambio de categoría o de fecha, se pide GET /v1/preferencias/propuesta (categoría o «Sin categoría»; con categoría pendiente, el contexto «Sin categoría») y se aplica SOLO a los campos no tocados, con su origen visible («Propuesta: tu preferencia para <categoría>.» / «… general.» / «Propuesta: es tu única cuenta disponible.»); un campo tocado muestra «Elegida por ti.» y no se recalcula (D-PREF-03). Se ELIMINA el fallback de cuenta única del cliente (AJ-B1-09): la única fuente de la propuesta de cuenta es el resolver, y nunca se preselecciona una cuenta fuera de la lista (AJ-B1-11). `presupuestable` se preselecciona solo con propuesta (E1). El sellado no cambia: el reintento no vuelve a pedir la propuesta y no hay sondeo. Pantalla de éxito: «Guardar como preferencia» (GuardarPreferencia) solo con categoría y si hay algo que recordar (D-PREF-05/06).
// v0.6.0 (F05-03/F05-04 J2 §2.2–§2.4; F05 §46.3 A1–A9, §45.3; láminas REG-DYN G01–G03/I01/T02/N01 y REG-PLT R01–R06): el formulario sirve a Gasto e Ingreso cobrado (`tipo`). Cabecera «Cancelar · Nuevo gasto | Nuevo ingreso · Tipo»: el cambio de tipo solo antes del primer envío, conserva importe y fecha y quita con aviso lo que no encaja (T02); «Entre cuentas» lo resuelve la raíz. Tercero opcional («Tercero» / «De») con alta mínima y duplicados; «Más detalles» con contexto (alta «Crear y usar») y, en ingresos, nota. Selector de categorías por tipo (A12). «No lo sé» en magnitudes obligatorias (A9). Plantilla: chip «Plantilla: <nombre> ×» con «Quitar», origen por campo («De tu plantilla …»), campos tocados nunca se pisan y avisos de lo que no aplica. Ingresos: cuentas elegibles para cobrar («Cobrado en»), sin financiación. Con tercero, plantilla o en ingresos la propuesta es la del registro por tipo (GET /v1/registro/propuesta); el gasto sin ellos conserva la de F05-02. FECHA_FUTURA con su mensaje. Éxito: «Guardar como preferencia» para el tercero O la categoría y «Guardar como plantilla…».
// v0.7.0 (F05-03/F05-04 J3 §2.7; F05 §46.3 A8; CORTE DE CONCEPTO, atómico con el servidor): desaparece el campo obligatorio «Concepto»; la «Nota (opcional)» va en «Más detalles» (contexto, nota) en gasto e ingreso. Vacía o solo espacios no viaja; nunca bloquea ni figura en «faltan». La pantalla de éxito muestra el título CALCULADO (nota > «Tercero · Categoría» > categoría > tercero > «Gasto · importe»), nunca persistido ni vacío.
// v0.8.0 (F05-05 K3 §2.1/§2.2/§2.4; F05 §49.4 A1/A2/A2 bis/A5, §49.5 R1/R2; D-SRCH-01/05/11; lámina SRCH-ACT-AFI A1, A5, A7): las sugerencias de categoría (GET /v1/senales/categorias por tipo, fecha del formulario y tercero) se muestran en la sección «Sugeridas» del selector (que ahora tiene búsqueda) y como hasta 3 chips de ACCIÓN bajo «Categoría» mientras está pendiente. El selector se construye una vez y los chips invocan su MISMO callback de selección (`props.onElegir`): elegir un chip, una sugerida o el nodo en el árbol produce la misma intención (R1); sin tocar, el estado sigue PENDIENTE y nada habilita «Registrar» (C01). Con categoría elegida por el usuario, «Elegida por ti.». Éxito: tarjeta «¿Recordar <categoría> para <tercero>?» (escritura independiente; un fallo no afecta al hecho).
// v0.9.0 (F05-06 M4 §3; lámina CAP B2/B3; D-CAP-06/08): al final de «Pagado con» / «Cobrado en», «¿Falta una cuenta? N sin configurar ›» (solo si N > 0) abre la lista de Cuentas encima del formulario, que conserva lo escrito; al volver se recargan las cuentas y el número. CUENTA_SIN_CAPACIDAD al guardar: se muestra el mensaje del servidor y «El resto del formulario se conserva.»; se recargan las cuentas (la que perdió la capacidad ya no sale) y la cuenta queda sin elegir y pendiente de decisión del usuario: ninguna propuesta la vuelve a rellenar.
// v0.10.0 (F05-06 M3 §B1; lámina REP v0.2 A1, B1; D-REP-01/03): en un gasto, «¿De quién es este gasto?» ofrece «Repartir» junto a «Solo mío» y «Pagado con» ofrece «Otra persona» tras las cuentas. Ambos abren el gasto compartido encima del formulario, que conserva lo común (importe, fecha, comercio, categoría y magnitudes, presupuesto y nota) y al que se vuelve con «Cambiar». Antes se valida lo común con la MISMA `validar` del sellado (sin la cuenta); el contexto todavía no viaja en un gasto compartido y se pide quitarlo, sin perderlo en silencio.
// v0.11.0 (F05-D051 paso 9.1 · G1 v2): prop opcional `traza` (instrumentación por paso; App.tsx solo la pasa en `__DEV__`): hitos de montaje, cargas (árbol, cuentas, sugeridas, propuesta), importe y magnitud (primer y último cambio, sin valor), tercero, selector y elección de categoría con su vía, magnitudes visibles, «No lo sé», presupuesto, cuenta, tipo, desplazamientos, `faltan:<claves>` y «Registrar». Sin la prop no se llama a nada ni se registra ningún manejador; ningún import nuevo, sin cambios de comportamiento ni de UX.
// v0.12.0 (F05-D052 paso 3 · A′, D-F0507L-07; lámina F05-07 v0.3 A′1/A′2): SOLO en los campos de magnitud. Al elegir una categoría con magnitudes obligatorias, el foco y el teclado se abren en la primera obligatoria sin valor ni «No lo sé» (justo debajo de la categoría, mismo orden en que se pide). El teclado lleva «Hecho» (iOS: barra sobre el teclado decimal, VoiceOver «Hecho, siguiente campo»; Android y web: tecla de envío) que pasa a la siguiente obligatoria y, tras la última, cierra el teclado y sube hasta «¿Cuenta para el presupuesto?». Cambio de categoría: se conservan las comunes y las demás ni se ven ni se envían (sin cambios en `conservarMagnitudes` ni en el sellado). Cerrar el teclado tocando fuera conserva el valor (campo controlado; ningún manejador de blur lo toca). Presupuesto y cuenta siguen sin marcar (D-F0507L-02). Traza G1: `magnitud_foco` y `magnitud_hecho` (sin valores).
// v0.13.0 (F05-D052 paso 2 · C-03, F05 §66 y §66.A; lámina F05-07 v0.3 C1–C3; D-F0507L-04/05): «¿De quién es este gasto?» ofrece «Mío, pero me lo reembolsan» (solo en gastos y antes del primer envío), que abre «Me lo reembolsan» (ReembolsoHoja) ENCIMA del formulario, que conserva lo escrito; «Hecho» vuelve con quién y cuánto y el resumen «Te debe <quién> · <importe>» (tocar lo reabre; «Quitar» lo retira; «Solo mío» también). Con reembolso no se ofrecen «Repartir» ni «Otra persona». El envío va a POST /v1/intenciones/gasto-reembolsable (mismo ciclo y mismas reglas que el gasto pagado; `validar` lo comprueba también). Éxito C3: el gasto que cuenta en tu Resultado y lo que te deben, por separado. Rechazos de C-03 explicados en lenguaje llano. Cambiar a Ingreso quita el reembolso con aviso.
// v0.14.0 (F05-D053 §67.2 · O3, opción 1; sin cambio de servidor): si la propuesta (GET /v1/preferencias/propuesta o /v1/registro/propuesta) de la categoría elegida responde CATEGORIA_NO_ELEGIBLE, la categoría se marca no válida en el acto («Esta categoría ya no está disponible. Elige otra categoría.»), se recarga el árbol y se conservan la cuenta y el presupuesto mostrados: no se aplica SIN_PROPUESTA. Mientras no se elija otra, «Registrar» sigue desactivado (la misma `validar`). Una respuesta de una categoría que ya no es la elegida no toca nada. El servidor conserva sus validaciones y sus 409.
// v0.14.1 (F06-M1 Tokens, V1 con anillo (F06-D003; dictamen PT-01..PT-12 del 2026-11-05)): el texto y los iconos con significado usan los tokens de rol (`accentText`, `criticalText`, `positiveText`, `warningText`); los rellenos semánticos siguen solo como relleno, borde o fondo.
// v0.15.0 (F06 T1 UX-1 · M-07, DM-06: la fecha usa el componente único `CampoFecha` (chips, campo dd/mm/aaaa con máscara y calendario en JS); se conservan el estado, las reglas de cada campo, los testID y los textos de validación; regla ≤ hoy) y M-09: bajo el tercero, el resumen compacto «Pendiente con X» (lectura OP-20) que abre «Pendiente con X» encima del formulario (`onPendienteCon`); ✓ de éxito con el token `textPrimary` (contraste máximo en claro y oscuro; `positiveText` está acotado por PT-04).
// Versión: 0.15.0
// v0.16.0 (F06 T2-F06 CAT-VIV N1 (L-04, lámina SET-CAT/REG-CAT v1.0) R01–R05; OBL-VIV-01): con una categoría de GASTO «Asociada a vivienda» (la marca de ESA categoría) aparece el bloque obligatorio «Propiedad» (BloquePropiedad) y desaparece «¿De quién es este gasto?»: el reparto lo da la propiedad (titularidad en la fecha o «No lo sé»), con «¿Qué tipo de gasto es?» (Gasto corriente · Reparación; nunca Mejora) y «¿Quién pagó?» de PAG; no se ofrecen «Repartir», «Otra persona» ni «Me lo reembolsan» (si estaban, se quitan con aviso); «Pagado con» solo lista cuentas solo tuyas y no se pide si pagó todo un cotitular. Sin propiedad el registro se para con «Falta: la propiedad.». El envío lleva el bloque `propiedad` de VS-01. El éxito (R05) muestra la propiedad, el reparto, lo que cuenta en el mes y que no suma al coste de la vivienda. Sin marca, el formulario no cambia. Clientes de propiedades y de B3 por prop opcional (por defecto, los de `configApi`).
// Versión: 0.16.0
// Versión: 0.17.0 (F06 T3 · cadena de noche 21->22-11, T-D MANT N3 cliente; D-C7-07): los campos de importe ponen los puntos de miles al teclear (`formatearImporteAlTeclear`).
// Versión: 0.18.0 (F06-04a M3 noche 07→08 (mandato f65023a8…, contrato v0.4.1 a82d4fd7…, decisión 07l)): A11/A11b. Con las rentas disponibles (sonda §9.7 y recursos asociados), un INGRESO cuya categoría es la raíz de alquileres o una subcategoría suya a cualquier profundidad (por código ALQUILER, nunca por nombre) no se registra: «Registrar ingreso» atenuado con «Falta: el contrato», el aviso de la lámina y solo navegación («Crear el contrato» y, por cada contrato con la tarea «Completa la renta», «Completar la renta · ‹contrato›» → A1). Sin escrituras nuevas. Con el flag apagado o sin recursos asociados, el registro no cambia.
// Versión: 0.18.0 (F06 T6 · S2 FORM-AGIL en Registrar gasto e ingreso; F09 0.55 §12.107.1 y lámina REG-AGIL v0.8 «Gasto», «Vivienda» e «Ingreso»): exprés con Importe, Tercero y Categoría (y Propiedad con vivienda); «Se registrará así» con líneas tocables (presupuesto, de quién, cuenta y fecha); lo obligatorio sin valor (presupuesto, cuenta) se abre en el exprés y no se cierra al elegirlo; «Más opciones» con «‹ Exprés», resumen tocable y bloques numerados con «Continuar»; «Registrar» siempre visible con «Falta: …» (A7). Vivienda: «Revisar» antes de registrar (dictamen 1 Q5/A6; RevisarVivienda) con la versión mostrada; si cambian fecha, titularidad, reparto, cuenta o aportaciones se invalida y se recalcula. Mismos bloques, testID, validación y envío: el payload no cambia (t6_s2_wire_registro). Presupuesto sin valor por defecto (S4), «Recordar» de uno (S5) y «¿Qué tipo de gasto es?» (S6) sin cambios.
// Versión: 0.19.0 (F06 0912D · integ-tren-b, mandato 190381b7…): integra la 0.18.0 de M3 (A11/A11b) y la 0.18.0 de T6 S2 (FORM-AGIL). «Registrar» conserva el bloqueo A11 (deshabilitado y «Falta: el contrato», más la guarda de onRegistrar) y pulsa por `pulsarRegistrar` («Revisar» de vivienda, A6). Sin otro cambio.
// Versión: 0.19.0 (F06 T6 · 8b, W1′ de ADENDA_06): el panel «¿Descartar este gasto?» («Seguir aquí» / «Salir») se extrae a `PanelDescartar` (componente común) SIN cambios de aspecto, texto, testIDs ni comportamiento.
// Versión: 0.20.0 (F06 0912D · integ-tren-b, mandato 190381b7…): integra el historial de M3 y el de t6-apariencia; sin otro cambio que la unión.
// Versión: 0.19.1 (ADENDA_13 C; AJ-SET-APA-04): `tipo`/`importe`/`escalarTexto` se leen con useEscala() (escala del proveedor, no global); migración mecánica, sin cambio de tamaños.
// Versión: 0.21.0 (F06 0912D · integ-tren-b, mandato 190381b7…): integra con t6-apariencia-escala (useEscala, AJ-SET-APA-04); el código nuevo de M3 lee `tipo`/`importe` de useEscala igual que el resto; sin otro cambio.
// Versión: 0.19.0-T6 [numeración de la rama t6-ux-agil; integrada en la 0.22.0] (F06 T6 · S4 N1, presupuesto «Sí» por defecto; dictamen 1 Q1/A2, DF-04/06/12, F09 0.55 §12.107.3; enmienda REG-01, FORM-VS01, E1 y D-F0507L-02): tras la propuesta de hoy, si el presupuesto sigue sin valor y no lo ha elegido el usuario, `completarPresupuesto` pide `GET /v1/registro/presupuesto-propuesto` y lo aplica como INFERIDO con su origen visible («Propuesta: lo indica la categoría …» o «Por defecto · puedes cambiarlo.»), editable. El wire y el sellado no cambian (presupuestable explícito en el payload).
// Versión: 0.22.0 (F06 0912D · integ-tren-b, mandato 190381b7…): integra t6-ux-agil (S4–S7-A y fila 76) con la pila ya integrada (S1–S3, apariencia, escala, N3 D3–D5) y M3; historiales unidos, sin otro cambio que la unión.
// Versión: 0.23.0 (F06 1221 BOTON-A · decisiones 17bn y 17bo): los selectores de opciones de formulario usan el botón de opción A (`OpcionesBotonA`/`OpcionBotonA`); etiquetas «parcial» solo con color donde aplica.
// ============================================================

import { Ionicons } from '@expo/vector-icons';
import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { InputAccessoryView, Keyboard, KeyboardAvoidingView, Platform, Pressable, ScrollView, StyleSheet, Text, TextInput, View, type ScrollViewInstance, type TextInputInstance } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import type { ClienteApi, CuentaPago } from '../api/cliente';
import { configApi } from '../api/config';
import { ClientePatrimonioB3, crearClientePatrimonioB3, PropuestaGasto } from '../api/patrimonio_b3';
import { ClientePropiedades, crearClientePropiedades } from '../api/propiedades';
import { BloquePropiedad } from '../components/BloquePropiedad';
import { BotonPrimario, BotonTexto, Chip, ChipAccion, EstadoDato, Velo } from '../components/Basicos';
import { OpcionBotonA, OpcionesBotonA } from '../components/OpcionesBotonA';
import { PanelDescartar, textoDescartar } from '../components/PanelDescartar';
import { FormularioContexto, SelectorContexto } from '../components/Contextos';
import { BloqueNumerado, LineaResumen, ResumenExpres, RotuloSeRegistrara } from '../components/FormAgil';
import { AvisoFaltaCuenta, PanelCuentas, useSinConfigurar } from '../components/FaltaCuenta';
import { GuardarPlantilla } from '../components/GuardarPlantilla';
import { GuardarPreferencia } from '../components/GuardarPreferencia';
import { HojaTipos } from '../components/HojaTipos';
import { RecordarAfinidad } from '../components/RecordarAfinidad';
import { ReembolsoHoja } from '../components/Reembolso';
import { huellaRevision, RevisarVivienda, TEXTO_REVISION_CAMBIADA } from '../components/RevisarVivienda';
import { SelectorTercero } from '../components/SelectorTercero';
import { CampoFecha } from '../components/CampoFecha';
import { PendienteCompacto } from '../components/PendienteCompacto';
import { BotonSecundario, CargaArbol, IconoCategoriaVista, SelectorCategorias } from '../components/SelectorCategorias';
import {
  CategoriaNodo,
  MagnitudCategoria,
  construirArbol,
  elegible,
  elegibleParaGasto,
  magnitudesPedibles,
  motivoNoSeleccionable,
  rutaTexto,
  visibleEnRegistro,
} from '../domain/categoria';
import { ayer, ddmmaaaaAIso, fechaCortaIso, isoADdmmaaaa, isoLocal } from '../domain/fechas';
import { formatearEur, formatearImporteAlTeclear, parsearImporte } from '../domain/importe';
import { Borrador, borradorInicial, Errores, esDesconocida, esFechaIso, PayloadGastoPagado, SeleccionCategoria, validar } from '../domain/intencion';
import {
  importeReembolso,
  MOTIVO_RECHAZO_REEMBOLSO,
  TEXTO_ATRIBUCION_REEMBOLSO,
  TEXTO_CUENTA_RESULTADO,
  TEXTO_OPCION_REEMBOLSO,
  TEXTO_OPCION_REEMBOLSO_SUB,
  TEXTO_TE_DEBE,
  totalDe,
} from '../domain/reembolso';
import { BaseCompartido, baseDesdeBorrador, TEXTO_OTRA_PERSONA } from '../domain/reparto';
import { conservarMagnitudes, descartadas, primeraMagnitudPendiente, siguienteMagnitud } from '../domain/magnitud';
import type { IndicePreferencias, PropuestaVista } from '../domain/preferencias';
import {
  aplicarPropuesta,
  categoriaRechazadaEnPropuesta,
  datosRecordables,
  datosRecordablesTipo,
  faltanPreferencias,
  faltanPreferenciasTipo,
  indexar,
  propuestaAplicable,
  propuestaAplicableTipo,
  SIN_PROPUESTA,
  TEXTO_CATEGORIA_NO_DISPONIBLE,
  TEXTO_ELEGIDA,
  textoOrigen,
  valoresPropuestos,
} from '../domain/preferencias';
import {
  aplicarCamposPlantilla,
  avisoCambioDeTipo,
  avisosPlantilla,
  borradorTrasCambioDeTipo,
  cambioDeTipo,
  categoriaDePlantilla,
  notaCanonica,
  quitarPlantilla,
  TipoRegistro,
  tituloExito,
  tituloRegistro,
  TITULO_TAREA,
} from '../domain/registro';
import { TEXTO_FORMULARIO_SE_CONSERVA } from '../domain/capacidades';
import type { SugeridaCategoria } from '../domain/senales';
import { textoChips, vistaSugeridas } from '../domain/senales';
import {
  bloqueWire,
  conDeudas,
  conPropuesta,
  exigePropiedad,
  faltasPropiedad,
  miParte,
  MOTIVO_RECHAZO_PROPIEDAD,
  NOMBRE_CLASE_REGISTRO,
  pagaYo,
  SeleccionPropiedad,
  TEXTO_NO_SUMA_COSTE,
  TEXTO_RETIRADO_VIVIENDA,
  TEXTO_SOLO_TUS_CUENTAS,
  textoRepartoExito,
} from '../domain/propiedad_registro';
import { useEnvioGasto } from '../state/useEnvioGasto';
import { rentasAsociadas, useRentasDisponiblesOpcional } from '../state/rentasApp';
import { bloqueoAlquilerSinContrato as alquilerSinContrato_, textoA11b, TEXTO_A11, TEXTO_A11_FALTA } from '../domain/rentas';
import { useEscala, useTema } from '../theme/tema';
import { espacio, radio, TACTIL_MIN } from '../theme/tokens';

type Cuentas = { fase: 'CARGANDO' } | { fase: 'OK'; lista: CuentaPago[] } | { fase: 'ERROR' };

/** Mensaje del rechazo FECHA_FUTURA (F05-D032 C6: el «hoy» es el del owner en el servidor). */
export const TEXTO_FECHA_FUTURA = 'La fecha es posterior a hoy. Elige hoy o una fecha anterior.';
/** «No lo sé» (lámina G02): «Se registrará sin litros. Podrás añadirlos después.» */
export const textoNoLoSe = (nombre: string) => `Se registrará sin ${nombre.toLowerCase()}. Podrás añadirlo después.`;

/** Rechazos definitivos del servidor que invalidan la categoría elegida (F05 §28.2; F09 §12.97.1). */
export const RECHAZOS_CATEGORIA = new Set([
  'CATEGORIA_NO_ELEGIBLE',
  'CATEGORIA_MAGNITUD_NO_DISPONIBLE',
  'MAGNITUD_NO_ADMITIDA',
  'MAGNITUD_OBLIGATORIA_AUSENTE',
  'MAGNITUD_VALOR_NO_VALIDO',
]);

/** O3 (F05-D053 §67.2): marca interna de la categoría invalidada por el rechazo de su propuesta (no es un código del servidor). */
const CODIGO_CATEGORIA_NO_DISPONIBLE = 'PROPUESTA_CATEGORIA_NO_ELEGIBLE';

/** Cambio de categoría pendiente de confirmar porque descartaría valores informados (C07). */
type CambioPendiente = { destino: SeleccionCategoria; perdidas: MagnitudCategoria[]; etiqueta: string };

/** A′ (D-F0507L-07): la tecla del teclado de magnitudes y su anuncio en VoiceOver. */
export const TEXTO_HECHO = 'Hecho';
export const ETIQUETA_HECHO = 'Hecho, siguiente campo';
/** Barra «Hecho» sobre el teclado decimal de iOS (que no tiene tecla de envío). */
const ID_BARRA_HECHO = 'magnitud-barra-hecho';

export const TEXTO_CONTEXTO_COMPARTIDO = 'Un gasto repartido o pagado por otra persona todavía no guarda el contexto. Quítalo en «Más detalles» para continuar.';

export function RegistroGastoScreen(p: {
  cliente: ClienteApi;
  nuevoId: () => string;
  ahora: () => Date;
  onCerrar: (registrado: boolean) => void;
  /** F05-04: tipo con el que se abre (GASTO por defecto: VS-01). */
  tipo?: 'GASTO' | 'INGRESO';
  /** F05-04: plantilla con la que se abre (acceso de Inicio). */
  plantilla?: { id: string; nombre: string } | null;
  /** F05-04: importe y fecha que se conservan al venir de otro tipo, y su aviso T02. */
  inicial?: { importeTexto: string; fechaHecho: string; aviso: string | null } | null;
  /** F05-04: cambio a «Entre cuentas» (otra pantalla) antes del primer envío. */
  onCambiarTipo?: (hacia: TipoRegistro, conservar: { importeTexto: string; fechaHecho: string; aviso: string }) => void;
  /** F05-06 M3: «Repartir» u «Otra persona» abren el gasto compartido con lo común ya validado. */
  onGastoCompartido?: (base: BaseCompartido, inicial: { repartir: boolean; otraPersona: boolean }) => void;
  /** UX-1 M-09: abre «Pendiente con X» ENCIMA del formulario (que sigue montado y se conserva al volver). */
  onPendienteCon?: (t: { terceroId: string; nombre: string }) => void;
  /** F05-D051 9.1 (G1 v2): hitos del ensayo G1; solo en `__DEV__` (en producción, undefined). Nunca valores. */
  traza?: (evento: string, extra?: { via?: string; n?: number }) => void;
  /** F06-04a M3 · A11/A11b (solo con las rentas disponibles): «Crear el contrato» y «Completar la renta» (A1); solo navegan. */
  onCrearContrato?: () => void;
  onCompletarRenta?: (contratoId: string) => void;
  /** CAT-VIV: clientes de propiedades y de B3 para el bloque «Propiedad» (por defecto, los de `configApi`). */
  propiedades?: ClientePropiedades;
  patrimonio?: ClientePatrimonioB3;
}) {
  const { tipo, importe } = useEscala();
  const { c } = useTema();
  const propiedadesApi = useMemo(() => p.propiedades ?? crearClientePropiedades(configApi), [p.propiedades]);
  const patrimonioApi = useMemo(() => p.patrimonio ?? crearClientePatrimonioB3(configApi), [p.patrimonio]);
  /** CAT-VIV: propiedad elegida, reparto, clase y «¿Quién pagó?» (solo con categoría marcada). */
  const [selProp, setSelProp] = useState<SeleccionPropiedad | null>(null);
  const [errorProp, setErrorProp] = useState<string | null>(null);
  const inset = useSafeAreaInsets();
  const hoy = useMemo(() => p.ahora(), [p.ahora]);
  const hoyIso = isoLocal(hoy);
  const ayerIso = isoLocal(ayer(hoy));
  const [b, setB] = useState<Borrador>(() => borradorInicial(hoyIso));
  const [tipoReg, setTipoReg] = useState<'GASTO' | 'INGRESO'>(p.tipo ?? 'GASTO');
  const tipoRef = useRef(tipoReg);
  tipoRef.current = tipoReg;
  const bRef = useRef(b);
  bRef.current = b;
  const [hojaTipos, setHojaTipos] = useState(false);
  /** C-03: «Me lo reembolsan» abierto encima del formulario. */
  const [hojaReembolso, setHojaReembolso] = useState(false);
  const [avisos, setAvisos] = useState<string[]>(p.inicial?.aviso ? [p.inicial.aviso] : []);
  const [selectorTercero, setSelectorTercero] = useState(false);
  /** B2: lista de Cuentas abierta encima del formulario. */
  const [panelCuentas, setPanelCuentas] = useState(false);
  const sinConfigurar = useSinConfigurar(p.cliente);
  const [selectorContexto, setSelectorContexto] = useState<'LISTA' | 'NUEVO' | null>(null);
  const [masDetalles, setMasDetalles] = useState(false);
  const [guardarPlantilla, setGuardarPlantilla] = useState(false);
  /** Primer envío hecho: desde entonces el tipo no se puede cambiar. */
  const [enviado, setEnviado] = useState(false);
  /** Plantilla cuyos campos aún no se han aplicado (se aplican con la primera propuesta). */
  const plantillaPendiente = useRef<{ id: string; nombre: string } | null>(p.plantilla ?? null);  const [errores, setErrores] = useState<Errores>({});
  const [cuentas, setCuentas] = useState<Cuentas>({ fase: 'CARGANDO' });
  const [confirmarSalida, setConfirmarSalida] = useState(false);
  const [otraFecha, setOtraFecha] = useState<string | null>(null); // texto dd/mm/aaaa en edición
  const { estado, enviar, reintentar, volverAEditar } = useEnvioGasto(p.cliente, p.nuevoId, tipoReg);
  const peticion = useRef(0);
  const [arbol, setArbol] = useState<CargaArbol>({ fase: 'CARGANDO' });
  const [selectorAbierto, setSelectorAbierto] = useState(false);
  const [cambioPendiente, setCambioPendiente] = useState<CambioPendiente | null>(null);
  /** Categoría que el servidor rechazó tras confirmar (se pide otra). */
  const [categoriaInvalida, setCategoriaInvalida] = useState<{ nombre: string; codigo: string } | null>(null);
  // F05-05 A1/A2 bis: sugeridas de categoría (lectura; nunca preseleccionan ni cambian orígenes, R1/C01).
  const [sugeridas, setSugeridas] = useState<SugeridaCategoria[]>([]);
  const peticionSugeridas = useRef(0);
  // A′ (D-F0507L-07): campos de magnitud, foco pendiente tras elegir categoría y posición de «¿Cuenta para el presupuesto?».
  const camposMagnitud = useRef<Map<string, TextInputInstance>>(new Map());
  const magnitudEnFoco = useRef<string | null>(null);
  const [focoMagnitud, setFocoMagnitud] = useState<string | null>(null);
  const formRef = useRef<ScrollViewInstance | null>(null);
  const yPresupuesto = useRef<number | null>(null);
  // F06 T6 · S2 (FORM-AGIL): exprés o «Más opciones»; bloque al que ir; revisión de vivienda (A6).
  const [pantalla, setPantalla] = useState<'EXPRES' | 'MAS'>('EXPRES');
  const [revision, setRevision] = useState<{ huella: string; aviso: string | null } | null>(null);
  const [fijadosExpres, setFijadosExpres] = useState<{ presupuesto: boolean; cuenta: boolean }>({ presupuesto: false, cuenta: false });
  const yBloques = useRef<Partial<Record<BloqueMas, number>>>({});
  const bloqueDestino = useRef<BloqueMas | null>(null);

  useEffect(() => {
    if (p.inicial) setB((x) => ({ ...x, importeTexto: p.inicial!.importeTexto, fechaHecho: p.inicial!.fechaHecho, fechaOrigen: p.inicial!.fechaHecho === hoyIso ? 'INFERIDO' : 'USUARIO' }));
  }, []);
  useEffect(() => {
    p.traza?.('form_montado', { via: tipoReg });
  }, []);

  // Árbol de categorías: se carga al abrir el formulario. Reintentar nunca crea intención.
  // F05-04: árbol vigente y su carga en curso, legibles desde la propuesta (la plantilla espera al árbol).
  const arbolActual = useRef<CargaArbol>({ fase: 'CARGANDO' });
  const arbolCarga = useRef<Promise<void> | null>(null);
  const cargarArbol = useCallback(async () => {
    setArbol({ fase: 'CARGANDO' });
    let fin: () => void = () => undefined;
    arbolCarga.current = new Promise<void>((resolver) => (fin = resolver));
    const r = await p.cliente.arbolCategorias();
    p.traza?.(r.tipo === 'OK' ? 'arbol_ok' : 'arbol_error');
    arbolActual.current = r.tipo === 'OK' ? { fase: 'OK', arbol: construirArbol(r.datos.categorias) } : { fase: 'ERROR' };
    fin();
    if (r.tipo !== 'OK') return setArbol({ fase: 'ERROR' });
    setArbol({ fase: 'OK', arbol: construirArbol(r.datos.categorias) });
  }, [p.cliente]);
  useEffect(() => {
    void cargarArbol();
  }, [cargarArbol]);

  // F05-02: preferencias conocidas (para explicar el origen), última propuesta vista
  // (para «Guardar como preferencia») y contexto vigente de la propuesta.
  const prefs = useRef<IndicePreferencias | null>(null);
  const vista = useRef<PropuestaVista | null>(null);
  const peticionPropuesta = useRef(0);
  const categoriaActual = useRef<string | null>(null);
  categoriaActual.current = b.categoria.estado === 'CATEGORIA' ? b.categoria.id : null;
  // Tras sellar (enviando, indeterminado o confirmado) ninguna propuesta toca el borrador.
  const editable = useRef(true);
  editable.current = estado.fase === 'EDITANDO' || estado.fase === 'RECHAZADO';

  // Propuesta por campo del resolver: tras cargar las cuentas y en cada cambio de categoría
  // o de fecha. Nunca por sondeo ni en un reintento (la intención sellada no se recalcula).
  const pedirPropuesta = async (fecha: string, categoriaId: string | null, lista: CuentaPago[]) => {
    const n = ++peticionPropuesta.current;
    const caducada = () => n !== peticionPropuesta.current || !editable.current;
    const actual = bRef.current;
    const plantilla = plantillaPendiente.current ?? actual.plantilla ?? null;
    if (tipoRef.current !== 'GASTO' || plantilla || actual.terceroId) {
      // F05-04: propuesta del registro por tipo (plantilla → preferencias → default).
      const r2 = await p.cliente.propuestaRegistro({
        tipo: tipoRef.current,
        fecha,
        plantillaId: plantilla?.id ?? null,
        ...(categoriaId ? { categoriaId } : { sinCategoria: true }),
        ...(actual.terceroId ? { terceroId: actual.terceroId } : { sinTercero: true }),
      });
      if (caducada()) return;
      if (r2.tipo !== 'OK') {
        vista.current = null;
        if (r2.tipo === 'RECHAZADO' && categoriaNoValida(categoriaId, r2.codigo)) return;
        return setB((x) => aplicarPropuesta(x, SIN_PROPUESTA, lista));
      }
      vista.current = {
        fecha,
        categoriaId,
        terceroId: actual.terceroId ?? null,
        plantillaId: plantilla?.id ?? null,
        valores: { cuenta: r2.datos.campos.cuenta?.valor ?? null, presupuestable: r2.datos.campos.presupuestable?.valor ?? null },
      };
      if (faltanPreferenciasTipo(r2.datos, prefs.current)) {
        const l = await p.cliente.listarPreferencias();
        if (caducada()) return;
        if (l.tipo === 'OK') prefs.current = indexar(l.datos.preferencias);
      }
      const ap2 = propuestaAplicableTipo(r2.datos, prefs.current, lista);
      const pendiente = plantillaPendiente.current;
      if (pendiente) {
        // La plantilla necesita el árbol (categoría) y los nombres de terceros y contextos.
        await Promise.all([arbolCarga.current, maestrosCarga.current]);
        if (caducada()) return;
      }
      plantillaPendiente.current = null;
      let nuevos: string[] = [];
      setB((x) => {
        let y = x;
        if (pendiente) {
          const r3 = aplicarCamposPlantilla(x, pendiente, r2.datos.campos, {
            arbol: arbolActual.current.fase === 'OK' ? arbolActual.current.arbol : null,
            tipo: tipoRef.current,
            tercero: (id) => (terceros.current.get(id) ?? null),
            contexto: (id) => (contextos.current.get(id) ?? null),
          });
          y = r3.b;
          nuevos = r3.avisos;
        }
        return aplicarPropuesta(y, ap2, lista);
      });
      if (pendiente) setAvisos((a) => [...a, ...nuevos, ...avisosPlantilla(r2.datos.avisos)]);
      p.traza?.('propuesta_aplicada', { via: 'registro' });
      return void completarPresupuesto(n, { tipo: tipoRef.current, fecha, plantillaId: plantilla?.id ?? null,
        ...(categoriaId ? { categoriaId } : { sinCategoria: true }), ...(actual.terceroId ? { terceroId: actual.terceroId } : { sinTercero: true }) });
    }
    const r = await p.cliente.propuestaPreferencias(fecha, categoriaId);
    if (caducada()) return;
    let ap = SIN_PROPUESTA;
    if (r.tipo === 'OK') {
      vista.current = { fecha, categoriaId, valores: valoresPropuestos(r.datos) };
      if (faltanPreferencias(r.datos, prefs.current)) {
        const l = await p.cliente.listarPreferencias();
        if (caducada()) return;
        if (l.tipo === 'OK') prefs.current = indexar(l.datos.preferencias);
      }
      ap = propuestaAplicable(r.datos, prefs.current, lista);
    } else {
      vista.current = null; // sin propuesta: nada que aplicar
      // O3: la categoría elegida dejó de ser elegible; no es SIN_PROPUESTA (se conservan cuenta y presupuesto).
      if (r.tipo === 'RECHAZADO' && categoriaNoValida(categoriaId, r.codigo)) return;
    }
    setB((x) => aplicarPropuesta(x, ap, lista));
    p.traza?.('propuesta_aplicada', { via: 'preferencias' });
    void completarPresupuesto(n, { tipo: 'GASTO', fecha, ...(categoriaId ? { categoriaId } : { sinCategoria: true }), sinTercero: true });
  };

  /**
   * F06 T6 · S4 (N1; dictamen 1 Q1/A2; DF-04/06/12): si tras la propuesta de hoy el presupuesto sigue sin valor y el usuario
   * no lo ha elegido, se pide el presupuesto propuesto (preferencia > categoría, incluido No > «Sí» por defecto) y se aplica
   * como INFERIDO con su origen visible y editable. Nunca pisa un valor del usuario ni una propuesta ya aplicada; no cuenta
   * como modificación; tras sellar no toca nada (la intención sellada no se recalcula).
   */
  const completarPresupuesto = async (n: number, q: Parameters<NonNullable<ClienteApi['presupuestoPropuesto']>>[0]) => {
    if (!p.cliente.presupuestoPropuesto) return;
    const r = await p.cliente.presupuestoPropuesto(q);
    if (n !== peticionPropuesta.current || !editable.current || r.tipo !== 'OK') return;
    if (r.datos.origen !== 'CATEGORIA' && r.datos.origen !== 'POR_DEFECTO') return; // preferencia o plantilla: ya aplicadas arriba
    const origen = r.datos.origen;
    setB((x) => (x.presupuestableOrigen === 'USUARIO' || x.presupuestable !== null ? x
      : { ...x, presupuestable: r.datos.valor, presupuestableOrigen: 'INFERIDO', presupuestablePropuesta: origen }));
    p.traza?.('presupuesto_propuesto', { via: origen });
  };

  /**
   * O3 (F05-D053 §67.2, opción 1): la propuesta de `categoriaId` se rechazó con `codigo`. Si es CATEGORIA_NO_ELEGIBLE
   * de la categoría que sigue elegida, se marca no válida en el acto (con su motivo), se recarga el árbol y no se toca
   * nada más. false si no aplica (otra categoría, sin categoría u otro código).
   */
  const categoriaNoValida = (categoriaId: string | null, codigo: string): boolean => {
    // `categoriaActual` se fija al elegir (antes del render): vale aunque la respuesta llegue antes de pintar.
    if (codigo !== 'CATEGORIA_NO_ELEGIBLE' || categoriaId === null || categoriaActual.current !== categoriaId) return false;
    const nodo = arbolActual.current.fase === 'OK' ? arbolActual.current.arbol.porId.get(categoriaId) : undefined;
    setCategoriaInvalida({ nombre: nodo?.nombre ?? '', codigo: CODIGO_CATEGORIA_NO_DISPONIBLE });
    setB((x) => categoriaRechazadaEnPropuesta(x, categoriaId, codigo) ?? x);
    void cargarArbol();
    return true;
  };

  // Cuentas y propuesta de financiación SIEMPRE para la fecha elegida (§16.4):
  // la propuesta se evalúa en la fecha del pago.
  const cargarCuentas = async (fecha: string, trasSinCapacidad = false) => {
    const n = ++peticion.current;
    ++peticionPropuesta.current; // una propuesta en vuelo de otra fecha ya no se aplica
    setCuentas({ fase: 'CARGANDO' });
    setB((x) => ({ ...x, propuesta: null }));
    const r =
      tipoRef.current === 'INGRESO'
        ? await cuentasDeIngreso(fecha) // «Cobrado en»: elegibles para cobrar (servidor)
        : await p.cliente.cuentasPago(fecha);
    if (n !== peticion.current) return; // respuesta de una fecha anterior: se ignora
    p.traza?.(r.tipo === 'OK' ? 'cuentas_ok' : 'cuentas_error', r.tipo === 'OK' ? { n: r.datos.cuentas.length } : undefined);
    if (r.tipo !== 'OK') return setCuentas({ fase: 'ERROR' });
    const lista = r.datos.cuentas;
    setCuentas({ fase: 'OK', lista });
    setB((x) => {
      // B3 (D-CAP-08): la cuenta perdió la capacidad; el usuario elige otra (ninguna propuesta la rellena).
      if (trasSinCapacidad) return { ...x, cuentaId: null, cuentaOrigen: 'USUARIO', cuentaPropuesta: null, propuesta: null, propuestaRechazada: false };
      const sel = lista.find((c2) => c2.cuenta_id === x.cuentaId);
      // La cuenta elegida por el usuario se conserva si sigue en la lista (lo explícito gana).
      if (sel && x.cuentaOrigen === 'USUARIO') return { ...x, propuesta: sel.propuesta_financiacion };
      // Sin fallback del cliente (AJ-B1-09): la propuesta de cuenta solo la da el resolver.
      return { ...x, cuentaId: null, cuentaOrigen: 'PENDIENTE', cuentaPropuesta: null, propuesta: null, propuestaRechazada: false };
    });
    void pedirPropuesta(fecha, categoriaActual.current, lista);
  };
  useEffect(() => {
    if (esFechaIso(b.fechaHecho) && b.fechaHecho <= hoyIso) void cargarCuentas(b.fechaHecho);
  }, [b.fechaHecho]);

  // F05-05: sugeridas para el tipo, la fecha del formulario (fecha funcional, R7) y el tercero.
  const cargarSugeridas = async () => {
    const n = ++peticionSugeridas.current;
    const actual = bRef.current;
    if (!esFechaIso(actual.fechaHecho) || actual.fechaHecho > hoyIso) return setSugeridas([]);
    const r = await p.cliente.senalesCategorias({ tipo: tipoRef.current, fecha: actual.fechaHecho, terceroId: actual.terceroId ?? null });
    if (n !== peticionSugeridas.current) return;
    p.traza?.(r.tipo === 'OK' ? 'sugeridas_ok' : 'sugeridas_error', r.tipo === 'OK' ? { n: vistaSugeridas(r.datos, actual.terceroNombre ?? null).length } : undefined);
    setSugeridas(r.tipo === 'OK' ? vistaSugeridas(r.datos, actual.terceroNombre ?? null) : []);
  };
  useEffect(() => {
    void cargarSugeridas();
  }, [b.fechaHecho, b.terceroId, tipoReg]);

  // F05-04: nombres de terceros y contextos (para los valores que pone la plantilla).
  const terceros = useRef<Map<string, string>>(new Map());
  const contextos = useRef<Map<string, string>>(new Map());
  const maestrosCarga = useRef<Promise<void> | null>(null);
  if (p.plantilla && maestrosCarga.current === null) {
    maestrosCarga.current = (async () => {
      const [t, x] = await Promise.all([p.cliente.listarTerceros(), p.cliente.listarContextos()]);
      if (t.tipo === 'OK') terceros.current = new Map(t.datos.terceros.filter((y) => y.enabled).map((y) => [y.id, y.nombre]));
      if (x.tipo === 'OK') contextos.current = new Map(x.datos.contextos.filter((y) => y.enabled).map((y) => [y.id, y.nombre]));
    })();
  }

  /** Cuentas para cobrar en el formato de la lista del formulario (sin financiación: no aplica al ingreso). */
  const cuentasDeIngreso = async (fecha: string) => {
    const r = await p.cliente.cuentasElegibles('INGRESO', fecha);
    if (r.tipo !== 'OK') return r;
    return { tipo: 'OK' as const, datos: { cuentas: r.datos.cuentas.map((x): CuentaPago => ({ ...x, propuesta_financiacion: 'NO_DETERMINADA' })) } };
  };

  // F05-04: tercero o tipo cambiados → se vuelve a resolver la propuesta (sin pisar lo tocado).
  const reResolver = () => {
    if (!bloqueado && cuentas.fase === 'OK') void pedirPropuesta(bRef.current.fechaHecho, categoriaActual.current, cuentas.lista);
  };

  // Propuesta obsoleta: la cuenta cambió; se recarga para mostrar la realidad actual.
  useEffect(() => {
    if (estado.fase === 'RECHAZADO' && estado.codigo === 'PROPUESTA_FINANCIACION_OBSOLETA') void cargarCuentas(b.fechaHecho);
    if (estado.fase === 'RECHAZADO' && estado.codigo === 'CUENTA_SIN_CAPACIDAD') {
      void cargarCuentas(b.fechaHecho, true);
      sinConfigurar.recargar();
    }
    // Categoría o magnitudes rechazadas tras confirmar: la intención sellada ya se liberó
    // (useEnvioGasto); se conservan las demás decisiones, se recarga el árbol y se pide otra.
    if (estado.fase === 'RECHAZADO' && RECHAZOS_CATEGORIA.has(estado.codigo) && b.categoria.estado === 'CATEGORIA') {
      setCategoriaInvalida({ nombre: b.categoria.nombre, codigo: estado.codigo });
      setB((x) => ({ ...x, categoria: { estado: 'PENDIENTE' } }));
      void cargarArbol();
    }
  }, [estado]);

  const bloqueado = estado.fase === 'ENVIANDO' || estado.fase === 'INDETERMINADO' || estado.fase === 'CONFIRMADO';
  const esIngreso = tipoReg === 'INGRESO';
  // Defaults inferidos (fecha, propuestas de cuenta y de presupuesto) no cuentan como modificación (F09 BLOQUE A; E2).
  const modificado =
    b.importeTexto.trim() !== '' || b.concepto.trim() !== '' || b.presupuestableOrigen === 'USUARIO' || b.soloMio || b.cuentaOrigen === 'USUARIO' || b.fechaOrigen === 'USUARIO' || b.propuestaRechazada ||
    b.categoria.estado !== 'PENDIENTE' || Object.values(b.magnitudesTexto).some((v) => v.trim() !== '') ||
    b.terceroOrigen === 'USUARIO' || b.contextoOrigen === 'USUARIO' || !!b.reembolso;
  const cuentaSel = cuentas.fase === 'OK' ? cuentas.lista.find((x) => x.cuenta_id === b.cuentaId) : undefined;
  const nombreCategoria = b.categoria.estado === 'CATEGORIA' ? b.categoria.nombre : null;
  // CAT-VIV: la categoría elegida exige propiedad (solo en gastos; la marca de ESA categoría).
  const nodoElegido = b.categoria.estado === 'CATEGORIA' && arbol.fase === 'OK' ? arbol.arbol.porId.get(b.categoria.id) : undefined;
  const conVivienda = exigePropiedad(tipoReg, nodoElegido);
  /** Con una vivienda solo cuentas solo tuyas (Q-PAG-03); sin marca, la lista de siempre. */
  const cuentasVisibles = cuentas.fase === 'OK' ? (conVivienda ? cuentas.lista.filter((x) => x.propuesta_financiacion === 'SELF_100') : cuentas.lista) : [];
  const cuentaPropia = conVivienda && cuentaSel?.propuesta_financiacion === 'SELF_100' ? b.cuentaId : null;
  /** «<cotitular>, todo»: no sale dinero de tus cuentas; VS-01 lleva igualmente una cuenta de referencia que no se mueve. */
  const sinCuentaPropia = conVivienda && !!selProp && !pagaYo(selProp);
  const cuentaReferencia = b.cuentaId ?? (cuentas.fase === 'OK' && cuentas.lista.length > 0 ? cuentas.lista[0].cuenta_id : null);
  const bValidar: Borrador = sinCuentaPropia ? { ...b, cuentaId: cuentaReferencia, propuesta: b.propuesta ?? 'NO_DETERMINADA', reembolso: null } : conVivienda ? { ...b, reembolso: null } : b;

  // SPEC-08: decisiones bloqueantes de REG-01 que faltan, calculadas en cada render
  // con la MISMA validación que protege el sellado (sin duplicar reglas).
  const pendientes = validar(bValidar, hoyIso, tipoReg);
  const faltasProp = conVivienda ? faltasPropiedad(selProp, b.importeTexto, cuentaPropia).filter((x) => !(pendientes.cuenta && x === 'la cuenta')) : [];
  const listo = Object.keys(pendientes).length === 0 && faltasProp.length === 0;
  const faltan = conFaltasPropiedad(textoFaltan(pendientes, b, tipoReg), faltasProp);
  // F06-04a M3 · A11/A11b: con las rentas disponibles, un ingreso de la rama de alquileres (por CÓDIGO, a cualquier
  // profundidad) no se registra sin contrato: «Registrar» atenuado y solo navegación. Con el flag apagado, nada cambia.
  const recA11 = rentasAsociadas(p.cliente);
  const rentasA11 = useRentasDisponiblesOpcional(recA11?.rentas) && recA11 !== null;
  const raizA11 = alquilerSinContrato_(rentasA11, tipoReg, arbol.fase === 'OK' ? arbol.arbol.porId : null, nodoElegido?.id ?? null);
  const alquilerSinContrato = raizA11 !== null;
  const [completables, setCompletables] = useState<{ contrato_id: string; contrato_nombre: string }[]>([]);
  useEffect(() => {
    if (!alquilerSinContrato || !recA11) return setCompletables([]);
    let vivo = true;
    void recA11.rentas.tareas().then((r) => {
      if (vivo) setCompletables(r.tipo === 'OK' ? r.datos.tareas.filter((t) => t.tipo === 'COMPLETA_RENTA').map((t) => ({ contrato_id: t.contrato_id, contrato_nombre: t.contrato_nombre })) : []);
    }).catch(() => undefined);
    return () => {
      vivo = false;
    };
  }, [alquilerSinContrato]); // eslint-disable-line react-hooks/exhaustive-deps
  // G1 v2: claves de lo que falta (nunca valores) cada vez que cambia el conjunto; y magnitudes visibles.
  const clavesFaltan = Object.keys(pendientes).join(',');
  useEffect(() => {
    p.traza?.(`faltan:${clavesFaltan}`);
  }, [clavesFaltan]);
  const nMagnitudes = b.categoria.estado === 'CATEGORIA' ? b.categoria.magnitudes.length : 0;
  useEffect(() => {
    if (nMagnitudes > 0) p.traza?.('magnitudes_visibles', { n: nMagnitudes });
  }, [nMagnitudes]);
  // Errores de formato visibles al escribir (no requieren pulsar un botón desactivado).
  const vivos: Errores = {};
  if (b.importeTexto.trim() !== '' && pendientes.importe) vivos.importe = pendientes.importe;
  if (pendientes.fecha && (otraFecha === null || otraFecha.length >= 10)) vivos.fecha = pendientes.fecha;
  // C-03: lo que te deben deja de valer si cambia el total o el comercio (se ve al momento).
  if (pendientes.reembolso) vivos.reembolso = pendientes.reembolso;
  // Magnitudes: el formato inválido se ve al escribir; la obligatoria vacía solo en `faltan`.
  const magnitudesVivas: Record<string, string> = {};
  for (const [id, msg] of Object.entries(pendientes.magnitudes ?? {})) if ((b.magnitudesTexto[id] ?? '').trim() !== '') magnitudesVivas[id] = msg;
  const visibles: Errores = { ...errores, ...vivos, magnitudes: { ...(errores.magnitudes ?? {}), ...magnitudesVivas } };

  // F06 T6 · S2, FORM-AGIL punto 1: lo obligatorio sin valor se abre en el exprés. Si se elige ahí, el bloque se queda
  // abierto (no desaparece bajo el dedo); si el valor llega de una propuesta, se ve como línea tocable.
  const faltaPresupuesto = b.presupuestable === null || !!visibles.presupuestable;
  const faltaCuenta = cuentas.fase !== 'OK' || !b.cuentaId || !!visibles.cuenta;
  const abierto = (k: 'presupuesto' | 'cuenta') => (k === 'presupuesto' ? faltaPresupuesto : faltaCuenta) || fijadosExpres[k];
  useEffect(() => {
    if (pantalla === 'EXPRES' && b.presupuestableOrigen === 'USUARIO') setFijadosExpres((x) => (x.presupuesto ? x : { ...x, presupuesto: true }));
  }, [b.presupuestable, b.presupuestableOrigen]); // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => {
    if (pantalla === 'EXPRES' && b.cuentaOrigen === 'USUARIO') setFijadosExpres((x) => (x.cuenta ? x : { ...x, cuenta: true }));
  }, [b.cuentaId, b.cuentaOrigen]); // eslint-disable-line react-hooks/exhaustive-deps
  // Un rechazo o un resultado indeterminado se ven en el formulario: la revisión se cierra.
  useEffect(() => {
    if (estado.fase === 'RECHAZADO' || estado.fase === 'INDETERMINADO') setRevision(null);
  }, [estado]);

  const cambiar = (parche: Partial<Borrador>) => {
    if (bloqueado) return;
    if (estado.fase === 'RECHAZADO') volverAEditar();
    setB((x) => ({ ...x, ...parche }));
    setErrores((e) => {
      const n = { ...e };
      for (const k of Object.keys(parche)) {
        if (k === 'importeTexto') delete n.importe;
        if (k === 'cuentaId') delete n.cuenta;
        if (k === 'fechaHecho') delete n.fecha;
        if (k === 'magnitudesTexto' || k === 'categoria') delete n.magnitudes;
        if (k in n) delete (n as any)[k];
      }
      return n;
    });
  };

  // ------------------------------------------------------------ categoría
  const actuales: MagnitudCategoria[] = b.categoria.estado === 'CATEGORIA' ? b.categoria.magnitudes : [];

  const aplicarCategoria = (destino: SeleccionCategoria) => {
    const nuevas = destino.estado === 'CATEGORIA' ? destino.magnitudes : [];
    setCategoriaInvalida(null);
    setCambioPendiente(null);
    setSelectorAbierto(false);
    const conservadas = conservarMagnitudes(b.magnitudesTexto, nuevas);
    cambiar({ categoria: destino, magnitudesTexto: conservadas });
    // A′: el teclado se abre en la primera obligatoria que falta (nada si no hay ninguna).
    setFocoMagnitud(bloqueado ? null : primeraMagnitudPendiente(nuevas, conservadas, b.desconocidas ?? []));
    // Cambio de categoría: se vuelve a resolver sin pisar los campos tocados (R03).
    categoriaActual.current = destino.estado === 'CATEGORIA' ? destino.id : null;
    if (!bloqueado && cuentas.fase === 'OK') void pedirPropuesta(b.fechaHecho, categoriaActual.current, cuentas.lista);
  };

  // A′: el foco se pide cuando el campo ya está montado (tras volver del selector o de la confirmación).
  useEffect(() => {
    if (!focoMagnitud) return;
    const campo = camposMagnitud.current.get(focoMagnitud);
    setFocoMagnitud(null);
    if (!campo) return;
    p.traza?.('magnitud_foco');
    campo.focus();
  }, [focoMagnitud, b.categoria]);

  /** A′: «Hecho» en una magnitud pasa a la siguiente obligatoria; tras la última, cierra el teclado y sube a presupuesto. */
  const hechoMagnitud = (desde: string | null) => {
    if (!desde || b.categoria.estado !== 'CATEGORIA') return;
    p.traza?.('magnitud_hecho');
    const sig = siguienteMagnitud(b.categoria.magnitudes, desde, b.desconocidas ?? []);
    const campo = sig ? camposMagnitud.current.get(sig) : undefined;
    if (campo) return campo.focus();
    camposMagnitud.current.get(desde)?.blur();
    Keyboard.dismiss();
    if (yPresupuesto.current !== null) formRef.current?.scrollTo({ y: Math.max(0, yPresupuesto.current - espacio.l), animated: true });
  };

  /** Pide confirmación si el cambio descartaría valores informados (C07; lámina R07). */
  const proponerCategoria = (destino: SeleccionCategoria) => {
    if (bloqueado) return;
    const nuevas = destino.estado === 'CATEGORIA' ? destino.magnitudes : null;
    const perdidas = descartadas(b.magnitudesTexto, actuales, nuevas);
    if (perdidas.length === 0) return aplicarCategoria(destino);
    setSelectorAbierto(false);
    setCambioPendiente({ destino, perdidas, etiqueta: destino.estado === 'CATEGORIA' ? destino.nombre : 'Sin categoría' });
  };

  const elegirNodo = (n: CategoriaNodo) => {
    // G1 v2: con el selector cerrado, la elección viene de un chip (el selector traza las suyas).
    if (!selectorAbierto) p.traza?.('categoria_elegida', { via: 'chip' });
    if (arbol.fase !== 'OK') return;
    proponerCategoria({
      estado: 'CATEGORIA',
      id: n.id,
      nombre: n.nombre,
      ruta: rutaTexto(arbol.arbol, n.id),
      icon_key: n.icon_key,
      magnitudes: magnitudesPedibles(n),
    });
  };

  /** F05-06 M3: pasa al gasto compartido con lo común validado (sin la cuenta, que allí se elige o es «Otra persona»). */
  const irACompartido = (inicial: { repartir: boolean; otraPersona: boolean }) => {
    if (bloqueado || enviado || tipoReg !== 'GASTO' || !p.onGastoCompartido) return;
    const { cuenta: _cuenta, ...resto } = validar(b, hoyIso, 'GASTO');
    if (Object.keys(resto).length > 0) return setErrores(resto);
    if (b.contextoId) return setAvisos([TEXTO_CONTEXTO_COMPARTIDO]);
    p.onGastoCompartido(baseDesdeBorrador(b), inicial);
  };

  /** C-03: abre «Me lo reembolsan» (necesita el total). */
  const abrirReembolso = () => {
    if (bloqueado || enviado || tipoReg !== 'GASTO') return;
    if (totalDe(b) === null) return setErrores((e) => ({ ...e, importe: validar(b, hoyIso, 'GASTO').importe ?? 'Indica el importe.' }));
    setHojaReembolso(true);
  };

  const onRegistrar = async () => {
    if (alquilerSinContrato) return; // F06-04a M3 · A11: sin contrato no se registra un alquiler
    p.traza?.('registrar_pulsado');
    // CAT-VIV: con categoría asociada a vivienda, la propiedad es obligatoria y viaja en el bloque `propiedad` de VS-01.
    let aEnviar: Borrador = b.propiedad ? { ...b, propiedad: null } : b;
    if (conVivienda) {
      if (!selProp || faltasProp.length > 0) return setErrorProp(selProp ? `Falta: ${faltasProp.join(', ')}.` : 'Falta: la propiedad.');
      setErrorProp(null);
      aEnviar = { ...bValidar, soloMio: false, propiedad: bloqueWire(selProp, b.importeTexto, pagaYo(selProp) ? b.cuentaId : null, b.fechaHecho) };
    }
    editable.current = false; // desde el sellado, ninguna propuesta en vuelo toca el borrador
    if (Object.keys(validar(aEnviar, hoyIso, tipoReg)).length === 0) setEnviado(true); // primer envío: el tipo queda fijado
    const e = await enviar(aEnviar, hoyIso);
    setErrores(e);
  };

  // CAT-VIV: al pasar a una categoría de vivienda se quita lo que el reparto de la propiedad sustituye (R01).
  useEffect(() => {
    if (!conVivienda || bloqueado || enviado) return;
    if (b.reembolso) {
      setB((x) => ({ ...x, reembolso: null }));
      setAvisos([TEXTO_RETIRADO_VIVIENDA]);
    }
  }, [conVivienda]); // eslint-disable-line react-hooks/exhaustive-deps
  // CAT-VIV: las deudas propuestas siguen al importe (lo que el usuario tocó se conserva).
  useEffect(() => {
    setSelProp((x) => (x ? conDeudas(x, b.importeTexto) : x));
  }, [b.importeTexto]);
  const onPropuestaPropiedad = (id: string, prop: PropuestaGasto) =>
    setSelProp((x) => (x && x.propiedadId === id ? conDeudas(conPropuesta(x, prop), bRef.current.importeTexto) : x));

  // ------------------------------------------------------------ tipo (T02), plantilla, tercero y contexto
  const cambiarTipo = (hacia: TipoRegistro) => {
    setHojaTipos(false);
    if (hacia === tipoReg || enviado || bloqueado) return;
    p.traza?.(`tipo:${hacia}`);
    const nodoActual = b.categoria.estado === 'CATEGORIA' && arbol.fase === 'OK' ? arbol.arbol.porId.get(b.categoria.id) : undefined;
    const cuenta = cuentaSel ? { nombre: cuentaSel.nombre, admitida: false } : null; // otra operación: la cuenta se vuelve a elegir
    const quitados = cambioDeTipo(tipoReg, hacia, {
      categoria: nodoActual ? { nombre: nodoActual.nombre, ambito: nodoActual.ambito } : null,
      cuenta,
      tercero: b.terceroNombre ?? null,
      contexto: b.contextoNombre ?? null,
      presupuestable: b.presupuestableOrigen === 'USUARIO' ? b.presupuestable : null,
      soloMio: b.soloMio,
    });
    const avisoBase = avisoCambioDeTipo(tipoReg, hacia, quitados);
    const aviso = b.reembolso ? `${avisoBase} Se quita «${TEXTO_OPCION_REEMBOLSO}»: solo existe en gastos.` : avisoBase;
    if (hacia === 'TRANSFERENCIA') return p.onCambiarTipo?.('TRANSFERENCIA', { importeTexto: b.importeTexto, fechaHecho: b.fechaHecho, aviso });
    const categoriaAdmitida = !!nodoActual && elegible(nodoActual, hacia);
    tipoRef.current = hacia;
    setTipoReg(hacia);
    setAvisos([aviso]);
    plantillaPendiente.current = null;
    setB((x) => ({ ...borradorTrasCambioDeTipo(x, false, categoriaAdmitida), reembolso: null }));
    if (esFechaIso(b.fechaHecho)) void cargarCuentas(b.fechaHecho);
  };

  const quitarPlantillaAplicada = () => {
    if (bloqueado) return;
    setB((x) => quitarPlantilla(x));
    setAvisos([]);
    setTimeout(reResolver, 0);
  };

  const elegirTercero = (t: { id: string; nombre: string } | null) => {
    p.traza?.(t ? 'tercero_elegido' : 'tercero_ninguno');
    setSelectorTercero(false);
    cambiar(t ? { terceroId: t.id, terceroNombre: t.nombre, terceroOrigen: 'USUARIO' } : { terceroId: null, terceroNombre: null, terceroOrigen: 'USUARIO' });
    setTimeout(reResolver, 0);
  };

  const elegirContexto = (x: { id: string; nombre: string } | null) => {
    setSelectorContexto(null);
    cambiar(x ? { contextoId: x.id, contextoNombre: x.nombre, contextoOrigen: 'USUARIO' } : { contextoId: null, contextoNombre: null, contextoOrigen: 'USUARIO' });
  };

  const alternarNoLoSe = (m: MagnitudCategoria) => {
    p.traza?.('no_lo_se');
    const actual = b.desconocidas ?? [];
    const marcada = actual.includes(m.magnitud_id);
    cambiar({
      desconocidas: marcada ? actual.filter((x) => x !== m.magnitud_id) : [...actual, m.magnitud_id],
      magnitudesTexto: marcada ? b.magnitudesTexto : { ...b.magnitudesTexto, [m.magnitud_id]: '' },
    });
  };

  /** Texto de origen visible con el contexto del registro por tipo. */
  const origen = (o: Parameters<typeof textoOrigen>[0]) =>
    textoOrigen(o, nombreCategoria, { tercero: b.terceroNombre ?? null, plantilla: b.plantilla?.nombre ?? null, tipo: tipoReg });

  const cancelar = () => {
    if (estado.fase === 'CONFIRMADO') return p.onCerrar(true);
    if (modificado || estado.fase === 'INDETERMINADO') return setConfirmarSalida(true);
    p.onCerrar(false);
  };

  if (estado.fase === 'CONFIRMADO') {
    const r = estado.resultado;
    // «Guardar como preferencia» (R05): solo con categoría y si algo difiere de lo propuesto.
    // F05-04: con tercero o en ingresos, para el tercero O la categoría (N01).
    const porTipo = esIngreso || !!b.terceroId;
    const recordar = porTipo ? null : datosRecordables(estado.sellada.payload as Readonly<PayloadGastoPagado>, vista.current);
    const recordarTipo = porTipo
      ? datosRecordablesTipo(
          {
            fecha: estado.sellada.payload.fecha_hecho,
            categoriaId: b.categoria.estado === 'CATEGORIA' ? b.categoria.id : null,
            terceroId: b.terceroId ?? null,
            cuenta: estado.sellada.payload.cuenta_id,
            presupuestable: estado.sellada.payload.presupuestable,
          },
          { categoria: nombreCategoria, tercero: b.terceroNombre ?? null },
          vista.current,
        )
      : null;
    const titulo = tituloRegistro({
      tipo: tipoReg,
      importe: r.importe,
      nota: notaCanonica(b.concepto),
      tercero: b.terceroNombre ?? null,
      categoria: nombreCategoria,
    });
    return (
      <View testID="registro-exito" style={[s.pantalla, { backgroundColor: c.background, paddingTop: inset.top + espacio.xl, paddingBottom: inset.bottom + espacio.l }]}>
        <View style={[s.exito, { backgroundColor: c.surfacePrimary }]} accessibilityLiveRegion="polite">
          <Text style={{ fontSize: 40, color: c.textPrimary }} accessibilityElementsHidden>✓</Text>
          <Text accessibilityRole="header" style={[tipo.titleMedium, { color: c.textPrimary }]}>{tituloExito(tipoReg)}</Text>
          <Text style={[importe.primary, { color: c.textPrimary }]}>{formatearEur(r.importe)}</Text>
          <Text testID="exito-titulo" style={[tipo.body, { color: c.textSecondary }]}>{titulo}</Text>
          {r.reembolso ? (
            // C3: por separado, el gasto que cuenta en tu Resultado y lo que te deben.
            <View testID="exito-reembolso" style={{ alignSelf: 'stretch', gap: espacio.xs }}>
              <View testID="exito-resultado" style={s.filaExito} accessible accessibilityLabel={`${TEXTO_CUENTA_RESULTADO}: ${formatearEur(r.reembolso.tu_parte)}`}>
                <Text style={[tipo.body, { color: c.textSecondary }]}>{TEXTO_CUENTA_RESULTADO}</Text>
                <Text style={[tipo.bodyEmphasis, { color: c.textPrimary }]}>{formatearEur(r.reembolso.tu_parte)}</Text>
              </View>
              {r.reembolso.posiciones.map((x) => (
                <View key={x.entidad_id} testID={`exito-te-debe-${x.entidad_id}`} style={s.filaExito} accessible
                  accessibilityLabel={`${TEXTO_TE_DEBE(b.reembolso?.nombre ?? 'quien te lo debe')}: ${formatearEur(x.importe)}`}>
                  <Text style={[tipo.body, { color: c.textSecondary }]}>{TEXTO_TE_DEBE(b.reembolso?.nombre ?? 'quien te lo debe')}</Text>
                  <Text style={[tipo.bodyEmphasis, { color: c.textPrimary }]}>{formatearEur(x.importe)}</Text>
                </View>
              ))}
            </View>
          ) : (estado.sellada.payload as Readonly<PayloadGastoPagado>).propiedad && selProp ? (
            // CAT-VIV R05 (VP-2b): gasto normal de vivienda que cuenta en el mes; no es inversión.
            <View testID="exito-vivienda" style={{ alignSelf: 'stretch', gap: espacio.xs }}>
              <View style={s.filaExito}>
                <Text style={[tipo.body, { color: c.textSecondary }]}>Propiedad</Text>
                <Text testID="exito-vivienda-propiedad" style={[tipo.bodyEmphasis, { color: c.textPrimary }]}>{selProp.nombre}</Text>
              </View>
              <View style={s.filaExito}>
                <Text style={[tipo.body, { color: c.textSecondary }]}>Reparto</Text>
                <Text testID="exito-vivienda-reparto" style={[tipo.body, { color: c.textPrimary, flexShrink: 1, textAlign: 'right' }]}>{textoRepartoExito(selProp)}</Text>
              </View>
              <View style={s.filaExito}>
                <Text style={[tipo.body, { color: c.textSecondary }]}>Tipo</Text>
                <Text testID="exito-vivienda-clase" style={[tipo.body, { color: c.textPrimary }]}>{NOMBRE_CLASE_REGISTRO[selProp.clase]}</Text>
              </View>
              <Text testID="exito-vivienda-mes" style={[tipo.footnote, { color: c.textSecondary, textAlign: 'center' }]}>
                {miParte(selProp, r.importe) ? `Cuenta en el gasto de ${nombreMes(estado.sellada.payload.fecha_hecho)}: ${formatearEur(miParte(selProp, r.importe)!)}.` : 'Reparto sin indicar: no cuenta en tu gasto atribuible.'}
              </Text>
              <Text testID="exito-vivienda-no-coste" style={[tipo.footnote, { color: c.textSecondary, textAlign: 'center' }]}>{TEXTO_NO_SUMA_COSTE}</Text>
            </View>
          ) : (
            <Text style={[tipo.footnote, { color: c.textSecondary, textAlign: 'center' }]}>
              {r.estado_atribucion === 'COMPLETA' ? 'Atribuido: solo tuyo.' : 'Reparto sin indicar: no cuenta en tu gasto atribuible.'}
            </Text>
          )}
          {esIngreso || (estado.sellada.payload as Readonly<PayloadGastoPagado>).propiedad ? null : (
            <Text testID="exito-financiacion" style={[tipo.footnote, { color: c.textSecondary, textAlign: 'center' }]}>
              {r.financiacion === 'PROPUESTA_ACEPTADA' ? 'Financiado por ti.' : 'Financiación no determinada.'}
            </Text>
          )}
        </View>
        {b.terceroId && b.terceroNombre && b.categoria.estado === 'CATEGORIA' ? (
          <RecordarAfinidad
            cliente={p.cliente}
            nuevoId={p.nuevoId}
            fecha={estado.sellada.payload.fecha_hecho}
            tercero={{ id: b.terceroId, nombre: b.terceroNombre }}
            categoria={{ id: b.categoria.id, nombre: b.categoria.nombre }}
          />
        ) : null}
        {recordar ? (
          <GuardarPreferencia
            cliente={p.cliente}
            nuevoId={p.nuevoId}
            categoriaId={recordar.categoriaId}
            nombre={b.categoria.estado === 'CATEGORIA' ? b.categoria.nombre : textoCategoria(b.categoria)}
            finales={recordar.finales}
            casillas={recordar.casillas}
            cuentas={cuentas.fase === 'OK' ? cuentas.lista : []}
          />
        ) : null}
        {recordarTipo ? (
          <GuardarPreferencia
            cliente={p.cliente}
            nuevoId={p.nuevoId}
            categoriaId={null}
            nombre={recordarTipo.ambitos[0].nombre}
            ambitos={recordarTipo.ambitos}
            tipo={tipoReg}
            finales={recordarTipo.finales}
            casillas={recordarTipo.casillas}
            cuentas={cuentas.fase === 'OK' ? cuentas.lista : []}
          />
        ) : null}
        <BotonTexto testID="guardar-como-plantilla" titulo="Guardar como plantilla…" onPress={() => setGuardarPlantilla(true)} />
        <View style={{ flex: 1 }} />
        <BotonPrimario testID="volver-inicio" titulo="Volver a Inicio" onPress={() => p.onCerrar(true)} />
        {guardarPlantilla ? (
          <GuardarPlantilla
            cliente={p.cliente}
            nuevoId={p.nuevoId}
            tipo={tipoReg}
            valores={{
              categoriaId: b.categoria.estado === 'CATEGORIA' ? b.categoria.id : null,
              categoriaNombre: nombreCategoria,
              cuentaId: estado.sellada.payload.cuenta_id,
              cuentaNombre: cuentaSel?.nombre ?? null,
              presupuestable: estado.sellada.payload.presupuestable,
              terceroId: b.terceroId ?? null,
              terceroNombre: b.terceroNombre ?? null,
              contextoId: b.contextoId ?? null,
              contextoNombre: b.contextoNombre ?? null,
            }}
            onCerrar={() => setGuardarPlantilla(false)}
          />
        ) : null}
      </View>
    );
  }

  // El selector se construye UNA vez: los chips de sugerencias usan su MISMO callback de selección
  // (`props.onElegir`) y su misma regla de elegibilidad (R1: misma intención que el árbol).
  const selectorCategorias = (
    <SelectorCategorias
      titulo="Elegir categoría"
      modo="REGISTRO"
      carga={arbol}
      esVisible={(n) => (arbol.fase === 'OK' ? visibleEnRegistro(arbol.arbol, n, tipoReg) : false)}
      esSeleccionable={esIngreso ? (n) => elegible(n, 'INGRESO') : elegibleParaGasto}
      motivo={(n) => motivoNoSeleccionable(n, tipoReg)}
      naturaleza={tipoReg}
      seleccionadaId={b.categoria.estado === 'CATEGORIA' ? b.categoria.id : null}
      opcionRaiz={{
        etiqueta: 'Sin categoría',
        subtitulo: 'Registrar sin clasificar',
        seleccionada: b.categoria.estado === 'SIN_CATEGORIA',
        onPress: () => proponerCategoria({ estado: 'SIN_CATEGORIA' }),
        testID: 'selector-sin-categoria',
      }}
      onElegir={elegirNodo}
      onCerrar={() => setSelectorAbierto(false)}
      onReintentar={() => void cargarArbol()}
      traza={p.traza}
      onContinuarSinCategoria={() => proponerCategoria({ estado: 'SIN_CATEGORIA' })}
      sugeridas={sugeridas}
      buscar
    />
  );
  // Chips: solo con la categoría pendiente y para nodos del árbol que se pueden elegir.
  const chips =
    b.categoria.estado === 'PENDIENTE' && !bloqueado && arbol.fase === 'OK'
      ? sugeridas
          .map((x) => arbol.arbol.porId.get(x.categoria_id))
          .filter((n): n is CategoriaNodo => !!n && selectorCategorias.props.esSeleccionable(n))
      : [];

  // ------------------------------------------------------------ F06 T6 · S2: FORM-AGIL (exprés + «Más opciones»)
  const valorFecha = !esFechaIso(b.fechaHecho) ? '—' : b.fechaHecho === hoyIso ? 'Hoy' : b.fechaHecho === ayerIso ? 'Ayer' : fechaCortaIso(b.fechaHecho);
  const notaPresupuesto = b.presupuestableOrigen === 'USUARIO' ? TEXTO_ELEGIDA : b.presupuestablePropuesta ? origen(b.presupuestablePropuesta) : null;
  const notaCuenta = b.cuentaOrigen === 'USUARIO' ? TEXTO_ELEGIDA : b.cuentaPropuesta ? origen(b.cuentaPropuesta) : null;
  const valorQuien = !esIngreso && b.reembolso && b.reembolso.nombre ? `${TEXTO_OPCION_REEMBOLSO} · ${b.reembolso.nombre}` : b.soloMio ? 'Solo mío' : 'Sin indicar';
  const etiquetaCuenta = esIngreso ? 'Cobrado en' : conVivienda && selProp?.pago.modo === 'CADA_UNO' ? 'Pagado con (tu parte)' : 'Pagado con';
  const importeParseado = parsearImporte(b.importeTexto);
  const importeResumen = importeParseado.ok ? formatearEur(importeParseado.valor) : b.importeTexto.trim() || 'Sin importe';
  /** Abre «Más opciones» en el bloque de la línea tocada (el teclado se cierra: FA-04). */
  const abrirMas = (k: BloqueMas) => {
    if (bloqueado) return;
    Keyboard.dismiss();
    bloqueDestino.current = k;
    setPantalla('MAS');
  };
  const irA = (k: BloqueMas) => {
    Keyboard.dismiss();
    const y = yBloques.current[k];
    if (y !== undefined) formRef.current?.scrollTo({ y: Math.max(0, y - espacio.l), animated: true });
  };
  const alMedirBloque = (k: BloqueMas, y: number) => {
    yBloques.current[k] = y;
    if (bloqueDestino.current !== k) return;
    bloqueDestino.current = null;
    formRef.current?.scrollTo({ y: Math.max(0, y - espacio.l), animated: false });
  };
  // Vivienda (dictamen 1 Q5/A6): «Registrar» abre «Revisar» con la versión mostrada; si algo cambia, se recalcula.
  const huellaActual = conVivienda && selProp ? huellaRevision(selProp, b.importeTexto, sinCuentaPropia ? null : b.cuentaId, b.fechaHecho, b.presupuestable) : '';
  const pulsarRegistrar = () => {
    if (conVivienda && selProp && listo) {
      Keyboard.dismiss();
      p.traza?.('revisar_abierto');
      return setRevision({ huella: huellaActual, aviso: null });
    }
    void onRegistrar();
  };
  const confirmarRevision = () => {
    if (!revision || estado.fase === 'ENVIANDO') return;
    if (revision.huella !== huellaActual || !listo) return setRevision({ huella: huellaActual, aviso: TEXTO_REVISION_CAMBIADA });
    void onRegistrar();
  };
  const volverDeRevisar = (k: 'importe' | 'propiedad' | 'presupuesto' | 'cuenta' | 'fecha') => {
    setRevision(null);
    if (k === 'importe' || k === 'propiedad') return setPantalla('EXPRES');
    abrirMas(k);
  };
  // Los bloques son los de siempre (mismos testID, props y callbacks); solo cambia dónde se pintan.
  const jsxPresupuesto = <>
        <View testID="bloque-presupuestable" onLayout={(e) => (yPresupuesto.current = e.nativeEvent.layout.y)}>
        <Campo etiqueta="¿Cuenta para el presupuesto?" error={visibles.presupuestable}>
          <OpcionesBotonA<boolean>
            testIDBase="presupuestable"
            etiquetaGrupo="¿Cuenta para el presupuesto?"
            opciones={[{ valor: true, etiqueta: 'Sí' }, { valor: false, etiqueta: 'No' }]}
            valor={b.presupuestable}
            onCambiar={(v) => {
              p.traza?.('presupuesto_elegido');
              cambiar({ presupuestable: v, presupuestableOrigen: 'USUARIO', presupuestablePropuesta: null });
            }}
          />
          {b.presupuestable !== null && (b.presupuestableOrigen === 'USUARIO' || b.presupuestablePropuesta) ? (
            <Text testID="origen-presupuestable" style={[tipo.footnote, { color: c.textSecondary }]}>
              {b.presupuestableOrigen === 'USUARIO' ? TEXTO_ELEGIDA : origen(b.presupuestablePropuesta!)}
            </Text>
          ) : null}
        </Campo>
        </View>
      </>;
  const jsxPropiedad = <>
        {conVivienda ? (
          <Campo etiqueta="Propiedad">
            <BloquePropiedad testID="vivienda" propiedades={propiedadesApi} patrimonio={patrimonioApi} fecha={b.fechaHecho}
              cuentaId={cuentaPropia} importe={b.importeTexto} valor={selProp}
              onCambiar={(x) => { if (!bloqueado && !enviado) { setSelProp(x ? conDeudas(x, b.importeTexto) : x); setErrorProp(null); } }}
              onPropuesta={onPropuestaPropiedad}
              error={errorProp ?? (selProp ? null : 'Falta: la propiedad.')} bloqueado={bloqueado || enviado} />
          </Campo>
        ) : null}
      </>;
  const jsxQuien = <>
        {conVivienda ? null : <Campo etiqueta={esIngreso ? '¿De quién es este ingreso?' : '¿De quién es este gasto?'} opcional>
          <View style={s.chips}>
            <OpcionBotonA
              testID="solo-mio"
              etiqueta="Solo mío"
              seleccionado={b.soloMio && !b.reembolso}
              onPress={() => cambiar(b.reembolso ? { soloMio: true, reembolso: null } : { soloMio: !b.soloMio })}
            />
            {!esIngreso && p.onGastoCompartido && !enviado && !b.reembolso ? (
              <Chip testID="repartir" etiqueta="Repartir" seleccionado={false} onPress={() => irACompartido({ repartir: true, otraPersona: false })} />
            ) : null}
            {!esIngreso && (!enviado || b.reembolso) ? (
              <OpcionBotonA testID="reembolsable" etiqueta={TEXTO_OPCION_REEMBOLSO} accesibilidad={`${TEXTO_OPCION_REEMBOLSO}. ${TEXTO_OPCION_REEMBOLSO_SUB}`}
                seleccionado={!!b.reembolso} onPress={abrirReembolso} />
            ) : null}
          </View>
          {!esIngreso && b.reembolso && b.reembolso.nombre ? (
            <View style={s.filaFinanciacion}>
              <Pressable testID="reembolso-resumen" accessibilityRole="button" disabled={bloqueado || enviado} onPress={abrirReembolso} style={{ flexShrink: 1, minHeight: TACTIL_MIN, justifyContent: 'center' }}>
                <Text style={[tipo.subheadline, { color: c.textPrimary }]}>
                  {`${TEXTO_TE_DEBE(b.reembolso.nombre)} · ${formatearEur(importeReembolso(totalDe(b), b.reembolso) ?? '0.00')}`}
                </Text>
              </Pressable>
              {!bloqueado && !enviado ? <BotonTexto testID="reembolso-quitar" titulo="Quitar" onPress={() => cambiar({ reembolso: null })} /> : null}
            </View>
          ) : null}
          {visibles.reembolso ? <Text testID="reembolso-error" accessibilityRole="alert" style={[tipo.footnote, { color: c.criticalText }]}>{visibles.reembolso}</Text> : null}
          <Text testID="origen-atribucion" style={[tipo.footnote, { color: c.textSecondary }]}>
            {esIngreso
              ? b.soloMio ? 'Decisión tuya: el ingreso es 100 % tuyo.' : 'Sin indicar: se guardará sin reparto.'
              : b.reembolso && b.reembolso.nombre ? TEXTO_ATRIBUCION_REEMBOLSO(b.reembolso.nombre)
                : b.soloMio ? 'Decisión tuya: el gasto es 100 % tuyo.' : 'Sin indicar: se guardará sin reparto y no contará en tu gasto atribuible.'}
          </Text>
        </Campo>}
      </>;
  const jsxCuenta = <>
        {sinCuentaPropia ? null : <Campo etiqueta={esIngreso ? 'Cobrado en' : conVivienda && selProp?.pago.modo === 'CADA_UNO' ? 'Pagado con (tu parte)' : 'Pagado con'} error={visibles.cuenta}>
          {cuentas.fase === 'CARGANDO' ? <EstadoDato estado="CARGANDO" /> : null}
          {cuentas.fase === 'ERROR' ? (
            <Pressable testID="cuentas-error" accessibilityRole="button" onPress={() => cargarCuentas(b.fechaHecho)} style={{ minHeight: TACTIL_MIN }}>
              <EstadoDato estado="ERROR_CARGA" detalle="Tocar para reintentar" />
            </Pressable>
          ) : null}
          {cuentas.fase === 'OK' && cuentas.lista.length === 0 ? (
            <Text style={[tipo.subheadline, { color: c.textSecondary }]}>No tienes cuentas disponibles. Configura primero una cuenta.</Text>
          ) : null}
          {cuentas.fase === 'OK' ? (
            <View style={s.chips}>
              {cuentasVisibles.map((x) => (
                <OpcionBotonA
                  key={x.cuenta_id}
                  testID={`cuenta-${x.cuenta_id}`}
                  etiqueta={x.nombre}
                  seleccionado={b.cuentaId === x.cuenta_id}
                  onPress={() => {
                    p.traza?.('cuenta_elegida');
                    cambiar({ cuentaId: x.cuenta_id, cuentaOrigen: 'USUARIO', cuentaPropuesta: null, propuesta: x.propuesta_financiacion, propuestaRechazada: false });
                  }}
                />
              ))}
              {!esIngreso && !conVivienda && p.onGastoCompartido && !enviado && !b.reembolso ? (
                <Chip testID="otra-persona" etiqueta={TEXTO_OTRA_PERSONA} seleccionado={false} onPress={() => irACompartido({ repartir: false, otraPersona: true })} />
              ) : null}
            </View>
          ) : null}
          {!bloqueado ? <AvisoFaltaCuenta testID="falta-cuenta" n={sinConfigurar.n} onPress={() => setPanelCuentas(true)} /> : null}
          {cuentaSel && (b.cuentaOrigen === 'USUARIO' || (b.cuentaOrigen === 'INFERIDO' && b.cuentaPropuesta)) ? (
            <Text testID="origen-cuenta" style={[tipo.footnote, { color: c.textSecondary }]}>
              {b.cuentaOrigen === 'USUARIO' ? TEXTO_ELEGIDA : origen(b.cuentaPropuesta!)}
            </Text>
          ) : null}
          {conVivienda ? <Text testID="vivienda-solo-tus-cuentas" style={[tipo.footnote, { color: c.textSecondary }]}>{TEXTO_SOLO_TUS_CUENTAS}</Text> : null}
          {cuentaSel && b.propuesta && !esIngreso && !conVivienda ? (
            <View testID="financiacion" style={s.filaFinanciacion}>
              <Text testID="financiacion-texto" style={[tipo.footnote, { color: c.textSecondary, flexShrink: 1 }]}>
                {b.propuesta === 'SELF_100' && !b.propuestaRechazada
                  ? 'Financiado por ti · cuenta 100 % tuya'
                  : 'Financiación no determinada'}
              </Text>
              {b.propuesta === 'SELF_100' ? (
                <BotonTexto
                  testID={b.propuestaRechazada ? 'financiacion-usar-propuesta' : 'financiacion-no-es-asi'}
                  titulo={b.propuestaRechazada ? 'Usar propuesta' : 'No es así'}
                  onPress={() => cambiar({ propuestaRechazada: !b.propuestaRechazada })}
                />
              ) : null}
            </View>
          ) : null}
        </Campo>}
      </>;
  const jsxFecha = <>
        {/* Fecha común del gasto y del pago (REG-01): propuesta «Hoy», editable, nunca futura. */}
        <Campo etiqueta="Fecha" error={visibles.fecha}>
          <CampoFecha
            testID="campo-fecha"
            etiqueta="Fecha del gasto, día barra mes barra año"
            hoyIso={hoyIso}
            max={hoyIso}
            editable={!bloqueado}
            error={!!visibles.fecha}
            texto={otraFecha}
            onTexto={(texto) => {
              setOtraFecha(texto);
              cambiar({ fechaHecho: ddmmaaaaAIso(texto) ?? texto, fechaOrigen: 'USUARIO' });
            }}
            opciones={[
              { testID: 'fecha-hoy', etiqueta: 'Hoy', seleccionado: otraFecha === null && b.fechaHecho === hoyIso,
                onPress: () => { if (bloqueado) return; setOtraFecha(null); cambiar({ fechaHecho: hoyIso, fechaOrigen: 'INFERIDO' }); } },
              { testID: 'fecha-ayer', etiqueta: 'Ayer', seleccionado: otraFecha === null && b.fechaHecho === ayerIso,
                onPress: () => { if (bloqueado) return; setOtraFecha(null); cambiar({ fechaHecho: ayerIso, fechaOrigen: 'USUARIO' }); } },
              { testID: 'fecha-otra', etiqueta: 'Otra fecha', seleccionado: otraFecha !== null,
                onPress: () => { if (!bloqueado) setOtraFecha(isoADdmmaaaa(b.fechaHecho)); } },
            ]}
          />
          <Text testID="fecha" style={[tipo.footnote, { color: c.textSecondary }]}>
            {esFechaIso(b.fechaHecho)
              ? `${b.fechaOrigen === 'INFERIDO' ? 'Propuesta: hoy · ' : ''}${fechaCortaIso(b.fechaHecho)} · fecha del gasto y del pago`
              : 'Escribe la fecha como dd/mm/aaaa.'}
          </Text>
        </Campo>
      </>;
  const jsxDetalles = <>
        {/* G03 «Más detalles»: contexto y (en ingresos) nota. */}
        {masDetalles ? (
          <View testID="mas-detalles" style={{ gap: espacio.l }}>
            <Text accessibilityRole="header" style={[tipo.caption, { color: c.textSecondary, letterSpacing: 0.6 }]}>MÁS DETALLES</Text>
            <Campo etiqueta="Contexto" opcional>
              <Pressable
                testID="campo-contexto"
                accessibilityRole="button"
                accessibilityLabel={`Contexto: ${b.contextoNombre ?? 'Sin contexto'}`}
                disabled={bloqueado}
                onPress={() => setSelectorContexto('LISTA')}
                style={[s.campoCategoria, { backgroundColor: c.surfacePrimary, borderColor: c.borderStandard }]}
              >
                <Text testID="contexto-valor" style={[tipo.body, { flex: 1, color: b.contextoNombre ? c.textPrimary : c.textSecondary }]}>{b.contextoNombre ?? 'Sin contexto'}</Text>
                <Ionicons name="chevron-forward" size={18} color={c.textSecondary} />
              </Pressable>
              {b.contextoNombre && b.contextoOrigen === 'INFERIDO' && b.plantilla ? (
                <Text testID="origen-contexto" style={[tipo.footnote, { color: c.textSecondary }]}>{origen('PLANTILLA')}</Text>
              ) : null}
            </Campo>
            {/* A8: «Nota (opcional)» en gasto e ingreso; vacía no viaja. */}
            <Campo etiqueta="Nota" opcional error={visibles.concepto}>
              <TextInput
                testID="campo-nota"
                accessibilityLabel="Nota (opcional)"
                value={b.concepto}
                onChangeText={(t) => cambiar({ concepto: t })}
                editable={!bloqueado}
                maxLength={200}
                style={[tipo.body, s.input, { color: c.textPrimary, backgroundColor: c.surfacePrimary, borderColor: visibles.concepto ? c.critical : c.borderStandard }]}
              />
            </Campo>
          </View>
        ) : (
          <BotonTexto testID="abrir-mas-detalles" titulo="+ Más detalles (contexto, nota)" onPress={() => setMasDetalles(true)} />
        )}
      </>;
  const bloquesMas: { id: BloqueMas; numero: number; etiqueta: string; jsx: React.ReactNode }[] = [
    { id: 'presupuesto', numero: 4, etiqueta: '¿Cuenta para el presupuesto?', jsx: jsxPresupuesto },
    ...(conVivienda ? [{ id: 'propiedad' as const, numero: 9, etiqueta: 'Propiedad, reparto y quién pagó', jsx: jsxPropiedad }]
      : [{ id: 'quien' as const, numero: 5, etiqueta: esIngreso ? '¿De quién es este ingreso?' : '¿De quién es este gasto?', jsx: jsxQuien }]),
    ...(sinCuentaPropia ? [] : [{ id: 'cuenta' as const, numero: 6, etiqueta: etiquetaCuenta, jsx: jsxCuenta }]),
    { id: 'fecha', numero: 7, etiqueta: 'Fecha', jsx: jsxFecha },
    { id: 'detalles', numero: 8, etiqueta: 'Más detalles', jsx: jsxDetalles },
  ];

  return (
    <KeyboardAvoidingView style={{ flex: 1, backgroundColor: c.background }} behavior={Platform.OS === 'ios' ? 'padding' : undefined}>
      {/* Cabecera de TAREA (F09): Cancelar · título. Sin barra inferior. */}
      <View style={[s.cabTarea, { paddingTop: inset.top + espacio.s, borderBottomColor: c.borderDefault, backgroundColor: c.background }]}>
        {pantalla === 'MAS' ? (
          <BotonTexto testID="volver-expres" titulo="‹ Exprés" onPress={() => setPantalla('EXPRES')} />
        ) : (
          <BotonTexto testID="cancelar" titulo="Cancelar" onPress={cancelar} />
        )}
        <Text accessibilityRole="header" style={[tipo.titleSmall, { color: c.textPrimary }]}>{pantalla === 'MAS' ? 'Más opciones' : TITULO_TAREA[tipoReg]}</Text>
        <View style={{ width: 72, alignItems: 'flex-end' }}>
          {!enviado && !bloqueado && pantalla === 'EXPRES' ? <BotonTexto testID="cambiar-tipo" titulo="Tipo" onPress={() => setHojaTipos(true)} /> : null}
        </View>
      </View>

      <ScrollView
        ref={formRef}
        testID="registro-form"
        keyboardShouldPersistTaps="handled"
        onScrollBeginDrag={p.traza ? () => p.traza?.('scroll_ini') : undefined}
        onScrollEndDrag={p.traza ? () => p.traza?.('scroll_fin') : undefined}
        contentContainerStyle={[s.form, { paddingBottom: inset.bottom + espacio.xxl }]}>
        {confirmarSalida ? (
          <PanelDescartar
            texto={estado.fase === 'INDETERMINADO'
              ? 'Este gasto puede haberse registrado. Si sales, revisa Inicio antes de volver a registrarlo.'
              : textoDescartar('este gasto')}
            onSeguir={() => setConfirmarSalida(false)}
            onSalir={() => p.onCerrar(false)}
          />
        ) : null}

        {avisos.length > 0 ? (
          <View testID="avisos-registro" accessibilityRole="alert" style={[s.aviso, { backgroundColor: c.partialSurface }]}>
            {avisos.map((a, i) => (
              <Text key={i} testID={`aviso-registro-${i}`} style={[tipo.subheadline, { color: c.textPrimary }]}>{a}</Text>
            ))}
          </View>
        ) : null}
        {b.plantilla ? (
          <View testID="chip-plantilla" style={[s.chipPlantilla, { backgroundColor: c.accentSurface }]}>
            <Text style={[tipo.subheadline, { color: c.textPrimary, flexShrink: 1 }]}>{`Plantilla: ${b.plantilla.nombre}`}</Text>
            <Pressable testID="quitar-plantilla" accessibilityRole="button" accessibilityLabel="Quitar plantilla" hitSlop={8} onPress={quitarPlantillaAplicada}>
              <Ionicons name="close" size={18} color={c.textSecondary} />
            </Pressable>
          </View>
        ) : null}

        {pantalla === 'EXPRES' ? (
          <>
        {/* Importe — DS-05 «Campo con icono €» */}
        <Campo etiqueta="Importe" error={visibles.importe}>
          <View style={[s.importeCaja, { backgroundColor: c.surfacePrimary, borderColor: visibles.importe ? c.critical : c.borderStandard }]}>
            <Text style={[importe.primary, { color: c.textSecondary }]}>€</Text>
            <TextInput
              testID="campo-importe"
              accessibilityLabel="Importe en euros"
              value={b.importeTexto}
              onChangeText={(t) => {
                p.traza?.('cambio:importe');
                cambiar({ importeTexto: formatearImporteAlTeclear(t, b.importeTexto) });
              }}
              editable={!bloqueado}
              keyboardType="decimal-pad"
              inputMode="decimal"
              placeholder="0,00"
              placeholderTextColor={c.textSecondary}
              autoFocus
              style={[importe.hero, s.inputImporte, { color: c.textPrimary }]}
            />
          </View>
        </Campo>

        <Campo etiqueta={esIngreso ? 'De' : 'Tercero'} opcional>
          <Pressable
            testID="campo-tercero"
            accessibilityRole="button"
            accessibilityLabel={`${esIngreso ? 'De' : 'Tercero'}: ${b.terceroNombre ?? 'Sin tercero'}`}
            disabled={bloqueado}
            onPress={() => {
              p.traza?.('tercero_abierto');
              setSelectorTercero(true);
            }}
            style={[s.campoCategoria, { backgroundColor: c.surfacePrimary, borderColor: c.borderStandard }]}
          >
            <Text testID="tercero-valor" style={[tipo.body, { flex: 1, color: b.terceroNombre ? c.textPrimary : c.textSecondary }]}>{b.terceroNombre ?? 'Elige tercero'}</Text>
            <Ionicons name="chevron-forward" size={18} color={c.textSecondary} />
          </Pressable>
          {b.terceroNombre && b.terceroOrigen === 'INFERIDO' && b.plantilla ? (
            <Text testID="origen-tercero" style={[tipo.footnote, { color: c.textSecondary }]}>{origen('PLANTILLA')}</Text>
          ) : null}
          {/* UX-1 M-09: lo pendiente con esa persona, en pequeño (solo lectura OP-20; sin posiciones o con error no aparece). */}
          {b.terceroId && b.terceroNombre && p.onPendienteCon ? (
            <PendienteCompacto key={b.terceroId} cliente={p.cliente} terceroId={b.terceroId} nombre={b.terceroNombre}
              onAbrir={() => p.onPendienteCon?.({ terceroId: b.terceroId!, nombre: b.terceroNombre! })} />
          ) : null}
        </Campo>


        <Campo etiqueta="Categoría" error={visibles.categoria && !categoriaInvalida ? visibles.categoria : undefined}>
          <Pressable
            testID="campo-categoria"
            accessibilityRole="button"
            accessibilityLabel={`Categoría: ${textoCategoria(b.categoria)}`}
            accessibilityHint="Abre el selector de categorías"
            disabled={bloqueado}
            onPress={() => {
              p.traza?.('selector_abierto');
              setSelectorAbierto(true);
            }}
            style={[s.campoCategoria, { backgroundColor: c.surfacePrimary, borderColor: categoriaInvalida ? c.critical : c.borderStandard }]}
          >
            {b.categoria.estado === 'CATEGORIA' ? <IconoCategoriaVista iconKey={b.categoria.icon_key} /> : null}
            <View style={{ flex: 1 }}>
              <Text testID="categoria-valor" style={[tipo.body, { color: b.categoria.estado === 'PENDIENTE' ? c.textSecondary : c.textPrimary }]}>
                {b.categoria.estado === 'PENDIENTE' ? (categoriaInvalida ? 'Elige otra categoría' : 'Elige categoría') : textoCategoria(b.categoria)}
              </Text>
              {b.categoria.estado === 'CATEGORIA' ? (
                <Text testID="categoria-ruta" style={[tipo.caption, { color: c.textSecondary }]}>{rutaVisible(b.categoria.ruta, b.categoria.nombre)}</Text>
              ) : null}
            </View>
            <Ionicons name="chevron-forward" size={18} color={c.textSecondary} />
          </Pressable>
          {categoriaDePlantilla(b) ? (
            <Text testID="origen-categoria" style={[tipo.footnote, { color: c.textSecondary }]}>{origen('PLANTILLA')}</Text>
          ) : null}
          {b.categoria.estado === 'CATEGORIA' && !categoriaDePlantilla(b) ? (
            <Text testID="origen-categoria-usuario" style={[tipo.footnote, { color: c.textSecondary }]}>{TEXTO_ELEGIDA}</Text>
          ) : null}
          {chips.length > 0 ? (
            <View testID="chips-sugeridas" style={{ gap: espacio.xs }}>
              <View style={s.chips}>
                {chips.map((n) => (
                  <ChipAccion
                    key={n.id}
                    testID={`chip-sugerida-${n.id}`}
                    etiqueta={n.nombre}
                    accesibilidad={`Elegir ${n.nombre}`}
                    onPress={() => selectorCategorias.props.onElegir(n)}
                  />
                ))}
              </View>
              <Text testID="chips-texto" style={[tipo.caption, { color: c.textSecondary }]}>
                {textoChips(sugeridas.filter((x) => chips.some((n) => n.id === x.categoria_id)))}
              </Text>
            </View>
          ) : null}
          {categoriaInvalida ? (
            <Text testID="categoria-invalida" accessibilityRole="alert" style={[tipo.footnote, { color: c.criticalText }]}>
              {categoriaInvalida.codigo === CODIGO_CATEGORIA_NO_DISPONIBLE
                ? TEXTO_CATEGORIA_NO_DISPONIBLE
                : categoriaInvalida.codigo === 'CATEGORIA_NO_ELEGIBLE'
                  ? `«${categoriaInvalida.nombre}» ya no está disponible.`
                  : `Los datos de «${categoriaInvalida.nombre}» han cambiado. Elige de nuevo la categoría.`}
            </Text>
          ) : null}
        </Campo>

        {b.categoria.estado === 'CATEGORIA' && b.categoria.magnitudes.length > 0 ? (
          <View testID="datos-categoria" style={[s.datos, { backgroundColor: c.surfaceSecondary }]}>
            <Text accessibilityRole="header" style={[tipo.subheadline, { color: c.textPrimary, fontWeight: '600' }]}>Datos de {b.categoria.nombre}</Text>
            {b.categoria.magnitudes.map((m, i, todas) => {
              const err = visibles.magnitudes?.[m.magnitud_id];
              const primeraObligatoria = m.obligatoria && todas.findIndex((x) => x.obligatoria) === i;
              return (
                <View key={m.magnitud_id} style={{ gap: espacio.xs }}>
                  <Text style={[tipo.footnote, { color: c.textSecondary, fontWeight: '600' }]}>
                    {m.nombre}
                    {m.obligatoria ? '' : <Text style={{ fontWeight: '400' }}> (opcional)</Text>}
                  </Text>
                  <View style={[s.magnitudCaja, { backgroundColor: c.surfacePrimary, borderColor: err ? c.critical : c.borderStandard }]}>
                    <TextInput
                      ref={(x) => {
                        if (x) camposMagnitud.current.set(m.magnitud_id, x);
                        else camposMagnitud.current.delete(m.magnitud_id);
                      }}
                      testID={`magnitud-${m.magnitud_id}`}
                      accessibilityLabel={`${m.nombre} en ${m.unidad_default}${m.obligatoria ? ', obligatorio' : ', opcional'}`}
                      value={b.magnitudesTexto[m.magnitud_id] ?? ''}
                      onFocus={() => (magnitudEnFoco.current = m.magnitud_id)}
                      returnKeyType={siguienteMagnitud(todas, m.magnitud_id, b.desconocidas ?? []) ? 'next' : 'done'}
                      returnKeyLabel={TEXTO_HECHO}
                      submitBehavior="submit"
                      onSubmitEditing={() => hechoMagnitud(m.magnitud_id)}
                      inputAccessoryViewID={Platform.OS === 'ios' ? ID_BARRA_HECHO : undefined}
                      onChangeText={(texto) => {
                        p.traza?.('cambio:magnitud');
                        cambiar({ magnitudesTexto: { ...b.magnitudesTexto, [m.magnitud_id]: texto } });
                      }}
                      editable={!bloqueado}
                      keyboardType="decimal-pad"
                      inputMode="decimal"
                      style={[tipo.body, { flex: 1, minWidth: 0, color: c.textPrimary, paddingVertical: espacio.s }]}
                    />
                    <Text style={[tipo.body, { color: c.textSecondary }]}>{m.unidad_default}</Text>
                  </View>
                  {err ? <Text accessibilityRole="alert" style={[tipo.footnote, { color: c.criticalText }]}>{err}</Text> : null}
                  {m.obligatoria ? (
                    <OpcionBotonA
                      testID={`no-lo-se-${m.magnitud_id}`}
                      etiqueta="No lo sé"
                      seleccionado={esDesconocida(b, m.magnitud_id)}
                      onPress={() => alternarNoLoSe(m)}
                    />
                  ) : null}
                  {m.obligatoria && esDesconocida(b, m.magnitud_id) ? (
                    <Text testID={`no-lo-se-texto-${m.magnitud_id}`} style={[tipo.caption, { color: c.textSecondary }]}>{textoNoLoSe(m.nombre)}</Text>
                  ) : null}
                  {primeraObligatoria ? (
                    <Text testID="microcopy-obligatoria" style={[tipo.caption, { color: c.textSecondary }]}>
                      Este dato es obligatorio para usar esta categoría. Puedes completarlo, cambiar de categoría o registrar sin categoría.
                    </Text>
                  ) : null}
                </View>
              );
            })}
          </View>
        ) : null}

        {conVivienda ? jsxPropiedad : null}
        <RotuloSeRegistrara />
        {abierto('presupuesto') ? jsxPresupuesto : (
          <LineaResumen testID="linea-presupuesto" numero={4} etiqueta="¿Cuenta para el presupuesto?" valor={b.presupuestable ? 'Sí' : 'No'}
            nota={notaPresupuesto} deshabilitada={bloqueado} onPress={() => abrirMas('presupuesto')}
            onLayout={(e) => (yPresupuesto.current = e.nativeEvent.layout.y)} />
        )}
        {conVivienda ? null : (
          <LineaResumen testID="linea-quien" numero={5} etiqueta={esIngreso ? '¿De quién es este ingreso?' : '¿De quién es este gasto?'}
            valor={valorQuien} deshabilitada={bloqueado} onPress={() => abrirMas('quien')} />
        )}
        {sinCuentaPropia ? null : abierto('cuenta') ? jsxCuenta : (
          <LineaResumen testID="linea-cuenta" numero={6} etiqueta={etiquetaCuenta} valor={cuentaSel?.nombre ?? '—'}
            nota={notaCuenta} deshabilitada={bloqueado} onPress={() => abrirMas('cuenta')} />
        )}
        <LineaResumen testID="linea-fecha" numero={7} etiqueta="Fecha" valor={valorFecha} deshabilitada={bloqueado} onPress={() => abrirMas('fecha')} />
          </>
        ) : (
          <>
        <ResumenExpres importe={importeResumen} tercero={b.terceroNombre ?? null} categoria={nombreCategoria} onPress={() => setPantalla('EXPRES')} />
        {bloquesMas.map((x, i) => (
          <BloqueNumerado key={x.id} testID={`bloque-${x.id}`} numero={x.numero} orden={i + 1} etiqueta={x.etiqueta}
            onLayout={(e) => alMedirBloque(x.id, e.nativeEvent.layout.y)}
            onContinuar={i < bloquesMas.length - 1 ? () => irA(bloquesMas[i + 1].id) : undefined}>
            {x.jsx}
          </BloqueNumerado>
        ))}
          </>
        )}

        {estado.fase === 'RECHAZADO' ? (
          <View testID="error-dominio" accessibilityLiveRegion="assertive" style={[s.aviso, { backgroundColor: c.surfacePrimary, borderColor: c.critical, borderWidth: 1 }]}>
            <Text style={[tipo.subheadline, { color: c.textPrimary }]}>
              {categoriaInvalida
                ? `No se ha registrado: «${categoriaInvalida.nombre}» ya no se puede usar así. Elige otra categoría; el resto de datos se conserva.`
                : estado.codigo === 'FECHA_FUTURA'
                  ? `No se ha registrado. ${TEXTO_FECHA_FUTURA}`
                  : estado.codigo === 'CUENTA_SIN_CAPACIDAD'
                    ? `${estado.mensaje} ${TEXTO_FORMULARIO_SE_CONSERVA}`
                    : MOTIVO_RECHAZO_REEMBOLSO[estado.codigo] && b.reembolso
                      ? `No se ha registrado. ${MOTIVO_RECHAZO_REEMBOLSO[estado.codigo]}`
                      : MOTIVO_RECHAZO_PROPIEDAD[estado.codigo]
                        ? `No se ha registrado. ${MOTIVO_RECHAZO_PROPIEDAD[estado.codigo]}`
                      : `No se ha registrado. ${estado.mensaje}`}
            </Text>
          </View>
        ) : null}
        {estado.fase === 'INDETERMINADO' ? (
          <View testID="estado-indeterminado" accessibilityLiveRegion="assertive" style={[s.aviso, { backgroundColor: c.partialSurface }]}>
            <Text style={[tipo.subheadline, { color: c.textPrimary }]}>{estado.mensaje}</Text>
          </View>
        ) : null}

        {alquilerSinContrato && raizA11 && nodoElegido ? (
          <View testID="a11" style={{ gap: espacio.s }}>
            <Text testID="a11-texto" accessibilityRole="alert" style={[tipo.footnote, { color: c.textPrimary }]}>
              {raizA11.id === nodoElegido.id ? TEXTO_A11 : textoA11b(nodoElegido.nombre, raizA11.nombre)}
            </Text>
            {completables.map((k) => (
              <BotonTexto key={k.contrato_id} testID={`a11-completar-${k.contrato_id}`} titulo={`Completar la renta · ${k.contrato_nombre}`} onPress={() => p.onCompletarRenta?.(k.contrato_id)} />
            ))}
            <BotonTexto testID="a11-crear" titulo="Crear el contrato" onPress={() => p.onCrearContrato?.()} />
            <Text testID="a11-falta" style={[tipo.footnote, { color: c.warningText }]}>{TEXTO_A11_FALTA}</Text>
          </View>
        ) : null}
        {!listo && estado.fase !== 'INDETERMINADO' && estado.fase !== 'ENVIANDO' ? (
          <Text testID="faltan" accessibilityLiveRegion="polite" style={[tipo.footnote, { color: c.textSecondary }]}>
            {faltan}
          </Text>
        ) : null}
        {estado.fase === 'INDETERMINADO' ? (
          <BotonPrimario testID="reintentar" titulo="Reintentar" onPress={reintentar} />
        ) : (
          <BotonPrimario
            testID="registrar"
            titulo={estado.fase === 'ENVIANDO' ? 'Guardando…' : esIngreso ? 'Registrar ingreso' : 'Registrar gasto'}
            cargando={estado.fase === 'ENVIANDO'}
            deshabilitado={!listo || alquilerSinContrato}
            ayuda={alquilerSinContrato ? TEXTO_A11_FALTA : listo ? undefined : faltan}
            onPress={pulsarRegistrar}
          />
        )}
        {pantalla === 'EXPRES' && estado.fase !== 'INDETERMINADO' ? (
          <BotonSecundario testID="mas-opciones" titulo="Más opciones" onPress={() => { Keyboard.dismiss(); setPantalla('MAS'); }} />
        ) : null}
      </ScrollView>

      {Platform.OS === 'ios' && b.categoria.estado === 'CATEGORIA' && b.categoria.magnitudes.length > 0 ? (
        <InputAccessoryView nativeID={ID_BARRA_HECHO}>
          <View style={[s.barraHecho, { backgroundColor: c.surfaceSecondary, borderTopColor: c.borderDefault }]}>
            <Pressable
              testID="magnitud-hecho"
              accessibilityRole="button"
              accessibilityLabel={ETIQUETA_HECHO}
              onPress={() => hechoMagnitud(magnitudEnFoco.current)}
              hitSlop={8}
              style={{ minHeight: TACTIL_MIN, justifyContent: 'center', paddingHorizontal: espacio.m }}
            >
              <Text style={[tipo.bodyEmphasis, { color: c.accentText }]}>{TEXTO_HECHO}</Text>
            </Pressable>
          </View>
        </InputAccessoryView>
      ) : null}

      {cambioPendiente ? (
        <View testID="confirmar-descarte" style={[StyleSheet.absoluteFill, { justifyContent: 'flex-end' }]}>
          <Velo />
          <View style={[s.hoja, { backgroundColor: c.surfacePrimary, paddingBottom: inset.bottom + espacio.l }]}>
            <Text accessibilityRole="header" style={[tipo.titleSmall, { color: c.textPrimary }]}>
              {cambioPendiente.destino.estado === 'CATEGORIA' ? `¿Cambiar a ${cambioPendiente.etiqueta}?` : '¿Registrar sin categoría?'}
            </Text>
            <Text style={[tipo.subheadline, { color: c.textPrimary }]}>
              {cambioPendiente.perdidas.length === 1 ? 'Se descartará este dato' : 'Se descartarán estos datos'}
              {b.categoria.estado === 'CATEGORIA' ? ` de ${b.categoria.nombre}` : ''}
              {cambioPendiente.destino.estado === 'CATEGORIA' ? `, que ${cambioPendiente.etiqueta} no usa:` : ':'}
            </Text>
            {cambioPendiente.perdidas.map((m) => (
              <View key={m.magnitud_id} testID={`descarte-${m.magnitud_id}`} style={s.filaDescarte}>
                <Text style={[tipo.body, { color: c.textPrimary }]}>{m.nombre}</Text>
                <Text style={[tipo.body, { color: c.textPrimary }]}>{`${b.magnitudesTexto[m.magnitud_id]} ${m.unidad_default}`}</Text>
              </View>
            ))}
            <BotonPrimario testID="descarte-confirmar" titulo="Cambiar y descartar" onPress={() => aplicarCategoria(cambioPendiente.destino)} />
            <BotonSecundario
              testID="descarte-mantener"
              titulo={b.categoria.estado === 'CATEGORIA' ? `Mantener ${b.categoria.nombre}` : 'Mantener'}
              onPress={() => setCambioPendiente(null)}
            />
          </View>
        </View>
      ) : null}

      {selectorAbierto ? selectorCategorias : null}

      {revision && conVivienda && selProp ? (
        <RevisarVivienda sel={selProp} importe={b.importeTexto} fecha={b.fechaHecho} categoria={nombreCategoria} tercero={b.terceroNombre ?? null}
          cuenta={sinCuentaPropia ? null : cuentaSel?.nombre ?? null} presupuestable={b.presupuestable} aviso={revision.aviso}
          enviando={estado.fase === 'ENVIANDO'} onVolver={() => setRevision(null)} onBloque={volverDeRevisar} onConfirmar={confirmarRevision} />
      ) : null}

      {hojaReembolso && totalDe(b) !== null ? (
        <View style={[StyleSheet.absoluteFill, { backgroundColor: c.background }]}>
          <ReembolsoHoja
            cliente={p.cliente}
            nuevoId={p.nuevoId}
            total={totalDe(b)!}
            comercioId={b.terceroId ?? null}
            inicial={b.reembolso ?? null}
            onAtras={() => setHojaReembolso(false)}
            onHecho={(x) => {
              setHojaReembolso(false);
              cambiar({ reembolso: x, soloMio: false });
            }}
          />
        </View>
      ) : null}

      {selectorTercero ? (
        <SelectorTercero
          cliente={p.cliente}
          nuevoId={p.nuevoId}
          titulo={esIngreso ? 'De' : 'Tercero'}
          seleccionadoId={b.terceroId ?? null}
          onElegir={elegirTercero}
          onCerrar={() => setSelectorTercero(false)}
          tipo={tipoReg}
          fecha={esFechaIso(b.fechaHecho) && b.fechaHecho <= hoyIso ? b.fechaHecho : undefined}
        />
      ) : null}
      {selectorContexto === 'LISTA' ? (
        <SelectorContexto
          cliente={p.cliente}
          seleccionadoId={b.contextoId ?? null}
          onElegir={elegirContexto}
          onNuevo={() => setSelectorContexto('NUEVO')}
          onCerrar={() => setSelectorContexto(null)}
        />
      ) : null}
      {selectorContexto === 'NUEVO' ? (
        <FormularioContexto
          cliente={p.cliente}
          nuevoId={p.nuevoId}
          existente={null}
          tituloBoton="Crear y usar"
          onHecho={elegirContexto}
          onCancelar={() => setSelectorContexto('LISTA')}
        />
      ) : null}
      {hojaTipos ? <HojaTipos actual={tipoReg} onElegir={cambiarTipo} onCancelar={() => setHojaTipos(false)} /> : null}
      {panelCuentas ? (
        <PanelCuentas
          cliente={p.cliente}
          etiquetaAtras={esIngreso ? 'Nuevo ingreso' : 'Nuevo gasto'}
          onCerrar={() => {
            setPanelCuentas(false);
            sinConfigurar.recargar();
            void cargarCuentas(bRef.current.fechaHecho);
          }}
        />
      ) : null}
    </KeyboardAvoidingView>
  );
}

function textoCategoria(sel: SeleccionCategoria): string {
  if (sel.estado === 'PENDIENTE') return 'Elige categoría';
  if (sel.estado === 'SIN_CATEGORIA') return 'Sin categoría';
  return sel.nombre;
}

/** Ruta bajo el nombre en el campo (lámina R06: «Hogar › Suministros», sin «Todas»); en la raíz, «Todas». */
function rutaVisible(ruta: string, _nombre: string): string {
  const partes = ruta.split(' › ');
  return partes.length > 1 ? partes.slice(1).join(' › ') : ruta;
}

type ClaveFalta = 'importe' | 'concepto' | 'categoria' | 'presupuestable' | 'reembolso' | 'cuenta' | 'fecha';

const NOMBRE_FALTA: Record<ClaveFalta, string> = {
  importe: 'importe',
  concepto: 'nota válida (máx. 200 caracteres)',
  categoria: 'categoría',
  presupuestable: 'si cuenta para el presupuesto',
  reembolso: 'revisar lo que te deben',
  cuenta: 'cuenta de pago',
  fecha: 'fecha válida',
};

const MESES = ['enero', 'febrero', 'marzo', 'abril', 'mayo', 'junio', 'julio', 'agosto', 'septiembre', 'octubre', 'noviembre', 'diciembre'];
/** «noviembre» de «2026-11-14». */
const nombreMes = (iso: string) => MESES[Number(iso.slice(5, 7)) - 1] ?? '';

/** CAT-VIV: añade lo que falta del bloque «Propiedad» al texto de `textoFaltan` (R01: «Para registrar falta: la propiedad.»). */
export function conFaltasPropiedad(base: string, faltas: string[]): string {
  if (faltas.length === 0) return base;
  const previas = base ? base.replace(/^Para registrar falta: /, '').replace(/\.$/, '').split(/, | y /) : [];
  const partes = [...previas, ...faltas];
  const lista = partes.length === 1 ? partes[0] : `${partes.slice(0, -1).join(', ')} y ${partes[partes.length - 1]}`;
  return `Para registrar falta: ${lista}.`;
}

/** «Para registrar falta: importe, categoría y consumo eléctrico (kWh).» (orden del formulario). */
export function textoFaltan(e: Errores, b: Pick<Borrador, 'importeTexto' | 'categoria' | 'magnitudesTexto'>, tipoReg: 'GASTO' | 'INGRESO' = 'GASTO'): string {
  const partes: string[] = [];
  const nombre = (k: ClaveFalta) =>
    k === 'importe' && b.importeTexto.trim() !== '' ? 'importe válido' : k === 'cuenta' && tipoReg === 'INGRESO' ? 'dónde lo cobraste' : NOMBRE_FALTA[k];
  for (const k of ['importe', 'concepto', 'categoria'] as const) if (e[k]) partes.push(nombre(k));
  if (e.magnitudes && b.categoria.estado === 'CATEGORIA') {
    for (const m of b.categoria.magnitudes) {
      if (!e.magnitudes[m.magnitud_id]) continue;
      const escrito = (b.magnitudesTexto[m.magnitud_id] ?? '').trim() !== '';
      partes.push(`${escrito ? `${m.nombre.toLowerCase()} válido` : m.nombre.toLowerCase()} (${m.unidad_default})`);
    }
  }
  for (const k of ['presupuestable', 'reembolso', 'cuenta', 'fecha'] as const) if (e[k]) partes.push(nombre(k));
  if (partes.length === 0) return '';
  const lista = partes.length === 1 ? partes[0] : `${partes.slice(0, -1).join(', ')} y ${partes[partes.length - 1]}`;
  return `Para registrar falta: ${lista}.`;
}

/** F06 T6 · S2: bloques de «Más opciones» (FORM-AGIL punto 2). */
type BloqueMas = 'presupuesto' | 'propiedad' | 'quien' | 'cuenta' | 'fecha' | 'detalles';

function Campo({ etiqueta, error, opcional, children }: { etiqueta: string; error?: string; opcional?: boolean; children: React.ReactNode }) {
  const { tipo } = useEscala();
  const { c } = useTema();
  return (
    <View style={{ gap: espacio.s }}>
      <Text style={[tipo.footnote, { color: c.textSecondary, fontWeight: '600' }]}>
        {etiqueta}
        {opcional ? <Text style={{ fontWeight: '400' }}> opcional</Text> : null}
      </Text>
      {children}
      {error ? (
        <Text accessibilityRole="alert" style={[tipo.footnote, { color: c.criticalText }]}>
          {error}
        </Text>
      ) : null}
    </View>
  );
}

const s = StyleSheet.create({
  pantalla: { flex: 1, paddingHorizontal: espacio.l, justifyContent: 'space-between' },
  exito: { borderRadius: radio.l, padding: espacio.xl, alignItems: 'center', gap: espacio.s },
  cabTarea: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', paddingHorizontal: espacio.l, paddingBottom: espacio.s, borderBottomWidth: StyleSheet.hairlineWidth },
  form: { padding: espacio.l, gap: espacio.xl },
  importeCaja: { flexDirection: 'row', alignItems: 'center', borderWidth: 1, borderRadius: radio.m, paddingHorizontal: espacio.l, gap: espacio.s, minHeight: 64 },
  // minWidth 0: sin él, el TextInput impone su ancho intrínseco y desborda en pantallas estrechas (detectado en E2E web).
  inputImporte: { flex: 1, minWidth: 0, paddingVertical: espacio.s },
  input: { borderWidth: 1, borderRadius: radio.s, paddingHorizontal: espacio.m, minHeight: TACTIL_MIN + 4, minWidth: 0 },
  chips: { flexDirection: 'row', flexWrap: 'wrap', gap: espacio.s },
  aviso: { borderRadius: radio.m, padding: espacio.m, gap: espacio.s },
  filaBotones: { flexDirection: 'row', justifyContent: 'flex-end', gap: espacio.l },
  filaFinanciacion: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', gap: espacio.s, flexWrap: 'wrap' },
  campoCategoria: { flexDirection: 'row', alignItems: 'center', gap: espacio.m, borderWidth: 1, borderRadius: radio.s, paddingHorizontal: espacio.m, minHeight: TACTIL_MIN + 8 },
  datos: { borderRadius: radio.m, padding: espacio.m, gap: espacio.m },
  magnitudCaja: { flexDirection: 'row', alignItems: 'center', borderWidth: 1, borderRadius: radio.s, paddingHorizontal: espacio.m, gap: espacio.s, minHeight: TACTIL_MIN + 4 },
  hoja: { borderTopLeftRadius: radio.xl, borderTopRightRadius: radio.xl, padding: espacio.l, gap: espacio.m },
  filaDescarte: { flexDirection: 'row', justifyContent: 'space-between' },
  filaExito: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center', gap: espacio.m },
  barraHecho: { flexDirection: 'row', justifyContent: 'flex-end', borderTopWidth: StyleSheet.hairlineWidth, paddingHorizontal: espacio.s },
  chipPlantilla: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', gap: espacio.s, borderRadius: radio.pill, paddingHorizontal: espacio.m, minHeight: TACTIL_MIN },
});
