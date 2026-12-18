# ============================================================
# GAPTO MOBILE 2027
# Fichero: test_14t_b1_val_selector_runtime.py
# Ruta: tests/backend/test_14t_b1_val_selector_runtime.py
# Descripcion: F06 TU-F06 · B1-VAL (N1; contrato v0.4 §9.3, RT-1..RT-11; AJ-C57-05, AJ-C61-02). Selector de la
#   valoracion vigente de L-PROP (lecturas.detalle, lecturas.listar y repositorio.valoraciones) bajo
#   UnidadDeTrabajo con rol_runtime = gapto_runtime y RLS: RUTA REAL, no una replica. La preparacion se hace como
#   gapto_owner con la GUC del owner; ninguna asercion de lectura se hace como owner ni como administrador.
#   Es la prueba de comportamiento que viaja al hito de proveedor (contrato §10.3).
#     RT-1/RT-2 selector (created_at / id); RT-3 owner B propio; RT-4 A lee la propiedad de B (None); RT-5 negativo
#     directo de RLS (sin filtro de aplicacion); RT-6 listado; RT-7 contexto tenant ausente ((a) 0 filas sin
#     excepcion; (b) 22P02 y luego 25P02 tras una transaccion previa de la misma conexion; control positivo;
#     limpieza a IDLE sin rol ni tenant residual); RT-8 rol efectivo; RT-9 privilegios (estructural); RT-10 forma;
#     RT-11 identidad del entorno (se imprime; la sella el runner).
#   Cualquier fila, otro SQLSTATE o un exito en RT-7 (b) = fallo (STOP-VAL-H). Mensajes `PRECONDICION`/`ORACULO`.
# Version: 0.1.0 (F06 TU-F06 · B1-VAL; contrato v0.4; tarea 1217i BVAL [F06-37]): fichero nuevo. SIN EJECUTAR en su
#   elaboracion.
#   0.1.1 (1217i SERIE-2): fixture _propiedad en una transaccion (constraint trigger de subtipo diferido, admin autocommit).
# ============================================================

from __future__ import annotations

import datetime as dt
import uuid
from contextlib import contextmanager

import psycopg
import pytest
from psycopg import errors as pgerr
from psycopg.pq import TransactionStatus

from app.core.contexto import ContextoOperacion
from app.core.unidad_trabajo import SesionMotor, UnidadDeTrabajo
from app.propiedades import lecturas
from app.propiedades import repositorio as repo

HOY = dt.date(2026, 10, 10)
D = "2026-09-01"
ESTRUCTURA = {"id", "valor_total", "fecha_valoracion", "metodo", "fuente", "notas", "sin_fecha"}


def pre(cond, caso, detalle=""):
    assert cond, f"PRECONDICION {caso} {detalle}"


def ora(cond, caso, detalle=""):
    assert cond, f"ORACULO {caso} {detalle}"


def _owner_sql(admin, owner, sql, params=()):
    with admin.cursor() as c:
        c.execute("RESET ROLE")
        c.execute("SET ROLE gapto_owner")
        try:
            c.execute("SELECT set_config('gapto.owner_user_id', %s, false)", (str(owner),))
            c.execute(sql, params)
        finally:
            c.execute("RESET ROLE")
            c.execute("RESET ALL")


def _propiedad(admin, owner, nombre="P") -> uuid.UUID:
    pid = uuid.uuid4()
    # una transaccion: el constraint trigger de subtipo (diferido) valida al COMMIT y admin es autocommit
    with admin.transaction():
        _owner_sql(admin, owner, "INSERT INTO gapto.entidades (id, owner_user_id, tipo_entidad, nombre) VALUES "
                                 "(%s, %s, 'PROPIEDAD', %s)", (pid, owner, nombre))
        _owner_sql(admin, owner, "INSERT INTO gapto.propiedades (entidad_id, tipo_propiedad) VALUES (%s, 'VIVIENDA')",
                   (pid,))
    return pid


def _val(admin, owner, pid, vid, valor, created_at, fecha=D, metodo="MERCADO"):
    _owner_sql(admin, owner, "INSERT INTO gapto.propiedad_valoraciones (id, propiedad_entidad_id, fecha_valoracion, "
                             "valor_total, moneda, metodo, created_at) VALUES (%s, %s, %s, %s, 'EUR', %s, %s::timestamptz)",
               (vid, pid, fecha, valor, metodo, created_at))


def _par_inverso(admin, owner, pid, base_hora=10, dia=D):
    """Orden inverso (§7.5): id_A > id_B, created_at_B > created_at_A, misma fecha. Devuelve (A, B)."""
    a, b = uuid.UUID("f" + str(uuid.uuid4())[1:]), uuid.UUID("0" + str(uuid.uuid4())[1:])
    _val(admin, owner, pid, a, "300", f"{dia} {base_hora:02d}:00:00+00")
    _val(admin, owner, pid, b, "400", f"{dia} {base_hora + 1:02d}:00:00+00")
    return a, b


def _leer(unidad, owner, fn, nombre="test_14t"):
    return unidad.ejecutar(ContextoOperacion.de_usuario(owner), fn, nombre=nombre, solo_lectura=True)


def _forma_cerrada(vista, caso):
    for k in ("valor_estimado", "referencia_fiscal", "valor_compra"):
        if vista.get(k) is not None:
            ora(set(vista[k]) == ESTRUCTURA, f"{caso} estructura {k}")
    for v in vista.get("valoraciones", []):
        ora(set(v) == ESTRUCTURA, f"{caso} estructura valoraciones")


@pytest.fixture()
def mundo(admin, owner, otro_owner):
    """A: p1 (empate en orden inverso), p2 (mismo created_at). B: p con empate posterior a todos los de A."""
    w = {"A": owner, "B": otro_owner}
    w["a_p1"], w["a_p2"], w["b_p"] = _propiedad(admin, owner, "A1"), _propiedad(admin, owner, "A2"), \
        _propiedad(admin, otro_owner, "B1")
    w["a1_A"], w["a1_B"] = _par_inverso(admin, owner, w["a_p1"])
    w["a2_A"], w["a2_B"] = uuid.UUID("f" + str(uuid.uuid4())[1:]), uuid.UUID("0" + str(uuid.uuid4())[1:])
    _val(admin, owner, w["a_p2"], w["a2_A"], "500", f"{D} 10:00:00+00")
    _val(admin, owner, w["a_p2"], w["a2_B"], "600", f"{D} 10:00:00+00")
    w["b_A"], w["b_B"] = _par_inverso(admin, otro_owner, w["b_p"], base_hora=14, dia="2026-09-02")
    return w


def test_rt1_rt2_selector_bajo_runtime(unidad, mundo):
    v1 = _leer(unidad, mundo["A"], lambda s: lecturas.detalle(s, mundo["a_p1"], HOY))
    ora(v1["valor_estimado"]["id"] == mundo["a1_B"], "RT-1", "gana B (created_at posterior)")
    v2 = _leer(unidad, mundo["A"], lambda s: lecturas.detalle(s, mundo["a_p2"], HOY))
    ora(v2["valor_estimado"]["id"] == mundo["a2_A"], "RT-2", "mismo created_at: UUID textual mayor")


def test_rt3_owner_b_solo_sus_datos(unidad, mundo):
    v = _leer(unidad, mundo["B"], lambda s: lecturas.detalle(s, mundo["b_p"], HOY))
    ora(v["valor_estimado"]["id"] == mundo["b_B"], "RT-3", "ganador propio de B")
    ora({x["id"] for x in v["valoraciones"]} == {mundo["b_A"], mundo["b_B"]}, "RT-3", "solo datos de B")


def test_rt4_a_lee_la_propiedad_de_b(unidad, mundo):
    ora(_leer(unidad, mundo["A"], lambda s: lecturas.detalle(s, mundo["b_p"], HOY)) is None, "RT-4")


def test_rt5_negativo_directo_de_rls(unidad, mundo):
    def f(s):
        c = s.conexion
        return (repo.valoraciones(s, mundo["b_p"]),
                c.execute("SELECT count(*) FROM gapto.propiedad_valoraciones").fetchone()[0],
                c.execute("SELECT count(*) FROM gapto.propiedad_valoraciones WHERE propiedad_entidad_id = %s",
                          (mundo["b_p"],)).fetchone()[0])
    vals_b, total, de_b = _leer(unidad, mundo["A"], f)
    propias = _leer(unidad, mundo["A"], lambda s: len(repo.valoraciones(s, mundo["a_p1"])) +
                    len(repo.valoraciones(s, mundo["a_p2"])))
    pre(propias == 4, "RT-5", "A tiene 4 valoraciones")
    ora(vals_b == [], "RT-5 (a)", "repositorio.valoraciones filtra solo por propiedad: la politica oculta B")
    ora(total == 4 and de_b == 0, "RT-5 (b)", f"total={total} de_b={de_b}")


def test_rt6_listado_de_a(unidad, mundo):
    def f(s):
        c = s.conexion
        return (lecturas.listar(s, HOY), c.execute("SELECT count(*) FROM gapto.propiedades").fetchone()[0],
                c.execute("SELECT count(*) FROM gapto.entidades").fetchone()[0])
    lst, np_, ne = _leer(unidad, mundo["A"], f)
    ora({x["id"] for x in lst} == {mundo["a_p1"], mundo["a_p2"]}, "RT-6", "sin propiedades de B")
    ora(np_ == 2, "RT-6", f"propiedades={np_}")
    ora(ne == 2, "RT-6", f"entidades={ne}")
    por_id = {x["id"]: x for x in lst}
    ora(por_id[mundo["a_p1"]]["valor_estimado"]["id"] == mundo["a1_B"], "RT-6", "el listado usa la misma regla")


@contextmanager
def _conexion_fija(c):
    yield c


def test_rt7_contexto_tenant_ausente(dsn, admin, mundo):
    A = mundo["A"]
    sin_filtro = ["SELECT count(*) FROM gapto.propiedad_valoraciones", "SELECT count(*) FROM gapto.propiedades",
                  "SELECT count(*) FROM gapto.entidades"]
    with psycopg.connect(dsn) as c:
        login = c.execute("SELECT session_user").fetchone()[0]
        c.rollback()
        # (a) conexion nueva sin tenant
        pre(c.execute("SELECT current_setting('gapto.owner_user_id', true) IS NULL").fetchone()[0], "RT-7 (a)")
        c.execute("SET LOCAL ROLE gapto_runtime")
        sesion = SesionMotor(c, ContextoOperacion.de_usuario(A), 1)
        ora(repo.valoraciones(sesion, mundo["a_p1"]) == [], "RT-7 (a)", "sin excepcion y sin filas")
        ora([c.execute(q).fetchone()[0] for q in sin_filtro] == [0, 0, 0], "RT-7 (a)", "tres recuentos = 0")
        c.rollback()
        # (b) la MISMA conexion tras una transaccion de la UdT que fijo el tenant de A y confirmo
        pid0 = c.execute("SELECT pg_backend_pid()").fetchone()[0]
        c.rollback()
        ut = UnidadDeTrabajo(lambda: _conexion_fija(c), rol_runtime="gapto_runtime")
        propias = ut.ejecutar(ContextoOperacion.de_usuario(A), lambda s: len(repo.valoraciones(s, mundo["a_p1"])),
                              nombre="test_14t RT-7 previa")
        pre(propias == 2, "RT-7 (b)", "la transaccion previa leyo las filas de A")
        pre(c.info.transaction_status == TransactionStatus.IDLE, "RT-7 (b)", "conexion en IDLE tras la UdT")
        pre(c.execute("SELECT pg_backend_pid()").fetchone()[0] == pid0, "RT-7 (b)", "misma conexion")
        c.rollback()
        pre(c.execute("SELECT current_setting('gapto.owner_user_id', true)").fetchone()[0] == "", "RT-7 (b)",
            "valor residual distinto de '' = STOP-VAL-H")
        c.rollback()
        c.execute("SET LOCAL ROLE gapto_runtime")
        with pytest.raises(pgerr.InvalidTextRepresentation) as exc:
            repo.valoraciones(sesion, mundo["a_p1"])
        ora(exc.value.sqlstate == "22P02", "RT-7 (b)", f"sqlstate {exc.value.sqlstate}")
        ora(c.info.transaction_status == TransactionStatus.INERROR, "RT-7 (b)", "INERROR")
        with pytest.raises(pgerr.InFailedSqlTransaction) as exc2:
            c.execute("SELECT 1")
        ora(exc2.value.sqlstate == "25P02", "RT-7 (b)", f"sqlstate {exc2.value.sqlstate}")
        c.rollback()
        # tambien los recuentos sin WHERE: 22P02 propio (una transaccion por consulta)
        for q in sin_filtro:
            c.execute("SET LOCAL ROLE gapto_runtime")
            with pytest.raises(pgerr.InvalidTextRepresentation) as e3:
                c.execute(q)
            ora(e3.value.sqlstate == "22P02", "RT-7 (b)", q)
            c.rollback()
        # control positivo: con el tenant fijado la misma lectura devuelve las filas de A (el 0 no es vacuo)
        c.execute("SET LOCAL ROLE gapto_runtime")
        c.execute("SELECT set_config('gapto.owner_user_id', %s, true)", (str(A),))
        ora(len(repo.valoraciones(sesion, mundo["a_p1"])) == 2, "RT-7 control", "las filas de A se leen")
        c.rollback()
        # limpieza tras ROLLBACK
        ora(c.info.transaction_status == TransactionStatus.IDLE, "RT-7 limpieza", "IDLE")
        fila = c.execute("SELECT current_user, current_setting('role'), "
                         "current_setting('gapto.owner_user_id', true)").fetchone()
        c.rollback()
        ora(fila == (login, "none", ""), "RT-7 limpieza", f"{fila}: sin rol ni tenant residual")


def test_rt8_rol_efectivo(unidad, mundo):
    fila = _leer(unidad, mundo["A"], lambda s: s.conexion.execute(
        "SELECT current_user, r.rolsuper, r.rolbypassrls, current_setting('is_superuser'), "
        "current_setting('row_security') FROM pg_roles r WHERE r.rolname = current_user").fetchone())
    ora(fila == ("gapto_runtime", False, False, "off", "on"), "RT-8", str(fila))


def test_rt9_privilegios_estructurales(unidad, mundo):
    def f(s):
        c = s.conexion
        return (c.execute("SELECT has_schema_privilege('gapto', 'USAGE'), "
                          "has_table_privilege('gapto.propiedad_valoraciones', 'SELECT'), "
                          "has_column_privilege('gapto.propiedad_valoraciones', 'created_at', 'SELECT')").fetchone(),
                c.execute("SELECT relrowsecurity, relforcerowsecurity FROM pg_class WHERE oid = "
                          "'gapto.propiedad_valoraciones'::regclass").fetchone(),
                c.execute("SELECT count(*) FROM pg_policies WHERE schemaname = 'gapto' AND "
                          "tablename = 'propiedad_valoraciones' AND policyname = 'tenant_isolation'").fetchone()[0])
    priv, rls, pol = _leer(unidad, mundo["A"], f)
    ora(priv == (True, True, True), "RT-9", f"privilegios {priv}")
    ora(rls == (True, True), "RT-9", f"RLS y FORCE {rls}")
    ora(pol == 1, "RT-9", "politica tenant_isolation presente")


def test_rt10_forma(unidad, mundo):
    v, lst, vals = _leer(unidad, mundo["A"], lambda s: (lecturas.detalle(s, mundo["a_p1"], HOY),
                                                        lecturas.listar(s, HOY),
                                                        repo.valoraciones(s, mundo["a_p1"])))
    ora(all("created_at" in x for x in vals), "RT-10", "created_at presente en el diccionario interno")
    _forma_cerrada(v, "RT-10 detalle")
    for x in lst:
        _forma_cerrada(x, "RT-10 listado")


def test_rt11_identidad_del_entorno(admin):
    """No es oraculo funcional: imprime lo que sella el runner (HEAD, base, version del servidor)."""
    fila = admin.execute("SELECT current_database(), current_setting('server_version')").fetchone()
    print(f"RT-11 base={fila[0]} servidor={fila[1]}")
    assert fila[0] and fila[1]
