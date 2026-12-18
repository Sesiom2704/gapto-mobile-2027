// ============================================================
// GAPTO MOBILE 2027
// Fichero: m3_rentas_mutantes.test.ts
// Ruta: mobile/__tests__/m3_rentas_mutantes.test.ts
// Descripción: F06-04a M3 · arnés de mutantes en Jest (contrato v0.4 §7.2 «mutantes de cada condición de §5.2», §9.5, §9.6 y §9.8). Para cada mutante: lee el fuente REAL (`src/domain/rentas.ts` o `src/state/colaAccionRapida.ts`), exige que el texto original aparezca EXACTAMENTE una vez, lo sustituye, transpila el módulo mutado con `typescript.transpileModule` y lo evalúa en memoria (los imports relativos se resuelven a los módulos reales); después ejecuta los oráculos discriminantes y exige que AL MENOS UNO falle (mutante muerto) e informa de cuáles. El original debe pasar todos. Nunca escribe en `src/`: la mutación vive solo en memoria, así que no hay nada que restaurar si la tirada se interrumpe.
// Versión: 0.1.0 (F06-04a M3 (mandato 0e9c3045…, contrato v0.4 cc3e8185…))
// Versión: 0.2.0 (F06-04a M3 F3): el fuente se normaliza a LF antes de buscar los textos de los mutantes (con CRLF en el árbol, los textos de varias líneas no aparecían y el arnés fallaba sin que el mutante viviera).
// Versión: 0.3.0 (F06-04a M3 noche 07→08 (mandato f65023a8…, contrato v0.4.1 a82d4fd7…, decisión 07l)): mutantes del gesto común de las filas de renta (Pendientes e Inicio), de A11/A11b (código, profundidad, flag y tipo), de A2 «Tu parte», de B3 y de la píldora P11 solo en COBRO_RENTA (también carga `components/ColaAccionRapida.tsx` con JSX).
// ============================================================

import { ORACULOS, type ModuloRentas } from './m3_rentas_oraculos';
import { ORACULOS_COLA, type ClaseCola } from './m3_rentas_cola_oraculos';

declare const __dirname: string;
const fs: { readFileSync(f: string, e: 'utf8'): string } = require('fs');
const path: { join(...p: string[]): string; dirname(p: string): string; resolve(...p: string[]): string } = require('path');
const ts: { transpileModule(s: string, o: unknown): { outputText: string }; ModuleKind: { CommonJS: number }; ScriptTarget: { ES2019: number } } = require('typescript');

const DOMINIO = path.join(__dirname, '..', 'src', 'domain', 'rentas.ts');
const COLA = path.join(__dirname, '..', 'src', 'state', 'colaAccionRapida.ts');
const AVISO = path.join(__dirname, '..', 'src', 'components', 'ColaAccionRapida.tsx');

/** DES-M3-02: la píldora P11 solo en COBRO_RENTA (fuera de la pregunta y de NO_ENVIADA); PAGO_CUOTA y el resto, nunca. */
const ORACULOS_AVISO: Record<string, (m: Record<string, unknown>) => void> = {
  'P11 · solo COBRO_RENTA; PAGO_CUOTA intacto': (m) => {
    const f = m.usaPildoraP11 as (i: { ruta: string; estado: string; pregunta: boolean }) => boolean;
    for (const estado of ['EN_PLAZO', 'PENDIENTE_DE_ENVIO', 'ENVIADA', 'RESULTADO_DESCONOCIDO', 'CONFIRMADA', 'RECHAZADA']) {
      if (f({ ruta: 'COBRO_RENTA', estado, pregunta: false }) !== true) throw new Error(`COBRO_RENTA ${estado}: píldora`);
      for (const ruta of ['PAGO_CUOTA', 'COBRO_POSICION', 'GASTO', 'INGRESO', 'NO_HUBO']) {
        if (f({ ruta, estado, pregunta: false }) !== false) throw new Error(`${ruta} ${estado}: caja de siempre`);
      }
    }
    if (f({ ruta: 'COBRO_RENTA', estado: 'EN_PLAZO', pregunta: true }) !== false) throw new Error('la pregunta sigue en la caja');
    if (f({ ruta: 'COBRO_RENTA', estado: 'NO_ENVIADA', pregunta: false }) !== false) throw new Error('NO_ENVIADA sigue en la caja');
  },
};

interface Mutante {
  id: string;
  condicion: string;
  fichero: string;
  original: string;
  mutado: string;
}

const M: Mutante[] = [
  // ---------------------------------------------------------------- §9.5, una condición por fila
  { id: 'M-F1', condicion: '§9.5 fila 1: el fallo de L-REN-03 deja el gesto sin acción (en vez de abrir B3b sin datos con aviso)', fichero: DOMINIO,
    original: "if (l.tipo !== 'OK') return { fila: 1, accion: 'ABRIR_B3B', propuesta: null, aviso: TEXTO_NO_COMPROBADO };",
    mutado: "if (l.tipo !== 'OK') return { fila: 2, accion: 'NINGUNA', estado: 'FALLO' } as DecisionGesto;" },
  { id: 'M-F2a', condicion: '§9.5 fila 2: solo mira el motivo NO_ABIERTA (no el estado)', fichero: DOMINIO,
    original: "if (a.estado !== 'ABIERTA' || a.motivo === 'NO_ABIERTA' || a.motivo === 'INCONSISTENTE')",
    mutado: "if (a.motivo === 'NO_ABIERTA' || a.motivo === 'INCONSISTENTE')" },
  { id: 'M-F2b', condicion: '§9.5 fila 2: INCONSISTENTE no bloquea el gesto', fichero: DOMINIO,
    original: " || a.motivo === 'INCONSISTENTE')", mutado: ')' },
  { id: 'M-F3a', condicion: '§9.5 fila 3: cubierto > 0 no abre B5 (se omite la comprobación)', fichero: DOMINIO,
    original: 'if (positivo(a.cubierto)) return', mutado: 'if (false && positivo(a.cubierto)) return' },
  { id: 'M-F3b', condicion: '§9.5 fila 3: umbral del saldo parcial en 1 € (un céntimo cobrado no cuenta)', fichero: DOMINIO,
    original: 'if (positivo(a.cubierto)) return', mutado: 'if (Number(a.cubierto) >= 1) return' },
  { id: 'M-F4a', condicion: '§9.5 fila 4: una previsión no vencida no abre B3b (anticipo)', fichero: DOMINIO,
    original: 'if (a.fecha_esperada > hoy) return', mutado: 'if (false) return' },
  { id: 'M-F4b', condicion: '§9.5 fila 4: «vence hoy» tratado como no vencida (≥ en vez de >)', fichero: DOMINIO,
    original: 'if (a.fecha_esperada > hoy) return', mutado: 'if (a.fecha_esperada >= hoy) return' },
  { id: 'M-F5', condicion: '§9.5 fila 5: una sola obligación prevista no abre B3b', fichero: DOMINIO,
    original: 'if (a.obligaciones_previstas.length > 0) return', mutado: 'if (a.obligaciones_previstas.length > 1) return' },
  { id: 'M-F6a', condicion: '§9.5 fila 6: solo «sin cuenta previa»; una cuenta no elegible no abre B3b', fichero: DOMINIO,
    original: 'if (a.propuesta === null || (a.motivo !== null && MOTIVOS_CUENTA.includes(a.motivo))) return',
    mutado: 'if (a.propuesta === null) return' },
  { id: 'M-F6b', condicion: '§9.5 fila 6: sin cuenta previa no abre B3b', fichero: DOMINIO,
    original: 'if (a.propuesta === null || (a.motivo !== null && MOTIVOS_CUENTA.includes(a.motivo))) return',
    mutado: 'if (a.motivo !== null && MOTIVOS_CUENTA.includes(a.motivo)) return' },
  { id: 'M-F6c', condicion: '§9.5 fila 6: CUENTA_SIN_CAPACIDAD (pérdida de elegibilidad) fuera de los motivos de cuenta', fichero: DOMINIO,
    original: "  'CUENTA_SIN_CAPACIDAD',\n", mutado: '' },
  { id: 'M-F6d', condicion: '§9.5 fila 6: REPARTO_PERIODO_DISTINTO (2.ª igualdad de W2) fuera de los motivos de cuenta', fichero: DOMINIO,
    original: "  'REPARTO_PERIODO_DISTINTO',\n];", mutado: '];' },
  { id: 'M-F7', condicion: '§9.5 fila 7: cobra sin exigir admisible = true', fichero: DOMINIO,
    original: 'if (a.admisible === true && a.motivo === null) return', mutado: 'if (true) return' },
  // ---------------------------------------------------------------- §9.5, orden de precedencia
  { id: 'M-P23', condicion: '§9.5 orden: cubierto > 0 antes que «no abierta»', fichero: DOMINIO,
    original: "if (a.estado !== 'ABIERTA' || a.motivo === 'NO_ABIERTA' || a.motivo === 'INCONSISTENTE')",
    mutado: "if (positivo(a.cubierto)) return { fila: 3, accion: 'ABRIR_B5', admision: a };\n  if (a.estado !== 'ABIERTA' || a.motivo === 'NO_ABIERTA' || a.motivo === 'INCONSISTENTE')" },
  { id: 'M-P34', condicion: '§9.5 orden: anticipo antes que saldo parcial', fichero: DOMINIO,
    original: "  if (positivo(a.cubierto)) return { fila: 3, accion: 'ABRIR_B5', admision: a };\n  if (a.fecha_esperada > hoy) return { fila: 4, accion: 'ABRIR_B3B', admision: a, fechaEditable: true };\n",
    mutado: "  if (a.fecha_esperada > hoy) return { fila: 4, accion: 'ABRIR_B3B', admision: a, fechaEditable: true };\n  if (positivo(a.cubierto)) return { fila: 3, accion: 'ABRIR_B5', admision: a };\n" },
  { id: 'M-P45', condicion: '§9.5 orden: obligaciones antes que anticipo', fichero: DOMINIO,
    original: "  if (a.fecha_esperada > hoy) return { fila: 4, accion: 'ABRIR_B3B', admision: a, fechaEditable: true };\n  if (a.obligaciones_previstas.length > 0) return { fila: 5, accion: 'ABRIR_B3B', admision: a, obligaciones: a.obligaciones_previstas };\n",
    mutado: "  if (a.obligaciones_previstas.length > 0) return { fila: 5, accion: 'ABRIR_B3B', admision: a, obligaciones: a.obligaciones_previstas };\n  if (a.fecha_esperada > hoy) return { fila: 4, accion: 'ABRIR_B3B', admision: a, fechaEditable: true };\n" },
  { id: 'M-P56', condicion: '§9.5 orden: cuenta antes que obligaciones', fichero: DOMINIO,
    original: "  if (a.obligaciones_previstas.length > 0) return { fila: 5, accion: 'ABRIR_B3B', admision: a, obligaciones: a.obligaciones_previstas };\n",
    mutado: "  if (a.propuesta === null) return { fila: 6, accion: 'ABRIR_B3B', admision: a, cuentaPorElegir: true, motivo: a.motivo ?? 'SIN_CUENTA_PREVIA' };\n  if (a.obligaciones_previstas.length > 0) return { fila: 5, accion: 'ABRIR_B3B', admision: a, obligaciones: a.obligaciones_previstas };\n" },
  // ---------------------------------------------------------------- §9.6
  { id: 'M-D1', condicion: '§9.6: un cambio de día funcional no obliga a volver a consultar', fichero: DOMINIO,
    original: 'return cache.dia_funcional !== diaActual;', mutado: 'return false;' },
  { id: 'M-D2', condicion: '§9.6: la admisión de la caché se usa sin mirar su día', fichero: DOMINIO,
    original: 'if (!requiereNuevaAdmision(cache, diaActual)) return', mutado: 'if (cache !== null) return' },
  { id: 'M-D3', condicion: '§9.6: la intención fijada se puede cambiar (sin congelar)', fichero: DOMINIO,
    original: '    Object.freeze(o);\n', mutado: '' },
  { id: 'M-D4', condicion: '§9.6: se fija una intención fuera de la fila 7 (con obligaciones o no admisible)', fichero: DOMINIO,
    original: 'if (!p || a.admisible !== true || a.obligaciones_previstas.length > 0) return null;', mutado: 'if (!p) return null;' },
  // ---------------------------------------------------------------- §9.8 A / B / C (dominio)
  { id: 'M-R1', condicion: '§9.8: un rechazo tipado (A) se trata como desconocido (B) y se reenviaría', fichero: DOMINIO,
    original: "if (r.tipo === 'RECHAZADO') return 'A';", mutado: "if (r.tipo === 'RECHAZADO') return 'B';" },
  { id: 'M-R2', condicion: '§9.8: un resultado desconocido (B) se trata como rechazo (A) («No se ha registrado»)', fichero: DOMINIO,
    original: "  if (r.tipo === 'RECHAZADO') return 'A';\n  return 'B';", mutado: "  if (r.tipo === 'RECHAZADO') return 'A';\n  return 'A';" },
  { id: 'M-R3', condicion: '§5.4.3: cualquier cancelación se atribuye a W6 (B10 sin CANCELADA_POR_TERMINACION)', fichero: DOMINIO,
    original: "if (p !== null && p.rama_cierre === 'CANCELADA_POR_TERMINACION') {", mutado: "if (p !== null && p.estado === 'CANCELADA') {" },
  { id: 'M-R4', condicion: '§5.4.3: la cancelación de OTRA previsión vale para esta', fichero: DOMINIO,
    original: 'const p = rl.renta.previsiones.find((x) => x.id === previsionId) ?? null;',
    mutado: "const p = rl.renta.previsiones.find((x) => x.rama_cierre === 'CANCELADA_POR_TERMINACION') ?? rl.renta.previsiones.find((x) => x.id === previsionId) ?? null;" },
  { id: 'M-R5', condicion: '§9.8 C: la previsión cobrada por otra operación confirma la intención rechazada', fichero: DOMINIO,
    original: "    titulo: TEXTO_NO_REGISTRADO,\n    estado,\n",
    mutado: "    titulo: p !== null && p.rama_cierre === 'COBRADA' ? 'Cobro registrado' : TEXTO_NO_REGISTRADO,\n    estado,\n" },
  { id: 'M-R6', condicion: '§5.4.5: relectura fallida sin «Volver a cargar»', fichero: DOMINIO,
    original: "estado: null, accion: 'VOLVER_A_CARGAR'", mutado: "estado: null, accion: 'NINGUNA'" },
  { id: 'M-R7', condicion: '§5.4: ESTADO_PREVISION_INCOMPATIBLE no relee', fichero: DOMINIO,
    original: "['VERSION_DESFASADA', 'ESTADO_PREVISION_INCOMPATIBLE', 'PREVISION_DE_RENTA']", mutado: "['VERSION_DESFASADA', 'PREVISION_DE_RENTA']" },
  // ---------------------------------------------------------------- §9.8 en la cola (COBRO_RENTA)
  { id: 'M-C1', condicion: '§5.4 en la cola: COBRO_RENTA sin relectura (rechazo genérico con el literal del servidor)', fichero: COLA,
    original: "    if (i.ruta === 'COBRO_RENTA') return this.rechazoCobroRenta(i, r.codigo, r.mensaje, r.detalle);\n", mutado: '' },
  { id: 'M-C2', condicion: '§9.8 B en la cola: un resultado desconocido de COBRO_RENTA se da por rechazado', fichero: COLA,
    original: "    if (r.tipo === 'INDETERMINADO') {\n      // Se envió y no hay respuesta", mutado: "    if (r.tipo === 'INDETERMINADO' && i.ruta !== 'COBRO_RENTA') {\n      // Se envió y no hay respuesta" },
  { id: 'M-C3', condicion: '§9.8 C en la cola: la previsión cobrada por otra intención confirma la nuestra (falsa confirmación)', fichero: COLA,
    original: "      texto = recuperarTrasRechazo(p.prevision_id ?? '', rl, diaMesAnioIso).pildora;",
    mutado: "      const rc = recuperarTrasRechazo(p.prevision_id ?? '', rl, diaMesAnioIso);\n      if (rc.estado === 'Consta cobrado') return this.confirmar(i, null);\n      texto = rc.pildora;" },
  { id: 'M-C4', condicion: '§9.8 A en la cola: tras el rechazo se reenvía automáticamente', fichero: COLA,
    original: "    i.estado = 'RECHAZADA';\n    i.mensaje = texto;\n    this.cambio();\n",
    mutado: "    i.estado = 'RESULTADO_DESCONOCIDO';\n    i.mensaje = texto;\n    this.cambio();\n    return this.programarReconciliacion(i, 0);\n" },
  { id: 'M-C5', condicion: '§9.7.5 en la cola: «No disponible» se reintenta (se trata como desconocido)', fichero: COLA,
    original: 'if (codigo === CODIGO_RUTA_NO_DISPONIBLE) texto =',
    mutado: 'if (codigo === CODIGO_RUTA_NO_DISPONIBLE) { i.estado = \'RESULTADO_DESCONOCIDO\'; this.cambio(); return this.programarReconciliacion(i, 0); } else if (false) texto =' },
  // ---------------------------------------------------------------- noche 07→08 (D-M3-08, DES-M3-02)
  { id: 'M-G1', condicion: 'gesto de renta (Pendientes e Inicio): sin exigir que la fila sea de renta', fichero: DOMINIO,
    original: '  if (!esFilaRenta(f)) return false;\n', mutado: '' },
  { id: 'M-G2', condicion: 'gesto de renta con el flag apagado', fichero: DOMINIO,
    original: '  if (!conRentas) return false;\n', mutado: '' },
  { id: 'M-G3', condicion: 'gesto de renta sin contrato conocido', fichero: DOMINIO,
    original: '  if (!f.contrato_id) return false;\n', mutado: '' },
  { id: 'M-G4', condicion: 'gesto de renta sobre una previsión no abierta', fichero: DOMINIO,
    original: "  if (f.estado !== 'ABIERTA') return false;\n", mutado: '' },
  { id: 'M-G5', condicion: 'gesto de renta habilitado en la fila 2 (INCONSISTENTE / no abierta según la admisión)', fichero: DOMINIO,
    original: "  if (cache && decidirGesto({ tipo: 'OK', datos: cache }).fila === 2) return false;\n", mutado: '' },
  { id: 'M-A1', condicion: 'A11 por NOMBRE «Alquileres» en vez de por código', fichero: DOMINIO,
    original: '    if (n.codigo === CODIGO_ALQUILER) return n;', mutado: "    if ((n as unknown as { nombre: string }).nombre === 'Alquileres') return n;" },
  { id: 'M-A2', condicion: 'A11 solo en la propia categoría (sin subir por la rama)', fichero: DOMINIO,
    original: '    n = n.parent_id ? porId.get(n.parent_id) : undefined;', mutado: '    n = undefined;' },
  { id: 'M-A3', condicion: 'A11 solo un nivel (raíz e hijas, no nietas)', fichero: DOMINIO,
    original: '  for (let pasos = 0; n && pasos < 64; pasos += 1) {', mutado: '  for (let pasos = 0; n && pasos < 2; pasos += 1) {' },
  { id: 'M-A4', condicion: 'A11 bloquea con el flag apagado', fichero: DOMINIO,
    original: '  if (!conRentas) return null;\n', mutado: '' },
  { id: 'M-A5', condicion: 'A11 bloquea también un gasto', fichero: DOMINIO,
    original: "  if (tipo !== 'INGRESO') return null;\n", mutado: '' },
  { id: 'M-T1', condicion: 'A2: «Tu parte» con el dato desconocido (null tratado como 0)', fichero: DOMINIO,
    original: '  if (tuParte === null || tuParte === undefined || esperado === null) return null;', mutado: '  if (esperado === null) return null;' },
  { id: 'M-T2', condicion: 'B3: la parte del total menos la tuya atribuida al primero aunque haya varios cotitulares', fichero: DOMINIO,
    original: '  if (otros.length === 1) filas.push(', mutado: '  if (otros.length >= 1) filas.push(' },
  { id: 'M-P11a', condicion: 'DES-M3-02: la píldora P11 también para PAGO_CUOTA y el resto de rutas', fichero: AVISO,
    original: "  return i.ruta === 'COBRO_RENTA' && !i.pregunta && i.estado !== 'NO_ENVIADA';", mutado: "  return !i.pregunta && i.estado !== 'NO_ENVIADA';" },
  { id: 'M-P11b', condicion: 'DES-M3-02: la pregunta «Enviar / Descartar» sale en la píldora (sin sus botones)', fichero: AVISO,
    original: "  return i.ruta === 'COBRO_RENTA' && !i.pregunta && i.estado !== 'NO_ENVIADA';", mutado: "  return i.ruta === 'COBRO_RENTA' && i.estado !== 'NO_ENVIADA';" },
];

/** Fuente con finales de línea LF: el repositorio conserva CRLF en el árbol y los textos de los mutantes van en LF. */
const leerFuente = (f: string) => fs.readFileSync(f, 'utf8').split(String.fromCharCode(13) + String.fromCharCode(10)).join(String.fromCharCode(10));

/** Carga en memoria el módulo `fichero` con el fuente dado; los imports relativos van a los módulos reales. */
function cargar(fichero: string, fuente: string): Record<string, unknown> {
  const salida = ts.transpileModule(fuente, { fileName: fichero, compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2019, esModuleInterop: true, jsx: 2 } }).outputText;
  const dir = path.dirname(fichero);
  const req = (spec: string) => (spec.startsWith('.') ? require(path.resolve(dir, spec)) : require(spec));
  const mod: { exports: Record<string, unknown> } = { exports: {} };
  // eslint-disable-next-line no-new-func
  new Function('exports', 'require', 'module', salida)(mod.exports, req, mod);
  return mod.exports;
}

async function oraculosQueFallan(fichero: string, modulo: Record<string, unknown>): Promise<string[]> {
  const fallan: string[] = [];
  if (fichero === AVISO) {
    for (const [nombre, o] of Object.entries(ORACULOS_AVISO)) {
      try {
        o(modulo);
      } catch {
        fallan.push(nombre);
      }
    }
  } else if (fichero === DOMINIO) {
    for (const [nombre, o] of Object.entries(ORACULOS)) {
      try {
        await o(modulo as unknown as ModuloRentas);
      } catch {
        fallan.push(nombre);
      }
    }
  } else {
    const Cola = modulo.ColaAccionRapida as ClaseCola;
    for (const [nombre, o] of Object.entries(ORACULOS_COLA)) {
      try {
        await o(Cola);
      } catch {
        fallan.push(nombre);
      }
    }
  }
  return fallan;
}

jest.setTimeout(600000);

const informe: { id: string; condicion: string; matan: string[] }[] = [];

describe('originales: todos los oráculos pasan sobre el fuente sin mutar (cargado igual que los mutantes)', () => {
  for (const f of [DOMINIO, COLA, AVISO]) {
    test(path.resolve(f).split(/[\\/]/).slice(-2).join('/'), async () => {
      expect(await oraculosQueFallan(f, cargar(f, leerFuente(f)))).toEqual([]);
    });
  }
});

describe('mutantes: texto único y muerto por al menos un oráculo', () => {
  for (const mu of M) {
    test(`${mu.id} · ${mu.condicion}`, async () => {
      const fuente = leerFuente(mu.fichero);
      expect(fuente.split(mu.original).length - 1).toBe(1);
      const mutado = fuente.replace(mu.original, mu.mutado);
      expect(mutado).not.toBe(fuente);
      let fallan: string[];
      try {
        fallan = await oraculosQueFallan(mu.fichero, cargar(mu.fichero, mutado));
      } catch (e) {
        fallan = [`(carga) ${String(e)}`];
      }
      informe.push({ id: mu.id, condicion: mu.condicion, matan: fallan });
      expect(fallan.length).toBeGreaterThan(0);
    });
  }
  afterAll(() => {
    const ruta = (globalThis as { process?: { env: Record<string, string | undefined> } }).process?.env.GAPTO_M3_MUTANTES_INFORME;
    if (ruta) require('fs').writeFileSync(ruta, JSON.stringify(informe, null, 2), 'utf8');
  });
});
