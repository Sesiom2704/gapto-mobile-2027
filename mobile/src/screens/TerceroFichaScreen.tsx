// ============================================================
// GAPTO MOBILE 2027
// Fichero: TerceroFichaScreen.tsx
// Ruta: mobile/src/screens/TerceroFichaScreen.tsx
// Descripción: Ficha de tercero con roles, clasificación y «Uso en Gapto» (F06-02/03; lámina CON v0.8 E1, E2 y E6; contrato N1 v1.1 L-TER-01, C-TER-01 y C-TER-03; Q-CON-13: se pueden AÑADIR y editar, NO retirar). E1 muestra los roles fijos (sin «Quitar»), la naturaleza y el uso (contratos en los que participa, con rol y vigencia; navega, no suma importes). E2 «Añadir roles»: los que ya tiene salen bloqueados y aparece el aviso «En esta versión un rol añadido no se puede quitar» antes de guardar; todos los roles del catálogo son visibles (Q-CON-12); nada viene marcado. E6 clasificación: se añade, no se quita («Una clasificación asignada no se puede quitar a una persona»; desactivarla en la lista afecta a todos). Sin direcciones: C-TER-02 y E4/E5 quedan fuera de este bloque. AGENCIA y ADMINISTRADOR no son roles de tercero.
// Versión: 0.1.0 (F06 T3-F06 Bloque 3 F06-02/03, paso 5 cliente)
// Versión: 0.1.1 (ADENDA_13 C; AJ-SET-APA-04): `tipo`/`importe`/`escalarTexto` se leen con useEscala() (escala del proveedor, no global); migración mecánica, sin cambio de tamaños.
// Versión: 0.2.0 (F06 0912K CAT-CLAS; contrato v0.1 U-06/U-07 y v0.2 U-10/U-12; lámina v0.6 C1–C4): «Clasificaciones · Editar» con etiquetas
//   anchas («Suministros › Luz»); la principal con ★ y «Principal» debajo en color de acento (C1); una principal desactivada se queda,
//   atenuada, con «Principal · Desactivada» y nada cambia solo (C4, 09o-3). Tocar otra etiqueta ACTIVA con su cadena activa (U-12, dato
//   S-15 de la ficha) la hace principal al momento (C3, VP-1): la actualización optimista se revierte SOLO ante un rechazo definitivo;
//   ante INDETERMINADO o conflicto de versión se relee la ficha; ante CLASIFICACION_PRINCIPAL_NO_ELEGIBLE se relee y se muestra el estado
//   real; tocar la principal no hace nada; una doble pulsación no envía dos órdenes. «Editar» (C2) asigna con casillas por niveles: las
//   que ya tiene, bloqueadas («Ya la tiene»); las desactivadas no salen; la principal ya no se elige aquí (09k-3). U-10: la ficha y el
//   selector se releen cuando cambia el árbol de clasificaciones (y al montarse, que es ganar el foco).
// Versión: 0.3.0 (F06 0912K2 CAT-CLAS, contrato v0.3 D-05 / BINT-V21-14): la ficha y el selector solo instalan la respuesta de su ÚLTIMA lectura y si no hubo invalidación desde que salió (`lectorVigente`).
// Versión: 0.4.0 (F06 1217i B5-a CAT-CLAS, contrato B5 v0.5 O-B5-07, U-10): la ficha relee al GANAR EL FOCO y no solo al montarse: (1) AppState pasa a `active` con la ficha visible, (2) se vuelve a la ficha desde una sub-vista (roles o clasificación) y (3) el montaje (ya existía). Siempre por `lectorFicha` (BINT-V21-14: una respuesta tardía no se instala). Sin librería de navegación (F11).
// Versión: 0.4.1 (F06 1217r2 INTEG2): tras guardar roles o clasificaciones la lectura la hace la vuelta a la ficha (O-B5-07); se retira la relectura duplicada (contratos_terceros E2: 2 lecturas).
// ============================================================

import { Ionicons } from '@expo/vector-icons';
import React, { useCallback, useEffect, useRef, useState } from 'react';
import { AppState, ScrollView, StyleSheet, Text, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import type { ClasificacionTercero, ClienteContratos, FichaTercero, RolTercero } from '../api/contratos';
import { Pressable } from 'react-native';
import { BotonPrimario, BotonTexto, CabeceraNavegacion, Chip, EstadoDato } from '../components/Basicos';
import { AvisoCaja, CabeceraTarea, Caja, estilosFormulario as ef, FilaLista, RotuloGrupo } from '../components/Formulario';
import { FilaInfo, OpcionFila } from '../components/OpcionesContrato';
import {
  NOMBRE_ROL_MIN, NOMBRE_ROL_TERCERO, ROLES_TERCERO, textoErrorContrato, textoNaturaleza, TEXTO_ROL_NO_SE_QUITA, TEXTO_ROLES_FIJOS,
} from '../domain/contratos';
import {
  type ArbolClasificaciones, cadenaActivaClasificacion, construirArbolClasificaciones, elegibleComoPrincipal, hijosClasificacion, rutaClasificacion,
  subtituloEtiqueta, TEXTO_ETIQUETAS_FIJAS, textoAnadir,
} from '../domain/clasificaciones';
import { diaMesAnioIso } from '../domain/fechas';
import { Hoja } from '../components/HojasCategoria';
import { lectorVigente, useGeneracionClasificaciones } from '../state/invalidacionClasificaciones';
import { useEscala, useTema } from '../theme/tema';
import { espacio } from '../theme/tokens';

const TEXTO_INDETERMINADO = 'No se ha podido confirmar el cambio. Vuelve a cargar la ficha antes de repetirlo.';

export function TerceroFichaScreen(p: {
  contratos: ClienteContratos;
  terceroId: string;
  nuevoId: () => string;
  etiquetaAtras?: string;
  onAtras: () => void;
  onContrato?: (contratoId: string) => void;
}) {
  const { tipo } = useEscala();
  const { c } = useTema();
  const inset = useSafeAreaInsets();
  const [f, setF] = useState<FichaTercero | null>(null);
  const [error, setError] = useState(false);
  const [vista, setVista] = useState<'FICHA' | 'ROLES' | 'CLASIFICACION'>('FICHA');
  const [rolesElegidos, setRolesElegidos] = useState<RolTercero[]>([]);
  const [lista, setLista] = useState<ClasificacionTercero[] | null>(null);
  const [clasifElegidas, setClasifElegidas] = useState<string[]>([]);
  const [nivelAsignar, setNivelAsignar] = useState<string | null>(null);
  const [optimista, setOptimista] = useState<string | null>(null);
  const enVuelo = useRef(false);
  const generacion = useGeneracionClasificaciones();
  const [aviso, setAviso] = useState<AvisoCaja>(null);
  const [ocupado, setOcupado] = useState(false);
  const intencion = useRef<Record<string, string>>({});

  const lectorFicha = useRef(lectorVigente());
  const lectorLista = useRef(lectorVigente());
  const cargar = useCallback(async () => {
    setError(false);
    const vigente = lectorFicha.current.empezar();
    const r = await p.contratos.fichaTercero(p.terceroId);
    if (!vigente()) return;                                            // BINT-V21-14: respuesta tardía, no se instala
    if (r.tipo === 'OK') setF(r.datos);
    else setError(true);
  }, [p.terceroId]);
  useEffect(() => { void cargar(); }, [cargar, generacion]);
  // O-B5-07 (U-10): relectura al ganar el foco (AppState activo con la ficha visible; vuelta desde una sub-vista)
  const vistaActual = useRef(vista);
  useEffect(() => {
    const antes = vistaActual.current;
    vistaActual.current = vista;
    if (vista === 'FICHA' && antes !== 'FICHA') void cargar();                 // foco: vuelta desde una sub-vista
  }, [vista, cargar]);
  useEffect(() => {
    const suscripcion = AppState.addEventListener('change', (estado) => {
      if (estado === 'active' && vistaActual.current === 'FICHA') void cargar();   // foco: la app vuelve a primer plano
    });
    return () => suscripcion.remove();
  }, [cargar]);
  useEffect(() => { setLista(null); }, [generacion]);                 // U-10: el selector se relee al abrirlo
  useEffect(() => {
    if (lista !== null) return;
    const vigente = lectorLista.current.empezar();
    void p.contratos.clasificacionesTercero().then((r) => { if (vigente()) setLista(r.tipo === 'OK' ? r.datos.clasificaciones : []); });
  }, [lista, p.contratos]);
  const arbol: ArbolClasificaciones | null = lista ? construirArbolClasificaciones(lista) : null;

  /** C3 (U-06/U-12): tocar otra etiqueta activa la hace principal; optimista, revertida solo ante un rechazo definitivo. */
  const hacerPrincipal = async (id: string) => {
    if (!f || enVuelo.current) return;
    const x = f.clasificaciones.find((q) => q.clasificacion_id === id);
    const actual = optimista ?? f.clasificaciones.find((q) => q.principal)?.clasificacion_id ?? null;
    if (!x || id === actual || !elegibleComoPrincipal(x)) return;          // la principal (P9) o una no elegible: nada
    enVuelo.current = true;
    setAviso(null);
    setOptimista(id);
    const r = await p.contratos.anadirClasificacion(f.tercero.id, { intencion_id: p.nuevoId(), row_version_esperada: f.tercero.row_version, anadir: [], principal: id });
    if (r.tipo === 'OK') await cargar();
    else if (r.tipo === 'INDETERMINADO' || r.codigo === 'VERSION_DESFASADA') {
      await cargar();
      if (r.tipo === 'INDETERMINADO') setAviso({ tipo: 'AVISO', texto: TEXTO_INDETERMINADO });
    } else if (r.codigo === 'CLASIFICACION_PRINCIPAL_NO_ELEGIBLE') {
      await cargar();
      setAviso({ tipo: 'AVISO', texto: textoErrorContrato(r.codigo, r.mensaje, r.detalle) });
    } else {
      setAviso({ tipo: 'AVISO', texto: textoErrorContrato(r.codigo, r.mensaje, r.detalle) });
    }
    setOptimista(null);
    enVuelo.current = false;
  };

  const volver = () => { setVista('FICHA'); setAviso(null); };
  const enviar = async (clave: string, hacer: (id: string) => Promise<import('../api/cliente').Respuesta<unknown>>) => {
    if (ocupado) return;
    setOcupado(true);
    setAviso(null);
    intencion.current[clave] ??= p.nuevoId();
    const r = await hacer(intencion.current[clave]);
    setOcupado(false);
    if (r.tipo === 'OK') {
      setRolesElegidos([]); setClasifElegidas([]);
      return volver();                                                  // la vuelta a la ficha relee (O-B5-07): una sola lectura
    }
    if (r.tipo === 'INDETERMINADO') return setAviso({ tipo: 'AVISO', texto: TEXTO_INDETERMINADO });
    delete intencion.current[clave];
    setAviso({ tipo: 'AVISO', texto: textoErrorContrato(r.codigo, r.mensaje, r.detalle) });
    if (r.codigo === 'VERSION_DESFASADA') void cargar();
  };

  // ---------------- E2 · añadir roles
  if (f && vista === 'ROLES') {
    const tiene = f.roles;
    const posibles = ROLES_TERCERO.filter((r) => !tiene.includes(r));
    return (
      <View testID="tercero-roles" style={[StyleSheet.absoluteFill, { backgroundColor: c.background }]}>
        <CabeceraTarea titulo="Añadir roles" testIDCancelar="tercero-roles-cancelar" onCancelar={volver} />
        <ScrollView contentContainerStyle={[ef.cuerpo, { paddingBottom: inset.bottom + espacio.xxl }]}>
          {aviso ? <Caja testID="tercero-aviso" aviso={aviso} /> : null}
          <Text style={[tipo.titleSmall, { color: c.textPrimary }]}>{f.tercero.nombre}</Text>
          <RotuloGrupo texto="Ya tiene" />
          {tiene.map((r) => (
            <View key={r} testID={`tercero-rol-tiene-${r}`} style={s.fijo}>
              <Text style={[tipo.body, { color: c.textSecondary, flex: 1 }]}>{NOMBRE_ROL_TERCERO[r]}</Text>
              <Ionicons name="lock-closed-outline" size={16} color={c.textSecondary} />
            </View>
          ))}
          <RotuloGrupo texto="Puedes añadir" />
          <View style={ef.chips}>
            {posibles.map((r) => (
              <Chip key={r} testID={`tercero-rol-${r}`} etiqueta={NOMBRE_ROL_TERCERO[r]} seleccionado={rolesElegidos.includes(r)}
                onPress={() => setRolesElegidos((l) => (l.includes(r) ? l.filter((x) => x !== r) : [...l, r]))} />
            ))}
          </View>
          <Text testID="tercero-roles-aviso" style={[tipo.footnote, { color: c.warningText }]}>{TEXTO_ROL_NO_SE_QUITA}</Text>
          <BotonPrimario testID="tercero-roles-guardar" titulo={rolesElegidos.length === 1 ? 'Añadir 1 rol' : `Añadir ${rolesElegidos.length} roles`} cargando={ocupado} deshabilitado={rolesElegidos.length === 0}
            onPress={() => void enviar(`roles|${[...rolesElegidos].sort().join(',')}`, (id) => p.contratos.anadirRoles(f.tercero.id, { intencion_id: id, row_version_esperada: f.tercero.row_version, anadir: rolesElegidos }))} />
        </ScrollView>
      </View>
    );
  }

  // ---------------- C2 · asignar clasificaciones (casillas por niveles; la principal no se elige aquí)
  const hojaAsignar = () => {
    if (!f || vista !== 'CLASIFICACION') return null;
    const asignadas = new Set(f.clasificaciones.map((x) => x.clasificacion_id));
    const filas = arbol ? hijosClasificacion(arbol, nivelAsignar).filter((x) => cadenaActivaClasificacion(arbol, x.clasificacion_id)) : [];
    const nombres = clasifElegidas.map((id) => arbol?.porId.get(id)?.nombre ?? id);
    const migas = arbol && nivelAsignar ? rutaClasificacion(arbol, nivelAsignar) : null;
    return (
      <Hoja titulo={`Clasificaciones de ${f.tercero.nombre}`} testID="tercero-clasificacion" onCerrar={volver} etiquetaCerrar="Cerrar sin guardar">
        {aviso ? <Caja testID="tercero-aviso" aviso={aviso} /> : null}
        {migas ? (
          <Pressable testID="tercero-clasificacion-subir" accessibilityRole="button" onPress={() => setNivelAsignar(arbol?.porId.get(nivelAsignar!)?.padre_id ?? null)}>
            <Text style={[tipo.footnote, { color: c.accentText }]}>{`Clasificaciones › ${migas}`}</Text>
          </Pressable>
        ) : null}
        {lista === null ? <EstadoDato estado="CARGANDO" /> : null}
        <ScrollView style={{ maxHeight: 360 }}>
          {filas.map((x) => {
            const tiene = asignadas.has(x.clasificacion_id);
            const marcada = tiene || clasifElegidas.includes(x.clasificacion_id);
            const dentro = arbol ? hijosClasificacion(arbol, x.clasificacion_id).filter((h) => h.enabled).length : 0;
            return (
              <View key={x.clasificacion_id} style={s.casilla}>
                <Pressable testID={`tercero-clasificacion-${x.clasificacion_id}`} accessibilityRole="checkbox" accessibilityState={{ checked: marcada, disabled: tiene }} disabled={tiene}
                  onPress={() => setClasifElegidas((l) => (l.includes(x.clasificacion_id) ? l.filter((q) => q !== x.clasificacion_id) : [...l, x.clasificacion_id]))}
                  style={s.casillaToque}>
                  <Ionicons name={marcada ? 'checkbox' : 'square-outline'} size={22} color={tiene ? c.textSecondary : c.accentText} />
                  <Text style={[tipo.body, { color: tiene ? c.textSecondary : c.textPrimary, flex: 1 }]}>{x.nombre}</Text>
                  {tiene ? <Text testID={`tercero-clasificacion-${x.clasificacion_id}-tiene`} style={[tipo.caption, { color: c.textSecondary }]}>Ya la tiene</Text> : null}
                </Pressable>
                {dentro > 0 ? (
                  <Pressable testID={`tercero-clasificacion-entrar-${x.clasificacion_id}`} accessibilityRole="button" accessibilityLabel={`Entrar en ${x.nombre}`} hitSlop={8} onPress={() => setNivelAsignar(x.clasificacion_id)}>
                    <Ionicons name="chevron-forward" size={18} color={c.textSecondary} />
                  </Pressable>
                ) : null}
              </View>
            );
          })}
        </ScrollView>
        {lista !== null && filas.length === 0 ? <Text testID="tercero-clasificacion-vacia" style={[tipo.footnote, { color: c.textSecondary }]}>No hay clasificaciones activas aquí.</Text> : null}
        {clasifElegidas.length > 0 ? <Text testID="tercero-clasificacion-ayuda" style={[tipo.footnote, { color: c.warningText }]}>{textoAnadir(nombres)}</Text> : null}
        <BotonPrimario testID="tercero-clasificacion-guardar" titulo="Guardar" cargando={ocupado} deshabilitado={clasifElegidas.length === 0}
          onPress={() => void enviar(`clasif|${[...clasifElegidas].sort().join(',')}`, (id) => p.contratos.anadirClasificacion(f.tercero.id, { intencion_id: id, row_version_esperada: f.tercero.row_version, anadir: clasifElegidas }))} />
      </Hoja>
    );
  };

  // ---------------- E1 · ficha
  return (
    <View testID="tercero-ficha" style={{ flex: 1, backgroundColor: c.background }}>
      <CabeceraNavegacion titulo={f?.tercero.nombre ?? 'Tercero'} atras={{ etiqueta: p.etiquetaAtras ?? 'Terceros', onPress: p.onAtras }} testIDAtras="tercero-ficha-atras" />
      <ScrollView contentContainerStyle={[ef.cuerpo, { paddingBottom: inset.bottom + espacio.xxl }]}>
        {f === null && !error ? <EstadoDato estado="CARGANDO" testID="tercero-cargando" /> : null}
        {error ? <BotonTexto testID="tercero-error" titulo="No se pudo cargar. Tocar para reintentar" onPress={() => void cargar()} /> : null}
        {f ? (
          <>
            <RotuloGrupo texto="Identidad" />
            <FilaInfo testID="tercero-naturaleza" etiqueta="Naturaleza" valor={textoNaturaleza(f.tercero.naturaleza)} />
            <View style={s.cabRoles}>
              <RotuloGrupo texto="Roles" />
              <BotonTexto testID="tercero-roles-abrir" titulo="+ Añadir" onPress={() => { setAviso(null); setRolesElegidos([]); setVista('ROLES'); }} />
            </View>
            <View style={ef.chips}>
              {f.roles.map((r) => (
                <View key={r} testID={`tercero-rol-fijo-${r}`} style={[s.rolFijo, { backgroundColor: c.surfaceSecondary }]}>
                  <Text style={[tipo.subheadline, { color: c.textSecondary }]}>{NOMBRE_ROL_TERCERO[r]}</Text>
                </View>
              ))}
              {f.roles.length === 0 ? <Text testID="tercero-sin-roles" style={[tipo.footnote, { color: c.textSecondary }]}>Sin roles todavía.</Text> : null}
            </View>
            <Text testID="tercero-roles-fijos" style={[tipo.footnote, { color: c.textSecondary }]}>{TEXTO_ROLES_FIJOS}</Text>

            <View style={s.cabRoles}>
              <RotuloGrupo texto="Clasificaciones" />
              <BotonTexto testID="tercero-clasificacion-abrir" titulo="Editar" onPress={() => {
                setAviso(null); setClasifElegidas([]); setNivelAsignar(null); setVista('CLASIFICACION');
              }} />
            </View>
            {vista === 'FICHA' && aviso ? <Caja testID="tercero-aviso" aviso={aviso} /> : null}
            <View testID="tercero-etiquetas" style={ef.chips}>
              {[...f.clasificaciones]
                .map((x) => ({ ...x, principal: optimista ? x.clasificacion_id === optimista : x.principal }))
                .sort((a, b) => Number(b.principal) - Number(a.principal))
                .map((x) => {
                  const sub = subtituloEtiqueta(x);
                  const apagada = !elegibleComoPrincipal(x);
                  return (
                    <Pressable key={x.clasificacion_id} testID={`tercero-clasif-${x.clasificacion_id}`} accessibilityRole="button"
                      accessibilityLabel={[x.nombre, sub].filter(Boolean).join('. ')} accessibilityState={{ selected: x.principal, disabled: apagada }}
                      onPress={() => void hacerPrincipal(x.clasificacion_id)}
                      style={[s.etiqueta, { backgroundColor: c.surfaceSecondary, opacity: apagada ? 0.55 : 1 }]}>
                      <Text testID={`tercero-clasif-${x.clasificacion_id}-titulo`} style={[tipo.subheadline, { color: apagada ? c.textSecondary : c.textPrimary }]}>
                        {`${x.principal ? '★ ' : ''}${arbol?.porId.has(x.clasificacion_id) ? rutaClasificacion(arbol, x.clasificacion_id) : x.nombre}`}
                      </Text>
                      {sub ? <Text testID={`tercero-clasif-${x.clasificacion_id}-valor`} style={{ fontSize: 12.5, color: x.principal && !apagada ? c.accentText : c.textSecondary }}>{sub}</Text> : null}
                    </Pressable>
                  );
                })}
            </View>
            {f.clasificaciones.length === 0 ? <Text testID="tercero-sin-clasif" style={[tipo.footnote, { color: c.textSecondary }]}>Sin clasificaciones todavía.</Text> : null}
            <Text testID="tercero-clasificacion-nota" style={[tipo.footnote, { color: c.textSecondary }]}>{TEXTO_ETIQUETAS_FIJAS}</Text>

            <RotuloGrupo texto="Uso en Gapto" />
            {f.uso.length === 0 ? <Text testID="tercero-sin-uso" style={[tipo.body, { color: c.textSecondary }]}>Sin uso</Text> : null}
            {f.uso.map((u) => (
              <FilaLista key={`${u.contrato_id}-${u.rol}`} testID={`tercero-uso-${u.contrato_id}`} titulo={`Contrato ${u.contrato_nombre}`}
                detalle={`${NOMBRE_ROL_MIN[u.rol][0].toUpperCase()}${NOMBRE_ROL_MIN[u.rol].slice(1)} · desde ${diaMesAnioIso(u.desde)}${u.hasta ? ` hasta ${diaMesAnioIso(u.hasta)}` : ''}`}
                onPress={() => p.onContrato?.(u.contrato_id)} />
            ))}
          </>
        ) : null}
      </ScrollView>
      {hojaAsignar()}
    </View>
  );
}

const s = StyleSheet.create({
  etiqueta: { borderRadius: 12, paddingHorizontal: espacio.m, paddingVertical: espacio.s, minHeight: 40, justifyContent: 'center', gap: 2 },
  casilla: { flexDirection: 'row', alignItems: 'center', gap: espacio.s, minHeight: 44 },
  casillaToque: { flex: 1, flexDirection: 'row', alignItems: 'center', gap: espacio.s, minHeight: 44 },
  fijo: { flexDirection: 'row', alignItems: 'center', gap: espacio.s, paddingVertical: espacio.xs },
  cabRoles: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between' },
  rolFijo: { borderRadius: 999, paddingHorizontal: espacio.m, paddingVertical: espacio.xs, minHeight: 32, justifyContent: 'center' },
});
