# ============================================================
# GAPTO MOBILE 2027
# Fichero: test_390_saud1_b7_stop19_frontera_servidor.py
# Ruta: tests/api/test_390_saud1_b7_stop19_frontera_servidor.py
# Descripcion: S-AUD-1 fase 1 ampliada · B7 (UXF C1) · pruebas de frontera de STOP-19, lado SERVIDOR (analisis
#   evidencia_saud1/fase0/ANALISIS_CUOTA_DETALLE_v1.0.md, fuera del repo, 784031d4…f53f, §6 PF-19-01..10; oraculos
#   tal cual salvo PF-19-06, reformulado por decision 14a-1):
#   - PF-19-01: `SESION_DE_PAGO_NO_VIGENTE` no es un codigo del servidor (backend/, migrations/ y tests/api de
#     W-HIP-02: 0 apariciones; ningun rechazo real de W-HIP-02 lo emite).
#   - PF-19-05: contrato `hecho_id = intencion_id` de W-HIP-02 (base de `acreditaExito`): primer envio y replay
#     idempotente devuelven `hecho_id == intencion_id` y el detalle releido tiene un vinculo activo de ese hecho.
#     Mutantes M-SA1-PF05a/b (scripts/mutantes/f06_uxf_c1_saud1.py) cambian el `hecho_id` devuelto.
#   - PF-19-06 (reformulado por DECISION 14a-1 (a) y (b); el oraculo anterior y su evidencia roja se conservan fuera
#     del repo, en evidencia_saud1/B7/f3/pf1906_oraculo_previo/): corpus BASE, cuota 1 sin prevision, OMITIDA,
#     CANCELADA y PAGADA. (a) la cuota que L-HIP identifica como frontera (`bloqueada_por` de la proxima si hay
#     bloqueo; si no, la proxima) coincide con `cuota_ref.primera_no_realizada` (D14), con su vencimiento; en los
#     casos de bloqueo, L-HIP lo marca. (b) toda cuota que L-HIP ofrece como pagable (`pago_admitido`) la acepta
#     W-HIP-02, y en bloqueo no ofrece ninguna (y W-HIP-02 rechaza la proxima). «Pago fuera de orden» no es
#     alcanzable (D14 lo rechaza): se prueba ese rechazo en su lugar.
#   - PF-19-10 (servidor): REALIZADA + REQUIERE_REVISION no es alcanzable; `estado_derivado` es exactamente el de
#     `_derivado` para cada estado x con/sin realidad.
#   Solo prueba: no toca producto. Una prueba roja por defecto se queda roja (mandato SAUD1 consolidado v1.0).
# Version: 0.1.0 (S-AUD-1 fase 1 ampliada · B7 · STOP-19; mandato SAUD1 consolidado v1.0, decision 13k)
# Version: 0.2.0 (S-AUD-1 cierre por delta · B7 · decisiones 14a-1 y 14a-3.1): CAMBIO DE ORACULO POR DECISION en
#   PF-19-06 (14a-1 (a) y (b)): `..._coincide_con_primera_no_realizada` pasa a `test_pf_19_06_a_...` y
#   `..._la_cuota_que_ofrece_l_hip_es_pagable_por_w_hip_02` pasa a `test_pf_19_06_b_...` (correspondencia aserto
#   viejo -> nuevo en el informe B7 f3). Ruta de la cabecera relativa (STOP-GATE-01, test_rv3_000).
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


def _preparar_pf_19_06(lab, caso: str) -> None:
    cuotas = lab.cuotas()
    if caso == "SIN_PREVISION":
        _sin_prevision_la_1(lab)
    elif caso in ("OMITIDA", "CANCELADA"):
        lab.owner_sql("UPDATE gapto.previsiones SET estado = %s WHERE id = %s", (caso, cuotas[1]))
    elif caso == "PAGADA":
        assert _pagar(lab, 1, _cuerpo(lab, 1)).status_code == 200


BLOQUEO = ("SIN_PREVISION", "OMITIDA", "CANCELADA")


@pytest.mark.parametrize("caso", ["BASE", "SIN_PREVISION", "OMITIDA", "CANCELADA", "PAGADA"])
def test_pf_19_06_a_la_frontera_que_identifica_l_hip_es_primera_no_realizada(lab, caso):
    """14a-1 (a): la cuota bloqueante que identifica L-HIP (o la proxima, sin bloqueo) es la de D14."""
    _preparar_pf_19_06(lab, caso)
    ref = _det(lab, 2)["cuota_ref"]
    hip = _l_hip(lab)
    proxima = hip["proxima_cuota"]
    assert proxima is not None
    if caso in BLOQUEO:
        assert proxima["bloqueada_por"] is not None, f"[PF-19-06] {caso}: L-HIP no marca el bloqueo de la proxima"
    frontera = proxima["numero"] if proxima["bloqueada_por"] is None else proxima["bloqueada_por"]
    assert frontera == ref["primera_no_realizada"], (
        f"[PF-19-06] {caso}: L-HIP identifica la cuota {frontera} (proxima {proxima['numero']}, bloqueada_por "
        f"{proxima['bloqueada_por']}) y cuota_ref.primera_no_realizada={ref['primera_no_realizada']} (D14)")
    fila = next(q for q in hip["cuotas"] if q["numero"] == frontera)
    assert fila["vencimiento"] == ref["vencimiento_primera_no_realizada"]


@pytest.mark.parametrize("caso", ["BASE", "SIN_PREVISION", "OMITIDA", "CANCELADA", "PAGADA"])
def test_pf_19_06_b_lo_que_l_hip_ofrece_como_pagable_lo_acepta_w_hip_02(lab, caso):
    """14a-1 (b): toda cuota que L-HIP ofrece como pagable la acepta W-HIP-02; en bloqueo no ofrece ninguna."""
    _preparar_pf_19_06(lab, caso)
    hip = _l_hip(lab)
    ofrecidas = [q["numero"] for q in hip["cuotas"] if q.get("pago_admitido") is True]
    if caso in BLOQUEO:
        assert ofrecidas == [], f"[PF-19-06] {caso}: en bloqueo L-HIP ofrece como pagables {ofrecidas}"
        n = hip["proxima_cuota"]["numero"]
        r = _pagar(lab, n, lab.cuerpo(cuenta=lab.cc, fecha=str(lab.vencimiento(n)), version=hip["row_version"]))
        assert r.status_code == 409, f"[PF-19-06] {caso}: la proxima sin oferta y W-HIP-02 responde {r.status_code}"
    else:
        assert ofrecidas != [], f"[PF-19-06] {caso}: sin bloqueo L-HIP no ofrece ninguna cuota"
    for n in ofrecidas:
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
