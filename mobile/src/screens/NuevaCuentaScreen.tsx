// ============================================================
// GAPTO MOBILE 2027
// Fichero: NuevaCuentaScreen.tsx
// Ruta: mobile/src/screens/NuevaCuentaScreen.tsx
// Descripción: F06 0912N · UX-4 Cuentas · «Nueva cuenta» (O1; lámina CUE v0.7 K2, K4 y K5; CONTRATO_F06-UX4_CUENTAS_v0.8 §2). Tipo (cuatro, ninguno marcado al entrar; «Tarjeta de crédito» = CREDITO), banco con el buscador de bancos de siempre («+ Crear banco» lo marca ENTIDAD_FINANCIERA; Efectivo no lo pide), nombre, de quién es (solo tuya o compartida, suma 100 %), saldo de partida con su fecha (Hoy · Ayer · Otra fecha, ninguna marcada; vacío = desconocido, nunca 0) y «Podrá» con la propuesta del tipo editable antes de crear. Lo que falta, en «Falta: …» bajo «Crear cuenta». La intención se conserva mientras el contenido no cambie (reintento = replay del servidor). Sin «Cerrar cuenta», «Ajustar saldo» ni «Deshacer ajuste». NO expuesta: solo se abre desde CuentasCapacidadesScreen con la prop `altaCuentas`, que App no pasa (mandato 0912N «Exponer nada»).
// Versión: 0.1.0 (F06 0912N, rama ta-cuentas-o1o3)
// Versión: 0.2.0 (F06 1221 PIES-FIJOS-17bf, punto 2): «Crear cuenta» pasa a un pie fijo (`PieFijo` de components/FichaPestanas) con «Falta: …» dentro del pie; mismos testID (`cuenta-crear`, `cuenta-nueva-faltas`), mismas reglas y mismo payload; el contenido deja de margen el alto medido del pie. Sin pestañas (alta lineal, lámina 17be).
// Versión: 0.3.0 (F06 1221 BOTON-A · decisiones 17bn y 17bo): los selectores de opciones de formulario usan el botón de opción A (`OpcionesBotonA`/`OpcionBotonA`); etiquetas «parcial» solo con color donde aplica.
// Versión: 0.4.0 (F06 1221 PEST-4 · decisión 17bp-a): el alta usa el formato de la ficha con pestañas Datos · Podrá (`SelectorPestanas`, base `cuenta-nueva-pestana`); «Podrá» (`cuenta-podra`) pasa a su pestaña; el pie «Crear cuenta» solo en Datos; sin Historial (solo en la ficha de una cuenta ya creada) y sin «Condiciones» (F07). Mismos testID, reglas y payload; el borrador es UNO y se conserva al cambiar de pestaña.
// ============================================================

import React, { useEffect, useRef, useState } from 'react';
import { Pressable, ScrollView, StyleSheet, Switch, Text, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import type { ClienteApi, Tercero } from '../api/cliente';
import type { ClienteContratos } from '../api/contratos';
import type { ClienteCuentas, FichaCuenta, OpcionesAlta } from '../api/cuentas';
import { BotonPrimario, BotonTexto, Chip, EstadoDato } from '../components/Basicos';
import { OpcionesBotonA } from '../components/OpcionesBotonA';
import { CampoFecha } from '../components/CampoFecha';
import { PieFijo, SelectorPestanas, usarAltoPie } from '../components/FichaPestanas';
import { usarCambiosSinGuardar } from '../components/CambiosSinGuardar';
import { AvisoCaja, CabeceraTarea, Caja, Campo, CampoSelector, CampoTexto, estilosFormulario as ef, RotuloGrupo } from '../components/Formulario';
import { SelectorTercero } from '../components/SelectorTercero';
import {
  alternarCapacidad, borradorInicial, BorradorCuenta, CAPACIDADES_ALTA, capacidadesConfirmadas, elegirTipo, faltas, formatearSaldoAlTeclear,
  opcionDe, partesSoloTuya, payloadAlta, TEXTO_INDETERMINADO, TEXTO_PODRA, TEXTO_REPARTO, TEXTO_SALDO_VACIO, TEXTO_SIN_PERSONAS, textoFaltas,
  textoRechazo, TIPOS,
} from '../domain/cuentas_alta';
import { ayer, ddmmaaaaAIso, isoLocal } from '../domain/fechas';
import { mostrarPieCrearCuenta, type PestanaAlta, PESTANAS_ALTA_CUENTA } from '../domain/fichaCuenta';
import { useEscala, useTema } from '../theme/tema';
import { espacio } from '../theme/tokens';

const TEXTO_PODRA_SIN_TIPO = 'Elige primero el tipo de cuenta en Datos: «Podrá» se propone según el tipo.';

type Carga = { fase: 'CARGANDO' } | { fase: 'ERROR' } | { fase: 'OK'; datos: OpcionesAlta };
type ModoFecha = 'HOY' | 'AYER' | 'OTRA' | null;

export function NuevaCuentaScreen(p: {
  cuentas: ClienteCuentas;
  cliente: ClienteApi;
  contratos: ClienteContratos;
  nuevoId: () => string;
  ahora: () => Date;
  onCerrar: (creada: FichaCuenta | null) => void;
}) {
  const { tipo } = useEscala();
  const { c } = useTema();
  const inset = useSafeAreaInsets();
  const hoyIso = isoLocal(p.ahora());
  const ayerIso = isoLocal(ayer(p.ahora()));
  const [carga, setCarga] = useState<Carga>({ fase: 'CARGANDO' });
  const [b, setB] = useState<BorradorCuenta>(borradorInicial);
  const [modoFecha, setModoFecha] = useState<ModoFecha>(null);
  const [textoFecha, setTextoFecha] = useState<string | null>(null);
  const [selectorBanco, setSelectorBanco] = useState(false);
  const [aviso, setAviso] = useState<AvisoCaja>(null);
  const [ocupado, setOcupado] = useState(false);
  const [creada, setCreada] = useState<FichaCuenta | null>(null);
  const [pest, setPest] = useState<PestanaAlta>('DATOS');
  const intencion = useRef<{ id: string; huella: string } | null>(null);
  const pie = usarAltoPie();
  // El borrador de partida se fija al cargar las opciones (con «Tú» al 100 %): solo cuenta lo que el usuario cambie después.
  const salida = usarCambiosSinGuardar(carga.fase === 'OK' && creada === null, b, undefined, 'esta cuenta');

  const cargar = async () => {
    setCarga({ fase: 'CARGANDO' });
    const r = await p.cuentas.opcionesAlta();
    if (r.tipo !== 'OK') return setCarga({ fase: 'ERROR' });
    setCarga({ fase: 'OK', datos: r.datos });
    const yo = r.datos.actores.find((a) => a.yo);
    if (yo) setB((x) => (x.partes.length ? x : { ...x, partes: partesSoloTuya(yo) }));
  };
  useEffect(() => {
    void cargar();
  }, []);

  const marcarBanco = async (t: Tercero): Promise<boolean> => {
    const r = await p.contratos.anadirRoles(t.id, { intencion_id: p.nuevoId(), row_version_esperada: t.row_version, anadir: ['ENTIDAD_FINANCIERA'] });
    return r.tipo === 'OK';
  };

  if (selectorBanco) {
    return (
      <SelectorTercero cliente={p.cliente} nuevoId={p.nuevoId} titulo="Banco" seleccionadoId={b.banco?.tercero_id ?? null}
        soloBancos={{ marcar: marcarBanco }} onCerrar={() => setSelectorBanco(false)}
        onElegir={(t) => { setB({ ...b, banco: t ? { tercero_id: t.id, nombre: t.nombre } : null }); setSelectorBanco(false); }} />
    );
  }

  if (carga.fase !== 'OK') {
    return (
      <View style={[s.raiz, { backgroundColor: c.background, paddingTop: inset.top }]}>
        <CabeceraTarea titulo="Nueva cuenta" onCancelar={() => p.onCerrar(null)} testIDCancelar="cuenta-nueva-cancelar" />
        {carga.fase === 'ERROR'
          ? <View style={ef.cuerpo}><EstadoDato testID="cuenta-nueva-error" estado="ERROR_CARGA" detalle="No se han podido cargar los datos." /><BotonTexto titulo="Reintentar" testID="cuenta-nueva-reintentar" onPress={() => void cargar()} /></View>
          : <EstadoDato testID="cuenta-nueva-cargando" estado="CARGANDO" />}
      </View>
    );
  }

  const op = carga.datos;
  const opcion = opcionDe(op.tipos, b.tipo);
  const falta = faltas(b, op.tipos, hoyIso);
  const yo = op.actores.find((a) => a.yo) ?? null;
  const otros = op.actores.filter((a) => !a.yo && !b.partes.some((x) => x.actor_id === a.actor_id));
  const confirmadas = capacidadesConfirmadas(b, op.tipos);

  const elegirFecha = (m: ModoFecha) => {
    setModoFecha(m);
    if (m === 'HOY') setB({ ...b, fechaIso: hoyIso });
    else if (m === 'AYER') setB({ ...b, fechaIso: ayerIso });
    else setB({ ...b, fechaIso: textoFecha ? ddmmaaaaAIso(textoFecha) : null });
  };

  const crear = async () => {
    if (ocupado || falta.length) return;
    const cuerpo = payloadAlta(b, op.tipos, '');
    const huella = JSON.stringify(cuerpo);
    if (!intencion.current || intencion.current.huella !== huella) intencion.current = { id: p.nuevoId(), huella };
    setOcupado(true);
    setAviso(null);
    const r = await p.cuentas.altaCuenta({ ...cuerpo, intencion_id: intencion.current.id });
    setOcupado(false);
    if (r.tipo === 'OK') return setCreada(r.datos.cuenta);
    setAviso({ tipo: 'AVISO', texto: r.tipo === 'RECHAZADO' ? textoRechazo(r.codigo, r.mensaje) : TEXTO_INDETERMINADO });
  };

  if (creada) {
    return (
      <View style={[s.raiz, { backgroundColor: c.background, paddingTop: inset.top }]}>
        <CabeceraTarea titulo="Nueva cuenta" onCancelar={() => p.onCerrar(creada)} testIDCancelar="cuenta-nueva-cerrar" />
        <View style={ef.cuerpo}>
          <Text testID="cuenta-nueva-hecho" accessibilityRole="alert" style={[tipo.body, { color: c.textPrimary }]}>{`Cuenta «${creada.nombre}» creada.`}</Text>
          <BotonPrimario titulo="Hecho" testID="cuenta-nueva-hecho-ok" onPress={() => p.onCerrar(creada)} />
        </View>
      </View>
    );
  }

  return (
    <View style={[s.raiz, { backgroundColor: c.background, paddingTop: inset.top }]}>
      <CabeceraTarea titulo="Nueva cuenta" onCancelar={() => salida.salir(() => p.onCerrar(null))} testIDCancelar="cuenta-nueva-cancelar" />
      {/* 17bp-a: el alta con el formato de la ficha: Datos · Podrá (sin Historial; «Condiciones» es de F07). */}
      <SelectorPestanas<PestanaAlta> testIDBase="cuenta-nueva-pestana" etiquetaGrupo="Secciones de la cuenta" opciones={PESTANAS_ALTA_CUENTA} valor={pest} onCambiar={setPest} />
      <ScrollView testID="cuenta-nueva" contentContainerStyle={[ef.cuerpo, { paddingBottom: mostrarPieCrearCuenta(pest) ? Math.max(pie.alto, espacio.xl) : inset.bottom + espacio.xxl }]} keyboardShouldPersistTaps="handled">
        {pest === 'DATOS' ? (<>
        <RotuloGrupo texto="Tipo" />
        {TIPOS.map((t) => (
          <Pressable key={t.tipo} testID={`cuenta-tipo-${t.tipo}`} accessibilityRole="radio" accessibilityState={{ selected: b.tipo === t.tipo }}
            accessibilityLabel={`${t.titulo}. ${t.detalle}`} onPress={() => setB(elegirTipo(b, t.tipo))}
            style={[s.fila, { borderColor: c.borderStandard, backgroundColor: c.surfacePrimary }]}>
            <View style={{ flex: 1 }}>
              <Text style={[tipo.body, { color: c.textPrimary }]}>{t.titulo}</Text>
              <Text style={[tipo.footnote, { color: c.textSecondary }]}>{t.detalle}</Text>
            </View>
            {b.tipo === t.tipo ? <Text style={[tipo.body, { color: c.accentText }]}>✓</Text> : null}
          </Pressable>
        ))}

        {opcion && opcion.banco === 'OBLIGATORIO' ? (
          <Campo etiqueta="Banco">
            <CampoSelector testID="cuenta-banco" etiqueta="Banco" valor={b.banco?.nombre ?? null} marcador="Elige el banco" onPress={() => setSelectorBanco(true)} />
          </Campo>
        ) : null}

        <Campo etiqueta="Nombre">
          <CampoTexto testID="cuenta-nombre" etiqueta="Nombre" valor={b.nombre} maximo={120} marcador="Por ejemplo, Principal" onCambiar={(t) => setB({ ...b, nombre: t })} />
        </Campo>

        <Campo etiqueta="De quién es">
          <OpcionesBotonA<boolean> testIDBase="cuenta-reparto" etiquetaGrupo="De quién es" valor={b.compartida}
            opciones={[{ valor: false, etiqueta: 'Solo tuya' }, { valor: true, etiqueta: 'Compartida' }]}
            onCambiar={(v) => setB({ ...b, compartida: v, partes: v || !yo ? b.partes : partesSoloTuya(yo) })} />
          {b.compartida ? (
            <View testID="cuenta-partes" style={{ gap: espacio.s }}>
              {b.partes.map((x, i) => (
                <View key={x.actor_id} style={s.parte}>
                  <Text style={[tipo.body, { color: c.textPrimary, flex: 1 }]}>{x.nombre}</Text>
                  <View style={{ width: 96 }}>
                    <CampoTexto testID={`cuenta-parte-${x.actor_id}`} etiqueta={`Porcentaje de ${x.nombre}`} valor={x.porcentaje} decimal
                      onCambiar={(t) => setB({ ...b, partes: b.partes.map((y, j) => (j === i ? { ...y, porcentaje: t } : y)) })} />
                  </View>
                  {x.yo ? null : <BotonTexto titulo="Quitar" testID={`cuenta-parte-quitar-${x.actor_id}`} onPress={() => setB({ ...b, partes: b.partes.filter((_, j) => j !== i) })} />}
                </View>
              ))}
              {otros.length ? (
                <View style={ef.chips}>
                  {otros.map((a) => (
                    <Chip key={a.actor_id} testID={`cuenta-anadir-${a.actor_id}`} etiqueta={`+ ${a.nombre}`} seleccionado={false}
                      onPress={() => setB({ ...b, partes: [...b.partes, { actor_id: a.actor_id, nombre: a.nombre, yo: false, porcentaje: '' }] })} />
                  ))}
                </View>
              ) : <Text testID="cuenta-sin-personas" style={[tipo.footnote, { color: c.textSecondary }]}>{TEXTO_SIN_PERSONAS}</Text>}
              <Text style={[tipo.footnote, { color: c.textSecondary }]}>{TEXTO_REPARTO}</Text>
            </View>
          ) : null}
        </Campo>

        <Campo etiqueta="Saldo de partida" opcional>
          <View style={s.parte}>
            {/* El teclado decimal no tiene «−»: el signo se pone con su botón (K4: −120,00 €). */}
            <Chip testID="cuenta-saldo-signo" etiqueta="−" accesibilidad="Saldo en negativo" seleccionado={b.saldo.startsWith('−')}
              onPress={() => setB({ ...b, saldo: b.saldo.startsWith('−') ? b.saldo.slice(1) : `−${b.saldo}` })} />
            <View style={{ flex: 1 }}>
              <CampoTexto testID="cuenta-saldo" etiqueta="Saldo de partida" valor={b.saldo} decimal marcador="Sin indicar"
                onCambiar={(t) => setB({ ...b, saldo: formatearSaldoAlTeclear(t, b.saldo) })} />
            </View>
          </View>
          <Text style={[tipo.footnote, { color: c.textSecondary }]}>{TEXTO_SALDO_VACIO}</Text>
        </Campo>
        <Campo etiqueta="A fecha de" opcional>
          <CampoFecha testID="cuenta-fecha" etiqueta="Fecha del saldo, día barra mes barra año" hoyIso={hoyIso} max={hoyIso}
            texto={modoFecha === 'OTRA' ? textoFecha ?? '' : null}
            onTexto={(t) => { setTextoFecha(t); setModoFecha('OTRA'); setB({ ...b, fechaIso: ddmmaaaaAIso(t) }); }}
            opciones={[
              { testID: 'cuenta-fecha-hoy', etiqueta: 'Hoy', seleccionado: modoFecha === 'HOY', onPress: () => elegirFecha('HOY') },
              { testID: 'cuenta-fecha-ayer', etiqueta: 'Ayer', seleccionado: modoFecha === 'AYER', onPress: () => elegirFecha('AYER') },
              { testID: 'cuenta-fecha-otra', etiqueta: 'Otra fecha', seleccionado: modoFecha === 'OTRA', onPress: () => elegirFecha('OTRA') },
            ]} />
        </Campo>
        </>) : null}

        {pest === 'PODRA' && !opcion ? <Text testID="cuenta-podra-sin-tipo" style={[tipo.footnote, { color: c.textSecondary }]}>{TEXTO_PODRA_SIN_TIPO}</Text> : null}
        {pest === 'PODRA' && opcion ? (
          <View testID="cuenta-podra">
            <RotuloGrupo texto="Podrá" />
            {CAPACIDADES_ALTA.map((k) => (
              <View key={k.codigo} style={[s.fila, { borderColor: c.borderStandard, backgroundColor: c.surfacePrimary }]}>
                <Text style={[tipo.body, { color: c.textPrimary, flex: 1 }]}>{k.titulo}</Text>
                <Switch testID={`cuenta-podra-${k.codigo}`} accessibilityLabel={k.titulo} value={confirmadas.includes(k.codigo)}
                  onValueChange={() => setB(alternarCapacidad(b, op.tipos, k.codigo))} />
              </View>
            ))}
            <Text style={[tipo.footnote, { color: c.textSecondary }]}>{TEXTO_PODRA}</Text>
          </View>
        ) : null}

        {aviso && pest === 'DATOS' ? <Caja aviso={aviso} testID="cuenta-nueva-aviso" /> : null}
      </ScrollView>
      {/* 17bf punto 2: «Crear cuenta» en pie fijo; lo que falta, dentro del pie. */}
      {mostrarPieCrearCuenta(pest) ? (
        <PieFijo testID="cuenta-nueva-pie" testIDBoton="cuenta-crear" titulo="Crear cuenta" cargando={ocupado} deshabilitado={falta.length > 0}
          ayuda={textoFaltas(falta) ?? undefined} onLayout={pie.onLayout} onPress={() => void crear()}
          textoFalta={textoFaltas(falta)} testIDFalta="cuenta-nueva-faltas" />
      ) : null}
      {salida.hojaDescartar}
    </View>
  );
}

const s = StyleSheet.create({
  raiz: { flex: 1 },
  fila: { flexDirection: 'row', alignItems: 'center', gap: espacio.s, padding: espacio.m, borderWidth: StyleSheet.hairlineWidth, borderRadius: 10 },
  parte: { flexDirection: 'row', alignItems: 'center', gap: espacio.s },
});
