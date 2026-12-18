# ============================================================
# GAPTO MOBILE 2027
# Fichero: test_382_f06_d22_a3_garantias.py
# Ruta: tests/api/test_382_f06_d22_a3_garantias.py
# Descripcion: F06 dictamen 22 · A3 (mandato ad71a87e…; AJ-D22-02, AJ-D22-05, AJ-D22-06). Discriminantes CONDUCTUALES de
#   las garantias que sostienen las altas de inventario de 0912L A3 (matriz MATRIZ_ALTAS_A3_D22_v1.0). Los oraculos
#   estaticos viven en test_154 (I6b), test_252 (0P) y test_283 (escritor acotado); aqui la conducta:
#   - 0P (test_252): interleaving CONTROLADO (WM §12C.1), no dos ejecuciones en serie. T1 ejecuta el writer con la
#     intencion I sobre la financiacion A y se detiene DESPUES de escribir y auditar, antes del COMMIT; T2 usa la misma
#     I sobre la financiacion B. Se exige que T2 ESPERE el advisory de la intencion (pg_locks) y que, liberado T1,
#     termine en IDENTIDAD_REUTILIZADA_CON_OTRA_INTENCION con una sola auditoria de I. W-E11 y W-E13.
#   - participaciones (test_154 I6b): owner y RLS intactos: la lectura dinamica como gapto_runtime con la GUC de OTRO
#     owner no ve nada; con la del owner, si.
#   - W-E11 (test_283): otro owner -> AGREGADO_NO_ENCONTRADO sin escritura; el nombre cambia SOLO en la entidad de la
#     financiacion (ancla): propiedad garantizada y otra financiacion del owner identicas; caso de entidad compartida
#     NO representable (PK financiaciones.entidad_id).
#   Todo como gapto_runtime con RLS (UnidadDeTrabajo) salvo los fixtures y la observacion de pg_locks (superusuario del
#   cluster desechable, solo lectura). Datos sinteticos.
# Version: 0.1.0 (F06 dictamen 22 · A3; solo pruebas)
# ============================================================
from __future__ import annotations

import threading
import time
import uuid

import psycopg
import pytest

import f06_01_b2_helpers as c2
import vs01_api_helpers as h
from test_293_f06_01h_pago_cuota import LabPago
from test_374_f06_06_pat_vistas import prestamo

from app.core.contexto import ContextoOperacion
from app.patrimonio.completitud import Rechazo

REUTILIZADA = "IDENTIDAD_REUTILIZADA_CON_OTRA_INTENCION"
ESPERA_MAX_S = 20.0


@pytest.fixture()
def lab():
    return LabPago()


def _ejecutar(owner, intencion: uuid.UUID, operacion):
    return c2.unidad().ejecutar(ContextoOperacion.de_usuario(owner, request_id=intencion), operacion,
                                nombre="D22 interleaving")


def _version(owner, entidad_id) -> int:
    return h.leer(owner, "SELECT row_version FROM gapto.entidades WHERE id = %s", (entidad_id,))[0][0]


def _esperas_de_advisory() -> int:
    with psycopg.connect(h.dsn(), autocommit=True) as c:
        return c.execute("SELECT count(*) FROM pg_locks WHERE locktype = 'advisory' AND NOT granted").fetchone()[0]


def _interleaving(monkeypatch, owner, intencion: uuid.UUID, t1, t2) -> tuple[object, object, bool]:
    """T1 se detiene tras su primera auditoria (escrito, sin COMMIT); T2 arranca con la misma intencion; se observa si
    T2 queda esperando un advisory; se libera T1. Devuelve (resultado T1, resultado T2, T2 espero el advisory)."""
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

    def correr(clave, operacion):
        if clave == "t1":
            hilo_t1["id"] = threading.get_ident()
        try:
            res[clave] = _ejecutar(owner, intencion, operacion)
        except Exception as exc:  # noqa: BLE001 - el resultado se examina fuera del hilo
            res[clave] = exc

    h1 = threading.Thread(target=correr, args=("t1", t1), daemon=True)
    h1.start()
    assert en_barrera.wait(ESPERA_MAX_S), f"T1 no llego a la barrera: {res.get('t1')!r}"
    base = _esperas_de_advisory()
    h2 = threading.Thread(target=correr, args=("t2", t2), daemon=True)
    h2.start()
    espero, limite = False, time.monotonic() + ESPERA_MAX_S
    while time.monotonic() < limite and h2.is_alive():
        if _esperas_de_advisory() > base:
            espero = True
            break
        time.sleep(0.05)
    soltar.set()
    h1.join(ESPERA_MAX_S)
    h2.join(ESPERA_MAX_S)
    assert not h1.is_alive() and not h2.is_alive(), "hilos colgados"
    return res.get("t1"), res.get("t2"), espero


def _auditorias(intencion: uuid.UUID) -> list[tuple]:
    with psycopg.connect(h.dsn()) as c:
        return c.execute("SELECT tabla, registro_id FROM gapto.auditoria WHERE request_id = %s ORDER BY created_at, id",
                         (intencion,)).fetchall()


# ================================================================== 0P · W-E11
def test_d22_252_w_e11_misma_intencion_otra_financiacion_espera_y_se_rechaza(lab, monkeypatch):
    from app.patrimonio import financiacion_edicion as fe
    otra = prestamo(lab.owner, [(lab.actor, 100)], apertura_="5000.00")
    i = uuid.uuid4()
    va, vb = _version(lab.owner, lab.f), _version(lab.owner, otra)
    r1, r2, espero = _interleaving(
        monkeypatch, lab.owner, i,
        lambda s: fe.editar(s, financiacion_id=lab.f, intencion_id=i, row_version=va, nombre="Hipoteca D22 A"),
        lambda s: fe.editar(s, financiacion_id=otra, intencion_id=i, row_version=vb, nombre="Prestamo D22 B"))
    assert isinstance(r1, fe.Resultado) and r1.modificadas == (lab.f,), r1
    assert espero, "T2 no espero el advisory de la intencion (0P ausente, tardio o con otra clave)"
    assert isinstance(r2, Rechazo) and r2.codigo == REUTILIZADA, r2
    assert [a[1] for a in _auditorias(i) if a[0] == "entidades"] == [lab.f]
    assert lab.sql("SELECT nombre FROM gapto.entidades WHERE id = %s", (otra,)) == [("Prestamo sintetico",)]


# ================================================================== 0P · W-E13
def test_d22_252_w_e13_misma_intencion_otra_financiacion_espera_y_se_rechaza(lab, monkeypatch):
    from app.patrimonio import cuenta_cargo as cc
    otra = prestamo(lab.owner, [(lab.actor, 100)], apertura_="5000.00")
    nueva = h.crear_cuenta(lab.owner, [(lab.actor, 100)], capacidades=("PAGAR_GASTO",))
    i = uuid.uuid4()
    va, vb = _version(lab.owner, lab.f), _version(lab.owner, otra)
    r1, r2, espero = _interleaving(
        monkeypatch, lab.owner, i,
        lambda s: cc.cambiar(s, financiacion_id=lab.f, intencion_id=i, row_version=va, desde_cuota=1, cuenta_id=nueva),
        lambda s: cc.cambiar(s, financiacion_id=otra, intencion_id=i, row_version=vb, desde_cuota=1, cuenta_id=nueva))
    assert not isinstance(r1, (Rechazo, Exception)), r1
    assert espero, "T2 no espero el advisory de la intencion (0P ausente, tardio o con otra clave)"
    assert isinstance(r2, Rechazo) and r2.codigo == REUTILIZADA, r2
    assert [a[1] for a in _auditorias(i)] == [lab.f]
    assert _version(lab.owner, otra) == vb


# ================================================================== participaciones (I6b): owner y RLS
def test_d22_154_participaciones_respeta_owner_y_rls(lab):
    from app.patrimonio.vistas import comun
    ajeno = LabPago()
    cuentas = [lab.c1, lab.cd]
    for owner, esperado in ((lab.owner, True), (ajeno.owner, False)):
        ent = _ejecutar(owner, uuid.uuid4(), lambda s: comun.participaciones(
            s, "entidad_participaciones", "entidad_id", [uuid.UUID(lab.pid), lab.f]))
        cue = _ejecutar(owner, uuid.uuid4(), lambda s: comun.participaciones(
            s, "cuenta_participaciones", "cuenta_id", cuentas))
        assert all(bool(v) is esperado for v in (*ent.values(), *cue.values())), (owner, ent, cue)
    with psycopg.connect(h.dsn()) as c:
        filas = c.execute("SELECT relname, relrowsecurity, relforcerowsecurity FROM pg_class WHERE relnamespace = "
                          "'gapto'::regnamespace AND relname IN ('entidad_participaciones', 'cuenta_participaciones') "
                          "ORDER BY 1").fetchall()
    assert filas == [("cuenta_participaciones", True, True), ("entidad_participaciones", True, True)], filas


# ================================================================== W-E11 (test_283): owner, ancla y caso compartido
def test_d22_283_w_e11_otro_owner_no_encuentra_y_no_escribe(lab):
    from app.patrimonio import financiacion_edicion as fe
    ajeno = LabPago()
    i = uuid.uuid4()
    r = _ejecutar(ajeno.owner, i, lambda s: fe.editar(s, financiacion_id=lab.f, intencion_id=i,
                                                      row_version=_version(lab.owner, lab.f), nombre="Intruso"))
    assert isinstance(r, Rechazo) and r.codigo == "AGREGADO_NO_ENCONTRADO", r
    assert _auditorias(i) == []
    assert lab.sql("SELECT nombre FROM gapto.entidades WHERE id = %s", (lab.f,))[0][0] != "Intruso"


def test_d22_283_w_e11_el_nombre_cambia_solo_en_la_financiacion(lab):
    from app.patrimonio import financiacion_edicion as fe
    otra = prestamo(lab.owner, [(lab.actor, 100)], apertura_="5000.00")
    antes = dict(lab.sql("SELECT id, nombre FROM gapto.entidades WHERE id <> %s", (lab.f,)))
    i = uuid.uuid4()
    r = _ejecutar(lab.owner, i, lambda s: fe.editar(s, financiacion_id=lab.f, intencion_id=i,
                                                    row_version=_version(lab.owner, lab.f), nombre="Solo esta"))
    assert isinstance(r, fe.Resultado) and r.modificadas == (lab.f,), r
    assert lab.sql("SELECT nombre FROM gapto.entidades WHERE id = %s", (lab.f,)) == [("Solo esta",)]
    assert dict(lab.sql("SELECT id, nombre FROM gapto.entidades WHERE id <> %s", (lab.f,))) == antes
    assert otra in antes and uuid.UUID(lab.pid) in antes


def test_d22_283_entidad_compartida_entre_financiaciones_no_representable(lab):
    """R-D22-A3-03 (a): dos financiaciones no pueden compartir entidad (PK financiaciones.entidad_id)."""
    with pytest.raises(psycopg.errors.UniqueViolation):
        c2.como_owner(lab.owner, "INSERT INTO gapto.financiaciones SELECT (jsonb_populate_record("
                                 "NULL::gapto.financiaciones, to_jsonb(f))).* FROM gapto.financiaciones f "
                                 "WHERE f.entidad_id = %s", (lab.f,))
