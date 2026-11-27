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
// ============================================================

import React, { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react';
import { useColorScheme, useWindowDimensions } from 'react-native';

import { Apariencia, APARIENCIA_INICIAL, cargarApariencia, guardarApariencia } from '../state/apariencia';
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
}

const Ctx = createContext<Tema>({ esquema: 'light', c: coloresDe('light'), factorTexto: 1 });
const CtxApariencia = createContext<ContextoApariencia>({ apariencia: APARIENCIA_INICIAL, esquemaSistema: 'light', cambiar: () => undefined });

export function ProveedorTema({ children, forzar, inicial }: { children: React.ReactNode; forzar?: Esquema; inicial?: Apariencia }) {
  const sistema = useColorScheme();
  const { fontScale } = useWindowDimensions();
  const [apariencia, setApariencia] = useState<Apariencia>(inicial ?? APARIENCIA_INICIAL);

  useEffect(() => {
    if (inicial) return;
    let vivo = true;
    void cargarApariencia().then((a) => {
      if (vivo) setApariencia(a);
    });
    return () => {
      vivo = false;
    };
  }, [inicial]);

  const cambiar = useCallback((cambio: Partial<Apariencia>) => {
    setApariencia((prev) => {
      const nueva = { ...prev, ...cambio };
      void guardarApariencia(nueva);
      return nueva;
    });
  }, []);

  const esquemaSistema: Esquema = sistema === 'dark' ? 'dark' : 'light';
  const esquema: Esquema = forzar ?? (apariencia.tema === 'CLARO' ? 'light' : apariencia.tema === 'OSCURO' ? 'dark' : esquemaSistema);
  const factorTexto = factorEfectivo(apariencia.tamano, fontScale);
  // Antes de pintar a los hijos: `tipo`/`importe` se reescriben en su sitio con el factor vigente.
  aplicarFactorTexto(factorTexto);
  const tema = useMemo<Tema>(() => ({ esquema, c: coloresDe(esquema, apariencia.acento), factorTexto }), [esquema, apariencia.acento, factorTexto]);
  const ctxApariencia = useMemo<ContextoApariencia>(() => ({ apariencia, esquemaSistema, cambiar }), [apariencia, esquemaSistema, cambiar]);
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
