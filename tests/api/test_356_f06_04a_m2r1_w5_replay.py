# ============================================================
# GAPTO MOBILE 2027
# Fichero: test_356_f06_04a_m2r1_w5_replay.py
# Ruta: tests/api/test_356_f06_04a_m2r1_w5_replay.py
# Descripcion: F06-04a M2-R1 T1 (AJ-M2C-01, DICTAMEN_CIERRE_F06-04a_M2 P5.3; decision 05c): idempotencia de W5
#   (POST /v1/alquileres/prorroga) con la fecha OMITIDA. Defecto de d8246c3: el replay volvia a resolver el default
#   («un ano despues del fin previsto») sobre el contrato YA prorrogado y comparaba esa fecha con la sellada ->
#   IDENTIDAD_REUTILIZADA_CON_OTRA_INTENCION ante una peticion identica.
#   Oraculos (dictamen §10 AJ-M2C-01):
#     (a) fecha explicita, replay identico;            (b) fecha omitida, replay identico (FALLA en d8246c3);
#     (c) NULL explicito (el DTO lo admite: equivale a omitirla);
#     (d) respuesta perdida tras confirmar: el replay devuelve el MISMO resultado durable que la primera ejecucion;
#     (e) misma intencion con otro contenido -> IDENTIDAD_REUTILIZADA_CON_OTRA_INTENCION, 0 filas;
#     (f) replay despues de una segunda prorroga legitima (otra intencion): idempotente con SU resultado, sin tocar el
#         estado posterior;
#     (g) fin en febrero: bisiesto (29-02-2028 -> 28-02-2029) y no bisiesto (28-02-2027 -> 29-02-2028);
#     (h) en cada replay: huella completa del schema gapto IGUAL (0 previsiones, hechos, movimientos, incrementos de
#         row_version y auditoria nuevos).
#   La equivalencia de intenciones NO cambia: «misma intencion» = misma fecha resuelta + mismo motivo, con el default
#   resuelto sobre el fin previsto ANTERIOR sellado en la auditoria de la operacion original (no sobre el actual).
# Version: 0.1.0 (F06-04a M2-R1, mandato be1f2f4e…; decision 05c)
# ============================================================

from __future__ import annotations

import datetime as dt
import uuid

import pytest

import f06_02_03_helpers as c
import test_342_f06_04a_m2_b3_cobro as b3
import test_352_f06_04a_m2_b8_terminacion as b8
import test_355_f06_04a_m2_w5_prorroga as w5t
import vs01_api_helpers as h

URL = w5t.URL
OMITIDA = object()


def pedir(cli, m, fin=OMITIDA, *, intencion, motivo="Seguimos un ano mas"):
    cuerpo = {"intencion_id": str(intencion), "contrato_id": str(m.kid), "motivo": motivo}
    if fin is not OMITIDA:
        cuerpo["nueva_fecha_fin"] = fin                     # None -> JSON null explicito
    return cli.post(URL, json=cuerpo, headers=h.AUTH)


def sin_flag(cuerpo: dict) -> dict:
    return {k: v for k, v in cuerpo.items() if k != "idempotente"}


def confirmar(r) -> dict:
    assert r.status_code == 200, r.text
    assert r.json()["idempotente"] is False, r.text
    return r.json()


def replay_identico(cli, m, primera: dict, fin=OMITIDA, *, intencion, motivo="Seguimos un ano mas") -> dict:
    """(h) + (d): el reenvio no escribe NADA y devuelve el resultado durable de la primera ejecucion."""
    antes = c.huella()
    r = pedir(cli, m, fin, intencion=intencion, motivo=motivo)
    assert r.status_code == 200, r.text
    cuerpo = r.json()
    assert cuerpo["idempotente"] is True, r.text
    assert c.huella() == antes                                                   # (h)
    assert sin_flag(cuerpo) == sin_flag(primera)                                 # (d) resultado durable
    return cuerpo


# ------------------------------------------------------------------ (a) y (b)
def test_a_fecha_explicita_replay_identico():
    m = b3.M()                                                                   # fin 30-06-2027
    cli = m.cliente("2027-05-02T10:00:00")
    x = uuid.uuid4()
    primera = confirmar(pedir(cli, m, "2028-06-30", intencion=x))
    replay_identico(cli, m, primera, "2028-06-30", intencion=x)
    assert w5t.fin_previsto(m) == dt.date(2028, 6, 30)


def test_b_fecha_omitida_replay_identico():
    # Oraculo (b) del dictamen: FALLA en d8246c3 (IDENTIDAD_REUTILIZADA_CON_OTRA_INTENCION, 409).
    m = b3.M()
    cli = m.cliente("2027-05-02T10:00:00")
    x = uuid.uuid4()
    primera = confirmar(pedir(cli, m, intencion=x))
    assert primera["fecha_fin_prevista"] == "2028-06-30"
    replay_identico(cli, m, primera, intencion=x)
    assert w5t.fin_previsto(m) == dt.date(2028, 6, 30)                           # no se prorroga dos veces


# ------------------------------------------------------------------ (c) NULL explicito
def test_c_null_explicito_equivale_a_omitida_en_ambos_sentidos():
    m = b3.M()
    cli = m.cliente("2027-05-02T10:00:00")
    x = uuid.uuid4()
    primera = confirmar(pedir(cli, m, None, intencion=x))                       # null explicito
    assert primera["fecha_fin_prevista"] == "2028-06-30"
    replay_identico(cli, m, primera, None, intencion=x)                          # null -> null
    replay_identico(cli, m, primera, intencion=x)                                # null -> omitida
    replay_identico(cli, m, primera, "2028-06-30", intencion=x)                  # equivalencia vigente: misma fecha


# ------------------------------------------------------------------ (d) respuesta perdida, rama NO_CONGELADO
def test_d_respuesta_perdida_tras_confirmar_devuelve_el_resultado_durable():
    # Fin 15-06-2027 (medio mes): el default daria 15-06-2028, que W5 rechaza (fin el 15), asi que la rama con
    # resultado rico (completada + tramo nuevo) se ejercita con fecha explicita; el caso omitido es (b)/(f)/(g).
    m, cli = w5t.escena()
    x = uuid.uuid4()
    primera = confirmar(pedir(cli, m, "2028-06-30", intencion=x))                # la respuesta «se pierde»
    assert primera["rama"] == "NO_CONGELADO" and primera["completada"] and len(primera["nuevas"]) == 12
    cuerpo = replay_identico(cli, m, primera, "2028-06-30", intencion=x)
    assert cuerpo["completada"] == primera["completada"] and sorted(cuerpo["nuevas"]) == sorted(primera["nuevas"])


# ------------------------------------------------------------------ (e) misma intencion con otro contenido
@pytest.mark.parametrize("cambio", ["fecha", "motivo"])
def test_e_misma_intencion_con_otro_contenido(cambio):
    m = b3.M()
    cli = m.cliente("2027-05-02T10:00:00")
    x = uuid.uuid4()
    confirmar(pedir(cli, m, intencion=x))
    antes = c.huella()
    if cambio == "fecha":
        r = pedir(cli, m, "2028-07-31", intencion=x)
    else:
        r = pedir(cli, m, intencion=x, motivo="Otro motivo")
    b8.rechazo(r, "IDENTIDAD_REUTILIZADA_CON_OTRA_INTENCION")
    assert c.huella() == antes


# ------------------------------------------------------------------ (f) replay tras una segunda prorroga legitima
def test_f_replay_tras_una_segunda_prorroga_legitima():
    m = b3.M()
    cli = m.cliente("2027-05-02T10:00:00")
    x, y = uuid.uuid4(), uuid.uuid4()
    px = confirmar(pedir(cli, m, intencion=x))
    assert px["fecha_fin_prevista"] == "2028-06-30"
    py = confirmar(pedir(cli, m, intencion=y))                                   # evolucion legitima posterior
    assert py["fecha_fin_prevista"] == "2029-06-30"
    replay_identico(cli, m, px, intencion=x)                                     # X conserva SU resultado
    replay_identico(cli, m, py, intencion=y)
    assert w5t.fin_previsto(m) == dt.date(2029, 6, 30)                           # el estado posterior no se toca


def test_f_replay_tras_una_terminacion_legitima():
    # Otra evolucion legitima: el contrato se termina despues de la prorroga. El replay recupera la operacion ya
    # confirmada (no CONTRATO_NO_VIGENTE) y no escribe nada.
    m = b3.M()
    cli = m.cliente("2027-05-02T10:00:00")
    x = uuid.uuid4()
    px = confirmar(pedir(cli, m, intencion=x))
    cli2 = m.cliente("2027-08-01T10:00:00")
    t = b8.terminar(cli2, m, "2027-07-31")
    assert t.status_code == 200, t.text
    replay_identico(cli2, m, px, intencion=x)
    # una intencion NUEVA sobre el contrato terminado sigue rechazandose
    b8.rechazo(pedir(cli2, m, intencion=uuid.uuid4()), "CONTRATO_NO_VIGENTE")


# ------------------------------------------------------------------ (g) febrero
@pytest.mark.parametrize("fin, esperado", [("2027-02-28", "2028-02-29"),          # no bisiesto -> bisiesto
                                           ("2028-02-29", "2029-02-28")])         # bisiesto -> no bisiesto
def test_g_febrero_bisiesto_y_no_bisiesto(fin, esperado):
    m = b3.M(fin=fin)
    cli = m.cliente("2027-01-02T10:00:00")
    x = uuid.uuid4()
    primera = confirmar(pedir(cli, m, intencion=x))
    assert primera["fecha_fin_prevista"] == esperado
    replay_identico(cli, m, primera, intencion=x)
    replay_identico(cli, m, primera, esperado, intencion=x)
    assert w5t.fin_previsto(m) == dt.date.fromisoformat(esperado)
