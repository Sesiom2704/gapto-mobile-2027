# ============================================================
# GAPTO MOBILE 2027
# Fichero: test_395_f06_saud1_b6_estado_operacion_compra.py
# Ruta: tests/api/test_395_f06_saud1_b6_estado_operacion_compra.py
# Descripcion: F06 TU-F06 S-AUD-1 fase 2 · B6 (STOP-17, AJ-C33-12; decision 13p-4; enmienda B2 v1.2 E-2c).
#   Oraculos NUEVOS de la correccion (los de la fase 1, test_396, no se tocan):
#   - campo `estado_operacion` en los 5xx de motor de C-COMPRA-01 y C-COMPRA-03: CONFIRMADA (replay con la identidad
#     acreditada), NO_CONFIRMADA (intencion nueva sin COMMIT) e INDETERMINADA (lo demas); status 500, codigo y
#     reintentable sin cambio;
#   - mensaje del estado CONFIRMADA (13p-4: consta registrada, no se ha podido reconstruir la respuesta, no la
#     repitas) y del INDETERMINADA (ni afirma ni niega el registro);
#   - acotacion: fuera de la compra (completitud, `traducir_error_motor`) ni campo ni mensaje nuevos.
#   Montaje del estado CONFIRMADA y NO_CONFIRMADA: el de test_396 (fixture de superusuario declarado). El estado
#   INDETERMINADA y la acotacion usan un doble declarado de la operacion de dominio (monkeypatch de la funcion que
#   la ruta invoca), porque ningun camino real del motor lo produce hoy en la compra.
# Version: 0.1.0 (F06 TU-F06 S-AUD-1 fase 2 · B6; mandato consolidado S-AUD-1 v1.0, decision 13p-4)
# Version: 0.1.1 (S-AUD-1 fase 2 · B6): error de la propia prueba, el POST de completitud no llevaba la cabecera de
#   autorizacion (401 en api_20261213-184631). Oraculo sin cambio.
# ============================================================

from __future__ import annotations

import uuid

import pytest

import f06_01_b2_helpers as c2
import vs01_api_helpers as h
import test_396_f06_saud1_b6_replay_compra_confirmada as f1
from app.api import errores_http as eh
from app.core.errores import CodigoError, ErrorMotor
from app.patrimonio import compra as compra_mod
from app.patrimonio import completitud as completitud_mod
from app.patrimonio import habilitacion

CODIGO = "VIOLACION_INVARIANTE_FISICA"
VIEJO = "Error interno. No se ha confirmado el registro."
INVITA_A_REPETIR = ("puedes reintentar", "vuelve a intentar", "inténtalo de nuevo", "antes de repetir")


@pytest.fixture()
def lab():
    return c2.Lab()


def _sin_invitar(m: str) -> None:
    assert not any(x in m.lower() for x in INVITA_A_REPETIR), m


# ================================================================== CONFIRMADA
def test_replay_compra_confirmada_estado_confirmada_y_mensaje_13p4(lab):
    cuerpo = f1._confirmada(lab)
    f1._corromper(lab)
    r = lab.compra(cuerpo)
    j = r.json()
    assert r.status_code == 500 and j["codigo"] == CODIGO and j["reintentable"] is False, j
    assert j[eh.ESTADO_OPERACION] == "CONFIRMADA", j
    assert j["mensaje"] == eh.MENSAJE_CONFIRMADA[eh.C_COMPRA_01], j
    for trozo in ("La compra está registrada", "reconstruir la respuesta", "no la repitas"):
        assert trozo in j["mensaje"], j
    _sin_invitar(j["mensaje"])


def test_replay_gasto_posterior_confirmado_estado_confirmada(lab):
    f1._confirmada(lab)
    g = lab.gasto("NOTARIA_REGISTRO_GESTORIA", "40.00", "2026-04-01", "2026-04-01", cuenta=lab.c2)
    cuerpo03 = lab.peticion03(g)
    assert lab.gasto_posterior(cuerpo03).status_code == 200
    f1._corromper(lab)
    r = lab.gasto_posterior(cuerpo03)
    j = r.json()
    assert r.status_code == 500 and j["codigo"] == CODIGO and j["reintentable"] is False, j
    assert j[eh.ESTADO_OPERACION] == "CONFIRMADA", j
    assert j["mensaje"] == eh.MENSAJE_CONFIRMADA[eh.C_COMPRA_03] and "no lo repitas" in j["mensaje"], j


# ================================================================== NO_CONFIRMADA
def test_intencion_nueva_estado_no_confirmada_conserva_el_mensaje():
    labn = c2.Lab()
    f1._corromper(labn)
    nueva = labn.peticion()
    r = labn.compra(nueva)
    j = r.json()
    assert r.status_code == 500 and j["codigo"] == CODIGO and j["reintentable"] is False, j
    assert j[eh.ESTADO_OPERACION] == "NO_CONFIRMADA", j
    assert j["mensaje"] == VIEJO, j                                                     # cierto: sin COMMIT
    assert f1._contar(labn, nueva["intencion_id"])["raiz"] == 0


# ================================================================== INDETERMINADA (doble declarado)
def test_error_de_motor_no_acreditado_en_la_compra_es_indeterminada(lab, monkeypatch):
    def falla(*_a, **_k):
        raise ErrorMotor(CodigoError.INTERNO, "doble de prueba")
    monkeypatch.setattr(compra_mod, "registrar_compra", falla)
    r = lab.compra(lab.peticion())
    j = r.json()
    assert r.status_code == 500 and j["codigo"] == "INTERNO" and j["reintentable"] is False, j
    assert j[eh.ESTADO_OPERACION] == "INDETERMINADA", j
    assert j["mensaje"] == eh.MENSAJE_INDETERMINADA, j
    assert "No se ha confirmado" not in j["mensaje"] and "está registrad" not in j["mensaje"], j
    _sin_invitar(j["mensaje"])


def test_error_de_motor_no_acreditado_en_el_gasto_posterior_es_indeterminada(lab, monkeypatch):
    def falla(*_a, **_k):
        raise ErrorMotor(CodigoError.VIOLACION_INVARIANTE_FISICA, "doble de prueba")
    monkeypatch.setattr(compra_mod, "gasto_posterior", falla)
    f1._confirmada(lab)
    g = lab.gasto("NOTARIA_REGISTRO_GESTORIA", "40.00", "2026-04-01", "2026-04-01", cuenta=lab.c2)
    j = lab.gasto_posterior(lab.peticion03(g)).json()
    assert j["codigo"] == CODIGO and j[eh.ESTADO_OPERACION] == "INDETERMINADA", j
    assert j["mensaje"] == eh.MENSAJE_INDETERMINADA, j


# ================================================================== acotacion: los demas 500 no cambian
def test_completitud_mismo_comando_sin_estado_ni_mensaje_nuevo(lab, monkeypatch):
    def falla(*_a, **_k):
        raise ErrorMotor(CodigoError.VIOLACION_INVARIANTE_FISICA, "doble de prueba")
    monkeypatch.setattr(completitud_mod, "declarar", falla)
    monkeypatch.setattr(habilitacion, "consumidores_0352_habilitados", lambda: True)
    r = lab.cli.post(f"/v1/propiedades/{lab.pid}/completitud", json={
        "intencion_id": str(uuid.uuid4()), "row_version_esperada": lab.version(), "ambito": "ADQUISICION",
        "completo": True, "fecha_corte": "2026-03-20", "huella_conjunto_vista": "0" * 64}, headers=h.AUTH)
    j = r.json()
    assert r.status_code == 500 and j == {"codigo": CODIGO, "mensaje": VIEJO, "reintentable": False}, j


@pytest.mark.parametrize("codigo", [CodigoError.INTERNO, CodigoError.VIOLACION_INVARIANTE_FISICA])
def test_traducir_error_motor_no_cambia(codigo):
    assert eh.traducir_error_motor(codigo) == (500, {"codigo": codigo.value, "mensaje": VIEJO, "reintentable": False})


def test_con_estado_operacion_no_toca_4xx_ni_estados_desconocidos():
    c409 = {"codigo": "VERSION_DESFASADA", "mensaje": "m", "reintentable": False}
    assert eh.con_estado_operacion(409, c409, "CONFIRMADA", eh.C_COMPRA_01) == (409, c409)
    c500 = {"codigo": CODIGO, "mensaje": VIEJO, "reintentable": False}
    assert eh.con_estado_operacion(500, c500, "OTRO", eh.C_COMPRA_01) == (500, c500)
    s, j = eh.con_estado_operacion(503, {"codigo": "RESULTADO_NO_CONFIRMADO", "mensaje": "r", "reintentable": True},
                                   "INDETERMINADA", eh.C_COMPRA_01)
    assert (s, j) == (503, {"codigo": "RESULTADO_NO_CONFIRMADO", "mensaje": "r", "reintentable": True,
                            "estado_operacion": "INDETERMINADA"})
