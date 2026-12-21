// ============================================================
// GAPTO MOBILE 2027
// Fichero: HojasMagnitud.tsx
// Ruta: mobile/src/components/HojasMagnitud.tsx
// Descripción: Hojas y piezas de presentación de las magnitudes de una categoría (F09 §12.97.10; lámina SET-MAG v0.1; F05-D020). Solo presentación: no llaman al cliente; el controlador (MagnitudesCategoria.tsx) decide el comando y trata los rechazos. Píldoras de estado con TEXTO («Obligatoria», «Opcional», «Deshabilitada»), nunca solo color. Hito 1: añadir una magnitud existente (M09: aviso previo si está deshabilitada, «Añadir de todos modos»; la obligatoriedad se elige siempre, sin preselección), cambiar obligatoriedad (M11, guarda prospectiva) y quitar de la categoría (M12, mensaje seguro de AJ-S7MAG-06 con N = registros históricos de la magnitud). Consume solo tokens semánticos.
// Versión: 0.1.0 (F05-01 S7-MAG UI, hito 1)
// Versión: 0.2.0 (F05-01 S7-MAG UI, hito 2): renombrar la magnitud (microcopy de M13; colisión junto al nombre), deshabilitar con impacto calculado por el servidor bajo lock (M14) y «El impacto ha cambiado» con la lista nueva (M15), y rehabilitar con confirmación simple.
// Versión: 0.3.0 (F05-01 S7-MAG UI, D59 aprobada por Moisés): deshabilitar SIN impacto pide una confirmación simple «¿Deshabilitar «X»?» antes de enviar.
// Versión: 0.4.0 (F05-01 S7-MAG UI correctivo AJ-S7MAGUI-01/03): el aviso al añadir una magnitud deshabilitada depende de la obligatoriedad elegida (texto neutro sin elección; OBLIGATORIA: la categoría no podrá utilizarse; OPCIONAL: no impide utilizarla); M15 distingue un conjunto que AÑADE categorías (texto de la lámina) de uno que se reduce o queda vacío (texto neutro, D67). AJ-S7MAGUI-08: hoja «“X” ya está rehabilitada, pero no se ha podido añadir a <cat>.» con «Añadir a <cat>» y «Ahora no».
// Versión: 0.5.0 (F06-M1 Tokens, V1 con anillo (F06-D003; dictamen PT-01..PT-12 del 2026-11-05)): `Pildora` separa el texto (rol: `accentText` / `warningText`) del borde (relleno: `accent` / `warning`); los errores usan `criticalText`.
// Versión: 0.5.1 (ADENDA_13 C; AJ-SET-APA-04): `tipo`/`importe`/`escalarTexto` se leen con useEscala() (escala del proveedor, no global); migración mecánica, sin cambio de tamaños.
// Versión: 0.6.0 (F06 UXF N3 D3–D5, CONTRATO_N3_D3_D5_v0.4 (d3d0d3cf…2a5a) + ADENDA_CONTRATO_N3_v0.4-A (fcdba7cd…d61b); rama t6-n3-d3d5, sin integrar): D3: Añadir, Obligatoriedad, Quitar, Renombrar, Deshabilitar (con impacto), ¿Deshabilitar? y Rehabilitar reciben `onCerrar` = `onCancelar` (el callback exacto de su «Cancelar», que se retira). `HojaAsociarPendiente` no cambia: «Ahora no» es una decisión, no un cierre (dictamen N3 Q1). Sin guardas nuevas ni retiradas.
// Versión: 0.7.0 (F06 1221 BOTON-A · decisiones 17bn y 17bo): los selectores de opciones de formulario usan el botón de opción A (`OpcionesBotonA`/`OpcionBotonA`); etiquetas «parcial» solo con color donde aplica.
// ============================================================

import React, { useState } from 'react';
import { StyleSheet, Text, TextInput, View } from 'react-native';

import type { FilaImpacto, MagnitudCatalogo } from '../domain/magnitud';
import { useEscala, useTema } from '../theme/tema';
import { espacio, radio } from '../theme/tokens';
import { BotonPrimario } from './Basicos';
import { OpcionesBotonA } from './OpcionesBotonA';
import { Aviso, BotonCritico, Hoja } from './HojasCategoria';
import { BotonSecundario } from './SelectorCategorias';

/** Ayuda de obligatoriedad (lámina M07, reutilizada al asociar una existente: D46). */
export const AYUDA_OBLIGATORIEDAD = (cat: string) =>
  `Afecta solo a registros nuevos de ${cat}. Una obligatoria bloquea el registro hasta informarla.`;
/** Aviso al asociar una magnitud DESHABILITADA (AJ-S7MAGUI-01): depende de la obligatoriedad ELEGIDA (C07: una opcional deshabilitada no bloquea). */
export const AVISO_DESHABILITADA = {
  SIN_ELEGIR: 'Esta magnitud está deshabilitada. Elige si será obligatoria u opcional para ver el efecto.',
  OBLIGATORIA: 'Esta categoría no podrá utilizarse en registros nuevos mientras esta magnitud siga deshabilitada. Añadirla no la rehabilita.',
  OPCIONAL:
    'Esta magnitud está deshabilitada y no podrá informarse en registros nuevos mientras siga así. Añadirla como opcional no impide utilizar la categoría. Añadirla no la rehabilita.',
};
export function avisoDeshabilitada(obligatoria: boolean | null): string {
  return obligatoria === null ? AVISO_DESHABILITADA.SIN_ELEGIR : obligatoria ? AVISO_DESHABILITADA.OBLIGATORIA : AVISO_DESHABILITADA.OPCIONAL;
}
export const TEXTO_HACER_OBLIGATORIA = (cat: string, mag: string) =>
  `A partir de ahora, registrar en ${cat} exigirá informar «${mag}». Los registros anteriores no cambian ni se revisan.`;
export const TEXTO_HACER_OPCIONAL = (cat: string, mag: string) =>
  `A partir de ahora, registrar en ${cat} no exigirá informar «${mag}». Los registros anteriores no cambian ni se revisan.`;
/** Mensaje seguro de AJ-S7MAG-06 (M12): N son registros de la MAGNITUD, nunca se atribuyen a la asociación. */
export function textoQuitar(cat: string, nHechos: number | null): string {
  const historia = nHechos === null
    ? 'Retirar su asociación con la categoría no modifica los registros históricos.'
    : `Esta magnitud aparece en ${nHechos} ${nHechos === 1 ? 'registro histórico' : 'registros históricos'}. Retirar su asociación con la categoría no modifica esos registros.`;
  return `${historia} ${cat} dejará de pedirla en registros nuevos; la magnitud sigue existiendo y puede volver a añadirse.`;
}

export type TonoPildora = 'OBLIGATORIA' | 'OPCIONAL' | 'DESHABILITADA';

/** Píldora de estado: borde y texto (el texto lleva el significado; el color solo acompaña). */
export function Pildora(p: { texto: string; tono: TonoPildora; testID?: string }) {
  const { tipo } = useEscala();
  const { c } = useTema();
  // Texto con token de rol; el borde conserva el relleno semantico (F06-M1, V1 con anillo).
  const color = p.tono === 'OBLIGATORIA' ? c.accentText : p.tono === 'DESHABILITADA' ? c.warningText : c.textSecondary;
  const borde = p.tono === 'OBLIGATORIA' ? c.accent : p.tono === 'DESHABILITADA' ? c.warning : c.textSecondary;
  const fondo = p.tono === 'DESHABILITADA' ? c.partialSurface : c.surfacePrimary;
  return (
    <View testID={p.testID} style={[s.pildora, { borderColor: borde, backgroundColor: fondo }]}>
      <Text style={[tipo.caption, { color }]}>{p.texto}</Text>
    </View>
  );
}

// ------------------------------------------------------------------ Añadir una existente (M06 -> M09)
export function HojaAnadirExistente(p: {
  categoria: string;
  magnitud: MagnitudCatalogo;
  guardando: boolean;
  onAnadir: (obligatoria: boolean) => void;
  onCancelar: () => void;
}) {
  const { tipo } = useEscala();
  const { c } = useTema();
  const [obligatoria, setObligatoria] = useState<boolean | null>(null);
  return (
    <Hoja titulo={`Añadir «${p.magnitud.nombre}» a ${p.categoria}`} testID="hoja-anadir-magnitud" onCerrar={p.onCancelar}>
      {p.magnitud.enabled ? null : (
        <Aviso testID="anadir-aviso-deshabilitada" texto={avisoDeshabilitada(obligatoria)} />
      )}
      <Text style={[tipo.footnote, { color: c.textSecondary }]}>{`En ${p.categoria}`}</Text>
      <OpcionesBotonA<boolean>
        testIDBase="anadir-obligatoria"
        etiquetaGrupo={`En ${p.categoria}`}
        opciones={[{ valor: true, etiqueta: 'Obligatoria' }, { valor: false, etiqueta: 'Opcional' }]}
        valor={obligatoria}
        onCambiar={setObligatoria}
      />
      <Text style={[tipo.footnote, { color: c.textSecondary }]}>{AYUDA_OBLIGATORIEDAD(p.categoria)}</Text>
      <BotonPrimario
        testID="anadir-confirmar"
        titulo={p.magnitud.enabled ? `Añadir a ${p.categoria}` : 'Añadir de todos modos'}
        cargando={p.guardando}
        deshabilitado={obligatoria === null || p.guardando}
        ayuda={obligatoria === null ? 'Falta elegir si es obligatoria u opcional.' : undefined}
        onPress={() => obligatoria !== null && p.onAnadir(obligatoria)}
      />
    </Hoja>
  );
}

// ------------------------------------------------------------------ Obligatoriedad (M11)
export function HojaObligatoriedad(p: {
  categoria: string;
  magnitud: string;
  /** Valor ACTUAL de la asociación; la hoja propone el contrario. */
  obligatoria: boolean;
  guardando: boolean;
  onConfirmar: () => void;
  onCancelar: () => void;
}) {
  const { tipo } = useEscala();
  const { c } = useTema();
  const aObligatoria = !p.obligatoria;
  return (
    <Hoja titulo={aObligatoria ? `¿Obligatoria en ${p.categoria}?` : `¿Opcional en ${p.categoria}?`} testID="hoja-obligatoriedad" onCerrar={p.onCancelar}>
      <Text testID="obligatoriedad-texto" style={[tipo.body, { color: c.textPrimary }]}>
        {aObligatoria ? TEXTO_HACER_OBLIGATORIA(p.categoria, p.magnitud) : TEXTO_HACER_OPCIONAL(p.categoria, p.magnitud)}
      </Text>
      <BotonPrimario
        testID="obligatoriedad-confirmar"
        titulo={aObligatoria ? 'Hacer obligatoria' : 'Hacer opcional'}
        cargando={p.guardando}
        deshabilitado={p.guardando}
        onPress={p.onConfirmar}
      />
    </Hoja>
  );
}

// ------------------------------------------------------------------ Quitar de la categoría (M12)
export function HojaQuitar(p: {
  categoria: string;
  magnitud: string;
  nHechos: number | null;
  guardando: boolean;
  onQuitar: () => void;
  onCancelar: () => void;
}) {
  const { tipo } = useEscala();
  const { c } = useTema();
  return (
    <Hoja titulo={`Quitar «${p.magnitud}» de ${p.categoria}`} testID="hoja-quitar" onCerrar={p.onCancelar}>
      <Text testID="quitar-texto" style={[tipo.body, { color: c.textPrimary }]}>{textoQuitar(p.categoria, p.nHechos)}</Text>
      <BotonCritico testID="quitar-confirmar" titulo={`Quitar de ${p.categoria}`} deshabilitado={p.guardando} onPress={p.onQuitar} />
    </Hoja>
  );
}

// ------------------------------------------------------------------ Renombrar la magnitud (M13)
export const MICROCOPY_RENOMBRAR_MAGNITUD =
  'Renombrar corrige el nombre también en lo ya registrado. Si cambia su significado, crea otra magnitud y deshabilita esta.';

export function HojaRenombrarMagnitud(p: {
  magnitud: string;
  guardando: boolean;
  errorNombre: string | null;
  onLimpiarError: () => void;
  onGuardar: (nombre: string) => void;
  onCancelar: () => void;
}) {
  const { tipo } = useEscala();
  const { c } = useTema();
  const [nombre, setNombre] = useState(p.magnitud);
  const limpio = nombre.trim();
  return (
    <Hoja titulo={`Renombrar «${p.magnitud}»`} testID="hoja-renombrar-magnitud" onCerrar={p.onCancelar}>
      <TextInput
        testID="renmag-nombre"
        accessibilityLabel="Nuevo nombre"
        value={nombre}
        onChangeText={(t) => { setNombre(t); p.onLimpiarError(); }}
        editable={!p.guardando}
        maxLength={400}
        style={[tipo.body, s.input, { color: c.textPrimary, backgroundColor: c.surfacePrimary, borderColor: p.errorNombre ? c.critical : c.borderStandard }]}
      />
      {p.errorNombre ? <Text testID="renmag-error" accessibilityRole="alert" style={[tipo.footnote, { color: c.criticalText }]}>{p.errorNombre}</Text> : null}
      <Text style={[tipo.footnote, { color: c.textSecondary }]}>{MICROCOPY_RENOMBRAR_MAGNITUD}</Text>
      <BotonPrimario
        testID="renmag-guardar"
        titulo="Guardar nombre"
        cargando={p.guardando}
        deshabilitado={limpio === '' || limpio === p.magnitud || p.guardando}
        onPress={() => p.onGuardar(limpio)}
      />
    </Hoja>
  );
}

// ------------------------------------------------------------------ Deshabilitar (M14 / M15)
export const TEXTO_DESHABILITAR =
  'Es obligatoria en estas categorías, que dejarán de poder usarse en registros nuevos hasta que la rehabilites o la hagas opcional:';
export const NOTA_DESHABILITAR = 'Nada de lo ya registrado cambia. No se quita de ninguna categoría.';
export const IMPACTO_CAMBIADO = {
  titulo: 'El impacto ha cambiado',
  texto: 'Mientras confirmabas, otra categoría ha empezado a usar esta magnitud. Revisa la lista y confirma de nuevo.',
  /** D67: el conjunto del servidor no añade categorías (se reduce o queda vacío). */
  textoNeutro: 'Mientras confirmabas, han cambiado las categorías que la piden como obligatoria. Revisa la lista y confirma de nuevo.',
};

export function HojaDeshabilitar(p: {
  magnitud: string;
  filas: FilaImpacto[];
  cambiado: boolean;
  /** M15: el conjunto nuevo incluye alguna categoría que no estaba en el confirmado. */
  ampliado?: boolean;
  guardando: boolean;
  onDeshabilitar: () => void;
  onCancelar: () => void;
}) {
  const { tipo } = useEscala();
  const { c } = useTema();
  return (
    <Hoja titulo={`Deshabilitar «${p.magnitud}»`} testID="hoja-deshabilitar" onCerrar={p.onCancelar}>
      {p.cambiado ? (
        <View testID="deshabilitar-cambiado" accessibilityRole="alert" style={[s.aviso, { backgroundColor: c.partialSurface }]}>
          <Text style={[tipo.subheadline, { color: c.textPrimary, fontWeight: '600' }]}>{IMPACTO_CAMBIADO.titulo}</Text>
          <Text style={[tipo.footnote, { color: c.textPrimary }]}>{p.ampliado ? IMPACTO_CAMBIADO.texto : IMPACTO_CAMBIADO.textoNeutro}</Text>
        </View>
      ) : (
        <Text style={[tipo.body, { color: c.textPrimary }]}>{TEXTO_DESHABILITAR}</Text>
      )}
      <View>
        {p.filas.map((f) => (
          <View key={f.id} testID={`impacto-${f.id}`} accessible accessibilityLabel={`${f.nombre}: ${f.etiqueta}`} style={[s.filaImpacto, { borderBottomColor: c.separator }]}>
            <Text style={[tipo.body, { color: c.textPrimary, flex: 1 }]}>{f.nombre}</Text>
            <Text style={[tipo.caption, { color: c.textSecondary }]}>{f.etiqueta}</Text>
          </View>
        ))}
      </View>
      <Text style={[tipo.footnote, { color: c.textSecondary }]}>{NOTA_DESHABILITAR}</Text>
      <BotonCritico testID="deshabilitar-confirmar" titulo="Deshabilitar de todos modos" deshabilitado={p.guardando} onPress={p.onDeshabilitar} />
    </Hoja>
  );
}

// ------------------------------------------------------------------ Deshabilitar sin impacto (D59)
export const TEXTO_CONFIRMAR_DESHABILITAR = 'Dejará de poder pedirse en registros nuevos. Lo ya registrado no cambia.';

export function HojaConfirmarDeshabilitar(p: { magnitud: string; guardando: boolean; onDeshabilitar: () => void; onCancelar: () => void }) {
  const { tipo } = useEscala();
  const { c } = useTema();
  return (
    <Hoja titulo={`¿Deshabilitar «${p.magnitud}»?`} testID="hoja-confirmar-deshabilitar" onCerrar={p.onCancelar}>
      <Text style={[tipo.body, { color: c.textPrimary }]}>{TEXTO_CONFIRMAR_DESHABILITAR}</Text>
      <BotonCritico testID="confirmar-deshabilitar" titulo="Deshabilitar" deshabilitado={p.guardando} onPress={p.onDeshabilitar} />
    </Hoja>
  );
}

// ------------------------------------------------------------------ Rehabilitar y usar: falta el segundo comando (AJ-S7MAGUI-08)
/** Son dos comandos: rehabilitar ya confirmó y asociar no. Nunca se promete atomicidad ni se repite la rehabilitación. */
export const TEXTO_ASOCIAR_PENDIENTE = (mag: string, cat: string) => `“${mag}” ya está rehabilitada, pero no se ha podido añadir a ${cat}.`;

export function HojaAsociarPendiente(p: { magnitud: string; categoria: string; guardando: boolean; onAnadir: () => void; onAhoraNo: () => void }) {
  return (
    <Hoja titulo={TEXTO_ASOCIAR_PENDIENTE(p.magnitud, p.categoria)} testID="hoja-asociar-pendiente">
      <BotonPrimario
        testID="pendiente-anadir"
        titulo={`Añadir a ${p.categoria}`}
        cargando={p.guardando}
        deshabilitado={p.guardando}
        onPress={p.onAnadir}
      />
      <BotonSecundario testID="pendiente-ahora-no" titulo="Ahora no" onPress={p.onAhoraNo} />
    </Hoja>
  );
}

// ------------------------------------------------------------------ Rehabilitar
export const TEXTO_REHABILITAR = 'Volverá a poder pedirse en las categorías que la usan. Lo ya registrado no cambia.';

export function HojaRehabilitar(p: { magnitud: string; guardando: boolean; onRehabilitar: () => void; onCancelar: () => void }) {
  const { tipo } = useEscala();
  const { c } = useTema();
  return (
    <Hoja titulo={`Rehabilitar «${p.magnitud}»`} testID="hoja-rehabilitar" onCerrar={p.onCancelar}>
      <Text style={[tipo.body, { color: c.textPrimary }]}>{TEXTO_REHABILITAR}</Text>
      <BotonPrimario testID="rehabilitar-confirmar" titulo="Rehabilitar" cargando={p.guardando} deshabilitado={p.guardando} onPress={p.onRehabilitar} />
    </Hoja>
  );
}

const s = StyleSheet.create({
  input: { borderWidth: 1, borderRadius: radio.m, paddingHorizontal: espacio.m, minHeight: 48 },
  aviso: { gap: 2, borderRadius: radio.m, padding: espacio.m },
  filaImpacto: { flexDirection: 'row', alignItems: 'center', gap: espacio.s, minHeight: 40, borderBottomWidth: StyleSheet.hairlineWidth },
  pildora: { borderWidth: 1, borderRadius: radio.pill, paddingHorizontal: espacio.s, paddingVertical: 2, alignSelf: 'center' },
});
