// ============================================================
// GAPTO MOBILE 2027
// Fichero: b4inv_inventario_almacen.test.tsx
// Ruta: mobile/__tests__/b4inv_inventario_almacen.test.tsx
// Descripción: T-B4INV-01 [F06-26, F06-27] · oráculos INV-1..INV-9 del inventario de SOLO LECTURA del almacén (`src/dev/inventarioAlmacen.ts`, `InventarioAlmacenDev.tsx`; contrato B5 v0.4 §2.4). Almacén en memoria que CUENTA cualquier escritura y falla si se intenta: (a) cero escrituras, (b) no se filtra contenido (sentinelas en importes, nombres, ids, identidad y payload; el texto solo contiene fichas conocidas), (c) cada estado §2.1 (1..6) en las dos particiones, recuentos por estado, flujo_origen / sustituido_por, I2 y la intención de 5 €, (d) tolerancia a JSON ilegible y a errores de lectura, y (e) la entrada de desarrollo no existe fuera de `__DEV__`. Los mutantes ad hoc están en `scripts/mutantes/f06_b4inv.py`.
// Versión: 0.1.0 (F06 1219 T-B4INV-01 [F06-26, F06-27])
// ============================================================

import { fireEvent, render, waitFor } from '@testing-library/react-native';
import React from 'react';
import { SafeAreaProvider } from 'react-native-safe-area-context';

import { InventarioAlmacenDev } from '../src/dev/InventarioAlmacenDev';
import { inventariar, textoInventario, type LectorSoloLectura } from '../src/dev/inventarioAlmacen';
import { ProveedorTema } from '../src/theme/tema';

const ID = 'https://sentinela-host.invalido|owner-SENTINELA';
const K_COLA = `gapto.cola_ar.v2:${ID}`;
const K_FIAN = `gapto.cola_ar.fianza.v1:${ID}`;
const K_ALTA = 'gapto.f06.alta_categoria_vivienda.v2';
const K_FLUJ = 'gapto.f06.alta_categoria_flujos.v1';
const SENTINELAS = ['SENTINELA', 'Ana Perez', '987.65', 'sentinela-id-1', 'sentinela-id-2', 'nomina-secreta', 'CONCEPTO-SECRETO'];

/** Almacén en memoria: lecturas permitidas; CUALQUIER escritura se cuenta y falla. */
class Mem implements LectorSoloLectura {
  escrituras = 0;
  lecturas: string[] = [];
  falloListado = false;
  falloLectura = new Set<string>();
  constructor(public datos: Record<string, string>) {}
  async getAllKeys() {
    if (this.falloListado) throw new Error('listado');
    return Object.keys(this.datos);
  }
  async getItem(k: string) {
    this.lecturas.push(k);
    if (this.falloLectura.has(k)) throw new Error('lectura');
    return k in this.datos ? this.datos[k] : null;
  }
  async setItem() { this.escrituras++; throw new Error('escritura prohibida'); }
  async removeItem() { this.escrituras++; throw new Error('escritura prohibida'); }
  async multiSet() { this.escrituras++; throw new Error('escritura prohibida'); }
  async multiRemove() { this.escrituras++; throw new Error('escritura prohibida'); }
  async mergeItem() { this.escrituras++; throw new Error('escritura prohibida'); }
  async clear() { this.escrituras++; throw new Error('escritura prohibida'); }
}

const reg = (clave: string, ruta: string, estado: string, extra: Record<string, unknown> = {}, payload: Record<string, unknown> = {}) => {
  const intencionId = `sentinela-id-${clave}`;
  return {
    clave, ruta, recursoId: 'sentinela-id-2', payload: { intencion_id: intencionId, importe: '987.65', cuenta_id: 'nomina-secreta', ...payload },
    textos: { titulo: 'Ana Perez', concepto: 'CONCEPTO-SECRETO' }, intencionId, instante: 1000, vence: 6000, estado, envios: 1, intentos: 1, pregunta: false, mensaje: null,
    ...extra,
  };
};
const j = (x: unknown) => JSON.stringify(x);

const colaVariada = () => j([
  reg('a', 'GASTO', 'EN_PLAZO'), reg('b', 'COBRO_POSICION', 'PENDIENTE_DE_ENVIO'), reg('c', 'PAGO_CUOTA', 'NO_ENVIADA'),
  reg('d', 'INGRESO', 'ENVIADA'), reg('e', 'ABONO', 'CONFIRMADA'), reg('f', 'TRANSFERENCIA', 'RESULTADO_DESCONOCIDO'), reg('g', 'NO_HUBO', 'RECHAZADA'),
  { ruta: 'RUTA_AJENA', clave: 'x', secreto: 'SENTINELA' },
]);

const inv = async (m: Mem) => inventariar(m);
const una = async (clave: string, texto: string | null, falla = false) => {
  const m = new Mem(texto === null ? { [clave]: '' } : { [clave]: texto });
  if (texto === null) delete m.datos[clave];
  if (falla) m.falloLectura.add(clave);
  if (texto === null && !falla) m.datos = { [clave]: '' };
  return (await inv(m)).claves[0];
};

describe('INV-1 · cero escrituras', () => {
  test('inventariar + texto no llama a ninguna operación de escritura y solo lee las claves reconocidas', async () => {
    const m = new Mem({ [K_COLA]: colaVariada(), [K_FIAN]: j([]), [K_ALTA]: '', [K_FLUJ]: '', 'gapto.credencial_dev': 'TOKEN-SECRETO', 'otra.clave': 'x' });
    const antes = JSON.stringify(m.datos);
    textoInventario(await inv(m));
    expect(m.escrituras).toBe(0);
    expect(JSON.stringify(m.datos)).toBe(antes);
    expect(m.lecturas.sort()).toEqual([K_ALTA, K_COLA, K_FIAN, K_FLUJ].sort());
    expect(m.lecturas).not.toContain('gapto.credencial_dev');
  });

  test('con errores de lectura y de listado tampoco escribe', async () => {
    const m = new Mem({ [K_COLA]: '{', [K_FIAN]: 'no json' });
    m.falloLectura.add(K_FIAN);
    await inv(m);
    m.falloListado = true;
    await inv(m);
    expect(m.escrituras).toBe(0);
  });
});

describe('INV-2 · no se filtra contenido', () => {
  test('el texto no contiene identidad, importes, nombres, ids ni payload; solo fichas conocidas', async () => {
    const fian = j([reg('f1', 'FIANZA_R', 'BLOQUEADA', { vence: 1000 }, { importe: '5.00', flujo_origen: 'sentinela-id-1' })]);
    const fluj = j({ version: 1, flujos: [{ flujo_id: 'sentinela-id-1', intencion_id: 'sentinela-id-2', identidad: ID, estado: 'SUSTITUIDO', sustituido_por: 'sentinela-id-2', contenido: { nombre: 'Ana Perez' } }] });
    const alta = j({ version: 2, identidad: ID, flujo: 'sentinela-id-1', categoriaId: 'sentinela-id-2', paso: 'ALTA_OK', alta: { nombre: 'Ana Perez' } });
    const m = new Mem({ [K_COLA]: colaVariada(), [K_FIAN]: fian, [K_FLUJ]: fluj, [K_ALTA]: alta });
    const t = textoInventario(await inv(m));
    for (const s of SENTINELAS) expect(t).not.toContain(s);
    expect(t).not.toContain(ID);
    // solo fichas conocidas: cada línea es una cabecera, un resumen o una línea de banderas.
    const FICHA = /^(INVENTARIO DE SOLO LECTURA DEL ALMACEN \(T-B4INV-01 v0\.1\.0\)|claves_reconocidas=\d+ claves_no_reconocidas=\d+|intencion_5_eur_en_algun_almacen=(si|no)|[A-Z_]+#\d+ prefijo=gapto\.[a-z_0-9.]+ version=v\d estado_particion=[1-6]( [A-Za-z_]+=\d+)*|  flujo_origen=(si|no) sustituido_por=(si|no) i2=(si|no) intencion_5_eur=(si|no)|sin_claves_de_cola_fianzas_ni_alta)$/;
    for (const linea of t.split('\n')) expect(linea).toMatch(FICHA);
  });

  test('el resultado estructurado no lleva cadenas distintas de las fichas', async () => {
    const m = new Mem({ [K_COLA]: colaVariada() });
    const r = JSON.stringify(await inv(m));
    for (const s of SENTINELAS) expect(r).not.toContain(s);
  });
});

describe('INV-3 · clasificación de los estados §2.1 en la partición histórica', () => {
  test('1: clave vacía; 1: clave inexistente (no listada)', async () => {
    expect((await una(K_COLA, null)).estado).toBe(1);
    expect((await inv(new Mem({}))).claves).toEqual([]);
  });
  test('2: lista vacía', async () => expect((await una(K_COLA, '[]')).estado).toBe(2));
  test('3: lista legible, con ajenos conservados y recuentos por estado', async () => {
    const c = await una(K_COLA, colaVariada());
    expect(c.estado).toBe(3);
    expect(c.recuentos).toEqual({ pendiente: 3, enviado: 2, indeterminado: 1, otro: 1, conservado: 1 });
    expect(c.familia).toBe('COLA_AR');
    expect(c.version).toBe('v2');
  });
  test('4: JSON ilegible', async () => expect((await una(K_COLA, '[{"ruta":')).estado).toBe(4));
  test('5: JSON válido que no es lista / no canónico / elemento no objeto', async () => {
    expect((await una(K_COLA, '{"a":1}')).estado).toBe(5);
    expect((await una(K_COLA, '[ ]')).estado).toBe(5);
    expect((await una(K_COLA, '[1,2]')).estado).toBe(5);
  });
  test('6: error de lectura', async () => {
    const c = await una(K_COLA, '[]', true);
    expect(c.estado).toBe(6);
    expect(c.recuentos).toEqual({});
  });
  test('la partición histórica conserva un registro propio no restaurable (estado 3), igual que adoptar()', async () => {
    const c = await una(K_COLA, j([{ ruta: 'GASTO', clave: 'z', estado: 'ESTADO_INVENTADO' }]));
    expect(c.estado).toBe(3);
    expect(c.recuentos.conservado).toBe(1);
  });
});

describe('INV-4 · partición de fianzas (estricta) y registros I2', () => {
  test('un propio con estructura inválida marca el almacén (estado 5)', async () => {
    expect((await una(K_FIAN, j([{ ruta: 'FIANZA_R', clave: 'k', estado: 'ENVIADA' }]))).estado).toBe(5);
  });
  test('clave repetida: estado 5', async () => {
    expect((await una(K_FIAN, j([reg('k', 'FIANZA_R', 'ENVIADA'), reg('k', 'FIANZA_D', 'ENVIADA')]))).estado).toBe(5);
  });
  test('estado 3 con un ajeno conservado y un BLOQUEADA como pendiente', async () => {
    const c = await una(K_FIAN, j([reg('k', 'FIANZA_R', 'BLOQUEADA'), reg('h', 'GASTO', 'ENVIADA')]));
    expect(c.estado).toBe(3);
    expect(c.recuentos).toEqual({ pendiente: 1, enviado: 0, indeterminado: 0, otro: 0, conservado: 1 });
    expect(c.familia).toBe('FIANZAS');
    expect(c.version).toBe('v1');
  });
  test('I2: solo con vence === instante en fianzas', async () => {
    expect((await una(K_FIAN, j([reg('k', 'FIANZA_R', 'PENDIENTE_DE_ENVIO', { vence: 1000 })]))).i2).toBe(true);
    expect((await una(K_FIAN, j([reg('k', 'FIANZA_R', 'PENDIENTE_DE_ENVIO')]))).i2).toBe(false);
    expect((await una(K_COLA, j([reg('k', 'GASTO', 'PENDIENTE_DE_ENVIO', { vence: 1000 })]))).i2).toBe(false);
  });
});

describe('INV-5 · intención de 5 € (solo booleano) y flujo_origen / sustituido_por', () => {
  test.each([['5.00'], ['5'], ['5,00'], [5]])('importe %p es la intención de 5 €', async (v) => {
    expect((await una(K_COLA, j([reg('k', 'GASTO', 'ENVIADA', {}, { importe: v })]))).intencion5).toBe(true);
  });
  test.each([['15.00'], ['50'], ['5.50'], ['0.5']])('importe %p no lo es', async (v) => {
    expect((await una(K_COLA, j([reg('k', 'GASTO', 'ENVIADA', {}, { importe: v })]))).intencion5).toBe(false);
  });
  test('se detecta también en un almacén de estado 5 (lista no canónica)', async () => {
    expect((await una(K_COLA, '[ ' + j(reg('k', 'GASTO', 'ENVIADA', {}, { importe: '5.00' })) + ']')).intencion5).toBe(true);
  });
  test('flujo_origen y sustituido_por en el registro de flujos de alta', async () => {
    const f = (e: Record<string, unknown>) => j({ version: 1, flujos: [{ flujo_id: 'a', intencion_id: 'a', identidad: 'x', estado: 'ACTIVO', contenido: null, ...e }] });
    const sin = await una(K_FLUJ, f({}));
    expect([sin.flujoOrigen, sin.sustituidoPor]).toEqual([false, false]);
    const con = await una(K_FLUJ, f({ flujo_origen: 'b', sustituido_por: 'c', estado: 'SUSTITUIDO' }));
    expect([con.flujoOrigen, con.sustituidoPor]).toEqual([true, true]);
    expect(con.recuentos.SUSTITUIDO).toBe(1);
    expect(con.familia).toBe('FLUJOS_ALTA');
  });
});

describe('INV-6 · flujos de alta recuperable: estados', () => {
  test('flujos: 1, 2, 3, 4, 5, 6', async () => {
    expect((await una(K_FLUJ, null)).estado).toBe(1);
    expect((await una(K_FLUJ, j({ version: 1, flujos: [] }))).estado).toBe(2);
    expect((await una(K_FLUJ, j({ version: 1, flujos: [{ estado: 'ACTIVO' }] }))).estado).toBe(3);
    expect((await una(K_FLUJ, '{"version":')).estado).toBe(4);
    expect((await una(K_FLUJ, j({ version: 9, flujos: [] }))).estado).toBe(5);
    expect((await una(K_FLUJ, '[]', true)).estado).toBe(6);
  });
  test('alta en curso: 1, 3 (con su paso), 4, 5, 6', async () => {
    expect((await una(K_ALTA, null)).estado).toBe(1);
    const c = await una(K_ALTA, j({ version: 2, paso: 'VIV_ENVIADA', identidad: ID }));
    expect([c.estado, c.recuentos.VIV_ENVIADA]).toEqual([3, 1]);
    expect((await una(K_ALTA, '{')).estado).toBe(4);
    expect((await una(K_ALTA, j({ version: 1 }))).estado).toBe(5);
    expect((await una(K_ALTA, '{}', true)).estado).toBe(6);
  });
});

describe('INV-7 · tolerancia a JSON ilegible y a fallos', () => {
  test('ninguna clave ilegible rompe el inventario ni a las demás', async () => {
    const m = new Mem({ [K_COLA]: '\u0000{{{', [K_FIAN]: '[[[', [K_FLUJ]: 'null', [K_ALTA]: '"texto"' });
    const r = await inv(m);
    expect(r.claves.map((c) => c.estado)).toEqual([4, 4, 5, 5]);
    expect(textoInventario(r)).toContain('estado_particion=4');
  });
  test('getAllKeys falla: error de listado, sin lanzar', async () => {
    const m = new Mem({});
    m.falloListado = true;
    const r = await inv(m);
    expect(r.errorListado).toBe(true);
    expect(textoInventario(r)).toContain('no se pudo listar');
  });
  test('claves de la familia con un prefijo desconocido: solo se cuentan, no se leen', async () => {
    const m = new Mem({ 'gapto.cola_ar.v1:viejo': '[]', 'gapto.f06.alta_categoria_vivienda.v1': '{}' });
    const r = await inv(m);
    expect([r.claves.length, r.noReconocidas, m.lecturas.length]).toEqual([0, 2, 0]);
  });
  test('sin claves del dominio', async () => {
    expect(textoInventario(await inv(new Mem({ otra: 'x' })))).toContain('sin_claves_de_cola_fianzas_ni_alta');
  });
  test('varias identidades de la misma familia: ordinales estables sin mostrar la identidad', async () => {
    const m = new Mem({ [`gapto.cola_ar.v2:b`]: '[]', [`gapto.cola_ar.v2:a`]: '[{"x":1}]' });
    const r = await inv(m);
    expect(r.claves.map((c) => [c.ordinal, c.estado])).toEqual([[1, 3], [2, 2]]);
  });
});

describe('INV-8 · entrada de desarrollo', () => {
  const montar = (dev: boolean, m: Mem) => render(
    <SafeAreaProvider initialMetrics={{ frame: { x: 0, y: 0, width: 390, height: 844 }, insets: { top: 0, left: 0, right: 0, bottom: 0 } }}>
      <ProveedorTema><InventarioAlmacenDev dev={dev} lector={m} /></ProveedorTema>
    </SafeAreaProvider>,
  );
  test('fuera de dev no renderiza nada ni lee', async () => {
    const m = new Mem({ [K_COLA]: '[]' });
    const r = montar(false, m);
    expect(r.queryByTestId('inv-abrir')).toBeNull();
    expect(r.queryByTestId('inv-panel')).toBeNull();
    expect(m.lecturas).toEqual([]);
  });
  test('en dev: abre, muestra el texto copiable (selectable) sin escribir y se cierra', async () => {
    const m = new Mem({ [K_COLA]: colaVariada() });
    const r = montar(true, m);
    fireEvent.press(r.getByTestId('inv-abrir'));
    await waitFor(() => expect(r.getByTestId('inv-texto').props.children).toContain('COLA_AR#1'));
    expect(r.getByTestId('inv-texto').props.selectable).toBe(true);
    for (const s of SENTINELAS) expect(String(r.getByTestId('inv-texto').props.children)).not.toContain(s);
    fireEvent.press(r.getByTestId('inv-releer'));
    await waitFor(() => expect(m.lecturas.length).toBeGreaterThanOrEqual(2));
    fireEvent.press(r.getByTestId('inv-cerrar'));
    expect(r.queryByTestId('inv-panel')).toBeNull();
    expect(m.escrituras).toBe(0);
  });
});
