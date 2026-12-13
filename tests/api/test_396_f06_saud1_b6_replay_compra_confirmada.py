# ============================================================
# GAPTO MOBILE 2027
# Fichero: test_396_f06_saud1_b6_replay_compra_confirmada.py
# Ruta: tests/api/test_396_f06_saud1_b6_replay_compra_confirmada.py
# Descripcion: F06 TU-F06 S-AUD-1 fase 1 · B6 (H-10 / B6-ARR-24, STOP-17, AJ-C33-12 y AJ-C33-14; enmienda B2 v1.2
#   E-2c y E-4). Reproduccion SIN cambio de producto del mensaje falso del replay de una compra YA confirmada.
#   Montaje (fixture de superusuario en PostgreSQL desechable, declarado): tras confirmar la compra, la fila SELF
#   del reparto de C2 pasa a un actor de OTRO owner y se CONFIRMA (la WITH CHECK de RLS de 0120 no aplica al
#   superusuario y la suma sigue en 100). Para gapto_runtime esa fila es una referencia incoherente -> E-2c:
#   ErrorMotor(VIOLACION_INVARIANTE_FISICA) -> 500 por `errores_http.traducir_error_motor`. Es el camino real del
#   adaptador (HTTP en proceso), sin monkeypatch del producto.
#   Oraculos (AJ-C33-12, tres estados):
#   - confirmado y recuperable (replay de C-COMPRA-01 y de C-COMPRA-03): la respuesta NO puede afirmar que no se
#     ha confirmado y debe decir que la compra esta registrada (literal de E-2c, AJ-D21-06); codigo y
#     reintentable no cambian. ROJAS hoy (defecto H-10);
#   - no confirmado (intencion nueva en el mismo estado): nada escrito y la respuesta no afirma el registro;
#   - indeterminado -> via de recuperacion con la MISMA intencion: al reparar el reparto, el replay devuelve 200
#     idempotente con la misma identidad financiera;
#   - sin segundo impacto: ni segundo hecho ni segundo movimiento; saldos y liquidez atribuible intactos.
# Version: 0.1.0 (F06 TU-F06 S-AUD-1 fase 1 · B6; mandato consolidado S-AUD-1 v1.0, dictamen 33 AJ-C33-12/14)
# ============================================================

from __future__ import annotations

import uuid
from decimal import Decimal

import psycopg
import pytest

import f06_01_b1_helpers as b
import f06_01_b2_helpers as c2
import vs01_api_helpers as h

TABLAS = c2.TABLAS_COMPRA + ("cuenta_participaciones", "actores_financieros")
CODIGO = "VIOLACION_INVARIANTE_FISICA"
FALSO = "No se ha confirmado"
#: E-2c (AJ-D21-06), unico literal contractual para el replay de una intencion ya confirmada.
MENSAJE_REPLAY = "La compra está registrada, pero ahora no se puede calcular tu parte de la salida de dinero"
PAR_ORIGINAL = ("-215015.00", None)                                                    # lab.peticion(), test_378
_BASES_NO_DESECHABLES = {"gapto2027_dev", "postgres", "neondb"}


# ------------------------------------------------------------------ montaje
def _superusuario():
    c = psycopg.connect(h.dsn())
    info = c.info
    assert info.host in ("127.0.0.1", "localhost", "::1") and 5460 <= info.port <= 5469, (info.host, info.port)
    assert info.dbname not in _BASES_NO_DESECHABLES, info.dbname
    assert c.execute("SELECT rolsuper FROM pg_roles WHERE rolname = current_user").fetchone()[0] is True
    return c


def _self_a(lab, de_actor, a_actor) -> None:
    """Fixture declarado: la fila SELF de C2 pasa de `de_actor` a `a_actor` y se CONFIRMA."""
    with _superusuario() as c, c.transaction():
        n = c.execute("UPDATE gapto.cuenta_participaciones SET actor_id = %s WHERE cuenta_id = %s AND actor_id = %s",
                      (a_actor, lab.c2, de_actor)).rowcount
    assert n == 1, n


def _corromper(lab) -> uuid.UUID:
    _, otro_actor = h.crear_tenant()
    _self_a(lab, lab.actor, otro_actor)
    return otro_actor


def _contar(lab, intencion: str) -> dict:
    """Recuentos de la compra del owner (gapto_runtime con RLS) y de la intencion."""
    q = lambda s, p=(): lab.sql(s, p)[0][0]                                             # noqa: E731
    return {
        "hechos": q("SELECT count(*) FROM gapto.hechos_financieros"),
        "movimientos": q("SELECT count(*) FROM gapto.movimientos_tesoreria"),
        "hechos_mov": q("SELECT count(*) FROM gapto.hecho_movimientos_tesoreria"),
        "efectos": q("SELECT count(*) FROM gapto.hecho_efectos"),
        "raiz": q("SELECT count(*) FROM gapto.hechos_financieros WHERE id = %s", (intencion,)),
    }


def _saldo(lab, cuenta) -> Decimal:
    return Decimal(lab.sql("SELECT coalesce(sum(importe), 0) FROM gapto.movimientos_tesoreria WHERE cuenta_id = %s",
                           (str(cuenta),))[0][0])


def _par(j: dict) -> tuple:
    return j["compra"]["liquidez_atribuible"], j["compra"]["liquidez_atribuible_causa"]


def _confirmada(lab) -> dict:
    cuerpo = lab.peticion()
    r = lab.compra(cuerpo)
    assert r.status_code == 200, r.text
    assert r.json()["idempotente"] is False and _par(r.json()) == PAR_ORIGINAL
    return cuerpo


@pytest.fixture()
def lab():
    return c2.Lab()


# ================================================================== estado 1: confirmado y recuperable (ROJAS hoy)
def test_h10_replay_de_compra_confirmada_no_afirma_que_no_se_confirmo(lab):
    """H-10 / B6-ARR-24: la compra existe; el 500 del replay no puede decir que no se ha confirmado."""
    cuerpo = _confirmada(lab)
    _corromper(lab)
    r = lab.compra(cuerpo)
    assert r.status_code == 500, r.text                                                 # E-2c: mecanismo existente
    assert _contar(lab, cuerpo["intencion_id"])["raiz"] == 1                           # la compra SIGUE confirmada
    assert FALSO not in r.json()["mensaje"], r.json()                                   # ROJA hoy (defecto H-10)


def test_h10_replay_de_compra_confirmada_dice_que_esta_registrada(lab):
    """AJ-C33-12 estado «confirmado y recuperable» (E-2c, AJ-D21-06): codigo y semantica sin cambio, mensaje que
    acredita el registro."""
    cuerpo = _confirmada(lab)
    _corromper(lab)
    j = lab.compra(cuerpo).json()
    assert j["codigo"] == CODIGO and j["reintentable"] is False, j
    assert MENSAJE_REPLAY in j["mensaje"], j                                            # ROJA hoy


def test_h10_replay_de_gasto_posterior_confirmado_no_afirma_que_no_se_confirmo(lab):
    """C-COMPRA-03 comparte `_respuesta` (alcance de E-2c y E-4): el mismo defecto en el gasto posterior."""
    _confirmada(lab)
    g = lab.gasto("NOTARIA_REGISTRO_GESTORIA", "40.00", "2026-04-01", "2026-04-01", cuenta=lab.c2)
    cuerpo03 = lab.peticion03(g)
    r0 = lab.gasto_posterior(cuerpo03)
    assert r0.status_code == 200 and r0.json()["idempotente"] is False, r0.text
    confirmado = _contar(lab, cuerpo03["intencion_id"])
    _corromper(lab)
    r = lab.gasto_posterior(cuerpo03)
    assert r.status_code == 500, r.text
    assert _contar(lab, cuerpo03["intencion_id"]) == confirmado                         # el gasto SIGUE confirmado
    assert FALSO not in r.json()["mensaje"], r.json()                                   # ROJA hoy


# ================================================================== estado 2: no confirmado (intencion nueva)
def test_h10_intencion_nueva_en_el_mismo_estado_no_escribe_ni_afirma_el_registro():
    labn = c2.Lab()
    _corromper(labn)
    nueva = labn.peticion()
    antes = _contar(labn, nueva["intencion_id"])
    r = labn.compra(nueva)
    assert r.status_code == 500 and r.json()["codigo"] == CODIGO, r.text
    despues = _contar(labn, nueva["intencion_id"])
    assert despues == antes and despues["raiz"] == 0                                    # sin COMMIT
    assert "registrada" not in r.json()["mensaje"], r.json()                            # no afirma lo que no paso


# ================================================================== sin segundo impacto + via de recuperacion
def test_replay_confirmada_sin_segunda_intencion_ni_segundo_impacto_en_liquidez(lab):
    """AJ-C25-13 y STOP-17: los replays fallidos no escriben; al reparar el reparto, la MISMA intencion recupera el
    resultado confirmado (200 idempotente, mismo par de liquidez atribuible) sin un segundo hecho ni movimiento."""
    cuerpo = _confirmada(lab)
    base = _contar(lab, cuerpo["intencion_id"])
    saldos = (_saldo(lab, lab.c1), _saldo(lab, lab.c2))
    assert base["raiz"] == 1 and saldos == (Decimal("-213200.00"), Decimal("-3630.00")), (base, saldos)
    otro = _corromper(lab)
    huella = b.huella(TABLAS)
    for _ in range(3):                                                                  # reenvios del cliente
        r = lab.compra(cuerpo)
        assert r.status_code == 500 and r.json()["codigo"] == CODIGO, r.text
    assert b.huella(TABLAS) == huella                                                   # cero escrituras y auditorias
    assert _contar(lab, cuerpo["intencion_id"]) == base
    assert (_saldo(lab, lab.c1), _saldo(lab, lab.c2)) == saldos
    _self_a(lab, otro, lab.actor)                                                       # reconciliacion del reparto
    r = lab.compra(cuerpo)
    assert r.status_code == 200, r.text
    j = r.json()
    assert j["idempotente"] is True and _par(j) == PAR_ORIGINAL
    assert _contar(lab, cuerpo["intencion_id"]) == base                                 # una sola compra
    assert (_saldo(lab, lab.c1), _saldo(lab, lab.c2)) == saldos                         # un solo impacto
