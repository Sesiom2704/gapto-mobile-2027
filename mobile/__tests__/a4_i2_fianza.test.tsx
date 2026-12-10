// ============================================================
// GAPTO MOBILE 2027
// Fichero: a4_i2_fianza.test.tsx
// Ruta: mobile/__tests__/a4_i2_fianza.test.tsx
// Descripción: I2 de la op 8 (ENMIENDA_CONTRATO_OP8_ITERACION2 v0.4 §3, §4.1-§4.4; I2-D2/D3/D6/D7/D8/D9/D10/D11/D12).
//   Partición de fianzas de COLA-AR con plazo 0 (ruta inmediata) por cada fila T0a-T9 con barreras de persistencia y de
//   respuesta, y las DOS modalidades de fallo del almacén por separado (escritura que no se materializa; escritura
//   materializada cuya confirmación falla). Ficha: sin «Deshacer», «✕» de la pregunta, sin aviso de confirmación,
//   «Actualizando…» / «No se pudo actualizar la ficha» con «Reintentar» que repite SOLO el GET, panel de descarte de gasto e
//   ingreso en todas las salidas, atajos del acreedor y chips de cuenta.
// Versión: 0.1.0 (F06 0912L tanda A · A4 · I2, rama ta-a4-fianzas)
// ============================================================

import './tiempos_rn';
import { act, fireEvent, render, screen } from '@testing-library/react-native';
import React from 'react';
import { SafeAreaProvider } from 'react-native-safe-area-context';

import type { ClienteApi, Respuesta, Tercero } from '../src/api/cliente';
import type { PersonaContrato } from '../src/api/contratos';
import type { ClienteFianza, FichaFianza } from '../src/api/fianza';
import { accionesIntencion, atajosAcreedor, claveFila, textoIntencion, textosCola, type RutaFianza } from '../src/domain/fianza';
import { FianzaScreen } from '../src/screens/FianzaScreen';
import {
  CLAVE_ALMACEN_FIANZA, ColaAccionRapida, CONFIG_FIANZA, PLAZO_DESHACER_MS,
  type AlmacenCola, type ConfigCola, type EjecutorCola, type IntencionCola, type Temporizadores,
} from '../src/state/colaAccionRapida';
import { ProveedorTema } from '../src/theme/tema';

// ---------------------------------------------------------------- arnés
const asentar = async () => {
  for (let i = 0; i < 40; i++) await Promise.resolve();
};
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

/** Registro común de sucesos (almacén y servidor) para comprobar el orden de los seis pasos. */
type Suceso = string;

/**
 * Almacén con barreras y DOS modalidades de fallo, por estado escrito:
 *  - NO_MATERIALIZA: la promesa falla y no queda nada (T0a; T6 «ninguno»);
 *  - SIN_ACK: el contenido SE GUARDA y la promesa falla igualmente (T0b; T6 con PENDIENTE o ENVIADA);
 *  - CORROMPE: queda un contenido ilegible y la promesa falla (T6 → T7).
 */
class Almacen implements AlmacenCola {
  datos = new Map<string, string>();
  escritos: string[] = [];
  fallo: { estado: string; modo: 'NO_MATERIALIZA' | 'SIN_ACK' | 'CORROMPE' } | null = null;
  barrera: { estado: string; soltar?: () => void } | null = null;
  constructor(private log: Suceso[]) {}
  leer = async (k: string) => this.datos.get(k) ?? null;
  escribir = async (k: string, t: string) => {
    const estado = (JSON.parse(t) as IntencionCola[]).map((i) => i.estado).join(',') || '[]';
    if (this.barrera && estado.includes(this.barrera.estado)) {
      const b = this.barrera;
      await new Promise<void>((r) => { b.soltar = r; });
    }
    const f = this.fallo;
    if (f && estado.includes(f.estado)) {
      this.fallo = null;
      if (f.modo === 'SIN_ACK') this.datos.set(k, t);
      if (f.modo === 'CORROMPE') this.datos.set(k, '{roto');
      this.log.push(`fallo:${estado}`);
      throw new Error('almacén');
    }
    this.datos.set(k, t);
    this.escritos.push(t);
    this.log.push(`escrito:${estado}`);
  };
}

class Servidor {
  owner = 'A';
  aplicadas = new Map<string, unknown>();
  llamadas: IntencionCola[] = [];
  guion: ('PIERDE' | 'NO_LLEGA' | Respuesta<unknown>)[] = [];
  constructor(private log: Suceso[]) {}
  ejecutor(): EjecutorCola {
    return {
      enviar: async (i) => {
        this.log.push('POST');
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
      identidad: async () => {
        this.log.push('identidad');
        return this.owner;
      },
      estadoPrevision: async () => null,
    };
  }
}
const CLAVE = `${CLAVE_ALMACEN_FIANZA}:A`;
const CONTRATO = 'c1';
let n = 0;
const nueva = (ruta: RutaFianza = 'FIANZA_V', importe = '100.00') => {
  n += 1;
  const id = `00000000-0000-4000-8000-${String(n).padStart(12, '0')}`;
  return { clave: claveFila(ruta, CONTRATO), ruta, recursoId: CONTRATO,
    payload: { intencion_id: id, importe, fecha: '2026-11-10', cuenta_id: 'cta', deposito_row_version: 2 },
    textos: textosCola(ruta, importe) };
};
function entorno(config: ConfigCola | null = CONFIG_FIANZA) {
  const log: Suceso[] = [];
  const srv = new Servidor(log), alm = new Almacen(log), reloj = new Reloj();
  const c = new ColaAccionRapida(srv.ejecutor(), alm, reloj, config ?? undefined);
  const otra = () => new ColaAccionRapida(srv.ejecutor(), alm, reloj, config ?? undefined); // reinicio de la app
  return { log, srv, alm, reloj, c, otra };
}
const guardado = (alm: Almacen): IntencionCola[] => JSON.parse(alm.datos.get(CLAVE) ?? '[]');
const fila = (c: ColaAccionRapida, ruta: RutaFianza = 'FIANZA_V') => c.get(claveFila(ruta, CONTRATO));

// ================================================================== plazo explícito (§4.1)
test('I2 §4.1: CONFIG_FIANZA lleva plazo 0 EXPLÍCITO; un 0 no cae al valor por defecto y la cola histórica conserva sus 5 s', async () => {
  expect(CONFIG_FIANZA.plazoMs).toBe(0);
  const cero = entorno({ prefijo: 'x.cero', bloqueante: false, plazoMs: 0 });
  await cero.c.restaurar();
  cero.c.lanzar({ ...nueva(), clave: 'k0' });
  expect(cero.c.get('k0')?.estado).not.toBe('EN_PLAZO');
  const historica = entorno(null);
  await historica.c.restaurar();
  historica.c.lanzar({ ...nueva(), clave: 'k1' });
  expect(historica.c.get('k1')?.estado).toBe('EN_PLAZO');
  expect(historica.c.get('k1')!.vence - historica.c.get('k1')!.instante).toBe(PLAZO_DESHACER_MS);
});

// ================================================================== orden de los seis pasos
test('I2 §4.1: reserva síncrona sin escritura → identidad → PENDIENTE durable → ENVIADA durable → POST; nunca EN_PLAZO', async () => {
  const { log, alm, c } = entorno();
  await c.restaurar();
  log.length = 0;
  const escritosAntes = alm.escritos.length;
  expect(c.lanzar(nueva())).toBe(true);
  expect(fila(c)?.estado).toBe('PENDIENTE_DE_ENVIO');          // paso 1: reservada en memoria, síncrona
  expect(alm.escritos.length).toBe(escritosAntes);               // … sin nada durable todavía
  await asentar();
  expect(log).toEqual(['identidad', 'escrito:PENDIENTE_DE_ENVIO', 'escrito:ENVIADA', 'POST', 'escrito:[]']);
  expect(alm.escritos.some((t) => t.includes('"EN_PLAZO"'))).toBe(false);
});

test('Barreras: con PENDIENTE o ENVIADA aún sin escribir, el POST no sale', async () => {
  for (const estado of ['PENDIENTE_DE_ENVIO', 'ENVIADA']) {
    const { srv, alm, c } = entorno();
    await c.restaurar();
    alm.barrera = { estado };
    c.lanzar(nueva());
    await asentar();
    expect(srv.llamadas).toHaveLength(0);
    alm.barrera.soltar!();
    alm.barrera = null;
    await asentar();
    expect(srv.llamadas).toHaveLength(1);
  }
});

// ================================================================== T0a / T0b
test('T0a: la escritura de PENDIENTE no se materializa → la intención no existe, ni en memoria ni al reiniciar; 0 POST', async () => {
  const { srv, alm, c, otra, reloj } = entorno();
  await c.restaurar();
  alm.fallo = { estado: 'PENDIENTE_DE_ENVIO', modo: 'NO_MATERIALIZA' };
  c.lanzar(nueva());
  await reloj.avanzar(60_000);
  expect(fila(c)).toBeUndefined();
  expect(guardado(alm)).toEqual([]);
  const c2 = otra();
  await c2.restaurar();
  await reloj.avanzar(60_000);
  expect(c2.intenciones()).toHaveLength(0);
  expect(srv.llamadas).toHaveLength(0);
});

test('T0b: PENDIENTE materializada sin ACK → pregunta (T1) en esta ejecución y al reiniciar; nunca sale sola', async () => {
  const { srv, alm, c, otra, reloj } = entorno();
  await c.restaurar();
  alm.fallo = { estado: 'PENDIENTE_DE_ENVIO', modo: 'SIN_ACK' };
  const i = nueva();
  c.lanzar(i);
  await reloj.avanzar(60_000);
  expect(fila(c)).toMatchObject({ estado: 'PENDIENTE_DE_ENVIO', pregunta: true, intencionId: i.payload.intencion_id });
  expect(guardado(alm).map((x) => x.estado)).toEqual(['PENDIENTE_DE_ENVIO']);
  const c2 = otra();
  await c2.restaurar();
  await reloj.avanzar(60_000);
  expect(fila(c2)).toMatchObject({ estado: 'PENDIENTE_DE_ENVIO', pregunta: true });
  expect(srv.llamadas).toHaveLength(0);
});

// ================================================================== T1
test('T1: «Enviar» de la pregunta envía YA (sin cuenta atrás) con el mismo UUID y payload', async () => {
  const { srv, alm, c } = entorno();
  const i = nueva();
  alm.datos.set(CLAVE, JSON.stringify([{ ...i, intencionId: i.payload.intencion_id, instante: 0, vence: 0, estado: 'PENDIENTE_DE_ENVIO',
    envios: 0, intentos: 0, pregunta: false, mensaje: null }]));
  await c.restaurar();
  expect(fila(c)).toMatchObject({ estado: 'PENDIENTE_DE_ENVIO', pregunta: true });
  expect(accionesIntencion(fila(c)!)).toMatchObject({ enviar: true, descartar: true, posponer: true });
  c.enviarTrasAusencia(i.clave);
  await asentar();
  expect(srv.llamadas).toHaveLength(1);
  expect(srv.llamadas[0].intencionId).toBe(i.payload.intencion_id);
  expect(srv.llamadas[0].payload).toEqual(i.payload);
});

test('EN_PLAZO heredada de una versión anterior → pregunta (T1), sin envío automático; «Descartar» no llama al servidor', async () => {
  const { srv, alm, c, reloj } = entorno();
  const i = nueva();
  alm.datos.set(CLAVE, JSON.stringify([{ ...i, intencionId: i.payload.intencion_id, instante: 0, vence: 5000, estado: 'EN_PLAZO',
    envios: 0, intentos: 0, pregunta: false, mensaje: null }]));
  await c.restaurar();
  await reloj.avanzar(60_000);
  expect(fila(c)).toMatchObject({ estado: 'PENDIENTE_DE_ENVIO', pregunta: true });
  c.descartar(i.clave);
  await asentar();
  expect(fila(c)).toBeUndefined();
  expect(srv.llamadas).toHaveLength(0);
});

// ================================================================== T2 / T6
test('T6 → T2: ENVIADA materializada sin ACK: sin POST en esta ejecución, resultado desconocido NO descartable; al reiniciar se reconcilia con el mismo UUID', async () => {
  const { srv, alm, c, otra, reloj } = entorno();
  await c.restaurar();
  alm.fallo = { estado: 'ENVIADA', modo: 'SIN_ACK' };
  const i = nueva();
  c.lanzar(i);
  await asentar();
  expect(srv.llamadas).toHaveLength(0);
  expect(fila(c)).toMatchObject({ estado: 'RESULTADO_DESCONOCIDO', dudoso: true });
  expect(accionesIntencion(fila(c)!).descartar).toBe(false);
  c.descartar(i.clave);
  expect(fila(c)).toBeDefined();
  const c2 = otra();
  await c2.restaurar();
  await reloj.avanzar(60_000);
  expect(srv.llamadas.map((x) => x.intencionId)).toEqual([i.payload.intencion_id]);
  expect(srv.aplicadas.size).toBe(1);
});

test('T6: ENVIADA que no se materializa → se relee PENDIENTE → pregunta (T1); 0 POST', async () => {
  const { srv, alm, c, reloj } = entorno();
  await c.restaurar();
  alm.fallo = { estado: 'ENVIADA', modo: 'NO_MATERIALIZA' };
  c.lanzar(nueva());
  await reloj.avanzar(60_000);
  expect(fila(c)).toMatchObject({ estado: 'PENDIENTE_DE_ENVIO', pregunta: true });
  expect(srv.llamadas).toHaveLength(0);
});

test('T6 → T7: el fallo deja el almacén ilegible → partición bloqueada, evidencia intacta, 0 POST nuevos y ninguna escritura más', async () => {
  const { srv, alm, c, reloj } = entorno();
  await c.restaurar();
  srv.guion = ['NO_LLEGA', 'NO_LLEGA', 'NO_LLEGA', 'NO_LLEGA', 'NO_LLEGA'];
  c.lanzar(nueva('FIANZA_D'));                     // otra intención viva que reconcilia (y querría escribir)
  await asentar();
  expect(fila(c, 'FIANZA_D')?.estado).toBe('RESULTADO_DESCONOCIDO');
  const posts0 = srv.llamadas.length;
  alm.fallo = { estado: 'PENDIENTE_DE_ENVIO', modo: 'CORROMPE' };
  c.lanzar(nueva());
  await asentar();
  expect(c.ilegible()).toBe(true);
  expect(alm.datos.get(CLAVE)).toBe('{roto');
  expect(c.lanzar(nueva('FIANZA_R'))).toBe(false);
  await reloj.avanzar(60_000);
  expect(alm.datos.get(CLAVE)).toBe('{roto');      // nada sobrescribe la evidencia
  expect(srv.llamadas.slice(posts0).every((x) => x.ruta === 'FIANZA_D')).toBe(true);
});

test('AJ-TA-16 (3): si la RELECTURA tras el fallo tampoco se puede hacer, no se trata como vacío (T0a) sino como ilegible', async () => {
  const { srv, alm, c, reloj } = entorno();
  await c.restaurar();
  alm.fallo = { estado: 'PENDIENTE_DE_ENVIO', modo: 'SIN_ACK' };
  const leer = alm.leer;
  alm.leer = async (k) => {
    if (alm.datos.get(k)?.includes('PENDIENTE_DE_ENVIO')) throw new Error('lectura');
    return leer(k);
  };
  c.lanzar(nueva());
  await reloj.avanzar(60_000);
  expect(c.ilegible()).toBe(true);
  expect(guardado(alm).map((x) => x.estado)).toEqual(['PENDIENTE_DE_ENVIO']);  // evidencia intacta
  expect(srv.llamadas).toHaveLength(0);
});

// ================================================================== T3 / T4 / T5
test('T3: POST no aplicado y respuesta perdida → reconciliación con la MISMA intención; una sola aplicación', async () => {
  const { srv, c, reloj } = entorno();
  await c.restaurar();
  srv.guion = ['NO_LLEGA'];
  const i = nueva();
  c.lanzar(i);
  await asentar();
  await reloj.avanzar(60_000);
  expect(new Set(srv.llamadas.map((x) => x.intencionId))).toEqual(new Set([i.payload.intencion_id]));
  expect(srv.aplicadas.size).toBe(1);
  expect(fila(c)?.estado).toBe('CONFIRMADA');
});

test('T4: COMMIT sin respuesta → el replay es idempotente y confirma sin duplicar', async () => {
  const { srv, c, reloj } = entorno();
  await c.restaurar();
  srv.guion = ['PIERDE'];
  c.lanzar(nueva());
  await asentar();
  await reloj.avanzar(60_000);
  expect(srv.llamadas.length).toBeGreaterThanOrEqual(2);
  expect(srv.aplicadas.size).toBe(1);
  expect(fila(c)?.estado).toBe('CONFIRMADA');
});

test('T5: confirmada pero la limpieza durable falla → al reiniciar solo el replay (idempotente), nunca otra intención', async () => {
  const { srv, alm, c, otra, reloj } = entorno();
  await c.restaurar();
  alm.fallo = { estado: '[]', modo: 'NO_MATERIALIZA' };
  const i = nueva();
  c.lanzar(i);
  await asentar();
  expect(fila(c)?.estado).toBe('CONFIRMADA');
  expect(guardado(alm).map((x) => x.estado)).toEqual(['ENVIADA']);
  const c2 = otra();
  await c2.restaurar();
  await reloj.avanzar(60_000);
  expect(srv.llamadas.every((x) => x.intencionId === i.payload.intencion_id)).toBe(true);
  expect(srv.aplicadas.size).toBe(1);
});

// ================================================================== T9
test('T9: doble toque en Guardar → una intención (clave estable), un UUID y una aplicación; ni otra tras confirmar hasta cerrar', async () => {
  const { srv, c } = entorno();
  await c.restaurar();
  const a = nueva(), b = nueva();
  expect(c.lanzar(a)).toBe(true);
  expect(c.lanzar(b)).toBe(false);
  await asentar();
  expect(fila(c)?.estado).toBe('CONFIRMADA');
  expect(c.lanzar(nueva())).toBe(false);                         // reservada hasta que la ficha la refleje
  c.cerrar(a.clave);
  expect(c.lanzar(nueva())).toBe(true);
  await asentar();
  expect(srv.llamadas[0].intencionId).toBe(a.payload.intencion_id);
  expect(srv.llamadas.some((x) => x.intencionId === b.payload.intencion_id)).toBe(false);
});

test('AJ-TA-16 (4): la clave estable se acota por owner: la misma ruta y contrato de otro owner no está reservada', async () => {
  const { srv, alm, c } = entorno();
  await c.restaurar();
  srv.guion = ['NO_LLEGA', 'NO_LLEGA'];
  const a = nueva();
  c.lanzar(a);
  await asentar();
  expect(fila(c)?.estado).toBe('RESULTADO_DESCONOCIDO');
  srv.owner = 'B';
  c.alSegundoPlano();
  c.alPrimerPlano();
  await asentar();
  expect(fila(c)).toBeUndefined();
  expect(c.lanzar(nueva())).toBe(true);             // en B la clave <ruta>:<contrato_id> está libre
  await asentar();
  expect(JSON.parse(alm.datos.get(CLAVE)!)[0].intencionId).toBe(a.payload.intencion_id);  // la de A, intacta
  expect(alm.datos.has(`${CLAVE_ALMACEN_FIANZA}:B`)).toBe(true);
});

// ================================================================== textos (I2-D9)
test('I2-D9: CONFIRMADA sin aviso; ENVIADA y en curso «Enviando…», nunca como éxito; sin «Deshacer»', () => {
  const base = { ...nueva(), intencionId: 'x', instante: 0, vence: 0, envios: 1, intentos: 1, pregunta: false, mensaje: null, estado: 'ENVIADA' } as IntencionCola;
  expect(textoIntencion({ ...base, estado: 'CONFIRMADA' })).toBeNull();
  expect(textoIntencion({ ...base, estado: 'ENVIADA' })).toMatch(/^Enviando…/);
  expect(textoIntencion({ ...base, estado: 'PENDIENTE_DE_ENVIO' })).toMatch(/^Enviando…/);
  expect('deshacer' in accionesIntencion({ ...base, estado: 'EN_PLAZO' })).toBe(false);
});

// ================================================================== atajos del acreedor (§3, I2-D2/D8)
const T = (id: string, nombre: string, x: Partial<Tercero> = {}): Tercero => ({ id, nombre, naturaleza: 'PERSONA', enabled: true, row_version: 1, ...x });
const P = (tid: string, rol: PersonaContrato['rol'], desde = '2026-01-01', hasta: string | null = null): PersonaContrato => ({
  persona_id: `p-${tid}-${rol}`, actor: { yo: false, tercero_id: tid, nombre: null }, rol, principal: false, vigente_desde: desde, vigente_hasta: hasta,
});

test('Atajos: cero, uno y varios; avalista; dos roles deduplicados; no vigente en la fecha; deshabilitado; organismo; homónimos; fallo de carga', () => {
  const terceros = [T('a', 'Ana'), T('b', 'Bea'), T('c', 'Carla', { enabled: false }), T('o', 'IVIMA', { naturaleza: 'ORGANISMO' }),
    T('h1', 'Luis Pérez', { ultimo_uso: '2026-03-01' }), T('h2', 'Luis Perez')];
  expect(atajosAcreedor([], terceros, '2026-06-01')).toEqual([]);
  expect(atajosAcreedor([P('a', 'INQUILINO')], terceros, '2026-06-01').map((x) => x.terceroId)).toEqual(['a']);
  const varios = atajosAcreedor([P('a', 'INQUILINO'), P('a', 'AVALISTA'), P('b', 'AVALISTA'), P('c', 'INQUILINO'), P('o', 'INQUILINO'),
    P('b', 'GESTOR')], terceros, '2026-06-01');
  expect(varios).toEqual([{ terceroId: 'a', nombre: 'Ana', detalle: 'Avalista y Inquilino' }, { terceroId: 'b', nombre: 'Bea', detalle: 'Avalista' }]);
  expect(atajosAcreedor([P('a', 'INQUILINO', '2026-07-01')], terceros, '2026-06-01')).toEqual([]);           // aún no vigente
  expect(atajosAcreedor([P('a', 'INQUILINO', '2026-01-01', '2026-05-31')], terceros, '2026-06-01')).toEqual([]); // ya no
  expect(atajosAcreedor([P('a', 'INQUILINO', '2026-01-01', '2026-06-01')], terceros, '2026-06-01')).toHaveLength(1); // inclusiva
  const hom = atajosAcreedor([P('h1', 'INQUILINO'), P('h2', 'INQUILINO')], terceros, '2026-06-01');
  expect(hom.map((x) => x.terceroId)).toEqual(['h1', 'h2']);
  expect(hom[0].detalle).not.toBe(hom[1].detalle);
  expect(atajosAcreedor(null, terceros, '2026-06-01')).toEqual([]);
});

// ================================================================== ficha
const METRICAS = { frame: { x: 0, y: 0, width: 393, height: 852 }, insets: { top: 59, left: 0, right: 0, bottom: 34 } };
const ok = <X,>(datos: X): Respuesta<X> => ({ tipo: 'OK', datos });
const fichaAusente = (x: Partial<FichaFianza> = {}): FichaFianza => ({
  contrato_id: CONTRATO, contrato_row_version: 1, origen: 'NUEVO', par: 'AUSENCIA_LEGITIMA', motivo: null, fianza: null,
  deposito: null, alcance_titularidad: 'EXCLUSIVA',
  acciones: { registrar: { permitida: true, motivo: null }, depositar: { permitida: false, motivo: 'FIANZA_INEXISTENTE' },
              recuperar: { permitida: false, motivo: 'FIANZA_INEXISTENTE' } }, ...x,
});
const fichaConDeposito = (): FichaFianza => fichaAusente({
  par: 'FIANZA_CON_DEPOSITO',
  fianza: { entidad_id: 'r', row_version: 1, estado: 'ACTIVA', motivo: null, estado_fisico: 'ACTIVA', motivo_cierre: null, fecha_cierre: null,
    importe: '600.00', saldo: '600.00', fecha: '2026-09-01', moneda: 'EUR', contraparte: { tercero_id: 't1', nombre: 'Luis Acreedor' },
    cuenta: { cuenta_id: 'cta', nombre: 'Cuenta solo mía' } },
  deposito: { entidad_id: 'd', row_version: 2, estado: 'ACTIVA', motivo: null, estado_fisico: 'ACTIVA', motivo_cierre: null, fecha_cierre: null,
    importe: '600.00', saldo: '600.00', fecha: '2026-09-02', moneda: 'EUR', contraparte: { tercero_id: 'o1', nombre: 'IVIMA' },
    cuenta: { cuenta_id: 'cta', nombre: 'Cuenta solo mía' }, recuperaciones: [] },
  acciones: { registrar: { permitida: false, motivo: 'FIANZA_YA_EXISTE' }, depositar: { permitida: true, motivo: null },
    recuperar: { permitida: true, motivo: null } },
} as never);

const TERCEROS = [T('t1', 'Luis Acreedor'), T('t2', 'Marta Inquilina'), T('t3', 'Pablo Avalista'), T('x9', 'Externo Ajeno'),
  T('o1', 'IVIMA', { naturaleza: 'ORGANISMO' })];
const PERSONAS = [P('t2', 'INQUILINO', '2026-01-01'), P('t3', 'AVALISTA', '2026-11-15')];

function montar(c: ColaAccionRapida, o: { fichas?: Respuesta<FichaFianza>[]; personas?: PersonaContrato[] | null; onAtras?: () => void } = {}) {
  const fichas = o.fichas ?? [ok(fichaAusente())];
  let k = 0;
  const fianza = { ficha: jest.fn(async () => fichas[Math.min(k++, fichas.length - 1)]) } as unknown as ClienteFianza;
  const cliente = {
    cuentasElegibles: jest.fn(async () => ok({ operacion: 'INGRESO', cuentas: [{ cuenta_id: 'cta', nombre: 'Cuenta solo mía', moneda: 'EUR' }] })),
    listarTerceros: jest.fn(async () => ok({ terceros: TERCEROS })),
  } as unknown as ClienteApi;
  const onAtras = o.onAtras ?? jest.fn();
  const arbol = (
    <SafeAreaProvider initialMetrics={METRICAS}>
      <ProveedorTema forzar="light">
        <FianzaScreen cliente={cliente} fianza={fianza} cola={c} contratoId={CONTRATO} contratoNombre="26-HAB1"
          personas={o.personas === undefined ? PERSONAS : o.personas} nuevoId={() => `00000000-0000-4000-9000-${String(++n).padStart(12, '0')}`}
          ahora={() => new Date(2026, 10, 20, 10)} onAtras={onAtras} />
      </ProveedorTema>
    </SafeAreaProvider>
  );
  const r = render(arbol);
  return { fianza, cliente, onAtras, r, arbol };
}
const esperar = async () => {
  for (let i = 0; i < 8; i++) await act(async () => { await new Promise((r) => setTimeout(r, 0)); });
};
async function rellenarR() {
  fireEvent.press(screen.getByTestId('fianza-registrar'));
  await esperar();
  fireEvent.changeText(screen.getByTestId('fianza-importe'), '600');
  fireEvent.press(screen.getByTestId('fianza-atajo-t2'));
  fireEvent.press(screen.getByTestId('fianza-cuenta-cta'));
}

test('Ficha: Guardar envía al momento, sin «Deshacer» y sin aviso de confirmación; la ficha se relee', async () => {
  const { srv, c } = entorno();
  await c.restaurar();
  const { fianza } = montar(c, { fichas: [ok(fichaAusente()), ok(fichaConDeposito())] });
  await esperar();
  await rellenarR();
  fireEvent.press(screen.getByTestId('fianza-guardar'));
  expect(screen.queryByTestId('fianza-intencion-FIANZA_R-deshacer')).toBeNull();
  await esperar();
  expect(srv.llamadas).toHaveLength(1);
  expect(screen.queryByTestId('fianza-intencion-FIANZA_R')).toBeNull();   // I2-D9: ningún aviso
  expect(fianza.ficha).toHaveBeenCalledTimes(2);
  expect(screen.getByTestId('fianza-a2')).toBeTruthy();
  expect(fila(c, 'FIANZA_R')).toBeUndefined();                              // T9 liberada al reflejarse
  expect(screen.queryByTestId('fianza-registrar')).toBeNull();              // AJ-TA-16 (7): liberarla no permite duplicar
});

test('GET de refresco fallido: «No se pudo actualizar la ficha» + «Reintentar» que repite SOLO el GET; la clave sigue reservada', async () => {
  const { srv, c } = entorno();
  await c.restaurar();
  const { fianza } = montar(c, { fichas: [ok(fichaAusente()), { tipo: 'ERROR_RED', mensaje: '' } as never, ok(fichaConDeposito())] });
  await esperar();
  await rellenarR();
  fireEvent.press(screen.getByTestId('fianza-guardar'));
  await esperar();
  expect(screen.getByText('No se pudo actualizar la ficha')).toBeTruthy();
  expect(screen.getByTestId('fianza-registrar').props.accessibilityState?.disabled ?? true).toBe(true);
  expect(c.lanzar(nueva('FIANZA_R'))).toBe(false);
  fireEvent.press(screen.getByTestId('fianza-refresco-reintentar'));
  await esperar();
  expect(fianza.ficha).toHaveBeenCalledTimes(3);
  expect(srv.llamadas).toHaveLength(1);                                     // nunca se reemite la operación
  expect(screen.queryByTestId('fianza-refresco')).toBeNull();
  expect(fila(c, 'FIANZA_R')).toBeUndefined();
});

test('«✕» de la pregunta: la cierra sin enviar ni descartar; la reserva sigue y la pregunta vuelve al reabrir la ficha', async () => {
  const { srv, alm, c } = entorno();
  const i = nueva('FIANZA_R');
  alm.datos.set(CLAVE, JSON.stringify([{ ...i, intencionId: i.payload.intencion_id, instante: 0, vence: 0, estado: 'PENDIENTE_DE_ENVIO',
    envios: 0, intentos: 0, pregunta: false, mensaje: null }]));
  await c.restaurar();
  const m = montar(c);
  await esperar();
  expect(screen.getByTestId('fianza-intencion-FIANZA_R-enviar')).toBeTruthy();
  expect(screen.getByTestId('fianza-intencion-FIANZA_R-descartar')).toBeTruthy();
  fireEvent.press(screen.getByTestId('fianza-intencion-FIANZA_R-posponer'));
  await esperar();
  expect(screen.queryByTestId('fianza-intencion-FIANZA_R')).toBeNull();
  expect(fila(c, 'FIANZA_R')).toMatchObject({ estado: 'PENDIENTE_DE_ENVIO', pregunta: true, intencionId: i.payload.intencion_id });
  expect(screen.getByTestId('fianza-registrar').props.accessibilityState?.disabled ?? true).toBe(true);
  expect(srv.llamadas).toHaveLength(0);
  m.r.unmount();
  montar(c);
  await esperar();
  expect(screen.getByTestId('fianza-intencion-FIANZA_R-enviar')).toBeTruthy();
  expect(srv.llamadas).toHaveLength(0);
});

test.each([
  ['FIANZA_R', 'esta fianza'],
  ['FIANZA_D', 'este depósito'],
  ['FIANZA_V', 'esta recuperación'],
] as const)('I2-D10 %s: «Cancelar» y «Atrás» con datos → panel de gasto e ingreso «¿Descartar %s?»; sin datos sale sin preguntar', async (ruta, objeto) => {
  const { c } = entorno();
  await c.restaurar();
  const { onAtras } = montar(c, { fichas: [ok(ruta === 'FIANZA_R' ? fichaAusente() : fichaConDeposito())] });
  await esperar();
  const abrir = async () => {
    if (ruta === 'FIANZA_R') fireEvent.press(screen.getByTestId('fianza-registrar'));
    if (ruta === 'FIANZA_V') fireEvent.press(screen.getByTestId('fianza-recuperar'));
    if (ruta === 'FIANZA_D') {
      const mas = screen.queryByTestId('fianza-mas-opciones');
      if (mas) fireEvent.press(mas);
      fireEvent.press(screen.getByTestId('fianza-depositar'));
    }
    await esperar();
  };
  await abrir();
  fireEvent.press(screen.getByTestId('fianza-cancelar'));                   // limpio: sale sin preguntar
  expect(screen.queryByTestId('descartar-cambios')).toBeNull();
  expect(screen.queryByTestId(`fianza-form-${ruta}`)).toBeNull();
  await abrir();
  fireEvent.changeText(screen.getByTestId('fianza-importe'), '10');
  fireEvent.press(screen.getByTestId('fianza-cancelar'));
  expect(screen.getByText(`¿Descartar ${objeto}? Los datos introducidos se perderán.`)).toBeTruthy();
  fireEvent.press(screen.getByTestId('descartar-cambios-seguir'));
  expect(screen.getByTestId(`fianza-form-${ruta}`)).toBeTruthy();
  fireEvent.press(screen.getByTestId('fianza-atras'));
  expect(onAtras).not.toHaveBeenCalled();
  fireEvent.press(screen.getByTestId('descartar-cambios-descartar'));
  expect(onAtras).toHaveBeenCalledTimes(1);
  expect(c.intenciones()).toHaveLength(0);                                  // «Salir» no crea ninguna intención
});

test('Atajos en la ficha: sin marcar; recalculados al cambiar la fecha sin borrar la elección; «Buscar otra persona»; sin personas, sin atajos', async () => {
  const { c } = entorno();
  await c.restaurar();
  const m = montar(c);
  await esperar();
  fireEvent.press(screen.getByTestId('fianza-registrar'));
  await esperar();
  expect(screen.getByTestId('fianza-atajo-t2').props.accessibilityState.selected).toBe(false);
  expect(screen.getByTestId('fianza-atajo-t3')).toBeTruthy();               // avalista vigente el 20-11
  expect(screen.queryByTestId('fianza-tercero-x9')).toBeNull();
  fireEvent.press(screen.getByTestId('fianza-atajo-t2'));
  fireEvent.changeText(screen.getByTestId('fianza-fecha'), '2026-11-10');   // el avalista aún no está vigente
  await esperar();
  expect(screen.queryByTestId('fianza-atajo-t3')).toBeNull();
  expect(screen.getByTestId('fianza-atajo-t2').props.accessibilityState.selected).toBe(true);
  fireEvent.press(screen.getByTestId('fianza-buscar-otra'));
  fireEvent.press(screen.getByTestId('fianza-tercero-x9'));                 // externo: acreedor válido (MIN §2.6)
  expect(screen.getByTestId('fianza-tercero-x9').props.accessibilityState.selected).toBe(true);
  expect(screen.queryByTestId('fianza-tercero-o1')).toBeNull();
  expect(screen.getByTestId('fianza-cuentas-etiqueta').props.children).toBe('Cobrado en');
  m.r.unmount();
  montar(c, { personas: null });
  await esperar();
  fireEvent.press(screen.getByTestId('fianza-registrar'));
  await esperar();
  expect(screen.queryByTestId('fianza-atajo-t2')).toBeNull();
  fireEvent.changeText(screen.getByTestId('fianza-importe'), '600');
  fireEvent.press(screen.getByTestId('fianza-cuenta-cta'));
  fireEvent.press(screen.getByTestId('fianza-guardar'));
  expect(screen.getByTestId('fianza-falta')).toBeTruthy();                  // hay que elegir
});

test('I2-D3: «Pagado con» en el depósito y «Cobrado en» en la recuperación', async () => {
  const { c } = entorno();
  await c.restaurar();
  montar(c, { fichas: [ok(fichaConDeposito())] });
  await esperar();
  fireEvent.press(screen.getByTestId('fianza-recuperar'));
  await esperar();
  expect(screen.getByTestId('fianza-cuentas-etiqueta').props.children).toBe('Cobrado en');
  fireEvent.press(screen.getByTestId('fianza-cancelar'));
  fireEvent.press(screen.getByTestId('fianza-mas-opciones'));
  fireEvent.press(screen.getByTestId('fianza-depositar'));
  await esperar();
  expect(screen.getByTestId('fianza-cuentas-etiqueta').props.children).toBe('Pagado con');
});
