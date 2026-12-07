# ============================================================
# GAPTO MOBILE 2027
# Fichero: test_350_f06_04a_m2_b9_carreras_gr.py
# Ruta: tests/api/test_350_f06_04a_m2_b9_carreras_gr.py
# Descripcion: F06-04a M2 B9 (mandato 56f7f138…): carreras de GR (contrato F06-04 E2 §5 GR [v0.6.1] AJ-M1-06-06;
#   R-M2-B2-01) y de V15, las que no dependen de W5/W6 (pendientes del STOP del lock de periodo). Bateria SERIAL
#   (GAPTO_M2_CONCURRENCIA=1), arnes de test_205: dos conexiones reales, el primero retenido dentro de su
#   transaccion tras su lock, espera demostrada en pg_locks, ambos ordenes, 0 40P01, oraculo de estado final.
#     GR ∥ recalculo        omitir GENERICO sobre una prevision de renta ∥ recalcular_futuras de su regla
#                           (regla FU en los dos): PREVISION_DE_RENTA en los dos ordenes; la prevision sigue ABIERTA.
#     GR ∥ cambio de version omitir generico ∥ ReglasService.crear_version (tocar_regla): idem.
#     GR ∥ W1               W1 retenido tras materializar su primera prevision: el omitir generico sobre ese id ve
#                           AGREGADO_NO_ENCONTRADO (aun no visible, legitimo) SIN esperar; tras confirmar W1,
#                           PREVISION_DE_RENTA. Ninguna prevision de renta confirmada se trata como generica.
#     V15 ∥ OP-17           anular-duplicado de un cobro de renta (lock del hecho) ∥ OP-17 generico de ese hecho
#                           (hecho FNKU primero): V15 rechaza en los dos ordenes; ninguna anulacion.
#     GR ∥ W5               omitir generico del antiguo ultimo medio mes ∥ W5 (retenido tras la regla FU): GR
#                           rechaza PREVISION_DE_RENTA en los dos ordenes y W5 completa (190 -> 380).
#     GR ∥ W6               omitir generico de una posterior ∥ W6 (retenido tras la regla FU): PREVISION_DE_RENTA en
#                           los dos ordenes y W6 completa (la posterior, CANCELADA).
#     F  (W6 ∥ W2)         caso F de A1-01 (R-M2-B8-02): terminacion ∥ cobro legitimo de una posterior. Cobro primero:
#                           W6 espera en la regla FU, revalida el conjunto (ConjuntoCambiado, reintento completo) y
#                           rechaza T-1; W6 primero: la posterior queda CANCELADA y el cobro se rechaza
#                           (VERSION_DESFASADA bajo el lock de la prevision), sin hecho.
#     W5 ∥ W5               dos prorrogas (M-06-a en carrera real), rama CONGELADO: la segunda espera en el contrato
#                           FU y ya ve el nuevo fin: una sola complementaria en los dos ordenes (si gana la de 2029,
#                           la de 2028 deja de ser posterior: PRORROGA_FIN_NO_POSTERIOR, 0 filas).
# Version: 0.1.1 (F06-04a M2-R1, mandato be1f2f4e…; AJ-M2C-05): comentario con el codigo PRORROGA_FIN_15_NO_ADMITIDO.
#   0.1.0 (F06-04a M2 B9; GR ∥ W5/W6 y W5 ∥ W5 tras la enmienda RN-02 de W5)
# ============================================================

from __future__ import annotations

import datetime as dt
import decimal
import os
import threading
import uuid

import pytest

import f05_01_helpers as fh
import f06_02_03_helpers as c
import test_340_f06_04a_m2_b1_alta_renta as b1
import test_342_f06_04a_m2_b3_cobro as b3
import test_345_f06_04a_m2_b6_v15_v18 as b6
import test_352_f06_04a_m2_b8_terminacion as b8
import test_355_f06_04a_m2_w5_prorroga as b5
from app.alquileres import alta as w1
from app.alquileres import cobro as w2
from app.alquileres import prorroga as w5
from app.alquileres import repositorio as repo_alq
from app.alquileres import terminacion as w6
from app.core.contexto import ContextoOperacion
from app.core.errores import ErrorMotor
from app.core.modelos_prevision import CALENDARIO, FECHA_ANCLA, IMPORTE_FIJO, MENSUAL, Cadencia, DatosVersionRegla
from app.repositories import previsiones_repository as repo_prev
from app.repositories import reglas_repository as repo_reglas
from app.repositories import relaciones_repository as repo_rel
from app.services.previsiones_service import PrevisionesService
from app.services.reglas_service import ReglasService
from test_205_f05_06_m5_concurrencia_serial import OK, ORDENES, Pausa, Paso, correr  # arnes comun (sin tests)

D = decimal.Decimal
DIC, ENE = dt.date(2026, 12, 1), dt.date(2027, 1, 1)
PT_REGLA = (repo_reglas, "bloquear_regla")
PT_TOCAR = (repo_reglas, "tocar_regla")
PT_HECHO = (repo_rel, "bloquear_hechos")
PT_REGLA_FU = (repo_alq, "bloquear_regla_fu")
PT_CONTRATO_FU = (repo_alq, "bloquear_contrato_fu")

pytestmark = pytest.mark.skipif(os.getenv("GAPTO_M2_CONCURRENCIA") != "1",
                                reason="bateria serial fuera de la suite general (GAPTO_M2_CONCURRENCIA=1)")


def ctx(owner) -> ContextoOperacion:
    return ContextoOperacion.de_usuario(owner, request_id=uuid.uuid4())


def omitir_generico(m, pid):
    v = m.version(pid)
    return lambda: PrevisionesService(fh.unidad()).omitir(ctx(m.owner), prevision_id=pid, row_version_esperada=v)


def estado(m, pid) -> str:
    return c.uno(m.owner, "SELECT estado FROM gapto.previsiones WHERE id = %s", (pid,))


# ------------------------------------------------------------------ GR ∥ recalculo
@pytest.mark.parametrize("orden", ORDENES)
def test_gr_frente_a_recalculo(monkeypatch, caplog, orden):
    m = b3.M()
    pid = m.prevision(ENE)
    recalcular = lambda: PrevisionesService(fh.unidad()).recalcular_futuras(ctx(m.owner), regla_id=m.regla,
                                                                            desde_fecha=DIC, motivo="carrera")
    t = correr(monkeypatch, caplog, "GR-recalculo", orden, ("A", omitir_generico(m, pid), PT_REGLA),
               ("B", recalcular, PT_REGLA))
    assert (t["A"], t["B"]) == ("PREVISION_DE_RENTA", OK), t
    assert estado(m, pid) == "ABIERTA"


# ------------------------------------------------------------------ GR ∥ cambio de version
@pytest.mark.parametrize("orden", ORDENES)
def test_gr_frente_a_crear_version(monkeypatch, caplog, orden):
    m = b3.M()
    pid = m.prevision(ENE)
    actual = c.uno(m.owner, "SELECT id FROM gapto.regla_versiones WHERE regla_id = %s AND vigente_hasta IS NULL",
                   (m.regla,))
    rv = c.uno(m.owner, "SELECT row_version FROM gapto.reglas_financieras WHERE id = %s", (m.regla,))
    cat = c.uno(m.owner, "SELECT categoria_id FROM gapto.regla_versiones WHERE id = %s", (actual,))
    nueva = DatosVersionRegla(
        version_id=uuid.uuid4(), vigente_desde=dt.date(2027, 3, 1), vigente_hasta=None, tipo_hecho_codigo="INGRESO",
        flujo_tesoreria_esperado="ENTRADA", moneda="EUR", fecha_modo=FECHA_ANCLA, importe_modo=IMPORTE_FIJO,
        presupuestable=True, cadencia=Cadencia(MENSUAL, 1, CALENDARIO), categoria_id=cat, importe_fijo=D("400.00"))
    version = lambda: ReglasService(fh.unidad()).crear_version(
        ctx(m.owner), regla_id=m.regla, regla_row_version_esperada=rv, version=nueva,
        cerrar_version_id=actual, cerrar_vigente_hasta=dt.date(2027, 2, 28))
    t = correr(monkeypatch, caplog, "GR-version", orden, ("A", omitir_generico(m, pid), PT_REGLA),
               ("B", version, PT_TOCAR))
    assert (t["A"], t["B"]) == ("PREVISION_DE_RENTA", OK), t
    assert estado(m, pid) == "ABIERTA"


# ------------------------------------------------------------------ GR ∥ W1
def test_gr_frente_a_w1_prevision_aun_no_visible_y_despues_de_renta(monkeypatch):
    m = b3.M()
    cli = m.cliente("2026-12-02T10:00:00")
    inq = c.tercero(cli, "Inquilino GR")
    k2 = uuid.UUID(c.crear_firmado(cli, m.propiedad, inq, habitacion=3, inicio="2026-12-01",
                                   fecha_fin_prevista="2027-06-30", nombre=f"FUEN-5-{uuid.uuid4().hex[:4]}")["id"])
    iid = uuid.uuid4()
    pid = w1.identidad(iid, f"prevision|{DIC}")
    datos = w1.DatosAltaRenta(importe=D("300.00"), importe_medio_mes=None, categoria_id=None, marca=None)
    alta = lambda: fh.unidad().ejecutar(ctx(m.owner), lambda s: w1.alta_renta(
        s, ctx(m.owner), contrato_id=k2, intencion_id=iid, datos=datos, reloj=b3.x5.reloj("2026-12-02T10:00:00")),
        nombre="test W1")
    pausa = Pausa(monkeypatch, repo_prev, "insertar_prevision", hilo="A")
    p1 = Paso("A", alta)
    p1.start()
    try:
        assert pausa.llego.wait(30), "W1 no llego a su primera prevision"
        resultado: dict = {}

        def generico():
            try:
                PrevisionesService(fh.unidad()).omitir(ctx(m.owner), prevision_id=pid, row_version_esperada=1)
                resultado["r"] = OK
            except ErrorMotor as exc:
                resultado["r"] = exc.codigo.value

        h_ = threading.Thread(target=generico, daemon=True)
        h_.start()
        h_.join(30)
        termino_sin_esperar = not h_.is_alive()
    finally:
        pausa.sigue.set()
        p1.join(60)
    assert termino_sin_esperar and resultado["r"] == "AGREGADO_NO_ENCONTRADO", resultado   # aun no visible
    assert p1.codigo == OK
    despues = omitir_generico(m, pid)
    try:
        despues()
        r = OK
    except ErrorMotor as exc:
        r = exc.codigo.value
    assert r == "PREVISION_DE_RENTA" and estado(m, pid) == "ABIERTA"


# ------------------------------------------------------------------ V15 ∥ OP-17
@pytest.mark.parametrize("orden", ORDENES)
def test_v15_frente_a_op17_sobre_el_cobro(monkeypatch, caplog, orden):
    from app.services.anulacion_tesoreria_service import AnulacionTesoreriaService, DatosAnulacionRegistro
    from app.services.previsiones_service import adquirir_impacto_ancla, aplicar_impacto_ancla
    from app.core.modelos_prevision import DatosVinculo
    m = b3.M()
    cli = m.cliente("2026-12-02T10:00:00")
    hecho = b6.w2(m, cli, "100.00")
    v, movs = b6.versiones(m.owner, hecho)
    anular = lambda: AnulacionTesoreriaService(fh.unidad(), adquirir_impacto=adquirir_impacto_ancla,
                                               aplicar_impacto=aplicar_impacto_ancla).anular_registro(
        ctx(m.owner), DatosAnulacionRegistro(hecho_id=hecho, row_version_esperada=v,
                                             movimientos_row_version_esperadas=movs, motivo="duplicado",
                                             movimiento_en_banco=False))
    pid = m.prevision(ENE)                                       # otra prevision de renta: el OP-17 generico la rechaza
    vincular = lambda: PrevisionesService(fh.unidad()).vincular_realidad(
        ctx(m.owner), prevision_id=pid, row_version_esperada=m.version(pid),
        datos=DatosVinculo(vinculo_id=uuid.uuid4(), hecho_id=hecho, importe_asignado=D("10.00"), marcar_realizada=False))
    t = correr(monkeypatch, caplog, "V15-OP17", orden, ("A", anular, PT_HECHO), ("B", vincular, PT_HECHO))
    assert t["A"] == "COBRO_DE_RENTA_NO_ANULABLE", t
    assert t["B"] == "PREVISION_DE_RENTA", t
    assert c.uno(m.owner, "SELECT estado FROM gapto.hechos_financieros WHERE id = %s", (hecho,)) == "ACTIVO"


# ------------------------------------------------------------------ GR ∥ W5 / GR ∥ W6 (enmienda RN-02 de W5)
def _w5(m, fin=dt.date(2028, 6, 30)):
    c_ = ctx(m.owner)
    datos = w5.DatosProrroga(nueva_fecha_fin=fin, motivo="carrera")
    return lambda: fh.unidad().ejecutar(c_, lambda s: w5.prorrogar(s, c_, contrato_id=m.kid, intencion_id=uuid.uuid4(),
                                                                   datos=datos), nombre="test W5")


def _w6(m):
    c_ = ctx(m.owner)
    datos = w6.DatosTerminacion(fecha_fin_real=dt.date(2027, 2, 28), motivo="carrera", confirmada=True)
    return lambda: fh.unidad().ejecutar(c_, lambda s: w6.terminar(s, c_, contrato_id=m.kid, intencion_id=uuid.uuid4(),
                                                                  datos=datos, reloj=b3.x5.reloj("2027-03-01T10:00:00")),
                                        nombre="test W6")


@pytest.mark.parametrize("orden", ORDENES)
def test_gr_frente_a_w5(monkeypatch, caplog, orden):
    m, _ = b5.escena()
    pid = m.prevision(b5.JUN)
    t = correr(monkeypatch, caplog, "GR-W5", orden, ("A", omitir_generico(m, pid), PT_REGLA), ("B", _w5(m), PT_REGLA_FU))
    assert (t["A"], t["B"]) == ("PREVISION_DE_RENTA", OK), t
    assert b5.foto(m)[pid][:4] == (b5.JUN, "ABIERTA", True, "380.00")


@pytest.mark.parametrize("orden", ORDENES)
def test_gr_frente_a_w6(monkeypatch, caplog, orden):
    m = b3.M()
    pid = m.prevision(dt.date(2027, 3, 1))
    t = correr(monkeypatch, caplog, "GR-W6", orden, ("A", omitir_generico(m, pid), PT_REGLA), ("B", _w6(m), PT_REGLA_FU))
    assert (t["A"], t["B"]) == ("PREVISION_DE_RENTA", OK), t
    assert estado(m, pid) == "CANCELADA"


# ------------------------------------------------------------------ W5 ∥ W5 (M-06-a en carrera real)
@pytest.mark.parametrize("orden", ORDENES)
def test_dos_prorrogas_una_sola_complementaria(monkeypatch, caplog, orden):
    m, cli = b5.escena()
    b3.ok(m.cobrar(cli, m.prevision(b5.JUN), m.comp, "100.00", "2027-05-02"))      # rama CONGELADO
    antes = b5.foto(m)
    # A pide 30-06-2028 y B 30-06-2029 (el fin por defecto, 15-06-2028, caeria en PRORROGA_FIN_15_NO_ADMITIDO).
    t = correr(monkeypatch, caplog, "W5-W5", orden, ("A", _w5(m, dt.date(2028, 6, 30)), PT_CONTRATO_FU),
               ("B", _w5(m, dt.date(2029, 6, 30)), PT_CONTRATO_FU))
    esperado = (OK, OK) if orden == "A-primero" else ("PRORROGA_FIN_NO_POSTERIOR", OK)
    assert (t["A"], t["B"]) == esperado, t
    despues = b5.foto(m)
    assert {i: despues[i] for i in antes} == antes                                 # la canonica (y todo) intacta
    del_mes = [v for i, v in despues.items() if i not in antes and v[0] == b5.JUN]
    assert del_mes == [(b5.JUN, "ABIERTA", False, "190.00", 1)]                    # UNA sola complementaria
    assert b5.fin_previsto(m) == dt.date(2029, 6, 30)                              # la segunda amplia otro ano
    assert len([i for i in despues if i not in antes]) == 1 + 24


# ------------------------------------------------------------------ caso F: W6 ∥ cobro legitimo de una posterior
@pytest.mark.parametrize("orden", ORDENES)
def test_f_terminacion_frente_a_cobro_de_una_posterior(monkeypatch, caplog, orden):
    m = b3.M()
    mar = dt.date(2027, 3, 1)
    pid = m.prevision(mar)
    c_ = ctx(m.owner)
    datos = w2.DatosCobro(contrato_id=m.kid, prevision_id=pid, prevision_row_version=m.version(pid), cuenta_id=m.comp,
                          fecha_cobro=mar, importe=D("100.00"), obligaciones=())
    cobro = lambda: fh.unidad().ejecutar(c_, lambda s: w2.cobrar_renta(
        s, c_, intencion_id=uuid.uuid4(), datos=datos, reloj=b3.x5.reloj("2027-03-01T10:00:00")), nombre="test W2")
    t = correr(monkeypatch, caplog, "F-W6-W2", orden, ("A", cobro, PT_REGLA), ("B", _w6(m), PT_REGLA_FU))
    hechos = c.uno(m.owner, "SELECT count(*) FROM gapto.prevision_hechos WHERE prevision_id = %s", (pid,))
    if orden == "A-primero":
        assert (t["A"], t["B"]) == (OK, "TERMINACION_CON_COBROS_POSTERIORES"), t
        assert hechos == 1 and estado(m, pid) == "ABIERTA" and b8.fin_real(m) is None
    else:
        assert (t["A"], t["B"]) == ("VERSION_DESFASADA", OK), t           # la version que conocia el cobro ya no vale
        assert hechos == 0 and estado(m, pid) == "CANCELADA" and b8.fin_real(m) == dt.date(2027, 2, 28)
