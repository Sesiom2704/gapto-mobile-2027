# ============================================================
# GAPTO MOBILE 2027
# Fichero: guardas_proveedor_b3.py
# Ruta: scripts/dev/guardas_proveedor_b3.py
# Descripcion: Guardas POSITIVAS del runner de proveedor (B3, WM 0.36 §13.9.5; H-B3-09 y H-B3-01/10 de MATRIZ_B3):
#   - exigir_usuario_exento_de_rls: el usuario con el que se leen las huellas debe ser rolsuper o rolbypassrls; si no,
#     una huella igual podria ocultar filas (RLS) y no probaria nada -> STOP;
#   - exigir_topologia_directa: el host no es un pooler (`-pooler`) Y pg_backend_pid() es el MISMO en dos transacciones
#     sucesivas de la misma conexion (un pooler en modo transaccion lo cambia) -> si no, STOP. Nunca se certifica un
#     pooler.
#   - capacidad_set_role_efectiva (T4-CIERRE A2): la capacidad de SET ROLE sobre un rol de prueba BYPASSRLS se
#     COMPRUEBA (crear, conceder WITH SET TRUE, asumir, verificar current_user y rolbypassrls, limpiar), nunca se
#     infiere de atributos del usuario; deja 0 roles gapto_t329_* y 0 membresias.
#   No imprime DSN ni credenciales: solo el nombre del rol y el motivo.
# Version: 0.1.0 (F06 T4 · refuerzos B3, H-B3-09 y H-B3-01/10; mandato 7ed3a168… continuado por 5a4e2388…)
# Version: 0.2.0 (F06 T4 · T4-CIERRE A2, mandato 1eaed211…; AJ-RC-T4-03): capacidad_set_role_efectiva para el preflight
#   del runner v2.2 y el precheck de la matriz B3 v1.3.
# ============================================================
from __future__ import annotations


class GuardaProveedor(RuntimeError):
    """STOP del runner de proveedor: la evidencia no seria valida."""


def es_host_pooler(host: str | None) -> bool:
    return "-pooler" in (host or "").lower()


def exigir_usuario_exento_de_rls(conexion) -> dict:
    fila = conexion.execute("SELECT current_user::text, r.rolsuper, r.rolbypassrls FROM pg_roles r "
                            "WHERE r.rolname = current_user").fetchone()
    usuario, superusuario, bypassrls = fila
    if not (superusuario or bypassrls):
        raise GuardaProveedor(f"el usuario de huellas ({usuario}) esta sujeto a RLS (ni rolsuper ni rolbypassrls)")
    return {"usuario": usuario, "rolsuper": bool(superusuario), "rolbypassrls": bool(bypassrls)}


def exigir_topologia_directa(conexion, host: str | None) -> int:
    if es_host_pooler(host):
        raise GuardaProveedor("host de pooler: el runner de proveedor exige conexion directa")
    pids = []
    for _ in range(2):
        with conexion.transaction():
            pids.append(conexion.execute("SELECT pg_backend_pid()").fetchone()[0])
    if pids[0] != pids[1]:
        raise GuardaProveedor("pg_backend_pid cambia entre transacciones de la misma conexion: pooler en modo transaccion")
    return pids[0]


PATRON_ROLES_PRUEBA = r"gapto\_t329\_%"


def residuos_roles_prueba(conexion) -> tuple[int, int]:
    """(roles gapto_t329_*, membresias de esos roles)."""
    roles = conexion.execute("SELECT count(*) FROM pg_roles WHERE rolname LIKE %s", (PATRON_ROLES_PRUEBA,)).fetchone()[0]
    miembros = conexion.execute("SELECT count(*) FROM pg_auth_members m JOIN pg_roles r ON r.oid = m.roleid "
                                "WHERE r.rolname LIKE %s", (PATRON_ROLES_PRUEBA,)).fetchone()[0]
    return roles, miembros


def capacidad_set_role_efectiva(conexion, sufijo: str) -> dict:
    """A2: crea un rol de prueba NOLOGIN BYPASSRLS, lo concede al usuario actual WITH SET TRUE, lo ASUME, verifica
    current_user y rolbypassrls, y limpia. `conexion` en autocommit. Nunca lanza: devuelve el resultado con `capaz`
    y, si falla, el TIPO de error (sin texto: podria contener datos)."""
    rol = f"gapto_t329_cap_{sufijo}"
    r: dict = {"rol": rol, "creado": False, "concedido": False, "asumido": None, "bypassrls": None,
               "motivo": None, "residuos": None}
    try:
        conexion.execute(f"CREATE ROLE {rol} NOLOGIN NOSUPERUSER BYPASSRLS")
        r["creado"] = True
        conexion.execute(f"GRANT {rol} TO CURRENT_USER WITH SET TRUE")
        r["concedido"] = True
        conexion.execute(f"SET ROLE {rol}")
        r["asumido"], r["bypassrls"] = conexion.execute(
            "SELECT current_user::text, (SELECT rolbypassrls FROM pg_roles WHERE rolname = current_user)").fetchone()
    except Exception as exc:  # noqa: BLE001 - la capacidad se decide por el resultado efectivo
        r["motivo"] = type(exc).__name__
    finally:
        try:
            conexion.execute("RESET ROLE")
            if r["concedido"]:
                conexion.execute(f"REVOKE {rol} FROM CURRENT_USER")
            if r["creado"]:
                conexion.execute(f"DROP ROLE IF EXISTS {rol}")
        except Exception as exc:  # noqa: BLE001
            r["motivo"] = r["motivo"] or f"limpieza: {type(exc).__name__}"
        r["residuos"] = residuos_roles_prueba(conexion)
    r["capaz"] = r["asumido"] == rol and r["bypassrls"] is True and r["residuos"] == (0, 0)
    return r

