# ============================================================
# GAPTO MOBILE 2027
# Fichero: test_461_ko_swipe_multiplicidad_pura.py
# Ruta: tests/api/test_461_ko_swipe_multiplicidad_pura.py
# Descripcion: F06-17 KO-SWIPE · predicado de multiplicidad `hipotecas.multiplicidad` sobre VALORES EXPLICITOS (enmienda C1
#   «solo ACTIVAS» v0.9 §1.2 y §1.4; tabla de siete situaciones de Q55-4, oraculo 19 variantes iii-v). Sin base de datos:
#   discriminantes deterministas que no dependen del orden de los uuid ni de montajes imposibles en el esquema fisico
#   (con `count_activas = 0` la financiacion de la cuota no puede estar ACTIVA si la base es coherente: solo estos valores
#   ejercen la salvaguarda de P-ENM-06). Mata M-KS-04, 05, 06, 07 y 20.
#   Cada fallo lleva su causa entre corchetes: [KS-xx].
# Version: 0.1.0 (F06-17 KO-SWIPE, decision 17i)
#   0.1.1 (1217i SERIE-2): import de vs01_api_helpers (fija sys.path al backend) antes de importar `app`.
# ============================================================
from __future__ import annotations

import pytest

import vs01_api_helpers  # noqa: F401  (sys.path al backend)
from app.hipotecas.multiplicidad import (ABSTENCION, CODIGO_SIN_IDENTIDAD, CODIGO_VARIAS, clasificar, conforme)

F = "f-cuota"


def test_conforme_solo_con_una_activa_y_es_la_de_la_cuota():
    assert conforme(1, F, F) is True
    assert conforme(2, F, F) is False, "[KS-MAS-DE-UNA] dos ACTIVAS no son conformes aunque una sea la de la cuota"
    assert conforme(2, "otra", F) is False
    assert conforme(1, "otra", F) is False, "[KS-SIN-IDENTIDAD] una unica ACTIVA distinta no acredita identidad"


@pytest.mark.parametrize("n,una,fid", [(0, None, F), (0, F, F), (None, F, F), (1, None, F), (1, F, None), (None, None, None)])
def test_conforme_fail_closed_con_cero_nulo_o_desconocido(n, una, fid):
    assert conforme(n, una, fid) is False, f"[KS-FAIL-CLOSED] {n!r} {una!r} {fid!r}"


def test_clasificar_tabla_q55_4():
    # Q4-1 y Q4-2: todas CERRADAS identificadas, incluida la de la cuota -> se abstiene (decide HIPOTECA_NO_ADMITE_PAGOS)
    assert clasificar(0, None, F, 1, 1, "CERRADA") == ABSTENCION
    assert clasificar(0, None, F, 3, 3, "CERRADA") == ABSTENCION
    # Q4-3: la financiacion de la cuota ACTIVA con recuento cero -> IDENTIDAD_NO_ACREDITADA (salvaguarda, M-KS-20)
    assert clasificar(0, None, F, 0, 0, "ACTIVA") == CODIGO_SIN_IDENTIDAD, "[KS-SALVAGUARDA-iii]"
    assert clasificar(0, None, F, 1, 2, "ACTIVA") == CODIGO_SIN_IDENTIDAD, "[KS-SALVAGUARDA-iii]"
    # Q4-4: identidad, estado o ambito desconocidos
    assert clasificar(0, None, None, 0, 0, "CERRADA") == CODIGO_SIN_IDENTIDAD, "[KS-SALVAGUARDA-iv] identidad"
    assert clasificar(0, None, F, 1, 1, None) == CODIGO_SIN_IDENTIDAD, "[KS-SALVAGUARDA-iv] estado"
    assert clasificar(0, None, F, None, None, "CERRADA") == CODIGO_SIN_IDENTIDAD, "[KS-SALVAGUARDA-iv] ambito"
    assert clasificar(None, None, F, None, None, "CERRADA") == CODIGO_SIN_IDENTIDAD, "[KS-SALVAGUARDA-iv] recuento"
    # Q4-5: relacion ausente o incoherente (sin hipotecas identificadas, o no todas cerradas)
    assert clasificar(0, None, F, 0, 0, "CERRADA") == CODIGO_SIN_IDENTIDAD, "[KS-SALVAGUARDA-v] ambito vacio"
    assert clasificar(0, None, F, 1, 2, "CERRADA") == CODIGO_SIN_IDENTIDAD, "[KS-SALVAGUARDA-v] incoherente"
    # Q4-6: una ACTIVA distinta de la de la cuota
    assert clasificar(1, "otra", F, 1, 2, "CERRADA") == CODIGO_SIN_IDENTIDAD
    # S-03
    assert clasificar(2, F, F, 0, 2, "ACTIVA") == CODIGO_VARIAS
    # S-01
    assert clasificar(1, F, F, 0, 1, "ACTIVA") is None


def test_el_estado_de_la_cuota_no_decide_el_recuento_de_activas():
    # una ACTIVA que es la de la cuota es conforme (S-01/S-02) aunque haya CERRADAS: no cuentan
    assert clasificar(1, F, F, 2, 3, "ACTIVA") is None, "[KS-CERRADAS-NO-CUENTAN]"
