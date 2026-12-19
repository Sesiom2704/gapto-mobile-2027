// ============================================================
// GAPTO MOBILE 2027
// Fichero: b4_guarda01_particion.test.ts
// Ruta: mobile/__tests__/b4_guarda01_particion.test.ts
// Descripción: F06 1219 B4-GUARDA-01 [F06-27] · oráculos G-P1..G-P6 de la guarda bilateral de partición (contrato B4 v0.4 §2, §2.1, §2.2, §2.4, §2.5; diseño DISENO_B4-GUARDA-01_Y_MUTANTES_M-B4-G v0.1). Todo fixture se construye con `JSON.stringify` y la conservación se comprueba por SUBCADENA en bytes (nunca por igualdad estructural), en CADA escritura del almacén. Ejecutor y almacén simulados; ningún tiempo real. Los mutantes M-B4-G1..G10 (scripts/mutantes/f06_b4_guarda01.py) eligen los tests por el prefijo del título (`G-P1`, `G-P2`...).
// Versión: 0.1.0 (F06 1219 B4-GUARDA-01 [F06-27])
// ============================================================

import type { Respuesta } from '../src/api/cliente';
import {
  ColaAccionRapida, CONFIG_FIANZA, PLAZO_DESHACER_MS, RUTAS_FIANZA, type AlmacenCola, type ConfigCola, type EjecutorCola,
  type IntencionCola, type LecturaLista, type NuevaIntencion, type RutaCola, type Temporizadores,
} from '../src/state/colaAccionRapida';
import { admite, clasificarAlmacen, TIPOS_POR_PARTICION } from '../src/state/colaParticion';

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
  pendientes = () => this.cola.length;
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

/** Almacén de texto: guarda CADA escritura (texto exacto) y puede fallar al leer. */
class Almacen implements AlmacenCola {
  datos = new Map<string, string>();
  escrituras: { clave: string; texto: string }[] = [];
  falloLectura = false;
  /** Si no está vacía, cada lectura consume la siguiente (simula un almacén que cambia entre dos lecturas). */
  lecturas: (string | null)[] = [];
  leer = async (k: string) => {
    if (this.falloLectura) throw new Error('lectura');
    if (this.lecturas.length > 0) return this.lecturas.shift() as string | null;
    return this.datos.get(k) ?? null;
  };
  escribir = async (k: string, t: string): Promise<void> => {
    this.escrituras.push({ clave: k, texto: t });
    this.datos.set(k, t);
  };
}

class Servidor {
  /** Rutas de cada POST realizado, en orden. */
  posts: string[] = [];
  id = 'http://x|A';
  lista: LecturaLista = { tipo: 'OK', filas: [] };
  ejecutor(): EjecutorCola {
    return {
      identidad: async () => this.id,
      estadoPrevision: async () => null,
      enviar: async (i: IntencionCola) => {
        this.posts.push(i.ruta);
        return { tipo: 'OK', datos: { idempotente: false, hecho_id: 'h' } } as Respuesta<unknown>;
      },
      releerLista: async () => this.lista,
    };
  }
}

const TEXTOS = { enCurso: 'En curso', confirmada: 'Hecho', comprobando: 'Comprobando', pendiente: 'Pendiente' };
const ID = (n: number) => `00000000-0000-4000-8000-${String(n).padStart(12, '0')}`;
/** Registro tal y como lo escribe la cola (campos de `IntencionCola`). */
function registro(ruta: string, clave: string, n: number, estado: string = 'EN_PLAZO', extra: Record<string, unknown> = {}) {
  return {
    clave, ruta, recursoId: null, payload: { intencion_id: ID(n) }, textos: TEXTOS, intencionId: ID(n),
    instante: 0, vence: 0, estado, envios: 0, intentos: 0, pregunta: false, mensaje: null, ...extra,
  };
}
const nueva = (ruta: string, clave: string, n: number): NuevaIntencion => ({
  clave, ruta: ruta as RutaCola, recursoId: null, payload: { intencion_id: ID(n) }, textos: TEXTOS,
});

type Quien = 'historica' | 'fianzas';
const CLAVE: Record<Quien, string> = { historica: 'gapto.cola_ar.v2:http://x|A', fianzas: 'gapto.cola_ar.fianza.v1:http://x|A' };
const CLAVE_B: Record<Quien, string> = { historica: 'gapto.cola_ar.v2:http://x|B', fianzas: 'gapto.cola_ar.fianza.v1:http://x|B' };
const PROPIA: Record<Quien, string> = { historica: 'GASTO', fianzas: 'FIANZA_R' };
const AJENA: Record<Quien, string> = { historica: 'FIANZA_R', fianzas: 'GASTO' };

function montar(quien: Quien, almacen = new Almacen(), config?: ConfigCola) {
  const s = new Servidor();
  const reloj = new Reloj();
  const cola = new ColaAccionRapida(s.ejecutor(), almacen, reloj, config ?? (quien === 'fianzas' ? CONFIG_FIANZA : null));
  return { s, almacen, reloj, cola };
}
const otraInstancia = (quien: Quien, o: ReturnType<typeof montar>) => {
  const reloj = new Reloj();
  const cola = new ColaAccionRapida(o.s.ejecutor(), o.almacen, reloj, quien === 'fianzas' ? CONFIG_FIANZA : null);
  return { cola, reloj };
};

/** Almacén mixto: un propio válido, un ajeno válido en su forma, un desconocido y (histórica) uno con la forma de I2. */
function mixto(quien: Quien) {
  const propio = registro(PROPIA[quien], quien === 'fianzas' ? 'FIANZA_R:c-1' : 'gasto-1', 1);
  const ajeno = registro(AJENA[quien], quien === 'fianzas' ? 'gasto-9' : 'FIANZA_R:c-9', 2, 'ENVIADA', { envios: 1, intentos: 1 });
  const desconocido = registro('RUTA_FUTURA', 'futura-1', 3, 'ENVIADA', { envios: 1, intentos: 1 });
  const i2 = { clave: 'FIANZA_D:c-7', ruta: 'FIANZA_D', estado: 'PENDIENTE_DE_ENVIO', pregunta: true, vence: 0, instante: 0 };
  const elementos = quien === 'historica' ? [ajeno, propio, desconocido, i2] : [ajeno, propio, desconocido];
  const conservados = elementos.filter((e) => e !== propio).map((e) => JSON.stringify(e));
  return { propio, texto: JSON.stringify(elementos), conservados };
}
const contieneTodo = (texto: string, subcadenas: string[]) => subcadenas.every((c) => texto.includes(c));

// ---------------------------------------------------------------- G-P1
{
  test('G-P1a · la histórica rechaza FIANZA_*, las de fianzas rechazan las rutas históricas y todas rechazan un tipo desconocido', async () => {
    for (const quien of ['historica', 'fianzas'] as Quien[]) {
      const o = montar(quien);
      await o.cola.restaurar();
      const antes = o.almacen.escrituras.length;
      const ajenas = quien === 'historica' ? ['FIANZA_R', 'FIANZA_D', 'FIANZA_V'] : ['GASTO', 'COBRO_POSICION', 'NO_HUBO', 'COBRO_RENTA'];
      for (const [k, ruta] of [...ajenas, 'RUTA_FUTURA', ''].entries()) {
        expect(o.cola.lanzar(nueva(ruta, `x-${k}`, 10 + k))).toBe(false);
      }
      await o.reloj.avanzar(PLAZO_DESHACER_MS * 3);
      expect(o.cola.intenciones()).toEqual([]);
      expect(o.almacen.escrituras.length).toBe(antes);
      expect(o.s.posts).toEqual([]);
      expect(o.reloj.pendientes()).toBe(0);
    }
  });

  test('G-P1b · PAGO_CUOTA (histórica) en la partición de fianzas: lanzar devuelve false sin lanzar la LR-KS', async () => {
    const o = montar('fianzas');
    await o.cola.restaurar();
    const antes = o.almacen.escrituras.length;
    const r = o.cola.lanzar({ ...nueva('PAGO_CUOTA', 'cuota-2', 20), recursoId: 'fin-1/2', origenLista: 'INICIO' });
    expect(r).toBe(false);
    await o.reloj.avanzar(PLAZO_DESHACER_MS * 3);
    expect(o.cola.intenciones()).toEqual([]);
    expect(o.almacen.escrituras.length).toBe(antes);
    expect(o.s.posts).toEqual([]);
  });

  test('G-P1c · la lista de tipos cambia con la LR-KS en vuelo: `encolar` repite la comprobación (defensa en profundidad)', async () => {
    const tipos: RutaCola[] = ['PAGO_CUOTA'];
    const o = montar('historica', new Almacen(), { prefijo: 'gapto.cola_ar.v2', bloqueante: false, tipos });
    await o.cola.restaurar();
    o.s.lista = { tipo: 'OK', filas: [{ id: 'cuota-2', cuota: { financiacion_id: 'fin-1', swipe_disponible: true, sin_dudas: true } }] };
    const antes = o.almacen.escrituras.length;
    expect(o.cola.lanzar({ ...nueva('PAGO_CUOTA', 'cuota-2', 21), recursoId: 'fin-1/2', origenLista: 'INICIO' })).toBe(true);
    tipos.length = 0; // la partición deja de admitir el tipo antes de que la LR-KS responda
    await asentar();
    await o.reloj.avanzar(PLAZO_DESHACER_MS * 3);
    expect(o.cola.intenciones()).toEqual([]);
    expect(o.almacen.escrituras.length).toBe(antes);
    expect(o.s.posts).toEqual([]);
  });

  test('G-P1d · las listas cerradas son disjuntas, completas y coinciden con RUTAS_FIANZA; `admite` es pertenencia exacta', () => {
    const h = TIPOS_POR_PARTICION.historica;
    const f = TIPOS_POR_PARTICION.fianzas;
    expect([...f]).toEqual([...RUTAS_FIANZA]);
    expect(h.filter((r) => f.includes(r))).toEqual([]);
    expect([...h].sort()).toEqual(['ABONO', 'COBRO_POSICION', 'COBRO_RENTA', 'GASTO', 'INGRESO', 'NO_HUBO', 'PAGO_CUOTA', 'PAGO_POSICION', 'TRANSFERENCIA']);
    expect(admite('FIANZA_R', h)).toBe(false);
    expect(admite('GASTO', f)).toBe(false);
    expect(admite('FIANZA_R_', f)).toBe(false);
    expect(admite(undefined, f)).toBe(false);
    expect(admite('GASTO', h)).toBe(true);
  });
}

// ---------------------------------------------------------------- G-P2 / G-P3 / G-P4
for (const quien of ['historica', 'fianzas'] as Quien[]) {
  test(`G-P2 · ${quien}: el propio sigue su ciclo y los demás ni se ven, ni tienen temporizador, ni hacen POST`, async () => {
    const o = montar(quien);
    const m = mixto(quien);
    o.almacen.datos.set(CLAVE[quien], m.texto);
    expect(await o.cola.restaurar()).toBe(true);
    expect(o.cola.ilegible()).toBe(false);
    expect(o.cola.intenciones().map((i) => i.clave)).toEqual([m.propio.clave]);
    for (const c of ['gasto-9', 'FIANZA_R:c-9', 'futura-1', 'FIANZA_D:c-7']) {
      if (c !== m.propio.clave) expect(o.cola.get(c)).toBeUndefined();
    }
    expect(o.reloj.pendientes()).toBe(0); // el propio queda como pregunta, y los demás no tienen estado alguno
    o.cola.enviarTrasAusencia(m.propio.clave); // «Enviar»: su POST legítimo
    await asentar();
    await o.reloj.avanzar(60000);
    expect(o.s.posts).toEqual([PROPIA[quien]]);
    expect(o.cola.get(m.propio.clave)?.estado).toBe('CONFIRMADA');
    expect(o.cola.intenciones().length).toBe(1);
    expect(o.reloj.pendientes()).toBe(0);
  });

  test(`G-P3 · ${quien}: TODA escritura posterior a restaurar contiene literalmente cada conservado (sin operación intermedia)`, async () => {
    const o = montar(quien);
    const m = mixto(quien);
    o.almacen.datos.set(CLAVE[quien], m.texto);
    await o.cola.restaurar();
    await asentar();
    expect(o.almacen.escrituras.length).toBeGreaterThan(0);
    for (const e of o.almacen.escrituras) expect(contieneTodo(e.texto, m.conservados)).toBe(true);
    expect(contieneTodo(o.almacen.datos.get(CLAVE[quien]) ?? '', m.conservados)).toBe(true);
  });

  test(`G-P4 · ${quien}: tras alta, envío, descarte, reinicio y limpieza el texto sigue conteniendo cada conservado`, async () => {
    const o = montar(quien);
    const m = mixto(quien);
    o.almacen.datos.set(CLAVE[quien], m.texto);
    await o.cola.restaurar();
    const verifica = () => {
      expect(contieneTodo(o.almacen.datos.get(CLAVE[quien]) ?? '', m.conservados)).toBe(true);
      for (const e of o.almacen.escrituras) expect(contieneTodo(e.texto, m.conservados)).toBe(true);
    };
    // alta + envío + confirmación + cierre (limpieza) de una intención propia nueva
    expect(o.cola.lanzar(nueva(PROPIA[quien], quien === 'fianzas' ? 'FIANZA_R:c-2' : 'gasto-2', 4))).toBe(true);
    await asentar();
    verifica();
    await o.reloj.avanzar(PLAZO_DESHACER_MS);
    await o.reloj.avanzar(1000);
    verifica();
    o.cola.cerrar(quien === 'fianzas' ? 'FIANZA_R:c-2' : 'gasto-2');
    await asentar();
    verifica();
    // descarte de la restaurada (pregunta «Descartar»; en fianzas con 0 envíos es descartable)
    o.cola.descartar(m.propio.clave);
    await asentar();
    verifica();
    // reinicio: instancia nueva sobre el mismo almacén; después otra escritura
    const r = otraInstancia(quien, o);
    await r.cola.restaurar();
    expect(r.cola.ilegible()).toBe(false);
    expect(r.cola.lanzar(nueva(PROPIA[quien], quien === 'fianzas' ? 'FIANZA_R:c-3' : 'gasto-3', 5))).toBe(true);
    await asentar();
    verifica();
    r.cola.deshacer(quien === 'fianzas' ? 'FIANZA_R:c-3' : 'gasto-3');
    await asentar();
    verifica();
    expect(o.s.posts.filter((x) => x === AJENA[quien])).toEqual([]);
  });

  test(`G-P4b · ${quien}: cambio de sesión; cada identidad conserva los suyos en su clave y no expone los de otra`, async () => {
    const o = montar(quien);
    const m = mixto(quien);
    o.almacen.datos.set(CLAVE[quien], m.texto);
    await o.cola.restaurar();
    expect(o.cola.lanzar(nueva(PROPIA[quien], quien === 'fianzas' ? 'FIANZA_R:c-2' : 'gasto-2', 4))).toBe(true);
    await asentar();
    o.s.id = 'http://x|B'; // el servidor sirve otro owner al llegar el plazo
    await o.reloj.avanzar(PLAZO_DESHACER_MS + 1000);
    await asentar();
    expect(o.cola.identidadActual()).toBe('http://x|B');
    expect(contieneTodo(o.almacen.datos.get(CLAVE[quien]) ?? '', m.conservados)).toBe(true); // A conserva los suyos
    // la sesión de B no ve nada de A y escribe sin sus conservados
    expect(o.cola.intenciones().map((i) => i.clave)).not.toContain(m.propio.clave);
    expect(o.cola.lanzar(nueva(PROPIA[quien], quien === 'fianzas' ? 'FIANZA_R:c-5' : 'gasto-5', 6))).toBe(true);
    await asentar();
    const deB = o.almacen.escrituras.filter((e) => e.clave === CLAVE_B[quien]);
    expect(deB.length).toBeGreaterThan(0);
    for (const e of deB) for (const c of m.conservados) expect(e.texto.includes(c)).toBe(false);
  });
}

// ---------------------------------------------------------------- G-P5
for (const quien of ['historica', 'fianzas'] as Quien[]) {
  const casos: [string, string | 'LECTURA'][] = [
    ['estado 4 · JSON inválido', '{no json'],
    ['estado 5a · JSON válido que no es lista', '{"a":1}'],
    ['estado 5b · lista con elemento no delimitable', JSON.stringify([1, 2])],
    ['estado 5c · lista legible pero NO canónica (G8)', JSON.stringify([registro(PROPIA[quien], 'k-1', 1), registro(AJENA[quien], 'k-2', 2)], null, 1)],
    ['estado 6 · error de lectura', 'LECTURA'],
  ];
  test.each(casos)(`G-P5 · ${quien}: %s`, async (_n, contenido) => {
    const o = montar(quien);
    if (contenido === 'LECTURA') {
      o.almacen.datos.set(CLAVE[quien], 'BYTES-INTACTOS');
      o.almacen.falloLectura = true;
    } else {
      o.almacen.datos.set(CLAVE[quien], contenido);
    }
    const bytes0 = o.almacen.datos.get(CLAVE[quien]);
    // paso 2-3: restaurar no acredita nada
    expect(await o.cola.restaurar()).toBe(false);
    expect(o.cola.ilegible()).toBe(true);
    expect(o.cola.intenciones()).toEqual([]);
    expect(o.almacen.datos.get(CLAVE[quien])).toBe(bytes0);
    // paso 5: una persistencia ordinaria (lanzar de un tipo propio) no escribe ni encola
    expect(o.cola.lanzar(nueva(PROPIA[quien], 'otra-1', 8))).toBe(false);
    await o.reloj.avanzar(PLAZO_DESHACER_MS * 3);
    // pasos 4 y 6: ni POST ni temporizadores; bytes originales
    expect(o.s.posts).toEqual([]);
    expect(o.reloj.pendientes()).toBe(0);
    expect(o.cola.intenciones()).toEqual([]);
    expect(o.almacen.escrituras).toEqual([]);
    expect(o.almacen.datos.get(CLAVE[quien])).toBe(bytes0);
    // paso 7: tras un reinicio no se ha transformado en uno vacío
    const r = otraInstancia(quien, o);
    await r.cola.restaurar();
    expect(r.cola.ilegible()).toBe(true);
    expect(r.cola.lanzar(nueva(PROPIA[quien], 'otra-2', 9))).toBe(false);
    await r.reloj.avanzar(PLAZO_DESHACER_MS * 3);
    expect(o.almacen.escrituras).toEqual([]);
    expect(o.almacen.datos.get(CLAVE[quien])).toBe(bytes0);
    expect(o.s.posts).toEqual([]);
  });

  test(`G-P5b · ${quien}: una intención ya viva antes de descubrir el almacén ilegible no lo sobrescribe`, async () => {
    const o = montar(quien);
    o.almacen.datos.set(CLAVE[quien], '{no json');
    // sin restaurar: el gesto nace (la partición aún no sabe que es ilegible) y al vencer se descubre
    expect(o.cola.lanzar(nueva(PROPIA[quien], 'k-1', 1))).toBe(true);
    await o.reloj.avanzar(PLAZO_DESHACER_MS + 1000);
    expect(o.cola.ilegible()).toBe(true);
    expect(o.s.posts).toEqual([]);
    expect(o.almacen.datos.get(CLAVE[quien])).toBe('{no json');
    expect(o.almacen.escrituras).toEqual([]);
    expect(o.cola.get('k-1')?.estado).toBe('NO_ENVIADA');
  });
}

// El almacén se vuelve ilegible DESPUÉS de adoptarlo (dos lecturas concurrentes que ven contenidos distintos): ya no se escribe.
for (const quien of ['historica', 'fianzas'] as Quien[]) {
  test(`G-P5c · ${quien}: un almacén que resulta ilegible en una segunda lectura, con la identidad ya adoptada, no se sobrescribe`, async () => {
    const o = montar(quien);
    const bueno = JSON.stringify([registro(PROPIA[quien], 'k-1', 1)]);
    o.almacen.lecturas = [bueno, '{no json'];
    await Promise.all([o.cola.restaurar(), o.cola.restaurar()]);
    expect(o.cola.identidadActual()).toBe('http://x|A');
    expect(o.cola.ilegible()).toBe(true);
    const antes = o.almacen.escrituras.length;
    o.almacen.datos.set(CLAVE[quien], '{no json');
    o.cola.alPrimerPlano(); // persistencia ordinaria
    await asentar();
    expect(o.almacen.escrituras.length).toBe(antes);
    expect(o.almacen.datos.get(CLAVE[quien])).toBe('{no json');
  });
}

// ---------------------------------------------------------------- G-P6
for (const quien of ['historica', 'fianzas'] as Quien[]) {
  test(`G-P6 · ${quien}: los tipos propios se lanzan, se envían y se restauran como antes`, async () => {
    const o = montar(quien);
    await o.cola.restaurar();
    const clave = quien === 'fianzas' ? 'FIANZA_V:c-1' : 'gasto-1';
    expect(o.cola.lanzar(nueva(quien === 'fianzas' ? 'FIANZA_V' : 'GASTO', clave, 1))).toBe(true);
    await asentar();
    expect(JSON.parse(o.almacen.datos.get(CLAVE[quien]) ?? '[]')).toHaveLength(1);
    await o.reloj.avanzar(PLAZO_DESHACER_MS + 1000);
    expect(o.s.posts).toEqual([quien === 'fianzas' ? 'FIANZA_V' : 'GASTO']);
    expect(o.cola.get(clave)?.estado).toBe('CONFIRMADA');
    // restauración de un propio pendiente tras reiniciar
    const m = mixto(quien);
    const o2 = montar(quien);
    o2.almacen.datos.set(CLAVE[quien], JSON.stringify([m.propio]));
    await o2.cola.restaurar();
    expect(o2.cola.get(m.propio.clave)).toMatchObject({ estado: 'EN_PLAZO', pregunta: true });
    expect(o2.almacen.datos.get(CLAVE[quien])).toBe(JSON.stringify([{ ...m.propio, pregunta: true }]));
  });

  test(`G-P6b · ${quien}: almacén vacío y sin clave se inicializan (estados 1 y 2)`, async () => {
    const a = montar(quien);
    expect(await a.cola.restaurar()).toBe(true);
    const b = montar(quien);
    b.almacen.datos.set(CLAVE[quien], '[]');
    expect(await b.cola.restaurar()).toBe(true);
    expect(clasificarAlmacen(null, [], () => true, { estricta: false }).estado).toBe(1);
    expect(clasificarAlmacen('[]', [], () => true, { estricta: false }).estado).toBe(2);
    expect(a.cola.ilegible() || b.cola.ilegible()).toBe(false);
  });
}

// ---------------------------------------------------------------- G-P7 (fianzas: un propio inválido sigue bloqueando)
test('G-P7 · fianzas: un registro de ruta propia con estructura inválida sigue marcando la partición (PE-V023-03 intacto)', async () => {
  const o = montar('fianzas');
  const roto = { ...registro('FIANZA_R', 'FIANZA_R:c-1', 1), estado: 'DESCONOCIDO' };
  o.almacen.datos.set(CLAVE.fianzas, JSON.stringify([roto]));
  expect(await o.cola.restaurar()).toBe(false);
  expect(o.cola.ilegible()).toBe(true);
  expect(o.almacen.escrituras).toEqual([]);
});

test('G-P7b · histórica: un registro de ruta propia ilegible por estructura se CONSERVA sin ejecutarse y no bloquea a los válidos', async () => {
  const o = montar('historica');
  const roto = { ...registro('GASTO', 'gasto-roto', 1), estado: 'DESCONOCIDO' };
  const bueno = registro('GASTO', 'gasto-1', 2);
  const texto = JSON.stringify([roto, bueno]);
  o.almacen.datos.set(CLAVE.historica, texto);
  expect(await o.cola.restaurar()).toBe(true);
  expect(o.cola.intenciones().map((i) => i.clave)).toEqual(['gasto-1']);
  await asentar();
  for (const e of o.almacen.escrituras) expect(e.texto.includes(JSON.stringify(roto))).toBe(true);
});
