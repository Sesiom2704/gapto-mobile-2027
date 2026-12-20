// ============================================================
// GAPTO MOBILE 2027
// Fichero: ClasificacionesAjustesScreen.tsx
// Ruta: mobile/src/screens/ClasificacionesAjustesScreen.tsx
// Descripción: Ajustes › Terceros › Clasificaciones (F06 0912K; contrato CAT-CLAS v0.1 U-01/U-02/U-08 y v0.2 U-10;
//   lámina v0.6 B1–B6). B1: lista por niveles con migas, filtro Activas / Todas, «+» arriba y carpeta (las
//   clasificaciones no guardan icono, 09j-3); sin «Editar orden». Un nodo con hijas entra en su nivel; dentro, «Ver
//   detalle de «X»». B2: «Nueva clasificación» en hoja con ✕: nombre y ubicación; un nombre repetido entre hermanas
//   activas avisa antes de enviar. B3: ficha con «Editar»: estado y «Ver lo que hay dentro» (sin la lista de terceros,
//   09k-1). B4: «Editar» en hoja con ✕: nombre y ubicación; «Guardar» envía solo lo cambiado en el orden mover →
//   renombrar, con el `row_version` que devolvió la anterior; al primer rechazo se para y dice qué quedó aplicado
//   (U-02, A9); ante INDETERMINADO se para y relee. B5: «Desactivar» en rama (09j-4, 09o-1/D5): con activas dentro, el
//   número es orientativo y el botón es «Desactivar también todas sus clasificaciones activas» (modo RAMA); sin ellas,
//   «Desactivar» (modo SOLO, el de por defecto); solo ese botón y ✕. B6: «Reactivar» solo esta (sin cascada), con la
//   cadena de arriba activa (si no, «primero reactiva «X»», B7) y el choque de nombre explicado. U-10: toda orden del árbol
//   con éxito o INDETERMINADO invalida las cachés (árbol, fichas de terceros, selectores).
// Versión: 0.1.0 (F06 0912K CAT-CLAS, implementación a riesgo; decisión 09w)
// Versión: 0.2.0 (F06 0912K2 CAT-CLAS, contrato v0.3 D-05 / BINT-V21-14): el árbol solo instala la respuesta de su ÚLTIMA lectura y si no hubo invalidación desde que salió (`lectorVigente`).
// Versión: 0.3.0 (F06 1220 UI2, decisión 17ak U-08): la ficha con subclasificaciones dentro lleva, sobre «Ver lo que hay dentro», el rótulo literal de U-08 (`TEXTO_U08_SUBCATEGORIAS`).
// ============================================================

import { Ionicons } from '@expo/vector-icons';
import React, { useCallback, useEffect, useRef, useState } from 'react';
import { Pressable, ScrollView, StyleSheet, Text, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import type { Respuesta } from '../api/cliente';
import type { ClasificacionTercero, ClienteContratos, ModoDesactivarClasificacion, ResultadoClasificacion } from '../api/contratos';
import { BotonCritico, BotonPrimario, CabeceraNavegacion, EstadoDato, Segmentado } from '../components/Basicos';
import { type AvisoCaja, Caja, CampoTexto, estilosFormulario as ef } from '../components/Formulario';
import { Hoja } from '../components/HojasCategoria';
import {
  ancestrosClasificacion, type ArbolClasificaciones, cadenaActivaClasificacion, construirArbolClasificaciones, descendientesActivosClasificacion,
  destinosMoverClasificacion, hijosClasificacion, nombreRepetidoClasificacion, primerAncestroInactivo, rutaClasificacion, TEXTO_RAMA_CLASIF,
  TEXTO_RAMA_TERCEROS, TEXTO_U08_SUBCATEGORIAS, textoCuantas, textoDentroActivas,
} from '../domain/clasificaciones';
import { textoErrorContrato } from '../domain/contratos';
import { ejecutarEdicion, planEdicion, type RespuestaPaso, textoGuardadoAMedias } from '../domain/edicionSecuencial';
import { invalidarSiProcede, lectorVigente, useGeneracionClasificaciones } from '../state/invalidacionClasificaciones';
import { useEscala, useTema } from '../theme/tema';
import { espacio, TACTIL_MIN } from '../theme/tokens';

type Filtro = 'ACTIVAS' | 'TODAS';
type HojaAbierta =
  | null
  | { t: 'NUEVA' }
  | { t: 'EDITAR' }
  | { t: 'UBICACION'; para: 'NUEVA' | 'EDITAR' }
  | { t: 'DESACTIVAR' };

export const TEXTO_INDETERMINADO_CLAS = 'No se ha podido confirmar el cambio. Vuelve a cargar antes de repetirlo.';
export const TEXTO_HIJAS_ACTIVAS = 'Ahora tiene clasificaciones activas dentro. Revisa antes de desactivarla.';

export function textoYaExiste(nombre: string, padre: string | null): string {
  return `Ya existe «${nombre.trim()}» ${padre ? `dentro de «${padre}»` : 'arriba del todo'}.`;
}

export function ClasificacionesAjustesScreen(p: {
  contratos: ClienteContratos;
  nuevoId: () => string;
  etiquetaAtras?: string;
  onAtras: () => void;
}) {
  const { tipo } = useEscala();
  const { c } = useTema();
  const inset = useSafeAreaInsets();
  const generacion = useGeneracionClasificaciones();
  const [arbol, setArbol] = useState<ArbolClasificaciones | null>(null);
  const [error, setError] = useState(false);
  const [filtro, setFiltro] = useState<Filtro>('ACTIVAS');
  const [nivel, setNivel] = useState<string | null>(null);
  const [ficha, setFicha] = useState<string | null>(null);
  const [hoja, setHoja] = useState<HojaAbierta>(null);
  const [aviso, setAviso] = useState<AvisoCaja>(null);
  const [ocupado, setOcupado] = useState(false);
  // formularios
  const [nombre, setNombre] = useState('');
  const [ubicacion, setUbicacion] = useState<string | null>(null);
  const intencionAlta = useRef<{ clave: string; id: string } | null>(null);

  const lector = useRef(lectorVigente());
  const cargar = useCallback(async (): Promise<ArbolClasificaciones | null> => {
    setError(false);
    const vigente = lector.current.empezar();
    const r = await p.contratos.clasificacionesTercero();
    if (!vigente()) return null;                                       // BINT-V21-14: respuesta tardía, no se instala
    if (r.tipo !== 'OK') { setError(true); return null; }
    const a = construirArbolClasificaciones(r.datos.clasificaciones as ClasificacionTercero[]);
    setArbol(a);
    return a;
  }, [p.contratos]);
  useEffect(() => { void cargar(); }, [cargar, generacion]);

  const nodo = (id: string | null) => (id && arbol ? arbol.porId.get(id) ?? null : null);
  const nombreDe = (id: string | null) => nodo(id)?.nombre ?? null;
  const visibles = (padre: string | null) => (arbol ? hijosClasificacion(arbol, padre).filter((n) => filtro === 'TODAS' || n.enabled) : []);

  /** Una orden del árbol: invalida (U-10) si OK o INDETERMINADO; nunca reintenta sola. */
  const orden = async (hacer: () => Promise<Respuesta<ResultadoClasificacion>> | undefined) => {
    const pr = hacer();
    if (!pr) return null;
    const r = await pr;
    invalidarSiProcede(r.tipo);
    return r;
  };

  const cerrarHoja = () => { setHoja(null); setAviso(null); };

  // ---------------------------------------------------------------- B2 · nueva
  const abrirNueva = () => {
    setNombre(''); setUbicacion(nivel); setAviso(null); intencionAlta.current = null; setHoja({ t: 'NUEVA' });
  };
  const repetidoNueva = arbol !== null && nombre.trim().length > 0 && nombreRepetidoClasificacion(arbol, ubicacion, nombre);
  const crear = async () => {
    if (ocupado || !nombre.trim() || repetidoNueva) return;
    const clave = `${nombre.trim()}|${ubicacion ?? ''}`;
    if (intencionAlta.current?.clave !== clave) intencionAlta.current = { clave, id: p.nuevoId() };
    setOcupado(true); setAviso(null);
    const r = await orden(() => p.contratos.altaClasificacion?.({ intencion_id: intencionAlta.current!.id, nombre: nombre.trim(), parent_id: ubicacion }));
    setOcupado(false);
    if (!r) return;
    if (r.tipo === 'OK') { intencionAlta.current = null; return cerrarHoja(); }
    if (r.tipo === 'INDETERMINADO') return setAviso({ tipo: 'AVISO', texto: 'No se ha podido confirmar el alta. Vuelve a intentarlo: no se duplicará.' });
    intencionAlta.current = null;
    setAviso({ tipo: 'AVISO', texto: textoErrorContrato(r.codigo, r.mensaje, r.detalle) });
    if (r.codigo !== 'ENTRADA_INVALIDA') void cargar();
  };

  // ---------------------------------------------------------------- B4 · editar (U-02)
  const abrirEditar = (id: string) => {
    const n = nodo(id);
    if (!n) return;
    setNombre(n.nombre); setUbicacion(n.padre_id); setAviso(null); setHoja({ t: 'EDITAR' });
  };
  const guardar = async () => {
    const n = nodo(ficha);
    if (!n || ocupado || !arbol) return;
    const base = { parent_id: n.padre_id, nombre: n.nombre };
    const editado = { parent_id: ubicacion, nombre: nombre.trim() };
    const pasos = planEdicion(base, editado);
    if (pasos.length === 0) return cerrarHoja();
    setOcupado(true); setAviso(null);
    const ejecutar = async (paso: string, rv: number): Promise<RespuestaPaso> => {
      const intencion_id = p.nuevoId();
      const r = await orden(() => (paso === 'MOVER'
        ? p.contratos.moverClasificacion?.(n.clasificacion_id, { intencion_id, row_version_esperada: rv, parent_id: editado.parent_id })
        : p.contratos.renombrarClasificacion?.(n.clasificacion_id, { intencion_id, row_version_esperada: rv, nombre: editado.nombre })));
      if (!r) return { tipo: 'RECHAZADO', codigo: 'NO_DISPONIBLE', mensaje: 'No disponible.' };
      return r.tipo === 'OK' ? { tipo: 'OK', rowVersion: r.datos.row_version } : r;
    };
    const res = await ejecutarEdicion(pasos, n.row_version ?? 1, ejecutar);
    setOcupado(false);
    const a = await cargar();                                    // relee: la base de la hoja pasa a ser lo confirmado
    if (res.estado === 'COMPLETO') return cerrarHoja();
    const motivo = res.estado === 'RECHAZADO' ? textoErrorContrato(res.codigo, res.mensaje, res.detalle) : undefined;
    const t = textoGuardadoAMedias(res, { motivo });
    setAviso({ tipo: 'AVISO', texto: [t.hecho, t.pendiente].filter(Boolean).join('\n') });
  };

  // ---------------------------------------------------------------- B5 · desactivar
  const desactivar = async (modo: ModoDesactivarClasificacion) => {
    const n = nodo(ficha);
    if (!n || ocupado) return;
    setOcupado(true); setAviso(null);
    const r = await orden(() => p.contratos.desactivarClasificacion?.(n.clasificacion_id, { intencion_id: p.nuevoId(), row_version_esperada: n.row_version ?? 1, modo }));
    setOcupado(false);
    if (!r) return;
    if (r.tipo === 'OK') return cerrarHoja();
    await cargar();
    if (r.tipo === 'INDETERMINADO') return setAviso({ tipo: 'AVISO', texto: TEXTO_INDETERMINADO_CLAS });
    setAviso({ tipo: 'AVISO', texto: r.codigo === 'CLASIFICACION_TIENE_DESCENDIENTES_ACTIVOS' ? TEXTO_HIJAS_ACTIVAS : textoErrorContrato(r.codigo, r.mensaje, r.detalle) });
  };

  // ---------------------------------------------------------------- B6 · reactivar
  const reactivar = async () => {
    const n = nodo(ficha);
    if (!n || ocupado) return;
    setOcupado(true); setAviso(null);
    const r = await orden(() => p.contratos.reactivarClasificacion?.(n.clasificacion_id, { intencion_id: p.nuevoId(), row_version_esperada: n.row_version ?? 1 }));
    setOcupado(false);
    if (!r) return;
    if (r.tipo === 'OK') return cerrarHoja();
    await cargar();
    if (r.tipo === 'INDETERMINADO') return setAviso({ tipo: 'AVISO', texto: TEXTO_INDETERMINADO_CLAS });
    setAviso({ tipo: 'AVISO', texto: textoErrorContrato(r.codigo, r.mensaje, r.detalle) });
  };

  // ---------------------------------------------------------------- hojas
  const textoUbicacion = (id: string | null) => (id ? `Dentro de ${nombreDe(id) ?? '…'}` : 'Arriba del todo');
  const pintarHoja = () => {
    if (!hoja || !arbol) return null;
    if (hoja.t === 'UBICACION') {
      const excluir = hoja.para === 'EDITAR' && ficha ? ficha : null;
      const destinos = excluir ? destinosMoverClasificacion(arbol, excluir) : [...arbol.porId.values()].filter((x) => cadenaActivaClasificacion(arbol, x.clasificacion_id));
      const volver = () => setHoja({ t: hoja.para });
      return (
        <Hoja titulo={hoja.para === 'EDITAR' ? `Mover ${nombreDe(ficha) ?? ''} a:` : 'Ubicación'} testID="clas-ubicacion" onCerrar={volver}>
          <ScrollView style={{ maxHeight: 420 }}>
            <FilaClas testID="clas-ubicacion-raiz" titulo="Arriba del todo" onPress={() => { setUbicacion(null); volver(); }} />
            {destinos.sort((x, y) => rutaClasificacion(arbol, x.clasificacion_id).localeCompare(rutaClasificacion(arbol, y.clasificacion_id), 'es')).map((d) => (
              <FilaClas key={d.clasificacion_id} testID={`clas-ubicacion-${d.clasificacion_id}`} titulo={rutaClasificacion(arbol, d.clasificacion_id)}
                onPress={() => { setUbicacion(d.clasificacion_id); volver(); }} />
            ))}
          </ScrollView>
          <Text style={[tipo.footnote, { color: c.textSecondary }]}>No aparecen ella ni lo que cuelga de ella, ni las desactivadas. Si eliges donde ya está, no cambia nada.</Text>
        </Hoja>
      );
    }
    if (hoja.t === 'NUEVA') {
      return (
        <Hoja titulo="Nueva clasificación" testID="clas-nueva" onCerrar={cerrarHoja} etiquetaCerrar="Cerrar sin crear">
          {aviso ? <Caja testID="clas-aviso" aviso={aviso} /> : null}
          <CampoTexto testID="clas-nueva-nombre" etiqueta="Nombre" valor={nombre} onCambiar={setNombre} maximo={100} />
          <FilaCampo testID="clas-nueva-ubicacion" etiqueta="Ubicación" valor={textoUbicacion(ubicacion)} onPress={() => setHoja({ t: 'UBICACION', para: 'NUEVA' })} />
          {repetidoNueva ? <Text testID="clas-nueva-repetida" style={[tipo.footnote, { color: c.warningText }]}>{textoYaExiste(nombre, nombreDe(ubicacion))}</Text> : null}
          <BotonPrimario testID="clas-nueva-crear" titulo="Crear" cargando={ocupado} deshabilitado={!nombre.trim() || repetidoNueva} onPress={() => void crear()} />
        </Hoja>
      );
    }
    const n = nodo(ficha);
    if (!n) return null;
    if (hoja.t === 'DESACTIVAR') {
      const activas = descendientesActivosClasificacion(arbol, n.clasificacion_id);
      return (
        <Hoja titulo={`¿Desactivar «${n.nombre}»?`} testID="clas-desactivar" onCerrar={() => setHoja({ t: 'EDITAR' })} etiquetaCerrar="No desactivar">
          {aviso ? <Caja testID="clas-aviso" aviso={aviso} /> : null}
          {activas > 0 ? <Text testID="clas-desactivar-dentro" style={[tipo.body, { color: c.textPrimary }]}>{textoDentroActivas(activas)}</Text> : null}
          <Text style={[tipo.footnote, { color: c.textSecondary }]}>{TEXTO_RAMA_TERCEROS}</Text>
          <BotonCritico testID={activas > 0 ? 'clas-desactivar-rama' : 'clas-desactivar-solo'} titulo={activas > 0 ? TEXTO_RAMA_CLASIF : 'Desactivar'}
            deshabilitado={ocupado} onPress={() => void desactivar(activas > 0 ? 'RAMA' : 'SOLO_SI_SIN_HIJOS_ACTIVOS')} />
        </Hoja>
      );
    }
    // EDITAR (B4) y, si está desactivada, REACTIVAR (B6)
    const repetida = nombreRepetidoClasificacion(arbol, ubicacion, nombre, n.clasificacion_id);
    const bloqueo = !n.enabled ? primerAncestroInactivo(arbol, n.clasificacion_id) : null;
    const choque = !n.enabled && nombreRepetidoClasificacion(arbol, n.padre_id, n.nombre, n.clasificacion_id);
    return (
      <Hoja titulo="Editar clasificación" testID="clas-editar" onCerrar={cerrarHoja} etiquetaCerrar="Cerrar sin guardar">
        {aviso ? <Caja testID="clas-aviso" aviso={aviso} /> : null}
        <CampoTexto testID="clas-editar-nombre" etiqueta="Nombre" valor={nombre} onCambiar={setNombre} maximo={100} />
        <FilaCampo testID="clas-editar-ubicacion" etiqueta="Ubicación" valor={textoUbicacion(ubicacion)} onPress={() => setHoja({ t: 'UBICACION', para: 'EDITAR' })} />
        {n.enabled && repetida && nombre.trim() ? <Text testID="clas-editar-repetida" style={[tipo.footnote, { color: c.warningText }]}>{textoYaExiste(nombre, nombreDe(ubicacion))}</Text> : null}
        <BotonPrimario testID="clas-editar-guardar" titulo="Guardar" cargando={ocupado} deshabilitado={!nombre.trim()} onPress={() => void guardar()} />
        {n.enabled ? (
          <BotonCritico testID="clas-editar-desactivar" titulo="Desactivar" deshabilitado={ocupado} onPress={() => { setAviso(null); setHoja({ t: 'DESACTIVAR' }); }} />
        ) : (
          <>
            <BotonPrimario testID="clas-reactivar" titulo="Reactivar" cargando={ocupado} deshabilitado={bloqueo !== null || choque} onPress={() => void reactivar()} />
            {bloqueo ? <Text testID="clas-reactivar-cadena" style={[tipo.footnote, { color: c.warningText }]}>{`Para reactivar «${n.nombre}», primero reactiva «${bloqueo.nombre}», que está desactivada. Reactivar no reactiva las de dentro.`}</Text> : null}
            {!bloqueo && choque ? <Text testID="clas-reactivar-choque" style={[tipo.footnote, { color: c.warningText }]}>{`No se puede reactivar: ya hay una «${n.nombre}» activa en el mismo sitio. Cambia el nombre o la ubicación y guarda antes.`}</Text> : null}
            {!bloqueo && !choque ? <Text style={[tipo.footnote, { color: c.textSecondary }]}>{`Se reactiva solo «${n.nombre}»; lo que hay dentro sigue como esté.`}</Text> : null}
          </>
        )}
      </Hoja>
    );
  };

  // ---------------------------------------------------------------- B3 · ficha
  const nf = nodo(ficha);
  if (ficha && nf && arbol) {
    const dentro = hijosClasificacion(arbol, nf.clasificacion_id);
    const migas = [...ancestrosClasificacion(arbol, nf.clasificacion_id), nf];
    return (
      <View testID="clas-ficha" style={{ flex: 1, backgroundColor: c.background }}>
        <CabeceraNavegacion titulo={nf.nombre} atras={{ etiqueta: nombreDe(nivel) ?? 'Clasificaciones', onPress: () => { setFicha(null); setAviso(null); } }} testIDAtras="clas-ficha-atras"
          derecha={<Pressable testID="clas-ficha-editar" accessibilityRole="button" onPress={() => abrirEditar(nf.clasificacion_id)} hitSlop={8}><Text style={[tipo.body, { color: c.accentText }]}>Editar</Text></Pressable>} />
        <Migas testID="clas-ficha-migas" nombres={['Clasificaciones', ...migas.map((m) => m.nombre)]} />
        <ScrollView contentContainerStyle={[ef.cuerpo, { paddingBottom: inset.bottom + espacio.xxl }]}>
          <FilaDatoClas testID="clas-ficha-estado" etiqueta="Estado" valor={nf.enabled ? 'Activa' : 'Desactivada'} />
          {dentro.length > 0 ? (
            <Text testID="clas-ficha-u08" style={[tipo.footnote, { color: c.textSecondary }]}>{TEXTO_U08_SUBCATEGORIAS}</Text>
          ) : null}
          {dentro.length > 0 ? (
            <FilaClas testID="clas-ficha-dentro" titulo="Ver lo que hay dentro" subtitulo={textoCuantas(dentro.length)} onPress={() => { setNivel(nf.clasificacion_id); setFicha(null); }} />
          ) : null}
        </ScrollView>
        {pintarHoja()}
      </View>
    );
  }

  // ---------------------------------------------------------------- B1 · lista por niveles
  const nn = nodo(nivel);
  const puedeCrear = arbol !== null && cadenaActivaClasificacion(arbol, nivel);
  const filas = visibles(nivel);
  const migasNivel = nn && arbol ? [...ancestrosClasificacion(arbol, nn.clasificacion_id), nn] : [];
  return (
    <View testID="clas-lista" style={{ flex: 1, backgroundColor: c.background }}>
      <CabeceraNavegacion titulo={nn ? nn.nombre : 'Clasificaciones'}
        atras={{ etiqueta: nn ? (nombreDe(nn.padre_id) ?? 'Clasificaciones') : (p.etiquetaAtras ?? 'Terceros'), onPress: () => (nn ? setNivel(nn.padre_id) : p.onAtras()) }}
        testIDAtras="clas-atras"
        derecha={puedeCrear ? (
          <Pressable testID="clas-nueva-abrir" accessibilityRole="button" accessibilityLabel="Nueva clasificación" hitSlop={8} onPress={abrirNueva} style={ef.mas}>
            <Ionicons name="add" size={24} color={c.accentText} />
          </Pressable>
        ) : null} />
      <ScrollView contentContainerStyle={[ef.cuerpo, { paddingBottom: inset.bottom + espacio.xxl }]}>
        <Segmentado<Filtro> testIDBase="clas-filtro" etiquetaGrupo="Mostrar" opciones={[{ valor: 'ACTIVAS', etiqueta: 'Activas' }, { valor: 'TODAS', etiqueta: 'Todas' }]} valor={filtro} onCambiar={setFiltro} />
        {nn ? <Migas testID="clas-migas" nombres={['Clasificaciones', ...migasNivel.map((m) => m.nombre)]} /> : null}
        {arbol === null && !error ? <EstadoDato testID="clas-cargando" estado="CARGANDO" /> : null}
        {error ? (
          <Pressable testID="clas-error" accessibilityRole="button" onPress={() => void cargar()} style={{ minHeight: TACTIL_MIN }}>
            <EstadoDato estado="ERROR_CARGA" detalle="Tocar para reintentar" />
          </Pressable>
        ) : null}
        {nn ? <FilaClas testID="clas-ver-detalle" titulo={`Ver detalle de «${nn.nombre}»`} onPress={() => setFicha(nn.clasificacion_id)} enfasis /> : null}
        {arbol && filas.length === 0 && !nn ? <Text testID="clas-vacia" style={[tipo.footnote, { color: c.textSecondary }]}>Todavía no hay clasificaciones. Toca + para crear la primera.</Text> : null}
        {filas.map((n) => {
          const hijas = visibles(n.clasificacion_id).length;
          return (
            <FilaClas key={n.clasificacion_id} testID={`clas-fila-${n.clasificacion_id}`} titulo={n.nombre} carpeta inactiva={!n.enabled}
              subtitulo={[hijas > 0 ? textoCuantas(hijas) : null, n.enabled ? null : 'Desactivada'].filter(Boolean).join(' · ') || undefined}
              onPress={() => (hijas > 0 ? setNivel(n.clasificacion_id) : setFicha(n.clasificacion_id))} />
          );
        })}
      </ScrollView>
      {pintarHoja()}
    </View>
  );
}

function Migas(p: { testID: string; nombres: string[] }) {
  const { tipo } = useEscala();
  const { c } = useTema();
  return (
    <Text testID={p.testID} style={[tipo.footnote, { color: c.textSecondary, paddingHorizontal: espacio.l, paddingVertical: espacio.s }]}>{p.nombres.join(' › ')}</Text>
  );
}

function FilaClas(p: { testID: string; titulo: string; subtitulo?: string; inactiva?: boolean; enfasis?: boolean; carpeta?: boolean; onPress: () => void }) {
  const { tipo } = useEscala();
  const { c } = useTema();
  return (
    <Pressable testID={p.testID} accessibilityRole="button" accessibilityLabel={[p.titulo, p.subtitulo].filter(Boolean).join('. ')} onPress={p.onPress}
      style={({ pressed }) => [s.fila, { borderBottomColor: c.borderDefault, opacity: pressed ? 0.7 : 1 }]}>
      {p.carpeta ? <Ionicons name="folder-outline" size={20} color={p.inactiva ? c.textSecondary : c.accentText} /> : null}
      <View style={{ flex: 1, gap: 2 }}>
        <Text style={[tipo.body, { color: p.inactiva ? c.textSecondary : p.enfasis ? c.accentText : c.textPrimary }]}>{p.titulo}</Text>
        {p.subtitulo ? <Text testID={`${p.testID}-sub`} style={[tipo.caption, { color: c.textSecondary }]}>{p.subtitulo}</Text> : null}
      </View>
      <Ionicons name="chevron-forward" size={18} color={c.textSecondary} />
    </Pressable>
  );
}

function FilaCampo(p: { testID: string; etiqueta: string; valor: string; onPress: () => void }) {
  const { tipo } = useEscala();
  const { c } = useTema();
  return (
    <Pressable testID={p.testID} accessibilityRole="button" accessibilityLabel={`${p.etiqueta}: ${p.valor}`} onPress={p.onPress} style={[s.fila, { borderBottomColor: c.borderDefault }]}>
      <Text style={[tipo.footnote, { color: c.textSecondary, width: 90 }]}>{p.etiqueta}</Text>
      <Text testID={`${p.testID}-valor`} style={[tipo.body, { color: c.textPrimary, flex: 1 }]}>{p.valor}</Text>
      <Ionicons name="chevron-forward" size={18} color={c.textSecondary} />
    </Pressable>
  );
}

function FilaDatoClas(p: { testID: string; etiqueta: string; valor: string }) {
  const { tipo } = useEscala();
  const { c } = useTema();
  return (
    <View testID={p.testID} style={[s.fila, { borderBottomColor: c.borderDefault }]}>
      <Text style={[tipo.body, { color: c.textSecondary, flex: 1 }]}>{p.etiqueta}</Text>
      <Text testID={`${p.testID}-valor`} style={[tipo.body, { color: c.textPrimary }]}>{p.valor}</Text>
    </View>
  );
}

const s = StyleSheet.create({
  fila: { flexDirection: 'row', alignItems: 'center', gap: espacio.m, minHeight: TACTIL_MIN, paddingVertical: espacio.s, borderBottomWidth: StyleSheet.hairlineWidth },
});
