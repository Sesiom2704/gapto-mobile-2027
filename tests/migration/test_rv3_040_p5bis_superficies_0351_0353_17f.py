# ============================================================
# GAPTO MOBILE 2027
# Fichero: test_rv3_040_p5bis_superficies_0351_0353_17f.py
# Ruta: tests/migration/test_rv3_040_p5bis_superficies_0351_0353_17f.py
# Descripcion: RV3-BIS / P5-RV3BIS 0.39.0 (plan 17f v0.2 §4 R3, tarjeta T-17F-03 opcion a por defecto). Corpus
#              SINTETICO sin PII. Discrimina las reglas por defecto de las superficies de 0351-0353 sin fuente en V3:
#              categorias_financieras.asociada_vivienda = false (17F-R3-VIVIENDA), completitud declarada del coste
#              de propiedades = NULL (17F-R3-COSTE), contratos.habitacion = NULL (17F-R3-HABITACION) y
#              hecho_efectos.causa_valor_activo = NULL (17F-R3-CAUSA). Cada regla deja el valor explicito en la
#              fila y una entrada de ledger con su recuento; un valor previo distinto del defecto o un efecto
#              VALOR_ACTIVO fallan cerrado (no se inventa ni se pisa nada). Con laboratorio RV3_IMPORT (0353) el
#              contrato fisico admite el dataset y rechaza los valores que la regla impide.
# Versión: 0.1.1  -- 1220 RENT [SIN-ID]: el cfg apaga RENTAS_SINTETICAS_ACTIVA (este modulo no prueba las rentas; evita la marca 17aw-1 en los mapeos).
# Versión: 0.1.0  -- 1217e T3-R3 (CANDIDATO N1, sirve a F06-93; no se integra).
# ============================================================
from __future__ import annotations

import importlib.util
import os
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
MV3 = RAIZ / "scripts" / "migration_v3"
_spec = importlib.util.spec_from_file_location("rv3bis_p5_transformacion", MV3 / "rv3bis_p5_transformacion.py")
P5 = importlib.util.module_from_spec(_spec)
sys.modules["rv3bis_p5_transformacion"] = P5
_spec.loader.exec_module(P5)
_s17 = importlib.util.spec_from_file_location("t17_040", Path(__file__).resolve().parent / "test_rv3_017_p5_dominio6.py")
T17 = importlib.util.module_from_spec(_s17)
_s17.loader.exec_module(T17)
T12, T8 = T17.T12, T17.T8
SHA = "0" * 64
OWNER = "00000000-0000-0000-0000-000000000001"
DOMINIO_5 = True
DOMINIO_6 = True
REGLAS = ("17F-R3-VIVIENDA", "17F-R3-COSTE", "17F-R3-HABITACION", "17F-R3-CAUSA")
COSTE = ("coste_adquisicion_declarado_completo", "coste_adquisicion_declarado_en",
         "coste_adquisicion_conjunto_declarado", "mejoras_declaradas_completas", "mejoras_declaradas_en",
         "mejoras_conjunto_declarado")


@pytest.fixture(autouse=True)
def cfg(monkeypatch):
    # misma configuracion sintetica que test_rv3_017 (dominios 5 y 6), mas el arbol canonico de categorias (D2-E,
    # documento de Migration V3, no fila V3) para que existan categorias_financieras
    for k, v in (("CONFIG_CUENTAS", {("public.cuentas_bancarias", "C1"): ("CORRIENTE", "ACTIVO", True, True, True, "EUR")}),
                 ("CUENTAS_DERIVADAS", {}), ("CONDICIONES_DECIDIDAS", {}), ("PARTICIPACION_FIN_SELF", {}),
                 ("FECHA_INICIO_CONTRATO_VALIDADA", {}), ("PARTICIPANTE_DUPLICADO_CAPTURA", {}),
                 ("SERVICIOS_REPERCUTIDOS", {}), ("ISA_TIPO_HECHO_DECIDIDO", None),
                 ("DOMINIO_5_ACTIVO", True), ("DOMINIO_6_ACTIVO", True), ("CATEGORIAS_ACTIVAS", True),
                 ("RENTAS_SINTETICAS_ACTIVA", False)):  # 1220 RENT: este modulo no prueba las rentas sinteticas
        monkeypatch.setattr(P5, k, v)
    monkeypatch.setattr(P5, "CATEGORIA_POR_TIPO_V3", {**P5.CATEGORIA_POR_TIPO_V3, **T17.NAT})

    def clas(ds, co, cl, f):
        t = f.get("tipo_id")
        if t in T17.NAT and t != "TX":
            return ("FUERA", T17.NAT[t].split(":", 1)[1].strip())
        return ("NULL", None)
    monkeypatch.setattr(P5, "clasificar", clas)


def _t():
    return P5.transformar(T8._b0(T12._filas(extra=(T17._g("G1"), T17._c("C9")))), SHA, modo_lab=True)


def _ledger(ds, regla):
    return [e for e in ds.ledger if e.get("regla") == regla]


def _ds_unitario(**filas):
    ds = P5.Dataset(owner=OWNER)
    for tabla, fila in filas.items():
        ds.filas[tabla][fila[P5.PK.get(tabla, "id")]] = fila
    return ds


def _filas_minimas():
    return dict(categorias_financieras={"id": "c1", "nombre": "x"},
                propiedades={"entidad_id": "p1", "fecha_adquisicion": None},
                contratos={"entidad_id": "k1", "tipo_contrato": "ALQUILER_VIVIENDA"},
                hecho_efectos={"id": "e1", "tipo_efecto": "GASTO"})


# ------------------------------------------------------------------ version y reglas declaradas
def test_version_interruptor_y_reglas_de_ledger():
    real = importlib.util.module_from_spec(_spec)
    _spec.loader.exec_module(real)
    assert real.VERSION == "0.39.0" and real.SUPERFICIES_F06_17F is True and real.SIN_INVERSIONES_17F is True
    assert set(REGLAS) <= set(real.LEDGER_REGLAS)
    assert {r[0]: (r[1], r[2], r[3], r[4]) for r in real.REGLAS_SUPERFICIES_F06_17F} == {
        "17F-R3-VIVIENDA": ("categorias_financieras", ("asociada_vivienda",), False, "0353"),
        "17F-R3-COSTE": ("propiedades", COSTE, None, "0352"),
        "17F-R3-HABITACION": ("contratos", ("habitacion",), None, "0351"),
        "17F-R3-CAUSA": ("hecho_efectos", ("causa_valor_activo",), None, "0351")}
    assert ("aplicar_superficies_f06_17f", "dominio 12") in real.DOMINIOS_0371


# ------------------------------------------------------------------ regla aislada
def test_regla_escribe_el_defecto_explicito_y_lo_declara():
    ds = _ds_unitario(**_filas_minimas())
    res = P5.aplicar_superficies_f06_17f(ds)
    assert res == {r: 1 for r in REGLAS}
    assert ds.filas["categorias_financieras"]["c1"]["asociada_vivienda"] is False
    assert all(c in ds.filas["propiedades"]["p1"] and ds.filas["propiedades"]["p1"][c] is None for c in COSTE)
    assert "habitacion" in ds.filas["contratos"]["k1"] and ds.filas["contratos"]["k1"]["habitacion"] is None
    assert "causa_valor_activo" in ds.filas["hecho_efectos"]["e1"]
    assert ds.filas["hecho_efectos"]["e1"]["causa_valor_activo"] is None
    (v,) = _ledger(ds, "17F-R3-VIVIENDA")
    assert (v["tabla"], v["valor"], v["migration"], v["filas"]) == ("categorias_financieras", "false", "0353", 1)
    (c,) = _ledger(ds, "17F-R3-COSTE")
    assert (c["columnas"], c["valor"], c["migration"]) == (list(COSTE), "NULL", "0352")


def test_regla_es_idempotente_sobre_el_propio_defecto():
    ds = _ds_unitario(**_filas_minimas())
    P5.aplicar_superficies_f06_17f(ds)
    assert P5.aplicar_superficies_f06_17f(ds) == {r: 1 for r in REGLAS}


@pytest.mark.parametrize("tabla,col,valor", [
    ("categorias_financieras", "asociada_vivienda", True),
    ("categorias_financieras", "asociada_vivienda", 0),
    ("propiedades", "coste_adquisicion_declarado_completo", True),
    ("propiedades", "mejoras_conjunto_declarado", []),
    ("contratos", "habitacion", 1),
    ("hecho_efectos", "causa_valor_activo", "ADQUISICION")])
def test_valor_previo_distinto_del_defecto_falla_cerrado(tabla, col, valor):
    filas = _filas_minimas()
    filas[tabla][col] = valor
    ds = _ds_unitario(**filas)
    with pytest.raises(P5.ErrorP5) as e:
        P5.aplicar_superficies_f06_17f(ds)
    assert e.value.codigo == "S4_SUPERFICIE_F06_CON_VALOR"
    assert filas[tabla][col] == valor  # no se pisa


def test_valor_activo_no_inventa_causa():
    filas = _filas_minimas()
    filas["hecho_efectos"]["tipo_efecto"] = "VALOR_ACTIVO"
    ds = _ds_unitario(**filas)
    with pytest.raises(P5.ErrorP5) as e:
        P5.aplicar_superficies_f06_17f(ds)
    assert e.value.codigo == "S4_VALOR_ACTIVO_SIN_CAUSA"
    assert "causa_valor_activo" not in filas["hecho_efectos"]


# ------------------------------------------------------------------ dentro de transformar()
def test_transformar_aplica_las_cuatro_reglas_a_todas_las_filas():
    ds = _t()
    n = {t: len(ds.filas[t]) for t in ("categorias_financieras", "propiedades", "contratos", "hecho_efectos")}
    assert all(n.values()), n  # el corpus cubre las cuatro tablas
    assert ds.trazabilidad["superficies_f06_17f"] == {
        "17F-R3-VIVIENDA": n["categorias_financieras"], "17F-R3-COSTE": n["propiedades"],
        "17F-R3-HABITACION": n["contratos"], "17F-R3-CAUSA": n["hecho_efectos"]}
    assert all(c["asociada_vivienda"] is False for c in ds.filas["categorias_financieras"].values())
    assert all(p[c] is None for p in ds.filas["propiedades"].values() for c in COSTE)
    assert all("habitacion" in k and k["habitacion"] is None for k in ds.filas["contratos"].values())
    assert all("causa_valor_activo" in e and e["causa_valor_activo"] is None for e in ds.filas["hecho_efectos"].values())
    for r in REGLAS:
        assert len(_ledger(ds, r)) == 1, r
    assert {m["transformacion_version"] for m in ds.filas["mapeos_importacion"].values()} == {"0.39.0"}


def test_sin_interruptor_linea_base(monkeypatch):
    monkeypatch.setattr(P5, "SUPERFICIES_F06_17F", False)
    ds = _t()
    assert "superficies_f06_17f" not in ds.trazabilidad
    assert not [e for e in ds.ledger if str(e.get("regla", "")).startswith("17F-R3-")]
    assert not [k for k in ds.filas["contratos"].values() if "habitacion" in k]
    assert not [c for c in ds.filas["categorias_financieras"].values() if "asociada_vivienda" in c]


def test_el_hash_del_dataset_cambia_solo_por_las_superficies(monkeypatch):
    con = _t()
    monkeypatch.setattr(P5, "SUPERFICIES_F06_17F", False)
    sin = _t()
    for tabla in ("categorias_financieras", "propiedades", "contratos", "hecho_efectos"):
        cols = {c for r in P5.REGLAS_SUPERFICIES_F06_17F if r[1] == tabla for c in r[2]}
        assert {k: {c: v for c, v in f.items() if c not in cols} for k, f in con.filas[tabla].items()} == sin.filas[tabla]
    assert con.hash() != sin.hash()


# ------------------------------------------------------------------ contrato fisico 0353 (laboratorio)
LAB = pytest.mark.skipif(not os.environ.get("GAPTO_RV3_IMPORT_URL"), reason="sin laboratorio RV3_IMPORT")


@LAB
def test_fisico_superficies_cargan_y_revierten():
    ds = _t()
    res = P5.validar_fisico(ds, os.environ["GAPTO_RV3_IMPORT_URL"])
    for t in ("categorias_financieras", "propiedades", "contratos", "hecho_efectos"):
        assert res[t] == len(ds.filas[t]), t


@LAB
@pytest.mark.parametrize("tabla,col,valor", [
    ("contratos", "habitacion", 1),  # ck_contratos__habitacion (tipo no HABITACION)
    ("hecho_efectos", "causa_valor_activo", "ADQUISICION"),  # ck_hecho_efectos__causa_solo_valor_activo
    ("propiedades", "coste_adquisicion_declarado_completo", False)])  # ck_propiedades__coste_adquisicion_declaracion
def test_fisico_rechaza_lo_que_la_regla_impide(tabla, col, valor):
    import psycopg
    ds = _t()
    fila = next(iter(ds.filas[tabla].values()))
    fila[col] = valor
    with pytest.raises(psycopg.errors.CheckViolation):
        P5.validar_fisico(ds, os.environ["GAPTO_RV3_IMPORT_URL"])
