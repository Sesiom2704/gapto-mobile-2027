// ============================================================
// GAPTO MOBILE 2027
// Fichero: FianzasNoCompensables.tsx
// Ruta: mobile/src/components/FianzasNoCompensables.tsx
// Descripción: Bloque «Fianzas (no se compensan)» de los tres consumidores de «Pendiente con» (CONTENCION v0.1.3 §4; PE-V023-05): `PendienteConScreen`, `PendienteCompacto` y la ficha de tercero. Cada fila en su dirección («Le debes 600,00 € · fianza», «Te debe 450,00 € · depósito de fianza»), con su estado: SANA con su cifra; NO_FIABLE o saldo desconocido como «Pendiente sin calcular»; INCONSISTENTE como «Los datos de esta fianza no cuadran», sin cifra. Sin swipe, sin pulsación y sin acción. La nota «Las fianzas van aparte: no se compensan con lo demás.» va siempre con el bloque. Nunca suma ni compensa nada.
// Versión: 0.1.0 (F06 T5 E5 op 8 mínima, parte B, B7)
// ============================================================

import React from 'react';
import { StyleSheet, Text, View } from 'react-native';

import { textoNoCompensable, TEXTO_FIANZAS_APARTE, TEXTO_FIANZAS_TITULO, type PosicionNoCompensable } from '../domain/reparto';
import { useEscala, useTema } from '../theme/tema';
import { espacio } from '../theme/tokens';

export function FianzasNoCompensables(p: { filas: PosicionNoCompensable[]; testID: string; compacto?: boolean }) {
  const { tipo } = useEscala();
  const { c } = useTema();
  if (p.filas.length === 0) return null;
  return (
    <View testID={p.testID} style={s.bloque}>
      <Text style={[p.compacto ? tipo.caption : tipo.footnote, { color: c.textSecondary, fontWeight: '600' }]}>{TEXTO_FIANZAS_TITULO}</Text>
      {p.filas.map((x) => (
        <Text key={x.entidad_id} testID={`${p.testID}-${x.entidad_id}`} accessibilityLabel={textoNoCompensable(x)}
          style={[p.compacto ? tipo.footnote : tipo.body, { color: c.textPrimary }]}>
          {textoNoCompensable(x)}
        </Text>
      ))}
      <Text testID={`${p.testID}-nota`} style={[tipo.caption, { color: c.textSecondary }]}>{TEXTO_FIANZAS_APARTE}</Text>
    </View>
  );
}

const s = StyleSheet.create({
  bloque: { gap: espacio.xs },
});
