// ============================================================
// GAPTO MOBILE 2027
// Fichero: ko_swipe_cola_r1.test.ts
// Ruta: mobile/__tests__/ko_swipe_cola_r1.test.ts
// Descripción: F06-17 KO-SWIPE · frontera R1 de COLA-AR en la ruta `PAGO_CUOTA` (enmienda C1 «solo ACTIVAS» v0.9 §3.3,
//   casos R1-01..R1-22; oráculos 13-15 de AJ-C31-04). Ejecutor y almacén SIMULADOS con control determinista de cada
//   escritura (retenida, rechazada, aplicada tarde) y de cada lectura LR-KS (diferida, fallida, por origen). Ningún
//   tiempo real. R1-08, R1-09 y los replays de servidor van en tests/api/test_460. Cada título empieza por el id del caso;
//   los mutantes M-KS-09..19, 22..24 los eligen por ese prefijo (scripts/mutantes/f06_ko_swipe.py).
// Versión: 0.1.0 (F06-17 KO-SWIPE, decisión 17i)
// ============================================================

import type { ClienteApi, Respuesta } from '../src/api/cliente';
import { ejecutorDe } from '../src/components/ColaAccionRapida';
import {
  ColaAccionRapida, claveDe, ESPERAS_RECONCILIACION_MS, evaluarLrKs, MOTIVO_LOCAL_NO_DISPONIBLE, MOTIVO_LOCAL_ORIGEN,
  PLAZO_DESHACER_MS, type AlmacenCola, type EjecutorCola, type IntencionCola, type LecturaLista, type NuevaIntencion,
  type OrigenLista, type Temporizadores,
} from '../src/state/colaAccionRapida';
import { textosPagoCuota } from '../src/domain/textosCola';

// ------------------------------------------------------------------ simuladores deterministas
class Reloj implements Temporizadores {
  t = 0;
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
const asentar = async () => {
  for (let i = 0; i < 80; i++) await Promise.resolve();
};
function diferido<T>() {
  let resolve!: (v: T) => void;
  const promise = new Promise<T>((r) => {
    resolve = r;
  });
  return { promise, resolve };
}

type PasoEscritura = 'OK' | 'RECHAZA' | 'RECHAZA_Y_APLICA_TARDE' | 'RETENER';
class Almacen implements AlmacenCola {
  datos = new Map<string, string>();
  /** Guion por escritura, en orden; vacío = OK. Con `cuando`, solo las escrituras que cumplan el filtro consumen el paso. */
  guion: PasoEscritura[] = [];
  cuando: ((estados: string[]) => boolean) | null = null;
  retenidas: { liberar: (aplicar: boolean) => void }[] = [];
  escrituras: string[][] = [];
  excluyeEscrituraTardia?: boolean;
  alEscribirEstado: ((estados: string[]) => void) | null = null;
  leerHook: (() => string | null | 'ERROR') | null = null;
  leer = async (k: string) => {
    if (this.leerHook) {
      const v = this.leerHook();
      if (v === 'ERROR') throw new Error('lectura');
      return v;
    }
    return this.datos.get(k) ?? null;
  };
  escribir = (k: string, t: string): Promise<void> => {
    const estados = (JSON.parse(t) as IntencionCola[]).map((i) => i.estado);
    this.escrituras.push(estados);
    this.alEscribirEstado?.(estados);
    const aplica = !this.cuando || this.cuando(estados);
    const paso: PasoEscritura = aplica ? (this.guion.shift() ?? 'OK') : 'OK';
    if (paso === 'RECHAZA') return Promise.reject(new Error('escritura'));
    if (paso === 'RECHAZA_Y_APLICA_TARDE') {
      this.retenidas.push({ liberar: (a) => { if (a) this.datos.set(k, t); } });
      return Promise.reject(new Error('escritura ambigua'));
    }
    if (paso === 'RETENER') {
      return new Promise<void>((res) => this.retenidas.push({ liberar: (a) => { if (a) this.datos.set(k, t); res(); } }));
    }
    this.datos.set(k, t);
    return Promise.resolve();
  };
  liberar(i = 0, aplicar = true) {
    this.retenidas.splice(i, 1)[0].liberar(aplicar);
  }
  copia(): Almacen {
    const a = new Almacen();
    a.datos = new Map(this.datos);
    return a;
  }
}

const fila = (id = 'cuota-2', fid: string | null = 'fin-1', ok = true) =>
  ({ id, cuota: { financiacion_id: fid, swipe_disponible: ok, sin_dudas: ok } });
const POSITIVA: LecturaLista = { tipo: 'OK', filas: [fila()] };
const NEGATIVA: LecturaLista = { tipo: 'OK', filas: [] };
const NO_DISPONIBLE: LecturaLista = { tipo: 'OK', filas: [fila('cuota-2', 'fin-1', false)] };
type GuionLista = LecturaLista | 'LANZA' | ((o: OrigenLista) => Promise<LecturaLista>);

/** Servidor simulado: POST de W-HIP-02, `releerLista` y identidad, con contadores. */
class Servidor {
  posts: { id: string; payload: unknown }[] = [];
  peticionesLista: OrigenLista[] = [];
  owner = 'A';
  guionPost: ('OK' | 'OK_NUEVO' | 'PIERDE' | 'NO_LLEGA' | 'RECHAZA' | 'COLGAR')[] = [];
  /** Guion de lecturas; vacío = POSITIVA. */
  guionLista: GuionLista[] = [];
  ejecutor(): EjecutorCola {
    return {
      identidad: async () => `http://x|${this.owner}`,
      estadoPrevision: async () => null,
      enviar: async (i: IntencionCola) => {
        this.posts.push(JSON.parse(JSON.stringify({ id: i.intencionId, payload: i.payload })));
        const paso = this.guionPost.shift() ?? 'OK';
        if (paso === 'COLGAR') return new Promise<Respuesta<unknown>>(() => undefined);
        if (paso === 'NO_LLEGA' || paso === 'PIERDE') return { tipo: 'INDETERMINADO', mensaje: '' };
        if (paso === 'RECHAZA') return { tipo: 'RECHAZADO', codigo: 'CUOTA_NO_PENDIENTE', mensaje: 'texto del servidor' } as Respuesta<unknown>;
        const replay = this.posts.filter((p) => p.id === i.intencionId).length > 1;
        return { tipo: 'OK', datos: paso === 'OK_NUEVO' ? { hecho_id: 'h' } : { idempotente: replay, hecho_id: 'h' } };
      },
      releerLista: async (o: OrigenLista) => {
        this.peticionesLista.push(o);
        const g = this.guionLista.shift() ?? POSITIVA;
        if (g === 'LANZA') throw new Error('transporte');
        return typeof g === 'function' ? g(o) : g;
      },
    };
  }
}

let n = 0;
const nuevoId = () => `00000000-0000-4000-8000-${String(++n).padStart(12, '0')}`;
const PARTES = [{ actor_id: 'a-yo', porcentaje: '100.0000' }];
function pago(origen: OrigenLista | null = 'INICIO'): NuevaIntencion {
  return {
    clave: 'cuota-2', ruta: 'PAGO_CUOTA', recursoId: 'fin-1/2', origenLista: origen,
    textos: textosPagoCuota({ concepto: 'CUOTA 2 HIPOTECA', importe_esperado: '632.19' }),
    payload: { intencion_id: nuevoId(), row_version_esperada: 5, cuenta_id: 'cc', fecha_pago: '2026-05-20',
      atribucion: { propuesta_vista: { partes: PARTES }, partes: PARTES } },
  };
}
function montar(s = new Servidor(), almacen = new Almacen(), reloj = new Reloj()) {
  const cola = new ColaAccionRapida(s.ejecutor(), almacen, reloj);
  const avisos: string[] = [];
  cola.alGestoNoDisponible((_c, m) => avisos.push(m));
  void cola.restaurar();
  return { s, almacen, reloj, cola, avisos };
}
type Montaje = ReturnType<typeof montar>;
async function arrancar(o: Montaje = montar()) {
  await asentar();
  return o;
}
/** Gesto + LR-KS-E positiva + plazo vencido: la intención llega a la frontera. */
async function hastaFrontera(o: Montaje) {
  o.cola.lanzar(pago());
  await asentar();
  await o.reloj.avanzar(PLAZO_DESHACER_MS);
}
const estado = (c: ColaAccionRapida) => c.get('cuota-2')?.estado;
const guardada = (a: Almacen): IntencionCola[] => JSON.parse(a.datos.get(claveDe('http://x|A')) ?? '[]');
const RECONCILIA = ESPERAS_RECONCILIACION_MS[0] + 200;

beforeEach(() => {
  n = 0;
});

// ------------------------------------------------------------------ LR-KS-E: encolar
test('R1-01 · LR-KS-E positiva: se encola y sale UN POST con un intencion_id nuevo', async () => {
  const o = await arrancar();
  await hastaFrontera(o);
  expect(estado(o.cola)).toBe('CONFIRMADA');
  expect(o.s.posts.length).toBe(1);
  expect(o.s.posts[0].id).toBe('00000000-0000-4000-8000-000000000001');
  expect(o.s.peticionesLista[0]).toBe('INICIO');
});

test('R1-02 · LR-KS-E negativa (swipe_disponible=false): no se encola, 0 POST y aviso del gesto no disponible', async () => {
  const o = await arrancar();
  o.s.guionLista = [NO_DISPONIBLE];
  o.cola.lanzar(pago());
  await asentar();
  await o.reloj.avanzar(PLAZO_DESHACER_MS * 2);
  expect(o.cola.get('cuota-2')).toBeUndefined();
  expect(o.cola.intenciones().length).toBe(0);
  expect(o.s.posts.length).toBe(0);
  expect(o.avisos.length).toBe(1);
});

test.each<[string, GuionLista]>([
  ['fallo técnico', { tipo: 'FALLO' }],
  ['excepción de transporte', 'LANZA'],
  ['forma inválida', { tipo: 'OK', filas: null as unknown as [] }],
])('R1-03 · LR-KS-E con %s: no se encola, 0 POST y el gesto se puede reintentar', async (_n, g) => {
  const o = await arrancar();
  o.s.guionLista = [g];
  o.cola.lanzar(pago());
  await asentar();
  expect(o.cola.get('cuota-2')).toBeUndefined();
  expect(o.s.posts.length).toBe(0);
  expect(o.cola.lanzar(pago())).toBe(true); // reintento: LR-KS positiva
  await asentar();
  expect(estado(o.cola)).toBe('EN_PLAZO');
});

test('R1-04 · LR-KS-E de otra financiación con flags positivos: no se encola, 0 POST', async () => {
  const o = await arrancar();
  o.s.guionLista = [{ tipo: 'OK', filas: [fila('cuota-2', 'fin-OTRA', true)] }];
  o.cola.lanzar(pago());
  await asentar();
  expect(o.cola.get('cuota-2')).toBeUndefined();
  expect(o.s.posts.length).toBe(0);
});

function dosPeticiones() {
  const a = diferido<LecturaLista>();
  const b = diferido<LecturaLista>();
  return { a, b, guion: [() => a.promise, () => b.promise] as GuionLista[] };
}

test('R1-05a · dos peticiones del mismo gesto: llega primero la NUEVA (negativa) y luego la antigua (positiva): 0 POST, no se encola', async () => {
  const o = await arrancar();
  const d = dosPeticiones();
  o.s.guionLista = d.guion;
  o.cola.lanzar(pago());
  o.cola.lanzar(pago());
  await asentar();
  d.b.resolve(NO_DISPONIBLE);
  await asentar();
  d.a.resolve(POSITIVA);
  await asentar();
  await o.reloj.avanzar(PLAZO_DESHACER_MS);
  expect(o.cola.intenciones().length).toBe(0);
  expect(o.s.posts.length).toBe(0);
});

test('R1-05b · llega primero la ANTIGUA (positiva) y después la NUEVA (negativa): 0 encoladas y 0 POST en ningún instante', async () => {
  const o = await arrancar();
  const d = dosPeticiones();
  o.s.guionLista = d.guion;
  o.cola.lanzar(pago());
  o.cola.lanzar(pago());
  await asentar();
  d.a.resolve(POSITIVA);
  await asentar();
  // con la nueva aún sin responder: aserción contractual
  expect(o.cola.intenciones().length).toBe(0);
  expect(o.s.posts.length).toBe(0);
  await o.reloj.avanzar(PLAZO_DESHACER_MS);
  expect(o.cola.intenciones().length).toBe(0);
  expect(o.s.posts.length).toBe(0);
  d.b.resolve(NO_DISPONIBLE);
  await asentar();
  await o.reloj.avanzar(PLAZO_DESHACER_MS);
  expect(o.cola.intenciones().length).toBe(0);
  expect(o.s.posts.length).toBe(0);
});

// ------------------------------------------------------------------ LR-KS-T: antes de cruzar la frontera
test('R1-06 · intención nueva diferida (segundo plano): al «Enviar» se repite LR-KS (T); negativa -> RECHAZADA local, 0 POST', async () => {
  const o = await arrancar();
  o.cola.lanzar(pago());
  await asentar();
  o.cola.alSegundoPlano();
  await o.reloj.avanzar(PLAZO_DESHACER_MS + 1);
  o.cola.alPrimerPlano();
  await asentar();
  expect(o.cola.get('cuota-2')).toMatchObject({ estado: 'EN_PLAZO', pregunta: true });
  const antes = o.s.peticionesLista.length;
  o.s.guionLista = [NEGATIVA];
  o.cola.enviarTrasAusencia('cuota-2');
  await asentar();
  expect(o.s.peticionesLista.length).toBe(antes + 1);
  expect(o.cola.get('cuota-2')).toMatchObject({ estado: 'RECHAZADA', motivoLocal: MOTIVO_LOCAL_NO_DISPONIBLE, envios: 0 });
  expect(o.s.posts.length).toBe(0);
});

test('R1-06 · variante positiva: sale un POST', async () => {
  const o = await arrancar();
  o.cola.lanzar(pago());
  await asentar();
  o.cola.alSegundoPlano();
  await o.reloj.avanzar(PLAZO_DESHACER_MS + 1);
  o.cola.alPrimerPlano();
  await asentar();
  o.cola.enviarTrasAusencia('cuota-2');
  await asentar();
  expect(o.s.posts.length).toBe(1);
});

test('R1-07 · posiblemente enviada con resultado indeterminado: replay con el MISMO id y payload, SIN LR-KS, aunque ahora sea negativa', async () => {
  const o = await arrancar();
  o.s.guionPost = ['PIERDE'];
  await hastaFrontera(o);
  expect(estado(o.cola)).toBe('RESULTADO_DESCONOCIDO');
  const lecturas = o.s.peticionesLista.length;
  o.s.guionLista = Array<GuionLista>(5).fill(NO_DISPONIBLE);
  await o.reloj.avanzar(RECONCILIA);
  expect(estado(o.cola)).toBe('CONFIRMADA');
  expect(o.s.posts.length).toBe(2);
  expect(o.s.posts[1]).toEqual(o.s.posts[0]);
  expect(o.s.peticionesLista.length).toBe(lecturas); // ninguna LR-KS en el replay
});

// ------------------------------------------------------------------ frontera durable
test('R1-10 · NO_ENVIADA antes de la frontera: «Reintentar» conserva el id pero es NUEVA: repite LR-KS-T; negativa -> RECHAZADA', async () => {
  const o = await arrancar();
  o.cola.lanzar(pago());
  await asentar();
  o.almacen.guion = ['RECHAZA']; // falla el guardado de PENDIENTE_DE_ENVIO (la primera escritura tras el plazo)
  o.almacen.cuando = (e) => e.includes('PENDIENTE_DE_ENVIO');
  await o.reloj.avanzar(PLAZO_DESHACER_MS);
  expect(estado(o.cola)).toBe('NO_ENVIADA');
  expect(o.s.posts.length).toBe(0);
  const id = o.cola.get('cuota-2')!.intencionId;
  o.s.guionLista = [NEGATIVA];
  const antes = o.s.peticionesLista.length;
  o.cola.reintentar('cuota-2');
  await asentar();
  expect(o.s.peticionesLista.length).toBe(antes + 1);
  expect(o.cola.get('cuota-2')).toMatchObject({ estado: 'RECHAZADA', intencionId: id, motivoLocal: MOTIVO_LOCAL_NO_DISPONIBLE });
  expect(o.s.posts.length).toBe(0);
});

test('R1-11 · reinicio con la intención en EN_PLAZO: pregunta, sin envío automático; «Enviar» repite LR-KS; negativa -> RECHAZADA', async () => {
  const o = await arrancar();
  o.cola.lanzar(pago());
  await asentar();
  const s2 = new Servidor();
  const b = await arrancar(montar(s2, o.almacen.copia()));
  expect(b.cola.get('cuota-2')).toMatchObject({ estado: 'EN_PLAZO', pregunta: true });
  await b.reloj.avanzar(PLAZO_DESHACER_MS * 3);
  expect(s2.posts.length).toBe(0);
  expect(s2.peticionesLista.length).toBe(0);
  s2.guionLista = [NEGATIVA];
  b.cola.enviarTrasAusencia('cuota-2');
  await asentar();
  expect(s2.peticionesLista.length).toBe(1);
  expect(b.cola.get('cuota-2')).toMatchObject({ estado: 'RECHAZADA', motivoLocal: MOTIVO_LOCAL_NO_DISPONIBLE });
  expect(s2.posts.length).toBe(0);
});

test('R1-12a · fallo ACREDITADO al persistir ENVIADA (almacén que excluye la escritura tardía y relectura PENDIENTE_DE_ENVIO): NO_ENVIADA, 0 POST, sigue nueva', async () => {
  const al = new Almacen();
  al.excluyeEscrituraTardia = true;
  const o = await arrancar(montar(new Servidor(), al));
  o.cola.lanzar(pago());
  await asentar();
  al.cuando = (e) => e.includes('ENVIADA');
  al.guion = ['RECHAZA'];
  await o.reloj.avanzar(PLAZO_DESHACER_MS);
  expect(o.cola.get('cuota-2')).toMatchObject({ estado: 'NO_ENVIADA', envios: 0 });
  expect(o.s.posts.length).toBe(0);
  const antes = o.s.peticionesLista.length;
  al.cuando = null;
  o.cola.reintentar('cuota-2');
  await asentar();
  expect(o.s.peticionesLista.length).toBe(antes + 1); // nueva: LR-KS-T otra vez
});

test('R1-12b · persistencia de ENVIADA INDETERMINADA (AsyncStorage sin garantía): posiblemente enviada; 0 POST hasta evidencia durable; después primera ejecución', async () => {
  const al = new Almacen();
  const o = await arrancar(montar(new Servidor(), al));
  o.cola.lanzar(pago());
  await asentar();
  al.cuando = (e) => e.includes('ENVIADA');
  al.guion = ['RECHAZA'];
  await o.reloj.avanzar(PLAZO_DESHACER_MS);
  expect(estado(o.cola)).not.toBe('NO_ENVIADA');
  expect(o.s.posts.length).toBe(0);
  expect(guardada(al)[0].estado).toBe('RESULTADO_DESCONOCIDO'); // evidencia durable confirmada ANTES del POST
  await o.reloj.avanzar(RECONCILIA);
  expect(o.s.posts.length).toBe(1);
  expect(estado(o.cola)).toBe('CONFIRMADA'); // 2xx de primera ejecución, sin exigir idempotente
});

test('R1-12c · escritura tardía: rechaza, la relectura dice PENDIENTE y luego se aplica ENVIADA: nunca NO_ENVIADA ni dos POST con ids distintos', async () => {
  const al = new Almacen();
  const o = await arrancar(montar(new Servidor(), al));
  o.cola.lanzar(pago());
  await asentar();
  al.cuando = (e) => e.includes('ENVIADA') && !e.includes('RESULTADO_DESCONOCIDO');
  al.guion = ['RECHAZA_Y_APLICA_TARDE'];
  await o.reloj.avanzar(PLAZO_DESHACER_MS);
  expect(estado(o.cola)).not.toBe('NO_ENVIADA');
  al.liberar(0, true); // la escritura original termina después: lo durable acaba siendo ENVIADA
  await o.reloj.avanzar(RECONCILIA);
  expect(new Set(o.s.posts.map((p) => p.id)).size).toBeLessThanOrEqual(1);
  const b = await arrancar(montar(new Servidor(), al.copia()));
  expect(b.cola.get('cuota-2')?.estado).not.toBe('NO_ENVIADA');
  expect(b.cola.get('cuota-2')?.estado).not.toBe('EN_PLAZO');
});

test('R1-12d · escritura anterior RETENIDA: ninguna escritura retenida puede aplicarse después y degradar lo consolidado; 0 POST mientras haya una pendiente', async () => {
  const al = new Almacen();
  const o = await arrancar(montar(new Servidor(), al));
  al.guion = ['RETENER']; // la primera escritura (EN_PLAZO, al encolar) queda retenida
  o.s.guionPost = ['COLGAR'];
  o.cola.lanzar(pago());
  await asentar();
  await o.reloj.avanzar(PLAZO_DESHACER_MS);
  expect(o.s.posts.length).toBe(0); // (1) no sale ningún POST con una escritura anterior pendiente
  al.liberar(0, true); // el almacén aplica la escritura retenida de EN_PLAZO
  await asentar();
  await o.reloj.avanzar(1);
  expect(o.s.posts.length).toBe(1);
  const b = await arrancar(montar(new Servidor(), al.copia())); // (2) reinicio
  expect(b.cola.get('cuota-2')?.estado).toBe('RESULTADO_DESCONOCIDO');
  expect(b.cola.get('cuota-2')?.pregunta).toBe(false);
});

test.each<[string, (a: Almacen, i: IntencionCola[]) => void]>([
  ['(a) registro ausente', (a) => { a.leerHook = () => null; }],
  ['(b) RESULTADO_DESCONOCIDO', (a, i) => { a.leerHook = () => JSON.stringify(i.map((x) => ({ ...x, estado: 'RESULTADO_DESCONOCIDO' }))); }],
  ['(c) otra identidad', (a, i) => { a.leerHook = () => JSON.stringify(i.map((x) => ({ ...x, intencionId: 'otra', estado: 'PENDIENTE_DE_ENVIO' }))); }],
  ['(d) ilegible', (a) => { a.leerHook = () => '{no json'; }],
  ['(e) payload distinto', (a, i) => { a.leerHook = () => JSON.stringify(i.map((x) => ({ ...x, estado: 'PENDIENTE_DE_ENVIO', payload: { ...x.payload, row_version_esperada: 99 } }))); }],
  ['(f) la relectura falla', (a) => { a.leerHook = () => 'ERROR'; }],
])('R1-12e · relectura que NO acredita el fallo %s: no es NO_ENVIADA, no se presenta como nueva, 0 POST del intento', async (_n, inyectar) => {
  const al = new Almacen();
  al.excluyeEscrituraTardia = true;
  const o = await arrancar(montar(new Servidor(), al));
  o.cola.lanzar(pago());
  await asentar();
  inyectar(al, [...o.cola.intenciones()]);
  al.cuando = (e) => e.includes('ENVIADA') && !e.includes('RESULTADO_DESCONOCIDO');
  al.guion = ['RECHAZA'];
  await o.reloj.avanzar(PLAZO_DESHACER_MS);
  expect(estado(o.cola)).not.toBe('NO_ENVIADA');
  expect(estado(o.cola)).not.toBe('EN_PLAZO');
  expect(o.s.posts.length).toBe(0);
});

test('R1-13a · interrupción DESPUÉS de persistir ENVIADA y de emitir el POST: RESULTADO_DESCONOCIDO, replay con el mismo id y payload, SIN LR-KS', async () => {
  const o = await arrancar();
  o.s.guionPost = ['COLGAR'];
  await hastaFrontera(o);
  expect(o.s.posts.length).toBe(1);
  const s2 = new Servidor();
  const b = await arrancar(montar(s2, o.almacen.copia()));
  expect(b.cola.get('cuota-2')?.estado).toBe('RESULTADO_DESCONOCIDO');
  expect(b.cola.get('cuota-2')?.pregunta).toBe(false);
  await b.reloj.avanzar(RECONCILIA);
  expect(s2.posts.length).toBe(1);
  expect(s2.posts[0].id).toBe(o.s.posts[0].id);
  expect(s2.posts[0].payload).toEqual(o.s.posts[0].payload);
  expect(s2.peticionesLista.length).toBe(0);
  expect(b.cola.get('cuota-2')?.estado).toBe('CONFIRMADA');
});

test('R1-13b · interrupción DESPUÉS de persistir ENVIADA y ANTES del POST: RESULTADO_DESCONOCIDO; primera ejecución que confirma SIN idempotente', async () => {
  const o = await arrancar();
  let instantanea: Almacen | null = null;
  o.almacen.alEscribirEstado = (e) => {
    if (e.length === 1 && e[0] === 'ENVIADA') queueMicrotask(() => { instantanea = o.almacen.copia(); });
  };
  o.s.guionPost = ['COLGAR'];
  await hastaFrontera(o);
  await asentar();
  expect(instantanea).not.toBeNull();
  const s2 = new Servidor();
  s2.guionPost = ['OK_NUEVO'];
  const b = await arrancar(montar(s2, instantanea!));
  expect(b.cola.get('cuota-2')?.estado).toBe('RESULTADO_DESCONOCIDO');
  await b.reloj.avanzar(RECONCILIA);
  expect(b.cola.get('cuota-2')?.estado).toBe('CONFIRMADA');
  expect(s2.peticionesLista.length).toBe(0);
});

test('R1-13c · POST emitido y no recibido: al restaurar, RESULTADO_DESCONOCIDO; la reconciliación es primera ejecución y confirma SIN idempotente', async () => {
  const o = await arrancar();
  o.s.guionPost = ['NO_LLEGA'];
  await hastaFrontera(o);
  const s2 = new Servidor();
  s2.guionPost = ['OK_NUEVO'];
  const b = await arrancar(montar(s2, o.almacen.copia()));
  await b.reloj.avanzar(RECONCILIA);
  expect(b.cola.get('cuota-2')?.estado).toBe('CONFIRMADA');
  expect(s2.posts[0].id).toBe(o.s.posts[0].id);
});

test('R1-13d · escritura de ENVIADA RETENIDA (M-KS-14b): 0 POST mientras no se confirma; interrumpida, lo durable no es ENVIADA y no salió ningún POST', async () => {
  const al = new Almacen();
  const o = await arrancar(montar(new Servidor(), al));
  o.cola.lanzar(pago());
  await asentar();
  al.cuando = (e) => e.includes('ENVIADA');
  al.guion = ['RETENER'];
  await o.reloj.avanzar(PLAZO_DESHACER_MS);
  expect(o.s.posts.length).toBe(0); // precedencia: el POST espera a la persistencia confirmada de ENVIADA
  const b = await arrancar(montar(new Servidor(), al.copia())); // interrupción con la escritura sin completar
  expect(b.cola.get('cuota-2')).toMatchObject({ estado: 'EN_PLAZO', pregunta: true });
  expect(b.s.posts.length).toBe(0);
});

test('R1-14 · conectividad perdida DURANTE el POST: RESULTADO_DESCONOCIDO, nunca éxito ni fallo; replay con la misma identidad en primer plano', async () => {
  const o = await arrancar();
  o.s.guionPost = ['PIERDE'];
  await hastaFrontera(o);
  expect(estado(o.cola)).toBe('RESULTADO_DESCONOCIDO');
  await o.reloj.avanzar(RECONCILIA);
  expect(estado(o.cola)).toBe('CONFIRMADA');
  expect(o.s.posts[1]).toEqual(o.s.posts[0]);
});

test('R1-15 · ausencia entre ENVIADA y el POST: no sale el POST; con la reclasificación confirmada hay pregunta, envios sin incrementar y «Enviar» repite LR-KS-T', async () => {
  const al = new Almacen();
  const o = await arrancar(montar(new Servidor(), al));
  o.cola.lanzar(pago());
  await asentar();
  al.alEscribirEstado = (e) => { if (e[0] === 'ENVIADA') { al.alEscribirEstado = null; o.cola.alSegundoPlano(); } };
  await o.reloj.avanzar(PLAZO_DESHACER_MS);
  expect(o.s.posts.length).toBe(0);
  const i = o.cola.get('cuota-2')!;
  expect(i).toMatchObject({ estado: 'EN_PLAZO', pregunta: true, envios: 0 });
  expect(guardada(al)[0].estado).toBe('EN_PLAZO');
  o.cola.alPrimerPlano();
  await asentar();
  const antes = o.s.peticionesLista.length;
  o.cola.enviarTrasAusencia('cuota-2');
  await asentar();
  expect(o.s.peticionesLista.length).toBe(antes + 1);
  expect(o.s.posts.length).toBe(1);
});

test('R1-15 · con la escritura de la reclasificación RETENIDA no hay pregunta «Enviar» (M-KS-19)', async () => {
  const al = new Almacen();
  const o = await arrancar(montar(new Servidor(), al));
  o.cola.lanzar(pago());
  await asentar();
  al.alEscribirEstado = (e) => {
    if (e[0] === 'ENVIADA') { al.cuando = (x) => x[0] === 'EN_PLAZO'; al.guion = ['RETENER']; al.alEscribirEstado = null; o.cola.alSegundoPlano(); }
  };
  await o.reloj.avanzar(PLAZO_DESHACER_MS);
  const i = o.cola.get('cuota-2')!;
  expect(i.pregunta).toBe(false); // lo durable sigue siendo ENVIADA: nada que ofrecer
  o.cola.enviarTrasAusencia('cuota-2');
  await asentar();
  expect(o.s.posts.length).toBe(0);
  al.liberar(0, true);
  await asentar();
  expect(o.cola.get('cuota-2')!.pregunta).toBe(true);
});

test('R1-15b · interrupción DURANTE la reclasificación (no se confirma): prevalece R1-13, RESULTADO_DESCONOCIDO y primera ejecución sin LR-KS', async () => {
  const al = new Almacen();
  const o = await arrancar(montar(new Servidor(), al));
  o.cola.lanzar(pago());
  await asentar();
  al.alEscribirEstado = (e) => {
    if (e[0] === 'ENVIADA') { al.cuando = (x) => x[0] === 'EN_PLAZO'; al.guion = ['RECHAZA']; al.alEscribirEstado = null; o.cola.alSegundoPlano(); }
  };
  await o.reloj.avanzar(PLAZO_DESHACER_MS);
  expect(o.s.posts.length).toBe(0);
  expect(guardada(al)[0].estado).toBe('RESULTADO_DESCONOCIDO');
  const lecturas = o.s.peticionesLista.length;
  o.cola.alPrimerPlano();
  await o.reloj.avanzar(RECONCILIA);
  expect(o.s.posts.length).toBe(1);
  expect(o.s.peticionesLista.length).toBe(lecturas); // ninguna LR-KS en la reconciliación
});

// ------------------------------------------------------------------ relectura de la misma lista
const SOLO_EN_PENDIENTES: GuionLista = (origen) => Promise.resolve(origen === 'PENDIENTES' ? POSITIVA : NEGATIVA);

test('R1-16 · la fila está en la OTRA lista pero no en la de origen: negativa (E y T), sin lectura nueva ni otra lista', async () => {
  const o = await arrancar();
  o.s.guionLista = [SOLO_EN_PENDIENTES];
  o.cola.lanzar(pago('INICIO'));
  await asentar();
  expect(o.cola.get('cuota-2')).toBeUndefined();
  expect(o.s.peticionesLista).toEqual(['INICIO']);
  expect(o.avisos.length).toBe(1);
  const t = await arrancar();
  t.cola.lanzar(pago('INICIO'));
  await asentar();
  t.s.guionLista = [SOLO_EN_PENDIENTES];
  await t.reloj.avanzar(PLAZO_DESHACER_MS);
  expect(t.cola.get('cuota-2')).toMatchObject({ estado: 'RECHAZADA', motivoLocal: MOTIVO_LOCAL_NO_DISPONIBLE });
  expect(t.s.posts.length).toBe(0);
});

test('R1-17 · la fila aparece dos veces en la respuesta: negativa (y ausente o fallo, según el caso)', () => {
  expect(evaluarLrKs({ tipo: 'OK', filas: [fila(), fila()] }, 'cuota-2', 'fin-1')).toBe('NEGATIVA');
  expect(evaluarLrKs({ tipo: 'OK', filas: [fila(), fila('otra')] }, 'cuota-2', 'fin-1')).toBe('POSITIVA');
  expect(evaluarLrKs(NEGATIVA, 'cuota-2', 'fin-1')).toBe('NEGATIVA');
  expect(evaluarLrKs({ tipo: 'FALLO' }, 'cuota-2', 'fin-1')).toBe('TECNICO');
});

test('R1-18 · cada LR-KS es una PETICIÓN NUEVA y la respuesta usada es la de esa petición (contador y respuestas distintas)', async () => {
  const o = await arrancar();
  o.cola.lanzar(pago());
  await asentar();
  o.s.guionLista = [{ tipo: 'FALLO' }, NO_DISPONIBLE];
  await o.reloj.avanzar(PLAZO_DESHACER_MS); // LR-KS-T: fallo técnico -> NO_ENVIADA
  expect(estado(o.cola)).toBe('NO_ENVIADA');
  const antes = o.s.peticionesLista.length;
  o.cola.reintentar('cuota-2'); // LR-KS-T nueva: la respuesta es la NUEVA (negativa), no la anterior positiva
  await asentar();
  expect(o.s.peticionesLista.length).toBe(antes + 1);
  expect(o.cola.get('cuota-2')).toMatchObject({ estado: 'RECHAZADA' });
});

test('R1-18 · el ejecutor de la app relee SIN CACHÉ (fresco) la lista de origen y aplana TODAS las secciones', async () => {
  const llamadas: unknown[] = [];
  const cli = {
    inicioPrevisiones: async (o: unknown) => { llamadas.push(['I', o]); return { tipo: 'OK', datos: { requiere_atencion: { primeras: [fila('a')] }, proximos: [fila('b')] } }; },
    pendientesPrevisiones: async (o: unknown) => { llamadas.push(['P', o]); return { tipo: 'OK', datos: { secciones: { vencidas: [fila('c')], con_pago_parcial: [fila('d')], sin_fecha: [fila('e')] } } }; },
  } as unknown as ClienteApi;
  const e = ejecutorDe(cli, 'http://x');
  expect(await e.releerLista!('INICIO')).toEqual({ tipo: 'OK', filas: [fila('a'), fila('b')] });
  expect(((await e.releerLista!('PENDIENTES')) as { filas: { id: string }[] }).filas.map((f) => f.id)).toEqual(['c', 'd', 'e']);
  expect(llamadas).toEqual([['I', { fresco: true }], ['P', { fresco: true }]]);
});

test('R1-19 · LR-KS-T negativa: RECHAZADA con motivo_local, 0 POST, envios sin cambio, sin «Reintentar»', async () => {
  const o = await arrancar();
  o.cola.lanzar(pago());
  await asentar();
  o.s.guionLista = [NO_DISPONIBLE];
  await o.reloj.avanzar(PLAZO_DESHACER_MS);
  expect(o.cola.get('cuota-2')).toMatchObject({ estado: 'RECHAZADA', motivoLocal: MOTIVO_LOCAL_NO_DISPONIBLE, envios: 0 });
  expect(o.s.posts.length).toBe(0);
  const antes = o.s.peticionesLista.length;
  o.cola.reintentar('cuota-2');
  await asentar();
  expect(o.cola.get('cuota-2')!.estado).toBe('RECHAZADA');
  expect(o.s.peticionesLista.length).toBe(antes);
});

test('R1-20 · RECHAZADA (local y del servidor) tras reiniciar sigue RECHAZADA; un gesto nuevo es posible con id nuevo', async () => {
  for (const variante of ['local', 'servidor'] as const) {
    const o = await arrancar();
    if (variante === 'local') o.s.guionLista = [POSITIVA, NEGATIVA];
    else o.s.guionPost = ['RECHAZA'];
    o.cola.lanzar(pago());
    await asentar();
    await o.reloj.avanzar(PLAZO_DESHACER_MS);
    expect(estado(o.cola)).toBe('RECHAZADA');
    expect(guardada(o.almacen)[0].estado).toBe('RECHAZADA');
    const s2 = new Servidor();
    const b = await arrancar(montar(s2, o.almacen.copia()));
    const i = b.cola.get('cuota-2')!;
    expect(i.estado).toBe('RECHAZADA');
    expect(i.pregunta).toBe(false);
    if (variante === 'local') {
      expect(i.motivoLocal).toBe(MOTIVO_LOCAL_NO_DISPONIBLE);
      expect(i.envios).toBe(0);
    } else expect(i.motivoLocal).toBeUndefined();
    await b.reloj.avanzar(PLAZO_DESHACER_MS * 3);
    expect(s2.posts.length).toBe(0);
    expect(b.cola.lanzar(pago())).toBe(true); // gesto nuevo: id nuevo
  }
});

test('R1-20 · RECHAZADA sin persistencia confirmada: no hay gesto nuevo hasta confirmarla', async () => {
  const al = new Almacen();
  const o = await arrancar(montar(new Servidor(), al));
  o.cola.lanzar(pago());
  await asentar();
  o.s.guionLista = [NEGATIVA];
  al.cuando = (e) => e[0] === 'RECHAZADA';
  al.guion = ['RECHAZA', 'RECHAZA'];
  await o.reloj.avanzar(PLAZO_DESHACER_MS);
  expect(o.cola.lanzar(pago())).toBe(false);
});

test.each<[string, GuionLista]>([
  ['timeout / transporte (excepción)', 'LANZA'],
  ['fallo tipado', { tipo: 'FALLO' }],
  ['forma inválida', { tipo: 'OK', filas: undefined as unknown as [] }],
])('R1-21 · LR-KS-T con fallo técnico (%s): NO_ENVIADA sin motivo_local, 0 POST, envios sin cambio, «Reintentar» con LR-KS-T NUEVA', async (_n, g) => {
  const o = await arrancar();
  o.cola.lanzar(pago());
  await asentar();
  o.s.guionLista = [g];
  await o.reloj.avanzar(PLAZO_DESHACER_MS);
  const i = o.cola.get('cuota-2')!;
  expect(i.estado).toBe('NO_ENVIADA');
  expect(i.motivoLocal).toBeUndefined();
  expect(i.envios).toBe(0);
  expect(o.s.posts.length).toBe(0);
  const antes = o.s.peticionesLista.length;
  o.cola.reintentar('cuota-2');
  await asentar();
  expect(o.s.peticionesLista.length).toBe(antes + 1);
  expect(o.s.posts.length).toBe(1); // nueva, válida y positiva: cruza la frontera
  expect(estado(o.cola)).toBe('CONFIRMADA');
});

test('R1-21 · control: la misma secuencia con respuesta negativa VÁLIDA da RECHAZADA (R1-19)', async () => {
  const o = await arrancar();
  o.cola.lanzar(pago());
  await asentar();
  o.s.guionLista = [NEGATIVA];
  await o.reloj.avanzar(PLAZO_DESHACER_MS);
  expect(estado(o.cola)).toBe('RECHAZADA');
});

function guardadaSinOrigen(e: IntencionCola['estado']): string {
  const base = pago();
  const i = { clave: 'cuota-2', ruta: 'PAGO_CUOTA', recursoId: 'fin-1/2', textos: base.textos, payload: base.payload,
    intencionId: 'I-1', instante: 0, vence: 0, estado: e, envios: e === 'ENVIADA' ? 1 : 0, intentos: 0, pregunta: false, mensaje: null };
  return JSON.stringify([i]);
}

test('R1-22 · PAGO_CUOTA NUEVA sin origen de lista: RECHAZADA local ORIGEN_NO_ACREDITADA, 0 LR-KS (sin origen por defecto), 0 POST, persistida y sin «Reintentar»', async () => {
  const al = new Almacen();
  al.datos.set(claveDe('http://x|A'), guardadaSinOrigen('EN_PLAZO'));
  const s = new Servidor();
  const o = await arrancar(montar(s, al));
  const i = o.cola.get('cuota-2')!;
  expect(i).toMatchObject({ estado: 'RECHAZADA', motivoLocal: MOTIVO_LOCAL_ORIGEN });
  expect(MOTIVO_LOCAL_ORIGEN).not.toBe(MOTIVO_LOCAL_NO_DISPONIBLE);
  expect(i.mensaje).toBeTruthy();
  await o.reloj.avanzar(PLAZO_DESHACER_MS * 3);
  o.cola.reintentar('cuota-2');
  o.cola.enviarTrasAusencia('cuota-2');
  await asentar();
  expect(s.peticionesLista.length).toBe(0);
  expect(s.posts.length).toBe(0);
  expect(guardada(al)[0]).toMatchObject({ estado: 'RECHAZADA', motivoLocal: MOTIVO_LOCAL_ORIGEN });
  const b = await arrancar(montar(new Servidor(), al.copia())); // R1-20: tras reiniciar sigue igual
  expect(b.cola.get('cuota-2')).toMatchObject({ estado: 'RECHAZADA', motivoLocal: MOTIVO_LOCAL_ORIGEN });
});

test('R1-22 · variante: posiblemente enviada SIN origen: reconciliación por identidad sin LR-KS ni rechazo local', async () => {
  const al = new Almacen();
  al.datos.set(claveDe('http://x|A'), guardadaSinOrigen('ENVIADA'));
  const s = new Servidor();
  const o = await arrancar(montar(s, al));
  expect(o.cola.get('cuota-2')?.estado).toBe('RESULTADO_DESCONOCIDO');
  await o.reloj.avanzar(RECONCILIA);
  expect(s.posts.length).toBe(1);
  expect(s.peticionesLista.length).toBe(0);
  expect(o.cola.get('cuota-2')?.motivoLocal).toBeUndefined();
});
