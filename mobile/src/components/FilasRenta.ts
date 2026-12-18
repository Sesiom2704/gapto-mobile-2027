// ============================================================
// GAPTO MOBILE 2027
// Fichero: FilasRenta.ts
// Ruta: mobile/src/components/FilasRenta.ts
// Descripción: Gesto de cobro de las filas de renta (B1) COMPARTIDO por Pendientes e Inicio (contrato v0.4.1 §9.5, §9.6 y §9.12, D-M3-08). Una sola fuente de reglas: lee la sonda de §9.7 y los recursos de rentas asociados al cliente; con las filas carga, sin escritura, el nombre de cada contrato (título «Renta ALLE · noviembre») y la admisión L-REN-03 de cada renta abierta; `lados(f)` ofrece SOLO «Cobrado» cuando `ofreceGestoRenta` lo admite (nunca «No hubo»; la fila 2 lo deshabilita); el gesto va por `gestoCobroRenta` (precedencia de `decidirGesto`, nueva consulta si cambió el día funcional) y la intención congelada sale por la cola `COBRO_RENTA` de la pantalla (`lanzar`). Si el gesto no cobra, `abrir` lleva a B3b/B5 sin escribir; en la fila 2, `aviso` dice el estado.
// Versión: 0.3.0 (F06-04a M3 cola 0912H (mandato 90f4fa28…, AJ-M3-DELTA-02)): la carga de admisiones usa `marcarConsulta`/`aplicarAdmision`: una respuesta de la carga que llega después de la de un gesto posterior no la pisa (DES-M3-05 caso 5).
// Versión: 0.1.0 (F06-04a M3 noche 07→08 (mandato f65023a8…, contrato v0.4.1 a82d4fd7…, decisión 07l))
// Versión: 0.2.0 (F06-04a M3 subsanación P3 (mandato 997f5115…, decisión 09b-1; DES-M3-05)): el gesto pasa `ahora` y la zona del dispositivo (`zonaDelDispositivo`), para que §9.6 use el día funcional del propietario y se consulte L-REN-03 en cada gesto si las zonas difieren.
// Versión: 0.4.0 (F06-04a M3 cola 0912M (mandato d86a545b…, dictamen M3 delta 2 v1.2; AJ-M3-D2-01/02)): la carga usa `cargarAdmisionLista` (la misma semántica que el gesto: zona validada antes de aplicar, fallo como null, respuesta anterior descartada). Un gesto que sale como `OBSOLETA` no avisa ni abre nada: se vuelve a pintar la fila con la caché vigente.
// ============================================================

import { useEffect, useRef, useState } from 'react';

import type { ClienteApi, FilaPrevision } from '../api/cliente';
import type { AdmisionCobro } from '../api/rentas';
import { isoLocal } from '../domain/fechas';
import { esFilaRenta, ofreceGestoRenta, textoEstadoObservado, tituloFilaRenta, zonaDelDispositivo } from '../domain/rentas';
import { cargarAdmisionLista, ESTADO_OBSOLETA, gestoCobroRenta, type AccionCobroRenta } from '../state/gestoRenta';
import { rentasAsociadas, useRentasDisponiblesOpcional } from '../state/rentasApp';
import type { DestinoRenta } from '../screens/RentasScreens';
import type { LadoSwipe } from './AccionRapida';

export function useFilasRenta(p: {
  cliente: ClienteApi;
  ahora: () => Date;
  filas: FilaPrevision[];
  /** La cola de la pantalla (`useSwipePrevision().lanzar`): la misma cola y la misma relectura tras confirmar. */
  lanzar: (a: AccionCobroRenta) => boolean;
  /** Abre las pantallas de rentas (B3b/B5 tras el gesto, B7 al tocar). */
  abrir: (contratoId: string, inicial: DestinoRenta) => void;
}) {
  const rec = rentasAsociadas(p.cliente);
  const conRentas = useRentasDisponiblesOpcional(rec?.rentas) && rec !== null;
  const admisiones = useRef(new Map<string, AdmisionCobro>()).current;
  const [, setVersion] = useState(0);
  const [nombres, setNombres] = useState<Record<string, string>>({});
  const [aviso, setAviso] = useState<string | null>(null);
  const abiertas = p.filas.filter((f) => esFilaRenta(f) && f.estado === 'ABIERTA');
  const claves = abiertas.map((f) => `${f.id}:${f.row_version}`).join('|');

  useEffect(() => {
    if (!conRentas || !rec) return;
    let vivo = true;
    void (async () => {
      const ids = [...new Set(p.filas.filter((x) => esFilaRenta(x) && x.contrato_id).map((x) => x.contrato_id as string))].filter((id) => !(id in nombres));
      const leidos: Record<string, string> = {};
      for (const id of ids) {
        const r = await rec.contratos.contrato(id).catch(() => null);
        if (r && r.tipo === 'OK') leidos[id] = r.datos.contrato.nombre;
      }
      if (!vivo) return;
      if (ids.length > 0) setNombres((n) => ({ ...n, ...leidos }));
      for (const f of abiertas) {
        if ((await cargarAdmisionLista(admisiones, f.id, (id) => rec.rentas.admisionCobro(id), p.ahora(), () => vivo)) === null) return;
      }
      if (vivo) setVersion((n) => n + 1);
    })();
    return () => {
      vivo = false;
    };
  }, [conRentas, claves]); // eslint-disable-line react-hooks/exhaustive-deps

  /** La fila de renta con su título («Renta ALLE · diciembre») si se conoce el contrato. */
  const vista = (f: FilaPrevision): FilaPrevision =>
    esFilaRenta(f) && conRentas && f.contrato_id && nombres[f.contrato_id] ? { ...f, concepto: tituloFilaRenta(nombres[f.contrato_id], f.fecha_desde ?? f.fecha_hasta) } : f;

  const gesto = async (f: FilaPrevision) => {
    if (!rec || !f.contrato_id) return;
    setAviso(null);
    const d = await gestoCobroRenta({ fila: { id: f.id, concepto: vista(f).concepto }, cache: admisiones, diaActual: isoLocal(p.ahora()), ahora: p.ahora(), zonaDispositivo: zonaDelDispositivo(),
      consultar: (id) => rec.rentas.admisionCobro(id), lanzar: p.lanzar });
    if (d.accion === 'COBRAR') return;
    if (d.accion === 'NINGUNA') {
      if (d.estado === 'EN_CURSO') return;
      if (d.estado === ESTADO_OBSOLETA) return setVersion((n) => n + 1);
      return setAviso(`No se puede cobrar desde aquí: ${d.estado === 'INCONSISTENTE' ? 'la renta no cuadra con sus datos' : textoEstadoObservado({ estado: d.estado, rama_cierre: d.estado === 'ABIERTA' ? null : 'OTRA' }).toLowerCase()}.`);
    }
    p.abrir(f.contrato_id, { t: 'COBRO', previsionId: f.id, decision: d });
  };

  /** Lados de una fila de renta: SOLO «Cobrado» (B1) cuando se ofrece el gesto; ninguno en otro caso. */
  const lados = (f: FilaPrevision): { principal?: LadoSwipe; alternativa?: LadoSwipe } =>
    ofreceGestoRenta(f, conRentas, admisiones.get(f.id))
      ? { principal: { etiqueta: 'Cobrado', icono: 'checkmark', tono: 'confirmar', onEjecutar: () => void gesto(f) } }
      : {};

  return { conRentas, rec, vista, lados, gesto, aviso, esRenta: esFilaRenta };
}
