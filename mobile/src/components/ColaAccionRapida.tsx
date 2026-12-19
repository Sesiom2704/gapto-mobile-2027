// ============================================================
// GAPTO MOBILE 2027
// Fichero: ColaAccionRapida.tsx
// Ruta: mobile/src/components/ColaAccionRapida.tsx
// Descripción: COLA-AR v1.0 (F05 §70.A) en la app. `colaDe(cliente)` da la ÚNICA cola de la app para ese cliente (persistida con AsyncStorage, enganchada a AppState: en segundo plano no se envía nada; al volver se reanuda o se pregunta). `useAccionFinanciera` es lo que usan las pantallas con acciones rápidas financieras (F1 «Pendiente con», F2 «Recibido», F3 «Repetir hoy», F4/F5 previsiones de Inicio y Pendientes): al soltar compone la petición con una identidad nueva y la entrega a la cola; desmontar la pantalla no cancela ni adelanta nada. `AvisosCola` es el aviso global (A.4/A.5), visible en cualquier pantalla: «Cobrando… · Deshacer» con el tiempo restante; «Comprobando el cobro…» mientras se reconcilia; «No se ha guardado · Reintentar»; la pregunta «Enviar / Descartar» tras una ausencia; el motivo del servidor si se rechaza; y el ✓ con el resultado SOLO en CONFIRMADA. La raíz de la app monta un aviso global (`global`); si no hay ninguno montado (pruebas de una pantalla suelta), la pantalla pinta el suyo.
// Versión: 0.1.0 (F05-D056 paso 2, COLA-AR v1.0)
// Versión: 0.2.0 (pre-S2, AJ-F0507G8-02): el ejecutor da la IDENTIDAD de la cola, `<URL base>|<nombre del owner servido>` de `GET /v1/yo` (la misma lectura que antes hacía de comprobación de conexión; el servidor no expone otro identificador del owner), y el almacén guarda con la clave de esa identidad. Residuo documentado: dos owners con el mismo nombre en el mismo backend compartirían cola (la RLS sigue impidiendo escribir en el de otro).
// Versión: 0.3.0 (pre-S2, AJ-F0507G8-13): `manejarEstadoApp` trata «inactive» de iOS como ausencia, igual que «background».
// Versión: 0.5.0 (F06 T4 · D-C7-10, mandato 7041970a…; Q3-Hd v1.2 candidato): `ejecutorDe` envía `PAGO_CUOTA` a W-HIP-02 (`pagarCuotaHipoteca(financiación, número, payload)`, recurso «<financiación>/<número>») con los textos de rechazo de `hipoteca.ts`.
// Versión: 0.6.0 (F06-04a M3 (mandato 0e9c3045…, contrato v0.4 cc3e8185…)): `ejecutorDe` envía `COBRO_RENTA` a W2/W3 (`POST /v1/alquileres/cobro`, cliente de rentas asociado al de la app) con el payload congelado de la intención, y da `releerRenta` (L-REN-01 y el contrato) para la recuperación de §5.4. El aviso no cambia.
// Versión: 0.4.0 (F06-M1 Tokens, V1 con anillo (F06-D003; dictamen PT-01..PT-12 del 2026-11-05)): el ✓ del aviso flotante lleva un anillo de 2 px `onAccent` (opción C), igual que en AccionRapida.
// Versión: 0.7.0 (F06-04a M3 noche 07→08 (mandato f65023a8…, contrato v0.4.1 a82d4fd7…, decisión 07l)): DES-M3-02. El aviso de `COBRO_RENTA` pasa a la píldora única P11 (`PildoraP11`, clara y con texto oscuro): «Cobrando… · Deshacer», «Comprobando el cobro…», «✓ … cobrada» tras el 2xx (DES-M3-03: con el mes) y «! …» si se rechaza (B10b y «No disponible»; tocarla la cierra). La pregunta «Enviar / Descartar» y NO_ENVIADA siguen en la caja. PAGO_CUOTA y el resto de rutas no cambian (deuda N3 fuera de M3).
// Versión: 0.5.1 (ADENDA_13 C; AJ-SET-APA-04): `tipo`/`importe`/`escalarTexto` se leen con useEscala() (escala del proveedor, no global); migración mecánica, sin cambio de tamaños.
// Versión: 0.6.0 (F06 UXF N3 D3–D5, CONTRATO_N3_D3_D5_v0.4 (d3d0d3cf…2a5a) + ADENDA_CONTRATO_N3_v0.4-A (fcdba7cd…d61b); rama t6-n3-d3d5, sin integrar): N3 D4: el aviso CONFIRMADA pasa a una píldora clara (`surfacePrimary` con texto `textPrimary` en los dos temas) con el ✓ dentro, sin caja ni «Cerrar»; tocarla llama al mismo `cola.cerrar(k)`, con la etiqueta accesible «<texto del aviso>. Cerrar aviso». El cierre automático a los 4000 ms, la máquina de estados, RECHAZADA (caja, `alert`, «Cerrar»), NO_ENVIADA, EN_PLAZO y las preguntas no cambian.
// Versión: 0.8.0 (F06 0912D · integ-tren-b, mandato 190381b7…): integra con t6-apariencia-escala (useEscala, AJ-SET-APA-04); el código nuevo de M3 lee `tipo`/`importe` de useEscala igual que el resto; sin otro cambio.
// Versión: 0.8.1 (F06 0912D · integ-tren-b, mandato 190381b7…; AJ-SET-APA-04 sobre código de M3): `tipo`/`importe` se leen con useEscala(), como en la migración mecánica de escala; sin cambio de tamaños ni de comportamiento.
// Versión: 0.9.0 (F06 0912D · integ-tren-b, mandato 190381b7…): integra N3 D3–D5 (t6-n3-d3d5) con el historial ya integrado; sin otro cambio que la unión.
// Versión: 0.9.0 (F06-17 KO-SWIPE, decisión 17i; enmienda C1 «solo ACTIVAS» v0.9): `ejecutorDe.releerLista` (LR-KS sin caché), `AccionFinanciera.origenLista`, `onGestoNoDisponible`; la cuota no anuncia «Deshacer» hasta que nace la intención.
// Versión: 0.7.0-OP8 [numeración de la rama t6-t5-e5-op8; integrada en la 0.10.0] (F06 T5 · E5 op 8 mínima, parte B, B7; decisión C-6): `colaFianzaDe(cliente, fianza)` da la instancia de la PARTICIÓN DE FIANZAS de COLA-AR (`CONFIG_FIANZA`: almacén `gapto.cola_ar.fianza.v1:<identidad>`, BLOQUEADA durable, almacén ilegible bloqueante y clasificación de §3.6 C), con la MISMA identidad servida que la cola histórica y su propio ejecutor `ejecutorFianzaDe` (rutas FIANZA_R / FIANZA_D / FIANZA_V; recurso = el contrato). La cola histórica, `ejecutorDe` y `AvisosCola` no cambian: los avisos de la fianza se pintan en su ficha.
// Versión: 0.7.1-OP8 [numeración de la rama t6-t5-e5-op8; integrada en la 0.10.0] (F06 T5 · op 8, H-MAP-01; PROPUESTA_HMAP01 v0.1, pendiente de mandato N1): UNA sola autoridad de escritura sobre la partición de fianzas por proceso (`fianzaApp`). Si se pide con otro cliente de fianza, la anterior se RETIRA (se quita su oyente de AppState, deja de enviar y de escribir) y la nueva adopta el almacén solo cuando la anterior ha terminado de escribir. `retirarColaFianza()` (pruebas) retira la vigente. La cola histórica no cambia.
// Versión: 0.10.0 (F06 0912L tanda A · A4, rama ta-a4-fianzas, mandato 7c343d8b…; contrato §A4.1 bis): integra la op 8 v1 (ac821b5) con el historial de integ-tren-b @ 49b7048: `colaFianzaDe` (partición de fianzas, una autoridad por proceso) convive con useEscala y N3; historiales unidos, sin otro cambio que la unión.
// Versión: 0.11.0 (F06 1217t B4 [F06-27]; rebase de cand/1217i-b4 sobre main 202f333 + C1B): une las historias de main y de la rama B4 (op 8 fianza); sin otro cambio que la union.
// ============================================================

import { Ionicons } from '@expo/vector-icons';
import AsyncStorage from '@react-native-async-storage/async-storage';
import React, { useCallback, useEffect, useRef, useState, useSyncExternalStore } from 'react';
import { AccessibilityInfo, Animated, AppState, Pressable, StyleSheet, Text, View } from 'react-native';

import type { ClienteApi, Respuesta } from '../api/cliente';
import { configApi } from '../api/config';
import type { ClienteFianza } from '../api/fianza';
import { textoErrorHipoteca } from '../domain/hipoteca';
import { motivoRechazoPosicion } from '../domain/reparto';
import type { PayloadCobroRenta } from '../api/rentas';
import { recursosRentas, releerRenta } from '../state/rentasApp';
import {
  ColaAccionRapida,
  CONFIG_FIANZA,
  type AlmacenCola,
  type EjecutorCola,
  type IntencionCola,
  type LecturaLista,
  type NuevaIntencion,
  type OrigenLista,
  type RutaCola,
  type Temporizadores,
  type TextosCola,
} from '../state/colaAccionRapida';
import { useEscala, useTema } from '../theme/tema';
import { espacio, radio, TACTIL_MIN } from '../theme/tokens';

// ---------------------------------------------------------------- cola de la app
/** Ejecutor de la cola con el cliente de la app: una ruta por acción financiera. */
export function ejecutorDe(cliente: ClienteApi, base: string = configApi.baseUrl): EjecutorCola {
  return {
    enviar: async (i: IntencionCola): Promise<Respuesta<unknown>> => {
      const p = i.payload as never;
      const id = i.recursoId ?? '';
      switch (i.ruta) {
        case 'COBRO_POSICION':
        case 'PAGO_POSICION': {
          const r = await (i.ruta === 'COBRO_POSICION' ? cliente.cobrarPosicion(id, p) : cliente.pagarPosicion(id, p));
          return r.tipo === 'RECHAZADO' ? { ...r, mensaje: motivoRechazoPosicion(r.codigo) } : r;
        }
        case 'ABONO':
          return cliente.registrarAbono(id, p);
        case 'GASTO':
          return cliente.registrarGastoPagado(p);
        case 'INGRESO':
          return cliente.registrarIngresoCobrado(p);
        case 'TRANSFERENCIA':
          return cliente.registrarTransferencia(p);
        case 'NO_HUBO':
          return cliente.omitirPrevision(id, p);
        case 'PAGO_CUOTA': {
          // D-C7-10: W-HIP-02 con la misma intención en todo reenvío; el 2xx (también `idempotente: true`) confirma.
          const [fid, num] = id.split('/');
          const numero = Number(num);
          if (!cliente.pagarCuotaHipoteca || !fid || !Number.isInteger(numero) || numero < 1) {
            return { tipo: 'RECHAZADO', codigo: 'RUTA_DESCONOCIDA', mensaje: 'Esta acción no se puede enviar.' };
          }
          const r = await cliente.pagarCuotaHipoteca(fid, numero, p);
          return r.tipo === 'RECHAZADO' ? { ...r, mensaje: textoErrorHipoteca(r.codigo) ?? r.mensaje } : r;
        }
        case 'COBRO_RENTA':
          // F06-04a M3: W2/W3 con la intención y el payload congelados al deslizar; la misma en todo reenvío.
          return recursosRentas(cliente).rentas.cobrar(i.payload as unknown as PayloadCobroRenta);
        default:
          return { tipo: 'RECHAZADO', codigo: 'RUTA_DESCONOCIDA', mensaje: 'Esta acción no se puede enviar.' };
      }
    },
    releerRenta: (contratoId: string) => releerRenta(recursosRentas(cliente), contratoId),
    // KO-SWIPE · LR-KS: relectura SIN caché de la MISMA lista de la que salió el gesto; todas las secciones aplanadas
    // (el cliente exige exactamente una fila, §3.6 cond. 7). Cualquier fallo o forma inválida = FALLO (técnico).
    releerLista: async (origen: OrigenLista): Promise<LecturaLista> => {
      try {
        if (origen === 'INICIO') {
          const r = await cliente.inicioPrevisiones({ fresco: true });
          const d = r.tipo === 'OK' ? r.datos : null;
          if (!d || !Array.isArray(d.requiere_atencion?.primeras) || !Array.isArray(d.proximos)) return { tipo: 'FALLO' };
          return { tipo: 'OK', filas: [...d.requiere_atencion.primeras, ...d.proximos] };
        }
        const r = await cliente.pendientesPrevisiones({ fresco: true });
        const s = r.tipo === 'OK' ? r.datos?.secciones : null;
        if (!s || !Array.isArray(s.vencidas) || !Array.isArray(s.con_pago_parcial) || !Array.isArray(s.sin_fecha)) return { tipo: 'FALLO' };
        return { tipo: 'OK', filas: [...s.vencidas, ...s.con_pago_parcial, ...s.sin_fecha] };
      } catch {
        return { tipo: 'FALLO' };
      }
    },
    identidad: async () => {
      const r = await cliente.yo();
      return r.tipo === 'OK' ? `${base}|${r.datos.nombre ?? ''}` : null;
    },
    estadoPrevision: async (id: string) => {
      const r = await cliente.detallePrevision(id);
      return r.tipo === 'OK' ? r.datos.estado : null;
    },
  };
}

const almacenApp: AlmacenCola = {
  leer: (clave) => AsyncStorage.getItem(clave),
  escribir: (clave, t) => AsyncStorage.setItem(clave, t),
};
const temporizadoresApp: Temporizadores = {
  ahora: () => Date.now(),
  programar: (fn, ms) => setTimeout(fn, ms),
  cancelar: (t) => clearTimeout(t as ReturnType<typeof setTimeout>),
};

const colas = new WeakMap<ClienteApi, ColaAccionRapida>();

/**
 * AJ-F0507G8-13: el estado de la app que cuenta como ausencia. «background» y también «inactive» de iOS (centro de
 * control, llamada, selector de apps): nada se envía y, al volver con el plazo vencido, se pregunta. «active» vuelve.
 */
export function manejarEstadoApp(cola: ColaAccionRapida, estado: string): void {
  if (estado === 'background' || estado === 'inactive') cola.alSegundoPlano();
  else if (estado === 'active') cola.alPrimerPlano();
}

/** La cola de la app para un cliente (una sola por cliente; la app tiene uno). */
export function colaDe(cliente: ClienteApi): ColaAccionRapida {
  let cola = colas.get(cliente);
  if (!cola) {
    const nueva = new ColaAccionRapida(ejecutorDe(cliente), almacenApp, temporizadoresApp);
    cola = nueva;
    colas.set(cliente, nueva);
    AppState.addEventListener?.('change', (e) => manejarEstadoApp(nueva, e));
    void nueva.restaurar();
  }
  return cola;
}

// ---------------------------------------------------------------- partición de fianzas (C-6)
/** Ejecutor de la partición de fianzas: R, D y V con el cliente de la fianza; la identidad es la de la app. */
export function ejecutorFianzaDe(cliente: ClienteApi, fianza: ClienteFianza, base: string = configApi.baseUrl): EjecutorCola {
  return {
    enviar: async (i: IntencionCola): Promise<Respuesta<unknown>> => {
      const id = i.recursoId ?? '';
      const p = i.payload as never;
      if (!id) return { tipo: 'RECHAZADO', codigo: 'RUTA_DESCONOCIDA', mensaje: 'Esta acción no se puede enviar.' };
      if (i.ruta === 'FIANZA_R') return fianza.registrar(id, p);
      if (i.ruta === 'FIANZA_D') return fianza.depositar(id, p);
      if (i.ruta === 'FIANZA_V') return fianza.recuperar(id, p);
      return { tipo: 'RECHAZADO', codigo: 'RUTA_DESCONOCIDA', mensaje: 'Esta acción no se puede enviar.' };
    },
    identidad: async () => {
      const r = await cliente.yo();
      return r.tipo === 'OK' ? `${base}|${r.datos.nombre ?? ''}` : null;
    },
    estadoPrevision: async () => null,
  };
}

/** H-MAP-01: la ÚNICA autoridad de escritura sobre `gapto.cola_ar.fianza.v1:<identidad>` en el proceso. */
let fianzaApp: { fianza: ClienteFianza; cola: ColaAccionRapida; baja: () => void } | null = null;

/**
 * La partición de fianzas de COLA-AR (una sola instancia viva por proceso). Con el mismo cliente de fianza, la misma
 * instancia. Con otro, la anterior se retira (sin oyente de AppState, sin envíos ni escrituras nuevas) y la nueva solo
 * lee el almacén cuando la anterior ha terminado de escribir: nunca hay dos escritoras sobre la misma clave.
 */
export function colaFianzaDe(cliente: ClienteApi, fianza: ClienteFianza): ColaAccionRapida {
  if (fianzaApp && fianzaApp.fianza === fianza) return fianzaApp.cola;
  const anterior = fianzaApp;
  const nueva = new ColaAccionRapida(ejecutorFianzaDe(cliente, fianza), almacenApp, temporizadoresApp, CONFIG_FIANZA);
  if (anterior) {
    anterior.baja();
    nueva.esperarAntes(anterior.cola.retirar());
  }
  const sub = AppState.addEventListener?.('change', (e) => manejarEstadoApp(nueva, e));
  fianzaApp = { fianza, cola: nueva, baja: () => sub?.remove() };
  void nueva.restaurar();
  return nueva;
}

/** Solo pruebas: retira la autoridad vigente de la partición de fianzas (oyente incluido) y espera sus escrituras. */
export async function retirarColaFianza(): Promise<void> {
  const a = fianzaApp;
  fianzaApp = null;
  if (!a) return;
  a.baja();
  await a.cola.retirar();
}

/** Re-render con cada cambio de la cola. */
export function useIntenciones(cola: ColaAccionRapida): IntencionCola[] {
  const version = useRef(0);
  const sub = useCallback((avisar: () => void) => cola.suscribir(() => {
    version.current += 1;
    avisar();
  }), [cola]);
  useSyncExternalStore(sub, () => version.current);
  return cola.intenciones();
}

// ---------------------------------------------------------------- pantallas
/** Una acción rápida financiera: la petición se compone con la identidad nueva del swipe. */
export interface AccionFinanciera {
  clave: string;
  ruta: RutaCola;
  recursoId: string | null;
  textos: TextosCola;
  componer: (intencionId: string) => Record<string, unknown> & { intencion_id: string };
  /** KO-SWIPE: solo `PAGO_CUOTA`; lista de la que salió el gesto. */
  origenLista?: OrigenLista;
}

let avisosGlobales = 0;

export function useAccionFinanciera(p: {
  cliente: ClienteApi;
  nuevoId: () => string;
  /** Tras una confirmación: la pantalla vuelve a leer. */
  onHecha: () => void | Promise<void>;
  /** KO-SWIPE: el gesto de una cuota no llegó a encolarse (LR-KS-E negativa o no comprobada). */
  onGestoNoDisponible?: (clave: string, mensaje: string) => void;
}) {
  const cola = colaDe(p.cliente);
  useIntenciones(cola);
  const onHecha = useRef(p.onHecha);
  onHecha.current = p.onHecha;
  // Desmontar solo deja de escuchar: la intención sigue en la cola (A.4), sin cancelarse ni adelantarse.
  useEffect(() => cola.alConfirmarse(() => void onHecha.current()), [cola]);
  const onNoDisponible = useRef(p.onGestoNoDisponible);
  onNoDisponible.current = p.onGestoNoDisponible;
  useEffect(() => cola.alGestoNoDisponible((c, m) => {
    AccessibilityInfo.announceForAccessibility?.(m);
    onNoDisponible.current?.(c, m);
  }), [cola]);

  const lanzar = useCallback((a: AccionFinanciera): boolean => {
    if (cola.oculta(a.clave)) return false; // doble swipe: una sola intención
    const intencionId = p.nuevoId();
    const ok = cola.lanzar({ clave: a.clave, ruta: a.ruta, recursoId: a.recursoId, textos: a.textos, payload: a.componer(intencionId), origenLista: a.origenLista } as NuevaIntencion);
    // KO-SWIPE: la cuota solo nace tras LR-KS-E; no se anuncia «Deshacer» antes de que exista la intención.
    if (ok && a.ruta !== 'PAGO_CUOTA') AccessibilityInfo.announceForAccessibility?.(`${a.textos.enCurso}. Deshacer durante 5 segundos`);
    return ok;
  }, [cola, p.nuevoId]);

  return {
    lanzar,
    oculta: (clave: string) => cola.oculta(clave),
    /** Sin aviso global montado (pantalla suelta), la pantalla pinta el suyo. */
    avisos: <AvisosCola cola={cola} />,
  };
}

// ---------------------------------------------------------------- aviso global
/** Lo que dice el aviso de una intención en cada estado (A.5). Ni ✓ ni «Saldado» antes de CONFIRMADA. */
export function textoAviso(i: IntencionCola): string {
  if (i.estado === 'EN_PLAZO') return i.pregunta ? i.textos.pendiente : i.textos.enCurso;
  if (i.estado === 'PENDIENTE_DE_ENVIO' || i.estado === 'ENVIADA') return i.textos.enCurso;
  if (i.estado === 'RESULTADO_DESCONOCIDO') return i.textos.comprobando;
  if (i.estado === 'NO_ENVIADA') return `No se ha guardado · ${i.textos.enCurso.replace(/…/u, '')}`;
  return i.mensaje ?? '';
}

/** Tiempo de cierre automático del aviso de una confirmación. */
export const CIERRE_CONFIRMADA_MS = 4000;

export function AvisosCola(p: { cola: ColaAccionRapida; global?: boolean }) {
  const { tipo } = useEscala();
  const { c } = useTema();
  const lista = useIntenciones(p.cola);
  useEffect(() => {
    if (!p.global) return;
    avisosGlobales += 1;
    return () => {
      avisosGlobales -= 1;
    };
  }, [p.global]);
  const confirmadas = lista.filter((i) => i.estado === 'CONFIRMADA').map((i) => i.clave).join('|');
  useEffect(() => {
    if (!confirmadas) return;
    const t = setTimeout(() => confirmadas.split('|').forEach((k) => p.cola.cerrar(k)), CIERRE_CONFIRMADA_MS);
    return () => clearTimeout(t);
  }, [confirmadas, p.cola]);
  // El de una pantalla cede ante el global: un único aviso en toda la app.
  if (lista.length === 0 || (!p.global && avisosGlobales > 0)) return null;
  const texto = [tipo.subheadline, { color: c.background, flexShrink: 1 }];
  return (
    <View testID="avisos-rapida" pointerEvents="box-none" accessibilityLiveRegion="polite" style={s.avisos}>
      {lista.map((i) => {
        const k = i.clave;
        // F06-04a M3 · DES-M3-02 (§9.12): el cobro de una renta usa la píldora única P11 (en plazo, comprobando, cobrada,
        // rechazada y «No disponible»); la pregunta tras una ausencia y NO_ENVIADA siguen en la caja. Las demás rutas
        // (también PAGO_CUOTA) no cambian.
        if (usaPildoraP11(i)) return <PildoraP11 key={k} i={i} cola={p.cola} />;
        const confirmada = i.estado === 'CONFIRMADA';
        const final = confirmada || i.estado === 'RECHAZADA';
        const plazo = i.estado === 'EN_PLAZO' && !i.pregunta;
        if (confirmada) {
          // N3 D4 (P11 v1.0 B2–B3; N3-Q2 a y N3-Q4 a): SOLO CONFIRMADA es una píldora clara (surfacePrimary/textPrimary)
          // con el ✓ dentro, sin caja ni «Cerrar»; tocarla cierra ESA intención con el mismo `cerrar(k)`, y el
          // temporizador de CIERRE_CONFIRMADA_MS no cambia. La etiqueta accesible conserva el texto del aviso.
          return (
            <Pressable key={k} testID={`aviso-rapida-${k}`} accessibilityRole="button" accessibilityLabel={`${textoAviso(i)}. Cerrar aviso`}
              onPress={() => p.cola.cerrar(k)} style={[s.pildora, { backgroundColor: c.surfacePrimary }]}>
              <View style={s.fila}>
                <View testID={`aviso-rapida-${k}-ok`} style={[s.ok, { backgroundColor: c.accent, borderWidth: 2, borderColor: c.onAccent }]}>
                  <Ionicons name="checkmark" size={15} color={c.onAccent} />
                </View>
                <Text testID={`aviso-rapida-${k}-texto`} numberOfLines={3} style={[tipo.subheadline, { color: c.textPrimary, flexShrink: 1 }]}>{textoAviso(i)}</Text>
              </View>
            </Pressable>
          );
        }
        return (
          <View key={k} testID={`aviso-rapida-${k}`} accessibilityRole={i.estado === 'RECHAZADA' ? 'alert' : undefined}
            style={[final || i.pregunta || i.estado === 'NO_ENVIADA' ? s.caja : s.pildora, { backgroundColor: c.textPrimary }]}>
            <View style={s.fila}>
              {confirmada ? (
                <View testID={`aviso-rapida-${k}-ok`} style={[s.ok, { backgroundColor: c.accent, borderWidth: 2, borderColor: c.onAccent }]}>
                  <Ionicons name="checkmark" size={15} color={c.onAccent} />
                </View>
              ) : null}
              <Text testID={`aviso-rapida-${k}-texto`} numberOfLines={3} style={texto}>{textoAviso(i)}</Text>
              {plazo ? <Deshacer k={k} vence={i.vence} onPress={() => p.cola.deshacer(k)} /> : null}
            </View>
            {i.pregunta ? (
              <View style={s.botones}>
                <BotonAviso testID={`aviso-rapida-${k}-descartar`} titulo="Descartar" onPress={() => p.cola.descartar(k)} />
                <BotonAviso testID={`aviso-rapida-${k}-enviar`} titulo="Enviar" onPress={() => p.cola.enviarTrasAusencia(k)} />
              </View>
            ) : null}
            {i.estado === 'NO_ENVIADA' ? (
              <View style={s.botones}>
                <BotonAviso testID={`aviso-rapida-${k}-descartar`} titulo="Descartar" onPress={() => p.cola.descartar(k)} />
                <BotonAviso testID={`aviso-rapida-${k}-reintentar`} titulo="Reintentar" onPress={() => p.cola.reintentar(k)} />
              </View>
            ) : null}
            {final ? (
              <View style={s.botones}>
                <BotonAviso testID={`aviso-rapida-${k}-cerrar`} titulo="Cerrar" onPress={() => p.cola.cerrar(k)} />
              </View>
            ) : null}
          </View>
        );
      })}
    </View>
  );
}

/** DES-M3-02: la píldora P11 solo para el cobro de una renta y fuera de la pregunta y de NO_ENVIADA. */
export function usaPildoraP11(i: Pick<IntencionCola, 'ruta' | 'estado' | 'pregunta'>): boolean {
  return i.ruta === 'COBRO_RENTA' && !i.pregunta && i.estado !== 'NO_ENVIADA';
}

/**
 * Píldora única P11 v1.0 (B2–B3; REN B1, B1b y B10b): clara y con texto oscuro; primero «Cobrando… · Deshacer» con su
 * anillo, «Comprobando el cobro…» mientras se reconcilia y, en la MISMA píldora, «✓ … cobrada» tras el 2xx o «! …»
 * si se rechaza (tocarla la cierra). Sin caja ni «Cerrar».
 */
function PildoraP11(p: { i: IntencionCola; cola: ColaAccionRapida }) {
  const { c } = useTema();
  const { tipo } = useEscala();
  const { i } = p;
  const k = i.clave;
  const confirmada = i.estado === 'CONFIRMADA';
  const rechazada = i.estado === 'RECHAZADA';
  const plazo = i.estado === 'EN_PLAZO';
  const contenido = (
    <>
      {confirmada ? (
        <View testID={`aviso-rapida-${k}-ok`} style={[s.ok, { backgroundColor: c.accent }]}>
          <Ionicons name="checkmark" size={15} color={c.onAccent} />
        </View>
      ) : null}
      {rechazada ? (
        <View testID={`aviso-rapida-${k}-rechazo`} style={[s.ok, { backgroundColor: c.warning }]}>
          <Text style={[tipo.subheadline, { color: c.onAccent, fontWeight: '700' }]}>!</Text>
        </View>
      ) : null}
      <Text testID={`aviso-rapida-${k}-texto`} numberOfLines={3} style={[tipo.subheadline, { color: c.textPrimary, flexShrink: 1 }]}>{textoAviso(i)}</Text>
      {plazo ? <Deshacer k={k} vence={i.vence} claro onPress={() => p.cola.deshacer(k)} /> : null}
    </>
  );
  const estilo = [s.pildoraP11, { backgroundColor: c.surfacePrimary, borderColor: c.borderDefault }];
  if (rechazada) {
    return (
      <Pressable testID={`aviso-rapida-${k}`} accessibilityRole="alert" accessibilityHint="Toca para cerrar" onPress={() => p.cola.cerrar(k)} style={estilo}>
        {contenido}
      </Pressable>
    );
  }
  return <View testID={`aviso-rapida-${k}`} style={estilo}>{contenido}</View>;
}

/** «Deshacer» con el anillo que se vacía en el tiempo RESTANTE (sigue tras navegar o volver a la app). */
function Deshacer(p: { k: string; vence: number; onPress: () => void; claro?: boolean }) {
  const { tipo } = useEscala();
  const { c } = useTema();
  const restante = Math.max(0, p.vence - Date.now());
  const segundos = Math.ceil(restante / 1000);
  return (
    <Pressable testID={`aviso-rapida-${p.k}-deshacer`} accessibilityRole="button" accessibilityLabel={`Deshacer, quedan ${segundos} segundos`}
      hitSlop={8} onPress={p.onPress} style={s.deshacer}>
      <View pointerEvents="none" style={[StyleSheet.absoluteFill, s.deshacerFondo, { backgroundColor: p.claro ? c.accent : c.background }]} />
      <AnilloDeshacer restanteMs={restante} color={p.claro ? c.accentText : c.accentSurface} pista={c.textSecondary} />
      <Text style={[tipo.subheadline, { color: p.claro ? c.accentText : c.background, fontWeight: '600' }]}>Deshacer</Text>
    </Pressable>
  );
}

function AnilloDeshacer(p: { restanteMs: number; color: string; pista: string }) {
  const inicio = useRef(Math.min(1, p.restanteMs / 5000)).current;
  const resto = useRef(new Animated.Value(inicio)).current;
  useEffect(() => {
    const a = Animated.timing(resto, { toValue: 0, duration: Math.max(0, p.restanteMs), useNativeDriver: false });
    a.start();
    return () => a.stop();
    // Una sola animación por montaje: el tiempo restante se fija al montar.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [resto]);
  const giroDerecha = resto.interpolate({ inputRange: [0, 0.5, 1], outputRange: ['-135deg', '45deg', '45deg'] });
  const giroIzquierda = resto.interpolate({ inputRange: [0, 0.5, 1], outputRange: ['-135deg', '-135deg', '45deg'] });
  const arco = { borderColor: 'transparent', borderWidth: ANILLO_GROSOR };
  return (
    <View testID="anillo-deshacer" style={s.anillo}>
      <View style={[s.anilloPista, { borderColor: p.pista }]} />
      <View style={[s.mitad, { left: ANILLO / 2 }]}>
        <Animated.View style={[s.arco, { left: -ANILLO / 2 }, arco, { borderTopColor: p.color, borderRightColor: p.color, transform: [{ rotate: giroDerecha }] }]} />
      </View>
      <View style={[s.mitad, { left: 0 }]}>
        <Animated.View style={[s.arco, arco, { borderBottomColor: p.color, borderLeftColor: p.color, transform: [{ rotate: giroIzquierda }] }]} />
      </View>
    </View>
  );
}

function BotonAviso(p: { testID: string; titulo: string; onPress: () => void }) {
  const { tipo } = useEscala();
  const { c } = useTema();
  return (
    <Pressable testID={p.testID} accessibilityRole="button" accessibilityLabel={p.titulo} onPress={p.onPress} hitSlop={8} style={s.botonAviso}>
      <Text style={[tipo.subheadline, { color: c.background, fontWeight: '700' }]}>{p.titulo}</Text>
    </Pressable>
  );
}

const ANILLO = 20;
const ANILLO_GROSOR = 2.5;

const s = StyleSheet.create({
  avisos: { position: 'absolute', left: espacio.l, right: espacio.l, bottom: espacio.l, gap: espacio.s, alignItems: 'center' },
  pildora: { borderRadius: radio.pill, paddingVertical: 7, paddingLeft: 12, paddingRight: 7, maxWidth: '100%', overflow: 'hidden', opacity: 0.94 },
  pildoraP11: { flexDirection: 'row', alignItems: 'center', gap: espacio.s, borderRadius: radio.pill, borderWidth: StyleSheet.hairlineWidth, paddingVertical: 7, paddingLeft: 12, paddingRight: 7, maxWidth: '100%', overflow: 'hidden' },
  caja: { alignSelf: 'stretch', borderRadius: radio.l, paddingHorizontal: espacio.l, paddingVertical: espacio.s, gap: espacio.xs, opacity: 0.96 },
  fila: { flexDirection: 'row', alignItems: 'center', gap: espacio.s },
  ok: { width: 26, height: 26, borderRadius: 13, alignItems: 'center', justifyContent: 'center' },
  deshacer: { flexDirection: 'row', alignItems: 'center', gap: 6, borderRadius: radio.pill, paddingVertical: 6, paddingLeft: 6, paddingRight: 12, minHeight: 32, overflow: 'hidden' },
  deshacerFondo: { opacity: 0.14, borderRadius: radio.pill },
  anillo: { width: ANILLO, height: ANILLO },
  anilloPista: { position: 'absolute', width: ANILLO, height: ANILLO, borderRadius: ANILLO / 2, borderWidth: ANILLO_GROSOR, opacity: 0.35 },
  mitad: { position: 'absolute', top: 0, width: ANILLO / 2, height: ANILLO, overflow: 'hidden' },
  arco: { position: 'absolute', top: 0, width: ANILLO, height: ANILLO, borderRadius: ANILLO / 2 },
  botones: { flexDirection: 'row', justifyContent: 'flex-end', gap: espacio.l },
  botonAviso: { minHeight: TACTIL_MIN, justifyContent: 'center' },
});
