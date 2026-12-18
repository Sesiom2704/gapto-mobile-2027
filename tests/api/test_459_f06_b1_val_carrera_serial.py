# ============================================================
# GAPTO MOBILE 2027
# Fichero: test_459_f06_b1_val_carrera_serial.py
# Ruta: tests/api/test_459_f06_b1_val_carrera_serial.py
# Descripcion: F06 TU-F06 · B1-VAL (N1; contrato v0.4 §6.4 y §7.4, R-5e; AJ-C61-01). Carrera de alta con
#   intercalado controlado: camino (b) de C-PROP-01 (replay tras la UniqueViolation). SERIAL, con COMMIT real,
#   fuera de la suite general: solo con GAPTO_B1_CONCURRENCIA=1 (base desechable), con la tecnica de
#   test_237::test_b1_m30 (doble del 0P, hilos y barreras con limite de espera, sin sleep):
#     (1) ALTA-A pausa tras insertar_propiedad; ALTA-B (misma intencion y contenido) queda bloqueada en la PK;
#         se libera A, que confirma.
#     (2) Un envoltorio de servicio._replay actua SOLO en la segunda llamada del hilo B (la de la recuperacion):
#         antes de devolver el resultado original, una conexion de laboratorio (gapto_owner con tenant) inserta y
#         confirma dos MERCADO de la propiedad, misma fecha <= hoy, en orden inverso (V_A: UUID mayor, t1; V_B:
#         UUID menor, t2 > t1) y lee la huella H_A; ahi tambien se afirma (PRECONDICION R-5e) el tenant y el rol
#         `gapto_runtime` de la sesion de B.
#     (3) Tras confirmar B se lee H3.
#   ORACULO R-5e: A idempotente false; B Resultado idempotente true; propiedad.id = intencion; valor_estimado.id =
#   V_B (regla nueva; con la antigua seria V_A: M-VAL-01 lo discrimina); historico por UUID = V_A; fecha_consulta =
#   hoy; UNA auditoria raiz; H_A = H3 (0 escrituras de B) y 0 interbloqueos. Si el envoltorio no se ejecuta en la
#   segunda llamada: falla con PRECONDICION R-5e (nunca se salta).
# Version: 0.1.0 (F06 TU-F06 · B1-VAL; contrato v0.4; tarea 1217i BVAL [F06-37]): fichero nuevo. SIN EJECUTAR en su
#   elaboracion.
# ============================================================

from __future__ import annotations

import datetime as dt
import os
import threading
import uuid

import pytest

import f06_01_b1_helpers as b
import vs01_api_helpers as h
from app.core.contexto import ContextoOperacion
from app.propiedades import repositorio as repo
from app.propiedades import servicio as serv
from test_237_f06_01_b1r_intencion_concurrente_serial import (  # noqa: E402  (utilidades de la bateria serial)
    RELOJ, auditorias_raiz, deadlocks, esperar_bloqueado, unidad)

pytestmark = pytest.mark.skipif(os.getenv("GAPTO_B1_CONCURRENCIA") != "1",
                                reason="bateria serial fuera de la suite general (GAPTO_B1_CONCURRENCIA=1)")

TABLAS_H = ("entidades", "propiedades", "entidad_participaciones", "actores_financieros", "auditoria",
            "propiedad_valoraciones")


def test_r5e_carrera_de_alta_camino_b_con_vista_recalculada(monkeypatch):
    owner, _, cli = b.entorno()
    i = uuid.uuid4()
    monkeypatch.setattr(serv, "bloquear_intencion_propiedad", lambda sesion, intencion_id: None)  # doble del 0P
    llego, sigue = threading.Event(), threading.Event()
    original_ins = repo.insertar_propiedad

    def pausa(sesion, **kw):
        original_ins(sesion, **kw)
        if threading.current_thread().name == "ALTA-A" and not llego.is_set():
            llego.set()
            sigue.wait(60)
    monkeypatch.setattr(repo, "insertar_propiedad", pausa)

    va, vb = uuid.UUID("f" + str(uuid.uuid4())[1:]), uuid.UUID("0" + str(uuid.uuid4())[1:])
    estado: dict = {"llamadas_b": 0, "ejecutado": False, "pre": [], "h_a": None}
    original_replay = serv._replay

    def envoltorio(sesion, *args, **kw):
        if threading.current_thread().name != "ALTA-B":
            return original_replay(sesion, *args, **kw)
        estado["llamadas_b"] += 1
        if estado["llamadas_b"] != 2:  # solo la segunda llamada del hilo B (la de la recuperacion tras la PK)
            return original_replay(sesion, *args, **kw)
        resultado = original_replay(sesion, *args, **kw)  # el resultado original, antes de devolverlo
        try:
            ctx = sesion.conexion.execute("SELECT current_setting('gapto.owner_user_id', true), current_user").fetchone()
            estado["pre"] += [ctx[0] == str(owner), ctx[1] == "gapto_runtime"]
            for vid, valor, t in ((va, "700", "2026-09-01 10:00:00+00"), (vb, "800", "2026-09-01 11:00:00+00")):
                h.como_owner(owner, "INSERT INTO gapto.propiedad_valoraciones (id, propiedad_entidad_id, "
                                    "fecha_valoracion, valor_total, moneda, metodo, created_at) VALUES "
                                    "(%s, %s, '2026-09-01', %s, 'EUR', 'MERCADO', %s::timestamptz)", (vid, i, valor, t))
            estado["h_a"] = b.huella(TABLAS_H)
            estado["ejecutado"] = True
        except Exception as exc:  # pragma: no cover - se informa en la asercion
            estado["error"] = repr(exc)
        return resultado
    monkeypatch.setattr(serv, "_replay", envoltorio)

    d0 = deadlocks()
    reloj = lambda: RELOJ  # noqa: E731
    alta = lambda s: serv.alta(s, entidad_id=i, nombre="Piso R-5e", datos={"tipo_propiedad": "VIVIENDA"},  # noqa: E731
                               modo="SOLO_MIA", desde=dt.date(2026, 1, 1), partes=None, reloj=reloj)
    res: dict = {}

    def correr(nombre):
        try:
            res[nombre] = unidad("b1v_" + nombre).ejecutar(ContextoOperacion.de_usuario(owner, request_id=i), alta,
                                                          nombre="test_459 R-5e")
        except Exception as exc:  # pragma: no cover
            res[nombre] = repr(exc)
    ha = threading.Thread(target=correr, args=("ALTA-A",), name="ALTA-A", daemon=True)
    hb = threading.Thread(target=correr, args=("ALTA-B",), name="ALTA-B", daemon=True)
    try:
        ha.start()
        assert llego.wait(30), "PRECONDICION R-5e: ALTA-A no llego a la pausa"
        hb.start()
        esperar_bloqueado("b1v_ALTA-B")   # B espera en la PK (insercion de la misma clave en vuelo)
    finally:
        sigue.set()
    ha.join(60)
    hb.join(60)
    h3 = b.huella(TABLAS_H)

    assert estado["ejecutado"] and estado["llamadas_b"] == 2 and "error" not in estado, \
        f"PRECONDICION R-5e: el envoltorio no actuo en la segunda llamada de B: {estado}"
    assert estado["pre"] == [True, True], f"PRECONDICION R-5e: tenant o rol de la sesion de B: {estado['pre']}"
    ra, rb = res.get("ALTA-A"), res.get("ALTA-B")
    assert isinstance(ra, serv.Resultado) and isinstance(rb, serv.Resultado), f"PRECONDICION R-5e: {ra!r} {rb!r}"
    filas = h.leer(owner, "SELECT id, fecha_valoracion FROM gapto.propiedad_valoraciones WHERE propiedad_entidad_id = %s",
                   (i,))
    assert max((f[1], str(f[0])) for f in filas)[1] == str(va), "PRECONDICION R-5e: el historico por UUID debe ser V_A"
    assert ra.idempotente is False and rb.idempotente is True, f"ORACULO R-5e: A={ra.idempotente} B={rb.idempotente}"
    p = rb.propiedad
    assert str(p["id"]) == str(i), "ORACULO R-5e: propiedad.id = intencion"
    assert str(p["valor_estimado"]["id"]) == str(vb), f"ORACULO R-5e: valor_estimado = V_B (regla nueva): {p['valor_estimado']}"
    assert p["fecha_consulta"] == RELOJ.date(), "ORACULO R-5e: fecha_consulta = hoy"
    assert len(auditorias_raiz(owner, i)) == 1, "ORACULO R-5e: una auditoria raiz"
    assert estado["h_a"] == h3, "ORACULO R-5e: H_A = H3 (B no escribio nada)"
    assert deadlocks() - d0 == 0, "ORACULO R-5e: 0 interbloqueos"
