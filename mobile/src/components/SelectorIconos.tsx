// ============================================================
// GAPTO MOBILE 2027
// Fichero: SelectorIconos.tsx
// Ruta: mobile/src/components/SelectorIconos.tsx
// Descripción: Selector de icono de categoría (F09 §12.97.9 I02/I04; lámina SET-CAT v1.0). Hoja de altura completa «Icono de <nombre> · Cerrar» con vista previa de la categoría con el icono elegido, opción «Sin icono» (→ null: la app usa el icono de reserva, que nunca se persiste) y las claves ACTIVAS de la biblioteca v1 agrupadas con su etiqueta visible. La elegida se marca con check Y texto («Elegido»), nunca solo con color. La acción principal la decide el llamador («Guardar icono» en el detalle; «Usar este icono» en el alta). Solo claves publicadas: el cliente nunca inventa ni recorta claves.
// Versión: 0.1.0 (F05-01 S6-WIRE+UI (este mandato))
// Versión: 0.1.1 (F06-M1 Tokens, V1 con anillo (F06-D003; dictamen PT-01..PT-12 del 2026-11-05)): el texto y los iconos con significado usan los tokens de rol (`accentText`, `criticalText`, `positiveText`, `warningText`); los rellenos semánticos siguen solo como relleno, borde o fondo.
// Versión: 0.2.0 (F06 T6 · S1 piezas comunes; F09 0.55 §12.107.1 punto 6, FA-04): el selector cierra el teclado al abrirse (`useCerrarTecladoAlAbrir`); sin otros cambios.
// Versión: 0.3.0 (F06 T6 · tandas 2-3, REG-PASOS v0.5 C, decisión de Moisés «toque y listo»): tocar un icono lo elige y llama a la acción del llamador (`onAccion`, por la ruta de hoy: guardar en el detalle, usar en el alta); tocar el actual solo cierra; sin botón de aceptar (la prop `accion` se acepta y ya no se pinta). Buscador por nombre y palabras clave (lupa, ✕); la rejilla sigue agrupada y el icono actual va marcado. Mientras se guarda no se puede tocar otro.
// Versión: 0.3.1 (ADENDA_13 C; AJ-SET-APA-04): `tipo`/`importe`/`escalarTexto` se leen con useEscala() (escala del proveedor, no global); migración mecánica, sin cambio de tamaños.
// ============================================================

import { Ionicons } from '@expo/vector-icons';
import React, { useState } from 'react';
import { Pressable, ScrollView, StyleSheet, Text, TextInput, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { categoriaIconoFallback, iconoDe, iconosActivosPorGrupo } from '../theme/iconosCategoria';
import { useEscala, useTema } from '../theme/tema';
import { espacio, radio, TACTIL_MIN } from '../theme/tokens';
import { BotonTexto } from './Basicos';
import { IconoCategoriaVista } from './SelectorCategorias';
import { useCerrarTecladoAlAbrir } from './PantallaSelector';

export function SelectorIconos(p: {
  nombreCategoria: string;
  inicial: string | null;
  accion: string;
  guardando?: boolean;
  aviso?: string | null;
  onAccion: (iconKey: string | null) => void;
  onCerrar: () => void;
}) {
  const { tipo } = useEscala();
  const { c } = useTema();
  useCerrarTecladoAlAbrir();
  const inset = useSafeAreaInsets();
  // Una clave inicial desconocida (legacy) se muestra como reserva y no se preselecciona.
  const actual = iconoDe(p.inicial) ? p.inicial : null;
  const [busqueda, setBusqueda] = useState('');
  // Tandas 2-3 («toque y listo», REG-PASOS C): tocar un icono lo elige y devuelve a la categoría por la acción del
  // llamador (guardado por la ruta de hoy o «usar» en el alta); tocar el actual solo cierra. Sin botón de aceptar.
  const elegir = (clave: string | null) => {
    if (p.guardando) return;
    if (clave === p.inicial) return p.onCerrar();
    p.onAccion(clave);
  };
  const grupos = iconosActivosPorGrupo(busqueda);

  return (
    <View testID="selector-iconos" style={[StyleSheet.absoluteFill, { backgroundColor: c.background }]}>
      <View style={[s.cab, { paddingTop: inset.top + espacio.s, borderBottomColor: c.borderDefault }]}>
        <View style={{ width: 72 }} />
        <Text accessibilityRole="header" numberOfLines={1} style={[tipo.titleSmall, { color: c.textPrimary, flexShrink: 1 }]}>Icono de {p.nombreCategoria}</Text>
        <BotonTexto testID="iconos-cerrar" titulo="Cerrar" onPress={p.onCerrar} />
      </View>
      <View style={[s.buscador, { borderColor: c.borderStandard, backgroundColor: c.surfacePrimary }]}>
        <Ionicons name="search-outline" size={17} color={c.textSecondary} />
        <TextInput testID="iconos-buscar" value={busqueda} onChangeText={setBusqueda} placeholder="Buscar icono (p. ej., luz, coche)"
          placeholderTextColor={c.textSecondary} autoCorrect={false} autoCapitalize="none" accessibilityLabel="Buscar icono"
          style={[tipo.body, { flex: 1, color: c.textPrimary, paddingVertical: 0 }]} />
        {busqueda ? <BotonTexto testID="iconos-buscar-borrar" titulo="✕" onPress={() => setBusqueda('')} /> : null}
      </View>
      <ScrollView contentContainerStyle={[s.cuerpo, { paddingBottom: inset.bottom + espacio.xl }]} keyboardShouldPersistTaps="handled">
        <View testID="iconos-vista-previa" style={s.vista}>
          <IconoCategoriaVista iconKey={actual} tamano={20} />
          <View style={{ flex: 1 }}>
            <Text style={[tipo.body, { color: c.textPrimary }]}>{p.nombreCategoria}</Text>
            <Text style={[tipo.caption, { color: c.textSecondary }]}>{p.guardando ? 'Guardando…' : 'Toca un icono para elegirlo'}</Text>
          </View>
        </View>
        {p.aviso ? (
          <Text testID="iconos-aviso" accessibilityRole="alert" style={[tipo.footnote, { color: c.criticalText }]}>{p.aviso}</Text>
        ) : null}

        {busqueda ? null : (
          <>
            <Text style={[tipo.footnote, { color: c.textSecondary }]}>Sin icono</Text>
            <View style={s.rejilla}>
              <CeldaIcono testID="icono-ninguno" glifo={categoriaIconoFallback} etiqueta="Sin icono" elegida={actual === null} onPress={() => elegir(null)} />
            </View>
          </>
        )}

        {grupos.map(({ grupo, iconos }) => (
          <View key={grupo} style={{ gap: espacio.s }}>
            <Text style={[tipo.footnote, { color: c.textSecondary }]}>{busqueda ? `${grupo} · ${iconos.length} ${iconos.length === 1 ? 'coincide' : 'coinciden'}` : grupo}</Text>
            <View style={s.rejilla}>
              {iconos.map((i) => (
                <CeldaIcono key={i.clave} testID={`icono-${i.clave}`} glifo={i.glifo} etiqueta={i.etiqueta} elegida={actual === i.clave} onPress={() => elegir(i.clave)} />
              ))}
            </View>
          </View>
        ))}
        {busqueda && grupos.length === 0 ? (
          <Text testID="iconos-sin-resultados" style={[tipo.body, { color: c.textSecondary }]}>{`Ningún icono coincide con «${busqueda.trim()}».`}</Text>
        ) : null}
      </ScrollView>
    </View>
  );
}

function CeldaIcono(p: { testID: string; glifo: React.ComponentProps<typeof Ionicons>['name']; etiqueta: string; elegida: boolean; onPress: () => void }) {
  const { tipo } = useEscala();
  const { c } = useTema();
  return (
    <Pressable
      testID={p.testID}
      accessibilityRole="radio"
      accessibilityState={{ selected: p.elegida, checked: p.elegida }}
      accessibilityLabel={`${p.etiqueta}${p.elegida ? '. Elegido' : ''}`}
      onPress={p.onPress}
      style={[s.celda, { borderColor: p.elegida ? c.accent : 'transparent', backgroundColor: p.elegida ? c.accentSurface : undefined }]}
    >
      <View style={[s.glifo, { backgroundColor: c.surfaceSecondary }]}>
        <Ionicons name={p.glifo} size={20} color={p.elegida ? c.accentText : c.textSecondary} />
      </View>
      <Text numberOfLines={1} style={[tipo.caption, { color: c.textPrimary }]}>{p.etiqueta}</Text>
      {p.elegida ? <Text style={[tipo.caption, { color: c.accentText, fontWeight: '600' }]}>✓ Elegido</Text> : null}
    </Pressable>
  );
}

const s = StyleSheet.create({
  cab: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', paddingHorizontal: espacio.l, paddingBottom: espacio.s, borderBottomWidth: StyleSheet.hairlineWidth },
  cuerpo: { padding: espacio.l, gap: espacio.m },
  vista: { flexDirection: 'row', alignItems: 'center', gap: espacio.m },
  rejilla: { flexDirection: 'row', flexWrap: 'wrap', gap: espacio.s },
  celda: { width: 76, minHeight: TACTIL_MIN + 32, alignItems: 'center', gap: espacio.xs, borderWidth: 1.5, borderRadius: radio.m, paddingVertical: espacio.s },
  glifo: { width: 40, height: 40, borderRadius: radio.s, alignItems: 'center', justifyContent: 'center' },
  buscador: { flexDirection: 'row', alignItems: 'center', gap: espacio.s, marginHorizontal: espacio.l, marginTop: espacio.m, borderWidth: 1, borderRadius: radio.m, paddingHorizontal: espacio.m, minHeight: TACTIL_MIN },
});
