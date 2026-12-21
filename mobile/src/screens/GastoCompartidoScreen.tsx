// ============================================================
// GAPTO MOBILE 2027
// Fichero: GastoCompartidoScreen.tsx
// Ruta: mobile/src/screens/GastoCompartidoScreen.tsx
// Descripción: Gasto con reparto o pagado por otra persona (F05-06 M3; lámina REP v0.2 A1, A2, B1–B4, D1, E7, E8). Parte del registro, que conserva lo común (importe, fecha, comercio, categoría, presupuesto y nota) y se muestra fijo arriba con «Cambiar» para volver. A1: «Pagado con» admite «Otra persona» (D-REP-01): se pregunta quién pagó y «¿Le debes este dinero a X?» con «Sí, le debo X €» / «No» / «No lo sé» (D-REP-02; solo el «Sí» crea la obligación, INV-04; «No lo sé» no la crea, P-REP-01). B1/B2: «Repartir» abre el reparto por personas con importes (D-REP-03): el total nunca cambia, «Repartido» y «Falta por repartir» a la vista, lo vacío queda sin indicar (PARCIAL, G3) y nunca se completa solo; «A partes iguales» es un botón y el céntimo sobrante va a la última fila (D-REP-04). B3: «¿Te deben su parte?» persona a persona («Sí, me lo debe» / «No, invitado»; D-REP-05). A2/B4: revisión en cuatro bloques (D-REP-06): el gasto y su total, tu parte, el dinero (movimiento real o «No sale dinero de tus cuentas») y quién debe a quién. Se guarda en una sola operación (OP-22). Ciclo de envío del registro: UUID y payload sellados antes de enviar; doble toque ignorado; INDETERMINADO reintenta con la MISMA identidad; un rechazo definitivo libera la edición. Éxito con «Pendiente con <persona>» (P-REP-03).
// v0.1.1 (F06-M1 Tokens, V1 con anillo (F06-D003; dictamen PT-01..PT-12 del 2026-11-05)): el texto y los iconos con significado usan los tokens de rol (`accentText`, `criticalText`, `positiveText`, `warningText`); los rellenos semánticos siguen solo como relleno, borde o fondo.
// Versión: 0.1.1
// v0.1.1 (F05-06 M3 CORR-01, R-M3-05): en el éxito, cada «Pendiente con <persona>» sale del `tercero_id` que el servidor devuelve en cada posición creada, nunca de emparejar por importe (dos personas con la misma parte señalaban a la misma).
// v0.2.0 (F05-D052 paso 2 · R6, F05 §66.A.10): espejo de R6 en «Reparto»: con alguna parte sin indicar y las indicadas sumando el total, aviso propio «reparto-sin-margen» (no sugiere poner 0), «Revisar» bloqueado y el rechazo del servidor `REPARTO_SIN_MARGEN_PARA_DESCONOCIDO` se explica con el mismo texto. El exceso («Supera el total») y la suma incompleta no cambian.
// v0.3.0 (F06 T1 UX-1 · M-08 y M-09; Q-UX-04): en «Revisar», el bloque se titula «Reparto» y las etiquetas son «Te lo tiene que devolver» / «Se lo tienes que devolver» (mismos testID); en «Gasto registrado», el ✓ con el token `textPrimary` (contraste máximo en claro y oscuro; `positiveText` está acotado por PT-04) y, por persona, el resumen compacto «Pendiente con X» (lectura OP-20) con el enlace de siempre mientras no está (mismo testID `compartido-ver-pendiente-<tid>`).
// Versión: 0.3.0
// Versión: 0.4.0 (F06 T3 · cadena de noche 21->22-11, T-D MANT N3 cliente; D-C7-07): los campos de importe ponen los puntos de miles al teclear (`formatearImporteAlTeclear`).
// Versión: 0.4.1 (ADENDA_13 C; AJ-SET-APA-04): `tipo`/`importe`/`escalarTexto` se leen con useEscala() (escala del proveedor, no global); migración mecánica, sin cambio de tamaños.
// Versión: 0.5.0 (F06 UXF N3 D3–D5, CONTRATO_N3_D3_D5_v0.4 (d3d0d3cf…2a5a) + ADENDA_CONTRATO_N3_v0.4-A (fcdba7cd…d61b); rama t6-n3-d3d5, sin integrar): N3 D5 (N3-Q5 a): el par «Sí, me lo debe / No, invitado» usa la variante `segmento` de `Chip`. Solo cambia el aspecto: sigue escribiendo `meDebe` 'SI'/'NO' con `editar`, con el `null` previo; nada de C2.
// Versión: 0.6.0 (F06 1221 BOTON-A · decisiones 17bn y 17bo): los selectores de opciones de formulario usan el botón de opción A (`OpcionesBotonA`/`OpcionBotonA`); etiquetas «parcial» solo con color donde aplica.
// ============================================================

import React, { useEffect, useRef, useState } from 'react';
import { KeyboardAvoidingView, Platform, Pressable, ScrollView, Text, TextInput, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import type { ClienteApi, CuentaElegible } from '../api/cliente';
import { BotonPrimario, BotonTexto, EstadoDato } from '../components/Basicos';
import { OpcionBotonA } from '../components/OpcionesBotonA';
import { PendienteCompacto } from '../components/PendienteCompacto';
import { Aviso, Bloque, CabeceraTarea, Campo, FilaRevision, Inicial, s, SelectorPersona } from '../components/Reparto';
import { TEXTO_FORMULARIO_SE_CONSERVA } from '../domain/capacidades';
import { diaMesAnioIso } from '../domain/fechas';
import { formatearEur, formatearImporteAlTeclear, parsearImporte } from '../domain/importe';
import {
  BaseCompartido,
  componerPayload,
  deudasPrevistas,
  faltaCompartido,
  FilaReparto,
  FormularioCompartido,
  miParte,
  partesIguales,
  PayloadGastoCompartido,
  RespuestaLeDebo,
  ResultadoGastoCompartido,
  resumenFila,
  resumenReparto,
  sinMargenParaDesconocido,
  CODIGO_SIN_MARGEN,
  TEXTO_REPARTO_SIN_MARGEN,
  TEXTO_FALTA_SIN_INDICAR,
  TEXTO_NO_LO_SE,
  TEXTO_NO_SALE_DINERO,
  TEXTO_OTRA_PERSONA,
  TEXTO_TE_DEBEN,
  textoDe,
  textoFalta,
} from '../domain/reparto';
import { useEscala, useTema } from '../theme/tema';
import { espacio } from '../theme/tokens';

type Paso = 'FORM' | 'REPARTO' | 'TE_DEBEN' | 'REVISION';
type Envio =
  | { fase: 'EDITANDO' }
  | { fase: 'ENVIANDO'; payload: PayloadGastoCompartido }
  | { fase: 'INDETERMINADO'; payload: PayloadGastoCompartido; mensaje: string }
  | { fase: 'RECHAZADO'; codigo: string; mensaje: string }
  | { fase: 'CONFIRMADO'; payload: PayloadGastoCompartido; resultado: ResultadoGastoCompartido };
type Cuentas = { fase: 'CARGANDO' } | { fase: 'ERROR' } | { fase: 'OK'; lista: CuentaElegible[] };

const YO: FilaReparto = { terceroId: null, nombre: 'Tú', importeTexto: '', meDebe: null };

export function GastoCompartidoScreen(p: {
  cliente: ClienteApi;
  nuevoId: () => string;
  base: BaseCompartido;
  /** Con qué se abre: «Repartir» o «Otra persona». */
  inicial: { repartir: boolean; otraPersona: boolean };
  /** Vuelve al registro conservando lo común. */
  onVolver: () => void;
  /** registrado: hubo escritura; ver: persona cuyo «Pendiente con» abrir. */
  onCerrar: (registrado: boolean, ver?: { terceroId: string; nombre: string }) => void;
}) {
  const { tipo, importe } = useEscala();
  const { c } = useTema();
  const inset = useSafeAreaInsets();
  const total = p.base.importe;
  const [f, setF] = useState<FormularioCompartido>(() => ({
    modo: p.inicial.repartir ? 'REPARTIR' : 'SOLO_MIO',
    filas: [YO],
    pagador: p.inicial.otraPersona
      ? { tipo: 'PERSONA', terceroId: null, nombre: null, leDebo: null }
      : { tipo: 'CUENTA', cuentaId: p.base.cuentaId },
  }));
  const [paso, setPaso] = useState<Paso>(p.inicial.repartir ? 'REPARTO' : 'FORM');
  const [selector, setSelector] = useState<'REPARTO' | 'PAGADOR' | null>(null);
  const [cuentas, setCuentas] = useState<Cuentas>({ fase: 'CARGANDO' });
  const [envio, setEnvio] = useState<Envio>({ fase: 'EDITANDO' });
  const enVuelo = useRef(false);
  const sellada = useRef<PayloadGastoCompartido | null>(null);

  const cargarCuentas = async () => {
    setCuentas({ fase: 'CARGANDO' });
    const r = await p.cliente.cuentasElegibles('GASTO', p.base.fechaHecho);
    setCuentas(r.tipo === 'OK' ? { fase: 'OK', lista: r.datos.cuentas } : { fase: 'ERROR' });
    if (r.tipo === 'OK') {
      setF((x) => (x.pagador.tipo === 'CUENTA' && x.pagador.cuentaId && !r.datos.cuentas.some((y) => y.cuenta_id === (x.pagador as { cuentaId: string }).cuentaId)
        ? { ...x, pagador: { tipo: 'CUENTA', cuentaId: null } } : x));
    }
  };
  useEffect(() => {
    void cargarCuentas();
  }, []);

  const bloqueado = envio.fase === 'ENVIANDO' || envio.fase === 'INDETERMINADO' || envio.fase === 'CONFIRMADO';
  const editar = (cambio: (x: FormularioCompartido) => FormularioCompartido) => {
    if (bloqueado) return;
    sellada.current = null; // cualquier cambio: identidad nueva
    if (envio.fase === 'RECHAZADO') setEnvio({ fase: 'EDITANDO' });
    setF(cambio);
  };
  const faltan = faltaCompartido(total, f);
  const pagueYo = f.pagador.tipo === 'CUENTA';
  const personas = f.filas.filter((x) => x.terceroId !== null);
  const nombreCuenta = (id: string | null) => (cuentas.fase === 'OK' ? cuentas.lista.find((x) => x.cuenta_id === id)?.nombre ?? 'la cuenta' : 'la cuenta');

  const enviarPayload = async (payload: PayloadGastoCompartido) => {
    if (enVuelo.current) return; // doble toque: nunca un segundo POST
    enVuelo.current = true;
    setEnvio({ fase: 'ENVIANDO', payload });
    try {
      const r = await p.cliente.registrarGastoCompartido(payload);
      if (r.tipo === 'OK') setEnvio({ fase: 'CONFIRMADO', payload, resultado: r.datos });
      else if (r.tipo === 'RECHAZADO') {
        sellada.current = null; // definitivo: el siguiente envío lleva identidad nueva
        setEnvio({ fase: 'RECHAZADO', codigo: r.codigo, mensaje: r.mensaje });
        if (r.codigo === 'CUENTA_SIN_CAPACIDAD') {
          setF((x) => ({ ...x, pagador: { tipo: 'CUENTA', cuentaId: null } }));
          void cargarCuentas();
        }
      } else setEnvio({ fase: 'INDETERMINADO', payload, mensaje: r.mensaje });
    } finally {
      enVuelo.current = false;
    }
  };
  const registrar = async () => {
    if (enVuelo.current || faltan.length > 0) return;
    if (!sellada.current) sellada.current = componerPayload(p.base, f, p.nuevoId());
    await enviarPayload(sellada.current);
  };

  const resumenComun = (
    <View testID="compartido-base" style={[s.tarjeta, { backgroundColor: c.surfacePrimary }]}>
      <View style={s.kv}>
        <View style={{ flex: 1 }}>
          <Text style={[tipo.bodyEmphasis, { color: c.textPrimary }]}>{p.base.terceroNombre ?? p.base.nota ?? 'Gasto'}</Text>
          <Text style={[tipo.footnote, { color: c.textSecondary }]}>{`${p.base.categoriaNombre} · ${diaMesAnioIso(p.base.fechaHecho)}`}</Text>
        </View>
        <Text testID="compartido-total" style={[tipo.bodyEmphasis, { color: c.textPrimary }]}>{formatearEur(total)}</Text>
      </View>
      {!bloqueado ? <BotonTexto testID="compartido-cambiar" titulo="Cambiar" onPress={p.onVolver} /> : null}
    </View>
  );

  const avisos = (
    <>
      {envio.fase === 'RECHAZADO' ? (
        <Aviso testID="compartido-error" critico
          texto={envio.codigo === 'CUENTA_SIN_CAPACIDAD' ? `${envio.mensaje} ${TEXTO_FORMULARIO_SE_CONSERVA}`
            : envio.codigo === CODIGO_SIN_MARGEN ? `No se ha registrado. ${TEXTO_REPARTO_SIN_MARGEN}` : `No se ha registrado. ${envio.mensaje}`} />
      ) : null}
      {envio.fase === 'INDETERMINADO' ? <Aviso testID="compartido-indeterminado" texto={envio.mensaje} /> : null}
    </>
  );

  const textoFaltan = (l: string[]) =>
    l.length > 0 ? (
      <Text testID="compartido-faltan" accessibilityLiveRegion="polite" style={[tipo.footnote, { color: c.textSecondary }]}>
        {`Para revisar falta: ${l.length === 1 ? l[0] : `${l.slice(0, -1).join(', ')} y ${l[l.length - 1]}`}.`}
      </Text>
    ) : null;

  // ---------------------------------------------------------------- éxito
  if (envio.fase === 'CONFIRMADO') {
    const r = envio.resultado;
    const nombreDe = (tid: string) => f.filas.find((x) => x.terceroId === tid)?.nombre ?? (f.pagador.tipo === 'PERSONA' ? f.pagador.nombre : null) ?? 'esa persona';
    return (
      <View testID="compartido-exito" style={[s.pantalla, { backgroundColor: c.background, paddingTop: inset.top + espacio.xl, paddingBottom: inset.bottom + espacio.l }]}>
        <View style={[s.exito, { backgroundColor: c.surfacePrimary }]} accessibilityLiveRegion="polite">
          <Text style={{ fontSize: 40, color: c.textPrimary }} accessibilityElementsHidden>✓</Text>
          <Text accessibilityRole="header" style={[tipo.titleMedium, { color: c.textPrimary }]}>Gasto registrado</Text>
          <Text style={[importe.primary, { color: c.textPrimary }]}>{formatearEur(r.importe)}</Text>
          <Text testID="compartido-exito-tu-parte" style={[tipo.body, { color: c.textSecondary }]}>
            {r.tu_parte ? `Tu parte: ${formatearEur(r.tu_parte)}` : 'Tu parte: sin indicar'}
          </Text>
          <Text testID="compartido-exito-dinero" style={[tipo.footnote, { color: c.textSecondary }]}>
            {r.movimiento ? `Movimiento real: ${formatearEur(r.movimiento)}` : TEXTO_NO_SALE_DINERO}
          </Text>
        </View>
        <View style={{ gap: espacio.s }}>
          {r.posiciones.map((x) => {
            // CORR-01: la persona es la que fija el servidor para ESTA posición (nunca se deduce del importe).
            const tid = x.tercero_id;
            if (!tid) return null;
            const nombre = nombreDe(tid);
            return (
              <AccesoPendiente key={x.entidad_id} cliente={p.cliente} terceroId={tid} nombre={nombre} onAbrir={() => p.onCerrar(true, { terceroId: tid, nombre })} />
            );
          })}
          <BotonPrimario testID="compartido-hecho" titulo="Hecho" onPress={() => p.onCerrar(true)} />
        </View>
      </View>
    );
  }

  // ---------------------------------------------------------------- A2/B4 revisión
  if (paso === 'REVISION' || envio.fase === 'ENVIANDO' || envio.fase === 'INDETERMINADO') {
    const mia = miParte(total, f);
    const deudas = deudasPrevistas(p.base, f);
    const otros = personas.map((x) => {
      const r = parsearImporte(x.importeTexto);
      return `${x.nombre} ${r.ok ? textoDe(r.valor) : 'sin indicar'}`;
    });
    return (
      <View style={{ flex: 1, backgroundColor: c.background }}>
        <CabeceraTarea titulo="Revisar" izquierda={<BotonTexto testID="compartido-revision-atras" titulo="‹ Atrás"
          onPress={() => (bloqueado ? undefined : setPaso(f.modo === 'REPARTIR' && pagueYo ? 'TE_DEBEN' : 'FORM'))} />} />
        <ScrollView testID="compartido-revision" contentContainerStyle={[s.form, { paddingBottom: inset.bottom + espacio.xxl }]}>
          <Bloque titulo="El gasto" testID="revision-gasto">
            <FilaRevision testID="revision-total" titulo={`${p.base.terceroNombre ?? p.base.nota ?? 'Gasto'} · ${p.base.categoriaNombre}`}
              detalle="Total del hecho" valor={formatearEur(total)} />
          </Bloque>
          <Bloque titulo="Reparto" testID="revision-tu-parte">
            <FilaRevision testID="revision-mia" titulo={f.modo === 'SOLO_MIO' ? 'Solo tuyo' : otros.join(' · ')}
              detalle={mia === null ? 'Sin indicar: no cuenta como tuyo en el Resultado' : undefined}
              valor={mia === null ? 'Sin indicar' : formatearEur(mia)} />
            {f.modo === 'REPARTIR' && resumenReparto(total, f.filas).sinIndicar ? (
              <Text testID="revision-sin-indicar" style={[tipo.footnote, { color: c.textSecondary }]}>
                {`${formatearEur(resumenReparto(total, f.filas).falta)} sin indicar: no cuenta como tuyo ni como de nadie.`}
              </Text>
            ) : null}
          </Bloque>
          <Bloque titulo="El dinero" testID="revision-dinero">
            {f.pagador.tipo === 'CUENTA' ? (
              <FilaRevision testID="revision-movimiento" titulo={nombreCuenta(f.pagador.cuentaId)} detalle="Movimiento real" valor={`−${formatearEur(total)}`} />
            ) : (
              <FilaRevision testID="revision-movimiento" titulo={`Pagó ${f.pagador.nombre}`} detalle={TEXTO_NO_SALE_DINERO} valor={formatearEur(total)} />
            )}
          </Bloque>
          <Bloque titulo="Quién debe a quién" testID="revision-deudas">
            {deudas.length === 0 ? (
              <Text testID="revision-sin-deudas" style={[tipo.subheadline, { color: c.textSecondary }]}>Nadie debe nada por este gasto.</Text>
            ) : (
              deudas.map((d) => (
                <View key={`${d.quien}-${d.sentido}`} style={s.kv}>
                  <Inicial nombre={d.quien} />
                  <FilaRevision testID={`revision-deuda-${d.sentido}`} titulo={d.sentido === 'TE_DEBE' ? `${d.quien} te debe` : `Le debes a ${d.quien}`}
                    valor={formatearEur(d.importe)} etiqueta={d.sentido === 'TE_DEBE' ? 'Te lo tiene que devolver' : 'Se lo tienes que devolver'} />
                </View>
              ))
            )}
          </Bloque>
          {avisos}
          {envio.fase === 'INDETERMINADO' ? (
            <BotonPrimario testID="compartido-reintentar" titulo="Reintentar" onPress={() => void enviarPayload(envio.payload)} />
          ) : (
            <BotonPrimario testID="registrar-compartido" titulo={envio.fase === 'ENVIANDO' ? 'Guardando…' : 'Registrar gasto'}
              cargando={envio.fase === 'ENVIANDO'} onPress={() => void registrar()} />
          )}
        </ScrollView>
      </View>
    );
  }

  // ---------------------------------------------------------------- B3 ¿Te deben su parte?
  if (paso === 'TE_DEBEN') {
    return (
      <View style={{ flex: 1, backgroundColor: c.background }}>
        <CabeceraTarea titulo="¿Te deben su parte?" izquierda={<BotonTexto testID="te-deben-atras" titulo="‹ Atrás" onPress={() => setPaso('FORM')} />} />
        <ScrollView testID="compartido-te-deben" contentContainerStyle={[s.form, { paddingBottom: inset.bottom + espacio.xxl }]}>
          <Text style={[tipo.body, { color: c.textPrimary }]}>{`Pagaste tú los ${formatearEur(total)}. ${TEXTO_TE_DEBEN}`}</Text>
          {personas.map((x) => {
            const r = parsearImporte(x.importeTexto);
            return (
              <View key={x.terceroId} testID={`te-debe-${x.terceroId}`} style={[s.tarjeta, { backgroundColor: c.surfacePrimary }]}>
                <View style={s.kv}>
                  <Inicial nombre={x.nombre} />
                  <Text style={[tipo.bodyEmphasis, { color: c.textPrimary, flex: 1 }]}>{`${x.nombre} · ${r.ok ? formatearEur(r.valor) : 'sin indicar'}`}</Text>
                </View>
                <View style={s.chips}>
                  <OpcionBotonA testID={`te-debe-${x.terceroId}-si`} etiqueta="Sí, me lo debe" seleccionado={x.meDebe === 'SI'}
                    onPress={() => editar((y) => ({ ...y, filas: y.filas.map((q) => (q.terceroId === x.terceroId ? { ...q, meDebe: 'SI' } : q)) }))} />
                  <OpcionBotonA testID={`te-debe-${x.terceroId}-no`} etiqueta="No, invitado" seleccionado={x.meDebe === 'NO'}
                    onPress={() => editar((y) => ({ ...y, filas: y.filas.map((q) => (q.terceroId === x.terceroId ? { ...q, meDebe: 'NO' } : q)) }))} />
                </View>
                {x.meDebe === 'SI' && !r.ok ? (
                  <Text style={[tipo.footnote, { color: c.criticalText }]}>Para que te deba su parte, indica cuánto es en el reparto.</Text>
                ) : null}
              </View>
            );
          })}
          {textoFaltan(faltan)}
          <BotonPrimario testID="te-deben-revisar" titulo="Revisar" deshabilitado={faltan.length > 0} onPress={() => { if (faltan.length === 0) setPaso('REVISION'); }} />
        </ScrollView>
      </View>
    );
  }

  // ---------------------------------------------------------------- B2 reparto (D1 en oscuro)
  if (paso === 'REPARTO') {
    const res = resumenReparto(total, f.filas);
    const cambiarImporte = (i: number, t: string) => editar((y) => ({ ...y, filas: y.filas.map((q, j) => (j === i ? { ...q, importeTexto: t } : q)) }));
    return (
      <KeyboardAvoidingView style={{ flex: 1, backgroundColor: c.background }} behavior={Platform.OS === 'ios' ? 'padding' : undefined}>
        <CabeceraTarea titulo="Reparto" izquierda={<BotonTexto testID="reparto-atras" titulo="‹ Atrás" onPress={() => setPaso('FORM')} />}
          derecha={<BotonTexto testID="reparto-listo" titulo="Listo" onPress={() => setPaso('FORM')} />} />
        <ScrollView testID="compartido-reparto" keyboardShouldPersistTaps="handled" contentContainerStyle={[s.form, { paddingBottom: inset.bottom + espacio.xxl }]}>
          <View style={s.kv}>
            <Text style={[tipo.body, { color: c.textSecondary }]}>Total del hecho</Text>
            <Text testID="reparto-total" style={[tipo.bodyEmphasis, { color: c.textPrimary }]}>{formatearEur(total)}</Text>
          </View>
          <View style={{ gap: espacio.s }}>
            {f.filas.map((x, i) => (
              <View key={x.terceroId ?? 'yo'} testID={`reparto-fila-${x.terceroId ?? 'yo'}`} style={[s.fila, { backgroundColor: c.surfacePrimary }]}>
                <Inicial nombre={x.terceroId === null ? 'Yo' : x.nombre} />
                <Text style={[tipo.body, { color: c.textPrimary, flex: 1 }]}>{x.nombre}</Text>
                <TextInput testID={`reparto-importe-${x.terceroId ?? 'yo'}`} accessibilityLabel={`Parte de ${x.nombre} en euros`} value={x.importeTexto}
                  onChangeText={(t) => cambiarImporte(i, formatearImporteAlTeclear(t, x.importeTexto))} editable={!bloqueado} keyboardType="decimal-pad" inputMode="decimal" placeholder="—"
                  placeholderTextColor={c.textSecondary} style={[tipo.body, s.inputImporte, { color: c.textPrimary, borderColor: c.borderStandard }]} />
                {x.terceroId !== null ? (
                  <BotonTexto testID={`reparto-quitar-${x.terceroId}`} titulo="Quitar" onPress={() => editar((y) => ({ ...y, filas: y.filas.filter((q) => q.terceroId !== x.terceroId) }))} />
                ) : null}
              </View>
            ))}
          </View>
          <BotonTexto testID="reparto-anadir" titulo="+ Añadir persona" onPress={() => setSelector('REPARTO')} />
          <BotonTexto testID="reparto-iguales" titulo="A partes iguales"
            onPress={() => {
              const iguales = partesIguales(total, f.filas.length);
              editar((y) => ({ ...y, filas: y.filas.map((q, j) => ({ ...q, importeTexto: textoDe(iguales[j]) })) }));
            }} />
          <View style={[s.tarjeta, { backgroundColor: c.surfacePrimary }]}>
            <View style={s.kv}>
              <Text style={[tipo.subheadline, { color: c.textSecondary }]}>Repartido</Text>
              <Text testID="reparto-repartido" style={[tipo.subheadline, { color: c.textPrimary }]}>{formatearEur(res.repartido)}</Text>
            </View>
            <View style={s.kv}>
              <Text style={[tipo.subheadline, { color: c.textSecondary }]}>Falta por repartir</Text>
              <Text testID="reparto-falta" style={[tipo.subheadline, { color: res.excede ? c.criticalText : c.textPrimary, fontWeight: '600' }]}>
                {res.excede ? 'Supera el total' : textoFalta(res)}
              </Text>
            </View>
          </View>
          {sinMargenParaDesconocido(total, f.filas) ? <Aviso testID="reparto-sin-margen" critico texto={TEXTO_REPARTO_SIN_MARGEN} /> : null}
          <Text testID="reparto-texto" style={[tipo.footnote, { color: c.textSecondary }]}>
            {res.sinIndicar && f.filas.some((x) => !x.importeTexto.trim())
              ? `La parte de ${f.filas.filter((x) => !x.importeTexto.trim()).map((x) => x.nombre).join(' y ')} queda sin indicar. No cuenta como tuya ni como suya.`
              : TEXTO_FALTA_SIN_INDICAR}
          </Text>
        </ScrollView>
        {selector === 'REPARTO' ? (
          <SelectorPersona cliente={p.cliente} nuevoId={p.nuevoId} excluir={[...personas.map((x) => x.terceroId!), ...(p.base.terceroId ? [p.base.terceroId] : [])]}
            onCancelar={() => setSelector(null)}
            onElegir={(t) => {
              setSelector(null);
              editar((y) => ({ ...y, filas: [...y.filas, { terceroId: t.id, nombre: t.nombre, importeTexto: '', meDebe: null }] }));
            }} />
        ) : null}
      </KeyboardAvoidingView>
    );
  }

  // ---------------------------------------------------------------- A1/B1 formulario
  const leDebo = (v: RespuestaLeDebo) => editar((y) => (y.pagador.tipo === 'PERSONA' ? { ...y, pagador: { ...y.pagador, leDebo: v } } : y));
  const mia = miParte(total, f);
  // B3 se pregunta en su propia pantalla: aquí no bloquea.
  const faltanAqui = faltan.filter((x) => !(x.startsWith('si ') && x.endsWith(' te debe su parte')));
  const siguiente = () => {
    if (faltanAqui.length > 0) return;
    setPaso(f.modo === 'REPARTIR' && pagueYo ? 'TE_DEBEN' : 'REVISION');
  };
  return (
    <View style={{ flex: 1, backgroundColor: c.background }}>
      <CabeceraTarea titulo="Nuevo gasto" izquierda={<BotonTexto testID="compartido-cancelar" titulo="Cancelar" onPress={() => p.onCerrar(false)} />} />
      <ScrollView testID="compartido-form" keyboardShouldPersistTaps="handled" contentContainerStyle={[s.form, { paddingBottom: inset.bottom + espacio.xxl }]}>
        {resumenComun}
        <Campo etiqueta="¿De quién es este gasto?">
          <View style={s.chips}>
            <OpcionBotonA testID="modo-solo-mio" etiqueta="Solo mío" seleccionado={f.modo === 'SOLO_MIO'} onPress={() => editar((y) => ({ ...y, modo: 'SOLO_MIO' }))} />
            <OpcionBotonA testID="modo-repartir" etiqueta="Repartir" seleccionado={f.modo === 'REPARTIR'}
              onPress={() => { editar((y) => ({ ...y, modo: 'REPARTIR' })); setPaso('REPARTO'); }} />
          </View>
          {f.modo === 'REPARTIR' ? (
            <Pressable testID="modo-repartir-resumen" accessibilityRole="button" onPress={() => setPaso('REPARTO')} style={[s.fila, { backgroundColor: c.surfacePrimary }]}>
              <Text style={[tipo.body, { color: c.textPrimary, flex: 1 }]}>{resumenFila(f.filas)}</Text>
              <Text style={[tipo.body, { color: c.textSecondary }]}>›</Text>
            </Pressable>
          ) : null}
        </Campo>
        <Campo etiqueta="Pagado con">
          {cuentas.fase === 'CARGANDO' ? <EstadoDato estado="CARGANDO" /> : null}
          {cuentas.fase === 'ERROR' ? (
            <Pressable testID="compartido-cuentas-error" accessibilityRole="button" onPress={() => void cargarCuentas()}>
              <EstadoDato estado="ERROR_CARGA" detalle="Tocar para reintentar" />
            </Pressable>
          ) : null}
          <View style={s.chips}>
            {cuentas.fase === 'OK'
              ? cuentas.lista.map((x) => (
                  <OpcionBotonA key={x.cuenta_id} testID={`compartido-cuenta-${x.cuenta_id}`} etiqueta={x.nombre} seleccionado={f.pagador.tipo === 'CUENTA' && f.pagador.cuentaId === x.cuenta_id}
                    onPress={() => editar((y) => ({ ...y, pagador: { tipo: 'CUENTA', cuentaId: x.cuenta_id } }))} />
                ))
              : null}
            <OpcionBotonA testID="pagado-otra-persona" etiqueta={TEXTO_OTRA_PERSONA} seleccionado={f.pagador.tipo === 'PERSONA'}
              onPress={() => editar((y) => (y.pagador.tipo === 'PERSONA' ? y : { ...y, pagador: { tipo: 'PERSONA', terceroId: null, nombre: null, leDebo: null }, filas: y.filas.map((q) => ({ ...q, meDebe: null })) }))} />
          </View>
        </Campo>
        {f.pagador.tipo === 'PERSONA' ? (
          <>
            <Campo etiqueta="¿Quién lo pagó?">
              <Pressable testID="pagador-persona" accessibilityRole="button" onPress={() => setSelector('PAGADOR')} style={[s.fila, { backgroundColor: c.surfacePrimary }]}>
                {f.pagador.nombre ? <Inicial nombre={f.pagador.nombre} /> : null}
                <Text style={[tipo.body, { color: f.pagador.nombre ? c.textPrimary : c.textSecondary, flex: 1 }]}>{f.pagador.nombre ?? 'Elige quién lo pagó'}</Text>
                <Text style={[tipo.body, { color: c.textSecondary }]}>›</Text>
              </Pressable>
              <Text testID="pagador-no-sale-dinero" style={[tipo.footnote, { color: c.textSecondary }]}>{`${TEXTO_NO_SALE_DINERO} ni se crea un movimiento.`}</Text>
            </Campo>
            {f.pagador.nombre ? (
              <Campo etiqueta={`¿Le debes este dinero a ${f.pagador.nombre}?`}>
                <View style={s.chips}>
                  <OpcionBotonA testID="le-debo-si" etiqueta={mia ? `Sí, le debo ${formatearEur(mia)}` : 'Sí, le debo mi parte'} seleccionado={f.pagador.leDebo === 'SI'} onPress={() => leDebo('SI')} />
                  <OpcionBotonA testID="le-debo-no" etiqueta="No" seleccionado={f.pagador.leDebo === 'NO'} onPress={() => leDebo('NO')} />
                  <OpcionBotonA testID="le-debo-no-lo-se" etiqueta="No lo sé" seleccionado={f.pagador.leDebo === 'NO_LO_SE'} onPress={() => leDebo('NO_LO_SE')} />
                </View>
                {f.pagador.leDebo === 'NO_LO_SE' ? <Text testID="le-debo-no-lo-se-texto" style={[tipo.footnote, { color: c.textSecondary }]}>{TEXTO_NO_LO_SE}</Text> : null}
                {f.pagador.leDebo === 'NO' ? <Text testID="le-debo-no-texto" style={[tipo.footnote, { color: c.textSecondary }]}>Pagar por otro no crea deudas por sí solo.</Text> : null}
              </Campo>
            ) : null}
          </>
        ) : null}
        {avisos}
        {textoFaltan(faltanAqui)}
        <BotonPrimario testID="compartido-revisar" titulo="Revisar" deshabilitado={faltanAqui.length > 0} onPress={siguiente} />
      </ScrollView>
      {selector === 'PAGADOR' ? (
        <SelectorPersona cliente={p.cliente} nuevoId={p.nuevoId} titulo="¿Quién lo pagó?" excluir={p.base.terceroId ? [p.base.terceroId] : []}
          onCancelar={() => setSelector(null)}
          onElegir={(t) => {
            setSelector(null);
            editar((y) => ({ ...y, pagador: { tipo: 'PERSONA', terceroId: t.id, nombre: t.nombre, leDebo: null } }));
          }} />
      ) : null}
    </View>
  );
}

/**
 * UX-1 M-09: acceso a «Pendiente con X» desde el éxito. Con lo pendiente leído (OP-20) se ve el resumen compacto;
 * mientras carga, sin posiciones o con error de lectura, el enlace de siempre: el acceso nunca se pierde y conserva
 * el testID `compartido-ver-pendiente-<tid>` (CORR-01: la persona es la del servidor).
 */
function AccesoPendiente(p: { cliente: ClienteApi; terceroId: string; nombre: string; onAbrir: () => void }) {
  const [compacto, setCompacto] = useState(false);
  return (
    <>
      <PendienteCompacto cliente={p.cliente} terceroId={p.terceroId} nombre={p.nombre} onAbrir={p.onAbrir}
        testID={`compartido-ver-pendiente-${p.terceroId}`} onVisible={setCompacto} />
      {compacto ? null : <BotonTexto testID={`compartido-ver-pendiente-${p.terceroId}`} titulo={`Pendiente con ${p.nombre}`} onPress={p.onAbrir} />}
    </>
  );
}
