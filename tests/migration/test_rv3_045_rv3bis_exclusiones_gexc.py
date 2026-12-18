# ============================================================
# GAPTO MOBILE 2027
# Fichero: test_rv3_045_rv3bis_exclusiones_gexc.py
# Ruta: tests/migration/test_rv3_045_rv3bis_exclusiones_gexc.py
# Descripcion: RV3-BIS 1217k · R5 [F06-93] (decision 17k (2)). Corpus SINTETICO sin PII ni datos V3. Discrimina la
#              garantia nueva del modulo rv3bis_exclusiones.py:
#              G-EXC-1 hoja de otra exploracion / sin cubrir todos los bloqueos / con uno de mas / con una fila
#                      alterada;
#              G-EXC-2 solo EXCLUIR_CON_MOTIVO y POSTERIOR_AL_CORTE, ambos con motivo no vacio;
#              G-EXC-3 POSTERIOR_AL_CORTE solo para S9_HECHO_REALIZADO_POSTERIOR_AL_CORTE y EXCLUIR nunca para el;
#              G-EXC-4 ledger «17K-EXCLUSION» con codigo y recuento (sin claves);
#              G-EXC-6 el compartible solo lleva agregados.
#              (G-EXC-4 por filas apartadas y G-EXC-5 en test_rv3_046.)
# Version: 0.1.0  -- 1217k R5-p3 (CANDIDATO N1, sirve a F06-93; no se integra).
# Version: 0.2.0  -- 1217k R5-p4: ledger con varias filas y codigo no publico (mutantes E17, E20).
# ============================================================
from __future__ import annotations

import csv
import hashlib
import importlib.util
import json
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
MV3 = RAIZ / "scripts" / "migration_v3"


def _m(n):
    s = importlib.util.spec_from_file_location(n, MV3 / f"{n}.py")
    m = importlib.util.module_from_spec(s)
    sys.modules[n] = m
    s.loader.exec_module(m)
    return m


HB = _m("rv3bis_hoja_bloqueos")
EXC = _m("rv3bis_exclusiones")
SER = _m("rv3bis_serializador")

POST = "S9_HECHO_REALIZADO_POSTERIOR_AL_CORTE"
SECRETOS = ("SECRETO-A1", "SECRETO-B2", "SECRETO-COL", "public.zz_secreto", "motivo-secreto")
BLOQUEOS = [
    {"codigo": "S20_CLASIFICACION_REGISTRO", "dominio": "dominio_6_hechos", "contenedor": "public.zz_secreto",
     "clave": "SECRETO-A1", "tipo": "RAIZ", "raiz": None, "fila": 12, "clase_delta": "NUEVA"},
    {"codigo": "S8_ORIGEN_SIN_DISPOSICION", "dominio": "dominio_12_disposicion", "contenedor": "public.zz_secreto",
     "clave": "SECRETO-B2", "tipo": "DEPENDIENTE", "raiz": ["public.zz_secreto/SECRETO-A1"], "fila": 30,
     "clase_delta": "MODIFICADA"},
    {"codigo": "S4_CAMPO_SIN_DISPOSICION", "dominio": "r02_disposicion_campos", "nivel": "COLUMNA",
     "contenedor": "public.zz_secreto", "columna": "SECRETO-COL", "valores": 3, "tipo": "RAIZ", "raiz": None},
    {"codigo": POST, "dominio": "dominio_6_hechos", "tipo": "IRRESOLUBLE", "raiz": None, "traza": ["x.py:1"]},
]


def _escenario(tmp_path, bloqueos=None, decisiones=None, motivos=None, altera=None):
    """Escribe exploracion + hoja (en la carpeta que corresponde a su SHA) y devuelve (hoja, exploracion)."""
    bl = BLOQUEOS if bloqueos is None else bloqueos
    expl = tmp_path / "r1_exploracion.json"
    expl.write_text(json.dumps({"final": "DETENIDA", "bloqueos": bl}), encoding="utf-8")
    carpeta = tmp_path / "hojas" / hashlib.sha256(expl.read_bytes()).hexdigest()[:16]
    carpeta.mkdir(parents=True)
    HB.generar_hoja({"bloqueos": bl}, carpeta)
    hoja = carpeta / HB.NOMBRE_HOJA
    with open(hoja, encoding="utf-8-sig", newline="") as fh:
        filas = list(csv.DictReader(fh, delimiter=";"))
    por_defecto = [EXC.POSTERIOR if b.get("codigo") == POST else EXC.EXCLUIR for b in bl]
    for i, f in enumerate(filas):
        f["decision_moises"] = (decisiones or por_defecto)[i]
        f["motivo_moises"] = (motivos or ["motivo-secreto"] * len(bl))[i]
        if altera:
            altera(i, f)
    with open(hoja, "w", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=HB.COLUMNAS, delimiter=";", lineterminator="\r\n")
        w.writeheader()
        w.writerows(filas)
    return hoja, expl


def _falla(tmp_path, codigo, **kw):
    hoja, expl = _escenario(tmp_path, **kw)
    with pytest.raises(EXC.ErrorExclusion) as e:
        EXC.validar_hoja(hoja, expl)
    assert e.value.codigo == codigo
    for s in SECRETOS:
        assert s not in str(e.value)


def test_hoja_valida_produce_las_exclusiones(tmp_path):
    hoja, expl = _escenario(tmp_path)
    x = EXC.validar_hoja(hoja, expl, hashlib.sha256(expl.read_bytes()).hexdigest())
    assert x.filas == {"public.zz_secreto/SECRETO-A1", "public.zz_secreto/SECRETO-B2"}
    assert x.columnas == {("public.zz_secreto", "SECRETO-COL")}
    assert x.posteriores == 1 and x.total == 4
    assert x.por_decision() == {EXC.EXCLUIR: 3, EXC.POSTERIOR: 1}
    assert x.sha_hoja == hashlib.sha256(hoja.read_bytes()).hexdigest()


# ------------------------------------------------------------------ G-EXC-1
def test_gexc1_sha_vigente_distinto(tmp_path):
    hoja, expl = _escenario(tmp_path)
    with pytest.raises(EXC.ErrorExclusion) as e:
        EXC.validar_hoja(hoja, expl, "0" * 64)
    assert e.value.codigo == "S4_GEXC1_EXPLORACION_NO_VIGENTE"


def test_gexc1_hoja_de_otra_exploracion(tmp_path):
    hoja, expl = _escenario(tmp_path)
    expl.write_text(json.dumps({"final": "DETENIDA", "bloqueos": BLOQUEOS, "otra": 1}), encoding="utf-8")
    with pytest.raises(EXC.ErrorExclusion) as e:
        EXC.validar_hoja(hoja, expl)
    assert e.value.codigo == "S4_GEXC1_HOJA_OTRA_EXPLORACION"


def test_gexc1_hoja_no_cubre_un_bloqueo(tmp_path):  # exploracion con uno MAS que la hoja
    hoja, expl = _escenario(tmp_path)
    mas = BLOQUEOS + [{"codigo": "S8_HUERFANO", "dominio": "d", "contenedor": "public.zz_secreto", "clave": "SECRETO-X",
                       "tipo": "RAIZ", "raiz": None}]
    expl2 = tmp_path / "expl2.json"
    expl2.write_text(json.dumps({"bloqueos": mas}), encoding="utf-8")
    nueva = tmp_path / "hojas" / hashlib.sha256(expl2.read_bytes()).hexdigest()[:16]
    nueva.mkdir()
    (nueva / HB.NOMBRE_HOJA).write_bytes(hoja.read_bytes())  # hoja de 4 filas frente a 5 bloqueos
    with pytest.raises(EXC.ErrorExclusion) as e:
        EXC.validar_hoja(nueva / HB.NOMBRE_HOJA, expl2)
    assert e.value.codigo == "S4_GEXC1_COBERTURA"


def test_gexc1_hoja_con_una_fila_de_mas(tmp_path):
    hoja, expl = _escenario(tmp_path)
    with open(hoja, "a", encoding="utf-8", newline="") as fh:
        fh.write("5;public.zz_secreto/SECRETO-Z;S8_HUERFANO;RAIZ;FILA;d;;;;EXCLUIR_CON_MOTIVO;EXCLUIR_CON_MOTIVO;m;\r\n")
    with pytest.raises(EXC.ErrorExclusion) as e:
        EXC.validar_hoja(hoja, expl)
    assert e.value.codigo == "S4_GEXC1_COBERTURA"


@pytest.mark.parametrize("columna", ["clave_tecnica", "codigo", "n", "tipo"])
def test_gexc1_fila_alterada_no_corresponde_al_bloqueo(tmp_path, columna):
    def altera(i, f):
        if i == 0:
            f[columna] = "99" if columna == "n" else "OTRO"
    _falla(tmp_path, "S4_GEXC1_COBERTURA", altera=altera)


def test_gexc1_hoja_sin_filas_con_exploracion_con_bloqueos(tmp_path):
    hoja, expl = _escenario(tmp_path)
    hoja.write_text("﻿" + ";".join(HB.COLUMNAS) + "\r\n", encoding="utf-8")
    with pytest.raises(EXC.ErrorExclusion) as e:
        EXC.validar_hoja(hoja, expl)
    assert e.value.codigo == "S4_GEXC1_COBERTURA"


def test_gexc1_hoja_ilegible_o_columnas_cambiadas(tmp_path):
    hoja, expl = _escenario(tmp_path)
    hoja.write_text("a;b\r\n1;2\r\n", encoding="utf-8")
    with pytest.raises(EXC.ErrorExclusion) as e:
        EXC.validar_hoja(hoja, expl)
    assert e.value.codigo == "S4_GEXC1_HOJA_COLUMNAS"
    with pytest.raises(EXC.ErrorExclusion) as e2:
        EXC.validar_hoja(tmp_path / "no_existe.csv", expl)
    assert e2.value.codigo in ("S4_GEXC1_HOJA_ILEGIBLE", "S4_GEXC1_HOJA_OTRA_EXPLORACION")


# ------------------------------------------------------------------ G-EXC-2
@pytest.mark.parametrize("valor", ["", "excluir_con_motivo", "EXCLUIR", "EXCLUIR_CON_MOTIVO ", "OTRA", "NO_EXCLUIR",
                                   "POSTERIOR"])
def test_gexc2_valor_no_admitido_o_vacio(tmp_path, valor):
    por_defecto = [EXC.EXCLUIR, EXC.EXCLUIR, EXC.EXCLUIR, EXC.POSTERIOR]
    por_defecto[1] = valor
    _falla(tmp_path, "S4_GEXC2_DECISION_NO_ADMITIDA", decisiones=por_defecto)


@pytest.mark.parametrize("motivo", ["", "   ", "\t"])
@pytest.mark.parametrize("fila", [0, 2, 3])
def test_gexc2_motivo_vacio(tmp_path, motivo, fila):
    motivos = ["motivo-secreto"] * 4
    motivos[fila] = motivo
    _falla(tmp_path, "S4_GEXC2_SIN_MOTIVO", motivos=motivos)


# ------------------------------------------------------------------ G-EXC-3
def test_gexc3_posterior_en_otro_codigo(tmp_path):
    _falla(tmp_path, "S4_GEXC3_POSTERIOR_FUERA_DE_S9",
           decisiones=[EXC.POSTERIOR, EXC.EXCLUIR, EXC.EXCLUIR, EXC.POSTERIOR])


def test_gexc3_posterior_en_columna(tmp_path):
    _falla(tmp_path, "S4_GEXC3_POSTERIOR_FUERA_DE_S9",
           decisiones=[EXC.EXCLUIR, EXC.EXCLUIR, EXC.POSTERIOR, EXC.POSTERIOR])


def test_gexc3_s9_no_se_excluye(tmp_path):
    _falla(tmp_path, "S4_GEXC3_S9_NO_SE_EXCLUYE",
           decisiones=[EXC.EXCLUIR, EXC.EXCLUIR, EXC.EXCLUIR, EXC.EXCLUIR])


# ------------------------------------------------------------------ sin clave de fila
def test_exclusion_de_fila_sin_clave_falla_cerrado(tmp_path):
    bl = BLOQUEOS[:1] + [{"codigo": "S8_ORIGEN_SIN_DISPOSICION", "dominio": "d", "tipo": "IRRESOLUBLE",
                          "contenedores": ["public.zz_secreto"], "n": "4"}]
    _falla(tmp_path, "S4_GEXC4_SIN_CLAVE", bloqueos=bl, decisiones=[EXC.EXCLUIR, EXC.EXCLUIR])


# ------------------------------------------------------------------ G-EXC-4 (ledger) y G-EXC-6 (agregados)
def test_gexc4_ledger_con_codigo_y_recuento_sin_claves(tmp_path):
    hoja, expl = _escenario(tmp_path)
    x = EXC.validar_hoja(hoja, expl)
    led = x.ledger()
    assert led == [
        {"regla": "17K-EXCLUSION", "codigo": "S20_CLASIFICACION_REGISTRO", "decision": "EXCLUIR_CON_MOTIVO", "filas": 1},
        {"regla": "17K-EXCLUSION", "codigo": "S4_CAMPO_SIN_DISPOSICION", "decision": "EXCLUIR_CON_MOTIVO", "filas": 1},
        {"regla": "17K-EXCLUSION", "codigo": "S8_ORIGEN_SIN_DISPOSICION", "decision": "EXCLUIR_CON_MOTIVO", "filas": 1},
        {"regla": "17K-EXCLUSION", "codigo": POST, "decision": "POSTERIOR_AL_CORTE", "filas": 1}]
    texto = json.dumps(led)
    assert not [s for s in SECRETOS if s in texto]


def test_gexc6_compartible_solo_agregados(tmp_path):
    hoja, expl = _escenario(tmp_path)
    x = EXC.validar_hoja(hoja, expl)
    r = {"final": "COMPLETA", "bloqueos": [], "gexc5": True,
         "exclusiones": {"filas": 2, "columnas": 1, "posteriores": {"hechos": 1, "origenes": 1}}}
    campos = EXC.campos_compartibles(x, r, hoja, expl)
    destino = tmp_path / "comp.json"
    texto = SER.emitir(campos, destino, RAIZ)
    d = json.loads(texto)
    assert d["exc.total"] == 4 and d["exc.decision.excluir_con_motivo"] == 3 and d["exc.decision.posterior_al_corte"] == 1
    assert d["exc.cod.s20_clasificacion_registro.excluir_con_motivo"] == 1
    assert d["exc.cod.s9_hecho_realizado_posterior_al_corte.posterior_al_corte"] == 1
    assert d["exc.hoja.sha256"] == hashlib.sha256(hoja.read_bytes()).hexdigest()
    assert d["exc.gexc5.cumplida"] is True
    for s in SECRETOS:
        assert s not in texto and s not in destino.read_text(encoding="ascii")
    assert "public." not in texto


def test_gexc6_el_compartible_rechaza_un_valor_de_fila(tmp_path):
    hoja, expl = _escenario(tmp_path)
    x = EXC.validar_hoja(hoja, expl)
    r = {"final": "COMPLETA", "bloqueos": [], "gexc5": True,
         "exclusiones": {"filas": "public.zz_secreto/SECRETO-A1", "columnas": 1,
                         "posteriores": {"hechos": 1, "origenes": 1}}}
    with pytest.raises(SER.Rechazo) as e:
        SER.emitir(EXC.campos_compartibles(x, r, hoja, expl), tmp_path / "c.json", RAIZ)
    assert "SECRETO" not in str(e.value) and not (tmp_path / "c.json").exists()


def test_la_hoja_no_se_modifica(tmp_path):
    hoja, expl = _escenario(tmp_path)
    antes = hoja.read_bytes()
    EXC.validar_hoja(hoja, expl)
    assert hoja.read_bytes() == antes


def test_gexc4_ledger_recuento_por_codigo_con_varias_filas(tmp_path):
    bl = [dict(BLOQUEOS[0], clave=f"SECRETO-A{i}") for i in range(3)] + [BLOQUEOS[3]]
    hoja, expl = _escenario(tmp_path, bloqueos=bl)
    x = EXC.validar_hoja(hoja, expl)
    assert [e["filas"] for e in x.ledger()] == [3, 1] and len(x.filas) == 3


def test_gexc6_un_codigo_no_publico_no_llega_ni_al_ledger_ni_al_compartible(tmp_path):
    bl = [dict(BLOQUEOS[0], codigo="codigo con valor SECRETO-X")] + BLOQUEOS[3:]
    hoja, expl = _escenario(tmp_path, bloqueos=bl)
    x = EXC.validar_hoja(hoja, expl)
    assert x.ledger()[0]["codigo"] == "OTRO_CODIGO_NO_DECLARADO"
    r = {"final": "COMPLETA", "bloqueos": [], "gexc5": True,
         "exclusiones": {"filas": 1, "columnas": 0, "posteriores": {"hechos": 1, "origenes": 1}}}
    texto = SER.emitir(EXC.campos_compartibles(x, r, hoja, expl), tmp_path / "c.json", RAIZ)
    assert "SECRETO" not in texto + json.dumps(x.ledger())
    assert "exc.cod.otro_codigo_no_declarado.excluir_con_motivo" in json.loads(texto)
