# ============================================================
# GAPTO MOBILE 2027
# Fichero: test_407_saud1_b7_f3_lhip_pago_admitido.py
# Ruta: tests/api/test_407_saud1_b7_f3_lhip_pago_admitido.py
# Descripcion: S-AUD-1 cierre por delta · B7 · decisiones 14a-1 y 14a-2 (STOP-B7-F2-Q y STOP-B7-F2-C1). L-HIP
#   sirve en cada cuota `pago_admitido`, evaluado en el servidor con el predicado de estado de W-HIP-02: financiacion
#   ACTIVA, apertura conocida, prevision ABIERTA y ninguna cuota anterior no REALIZADA (D14). Corpus de test_406 mas
#   financiacion CERRADA y apertura desconocida. Oraculos:
#   - [407-vector] el vector `pago_admitido` de las 12 cuotas es exactamente el esperado (en bloqueo, 14a-1: ninguna);
#   - [407-coincide] coincidencia con W-HIP-02: TODA cuota con `pago_admitido` la acepta W-HIP-02 (200); la proxima
#     sin `pago_admitido` la rechaza con el codigo de su causa (D14 -> CUOTA_ANTERIOR_PENDIENTE y `bloqueada_por`
#     informado; CERRADA -> OPERACION_NO_PERMITIDA_EN_ESTADO; apertura -> SALDO_PRINCIPAL_INDETERMINADO);
#   - [407-respuesta] la hipoteca que devuelve W-HIP-02 (mismo lector) lleva el campo.
#   Mutantes M-SA1-14-01..04 en scripts/mutantes/f06_uxf_c1_saud1.py (grupo `a14`).
#   Solo prueba: no toca producto.
# Version: 0.1.0 (S-AUD-1 cierre por delta · B7 · decisiones 14a-1 y 14a-2)
# ============================================================
from __future__ import annotations

import pytest

import vs01_api_helpers as h
from test_311_f06_t4_dc710_bloque_cuota import LabSwipe
from test_380_f06_uxf_c1_detalle_cuota import _su

N = 12


@pytest.fixture()
def lab():
    return LabSwipe()


def _l_hip(lab) -> dict:
    r = lab.cli.get(f"/v1/propiedades/{lab.pid}/hipoteca", headers=h.AUTH)
    assert r.status_code == 200, r.text
    return r.json()["hipoteca"]


def _pagar(lab, numero: int):
    cuerpo = lab.cuerpo(cuenta=lab.cc, fecha=str(lab.vencimiento(numero)), version=_l_hip(lab)["row_version"])
    return lab.cli.post(f"/v1/hipotecas/{lab.f}/cuotas/{numero}/pago", json=cuerpo, headers=h.AUTH)


def _preparar(lab, caso: str) -> None:
    cuotas = lab.cuotas()
    if caso == "SIN_PREVISION":
        _su("WITH d AS (DELETE FROM gapto.financiacion_cuotas t WHERE t.financiacion_entidad_id = %s AND "
            "t.numero_cuota = 1 RETURNING t.*) INSERT INTO gapto.financiacion_cuotas SELECT (jsonb_populate_record("
            "NULL::gapto.financiacion_cuotas, to_jsonb(d) || '{\"prevision_id\": null}'::jsonb)).* FROM d",
            (lab.f,), lab.owner)
    elif caso in ("OMITIDA", "CANCELADA"):
        lab.owner_sql("UPDATE gapto.previsiones SET estado = %s WHERE id = %s", (caso, cuotas[1]))
    elif caso == "PAGADA":
        assert _pagar(lab, 1).status_code == 200
    elif caso == "CERRADA":
        lab.owner_sql("UPDATE gapto.financiaciones SET estado = 'CERRADA', fecha_cierre_real = DATE '2026-10-01' "
                      "WHERE entidad_id = %s", (lab.f,))
    elif caso == "APERTURA_DESCONOCIDA":
        lab.owner_sql("UPDATE gapto.financiaciones SET saldo_principal_apertura = NULL, fecha_inicio_seguimiento = NULL "
                      "WHERE entidad_id = %s", (lab.f,))


NINGUNA = [False] * N
ESPERADO = {
    "BASE": [True] + [False] * (N - 1),
    "SIN_PREVISION": NINGUNA,
    "OMITIDA": NINGUNA,
    "CANCELADA": NINGUNA,
    "PAGADA": [False, True] + [False] * (N - 2),
    "CERRADA": NINGUNA,
    "APERTURA_DESCONOCIDA": NINGUNA,
}
#: Codigo de W-HIP-02 para la proxima cuota sin `pago_admitido`, por causa.
CAUSA = {
    "SIN_PREVISION": "CUOTA_ANTERIOR_PENDIENTE",
    "OMITIDA": "CUOTA_ANTERIOR_PENDIENTE",
    "CANCELADA": "CUOTA_ANTERIOR_PENDIENTE",
    "CERRADA": "OPERACION_NO_PERMITIDA_EN_ESTADO",
    "APERTURA_DESCONOCIDA": "SALDO_PRINCIPAL_INDETERMINADO",
}


@pytest.mark.parametrize("caso", list(ESPERADO))
def test_407_pago_admitido_de_cada_cuota(lab, caso):
    _preparar(lab, caso)
    hip = _l_hip(lab)
    vector = [q["pago_admitido"] for q in hip["cuotas"]]
    assert vector == ESPERADO[caso], f"[407-vector] {caso}: {vector}"
    prox = hip["proxima_cuota"]
    assert prox is not None and prox["pago_admitido"] is vector[prox["numero"] - 1], f"[407-vector] proxima {prox}"


@pytest.mark.parametrize("caso", list(ESPERADO))
def test_407_pago_admitido_coincide_con_w_hip_02(lab, caso):
    _preparar(lab, caso)
    hip = _l_hip(lab)
    prox = hip["proxima_cuota"]
    ofrecidas = [q["numero"] for q in hip["cuotas"] if q["pago_admitido"]]
    if not prox["pago_admitido"]:
        r = _pagar(lab, prox["numero"])
        assert r.status_code != 200 and r.json()["codigo"] == CAUSA[caso], (
            f"[407-coincide] {caso}: proxima {prox['numero']} sin pago_admitido y W-HIP-02 responde {r.status_code} {r.text}")
        if CAUSA[caso] == "CUOTA_ANTERIOR_PENDIENTE":
            assert prox["bloqueada_por"] is not None, f"[407-coincide] {caso}: causa D14 sin bloqueada_por"
    for n in ofrecidas:
        r = _pagar(lab, n)
        assert r.status_code == 200, f"[407-coincide] {caso}: L-HIP admite la cuota {n} y W-HIP-02 responde {r.status_code} {r.text}"
        assert "pago_admitido" in r.json()["hipoteca"]["cuotas"][0], "[407-respuesta] la respuesta de W-HIP-02 lleva el campo"
