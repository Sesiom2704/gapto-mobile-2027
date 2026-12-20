// ============================================================
// GAPTO MOBILE 2027
// Fichero: useClasificacionesTercero.ts
// Ruta: mobile/src/state/useClasificacionesTercero.ts
// Descripción: Estado y escrituras de la pestaña «Clasificaciones» de la ficha de tercero de Ajustes (decisión 17bd; lámina 17bb v0.2 pantallas 5-6). Lee GET /v1/terceros/{id} (`fichaTercero`: roles, clasificaciones y el row_version REAL del tercero) y GET /v1/clasificaciones-tercero; escribe con POST /v1/terceros/{id}/clasificaciones (`anadirClasificacion`): solo AÑADIR (17bc-2; quitar queda como trabajo futuro) y cambiar la ★ principal tocando otra etiqueta (17bc-3). Cada alta o cambio de principal SUBE el row_version del tercero: tras cada escritura (OK, INDETERMINADO o VERSION_DESFASADA) se releen la ficha y, por `onTerceroCambiado`, la lista de terceros que usa «Guardar» de General, para que el siguiente «Guardar» no mande una versión vieja; el formulario tecleado NO se toca. Sin reintento automático: ante VERSION_DESFASADA se relee y se avisa, y la siguiente pulsación ya usa la versión nueva. Una sola escritura a la vez (`escribiendo`, que la pantalla usa también para bloquear «Guardar»). Las lecturas solo se instalan si siguen siendo la última y no hubo invalidación del árbol (`lectorVigente`, BINT-V21-14).
// Versión: 0.1.0 (F06 1220 TERC · decisión 17bd)
// ============================================================

import { useCallback, useEffect, useRef, useState } from 'react';

import type { Respuesta } from '../api/cliente';
import type { ClasificacionTercero, ClienteContratos, FichaTercero } from '../api/contratos';
import type { AvisoCaja } from '../components/Formulario';
import { elegibleComoPrincipal } from '../domain/clasificaciones';
import { textoErrorContrato } from '../domain/contratos';
import { lectorVigente, useGeneracionClasificaciones } from './invalidacionClasificaciones';

export const TEXTO_CLASIF_INDETERMINADO = 'No se ha podido confirmar el cambio. Se ha vuelto a cargar la ficha; revisa antes de repetirlo.';

export type CargaFicha = { fase: 'CARGANDO' } | { fase: 'ERROR' } | { fase: 'OK'; f: FichaTercero };

export function usarClasificacionesTercero(p: {
  contratos: ClienteContratos;
  terceroId: string | null;
  /** Solo se lee cuando la pestaña está (o ha estado) abierta. */
  activa: boolean;
  nuevoId: () => string;
  /** Tras cada escritura: relee la lista de terceros (el row_version del tercero ha podido subir). */
  onTerceroCambiado: () => Promise<unknown>;
}) {
  const [ficha, setFicha] = useState<CargaFicha>({ fase: 'CARGANDO' });
  const [lista, setLista] = useState<ClasificacionTercero[] | null>(null);
  const [aviso, setAviso] = useState<AvisoCaja>(null);
  const [escribiendo, setEscribiendo] = useState(false);
  const [optimista, setOptimista] = useState<string | null>(null);
  const enVuelo = useRef(false);
  const intencion = useRef<Record<string, string>>({});
  const generacion = useGeneracionClasificaciones();
  const lectorFicha = useRef(lectorVigente());
  const lectorLista = useRef(lectorVigente());

  const cargarFicha = useCallback(async () => {
    if (!p.terceroId) return;
    const vigente = lectorFicha.current.empezar();
    const r = await p.contratos.fichaTercero(p.terceroId);
    if (!vigente()) return;
    setFicha(r.tipo === 'OK' ? { fase: 'OK', f: r.datos } : { fase: 'ERROR' });
  }, [p.contratos, p.terceroId]);

  const cargarLista = useCallback(async () => {
    const vigente = lectorLista.current.empezar();
    const r = await p.contratos.clasificacionesTercero();
    if (vigente()) setLista(r.tipo === 'OK' ? r.datos.clasificaciones : []);
  }, [p.contratos]);

  // Lectura al abrir la pestaña (y al cambiar de tercero o de árbol, U-10).
  useEffect(() => {
    if (!p.activa || !p.terceroId) return;
    setFicha({ fase: 'CARGANDO' });
    void cargarFicha();
  }, [p.activa, p.terceroId, generacion, cargarFicha]);
  useEffect(() => {
    if (!p.activa) return;
    void cargarLista();
  }, [p.activa, generacion, cargarLista]);

  const refrescar = async () => { await Promise.all([cargarFicha(), p.onTerceroCambiado()]); };

  /** Ejecuta una escritura de a una; devuelve true si el servidor la confirmó. */
  const escribir = async (clave: string, hacer: (f: FichaTercero, intencionId: string) => Promise<Respuesta<unknown>>): Promise<boolean> => {
    if (ficha.fase !== 'OK' || enVuelo.current) return false;
    enVuelo.current = true;
    setEscribiendo(true);
    setAviso(null);
    intencion.current[clave] ??= p.nuevoId();
    let hecho = false;
    try {
      const r = await hacer(ficha.f, intencion.current[clave]);
      if (r.tipo === 'OK') {
        delete intencion.current[clave];
        hecho = true;
        await refrescar();
      } else if (r.tipo === 'INDETERMINADO') {
        setAviso({ tipo: 'AVISO', texto: TEXTO_CLASIF_INDETERMINADO });
        await refrescar();
      } else {
        delete intencion.current[clave];
        setAviso({ tipo: 'AVISO', texto: textoErrorContrato(r.codigo, r.mensaje, r.detalle) });
        if (r.codigo === 'VERSION_DESFASADA' || r.codigo === 'CLASIFICACION_PRINCIPAL_NO_ELEGIBLE') await refrescar();
      }
    } finally {
      enVuelo.current = false;
      setEscribiendo(false);
    }
    return hecho;
  };

  /** «+ Añadir clasificación»: solo añade (no hay quitar). */
  const anadir = (ids: string[]): Promise<boolean> =>
    escribir(`clasif|${[...ids].sort().join(',')}`, (f, id) =>
      p.contratos.anadirClasificacion(f.tercero.id, { intencion_id: id, row_version_esperada: f.tercero.row_version, anadir: ids }));

  /** Tocar otra etiqueta elegible la hace principal (optimista; se revierte siempre al terminar y se relee). */
  const hacerPrincipal = async (id: string): Promise<void> => {
    if (ficha.fase !== 'OK' || enVuelo.current) return;
    const x = ficha.f.clasificaciones.find((q) => q.clasificacion_id === id);
    const actual = optimista ?? ficha.f.clasificaciones.find((q) => q.principal)?.clasificacion_id ?? null;
    if (!x || id === actual || !elegibleComoPrincipal(x)) return;
    setOptimista(id);
    await escribir(`principal|${id}`, (f, intencionId) =>
      p.contratos.anadirClasificacion(f.tercero.id, { intencion_id: intencionId, row_version_esperada: f.tercero.row_version, anadir: [], principal: id }));
    setOptimista(null);
  };

  return { ficha, lista, aviso, escribiendo, optimista, anadir, hacerPrincipal, recargar: cargarFicha, limpiarAviso: () => setAviso(null) };
}
