// ============================================================
// GAPTO MOBILE 2027
// Fichero: t5_op8_fianza.test.tsx
// Ruta: mobile/__tests__/t5_op8_fianza.test.tsx
// Descripción: F06 T5 · E5 op 8 mínima · partición de fianzas de COLA-AR (CONTRATO_E5_OP8_MIN v0.2.3 §3.6; decisión C-6; M-12 y M-14) y ficha de la fianza (§7). Casos obligatorios MOV-01..MOV-12 (§8.2 bis), REP-08 del lado del cliente y las precisiones PE-V023-01 (persistencia esperada antes de CADA POST, también en los reenvíos; lo enviado nunca vuelve a ser descartable; una escritura antigua no pisa una más nueva), PE-V023-02 (un rechazo tipado solo es definitivo con UN envío acreditado; inconsistencia y colisión de identidad siempre BLOQUEADA; el reintento de una BLOQUEADA que falla antes del POST la conserva) y PE-V023-03 (aislamiento material de las particiones y estructura inválida). Deterministas: reloj y temporizadores simulados, almacén en memoria y servidor simulado idempotente por intención.
// Versión: 0.1.0 (F06 T5 E5 op 8 mínima, parte B, B8)
// Versión: 0.2.0 (F06 0912L tanda A · A4 · I2; ENMIENDA OP8 I2 v0.4 §4.1-§4.2): MOV-01 rehecho para la ruta inmediata (plazo 0): un fallo NOTIFICADO del almacén al escribir PENDIENTE_DE_ENVIO no inicia el POST y, al releer, no hay registro durable (T0a): la intención no existe. A1 abre «Buscar otra persona» (I2-D2) antes de mirar la lista completa. El resto de MOV, REP-08 y PE-V023 pasan sin cambios con plazo 0 (las esperas de PLAZO_DESHACER_MS quedan como margen).
// ============================================================

import './tiempos_rn';
import { act, fireEvent, render, screen } from '@testing-library/react-native';
import React from 'react';
import { SafeAreaProvider } from 'react-native-safe-area-context';

import type { ClienteApi, Respuesta } from '../src/api/cliente';
import type { ClienteFianza, FichaFianza } from '../src/api/fianza';
import { claveFila, textosCola, TEXTO_ILEGIBLE, TEXTO_NO_ES_INGRESO, TEXTO_PREGUNTA_ACREEDOR, TEXTO_SIN_DEVOLUCION } from '../src/domain/fianza';
import { FianzaScreen } from '../src/screens/FianzaScreen';
import {
  CLAVE_ALMACEN_FIANZA,
  ColaAccionRapida,
  CONFIG_FIANZA,
  PLAZO_DESHACER_MS,
  claveDe,
  type AlmacenCola,
  type EjecutorCola,
  type IntencionCola,
  type Temporizadores,
} from '../src/state/colaAccionRapida';
import { ProveedorTema } from '../src/theme/tema';

// ---------------------------------------------------------------- arnés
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
  for (let i = 0; i < 30; i++) await Promise.resolve();
};

class Almacen implements AlmacenCola {
  datos = new Map<string, string>();
  fallar = false;
  fallarLectura = false;
  /** Retardo de cada escritura (ms reales simulados con promesas): permite ver el orden de las escrituras. */
  retardos: number[] = [];
  orden: string[] = [];
  leer = async (k: string) => {
    if (this.fallarLectura) throw new Error('lectura');
    return this.datos.get(k) ?? null;
  };
  escribir = async (k: string, t: string) => {
    if (this.fallar) throw new Error('almacén lleno');
    const espera = this.retardos.shift() ?? 0;
    for (let i = 0; i < espera; i++) await Promise.resolve();
    this.datos.set(k, t);
    this.orden.push(t);
  };
}
const IDENT = 'A';
const CLAVE = `${CLAVE_ALMACEN_FIANZA}:${IDENT}`;
const CONTRATO = 'c1';

type Resp = Respuesta<unknown>;
class Servidor {
  aplicadas = new Map<string, unknown>();
  llamadas: IntencionCola[] = [];
  /** Guion por llamada: OK aplica; 'PIERDE' aplica y la respuesta se pierde; 'NO_LLEGA' no aplica (INDETERMINADO); o la respuesta tal cual. */
  guion: ('PIERDE' | 'NO_LLEGA' | Resp)[] = [];
  owner = IDENT;
  ejecutor(): EjecutorCola {
    return {
      enviar: async (i) => {
        this.llamadas.push(JSON.parse(JSON.stringify(i)));
        const g = this.guion.shift();
        if (g === 'NO_LLEGA') return { tipo: 'INDETERMINADO', mensaje: '' };
        if (g === 'PIERDE') {
          this.aplicadas.set(i.intencionId, i.payload);
          return { tipo: 'INDETERMINADO', mensaje: '' };
        }
        if (g) return g;
        const previa = this.aplicadas.has(i.intencionId);
        this.aplicadas.set(i.intencionId, i.payload);
        return { tipo: 'OK', datos: { idempotente: previa } };
      },
      identidad: async () => this.owner,
      estadoPrevision: async () => null,
    };
  }
}
const rechazo = (codigo: string, mensaje = `Motivo ${codigo}`): Resp => ({ tipo: 'RECHAZADO', codigo, mensaje });

function cola(srv: Servidor, alm: Almacen, reloj: Reloj, config = CONFIG_FIANZA) {
  return new ColaAccionRapida(srv.ejecutor(), alm, reloj, config);
}
let n = 0;
const nueva = (ruta: 'FIANZA_R' | 'FIANZA_D' | 'FIANZA_V' = 'FIANZA_V', importe = '100.00') => {
  n += 1;
  const id = `00000000-0000-4000-8000-${String(n).padStart(12, '0')}`;
  return { clave: claveFila(ruta, CONTRATO), ruta, recursoId: CONTRATO,
    payload: { intencion_id: id, importe, fecha: '2026-11-10', cuenta_id: 'cta', deposito_row_version: 2 },
    textos: textosCola(ruta, importe) };
};
async function lanzadaYVencida(c: ColaAccionRapida, reloj: Reloj, n0 = nueva()) {
  await c.restaurar();
  expect(c.lanzar(n0)).toBe(true);
  await reloj.avanzar(PLAZO_DESHACER_MS);
  return n0;
}
const viva = (c: ColaAccionRapida) => c.get(claveFila('FIANZA_V', CONTRATO))!;

// ================================================================== MOV-01..08
test('MOV-01 (I2 T6/T0a): si falla la escritura de PENDIENTE_DE_ENVIO no sale ningún POST y, sin registro durable, la intención no existe', async () => {
  const srv = new Servidor(), alm = new Almacen(), reloj = new Reloj();
  const c = cola(srv, alm, reloj);
  await c.restaurar();
  alm.fallar = true;
  expect(c.lanzar(nueva())).toBe(true);
  await reloj.avanzar(PLAZO_DESHACER_MS);
  expect(srv.llamadas).toHaveLength(0);
  expect(c.get(claveFila('FIANZA_V', CONTRATO))).toBeUndefined();
  expect(JSON.parse(alm.datos.get(CLAVE) ?? '[]')).toEqual([]);            // nada durable de la intención
});

test('MOV-02/03: cierre tras el POST sin respuesta → al reabrir, la MISMA intención y payload, en resultado desconocido y dudosa', async () => {
  const srv = new Servidor(), alm = new Almacen(), reloj = new Reloj();
  const c1 = cola(srv, alm, reloj);
  srv.guion = ['PIERDE'];
  const n0 = await lanzadaYVencida(c1, reloj);
  expect(srv.llamadas).toHaveLength(1);
  const c2 = cola(srv, alm, new Reloj());   // la app se cierra y se reabre
  await c2.restaurar();
  const i = viva(c2);
  expect(i.estado).toBe('RESULTADO_DESCONOCIDO');
  expect(i.intencionId).toBe(n0.payload.intencion_id);
  expect(i.payload).toEqual(n0.payload);
  expect(i.dudoso).toBe(true);
  c2.reintentar(i.clave);                    // «Reintentar» = misma intención
  await asentar();
  expect(srv.llamadas[1].intencionId).toBe(n0.payload.intencion_id);
  expect(viva(c2).estado).toBe('CONFIRMADA');
});

test('MOV-04: timeout, la original confirma tarde y el reenvío idempotente lo resuelve (nunca una intención nueva)', async () => {
  const srv = new Servidor(), alm = new Almacen(), reloj = new Reloj();
  const c = cola(srv, alm, reloj);
  srv.guion = ['PIERDE'];
  const n0 = await lanzadaYVencida(c, reloj);
  expect(viva(c).estado).toBe('RESULTADO_DESCONOCIDO');
  await reloj.avanzar(2000);
  expect(srv.llamadas.map((x) => x.intencionId)).toEqual([n0.payload.intencion_id, n0.payload.intencion_id]);
  expect(viva(c).estado).toBe('CONFIRMADA');
});

test('MOV-05: con V1 en resultado desconocido no se puede lanzar V2 (ni descartar la V1)', async () => {
  const srv = new Servidor(), alm = new Almacen(), reloj = new Reloj();
  const c = cola(srv, alm, reloj);
  srv.guion = ['NO_LLEGA', 'NO_LLEGA', 'NO_LLEGA'];
  await lanzadaYVencida(c, reloj);
  expect(viva(c).estado).toBe('RESULTADO_DESCONOCIDO');
  expect(c.lanzar(nueva())).toBe(false);
  c.descartar(viva(c).clave);                // M-MOV-2: no se descarta lo que pudo salir
  expect(viva(c).estado).toBe('RESULTADO_DESCONOCIDO');
});

test('MOV-06: cambio de identidad servida: la intención se queda con la suya y vuelve al volver', async () => {
  const srv = new Servidor(), alm = new Almacen(), reloj = new Reloj();
  const c = cola(srv, alm, reloj);
  srv.guion = ['NO_LLEGA', 'NO_LLEGA'];
  await lanzadaYVencida(c, reloj);
  srv.owner = 'B';
  c.alSegundoPlano();
  c.alPrimerPlano();
  await asentar();
  expect(c.identidadActual()).toBe('B');
  expect(c.get(claveFila('FIANZA_V', CONTRATO))).toBeUndefined();
  expect(JSON.parse(alm.datos.get(CLAVE)!)[0].estado).toBe('RESULTADO_DESCONOCIDO');
  srv.owner = IDENT;
  c.alSegundoPlano();
  c.alPrimerPlano();
  await asentar();
  expect(viva(c).estado).toBe('RESULTADO_DESCONOCIDO');
});

test('MOV-07: un fallo de LECTURA del almacén no se adopta: ilegible, ninguna operación nueva y 0 POST', async () => {
  const srv = new Servidor(), alm = new Almacen(), reloj = new Reloj();
  alm.fallarLectura = true;
  const c = cola(srv, alm, reloj);
  await c.restaurar();
  expect(c.ilegible()).toBe(true);
  expect(c.lanzar(nueva())).toBe(false);
  await reloj.avanzar(PLAZO_DESHACER_MS);
  expect(srv.llamadas).toHaveLength(0);
});

test('MOV-08: un rechazo genérico no definitivo (sin código tipado) conserva la intención', async () => {
  const srv = new Servidor(), alm = new Almacen(), reloj = new Reloj();
  const c = cola(srv, alm, reloj);
  srv.guion = [rechazo('RESULTADO_NO_CONFIRMADO')];
  await lanzadaYVencida(c, reloj);
  expect(viva(c).estado).toBe('RESULTADO_DESCONOCIDO');
});

// ================================================================== MOV-09..12 (AJ-V022-04)
test('MOV-09: FIANZA_INCONSISTENTE → BLOQUEADA durable → reinicio → sigue BLOQUEADA y no admite otra intención', async () => {
  const srv = new Servidor(), alm = new Almacen(), reloj = new Reloj();
  const c1 = cola(srv, alm, reloj);
  srv.guion = [rechazo('FIANZA_INCONSISTENTE')];
  await lanzadaYVencida(c1, reloj);
  expect(viva(c1).estado).toBe('BLOQUEADA');
  expect(JSON.parse(alm.datos.get(CLAVE)!)[0].estado).toBe('BLOQUEADA');   // M-MOV-4
  const c2 = cola(srv, alm, new Reloj());
  await c2.restaurar();
  expect(viva(c2).estado).toBe('BLOQUEADA');
  expect(c2.lanzar(nueva())).toBe(false);                                  // M-MOV-5
});

test('MOV-10: IDENTIDAD_REUTILIZADA → BLOQUEADA; cerrar() y descartar() no la eliminan', async () => {
  const srv = new Servidor(), alm = new Almacen(), reloj = new Reloj();
  const c = cola(srv, alm, reloj);
  srv.guion = [rechazo('IDENTIDAD_REUTILIZADA_CON_OTRA_INTENCION')];
  await lanzadaYVencida(c, reloj);
  const k = viva(c).clave;
  c.cerrar(k);
  c.descartar(k);
  await asentar();
  expect(viva(c).estado).toBe('BLOQUEADA');
});

test('MOV-11: JSON ilegible en la partición de fianzas → intento de envío → 0 POST y el contenido original sin sobrescribir', async () => {
  const srv = new Servidor(), alm = new Almacen(), reloj = new Reloj();
  alm.datos.set(CLAVE, '{esto no es json');
  const c = cola(srv, alm, reloj);
  await c.restaurar();
  expect(c.ilegible()).toBe(true);
  expect(c.lanzar(nueva())).toBe(false);
  await reloj.avanzar(PLAZO_DESHACER_MS + 30000);
  expect(srv.llamadas).toHaveLength(0);
  expect(alm.datos.get(CLAVE)).toBe('{esto no es json');                    // M-MOV-6
});

test.each([
  ['estado desconocido', [{ clave: 'FIANZA_V:c1', intencionId: 'i1', ruta: 'FIANZA_V', estado: 'RARO', envios: 1, payload: { intencion_id: 'i1' }, textos: {} }]],
  ['campos esenciales ausentes', [{ clave: 'FIANZA_V:c1', ruta: 'FIANZA_V', estado: 'ENVIADA' }]],
  ['claves de fila duplicadas', [
    { clave: 'FIANZA_V:c1', intencionId: 'i1', ruta: 'FIANZA_V', estado: 'ENVIADA', envios: 1, payload: { intencion_id: 'i1' }, textos: {} },
    { clave: 'FIANZA_V:c1', intencionId: 'i2', ruta: 'FIANZA_V', estado: 'ENVIADA', envios: 1, payload: { intencion_id: 'i2' }, textos: {} }]],
  ['no es una lista', { clave: 'x' }],
])('MOV-12 / PE-V023-03: JSON válido con estructura inválida (%s) no se adopta como cola vacía', async (_n, contenido) => {
  const srv = new Servidor(), alm = new Almacen(), reloj = new Reloj();
  const texto = JSON.stringify(contenido);
  alm.datos.set(CLAVE, texto);
  const c = cola(srv, alm, reloj);
  await c.restaurar();
  expect(c.ilegible()).toBe(true);
  expect(c.lanzar(nueva())).toBe(false);
  expect(alm.datos.get(CLAVE)).toBe(texto);
});

// ================================================================== REP-08 y PE-V023-02 (definitividad)
test('REP-08: tras un resultado desconocido, un rechazo REVERSIBLE del reenvío NO libera (BLOQUEADA) y la original puede confirmar después', async () => {
  const srv = new Servidor(), alm = new Almacen(), reloj = new Reloj();
  const c = cola(srv, alm, reloj);
  srv.guion = ['NO_LLEGA', rechazo('CUENTA_SIN_CAPACIDAD')];
  await lanzadaYVencida(c, reloj);
  await reloj.avanzar(2000);
  expect(viva(c).estado).toBe('BLOQUEADA');                                 // M-MOV-7
  expect(viva(c).motivo).toBe('CUENTA_SIN_CAPACIDAD');
  expect(c.lanzar(nueva())).toBe(false);
  c.reintentar(viva(c).clave);                                              // la original confirmó (idempotente)
  await asentar();
  expect(viva(c).estado).toBe('CONFIRMADA');
  expect(new Set(srv.llamadas.map((x) => x.intencionId)).size).toBe(1);
});

test('PE-V023-02: con UN solo envío acreditado, un rechazo tipado es RECHAZADA; tras un desconocido, solo los concluyentes', async () => {
  const s1 = new Servidor(), a1 = new Almacen(), r1 = new Reloj();
  const c1 = cola(s1, a1, r1);
  s1.guion = [rechazo('CUENTA_SIN_CAPACIDAD')];
  await lanzadaYVencida(c1, r1);
  expect(viva(c1).estado).toBe('RECHAZADA');
  const s2 = new Servidor(), a2 = new Almacen(), r2 = new Reloj();
  const c2 = cola(s2, a2, r2);
  s2.guion = ['NO_LLEGA', rechazo('DEPOSITO_LIQUIDADO')];
  await lanzadaYVencida(c2, r2);
  await r2.avanzar(2000);
  expect(viva(c2).estado).toBe('RECHAZADA');
});

test('PE-V023-02: tras un REINICIO no hay envío único acreditado: un rechazo tipado reversible bloquea (M-14)', async () => {
  const srv = new Servidor(), alm = new Almacen(), reloj = new Reloj();
  const c1 = cola(srv, alm, reloj);
  srv.guion = ['PIERDE'];
  await lanzadaYVencida(c1, reloj);
  const c2 = cola(srv, alm, new Reloj());
  await c2.restaurar();
  srv.guion = [rechazo('TITULARIDAD_CAMBIADA')];
  c2.reintentar(viva(c2).clave);
  await asentar();
  expect(viva(c2).estado).toBe('BLOQUEADA');
});

test('PE-V023-02: el reintento de una BLOQUEADA que falla ANTES del POST la conserva (0 POST nuevos)', async () => {
  const srv = new Servidor(), alm = new Almacen(), reloj = new Reloj();
  const c = cola(srv, alm, reloj);
  srv.guion = [rechazo('FIANZA_INCONSISTENTE')];
  await lanzadaYVencida(c, reloj);
  const antes = srv.llamadas.length;
  alm.fallar = true;
  c.reintentar(viva(c).clave);
  await asentar();
  expect(srv.llamadas).toHaveLength(antes);
  expect(viva(c).estado).toBe('BLOQUEADA');
});

// ================================================================== PE-V023-01 (persistencia antes de CADA POST)
test('PE-V023-01: el reenvío de la reconciliación espera la persistencia; si falla, no sale y la intención sigue sin ser descartable', async () => {
  const srv = new Servidor(), alm = new Almacen(), reloj = new Reloj();
  const c = cola(srv, alm, reloj);
  srv.guion = ['NO_LLEGA'];
  await lanzadaYVencida(c, reloj);
  alm.fallar = true;
  await reloj.avanzar(2000);
  expect(srv.llamadas).toHaveLength(1);
  expect(viva(c).estado).toBe('RESULTADO_DESCONOCIDO');
  c.descartar(viva(c).clave);
  expect(viva(c)).toBeDefined();
  alm.fallar = false;
  await reloj.avanzar(5000);
  expect(srv.llamadas).toHaveLength(2);
  expect(srv.llamadas[1].intencionId).toBe(srv.llamadas[0].intencionId);
});

test('PE-V023-01: las escrituras se serializan: una antigua y lenta no pisa una más nueva', async () => {
  const srv = new Servidor(), alm = new Almacen(), reloj = new Reloj();
  const c = cola(srv, alm, reloj);
  await c.restaurar();
  srv.guion = ['NO_LLEGA', 'NO_LLEGA', 'NO_LLEGA', 'NO_LLEGA'];
  alm.retardos = [200];                     // la PRIMERA escritura (EN_PLAZO, al lanzar) es la más lenta
  c.lanzar(nueva());
  await reloj.avanzar(PLAZO_DESHACER_MS);
  for (let i = 0; i < 12; i++) await asentar();
  const vivas = c.intenciones().filter((i) => !['CONFIRMADA', 'RECHAZADA', 'CANCELADA'].includes(i.estado));
  expect(vivas[0].estado).toBe('RESULTADO_DESCONOCIDO');
  expect(JSON.parse(alm.datos.get(CLAVE)!)).toEqual(JSON.parse(JSON.stringify(vivas)));  // lo guardado = lo último
});

// ================================================================== PE-V023-03 (aislamiento de particiones)
test('PE-V023-03: la partición histórica no toca las claves de fianza y la de fianzas no toca las históricas', async () => {
  const srv = new Servidor(), datos = new Map<string, string>(), reloj = new Reloj();
  const escritas: Record<string, string[]> = { historica: [], fianzas: [] };
  const almacenDe = (quien: 'historica' | 'fianzas'): AlmacenCola => ({
    leer: async (k) => {
      escritas[quien].push(`leer:${k}`);
      return datos.get(k) ?? null;
    },
    escribir: async (k, t) => {
      escritas[quien].push(`escribir:${k}`);
      datos.set(k, t);
    },
  });
  const historica = new ColaAccionRapida(srv.ejecutor(), almacenDe('historica'), reloj);
  const fianzas = new ColaAccionRapida(srv.ejecutor(), almacenDe('fianzas'), reloj, CONFIG_FIANZA);
  await historica.restaurar();
  await fianzas.restaurar();
  srv.guion = ['NO_LLEGA', 'NO_LLEGA'];
  fianzas.lanzar(nueva());
  await reloj.avanzar(PLAZO_DESHACER_MS + 2000);
  expect(escritas.fianzas.length).toBeGreaterThan(0);
  expect(escritas.fianzas.every((x) => x.endsWith(`${CLAVE_ALMACEN_FIANZA}:${IDENT}`))).toBe(true);
  expect(escritas.historica.every((x) => x.endsWith(claveDe(IDENT)))).toBe(true);
  expect(datos.get(claveDe(IDENT))).toBe('[]');               // solo la histórica escribió su clave (sin fianzas)
  expect(historica.intenciones()).toHaveLength(0);
  expect(fianzas.intenciones()).toHaveLength(1);
});

// ================================================================== ficha (§7)
const METRICAS = { frame: { x: 0, y: 0, width: 393, height: 852 }, insets: { top: 59, left: 0, right: 0, bottom: 34 } };
const ok = <T,>(datos: T): Respuesta<T> => ({ tipo: 'OK', datos });
const fichaAusente = (x: Partial<FichaFianza> = {}): FichaFianza => ({
  contrato_id: CONTRATO, contrato_row_version: 1, origen: 'NUEVO', par: 'AUSENCIA_LEGITIMA', motivo: null, fianza: null,
  deposito: null, alcance_titularidad: 'EXCLUSIVA',
  acciones: { registrar: { permitida: true, motivo: null }, depositar: { permitida: false, motivo: 'FIANZA_INEXISTENTE' },
              recuperar: { permitida: false, motivo: 'FIANZA_INEXISTENTE' } }, ...x,
});

function montar(f: FichaFianza, c: ColaAccionRapida, terceros = [{ id: 't1', nombre: 'Luis Acreedor', naturaleza: 'PERSONA', enabled: true, row_version: 1 },
  { id: 'o1', nombre: 'IVIMA', naturaleza: 'ORGANISMO', enabled: true, row_version: 1 }]) {
  const fianza: ClienteFianza = { ficha: jest.fn(async () => ok(f)), registrar: jest.fn(), depositar: jest.fn(), recuperar: jest.fn() } as never;
  const cliente = {
    cuentasElegibles: jest.fn(async () => ok({ operacion: 'INGRESO', cuentas: [{ cuenta_id: 'cta', nombre: 'Cuenta solo mía', moneda: 'EUR' }] })),
    listarTerceros: jest.fn(async () => ok({ terceros })),
  } as unknown as ClienteApi;
  render(
    <SafeAreaProvider initialMetrics={METRICAS}>
      <ProveedorTema forzar="light">
        <FianzaScreen cliente={cliente} fianza={fianza} cola={c} contratoId={CONTRATO} contratoNombre="26-HAB1" nuevoId={() => 'nuevo-id'}
          ahora={() => new Date(2026, 10, 20, 10)} avisoPrueba onAtras={jest.fn()} />
      </ProveedorTema>
    </SafeAreaProvider>,
  );
  return { fianza, cliente };
}
const esperar = async () => {
  for (let i = 0; i < 6; i++) await act(async () => { await new Promise((r) => setTimeout(r, 0)); });
};

test('A1: importe vacío y sin propuesta; acreedor sin preselección bajo la pregunta; no es un ingreso; sin devolución; aviso de prueba', async () => {
  const c = cola(new Servidor(), new Almacen(), new Reloj());
  await c.restaurar();
  montar(fichaAusente(), c);
  await esperar();
  fireEvent.press(screen.getByTestId('fianza-registrar'));
  await esperar();
  expect(screen.getByTestId('fianza-importe').props.value).toBe('');
  expect(screen.getByText(TEXTO_PREGUNTA_ACREEDOR)).toBeTruthy();
  expect(screen.getByText(TEXTO_NO_ES_INGRESO)).toBeTruthy();
  expect(screen.getByText(TEXTO_SIN_DEVOLUCION)).toBeTruthy();
  expect(screen.getByTestId('fianza-aviso-prueba')).toBeTruthy();
  fireEvent.press(screen.getByTestId('fianza-buscar-otra'));              // I2-D2: sin personas del contrato, la búsqueda
  expect(screen.getByTestId('fianza-tercero-t1').props.accessibilityState.selected).toBe(false);
  expect(screen.queryByTestId('fianza-tercero-o1')).toBeNull();          // un ORGANISMO no es acreedor (M-13)
  fireEvent.press(screen.getByTestId('fianza-guardar'));                  // sin importe: el formulario se conserva
  expect(screen.getByTestId('fianza-falta')).toBeTruthy();
  expect(screen.getByTestId('fianza-form-FIANZA_R')).toBeTruthy();
});

test('Depósito: solo organismos y máximo = la fianza; «Te debe [organismo] X» con el depósito vivo', async () => {
  const c = cola(new Servidor(), new Almacen(), new Reloj());
  await c.restaurar();
  const r = { entidad_id: 'r', row_version: 1, estado: 'ACTIVA', motivo: null, estado_fisico: 'ACTIVA' as const, motivo_cierre: null,
    fecha_cierre: null, importe: '600.00', saldo: '600.00', fecha: '2026-09-01', moneda: 'EUR',
    contraparte: { tercero_id: 't1', nombre: 'Luis Acreedor' }, cuenta: { cuenta_id: 'cta', nombre: 'Cuenta solo mía' } };
  montar(fichaAusente({ par: 'FIANZA_SIN_DEPOSITO', fianza: r, acciones: { registrar: { permitida: false, motivo: 'FIANZA_YA_EXISTE' },
    depositar: { permitida: true, motivo: null }, recuperar: { permitida: false, motivo: 'DEPOSITO_INEXISTENTE' } } }), c);
  await esperar();
  expect(screen.queryByTestId('fianza-registrar')).toBeNull();
  expect(screen.getByTestId('fianza-pendiente-devolver').props.children).toContain('600,00');
  fireEvent.press(screen.getByTestId('fianza-mas-opciones'));
  fireEvent.press(screen.getByTestId('fianza-depositar'));
  await esperar();
  expect(screen.getByTestId('fianza-tercero-o1')).toBeTruthy();
  expect(screen.queryByTestId('fianza-tercero-t1')).toBeNull();
  fireEvent.changeText(screen.getByTestId('fianza-importe'), '700');
  fireEvent.press(screen.getByTestId('fianza-tercero-o1'));
  fireEvent.press(screen.getByTestId('fianza-cuenta-cta'));
  fireEvent.press(screen.getByTestId('fianza-guardar'));
  expect(screen.getByTestId('fianza-falta').props.children).toContain('600,00');
});

test('A6 / M-14: BLOQUEADA con su motivo y «Reintentar», sin «Descartar»; resultado desconocido solo con «Reintentar»', async () => {
  const srv = new Servidor(), alm = new Almacen(), reloj = new Reloj();
  const c = cola(srv, alm, reloj);
  srv.guion = [rechazo('FIANZA_INCONSISTENTE', 'Los datos de esta fianza no cuadran. No se ha registrado nada.')];
  await lanzadaYVencida(c, reloj);
  montar(fichaAusente({ par: 'INCONSISTENTE', motivo: 'SIN_K' }), c);
  await esperar();
  const t = screen.getByTestId('fianza-intencion-FIANZA_V-texto').props.children as string;
  expect(t).toContain('Esta operación sigue pendiente: reinténtala cuando se resuelva. Mientras tanto no se puede registrar otra.');
  expect(screen.getByTestId('fianza-intencion-FIANZA_V-reintentar')).toBeTruthy();
  expect(screen.queryByTestId('fianza-intencion-FIANZA_V-descartar')).toBeNull();
  expect(screen.getByTestId('fianza-inconsistente')).toBeTruthy();
});

test('Almacén ilegible: la ficha lo dice y no ofrece ninguna operación nueva', async () => {
  const alm = new Almacen();
  alm.datos.set(CLAVE, 'x{');
  const c = cola(new Servidor(), alm, new Reloj());
  await c.restaurar();
  montar(fichaAusente(), c);
  await esperar();
  expect(screen.getByText(TEXTO_ILEGIBLE)).toBeTruthy();
  expect(screen.getByTestId('fianza-registrar').props.accessibilityState?.disabled ?? true).toBe(true);
});
