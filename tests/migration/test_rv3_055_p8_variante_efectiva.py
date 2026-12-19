# ============================================================
# GAPTO MOBILE 2027
# Fichero: test_rv3_055_p8_variante_efectiva.py
# Ruta: tests/migration/test_rv3_055_p8_variante_efectiva.py
# Descripcion: RV3 / P8 VARIANTE EFECTIVA (17m, T-R6-P8 opcion a; F06-93) sobre corpus SINTETICO sin PII y sin base de
#              datos. Discrimina que la variante (rv3_p8_variante_efectiva.py): (1) deja INTACTO el P8 certificado (SHA-256
#              de rv3_p8_reconciliacion.py y rv3_p8_material.py, BASE de B0 y modulo no registrado); (2) deriva R03, R04 y R16
#              de B0 + altas - bajas - apartadas y R09/R11 de la fuente efectiva; (3) con ajustes vacios reproduce B0;
#              (4) marca FAIL ante una BD distinta de lo derivado (R03, R04, R09, R10, R11, R15, R16) y ante una fuente
#              incoherente con los ajustes (EF-01); (5) clasifica R26 solo si se cumple la condicion de cada tabla.
# Version: 0.1.0 (F06 1217t P8, decision 17m)
# ============================================================
from __future__ import annotations

import hashlib
import importlib.util
import sys
from decimal import Decimal
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
MV3 = RAIZ / "scripts" / "migration_v3"
SHA_P8_RECONCILIACION = "35b98c2f188ba9df322e191c5bbe2301d5abfad7c29bedfaea8cb9433dfd12e0"
SHA_P8_MATERIAL = "7d87ed05b0f1aa187a4c5b9980ba49a7949bdd55c4b1ffe7a7f70d087b1cd90d"


def _cargar(nombre, fichero):
    spec = importlib.util.spec_from_file_location(nombre, MV3 / fichero)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[nombre] = mod
    spec.loader.exec_module(mod)
    return mod


P8 = _cargar("rv3_p8_reconciliacion", "rv3_p8_reconciliacion.py")
VAR = _cargar("rv3_p8_variante_efectiva", "rv3_p8_variante_efectiva.py")
P5 = P8._cargar_p5()
F = P5.fu
CB, PR, CU, CM, CD, GA = ("public.cuentas_bancarias", "public.prestamo", "public.prestamo_cuota", "public.cierre_mensual",
                          "public.cierre_mensual_detalle", "public.gastos")
CERO = {"altas": {}, "bajas": {}, "apartadas": {}}


@pytest.fixture(autouse=True)
def sin_inversiones(monkeypatch):
    monkeypatch.setattr(P5, "SIN_INVERSIONES_17F", True, raising=False)


def _fuente_b0():
    return {GA: {"G1": {}, "G2": {}}, CB: {"C1": {"liquidez": "10.50"}}, PR: {"P1": {"capital_pendiente": "100.25"}},
            CU: {"Q1": {}, "Q2": {}}, CM: {"M1": {}}, CD: {}}


def _material(fuente, extra_cierres=0, n_origen=None):
    """Dataset material coherente con la fuente (sin inversiones, sin transferencias)."""
    ds = P5.Dataset(owner=F.uuid_v3("TEST", "o", "usuarios", "u"))
    ds.self_id = F.uuid_v3("TEST", "self", "actores_financieros", "a")
    ds.filas["fuentes_importacion"]["f"] = {"id": "f", "tipo_fuente": "XLSX"}
    n = n_origen if n_origen is not None else sum(len(v) for v in fuente.values())
    for i in range(n):
        ds.filas["registros_origen_importacion"][f"r{i}"] = {"id": f"r{i}", "fuente_importacion_id": "f"}
    for k, f in fuente.get(CB, {}).items():
        cid = F.uuid_v3(CB, k, "cuentas", "cuenta")
        ds.filas["cuentas"][cid] = {"id": cid, "saldo_apertura": Decimal(f["liquidez"])}
    for k, f in fuente.get(PR, {}).items():
        eid = F.uuid_v3(PR, k, "entidades", "financiacion")
        ds.filas["financiaciones"][eid] = {"entidad_id": eid, "saldo_principal_apertura": Decimal(f["capital_pendiente"])}
    for k in fuente.get(CU, {}):
        ds.filas["financiacion_cuotas"][k] = {"id": k, "financiacion_entidad_id": F.uuid_v3(PR, "P1", "entidades", "financiacion")}
    for i in range(len(fuente.get(CM, {})) + extra_cierres):
        ds.filas["cierres_mensuales"][f"c{i}"] = {"id": f"c{i}"}
    return ds


def _vacio():
    return P5.Dataset(owner="o")


def _ejecutar(fuente, dm=None, ajustes=None, fuente_b0=None, run06=None):
    fb0 = fuente_b0 if fuente_b0 is not None else _fuente_b0()
    return VAR.reconciliar_efectiva(P5, dm if dm is not None else _material(fuente), fuente, run06 or {},
                                    fuente_b0=fb0, ds_p5=_vacio(), ajustes=ajustes if ajustes is not None else CERO)


def _est(r, rid):
    return next(x for x in r["resultados"] if x["id"] == rid)["estado"]


# ---------------------------------------------------------------- el P8 certificado no cambia
def test_p8_certificado_con_sha_inalterado():
    assert hashlib.sha256((MV3 / "rv3_p8_reconciliacion.py").read_bytes()).hexdigest() == SHA_P8_RECONCILIACION
    assert hashlib.sha256((MV3 / "rv3_p8_material.py").read_bytes()).hexdigest() == SHA_P8_MATERIAL


def test_la_variante_no_toca_el_modulo_certificado():
    antes = dict(P8.BASE)
    _ejecutar(_fuente_b0())
    assert P8.BASE == antes and P8.BASE["R03"] == 2501 and P8.BASE["R04"] == 897 and P8.BASE["R16"] == (13, 48)
    assert VAR.NOMBRE_COPIA_PRIVADA not in sys.modules
    assert sys.modules["rv3_p8_reconciliacion"] is P8


def test_la_copia_privada_es_otro_modulo_con_el_mismo_codigo():
    c = VAR.cargar_p8_privado()
    assert c is not P8 and c.reconciliar.__code__.co_code == P8.reconciliar.__code__.co_code
    c.BASE = {}
    assert P8.BASE["R03"] == 2501


# ---------------------------------------------------------------- derivacion
def test_filas_esperadas_b0_mas_altas_menos_bajas_menos_apartadas():
    fb0 = {GA: {"a": {}, "b": {}, "c": {}}, CM: {"m": {}}}
    aj = {"altas": {GA: 5, CD: 2}, "bajas": {GA: 1}, "apartadas": {GA: 2, CD: 1}}
    assert VAR.filas_esperadas(fb0, aj) == {GA: 5, CM: 1, CD: 1}


@pytest.mark.parametrize("aj", [None, {}, {"altas": {}, "bajas": {}}, {"altas": {GA: -1}, "bajas": {}, "apartadas": {}},
                                {"altas": {GA: "1"}, "bajas": {}, "apartadas": {}},
                                {"altas": {}, "bajas": {}, "apartadas": {}, "otros": {}},
                                {"altas": {}, "bajas": {GA: 3}, "apartadas": {}}])
def test_ajustes_invalidos_o_incoherentes_fallan_cerrado(aj):
    with pytest.raises(VAR.ErrorVariante):
        VAR.filas_esperadas({GA: {"a": {}}}, aj)


def test_sin_ajustes_la_derivacion_reproduce_el_recuento_de_b0():
    fb0 = _fuente_b0()
    esp = VAR.derivar_esperados(P5, VAR.cargar_p8_privado(), fb0, fb0, _vacio(), CERO)
    b = esp["BASE"]
    assert b["R03"] == sum(len(v) for v in fb0.values()) and b["R04"] == 2 and b["R16"] == (1, 0)
    assert b["R09"] == Decimal("10.50") and b["R11"] == (1, 2, Decimal("100.25"))
    assert b["R15"] == 0 and esp["ahorro_esperado"] == 0
    assert b["R01"] == P8.BASE["R01"] and b["R12"] == P8.BASE["R12"] and b["R13"] == P8.BASE["R13"]


def test_con_ajustes_los_esperados_siguen_a_la_fuente_declarada():
    fb0 = _fuente_b0()
    fuente = {**fb0, GA: {"G1": {}, "G3": {}, "G4": {}}, CM: {"M1": {}, "M2": {}}}
    aj = {"altas": {GA: 2, CM: 1}, "bajas": {GA: 1}, "apartadas": {}}
    esp = VAR.derivar_esperados(P5, VAR.cargar_p8_privado(), fb0, fuente, _vacio(), aj)
    assert esp["BASE"]["R04"] == 3 and esp["BASE"]["R16"] == (2, 0)
    assert VAR.coherencia_fuente(fb0, fuente, aj)["estado"] == "PASS"


# ---------------------------------------------------------------- la variante supera lo coherente
def test_corpus_coherente_sin_fail_y_con_cada_regla_derivada_en_pass():
    r = _ejecutar(_fuente_b0())
    assert r["coherencia"]["estado"] == "PASS"
    for rid in ("R03", "R04", "R09", "R10", "R11", "R15", "R16"):
        assert _est(r, rid) == "PASS", rid
    # el corpus sintetico es incompleto (R01, R05, R08...): solo se exige que ninguna regla derivada falle
    assert r["veredicto"] == "NO_SUPERADO" and r["resumen"]["PENDIENTE_FASE"] == 1  # R25 sin certificacion P7


def test_el_certificado_con_las_constantes_de_b0_falla_donde_la_variante_pasa():
    fuente = _fuente_b0()
    cert = {x["id"]: x["estado"] for x in P8.reconciliar(P5, _material(fuente), fuente, {})}
    assert cert["R03"] == cert["R04"] == cert["R09"] == cert["R11"] == cert["R16"] == "FAIL"
    r = _ejecutar(fuente)
    assert all(_est(r, k) == "PASS" for k in ("R03", "R04", "R09", "R11", "R16"))


# ---------------------------------------------------------------- la variante discrimina
def test_r03_falla_si_la_bd_tiene_un_registro_origen_de_mas_o_de_menos():
    f = _fuente_b0()
    n = sum(len(v) for v in f.values())
    assert _est(_ejecutar(f, _material(f, n_origen=n + 1)), "R03") == "FAIL"
    assert _est(_ejecutar(f, _material(f, n_origen=n - 1)), "R03") == "FAIL"


def test_r04_y_ef01_fallan_si_la_fuente_tiene_una_operativa_que_los_ajustes_no_declaran():
    f = _fuente_b0()
    f2 = {**f, GA: {"G1": {}, "G2": {}, "G3": {}}}
    r = _ejecutar(f2, _material(f2))
    assert _est(r, "R04") == "FAIL" and r["coherencia"]["estado"] == "FAIL" and r["veredicto"] == "NO_SUPERADO"
    assert r["coherencia"]["diferencias"][GA] == {"esperado": 2, "fuente": 3}


def test_r04_se_deriva_de_ajustes_y_no_de_la_fuente_recibida():
    f = _fuente_b0()
    f2 = {**f, GA: {"G1": {}}}  # se pierde una fila sin declararla
    assert _est(_ejecutar(f2, _material(f2)), "R04") == "FAIL"
    assert _est(_ejecutar(f2, _material(f2), ajustes={"altas": {}, "bajas": {GA: 1}, "apartadas": {}}), "R04") == "PASS"


def test_ef01_detecta_un_contenedor_ajeno_a_b0_y_a_los_ajustes():
    f = _fuente_b0()
    r = _ejecutar({**f, "public.nuevo": {"x": {}}}, _material({**f, "public.nuevo": {"x": {}}}))
    assert r["coherencia"]["estado"] == "FAIL" and "public.nuevo" in r["coherencia"]["diferencias"]


def test_r09_falla_si_el_saldo_de_la_bd_no_es_el_de_la_fuente():
    f = _fuente_b0()
    dm = _material(f)
    cid = F.uuid_v3(CB, "C1", "cuentas", "cuenta")
    dm.filas["cuentas"][cid]["saldo_apertura"] = Decimal("10.51")
    assert _est(_ejecutar(f, dm), "R09") == "FAIL"


def test_r09_compara_por_igualdad_numerica_no_textual():
    f = _fuente_b0()
    dm = _material(f)
    dm.filas["cuentas"][F.uuid_v3(CB, "C1", "cuentas", "cuenta")]["saldo_apertura"] = Decimal("10.5000")
    assert _est(_ejecutar(f, dm), "R09") == "PASS"


def test_r11_falla_por_cuota_de_menos_o_por_deuda_distinta():
    f = _fuente_b0()
    dm = _material(f)
    del dm.filas["financiacion_cuotas"]["Q2"]
    assert _est(_ejecutar(f, dm), "R11") == "FAIL"
    dm2 = _material(f)
    dm2.filas["financiaciones"][F.uuid_v3(PR, "P1", "entidades", "financiacion")]["saldo_principal_apertura"] = Decimal("100.26")
    assert _est(_ejecutar(f, dm2), "R11") == "FAIL"


def test_r10_falla_si_la_bd_difiere_del_dataset_p5_efectivo():
    f = _fuente_b0()
    dm = _material(f)
    dm.filas["movimientos_tesoreria"]["m"] = {"id": "m"}
    assert _est(_ejecutar(f, dm), "R10") == "FAIL"


def test_r16_falla_si_la_bd_pierde_un_cierre():
    f = {**_fuente_b0(), CM: {"M1": {}, "M2": {}}}
    dm = _material(f)
    assert _est(_ejecutar(f, dm, ajustes={"altas": {CM: 1}, "bajas": {}, "apartadas": {}}), "R16") == "PASS"
    del dm.filas["cierres_mensuales"]["c1"]
    assert _est(_ejecutar(f, dm, ajustes={"altas": {CM: 1}, "bajas": {}, "apartadas": {}}), "R16") == "FAIL"


def test_r15_falla_con_una_inversion_en_la_bd_si_el_filtro_17f_esta_activo(monkeypatch):
    f = _fuente_b0()
    dm = _material(f)
    dm.filas["inversiones"]["i"] = {"id": "i"}
    assert _est(_ejecutar(f, dm), "R15") == "FAIL"


def test_r15_sin_filtro_17f_espera_las_inversiones_de_la_fuente(monkeypatch):
    monkeypatch.setattr(P5, "SIN_INVERSIONES_17F", False, raising=False)
    f = {**_fuente_b0(), "public.inversion": {"I1": {}, "I2": {}}}
    dm = _material(f)
    assert _est(_ejecutar(f, dm, fuente_b0=f), "R15") == "FAIL"
    dm.filas["inversiones"].update({"i1": {"id": "i1"}, "i2": {"id": "i2"}})
    assert _est(_ejecutar(f, dm, fuente_b0=f), "R15") == "PASS"


def test_r15_exige_tambien_la_cuenta_de_ahorro_derivada_si_esta_en_la_fuente():
    f = {**_fuente_b0(), "public.inversion": {P5.CUENTA_AHORRO[1]: {}}}
    dm = _material(f)
    assert _est(_ejecutar(f, dm, fuente_b0=f), "R15") == "FAIL"  # falta la cuenta de ahorro en la BD
    dm.filas["cuentas"][F.uuid_v3(*P5.CUENTA_AHORRO, "cuentas", "cuenta")] = {"id": "a", "saldo_apertura": None}
    assert _est(_ejecutar(f, dm, fuente_b0=f), "R15") == "PASS"


# ---------------------------------------------------------------- R26 condicionado
def _sin(r):
    """Tablas sin clasificar de R26 (el corpus sintetico deja otras tablas sin regla: solo se mira la tabla objetivo)."""
    return next(x for x in r["resultados"] if x["id"] == "R26")["obtenido"]["sin_clasificar"]


def test_r26_clasifica_cierres_solo_si_igualan_el_r16_derivado():
    f = {**_fuente_b0(), CM: {"M1": {}, "M2": {}}}
    aj = {"altas": {CM: 1}, "bajas": {}, "apartadas": {}}
    run06 = {"cierres_mensuales": 1}
    certificado = P8.reconciliar(P5, _material(f), f, run06)
    assert "cierres_mensuales" in next(x for x in certificado if x["id"] == "R26")["obtenido"]["sin_clasificar"]
    assert "cierres_mensuales" not in _sin(_ejecutar(f, _material(f), ajustes=aj, run06=run06))
    # la BD tiene un cierre que no se derivo: la tabla sigue sin clasificar
    assert "cierres_mensuales" in _sin(_ejecutar(f, _material(f, extra_cierres=1), ajustes=aj, run06=run06))


def test_r26_clasifica_inversion_solo_con_filtro_17f_y_cero_filas(monkeypatch):
    f = _fuente_b0()
    run06 = {"inversiones": 7, "inversion_valoraciones": 3, "inversion_objetivos_versiones": 1}
    tablas = {"inversiones", "inversion_valoraciones", "inversion_objetivos_versiones"}
    assert tablas <= set(next(x for x in P8.reconciliar(P5, _material(f), f, run06) if x["id"] == "R26")["obtenido"]["sin_clasificar"])
    assert not tablas & set(_sin(_ejecutar(f, run06=run06)))
    dm = _material(f)
    dm.filas["inversion_valoraciones"]["v"] = {"id": "v"}
    sin = _sin(_ejecutar(f, dm, run06=run06))
    assert "inversion_valoraciones" in sin and "inversiones" not in sin
    monkeypatch.setattr(P5, "SIN_INVERSIONES_17F", False, raising=False)
    assert tablas <= set(_sin(_ejecutar(f, run06=run06, fuente_b0=f)))


def test_r26_una_tabla_fuera_de_la_regla_sigue_en_fail():
    f = _fuente_b0()
    dm = _material(f)
    dm.filas["cuentas"]["x"] = {"id": "x", "saldo_apertura": None}  # tabla sin regla de delta declarada
    r = _ejecutar(f, dm, run06={"inversiones": 7})
    assert _est(r, "R26") == "FAIL" and "inversiones" not in _sin(r)


def test_la_variante_no_relaja_el_resto_r17_a_r21_siguen_en_fail():
    f = _fuente_b0()
    dm = _material(f)
    h = F.uuid_v3("TEST", "t", "hechos_financieros", "h")
    dm.filas["hechos_financieros"][h] = {"id": h, "tipo_hecho_id": P5.TIPOS_HECHO_SEED["TRANSFERENCIA"], "importe_total": Decimal(1)}
    e = F.uuid_v3("TEST", "e", "hecho_efectos", "e")
    dm.filas["hecho_efectos"][e] = {"id": e, "hecho_id": h, "tipo_efecto": "GASTO", "estado_atribucion": "COMPLETA"}
    assert _est(_ejecutar(f, dm), "R18") == "FAIL"


def test_r25_se_toma_de_la_certificacion_p7():
    f = _fuente_b0()
    r = VAR.reconciliar_efectiva(P5, _material(f), f, {}, fuente_b0=f, ds_p5=_vacio(), ajustes=CERO, r25={"diferencias": []})
    assert _est(r, "R25") == "PASS"
    r = VAR.reconciliar_efectiva(P5, _material(f), f, {}, fuente_b0=f, ds_p5=_vacio(), ajustes=CERO, r25={"diferencias": ["x"]})
    assert _est(r, "R25") == "FAIL" and r["veredicto"] == "NO_SUPERADO"


def test_veredicto_exige_sin_fail_sin_pendiente_y_coherencia():
    ok = {"PASS": 22, "DELTA_CLASIFICADO": 4, "FAIL": 0, "PENDIENTE_FASE": 0}
    pas, fal = {"estado": "PASS"}, {"estado": "FAIL"}
    assert VAR.veredicto(P8, ok, pas) == "SUPERADO"
    assert VAR.veredicto(P8, ok, fal) == "NO_SUPERADO"
    assert VAR.veredicto(P8, {**ok, "FAIL": 1}, pas) == "NO_SUPERADO"
    assert VAR.veredicto(P8, {**ok, "PENDIENTE_FASE": 1}, pas) == "NO_SUPERADO"
