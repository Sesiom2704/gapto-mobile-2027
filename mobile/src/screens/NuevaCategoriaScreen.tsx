// ============================================================
// GAPTO MOBILE 2027
// Fichero: NuevaCategoriaScreen.tsx
// Ruta: mobile/src/screens/NuevaCategoriaScreen.tsx
// Descripción: Alta de categoría CREATE-M (F09 §12.97.4 y §12.97.6; lámina SET-CAT v1.0 S02/I03). Tarea inmersiva (sin barra inferior): nombre; icono opcional (selector de iconos); ubicación (raíz o padre con ruta visible, elegida con el selector jerárquico en modo AJUSTES restringido a padres habilitados con toda su cadena habilitada, AJ-S4-03); ámbito Gasto / Ingreso / Ambos SIN preselección; «¿Cuenta para el presupuesto por defecto?» Sí/No SIN preselección, con microcopy de que no rellena el registro; acción principal desactivada hasta completar, indicando lo que falta. Aviso D-198 en lenguaje potencial SOLO con padre, no modal (F05-01-R10). El `id` lo genera la app y se SELLA con la petición en el primer envío: ante INDETERMINADO se reintenta la MISMA petición con el MISMO id (idempotencia del alta AJ-S4-05) y el formulario queda bloqueado; un rechazo definitivo libera la edición y el siguiente envío usa id nuevo. Códigos: CATEGORIA_NOMBRE_DUPLICADO junto al nombre; CATEGORIA_PADRE_DESHABILITADO / CATEGORIA_PADRE_NO_VALIDO recargan el árbol y piden otra ubicación; ICONO_CATEGORIA_NO_VALIDO se explica y recarga.
// Versión: 0.1.0 (F05-01 S6-WIRE+UI (este mandato))
// Versión: 0.1.1 (F06-M1 Tokens, V1 con anillo (F06-D003; dictamen PT-01..PT-12 del 2026-11-05)): el texto y los iconos con significado usan los tokens de rol (`accentText`, `criticalText`, `positiveText`, `warningText`); los rellenos semánticos siguen solo como relleno, borde o fondo.
// Versión: 0.2.0 (F06 T1 UX-1 · M-03, Q-UX-06: publica la señal «hay cambios sin guardar» de su formulario (`usarCambiosSinGuardar`; prop opcional `onCambiosSinGuardar`); sin cambios de escritura).
// Versión: 0.3.0 (F06 T1 UX-1 · DUD-UX1-01, decisión de Moisés del lote 26): salir del formulario con cambios por «Cancelar» pregunta «¿Descartar cambios?» (Descartar / Seguir editando, `salir` de `usarCambiosSinGuardar`); sin cambios sale sin preguntar.
// Versión: 0.3.1 (ADENDA_13 C; AJ-SET-APA-04): `tipo`/`importe`/`escalarTexto` se leen con useEscala() (escala del proveedor, no global); migración mecánica, sin cambio de tamaños.
// Versión: 0.4.0 (F06 0912K CAT-CLAS; contrato v0.1 U-05 y v0.2 U-11; lámina v0.6 A3/A4): cierre con ✕ (mismo `alta-cancelar`, mismo
//   «¿Descartar cambios?»); campo «Asociada a vivienda» con la casa y «No, sin asociación a viviendas» / «Sí, asociada a viviendas»
//   (no se ofrece con ámbito Ingreso). El envío pasa por `crearCategoriaConVivienda`: el alta primero y, SOLO con el alta
//   confirmada, C-CAT-VIV con row_version 1; los pasos quedan guardados para recuperarse tras un cierre (U-11). «Reintentar» tras
//   un alta sin confirmar sigue siendo la MISMA petición sellada (decisión de la persona); si lo pendiente es la marca, «Comprobar»
//   relee por id y nunca repite el alta. Si la marca no se aplica, la categoría queda creada y se dice (U-05).
// Versión: 0.5.0 (F06 0912K2 CAT-CLAS, contrato v0.3 D-02/D-03): la recuperación puede terminar DETENIDA (STOP y aviso, la categoría existe: se cierra con el aviso) o NO_ENVIADA (sin identidad o sin poder guardar el flujo antes del primer envío: no salió nada).
// Versión: 0.6.0 (F06 1221 BOTON-A · decisiones 17bn y 17bo): los selectores de opciones de formulario usan el botón de opción A (`OpcionesBotonA`/`OpcionBotonA`); etiquetas «parcial» solo con color donde aplica.
// Versión: 0.7.0 (F06 1221 CLI-17BU · decisión 17bu-5): el aviso al descartar cambios sin guardar pasa al formato de Nuevo gasto («¿Descartar esta categoría? Los datos introducidos se perderán.», «Seguir aquí» / «Salir») al principio del contenido (`usarCambiosSinGuardar` con `enLinea` 'CLASICOS' y `panelEnLinea`; mismos testID `descartar-cambios`, `-seguir`, `-descartar`); sin cambiar reglas de guardado.
// ============================================================

import { Ionicons } from '@expo/vector-icons';
import React, { useRef, useState } from 'react';
import { KeyboardAvoidingView, Platform, Pressable, ScrollView, StyleSheet, Text, TextInput, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { usarAvisoArriba, usarCambiosSinGuardar } from '../components/CambiosSinGuardar';

import type { AltaCategoria, ClienteApi } from '../api/cliente';
import {
  type Almacen, almacenLocal, crearCategoriaConVivienda, flujoPendiente, recuperarAltaCategoria, reintentarAltaCategoria, type ResultadoAlta,
} from '../state/altaCategoriaRecuperable';
import { BotonPrimario } from '../components/Basicos';
import { OpcionesBotonA } from '../components/OpcionesBotonA';
import { IconoCategoriaVista, SelectorCategorias } from '../components/SelectorCategorias';
import { SelectorIconos } from '../components/SelectorIconos';
import { Ambito, Arbol, ancestros } from '../domain/categoria';
import { iconoDe } from '../theme/iconosCategoria';
import { useEscala, useTema } from '../theme/tema';
import { espacio, radio, TACTIL_MIN } from '../theme/tokens';

type Envio =
  | { fase: 'EDITANDO' }
  | { fase: 'ENVIANDO'; sellada: AltaCategoria }
  | { fase: 'INDETERMINADO'; sellada: AltaCategoria; mensaje: string };


export { TEXTO_VIVIENDA_NO, TEXTO_VIVIENDA_SI } from '../components/HojaEditarCategoria';
import { TEXTO_VIVIENDA_NO, TEXTO_VIVIENDA_SI } from '../components/HojaEditarCategoria';

export const AVISO_D198 = 'Las nuevas subcategorías pueden quedar incluidas en presupuestos que cubran esta rama.';

export function NuevaCategoriaScreen(p: {
  cliente: ClienteApi;
  nuevoId: () => string;
  arbol: Arbol;
  padreInicial: string | null;
  onRecargarArbol: () => Promise<void> | void;
  onCancelar: () => void;
  /** `aviso`: la categoría se creó, pero la marca de vivienda no (U-05). */
  onCreada: (padre: string | null, aviso?: string) => void;
  /** U-11: dónde se guardan los pasos del alta con vivienda (por defecto, el almacén local). */
  almacen?: Almacen;
  /** UX-1 M-03: publica si su formulario tiene cambios sin guardar (Q-UX-06). */
  onCambiosSinGuardar?: (hay: boolean) => void;
}) {
  const { tipo } = useEscala();
  const { c } = useTema();
  const inset = useSafeAreaInsets();
  const [nombre, setNombre] = useState('');
  const [padre, setPadre] = useState<string | null>(p.padreInicial);
  const [ambito, setAmbito] = useState<Ambito | null>(null);
  const [presupuestable, setPresupuestable] = useState<boolean | null>(null);
  const [iconKey, setIconKey] = useState<string | null>(null);
  const [vivienda, setVivienda] = useState(false);
  const [selector, setSelector] = useState<'UBICACION' | 'ICONO' | null>(null);
  const [envio, setEnvio] = useState<Envio>({ fase: 'EDITANDO' });
  const [errorNombre, setErrorNombre] = useState<string | null>(null);
  const salida = usarCambiosSinGuardar(true, { nombre, padre, ambito, presupuestable, iconKey, vivienda }, p.onCambiosSinGuardar, 'esta categoría', 'CLASICOS');
  const refArriba = usarAvisoArriba(salida.preguntando);
  const [aviso, setAviso] = useState<string | null>(null);
  const enVuelo = useRef(false);

  const bloqueado = envio.fase !== 'EDITANDO';
  const nodoPadre = padre ? p.arbol.porId.get(padre) ?? null : null;
  const rutaPadre = nodoPadre ? [...ancestros(p.arbol, nodoPadre.id), nodoPadre].map((n) => n.nombre).join(' › ') : null;

  const faltan = [
    nombre.trim() === '' ? 'nombre' : null,
    ambito === null ? 'ámbito' : null,
    presupuestable === null ? 'si cuenta para el presupuesto' : null,
  ].filter(Boolean) as string[];
  const listo = faltan.length === 0;
  const textoFaltan = listo ? '' : `Para crear falta: ${faltan.length === 1 ? faltan[0] : `${faltan.slice(0, -1).join(', ')} y ${faltan[faltan.length - 1]}`}.`;

  const enviar = async (sellada: AltaCategoria) => {
    if (enVuelo.current) return; // doble tap: nunca un segundo POST
    enVuelo.current = true;
    setEnvio({ fase: 'ENVIANDO', sellada });
    try {
      const almacen = p.almacen ?? almacenLocal();
      // U-11: si lo pendiente es la marca (el alta ya se confirmó), se comprueba leyendo; nunca se repite el alta.
      const pendiente = envio.fase === 'INDETERMINADO' ? await flujoPendiente(almacen) : null;
      const r: ResultadoAlta | null = pendiente && pendiente.alta.id === sellada.id && pendiente.paso !== 'ALTA_ENVIADA'
        ? await recuperarAltaCategoria(p.cliente, almacen)
        : pendiente && pendiente.alta.id === sellada.id
          ? await reintentarAltaCategoria(p.cliente, almacen)
          : await crearCategoriaConVivienda(p.cliente, sellada, vivienda, almacen);
      if (!r) return setEnvio({ fase: 'EDITANDO' });
      if (r.estado === 'CREADA') return p.onCreada(sellada.parent_id);
      if (r.estado === 'CREADA_SIN_VIVIENDA' || r.estado === 'DETENIDA') return p.onCreada(sellada.parent_id, r.texto);
      if (r.estado === 'PENDIENTE' || r.estado === 'ALTA_NO_CONSTA') return setEnvio({ fase: 'INDETERMINADO', sellada, mensaje: r.texto });
      if (r.estado === 'NO_ENVIADA') { setEnvio({ fase: 'EDITANDO' }); return setAviso(r.texto); }   // nada salió ni quedó guardado
      // Rechazo definitivo: nada persistido; se libera la edición (el siguiente envío usa id nuevo).
      setEnvio({ fase: 'EDITANDO' });
      if (r.codigo === 'CATEGORIA_NOMBRE_DUPLICADO') setErrorNombre('Ya hay una categoría activa con ese nombre en el mismo nivel.');
      else if (r.codigo === 'CATEGORIA_PADRE_DESHABILITADO' || r.codigo === 'CATEGORIA_PADRE_NO_VALIDO') {
        setPadre(null);
        setAviso('La ubicación elegida ya no está disponible. Elige otra.');
        await p.onRecargarArbol();
      } else if (r.codigo === 'ICONO_CATEGORIA_NO_VALIDO') {
        setIconKey(null);
        setAviso('Ese icono no está disponible. Elige otro o «Sin icono».');
        await p.onRecargarArbol();
      } else if (r.codigo === 'AMBITO_NO_ADMITE_VIVIENDA') {
        setVivienda(false);
        setAviso(`No se ha creado. ${r.mensaje}`);
      } else setAviso(`No se ha creado. ${r.mensaje}`);
    } finally {
      enVuelo.current = false;
    }
  };

  const onCrear = () => {
    if (envio.fase === 'INDETERMINADO') return void enviar(envio.sellada); // MISMA petición, MISMO id
    if (!listo || bloqueado || ambito === null || presupuestable === null) return;
    setErrorNombre(null);
    setAviso(null);
    void enviar(
      Object.freeze({ id: p.nuevoId(), nombre: nombre.trim(), parent_id: padre, ambito, presupuestable_default: presupuestable, icon_key: iconKey }),
    );
  };

  const icono = iconoDe(iconKey);

  return (
    <KeyboardAvoidingView testID="nueva-categoria-pantalla" style={{ flex: 1, backgroundColor: c.background }} behavior={Platform.OS === 'ios' ? 'padding' : undefined}>
      <View style={[s.cab, { paddingTop: inset.top + espacio.s, borderBottomColor: c.borderDefault }]}>
        <View style={{ width: TACTIL_MIN }} />
        <Text accessibilityRole="header" style={[tipo.titleSmall, { color: c.textPrimary }]}>Nueva categoría</Text>
        <Pressable testID="alta-cancelar" accessibilityRole="button" accessibilityLabel="Cerrar sin guardar" hitSlop={8} onPress={() => salida.salir(p.onCancelar)}
          style={{ width: TACTIL_MIN, minHeight: TACTIL_MIN, alignItems: 'center', justifyContent: 'center' }}>
          <Ionicons name="close" size={24} color={c.textSecondary} />
        </Pressable>
      </View>
      <ScrollView ref={refArriba} keyboardShouldPersistTaps="handled" contentContainerStyle={[s.form, { paddingBottom: inset.bottom + espacio.xxl }]}>
        {salida.panelEnLinea}
        <Campo etiqueta="Nombre" error={errorNombre ?? undefined}>
          <TextInput
            testID="alta-nombre"
            accessibilityLabel="Nombre de la categoría"
            value={nombre}
            onChangeText={(t) => { setNombre(t); setErrorNombre(null); }}
            editable={!bloqueado}
            maxLength={200}
            placeholder="Ej. Fruterías"
            placeholderTextColor={c.textSecondary}
            style={[tipo.body, s.input, { color: c.textPrimary, backgroundColor: c.surfacePrimary, borderColor: errorNombre ? c.critical : c.borderStandard }]}
          />
        </Campo>

        <Campo etiqueta="Icono (opcional)">
          <FilaElegir testID="alta-icono" icono={<IconoCategoriaVista iconKey={iconKey} />} texto={icono?.etiqueta ?? 'Sin icono'} deshabilitada={bloqueado} onPress={() => setSelector('ICONO')} />
        </Campo>

        <Campo etiqueta="Ubicación">
          <FilaElegir
            testID="alta-ubicacion"
            texto={rutaPadre ? `Dentro de ${rutaPadre}` : 'Categoría principal (raíz)'}
            deshabilitada={bloqueado}
            onPress={() => setSelector('UBICACION')}
          />
        </Campo>

        <Campo etiqueta="Ámbito">
          <OpcionesBotonA<Ambito>
            testIDBase="alta-ambito"
            etiquetaGrupo="Ámbito"
            opciones={[{ valor: 'GASTO', etiqueta: 'Gasto' }, { valor: 'INGRESO', etiqueta: 'Ingreso' }, { valor: 'AMBOS', etiqueta: 'Ambos' }]}
            valor={ambito}
            onCambiar={(v) => { if (bloqueado) return; setAmbito(v); if (v === 'INGRESO') setVivienda(false); }}
          />
        </Campo>

        <Campo etiqueta="¿Cuenta para el presupuesto por defecto?">
          <OpcionesBotonA<boolean>
            testIDBase="alta-presupuesto"
            etiquetaGrupo="¿Cuenta para el presupuesto por defecto?"
            opciones={[{ valor: true, etiqueta: 'Sí' }, { valor: false, etiqueta: 'No' }]}
            valor={presupuestable}
            onCambiar={(v) => !bloqueado && setPresupuestable(v)}
          />
          <Text style={[tipo.footnote, { color: c.textSecondary }]}>
            Es solo un valor de referencia: al registrar un gasto se te seguirá preguntando.
          </Text>
        </Campo>

        {ambito !== 'INGRESO' ? (
          <Campo etiqueta="Asociada a vivienda">
            <Pressable
              testID="alta-vivienda"
              accessibilityRole="switch"
              accessibilityState={{ checked: vivienda, disabled: bloqueado }}
              accessibilityLabel={`Asociada a vivienda: ${vivienda ? 'Sí' : 'No'}`}
              disabled={bloqueado}
              onPress={() => setVivienda((v) => !v)}
              style={[s.elegir, { backgroundColor: c.surfacePrimary, borderColor: c.borderStandard }]}
            >
              <Ionicons testID={vivienda ? 'alta-vivienda-casa-si' : 'alta-vivienda-casa-no'} name={vivienda ? 'home' : 'home-outline'} size={20}
                color={vivienda ? c.accentText : c.textSecondary} />
              <Text testID="alta-vivienda-valor" style={[tipo.body, { color: c.textPrimary, flex: 1 }]}>{vivienda ? TEXTO_VIVIENDA_SI : TEXTO_VIVIENDA_NO}</Text>
            </Pressable>
          </Campo>
        ) : null}

        {padre !== null ? (
          <View testID="aviso-d198" style={[s.aviso, { backgroundColor: c.unknownSurface }]}>
            <Ionicons name="information-circle-outline" size={18} color={c.textSecondary} />
            <Text style={[tipo.subheadline, { color: c.textPrimary, flexShrink: 1 }]}>{AVISO_D198}</Text>
          </View>
        ) : null}

        {aviso ? (
          <View testID="alta-aviso" accessibilityRole="alert" style={[s.aviso, { backgroundColor: c.partialSurface }]}>
            <Ionicons name="alert-circle-outline" size={18} color={c.warningText} />
            <Text style={[tipo.subheadline, { color: c.textPrimary, flexShrink: 1 }]}>{aviso}</Text>
          </View>
        ) : null}
        {envio.fase === 'INDETERMINADO' ? (
          <View testID="alta-indeterminado" accessibilityRole="alert" style={[s.aviso, { backgroundColor: c.partialSurface }]}>
            <Text testID="alta-indeterminado-texto" style={[tipo.subheadline, { color: c.textPrimary, flexShrink: 1 }]}>
              {envio.mensaje}
            </Text>
          </View>
        ) : null}

        {!listo && envio.fase === 'EDITANDO' ? (
          <Text testID="alta-faltan" style={[tipo.footnote, { color: c.textSecondary }]}>{textoFaltan}</Text>
        ) : null}
        <BotonPrimario
          testID="alta-crear"
          titulo={envio.fase === 'INDETERMINADO' ? 'Reintentar' : envio.fase === 'ENVIANDO' ? 'Guardando…' : 'Crear categoría'}
          cargando={envio.fase === 'ENVIANDO'}
          deshabilitado={envio.fase === 'EDITANDO' && !listo}
          ayuda={envio.fase === 'EDITANDO' && !listo ? textoFaltan : undefined}
          onPress={onCrear}
        />
      </ScrollView>

      {selector === 'UBICACION' ? (
        <SelectorCategorias
          titulo="Ubicación"
          modo="AJUSTES"
          carga={{ fase: 'OK', arbol: p.arbol }}
          // AJ-S4-03: solo padres habilitados con toda su cadena habilitada (los deshabilitados y su rama no se ofrecen).
          esVisible={(n) => n.enabled}
          esSeleccionable={(n) => n.enabled}
          motivo={() => null}
          seleccionadaId={padre}
          opcionRaiz={{
            etiqueta: 'Categoría principal',
            subtitulo: 'Sin categoría superior (raíz)',
            seleccionada: padre === null,
            onPress: () => { setPadre(null); setSelector(null); },
            testID: 'ubicacion-raiz',
          }}
          onElegir={(n) => { setPadre(n.id); setAviso(null); setSelector(null); }}
          onCerrar={() => setSelector(null)}
          testID="selector-ubicacion"
        />
      ) : null}
      {selector === 'ICONO' ? (
        <SelectorIconos
          nombreCategoria={nombre.trim() || 'Nueva categoría'}
          inicial={iconKey}
          accion="Usar este icono"
          onAccion={(k) => { setIconKey(k); setSelector(null); }}
          onCerrar={() => setSelector(null)}
        />
      ) : null}
    </KeyboardAvoidingView>
  );
}

function Campo({ etiqueta, error, children }: { etiqueta: string; error?: string; children: React.ReactNode }) {
  const { tipo } = useEscala();
  const { c } = useTema();
  return (
    <View style={{ gap: espacio.s }}>
      <Text style={[tipo.footnote, { color: c.textSecondary, fontWeight: '600' }]}>{etiqueta}</Text>
      {children}
      {error ? <Text testID="alta-error-nombre" accessibilityRole="alert" style={[tipo.footnote, { color: c.criticalText }]}>{error}</Text> : null}
    </View>
  );
}

function FilaElegir(p: { testID: string; texto: string; icono?: React.ReactNode; deshabilitada?: boolean; onPress: () => void }) {
  const { tipo } = useEscala();
  const { c } = useTema();
  return (
    <Pressable
      testID={p.testID}
      accessibilityRole="button"
      accessibilityLabel={p.texto}
      disabled={p.deshabilitada}
      onPress={p.onPress}
      style={[s.elegir, { backgroundColor: c.surfacePrimary, borderColor: c.borderStandard }]}
    >
      {p.icono}
      <Text style={[tipo.body, { color: c.textPrimary, flex: 1 }]}>{p.texto}</Text>
      <Ionicons name="chevron-forward" size={18} color={c.textSecondary} />
    </Pressable>
  );
}

const s = StyleSheet.create({
  cab: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', paddingHorizontal: espacio.l, paddingBottom: espacio.s, borderBottomWidth: StyleSheet.hairlineWidth },
  form: { padding: espacio.l, gap: espacio.xl },
  input: { borderWidth: 1, borderRadius: radio.s, paddingHorizontal: espacio.m, minHeight: TACTIL_MIN + 4, minWidth: 0 },
  elegir: { flexDirection: 'row', alignItems: 'center', gap: espacio.m, borderWidth: 1, borderRadius: radio.s, paddingHorizontal: espacio.m, minHeight: TACTIL_MIN + 8 },
  aviso: { flexDirection: 'row', alignItems: 'flex-start', gap: espacio.s, borderRadius: radio.m, padding: espacio.m },
});
