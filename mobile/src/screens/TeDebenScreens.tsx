// ============================================================
// GAPTO MOBILE 2027
// Fichero: TeDebenScreens.tsx
// Ruta: mobile/src/screens/TeDebenScreens.tsx
// Descripción: «Te deben y debes» como menú propio de Patrimonio (decisiones 17aa y 17as; lámina MOCK_17aa v0.1 validada; patrón de fichas de 17be). Sustituye a la hoja de lectura del Resumen (que sigue como respaldo si el contenedor no da la navegación).
//   Menú: dos tarjetas «Te deben» / «Debes» (total y número de contrapartes; «Sin dato» señalada), Mi parte / Total, posición neta como lectura que no salda nada, buscador, orden (importe descendente por defecto; antigüedad solo si el servidor da la fecha de origen) y listado por contraparte.
//   Ficha de contraparte: pestañas Posiciones · Histórico · Más; posiciones abiertas con «+90 días» solo con fecha; «Liquidar» solo con el flag del cliente (SALDAR_EXPUESTO), la acción cableada y el tercero conocido (reutiliza A2 «Saldar»; nunca en un toque: la revisión y la confirmación son de A2).
//   Fuera de la v1 (17as): asignar contraparte a «Sin dato», recordatorios, histórico de liquidaciones y notas (requieren servidor).
// Versión: 0.1.0 (F06 1221 CLI · decisiones 17aa y 17as, regla 17ao)
// ============================================================

import { Ionicons } from '@expo/vector-icons';
import React, { useMemo, useState } from 'react';
import { Pressable, RefreshControl, ScrollView, StyleSheet, Text, TextInput, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import type { BasePat, ClientePat } from '../api/patrimonio_pat';
import { BotonPrimario, CabeceraNavegacion, EstadoDato, Segmentado } from '../components/Basicos';
import { estilosFormulario as ef, Tarjeta } from '../components/Formulario';
import { CifraVista, FilaCifra, SelectorBase } from '../components/Pat';
import { causa, cifraAgregado, TEXTO_BASE } from '../domain/pat_vista';
import { botonSaldarVisible } from '../domain/saldar';
import {
  agregadoLado, claveContraparte, ClaveOrdenContrapartes, entradaMenu, EntradaMenu, FilaContraparte, filasPosiciones, hayAntiguedad, ladoPrincipal, LadoDeuda,
  listadoContrapartes, nombreContraparte, notaOtroLado, ORDEN_CONTRAPARTES, puedeLiquidar, TEXTO_ANTIGUA, TEXTO_ASIGNAR_MAS_ADELANTE, TEXTO_HISTORICO_MAS_ADELANTE,
  TEXTO_NETO_NO_SALDA, TEXTO_NOTAS_MAS_ADELANTE, TEXTO_SIN_CONTRAPARTES_LADO, TEXTO_SIN_RESULTADOS, textoPosicionNeta, textoRecuento, tieneLado, TITULO_LADO,
} from '../domain/te_deben_vista';
import { useEscala, useTema } from '../theme/tema';
import { espacio, radio, TACTIL_MIN } from '../theme/tokens';
import { EstadoCargaPat, usarResumenPat } from './PatAuxiliar';

// ================================================================== menú y listado
export function TeDebenMenuScreen(p: {
  pat: ClientePat;
  hoy: string;
  base: BasePat;
  onBase: (b: BasePat) => void;
  onAtras: () => void;
  onAbrir: (clave: string, lado: LadoDeuda) => void;
}) {
  const { tipo } = useEscala();
  const { c } = useTema();
  const inset = useSafeAreaInsets();
  const { carga, cargar, refrescando, refrescar } = usarResumenPat(p.pat, p.hoy);
  const [lado, setLado] = useState<LadoDeuda>('TE_DEBEN');
  const [busqueda, setBusqueda] = useState('');
  const [orden, setOrden] = useState<ClaveOrdenContrapartes>('IMPORTE');
  const t = carga.fase === 'OK' ? carga.datos.te_deben : null;
  const filas = useMemo(() => (t ? listadoContrapartes(t, lado, p.base, p.hoy, busqueda, orden) : []), [t, lado, p.base, p.hoy, busqueda, orden]);
  const sinFiltro = useMemo(() => (t ? listadoContrapartes(t, lado, p.base, p.hoy, '', 'IMPORTE') : []), [t, lado, p.base, p.hoy]);
  const ofreceAntiguedad = hayAntiguedad(sinFiltro);
  const ordenEf: ClaveOrdenContrapartes = ofreceAntiguedad ? orden : 'IMPORTE';

  const tarjeta = (e: EntradaMenu) => {
    const activa = lado === e.lado;
    return (
      <Pressable key={e.lado} testID={`te-deben-menu-${e.lado}`} accessibilityRole="button" accessibilityState={{ selected: activa }}
        accessibilityLabel={`${e.titulo}. ${e.cifra.texto}. ${textoRecuento(e.nContrapartes)}`} onPress={() => setLado(e.lado)}
        style={[st.entrada, { backgroundColor: c.surfacePrimary, borderColor: activa ? c.accent : c.borderDefault, borderWidth: activa ? 1.5 : StyleSheet.hairlineWidth }]}>
        <Text style={[tipo.subheadline, { color: c.textSecondary }]}>{e.titulo}</Text>
        <CifraVista testID={`te-deben-menu-${e.lado}-cifra`} cifra={e.cifra} />
        <Text testID={`te-deben-menu-${e.lado}-recuento`} style={[tipo.caption, { color: c.textSecondary }]}>
          {textoRecuento(e.nContrapartes)}{e.sinDato > 0 ? ` · ${e.sinDato} sin dato` : ''}
        </Text>
      </Pressable>
    );
  };

  return (
    <View testID="te-deben" style={{ flex: 1, backgroundColor: c.background }}>
      <CabeceraNavegacion titulo="Te deben y debes" atras={{ etiqueta: 'Patrimonio', onPress: p.onAtras }} testIDAtras="te-deben-atras" />
      <ScrollView testID="te-deben-scroll" keyboardShouldPersistTaps="handled" contentContainerStyle={[ef.cuerpo, { paddingBottom: inset.bottom + espacio.xxl }]}
        refreshControl={<RefreshControl testID="te-deben-refresco" refreshing={refrescando} onRefresh={() => void refrescar()} />}>
        <SelectorBase valor={p.base} onCambiar={p.onBase} testIDBase="te-deben-base" />
        {carga.fase !== 'OK' ? <EstadoCargaPat carga={carga} onReintentar={() => void cargar()} testID="te-deben" /> : null}
        {t ? (
          <>
            <View style={st.entradas}>
              {tarjeta(entradaMenu(t, 'TE_DEBEN', p.base))}
              {tarjeta(entradaMenu(t, 'DEBES', p.base))}
            </View>
            <Tarjeta testID="te-deben-neto">
              <View style={[ef.filaTarjeta, { justifyContent: 'space-between' }]}>
                <View style={{ flex: 1, gap: 2 }}>
                  <Text style={[tipo.body, { color: c.textPrimary }]}>Posición neta</Text>
                  <Text style={[tipo.caption, { color: c.textSecondary }]}>{TEXTO_NETO_NO_SALDA}</Text>
                </View>
                <Text testID="te-deben-neto-texto" style={[tipo.body, { color: c.textSecondary }]}>{textoPosicionNeta(t, p.base)}</Text>
              </View>
            </Tarjeta>
            {!t.exhaustivo ? (
              <Text testID="te-deben-no-exhaustivo" style={[tipo.caption, { color: c.textSecondary }]}>No están todos. {causa(t.motivos_no_exhaustivo, t.hoy)}</Text>
            ) : null}
            {p.base === 'TOTAL' ? (
              <Text testID="te-deben-nota-total" style={[tipo.caption, { color: c.textSecondary }]}>En Total, lo que os debéis entre cotitulares se anula.</Text>
            ) : null}
            <TextInput testID="te-deben-buscar" accessibilityLabel="Buscar persona" value={busqueda} onChangeText={setBusqueda} placeholder="Buscar persona"
              placeholderTextColor={c.textSecondary} autoCorrect={false}
              style={[tipo.body, st.buscador, { color: c.textPrimary, backgroundColor: c.surfacePrimary, borderColor: c.borderStandard }]} />
            {ofreceAntiguedad ? (
              <Segmentado<ClaveOrdenContrapartes> opciones={ORDEN_CONTRAPARTES.map((o) => ({ valor: o.clave, etiqueta: o.titulo }))} valor={ordenEf}
                onCambiar={setOrden} testIDBase="te-deben-orden" etiquetaGrupo="Ordenar por" />
            ) : null}
            <Text style={[tipo.titleSmall, { color: c.textPrimary }]}>{TITULO_LADO[lado]}</Text>
            {filas.length === 0 ? (
              <Text testID="te-deben-vacio" style={[tipo.body, { color: c.textSecondary }]}>
                {busqueda.trim() !== '' && sinFiltro.length > 0 ? TEXTO_SIN_RESULTADOS : TEXTO_SIN_CONTRAPARTES_LADO[lado]}
              </Text>
            ) : (
              <Tarjeta testID="te-deben-lista">
                {filas.map((f, i) => (
                  <FilaContraparteVista key={f.clave} f={f} ultima={i === filas.length - 1} onPress={() => p.onAbrir(f.clave, lado)} />
                ))}
              </Tarjeta>
            )}
          </>
        ) : null}
      </ScrollView>
    </View>
  );
}

function FilaContraparteVista(p: { f: FilaContraparte; ultima: boolean; onPress: () => void }) {
  const { tipo } = useEscala();
  const { c } = useTema();
  const f = p.f;
  return (
    <Pressable testID={`contraparte-${f.clave}`} accessibilityRole="button" accessibilityLabel={`${f.nombre}. ${f.cifra.texto}${f.antigua ? `. ${TEXTO_ANTIGUA}` : ''}`}
      onPress={p.onPress} style={({ pressed }) => [ef.filaTarjeta, !p.ultima && { borderBottomColor: c.borderDefault, borderBottomWidth: StyleSheet.hairlineWidth }, { opacity: pressed ? 0.7 : 1 }]}>
      <View testID={`contraparte-${f.clave}-avatar`}
        style={[st.avatar, f.sinDato ? { backgroundColor: c.unknownSurface, borderColor: c.borderStandard, borderStyle: 'dashed', borderWidth: 1 } : { backgroundColor: c.accentSurface }]}>
        <Text style={[tipo.bodyEmphasis, { color: f.sinDato ? c.textSecondary : c.accentText }]}>{f.sinDato ? '?' : f.nombre.slice(0, 1).toUpperCase()}</Text>
      </View>
      <View style={{ flex: 1, gap: 2 }}>
        <View style={{ flexDirection: 'row', alignItems: 'center', gap: espacio.s, flexWrap: 'wrap' }}>
          <Text style={[tipo.body, { color: c.textPrimary }]}>{f.nombre}</Text>
          {f.antigua ? (
            <View testID={`contraparte-${f.clave}-antigua`} style={[st.marca, { backgroundColor: c.partialSurface }]}>
              <Text style={[tipo.caption, { color: c.textPrimary }]}>{TEXTO_ANTIGUA}</Text>
            </View>
          ) : null}
        </View>
        <Text style={[tipo.caption, { color: c.textSecondary }]}>
          {f.sinDato ? 'Sin contraparte' : `${f.nPosiciones} ${f.nPosiciones === 1 ? 'posición' : 'posiciones'}`}
        </Text>
      </View>
      <View style={{ flexShrink: 1, maxWidth: '45%' }}>
        <CifraVista testID={`contraparte-${f.clave}-cifra`} cifra={f.cifra} />
      </View>
      <Ionicons name="chevron-forward" size={18} color={c.textSecondary} />
    </Pressable>
  );
}

// ================================================================== ficha de contraparte
type PestanaContraparte = 'POSICIONES' | 'HISTORICO' | 'MAS';

export function ContraparteFichaScreen(p: {
  pat: ClientePat;
  hoy: string;
  clave: string;
  ladoInicial: LadoDeuda;
  baseInicial: BasePat;
  onAtras: () => void;
  /** Abre A2 «Saldar» con el tercero (solo se pinta con `botonSaldarVisible()`, esta acción y el tercero conocido). */
  onLiquidar?: (t: { terceroId: string; nombre: string }) => void;
  /** Para pruebas: el flag del cliente; por defecto, el real (apagado: sin botón ni llamadas). */
  saldarVisible?: boolean;
}) {
  const { tipo } = useEscala();
  const { c } = useTema();
  const inset = useSafeAreaInsets();
  const { carga, cargar } = usarResumenPat(p.pat, p.hoy);
  const [pestana, setPestana] = useState<PestanaContraparte>('POSICIONES');
  const [base, setBase] = useState<BasePat>(p.baseInicial);
  const [ladoElegido, setLadoElegido] = useState<LadoDeuda | null>(p.ladoInicial);
  const t = carga.fase === 'OK' ? carga.datos.te_deben : null;
  const cp = t?.contrapartes.find((x) => claveContraparte(x) === p.clave) ?? null;
  const nombre = cp ? nombreContraparte(cp) : 'Contraparte';
  const ambos = !!cp && tieneLado(cp, 'TE_DEBEN', base) && tieneLado(cp, 'DEBES', base);
  const lado: LadoDeuda = cp ? (ladoElegido && tieneLado(cp, ladoElegido, base) ? ladoElegido : ladoPrincipal(cp, base)) : p.ladoInicial;
  const filas = cp ? filasPosiciones(cp, lado, base, p.hoy) : [];
  const nota = cp ? notaOtroLado(cp, lado, base) : null;
  const terceroId = cp?.tercero_id ?? null;
  const liquidar = puedeLiquidar(p.saldarVisible ?? botonSaldarVisible(), !!p.onLiquidar, terceroId, lado);

  return (
    <View testID="contraparte-ficha" style={{ flex: 1, backgroundColor: c.background }}>
      <CabeceraNavegacion titulo={nombre} atras={{ etiqueta: 'Te deben y debes', onPress: p.onAtras }} testIDAtras="contraparte-ficha-atras" />
      <ScrollView keyboardShouldPersistTaps="handled" contentContainerStyle={[ef.cuerpo, { paddingBottom: inset.bottom + espacio.xxl }]}>
        <Segmentado<PestanaContraparte> opciones={[{ valor: 'POSICIONES', etiqueta: 'Posiciones' }, { valor: 'HISTORICO', etiqueta: 'Histórico' }, { valor: 'MAS', etiqueta: 'Más' }]}
          unaLinea pestanas valor={pestana} onCambiar={setPestana} testIDBase="contraparte-pestana" etiquetaGrupo="Pestañas" />
        {carga.fase !== 'OK' ? <EstadoCargaPat carga={carga} onReintentar={() => void cargar()} testID="contraparte-ficha" /> : null}
        {t && !cp ? <EstadoDato testID="contraparte-no-encontrada" estado="NO_DISPONIBLE" detalle="Esta contraparte ya no aparece en el resumen." /> : null}
        {cp && pestana === 'POSICIONES' ? (
          <View testID="contraparte-posiciones" style={{ gap: espacio.m }}>
            <SelectorBase valor={base} onCambiar={setBase} testIDBase="contraparte-base" />
            {ambos ? (
              <Segmentado<LadoDeuda> opciones={[{ valor: 'TE_DEBEN', etiqueta: 'Te debe' }, { valor: 'DEBES', etiqueta: 'Le debes' }]} valor={lado}
                onCambiar={setLadoElegido} testIDBase="contraparte-lado" etiquetaGrupo="Lado" />
            ) : null}
            <View style={{ alignItems: 'center', gap: espacio.xs }}>
              <Text style={[tipo.subheadline, { color: c.textSecondary }]}>{lado === 'TE_DEBEN' ? 'Te debe ahora' : 'Le debes ahora'} · {TEXTO_BASE[base]}</Text>
              <CifraVista testID="contraparte-total" cifra={entradaDe(cp, lado, base)} grande centrada />
              <Text testID="contraparte-recuento" style={[tipo.caption, { color: c.textSecondary }]}>
                {filas.length} {filas.length === 1 ? 'posición abierta' : 'posiciones abiertas'}
              </Text>
            </View>
            {liquidar ? (
              <BotonPrimario testID="contraparte-liquidar" titulo="Liquidar" onPress={() => p.onLiquidar?.({ terceroId: terceroId as string, nombre })} />
            ) : null}
            <Text style={[tipo.titleSmall, { color: c.textPrimary }]}>Posiciones abiertas</Text>
            {filas.length === 0 ? (
              <Text testID="contraparte-sin-posiciones" style={[tipo.body, { color: c.textSecondary }]}>No hay posiciones abiertas con detalle en esta lectura.</Text>
            ) : (
              <Tarjeta testID="contraparte-lista">
                {filas.map((x, i) => (
                  <View key={x.id} testID={`posicion-${x.id}`} style={[ef.filaTarjeta, i < filas.length - 1 && { borderBottomColor: c.borderDefault, borderBottomWidth: StyleSheet.hairlineWidth }]}>
                    <View style={{ flex: 1, gap: 2 }}>
                      <View style={{ flexDirection: 'row', alignItems: 'center', gap: espacio.s, flexWrap: 'wrap' }}>
                        <Text style={[tipo.body, { color: c.textPrimary }]}>{x.nombre}</Text>
                        {x.antigua ? (
                          <View testID={`posicion-${x.id}-antigua`} style={[st.marca, { backgroundColor: c.partialSurface }]}>
                            <Text style={[tipo.caption, { color: c.textPrimary }]}>{TEXTO_ANTIGUA}</Text>
                          </View>
                        ) : null}
                      </View>
                      {x.hace ? <Text style={[tipo.caption, { color: c.textSecondary }]}>{x.hace}</Text> : null}
                    </View>
                    <View style={{ flexShrink: 1, maxWidth: '45%' }}>
                      <CifraVista testID={`posicion-${x.id}-cifra`} cifra={x.cifra} />
                    </View>
                  </View>
                ))}
              </Tarjeta>
            )}
            {nota ? <Text testID="contraparte-nota" style={[tipo.caption, { color: c.textSecondary }]}>{nota} {TEXTO_NETO_NO_SALDA}</Text> : null}
          </View>
        ) : null}
        {cp && pestana === 'HISTORICO' ? (
          <View testID="contraparte-historico" style={{ gap: espacio.s }}>
            <EstadoDato estado="NO_DISPONIBLE" detalle={TEXTO_HISTORICO_MAS_ADELANTE} />
          </View>
        ) : null}
        {cp && pestana === 'MAS' ? (
          <View testID="contraparte-mas" style={{ gap: espacio.m }}>
            <Tarjeta>
              <FilaCifra testID="contraparte-mas-te-debe" etiqueta="Te debe" cifra={entradaDe(cp, 'TE_DEBEN', base)} />
              <FilaCifra testID="contraparte-mas-debes" etiqueta="Le debes" cifra={entradaDe(cp, 'DEBES', base)} ultima />
            </Tarjeta>
            <Text testID="contraparte-notas" style={[tipo.caption, { color: c.textSecondary }]}>{TEXTO_NOTAS_MAS_ADELANTE}</Text>
            {cp.actor_id === null ? <Text testID="contraparte-asignar" style={[tipo.caption, { color: c.textSecondary }]}>{TEXTO_ASIGNAR_MAS_ADELANTE}</Text> : null}
            <Text style={[tipo.caption, { color: c.textSecondary }]}>{TEXTO_NETO_NO_SALDA}</Text>
          </View>
        ) : null}
      </ScrollView>
    </View>
  );
}

/** La cifra de un lado de una contraparte en una base (sin lado: «—» con su causa, nunca 0). */
const entradaDe = (cp: Parameters<typeof agregadoLado>[0], lado: LadoDeuda, base: BasePat) => cifraAgregado(agregadoLado(cp, lado, base));

const st = StyleSheet.create({
  entradas: { flexDirection: 'row', gap: espacio.s },
  entrada: { flex: 1, borderRadius: radio.l, padding: espacio.m, gap: espacio.xs, minHeight: TACTIL_MIN + 48 },
  buscador: { minHeight: TACTIL_MIN, borderRadius: radio.m, borderWidth: 1, paddingHorizontal: espacio.m },
  avatar: { width: 40, height: 40, borderRadius: 20, alignItems: 'center', justifyContent: 'center' },
  marca: { borderRadius: radio.pill, paddingHorizontal: espacio.s, paddingVertical: 2 },
});
