# ============================================================
# GAPTO MOBILE 2027
# Fichero: test_330_f06_t4_misma_conexion_dos_tenants.py
# Ruta: tests/api/test_330_f06_t4_misma_conexion_dos_tenants.py
# Descripcion: F06 T4 · H-B3-02 de MATRIZ_B3 (AJ-V2-03): limpieza del contexto entre peticiones sobre la MISMA conexion
#   fisica (mismo pg_backend_pid), como la reutilizaria un pool. Dos peticiones (owner A y owner B) por la UnidadDeTrabajo
#   del producto con un proveedor que entrega SIEMPRE la misma conexion:
#     - antes, entre y despues de cada peticion: GUC de tenant vacia, rol = usuario de sesion, statement_timeout y
#       lock_timeout en su valor de sesion (los fija SET LOCAL y revierten);
#     - dentro de cada peticion: mismo pid, rol gapto_runtime, GUC = su owner, sus propios statement/lock timeouts y SU
#       transaction_timeout (restante + margen de ESA peticion; nunca el heredado de la anterior);
#     - un intento entre tenants (B lee filas de A, en bloque y por id concreto) no ve nada (RLS);
#     - transaction_timeout es de SESION por diseno (§4.1): sobre una conexion reutilizada queda residuo; el producto
#       nunca reutiliza: el proveedor por defecto abre una conexion NUEVA por intento y la cierra (se exige aqui).
# Version: 0.1.0 (F06 T4 · refuerzos B3, H-B3-02; mandato 7ed3a168… continuado por 5a4e2388…)
# ============================================================
from __future__ import annotations

import uuid
from contextlib import contextmanager

import psycopg

import f05_05_helpers as x
import vs01_api_helpers as h
from app.api.app import _proveedor_por_defecto
from app.core import peticion as pet
from app.core.contexto import ContextoOperacion
from app.core.unidad_trabajo import UnidadDeTrabajo

RELOJ = "2026-11-20T12:00:00"
FUERA = ("SELECT pg_backend_pid(), current_user::text, session_user::text, "
         "coalesce(current_setting('gapto.owner_user_id', true), ''), current_setting('statement_timeout'), "
         "current_setting('lock_timeout'), current_setting('transaction_timeout')")


def _ms(texto: str) -> int:
    """'2500ms' / '3s' / '0' -> milisegundos (formato de SHOW de PostgreSQL)."""
    t = texto.strip()
    for suf, k in (("ms", 1), ("s", 1000), ("min", 60000)):
        if t.endswith(suf) and t[: -len(suf)].isdigit():
            return int(t[: -len(suf)]) * k
    return int(t)


def test_dos_tenants_sobre_la_misma_conexion_fisica_sin_fuga_de_contexto():
    dueno_a, dueno_b = x.entorno(RELOJ)[0], x.entorno(RELOJ)[0]
    fisica = psycopg.connect(h.dsn(), autocommit=True)
    try:
        @contextmanager
        def misma():
            yield fisica                                   # nunca se cierra: la «devuelve» al pool

        u = UnidadDeTrabajo(misma, rol_runtime="gapto_runtime")
        base = fisica.execute(FUERA).fetchone()
        pid, sesion = base[0], base[2]
        assert base[1:] == (sesion, sesion, "", "0", "0", "0"), base   # contexto limpio de partida

        def dentro(dueno_otro):
            def op(s):
                fila = s.uno("SELECT pg_backend_pid(), current_user::text, current_setting('gapto.owner_user_id', true), "
                             "current_setting('statement_timeout'), current_setting('lock_timeout'), "
                             "current_setting('transaction_timeout'), "
                             "(SELECT count(*) FROM gapto.actores_financieros WHERE owner_user_id = %s)",
                             (str(dueno_otro),))
                # intento dirigido: la fila concreta del otro owner (su actor self), por id; RLS debe ocultarla
                tocadas = s.uno("SELECT count(*) FROM gapto.actores_financieros WHERE id = %s", (str(actor_de[dueno_otro]),))[0]
                return fila, tocadas
            return op

        with psycopg.connect(h.dsn(), autocommit=True) as adm:     # ids reales (lectura de superusuario, fuera de la prueba)
            actor_de = {d: adm.execute("SELECT id FROM gapto.actores_financieros WHERE owner_user_id = %s AND tercero_id IS NULL",
                                       (str(d),)).fetchone()[0] for d in (dueno_a, dueno_b)}
        vistos = []
        for dueno, otro, plazo in ((dueno_a, dueno_b, 8.0), (dueno_b, dueno_a, 3.0)):
            estado, token = pet.iniciar("POST", "/v1/intenciones/gasto-pagado")
            try:
                estado.deadline = estado.t0 + plazo            # plazos distintos: el transaction_timeout no se hereda
                (fila, tocadas) = u.ejecutar(ContextoOperacion.de_usuario(dueno, request_id=uuid.uuid4()), dentro(otro),
                                             nombre="H-B3-02")
            finally:
                pet.terminar(token)
            assert fila[0] == pid, ("la conexion fisica debe ser la misma", fila[0], pid)
            assert (fila[1], fila[2]) == ("gapto_runtime", str(dueno)), fila
            assert fila[6] == 0 and tocadas == 0, ("intento entre tenants: no debe ver ni tocar filas del otro owner", fila, tocadas)
            assert 0 < _ms(fila[3]) <= plazo * 1000 and _ms(fila[4]) == 3000, fila      # SET LOCAL de esta peticion
            tt = _ms(fila[5])
            assert plazo * 1000 < tt <= (plazo + pet.MARGEN_TRANSACTION_TIMEOUT_S) * 1000 + 50, (plazo, fila[5])
            vistos.append(tt)
            despues = fisica.execute(FUERA).fetchone()
            assert despues[0] == pid and despues[1:6] == (sesion, sesion, "", "0", "0"), despues     # LOCAL revertido
            assert _ms(despues[6]) == tt, ("transaction_timeout es de SESION por diseno (§4.1)", despues[6], tt)
        assert vistos[1] < vistos[0], ("la segunda peticion fija SU transaction_timeout, no hereda el de la primera", vistos)
    finally:
        fisica.close()


def test_el_proveedor_del_producto_nunca_reutiliza_la_conexion():
    """El residuo de sesion (transaction_timeout) solo es inocuo porque el producto abre una conexion por intento."""
    abrir = _proveedor_por_defecto(h.dsn())
    with abrir() as c1:
        p1 = c1.execute("SELECT pg_backend_pid()").fetchone()[0]
    assert c1.closed, "la conexion del intento se cierra al salir"
    with abrir() as c2:
        p2 = c2.execute("SELECT pg_backend_pid()").fetchone()[0]
    assert c1 is not c2 and c2.closed, (p1, p2)   # (los pid pueden reciclarse: se exige cierre y objeto distinto)
