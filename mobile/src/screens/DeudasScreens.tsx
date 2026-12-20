// ============================================================
// GAPTO MOBILE 2027
// Fichero: DeudasScreens.tsx
// Ruta: mobile/src/screens/DeudasScreens.tsx
// Descripción: B3-UI · sección E «Mis deudas» (lámina F06-06 PAT v0.18, E1–E5, E8, E10–E13; contrato tanda A v0.2.2 §A3.2 bis L-FIN y §A3.3 W-E11/W-E13; decisiones 04h y 04i):
//   E1/E2 lista (Mi parte / Total; cabecera con el total y su estado; Vigentes / Terminadas + Ordenar; tarjeta con lo pendiente, Intereses 12 m y Fin; «parcial» abre E3; E4 Ordenar; E5 Terminadas);
//   E8/E12 ficha (Resumen · Cuotas · Actividad · Más; Mi parte / Total solo si no es 100 % tuya), E10 Actividad, E11 Más (banco y nombre, cuenta de cargo, condiciones, de quién es, vivienda «Más adelante»);
//   W-E11 (POST …/banco-nombre) y W-E13 (POST …/cuenta-cargo, desde la cuota N; las pagadas no cambian). Tras escribir se relee la ficha (sin optimistic update); un rechazo muestra el mensaje del servidor; un indeterminado pide volver a cargar antes de repetir.
// Fuera: E9 (pagar deslizando, mini-bloque KO-SWIPE-01: la pestaña Cuotas es solo lectura) y E6 / PAT-D (tren 2: la vivienda de cada deuda sale «Más adelante» con su causa).
// Versión: 0.1.0 (F06 TU-F06 B3-UI, rama b3-ui-pat; mandato de auditoría y B3-UI v1.0, PARTE 2; decisión 13g)
// Versión: 0.1.1 (F06 TU-F06 B3-UI · reanclaje, mandato a1747c1c…): el aviso «Guardado» de la ficha usa textPrimary y no positiveText,
//   reservado a HomeScreen (PT-04, AJ-SET-APA-03 Z4); el defecto venía de 69a5aa6 (ds_rol_superficies y apariencia_roles en rojo).
// Versión: 0.2.0 (F06 B3-UI diseño tras S-PROX, rama b3-ui-pat-diseno; decisión 14t-3, D3/D6): las filas de texto, de actividad/cuota y de
// Versión: 0.2.1 (F06 1220 UI · decisión 17ae, prueba iPhone PAT-13): bajo cada deuda, los tres datos van en el orden Cuotas pagadas, Intereses 12 m y Fin (sustituye a «Capital pendiente» de 17ad); sin dato, «—» con «Sin dato».
//   navegación de la ficha de deuda que viven DENTRO de una Tarjeta llevan el relleno horizontal del sistema (espacio.m), como FilaLista;
//   `filaNav` sigue sin relleno en las hojas (fuera de Tarjeta). Solo estilo: ningún dato, lectura ni escritura cambia.
// Versión: 0.2.2 (F06 1220 UI3 · MOCK2, decisión 17as, regla 17ao): las pestañas de la ficha de deuda van en UNA sola línea (`Segmentado unaLinea`).
// ============================================================

import { Ionicons } from '@expo/vector-icons';
import React, { useCallback, useEffect, useState } from 'react';
import { Pressable, ScrollView, StyleSheet, Text, TextInput, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import type { ClienteApi, CuentaElegible, Tercero } from '../api/cliente';
import type { ClienteContratos } from '../api/contratos';
import type { BasePat, ClientePat, CuotaPat, DeudaPat, FichaDeudaPat, ListaDeudasPat } from '../api/patrimonio_pat';
import { CabeceraNavegacion, EstadoDato, Segmentado } from '../components/Basicos';
import { estilosFormulario as ef, Tarjeta } from '../components/Formulario';
import { CifraVista, FilaCifra, HojaPat, SelectorBase } from '../components/Pat';
import { SelectorTercero } from '../components/SelectorTercero';
import { formatearEur } from '../domain/importe';
import {
  cifra,
  cifraAgregado,
  ClaveOrdenDeudas,
  interesesDeuda,
  cuotasPagadasDeuda,
  muestraSelectorBase,
  ORDEN_DEUDAS,
  ordenarDeudas,
  pendienteDeuda,
  queFaltaDeudas,
  SIN_DATO,
  TEXTO_BASE,
  TEXTO_MAS_ADELANTE,
  textoFecha,
  textoMotivo,
  textoPorcentaje,
} from '../domain/pat_vista';
import { useEscala, useTema } from '../theme/tema';
import { espacio, radio, TACTIL_MIN } from '../theme/tokens';

type Carga<T> = { fase: 'CARGANDO' } | { fase: 'ERROR'; mensaje: string } | { fase: 'OK'; datos: T };

const fechaOGuion = (f: string | null) => (f ? textoFecha(f) : SIN_DATO);
const eurOGuion = (x: string | null) => (x === null ? SIN_DATO : formatearEur(x));

// ================================================================== E1–E5 · Mis deudas
export function MisDeudasScreen(p: { pat: ClientePat; base: BasePat; onBase: (b: BasePat) => void; onAtras: () => void; onAbrir: (id: string) => void }) {
  const { tipo } = useEscala();
  const { c } = useTema();
  const inset = useSafeAreaInsets();
  const [carga, setCarga] = useState<Carga<ListaDeudasPat>>({ fase: 'CARGANDO' });
  const [vista, setVista] = useState<'VIGENTES' | 'TERMINADAS'>('VIGENTES');
  const [orden, setOrden] = useState<ClaveOrdenDeudas>('PENDIENTE');
  const [hoja, setHoja] = useState<null | 'ORDENAR' | 'QUE_FALTA'>(null);
  const cargar = useCallback(async () => {
    setCarga({ fase: 'CARGANDO' });
    const r = await p.pat.deudas();
    setCarga(r.tipo === 'OK' ? { fase: 'OK', datos: r.datos } : { fase: 'ERROR', mensaje: r.mensaje });
  }, [p.pat]);
  useEffect(() => {
    void cargar();
  }, [cargar]);
  const datos = carga.fase === 'OK' ? carga.datos : null;
  const lista = datos ? ordenarDeudas(vista === 'VIGENTES' ? datos.financiaciones : datos.terminadas, orden, p.base) : [];
  const total = datos ? cifraAgregado(datos.total_deuda[p.base]) : null;

  return (
    <View testID="pat-deudas" style={{ flex: 1, backgroundColor: c.background }}>
      <CabeceraNavegacion titulo="Mis deudas" atras={{ etiqueta: 'Patrimonio', onPress: p.onAtras }} testIDAtras="pat-deudas-atras" />
      <ScrollView contentContainerStyle={[ef.cuerpo, { paddingBottom: inset.bottom + espacio.xxl }]}>
        <SelectorBase valor={p.base} onCambiar={p.onBase} testIDBase="pat-deudas-base" />
        {carga.fase === 'CARGANDO' ? <EstadoDato testID="pat-deudas-cargando" estado="CARGANDO" /> : null}
        {carga.fase === 'ERROR' ? (
          <Pressable testID="pat-deudas-error" accessibilityRole="button" onPress={() => void cargar()} style={{ minHeight: TACTIL_MIN }}>
            <EstadoDato estado="ERROR_CARGA" detalle={`${carga.mensaje} Tocar para reintentar.`} />
          </Pressable>
        ) : null}
        {datos && total ? (
          <>
            <View style={{ alignItems: 'center', gap: espacio.xs }}>
              <Text style={[tipo.subheadline, { color: c.textSecondary }]}>Pendiente · {TEXTO_BASE[p.base]}</Text>
              <CifraVista testID="pat-deudas-total" cifra={total} grande centrada onQueFalta={() => setHoja('QUE_FALTA')} />
              {p.base === 'TOTAL' && datos.total_deuda.MI_PARTE ? (
                <Text testID="pat-deudas-tu-parte" style={[tipo.caption, { color: c.textSecondary }]}>Tu parte: {cifraAgregado(datos.total_deuda.MI_PARTE).texto}</Text>
              ) : null}
              <Text style={[tipo.caption, { color: c.textSecondary }]}>{datos.financiaciones.length} vigentes · {datos.terminadas.length} terminadas</Text>
            </View>
            <View style={{ flexDirection: 'row', gap: espacio.s }}>
              <View style={{ flex: 2 }}>
                <Segmentado<'VIGENTES' | 'TERMINADAS'> opciones={[{ valor: 'VIGENTES', etiqueta: 'Vigentes' }, { valor: 'TERMINADAS', etiqueta: 'Terminadas' }]}
                  valor={vista} onCambiar={setVista} testIDBase="pat-deudas-vista" etiquetaGrupo="Deudas" />
              </View>
              <Pressable testID="pat-deudas-ordenar" accessibilityRole="button" onPress={() => setHoja('ORDENAR')}
                style={[st.botonOrdenar, { borderColor: c.borderStandard }]}>
                <Ionicons name="swap-vertical-outline" size={18} color={c.accentText} />
                <Text style={[tipo.footnote, { color: c.accentText }]}>Ordenar</Text>
              </Pressable>
            </View>
            {lista.length === 0 ? (
              <Text testID="pat-deudas-vacia" style={[tipo.body, { color: c.textSecondary }]}>{vista === 'VIGENTES' ? 'No tienes deudas vigentes.' : 'No tienes deudas terminadas.'}</Text>
            ) : null}
            {lista.map((d) => <TarjetaDeuda key={d.financiacion_id} d={d} base={p.base} onPress={() => p.onAbrir(d.financiacion_id)} />)}
            <Text testID="pat-deudas-tarjetas" style={[tipo.caption, { color: c.textSecondary }]}>
              Tarjetas y descubiertos: no se incluyen todavía. {textoMotivo('TARJETA_FUERA_HASTA_F07')}
            </Text>
          </>
        ) : null}
      </ScrollView>
      {hoja === 'ORDENAR' ? (
        <HojaPat titulo="Ordenar por" testID="hoja-ordenar-deudas" onCerrar={() => setHoja(null)}>
          {ORDEN_DEUDAS.map((o) => (
            <Pressable key={o.clave} testID={`ordenar-deuda-${o.clave}`} accessibilityRole="radio" accessibilityState={{ selected: orden === o.clave }}
              onPress={() => { setOrden(o.clave); setHoja(null); }} style={st.filaNav}>
              <Text style={[tipo.body, { color: c.textPrimary, flex: 1 }]}>{o.titulo}</Text>
              {orden === o.clave ? <Ionicons name="checkmark" size={20} color={c.accentText} /> : null}
            </Pressable>
          ))}
          <Text style={[tipo.caption, { color: c.textSecondary }]}>Una deuda sin dato va al final con «—».</Text>
        </HojaPat>
      ) : null}
      {hoja === 'QUE_FALTA' && datos ? (
        <HojaPat titulo="Qué falta" testID="hoja-que-falta-deudas" onCerrar={() => setHoja(null)}>
          {queFaltaDeudas(datos.financiaciones, p.base).map((x, i) => (
            <View key={`${x.nombre}-${i}`} testID={`que-falta-deuda-${i}`} style={{ gap: 2 }}>
              <Text style={[tipo.bodyEmphasis, { color: c.textPrimary }]}>{x.nombre}</Text>
              <Text style={[tipo.footnote, { color: c.textSecondary }]}>{x.causa}</Text>
            </View>
          ))}
          {queFaltaDeudas(datos.financiaciones, p.base).length === 0 ? <Text style={[tipo.body, { color: c.textSecondary }]}>No falta nada.</Text> : null}
        </HojaPat>
      ) : null}
    </View>
  );
}

function TarjetaDeuda({ d, base, onPress }: { d: DeudaPat; base: BasePat; onPress: () => void }) {
  const { tipo } = useEscala();
  const { c } = useTema();
  const pend = pendienteDeuda(d, base);
  const int = interesesDeuda(d, base);
  const cuotas = cuotasPagadasDeuda(d);
  const pct = textoPorcentaje(d.porcentaje_propio);
  return (
    <Pressable testID={`deuda-${d.financiacion_id}`} accessibilityRole="button" accessibilityLabel={`${d.nombre}. Pendiente ${pend.texto}`} onPress={onPress}
      style={({ pressed }) => [st.tarjeta, { backgroundColor: c.surfacePrimary, borderColor: c.borderDefault, opacity: pressed ? 0.8 : 1 }]}>
      <View style={{ flexDirection: 'row', alignItems: 'flex-start', gap: espacio.s }}>
        <View style={{ flex: 1 }}>
          <Text style={[tipo.bodyEmphasis, { color: c.textPrimary }]}>{d.nombre}</Text>
          <Text style={[tipo.caption, { color: c.textSecondary }]}>
            {d.financiador?.nombre ?? 'Banco: sin indicar'}{pct && Number(d.porcentaje_propio) !== 100 ? ` · ${pct} tuya` : ''}{d.terminada ? ' · Terminada' : ''}
          </Text>
        </View>
        <CifraVista testID={`deuda-${d.financiacion_id}-pendiente`} cifra={pend} />
      </View>
      <View style={{ flexDirection: 'row', gap: espacio.s }}>
        <DatoDeuda etiqueta="Cuotas pagadas" texto={cuotas.texto} etiqueta2={cuotas.etiqueta} testID={`deuda-${d.financiacion_id}-cuotas`} />
        <DatoDeuda etiqueta="Intereses 12 m" texto={int.texto} etiqueta2={int.etiqueta} testID={`deuda-${d.financiacion_id}-intereses`} />
        <DatoDeuda etiqueta="Fin" texto={fechaOGuion(d.fecha_fin_prevista)} testID={`deuda-${d.financiacion_id}-fin`} />
      </View>
    </Pressable>
  );
}

function DatoDeuda(p: { etiqueta: string; texto: string; testID: string; etiqueta2?: string | null }) {
  const { tipo } = useEscala();
  const { c } = useTema();
  return (
    <View testID={p.testID} style={{ flex: 1, alignItems: 'center' }}>
      <Text style={[tipo.caption, { color: c.textSecondary }]}>{p.etiqueta}</Text>
      <Text testID={`${p.testID}-texto`} style={[tipo.footnote, { color: c.textPrimary, fontWeight: '600' }]}>{p.texto}</Text>
      {p.etiqueta2 ? <Text testID={`${p.testID}-etiqueta`} style={[tipo.caption, { color: c.textSecondary }]}>{p.etiqueta2}</Text> : null}
    </View>
  );
}

// ================================================================== E8 / E12 · ficha de la deuda
type PestanaDeuda = 'RESUMEN' | 'CUOTAS' | 'ACTIVIDAD' | 'MAS';
type Aviso = { tipo: 'OK' | 'AVISO'; texto: string } | null;

export function FichaDeudaScreen(p: {
  pat: ClientePat;
  cliente: ClienteApi;
  contratos: ClienteContratos;
  nuevoId: () => string;
  id: string;
  baseInicial: BasePat;
  etiquetaAtras: string;
  onAtras: () => void;
}) {
  const { tipo } = useEscala();
  const { c } = useTema();
  const inset = useSafeAreaInsets();
  const [carga, setCarga] = useState<Carga<FichaDeudaPat>>({ fase: 'CARGANDO' });
  const [pestana, setPestana] = useState<PestanaDeuda>('RESUMEN');
  const [base, setBase] = useState<BasePat>(p.baseInicial);
  const [hoja, setHoja] = useState<null | 'BANCO_NOMBRE' | 'CUENTA_CARGO'>(null);
  const [aviso, setAviso] = useState<Aviso>(null);
  const cargar = useCallback(async (silencioso = false) => {
    if (!silencioso) setCarga({ fase: 'CARGANDO' });
    const r = await p.pat.deuda(p.id);
    if (r.tipo === 'OK') setCarga({ fase: 'OK', datos: r.datos });
    else if (!silencioso) setCarga({ fase: 'ERROR', mensaje: r.mensaje });
  }, [p.pat, p.id]);
  useEffect(() => {
    void cargar();
  }, [cargar]);
  const d = carga.fase === 'OK' ? carga.datos : null;
  const selector = d ? muestraSelectorBase(d.porcentaje_propio) : false;
  const baseEf: BasePat = selector ? base : 'MI_PARTE';
  const pagadas = d ? d.cuotas.filter((q) => q.estado === 'PAGADA') : [];
  const porPagar = d ? d.cuotas.filter((q) => q.estado !== 'PAGADA') : [];
  const proxima = porPagar[0] ?? null;
  const interesPorHecho = new Map((d?.cuotas ?? []).filter((q) => q.hecho_pago_id).map((q) => [q.hecho_pago_id as string, q]));

  return (
    <View testID="pat-ficha-deuda" style={{ flex: 1, backgroundColor: c.background }}>
      <CabeceraNavegacion titulo={d?.nombre ?? 'Deuda'} atras={{ etiqueta: p.etiquetaAtras, onPress: p.onAtras }} testIDAtras="pat-ficha-deuda-atras" />
      <ScrollView contentContainerStyle={[ef.cuerpo, { paddingBottom: inset.bottom + espacio.xxl }]}>
        {carga.fase === 'CARGANDO' ? <EstadoDato testID="pat-ficha-deuda-cargando" estado="CARGANDO" /> : null}
        {carga.fase === 'ERROR' ? (
          <Pressable testID="pat-ficha-deuda-error" accessibilityRole="button" onPress={() => void cargar()} style={{ minHeight: TACTIL_MIN }}>
            <EstadoDato estado="ERROR_CARGA" detalle={`${carga.mensaje} Tocar para reintentar.`} />
          </Pressable>
        ) : null}
        {d ? (
          <>
            <Text testID="pat-ficha-deuda-linea" style={[tipo.footnote, { color: c.textSecondary, textAlign: 'center' }]}>
              Préstamo: {d.porcentaje_propio === null ? 'de quién es: sin saber' : Number(d.porcentaje_propio) === 100 ? '100 % tuyo' : `${textoPorcentaje(d.porcentaje_propio)} tuyo`}
              {d.terminada ? ' · Terminado' : ''}
            </Text>
            {aviso ? (
              <Text testID="pat-ficha-deuda-aviso" style={[tipo.footnote, { color: aviso.tipo === 'OK' ? c.textPrimary : c.warningText, textAlign: 'center' }]}>{aviso.texto}</Text>
            ) : null}
            <Segmentado<PestanaDeuda>
              opciones={[{ valor: 'RESUMEN', etiqueta: 'Resumen' }, { valor: 'CUOTAS', etiqueta: 'Cuotas' }, { valor: 'ACTIVIDAD', etiqueta: 'Actividad' }, { valor: 'MAS', etiqueta: 'Más' }]}
              unaLinea valor={pestana} onCambiar={setPestana} testIDBase="pat-deuda-pestana" etiquetaGrupo="Pestañas" />
            {selector && (pestana === 'RESUMEN') ? <SelectorBase valor={base} onCambiar={setBase} testIDBase="pat-deuda-base" /> : null}

            {pestana === 'RESUMEN' ? (
              <View testID="pat-deuda-resumen" style={{ gap: espacio.m }}>
                <View style={{ alignItems: 'center', gap: espacio.xs }}>
                  <Text style={[tipo.subheadline, { color: c.textSecondary }]}>Pendiente · {TEXTO_BASE[baseEf]}</Text>
                  <CifraVista testID="pat-deuda-pendiente" cifra={pendienteDeuda(d, baseEf)} grande centrada />
                </View>
                <Tarjeta>
                  <FilaCifra testID="pat-deuda-intereses" etiqueta="Intereses 12 m" cifra={interesesDeuda(d, baseEf)} nota="Pagados en los últimos 12 meses." />
                  <FilaCifra testID="pat-deuda-capital" etiqueta="Capital contratado" cifra={cifra({ estado: d.capital_contratado === null ? 'DESCONOCIDO' : 'CONOCIDO', importe: d.capital_contratado, motivos: [] })} nota="Del préstamo entero." />
                  <FilaCifra testID="pat-deuda-proxima" etiqueta="Próxima cuota" nota={proxima ? `Nº ${proxima.numero} · ${textoFecha(proxima.vencimiento)} · préstamo entero` : 'No queda ninguna'}
                    cifra={cifra({ estado: proxima?.cuota ? 'CONOCIDO' : 'NO_APLICA', importe: proxima?.cuota ?? null, motivos: [] })} />
                  <View style={st.filaTexto}>
                    <Text style={[tipo.body, { color: c.textPrimary, flex: 1 }]}>Cuotas pagadas</Text>
                    <Text testID="pat-deuda-pagadas" style={[tipo.body, { color: c.textPrimary }]}>{pagadas.length} de {d.cuotas.length}</Text>
                  </View>
                  <View style={st.filaTexto}>
                    <Text style={[tipo.body, { color: c.textPrimary, flex: 1 }]}>Fin previsto</Text>
                    <Text style={[tipo.body, { color: c.textPrimary }]}>{fechaOGuion(d.fecha_fin_prevista)}</Text>
                  </View>
                  <FilaCifra testID="pat-deuda-vivienda" etiqueta="Vivienda" ultima cifra={cifra({ estado: 'MAS_ADELANTE', importe: null, motivos: [d.vivienda.motivo] })} />
                </Tarjeta>
              </View>
            ) : null}

            {pestana === 'CUOTAS' ? (
              <View testID="pat-deuda-cuotas" style={{ gap: espacio.s }}>
                <Text style={[tipo.caption, { color: c.textSecondary }]}>El cuadro del banco, del préstamo entero. Pagar deslizando llegará con su bloque: hoy se paga desde la hipoteca de la vivienda.</Text>
                <Tarjeta>
                  {[...porPagar.slice(0, 3), ...pagadas.slice(-3).reverse()].map((q, i, arr) => <FilaCuota key={q.numero} q={q} ultima={i === arr.length - 1} />)}
                </Tarjeta>
                {d.cuotas.length === 0 ? <Text testID="pat-deuda-sin-cuotas" style={[tipo.body, { color: c.textSecondary }]}>No hay cuadro de cuotas.</Text> : null}
              </View>
            ) : null}

            {pestana === 'ACTIVIDAD' ? (
              <View testID="pat-deuda-actividad" style={{ gap: espacio.s }}>
                <Text style={[tipo.caption, { color: c.textSecondary }]}>Solo lo que pasó. Importes del préstamo entero.</Text>
                {d.actividad.length === 0 ? <Text testID="pat-deuda-sin-actividad" style={[tipo.body, { color: c.textSecondary }]}>Aún no hay nada registrado.</Text> : null}
                {d.actividad.length > 0 ? (
                  <Tarjeta>
                    {d.actividad.map((a, i) => {
                      const q = interesPorHecho.get(a.hecho_id);
                      return (
                        <View key={a.hecho_id} testID={`actividad-${a.hecho_id}`}
                          style={[st.filaActividad, i < d.actividad.length - 1 && { borderBottomColor: c.borderDefault, borderBottomWidth: StyleSheet.hairlineWidth }]}>
                          <View style={{ flexDirection: 'row' }}>
                            <Text style={[tipo.body, { color: c.textPrimary, flex: 1 }]}>{a.concepto ?? (q ? `Cuota ${q.numero}` : 'Movimiento')}</Text>
                            <Text style={[tipo.body, { color: c.textPrimary }]}>{eurOGuion(a.importe)}</Text>
                          </View>
                          <Text style={[tipo.caption, { color: c.textSecondary }]}>
                            {textoFecha(a.fecha)}{q ? ` · capital ${eurOGuion(q.capital)} · intereses ${eurOGuion(q.interes)}` : ''}
                          </Text>
                        </View>
                      );
                    })}
                  </Tarjeta>
                ) : null}
              </View>
            ) : null}

            {pestana === 'MAS' ? (
              <View testID="pat-deuda-mas" style={{ gap: espacio.m }}>
                <Tarjeta>
                  <Pressable testID="pat-deuda-banco-nombre" accessibilityRole="button" disabled={d.terminada} onPress={() => { setAviso(null); setHoja('BANCO_NOMBRE'); }}
                    style={[st.filaNavTarjeta, { borderBottomColor: c.borderDefault, borderBottomWidth: StyleSheet.hairlineWidth, opacity: d.terminada ? 0.5 : 1 }]}>
                    <Ionicons name="business-outline" size={22} color={c.accentText} />
                    <View style={{ flex: 1 }}>
                      <Text style={[tipo.body, { color: c.textPrimary }]}>Banco y nombre</Text>
                      <Text testID="pat-deuda-banco" style={[tipo.caption, { color: c.textSecondary }]}>Banco: {d.mas.banco?.nombre ?? 'Sin indicar'}</Text>
                    </View>
                    <Ionicons name="chevron-forward" size={18} color={c.textSecondary} />
                  </Pressable>
                  <Pressable testID="pat-deuda-cuenta-cargo" accessibilityRole="button" disabled={d.terminada || porPagar.length === 0} onPress={() => { setAviso(null); setHoja('CUENTA_CARGO'); }}
                    style={[st.filaNavTarjeta, { opacity: d.terminada || porPagar.length === 0 ? 0.5 : 1 }]}>
                    <Ionicons name="card-outline" size={22} color={c.accentText} />
                    <View style={{ flex: 1 }}>
                      <Text style={[tipo.body, { color: c.textPrimary }]}>Cuenta de cargo</Text>
                      <Text style={[tipo.caption, { color: c.textSecondary }]}>Desde una cuota; las pagadas no cambian.</Text>
                    </View>
                    <Ionicons name="chevron-forward" size={18} color={c.textSecondary} />
                  </Pressable>
                </Tarjeta>
                <Text style={[tipo.footnote, { color: c.textSecondary }]}>Solo lectura</Text>
                <Tarjeta>
                  <View style={st.filaTexto}>
                    <Text style={[tipo.body, { color: c.textPrimary, flex: 1 }]}>Tipo</Text>
                    <Text style={[tipo.body, { color: c.textPrimary }]}>{d.tipo_financiacion}</Text>
                  </View>
                  <View style={st.filaTexto}>
                    <Text style={[tipo.body, { color: c.textPrimary, flex: 1 }]}>Desde</Text>
                    <Text style={[tipo.body, { color: c.textPrimary }]}>{fechaOGuion(d.fecha_inicio)}</Text>
                  </View>
                  <View testID="pat-deuda-titularidad" style={st.filaTexto}>
                    <Text style={[tipo.body, { color: c.textPrimary, flex: 1 }]}>De quién es</Text>
                    <Text style={[tipo.body, { color: c.textPrimary, flexShrink: 1, textAlign: 'right' }]}>
                      {d.mas.titularidad.length === 0 ? 'Sin indicar' : d.mas.titularidad.map((t) => `${t.yo ? 'Tú' : t.nombre ?? 'Otro'} ${textoPorcentaje(t.porcentaje)}`).join(' · ')}
                    </Text>
                  </View>
                  <FilaCifra testID="pat-deuda-mas-vivienda" etiqueta="Vivienda" cifra={cifra({ estado: 'MAS_ADELANTE', importe: null, motivos: [d.vivienda.motivo] })} />
                  <View style={[st.filaTexto, { opacity: 0.5 }]}>
                    <Text style={[tipo.body, { color: c.textSecondary, flex: 1 }]}>Amortizar o cancelar · Documentos</Text>
                    <Text style={[tipo.caption, { color: c.textSecondary }]}>{TEXTO_MAS_ADELANTE}</Text>
                  </View>
                </Tarjeta>
              </View>
            ) : null}
          </>
        ) : null}
      </ScrollView>
      {hoja === 'BANCO_NOMBRE' && d ? (
        <HojaBancoNombre d={d} pat={p.pat} cliente={p.cliente} contratos={p.contratos} nuevoId={p.nuevoId}
          onCerrar={() => setHoja(null)} onHecho={(a) => { setHoja(null); setAviso(a); void cargar(true); }} />
      ) : null}
      {hoja === 'CUENTA_CARGO' && d ? (
        <HojaCuentaCargo d={d} porPagar={porPagar} pat={p.pat} cliente={p.cliente} nuevoId={p.nuevoId}
          onCerrar={() => setHoja(null)} onHecho={(a) => { setHoja(null); setAviso(a); void cargar(true); }} />
      ) : null}
    </View>
  );
}

function FilaCuota({ q, ultima }: { q: CuotaPat; ultima: boolean }) {
  const { tipo } = useEscala();
  const { c } = useTema();
  const estado = q.estado === 'PAGADA' ? 'Pagada' : q.estado === 'VENCIDA' ? 'Vencida' : q.estado === 'PENDIENTE' ? 'Por pagar' : 'Sin previsión';
  return (
    <View testID={`cuota-${q.numero}`} style={[st.filaActividad, !ultima && { borderBottomColor: c.borderDefault, borderBottomWidth: StyleSheet.hairlineWidth }]}>
      <View style={{ flexDirection: 'row' }}>
        <Text style={[tipo.body, { color: c.textPrimary, flex: 1 }]}>Cuota {q.numero} · {textoFecha(q.vencimiento)}</Text>
        <Text style={[tipo.body, { color: c.textPrimary }]}>{eurOGuion(q.cuota)}</Text>
      </View>
      <Text style={[tipo.caption, { color: q.estado === 'VENCIDA' ? c.warningText : c.textSecondary }]}>{estado} · capital {eurOGuion(q.capital)} · intereses {eurOGuion(q.interes)}</Text>
    </View>
  );
}

/** Resultado de una escritura de la ficha: OK, rechazo con el mensaje del servidor o indeterminado. */
function avisoDe(r: { tipo: 'OK' } | { tipo: 'RECHAZADO'; mensaje: string } | { tipo: 'INDETERMINADO'; mensaje: string }, ok: string): Aviso {
  if (r.tipo === 'OK') return { tipo: 'OK', texto: ok };
  return { tipo: 'AVISO', texto: r.mensaje };
}

/** W-E11: banco (solo terceros con rol de banco) y nombre. */
function HojaBancoNombre(p: {
  d: FichaDeudaPat;
  pat: ClientePat;
  cliente: ClienteApi;
  contratos: ClienteContratos;
  nuevoId: () => string;
  onCerrar: () => void;
  onHecho: (a: Aviso) => void;
}) {
  const { tipo } = useEscala();
  const { c } = useTema();
  const [nombre, setNombre] = useState(p.d.mas.nombre);
  const [banco, setBanco] = useState<{ tercero_id: string; nombre: string } | null>(
    p.d.mas.banco?.tercero_id ? { tercero_id: p.d.mas.banco.tercero_id, nombre: p.d.mas.banco.nombre ?? SIN_DATO } : null,
  );
  const [selector, setSelector] = useState(false);
  const [enviando, setEnviando] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [intencion] = useState(p.nuevoId);
  const cambiaNombre = nombre.trim() !== p.d.mas.nombre;
  const cambiaBanco = (banco?.tercero_id ?? null) !== (p.d.mas.banco?.tercero_id ?? null);
  const marcarBanco = async (t: Tercero): Promise<boolean> => {
    const r = await p.contratos.anadirRoles(t.id, { intencion_id: p.nuevoId(), row_version_esperada: t.row_version, anadir: ['ENTIDAD_FINANCIERA'] });
    return r.tipo === 'OK';
  };
  if (selector)
    return (
      <View style={StyleSheet.absoluteFill}>
        <SelectorTercero cliente={p.cliente} nuevoId={p.nuevoId} titulo="Banco" seleccionadoId={banco?.tercero_id ?? null}
          soloBancos={{ marcar: marcarBanco }} onCerrar={() => setSelector(false)}
          onElegir={(t) => { if (t) setBanco({ tercero_id: t.id, nombre: t.nombre }); setSelector(false); }} />
      </View>
    );
  const guardar = async () => {
    if (!cambiaNombre && !cambiaBanco) return;
    setEnviando(true);
    setError(null);
    const r = await p.pat.bancoNombre(p.d.financiacion_id, {
      intencion_id: intencion, row_version: p.d.mas.row_version,
      ...(cambiaNombre ? { nombre: nombre.trim() } : {}), ...(cambiaBanco ? { banco_tercero_id: banco?.tercero_id ?? null } : {}),
    });
    setEnviando(false);
    if (r.tipo === 'OK') p.onHecho(avisoDe(r, 'Guardado.'));
    else setError(r.mensaje);
  };
  return (
    <HojaPat titulo="Banco y nombre" testID="hoja-banco-nombre" onCerrar={p.onCerrar}>
      <Text style={[tipo.footnote, { color: c.textSecondary }]}>Nombre</Text>
      <TextInput testID="banco-nombre-nombre" value={nombre} onChangeText={setNombre} maxLength={160} accessibilityLabel="Nombre de la deuda"
        style={[tipo.body, st.campo, { color: c.textPrimary, borderColor: c.borderStandard, backgroundColor: c.surfacePrimary }]} />
      <Text style={[tipo.footnote, { color: c.textSecondary }]}>Banco</Text>
      <Pressable testID="banco-nombre-banco" accessibilityRole="button" onPress={() => setSelector(true)}
        style={[st.campo, { borderColor: c.borderStandard, backgroundColor: c.surfacePrimary, flexDirection: 'row', alignItems: 'center' }]}>
        <Text style={[tipo.body, { color: banco ? c.textPrimary : c.textSecondary, flex: 1 }]}>{banco?.nombre ?? 'Sin indicar'}</Text>
        <Ionicons name="chevron-forward" size={18} color={c.textSecondary} />
      </Pressable>
      {error ? <Text testID="banco-nombre-error" style={[tipo.footnote, { color: c.warningText }]}>{error}</Text> : null}
      <Pressable testID="banco-nombre-guardar" accessibilityRole="button" accessibilityState={{ disabled: enviando || (!cambiaNombre && !cambiaBanco) }}
        disabled={enviando || (!cambiaNombre && !cambiaBanco)} onPress={() => void guardar()}
        style={[st.botonGuardar, { backgroundColor: !cambiaNombre && !cambiaBanco ? c.surfaceSecondary : c.accent }]}>
        <Text style={[tipo.bodyEmphasis, { color: !cambiaNombre && !cambiaBanco ? c.textSecondary : c.onAccent }]}>{enviando ? 'Guardando…' : 'Guardar'}</Text>
      </Pressable>
    </HojaPat>
  );
}

/** W-E13 (E13): nueva cuenta y desde qué cuota; las pagadas no cambian. */
function HojaCuentaCargo(p: {
  d: FichaDeudaPat;
  porPagar: CuotaPat[];
  pat: ClientePat;
  cliente: ClienteApi;
  nuevoId: () => string;
  onCerrar: () => void;
  onHecho: (a: Aviso) => void;
}) {
  const { tipo } = useEscala();
  const { c } = useTema();
  const [desde, setDesde] = useState<CuotaPat>(p.porPagar[0]);
  const [cuentas, setCuentas] = useState<CuentaElegible[] | null>(null);
  const [cuenta, setCuenta] = useState<string | null>(null);
  const [enviando, setEnviando] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [intencion] = useState(p.nuevoId);
  useEffect(() => {
    let vivo = true;
    setCuentas(null);
    void p.cliente.cuentasElegibles('GASTO', desde.vencimiento).then((r) => vivo && setCuentas(r.tipo === 'OK' ? r.datos.cuentas : []));
    return () => {
      vivo = false;
    };
  }, [desde.vencimiento]);
  const indice = p.porPagar.indexOf(desde);
  const guardar = async () => {
    if (!cuenta) return;
    setEnviando(true);
    setError(null);
    const r = await p.pat.cuentaCargo(p.d.financiacion_id, { intencion_id: intencion, row_version: p.d.mas.row_version, desde_cuota: desde.numero, cuenta_id: cuenta });
    setEnviando(false);
    if (r.tipo === 'OK') p.onHecho({ tipo: 'OK', texto: `Las cuotas desde la ${desde.numero} saldrán de la cuenta nueva.` });
    else setError(r.mensaje);
  };
  return (
    <HojaPat titulo="Cambiar la cuenta de cargo" testID="hoja-cuenta-cargo" onCerrar={p.onCerrar}>
      <Text style={[tipo.footnote, { color: c.textSecondary }]}>Desde la cuota</Text>
      <View style={{ flexDirection: 'row', alignItems: 'center', gap: espacio.s }}>
        <Pressable testID="cuenta-cargo-anterior" accessibilityRole="button" accessibilityLabel="Cuota anterior" disabled={indice <= 0}
          onPress={() => { setDesde(p.porPagar[indice - 1]); setCuenta(null); }} style={[st.redondo, { opacity: indice <= 0 ? 0.4 : 1 }]}>
          <Ionicons name="chevron-back" size={18} color={c.accentText} />
        </Pressable>
        <Text testID="cuenta-cargo-desde" style={[tipo.body, { color: c.textPrimary, flex: 1, textAlign: 'center' }]}>Nº {desde.numero} · {textoFecha(desde.vencimiento)}</Text>
        <Pressable testID="cuenta-cargo-siguiente" accessibilityRole="button" accessibilityLabel="Cuota siguiente" disabled={indice >= p.porPagar.length - 1}
          onPress={() => { setDesde(p.porPagar[indice + 1]); setCuenta(null); }} style={[st.redondo, { opacity: indice >= p.porPagar.length - 1 ? 0.4 : 1 }]}>
          <Ionicons name="chevron-forward" size={18} color={c.accentText} />
        </Pressable>
      </View>
      <Text style={[tipo.caption, { color: c.textSecondary }]}>Las cuotas ya pagadas no cambian.</Text>
      <Text style={[tipo.footnote, { color: c.textSecondary }]}>Nueva cuenta</Text>
      {cuentas === null ? <EstadoDato estado="CARGANDO" /> : null}
      {cuentas && cuentas.length === 0 ? <Text testID="cuenta-cargo-sin-cuentas" style={[tipo.body, { color: c.textSecondary }]}>Ninguna cuenta puede pagar gastos en esa fecha.</Text> : null}
      {(cuentas ?? []).map((k) => (
        <Pressable key={k.cuenta_id} testID={`cuenta-cargo-${k.cuenta_id}`} accessibilityRole="radio" accessibilityState={{ selected: cuenta === k.cuenta_id }}
          onPress={() => setCuenta(k.cuenta_id)} style={[st.filaNav, { borderBottomColor: c.borderDefault, borderBottomWidth: StyleSheet.hairlineWidth }]}>
          <Ionicons name={cuenta === k.cuenta_id ? 'radio-button-on' : 'radio-button-off'} size={20} color={c.accentText} />
          <Text style={[tipo.body, { color: c.textPrimary, flex: 1 }]}>{k.nombre}</Text>
          {desde.cuenta_cargo_id === k.cuenta_id ? <Text style={[tipo.caption, { color: c.textSecondary }]}>actual</Text> : null}
        </Pressable>
      ))}
      {error ? <Text testID="cuenta-cargo-error" style={[tipo.footnote, { color: c.warningText }]}>{error}</Text> : null}
      <Pressable testID="cuenta-cargo-guardar" accessibilityRole="button" accessibilityState={{ disabled: !cuenta || enviando }} disabled={!cuenta || enviando} onPress={() => void guardar()}
        style={[st.botonGuardar, { backgroundColor: cuenta ? c.accent : c.surfaceSecondary }]}>
        <Text style={[tipo.bodyEmphasis, { color: cuenta ? c.onAccent : c.textSecondary }]}>{enviando ? 'Guardando…' : 'Cambiar'}</Text>
      </Pressable>
    </HojaPat>
  );
}

const st = StyleSheet.create({
  filaNav: { flexDirection: 'row', alignItems: 'center', gap: espacio.m, minHeight: TACTIL_MIN + 8 },
  /** D3/D6: filas DENTRO de una Tarjeta (sin relleno propio): el relleno horizontal del sistema, como FilaLista. */
  filaNavTarjeta: { flexDirection: 'row', alignItems: 'center', gap: espacio.m, minHeight: TACTIL_MIN + 8, paddingHorizontal: espacio.m },
  filaTexto: { flexDirection: 'row', alignItems: 'center', gap: espacio.m, minHeight: TACTIL_MIN, paddingHorizontal: espacio.m },
  filaActividad: { paddingVertical: espacio.s, paddingHorizontal: espacio.m, gap: 2 },
  tarjeta: { borderRadius: radio.l, borderWidth: StyleSheet.hairlineWidth, padding: espacio.m, gap: espacio.s },
  botonOrdenar: { flex: 1, minHeight: TACTIL_MIN, borderRadius: radio.m, borderWidth: 1, flexDirection: 'row', alignItems: 'center', justifyContent: 'center', gap: 4 },
  redondo: { width: TACTIL_MIN, height: TACTIL_MIN, borderRadius: TACTIL_MIN / 2, alignItems: 'center', justifyContent: 'center' },
  campo: { minHeight: TACTIL_MIN, borderRadius: radio.m, borderWidth: 1, paddingHorizontal: espacio.m },
  botonGuardar: { minHeight: 52, borderRadius: radio.m, alignItems: 'center', justifyContent: 'center' },
});
