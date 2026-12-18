# ============================================================
# GAPTO MOBILE 2027
# Fichero: test_rv3_042_rv3bis_serializador_y_paso_b.py
# Ruta: tests/migration/test_rv3_042_rv3bis_serializador_y_paso_b.py
# Descripcion: RV3-BIS 17f · R4-a (decision 17h-8, T-R1-02 opcion a). Sin datos reales: corpus y marcas
#              SINTETICAS.
#              - rv3bis_serializador.py incorporado como utilidad de salida agregada, sin guardas SB-13: lista
#                positiva de dominios; una emision con un valor fuera de dominio se rechaza entera y sin el valor.
#              - Paso A y Paso B se importan (sin carpeta de datos declarada y sin resolver nada al importar).
#              - Paso B «hoja-bloqueos» (R5-prep conectado): la hoja local con las claves queda en la carpeta de
#                datos; al compartible y a la consola solo llegan recuentos, total y SHA-256 (17f-2). No
#                sobrescribe una hoja existente.
#              Adaptado de test_rv3bis_002 (wt_rv3bis, b4ef2157...ebf) sin el ejecutor privado de SB-13.
# Version: 0.1.0  -- 1217e R4-a (CANDIDATO N1, sirve a F06-93; no se integra).
# ============================================================
from __future__ import annotations

import csv
import importlib.util
import io
import json
import subprocess
import sys
import tokenize
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
MV3 = RAIZ / "scripts" / "migration_v3"
SENSIBLE = "SINTETICO-IBAN-ES9900001111222233334444 Fulano Sintetico 1.234,56 EUR"
HEAD = subprocess.run(["git", "-C", str(RAIZ), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
VARIABLES = ("GAPTO_RV3_DATA_DIR", "GAPTO_RV3BIS_EVIDENCIA_DIR")


def _m(n):
    s = importlib.util.spec_from_file_location(n, MV3 / f"{n}.py")
    m = importlib.util.module_from_spec(s)
    sys.modules[n] = m
    s.loader.exec_module(m)
    return m


S = _m("rv3bis_serializador")


def _codigo_sin_comentarios(p: Path) -> str:
    toks = tokenize.generate_tokens(io.StringIO(p.read_text(encoding="utf-8")).readline)
    return " ".join(t.string for t in toks if t.type not in (tokenize.COMMENT, tokenize.STRING))


# ------------------------------------------------------------------ serializador (17h-8)
def test_serializador_sin_guardas_sb13():
    codigo = _codigo_sin_comentarios(MV3 / "rv3bis_serializador.py")
    for x in ("rv3bis_guarda", "rv3bis_privado", "rv3bis_sb13", "v3copia", "environ", "GuardaDestino"):
        assert x not in codigo, x
    assert "Version: 0.3.0" in (MV3 / "rv3bis_serializador.py").read_text(encoding="utf-8")


def test_emision_valida(tmp_path):
    f = tmp_path / "x.txt"
    f.write_bytes(b"abc")
    t = S.emitir([("a.hash", "hash", "0" * 64), ("commit", "commit", HEAD), ("v", "version", "0.36.0"),
                  ("h", "head", "0353"), ("n", "entero", 22), ("b", "booleano", True), ("c", "codigo", "PASS"),
                  ("stop", "codigo", "S4_CAMPO_SIN_DISPOSICION"), ("cls", "codigo", "D5b"),
                  ("t", "utc", "2026-12-17T13:00:00Z"), ("hf", "hash_fichero", str(f))], tmp_path / "o.json", RAIZ)
    d = json.loads(t)
    assert d["hf"] == "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad" and d["n"] == 22
    assert json.loads((tmp_path / "o.json").read_text(encoding="ascii")) == d


@pytest.mark.parametrize("dominio,valor", [
    ("codigo", SENSIBLE), ("codigo", "pass"), ("hash", SENSIBLE), ("hash", "A" * 64), ("entero", -1),
    ("entero", True), ("entero", 1.5), ("entero", "22"), ("entero", 10 ** 9), ("booleano", 1),
    ("version", "v0.36"), ("utc", "2026-12-17 13:00"), ("head", "353"), ("commit", "f" * 40),
    ("hash_fichero", "Z:/no/existe"), ("texto", "libre")])
def test_fuera_de_dominio_rechaza_entera_y_sin_valor(tmp_path, dominio, valor):
    destino = tmp_path / "o.json"
    with pytest.raises(S.Rechazo) as e:
        S.emitir([("ok", "codigo", "PASS"), ("campo", dominio, valor)], destino, RAIZ)
    assert not destino.exists()
    assert str(e.value).split(":", 1)[0] == "campo" and SENSIBLE not in str(e.value)


def test_nombre_de_campo_no_es_texto_libre(tmp_path):
    with pytest.raises(S.Rechazo) as e:
        S.emitir([(SENSIBLE, "entero", 1)], tmp_path / "o.json")
    assert SENSIBLE not in str(e.value)


def test_codigo_de_error_nunca_lleva_texto():
    class E(Exception):
        codigo = "S7_HASH_DATASET_DISTINTO"
    assert S.codigo_de_error(E(SENSIBLE), set()) == "S7_HASH_DATASET_DISTINTO"
    assert S.codigo_de_error(ValueError(SENSIBLE), set()) == "ERROR_NO_CATALOGADO"


# ------------------------------------------------------------------ Paso A y Paso B se importan
@pytest.mark.parametrize("nombre", ["rv3bis_paso_a", "rv3bis_paso_b"])
def test_los_pasos_se_importan_sin_carpeta_declarada(monkeypatch, nombre):
    for v in VARIABLES:
        monkeypatch.delenv(v, raising=False)
    m = _m(nombre)
    assert m.SER.emitir is not None and m.CD.validar_carpeta_datos is not None
    assert (m.V, m.INF, m.COMP) == (None, None, None) and m.datos_validos() is False


@pytest.mark.parametrize("nombre", ["rv3bis_paso_a", "rv3bis_paso_b"])
def test_importar_no_lee_el_entorno(monkeypatch, tmp_path, nombre):
    monkeypatch.setenv("GAPTO_RV3_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("GAPTO_RV3BIS_EVIDENCIA_DIR", str(tmp_path))
    m = _m(nombre)
    assert m.V is None and m.COMP is None


# ------------------------------------------------------------------ Paso B: hoja de bloqueos con salida agregada
def _bloqueos():
    return [
        {"codigo": "S4_CAMPO_SIN_DISPOSICION", "tipo": "RAIZ", "nivel": "FILA", "dominio": 6,
         "contenedor": "public.gastos", "clave": "CLAVE-" + SENSIBLE, "raiz": None, "fila": 7, "clase_delta": "NUEVA"},
        {"codigo": "S4_CAMPO_SIN_DISPOSICION", "tipo": "RAIZ", "nivel": "COLUMNA", "dominio": 12,
         "contenedor": "public.ingresos", "columna": "col_" + SENSIBLE, "valores": 3},
        {"codigo": "S8_CONTRATO_AUSENTE", "tipo": "DEPENDIENTE", "nivel": "FILA", "dominio": 6,
         "contenedor": "public.ingresos", "clave": "ING-" + SENSIBLE, "raiz": "public.contratos/" + SENSIBLE},
        {"codigo": "Texto libre " + SENSIBLE, "tipo": "IRRESOLUBLE", "nivel": "FILA", "contenedor": None}]


def _carpetas(tmp_path):
    datos, evid = tmp_path / "datos", tmp_path / "evidencia"
    (datos / "informes" / "paso_b").mkdir(parents=True)
    evid.mkdir()
    expl = datos / "informes" / "paso_b" / "r1_exploracion.json"
    expl.write_text(json.dumps({"bloqueos": _bloqueos(), "final": "COMPLETA", "cobertura": {}}), encoding="utf-8")
    return datos, evid, expl


def _paso_b(*args):
    return subprocess.run([sys.executable, "-X", "utf8", str(MV3 / "rv3bis_paso_b.py"), *args],
                          capture_output=True, text=True, encoding="utf-8", stdin=subprocess.DEVNULL)


def test_paso_b_hoja_bloqueos_solo_agregados(tmp_path):
    datos, evid, expl = _carpetas(tmp_path)
    r = _paso_b("hoja-bloqueos", "--compartible", "hoja.json", "--datos", str(datos), "--evidencia", str(evid))
    assert r.returncode == 0, r.stderr[-200:]
    comp = (evid / "hoja.json").read_text(encoding="ascii")
    d = json.loads(comp)
    assert d["accion.resultado"] == "PASS" and d["hoja.total"] == 4
    assert (d["hoja.cod.s4_campo_sin_disposicion"], d["hoja.cod.s8_contrato_ausente"],
            d["hoja.cod.otro_codigo_no_declarado"]) == (2, 1, 1)
    import hashlib
    hoja = datos / "hojas" / hashlib.sha256(expl.read_bytes()).hexdigest()[:16] / "HOJA_BLOQUEOS_RV3BIS.csv"
    assert d["hoja.sha256"] == hashlib.sha256(hoja.read_bytes()).hexdigest()
    assert d["hoja.exploracion.sha256"] == hashlib.sha256(expl.read_bytes()).hexdigest()
    # el detalle existe, pero solo en la carpeta de datos
    filas = list(csv.DictReader(io.StringIO(hoja.read_text(encoding="utf-8-sig")), delimiter=";"))
    assert len(filas) == 4 and SENSIBLE in filas[0]["clave_tecnica"]
    for canal in (comp, r.stdout, r.stderr):
        assert SENSIBLE not in canal and "Fulano" not in canal and "1.234,56" not in canal
    assert not list(evid.glob("*.csv"))


def test_paso_b_hoja_no_sobrescribe(tmp_path):
    datos, evid, _ = _carpetas(tmp_path)
    assert _paso_b("hoja-bloqueos", "--compartible", "h1.json", "--datos", str(datos),
                   "--evidencia", str(evid)).returncode == 0
    r = _paso_b("hoja-bloqueos", "--compartible", "h2.json", "--datos", str(datos), "--evidencia", str(evid))
    d = json.loads((evid / "h2.json").read_text(encoding="ascii"))
    assert r.returncode == 2 and (d["accion.resultado"], d["accion.salida"]) == ("FAIL", 33)
    assert SENSIBLE not in r.stdout + r.stderr


def test_paso_b_hoja_sin_exploracion_falla_cerrado(tmp_path):
    datos, evid = tmp_path / "datos", tmp_path / "evidencia"
    datos.mkdir()
    evid.mkdir()
    r = _paso_b("hoja-bloqueos", "--compartible", "h.json", "--datos", str(datos), "--evidencia", str(evid))
    d = json.loads((evid / "h.json").read_text(encoding="ascii"))
    assert r.returncode == 2 and (d["accion.resultado"], d["accion.salida"]) == ("FAIL", 30)
    assert not (datos / "hojas").exists()


def test_paso_b_hoja_en_proceso_campos_validos(tmp_path):
    datos, evid, _ = _carpetas(tmp_path)
    B = _m("rv3bis_paso_b")
    B.configurar(str(datos), str(evid))
    campos = B.hoja_bloqueos()
    assert {n for n, _, _ in campos} >= {"hoja.total", "hoja.sha256", "hoja.exploracion.sha256", "hoja.version"}
    assert all(dom in ("entero", "hash_fichero", "version") for _, dom, _ in campos)
    S.construir(campos)  # todos los campos pasan la lista positiva


@pytest.mark.parametrize("compartible", ["..\\fuera.json", "sub/x.json"])
def test_compartible_es_solo_un_nombre_de_fichero(tmp_path, compartible):
    datos, evid, _ = _carpetas(tmp_path)
    r = _paso_b("hoja-bloqueos", "--compartible", compartible, "--datos", str(datos), "--evidencia", str(evid))
    assert r.returncode == 3 and not (tmp_path / "fuera.json").exists() and not (datos / "hojas").exists()


@pytest.mark.parametrize("datos,rc,codigo", [("G:\\Datos\\rv3", 4, "DATOS_EN_DRIVE"),
                                             ("D:\\Perfil\\My Drive\\rv3", 4, "DATOS_EN_DRIVE"),
                                             ("REPO", 5, "DATOS_EN_REPOSITORIO")])
def test_paso_b_carpeta_de_datos_en_drive_o_en_el_repo(tmp_path, datos, rc, codigo):
    evid = tmp_path / "evidencia"
    evid.mkdir()
    datos = str(RAIZ / "data") if datos == "REPO" else datos
    r = _paso_b("hoja-bloqueos", "--compartible", "h.json", "--datos", datos, "--evidencia", str(evid))
    assert r.returncode == rc and r.stderr.strip() == f"carpeta no valida: {codigo}" and r.stdout == ""
    assert list(evid.iterdir()) == []
