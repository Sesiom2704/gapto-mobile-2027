// ============================================================
// GAPTO MOBILE 2027
// Fichero: ClasificarTercero.tsx
// Ruta: mobile/src/components/ClasificarTercero.tsx
// Descripción: Piezas comunes de las clasificaciones de un tercero, extraídas de TerceroFichaScreen (F06 0912K CAT-CLAS, lámina CON v0.8 E6 / C1–C3): (1) `HojaClasificarTercero`, la hoja C2 «Clasificaciones de <tercero>» que asigna con casillas por niveles (las que ya tiene, bloqueadas «Ya la tiene»; solo salen las de cadena activa; la principal no se elige aquí; nada viene marcado; «Al guardar se añade «X». No podrás quitarla después.»); y (2) `EtiquetasClasificacion`, las etiquetas anchas de la ficha (★ y «Principal» la principal, atenuadas las desactivadas; tocar otra etiqueta elegible la hace principal). Son presentacionales: la escritura, la lectura y las versiones las gestiona quien las usa (la ficha de contratos y la pestaña «Clasificaciones» de Ajustes › Terceros). Sin cambios de comportamiento ni de testID respecto a la ficha.
// Versión: 0.1.0 (F06 1220 TERC · decisión 17bd: extracción de la hoja C2 y de las etiquetas desde TerceroFichaScreen.tsx para reutilizarlas en la ficha de tercero con pestañas)
// ============================================================

import { Ionicons } from '@expo/vector-icons';
import React, { useState } from 'react';
import { Pressable, ScrollView, StyleSheet, Text, View } from 'react-native';

import type { ClasificacionTercero } from '../api/contratos';
import {
  cadenaActivaClasificacion, construirArbolClasificaciones, elegibleComoPrincipal, hijosClasificacion, rutaClasificacion, subtituloEtiqueta, textoAnadir,
} from '../domain/clasificaciones';
import type { ArbolClasificaciones } from '../domain/clasificaciones';
import { useEscala, useTema } from '../theme/tema';
import { espacio } from '../theme/tokens';
import { BotonPrimario, EstadoDato } from './Basicos';
import { AvisoCaja, Caja, estilosFormulario as ef } from './Formulario';
import { Hoja } from './HojasCategoria';

export interface EtiquetaClasif {
  clasificacion_id: string;
  nombre: string;
  principal: boolean;
  enabled?: boolean;
  ancestro_inactivo?: boolean;
}

/** Hoja C2: asignar clasificaciones con casillas por niveles. Su estado (elegidas, nivel) vive mientras está abierta. */
export function HojaClasificarTercero(p: {
  nombreTercero: string;
  /** Todas las clasificaciones (GET /v1/clasificaciones-tercero); null = cargando. */
  lista: ClasificacionTercero[] | null;
  /** Ids que el tercero ya tiene (bloqueados). */
  asignadas: readonly string[];
  aviso: AvisoCaja;
  ocupado: boolean;
  /** «Guardar» en la ficha de contratos; «Añadir» en Ajustes › Terceros (lámina 17bb, pantalla 6). */
  textoBoton?: string;
  onGuardar: (ids: string[]) => void;
  onCerrar: () => void;
  etiquetaCerrar?: string;
}) {
  const { tipo } = useEscala();
  const { c } = useTema();
  const [elegidas, setElegidas] = useState<string[]>([]);
  const [nivel, setNivel] = useState<string | null>(null);
  const arbol: ArbolClasificaciones | null = p.lista ? construirArbolClasificaciones(p.lista) : null;
  const tienen = new Set(p.asignadas);
  const filas = arbol ? hijosClasificacion(arbol, nivel).filter((x) => cadenaActivaClasificacion(arbol, x.clasificacion_id)) : [];
  const nombres = elegidas.map((id) => arbol?.porId.get(id)?.nombre ?? id);
  const migas = arbol && nivel ? rutaClasificacion(arbol, nivel) : null;
  return (
    <Hoja titulo={`Clasificaciones de ${p.nombreTercero}`} testID="tercero-clasificacion" onCerrar={p.onCerrar} etiquetaCerrar={p.etiquetaCerrar ?? 'Cerrar sin guardar'}>
      {p.aviso ? <Caja testID="tercero-aviso" aviso={p.aviso} /> : null}
      {migas ? (
        <Pressable testID="tercero-clasificacion-subir" accessibilityRole="button" onPress={() => setNivel(arbol?.porId.get(nivel!)?.padre_id ?? null)}>
          <Text style={[tipo.footnote, { color: c.accentText }]}>{`Clasificaciones › ${migas}`}</Text>
        </Pressable>
      ) : null}
      {p.lista === null ? <EstadoDato estado="CARGANDO" /> : null}
      <ScrollView style={{ maxHeight: 360 }}>
        {filas.map((x) => {
          const tiene = tienen.has(x.clasificacion_id);
          const marcada = tiene || elegidas.includes(x.clasificacion_id);
          const dentro = arbol ? hijosClasificacion(arbol, x.clasificacion_id).filter((h) => h.enabled).length : 0;
          return (
            <View key={x.clasificacion_id} style={s.casilla}>
              <Pressable testID={`tercero-clasificacion-${x.clasificacion_id}`} accessibilityRole="checkbox" accessibilityState={{ checked: marcada, disabled: tiene }} disabled={tiene}
                onPress={() => setElegidas((l) => (l.includes(x.clasificacion_id) ? l.filter((q) => q !== x.clasificacion_id) : [...l, x.clasificacion_id]))}
                style={s.casillaToque}>
                <Ionicons name={marcada ? 'checkbox' : 'square-outline'} size={22} color={tiene ? c.textSecondary : c.accentText} />
                <Text style={[tipo.body, { color: tiene ? c.textSecondary : c.textPrimary, flex: 1 }]}>{x.nombre}</Text>
                {tiene ? <Text testID={`tercero-clasificacion-${x.clasificacion_id}-tiene`} style={[tipo.caption, { color: c.textSecondary }]}>Ya la tiene</Text> : null}
              </Pressable>
              {dentro > 0 ? (
                <Pressable testID={`tercero-clasificacion-entrar-${x.clasificacion_id}`} accessibilityRole="button" accessibilityLabel={`Entrar en ${x.nombre}`} hitSlop={8} onPress={() => setNivel(x.clasificacion_id)}>
                  <Ionicons name="chevron-forward" size={18} color={c.textSecondary} />
                </Pressable>
              ) : null}
            </View>
          );
        })}
      </ScrollView>
      {p.lista !== null && filas.length === 0 ? <Text testID="tercero-clasificacion-vacia" style={[tipo.footnote, { color: c.textSecondary }]}>No hay clasificaciones activas aquí.</Text> : null}
      {elegidas.length > 0 ? <Text testID="tercero-clasificacion-ayuda" style={[tipo.footnote, { color: c.warningText }]}>{textoAnadir(nombres)}</Text> : null}
      <BotonPrimario testID="tercero-clasificacion-guardar" titulo={p.textoBoton ?? 'Guardar'} cargando={p.ocupado} deshabilitado={elegidas.length === 0}
        onPress={() => p.onGuardar(elegidas)} />
    </Hoja>
  );
}

/** Etiquetas anchas de las clasificaciones de un tercero. `optimista` = id que se muestra como principal mientras se confirma. */
export function EtiquetasClasificacion(p: {
  clasificaciones: readonly EtiquetaClasif[];
  arbol: ArbolClasificaciones | null;
  optimista: string | null;
  onTocar: (id: string) => void;
}) {
  const { tipo } = useEscala();
  const { c } = useTema();
  return (
    <View testID="tercero-etiquetas" style={ef.chips}>
      {[...p.clasificaciones]
        .map((x) => ({ ...x, principal: p.optimista ? x.clasificacion_id === p.optimista : x.principal }))
        .sort((a, b) => Number(b.principal) - Number(a.principal))
        .map((x) => {
          const sub = subtituloEtiqueta(x);
          const apagada = !elegibleComoPrincipal(x);
          return (
            <Pressable key={x.clasificacion_id} testID={`tercero-clasif-${x.clasificacion_id}`} accessibilityRole="button"
              accessibilityLabel={[x.nombre, sub].filter(Boolean).join('. ')} accessibilityState={{ selected: x.principal, disabled: apagada }}
              onPress={() => p.onTocar(x.clasificacion_id)}
              style={[s.etiqueta, { backgroundColor: c.surfaceSecondary, opacity: apagada ? 0.55 : 1 }]}>
              <Text testID={`tercero-clasif-${x.clasificacion_id}-titulo`} style={[tipo.subheadline, { color: apagada ? c.textSecondary : c.textPrimary }]}>
                {`${x.principal ? '★ ' : ''}${p.arbol?.porId.has(x.clasificacion_id) ? rutaClasificacion(p.arbol, x.clasificacion_id) : x.nombre}`}
              </Text>
              {sub ? <Text testID={`tercero-clasif-${x.clasificacion_id}-valor`} style={{ fontSize: 12.5, color: x.principal && !apagada ? c.accentText : c.textSecondary }}>{sub}</Text> : null}
            </Pressable>
          );
        })}
    </View>
  );
}

const s = StyleSheet.create({
  etiqueta: { borderRadius: 12, paddingHorizontal: espacio.m, paddingVertical: espacio.s, minHeight: 40, justifyContent: 'center', gap: 2 },
  casilla: { flexDirection: 'row', alignItems: 'center', gap: espacio.s, minHeight: 44 },
  casillaToque: { flex: 1, flexDirection: 'row', alignItems: 'center', gap: espacio.s, minHeight: 44 },
});
