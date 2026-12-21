// ============================================================
// GAPTO MOBILE 2027
// Fichero: CambiosSinGuardar.tsx
// Ruta: mobile/src/components/CambiosSinGuardar.tsx
// Descripción: M-03 con Q-UX-06 (T1-F06 UX-1): «Más» desde la barra inferior estando ya en «Más» vuelve al menú «Más»; si un formulario de la pila de «Más» tiene cambios sin guardar, antes pregunta «¿Descartar cambios?» con «Descartar» (vuelve al menú y se pierden) y «Seguir editando» (no cambia nada). Contiene: la decisión pura de la barra (`accionBarra`), la señal «hay cambios» que publica cada formulario (`usarCambiosSinGuardar`: compara el formulario con el que había al abrirlo; estado del cliente, nada se guarda) y la hoja de confirmación. Cambiar a otra pestaña y volver no cambia: la pila se conserva.
// Versión: 0.1.0 (F06 T1 UX-1 · M-03, Q-UX-06)
// Versión: 0.2.0 (F06 T1 UX-1 · DUD-UX1-01, decisión de Moisés del lote 26): `usarCambiosSinGuardar` devuelve además `salir` y `hojaDescartar`: salir de un formulario con cambios por «Cancelar»/«Atrás»/cerrar pregunta «¿Descartar cambios?» (Descartar / Seguir editando); sin cambios sale sin preguntar. La app no tiene gesto de deslizar atrás (sin librería de navegación hasta F11): no hay nada más que interceptar.
// Versión: 0.3.0 (F06 T6 · 8b, W1′ de ADENDA_06; checklist B de Moisés, B12): con `objeto`, la salida con cambios muestra el panel de gasto e ingreso (`PanelDescartarSuperior`: «¿Descartar <objeto>? Los datos introducidos se perderán.», «Seguir aquí» / «Salir»), arriba y con el teclado cerrado, en lugar de la hoja inferior. Sin `objeto` (Ajustes anteriores a 8b) no cambia nada.
// Versión: 0.3.1 (ADENDA_13 C; AJ-SET-APA-04): `tipo`/`importe`/`escalarTexto` se leen con useEscala() (escala del proveedor, no global); migración mecánica, sin cambio de tamaños.
// Versión: 0.4.0 (F06 UXF N3 D3–D5, CONTRATO_N3_D3_D5_v0.4 (d3d0d3cf…2a5a) + ADENDA_CONTRATO_N3_v0.4-A (fcdba7cd…d61b); rama t6-n3-d3d5, sin integrar): N3 D3 (F4): «¿Descartar cambios?» se cierra también con ✕ y tocando fuera; las dos vías y el escape equivalen a «Seguir editando» (`onSeguir`), NUNCA a «Descartar». Etiqueta veraz «Seguir editando» (literal existente). Se añade `accessibilityViewIsModal`. «Descartar» y «Seguir editando» se conservan.
// Versión: 0.5.0 (F06 1221 UI-1221B T1 · 17bk N6, corrección de Moisés): opción `enLinea` (5.º parámetro): el aviso se devuelve como `panelEnLinea` (el `PanelDescartar` de Nuevo gasto, con sus testIDs `confirmar-salida`/`seguir`/`descartar`), para colocarlo al principio del contenido del formulario, y `hojaDescartar` queda en null. Sin `enLinea` no cambia nada.
// Versión: 0.6.0 (F06 1221 CLI-17BU · decisión 17bu-5): `enLinea` admite 'CLASICOS' (el panel de Nuevo gasto con los testID `descartar-cambios`, `descartar-cambios-seguir` y `descartar-cambios-descartar` de Ajustes) y `usarAvisoArriba` devuelve la ref de la lista que sube al principio cuando hay salida pendiente, para que el aviso se vea.
// ============================================================

import { Ionicons } from '@expo/vector-icons';
import React, { useEffect, useRef, useState } from 'react';
import { Keyboard, Pressable, StyleSheet, Text, View, type ScrollViewInstance } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { useEscala, useTema } from '../theme/tema';
import { espacio, radio } from '../theme/tokens';
import { BotonPrimario, Velo } from './Basicos';
import type { Destino } from './BarraInferior';
import { BotonSecundario } from './SelectorCategorias';
import { PanelDescartar, PanelDescartarSuperior, textoDescartar } from './PanelDescartar';

export type AccionBarra = { tipo: 'IR'; destino: Destino } | { tipo: 'MENU_MAS' } | { tipo: 'PREGUNTAR' };

/**
 * Qué hace la barra inferior al pulsar `d`: cualquier pestaña distinta (o «Más» desde otra) → ir a ella, sin tocar la
 * pila; «Más» estando en «Más» fuera del menú → volver al menú, o PREGUNTAR si hay cambios sin guardar.
 */
export function accionBarra(d: Destino, destino: Destino, enMenuMas: boolean, hayCambios: boolean): AccionBarra {
  if (d !== 'MAS' || destino !== 'MAS' || enMenuMas) return { tipo: 'IR', destino: d };
  return hayCambios ? { tipo: 'PREGUNTAR' } : { tipo: 'MENU_MAS' };
}

/** Lo que devuelve la señal de un formulario: si hay cambios, la salida guardada y la hoja que la confirma. */
export interface SalidaFormulario {
  hay: boolean;
  /** «Cancelar» / «Atrás» / cerrar: con cambios pregunta «¿Descartar cambios?»; sin cambios sale sin preguntar. */
  salir: (accion: () => void) => void;
  /** La hoja «¿Descartar cambios?» mientras hay una salida pendiente de confirmar (o null). */
  hojaDescartar: React.ReactNode;
  /** Con `enLinea`: el mismo aviso que Nuevo gasto («Seguir aquí» / «Salir»), para ponerlo al principio del contenido. */
  panelEnLinea: React.ReactNode;
  /** Hay una salida pendiente de confirmar. */
  preguntando: boolean;
}

/**
 * Señal «hay cambios sin guardar» de un formulario de la pila de «Más»: mientras `abierto`, compara el formulario con
 * el que tenía al abrirse y lo publica; al cerrarse o desmontarse publica `false`. DUD-UX1-01 (decisión de Moisés):
 * la misma hoja guarda la salida del formulario por «Cancelar»/«Atrás»/cerrar (`salir`): Descartar ejecuta la salida,
 * Seguir editando no cambia nada.
 */
export function usarCambiosSinGuardar(abierto: boolean, form: unknown, publicar?: (hay: boolean) => void, objeto?: string, enLinea?: boolean | 'CLASICOS'): SalidaFormulario {
  const inicial = useRef<string | null>(null);
  const [pendiente, setPendiente] = useState<(() => void) | null>(null);
  const actual = JSON.stringify(form);
  if (!abierto) inicial.current = null;
  else if (inicial.current === null) inicial.current = actual;
  const hay = abierto && inicial.current !== actual;
  useEffect(() => {
    publicar?.(hay);
  }, [hay]);
  useEffect(() => () => publicar?.(false), []);
  const salir = (accion: () => void) => {
    if (hay) {
      if (objeto) Keyboard.dismiss();
      setPendiente(() => accion);
    } else accion();
  };
  const descartar = () => {
    const a = pendiente;
    setPendiente(null);
    a?.();
  };
  const panelEnLinea = pendiente && objeto && enLinea ? (
    enLinea === 'CLASICOS' ? (
      <PanelDescartar texto={textoDescartar(objeto)} onSalir={descartar} onSeguir={() => setPendiente(null)}
        testID="descartar-cambios" testIDSeguir="descartar-cambios-seguir" testIDSalir="descartar-cambios-descartar" />
    ) : (
      <PanelDescartar texto={textoDescartar(objeto)} onSalir={descartar} onSeguir={() => setPendiente(null)} />
    )
  ) : null;
  const hojaDescartar = enLinea && objeto ? null : pendiente && objeto ? (
    <PanelDescartarSuperior texto={textoDescartar(objeto)} onSalir={descartar} onSeguir={() => setPendiente(null)} />
  ) : pendiente ? (
    <HojaDescartarCambios
      onDescartar={() => {
        const a = pendiente;
        setPendiente(null);
        a();
      }}
      onSeguir={() => setPendiente(null)}
    />
  ) : null;
  return { hay, salir, hojaDescartar, panelEnLinea, preguntando: pendiente !== null };
}

/** Ref de la lista del formulario: con una salida pendiente sube al principio, donde está el aviso en línea (17bu-5). */
export function usarAvisoArriba(preguntando: boolean) {
  const ref = useRef<ScrollViewInstance | null>(null);
  useEffect(() => {
    if (preguntando) ref.current?.scrollTo({ y: 0, animated: false });
  }, [preguntando]);
  return ref;
}

/** Hoja «¿Descartar cambios?» (Q-UX-06). */
export function HojaDescartarCambios(p: { onDescartar: () => void; onSeguir: () => void }) {
  const { tipo } = useEscala();
  const { c } = useTema();
  const inset = useSafeAreaInsets();
  return (
    <View testID="descartar-cambios" style={[StyleSheet.absoluteFill, s.capa, { justifyContent: 'flex-end' }]}>
      <Velo />
      <Pressable testID="descartar-cambios-fuera" accessibilityRole="button" accessibilityLabel="Seguir editando" onPress={p.onSeguir} style={StyleSheet.absoluteFill} />
      <View accessibilityViewIsModal onAccessibilityEscape={p.onSeguir} style={[s.hoja, { backgroundColor: c.surfacePrimary, paddingBottom: inset.bottom + espacio.l }]}>
        <View style={s.cabecera}>
          <Text accessibilityRole="header" style={[tipo.titleSmall, { color: c.textPrimary, flex: 1 }]}>¿Descartar cambios?</Text>
          <Pressable testID="descartar-cambios-cerrar" accessibilityRole="button" accessibilityLabel="Seguir editando" hitSlop={12} onPress={p.onSeguir}>
            <Ionicons name="close" size={24} color={c.textSecondary} />
          </Pressable>
        </View>
        <BotonPrimario testID="descartar-cambios-descartar" titulo="Descartar" onPress={p.onDescartar} />
        <BotonSecundario testID="descartar-cambios-seguir" titulo="Seguir editando" onPress={p.onSeguir} />
      </View>
    </View>
  );
}

const s = StyleSheet.create({
  capa: { zIndex: 20, elevation: 20 },
  cabecera: { flexDirection: 'row', alignItems: 'center', gap: espacio.s },
  hoja: { borderTopLeftRadius: radio.xl, borderTopRightRadius: radio.xl, padding: espacio.l, gap: espacio.m },
});
