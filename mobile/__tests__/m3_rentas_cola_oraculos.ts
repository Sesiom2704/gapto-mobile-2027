// ============================================================
// GAPTO MOBILE 2027
// Fichero: m3_rentas_cola_oraculos.ts
// Ruta: mobile/__tests__/m3_rentas_cola_oraculos.ts
// Descripción: Oráculos de la ruta `COBRO_RENTA` de COLA-AR (F06-04a M3; contrato v0.4 §5.2, §5.4, §9.6, §9.7.5 y §9.8). Cada oráculo recibe la CLASE de la cola (la real o una mutada por el arnés) y monta: el ejecutor REAL de la app (`ejecutorDe`) con un W2/W3 simulado que aplica su idempotencia por intención (mismo payload → 2xx `idempotente`, con `modo` W2 en el replay; versión o estado distintos → 409 VERSION_DESFASADA, sin escribir), una W6 simulada que cancela la previsión con `CANCELADA_POR_TERMINACION`, la relectura L-REN-01 + contrato, un almacén en memoria y un reloj simulado que cruza la medianoche. Lanzan un error si el comportamiento no es el del contrato. Sin red real.
// Versión: 0.1.0 (F06-04a M3 (mandato 0e9c3045…, contrato v0.4 cc3e8185…))
// ============================================================

import type { ClienteApi, Respuesta } from '../src/api/cliente';
import type { ClienteContratos } from '../src/api/contratos';
import { crearClienteRentas, type ClienteRentas, type PayloadCobroRenta, type RamaCierre } from '../src/api/rentas';
import { ejecutorDe, textoAviso } from '../src/components/ColaAccionRapida';
import { congelarCobro } from '../src/domain/rentas';
import { textosCobroRenta } from '../src/domain/textosCola';
import type { AlmacenCola, ColaAccionRapida, NuevaIntencion, Temporizadores } from '../src/state/colaAccionRapida';
import { asociarRentas } from '../src/state/rentasApp';
import { admision, CONTRATO, HOY, prevision, PREV, renta } from './m3_rentas_fixtures';

export type ClaseCola = new (e: ReturnType<typeof ejecutorDe>, a: AlmacenCola, t: Temporizadores) => ColaAccionRapida;

export const PLAZO = 5000;
/** 23:59:58 del día de HOY (hora local simulada: solo cuenta que el reloj cruza la medianoche). */
export const CASI_MEDIANOCHE = Date.UTC(2026, 11, 7, 23, 59, 58);

class Reloj implements Temporizadores {
  constructor(public t = CASI_MEDIANOCHE) {}
  private cola: { id: number; en: number; fn: () => void }[] = [];
  private sig = 0;
  ahora = () => this.t;
  programar = (fn: () => void, ms: number) => {
    const id = ++this.sig;
    this.cola.push({ id, en: this.t + ms, fn });
    return id;
  };
  cancelar = (id: unknown) => {
    this.cola = this.cola.filter((x) => x.id !== id);
  };
  async avanzar(ms: number) {
    const fin = this.t + ms;
    for (;;) {
      this.cola.sort((a, b) => a.en - b.en);
      const x = this.cola[0];
      if (!x || x.en > fin) break;
      this.cola.shift();
      this.t = x.en;
      x.fn();
      await asentar();
    }
    this.t = fin;
    await asentar();
  }
}
export const asentar = async () => {
  for (let i = 0; i < 40; i++) await Promise.resolve();
};
class Almacen implements AlmacenCola {
  datos = new Map<string, string>();
  leer = async (k: string) => this.datos.get(k) ?? null;
  escribir = async (k: string, t: string) => {
    this.datos.set(k, t);
  };
}

/** W2/W3, W6 y L-REN-01 simulados para una previsión de renta. */
export class ServidorRentas {
  estado = 'ABIERTA';
  rama: RamaCierre | null = null;
  version = 3;
  cubierto = '0.00';
  fechaFinReal: string | null = null;
  hechos = new Map<string, string>();
  posts: PayloadCobroRenta[] = [];
  lecturas = 0;
  falloRelectura = false;
  guion: ('PIERDE' | 'NO_LLEGA' | 'NORMAL')[] = [];

  private aplicar(p: PayloadCobroRenta): Respuesta<unknown> {
    const cuerpo = JSON.stringify(p);
    const previo = this.hechos.get(p.intencion_id);
    if (previo !== undefined) {
      if (previo !== cuerpo) return { tipo: 'RECHAZADO', codigo: 'IDENTIDAD_REUTILIZADA_CON_OTRA_INTENCION', mensaje: 'Este registro ya existe con otros datos. No se ha guardado nada nuevo.' };
      return { tipo: 'OK', datos: this.resultado(p, 'W2', true) }; // replay: modo W2 (contrato §3)
    }
    if (this.estado !== 'ABIERTA' || this.version !== p.prevision_row_version) {
      return { tipo: 'RECHAZADO', codigo: 'VERSION_DESFASADA', mensaje: 'Este registro ha cambiado mientras lo corregías. Tus cambios no se han aplicado.' };
    }
    this.hechos.set(p.intencion_id, cuerpo);
    this.estado = 'REALIZADA';
    this.rama = 'COBRADA';
    this.cubierto = p.importe;
    this.version += 1;
    return { tipo: 'OK', datos: this.resultado(p, 'W3', false) };
  }
  private resultado(p: PayloadCobroRenta, modo: string, idempotente: boolean) {
    return { hecho_id: p.intencion_id, prevision_id: p.prevision_id, modo, idempotente, atribuciones: [{ actor_id: 'yo', importe: p.importe }], obligaciones: [],
      actores: [{ actor_id: 'yo', propio: true, tercero_id: null, nombre: 'Tú' }] };
  }
  /** Otra intención (otra pantalla, otro aparato) cobra la misma previsión. */
  cobroAjeno() {
    this.aplicar({ intencion_id: 'ajena', contrato_id: CONTRATO, prevision_id: PREV, prevision_row_version: this.version, cuenta_id: 'k2', fecha_cobro: HOY, importe: '561.00', obligaciones: [] });
  }
  /** W6: termina el contrato y cancela la previsión (atribuida a W6) si no tiene cobros. */
  terminar(fin = '2027-05-31') {
    if (this.hechos.size > 0) return 'TERMINACION_CON_COBROS_POSTERIORES';
    this.estado = 'CANCELADA';
    this.rama = 'CANCELADA_POR_TERMINACION';
    this.version += 1;
    this.fechaFinReal = fin;
    return 'OK';
  }
  /** Cambio de versión ajeno a W6 (recálculo): cancelada sin vínculo con la terminación. */
  cancelarOtraCausa() {
    this.estado = 'CANCELADA';
    this.rama = 'CANCELADA_OTRA';
    this.version += 1;
  }
  rentas(): ClienteRentas {
    return {
      sonda: async () => true,
      renta: async () => {
        this.lecturas += 1;
        if (this.falloRelectura) return { tipo: 'INDETERMINADO', mensaje: '' };
        return { tipo: 'OK', datos: renta([prevision({ estado: this.estado, rama_cierre: this.rama, row_version: this.version, cubierto: this.cubierto, acciones: this.estado === 'ABIERTA' ? ['COBRAR'] : [] })]) };
      },
      admisionCobro: async () => ({ tipo: 'OK', datos: admision({ propuesta: { ...admision().propuesta!, row_version: this.version } }) }),
      tareas: async () => ({ tipo: 'OK', datos: { dia_funcional: HOY, tareas: [] } }),
      repartoCuenta: async () => ({ tipo: 'INDETERMINADO', mensaje: '' }),
      altaRenta: async () => ({ tipo: 'INDETERMINADO', mensaje: '' }),
      cobrar: async (p) => {
        this.posts.push(JSON.parse(JSON.stringify(p)));
        const paso = this.guion.shift() ?? 'NORMAL';
        if (paso === 'NO_LLEGA') return { tipo: 'INDETERMINADO', mensaje: '' };
        const r = this.aplicar(p);
        return (paso === 'PIERDE' ? { tipo: 'INDETERMINADO', mensaje: '' } : r) as never;
      },
      perdonar: async () => ({ tipo: 'INDETERMINADO', mensaje: '' }),
      prorrogar: async () => ({ tipo: 'INDETERMINADO', mensaje: '' }),
      terminar: async () => ({ tipo: 'INDETERMINADO', mensaje: '' }),
    };
  }
  contratos(): ClienteContratos {
    return { contrato: async () => ({ tipo: 'OK', datos: { contrato: { nombre: 'ALLE', fecha_fin_real: this.fechaFinReal } } }) } as unknown as ClienteContratos;
  }
}

function clienteApp(owner = 'A'): ClienteApi {
  return {
    yo: async () => ({ tipo: 'OK', datos: { nombre: owner } }),
    detallePrevision: async () => {
      throw new Error('el cobro de una renta nunca se confirma leyendo la previsión genérica');
    },
  } as unknown as ClienteApi;
}

let n = 0;
const nuevoId = () => `00000000-0000-4000-8000-${String(++n).padStart(12, '0')}`;

/** La intención que entrega el gesto (fila 7): payload congelado al deslizar con la admisión vigente. */
export function intencionGesto(version = 3): NuevaIntencion {
  const a = admision({ propuesta: { ...admision().propuesta!, row_version: version } });
  return { clave: PREV, ruta: 'COBRO_RENTA', recursoId: PREV, textos: textosCobroRenta('Renta ALLE', '561.00'),
    payload: congelarCobro(a, nuevoId()) as unknown as NuevaIntencion['payload'] };
}

export function montar(Cola: ClaseCola, s = new ServidorRentas(), almacen = new Almacen(), reloj = new Reloj(), cliente = clienteApp()) {
  asociarRentas(cliente, { rentas: s.rentas(), contratos: s.contratos() });
  const cola = new Cola(ejecutorDe(cliente, 'http://x'), almacen, reloj);
  void cola.restaurar();
  return { s, almacen, reloj, cola, cliente };
}

function igual(a: unknown, b: unknown, que: string): void {
  if (JSON.stringify(a) !== JSON.stringify(b)) throw new Error(`${que}: esperado ${JSON.stringify(b)}, obtenido ${JSON.stringify(a)}`);
}
function cierto(c: boolean, que: string): void {
  if (!c) throw new Error(que);
}

export const ORACULOS_COLA: Record<string, (Cola: ClaseCola) => Promise<void>> = {
  'Q1 · cero POST al deslizar y en el plazo; confirmación SOLO tras el servidor; cruce de medianoche conserva la fecha': async (Cola) => {
    const { s, reloj, cola } = montar(Cola);
    await asentar();
    const i = intencionGesto();
    cola.lanzar(i);
    await reloj.avanzar(PLAZO - 1);
    igual(s.posts.length, 0, 'ningún POST durante «Deshacer»');
    cierto(cola.get(PREV)?.estado === 'EN_PLAZO', 'sigue en plazo');
    cierto(!/cobrada/.test(textoAviso(cola.get(PREV)!)), 'nada de «cobrada» antes del servidor');
    await reloj.avanzar(1);
    igual(s.posts.length, 1, 'un POST al vencer');
    igual(s.posts[0], i.payload, 'el payload congelado, tal cual');
    igual(s.posts[0].fecha_cobro, HOY, 'la fecha fijada antes de medianoche se conserva');
    igual(cola.get(PREV)?.estado, 'CONFIRMADA', 'confirmada por el 2xx');
    igual(cola.get(PREV)?.mensaje, 'Renta ALLE cobrada · 561,00 €', 'B1b');
  },
  'Q2 · Deshacer: nunca sale nada': async (Cola) => {
    const { s, reloj, cola } = montar(Cola);
    await asentar();
    cola.lanzar(intencionGesto());
    await reloj.avanzar(2000);
    cola.deshacer(PREV);
    await reloj.avanzar(120000);
    igual(s.posts.length, 0, 'cero POST tras deshacer');
    igual(s.hechos.size, 0, 'cero hechos');
  },
  'Q3 · respuesta perdida: «Comprobando el cobro…», reenvío idéntico y un solo hecho; modo W3→W2 sin cambio visible': async (Cola) => {
    const { s, reloj, cola } = montar(Cola);
    await asentar();
    s.guion = ['PIERDE'];
    cola.lanzar(intencionGesto());
    await reloj.avanzar(PLAZO);
    igual(cola.get(PREV)?.estado, 'RESULTADO_DESCONOCIDO', 'B: desconocido');
    igual(textoAviso(cola.get(PREV)!), 'Comprobando el cobro…', 'texto B');
    cierto(!/No se ha registrado/.test(textoAviso(cola.get(PREV)!)), 'B nunca dice «No se ha registrado»');
    await reloj.avanzar(60000);
    igual(cola.get(PREV)?.estado, 'CONFIRMADA', 'reconciliado por identidad');
    igual(s.hechos.size, 1, 'un solo hecho');
    igual(s.posts.length, 2, 'un reenvío');
    igual(s.posts[1], s.posts[0], 'mismo cuerpo y misma intención');
    igual(cola.get(PREV)?.mensaje, 'Renta ALLE cobrada · 561,00 €', 'mismo texto que sin replay (modo W2 en el replay)');
  },
  'Q4 · W6 primero (intercalada en «Deshacer»): B10b, sin reenvío ni intención nueva, cero efectos': async (Cola) => {
    const { s, reloj, cola } = montar(Cola);
    await asentar();
    cola.lanzar(intencionGesto());
    await reloj.avanzar(1000);
    igual(s.terminar(), 'OK', 'W6 termina');
    await reloj.avanzar(PLAZO);
    igual(cola.get(PREV)?.estado, 'RECHAZADA', 'A');
    igual(cola.get(PREV)?.mensaje, 'Cobro no registrado · el contrato de ALLE terminó el 31 may 2027', 'B10b');
    igual(s.lecturas, 1, 'se relee una vez');
    await reloj.avanzar(120000);
    igual(s.posts.length, 1, 'ningún reenvío automático');
    igual(s.hechos.size, 0, 'cero efectos financieros');
    igual(cola.intenciones().length, 1, 'ninguna intención nueva');
    cierto(!/perd/i.test(cola.get(PREV)?.mensaje ?? ''), 'nunca perdón');
  },
  'Q5 · orden inverso: el cobro primero se confirma y W6 se rechaza': async (Cola) => {
    const { s, reloj, cola } = montar(Cola);
    await asentar();
    cola.lanzar(intencionGesto());
    await reloj.avanzar(PLAZO);
    igual(cola.get(PREV)?.estado, 'CONFIRMADA', 'cobrado');
    igual(s.terminar(), 'TERMINACION_CON_COBROS_POSTERIORES', 'W6 rechazada');
    igual(s.hechos.size, 1, 'un hecho');
  },
  'Q6 · otra intención cobró: nunca CONFIRMADA por el estado final (C)': async (Cola) => {
    const { s, reloj, cola } = montar(Cola);
    await asentar();
    cola.lanzar(intencionGesto());
    s.cobroAjeno();
    await reloj.avanzar(PLAZO);
    igual(cola.get(PREV)?.estado, 'RECHAZADA', 'nunca confirmada');
    igual(cola.get(PREV)?.mensaje, 'No se ha registrado este cobro · Consta cobrado', 'estado observado, sin confirmar');
    await reloj.avanzar(120000);
    igual(s.posts.length, 1, 'sin reenvío');
  },
  'Q7 · desfase ajeno a W6: «No se ha registrado», sin atribuirlo a la terminación': async (Cola) => {
    const { s, reloj, cola } = montar(Cola);
    await asentar();
    cola.lanzar(intencionGesto());
    s.cancelarOtraCausa();
    await reloj.avanzar(PLAZO);
    igual(cola.get(PREV)?.mensaje, 'No se ha registrado este cobro · Cancelado', 'sin «terminó»');
  },
  'Q8 · relectura fallida: «No se ha registrado este cobro · Volver a cargar»': async (Cola) => {
    const { s, reloj, cola } = montar(Cola);
    await asentar();
    cola.lanzar(intencionGesto());
    s.terminar();
    s.falloRelectura = true;
    await reloj.avanzar(PLAZO);
    igual(cola.get(PREV)?.mensaje, 'No se ha registrado este cobro · Volver a cargar', 'fallo de relectura');
    await reloj.avanzar(120000);
    igual(s.posts.length, 1, 'sin reenvío');
  },
  'Q9 · cambio de versión durante el envío pendiente: el payload congelado no cambia y no se crea otra intención': async (Cola) => {
    const { s, reloj, cola } = montar(Cola);
    await asentar();
    const i = intencionGesto();
    const copia = JSON.parse(JSON.stringify(i.payload));
    cola.lanzar(i);
    s.version += 1; // otra edición de la previsión mientras corre «Deshacer» (sigue abierta)
    await reloj.avanzar(PLAZO);
    igual(s.posts[0], copia, 'se envía lo fijado, no la versión nueva');
    igual(cola.get(PREV)?.estado, 'RECHAZADA', 'el servidor decide bajo locks');
    igual(cola.get(PREV)?.mensaje, 'No se ha registrado este cobro · Sigue abierto', 'estado observado');
    await reloj.avanzar(120000);
    igual(s.posts.length, 1, 'sin reenvío automático');
    igual(cola.intenciones().length, 1, 'sin intención nueva');
  },
  'Q10 · respuesta perdida y W6 antes de reconciliar: el reenvío idéntico recibe el rechazo y se aplica §5.4': async (Cola) => {
    const { s, reloj, cola } = montar(Cola);
    await asentar();
    s.guion = ['NO_LLEGA'];
    cola.lanzar(intencionGesto());
    await reloj.avanzar(PLAZO);
    igual(cola.get(PREV)?.estado, 'RESULTADO_DESCONOCIDO', 'B');
    s.terminar();
    await reloj.avanzar(60000);
    igual(cola.get(PREV)?.mensaje, 'Cobro no registrado · el contrato de ALLE terminó el 31 may 2027', 'B10b');
    igual(s.posts.length, 2, 'un reenvío (el de la reconciliación) y nada más');
    igual(s.posts[1], s.posts[0], 'misma intención y mismo payload');
    await reloj.avanzar(120000);
    igual(s.posts.length, 2, 'sin más reenvíos');
  },
  'Q11 · restauración tras cerrar la app (cruzando medianoche): pregunta; «Enviar» usa la misma intención y la misma fecha': async (Cola) => {
    const a = montar(Cola);
    await asentar();
    const i = intencionGesto();
    a.cola.lanzar(i);
    await a.reloj.avanzar(1000);
    const relojNuevo = new Reloj(a.reloj.t + 6 * 3600 * 1000); // se reabre a la mañana siguiente
    const b = montar(Cola, a.s, a.almacen, relojNuevo, a.cliente);
    await asentar();
    await b.reloj.avanzar(PLAZO * 3);
    igual(b.cola.get(PREV)?.pregunta, true, 'Enviar / Descartar');
    igual(a.s.posts.length, 0, 'nunca sale sola');
    b.cola.enviarTrasAusencia(PREV);
    await b.reloj.avanzar(PLAZO);
    igual(a.s.posts.length, 1, 'un envío');
    igual(a.s.posts[0], i.payload, 'mismo payload (fecha del día del gesto)');
    igual(b.cola.get(PREV)?.estado, 'CONFIRMADA', 'confirmada');
  },
  'Q12 · flag apagado con una intención persistida: «No disponible» y nunca se reintenta': async (Cola) => {
    const a = montar(Cola);
    await asentar();
    const i = intencionGesto();
    a.cola.lanzar(i);
    await a.reloj.avanzar(1000);
    // Reapertura con el servidor sin rentas: la ruta del cobro no existe (404 sin `codigo`).
    let posts = 0;
    const fetch404 = (async (_u: unknown, init?: RequestInit) => {
      if (init?.method === 'POST') posts += 1;
      return { ok: false, status: 404, json: async () => ({ detail: 'Not Found' }) };
    }) as unknown as typeof fetch;
    const cliente = clienteApp();
    const b = montar(Cola, a.s, a.almacen, new Reloj(a.reloj.t), cliente);
    asociarRentas(cliente, { rentas: crearClienteRentas({ baseUrl: 'http://x', token: 't', timeoutMs: 1000 }, fetch404), contratos: a.s.contratos() });
    await asentar();
    b.cola.enviarTrasAusencia(PREV);
    await b.reloj.avanzar(PLAZO);
    igual(b.cola.get(PREV)?.estado, 'RECHAZADA', 'rechazo del servidor');
    cierto((b.cola.get(PREV)?.mensaje ?? '').startsWith('No disponible'), `«No disponible»: ${b.cola.get(PREV)?.mensaje}`);
    await b.reloj.avanzar(300000);
    igual(posts, 1, 'un solo intento: no se reintenta');
  },
};
