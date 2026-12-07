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
// ============================================================

import { Ionicons } from '@expo/vector-icons';
import React, { useCallback, useEffect, useRef, useState } from 'react';
import { Pressable, RefreshControl, ScrollView, StyleSheet, Text, View } from 'react-native';

import type { ClienteApi, FilaPrevision, FilaResuelta, PendientesPrevisiones } from '../api/cliente';
import { CabeceraNavegacion, EstadoDato } from '../components/Basicos';
import { FilaPrevisionVista } from '../components/Prevision';
import { FilaDeslizable, propsScrollSwipe, propsZonaSwipe, type LadoSwipe } from '../components/AccionRapida';
import type { AdmisionCobro, TareaAlquiler } from '../api/rentas';
import { decidirGesto, textoAviso, textoEstadoObservado, tituloFilaRenta, tituloTarea } from '../domain/rentas';
import { isoLocal, diaMesAnioIso } from '../domain/fechas';
import { gestoCobroRenta } from '../state/gestoRenta';
import { rentasAsociadas, useRentasDisponiblesOpcional } from '../state/rentasApp';
import { HojaMasTareaFin, RentasFlujo, type DestinoRenta } from './RentasScreens';
import { useSwipePrevision } from '../components/SwipePrevision';
import { admiteSwipe, lineaResuelta, textoNaturaleza } from '../domain/prevision';
import { formatearEur } from '../domain/importe';
import { useTema } from '../theme/tema';
import { espacio, importe as estiloImporte, TACTIL_MIN, tipo } from '../theme/tokens';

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
  const { c } = useTema();
  const [carga, setCarga] = useState<Carga>({ fase: 'CARGANDO' });
  // ---------------- F06-04a M3 · rentas (solo con la sonda en 200 y los recursos asociados)
  const rec = rentasAsociadas(p.cliente);
  const conRentas = useRentasDisponiblesOpcional(rec?.rentas) && rec !== null;
  const [tareas, setTareas] = useState<TareaAlquiler[]>([]);
  const [rentaAbierta, setRentaAbierta] = useState<{ contratoId: string; inicial: DestinoRenta } | null>(null);
  const [masTarea, setMasTarea] = useState<Extract<TareaAlquiler, { tipo: 'FIN_CONTRATO' }> | null>(null);
  const [avisoRenta, setAvisoRenta] = useState<string | null>(null);
  const admisiones = useRef(new Map<string, AdmisionCobro>()).current;
  const [, setVersionAdm] = useState(0);
  /** Nombre del contrato de cada fila de renta (la fila trae un concepto genérico de la regla). */
  const [nombres, setNombres] = useState<Record<string, string>>({});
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
  });

  const esRenta = (f: FilaPrevision) => f.codigo === 'PREVISION_DE_RENTA';
  /** La fila de renta con su título («Renta ALLE · diciembre») si se conoce el contrato. */
  const vista = (f: FilaPrevision): FilaPrevision => (esRenta(f) && conRentas && f.contrato_id && nombres[f.contrato_id] ? { ...f, concepto: tituloFilaRenta(nombres[f.contrato_id], f.fecha_desde ?? f.fecha_hasta) } : f);
  // B1 · admisiones leídas con las filas (sin escritura), nunca en el gesto salvo cambio de día (§9.6).
  const clavesRenta = filas.filter((f) => esRenta(f) && f.estado === 'ABIERTA').map((f) => `${f.id}:${f.row_version}`).join('|');
  useEffect(() => {
    if (!conRentas || !rec) return;
    let vivo = true;
    void (async () => {
      const ids = [...new Set(filas.filter((x) => esRenta(x) && x.contrato_id).map((x) => x.contrato_id as string))].filter((id) => !(id in nombres));
      const leidos: Record<string, string> = {};
      for (const id of ids) {
        const r = await rec.contratos.contrato(id).catch(() => null);
        if (r && r.tipo === 'OK') leidos[id] = r.datos.contrato.nombre;
      }
      if (!vivo) return;
      if (ids.length > 0) setNombres((n) => ({ ...n, ...leidos }));
      for (const f of filas.filter((x) => esRenta(x) && x.estado === 'ABIERTA')) {
        const r = await rec.rentas.admisionCobro(f.id).catch(() => null);
        if (!vivo) return;
        if (r && r.tipo === 'OK') admisiones.set(f.id, r.datos);
        else admisiones.delete(f.id);
      }
      if (vivo) setVersionAdm((n) => n + 1);
    })();
    return () => {
      vivo = false;
    };
  }, [conRentas, clavesRenta]); // eslint-disable-line react-hooks/exhaustive-deps

  const gestoRenta = async (f: FilaPrevision) => {
    if (!rec || !f.contrato_id) return;
    setAvisoRenta(null);
    const d = await gestoCobroRenta({ fila: { id: f.id, concepto: vista(f).concepto }, cache: admisiones, diaActual: isoLocal(p.ahora()),
      consultar: (id) => rec.rentas.admisionCobro(id), lanzar: swipe.lanzar });
    if (d.accion === 'COBRAR') return;
    if (d.accion === 'NINGUNA') {
      if (d.estado === 'EN_CURSO') return;
      return setAvisoRenta(`No se puede cobrar desde aquí: ${d.estado === 'INCONSISTENTE' ? 'la renta no cuadra con sus datos' : textoEstadoObservado({ estado: d.estado, rama_cierre: d.estado === 'ABIERTA' ? null : 'OTRA' }).toLowerCase()}.`);
    }
    setRentaAbierta({ contratoId: f.contrato_id, inicial: { t: 'COBRO', previsionId: f.id, decision: d } });
  };
  /** Lados de una fila: la renta tiene SOLO el gesto de cobro de B1 (sin «No hubo»); la fila 2 lo deshabilita. */
  const ladosFila = (f: FilaPrevision): { principal?: LadoSwipe; alternativa?: LadoSwipe } => {
    if (!esRenta(f)) return swipe.lados(f);
    if (!conRentas || !f.contrato_id || f.estado !== 'ABIERTA') return {};
    const a = admisiones.get(f.id);
    if (a && decidirGesto({ tipo: 'OK', datos: a }).fila === 2) return {};
    return { principal: { etiqueta: 'Cobrado', icono: 'checkmark', tono: 'confirmar', onEjecutar: () => void gestoRenta(f) } };
  };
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

  const seccion = (titulo: string, todas: FilaPrevision[], clave: string) => {
    const filas = todas.filter((f) => !swipe.oculta(f.id));
    return filas.length === 0 ? null : (
      <View testID={`pendientes-${clave}`} style={{ gap: espacio.s }}>
        <Text accessibilityRole="header" style={[tipo.footnote, { color: c.textSecondary, fontWeight: '600' }]}>{titulo}</Text>
        {filas.map((f, i) => (
          <FilaPrevisionVista key={f.id} testID={`pendiente-${f.id}`} fila={vista(f)} usarQueda ultima={i === filas.length - 1}
            onPress={() => abrirFila(f)} {...ladosFila(f)} />
        ))}
      </View>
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
        {carga.fase === 'OK' ? (
          <>
            <View style={s.naturalezas}>
              <View style={s.naturaleza}>
                <Text style={[tipo.footnote, { color: c.textSecondary }]}>Por pagar</Text>
                <Text testID="por-pagar" style={[estiloImporte.secondary, { color: c.textPrimary, fontVariant: ['tabular-nums'] }]}>{textoNaturaleza(carga.datos.por_pagar, 'POR_PAGAR')}</Text>
              </View>
              <View style={s.naturaleza}>
                <Text style={[tipo.footnote, { color: c.textSecondary }]}>Por cobrar</Text>
                <Text testID="por-cobrar" style={[estiloImporte.secondary, { color: c.textPrimary, fontVariant: ['tabular-nums'] }]}>{textoNaturaleza(carga.datos.por_cobrar, 'POR_COBRAR')}</Text>
              </View>
            </View>
            {conRentas && tareas.length > 0 ? (
              <View testID="pendientes-tareas" style={{ gap: espacio.s }}>
                <Text accessibilityRole="header" style={[tipo.footnote, { color: c.textSecondary, fontWeight: '600' }]}>{`Tareas ${tareas.length}`}</Text>
                {tareas.map(tareaFila)}
              </View>
            ) : null}
            {avisoRenta ? <Text testID="pendientes-aviso-renta" style={[tipo.footnote, { color: c.warningText }]}>{avisoRenta}</Text> : null}
            {carga.datos.n === 0 && carga.datos.secciones.sin_fecha.length === 0 ? (
              <Text testID="pendientes-vacio" style={[tipo.body, { color: c.textSecondary }]}>No hay nada pendiente.</Text>
            ) : null}
            {seccion('Vencidas', carga.datos.secciones.vencidas, 'vencidas')}
            {seccion('Con pago parcial', carga.datos.secciones.con_pago_parcial, 'parciales')}
            {seccion('Sin fecha', carga.datos.secciones.sin_fecha, 'sin-fecha')}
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
    </View>
  );
}

const s = StyleSheet.create({
  raiz: { flex: 1 },
  cuerpo: { padding: espacio.l, gap: espacio.l },
  naturalezas: { flexDirection: 'row', gap: espacio.l },
  naturaleza: { flex: 1, gap: espacio.xs },
  cabecera: { flexDirection: 'row', alignItems: 'center', gap: espacio.s, minHeight: TACTIL_MIN },
  resuelta: { flexDirection: 'row', alignItems: 'center', gap: espacio.m, minHeight: TACTIL_MIN, paddingVertical: espacio.xs },
  tarea: { flexDirection: 'row', alignItems: 'center', gap: espacio.m, minHeight: TACTIL_MIN + 12, paddingVertical: espacio.s, paddingHorizontal: espacio.m + 2 },
});
