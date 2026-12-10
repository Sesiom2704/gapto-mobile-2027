# ============================================================
# GAPTO MOBILE 2027
# Fichero: test_021_b18_delete_realidad_financiera.py
# Ruta: tests/database/test_021_b18_delete_realidad_financiera.py
# Descripción: Verifica F03-01-B18 (migration 0200): gapto_runtime pierde
#              el DELETE directo sobre las 17 tablas de realidad financiera
#              y conciliación (Bucket A de D-086), conservando SELECT,
#              INSERT y UPDATE sobre todas ellas.
#
#              Comprueba también lo que NO debe cambiar: los Buckets B y C
#              siguen con DELETE porque su decisión está pendiente, las
#              tablas de configuración y planificación lo conservan, y
#              gapto_owner no se ve afectado.
#
# PRECONDICIÓN: requiere F03-01-B16 (migration 0190) para poder asumir
#              gapto_runtime. Ver test_020.
# Versión: 0.3.1  -- F06-01 B0 (F06-D002): la matriz efectiva es finita POR HEAD: DELETE 48 hasta
#     0350 y 41 en 0351 (PB0-09 opcion B). El alcance de B18 no cambia.
# Versión: 0.3.0  -- SUCESORA 0320 / D-183 + D-186. B18 NO se revoca ni se
#                   revierte: sigue siendo cierta su afirmación de que la
#                   realidad financiera no admite hard-delete indiscriminado.
#                   Lo que cambia es el reparto dentro de su propio Bucket A:
#                   once de las diecisiete son hijas o puentes SIN LIFECYCLE
#                   cuya retirada es la única corrección honesta de un error
#                   de captura (INV-07), y 0320 les devuelve DELETE. Las seis
#                   restantes —las dos raíces con ACTIVO/ANULADO y los cuatro
#                   snapshots o calendarios históricos— conservan la
#                   revocación de B18 intacta. La matriz pasa a
#                   SELECT 80 / INSERT 74 / UPDATE 68 / DELETE 48.
#                   El conteo exacto se mantiene a propósito: si alguien mueve
#                   la política de borrado, este test debe romperse y obligar a
#                   una decisión, nunca adaptarse en silencio.
# Versión: 0.2.1  -- 0286: matriz SELECT 80 / INSERT 74 / UPDATE 68 / DELETE 36.
# Versión: 0.2.0  -- B21 cierra D-086: DELETE pasa de 50 a 36 y la muestra de
#                   control pasa a las tres tablas que lo conservan a proposito.
#                   v0.1.1: corrige SET LOCAL parametrizado por set_config().
# ============================================================

from __future__ import annotations

import psycopg
import pytest
from sucesora_0357 import TABLAS_0357, head_0357  # noqa: E402,F401  (L-06-A1)

# Bucket A de D-086 que CONSERVA la revocación de B18 tras 0320.
#   - hechos_financieros y movimientos_tesoreria tienen lifecycle propio
#     ACTIVO/ANULADO: D-186 §1 confirma que OP-03 cubre el alta que nunca
#     debió existir, así que no les falta ninguna capacidad.
#   - los cuatro restantes son snapshots o calendarios históricos
#     (D-043/D-044/D-045/D-046): no se corrigen borrando.
SIN_DELETE = (
    "hechos_financieros",
    "movimientos_tesoreria",
    "cierres_mensuales",
    "financiacion_cuotas",
    "inversion_valoraciones",
    "propiedad_valoraciones",
)

# Bucket A de D-086 al que 0320 devuelve DELETE (D-183). Son las once que B18
# clasificó como hijas o puentes: la propia cabecera de 0200 dejó anotado como
# CONSECUENCIA OPERATIVA CONOCIDA que eliminar un vínculo sobrante dejaba de
# ser posible. F04-06 demostró el caso funcional que aquella nota preveía.
DEVUELTO_POR_0320 = (
    "hecho_efectos",
    "efecto_atribuciones",
    "hecho_aportaciones_pago",
    "hecho_movimientos_tesoreria",
    "hecho_entidades",
    "hecho_participantes",
    "hecho_terceros",
    "hecho_magnitudes",
    "hecho_relaciones",
    "transferencias",
    "inversion_asignaciones_efecto",
)

# Las diecisiete de B18 siguen siendo diecisiete: 0320 no amplía el Bucket A.
BUCKET_A = SIN_DELETE + DEVUELTO_POR_0320

# Muestra representativa de lo que B18 deliberadamente NO toca.
CON_DELETE = (
    # Bucket D1 — configuración del usuario
    "acciones_rapidas", "plantillas_registro", "preferencias_ui", "etiquetas", "hecho_etiquetas",
    # Bucket D3 — previsión y planificación, no realidad
    "presupuestos", "presupuesto_lineas", "previsiones", "reglas_financieras",
    # Buckets B y C ya resueltos por B21: aquí solo quedan las que conservan
    # DELETE de forma deliberada (D-105), para detectar un exceso de alcance.
    "entidades", "cuentas", "propiedades",
)


def _priv(db: psycopg.Connection, rol: str, tabla: str, priv: str) -> bool:
    with db.cursor() as cursor:
        cursor.execute(
            "SELECT pg_catalog.has_table_privilege(%s, %s, %s)",
            (rol, f"gapto.{tabla}", priv),
        )
        (resultado,) = cursor.fetchone()
    return resultado


def _cuenta(db: psycopg.Connection, rol: str, priv: str) -> int:
    with db.cursor() as cursor:
        cursor.execute("""
            SELECT count(*) FROM pg_catalog.pg_class c
              JOIN pg_catalog.pg_namespace n ON n.oid = c.relnamespace
              CROSS JOIN LATERAL pg_catalog.aclexplode(c.relacl) AS acl
              JOIN pg_catalog.pg_roles r ON r.oid = acl.grantee
             WHERE n.nspname='gapto' AND c.relkind='r'
               AND r.rolname=%s AND acl.privilege_type=%s
        """, (rol, priv))
        (total,) = cursor.fetchone()
    return total


def test_b18_bucket_a_sigue_siendo_de_diecisiete() -> None:
    """0320 reparte dentro del Bucket A; no lo amplía ni lo reduce."""
    assert len(BUCKET_A) == 17
    assert len(set(BUCKET_A)) == 17


@pytest.mark.parametrize("tabla", SIN_DELETE)
def test_b18_bucket_a_sin_delete(db: psycopg.Connection, tabla: str) -> None:
    assert _priv(db, "gapto_runtime", tabla, "DELETE") is False, (
        f"{tabla} es realidad financiera con lifecycle o snapshot histórico: "
        "D-068 no admite hard-delete directo y D-183 no se lo devuelve"
    )


@pytest.mark.parametrize("tabla", DEVUELTO_POR_0320)
def test_b18_hijas_sin_lifecycle_recuperan_delete(db: psycopg.Connection, tabla: str) -> None:
    """SUCESORA 0320 / D-183. B18 revocó y dejó anotada la pérdida; F04-06
    demostró el caso legítimo e INV-07 prohíbe resolverlo con un hecho
    compensatorio ficticio. El detalle del nuevo contrato vive en test_041.
    """
    assert _priv(db, "gapto_runtime", tabla, "DELETE") is True, (
        f"{tabla} es hija o puente sin lifecycle: 0320 le devuelve DELETE"
    )


@pytest.mark.parametrize("tabla", BUCKET_A)
def test_b18_bucket_a_conserva_lectura_y_correccion(db: psycopg.Connection, tabla: str) -> None:
    """Revocar DELETE no puede convertir estas tablas en inertes.

    La corrección de un error de captura sigue siendo una edición auditada
    (D-040), así que UPDATE debe permanecer.
    """
    for priv in ("SELECT", "INSERT", "UPDATE"):
        assert _priv(db, "gapto_runtime", tabla, priv) is True, (
            f"{tabla} debe conservar {priv}"
        )


@pytest.mark.parametrize("tabla", CON_DELETE)
def test_b18_no_desborda_su_alcance(db: psycopg.Connection, tabla: str) -> None:
    """B18 cubre solo el Bucket A; B y C siguen pendientes de decisión."""
    assert _priv(db, "gapto_runtime", tabla, "DELETE") is True, (
        f"{tabla} está fuera del alcance de B18 y no debía perder DELETE"
    )


def _head_0351(db: psycopg.Connection) -> bool:
    """F06-D002: 0351 aplicada (marca: hecho_efectos.causa_valor_activo)."""
    return db.execute(
        "SELECT EXISTS (SELECT 1 FROM pg_catalog.pg_attribute WHERE attrelid = "
        "'gapto.hecho_efectos'::regclass AND attname = 'causa_valor_activo' "
        "AND NOT attisdropped)"
    ).fetchone()[0]


def test_b18_matriz_efectiva_de_runtime(db: psycopg.Connection) -> None:
    """SELECT 80 / INSERT 74 / UPDATE 68 / DELETE 48."""
    # SUCESORA 0320 / D-183: las once hijas y puentes del Bucket A más
    # efecto_cuentas (0286) recuperan DELETE. 36 + 12 = 48.
    # SUCESORA 0357 (L-06-A1, local): +2 tablas con SELECT/INSERT; DELETE sin cambio.
    assert _cuenta(db, "gapto_runtime", "SELECT") == (82 if head_0357(db) else 80)
    assert _cuenta(db, "gapto_runtime", "INSERT") == (76 if head_0357(db) else 74)
    assert _cuenta(db, "gapto_runtime", "UPDATE") == 68
    # F06-D002 / 0351 (PB0-09 opcion B): siete tablas sin lifecycle de borrado
    # pierden DELETE; ninguna del Bucket A de B18 cambia. 48 - 7 = 41.
    assert _cuenta(db, "gapto_runtime", "DELETE") == (41 if _head_0351(db) else 48)


def test_b18_no_afecta_a_owner_ni_backup(db: psycopg.Connection) -> None:
    assert _priv(db, "gapto_owner", "hechos_financieros", "DELETE") is True
    assert _cuenta(db, "gapto_backup", "SELECT") == (82 if head_0357(db) else 80)
    for priv in ("INSERT", "UPDATE", "DELETE"):
        assert _cuenta(db, "gapto_backup", priv) == 0


def test_b18_delete_real_denegado(db: psycopg.Connection) -> None:
    """Prueba efectiva, no lectura del ACL."""
    with db.cursor() as cursor:
        cursor.execute("BEGIN")
        try:
            cursor.execute("SET LOCAL ROLE gapto_runtime")
            cursor.execute("SELECT set_config('gapto.owner_user_id', %s, true)", ("b18a0000-0000-4000-8000-000000000001",))
            with pytest.raises(psycopg.errors.InsufficientPrivilege):
                cursor.execute(
                    "DELETE FROM gapto.hechos_financieros WHERE id = %s",
                    ("b18a0000-0000-4000-8000-000000000001",),
                )
        finally:
            cursor.execute("ROLLBACK")


def test_b18_delete_permitido_donde_procede(db: psycopg.Connection) -> None:
    """Una etiqueta del usuario sigue siendo borrable: no es realidad financiera."""
    with db.cursor() as cursor:
        cursor.execute("BEGIN")
        try:
            cursor.execute("SET LOCAL ROLE gapto_runtime")
            cursor.execute("SELECT set_config('gapto.owner_user_id', %s, true)", ("b18a0000-0000-4000-8000-000000000001",))
            cursor.execute(
                "DELETE FROM gapto.etiquetas WHERE id = %s",
                ("b18a0000-0000-4000-8000-000000000001",),
            )
            afectadas = cursor.rowcount
        finally:
            cursor.execute("ROLLBACK")
    assert afectadas == 0  # no hay fila; lo relevante es que no lanzó 42501


def test_b18_d086_cerrado(db: psycopg.Connection) -> None:
    """D-086 cerrado por B21 y repartido por D-183: quedan 48 tablas con DELETE.

    Si este número cambia, es que alguien ha movido la política de borrado.
    Debe actualizarse aquí y en la documentación canónica, nunca silenciarse.
    F06-D002 / 0351: 41 (DB_Schema y expediente F06 lo registran).
    """
    assert _cuenta(db, "gapto_runtime", "DELETE") == (41 if _head_0351(db) else 48)
