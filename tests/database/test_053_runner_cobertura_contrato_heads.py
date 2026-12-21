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
#              ta-a1-04b): forma verificada. Desde 0.3.0 la 0357 SI esta registrada como head.
# Version: 0.1.0 (RUN0357 [F06-53]; 1217i)
# Version: 0.1.1 (INTEG 1217i [F06-16]: renumerado de 052 a 053 por colision con test_052_envdev_sin_fixtures)
# Version: 0.2.0 (INTEG2 1217r2 [F06-16]: la 0357 es SOLO LOCAL por decision 10e (test_055: ni run_clean_room ni ENV-DEV la
#              conocen), asi que se excluye de la cobertura del runner y se exige que NO este registrada como head;
#              antes el test exigia registrarla al integrar la rama. Registrarla es un mandato propio (T-P2-06).)
# Version: 0.3.2 (FIX-GATE 1221 [F06-56], 17bt: el runner 0.27.0 anade la exclusion explicita de modulos solo locales; la version minima exigida sube a 0.27.0)
# Version: 0.3.1 (FIX-0357 1221 [F06-56], 17br/17bs: el runner 0.26.0 reancla el SHA de la 0357 corregida; la version minima exigida sube a 0.26.0)
# Version: 0.3.0 (GATE-0357 1221 [SIN-ID], decision 17bl-4 T-GATE-01 a: se revierte la exclusion de 0.2.0; el runner 0.25.0
#              registra la 0357 con contrato, huellas D-111 medidas en replay local, referencia exigida y tests exigidos,
#              y este test lo exige (test_la_0357_esta_registrada_como_head_con_huellas_medidas).)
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


# 0.3.0: ya no hay migrations solo-locales sin declarar en el runner (la 0357 se registra en 0.25.0).
SOLO_LOCAL = frozenset()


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


def test_la_0357_esta_registrada_como_head_con_huellas_medidas():
    # Decision 17bl-4 (T-GATE-01 a): el runner 0.25.0 declara la 0357. Huellas D-111 medidas en replay local 0001..0357.
    assert "0357" in runner.CONTRATOS_POR_HEAD
    assert runner.CONTRATOS_POR_HEAD["0357"] == runner.CONTRATO_0357_PROVISIONAL
    assert "0357" in runner.HEADS_QUE_EXIGEN_REFERENCIA_D111
    assert runner.HUELLAS_D111_POR_HEAD["0357"] == runner.HUELLAS_D111_0357_PROVISIONAL
    assert runner.HUELLAS_D111_POR_HEAD["0357"]["recuentos"] == "818/685/298/84/70/36/1047/3"
    assert runner.HUELLAS_D111_POR_HEAD["0357"] != runner.HUELLAS_D111_POR_HEAD["0356"]
    assert "test_055_f06_04b_0357_revision_renta" in runner.tests_exigidos_de("0357")
    assert set(runner.tests_exigidos_de("0356")) < set(runner.tests_exigidos_de("0357"))
    # el contrato por defecto no sube: sigue en 0355 (decision de 0.23.0)
    assert runner.CONTRATO_POR_DEFECTO == runner.CONTRATOS_POR_HEAD["0355"]


# Huellas D-111 y contrato de 0357 MEDIDOS en replay local 0001..0357 (PostgreSQL 17.5 desechable, GATE-0357 1221).
# Se fijan aqui, fuera del runner, para que alterar un solo valor del registro lo detecte este test (mutante G-04..G-07).
MEDIDO_0357 = {
    "h1_columnas":    "bdf284af6f5931720ecbe97bd6d39016",
    "h2_constraints": "e766df1d302aa528dc7f7360945e9d1a",
    "h3_indices":     "ea5b2393cbc389ed0cf17c619d038811",
    "h4_policies":    "d04f1af37a62b4ae05201b8249b76e74",
    "h5_triggers":    "f7bb7df79b25bfe3e0a2e19a8ed96016",
    "h6_funciones":   "62b250b56a32ea3ee0a7a2c6e4448ed7",
    "h7_grants":      "c3bb0344eeb3feadfe7ab7d68d5b1e2e",
    "h8_vistas":      "bc29f409364899f99402b8ed06f77149",
    "recuentos":      "818/685/298/84/70/36/1047/3",
}
CONTRATO_MEDIDO_0357 = {"tablas": 82, "force_rls": 77, "policies": 84, "foreign_keys": 181, "unique_constraints": 44,
                        "exclude_constraints": 13, "funciones": 36, "triggers_no_internos": 70,
                        "runtime_select": 82, "runtime_insert": 76}


def test_huellas_y_contrato_de_0357_son_los_medidos_en_replay_local():
    assert runner.HUELLAS_D111_POR_HEAD["0357"] == MEDIDO_0357
    contrato = runner.CONTRATOS_POR_HEAD["0357"]
    for clave, valor in CONTRATO_MEDIDO_0357.items():
        assert contrato[clave] == valor, clave
    # el resto del contrato es el de 0356 (0357 no toca roles, extensiones, vistas ni constraint triggers)
    for clave, valor in runner.CONTRATO_0356.items():
        if clave not in CONTRATO_MEDIDO_0357:
            assert contrato[clave] == valor, clave


def test_version_del_runner_declara_0357():
    assert runner.VERSION_RUNNER >= "0.27.0"
