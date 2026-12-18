# ============================================================
# GAPTO MOBILE 2027
# Fichero: test_412_f06_saud1_b3_f2_periodo_422.py
# Ruta: tests/api/test_412_f06_saud1_b3_f2_periodo_422.py
# Descripcion: S-AUD-1 fase 2 · B3 · STOP-B3-N1 (decision 13q-1). Contrato de error de las lecturas PAT
#   (vistas/rutas.py:51-54): un periodo invalido responde 422 PERIODO_INVALIDO y una serie de mas de 36 meses 422
#   SERIE_DEMASIADO_LARGA, con el cuerpo tipado de `rechazo` ({codigo, mensaje, reintentable: false}); nunca 500.
#   Cubre las rutas que llegan a `flujos.periodo` (flujos.py:109: L-PAT-B flujos, L-PAT-C ocupacion y el resumen) y la
#   frontera de L-PAT-E (36 meses -> 200; 37 -> 422). Complementa test_397::test_error_de_periodo_en_series_* (que fija
#   el 422 de series con la posicion oculta). Por HTTP como gapto_runtime con RLS, reloj fijo de test_374 (2026-10-10).
#   Datos sinteticos.
# Version: 0.1.0 (F06 S-AUD-1 fase 2 · B3 · STOP-B3-N1; decision 13q-1)
# ============================================================
from __future__ import annotations

import pytest

import vs01_api_helpers as h
from test_374_f06_06_pat_vistas import LabPat

MENSAJES = {"PERIODO_INVALIDO": "Revisa el periodo.", "SERIE_DEMASIADO_LARGA": "Elige un periodo de como mucho 36 meses."}


@pytest.fixture(scope="module")
def pat():
    return LabPat()


def _rechazo(pat, ruta: str, codigo: str, **params) -> None:
    r = pat.cli.get(ruta, params=params, headers=h.AUTH)
    assert r.status_code == 422, (ruta, params, r.status_code, r.text)
    assert r.json() == {"codigo": codigo, "mensaje": MENSAJES[codigo], "reintentable": False}, r.text


INVALIDOS = {
    "L-PAT-B flujos (hasta = desde)": ("/v1/patrimonio/flujos", {"desde": "2026-09-01", "hasta": "2026-09-01"}),
    "L-PAT-B flujos (hasta < desde)": ("/v1/patrimonio/flujos", {"desde": "2026-09-02", "hasta": "2026-09-01"}),
    "L-PAT-C ocupacion (hasta < desde)": ("/v1/patrimonio/ocupacion", {"desde": "2026-09-02", "hasta": "2026-09-01"}),
    "resumen (hasta = desde)": ("/v1/patrimonio/resumen", {"desde": "2026-09-01", "hasta": "2026-09-01"}),
}


@pytest.mark.parametrize("caso", list(INVALIDOS))
def test_periodo_invalido_es_422_tipado(pat, caso):
    ruta, params = INVALIDOS[caso]
    _rechazo(pat, ruta, "PERIODO_INVALIDO", **params)


def test_series_37_meses_es_422_serie_demasiado_larga(pat):
    _rechazo(pat, "/v1/patrimonio/series", "SERIE_DEMASIADO_LARGA", desde="2023-10-01", hasta="2026-10-31")


def test_series_36_meses_es_200(pat):
    j = pat.get("/v1/patrimonio/series", desde="2023-11-01", hasta="2026-10-31")
    assert len(j["puntos"]) == 36 and j["puntos"][0]["mes"] == "2023-11" and j["puntos"][-1]["mes"] == "2026-10"


def test_periodo_valido_sigue_siendo_200(pat):
    pat.get("/v1/patrimonio/flujos", desde="2026-09-01", hasta="2026-09-02")
    pat.get("/v1/patrimonio/ocupacion", desde="2026-09-01", hasta="2026-09-02")
