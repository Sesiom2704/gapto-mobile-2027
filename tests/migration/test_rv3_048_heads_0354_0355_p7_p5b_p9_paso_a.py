# ============================================================
# GAPTO MOBILE 2027
# Fichero: test_rv3_048_heads_0354_0355_p7_p5b_p9_paso_a.py
# Ruta: tests/migration/test_rv3_048_heads_0354_0355_p7_p5b_p9_paso_a.py
# Version: 0.2.1 -- 1219 INTEG4 [F06-93]: el conjunto cerrado de P9 admite 0357 (declarado por P7P9); sin otro cambio.
# Version: 0.2.0 -- 1217o R6-0356: el conjunto cerrado de heads de P7/P5b/P9 incluye 0356 y la replica de las pruebas con base es 0356 (las marcas
#                    de 0356 se retiran DENTRO de una transaccion que se revierte para ejercitar 0353..0355).
# Version: 0.1.0 -- 1217n R6-0355 [F06-93] (decision 17n, T-17M-02 opcion a; CANDIDATO N1, sirve a F06-93; no se integra).
# Descripcion: RV3 · 1217n R6-0355. Declaracion de los heads 0354 y 0355 (ENV-DEV autorizado = 0355) en P7
#              (SEMILLAS_SISTEMA_POR_HEAD y referencia R25/D-111), P5b (mapas FK/ACL por head) y P9
#              (CONTRATO_ACL_POR_HEAD), con el mismo patron que test_rv3_039 (R2). Cada valor esperado se DERIVA de la
#              evidencia del repositorio y no se copia del codigo bajo prueba: el SQL de las migrations 0354 y 0355 (sin
#              INSERT de semillas, sin GRANT/REVOKE ni FK, sin CREATE TABLE) y el contrato del runner (CONTRATOS_POR_HEAD,
#              HUELLAS_D111_POR_HEAD). Ademas discrimina la precondicion de head de Paso A cargar-envdev por MARCAS FISICAS
#              (head_de_marcas y SQL_MARCAS_HEAD): admite ENV-DEV exactamente en 0355 y rehusa 0353, 0354, 0356 y marcas
#              incoherentes; con GAPTO_TEST_DATABASE_URL (replica local DESECHABLE en 0355) comprueba la consulta sobre la
#              base real y, dentro de una transaccion que siempre se revierte, sobre objetos reales de 0356 y de 0353.
#              Sin PII ni datos V3.
# ============================================================
from __future__ import annotations

import ast
import importlib.util
import os
import re
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
MV3 = RAIZ / "scripts" / "migration_v3"
MIGS = {"0353": RAIZ / "migrations" / "0353_f06_01_categoria_asociada_vivienda.sql",
        "0354": RAIZ / "migrations" / "0354_f06_01h_garantias_hipoteca.sql",
        "0355": RAIZ / "migrations" / "0355_f06_02_03_alq_roles_participante.sql"}
HEADS = ("0354", "0355")


def _carga(nombre, ruta):
    s = importlib.util.spec_from_file_location(nombre, ruta)
    m = importlib.util.module_from_spec(s)
    sys.modules[nombre] = m
    s.loader.exec_module(m)
    return m


P7 = _carga("rv3_p7_integridad", MV3 / "rv3_p7_integridad.py")
P5B = _carga("rv3_p5b_rf04015", MV3 / "rv3_p5b_rf04015.py")
P9 = _carga("rv3_p9_runtime", MV3 / "rv3_p9_runtime.py")
RUNNER = _carga("rcr_048", RAIZ / "scripts" / "postgres" / "run_clean_room.py")
PA = _carga("rv3bis_paso_a_048", MV3 / "rv3bis_paso_a.py")


def _sql_sin_comentarios(h: str) -> str:
    return "\n".join(l.split("--", 1)[0] for l in MIGS[h].read_text(encoding="utf-8").splitlines())


# ------------------------------------------------------------------ cobertura
def test_los_heads_estan_declarados_en_p7_p5b_p9_y_runner():
    for h in HEADS:
        assert h in P7.SEMILLAS_SISTEMA_POR_HEAD and h in P5B.RUNTIME_SIN_DELETE_POR_HEAD
        assert h in P5B.RUNTIME_UPDATE_FK_POR_HEAD and h in P9.CONTRATO_ACL_POR_HEAD
        assert h in RUNNER.CONTRATOS_POR_HEAD and h in RUNNER.HUELLAS_D111_POR_HEAD
        assert h in RUNNER.HEADS_QUE_EXIGEN_REFERENCIA_D111 and h in RUNNER.TESTS_EXIGIDOS_POR_HEAD


def test_el_conjunto_de_heads_de_p7_p5b_p9_es_cerrado_e_incluye_0356():
    esperado = {"0330", "0351", "0352", "0353", "0354", "0355", "0356"}
    assert set(P5B.RUNTIME_SIN_DELETE_POR_HEAD) == set(P5B.RUNTIME_UPDATE_FK_POR_HEAD) == esperado
    assert set(P7.SEMILLAS_SISTEMA_POR_HEAD) >= esperado - {"0330"}
    # 1219 INTEG4: P9 (0.1.5) declara ademas 0357 por P7P9 (T-P2-07); P5b y el runner siguen sin 0357 (solo local, 10e)
    assert set(P9.CONTRATO_ACL_POR_HEAD) == esperado | {"0357"}


# ------------------------------------------------------------------ P7 · semillas
@pytest.mark.parametrize("h", HEADS)
def test_p7_semillas_derivadas_de_la_migration(h):
    sql = _sql_sin_comentarios(h)
    assert not re.search(r"INSERT\s+INTO\s+gapto\.(tipos_hecho|metricas_definicion)", sql, re.I)
    assert not re.search(r"(DELETE\s+FROM|UPDATE)\s+gapto\.(tipos_hecho|metricas_definicion)", sql, re.I)
    # sin DML de semillas, el recuento del head es el de su predecesor (0353 -> 0354 -> 0355)
    anterior = {"0354": "0353", "0355": "0354"}[h]
    assert P7.SEMILLAS_SISTEMA_POR_HEAD[h] == P7.SEMILLAS_SISTEMA_POR_HEAD[anterior] == 13


@pytest.mark.parametrize("h", HEADS)
def test_p7_r25_lee_la_referencia_d111_del_runner(h):
    ref = P7.huellas_referencia(h)
    assert ref and ref == RUNNER.HUELLAS_D111_POR_HEAD[h] and set(ref) == set(P7.HUELLAS_CAMPOS)


# ------------------------------------------------------------------ P9 · ACL de runtime
@pytest.mark.parametrize("h", HEADS)
def test_p9_acl_derivada_del_contrato_del_runner(h):
    c = RUNNER.CONTRATOS_POR_HEAD[h]
    assert P9.CONTRATO_ACL_POR_HEAD[h] == {"SELECT": c["runtime_select"], "INSERT": c["runtime_insert"],
                                           "UPDATE": c["runtime_update"], "DELETE": c["runtime_delete"]}
    assert P9.CONTRATO_ACL_POR_HEAD[h] == P9.CONTRATO_ACL_POR_HEAD["0351"] == {"SELECT": 80, "INSERT": 74, "UPDATE": 68, "DELETE": 41}


@pytest.mark.parametrize("h", HEADS)
def test_p9_force_rls_no_cambia_porque_no_hay_tablas_nuevas(h):
    sql = _sql_sin_comentarios(h)
    assert not re.search(r"\bCREATE\s+TABLE\b", sql, re.I)
    assert RUNNER.CONTRATOS_POR_HEAD[h]["tablas"] == RUNNER.CONTRATOS_POR_HEAD["0351"]["tablas"]
    assert P9.CONTRATO_FORCE_RLS == 75


# ------------------------------------------------------------------ P5b · mapas FK/ACL
@pytest.mark.parametrize("h", HEADS)
def test_p5b_mapas_iguales_a_0351_porque_no_hay_cambio_de_acl_ni_fk(h):
    sql = _sql_sin_comentarios(h)
    assert not re.search(r"\b(GRANT|REVOKE|REFERENCES|FOREIGN\s+KEY)\b", sql, re.I)
    ref, ref51 = RUNNER.HUELLAS_D111_POR_HEAD[h], RUNNER.HUELLAS_D111_POR_HEAD["0351"]
    assert ref["h7_grants"] == ref51["h7_grants"]
    assert RUNNER.CONTRATOS_POR_HEAD[h]["foreign_keys"] == RUNNER.CONTRATOS_POR_HEAD["0351"]["foreign_keys"]
    assert P5B.RUNTIME_SIN_DELETE_POR_HEAD[h] == P5B.RUNTIME_SIN_DELETE_POR_HEAD["0351"]
    assert P5B.RUNTIME_UPDATE_FK_POR_HEAD[h] == P5B.RUNTIME_UPDATE_FK_POR_HEAD["0351"]


@pytest.mark.parametrize("h", HEADS)
def test_p5b_auditar_con_el_head_nuevo(h):
    class _DS:
        filas = {"entidades": {"s1": {"id": "s1", "tipo_entidad": "SERVICIO", "nombre": "s1"},
                               "i1": {"id": "i1", "tipo_entidad": "INVERSION", "nombre": "i1"}},
                 "contrato_servicios": {"cs": {"id": "cs", "contrato_entidad_id": "k", "servicio_entidad_id": "s1"}},
                 "entidad_relaciones": {"r": {"id": "r", "entidad_origen_id": "x", "entidad_destino_id": "i1"}}}
    r, r51 = P5B.auditar(_DS(), head=h), P5B.auditar(_DS(), head="0351")
    assert r["head_auditoria"] == h
    assert {k: v for k, v in r.items() if k != "head_auditoria"} == {k: v for k, v in r51.items() if k != "head_auditoria"}


def test_p5b_mapas_no_son_alias_del_0351():
    for h in HEADS:
        assert P5B.RUNTIME_SIN_DELETE_POR_HEAD[h] is not P5B.RUNTIME_SIN_DELETE_POR_HEAD["0351"]
        assert P5B.RUNTIME_UPDATE_FK_POR_HEAD[h] is not P5B.RUNTIME_UPDATE_FK_POR_HEAD["0351"]


# ------------------------------------------------------------------ run_clean_room · 0354 y 0355
def test_runner_declara_0354_y_0355_con_su_tests_exigidos():
    ex = RUNNER.TESTS_EXIGIDOS_POR_HEAD
    assert ex["0354"] == (*ex["0353"], "test_049_f06_01h_0354_garantias")
    assert ex["0355"] == (*ex["0354"], "test_050_f06_02_03_0355_roles_participante")
    assert RUNNER.CONTRATO_POR_DEFECTO is RUNNER.CONTRATOS_POR_HEAD["0355"]
    assert RUNNER.CONTRATOS_POR_HEAD["0355"] == RUNNER.CONTRATOS_POR_HEAD["0354"]
    assert RUNNER.CONTRATOS_POR_HEAD["0354"] == {**RUNNER.CONTRATOS_POR_HEAD["0353"], "funciones": 34,
                                                  "triggers_no_internos": 65, "constraint_triggers": 44}


def test_runner_huellas_0354_y_0355_solo_cambian_donde_toca():
    h = RUNNER.HUELLAS_D111_POR_HEAD
    assert {k for k in h["0354"] if h["0354"][k] != h["0353"][k]} == {"h2_constraints", "h5_triggers", "h6_funciones", "recuentos"}
    assert {k for k in h["0355"] if h["0355"][k] != h["0354"][k]} == {"h2_constraints"}
    assert h["0355"]["recuentos"] == h["0354"]["recuentos"] == "788/655/287/82/65/34/1024/3"


# ------------------------------------------------------------------ Paso A · marcas fisicas del head
@pytest.mark.parametrize("marcas, head", [((True, False, False, False), 353), ((True, True, False, False), 354),
                                          ((True, True, True, False), 355), ((True, True, True, True), 356)])
def test_head_de_marcas_devuelve_el_head_del_prefijo(marcas, head):
    assert PA.head_de_marcas(marcas) == head


@pytest.mark.parametrize("marcas", [(False, False, False, False), (False, True, True, False), (True, False, True, False),
                                    (True, True, False, True), (False, False, False, True), (False, True, False, False)])
def test_head_de_marcas_rehusa_marcas_incoherentes_o_ausentes(marcas):
    assert PA.head_de_marcas(marcas) is None


def test_la_marca_de_cada_head_sale_de_la_migration_real():
    assert "asociada_vivienda" in PA.SQL_MARCAS_HEAD and "asociada_vivienda" in _sql_sin_comentarios("0353")
    assert "fn_validar_cuadro_hipoteca" in PA.SQL_MARCAS_HEAD
    assert re.search(r"CREATE\s+(OR\s+REPLACE\s+)?FUNCTION\s+gapto\.fn_validar_cuadro_hipoteca\s*\(", _sql_sin_comentarios("0354"), re.I)
    s55 = _sql_sin_comentarios("0355")
    assert "ck_contrato_participantes__rol" in PA.SQL_MARCAS_HEAD and "ck_contrato_participantes__rol" in s55
    assert "AGENCIA" in PA.SQL_MARCAS_HEAD and "ADMINISTRADOR" in PA.SQL_MARCAS_HEAD and "AGENCIA" in s55 and "ADMINISTRADOR" in s55
    assert "fn_borrar_memo_cuadro_hipoteca" in PA.SQL_MARCAS_HEAD and "borrar" in PA.SQL_MARCAS_HEAD  # 0356


def test_paso_a_no_lleva_literales_de_head_en_el_codigo():
    arbol = ast.parse((MV3 / "rv3bis_paso_a.py").read_text(encoding="utf-8"))
    literales = {n.value for n in ast.walk(arbol) if isinstance(n, ast.Constant) and isinstance(n.value, str)}
    assert not {"0353", "0355", "0356"} & literales


def test_cargar_envdev_exige_que_el_head_fisico_sea_el_autorizado_del_bootstrap():
    cuerpo = (MV3 / "rv3bis_paso_a.py").read_text(encoding="utf-8").split("def cargar_envdev", 1)[1].split("\ndef ", 1)[0]
    assert "head_de_marcas(marcas) == int(head_envdev())" in cuerpo and "SystemExit(16)" in cuerpo


# ------------------------------------------------------------------ sobre la replica local desechable (GAPTO_TEST_DATABASE_URL)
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


def _marcas(c):
    return tuple(c.execute(PA.SQL_MARCAS_HEAD).fetchone())


def _sin_0356(c):
    """Retira las marcas de 0356 (funcion y triggers) dentro de la transaccion en curso; el fixture la revierte."""
    c.execute("DROP FUNCTION gapto.fn_borrar_memo_cuadro_hipoteca() CASCADE")


@pytestmark_db
def test_db_la_replica_0356_da_las_marcas_de_0356(con):
    assert _marcas(con) == (True, True, True, True) and PA.head_de_marcas(_marcas(con)) == 356


@pytestmark_db
def test_db_sin_las_marcas_de_0356_da_head_0355_y_se_revierte(con):
    _sin_0356(con)
    assert _marcas(con) == (True, True, True, False) and PA.head_de_marcas(_marcas(con)) == 355
    con.rollback()
    assert PA.head_de_marcas(_marcas(con)) == 356


@pytestmark_db
def test_db_sin_las_marcas_de_0354_y_0355_da_head_0353(con):
    _sin_0356(con)
    con.execute("ALTER FUNCTION gapto.fn_validar_cuadro_hipoteca(uuid[]) RENAME TO fn_validar_cuadro_hipoteca_x")
    con.execute("ALTER TABLE gapto.contrato_participantes RENAME CONSTRAINT ck_contrato_participantes__rol TO ck_contrato_participantes__rol_x")
    assert _marcas(con) == (True, False, False, False) and PA.head_de_marcas(_marcas(con)) == 353


@pytestmark_db
def test_db_sin_la_marca_de_0355_da_head_0354(con):
    _sin_0356(con)
    con.execute("ALTER TABLE gapto.contrato_participantes RENAME CONSTRAINT ck_contrato_participantes__rol TO ck_contrato_participantes__rol_x")
    assert _marcas(con) == (True, True, False, False) and PA.head_de_marcas(_marcas(con)) == 354
