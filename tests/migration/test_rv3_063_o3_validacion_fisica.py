# ============================================================
# GAPTO MOBILE 2027
# Fichero: test_rv3_063_o3_validacion_fisica.py
# Ruta: tests/migration/test_rv3_063_o3_validacion_fisica.py
# Descripcion: RV3-BIS / RV3-D007 (17ag, O3), mandato RECURRENTES_O3 F3 [F06-93]. Validacion FISICA (contrato 0330..0356,
#              triggers, FK y constraints diferidas) de un dataset sintetico con hechos INFERIDOS: se carga bajo el perfil
#              RV3_IMPORT (gapto_migrator -> gapto_owner) en una transaccion que SIEMPRE se revierte, y se comprueba que
#              la base acepta cada hecho inferido, sin tesoreria y con la marca en mapeos_importacion. Solo corre con un
#              laboratorio local desechable: GAPTO_RV3_IMPORT_URL (formato clave=valor).
# Version: 0.1.0  -- F06 1220 O3 F3 (RV3-D007; mandato RECURRENTES_O3).
# ============================================================
from __future__ import annotations

import importlib.util
import os
from pathlib import Path

import pytest

_s61 = importlib.util.spec_from_file_location("t61_063", Path(__file__).resolve().parent /
                                              "test_rv3_061_o3_recurrentes_p5.py")
T61 = importlib.util.module_from_spec(_s61)
_s61.loader.exec_module(T61)
P5, O3 = T61.P5, T61.O3
cfg = T61.cfg
DOMINIO_5 = True
DOMINIO_6 = True
URL = os.environ.get("GAPTO_RV3_IMPORT_URL")


@pytest.mark.skipif(not URL, reason="sin laboratorio RV3_IMPORT")
def test_la_base_acepta_los_hechos_inferidos_y_revierte():
    ds = T61._t([T61._g("GA"), T61._i("IA", cont=5, ini="2026-08-01"), T61._g("GY", per="ANUAL", ini="2024-01-01",
                                                                              ult="2026-03-31", cont=3),
                 T61._g("GZ", ini="2026-01-01", ult="2026-07-31", cont=7)])
    n_inf = len(T61._inferidos(ds))
    assert n_inf == 8 + 5 + 3 + 7
    res = P5.validar_fisico(ds, URL)
    assert res["hechos_financieros"] == len(ds.filas["hechos_financieros"]) and res["_rol"] == ("gapto_owner", "postgres")
    assert res["movimientos_tesoreria"] == 0 and res["hecho_movimientos_tesoreria"] == 0
    assert res["mapeos_importacion"] == len(ds.filas["mapeos_importacion"])
    marcados = [m for m in ds.filas["mapeos_importacion"].values()
                if str(m["transformacion_codigo"]).startswith(O3.CODIGO_TRANSFORMACION)]
    assert marcados and all(len(m["transformacion_codigo"]) <= 160 for m in ds.filas["mapeos_importacion"].values())


@pytest.mark.skipif(not URL, reason="sin laboratorio RV3_IMPORT")
def test_no_queda_nada_tras_la_validacion_fisica():
    import psycopg
    with psycopg.connect(URL) as c:
        assert c.execute("SELECT count(*) FROM gapto.hechos_financieros").fetchone()[0] == 0
