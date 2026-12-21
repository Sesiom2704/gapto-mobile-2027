# ============================================================
# GAPTO MOBILE 2027
# Fichero: test_057_f06_fixgate_exclusion_gate_proveedor.py
# Ruta: tests/database/test_057_f06_fixgate_exclusion_gate_proveedor.py
# Descripcion: FIX-GATE 1221 [F06-56] (decision 17bt, T-NEON-03 a). Contrato de la exclusion EXPLICITA de test_052 y test_056
#              del gate de PROVEEDOR (runner 0.27.0). Sin base de datos. Garantiza:
#                - la lista de excluidos es EXACTAMENTE esos dos modulos, con su motivo escrito (no se amplia en silencio);
#                - la exclusion solo se acepta con --gate-proveedor: sin el flag, el veredicto no cambia;
#                - con el flag, un JUnit al que le falte CUALQUIER otro modulo de tests/database o tests/backend da razon de fallo;
#                - los dos modulos siguen existiendo y no estan ignorados en local (ningun conftest los salta);
#                - el manifiesto recibe el bloque `gate_proveedor` con la lista y el motivo.
# Version: 0.1.0 (FIX-GATE 1221 [F06-56])
# ============================================================
from __future__ import annotations

import importlib.util
import pathlib
import subprocess
import sys

RAIZ = pathlib.Path(__file__).resolve().parents[2]
_SPEC = importlib.util.spec_from_file_location("rcr_057", RAIZ / "scripts" / "postgres" / "run_clean_room.py")
runner = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(runner)

EXCLUIDOS = {"test_052_envdev_sin_fixtures", "test_056_f06_fix0357_grants_no_superusuario"}


def _junit(modulos) -> dict:
    return {"tests": len(modulos), "failures": 0, "errors": 0, "skipped": 0,
            "modulos_ejecutados": sorted(modulos), "modulos_con_fallo": [], "modulos_con_saltos": []}


def _veredicto(junit, **kw):
    return runner.veredicto("0357", "0002", runner.SCOPE_BASE, [], junit, True, dict(runner.HUELLAS_D111_POR_HEAD["0357"]), **kw)


def test_lista_de_excluidos_es_exactamente_la_declarada():
    assert set(runner.TESTS_SOLO_LOCALES_EN_GATE_PROVEEDOR) == EXCLUIDOS


def test_cada_exclusion_lleva_el_motivo_escrito_y_el_modulo_existe():
    for modulo, motivo in runner.TESTS_SOLO_LOCALES_EN_GATE_PROVEEDOR.items():
        assert "SET SESSION AUTHORIZATION" in motivo and "neondb_owner" in motivo, modulo
        assert "requiere host local / CREATE ROLE" in motivo, modulo
        assert (RAIZ / "tests" / "database" / f"{modulo}.py").is_file(), modulo


def test_argumentos_pytest_ignoran_solo_los_dos_modulos():
    assert sorted(runner.argumentos_pytest_gate_proveedor()) == sorted(
        f"--ignore=tests/database/{m}.py" for m in EXCLUIDOS)


def test_cli_lista_las_exclusiones_sin_base_de_datos():
    r = subprocess.run([sys.executable, "-X", "utf8", "-I", str(RAIZ / "scripts" / "postgres" / "run_clean_room.py"),
                        "--listar-exclusiones-gate"], capture_output=True, text=True, cwd=RAIZ, timeout=60)
    assert r.returncode == 0, r.stderr
    ultima = r.stdout.strip().splitlines()[-1]
    assert ultima.split() == runner.argumentos_pytest_gate_proveedor()
    for m in EXCLUIDOS:
        assert f"# {m}:" in r.stdout


def test_en_local_los_dos_modulos_no_se_ignoran():
    # Ningun conftest ni fichero de configuracion de la suite los excluye: en local siguen corriendo.
    for conf in list((RAIZ / "tests").rglob("conftest.py")) + [RAIZ / "pytest.ini", RAIZ / "pyproject.toml", RAIZ / "tox.ini"]:
        if conf.is_file():
            texto = conf.read_text(encoding="utf-8", errors="replace")
            assert "collect_ignore" not in texto, conf
            for m in EXCLUIDOS:
                assert m not in texto, (conf, m)


def test_la_suite_del_gate_incluye_los_dos_modulos_en_el_disco():
    assert EXCLUIDOS <= runner.modulos_de_la_suite(RAIZ)


def test_con_flag_el_junit_sin_los_dos_excluidos_no_da_razon():
    repo = runner.modulos_de_la_suite(RAIZ)
    razones = runner.razones_gate_proveedor(_junit(repo - EXCLUIDOS), repo)
    assert razones == []


def test_con_flag_un_tercer_modulo_ausente_da_razon_de_fallo():
    repo = runner.modulos_de_la_suite(RAIZ)
    for ausente in ("test_048_f06_cat_viv_0353", "test_053_runner_cobertura_contrato_heads"):
        razones = runner.razones_gate_proveedor(_junit(repo - EXCLUIDOS - {ausente}), repo)
        assert len(razones) == 1 and ausente in razones[0], razones
    backend = sorted(m for m in repo if (RAIZ / "tests" / "backend" / f"{m}.py").is_file())
    assert backend, "debe haber modulos en tests/backend"
    razones = runner.razones_gate_proveedor(_junit(repo - EXCLUIDOS - {backend[0]}), repo)
    assert len(razones) == 1 and backend[0] in razones[0], razones


def test_veredicto_con_flag_registra_razon_y_sin_flag_no_cambia():
    repo = runner.modulos_de_la_suite(RAIZ)
    j_ok = _junit(repo - EXCLUIDOS)
    j_mal = _junit(repo - EXCLUIDOS - {"test_048_f06_cat_viv_0353"})
    # el head 0357 exige test_055 etc.: se comparan solo las razones del gate de proveedor
    _r, razones_ok = _veredicto(j_ok, gate_proveedor=True, modulos_repo=repo)
    _r, razones_mal = _veredicto(j_mal, gate_proveedor=True, modulos_repo=repo)
    assert not [x for x in razones_ok if x.startswith("gate de proveedor")]
    assert [x for x in razones_mal if x.startswith("gate de proveedor")]
    _r, razones_sin_flag = _veredicto(j_mal)
    assert not [x for x in razones_sin_flag if x.startswith("gate de proveedor")]


def test_con_flag_y_sin_lista_de_modulos_falla_cerrado():
    repo = runner.modulos_de_la_suite(RAIZ)
    _r, razones = _veredicto(_junit(repo - EXCLUIDOS), gate_proveedor=True, modulos_repo=None)
    assert any("falta la lista de modulos" in x for x in razones)


def test_bloque_del_manifiesto_deja_lista_y_motivo():
    repo = runner.modulos_de_la_suite(RAIZ)
    b = runner.bloque_gate_proveedor(True, _junit(repo - EXCLUIDOS))
    assert b["activo"] is True
    assert set(b["excluidos_solo_locales"]) == EXCLUIDOS
    assert all("neondb_owner" in v for v in b["excluidos_solo_locales"].values())
    assert set(b["ausentes_del_junit"]) == EXCLUIDOS
    assert runner.bloque_gate_proveedor(False, None) == {"activo": False}


def test_version_del_runner_declara_la_exclusion():
    assert runner.VERSION_RUNNER >= "0.27.0"
