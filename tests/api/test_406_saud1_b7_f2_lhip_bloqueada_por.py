# ============================================================
# GAPTO MOBILE 2027
# Fichero: test_406_saud1_b7_f2_lhip_bloqueada_por.py
# Ruta: tests/api/test_406_saud1_b7_f2_lhip_bloqueada_por.py
# Descripcion: S-AUD-1 F2 · B7 · decision 13q-3 (STOP-B7-S1; 13d-3 «una cuota OMITIDA bloquea las siguientes»).
#   L-HIP sirve en cada cuota `bloqueada_por` = la primera cuota anterior cuya prevision no es REALIZADA (mismo
#   predicado que D14 en W-HIP-02); None si no hay o si la cuota esta PAGADA. Corpus de test_390 PF-19-06: BASE,
#   cuota 1 SIN_PREVISION, OMITIDA, CANCELADA y PAGADA. Oraculos:
#   - el vector `bloqueada_por` de las 12 cuotas es exactamente el esperado en cada caso;
#   - coherencia con D14 del servidor: si la proxima cuota NO esta bloqueada, W-HIP-02 la acepta; si lo esta,
#     W-HIP-02 la rechaza con CUOTA_ANTERIOR_PENDIENTE y `bloqueada_por` es la `primera_no_realizada` del
#     `cuota_ref` de C1 y el detalle de C1 la da como no disponible por CUOTA_ANTERIOR_PENDIENTE;
#   - la hipoteca devuelta por W-HIP-02 (mismo lector) lleva el campo.
#   Mutantes M-SA1-Q-01..03 en scripts/mutantes/f06_uxf_c1_saud1.py (grupo `q3`).
#   Solo prueba: no toca producto.
# Version: 0.1.0 (S-AUD-1 F2 · B7 · decision 13q-3)
# ============================================================
from __future__ import annotations

import pytest

import vs01_api_helpers as h
from test_311_f06_t4_dc710_bloque_cuota import LabSwipe
from test_380_f06_uxf_c1_detalle_cuota import _det, _su

N = 12


@pytest.fixture()
def lab():
    return LabSwipe()


def _cuerpo(lab, numero: int) -> dict:
    return lab.cuerpo(cuenta=lab.cc, fecha=str(lab.vencimiento(numero)))


def _pagar(lab, numero: int, cuerpo: dict):
    return lab.cli.post(f"/v1/hipotecas/{lab.f}/cuotas/{numero}/pago", json=cuerpo, headers=h.AUTH)


def _l_hip(lab) -> dict:
    r = lab.cli.get(f"/v1/propiedades/{lab.pid}/hipoteca", headers=h.AUTH)
    assert r.status_code == 200, r.text
    return r.json()["hipoteca"]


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
        assert _pagar(lab, 1, _cuerpo(lab, 1)).status_code == 200


ESPERADO = {
    "BASE": [None] + [1] * (N - 1),
    "SIN_PREVISION": [None] + [1] * (N - 1),
    "OMITIDA": [None] + [1] * (N - 1),
    "CANCELADA": [None] + [1] * (N - 1),
    "PAGADA": [None, None] + [2] * (N - 2),
}


@pytest.mark.parametrize("caso", list(ESPERADO))
def test_406_bloqueada_por_de_cada_cuota(lab, caso):
    _preparar(lab, caso)
    hip = _l_hip(lab)
    vector = [q["bloqueada_por"] for q in hip["cuotas"]]
    assert vector == ESPERADO[caso], f"[406-vector] {caso}: {vector}"
    assert hip["proxima_cuota"]["bloqueada_por"] == vector[hip["proxima_cuota"]["numero"] - 1], "[406-vector] proxima"


@pytest.mark.parametrize("caso", list(ESPERADO))
def test_406_el_bloqueo_coincide_con_d14_del_servidor(lab, caso):
    _preparar(lab, caso)
    hip = _l_hip(lab)
    prox = hip["proxima_cuota"]
    n = prox["numero"]
    if prox["bloqueada_por"] is None:
        r = _pagar(lab, n, _cuerpo(lab, n))
        assert r.status_code == 200, f"[406-d14] {caso}: cuota {n} sin bloqueo y W-HIP-02 responde {r.status_code} {r.text}"
        assert "bloqueada_por" in r.json()["hipoteca"]["cuotas"][0], "[406-d14] la respuesta de W-HIP-02 lleva el campo"
    else:
        r = _pagar(lab, n, _cuerpo(lab, n))
        assert r.status_code == 409 and r.json()["codigo"] == "CUOTA_ANTERIOR_PENDIENTE", f"[406-d14] {caso}: {r.text}"
        d = _det(lab, n)
        assert d["cuota_ref"]["primera_no_realizada"] == prox["bloqueada_por"], f"[406-d14] {caso}: {d['cuota_ref']}"
        assert d["acciones"]["pagar_cuota"]["disponible"] is False
        assert d["acciones"]["pagar_cuota"]["codigo"] == "CUOTA_ANTERIOR_PENDIENTE", f"[406-d14] {caso}: {d['acciones']['pagar_cuota']}"
