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
# Version: 0.2.0 (F06 1217i B5-a CAT-CLAS, contrato B5 v0.5 O-B5-10 y O-B5-04a; N1, test que sostiene gate; RECTIFICA el dictamen 28, no es una
#   obligacion nueva: «no basta con comprobar codigos HTTP»). Cuatro escenarios con oraculo sobre las FILAS persistidas, en la misma tecnica
#   serial (dos sesiones reales, el segundo espera en el advisory):
#     (a) una sola ancla de CREATE por intencion_id (alta || la MISMA alta: una fila y una auditoria de alta);
#     (b) RAMA || RAMA sobre la misma raiz: estado final unico y cada fila cambia de version una sola vez;
#     (c) el resultado persistido coincide con el devuelto (cuerpo HTTP frente a la fila);
#     (d) sin duplicados por (owner, parent_id, nombre) tras la concurrencia de dos altas con el mismo nombre.
#   NO se ha ejecutado al escribirlo (1217i): los nombres de claves del cuerpo HTTP y los codigos de la segunda RAMA se confirman en la
#   primera tirada serial con GAPTO_CATCLAS_CONCURRENCIA=1; M-B5-09 (oraculo solo HTTP) lo ejerce el arnes de servidor f06_catclas.py.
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


# ================================================================== O-B5-10 (v0.2.0): oraculos sobre filas persistidas
def _auditorias_de_alta(owner, cid) -> int:
    return c.uno(owner, "SELECT count(*) FROM gapto.auditoria WHERE request_id = %s AND registro_id = %s", (cid, cid))


def _activas_con_nombre(owner, parent, nombre) -> int:
    if parent is None:
        return c.uno(owner, "SELECT count(*) FROM gapto.clasificaciones_tercero WHERE parent_id IS NULL AND nombre = %s AND enabled",
                     (nombre,))
    return c.uno(owner, "SELECT count(*) FROM gapto.clasificaciones_tercero WHERE parent_id = %s AND nombre = %s AND enabled",
                 (parent, nombre))


@pytest.mark.parametrize("orden", ORDENES)
def test_b5_a_una_sola_ancla_de_create_por_intencion(t, monkeypatch, caplog, orden):
    """O-B5-10 (a): dos altas CONCURRENTES de la MISMA intencion dejan una clasificacion y una sola auditoria de alta."""
    owner, cli = t
    nueva = uuid.uuid4()
    alta = lambda: ejecutar(owner, nueva, lambda s: ter.crear_clasificacion(  # noqa: E731
        s, clasificacion_id=nueva, nombre="Unica", parent_id=None))
    traza, _ = correr(monkeypatch, caplog, "catclas_b5a_a_misma_intencion", orden, ("ALTA1", alta, PAUSA), ("ALTA2", alta, PAUSA))
    assert traza["segundo_bloqueado"] is True, traza
    assert (traza["ALTA1"], traza["ALTA2"]) == (OK, OK), traza                       # la segunda es un replay idempotente
    assert h.leer(owner, "SELECT count(*) FROM gapto.clasificaciones_tercero WHERE id = %s", (nueva,)) == [(1,)]
    assert _auditorias_de_alta(owner, nueva) == 1, "una sola ancla de CREATE por intencion_id"


@pytest.mark.parametrize("orden", ORDENES)
def test_b5_b_rama_frente_a_rama_sobre_la_misma_raiz(t, monkeypatch, caplog, orden):
    """O-B5-10 (b): RAMA || RAMA. Estado final unico (todo desactivado) y cada fila sube de version UNA sola vez."""
    owner, cli = t
    r, a, b = _arbol(cli)
    antes = {x: _rv(owner, x) for x in (r, a, b)}
    v = antes[r]
    traza, _ = correr(monkeypatch, caplog, "catclas_b5b_rama_rama", orden,
                      ("RAMA1", _rama(owner, r, v), PAUSA), ("RAMA2", _rama(owner, r, v), PAUSA))
    assert traza["segundo_bloqueado"] is True, traza
    assert traza[traza["primero"]] == OK, traza
    assert all(_enabled(owner, x) is False for x in (r, a, b))
    assert {x: _rv(owner, x) for x in (r, a, b)} == {x: antes[x] + 1 for x in (r, a, b)}, "ninguna fila cambia dos veces"


def test_b5_c_el_resultado_persistido_coincide_con_el_devuelto(t):
    """O-B5-10 (c): el cuerpo devuelto por el alta es el que hay en la fila (no se comprueba solo el codigo HTTP)."""
    owner, cli = t
    i, cid = str(uuid.uuid4()), uuid.uuid4()
    r = c.post(cli, "/v1/clasificaciones-tercero", {"intencion_id": i, "nombre": "Coherente"})
    assert r.status_code == 200, r.text
    cuerpo = r.json()["clasificacion"]
    fila = h.leer(owner, "SELECT id, nombre, enabled, row_version, parent_id FROM gapto.clasificaciones_tercero WHERE id = %s",
                  (uuid.UUID(cuerpo["id"]),))
    assert len(fila) == 1 and str(fila[0][0]) == cuerpo["id"]
    assert fila[0][1] == cuerpo["nombre"] == "Coherente" and fila[0][2] is True and fila[0][4] is None
    if "row_version" in cuerpo:
        assert fila[0][3] == cuerpo["row_version"]
    del cid


@pytest.mark.parametrize("orden", ORDENES)
def test_b5_d_sin_duplicados_por_owner_padre_y_nombre(t, monkeypatch, caplog, orden):
    """O-B5-10 (d): dos altas con el mismo nombre bajo el mismo padre: una entra y la otra se rechaza; una sola fila activa."""
    owner, cli = t
    r, a, b = _arbol(cli)
    n1, n2 = uuid.uuid4(), uuid.uuid4()
    alta1 = lambda: ejecutar(owner, n1, lambda s: ter.crear_clasificacion(  # noqa: E731
        s, clasificacion_id=n1, nombre="Repetida", parent_id=b))
    alta2 = lambda: ejecutar(owner, n2, lambda s: ter.crear_clasificacion(  # noqa: E731
        s, clasificacion_id=n2, nombre="Repetida", parent_id=b))
    traza, _ = correr(monkeypatch, caplog, "catclas_b5d_sin_duplicados", orden, ("ALTA1", alta1, PAUSA), ("ALTA2", alta2, PAUSA))
    assert traza["segundo_bloqueado"] is True, traza
    assert traza[traza["primero"]] == OK and sorted([traza["ALTA1"], traza["ALTA2"]]) == sorted([OK, "CLASIFICACION_NOMBRE_REPETIDO"]), traza
    assert _activas_con_nombre(owner, b, "Repetida") == 1
