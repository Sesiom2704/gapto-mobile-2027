# ============================================================
# GAPTO MOBILE 2027
# Fichero: test_348_f06_04a_m2_b9_concurrencia_rn13.py
# Ruta: tests/api/test_348_f06_04a_m2_b9_concurrencia_rn13.py
# Descripcion: F06-04a M2 B9 (mandato 56f7f138…): certificacion dinamica de RN-13 (adenda A2 r1 A2-02,
#   AJ-M20-02/03). Bateria SERIAL y determinista, FUERA de la suite general: solo con GAPTO_M2_CONCURRENCIA=1.
#   Arnes de test_205 (sin cambios): el primero se retiene DENTRO de su transaccion justo despues del advisory
#   CATEGORIAS (categorias.repositorio.tomar_advisory, que toman el ingreso cobrado, W1 y los comandos del catalogo),
#   se lanza el segundo, se demuestra que espera POR el primero (pg_locks), se libera; ambos ordenes; 0 40P01,
#   0 deadlocks nuevos, nadie colgado; oraculo de estado final por orden.
#     C-L1  ingreso-cobrado ∥ mover la categoria a la rama ALQUILER / desactivarla (ambos ordenes);
#     C-L3  dos ingreso-cobrado del mismo owner y distinta raiz;
#     C-L4  W1 ∥ ingreso-cobrado;
#     C-L5  ingreso-cobrado con contexto (INVERSIONES) ∥ escritor del catalogo;
#     C-L2  (conservacion) la ruta V3 corregir-categoria NO espera el advisory: termina con el catalogo retenido;
#     A2-02 añadidos: replay de OP22 sobre una raiz ya materializada ∥ mover; owners distintos sin contencion.
#   Las composiciones W2/W3 (cobro) no toman CATEGORIAS: sin arista nueva (estatico en test_344/342).
# Version: 0.1.0 (F06-04a M2 B9)
# ============================================================

from __future__ import annotations

import decimal
import os
import threading
import uuid

import pytest

import f05_01_helpers as fh
import f05_05_helpers as x
import f05_06_m2_helpers as m2
import f06_02_03_helpers as c
import test_340_f06_04a_m2_b1_alta_renta as b1
import test_342_f06_04a_m2_b3_cobro as b3
import test_344_f06_04a_m2_b5_a7_v16 as b5
import vs01_api_helpers as h
from app.alquileres import alta as w1
from app.api.dto_registro import IntencionIngresoCobrado
from app.api.ejecucion_registro import registrar_ingreso_cobrado
from app.categorias import repositorio as repo_cat
from app.categorias import servicio as serv_cat
from app.core.contexto import ContextoOperacion
from test_205_f05_06_m5_concurrencia_serial import OK, ORDENES, Pausa, Paso, correr  # arnes comun (sin tests)

D = decimal.Decimal
SIN_CONTRATO = "INGRESO_ALQUILER_SIN_CONTRATO"
PT_CATEGORIAS = (repo_cat, "tomar_advisory")

pytestmark = pytest.mark.skipif(os.getenv("GAPTO_M2_CONCURRENCIA") != "1",
                                reason="bateria serial fuera de la suite general (GAPTO_M2_CONCURRENCIA=1)")


def ctx(owner) -> ContextoOperacion:
    return ContextoOperacion.de_usuario(owner, request_id=uuid.uuid4())


def reloj():
    return b3.x5.reloj("2026-12-02T10:00:00")


def ingreso(m, categoria, *, intencion=None, contexto=None, owner=None, cuenta=None):
    cuerpo = {"intencion_id": str(intencion or uuid.uuid4()), "importe": "320.00", "moneda": "EUR",
              "fecha_hecho": "2026-12-02", "cuenta_id": str(cuenta or m.mia), "presupuestable": True,
              "atribucion": "SOLO_MIO", "categoria": x._cat(categoria), "nota": None}
    if contexto is not None:
        cuerpo["contexto_id"] = str(contexto)
    i = IntencionIngresoCobrado(**cuerpo)
    return lambda: registrar_ingreso_cobrado(fh.unidad(), ctx(owner or m.owner), i, reloj())


def catalogo(owner, comando, **kw):
    return lambda: fh.unidad().ejecutar(ctx(owner), lambda s: comando(s, **kw), nombre="test catalogo")


def rv(m, cid) -> int:
    return c.uno(m.owner, "SELECT row_version FROM gapto.categorias_financieras WHERE id = %s", (cid,))


def hechos_en(m, cid) -> int:
    return c.uno(m.owner, "SELECT count(*) FROM gapto.hecho_efectos WHERE categoria_id = %s", (cid,))


def en_rama(m, cid) -> bool:
    from app.categorias import lecturas
    return fh.unidad().ejecutar(ctx(m.owner), lambda s: lecturas.en_rama_alquiler(s, cid), nombre="test lectura")


def escena():
    m = b3.M()
    cli = m.cliente("2026-12-02T10:00:00")
    fuera = b1._categoria(cli, "Trasteros", ambito="INGRESO", vivienda=False)["id"]
    return m, cli, uuid.UUID(str(fuera))


# ------------------------------------------------------------------ C-L1
@pytest.mark.parametrize("orden", ORDENES)
def test_c_l1_ingreso_y_mover_a_la_rama(monkeypatch, caplog, orden):
    m, cli, cat = escena()
    raiz = b5.raiz_alquiler(m)
    t = correr(monkeypatch, caplog, "C-L1 mover", orden, ("A", ingreso(m, cat), PT_CATEGORIAS),
               ("B", catalogo(m.owner, serv_cat.mover, categoria_id=cat, parent_id=raiz, row_version=rv(m, cat)),
                PT_CATEGORIAS))
    assert t["B"] == OK and en_rama(m, cat)
    if orden == "A-primero":                    # el ingreso vio la categoria fuera: entra; el arbol no reclasifica
        assert t["A"] == OK and hechos_en(m, cat) == 1, t
    else:                                       # el mover gano: el ingreso la ve en la rama
        assert t["A"] == SIN_CONTRATO and hechos_en(m, cat) == 0, t


@pytest.mark.parametrize("orden", ORDENES)
def test_c_l1_ingreso_y_desactivar(monkeypatch, caplog, orden):
    m, cli, cat = escena()
    t = correr(monkeypatch, caplog, "C-L1 desactivar", orden, ("A", ingreso(m, cat), PT_CATEGORIAS),
               ("B", catalogo(m.owner, serv_cat.desactivar, categoria_id=cat, modo="RAMA", row_version=rv(m, cat)),
                PT_CATEGORIAS))
    assert t["B"] == OK
    if orden == "A-primero":
        assert t["A"] == OK and hechos_en(m, cat) == 1, t
    else:
        assert t["A"] != OK and hechos_en(m, cat) == 0, t       # categoria inactiva (guarda C-a, F05)


# ------------------------------------------------------------------ C-L3
@pytest.mark.parametrize("orden", ORDENES)
def test_c_l3_dos_ingresos_mismo_owner_distinta_raiz(monkeypatch, caplog, orden):
    m, cli, cat = escena()
    t = correr(monkeypatch, caplog, "C-L3", orden, ("A", ingreso(m, cat), PT_CATEGORIAS),
               ("B", ingreso(m, cat), PT_CATEGORIAS))
    assert (t["A"], t["B"]) == (OK, OK) and hechos_en(m, cat) == 2, t


# ------------------------------------------------------------------ C-L4
@pytest.mark.parametrize("orden", ORDENES)
def test_c_l4_w1_e_ingreso(monkeypatch, caplog, orden):
    m, cli, cat = escena()
    inq = c.tercero(cli, "Inquilino C-L4")
    k2 = uuid.UUID(c.crear_firmado(cli, m.propiedad, inq, habitacion=3, inicio="2026-12-01",
                                   fecha_fin_prevista="2027-06-30", nombre=f"FUEN-4-{uuid.uuid4().hex[:4]}")["id"])
    datos = w1.DatosAltaRenta(importe=D("300.00"), importe_medio_mes=None, categoria_id=None, marca=None)
    iid = uuid.uuid4()
    alta = lambda: fh.unidad().ejecutar(ctx(m.owner), lambda s: w1.alta_renta(
        s, ctx(m.owner), contrato_id=k2, intencion_id=iid, datos=datos, reloj=reloj()), nombre="test W1")
    t = correr(monkeypatch, caplog, "C-L4", orden, ("A", alta, PT_CATEGORIAS), ("B", ingreso(m, cat), PT_CATEGORIAS))
    assert (t["A"], t["B"]) == (OK, OK), t
    assert c.uno(m.owner, "SELECT regla_renta_id IS NOT NULL FROM gapto.contratos WHERE entidad_id = %s", (k2,))
    assert hechos_en(m, cat) == 1


# ------------------------------------------------------------------ C-L5
@pytest.mark.parametrize("orden", ORDENES)
def test_c_l5_ingreso_con_contexto_y_catalogo(monkeypatch, caplog, orden):
    m, cli, cat = escena()
    ctx_id = x.contexto(cli)
    otra = b1._categoria(cli, "Varios", ambito="INGRESO", vivienda=False)["id"]
    t = correr(monkeypatch, caplog, "C-L5", orden, ("A", ingreso(m, cat, contexto=ctx_id), PT_CATEGORIAS),
               ("B", catalogo(m.owner, serv_cat.renombrar, categoria_id=otra, nombre="Varios 2",
                              row_version=rv(m, otra)), PT_CATEGORIAS))
    assert (t["A"], t["B"]) == (OK, OK) and hechos_en(m, cat) == 1, t


# ------------------------------------------------------------------ A2-02: replay sobre raiz materializada
@pytest.mark.parametrize("orden", ORDENES)
def test_a2_02_replay_de_op22_sobre_raiz_materializada_y_mover(monkeypatch, caplog, orden):
    m, cli, cat = escena()
    iid = uuid.uuid4()
    assert ingreso(m, cat, intencion=iid)().__class__.__name__ == "Registrado"
    raiz = b5.raiz_alquiler(m)
    t = correr(monkeypatch, caplog, "A2-02 replay", orden, ("A", ingreso(m, cat, intencion=iid), PT_CATEGORIAS),
               ("B", catalogo(m.owner, serv_cat.mover, categoria_id=cat, parent_id=raiz, row_version=rv(m, cat)),
                PT_CATEGORIAS))
    assert (t["A"], t["B"]) == (OK, OK) and hechos_en(m, cat) == 1, t       # replay idempotente en ambos ordenes


# ------------------------------------------------------------------ sin espera: owners distintos y C-L2 (V3)
def _sin_espera(monkeypatch, primero, segundo_en_hilo, timeout=30.0) -> dict:
    pausa = Pausa(monkeypatch, *PT_CATEGORIAS, hilo="A")
    p1 = Paso("A", primero)
    p1.start()
    assert pausa.llego.wait(30), "el primero no llego al advisory"
    resultado: dict = {}
    hilo = threading.Thread(target=lambda: resultado.update(r=segundo_en_hilo()), daemon=True)
    hilo.start()
    hilo.join(timeout)
    termino_retenido = not hilo.is_alive()
    pausa.sigue.set()
    p1.join(60)
    hilo.join(60)
    return {"segundo_termino_con_el_primero_retenido": termino_retenido, "A": p1.codigo, "B": resultado.get("r")}


def test_a2_02_owners_distintos_sin_contencion(monkeypatch):
    m, cli, cat = escena()
    n, _, cat2 = escena()
    t = _sin_espera(monkeypatch, ingreso(m, cat), lambda: ingreso(n, cat2)())
    assert t["segundo_termino_con_el_primero_retenido"] and t["A"] == OK, t
    assert t["B"].__class__.__name__ == "Registrado", t


def test_c_l2_conservacion_v3_no_espera_el_advisory(monkeypatch):
    m, cli, cat = escena()
    otra = b1._categoria(cli, "Nómina", ambito="INGRESO", vivienda=False)["id"]
    hid = uuid.UUID(b3.ok(b5.ingreso(cli, m.mia, None, importe="90.00"))["hecho_id"])
    m2.marcar_v3(m.owner, hid)
    t = _sin_espera(monkeypatch, catalogo(m.owner, serv_cat.renombrar, categoria_id=cat, nombre="Trasteros 2",
                                          row_version=rv(m, cat)),
                    lambda: b5._corregir(cli, hid, otra).status_code)
    assert t["segundo_termino_con_el_primero_retenido"] and t["A"] == OK and t["B"] == 200, t
