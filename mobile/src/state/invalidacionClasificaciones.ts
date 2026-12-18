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
// Versión: 0.2.0 (F06 0912K2 CAT-CLAS, contrato v0.3 D-05 / BINT-V21-14; dictamen 10 R-V21-06): `lectorVigente` — una
//   lectura solo se instala si, al responder, sigue siendo la ÚLTIMA lanzada por quien la pidió y no ha habido una
//   invalidación desde que salió: la respuesta tardía de una lectura anterior a una escritura no reinstala una
//   representación obsoleta.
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

/** BINT-V21-14: `empezar()` al lanzar una lectura; la función devuelta dice si su respuesta aún se puede instalar. */
export function lectorVigente(): { empezar(): () => boolean } {
  let ultima = 0;
  return {
    empezar() {
      const n = ++ultima;
      const g = generacion;
      return () => n === ultima && g === generacion;
    },
  };
}
