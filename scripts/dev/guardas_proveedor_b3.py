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
#   No imprime DSN ni credenciales: solo el nombre del rol y el motivo.
# Version: 0.1.0 (F06 T4 · refuerzos B3, H-B3-09 y H-B3-01/10; mandato 7ed3a168… continuado por 5a4e2388…)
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
