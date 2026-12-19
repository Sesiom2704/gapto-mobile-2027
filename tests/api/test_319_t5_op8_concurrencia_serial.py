# ============================================================
# GAPTO MOBILE 2027
# Fichero: test_319_t5_op8_concurrencia_serial.py
# Ruta: tests/api/test_319_t5_op8_concurrencia_serial.py
# Descripcion: F06 T5 · E5 op 8 minima · bateria SERIAL y determinista de concurrencia (CONTRATO_E5_OP8_MIN v0.2.3
#   §4 y §8.2, REP-05/06/08; CONTENCION v0.1.3 §5), FUERA de la suite general: solo con GAPTO_OP8_CONCURRENCIA=1.
#   Nunca en paralelo. Tecnica de test_190/test_197 (`_serie`): una conexion BARRERA retiene un lock que las dos
#   operaciones necesitan; se lanzan EN ORDEN, se OBSERVA que cada una espera (pg_blocking_pids, WM §12C.1) y se
#   libera. Oraculos comunes: nadie colgado, 0 reintentos 40P01/40001 (salvo el escenario de retry) y 0 deadlocks
#   nuevos; estado final equivalente al serial. Evidencia JSON por escenario en GAPTO_J2J3_EVIDENCIA.
# Version: 0.1.0 (F06 T5 E5 op 8 minima, parte B, B5)
# ============================================================

from __future__ import annotations

import logging
import os
import time
import uuid

import psycopg
import pytest

import f05_01_helpers as fh
import f05_05_helpers as x5
import f06_t5_op8_helpers as f
import vs01_api_helpers as h
from test_190_f05_j2j3_concurrencia_serial import _barrera_advisory, _barrera_fila, _cod, _serie

pytestmark = pytest.mark.skipif(os.getenv("GAPTO_OP8_CONCURRENCIA") != "1",
                                reason="bateria serial fuera de la suite general (GAPTO_OP8_CONCURRENCIA=1)")
LOGGER = "gapto.motor.transaccion"
PROPIEDAD_FOR_UPDATE = "SELECT id FROM gapto.entidades WHERE id = %s FOR UPDATE"
CUENTA_FOR_UPDATE = "SELECT id FROM gapto.cuentas WHERE id = %s FOR UPDATE"
TERCERO_FOR_UPDATE = "SELECT id FROM gapto.terceros WHERE id = %s FOR UPDATE"


def _deadlocks(espera: bool = False) -> int:
    with psycopg.connect(h.dsn(), autocommit=True) as c:
        if espera:
            time.sleep(1.1)
            c.execute("SELECT pg_stat_clear_snapshot()")
        return c.execute("SELECT deadlocks FROM pg_stat_database WHERE datname = current_database()").fetchone()[0]


@pytest.fixture(autouse=True)
def sin_reintentos_ni_deadlocks(request, caplog):
    caplog.set_level(logging.WARNING, logger=LOGGER)
    antes = _deadlocks()
    yield
    if "retry" not in request.node.name:
        reintentos = [r for r in caplog.records if r.name == LOGGER and getattr(r, "sqlstate", None)]
        assert not reintentos, [(r.getMessage(), r.sqlstate) for r in reintentos]
    assert _deadlocks(espera=True) == antes


def _en_orden(primero: str, pasos: dict) -> list:
    otro = next(k for k in pasos if k != primero)
    return [(primero, pasos[primero]), (otro, pasos[otro])]


def _ok(r) -> bool:
    return getattr(r, "status_code", None) == 200


def _sellos(e: f.Escena, op: str) -> int:
    return f.uno(e, "SELECT count(*) FROM gapto.auditoria WHERE datos_despues -> 'intencion' ->> 'operacion' = %s",
                 (op,))


# ================================================================== dos R / dos D / dos V (G-08-f2, G-08-u, G-08-s3)
@pytest.mark.parametrize("primero", ["A", "B"])
def test_dos_r_una_fianza_y_un_fianza_ya_existe(primero):
    e = f.escena()
    a, b = f.cuerpo_r(e), f.cuerpo_r(e, importe="500.00")
    barrera = _barrera_advisory(e.owner, "INVERSIONES")
    pasos = {"A": lambda: f.post(e, "", a), "B": lambda: f.post(e, "", b)}
    s = _serie(barrera, _en_orden(primero, pasos), f"OP8_dos_r_{primero}")
    segundo = "B" if primero == "A" else "A"
    assert _ok(s[primero]), s[primero].text
    assert (s[segundo].status_code, _cod(s[segundo])) == (409, "FIANZA_YA_EXISTE")
    assert f.conteos(e)["posiciones"] == 1 and _sellos(e, "FIANZA_R") == 1


@pytest.mark.parametrize("primero", ["A", "B"])
def test_dos_d_un_deposito(primero):
    e = f.escena()
    f.r_ok(e)
    a, b = f.cuerpo_d(e), f.cuerpo_d(e, importe="300.00")
    barrera = _barrera_advisory(e.owner, "INVERSIONES")
    s = _serie(barrera, _en_orden(primero, {"A": lambda: f.post(e, "/deposito", a),
                                            "B": lambda: f.post(e, "/deposito", b)}), f"OP8_dos_d_{primero}")
    segundo = "B" if primero == "A" else "A"
    assert _ok(s[primero]) and (s[segundo].status_code, _cod(s[segundo])) == (409, "DEPOSITO_YA_EXISTE")
    assert f.conteos(e)["posiciones"] == 2 and _sellos(e, "FIANZA_D") == 1


@pytest.mark.parametrize("primero", ["A", "B"])
def test_dos_v_que_juntas_superan_el_saldo(primero):
    e = f.escena()
    f.r_ok(e)
    f.d_ok(e)
    a, b = f.cuerpo_v(e, importe="300.00"), f.cuerpo_v(e, importe="200.00")
    barrera = _barrera_advisory(e.owner, "INVERSIONES")
    s = _serie(barrera, _en_orden(primero, {"A": lambda: f.post(e, "/recuperacion", a),
                                            "B": lambda: f.post(e, "/recuperacion", b)}), f"OP8_dos_v_{primero}")
    segundo = "B" if primero == "A" else "A"
    assert _ok(s[primero])
    # la segunda llega con una version de D ya desfasada (la V confirmada sube la version de D)
    assert (s[segundo].status_code, _cod(s[segundo])) in ((409, "VERSION_DESFASADA"),
                                                          (422, "RECUPERACION_SUPERA_DEPOSITO"))
    assert f.ficha(e)["deposito"]["saldo"] == ("150.00" if primero == "A" else "250.00")


@pytest.mark.parametrize("primero", ["A", "B"])
def test_dos_v_con_version_fresca_superan_el_saldo(primero):
    e = f.escena()
    f.r_ok(e)
    f.d_ok(e)
    version = f.ficha(e)["deposito"]["row_version"]
    a = {**f.cuerpo_v(e, importe="300.00"), "deposito_row_version": version}
    b = {**f.cuerpo_v(e, importe="200.00"), "deposito_row_version": version}
    barrera = _barrera_advisory(e.owner, "INVERSIONES")
    s = _serie(barrera, _en_orden(primero, {"A": lambda: f.post(e, "/recuperacion", a),
                                            "B": lambda: f.post(e, "/recuperacion", b)}), f"OP8_dos_v2_{primero}")
    segundo = "B" if primero == "A" else "A"
    assert _ok(s[primero]) and s[segundo].status_code == 409 and _cod(s[segundo]) == "VERSION_DESFASADA"


# ================================================================== misma intencion (replay concurrente / reutilizada)
def test_misma_intencion_concurrente_un_alta_y_un_replay():
    e = f.escena()
    cuerpo = f.cuerpo_r(e)
    barrera = _barrera_advisory(e.owner, "INVERSIONES")
    s = _serie(barrera, [("A", lambda: f.post(e, "", cuerpo)), ("B", lambda: f.post(e, "", cuerpo))],
               "OP8_misma_intencion")
    assert _ok(s["A"]) and _ok(s["B"])
    assert sorted([s["A"].json()["idempotente"], s["B"].json()["idempotente"]]) == [False, True]
    assert s["A"].json()["resultado"] == s["B"].json()["resultado"] and _sellos(e, "FIANZA_R") == 1


def test_misma_intencion_con_distinto_contenido():
    e = f.escena()
    cuerpo = f.cuerpo_r(e)
    otro = {**cuerpo, "importe": "601.00"}
    barrera = _barrera_advisory(e.owner, "INVERSIONES")
    s = _serie(barrera, [("A", lambda: f.post(e, "", cuerpo)), ("B", lambda: f.post(e, "", otro))],
               "OP8_misma_intencion_otro_contenido")
    assert _ok(s["A"]) and (s["B"].status_code, _cod(s["B"])) == (409, "IDENTIDAD_REUTILIZADA_CON_OTRA_INTENCION")


# ================================================================== R frente a la edicion del contrato (version)
@pytest.mark.parametrize("primero", ["fianza", "edicion"])
def test_r_frente_a_editar_el_contrato(primero):
    e = f.escena()
    cuerpo = f.cuerpo_r(e)
    edicion = {"intencion_id": str(uuid.uuid4()), "row_version_esperada": f.version_contrato(e), "notas": "editado"}
    barrera = _barrera_fila(e.owner, PROPIEDAD_FOR_UPDATE, (e.propiedad,))
    s = _serie(barrera, _en_orden(primero, {
        "fianza": lambda: f.post(e, "", cuerpo),
        "edicion": lambda: e.cli.post(f"/v1/contratos/{e.cid}/editar", json=edicion, headers=h.AUTH)}),
        f"OP8_r_edicion_{primero}")
    assert _ok(s["edicion"]), s["edicion"].text
    if primero == "fianza":
        assert _ok(s["fianza"]), s["fianza"].text
    else:
        assert (s["fianza"].status_code, _cod(s["fianza"])) == (409, "VERSION_DESFASADA")


# ================================================================== D/V frente al cambio de titularidad (C-PROP-03)
@pytest.mark.parametrize("primero", ["deposito", "titularidad"])
def test_d_frente_a_cambio_de_titularidad(primero):
    import f06_01_b1_helpers as b
    e = f.escena()
    f.r_ok(e)
    cuerpo = f.cuerpo_d(e)
    socio = b.tercero(e.cli, "Socia Eva", "PERSONA")
    prop = b.leer(e.cli, e.propiedad)
    cambio = b.cambio(prop, b.compartida([b.yo("50"), b.de(socio, "50")], desde="2026-11-20"))
    barrera = _barrera_fila(e.owner, PROPIEDAD_FOR_UPDATE, (e.propiedad,))
    s = _serie(barrera, _en_orden(primero, {
        "deposito": lambda: f.post(e, "/deposito", cuerpo),
        "titularidad": lambda: b.post(e.cli, f"/v1/propiedades/{e.propiedad}/titularidad", cambio)}),
        f"OP8_d_titularidad_{primero}")
    assert _ok(s["titularidad"]), s["titularidad"].text
    if primero == "deposito":
        assert _ok(s["deposito"]), s["deposito"].text
    else:
        assert (s["deposito"].status_code, _cod(s["deposito"])) == (422, "TITULARIDAD_CAMBIADA")


# ================================================================== V frente al cambio de capacidad (M4)
@pytest.mark.parametrize("primero", ["recuperacion", "capacidad"])
def test_v_frente_a_retirar_la_capacidad(primero):
    e = f.escena()
    f.r_ok(e)
    f.d_ok(e)
    cuerpo = f.cuerpo_v(e)
    version = f.uno(e, "SELECT row_version FROM gapto.cuentas WHERE id = %s", (e.cuenta,))
    barrera = _barrera_fila(e.owner, CUENTA_FOR_UPDATE, (e.cuenta,))
    s = _serie(barrera, _en_orden(primero, {
        "recuperacion": lambda: f.post(e, "/recuperacion", cuerpo),
        "capacidad": lambda: e.cli.post(f"/v1/cuentas/{e.cuenta}/capacidades/RECIBIR_INGRESO/desactivar",
                                        json={"row_version": version}, headers=h.AUTH)}), f"OP8_v_capacidad_{primero}")
    assert _ok(s["capacidad"]), s["capacidad"].text
    if primero == "recuperacion":
        assert _ok(s["recuperacion"]), s["recuperacion"].text
    else:
        assert (s["recuperacion"].status_code, _cod(s["recuperacion"])) == (422, "CUENTA_SIN_CAPACIDAD")


# ================================================================== M3 sobre R frente a D; M3 sobre D frente a V
@pytest.mark.parametrize("primero", ["m3", "deposito"])
def test_m3_sobre_r_frente_a_d(primero):
    e = f.escena()
    f.r_ok(e)
    cuerpo = f.cuerpo_d(e)
    pago = {"intencion_id": str(uuid.uuid4()), "importe": "10.00", "fecha": "2026-11-10", "cuenta_id": str(e.cuenta)}
    barrera = _barrera_advisory(e.owner, "INVERSIONES")
    s = _serie(barrera, _en_orden(primero, {
        "m3": lambda: e.cli.post(f"/v1/posiciones/{e.r_id}/pago", json=pago, headers=h.AUTH),
        "deposito": lambda: f.post(e, "/deposito", cuerpo)}), f"OP8_m3_r_d_{primero}")
    assert (s["m3"].status_code, _cod(s["m3"])) == (409, "FIANZA_NO_SE_SALDA_AQUI")
    assert _ok(s["deposito"]) and f.ficha(e)["fianza"]["saldo"] == "600.00"


@pytest.mark.parametrize("primero", ["m3", "recuperacion"])
def test_m3_sobre_d_frente_a_v(primero):
    e = f.escena()
    f.r_ok(e)
    f.d_ok(e)
    cuerpo = f.cuerpo_v(e)
    cobro = {"intencion_id": str(uuid.uuid4()), "importe": "10.00", "fecha": "2026-11-10", "cuenta_id": str(e.cuenta)}
    barrera = _barrera_advisory(e.owner, "INVERSIONES")
    s = _serie(barrera, _en_orden(primero, {
        "m3": lambda: e.cli.post(f"/v1/posiciones/{e.d_id}/cobro", json=cobro, headers=h.AUTH),
        "recuperacion": lambda: f.post(e, "/recuperacion", cuerpo)}), f"OP8_m3_d_v_{primero}")
    assert (s["m3"].status_code, _cod(s["m3"])) == (409, "FIANZA_NO_SE_SALDA_AQUI")
    assert _ok(s["recuperacion"]) and f.ficha(e)["deposito"]["saldo"] == "150.00"


# ================================================================== REP-05 / REP-06 (relectura del paso 9)
def test_rep_05_d_aparece_mientras_v_espera_inversiones():
    e = f.escena()
    f.r_ok(e)
    cd = f.cuerpo_d(e)
    cv = {"intencion_id": str(uuid.uuid4()), "importe": "100.00", "fecha": "2026-11-10", "cuenta_id": str(e.cuenta),
          "deposito_row_version": 1}
    barrera = _barrera_advisory(e.owner, "INVERSIONES")
    s = _serie(barrera, [("deposito", lambda: f.post(e, "/deposito", cd)),
                         ("recuperacion", lambda: f.post(e, "/recuperacion", cv))], "OP8_rep05")
    assert _ok(s["deposito"]), s["deposito"].text
    # V vio la D confirmada en la relectura (no DEPOSITO_INEXISTENTE); su version esperada ya es la de D
    r = s["recuperacion"]
    assert _ok(r) or (r.status_code, _cod(r)) == (409, "VERSION_DESFASADA"), r.text
    assert _cod(r) != "DEPOSITO_INEXISTENTE"


def test_rep_06_r_aparece_mientras_d_espera_inversiones():
    e = f.escena()
    cr, cd = f.cuerpo_r(e), f.cuerpo_d(e)
    barrera = _barrera_advisory(e.owner, "INVERSIONES")
    s = _serie(barrera, [("fianza", lambda: f.post(e, "", cr)), ("deposito", lambda: f.post(e, "/deposito", cd))],
               "OP8_rep06")
    assert _ok(s["fianza"]) and _ok(s["deposito"]), (s["fianza"].text, s["deposito"].text)


# ================================================================== REP-08 (orden efectivo del advisory)
def test_rep_08_reenvio_rechazado_reversible_y_original_confirma_despues():
    e = f.escena()
    f.r_ok(e)
    f.d_ok(e)
    cuerpo = f.cuerpo_v(e)
    version = f.uno(e, "SELECT row_version FROM gapto.cuentas WHERE id = %s", (e.cuenta,))
    r = e.cli.post(f"/v1/cuentas/{e.cuenta}/capacidades/RECIBIR_INGRESO/desactivar", json={"row_version": version},
                   headers=h.AUTH)
    assert r.status_code == 200, r.text
    reenvio = f.post(e, "/recuperacion", cuerpo)                     # adquiere primero: rechazo reversible
    assert (reenvio.status_code, _cod(reenvio)) == (422, "CUENTA_SIN_CAPACIDAD")
    version = f.uno(e, "SELECT row_version FROM gapto.cuentas WHERE id = %s", (e.cuenta,))
    r = e.cli.post(f"/v1/cuentas/{e.cuenta}/capacidades/RECIBIR_INGRESO/activar", json={"row_version": version},
                   headers=h.AUTH)
    assert r.status_code == 200, r.text
    original = f.post(e, "/recuperacion", cuerpo)                    # la original, demorada, confirma despues
    assert _ok(original) and original.json()["idempotente"] is False
    # un rechazo reversible NO prueba que la original no fuera a confirmar: el cliente no libera (M-14, Jest MOV)


# ================================================================== actor tras las raices (contrato con tercero nuevo)
def test_actor_del_organismo_alta_concurrente_con_un_contrato_que_lo_incluye():
    e = f.escena()
    f.r_ok(e)
    cd = f.cuerpo_d(e)
    import f06_02_03_helpers as c
    otra = c.propiedad(e.cli, nombre="Piso Atocha")
    alta = c.alta_cuerpo(otra, personas=[c.yo("PROPIETARIO", True), c.de(e.inquilino, "INQUILINO", True),
                                         c.de(e.organismo, "AVALISTA")])
    barrera = _barrera_fila(e.owner, TERCERO_FOR_UPDATE, (e.organismo,))
    s = _serie(barrera, [("contrato", lambda: c.post(e.cli, "/v1/intenciones/contrato-alquiler", alta)),
                         ("deposito", lambda: f.post(e, "/deposito", cd))], "OP8_actor_contrato")
    assert _ok(s["contrato"]), s["contrato"].text
    assert _ok(s["deposito"]), s["deposito"].text
    assert f.uno(e, "SELECT count(*) FROM gapto.actores_financieros WHERE tercero_id = %s", (e.organismo,)) == 1


# ================================================================== retry completo ante 40001 (protección residual)
def test_retry_completo_ante_40001_un_solo_agregado(monkeypatch, caplog):
    e = f.escena()
    import app.contratos.fianza as fz
    original = fz.componer_alta
    veces = {"n": 0}

    def con_fallo(*a, **k):
        veces["n"] += 1
        if veces["n"] == 1:
            raise psycopg.errors.SerializationFailure("fallo de serializacion inyectado")
        return original(*a, **k)

    monkeypatch.setattr(fz, "componer_alta", con_fallo)
    r = f.post(e, "", f.cuerpo_r(e))
    assert _ok(r), r.text
    assert veces["n"] == 2 and _sellos(e, "FIANZA_R") == 1 and f.conteos(e)["posiciones"] == 1
    assert [x.sqlstate for x in caplog.records if x.name == LOGGER and getattr(x, "sqlstate", None)] == ["40001"]
