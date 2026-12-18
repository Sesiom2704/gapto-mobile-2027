// ============================================================
// GAPTO MOBILE 2027
// Fichero: PendientesScreen.tsx
// Ruta: mobile/src/screens/PendientesScreen.tsx
// Descripción: Lista «Pendientes» (F05-06 M5 §B1; HOME-01 v0.4 I04; lámina PREV v0.2 B; D-PREV-10). Se abre desde la campana o «Ver todos». Arriba «Por pagar» y «Por cobrar» POR SEPARADO (nunca un total único; las transferencias no suman; «Desconocido» si solo hay importes desconocidos). Secciones «Vencidas», «Con pago parcial» y «Sin fecha» (vacía con el head físico vigente). Cada fila se toca para ver el detalle o se desliza para «Pagado» / «Cobrado» cuando lo admite. Carga y fallo con su estado; nunca «sin pendientes» si la lectura falla.
// Versión: 0.1.0 (F05-06 M5 §B1)
// Versión: 0.2.0 (F05-06 M5 SWIPE; regla de Moisés del 2026-10-22): deslizar una fila es una acción rápida con «Deshacer» cuando es inequívoca (useSwipePrevision › useAccionRapida); la fila sale mientras espera. Si falta algo, abre la hoja.
// Versión: 0.3.0 (F05-06 M5 SWIPE2; lámina SWIPE-01 v0.2): filas en tarjeta con los dos lados (derecha «Pagado» / «Cobrado», izquierda «No hubo» sin pagos enlazados).
// Versión: 0.4.0 (swipe (F05-06 M5 SWIPE3; lámina SWIPE-01 v0.3): lados `principal` / `alternativa` del componente común (principal a la izquierda); la raíz y el scroll cierran la fila abierta a medias (`propsZonaSwipe`, `propsScrollSwipe`).)
// Versión: 0.5.0 (F05-06 M5-B v1.1; HANDOFF_M5BM1 §6): al final, «Resueltas este mes» con su recuento, plegado por defecto. Cada fila dice cómo se resolvió («Pagada», «Cobrada», «Cubierta», «No hubo») y cuándo, y al tocarla abre el detalle (desde ahí, «Más › Reabrir»). Sin swipe en estas filas. No suma a «Por pagar» ni a «Por cobrar».
// Versión: 0.6.0 (F06-04a M3 (mandato 0e9c3045…, contrato v0.4 cc3e8185…)): SOLO con las rentas disponibles (sonda §9.7 y recursos asociados): grupo «Tareas» (L1: «Termina el contrato» con su aviso, deslizar «Decidir» abre C3 y al otro lado «Más» abre C2; «Completa la renta» abre A1; el gesto o el toque solo navegan, nunca escriben) y gesto de cobro de las filas `PREVISION_DE_RENTA` (B1): decide L-REN-03 con la precedencia de §9.5 (admisiones leídas con las filas; si la de la caché es de otro día funcional, se vuelve a consultar antes de fijar, §9.6); solo la fila 7 va a la cola por `COBRO_RENTA` con «Deshacer» 5 s; el resto abre B3b/B5 sin escribir o, en la fila 2, deja el gesto deshabilitado y dice el estado. Sin «No hubo» en rentas. Tocar una fila de renta abre su detalle (B7). Las pantallas de rentas se abren encima (`RentasFlujo`). Con el flag apagado, nada cambia.
// Versión: 0.7.0 (F06-04a M3 F3, laboratorio): las filas de renta se titulan «Renta <contrato> · <mes>» (`tituloFilaRenta`) con el nombre del contrato leído una vez por contrato; el servidor las manda con el concepto genérico «ocurrencia de regla». El aviso de la cola usa el mismo título.
// Versión: 0.8.0 (F06-04a M3 noche 07→08 (mandato f65023a8…, contrato v0.4.1 a82d4fd7…, decisión 07l)): el gesto de las filas de renta pasa al hook común `useFilasRenta` (FilasRenta.ts), que también usa Inicio; mismas reglas y mismo comportamiento.
// Versión: 0.6.0 (F06 T6 · tandas 2-3, PEND v0.4 B1–B7 con el formato común BUS-PER v0.4): cabecera en dos tarjetas («Por pagar», «Por cobrar») con el total SIEMPRE (importe en una línea que reduce la letra; «aprox. · N previsiones» y «y N sin importe» en ámbar); tocar una tarjeta filtra la lista por ese tipo («filtrando ✕», la otra atenuada). Buscador y periodo comunes (`BuscadorPeriodo`): «Últimos 30 días» por defecto, «Todo», «Mes ▾» (SEL-MES con recuentos por mes de vencimiento) y «Fechas ▾»; al buscar, el periodo pasa a «Todo» y se oculta la cabecera. Aviso fijo de vencidas anteriores al periodo con «Ver». Las cuotas de una misma financiación se agrupan en una fila desplegable con su recuento. Todo sale de la misma lectura; el swipe no cambia.
// Versión: 0.9.0 (F06 0912D · integ-tren-b, mandato 190381b7…): integra la 0.6.0–0.8.0 de M3 (rentas: grupo «Tareas», filas de renta con su gesto, título y apertura en RentasFlujo) y la 0.6.0 de T6 tandas 2-3 (PEND v0.4: tarjetas filtro, buscador y periodo, cuotas agrupadas). La vista de fila de M3 pasa a llamarse `vistaFila` (T6 usa `vista` para la lectura filtrada); las filas, sueltas o dentro de un grupo, usan `vistaFila`, `abrirFila` y `ladosFila`. «Tareas» y el aviso de renta van tras el aviso de anteriores. Finales de línea CRLF, como en M3.
// Versión: 0.6.1 (ADENDA_13 C; AJ-SET-APA-04): `tipo`/`importe`/`escalarTexto` se leen con useEscala() (escala del proveedor, no global); migración mecánica, sin cambio de tamaños.
// Versión: 0.10.0 (F06 0912D · integ-tren-b, mandato 190381b7…): integra con t6-apariencia-escala (useEscala, AJ-SET-APA-04); el código nuevo de M3 lee `tipo`/`importe` de useEscala igual que el resto; sin otro cambio.
// Versión: 0.11.0 (F06-17 KO-SWIPE, decisión 17i; enmienda C1 «solo ACTIVAS» v0.9): el hook de swipe recibe `origenLista: 'PENDIENTES'`.
// ============================================================

import { Ionicons } from '@expo/vector-icons';
import React, { useCallback, useEffect, useRef, useState } from 'react';
import { Pressable, RefreshControl, ScrollView, StyleSheet, Text, View } from 'react-native';

import type { ClienteApi, FilaPrevision, FilaResuelta, NaturalezaPrevision, PendientesPrevisiones } from '../api/cliente';
import { BotonTexto, CabeceraNavegacion, EstadoDato } from '../components/Basicos';
import { BuscadorPeriodo, HojaFechas, SelectorMes } from '../components/BuscadorPeriodo';
import { isoLocal } from '../domain/fechas';
import {
  agruparCuotas, ATAJOS_PENDIENTES, cabeceraNaturaleza, NOTA_MES_PENDIENTES, PERIODO_PENDIENTES_INICIAL, type PeriodoPendientes,
  recuentosPendientes, textoAnteriores, textoGrupo, textoPeriodoPendientes, vistaPendientes,
} from '../domain/pendientes_filtro';
import { FilaPrevisionVista } from '../components/Prevision';
import { FilaDeslizable, propsScrollSwipe, propsZonaSwipe, type LadoSwipe } from '../components/AccionRapida';
import type { TareaAlquiler } from '../api/rentas';
import { useFilasRenta } from '../components/FilasRenta';
import { textoAviso, tituloTarea } from '../domain/rentas';
import { diaMesAnioIso } from '../domain/fechas';
import { rentasAsociadas, useRentasDisponiblesOpcional } from '../state/rentasApp';
import { HojaMasTareaFin, RentasFlujo, type DestinoRenta } from './RentasScreens';
import { useSwipePrevision } from '../components/SwipePrevision';
import { admiteSwipe, lineaResuelta, textoNaturaleza } from '../domain/prevision';
import { formatearEur } from '../domain/importe';
import { useEscala, useTema } from '../theme/tema';
import { espacio, radio, TACTIL_MIN } from '../theme/tokens';

type Carga = { fase: 'CARGANDO' } | { fase: 'OK'; datos: PendientesPrevisiones } | { fase: 'ERROR' };

export function PendientesScreen(p: {
  cliente: ClienteApi;
  nuevoId: () => string;
  ahora: () => Date;
  refresco: number;
  onAtras: () => void;
  onDetalle: (fila: FilaPrevision) => void;
  onFormularioCompleto: (fila: FilaPrevision, importe: string | null) => void;
  onCambios: () => void;
  /** F06-04a M3: «Le debes a … ›» del resultado de un cobro (B3c). */
  onPendienteCon?: (t: { terceroId: string; nombre: string }) => void;
}) {
  const { tipo, importe: estiloImporte } = useEscala();
  const { c } = useTema();
  const [carga, setCarga] = useState<Carga>({ fase: 'CARGANDO' });
  // ---------------- F06-04a M3 · rentas (solo con la sonda en 200 y los recursos asociados)
  const rec = rentasAsociadas(p.cliente);
  const conRentas = useRentasDisponiblesOpcional(rec?.rentas) && rec !== null;
  const [tareas, setTareas] = useState<TareaAlquiler[]>([]);
  const [rentaAbierta, setRentaAbierta] = useState<{ contratoId: string; inicial: DestinoRenta } | null>(null);
  const [masTarea, setMasTarea] = useState<Extract<TareaAlquiler, { tipo: 'FIN_CONTRATO' }> | null>(null);
  const [resueltasAbiertas, setResueltasAbiertas] = useState(false);
  const cargar = useCallback(async () => {
    setCarga({ fase: 'CARGANDO' });
    const r = await p.cliente.pendientesPrevisiones();
    setCarga(r.tipo === 'OK' ? { fase: 'OK', datos: r.datos } : { fase: 'ERROR' });
  }, [p.cliente]);
  useEffect(() => {
    void cargar();
  }, [cargar, p.refresco]);
  useEffect(() => {
    if (!conRentas || !rec) return setTareas([]);
    let vivo = true;
    void rec.rentas.tareas().then((r) => {
      if (vivo) setTareas(r.tipo === 'OK' ? r.datos.tareas : []);
    }).catch(() => undefined);
    return () => {
      vivo = false;
    };
  }, [conRentas, p.refresco]); // eslint-disable-line react-hooks/exhaustive-deps
  const filas = carga.fase === 'OK' ? [...carga.datos.secciones.vencidas, ...carga.datos.secciones.con_pago_parcial, ...carga.datos.secciones.sin_fecha] : [];
  const swipe = useSwipePrevision({
    cliente: p.cliente, nuevoId: p.nuevoId, ahora: p.ahora, filas,
    onRegistrado: () => { p.onCambios(); return cargar(); },
    onFormularioCompleto: p.onFormularioCompleto,
    origenLista: 'PENDIENTES',
  });

  // B1 · gesto de las filas de renta, común con Inicio (FilasRenta): admisiones y nombres leídos con las filas.
  const renta = useFilasRenta({ cliente: p.cliente, ahora: p.ahora, filas, lanzar: swipe.lanzar,
    abrir: (contratoId, inicial) => setRentaAbierta({ contratoId, inicial }) });
  const esRenta = renta.esRenta;
  const vistaFila = renta.vista;
  /** Lados de una fila: la renta tiene SOLO el gesto de cobro de B1 (sin «No hubo»); la fila 2 lo deshabilita. */
  const ladosFila = (f: FilaPrevision): { principal?: LadoSwipe; alternativa?: LadoSwipe } => (esRenta(f) ? renta.lados(f) : swipe.lados(f));
  const abrirFila = (f: FilaPrevision) => {
    if (esRenta(f) && conRentas && f.contrato_id) return setRentaAbierta({ contratoId: f.contrato_id, inicial: { t: 'B7', previsionId: f.id } });
    p.onDetalle(f);
  };
  const tareaFila = (t: TareaAlquiler) => {
    const abrir = () => setRentaAbierta({ contratoId: t.contrato_id, inicial: t.tipo === 'FIN_CONTRATO' ? { t: 'C3', tarea: t } : { t: 'A1' } });
    const linea = t.tipo === 'FIN_CONTRATO' ? `${textoAviso(t)} · termina el ${diaMesAnioIso(t.fecha_fin_prevista)}` : 'Contrato sin cobros previstos';
    return (
      <FilaDeslizable key={t.clave} id={`tarea-${t.clave}`}
        principal={{ etiqueta: t.tipo === 'FIN_CONTRATO' ? 'Decidir' : 'Completar', icono: 'chevron-forward', tono: 'aviso', onEjecutar: abrir }}
        alternativa={t.tipo === 'FIN_CONTRATO' ? { etiqueta: 'Más', icono: 'ellipsis-horizontal', tono: 'neutro', onEjecutar: () => setMasTarea(t) } : undefined}>
        <Pressable testID={`tarea-${t.clave}`} accessibilityRole="button" accessibilityLabel={`${tituloTarea(t)}. ${linea}`} onPress={abrir} style={s.tarea}>
          <View style={{ flex: 1, gap: 2 }}>
            <Text style={[tipo.body, { color: c.textPrimary, fontWeight: '600' }]}>{tituloTarea(t)}</Text>
            <Text style={[tipo.caption, { color: c.textSecondary }]}>{linea}</Text>
          </View>
          <Ionicons name="chevron-forward" size={18} color={c.textSecondary} />
        </Pressable>
      </FilaDeslizable>
    );
  };
  // Tandas 2-3 (PEND v0.4 + BUS-PER v0.4): buscador, periodo, filtro tocando las tarjetas y cuotas agrupadas. Todo sale
  // de esta misma lectura; la cabecera es siempre el total del servidor.
  const [busqueda, setBusqueda] = useState('');
  const [periodo, setPeriodo] = useState<PeriodoPendientes>(PERIODO_PENDIENTES_INICIAL);
  const [naturaleza, setNaturaleza] = useState<NaturalezaPrevision | null>(null);
  const [hojaPeriodo, setHojaPeriodo] = useState<'MES' | 'FECHAS' | null>(null);
  const [abiertos, setAbiertos] = useState<Set<string>>(new Set());
  const hoyIso = carga.fase === 'OK' ? carga.datos.hoy : isoLocal(p.ahora());
  const vista = carga.fase === 'OK' ? vistaPendientes(carga.datos.secciones, { periodo, busqueda, naturaleza, hoyIso }) : null;
  const buscando = busqueda.trim().length > 0;
  const alternar = (clave: string) => setAbiertos((a) => { const n = new Set(a); if (n.has(clave)) n.delete(clave); else n.add(clave); return n; });

  const seccion = (titulo: string, todas: FilaPrevision[], clave: string) => {
    const filas = todas.filter((f) => !swipe.oculta(f.id));
    const elementos = agruparCuotas(filas);
    return filas.length === 0 ? null : (
      <View testID={`pendientes-${clave}`} style={{ gap: espacio.s }}>
        <Text accessibilityRole="header" style={[tipo.footnote, { color: c.textSecondary, fontWeight: '600' }]}>{`${titulo} ${filas.length}`}</Text>
        {elementos.map((e, i) => {
          const ultima = i === elementos.length - 1;
          if (e.tipo === 'FILA') {
            return <FilaPrevisionVista key={e.fila.id} testID={`pendiente-${e.fila.id}`} fila={vistaFila(e.fila)} usarQueda ultima={ultima} onPress={() => abrirFila(e.fila)} {...ladosFila(e.fila)} />;
          }
          const t = textoGrupo(e, clave === 'vencidas');
          const abierto = abiertos.has(e.clave);
          return (
            <View key={e.clave} testID={`pendiente-grupo-${e.clave}`} style={{ gap: espacio.s }}>
              <Pressable testID={`pendiente-grupo-${e.clave}-cabecera`} accessibilityRole="button" accessibilityState={{ expanded: abierto }}
                accessibilityLabel={`${t.titulo}, ${t.detalle}`} onPress={() => alternar(e.clave)}
                style={[s.grupo, { borderColor: c.borderDefault, backgroundColor: c.surfacePrimary }]}>
                <View style={{ flex: 1, gap: 2 }}>
                  <Text testID={`pendiente-grupo-${e.clave}-titulo`} style={[tipo.body, { color: c.textPrimary }]}>{t.titulo}</Text>
                  <Text style={[tipo.caption, { color: c.textSecondary }]}>{t.detalle}</Text>
                </View>
                {e.total !== null ? <Text style={[tipo.subheadline, { color: c.textPrimary, fontVariant: ['tabular-nums'] }]}>{`~${formatearEur(e.total)}`}</Text> : null}
                <Ionicons name={abierto ? 'chevron-up' : 'chevron-down'} size={16} color={c.textSecondary} />
              </Pressable>
              {abierto ? e.filas.map((f, j) => (
                <FilaPrevisionVista key={f.id} testID={`pendiente-${f.id}`} fila={vistaFila(f)} usarQueda ultima={ultima && j === e.filas.length - 1}
                  onPress={() => abrirFila(f)} {...ladosFila(f)} />
              )) : null}
            </View>
          );
        })}
      </View>
    );
  };

  const tarjeta = (tipoN: 'POR_PAGAR' | 'POR_COBRAR', datos: PendientesPrevisiones) => {
    const cab = cabeceraNaturaleza(tipoN === 'POR_PAGAR' ? datos.por_pagar : datos.por_cobrar, tipoN);
    const activa = naturaleza === tipoN;
    const atenuada = naturaleza !== null && !activa;
    const nombre = tipoN === 'POR_PAGAR' ? 'Por pagar' : 'Por cobrar';
    return (
      <Pressable testID={tipoN === 'POR_PAGAR' ? 'tarjeta-por-pagar' : 'tarjeta-por-cobrar'} accessibilityRole="button" accessibilityState={{ selected: activa }}
        accessibilityLabel={`${nombre}: ${cab.importe}. ${cab.linea}${cab.sinImporte ? `, ${cab.sinImporte}` : ''}. ${activa ? 'Filtrando; toca para quitar el filtro' : 'Toca para ver solo esto'}`}
        onPress={() => setNaturaleza(activa ? null : tipoN)}
        style={[s.tarjeta, { borderColor: activa ? c.accent : c.borderDefault, backgroundColor: activa ? c.accentSurface : c.surfacePrimary, opacity: atenuada ? 0.5 : 1 }]}>
        <Text style={[tipo.footnote, { color: activa ? c.accentText : c.textSecondary, fontWeight: activa ? '600' : '400' }]}>{activa ? `${nombre} · filtrando ✕` : nombre}</Text>
        <Text testID={tipoN === 'POR_PAGAR' ? 'por-pagar' : 'por-cobrar'} numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.6}
          style={[estiloImporte.secondary, { color: c.textPrimary, fontVariant: ['tabular-nums'] }]}>{cab.importe}</Text>
        <Text style={[tipo.caption, { color: c.textSecondary }]}>{cab.linea}</Text>
        {cab.sinImporte ? <Text testID={`${tipoN === 'POR_PAGAR' ? 'por-pagar' : 'por-cobrar'}-sin-importe`} style={[tipo.caption, { color: c.warningText }]}>{cab.sinImporte}</Text> : null}
      </Pressable>
    );
  };

  const resuelta = (f: FilaResuelta, ultima: boolean) => (
    <Pressable key={f.id} testID={`resuelta-${f.id}`} accessibilityRole="button" accessibilityLabel={`${f.concepto}. ${lineaResuelta(f)}`}
      onPress={() => p.onDetalle(f)}
      style={({ pressed }) => [s.resuelta, !ultima && { borderBottomColor: c.borderDefault, borderBottomWidth: StyleSheet.hairlineWidth }, { opacity: pressed ? 0.7 : 1 }]}>
      <View style={{ flex: 1, gap: 2 }}>
        <Text numberOfLines={1} style={[tipo.body, { color: c.textPrimary }]}>{f.concepto}</Text>
        <Text testID={`resuelta-${f.id}-linea`} style={[tipo.caption, { color: c.textSecondary }]}>{lineaResuelta(f)}</Text>
      </View>
      {f.importe_esperado !== null ? (
        <Text style={[tipo.caption, { color: c.textSecondary, fontVariant: ['tabular-nums'] }]}>{formatearEur(f.importe_esperado)}</Text>
      ) : null}
    </Pressable>
  );
  const resueltas = (datos: PendientesPrevisiones) => {
    const r = datos.resueltas_mes;
    if (!r || r.n === 0) return null;
    return (
      <View testID="pendientes-resueltas" style={{ gap: espacio.s }}>
        <Pressable testID="resueltas-cabecera" accessibilityRole="button" accessibilityState={{ expanded: resueltasAbiertas }}
          accessibilityLabel={`Resueltas este mes, ${r.n}`} onPress={() => setResueltasAbiertas(!resueltasAbiertas)} style={s.cabecera}>
          <Text accessibilityRole="header" style={[tipo.footnote, { color: c.textSecondary, fontWeight: '600', flex: 1 }]}>Resueltas este mes</Text>
          <Text testID="resueltas-recuento" style={[tipo.footnote, { color: c.textSecondary, fontVariant: ['tabular-nums'] }]}>{r.n}</Text>
          <Ionicons name={resueltasAbiertas ? 'chevron-up' : 'chevron-down'} size={16} color={c.textSecondary} />
        </Pressable>
        {resueltasAbiertas ? r.filas.map((f, i) => resuelta(f, i === r.filas.length - 1)) : null}
      </View>
    );
  };

  return (
    <View testID="pendientes" style={[s.raiz, { backgroundColor: c.background }]} {...propsZonaSwipe}>
      <CabeceraNavegacion titulo="Pendientes" atras={{ etiqueta: 'Inicio', onPress: p.onAtras }} testIDAtras="pendientes-atras" />
      <ScrollView {...propsScrollSwipe} contentContainerStyle={s.cuerpo} refreshControl={<RefreshControl refreshing={false} onRefresh={cargar} />}>
        {carga.fase === 'CARGANDO' ? <EstadoDato testID="pendientes-cargando" estado="CARGANDO" /> : null}
        {carga.fase === 'ERROR' ? (
          <Pressable testID="pendientes-error" accessibilityRole="button" onPress={cargar} style={{ minHeight: TACTIL_MIN }}>
            <EstadoDato estado="ERROR_CARGA" detalle="No se pudieron cargar los pendientes. Tocar para reintentar" />
          </Pressable>
        ) : null}
        {carga.fase === 'OK' && vista ? (
          <>
            {buscando ? null : (
              <View style={s.naturalezas}>
                {tarjeta('POR_PAGAR', carga.datos)}
                {tarjeta('POR_COBRAR', carga.datos)}
              </View>
            )}
            <BuscadorPeriodo testID="pend-bp" busqueda={busqueda} onBusqueda={setBusqueda}
              atajos={[...ATAJOS_PENDIENTES]} seleccion={periodo}
              onAtajo={(k) => setPeriodo({ tipo: 'ATAJO', clave: k as 'U30' | 'TODO' })}
              onAbrirMes={() => setHojaPeriodo('MES')} onAbrirFechas={() => setHojaPeriodo('FECHAS')}
              onQuitar={() => setPeriodo(PERIODO_PENDIENTES_INICIAL)}
              resumen={`${textoPeriodoPendientes(periodo)} · ${vista.n} ${vista.n === 1 ? 'pendiente' : 'pendientes'}${naturaleza ? ` · ${naturaleza === 'POR_PAGAR' ? 'Por pagar' : 'Por cobrar'}` : ''}`}
              onLimpiar={naturaleza ? () => setNaturaleza(null) : undefined}
              buscandoEn={`Buscando en todo lo pendiente · ${vista.n} ${vista.n === 1 ? 'resultado' : 'resultados'}`} />
            {vista.anteriores && !buscando ? (
              <View testID="pendientes-anteriores" style={[s.aviso, { backgroundColor: c.partialSurface }]}>
                <Text testID="pendientes-anteriores-texto" style={[tipo.footnote, { color: c.textPrimary, flex: 1 }]}>{textoAnteriores(vista.anteriores, naturaleza)}</Text>
                <BotonTexto testID="pendientes-anteriores-ver" titulo="Ver" onPress={() => setPeriodo({ tipo: 'ATAJO', clave: 'TODO' })} />
              </View>
            ) : null}
            {conRentas && tareas.length > 0 ? (
              <View testID="pendientes-tareas" style={{ gap: espacio.s }}>
                <Text accessibilityRole="header" style={[tipo.footnote, { color: c.textSecondary, fontWeight: '600' }]}>{`Tareas ${tareas.length}`}</Text>
                {tareas.map(tareaFila)}
              </View>
            ) : null}
            {renta.aviso ? <Text testID="pendientes-aviso-renta" style={[tipo.footnote, { color: c.warningText }]}>{renta.aviso}</Text> : null}
            {carga.datos.n === 0 && carga.datos.secciones.sin_fecha.length === 0 ? (
              <Text testID="pendientes-vacio" style={[tipo.body, { color: c.textSecondary }]}>No hay nada pendiente.</Text>
            ) : vista.n === 0 ? (
              <View testID="pendientes-vacio-periodo" style={{ gap: 2 }}>
                <Text style={[tipo.body, { color: c.textPrimary }]}>{buscando ? `Nada coincide con «${busqueda.trim()}»` : `Nada pendiente en ${textoPeriodoPendientes(periodo).toLowerCase()}`}</Text>
                <Text style={[tipo.footnote, { color: c.textSecondary }]}>Cambia el periodo o busca por concepto.</Text>
              </View>
            ) : null}
            {seccion('Vencidas', vista.vencidas, 'vencidas')}
            {seccion('Con pago parcial', vista.parciales, 'parciales')}
            {seccion('Sin fecha', vista.sinFecha, 'sin-fecha')}
            <Text style={[tipo.footnote, { color: c.textSecondary }]}>Desliza a la izquierda para «Pagado» o «Cobrado» y a la derecha para «No hubo»; o toca la fila para ver sus opciones.</Text>
            {resueltas(carga.datos)}
          </>
        ) : null}
      </ScrollView>
      {swipe.hoja}
      {masTarea ? (
        <HojaMasTareaFin tarea={masTarea} onCerrar={() => setMasTarea(null)}
          onProrrogar={() => { setMasTarea(null); setRentaAbierta({ contratoId: masTarea.contrato_id, inicial: { t: 'A12' } }); }}
          onTerminar={() => { setMasTarea(null); setRentaAbierta({ contratoId: masTarea.contrato_id, inicial: { t: 'A10' } }); }} />
      ) : null}
      {rentaAbierta && rec ? (
        <RentasFlujo cliente={p.cliente} rentas={rec.rentas} contratos={rec.contratos} contratoId={rentaAbierta.contratoId} inicial={rentaAbierta.inicial}
          nuevoId={p.nuevoId} ahora={p.ahora} etiquetaOrigen="Pendientes" onPendienteCon={p.onPendienteCon}
          onSalir={(cambios) => { setRentaAbierta(null); if (cambios) { p.onCambios(); void cargar(); } }} />
      ) : null}
      {swipe.avisos}
      {hojaPeriodo === 'MES' && carga.fase === 'OK' ? (
        <SelectorMes testID="pend-sel-mes" hoyIso={hoyIso} nota={NOTA_MES_PENDIENTES}
          recuentos={recuentosPendientes([...carga.datos.secciones.vencidas, ...carga.datos.secciones.con_pago_parcial], naturaleza)}
          seleccion={periodo.tipo === 'MES' ? periodo : null}
          onElegir={(anio, mes) => { setPeriodo({ tipo: 'MES', anio, mes }); setHojaPeriodo(null); }} onCerrar={() => setHojaPeriodo(null)} />
      ) : null}
      {hojaPeriodo === 'FECHAS' ? (
        <HojaFechas testID="pend-fechas" hoyIso={hoyIso} inicial={periodo.tipo === 'FECHAS' ? periodo : null}
          onAplicar={(desde, hasta) => { setPeriodo({ tipo: 'FECHAS', desde, hasta }); setHojaPeriodo(null); }} onCerrar={() => setHojaPeriodo(null)} />
      ) : null}
    </View>
  );
}

const s = StyleSheet.create({
  raiz: { flex: 1 },
  cuerpo: { padding: espacio.l, gap: espacio.l },
  naturalezas: { flexDirection: 'row', gap: espacio.s },
  tarjeta: { flex: 1, gap: 2, borderWidth: 1, borderRadius: radio.m, padding: espacio.m },
  aviso: { flexDirection: 'row', alignItems: 'center', gap: espacio.s, borderRadius: radio.m, paddingHorizontal: espacio.m, paddingVertical: espacio.xs },
  grupo: { flexDirection: 'row', alignItems: 'center', gap: espacio.s, borderWidth: 1, borderRadius: radio.m, padding: espacio.m, minHeight: TACTIL_MIN },
  cabecera: { flexDirection: 'row', alignItems: 'center', gap: espacio.s, minHeight: TACTIL_MIN },
  resuelta: { flexDirection: 'row', alignItems: 'center', gap: espacio.m, minHeight: TACTIL_MIN, paddingVertical: espacio.xs },
  tarea: { flexDirection: 'row', alignItems: 'center', gap: espacio.m, minHeight: TACTIL_MIN + 12, paddingVertical: espacio.s, paddingHorizontal: espacio.m + 2 },
});
