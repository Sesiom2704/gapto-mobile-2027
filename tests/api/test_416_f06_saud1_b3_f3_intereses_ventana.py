# ============================================================
# GAPTO MOBILE 2027
# Fichero: test_416_f06_saud1_b3_f3_intereses_ventana.py
# Ruta: tests/api/test_416_f06_saud1_b3_f3_intereses_ventana.py
# Descripcion: S-AUD-1 · cierre por delta · adenda 1 (decision 14b-4) · hueco B3-0912L-A3-14. Contrato tanda A v0.2.2
#   §A3.2 bis L-FIN: «Intereses 12 m = Σ del interes de las cuotas REALMENTE PAGADAS cuya fecha de pago cae en
#   (hoy_owner − 12 meses, hoy_owner]». Extremos: el pago en hoy−12m queda FUERA y el pago en hoy DENTRO; el dia
#   siguiente a hoy−12m dentro; el futuro fuera. Tambien fin de mes (hoy 29-02 bisiesto: hoy−12m = 28-02).
#   ESTADO INYECTADO (declarado, como los estados inyectados de test_374): `intereses_12m` se ejecuta con una sesion
#   minima que devuelve la fila de la financiacion, y con `pagos_de_intereses` y `participaciones` sustituidos por
#   listas fijas. Lo que se prueba es la ventana y la suma (logica pura de `intereses_12m`), no el SQL de pagos (que
#   cubre test_374::test_l_fin_intereses_12m_pagados_frente_al_plan por HTTP). Valores calculados a mano.
#   Helpers reutilizados por test_422.
# Version: 0.1.0 (F06 S-AUD-1 cierre · adenda 1 · 14b-4 · B3-0912L-A3-14)
# Version: 0.1.1 (14b-4, antes de la tirada de evidencia): import de vs01_api_helpers (backend/ en sys.path) antes de app.
# Version: 0.2.0 (F06 1220 INTERESES · 17ay-a): `pagos_de_intereses` devuelve 4 campos (origen) y `intereses_12m` consulta
#   `cuadro_legacy`: el helper acepta pagos (fecha, interes[, origen]) y `cuadro` (None = sin cuadro util: comportamiento
#   anterior; N = cuotas vencidas sin pago registrado). Los casos de test_416/test_422 no cambian de resultado.
# ============================================================
from __future__ import annotations

import datetime as dt
import uuid
from decimal import Decimal

import vs01_api_helpers  # noqa: F401  (anade backend/ al sys.path, como en test_374)
from app.patrimonio.vistas import comun as c
from app.patrimonio.vistas import financiaciones as fin

HOY = dt.date(2026, 10, 10)
YO = uuid.UUID("00000000-0000-0000-0000-0000000000a1")
FID = uuid.UUID("00000000-0000-0000-0000-0000000000f1")
D = dt.date.fromisoformat


class SesionFila:
    """Sesion minima: `uno` devuelve (fecha_inicio_seguimiento, fecha_inicio, moneda) de la financiacion."""

    def __init__(self, seguimiento, inicio, moneda: str = "EUR"):
        self.fila = (seguimiento, inicio, moneda)

    def uno(self, sql, params=()):
        assert "FROM gapto.financiaciones" in sql
        return self.fila


def intereses(monkeypatch, *, pagos: list[tuple], seguimiento="2025-01-01", inicio="2025-01-01",
              participaciones=(("2020-01-01", "60"),), hoy: dt.date = HOY, moneda: str = "EUR", cuadro=None) -> dict:
    lista = [(D(p[0]), Decimal(p[1]), uuid.uuid4(), p[2] if len(p) > 2 else fin.ORIGEN_2027) for p in pagos]
    parts = [(YO, Decimal(p), D(desde), None) for desde, p in participaciones]
    monkeypatch.setattr(fin, "pagos_de_intereses", lambda s, fid: lista)
    monkeypatch.setattr(fin, "cuadro_legacy", lambda *a, **k: cuadro)
    monkeypatch.setattr(c, "participaciones", lambda s, t, col, ids: {ids[0]: parts})
    return fin.intereses_12m(SesionFila(seguimiento and D(seguimiento), inicio and D(inicio), moneda), FID, hoy, YO)


def test_extremos_de_la_ventana(monkeypatch):
    """hoy 2026-10-10 -> ventana (2025-10-10, 2026-10-10]. Pagos: 2025-09-30 5.000 (fuera), 2025-10-10 100 (extremo
    abierto: fuera), 2025-10-11 10 (dentro), 2026-10-10 1 (extremo cerrado: dentro), 2026-10-11 1.000 (futuro:
    fuera). Total 11,00 en 2 pagos; Mi parte 60 % = 6,60."""
    i = intereses(monkeypatch, pagos=[("2025-09-30", "5000"), ("2025-10-10", "100"), ("2025-10-11", "10"),
                                      ("2026-10-10", "1"), ("2026-10-11", "1000")])
    assert (i["estado"], i["total"], i["pagos"], i["motivos"]) == (c.CONOCIDO, "11.00", 2, [])
    assert i["ventana"] == ["2025-10-11", "2026-10-10"]
    assert i["mi_parte"] == {"estado": c.CONOCIDO, "importe": "6.60", "motivos": []}


def test_fin_de_mes_bisiesto(monkeypatch):
    """hoy 2028-02-29 -> hoy−12m = 2027-02-28 (no existe el 29). Pago 2027-02-28 20 fuera; 2027-03-01 7 dentro;
    2028-02-29 3 dentro. Total 10,00."""
    i = intereses(monkeypatch, pagos=[("2027-02-28", "20"), ("2027-03-01", "7"), ("2028-02-29", "3")],
                  hoy=dt.date(2028, 2, 29))
    assert (i["estado"], i["total"], i["pagos"]) == (c.CONOCIDO, "10.00", 2)
    assert i["ventana"] == ["2027-03-01", "2028-02-29"]
