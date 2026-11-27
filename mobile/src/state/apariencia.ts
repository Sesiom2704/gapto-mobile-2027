// ============================================================
// GAPTO MOBILE 2027
// Fichero: apariencia.ts
// Ruta: mobile/src/state/apariencia.ts
// Descripción: Preferencias de Apariencia (SET-APA v0.2): tema, acento y tamaño de texto, guardadas SOLO en este dispositivo
//   (AsyncStorage). Sin API ni `preferencias_ui` (decisión 5 de F06-00_Decisiones_Moises_2026-11-27_T6_8b_y_SET-APA_v1.0).
//   Lectura tolerante: un valor ausente, desconocido o ilegible vuelve al de una instalación nueva (Sistema, Verde, Como el
//   iPhone); un fallo de escritura no impide aplicar el cambio en la sesión.
// Versión: 0.1.0 (F06 T6 · Apariencia, rama t6-apariencia; sin integrar)
// ============================================================

import AsyncStorage from '@react-native-async-storage/async-storage';

import { Acento, ACENTO_POR_DEFECTO, ACENTOS, TamanoTexto, TAMANOS_TEXTO } from '../theme/tokens';

export type PreferenciaTema = 'SISTEMA' | 'CLARO' | 'OSCURO';
export const TEMAS: readonly PreferenciaTema[] = ['SISTEMA', 'CLARO', 'OSCURO'];
export const NOMBRE_TEMA: Record<PreferenciaTema, string> = { SISTEMA: 'Sistema', CLARO: 'Claro', OSCURO: 'Oscuro' };

export interface Apariencia {
  tema: PreferenciaTema;
  acento: Acento;
  tamano: TamanoTexto;
}

export const APARIENCIA_INICIAL: Apariencia = { tema: 'SISTEMA', acento: ACENTO_POR_DEFECTO, tamano: 'IPHONE' };
export const CLAVE_APARIENCIA = 'gapto.apariencia.v1';

/** Normaliza lo leído: solo valores del catálogo cerrado; lo demás, el valor inicial. */
export function normalizar(x: unknown): Apariencia {
  const o = (x && typeof x === 'object' ? x : {}) as Record<string, unknown>;
  return {
    tema: TEMAS.includes(o.tema as PreferenciaTema) ? (o.tema as PreferenciaTema) : APARIENCIA_INICIAL.tema,
    acento: ACENTOS.includes(o.acento as Acento) ? (o.acento as Acento) : APARIENCIA_INICIAL.acento,
    tamano: TAMANOS_TEXTO.includes(o.tamano as TamanoTexto) ? (o.tamano as TamanoTexto) : APARIENCIA_INICIAL.tamano,
  };
}

export async function cargarApariencia(): Promise<Apariencia> {
  try {
    const t = await AsyncStorage.getItem(CLAVE_APARIENCIA);
    return t ? normalizar(JSON.parse(t)) : APARIENCIA_INICIAL;
  } catch {
    return APARIENCIA_INICIAL;
  }
}

export async function guardarApariencia(a: Apariencia): Promise<boolean> {
  try {
    await AsyncStorage.setItem(CLAVE_APARIENCIA, JSON.stringify(normalizar(a)));
    return true;
  } catch {
    return false;
  }
}
