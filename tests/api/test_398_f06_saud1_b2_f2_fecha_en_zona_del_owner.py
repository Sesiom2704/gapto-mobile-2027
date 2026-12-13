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
# Version: 0.3.0 (S-AUD-1 F2 · B2 · S-F2-B2-03, decision 13q-4 y respuesta de la orquestacion en 13r): CAMBIO POR
#   DECISION. Una fecha con hora o zona ya no se normaliza a la zona del owner: es 422 FECHA_NO_VALIDA sin efectos.
#   Los tres casos que enviaban un instante con zona (replay en la misma fecha civil, 409 en otro dia, fecha civil
#   del movimiento) pasan a exigir 422 sin efectos (oraculos de M-F2-FECHA-REINTRODUCE-NORMALIZACION). Se anade una
#   prueba INFORMATIVA (no oraculo de gate: no afirma nada) de la representacion basica 20261015 frente a 2026-10-15
#   (DUDA-FECHA-BASICA); escribe su resultado en GAPTO_SAUD1_B2_INFO si esta definida.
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


@pytest.mark.parametrize("instante", [
    "2026-10-14T23:30:00-05:00",      # antes: en Europe/Madrid cae en la fecha sellada (replay 200)
    "2026-10-15T23:30:00-05:00",      # antes: en Europe/Madrid cae en otro dia (409)
])
def test_instante_con_zona_en_el_replay_es_422_sin_efectos(t, instante):
    """13q-4: con hora o zona -> 422 FECHA_NO_VALIDA, tambien como replay de una intencion ya sellada."""
    owner, cli, cta, tania = t
    assert _zona_owner(owner) == "Europe/Madrid"
    a = _derecho(cli, owner, cta, tania, "10.00", "2026-10-03")
    i = uuid.uuid4()
    r = cli.post(f"/v1/terceros/{tania}/saldar", json=_cuerpo(cta, "2026-10-15", [a], i), headers=h.AUTH)
    assert r.status_code == 200 and r.json()["idempotente"] is False, r.text
    antes = m.huella(owner)
    r2 = cli.post(f"/v1/terceros/{tania}/saldar", json=_cuerpo(cta, instante, [a], i), headers=h.AUTH)
    assert (r2.status_code, r2.json().get("codigo"), r2.json().get("reintentable")) == (422, "FECHA_NO_VALIDA", False), r2.text
    assert m.huella(owner) == antes


def test_instante_con_zona_en_un_cobro_nuevo_es_422_sin_movimiento(t):
    """13q-4: un cobro nuevo con hora y zona no registra movimiento (antes: fecha civil del owner, 2026-10-15)."""
    owner, cli, cta, tania = t
    a = _derecho(cli, owner, cta, tania, "10.00", "2026-10-03")
    antes = m.huella(owner)
    r = cli.post(f"/v1/terceros/{tania}/saldar", json=_cuerpo(cta, "2026-10-14T23:30:00-05:00", [a], uuid.uuid4()),
                 headers=h.AUTH)
    assert (r.status_code, r.json().get("codigo"), r.json().get("reintentable")) == (422, "FECHA_NO_VALIDA", False), r.text
    assert m.huella(owner) == antes


def test_informativo_fecha_basica_frente_a_extendida(t):
    """INFORMATIVA (DUDA-FECHA-BASICA; no es oraculo de gate, no afirma nada): registra si 20261015 y 2026-10-15
    dan la misma huella sellada y el mismo replay."""
    import json
    import os

    owner, cli, cta, tania = t
    a = _derecho(cli, owner, cta, tania, "10.00", "2026-10-03")
    i = uuid.uuid4()
    r1 = cli.post(f"/v1/terceros/{tania}/saldar", json=_cuerpo(cta, "2026-10-15", [a], i), headers=h.AUTH)
    antes = m.huella(owner)
    r2 = cli.post(f"/v1/terceros/{tania}/saldar", json=_cuerpo(cta, "20261015", [a], i), headers=h.AUTH)
    import dataclasses
    from app.saldar import reparto as rp
    huellas = []
    for f in ("2026-10-15", "20261015"):
        pet = rp.validar(_cuerpo(cta, f, [a], i))
        huellas.append(dataclasses.replace(pet, fecha=rp.normalizar_fecha(pet.fecha)).huella(tania))
    info = {"extendida": [r1.status_code, r1.json().get("idempotente"), r1.json().get("codigo")],
            "basica": [r2.status_code, r2.json().get("idempotente"), r2.json().get("codigo")],
            "huella_bd_igual_tras_basica": m.huella(owner) == antes,
            "huella_comando_igual": huellas[0] == huellas[1], "fechas_en_huella": [x["fecha"] for x in huellas]}
    print("DUDA-FECHA-BASICA", json.dumps(info, ensure_ascii=False))
    ruta = os.environ.get("GAPTO_SAUD1_B2_INFO")
    if ruta:
        with open(ruta, "a", encoding="utf-8") as f:
            f.write(json.dumps(info, ensure_ascii=False) + "\n")


@pytest.mark.parametrize("fecha", ["2026-13-45", "15/10/2026", "ayer", "", None, 20261015])
def test_fecha_mal_formada_es_422_fecha_no_valida_sin_efectos(t, fecha):
    owner, cli, cta, tania = t
    a = _derecho(cli, owner, cta, tania, "10.00", "2026-10-03")
    antes = m.huella(owner)
    r = cli.post(f"/v1/terceros/{tania}/saldar", json=_cuerpo(cta, fecha, [a], uuid.uuid4()), headers=h.AUTH)
    assert (r.status_code, r.json().get("codigo"), r.json().get("reintentable")) == (422, "FECHA_NO_VALIDA", False), r.text
    assert m.huella(owner) == antes
