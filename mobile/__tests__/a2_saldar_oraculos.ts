// ============================================================
// GAPTO MOBILE 2027
// Fichero: a2_saldar_oraculos.ts
// Ruta: mobile/__tests__/a2_saldar_oraculos.ts
// Descripcion: oraculos puros de A2 «Saldar» (F06-19; contrato v0.3 §2-§4). Los usan el test de dominio (contra el modulo real) y el arnes de mutantes (contra el modulo mutado). Cada oraculo lanza Error si el modulo no cumple.
// Version: 0.1.0 (F06-19 · 1217i A2)
// ============================================================

type M = Record<string, any>;

export const LECTURA_PARCIAL = {
  estado: 'PARCIAL', elegible: '100.00',
  posiciones: [
    { entidad_id: 'a', saldo: '60.00', origen_fecha: '2026-10-20', origen_hecho_id: 'ha' },
    { entidad_id: 'b', saldo: '40.00', origen_fecha: '2026-10-24', origen_hecho_id: 'hb' },
  ],
  excluidas: [{ entidad_id: 'x', motivo: 'INDETERMINADA' }, { entidad_id: 'y', motivo: 'CERRADA' }],
};
export const LECTURA_CONOCIDA = { ...LECTURA_PARCIAL, estado: 'CONOCIDO', excluidas: [] };

const igual = (a: unknown, b: unknown, msg: string) => {
  if (JSON.stringify(a) !== JSON.stringify(b)) throw new Error(`${msg}: ${JSON.stringify(a)} != ${JSON.stringify(b)}`);
};

export const ORACULOS: Record<string, (m: M) => void> = {
  'F-01/F-02 · flag apagado por defecto': (m) => {
    igual(m.SALDAR_EXPUESTO, false, 'SALDAR_EXPUESTO');
    igual(m.botonSaldarVisible(), false, 'boton por defecto');
    igual(m.rutaSaldarMontable(), false, 'ruta por defecto');
  },
  'F-01 · el boton depende del flag': (m) => {
    igual(m.botonSaldarVisible(false), false, 'boton con flag apagado');
    igual(m.botonSaldarVisible(true), true, 'boton con flag de prueba');
  },
  'F-02/F-03 · la ruta depende del flag': (m) => {
    igual(m.rutaSaldarMontable(false), false, 'ruta con flag apagado');
    igual(m.rutaSaldarMontable(true), true, 'ruta con flag de prueba');
  },
  '§2.2/§2.3 · «Elegir todas» solo con elegibles; INDETERMINADA no seleccionable': (m) => {
    igual(m.seleccionarTodas(LECTURA_PARCIAL), ['a', 'b'], 'seleccionarTodas');
    igual(m.esSeleccionable(LECTURA_PARCIAL, 'x'), false, 'indeterminada');
    igual(m.alternarSeleccion(LECTURA_PARCIAL, ['a'], 'x'), ['a'], 'alternar indeterminada');
    igual(m.alternarSeleccion(LECTURA_PARCIAL, ['a'], 'b'), ['a', 'b'], 'alternar elegible');
  },
  'C1 · el exceso se bloquea en el cliente': (m) => {
    igual(m.excedeSeleccion(LECTURA_PARCIAL, ['a'], '60.01'), true, 'exceso');
    igual(m.excedeSeleccion(LECTURA_PARCIAL, ['a'], '60.00'), false, 'justo');
    igual(m.faltaSaldar(LECTURA_PARCIAL, ['a'], '70,00', 'c1', '2026-12-01', '2026-12-17'), 'EXCESO', 'falta por exceso');
    igual(m.faltaSaldar(LECTURA_PARCIAL, ['a'], '50,00', 'c1', '2026-12-01', '2026-12-17'), null, 'sin falta');
  },
  '§2.3 · PARCIAL es subtotal parcial, nunca total': (m) => {
    igual(m.subtotalParcial(LECTURA_PARCIAL), true, 'PARCIAL');
    igual(m.subtotalParcial(LECTURA_CONOCIDA), false, 'CONOCIDO');
  },
  '§2.6 · A5 solo con lo devuelto por el servidor': (m) => {
    const r = {
      intencion_id: 'i', movimiento_id: 'm', importe: '70.00', seleccionadas: ['a', 'b'],
      cobradas: [{ entidad_id: 'a', hecho_id: 'ha', importe: '60.00', saldo_restante: '0.00', cerrada: true }, { entidad_id: 'b', hecho_id: 'hb', importe: '10.00', saldo_restante: '30.00', cerrada: false }],
      no_alcanzadas: [],
    };
    const r2 = { ...r, importe: '60.00', cobradas: [r.cobradas[0]], no_alcanzadas: ['b'] };
    igual(m.resumenA5(r2), { importe: '60.00', cobradas: [{ entidad_id: 'a', importe: '60.00', saldo_restante: '0.00', cerrada: true }], no_alcanzadas: ['b'] }, 'A5 con no_alcanzadas');
    igual(m.resumenA5(r).cobradas.length, 2, 'A5 con dos cobradas');
  },
  'F-08 · un timeout no es exito (indeterminado)': (m) => {
    const s = m.siguienteTrasRespuesta({ tipo: 'INDETERMINADO', mensaje: 'tiempo agotado' });
    igual(s.paso, 'INDETERMINADO', 'paso');
    igual(s.reutilizarIdentidad, true, 'reutiliza identidad');
    igual(m.siguienteTrasRespuesta({ tipo: 'INDETERMINADO', mensaje: '' }).paso, 'INDETERMINADO', 'paso con mensaje vacio');
  },
  'F-09 · el reintento reutiliza la identidad': (m) => {
    igual(m.identidadParaEnviar('ya', () => 'nueva'), 'ya', 'identidad sellada');
    igual(m.identidadParaEnviar(null, () => 'nueva'), 'nueva', 'identidad nueva');
  },
  '§2.5 · A3 sin reparto': (m) => {
    const filas = [{ entidad_id: 'a', saldo: '60.00', origen_fecha: '2026-10-20', etiqueta: 'Combustible' }, { entidad_id: 'b', saldo: '40.00', origen_fecha: null, etiqueta: 'Gasto' }];
    const a3 = m.lineasA3({ filas, seleccion: ['a'], importe: '50.00', cuentaId: 'c1', fecha: '2026-12-01' });
    igual(a3.titulo, 'Revisa el cobro', 'titulo');
    igual(a3.avisoReparto, 'Se repartirá al guardar, con lo que se deba en ese momento.', 'aviso de reparto');
    igual(Object.keys(a3).sort(), ['aviso', 'avisoReparto', 'cuentaId', 'fecha', 'filas', 'importe', 'segunLectura', 'titulo'], 'claves de A3 (ni reparto ni saldo restante)');
    igual(a3.filas.length, 1, 'solo las seleccionadas');
  },
  '§2.4 · tras POSICION_NO_ELEGIBLE solo volver a leer; sin reenvio automatico': (m) => {
    const s = m.siguienteTrasRespuesta({ tipo: 'RECHAZADO', codigo: 'POSICION_NO_ELEGIBLE', mensaje: 'x' });
    igual(s.paso, 'RECHAZADO', 'paso');
    igual(s.volverALeer, true, 'volver a leer');
    igual(s.reenviarAutomatico, false, 'sin reenvio automatico');
    igual(s.mensaje, 'Alguna de las deudas elegidas ya no se puede saldar aquí.', 'texto del servidor');
    igual(m.siguienteTrasRespuesta({ tipo: 'RECHAZADO', codigo: 'FECHA_FUTURA', mensaje: '' }).paso, 'RECHAZADO', 'rechazo definitivo distinto de indeterminado');
  },
  'T-A2-L1/L2/L5 · etiqueta auxiliar y reserva; saldo y orden de Saldar': (m) => {
    const aux = { tercero_id: 't1', posiciones: [{ entidad_id: 'a', origen_concepto: 'Combustible', origen_fecha: '2026-01-01' }] };
    const f = m.unirEtiquetas(LECTURA_CONOCIDA, aux, 't1');
    igual(f.map((x: any) => [x.entidad_id, x.saldo, x.etiqueta]), [['a', '60.00', 'Combustible'], ['b', '40.00', 'Gasto del 24/10/2026']], 'L1/L2/L5');
  },
  'T-A2-L3 · solo en pendiente_con no aparece': (m) => {
    const aux = { tercero_id: 't1', posiciones: [{ entidad_id: 'zzz', origen_concepto: 'Fantasma', origen_fecha: '2026-01-01' }] };
    igual(m.unirEtiquetas(LECTURA_CONOCIDA, aux, 't1').map((x: any) => x.entidad_id), ['a', 'b'], 'L3');
  },
  'T-A2-L4 · el saldo es el de Saldar': (m) => {
    const aux = { tercero_id: 't1', posiciones: [{ entidad_id: 'a', origen_concepto: 'Combustible', origen_fecha: null, saldo: '999.00' }] };
    igual(m.unirEtiquetas(LECTURA_CONOCIDA, aux, 't1')[0].saldo, '60.00', 'L4');
  },
  'T-A2-L6 · dos identidades con el mismo concepto son dos filas': (m) => {
    const aux = { tercero_id: 't1', posiciones: [{ entidad_id: 'a', origen_concepto: 'Cena', origen_fecha: null }, { entidad_id: 'b', origen_concepto: 'Cena', origen_fecha: null }] };
    const f = m.unirEtiquetas(LECTURA_CONOCIDA, aux, 't1');
    igual(f.map((x: any) => [x.entidad_id, x.etiqueta]), [['a', 'Cena'], ['b', 'Cena']], 'L6');
  },
  'T-A2-L7 · etiquetas de otro tercero se descartan': (m) => {
    const aux = { tercero_id: 'OTRO', posiciones: [{ entidad_id: 'a', origen_concepto: 'Ajeno', origen_fecha: null }] };
    igual(m.unirEtiquetas(LECTURA_CONOCIDA, aux, 't1')[0].etiqueta, 'Gasto del 20/10/2026', 'L7');
  },
};

/** Mutante -> oraculo que debe matarlo (contrato §3 y §4). */
export const MATA: Record<string, string> = {
  'M-A2-01': 'F-01 · el boton depende del flag',
  'M-A2-01b': 'F-01/F-02 · flag apagado por defecto',
  'M-A2-02': 'F-02/F-03 · la ruta depende del flag',
  'M-A2-03': '§2.2/§2.3 · «Elegir todas» solo con elegibles; INDETERMINADA no seleccionable',
  'M-A2-04': 'C1 · el exceso se bloquea en el cliente',
  'M-A2-05': '§2.6 · A5 solo con lo devuelto por el servidor',
  'M-A2-06': '§2.3 · PARCIAL es subtotal parcial, nunca total',
  'M-A2-07': 'F-08 · un timeout no es exito (indeterminado)',
  'M-A2-08': 'F-09 · el reintento reutiliza la identidad',
  'M-A2-09': '§2.5 · A3 sin reparto',
  'M-A2-10': '§2.4 · tras POSICION_NO_ELEGIBLE solo volver a leer; sin reenvio automatico',
  'M-A2-L1': 'T-A2-L6 · dos identidades con el mismo concepto son dos filas',
  'M-A2-L2': 'T-A2-L4 · el saldo es el de Saldar',
  'M-A2-L3': 'T-A2-L3 · solo en pendiente_con no aparece',
};
