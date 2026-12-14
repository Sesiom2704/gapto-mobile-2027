# ============================================================
# GAPTO MOBILE 2027
# Fichero: test_440_f06_saud1_b6_compra_persistencia_indeterminada.py
# Ruta: tests/api/test_440_f06_saud1_b6_compra_persistencia_indeterminada.py
# Descripcion: F06 TU-F06 S-AUD-1 cierre · B6 (decision 14b-3; mandato de cierre, adenda 1). Discriminante de la rama
#   de `app.py::_h_motor` que, con persistencia confirmada o indeterminada en la peticion, convierte el 5xx de motor
#   de C-COMPRA-01 / C-COMPRA-03 en 503 RESULTADO_NO_CONFIRMADO con `estado_operacion` INDETERMINADA (mata
#   M-B6F2-11 por su causa).
#   Montaje (camino real, modelo test_314 c19): la operacion REAL de la compra (o del gasto posterior) escribe y, dentro
#   de la misma transaccion y antes del COMMIT, la sesion se corta por `transaction_timeout` (25P04). Doble declarado:
#   un envoltorio de la funcion de dominio que invoca la ruta anade `statement_timeout = 0` y `pg_sleep` DESPUES de la
#   operacion real (para que solo corte el transaction_timeout); el plazo de la clase se reduce con monkeypatch.
#   El UdT registra CORTE_ANTES_DEL_COMMIT -> ESCRITURA_INTERRUMPIDA y traduce el corte a ErrorMotor(BD_NO_DISPONIBLE).
#   Oraculos: 503, RESULTADO_NO_CONFIRMADO, reintentable true, estado INDETERMINADA; nada confirmado; el reenvio de la
#   MISMA intencion (sin el doble) registra una sola vez.
# Version: 0.1.0 (F06 TU-F06 S-AUD-1 cierre · B6; decision 14b-3)
# ============================================================

from __future__ import annotations

import pytest

import f06_01_b2_helpers as c2
import test_396_f06_saud1_b6_replay_compra_confirmada as f1
from app.api import errores_http as eh
from app.core import peticion as pet
from app.core.errores import CodigoError, ErrorMotor
from app.patrimonio import compra as compra_mod

PLAZO_S = 3.0


def _cortar_tras(original):
    """Doble declarado: la operacion real y, antes del COMMIT, un corte de sesion por transaction_timeout."""
    def envuelta(s, **kw):
        salida = original(s, **kw)
        s.uno("SELECT set_config('statement_timeout', '0', true)")
        s.uno("SELECT pg_sleep(20)")
        return salida
    return envuelta


def _indeterminada(r) -> None:
    j = r.json()
    assert r.status_code == 503 and j["codigo"] == "RESULTADO_NO_CONFIRMADO", r.text      # M-B6F2-11: 503 BD_NO_DISPONIBLE
    assert j["reintentable"] is True, j
    assert j[eh.ESTADO_OPERACION] == eh.INDETERMINADA, j
    assert "No se ha confirmado" not in j["mensaje"], j


def test_compra_cortada_antes_del_commit_es_resultado_no_confirmado_indeterminada(monkeypatch):
    lab = c2.Lab()
    cuerpo = lab.peticion()
    monkeypatch.setitem(pet.PLAZO_CLASE_S, "B", PLAZO_S)                                # la compra es clase B
    monkeypatch.setattr(compra_mod, "registrar_compra", _cortar_tras(compra_mod.registrar_compra))
    r = lab.compra(cuerpo)
    _indeterminada(r)
    monkeypatch.undo()
    assert f1._contar(lab, cuerpo["intencion_id"])["raiz"] == 0                         # el corte hizo ROLLBACK
    r2 = lab.compra(cuerpo)                                                             # reconciliacion: MISMA intencion
    assert r2.status_code == 200 and r2.json()["idempotente"] is False, r2.text
    assert f1._contar(lab, cuerpo["intencion_id"])["raiz"] == 1
    r3 = lab.compra(cuerpo)
    assert r3.status_code == 200 and r3.json()["idempotente"] is True, r3.text          # sin segunda compra


def test_gasto_posterior_cortado_antes_del_commit_es_resultado_no_confirmado_indeterminada(monkeypatch):
    lab = c2.Lab()
    f1._confirmada(lab)
    g = lab.gasto("NOTARIA_REGISTRO_GESTORIA", "40.00", "2026-04-01", "2026-04-01", cuenta=lab.c2)
    cuerpo03 = lab.peticion03(g)
    antes = f1._contar(lab, cuerpo03["intencion_id"])
    monkeypatch.setitem(pet.PLAZO_CLASE_S, "A", PLAZO_S)                                # C-COMPRA-03 es clase A
    monkeypatch.setattr(compra_mod, "gasto_posterior", _cortar_tras(compra_mod.gasto_posterior))
    r = lab.gasto_posterior(cuerpo03)
    _indeterminada(r)
    monkeypatch.undo()
    assert f1._contar(lab, cuerpo03["intencion_id"]) == antes                           # nada confirmado
    r2 = lab.gasto_posterior(cuerpo03)
    assert r2.status_code == 200 and r2.json()["idempotente"] is False, r2.text


def test_sin_persistencia_el_mismo_error_de_compra_sigue_siendo_500_con_estado(monkeypatch):
    """Contraste: sin corte (persistencia NINGUNA) la rama no se toma; el 5xx conserva su codigo y lleva el estado."""
    lab = c2.Lab()

    def falla(*_a, **_k):
        raise ErrorMotor(CodigoError.BD_NO_DISPONIBLE, "doble de prueba")
    monkeypatch.setattr(compra_mod, "registrar_compra", falla)
    r = lab.compra(lab.peticion())
    j = r.json()
    assert r.status_code == 503 and j["codigo"] == "BD_NO_DISPONIBLE" and j[eh.ESTADO_OPERACION] == eh.INDETERMINADA, j

