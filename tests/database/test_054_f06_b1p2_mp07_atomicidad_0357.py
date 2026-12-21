# ============================================================
# GAPTO MOBILE 2027
# Fichero: test_054_f06_b1p2_mp07_atomicidad_0357.py
# Ruta: tests/database/test_054_f06_b1p2_mp07_atomicidad_0357.py
# Descripcion: F06-51 · B1-P2 · MP-07 de la matriz D-217 v0.4 («Atomicidad y rollback fisico del DDL de 0357»), parte LOCAL.
#   Diseno de la matriz: colision premeditada con el ULTIMO objeto con nombre propio que crea la 0357 (el indice
#   `ix_renta_revisiones__tope`, l.450) en una base desechable, de modo que la migration falle a mitad SIN editar su SQL
#   (`13d48b54…` intacto (FIX-0357; antes `64eb14bd…`)); tras el fallo, retirada de la colision y aplicacion limpia.
#   Oraculo (matriz MP-07): (+) tras el fallo no existe ninguna de las dos tablas nuevas, FORCE sigue en 75, no existen
#   `ux_contratos__regla_renta` ni el CHECK nuevo ni la funcion del trigger, y los datos no cambian; la aplicacion posterior
#   deja FORCE en 77; (−) cualquier objeto parcial. Mas una guarda ESTATICA del fichero: una sola transaccion (un BEGIN; y un
#   COMMIT;, ningun ROLLBACK/SAVEPOINT/RELEASE de nivel de sentencia) con el ultimo objeto creado DENTRO de ella.
#   Alcance: la base de pruebas con la 0357 (head local); todo dentro de una transaccion que se deshace siempre (nada
#   persiste). El cuerpo se ejecuta tal como esta en disco, para que los mutantes de texto de la 0357 lo vean. NO es la
#   evidencia Neon de MP-07 (T-MP07-01, AUT-MP07 pendiente: sin Neon en este mandato).
# Version: 0.1.2 (FIX-0357 1221 [F06-56]: referencia al SHA de la 0357 corregida, 13d48b54...)
# Version: 0.1.1 (F06-51 B1-P2; renumerado 060 -> 054 por T-P2-05: contiguo con el 053 de RUN0357 en la integracion)
# Version: 0.1.0 (F06-51 B1-P2; matriz D-217 v0.4 MP-07; decision 17j-1)
# ============================================================

from __future__ import annotations

import pathlib
import re

import psycopg
import pytest

from sucesora_0357 import REVERTIR_A_0356, head_0357

RAIZ = pathlib.Path(__file__).resolve().parents[2]
MIGRATION = RAIZ / "migrations" / "0357_f06_04b_revision_renta.sql"
ULTIMO_OBJETO = "ix_renta_revisiones__tope"


def _texto() -> str:
    return MIGRATION.read_text(encoding="utf-8")


def _cuerpo() -> str:
    t = _texto()
    i = t.index("\nBEGIN;\n") + len("\nBEGIN;\n")
    return t[i:t.rindex("\nCOMMIT;")]


@pytest.fixture
def tx(db):
    if not head_0357(db):
        pytest.skip("base sin la 0357 local (head 0356): MP-07 local no aplicable")
    with db.transaction(force_rollback=True):
        yield db


def _uno(conn, sql, params=None):
    fila = conn.execute(sql, params).fetchone()
    return fila[0] if fila else None


def _estado(conn) -> dict:
    """Foto fisica de lo que crea o cambia la 0357 (y de los datos que no debe tocar)."""
    return {
        "tablas": _uno(conn, "SELECT array_agg(relname ORDER BY relname) FROM pg_class WHERE relnamespace = 'gapto'::regnamespace "
                             "AND relkind = 'r'"),
        "force": _uno(conn, "SELECT count(*) FROM pg_class WHERE relnamespace = 'gapto'::regnamespace AND relkind = 'r' "
                            "AND relforcerowsecurity"),
        "indice_regla_renta": _uno(conn, "SELECT to_regclass('gapto.ux_contratos__regla_renta')"),
        "check_pct": _uno(conn, "SELECT count(*) FROM pg_constraint WHERE conname = "
                                "'ck_contrato_revision_renta_versiones__porcentaje_fijo_positivo'"),
        "funcion_tope": _uno(conn, "SELECT count(*) FROM pg_proc WHERE proname = 'fn_contrato_topes_renta_solo_cierre'"),
        "indices_gapto": _uno(conn, "SELECT array_agg(indexname ORDER BY indexname) FROM pg_indexes WHERE schemaname = 'gapto'"),
        "contratos": _uno(conn, "SELECT count(*) FROM gapto.contratos"),
    }


def test_mp07_guarda_estatica_una_sola_transaccion_con_el_ultimo_objeto_dentro():
    t = _texto()
    assert len(re.findall(r"^BEGIN;\s*$", t, flags=re.M)) == 1
    assert len(re.findall(r"^COMMIT;\s*$", t, flags=re.M)) == 1
    assert not re.findall(r"^(ROLLBACK|SAVEPOINT|RELEASE)\b", t, flags=re.M | re.I)
    assert t.index(f"CREATE INDEX {ULTIMO_OBJETO} ") < t.rindex("\nCOMMIT;")
    # y es el ultimo CREATE INDEX / CREATE UNIQUE INDEX con nombre del fichero
    nombres = re.findall(r"^CREATE (?:UNIQUE )?INDEX (\w+)", t, flags=re.M)
    assert nombres[-1] == ULTIMO_OBJETO


def test_mp07_la_colision_con_el_ultimo_objeto_revierte_toda_la_migration_y_la_aplicacion_posterior_es_limpia(tx):
    tx.execute(REVERTIR_A_0356)
    base = _estado(tx)
    assert base["force"] == 75 and base["indice_regla_renta"] is None and base["funcion_tope"] == 0
    assert "renta_revisiones" not in base["tablas"] and "contrato_topes_renta" not in base["tablas"]

    # colision premeditada: una relacion (secuencia) con el nombre del ultimo indice, en el mismo schema (el precheck de la
    # 0357 cuenta indices: un indice de colision lo pararia ANTES de llegar al ultimo objeto)
    tx.execute("SET LOCAL ROLE gapto_owner")
    tx.execute(f"CREATE SEQUENCE gapto.{ULTIMO_OBJETO}")
    tx.execute("RESET ROLE")
    con_colision = _estado(tx)
    assert _uno(tx, "SELECT to_regclass(%s)", (f"gapto.{ULTIMO_OBJETO}",)) is not None

    with pytest.raises(psycopg.errors.DuplicateTable):                         # falla a mitad, sin editar el SQL
        with tx.transaction():
            tx.execute(_cuerpo())
    tras_fallo = _estado(tx)
    assert tras_fallo == con_colision, "objeto parcial tras el fallo de la migration (no se revirtio todo)"
    assert tras_fallo["force"] == 75 and tras_fallo["indice_regla_renta"] is None
    assert "renta_revisiones" not in tras_fallo["tablas"] and "contrato_topes_renta" not in tras_fallo["tablas"]

    # retirada de la colision y aplicacion limpia
    tx.execute("SET LOCAL ROLE gapto_owner")
    tx.execute(f"DROP SEQUENCE gapto.{ULTIMO_OBJETO}")
    tx.execute("RESET ROLE")
    assert _estado(tx) == base
    with tx.transaction():
        tx.execute(_cuerpo())
    final = _estado(tx)
    assert final["force"] == 77 and final["indice_regla_renta"] is not None and final["funcion_tope"] == 1
    assert {"renta_revisiones", "contrato_topes_renta"} <= set(final["tablas"])
    assert final["contratos"] == base["contratos"]
