# ============================================================
# GAPTO MOBILE 2027
# Fichero: test_371_f06_catclas_concurrencia_serial.py
# Ruta: tests/api/test_371_f06_catclas_concurrencia_serial.py
# Descripcion: F06 0912K · CAT-CLAS, concurrencia de RAMA (contrato v0.1 S-05/S-06 y v0.2 AJ02). Bateria SERIAL y
#   determinista con COMMIT real, FUERA de la suite general: solo con GAPTO_CATCLAS_CONCURRENCIA=1 (base desechable).
#   Tecnica de test_232/test_200 sin cambios: el primero se detiene DENTRO de su transaccion justo despues de tomar el
#   advisory de terceros (repo_ter.tomar_advisory); con el retenido se lanza el segundo, que debe ESPERAR en ese
#   advisory; los dos ordenes, un resultado esperado por orden y oraculo de estado final; nadie colgado, 0 reintentos
#   40P01 y 0 deadlocks nuevos. Escenarios (R > A > B, todo activo):
#     Q1 RAMA(R) || crear bajo B: crear primero -> la nueva cae con la rama (S-06: el conjunto se calcula al ejecutar);
#        RAMA primero -> crear se rechaza (cadena inactiva, S-07).
#     Q2 RAMA(R) || mover X (activa, fuera) bajo B: mover primero -> X cae con la rama; RAMA primero -> mover rechazado.
#     Q3 RAMA(R) || reactivar D (desactivada bajo B): reactivar primero -> D cae con la rama; RAMA primero ->
#        CLASIFICACION_ANCESTRO_INACTIVO.
#     Q4 (AJ02) RAMA(R) || fijar principal B en un tercero: principal primero -> queda B como principal (desactivada,
#        conservada, 09o D3); RAMA primero -> CLASIFICACION_PRINCIPAL_NO_ELEGIBLE (S-10) y la principal no cambia.
#   Discrimina M-CC-09 (RAMA sin el advisory: el segundo no espera y Q1..Q4 dejan estados mezclados).
# Version: 0.1.0 (F06 0912K CAT-CLAS, implementacion a riesgo; decision 09w)
# ============================================================

from __future__ import annotations

import os
import uuid

import pytest

import f06_02_03_helpers as c
import vs01_api_helpers as h
from app.contratos import terceros as ter
from app.terceros import repositorio as repo_ter
from test_232_f06_01_b1_concurrencia_serial import ORDENES, OK, correr, ejecutar

pytestmark = pytest.mark.skipif(os.getenv("GAPTO_CATCLAS_CONCURRENCIA") != "1",
                                reason="bateria serial fuera de la suite general (GAPTO_CATCLAS_CONCURRENCIA=1)")
PAUSA = (repo_ter, "tomar_advisory")


@pytest.fixture()
def t():
    owner, _actor, cli = c.entorno()
    return owner, cli


def _alta(cli, nombre, parent=None) -> uuid.UUID:
    r = c.post(cli, "/v1/clasificaciones-tercero", {"intencion_id": str(uuid.uuid4()), "nombre": nombre,
                                                     **({"parent_id": str(parent)} if parent else {})})
    assert r.status_code == 200, r.text
    return uuid.UUID(r.json()["clasificacion"]["id"])


def _enabled(owner, cid) -> bool | None:
    filas = h.leer(owner, "SELECT enabled FROM gapto.clasificaciones_tercero WHERE id = %s", (cid,))
    return filas[0][0] if filas else None


def _rv(owner, cid) -> int:
    return h.leer(owner, "SELECT row_version FROM gapto.clasificaciones_tercero WHERE id = %s", (cid,))[0][0]


def _rama(owner, raiz, version):
    i = uuid.uuid4()
    return lambda: ejecutar(owner, i, lambda s: ter.desactivar_clasificacion(
        s, clasificacion_id=raiz, intencion_id=i, row_version=version, modo="RAMA"))


def _arbol(cli):
    r = _alta(cli, "R")
    a = _alta(cli, "A", r)
    b = _alta(cli, "B", a)
    return r, a, b


@pytest.mark.parametrize("orden", ORDENES)
def test_q1_rama_frente_a_crear(t, monkeypatch, caplog, orden):
    owner, cli = t
    r, a, b = _arbol(cli)
    nueva = uuid.uuid4()
    crear = lambda: ejecutar(owner, nueva, lambda s: ter.crear_clasificacion(  # noqa: E731
        s, clasificacion_id=nueva, nombre="Nueva", parent_id=b))
    traza, _ = correr(monkeypatch, caplog, "catclas_q1_rama_crear", orden,
                      ("RAMA", _rama(owner, r, _rv(owner, r)), PAUSA), ("CREAR", crear, PAUSA))
    assert traza["segundo_bloqueado"] is True, traza
    if traza["primero"] == "CREAR":
        assert (traza["CREAR"], traza["RAMA"]) == (OK, OK) and _enabled(owner, nueva) is False, traza
    else:
        assert (traza["RAMA"], traza["CREAR"]) == (OK, "ENTRADA_INVALIDA") and _enabled(owner, nueva) is None, traza
    assert all(_enabled(owner, x) is False for x in (r, a, b))


@pytest.mark.parametrize("orden", ORDENES)
def test_q2_rama_frente_a_mover(t, monkeypatch, caplog, orden):
    owner, cli = t
    r, a, b = _arbol(cli)
    x = _alta(cli, "X")
    i, vx = uuid.uuid4(), _rv(owner, x)
    mover = lambda: ejecutar(owner, i, lambda s: ter.mover_clasificacion(  # noqa: E731
        s, clasificacion_id=x, intencion_id=i, row_version=vx, parent_id=b))
    traza, _ = correr(monkeypatch, caplog, "catclas_q2_rama_mover", orden,
                      ("RAMA", _rama(owner, r, _rv(owner, r)), PAUSA), ("MOVER", mover, PAUSA))
    assert traza["segundo_bloqueado"] is True, traza
    if traza["primero"] == "MOVER":
        assert (traza["MOVER"], traza["RAMA"]) == (OK, OK) and _enabled(owner, x) is False, traza
    else:
        assert (traza["RAMA"], traza["MOVER"]) == (OK, "ENTRADA_INVALIDA") and _enabled(owner, x) is True, traza


@pytest.mark.parametrize("orden", ORDENES)
def test_q3_rama_frente_a_reactivar(t, monkeypatch, caplog, orden):
    owner, cli = t
    r, a, b = _arbol(cli)
    d = _alta(cli, "D", b)
    h.como_owner(owner, "UPDATE gapto.clasificaciones_tercero SET enabled = false WHERE id = %s", (d,))
    i, vd = uuid.uuid4(), _rv(owner, d)
    reactivar = lambda: ejecutar(owner, i, lambda s: ter.reactivar_clasificacion(  # noqa: E731
        s, clasificacion_id=d, intencion_id=i, row_version=vd))
    traza, _ = correr(monkeypatch, caplog, "catclas_q3_rama_reactivar", orden,
                      ("RAMA", _rama(owner, r, _rv(owner, r)), PAUSA), ("REACTIVAR", reactivar, PAUSA))
    assert traza["segundo_bloqueado"] is True, traza
    if traza["primero"] == "REACTIVAR":
        assert (traza["REACTIVAR"], traza["RAMA"]) == (OK, OK), traza
    else:
        assert (traza["RAMA"], traza["REACTIVAR"]) == (OK, "CLASIFICACION_ANCESTRO_INACTIVO"), traza
    assert _enabled(owner, d) is False


@pytest.mark.parametrize("orden", ORDENES)
def test_q4_aj02_rama_frente_a_fijar_principal(t, monkeypatch, caplog, orden):
    owner, cli = t
    r, a, b = _arbol(cli)
    otra = _alta(cli, "Otra")
    tid = c.tercero(cli, "Fontaneria Q4", "EMPRESA")
    vt = c.uno(owner, "SELECT row_version FROM gapto.terceros WHERE id = %s", (tid,))
    assert c.post(cli, f"/v1/terceros/{tid}/clasificaciones", {
        "intencion_id": str(uuid.uuid4()), "row_version_esperada": vt, "anadir": [str(b), str(otra)],
        "principal": str(otra)}).status_code == 200
    vt = c.uno(owner, "SELECT row_version FROM gapto.terceros WHERE id = %s", (tid,))
    i = uuid.uuid4()
    principal = lambda: ejecutar(owner, i, lambda s: ter.asignar_clasificaciones(  # noqa: E731
        s, tercero_id=tid, intencion_id=i, row_version=vt, anadir=[], principal=b, principal_presente=True))
    traza, _ = correr(monkeypatch, caplog, "catclas_q4_rama_principal", orden,
                      ("RAMA", _rama(owner, r, _rv(owner, r)), PAUSA), ("PRINCIPAL", principal, PAUSA))
    assert traza["segundo_bloqueado"] is True, traza
    actual = h.leer(owner, "SELECT clasificacion_id FROM gapto.tercero_clasificaciones WHERE tercero_id = %s "
                           "AND principal", (tid,))
    if traza["primero"] == "PRINCIPAL":
        assert (traza["PRINCIPAL"], traza["RAMA"]) == (OK, OK) and actual == [(b,)], traza
    else:
        assert (traza["RAMA"], traza["PRINCIPAL"]) == (OK, "CLASIFICACION_PRINCIPAL_NO_ELEGIBLE"), traza
        assert actual == [(otra,)], traza
    assert _enabled(owner, b) is False
