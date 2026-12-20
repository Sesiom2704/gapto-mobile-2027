# ============================================================
# GAPTO MOBILE 2027
# Fichero: test_475_f06_1220_intereses_17ay_cuadro.py
# Ruta: tests/api/test_475_f06_1220_intereses_17ay_cuadro.py
# Descripcion: F06 1220 INTERESES · decision 17ay-a · «Intereses 12 m» desde el cuadro de amortizacion V3 (sin DDL).
#   Contrato: la frontera de seguimiento (04i, AJ-TAD2-02) NO se aplica a pagos legacy V3 de una financiacion con cuadro
#   que cubre la ventana; cada cuota del cuadro vencida en la ventana y anterior al seguimiento, con interes previsto > 0,
#   debe tener su pago (hecho de capital o de intereses con fecha_hecho = vencimiento): CONOCIDO si todas lo tienen,
#   PARCIAL con CUOTA_VENCIDA_SIN_PAGO_REGISTRADO si falta alguna (DESCONOCIDO si no hay ningun pago conocido), nunca un
#   0 inventado. Sin cuadro (o cuadro que no cubre el inicio de la ventana) rige la regla anterior.
#   Parte A (O-17AY-01..06): logica pura con ESTADO INYECTADO (mismo arnes que test_416/test_422).
#   Parte B (O-17AY-07..14): SQL real por HTTP con datos sinteticos (cuadro de 11 cuotas mensuales de 100 de interes y
#   400 de capital, las 9 primeras anteriores al seguimiento y las 2 ultimas posteriores; hechos legacy como los de RV3 P5 R02-Q1: GENERACION_DERECHO_OBLIGACION con DEUDA negativa y vinculo
#   AFECTA_A al efecto, y GASTO de intereses con vinculo RELACIONADO_CON de hecho). hoy 2026-10-10, ventana
#   (2025-10-10, 2026-10-10], seguimiento 2026-06-01.
#   Oraculos B: O-17AY-07 cuadro completo -> CONOCIDO 800,00 y cuotas_pagadas {9, 11} (una cuota sin interes cuenta);
#   O-17AY-08 una cuota sin pago -> PARCIAL con motivo, cuotas_pagadas {8, 11}; O-17AY-09 cuadro que no cubre el inicio de
#   la ventana -> DESCONOCIDO con HISTORIA_INCOMPLETA_EN_LA_VENTANA; O-17AY-10 sin cuadro -> sin cambio (DESCONOCIDO);
#   O-17AY-11 cuota solo de capital (interes previsto 0) cubierta, sin sumar intereses; O-17AY-12 prestamo nacido dentro
#   de la ventana: un cuadro que arranca despues del primer dia de la ventana SI cubre; O-17AY-13 una cuota anterior a la
#   ventana sin pago no degrada; O-17AY-14 un pago de origen 2027 anterior al seguimiento sigue fuera aunque haya cuadro.
# Version: 0.1.0 (F06 1220 INTERESES · 17ay-a)
# ============================================================
from __future__ import annotations

import uuid

import pytest

import vs01_api_helpers as h
from app.patrimonio.vistas import comun as c
from app.patrimonio.vistas import financiaciones as fin
from test_293_f06_01h_pago_cuota import LabPago
from test_374_f06_06_pat_vistas import _sql, hecho, prestamo
from test_416_f06_saud1_b3_f3_intereses_ventana import intereses

L = fin.LEGACY_V3
SEG = "2026-04-01"
MOTIVO = [fin.CUOTA_SIN_PAGO]


# ------------------------------------------------------------------ A. logica pura
def test_o_17ay_01_cuadro_completo_legacy_antes_del_seguimiento_cuenta_y_es_conocido(monkeypatch):
    """Seguimiento 2026-04-01, prestamo 2020, cuadro cubierto (0 cuotas sin pago). Pago legacy 2026-03-15 (99, anterior
    al seguimiento) y 2027 2026-05-05 (30,50): total 129,50 CONOCIDO, Mi parte 60 % = 77,70 CONOCIDO."""
    i = intereses(monkeypatch, pagos=[("2026-03-15", "99", L), ("2026-05-05", "30.50")], seguimiento=SEG,
                  inicio="2020-01-01", cuadro=0)
    assert (i["estado"], i["total"], i["pagos"], i["motivos"]) == (c.CONOCIDO, "129.50", 2, [])
    assert i["mi_parte"] == {"estado": c.CONOCIDO, "importe": "77.70", "motivos": []}


def test_o_17ay_02_cuota_vencida_sin_pago_es_parcial_con_su_motivo(monkeypatch):
    i = intereses(monkeypatch, pagos=[("2026-03-15", "99", L), ("2026-05-05", "30.50")], seguimiento=SEG,
                  inicio="2020-01-01", cuadro=1)
    assert (i["estado"], i["total"], i["pagos"], i["motivos"]) == (c.PARCIAL, "129.50", 2, MOTIVO)
    assert i["mi_parte"] == {"estado": c.PARCIAL, "importe": "77.70", "motivos": MOTIVO}


def test_o_17ay_03_cuota_sin_pago_y_ningun_pago_conocido_es_desconocido(monkeypatch):
    i = intereses(monkeypatch, pagos=[], seguimiento=SEG, inicio="2020-01-01", cuadro=2)
    assert (i["estado"], i["total"], i["mi_parte"], i["motivos"]) == (c.DESCONOCIDO, None, None, MOTIVO)


def test_o_17ay_04_cuadro_cubierto_sin_pagos_con_interes_es_cero_conocido(monkeypatch):
    """Cuadro completo y nada vencido con interes (deuda sin interes o ya cerrada): 0,00 CONOCIDO es un dato, no un hueco."""
    i = intereses(monkeypatch, pagos=[], seguimiento=SEG, inicio="2020-01-01", cuadro=0)
    assert (i["estado"], i["total"], i["pagos"], i["motivos"]) == (c.CONOCIDO, "0.00", 0, [])


def test_o_17ay_05_un_pago_2027_anterior_al_seguimiento_sigue_fuera_aunque_haya_cuadro(monkeypatch):
    """La frontera solo se levanta para el origen LEGACY_V3: un pago de origen 2027 anterior al seguimiento no cuenta."""
    i = intereses(monkeypatch, pagos=[("2026-03-15", "99"), ("2026-05-05", "30.50")], seguimiento=SEG,
                  inicio="2020-01-01", cuadro=0)
    assert (i["total"], i["pagos"]) == ("30.50", 1)


def test_o_17ay_06_sin_cuadro_o_seguimiento_desconocido_rige_la_regla_anterior(monkeypatch):
    sin = intereses(monkeypatch, pagos=[("2026-03-15", "99", L)], seguimiento=SEG, inicio="2020-01-01", cuadro=None)
    assert (sin["estado"], sin["total"], sin["motivos"]) == (c.DESCONOCIDO, None, [fin.FALTA_HISTORIA])
    desc = intereses(monkeypatch, pagos=[("2026-03-15", "99", L)], seguimiento=None, inicio="2020-01-01", cuadro=0)
    assert (desc["estado"], desc["motivos"]) == (c.DESCONOCIDO, [fin.SEGUIMIENTO_DESCONOCIDO])


# ------------------------------------------------------------------ B. SQL real
@pytest.fixture()
def lab():
    return LabPago()


def _cuota_fecha(k: int) -> str:
    """Cuota k (0..10): 2025-09-15 + k meses; la 0 queda fuera de la ventana (antes de 2025-10-11)."""
    total = 2025 * 12 + 8 + k
    return f"{total // 12}-{total % 12 + 1:02d}-15"


def _financiacion(lab, *, desde_cuota: int = 0, nombre: str, interes_cero: int | None = None, inicio: str = "2020-01-01"):
    """Prestamo legacy (seguimiento 2026-06-01, prestamo desde 2020, participacion 100 % propia desde 2025) con cuadro de
    cuotas k = desde_cuota..10; `interes_cero` = indice de una cuota sin interes (solo capital)."""
    fid = prestamo(lab.owner, [(lab.actor, 100)], apertura_="5000.00", desde="2026-06-01", nombre=nombre)
    sent = [("UPDATE gapto.financiaciones SET fecha_inicio = %s WHERE entidad_id = %s", (inicio, fid)),
            ("UPDATE gapto.entidad_participaciones SET vigente_desde = '2025-01-01' WHERE entidad_id = %s", (fid,))]
    for k in range(desde_cuota, 11):                   # 9 y 10: vencidas pero posteriores al seguimiento
        interes = "0.00" if k == interes_cero else "100.00"
        sent.append(("INSERT INTO gapto.financiacion_cuotas (id, financiacion_entidad_id, numero_cuota, fecha_vencimiento, "
                     "capital_previsto, interes_previsto, importe_total_previsto) VALUES (gen_random_uuid(), %s, %s, %s, "
                     "400.00, %s, %s)", (fid, k + 1, _cuota_fecha(k), interes, 400 + float(interes))))
    _sql(lab.owner, sent)
    return fid


def _pagar_legacy(lab, fid, k: int, *, interes: bool = True, capital: bool = True) -> None:
    fecha = _cuota_fecha(k)
    if capital:
        hecho(lab.owner, fecha, [{"tipo": "DEUDA", "importe": "-400.00", "atribucion": [(lab.actor, "-400.00")],
                                  "vinculos": [(fid, "AFECTA_A")]}], tipo="GENERACION_DERECHO_OBLIGACION")
    if interes:
        hecho(lab.owner, fecha, [{"tipo": "GASTO", "importe": "100.00", "atribucion": [(lab.actor, "100.00")]}],
              vinculos_hecho=[(fid, "RELACIONADO_CON")])


def _ficha(lab, fid) -> dict:
    r = lab.cli.get(f"/v1/financiaciones/{fid}", headers=h.AUTH)
    assert r.status_code == 200, r.text
    return r.json()


def test_o_17ay_07_cuadro_completo_pagado_es_conocido_y_cuenta_todas_las_cuotas(lab):
    """Cuotas 1..8 en la ventana (la 0 queda fuera), una de ellas (k=4) solo de capital: 7 cuotas con 100 de interes =
    700,00. Cuotas pagadas 9 de 11 (la cuota sin interes cuenta por su hecho de capital)."""
    fid = _financiacion(lab, nombre="Cuadro completo 17ay", interes_cero=4)
    for k in range(9):
        _pagar_legacy(lab, fid, k, interes=(k != 4))
    f = _ficha(lab, fid)
    i = f["intereses_12m"]
    assert (i["estado"], i["total"], i["pagos"], i["motivos"]) == (c.CONOCIDO, "700.00", 7, [])
    assert i["mi_parte"] == {"estado": c.CONOCIDO, "importe": "700.00", "motivos": []}
    assert f["cuotas_pagadas"] == {"pagadas": 9, "total": 11}


def test_o_17ay_08_una_cuota_sin_pago_es_parcial_y_no_se_inventa_el_cero(lab):
    fid = _financiacion(lab, nombre="Cuota sin pago 17ay")
    for k in range(9):
        if k != 5:
            _pagar_legacy(lab, fid, k)
    f = _ficha(lab, fid)
    i = f["intereses_12m"]
    assert (i["estado"], i["total"], i["pagos"], i["motivos"]) == (c.PARCIAL, "700.00", 7, MOTIVO)
    assert i["mi_parte"]["estado"] == c.PARCIAL and i["mi_parte"]["motivos"] == MOTIVO
    assert f["cuotas_pagadas"] == {"pagadas": 8, "total": 11}


def test_o_17ay_09_cuadro_que_no_cubre_el_inicio_de_la_ventana_no_levanta_la_frontera(lab):
    """Cuadro que arranca en la cuota 4 (2026-01-15) en un prestamo de 2020: faltan cuotas de la ventana -> historia
    incompleta; los pagos legacy anteriores al seguimiento siguen fuera y el resultado es DESCONOCIDO."""
    fid = _financiacion(lab, desde_cuota=4, nombre="Cuadro corto 17ay")
    for k in range(4, 9):
        _pagar_legacy(lab, fid, k)
    i = _ficha(lab, fid)["intereses_12m"]
    assert (i["estado"], i["total"], i["motivos"]) == (c.DESCONOCIDO, None, [fin.FALTA_HISTORIA])


def test_o_17ay_10_sin_cuadro_no_cambia(lab):
    fid = prestamo(lab.owner, [(lab.actor, 100)], apertura_="5000.00", desde="2026-06-01", nombre="Sin cuadro 17ay")
    _sql(lab.owner, [("UPDATE gapto.financiaciones SET fecha_inicio = '2020-01-01' WHERE entidad_id = %s", (fid,))])
    _pagar_legacy(lab, fid, 3)
    f = _ficha(lab, fid)
    assert (f["intereses_12m"]["estado"], f["intereses_12m"]["motivos"]) == (c.DESCONOCIDO, [fin.FALTA_HISTORIA])
    assert f["cuotas_pagadas"] == {"pagadas": 1, "total": None}


def test_o_17ay_11_cuota_solo_de_capital_cubre_la_cuota_y_no_suma_intereses(lab):
    """Una cuota con interes previsto > 0 que solo deja su hecho de capital se da por cubierta (el pago consta), y la
    cuota con interes 0 sin ningun hecho no cuenta como falta: ni suma ni degrada."""
    fid = _financiacion(lab, nombre="Capital solo 17ay", interes_cero=7)
    for k in range(9):
        if k == 7:
            continue                                   # interes previsto 0 y sin pago: no hay interes que perder
        _pagar_legacy(lab, fid, k, interes=(k != 2))   # k=2: solo capital
    i = _ficha(lab, fid)["intereses_12m"]
    assert (i["estado"], i["total"], i["pagos"]) == (c.CONOCIDO, "600.00", 6)


def test_o_17ay_12_prestamo_nacido_dentro_de_la_ventana_con_cuadro_corto_si_cubre(lab):
    """Prestamo con fecha_inicio 2026-01-01 (dentro de la ventana): su cuadro empieza en 2026-01-15, despues del primer
    dia de la ventana, y aun asi cubre toda su vida. Cuotas 4..8 pagadas: 500,00 CONOCIDO."""
    fid = _financiacion(lab, desde_cuota=4, nombre="Nacido en ventana 17ay", inicio="2026-01-01")
    for k in range(4, 9):
        _pagar_legacy(lab, fid, k)
    i = _ficha(lab, fid)["intereses_12m"]
    assert (i["estado"], i["total"], i["pagos"], i["motivos"]) == (c.CONOCIDO, "500.00", 5, [])


def test_o_17ay_13_cuota_anterior_a_la_ventana_sin_pago_no_degrada(lab):
    """La cuota 0 (2025-09-15, fuera de la ventana) queda sin pago: no es una falta de la ventana."""
    fid = _financiacion(lab, nombre="Cuota previa 17ay")
    for k in range(1, 9):
        _pagar_legacy(lab, fid, k)
    i = _ficha(lab, fid)["intereses_12m"]
    assert (i["estado"], i["total"], i["pagos"], i["motivos"]) == (c.CONOCIDO, "800.00", 8, [])


def test_o_17ay_14_pago_2027_anterior_al_seguimiento_sigue_fuera_aunque_haya_cuadro(lab):
    """Hipoteca 2027 (cuadro con previsiones) con la cuota 1 pagada el 2026-04-20; se declara un seguimiento posterior
    (2026-06-01) y un prestamo nacido en 2026-01-01 (su cuadro cubre la ventana): el pago es de origen 2027, la frontera
    sigue aplicandose y la cuota 2 (2026-05-20) vencida sin pago degrada. DESCONOCIDO, no los 333,33 del pago."""
    assert lab.pagar(1, lab.cuerpo()).status_code == 200
    _sql(lab.owner, [("UPDATE gapto.financiaciones SET fecha_inicio_seguimiento = '2026-06-01', fecha_inicio = '2026-01-01' "
                      "WHERE entidad_id = %s", (lab.f,))])
    i = _ficha(lab, lab.f)["intereses_12m"]
    assert (i["estado"], i["total"], i["motivos"]) == (c.DESCONOCIDO, None, MOTIVO)
