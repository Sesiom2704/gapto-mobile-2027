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
# Version: 0.5.0 (F06-04a M2 W5, INSTRUCCION_F06-04_M2_W5_ENMIENDA_RN02 b43fa0c7…; AJ-4): `vinculos_de_prevision`
#   (TODAS las filas de prevision_hechos de una prevision, cualquier estado del hecho): la rama «no congelado» de W5
#   exige 0 vinculos operativos.
# Version: 0.4.0 (F06-04a M2 B8/B7, mandato 56f7f138…; DICTAMEN_M2_LOCK_PERIODO AJ-1): locks FOR UPDATE del contrato y
#   de la regla para W5/W6 (orden contrato FU -> CIERRES -> regla FU), versiones de la regla, foto de sus previsiones
#   (estado, congelacion, hechos ACTIVOS e importe) y excepcion por fecha objetivo. Solo SQL propio de alquileres; sin
#   repositorios de previsiones.
# Version: 0.3.0 (F06-04a M2 B4, mandato 56f7f138…; 0.2.0 B3; 0.1.0 B1)
#   0.3.0 F06-04a M2 B4: `prevision_a_cobrar` devuelve tambien el numero de hechos ACTIVOS vinculados (rama de
#   W4, decidida sin lock y revalidada bajo lock por el servicio) y `contrato_existe` (visible por RLS).
#   0.2.0 F06-04a M2 B3: lecturas y locks de W2/W3 (prevision a cobrar con su categoria y lo conciliado, propiedad
#   FOR SHARE, cuenta FOR NO KEY UPDATE y participaciones de la cuenta en una fecha). Sin escrituras.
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


# ------------------------------------------------------------------ W2/W3 (B3)
def prevision_a_cobrar(sesion: SesionMotor, prevision_id: uuid.UUID) -> dict | None:
    """Lectura SIN lock de la prevision a cobrar: version, estado, regla, fechas, importe esperado, moneda, la
    categoria de su version de regla y lo ya conciliado con hechos ACTIVOS. La comprobacion vinculante del pendiente
    se repite bajo el lock de la prevision (PrevisionesService.vincular_realidad_renta, R-11)."""
    fila = sesion.uno(
        "SELECT p.row_version, p.estado, v.regla_id, p.fecha_objetivo_regla, p.fecha_esperada_desde, "
        "       p.importe_esperado, p.moneda, v.categoria_id, "
        "       (SELECT COALESCE(sum(ph.importe_asignado), 0) FROM gapto.prevision_hechos ph "
        "          JOIN gapto.hechos_financieros h ON h.id = ph.hecho_id "
        "         WHERE ph.prevision_id = p.id AND h.estado = 'ACTIVO'), "
        "       (SELECT count(*) FROM gapto.prevision_hechos ph JOIN gapto.hechos_financieros h "
        "          ON h.id = ph.hecho_id WHERE ph.prevision_id = p.id AND h.estado = 'ACTIVO') "
        "  FROM gapto.previsiones p LEFT JOIN gapto.regla_versiones v ON v.id = p.regla_version_id "
        " WHERE p.id = %s", (prevision_id,))
    if fila is None:
        return None
    return dict(zip(("row_version", "estado", "regla_id", "fecha_objetivo", "fecha_esperada", "importe_esperado",
                     "moneda", "categoria_id", "conciliado", "hechos_activos"), fila))


def contrato_existe(sesion: SesionMotor, contrato_id: uuid.UUID) -> bool:
    """El contrato es visible para el owner (RLS + GUC). Sin lock."""
    return sesion.uno("SELECT 1 FROM gapto.contratos WHERE entidad_id = %s", (contrato_id,)) is not None


def bloquear_propiedad(sesion: SesionMotor, propiedad_id: uuid.UUID) -> bool:
    """FOR SHARE de la entidad PROPIEDAD del owner (solo se vincula, como C-MEJ-01 nivel 2)."""
    return sesion.uno(
        "SELECT e.id FROM gapto.entidades e WHERE e.id = %s AND e.tipo_entidad = 'PROPIEDAD' "
        "AND e.owner_user_id = current_setting('gapto.owner_user_id')::uuid FOR SHARE OF e", (propiedad_id,)) is not None


def bloquear_cuenta(sesion: SesionMotor, cuenta_id: uuid.UUID) -> bool:
    """FOR NO KEY UPDATE de la cuenta (como C-MEJ-01 nivel 3: serializa con el escritor de su titularidad)."""
    return sesion.uno("SELECT id FROM gapto.cuentas WHERE id = %s FOR NO KEY UPDATE", (cuenta_id,)) is not None


def participaciones_cuenta(sesion: SesionMotor, cuenta_id: uuid.UUID, fecha: dt.date) -> list[tuple[uuid.UUID, decimal.Decimal]]:
    """(actor, porcentaje) vigentes de la cuenta en `fecha`, por actor (texto). Sin filas = titularidad no modelada."""
    with sesion.conexion.cursor() as cursor:
        cursor.execute(
            "SELECT actor_id, porcentaje FROM gapto.cuenta_participaciones WHERE cuenta_id = %s "
            "AND vigente_desde <= %s AND (vigente_hasta IS NULL OR vigente_hasta >= %s) ORDER BY actor_id::text",
            (cuenta_id, fecha, fecha))
        return [(f[0], decimal.Decimal(f[1]).quantize(decimal.Decimal("0.0001"))) for f in cursor.fetchall()]


# ------------------------------------------------------------------ W5/W6 (B7/B8)
def bloquear_contrato_fu(sesion: SesionMotor, contrato_id: uuid.UUID) -> bool:
    """AJ-1: contrato FOR UPDATE (la entidad raiz del contrato), primer lock de W5/W6. False si no es visible."""
    return sesion.uno("SELECT 1 FROM gapto.entidades e JOIN gapto.contratos c ON c.entidad_id = e.id "
                      "WHERE e.id = %s FOR UPDATE OF e", (contrato_id,)) is not None


def bloquear_regla_fu(sesion: SesionMotor, regla_id: uuid.UUID) -> int | None:
    """AJ-1: regla FOR UPDATE (mismo modo que reglas_repository.bloquear_regla), tras el advisory CIERRES."""
    fila = sesion.uno("SELECT row_version FROM gapto.reglas_financieras WHERE id = %s FOR UPDATE", (regla_id,))
    return None if fila is None else fila[0]


def versiones_de_regla(sesion: SesionMotor, regla_id: uuid.UUID) -> list[dict]:
    with sesion.conexion.cursor() as cur:
        cur.execute("SELECT id, vigente_desde, vigente_hasta, importe_fijo FROM gapto.regla_versiones "
                    "WHERE regla_id = %s ORDER BY vigente_desde", (regla_id,))
        return [dict(zip(("id", "vigente_desde", "vigente_hasta", "importe_fijo"), f)) for f in cur.fetchall()]


def foto_previsiones(sesion: SesionMotor, regla_id: uuid.UUID) -> list[dict]:
    """Todas las previsiones de la regla (cualquier version), por fecha objetivo y id."""
    with sesion.conexion.cursor() as cur:
        cur.execute(
            "SELECT p.id, p.fecha_objetivo_regla, p.estado, p.recalculo_automatico, p.importe_esperado, p.row_version, "
            "       (SELECT count(*) FROM gapto.prevision_hechos ph JOIN gapto.hechos_financieros h "
            "          ON h.id = ph.hecho_id WHERE ph.prevision_id = p.id AND h.estado = 'ACTIVO') "
            "  FROM gapto.previsiones p JOIN gapto.regla_versiones v ON v.id = p.regla_version_id "
            " WHERE v.regla_id = %s ORDER BY p.fecha_objetivo_regla, p.created_at, p.id", (regla_id,))
        return [dict(zip(("id", "fecha_objetivo", "estado", "recalculo_automatico", "importe", "row_version",
                          "hechos_activos"), f)) for f in cur.fetchall()]


def excepcion_de(sesion: SesionMotor, regla_id: uuid.UUID, fecha_objetivo: dt.date) -> dict | None:
    fila = sesion.uno("SELECT id, importe_override, omitida FROM gapto.regla_excepciones "
                      "WHERE regla_id = %s AND fecha_objetivo = %s", (regla_id, fecha_objetivo))
    return None if fila is None else dict(zip(("id", "importe_override", "omitida"), fila))


def vinculos_de_prevision(sesion: SesionMotor, prevision_id: uuid.UUID) -> int:
    """W5 (AJ-4): numero de vinculos prevision-hecho, con el hecho en cualquier estado."""
    return sesion.uno("SELECT count(*) FROM gapto.prevision_hechos WHERE prevision_id = %s", (prevision_id,))[0]
