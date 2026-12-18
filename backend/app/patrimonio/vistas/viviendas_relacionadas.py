# ============================================================
# GAPTO MOBILE 2027
# Fichero: viviendas_relacionadas.py
# Ruta: backend/app/patrimonio/vistas/viviendas_relacionadas.py
# Descripcion: L-PAT-VIV-SIN-PROP · S-B3UI-04 (contrato de lectores PAT v0.9 §3.3; P-08 = a, P-17 = a). Solo lectura.
#   Universo = las propiedades del owner por RLS (sin ampliar RLS ni GRANT), a la fecha de la foto. Participacion propia
#   con `comun.porcentaje_propio` (la de L-PAT-A):
#     - 0 % conocido (vigentes sin el actor propio, o con el al 0 %)  -> `a9` («0 %»; D3 abre su ficha).
#     - > 0 % conocido                                                 -> `mis_viviendas` (no entra en A9).
#     - desconocida (sin participaciones vigentes)                     -> SOLO `mis_viviendas`, marcada
#                                                                         `participacion: {estado: DESCONOCIDO, pct: null}`.
#     - fuera de la ventana de tenencia (adquirida despues de D o salida <= D) -> en ninguna. Una `fecha_adquisicion`
#       nula NO excluye por tenencia.
#   La ausencia de participaciones nunca se convierte en cero. Los conjuntos `a9` y `mis_viviendas` son disjuntos y su
#   union es el universo. Ninguna relacion de gastos o contratos hace visible una vivienda (T-REN: sin rentas aqui).
#   Superficie: ruta propia `GET /v1/patrimonio/viviendas-relacionadas` (una de las dos alternativas del paso 0; sin
#   cambiar el neto ni el DTO de L-PAT-A).
# Version: 0.1.0 (F06 1217i PAT · ficha 04)
# ============================================================

from __future__ import annotations

import datetime as dt
import uuid
from decimal import Decimal
from typing import Any

from app.patrimonio.vistas import comun as c

REGLAS = "PAT-VIV-SIN-PROP v0.1.0"


def clasificar(pct: Decimal | None) -> tuple[str, dict[str, Any]]:
    """(grupo, participacion) de una vivienda segun su participacion propia a la fecha de la foto."""
    if pct is None:
        return "mis_viviendas", {"estado": c.DESCONOCIDO, "pct": None}
    if pct <= 0:
        return "a9", {"estado": c.CONOCIDO, "pct": str(Decimal(0))}
    return "mis_viviendas", {"estado": c.CONOCIDO, "pct": str(pct)}


def en_tenencia(adquisicion: dt.date | None, salida: dt.date | None, d: dt.date) -> bool:
    """Una adquisicion desconocida no equivale a estar fuera de tenencia."""
    return not ((adquisicion is not None and adquisicion > d) or (salida is not None and salida <= d))


def agrupar(propiedades: list[tuple], parts: dict[uuid.UUID, list[tuple]], yo: uuid.UUID | None,
            d: dt.date) -> dict[str, list[dict[str, Any]]]:
    """`propiedades` = (id, nombre, fecha_adquisicion, fecha_salida_patrimonio)."""
    grupos: dict[str, list[dict[str, Any]]] = {"a9": [], "mis_viviendas": []}
    for pid, nombre, adq, sal in sorted(propiedades, key=lambda p: (p[1] or "", str(p[0]))):
        if not en_tenencia(adq, sal, d):
            continue
        grupo, participacion = clasificar(c.porcentaje_propio(parts.get(pid, []), yo, d))
        grupos[grupo].append({"propiedad_id": str(pid), "nombre": nombre, "participacion": participacion})
    return grupos


def leer(sesion, d: dt.date, hoy: dt.date) -> dict[str, Any]:
    if d > hoy:
        return {"fecha": str(d), "hoy": str(hoy), "estado": c.NO_APLICA, "motivo": "NO_OBSERVADO", "reglas": REGLAS}
    with sesion.conexion.cursor() as cur:
        cur.execute("SELECT e.id, e.nombre, p.fecha_adquisicion, p.fecha_salida_patrimonio FROM gapto.entidades e "
                    "JOIN gapto.propiedades p ON p.entidad_id = e.id ORDER BY e.id")
        props = cur.fetchall()
    parts = c.participaciones(sesion, "entidad_participaciones", "entidad_id", [p[0] for p in props])
    grupos = agrupar(props, parts, c.actor_self(sesion), d)
    return {"fecha": str(d), "hoy": str(hoy), "reglas": REGLAS, "viviendas": grupos["a9"],
            "mis_viviendas": grupos["mis_viviendas"]}
