# ============================================================
# GAPTO MOBILE 2027
# Fichero: test_431_f06_saud1_b2_ctr19_exclusiones_por_api.py
# Ruta: tests/api/test_431_f06_saud1_b2_ctr19_exclusiones_por_api.py
# Descripcion: S-AUD-1 cierre delta · adenda 1 · B2 · hueco B2-CTR-19 (contrato tanda A v0.2.2, R-A2-05b): un test por
#   exclusion, POR LA API (lectura GET /v1/terceros/{id}/saldar y writer POST), para las exclusiones que no lo tenian
#   (test_375 ya cubre por API obligaciones, otro tercero y otro owner; la funcion unica se cubre por caso en
#   test_375::test_elegibilidad_una_exclusion_por_caso). Cada posicion excluida se crea con un writer del motor
#   (OP-12A, PosicionesService.crear_posicion; la composicion la usan ya test_199 y test_216) junto a un derecho de
#   gasto elegible del mismo tercero. Oraculos calculados a mano con la precedencia de elegibilidad._motivo:
#     - otra moneda (USD, apertura 10)                     -> MONEDA_DISTINTA
#     - indeterminada (apertura NULL)                      -> SALDO_INDETERMINADO (lectura PARCIAL con el subtotal)
#     - saldo 0 (apertura 0, sin efecto)                   -> SALDO_CERO
#     - migrada sin discriminante (apertura 10, sin hecho de origen con efecto) -> SIN_ORIGEN_ACREDITADO
#     - sin origen acreditado de gasto (efecto inicial sobre su hecho propio GENERACION_DERECHO_OBLIGACION)
#                                                          -> ORIGEN_NO_ES_UN_GASTO
#     - renta (W3: la posicion de renta con el cotitular es una OBLIGACION_PAGO) -> fuera de la lectura y
#       POSICION_NO_ELEGIBLE con OBLIGACION_DE_PAGO en el writer.
#   En todos: la lectura la lista en `excluidas` con su motivo (salvo la obligacion, que la lectura omite) y el elegible
#   es el del derecho de gasto (10.00); el writer rechaza con 409 POSICION_NO_ELEGIBLE y ese motivo, sin efectos.
#     - repercusion (REPERCUTIBLE_A sobre el hecho de origen de un derecho de gasto) -> REPERCUSION. Estado NO
#       alcanzable hoy por ningun escritor (relacion reservada): se monta con un fixture SQL bajo gapto_owner con la
#       GUC del tenant (respuesta de la orquestacion a 14b-4); el comando bajo prueba va por la API (gapto_runtime).
#   Mutantes (scripts/mutantes/f06_saud1_b2_saldar.py): M-CTR19-*.
#   Datos sinteticos; base desechable (GAPTO_TEST_DATABASE_URL).
# Version: 0.1.0 (S-AUD-1 cierre delta · adenda 1 · B2, decision 14b-4)
# ============================================================
from __future__ import annotations

import datetime as dt
import decimal
import uuid

import pytest

import f05_01_helpers as fh
import f05_06_m3_helpers as m
import test_375_f06_m2_saldar as s
import vs01_api_helpers as h

D = decimal.Decimal
t = s.t                                                         # misma escena que test_375
FECHA = dt.date(2026, 10, 1)


def _alta(owner, tania, *, moneda="EUR", apertura=D("0"), importe_inicial=None) -> uuid.UUID:
    """OP-12A: posicion DERECHO_COBRO del actor de `tania` con su hecho propio."""
    from app.core.contexto import ContextoOperacion
    from app.core.modelos_posicion import DatosAltaPosicion
    from app.services.posiciones_service import PosicionesService

    eid = uuid.uuid4()
    con_efecto = importe_inicial is not None
    PosicionesService(fh.unidad()).crear_posicion(
        ContextoOperacion.de_usuario(owner, request_id=uuid.uuid4()),
        DatosAltaPosicion(entidad_id=eid, nombre="Posicion de prueba", tipo="DERECHO_COBRO",
                          contraparte_actor_id=m.actor_de(owner, tania), moneda=moneda,
                          justificacion="DECISION_EXPLICITA",
                          fecha_inicio_seguimiento=None if apertura is None else FECHA, saldo_apertura=apertura,
                          hecho_id=uuid.uuid4(), fecha_hecho=FECHA, concepto="Posicion de prueba",
                          efecto_id=uuid.uuid4() if con_efecto else None,
                          vinculo_id=uuid.uuid4() if con_efecto else None, importe_inicial=importe_inicial))
    return eid


def _comprobar(t, crear, motivo, *, estado="CONOCIDO"):
    """Derecho de gasto elegible (10.00, crea el actor de Tania) + la posicion excluida que crea `crear`."""
    owner, _, cli, cta, tania, _ = t
    gasto = s._derecho(cli, owner, cta, tania, "10.00", "2026-10-03")
    excluida = crear(owner, tania)
    j = cli.get(f"/v1/terceros/{tania}/saldar", headers=h.AUTH).json()
    assert [p["entidad_id"] for p in j["posiciones"]] == [str(gasto)], j
    assert j["elegible"] == "10.00" and j["estado"] == estado, j
    assert {e["entidad_id"]: e["motivo"] for e in j["excluidas"]} == {str(excluida): motivo}, j
    antes = m.huella(owner)
    _, r = s._saldar(cli, tania, cta, "5.00", [gasto, excluida])
    assert (r.status_code, r.json().get("codigo")) == (409, "POSICION_NO_ELEGIBLE"), r.text
    assert r.json()["detalle"]["posiciones"] == [{"entidad_id": str(excluida), "motivo": motivo}], r.text
    assert m.huella(owner) == antes


def test_otra_moneda_excluida_por_api(t):
    _comprobar(t, lambda o, x: _alta(o, x, moneda="USD", apertura=D("10")), "MONEDA_DISTINTA")


def test_indeterminada_excluida_por_api_y_lectura_parcial(t):
    _comprobar(t, lambda o, x: _alta(o, x, apertura=None), "SALDO_INDETERMINADO", estado="PARCIAL")


def test_saldo_cero_excluida_por_api(t):
    _comprobar(t, lambda o, x: _alta(o, x, apertura=D("0")), "SALDO_CERO")


def test_migrada_sin_discriminante_excluida_por_api(t):
    _comprobar(t, lambda o, x: _alta(o, x, apertura=D("10")), "SIN_ORIGEN_ACREDITADO")


def test_sin_origen_de_gasto_acreditado_excluida_por_api(t):
    _comprobar(t, lambda o, x: _alta(o, x, apertura=D("0"), importe_inicial=D("10")), "ORIGEN_NO_ES_UN_GASTO")


def test_repercusion_excluida_por_api(t):
    """REPERCUTIBLE_A es una relacion RESERVADA (modelos_compuesto.RELACIONES_RESERVADAS; el writer contextual la
    rechaza): hoy ningun escritor la crea. El estado se monta con un FIXTURE SQL bajo gapto_owner con la GUC del tenant
    (convencion del repo; f05_01_helpers.sesion_owner) sobre el hecho de origen de un derecho de gasto; la lectura y
    el writer se siguen ejecutando como gapto_runtime por la API (respuesta de la orquestacion, 14b-4)."""
    owner, _, cli, cta, tania, _ = t

    def crear(o, x):
        e = s._derecho(cli, o, cta, x, "7.00", "2026-10-04")
        hecho = m.uno(o, "SELECT v.hecho_id FROM gapto.hecho_entidades v JOIN gapto.hechos_financieros f "
                         "ON f.id = v.hecho_id JOIN gapto.tipos_hecho th ON th.id = f.tipo_hecho_id "
                         "WHERE v.entidad_id = %s AND th.codigo = 'GASTO'", (e,))[0]
        contexto = uuid.uuid4()
        c = fh.sesion_owner(o)          # UNA transaccion como gapto_owner con la GUC; tres sentencias (el WITH CHECK
        for sql, params in (            # de hecho_entidades no ve una fila insertada en un CTE hermano)
                ("INSERT INTO gapto.entidades (id, owner_user_id, tipo_entidad, nombre) "
                 "VALUES (%s, %s, 'CONTEXTO', 'Repercusion (fixture)')", (contexto, o)),
                ("INSERT INTO gapto.contextos (entidad_id, tipo_contexto) VALUES (%s, 'VIAJE')", (contexto,)),
                ("INSERT INTO gapto.hecho_entidades (owner_user_id, hecho_id, entidad_id, tipo_relacion, principal) "
                 "VALUES (%s, %s, %s, 'REPERCUTIBLE_A', false)", (o, hecho, contexto))):
            c.execute(sql, params)
        c.execute("COMMIT")
        c.close()
        return e

    _comprobar(t, crear, "REPERCUSION")


def test_renta_w3_excluida_por_api():
    """La posicion que crea un cobro de renta W3 con el cotitular es una OBLIGACION_PAGO: la lectura de Saldar del
    cotitular no la ofrece (ni la lista) y el writer la rechaza con OBLIGACION_DE_PAGO, sin efectos."""
    import test_342_f06_04a_m2_b3_cobro as w

    esc = w.M(importe="320.00")
    cli = esc.cliente("2026-12-02T10:00:00")
    pid = esc.prevision(w.DIC)
    r = w.ok(esc.cobrar(cli, pid, esc.mia, "320.00", "2026-12-02", obligaciones=[("Simon", "160.00")]))
    simon = esc.terceros["Simon"]
    renta = m.uno(esc.owner, "SELECT d.entidad_id FROM gapto.hecho_entidades v JOIN gapto.derechos_obligaciones_financieras d "
                             "ON d.entidad_id = v.entidad_id WHERE v.hecho_id = %s", (uuid.UUID(r["hecho_id"]),))[0]
    cs = h.cliente(esc.owner, reloj=w.x5.reloj("2026-12-10T12:00:00"), saldar_a2=True)
    j = cs.get(f"/v1/terceros/{simon}/saldar", headers=h.AUTH).json()
    assert (j["posiciones"], j["excluidas"], j["elegible"], j["estado"]) == ([], [], "0.00", "CONOCIDO"), j
    antes = m.huella(esc.owner)
    _, r2 = s._saldar(cs, simon, esc.mia, "5.00", [renta], fecha="2026-12-05")
    assert (r2.status_code, r2.json().get("codigo")) == (409, "POSICION_NO_ELEGIBLE"), r2.text
    assert r2.json()["detalle"]["posiciones"] == [{"entidad_id": str(renta), "motivo": "OBLIGACION_DE_PAGO"}], r2.text
    assert m.huella(esc.owner) == antes
