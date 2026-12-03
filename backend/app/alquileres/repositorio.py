# ============================================================
# GAPTO MOBILE 2027
# Fichero: repositorio.py
# Ruta: backend/app/alquileres/repositorio.py
# Descripcion: SQL propio de los writers de renta de F06-04a. El owner nunca se pasa: lo fijan RLS y la GUC.
#   - `asignar_regla_renta`: UNICO escritor de `contratos.regla_renta_id` en la app (W1, R-01). Solo de NULL a la
#     regla nueva (la condicion `regla_renta_id IS NULL` va en el propio UPDATE: si otra transaccion la hubiera
#     fijado, 0 filas y W1 aborta). `regla_renta_id` es inmutable dentro del alcance (contrato E2 §5 GR v0.6.1).
#   - Lecturas de las previsiones de una regla (verificacion del estado resultante de W1, paso 8).
#   app.contratos no escribe renta (test_299); este modulo no es de app.contratos.
# Version: 0.1.0 (F06-04a M2 B1, mandato 56f7f138…)
# ============================================================

from __future__ import annotations

import datetime as dt
import decimal
import uuid

from app.core.unidad_trabajo import SesionMotor


def asignar_regla_renta(sesion: SesionMotor, contrato_id: uuid.UUID, regla_id: uuid.UUID) -> bool:
    """`contratos.regla_renta_id` = regla, solo si era NULL. True si escribio la fila."""
    fila = sesion.uno(
        "UPDATE gapto.contratos SET regla_renta_id = %s WHERE entidad_id = %s AND regla_renta_id IS NULL "
        "RETURNING entidad_id", (regla_id, contrato_id))
    return fila is not None


def previsiones_de_regla(sesion: SesionMotor, regla_id: uuid.UUID) -> list[tuple[dt.date, dt.date, decimal.Decimal, str]]:
    """(fecha_objetivo_regla, fecha_esperada_desde, importe_esperado, estado) de las previsiones de la regla, por
    fecha objetivo. Sin lock: se llama dentro de la UdT que las acaba de crear."""
    with sesion.conexion.cursor() as cursor:
        cursor.execute(
            "SELECT p.fecha_objetivo_regla, p.fecha_esperada_desde, p.importe_esperado, p.estado "
            "FROM gapto.previsiones p JOIN gapto.regla_versiones v ON v.id = p.regla_version_id "
            "WHERE v.regla_id = %s ORDER BY p.fecha_objetivo_regla", (regla_id,))
        return [tuple(f) for f in cursor.fetchall()]
