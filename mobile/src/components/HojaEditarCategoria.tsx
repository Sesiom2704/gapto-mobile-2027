// ============================================================
// GAPTO MOBILE 2027
// Fichero: HojaEditarCategoria.tsx
// Ruta: mobile/src/components/HojaEditarCategoria.tsx
// Descripción: «Editar categoría» de Ajustes › Categorías (F06 0912K CAT-CLAS; contrato v0.1 U-02/U-04; lámina v0.6 A6, A8,
//   A9, A10 y A11). Hoja con ✕: nombre, ubicación (el selector de hoy, solo elige: nada se envía hasta «Guardar»), ámbito en
//   3 botones, presupuesto por defecto en 2 botones VISIBLE pero bloqueado (09j-7), «Asociada a vivienda» con la casa
//   (no con ámbito Ingreso), «Guardar» y «Desactivar» (o, si está desactivada, «Reactivar» con la nota de A11). La hoja
//   no envía nada: entrega lo editado a la pantalla, que guarda por pasos (U-02) y le devuelve el guardado a medias (A9).
//   `HojaConfirmarAmbito` es la confirmación A8 con el uso leído ANTES de enviar.
// Versión: 0.1.0 (F06 0912K CAT-CLAS, implementación a riesgo; decisión 09w)
// Versión: 0.2.0 (F06 1217i B5-a CAT-CLAS, contrato B5 v0.5 O-B5-06 y O-B5-08, DB5-2 = a): se retira «Asociada a vivienda» de la hoja de edición
// Versión: 0.2.1 (F06 1217r2 INTEG2): el aviso de resultado se pinta sobre surfacePrimary (positiveText claro solo es legible sobre background o surfacePrimary, PT-04); antes partialSurface.
//   (el 4.º paso desaparece; la fila de la ficha CAT-VIV no cambia) y el «✓ …» del guardado a medias usa `positiveText` (PT-04) en lugar de textPrimary 600.
// Versión: 0.3.0 (F06 1220 UI2, 17y): `HojaConfirmarViviendaRama` (confirmación previa a marcar «Asociada a vivienda» = Sí en un padre con subcategorías).
// Versión: 0.4.0 (F06 1221 BOTON-A · decisiones 17bn y 17bo): los selectores de opciones de formulario usan el botón de opción A (`OpcionesBotonA`/`OpcionBotonA`); etiquetas «parcial» solo con color donde aplica.
// ============================================================

import { Ionicons } from '@expo/vector-icons';
import React, { useState } from 'react';
import { Pressable, StyleSheet, Text, TextInput, View } from 'react-native';

import type { Ambito, CategoriaNodo } from '../domain/categoria';
import type { CamposEdicion } from '../domain/edicionSecuencial';
import { useEscala, useTema } from '../theme/tema';
import { espacio, radio, TACTIL_MIN } from '../theme/tokens';
import { BotonCritico, BotonPrimario } from './Basicos';
import { OpcionesBotonA } from './OpcionesBotonA';
import { Hoja } from './HojasCategoria';

export const TEXTO_VIVIENDA_SI = 'Sí, asociada a viviendas';
export const TEXTO_VIVIENDA_NO = 'No, sin asociación a viviendas';
const ETIQUETA_AMBITO: Record<Ambito, string> = { GASTO: 'Gasto', INGRESO: 'Ingreso', AMBOS: 'Ambos' };

/** A11: reactivar solo esta; sin cascada; la cadena de grupos tiene que estar activa. */
export const textoReactivarSolo = (nombre: string) =>
  `Se reactiva solo «${nombre}»; sus subcategorías siguen como estén. Para reactivar una subcategoría, su grupo tiene que estar activo.`;

export type EdicionCategoria = Required<Pick<CamposEdicion, 'parent_id' | 'nombre'>> & { ambito: Ambito };

export function HojaEditarCategoria(p: {
  nodo: CategoriaNodo;
  /** Ruta de la ubicación elegida («Arriba del todo» en la raíz). */
  rutaDe: (parentId: string | null) => string;
  /** Ubicación elegida en el selector (la pantalla lo abre y la devuelve aquí). */
  ubicacion: string | null;
  onAbrirUbicacion: () => void;
  guardando: boolean;
  /** A9: lo aplicado y lo pendiente del último guardado a medias. */
  resultado: { hecho: string | null; pendiente: string } | null;
  onGuardar: (editado: EdicionCategoria) => void;
  onDesactivar: () => void;
  onReactivar: () => void;
  onCerrar: () => void;
}) {
  const { tipo } = useEscala();
  const { c } = useTema();
  const n = p.nodo;
  const [nombre, setNombre] = useState(n.nombre);
  const [ambito, setAmbito] = useState<Ambito>(n.ambito);
  const editado: EdicionCategoria = { parent_id: p.ubicacion, nombre: nombre.trim(), ambito };
  const sinCambios = editado.parent_id === n.parent_id && editado.nombre === n.nombre && editado.ambito === n.ambito;
  return (
    <Hoja titulo="Editar categoría" testID="hoja-editar" onCerrar={p.onCerrar} etiquetaCerrar="Cerrar sin guardar">
      {p.resultado ? (
        <View testID="editar-resultado" accessibilityRole="alert" style={[s.aviso, { backgroundColor: c.surfacePrimary }]}>
          {p.resultado.hecho ? <Text testID="editar-resultado-hecho" style={[tipo.subheadline, { color: c.positiveText, fontWeight: '600' }]}>{p.resultado.hecho}</Text> : null}
          <Text testID="editar-resultado-pendiente" style={[tipo.subheadline, { color: c.textPrimary }]}>{p.resultado.pendiente}</Text>
        </View>
      ) : null}
      <Text style={[tipo.footnote, s.rotulo, { color: c.textSecondary }]}>Nombre</Text>
      <TextInput
        testID="editar-nombre"
        accessibilityLabel="Nombre"
        value={nombre}
        onChangeText={setNombre}
        editable={!p.guardando}
        maxLength={200}
        style={[tipo.body, s.input, { color: c.textPrimary, backgroundColor: c.surfacePrimary, borderColor: c.borderStandard }]}
      />
      <Text style={[tipo.footnote, s.rotulo, { color: c.textSecondary }]}>Ubicación</Text>
      <Pressable testID="editar-ubicacion" accessibilityRole="button" disabled={p.guardando || !n.enabled} onPress={p.onAbrirUbicacion}
        style={[s.elegir, { backgroundColor: c.surfacePrimary, borderColor: c.borderStandard }]}>
        <Text testID="editar-ubicacion-valor" style={[tipo.body, { color: c.textPrimary, flex: 1 }]}>
          {p.ubicacion === null ? 'Arriba del todo' : `Dentro de ${p.rutaDe(p.ubicacion)}`}
        </Text>
        {n.enabled ? <Ionicons name="chevron-forward" size={18} color={c.textSecondary} /> : null}
      </Pressable>
      {n.enabled ? (
        <>
          <Text style={[tipo.footnote, s.rotulo, { color: c.textSecondary }]}>Ámbito</Text>
          <OpcionesBotonA<Ambito>
            testIDBase="editar-ambito"
            etiquetaGrupo="Ámbito"
            opciones={(['GASTO', 'INGRESO', 'AMBOS'] as Ambito[]).map((v) => ({ valor: v, etiqueta: ETIQUETA_AMBITO[v] }))}
            valor={ambito}
            onCambiar={(v) => { if (!p.guardando) setAmbito(v); }}
          />
          <Text style={[tipo.footnote, s.rotulo, { color: c.textSecondary }]}>¿Cuenta para el presupuesto por defecto? (no se puede cambiar)</Text>
          <View testID="editar-presupuesto" pointerEvents="none" accessibilityState={{ disabled: true }} style={{ opacity: 0.5 }}>
            <OpcionesBotonA<boolean>
              testIDBase="editar-presupuesto"
              etiquetaGrupo="¿Cuenta para el presupuesto por defecto? No se puede cambiar"
              opciones={[{ valor: true, etiqueta: 'Sí' }, { valor: false, etiqueta: 'No' }]}
              valor={n.presupuestable_default}
              onCambiar={() => undefined}
            />
          </View>
          <BotonPrimario testID="editar-guardar" titulo="Guardar" cargando={p.guardando} deshabilitado={p.guardando || sinCambios || editado.nombre === ''}
            onPress={() => p.onGuardar(editado)} />
          <BotonCritico testID="editar-desactivar" titulo="Desactivar" deshabilitado={p.guardando} onPress={p.onDesactivar} />
        </>
      ) : (
        <>
          <BotonPrimario testID="editar-guardar" titulo="Guardar" cargando={p.guardando} deshabilitado={p.guardando || sinCambios || editado.nombre === ''}
            onPress={() => p.onGuardar(editado)} />
          <BotonPrimario testID="editar-reactivar" titulo="Reactivar" cargando={p.guardando} deshabilitado={p.guardando} onPress={p.onReactivar} />
          <Text testID="editar-reactivar-nota" style={[tipo.footnote, { color: c.textSecondary }]}>{textoReactivarSolo(n.nombre)}</Text>
        </>
      )}
    </Hoja>
  );
}

/** A8: «Ahora la usan 14 gastos. Al pasar a «Ambos» también podrás usarla en ingresos. Lo ya registrado no cambia.» */
export function textoUsoAmbito(efectos: Record<string, number>, desde: Ambito, hacia: Ambito): string {
  const partes = Object.entries(efectos).filter(([, v]) => v > 0).map(([k, v]) => {
    if (k === 'GASTO') return `${v} ${v === 1 ? 'gasto' : 'gastos'}`;
    if (k === 'INGRESO') return `${v} ${v === 1 ? 'ingreso' : 'ingresos'}`;
    return `${v} ${v === 1 ? 'registro' : 'registros'} (${k.toLowerCase()})`;
  });
  const uso = partes.length === 0 ? 'Ahora no la usa ningún registro.'
    : `Ahora la usan ${partes.length === 1 ? partes[0] : `${partes.slice(0, -1).join(', ')} y ${partes[partes.length - 1]}`}.`;
  const efecto = hacia === 'AMBOS'
    ? `Al pasar a «Ambos» también podrás usarla en ${desde === 'INGRESO' ? 'gastos' : 'ingresos'}.`
    : `Al pasar a «${ETIQUETA_AMBITO[hacia]}» solo podrás usarla en ${hacia === 'GASTO' ? 'gastos' : 'ingresos'}.`;
  return `${uso} ${efecto} Lo ya registrado no cambia.`;
}

export function HojaConfirmarAmbito(p: {
  desde: Ambito; hacia: Ambito; efectos: Record<string, number>; usoCambiado: boolean; guardando: boolean;
  onConfirmar: () => void; onCerrar: () => void;
}) {
  const { tipo } = useEscala();
  const { c } = useTema();
  return (
    <Hoja titulo={`Cambiar a «${ETIQUETA_AMBITO[p.hacia]}»`} testID="hoja-confirmar-ambito" onCerrar={p.onCerrar}>
      {p.usoCambiado ? <Text testID="ambito-uso-cambiado" style={[tipo.subheadline, { color: c.warningText }]}>El uso ha cambiado. Revísalo y confirma de nuevo.</Text> : null}
      <Text testID="ambito-uso-texto" style={[tipo.body, { color: c.textPrimary }]}>{textoUsoAmbito(p.efectos, p.desde, p.hacia)}</Text>
      <BotonPrimario testID="ambito-confirmar" titulo="Confirmar y guardar" cargando={p.guardando} deshabilitado={p.guardando} onPress={p.onConfirmar} />
    </Hoja>
  );
}

/** 17y: confirmación previa a marcar «Asociada a vivienda» = Sí en un padre con subcategorías (cascada atómica). */
export function HojaConfirmarViviendaRama(p: { nombre: string; n: number; guardando: boolean; onConfirmar: () => void; onCerrar: () => void }) {
  const { tipo } = useEscala();
  const { c } = useTema();
  return (
    <Hoja titulo={`Asociar «${p.nombre}» a vivienda`} testID="hoja-vivienda-rama" onCerrar={p.onCerrar}>
      <Text testID="vivienda-rama-texto" style={[tipo.body, { color: c.textPrimary }]}>
        {`Se marcarán también las subcategorías (${p.n}) como asociadas a vivienda, todas o ninguna. Las de ingreso no se marcan. Lo ya registrado no cambia.`}
      </Text>
      <BotonPrimario testID="vivienda-rama-confirmar" titulo="Confirmar y marcar" cargando={p.guardando} deshabilitado={p.guardando} onPress={p.onConfirmar} />
    </Hoja>
  );
}

const s = StyleSheet.create({
  rotulo: { fontWeight: '600', marginBottom: -espacio.s },
  input: { borderWidth: 1, borderRadius: radio.s, paddingHorizontal: espacio.m, minHeight: TACTIL_MIN + 4 },
  elegir: { flexDirection: 'row', alignItems: 'center', gap: espacio.m, borderWidth: 1, borderRadius: radio.s, paddingHorizontal: espacio.m, minHeight: TACTIL_MIN + 4 },
  aviso: { gap: espacio.xs, borderRadius: radio.m, padding: espacio.m },
});
