# ============================================================
# GAPTO MOBILE 2027
# Fichero: test_rv3_047_heads_0354_0357_p7_p9.py
# Ruta: tests/migration/test_rv3_047_heads_0354_0357_p7_p9.py
# Descripcion: RV3 / 1219 P7P9 (T-P2-07). P7 y P9 dejan de estar fijados a 0330..0353: declaran los heads 0354..0357.
#              Cada valor esperado se DERIVA del SQL de las migrations y del contrato del runner, no se copia del
#              codigo bajo prueba: sin DML de semillas (P7: 13 como 0351), sin GRANT/CREATE TABLE en 0354..0356 y
#              matriz de runtime/FORCE RLS de 0357 desde CONTRATO_0357_PROVISIONAL (dos tablas nuevas). Un head no
#              declarado falla cerrado. Sin base de datos.
# Version: 0.1.0  -- 1219 P7P9 (CANDIDATO N1, sin push).
# ============================================================
from __future__ import annotations

import importlib.util
import re
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
MV3 = RAIZ / "scripts" / "migration_v3"
MIGS = {"0354": "0354_f06_01h_garantias_hipoteca.sql", "0355": "0355_f06_02_03_alq_roles_participante.sql",
        "0356": "0356_f06_t4_g2_dedup.sql", "0357": "0357_f06_04b_revision_renta.sql"}
HEADS = tuple(MIGS)


def _carga(nombre, ruta):
    s = importlib.util.spec_from_file_location(nombre, ruta)
    m = importlib.util.module_from_spec(s)
    sys.modules[nombre] = m
    s.loader.exec_module(m)
    return m


P7 = _carga("rv3_p7_integridad", MV3 / "rv3_p7_integridad.py")
P9 = _carga("rv3_p9_runtime", MV3 / "rv3_p9_runtime.py")
RUNNER = _carga("rcr_047", RAIZ / "scripts" / "postgres" / "run_clean_room.py")


def _sql(h: str) -> str:
    t = (RAIZ / "migrations" / MIGS[h]).read_text(encoding="utf-8")
    return "\n".join(l.split("--", 1)[0] for l in t.splitlines())


@pytest.mark.parametrize("h", HEADS)
def test_p7_semillas_sin_dml_y_iguales_a_0351(h):
    assert not re.search(r"(INSERT\s+INTO|DELETE\s+FROM|UPDATE)\s+gapto\.(tipos_hecho|metricas_definicion)",
                         _sql(h), re.I)
    assert P7.SEMILLAS_SISTEMA_POR_HEAD[h] == P7.SEMILLAS_SISTEMA_POR_HEAD["0351"] == 13


def test_p7_head_no_declarado_sigue_fallando_cerrado():
    assert "0358" not in P7.SEMILLAS_SISTEMA_POR_HEAD and "0358" not in P9.CONTRATO_ACL_POR_HEAD


@pytest.mark.parametrize("h", ("0354", "0355", "0356"))
def test_p9_acl_sin_cambios_de_grant_ni_tablas(h):
    sql = _sql(h)
    assert not re.search(r"\b(GRANT|REVOKE|CREATE\s+TABLE)\b", sql, re.I)
    c = RUNNER.CONTRATOS_POR_HEAD[h]
    assert P9.CONTRATO_ACL_POR_HEAD[h] == P9.CONTRATO_ACL_POR_HEAD["0351"] == {
        "SELECT": c["runtime_select"], "INSERT": c["runtime_insert"], "UPDATE": c["runtime_update"],
        "DELETE": c["runtime_delete"]}
    assert P9.CONTRATO_FORCE_RLS_POR_HEAD.get(h, P9.CONTRATO_FORCE_RLS) == c["force_rls"] == 75


def test_p9_0357_derivada_del_sql_y_del_contrato_provisional():
    sql = _sql("0357")
    assert len(re.findall(r"CREATE\s+TABLE\s+gapto\.", sql, re.I)) == 2          # renta_revisiones, contrato_topes_renta
    assert re.search(r"GRANT\s+SELECT,\s*INSERT\s+ON\s+gapto\.renta_revisiones\s+TO\s+gapto_runtime", sql, re.I)
    assert re.search(r"GRANT\s+UPDATE\s*\(vigente_hasta\)\s+ON\s+gapto\.contrato_topes_renta", sql, re.I)
    c = RUNNER.CONTRATO_0357_PROVISIONAL
    base = RUNNER.CONTRATOS_POR_HEAD["0356"]
    # UPDATE solo de columna: has_table_privilege no lo cuenta; DELETE no cambia
    assert P9.CONTRATO_ACL_POR_HEAD["0357"] == {"SELECT": c["runtime_select"], "INSERT": c["runtime_insert"],
                                                "UPDATE": base["runtime_update"], "DELETE": base["runtime_delete"]}
    assert P9.CONTRATO_ACL_POR_HEAD["0357"] == {"SELECT": 82, "INSERT": 76, "UPDATE": 68, "DELETE": 41}
    assert P9.CONTRATO_FORCE_RLS_POR_HEAD["0357"] == c["force_rls"] == 77


def test_p9_sonda_acl_usa_el_force_rls_del_head():
    class _C:
        def __init__(self, force):
            self.force = force

        def execute(self, sql, *a):
            outer = self

            class _R:
                def fetchone(self_):
                    if "pg_roles" in sql:
                        return (False, False)
                    return (82, 76, 68, 41, outer.force)
            return _R()
    assert P9.sonda_acl(_C(77), "0357")["resultado"] == "PASS"
    assert P9.sonda_acl(_C(75), "0357")["resultado"] == "FAIL"      # 75 con la matriz de 0357: deriva
    assert P9.sonda_acl(_C(77), "0356")["resultado"] == "FAIL"      # 0356 sigue exigiendo 80/74/68/41 y 75
    assert P9.sonda_acl(_C(77), "0358")["resultado"] == "FAIL"      # head no declarado: fail-closed


def test_p7_main_falla_cerrado_si_el_runner_no_declara_la_referencia(tmp_path, capsys):
    rc = P7.main(["--dsn-auditoria", "x", "--xid-carga", "1", "--mapeos", "0", "--hechos", "0",
                  "--registros-origen", "0", "--salida", str(tmp_path), "--head", "0357"])
    assert rc == 2 and "0357" in capsys.readouterr().err
