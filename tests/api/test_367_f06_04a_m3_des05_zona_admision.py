# ============================================================
# GAPTO MOBILE 2027
# Fichero: test_367_f06_04a_m3_des05_zona_admision.py
# Ruta: tests/api/test_367_f06_04a_m3_des05_zona_admision.py
# Descripcion: F06-04a M3 subsanacion P3 (mandato 997f5115…, decision 09b-1; DES-M3-05, AJ-CU3-07): campo ADITIVO
#   `zona_propietario` de L-REN-03. Cliente HTTP real como gapto_runtime con RLS.
#   - presente en todas las ramas de la admision (admisible y con motivo) y igual a gapto.usuarios.timezone;
#   - es la MISMA zona con la que se calcula dia_funcional (cambio de zona del usuario -> cambia el dia en el cruce);
#   - owner y RLS sin cambios: cada tenant ve su zona; lo ajeno sigue siendo 404 indistinguible, sin la clave;
#   - la lectura no modifica el estado; el resto de campos y la semantica de dia_funcional no cambian (test_366 intacto).
# Version: 0.1.0 (F06-04a M3 subsanacion P3, mandato 997f5115…)
# ============================================================

from __future__ import annotations

import uuid

import f06_02_03_helpers as c
import test_342_f06_04a_m2_b3_cobro as b3
import test_366_f06_04a_m3_lecturas_rentas as t366
import vs01_api_helpers as h
from test_366_f06_04a_m3_lecturas_rentas import DIC, ENE, admision, ok

CRUCE = "2027-01-03T03:00:00"          # UTC: Madrid ya es 03-01 (04:00); Nueva York sigue en 02-01 (22:00)


def _zona(owner: uuid.UUID, nombre: str) -> None:
    h.como_owner(owner, "UPDATE gapto.usuarios SET timezone=%s WHERE id=%s", (nombre, owner))


def test_zona_presente_y_es_la_del_usuario():
    m, cli = t366._con_cobro_previo()
    zona_bd = c.uno(m.owner, "SELECT timezone FROM gapto.usuarios WHERE id = %s", (m.owner,))
    a = t366.leer_sin_cambios(cli, f"/v1/previsiones/{m.prevision(ENE)}/cobro-renta/admision")
    assert a["zona_propietario"] == (zona_bd or "Europe/Madrid")
    assert a["admisible"] is True and a["dia_funcional"] == "2027-01-02"
    cerrada = ok(admision(cli, m.prevision(DIC)))                 # rama con motivo: tambien lleva la zona
    assert cerrada["motivo"] == "NO_ABIERTA" and cerrada["zona_propietario"] == a["zona_propietario"]


def test_zona_es_la_que_fija_el_dia_funcional():
    m, _ = t366._con_cobro_previo()
    pid = m.prevision(ENE)
    _zona(m.owner, "Europe/Madrid")
    madrid = ok(admision(m.cliente(CRUCE), pid))
    _zona(m.owner, "America/New_York")
    ny = ok(admision(m.cliente(CRUCE), pid))
    assert (madrid["zona_propietario"], madrid["dia_funcional"]) == ("Europe/Madrid", "2027-01-03")
    assert (ny["zona_propietario"], ny["dia_funcional"]) == ("America/New_York", "2027-01-02")
    assert ny["propuesta"]["fecha"] == ny["dia_funcional"]       # la propuesta sigue naciendo con el dia funcional


def test_owner_y_rls_sin_cambios():
    m, cli = t366._con_cobro_previo()
    otro = b3.M()
    _zona(m.owner, "Europe/Madrid")
    _zona(otro.owner, "Asia/Tokyo")
    assert ok(admision(cli, m.prevision(ENE)))["zona_propietario"] == "Europe/Madrid"
    assert ok(admision(otro.cliente("2027-01-02T10:00:00"), otro.prevision(DIC)))["zona_propietario"] == "Asia/Tokyo"
    ajena = admision(cli, otro.prevision(DIC))
    inexistente = admision(cli, uuid.uuid4())
    assert ajena.status_code == inexistente.status_code == 404 and ajena.json() == inexistente.json()
    assert "zona_propietario" not in ajena.text
