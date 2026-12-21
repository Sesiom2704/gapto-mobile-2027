// ============================================================
// GAPTO MOBILE 2027
// Fichero: SaldarScreen.tsx
// Ruta: mobile/src/screens/SaldarScreen.tsx
// Descripcion: A2 «Saldar» (F06-19; lamina M-COBRO v0.6 A1-A5 y C1-C2; contrato candidato v0.3). OCULTA: con `SALDAR_EXPUESTO = false` no se monta ni hace ninguna llamada. A1 lista con seleccion explicita y «Elegir todas las de la lista»; INDETERMINADA no seleccionable y en «Sin determinar» (C2); subtotal parcial con lectura PARCIAL. A2 importe (miles al teclear, D-C7-07), cuenta con buscador (D-C7-08) y fecha. A3 «Revisa el cobro» sin reparto. A5 solo con la respuesta del servidor. C1 bloquea el exceso en el cliente. Tras POSICION_NO_ELEGIBLE solo «Volver a leer» (15a P-03 = a). El tercero llega fijado desde «Pendiente con»: no hay selector de tercero aqui.
// Version: 0.1.0 (F06-19 · 1217i A2; pantallas ocultas)
// Versión: 0.2.0 (F06 1221 BOTON-A · decisiones 17bn y 17bo): los selectores de opciones de formulario usan el botón de opción A (`OpcionesBotonA`/`OpcionBotonA`); etiquetas «parcial» solo con color donde aplica.
// ============================================================

import React, { useEffect, useRef, useState } from 'react';
import { KeyboardAvoidingView, Platform, ScrollView, Text, TextInput, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import type { ClienteApi, CuentaElegible } from '../api/cliente';
import type { ClienteSaldar } from '../api/saldar';
import { BotonPrimario, BotonTexto, Chip, EstadoDato } from '../components/Basicos';
import { OpcionBotonA } from '../components/OpcionesBotonA';
import { CampoFecha } from '../components/CampoFecha';
import { Aviso, CabeceraTarea, Campo, s } from '../components/Reparto';
import { ddmmaaaaAIso, isoADdmmaaaa, isoLocal } from '../domain/fechas';
import { formatearEur, formatearImporteAlTeclear, parsearImporte } from '../domain/importe';
import {
  SALDAR_EXPUESTO, TEXTO_ELEGIR_TODAS, TEXTO_EXCESO_CLIENTE, TEXTO_SIN_DETERMINAR, TEXTO_SUBTOTAL_PARCIAL, TEXTO_VOLVER_A_LEER,
  alternarSeleccion, componerPayload, excedeSeleccion, faltaSaldar, identidadParaEnviar, lineasA3, resumenA5, rutaSaldarMontable,
  seleccionarTodas, siguienteTrasRespuesta, subtotalParcial, sumaSeleccion, unirEtiquetas, decimalDeCentimos,
  type LecturaSaldar, type PendienteEtiquetas, type ResultadoSaldar,
} from '../domain/saldar';
import { useEscala, useTema } from '../theme/tema';
import { espacio } from '../theme/tokens';

type Carga = { fase: 'CARGANDO' } | { fase: 'ERROR' } | { fase: 'OK'; lectura: LecturaSaldar; etiquetas: PendienteEtiquetas | null };
type Envio =
  | { fase: 'EDITANDO' }
  | { fase: 'ENVIANDO' }
  | { fase: 'INDETERMINADO'; mensaje: string }
  | { fase: 'RECHAZADO'; mensaje: string; volverALeer: boolean }
  | { fase: 'CONFIRMADO'; resultado: ResultadoSaldar };

export function SaldarScreen(p: {
  cliente: ClienteApi;
  saldar: ClienteSaldar;
  nuevoId: () => string;
  ahora: () => Date;
  terceroId: string;
  nombre: string;
  onCerrar: (cambios: boolean) => void;
  /** Flag de laboratorio para pruebas; por defecto, el de codigo (apagado). */
  expuesto?: boolean;
}) {
  const expuesto = p.expuesto ?? SALDAR_EXPUESTO;
  const { tipo, importe } = useEscala();
  const { c } = useTema();
  const inset = useSafeAreaInsets();
  const hoyIso = isoLocal(p.ahora());
  const [carga, setCarga] = useState<Carga>({ fase: 'CARGANDO' });
  const [sel, setSel] = useState<string[]>([]);
  const [paso, setPaso] = useState<'LISTA' | 'FORM' | 'REVISA'>('LISTA');
  const [importeTexto, setImporte] = useState('');
  const [cuentaId, setCuenta] = useState<string | null>(null);
  const [busca, setBusca] = useState('');
  const [fecha, setFecha] = useState(hoyIso);
  const [otraFecha, setOtraFecha] = useState<string | null>(null);
  const [cuentas, setCuentas] = useState<CuentaElegible[] | null>(null);
  const [envio, setEnvio] = useState<Envio>({ fase: 'EDITANDO' });
  const enVuelo = useRef(false);
  const sellada = useRef<string | null>(null);
  const vigente = useRef(0);

  const leer = async () => {
    const mia = ++vigente.current;
    setCarga({ fase: 'CARGANDO' });
    setSel([]);
    const [l, e] = await Promise.all([p.saldar.leer(p.terceroId), p.cliente.pendienteCon(p.terceroId).catch(() => null)]);
    if (mia !== vigente.current) return; // respuesta tardia de otra lectura o de otro tercero: no reaparece
    if (l.tipo !== 'OK') return setCarga({ fase: 'ERROR' });
    setCarga({ fase: 'OK', lectura: l.datos, etiquetas: e && e.tipo === 'OK' ? e.datos : null });
  };
  useEffect(() => {
    if (!rutaSaldarMontable(expuesto)) return;
    void leer();
    return () => {
      vigente.current++;
    };
  }, [p.terceroId, expuesto]);
  useEffect(() => {
    if (!rutaSaldarMontable(expuesto) || paso === 'LISTA') return;
    let ok = true;
    void p.cliente.cuentasElegibles('INGRESO', fecha).then((r) => ok && setCuentas(r.tipo === 'OK' ? r.datos.cuentas : []), () => ok && setCuentas([]));
    return () => {
      ok = false;
    };
  }, [paso, fecha, expuesto]);

  if (!rutaSaldarMontable(expuesto)) return null;

  const bloqueado = envio.fase === 'ENVIANDO' || envio.fase === 'INDETERMINADO';
  const editar = (f: () => void) => {
    if (bloqueado) return;
    sellada.current = null; // un cambio confirmado es una intencion nueva
    if (envio.fase === 'RECHAZADO') setEnvio({ fase: 'EDITANDO' });
    f();
  };

  const enviar = async () => {
    if (enVuelo.current || carga.fase !== 'OK') return;
    const imp = parsearImporte(importeTexto);
    if (!imp.ok || !cuentaId) return;
    const id = identidadParaEnviar(sellada.current, p.nuevoId);
    sellada.current = id;
    enVuelo.current = true;
    setEnvio({ fase: 'ENVIANDO' });
    try {
      const r = await p.saldar.saldar(p.terceroId, componerPayload({ intencionId: id, importe: imp.valor, cuentaId, fecha, seleccion: sel }));
      const sig = siguienteTrasRespuesta(r);
      if (sig.paso === 'A5') setEnvio({ fase: 'CONFIRMADO', resultado: sig.resultado });
      else if (sig.paso === 'RECHAZADO') {
        sellada.current = null;
        setEnvio({ fase: 'RECHAZADO', mensaje: sig.mensaje, volverALeer: sig.volverALeer });
      } else setEnvio({ fase: 'INDETERMINADO', mensaje: sig.mensaje });
    } finally {
      enVuelo.current = false;
    }
  };

  const cabecera = (titulo: string, atras: () => void) => (
    <CabeceraTarea titulo={titulo} izquierda={<BotonTexto testID="saldar-atras" titulo="‹ Atrás" onPress={() => (bloqueado ? undefined : atras())} />} />
  );

  // ---------------------------------------------------------------- A5
  if (envio.fase === 'CONFIRMADO' && carga.fase === 'OK') {
    const a5 = resumenA5(envio.resultado);
    const filas = unirEtiquetas(carga.lectura, carga.etiquetas, p.terceroId);
    const nombreDe = (id: string) => filas.find((f) => f.entidad_id === id)?.etiqueta ?? 'Deuda';
    return (
      <View testID="saldar-exito" style={[s.pantalla, { backgroundColor: c.background, paddingTop: inset.top + espacio.xl, paddingBottom: inset.bottom + espacio.l }]}>
        <Text accessibilityRole="header" style={[tipo.titleMedium, { color: c.textPrimary, textAlign: 'center' }]}>Cobro registrado</Text>
        <Text testID="saldar-exito-importe" style={[importe.primary, { color: c.textPrimary, textAlign: 'center' }]}>{formatearEur(a5.importe)}</Text>
        {a5.cobradas.map((x) => (
          <Text key={x.entidad_id} testID={`saldar-cobrada-${x.entidad_id}`} style={[tipo.body, { color: c.textPrimary }]}>
            {`${nombreDe(x.entidad_id)} · ${formatearEur(x.importe)} · ${x.cerrada ? 'Saldada' : `Sigue pendiente: ${x.saldo_restante ? formatearEur(x.saldo_restante) : TEXTO_SIN_DETERMINAR}`}`}
          </Text>
        ))}
        {a5.no_alcanzadas.map((id) => (
          <Text key={id} testID={`saldar-no-alcanzada-${id}`} style={[tipo.body, { color: c.textSecondary }]}>{`${nombreDe(id)} · sin cobrar`}</Text>
        ))}
        <BotonPrimario testID="saldar-exito-volver" titulo={`Volver a Pendiente con ${p.nombre}`} onPress={() => p.onCerrar(true)} />
      </View>
    );
  }

  // ---------------------------------------------------------------- A1 lista (y C2 «Sin determinar»)
  if (paso === 'LISTA' || carga.fase !== 'OK') {
    return (
      <View style={{ flex: 1, backgroundColor: c.background }}>
        {cabecera(`Saldar con ${p.nombre}`, () => p.onCerrar(false))}
        <ScrollView testID="saldar-lista" contentContainerStyle={[s.form, { paddingBottom: inset.bottom + espacio.xxl }]}>
          {carga.fase === 'CARGANDO' ? <EstadoDato estado="CARGANDO" /> : null}
          {carga.fase === 'ERROR' ? (
            <View style={{ gap: espacio.s }}>
              <EstadoDato estado="ERROR_CARGA" detalle="No se ha podido cargar lo que te debe." />
              <BotonTexto testID="saldar-reintentar" titulo="Reintentar" onPress={() => void leer()} />
            </View>
          ) : null}
          {carga.fase === 'OK' ? (() => {
            const l = carga.lectura;
            const filas = unirEtiquetas(l, carga.etiquetas, p.terceroId);
            return (
              <>
                <Text testID="saldar-subtotal" style={[tipo.bodyEmphasis, { color: c.textPrimary }]}>
                  {l.estado === 'DESCONOCIDO' || l.elegible === null ? TEXTO_SIN_DETERMINAR : `${subtotalParcial(l) ? 'Elegible (parcial): ' : 'Te debe: '}${formatearEur(l.elegible)}`}
                </Text>
                {subtotalParcial(l) ? <Aviso testID="saldar-aviso-parcial" texto={TEXTO_SUBTOTAL_PARCIAL} /> : null}
                {filas.length > 0 ? (
                  <Chip testID="saldar-elegir-todas" etiqueta={TEXTO_ELEGIR_TODAS} seleccionado={sel.length === filas.length} onPress={() => setSel(sel.length === filas.length ? [] : seleccionarTodas(l))} />
                ) : null}
                {filas.map((f) => (
                  <OpcionBotonA key={f.entidad_id} testID={`saldar-fila-${f.entidad_id}`} etiqueta={`${f.etiqueta} · ${formatearEur(f.saldo)}`} seleccionado={sel.includes(f.entidad_id)}
                    onPress={() => setSel(alternarSeleccion(l, sel, f.entidad_id))} />
                ))}
                {l.excluidas.some((x) => x.motivo === 'INDETERMINADA') ? (
                  <View testID="saldar-sin-determinar" style={{ gap: espacio.xs }}>
                    <Text style={[tipo.footnote, { color: c.textSecondary, fontWeight: '600' }]}>{TEXTO_SIN_DETERMINAR}</Text>
                    {l.excluidas.filter((x) => x.motivo === 'INDETERMINADA').map((x) => (
                      <Text key={x.entidad_id} testID={`saldar-indeterminada-${x.entidad_id}`} style={[tipo.body, { color: c.textSecondary }]}>No se puede elegir: su saldo no está determinado.</Text>
                    ))}
                  </View>
                ) : null}
                {envio.fase === 'RECHAZADO' ? <Aviso testID="saldar-rechazo" critico texto={envio.mensaje} /> : null}
                <BotonPrimario testID="saldar-continuar" titulo="Continuar" deshabilitado={sel.length === 0}
                  onPress={() => {
                    setImporte(formatearImporteAlTeclear(decimalDeCentimos(sumaSeleccion(l, sel)).replace('.', ','), ''));
                    setCuenta(null);
                    setEnvio({ fase: 'EDITANDO' });
                    setPaso('FORM');
                  }} />
              </>
            );
          })() : null}
        </ScrollView>
      </View>
    );
  }

  const l = carga.lectura;
  const imp = parsearImporte(importeTexto);
  const falta = faltaSaldar(l, sel, importeTexto, cuentaId, fecha, hoyIso);

  // ---------------------------------------------------------------- A3 revisa (sin reparto)
  if (paso === 'REVISA' && imp.ok && cuentaId) {
    const a3 = lineasA3({ filas: unirEtiquetas(l, carga.etiquetas, p.terceroId), seleccion: sel, importe: imp.valor, cuentaId, fecha });
    const nombreCuenta = cuentas?.find((x) => x.cuenta_id === cuentaId)?.nombre ?? '';
    return (
      <View style={{ flex: 1, backgroundColor: c.background }}>
        {cabecera(a3.titulo, () => setPaso('FORM'))}
        <ScrollView testID="saldar-revisa" contentContainerStyle={[s.form, { paddingBottom: inset.bottom + espacio.xxl }]}>
          <Text testID="saldar-revisa-importe" style={[importe.primary, { color: c.textPrimary }]}>{formatearEur(a3.importe)}</Text>
          <Text testID="saldar-revisa-cuenta" style={[tipo.body, { color: c.textPrimary }]}>{`${nombreCuenta} · ${a3.fecha}`}</Text>
          <Text style={[tipo.footnote, { color: c.textSecondary }]}>{`${p.nombre} te devuelve · ${a3.segunLectura}`}</Text>
          {a3.filas.map((f) => (
            <Text key={f.entidad_id} testID={`saldar-revisa-fila-${f.entidad_id}`} style={[tipo.body, { color: c.textPrimary }]}>{`${f.etiqueta} · ${formatearEur(f.saldo)}`}</Text>
          ))}
          <Text testID="saldar-revisa-no-ingreso" style={[tipo.footnote, { color: c.textSecondary }]}>{a3.aviso}</Text>
          <Text testID="saldar-revisa-reparto" style={[tipo.footnote, { color: c.textSecondary }]}>{a3.avisoReparto}</Text>
          {envio.fase === 'RECHAZADO' ? (
            <>
              <Aviso testID="saldar-rechazo" critico texto={envio.mensaje} />
              {envio.volverALeer ? <BotonTexto testID="saldar-volver-a-leer" titulo={TEXTO_VOLVER_A_LEER} onPress={() => { setEnvio({ fase: 'EDITANDO' }); setPaso('LISTA'); void leer(); }} /> : null}
            </>
          ) : null}
          {envio.fase === 'INDETERMINADO' ? (
            <>
              <Aviso testID="saldar-indeterminado" texto={envio.mensaje} />
              <BotonTexto testID="saldar-reintentar-envio" titulo="Reintentar" onPress={() => { setEnvio({ fase: 'EDITANDO' }); void enviar(); }} />
            </>
          ) : null}
          {envio.fase !== 'RECHAZADO' || !envio.volverALeer ? (
            <BotonPrimario testID="saldar-guardar" titulo="Guardar" cargando={envio.fase === 'ENVIANDO'} deshabilitado={bloqueado} onPress={() => void enviar()} />
          ) : null}
        </ScrollView>
      </View>
    );
  }

  // ---------------------------------------------------------------- A2 importe, cuenta y fecha (C1: exceso)
  const cuentasVisibles = (cuentas ?? []).filter((x) => x.nombre.toLowerCase().includes(busca.trim().toLowerCase()));
  return (
    <KeyboardAvoidingView style={{ flex: 1, backgroundColor: c.background }} behavior={Platform.OS === 'ios' ? 'padding' : undefined}>
      {cabecera('Importe cobrado', () => setPaso('LISTA'))}
      <ScrollView testID="saldar-form" keyboardShouldPersistTaps="handled" contentContainerStyle={[s.form, { paddingBottom: inset.bottom + espacio.xxl }]}>
        <Campo etiqueta="Importe cobrado">
          <View style={[s.fila, { backgroundColor: c.surfacePrimary, borderColor: c.borderStandard, borderWidth: 1 }]}>
            <Text style={[importe.primary, { color: c.textSecondary }]}>€</Text>
            <TextInput testID="saldar-importe" accessibilityLabel="Importe cobrado, en euros" value={importeTexto} editable={!bloqueado}
              onChangeText={(t) => editar(() => setImporte(formatearImporteAlTeclear(t, importeTexto)))} keyboardType="decimal-pad" inputMode="decimal" placeholder="0,00"
              placeholderTextColor={c.textSecondary} style={[importe.primary, { flex: 1, minWidth: 0, color: c.textPrimary }]} />
          </View>
        </Campo>
        {imp.ok && excedeSeleccion(l, sel, imp.valor) ? <Aviso testID="saldar-exceso" critico texto={TEXTO_EXCESO_CLIENTE} /> : null}
        <Campo etiqueta="¿Dónde entró el dinero?">
          {cuentas === null ? <EstadoDato estado="CARGANDO" /> : null}
          <TextInput testID="saldar-cuenta-buscar" accessibilityLabel="Buscar cuenta" value={busca} onChangeText={setBusca} placeholder="Buscar cuenta"
            placeholderTextColor={c.textSecondary} style={[tipo.body, { color: c.textPrimary }]} />
          <View style={s.chips}>
            {cuentasVisibles.map((x) => (
              <OpcionBotonA key={x.cuenta_id} testID={`saldar-cuenta-${x.cuenta_id}`} etiqueta={x.nombre} seleccionado={cuentaId === x.cuenta_id} onPress={() => editar(() => setCuenta(x.cuenta_id))} />
            ))}
          </View>
        </Campo>
        <Campo etiqueta="Fecha">
          <CampoFecha testID="saldar-fecha" etiqueta="Fecha, día barra mes barra año" hoyIso={hoyIso} max={hoyIso} editable={!bloqueado}
            texto={otraFecha}
            onTexto={(t) => editar(() => { setOtraFecha(t); setFecha(ddmmaaaaAIso(t) ?? t); })}
            opciones={[
              { testID: 'saldar-fecha-hoy', etiqueta: 'Hoy', seleccionado: otraFecha === null && fecha === hoyIso, onPress: () => editar(() => { setOtraFecha(null); setFecha(hoyIso); }) },
              { testID: 'saldar-fecha-otra', etiqueta: 'Otra fecha', seleccionado: otraFecha !== null, onPress: () => editar(() => setOtraFecha(isoADdmmaaaa(fecha))) },
            ]} />
        </Campo>
        <BotonPrimario testID="saldar-revisar" titulo="Revisar" deshabilitado={falta !== null} onPress={() => setPaso('REVISA')} />
      </ScrollView>
    </KeyboardAvoidingView>
  );
}
