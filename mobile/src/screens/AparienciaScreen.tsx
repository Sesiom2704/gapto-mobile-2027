// ============================================================
// GAPTO MOBILE 2027
// Fichero: AparienciaScreen.tsx
// Ruta: mobile/src/screens/AparienciaScreen.tsx
// Descripción: Ajustes › Apariencia y personalización (lámina SET-APA v0.2 validada por Moisés el 27-11; F09 §12.91.1 área 7,
//   §12.92.3 DS-Q05/Q06). A2: menú con tres filas y su valor actual (Tema, Acento con su punto de color, Tamaño de texto) y
//   el pie «Se guarda en este iPhone…». A3–A5: una subpantalla por opción con vista previa arriba y las opciones con radio;
//   el cambio se aplica al tocar, sin «Guardar». El acento solo cambia botones, enlaces y selecciones (DS-RULE-02/18); el
//   color nunca va solo, siempre con su nombre (DS-RULE-03). Guardado en el dispositivo (state/apariencia.ts).
//   PENDIENTE DE DICTAMEN F09: catálogo de acentos, verdes oscuros y factores de tamaño (tokens.ts v0.3.0).
// Versión: 0.1.0 (F06 T6 · Apariencia, rama t6-apariencia; sin integrar)
// Versión: 0.2.0 (ADENDA_10 Z2; AJ-SET-APA-06): si el guardado en el dispositivo falla, A2–A5 lo dicen (`AvisoGuardado`,
//   con «Reintentar»): no se promete un guardado que no ha ocurrido. Texto nuevo, fuera de la lámina: lo valida Moisés.
// Versión: 0.2.1 (ADENDA_13 C; AJ-SET-APA-04): `tipo`/`importe`/`escalarTexto` se leen con useEscala() (escala del proveedor, no global); migración mecánica, sin cambio de tamaños.
// ============================================================

import { Ionicons } from '@expo/vector-icons';
import React from 'react';
import { Pressable, ScrollView, StyleSheet, Text, View } from 'react-native';

import { CabeceraNavegacion } from '../components/Basicos';
import { NOMBRE_TEMA, PreferenciaTema, TEMAS } from '../state/apariencia';
import { useApariencia, useEscala, useTema } from '../theme/tema';
import { Acento, ACENTOS, coloresDe, espacio, NOMBRE_ACENTO, NOMBRE_TAMANO, radio, TACTIL_MIN, TamanoTexto, TAMANOS_TEXTO } from '../theme/tokens';

export type SubpantallaApariencia = 'TEMA' | 'ACENTO' | 'TAMANO';

export const TEXTO_GUARDADO_LOCAL = 'Se guarda en este iPhone. En otro móvil empieza en Sistema, Verde y Como el iPhone.';
export const TEXTO_PIE_ACENTO = 'El acento solo cambia botones, enlaces y selecciones. Los avisos, errores e importes no cambian.';
export const TEXTO_GUARDADO_FALLIDO = 'No se ha podido guardar en este iPhone. Se aplica ahora, pero al cerrar la app volverá lo anterior.';
export const TEXTO_PIE_TAMANO = '«Como el iPhone» usa el tamaño de Ajustes del iPhone (Dynamic Type). Las otras tres fijan el tamaño solo en esta app.';

/** A2 · Apariencia: qué quieres cambiar. */
export function AparienciaScreen(p: { onAtras: () => void; onAbrir: (que: SubpantallaApariencia) => void }) {
  const { tipo } = useEscala();
  const { c, esquema } = useTema();
  const { apariencia } = useApariencia();
  return (
    <View testID="pantalla-apariencia" style={{ flex: 1, backgroundColor: c.background }}>
      <CabeceraNavegacion titulo="Apariencia" atras={{ etiqueta: 'Ajustes', onPress: p.onAtras }} testIDAtras="apariencia-atras" />
      <ScrollView>
        <Text style={[tipo.footnote, s.seccion, { color: c.textSecondary }]}>PERSONALIZA</Text>
        <FilaValor testID="apariencia-tema" titulo="Tema" valor={NOMBRE_TEMA[apariencia.tema]} onPress={() => p.onAbrir('TEMA')} />
        <FilaValor testID="apariencia-acento" titulo="Acento" valor={NOMBRE_ACENTO[apariencia.acento]}
          punto={coloresDe(esquema, apariencia.acento).accent} onPress={() => p.onAbrir('ACENTO')} />
        <FilaValor testID="apariencia-tamano" titulo="Tamaño de texto" valor={NOMBRE_TAMANO[apariencia.tamano]} onPress={() => p.onAbrir('TAMANO')} />
        <AvisoGuardado />
        <Text testID="apariencia-pie" style={[tipo.footnote, s.pie, { color: c.textSecondary }]}>{TEXTO_GUARDADO_LOCAL}</Text>
      </ScrollView>
    </View>
  );
}

const TITULO: Record<SubpantallaApariencia, string> = { TEMA: 'Tema', ACENTO: 'Acento', TAMANO: 'Tamaño de texto' };

/** A3–A8 · Tema, Acento o Tamaño de texto: vista previa y opciones; se aplica al tocar. */
export function AparienciaOpcionScreen(p: { que: SubpantallaApariencia; onAtras: () => void }) {
  const { tipo } = useEscala();
  const { c, esquema } = useTema();
  const { apariencia, esquemaSistema, cambiar } = useApariencia();
  return (
    <View testID={`pantalla-apariencia-${p.que.toLowerCase()}`} style={{ flex: 1, backgroundColor: c.background }}>
      <CabeceraNavegacion titulo={TITULO[p.que]} atras={{ etiqueta: 'Apariencia', onPress: p.onAtras }} testIDAtras="apariencia-opcion-atras" />
      <ScrollView contentContainerStyle={{ paddingBottom: espacio.xl }}>
        <AvisoGuardado />
        <VistaPrevia etiquetaTamano={NOMBRE_TAMANO[apariencia.tamano]} />
        <Text style={[tipo.footnote, s.seccion, { color: c.textSecondary }]}>{TITULO[p.que].toUpperCase()}</Text>
        {p.que === 'TEMA'
          ? TEMAS.map((t: PreferenciaTema) => (
            <OpcionRadio key={t} testID={`apariencia-tema-${t}`} titulo={NOMBRE_TEMA[t]} seleccionada={apariencia.tema === t}
              detalle={t === 'SISTEMA' ? `Ahora: ${esquemaSistema === 'dark' ? 'oscuro' : 'claro'}` : undefined}
              onPress={() => cambiar({ tema: t })} />
          ))
          : null}
        {p.que === 'ACENTO' ? (
          <>
            <View testID="apariencia-acentos" accessibilityRole="radiogroup" style={s.acentos}>
              {ACENTOS.map((a: Acento) => {
                const sel = apariencia.acento === a;
                const color = coloresDe(esquema, a).accent;
                return (
                  <Pressable key={a} testID={`apariencia-acento-${a}`} accessibilityRole="radio" accessibilityState={{ checked: sel }}
                    accessibilityLabel={NOMBRE_ACENTO[a]} onPress={() => cambiar({ acento: a })} style={s.acento}>
                    <View style={[s.muestra, { backgroundColor: color, borderColor: sel ? c.textPrimary : c.borderDefault, borderWidth: sel ? 3 : 1 }]}>
                      {sel ? <Ionicons name="checkmark" size={22} color={coloresDe(esquema, a).onAccent} /> : null}
                    </View>
                    <Text numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.7}
                      style={[tipo.footnote, { color: sel ? c.textPrimary : c.textSecondary, fontWeight: sel ? '600' : '400' }]}>
                      {NOMBRE_ACENTO[a]}
                    </Text>
                  </Pressable>
                );
              })}
            </View>
            <Text testID="apariencia-pie-acento" style={[tipo.footnote, s.pie, { color: c.textSecondary }]}>{TEXTO_PIE_ACENTO}</Text>
          </>
        ) : null}
        {p.que === 'TAMANO' ? (
          <>
            {TAMANOS_TEXTO.map((t: TamanoTexto) => (
              <OpcionRadio key={t} testID={`apariencia-tamano-${t}`} titulo={NOMBRE_TAMANO[t]} seleccionada={apariencia.tamano === t}
                detalle={t === 'IPHONE' ? 'Recomendado' : undefined} onPress={() => cambiar({ tamano: t })} />
            ))}
            <Text testID="apariencia-pie-tamano" style={[tipo.footnote, s.pie, { color: c.textSecondary }]}>{TEXTO_PIE_TAMANO}</Text>
          </>
        ) : null}
      </ScrollView>
    </View>
  );
}

/** Vista previa (A3–A8): una fila de movimiento con su importe y los dos botones, con el tema, el acento y el tamaño actuales.
 *  Si el importe no cabe junto al concepto, baja debajo (nunca se corta ni se oculta un importe; DS-RULE-23). */
function VistaPrevia(p: { etiquetaTamano: string }) {
  const { tipo, importe } = useEscala();
  const { c } = useTema();
  return (
    <View testID="apariencia-vista-previa" style={[s.previa, { backgroundColor: c.surfacePrimary, borderColor: c.borderDefault }]}>
      <View style={s.previaCabecera}>
        <Text style={[tipo.footnote, { color: c.textSecondary, flex: 1 }]}>Vista previa</Text>
        <Text testID="apariencia-vista-previa-tamano" style={[tipo.footnote, { color: c.textSecondary }]}>{p.etiquetaTamano}</Text>
      </View>
      <View style={s.previaFila}>
        <View style={{ flexShrink: 1, minWidth: '55%' }}>
          <Text style={[tipo.body, { color: c.textPrimary }]}>Mercadona · Compra</Text>
          <Text style={[tipo.footnote, { color: c.textSecondary }]}>Carrito · Cuenta nómina</Text>
        </View>
        <Text style={[importe.secondary, { color: c.textPrimary }]}>−54,20 €</Text>
      </View>
      <View style={s.previaBotones}>
        <View style={[s.previaBoton, { backgroundColor: c.accent }]}>
          <Text numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.7} style={[tipo.bodyEmphasis, { color: c.onAccent }]}>Registrar</Text>
        </View>
        <View style={[s.previaBoton, { borderColor: c.borderStandard, borderWidth: 1 }]}>
          <Text numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.7} style={[tipo.bodyEmphasis, { color: c.accentText }]}>Ver detalle</Text>
        </View>
      </View>
    </View>
  );
}

/** Solo si el último guardado falló: texto de aviso (con icono y palabra, no solo color) y «Reintentar». */
function AvisoGuardado() {
  const { tipo } = useEscala();
  const { c } = useTema();
  const { estadoGuardado, reintentar } = useApariencia();
  if (estadoGuardado !== 'ERROR') return null;
  return (
    <View testID="apariencia-aviso-guardado" accessibilityRole="alert" style={[s.aviso, { backgroundColor: c.partialSurface, borderColor: c.warning }]}>
      <Ionicons name="alert-circle-outline" size={20} color={c.warningText} />
      <Text style={[tipo.footnote, { color: c.textPrimary, flex: 1 }]}>{TEXTO_GUARDADO_FALLIDO}</Text>
      <Pressable testID="apariencia-reintentar" accessibilityRole="button" accessibilityLabel="Reintentar el guardado" onPress={reintentar}
        style={s.reintentar}>
        <Text style={[tipo.subheadline, { color: c.accentText }]}>Reintentar</Text>
      </Pressable>
    </View>
  );
}

function FilaValor(p: { testID: string; titulo: string; valor: string; punto?: string; onPress: () => void }) {
  const { tipo } = useEscala();
  const { c } = useTema();
  return (
    <Pressable testID={p.testID} accessibilityRole="button" accessibilityLabel={`${p.titulo}: ${p.valor}`} onPress={p.onPress}
      style={({ pressed }) => [s.fila, { borderBottomColor: c.separator, opacity: pressed ? 0.7 : 1 }]}>
      <Text style={[tipo.body, { color: c.textPrimary, flex: 1 }]}>{p.titulo}</Text>
      {p.punto ? <View testID={`${p.testID}-punto`} style={[s.punto, { backgroundColor: p.punto }]} /> : null}
      <Text style={[tipo.subheadline, { color: c.textSecondary }]}>{p.valor}</Text>
      <Ionicons name="chevron-forward" size={18} color={c.textSecondary} />
    </Pressable>
  );
}

function OpcionRadio(p: { testID: string; titulo: string; detalle?: string; seleccionada: boolean; onPress: () => void }) {
  const { tipo } = useEscala();
  const { c } = useTema();
  return (
    <Pressable testID={p.testID} accessibilityRole="radio" accessibilityState={{ checked: p.seleccionada }} accessibilityLabel={p.titulo}
      onPress={p.onPress} style={[s.fila, { borderBottomColor: c.separator }]}>
      <Ionicons name={p.seleccionada ? 'radio-button-on' : 'radio-button-off'} size={20} color={p.seleccionada ? c.accentText : c.textSecondary} />
      <Text style={[tipo.body, { color: c.textPrimary, flex: 1 }]}>{p.titulo}</Text>
      {p.detalle ? <Text style={[tipo.footnote, { color: c.textSecondary }]}>{p.detalle}</Text> : null}
    </Pressable>
  );
}

const s = StyleSheet.create({
  seccion: { paddingHorizontal: espacio.l, paddingTop: espacio.l, paddingBottom: espacio.xs },
  pie: { paddingHorizontal: espacio.l, paddingTop: espacio.m },
  aviso: { flexDirection: 'row', alignItems: 'center', flexWrap: 'wrap', gap: espacio.s, margin: espacio.l, marginBottom: 0, padding: espacio.m, borderRadius: radio.m, borderWidth: 1 },
  reintentar: { minHeight: TACTIL_MIN, minWidth: TACTIL_MIN, justifyContent: 'center' },
  fila: { flexDirection: 'row', alignItems: 'center', gap: espacio.m, minHeight: TACTIL_MIN + 8, paddingHorizontal: espacio.l, borderBottomWidth: StyleSheet.hairlineWidth },
  punto: { width: 12, height: 12, borderRadius: 6 },
  acentos: { flexDirection: 'row', justifyContent: 'space-between', paddingHorizontal: espacio.l, paddingTop: espacio.s },
  acento: { alignItems: 'center', gap: espacio.xs, width: '23%' },
  muestra: { width: TACTIL_MIN + 4, height: TACTIL_MIN + 4, borderRadius: radio.pill, alignItems: 'center', justifyContent: 'center' },
  previa: { margin: espacio.l, padding: espacio.l, gap: espacio.m, borderRadius: radio.l, borderWidth: StyleSheet.hairlineWidth },
  previaCabecera: { flexDirection: 'row', alignItems: 'center' },
  previaFila: { flexDirection: 'row', flexWrap: 'wrap', alignItems: 'flex-start', justifyContent: 'space-between', columnGap: espacio.m },
  previaBotones: { flexDirection: 'row', gap: espacio.m },
  previaBoton: { flex: 1, height: TACTIL_MIN, borderRadius: radio.m, alignItems: 'center', justifyContent: 'center', paddingHorizontal: espacio.s },
});
