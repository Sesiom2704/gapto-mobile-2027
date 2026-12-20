// ============================================================
// GAPTO MOBILE 2027
// Fichero: InventarioAlmacenDev.tsx
// Ruta: mobile/src/dev/InventarioAlmacenDev.tsx
// Descripción: T-B4INV-01 [F06-26, F06-27]: entrada SOLO de desarrollo del inventario de solo lectura del almacén (`inventarioAlmacen.ts`). Un botón discreto («INV») abajo a la izquierda abre un panel con el texto del inventario (solo contadores y booleanos), seleccionable para copiarlo (pulsación larga). Fuera de `__DEV__` (o con `dev={false}`) no renderiza nada y no lee nada. El lector que se le pasa al inventario expone SOLO `getAllKeys` y `getItem` de AsyncStorage: no hay `setItem`, `removeItem` ni `multiRemove` al alcance, y no hace ninguna llamada de red. Se lee al abrir y al pulsar «Releer».
// Versión: 0.1.0 (F06 1219 T-B4INV-01 [F06-26, F06-27])
// ============================================================

import AsyncStorage from '@react-native-async-storage/async-storage';
import React, { useCallback, useState } from 'react';
import { Pressable, ScrollView, Text, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { useEscala, useTema } from '../theme/tema';
import { espacio, radio } from '../theme/tokens';
import { inventariar, textoInventario, type LectorSoloLectura } from './inventarioAlmacen';

/** El único acceso al almacén real: solo lectura. */
export const lectorAsyncStorage: LectorSoloLectura = {
  getAllKeys: () => AsyncStorage.getAllKeys(),
  getItem: (k) => AsyncStorage.getItem(k),
};

export function InventarioAlmacenDev(p: { dev?: boolean; lector?: LectorSoloLectura }) {
  const dev = p.dev ?? __DEV__;
  const lector = p.lector ?? lectorAsyncStorage;
  const { c } = useTema();
  const { tipo } = useEscala();
  const inset = useSafeAreaInsets();
  const [abierto, setAbierto] = useState(false);
  const [texto, setTexto] = useState('');

  const leer = useCallback(async () => {
    setTexto('Leyendo…');
    try {
      setTexto(textoInventario(await inventariar(lector)));
    } catch {
      setTexto('ERROR: el inventario no se pudo generar.');
    }
  }, [lector]);

  if (!dev) return null;

  if (!abierto) {
    return (
      <Pressable
        testID="inv-abrir"
        accessibilityRole="button"
        accessibilityLabel="Inventario del almacén (desarrollo)"
        onPress={() => { setAbierto(true); void leer(); }}
        style={{ position: 'absolute', left: espacio.s, bottom: inset.bottom + 72, paddingHorizontal: espacio.m, paddingVertical: espacio.s, borderRadius: radio.pill, backgroundColor: c.surfacePrimary, borderWidth: 1, borderColor: c.borderStandard }}
      >
        <Text style={[tipo.caption, { color: c.textSecondary }]}>INV</Text>
      </Pressable>
    );
  }
  return (
    <View testID="inv-panel" style={{ position: 'absolute', top: 0, left: 0, right: 0, bottom: 0, backgroundColor: c.background, paddingTop: inset.top + espacio.l, paddingHorizontal: espacio.l, gap: espacio.m }}>
      <Text accessibilityRole="header" style={[tipo.titleLarge, { color: c.textPrimary }]}>Inventario del almacén (solo lectura)</Text>
      <ScrollView style={{ flex: 1 }}>
        <Text testID="inv-texto" selectable style={[tipo.footnote, { color: c.textPrimary, fontFamily: 'Courier' }]}>{texto}</Text>
      </ScrollView>
      <View style={{ flexDirection: 'row', gap: espacio.m, paddingBottom: inset.bottom + espacio.l }}>
        <Pressable testID="inv-releer" accessibilityRole="button" onPress={() => void leer()}>
          <Text style={[tipo.bodyEmphasis, { color: c.accentText }]}>Releer</Text>
        </Pressable>
        <Pressable testID="inv-cerrar" accessibilityRole="button" onPress={() => setAbierto(false)}>
          <Text style={[tipo.bodyEmphasis, { color: c.accentText }]}>Cerrar</Text>
        </Pressable>
      </View>
    </View>
  );
}
