// ============================================================
// GAPTO MOBILE 2027
// Fichero: CuentasPatScreens.tsx
// Ruta: mobile/src/screens/CuentasPatScreens.tsx
// Descripción: «Cuentas» de Patrimonio como pantalla y ficha de cuenta (decisiones 17w y 17at; lámina MOCK_17w v0.1 validada; patrón de fichas de 17be). Sustituye a la hoja inferior del Resumen (que sigue como respaldo si el contenedor no da la navegación).
//   Lista: cabecera con lo que suman las cuentas en la base elegida, «Suman en tu patrimonio» y «No incluidas» (la tarjeta de crédito: «Más adelante»); cada fila abre su ficha.
//   Ficha, pestañas Resumen · Movimientos · Más: Resumen con el saldo registrado (100 %), Mi parte si es compartida, titularidad y, en la tarjeta, Deuda y Disponible «Más adelante» (17at P3); Movimientos de solo lectura (GET /v1/cuentas/{id}/movimientos, con página); Más con participación (solo lectura, 17at P4), capacidades (solo lectura), «Editar nombre y banco» (EditarCuentaScreen, solo si el servidor da la ficha y la cuenta está activa) e historial de cambios de capacidades.
//   Fuera de la v1 (17at): Evolución, Ajustar saldo, Cerrar cuenta, Notas, participación editable y buscar en los movimientos (requieren servidor, tren 2).
// Versión: 0.1.0 (F06 1221 CLI · decisiones 17w y 17at, regla 17ao)
// ============================================================

import React, { useCallback, useEffect, useState } from 'react';
import { Pressable, RefreshControl, ScrollView, StyleSheet, Text, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import type { CapacidadNodo, ClienteApi, EntradaHistorialCapacidad, Respuesta } from '../api/cliente';
import type { ClienteContratos } from '../api/contratos';
import type { ClienteCuentas, FichaCuenta } from '../api/cuentas';
import type { MovimientosCuenta } from '../api/patrimonio_b3';
import type { BasePat, ClientePat } from '../api/patrimonio_pat';
import { BotonTexto, CabeceraNavegacion, EstadoDato, Segmentado } from '../components/Basicos';
import { estilosFormulario as ef, Tarjeta } from '../components/Formulario';
import { CifraVista, FilaCifra, FilaNav, SelectorBase } from '../components/Pat';
import { lineaHistorial, TEXTO_HISTORIAL_VACIO } from '../domain/capacidades';
import {
  cifraCuentas, componenteCuenta, filasCuentas, FilaCuenta, PESTANAS_CUENTA, PestanaCuenta, puedeEditar, resumenCuenta, subtituloCuenta,
  TEXTO_CUENTA_NO_ENCONTRADA, TEXTO_EDITAR_NO_DISPONIBLE, TEXTO_MAS_ADELANTE_TREN2, TEXTO_SIN_CUENTAS_QUE_SUMAN, textoSiNo,
} from '../domain/cuentas_vista';
import { diaMesAnioIso } from '../domain/fechas';
import { TEXTO_BASE, TEXTO_MAS_ADELANTE } from '../domain/pat_vista';
import { conceptoPresentado } from '../domain/titulos_dia';
import { useEscala, useTema } from '../theme/tema';
import { espacio, TACTIL_MIN } from '../theme/tokens';
import { EditarCuentaScreen } from './EditarCuentaScreen';
import { importeMovimiento } from './MovimientosCuentaScreen';
import { CargaPat, EstadoCargaPat, usarResumenPat } from './PatAuxiliar';

// ================================================================== lista
export function CuentasPatScreen(p: {
  pat: ClientePat;
  hoy: string;
  base: BasePat;
  onBase: (b: BasePat) => void;
  onAtras: () => void;
  onAbrir: (id: string, nombre: string) => void;
}) {
  const { tipo } = useEscala();
  const { c } = useTema();
  const inset = useSafeAreaInsets();
  const { carga, cargar, refrescando, refrescar } = usarResumenPat(p.pat, p.hoy);
  const neto = carga.fase === 'OK' ? carga.datos.neto : null;
  const { incluidas, noIncluidas } = neto ? filasCuentas(neto, p.base) : { incluidas: [], noIncluidas: [] };
  const fila = (f: FilaCuenta, ultima: boolean) => (
    <FilaCifra key={f.id} testID={`cuenta-${f.id}`} etiqueta={f.nombre} cifra={f.cifra} nota={f.nota ?? undefined} ultima={ultima} onPress={() => p.onAbrir(f.id, f.nombre)} />
  );
  return (
    <View testID="cuentas-pat" style={{ flex: 1, backgroundColor: c.background }}>
      <CabeceraNavegacion titulo="Cuentas" atras={{ etiqueta: 'Patrimonio', onPress: p.onAtras }} testIDAtras="cuentas-pat-atras" />
      <ScrollView testID="cuentas-pat-scroll" contentContainerStyle={[ef.cuerpo, { paddingBottom: inset.bottom + espacio.xxl }]}
        refreshControl={<RefreshControl testID="cuentas-pat-refresco" refreshing={refrescando} onRefresh={() => void refrescar()} />}>
        <SelectorBase valor={p.base} onCambiar={p.onBase} testIDBase="cuentas-pat-base" />
        {carga.fase !== 'OK' ? <EstadoCargaPat carga={carga} onReintentar={() => void cargar()} testID="cuentas-pat" /> : null}
        {neto?.estado === 'NO_APLICA' || (neto && !neto.bases) ? <EstadoDato testID="cuentas-pat-no-aplica" estado="NO_DISPONIBLE" detalle="Las cuentas no se pueden calcular para esta fecha." /> : null}
        {neto && neto.bases ? (
          <>
            <View style={{ alignItems: 'center', gap: espacio.xs }}>
              <Text style={[tipo.subheadline, { color: c.textSecondary }]}>Cuentas · {TEXTO_BASE[p.base]}</Text>
              <CifraVista testID="cuentas-pat-total" cifra={cifraCuentas(neto, p.base)} grande centrada />
              <Text style={[tipo.caption, { color: c.textSecondary }]}>Suman en tu patrimonio</Text>
            </View>
            {incluidas.length === 0 ? <Text testID="cuentas-pat-vacia" style={[tipo.body, { color: c.textSecondary }]}>{TEXTO_SIN_CUENTAS_QUE_SUMAN}</Text> : (
              <Tarjeta testID="cuentas-pat-lista">{incluidas.map((f, i) => fila(f, i === incluidas.length - 1))}</Tarjeta>
            )}
            {noIncluidas.length > 0 ? (
              <View testID="cuentas-pat-no-incluidas" style={{ gap: espacio.s }}>
                <Text style={[tipo.footnote, { color: c.textSecondary }]}>No incluidas</Text>
                <Tarjeta>{noIncluidas.map((f, i) => fila(f, i === noIncluidas.length - 1))}</Tarjeta>
              </View>
            ) : null}
          </>
        ) : null}
      </ScrollView>
    </View>
  );
}

// ================================================================== ficha
export function FichaCuentaPatScreen(p: {
  pat: ClientePat;
  cliente: ClienteApi;
  contratos: ClienteContratos;
  /** Ficha de cuenta y edición de nombre y banco. Sin él (o con la ruta del servidor apagada) la ficha se ve, sin «Editar». */
  cuentas?: ClienteCuentas;
  /** L-MOV-CUENTA por página. Sin él, la pestaña Movimientos dice que no está disponible. */
  movimientos?: (cuentaId: string, pagina: number) => Promise<Respuesta<MovimientosCuenta>>;
  nuevoId: () => string;
  hoy: string;
  id: string;
  nombre: string;
  baseInicial: BasePat;
  etiquetaAtras?: string;
  onAtras: () => void;
  onInmersiva?: (x: boolean) => void;
}) {
  const { tipo } = useEscala();
  const { c } = useTema();
  const inset = useSafeAreaInsets();
  const { carga, cargar, refrescando, refrescar } = usarResumenPat(p.pat, p.hoy);
  const [pestana, setPestana] = useState<PestanaCuenta>('RESUMEN');
  const [base, setBase] = useState<BasePat>(p.baseInicial);
  const [ficha, setFicha] = useState<CargaPat<FichaCuenta> | null>(null);
  const [editando, setEditando] = useState(false);
  const [historial, setHistorial] = useState<CargaPat<EntradaHistorialCapacidad[]> | null>(null);
  const [verHistorial, setVerHistorial] = useState(false);
  const [caps, setCaps] = useState<CargaPat<CapacidadNodo[]> | null>(null);

  useEffect(() => {
    if (!p.cuentas) return;
    let vivo = true;
    setFicha({ fase: 'CARGANDO' });
    void p.cuentas.fichaCuenta(p.id).then((r) => {
      if (vivo) setFicha(r.tipo === 'OK' ? { fase: 'OK', datos: r.datos } : { fase: 'ERROR', mensaje: r.tipo === 'RECHAZADO' ? r.mensaje : 'No disponible.' });
    });
    return () => {
      vivo = false;
    };
  }, [p.cuentas, p.id]);

  useEffect(() => {
    if (pestana !== 'MAS' || caps) return;
    setCaps({ fase: 'CARGANDO' });
    void p.cliente.detalleCapacidades(p.id).then((r) => setCaps(r.tipo === 'OK' ? { fase: 'OK', datos: [...r.datos.capacidades, ...r.datos.otras] } : { fase: 'ERROR', mensaje: 'No disponible.' }));
  }, [pestana, caps, p.cliente, p.id]);

  useEffect(() => {
    p.onInmersiva?.(editando);
  }, [editando]);

  const abrirHistorial = useCallback(async () => {
    setVerHistorial(true);
    setHistorial({ fase: 'CARGANDO' });
    const r = await p.cliente.historialCapacidades(p.id);
    setHistorial(r.tipo === 'OK' ? { fase: 'OK', datos: r.datos.entradas } : { fase: 'ERROR', mensaje: 'No se pudo cargar el historial.' });
  }, [p.cliente, p.id]);

  const fichaOk = ficha?.fase === 'OK' ? ficha.datos : null;
  const datos = carga.fase === 'OK' ? carga.datos : null;
  const k = datos ? componenteCuenta(datos.neto, p.id) : null;
  const r = k ? resumenCuenta(k, base) : null;
  const titulo = fichaOk?.nombre ?? p.nombre;

  if (editando && fichaOk && p.cuentas)
    return (
      <View style={[StyleSheet.absoluteFill, { backgroundColor: c.background }]}>
        <EditarCuentaScreen ficha={fichaOk} cuentas={p.cuentas} cliente={p.cliente} contratos={p.contratos} nuevoId={p.nuevoId}
          onCerrar={(actualizada) => { setEditando(false); if (actualizada) { setFicha({ fase: 'OK', datos: actualizada }); void cargar(); } }} />
      </View>
    );

  if (verHistorial)
    return (
      <View testID="cuenta-historial" style={{ flex: 1, backgroundColor: c.background }}>
        <CabeceraNavegacion titulo="Historial de cambios" atras={{ etiqueta: titulo, onPress: () => setVerHistorial(false) }} testIDAtras="cuenta-historial-atras" />
        <ScrollView contentContainerStyle={[ef.cuerpo, { paddingBottom: inset.bottom + espacio.xxl }]}>
          {historial?.fase === 'CARGANDO' ? <EstadoDato testID="cuenta-historial-cargando" estado="CARGANDO" /> : null}
          {historial?.fase === 'ERROR' ? (
            <Pressable testID="cuenta-historial-error" accessibilityRole="button" onPress={() => void abrirHistorial()} style={{ minHeight: TACTIL_MIN }}>
              <EstadoDato estado="ERROR_CARGA" detalle={`${historial.mensaje} Tocar para reintentar.`} />
            </Pressable>
          ) : null}
          {historial?.fase === 'OK' && historial.datos.length === 0 ? <Text testID="cuenta-historial-vacio" style={[tipo.footnote, { color: c.textSecondary }]}>{TEXTO_HISTORIAL_VACIO}</Text> : null}
          {historial?.fase === 'OK' && historial.datos.length > 0 ? (
            <Tarjeta testID="cuenta-historial-lista">
              {historial.datos.map((e, i) => {
                const l = lineaHistorial(e);
                return (
                  <View key={`${e.cuando}-${i}`} testID={`cuenta-historial-${i}`} style={[ef.filaTarjeta, { flexDirection: 'column', alignItems: 'flex-start' }, i < historial.datos.length - 1 && { borderBottomColor: c.borderDefault, borderBottomWidth: StyleSheet.hairlineWidth }]}>
                    <Text style={[tipo.body, { color: c.textPrimary }]}>{l.titulo}</Text>
                    <Text style={[tipo.caption, { color: c.textSecondary }]}>{l.detalle}</Text>
                  </View>
                );
              })}
            </Tarjeta>
          ) : null}
        </ScrollView>
      </View>
    );

  return (
    <View testID="cuenta-ficha" style={{ flex: 1, backgroundColor: c.background }}>
      <CabeceraNavegacion titulo={titulo} atras={{ etiqueta: p.etiquetaAtras ?? 'Cuentas', onPress: p.onAtras }} testIDAtras="cuenta-ficha-atras" />
      <ScrollView keyboardShouldPersistTaps="handled" contentContainerStyle={[ef.cuerpo, { paddingBottom: inset.bottom + espacio.xxl }]}
        refreshControl={pestana === 'RESUMEN' ? <RefreshControl testID="cuenta-ficha-refresco" refreshing={refrescando} onRefresh={() => void refrescar()} /> : undefined}>
        {subtituloCuenta(fichaOk) ? <Text testID="cuenta-ficha-subtitulo" style={[tipo.footnote, { color: c.textSecondary, textAlign: 'center' }]}>{subtituloCuenta(fichaOk)}</Text> : null}
        <Segmentado<PestanaCuenta> opciones={PESTANAS_CUENTA.map((x) => ({ valor: x.valor, etiqueta: x.etiqueta }))} unaLinea pestanas valor={pestana} onCambiar={setPestana}
          testIDBase="cuenta-ficha-pestana" etiquetaGrupo="Pestañas" />

        {pestana === 'RESUMEN' ? (
          <View testID="cuenta-ficha-resumen" style={{ gap: espacio.m }}>
            {carga.fase !== 'OK' ? <EstadoCargaPat carga={carga} onReintentar={() => void cargar()} testID="cuenta-ficha" /> : null}
            {datos && !k ? <EstadoDato testID="cuenta-ficha-no-encontrada" estado="NO_DISPONIBLE" detalle={TEXTO_CUENTA_NO_ENCONTRADA} /> : null}
            {r ? (
              <>
                {r.selectorBase ? <SelectorBase valor={base} onCambiar={setBase} testIDBase="cuenta-ficha-base" /> : null}
                <View style={{ alignItems: 'center', gap: espacio.xs }}>
                  <Text style={[tipo.subheadline, { color: c.textSecondary }]}>
                    {r.tarjeta ? 'Tarjeta de crédito' : `Saldo registrado · ${r.selectorBase ? TEXTO_BASE[base] : TEXTO_BASE.MI_PARTE}`}
                  </Text>
                  {r.tarjeta ? null : <CifraVista testID="cuenta-ficha-principal" cifra={r.principal} grande centrada />}
                </View>
                {r.tarjeta ? (
                  <Tarjeta testID="cuenta-ficha-tarjeta">
                    <FilaCifra testID="cuenta-ficha-deuda" etiqueta="Deuda registrada" cifra={{ ...r.principal, texto: TEXTO_MAS_ADELANTE, causa: r.causaTarjeta }} />
                    <FilaCifra testID="cuenta-ficha-disponible" etiqueta="Disponible" cifra={{ ...r.principal, texto: TEXTO_MAS_ADELANTE, causa: r.causaTarjeta }} ultima />
                  </Tarjeta>
                ) : (
                  <Tarjeta testID="cuenta-ficha-saldos">
                    <FilaCifra testID="cuenta-ficha-total" etiqueta="Saldo registrado (100 %)" cifra={r.total} ultima={!r.miParte} />
                    {r.miParte ? <FilaCifra testID="cuenta-ficha-mi-parte" etiqueta={r.tituloMiParte ?? 'Mi parte'} cifra={r.miParte} ultima /> : null}
                  </Tarjeta>
                )}
                <Tarjeta testID="cuenta-ficha-titularidad">
                  <Fila testID="cuenta-ficha-titular" etiqueta="Titularidad" valor={r.titularidad} ultima={!r.participacion && !fichaOk} />
                  {r.participacion ? <Fila testID="cuenta-ficha-participacion" etiqueta="Mi participación" valor={r.participacion} ultima={!fichaOk} /> : null}
                  {fichaOk ? <Fila testID="cuenta-ficha-liquidez" etiqueta="Computa en liquidez" valor={textoSiNo(fichaOk.computa_liquidez)} /> : null}
                  {fichaOk ? <Fila testID="cuenta-ficha-patrimonio" etiqueta="Computa en patrimonio" valor={textoSiNo(fichaOk.computa_patrimonio)} ultima /> : null}
                </Tarjeta>
              </>
            ) : null}
          </View>
        ) : null}

        {pestana === 'MOVIMIENTOS' ? <ListaMovimientos id={p.id} cargar={p.movimientos} /> : null}

        {pestana === 'MAS' ? (
          <View testID="cuenta-ficha-mas" style={{ gap: espacio.m }}>
            <Text style={[tipo.titleSmall, { color: c.textPrimary }]}>Participación</Text>
            <Tarjeta>
              <Fila testID="cuenta-mas-participacion" etiqueta="Mi participación" valor={r?.participacion ?? '—'} ultima />
            </Tarjeta>
            <Text style={[tipo.titleSmall, { color: c.textPrimary }]}>Capacidades</Text>
            {caps?.fase === 'CARGANDO' ? <EstadoDato testID="cuenta-mas-caps-cargando" estado="CARGANDO" /> : null}
            {caps?.fase === 'ERROR' ? <EstadoDato testID="cuenta-mas-caps-error" estado="NO_DISPONIBLE" detalle="No se pudieron cargar las capacidades." /> : null}
            {caps?.fase === 'OK' ? (
              <Tarjeta testID="cuenta-mas-caps">
                {caps.datos.map((x, i) => <Fila key={x.codigo} testID={`cuenta-mas-cap-${x.codigo}`} etiqueta={x.etiqueta} valor={textoSiNo(x.permitida)} ultima={i === caps.datos.length - 1} />)}
              </Tarjeta>
            ) : null}
            <Text style={[tipo.titleSmall, { color: c.textPrimary }]}>Acciones</Text>
            {puedeEditar(fichaOk) ? (
              <Tarjeta>
                <FilaNav testID="cuenta-mas-editar" titulo="Editar nombre y banco" onPress={() => setEditando(true)} ultima />
              </Tarjeta>
            ) : (
              <Text testID="cuenta-mas-editar-no" style={[tipo.caption, { color: c.textSecondary }]}>{TEXTO_EDITAR_NO_DISPONIBLE}</Text>
            )}
            <Text style={[tipo.titleSmall, { color: c.textPrimary }]}>Información</Text>
            <Tarjeta>
              <FilaNav testID="cuenta-mas-historial" titulo="Historial de cambios" onPress={() => void abrirHistorial()} ultima />
            </Tarjeta>
            <Text testID="cuenta-mas-tren2" style={[tipo.caption, { color: c.textSecondary }]}>{TEXTO_MAS_ADELANTE_TREN2}</Text>
          </View>
        ) : null}
      </ScrollView>
    </View>
  );
}

function Fila(p: { testID: string; etiqueta: string; valor: string; ultima?: boolean }) {
  const { tipo } = useEscala();
  const { c } = useTema();
  return (
    <View testID={p.testID} style={[ef.filaTarjeta, !p.ultima && { borderBottomColor: c.borderDefault, borderBottomWidth: StyleSheet.hairlineWidth }]}>
      <Text style={[tipo.body, { color: c.textPrimary, flex: 1 }]}>{p.etiqueta}</Text>
      <Text testID={`${p.testID}-valor`} style={[tipo.body, { color: c.textSecondary }]}>{p.valor}</Text>
    </View>
  );
}

// ------------------------------------------------------------------ movimientos
function ListaMovimientos(p: { id: string; cargar?: (cuentaId: string, pagina: number) => Promise<Respuesta<MovimientosCuenta>> }) {
  const { tipo } = useEscala();
  const { c } = useTema();
  const [pagina, setPagina] = useState(0);
  const [datos, setDatos] = useState<MovimientosCuenta | null>(null);
  const [error, setError] = useState(false);
  const [intento, setIntento] = useState(0);
  useEffect(() => {
    if (!p.cargar) return;
    let vivo = true;
    setDatos(null);
    setError(false);
    void p.cargar(p.id, pagina).then((r) => {
      if (!vivo) return;
      if (r.tipo === 'OK') setDatos(r.datos);
      else setError(true);
    });
    return () => {
      vivo = false;
    };
  }, [p.id, pagina, intento]);
  if (!p.cargar) return <EstadoDato testID="cuenta-movs-no-disponible" estado="NO_DISPONIBLE" detalle="Los movimientos no están disponibles." />;
  const movs = datos?.movimientos ?? [];
  return (
    <View testID="cuenta-movs" style={{ gap: espacio.m }}>
      {error ? (
        <Pressable testID="cuenta-movs-error" accessibilityRole="button" onPress={() => setIntento((n) => n + 1)} style={{ minHeight: TACTIL_MIN }}>
          <EstadoDato estado="NO_DISPONIBLE" detalle="No se pudieron cargar los movimientos." />
        </Pressable>
      ) : null}
      {!error && datos === null ? <EstadoDato testID="cuenta-movs-cargando" estado="CARGANDO" /> : null}
      {datos && movs.length === 0 ? <Text testID="cuenta-movs-vacio" style={[tipo.body, { color: c.textSecondary }]}>Esta cuenta no tiene movimientos.</Text> : null}
      {movs.length > 0 ? (
        <Tarjeta testID="cuenta-movs-lista">
          {movs.map((m, i) => {
            const concepto = m.hechos.map((h) => conceptoPresentado(h.concepto ?? null) ?? h.tipo_hecho).join(' · ') || m.descripcion || 'Movimiento';
            return (
              <View key={m.movimiento_id} testID={`cuenta-mov-${m.movimiento_id}`} style={[ef.filaTarjeta, i < movs.length - 1 && { borderBottomColor: c.borderDefault, borderBottomWidth: StyleSheet.hairlineWidth }]}>
                <View style={{ flex: 1, gap: 2 }}>
                  <Text style={[tipo.body, { color: c.textPrimary }]}>{concepto}</Text>
                  <Text style={[tipo.caption, { color: c.textSecondary }]}>{diaMesAnioIso(m.fecha)}</Text>
                </View>
                <Text testID={`cuenta-mov-${m.movimiento_id}-importe`} style={[tipo.body, { color: c.textPrimary }]}>{importeMovimiento(m.importe)}</Text>
              </View>
            );
          })}
        </Tarjeta>
      ) : null}
      <View style={{ flexDirection: 'row', gap: espacio.m }}>
        {pagina > 0 ? <BotonTexto testID="cuenta-movs-anteriores" titulo="‹ Anteriores" onPress={() => setPagina(pagina - 1)} /> : null}
        {datos?.hay_mas ? <BotonTexto testID="cuenta-movs-siguientes" titulo="Siguientes ›" onPress={() => setPagina(pagina + 1)} /> : null}
      </View>
    </View>
  );
}
