# ============================================================
# GAPTO MOBILE 2027
# Fichero: test_415_f06_saud1_b3_f3_ocupacion_union.py
# Ruta: tests/api/test_415_f06_saud1_b3_f3_ocupacion_union.py
# Descripcion: S-AUD-1 · cierre por delta · adenda 1 (decision 14b-4) · hueco B3-0912L-A3-12. Contrato tanda A v0.2.2
#   §A3.2 bis L-PAT-C: «la ocupacion es la UNION de intervalos de los contratos por unidad o habitacion, sin duplicar
#   dias por contratos solapados (ROT-TAD-09)». Calculo puro (`ocupacion.calcular`), valores calculados a mano en
#   septiembre de 2026 (30 dias), reloj de test_374 (hoy 2026-10-10). Complementa test_374::test_l_pat_c_rot_tad_09_*
#   (dos contratos solapados de vivienda) con tres casos: tres contratos con solape parcial y hueco, solape dentro de
#   una misma habitacion y contratos contiguos (sin solape).
# Version: 0.1.0 (F06 S-AUD-1 cierre · adenda 1 · 14b-4 · B3-0912L-A3-12)
# Version: 0.1.1 (14b-4, antes de la tirada de evidencia): import de vs01_api_helpers (backend/ en sys.path) antes de app.
# ============================================================
from __future__ import annotations

import datetime as dt

import vs01_api_helpers  # noqa: F401  (anade backend/ al sys.path, como en test_374)
from app.patrimonio.vistas import comun as c
from app.patrimonio.vistas import ocupacion as oc

HOY = dt.date(2026, 10, 10)
SEPTIEMBRE = oc._dias(dt.date(2026, 9, 1), dt.date(2026, 10, 1))


def _k(ini: str, real: str, tipo: str = "ALQUILER_VIVIENDA", hab: int | None = None) -> dict:
    return {"tipo_contrato": tipo, "habitacion": hab, "estado_documental": "FORMALIZADO",
            "fecha_inicio": dt.date.fromisoformat(ini), "fecha_fin_prevista": None,
            "fecha_fin_real": dt.date.fromisoformat(real)}


def test_vivienda_tres_contratos_union_con_hueco():
    """A 1-10, B 5-20 y C 25-28: union = 1-20 (20) + 25-28 (4) = 24 dias de 30 -> 80,00 %.
    Sumando contratos saldrian 10 + 16 + 4 = 30 -> 100 %."""
    r = oc.calcular([_k("2026-09-01", "2026-09-10"), _k("2026-09-05", "2026-09-20"),
                     _k("2026-09-25", "2026-09-28")], 3, SEPTIEMBRE, HOY, None)
    assert (r["dias_ocupados"], r["dias_disponibles"], r["valor"]) == (24, 30, "80.00")
    assert r["motivos"] == [oc.SOLAPE] and r["estado"] == c.PARCIAL and r["por_habitaciones"] is False


def test_habitaciones_union_por_habitacion():
    """2 habitaciones acreditadas desde 2026-01-01. Hab 1: 1-30 (30). Hab 2: X 1-10 y Y 6-15 -> union 1-15 (15).
    45 de 60 -> 75,00 %. Sumando: 30 + 10 + 10 = 50 -> 83,33 %."""
    r = oc.calcular([_k("2026-09-01", "2026-09-30", "HABITACION", 1),
                     _k("2026-09-01", "2026-09-10", "HABITACION", 2),
                     _k("2026-09-06", "2026-09-15", "HABITACION", 2)], 2, SEPTIEMBRE, HOY, dt.date(2026, 1, 1))
    assert (r["dias_ocupados"], r["dias_disponibles"], r["valor"]) == (45, 60, "75.00")
    assert r["motivos"] == [oc.SOLAPE] and r["habitaciones"] == 2


def test_contratos_contiguos_sin_solape_ni_hueco():
    """1-15 y 16-30: 30/30 = 100,00 % CONOCIDO, sin SOLAPE (el dia de relevo no se cuenta dos veces ni falta)."""
    r = oc.calcular([_k("2026-09-01", "2026-09-15"), _k("2026-09-16", "2026-09-30")], 1, SEPTIEMBRE, HOY, None)
    assert (r["estado"], r["dias_ocupados"], r["valor"], r["motivos"]) == (c.CONOCIDO, 30, "100.00", [])
