// ============================================================
// GAPTO MOBILE 2027
// Fichero: PropiedadEditarScreen.tsx
// Ruta: mobile/src/screens/PropiedadEditarScreen.tsx
// Descripción: FICHA «Editar propiedad» con pestañas Datos · Titularidad · Valor · Contratos (17bf, lámina 17be v0.1 bloque PROPIEDAD, SHA-256 787816be…b548; fusiona Editar datos, Titularidad, Revisar valor, Histórico de valoraciones y la entrada a Contratos). Datos = Editar datos de una propiedad (F06-01 B1 · C-PROP-02; lámina F06-01 v0.1 D3 Editar datos y D4 Conflicto) con «Guardar» en pie fijo SOLO en esta pestaña (ya no hay «Guardar» en la cabecera ni al final). Titularidad y Valor guardan solos, con su propia pantalla y su «Guardar nuevo reparto» / «Guardar valoración» como hasta ahora (CambioTitularidadScreen y ValoracionFormScreen, encima de la ficha). `row_version` compartida: cada guardado parcial devuelve la vista con la versión nueva (servicio.py: subir_version + _vista) y la ficha la toma (`vistaMasReciente`) sin tocar lo tecleado en Datos; VERSION_DESFASADA → «No se ha guardado» con «Recargar», que avisa antes de perder los cambios conservados. Cambiar de pestaña conserva los cambios de Datos y los señala (punto ámbar en «Datos» y nota «Ir a Datos»); «¿Descartar cambios?» solo al salir (Cancelar y atrás de Android). Una propiedad nueva no tiene selector (el alta es PropiedadAltaScreen). Corrige nombre, tipo, fecha de adquisición, superficies, habitaciones, baños, garaje, trastero y referencia catastral; la titularidad y el valor tienen su propia pantalla. Solo se envían los campos cambiados (omitido = no cambia; vacío = borrar el dato, null). Con la `row_version` que se vio: si otra sesión cambió la propiedad, D4 «No se ha guardado» con «Recargar», sin mezclar cambios ni sobrescribir en silencio. También exporta `ConflictoPropiedad`, que reutilizan la titularidad y las valoraciones.
// Versión: 0.1.0 (F06 Lote 12 · B1 Propiedad, N1)
// Versión: 0.1.1 (ADENDA_13 C; AJ-SET-APA-04): `tipo`/`importe`/`escalarTexto` se leen con useEscala() (escala del proveedor, no global); migración mecánica, sin cambio de tamaños.
// Versión: 0.2.0 (F06 1220 PROP · decisión 17bf): ficha con pestañas y pie fijo «Guardar» solo en Datos; se quita el «Guardar» de la cabecera. `ConflictoPropiedad` admite `aviso` (cambios que se perderían al recargar).
// Versión: 0.3.0 (F06 1221 CLI-17BU · decisión 17bu-5): el aviso al descartar cambios sin guardar pasa al formato de Nuevo gasto («¿Descartar los cambios de esta propiedad? Los datos introducidos se perderán.», «Seguir aquí» / «Salir») al principio del contenido (`usarCambiosSinGuardar` con `enLinea` 'CLASICOS' y `panelEnLinea`; mismos testID `descartar-cambios`, `-seguir`, `-descartar`); sin cambiar reglas de guardado.
// ============================================================

import React, { useEffect, useRef, useState } from 'react';
import { BackHandler, ScrollView, StyleSheet, Text, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import type { ClienteApi } from '../api/cliente';
import type { ClientePropiedades, VistaPropiedad } from '../api/propiedades';
import { BotonPrimario, EstadoDato } from '../components/Basicos';
import { usarAvisoArriba, usarCambiosSinGuardar } from '../components/CambiosSinGuardar';
import { AvisoCaja, CabeceraTarea, Caja, estilosFormulario as ef, FilaLista, Tarjeta } from '../components/Formulario';
import { NotaSinGuardar, PieFijo, SelectorPestanas, usarAltoPie } from '../components/FichaPestanas';
import {
  hayCambiosDatos, hayPestanas, mostrarNotaSinGuardar, mostrarPieGuardar, mostrarPuntoDatos, pestanaEfectiva, PESTANAS_PROPIEDAD, type PestanaPropiedad,
  TEXTO_GUARDADO_DATOS, TEXTO_RECARGAR_PIERDE_DATOS, TEXTO_SIN_GUARDAR_DATOS, vistaMasReciente,
} from '../domain/fichaPropiedad';
import { formatearEur } from '../domain/importe';
import { diaMesAnioIso } from '../domain/fechas';
import { cambiosDatos, detalleValoracion, faltaDatos, FormDatos, formDatosDe, TEXTO_INDETERMINADO_PROP, TEXTOS_ERROR_B1, textoErrorB1 } from '../domain/propiedad';
import { useEscala, useTema } from '../theme/tema';
import { espacio } from '../theme/tokens';
import { CamposDatos } from './PropiedadAltaScreen';
import { CuerpoTitularidad, CambioTitularidadScreen } from './PropiedadTitularidadScreen';
import { CuerpoHistorico, ValoracionFormScreen } from './PropiedadValorScreen';

type Sub = 'REPARTO' | 'VALORACION' | 'CONTRATOS';

export function PropiedadEditarScreen(p: {
  propiedades: ClientePropiedades;
  /** Para el selector de personas del nuevo reparto (Titularidad). */
  cliente: ClienteApi;
  vista: VistaPropiedad;
  nuevoId: () => string;
  /** Fecha civil del dispositivo para la valoración (Valor). */
  ahora: () => Date;
  /** Cierra la ficha. `actualizada` = la última vista guardada si hubo algún guardado; `null` si no cambió nada. */
  onCerrar: (actualizada: VistaPropiedad | null) => void;
  /** Cada guardado (Datos, titularidad o valoración) avisa con la vista nueva del servidor, sin cerrar la ficha. */
  onActualizada?: (actualizada: VistaPropiedad) => void;
  /** Pestaña con la que se abre (por defecto, Datos). */
  pestanaInicial?: PestanaPropiedad;
  /** Contenido de la pestaña «Contratos» (el flujo de contratos de la propiedad); recibe la salida a la ficha. */
  renderContratos?: (salir: () => void) => React.ReactNode;
  /** Propiedad sin guardar: solo Datos, sin selector (el alta es PropiedadAltaScreen; esta ficha siempre recibe una guardada). */
  esNueva?: boolean;
}) {
  const { tipo } = useEscala();
  const { c } = useTema();
  const inset = useSafeAreaInsets();
  const [vista, setVista] = useState<VistaPropiedad>(p.vista);
  const [f, setF] = useState<FormDatos>(() => formDatosDe(p.vista));
  const [masDatos, setMasDatos] = useState(true);
  const [pestana, setPestana] = useState<PestanaPropiedad>(p.pestanaInicial ?? 'DATOS');
  const [sub, setSub] = useState<Sub | null>(null);
  const [aviso, setAviso] = useState<AvisoCaja>(null);
  const [conflicto, setConflicto] = useState(false);
  const [ocupado, setOcupado] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const huboCambio = useRef<VistaPropiedad | null>(null);
  const id = useRef<string>('');
  if (id.current === '') id.current = p.nuevoId();       // una intención por intento; se renueva tras cada guardado
  const pie = usarAltoPie();
  const esNueva = p.esNueva === true;
  const pest = pestanaEfectiva(pestana, esNueva);
  const faltas = faltaDatos(f);
  const cambios = faltas.length === 0 ? cambiosDatos(vista, f) : {};
  const sinCambios = Object.keys(cambios).length === 0;
  const hay = hayCambiosDatos(vista, f);
  // La señal se publica como `{ hay }` (no el formulario): tras guardar Datos el formulario base cambia y no debe contar como «sin guardar».
  const salida = usarCambiosSinGuardar(true, { hay }, undefined, 'los cambios de esta propiedad', 'CLASICOS');
  const refArriba = usarAvisoArriba(salida.preguntando);
  const cerrar = () => salida.salir(() => p.onCerrar(huboCambio.current));
  const cerrarRef = useRef(cerrar);
  cerrarRef.current = cerrar;
  // Atrás de Android: con cambios sin guardar en cualquier pestaña pregunta «¿Descartar cambios?»; sin cambios cierra.
  useEffect(() => {
    const suscripcion = BackHandler.addEventListener('hardwareBackPress', () => {
      if (sub !== null) return true;                                  // las pantallas de encima (reparto, valoración, contratos) se cierran con su Cancelar
      cerrarRef.current();
      return true;
    });
    return () => suscripcion.remove();
  }, [sub]);

  /** Un guardado parcial devolvió la vista con la versión nueva: la ficha se queda con la más reciente; lo tecleado en Datos no se toca. */
  const tomarVista = (nueva: VistaPropiedad) => {
    huboCambio.current = nueva;
    setVista((v) => vistaMasReciente(v, nueva));
    p.onActualizada?.(nueva);
  };

  const guardar = async () => {
    if (ocupado || faltas.length > 0 || sinCambios) return;
    setOcupado(true);
    setAviso(null);
    const r = await p.propiedades.editarPropiedad(vista.id, { intencion_id: id.current, row_version_esperada: vista.row_version, ...cambios });
    setOcupado(false);
    if (r.tipo === 'OK') {
      tomarVista(r.datos.propiedad);
      setF(formDatosDe(r.datos.propiedad));
      id.current = p.nuevoId();
      return setAviso({ tipo: 'OK', texto: TEXTO_GUARDADO_DATOS });
    }
    if (r.tipo === 'INDETERMINADO') return setAviso({ tipo: 'AVISO', texto: TEXTO_INDETERMINADO_PROP });
    if (r.codigo === 'VERSION_DESFASADA') return setConflicto(true);
    setAviso({ tipo: 'AVISO', texto: textoErrorB1(r.codigo, r.mensaje) });
  };

  /** Relee la propiedad. `reiniciarDatos`: Datos vuelve a lo del servidor (se pierden los cambios); si no, lo tecleado se conserva. */
  const recargar = async (reiniciarDatos: boolean) => {
    const r = await p.propiedades.leerPropiedad(vista.id);
    if (r.tipo !== 'OK') return setError('No se pudo recargar. Inténtalo de nuevo.');
    setError(null);
    setVista((v) => vistaMasReciente(v, r.datos.propiedad));
    if (reiniciarDatos) {
      setF(formDatosDe(r.datos.propiedad));
      id.current = p.nuevoId();
    }
    setConflicto(false);
    setSub(null);
    setAviso(null);
  };

  if (conflicto)
    return (
      <ConflictoPropiedad titulo="Editar propiedad" aviso={hay ? TEXTO_RECARGAR_PIERDE_DATOS : undefined} error={error}
        onCancelar={() => setConflicto(false)} onRecargar={() => void recargar(true)} />
    );

  if (sub === 'REPARTO')
    return (
      <CambioTitularidadScreen cliente={p.cliente} propiedades={p.propiedades} vista={vista} nuevoId={p.nuevoId}
        onCerrar={(a) => { if (a) tomarVista(a); setSub(null); }} onRecargar={() => void recargar(false)} />
    );
  if (sub === 'VALORACION')
    return (
      <ValoracionFormScreen propiedades={p.propiedades} vista={vista} nuevoId={p.nuevoId} ahora={p.ahora}
        onCerrar={(a) => { if (a) tomarVista(a); setSub(null); }} onRecargar={() => void recargar(false)} />
    );
  if (sub === 'CONTRATOS' && p.renderContratos) return <View style={{ flex: 1 }}>{p.renderContratos(() => setSub(null))}</View>;

  const pieVisible = mostrarPieGuardar(pest, conflicto);
  const irADatos = () => setPestana('DATOS');
  const ultimo = vista.valor_estimado;

  return (
    <View testID="prop-editar" style={[StyleSheet.absoluteFill, { backgroundColor: c.background }]}>
      <CabeceraTarea titulo={vista.nombre} testIDCancelar="prop-editar-cancelar" onCancelar={cerrar} />
      {hayPestanas(esNueva) ? (
        <SelectorPestanas<PestanaPropiedad> testIDBase="prop-pestana" etiquetaGrupo="Secciones de la propiedad" opciones={PESTANAS_PROPIEDAD} valor={pest}
          onCambiar={setPestana} punto={mostrarPuntoDatos(hay, pest)} textoPunto="Datos: cambios sin guardar" />
      ) : null}
      <ScrollView ref={refArriba} contentContainerStyle={[ef.cuerpo, { paddingBottom: pieVisible ? Math.max(pie.alto, espacio.xl) : inset.bottom + espacio.xxl }]} keyboardShouldPersistTaps="handled">
        {salida.panelEnLinea}
        {aviso ? <Caja testID={aviso.tipo === 'OK' ? 'prop-editar-aviso-ok' : 'prop-editar-aviso'} aviso={aviso} /> : null}
        {mostrarNotaSinGuardar(hay, pest) ? <NotaSinGuardar testID="prop-sin-guardar" texto={TEXTO_SIN_GUARDAR_DATOS} irA="Ir a Datos" onIr={irADatos} /> : null}

        {pest === 'DATOS' ? (
          <>
            <CamposDatos f={f} onCambiar={setF} masDatos={masDatos} onMasDatos={() => setMasDatos(!masDatos)} prefijo="prop-editar" edicion />
            <Text style={[tipo.footnote, { color: c.textSecondary }]}>La titularidad y el valor tienen su pestaña.</Text>
            {faltas.length > 0 ? <Text testID="prop-editar-falta" style={[tipo.footnote, { color: c.textSecondary }]}>{`Falta: ${faltas.join(', ')}`}</Text> : null}
          </>
        ) : null}

        {pest === 'TITULARIDAD' ? <CuerpoTitularidad vista={vista} onCambiar={() => setSub('REPARTO')} /> : null}

        {pest === 'VALOR' ? (
          <>
            <View testID="prop-valor-estimado-pestana" style={{ gap: 2 }}>
              <Text style={[tipo.footnote, { color: c.textSecondary }]}>Valor estimado</Text>
              {ultimo ? (
                <>
                  <Text style={[tipo.titleMedium, { color: c.textPrimary }]}>{formatearEur(ultimo.valor_total)}</Text>
                  <Text style={[tipo.caption, { color: c.textSecondary }]}>{detalleValoracion(ultimo, diaMesAnioIso)}</Text>
                </>
              ) : (
                <EstadoDato estado="NO_DISPONIBLE" />
              )}
            </View>
            <CuerpoHistorico vista={vista} onNueva={() => setSub('VALORACION')} />
          </>
        ) : null}

        {pest === 'CONTRATOS' ? (
          <>
            <Text style={[tipo.footnote, { color: c.textSecondary }]}>Los contratos de alquiler de esta propiedad, con sus personas, condiciones y servicios.</Text>
            <Tarjeta>
              <FilaLista testID="prop-pestana-contratos-abrir" titulo="Contratos" detalle="Alquileres, personas y servicios" ultima
                onPress={() => (p.renderContratos ? setSub('CONTRATOS') : undefined)} />
            </Tarjeta>
          </>
        ) : null}
      </ScrollView>
      {pieVisible ? (
        <PieFijo testID="prop-editar-pie" testIDBoton="prop-editar-guardar" titulo={ocupado ? 'Guardando…' : 'Guardar'} cargando={ocupado}
          deshabilitado={faltas.length > 0 || sinCambios} ayuda={faltas.length > 0 ? `Falta: ${faltas.join(', ')}` : sinCambios ? 'No has cambiado nada' : undefined}
          onPress={() => void guardar()} onLayout={pie.onLayout} />
      ) : null}
    </View>
  );
}

/** D4 · Conflicto (D-PROP-08): no se ha guardado; recargar para ver la versión actual. `aviso`: lo que se perdería al recargar. */
export function ConflictoPropiedad(p: { titulo: string; onCancelar: () => void; onRecargar: () => void; aviso?: string; error?: string | null }) {
  const { tipo } = useEscala();
  const { c } = useTema();
  const inset = useSafeAreaInsets();
  return (
    <View testID="prop-conflicto" style={[StyleSheet.absoluteFill, { backgroundColor: c.background }]}>
      <CabeceraTarea titulo={p.titulo} testIDCancelar="prop-conflicto-cancelar" onCancelar={p.onCancelar} />
      <ScrollView contentContainerStyle={[ef.cuerpo, { paddingBottom: inset.bottom + espacio.xxl }]}>
        <Text accessibilityRole="header" style={[tipo.titleMedium, { color: c.textPrimary }]}>No se ha guardado</Text>
        <Text testID="prop-conflicto-texto" style={[tipo.body, { color: c.textPrimary }]}>{TEXTOS_ERROR_B1.VERSION_DESFASADA}</Text>
        {p.aviso ? <Text testID="prop-conflicto-aviso" accessibilityRole="alert" style={[tipo.footnote, { color: c.warningText }]}>{p.aviso}</Text> : null}
        {p.error ? <Text testID="prop-conflicto-error" accessibilityRole="alert" style={[tipo.footnote, { color: c.warningText }]}>{p.error}</Text> : null}
        <BotonPrimario testID="prop-conflicto-recargar" titulo="Recargar" onPress={p.onRecargar} />
      </ScrollView>
    </View>
  );
}
