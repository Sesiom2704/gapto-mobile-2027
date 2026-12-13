# ============================================================
# GAPTO MOBILE 2027
# Fichero: test_390_saud1_b7_stop19_frontera_servidor.py
# Ruta: tests/api/test_390_saud1_b7_stop19_frontera_servidor.py
# Descripcion: S-AUD-1 fase 1 ampliada · B7 (UXF C1) · pruebas de frontera de STOP-19, lado SERVIDOR (analisis
#   C:\DEV\evidencia_saud1\fase0\ANALISIS_CUOTA_DETALLE_v1.0.md 784031d4…f53f, §6 PF-19-01..10; oraculos tal cual):
#   - PF-19-01: `SESION_DE_PAGO_NO_VIGENTE` no es un codigo del servidor (backend/, migrations/ y tests/api de
#     W-HIP-02: 0 apariciones; ningun rechazo real de W-HIP-02 lo emite).
#   - PF-19-05: contrato `hecho_id = intencion_id` de W-HIP-02 (base de `acreditaExito`): primer envio y replay
#     idempotente devuelven `hecho_id == intencion_id` y el detalle releido tiene un vinculo activo de ese hecho.
#     Mutantes M-SA1-PF05a/b (scripts/mutantes/f06_uxf_c1_saud1.py) cambian el `hecho_id` devuelto.
#   - PF-19-06: `proxima_cuota` de L-HIP frente a `primera_no_realizada` de `cuota_ref` (D14) en el corpus: cuota
#     anterior sin prevision, OMITIDA y CANCELADA (y el caso base). Oraculo: coinciden. «Pago fuera de orden» no es
#     alcanzable (D14 lo rechaza): se prueba ese rechazo en su lugar.
#   - PF-19-10 (servidor): REALIZADA + REQUIERE_REVISION no es alcanzable; `estado_derivado` es exactamente el de
#     `_derivado` para cada estado x con/sin realidad.
#   Solo prueba: no toca producto. Una prueba roja por defecto se queda roja (mandato SAUD1 consolidado v1.0).
# Version: 0.1.0 (S-AUD-1 fase 1 ampliada · B7 · STOP-19; mandato SAUD1 consolidado v1.0, decision 13k)
# ============================================================
from __future__ import annotations

import pathlib
import subprocess
import uuid

import pytest

import f05_06_m5_helpers as m
import vs01_api_helpers as h
from test_311_f06_t4_dc710_bloque_cuota import LabSwipe
from test_380_f06_uxf_c1_detalle_cuota import _det, _su

LOCAL = "SESION_DE_PAGO_NO_VIGENTE"
RAIZ = pathlib.Path(__file__).resolve().parents[2]


@pytest.fixture()
def lab():
    return LabSwipe()


def _cuerpo(lab, numero: int, intencion=None) -> dict:
    return lab.cuerpo(intencion=intencion, cuenta=lab.cc, fecha=str(lab.vencimiento(numero)))


def _pagar(lab, numero: int, cuerpo: dict):
    return lab.cli.post(f"/v1/hipotecas/{lab.f}/cuotas/{numero}/pago", json=cuerpo, headers=h.AUTH)


def _l_hip(lab) -> dict:
    r = lab.cli.get(f"/v1/propiedades/{lab.pid}/hipoteca", headers=h.AUTH)
    assert r.status_code == 200, r.text
    return r.json()["hipoteca"]


# ================================================================== PF-19-01
def test_pf_19_01_el_codigo_local_no_existe_en_el_servidor():
    r = subprocess.run(["git", "grep", "-c", LOCAL, "HEAD", "--", "backend", "migrations"], cwd=RAIZ,
                       capture_output=True, text=True)
    assert r.returncode == 1 and r.stdout == "", f"[PF-19-01] {LOCAL} aparece en el servidor: {r.stdout}"
    propios = {"test_390_saud1_b7_stop19_frontera_servidor.py"}
    en_tests = [p for p in (RAIZ / "tests" / "api").glob("test_*.py") if p.name not in propios
                and LOCAL in p.read_text(encoding="utf-8")]
    assert en_tests == [], f"[PF-19-01] {LOCAL} en respuestas esperadas de tests/api: {en_tests}"


def test_pf_19_01_los_rechazos_reales_de_w_hip_02_no_lo_emiten(lab):
    """Muestra de rechazos 4xx reales de W-HIP-02 sobre la misma hipoteca: ninguno lleva el codigo local."""
    codigos = []
    codigos.append(_pagar(lab, 2, _cuerpo(lab, 2)).json()["codigo"])                          # D14
    codigos.append(_pagar(lab, 1, {**_cuerpo(lab, 1), "row_version_esperada": 999}).json()["codigo"])
    codigos.append(_pagar(lab, 1, {**_cuerpo(lab, 1), "fecha_pago": "2026-10-11"}).json()["codigo"])
    codigos.append(_pagar(lab, 361, _cuerpo(lab, 1)).json()["codigo"])
    assert _pagar(lab, 1, _cuerpo(lab, 1)).status_code == 200
    codigos.append(_pagar(lab, 1, _cuerpo(lab, 1)).json()["codigo"])                          # pago doble
    assert codigos == ["CUOTA_ANTERIOR_PENDIENTE", "VERSION_DESFASADA", "FECHA_PAGO_INCOHERENTE",
                       "AGREGADO_NO_ENCONTRADO", "CUOTA_NO_PENDIENTE"]
    assert LOCAL not in codigos


# ================================================================== PF-19-05
def test_pf_19_05_hecho_id_es_la_intencion_en_el_primer_envio_y_en_el_replay(lab):
    cuerpo = _cuerpo(lab, 1)
    i = cuerpo["intencion_id"]
    r1 = _pagar(lab, 1, cuerpo)
    assert r1.status_code == 200, r1.text
    assert r1.json()["idempotente"] is False and r1.json()["hecho_id"] == i, f"[PF-19-05] primer envio: {r1.json()['hecho_id']} != {i}"
    r2 = _pagar(lab, 1, cuerpo)
    assert r2.status_code == 200, r2.text
    assert r2.json()["idempotente"] is True and r2.json()["hecho_id"] == i, f"[PF-19-05] replay: {r2.json()['hecho_id']} != {i}"
    d = _det(lab, 1)
    assert d["estado"] == "REALIZADA" and d["estado_derivado"] is None and d["con_realidad"] is True
    assert [v["hecho_id"] for v in d["vinculos"]] == [i], f"[PF-19-05] vinculos {d['vinculos']}"
    assert lab.sql("SELECT estado FROM gapto.hechos_financieros WHERE id = %s", (uuid.UUID(i),)) == [("ACTIVO",)]


# ================================================================== PF-19-06
def _sin_prevision_la_1(lab) -> None:
    _su("WITH d AS (DELETE FROM gapto.financiacion_cuotas t WHERE t.financiacion_entidad_id = %s AND "
        "t.numero_cuota = 1 RETURNING t.*) INSERT INTO gapto.financiacion_cuotas SELECT (jsonb_populate_record("
        "NULL::gapto.financiacion_cuotas, to_jsonb(d) || '{\"prevision_id\": null}'::jsonb)).* FROM d",
        (lab.f,), lab.owner)


@pytest.mark.parametrize("caso", ["BASE", "SIN_PREVISION", "OMITIDA", "CANCELADA", "PAGADA"])
def test_pf_19_06_proxima_cuota_de_l_hip_coincide_con_primera_no_realizada(lab, caso):
    cuotas = lab.cuotas()
    if caso == "SIN_PREVISION":
        _sin_prevision_la_1(lab)
    elif caso in ("OMITIDA", "CANCELADA"):
        lab.owner_sql("UPDATE gapto.previsiones SET estado = %s WHERE id = %s", (caso, cuotas[1]))
    elif caso == "PAGADA":
        assert _pagar(lab, 1, _cuerpo(lab, 1)).status_code == 200
    ref = _det(lab, 2)["cuota_ref"]
    proxima = _l_hip(lab)["proxima_cuota"]
    assert proxima is not None
    assert proxima["numero"] == ref["primera_no_realizada"], (
        f"[PF-19-06] {caso}: L-HIP proxima_cuota={proxima['numero']} ({proxima['estado']}) y "
        f"cuota_ref.primera_no_realizada={ref['primera_no_realizada']} (D14)")
    assert proxima["vencimiento"] == ref["vencimiento_primera_no_realizada"]


@pytest.mark.parametrize("caso", ["SIN_PREVISION", "OMITIDA", "CANCELADA"])
def test_pf_19_06_la_cuota_que_ofrece_l_hip_es_pagable_por_w_hip_02(lab, caso):
    """Consecuencia observable: la cuota que L-HIP presenta como proxima (la que paga el cuadro) la acepta W-HIP-02."""
    cuotas = lab.cuotas()
    if caso == "SIN_PREVISION":
        _sin_prevision_la_1(lab)
    else:
        lab.owner_sql("UPDATE gapto.previsiones SET estado = %s WHERE id = %s", (caso, cuotas[1]))
    n = _l_hip(lab)["proxima_cuota"]["numero"]
    r = _pagar(lab, n, lab.cuerpo(cuenta=lab.cc, fecha=str(lab.vencimiento(n)), version=_l_hip(lab)["row_version"]))
    assert r.status_code == 200, f"[PF-19-06] {caso}: L-HIP ofrece la cuota {n} y W-HIP-02 responde {r.status_code} {r.text}"


def test_pf_19_06_pago_fuera_de_orden_no_alcanzable(lab):
    r = _pagar(lab, 3, _cuerpo(lab, 3))
    assert r.status_code == 409 and r.json()["codigo"] == "CUOTA_ANTERIOR_PENDIENTE", r.text


# ================================================================== PF-19-10 (servidor)
@pytest.mark.parametrize("estado, con_realidad, derivado", [
    ("ABIERTA", False, None), ("REALIZADA", True, None), ("REALIZADA", False, "REALIZADA_SIN_REALIDAD_ACTIVA"),
    ("OMITIDA", False, None), ("OMITIDA", True, "REQUIERE_REVISION"), ("CANCELADA", False, None),
    ("CANCELADA", True, "REQUIERE_REVISION")])
def test_pf_19_10_estado_derivado_de_la_cuota_y_realizada_requiere_revision_inalcanzable(lab, estado, con_realidad,
                                                                                       derivado):
    pid = lab.cuotas()[1]
    if con_realidad:
        assert _pagar(lab, 1, _cuerpo(lab, 1)).status_code == 200                  # vinculo activo del pago real
    if estado != ("REALIZADA" if con_realidad else "ABIERTA"):
        lab.owner_sql("UPDATE gapto.previsiones SET estado = %s WHERE id = %s", (estado, pid))
    d = _det(lab, 1)
    assert (d["estado"], d["con_realidad"], d["estado_derivado"]) == (estado, con_realidad, derivado), "[PF-19-10]"
    assert not (d["estado"] == "REALIZADA" and d["estado_derivado"] == "REQUIERE_REVISION"), "[PF-19-10] alcanzable"
    assert m.estado(lab.owner, pid) == estado
