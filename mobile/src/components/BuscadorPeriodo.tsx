// ============================================================
// GAPTO MOBILE 2027
// Fichero: BuscadorPeriodo.tsx
// Ruta: mobile/src/components/BuscadorPeriodo.tsx
// Descripción: Formato común «Buscador y periodo» de la app (lámina BUS-PER v0.4, validada; manda sobre el buscador y los
//   chips de PEND v0.4 y DAY-MES v0.2) y sus dos hojas:
//   - `BuscadorPeriodo`: línea 1, buscador con lupa (del tamaño del texto) y «Buscar concepto, tercero u otro» con ✕, y
//     «Filtros» a la derecha SOLO donde la pantalla tiene filtros; línea 2, los atajos de la pantalla, «Mes ▾» y
//     «Fechas ▾» (Mes y Fechas no se combinan: elegir uno quita el otro; al elegir, el chip pasa a «Oct 2026 ✕» o
//     «3–17 oct ✕» y la ✕ vuelve al primer atajo); línea 3, el resumen (periodo · número · filtros, con «Limpiar»).
//     Al buscar se ocultan las líneas 2 y 3 y aparece «Buscando en …».
//   - `SelectorMes` (SEL-MES): hoja con los meses agrupados por año y el recuento de cada mes; los meses sin nada y los
//     futuros, atenuados y no tocables; el mes en curso lleva un punto; flechas para cambiar de año.
//   - `HojaFechas`: «Desde» y «Hasta» con un calendario; el primer toque marca el inicio y el segundo el final; el tramo
//     puede cruzar meses y años; «Aplicar» cierra la hoja.
//   Las letras E1, B1, D1… son de las láminas y no se pintan. Solo presentación (tokens semánticos).
// Versión: 0.1.0 (F06 T6 · tandas 2-3)
// Versión: 0.2.0 (F06 T6/T4 · inserción en la cola larga, punto 7a; acta del iPhone del 2026-11-26, puntos 14 y 19): la línea 2 (atajos, «Mes ▾» y «Fechas ▾») va en `FilaChips`: una sola línea siempre, sin salto ni scroll; si no cabe, encoge el texto y, al mínimo, el relleno.
// Versión: 0.3.0 (F06 T6 · cola larga 7g, decisión A10 de Moisés del 2026-11-26): «Fechas ▾» va siempre junto a «Mes ▾» en la misma `FilaChips`, y la fila mide EXACTAMENTE el ancho del buscador (mismos bordes izquierdo y derecho; no pasa por debajo de «Filtros»): el buscador mide su ancho (`onLayout`) y los chips crecen hasta llenarlo. Si no cabe, sigue la regla de 7a (letra hasta 0,6 y después relleno). Sin buscador (Día a día de un tercero), la fila usa el ancho del contenedor, como antes.
// Versión: 0.4.0 (F06 T6 · cola del 27-11, 8b; prueba 9 del iPhone del 27-11): «Filtros» sale de la línea 1 y pasa a un icono DENTRO del buscador, a la derecha (con el número de filtros si los hay), para que el buscador y la fila de periodo de Día a día midan exactamente lo mismo que en Pendientes (todo el ancho). La fila de periodo no cambia. Sin buscador (Día a día de un tercero), «Filtros» sigue a la derecha, como antes.
// Versión: 0.5.0 (F06 T6 · 8b, W1′ de ADENDA_06; checklist B, B4/B5 estándar de hojas): «Fechas exactas» se cierra con «✕» y tocando fuera, sin aplicar.
// Versión: 0.5.1 (ADENDA_13 C; AJ-SET-APA-04): `tipo`/`importe`/`escalarTexto` se leen con useEscala() (escala del proveedor, no global); migración mecánica, sin cambio de tamaños.
// Versión: 0.6.0 (F06 UXF N3 D3–D5, CONTRATO_N3_D3_D5_v0.4 (d3d0d3cf…2a5a) + ADENDA_CONTRATO_N3_v0.4-A (fcdba7cd…d61b); rama t6-n3-d3d5, sin integrar): D3: «Elegir mes» recibe `onCerrar` (✕ y fuera); su «Cerrar» aparte se retira y su `testID` `${testID}-cerrar` pasa al ✕ de la cabecera. «Fechas exactas» retira su «Cancelar» (ya tenía ✕ y fuera desde W1′).
// ============================================================

import { Ionicons } from '@expo/vector-icons';
import React, { useState } from 'react';
import { Pressable, StyleSheet, Text, TextInput, View, type LayoutChangeEvent } from 'react-native';

import {
  calendarioMes, claveMes, claveMesIso, desplazarMes, diasTramo, etiquetaChipFechas, etiquetaChipMes, mesElegible, MESES_CHIP,
  textoTramo, tocarDia, type Tramo,
} from '../domain/periodo_comun';
import { useEscala, useTema } from '../theme/tema';
import { espacio, radio, TACTIL_MIN, tamanoBase } from '../theme/tokens';
import { BotonPrimario, BotonTexto, Chip, FilaChips } from './Basicos';
import { Hoja } from './HojasCategoria';

export type SeleccionPeriodo =
  | { tipo: 'ATAJO'; clave: string }
  | { tipo: 'MES'; anio: number; mes: number }
  | { tipo: 'FECHAS'; desde: string; hasta: string };

export const TEXTO_BUSCAR = 'Buscar concepto, tercero u otro';
// Tamaño base DS-02 sin factor, como en d8286b1 (allí se leía al cargar el módulo, con la escala de factor 1).
const TAMANO_TEXTO = tamanoBase('body');

export function BuscadorPeriodo(p: {
  testID: string;
  /** Búsqueda en el propio campo (Pendientes). */
  busqueda?: string;
  onBusqueda?: (t: string) => void;
  /** Búsqueda en otro modo de la pantalla (Día a día: «Cancelar» y todo el historial): la línea 1 lo abre. */
  onAbrirBusqueda?: () => void;
  /** false = la pantalla no tiene buscador (Día a día de un tercero): la línea 1 solo lleva «Filtros». */
  conBuscador?: boolean;
  placeholder?: string;
  /** `etiqueta` es el nombre accesible («Filtros · 2»); `numero`, el número que se pinta junto al icono (0 = ninguno). */
  filtros?: { etiqueta: string; activo: boolean; onPress: () => void; testID?: string; numero?: number };
  atajos: { clave: string; etiqueta: string }[];
  seleccion: SeleccionPeriodo;
  onAtajo: (clave: string) => void;
  onAbrirMes: () => void;
  onAbrirFechas?: () => void;
  /** ✕ del chip de mes o de fechas: vuelve al primer atajo. */
  onQuitar: () => void;
  resumen?: string | null;
  onLimpiar?: () => void;
  /** Mientras se busca: «Buscando en …» en lugar de las líneas 2 y 3. */
  buscandoEn?: string | null;
}) {
  const { tipo } = useEscala();
  const { c } = useTema();
  const [anchoBuscador, setAnchoBuscador] = useState<number | null>(null);
  const medirBuscador = (e: LayoutChangeEvent) => setAnchoBuscador(e.nativeEvent.layout.width);
  const buscando = !!(p.busqueda && p.busqueda.length > 0);
  const sel = p.seleccion;
  // Textos tal como se pintan (con «✓ » en el seleccionado), para que la fila calcule si cabe.
  const etiquetasFila = [
    ...p.atajos.map((a) => (sel.tipo === 'ATAJO' && sel.clave === a.clave ? `✓ ${a.etiqueta}` : a.etiqueta)),
    sel.tipo === 'MES' ? `✓ ${etiquetaChipMes(sel.anio, sel.mes)} ✕` : 'Mes ▾',
    ...(p.onAbrirFechas ? [sel.tipo === 'FECHAS' ? `✓ ${etiquetaChipFechas(sel.desde, sel.hasta)} ✕` : 'Fechas ▾'] : []),
  ];
  const lupa = <Ionicons name="search-outline" size={TAMANO_TEXTO} color={c.textSecondary} />;
  // 8b (prueba 9): «Filtros» va dentro del buscador, a la derecha; no ocupa sitio en la línea 1.
  const filtrosEnBuscador = p.filtros && !buscando && p.conBuscador !== false ? (
    <Pressable testID={p.filtros.testID ?? `${p.testID}-filtros`} accessibilityRole="button" accessibilityLabel={p.filtros.etiqueta} hitSlop={8}
      onPress={p.filtros.onPress} style={s.filtrosIcono}>
      <Ionicons name="options-outline" size={TAMANO_TEXTO + 3} color={p.filtros.activo ? c.accentText : c.textSecondary} />
      {p.filtros.numero ? <Text testID={`${p.filtros.testID ?? `${p.testID}-filtros`}-n`} style={[tipo.subheadline, { color: c.accentText, fontWeight: '600' }]}>{p.filtros.numero}</Text> : null}
    </Pressable>
  ) : null;
  return (
    <View testID={p.testID} style={{ gap: espacio.s }}>
      <View style={s.linea1}>
        {p.conBuscador === false ? <View style={{ flex: 1 }} /> : p.onAbrirBusqueda ? (
          <Pressable testID={`${p.testID}-buscar`} accessibilityRole="search" accessibilityLabel={p.placeholder ?? TEXTO_BUSCAR} onPress={p.onAbrirBusqueda}
            onLayout={medirBuscador} style={[s.campo, { backgroundColor: c.surfaceSecondary }]}>
            {lupa}
            <Text numberOfLines={1} style={[tipo.body, { color: c.textSecondary, flex: 1 }]}>{p.placeholder ?? TEXTO_BUSCAR}</Text>
            {filtrosEnBuscador}
          </Pressable>
        ) : (
          <View testID={`${p.testID}-campo`} onLayout={medirBuscador} style={[s.campo, { backgroundColor: c.surfaceSecondary }]}>
            {lupa}
            <TextInput testID={`${p.testID}-buscar`} value={p.busqueda ?? ''} onChangeText={p.onBusqueda} placeholder={p.placeholder ?? TEXTO_BUSCAR}
              placeholderTextColor={c.textSecondary} autoCorrect={false} accessibilityLabel={p.placeholder ?? TEXTO_BUSCAR}
              style={[tipo.body, { color: c.textPrimary, flex: 1, paddingVertical: 0 }]} />
            {buscando ? (
              <Pressable testID={`${p.testID}-borrar`} accessibilityRole="button" accessibilityLabel="Borrar la búsqueda" hitSlop={8} onPress={() => p.onBusqueda?.('')}>
                <Ionicons name="close-circle" size={TAMANO_TEXTO} color={c.textSecondary} />
              </Pressable>
            ) : null}
            {filtrosEnBuscador}
          </View>
        )}
        {p.filtros && !buscando && p.conBuscador === false ? (
          <Pressable testID={p.filtros.testID ?? `${p.testID}-filtros`} accessibilityRole="button" hitSlop={8} onPress={p.filtros.onPress} style={s.filtros}>
            <Text style={[tipo.subheadline, { color: p.filtros.activo ? c.accentText : c.textPrimary, fontWeight: p.filtros.activo ? '600' : '400' }]}>{p.filtros.etiqueta}</Text>
          </Pressable>
        ) : null}
      </View>
      {buscando ? (
        p.buscandoEn ? <Text testID={`${p.testID}-buscando-en`} style={[tipo.footnote, { color: c.textSecondary }]}>{p.buscandoEn}</Text> : null
      ) : (
        <>
          <FilaChips testID={`${p.testID}-fila-periodo`} etiquetas={etiquetasFila} ancho={p.conBuscador === false ? null : anchoBuscador}>
            {(relleno) => (
              <>
                {p.atajos.map((a) => (
                  <Chip key={a.clave} relleno={relleno} crecer testID={`${p.testID}-atajo-${a.clave}`} etiqueta={a.etiqueta} seleccionado={sel.tipo === 'ATAJO' && sel.clave === a.clave}
                    onPress={() => p.onAtajo(a.clave)} />
                ))}
                {sel.tipo === 'MES' ? (
                  <Chip relleno={relleno} crecer testID={`${p.testID}-mes`} etiqueta={`${etiquetaChipMes(sel.anio, sel.mes)} ✕`} seleccionado accesibilidad={`${etiquetaChipMes(sel.anio, sel.mes)}. Quitar el mes`} onPress={p.onQuitar} />
                ) : (
                  <Chip relleno={relleno} crecer testID={`${p.testID}-mes`} etiqueta="Mes ▾" seleccionado={false} onPress={p.onAbrirMes} />
                )}
                {p.onAbrirFechas ? (sel.tipo === 'FECHAS' ? (
                  <Chip relleno={relleno} crecer testID={`${p.testID}-fechas`} etiqueta={`${etiquetaChipFechas(sel.desde, sel.hasta)} ✕`} seleccionado accesibilidad={`${textoTramo(sel.desde, sel.hasta)}. Quitar las fechas`} onPress={p.onQuitar} />
                ) : (
                  <Chip relleno={relleno} crecer testID={`${p.testID}-fechas`} etiqueta="Fechas ▾" seleccionado={false} onPress={p.onAbrirFechas} />
                )) : null}
              </>
            )}
          </FilaChips>
          {p.resumen ? (
            <View style={s.resumen}>
              <Text testID={`${p.testID}-resumen`} numberOfLines={2} style={[tipo.footnote, { color: c.textSecondary, flex: 1 }]}>{p.resumen}</Text>
              {p.onLimpiar ? <BotonTexto testID={`${p.testID}-limpiar`} titulo="Limpiar" onPress={p.onLimpiar} /> : null}
            </View>
          ) : null}
        </>
      )}
    </View>
  );
}

/** SEL-MES: meses por año con recuento; vacíos y futuros atenuados y no tocables; mes en curso con punto; flechas de año. */
export function SelectorMes(p: {
  testID: string;
  hoyIso: string;
  /** `null` = sin recuentos: todos los meses hasta el actual se pueden elegir. */
  recuentos: Record<string, number> | null;
  nota?: string;
  seleccion?: { anio: number; mes: number } | null;
  onElegir: (anio: number, mes: number) => void;
  onCerrar: () => void;
}) {
  const { tipo } = useEscala();
  const { c } = useTema();
  const anioHoy = Number(p.hoyIso.slice(0, 4));
  const conFuturo = p.recuentos ? Math.max(anioHoy, ...Object.keys(p.recuentos).map((k) => Number(k.slice(0, 4)))) : anioHoy;
  const [anio, setAnio] = useState(p.seleccion?.anio && p.seleccion.anio > anioHoy ? p.seleccion.anio : anioHoy);
  const anios = [anio - 1, anio];
  return (
    <Hoja titulo="Elegir mes" testID={p.testID} onCerrar={p.onCerrar}>
      {p.nota ? <Text testID={`${p.testID}-nota`} style={[tipo.footnote, { color: c.textSecondary }]}>{p.nota}</Text> : null}
      {anios.map((a) => (
        <View key={a} style={{ gap: espacio.xs }}>
          <Text accessibilityRole="header" style={[tipo.footnote, { color: c.textSecondary, fontWeight: '600' }]}>{a}</Text>
          <View style={s.meses}>
            {MESES_CHIP.map((nombre, i) => {
              const mes = i + 1;
              const k = claveMes(a, mes);
              const ok = mesElegible(a, mes, p.hoyIso, p.recuentos);
              const n = p.recuentos?.[k] ?? 0;
              const elegido = p.seleccion?.anio === a && p.seleccion?.mes === mes;
              const enCurso = k === claveMesIso(p.hoyIso);
              return (
                <Pressable key={k} testID={`${p.testID}-${k}`} accessibilityRole="button" disabled={!ok}
                  accessibilityState={{ disabled: !ok, selected: elegido }}
                  accessibilityLabel={`${nombre} ${a}${p.recuentos ? `, ${n}` : ''}${enCurso ? ', mes en curso' : ''}`}
                  onPress={() => p.onElegir(a, mes)}
                  style={[s.mes, { borderColor: elegido ? c.accent : c.borderDefault, backgroundColor: elegido ? c.accentSurface : c.surfacePrimary, opacity: ok ? 1 : 0.4 }]}>
                  <Text style={[tipo.subheadline, { color: elegido ? c.accentText : c.textPrimary, fontWeight: elegido ? '600' : '400' }]}>{`${nombre}${enCurso ? ' •' : ''}`}</Text>
                  {p.recuentos && n > 0 ? <Text testID={`${p.testID}-${k}-n`} style={[tipo.caption, { color: c.textSecondary }]}>{n}</Text> : null}
                </Pressable>
              );
            })}
          </View>
        </View>
      ))}
      <View style={s.flechas}>
        <BotonTexto testID={`${p.testID}-anterior`} titulo={`‹ ${anio - 2}`} onPress={() => setAnio(anio - 1)} />
        {anio < conFuturo ? <BotonTexto testID={`${p.testID}-siguiente`} titulo={`${anio + 1} ›`} onPress={() => setAnio(anio + 1)} /> : <View />}
      </View>
    </Hoja>
  );
}

/** Fechas exactas: «Desde» y «Hasta» con un calendario; primer toque inicio, segundo final; «Aplicar». */
export function HojaFechas(p: {
  testID: string;
  hoyIso: string;
  inicial?: { desde: string; hasta: string } | null;
  onAplicar: (desde: string, hasta: string) => void;
  onCerrar: () => void;
}) {
  const { tipo } = useEscala();
  const { c } = useTema();
  const base = p.inicial?.desde ?? p.hoyIso;
  const [vista, setVista] = useState({ anio: Number(base.slice(0, 4)), mes: Number(base.slice(5, 7)) });
  const [t, setT] = useState<Tramo>({ desde: p.inicial?.desde ?? null, hasta: p.inicial?.hasta ?? null, editando: 'DESDE' });
  /** Se tocó «Desde» o «Hasta»: el siguiente día cambia solo esa fecha. */
  const [solo, setSolo] = useState(false);
  const corto = (iso: string | null) => (iso ? `${Number(iso.slice(8, 10))} ${['ene', 'feb', 'mar', 'abr', 'may', 'jun', 'jul', 'ago', 'sep', 'oct', 'nov', 'dic'][Number(iso.slice(5, 7)) - 1]} ${iso.slice(0, 4)}` : '—');
  const listo = !!t.desde && !!t.hasta;
  const campo = (clave: 'DESDE' | 'HASTA', etiqueta: string, valor: string | null) => (
    <Pressable testID={`${p.testID}-${clave.toLowerCase()}`} accessibilityRole="button" accessibilityState={{ selected: t.editando === clave }}
      accessibilityLabel={`${etiqueta}: ${corto(valor)}`} onPress={() => { setT({ ...t, editando: clave }); setSolo(true); }}
      style={[s.campoFecha, { borderColor: t.editando === clave ? c.accent : c.borderStandard, backgroundColor: c.surfacePrimary }]}>
      <Text style={[tipo.caption, { color: c.textSecondary }]}>{etiqueta}</Text>
      <Text testID={`${p.testID}-${clave.toLowerCase()}-valor`} style={[tipo.body, { color: c.textPrimary }]}>{corto(valor)}</Text>
    </Pressable>
  );
  const tocar = (iso: string) => {
    if (!solo) return setT(tocarDia(t, iso));
    // Tras tocar «Desde» o «Hasta», el día cambia solo esa fecha (si queda al revés, se ordenan).
    setSolo(false);
    const desde = t.editando === 'DESDE' ? iso : t.desde;
    const hasta = t.editando === 'HASTA' ? iso : t.hasta;
    if (desde && hasta && desde > hasta) return setT({ desde: hasta, hasta: desde, editando: 'DESDE' });
    setT({ desde, hasta, editando: desde && !hasta ? 'HASTA' : 'DESDE' });
  };
  return (
    <Hoja titulo="Fechas exactas" testID={p.testID} onCerrar={p.onCerrar}>
      <View style={{ flexDirection: 'row', gap: espacio.s }}>
        {campo('DESDE', 'Desde', t.desde)}
        {campo('HASTA', 'Hasta', t.hasta)}
      </View>
      <View style={s.flechas}>
        <BotonTexto testID={`${p.testID}-mes-anterior`} titulo="‹" onPress={() => setVista(desplazarMes(vista.anio, vista.mes, -1))} />
        <Text testID={`${p.testID}-mes`} style={[tipo.bodyEmphasis, { color: c.textPrimary }]}>{`${['Enero', 'Febrero', 'Marzo', 'Abril', 'Mayo', 'Junio', 'Julio', 'Agosto', 'Septiembre', 'Octubre', 'Noviembre', 'Diciembre'][vista.mes - 1]} ${vista.anio}`}</Text>
        <BotonTexto testID={`${p.testID}-mes-siguiente`} titulo="›" onPress={() => setVista(desplazarMes(vista.anio, vista.mes, 1))} />
      </View>
      <View style={s.semana}>
        {['L', 'M', 'X', 'J', 'V', 'S', 'D'].map((d) => <Text key={d} style={[tipo.caption, s.dia, { color: c.textSecondary }]}>{d}</Text>)}
      </View>
      {calendarioMes(vista.anio, vista.mes).map((semana, w) => (
        <View key={w} style={s.semana}>
          {semana.map((iso, i) => {
            if (!iso) return <View key={i} style={s.dia} />;
            const extremo = iso === t.desde || iso === t.hasta;
            const dentro = !!t.desde && !!t.hasta && iso > t.desde && iso < t.hasta;
            return (
              <Pressable key={iso} testID={`${p.testID}-dia-${iso}`} accessibilityRole="button" accessibilityState={{ selected: extremo }}
                onPress={() => tocar(iso)} style={[s.dia, s.diaToque, extremo ? { backgroundColor: c.accent } : dentro ? { backgroundColor: c.accentSurface } : null]}>
                <Text style={[tipo.subheadline, { color: extremo ? c.onAccent : c.textPrimary }]}>{Number(iso.slice(8, 10))}</Text>
              </Pressable>
            );
          })}
        </View>
      ))}
      <Text testID={`${p.testID}-tramo`} style={[tipo.footnote, { color: c.textSecondary }]}>
        {listo ? `${textoTramo(t.desde!, t.hasta!)} · ${diasTramo(t.desde!, t.hasta!)} días` : t.desde ? 'Toca el último día' : 'Toca el primer día'}
      </Text>
      <BotonPrimario testID={`${p.testID}-aplicar`} titulo="Aplicar" deshabilitado={!listo} onPress={() => { if (listo) p.onAplicar(t.desde!, t.hasta!); }} />
    </Hoja>
  );
}

const s = StyleSheet.create({
  linea1: { flexDirection: 'row', alignItems: 'center', gap: espacio.s },
  campo: { flex: 1, flexDirection: 'row', alignItems: 'center', gap: espacio.s, borderRadius: radio.m, paddingHorizontal: espacio.m, minHeight: TACTIL_MIN },
  filtros: { minHeight: TACTIL_MIN, justifyContent: 'center' },
  filtrosIcono: { flexDirection: 'row', alignItems: 'center', gap: 2, minHeight: TACTIL_MIN, paddingLeft: espacio.s },
  resumen: { flexDirection: 'row', alignItems: 'center', gap: espacio.s },
  meses: { flexDirection: 'row', flexWrap: 'wrap', gap: espacio.xs },
  mes: { width: '23%', minHeight: TACTIL_MIN, borderRadius: radio.s, borderWidth: 1, alignItems: 'center', justifyContent: 'center', paddingVertical: 2 },
  flechas: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center' },
  semana: { flexDirection: 'row' },
  dia: { flex: 1, alignItems: 'center', justifyContent: 'center', minHeight: 36 },
  diaToque: { borderRadius: radio.pill },
  campoFecha: { flex: 1, borderWidth: 1, borderRadius: radio.s, padding: espacio.s, gap: 2 },
});
