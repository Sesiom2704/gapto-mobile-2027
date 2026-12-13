# ============================================================
# GAPTO MOBILE 2027
# Fichero: test_398_f06_saud1_b2_f2_fecha_en_zona_del_owner.py
# Ruta: tests/api/test_398_f06_saud1_b2_f2_fecha_en_zona_del_owner.py
# Descripcion: S-AUD-1 fase 2 · B2 (A2 Saldar) · H-01 (AJ-C33-07): normalizacion temporal de la fecha del cobro en la
#   ZONA DEL OWNER (comun.fecha_funcional: la misma politica que «hoy», F05-D032 C6). Complementa test_393 (que no
#   discrimina la zona: 10:00+02:00 cae el mismo dia en cualquier conversion). Oraculo del mutante M-F2-FECHA-ZONA de
#   scripts/mutantes/f06_saud1_b2_saldar.py.
#   - Un instante con zona que en Europe/Madrid cae en la fecha sellada es la misma intencion (replay 200).
#   - Un instante con zona que en Europe/Madrid cae en OTRO dia es otra intencion (409), aunque su fecha local sea
#     la sellada.
#   - El movimiento se registra con la fecha civil del owner.
#   Datos sinteticos; base desechable (GAPTO_TEST_DATABASE_URL). Helpers propios, como test_393.
# Version: 0.1.0 (S-AUD-1 F2 · B2 · H-01)
# Version: 0.2.0 (S-AUD-1 F2 · B2 · S-B2-02, decision 13q-4): una fecha que no es ISO 8601 da 422 FECHA_NO_VALIDA, sin
#   efectos y sin pasar por el writer (oraculo de M-F2-FECHA-VALIDACION y M-F2-FECHA-CODIGO).
# ============================================================
from __future__ import annotations

import decimal
import uuid

import pytest

import f05_06_m3_helpers as m
import f05_05_helpers as x
import vs01_api_helpers as h

D = decimal.Decimal
HOY = "2026-10-20"


@pytest.fixture()
def t():
    owner, actor = h.crear_tenant()
    cta = h.crear_cuenta(owner, [(actor, 100)], tipo="CORRIENTE")
    cli = h.cliente(owner, reloj=x.reloj(f"{HOY}T12:00:00"), saldar_a2=True)
    tania = m.persona(cli, "Tania")
    return owner, cli, cta, tania


def _derecho(cli, owner, cuenta, tercero, importe: str, fecha: str) -> uuid.UUID:
    c = m.cuerpo(f"{D(importe) * 2:.2f}", pagado_por=m.con_cuenta(cuenta), fecha=fecha, nota="Gasto",
                 reparto=m.repartir(importe, (tercero, importe, "SI")))
    r = m.registrar(cli, c)
    assert r.status_code == 200, r.text
    return m.entidad_de_posicion(owner, uuid.UUID(c["intencion_id"]))


def _cuerpo(cuenta, fecha, elegidas, intencion_id) -> dict:
    return {"intencion_id": str(intencion_id), "modo": "MANUAL", "importe": "5.00", "cuenta_id": str(cuenta),
            "fecha": fecha, "posiciones_elegidas": [str(e) for e in elegidas]}


def _zona_owner(owner) -> str:
    return m.uno(owner, "SELECT timezone FROM gapto.usuarios WHERE id = %s", (owner,))[0]


def test_instante_que_en_la_zona_del_owner_cae_en_la_fecha_sellada_es_replay(t):
    owner, cli, cta, tania = t
    assert _zona_owner(owner) == "Europe/Madrid"
    a = _derecho(cli, owner, cta, tania, "10.00", "2026-10-03")
    i = uuid.uuid4()
    r = cli.post(f"/v1/terceros/{tania}/saldar", json=_cuerpo(cta, "2026-10-15", [a], i), headers=h.AUTH)
    assert r.status_code == 200 and r.json()["idempotente"] is False, r.text
    antes = m.huella(owner)
    # 2026-10-14T23:30-05:00 = 2026-10-15T06:30 en Europe/Madrid: misma fecha civil del owner
    r2 = cli.post(f"/v1/terceros/{tania}/saldar", json=_cuerpo(cta, "2026-10-14T23:30:00-05:00", [a], i),
                  headers=h.AUTH)
    assert r2.status_code == 200 and r2.json()["idempotente"] is True, r2.text
    assert m.huella(owner) == antes


def test_instante_que_en_la_zona_del_owner_cae_en_otro_dia_es_409(t):
    owner, cli, cta, tania = t
    a = _derecho(cli, owner, cta, tania, "10.00", "2026-10-03")
    i = uuid.uuid4()
    r = cli.post(f"/v1/terceros/{tania}/saldar", json=_cuerpo(cta, "2026-10-15", [a], i), headers=h.AUTH)
    assert r.status_code == 200, r.text
    antes = m.huella(owner)
    # 2026-10-15T23:30-05:00 = 2026-10-16T06:30 en Europe/Madrid: otra fecha civil del owner
    r2 = cli.post(f"/v1/terceros/{tania}/saldar", json=_cuerpo(cta, "2026-10-15T23:30:00-05:00", [a], i),
                  headers=h.AUTH)
    assert (r2.status_code, r2.json().get("codigo")) == (409, "IDENTIDAD_REUTILIZADA_CON_OTRA_INTENCION"), r2.text
    assert m.huella(owner) == antes


def test_el_movimiento_lleva_la_fecha_civil_del_owner(t):
    owner, cli, cta, tania = t
    a = _derecho(cli, owner, cta, tania, "10.00", "2026-10-03")
    r = cli.post(f"/v1/terceros/{tania}/saldar", json=_cuerpo(cta, "2026-10-14T23:30:00-05:00", [a], uuid.uuid4()),
                 headers=h.AUTH)
    assert r.status_code == 200, r.text
    fecha = m.uno(owner, "SELECT fecha_movimiento::text FROM gapto.movimientos_tesoreria WHERE id = %s",
                  (uuid.UUID(r.json()["movimiento_id"]),))[0]
    assert fecha == "2026-10-15"


@pytest.mark.parametrize("fecha", ["2026-13-45", "15/10/2026", "ayer", "", None, 20261015])
def test_fecha_mal_formada_es_422_fecha_no_valida_sin_efectos(t, fecha):
    owner, cli, cta, tania = t
    a = _derecho(cli, owner, cta, tania, "10.00", "2026-10-03")
    antes = m.huella(owner)
    r = cli.post(f"/v1/terceros/{tania}/saldar", json=_cuerpo(cta, fecha, [a], uuid.uuid4()), headers=h.AUTH)
    assert (r.status_code, r.json().get("codigo"), r.json().get("reintentable")) == (422, "FECHA_NO_VALIDA", False), r.text
    assert m.huella(owner) == antes
