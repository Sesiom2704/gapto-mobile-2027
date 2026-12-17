// ============================================================
// GAPTO MOBILE 2027
// Fichero: saldar.ts
// Ruta: mobile/src/api/saldar.ts
// Descripcion: cliente HTTP de A2 «Saldar» (F06-19). UNICO modulo del cliente que construye la URL `/saldar` (F-06). Lectura GET y escritura POST (MANUAL) de `/v1/terceros/{id}/saldar`; con `saldar_a2` apagado en el servidor responden 404 (H-S6). Solo lo usa SaldarScreen, que no se monta con el flag apagado: cero llamadas.
// Version: 0.1.0 (F06-19 · 1217i A2; pantallas ocultas)
// ============================================================

import { crearLlamada, type ConfigApi, type Respuesta } from './cliente';
import type { LecturaSaldar, PayloadSaldar, ResultadoSaldar } from '../domain/saldar';

export interface ClienteSaldar {
  leer(terceroId: string): Promise<Respuesta<LecturaSaldar>>;
  saldar(terceroId: string, payload: PayloadSaldar): Promise<Respuesta<ResultadoSaldar>>;
}

export function crearClienteSaldar(cfg: ConfigApi, fetchImpl: typeof fetch = fetch): ClienteSaldar {
  const llamar = crearLlamada(cfg, fetchImpl);
  const ruta = (id: string) => `/v1/terceros/${encodeURIComponent(id)}/saldar`;
  return {
    leer: (id) => llamar(ruta(id), { method: 'GET' }, false),
    saldar: (id, payload) => llamar(ruta(id), { method: 'POST', body: JSON.stringify(payload) }, true),
  };
}
