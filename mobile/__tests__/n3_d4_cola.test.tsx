// ============================================================
// GAPTO MOBILE 2027
// Fichero: n3_d4_cola.test.tsx
// Ruta: mobile/__tests__/n3_d4_cola.test.tsx
// Descripción: N3 D4 (CONTRATO_N3_D3_D5_v0.4 §3 y §7.2; ADENDA_CONTRATO_N3_v0.4-A §3.2–§3.4): matriz del aviso de la cola
//   (`AvisosCola`), una fila por estado real de `EstadoCola` en B y por acción, sin agrupar «los demás»:
//   - EN_PLAZO (con «Deshacer»), EN_PLAZO con pregunta («Descartar» / «Enviar»), PENDIENTE_DE_ENVIO, ENVIADA,
//     RESULTADO_DESCONOCIDO, NO_ENVIADA («Descartar» / «Reintentar») y RECHAZADA (caja, `alert`, «Cerrar»): estilo,
//     texto, controles, `testID`, callback y estado siguiente, idénticos a B;
//   - CANCELADA según el dominio de B: «Deshacer» la BORRA de la lista (`deshacer` → `lista.delete`), así que el oráculo
//     es «no se pinta» y nada se envía (cola REAL, no simulada);
//   - CONFIRMADA (lo único que cambia): píldora `surfacePrimary`/`textPrimary` con el ✓, sin «Cerrar», pulsable con
//     `cola.cerrar(k)` y etiqueta «<texto>. Cerrar aviso», en claro y en oscuro, con su contraste;
//   - reloj común de B (adenda §3.3): t=0 B1, t=2000 B2, a t=4000 las dos visibles, a t=6000 cerradas las dos; tocar una de
//     dos solo retira esa clave y el efecto se reinicia con el resto; no se cierra antes de 4000 ms;
//   - convivencia con otro estado o pregunta: ni el toque ni el tiempo llaman a sus escritores ni alteran sus controles;
//   - hit-testing (adenda §3.2) en las dos direcciones: tocar la píldora no activa nada de debajo; tocar fuera llega al
//     control de debajo, que hace lo mismo que en B; el aviso global sigue tras navegar.
//   Bloques marcados [B=punta]: solo usan lo que N3 no cambia y se ejecutan con los MISMOS bytes sobre B (comparación
//   antes/después). Para cerrar una CONFIRMADA usan `cerrarConfirmada`, que toca el «Cerrar» de B o la píldora de la
//   punta: el oráculo es el efecto, no el control. Los bloques [punta] fijan lo nuevo de D4 y fallan en B a propósito.
// Versión: 0.1.0 (F06 UXF N3 D3–D5, CONTRATO_N3_D3_D5_v0.4 (d3d0d3cf…2a5a) + ADENDA_CONTRATO_N3_v0.4-A (fcdba7cd…d61b); rama t6-n3-d3d5, sin integrar)
// ============================================================

import './tiempos_rn';
import { act, fireEvent, render, screen } from '@testing-library/react-native';
import React from 'react';
import { Pressable, StyleSheet, Text, View } from 'react-native';
import { SafeAreaProvider } from 'react-native-safe-area-context';

import { AvisosCola, CIERRE_CONFIRMADA_MS } from '../src/components/ColaAccionRapida';
import {
  ColaAccionRapida, EstadoCola, IntencionCola, MENSAJE_NO_ENVIADA, NuevaIntencion, PLAZO_DESHACER_MS,
} from '../src/state/colaAccionRapida';
import { contraste } from '../src/theme/contraste';
import { ProveedorTema } from '../src/theme/tema';
import { coloresDe, Esquema, radio } from '../src/theme/tokens';

jest.mock('expo-font', () => ({ ...jest.requireActual('expo-font'), isLoaded: () => true }));

const METRICAS = { frame: { x: 0, y: 0, width: 393, height: 852 }, insets: { top: 59, left: 0, right: 0, bottom: 34 } };
const TEXTOS = {
  enCurso: 'Cobrando… · Tania · 15,00 €', confirmada: 'Cobro registrado · Tania · 15,00 €',
  comprobando: 'Comprobando el cobro…', pendiente: 'Cobro pendiente: Cobrado de Tania · 15,00 €',
};
const MENSAJE: Partial<Record<EstadoCola, string>> = {
  CONFIRMADA: 'Cobro registrado · Tania · 15,00 €', RECHAZADA: 'No se ha podido cobrar: ya está saldada', NO_ENVIADA: MENSAJE_NO_ENVIADA,
};

function intencion(clave: string, estado: EstadoCola, o: Partial<IntencionCola> = {}): IntencionCola {
  const ahora = Date.now();
  return {
    clave, ruta: 'COBRO_POSICION', recursoId: clave, payload: { intencion_id: `i-${clave}` }, textos: TEXTOS, intencionId: `i-${clave}`,
    instante: ahora, vence: ahora + PLAZO_DESHACER_MS, estado, envios: 0, intentos: 0, pregunta: false, mensaje: MENSAJE[estado] ?? null, ...o,
  };
}

/**
 * Cola simulada con la MISMA superficie que lee `AvisosCola` (intenciones, suscribir y los cinco gestos). `cerrar` aplica la
 * regla de B (solo CONFIRMADA y RECHAZADA salen de la lista); los otros gestos solo se espían: su efecto es de la cola real,
 * probada en `cola_ar.test.ts`.
 */
class ColaFalsa {
  lista = new Map<string, IntencionCola>();
  private oyentes = new Set<(l: IntencionCola[]) => void>();
  cerrar = jest.fn((k: string) => {
    const i = this.lista.get(k);
    if (!i || (i.estado !== 'CONFIRMADA' && i.estado !== 'RECHAZADA')) return;
    this.lista.delete(k);
    this.avisar();
  });
  deshacer = jest.fn();
  descartar = jest.fn();
  reintentar = jest.fn();
  enviarTrasAusencia = jest.fn();
  intenciones() {
    return [...this.lista.values()];
  }
  suscribir(o: (l: IntencionCola[]) => void) {
    this.oyentes.add(o);
    return () => {
      this.oyentes.delete(o);
    };
  }
  poner(...is: IntencionCola[]) {
    for (const i of is) this.lista.set(i.clave, i);
    this.avisar();
  }
  private avisar() {
    const l = this.intenciones();
    this.oyentes.forEach((o) => o(l));
  }
  escritores() {
    return [this.deshacer, this.descartar, this.reintentar, this.enviarTrasAusencia];
  }
}

function Raiz(p: { cola: ColaFalsa | ColaAccionRapida; e?: Esquema; pantalla?: React.ReactNode }) {
  return (
    <SafeAreaProvider initialMetrics={METRICAS}>
      <ProveedorTema forzar={p.e ?? 'light'} inicial={{ tema: p.e === 'dark' ? 'OSCURO' : 'CLARO', acento: 'VERDE', tamano: 'NORMAL' }}>
        <View style={{ flex: 1 }}>
          {p.pantalla ?? null}
          <AvisosCola cola={p.cola as unknown as ColaAccionRapida} global />
        </View>
      </ProveedorTema>
    </SafeAreaProvider>
  );
}
const pintar = (cola: ColaFalsa | ColaAccionRapida, e: Esquema = 'light', pantalla?: React.ReactNode) => render(<Raiz cola={cola} e={e} pantalla={pantalla} />);
const estilo = (id: string) => StyleSheet.flatten(screen.getByTestId(id).props.style);
const hay = (id: string) => screen.queryByTestId(id) !== null;
const avanzar = async (ms: number) => {
  await act(async () => {
    jest.advanceTimersByTime(ms);
  });
};
const colores = (e: Esquema) => coloresDe(e, 'VERDE');
/** Cierra una CONFIRMADA por toque: el «Cerrar» de B o la píldora de la punta. El oráculo es el efecto, no el control. */
const cerrarConfirmada = (k: string) => fireEvent.press(screen.queryByTestId(`aviso-rapida-${k}-cerrar`) ?? screen.getByTestId(`aviso-rapida-${k}`));
const CONTROLES = ['deshacer', 'descartar', 'enviar', 'reintentar', 'cerrar', 'ok'] as const;
const controles = (k: string) => CONTROLES.filter((x) => hay(`aviso-rapida-${k}-${x}`));
const esCaja = (k: string) => estilo(`aviso-rapida-${k}`).alignSelf === 'stretch';
const esPildora = (k: string) => estilo(`aviso-rapida-${k}`).borderRadius === radio.pill;
const texto = (k: string) => screen.getByTestId(`aviso-rapida-${k}-texto`).props.children;

beforeEach(() => {
  jest.useFakeTimers();
});
afterEach(() => {
  jest.useRealTimers();
});

// ------------------------------------------------------------------ [B=punta] estados que N3 no cambia
describe('[B=punta] §7.2 · una fila por estado de EstadoCola (B) y por acción', () => {
  for (const e of ['light', 'dark'] as Esquema[]) {
    test(`${e} · EN_PLAZO sin pregunta: píldora oscura con «Deshacer»; «Deshacer» llama a deshacer(k) y nada más`, () => {
      const cola = new ColaFalsa();
      cola.poner(intencion('a', 'EN_PLAZO'));
      pintar(cola, e);
      expect(esPildora('a')).toBe(true);
      expect(estilo('aviso-rapida-a').backgroundColor).toBe(colores(e).textPrimary);
      expect(texto('a')).toBe(TEXTOS.enCurso);
      expect(StyleSheet.flatten(screen.getByTestId('aviso-rapida-a-texto').props.style).color).toBe(colores(e).background);
      expect(controles('a')).toEqual(['deshacer']);
      expect(screen.getByTestId('aviso-rapida-a-deshacer').props.accessibilityLabel).toBe('Deshacer, quedan 5 segundos');
      expect(screen.getByTestId('aviso-rapida-a').props.accessibilityRole).toBeUndefined();
      fireEvent.press(screen.getByTestId('aviso-rapida-a-deshacer'));
      expect(cola.deshacer).toHaveBeenCalledTimes(1);
      expect(cola.deshacer).toHaveBeenCalledWith('a');
      for (const f of [cola.descartar, cola.reintentar, cola.enviarTrasAusencia, cola.cerrar]) expect(f).not.toHaveBeenCalled();
    });
  }

  test('EN_PLAZO con pregunta (tras una ausencia o al restaurar): caja con «Descartar» y «Enviar», cada uno con su gesto', () => {
    const cola = new ColaFalsa();
    cola.poner(intencion('a', 'EN_PLAZO', { pregunta: true }));
    pintar(cola);
    expect(esCaja('a')).toBe(true);
    expect(texto('a')).toBe(TEXTOS.pendiente);
    expect(controles('a')).toEqual(['descartar', 'enviar']);
    fireEvent.press(screen.getByTestId('aviso-rapida-a-enviar'));
    expect(cola.enviarTrasAusencia).toHaveBeenCalledWith('a');
    fireEvent.press(screen.getByTestId('aviso-rapida-a-descartar'));
    expect(cola.descartar).toHaveBeenCalledWith('a');
    expect(cola.deshacer).not.toHaveBeenCalled();
    expect(cola.cerrar).not.toHaveBeenCalled();
  });

  for (const [estado, esperado] of [['PENDIENTE_DE_ENVIO', TEXTOS.enCurso], ['ENVIADA', TEXTOS.enCurso], ['RESULTADO_DESCONOCIDO', TEXTOS.comprobando]] as const) {
    test(`${estado}: píldora sin controles ni ✓, con «${esperado}»`, () => {
      const cola = new ColaFalsa();
      cola.poner(intencion('a', estado));
      pintar(cola);
      expect(esPildora('a')).toBe(true);
      expect(estilo('aviso-rapida-a').backgroundColor).toBe(colores('light').textPrimary);
      expect(texto('a')).toBe(esperado);
      expect(controles('a')).toEqual([]);
    });
  }

  test('NO_ENVIADA: caja con «Descartar» y «Reintentar», cada uno con su gesto; sin ✓ ni «Cerrar»', () => {
    const cola = new ColaFalsa();
    cola.poner(intencion('a', 'NO_ENVIADA'));
    pintar(cola);
    expect(esCaja('a')).toBe(true);
    expect(texto('a')).toBe('No se ha guardado · Cobrando · Tania · 15,00 €');
    expect(controles('a')).toEqual(['descartar', 'reintentar']);
    fireEvent.press(screen.getByTestId('aviso-rapida-a-reintentar'));
    expect(cola.reintentar).toHaveBeenCalledWith('a');
    fireEvent.press(screen.getByTestId('aviso-rapida-a-descartar'));
    expect(cola.descartar).toHaveBeenCalledWith('a');
    expect(cola.cerrar).not.toHaveBeenCalled();
  });

  for (const e of ['light', 'dark'] as Esquema[]) {
    test(`${e} · RECHAZADA: caja oscura, rol alert y «Cerrar» (aviso-rapida-k-cerrar) → cerrar(k) y desaparece; sin ✓`, () => {
      const cola = new ColaFalsa();
      cola.poner(intencion('luz', 'RECHAZADA'));
      pintar(cola, e);
      expect(esCaja('luz')).toBe(true);
      expect(estilo('aviso-rapida-luz').backgroundColor).toBe(colores(e).textPrimary);
      expect(screen.getByTestId('aviso-rapida-luz').props.accessibilityRole).toBe('alert');
      expect(texto('luz')).toBe(MENSAJE.RECHAZADA);
      expect(controles('luz')).toEqual(['cerrar']);
      fireEvent.press(screen.getByTestId('aviso-rapida-luz-cerrar'));
      expect(cola.cerrar).toHaveBeenCalledTimes(1);
      expect(cola.cerrar).toHaveBeenCalledWith('luz');
      expect(hay('aviso-rapida-luz')).toBe(false);
    });
  }

  test('RECHAZADA no se cierra sola (el temporizador es solo de CONFIRMADA)', async () => {
    const cola = new ColaFalsa();
    cola.poner(intencion('a', 'RECHAZADA'));
    pintar(cola);
    await avanzar(CIERRE_CONFIRMADA_MS * 3);
    expect(hay('aviso-rapida-a')).toBe(true);
    expect(cola.cerrar).not.toHaveBeenCalled();
  });

  test('CANCELADA según el dominio de B (cola REAL): «Deshacer» la borra de la lista, no se pinta y nunca se envía', async () => {
    const enviar = jest.fn();
    const almacen = new Map<string, string>();
    const cola = new ColaAccionRapida(
      { enviar, identidad: jest.fn(async () => 'u|o'), estadoPrevision: jest.fn(async () => null) },
      { leer: async (k) => almacen.get(k) ?? null, escribir: async (k, t) => void almacen.set(k, t) },
      { ahora: () => Date.now(), programar: (fn, ms) => setTimeout(fn, ms), cancelar: (t) => clearTimeout(t as ReturnType<typeof setTimeout>) },
    );
    const n: NuevaIntencion = { clave: 'd1', ruta: 'COBRO_POSICION', recursoId: 'd1', payload: { intencion_id: 'i-d1' }, textos: TEXTOS };
    pintar(cola);
    await act(async () => {
      cola.lanzar(n);
    });
    expect(controles('d1')).toEqual(['deshacer']);
    await act(async () => fireEvent.press(screen.getByTestId('aviso-rapida-d1-deshacer')));
    expect(cola.intenciones()).toEqual([]);
    expect(hay('aviso-rapida-d1')).toBe(false);
    expect(hay('avisos-rapida')).toBe(false);
    await avanzar(PLAZO_DESHACER_MS * 2);
    expect(enviar).not.toHaveBeenCalled();
    expect(screen.queryByText(/CANCELADA|Cancelad/i)).toBeNull();
  });
});

// ------------------------------------------------------------------ [B=punta] reloj común y convivencia
describe('[B=punta] adenda §3.3 · reloj común de CONFIRMADA (un solo temporizador sobre el conjunto)', () => {
  test('una CONFIRMADA: sigue a 3999 ms y se cierra a los 4000 ms', async () => {
    const cola = new ColaFalsa();
    cola.poner(intencion('a', 'CONFIRMADA'));
    pintar(cola);
    await avanzar(CIERRE_CONFIRMADA_MS - 1);
    expect(hay('aviso-rapida-a')).toBe(true);
    await avanzar(1);
    expect(hay('aviso-rapida-a')).toBe(false);
    expect(cola.cerrar).toHaveBeenCalledWith('a');
  });

  test('t=0 B1, t=2000 B2: a t=4000 las dos visibles; a t=6000 se cierran LAS DOS (no hay plazo por aviso)', async () => {
    const cola = new ColaFalsa();
    cola.poner(intencion('b1', 'CONFIRMADA'));
    pintar(cola);
    await avanzar(2000);
    await act(async () => cola.poner(intencion('b2', 'CONFIRMADA')));
    expect([hay('aviso-rapida-b1'), hay('aviso-rapida-b2')]).toEqual([true, true]);
    await avanzar(2000); // t = 4000
    expect([hay('aviso-rapida-b1'), hay('aviso-rapida-b2')]).toEqual([true, true]);
    expect(cola.cerrar).not.toHaveBeenCalled();
    await avanzar(1999); // t = 5999
    expect([hay('aviso-rapida-b1'), hay('aviso-rapida-b2')]).toEqual([true, true]);
    await avanzar(1); // t = 6000
    expect([hay('aviso-rapida-b1'), hay('aviso-rapida-b2')]).toEqual([false, false]);
    expect(cola.cerrar.mock.calls.map((c) => c[0]).sort()).toEqual(['b1', 'b2']);
  });

  test('tocar una de dos: solo se retira esa clave y el efecto se reinicia con el resto (B2 se cierra a t_toque + 4000)', async () => {
    const cola = new ColaFalsa();
    cola.poner(intencion('b1', 'CONFIRMADA'), intencion('b2', 'CONFIRMADA'));
    pintar(cola);
    await avanzar(1000);
    await act(async () => cerrarConfirmada('b1'));
    expect(cola.cerrar.mock.calls).toEqual([['b1']]);
    expect([hay('aviso-rapida-b1'), hay('aviso-rapida-b2')]).toEqual([false, true]);
    await avanzar(3999); // t = 4999
    expect(hay('aviso-rapida-b2')).toBe(true);
    await avanzar(1); // t = 5000
    expect(hay('aviso-rapida-b2')).toBe(false);
    expect(cola.cerrar.mock.calls).toEqual([['b1'], ['b2']]);
  });

  test('convivencia: CONFIRMADA con EN_PLAZO, una pregunta y NO_ENVIADA; ni el toque ni el tiempo tocan a las otras', async () => {
    const cola = new ColaFalsa();
    cola.poner(intencion('ok', 'CONFIRMADA'), intencion('plazo', 'EN_PLAZO'), intencion('preg', 'EN_PLAZO', { pregunta: true }), intencion('ne', 'NO_ENVIADA'));
    pintar(cola);
    const antes = { plazo: controles('plazo'), preg: controles('preg'), ne: controles('ne') };
    expect(antes).toEqual({ plazo: ['deshacer'], preg: ['descartar', 'enviar'], ne: ['descartar', 'reintentar'] });
    await act(async () => cerrarConfirmada('ok'));
    expect(cola.cerrar.mock.calls).toEqual([['ok']]);
    expect({ plazo: controles('plazo'), preg: controles('preg'), ne: controles('ne') }).toEqual(antes);
    for (const f of cola.escritores()) expect(f).not.toHaveBeenCalled();
    // Por tiempo: una CONFIRMADA nueva vence y solo se cierra ella.
    await act(async () => cola.poner(intencion('ok2', 'CONFIRMADA')));
    await avanzar(CIERRE_CONFIRMADA_MS);
    expect(cola.cerrar.mock.calls).toEqual([['ok'], ['ok2']]);
    expect({ plazo: controles('plazo'), preg: controles('preg'), ne: controles('ne') }).toEqual(antes);
    for (const f of cola.escritores()) expect(f).not.toHaveBeenCalled();
    expect(texto('plazo')).toBe(TEXTOS.enCurso);
    expect(texto('preg')).toBe(TEXTOS.pendiente);
  });

  test('CONFIRMADA junto a RECHAZADA: cerrar la confirmada no cierra la rechazada, que conserva su «Cerrar»', async () => {
    const cola = new ColaFalsa();
    cola.poner(intencion('ok', 'CONFIRMADA'), intencion('rech', 'RECHAZADA'));
    pintar(cola);
    await act(async () => cerrarConfirmada('ok'));
    expect(cola.cerrar.mock.calls).toEqual([['ok']]);
    expect(controles('rech')).toEqual(['cerrar']);
    await avanzar(CIERRE_CONFIRMADA_MS * 2);
    expect(hay('aviso-rapida-rech')).toBe(true);
  });
});

describe('[B=punta] adenda §3.2 · hit-testing y aviso global', () => {
  function Pantalla(p: { onTocar: () => void }) {
    return (
      <View testID="pantalla-debajo" style={{ flex: 1 }}>
        <Pressable testID="control-debajo" accessibilityRole="button" onPress={p.onTocar}><Text>Acción de la pantalla</Text></Pressable>
      </View>
    );
  }
  test('el contenedor no captura (box-none); tocar FUERA del aviso llega al control de debajo, que hace lo mismo que en B', () => {
    const cola = new ColaFalsa();
    const tocar = jest.fn();
    cola.poner(intencion('ok', 'CONFIRMADA'));
    pintar(cola, 'light', <Pantalla onTocar={tocar} />);
    expect(screen.getByTestId('avisos-rapida').props.pointerEvents).toBe('box-none');
    fireEvent.press(screen.getByTestId('control-debajo'));
    expect(tocar).toHaveBeenCalledTimes(1);
    expect(cola.cerrar).not.toHaveBeenCalled();
    expect(hay('aviso-rapida-ok')).toBe(true);
  });
  test('cerrar la CONFIRMADA no activa nada de la pantalla de debajo', async () => {
    const cola = new ColaFalsa();
    const tocar = jest.fn();
    cola.poner(intencion('ok', 'CONFIRMADA'));
    pintar(cola, 'light', <Pantalla onTocar={tocar} />);
    await act(async () => cerrarConfirmada('ok'));
    expect(cola.cerrar.mock.calls).toEqual([['ok']]);
    expect(tocar).not.toHaveBeenCalled();
    expect(hay('control-debajo')).toBe(true);
  });
  test('el aviso es global: sigue tras navegar (la pantalla se desmonta) y se cierra a su tiempo', async () => {
    const cola = new ColaFalsa();
    cola.poner(intencion('ok', 'CONFIRMADA'));
    const r = pintar(cola, 'light', <Pantalla onTocar={jest.fn()} />);
    await avanzar(1000);
    r.rerender(<Raiz cola={cola} />);
    expect(hay('pantalla-debajo')).toBe(false);
    expect(hay('aviso-rapida-ok')).toBe(true);
    await avanzar(CIERRE_CONFIRMADA_MS - 1000);
    expect(hay('aviso-rapida-ok')).toBe(false);
  });
});

// ------------------------------------------------------------------ [punta] lo nuevo de D4 (falla en B a propósito)
describe('[punta] §3.2 · CONFIRMADA es una píldora clara, pulsable y sin «Cerrar»', () => {
  for (const e of ['light', 'dark'] as Esquema[]) {
    test(`${e} · surfacePrimary/textPrimary con el ✓ (acento y anillo onAccent), rol button y etiqueta «<texto>. Cerrar aviso»`, () => {
      const cola = new ColaFalsa();
      cola.poner(intencion('luz', 'CONFIRMADA'));
      pintar(cola, e);
      const c = colores(e);
      expect(esPildora('luz')).toBe(true);
      expect(estilo('aviso-rapida-luz').backgroundColor).toBe(c.surfacePrimary);
      expect(StyleSheet.flatten(screen.getByTestId('aviso-rapida-luz-texto').props.style).color).toBe(c.textPrimary);
      expect(texto('luz')).toBe(MENSAJE.CONFIRMADA);
      expect(estilo('aviso-rapida-luz-ok')).toMatchObject({ backgroundColor: c.accent, borderColor: c.onAccent, borderWidth: 2 });
      expect(controles('luz')).toEqual(['ok']);
      expect(screen.getByTestId('aviso-rapida-luz').props.accessibilityRole).toBe('button');
      expect(screen.getByTestId('aviso-rapida-luz').props.accessibilityLabel).toBe(`${MENSAJE.CONFIRMADA}. Cerrar aviso`);
      fireEvent.press(screen.getByTestId('aviso-rapida-luz'));
      expect(cola.cerrar.mock.calls).toEqual([['luz']]);
      for (const f of cola.escritores()) expect(f).not.toHaveBeenCalled();
      expect(hay('aviso-rapida-luz')).toBe(false);
    });
    test(`${e} · contraste de la píldora: texto ≥ 4,5:1; ✓ sobre su círculo y círculo sobre la píldora ≥ 3:1`, () => {
      const c = colores(e);
      expect(contraste(c.textPrimary, c.surfacePrimary)).toBeGreaterThanOrEqual(4.5);
      expect(contraste(c.onAccent, c.accent)).toBeGreaterThanOrEqual(3);
      expect(contraste(c.accent, c.surfacePrimary)).toBeGreaterThanOrEqual(3);
    });
  }
  test('RECHAZADA sigue en caja con su «Cerrar» aunque haya una CONFIRMADA píldora a la vez', () => {
    const cola = new ColaFalsa();
    cola.poner(intencion('ok', 'CONFIRMADA'), intencion('rech', 'RECHAZADA'));
    pintar(cola);
    expect(hay('aviso-rapida-ok-cerrar')).toBe(false);
    expect(hay('aviso-rapida-rech-cerrar')).toBe(true);
    expect(esCaja('rech')).toBe(true);
    expect(esPildora('ok')).toBe(true);
  });
});
