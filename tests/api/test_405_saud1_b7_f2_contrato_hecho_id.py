# ============================================================
# GAPTO MOBILE 2027
# Fichero: test_405_saud1_b7_f2_contrato_hecho_id.py
# Ruta: tests/api/test_405_saud1_b7_f2_contrato_hecho_id.py
# Descripcion: S-AUD-1 F2 · B7 (UXF C1) · decision 13p-1 (b): `hecho_id = intencion_id` de W-HIP-02 queda fijado como
#   CONTRATO (base de `acreditaExito` en el cliente). Amplia test_390 PF-19-05 (un pago, replay inmediato) con:
#   - dos cuotas pagadas con dos intenciones: en el PRIMER ENVIO de cada una, `hecho_id` es SU intencion; el hecho
#     persistido tiene ese id; el cuadro de la respuesta lo da como `hecho_pago_id` de esa cuota; el detalle de cada
#     prevision tiene un vinculo activo de ese hecho y solo de ese;
#   - REPLAY de cada una DESPUES de pagar la otra (con el cuerpo original, version ya desfasada): idempotente, con
#     `hecho_id` = su intencion, sin escrituras;
#   - la misma intencion con otro contenido NO es un replay: rechazo IDENTIDAD_REUTILIZADA_CON_OTRA_INTENCION sin
#     `hecho_id` y sin escrituras.
#   Mutantes: M-SA1-F2-B1 (el hecho se persiste con otro id) y M-SA1-F2-B2 (el replay devuelve otro hecho) en
#   scripts/mutantes/f06_uxf_c1_saud1.py (grupo `f2_b`).
#   Solo prueba: no toca producto.
# Version: 0.1.0 (S-AUD-1 F2 · B7 · decision 13p-1 (b))
# ============================================================
from __future__ import annotations

import uuid

import pytest

import vs01_api_helpers as h
from test_289_f06_01h_alta_en_compra import huella
from test_311_f06_t4_dc710_bloque_cuota import LabSwipe
from test_380_f06_uxf_c1_detalle_cuota import _det


@pytest.fixture()
def lab():
    return LabSwipe()


def _cuerpo(lab, numero: int) -> dict:
    return lab.cuerpo(cuenta=lab.cc, fecha=str(lab.vencimiento(numero)))


def _pagar(lab, numero: int, cuerpo: dict):
    return lab.cli.post(f"/v1/hipotecas/{lab.f}/cuotas/{numero}/pago", json=cuerpo, headers=h.AUTH)


def _hecho_pago(hip: dict, numero: int):
    return next(q for q in hip["cuotas"] if q["numero"] == numero)["hecho_pago_id"]


def test_405_contrato_hecho_id_por_cuota_primer_envio_y_replay_tras_otro_pago(lab):
    c1 = _cuerpo(lab, 1)
    r1 = _pagar(lab, 1, c1)
    assert r1.status_code == 200, r1.text
    i1 = c1["intencion_id"]
    assert r1.json()["idempotente"] is False and r1.json()["hecho_id"] == i1, f"[405-primer-envio] {r1.json()['hecho_id']} != {i1}"
    assert _hecho_pago(r1.json()["hipoteca"], 1) == i1, "[405-primer-envio] hecho_pago_id del cuadro"
    c2 = _cuerpo(lab, 2)
    r2 = _pagar(lab, 2, c2)
    assert r2.status_code == 200, r2.text
    i2 = c2["intencion_id"]
    assert i2 != i1
    assert r2.json()["idempotente"] is False and r2.json()["hecho_id"] == i2, f"[405-primer-envio] {r2.json()['hecho_id']} != {i2}"
    # persistencia: el hecho ES la intencion
    filas = lab.sql("SELECT id::text, estado FROM gapto.hechos_financieros WHERE id IN (%s, %s) ORDER BY id",
                    (uuid.UUID(i1), uuid.UUID(i2)))
    assert sorted(filas) == sorted([(i1, "ACTIVO"), (i2, "ACTIVO")]), f"[405-persistencia] {filas}"
    # replay de cada una DESPUES del otro pago, con su cuerpo original (version ya desfasada)
    antes = huella()
    for numero, cuerpo, i in ((1, c1, i1), (2, c2, i2)):
        rr = _pagar(lab, numero, cuerpo)
        assert rr.status_code == 200, f"[405-replay] {rr.status_code} {rr.text}"
        assert rr.json()["idempotente"] is True and rr.json()["hecho_id"] == i, f"[405-replay] {rr.json()['hecho_id']} != {i}"
    assert huella() == antes, "[405-replay] el replay escribio"
    # el detalle de cada prevision: vinculo activo de SU hecho y solo de ese
    for numero, i in ((1, i1), (2, i2)):
        d = _det(lab, numero)
        assert d["estado"] == "REALIZADA" and d["estado_derivado"] is None and d["con_realidad"] is True
        assert [v["hecho_id"] for v in d["vinculos"]] == [i], f"[405-vinculo] cuota {numero}: {d['vinculos']}"


def test_405_misma_intencion_con_otro_contenido_no_es_replay_ni_da_hecho(lab):
    c1 = _cuerpo(lab, 1)
    assert _pagar(lab, 1, c1).status_code == 200
    antes = huella()
    otra = {**c1, "fecha_pago": str(lab.vencimiento(2))}
    r = _pagar(lab, 1, otra)
    assert r.status_code == 409 and r.json()["codigo"] == "IDENTIDAD_REUTILIZADA_CON_OTRA_INTENCION", f"[405-reutilizada] {r.text}"
    assert "hecho_id" not in r.json(), f"[405-reutilizada] {r.json()}"
    assert huella() == antes
    assert [v["hecho_id"] for v in _det(lab, 1)["vinculos"]] == [c1["intencion_id"]]
