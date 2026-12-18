# ============================================================
# GAPTO MOBILE 2027
# Fichero: test_392_f06_saud1_b3_we13_pago_concurrente.py
# Ruta: tests/api/test_392_f06_saud1_b3_we13_pago_concurrente.py
# Descripcion: S-AUD-1 fase 1 · B3 · H-09b (Paso 0 B3-0912L-A3-23 y B3-CTR-05). Pago CONCURRENTE de una cuota
#   objetivo de W-E13 y arista de locks cuenta -> financiacion frente al pago de cuota (W-HIP-02), con interleaving
#   CONTROLADO y determinista en los dos sentidos (contrato tanda A v0.2.2 C-05 y §A3.3 W-E13; mandato 0912L A3
#   punto 4; WM §12C.1). Hasta a0fa1d0 solo se probaba en serie (T374:578).
#   Patron de T382 (D22): T1 ejecuta su writer real y se detiene en la barrera DESPUES de escribir y auditar, antes del
#   COMMIT (espia de auditoria_repository.registrar en el hilo de T1); T2 arranca; se exige, por pg_blocking_pids, que
#   T2 quede ESPERANDO un lock retenido por T1 (no un sleep: se sondea el estado del catalogo hasta verlo o agotar el
#   plazo); se libera T1; se examinan los dos resultados y el estado final. Sin deadlock (40P01) en ningun sentido.
#   - Sentido A (W-E13 primero, desde la cuota 1 con cuenta nueva): el pago de la cuota 1 por la cuenta actual espera
#     en la cuenta (FOR SHARE de E13 frente a FOR NO KEY UPDATE del pago). Con la version previa: VERSION_DESFASADA
#     sin efectos. Con la version posterior a E13: paga la cuota 1 sobre el calendario ya cambiado (lee lo confirmado).
#   - Sentido B (pago primero): W-E13 espera en la cuenta retenida por el pago. Con la version previa:
#     VERSION_DESFASADA sin escribir. Con la version posterior al pago: la relectura bajo lock ve la cuota 1 PAGADA,
#     no la toca (no_cambiadas PAGADA) y cambia 2..360.
#   Todo como gapto_runtime con RLS (UnidadDeTrabajo) salvo los fixtures y la observacion de pg_locks/pg_stat_activity
#   (superusuario del cluster desechable, solo lectura). Si una variante falla por el producto, queda ROJA (fase 2).
#   Datos sinteticos.
# Version: 0.1.0 (F06 S-AUD-1 fase 1 · B3 · H-09b; decision 13j-2; solo pruebas)
# Version: 0.1.1 (F06 S-AUD-1 fase 1 · B3): ejecutar_con_traza para leer los reintentos de la UdT (error del arnes
#   en la tirada t1: ejecutar devuelve el valor, no el Resultado).
# ============================================================
from __future__ import annotations

import threading
import time
import uuid

import psycopg
import pytest

import f05_05_helpers as x5
import f06_01_b1_helpers as b
import f06_01_b2_helpers as c2
import vs01_api_helpers as h
from test_293_f06_01h_pago_cuota import LabPago

from app.core.contexto import ContextoOperacion
from app.patrimonio.completitud import Rechazo

ESPERA_MAX_S = 30.0
ULTIMA = 360


@pytest.fixture()
def lab():
    return LabPago()


# ------------------------------------------------------------------ writers reales en su UdT
def _ejecutar(owner, intencion: uuid.UUID, operacion, pids: dict, clave: str):
    def op(s):
        pids[clave] = s.conexion.info.backend_pid
        return operacion(s)
    return c2.unidad().ejecutar_con_traza(ContextoOperacion.de_usuario(owner, request_id=intencion), op,
                                          nombre=f"SAUD1 B3 {clave}")


def _op_e13(lab, intencion: uuid.UUID, version: int, cuenta: uuid.UUID):
    from app.patrimonio import cuenta_cargo as cc
    return lambda s: cc.cambiar(s, financiacion_id=lab.f, intencion_id=intencion, row_version=version,
                                desde_cuota=1, cuenta_id=cuenta)


def _op_pago(lab, intencion: uuid.UUID, version: int):
    from app.hipotecas import pago
    from app.hipotecas.dto import PagoCuota
    peticion = PagoCuota(**lab.cuerpo(intencion=intencion, version=version)).model_dump()
    return lambda s: pago.pagar(s, financiacion_id=lab.f, numero=1, peticion=peticion, reloj=x5.reloj(b.RELOJ))


def _bloqueado_por(obs: psycopg.Connection, pid: int | None, por: int | None) -> tuple[str, str] | None:
    """(wait_event_type, locktype esperado) si `pid` esta esperando un lock que retiene `por`."""
    if pid is None or por is None:
        return None
    fila = obs.execute("SELECT %s = ANY (pg_blocking_pids(%s)), (SELECT wait_event_type FROM pg_stat_activity "
                       "WHERE pid = %s), (SELECT string_agg(locktype, ',') FROM pg_locks WHERE pid = %s AND NOT "
                       "granted)", (por, pid, pid, pid)).fetchone()
    return (fila[1], fila[2]) if fila[0] else None


def _interleaving(monkeypatch, owner, t1, t2) -> dict:
    """T1 (intencion i1) se detiene tras su primera auditoria (escrito, sin COMMIT); arranca T2 (i2); se sondea hasta
    ver a T2 esperando un lock de T1; se libera T1. Devuelve resultados, pids y la espera observada."""
    from app.repositories import auditoria_repository as aud
    real = aud.registrar
    en_barrera, soltar = threading.Event(), threading.Event()
    hilo_t1: dict[str, int] = {}

    def registrar(sesion, **kw):
        salida = real(sesion, **kw)
        if threading.get_ident() == hilo_t1.get("id") and not en_barrera.is_set():
            en_barrera.set()
            assert soltar.wait(ESPERA_MAX_S * 2), "T1 no fue liberado"
        return salida

    monkeypatch.setattr(aud, "registrar", registrar)
    res: dict[str, object] = {}
    pids: dict[str, int] = {}

    def correr(clave, intencion, operacion):
        if clave == "t1":
            hilo_t1["id"] = threading.get_ident()
        try:
            res[clave] = _ejecutar(owner, intencion, operacion, pids, clave)
        except Exception as exc:  # noqa: BLE001 - el resultado se examina fuera del hilo
            res[clave] = exc

    h1 = threading.Thread(target=correr, args=("t1", *t1), daemon=True)
    h1.start()
    assert en_barrera.wait(ESPERA_MAX_S), f"T1 no llego a la barrera: {res.get('t1')!r}"
    h2 = threading.Thread(target=correr, args=("t2", *t2), daemon=True)
    h2.start()
    espera, limite = None, time.monotonic() + ESPERA_MAX_S
    with psycopg.connect(h.dsn(), autocommit=True) as obs:
        while time.monotonic() < limite and h2.is_alive():
            espera = _bloqueado_por(obs, pids.get("t2"), pids.get("t1"))
            if espera is not None:
                break
            time.sleep(0.05)                                     # sondeo del catalogo, no sincronizacion
    soltar.set()
    h1.join(ESPERA_MAX_S)
    h2.join(ESPERA_MAX_S)
    assert not h1.is_alive() and not h2.is_alive(), "hilos colgados"
    return {"t1": res.get("t1"), "t2": res.get("t2"), "espera": espera}


# ------------------------------------------------------------------ estado
def _version(lab) -> int:
    return lab.sql("SELECT row_version FROM gapto.entidades WHERE id = %s", (lab.f,))[0][0]


def _cuotas(lab) -> dict[int, tuple]:
    """numero -> (estado de la prevision, cuenta esperada, tiene prevision_hechos)."""
    return {n: (e, c, t) for n, e, c, t in lab.sql(
        "SELECT q.numero_cuota, p.estado, p.cuenta_salida_esperada_id, EXISTS (SELECT 1 FROM gapto.prevision_hechos "
        "ph WHERE ph.prevision_id = p.id) FROM gapto.financiacion_cuotas q JOIN gapto.previsiones p ON "
        "p.id = q.prevision_id WHERE q.financiacion_entidad_id = %s", (lab.f,))}


def _hechos(lab, intencion: uuid.UUID) -> int:
    return lab.sql("SELECT count(*) FROM gapto.hechos_financieros WHERE id = %s", (intencion,))[0][0]


def _auditorias(lab, intencion: uuid.UUID) -> int:
    return lab.sql("SELECT count(*) FROM gapto.auditoria WHERE request_id = %s", (intencion,))[0][0]


def _valor(r):
    assert not isinstance(r, Exception), repr(r)
    assert not r.traza.fallidos, f"reintento de la UdT (deadlock o serializacion): {r.traza.fallidos}"
    return r.valor


def _preparar(lab):
    nueva = h.crear_cuenta(lab.owner, [(lab.actor, 100)], capacidades=("PAGAR_GASTO",))
    v0 = _version(lab)
    antes = _cuotas(lab)
    assert antes[1] == ("ABIERTA", lab.cd, False) and {c for _e, c, _t in antes.values()} == {lab.cd}
    return nueva, v0


# ================================================================== sentido A: W-E13 primero
@pytest.mark.parametrize("version_pago", ["previa", "posterior"])
def test_h09b_e13_primero_el_pago_de_la_cuota_objetivo_espera(lab, monkeypatch, version_pago):
    nueva, v0 = _preparar(lab)
    ie, ip = uuid.uuid4(), uuid.uuid4()
    vp = v0 if version_pago == "previa" else v0 + 1
    o = _interleaving(monkeypatch, lab.owner, (ie, _op_e13(lab, ie, v0, nueva)), (ip, _op_pago(lab, ip, vp)))
    assert o["espera"] is not None, "el pago no espero ningun lock de W-E13 (arista cuenta -> financiacion ausente)"
    assert o["espera"][0] == "Lock", o["espera"]
    e13 = _valor(o["t1"])
    assert not isinstance(e13, Rechazo), e13
    assert e13.actualizadas == list(range(1, ULTIMA + 1)) and e13.no_cambiadas == []
    pago = _valor(o["t2"])
    final = _cuotas(lab)
    assert all(final[n][1] == nueva for n in range(1, ULTIMA + 1))                 # E13 confirmado entero
    assert _auditorias(lab, ie) == 1
    if version_pago == "previa":
        assert isinstance(pago, Rechazo) and pago.codigo == "VERSION_DESFASADA", pago
        assert final[1] == ("ABIERTA", nueva, False) and _hechos(lab, ip) == 0 and _auditorias(lab, ip) == 0
        assert _version(lab) == v0 + 1
    else:
        assert not isinstance(pago, Rechazo), pago                                  # lee lo confirmado por E13
        assert pago["idempotente"] is False and pago["hipoteca"]["cuotas"][0]["estado"] == "PAGADA"
        assert final[1] == ("REALIZADA", nueva, True) and _hechos(lab, ip) == 1
        assert all(final[n][0] == "ABIERTA" for n in range(2, ULTIMA + 1))
        assert _version(lab) == v0 + 2


# ================================================================== sentido B: pago primero
@pytest.mark.parametrize("version_e13", ["previa", "posterior"])
def test_h09b_pago_primero_w_e13_espera_y_no_toca_la_pagada(lab, monkeypatch, version_e13):
    nueva, v0 = _preparar(lab)
    ie, ip = uuid.uuid4(), uuid.uuid4()
    ve = v0 if version_e13 == "previa" else v0 + 1
    o = _interleaving(monkeypatch, lab.owner, (ip, _op_pago(lab, ip, v0)), (ie, _op_e13(lab, ie, ve, nueva)))
    assert o["espera"] is not None, "W-E13 no espero ningun lock del pago (arista cuenta -> financiacion ausente)"
    assert o["espera"][0] == "Lock", o["espera"]
    pago = _valor(o["t1"])
    assert not isinstance(pago, Rechazo), pago
    e13 = _valor(o["t2"])
    final = _cuotas(lab)
    assert final[1] == ("REALIZADA", lab.cd, True) and _hechos(lab, ip) == 1        # la pagada no cambia nunca
    if version_e13 == "previa":
        assert isinstance(e13, Rechazo) and e13.codigo == "VERSION_DESFASADA", e13
        assert {final[n] for n in range(2, ULTIMA + 1)} == {("ABIERTA", lab.cd, False)}
        assert _auditorias(lab, ie) == 0 and _version(lab) == v0 + 1
    else:
        assert not isinstance(e13, Rechazo), e13                                    # relectura bajo lock
        assert e13.actualizadas == list(range(2, ULTIMA + 1))
        assert e13.no_cambiadas == [{"numero": 1, "motivo": "PAGADA"}]
        assert all(final[n] == ("ABIERTA", nueva, False) for n in range(2, ULTIMA + 1))
        assert _auditorias(lab, ie) == 1 and _version(lab) == v0 + 2
