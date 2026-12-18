// ============================================================
// GAPTO MOBILE 2027
// Fichero: SwipePrevision.tsx
// Ruta: mobile/src/components/SwipePrevision.tsx
// Descripción: Swipe «Pagado» / «Cobrado» de una fila de previsión (F05-06 M5 §B1; lámina PREV v0.2 B1; D-PREV-08/12; DAY-RULE-03), compartido por Inicio y «Pendientes». El gesto solo ABRE la hoja: resumen (previsión, esperado, consecuencia «Quedará cubierta»), importe real propuesto y marcado «Revisa», cuenta prevista y fecha (la prevista si ya pasó, si no hoy). «Confirmar pago y cubrir» registra con OP-22 y `marcar_realizada = true`: es la declaración explícita. «Abrir el formulario completo» lleva al registro desde la previsión con el importe escrito. Un envío sin respuesta se reintenta con la MISMA identidad.
// Versión: 0.1.0 (F05-06 M5 §B1)
// Versión: 0.2.0 (F05-06 M5 SWIPE; regla de Moisés del 2026-10-22, sustituye a DAY-RULE-03 y D-PREV-08/12 en lo que contradigan): el swipe es una acción rápida de un solo gesto cuando `planRapidoPrevision` lo admite (esperado conocido, EUR, una sola cuenta prevista con la capacidad de hoy, sin realidad previa): la fila sale, el aviso «<Nombre> pagada/cobrada · Deshacer» dura 5 s y después se registra el esperado en la cuenta prevista con fecha de hoy y `marcar_realizada = true`, por la misma ruta y el mismo bloque `prevision` que la hoja (useAccionRapida). Las capacidades se leen al cargar las filas, para que el gesto y «Deshacer» no toquen el servidor. Si falta algo o no se pudieron leer, el gesto abre la hoja de siempre.
// Versión: 0.4.0 (F05-06 M5 SWIPE3; lámina SWIPE-01 v0.3): `lados` devuelve `principal` y `alternativa` (la dirección la pone el componente común: principal a la izquierda).
// Versión: 0.3.0 (F05-06 M5 SWIPE2; lámina SWIPE-01 v0.2): `lados(fila)` da los dos lados de la fila. Derecha «Pagado» / «Cobrado» (transferencia: «Hecha»): acción rápida si no hay dudas; si las hay, la hoja (esperado y cuenta conocidos) o el formulario completo ya rellenado (importe desconocido, pago parcial, transferencia). Izquierda «No hubo» solo sin pagos enlazados (`admiteNoHubo`): omite con motivo vacío y la misma identidad que la hoja de omitir, tras el aviso de 5 s.
// Versión: 0.5.0 (F05-D056 paso 2, COLA-AR v1.0, F05 §70.A): «Pagado» / «Cobrado» (F4) y «No hubo» (F5) son acciones de la cola de la app (`useAccionFinanciera`): la petición se compone al soltar con la identidad del swipe, sobrevive a la navegación y a cerrar la app, y el aviso dice «Pagando…» / «Confirmando…» hasta la confirmación del servidor. «No hubo» se reconcilia leyendo la previsión (decisión 1 de Moisés del 2026-10-29). La hoja y el formulario no cambian.
// Versión: 0.6.0 (F06 T3-F06 bloque 2 F06-01H; literal F05 Q3-Hd v1.1 enmendado, pieza Q3-C5, firma 0f3e5633…): `lados()` no ofrece gestos (ni «Pagado» ni «No hubo») sobre una fila marcada `codigo = PREVISION_DE_CUOTA`; comprobación propia, sin apoyarse en `admiteSwipe`.
// Versión: 0.7.0 (F06 T4 · D-C7-10, mandato 7041970a…; Q3-Hd v1.2 candidato; opción A: con dudas no hay gesto; F09 §12.106 punto 1): la fila de una cuota ofrece SOLO el lado principal (izquierda) «Pagado», en verde, cuando `gestoPagoCuota` (comprobación propia, sin apoyarse en `admiteSwipe`); nunca «No hubo» ni lado alternativo. El gesto va a la cola COLA-AR por la ruta `PAGO_CUOTA` (W-HIP-02) con el payload del bloque `cuota`: «Deshacer» 5 s, nada en segundo plano, misma intención en todo reenvío. Sin el gesto, la cuota no tiene lados (se paga con el botón del cuadro). Las capacidades de hoy no se leen por una cuota.
// Versión: 0.8.0 (F06-04a M3 (mandato 0e9c3045…, contrato v0.4 cc3e8185…)): L-REN-02. Una fila marcada `codigo = PREVISION_DE_RENTA` no tiene ningún lado genérico (ni «Cobrado» ni «No hubo»), ni acción rápida, ni hoja: comprobación propia en `lados`, `deslizar` y `noHubo`. Su gesto es el de B1 (`gestoCobroRenta` en Pendientes), que entrega su intención por `lanzar`, la misma cola y la misma relectura tras confirmar que el resto de filas.
// Versión: 0.9.0 (F06-17 KO-SWIPE, decisión 17i; enmienda C1 «solo ACTIVAS» v0.9): el gesto de una cuota lleva `origenLista` (`INICIO` o `PENDIENTES`) a la cola y muestra el aviso de gesto no disponible.
// ============================================================

import React, { useCallback, useEffect, useState } from 'react';

import type { ClienteApi, FilaPrevision, Respuesta } from '../api/cliente';
import { diaMesIso, isoLocal } from '../domain/fechas';
import { parsearImporte } from '../domain/importe';
import {
  admiteNoHubo,
  admiteSwipe,
  componerRegistro,
  gestoPagoCuota,
  payloadPagoCuotaSwipe,
  recursoPagoCuota,
  importeFormulario,
  planRapidoPrevision,
  textoEditable,
  verboSwipe,
  type CapacidadesHoy,
} from '../domain/prevision';
import { textosNoHubo, textosPagoCuota, textosPrevision } from '../domain/textosCola';
import { type LadoSwipe } from './AccionRapida';
import { useAccionFinanciera } from './ColaAccionRapida';
import { HojaSwipe, usarIntencion } from './Prevision';

export function useSwipePrevision(p: {
  cliente: ClienteApi;
  nuevoId: () => string;
  ahora: () => Date;
  /** Filas visibles: con ellas se leen las capacidades de hoy antes de cualquier gesto. */
  filas: FilaPrevision[];
  onRegistrado: () => void | Promise<void>;
  onFormularioCompleto: (fila: FilaPrevision, importe: string | null) => void;
  /** KO-SWIPE: lista de la que salen las filas (LR-KS relee esa misma lista). */
  origenLista: 'INICIO' | 'PENDIENTES';
}) {
  const [fila, setFila] = useState<FilaPrevision | null>(null);
  const [importeTexto, setImporteTexto] = useState('');
  const [enviando, setEnviando] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const intencion = usarIntencion(p.nuevoId);
  const hoy = isoLocal(p.ahora());
  const [capacidades, setCapacidades] = useState<CapacidadesHoy | null>(null);
  const rapida = useAccionFinanciera({ cliente: p.cliente, nuevoId: p.nuevoId, onHecha: () => p.onRegistrado(),
    onGestoNoDisponible: (_clave, mensaje) => setError(mensaje) });

  // Capacidades de hoy de las cuentas previstas, leídas con las filas (nunca en el gesto ni en «Deshacer»).
  // D-C7-10: la cuota no usa las capacidades de hoy (su cuenta y su elegibilidad las da el servidor en el bloque).
  const conGesto = p.filas.filter((f) => f.codigo !== 'PREVISION_DE_CUOTA' && admiteSwipe(f));
  const hayGasto = conGesto.some((f) => f.tipo === 'GASTO');
  const hayIngreso = conGesto.some((f) => f.tipo === 'INGRESO');
  const claveFilas = conGesto.map((f) => `${f.id}:${f.row_version}`).join('|');
  useEffect(() => {
    let vigente = true;
    setCapacidades(null);
    if (!hayGasto && !hayIngreso) return;
    void (async () => {
      try {
        const [pg, ig] = await Promise.all([
          hayGasto ? p.cliente.cuentasPago(hoy) : Promise.resolve(null),
          hayIngreso ? p.cliente.cuentasElegibles('INGRESO', hoy) : Promise.resolve(null),
        ]);
        if (vigente) setCapacidades({ pago: pg?.tipo === 'OK' ? pg.datos.cuentas : null, ingreso: ig?.tipo === 'OK' ? ig.datos.cuentas : null });
      } catch {
        if (vigente) setCapacidades(null);
      }
    })();
    return () => {
      vigente = false;
    };
  }, [claveFilas, hoy, p.cliente]);

  const abrir = useCallback((f: FilaPrevision) => {
    intencion.liberar();
    setFila(f);
    setImporteTexto(textoEditable(f.importe_esperado));
    setError(null);
  }, [intencion]);

  /** Derecha (gesto o acción accesible): acción rápida si es inequívoca; si no, la hoja o el formulario rellenado. */
  const deslizar = (f: FilaPrevision) => {
    if (f.codigo === 'PREVISION_DE_RENTA') return; // F06-04a M3: nunca la vía genérica sobre una renta
    if (f.codigo === 'PREVISION_DE_CUOTA') return pagarCuota(f); // D-C7-10: nunca GASTO, hoja ni formulario
    const plan = planRapidoPrevision(f, capacidades, hoy);
    // Comprobación previa con una identidad de prueba: la petición real se compone con la identidad del swipe.
    const prueba = plan ? componerRegistro(f, plan, 'x') : null;
    if (!plan || !prueba) return admiteSwipe(f) ? abrir(f) : p.onFormularioCompleto(f, importeFormulario(f));
    rapida.lanzar({
      clave: f.id,
      ruta: prueba.ruta === 'INGRESO' ? 'INGRESO' : 'GASTO',
      recursoId: null,
      textos: textosPrevision(f),
      componer: (id) => componerRegistro(f, plan, id)!.payload as Record<string, unknown> & { intencion_id: string },
    });
  };

  /** D-C7-10: «Pagado» de una cuota sin dudas por W-HIP-02 (cola COLA-AR). Sin el gesto no hace nada. */
  const pagarCuota = (f: FilaPrevision) => {
    if (!gestoPagoCuota(f)) return;
    rapida.lanzar({
      clave: f.id,
      ruta: 'PAGO_CUOTA',
      origenLista: p.origenLista,
      recursoId: recursoPagoCuota(f),
      textos: textosPagoCuota(f),
      componer: (id) => payloadPagoCuotaSwipe(f, id)! as unknown as Record<string, unknown> & { intencion_id: string },
    });
  };

  /** Izquierda «No hubo este mes»: omitir sin motivo, tras el aviso. */
  const noHubo = (f: FilaPrevision) => {
    if (f.codigo === 'PREVISION_DE_RENTA') return; // F06-04a M3: sin «No hubo» en rentas
    if (!admiteNoHubo(f)) return;
    rapida.lanzar({
      clave: f.id,
      ruta: 'NO_HUBO',
      recursoId: f.id,
      textos: textosNoHubo(f),
      componer: (id) => ({ intencion_id: id, row_version: f.row_version, motivo: null }),
    });
  };

  /** Los dos lados de una fila (null fuera de gasto, ingreso o transferencia abiertos). */
  const lados = (f: FilaPrevision): { principal?: LadoSwipe; alternativa?: LadoSwipe } => {
    if (f.codigo === 'PREVISION_DE_RENTA') return {}; // F06-04a M3 (L-REN-02): sin lados genéricos; el gesto es el de B1
    if (f.estado !== 'ABIERTA' || !['GASTO', 'INGRESO', 'TRANSFERENCIA'].includes(f.tipo)) return {};
    if (f.codigo === 'PREVISION_DE_CUOTA') {
      // Q3-C5 v1.2 (D-C7-10): solo el lado principal «Pagado» y solo sin dudas; nunca «No hubo».
      if (!gestoPagoCuota(f)) return {};
      return { principal: { etiqueta: 'Pagado', icono: 'checkmark', tono: 'confirmar', onEjecutar: () => pagarCuota(f) } };
    }
    return {
      principal: { etiqueta: f.tipo === 'TRANSFERENCIA' ? 'Hecha' : verboSwipe(f.tipo), icono: 'checkmark', tono: 'confirmar', onEjecutar: () => deslizar(f) },
      alternativa: admiteNoHubo(f) ? { etiqueta: 'No hubo', icono: 'remove-circle-outline', tono: 'neutro', onEjecutar: () => noHubo(f) } : undefined,
    };
  };

  const cerrar = () => setFila(null);
  const fecha = fila && fila.fecha_hasta && fila.fecha_hasta < hoy ? fila.fecha_hasta : hoy;
  const cuenta = fila ? (fila.tipo === 'INGRESO' ? fila.cuenta_entrada : fila.cuenta_salida) : null;

  const confirmar = async () => {
    if (!fila || !cuenta) return;
    const imp = parsearImporte(importeTexto);
    if (!imp.ok) return setError('Revisa el importe real.');
    setEnviando(true);
    setError(null);
    let self100 = false;
    if (fila.tipo === 'GASTO') {
      const cs = await p.cliente.cuentasPago(fecha);
      self100 = cs.tipo === 'OK' && cs.datos.cuentas.some((x) => x.cuenta_id === cuenta.id && x.propuesta_financiacion === 'SELF_100');
    }
    const r = componerRegistro(fila, {
      importe: imp.valor, fecha, cuentaId: cuenta.id, cuentaDestinoId: null, presupuestable: fila.presupuestable,
      conCategoria: !!fila.categoria, propuestaSelf100: self100, marcar: true,
    }, intencion.actual());
    if (!r) return setEnviando(false);
    const res: Respuesta<unknown> = r.ruta === 'INGRESO'
      ? await p.cliente.registrarIngresoCobrado(r.payload as never)
      : await p.cliente.registrarGastoPagado(r.payload as never);
    setEnviando(false);
    if (res.tipo === 'OK') {
      intencion.liberar();
      setFila(null);
      return p.onRegistrado();
    }
    if (res.tipo === 'INDETERMINADO') return setError(`${res.mensaje}`);
    intencion.liberar();
    setError(res.mensaje);
  };

  const hoja = fila ? (
    <HojaSwipe
      fila={fila}
      importeTexto={importeTexto}
      onImporte={setImporteTexto}
      cuenta={cuenta}
      fecha={fecha}
      fechaTexto={diaMesIso(fecha)}
      enviando={enviando}
      error={error}
      onConfirmar={confirmar}
      onFormularioCompleto={() => {
        const imp = parsearImporte(importeTexto);
        const f = fila;
        setFila(null);
        p.onFormularioCompleto(f, imp.ok ? textoEditable(imp.valor) : null);
      }}
      onCerrar={cerrar}
    />
  ) : null;
  return { abrir, deslizar, noHubo, lados, oculta: rapida.oculta, avisos: rapida.avisos, hoja, lanzar: rapida.lanzar };
}
