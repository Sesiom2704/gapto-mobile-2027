// ============================================================
// GAPTO MOBILE 2027
// Fichero: invalidacionClasificaciones.ts
// Ruta: mobile/src/state/invalidacionClasificaciones.ts
// Descripción: U-10 (F06 0912K; contrato CAT-CLAS v0.2): cualquier escritura en el árbol de clasificaciones (crear,
//   renombrar, mover, desactivar o reactivar) con éxito o con resultado INDETERMINADO invalida en el cliente el árbol,
//   las fichas de terceros cargadas, los selectores de asignación y los listados que muestran clasificaciones. Es un
//   contador de generación en memoria: quien muestra clasificaciones relee cuando cambia (y la ficha del tercero relee
//   al ganar el foco, que sin librería de navegación es al montarse). Prohibido subir la versión de los terceros: aquí
//   no se escribe nada en el servidor.
// Versión: 0.1.0 (F06 0912K CAT-CLAS, implementación a riesgo; decisión 09w)
// ============================================================

import { useEffect, useState } from 'react';

let generacion = 0;
const oyentes = new Set<(g: number) => void>();

export function generacionClasificaciones(): number {
  return generacion;
}

export function invalidarClasificaciones(): void {
  generacion += 1;
  for (const o of [...oyentes]) o(generacion);
}

/** Tras una orden del árbol: invalida si fue OK o INDETERMINADO (un rechazo no cambió nada). */
export function invalidarSiProcede(tipo: 'OK' | 'RECHAZADO' | 'INDETERMINADO'): void {
  if (tipo === 'OK' || tipo === 'INDETERMINADO') invalidarClasificaciones();
}

export function useGeneracionClasificaciones(): number {
  const [g, setG] = useState(generacion);
  useEffect(() => {
    oyentes.add(setG);
    setG(generacion);
    return () => { oyentes.delete(setG); };
  }, []);
  return g;
}
