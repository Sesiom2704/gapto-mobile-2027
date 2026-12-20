# ============================================================
# GAPTO MOBILE 2027
# Fichero: test_rv3_049_head_0356_p7_p5b_p9_paso_a.py
# Ruta: tests/migration/test_rv3_049_head_0356_p7_p5b_p9_paso_a.py
# Version: 0.1.1 -- 1219 INTEG4 [F06-93]: el contraste de recuentos con base admite la replica con la 0357 local (36/70/44, FORCE 77); sin cambio con la replica 0356.
# Version: 0.1.0 -- 1217o R6-0356 [F06-93] (decision 17o, T-17N-01 opcion a; CANDIDATO N1, sirve a F06-93; no se integra).
# Descripcion: RV3 · 1217o R6-0356. Declaracion del head 0356 (ENV-DEV autorizado = 0356) en P7 (semillas y referencia
#              R25/D-111), P5b (mapas FK/ACL), P9 (matriz ACL y FORCE RLS), runner (contrato, tests exigidos, huellas D-111)
#              y bootstrap (HEAD_AUTORIZADO_ENVDEV). Cada valor esperado se DERIVA del SQL de la migration 0356 (una funcion
#              nueva, tres triggers ordinarios y un despachador reemplazado: sin semillas, GRANT/REVOKE, FK, tablas ni
#              ALTER TABLE) y no se copia del codigo bajo prueba. Con GAPTO_TEST_DATABASE_URL (replica local DESECHABLE en
#              0356) contrasta los recuentos del contrato (35 funciones, 68 triggers no internos, 44 constraint triggers,
#              75 tablas con FORCE RLS) y la precondicion por marcas sobre objetos reales de 0356. Sin PII ni datos V3.
# ============================================================
from __future__ import annotations

import importlib.util
import os
import re
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
MV3 = RAIZ / "scripts" / "migration_v3"
SQL56 = RAIZ / "migrations" / "0356_f06_t4_g2_dedup.sql"


def _carga(nombre, ruta):
    s = importlib.util.spec_from_file_location(nombre, ruta)
    m = importlib.util.module_from_spec(s)
    sys.modules[nombre] = m
    s.loader.exec_module(m)
    return m


P7 = _carga("rv3_p7_integridad_049", MV3 / "rv3_p7_integridad.py")
P5B = _carga("rv3_p5b_rf04015_049", MV3 / "rv3_p5b_rf04015.py")
P9 = _carga("rv3_p9_runtime_049", MV3 / "rv3_p9_runtime.py")
RUNNER = _carga("rcr_049", RAIZ / "scripts" / "postgres" / "run_clean_room.py")
PA = _carga("rv3bis_paso_a_049", MV3 / "rv3bis_paso_a.py")
BOOT = _carga("bootstrap_dev_db_049", RAIZ / "scripts" / "dev" / "bootstrap_dev_db.py")


def _sql() -> str:
    return "\n".join(l.split("--", 1)[0] for l in SQL56.read_text(encoding="utf-8").splitlines())


def test_0356_esta_declarado_en_p7_p5b_p9_runner_y_bootstrap():
    assert "0356" in P7.SEMILLAS_SISTEMA_POR_HEAD and "0356" in P5B.RUNTIME_SIN_DELETE_POR_HEAD
    assert "0356" in P5B.RUNTIME_UPDATE_FK_POR_HEAD and "0356" in P9.CONTRATO_ACL_POR_HEAD
    assert "0356" in RUNNER.CONTRATOS_POR_HEAD and "0356" in RUNNER.HUELLAS_D111_POR_HEAD
    assert "0356" in RUNNER.HEADS_QUE_EXIGEN_REFERENCIA_D111 and "0356" in RUNNER.TESTS_EXIGIDOS_POR_HEAD
    assert BOOT.HEAD_AUTORIZADO_ENVDEV == "0356"


def test_la_migration_0356_solo_crea_una_funcion_tres_triggers_y_reemplaza_un_despachador():
    sql = _sql()
    assert len(re.findall(r"\bCREATE\s+FUNCTION\b", sql, re.I)) == 1
    assert len(re.findall(r"\bCREATE\s+OR\s+REPLACE\s+FUNCTION\b", sql, re.I)) == 1
    assert len(re.findall(r"\bCREATE\s+TRIGGER\b", sql, re.I)) == 3
    for prohibido in (r"\bCREATE\s+TABLE\b", r"\bALTER\s+TABLE\b", r"\b(GRANT|REVOKE)\b", r"\bREFERENCES\b", r"\bFOREIGN\s+KEY\b",
                      r"\bCREATE\s+(UNIQUE\s+)?INDEX\b", r"\bCREATE\s+POLICY\b", r"\bINSERT\s+INTO\b"):
        assert not re.search(prohibido, sql, re.I), prohibido
    assert "gapto_f06_0356.force_pre" in sql  # el propio postcheck de 0356 exige FORCE RLS sin cambios


def test_p7_semillas_0356_iguales_a_0355_porque_no_hay_dml():
    assert P7.SEMILLAS_SISTEMA_POR_HEAD["0356"] == P7.SEMILLAS_SISTEMA_POR_HEAD["0355"] == 13


def test_p7_r25_lee_la_referencia_d111_del_runner():
    ref = P7.huellas_referencia("0356")
    assert ref and ref == RUNNER.HUELLAS_D111_POR_HEAD["0356"] and set(ref) == set(P7.HUELLAS_CAMPOS)


def test_p9_acl_y_force_rls_0356():
    c = RUNNER.CONTRATOS_POR_HEAD["0356"]
    assert P9.CONTRATO_ACL_POR_HEAD["0356"] == {"SELECT": c["runtime_select"], "INSERT": c["runtime_insert"],
                                                "UPDATE": c["runtime_update"], "DELETE": c["runtime_delete"]}
    assert P9.CONTRATO_ACL_POR_HEAD["0356"] == P9.CONTRATO_ACL_POR_HEAD["0351"] == {"SELECT": 80, "INSERT": 74, "UPDATE": 68, "DELETE": 41}
    assert c["tablas"] == RUNNER.CONTRATOS_POR_HEAD["0351"]["tablas"] and P9.CONTRATO_FORCE_RLS == 75


def test_p5b_mapas_0356_iguales_a_0351_y_no_son_alias():
    assert P5B.RUNTIME_SIN_DELETE_POR_HEAD["0356"] == P5B.RUNTIME_SIN_DELETE_POR_HEAD["0351"]
    assert P5B.RUNTIME_UPDATE_FK_POR_HEAD["0356"] == P5B.RUNTIME_UPDATE_FK_POR_HEAD["0351"]
    assert P5B.RUNTIME_SIN_DELETE_POR_HEAD["0356"] is not P5B.RUNTIME_SIN_DELETE_POR_HEAD["0351"]
    assert RUNNER.CONTRATOS_POR_HEAD["0356"]["foreign_keys"] == RUNNER.CONTRATOS_POR_HEAD["0351"]["foreign_keys"]
    assert RUNNER.HUELLAS_D111_POR_HEAD["0356"]["h7_grants"] == RUNNER.HUELLAS_D111_POR_HEAD["0351"]["h7_grants"]


def test_p5b_auditar_con_el_head_0356_da_lo_mismo_que_con_0351():
    class _DS:
        filas = {"entidades": {"s1": {"id": "s1", "tipo_entidad": "SERVICIO", "nombre": "s1"}},
                 "contrato_servicios": {"cs": {"id": "cs", "contrato_entidad_id": "k", "servicio_entidad_id": "s1"}},
                 "entidad_relaciones": {}}
    r, r51 = P5B.auditar(_DS(), head="0356"), P5B.auditar(_DS(), head="0351")
    assert r["head_auditoria"] == "0356"
    assert {k: v for k, v in r.items() if k != "head_auditoria"} == {k: v for k, v in r51.items() if k != "head_auditoria"}


def test_runner_contrato_0356_funciones_y_triggers_derivados_de_la_migration():
    c55, c56 = RUNNER.CONTRATOS_POR_HEAD["0355"], RUNNER.CONTRATOS_POR_HEAD["0356"]
    assert c56["funciones"] == c55["funciones"] + 1 and c56["triggers_no_internos"] == c55["triggers_no_internos"] + 3
    assert c56 == {**c55, "funciones": 35, "triggers_no_internos": 68} and c56["constraint_triggers"] == c55["constraint_triggers"] == 44


def test_runner_tests_exigidos_0356_y_defecto_sin_cambio():
    ex = RUNNER.TESTS_EXIGIDOS_POR_HEAD
    assert ex["0356"] == (*ex["0355"], "test_051_f06_t4_0356_g2_dedup")
    assert RUNNER.CONTRATO_POR_DEFECTO is RUNNER.CONTRATOS_POR_HEAD["0355"]  # como el tren T4: 0356 se certifica con --head 0356


def test_runner_huellas_0356_solo_cambian_h5_h6_y_recuentos():
    h = RUNNER.HUELLAS_D111_POR_HEAD
    assert {k for k in h["0356"] if h["0356"][k] != h["0355"][k]} == {"h5_triggers", "h6_funciones", "recuentos"}
    assert h["0356"]["recuentos"] == "788/655/287/82/68/35/1024/3"


def test_las_marcas_de_0356_salen_de_la_migration_real():
    sql = _sql()
    assert "fn_borrar_memo_cuadro_hipoteca" in PA.SQL_MARCAS_HEAD and re.search(
        r"CREATE\s+FUNCTION\s+gapto\.fn_borrar_memo_cuadro_hipoteca\s*\(", sql, re.I)
    for t in ("trg_financiacion_cuotas__borrar_memo_g2", "trg_financiaciones__borrar_memo_g2",
              "trg_financiacion_condiciones_versiones__borrar_memo_g2"):
        assert t in sql and t.endswith("__borrar_memo_g2")
    assert "borrar\\_memo\\_g2" in PA.SQL_MARCAS_HEAD  # el LIKE (con _ escapado) cubre el sufijo __borrar_memo_g2 de los tres triggers


def test_la_precondicion_exige_0356_y_rehusa_0355_o_inferior():
    # head_de_marcas es la misma funcion que usa cargar-envdev frente a HEAD_AUTORIZADO_ENVDEV
    aut = int(BOOT.HEAD_AUTORIZADO_ENVDEV)
    assert PA.head_de_marcas((True, True, True, True)) == aut == 356
    for marcas in ((True, True, True, False), (True, True, False, False), (True, False, False, False)):
        assert PA.head_de_marcas(marcas) < aut


URL = os.environ.get("GAPTO_TEST_DATABASE_URL")
pytestmark_db = pytest.mark.skipif(not URL, reason="sin replica local desechable en 0356 (GAPTO_TEST_DATABASE_URL)")


@pytest.fixture
def con():
    import psycopg
    c = psycopg.connect(URL, autocommit=False)
    try:
        yield c
    finally:
        c.rollback()
        c.close()


@pytestmark_db
def test_db_recuentos_del_contrato_0356_sobre_la_replica(con):
    c = RUNNER.CONTRATOS_POR_HEAD["0356"]
    nf = con.execute("SELECT count(*) FROM pg_proc WHERE pronamespace = 'gapto'::regnamespace").fetchone()[0]
    nt = con.execute("SELECT count(*) FROM pg_trigger t JOIN pg_class k ON k.oid = t.tgrelid "
                     "WHERE k.relnamespace = 'gapto'::regnamespace AND NOT t.tgisinternal").fetchone()[0]
    nc = con.execute("SELECT count(*) FROM pg_trigger t JOIN pg_class k ON k.oid = t.tgrelid "
                     "WHERE k.relnamespace = 'gapto'::regnamespace AND NOT t.tgisinternal AND t.tgconstraint <> 0").fetchone()[0]
    nr = con.execute("SELECT count(*) FROM pg_class WHERE relnamespace = 'gapto'::regnamespace AND relkind = 'r' "
                     "AND relforcerowsecurity").fetchone()[0]
    assert (c["funciones"], c["triggers_no_internos"], c["constraint_triggers"]) == (35, 68, 44)
    assert P9.CONTRATO_FORCE_RLS == 75
    # 1219 INTEG4: con la 0357 LOCAL en la replica (renta_revisiones) valen los recuentos de 0357 (36 funciones, 70 triggers, FORCE 77)
    hay_0357 = con.execute("SELECT to_regclass('gapto.renta_revisiones') IS NOT NULL").fetchone()[0]
    assert (nf, nt, nc) == ((36, 70, 44) if hay_0357 else (35, 68, 44))
    assert nr == (77 if hay_0357 else 75)


@pytestmark_db
def test_db_la_replica_0356_da_head_0356_y_la_marca_sale_de_objetos_reales(con):
    marcas = tuple(con.execute(PA.SQL_MARCAS_HEAD).fetchone())
    assert PA.head_de_marcas(marcas) == 356
    con.execute("DROP FUNCTION gapto.fn_borrar_memo_cuadro_hipoteca() CASCADE")  # arrastra los tres triggers; se revierte
    marcas = tuple(con.execute(PA.SQL_MARCAS_HEAD).fetchone())
    assert marcas == (True, True, True, False) and PA.head_de_marcas(marcas) == 355


@pytestmark_db
def test_db_solo_los_triggers_de_0356_dan_la_marca_de_0356(con):
    con.execute("ALTER FUNCTION gapto.fn_borrar_memo_cuadro_hipoteca() RENAME TO fn_borrar_memo_x")  # los triggers siguen existiendo
    marcas = tuple(con.execute(PA.SQL_MARCAS_HEAD).fetchone())
    assert marcas == (True, True, True, True) and PA.head_de_marcas(marcas) == 356


@pytestmark_db
def test_db_solo_la_funcion_de_0356_da_la_marca_de_0356(con):
    for t, tabla in (("trg_financiacion_cuotas__borrar_memo_g2", "financiacion_cuotas"), ("trg_financiaciones__borrar_memo_g2", "financiaciones"),
                     ("trg_financiacion_condiciones_versiones__borrar_memo_g2", "financiacion_condiciones_versiones")):
        con.execute(f"ALTER TRIGGER {t} ON gapto.{tabla} RENAME TO trg_x_{tabla}")  # la funcion sigue existiendo
    marcas = tuple(con.execute(PA.SQL_MARCAS_HEAD).fetchone())
    assert marcas == (True, True, True, True) and PA.head_de_marcas(marcas) == 356
