// ============================================================
// GAPTO MOBILE 2027
// Fichero: tema.tsx
// Ruta: mobile/src/theme/tema.tsx
// Descripción: Proveedor de tema: Claro / Oscuro / Sistema (F09 DS-Q06). VS-01 sigue al sistema; la preferencia persistente pertenece a Ajustes.
// Versión: 0.1.0
// v0.2.0 (F06 T6 · Apariencia, lámina SET-APA v0.2; rama t6-apariencia, sin integrar): el proveedor aplica las preferencias
//   de Ajustes › Apariencia guardadas en el dispositivo (state/apariencia.ts): tema (Sistema por defecto), acento (catálogo
//   cerrado de tokens.ts; PENDIENTE DE DICTAMEN F09) y tamaño de texto (factor sobre DS-02, compensando `fontScale` del
//   sistema en las opciones fijas). Al cambiar algo, el contexto cambia y repintan sus consumidores sin desmontar la
//   navegación. `useApariencia` expone las preferencias y su cambio (se aplica al tocar). `forzar` sigue para los tests.
// Versión: 0.2.0
// v0.3.0 (ADENDA_10 Z2 y Z5; AJ-SET-APA-06 y comentarios de AJ-SET-APA-01): `cambiar` ya no guarda DENTRO del actualizador
//   de estado (que debe ser puro: Strict Mode lo puede invocar dos veces): calcula la elección nueva y la encola en un
//   guardador ordenado y coalescido (state/apariencia.ts). La hidratación inicial NO pisa una elección hecha antes de que
//   termine la carga. El contexto expone `estadoGuardado` y `reintentar` para no prometer un guardado que ha fallado.
//   Z5: la escala de texto NO se reescribe en su sitio: `aplicarFactorTexto` SELECCIONA una escala inmutable ya construida
//   (tokens.ts v0.3.1). Sigue siendo una selección GLOBAL de módulo (AJ-SET-APA-04 en STOP de la Adenda 10: aislarla por
//   proveedor exige cambiar la API de `tipo`/`importe` en 82 ficheros).
// Versión: 0.3.0
// ============================================================

import React, { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from 'react';
import { useColorScheme, useWindowDimensions } from 'react-native';

import { Apariencia, APARIENCIA_INICIAL, cargarApariencia, crearGuardador, EstadoGuardado, Guardador } from '../state/apariencia';
import { aplicarFactorTexto, Colores, coloresDe, Esquema, factorEfectivo } from './tokens';

interface Tema {
  esquema: Esquema;
  c: Colores;
  /** Factor aplicado a `tipo`/`importe` (1 con «Como el iPhone»). */
  factorTexto: number;
}

interface ContextoApariencia {
  apariencia: Apariencia;
  /** Esquema que da el sistema ahora (para «Sistema · Ahora: claro»). */
  esquemaSistema: Esquema;
  cambiar: (cambio: Partial<Apariencia>) => void;
  /** GUARDADO, GUARDANDO o ERROR (no se pudo escribir en el dispositivo; se aplica solo en esta sesión). */
  estadoGuardado: EstadoGuardado;
  reintentar: () => void;
}

const Ctx = createContext<Tema>({ esquema: 'light', c: coloresDe('light'), factorTexto: 1 });
const CtxApariencia = createContext<ContextoApariencia>({
  apariencia: APARIENCIA_INICIAL, esquemaSistema: 'light', cambiar: () => undefined, estadoGuardado: 'GUARDADO', reintentar: () => undefined,
});

export function ProveedorTema({ children, forzar, inicial }: { children: React.ReactNode; forzar?: Esquema; inicial?: Apariencia }) {
  const sistema = useColorScheme();
  const { fontScale } = useWindowDimensions();
  const [apariencia, setApariencia] = useState<Apariencia>(inicial ?? APARIENCIA_INICIAL);
  const [estadoGuardado, setEstadoGuardado] = useState<EstadoGuardado>('GUARDADO');
  // Última elección conocida (la que ve el usuario) y si ya ha elegido algo en esta sesión.
  const actual = useRef<Apariencia>(inicial ?? APARIENCIA_INICIAL);
  const elegido = useRef(false);
  const guardador = useRef<Guardador | null>(null);
  if (!guardador.current) guardador.current = crearGuardador(setEstadoGuardado);

  useEffect(() => {
    if (inicial) return;
    let vivo = true;
    void cargarApariencia().then((a) => {
      // La carga tardía no pisa una elección hecha mientras tanto.
      if (vivo && !elegido.current) {
        actual.current = a;
        setApariencia(a);
      }
    });
    return () => {
      vivo = false;
    };
  }, [inicial]);

  const cambiar = useCallback((cambio: Partial<Apariencia>) => {
    // Fuera del actualizador: se calcula, se fija y se encola UNA vez por toque (el actualizador queda puro).
    const nueva = { ...actual.current, ...cambio };
    actual.current = nueva;
    elegido.current = true;
    setApariencia(nueva);
    guardador.current?.guardar(nueva);
  }, []);
  const reintentar = useCallback(() => guardador.current?.reintentar(), []);

  const esquemaSistema: Esquema = sistema === 'dark' ? 'dark' : 'light';
  const esquema: Esquema = forzar ?? (apariencia.tema === 'CLARO' ? 'light' : apariencia.tema === 'OSCURO' ? 'dark' : esquemaSistema);
  const factorTexto = factorEfectivo(apariencia.tamano, fontScale);
  // Antes de pintar a los hijos se SELECCIONA la escala inmutable del factor vigente (no se muta ningún estilo).
  // Selección global de módulo: AJ-SET-APA-04 sigue abierto (STOP de la Adenda 10, ver handoff).
  aplicarFactorTexto(factorTexto);
  const tema = useMemo<Tema>(() => ({ esquema, c: coloresDe(esquema, apariencia.acento), factorTexto }), [esquema, apariencia.acento, factorTexto]);
  const ctxApariencia = useMemo<ContextoApariencia>(
    () => ({ apariencia, esquemaSistema, cambiar, estadoGuardado, reintentar }),
    [apariencia, esquemaSistema, cambiar, estadoGuardado, reintentar],
  );
  return (
    <CtxApariencia.Provider value={ctxApariencia}>
      <Ctx.Provider value={tema}>{children}</Ctx.Provider>
    </CtxApariencia.Provider>
  );
}

export function useTema(): Tema {
  return useContext(Ctx);
}

export function useApariencia(): ContextoApariencia {
  return useContext(CtxApariencia);
}
