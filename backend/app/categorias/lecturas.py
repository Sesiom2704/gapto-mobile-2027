# ============================================================
# GAPTO MOBILE 2027
# Fichero: lecturas.py
# Ruta: backend/app/categorias/lecturas.py
# Descripcion: Lecturas del arbol de categorias para F05-01 (S3). Solo
#   lectura, bajo gapto_runtime y RLS del tenant.
#
#   - `arbol`: TODAS las categorias del owner, incluidas las deshabilitadas,
#     marcadas como tales. La historia no filtra por `enabled` (D-198); la
#     selectabilidad la decide la UI con la guarda C-a como autoridad final.
#     `icon_key` se devuelve tal cual: NULL significa fallback neutro (C08) y
#     su escritura no esta autorizada hasta que F09 publique la lista cerrada
#     del Design System (Q4).
#   - `uso_por_naturaleza`: efectos de hechos ACTIVOS que referencian la
#     categoria, por naturaleza. Es la informacion que C06 exige mostrar antes
#     de confirmar un cambio de `ambito`.
#   Orden estable: `orden`, `nombre`, `id`. El orden no es identidad.
#
#   v0.2.0 (F05-01, S6-C07; F05-D014 §28.2 AJ-C07-08): cada nodo de `arbol`
#   incluye sus magnitudes (magnitud_id, nombre, obligatoria, orden, enabled,
#   unidad_default, precision_decimales, row_version de la magnitud),
#   ordenadas por orden de la asociacion -> nombre -> id, mas `capturable`
#   (false si alguna asociacion OBLIGATORIA apunta a una magnitud
#   deshabilitada o no visible) y `motivo_no_capturable` (None o
#   MAGNITUD_OBLIGATORIA_NO_DISPONIBLE). Una opcional deshabilitada NO hace la
#   categoria no capturable. `capturable` no sustituye a `enabled` ni a
#   `ambito`, y esta lectura nunca es autoridad de persistencia: decide C07
#   dentro de la transaccion del registro (captura_magnitudes.py). Sin locks.
#
#   v0.3.0 (F05-01 S7-MAG (F05-D020 D-MAG-04)): cada magnitud de `arbol`
#   incluye `asociacion_id` (PK de la fila de categoria_magnitudes), la
#   identidad estable que los comandos de asociaciones exigen bajo lock. Campo
#   aditivo: ni el orden ni `capturable` cambian.
#
#   v0.4.0 (F06 T2-F06 CAT-VIV N1; 0353): `arbol` devuelve `asociada_vivienda` (campo aditivo; la marca
#   de la categoria elegida, sin herencia).
#
#   v0.5.0 (F06-04a M2 B1; RN-14, RN-13, T5 op 3 y op 13): `en_rama_alquiler` (la categoria o algun ancestro, a
#   cualquier profundidad, tiene codigo 'ALQUILER'; nunca por nombre, G-13-a) y `codigo_rama_alquiler` (constante).
#   Lectura sin lock: quien necesite estabilidad la llama bajo el advisory CATEGORIAS (W1, A7 de RN-13).
#   `raiz_alquiler` (la categoria del owner con ese codigo) y `categoria_admite_renta` (W1: habilitada, con
#   INGRESO y dentro de la rama).
# Version: 0.5.0
# ============================================================

from __future__ import annotations

import uuid
from typing import Any

from app.core.errores import CodigoError, ErrorMotor
from app.core.unidad_trabajo import SesionMotor

_COLUMNAS = (
    "id",
    "parent_id",
    "nombre",
    "codigo",
    "ambito",
    "enabled",
    "orden",
    "icon_key",
    "presupuestable_default",
    "row_version",
    "asociada_vivienda",
)


MOTIVO_OBLIGATORIA_NO_DISPONIBLE = "MAGNITUD_OBLIGATORIA_NO_DISPONIBLE"

#: F06-04a (RN-14; T5 op 13): la rama de renta se identifica por este CODIGO del ancestro, nunca por el nombre.
CODIGO_RAMA_ALQUILER = "ALQUILER"


def en_rama_alquiler(sesion: SesionMotor, categoria_id: uuid.UUID) -> bool:
    """True si la categoria o cualquiera de sus ancestros (toda la ascendencia) tiene codigo 'ALQUILER'.

    Recorre `parent_id` hacia arriba en el owner del contexto (RLS + GUC). G-13-a: por codigo, nunca por nombre.
    """
    fila = sesion.uno(
        """
        WITH RECURSIVE asc_(id, parent_id, codigo, prof) AS (
            SELECT c.id, c.parent_id, c.codigo, 0 FROM gapto.categorias_financieras c
             WHERE c.id = %s AND c.owner_user_id = current_setting('gapto.owner_user_id')::uuid
            UNION ALL
            SELECT p.id, p.parent_id, p.codigo, a.prof + 1 FROM gapto.categorias_financieras p
              JOIN asc_ a ON p.id = a.parent_id
             WHERE p.owner_user_id = current_setting('gapto.owner_user_id')::uuid AND a.prof < 1000
        )
        SELECT EXISTS (SELECT 1 FROM asc_ WHERE codigo = %s)
        """,
        (categoria_id, CODIGO_RAMA_ALQUILER),
    )
    return bool(fila and fila[0])


def raiz_alquiler(sesion: SesionMotor) -> dict[str, Any] | None:
    """La categoria del owner con codigo 'ALQUILER' (unica por owner), o None. Sin lock."""
    fila = sesion.uno(
        "SELECT id, row_version, enabled, ambito FROM gapto.categorias_financieras "
        "WHERE codigo = %s AND owner_user_id = current_setting('gapto.owner_user_id')::uuid",
        (CODIGO_RAMA_ALQUILER,))
    return None if fila is None else dict(zip(("id", "row_version", "enabled", "ambito"), fila))


def categoria_admite_renta(sesion: SesionMotor, categoria_id: uuid.UUID) -> bool:
    """F06-04a W1: la categoria de la renta existe en el owner, esta habilitada, admite INGRESO y es de la rama
    ALQUILER (por codigo del ancestro). Sin lock: W1 la llama bajo el advisory CATEGORIAS."""
    fila = sesion.uno(
        "SELECT enabled, ambito FROM gapto.categorias_financieras "
        "WHERE id = %s AND owner_user_id = current_setting('gapto.owner_user_id')::uuid", (categoria_id,))
    if fila is None or not fila[0] or fila[1] not in ("INGRESO", "AMBOS"):
        return False
    return en_rama_alquiler(sesion, categoria_id)

_COLUMNAS_MAGNITUD = (
    "asociacion_id",
    "magnitud_id",
    "nombre",
    "obligatoria",
    "orden",
    "enabled",
    "unidad_default",
    "precision_decimales",
    "row_version",
)


def _magnitudes_por_categoria(sesion: SesionMotor) -> dict[uuid.UUID, dict[str, Any]]:
    """Asociaciones de las categorias del owner. LEFT JOIN: una obligatoria
    hacia una magnitud no visible no se lista, pero hace la categoria no
    capturable (mismo criterio fail-closed que C07)."""
    with sesion.conexion.cursor() as cur:
        cur.execute(
            "SELECT cm.categoria_id, cm.id, cm.obligatoria, cm.orden, m.id, m.nombre, m.enabled, "
            "m.unidad_default, m.precision_decimales, m.row_version "
            "FROM gapto.categoria_magnitudes cm "
            "JOIN gapto.categorias_financieras c ON c.id = cm.categoria_id "
            "LEFT JOIN gapto.magnitudes m ON m.id = cm.magnitud_id "
            "WHERE c.owner_user_id = current_setting('gapto.owner_user_id')::uuid "
            "ORDER BY cm.categoria_id, cm.orden, m.nombre, m.id"
        )
        filas = cur.fetchall()
    salida: dict[uuid.UUID, dict[str, Any]] = {}
    for cat, asociacion, obligatoria, orden, mid, nombre, enabled, unidad, precision, version in filas:
        nodo = salida.setdefault(cat, {"magnitudes": [], "capturable": True})
        if mid is None or not enabled:
            if obligatoria:
                nodo["capturable"] = False
            if mid is None:
                continue
        nodo["magnitudes"].append(
            dict(zip(_COLUMNAS_MAGNITUD, (asociacion, mid, nombre, obligatoria, orden, enabled, unidad, precision, version)))
        )
    return salida


def arbol(sesion: SesionMotor) -> list[dict[str, Any]]:
    with sesion.conexion.cursor() as cur:
        cur.execute(
            "SELECT id, parent_id, nombre, codigo, ambito, enabled, orden, icon_key, "
            "presupuestable_default, row_version, asociada_vivienda "
            "FROM gapto.categorias_financieras "
            "WHERE owner_user_id = current_setting('gapto.owner_user_id')::uuid "
            "ORDER BY orden, nombre, id"
        )
        filas = cur.fetchall()
    magnitudes = _magnitudes_por_categoria(sesion)
    nodos = []
    for f in filas:
        nodo = dict(zip(_COLUMNAS, f))
        extra = magnitudes.get(nodo["id"], {"magnitudes": [], "capturable": True})
        nodo["magnitudes"] = extra["magnitudes"]
        nodo["capturable"] = extra["capturable"]
        nodo["motivo_no_capturable"] = None if extra["capturable"] else MOTIVO_OBLIGATORIA_NO_DISPONIBLE
        nodos.append(nodo)
    return nodos


def uso_por_naturaleza(sesion: SesionMotor, categoria_id: uuid.UUID) -> dict[str, Any]:
    existe = sesion.uno(
        "SELECT ambito FROM gapto.categorias_financieras WHERE id = %s "
        "AND owner_user_id = current_setting('gapto.owner_user_id')::uuid",
        (categoria_id,),
    )
    if existe is None:
        raise ErrorMotor(CodigoError.AGREGADO_NO_ENCONTRADO, "Categoria no encontrada.")
    with sesion.conexion.cursor() as cur:
        cur.execute(
            "SELECT e.tipo_efecto, count(*) FROM gapto.hecho_efectos e "
            "JOIN gapto.hechos_financieros h ON h.id = e.hecho_id "
            "WHERE e.categoria_id = %s AND h.estado = 'ACTIVO' "
            "GROUP BY e.tipo_efecto ORDER BY e.tipo_efecto",
            (categoria_id,),
        )
        por_naturaleza = {t: int(n) for t, n in cur.fetchall()}
    return {"categoria_id": categoria_id, "ambito": existe[0], "efectos_activos": por_naturaleza}
