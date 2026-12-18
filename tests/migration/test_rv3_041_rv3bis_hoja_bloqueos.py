# ============================================================
# GAPTO MOBILE 2027
# Fichero: test_rv3_041_rv3bis_hoja_bloqueos.py
# Ruta: tests/migration/test_rv3_041_rv3bis_hoja_bloqueos.py
# Descripcion: RV3-BIS 17f · R5-prep. Bloqueos SINTETICOS (con la forma de explorar_apartando()) sin PII.
#              Discrimina la hoja local de bloqueos: una fila por bloqueo con clave tecnica, codigo y opcion por
#              defecto EXCLUIR_CON_MOTIVO y columnas de decision vacias; recuentos por codigo correctos; por stdout
#              y stderr nunca sale un valor de fila (17f-2); se niega a escribir dentro del repositorio o de una
#              carpeta con .git y a sobrescribir una hoja existente.
# Versión: 0.1.0  -- 1217e T3-R5prep (CANDIDATO N1, sirve a F06-93; no se integra).
# ============================================================
from __future__ import annotations

import csv
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
SCRIPT = RAIZ / "scripts" / "migration_v3" / "rv3bis_hoja_bloqueos.py"
_spec = importlib.util.spec_from_file_location("rv3bis_hoja_bloqueos", SCRIPT)
H = importlib.util.module_from_spec(_spec)
sys.modules["rv3bis_hoja_bloqueos"] = H
_spec.loader.exec_module(H)

# valores marcados: ninguno puede aparecer por stdout ni stderr
SECRETOS = ("SECRETO-CLAVE-A1", "SECRETO-CLAVE-B2", "SECRETO-COLUMNA", "SECRETO-RAIZ", "public.zz_secreto",
            "=FORMULA_SECRETA()", "codigo con valor SECRETO")
BLOQUEOS = [
    {"codigo": "S8_HUERFANO", "dominio": "dominio_6_hechos", "contenedor": "public.zz_secreto",
     "clave": "SECRETO-CLAVE-A1", "tipo": "RAIZ", "raiz": None, "fila": 12, "clase_delta": "NUEVA"},
    {"codigo": "S8_HUERFANO", "dominio": "dominio_6_hechos", "contenedor": "public.zz_secreto",
     "clave": "SECRETO-CLAVE-B2", "tipo": "DEPENDIENTE", "raiz": ["public.zz_secreto/SECRETO-RAIZ"]},
    {"codigo": "S4_CAMPO_SIN_DISPOSICION", "dominio": "r02_disposicion_campos", "nivel": "COLUMNA",
     "contenedor": "public.zz_secreto", "columna": "SECRETO-COLUMNA", "valores": 3, "tipo": "RAIZ", "raiz": None},
    {"codigo": "S9_HECHO_REALIZADO_POSTERIOR_AL_CORTE", "dominio": "dominio_6_hechos",
     "contenedor": "public.zz_secreto", "clave": "=FORMULA_SECRETA()", "tipo": "RAIZ", "raiz": None},
    {"codigo": "S8_ORIGEN_SIN_DISPOSICION", "dominio": "dominio_12_disposicion", "tipo": "IRRESOLUBLE",
     "contenedores": ["public.zz_secreto"], "n": "4"},
    {"codigo": "codigo con valor SECRETO", "dominio": None, "tipo": "IRRESOLUBLE", "raiz": None},
    {"codigo": "EXCEPCION_KeyError", "dominio": "dominio_5_reglas", "tipo": "DEPENDIENTE",
     "raiz": ["public.zz_secreto/SECRETO-RAIZ"], "traza": ["x.py:1"]},
]
ESPERADO = {"EXCEPCION_KeyError": 1, "OTRO_CODIGO_NO_DECLARADO": 1, "S4_CAMPO_SIN_DISPOSICION": 1,
            "S8_HUERFANO": 2, "S8_ORIGEN_SIN_DISPOSICION": 1, "S9_HECHO_REALIZADO_POSTERIOR_AL_CORTE": 1}


def _leer(p: Path) -> list:
    with open(p, encoding="utf-8-sig", newline="") as fh:
        return list(csv.DictReader(fh, delimiter=";"))


def _sin_secretos(texto: str):
    assert [s for s in SECRETOS if s in texto] == []
    assert "SECRETO" not in texto and "public." not in texto


# ------------------------------------------------------------------ hoja y recuentos
def test_hoja_una_fila_por_bloqueo_con_defecto_y_decision_vacia(tmp_path):
    rec = H.generar_hoja({"bloqueos": BLOQUEOS, "dataset": object()}, tmp_path)
    filas = _leer(tmp_path / H.NOMBRE_HOJA)
    assert len(filas) == len(BLOQUEOS)
    assert list(filas[0]) == list(H.COLUMNAS)
    assert {f["opcion_por_defecto"] for f in filas} == {"EXCLUIR_CON_MOTIVO"}
    assert {f[c] for f in filas for c in H.COLUMNAS_DECISION} == {""}
    assert [f["clave_tecnica"] for f in filas] == [
        "public.zz_secreto/SECRETO-CLAVE-A1", "public.zz_secreto/SECRETO-CLAVE-B2",
        "public.zz_secreto#SECRETO-COLUMNA", "public.zz_secreto/=FORMULA_SECRETA()",
        "SIN_CLAVE:public.zz_secreto", "SIN_CLAVE:", "SIN_CLAVE:"]
    assert [f["codigo"] for f in filas] == [b["codigo"] for b in BLOQUEOS]
    assert [f["tipo"] for f in filas] == [b["tipo"] for b in BLOQUEOS]
    assert filas[2]["nivel"] == "COLUMNA" and filas[0]["nivel"] == "FILA"
    assert filas[1]["raiz"] == "public.zz_secreto/SECRETO-RAIZ" and filas[0]["fila_hoja_v3"] == "12"
    assert rec == ESPERADO


def test_recuentos_por_codigo(tmp_path):
    assert H.recuentos(BLOQUEOS) == ESPERADO and sum(ESPERADO.values()) == len(BLOQUEOS)
    assert H.recuentos([]) == {}
    assert H.generar_hoja({"bloqueos": []}, tmp_path) == {}
    assert len(_leer(tmp_path / H.NOMBRE_HOJA)) == 0


def test_celda_que_empieza_como_formula_se_neutraliza(tmp_path):
    H.generar_hoja({"bloqueos": [{"codigo": "S8_HUERFANO", "contenedor": "=c", "clave": "k", "tipo": "RAIZ"},
                                 {"codigo": "S8_HUERFANO", "contenedor": "@c", "clave": "k", "tipo": "RAIZ"}]}, tmp_path)
    assert [f["clave_tecnica"] for f in _leer(tmp_path / H.NOMBRE_HOJA)] == ["'=c/k", "'@c/k"]


# ------------------------------------------------------------------ stdout y stderr sin valores (17f-2)
def _cli(*args):
    return subprocess.run([sys.executable, "-X", "utf8", str(SCRIPT), *map(str, args)], capture_output=True,
                          text=True, encoding="utf-8", cwd=str(RAIZ))


def test_stdout_solo_recuentos_por_codigo(tmp_path):
    entrada = tmp_path / "exploracion.json"
    entrada.write_text(json.dumps({"bloqueos": BLOQUEOS}), encoding="utf-8")
    salida = tmp_path / "hoja"
    salida.mkdir()
    r = _cli("--exploracion", entrada, "--salida", salida)
    assert r.returncode == 0, r.stderr
    _sin_secretos(r.stdout + r.stderr)
    lineas = r.stdout.strip().splitlines()
    assert lineas == [f"{c}\t{n}" for c, n in ESPERADO.items()] + [f"TOTAL\t{len(BLOQUEOS)}"]
    assert all(H.PATRON_CODIGO.fullmatch(x.split("\t")[0]) or x.split("\t")[0] in (H.CODIGO_OTRO, "TOTAL")
               for x in lineas)
    assert (salida / H.NOMBRE_HOJA).exists()


def test_main_en_proceso_no_imprime_valores(tmp_path, capsys):
    entrada = tmp_path / "exploracion.json"
    entrada.write_text(json.dumps({"bloqueos": BLOQUEOS}), encoding="utf-8")
    assert H.main(["--exploracion", str(entrada), "--salida", str(tmp_path)]) == 0
    out = capsys.readouterr()
    _sin_secretos(out.out + out.err)
    assert H.main(["--exploracion", str(entrada), "--salida", str(tmp_path)]) == 3  # ya existe
    out = capsys.readouterr()
    _sin_secretos(out.out + out.err)
    assert out.out == ""


@pytest.mark.parametrize("contenido", ["no es json", json.dumps({"otra": 1}), json.dumps({"bloqueos": ["SECRETO-CLAVE-A1"]})])
def test_entrada_no_valida_falla_sin_valores(tmp_path, capsys, contenido):
    entrada = tmp_path / "exploracion.json"
    entrada.write_text(contenido + (" SECRETO-CLAVE-A1" if contenido == "no es json" else ""), encoding="utf-8")
    assert H.main(["--exploracion", str(entrada), "--salida", str(tmp_path)]) == 4
    out = capsys.readouterr()
    _sin_secretos(out.out + out.err)
    assert not (tmp_path / H.NOMBRE_HOJA).exists()


# ------------------------------------------------------------------ negativa a escribir en el repositorio
def _rutas_del_repo():
    # la ultima sale del repo y vuelve a entrar: solo se reconoce resolviendo la ruta
    return [RAIZ, RAIZ / "data" / "migration_v3", RAIZ / "scripts" / ".." / "tests",
            Path(str(RAIZ).upper()), Path(str(RAIZ).lower()), RAIZ.parent / "no_es_el_repo" / ".." / RAIZ.name]


@pytest.mark.parametrize("idx", range(6))
def test_se_niega_a_escribir_dentro_del_repo(idx):
    destino = _rutas_del_repo()[idx]
    antes = sorted(p.name for p in destino.iterdir())
    with pytest.raises(H.ErrorHoja) as e:
        H.generar_hoja({"bloqueos": BLOQUEOS}, destino)
    # la negativa es la propia del repositorio, no solo la generica de cualquier carpeta con .git
    assert e.value.rc == 2 and "dentro del repositorio:" in str(e.value)
    assert sorted(p.name for p in destino.iterdir()) == antes
    assert not (destino / H.NOMBRE_HOJA).exists()


def test_cli_se_niega_a_escribir_en_el_repo(tmp_path):
    entrada = tmp_path / "exploracion.json"
    entrada.write_text(json.dumps({"bloqueos": BLOQUEOS}), encoding="utf-8")
    destino = RAIZ / "data" / "migration_v3"
    antes = sorted(str(p.relative_to(destino)) for p in destino.rglob("*"))
    r = _cli("--exploracion", entrada, "--salida", destino)
    assert r.returncode == 2 and r.stdout == ""
    _sin_secretos(r.stderr)
    assert sorted(str(p.relative_to(destino)) for p in destino.rglob("*")) == antes
    assert not (destino / H.NOMBRE_HOJA).exists()


def test_se_niega_bajo_cualquier_carpeta_con_git(tmp_path):
    otro = tmp_path / "otro_repo"
    (otro / ".git").mkdir(parents=True)
    (otro / "datos").mkdir()
    for d in (otro, otro / "datos"):
        with pytest.raises(H.ErrorHoja) as e:
            H.generar_hoja({"bloqueos": BLOQUEOS}, d)
        assert e.value.rc == 2 and not (d / H.NOMBRE_HOJA).exists()


def test_carpeta_relativa_o_inexistente_falla(tmp_path):
    for d in (Path("relativa"), tmp_path / "no_existe"):
        with pytest.raises(H.ErrorHoja) as e:
            H.generar_hoja({"bloqueos": BLOQUEOS}, d)
        assert e.value.rc == 2
    assert not (tmp_path / "no_existe").exists()


def test_no_sobrescribe_una_hoja_existente(tmp_path):
    (tmp_path / H.NOMBRE_HOJA).write_text("decisiones de Moises", encoding="utf-8")
    with pytest.raises(H.ErrorHoja) as e:
        H.generar_hoja({"bloqueos": BLOQUEOS}, tmp_path)
    assert e.value.rc == 3
    assert (tmp_path / H.NOMBRE_HOJA).read_text(encoding="utf-8") == "decisiones de Moises"
