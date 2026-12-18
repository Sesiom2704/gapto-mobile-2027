# ============================================================
# GAPTO MOBILE 2027
# Fichero: test_357_f06_04a_m2r1_w5_complementaria.py
# Ruta: tests/api/test_357_f06_04a_m2r1_w5_complementaria.py
# Descripcion: F06-04a M2-R1 T2 (AJ-M2C-02 / D-M2-B7-01; decision 05c §3, opcion A): importe de la complementaria de
#   W5 cuando el antiguo ultimo medio mes esta CONGELADO (cobro parcial) y su importe pudo personalizarse en W1 (R-03).
#   Complementaria = renta mensual - importe de la prevision original congelada; si la original >= renta, NO hay
#   complementaria (ni de cero ni negativa) y la original se conserva. Casos: mitad exacta, personalizado por encima y
#   por debajo de la mitad, renta con centimo impar, original = renta, original > renta. En todos: la original (y toda
#   prevision preexistente) intacta, el tramo nuevo de renta completa y 0 realidad nueva ni impacto en liquidez.
# Version: 0.1.0 (F06-04a M2-R1, mandato be1f2f4e…; decision 05c)
# ============================================================

from __future__ import annotations

import decimal
import functools
import uuid

import pytest

import f06_02_03_helpers as c
import test_342_f06_04a_m2_b3_cobro as b3
import test_343_f06_04a_m2_b4_perdon as b4
import test_355_f06_04a_m2_w5_prorroga as w5t

D = decimal.Decimal
JUN, ENE = w5t.JUN, w5t.ENE


def escena_congelada(monkeypatch, renta: str, medio: str | None):
    """Contrato de renta `renta` hasta el 15-06-2027 con el ultimo medio mes `medio` (None = mitad propuesta por W1);
    enero y junio con cobro parcial (junio CONGELADO)."""
    if medio is not None:
        monkeypatch.setattr(b3.b1, "renta", functools.partial(b3.b1.renta, importe_medio_mes=medio))
    m = b3.M(fin="2027-06-15", importe=renta)
    monkeypatch.undo()
    cli = m.cliente("2027-05-02T10:00:00")
    b3.ok(m.cobrar(cli, m.prevision(ENE), m.comp, "100.00", "2027-01-10"))
    b3.ok(m.cobrar(cli, m.prevision(JUN), m.comp, "100.00", "2027-05-02"))      # junio CONGELADO
    return m, cli


@pytest.mark.parametrize("renta, medio, original, falta", [
    ("380.00", None, "190.00", "190.00"),          # mitad exacta (coincide con R-18)
    ("380.00", "200.00", "200.00", "180.00"),      # personalizado POR ENCIMA de la mitad (ejemplo de 05c: 380 - 200)
    ("380.00", "150.00", "150.00", "230.00"),      # personalizado POR DEBAJO de la mitad
    ("561.01", "280.50", "280.50", "280.51"),      # renta con centimo impar: la resta es exacta
    ("380.00", "380.00", "380.00", None),          # original = renta: sin complementaria
    ("380.00", "400.00", "400.00", None),          # original > renta: sin complementaria (ni negativa)
])
def test_complementaria_es_lo_que_falta_para_la_renta(monkeypatch, renta, medio, original, falta):
    m, cli = escena_congelada(monkeypatch, renta, medio)
    antes = w5t.foto(m)
    objetivo = m.prevision(JUN)
    assert antes[objetivo][1:4] == ("ABIERTA", False, original)                 # original congelada con su importe
    excepcion0 = w5t.excepcion(m, JUN)
    fin0 = b4.financieras(m)
    r = w5t.prorrogar(cli, m, intencion=uuid.uuid4())                            # nueva fecha fin 30-06-2028
    assert r.status_code == 200, r.text
    cuerpo = r.json()
    assert cuerpo["rama"] == "CONGELADO"
    despues = w5t.foto(m)
    assert {i: despues[i] for i in antes} == antes                               # la original (y todo) intacta
    assert w5t.excepcion(m, JUN) == excepcion0
    nuevas = {i: v for i, v in despues.items() if i not in antes}
    if falta is None:
        assert cuerpo["complementaria"] is None
        assert [v for v in nuevas.values() if v[0] == JUN] == []                 # ni de cero ni negativa
    else:
        comp = uuid.UUID(cuerpo["complementaria"])
        assert despues[comp][:4] == (JUN, "ABIERTA", False, falta)
        assert [i for i, v in nuevas.items() if v[0] == JUN] == [comp]
        assert D(original) + D(falta) == D(renta)                                # el mes suma la renta pactada
    tramo = sorted(v[:4] for i, v in nuevas.items() if v[0] != JUN)
    assert tramo == [(f, "ABIERTA", True, renta) for f in w5t.TRAMO]
    assert b4.financieras(m) == fin0                                             # 0 realidad nueva ni liquidez
