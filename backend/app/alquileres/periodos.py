# ============================================================
# GAPTO MOBILE 2027
# Fichero: periodos.py
# Ruta: backend/app/alquileres/periodos.py
# Descripcion: «Lock de periodo» de W5 (prorroga) y W6 (terminacion) segun el DICTAMEN_M2_LOCK_PERIODO (afad59f8…)
#   AJ-1 y la decision …04d (opcion a). Dentro de la MISMA transaccion y conexion del writer, y en este orden:
#     contrato FOR UPDATE (lo toma el writer) -> pg_advisory_xact_lock(hashtext('gapto:CIERRES'), hashtext(owner)) ->
#     enumeracion y comprobacion de periodos (sentencia POSTERIOR al advisory) -> regla FOR UPDATE -> previsiones.
#   El advisory es el mismo que toma el CONSTRAINT TRIGGER diferido de 0280 (fn_check_cadena_sustitucion, l.495) al
#   confirmar cualquier INSERT/UPDATE de identidad de `cierres_mensuales`: un cierre que confirma antes se ve aqui
#   (READ COMMITTED: cada sentencia toma su snapshot despues de obtener el lock) y uno posterior espera a este writer.
#   La comprobacion elige PRIMERO la version vigente de cada intervalo (max version_cierre por owner y periodo) y
#   evalua DESPUES su estado: un intervalo cuya version vigente es REABIERTO no bloquea aunque una anterior fuera
#   CERRADO. Se exige READ COMMITTED (se comprueba). Sin DDL. RN-CIERRES-01 y la extension de F04-D058
#   (contrato -> CIERRES -> regla) se registran en el D-200 (AJ-2).
# Version: 0.1.0 (F06-04a M2 B7/B8, mandato 56f7f138…; INSTRUCCION_F06-04_M2_REANUDACION 38f47321…)
# ============================================================

from __future__ import annotations

import datetime as dt

from app.core.unidad_trabajo import SesionMotor

CLAVE_CIERRES = "gapto:CIERRES"


class AislamientoNoAdmitido(RuntimeError):
    """W5/W6 solo se ejecutan en READ COMMITTED (AJ-1)."""


def exigir_read_committed(sesion: SesionMotor) -> None:
    nivel = sesion.uno("SELECT current_setting('transaction_isolation')")[0]
    if nivel != "read committed":
        raise AislamientoNoAdmitido(f"W5/W6 exigen READ COMMITTED (es {nivel})")


def tomar_advisory_cierres(sesion: SesionMotor) -> None:
    """La MISMA clave que el trigger de 0280: (hashtext('gapto:CIERRES'), hashtext(owner_uuid::text))."""
    sesion.uno("SELECT pg_advisory_xact_lock(hashtext('gapto:CIERRES'), "
               "hashtext(current_setting('gapto.owner_user_id')::uuid::text))")


def meses_cerrados(sesion: SesionMotor, meses: list[dt.date]) -> list[dt.date]:
    """Meses afectados (dias 1) cubiertos por un intervalo cuya version VIGENTE esta CERRADO. Sentencia unica,
    posterior al advisory."""
    if not meses:
        return []
    with sesion.conexion.cursor() as cur:
        cur.execute(
            "WITH m AS (SELECT x::date AS desde, (x + interval '1 month' - interval '1 day')::date AS hasta "
            "             FROM unnest(%s::date[]) AS x), "
            "     vigentes AS (SELECT DISTINCT ON (c.periodo_desde, c.periodo_hasta) "
            "                         c.periodo_desde, c.periodo_hasta, c.estado "
            "                    FROM gapto.cierres_mensuales c "
            "                   WHERE c.owner_user_id = current_setting('gapto.owner_user_id')::uuid "
            "                   ORDER BY c.periodo_desde, c.periodo_hasta, c.version_cierre DESC) "
            "SELECT DISTINCT m.desde FROM m JOIN vigentes v "
            "    ON v.periodo_desde <= m.hasta AND v.periodo_hasta >= m.desde "
            " WHERE v.estado = 'CERRADO' ORDER BY 1", (sorted(set(meses)),))
        return [f[0] for f in cur.fetchall()]


def bloquear_y_comprobar(sesion: SesionMotor, meses: list[dt.date]) -> list[dt.date]:
    """AJ-1 (tras el lock del contrato): READ COMMITTED, advisory CIERRES y, DESPUES, la lectura de cierres."""
    exigir_read_committed(sesion)
    tomar_advisory_cierres(sesion)
    return meses_cerrados(sesion, meses)
