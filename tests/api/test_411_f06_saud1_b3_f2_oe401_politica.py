# ============================================================
# GAPTO MOBILE 2027
# Fichero: test_411_f06_saud1_b3_f2_oe401_politica.py
# Ruta: tests/api/test_411_f06_saud1_b3_f2_oe401_politica.py
# Descripcion: S-AUD-1 fase 2 · B3 · O-E4-01 (AJ-C33-11; decision 13p-3; contrato tanda A v0.2.2 §A3.2 bis L-PAT-F
#   l. 293: «una posicion oculta por el flag de rentas existe y marca el total como no exhaustivo»). Fija la politica
#   que test_397 (fase 1) deja abierta: con el flag de rentas apagado, de las posiciones ocultas NO se exponen el id,
#   el nombre, otras referencias NI EL RECUENTO; SOLO se marca el total como no exhaustivo con una causa GENERICA
#   (SALDOS_NO_EXPUESTOS, sin decir que son rentas).
#   - L-PAT-F: `exhaustivo = false`, `motivos_no_exhaustivo = [SALDOS_NO_EXPUESTOS]`, sin la clave `ocultas`; el
#     agregado afectado PARCIAL con el subtotal de lo visible, motivo generico y `faltan[]` sin la oculta.
#   - L-PAT-A: `componentes` sin la oculta (ni anonimizada); `faltan[]` sin ninguna POSICION oculta; el agregado de
#     posiciones y el neto llevan la causa generica.
#   - RECUENTO: con UNA o con DOS posiciones ocultas, L-PAT-F, L-PAT-A (hoy y a fecha), series y resumen devuelven
#     EXACTAMENTE la misma respuesta. Control: sin ocultarlas, la segunda posicion SI cambia la respuesta.
#   ESTADO INYECTADO (declarado, mismo patron que test_374 l. 293): que una posicion es cobro de renta (cadena D1) se
#   simula con `_es_renta`/`_hechos_de_posicion` sobre un conjunto de ids; las posiciones se crean por SQL sin hechos,
#   para que la segunda no tenga ningun otro efecto visible (flujos, cuentas).
#   Por HTTP como gapto_runtime con RLS, reloj fijo de test_374. Datos sinteticos.
# Version: 0.1.0 (F06 S-AUD-1 fase 2 · B3 · O-E4-01; decision 13p-3)
# ============================================================
from __future__ import annotations

import json
import uuid

import pytest

from test_374_f06_06_pat_vistas import LabPat, _posicion

GENERICA = "SALDOS_NO_EXPUESTOS"
ESPECIFICA = "OCULTA_POR_EXPOSICION_DE_RENTAS"


@pytest.fixture()
def pat():
    return LabPat()


def _ocultar(monkeypatch, ids: set) -> None:
    """Estado inyectado: las posiciones de `ids` se tratan como cobro de renta W3 (rentas no expuestas)."""
    from app.patrimonio.vistas import stocks
    real = stocks._hechos_de_posicion
    monkeypatch.setattr(stocks, "_hechos_de_posicion", lambda s, pid: [pid] if pid in ids else real(s, pid))
    monkeypatch.setattr(stocks, "_es_renta", lambda s, hechos: any(x in ids for x in hechos))


def _texto(j) -> str:
    return json.dumps(j, ensure_ascii=False)


def _sin_rastro(j, ocultas: set) -> None:
    texto = _texto(j)
    assert all(str(x) not in texto for x in ocultas), "el id de una posicion oculta aparece en la respuesta"
    assert ESPECIFICA not in texto, "la causa revela que son rentas (13p-3: causa generica)"
    assert '"ocultas"' not in texto, "recuento de ocultas en la respuesta (13p-3)"


def test_l_pat_f_solo_no_exhaustivo_con_causa_generica(pat, monkeypatch):
    visible = _posicion(pat.owner, "OBLIGACION_PAGO", pat.ana, "120.00")
    oculta = _posicion(pat.owner, "OBLIGACION_PAGO", pat.ana, "70.00")
    _ocultar(monkeypatch, {oculta})
    j = pat.get("/v1/patrimonio/te-deben")
    _sin_rastro(j, {oculta})
    assert j["exhaustivo"] is False and j["motivos_no_exhaustivo"] == [GENERICA] and "ocultas" not in j
    for base in ("MI_PARTE", "TOTAL"):
        d = j["debes"][base]
        assert (d["estado"], d["importe"]) == ("PARCIAL", "-120.00"), d                 # subtotal de lo visible
        assert d["motivos"] == [GENERICA] and d["faltan"] == [], d
    assert [p["id"] for k in j["contrapartes"] for p in k["posiciones"]] == [str(visible)]


def test_l_pat_a_sin_componente_ni_faltan_de_la_oculta(pat, monkeypatch):
    visible = _posicion(pat.owner, "OBLIGACION_PAGO", pat.ana, "120.00")
    oculta = _posicion(pat.owner, "OBLIGACION_PAGO", pat.ana, "70.00")
    _ocultar(monkeypatch, {oculta})
    j = pat.neto()
    _sin_rastro(j, {oculta})
    posiciones = [x for x in j["componentes"] if x["tipo"] == "POSICION"]
    assert [x["id"] for x in posiciones] == [str(visible)], posiciones                 # ni anonimizada
    assert all(GENERICA not in x["motivos"] for x in j["componentes"])
    for base in ("MI_PARTE", "TOTAL"):
        b = j["bases"][base]
        assert all(f["tipo"] != "POSICION" for f in b["neto"]["faltan"]), b["neto"]["faltan"]
        assert GENERICA in b["neto"]["motivos"]
        p = b["posiciones"]
        assert (p["estado"], p["motivos"], p["faltan"]) == ("PARCIAL", [GENERICA], []), p


RUTAS = {
    "L-PAT-F": ("/v1/patrimonio/te-deben", {}),
    "L-PAT-A": ("/v1/patrimonio/neto", {}),
    "L-PAT-A a fecha": ("/v1/patrimonio/neto", {"fecha": "2026-10-01"}),
    "series": ("/v1/patrimonio/series", {"desde": "2026-09-01", "hasta": "2026-10-31"}),
    "resumen": ("/v1/patrimonio/resumen", {"desde": "2026-10-01", "hasta": "2026-11-01"}),
}


def _fotos(pat) -> dict:
    return {k: pat.get(ruta, **params) for k, (ruta, params) in RUTAS.items()}


def test_el_recuento_de_ocultas_no_se_revela_en_ninguna_superficie(pat, monkeypatch):
    """Una o dos posiciones ocultas: respuesta IDENTICA en todas las superficies. Control: sin ocultar, la segunda
    posicion cambia la respuesta (la comparacion no es vacia)."""
    _posicion(pat.owner, "OBLIGACION_PAGO", pat.ana, "120.00")
    o1 = _posicion(pat.owner, "OBLIGACION_PAGO", pat.ana, "70.00")
    ids = {o1}
    _ocultar(monkeypatch, ids)
    una = _fotos(pat)
    o2 = _posicion(pat.owner, "OBLIGACION_PAGO", pat.ana, "90.00")       # mismo tipo: solo cambia el numero
    ids.add(o2)
    dos = _fotos(pat)
    for k in RUTAS:
        _sin_rastro(dos[k], ids)
        assert dos[k] == una[k], f"{k}: la respuesta cambia con el numero de posiciones ocultas"
    ids.discard(o2)                                                                      # control
    visible = _fotos(pat)
    assert visible["L-PAT-F"] != una["L-PAT-F"] and visible["L-PAT-A"] != una["L-PAT-A"]
