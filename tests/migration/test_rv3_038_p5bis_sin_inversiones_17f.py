# ============================================================
# GAPTO MOBILE 2027
# Fichero: test_rv3_038_p5bis_sin_inversiones_17f.py
# Ruta: tests/migration/test_rv3_038_p5bis_sin_inversiones_17f.py
# Descripcion: RV3-BIS / P5-RV3BIS 0.38.0 (decision 17f-1, 1217e T3-R1). Corpus SINTETICO sin PII.
#              Discrimina el filtro «sin inversiones»: el dominio 9 no crea posiciones, objetivos, valoraciones
#              ni participaciones y deja cada fila V3 de inversion IGNORADA sin destino (17F-INV), salvo la que es
#              cuenta (dominio 3); las filas operativas que referencian una inversion excluida (fusion de
#              aportacion, tipo «aportacion a inversion», valor igual a la clave) no crean regla ni hecho
#              (17F-INV-REF); R02 clasifica las columnas de public.inversion como EXCLUIDO_17F (17F-INV-R02).
#              Sin el filtro, el comportamiento anterior se conserva (linea base). Ademas comprueba que las
#              piezas recuperadas (P5-RV3BIS, Paso A, Paso B) no dependen de las guardas SB-13.
# Versión: 0.1.0  -- 1217e T3-R1 (CANDIDATO N1, sirve a F06-93; no se integra).
# Versión: 0.1.1  -- 1217e T3-R3: P5-RV3BIS sube a 0.39.0 (superficies 0351-0353, test_rv3_040); la version se
#                    comprueba como minimo 0.38.0, no como igualdad.
# ============================================================
from __future__ import annotations

import importlib.util
import io
import os
import sys
import tokenize
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
MV3 = RAIZ / "scripts" / "migration_v3"
_spec = importlib.util.spec_from_file_location("rv3bis_p5_transformacion", MV3 / "rv3bis_p5_transformacion.py")
P5 = importlib.util.module_from_spec(_spec)
sys.modules["rv3bis_p5_transformacion"] = P5
_spec.loader.exec_module(P5)
_s16 = importlib.util.spec_from_file_location("t16_038", Path(__file__).resolve().parent / "test_rv3_016_p5_dominio5.py")
T16 = importlib.util.module_from_spec(_s16)
_s16.loader.exec_module(T16)
T12, T8 = T16.T12, T16.T8
F = P5.fu
SHA = "0" * 64
IV, G, CB = "public.inversion", "public.gastos", "public.cuentas_bancarias"
N = "141"
TIPO_APORTACION = "FON-TIPOGASTO-F271A9D9"  # tipo V3 cuya naturaleza es «FUERA: aportacion a inversion»


def _inv(k, **kw):
    d = {"id": k, "nombre": f"INV {k}", "estado": "ACTIVA", "moneda": "EUR", "fecha_inicio": "2019-03-11",
         "proveedor_id": "PA", "dealer_id": "PA", "aporte_estimado": "100.00", "retorno_esperado_total": "120.00",
         "roi_esperado_pct": "20.00", "irr_esperada_pct": N, "moic_esperado": N, "plazo_esperado_meses": N,
         "fecha_objetivo_salida": N, "fecha_cierre_real": N, "plazo_final_meses": N, "retorno_final_total": N,
         "descripcion": N}
    d.update(kw)
    return (IV, k, d)


INVERSIONES = (_inv("IA"), _inv("IC", estado="CERRADA", plazo_final_meses=8, retorno_final_total="130.00"),
               _inv("ICTA"))


def _cfg9(monkeypatch):
    monkeypatch.setattr(P5, "CONFIG_CUENTAS", {(CB, "C1"): ("CORRIENTE", "ACTIVO", True, True, True, "EUR"),
                                               (IV, "ICTA"): ("AHORRO", "ACTIVO", True, True, False, "EUR")})
    monkeypatch.setattr(P5, "CUENTAS_DERIVADAS", {(IV, "ICTA"): ("CUENTA AHORRO", "proveedor_id")})
    monkeypatch.setattr(P5, "CONDICIONES_DECIDIDAS", {})
    monkeypatch.setattr(P5, "PARTICIPACION_FIN_SELF", {})
    monkeypatch.setattr(P5, "TIPO_PRODUCTO_PROPUESTO", {"IA": "FONDO", "IC": "OTRO"})
    monkeypatch.setattr(P5, "TIPO_PRODUCTO_ESTADO", "CONFIRMADA")


def _t9(monkeypatch):
    _cfg9(monkeypatch)
    return P5.transformar(T8._b0(T8._filas() + list(INVERSIONES)), SHA, modo_lab=True)


def _mapeos(ds, co, cl):
    return [m for m in ds.filas["mapeos_importacion"].values() if m["registro_origen_id"] == F.uuid_origen(co, cl)]


def _ledger(ds, regla):
    return sorted(e["origen"] for e in ds.ledger if e.get("regla") == regla)


# ------------------------------------------------------------------ version y reglas declaradas
def test_version_filtro_por_defecto_y_reglas_de_ledger():
    real = importlib.util.module_from_spec(_spec)
    _spec.loader.exec_module(real)
    assert tuple(int(x) for x in real.VERSION.split(".")) >= (0, 38, 0) and real.SIN_INVERSIONES_17F is True
    assert {"17F-INV", "17F-INV-REF", "17F-INV-R02"} <= set(real.LEDGER_REGLAS)


# ------------------------------------------------------------------ dominio 9
def test_dominio_9_no_materializa_inversiones(monkeypatch):
    ds = _t9(monkeypatch)
    for t in ("inversiones", "inversion_objetivos_versiones", "inversion_valoraciones"):
        assert ds.filas[t] == {}, t
    assert not [e for e in ds.filas["entidades"].values() if e["tipo_entidad"] == "INVERSION"]
    eids = {F.uuid_v3(IV, k, "entidades", "inversion") for k in ("IA", "IC")}
    assert not [p for p in ds.filas["entidad_participaciones"].values() if p["entidad_id"] in eids]
    assert _ledger(ds, "17F-INV") == [f"{IV}/IA", f"{IV}/IC"]
    assert not [e for e in ds.ledger if str(e.get("regla", "")).startswith("D9-") and e.get("regla") != "D9-A"]


def test_inversion_excluida_queda_ignorada_sin_destino_y_trazada(monkeypatch):
    ds = _t9(monkeypatch)
    for k in ("IA", "IC"):
        (m,) = _mapeos(ds, IV, k)
        assert (m["tipo_mapping"], m["tabla_destino"], m["registro_destino_id"]) == ("IGNORADO", None, None)
        assert m["transformacion_codigo"] == "RV3_P5.sin_destino.excluido_17f"
        assert F.uuid_origen(IV, k) in ds.filas["registros_origen_importacion"]


def test_la_cuenta_de_ahorro_sigue_en_el_dominio_3(monkeypatch):
    ds = _t9(monkeypatch)
    assert F.uuid_v3(IV, "ICTA", "cuentas", "cuenta") in ds.filas["cuentas"]
    assert f"{IV}/ICTA" not in _ledger(ds, "17F-INV")
    assert not [m for m in _mapeos(ds, IV, "ICTA") if m["tipo_mapping"] == "IGNORADO"]


def test_sin_filtro_se_conserva_el_dominio_9(monkeypatch):
    monkeypatch.setattr(P5, "SIN_INVERSIONES_17F", False)
    ds = _t9(monkeypatch)
    assert len(ds.filas["inversiones"]) == 2 and len(ds.filas["inversion_valoraciones"]) == 1
    assert _ledger(ds, "17F-INV") == []


# ------------------------------------------------------------------ dominios 5 y 6 (lo que referencia una inversion)
FUS = {"regla_id": "e6f9b86e-a62e-523b-8490-99a4804df761", "inversion": "INVX", "filas": ["GM1", "GM2"],
       "co": G, "tipo": "APORTACION_INVERSION"}
GM = (T16._g("GM1", importe=178.95, importe_cuota=178.95, rango_pago="12-15", activo=False,
             inactivatedon="2026-02-11T11:25:19"),
      T16._g("GM2", importe=184.13, importe_cuota=184.13, rango_pago="8-11", fecha="2026-02-11",
             createon="2026-02-11T11:24:58"))


def _d5(monkeypatch, filas):
    for k, v in (("CONFIG_CUENTAS", {(CB, "C1"): ("CORRIENTE", "ACTIVO", True, True, True, "EUR"),
                                     (CB, "C2"): ("AHORRO", "ACTIVO", True, True, False, "EUR")}),
                 ("CUENTAS_DERIVADAS", {}), ("CONDICIONES_DECIDIDAS", {}), ("PARTICIPACION_FIN_SELF", {}),
                 ("FECHA_INICIO_CONTRATO_VALIDADA", {}), ("PARTICIPANTE_DUPLICADO_CAPTURA", {}),
                 ("SERVICIOS_REPERCUTIDOS", {}), ("CUENTA_AHORRO", (CB, "C2")), ("ISA_TIPO_HECHO_DECIDIDO", None),
                 ("TIPO_PRODUCTO_PROPUESTO", {"INVX": "FONDO"}), ("TIPO_PRODUCTO_ESTADO", "CONFIRMADA"),
                 ("DOMINIO_5_ACTIVO", False)):
        monkeypatch.setattr(P5, k, v)
    monkeypatch.setattr(P5, "CATEGORIA_POR_TIPO_V3", {**P5.CATEGORIA_POR_TIPO_V3, "TX": "SIN_CATEGORIA_TEST"})
    real = P5.clasificar
    monkeypatch.setattr(P5, "clasificar",
                        lambda ds, co, cl, f: ("NULL", None) if f.get("tipo_id") == "TX" else real(ds, co, cl, f))
    b0 = T8._b0(T12._filas(extra=(T16.C2,) + tuple(filas)))
    ds = P5.transformar(b0, SHA, modo_lab=True)
    fuente = F.fuente_b0(b0)
    ds.reglas = P5.dominio_5_reglas(ds, fuente, F.contexto_de(fuente))
    return ds, fuente


def _reglas_de(ds, co, cl):
    return [m for m in _mapeos(ds, co, cl) if m["tabla_destino"] == "reglas_financieras"]


def test_fusion_de_aportacion_se_dispone_sin_regla(monkeypatch):
    monkeypatch.setattr(P5, "FUSION_MEDIOLANUM", FUS)
    ds, _ = _d5(monkeypatch, (_inv("INVX"),) + GM)
    assert FUS["regla_id"] not in ds.filas["reglas_financieras"]
    assert sorted(ds.reglas["disposicion"]["EXCLUIDA_17F"]) == [f"{G}/GM1", f"{G}/GM2"]
    for k in ("GM1", "GM2"):
        assert not _reglas_de(ds, G, k)
        (m,) = [m for m in _mapeos(ds, G, k) if m["tipo_mapping"] == "IGNORADO"]
        assert m["tabla_destino"] is None and "FUSION_APORTACION_INVERSION" in m["notas"]
    assert _ledger(ds, "17F-INV-REF") == [f"{G}/GM1", f"{G}/GM2"]


def test_fusion_de_aportacion_sin_filtro_exige_la_inversion(monkeypatch):
    monkeypatch.setattr(P5, "FUSION_MEDIOLANUM", FUS)
    monkeypatch.setattr(P5, "SIN_INVERSIONES_17F", False)
    with pytest.raises(P5.ErrorP5) as e:  # linea base: sin la entidad de inversion la fusion es huerfana
        _d5(monkeypatch, GM)
    assert e.value.codigo == "S8_HUERFANO"


def test_aportacion_por_tipo_recurrente_y_pago_unico(monkeypatch):
    filas = (T16._g("GA1", tipo_id=TIPO_APORTACION),
             T16._g("GU1", tipo_id=TIPO_APORTACION, periodicidad="PAGO UNICO"))
    ds, fuente = _d5(monkeypatch, filas)
    assert ds.excluidas_17f == {(G, "GA1"): "APORTACION_INVERSION", (G, "GU1"): "APORTACION_INVERSION"}
    assert ds.reglas["disposicion"]["EXCLUIDA_17F"] == [f"{G}/GA1"] and not _reglas_de(ds, G, "GA1")
    d6 = P5._filas_dominio_6(ds, fuente)
    assert (G, "GU1") not in d6 and (G, "GA1") not in d6


def test_aportacion_por_tipo_sin_filtro_linea_base(monkeypatch):
    monkeypatch.setattr(P5, "SIN_INVERSIONES_17F", False)
    filas = (T16._g("GA1", tipo_id=TIPO_APORTACION),
             T16._g("GU1", tipo_id=TIPO_APORTACION, periodicidad="PAGO UNICO"))
    ds, fuente = _d5(monkeypatch, filas)
    assert ds.excluidas_17f == {} and ds.reglas["disposicion"]["EXCLUIDA_17F"] == []
    assert _reglas_de(ds, G, "GA1") and (G, "GU1") in P5._filas_dominio_6(ds, fuente)


def test_referencia_textual_a_inversion_excluida(monkeypatch):
    filas = (_inv("INVX"), T16._g("GR1", inversion_id="INVX", periodicidad="PAGO UNICO"),
             T16._g("GR2", periodicidad="PAGO UNICO"))
    ds, fuente = _d5(monkeypatch, filas)
    assert ds.excluidas_17f == {(G, "GR1"): "REFERENCIA_A_INVERSION_EXCLUIDA"}
    d6 = P5._filas_dominio_6(ds, fuente)
    assert (G, "GR1") not in d6 and (G, "GR2") in d6


@pytest.mark.skipif(not os.environ.get("GAPTO_RV3_IMPORT_URL"), reason="sin laboratorio RV3_IMPORT")
def test_fisico_sin_inversiones_carga_y_revierte(monkeypatch):
    # contrato fisico del head del laboratorio (0353 en 1217e): sin inversiones ni violaciones; ROLLBACK siempre
    ds = _t9(monkeypatch)
    res = P5.validar_fisico(ds, os.environ["GAPTO_RV3_IMPORT_URL"])
    assert res["inversiones"] == 0 and res["inversion_valoraciones"] == 0
    assert res["mapeos_importacion"] == len(ds.filas["mapeos_importacion"]) and res["cuentas"] == len(ds.filas["cuentas"])


@pytest.mark.skipif(not os.environ.get("GAPTO_RV3_IMPORT_URL"), reason="sin laboratorio RV3_IMPORT")
def test_fisico_referencias_excluidas_carga_y_revierte(monkeypatch):
    monkeypatch.setattr(P5, "FUSION_MEDIOLANUM", FUS)
    ds, _ = _d5(monkeypatch, (_inv("INVX"),) + GM)
    res = P5.validar_fisico(ds, os.environ["GAPTO_RV3_IMPORT_URL"])
    assert res["reglas_financieras"] == len(ds.filas["reglas_financieras"])
    assert res["mapeos_importacion"] == len(ds.filas["mapeos_importacion"])


# ------------------------------------------------------------------ R02
def _r02(monkeypatch):
    _cfg9(monkeypatch)
    b0 = T8._b0(T8._filas() + list(INVERSIONES))
    fuente = F.fuente_b0(b0)
    ds = P5.Dataset(owner="00000000-0000-0000-0000-000000000001")
    leidos = {(c, col) for c in fuente if c != IV for r in fuente[c].values() for col in dict.keys(r)}
    return P5.r02_disposicion_campos(ds, fuente, leidos)


def test_r02_columnas_de_inversion_excluidas(monkeypatch):
    r = _r02(monkeypatch)
    assert r["R02_por_clase"].get("EXCLUIDO_17F", 0) >= 5


def test_r02_sin_filtro_exige_disposicion(monkeypatch):
    monkeypatch.setattr(P5, "SIN_INVERSIONES_17F", False)
    with pytest.raises(P5.ErrorP5) as e:
        _r02(monkeypatch)
    assert e.value.codigo == "S4_CAMPO_SIN_DISPOSICION" and e.value.args[0].split(": ", 1)[1].startswith(IV)


# ------------------------------------------------------------------ piezas recuperadas sin guardas SB-13
PROHIBIDOS = ("rv3bis_guarda_entorno", "rv3bis_guarda_destino", "rv3bis_privado", "rv3bis_sb13", "gapto-v3copia",
              "wt_rv3bis\\", "GuardaDestino", "exigir(")


def _codigo_sin_comentarios(p: Path) -> str:
    toks = tokenize.generate_tokens(io.StringIO(p.read_text(encoding="utf-8")).readline)
    return " ".join(t.string for t in toks if t.type != tokenize.COMMENT)


@pytest.mark.parametrize("nombre", ["rv3bis_p5_transformacion.py", "rv3bis_paso_a.py", "rv3bis_paso_b.py"])
def test_piezas_recuperadas_sin_guardas_sb13(nombre):
    codigo = _codigo_sin_comentarios(MV3 / nombre)
    assert [x for x in PROHIBIDOS if x in codigo] == []
    assert "GD ." not in codigo and "GD =" not in codigo


@pytest.mark.parametrize("nombre", ["rv3bis_paso_a.py", "rv3bis_paso_b.py"])
def test_pasos_toman_la_carpeta_de_datos_del_entorno(nombre):
    codigo = _codigo_sin_comentarios(MV3 / nombre)
    assert 'os . environ . get ( "GAPTO_RV3_DATA_DIR" )' in codigo and "def datos_validos" in codigo
    assert 'os . environ . get ( "GAPTO_RV3BIS_EVIDENCIA_DIR" )' in codigo
    assert "if not datos_validos ( ) :" in codigo
