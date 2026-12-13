# ============================================================
# GAPTO MOBILE 2027
# Fichero: igualdad_reparto.py
# Ruta: backend/app/comun/igualdad_reparto.py
# Descripcion: P-3 · nucleo COMUN de la igualdad de repartos (contrato tanda A §A2.2 R-A2-04; dictamen 33 STOP-09 y
#   AJ-C33-08; H-06). Extraido de alquileres/cobro.py (W2/W3, evaluar_cobro) para que lo usen W2/W3 y Saldar sin que
#   Saldar dependa de simbolos privados de alquileres:
#   - conjunto(partes): conjunto canonico {(actor, porcentaje)} en decimal de 4 cifras, ordenado por actor (texto);
#   - reparto_cuenta(sesion, cuenta_id, fecha): ese conjunto para la cuenta en la fecha (filas vigentes de
#     cuenta_participaciones, lectura de alquileres.repositorio.participaciones_cuenta);
#   - coincide(cuenta, titularidad): la igualdad EXACTA del conjunto completo, sin tolerancia (RN-05b); una cuenta sin
#     filas nunca coincide (G-01-e).
#   Funciones puras o de solo lectura: no toman locks ni cambian el orden de adquisicion de ningun consumidor (cada
#   consumidor las llama bajo sus propios locks, como antes). No conocen codigos de rechazo: cada consumidor decide su
#   rechazo tipado (W2/W3: CUENTA_REPARTO_DISTINTO / REPARTO_PERIODO_DISTINTO con detalle; Saldar:
#   CUENTA_REPARTO_DISTINTO con las posiciones).
# Version: 0.1.0 (S-AUD-1 F2 · B2 · H-06 / STOP-09, AJ-C33-08)
# ============================================================

from __future__ import annotations

import datetime as dt
import uuid
from decimal import Decimal

Conjunto = list[tuple[uuid.UUID, Decimal]]


def conjunto(partes) -> Conjunto:
    """Conjunto canonico {(actor, porcentaje)}: porcentaje en decimal de 4 cifras, ordenado por actor (texto)."""
    return sorted(((a, Decimal(p).quantize(Decimal("0.0001"))) for a, p in partes), key=lambda x: str(x[0]))


def reparto_cuenta(sesion, cuenta_id: uuid.UUID, fecha: dt.date) -> Conjunto:
    """Reparto de la cuenta en `fecha` como conjunto canonico (vacio = titularidad no modelada)."""
    from app.alquileres import repositorio as repo_alq
    return conjunto(repo_alq.participaciones_cuenta(sesion, cuenta_id, fecha))


def coincide(cuenta: Conjunto, titularidad: Conjunto) -> bool:
    """Igualdad exacta del conjunto completo; una cuenta sin filas nunca coincide (G-01-e)."""
    return bool(cuenta) and cuenta == titularidad
