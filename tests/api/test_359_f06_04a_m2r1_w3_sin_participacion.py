# ============================================================
# GAPTO MOBILE 2027
# Fichero: test_359_f06_04a_m2r1_w3_sin_participacion.py
# Ruta: tests/api/test_359_f06_04a_m2r1_w3_sin_participacion.py
# Descripcion: F06-04a M2-R1 T6 (AJ-M2C-06, DICTAMEN_CIERRE_F06-04a_M2 P5.7 B3-06; decision 05c §4): W3 (cobro en una
#   cuenta solo mia) sobre una vivienda DE_OTROS (participacion propia del 0 % en el periodo de la renta) queda fuera
#   de 04a: rechazo tipado COBRO_SIN_PARTICIPACION_PROPIA (409) sin ninguna escritura (huella completa del schema
#   intacta). Control: con la vivienda compartida al 50 %, el mismo cobro en la cuenta solo mia sigue funcionando
#   (1 hecho, ingreso propio 50 % y una obligacion por la parte del cotitular).
# Version: 0.1.0 (F06-04a M2-R1, mandato be1f2f4e…; decision 05c)
# ============================================================

from __future__ import annotations

import datetime as dt
import decimal

import f06_02_03_helpers as c
import test_342_f06_04a_m2_b3_cobro as b3
import test_343_f06_04a_m2_b4_perdon as b4
import test_352_f06_04a_m2_b8_terminacion as b8

D = decimal.Decimal
ENE = dt.date(2027, 1, 1)
MENSAJE = ("No eres propietario de esta vivienda en el periodo de esta renta, así que no se puede registrar su cobro. "
           "No se ha guardado nada.")


class MDeOtros(b3.M):
    """La escena de B3 con la vivienda DE_OTROS (Simon al 100 %) cuando «yo» no figura en las partes."""

    def _tit(self, partes, desde):
        if "yo" not in {n for n, _ in partes}:
            return {"modo": "DE_OTROS", "desde": desde, "partes": [b3.b.de(self.terceros[n], p) for n, p in partes]}
        return super()._tit(partes, desde)


def test_w3_vivienda_de_otros_rechazo_tipado_sin_escrituras():
    m = MDeOtros(partes=(("Simon", "100"),), cuenta_comp=())
    cli = m.cliente("2027-01-05T10:00:00")
    antes, fin0 = c.huella(), b4.financieras(m)
    r = m.cobrar(cli, m.prevision(ENE), m.mia, "380.00", "2027-01-05", obligaciones=(("Simon", "380.00"),))
    b8.rechazo(r, "COBRO_SIN_PARTICIPACION_PROPIA")
    assert r.status_code == 409 and r.json()["mensaje"] == MENSAJE, r.text
    assert c.huella() == antes and b4.financieras(m) == fin0                     # ninguna escritura
    # sin declarar obligaciones tambien se rechaza por lo mismo (no se infiere nada)
    b8.rechazo(m.cobrar(cli, m.prevision(ENE), m.mia, "380.00", "2027-01-05"), "COBRO_SIN_PARTICIPACION_PROPIA")
    assert c.huella() == antes


def test_control_vivienda_compartida_al_50_sigue_funcionando():
    m = b3.M()                                                                   # yo 50 % y Simon 50 %
    cli = m.cliente("2027-01-05T10:00:00")
    fin0 = b4.financieras(m)
    r = m.cobrar(cli, m.prevision(ENE), m.mia, "380.00", "2027-01-05", obligaciones=(("Simon", "190.00"),))
    cuerpo = b3.ok(r)
    assert cuerpo["modo"] == "W3", cuerpo
    assert b4.financieras(m)["hechos_financieros"] == fin0["hechos_financieros"] + 1
    assert b4.financieras(m)["derechos_obligaciones_financieras"] == fin0["derechos_obligaciones_financieras"] + 1
