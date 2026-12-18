# ============================================================
# GAPTO MOBILE 2027
# Fichero: test_rv3_046_rv3bis_exclusiones_aplicadas.py
# Ruta: tests/migration/test_rv3_046_rv3bis_exclusiones_aplicadas.py
# Descripcion: RV3-BIS 1217k · R5 [F06-93]. Corpus SINTETICO sin PII ni datos V3. Con el explorar_apartando() REAL de
#              P5-RV3BIS y un transformar() sintetico que falla cerrado por fila:
#              G-EXC-4 las exclusiones se aplican por filas apartadas (la fuente original no se muta), una fila
#                      excluida que no esta en la fuente falla cerrado, las columnas excluidas quedan pendientes en
#                      memoria y se restauran, y cada grupo deja su linea de ledger «17K-EXCLUSION»;
#              G-EXC-5 si tras aplicar queda un bloqueo la exploracion no es limpia y `cargar` rehusa (salida 14);
#              POSTERIOR_AL_CORTE se resuelve a las filas de origen del hecho y la guarda queda activa en la pasada
#              final (la fila no se carga);
#              cableado: --decisiones-hoja solo con explorar-0371 / cargar, y r1_exploracion.json no se reescribe.
# Version: 0.1.0  -- 1217k R5-p3 (CANDIDATO N1, sirve a F06-93; no se integra).
# Version: 0.2.0  -- 1217k R5-p4: corte estricto, cierre de Paso B, revalidacion de la hoja en cargar (mutantes E12, E23, E33, E36, E37).
# ============================================================
from __future__ import annotations

import hashlib
import importlib.util
import json
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

RAIZ = Path(__file__).resolve().parents[2]
MV3 = RAIZ / "scripts" / "migration_v3"


def _m(n):
    s = importlib.util.spec_from_file_location(n, MV3 / f"{n}.py")
    m = importlib.util.module_from_spec(s)
    sys.modules[n] = m
    s.loader.exec_module(m)
    return m


P5 = _m("rv3bis_p5_transformacion")
HB = _m("rv3bis_hoja_bloqueos")
EXC = _m("rv3bis_exclusiones")
_t45 = importlib.util.spec_from_file_location("t45_046", Path(__file__).resolve().parent /
                                              "test_rv3_045_rv3bis_exclusiones_gexc.py")
T45 = importlib.util.module_from_spec(_t45)
_t45.loader.exec_module(T45)
POST = EXC.CODIGO_POSTERIOR
SHA = "0" * 64
OWNER = "00000000-0000-0000-0000-000000000001"
TABLA = "public.gastos"


def _fuente(*claves):
    return {TABLA: {k: SimpleNamespace(datos={}) for k in claves}}


def _t(monkeypatch, malas=(), posterior=None, columna_mala=False):
    """transformar() sintetico: falla cerrado por cada fila «mala» no ausente; una fila «posterior» produce un hecho
    con fecha > D y la guarda de P5 lo rechaza; una columna sin disposicion falla si no esta pendiente."""
    llamadas = []

    def falso(b0, sha, modo_lab=False, decisiones=None, ausentes_s1=frozenset()):
        llamadas.append(frozenset(ausentes_s1))
        for k in b0.get(TABLA, {}):
            if k in malas:  # como la P5 real: la fila presente en la fuente falla; solo apartarla (pop) lo evita
                raise P5.ErrorP5("S20_CLASIFICACION_REGISTRO", f"{TABLA}/{k}")
        if columna_mala and (TABLA, "col_x") not in P5.CAMPOS_PENDIENTES:
            raise P5.ErrorP5("S4_CAMPO_SIN_DISPOSICION", f"{TABLA}.col_x (3 valores)")
        ds = P5.Dataset(owner=OWNER)
        if posterior is not None and f"{TABLA}/{posterior}" not in ausentes_s1 and posterior in b0.get(TABLA, {}):
            ds.filas["hechos_financieros"]["h1"] = {"id": "h1", "fecha_hecho": "2099-01-01", "tipo_hecho_id": "t"}
            ds.filas["registros_origen_importacion"]["ro1"] = {"contenedor_origen": TABLA, "clave_origen": posterior}
            ds.filas["mapeos_importacion"]["m1"] = {"tabla_destino": "hechos_financieros", "registro_destino_id": "h1",
                                                    "registro_origen_id": "ro1"}
            if P5.GUARDA_HECHO_POSTERIOR_0371:
                raise P5.ErrorP5(POST, "hechos_financieros/h1")
        return ds
    monkeypatch.setattr(P5, "transformar", falso)
    return llamadas


def _excl(filas=(), columnas=(), posteriores=0, grupos=None):
    return EXC.Exclusiones(frozenset(filas), frozenset(columnas), posteriores,
                           grupos or {("S20_CLASIFICACION_REGISTRO", "EXCLUIR_CON_MOTIVO"): len(filas)}, len(filas),
                           "a" * 64, "b" * 64)


# ------------------------------------------------------------------ G-EXC-4
def test_las_filas_excluidas_se_apartan_y_el_resultado_es_completo(monkeypatch):
    llamadas = _t(monkeypatch, malas={"m1", "m2"})
    comb = _fuente("m1", "m2", "ok")
    r = EXC.explorar_con_exclusiones(P5, comb, SHA, None, frozenset(),
                                     _excl([f"{TABLA}/m1", f"{TABLA}/m2"]))
    assert r["final"] == "COMPLETA" and r["bloqueos"] == [] and r["gexc5"] is True
    assert all({f"{TABLA}/m1", f"{TABLA}/m2"} <= a for a in llamadas)  # ausentes_s1 por el mecanismo existente
    assert set(comb[TABLA]) == {"m1", "m2", "ok"}  # la fuente original no se muta
    assert r["exclusiones"]["filas"] == 2
    EXC.exigir_gexc5(r)


def test_el_ledger_lleva_la_regla_con_codigo_y_recuento_sin_claves(monkeypatch):
    _t(monkeypatch, malas={"m1"})
    r = EXC.explorar_con_exclusiones(P5, _fuente("m1", "ok"), SHA, None, frozenset(), _excl([f"{TABLA}/m1"]))
    lineas = [e for e in r["dataset"].ledger if e.get("regla") == "17K-EXCLUSION"]
    assert lineas == [{"regla": "17K-EXCLUSION", "codigo": "S20_CLASIFICACION_REGISTRO",
                       "decision": "EXCLUIR_CON_MOTIVO", "filas": 1}]
    assert "m1" not in json.dumps(r["dataset"].ledger)


def test_una_fila_excluida_que_no_esta_en_la_fuente_falla_cerrado(monkeypatch):
    _t(monkeypatch)
    with pytest.raises(P5.ErrorP5) as e:
        EXC.explorar_con_exclusiones(P5, _fuente("ok"), SHA, None, frozenset(), _excl([f"{TABLA}/fantasma"]))
    assert e.value.codigo == "S4_EXCLUSION_FILA_AUSENTE" and "fantasma" not in str(e.value)


def test_sin_exclusiones_el_comportamiento_no_cambia(monkeypatch):
    _t(monkeypatch, malas={"m1"})
    r = P5.explorar_apartando(_fuente("m1", "ok"), SHA)
    assert r["final"] == "COMPLETA" and [b["clave"] for b in r["bloqueos"]] == ["m1"]
    assert not [e for e in r["dataset"].ledger if e.get("regla") == "17K-EXCLUSION"]


def test_la_columna_excluida_queda_pendiente_en_memoria_y_se_restaura(monkeypatch):
    _t(monkeypatch, columna_mala=True)
    antes = dict(P5.CAMPOS_PENDIENTES)
    sin = P5.explorar_apartando(_fuente("ok"), SHA)  # sin decision la columna es un bloqueo
    assert [b["nivel"] for b in sin["bloqueos"]] == ["COLUMNA"]
    con = EXC.explorar_con_exclusiones(P5, _fuente("ok"), SHA, None, frozenset(),
                                       _excl(columnas=[(TABLA, "col_x")], grupos={("S4_CAMPO_SIN_DISPOSICION",
                                                                                   "EXCLUIR_CON_MOTIVO"): 1}))
    assert con["final"] == "COMPLETA" and con["bloqueos"] == [] and con["exclusiones"]["columnas"] == 1
    assert P5.CAMPOS_PENDIENTES == antes


# ------------------------------------------------------------------ G-EXC-5
def test_gexc5_un_bloqueo_nuevo_deja_la_exploracion_sucia(monkeypatch):
    _t(monkeypatch, malas={"m1", "extra"})
    r = EXC.explorar_con_exclusiones(P5, _fuente("m1", "extra", "ok"), SHA, None, frozenset(),
                                     _excl([f"{TABLA}/m1"]))
    assert r["gexc5"] is False and [b["clave"] for b in r["bloqueos"]] == ["extra"]
    with pytest.raises(EXC.ErrorExclusion) as e:
        EXC.exigir_gexc5(r)
    assert e.value.codigo == "S4_GEXC5_QUEDAN_BLOQUEOS" and "extra" not in str(e.value)


def test_gexc5_una_exploracion_detenida_no_es_limpia():
    r = {"final": "DETENIDA", "bloqueos": [], "gexc5": False}
    with pytest.raises(EXC.ErrorExclusion):
        EXC.exigir_gexc5(r)


# ------------------------------------------------------------------ POSTERIOR_AL_CORTE
def test_posterior_se_resuelve_al_origen_y_no_se_carga(monkeypatch):
    _t(monkeypatch, posterior="p1")
    guarda = P5.GUARDA_HECHO_POSTERIOR_0371
    sin = P5.explorar_apartando(_fuente("p1", "ok"), SHA)
    assert sin["final"] == "DETENIDA" and sin["bloqueos"][0]["codigo"] == POST  # sin decision, no se carga
    grupos = {(POST, "POSTERIOR_AL_CORTE"): 1}
    r = EXC.explorar_con_exclusiones(P5, _fuente("p1", "ok"), SHA, None, frozenset(),
                                     _excl(posteriores=1, grupos=grupos))
    assert r["final"] == "COMPLETA" and r["gexc5"] is True
    assert r["exclusiones"] == {"filas": 1, "columnas": 0, "posteriores": {"hechos": 1, "origenes": 1}}
    assert not r["dataset"].filas["hechos_financieros"]  # el hecho posterior no esta en el dataset
    ley = [e for e in r["dataset"].ledger if e.get("regla") == "17K-EXCLUSION"]
    assert ley == [{"regla": "17K-EXCLUSION", "codigo": POST, "decision": "POSTERIOR_AL_CORTE", "filas": 1,
                    "hechos": 1, "origenes": 1}]
    assert P5.GUARDA_HECHO_POSTERIOR_0371 is guarda is True  # la guarda queda activa


def test_la_guarda_se_restaura_aunque_falle_la_pasada_de_resolucion(monkeypatch):
    _t(monkeypatch)
    monkeypatch.setattr(P5, "explorar_apartando", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("x")))
    with pytest.raises(RuntimeError):
        EXC.explorar_con_exclusiones(P5, _fuente("ok"), SHA, None, frozenset(),
                                     _excl(posteriores=1, grupos={(POST, "POSTERIOR_AL_CORTE"): 1}))
    assert P5.GUARDA_HECHO_POSTERIOR_0371 is True


def test_posterior_sin_hechos_posteriores_falla_cerrado(monkeypatch):
    _t(monkeypatch)  # no hay ningun hecho posterior: la decision POSTERIOR no corresponde a nada
    with pytest.raises(EXC.ErrorExclusion) as e:
        EXC.explorar_con_exclusiones(P5, _fuente("ok"), SHA, None, frozenset(),
                                     _excl(posteriores=1, grupos={(POST, "POSTERIOR_AL_CORTE"): 1}))
    assert e.value.codigo == "S4_GEXC3_POSTERIOR_SIN_HECHOS"


def test_hecho_posterior_sin_origen_falla_cerrado():
    ds = P5.Dataset(owner=OWNER)
    ds.filas["hechos_financieros"]["h1"] = {"id": "h1", "fecha_hecho": "2099-01-01"}
    with pytest.raises(EXC.ErrorExclusion) as e:
        EXC.origenes_posteriores(ds, "2026-12-08")
    assert e.value.codigo == "S4_GEXC3_HECHO_SIN_ORIGEN"


# ------------------------------------------------------------------ cargar rehusa (G-EXC-5)
def _resultado(tmp_path, hoja, expl, **cambios):
    x = EXC.validar_hoja(hoja, expl)
    d = {"version": "0.1.0", "hoja_sha256": x.sha_hoja, "exploracion_sha256": x.sha_exploracion, "final": "COMPLETA",
         "bloqueos": 0, "gexc5": True, "exclusiones": {}, "total_hoja": x.total, **cambios}
    p = tmp_path / EXC.NOMBRE_RESULTADO
    p.write_text(json.dumps(d), encoding="utf-8")
    return p


def test_cargar_acepta_solo_un_resultado_limpio_de_esta_hoja(tmp_path):
    hoja, expl = T45._escenario(tmp_path)
    res = _resultado(tmp_path, hoja, expl)
    assert EXC.exigir_resultado_limpio(res, hoja, expl).total == 4


@pytest.mark.parametrize("cambio", [{"bloqueos": 1}, {"final": "DETENIDA"}, {"gexc5": False},
                                    {"hoja_sha256": "0" * 64}, {"exploracion_sha256": "0" * 64}])
def test_cargar_rehusa_si_queda_algun_bloqueo_o_es_de_otra_hoja(tmp_path, cambio):
    hoja, expl = T45._escenario(tmp_path)
    res = _resultado(tmp_path, hoja, expl, **cambio)
    with pytest.raises(EXC.ErrorExclusion) as e:
        EXC.exigir_resultado_limpio(res, hoja, expl)
    assert e.value.codigo in ("S4_GEXC5_QUEDAN_BLOQUEOS", "S4_GEXC5_RESULTADO_OTRA_HOJA")


def test_cargar_rehusa_sin_resultado_y_con_hoja_invalida(tmp_path):
    hoja, expl = T45._escenario(tmp_path)
    with pytest.raises(EXC.ErrorExclusion) as e:
        EXC.exigir_resultado_limpio(tmp_path / "no.json", hoja, expl)
    assert e.value.codigo == "S4_GEXC5_SIN_RESULTADO"
    res = _resultado(tmp_path, hoja, expl)
    texto = hoja.read_text(encoding="utf-8-sig").replace(";EXCLUIR_CON_MOTIVO;motivo-secreto", ";BORRAR;motivo-secreto", 1)
    hoja.write_text(texto, encoding="utf-8-sig")
    with pytest.raises(EXC.ErrorExclusion):
        EXC.exigir_resultado_limpio(res, hoja, expl)
    # aunque el resultado diga ser de ESTA hoja (SHA recalculado), la hoja invalida se rehusa por G-EXC-2
    d = json.loads(res.read_text(encoding="utf-8"))
    d["hoja_sha256"] = hashlib.sha256(hoja.read_bytes()).hexdigest()
    res.write_text(json.dumps(d), encoding="utf-8")
    with pytest.raises(EXC.ErrorExclusion) as e2:
        EXC.exigir_resultado_limpio(res, hoja, expl)
    assert e2.value.codigo == "S4_GEXC2_DECISION_NO_ADMITIDA"


def test_paso_a_cargar_rehusa_con_salida_14_antes_de_abrir_nada(tmp_path, monkeypatch):
    for v in ("GAPTO_RV3_DATA_DIR", "GAPTO_RV3BIS_EVIDENCIA_DIR"):
        monkeypatch.delenv(v, raising=False)
    A = _m("rv3bis_paso_a")
    datos, evid = tmp_path / "datos", tmp_path / "evid"
    (datos / "informes" / "paso_b").mkdir(parents=True)
    evid.mkdir()
    A.configurar(str(datos), str(evid))
    hoja, expl = T45._escenario(tmp_path)
    (datos / "informes" / "paso_b" / "r1_exploracion.json").write_bytes(expl.read_bytes())
    with pytest.raises(SystemExit) as e:  # sin resultado con decisiones: rehusa antes de leer clusters/ni RUN06
        A.cargar("inexistente", "0" * 64, str(hoja))
    assert e.value.code == 14


# ------------------------------------------------------------------ cableado de Paso A / Paso B
def _paso(nombre, *args):
    return subprocess.run([sys.executable, "-X", "utf8", "-I", str(MV3 / nombre), *args], capture_output=True, text=True)


@pytest.mark.parametrize("script,accion", [("rv3bis_paso_b.py", "hoja-bloqueos"), ("rv3bis_paso_b.py", "fuente"),
                                          ("rv3bis_paso_a.py", "preflight"), ("rv3bis_paso_a.py", "g2")])
def test_decisiones_hoja_solo_con_su_accion(tmp_path, script, accion):
    datos, evid = tmp_path / "datos", tmp_path / "evid"
    datos.mkdir()
    evid.mkdir()
    r = _paso(script, accion, "--compartible", "c.json", "--datos", str(datos), "--evidencia", str(evid),
              "--decisiones-hoja", str(tmp_path / "h.csv"))
    assert r.returncode == 3 and "solo se admite" in r.stderr and not (evid / "c.json").exists()


def test_paso_b_explorar_con_hoja_invalida_falla_cerrado_y_no_reescribe_r1(tmp_path):
    datos, evid = tmp_path / "datos", tmp_path / "evid"
    inf = datos / "informes" / "paso_b"
    inf.mkdir(parents=True)
    (datos / "fuente").mkdir()
    evid.mkdir()
    (datos / "fuente" / "a.xlsx").write_bytes(b"x")
    (datos / "fuente" / "b.xlsx").write_bytes(b"x")
    hoja, expl = T45._escenario(tmp_path, decisiones=["EXCLUIR_CON_MOTIVO", "", "EXCLUIR_CON_MOTIVO", "POSTERIOR_AL_CORTE"])
    (inf / "r1_exploracion.json").write_bytes(expl.read_bytes())
    antes = (inf / "r1_exploracion.json").read_bytes()
    r = _paso("rv3bis_paso_b.py", "explorar-0371", "--compartible", "c.json", "--datos", str(datos),
              "--evidencia", str(evid), "--decisiones-hoja", str(hoja))
    assert r.returncode == 2 and (inf / "r1_exploracion.json").read_bytes() == antes
    assert not (inf / "r1_exploracion_con_decisiones.json").exists()
    d = json.loads((evid / "c.json").read_text(encoding="ascii"))
    assert d["accion.resultado"] == "FAIL" and d["accion.error"] == "S4_GEXC2_DECISION_NO_ADMITIDA"
    assert "SECRETO" not in r.stdout + r.stderr + json.dumps(d)


def test_solo_cuentan_los_hechos_posteriores_al_corte_estrictamente():
    ds = P5.Dataset(owner=OWNER)
    for hid, f in (("h0", P5.CORTE_D), ("h1", "2099-01-01"), ("h2", "2000-01-01")):
        ds.filas["hechos_financieros"][hid] = {"id": hid, "fecha_hecho": f}
        ds.filas["registros_origen_importacion"]["r" + hid] = {"contenedor_origen": TABLA, "clave_origen": "o" + hid}
        ds.filas["mapeos_importacion"]["m" + hid] = {"tabla_destino": "hechos_financieros", "registro_destino_id": hid,
                                                     "registro_origen_id": "r" + hid}
    origenes, n = EXC.origenes_posteriores(ds, P5.CORTE_D)
    assert n == 1 and origenes == {f"{TABLA}/oh1"}


# ------------------------------------------------------------------ Paso B: cierre de G-EXC-5/6 y fichero de resultado
def test_paso_b_el_resultado_con_decisiones_no_pisa_la_exploracion_vigente():
    B = _m("rv3bis_paso_b")
    assert B.nombre_json_exploracion(True) == "r1_exploracion_con_decisiones.json"
    assert B.nombre_json_exploracion(False) == "r1_exploracion.json"


def test_paso_b_cierre_exige_gexc5_y_emite_solo_agregados(tmp_path):
    B = _m("rv3bis_paso_b")
    hoja, expl = T45._escenario(tmp_path)
    x = EXC.validar_hoja(hoja, expl)
    limpio = {"final": "COMPLETA", "bloqueos": [], "gexc5": True,
              "exclusiones": {"filas": 2, "columnas": 1, "posteriores": {"hechos": 1, "origenes": 1}}}
    campos = B.campos_exclusiones(EXC, x, limpio, hoja, expl)
    assert {n for n, _, _ in campos} >= {"exc.total", "exc.decision.excluir_con_motivo", "exc.gexc5.cumplida"}
    sucio = dict(limpio, gexc5=False, bloqueos=[{"codigo": "S8_X"}])
    with pytest.raises(EXC.ErrorExclusion) as e:
        B.campos_exclusiones(EXC, x, sucio, hoja, expl)
    assert e.value.codigo == "S4_GEXC5_QUEDAN_BLOQUEOS"
