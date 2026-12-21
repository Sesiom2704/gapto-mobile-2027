// ============================================================
// GAPTO MOBILE 2027
// Fichero: Prevision.tsx
// Ruta: mobile/src/components/Prevision.tsx
// Descripción: Piezas de la confirmación de previsiones (F05-06 M5 §B1; láminas PREV v0.2 y HOME-01 v0.4). FilaPrevisionVista: concepto, línea (vencida, pago parcial, «Entre cuentas») e importe por naturaleza («~», «+» en color neutro, «Desconocido»); el deslizamiento a la izquierda solo ABRE la confirmación del swipe («Pagado» / «Cobrado», DAY-RULE-03), y también como acción accesible. Campana con contador junto al perfil (I01; «!» si falla, nada sin pendientes). HojaSwipe (B1, D-PREV-12): previsión, esperado, consecuencia, importe real propuesto («Revisa»), cuenta y fecha antes de «Confirmar pago y cubrir». HojaOmitir (B3): motivo opcional y «No hubo este mes». AvisoEstadoActual (B7): tras un 409 la app no dice «hecho» y enseña el estado real.
// Versión: 0.1.0 (F05-06 M5 §B1)
// Versión: 0.2.0 (F05-06 M5 SWIPE; regla de Moisés del 2026-10-22): la fila usa el gesto común FilaDeslizable (sigue al dedo y deja ver «Pagado» / «Cobrado» detrás); lo que hace el gesto lo decide la pantalla (acción rápida con «Deshacer» o la hoja). La acción accesible hace lo mismo que el gesto.
// Versión: 0.4.0 (F05-06 M5 SWIPE3; lámina SWIPE-01 v0.3): los lados son `principal` (confirma) y `alternativa` («No hubo»); hacia dónde se desliza cada uno lo decide el componente común.
// Versión: 0.3.0 (F05-06 M5 SWIPE2; lámina SWIPE-01 v0.2): la fila recibe los dos lados (`derecha` / `izquierda`) y va en tarjeta; las acciones accesibles «derecha» / «izquierda» llevan la etiqueta de cada lado. «Próximos» sigue siendo una lista de solo lectura, sin tarjeta ni gesto.
// Versión: 0.5.0 (F05-06 M5-B; F04-D065, F05-D047; contrato M5-B §5): HojaDarPorCubierta (Esperado / Registrado / Queda sin cubrir ±X €, motivo con sugerencias y texto, confirmación explícita), HojaMas («Reabrir», atenuada con su motivo) y HojaReabrir (motivo obligatorio; avisa de que se retira el sucesor sin realidad). Ninguna tiene swipe. AvisoEstadoActual ya no dice que deshacer una omisión no exista: remite a «Reabrir» en «Más».
// Versión: 0.5.1 (F06-M1 Tokens, V1 con anillo (F06-D003; dictamen PT-01..PT-12 del 2026-11-05)): el texto y los iconos con significado usan los tokens de rol (`accentText`, `criticalText`, `positiveText`, `warningText`); los rellenos semánticos siguen solo como relleno, borde o fondo.
// Versión: 0.6.0 (F06 T3 · cadena de noche 21->22-11, T-D MANT N3 cliente; D-C7-07): los campos de importe ponen los puntos de miles al teclear (`formatearImporteAlTeclear`).
// Versión: 0.7.0 (F06 T6 · Apariencia SET-APA v0.2; rama t6-apariencia, sin integrar): el importe de la fila escala con `escalarTexto` (tamaño y altura de línea).
// Versión: 0.7.1 (ADENDA_13 C; AJ-SET-APA-04): `tipo`/`importe`/`escalarTexto` se leen con useEscala() (escala del proveedor, no global); migración mecánica, sin cambio de tamaños.
// Versión: 0.8.0 (F06 UXF N3 D3–D5, CONTRATO_N3_D3_D5_v0.4 (d3d0d3cf…2a5a) + ADENDA_CONTRATO_N3_v0.4-A (fcdba7cd…d61b); rama t6-n3-d3d5, sin integrar): N3 D3 (F2): `HojaBase` lleva ✕ en la cabecera (`${testID}-cerrar`, «Cerrar», el literal de su velo) con el MISMO `onCerrar` que el velo (que conserva `${testID}-velo`), `accessibilityViewIsModal` y `onAccessibilityEscape`; se retiran los «Cancelar» de Omitir, Dar por cubierta, Más y Reabrir. `AvisoEstadoActual` conserva «Entendido» (el ✕ usa su mismo `onEntendido`). N3 D5: `QuedaCubierta` usa la variante `segmento` de `Chip` (nulo inicial, `radiogroup` y callbacks sin cambios).
// Versión: 0.9.0 (F06 1221 BOTON-A · decisiones 17bn y 17bo): los selectores de opciones de formulario usan el botón de opción A (`OpcionesBotonA`/`OpcionBotonA`); etiquetas «parcial» solo con color donde aplica.
// ============================================================

import { Ionicons } from '@expo/vector-icons';
import React, { useRef } from 'react';
import { Pressable, StyleSheet, Text, TextInput, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import type { AccionPrevision as AccionPrevisionWire, DetallePrevision, FilaPrevision } from '../api/cliente';
import { formatearEur, formatearImporteAlTeclear } from '../domain/importe';
import {
  consecuencia,
  estadoLegible,
  importeFila,
  intervaloTexto,
  lineaFila,
  MOTIVOS_DAR_POR_CUBIERTA,
  MOTIVOS_REABRIR,
  quedaSinCubrirTexto,
  TEXTO_DAR_POR_CUBIERTA,
  TEXTO_DESCONOCIDO,
  TEXTO_NO_SABEMOS,
  TEXTO_REABRIR,
} from '../domain/prevision';
import { useEscala, useTema } from '../theme/tema';
import { espacio, radio, TACTIL_MIN } from '../theme/tokens';
import { accesibilidadLados, FilaDeslizable, type LadoSwipe } from './AccionRapida';
import { BotonPrimario, BotonTexto, Velo } from './Basicos';
import { OpcionBotonA } from './OpcionesBotonA';

/** Fila de una previsión (Inicio, «Pendientes», «Próximos»). */
export function FilaPrevisionVista(p: {
  fila: FilaPrevision;
  testID: string;
  onPress?: () => void;
  /** Lados del swipe (SWIPE-RULE): la principal confirma, la alternativa es «No hubo». */
  principal?: LadoSwipe;
  alternativa?: LadoSwipe;
  enProximos?: boolean;
  usarQueda?: boolean;
  ultima?: boolean;
}) {
  const { tipo, escalarTexto, importe: estiloImporte } = useEscala();
  const { c } = useTema();
  const f = p.fila;
  const a11y = accesibilidadLados(p.principal, p.alternativa, p.principal || p.alternativa ? [{ name: 'activate' }] : []);
  const enTarjeta = !p.enProximos;
  const fila = (
    <Pressable
      testID={p.testID}
      accessibilityRole={p.onPress ? 'button' : 'text'}
      accessibilityLabel={`${f.concepto}. ${lineaFila(f, p.enProximos)}. ${importeFila(f, p.usarQueda)}`}
      accessibilityActions={a11y.accessibilityActions}
      onAccessibilityAction={(e) => {
        if (a11y.ejecutar(e.nativeEvent.actionName)) return;
        if (e.nativeEvent.actionName === 'activate') p.onPress?.();
      }}
      onPress={p.onPress}
      disabled={!p.onPress}
      style={({ pressed }) => [s.fila, enTarjeta && s.filaTarjeta, !enTarjeta && !p.ultima && { borderBottomColor: c.borderDefault, borderBottomWidth: StyleSheet.hairlineWidth }, { opacity: pressed ? 0.7 : 1 }]}
    >
      <View style={{ flex: 1, gap: 2 }}>
        <Text testID={`${p.testID}-concepto`} numberOfLines={1} style={[tipo.body, { color: c.textPrimary, fontWeight: '600' }]}>{f.concepto}</Text>
        <Text testID={`${p.testID}-linea`} style={[tipo.caption, { color: f.vencida ? c.warningText : c.textSecondary }]}>{lineaFila(f, p.enProximos)}</Text>
      </View>
      <Text testID={`${p.testID}-importe`} style={[estiloImporte.secondary, s.importeFila, { fontSize: escalarTexto(17), lineHeight: escalarTexto(22), color: c.textPrimary, fontVariant: ['tabular-nums'] }]}>
        {importeFila(f, p.usarQueda)}
      </Text>
    </Pressable>
  );
  if (!enTarjeta) return fila;
  return (
    <FilaDeslizable id={p.testID} principal={p.principal} alternativa={p.alternativa}>
      {fila}
    </FilaDeslizable>
  );
}

/** Campana de Inicio junto al perfil (HOME-01 I01/I05). Sin pendientes no se pinta. */
export function CampanaPendientes(p: { contador: string | null; onPress: () => void }) {
  const { tipo } = useEscala();
  const { c } = useTema();
  if (p.contador === null) return null;
  const error = p.contador === '!';
  return (
    <Pressable
      testID="campana-pendientes"
      accessibilityRole="button"
      accessibilityLabel={error ? 'Pendientes: no se pudieron cargar' : `Pendientes: ${p.contador}`}
      onPress={p.onPress}
      hitSlop={8}
      style={s.campana}
    >
      <Ionicons name="notifications-outline" size={22} color={c.textPrimary} />
      <View style={[s.contador, { backgroundColor: c.warning }]}>
        <Text testID="campana-contador" style={[tipo.caption, { color: c.onAccent, fontWeight: '700' }]}>{p.contador}</Text>
      </View>
    </Pressable>
  );
}

function HojaBase(p: { testID: string; children: React.ReactNode; onCerrar: () => void }) {
  const { c } = useTema();
  const inset = useSafeAreaInsets();
  return (
    <View style={StyleSheet.absoluteFill}>
      <Pressable testID={`${p.testID}-velo`} accessibilityLabel="Cerrar" onPress={p.onCerrar} style={StyleSheet.absoluteFill}>
        <Velo />
      </Pressable>
      <View testID={p.testID} accessibilityViewIsModal onAccessibilityEscape={p.onCerrar} style={[s.hoja, { backgroundColor: c.surfacePrimary, paddingBottom: inset.bottom + espacio.l }]}>
        <View style={s.cerrarFila}>
          <Pressable testID={`${p.testID}-cerrar`} accessibilityRole="button" accessibilityLabel="Cerrar" hitSlop={12} onPress={p.onCerrar}>
            <Ionicons name="close" size={24} color={c.textSecondary} />
          </Pressable>
        </View>
        {p.children}
      </View>
    </View>
  );
}

function Dato({ etiqueta, valor, testID }: { etiqueta: string; valor: string; testID?: string }) {
  const { tipo } = useEscala();
  const { c } = useTema();
  return (
    <View style={s.dato}>
      <Text style={[tipo.subheadline, { color: c.textSecondary }]}>{etiqueta}</Text>
      <Text testID={testID} style={[tipo.subheadline, { color: c.textPrimary, fontWeight: '600', flexShrink: 1, textAlign: 'right' }]}>{valor}</Text>
    </View>
  );
}

/** B1 · Swipe «Pagado» / «Cobrado»: resumen previo y decisión de cubrir (D-PREV-08, D-PREV-12). */
export function HojaSwipe(p: {
  fila: FilaPrevision;
  importeTexto: string;
  onImporte: (t: string) => void;
  cuenta: { id: string; nombre: string } | null;
  fecha: string;
  fechaTexto: string;
  enviando: boolean;
  error: string | null;
  onConfirmar: () => void;
  onFormularioCompleto: () => void;
  onCerrar: () => void;
}) {
  const { tipo } = useEscala();
  const { c } = useTema();
  const f = p.fila;
  const verbo = f.tipo === 'INGRESO' ? 'cobraste' : 'pagaste';
  return (
    <HojaBase testID="hoja-swipe" onCerrar={p.onCerrar}>
      <Text accessibilityRole="header" style={[tipo.titleSmall, { color: c.textPrimary }]}>{`¿${verbo.charAt(0).toUpperCase()}${verbo.slice(1)} ${f.concepto}?`}</Text>
      <Dato etiqueta="Previsión" valor={`${f.concepto} · ${intervaloTexto(f)}`} />
      <Dato etiqueta="Esperado" valor={importeFila(f)} testID="swipe-esperado" />
      <Dato etiqueta="Consecuencia" valor={consecuencia(true)} testID="swipe-consecuencia" />
      <View style={{ gap: espacio.xs }}>
        <Text style={[tipo.footnote, { color: c.textSecondary, fontWeight: '600' }]}>Importe real · Revisa</Text>
        <TextInput
          testID="swipe-importe"
          accessibilityLabel="Importe real"
          value={p.importeTexto}
          onChangeText={(t) => p.onImporte(formatearImporteAlTeclear(t, p.importeTexto))}
          keyboardType="decimal-pad"
          style={[tipo.body, s.input, { color: c.textPrimary, borderColor: c.borderStandard, backgroundColor: c.surfacePrimary }]}
        />
      </View>
      <Dato etiqueta="Cuenta y fecha" valor={`${p.cuenta?.nombre ?? 'Sin cuenta'} · ${p.fechaTexto}`} testID="swipe-cuenta" />
      <BotonTexto testID="swipe-formulario-completo" titulo="¿Otro tercero, varios pagos o varias cuentas? Abrir el formulario completo" onPress={p.onFormularioCompleto} />
      {p.error ? <Text testID="swipe-error" accessibilityRole="alert" style={[tipo.footnote, { color: c.criticalText }]}>{p.error}</Text> : null}
      <BotonPrimario testID="swipe-confirmar" titulo={f.tipo === 'INGRESO' ? 'Confirmar cobro y cubrir' : 'Confirmar pago y cubrir'}
        onPress={p.onConfirmar} cargando={p.enviando} deshabilitado={!p.cuenta} />
    </HojaBase>
  );
}

/** B3 · «No hubo este mes»: motivo opcional; no se registra ningún gasto ni se mueve dinero. */
export function HojaOmitir(p: {
  fila: FilaPrevision;
  motivo: string;
  onMotivo: (t: string) => void;
  enviando: boolean;
  error: string | null;
  onConfirmar: () => void;
  onCerrar: () => void;
}) {
  const { tipo } = useEscala();
  const { c } = useTema();
  const tipoTexto = p.fila.tipo === 'INGRESO' ? 'ingreso' : p.fila.tipo === 'TRANSFERENCIA' ? 'movimiento' : 'gasto';
  return (
    <HojaBase testID="hoja-omitir" onCerrar={p.onCerrar}>
      <Text accessibilityRole="header" style={[tipo.titleSmall, { color: c.textPrimary }]}>{`¿No hubo ${p.fila.concepto} este mes?`}</Text>
      <Text style={[tipo.body, { color: c.textSecondary }]}>
        {`La previsión del ${intervaloTexto(p.fila)} deja de estar pendiente. No se registra ningún ${tipoTexto} ni se mueve dinero.`}
      </Text>
      <TextInput
        testID="omitir-motivo"
        accessibilityLabel="Motivo opcional"
        placeholder="Motivo opcional"
        placeholderTextColor={c.textSecondary}
        value={p.motivo}
        onChangeText={p.onMotivo}
        maxLength={200}
        style={[tipo.body, s.input, { color: c.textPrimary, borderColor: c.borderStandard, backgroundColor: c.surfacePrimary }]}
      />
      {p.error ? <Text testID="omitir-error" accessibilityRole="alert" style={[tipo.footnote, { color: c.criticalText }]}>{p.error}</Text> : null}
      <BotonPrimario testID="omitir-confirmar" titulo="No hubo este mes" onPress={p.onConfirmar} cargando={p.enviando} />
    </HojaBase>
  );
}

/** B7 · Estado actual tras un rechazo o un fallo: nunca «hecho» (D-PREV-14). */
export function AvisoEstadoActual(p: {
  concepto: string;
  intervalo: string;
  estado: string;
  derivado: string | null;
  incierto: boolean;
  mensaje: string;
  onEntendido: () => void;
}) {
  const { tipo } = useEscala();
  const { c } = useTema();
  return (
    <HojaBase testID="aviso-estado-actual" onCerrar={p.onEntendido}>
      <Text accessibilityRole="header" style={[tipo.titleSmall, { color: c.textPrimary }]}>{p.incierto ? 'No sabemos si se guardó' : 'Ha cambiado; revisa'}</Text>
      <Text testID="aviso-estado-texto" style={[tipo.body, { color: c.textSecondary }]}>{p.incierto ? TEXTO_NO_SABEMOS : p.mensaje}</Text>
      <Dato etiqueta={`${p.concepto} · ${p.intervalo}`} valor={estadoLegible(p.estado, p.derivado)} testID="aviso-estado-valor" />
      <Text style={[tipo.footnote, { color: c.textSecondary }]}>Este segundo intento no ha guardado nada. Si algo se cerró por error, puedes reabrirlo desde «Más».</Text>
      <BotonPrimario testID="aviso-entendido" titulo="Entendido" onPress={p.onEntendido} />
    </HojaBase>
  );
}

/** Motivo obligatorio con sugerencias rápidas: tocar una la copia al texto, que sigue siendo editable. */
function MotivoConSugerencias(p: { testIDBase: string; sugerencias: readonly string[]; motivo: string; onMotivo: (t: string) => void }) {
  const { tipo } = useEscala();
  const { c } = useTema();
  return (
    <View style={{ gap: espacio.s }}>
      <Text style={[tipo.footnote, { color: c.textSecondary, fontWeight: '600' }]}>Motivo</Text>
      <View style={s.chips}>
        {p.sugerencias.map((m, i) => (
          <OpcionBotonA key={m} testID={`${p.testIDBase}-sugerencia-${i}`} etiqueta={m} seleccionado={p.motivo.trim() === m} onPress={() => p.onMotivo(m)} />
        ))}
      </View>
      <TextInput
        testID={`${p.testIDBase}-motivo`}
        accessibilityLabel="Motivo"
        placeholder="Escribe el motivo"
        placeholderTextColor={c.textSecondary}
        value={p.motivo}
        onChangeText={p.onMotivo}
        maxLength={200}
        style={[tipo.body, s.input, { color: c.textPrimary, borderColor: c.borderStandard, backgroundColor: c.surfacePrimary }]}
      />
    </View>
  );
}

/** M5-B · «Dar por cubierta» (PARCIAL): Esperado / Registrado / Queda sin cubrir ±X €, motivo y confirmación explícita. Sin swipe. */
export function HojaDarPorCubierta(p: {
  detalle: DetallePrevision;
  motivo: string;
  onMotivo: (t: string) => void;
  enviando: boolean;
  error: string | null;
  onConfirmar: () => void;
  onCerrar: () => void;
}) {
  const { tipo } = useEscala();
  const { c } = useTema();
  const d = p.detalle;
  return (
    <HojaBase testID="hoja-dar-por-cubierta" onCerrar={p.onCerrar}>
      <Text accessibilityRole="header" style={[tipo.titleSmall, { color: c.textPrimary }]}>{`¿Dar por cubierta ${d.concepto}?`}</Text>
      <Dato etiqueta="Esperado" valor={d.importe_esperado === null ? TEXTO_DESCONOCIDO : formatearEur(d.importe_esperado)} testID="dar-esperado" />
      <Dato etiqueta="Registrado" valor={formatearEur(d.cubierto)} testID="dar-registrado" />
      <Dato etiqueta="Queda sin cubrir" valor={quedaSinCubrirTexto(d)} testID="dar-queda" />
      <Text style={[tipo.footnote, { color: c.textSecondary }]}>{TEXTO_DAR_POR_CUBIERTA}</Text>
      <MotivoConSugerencias testIDBase="dar" sugerencias={MOTIVOS_DAR_POR_CUBIERTA} motivo={p.motivo} onMotivo={p.onMotivo} />
      {p.error ? <Text testID="dar-error" accessibilityRole="alert" style={[tipo.footnote, { color: c.criticalText }]}>{p.error}</Text> : null}
      <BotonPrimario testID="dar-confirmar" titulo="Dar por cubierta" onPress={p.onConfirmar} cargando={p.enviando} deshabilitado={!p.motivo.trim()} />
    </HojaBase>
  );
}

/** M5-B · «Más» del detalle de una terminal: «Reabrir» (atenuada con su motivo si no se puede). */
export function HojaMas(p: { reabrir: AccionPrevisionWire; onReabrir: () => void; onCerrar: () => void }) {
  const { tipo } = useEscala();
  const { c } = useTema();
  return (
    <HojaBase testID="hoja-mas" onCerrar={p.onCerrar}>
      <Text accessibilityRole="header" style={[tipo.titleSmall, { color: c.textPrimary }]}>Más</Text>
      <AccionPrevision testID="mas-reabrir" titulo="Reabrir" disponible={p.reabrir.disponible} motivo={p.reabrir.motivo} onPress={p.onReabrir} />
    </HojaBase>
  );
}

/** M5-B · «Reabrir» REALIZADA u OMITIDA: vuelve a pendiente; motivo obligatorio. No es el «Deshacer» de 5 s. */
export function HojaReabrir(p: {
  detalle: DetallePrevision;
  motivo: string;
  onMotivo: (t: string) => void;
  enviando: boolean;
  error: string | null;
  onConfirmar: () => void;
  onCerrar: () => void;
}) {
  const { tipo } = useEscala();
  const { c } = useTema();
  const d = p.detalle;
  return (
    <HojaBase testID="hoja-reabrir" onCerrar={p.onCerrar}>
      <Text accessibilityRole="header" style={[tipo.titleSmall, { color: c.textPrimary }]}>{`¿Reabrir ${d.concepto}?`}</Text>
      <Dato etiqueta="Ahora" valor={estadoLegible(d.estado, d.estado_derivado)} testID="reabrir-estado" />
      <Text style={[tipo.footnote, { color: c.textSecondary }]}>{TEXTO_REABRIR}</Text>
      {d.sucesor ? (
        <Text testID="reabrir-sucesor" style={[tipo.footnote, { color: c.textSecondary }]}>La siguiente previsión de la serie, aún sin nada registrado, se retira para que no haya dos pendientes.</Text>
      ) : null}
      <MotivoConSugerencias testIDBase="reabrir" sugerencias={MOTIVOS_REABRIR} motivo={p.motivo} onMotivo={p.onMotivo} />
      {p.error ? <Text testID="reabrir-error" accessibilityRole="alert" style={[tipo.footnote, { color: c.criticalText }]}>{p.error}</Text> : null}
      <BotonPrimario testID="reabrir-confirmar" titulo="Reabrir" onPress={p.onConfirmar} cargando={p.enviando} deshabilitado={!p.motivo.trim()} />
    </HojaBase>
  );
}

/** «¿Queda cubierta la previsión?»: dos opciones, NINGUNA marcada al entrar (P-PREV-02). */
export function QuedaCubierta(p: { valor: boolean | null; onCambiar: (v: boolean) => void; testIDBase?: string }) {
  const { tipo } = useEscala();
  const { c } = useTema();
  const base = p.testIDBase ?? 'cubierta';
  return (
    <View style={{ gap: espacio.s }} accessibilityRole="radiogroup" accessibilityLabel="¿Queda cubierta la previsión?">
      <Text style={[tipo.footnote, { color: c.textSecondary, fontWeight: '600' }]}>
        ¿Queda cubierta la previsión?{p.valor === null ? <Text style={{ fontWeight: '400' }}> elige una</Text> : null}
      </Text>
      <View style={s.chips}>
        <OpcionBotonA testID={`${base}-si`} etiqueta="Sí, queda cubierta" seleccionado={p.valor === true} onPress={() => p.onCambiar(true)} />
        <OpcionBotonA testID={`${base}-no`} etiqueta="No, falta una parte" seleccionado={p.valor === false} onPress={() => p.onCambiar(false)} />
      </View>
    </View>
  );
}

/** Acción del detalle con su motivo atenuado si no está disponible. */
export function AccionPrevision(p: { testID: string; titulo: string; disponible: boolean; motivo: string | null; onPress: () => void; primaria?: boolean }) {
  const { tipo } = useEscala();
  const { c } = useTema();
  return (
    <View style={{ gap: espacio.xs }}>
      {p.primaria ? (
        <BotonPrimario testID={p.testID} titulo={p.titulo} onPress={p.onPress} deshabilitado={!p.disponible} />
      ) : (
        <Pressable
          testID={p.testID}
          accessibilityRole="button"
          accessibilityState={{ disabled: !p.disponible }}
          disabled={!p.disponible}
          onPress={p.disponible ? p.onPress : undefined}
          style={[s.secundario, { borderColor: c.borderStandard, opacity: p.disponible ? 1 : 0.5 }]}
        >
          <Text style={[tipo.bodyEmphasis, { color: p.disponible ? c.accentText : c.textSecondary }]}>{p.titulo}</Text>
        </Pressable>
      )}
      {!p.disponible && p.motivo ? <Text testID={`${p.testID}-motivo`} style={[tipo.caption, { color: c.textSecondary }]}>{p.motivo}</Text> : null}
    </View>
  );
}

export function usarIntencion(nuevoId: () => string) {
  /** Identidad de una acción: se conserva para reintentar tras un fallo de conexión y se libera al terminar. */
  const ref = useRef<string | null>(null);
  return {
    actual: () => (ref.current ??= nuevoId()),
    liberar: () => {
      ref.current = null;
    },
  };
}

const s = StyleSheet.create({
  fila: { flexDirection: 'row', alignItems: 'center', gap: espacio.m, minHeight: TACTIL_MIN + 12, paddingVertical: espacio.s },
  filaTarjeta: { paddingHorizontal: espacio.m + 2 },
  importeFila: { fontSize: 17, lineHeight: 22 },
  campana: { minWidth: TACTIL_MIN, minHeight: TACTIL_MIN, alignItems: 'center', justifyContent: 'center' },
  contador: { position: 'absolute', top: 4, right: 2, minWidth: 18, height: 18, borderRadius: 9, paddingHorizontal: 4, alignItems: 'center', justifyContent: 'center' },
  cerrarFila: { flexDirection: 'row', justifyContent: 'flex-end' },
  hoja: { position: 'absolute', left: 0, right: 0, bottom: 0, borderTopLeftRadius: radio.xl, borderTopRightRadius: radio.xl, padding: espacio.l, gap: espacio.m },
  dato: { flexDirection: 'row', justifyContent: 'space-between', gap: espacio.m },
  input: { borderWidth: 1, borderRadius: radio.s, paddingHorizontal: espacio.m, minHeight: TACTIL_MIN + 4 },
  chips: { flexDirection: 'row', flexWrap: 'wrap', gap: espacio.s },
  secundario: { minHeight: 52, borderRadius: radio.m, borderWidth: 1, alignItems: 'center', justifyContent: 'center', paddingHorizontal: espacio.l },
});
