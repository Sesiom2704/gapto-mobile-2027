# ============================================================
# GAPTO MOBILE 2027
# Fichero: test_472_f06_c1b_lhip_prevision_id.py
# Ruta: tests/api/test_472_f06_c1b_lhip_prevision_id.py
# Descripcion: F06 1217t C1B [F06-18] · STOP-1 y STOP-2 de C1B (recomendada 17r-2 a: mandato de servidor aparte).
#   L-HIP (GET /v1/propiedades/{id}/hipoteca) emite `prevision_id` en cada cuota y en `proxima_cuota`, para que el
#   cliente abra el detalle de la prevision (E-6 de F06-01H). Oraculos:
#   - [472-forma] cada cuota lleva la clave `prevision_id` y es EXACTAMENTE la prevision de su fila de cuota, en
#     orden; `proxima_cuota` lleva la de su numero;
#   - [472-detalle] el id emitido abre el detalle C1 (GET /v1/previsiones/{id}) y su `cuota_ref` apunta a la misma
#     financiacion y numero de cuota (identidad coherente con el servidor del detalle);
#   - [472-sin-prevision] una cuota sin prevision (forma legacy) -> `prevision_id` null (nunca un id inventado);
#   - [472-dos-filas] Paso 0 b/e: una prevision referida por dos filas de cuota (misma o OTRA financiacion) NO se
#     emite (null) en ninguna de las dos hipotecas: fail-closed, igual que `cuota_ref` nulo en C1;
#   - [472-tipos] el valor serializado es un UUID en texto.
#   Mutantes M-C1B-01..04 en scripts/mutantes/f06_c1b_servidor.py. Solo prueba: no toca DDL.
# Version: 0.1.0 (F06 1217t C1B [F06-18]; STOP-1/STOP-2 de C1B, recomendada 17r-2 a)
# ============================================================
from __future__ import annotations

import uuid

import pytest

import vs01_api_helpers as h
from test_311_f06_t4_dc710_bloque_cuota import LabSwipe
from test_380_f06_uxf_c1_detalle_cuota import _con_cuadro_copiado, _otra_financiacion, _sql_copia, _su

N = 12


@pytest.fixture()
def lab():
    return LabSwipe()


def _l_hip(lab, propiedad=None) -> dict:
    r = lab.cli.get(f"/v1/propiedades/{propiedad or lab.pid}/hipoteca", headers=h.AUTH)
    assert r.status_code == 200, r.text
    return r.json()["hipoteca"]


def test_472_forma_cada_cuota_lleva_su_prevision(lab):
    hip = _l_hip(lab)
    cuotas = lab.cuotas()
    esperado = [str(cuotas[k]) for k in range(1, N + 1)]
    assert len(esperado) == N
    assert all("prevision_id" in q for q in hip["cuotas"]), "[472-forma] falta la clave"
    assert [q["prevision_id"] for q in hip["cuotas"]] == esperado, "[472-forma] ids distintos de los de la fila"
    prox = hip["proxima_cuota"]
    assert prox["prevision_id"] == esperado[prox["numero"] - 1], "[472-forma] proxima_cuota"
    for q in hip["cuotas"]:
        assert str(uuid.UUID(q["prevision_id"])) == q["prevision_id"], "[472-tipos]"


@pytest.mark.parametrize("numero", [1, 7, N])
def test_472_el_id_abre_el_detalle_de_la_misma_cuota(lab, numero):
    q = _l_hip(lab)["cuotas"][numero - 1]
    r = lab.cli.get(f"/v1/previsiones/{q['prevision_id']}", headers=h.AUTH)
    assert r.status_code == 200, r.text
    ref = r.json()["cuota_ref"]
    assert ref is not None and ref["numero_cuota"] == numero and ref["financiacion_id"] == str(lab.f), \
        f"[472-detalle] {ref}"


def test_472_cuota_sin_prevision_no_inventa_id(lab):
    _su("WITH d AS (DELETE FROM gapto.financiacion_cuotas t WHERE t.financiacion_entidad_id = %s AND "
        "t.numero_cuota = 1 RETURNING t.*) INSERT INTO gapto.financiacion_cuotas SELECT (jsonb_populate_record("
        "NULL::gapto.financiacion_cuotas, to_jsonb(d) || '{\"prevision_id\": null}'::jsonb)).* FROM d",
        (lab.f,), lab.owner)
    hip = _l_hip(lab)
    ids = [q["prevision_id"] for q in hip["cuotas"]]
    assert ids[0] is None and all(i is not None for i in ids[1:]), f"[472-sin-prevision] {ids}"


def test_472_prevision_en_dos_filas_de_otra_financiacion_no_se_emite(lab):
    """Paso 0 b/e: cuadro copiado a OTRA hipoteca de la misma propiedad conservando las previsiones: cada prevision
    queda con dos filas; la identidad no es acreditable y ninguna cuota la emite (fail-closed)."""
    nueva = _otra_financiacion(lab, "HIPOTECA", extra=[
        lambda n: _con_cuadro_copiado(n, lab),
        lambda n: [_sql_copia("entidad_relaciones", "t.entidad_origen_id = %s AND t.tipo_relacion = 'GARANTIZADA_POR'",
                              (lab.f,), {"id": str(uuid.uuid4()), "entidad_origen_id": str(n)})]])
    hip = _l_hip(lab)
    assert nueva != lab.f
    assert [q["prevision_id"] for q in hip["cuotas"]] == [None] * N, "[472-dos-filas] emitio una identidad ambigua"
    assert hip["proxima_cuota"]["prevision_id"] is None, "[472-dos-filas] proxima_cuota"


def test_472_prevision_compartida_solo_afecta_a_la_cuota_repetida(lab):
    """Una sola prevision repetida (la de la cuota 3 copiada a una cuota de un PRESTAMO): solo la 3 pierde el id."""
    cuotas = lab.cuotas()
    version = uuid.uuid4()
    _otra_financiacion(lab, "PRESTAMO", extra=[lambda n: [
        _sql_copia("financiacion_condiciones_versiones", "t.financiacion_entidad_id = %s", (lab.f,),
                   {"id": str(version), "financiacion_entidad_id": str(n)}),
        _sql_copia("financiacion_cuotas", "t.financiacion_entidad_id = %s AND t.numero_cuota = 1", (lab.f,),
                   {"id": str(uuid.uuid4()), "financiacion_entidad_id": str(n), "condicion_version_id": str(version),
                    "prevision_id": str(cuotas[3])})]])
    ids = [q["prevision_id"] for q in _l_hip(lab)["cuotas"]]
    assert ids[2] is None, "[472-dos-filas] la repetida se emitio"
    assert [i for k, i in enumerate(ids) if k != 2] == [str(cuotas[k + 1]) for k in range(N) if k != 2], \
        "[472-dos-filas] las demas deben conservar su id"
