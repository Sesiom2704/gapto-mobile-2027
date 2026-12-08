// ============================================================
// GAPTO MOBILE 2027
// Fichero: RentasScreens.tsx
// Ruta: mobile/src/screens/RentasScreens.tsx
// Descripción: Pantallas de rentas de F06-04a M3 (lámina REN v0.23 con las enmiendas del contrato v0.4 §1 y §9.11; base de formularios `Formulario.tsx`, D-M3-01). A2 cobros previstos (L-REN-01); B7/B7b detalle de un cobro previsto con «Registrar cobro», «Perdonar lo que falta» (con cobros) o «No se cobró este mes» (sin cobros), siempre botones y nunca gesto; B8/B9 W4 con motivo obligatorio («Falta: el motivo»); B3b/B5 «Registrar cobro» (W2/W3) con la cuenta propuesta (la última usada) y editable, la fecha de hoy editable (anticipo), «Cobras ahora / Queda por cobrar», las obligaciones previstas («Le debes a …») y, tras confirmar, el resultado del hecho y sus obligaciones (B3c, «Le debes a Simón ›» abre «Pendiente con»; nunca se decide con `modo`); rechazos de la sección D (literal del servidor + acción; B4/B4b con los dos repartos del `detalle`), recuperación §5.4/§9.8 (B10 solo con `CANCELADA_POR_TERMINACION`; si no, «No se ha registrado este cobro» con el estado observado; relectura fallida, «Volver a cargar»; resultado desconocido, «Comprobando el cobro…» con la MISMA intención y el formulario bloqueado); A9 bloque de la renta en la ficha del contrato («Lleva / Duró · desde el inicio», fin actual, «Prorrogar» siempre visible y «Terminar contrato»); A10/A10b/A10c terminar (W6) con «Fin de mes / Día 15», motivo propuesto y editable, estimación etiquetada y separada del resultado del servidor (§9.1), fecha futura con el botón atenuado y la hoja de confirmación con ✕ y sin «Cancelar»; A12 prorrogar (W5) siempre con `nueva_fecha_fin` explícita al último día del mes; A1/A1b alta de la renta (W1; «Se cobra», «Desde» y «Tope» solo informan; sin «Cobrado en»); C3 pantalla de la tarea de fin de contrato. Escrituras con el patrón de intención de `ContratosScreen`: misma intención mientras el contenido no cambia; INDETERMINADO reintenta la misma; un rechazo la descarta. Ninguna pantalla escribe al abrirse. `RentasFlujo` encadena las pantallas sin librería de navegación.
// Versión: 0.1.0 (F06-04a M3 (mandato 0e9c3045…, contrato v0.4 cc3e8185…))
// Versión: 0.2.0 (F06-04a M3 noche 07→08 (mandato f65023a8…, contrato v0.4.1 a82d4fd7…, decisión 07l)): A2 «Vivienda / Tu parte» (D-M3-08) con los campos aditivos de L-REN-01 (`vivienda`, `tu_parte`) y el reparto de la última cuenta usada (L-CTA): «Vivienda ‹nombre› · 50 % tuya · 50 % Simón», «Cobrado en ‹cuenta› · 50 % tú · 50 % Simón», «Tu parte X de Y» y la nota; cada línea solo si el dato viene. B7 muestra también «Tu parte».
// Versión: 0.3.0 (F06-04a M3 · rebase sobre integ-m2-h4-pc (reanudacion 0808, mandato 7fea013a…; decision 08a, N3)): «No se cobró este mes» crítico (rojo) y centrado; «Terminar contrato» de A9 centrado; «Lleva», «Fin actual» y «Renta mensual» con la sangría de PERSONAS.
// ============================================================

import React, { useCallback, useEffect, useRef, useState } from 'react';
import { Pressable, ScrollView, StyleSheet, Text, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import type { ClienteApi, CuentaElegible, Respuesta } from '../api/cliente';
import type { ClienteContratos, ContratoDetalle } from '../api/contratos';
import { componerMarcaAlquiler } from '../api/rentas';
import type {
  AdmisionCobro,
  AmpliacionContratoL2,
  ClienteRentas,
  PayloadCobroRenta,
  PrevisionRenta,
  RentaContrato,
  ResultadoCobroRenta,
  TareaAlquiler,
} from '../api/rentas';
import { BotonPrimario, BotonTexto, CabeceraNavegacion, EstadoDato, Segmentado, Velo } from '../components/Basicos';
import { Caja, Campo, CampoTexto, estilosFormulario as ef, FilaLista, RotuloGrupo } from '../components/Formulario';
import { CampoFechaIso, FilaInfo, OpcionFila } from '../components/OpcionesContrato';
import { diaMesAnioIso, isoLocal } from '../domain/fechas';
import { formatearEur, parsearImporte } from '../domain/importe';
import { esFechaIso } from '../domain/intencion';
import {
  ajustarDia,
  decidirGesto,
  detalleRepartos,
  estimarFin,
  exigeRelectura,
  finProrrogaUnAnio,
  lineaPrevision,
  lineasResultado,
  MOTIVO_PRORROGA_PROPUESTO,
  MOTIVO_TERMINAR_PROPUESTO,
  recuperarTrasRechazo,
  resultadoProrroga,
  resultadoTerminacion,
  resumenCobro,
  textoDuracion,
  textoEstadoObservado,
  textoMes,
  textoMotivoAdmision,
  textoPartes,
  textoPodrianDejar,
  textoRepartoCuenta,
  textoRepartoVivienda,
  textoTuParte,
  textoRechazo,
  tituloPrevision,
  ultimoDiaPropuesto,
  TEXTO_ALTA_NOTA,
  TEXTO_COMPROBANDO,
  TEXTO_CON_COBROS,
  TEXTO_ESTIMACION,
  TEXTO_FALTA_FIN_PASADO,
  TEXTO_FALTA_MOTIVO,
  TEXTO_FIN_FUTURO,
  TEXTO_NO_COMPROBADO,
  TEXTO_PRORROGA_FIN_DE_MES,
  TEXTO_TERMINAR_NOTA,
  TEXTO_VOLVER_A_CARGAR,
  type DecisionGesto,
  type Recuperacion,
  type TextoRechazo,
} from '../domain/rentas';
import { releerRenta } from '../state/rentasApp';
import { useTema } from '../theme/tema';
import { espacio, importe as estiloImporte, radio, TACTIL_MIN, tipo } from '../theme/tokens';

const eur = (v: string | null | undefined) => (v === null || v === undefined ? 'Desconocido' : formatearEur(v));
const restar = (a: string, b: string) => ((Math.round(Number(a) * 100) - Math.round(Number(b) * 100)) / 100).toFixed(2);

// ================================================================ piezas comunes
/** Lectura L-REN-01 de un contrato. */
export function useRenta(rentas: ClienteRentas, contratoId: string) {
  const [renta, setRenta] = useState<RentaContrato | null>(null);
  const [error, setError] = useState(false);
  const cargar = useCallback(async () => {
    setError(false);
    const r = await rentas.renta(contratoId);
    if (r.tipo === 'OK') setRenta(r.datos);
    else setError(true);
    return r.tipo === 'OK' ? r.datos : null;
  }, [rentas, contratoId]);
  useEffect(() => {
    void cargar();
  }, [cargar]);
  return { renta, error, cargar };
}

/** Patrón de `ContratosScreen`: la misma intención mientras el contenido no cambia; un rechazo la descarta. */
function useIntenciones(nuevoId: () => string) {
  const ref = useRef<Record<string, string>>({});
  return {
    de: (clave: string) => (ref.current[clave] ??= nuevoId()),
    descartar: (clave: string) => {
      delete ref.current[clave];
    },
  };
}

/** Hoja con ✕ y cierre tocando fuera; sin «Cancelar» (regla D3 de 11-27). */
export function HojaRenta(p: { testID: string; titulo: string; onCerrar: () => void; children: React.ReactNode }) {
  const { c } = useTema();
  const inset = useSafeAreaInsets();
  return (
    <View style={StyleSheet.absoluteFill}>
      <Pressable testID={`${p.testID}-velo`} accessibilityLabel="Cerrar" onPress={p.onCerrar} style={StyleSheet.absoluteFill}>
        <Velo />
      </Pressable>
      <View testID={p.testID} style={[s.hoja, { backgroundColor: c.surfacePrimary, paddingBottom: inset.bottom + espacio.l }]}>
        <View style={s.hojaCab}>
          <Text accessibilityRole="header" style={[tipo.titleSmall, { color: c.textPrimary, flex: 1 }]}>{p.titulo}</Text>
          <Pressable testID={`${p.testID}-cerrar`} accessibilityRole="button" accessibilityLabel="Cerrar" onPress={p.onCerrar} hitSlop={8} style={s.aspa}>
            <Text style={[tipo.titleSmall, { color: c.textSecondary }]}>✕</Text>
          </Pressable>
        </View>
        {p.children}
      </View>
    </View>
  );
}

function Nota(p: { texto: string; testID?: string }) {
  const { c } = useTema();
  return <Text testID={p.testID} style={[tipo.footnote, { color: c.textSecondary, textAlign: 'center' }]}>{p.texto}</Text>;
}

function CajaRechazo(p: { t: TextoRechazo; testID: string }) {
  return <Caja testID={p.testID} aviso={{ tipo: 'AVISO', texto: p.t.caja }} />;
}

function Pantalla(p: { testID: string; titulo: string; atras: string; onAtras: () => void; children: React.ReactNode; capa?: React.ReactNode }) {
  const { c } = useTema();
  const inset = useSafeAreaInsets();
  return (
    <View testID={p.testID} style={[StyleSheet.absoluteFill, { backgroundColor: c.background }]}>
      <CabeceraNavegacion titulo={p.titulo} atras={{ etiqueta: p.atras, onPress: p.onAtras }} testIDAtras={`${p.testID}-atras`} />
      <ScrollView contentContainerStyle={[ef.cuerpo, { paddingBottom: inset.bottom + espacio.xxl }]} keyboardShouldPersistTaps="handled">{p.children}</ScrollView>
      {p.capa}
    </View>
  );
}

// ================================================================ A9 · bloque de la renta en la ficha del contrato
export function RentaContratoBloque(p: {
  rentas: ClienteRentas;
  contrato: ContratoDetalle & AmpliacionContratoL2;
  refresco?: number;
  onIr: (d: DestinoRenta) => void;
}) {
  const { c } = useTema();
  const [renta, setRenta] = useState<RentaContrato | null>(null);
  const [error, setError] = useState(false);
  const [completar, setCompletar] = useState(false);
  const id = p.contrato.contrato_id;
  useEffect(() => {
    let vivo = true;
    void (async () => {
      const [r, t] = await Promise.all([p.rentas.renta(id), p.rentas.tareas()]);
      if (!vivo) return;
      if (r.tipo === 'OK') setRenta(r.datos);
      else setError(true);
      setCompletar(t.tipo === 'OK' && t.datos.tareas.some((x) => x.tipo === 'COMPLETA_RENTA' && x.contrato_id === id));
    })();
    return () => {
      vivo = false;
    };
  }, [id, p.refresco, p.rentas]);
  const lleva = textoDuracion(p.contrato.duracion);
  const finActual = p.contrato.fin_actual ?? p.contrato.fecha_fin_real ?? p.contrato.fecha_fin_prevista;
  const vigente = p.contrato.estado_documental === 'FORMALIZADO' && p.contrato.fecha_fin_real === null;
  return (
    <View testID="renta-bloque" style={{ gap: espacio.m }}>
      <RotuloGrupo texto="Renta" />
      {lleva ? <FilaInfo testID="renta-lleva" etiqueta={lleva.etiqueta} valor={lleva.valor} sangria /> : null}
      {finActual ? <FilaInfo testID="renta-fin-actual" etiqueta="Fin actual" valor={diaMesAnioIso(finActual)} sangria /> : null}
      {error ? <EstadoDato testID="renta-error" estado="ERROR_CARGA" detalle="No se pudo cargar la renta" /> : null}
      {renta?.estado_renta === 'OK' && renta.regla ? (
        <>
          <FilaInfo testID="renta-importe" etiqueta="Renta mensual" valor={eur(renta.regla.importe)} sangria />
          <FilaLista testID="renta-cobros" titulo="Cobros previstos" detalle={renta.ultima_cuenta_cobro ? `Última cuenta usada: ${renta.ultima_cuenta_cobro.nombre}` : undefined} onPress={() => p.onIr({ t: 'A2' })} />
        </>
      ) : null}
      {renta?.estado_renta === 'INCONSISTENTE' ? (
        <Text testID="renta-inconsistente" style={[tipo.footnote, { color: c.warningText }]}>La renta de este contrato no cuadra con sus datos ({renta.codigo_inconsistencia ?? 'sin código'}). No se puede cobrar ni cambiar desde aquí.</Text>
      ) : null}
      {renta?.estado_renta === 'SIN_RENTA' && completar && vigente ? (
        <BotonPrimario testID="renta-completar" titulo="Completar la renta" onPress={() => p.onIr({ t: 'A1' })} />
      ) : null}
      {renta?.estado_renta === 'OK' && vigente ? (
        <View style={{ gap: espacio.m }}>
          {/* §9.3: «Prorrogar» siempre visible en la ficha mientras no exista la tarea de revisión (04b; R-M3-05). */}
          <BotonPrimario testID="renta-prorrogar" titulo="Prorrogar un año" onPress={() => p.onIr({ t: 'A12' })} />
          <BotonTexto testID="renta-terminar" titulo="Terminar contrato" critico centrado onPress={() => p.onIr({ t: 'A10' })} />
        </View>
      ) : null}
    </View>
  );
}

// ================================================================ A2 · cobros previstos
function CobrosPrevistosScreen(p: { rentas: ClienteRentas; contratoId: string; nombre: string; hoy: string; onAtras: () => void; onAbrir: (id: string) => void }) {
  const { c } = useTema();
  const { renta, error, cargar } = useRenta(p.rentas, p.contratoId);
  // A2 (D-M3-08): reparto de la última cuenta usada (L-CTA, solo lectura); sin respuesta, la línea no se muestra.
  const [repartoCuenta, setRepartoCuenta] = useState<string | null>(null);
  const cuentaId = renta?.ultima_cuenta_cobro?.cuenta_id ?? null;
  useEffect(() => {
    if (!cuentaId) return setRepartoCuenta(null);
    let vivo = true;
    void p.rentas.repartoCuenta(cuentaId, p.hoy).then((r) => {
      if (vivo) setRepartoCuenta(r.tipo === 'OK' ? textoRepartoCuenta(r.datos.reparto) : null);
    }).catch(() => undefined);
    return () => {
      vivo = false;
    };
  }, [cuentaId, p.hoy]); // eslint-disable-line react-hooks/exhaustive-deps
  const proxima = renta?.previsiones.find((x) => x.rama_cierre === null) ?? null;
  const tuParte = proxima ? textoTuParte(proxima.tu_parte, proxima.importe_esperado) : null;
  return (
    <Pantalla testID="renta-a2" titulo="Cobros previstos" atras={`Contrato ${p.nombre}`} onAtras={p.onAtras}>
      {renta === null && !error ? <EstadoDato estado="CARGANDO" testID="renta-a2-cargando" /> : null}
      {error ? <BotonTexto testID="renta-a2-error" titulo="No se pudo cargar. Tocar para reintentar" onPress={() => void cargar()} /> : null}
      {renta?.estado_renta === 'INCONSISTENTE' ? (
        <Text testID="renta-a2-inconsistente" style={[tipo.footnote, { color: c.warningText }]}>La renta no cuadra con sus datos: no se puede cobrar desde aquí.</Text>
      ) : null}
      {renta?.estado_renta === 'SIN_RENTA' ? <Nota testID="renta-a2-sin-renta" texto="Este contrato todavía no tiene renta." /> : null}
      {renta?.previsiones.map((x, i) => (
        <FilaLista key={x.id} testID={`renta-a2-${x.id}`} titulo={tituloPrevision(x)} detalle={lineaPrevision(x, diaMesAnioIso)} ultima={i === renta.previsiones.length - 1}
          derecha={<Text style={[estiloImporte.compact, { color: c.textPrimary }]}>{eur(x.importe_esperado)}</Text>} onPress={() => p.onAbrir(x.id)} />
      ))}
      {renta?.vivienda ? <FilaInfo testID="renta-a2-vivienda" etiqueta={`Vivienda ${renta.vivienda.nombre}`} valor={textoRepartoVivienda(renta.vivienda.partes)} /> : null}
      {renta?.ultima_cuenta_cobro ? (
        <FilaInfo testID="renta-a2-cuenta" etiqueta="Cobrado en" valor={repartoCuenta ? `${renta.ultima_cuenta_cobro.nombre} · ${repartoCuenta}` : renta.ultima_cuenta_cobro.nombre} />
      ) : null}
      {tuParte ? <FilaInfo testID="renta-a2-tu-parte" etiqueta="Tu parte" valor={tuParte} /> : null}
      {renta?.estado_renta === 'OK' ? (
        <Nota texto={renta.ultima_cuenta_cobro
          ? `El cobro entra entero en ${renta.ultima_cuenta_cobro.nombre}. Tu Resultado del mes cuenta solo tu parte, según la vivienda.`
          : 'Los cobros previstos no son ingresos hasta que los cobras. Tu Resultado del mes cuenta solo tu parte, según la vivienda.'} />
      ) : null}
    </Pantalla>
  );
}

// ================================================================ B7 / B7b · detalle de un cobro previsto
function DetalleRentaScreen(p: { rentas: ClienteRentas; contratoId: string; previsionId: string; atras: string; refresco: number; onAtras: () => void; onIr: (d: DestinoRenta) => void }) {
  const { c } = useTema();
  const { renta, error, cargar } = useRenta(p.rentas, p.contratoId);
  useEffect(() => {
    if (p.refresco > 0) void cargar();
  }, [p.refresco]); // eslint-disable-line react-hooks/exhaustive-deps
  const x = renta?.previsiones.find((y) => y.id === p.previsionId) ?? null;
  return (
    <Pantalla testID="renta-b7" titulo={x ? tituloPrevision(x) : 'Renta'} atras={p.atras} onAtras={p.onAtras}>
      {renta === null && !error ? <EstadoDato estado="CARGANDO" testID="renta-b7-cargando" /> : null}
      {error ? <BotonTexto testID="renta-b7-error" titulo="No se pudo cargar. Tocar para reintentar" onPress={() => void cargar()} /> : null}
      {renta !== null && x === null ? <Nota testID="renta-b7-no-existe" texto="Este cobro previsto ya no existe." /> : null}
      {x ? (
        <>
          <FilaInfo testID="renta-b7-prevista" etiqueta="Prevista" valor={eur(x.importe_esperado)} />
          <FilaInfo testID="renta-b7-cobrado" etiqueta="Cobrado" valor={eur(x.cubierto)} />
          {textoTuParte(x.tu_parte, x.importe_esperado) ? <FilaInfo testID="renta-b7-tu-parte" etiqueta="Tu parte" valor={textoTuParte(x.tu_parte, x.importe_esperado) as string} /> : null}
          {x.rama_cierre === null ? <FilaInfo testID="renta-b7-falta" etiqueta="Falta" valor={eur(x.queda)} /> : null}
          {x.rama_cierre !== null ? <FilaInfo testID="renta-b7-estado" etiqueta="Estado" valor={textoEstadoObservado(x)} /> : null}
          {x.acciones.includes('PERDONAR') ? <Nota texto="Puedes registrar otro cobro cuando te pague la diferencia, o perdonarla." /> : null}
          {x.acciones.includes('NO_COBRADA') ? <Nota texto={`Aún no hay ningún cobro de ${textoMes(x.clave_mes)}. Regístralo cuando te pague o, si ese mes no se va a cobrar, indícalo.`} /> : null}
          {x.acciones.includes('COBRAR') ? <BotonPrimario testID="renta-b7-cobrar" titulo="Registrar cobro" onPress={() => p.onIr({ t: 'COBRO', previsionId: x.id, decision: null })} /> : null}
          {x.acciones.includes('PERDONAR') ? <BotonTexto testID="renta-b7-perdonar" titulo="Perdonar lo que falta" onPress={() => p.onIr({ t: 'PERDON', previsionId: x.id, modo: 'PERDONAR' })} /> : null}
          {x.acciones.includes('NO_COBRADA') ? <BotonTexto testID="renta-b7-no-cobrada" titulo="No se cobró este mes" critico centrado onPress={() => p.onIr({ t: 'PERDON', previsionId: x.id, modo: 'NO_COBRADA' })} /> : null}
          {x.rama_cierre === null && x.acciones.length === 0 ? <Text style={[tipo.footnote, { color: c.textSecondary }]}>Sin acciones disponibles.</Text> : null}
        </>
      ) : null}
    </Pantalla>
  );
}

// ================================================================ B8 / B9 · perdonar o «no se cobró» (W4)
function PerdonScreen(p: { rentas: ClienteRentas; contratoId: string; previsionId: string; modo: 'PERDONAR' | 'NO_COBRADA'; nuevoId: () => string; onAtras: () => void; onHecho: () => void }) {
  const { renta, cargar } = useRenta(p.rentas, p.contratoId);
  const [motivo, setMotivo] = useState('');
  const [ocupado, setOcupado] = useState(false);
  const [aviso, setAviso] = useState<string | null>(null);
  const int = useIntenciones(p.nuevoId);
  const x = renta?.previsiones.find((y) => y.id === p.previsionId) ?? null;
  const perdonar = p.modo === 'PERDONAR';
  const enviar = async () => {
    if (!x || motivo.trim() === '' || ocupado) return;
    const clave = `w4|${x.id}|${x.row_version}|${motivo.trim()}`;
    setOcupado(true);
    setAviso(null);
    const r = await p.rentas.perdonar({ intencion_id: int.de(clave), contrato_id: p.contratoId, prevision_id: x.id, prevision_row_version: x.row_version, motivo: motivo.trim() });
    setOcupado(false);
    if (r.tipo === 'OK') return p.onHecho();
    if (r.tipo === 'INDETERMINADO') return setAviso('No se ha podido confirmar. Vuelve a tocar el botón: no se duplicará.');
    int.descartar(clave);
    setAviso(textoRechazo(perdonar ? 'PERDON' : 'NO_COBRADA', r.codigo, r.mensaje, r.detalle).caja);
    if (exigeRelectura(r.codigo)) void cargar();
  };
  const titulo = perdonar ? 'Perdonar' : 'No se cobró';
  return (
    <Pantalla testID={perdonar ? 'renta-b8' : 'renta-b9'} titulo={titulo} atras={x ? tituloPrevision(x) : 'Renta'} onAtras={p.onAtras}>
      {aviso ? <Caja testID="renta-w4-aviso" aviso={{ tipo: 'AVISO', texto: aviso }} /> : null}
      {x ? (
        <>
          {perdonar ? <FilaInfo testID="renta-w4-falta" etiqueta="Falta por cobrar" valor={eur(x.queda)} /> : <FilaInfo testID="renta-w4-prevista" etiqueta="Prevista" valor={eur(x.importe_esperado)} />}
          <FilaInfo testID="renta-w4-cobrado" etiqueta={perdonar ? 'Queda cobrado' : 'Cobrado'} valor={eur(x.cubierto)} />
          <Campo etiqueta="Motivo">
            <CampoTexto testID="renta-w4-motivo" etiqueta="Motivo" marcador={perdonar ? 'Escribe por qué lo perdonas' : 'Escribe por qué no se cobró'} valor={motivo} onCambiar={setMotivo} />
          </Campo>
          <Nota texto={perdonar
            ? `El cobro de ${textoMes(x.clave_mes)} se cierra con ${eur(x.cubierto)}. No es un gasto: ${eur(x.queda)} simplemente no se cobran.`
            : `El cobro previsto de ${textoMes(x.clave_mes)} se cierra sin ningún cobro. No es un gasto y no cambia ninguna cuenta.`} />
          <BotonPrimario testID="renta-w4-enviar" titulo={perdonar ? `Perdonar ${eur(x.queda)}` : 'Guardar: no se cobró'} cargando={ocupado}
            deshabilitado={motivo.trim() === ''} ayuda={motivo.trim() === '' ? TEXTO_FALTA_MOTIVO : undefined} onPress={() => void enviar()} />
          {motivo.trim() === '' ? <FaltaTexto testID="renta-w4-falta-motivo" texto={TEXTO_FALTA_MOTIVO} /> : null}
        </>
      ) : <EstadoDato estado="CARGANDO" />}
    </Pantalla>
  );
}

function FaltaTexto(p: { texto: string; testID?: string }) {
  const { c } = useTema();
  return <Text testID={p.testID} style={[tipo.footnote, { color: c.warningText, textAlign: 'center' }]}>{p.texto}</Text>;
}

// ================================================================ B3b / B5 · registrar cobro (W2/W3) y recuperación
type FaseCobro =
  | { f: 'FORM' }
  | { f: 'COMPROBANDO' }
  | { f: 'HECHO'; r: ResultadoCobroRenta }
  | { f: 'RECUPERACION'; rec: Recuperacion }
  | { f: 'RECHAZO'; t: TextoRechazo; codigo: string; detalle?: Record<string, unknown> };

export function CobroRentaScreen(p: {
  cliente: ClienteApi;
  rentas: ClienteRentas;
  contratos: ClienteContratos;
  contratoId: string;
  previsionId: string;
  /** La decisión del gesto (§9.5), si se llega deslizando; null desde el detalle. */
  decision: DecisionGesto | null;
  nuevoId: () => string;
  ahora: () => Date;
  atras: string;
  onAtras: () => void;
  onHecho: () => void;
  onVerContrato?: () => void;
  onPendienteCon?: (t: { terceroId: string; nombre: string }) => void;
}) {
  const { c } = useTema();
  const hoy = isoLocal(p.ahora());
  const { renta, error, cargar } = useRenta(p.rentas, p.contratoId);
  const [adm, setAdm] = useState<AdmisionCobro | null>(p.decision && 'admision' in p.decision ? p.decision.admision : null);
  const [avisoLectura, setAvisoLectura] = useState<string | null>(p.decision?.fila === 1 ? TEXTO_NO_COMPROBADO : null);
  const [importe, setImporte] = useState('');
  const [fecha, setFecha] = useState(hoy);
  const [cuenta, setCuenta] = useState<{ id: string; nombre: string } | null>(null);
  const [cuentas, setCuentas] = useState<CuentaElegible[] | null>(null);
  const [eligiendo, setEligiendo] = useState(false);
  const [obligaciones, setObligaciones] = useState<{ actor_id: string; importe: string; nombre: string }[]>([]);
  const [fase, setFase] = useState<FaseCobro>({ f: 'FORM' });
  const [ocupado, setOcupado] = useState(false);
  const enVuelo = useRef<PayloadCobroRenta | null>(null);
  const int = useIntenciones(p.nuevoId);
  const listo = useRef(false);

  // Admisión (solo lectura) si se llega desde el detalle: da la cuenta propuesta (la última usada). Nunca escribe.
  useEffect(() => {
    if (p.decision !== null) return;
    let vivo = true;
    void (async () => {
      const r = await p.rentas.admisionCobro(p.previsionId);
      if (!vivo) return;
      if (r.tipo === 'OK') setAdm(r.datos);
      else setAvisoLectura(TEXTO_NO_COMPROBADO);
    })();
    return () => {
      vivo = false;
    };
  }, [p.previsionId]); // eslint-disable-line react-hooks/exhaustive-deps

  const x = renta?.previsiones.find((y) => y.id === p.previsionId) ?? null;
  // Datos propuestos (una vez): importe = lo que queda, fecha = hoy (editable), cuenta = la última usada.
  useEffect(() => {
    if (listo.current || !x) return;
    if (p.decision === null && adm === null && avisoLectura === null) return;
    listo.current = true;
    const pr = p.decision?.fila === 1 ? null : adm?.propuesta ?? null;
    setImporte(pr ? pr.importe.replace('.', ',') : x.queda ? x.queda.replace('.', ',') : '');
    setFecha(pr ? pr.fecha : hoy);
    if (pr) setCuenta({ id: pr.cuenta_id, nombre: pr.cuenta_nombre });
    if (adm && p.decision?.fila !== 1) setObligaciones(adm.obligaciones_previstas.map((o) => ({ actor_id: o.actor_id, importe: o.importe, nombre: o.nombre })));
  }, [x, adm, avisoLectura]); // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    let vivo = true;
    void p.cliente.cuentasElegibles('INGRESO', esFechaIso(fecha) ? fecha : hoy).then((r) => {
      if (vivo) setCuentas(r.tipo === 'OK' ? r.datos.cuentas : null);
    }).catch(() => undefined);
    return () => {
      vivo = false;
    };
  }, [fecha]); // eslint-disable-line react-hooks/exhaustive-deps

  const imp = parsearImporte(importe);
  const propuesta = adm?.propuesta ?? null;
  // Las obligaciones previstas valen para la propuesta (cuenta, fecha e importe); si cambian, no se mandan.
  const mismaPropuesta = propuesta !== null && cuenta?.id === propuesta.cuenta_id && fecha === propuesta.fecha && imp.ok && imp.valor === propuesta.importe;
  const obligacionesAEnviar = mismaPropuesta || fase.f === 'RECHAZO' ? obligaciones : [];
  const falta = !imp.ok ? 'Falta: el importe' : !esFechaIso(fecha) ? 'Falta: la fecha' : fecha > hoy ? 'Falta: una fecha de hoy o anterior' : cuenta === null ? 'Falta: elegir la cuenta' : null;
  const bloqueado = fase.f === 'COMPROBANDO';

  const responder = async (r: Respuesta<ResultadoCobroRenta>, clave: string) => {
    if (r.tipo === 'OK') {
      enVuelo.current = null;
      return setFase({ f: 'HECHO', r: r.datos });
    }
    if (r.tipo === 'INDETERMINADO') return setFase({ f: 'COMPROBANDO' }); // B: misma intención, mismo payload
    enVuelo.current = null;
    int.descartar(clave);
    if (exigeRelectura(r.codigo)) {
      const rl = await releerRenta({ rentas: p.rentas, contratos: p.contratos }, p.contratoId);
      return setFase({ f: 'RECUPERACION', rec: recuperarTrasRechazo(p.previsionId, rl, diaMesAnioIso) });
    }
    if (r.codigo === 'OBLIGACION_COTITULAR_REQUERIDA') {
      const esp = Array.isArray(r.detalle?.esperadas) ? (r.detalle?.esperadas as { actor_id: string; importe: string }[]) : [];
      setObligaciones(esp.map((o) => ({ actor_id: o.actor_id, importe: o.importe, nombre: obligaciones.find((y) => y.actor_id === o.actor_id)?.nombre ?? 'tu copropietario' })));
    }
    if (r.codigo === 'IMPORTE_SUPERA_PENDIENTE') void cargar();
    setFase({ f: 'RECHAZO', t: textoRechazo('COBRO', r.codigo, r.mensaje, r.detalle), codigo: r.codigo, detalle: r.detalle });
  };

  const registrar = async () => {
    if (!x || falta !== null || !imp.ok || !cuenta || ocupado) return;
    const contenido = { contrato_id: p.contratoId, prevision_id: x.id, prevision_row_version: x.row_version, cuenta_id: cuenta.id, fecha_cobro: fecha, importe: imp.valor,
      obligaciones: obligacionesAEnviar.map((o) => ({ actor_id: o.actor_id, importe: o.importe })) };
    const clave = JSON.stringify(contenido);
    const payload: PayloadCobroRenta = { intencion_id: int.de(clave), ...contenido };
    enVuelo.current = payload;
    setOcupado(true);
    setFase({ f: 'FORM' });
    const r = await p.rentas.cobrar(payload);
    setOcupado(false);
    await responder(r, clave);
  };
  /** B (§9.8): se reconcilia por identidad, con la MISMA intención y el MISMO payload. */
  const comprobar = async () => {
    const payload = enVuelo.current;
    if (!payload || ocupado) return;
    setOcupado(true);
    const r = await p.rentas.cobrar(payload);
    setOcupado(false);
    const { intencion_id: _i, ...contenido } = payload;
    await responder(r, JSON.stringify(contenido));
  };

  // ---------------- resultado (B3c): del hecho y sus obligaciones, nunca de `modo`
  if (fase.f === 'HECHO') {
    const res = resumenCobro(fase.r);
    return (
      <Pantalla testID="renta-cobro-hecho" titulo="Cobro registrado" atras={p.atras} onAtras={p.onHecho}>
        <FilaInfo testID="renta-hecho-total" etiqueta="Total del hecho" valor={`+${eur(res.total)}`} />
        {res.tuParte !== null ? <FilaInfo testID="renta-hecho-tu-parte" etiqueta="Tu parte" valor={eur(res.tuParte)} /> : null}
        {res.otras.map((o, i) => <FilaInfo key={`o${i}`} testID={`renta-hecho-parte-${i}`} etiqueta={`Parte de ${o.nombre}`} valor={eur(o.importe)} />)}
        {res.debes.map((d, i) => (
          <FilaLista key={`d${i}`} testID={`renta-hecho-debes-${i}`} titulo={`Le debes a ${d.nombre}`} detalle={eur(d.importe)}
            onPress={() => (d.tercero_id ? p.onPendienteCon?.({ terceroId: d.tercero_id, nombre: d.nombre }) : undefined)} />
        ))}
        <BotonPrimario testID="renta-hecho-cerrar" titulo="Hecho" onPress={p.onHecho} />
      </Pantalla>
    );
  }
  // ---------------- B10 / «No se ha registrado este cobro» (§5.4)
  if (fase.f === 'RECUPERACION') {
    const rec = fase.rec;
    return (
      <Pantalla testID={rec.pantalla === 'B10' ? 'renta-b10' : 'renta-no-registrado'} titulo={x ? tituloPrevision(x) : 'Renta'} atras={p.atras} onAtras={p.onAtras}>
        <Caja testID="renta-recuperacion-caja" aviso={{ tipo: 'AVISO', texto: rec.pantalla === 'B10' ? rec.titulo : `${rec.titulo}.` }} />
        {rec.estado ? <FilaInfo testID="renta-recuperacion-estado" etiqueta="Estado" valor={rec.estado} /> : null}
        {rec.accion === 'VER_CONTRATO' && p.onVerContrato ? <BotonTexto testID="renta-recuperacion-contrato" titulo="Ver el contrato" onPress={p.onVerContrato} /> : null}
        {rec.accion === 'VOLVER_A_CARGAR' ? (
          <BotonPrimario testID="renta-recuperacion-recargar" titulo={TEXTO_VOLVER_A_CARGAR} onPress={async () => {
            const rl = await releerRenta({ rentas: p.rentas, contratos: p.contratos }, p.contratoId);
            setFase({ f: 'RECUPERACION', rec: recuperarTrasRechazo(p.previsionId, rl, diaMesAnioIso) });
          }} />
        ) : null}
        {rec.accion === 'VOLVER_A_COBRAR' ? (
          <BotonPrimario testID="renta-recuperacion-cobrar" titulo="Ver el cobro con los datos nuevos" onPress={() => {
            listo.current = false;
            setAdm(null);
            setAvisoLectura(null);
            void cargar();
            void p.rentas.admisionCobro(p.previsionId).then((r) => (r.tipo === 'OK' ? setAdm(r.datos) : setAvisoLectura(TEXTO_NO_COMPROBADO)));
            setFase({ f: 'FORM' });
          }} />
        ) : null}
      </Pantalla>
    );
  }

  const parcial = x !== null && Number(x.cubierto) > 0;
  const repartos = fase.f === 'RECHAZO' ? detalleRepartos(fase.detalle) : null;
  const motivoAdm = p.decision && p.decision.fila === 6 ? textoMotivoAdmision(p.decision.motivo) : p.decision && p.decision.fila === 0 ? textoMotivoAdmision(p.decision.motivo) : null;
  const sinSalida = fase.f === 'RECHAZO' && fase.t.accion === 'SIN_SALIDA';
  return (
    <Pantalla testID="renta-cobro" titulo="Registrar cobro" atras={p.atras} onAtras={p.onAtras}
      capa={eligiendo ? (
        <HojaRenta testID="renta-cobro-cuentas" titulo="Cobrado en" onCerrar={() => setEligiendo(false)}>
          {cuentas === null ? <EstadoDato estado="ERROR_CARGA" detalle="No se pudieron cargar las cuentas" /> : null}
          {(cuentas ?? []).map((k) => (
            <OpcionFila key={k.cuenta_id} testID={`renta-cobro-cuenta-${k.cuenta_id}`} titulo={k.nombre} seleccionada={cuenta?.id === k.cuenta_id}
              onPress={() => { setCuenta({ id: k.cuenta_id, nombre: k.nombre }); setEligiendo(false); if (fase.f === 'RECHAZO') setFase({ f: 'FORM' }); }} />
          ))}
        </HojaRenta>
      ) : null}>
      {renta === null && !error ? <EstadoDato estado="CARGANDO" testID="renta-cobro-cargando" /> : null}
      {error ? <BotonTexto testID="renta-cobro-error" titulo="No se pudo cargar. Tocar para reintentar" onPress={() => void cargar()} /> : null}
      {avisoLectura ? <Caja testID="renta-cobro-aviso-lectura" aviso={{ tipo: 'AVISO', texto: avisoLectura }} /> : null}
      {fase.f === 'RECHAZO' ? <CajaRechazo testID="renta-cobro-rechazo" t={fase.t} /> : null}
      {bloqueado ? <Caja testID="renta-cobro-comprobando" aviso={{ tipo: 'AVISO', texto: TEXTO_COMPROBANDO }} /> : null}
      {repartos ? (
        <View testID="renta-cobro-repartos" style={{ gap: espacio.xs }}>
          <FilaInfo testID="renta-cobro-reparto-vivienda" etiqueta={`Vivienda el ${diaMesAnioIso(repartos.vivienda.fecha)}`} valor={textoPartes(repartos.vivienda.partes)} />
          <FilaInfo testID="renta-cobro-reparto-cuenta" etiqueta={`Cuenta el ${diaMesAnioIso(repartos.cuenta.fecha)}`} valor={textoPartes(repartos.cuenta.partes)} />
        </View>
      ) : null}
      {x ? (
        <>
          <Campo etiqueta="Importe recibido">
            {bloqueado ? <Text style={[estiloImporte.primary, { color: c.textPrimary }]}>{importe}</Text>
              : <CampoTexto testID="renta-cobro-importe" etiqueta="Importe recibido" importe valor={importe} onCambiar={(t) => { setImporte(t); if (fase.f === 'RECHAZO') setFase({ f: 'FORM' }); }} />}
          </Campo>
          <Campo etiqueta="Cobrado en">
            <Pressable testID="renta-cobro-cuenta" accessibilityRole="button" disabled={bloqueado} onPress={() => setEligiendo(true)}
              style={[s.selector, { borderColor: c.borderStandard, backgroundColor: c.surfacePrimary }]}>
              <Text style={[tipo.body, { color: cuenta ? c.textPrimary : c.textSecondary }]}>{cuenta ? `${cuenta.nombre} ›` : 'Elegir la cuenta ›'}</Text>
            </Pressable>
          </Campo>
          {cuenta && propuesta && cuenta.id === propuesta.cuenta_id ? <Text style={[tipo.caption, { color: c.textSecondary }]}>La última usada en esta renta · tócala para cambiarla</Text> : null}
          {motivoAdm ? <Text testID="renta-cobro-motivo" style={[tipo.footnote, { color: c.warningText }]}>{motivoAdm}</Text> : null}
          <Campo etiqueta="Fecha">
            {bloqueado ? <Text style={[tipo.body, { color: c.textPrimary }]}>{diaMesAnioIso(fecha)}</Text>
              : <CampoFechaIso key={`f${fecha === hoy ? 'h' : 'o'}${listo.current ? 1 : 0}`} testID="renta-cobro-fecha" etiqueta="Fecha del cobro, día barra mes barra año" iso={fecha} hoyIso={hoy} onCambiar={setFecha} />}
          </Campo>
          {x.fecha_esperada > hoy ? <Nota testID="renta-cobro-anticipo" texto={`Este cobro vence el ${diaMesAnioIso(x.fecha_esperada)}: lo registras por adelantado con la fecha de hoy.`} /> : null}
          <FilaInfo testID="renta-cobro-mes" etiqueta="Renta de" valor={textoMes(x.clave_mes)} />
          {parcial ? (
            <>
              <FilaInfo testID="renta-cobro-prevista" etiqueta="Renta prevista" valor={eur(x.importe_esperado)} />
              <FilaInfo testID="renta-cobro-ya" etiqueta="Ya cobrado" valor={eur(x.cubierto)} />
            </>
          ) : null}
          {imp.ok && x.queda !== null ? (
            <>
              <FilaInfo testID="renta-cobro-ahora" etiqueta="Cobras ahora" valor={eur(imp.valor)} />
              {Number(restar(x.queda, imp.valor)) > 0 ? <FilaInfo testID="renta-cobro-queda" etiqueta="Queda por cobrar" valor={eur(restar(x.queda, imp.valor))} /> : null}
            </>
          ) : null}
          {obligacionesAEnviar.map((o) => <FilaInfo key={o.actor_id} testID={`renta-cobro-debes-${o.actor_id}`} etiqueta={`Le debes a ${o.nombre}`} valor={eur(o.importe)} />)}
          {obligacionesAEnviar.length > 0 ? <Nota texto="Entra entera en una cuenta solo tuya: la parte de tu copropietario queda como deuda tuya con él." /> : null}
          {bloqueado ? (
            <BotonPrimario testID="renta-cobro-comprobar" titulo="Comprobar el cobro" cargando={ocupado} onPress={() => void comprobar()} />
          ) : (
            <BotonPrimario testID="renta-cobro-registrar" titulo="Registrar cobro" cargando={ocupado} deshabilitado={falta !== null || sinSalida}
              ayuda={sinSalida ? fase.t.falta ?? undefined : falta ?? undefined} onPress={() => void registrar()} />
          )}
          {!bloqueado && (falta !== null || (fase.f === 'RECHAZO' && fase.t.falta)) ? <FaltaTexto testID="renta-cobro-falta" texto={falta ?? (fase.f === 'RECHAZO' ? fase.t.falta ?? '' : '')} /> : null}
        </>
      ) : null}
    </Pantalla>
  );
}

// ================================================================ A10 / A10b / A10c · terminar (W6)
function TerminarScreen(p: { rentas: ClienteRentas; contratoId: string; nombre: string; nuevoId: () => string; ahora: () => Date; onAtras: () => void; onHecho: () => void; onCobros: () => void }) {
  const { c } = useTema();
  const hoy = isoLocal(p.ahora());
  const { renta, cargar } = useRenta(p.rentas, p.contratoId);
  const [dia, setDia] = useState(ultimoDiaPropuesto(hoy));
  const [version, setVersion] = useState(0);
  const [motivo, setMotivo] = useState(MOTIVO_TERMINAR_PROPUESTO);
  const [confirmar, setConfirmar] = useState(false);
  const [ocupado, setOcupado] = useState(false);
  const [aviso, setAviso] = useState<string | null>(null);
  const [rechazo, setRechazo] = useState<TextoRechazo | null>(null);
  const [resultado, setResultado] = useState<string[] | null>(null);
  const int = useIntenciones(p.nuevoId);
  const valida = esFechaIso(dia);
  const futura = valida && dia > hoy;
  const falta = !valida ? 'Falta: el último día' : futura ? TEXTO_FALTA_FIN_PASADO : motivo.trim() === '' ? TEXTO_FALTA_MOTIVO : null;
  const est = valida ? estimarFin(renta, dia) : null;
  const opcion = valida && dia.endsWith('-15') ? 'DIA_15' : 'FIN_DE_MES';

  const terminar = async () => {
    if (falta !== null || ocupado) return;
    const clave = `w6|${dia}|${motivo.trim()}`;
    setOcupado(true);
    setAviso(null);
    const r = await p.rentas.terminar({ intencion_id: int.de(clave), contrato_id: p.contratoId, fecha_fin_real: dia, motivo: motivo.trim(), confirmada: true });
    setOcupado(false);
    setConfirmar(false);
    if (r.tipo === 'OK') {
      const rel = await cargar();
      return setResultado(lineasResultado(resultadoTerminacion(r.datos, rel)));
    }
    if (r.tipo === 'INDETERMINADO') return setAviso('No se ha podido confirmar. Vuelve a tocar «Terminar contrato»: no se duplicará.');
    int.descartar(clave);
    setRechazo(textoRechazo('TERMINACION', r.codigo, r.mensaje, r.detalle));
  };

  if (resultado) {
    return (
      <Pantalla testID="renta-a10-resultado" titulo="Contrato terminado" atras={p.nombre} onAtras={p.onHecho}>
        <RotuloGrupo texto="Resultado" />
        {resultado.map((l, i) => <Text key={i} testID={`renta-a10-resultado-${i}`} style={[tipo.body, { color: c.textPrimary }]}>{l}</Text>)}
        <BotonPrimario testID="renta-a10-hecho" titulo="Hecho" onPress={p.onHecho} />
      </Pantalla>
    );
  }
  return (
    <Pantalla testID="renta-a10" titulo="Terminar contrato" atras={p.nombre} onAtras={p.onAtras}
      capa={confirmar ? (
        <HojaRenta testID="renta-a10c" titulo={`¿Terminar el contrato de ${p.nombre}?`} onCerrar={() => setConfirmar(false)}>
          <FilaInfo testID="renta-a10c-dia" etiqueta="Último día" valor={diaMesAnioIso(dia)} />
          {est && est.podrianDejar.length > 0 ? <FilaInfo testID="renta-a10c-estimacion" etiqueta={TEXTO_ESTIMACION} valor={textoPodrianDejar(est.podrianDejar.length)} /> : null}
          <FilaInfo testID="renta-a10c-motivo" etiqueta="Motivo" valor={motivo.trim()} />
          <BotonPrimario testID="renta-a10c-si" titulo={`Sí, terminar el ${diaMesAnioIso(dia)}`} cargando={ocupado} onPress={() => void terminar()} />
        </HojaRenta>
      ) : null}>
      {rechazo ? <CajaRechazo testID="renta-a10-rechazo" t={rechazo} /> : null}
      {aviso ? <Caja testID="renta-a10-aviso" aviso={{ tipo: 'AVISO', texto: aviso }} /> : null}
      <Campo etiqueta="Último día del contrato">
        <Segmentado testIDBase="renta-a10-dia" etiquetaGrupo="Último día" valor={opcion} opciones={[{ valor: 'FIN_DE_MES', etiqueta: 'Fin de mes' }, { valor: 'DIA_15', etiqueta: 'Día 15' }]}
          onCambiar={(o) => { if (valida) { setDia(ajustarDia(dia, o)); setVersion((n) => n + 1); setRechazo(null); } }} />
        <CampoFechaIso key={`d${version}`} testID="renta-a10-fecha" etiqueta="Último día, día barra mes barra año" iso={dia} hoyIso={hoy} onCambiar={(f) => { setDia(f); setRechazo(null); }} />
      </Campo>
      {futura ? <Nota testID="renta-a10b-nota" texto={TEXTO_FIN_FUTURO} /> : null}
      {est ? (
        <View testID="renta-a10-estimacion" style={{ gap: espacio.xs }}>
          <RotuloGrupo texto={TEXTO_ESTIMACION} />
          <Text testID="renta-a10-podrian" style={[tipo.body, { color: c.textPrimary }]}>{textoPodrianDejar(est.podrianDejar.length)}</Text>
          {est.conCobros.length > 0 ? (
            <>
              <Text testID="renta-a10-con-cobros" style={[tipo.footnote, { color: c.textSecondary }]}>{TEXTO_CON_COBROS}</Text>
              {est.conCobros.map((y) => <Text key={y.id} style={[tipo.footnote, { color: c.textSecondary }]}>{`· ${tituloPrevision(y)}`}</Text>)}
            </>
          ) : null}
          <Text style={[tipo.footnote, { color: c.textSecondary }]}>Cobros ya cobrados: no cambian. El resultado real lo da el servidor al terminar.</Text>
        </View>
      ) : null}
      <Campo etiqueta="Motivo · propuesto, puedes cambiarlo">
        <CampoTexto testID="renta-a10-motivo" etiqueta="Motivo" valor={motivo} onCambiar={setMotivo} />
      </Campo>
      <Nota texto={TEXTO_TERMINAR_NOTA} />
      {rechazo && (rechazo.accion === 'VER_COBROS_RENTA' || rechazo.accion === 'OTRO_ULTIMO_DIA') ? <BotonTexto testID="renta-a10-ver-cobros" titulo="Ver los cobros de la renta ›" onPress={p.onCobros} /> : null}
      <BotonPrimario testID="renta-a10-terminar" titulo="Terminar contrato" deshabilitado={falta !== null} ayuda={falta ?? undefined} onPress={() => setConfirmar(true)} />
      {falta !== null ? <FaltaTexto testID="renta-a10-falta" texto={falta} /> : null}
    </Pantalla>
  );
}

// ================================================================ A12 · prorrogar (W5)
function ProrrogarScreen(p: { rentas: ClienteRentas; contrato: { contrato_id: string; nombre: string; fin: string | null }; nuevoId: () => string; onAtras: () => void; onHecho: () => void; onVerCobro: (previsionId: string) => void }) {
  const { c } = useTema();
  const { renta } = useRenta(p.rentas, p.contrato.contrato_id);
  const [motivo, setMotivo] = useState(MOTIVO_PRORROGA_PROPUESTO);
  const [ocupado, setOcupado] = useState(false);
  const [aviso, setAviso] = useState<string | null>(null);
  const [rechazo, setRechazo] = useState<TextoRechazo | null>(null);
  const [resultado, setResultado] = useState<string[] | null>(null);
  const int = useIntenciones(p.nuevoId);
  const nuevoFin = p.contrato.fin ? finProrrogaUnAnio(p.contrato.fin) : null;
  const falta = nuevoFin === null ? 'Falta: el fin actual del contrato' : motivo.trim() === '' ? TEXTO_FALTA_MOTIVO : null;
  const est = nuevoFin ? estimarFin(renta, nuevoFin) : null;
  const ultimoMes = p.contrato.fin ? renta?.previsiones.filter((y) => y.clave_mes === p.contrato.fin!.slice(0, 7)).pop() ?? null : null;

  const prorrogar = async () => {
    if (falta !== null || !nuevoFin || ocupado) return;
    const clave = `w5|${nuevoFin}|${motivo.trim()}`;
    setOcupado(true);
    setAviso(null);
    const r = await p.rentas.prorrogar({ intencion_id: int.de(clave), contrato_id: p.contrato.contrato_id, nueva_fecha_fin: nuevoFin, motivo: motivo.trim() });
    setOcupado(false);
    if (r.tipo === 'OK') return setResultado(lineasResultado(resultadoProrroga(r.datos)));
    if (r.tipo === 'INDETERMINADO') return setAviso('No se ha podido confirmar. Vuelve a tocar «Prorrogar un año»: no se duplicará.');
    int.descartar(clave);
    setRechazo(textoRechazo('PRORROGA', r.codigo, r.mensaje, r.detalle));
  };
  if (resultado) {
    return (
      <Pantalla testID="renta-a12-resultado" titulo="Contrato prorrogado" atras={p.contrato.nombre} onAtras={p.onHecho}>
        <FilaInfo testID="renta-a12-resultado-fin" etiqueta="Nuevo fin" valor={nuevoFin ? diaMesAnioIso(nuevoFin) : ''} />
        <RotuloGrupo texto="Resultado" />
        {resultado.map((l, i) => <Text key={i} testID={`renta-a12-resultado-${i}`} style={[tipo.body, { color: c.textPrimary }]}>{l}</Text>)}
        <BotonPrimario testID="renta-a12-hecho" titulo="Hecho" onPress={p.onHecho} />
      </Pantalla>
    );
  }
  return (
    <Pantalla testID="renta-a12" titulo="Prorrogar" atras={`Contrato ${p.contrato.nombre}`} onAtras={p.onAtras}>
      {rechazo ? <CajaRechazo testID="renta-a12-rechazo" t={rechazo} /> : null}
      {aviso ? <Caja testID="renta-a12-aviso" aviso={{ tipo: 'AVISO', texto: aviso }} /> : null}
      <FilaInfo testID="renta-a12-actual" etiqueta="Fin actual" valor={p.contrato.fin ? diaMesAnioIso(p.contrato.fin) : 'Sin fin previsto'} />
      <FilaInfo testID="renta-a12-nuevo" etiqueta="Nuevo fin" valor={nuevoFin ? diaMesAnioIso(nuevoFin) : '—'} />
      {est && (est.podrianDejar.length > 0 || est.conCobros.length > 0) ? (
        <View testID="renta-a12-estimacion" style={{ gap: espacio.xs }}>
          <RotuloGrupo texto={TEXTO_ESTIMACION} />
          <Text style={[tipo.body, { color: c.textPrimary }]}>{textoPodrianDejar(est.podrianDejar.length)}</Text>
          {est.conCobros.length > 0 ? <Text style={[tipo.footnote, { color: c.textSecondary }]}>{TEXTO_CON_COBROS}</Text> : null}
        </View>
      ) : null}
      <Campo etiqueta="Motivo">
        <CampoTexto testID="renta-a12-motivo" etiqueta="Motivo" valor={motivo} onCambiar={setMotivo} />
      </Campo>
      <Text style={[tipo.caption, { color: c.textSecondary }]}>Propuesto · tócalo para cambiarlo</Text>
      <Nota texto={`Se crearán los cobros previstos hasta el nuevo fin. ${TEXTO_PRORROGA_FIN_DE_MES}`} />
      {rechazo?.accion === 'VER_COBROS_MES' && ultimoMes ? <BotonTexto testID="renta-a12-ver-mes" titulo={`Ver los cobros de ${textoMes(ultimoMes.clave_mes)} ›`} onPress={() => p.onVerCobro(ultimoMes.id)} /> : null}
      <BotonPrimario testID="renta-a12-prorrogar" titulo="Prorrogar un año" cargando={ocupado} deshabilitado={falta !== null} ayuda={falta ?? undefined} onPress={() => void prorrogar()} />
      {falta !== null ? <FaltaTexto testID="renta-a12-falta" texto={falta} /> : null}
    </Pantalla>
  );
}

// ================================================================ A1 / A1b · alta de la renta (W1)
function AltaRentaScreen(p: { cliente: ClienteApi; rentas: ClienteRentas; contrato: { contrato_id: string; nombre: string; fecha_inicio: string | null; revision: string | null }; nuevoId: () => string; ahora: () => Date; onAtras: () => void; onHecho: () => void }) {
  const { c } = useTema();
  const hoy = isoLocal(p.ahora());
  const [importe, setImporte] = useState('');
  const [marcada, setMarcada] = useState<boolean | null>(null);
  const [candidatas, setCandidatas] = useState<{ id: string; nombre: string; row_version: number }[]>([]);
  const [hoja, setHoja] = useState(false);
  const [eleccion, setEleccion] = useState<{ id: string; nombre: string; row_version: number } | 'CREAR' | null>(null);
  const [ocupado, setOcupado] = useState(false);
  const [aviso, setAviso] = useState<string | null>(null);
  const [rechazo, setRechazo] = useState<TextoRechazo | null>(null);
  const int = useIntenciones(p.nuevoId);
  const idNueva = useRef<string | null>(null);
  useEffect(() => {
    void p.cliente.arbolCategorias().then((r) => {
      if (r.tipo !== 'OK') return setMarcada(null);
      const cats = r.datos.categorias;
      setMarcada(cats.some((x) => x.codigo === 'ALQUILER'));
      setCandidatas(cats.filter((x) => x.parent_id === null && x.enabled && x.ambito !== 'GASTO').map((x) => ({ id: x.id, nombre: x.nombre, row_version: x.row_version })));
    }).catch(() => setMarcada(null));
  }, [p.cliente]);
  const imp = parsearImporte(importe);
  const desde = p.contrato.fecha_inicio && p.contrato.fecha_inicio > hoy ? p.contrato.fecha_inicio : `${hoy.slice(0, 7)}-01`;
  const sugerida = candidatas.find((x) => x.nombre.trim().toLowerCase() === 'alquileres') ?? null;

  const guardar = async (conMarca: boolean) => {
    if (!imp.ok || ocupado) return;
    let marca: ReturnType<typeof componerMarcaAlquiler> | null = null;
    if (conMarca && eleccion === 'CREAR') marca = componerMarcaAlquiler({ crear: true, id: (idNueva.current ??= p.nuevoId()), nombre: 'Alquileres' });
    else if (conMarca && eleccion && eleccion !== 'CREAR') marca = componerMarcaAlquiler({ crear: false, id: eleccion.id, row_version: eleccion.row_version });
    const contenido = { importe: imp.valor, marca_alquiler: marca };
    const clave = JSON.stringify(contenido);
    setOcupado(true);
    setAviso(null);
    const r = await p.rentas.altaRenta(p.contrato.contrato_id, { intencion_id: int.de(clave), ...contenido });
    setOcupado(false);
    setHoja(false);
    if (r.tipo === 'OK') return p.onHecho();
    if (r.tipo === 'INDETERMINADO') return setAviso('No se ha podido confirmar. Vuelve a tocar «Guardar renta»: no se duplicará.');
    int.descartar(clave);
    if (r.codigo === 'MARCA_ALQUILER_REQUERIDA') {
      setMarcada(false);
      return setHoja(true);
    }
    setRechazo(textoRechazo('ALTA', r.codigo, r.mensaje, r.detalle));
  };
  return (
    <Pantalla testID="renta-a1" titulo={`Renta · ${p.contrato.nombre}`} atras={p.contrato.nombre} onAtras={p.onAtras}
      capa={hoja ? (
        <HojaRenta testID="renta-a1b" titulo="¿Dónde van las rentas?" onCerrar={() => setHoja(false)}>
          <Text style={[tipo.body, { color: c.textPrimary }]}>
            {sugerida ? `Es tu primer contrato con renta. Los cobros de renta irán a una categoría fija de ingresos. Tienes «${sugerida.nombre}»: ¿la usamos?`
              : 'Es tu primer contrato con renta. Los cobros de renta irán a una categoría fija de ingresos.'}
          </Text>
          {sugerida ? <OpcionFila testID="renta-a1b-usar" titulo={`Usar «${sugerida.nombre}»`} seleccionada={eleccion !== 'CREAR' && eleccion?.id === sugerida.id} onPress={() => setEleccion(sugerida)} />
            : <OpcionFila testID="renta-a1b-crear" titulo="Crear «Alquileres»" detalle="Ingresos › Alquileres" seleccionada={eleccion === 'CREAR'} onPress={() => setEleccion('CREAR')} />}
          {candidatas.filter((x) => x.id !== sugerida?.id).map((x) => (
            <OpcionFila key={x.id} testID={`renta-a1b-cat-${x.id}`} titulo={x.nombre} detalle="Otra categoría de ingresos" seleccionada={eleccion !== 'CREAR' && eleccion?.id === x.id} onPress={() => setEleccion(x)} />
          ))}
          <BotonPrimario testID="renta-a1b-seguir" titulo="Seguir" cargando={ocupado} deshabilitado={eleccion === null} ayuda={eleccion === null ? 'Falta: elegir la categoría' : undefined} onPress={() => void guardar(true)} />
        </HojaRenta>
      ) : null}>
      {rechazo ? <CajaRechazo testID="renta-a1-rechazo" t={rechazo} /> : null}
      {aviso ? <Caja testID="renta-a1-aviso" aviso={{ tipo: 'AVISO', texto: aviso }} /> : null}
      <Campo etiqueta="Renta mensual">
        <CampoTexto testID="renta-a1-importe" etiqueta="Renta mensual" importe valor={importe} onCambiar={(t) => { setImporte(t); setRechazo(null); }} marcador="0,00 €" />
      </Campo>
      <RotuloGrupo texto="Se registrará así" />
      <FilaInfo testID="renta-a1-se-cobra" etiqueta="Se cobra" valor="El día 1 de cada mes" />
      <FilaInfo testID="renta-a1-desde" etiqueta="Desde" valor={diaMesAnioIso(desde)} />
      <FilaInfo testID="renta-a1-revision" etiqueta="Revisión de la renta" valor={p.contrato.revision ?? 'La eliges en el contrato, paso «Revisión»'} />
      <FilaInfo testID="renta-a1-tope" etiqueta="Tope de renta" valor="Sin tope" />
      <Nota texto={TEXTO_ALTA_NOTA} />
      <BotonPrimario testID="renta-a1-guardar" titulo="Guardar renta" cargando={ocupado} deshabilitado={!imp.ok} ayuda={!imp.ok ? 'Falta: el importe' : undefined}
        onPress={() => (marcada === false ? setHoja(true) : void guardar(false))} />
    </Pantalla>
  );
}

// ================================================================ C3 · tarea de fin de contrato
function TareaFinScreen(p: { tarea: Extract<TareaAlquiler, { tipo: 'FIN_CONTRATO' }>; onAtras: () => void; onProrrogar: () => void; onTerminar: () => void }) {
  return (
    <Pantalla testID="renta-c3" titulo="Fin de contrato" atras="Pendientes" onAtras={p.onAtras}>
      <FilaInfo testID="renta-c3-contrato" etiqueta="Contrato" valor={p.tarea.contrato_nombre} />
      <FilaInfo testID="renta-c3-vivienda" etiqueta="Vivienda" valor={p.tarea.propiedad_nombre} />
      <FilaInfo testID="renta-c3-termina" etiqueta="Termina" valor={diaMesAnioIso(p.tarea.fecha_fin_prevista)} />
      <Nota texto="Si el inquilino sigue, prorroga. Si se va, termina el contrato el día que se vaya o después: hasta entonces la tarea sigue aquí y los cobros siguen previstos." />
      <BotonPrimario testID="renta-c3-prorrogar" titulo="Prorrogar un año" onPress={p.onProrrogar} />
      <BotonTexto testID="renta-c3-terminar" titulo="Terminar contrato" critico onPress={p.onTerminar} />
    </Pantalla>
  );
}

/** C2 · «Más» de la tarea de fin: «Prorrogar un año» y «Terminar contrato» (hoja con ✕). */
export function HojaMasTareaFin(p: { tarea: Extract<TareaAlquiler, { tipo: 'FIN_CONTRATO' }>; onCerrar: () => void; onProrrogar: () => void; onTerminar: () => void }) {
  return (
    <HojaRenta testID="renta-c2" titulo={`Otras acciones · ${p.tarea.contrato_nombre}`} onCerrar={p.onCerrar}>
      <Nota texto={`El contrato termina el ${diaMesAnioIso(p.tarea.fecha_fin_prevista)}. Puedes:`} />
      <FilaLista testID="renta-c2-prorrogar" titulo="Prorrogar un año" detalle={`Pasa a terminar el ${diaMesAnioIso(finProrrogaUnAnio(p.tarea.fecha_fin_prevista))} y se crean los cobros hasta entonces.`} onPress={p.onProrrogar} />
      <FilaLista testID="renta-c2-terminar" titulo="Terminar contrato" detalle="Cuando el inquilino ya se haya ido: eliges el último día, hoy o antes, y se quitan los cobros posteriores." onPress={p.onTerminar} />
    </HojaRenta>
  );
}

// ================================================================ flujo
export type DestinoRenta =
  | { t: 'A2' }
  | { t: 'B7'; previsionId: string }
  | { t: 'COBRO'; previsionId: string; decision: DecisionGesto | null }
  | { t: 'PERDON'; previsionId: string; modo: 'PERDONAR' | 'NO_COBRADA' }
  | { t: 'A10' }
  | { t: 'A12' }
  | { t: 'A1' }
  | { t: 'C3'; tarea: Extract<TareaAlquiler, { tipo: 'FIN_CONTRATO' }> };

/** Rentas de un contrato sin librería de navegación. `onSalir(cambios)` vuelve al origen (ficha, Pendientes o Inicio). */
export function RentasFlujo(p: {
  cliente: ClienteApi;
  rentas: ClienteRentas;
  contratos: ClienteContratos;
  contratoId: string;
  inicial: DestinoRenta;
  nuevoId: () => string;
  ahora: () => Date;
  etiquetaOrigen: string;
  onSalir: (cambios: boolean) => void;
  onPendienteCon?: (t: { terceroId: string; nombre: string }) => void;
}) {
  const [pila, setPila] = useState<DestinoRenta[]>([p.inicial]);
  const [cambios, setCambios] = useState(false);
  const [refresco, setRefresco] = useState(0);
  const [ct, setCt] = useState<(ContratoDetalle & AmpliacionContratoL2) | null>(null);
  useEffect(() => {
    void p.contratos.contrato(p.contratoId).then((r) => (r.tipo === 'OK' ? setCt(r.datos.contrato as ContratoDetalle & AmpliacionContratoL2) : undefined)).catch(() => undefined);
  }, [p.contratoId, refresco]); // eslint-disable-line react-hooks/exhaustive-deps
  const actual = pila[pila.length - 1];
  const ir = (d: DestinoRenta) => setPila([...pila, d]);
  const atras = () => (pila.length > 1 ? setPila(pila.slice(0, -1)) : p.onSalir(cambios));
  const hecho = () => {
    setCambios(true);
    setRefresco((n) => n + 1);
    if (pila.length > 1) setPila(pila.slice(0, -1));
    else p.onSalir(true);
  };
  const nombre = ct?.nombre ?? 'Contrato';
  const etiquetaAnterior = pila.length > 1 ? 'Atrás' : p.etiquetaOrigen;
  if (actual.t === 'A2') return <CobrosPrevistosScreen rentas={p.rentas} contratoId={p.contratoId} nombre={nombre} hoy={isoLocal(p.ahora())} onAtras={atras} onAbrir={(id) => ir({ t: 'B7', previsionId: id })} key={refresco} />;
  if (actual.t === 'B7') return <DetalleRentaScreen rentas={p.rentas} contratoId={p.contratoId} previsionId={actual.previsionId} atras={etiquetaAnterior} refresco={refresco} onAtras={atras} onIr={ir} />;
  if (actual.t === 'COBRO') {
    return <CobroRentaScreen cliente={p.cliente} rentas={p.rentas} contratos={p.contratos} contratoId={p.contratoId} previsionId={actual.previsionId} decision={actual.decision}
      nuevoId={p.nuevoId} ahora={p.ahora} atras={etiquetaAnterior} onAtras={atras} onHecho={hecho} onVerContrato={() => p.onSalir(true)} onPendienteCon={p.onPendienteCon} />;
  }
  if (actual.t === 'PERDON') return <PerdonScreen rentas={p.rentas} contratoId={p.contratoId} previsionId={actual.previsionId} modo={actual.modo} nuevoId={p.nuevoId} onAtras={atras} onHecho={hecho} />;
  if (actual.t === 'A10') return <TerminarScreen rentas={p.rentas} contratoId={p.contratoId} nombre={nombre} nuevoId={p.nuevoId} ahora={p.ahora} onAtras={atras} onHecho={hecho} onCobros={() => ir({ t: 'A2' })} />;
  if (actual.t === 'A12') {
    return <ProrrogarScreen rentas={p.rentas} contrato={{ contrato_id: p.contratoId, nombre, fin: ct ? ct.fin_actual ?? ct.fecha_fin_prevista : null }} nuevoId={p.nuevoId} onAtras={atras} onHecho={hecho}
      onVerCobro={(id) => ir({ t: 'B7', previsionId: id })} key={ct ? 'ct' : 'sin'} />;
  }
  if (actual.t === 'A1') {
    return <AltaRentaScreen cliente={p.cliente} rentas={p.rentas} nuevoId={p.nuevoId} ahora={p.ahora} onAtras={atras} onHecho={hecho}
      contrato={{ contrato_id: p.contratoId, nombre, fecha_inicio: ct?.fecha_inicio ?? null, revision: null }} />;
  }
  return <TareaFinScreen tarea={actual.tarea} onAtras={atras} onProrrogar={() => ir({ t: 'A12' })} onTerminar={() => ir({ t: 'A10' })} />;
}

/** B1 para pantallas: la decisión sin la lectura (para pruebas y para abrir B3b desde un fallo). */
export const decisionSinLectura = (): DecisionGesto => decidirGesto({ tipo: 'FALLO' });

const s = StyleSheet.create({
  hoja: { position: 'absolute', left: 0, right: 0, bottom: 0, borderTopLeftRadius: radio.xl, borderTopRightRadius: radio.xl, padding: espacio.l, gap: espacio.m },
  hojaCab: { flexDirection: 'row', alignItems: 'center', gap: espacio.s },
  aspa: { minWidth: TACTIL_MIN, minHeight: TACTIL_MIN, alignItems: 'center', justifyContent: 'center' },
  selector: { borderWidth: 1, borderRadius: radio.s, paddingHorizontal: espacio.m, minHeight: TACTIL_MIN + 8, justifyContent: 'center' },
});

export type { PrevisionRenta };
