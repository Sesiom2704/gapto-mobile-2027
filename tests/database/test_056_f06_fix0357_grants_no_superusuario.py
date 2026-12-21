# ============================================================
# GAPTO MOBILE 2027
# Fichero: test_056_f06_fix0357_grants_no_superusuario.py
# Ruta: tests/database/test_056_f06_fix0357_grants_no_superusuario.py
# Descripcion: F06-56 · FIX-0357 (decisiones 17br/17bs, T-NEON-02). La 0357 se corrige (no publicada): los cuatro GRANT del
#   apartado 6 se ejecutan bajo SET ROLE gapto_owner. Antes, con RESET ROLE delante, un rol NO superusuario miembro de
#   gapto_owner (INHERIT FALSE, SET TRUE; estilo neondb_owner) no concedia nada (solo un aviso) y el POSTCHECK veia NULL.
#   Este test ejecuta el cuerpo de la 0357 TAL COMO ESTA EN DISCO como un rol no superusuario (SET LOCAL SESSION
#   AUTHORIZATION) en dos variantes (miembro de gapto_owner con INHERIT FALSE; y ademas de pg_read_all_data y
#   pg_write_all_data) y exige los privilegios del contrato: gapto_runtime SELECT, INSERT sobre renta_revisiones y
#   contrato_topes_renta y UPDATE(vigente_hasta) (solo esa columna) sobre contrato_topes_renta; gapto_backup SELECT. Mas una
#   guarda estatica: los GRANT van entre SET ROLE gapto_owner y el RESET ROLE final, sin RESET ROLE intermedio.
#   Alcance: la base de pruebas con la 0357 (se revierte a 0356 dentro de una transaccion que se deshace siempre; nada
#   persiste; el rol de prueba se crea y desaparece con el ROLLBACK).
# Version: 0.1.0 (F06-56 FIX-0357; decisiones 17br/17bs)
# ============================================================

from __future__ import annotations

import pathlib
import re

import pytest

from sucesora_0357 import REVERTIR_A_0356, head_0357

RAIZ = pathlib.Path(__file__).resolve().parents[2]
MIGRATION = RAIZ / "migrations" / "0357_f06_04b_revision_renta.sql"
ROL = "gapto_t056_noss"


def _texto() -> str:
    return MIGRATION.read_text(encoding="utf-8")


def _cuerpo() -> str:
    t = _texto()
    i = t.index("\nBEGIN;\n") + len("\nBEGIN;\n")
    return t[i:t.rindex("\nCOMMIT;")]


@pytest.fixture
def tx(db):
    if not head_0357(db):
        pytest.skip("base sin la 0357 local (head 0356): no aplicable")
    with db.transaction(force_rollback=True):
        yield db


def _uno(conn, sql, params=None):
    return conn.execute(sql, params).fetchone()[0]


def test_guarda_estatica_los_grant_van_bajo_set_role_gapto_owner():
    t = _texto()
    m = re.search(r"^GRANT SELECT, INSERT ON gapto\.renta_revisiones TO gapto_runtime;", t, flags=re.M)
    assert m
    ultimo = t.index("GRANT SELECT ON gapto.renta_revisiones, gapto.contrato_topes_renta TO gapto_backup;")
    assert len(re.findall(r"^GRANT\b", t[m.start():], flags=re.M)) == 4
    # el ultimo SET ROLE antes del primer GRANT es gapto_owner y no hay RESET ROLE entre el y el ultimo GRANT
    previo = t[:m.start()]
    roles = [(x.start(), x.group(1)) for x in re.finditer(r"^(SET ROLE gapto_owner|RESET ROLE);", previo, flags=re.M)]
    assert roles and roles[-1][1] == "SET ROLE gapto_owner"
    assert "RESET ROLE" not in t[m.start():ultimo]
    # y el RESET ROLE llega despues de los GRANT
    assert t.index("RESET ROLE;", ultimo) > ultimo


@pytest.mark.parametrize("variante", ["inherit_false", "con_pg_data"])
def test_0357_como_rol_no_superusuario_concede_los_privilegios_del_contrato(tx, variante):
    tx.execute(REVERTIR_A_0356)
    tx.execute(f"CREATE ROLE {ROL} LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOBYPASSRLS")
    tx.execute(f"GRANT gapto_owner TO {ROL} WITH INHERIT FALSE, SET TRUE")
    if variante == "con_pg_data":
        tx.execute(f"GRANT pg_read_all_data, pg_write_all_data TO {ROL}")
    tx.execute(f"GRANT USAGE ON SCHEMA gapto TO {ROL}")
    tx.execute(f"SET LOCAL SESSION AUTHORIZATION {ROL}")
    assert _uno(tx, "SELECT rolsuper FROM pg_roles WHERE rolname = session_user") is False
    assert _uno(tx, "SELECT session_user") == ROL

    tx.execute(_cuerpo())     # incluye el POSTCHECK: antes de la correccion fallaba con NULL

    tx.execute("RESET SESSION AUTHORIZATION")
    for tabla in ("renta_revisiones", "contrato_topes_renta"):
        rel = f"gapto.{tabla}"
        assert _uno(tx, "SELECT has_table_privilege('gapto_runtime', %s, 'SELECT')", (rel,)), tabla
        assert _uno(tx, "SELECT has_table_privilege('gapto_runtime', %s, 'INSERT')", (rel,)), tabla
        assert _uno(tx, "SELECT has_table_privilege('gapto_backup', %s, 'SELECT')", (rel,)), tabla
        for priv in ("UPDATE", "DELETE", "TRUNCATE"):
            assert not _uno(tx, "SELECT has_table_privilege('gapto_runtime', %s, %s)", (rel, priv)), (tabla, priv)
        for priv in ("INSERT", "UPDATE", "DELETE"):
            assert not _uno(tx, "SELECT has_table_privilege('gapto_backup', %s, %s)", (rel, priv)), (tabla, priv)
    # UPDATE solo de la columna vigente_hasta del tope; ninguna en el historico
    cols = [r[0] for r in tx.execute(
        "SELECT attname FROM pg_attribute WHERE attrelid = 'gapto.contrato_topes_renta'::regclass AND attnum > 0 "
        "AND NOT attisdropped AND has_column_privilege('gapto_runtime', attrelid, attnum, 'UPDATE') ORDER BY attname")]
    assert cols == ["vigente_hasta"]
    assert not _uno(tx, "SELECT bool_or(has_column_privilege('gapto_runtime', attrelid, attnum, 'UPDATE')) "
                        "FROM pg_attribute WHERE attrelid = 'gapto.renta_revisiones'::regclass AND attnum > 0 "
                        "AND NOT attisdropped")
    # el otorgante es el propietario de las tablas (los GRANT salieron bajo SET ROLE gapto_owner)
    assert _uno(tx, "SELECT count(*) FROM pg_class c, aclexplode(c.relacl) a WHERE c.oid = 'gapto.renta_revisiones'::regclass "
                    "AND a.grantor <> c.relowner") == 0
