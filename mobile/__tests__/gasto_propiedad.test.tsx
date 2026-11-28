// ============================================================
// GAPTO MOBILE 2027
// Fichero: gasto_propiedad.test.tsx
// Ruta: mobile/__tests__/gasto_propiedad.test.tsx
// Descripción: B3 · Obras y gastos de una propiedad en el cliente (F06-01 B3; R1 v0.9.5 §III.1bis 3–5, 8, 8bis y 8ter; oráculos v0.7 §A.8 y §A.10.6–§A.10.7, parte cliente) contra dobles en memoria:
//   - O9.8 propuesta según la titularidad de la PROPIEDAD (YO 100) aunque la cuenta sea compartida; O9.9 en la fecha del hecho; O9.10 «No lo sé» y «Otro reparto» no envían SEGUN_TITULARIDAD_ACEPTADA; O9.12 sin titularidad nada marcado y envío bloqueado;
//   - O9.14/O9.15 «Te debe su parte: Sí» por defecto con cuenta solo tuya y cotitular persona, y «No»; O9.16 cuenta compartida sin preselección, importe a mano sin valor previo y aportación MANUAL; O9.18 EMPRESA y O9.21 «No lo sé» no ofrecen; O9.20 la mejora histórica no ofrece;
//   - O9.23 confirmación (quién, cuánto, concepto, parte atribuida, «Se creará un derecho de cobro» y la atribución que se persistirá) y `derechos_confirmados` = exactamente lo mostrado; ATRIBUCION_PROPUESTA_DESFASADA vuelve al reparto con la propuesta releída.
// Versión: 0.1.0 (F06 T1-F06 B3 N1)
// Versión: 0.2.0 (F06 T1-F06 B3 ajuste N3 · decisión de Moisés 2026-11-13 «B3 alcance y CAT-VIV» v1.0): cambio DECLARADO de alcance de pantalla: el alta solo ofrece
//   «Reforma o mejora» (MEJORA fijada, sin chips de clase ni categoría/presupuesto). El test C1 de las tres clases pasa a fijar ese alcance; la
//   regla de dominio de las tres clases (faltasDatos) sigue cubierta y la corrección de clase (C-MEJ-03) no cambia.
// Versión: 0.2.1 (F06 T1-F06 B3 ajuste N3 · KO visual iPhone casilla 7): «chips de fecha» en el alta y en la mejora antigua (Hoy por defecto, Ayer, Otra fecha).
// Versión: 0.2.2 (F06 T1-F06 B3 ajuste N3 · HT2-01 · decisión 1 de Moisés del 2026-11-14, F06-00_Decisiones_Moises_2026-11-14_HT2-01_y_Q-29_v1.0):
//   el «No» de «¿Te debe su parte?» no dice «a medias» y se muestra el aviso gprop-aviso-a-medias.
// Versión: 0.3.0 (F06 T2-F06 PAG N1): CAMBIO DE CONTRATO de B3 autorizado por L-02 (no es adaptación de L-06), con los cuatro elementos del
//   precedente Q-29 en cada test marcado «CAMBIO DE CONTRATO (L-02)»: el alta pasa a datos → «¿Quién pagó?» (con la cuenta) → reparto y
//   «¿Queda algo pendiente?» → confirmación; fuera de la cuenta compartida el envío es C-MEJ-01 v2 (`pagos`, `saldos`,
//   `posiciones_confirmadas`) y la deuda por defecto es la propuesta de L-08; la cuenta compartida conserva la vía de B3 (O9.16). El test de
//   HT2-01 (N3) pasa a exigir «¿Quién pagó?» y la AUSENCIA de gprop-aviso-a-medias y del chip «No, no me debe nada (ya está saldado o le
//   invito)». Los tests de dominio de B3 (payloadGastoPropiedad, derechos, faltasReparto) no cambian: siguen fijando la forma de B3.
// Versión: 0.4.0 (F06 T6 · S3 reforma; F09 0.55 §12.107.2 DP-05, A6): el alta es exprés + «Revisar»; los «Continuar» entre datos, «¿Quién pagó?» y reparto desaparecen (los tres bloques están en la misma pantalla con sus testID de contenedor) y el que llevaba a la confirmación pasa a `gprop-revisar`. Mismas aserciones y payloads.
// Versión: 0.5.0 (F06 T6 · tandas 2-3, REG-PASOS A6): la reforma vuelve a tener pasos (Datos → «¿De quién es?» → Revisar): el recorrido pulsa `gprop-continuar` tras los datos (helper `datosMejora` y C1). Mismas aserciones y payloads.
// Versión: 0.6.0 (F06 T6 · cola del 27-11, 8b): «Cancelar» de la reforma o mejora y de la mejora antigua pregunta «¿Descartar cambios?» solo si hay datos; el reparto propuesto por el servidor no cuenta como cambio.
// Versión: 0.7.0 (F06 UXF N3 D3–D5, CONTRATO_N3_D3_D5_v0.4 (d3d0d3cf…2a5a) + ADENDA_CONTRATO_N3_v0.4-A (fcdba7cd…d61b) §7.5; rama t6-n3-d3d5, sin integrar): se AÑADE el oráculo de wire del par de la deuda propuesta (gprop-deuda, variante visual `segmento` de N3): alternancia no → sí → no y sí final, con `saldos` y `posiciones_confirmadas` emitidos. Solo usa `testID` que N3 no cambia: los mismos bytes se ejecutan sobre B y sobre la punta. Sin cambios en los tests existentes.
// ============================================================

import './tiempos_rn';
import { act, fireEvent, render, screen, waitFor } from '@testing-library/react-native';
import React from 'react';
import { SafeAreaProvider } from 'react-native-safe-area-context';

import type { ClienteApi, Respuesta } from '../src/api/cliente';
import type { ClientePatrimonioB3, PayloadGastoPropiedad, PayloadGastoPropiedadV2, PropuestaGasto } from '../src/api/patrimonio_b3';
import type { VistaPropiedad } from '../src/api/propiedades';
import {
  alCambiarPropuesta, borradorInicial, BorradorGastoPropiedad, derechos, faltasDatos, faltasReparto, payloadGastoPropiedad, payloadMejoraHistorica,
  repartirImporte, repartoInicial, TEXTO_SE_CREA_DERECHO, textoPropuesta,
} from '../src/domain/gasto_propiedad';
import { GastoPropiedadScreen, MejoraHistoricaScreen } from '../src/screens/GastoPropiedadScreen';
import { ProveedorTema } from '../src/theme/tema';
import { salirConCambios, salirSinCambios } from './descartar_8b';

const YO = 'f0000000-0000-4000-8000-0000000000ff';
const ANA = 'a0000000-0000-4000-8000-0000000000a1';
const C1 = 'c0000000-0000-4000-8000-0000000000c1';
const C2 = 'c0000000-0000-4000-8000-0000000000c2';
const CAT = 'ca000000-0000-4000-8000-0000000000ca';
const AHORA = () => new Date(2026, 9, 10, 10);
const HOY = '2026-10-10';
const ok = <T,>(datos: T) => ({ tipo: 'OK', datos }) as Respuesta<T>;

const prop = (o: Partial<PropuestaGasto> & { naturaleza?: 'PERSONA' | 'EMPRESA'; soloMia?: boolean | null } = {}): PropuestaGasto => ({
  fecha: HOY, propiedad_id: 'p1', nombre: 'Piso Ejemplo', titularidad_disponible: true,
  partes: [
    { actor_id: ANA, porcentaje: '50.0000', yo: false, tercero_id: 't-ana', nombre: 'Ana', naturaleza: o.naturaleza ?? 'PERSONA' },
    { actor_id: YO, porcentaje: '50.0000', yo: true, tercero_id: null, nombre: null, naturaleza: null },
  ],
  cuenta: o.soloMia === null ? null : { cuenta_id: C1, solo_mia: o.soloMia ?? true, compartida_con: o.soloMia === false ? [ANA] : [] },
  ...o,
});

function vista(): VistaPropiedad {
  return {
    id: 'p1', nombre: 'Piso Ejemplo', enabled: true, row_version: 3, tipo_propiedad: 'VIVIENDA', fecha_adquisicion: '2026-03-20', superficie_m2: null,
    superficie_construida_m2: null, habitaciones: null, banos: null, tiene_garaje: null, tiene_trastero: null, referencia_catastral: null,
    incluir_en_rentabilidad: true, notas: null, fecha_consulta: HOY,
    titularidad: { modo: 'COMPARTIDA', desde: '2026-03-20', partes: [
      { actor_id: YO, yo: true, tercero_id: null, nombre: null, porcentaje: '50.0000' },
      { actor_id: ANA, yo: false, tercero_id: 't-ana', nombre: 'Ana', porcentaje: '50.0000' }] },
    cambio_programado: null, valor_estimado: null, referencia_fiscal: null, valor_compra: null, cuota_segun_titularidad: null, valoraciones: [],
  } as VistaPropiedad;
}

const borrador = (o: Partial<BorradorGastoPropiedad> = {}): BorradorGastoPropiedad => ({ ...borradorInicial(HOY), clase: 'MEJORA', importe: '300', cuentaId: C1, ...o });

// ------------------------------------------------------------------ dominio
test('O9.8: propiedad SOLO_MIA pagada con cuenta compartida → propuesta YO 100; la cuenta no entra en la propuesta', () => {
  const q: PropuestaGasto = { ...prop({ soloMia: false }), partes: [{ actor_id: YO, porcentaje: '100.0000', yo: true, tercero_id: null, nombre: null, naturaleza: null }] };
  const b = alCambiarPropuesta(borrador(), q, q.partes);
  expect(b.reparto).toEqual({ modo: 'TITULARIDAD' });
  const p = payloadGastoPropiedad('i1', 'p1', b, q, q.partes, derechos(b, q, q.partes, 'x'));
  expect(p.atribucion).toEqual({ modo: 'SEGUN_TITULARIDAD_ACEPTADA', propuesta_vista: { criterio: 'TITULARIDAD_EN_FECHA_HECHO', fecha_referencia: HOY,
    partes: [{ actor_id: YO, porcentaje: '100.0000' }] } });
  expect(JSON.stringify(p.atribucion)).not.toContain(C1);
  expect(p.deuda).toEqual([]);
  expect(p.derechos_confirmados).toEqual([]);
});

test('O9.9: la propuesta y la fecha de referencia son las de la FECHA DEL HECHO', () => {
  const q = prop({ fecha: '2026-05-15' });
  const b = alCambiarPropuesta(borrador({ fecha: '2026-05-15' }), q, q.partes);
  const p = payloadGastoPropiedad('i1', 'p1', b, q, q.partes, []);
  expect(p.fecha_hecho).toBe('2026-05-15');
  expect(p.atribucion).toEqual(expect.objectContaining({ propuesta_vista: expect.objectContaining({ fecha_referencia: '2026-05-15' }) }));
  expect(textoPropuesta('Piso Ejemplo', q)).toBe('Según la titularidad de Piso Ejemplo el 15 may 2026: tú 50 %, Ana 50 %');
});

test('O9.10: con «No lo sé» o «Otro reparto» nunca se envía SEGUN_TITULARIDAD_ACEPTADA', () => {
  const q = prop();
  const nolose = payloadGastoPropiedad('i', 'p1', borrador({ reparto: { modo: 'NO_LO_SE' } }), q, q.partes, []);
  expect(nolose.atribucion).toEqual({ modo: 'NO_LO_SE' });
  expect(nolose.deuda).toEqual([]);
  const manual = payloadGastoPropiedad('i', 'p1', borrador({ reparto: { modo: 'MANUAL', partes: { [YO]: '70', [ANA]: '30' } } }), q, q.partes, []);
  expect(manual.atribucion).toEqual({ modo: 'MANUAL', partes: [{ actor_id: YO, porcentaje: '70' }, { actor_id: ANA, porcentaje: '30' }] });
});

test('O9.12: sin titularidad en la fecha no se marca nada (nunca YO 100) y falta elegir', () => {
  const q = { ...prop(), titularidad_disponible: false, partes: [] };
  expect(repartoInicial(q)).toBeNull();
  const b = alCambiarPropuesta(borrador(), q, []);
  expect(b.reparto).toBeNull();
  expect(faltasReparto(b, q, [])).toEqual(['elegir de quién es el gasto']);
});

test('O9.14 / O9.15: Sí por defecto (cuenta solo tuya, persona) con el importe de su parte; «No» lo quita', () => {
  const q = prop();
  const b = alCambiarPropuesta(borrador(), q, q.partes);
  expect(b.deuda[ANA]).toEqual({ me_debe: 'SI', importe: '' });
  const d = derechos(b, q, q.partes, 'Cocina · Piso Ejemplo');
  expect(d).toEqual([{ actor_id: ANA, nombre: 'Ana', importe: '150.00', parte: '150.00', porcentaje: '50.0000', concepto: 'Cocina · Piso Ejemplo' }]);
  const p = payloadGastoPropiedad('i', 'p1', b, q, q.partes, d);
  expect(p.deuda).toEqual([{ actor_id: ANA, me_debe: 'SI' }]);
  expect(p.derechos_confirmados).toEqual([{ actor_id: ANA, importe: '150.00' }]);
  expect(p.aportacion_indicada).toBeNull();
  const no = { ...b, deudaTocada: true, deuda: { [ANA]: { me_debe: 'NO' as const, importe: '' } } };
  const pn = payloadGastoPropiedad('i', 'p1', no, q, q.partes, derechos(no, q, q.partes, 'x'));
  expect(pn.deuda).toEqual([{ actor_id: ANA, me_debe: 'NO' }]);
  expect(pn.derechos_confirmados).toEqual([]);
});

test('O9.16: cuenta compartida → sin preselección, importe sin valor previo y aportación MANUAL', () => {
  const q = prop({ soloMia: false });
  const b = alCambiarPropuesta(borrador(), q, q.partes);
  expect(b.deuda[ANA]).toEqual({ me_debe: null, importe: '' });
  expect(faltasReparto(b, q, q.partes)).toEqual(['elegir si Ana te debe su parte']);
  const si = { ...b, deudaTocada: true, deuda: { [ANA]: { me_debe: 'SI' as const, importe: '' } } };
  expect(faltasReparto(si, q, q.partes)).toEqual(['cuánto te debe Ana (como mucho su parte)']);
  const mas = { ...si, deuda: { [ANA]: { me_debe: 'SI' as const, importe: '150,01' } } };
  expect(faltasReparto(mas, q, q.partes)).toHaveLength(1);
  const bien = { ...si, deuda: { [ANA]: { me_debe: 'SI' as const, importe: '120' } } };
  expect(faltasReparto(bien, q, q.partes)).toEqual([]);
  const p = payloadGastoPropiedad('i', 'p1', bien, q, q.partes, derechos(bien, q, q.partes, 'x'));
  expect(p.aportacion_indicada).toBe('MANUAL');
  expect(p.derechos_confirmados).toEqual([{ actor_id: ANA, importe: '120.00' }]);
});

test('O9.18 / O9.21: EMPRESA y «No lo sé» no ofrecen «Te debe su parte»', () => {
  const qe = prop({ naturaleza: 'EMPRESA' });
  const be = alCambiarPropuesta(borrador(), qe, qe.partes);
  expect(be.deuda).toEqual({});
  const pe = payloadGastoPropiedad('i', 'p1', be, qe, qe.partes, derechos(be, qe, qe.partes, 'x'));
  expect(pe.deuda).toEqual([{ actor_id: ANA, me_debe: 'NO' }]);
  expect(pe.derechos_confirmados).toEqual([]);
  const q = prop();
  const bn = borrador({ reparto: { modo: 'NO_LO_SE' }, repartoTocado: true });
  expect(derechos(bn, q, q.partes, 'x')).toEqual([]);
});

test('O9.20: la mejora histórica no lleva deuda ni derechos', () => {
  const q = prop();
  const p = payloadMejoraHistorica('i', 3, 'Reforma integral', '12000', '2019-03-14', { modo: 'TITULARIDAD' }, q);
  expect(p).not.toHaveProperty('deuda');
  expect(p).not.toHaveProperty('derechos_confirmados');
  expect(p.importe).toBe('12000.00');
});

test('§1.2: reparto HALF_EVEN con residuo determinista (suma = total)', () => {
  expect(repartirImporte('100.00', [{ actor_id: 'a', porcentaje: '33.3333' }, { actor_id: 'b', porcentaje: '33.3333' }, { actor_id: 'c', porcentaje: '33.3334' }]))
    .toEqual({ a: '33.33', b: '33.33', c: '33.34' });
  expect(repartirImporte('0.05', [{ actor_id: 'a', porcentaje: '50' }, { actor_id: 'b', porcentaje: '50' }])).toEqual({ a: '0.03', b: '0.02' });
});

test('clase: sin valor por defecto; Mejora sin categoría ni presupuesto y las otras dos los exigen', () => {
  expect(faltasDatos({ ...borradorInicial(HOY), importe: '1', cuentaId: C1 })).toEqual(['la clase del gasto']);
  expect(faltasDatos(borrador({ clase: 'REPARACION' }))).toEqual(['la categoría', 'si cuenta para el presupuesto']);
  const p = payloadGastoPropiedad('i', 'p1', borrador({ clase: 'MEJORA', categoriaId: CAT, presupuestable: true }), prop(), prop().partes, []);
  expect(p.categoria_id).toBeNull();
  expect(p.presupuestable).toBeNull();
});

// ------------------------------------------------------------------ pantallas
const METRICAS = { frame: { x: 0, y: 0, width: 393, height: 852 }, insets: { top: 59, left: 0, right: 0, bottom: 34 } };
let n = 0;
const nuevoId = () => `00000000-0000-4000-8000-${String(++n).padStart(12, '0')}`;
beforeEach(() => { n = 0; });
const pulsar = async (id: string) => act(async () => fireEvent.press(screen.getByTestId(id)));
const escribir = async (id: string, t: string) => act(async () => fireEvent.changeText(screen.getByTestId(id), t));
const marcado = (id: string) => !!screen.getByTestId(id).props.accessibilityState?.checked;
const cliente = () => ({
  cuentasElegibles: jest.fn(async () => ok({ operacion: 'GASTO', cuentas: [{ cuenta_id: C1, nombre: 'Cuenta Nómina', moneda: 'EUR' }, { cuenta_id: C2, nombre: 'Cuenta Común', moneda: 'EUR' }] })),
  arbolCategorias: jest.fn(async () => ok({ categorias: [{ id: CAT, nombre: 'Reparaciones', parent_id: null, enabled: true, ambito: 'GASTO', capturable: true, magnitudes: [], motivo_no_capturable: null, orden: 0, icon_key: null }] })),
}) as unknown as ClienteApi;

function patrimonio(q: (fecha: string, cuenta?: string | null) => PropuestaGasto, registrar?: jest.Mock) {
  return {
    propuestaGasto: jest.fn(async (_id: string, fecha: string, cuenta?: string | null) => ok(q(fecha, cuenta))),
    registrarGastoPropiedad: registrar ?? jest.fn(async (p: PayloadGastoPropiedad) => ok({ hecho_id: p.intencion_id, idempotente: false, tipo_hecho: 'MEJORA_PATRIMONIAL', clase: p.clase,
      importe: p.importe, estado_atribucion: 'COMPLETA', atribuciones: [], posiciones: [], intencion_correccion_id: 'x' })),
    mejoraHistorica: jest.fn(async () => ok({})),
    listarGastos: jest.fn(), leerGasto: jest.fn(), impactoCorreccion: jest.fn(), corregirClase: jest.fn(),
  } as unknown as ClientePatrimonioB3 & Record<string, jest.Mock>;
}

async function montar(pat: ClientePatrimonioB3) {
  render(
    <SafeAreaProvider initialMetrics={METRICAS}>
      <ProveedorTema forzar="light">
        <GastoPropiedadScreen cliente={cliente()} patrimonio={pat} vista={vista()} nuevoId={nuevoId} ahora={AHORA} onCerrar={jest.fn()} />
      </ProveedorTema>
    </SafeAreaProvider>,
  );
  await act(async () => { await new Promise((r) => setTimeout(r, 0)); });
}

/** PAG: datos → «¿Quién pagó?» (por defecto en estos tests «Yo, todo» o la opción indicada, con la cuenta) → reparto. */
async function datosMejora(opcion = 'yo', cuenta: string | null = C1) {
  await escribir('gprop-importe', '300');
  // F06 T6 · S3: sin «Continuar» entre bloques (exprés en una pantalla)
  await pulsar(`gprop-pago-${opcion}`);
  if (cuenta) await pulsar(`gprop-cuenta-${cuenta}`);
  await pulsar('gprop-continuar'); // tandas 2-3 (REG-PASOS A6): Datos → «¿De quién es?» (reparto y lo pendiente)
}

// CAMBIO DE CONTRATO (L-02) · (1) antes: la cuenta se elegía en los datos y «Continuar» llevaba al reparto; ahora la cuenta se elige en
// «¿Quién pagó?» (solo si pagas tú) y «Continuar» lleva a ese paso. (2) Se conserva: solo «Reforma o mejora», sin chips de clase,
// categoría ni presupuesto. (3) Discriminante: este test (gprop-paso-pago) y MC-PAG-11. (4) Autorización: L-02 (decisiones lote 34 d593a15d…).
test('C1 (ajuste N3, decisión 2026-11-13): el alta solo ofrece «Reforma o mejora»; sin Reparación, Gasto corriente, categoría ni presupuesto', async () => {
  await montar(patrimonio(() => prop()));
  expect(screen.getByText('Reforma o mejora (aumenta el valor)')).toBeTruthy();
  for (const k of ['MEJORA', 'REPARACION', 'GASTO_CORRIENTE']) expect(screen.queryByTestId(`gprop-clase-${k}`)).toBeNull();
  expect(screen.queryByTestId('gprop-sin-clase')).toBeNull();
  expect(screen.queryByTestId(`gprop-categoria-${CAT}`)).toBeNull();
  expect(screen.queryByTestId('gprop-presupuestable-si')).toBeNull();
  expect(screen.getByTestId('gprop-nota-registrar-gasto')).toBeTruthy();
  await escribir('gprop-importe', '300');
  expect(screen.queryByTestId(`gprop-cuenta-${C1}`)).toBeNull();          // PAG: la cuenta ya no está en los datos
  // F06 T6 · S3: en el exprés aún faltan quién pagó y el reparto; lo que se comprueba es que la clase no falta (va fijada a MEJORA).
  expect(String(screen.getByTestId('gprop-faltas').props.children)).not.toMatch(/clase/);
  // F06 T6 · S3: sin «Continuar» entre bloques (exprés en una pantalla)
  expect(screen.getByTestId('gprop-paso-pago')).toBeTruthy();
  await pulsar('gprop-pago-yo');
  await pulsar(`gprop-cuenta-${C1}`);
  await pulsar('gprop-continuar'); // tandas 2-3: Datos → «¿De quién es?»
  expect(screen.getByTestId('gprop-paso-reparto')).toBeTruthy();
});

// CAMBIO DE CONTRATO (L-02) · (1) antes: «Sí» por defecto en gprop-debe-* y envío `deuda` + `derechos_confirmados` (forma de B3); ahora, con
// «Yo, todo», la deuda propuesta (L-08) gprop-deuda-* está preseleccionada y el envío es v2: `pagos` (YO, cuenta, total), `saldos` (ME_DEBE
// por su parte) y `posiciones_confirmadas` = lo mostrado. (2) Se conserva: reparto marcado según la titularidad en la fecha del hecho,
// confirmación visible antes de registrar y nada se envía sin ella; la forma de B3 sigue en O9.16 y en los tests de dominio. (3)
// Discriminantes: este test, O-PAG-01/06/21 (servidor), MC-PAG-11 y MC-PAG-10. (4) Autorización: L-02 y L-08 (d593a15d…).
test('O9.14 + O9.23: reparto marcado, «Sí» por defecto, confirmación visible y derechos_confirmados = lo mostrado', async () => {
  const pat = patrimonio(() => prop());
  await montar(pat);
  await datosMejora();
  expect(pat.propuestaGasto).toHaveBeenLastCalledWith('p1', HOY, C1);           // fecha del HECHO y la cuenta elegida
  expect(marcado('gprop-rep-titularidad')).toBe(true);
  expect(screen.getByTestId('gprop-rep-titularidad').props.accessibilityLabel).toBe('Según la titularidad de Piso Ejemplo el 10 oct 2026: tú 50 %, Ana 50 %');
  expect(marcado(`gprop-deuda-${ANA}-si`)).toBe(true);
  expect(screen.getByTestId(`gprop-deuda-${ANA}-texto`).props.children).toBe('Ana te debe 150,00 €');
  await pulsar('gprop-revisar'); // F06 T6 · S3: exprés → «Revisar»
  expect(screen.getByTestId(`gprop-conf-${ANA}-posicion`).props.children).toBe('Ana te debe 150,00 €');
  expect(screen.getByTestId(`gprop-conf-${ANA}-parte`).props.children).toBe('Su parte: 150,00 €');
  expect(screen.getByTestId(`gprop-atr-${ANA}`)).toBeTruthy();
  await pulsar('gprop-guardar');
  const body = (pat.registrarGastoPropiedad as jest.Mock).mock.calls[0][0] as PayloadGastoPropiedadV2;
  expect(body.pagos).toEqual([{ pagador: 'YO', cuenta_id: C1, importe: '300.00' }]);
  expect(body.saldos).toEqual([{ actor_id: ANA, sentido: 'ME_DEBE', importe: '150.00' }]);
  expect(body.posiciones_confirmadas).toEqual([{ actor_id: ANA, tipo: 'DERECHO_COBRO', importe: '150.00' }]);
  expect(body).not.toHaveProperty('derechos_confirmados');
  expect(body).not.toHaveProperty('cuenta_id');
  expect(body.atribucion.modo).toBe('SEGUN_TITULARIDAD_ACEPTADA');
  expect(screen.getByTestId('gprop-hecho')).toBeTruthy();
});

// CAMBIO DE CONTRATO (L-02) · (1) antes: «No» enviaba `deuda` NO y `derechos_confirmados` vacío; ahora desmarcar la deuda propuesta envía
// `saldos` NADA y `posiciones_confirmadas` vacío, y la confirmación dice «No queda nada pendiente». (2) Se conserva: desmarcar quita la
// posición de la confirmación y del envío (INV-04). (3) Discriminantes: este test, O-PAG-20 (servidor). (4) Autorización: L-02 y L-08.
test('O9.15 + O9.23: si cambia a «No», el derecho desaparece de la confirmación y del envío', async () => {
  const pat = patrimonio(() => prop());
  await montar(pat);
  await datosMejora();
  await pulsar(`gprop-deuda-${ANA}-no`);
  await pulsar('gprop-revisar'); // F06 T6 · S3: exprés → «Revisar»
  expect(screen.getByTestId(`gprop-conf-${ANA}-posicion`).props.children).toBe('No queda nada pendiente');
  expect(screen.queryByText(TEXTO_SE_CREA_DERECHO)).toBeNull();
  await pulsar('gprop-guardar');
  const body = (pat.registrarGastoPropiedad as jest.Mock).mock.calls[0][0] as PayloadGastoPropiedadV2;
  expect(body.posiciones_confirmadas).toEqual([]);
  expect(body.saldos).toEqual([{ actor_id: ANA, sentido: 'NADA' }]);
});

// CAMBIO DE CONTRATO (L-02) · (1) antes: la cuenta compartida se elegía en los datos; ahora se elige «Desde una cuenta compartida» en
// «¿Quién pagó?». (2) Se conserva TODO lo demás de O9.16: vía de B3, nada marcado, importe a mano y aportación MANUAL. (3) Discriminantes:
// este test, O-PAG-17 (servidor). (4) Autorización: L-02 (§1.1.9: la cuenta compartida sigue la vía de B3).
test('O9.16: cuenta compartida → nada marcado, el envío exige elegir y el importe se teclea', async () => {
  const pat = patrimonio(() => prop({ soloMia: false }));
  await montar(pat);
  await datosMejora('compartida');
  expect(marcado(`gprop-debe-${ANA}-si`) || marcado(`gprop-debe-${ANA}-no`)).toBe(false);
  expect(screen.getByTestId('gprop-faltas').props.children).toContain('elegir si Ana te debe su parte');
  await pulsar(`gprop-debe-${ANA}-si`);
  expect(screen.getByTestId(`gprop-debe-${ANA}-importe`).props.value).toBe('');
  await escribir(`gprop-debe-${ANA}-importe`, '120');
  await pulsar('gprop-revisar'); // F06 T6 · S3: exprés → «Revisar»
  await pulsar('gprop-guardar');
  const body = (pat.registrarGastoPropiedad as jest.Mock).mock.calls[0][0] as PayloadGastoPropiedad;
  expect(body.aportacion_indicada).toBe('MANUAL');
  expect(body.derechos_confirmados).toEqual([{ actor_id: ANA, importe: '120.00' }]);
  expect(body.cuenta_id).toBe(C1);
});

// CAMBIO DE CONTRATO (L-02) · (1) antes: comprobaba la ausencia de gprop-debe-*; ahora la de la deuda propuesta gprop-deuda-*. (2) Se
// conserva: frente a una EMPRESA no se ofrece deuda y se explica (gprop-no-debe-*). (3) Discriminantes: este test, O-PAG-08 (servidor).
// (4) Autorización: L-02 (§1.1.9, Q-PAG-05).
test('O9.18: cotitular EMPRESA → «Te debe su parte» no se ofrece', async () => {
  await montar(patrimonio(() => prop({ naturaleza: 'EMPRESA' })));
  await datosMejora();
  expect(screen.queryByTestId(`gprop-deuda-${ANA}`)).toBeNull();
  expect(screen.queryByTestId(`gprop-debe-${ANA}`)).toBeNull();
  expect(screen.getByTestId(`gprop-no-debe-${ANA}`)).toBeTruthy();
});

// CAMBIO DE CONTRATO (L-02) · (1) antes: con «No lo sé» desaparecía gprop-debe-*; ahora no hay deuda propuesta (gprop-deuda-*) y se explica
// (gprop-deuda-no-lo-se). (2) Se conserva: sin titularidad nada marcado y el envío exige elegir. (3) Discriminantes: este test, O-PAG-05.
// (4) Autorización: L-02 (§1.1.9, Q-PAG-09).
test('O9.12 / O9.21: sin titularidad nada marcado y bloqueado; con «No lo sé» no se ofrece la deuda', async () => {
  const pat = patrimonio(() => ({ ...prop(), titularidad_disponible: false, partes: [] }));
  await montar(pat);
  await datosMejora();
  expect(screen.queryByTestId('gprop-rep-titularidad')).toBeNull();
  expect(screen.getByTestId('gprop-rep-sin-titularidad')).toBeTruthy();
  expect(screen.getByTestId('gprop-faltas').props.children).toContain('elegir de quién es el gasto');
  await pulsar('gprop-rep-no-lo-se');
  expect(screen.queryByTestId(`gprop-deuda-${ANA}`)).toBeNull();
  expect(screen.getByTestId('gprop-deuda-no-lo-se')).toBeTruthy();
  expect(screen.queryByTestId('gprop-faltas')).toBeNull();
});

// CAMBIO DE CONTRATO (L-02) · (1) solo el recorrido hasta el reparto (paso «¿Quién pagó?» antes) y el tipo del cuerpo (v2). (2) Se conserva:
// vuelve al reparto con la propuesta releída y otra intención. (3) Discriminante: este test. (4) Autorización: L-02.
test('ATRIBUCION_PROPUESTA_DESFASADA: vuelve al reparto con la propuesta releída y otra intención', async () => {
  const registrar = jest.fn(async () => ({ tipo: 'RECHAZADO', codigo: 'ATRIBUCION_PROPUESTA_DESFASADA', mensaje: '' }));
  const pat = patrimonio(() => prop(), registrar as unknown as jest.Mock);
  await montar(pat);
  await datosMejora();
  await pulsar('gprop-revisar'); // F06 T6 · S3: exprés → «Revisar»
  const llamadas = (pat.propuestaGasto as jest.Mock).mock.calls.length;
  await pulsar('gprop-guardar');
  expect(screen.getByTestId('gprop-paso-reparto')).toBeTruthy();
  expect(screen.getByTestId('gprop-rep-aviso')).toBeTruthy();
  expect((pat.propuestaGasto as jest.Mock).mock.calls.length).toBeGreaterThan(llamadas);
  await pulsar('gprop-revisar'); // F06 T6 · S3: exprés → «Revisar»
  await pulsar('gprop-guardar');
  const [a, b] = registrar.mock.calls.map((c: any[]) => (c[0] as PayloadGastoPropiedadV2).intencion_id);
  expect(a).not.toBe(b);
});

test('O9.20 (pantalla): la mejora histórica no ofrece «Te debe su parte»', async () => {
  const pat = patrimonio(() => prop());
  render(
    <SafeAreaProvider initialMetrics={METRICAS}>
      <ProveedorTema forzar="light">
        <MejoraHistoricaScreen patrimonio={pat} vista={vista()} nuevoId={nuevoId} ahora={AHORA} onCerrar={jest.fn()} />
      </ProveedorTema>
    </SafeAreaProvider>,
  );
  await act(async () => { await new Promise((r) => setTimeout(r, 0)); });
  expect(screen.getByTestId('mh-sin-pago')).toBeTruthy();
  expect(screen.queryByText(/te debe/i)).toBeNull();
  expect(marcado('mh-rep-titularidad')).toBe(true);
});

test('chips de fecha: alta de reforma con «Hoy · Ayer · Otra fecha», Hoy por defecto y sin campo hasta «Otra fecha»', async () => {
  const pat = patrimonio(() => prop());
  await montar(pat);
  expect(marcado('gprop-fecha-hoy')).toBe(true);
  expect(marcado('gprop-fecha-ayer')).toBe(false);
  expect(marcado('gprop-fecha-otra')).toBe(false);
  expect(screen.queryByTestId('gprop-fecha')).toBeNull();
  expect(pat.propuestaGasto).toHaveBeenLastCalledWith('p1', '2026-10-10', null);
  await pulsar('gprop-fecha-ayer');
  expect(marcado('gprop-fecha-ayer')).toBe(true);
  expect(pat.propuestaGasto).toHaveBeenLastCalledWith('p1', '2026-10-09', null);
  await pulsar('gprop-fecha-otra');
  expect(screen.getByTestId('gprop-fecha').props.value).toBe('09/10/2026');
  await escribir('gprop-fecha', '01/10/2026');
  expect(pat.propuestaGasto).toHaveBeenLastCalledWith('p1', '2026-10-01', null);
  await pulsar('gprop-fecha-hoy');
  expect(screen.queryByTestId('gprop-fecha')).toBeNull();
  expect(pat.propuestaGasto).toHaveBeenLastCalledWith('p1', '2026-10-10', null);
});

test('chips de fecha: la mejora antigua también ofrece «Hoy · Ayer · Otra fecha»', async () => {
  const pat = patrimonio(() => prop());
  render(
    <SafeAreaProvider initialMetrics={METRICAS}>
      <ProveedorTema forzar="light">
        <MejoraHistoricaScreen patrimonio={pat} vista={vista()} nuevoId={nuevoId} ahora={AHORA} onCerrar={jest.fn()} />
      </ProveedorTema>
    </SafeAreaProvider>,
  );
  await act(async () => { await new Promise((r) => setTimeout(r, 0)); });
  expect(marcado('mh-fecha-hoy')).toBe(true);
  await pulsar('mh-fecha-ayer');
  expect(pat.propuestaGasto).toHaveBeenLastCalledWith('p1', '2026-10-09');
  await pulsar('mh-fecha-otra');
  expect(screen.getByTestId('mh-fecha')).toBeTruthy();
});
// CAMBIO DE CONTRATO (L-02: «El paso "¿Quién pagó?" sustituye al aviso N3 de "pagado a medias" del tren 1») · (1) antes: se exigía el aviso
// gprop-aviso-a-medias y el chip «No, no me debe nada (ya está saldado o le invito)»; ahora se exige «¿Quién pagó?» con «Cada uno su parte» y
// la AUSENCIA del aviso y del chip, en el mismo cambio (sin estado intermedio). (2) Se conserva: el «No» nunca dice «a medias». (3)
// Discriminantes: este test y MC-PAG-09. (4) Autorización: L-02 (d593a15d…) y HT2-01 (6ba8afd3…).
test('HT2-01 sustituido por PAG: «¿Quién pagó?» ofrece «Cada uno su parte» y no queda ni el aviso N3 ni el chip antiguo', async () => {
  await montar(patrimonio(() => prop()));
  await escribir('gprop-importe', '300');
  // F06 T6 · S3: sin «Continuar» entre bloques (exprés en una pantalla)
  expect(screen.getByTestId('gprop-pago-cada-uno')).toBeTruthy();
  await pulsar('gprop-pago-yo');
  await pulsar(`gprop-cuenta-${C1}`);
  // F06 T6 · S3: sin «Continuar» entre bloques (exprés en una pantalla)
  expect(screen.queryByTestId('gprop-aviso-a-medias')).toBeNull();
  expect(screen.queryByText('No, no me debe nada (ya está saldado o le invito)')).toBeNull();
  expect(screen.queryByText(/lo pagamos a medias/)).toBeNull();
});

// ------------------------------------------------------------------ 8b (cola del 27-11): «¿Descartar cambios?»
function montarConCierre(pat: ClientePatrimonioB3, historica = false) {
  const onCerrar = jest.fn();
  render(
    <SafeAreaProvider initialMetrics={METRICAS}>
      <ProveedorTema forzar="light">
        {historica ? <MejoraHistoricaScreen patrimonio={pat} vista={vista()} nuevoId={nuevoId} ahora={AHORA} onCerrar={onCerrar} />
          : <GastoPropiedadScreen cliente={cliente()} patrimonio={pat} vista={vista()} nuevoId={nuevoId} ahora={AHORA} onCerrar={onCerrar} />}
      </ProveedorTema>
    </SafeAreaProvider>,
  );
  return onCerrar;
}

test('8b: reforma o mejora sin datos (con la propuesta de reparto ya cargada) se cierra sin preguntar', async () => {
  const onCerrar = montarConCierre(patrimonio(() => prop()));
  await act(async () => { await new Promise((r) => setTimeout(r, 0)); });
  await salirSinCambios('gprop-cancelar', onCerrar, false);
});

test('8b: reforma o mejora con el importe escrito pregunta antes de salir', async () => {
  const onCerrar = montarConCierre(patrimonio(() => prop()));
  await act(async () => { await new Promise((r) => setTimeout(r, 0)); });
  await escribir('gprop-importe', '300');
  await salirConCambios('gprop-cancelar', onCerrar, false, 'gprop-expres');
});

test('8b: mejora antigua: sin datos cierra; con la descripción escrita pregunta', async () => {
  let onCerrar = montarConCierre(patrimonio(() => prop()), true);
  await act(async () => { await new Promise((r) => setTimeout(r, 0)); });
  await salirSinCambios('mh-cancelar', onCerrar, false);
  screen.unmount();
  onCerrar = montarConCierre(patrimonio(() => prop()), true);
  await act(async () => { await new Promise((r) => setTimeout(r, 0)); });
  await escribir('mh-descripcion', 'Reforma integral');
  await salirConCambios('mh-cancelar', onCerrar, false, 'mejora-historica');
});

// ==================================================================
// N3 §7.5 · wire del par gprop-deuda (solo cambia su aspecto; `marcada`, `cambiarDeudaPag` y `deudasTocadas` sin cambios)
// ==================================================================
test('N3 §7.5 · gprop-deuda: alternancia sí (propuesta) → no → sí; una sola marcada y se envía la ÚLTIMA', async () => {
  const pat = patrimonio(() => prop());
  await montar(pat);
  await datosMejora();
  expect([marcado(`gprop-deuda-${ANA}-si`), marcado(`gprop-deuda-${ANA}-no`)]).toEqual([true, false]);
  await pulsar(`gprop-deuda-${ANA}-no`);
  expect([marcado(`gprop-deuda-${ANA}-si`), marcado(`gprop-deuda-${ANA}-no`)]).toEqual([false, true]);
  await pulsar(`gprop-deuda-${ANA}-si`);
  expect([marcado(`gprop-deuda-${ANA}-si`), marcado(`gprop-deuda-${ANA}-no`)]).toEqual([true, false]);
  await pulsar('gprop-revisar');
  expect(screen.getByTestId(`gprop-conf-${ANA}-posicion`).props.children).toBe('Ana te debe 150,00 €');
  await pulsar('gprop-guardar');
  expect((pat.registrarGastoPropiedad as jest.Mock).mock.calls).toHaveLength(1);
  const body = (pat.registrarGastoPropiedad as jest.Mock).mock.calls[0][0] as PayloadGastoPropiedadV2;
  expect(body.saldos).toEqual([{ actor_id: ANA, sentido: 'ME_DEBE', importe: '150.00' }]);
  expect(body.posiciones_confirmadas).toEqual([{ actor_id: ANA, tipo: 'DERECHO_COBRO', importe: '150.00' }]);
});
