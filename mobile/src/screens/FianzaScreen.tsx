// ============================================================
// GAPTO MOBILE 2027
// Fichero: FianzaScreen.tsx
// Ruta: mobile/src/screens/FianzaScreen.tsx
// Descripción: Ficha de la fianza de un contrato (F06 T5 · E5 op 8 mínima; CONTRATO_E5_OP8_MIN v0.2.3 §6.3, §7 y §3.6; decisiones M-8, M-12, M-13 y M-14). Lee GET /v1/contratos/{id}/fianza y pinta el estado del par: A1 registrar la fianza (importe vacío y sin propuesta; acreedor sin preselección, con su nombre real, bajo «¿A quién tendrás que devolverla?»; «No es un ingreso: es dinero que tendrás que devolver.»; nota de que aún no se registra la devolución; aviso de pruebas si `avisoPrueba`); A2 la fianza (importe y lo que tendrás que devolver, sin distribución ni «Devolver»; motivo si la titularidad no está acreditada; INCONSISTENTE sin cifras); «Más opciones» → depósito (importe vacío con máximo = la fianza; solo organismos, «¿Ante qué organismo la depositas?»); «Te debe [organismo] X» mientras haya saldo; A6 «Recuperar el depósito» solo con el depósito ACTIVO y su saldo conocido. Las escrituras salen SIEMPRE por la partición de fianzas de COLA-AR (`cola`, CONFIG_FIANZA; clave `<ruta>:<contrato_id>`): resultado desconocido con solo «Reintentar» (misma intención), BLOQUEADA con su motivo y «Reintentar», «Descartar» solo para lo nunca enviado, almacén ilegible sin ninguna operación nueva. Los formularios se conservan ante un error; las acciones de la ficha son orientativas (el servidor revalida).
// Versión: 0.1.0 (F06 T5 E5 op 8 mínima, parte B, B7)
// Versión: 0.2.0 (F06 1217i B4 · FIA-BUSC, H-V04-01; patron del buscador de banco de fc809be, D-C7-08): campo `fianza-tercero-filtro` en el selector de acreedor u organismo, filtro local por nombre (`filtrar`, normalizacion C06) sobre los candidatos ya cargados por naturaleza (M-13); el elegido siempre sigue visible; «Ningun resultado» si el filtro no encuentra nada. Sin endpoint ni servidor nuevos.
// ============================================================

import React, { useCallback, useEffect, useState } from 'react';
import { ScrollView, StyleSheet, Text, TextInput, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import type { ClienteApi, CuentaElegible, Tercero } from '../api/cliente';
import type { ClienteFianza, FichaFianza } from '../api/fianza';
import { BotonPrimario, BotonTexto, CabeceraNavegacion, EstadoDato } from '../components/Basicos';
import { useIntenciones } from '../components/ColaAccionRapida';
import { Campo, CampoTexto } from '../components/Formulario';
import { CampoFechaIso, FilaInfo, OpcionFila } from '../components/OpcionesContrato';
import {
  accionesIntencion, claveFila, textoIntencion, textoMotivoAccion, textoPendienteDevolver, textosCola, textoTeDebeOrganismo,
  TEXTO_AVISO_PRUEBA, TEXTO_ILEGIBLE, TEXTO_INCONSISTENTE, TEXTO_MAS_OPCIONES, TEXTO_NO_ES_INGRESO, TEXTO_PREGUNTA_ACREEDOR,
  TEXTO_PREGUNTA_ORGANISMO, TEXTO_RECUPERAR, TEXTO_REGISTRAR_DEPOSITO, TEXTO_SIN_DEVOLUCION, type RutaFianza,
} from '../domain/fianza';
import { diaMesAnioIso, isoLocal } from '../domain/fechas';
import { filtrar } from '../domain/maestros';
import { formatearEur, parsearImporte } from '../domain/importe';
import { esFechaIso } from '../domain/intencion';
import type { ColaAccionRapida, IntencionCola } from '../state/colaAccionRapida';
import { useEscala, useTema } from '../theme/tema';
import { espacio, radio, TACTIL_MIN } from '../theme/tokens';

type Carga = { fase: 'CARGANDO' } | { fase: 'ERROR' } | { fase: 'OK'; f: FichaFianza };
type Formulario = null | RutaFianza;

const RUTAS: RutaFianza[] = ['FIANZA_R', 'FIANZA_D', 'FIANZA_V'];

export function FianzaScreen(p: {
  cliente: Pick<ClienteApi, 'cuentasElegibles' | 'listarTerceros'>;
  fianza: ClienteFianza;
  /** Partición de fianzas de COLA-AR (CONFIG_FIANZA). */
  cola: ColaAccionRapida;
  contratoId: string;
  contratoNombre: string;
  nuevoId: () => string;
  ahora: () => Date;
  /** ENV-DEV: aviso previo de prueba persistente (§7 A1). */
  avisoPrueba?: boolean;
  onAtras: () => void;
}) {
  const { tipo } = useEscala();
  const { c } = useTema();
  const inset = useSafeAreaInsets();
  const hoyIso = isoLocal(p.ahora());
  const [carga, setCarga] = useState<Carga>({ fase: 'CARGANDO' });
  const [form, setForm] = useState<Formulario>(null);
  const [masOpciones, setMasOpciones] = useState(false);
  const [importe, setImporte] = useState('');
  const [fecha, setFecha] = useState(hoyIso);
  const [cuenta, setCuenta] = useState<string | null>(null);
  const [tercero, setTercero] = useState<string | null>(null);
  const [filtroTercero, setFiltroTercero] = useState('');
  const [cuentas, setCuentas] = useState<CuentaElegible[]>([]);
  const [terceros, setTerceros] = useState<Tercero[]>([]);
  const [falta, setFalta] = useState<string | null>(null);
  useIntenciones(p.cola);

  const cargar = useCallback(async () => {
    const r = await p.fianza.ficha(p.contratoId);
    setCarga(r.tipo === 'OK' ? { fase: 'OK', f: r.datos } : { fase: 'ERROR' });
  }, [p.contratoId]);
  useEffect(() => { void cargar(); }, [cargar]);
  useEffect(() => p.cola.alConfirmarse((i) => {
    if (i.recursoId !== p.contratoId) return;
    setForm(null);
    setImporte('');
    void cargar();
  }), [p.cola, p.contratoId, cargar]);

  // Cuentas elegibles (claves de capacidad SOLO como permiso, M-3) y terceros por su naturaleza real (M-13).
  useEffect(() => {
    if (!form) return;
    const operacion = form === 'FIANZA_D' ? 'GASTO' : 'INGRESO';
    void p.cliente.cuentasElegibles(operacion, esFechaIso(fecha) ? fecha : hoyIso).then((r) => setCuentas(r.tipo === 'OK' ? r.datos.cuentas : []));
  }, [form, fecha]);
  useEffect(() => {
    if (form !== 'FIANZA_R' && form !== 'FIANZA_D') return;
    void p.cliente.listarTerceros().then((r) => setTerceros(r.tipo === 'OK' ? r.datos.terceros : []));
  }, [form]);

  const intencion = (ruta: RutaFianza): IntencionCola | undefined => p.cola.get(claveFila(ruta, p.contratoId));
  const viva = (ruta: RutaFianza) => {
    const i = intencion(ruta);
    return !!i && !['CONFIRMADA', 'RECHAZADA', 'CANCELADA'].includes(i.estado);
  };
  const ilegible = p.cola.ilegible();

  const abrir = (ruta: RutaFianza) => {
    setForm(ruta);
    setImporte('');
    setFecha(hoyIso);
    setCuenta(null);
    setTercero(null);
    setFiltroTercero('');
    setFalta(null);
  };

  const enviar = (f: FichaFianza) => {
    if (!form || ilegible) return;
    const imp = parsearImporte(importe);
    const maximo = form === 'FIANZA_D' ? f.fianza?.importe ?? null : form === 'FIANZA_V' ? f.deposito?.saldo ?? null : null;
    const motivo = !imp.ok ? 'Indica el importe.'
      : maximo !== null && Number(imp.valor) > Number(maximo) ? `El importe no puede ser mayor que ${formatearEur(maximo)}.`
        : !esFechaIso(fecha) ? 'Indica la fecha.'
          : !cuenta ? 'Elige la cuenta.'
            : (form !== 'FIANZA_V' && !tercero) ? (form === 'FIANZA_R' ? TEXTO_PREGUNTA_ACREEDOR : TEXTO_PREGUNTA_ORGANISMO) : null;
    setFalta(motivo);
    if (motivo || !imp.ok) return;
    const intencionId = p.nuevoId();
    const base = { intencion_id: intencionId, importe: imp.valor, fecha, cuenta_id: cuenta! };
    const payload = form === 'FIANZA_R'
      ? { ...base, acreedor_tercero_id: tercero!, contrato_row_version: f.contrato_row_version }
      : form === 'FIANZA_D'
        ? { ...base, organismo_tercero_id: tercero!, contrato_row_version: f.contrato_row_version }
        : { ...base, deposito_row_version: f.deposito?.row_version ?? 0 };
    const ok = p.cola.lanzar({ clave: claveFila(form, p.contratoId), ruta: form, recursoId: p.contratoId, payload,
      textos: textosCola(form, imp.valor) });
    if (!ok) setFalta('Hay una operación pendiente en este contrato. Mientras tanto no se puede registrar otra.');
  };

  // ---------------------------------------------------------------- intenciones vivas
  const avisos = RUTAS.map((ruta) => {
    const i = intencion(ruta);
    const texto = i ? textoIntencion(i) : null;
    if (!i || !texto) return null;
    const a = accionesIntencion(i);
    const k = i.clave;
    return (
      <View key={k} testID={`fianza-intencion-${ruta}`} accessibilityLiveRegion="polite"
        style={[s.aviso, { backgroundColor: c.surfacePrimary, borderColor: i.estado === 'BLOQUEADA' ? c.warningText : c.borderDefault }]}>
        <Text testID={`fianza-intencion-${ruta}-texto`} style={[tipo.body, { color: c.textPrimary }]}>{texto}</Text>
        <View style={s.acciones}>
          {a.deshacer ? <BotonTexto testID={`fianza-intencion-${ruta}-deshacer`} titulo="Deshacer" onPress={() => p.cola.deshacer(k)} /> : null}
          {a.enviar ? <BotonTexto testID={`fianza-intencion-${ruta}-enviar`} titulo="Enviar" onPress={() => p.cola.enviarTrasAusencia(k)} /> : null}
          {a.reintentar ? <BotonTexto testID={`fianza-intencion-${ruta}-reintentar`} titulo="Reintentar" onPress={() => p.cola.reintentar(k)} /> : null}
          {a.descartar ? <BotonTexto testID={`fianza-intencion-${ruta}-descartar`} titulo="Descartar" critico onPress={() => p.cola.descartar(k)} /> : null}
          {a.cerrar ? <BotonTexto testID={`fianza-intencion-${ruta}-cerrar`} titulo="Cerrar" onPress={() => p.cola.cerrar(k)} /> : null}
        </View>
      </View>
    );
  });

  // ---------------------------------------------------------------- formulario (A1, depósito, A6)
  const formulario = (f: FichaFianza) => {
    if (!form) return null;
    const esR = form === 'FIANZA_R';
    const esD = form === 'FIANZA_D';
    const maximo = esD ? f.fianza?.importe : form === 'FIANZA_V' ? f.deposito?.saldo : null;
    const candidatos = terceros.filter((t) => t.enabled && (esD ? t.naturaleza === 'ORGANISMO' : t.naturaleza === 'PERSONA' || t.naturaleza === 'EMPRESA'));
    const visibles = filtrar(candidatos, filtroTercero);
    const elegido = candidatos.find((t) => t.id === tercero);
    const lista = elegido && !visibles.includes(elegido) ? [elegido, ...visibles] : visibles;
    return (
      <View testID={`fianza-form-${form}`} style={{ gap: espacio.m }}>
        <Text style={[tipo.headline, { color: c.textPrimary }]}>{esR ? 'Registrar la fianza' : esD ? TEXTO_REGISTRAR_DEPOSITO : TEXTO_RECUPERAR}</Text>
        {esR && p.avisoPrueba ? <Text testID="fianza-aviso-prueba" style={[tipo.footnote, { color: c.warningText }]}>{TEXTO_AVISO_PRUEBA}</Text> : null}
        {esR ? <Text testID="fianza-no-es-ingreso" style={[tipo.body, { color: c.textSecondary }]}>{TEXTO_NO_ES_INGRESO}</Text> : null}
        <Campo etiqueta={maximo ? `Importe (máximo ${formatearEur(maximo)})` : 'Importe'}>
          <CampoTexto testID="fianza-importe" etiqueta="Importe" valor={importe} onCambiar={setImporte} importe marcador="0,00" />
        </Campo>
        <CampoFechaIso testID="fianza-fecha" etiqueta="Fecha" iso={fecha} hoyIso={hoyIso} onCambiar={setFecha} />
        {form !== 'FIANZA_V' ? (
          <View testID="fianza-terceros" style={{ gap: espacio.xs }}>
            <Text style={[tipo.body, { color: c.textPrimary }]}>{esR ? TEXTO_PREGUNTA_ACREEDOR : TEXTO_PREGUNTA_ORGANISMO}</Text>
            {candidatos.length === 0 ? (
              <Text testID="fianza-terceros-vacio" style={[tipo.footnote, { color: c.textSecondary }]}>
                {esD ? 'No tienes ningún organismo. Créalo en Ajustes › Terceros.' : 'No tienes ninguna persona ni empresa.'}
              </Text>
            ) : (
              <>
                <TextInput testID="fianza-tercero-filtro" accessibilityLabel={esD ? 'Buscar organismo' : 'Buscar persona o empresa'}
                  placeholder={esD ? 'Buscar organismo' : 'Buscar persona o empresa'} placeholderTextColor={c.textSecondary}
                  value={filtroTercero} onChangeText={setFiltroTercero} autoCorrect={false}
                  style={[tipo.body, s.input, { color: c.textPrimary, backgroundColor: c.surfacePrimary, borderColor: c.borderStandard }]} />
                {lista.length === 0 ? (
                  <Text testID="fianza-terceros-sin-resultado" style={[tipo.footnote, { color: c.textSecondary }]}>Ningún resultado.</Text>
                ) : lista.map((t) => (
                  <OpcionFila key={t.id} testID={`fianza-tercero-${t.id}`} titulo={t.nombre} seleccionada={tercero === t.id} onPress={() => setTercero(t.id)} />
                ))}
              </>
            )}
          </View>
        ) : null}
        <View testID="fianza-cuentas" style={{ gap: espacio.xs }}>
          <Text style={[tipo.body, { color: c.textPrimary }]}>{form === 'FIANZA_D' ? 'Pagado con' : 'Recibido en'}</Text>
          {cuentas.map((x) => (
            <OpcionFila key={x.cuenta_id} testID={`fianza-cuenta-${x.cuenta_id}`} titulo={x.nombre} seleccionada={cuenta === x.cuenta_id} onPress={() => setCuenta(x.cuenta_id)} />
          ))}
        </View>
        {esR ? <Text testID="fianza-sin-devolucion" style={[tipo.footnote, { color: c.textSecondary }]}>{TEXTO_SIN_DEVOLUCION}</Text> : null}
        {falta ? <Text testID="fianza-falta" accessibilityLiveRegion="polite" style={[tipo.footnote, { color: c.criticalText }]}>{falta}</Text> : null}
        <BotonPrimario testID="fianza-guardar" titulo="Guardar" deshabilitado={ilegible || viva(form)} onPress={() => enviar(f)} />
        <BotonTexto testID="fianza-cancelar" titulo="Cancelar" onPress={() => setForm(null)} />
      </View>
    );
  };

  // ---------------------------------------------------------------- ficha
  const ficha = (f: FichaFianza) => {
    if (f.par === 'INCONSISTENTE') {
      return <Text testID="fianza-inconsistente" style={[tipo.body, { color: c.criticalText }]}>{TEXTO_INCONSISTENTE}</Text>;
    }
    const r = f.fianza;
    const d = f.deposito;
    const motivoTit = f.alcance_titularidad === 'EXCLUSIVA' ? null
      : textoMotivoAccion(f.alcance_titularidad === 'CAMBIADA' ? 'TITULARIDAD_CAMBIADA' : 'CONTINUIDAD_NO_ACREDITADA');
    return (
      <View style={{ gap: espacio.m }}>
        {r ? (
          <View testID="fianza-a2" style={[s.tarjeta, { backgroundColor: c.surfacePrimary }]}>
            <FilaInfo testID="fianza-recibida" etiqueta="Fianza recibida" valor={r.importe ? formatearEur(r.importe) : '—'} />
            {r.fecha ? <FilaInfo testID="fianza-fecha-r" etiqueta="Fecha" valor={diaMesAnioIso(r.fecha)} /> : null}
            {r.contraparte?.nombre ? <FilaInfo testID="fianza-acreedor" etiqueta="De" valor={r.contraparte.nombre} /> : null}
            {r.cuenta?.nombre ? <FilaInfo testID="fianza-cuenta-r" etiqueta="Recibido en" valor={r.cuenta.nombre} /> : null}
            {textoPendienteDevolver(f) ? <Text testID="fianza-pendiente-devolver" style={[tipo.body, { color: c.textPrimary }]}>{textoPendienteDevolver(f)}</Text> : null}
            <Text style={[tipo.footnote, { color: c.textSecondary }]}>{TEXTO_SIN_DEVOLUCION}</Text>
          </View>
        ) : null}
        {d ? (
          <View testID="fianza-deposito" style={[s.tarjeta, { backgroundColor: c.surfacePrimary }]}>
            <FilaInfo testID="fianza-depositado" etiqueta="Depositado" valor={d.importe ? formatearEur(d.importe) : '—'} />
            {d.contraparte?.nombre ? <FilaInfo testID="fianza-organismo" etiqueta="Organismo" valor={d.contraparte.nombre} /> : null}
            {textoTeDebeOrganismo(f) ? <Text testID="fianza-te-debe" style={[tipo.bodyEmphasis, { color: c.textPrimary }]}>{textoTeDebeOrganismo(f)}</Text> : null}
            {d.estado === 'LIQUIDADA' ? <Text testID="fianza-recuperado" style={[tipo.body, { color: c.textSecondary }]}>Has recuperado todo el depósito.</Text> : null}
            {d.recuperaciones.map((v, n) => (
              <FilaInfo key={`${v.fecha}-${n}`} testID={`fianza-recuperacion-${n}`} etiqueta={`Recuperado el ${diaMesAnioIso(v.fecha)}`} valor={formatearEur(v.importe)} />
            ))}
          </View>
        ) : null}
        {motivoTit ? <Text testID="fianza-titularidad" style={[tipo.footnote, { color: c.warningText }]}>{motivoTit}</Text> : null}
        {f.acciones.registrar.permitida && !form ? (
          <BotonPrimario testID="fianza-registrar" titulo="Registrar la fianza" deshabilitado={ilegible || viva('FIANZA_R')} onPress={() => abrir('FIANZA_R')} />
        ) : null}
        {!r && !f.acciones.registrar.permitida ? (
          <Text testID="fianza-no-admite" style={[tipo.body, { color: c.textSecondary }]}>
            {textoMotivoAccion(f.acciones.registrar.motivo) ?? 'La fianza de este contrato no se puede registrar todavía.'}
          </Text>
        ) : null}
        {f.acciones.recuperar.permitida && d?.estado === 'ACTIVA' && d.saldo !== null && !form ? (
          <BotonPrimario testID="fianza-recuperar" titulo={TEXTO_RECUPERAR} deshabilitado={ilegible || viva('FIANZA_V')} onPress={() => abrir('FIANZA_V')} />
        ) : null}
        {f.acciones.depositar.permitida && !form ? (
          masOpciones ? (
            <BotonTexto testID="fianza-depositar" titulo={TEXTO_REGISTRAR_DEPOSITO} onPress={() => abrir('FIANZA_D')} />
          ) : (
            <BotonTexto testID="fianza-mas-opciones" titulo={TEXTO_MAS_OPCIONES} onPress={() => setMasOpciones(true)} />
          )
        ) : null}
        {formulario(f)}
      </View>
    );
  };

  return (
    <View testID="fianza" style={{ flex: 1, backgroundColor: c.background }}>
      <CabeceraNavegacion titulo={`Fianza · ${p.contratoNombre}`} atras={{ etiqueta: "Contrato", onPress: p.onAtras }} testIDAtras="fianza-atras" />
      <ScrollView contentContainerStyle={[s.cuerpo, { paddingBottom: inset.bottom + espacio.xxl }]}>
        {ilegible ? <Text testID="fianza-ilegible" accessibilityLiveRegion="polite" style={[tipo.body, { color: c.criticalText }]}>{TEXTO_ILEGIBLE}</Text> : null}
        {avisos}
        {carga.fase === 'CARGANDO' ? <EstadoDato estado="CARGANDO" /> : null}
        {carga.fase === 'ERROR' ? (
          <View style={{ gap: espacio.s }}>
            <EstadoDato estado="ERROR_CARGA" detalle="No se ha podido cargar la fianza." />
            <BotonTexto testID="fianza-recargar" titulo="Reintentar" onPress={() => void cargar()} />
          </View>
        ) : null}
        {carga.fase === 'OK' ? ficha(carga.f) : null}
      </ScrollView>
    </View>
  );
}

const s = StyleSheet.create({
  cuerpo: { padding: espacio.l, gap: espacio.m },
  tarjeta: { borderRadius: radio.m, padding: espacio.m, gap: espacio.s },
  aviso: { borderWidth: StyleSheet.hairlineWidth, borderRadius: radio.m, padding: espacio.m, gap: espacio.s },
  input: { borderWidth: 1, borderRadius: radio.s, paddingHorizontal: espacio.m, minHeight: TACTIL_MIN + 4, minWidth: 0 },
  acciones: { flexDirection: 'row', flexWrap: 'wrap', gap: espacio.m },
});
