# ============================================================
# GAPTO MOBILE 2027
# Fichero: test_408_saud1_b7_p4_omitida_sint.py
# Ruta: tests/api/test_408_saud1_b7_p4_omitida_sint.py
# Descripcion: F06 Tanda I · B7 (UXF C1 v0.9 §18.4, §19.3, §21.1) · P4 como FRONTERA SINTETICA (decision 14n-3;
#   dictamen 37 AJ-C37-03). Servidor del detalle de una cuota OMITIDA.
#   SINTETICO (declarado): ningun escritor de runtime deja una cuota OMITIDA, porque el servidor rechaza «No hubo este mes»
#   en una cuota (PREVISION_DE_CUOTA). El estado se prepara en el fixture con un UPDATE como owner sobre la base
#   DESECHABLE (como test_380 R33). No se fabrica ninguna fila de auditoria que simule una transicion real.
#   Cuatro casos discriminantes, uno por invariante (oraculos del arnes scripts/mutantes/f06_b7_p4_omitida_sint.py):
#   - [p4s-cta] `pagar_cuota` = PREVISION_TERMINAL (nunca disponible), aunque la omitida sea la «primera no realizada»;
#     el pago por W-HIP-02 de esa cuota se rechaza con CUOTA_NO_PENDIENTE sin escribir.
#   - [p4s-cubierta] estado OMITIDA, sin realidad, sin estado derivado y sin vinculos (nada que acredite «Cubierta»).
#   - [p4s-genericas] las seis acciones genericas apagadas con PREVISION_DE_CUOTA y su motivo.
#   - [p4s-abierta] la OMITIDA no se lista como pendiente (ni en Pendientes ni en Inicio), y si lo estaba antes.
#   Esta prueba NO cuenta como OK del iPhone (14n-3).
# Version: 0.1.0 (F06 Tanda I · B7 · P4 sintetica; mandato S-1214b adenda 1 §4, decision 14n-3)
# Version: 0.2.0 (F06 Tanda I · B7 · P4 sintetica): [p4s-abierta] anade una OMITIDA FUTURA (cuota 7) en Inicio y Pendientes;
#   con solo la vencida M-P4S-04 vivia (mut_servidor_r1): `vencida` exige ABIERTA y la saca de las secciones.
# ============================================================
from __future__ import annotations

import pytest

import f05_06_m5_helpers as m
import vs01_api_helpers as h
from test_289_f06_01h_alta_en_compra import huella
from test_311_f06_t4_dc710_bloque_cuota import INICIO, PENDIENTES, LabSwipe
from test_380_f06_uxf_c1_detalle_cuota import GENERICAS, MOTIVO_CUOTA, TERMINAL, _det, _pagar


@pytest.fixture()
def lab():
    return LabSwipe()


def _omitir_sintetico(lab, numero: int = 1) -> None:
    """SINTETICO: la cuota `numero` pasa a OMITIDA con un UPDATE como owner (sin auditoria, sin escritor de runtime)."""
    lab.owner_sql("UPDATE gapto.previsiones SET estado = 'OMITIDA' WHERE id = %s", (lab.cuotas()[numero],))


def _huellas(lab) -> tuple:
    return huella(), m.huella(lab.owner)


def test_p4s_cta_omitida_sin_pago_aunque_sea_la_primera_no_realizada(lab):
    _omitir_sintetico(lab, 1)
    d = _det(lab, 1)
    assert d["acciones"]["pagar_cuota"] == TERMINAL, f"[p4s-cta] {d['acciones']['pagar_cuota']}"
    # HALLAZGO-C1-01 (13d-3): la omitida cuenta como no realizada; aun asi no se ofrece su pago.
    assert d["cuota_ref"] is not None and d["cuota_ref"]["primera_no_realizada"] == 1, "[p4s-cta] cuota_ref"
    antes = _huellas(lab)
    r, _ = _pagar(lab, 1)
    assert r.status_code == 409 and r.json().get("codigo") == "CUOTA_NO_PENDIENTE", f"[p4s-cta] {r.status_code} {r.text}"
    assert _huellas(lab) == antes, "[p4s-cta] el rechazo escribio"


def test_p4s_cubierta_omitida_sin_realidad_ni_vinculos(lab):
    _omitir_sintetico(lab, 1)
    d = _det(lab, 1)
    assert d["estado"] == "OMITIDA", f"[p4s-cubierta] estado {d['estado']}"
    assert d["estado_derivado"] is None, f"[p4s-cubierta] derivado {d['estado_derivado']}"
    assert d["con_realidad"] is False and d["vinculos"] == [], "[p4s-cubierta] realidad o vinculos"
    assert d["acciones"]["pagar_cuota"]["codigo"] == "PREVISION_TERMINAL", "[p4s-cubierta] terminal"


def test_p4s_genericas_apagadas_con_prevision_de_cuota(lab):
    _omitir_sintetico(lab, 1)
    d = _det(lab, 1)
    for k in GENERICAS:
        assert d["acciones"][k] == {"disponible": False, "motivo": MOTIVO_CUOTA, "codigo": "PREVISION_DE_CUOTA"}, \
            f"[p4s-genericas] {k}: {d['acciones'][k]}"


def test_p4s_abierta_la_omitida_no_es_pendiente(lab):
    assert lab.fila(1, PENDIENTES) is not None, "control: la cuota 1 ABIERTA y vencida esta en Pendientes"
    _omitir_sintetico(lab, 1)
    assert lab.fila(1, PENDIENTES) is None, "[p4s-abierta] la OMITIDA sigue en Pendientes"
    assert lab.fila(1, INICIO) is None, "[p4s-abierta] la OMITIDA sigue en Inicio"
    assert lab.fila(2, PENDIENTES) is not None, "control: la cuota 2 ABIERTA sigue en Pendientes"
    assert _det(lab, 1)["estado"] == "OMITIDA", "[p4s-abierta] estado"
    # 0.2.0: una OMITIDA VENCIDA no basta para discriminar (`vencida` exige ABIERTA en `_fila`: se cae de las secciones
    # aunque la consulta la devuelva; M-P4S-04 VIVO en mut_servidor_r1). La cuota 7 (2026-10-20, reloj 2026-10-10) es
    # FUTURA: ABIERTA esta en «proximos» de Inicio; OMITIDA no debe estar ni en Inicio ni en Pendientes.
    assert lab.fila(7, INICIO) is not None, "control: la cuota 7 ABIERTA y futura esta en los proximos de Inicio"
    _omitir_sintetico(lab, 7)
    assert lab.fila(7, INICIO) is None, "[p4s-abierta] la OMITIDA futura sigue en Inicio"
    assert lab.fila(7, PENDIENTES) is None, "[p4s-abierta] la OMITIDA futura sigue en Pendientes"
