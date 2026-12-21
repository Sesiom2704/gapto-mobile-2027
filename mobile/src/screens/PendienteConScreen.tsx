// ============================================================
// GAPTO MOBILE 2027
// Fichero: PendienteConScreen.tsx
// Ruta: mobile/src/screens/PendienteConScreen.tsx
// Descripción: «Pendiente con <persona>» y cómo se salda (F05-06 M3; lámina REP v0.2 C1–C4, D2, E2, E8). C1: lo que te debe y lo que le debes por separado, cada cosa con su origen; el neto es un dato secundario que «no salda nada» (D-REP-07, OP-20); sin «Compensar» (P-REP-02, opción A). C4: con algún saldo desconocido el neto es «Sin determinar», nunca 0,00 € (D-REP-09). C2: sobre una posición, «Registrar cobro» (derecho) o «Registrar pago» (obligación) y, aparte, «Perdonar», que no mueve dinero (D-REP-08, F04-D052). C3/E8: importe (parcial permitido, sin superar lo pendiente), cuenta Gapto obligatoria (Efectivo incluido; las que pueden recibir o pagar dinero) y fecha; dice que no es un ingreso ni un gasto nuevo, y que pagar tu deuda por un tercero no está disponible. Mismo ciclo de envío que el registro: identidad sellada antes de enviar, doble toque ignorado, INDETERMINADO reintenta la MISMA identidad, rechazo definitivo libera la edición. Al terminar se recarga la lista.
// Versión: 0.1.0 (F05-06 M3 §B1)
// Versión: 0.2.0 (F05-06 M5 SWIPE2; lámina SWIPE-01 v0.2 S6; SWIPE-RULE): cada posición va en tarjeta con los dos lados. Derecha «Cobrado» / «Pagado» del saldo ENTERO: acción rápida (aviso «Cobrado de <persona> · <importe> · Deshacer» y, a los 5 s, la misma ruta de cobro o pago que el formulario, con fecha de hoy) solo con saldo conocido y UNA sola cuenta posible hoy (leída con la lista); si no, abre el formulario con el saldo escrito. Izquierda «Más»: abre las acciones de la posición. «Perdonar» nunca va en un swipe.
// Versión: 0.3.0 (swipe (F05-06 M5 SWIPE3; lámina SWIPE-01 v0.3): lados `principal` / `alternativa` del componente común (principal a la izquierda); la raíz y el scroll cierran la fila abierta a medias (`propsZonaSwipe`, `propsScrollSwipe`).)
// Versión: 0.4.0 (F05-D051 paso 8; lámina B D-F0507L-03): el texto de cada posición sale de `textoPosicion`. Tras cobrar, pagar o perdonar, una CERRADA dice «0,00 € · Saldado. Ya no queda nada pendiente.» y, si su importe inicial no se conoció, debajo «Importe inicial desconocido» (etiqueta accesible con el mismo texto); nunca «Sin determinar». La lista solo trae ACTIVAS: la pendiente con saldo desconocido sigue en «Sin determinar».
// Versión: 0.5.0 (F05-D052 paso 3 · lámina B, F05 §66.2): «Saldo inicial desconocido» solo con `apertura_indeterminada` (vía `textoPosicion`); una ACTIVA con saldo desconocido ya no lo dice (se derivaba de `saldo === null`, herencia de M3): muestra su origen y «Sin determinar».
// Versión: 0.6.0 (F05-D052 paso 2 · C-03 C4, F05 §66.2/§66.A.8; D-F0507L-06): `entidadId` abre directamente el derecho elegido (si la contraparte tiene varios, el cobro se aplica solo a ese). En el derecho de un gasto reembolsable («Pendiente de cobro · …») el origen es «<quién> · Pendiente de cobro · <categoría> · te debe X» y la explicación «No es un ingreso: solo salda lo que te deben. Tu Resultado no cambia.». «Registrar cobro» sigue deshabilitado hasta elegir cuenta. Tras cualquier cobro, el título es «Saldado · no cuenta como ingreso» solo si extingue el saldo conocido; si no, «Cobro registrado · quedan X €» (nunca «Saldado» con saldo indeterminado).
// Versión: 0.7.0 (F05-D056 paso 2, COLA-AR v1.0, F05 §70.A; STOP-PA-A6-R): el swipe «Cobrado» / «Pagado» con una sola cuenta elegible (F1) es una acción de la cola de la app (`useAccionFinanciera`): la intención sobrevive a salir de la pantalla y a cerrar la app, el aviso dice «Cobrando…» / «Pagando…» hasta el 2xx del servidor y solo entonces «Cobro registrado» o, si el servidor deja el saldo conocido a cero, «Saldado · no cuenta como ingreso». Nunca ✓ antes de la confirmación.
// Versión: 0.8.0 (F06 T1 UX-1 · M-07, DM-06: la fecha usa el componente único `CampoFecha` (chips, campo dd/mm/aaaa con máscara y calendario en JS); se conservan el estado, las reglas de cada campo, los testID y los textos de validación; regla ≤ hoy) y M-09: el botón atrás es «‹ Atrás» y ya no repite el nombre del título (conserva `pendiente-atras`).
// Versión: 0.9.0 (F06 T3 · cadena de noche 21->22-11, T-D MANT N3 cliente; D-C7-07): los campos de importe ponen los puntos de miles al teclear (`formatearImporteAlTeclear`).
// Versión: 0.10.0 (F06 T6 · 8b, W1′ de ADENDA_06; D-8b-02, «Me parece bien tu recomendación»): «Cancelar» en el cobro, el pago o el perdón de «Pendiente con…» pregunta con el panel de gasto e ingreso («¿Descartar este cobro/pago/perdón?», «Seguir aquí» / «Salir») solo si se ha cambiado algo; si no, sale sin preguntar.
// Versión: 0.10.1 (ADENDA_13 C; AJ-SET-APA-04): `tipo`/`importe`/`escalarTexto` se leen con useEscala() (escala del proveedor, no global); migración mecánica, sin cambio de tamaños.
// Versión: 0.11.0 (F06-19 · 1217i A2): botón «Saldar varias deudas» OCULTO tras `SALDAR_EXPUESTO = false` (F-01); con el flag de prueba encendido solo se pinta si el GET de Saldar responde OK con elegibles (F-05: un 404 no pinta nada ni error). Con el flag apagado no hay llamadas a /saldar.
// Versión: 0.12.0 (F06 T5 · E5 op 8 mínima, parte B, B7; CONTENCION v0.1.3 §4 y PE-V023-05): bloque «Fianzas (no se compensan)» (`FianzasNoCompensables`) con `no_compensables`, sin swipe ni acción; con fianzas y sin compensables no se dice «No tienes nada pendiente» y «Te debe» / «Le debes» son 0,00 €. Subtotales y neto, solo de lo compensable (los del servidor).
// Versión: 0.13.0 (F06 1217t B4 [F06-27]; rebase de cand/1217i-b4 sobre main 202f333 + C1B): une las historias de main y de la rama B4 (op 8 fianza); sin otro cambio que la union.
// Versión: 0.14.0 (F06 1221 BOTON-A · decisiones 17bn y 17bo): los selectores de opciones de formulario usan el botón de opción A (`OpcionesBotonA`/`OpcionBotonA`); etiquetas «parcial» solo con color donde aplica.
// ============================================================

import React, { useEffect, useRef, useState } from 'react';
import { KeyboardAvoidingView, Platform, Pressable, ScrollView, Text, TextInput, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import type { ClienteApi, CuentaElegible } from '../api/cliente';
import type { ClienteSaldar } from '../api/saldar';
import { botonSaldarVisible } from '../domain/saldar';
import { FilaDeslizable, accesibilidadLados, propsScrollSwipe, propsZonaSwipe, type LadoSwipe } from '../components/AccionRapida';
import { useAccionFinanciera } from '../components/ColaAccionRapida';
import { textosCobroPago } from '../domain/textosCola';
import { BotonPrimario, BotonTexto, EstadoDato } from '../components/Basicos';
import { OpcionBotonA } from '../components/OpcionesBotonA';
import { FianzasNoCompensables } from '../components/FianzasNoCompensables';
import { usarCambiosSinGuardar } from '../components/CambiosSinGuardar';
import { CampoFecha } from '../components/CampoFecha';
import { Aviso, CabeceraTarea, Campo, Inicial, s } from '../components/Reparto';
import { ayer, ddmmaaaaAIso, diaMesIso, fechaCortaIso, isoADdmmaaaa, isoLocal } from '../domain/fechas';
import { formatearEur, formatearImporteAlTeclear, parsearImporte } from '../domain/importe';
import { esFechaIso } from '../domain/intencion';
import {
  activasDe,
  faltaCobroPago,
  motivoRechazoPosicion,
  origenPosicion,
  PendienteConPersona,
  PosicionPendiente,
  ResultadoPosicion,
  TEXTO_ACCIONES,
  TEXTO_ACCIONES_OBLIGACION,
  TEXTO_NO_ES_GASTO,
  TEXTO_NO_ES_INGRESO,
  TEXTO_PAT08,
  TEXTO_PERDONAR,
  TEXTO_SIN_TERCERO_PAGA,
  textoDe,
  etiquetaPosicion,
  textoNeto,
  textoPosicion,
  textoSaldo,
  fianzasDe,
} from '../domain/reparto';
import { esDerechoReembolso, TEXTO_COBRO_NO_INGRESO, textoTrasCobro } from '../domain/reembolso';
import { useEscala, useTema } from '../theme/tema';
import { espacio } from '../theme/tokens';

type Carga = { fase: 'CARGANDO' } | { fase: 'ERROR' } | { fase: 'OK'; p: PendienteConPersona };
type Accion = 'COBRO' | 'PAGO' | 'PERDON';
type Envio =
  | { fase: 'EDITANDO' }
  | { fase: 'ENVIANDO'; id: string }
  | { fase: 'INDETERMINADO'; id: string; mensaje: string }
  | { fase: 'RECHAZADO'; mensaje: string }
  | { fase: 'CONFIRMADO'; resultado: ResultadoPosicion };

export function PendienteConScreen(p: {
  cliente: ClienteApi;
  nuevoId: () => string;
  ahora: () => Date;
  terceroId: string;
  nombre: string;
  /** F05-D052 C-03 (§66.A.8): derecho elegido en el detalle del gasto; se abre directamente. */
  entidadId?: string | null;
  /** Vuelve atrás; `cambios`: se registró algo. */
  onCerrar: (cambios: boolean) => void;
  onVerHecho?: (hechoId: string) => void;
  /** F06-19: cliente de Saldar y apertura de la pantalla; sin flag encendido no se usan. */
  saldar?: ClienteSaldar;
  onSaldar?: () => void;
  saldarExpuesto?: boolean;
}) {
  const { tipo, importe } = useEscala();
  const { c } = useTema();
  const inset = useSafeAreaInsets();
  const hoy = p.ahora();
  const hoyIso = isoLocal(hoy);
  const ayerIso = isoLocal(ayer(hoy));
  const [carga, setCarga] = useState<Carga>({ fase: 'CARGANDO' });
  const [sel, setSel] = useState<PosicionPendiente | null>(null);
  const [accion, setAccion] = useState<Accion | null>(null);
  const [importeTexto, setImporte] = useState('');
  const [cuentaId, setCuenta] = useState<string | null>(null);
  const [fecha, setFecha] = useState(hoyIso);
  const [otraFecha, setOtraFecha] = useState<string | null>(null);
  const [cuentas, setCuentas] = useState<{ fase: 'CARGANDO' } | { fase: 'ERROR' } | { fase: 'OK'; lista: CuentaElegible[] }>({ fase: 'CARGANDO' });
  const [envio, setEnvio] = useState<Envio>({ fase: 'EDITANDO' });
  const [cambios, setCambios] = useState(false);
  const enVuelo = useRef(false);
  const sellada = useRef<string | null>(null);

  /** C-03: el derecho elegido se abre una sola vez, al cargar (después manda el usuario). */
  const entidadPendiente = useRef<string | null>(p.entidadId ?? null);
  const cargar = async () => {
    setCarga({ fase: 'CARGANDO' });
    const r = await p.cliente.pendienteCon(p.terceroId);
    setCarga(r.tipo === 'OK' ? { fase: 'OK', p: r.datos } : { fase: 'ERROR' });
    if (r.tipo === 'OK' && entidadPendiente.current) {
      const x = r.datos.posiciones.find((y) => y.entidad_id === entidadPendiente.current && y.estado === 'ACTIVA');
      entidadPendiente.current = null;
      if (x) setSel(x);
    }
  };
  useEffect(() => {
    void cargar();
  }, [p.terceroId]);
  // F-01/F-04/F-05: con el flag apagado no se llama a /saldar; encendido, el boton solo existe si la lectura responde OK con elegibles.
  const [hayElegibles, setHayElegibles] = useState(false);
  useEffect(() => {
    setHayElegibles(false);
    if (!botonSaldarVisible(p.saldarExpuesto) || !p.saldar || !p.onSaldar) return;
    let ok = true;
    void p.saldar.leer(p.terceroId).then((r) => ok && setHayElegibles(r.tipo === 'OK' && r.datos.posiciones.length > 0), () => undefined);
    return () => {
      ok = false;
    };
  }, [p.terceroId, p.saldarExpuesto, p.saldar]);
  const cargarCuentas = async (a: Accion, f: string) => {
    setCuentas({ fase: 'CARGANDO' });
    // El cobro entra dinero (RECIBIR_INGRESO); el pago sale (PAGAR_GASTO). Ninguno es un ingreso ni un gasto nuevo.
    const r = await p.cliente.cuentasElegibles(a === 'COBRO' ? 'INGRESO' : 'GASTO', f);
    setCuentas(r.tipo === 'OK' ? { fase: 'OK', lista: r.datos.cuentas } : { fase: 'ERROR' });
    if (r.tipo === 'OK') setCuenta((x) => (x && r.datos.cuentas.some((y) => y.cuenta_id === x) ? x : null));
  };
  useEffect(() => {
    if (accion && accion !== 'PERDON' && esFechaIso(fecha) && fecha <= hoyIso) void cargarCuentas(accion, fecha);
  }, [accion, fecha]);

  const bloqueado = envio.fase === 'ENVIANDO' || envio.fase === 'INDETERMINADO';
  const editar = (f: () => void) => {
    if (bloqueado) return;
    sellada.current = null;
    if (envio.fase === 'RECHAZADO') setEnvio({ fase: 'EDITANDO' });
    f();
  };
  const abrirAccion = (a: Accion, x: PosicionPendiente) => {
    setAccion(a);
    setImporte(x.saldo ? textoDe(x.saldo) : '');
    setCuenta(null);
    setFecha(hoyIso);
    setOtraFecha(null);
    sellada.current = null;
    setEnvio({ fase: 'EDITANDO' });
  };
  const cerrarAccion = () => {
    setAccion(null);
    setSel(null);
    setEnvio({ fase: 'EDITANDO' });
  };
  // D-8b-02 (W1′ de ADENDA_06): «Cancelar» del cobro, el pago o el perdón pregunta con el panel de gasto e ingreso SOLO si
  // el usuario ha cambiado algo respecto a lo que la pantalla propone al abrirse (importe, cuenta o fecha).
  const salidaAccion = usarCambiosSinGuardar(accion !== null && envio.fase !== 'CONFIRMADO', { importeTexto, cuentaId, fecha, otraFecha }, undefined,
    accion === 'PERDON' ? 'este perdón' : accion === 'PAGO' ? 'este pago' : 'este cobro');

  const enviar = async () => {
    if (enVuelo.current || !sel || !accion) return;
    const imp = parsearImporte(importeTexto);
    if (!imp.ok) return;
    if (!sellada.current) sellada.current = p.nuevoId();
    const id = sellada.current;
    enVuelo.current = true;
    setEnvio({ fase: 'ENVIANDO', id });
    try {
      const r =
        accion === 'PERDON'
          ? await p.cliente.perdonarPosicion(sel.entidad_id, { intencion_id: id, importe: imp.valor, fecha })
          : await (accion === 'COBRO' ? p.cliente.cobrarPosicion : p.cliente.pagarPosicion)(sel.entidad_id, { intencion_id: id, importe: imp.valor, cuenta_id: cuentaId!, fecha });
      if (r.tipo === 'OK') {
        setCambios(true);
        setEnvio({ fase: 'CONFIRMADO', resultado: r.datos });
        void cargar();
      } else if (r.tipo === 'RECHAZADO') {
        sellada.current = null;
        setEnvio({ fase: 'RECHAZADO', mensaje: motivoRechazoPosicion(r.codigo) });
        if (r.codigo === 'CUENTA_SIN_CAPACIDAD') {
          setCuenta(null);
          void cargarCuentas(accion, fecha);
        }
        if (r.codigo.startsWith('EXCEDE') || r.codigo === 'POSICION_CERRADA') void cargar();
      } else setEnvio({ fase: 'INDETERMINADO', id, mensaje: r.mensaje });
    } finally {
      enVuelo.current = false;
    }
  };

  const nombre = carga.fase === 'OK' ? carga.p.nombre : p.nombre;
  const origen = (x: PosicionPendiente) =>
    [origenPosicion(x), x.origen_fecha ? diaMesIso(x.origen_fecha) : null].filter(Boolean).join(' · ');

  // ---------------------------------------------------------------- swipe (SWIPE-RULE)
  // Cuentas posibles hoy para cobrar (recibir dinero) y pagar, leídas con la lista: ni el gesto ni «Deshacer» tocan el servidor.
  const [cuentasHoy, setCuentasHoy] = useState<{ cobro: CuentaElegible[] | null; pago: CuentaElegible[] | null } | null>(null);
  const claveActivas = carga.fase === 'OK' ? carga.p.posiciones.filter((x) => x.estado === 'ACTIVA').map((x) => `${x.entidad_id}:${x.tipo}`).join('|') : '';
  useEffect(() => {
    let vigente = true;
    setCuentasHoy(null);
    if (!claveActivas) return;
    const leer = (o: 'INGRESO' | 'GASTO') => p.cliente.cuentasElegibles(o, hoyIso).then((r) => (r.tipo === 'OK' ? r.datos.cuentas : null), () => null);
    void Promise.all([
      claveActivas.includes('DERECHO_COBRO') ? leer('INGRESO') : Promise.resolve(null),
      claveActivas.includes('OBLIGACION_PAGO') ? leer('GASTO') : Promise.resolve(null),
    ]).then(([cobro, pago]) => vigente && setCuentasHoy({ cobro, pago }));
    return () => {
      vigente = false;
    };
  }, [claveActivas, hoyIso]);
  const rapida = useAccionFinanciera({ cliente: p.cliente, nuevoId: p.nuevoId, onHecha: async () => { setCambios(true); await cargar(); } });
  const saldar = (x: PosicionPendiente) => {
    const derecho = x.tipo === 'DERECHO_COBRO';
    const lista = derecho ? cuentasHoy?.cobro : cuentasHoy?.pago;
    if (x.saldo === null || !lista || lista.length !== 1) {
      setSel(x);
      return abrirAccion(derecho ? 'COBRO' : 'PAGO', x);
    }
    const saldo = x.saldo;
    const cuenta = lista[0].cuenta_id;
    // COLA-AR (§70.A): la petición se compone al soltar; el motivo de un rechazo lo traduce la cola (motivoRechazoPosicion).
    rapida.lanzar({
      clave: x.entidad_id,
      ruta: derecho ? 'COBRO_POSICION' : 'PAGO_POSICION',
      recursoId: x.entidad_id,
      textos: textosCobroPago(derecho, nombre, saldo),
      componer: (id) => ({ intencion_id: id, importe: saldo, cuenta_id: cuenta, fecha: hoyIso }),
    });
  };
  const ladosPosicion = (x: PosicionPendiente): { principal: LadoSwipe; alternativa: LadoSwipe } => ({
    principal: { etiqueta: x.tipo === 'DERECHO_COBRO' ? 'Cobrado' : 'Pagado', icono: 'checkmark', tono: 'confirmar', onEjecutar: () => saldar(x) },
    alternativa: { etiqueta: 'Más', icono: 'ellipsis-horizontal', tono: 'neutro', onEjecutar: () => setSel(x) },
  });

  // ---------------------------------------------------------------- C3/E8 cobro, pago y perdón
  if (sel && accion) {
    const esCobro = accion === 'COBRO';
    const titulo = accion === 'PERDON' ? 'Perdonar' : esCobro ? 'Registrar cobro' : 'Registrar pago';
    const faltan = faltaCobroPago({ importeTexto, cuentaId, fecha, conCuenta: accion !== 'PERDON' }, sel.saldo, hoyIso);
    if (envio.fase === 'CONFIRMADO') {
      const r = envio.resultado;
      return (
        <View testID="posicion-exito" style={[s.pantalla, { backgroundColor: c.background, paddingTop: inset.top + espacio.xl, paddingBottom: inset.bottom + espacio.l }]}>
          <View style={[s.exito, { backgroundColor: c.surfacePrimary }]} accessibilityLiveRegion="polite">
            <Text style={{ fontSize: 40 }} accessibilityElementsHidden>✓</Text>
            <Text testID="posicion-exito-titulo" accessibilityRole="header" style={[tipo.titleMedium, { color: c.textPrimary, textAlign: 'center' }]}>
              {accion === 'PERDON' ? 'Perdonado' : esCobro ? textoTrasCobro(r) : 'Pago registrado'}
            </Text>
            <Text style={[importe.primary, { color: c.textPrimary }]}>{formatearEur(r.importe)}</Text>
            {(() => {
              // Lámina B (D-F0507L-03): una CERRADA es «0,00 € · Saldado», nunca «Sin determinar».
              const tp = textoPosicion(r);
              const linea = r.estado === 'CERRADA' ? `${tp.saldo}. Ya no queda nada pendiente.` : `Sigue pendiente: ${tp.saldo}`;
              return (
                <View testID="posicion-exito-estado" accessible accessibilityLabel={etiquetaPosicion(linea, tp.inicial)} style={{ alignItems: 'center' }}>
                  <Text testID="posicion-exito-saldo" style={[tipo.body, { color: c.textSecondary }]}>{linea}</Text>
                  {tp.inicial ? <Text testID="posicion-exito-inicial" style={[tipo.footnote, { color: c.textSecondary }]}>{tp.inicial}</Text> : null}
                </View>
              );
            })()}
          </View>
          <BotonPrimario testID="posicion-exito-volver" titulo={`Volver a Pendiente con ${nombre}`} onPress={cerrarAccion} />
        </View>
      );
    }
    return (
      <KeyboardAvoidingView style={{ flex: 1, backgroundColor: c.background }} behavior={Platform.OS === 'ios' ? 'padding' : undefined}>
        {salidaAccion.hojaDescartar}
        <CabeceraTarea titulo={titulo} izquierda={<BotonTexto testID="accion-cancelar" titulo="Cancelar" onPress={() => (bloqueado ? undefined : salidaAccion.salir(cerrarAccion))} />} />
        <ScrollView testID={`accion-${accion.toLowerCase()}`} keyboardShouldPersistTaps="handled" contentContainerStyle={[s.form, { paddingBottom: inset.bottom + espacio.xxl }]}>
          <Text testID="accion-origen" style={[tipo.subheadline, { color: c.textSecondary }]}>
            {esDerechoReembolso(sel)
              ? `${nombre} · ${sel.nombre} · te debe ${textoSaldo(sel.saldo)}`
              : `${sel.tipo === 'DERECHO_COBRO' ? `${nombre} te debe` : `Le debes a ${nombre}`} ${textoSaldo(sel.saldo)} · ${origen(sel)}`}
          </Text>
          <Campo etiqueta={accion === 'PERDON' ? 'Importe que perdonas' : esCobro ? 'Importe cobrado' : 'Importe pagado'}>
            <View style={[s.fila, { backgroundColor: c.surfacePrimary, borderColor: c.borderStandard, borderWidth: 1 }]}>
              <Text style={[importe.primary, { color: c.textSecondary }]}>€</Text>
              <TextInput testID="accion-importe" accessibilityLabel={`${titulo}, importe en euros`} value={importeTexto} editable={!bloqueado}
                onChangeText={(t) => editar(() => setImporte(formatearImporteAlTeclear(t, importeTexto)))} keyboardType="decimal-pad" inputMode="decimal" placeholder="0,00"
                placeholderTextColor={c.textSecondary} style={[importe.primary, { flex: 1, minWidth: 0, color: c.textPrimary }]} />
            </View>
          </Campo>
          {accion !== 'PERDON' ? (
            <Campo etiqueta={esCobro ? '¿Dónde entró el dinero?' : '¿Desde qué cuenta?'}>
              {cuentas.fase === 'CARGANDO' ? <EstadoDato estado="CARGANDO" /> : null}
              {cuentas.fase === 'ERROR' ? <EstadoDato estado="ERROR_CARGA" detalle="No se han podido cargar las cuentas." /> : null}
              {cuentas.fase === 'OK' && cuentas.lista.length === 0 ? (
                <Text style={[tipo.subheadline, { color: c.textSecondary }]}>No tienes cuentas que lo admitan en esa fecha.</Text>
              ) : null}
              {cuentas.fase === 'OK' ? (
                <View style={s.chips}>
                  {cuentas.lista.map((x) => (
                    <OpcionBotonA key={x.cuenta_id} testID={`accion-cuenta-${x.cuenta_id}`} etiqueta={x.nombre} seleccionado={cuentaId === x.cuenta_id}
                      onPress={() => editar(() => setCuenta(x.cuenta_id))} />
                  ))}
                </View>
              ) : null}
            </Campo>
          ) : null}
          <Campo etiqueta="Fecha">
            <CampoFecha
              testID="accion-campo-fecha"
              etiqueta="Fecha, día barra mes barra año"
              hoyIso={hoyIso}
              max={hoyIso}
              editable={!bloqueado}
              texto={otraFecha}
              onTexto={(t) => editar(() => { setOtraFecha(t); setFecha(ddmmaaaaAIso(t) ?? t); })}
              opciones={[
                { testID: 'accion-fecha-hoy', etiqueta: 'Hoy', seleccionado: otraFecha === null && fecha === hoyIso, onPress: () => editar(() => { setOtraFecha(null); setFecha(hoyIso); }) },
                { testID: 'accion-fecha-ayer', etiqueta: 'Ayer', seleccionado: otraFecha === null && fecha === ayerIso, onPress: () => editar(() => { setOtraFecha(null); setFecha(ayerIso); }) },
                { testID: 'accion-fecha-otra', etiqueta: 'Otra fecha', seleccionado: otraFecha !== null, onPress: () => editar(() => setOtraFecha(isoADdmmaaaa(fecha))) },
              ]}
            />
            <Text style={[tipo.footnote, { color: c.textSecondary }]}>
              {esFechaIso(fecha) ? (fecha > hoyIso ? 'La fecha no puede ser futura.' : fechaCortaIso(fecha)) : 'Escribe la fecha como dd/mm/aaaa.'}
            </Text>
          </Campo>
          <Text testID="accion-explicacion" style={[tipo.footnote, { color: c.textSecondary }]}>
            {accion === 'PERDON' ? TEXTO_PERDONAR : esCobro ? (esDerechoReembolso(sel) ? TEXTO_COBRO_NO_INGRESO : TEXTO_NO_ES_INGRESO(nombre)) : TEXTO_NO_ES_GASTO(nombre)}
          </Text>
          {accion === 'PAGO' ? <Text testID="accion-sin-tercero" style={[tipo.footnote, { color: c.textSecondary }]}>{TEXTO_SIN_TERCERO_PAGA}</Text> : null}
          {envio.fase === 'RECHAZADO' ? <Aviso testID="accion-error" critico texto={`No se ha registrado. ${envio.mensaje}`} /> : null}
          {envio.fase === 'INDETERMINADO' ? <Aviso testID="accion-indeterminado" texto={envio.mensaje} /> : null}
          {faltan.length > 0 ? (
            <Text testID="accion-faltan" style={[tipo.footnote, { color: c.textSecondary }]}>{`Para continuar falta: ${faltan.join(', ')}.`}</Text>
          ) : null}
          <BotonPrimario testID="accion-enviar" titulo={envio.fase === 'ENVIANDO' ? 'Guardando…' : envio.fase === 'INDETERMINADO' ? 'Reintentar' : titulo}
            cargando={envio.fase === 'ENVIANDO'} deshabilitado={faltan.length > 0} onPress={() => void enviar()} />
        </ScrollView>
      </KeyboardAvoidingView>
    );
  }

  // ---------------------------------------------------------------- C2 acciones sobre una posición
  if (sel) {
    const derecho = sel.tipo === 'DERECHO_COBRO';
    return (
      <View style={{ flex: 1, backgroundColor: c.background }}>
        <CabeceraTarea titulo={nombre} izquierda={<BotonTexto testID="posicion-atras" titulo="‹ Atrás" onPress={() => setSel(null)} />} />
        <ScrollView testID="posicion-acciones" contentContainerStyle={[s.form, { paddingBottom: inset.bottom + espacio.xxl }]}>
          <View style={[s.tarjeta, { backgroundColor: c.surfacePrimary }]}>
            <Text style={[tipo.bodyEmphasis, { color: c.textPrimary }]}>{derecho ? `${nombre} te debe ${textoSaldo(sel.saldo)}` : `Le debes a ${nombre} ${textoSaldo(sel.saldo)}`}</Text>
            <Text style={[tipo.footnote, { color: c.textSecondary }]}>{esDerechoReembolso(sel) ? `${sel.nombre} · ${origen(sel)}` : origen(sel)}</Text>
            {sel.origen_hecho_id && p.onVerHecho ? <BotonTexto testID="posicion-ver-origen" titulo="Ver el gasto" onPress={() => p.onVerHecho!(sel.origen_hecho_id!)} /> : null}
          </View>
          <BotonPrimario testID={derecho ? 'posicion-cobrar' : 'posicion-pagar'} titulo={derecho ? 'Registrar cobro' : 'Registrar pago'}
            onPress={() => abrirAccion(derecho ? 'COBRO' : 'PAGO', sel)} />
          <BotonTexto testID="posicion-perdonar" titulo="Perdonar" onPress={() => abrirAccion('PERDON', sel)} />
          <Text testID="posicion-explicacion" style={[tipo.footnote, { color: c.textSecondary }]}>{derecho ? TEXTO_ACCIONES : TEXTO_ACCIONES_OBLIGACION}</Text>
        </ScrollView>
      </View>
    );
  }

  // ---------------------------------------------------------------- C1/C4 lista
  const lista = (titulo: string, todas: PosicionPendiente[], testID: string) => {
    const xs = todas.filter((x) => !rapida.oculta(x.entidad_id));
    return xs.length === 0 ? null : (
      <View testID={testID} style={{ gap: espacio.s }}>
        <Text style={[tipo.footnote, { color: c.textSecondary, fontWeight: '600' }]}>{titulo}</Text>
        {xs.map((x) => {
          const l = ladosPosicion(x);
          const a11y = accesibilidadLados(l.principal, l.alternativa);
          return (
            <FilaDeslizable key={x.entidad_id} id={`posicion-${x.entidad_id}`} principal={l.principal} alternativa={l.alternativa}>
            <Pressable testID={`posicion-${x.entidad_id}`} accessibilityRole="button" onPress={() => setSel(x)} style={[s.kv, { minHeight: 44, padding: espacio.m }]}
              accessibilityActions={a11y.accessibilityActions} onAccessibilityAction={(e) => void a11y.ejecutar(e.nativeEvent.actionName)}>
              <View style={{ flex: 1 }}>
                <Text style={[tipo.body, { color: c.textPrimary }]}>{origenPosicion(x)}</Text>
                <Text style={[tipo.footnote, { color: c.textSecondary }]}>
                  {textoPosicion(x).inicial
                    ? textoPosicion(x).inicial
                    : [x.origen_concepto && x.origen_tercero ? x.origen_tercero : null, x.origen_fecha ? diaMesIso(x.origen_fecha) : null].filter(Boolean).join(' · ')}
                </Text>
              </View>
              <Text testID={`posicion-saldo-${x.entidad_id}`} style={[tipo.bodyEmphasis, { color: c.textPrimary }]}>{textoPosicion(x).saldo}</Text>
              <Text style={[tipo.body, { color: c.textSecondary }]}>›</Text>
            </Pressable>
            </FilaDeslizable>
          );
        })}
      </View>
    );
  };
  // Sin posiciones el servidor no informa importes: es 0,00 €, no «Sin determinar» (que solo vale con un saldo desconocido).
  const sinNada = carga.fase === 'OK' && (carga.p.neto_estado === 'SIN_POSICIONES' || carga.p.posiciones.every((x) => x.estado !== 'ACTIVA'));
  const fianzas = carga.fase === 'OK' ? fianzasDe(carga.p) : [];
  return (
    <View style={{ flex: 1, backgroundColor: c.background }} {...propsZonaSwipe}>
      <CabeceraTarea titulo={`Pendiente con ${nombre}`} izquierda={<BotonTexto testID="pendiente-atras" titulo="‹ Atrás" onPress={() => p.onCerrar(cambios)} />} />
      <ScrollView testID="pendiente-con" {...propsScrollSwipe} contentContainerStyle={[s.form, { paddingBottom: inset.bottom + espacio.xxl }]}>
        {carga.fase === 'CARGANDO' ? <EstadoDato estado="CARGANDO" /> : null}
        {carga.fase === 'ERROR' ? (
          <View style={{ gap: espacio.s }}>
            <EstadoDato estado="ERROR_CARGA" detalle="No se ha podido cargar lo pendiente." />
            <BotonTexto testID="pendiente-reintentar" titulo="Reintentar" onPress={() => void cargar()} />
          </View>
        ) : null}
        {carga.fase === 'OK' ? (
          <>
            <View style={[s.tarjeta, { backgroundColor: c.surfacePrimary }]}>
              <View style={s.kv}>
                <Inicial nombre={nombre} />
                <Text style={[tipo.body, { color: c.textSecondary, flex: 1 }]}>Te debe</Text>
                <Text testID="pendiente-te-debe" style={[tipo.bodyEmphasis, { color: c.textPrimary }]}>{sinNada ? formatearEur('0.00') : textoSaldo(carga.p.te_debe)}</Text>
              </View>
              <View style={s.kv}>
                <View style={{ width: 32 }} />
                <Text style={[tipo.body, { color: c.textSecondary, flex: 1 }]}>Le debes</Text>
                <Text testID="pendiente-le-debes" style={[tipo.bodyEmphasis, { color: c.textPrimary }]}>{sinNada ? formatearEur('0.00') : textoSaldo(carga.p.le_debes)}</Text>
              </View>
            </View>
            {sinNada && fianzas.length > 0 ? null : sinNada ? (
              <Text testID="pendiente-nada" style={[tipo.body, { color: c.textSecondary }]}>{`No tienes nada pendiente con ${nombre}.`}</Text>
            ) : (
              <>
                {lista('Te debe', activasDe(carga.p, 'DERECHO_COBRO'), 'pendiente-lista-te-debe')}
                {lista('Le debes', activasDe(carga.p, 'OBLIGACION_PAGO'), 'pendiente-lista-le-debes')}
                {botonSaldarVisible(p.saldarExpuesto) && hayElegibles ? <BotonTexto testID="pendiente-saldar" titulo="Saldar varias deudas" onPress={() => p.onSaldar?.()} /> : null}
                <Text testID="pendiente-neto" style={[tipo.footnote, { color: c.textSecondary }]}>{textoNeto(carga.p)}</Text>
              </>
            )}
            <FianzasNoCompensables filas={fianzas} testID="pendiente-fianzas" />
            <Text style={[tipo.caption, { color: c.textSecondary }]}>{TEXTO_PAT08}</Text>
          </>
        ) : null}
      </ScrollView>
      {rapida.avisos}
    </View>
  );
}
