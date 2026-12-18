# ============================================================
# GAPTO MOBILE 2027
# Fichero: test_rv3_047_rv3bis_carga_efectiva.py
# Ruta: tests/migration/test_rv3_047_rv3bis_carga_efectiva.py
# Descripcion: RV3-BIS 1217l R6-F1 [F06-93] (T-R5-01, aprobada en 17l). Corpus SINTETICO sin PII ni datos V3.
#              Discrimina el cableado de la carga EFECTIVA en Paso A `cargar` (fuente S1 + exclusiones de la hoja):
#              A. rv3bis_exclusiones.dataset_efectivo / fuente_sin_apartadas / exigir_misma_fuente: el dataset sale de
#                 la fuente efectiva con las exclusiones, fuente de P8 sin las apartadas, y fallo cerrado si queda un
#                 bloqueo (G-EXC-5), si el recuento de exclusiones difiere del resultado o si la descarga es otra;
#              B. Paso A preparar_efectiva: lee exploracion, resultado y delta de informes\paso_b (no de paso_a), la
#                 descarga de fuente\, y rehusa con salida 14 ante cualquier fallo cerrado;
#              C. Paso A cargar con hoja: P6 recibe el dataset EFECTIVO (no el de B0), P8 reconcilia contra la fuente
#                 efectiva, el hash distinto del autorizado corta con salida 10 antes de P6, y sin hoja el camino es el
#                 de B0; ejecutar_p8_efectivo no regenera desde B0;
#              D. CLI: p5-efectiva exige --decisiones-hoja.
# Version: 0.1.0  -- 1217l R6-F1 (CANDIDATO N1, sirve a F06-93; no se integra).
# ============================================================
from __future__ import annotations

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


def _t(n):
    s = importlib.util.spec_from_file_location(n + "_t047", Path(__file__).resolve().parent / f"{n}.py")
    m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    return m


T46 = _t("test_rv3_046_rv3bis_exclusiones_aplicadas")
T45 = T46.T45
P5, EXC = T46.P5, T46.EXC  # las MISMAS instancias que parchea T46._t
TABLA, SHA = T46.TABLA, T46.SHA
CLASES = {"MODIFICADA": [], "SOLO_SHEET": [f"{TABLA}/nueva"], "SOLO_SNAPSHOT": []}
RES_OK = {"exclusiones": {"filas": 1, "columnas": 0, "posteriores": {"hechos": 0, "origenes": 0}}}


def _reg(**d):
    return SimpleNamespace(datos=d)


def _comb():
    return {TABLA: {"m1": _reg(a=1), "ok": _reg(a=2), "nueva": _reg(a=3)}}


# ------------------------------------------------------------------ A. dataset efectivo
def test_a_dataset_efectivo_sale_de_la_fuente_efectiva_con_las_exclusiones(monkeypatch):
    vistas = T46._t(monkeypatch, malas={"m1"})
    clases = {**CLASES, "SOLO_SNAPSHOT": [f"{TABLA}/baja"]}  # una baja de la descarga: ausente de S1
    ds, fuente, r = EXC.dataset_efectivo(P5, _comb(), clases, SHA, None, T46._excl([f"{TABLA}/m1"]), RES_OK)
    assert all(f"{TABLA}/baja" in a for a in vistas)
    assert r["gexc5"] is True and ds is r["dataset"]
    assert set(fuente[TABLA]) == {"ok", "nueva"}  # la fuente de P8 no lleva la fila apartada y SI la nueva de S1
    assert fuente[TABLA]["nueva"] == {"a": 3}
    assert all(f"{TABLA}/m1" in a for a in vistas)  # transformar se llamo siempre con la exclusion aplicada


def test_a_la_fuente_de_p8_tambien_pierde_las_filas_dependientes_apartadas(monkeypatch):
    T46._t(monkeypatch, malas={"m1", "dep"})
    # «dep» falla por si sola: queda como bloqueo y G-EXC-5 lo rechaza
    with pytest.raises(EXC.ErrorExclusion) as e:
        EXC.dataset_efectivo(P5, {TABLA: {"m1": _reg(), "dep": _reg(), "ok": _reg()}}, CLASES, SHA, None,
                             T46._excl([f"{TABLA}/m1"]), RES_OK)
    assert e.value.codigo == "S4_GEXC5_QUEDAN_BLOQUEOS"
    ap = {f"{TABLA}/m1", f"{TABLA}/dep"}
    assert EXC.fuente_sin_apartadas({TABLA: {"m1": _reg(a=1), "dep": _reg(a=2), "ok": _reg(a=3)}}, ap) == {TABLA: {"ok": {"a": 3}}}


def test_a_un_bloqueo_nuevo_impide_el_dataset_efectivo(monkeypatch):
    T46._t(monkeypatch, malas={"m1", "extra"})
    with pytest.raises(EXC.ErrorExclusion) as e:
        EXC.dataset_efectivo(P5, {TABLA: {"m1": _reg(), "extra": _reg(), "ok": _reg()}}, CLASES, SHA, None,
                             T46._excl([f"{TABLA}/m1"]), RES_OK)
    assert e.value.codigo == "S4_GEXC5_QUEDAN_BLOQUEOS" and "extra" not in str(e.value)


def test_a_el_recuento_de_exclusiones_debe_coincidir_con_el_resultado(monkeypatch):
    T46._t(monkeypatch, malas={"m1"})
    with pytest.raises(EXC.ErrorExclusion) as e:
        EXC.dataset_efectivo(P5, _comb(), CLASES, SHA, None, T46._excl([f"{TABLA}/m1"]),
                             {"exclusiones": {"filas": 2, "columnas": 0, "posteriores": {"hechos": 0, "origenes": 0}}})
    assert e.value.codigo == "S4_GEXC5_RESULTADO_DISTINTO"
    with pytest.raises(EXC.ErrorExclusion):
        EXC.dataset_efectivo(P5, _comb(), CLASES, SHA, None, T46._excl([f"{TABLA}/m1"]), {})


def test_a_sin_dataset_falla_cerrado(monkeypatch):
    T46._t(monkeypatch, malas={"m1"})
    monkeypatch.setattr(EXC, "explorar_con_exclusiones",
                        lambda *a, **k: {"final": "COMPLETA", "bloqueos": [], "gexc5": True, "dataset": None,
                                         "exclusiones": RES_OK["exclusiones"], "apartadas": {}})
    with pytest.raises(EXC.ErrorExclusion) as e:
        EXC.dataset_efectivo(P5, _comb(), CLASES, SHA, None, T46._excl([f"{TABLA}/m1"]), RES_OK)
    assert e.value.codigo == "S4_GEXC5_SIN_DATASET"


def test_a_la_descarga_debe_ser_la_de_la_exploracion_con_decisiones():
    EXC.exigir_misma_fuente({"semhash": "abc"}, "abc")
    for res, sem in (({"semhash": "abc"}, "abd"), ({}, "abc"), ({"semhash": ""}, ""), ({"semhash": "abc"}, "")):
        with pytest.raises(EXC.ErrorExclusion) as e:
            EXC.exigir_misma_fuente(res, sem)
        assert e.value.codigo == "S4_GEXC5_FUENTE_DISTINTA"


# ------------------------------------------------------------------ B. Paso A preparar_efectiva (E/S)
def _entorno(tmp_path, monkeypatch, semhash="SEM1", resultado_en="paso_b", **cambios_resultado):
    """Carpeta de datos sintetica + modulos falsos de la E/S real; P5 y EXC reales con transformar sintetico."""
    for v in ("GAPTO_RV3_DATA_DIR", "GAPTO_RV3BIS_EVIDENCIA_DIR"):
        monkeypatch.delenv(v, raising=False)
    A = _m("rv3bis_paso_a")
    datos, evid = tmp_path / "datos", tmp_path / "evid"
    for sub in ("informes/paso_a", "informes/paso_b", "fuente", "entradas"):
        (datos / sub).mkdir(parents=True)
    evid.mkdir()
    A.configurar(str(datos), str(evid))
    hoja, expl = T45._escenario(tmp_path)
    (datos / "informes" / "paso_b" / "r1_exploracion.json").write_bytes(expl.read_bytes())
    import openpyxl
    for n in ("descarga_1.xlsx", "descarga_2.xlsx"):
        wb = openpyxl.Workbook()
        wb.save(datos / "fuente" / n)
    (datos / "informes" / "paso_b" / "b2_delta.json").write_text(json.dumps({"deltas": [
        {"contenedor": TABLA, "clave": "nueva", "tipo": "SOLO_SHEET", "columnas": []},
        {"contenedor": TABLA, "clave": "x", "tipo": "OTRO_TIPO", "columnas": []}]}), encoding="utf-8")
    (datos / "entradas" / "RUN06.xlsx").write_bytes(b"x")
    destino = datos / "informes" / resultado_en
    x = EXC.validar_hoja(hoja, expl)
    res = {"version": "0.2.0", "hoja_sha256": x.sha_hoja, "exploracion_sha256": x.sha_exploracion, "final": "COMPLETA",
           "bloqueos": 0, "gexc5": True, "total_hoja": x.total, "semhash": "SEM1", "exclusiones": None, **cambios_resultado}
    (destino / EXC.NOMBRE_RESULTADO).write_text(json.dumps(res), encoding="utf-8")
    capt = {}

    def comb_falsa(fu, b0, s1, deltas):
        capt["deltas"] = deltas
        return ({TABLA: {"ok": _reg(a=2), "nueva": _reg(a=3)},
                 "public.zz_secreto": {"SECRETO-A1": _reg(), "SECRETO-B2": _reg(), "SECRETO-COL": _reg(),
                               "SECRETO-P": _reg()}}, CLASES)
    P1B = SimpleNamespace(estado_semantico=lambda wb: "E", hash_semantico=lambda e: semhash)
    S1M = SimpleNamespace(fuente_efectiva=comb_falsa)
    fu = SimpleNamespace(cargar_b0=lambda p: {}, cargar_s1=lambda p: capt.setdefault("s1", p.name),
                         p1=SimpleNamespace(sha256_fichero=lambda p: SHA))
    monkeypatch.setattr(P5, "fu", fu)
    monkeypatch.setattr(P5, "cargar_decisiones", lambda p: None)
    monkeypatch.setattr(P5, "transformar", lambda b0, sha, modo_lab=False, decisiones=None, ausentes_s1=frozenset():
                        P5.Dataset(owner=T46.OWNER))
    mods = {"rv3_p1b_manifest_s1": P1B, "rv3_s1_suplementario": S1M, "rv3bis_p5_transformacion": P5}
    orig = A._mod
    monkeypatch.setattr(A, "_mod", lambda n, ruta: mods[n] if n in mods else orig(n, ruta))
    return A, hoja, capt


def _p5_posterior(monkeypatch):
    """transformar sintetico con un hecho posterior cuya fila de origen es la de la decision POSTERIOR del escenario."""
    def falso(b0, sha, modo_lab=False, decisiones=None, ausentes_s1=frozenset()):
        ds = P5.Dataset(owner=T46.OWNER)
        post = "public.zz_secreto/SECRETO-P"
        if post not in ausentes_s1:
            ds.filas["hechos_financieros"]["h1"] = {"id": "h1", "fecha_hecho": "2099-01-01"}
            ds.filas["registros_origen_importacion"]["ro1"] = {"contenedor_origen": "public.zz_secreto",
                                                              "clave_origen": "SECRETO-P"}
            ds.filas["mapeos_importacion"]["m1"] = {"tabla_destino": "hechos_financieros",
                                                    "registro_destino_id": "h1", "registro_origen_id": "ro1"}
            if P5.GUARDA_HECHO_POSTERIOR_0371:
                raise P5.ErrorP5(T46.POST, "hechos_financieros/h1")
        return ds
    monkeypatch.setattr(P5, "transformar", falso)


def _recuento_coherente(tmp_path, hoja):
    """Deja en el resultado el recuento que produce el dataset sintetico: las filas de la hoja + el origen del hecho
    posterior, las columnas de la hoja y 1 hecho / 1 origen posteriores."""
    x = EXC.validar_hoja(hoja, tmp_path / "datos" / "informes" / "paso_b" / "r1_exploracion.json")
    p = tmp_path / "datos" / "informes" / "paso_b" / EXC.NOMBRE_RESULTADO
    d = json.loads(p.read_text(encoding="utf-8"))
    d["exclusiones"] = {"filas": len(x.filas) + 1, "columnas": len(x.columnas), "posteriores": {"hechos": 1, "origenes": 1}}
    p.write_text(json.dumps(d), encoding="utf-8")


def test_b_preparar_efectiva_lee_de_paso_b_y_devuelve_el_dataset_efectivo(tmp_path, monkeypatch):
    A, hoja, capt = _entorno(tmp_path, monkeypatch)
    _p5_posterior(monkeypatch)
    _recuento_coherente(tmp_path, hoja)
    P5m, ds, fuente, excl, r = A.preparar_efectiva(str(hoja))
    assert P5m is P5 and ds is r["dataset"] and r["gexc5"] is True
    assert capt["s1"] == "descarga_1.xlsx"                       # la descarga de fuente\
    assert [d["tipo"] for d in capt["deltas"]] == ["SOLO_SHEET"]  # solo los tipos que cuentan para la fuente efectiva
    assert set(fuente["public.zz_secreto"]) == {"SECRETO-COL"}  # A1, B2 (hoja) y P (origen del posterior) apartadas
    assert set(fuente[TABLA]) == {"ok", "nueva"}


def test_b_la_descarga_distinta_rehusa_con_salida_14(tmp_path, monkeypatch):
    A, hoja, _ = _entorno(tmp_path, monkeypatch, semhash="OTRA")
    _p5_posterior(monkeypatch)
    _recuento_coherente(tmp_path, hoja)  # solo la descarga difiere: sin la comprobacion de fuente la carga seguiria
    with pytest.raises(SystemExit) as e:
        A.preparar_efectiva(str(hoja))
    assert e.value.code == 14


def test_b_el_resultado_solo_en_paso_a_no_vale(tmp_path, monkeypatch):
    # regresion de la ruta: R5 buscaba el resultado en informes\paso_a; vive en informes\paso_b
    A, hoja, _ = _entorno(tmp_path, monkeypatch, resultado_en="paso_a")
    with pytest.raises(SystemExit) as e:
        A.preparar_efectiva(str(hoja))
    assert e.value.code == 14


def test_b_un_recuento_de_exclusiones_distinto_rehusa_con_salida_14(tmp_path, monkeypatch):
    A, hoja, _ = _entorno(tmp_path, monkeypatch, exclusiones={"filas": 99, "columnas": 0,
                                                              "posteriores": {"hechos": 0, "origenes": 0}})
    _p5_posterior(monkeypatch)
    with pytest.raises(SystemExit) as e:
        A.preparar_efectiva(str(hoja))
    assert e.value.code == 14


def test_b_la_descarga_se_elige_como_en_paso_b(tmp_path, monkeypatch):
    A, _, _ = _entorno(tmp_path, monkeypatch)
    assert A.descarga_xlsx().name == "descarga_1.xlsx"
    (tmp_path / "datos" / "fuente" / "tercera.xlsx").write_bytes(b"x")
    with pytest.raises(SystemExit) as e:
        A.descarga_xlsx()
    assert e.value.code == 20


# ------------------------------------------------------------------ C. Paso A cargar
class _Alto(Exception):
    pass


def _cargar_falso(tmp_path, monkeypatch, con_hoja=True, hash_ds="H" * 64):
    for v in ("GAPTO_RV3_DATA_DIR", "GAPTO_RV3BIS_EVIDENCIA_DIR"):
        monkeypatch.delenv(v, raising=False)
    A = _m("rv3bis_paso_a")
    datos, evid = tmp_path / "datos", tmp_path / "evid"
    (datos / "informes" / "paso_a").mkdir(parents=True)
    evid.mkdir()
    A.configurar(str(datos), str(evid))
    ds = SimpleNamespace(hash=lambda: hash_ds, recuentos=lambda: {}, pendientes=[], ledger=[], owner="o",
                         filas={"mapeos_importacion": {}, "hechos_financieros": {}, "registros_origen_importacion": {}})
    visto = {"p6": [], "b0": 0, "p8": []}
    P5f = SimpleNamespace(VERSION="9.9.9", fu=SimpleNamespace(
        cargar_b0=lambda p: visto.__setitem__("b0", visto["b0"] + 1) or {}, p1=SimpleNamespace(sha256_fichero=lambda p: SHA)),
        cargar_decisiones=lambda p: None, transformar=lambda *a, **k: ds)
    P6 = SimpleNamespace(ejecutar=lambda P5, d, dsn, commit, aud=None: visto["p6"].append(d) or (_ for _ in ()).throw(_Alto()))
    mods = {"rv3_p6_carga": P6, "rv3_p7_integridad": SimpleNamespace(), "rv3_p8_material": SimpleNamespace(),
            "rv3_p9_runtime": SimpleNamespace(), "rv3_p5_transformacion": P5f}
    monkeypatch.setattr(A, "_mod", lambda n, ruta: mods[n])
    monkeypatch.setattr(A, "_esperado", lambda n: ({"base": "b"}, 5461, "0353"))
    monkeypatch.setattr(A, "_guarda", lambda n, rol: f"dsn-{rol}")
    fuente = {TABLA: {"ok": {"a": 1}}}
    monkeypatch.setattr(A, "preparar_efectiva", lambda hoja: (P5f, ds, fuente, SimpleNamespace(), {}))
    return A, ds, visto


def test_c_cargar_con_hoja_carga_el_dataset_efectivo_y_no_el_de_b0(tmp_path, monkeypatch):
    A, ds, visto = _cargar_falso(tmp_path, monkeypatch)
    with pytest.raises(_Alto):
        A.cargar("r", "H" * 64, "hoja.csv")
    assert visto["p6"] == [ds] and visto["b0"] == 0  # P6 recibe el dataset efectivo; B0 no se lee
    j = json.loads((tmp_path / "datos" / "informes" / "paso_a" / "r" / "10_p5.json").read_text(encoding="utf-8"))
    assert j["fuente"] == "S1_EFECTIVA" and j["hash_dataset"] == "H" * 64


def test_c_hash_distinto_del_autorizado_corta_con_salida_10_antes_de_p6(tmp_path, monkeypatch):
    A, ds, visto = _cargar_falso(tmp_path, monkeypatch, hash_ds="H" * 64)
    with pytest.raises(SystemExit) as e:
        A.cargar("r", "0" * 64, "hoja.csv")
    assert e.value.code == 10 and visto["p6"] == []


def test_c_sin_hoja_el_camino_es_el_de_b0(tmp_path, monkeypatch):
    A, ds, visto = _cargar_falso(tmp_path, monkeypatch)
    monkeypatch.setattr(A, "preparar_efectiva", lambda hoja: pytest.fail("no debe prepararse la carga efectiva"))
    with pytest.raises(_Alto):
        A.cargar("r", "H" * 64)
    assert visto["b0"] == 1 and visto["p6"] == [ds]
    j = json.loads((tmp_path / "datos" / "informes" / "paso_a" / "r" / "10_p5.json").read_text(encoding="utf-8"))
    assert j["fuente"] == "B0"


def test_c_la_hoja_invalida_rehusa_antes_de_abrir_la_replica(tmp_path, monkeypatch):
    A, ds, visto = _cargar_falso(tmp_path, monkeypatch)

    def rehusa(hoja):
        raise SystemExit(14)
    monkeypatch.setattr(A, "preparar_efectiva", rehusa)
    monkeypatch.setattr(A, "_esperado", lambda n: pytest.fail("no debe abrirse la replica"))
    with pytest.raises(SystemExit) as e:
        A.cargar("r", "H" * 64, "hoja.csv")
    assert e.value.code == 14 and visto["p6"] == []


def _cargar_completo(tmp_path, monkeypatch):
    A, ds, visto = _cargar_falso(tmp_path, monkeypatch)
    llamadas = {"p6": [], "p8_ef": [], "p8_b0": 0, "p11_commit": []}
    fuente = {TABLA: {"ok": {"a": 1}}}
    ev9 = {"veredicto": "SUPERADO", "acl": {"resultado": "PASS"}, "rls": {"resultado": "PASS"}, "carga_intacta": True,
           "R_RV3_016": {"probe_A_delete_directo": {"resultado": "PASS"}}}
    ev8 = {"veredicto": "SUPERADO", "resumen": {"PASS": 22, "DELTA_CLASIFICADO": 4, "FAIL": 0, "PENDIENTE_FASE": 0}}

    def p6(P5, d, dsn, commit, aud=None):
        llamadas["p6"].append((d, commit))
        return {"commit": "COMMIT", "txid_confirmado": "committed", "txid": 7} if commit else \
            {"replay": {"resultado": "YA_APLICADA_SIN_CAMBIOS"}, "xid_asignado": None}
    P7 = SimpleNamespace(auditar=lambda *a: {"veredicto": "SUPERADO", "fallos": [], "R25": {}},
                         huellas_referencia=lambda h: {}, check_sin_cambios=lambda *a: {})
    P8M = SimpleNamespace(ejecutar=lambda *a: llamadas.__setitem__("p8_b0", llamadas["p8_b0"] + 1) or ev8)
    P9 = SimpleNamespace(ejecutar=lambda d, o: dict(ev9), sonda_acl=lambda c, v: {"resultado": "PASS"})
    mods = {"rv3_p6_carga": SimpleNamespace(ejecutar=p6), "rv3_p7_integridad": P7, "rv3_p8_material": P8M,
            "rv3_p9_runtime": P9, "rv3_p8_reconciliacion": SimpleNamespace(),
            "rv3bis_exclusiones": SimpleNamespace(campos_compartibles=lambda *a: [("exc.total", "entero", 3)]),
            "rv3_p5_transformacion": SimpleNamespace(VERSION="9.9.9", fu=SimpleNamespace(
                cargar_b0=lambda p: {}, p1=SimpleNamespace(sha256_fichero=lambda p: SHA)),
                cargar_decisiones=lambda p: None, transformar=lambda *a, **k: ds)}
    monkeypatch.setattr(A, "_mod", lambda n, ruta: mods[n])
    monkeypatch.setattr(A, "ejecutar_p8_efectivo",
                        lambda P8M_, P8, P5, dsn, run06, d, f, h, r25: llamadas["p8_ef"].append((d, f)) or ev8)
    monkeypatch.setattr("psycopg.connect", lambda dsn, **k: _Con({"conecto": 0}))
    return A, ds, fuente, llamadas


def test_c_cargar_completo_con_hoja_usa_el_mismo_dataset_en_p6_p8_y_p11(tmp_path, monkeypatch):
    A, ds, fuente, ll = _cargar_completo(tmp_path, monkeypatch)
    campos = A.cargar("r", "H" * 64, "hoja.csv")
    assert [c for _, c in ll["p6"]] == [True, True] and all(d is ds for d, _ in ll["p6"])  # P6 y el replay P11
    assert len(ll["p8_ef"]) == 1 and ll["p8_ef"][0][0] is ds and ll["p8_b0"] == 0       # P8 efectivo, no el de B0
    assert ll["p8_ef"][0][1] == {TABLA: {"ok": {"a": 1}}}
    d = {n: v for n, _, v in campos}
    assert d["r.carga.fuente_s1_efectiva"] is True and d["r.p8.pass"] == 22 and d["r.p5.hash_dataset"] == "H" * 64


def test_c_cargar_completo_sin_hoja_usa_p8_de_b0(tmp_path, monkeypatch):
    A, ds, fuente, ll = _cargar_completo(tmp_path, monkeypatch)
    campos = A.cargar("r", "H" * 64)
    assert ll["p8_b0"] == 1 and ll["p8_ef"] == []
    assert "r.carga.fuente_s1_efectiva" not in {n for n, _, _ in campos}


def _p8_falsos(monkeypatch, A, hash_ds, **cambios):
    import openpyxl
    visto = {"fuente": None, "conecto": 0}
    monkeypatch.setattr("psycopg.connect", lambda dsn: _Con(visto))
    ds = SimpleNamespace(hash=lambda: hash_ds)
    P8M = SimpleNamespace(leer_material=lambda P5, c: {"t": {}}, comparar_celdas=lambda P5, m, d, c: {},
                          dataset_material=lambda P5, m, d: "dm")
    P8 = SimpleNamespace(PASS="PASS", DELTA="DELTA", FAIL="FAIL", PEND="PEND",
                         reconciliar=lambda P5, dm, fuente, conteo: visto.__setitem__("fuente", fuente) or
                         [{"id": "R01", "estado": "PASS"}, {"id": "R25", "estado": "PASS"}, {"id": "R26", "estado": "PASS",
                                                                                          "obtenido": {}}],
                         _por_origen=lambda wb, dm: {}, _r=lambda *a: {"id": a[0], "estado": a[4]})
    return visto, ds, P8M, P8


class _Con:
    def __init__(self, visto):
        self.visto = visto

    def __enter__(self):
        self.visto["conecto"] += 1
        return self

    def __exit__(self, *a):
        return False

    def execute(self, *a):
        return SimpleNamespace(fetchone=lambda: (None,))

    def rollback(self):
        pass


def test_c_p8_efectivo_reconcilia_contra_la_fuente_efectiva(tmp_path, monkeypatch):
    import openpyxl
    A = _m("rv3bis_paso_a")
    run06 = tmp_path / "RUN06.xlsx"
    wb = openpyxl.Workbook()
    wb.save(run06)
    visto, ds, P8M, P8 = _p8_falsos(monkeypatch, A, "H" * 64)
    fuente = {TABLA: {"ok": {"a": 1}}}
    ev = A.ejecutar_p8_efectivo(P8M, P8, SimpleNamespace(VERSION="1.0.0"), "dsn", run06, ds, fuente, "H" * 64, {"diferencias": []})
    assert visto["fuente"] is fuente and ev["veredicto"] == "SUPERADO" and ev["fuente"] == "S1_EFECTIVA"


def test_c_p8_efectivo_con_hash_distinto_no_se_conecta(tmp_path, monkeypatch):
    A = _m("rv3bis_paso_a")
    visto, ds, P8M, P8 = _p8_falsos(monkeypatch, A, "H" * 64)
    ev = A.ejecutar_p8_efectivo(P8M, P8, SimpleNamespace(VERSION="1.0.0"), "dsn", tmp_path / "x.xlsx", ds, {}, "0" * 64, None)
    assert ev["veredicto"] == "NO_SUPERADO" and ev["motivo"] == "S7_HASH_DATASET_DISTINTO" and visto["conecto"] == 0


def test_c_p8_efectivo_un_fail_o_una_diferencia_material_no_supera(tmp_path, monkeypatch):
    import openpyxl
    A = _m("rv3bis_paso_a")
    run06 = tmp_path / "RUN06.xlsx"
    openpyxl.Workbook().save(run06)
    visto, ds, P8M, P8 = _p8_falsos(monkeypatch, A, "H" * 64)
    P8M.comparar_celdas = lambda P5, m, d, c: {"t": {"faltan": 1}}
    ev = A.ejecutar_p8_efectivo(P8M, P8, SimpleNamespace(VERSION="1.0.0"), "dsn", run06, ds, {}, "H" * 64, None)
    assert ev["veredicto"] == "NO_SUPERADO"
    P8M.comparar_celdas = lambda P5, m, d, c: {}
    P8.reconciliar = lambda P5, dm, f, c: [{"id": "R01", "estado": "FAIL"}, {"id": "R26", "estado": "PASS", "obtenido": {}}]
    ev = A.ejecutar_p8_efectivo(P8M, P8, SimpleNamespace(VERSION="1.0.0"), "dsn", run06, ds, {}, "H" * 64, None)
    assert ev["veredicto"] == "NO_SUPERADO" and ev["resumen"]["FAIL"] == 1


def test_e_p5_efectiva_emite_el_hash_del_dataset_efectivo(tmp_path, monkeypatch):
    A, ds, visto = _cargar_falso(tmp_path, monkeypatch)
    ds.filas = {"hechos_financieros": {"a": {}, "b": {}}, "cuentas": {"c": {}}}
    monkeypatch.setattr(A, "_mod", lambda n, ruta: SimpleNamespace(campos_compartibles=lambda *a: [("exc.total", "entero", 3)]))
    campos = {n: v for n, _, v in A.p5_efectiva("hoja.csv")}
    assert campos["p5.efectiva.hash_dataset"] == "H" * 64 and campos["p5.efectiva.filas"] == 3
    assert campos["p5.efectiva.version"] == "9.9.9" and campos["exc.total"] == 3
    assert (tmp_path / "datos" / "informes" / "paso_a" / "05_p5_efectiva.json").is_file()


# ------------------------------------------------------------------ D. CLI
def test_d_p5_efectiva_exige_la_hoja_y_la_hoja_solo_va_con_cargar_y_p5_efectiva(tmp_path):
    datos, evid = tmp_path / "datos", tmp_path / "evid"
    datos.mkdir()
    evid.mkdir()
    base = [sys.executable, "-X", "utf8", "-I", str(MV3 / "rv3bis_paso_a.py")]
    comun = ["--compartible", "c.json", "--datos", str(datos), "--evidencia", str(evid)]
    r = subprocess.run([*base, "p5-efectiva", *comun], capture_output=True, text=True)
    assert r.returncode == 3 and "exige --decisiones-hoja" in r.stderr
    r = subprocess.run([*base, "p5-hashes", *comun, "--decisiones-hoja", "h.csv"], capture_output=True, text=True)
    assert r.returncode == 3 and "solo se admite" in r.stderr
