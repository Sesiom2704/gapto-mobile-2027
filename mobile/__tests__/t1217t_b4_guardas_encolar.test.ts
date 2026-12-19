// ============================================================
// GAPTO MOBILE 2027
// Fichero: t1217t_b4_guardas_encolar.test.ts
// Ruta: mobile/__tests__/t1217t_b4_guardas_encolar.test.ts
// Descripción: F06 1217t B4 [F06-27] · MUT-B4 · tarjeta B4-S4. Discriminantes de las tres decisiones propias de la unión de
//   KO-SWIPE (LR-KS asíncrona) con la partición de la op 8: (G-S4a) `encolar` repite la guarda de `retirada` (la LR-KS
//   termina después de `retirar()`); (G-S4b) `encolar` repite la guarda de almacén ilegible bloqueante (el almacén resulta
//   ilegible mientras la LR-KS está en vuelo; solo alcanzable en una instancia con `CONFIG_FIANZA`, defensa en profundidad);
//   (G-S4c) `relecturaAcreditaFallo` lee la clave de la partición (`claveAlmacen`) y no la histórica. Ejecutor y almacén
//   simulados; ningún tiempo real. Los mutantes M-B4S4-a..c (scripts/mutantes/f06_1217t_b4_s4.py) los eligen por el prefijo del título.
// Versión: 0.1.0 (F06 1217t B4 [F06-27], MUT-B4)
// Versión: 0.2.0 (F06 1219 B4-GUARDA-01 [F06-27]): G-S4b monta la instancia con una lista de tipos que incluye PAGO_CUOTA (la guarda de partición ya no admite una ruta ajena en `CONFIG_FIANZA`).
// ============================================================

import type { Respuesta } from '../src/api/cliente';
import {
  ColaAccionRapida, CONFIG_FIANZA, PLAZO_DESHACER_MS, type AlmacenCola, type ConfigCola, type EjecutorCola,
  type IntencionCola, type LecturaLista, type NuevaIntencion, type OrigenLista, type Temporizadores,
} from '../src/state/colaAccionRapida';
import { textosPagoCuota } from '../src/domain/textosCola';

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

class Almacen implements AlmacenCola {
  datos = new Map<string, string>();
  escrituras: { clave: string; estados: string[] }[] = [];
  leerPendiente: ReturnType<typeof diferido<string | null>> | null = null;
  rechazaEnviada = false;
  excluyeEscrituraTardia?: boolean;
  leer = async (k: string) => (this.leerPendiente ? this.leerPendiente.promise : this.datos.get(k) ?? null);
  escribir = (k: string, t: string): Promise<void> => {
    const estados = (JSON.parse(t) as IntencionCola[]).map((i) => i.estado);
    this.escrituras.push({ clave: k, estados });
    if (this.rechazaEnviada && estados.includes('ENVIADA')) return Promise.reject(new Error('escritura'));
    this.datos.set(k, t);
    return Promise.resolve();
  };
}

const POSITIVA: LecturaLista = { tipo: 'OK', filas: [{ id: 'cuota-2', cuota: { financiacion_id: 'fin-1', swipe_disponible: true, sin_dudas: true } }] };
class Servidor {
  posts = 0;
  lista: ReturnType<typeof diferido<LecturaLista>> | null = null;
  ejecutor(): EjecutorCola {
    return {
      identidad: async () => 'http://x|A',
      estadoPrevision: async () => null,
      enviar: async () => {
        this.posts += 1;
        return { tipo: 'OK', datos: { idempotente: false, hecho_id: 'h' } } as Respuesta<unknown>;
      },
      releerLista: async (_o: OrigenLista) => (this.lista ? this.lista.promise : POSITIVA),
    };
  }
}

const PARTES = [{ actor_id: 'a-yo', porcentaje: '100.0000' }];
const pago = (): NuevaIntencion => ({
  clave: 'cuota-2', ruta: 'PAGO_CUOTA', recursoId: 'fin-1/2', origenLista: 'INICIO',
  textos: textosPagoCuota({ concepto: 'CUOTA 2 HIPOTECA', importe_esperado: '632.19' }),
  payload: { intencion_id: '00000000-0000-4000-8000-000000000001', row_version_esperada: 5, cuenta_id: 'cc',
    fecha_pago: '2026-05-20', atribucion: { propuesta_vista: { partes: PARTES }, partes: PARTES } },
});

function montar(config: ConfigCola | null = null, almacen = new Almacen()) {
  const s = new Servidor();
  const reloj = new Reloj();
  const cola = new ColaAccionRapida(s.ejecutor(), almacen, reloj, config);
  const avisos: string[] = [];
  cola.alGestoNoDisponible((_c, m) => avisos.push(m));
  return { s, almacen, reloj, cola, avisos };
}

test('G-S4a · la LR-KS positiva llega DESPUÉS de retirar(): no se encola, no se escribe, no hay POST y se avisa', async () => {
  const o = montar();
  await o.cola.restaurar();
  o.s.lista = diferido<LecturaLista>();
  expect(o.cola.lanzar(pago())).toBe(true); // la guarda de `lanzar` aún no aplica: la instancia es la autoridad
  await asentar();
  const escritasAntes = o.almacen.escrituras.length;
  await o.cola.retirar();
  o.s.lista.resolve(POSITIVA);
  await asentar();
  await o.reloj.avanzar(PLAZO_DESHACER_MS * 2);
  expect(o.cola.intenciones().length).toBe(0);
  expect(o.almacen.escrituras.length).toBe(escritasAntes);
  expect(o.s.posts).toBe(0);
  expect(o.avisos.length).toBe(1);
});

test('G-S4b · el almacén bloqueante resulta ilegible con la LR-KS en vuelo: no se encola ni se envía (CONFIG_FIANZA)', async () => {
  const al = new Almacen();
  al.leerPendiente = diferido<string | null>();
  // B4-GUARDA-01: PAGO_CUOTA solo se admite si la lista cerrada de la instancia lo incluye (aquí, a propósito, para ejercer la guarda de ilegible).
  const o = montar({ ...CONFIG_FIANZA, tipos: [...(CONFIG_FIANZA.tipos ?? []), 'PAGO_CUOTA'] }, al);
  void o.cola.restaurar();
  await asentar();
  o.s.lista = diferido<LecturaLista>();
  expect(o.cola.lanzar(pago())).toBe(true); // todavía no es ilegible
  await asentar();
  al.leerPendiente.resolve('{no json'); // la adopción descubre el almacén ilegible
  await asentar();
  expect(o.cola.ilegible()).toBe(true);
  o.s.lista.resolve(POSITIVA);
  await asentar();
  await o.reloj.avanzar(PLAZO_DESHACER_MS * 2);
  expect(o.cola.intenciones().length).toBe(0);
  expect(al.escrituras.length).toBe(0);
  expect(o.s.posts).toBe(0);
  expect(o.avisos.length).toBe(1);
});

test('G-S4c · fallo ACREDITADO al persistir ENVIADA con partición propia: la relectura usa la clave de la partición', async () => {
  const al = new Almacen();
  al.excluyeEscrituraTardia = true;
  const o = montar({ prefijo: 'pfx.s4c', bloqueante: false }, al);
  await o.cola.restaurar();
  o.cola.lanzar(pago());
  await asentar();
  al.rechazaEnviada = true;
  await o.reloj.avanzar(PLAZO_DESHACER_MS);
  expect([...al.datos.keys()]).toEqual(['pfx.s4c:http://x|A']);
  expect(o.cola.get('cuota-2')).toMatchObject({ estado: 'NO_ENVIADA', envios: 0 });
  expect(o.s.posts).toBe(0);
});
