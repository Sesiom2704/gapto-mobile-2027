// ============================================================
// GAPTO MOBILE 2027
// Fichero: MasScreen.tsx
// Ruta: mobile/src/screens/MasScreen.tsx
// Descripción: Territorio «Más» mínimo (decisión D-UI-03 de Moisés): una entrada «Ajustes» que abre las 10 secciones del árbol funcional cerrado de F09 §12.91.1, en ese orden. Solo «Categorías» es operativa; las otras nueve muestran el estado explícito «No disponible» (EstadoDato NO_DISPONIBLE, DS-RULE-39/40), sin datos ficticios y sin ser pulsables. Pantallas de lista: conservan la barra inferior.
// Versión: 0.1.0 (F05-01 S6-WIRE+UI (este mandato))
// Versión: 0.2.0 (F05-02 B3, A1; D-B3-01 ratificada por Moisés): «Preferencias financieras» pasa de «No disponible» a navegable y abre Ajustes › Preferencias. La fila conserva la etiqueta del árbol F09 §12.91.1; el título de la pantalla es «Preferencias» (lámina SET-PREF). Las otras ocho secciones siguen «No disponible».
// Versión: 0.3.0 (F05-03/F05-04 J2 §2.5; láminas REG-DYN / SET-TH / SET-CTX v0.1 S01/S03 y SET-PLT v0.2 S01): «Terceros» y «Contextos» pasan a navegables; «Plantillas» se añade JUNTO a «Preferencias financieras» (mandato §2.5) como fila propia, sin alterar el árbol cerrado de diez secciones. Las otras seis siguen «No disponible».
// Versión: 0.4.0 (F05-06 M4 §3; F09 §12.105 CAP, P-CAP-01): «Cuentas» se añade JUNTO a «Preferencias financieras», tras «Plantillas», como entrada provisional de las capacidades de cuenta (destino final PAT-07-D › Más, §12.72; divergencia provisional de navegación registrada en F09). El árbol cerrado de diez secciones no cambia.
// Versión: 0.5.0 (F06 T4 · token BETA_LOCAL, mandato 4f0e40af… §2.3; dictamen AJ-TOK-02): fila técnica «Desconectar este iPhone» DEBAJO del árbol cerrado (no es una de sus diez secciones), solo si llega `onDesconectar`; pide confirmación en la propia pantalla antes de borrar la credencial del llavero y de la memoria. El árbol y las demás filas no cambian.
// Versión: 0.6.0 (F06 T6 · Apariencia, lámina SET-APA v0.2 A1; rama t6-apariencia, sin integrar): «Apariencia y personalización» pasa de «No disponible» a navegable si llega `onApariencia`; el resto del árbol no cambia.
// Versión: 0.6.1 (ADENDA_13 C; AJ-SET-APA-04): `tipo`/`importe`/`escalarTexto` se leen con useEscala() (escala del proveedor, no global); migración mecánica, sin cambio de tamaños.
// ============================================================

import { Ionicons } from '@expo/vector-icons';
import React from 'react';
import { Pressable, ScrollView, StyleSheet, Text, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { BotonTexto, CabeceraNavegacion, EstadoDato } from '../components/Basicos';
import { useEscala, useTema } from '../theme/tema';
import { espacio, TACTIL_MIN } from '../theme/tokens';

/** F09 §12.91.1 — árbol funcional cerrado de Ajustes, en su orden. */
export const SECCIONES_AJUSTES = [
  'Terceros',
  'Categorías',
  'Etiquetas',
  'Contextos',
  'Reglas y recurrencias',
  'Preferencias financieras',
  'Apariencia y personalización',
  'Preferencias de uso',
  'Datos y mantenimiento',
  'Cuenta y sistema',
] as const;

export function MasScreen(p: { onAjustes: () => void }) {
  const { tipo } = useEscala();
  const { c } = useTema();
  const inset = useSafeAreaInsets();
  return (
    <View testID="pantalla-mas" style={{ flex: 1, backgroundColor: c.background, paddingTop: inset.top + espacio.l }}>
      <Text accessibilityRole="header" style={[tipo.titleLarge, s.titulo, { color: c.textPrimary }]}>Más</Text>
      <FilaNavegable testID="mas-ajustes" icono="settings-outline" titulo="Ajustes" onPress={p.onAjustes} />
    </View>
  );
}

export function AjustesScreen(p: {
  onAtras: () => void;
  onCategorias: () => void;
  onPreferencias: () => void;
  onTerceros?: () => void;
  onContextos?: () => void;
  onPlantillas?: () => void;
  onCuentas?: () => void;
  /** SET-APA A1: Ajustes › Apariencia y personalización. */
  onApariencia?: () => void;
  /** Token BETA_LOCAL: borra la credencial de este iPhone (llavero y memoria). */
  onDesconectar?: () => void;
}) {
  const { tipo } = useEscala();
  const { c } = useTema();
  const [confirmando, setConfirmando] = React.useState(false);
  return (
    <View testID="pantalla-ajustes" style={{ flex: 1, backgroundColor: c.background }}>
      <CabeceraNavegacion titulo="Ajustes" atras={{ etiqueta: 'Más', onPress: p.onAtras }} testIDAtras="ajustes-atras" />
      <ScrollView>
        {SECCIONES_AJUSTES.map((sec) =>
          sec === 'Categorías' ? (
            <FilaNavegable key={sec} testID="ajustes-categorias" titulo={sec} onPress={p.onCategorias} />
          ) : sec === 'Preferencias financieras' ? (
            <React.Fragment key={sec}>
              <FilaNavegable testID="ajustes-preferencias" titulo={sec} onPress={p.onPreferencias} />
              {p.onPlantillas ? <FilaNavegable testID="ajustes-plantillas" titulo="Plantillas" onPress={p.onPlantillas} /> : null}
              {p.onCuentas ? <FilaNavegable testID="ajustes-cuentas" titulo="Cuentas" onPress={p.onCuentas} /> : null}
            </React.Fragment>
          ) : sec === 'Terceros' && p.onTerceros ? (
            <FilaNavegable key={sec} testID="ajustes-terceros" titulo={sec} onPress={p.onTerceros} />
          ) : sec === 'Apariencia y personalización' && p.onApariencia ? (
            <FilaNavegable key={sec} testID="ajustes-apariencia" titulo={sec} onPress={p.onApariencia} />
          ) : sec === 'Contextos' && p.onContextos ? (
            <FilaNavegable key={sec} testID="ajustes-contextos" titulo={sec} onPress={p.onContextos} />
          ) : (
            <View
              key={sec}
              testID={`ajustes-seccion-${sec}`}
              accessible
              accessibilityLabel={`${sec}. No disponible`}
              style={[s.fila, { borderBottomColor: c.separator }]}
            >
              <Text style={[tipo.body, { color: c.textSecondary, flex: 1 }]}>{sec}</Text>
              <EstadoDato estado="NO_DISPONIBLE" />
            </View>
          ),
        )}
        {p.onDesconectar ? (
          confirmando ? (
            <View testID="ajustes-desconectar-confirmacion" style={[s.confirmacion, { borderBottomColor: c.separator }]}>
              <Text style={[tipo.body, { color: c.textPrimary }]}>
                ¿Desconectar este iPhone de tu PC? Se borra el código de conexión de este iPhone y tendrás que volver a escribirlo.
              </Text>
              <View style={s.botones}>
                <BotonTexto testID="ajustes-desconectar-cancelar" titulo="Cancelar" onPress={() => setConfirmando(false)} />
                <BotonTexto testID="ajustes-desconectar-si" titulo="Desconectar" critico onPress={p.onDesconectar} />
              </View>
            </View>
          ) : (
            <FilaNavegable testID="ajustes-desconectar" titulo="Desconectar este iPhone" onPress={() => setConfirmando(true)} />
          )
        ) : null}
      </ScrollView>
    </View>
  );
}

function FilaNavegable(p: { testID: string; titulo: string; icono?: React.ComponentProps<typeof Ionicons>['name']; onPress: () => void }) {
  const { tipo } = useEscala();
  const { c } = useTema();
  return (
    <Pressable
      testID={p.testID}
      accessibilityRole="button"
      accessibilityLabel={p.titulo}
      onPress={p.onPress}
      style={({ pressed }) => [s.fila, { borderBottomColor: c.separator, opacity: pressed ? 0.7 : 1 }]}
    >
      {p.icono ? <Ionicons name={p.icono} size={20} color={c.textSecondary} /> : null}
      <Text style={[tipo.body, { color: c.textPrimary, flex: 1 }]}>{p.titulo}</Text>
      <Ionicons name="chevron-forward" size={18} color={c.textSecondary} />
    </Pressable>
  );
}

const s = StyleSheet.create({
  titulo: { paddingHorizontal: espacio.l, paddingBottom: espacio.m },
  fila: { flexDirection: 'row', alignItems: 'center', gap: espacio.m, minHeight: TACTIL_MIN + 8, paddingHorizontal: espacio.l, borderBottomWidth: StyleSheet.hairlineWidth },
  confirmacion: { gap: espacio.s, paddingHorizontal: espacio.l, paddingVertical: espacio.m, borderBottomWidth: StyleSheet.hairlineWidth },
  botones: { flexDirection: 'row', justifyContent: 'flex-end', gap: espacio.l },
});
