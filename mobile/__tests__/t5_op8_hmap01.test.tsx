// ============================================================
// GAPTO MOBILE 2027
// Fichero: t5_op8_hmap01.test.tsx
// Ruta: mobile/__tests__/t5_op8_hmap01.test.tsx
// Descripción: F06 T5 · op 8 · H-MAP-01 (PROPUESTA_HMAP01 v0.1, 16960ab4…; mandato e9ee169c… bloque A): UNA sola
//   autoridad de escritura sobre la partición de fianzas de COLA-AR (`gapto.cola_ar.fianza.v1:<identidad>`) por
//   proceso. Casos H-01..H-11 de la propuesta (§4.2) por el adaptador real `colaFianzaDe` (AsyncStorage simulado y
//   controlable, AppState espiado, temporizadores de Jest) y por `ContratosFlujo` (cliente de fianza por defecto).
//   Cada caso discriminante FALLA sobre 70cdbdb y PASA con la corrección. H-12 = suites existentes sin tocar.
// Versión: 0.1.0 (F06 T5 · op 8, H-MAP-01, N1; mandato e9ee169c…, decisión b9305eb8…)
// Versión: 0.2.0 (F06 0912L tanda A · A4 · I2; ENMIENDA OP8 I2 v0.4 §4.1): H-06 y H-08b rehechos para la ruta inmediata (plazo 0, sin EN_PLAZO). H-06: una PENDIENTE_DE_ENVIO durable de la instancia anterior NO sale y la visible la recibe como pregunta y puede descartarla sin POST. H-08b: la retirada llega mientras la anterior espera la escritura de ENVIADA; el POST no sale de la anterior. Las guardas de H-MAP-01 no cambian.
// ============================================================

import './tiempos_rn';
import AsyncStorage from '@react-native-async-storage/async-storage';
import { act, render, screen, waitFor } from '@testing-library/react-native';
import React from 'react';
import { AppState } from 'react-native';
import { SafeAreaProvider } from 'react-native-safe-area-context';

import type { ClienteApi, Respuesta } from '../src/api/cliente';
import type { ClienteFianza } from '../src/api/fianza';
import * as Fianza from '../src/api/fianza';
import * as K from '../src/components/ColaAccionRapida';
import { claveFila, textosCola } from '../src/domain/fianza';
import { ContratosFlujo } from '../src/screens/ContratosScreen';
import {
  CLAVE_ALMACEN, CLAVE_ALMACEN_FIANZA, PLAZO_DESHACER_MS, type ColaAccionRapida, type IntencionCola,
} from '../src/state/colaAccionRapida';
import { ProveedorTema } from '../src/theme/tema';
import { AHORA, clienteApi, clienteContratos, METRICAS, nuevoId, vista } from './contratos_fixtures';

jest.mock('../src/api/fianza', () => {
  const real = jest.requireActual('../src/api/fianza');
  return { ...real, crearClienteFianza: jest.fn(real.crearClienteFianza) };
});

// ---------------------------------------------------------------- arnés
type Resp = Respuesta<unknown>;
const asentar = async () => {
  for (let i = 0; i < 40; i++) await Promise.resolve();
};
const avanzar = async (ms: number) => {
  await jest.advanceTimersByTimeAsync(ms);
  await asentar();
};

/** Almacén controlable sobre el AsyncStorage simulado: registro ordenado, escrituras retenibles y fallos a elección. */
class Almacen {
  datos = new Map<string, string>();
  log: { op: 'leer' | 'escribir' | 'escrito' | 'fallo'; k: string; t?: string; n: number }[] = [];
  retener = false;
  /** Retiene solo las escrituras cuyo contenido cumple la condicion (p. ej. la de ENVIADA, justo antes del POST). */
  retenerSi: ((t: string) => boolean) | null = null;
  retenidas: { soltar: () => void; fallar: () => void }[] = [];
  fallarEscritura = false;
  fallarLectura = false;
  private n = 0;
  instalar() {
    (AsyncStorage.getItem as jest.Mock).mockImplementation(async (k: string) => {
      this.log.push({ op: 'leer', k, n: ++this.n });
      if (this.fallarLectura && k.startsWith(CLAVE_ALMACEN_FIANZA)) throw new Error('lectura');
      return this.datos.get(k) ?? null;
    });
    (AsyncStorage.setItem as jest.Mock).mockImplementation(async (k: string, t: string) => {
      this.log.push({ op: 'escribir', k, t, n: ++this.n });
      let fallar = this.fallarEscritura;
      if (this.retener || (this.retenerSi?.(t) ?? false)) await new Promise<void>((r) => this.retenidas.push({ soltar: r, fallar: () => { fallar = true; r(); } }));
      if (fallar) {
        this.log.push({ op: 'fallo', k, n: ++this.n });
        throw new Error('almacén lleno');
      }
      this.datos.set(k, t);
      this.log.push({ op: 'escrito', k, t, n: ++this.n });
    });
  }
  claveFianza(): string | undefined {
    return [...this.datos.keys()].find((k) => k.startsWith(CLAVE_ALMACEN_FIANZA));
  }
  guardadas(): IntencionCola[] {
    const k = this.claveFianza();
    return k ? JSON.parse(this.datos.get(k)!) : [];
  }
  escriturasFianzaDesde(n0: number) {
    return this.log.filter((e) => e.n > n0 && e.op === 'escribir' && e.k.startsWith(CLAVE_ALMACEN_FIANZA));
  }
  get marca() {
    return this.n;
  }
}

/** Servidor de fianza simulado por cliente: cuenta POST por cliente e intención y responde según guion. */
class ServidorFianza {
  llamadas: { cliente: string; intencion: string; t: number }[] = [];
  enVuelo = new Map<string, number>();
  maxConcurrentes = new Map<string, number>();
  guion = new Map<string, (Resp | 'PENDIENTE')[]>();
  pendientes: ((r: Resp) => void)[] = [];
  cliente(nombre: string): ClienteFianza {
    const enviar = async (_id: string, p: { intencion_id: string }): Promise<Resp> => {
      this.llamadas.push({ cliente: nombre, intencion: p.intencion_id, t: Date.now() });
      const v = (this.enVuelo.get(p.intencion_id) ?? 0) + 1;
      this.enVuelo.set(p.intencion_id, v);
      this.maxConcurrentes.set(p.intencion_id, Math.max(v, this.maxConcurrentes.get(p.intencion_id) ?? 0));
      try {
        const g = (this.guion.get(nombre) ?? []).shift() ?? ({ tipo: 'INDETERMINADO', mensaje: '' } as Resp);
        if (g === 'PENDIENTE') return await new Promise<Resp>((r) => this.pendientes.push(r));
        return g;
      } finally {
        this.enVuelo.set(p.intencion_id, (this.enVuelo.get(p.intencion_id) ?? 1) - 1);
      }
    };
    return { ficha: jest.fn(), registrar: jest.fn(enviar), depositar: jest.fn(enviar), recuperar: jest.fn(enviar) } as unknown as ClienteFianza;
  }
  postsDe(cliente: string, desde = -Infinity) {
    return this.llamadas.filter((l) => l.cliente === cliente && l.t >= desde);
  }
}

/** AppState espiado: oyentes vivos (los retirados con `remove()` dejan de recibir) y recuento de altas y bajas. */
class EstadoApp {
  oyentes = new Set<(e: string) => void>();
  altas = 0;
  bajas = 0;
  espia: jest.SpyInstance | null = null;
  instalar() {
    this.espia = jest.spyOn(AppState, 'addEventListener').mockImplementation(((_: string, h: (e: string) => void) => {
      this.altas += 1;
      this.oyentes.add(h);
      return { remove: () => { this.bajas += 1; this.oyentes.delete(h); } };
    }) as never);
  }
  async emitir(e: string) {
    for (const h of [...this.oyentes]) h(e);
    await asentar();
  }
}

const app = (): ClienteApi => ({ yo: async () => ({ tipo: 'OK', datos: { nombre: 'Ana' } }) } as unknown as ClienteApi);
const OK: Resp = { tipo: 'OK', datos: { idempotente: false } };
const CONTRATO = 'c1';
let ni = 0;
const nueva = (contrato = CONTRATO) => {
  ni += 1;
  const id = `00000000-0000-4000-8000-${String(ni).padStart(12, '0')}`;
  return {
    clave: claveFila('FIANZA_V', contrato), ruta: 'FIANZA_V' as const, recursoId: contrato,
    payload: { intencion_id: id, importe: '100.00', fecha: '2026-11-10', cuenta_id: 'cta', deposito_row_version: 2 },
    textos: textosCola('FIANZA_V', '100.00'),
  };
};

let alm: Almacen;
let srv: ServidorFianza;
let est: EstadoApp;
beforeEach(async () => {
  jest.useFakeTimers();
  alm = new Almacen();
  alm.instalar();
  srv = new ServidorFianza();
  est = new EstadoApp();
  est.instalar();
});
afterEach(async () => {
  const retirar = (K as unknown as { retirarColaFianza?: () => Promise<void> }).retirarColaFianza;
  alm.retener = false;
  for (const r of alm.retenidas.splice(0)) r.soltar();
  if (retirar) await retirar();
  est.espia?.mockRestore();
  jest.useRealTimers();
});

/** Instancia de la partición para un cliente de fianza (el equivalente de un montaje del flujo) ya adoptada. */
async function instancia(nombre: string, cli = app()): Promise<ColaAccionRapida> {
  const c = K.colaFianzaDe(cli, srv.cliente(nombre));
  await avanzar(0);
  return c;
}
/** Lanza en `c` y la lleva a RESULTADO_DESCONOCIDO (el POST de su cliente responde INDETERMINADO). */
async function enDuda(c: ColaAccionRapida) {
  const n = nueva();
  expect(c.lanzar(n)).toBe(true);
  await avanzar(PLAZO_DESHACER_MS);
  return n;
}

// ================================================================== H-01 / H-02
test('H-01: montar, desmontar y volver a montar ContratosFlujo (sin cliente de fianza) NO crea otro cliente de fianza', async () => {
  const crear = Fianza.crearClienteFianza as unknown as jest.Mock;
  const montar = async () => {
    const r = render(
      <SafeAreaProvider initialMetrics={METRICAS}>
        <ProveedorTema forzar="light">
          <ContratosFlujo cliente={clienteApi()} contratos={clienteContratos()} propiedad={vista()} nuevoId={nuevoId} ahora={AHORA} onSalir={jest.fn()} />
        </ProveedorTema>
      </SafeAreaProvider>,
    );
    await waitFor(() => screen.getByTestId('contrato-fila-c1'));
    return r;
  };
  const r1 = await montar();
  const tras1 = crear.mock.calls.length;
  r1.unmount();
  const r2 = await montar();
  expect(crear.mock.calls.length).toBe(tras1); // el segundo montaje reutiliza el cliente de la app
  r2.unmount();
  await act(async () => { await asentar(); });
});

test('H-02: dos montajes con el MISMO cliente → una instancia y una suscripción; con OTRO cliente, la anterior queda retirada', async () => {
  const cli = app();
  const fA = srv.cliente('A');
  const q = K.colaFianzaDe(cli, fA);
  expect(K.colaFianzaDe(cli, fA)).toBe(q);
  await avanzar(0);
  expect(est.altas).toBe(1);
  const q2 = K.colaFianzaDe(cli, srv.cliente('B'));
  await avanzar(0);
  expect(q2).not.toBe(q);
  expect(est.bajas).toBe(1); // la suscripción de la anterior se retira
  expect(est.oyentes.size).toBe(1);
  expect(q.lanzar(nueva('c9'))).toBe(false); // la retirada ya no admite intenciones
  expect(q2.lanzar(nueva('c8'))).toBe(true);
});

// ================================================================== H-03 / H-04
test('H-03 (D-4): ninguna escritura del almacén pierde la intención vigente de la visible (background/foreground y reconciliaciones)', async () => {
  const q1 = await instancia('A');
  const ia = nueva('c2'); // la anterior tiene SU intención en duda (otro contrato) y la reconcilia con su lista vieja
  expect(q1.lanzar(ia)).toBe(true);
  await avanzar(PLAZO_DESHACER_MS);
  const q2 = await instancia('B');
  const ib = await enDuda(q2);
  const m0 = alm.log.find((e) => e.op === 'escrito' && (e.t ?? '').includes(ib.payload.intencion_id))!.n;
  await est.emitir('background');
  await est.emitir('active');
  await avanzar(60_000);
  // «muerte» del proceso en CUALQUIER momento: cada contenido escrito de K a partir de ahí debe conservar I_b
  const escritos = alm.log.filter((e) => e.n > m0 && e.op === 'escrito' && e.k.startsWith(CLAVE_ALMACEN_FIANZA));
  for (const e of escritos) expect(JSON.parse(e.t!).map((i: IntencionCola) => i.intencionId)).toContain(ib.payload.intencion_id);
  expect(alm.guardadas().map((i) => i.intencionId)).toContain(ib.payload.intencion_id);
});

test('H-03b: a una instancia retirada que aún recibe «active» (p. ej. un oyente que no se pudo dar de baja) no reanuda ni reescribe el almacén', async () => {
  const q1 = await instancia('A');
  const ia = nueva('c2');
  expect(q1.lanzar(ia)).toBe(true);
  await avanzar(PLAZO_DESHACER_MS);
  await instancia('B');
  const ib = await enDuda(K.colaFianzaDe(app(), srv.cliente('B')));
  const m0 = alm.marca;
  const n0 = srv.llamadas.length;
  const temporizadores0 = jest.getTimerCount();
  K.manejarEstadoApp(q1, 'background');
  K.manejarEstadoApp(q1, 'active');
  await asentar();
  expect(jest.getTimerCount()).toBe(temporizadores0); // D-6: la retirada no reprograma reconciliaciones
  await avanzar(60_000);
  const escritos = alm.log.filter((e) => e.n > m0 && e.op === 'escrito' && e.k.startsWith(CLAVE_ALMACEN_FIANZA));
  for (const e of escritos) expect(JSON.parse(e.t!).map((i: IntencionCola) => i.intencionId)).toContain(ib.payload.intencion_id);
  expect(srv.llamadas.slice(n0).filter((l) => l.cliente === 'A')).toHaveLength(0);
});

test('H-04: la sucesora NO lee el almacén hasta que la autoridad anterior ha terminado de escribir', async () => {
  const q1 = await instancia('A');
  alm.retener = true;
  expect(q1.lanzar(nueva())).toBe(true); // q1 encola una escritura que queda retenida
  await asentar();
  expect(alm.retenidas.length).toBeGreaterThan(0);
  const m0 = alm.marca;
  K.colaFianzaDe(app(), srv.cliente('B'));
  await asentar();
  const leeAntes = alm.log.some((e) => e.n > m0 && e.op === 'leer' && e.k.startsWith(CLAVE_ALMACEN_FIANZA));
  alm.retener = false;
  for (const r of alm.retenidas.splice(0)) r.soltar();
  await avanzar(0);
  expect(leeAntes).toBe(false);
  // la escritura retenida de la anterior se completa al soltarla: es la PRIMERA «escrito» de K tras la marca
  const escritoQ1 = alm.log.find((e) => e.n > m0 && e.op === 'escrito' && e.k.startsWith(CLAVE_ALMACEN_FIANZA));
  const lecturaQ2 = alm.log.find((e) => e.n > m0 && e.op === 'leer' && e.k.startsWith(CLAVE_ALMACEN_FIANZA));
  expect(escritoQ1).toBeDefined();
  expect(lecturaQ2).toBeDefined();
  expect(lecturaQ2!.n).toBeGreaterThan(escritoQ1!.n);
});

// ================================================================== H-05 / H-06 / H-07 (misma intención)
test('H-05 (D-1): con la misma intención en duda, todos los POST salen de UNA instancia y nunca hay dos a la vez', async () => {
  const q1 = await instancia('A');
  const i1 = await enDuda(q1);
  const n0 = srv.llamadas.length; // POST hechos ANTES de que exista la sucesora (el primero, legítimo, de A)
  await instancia('B'); // otro montaje: restaura la misma intención
  await avanzar(60_000);
  const despues = srv.llamadas.slice(n0).filter((l) => l.intencion === i1.payload.intencion_id);
  expect(despues.filter((l) => l.cliente === 'A')).toHaveLength(0);
  expect(despues.filter((l) => l.cliente === 'B').length).toBeGreaterThan(0);
  expect(srv.maxConcurrentes.get(i1.payload.intencion_id)).toBe(1);
});

test('H-06 (D-2, I2): una PENDIENTE_DE_ENVIO durable de la instancia anterior NO sale y la visible puede descartarla sin POST', async () => {
  const q1 = await instancia('A');
  const i1 = nueva();
  alm.retenerSi = (t) => t.includes('"estado":"ENVIADA"'); // A se queda con PENDIENTE durable y ENVIADA en espera
  expect(q1.lanzar(i1)).toBe(true);
  await asentar();
  expect(alm.guardadas().find((i) => i.intencionId === i1.payload.intencion_id)?.estado).toBe('PENDIENTE_DE_ENVIO');
  const q2 = K.colaFianzaDe(app(), srv.cliente('B'));
  await asentar();
  alm.retenerSi = null;
  for (const r of alm.retenidas.splice(0)) r.fallar(); // la escritura de ENVIADA de la retirada no llega
  await avanzar(0);
  expect(q2.get(i1.clave)?.estado).toBe('PENDIENTE_DE_ENVIO');
  expect(q2.get(i1.clave)?.pregunta).toBe(true);
  q2.descartar(i1.clave);
  await avanzar(60_000);
  expect(srv.llamadas.filter((l) => l.intencion === i1.payload.intencion_id)).toHaveLength(0);
});

test('H-07 (D-3): una BLOQUEADA resuelta en la visible no la sobrescribe la instancia anterior', async () => {
  const q1 = await instancia('A');
  const i1 = await enDuda(q1);
  srv.guion.set('B', [{ tipo: 'RECHAZADO', codigo: 'VERSION_DESFASADA', mensaje: 'Versión desfasada' }]);
  const q2 = await instancia('B');
  await avanzar(2_500); // primera reconciliación de la visible → BLOQUEADA (rechazo tipado tras la duda)
  expect(q2.get(i1.clave)?.estado).toBe('BLOQUEADA');
  await avanzar(60_000); // la anterior no puede reescribir el almacén
  const g = alm.guardadas().find((i) => i.intencionId === i1.payload.intencion_id);
  expect(g?.estado).toBe('BLOQUEADA');
  expect(g?.motivo).toBe('VERSION_DESFASADA');
});

// ================================================================== H-08 / H-09 / H-10
test('H-08 (R-P2): retirada con un POST en vuelo: la anterior NO escribe al recibir la respuesta; la sucesora reconcilia la MISMA intención', async () => {
  srv.guion.set('A', ['PENDIENTE']);
  const q1 = await instancia('A');
  const i1 = nueva();
  expect(q1.lanzar(i1)).toBe(true);
  await avanzar(PLAZO_DESHACER_MS); // POST de A en vuelo
  expect(srv.pendientes).toHaveLength(1);
  srv.guion.set('B', [OK]);
  const q2 = await instancia('B');
  const m0 = alm.marca;
  srv.pendientes.shift()!(OK); // la respuesta del POST de la retirada llega ahora
  await asentar();
  expect(alm.escriturasFianzaDesde(m0)).toHaveLength(0); // la retirada no escribe
  await avanzar(60_000);
  const posts = srv.llamadas.filter((l) => l.intencion === i1.payload.intencion_id);
  expect(posts.map((p) => p.cliente)).toEqual(['A', 'B']);
  expect(alm.guardadas().find((i) => i.intencionId === i1.payload.intencion_id)).toBeUndefined();
  expect(q2.get(i1.clave)?.estado ?? 'CONFIRMADA').not.toBe('RESULTADO_DESCONOCIDO');
});

test('H-08b: retirada mientras la anterior ESPERA la escritura previa al POST: el POST no sale de la anterior', async () => {
  const q1 = await instancia('A');
  const i1 = nueva();
  // I2: el envío arranca al lanzar; la retención se arma ANTES
  alm.retenerSi = (t) => t.includes('"estado":"ENVIADA"');
  expect(q1.lanzar(i1)).toBe(true);
  await asentar();
  // se retiene SOLO la escritura de ENVIADA (la ultima antes del POST): la unica guarda que queda es `ausente`
  alm.retenerSi = (t) => t.includes('"estado":"ENVIADA"');
  await avanzar(0);
  expect(alm.retenidas).toHaveLength(1);
  expect(srv.llamadas).toHaveLength(0);
  const n0 = srv.llamadas.length;
  K.colaFianzaDe(app(), srv.cliente('B')); // la sucesora la retira mientras espera
  await asentar();
  alm.retenerSi = null;
  for (const r of alm.retenidas.splice(0)) r.soltar();
  await avanzar(0);
  expect(srv.llamadas.slice(n0).filter((l) => l.cliente === 'A' && l.intencion === i1.payload.intencion_id)).toHaveLength(0);
});

test('H-09: si la escritura retenida de la anterior FALLA, la sucesora espera igual, lee después y adopta sin bloquearse', async () => {
  const q1 = await instancia('A');
  alm.retener = true;
  expect(q1.lanzar(nueva())).toBe(true);
  await asentar();
  const m0 = alm.marca;
  const q2 = K.colaFianzaDe(app(), srv.cliente('B'));
  await asentar();
  const leeAntes = alm.log.some((e) => e.n > m0 && e.op === 'leer' && e.k.startsWith(CLAVE_ALMACEN_FIANZA));
  alm.retener = false;
  for (const r of alm.retenidas.splice(0)) r.fallar();
  await avanzar(0);
  expect(leeAntes).toBe(false);
  expect(q2.identidadActual()).not.toBeNull();
  expect(q2.ilegible()).toBe(false);
});

test('H-09b: si la LECTURA de la sucesora falla, el almacén es ilegible y bloqueante (MIN §3.6 B, autorizado por CONT C-6 intacta)', async () => {
  await instancia('A');
  alm.fallarLectura = true;
  const q2 = await instancia('B');
  expect(q2.ilegible()).toBe(true);
  expect(q2.lanzar(nueva('c7'))).toBe(false);
  expect(srv.postsDe('B')).toHaveLength(0);
});

test('H-10: la instancia retirada con una reconciliación pendiente NO hace POST ni escribe, aunque falle la persistencia', async () => {
  const q1 = await instancia('A');
  const i1 = await enDuda(q1);
  const n0 = srv.llamadas.length; // POST hechos ANTES de que exista la sucesora
  const q2 = K.colaFianzaDe(app(), srv.cliente('B'));
  await avanzar(0);
  const m0 = alm.marca;
  alm.fallarEscritura = true;
  await avanzar(60_000);
  expect(srv.llamadas.slice(n0).filter((l) => l.cliente === 'A' && l.intencion === i1.payload.intencion_id)).toHaveLength(0);
  // ninguna escritura con la vista vieja de la anterior (sin la duda de la sucesora): todas las de K son de la sucesora
  for (const e of alm.escriturasFianzaDesde(m0)) {
    const lista = JSON.parse(e.t!) as IntencionCola[];
    expect(lista.find((x) => x.intencionId === i1.payload.intencion_id)?.dudoso).toBe(true);
  }
  expect(q2.get(i1.clave)).toBeDefined();
});

// ================================================================== H-11 (histórica v2: no regresión)
test('H-11: la cola histórica v2 sigue siendo UNA por cliente y no toca la partición de fianzas', async () => {
  const cli = app();
  const h1 = K.colaDe(cli);
  expect(K.colaDe(cli)).toBe(h1);
  await avanzar(0);
  expect(est.altas).toBe(1);
  expect(est.bajas).toBe(0);
  expect(alm.log.every((e) => !e.k.startsWith(CLAVE_ALMACEN_FIANZA))).toBe(true);
  expect(alm.log.some((e) => e.op === 'leer' && e.k.startsWith(CLAVE_ALMACEN))).toBe(true);
});
