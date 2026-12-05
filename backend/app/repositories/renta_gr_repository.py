# ============================================================
# GAPTO MOBILE 2027
# Fichero: renta_gr_repository.py
# Ruta: backend/app/repositories/renta_gr_repository.py
# Descripcion: F06-04a M2 B2 (RN-17, A2-04; contrato F06-04 E2 §5 GR v0.6.1). Lecturas SIN lock de la cadena
#   fisica del discriminante de GR: previsiones.regla_version_id -> regla_versiones.regla_id ->
#   contratos.regla_renta_id, con la pertenencia (reglas_financieras.entidad_origen_id = ese contrato) y el owner.
#   Solo lee: la clasificacion D1-D6 la hace `previsiones_service.clasificar_renta`, que se llama SIEMPRE con la
#   regla y la prevision ya bloqueadas (regla FU -> prevision FU -> revalidar). El contrato se lee sin lock
#   adicional (nunca se bloquea el contrato despues de la regla). Nunca por nombre, categoria, texto ni marca del DTO.
#   El owner no se pasa: lo fijan RLS y la GUC (`current_setting`).
# Version: 0.2.0 (F06-04a M2 B6, mandato 56f7f138…): `reglas_de_hecho` (cadena D1 desde el hecho:
#   prevision_hechos -> previsiones.regla_version_id -> regla_versiones.regla_id), para RN-16a/RN-16b.
#   0.1.0 (F06-04a M2 B2, mandato 56f7f138…)
# ============================================================

from __future__ import annotations

import uuid
from typing import Any

from app.core.unidad_trabajo import SesionMotor


def regla_y_origen(sesion: SesionMotor, regla_id: uuid.UUID) -> dict[str, Any] | None:
    """Owner de la regla, owner de la sesion y su entidad de origen (tipo y owner, si es visible)."""
    with sesion.conexion.cursor() as cursor:
        cursor.execute(
            "SELECT r.owner_user_id, current_setting('gapto.owner_user_id')::uuid, r.entidad_origen_id, "
            "       eo.tipo_entidad, eo.owner_user_id, "
            "       EXISTS (SELECT 1 FROM gapto.contratos k WHERE k.entidad_id = r.entidad_origen_id) "
            "  FROM gapto.reglas_financieras r "
            "  LEFT JOIN gapto.entidades eo ON eo.id = r.entidad_origen_id "
            " WHERE r.id = %s", (regla_id,))
        fila = cursor.fetchone()
    if fila is None:
        return None
    return dict(zip(("owner_regla", "owner_sesion", "origen_id", "origen_tipo", "origen_owner",
                     "origen_es_contrato"), fila))


def contratos_con_regla_renta(sesion: SesionMotor, regla_id: uuid.UUID) -> list[tuple[uuid.UUID, uuid.UUID | None]]:
    """(contrato, owner de su entidad) de TODOS los contratos visibles cuya regla_renta_id es la regla."""
    with sesion.conexion.cursor() as cursor:
        cursor.execute(
            "SELECT c.entidad_id, e.owner_user_id FROM gapto.contratos c "
            "  LEFT JOIN gapto.entidades e ON e.id = c.entidad_id "
            " WHERE c.regla_renta_id = %s ORDER BY c.entidad_id", (regla_id,))
        return [tuple(f) for f in cursor.fetchall()]


def reglas_de_hecho(sesion: SesionMotor, hecho_id: uuid.UUID) -> list[uuid.UUID]:
    """Reglas (por UUID) de las previsiones a las que el hecho esta vinculado (prevision_hechos). Sin lock."""
    with sesion.conexion.cursor() as cursor:
        cursor.execute(
            "SELECT DISTINCT v.regla_id FROM gapto.prevision_hechos ph "
            "  JOIN gapto.previsiones p ON p.id = ph.prevision_id "
            "  JOIN gapto.regla_versiones v ON v.id = p.regla_version_id "
            " WHERE ph.hecho_id = %s ORDER BY v.regla_id", (hecho_id,))
        return [f[0] for f in cursor.fetchall()]
