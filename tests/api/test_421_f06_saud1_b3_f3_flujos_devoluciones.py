# ============================================================
# GAPTO MOBILE 2027
# Fichero: test_421_f06_saud1_b3_f3_flujos_devoluciones.py
# Ruta: tests/api/test_421_f06_saud1_b3_f3_flujos_devoluciones.py
# Descripcion: S-AUD-1 · cierre por delta · adenda 1 (decision 14b-4) · hueco B3-CTR-17. Contrato tanda A v0.2.2
#   §A3.2 bis L-PAT-B: «se conservan las reglas del contrato base sobre devoluciones, efectos negativos y reformas (la
#   reforma no cuenta en el mes)». Contrato base (cabecera de flujos.py): las devoluciones, negativas, restan EN SU
#   FECHA; un efecto de ingreso negativo resta de las rentas; VALOR_ACTIVO (reforma) no es flujo del NOI.
#   Vivienda V (YO 60 / Ana 40), atribucion COMPLETA:
#     sep: renta 1.000 (600/400); renta negativa −100 (−60/−40); gasto 300 (180/120); devolucion −50 (−30/−20);
#          reforma 5.000 VALOR_ACTIVO.
#     oct: devolucion −80 (−48/−32) de un gasto de septiembre (cuenta en octubre, no en septiembre).
#   Septiembre: rentas 900 / 540; gastos 250 / 150; NOI 650 / 390. Octubre (hasta hoy): gastos −80 / −48; NOI 80 / 48.
#   ESTADO DECLARADO: hechos por SQL (fixture `hecho` de test_374). Por HTTP como gapto_runtime con RLS, reloj fijo
#   2026-10-10. Valores calculados a mano.
# Version: 0.1.0 (F06 S-AUD-1 cierre · adenda 1 · 14b-4 · B3-CTR-17)
# ============================================================
from __future__ import annotations

import pytest

from test_374_f06_06_pat_vistas import LabPat, hecho

from app.patrimonio.vistas import comun as c


@pytest.fixture(scope="module")
def m():
    pat = LabPat(nombre="Piso devoluciones")
    o, v = pat.owner, [(pat.pid, "AFECTA_A")]

    def ef(tipo: str, importe: str, yo: str | None, ana: str | None, **extra) -> list[dict]:
        atr = None if yo is None else [(pat.yo, yo), (pat.ana, ana)]
        return [{"tipo": tipo, "importe": importe, "vinculos": v, "atribucion": atr, **extra}]

    hecho(o, "2026-09-05", ef("INGRESO", "1000.00", "600.00", "400.00"), tipo="INGRESO")
    hecho(o, "2026-09-25", ef("INGRESO", "-100.00", "-60.00", "-40.00"), tipo="INGRESO")
    hecho(o, "2026-09-10", ef("GASTO", "300.00", "180.00", "120.00"))
    hecho(o, "2026-09-20", ef("GASTO", "-50.00", "-30.00", "-20.00"))
    hecho(o, "2026-09-15", ef("VALOR_ACTIVO", "5000.00", None, None, causa="TRANSFORMACION_CAPITALIZABLE"),
          tipo="MEJORA_PATRIMONIAL")
    hecho(o, "2026-10-02", ef("GASTO", "-80.00", "-48.00", "-32.00"))
    return pat


def _viv(m, desde: str, hasta: str) -> dict:
    return m.get("/v1/patrimonio/flujos", desde=desde, hasta=hasta)["viviendas"][0]


def _par(bloque: dict) -> tuple:
    return (bloque["total"]["estado"], bloque["total"]["importe"], bloque["mi_parte"]["estado"],
            bloque["mi_parte"]["importe"])


def test_septiembre_devoluciones_y_negativos_restan_reforma_fuera(m):
    v = _viv(m, "2026-09-01", "2026-10-01")
    assert _par(v["rentas"]) == (c.CONOCIDO, "900.00", c.CONOCIDO, "540.00")
    assert _par(v["gastos_operativos"]) == (c.CONOCIDO, "250.00", c.CONOCIDO, "150.00")
    assert _par(v["noi"]) == (c.CONOCIDO, "650.00", c.CONOCIDO, "390.00")


def test_octubre_la_devolucion_cuenta_en_su_fecha(m):
    v = _viv(m, "2026-10-01", "2026-11-01")
    assert _par(v["rentas"]) == (c.CONOCIDO, "0.00", c.CONOCIDO, "0.00")
    assert _par(v["gastos_operativos"]) == (c.CONOCIDO, "-80.00", c.CONOCIDO, "-48.00")
    assert _par(v["noi"]) == (c.CONOCIDO, "80.00", c.CONOCIDO, "48.00")


def test_dos_meses_sin_duplicar(m):
    """sep + oct: rentas 900; gastos 250 − 80 = 170; NOI 730 / Mi parte 540 − 102 = 438."""
    v = _viv(m, "2026-09-01", "2026-11-01")
    assert _par(v["gastos_operativos"]) == (c.CONOCIDO, "170.00", c.CONOCIDO, "102.00")
    assert _par(v["noi"]) == (c.CONOCIDO, "730.00", c.CONOCIDO, "438.00")
