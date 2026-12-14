# ============================================================
# GAPTO MOBILE 2027
# Fichero: test_430_f06_saud1_b2_ctr14_orden_servidor_y_pendiente.py
# Ruta: tests/api/test_430_f06_saud1_b2_ctr14_orden_servidor_y_pendiente.py
# Descripcion: S-AUD-1 cierre delta · adenda 1 · B2 · hueco B2-CTR-14 (contrato tanda A v0.2.2, R-A2-02): orden de
#   negocio por origen_fecha con desempate por entidad_id, aplicado por EL SERVIDOR (no por el cliente), y la lectura
#   `pendiente_con` (GET /v1/terceros/{id}/pendiente) ofrece el mismo orden (R-T5-01).
#   Datos fijados (14a-3.2): las entidades son uuid5 de la intencion y el tercero; se eligen las intenciones para que
#   el orden por identificador CONTRADIGA el de negocio (el reciente tiene el identificador menor) y, a igual fecha,
#   para que el menor identificador se cree segundo. Oraculos calculados a mano:
#     - antiguo (2026-10-03, 12.00) y reciente (2026-10-09, 15.00), Saldar 20.00 -> cobradas
#       [(antiguo, 12.00, cerrada), (reciente, 8.00, abierta)] con cualquier orden de envio del cliente;
#     - lectura de Saldar: posiciones [antiguo, reciente];
#     - a igual fecha: primero el menor entidad_id (texto);
#     - pendiente_con: las posiciones de DERECHO en el mismo orden que la lectura de Saldar.
#   Mutantes (scripts/mutantes/f06_saud1_b2_saldar.py): M-CTR14-REPARTO-SIN-ORDEN y M-CTR14-LECTURA-SIN-ORDEN.
#   Datos sinteticos; base desechable (GAPTO_TEST_DATABASE_URL).
# Version: 0.1.0 (S-AUD-1 cierre delta · adenda 1 · B2, decision 14b-4)
# ============================================================
from __future__ import annotations

import decimal
import uuid

import pytest

import f05_06_m3_helpers as m
import test_375_f06_m2_saldar as s
import vs01_api_helpers as h

D = decimal.Decimal
t = s.t                                                         # misma escena que test_375


def _contra_fecha(cli, owner, cta, tania):
    """(reciente, antiguo) con id(reciente) < id(antiguo): el orden por identificador contradice el de negocio."""
    return s._reciente_y_antiguo(cli, owner, cta, tania, "ids_contra_fecha")


def _misma_fecha_menor_segundo(cli, owner, cta, tania):
    """(creado_primero, creado_segundo) a igual fecha, con el MENOR identificador creado segundo."""
    i1, i2 = s._intenciones(tania, lambda e1, e2: e2 < e1)
    a = s._derecho(cli, owner, cta, tania, "10.00", "2026-10-05", i1)
    b = s._derecho(cli, owner, cta, tania, "10.00", "2026-10-05", i2)
    assert str(b) < str(a)
    return a, b


@pytest.mark.parametrize("envio", ["reciente_primero", "antiguo_primero"])
def test_el_servidor_reparte_por_origen_fecha_sea_cual_sea_el_orden_del_cliente(t, envio):
    owner, _, cli, cta, tania, _ = t
    reciente, antiguo = _contra_fecha(cli, owner, cta, tania)
    elegidas = [reciente, antiguo] if envio == "reciente_primero" else [antiguo, reciente]
    _, r = s._saldar(cli, tania, cta, "20.00", elegidas)
    assert r.status_code == 200, r.text
    assert [(c["entidad_id"], c["importe"], c["cerrada"]) for c in r.json()["cobradas"]] == [
        (str(antiguo), "12.00", True), (str(reciente), "8.00", False)]


def test_la_lectura_de_saldar_ofrece_el_orden_de_negocio(t):
    owner, _, cli, cta, tania, _ = t
    reciente, antiguo = _contra_fecha(cli, owner, cta, tania)
    a, b = _misma_fecha_menor_segundo(cli, owner, cta, tania)
    j = cli.get(f"/v1/terceros/{tania}/saldar", headers=h.AUTH).json()
    # 2026-10-03 antiguo; 2026-10-05 b (menor id) y a; 2026-10-09 reciente
    assert [p["entidad_id"] for p in j["posiciones"]] == [str(antiguo), str(b), str(a), str(reciente)], j


def test_pendiente_con_ofrece_el_mismo_orden_que_saldar(t):
    """R-T5-01: la lectura pendiente_con ofrece el mismo orden de negocio que Saldar (oraculo calculado a mano)."""
    owner, _, cli, cta, tania, _ = t
    reciente, antiguo = _contra_fecha(cli, owner, cta, tania)
    a, b = _misma_fecha_menor_segundo(cli, owner, cta, tania)
    esperado = [str(antiguo), str(b), str(a), str(reciente)]
    saldar = [p["entidad_id"] for p in cli.get(f"/v1/terceros/{tania}/saldar", headers=h.AUTH).json()["posiciones"]]
    assert saldar == esperado
    p = m.pendiente(cli, tania)
    assert p.status_code == 200, p.text
    derechos = [str(x["entidad_id"]) for x in p.json()["posiciones"] if x["tipo"] == "DERECHO_COBRO"]
    assert derechos == esperado, p.json()["posiciones"]
