// ============================================================
// GAPTO MOBILE 2027
// Fichero: PatAuxiliar.tsx
// Ruta: mobile/src/screens/PatAuxiliar.tsx
// Descripción: Piezas comunes de las pantallas nuevas de Patrimonio de 1221 CLI («Te deben y debes» y Cuentas como pantalla): lectura única del resumen (`usarResumenPat`, la misma foto que el Resumen: neto, te deben y debes con un solo «hoy») y estado de carga con reintento. Sin lógica de dominio.
// Versión: 0.1.0 (F06 1221 CLI · decisiones 17aa y 17w, regla 17ao)
// ============================================================

import React, { useCallback, useEffect, useState } from 'react';
import { Pressable } from 'react-native';

import type { ClientePat, ResumenPat } from '../api/patrimonio_pat';
import { EstadoDato } from '../components/Basicos';
import { periodoUltimos12 } from '../domain/pat_vista';
import { TACTIL_MIN } from '../theme/tokens';

export type CargaPat<T> = { fase: 'CARGANDO' } | { fase: 'ERROR'; mensaje: string } | { fase: 'OK'; datos: T };

/** Lee el resumen compuesto (una foto) y permite releerlo deslizando o tras un cambio. */
export function usarResumenPat(pat: ClientePat, hoy: string) {
  const [carga, setCarga] = useState<CargaPat<ResumenPat>>({ fase: 'CARGANDO' });
  const [refrescando, setRefrescando] = useState(false);
  const periodo = periodoUltimos12(hoy);
  const leer = useCallback(async () => {
    const r = await pat.resumen(periodo.desde, periodo.hastaExclusiva);
    return r.tipo === 'OK' ? ({ fase: 'OK', datos: r.datos } as const) : ({ fase: 'ERROR', mensaje: r.mensaje } as const);
  }, [pat, periodo.desde, periodo.hastaExclusiva]);
  const cargar = useCallback(async () => {
    setCarga({ fase: 'CARGANDO' });
    setCarga(await leer());
  }, [leer]);
  const refrescar = useCallback(async () => {
    setRefrescando(true);
    setCarga(await leer());
    setRefrescando(false);
  }, [leer]);
  useEffect(() => {
    void cargar();
  }, [cargar]);
  return { carga, cargar, refrescando, refrescar };
}

/** Estado de carga con reintento (tocar el error vuelve a leer). */
export function EstadoCargaPat(p: { carga: { fase: 'CARGANDO' } | { fase: 'ERROR'; mensaje: string }; onReintentar: () => void; testID: string }) {
  return p.carga.fase === 'CARGANDO' ? (
    <EstadoDato testID={`${p.testID}-cargando`} estado="CARGANDO" />
  ) : (
    <Pressable testID={`${p.testID}-error`} accessibilityRole="button" onPress={p.onReintentar} style={{ minHeight: TACTIL_MIN }}>
      <EstadoDato estado="ERROR_CARGA" detalle={`${p.carga.mensaje} Tocar para reintentar.`} />
    </Pressable>
  );
}
