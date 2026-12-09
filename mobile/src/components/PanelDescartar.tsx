// ============================================================
// GAPTO MOBILE 2027
// Fichero: PanelDescartar.tsx
// Ruta: mobile/src/components/PanelDescartar.tsx
// Descripción: Panel de descarte con el formato de Nuevo gasto e ingreso (decisión de Moisés del checklist B, 27-11, B12;
//   ADENDA_06 W1′): aviso con fondo `partialSurface`, el texto «¿Descartar <objeto>? Los datos introducidos se perderán.» y
//   dos botones de texto, «Seguir aquí» y «Salir» (crítico). Se extrae SIN cambios de aspecto ni de comportamiento del
//   panel propio de RegistroGastoScreen (mismos estilos y testIDs por defecto: `confirmar-salida`, `seguir`, `descartar`).
//   `PanelDescartarSuperior` lo coloca arriba, bajo la barra de estado, por encima del contenido: con el teclado abierto,
//   sus botones se ven siempre (además, `usarCambiosSinGuardar` cierra el teclado al abrirlo).
// Versión: 0.1.0 (F06 T6 · 8b, W1′ de ADENDA_06_COLA_FINDE_20261127)
// Versión: 0.1.1 (ADENDA_13 C; AJ-SET-APA-04): `tipo`/`importe`/`escalarTexto` se leen con useEscala() (escala del proveedor, no global); migración mecánica, sin cambio de tamaños.
// ============================================================

import React from 'react';
import { StyleSheet, Text, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { useEscala, useTema } from '../theme/tema';
import { espacio, radio } from '../theme/tokens';
import { BotonTexto } from './Basicos';

export const SUFIJO_DESCARTAR = 'Los datos introducidos se perderán.';

/** «¿Descartar <objeto>? Los datos introducidos se perderán.» */
export function textoDescartar(objeto: string): string {
  return `¿Descartar ${objeto}? ${SUFIJO_DESCARTAR}`;
}

export function PanelDescartar(p: {
  texto: string;
  onSeguir: () => void;
  onSalir: () => void;
  testID?: string;
  testIDSeguir?: string;
  testIDSalir?: string;
}) {
  const { tipo } = useEscala();
  const { c } = useTema();
  return (
    <View testID={p.testID ?? 'confirmar-salida'} style={[s.aviso, { backgroundColor: c.partialSurface }]}>
      <Text style={[tipo.subheadline, { color: c.textPrimary }]}>{p.texto}</Text>
      <View style={s.filaBotones}>
        <BotonTexto testID={p.testIDSeguir ?? 'seguir'} titulo="Seguir aquí" onPress={p.onSeguir} />
        <BotonTexto testID={p.testIDSalir ?? 'descartar'} titulo="Salir" critico onPress={p.onSalir} />
      </View>
    </View>
  );
}

/** El mismo panel, anclado arriba (bajo la barra de estado) y por encima del contenido de la pantalla. */
export function PanelDescartarSuperior(p: { texto: string; onSeguir: () => void; onSalir: () => void }) {
  const { c } = useTema();
  const inset = useSafeAreaInsets();
  return (
    <View testID="descartar-cambios" pointerEvents="box-none"
      style={[s.capa, { paddingTop: inset.top + espacio.s, backgroundColor: c.background }]}>
      <PanelDescartar texto={p.texto} onSeguir={p.onSeguir} onSalir={p.onSalir}
        testIDSeguir="descartar-cambios-seguir" testIDSalir="descartar-cambios-descartar" />
    </View>
  );
}

const s = StyleSheet.create({
  // Estilos idénticos a `aviso` y `filaBotones` de RegistroGastoScreen (formato de gasto e ingreso).
  aviso: { borderRadius: radio.m, padding: espacio.m, gap: espacio.s },
  filaBotones: { flexDirection: 'row', justifyContent: 'flex-end', gap: espacio.l },
  capa: { position: 'absolute', top: 0, left: 0, right: 0, zIndex: 30, elevation: 30, paddingHorizontal: espacio.l, paddingBottom: espacio.s },
});
