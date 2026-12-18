# ============================================================
# GAPTO MOBILE 2027
# Fichero: actores.py
# Ruta: backend/app/alquileres/actores.py
# Descripcion: Vista actor -> tercero de F06-04a M3 (contrato M3 v0.4 §2 L-ACT y §3 E-M3-02). SOLO lectura y sin lock.
#   Resuelve UNICAMENTE actores que el llamador ya tiene autorizados (los del cobro visible, la titularidad de una vivienda
#   o el reparto de una cuenta ya autorizadas bajo runtime): no es un mecanismo generico de resolucion de actores.
#   `propio` = actor self del owner; sin correspondencia visible con un tercero, `tercero_id` = None.
#   Lo usan el detalle tipado de CUENTA_REPARTO_DISTINTO / REPARTO_PERIODO_DISTINTO (cobro.evaluar_cobro) y las
#   lecturas de rentas (app.alquileres.lecturas). Sin escritura.
# Version: 0.1.0 (F06-04a M3, mandato 0e9c3045…, contrato v0.4 cc3e8185…)
# ============================================================

from __future__ import annotations

import datetime as dt
import decimal
import uuid
from typing import Any

from app.core.unidad_trabajo import SesionMotor
from app.propiedades import repositorio as repo_prop

D = decimal.Decimal
NOMBRE_PROPIO = "Tú"


def actores_vista(sesion: SesionMotor, actores: list[uuid.UUID]) -> list[dict[str, Any]]:
    """[{actor_id, propio, tercero_id, nombre}] en el orden recibido y sin repetidos."""
    yo = repo_prop.actor_self(sesion)
    vistos: dict[uuid.UUID, dict[str, Any]] = {}
    for a in actores:
        if a in vistos:
            continue
        fila = sesion.uno("SELECT a.tercero_id, t.nombre FROM gapto.actores_financieros a "
                          "LEFT JOIN gapto.terceros t ON t.id = a.tercero_id WHERE a.id = %s", (a,))
        propio = a == yo
        visible = fila is not None and fila[0] is not None and fila[1] is not None
        vistos[a] = {"actor_id": a, "propio": propio, "tercero_id": fila[0] if visible else None,
                     "nombre": NOMBRE_PROPIO if propio else (fila[1] if visible else None)}
    return list(vistos.values())


def partes_vista(sesion: SesionMotor, partes: list[tuple[uuid.UUID, D]]) -> list[dict[str, Any]]:
    """Reparto [(actor, %)] -> [{actor_id, propio, tercero_id, nombre, porcentaje}] (porcentaje con 4 decimales)."""
    nombres = {x["actor_id"]: x for x in actores_vista(sesion, [a for a, _ in partes])}
    return [{**nombres[a], "porcentaje": str(D(p).quantize(D("0.0001")))} for a, p in partes]


def detalle_repartos(sesion: SesionMotor, *, cuenta: list[tuple[uuid.UUID, D]], fecha_cuenta: dt.date,
                     vivienda: list[tuple[uuid.UUID, D]], fecha_vivienda: dt.date) -> dict[str, Any]:
    """E-M3-02: los dos repartos comparados, cada uno con SU fecha de referencia. Se forma DESPUES de autorizar cuenta,
    contrato y vivienda (el escritor ya tiene sus locks; la admision solo evalua objetos visibles)."""
    return {"cuenta": {"fecha": fecha_cuenta, "partes": partes_vista(sesion, cuenta)},
            "vivienda": {"fecha": fecha_vivienda, "partes": partes_vista(sesion, vivienda)}}
