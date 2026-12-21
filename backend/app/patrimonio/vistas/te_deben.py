# ============================================================
# GAPTO MOBILE 2027
# Fichero: te_deben.py
# Ruta: backend/app/patrimonio/vistas/te_deben.py
# Descripcion: L-PAT-F · «Te deben y debes» agregado de TODAS las contrapartes a hoy (PAT-08; contrato tanda A §A3.2 y
#   §A3.2 bis L-PAT-F). Mismo universo y saldo que las posiciones de L-PAT-A (stocks.posiciones: frontera A1, signo,
#   perimetro, participacion desconocida, M-16 solo en Total, deduplicacion frente a financiaciones), agrupado por
#   contraparte. Deduplica por posicion entre contextos (una posicion cuenta una vez aunque la vean varios hechos).
#   Conserva los saldos indeterminados (DESCONOCIDO, nunca 0) y las exclusiones por exposicion: una posicion de renta
#   oculta por el flag existe y marca el total como NO exhaustivo (`exhaustivo = false` y motivo), sin mostrar su
#   importe. Solo lectura, sin DDL.
# Version: 0.1.0 (F06 0912L tanda A · A3)
# Version: 0.2.0 (F06 S-AUD-1 fase 2 · B3 · O-E4-01, AJ-C33-11; decision 13p-3): sin la clave `ocultas` (no se
#   revela el recuento) y `motivos_no_exhaustivo` con la causa generica SALDOS_NO_EXPUESTOS.
# Version: 0.2.1 (F06 1217q PAT500 · F06-91): contraparte NULL (carga real RV3-BIS: 4 posiciones) ya no rompe L-PAT-F ni
#   L-PAT-A/resumen con 500 INTERNO (`uuid.UUID('None')`): entrada unica con actor_id y nombre nulos.
#   Version: 0.3.0 (F06 1221 LPATF · decisiones 17aa y 17as, regla 17ao; sin DDL): aditivo `contrapartes[].tercero_id` y, por
#   posicion, `detalle.tercero_id` y `detalle.fecha_origen` (fecha_inicio_seguimiento; None si no consta). Sin esos campos el cliente
#   no mostraba «+90 dias», el orden por antiguedad ni «Liquidar». Ni el contenido ni el orden de lo existente cambian.
# ============================================================

from __future__ import annotations

import datetime as dt
import uuid
from typing import Any

from app.patrimonio.vistas import comun as c
from app.patrimonio.vistas import stocks


def _nombres(sesion, actores: list[uuid.UUID]) -> dict[uuid.UUID, str | None]:
    if not actores:
        return {}
    with sesion.conexion.cursor() as cur:
        cur.execute("SELECT a.id, t.nombre FROM gapto.actores_financieros a LEFT JOIN gapto.terceros t "
                    "ON t.id = a.tercero_id WHERE a.id = ANY(%s)", (actores,))
        return dict(cur.fetchall())


def _terceros(sesion, actores: list[uuid.UUID]) -> dict[uuid.UUID, str | None]:
    """actor -> tercero_id (str) o None si el actor no tiene tercero. Solo lectura."""
    if not actores:
        return {}
    with sesion.conexion.cursor() as cur:
        cur.execute("SELECT a.id, a.tercero_id FROM gapto.actores_financieros a WHERE a.id = ANY(%s)", (actores,))
        return {a: (None if t is None else str(t)) for a, t in cur.fetchall()}


def _fechas_origen(sesion, posiciones: list[uuid.UUID]) -> dict[uuid.UUID, str | None]:
    """posicion -> fecha de origen (ISO) o None. Origen = `fecha_inicio_seguimiento` de la posicion: en el alta ordinaria
    es la fecha del hecho que la origina (saldo_apertura 0 y fecha = fecha_hecho); con apertura > 0 (carga legacy) es la
    fecha desde la que se sigue y por tanto una COTA INFERIOR de antiguedad, nunca posterior al origen real. NULL en
    BD (apertura desconocida) -> None: el cliente no marca «+90 dias» ni ordena por antiguedad con ella."""
    if not posiciones:
        return {}
    with sesion.conexion.cursor() as cur:
        cur.execute("SELECT p.entidad_id, p.fecha_inicio_seguimiento FROM gapto.derechos_obligaciones_financieras p "
                    "WHERE p.entidad_id = ANY(%s)", (posiciones,))
        return {e: (None if f is None else str(f)) for e, f in cur.fetchall()}


def leer(sesion, hoy: dt.date, *, rentas_expuestas: bool) -> dict[str, Any]:
    yo = c.actor_self(sesion)
    props = stocks.propiedades(sesion, hoy, yo)
    ctas = stocks.cuentas(sesion, hoy, yo, hoy)
    fins = stocks.financiaciones(sesion, hoy, yo)
    poss, dedup = stocks.posiciones(sesion, hoy, yo, hoy, rentas_expuestas=rentas_expuestas, props=props,
                                    ctas=ctas, fins=fins)
    unicas = list({p.id: p for p in poss}.values())                     # deduplicacion por posicion
    ocultas = [p for p in unicas if p.oculto]
    visibles = [p for p in unicas if p not in ocultas]
    actores = sorted({uuid.UUID(p.detalle["contraparte_actor_id"]) for p in visibles
                      if p.detalle["contraparte_actor_id"] is not None}, key=str)
    nombres = _nombres(sesion, actores)
    terceros = _terceros(sesion, actores)
    origenes = _fechas_origen(sesion, [p.id for p in visibles])

    def _json_posicion(p) -> dict[str, Any]:
        """p.json() + (aditivo, en `detalle`) `tercero_id` de la contraparte y `fecha_origen`; nada existente cambia."""
        j = p.json()
        ca = p.detalle["contraparte_actor_id"]
        j["detalle"] = {**j["detalle"], "tercero_id": None if ca is None else terceros.get(uuid.UUID(ca)),
                        "fecha_origen": origenes.get(p.id)}
        return j

    contrapartes = []
    # contraparte_actor_id es NULLABLE en el contrato fisico (0120): las posiciones sin contraparte (cargas externas) se
    # agrupan al final en una sola entrada con `actor_id` y `nombre` nulos, en lugar de romper la vista (500 INTERNO).
    sin_contraparte = any(p.detalle["contraparte_actor_id"] is None for p in visibles)
    for actor in [*actores, *([None] if sin_contraparte else [])]:
        suyas = [p for p in visibles if p.detalle["contraparte_actor_id"] == (None if actor is None else str(actor))]
        contrapartes.append({
            "actor_id": None if actor is None else str(actor), "nombre": None if actor is None else nombres.get(actor),
            "te_debe": {b: c.agregado_json(c.agregar(
                [p for p in stocks._base(suyas, b) if p.detalle["tipo"] == "DERECHO_COBRO"], b, vacio=c.NO_APLICA))
                for b in c.BASES},
            "debes": {b: c.agregado_json(c.agregar(
                [p for p in stocks._base(suyas, b) if p.detalle["tipo"] == "OBLIGACION_PAGO"], b, vacio=c.NO_APLICA))
                for b in c.BASES},
            "posiciones": [_json_posicion(p) for p in suyas],
            "tercero_id": None if actor is None else terceros.get(actor),     # aditivo (1221 LPATF); None = «Sin dato»
        })
    motivos_exh = ([c.NO_EXPUESTOS] if ocultas else [])                 # 13p-3: causa generica, sin recuento
    return {
        "hoy": str(hoy), "moneda": c.EUR, "reglas": stocks.REGLAS,
        "exhaustivo": not ocultas, "motivos_no_exhaustivo": motivos_exh,
        "te_deben": {b: c.agregado_json(c.agregar(
            [p for p in stocks._base(unicas, b) if p.detalle["tipo"] == "DERECHO_COBRO"], b, vacio=c.NO_APLICA))
            for b in c.BASES},
        "debes": {b: c.agregado_json(c.agregar(
            [p for p in stocks._base(unicas, b) if p.detalle["tipo"] == "OBLIGACION_PAGO"], b, vacio=c.NO_APLICA))
            for b in c.BASES},
        "contrapartes": contrapartes, "deduplicadas": dedup,
    }
