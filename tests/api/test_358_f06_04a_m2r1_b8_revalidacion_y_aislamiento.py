# ============================================================
# GAPTO MOBILE 2027
# Fichero: test_358_f06_04a_m2r1_b8_revalidacion_y_aislamiento.py
# Ruta: tests/api/test_358_f06_04a_m2r1_b8_revalidacion_y_aislamiento.py
# Descripcion: F06-04a M2-R1 (mandato be1f2f4e…):
#   T3 · AJ-M2C-03 (DICTAMEN_CIERRE_F06-04a_M2 P2.3): discriminante de la REVALIDACION del conjunto de W6 (B8) bajo la
#     regla FU (`ConjuntoCambiado`, reintento completo). La carrera F de test_350 (cobro de una POSTERIOR) no la
#     discrimina: aunque se suprima, el paso 7-8 de W6 relee la foto bajo los locks y `recalcular_futuras` devuelve la
#     posterior cobrada en `requieren_revision` -> T-1 por otra barrera (sondeo M2-R1: mutante VIVO). Aqui el cobro
#     concurrente es del ULTIMO mes y la terminacion es el dia 15: la decision T-2 (mes congelado cuyo esperado no
#     cuadra) SOLO se toma con la foto revalidada.
#       A-primero (cobro gana; W6 espera en la regla FU): W6 detecta el conjunto cambiado, reintenta (40001 >= 1) y
#         rechaza TERMINACION_MES_CONGELADO; estado final: el cobro (1 vinculo), marzo ABIERTA congelada por 380,00,
#         sin fin real, sin excepcion de marzo, version del contrato intacta.
#       B-primero (W6 gana): la terminacion se confirma (marzo 190,00, posteriores CANCELADAS) y el cobro, con la
#         version que conocia, se rechaza VERSION_DESFASADA, sin hecho.
#     Serial (GAPTO_M2_CONCURRENCIA=1), arnes de test_205 (dos conexiones reales, espera demostrada en pg_locks).
#   T4 · AJ-M2C-04 (P2.3): W5 y W6 bajo un aislamiento distinto de READ COMMITTED (REPEATABLE READ, SERIALIZABLE) se
#     rechazan (AislamientoNoAdmitido, que la UdT eleva como ErrorMotor INTERNO) ANTES de cualquier escritura de
#     negocio: huella completa del schema intacta; control en READ COMMITTED: la misma operacion si escribe.
# Version: 0.1.0 (F06-04a M2-R1, mandato be1f2f4e…; decision 05c)
# ============================================================

from __future__ import annotations

import datetime as dt
import decimal
import os
import uuid
from contextlib import contextmanager

import psycopg
import pytest

import f06_02_03_helpers as c
import test_342_f06_04a_m2_b3_cobro as b3
import test_352_f06_04a_m2_b8_terminacion as b8
import test_355_f06_04a_m2_w5_prorroga as w5t
import vs01_api_helpers as h
from app.alquileres import cobro as w2
from app.alquileres import periodos
from app.alquileres import prorroga as w5
from app.alquileres import repositorio as repo_alq
from app.alquileres import terminacion as w6
from app.core.contexto import ContextoOperacion
from app.core.errores import ErrorMotor
from app.core.unidad_trabajo import UnidadDeTrabajo
from app.repositories import reglas_repository as repo_reglas
from test_205_f05_06_m5_concurrencia_serial import OK, ORDENES, correr  # arnes comun (sin tests)

D = decimal.Decimal
MAR = dt.date(2027, 3, 1)
PT_REGLA = (repo_reglas, "bloquear_regla")
PT_REGLA_FU = (repo_alq, "bloquear_regla_fu")


def ctx(owner) -> ContextoOperacion:
    return ContextoOperacion.de_usuario(owner, request_id=uuid.uuid4())


def unidad(isolation=None) -> UnidadDeTrabajo:
    @contextmanager
    def _abrir():
        with psycopg.connect(h.dsn()) as conexion:
            if isolation is not None:
                conexion.isolation_level = isolation                     # el BEGIN de la UdT abre con este nivel
            yield conexion

    return UnidadDeTrabajo(_abrir, rol_runtime="gapto_runtime")


def estado(m, pid):
    return c.uno(m.owner, "SELECT estado FROM gapto.previsiones WHERE id = %s", (pid,))


def version_contrato(m):
    return c.uno(m.owner, "SELECT row_version FROM gapto.entidades WHERE id = %s", (m.kid,))


# ------------------------------------------------------------------ T3 · revalidacion de W6 (serial)
@pytest.mark.skipif(os.getenv("GAPTO_M2_CONCURRENCIA") != "1",
                    reason="bateria serial fuera de la suite general (GAPTO_M2_CONCURRENCIA=1)")
@pytest.mark.parametrize("orden", ORDENES)
def test_t3_revalidacion_w6_frente_a_cobro_del_ultimo_mes(monkeypatch, caplog, orden):
    m = b3.M()                                                                   # 380,00; fin previsto 30-06-2027
    pid = m.prevision(MAR)
    rv_contrato = version_contrato(m)
    c_cobro, c_w6 = ctx(m.owner), ctx(m.owner)
    datos_cobro = w2.DatosCobro(contrato_id=m.kid, prevision_id=pid, prevision_row_version=m.version(pid),
                                cuenta_id=m.comp, fecha_cobro=dt.date(2027, 3, 10), importe=D("100.00"),
                                obligaciones=())
    cobro = lambda: unidad().ejecutar(c_cobro, lambda s: w2.cobrar_renta(
        s, c_cobro, intencion_id=uuid.uuid4(), datos=datos_cobro, reloj=b3.x5.reloj("2027-03-10T10:00:00")),
        nombre="test W2")
    datos_w6 = w6.DatosTerminacion(fecha_fin_real=dt.date(2027, 3, 15), motivo="carrera T-2", confirmada=True)
    terminar = lambda: unidad().ejecutar(c_w6, lambda s: w6.terminar(
        s, c_w6, contrato_id=m.kid, intencion_id=uuid.uuid4(), datos=datos_w6,
        reloj=b3.x5.reloj("2027-03-16T10:00:00")), nombre="test W6")
    t = correr(monkeypatch, caplog, "T3-W2-ultimo-mes-W6", orden, ("A", cobro, PT_REGLA), ("B", terminar, PT_REGLA_FU))
    hechos = c.uno(m.owner, "SELECT count(*) FROM gapto.prevision_hechos WHERE prevision_id = %s", (pid,))
    f = w5t.foto(m)
    if orden == "A-primero":
        assert (t["A"], t["B"]) == (OK, "TERMINACION_MES_CONGELADO"), t
        assert t["reintentos_40001"] >= 1, ("W6 no revalido el conjunto bajo la regla FU", t)
        assert hechos == 1 and f[pid][:4] == (MAR, "ABIERTA", False, "380.00"), f[pid]
        assert b8.fin_real(m) is None and version_contrato(m) == rv_contrato
        assert c.uno(m.owner, "SELECT count(*) FROM gapto.regla_excepciones WHERE regla_id = %s AND "
                              "fecha_objetivo = %s", (m.regla, MAR)) == 0
        assert all(v[1] == "ABIERTA" for v in f.values() if v[0] > MAR)
    else:
        assert (t["A"], t["B"]) == ("VERSION_DESFASADA", OK), t
        assert hechos == 0 and f[pid][:4] == (MAR, "ABIERTA", True, "190.00"), f[pid]
        assert b8.fin_real(m) == dt.date(2027, 3, 15)
        assert all(v[1] == "CANCELADA" for v in f.values() if v[0] > MAR)


# ------------------------------------------------------------------ T4 · aislamiento (no serial)
@pytest.mark.parametrize("nivel", [psycopg.IsolationLevel.REPEATABLE_READ, psycopg.IsolationLevel.SERIALIZABLE],
                         ids=["REPEATABLE_READ", "SERIALIZABLE"])
@pytest.mark.parametrize("writer", ["W5", "W6"])
def test_t4_aislamiento_distinto_de_read_committed_se_rechaza_sin_escrituras(writer, nivel):
    m = b3.M()
    antes = c.huella()
    c_ = ctx(m.owner)
    if writer == "W5":
        datos = w5.DatosProrroga(nueva_fecha_fin=dt.date(2028, 6, 30), motivo="aislamiento")
        op = lambda s: w5.prorrogar(s, c_, contrato_id=m.kid, intencion_id=uuid.uuid4(), datos=datos)
    else:
        datos = w6.DatosTerminacion(fecha_fin_real=dt.date(2027, 3, 15), motivo="aislamiento", confirmada=True)
        op = lambda s: w6.terminar(s, c_, contrato_id=m.kid, intencion_id=uuid.uuid4(), datos=datos,
                                   reloj=b3.x5.reloj("2027-03-16T10:00:00"))
    # La UdT clasifica la excepcion como ErrorMotor INTERNO; la causa es la guarda de aislamiento.
    with pytest.raises(ErrorMotor) as ei:
        unidad(nivel).ejecutar(c_, op, nombre=f"test {writer} aislamiento")
    causa = ei.value.__cause__ or ei.value.__context__
    assert isinstance(causa, periodos.AislamientoNoAdmitido), repr(causa)
    assert c.huella() == antes                                                   # 0 filas de negocio
    # control: la misma operacion en READ COMMITTED si escribe (la guarda no rechaza siempre)
    r = unidad(psycopg.IsolationLevel.READ_COMMITTED).ejecutar(c_, op, nombre=f"test {writer} control")
    assert not isinstance(r, (w5.Rechazo, w6.Rechazo)), r
    assert c.huella() != antes
