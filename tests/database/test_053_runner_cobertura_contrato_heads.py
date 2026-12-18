# ============================================================
# GAPTO MOBILE 2027
# Fichero: test_053_runner_cobertura_contrato_heads.py
# Ruta: tests/database/test_053_runner_cobertura_contrato_heads.py
# Descripcion: RUN0357 [F06-53]. El contrato del runner de clean-room cubre todas
#              las migrations hasta el head declarado: cada head >= 0350 con
#              migration tiene contrato, referencia D-111 completa (8 huellas +
#              recuentos) y tests exigidos existentes; la ultima migration del
#              repo esta declarada. Sin base de datos: solo lee ficheros y
#              importa el runner. Estructura provisional de 0357 (rama
#              ta-a1-04b): forma verificada, sin registrar como head.
# Version: 0.1.0 (RUN0357 [F06-53]; 1217i)
# Version: 0.1.1 (INTEG 1217i [F06-16]: renumerado de 052 a 053 por colision con test_052_envdev_sin_fixtures)
# Version: 0.2.0 (INTEG2 1217r2 [F06-16]: la 0357 es SOLO LOCAL por decision 10e (test_055: ni run_clean_room ni ENV-DEV la
#              conocen), asi que se excluye de la cobertura del runner y se exige que NO este registrada como head;
#              antes el test exigia registrarla al integrar la rama. Registrarla es un mandato propio (T-P2-06).)
# ============================================================
from __future__ import annotations

import importlib.util
import pathlib
import re

RAIZ = pathlib.Path(__file__).resolve().parents[2]
_SPEC = importlib.util.spec_from_file_location(
    "rcr_052", RAIZ / "scripts" / "postgres" / "run_clean_room.py")
runner = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(runner)

CLAVES_D111 = {"h1_columnas", "h2_constraints", "h3_indices", "h4_policies",
               "h5_triggers", "h6_funciones", "h7_grants", "h8_vistas", "recuentos"}


def _numeros_migrations():
    return sorted(m.group(1) for f in (RAIZ / "migrations").glob("*.sql")
                  if (m := re.match(r"(\d{4})_", f.name)))


# Decision 10e (5c8d6a6c...): migrations aplicadas solo en bases locales desechables; el runner no las declara.
SOLO_LOCAL = frozenset({"0357"})


def _heads_desde_0350():
    return [n for n in _numeros_migrations() if n >= "0350" and n not in SOLO_LOCAL]


def test_toda_migration_desde_0350_tiene_contrato_declarado():
    sin_contrato = [n for n in _heads_desde_0350() if n not in runner.CONTRATOS_POR_HEAD]
    assert not sin_contrato, f"migrations sin contrato en el runner: {sin_contrato}"


def test_todo_contrato_desde_0350_corresponde_a_una_migration():
    existentes = set(_numeros_migrations())
    huerfanos = [h for h in runner.CONTRATOS_POR_HEAD if h >= "0350" and h not in existentes]
    assert not huerfanos, f"contratos sin migration: {huerfanos}"


def test_ultima_migration_es_el_mayor_head_declarado():
    declaradas = [n for n in _numeros_migrations() if n not in SOLO_LOCAL]
    assert declaradas[-1] == max(runner.CONTRATOS_POR_HEAD)


def test_heads_con_referencia_d111_completa():
    for head in runner.CONTRATOS_POR_HEAD:
        exige, ref = runner.referencia_d111_de(head)
        if not exige:
            continue
        assert ref is not None, f"head {head} exige referencia D-111 y no la tiene"
        assert set(ref) == CLAVES_D111, f"head {head}: claves de referencia incompletas"


def test_heads_desde_0350_exigen_referencia_y_tests_existentes():
    for head in (h for h in runner.CONTRATOS_POR_HEAD if h >= "0350"):
        assert head in runner.HEADS_QUE_EXIGEN_REFERENCIA_D111, head
        modulos = runner.tests_exigidos_de(head)
        assert modulos, f"head {head} sin tests exigidos"
        for modulo in modulos:
            assert (RAIZ / "tests" / "database" / f"{modulo}.py").is_file(), (head, modulo)


def test_contrato_por_defecto_es_un_contrato_declarado():
    assert any(runner.CONTRATO_POR_DEFECTO == c for c in runner.CONTRATOS_POR_HEAD.values())


def test_estructura_provisional_0357_tiene_la_forma_del_contrato():
    prov = runner.CONTRATO_0357_PROVISIONAL
    assert set(prov) == set(runner.CONTRATO_0356)
    assert set(runner.HUELLAS_D111_0357_PROVISIONAL) == CLAVES_D111
    assert runner.HUELLAS_D111_0357_PROVISIONAL != runner.HUELLAS_D111_POR_HEAD["0356"]


def test_la_0357_solo_local_no_se_registra_como_head():
    # Decision 10e: la 0357 no entra en los contratos ni en las huellas del runner hasta un mandato propio (T-P2-06).
    assert "0357" not in runner.CONTRATOS_POR_HEAD
    assert "0357" not in runner.HUELLAS_D111_POR_HEAD
    assert "0357" not in runner.HEADS_QUE_EXIGEN_REFERENCIA_D111
