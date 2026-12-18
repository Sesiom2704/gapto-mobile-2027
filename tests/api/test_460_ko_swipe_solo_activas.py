# ============================================================
# GAPTO MOBILE 2027
# Fichero: test_460_ko_swipe_solo_activas.py
# Ruta: tests/api/test_460_ko_swipe_solo_activas.py
# Descripcion: F06-17 KO-SWIPE · oraculos de AJ-C31-04 recolocados por situacion (enmienda C1 «solo ACTIVAS» v0.9 §2 y §4):
#   casos 01-09, 11, 12 (S-01..S-07, S-10, S-11), 16 (R1-09, y R1-08 como ventana residual), 17 (diferencias legitimas),
#   18 (S-04 con la cuota colgando de la CERRADA) y 19 (siete variantes de Q55-4, las alcanzables por la base; las
#   demas, en test_461 sobre `multiplicidad`). DETALLE Y GESTO en el MISMO escenario. Montajes como superusuario en la
#   base DESECHABLE (loopback), como test_380 y test_389. Los casos 10 (G-ID-PAGO) y R1-01..R1-22 son Jest
#   (mobile/__tests__/ko_swipe_*). Mata M-KS-01, 02, 03, 07, 16.
#   Cada fallo lleva su causa entre corchetes: [KS-xx] (la usan los mutantes).
# Version: 0.1.0 (F06-17 KO-SWIPE, decision 17i)
# ============================================================
from __future__ import annotations

import pytest

import vs01_api_helpers as h
from test_311_f06_t4_dc710_bloque_cuota import INICIO, LabSwipe, _cliente, _payload
from test_380_f06_uxf_c1_detalle_cuota import DISPONIBLE, NO_ADMITE, SIN_ID, VARIAS, _det, _segunda_hipoteca, _su
from test_389_saud1_b7_identidad_propiedad_unica_distinct import _relacion_historica_repetida

TERMINAL_CODIGO = "PREVISION_TERMINAL"
CERRAR = "UPDATE gapto.financiaciones SET estado = 'CERRADA', fecha_cierre_real = DATE '2026-10-01' WHERE entidad_id = %s"


@pytest.fixture()
def lab():
    return LabSwipe()


def _ambos(lab, numero: int = 1, cli=None) -> tuple[dict, bool]:
    """(`pagar_cuota` del detalle, `swipe_disponible` del gesto) de la MISMA cuota en el mismo escenario."""
    detalle = _det(lab, numero, cli)["acciones"]["pagar_cuota"]
    f = lab.fila(numero, cli=cli)
    gesto = bool(f and f.get("cuota") and f["cuota"]["swipe_disponible"])
    if f and f.get("cuota") and not gesto:
        assert f["cuota"]["sin_dudas"] is False, "[KS-GESTO] sin_dudas con swipe_disponible=false"
    return detalle, gesto


def test_s01_una_activa_y_es_la_de_la_cuota_casos_01(lab):
    detalle, gesto = _ambos(lab)
    assert detalle == DISPONIBLE and gesto is True, f"[KS-S01] {detalle} {gesto}"


def test_s02_la_activa_de_la_cuota_mas_una_cerrada_supera_solo_la_multiplicidad_caso_1(lab):
    _segunda_hipoteca(lab, cerrada=True)
    detalle, gesto = _ambos(lab)
    assert detalle == DISPONIBLE, f"[KS-S02-DETALLE] las CERRADAS no cuentan: {detalle}"
    assert gesto is True, f"[KS-S02-GESTO] las CERRADAS no cuentan: {gesto}"


def test_s03_dos_activas_ni_detalle_ni_gesto_caso_2(lab):
    _segunda_hipoteca(lab, cerrada=False)
    detalle, gesto = _ambos(lab)
    assert detalle == VARIAS, f"[KS-S03-DETALLE] {detalle}"
    assert gesto is False, f"[KS-S03-GESTO] el gesto ofrece el pago con dos ACTIVAS"


def test_s04_oraculo_18_la_cuota_de_la_cerrada_y_otra_activa_identidad_no_acreditada_caso_3(lab):
    _segunda_hipoteca(lab, cerrada=False)          # la OTRA activa, creada antes de cerrar la de la cuota
    lab.owner_sql(CERRAR, (lab.f,))
    detalle, gesto = _ambos(lab)
    assert detalle == SIN_ID, f"[KS-S04-ORDEN] por el orden real: IDENTIDAD_NO_ACREDITADA, no {detalle['codigo']}"
    assert gesto is False


@pytest.mark.parametrize("otra_cerrada", [False, True], ids=["una_cerrada", "varias_cerradas"])
def test_s05_todas_cerradas_hipoteca_no_admite_pagos_oraculo_19_i_ii(lab, otra_cerrada):
    if otra_cerrada:
        _segunda_hipoteca(lab, cerrada=True)
    lab.owner_sql(CERRAR, (lab.f,))
    detalle, gesto = _ambos(lab)
    assert detalle == NO_ADMITE, f"[KS-S05] {detalle}"
    assert gesto is False


def test_s06_ambito_incoherente_dos_propiedades_identidad_no_acreditada_caso_4(lab):
    from test_389_saud1_b7_identidad_propiedad_unica_distinct import _segunda_propiedad
    _segunda_propiedad(lab)
    detalle, gesto = _ambos(lab)
    assert detalle == SIN_ID and gesto is False, f"[KS-S06] {detalle} {gesto}"


def test_s07_prevision_terminal_sin_cta_ni_gesto_caso_5(lab):
    r = lab.pagar(1, _payload(lab.fila(1)))
    assert r.status_code == 200, r.text
    d = _det(lab, 1)["acciones"]["pagar_cuota"]
    assert d["disponible"] is False and d["codigo"] == TERMINAL_CODIGO, f"[KS-S07] {d}"
    assert lab.fila(1) is None or lab.fila(1)["cuota"]["swipe_disponible"] is False


def test_s10_relacion_repetida_hacia_la_misma_propiedad_se_cuenta_una_vez_caso_9(lab):
    _relacion_historica_repetida(lab)
    detalle, gesto = _ambos(lab)
    assert detalle == DISPONIBLE and gesto is True, f"[KS-S10] DISTINCT: {detalle} {gesto}"


def test_s11_cuota_anterior_omitida_conserva_d14_caso_11(lab):
    lab.owner_sql("UPDATE gapto.previsiones SET estado = 'OMITIDA' WHERE id = %s", (lab.cuotas()[1],))
    detalle, gesto = _ambos(lab, 2)
    assert detalle["codigo"] == "CUOTA_ANTERIOR_PENDIENTE" and gesto is False, f"[KS-S11] {detalle} {gesto}"


def test_caso_17_diferencias_legitimas_cuota_futura_pagable_en_el_detalle_y_sin_gesto(lab):
    cli = _cliente(lab, "2026-04-19")
    detalle, gesto = _ambos(lab, 1, cli)
    assert detalle == DISPONIBLE and gesto is False, f"[KS-DIF] {detalle} {gesto}"


def test_caso_16_r1_08_r1_09_pago_explicito_con_dos_activas_lo_acepta_w_hip_02(lab):
    fila = lab.fila(1)
    payload = _payload(fila)                       # compuesto con la lectura previa (una sola ACTIVA)
    _segunda_hipoteca(lab, cerrada=False)          # R1-08: aparece una segunda ACTIVA despues de la lectura
    r = lab.pagar(1, payload)
    assert r.status_code == 200 and r.json()["idempotente"] is False, f"[KS-R1-08] {r.status_code} {r.text}"
    assert h.AUTH
