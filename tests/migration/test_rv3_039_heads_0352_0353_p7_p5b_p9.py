# ============================================================
# GAPTO MOBILE 2027
# Fichero: test_rv3_039_heads_0352_0353_p7_p5b_p9.py
# Ruta: tests/migration/test_rv3_039_heads_0352_0353_p7_p5b_p9.py
# Descripcion: RV3 · 1217e T3-R2. Declaracion de los heads 0352 y 0353 (ENV-DEV autorizado = 0353) en P7
#              (SEMILLAS_SISTEMA_POR_HEAD y referencia R25/D-111), P5b (mapas FK/ACL por head) y P9
#              (CONTRATO_ACL_POR_HEAD). Cada valor esperado se DERIVA de la evidencia del repositorio y no se
#              copia del codigo bajo prueba: el SQL de las migrations 0352 y 0353 (sin INSERT de semillas, sin
#              GRANT/REVOKE ni FK; matriz de runtime 80/74/68/41 de sus postchecks; tipos_hecho = 10 en el
#              postcheck de 0352) y el contrato del runner (CONTRATOS_POR_HEAD, HUELLAS_D111_POR_HEAD,
#              HEAD_AUTORIZADO_ENVDEV de bootstrap_dev_db). Sin base de datos.
# Versión: 0.1.1  -- 1217r2 INTEG2: ENV-DEV autorizado = 0355 tras integrar el tren (test_044).
# Version: 0.2.1 (historial completo mas abajo; 0.2.1 = sin cambio de logica, 1217o R6-0356; repetida arriba por la regla R07 del gate)
# Versión: 0.1.0  -- 1217e T3-R2 (CANDIDATO N1, sirve a F06-93; no se integra).
# Versión: 0.2.0  -- 1217n R6-0355: el head autorizado de ENV-DEV pasa a 0355 (test_rv3_048 lo fija y declara 0354 y 0355); aqui el
#     test solo exige que el head autorizado este cubierto en P7, P5b y P9 y que 0352 y 0353 sigan declarados.
# Versión: 0.2.1  -- 1217o R6-0356: sin cambio de logica; el head autorizado pasa a 0356 (test_rv3_049 lo fija y declara 0356).
# ============================================================
from __future__ import annotations

import ast
import importlib.util
import re
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
MV3 = RAIZ / "scripts" / "migration_v3"
MIGS = {"0352": RAIZ / "migrations" / "0352_f06_01_b2_completitud_coste.sql",
        "0353": RAIZ / "migrations" / "0353_f06_01_categoria_asociada_vivienda.sql"}
HEADS = ("0352", "0353")


def _carga(nombre, ruta):
    s = importlib.util.spec_from_file_location(nombre, ruta)
    m = importlib.util.module_from_spec(s)
    sys.modules[nombre] = m
    s.loader.exec_module(m)
    return m


P7 = _carga("rv3_p7_integridad", MV3 / "rv3_p7_integridad.py")
P5B = _carga("rv3_p5b_rf04015", MV3 / "rv3_p5b_rf04015.py")
P9 = _carga("rv3_p9_runtime", MV3 / "rv3_p9_runtime.py")
RUNNER = _carga("rcr_039", RAIZ / "scripts" / "postgres" / "run_clean_room.py")


def _sql_sin_comentarios(h: str) -> str:
    return "\n".join(l.split("--", 1)[0] for l in MIGS[h].read_text(encoding="utf-8").splitlines())


def _head_envdev() -> str:
    arbol = ast.parse((RAIZ / "scripts" / "dev" / "bootstrap_dev_db.py").read_text(encoding="utf-8"))
    for n in ast.walk(arbol):
        if isinstance(n, ast.Assign) and any(getattr(t, "id", None) == "HEAD_AUTORIZADO_ENVDEV" for t in n.targets):
            return ast.literal_eval(n.value)
    raise AssertionError("HEAD_AUTORIZADO_ENVDEV no encontrado")


def test_envdev_autorizado_esta_cubierto_y_0352_0353_siguen_declarados():
    assert _head_envdev() in P7.SEMILLAS_SISTEMA_POR_HEAD and _head_envdev() in P9.CONTRATO_ACL_POR_HEAD
    assert _head_envdev() in P5B.RUNTIME_SIN_DELETE_POR_HEAD and _head_envdev() >= "0353"
    for h in HEADS:
        assert h in P7.SEMILLAS_SISTEMA_POR_HEAD and h in P5B.RUNTIME_SIN_DELETE_POR_HEAD
        assert h in P5B.RUNTIME_UPDATE_FK_POR_HEAD and h in P9.CONTRATO_ACL_POR_HEAD


# ------------------------------------------------------------------ P7 · semillas
@pytest.mark.parametrize("h", HEADS)
def test_p7_semillas_derivadas_de_la_migration(h):
    sql = _sql_sin_comentarios(h)
    assert not re.search(r"INSERT\s+INTO\s+gapto\.(tipos_hecho|metricas_definicion)", sql, re.I)
    assert not re.search(r"(DELETE\s+FROM|UPDATE)\s+gapto\.(tipos_hecho|metricas_definicion)", sql, re.I)
    # sin DML de semillas, el recuento del head es el de su predecesor (0351 -> 0352 -> 0353)
    anterior = {"0352": "0351", "0353": "0352"}[h]
    assert P7.SEMILLAS_SISTEMA_POR_HEAD[h] == P7.SEMILLAS_SISTEMA_POR_HEAD[anterior]


def test_p7_semillas_0352_cuadran_con_su_postcheck():
    # postcheck de 0352: tipos_hecho = 10; metricas contractuales de P7 = 3
    m = re.search(r"FROM gapto\.tipos_hecho;\s*IF v_n <> (\d+) THEN", _sql_sin_comentarios("0352"))
    assert m and P7.SEMILLAS_SISTEMA_POR_HEAD["0352"] == int(m.group(1)) + len(P7.SEMILLAS_0330["metricas_definicion"])


@pytest.mark.parametrize("h", HEADS)
def test_p7_r25_lee_la_referencia_d111_del_runner(h):
    ref = P7.huellas_referencia(h)
    assert ref and ref == RUNNER.HUELLAS_D111_POR_HEAD[h] and set(ref) == set(P7.HUELLAS_CAMPOS)


# ------------------------------------------------------------------ P9 · ACL de runtime
@pytest.mark.parametrize("h", HEADS)
def test_p9_acl_derivada_del_postcheck_y_del_runner(h):
    sql = _sql_sin_comentarios(h)
    literales = set(re.findall(r"IS DISTINCT FROM '(\d+/\d+/\d+/\d+)'", sql))
    assert len(literales) == 1
    s, i, u, d = (int(x) for x in literales.pop().split("/"))
    c = RUNNER.CONTRATOS_POR_HEAD[h]
    assert (s, i, u, d) == (c["runtime_select"], c["runtime_insert"], c["runtime_update"], c["runtime_delete"])
    assert P9.CONTRATO_ACL_POR_HEAD[h] == {"SELECT": s, "INSERT": i, "UPDATE": u, "DELETE": d}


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
