// ============================================================
// GAPTO MOBILE 2027
// Fichero: HojasCategoria.tsx
// Ruta: mobile/src/components/HojasCategoria.tsx
// Descripción: Hojas inferiores de las acciones EDIT-* de Ajustes › Categorías (F09 §12.97.4; lámina SET-CAT v1.0 S04 «Cambiar ámbito», S05 «Desactivar con subcategorías»; mandato F05-01 S6-WIRE+UI §5). Solo presentación: no llaman al cliente; la pantalla decide el comando y trata los rechazos. Renombrar (con la microcopy de que corrige la etiqueta también en la historia y el error de colisión junto al nombre), Cambiar ámbito (uso por naturaleza visible antes de confirmar; si el servidor devuelve un uso distinto, la hoja muestra el nuevo y pide confirmar otra vez), Desactivar (con subcategorías activas: «Desactivar también sus N subcategorías» o Cancelar; sin ellas, confirmación simple) y Reactivar (sin cascada). Velo con tokens y opacidad (sin rgba). Consume solo tokens semánticos.
// Versión: 0.1.0 (F05-01 S6-WIRE+UI (este mandato))
// Versión: 0.2.0 (F05-01 S7-MAG UI): `Hoja`, `Aviso` y `BotonCritico` se exportan para reutilizarlos en las hojas de magnitudes (HojasMagnitud.tsx); sin cambios de presentación.
// Versión: 0.2.1 (F06-M1 Tokens, V1 con anillo (F06-D003; dictamen PT-01..PT-12 del 2026-11-05)): el texto y los iconos con significado usan los tokens de rol (`accentText`, `criticalText`, `positiveText`, `warningText`); los rellenos semánticos siguen solo como relleno, borde o fondo.
// Versión: 0.3.0 (F06 T6 · S1 piezas comunes; F09 0.55 §12.107.1 punto 9, AJ-UX2-10): `BotonCritico` se mueve a `Basicos.tsx` y se reexporta desde aquí; sin cambio visual ni de comportamiento.
// Versión: 0.4.0 (F06 T6 · cola del 27-11, 8b; prueba 11 del iPhone del 27-11): `Hoja` admite `onCerrar` opcional: con él, la cabecera lleva «✕» (cerrar sin aplicar) y tocar fuera de la hoja también la cierra. Sin `onCerrar`, la hoja es la de siempre (sin ✕ y sin cierre al tocar fuera). No hay gesto de arrastrar: la hoja no usa librería de gestos.
// Versión: 0.5.0 (F06 T6 · 8b, W1′ de ADENDA_06; checklist B, B4/B5 estándar de hojas): «Cambiar ámbito» se cierra con «✕» y tocando fuera, sin cambiar.
// Versión: 0.5.1 (ADENDA_13 C; AJ-SET-APA-04): `tipo`/`importe`/`escalarTexto` se leen con useEscala() (escala del proveedor, no global); migración mecánica, sin cambio de tamaños.
// Versión: 0.6.0 (F06 UXF N3 D3–D5, CONTRATO_N3_D3_D5_v0.4 (d3d0d3cf…2a5a) + ADENDA_CONTRATO_N3_v0.4-A (fcdba7cd…d61b); rama t6-n3-d3d5, sin integrar): D3: `Hoja` admite `etiquetaCerrar` opcional (por defecto «Cerrar sin aplicar», la de W1′) y, con `onCerrar`, `onAccessibilityEscape` en la vista modal con el mismo callback. Renombrar, Desactivar (las dos variantes) y Reactivar reciben `onCerrar` = `onCancelar` (el callback exacto de su «Cancelar»); se retiran «Cancelar» de esas hojas y de «Cambiar ámbito». Sin guardas nuevas ni retiradas.
// Versión: 0.7.0 (F06 0912K CAT-CLAS, lámina v0.6 A10; 09o-1): con subcategorías activas, la hoja dice el recuento de ahora y que se desactivan «todas las que haya al confirmar»; botón «Desactivar también todas sus subcategorías activas». Mismo modo RAMA y mismas vías de cierre.
// Versión: 0.8.0 (F06 1221 BOTON-A · decisiones 17bn y 17bo): los selectores de opciones de formulario usan el botón de opción A (`OpcionesBotonA`/`OpcionBotonA`); etiquetas «parcial» solo con color donde aplica.
// ============================================================

import { Ionicons } from '@expo/vector-icons';
import React, { useState } from 'react';
import { KeyboardAvoidingView, Platform, Pressable, StyleSheet, Text, TextInput, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { Ambito, CategoriaNodo } from '../domain/categoria';
import { useEscala, useTema } from '../theme/tema';
import { espacio, radio } from '../theme/tokens';
import { BotonCritico, BotonPrimario, Velo } from './Basicos';
import { OpcionesBotonA } from './OpcionesBotonA';
import { BotonSecundario } from './SelectorCategorias';

export const MICROCOPY_RENOMBRAR =
  'Corrige la etiqueta también en la historia. Si cambia el significado, crea una categoría nueva y desactiva esta.';
export const MICROCOPY_DESACTIVAR = 'Sigue en la historia y deja de poder elegirse.';
export const MICROCOPY_AMBITO = 'El cambio no modifica lo ya registrado; solo afecta a lo que registres a partir de ahora.';

const ETIQUETA: Record<Ambito, string> = { GASTO: 'Gasto', INGRESO: 'Ingreso', AMBOS: 'Ambos' };
const NATURALEZA: Record<string, string> = { GASTO: 'Gastos', INGRESO: 'Ingresos' };

/** Enumeración natural: «A», «A y B», «A, B y C». */
export function enumerar(nombres: string[]): string {
  if (nombres.length <= 1) return nombres.join('');
  return `${nombres.slice(0, -1).join(', ')} y ${nombres[nombres.length - 1]}`;
}

export function Hoja(p: { titulo: string; testID: string; children: React.ReactNode; onCerrar?: () => void; etiquetaCerrar?: string }) {
  const { tipo } = useEscala();
  // N3 D3 (AJ-N3-03): etiqueta veraz del ✕ y del velo; por defecto la de W1′.
  const etiqueta = p.etiquetaCerrar ?? 'Cerrar sin aplicar';
  const { c } = useTema();
  const inset = useSafeAreaInsets();
  return (
    <View style={StyleSheet.absoluteFill}>
      <Velo />
      <KeyboardAvoidingView behavior={Platform.OS === 'ios' ? 'padding' : undefined} style={s.contenedor}>
        {p.onCerrar ? (
          <Pressable testID={`${p.testID}-fuera`} accessibilityRole="button" accessibilityLabel={etiqueta} onPress={p.onCerrar} style={StyleSheet.absoluteFill} />
        ) : null}
        <View
          testID={p.testID}
          accessibilityViewIsModal
          onAccessibilityEscape={p.onCerrar}
          style={[s.hoja, { backgroundColor: c.background, paddingBottom: inset.bottom + espacio.l }]}
        >
          <View style={[s.asa, { backgroundColor: c.borderStandard }]} />
          {p.onCerrar ? (
            <View style={s.cabecera}>
              <Text accessibilityRole="header" style={[tipo.titleSmall, { color: c.textPrimary, flex: 1 }]}>{p.titulo}</Text>
              <Pressable testID={`${p.testID}-cerrar`} accessibilityRole="button" accessibilityLabel={etiqueta} hitSlop={12} onPress={p.onCerrar}>
                <Ionicons name="close" size={24} color={c.textSecondary} />
              </Pressable>
            </View>
          ) : (
            <Text accessibilityRole="header" style={[tipo.titleSmall, { color: c.textPrimary }]}>{p.titulo}</Text>
          )}
          {p.children}
        </View>
      </KeyboardAvoidingView>
    </View>
  );
}

export function Aviso(p: { texto: string; testID: string }) {
  const { tipo } = useEscala();
  const { c } = useTema();
  return (
    <View testID={p.testID} accessibilityRole="alert" style={[s.aviso, { backgroundColor: c.partialSurface }]}>
      <Ionicons name="alert-circle-outline" size={18} color={c.warningText} />
      <Text style={[tipo.subheadline, { color: c.textPrimary, flexShrink: 1 }]}>{p.texto}</Text>
    </View>
  );
}

// ------------------------------------------------------------------ Renombrar
export function HojaRenombrar(p: {
  nodo: CategoriaNodo;
  guardando: boolean;
  errorNombre: string | null;
  onLimpiarError: () => void;
  onGuardar: (nombre: string) => void;
  onCancelar: () => void;
}) {
  const { tipo } = useEscala();
  const { c } = useTema();
  const [nombre, setNombre] = useState(p.nodo.nombre);
  const limpio = nombre.trim();
  const sinCambio = limpio === p.nodo.nombre;
  return (
    <Hoja titulo={`Renombrar ${p.nodo.nombre}`} testID="hoja-renombrar" onCerrar={p.onCancelar}>
      <TextInput
        testID="renombrar-nombre"
        accessibilityLabel="Nuevo nombre"
        value={nombre}
        onChangeText={(t) => { setNombre(t); p.onLimpiarError(); }}
        editable={!p.guardando}
        maxLength={200}
        style={[tipo.body, s.input, { color: c.textPrimary, backgroundColor: c.surfacePrimary, borderColor: p.errorNombre ? c.critical : c.borderStandard }]}
      />
      {p.errorNombre ? (
        <Text testID="renombrar-error" accessibilityRole="alert" style={[tipo.footnote, { color: c.criticalText }]}>{p.errorNombre}</Text>
      ) : null}
      <Text testID="renombrar-microcopy" style={[tipo.footnote, { color: c.textSecondary }]}>{MICROCOPY_RENOMBRAR}</Text>
      <BotonPrimario
        testID="renombrar-guardar"
        titulo="Guardar nombre"
        cargando={p.guardando}
        deshabilitado={limpio === '' || sinCambio || p.guardando}
        onPress={() => p.onGuardar(limpio)}
      />
    </Hoja>
  );
}

// ------------------------------------------------------------------ Cambiar ámbito
export type UsoCarga = { fase: 'CARGANDO' } | { fase: 'ERROR' } | { fase: 'OK'; efectos: Record<string, number> };

export function HojaAmbito(p: {
  nodo: CategoriaNodo;
  uso: UsoCarga;
  /** El servidor devolvió un uso distinto del confirmado: se muestra el nuevo y se pide confirmar otra vez. */
  usoCambiado: boolean;
  guardando: boolean;
  onReintentarUso: () => void;
  onConfirmar: (ambito: Ambito) => void;
  onCancelar: () => void;
}) {
  const { tipo } = useEscala();
  const { c } = useTema();
  const [ambito, setAmbito] = useState<Ambito>(p.nodo.ambito);
  const efectos = p.uso.fase === 'OK' ? p.uso.efectos : null;
  const naturalezas = efectos
    ? [...new Set(['GASTO', 'INGRESO', ...Object.keys(efectos)])]
    : [];
  return (
    <Hoja titulo={`Cambiar ámbito de ${p.nodo.nombre}`} testID="hoja-ambito" onCerrar={p.onCancelar}>
      <Text style={[tipo.footnote, { color: c.textSecondary }]}>Nuevo ámbito</Text>
      <OpcionesBotonA<Ambito>
        testIDBase="ambito-nuevo"
        etiquetaGrupo="Nuevo ámbito"
        opciones={(['GASTO', 'INGRESO', 'AMBOS'] as Ambito[]).map((v) => ({ valor: v, etiqueta: ETIQUETA[v] }))}
        valor={ambito}
        onCambiar={setAmbito}
      />
      {p.usoCambiado ? <Aviso testID="ambito-uso-cambiado" texto="El uso de la categoría ha cambiado. Revísalo y confirma de nuevo." /> : null}
      {p.uso.fase === 'CARGANDO' ? <Text testID="ambito-uso-cargando" style={[tipo.subheadline, { color: c.textSecondary }]}>Cargando el uso…</Text> : null}
      {p.uso.fase === 'ERROR' ? (
        <View style={{ gap: espacio.s }}>
          <Aviso testID="ambito-uso-error" texto="No hemos podido consultar el uso de esta categoría." />
          <BotonSecundario testID="ambito-uso-reintentar" titulo="Reintentar" onPress={p.onReintentarUso} />
        </View>
      ) : null}
      {efectos ? (
        <View testID="ambito-uso">
          <Text style={[tipo.footnote, { color: c.textSecondary, marginBottom: espacio.xs }]}>Uso actual de esta categoría:</Text>
          {naturalezas.map((k) => (
            <View key={k} testID={`ambito-uso-${k}`} accessible accessibilityLabel={`${NATURALEZA[k] ?? k}: ${efectos[k] ?? 0}`} style={[s.filaUso, { borderBottomColor: c.separator }]}>
              <Text style={[tipo.body, { color: c.textPrimary, flex: 1 }]}>{NATURALEZA[k] ?? k}</Text>
              <Text style={[tipo.body, { color: c.textPrimary }]}>{efectos[k] ?? 0}</Text>
            </View>
          ))}
        </View>
      ) : null}
      <Text style={[tipo.footnote, { color: c.textSecondary }]}>{MICROCOPY_AMBITO}</Text>
      <BotonPrimario
        testID="ambito-confirmar"
        titulo={`Cambiar a ${ETIQUETA[ambito]}`}
        cargando={p.guardando}
        deshabilitado={!efectos || ambito === p.nodo.ambito || p.guardando}
        onPress={() => p.onConfirmar(ambito)}
      />
    </Hoja>
  );
}

// ------------------------------------------------------------------ Desactivar
/** A10 (09o-1): el recuento es el de ahora; el servidor desactiva todas las que haya al confirmar. */
export const textoDesactivarRama = (n: number) =>
  `Dentro hay subcategorías activas (ahora ${n}). Se desactivan también todas las que haya al confirmar. Lo ya registrado no cambia. No se borra nada y se puede reactivar.`;
export function HojaDesactivar(p: {
  nodo: CategoriaNodo;
  /** Subcategorías activas (todo el subárbol), calculadas en el cliente desde el árbol cargado. */
  activas: CategoriaNodo[];
  guardando: boolean;
  onDesactivar: (modo: 'RAMA' | 'SOLO_SI_SIN_HIJOS_ACTIVOS') => void;
  onCancelar: () => void;
}) {
  const { tipo } = useEscala();
  const { c } = useTema();
  const n = p.activas.length;
  if (n > 0) {
    return (
      <Hoja titulo={`Desactivar ${p.nodo.nombre}`} testID="hoja-desactivar" onCerrar={p.onCancelar}>
        <Text testID="desactivar-subcategorias" style={[tipo.body, { color: c.textPrimary }]}>
          {textoDesactivarRama(n)}
        </Text>
        <BotonCritico
          testID="desactivar-rama"
          titulo="Desactivar también todas sus subcategorías activas"
          deshabilitado={p.guardando}
          onPress={() => p.onDesactivar('RAMA')}
        />
      </Hoja>
    );
  }
  return (
    <Hoja titulo={`Desactivar ${p.nodo.nombre}`} testID="hoja-desactivar" onCerrar={p.onCancelar}>
      <Text testID="desactivar-microcopy" style={[tipo.body, { color: c.textPrimary }]}>{MICROCOPY_DESACTIVAR}</Text>
      <BotonCritico testID="desactivar-confirmar" titulo="Desactivar" deshabilitado={p.guardando} onPress={() => p.onDesactivar('SOLO_SI_SIN_HIJOS_ACTIVOS')} />
    </Hoja>
  );
}

// ------------------------------------------------------------------ Reactivar
export function HojaReactivar(p: { nodo: CategoriaNodo; inactivas: number; guardando: boolean; onReactivar: () => void; onCancelar: () => void }) {
  const { tipo } = useEscala();
  const { c } = useTema();
  return (
    <Hoja titulo={`Reactivar ${p.nodo.nombre}`} testID="hoja-reactivar" onCerrar={p.onCancelar}>
      <Text style={[tipo.body, { color: c.textPrimary }]}>Volverá a poder elegirse.</Text>
      {p.inactivas > 0 ? (
        <Text testID="reactivar-sin-cascada" style={[tipo.footnote, { color: c.textSecondary }]}>
          {p.inactivas === 1
            ? 'Su subcategoría desactivada seguirá desactivada; puedes reactivarla después.'
            : `Sus ${p.inactivas} subcategorías desactivadas seguirán desactivadas; puedes reactivarlas después una a una.`}
        </Text>
      ) : null}
      <BotonPrimario testID="reactivar-confirmar" titulo="Reactivar" cargando={p.guardando} deshabilitado={p.guardando} onPress={p.onReactivar} />
    </Hoja>
  );
}

const s = StyleSheet.create({
  contenedor: { flex: 1, justifyContent: 'flex-end' },
  hoja: { borderTopLeftRadius: radio.l, borderTopRightRadius: radio.l, paddingHorizontal: espacio.l, paddingTop: espacio.s, gap: espacio.m },
  cabecera: { flexDirection: 'row', alignItems: 'center', gap: espacio.s },
  asa: { alignSelf: 'center', width: 36, height: 4, borderRadius: 2, marginBottom: espacio.xs },
  input: { borderWidth: 1, borderRadius: radio.m, paddingHorizontal: espacio.m, minHeight: 48 },
  aviso: { flexDirection: 'row', alignItems: 'flex-start', gap: espacio.s, borderRadius: radio.m, padding: espacio.m },
  filaUso: { flexDirection: 'row', alignItems: 'center', minHeight: 40, borderBottomWidth: StyleSheet.hairlineWidth },
});

// F06 T6 · S1: el botón crítico vive en Basicos.tsx; se reexporta para no cambiar los imports existentes.
export { BotonCritico };
