# ============================================================
# GAPTO MOBILE 2027
# Fichero: test_422_f06_saud1_b3_f3_intereses_parcial.py
# Ruta: tests/api/test_422_f06_saud1_b3_f3_intereses_parcial.py
# Descripcion: S-AUD-1 · cierre por delta · adenda 1 (decision 14b-4) · hueco B3-CTR-22. Contrato tanda A v0.2.2
#   §A3.2 bis L-FIN (AJ-TAD2-02): «si falta historia dentro de la ventana o la atribucion, C-03 con su causa: PARCIAL
#   si existe un subtotal conocido; DESCONOCIDO si no hay base suficiente. No se construye un 0». Cubre la rama
#   PARCIAL con subtotal conocido (sin test hasta ahora), DESCONOCIDO sin base (historia y seguimiento desconocido) y
#   la atribucion incompleta en Mi parte (PARCIAL con lo conocido / DESCONOCIDO sin ninguna participacion).
#   ESTADO INYECTADO (declarado): mismo arnes que test_416 (`intereses_12m` con sesion minima y pagos y participaciones
#   fijos). hoy 2026-10-10, ventana (2025-10-10, 2026-10-10]. Valores calculados a mano.
# Version: 0.1.0 (F06 S-AUD-1 cierre · adenda 1 · 14b-4 · B3-CTR-22)
# Version: 0.1.1 (14b-4, antes de la tirada de evidencia): import de vs01_api_helpers (backend/ en sys.path) antes de app.
# ============================================================
from __future__ import annotations

import vs01_api_helpers  # noqa: F401  (anade backend/ al sys.path, como en test_374)
from app.patrimonio.vistas import comun as c
from app.patrimonio.vistas import financiaciones as fin
from test_416_f06_saud1_b3_f3_intereses_ventana import intereses

HISTORIA = [fin.FALTA_HISTORIA]
PAGOS = [("2026-03-15", "99"), ("2026-05-05", "30.50"), ("2026-08-05", "20.25")]


def test_historia_incompleta_con_subtotal_conocido_es_parcial(monkeypatch):
    """Seguimiento 2026-04-01 (posterior al inicio de la ventana, prestamo de 2020): el pago de 2026-03-15 es anterior
    al seguimiento y no cuenta. Subtotal conocido 30,50 + 20,25 = 50,75 PARCIAL con su causa; Mi parte 60 % = 30,45
    PARCIAL. Nunca CONOCIDO ni DESCONOCIDO."""
    i = intereses(monkeypatch, pagos=PAGOS, seguimiento="2026-04-01", inicio="2020-01-01")
    assert (i["estado"], i["total"], i["pagos"], i["motivos"]) == (c.PARCIAL, "50.75", 2, HISTORIA)
    assert i["mi_parte"] == {"estado": c.PARCIAL, "importe": "30.45", "motivos": HISTORIA}


def test_historia_incompleta_sin_pagos_es_desconocido(monkeypatch):
    i = intereses(monkeypatch, pagos=[("2026-03-15", "99")], seguimiento="2026-04-01", inicio="2020-01-01")
    assert (i["estado"], i["total"], i["mi_parte"], i["motivos"]) == (c.DESCONOCIDO, None, None, HISTORIA)


def test_seguimiento_desconocido_es_desconocido_aunque_haya_pagos(monkeypatch):
    i = intereses(monkeypatch, pagos=PAGOS, seguimiento=None, inicio="2020-01-01")
    assert (i["estado"], i["total"], i["motivos"]) == (c.DESCONOCIDO, None, [fin.SEGUIMIENTO_DESCONOCIDO])


def test_atribucion_incompleta_mi_parte_parcial_con_lo_conocido(monkeypatch):
    """Historia completa. Participacion propia 60 % solo desde 2026-06-01: el pago de 2026-05-05 (30,50) no tiene
    participacion a su fecha (ni el de 2026-03-15, 99); el de 2026-08-05 (20,25) si -> Mi parte 60 % de 20,25 =
    12,15 PARCIAL (PARTICIPACION_DESCONOCIDA). Total 99 + 30,50 + 20,25 = 149,75 CONOCIDO en 3 pagos."""
    i = intereses(monkeypatch, pagos=PAGOS, participaciones=(("2026-06-01", "60"),))
    assert (i["estado"], i["total"], i["pagos"]) == (c.CONOCIDO, "149.75", 3)
    assert i["mi_parte"] == {"estado": c.PARCIAL, "importe": "12.15", "motivos": [c.PARTICIPACION_DESCONOCIDA]}


def test_sin_ninguna_participacion_mi_parte_desconocido(monkeypatch):
    i = intereses(monkeypatch, pagos=PAGOS, participaciones=())
    assert (i["estado"], i["total"]) == (c.CONOCIDO, "149.75")
    assert i["mi_parte"] == {"estado": c.DESCONOCIDO, "importe": None, "motivos": [c.PARTICIPACION_DESCONOCIDA]}
