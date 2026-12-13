# ============================================================
# GAPTO MOBILE 2027
# Fichero: test_374_f06_06_pat_vistas.py
# Ruta: tests/api/test_374_f06_06_pat_vistas.py
# Descripcion: A3 · F06-06 Patrimonio (PAT-A, F, B, C, E y seccion E «Mis deudas»; contrato tanda A §A3, §A3.2 bis y
#   §A3.5). Por HTTP como gapto_runtime con RLS (reloj fijo 2026-10-10), salvo los calculos puros (comun, ocupacion)
#   y los estados inyectados que se declaran como tales. Cada regla con su valor esperado calculado a mano.
#   Fixtures por SQL como gapto_owner con la GUC (patron f06_01_b2_helpers.como_owner): aperturas de cuentas,
#   movimientos, valoraciones, financiaciones de tipo PRESTAMO, hechos de flujo y posiciones. Son estados que la API
#   no escribe hoy (no hay ruta) y se declaran asi.
# Version: 0.1.0 (F06 0912L tanda A · A3)
# Version: 0.2.0 (F06 S-AUD-1 fase 2 · B3 · O-E4-01; decision 13p-3, cambio de oraculo LEGITIMO POR DECISION):
#   test_l_pat_f_posicion_de_renta_oculta_marca_no_exhaustivo espera la causa generica SALDOS_NO_EXPUESTOS y la
#   AUSENCIA de `ocultas` (antes: OCULTA_POR_EXPOSICION_DE_RENTAS y ocultas == 1). El resto del test no cambia.
# ============================================================
from __future__ import annotations

import datetime as dt
import uuid
from decimal import Decimal

import psycopg
import pytest

import f05_05_helpers as x5
import f06_01_b1_helpers as b
import f06_01_b2_helpers as c2
import vs01_api_helpers as h
from test_293_f06_01h_pago_cuota import LabPago

from app.patrimonio.vistas import comun as c
from app.patrimonio.vistas import ocupacion as oc

HOY = dt.date(2026, 10, 10)


# ------------------------------------------------------------------ fixtures SQL (estado declarado)
def _sql(owner, sentencias: list[tuple[str, tuple]]) -> None:
    with psycopg.connect(h.dsn()) as cn, cn.transaction():
        cn.execute("SET LOCAL ROLE gapto_owner")
        cn.execute("SELECT set_config('gapto.owner_user_id', %s, true)", (str(owner),))
        for sql, params in sentencias:
            cn.execute(sql, params)


def apertura(owner, cuenta, saldo: str, desde: str) -> None:
    _sql(owner, [("UPDATE gapto.cuentas SET saldo_apertura = %s, fecha_inicio_ledger = %s WHERE id = %s",
                  (saldo, desde, cuenta))])


def movimiento(owner, cuenta, fecha: str, importe: str) -> None:
    _sql(owner, [("INSERT INTO gapto.movimientos_tesoreria (id, cuenta_id, fecha_movimiento, importe, confirmado_at, "
                  "clase_movimiento, estado) VALUES (%s, %s, %s, %s, now(), 'AJUSTE_SALDO', 'ACTIVO')",
                  (uuid.uuid4(), cuenta, fecha, importe))])


def valoracion(owner, pid, fecha: str, valor: str, metodo: str = "MERCADO") -> None:
    _sql(owner, [("INSERT INTO gapto.propiedad_valoraciones (id, propiedad_entidad_id, fecha_valoracion, valor_total, "
                  "moneda, metodo) VALUES (%s, %s, %s, %s, 'EUR', %s)", (uuid.uuid4(), pid, fecha, valor, metodo))])


def prestamo(owner, partes: list[tuple], *, apertura_: str | None, desde: str | None = "2026-01-01",
             nombre: str = "Prestamo sintetico", moneda: str = "EUR") -> uuid.UUID:
    fid = uuid.uuid4()
    _sql(owner, [
        ("INSERT INTO gapto.entidades (id, owner_user_id, tipo_entidad, nombre) VALUES (%s, %s, 'FINANCIACION', %s)",
         (fid, owner, nombre)),
        ("INSERT INTO gapto.financiaciones (entidad_id, tipo_financiacion, moneda, capital_original_contratado, "
         "saldo_principal_apertura, fecha_inicio_seguimiento, fecha_inicio, estado) VALUES (%s, 'PRESTAMO', %s, "
         "%s, %s, %s, %s, 'ACTIVA')", (fid, moneda, apertura_ or "1000.00", apertura_,
                                       desde if apertura_ is not None else None, desde)),
        *[("INSERT INTO gapto.entidad_participaciones (id, entidad_id, actor_id, porcentaje, vigente_desde) VALUES "
           "(%s, %s, %s, %s, '2026-01-01')", (uuid.uuid4(), fid, a, p)) for a, p in partes],
    ])
    return fid


def hecho(owner, fecha: str, efectos: list[dict], *, tipo: str = "GASTO", vinculos_hecho=()) -> uuid.UUID:
    """efectos = [{tipo, importe, atribucion: [(actor, importe)] | None, vinculos: [(entidad, relacion)]}]."""
    hid = uuid.uuid4()
    sent = [("INSERT INTO gapto.hechos_financieros (id, owner_user_id, tipo_hecho_id, fecha_hecho, moneda, "
             "presupuestable, estado_localizacion, importe_total, concepto) VALUES (%s, %s, (SELECT id FROM "
             "gapto.tipos_hecho WHERE codigo = %s), %s, 'EUR', false, 'NO_APLICA', %s, 'fixture A3')",
             (hid, owner, tipo, fecha, str(sum(abs(Decimal(e["importe"])) for e in efectos))))]
    for e in efectos:
        eid = uuid.uuid4()
        atr = e.get("atribucion")
        sent.append(("INSERT INTO gapto.hecho_efectos (id, hecho_id, tipo_efecto, importe_delta, estado_atribucion, "
                     "causa_valor_activo) VALUES (%s, %s, %s, %s, %s, %s)",
                     (eid, hid, e["tipo"], e["importe"], e.get("estado", "COMPLETA" if atr else "NO_DISPONIBLE"),
                      e.get("causa"))))
        for actor, imp in atr or []:
            sent.append(("INSERT INTO gapto.efecto_atribuciones (id, efecto_id, actor_id, importe_atribuido, "
                         "porcentaje_aplicado, criterio_atribucion) VALUES (%s, %s, %s, %s, %s, 'MANUAL')",
                         (uuid.uuid4(), eid, actor, imp,
                          str((Decimal(imp) / Decimal(e["importe"]) * 100).quantize(Decimal("0.0001"))))))
        for ent, rel in e.get("vinculos", []):
            sent.append(("INSERT INTO gapto.hecho_entidades (id, hecho_id, efecto_id, entidad_id, tipo_relacion, "
                         "principal, owner_user_id) VALUES (%s, %s, %s, %s, %s, false, %s)",
                         (uuid.uuid4(), hid, eid, ent, rel, owner)))
    for ent, rel in vinculos_hecho:
        sent.append(("INSERT INTO gapto.hecho_entidades (id, hecho_id, efecto_id, entidad_id, tipo_relacion, principal, "
                     "owner_user_id) VALUES (%s, %s, NULL, %s, %s, false, %s)", (uuid.uuid4(), hid, ent, rel, owner)))
    _sql(owner, sent)
    return hid


# ------------------------------------------------------------------ laboratorio de stocks (sin compra)
class LabPat:
    """Owner con corriente y ahorro (100 % mias, sin apertura) y vivienda V (YO 60 / Ana 40 desde 2026-01-01)."""

    def __init__(self, nombre: str = "Piso A3"):
        self.owner, self.actor, self.cli, self.cc, self.ca = x5.entorno(b.RELOJ)
        self.ta = b.tercero(self.cli, "Ana")
        p = b.crear(self.cli, b.alta(b.compartida([b.yo("60"), b.de(self.ta, "40")]), nombre=nombre,
                                     fecha_adquisicion="2026-01-01"))
        self.pid = uuid.UUID(p["id"])
        partes = p["titularidad"]["partes"]
        self.yo = uuid.UUID(next(x["actor_id"] for x in partes if x["yo"]))
        self.ana = uuid.UUID(next(x["actor_id"] for x in partes if not x["yo"]))

    def get(self, ruta: str, **params):
        r = self.cli.get(ruta, params=params, headers=h.AUTH)
        assert r.status_code == 200, r.text
        return r.json()

    def neto(self, fecha: str | None = None) -> dict:
        return self.get("/v1/patrimonio/neto", **({"fecha": fecha} if fecha else {}))


@pytest.fixture()
def pat():
    return LabPat()


def _comp(j: dict, cid) -> dict:
    return next(x for x in j["componentes"] if x["id"] == str(cid))


# ================================================================== comun (C-03), calculo puro
def _k(total: str | None, estado: str = c.CONOCIDO, pct: str = "100", motivo: str | None = None) -> c.Componente:
    return c.Componente("X", uuid.uuid4(), None, "EUR", estado, None if total is None else Decimal(total),
                        Decimal(pct), [motivo] if motivo else [])


def test_c03_rot_tad_08_subtotal_conocido_parcial():
    a = c.agregar([_k("150000"), _k("-80000"), _k(None, c.DESCONOCIDO, motivo="SALDO_APERTURA_DESCONOCIDO")], c.TOTAL)
    assert (a["estado"], a["importe"]) == (c.PARCIAL, Decimal("70000"))
    assert c.agregado_json(a)["rotulo"] == "SUBTOTAL_CONOCIDO" and a["motivos"] == ["SALDO_APERTURA_DESCONOCIDO"]


def test_c03_cero_por_calculo_es_parcial_y_no_inventado():
    a = c.agregar([_k("80000"), _k("-80000"), _k(None, c.DESCONOCIDO, motivo="X")], c.TOTAL)
    assert (a["estado"], a["importe"]) == (c.PARCIAL, Decimal("0"))
    b_ = c.agregar([_k("80000"), _k("-80000")], c.TOTAL)
    assert (b_["estado"], b_["importe"]) == (c.CONOCIDO, Decimal("0"))


def test_c03_sin_base_desconocido_nunca_cero():
    a = c.agregar([_k(None, c.DESCONOCIDO, motivo="X"), _k(None, c.DESCONOCIDO, motivo="Y")], c.MI_PARTE)
    assert (a["estado"], a["importe"]) == (c.DESCONOCIDO, None)
    vacio = c.agregar([], c.TOTAL)
    assert (vacio["estado"], vacio["importe"], vacio["motivos"]) == (c.DESCONOCIDO, None, [c.SIN_COMPONENTES])


def test_c03_tarjeta_no_incluida_ni_hace_parcial():
    t = _k("-500", c.MAS_ADELANTE, motivo=c.TARJETA_FUERA)
    a = c.agregar([_k("1000"), t], c.TOTAL)
    assert (a["estado"], a["importe"]) == (c.CONOCIDO, Decimal("1000")) and len(a["no_incluidos"]) == 1


def test_redondeo_alejandose_de_cero_tambien_en_negativos():
    assert c.centimos(Decimal("2.005")) == "2.01" and c.centimos(Decimal("-2.005")) == "-2.01"
    assert c.porcentaje(Decimal("1"), Decimal("0")) == {"estado": c.NO_APLICA, "valor": None,
                                                       "motivo": "DENOMINADOR_CERO"}


# ================================================================== L-PAT-A por HTTP
def test_l_pat_a_neto_parcial_rot_tad_08_y_mi_parte(pat):
    """V 150.000 (YO 60 %) y prestamo 80.000 (YO 60 %); cuentas sin apertura: Total 70.000 PARCIAL, Mi parte 42.000."""
    valoracion(pat.owner, pat.pid, "2026-09-01", "150000.00")
    valoracion(pat.owner, pat.pid, "2026-09-02", "999999.00", metodo="FISCAL_REFERENCIA")   # no sustituye
    prestamo(pat.owner, [(pat.yo, 60), (pat.ana, 40)], apertura_="80000.00")
    j = pat.neto()
    assert j["bases"]["TOTAL"]["neto"]["estado"] == c.PARCIAL
    assert j["bases"]["TOTAL"]["neto"]["importe"] == "70000.00"
    assert j["bases"]["TOTAL"]["neto"]["rotulo"] == "SUBTOTAL_CONOCIDO"
    assert j["bases"]["MI_PARTE"]["neto"]["importe"] == "42000.00"
    assert "SALDO_APERTURA_DESCONOCIDO" in j["bases"]["TOTAL"]["neto"]["motivos"]
    # con las dos cuentas conocidas: CONOCIDO 73.000 / 45.000
    apertura(pat.owner, pat.cc, "1000.00", "2026-01-01")
    apertura(pat.owner, pat.ca, "2000.00", "2026-01-01")
    j = pat.neto()
    assert (j["bases"]["TOTAL"]["neto"]["estado"], j["bases"]["TOTAL"]["neto"]["importe"]) == (c.CONOCIDO, "73000.00")
    assert j["bases"]["MI_PARTE"]["neto"]["importe"] == "45000.00"


def test_l_pat_a_cero_resultado_de_conocidos_es_parcial(pat):
    valoracion(pat.owner, pat.pid, "2026-09-01", "80000.00")
    prestamo(pat.owner, [(pat.yo, 60), (pat.ana, 40)], apertura_="80000.00")
    n = pat.neto()["bases"]["TOTAL"]["neto"]
    assert (n["estado"], n["importe"]) == (c.PARCIAL, "0.00")


def test_l_pat_a_sin_base_desconocido(pat):
    prestamo(pat.owner, [(pat.yo, 100)], apertura_=None)
    j = pat.neto()
    for base in c.BASES:
        n = j["bases"][base]["neto"]
        assert (n["estado"], n["importe"]) == (c.DESCONOCIDO, None), base
    assert _comp(j, pat.pid)["motivos"] == [c.SIN_VALORACION]


def test_l_pat_a_saldo_desde_fecha_inicio_ledger(pat):
    """Apertura 1.000 el 01-06; +500 el 15-05 (legacy, anterior) y -200 el 01-07: hoy 800; el 31-05 DESCONOCIDO."""
    apertura(pat.owner, pat.cc, "1000.00", "2026-06-01")
    movimiento(pat.owner, pat.cc, "2026-05-15", "500.00")
    movimiento(pat.owner, pat.cc, "2026-07-01", "-200.00")
    assert _comp(pat.neto(), pat.cc)["total"] == "800.00"
    assert _comp(pat.neto("2026-06-30"), pat.cc)["total"] == "1000.00"
    k = _comp(pat.neto("2026-05-31"), pat.cc)
    assert (k["estado"], k["total"], k["motivos"]) == (c.DESCONOCIDO, None, [c.ANTES_DEL_LEDGER])


def test_l_pat_a_cuenta_deshabilitada_y_cerrada_con_saldo_sigue_sumando(pat):
    apertura(pat.owner, pat.cc, "300.00", "2026-01-01")
    _sql(pat.owner, [("UPDATE gapto.cuentas SET enabled = false, fecha_cierre = '2026-08-01' WHERE id = %s", (pat.cc,))])
    k = _comp(pat.neto(), pat.cc)
    assert (k["estado"], k["total"]) == (c.CONOCIDO, "300.00")
    assert c.CUENTA_CERRADA_CON_SALDO in k["detalle"]["avisos"]


def test_l_pat_a_tarjeta_no_incluida(pat):
    t = h.crear_cuenta(pat.owner, [(pat.actor, 100)], tipo="CREDITO", naturaleza="PASIVO")
    apertura(pat.owner, t, "-450.00", "2026-01-01")
    j = pat.neto()
    assert _comp(j, t)["estado"] == c.MAS_ADELANTE
    assert any(x["id"] == str(t) for x in j["bases"]["TOTAL"]["neto"]["no_incluidos"])


def test_l_pat_a_futuro_no_observado(pat):
    j = pat.neto("2026-10-11")
    assert (j["estado"], j["motivo"]) == (c.NO_APLICA, "NO_OBSERVADO")


def test_l_pat_a_participacion_desconocida_nunca_100(pat):
    fid = prestamo(pat.owner, [], apertura_="1000.00")
    k = _comp(pat.neto(), fid)
    assert (k["estado"], k["total"], k["mi_parte"]) == (c.DESCONOCIDO, None, None)
    assert c.PARTICIPACION_DESCONOCIDA in k["motivos"]


# ================================================================== L-PAT-F
def _posicion(owner, tipo: str, contraparte, apertura_: str, *, vinculo=None) -> uuid.UUID:
    pid = uuid.uuid4()
    _sql(owner, [
        ("INSERT INTO gapto.entidades (id, owner_user_id, tipo_entidad, nombre) VALUES (%s, %s, 'DERECHO_OBLIGACION', "
         "'posicion A3')", (pid, owner)),
        ("INSERT INTO gapto.derechos_obligaciones_financieras (entidad_id, tipo, contraparte_actor_id, moneda, "
         "saldo_apertura, fecha_inicio_seguimiento, estado) VALUES (%s, %s, %s, 'EUR', %s, '2026-02-01', 'ACTIVA')",
         (pid, tipo, contraparte, apertura_)),
    ])
    if vinculo is not None:
        hecho(owner, "2026-02-01", [{"tipo": "GASTO", "importe": "10.00", "vinculos": [(vinculo, "AFECTA_A")]}],
              vinculos_hecho=[(pid, "GENERADO_POR")])
    return pid


def test_l_pat_f_m16_elimina_en_total_solo_lo_nacido_de_la_vivienda(pat):
    """Ana es cotitular de V: la posicion nacida de V (300) se elimina en Total y queda en Mi parte; la deuda
    personal con Ana (50, sin evidencia de V) se conserva en las dos (O-20)."""
    de_v = _posicion(pat.owner, "DERECHO_COBRO", pat.ana, "300.00", vinculo=pat.pid)
    personal = _posicion(pat.owner, "DERECHO_COBRO", pat.ana, "50.00")
    j = pat.get("/v1/patrimonio/te-deben")
    assert j["te_deben"]["MI_PARTE"]["importe"] == "350.00"
    assert j["te_deben"]["TOTAL"]["importe"] == "50.00"
    assert j["exhaustivo"] is True
    comps = {x["id"]: x for x in j["contrapartes"][0]["posiciones"]}
    assert comps[str(de_v)]["detalle"]["eliminada_en_total"] is True
    assert "eliminada_en_total" not in comps[str(personal)].get("detalle", {})


def test_l_pat_f_obligacion_resta_y_apertura_desconocida_no_es_cero(pat):
    _posicion(pat.owner, "OBLIGACION_PAGO", pat.ana, "120.00")
    pid = uuid.uuid4()
    _sql(pat.owner, [
        ("INSERT INTO gapto.entidades (id, owner_user_id, tipo_entidad, nombre) VALUES (%s, %s, 'DERECHO_OBLIGACION', "
         "'legacy')", (pid, pat.owner)),
        ("INSERT INTO gapto.derechos_obligaciones_financieras (entidad_id, tipo, contraparte_actor_id, moneda, estado) "
         "VALUES (%s, 'OBLIGACION_PAGO', %s, 'EUR', 'ACTIVA')", (pid, pat.ana))])
    j = pat.get("/v1/patrimonio/te-deben")
    d = j["debes"]["TOTAL"]
    assert (d["estado"], d["importe"]) == (c.PARCIAL, "-120.00")


def test_l_pat_f_posicion_de_renta_oculta_marca_no_exhaustivo(pat, monkeypatch):
    """ESTADO INYECTADO (declarado): la posicion se trata como cobro de renta W3 (cadena D1) sin el flag."""
    from app.patrimonio.vistas import stocks
    oculta = _posicion(pat.owner, "OBLIGACION_PAGO", pat.ana, "70.00", vinculo=pat.pid)
    monkeypatch.setattr(stocks, "_es_renta", lambda s, hechos: bool(hechos))
    j = pat.get("/v1/patrimonio/te-deben")
    assert j["exhaustivo"] is False and j["motivos_no_exhaustivo"] == [c.NO_EXPUESTOS] and "ocultas" not in j
    assert j["debes"]["TOTAL"]["estado"] == c.DESCONOCIDO and j["debes"]["TOTAL"]["importe"] is None
    assert all(p["id"] != str(oculta) for k in j["contrapartes"] for p in k["posiciones"])


# ================================================================== L-PAT-B (NOI)
def test_l_pat_b_noi_excluye_solo_la_naturaleza_financiera(pat):
    """Sep-2026, V (YO 60 / Ana 40, atribucion COMPLETA): renta 1.000; comunidad 200 ASOCIADA (RELACIONADO_CON) al
    prestamo -> sigue en el NOI; comision 50 con AFECTA_A al prestamo -> fuera («costes ligados a prestamos»);
    reforma 5.000 VALOR_ACTIVO -> fuera. NOI 800 Total / 480 Mi parte."""
    f = prestamo(pat.owner, [(pat.yo, 60), (pat.ana, 40)], apertura_="80000.00")
    v = [(pat.pid, "AFECTA_A")]
    hecho(pat.owner, "2026-09-05", [{"tipo": "INGRESO", "importe": "1000.00", "vinculos": v,
                                     "atribucion": [(pat.yo, "600.00"), (pat.ana, "400.00")]}], tipo="INGRESO")
    hecho(pat.owner, "2026-09-10", [{"tipo": "GASTO", "importe": "200.00", "vinculos": v,
                                     "atribucion": [(pat.yo, "120.00"), (pat.ana, "80.00")]}],
          vinculos_hecho=[(f, "RELACIONADO_CON")])
    hecho(pat.owner, "2026-09-12", [{"tipo": "GASTO", "importe": "50.00", "vinculos": v + [(f, "AFECTA_A")],
                                     "atribucion": [(pat.yo, "30.00"), (pat.ana, "20.00")]}])
    hecho(pat.owner, "2026-09-15", [{"tipo": "VALOR_ACTIVO", "importe": "5000.00", "vinculos": v,
                                     "causa": "TRANSFORMACION_CAPITALIZABLE"}], tipo="MEJORA_PATRIMONIAL")
    j = pat.get("/v1/patrimonio/flujos", desde="2026-09-01", hasta="2026-10-01")
    viv = j["viviendas"][0]
    assert viv["rentas"]["total"]["importe"] == "1000.00" and viv["rentas"]["mi_parte"]["importe"] == "600.00"
    assert viv["gastos_operativos"]["total"]["importe"] == "200.00"
    assert viv["costes_ligados_a_prestamos"]["total"]["importe"] == "50.00"
    assert viv["noi"]["total"] == {"estado": c.CONOCIDO, "importe": "800.00", "motivos": []}
    assert viv["noi"]["mi_parte"]["importe"] == "480.00"


def test_l_pat_b_atribucion_no_disponible_parcial_y_varias_viviendas_sin_imputar(pat):
    otra = uuid.UUID(b.crear(pat.cli, b.alta(b.solo_mia(), nombre="Garaje A3", fecha_adquisicion="2026-01-01"))["id"])
    hecho(pat.owner, "2026-09-05", [{"tipo": "INGRESO", "importe": "1000.00", "vinculos": [(pat.pid, "AFECTA_A")],
                                     "atribucion": [(pat.yo, "600.00"), (pat.ana, "400.00")]}], tipo="INGRESO")
    hecho(pat.owner, "2026-09-06", [{"tipo": "GASTO", "importe": "100.00", "vinculos": [(pat.pid, "AFECTA_A")]}])
    hecho(pat.owner, "2026-09-07", [{"tipo": "GASTO", "importe": "40.00"}],
          vinculos_hecho=[(pat.pid, "AFECTA_A"), (otra, "AFECTA_A")])
    j = pat.get("/v1/patrimonio/flujos", desde="2026-09-01", hasta="2026-10-01", propiedad_id=str(pat.pid))
    viv = j["viviendas"][0]
    assert viv["gastos_operativos"]["total"]["importe"] == "100.00"            # el de dos viviendas no se duplica
    assert viv["gastos_operativos"]["mi_parte"]["estado"] == c.DESCONOCIDO     # unico efecto NO_DISPONIBLE
    assert viv["noi"]["mi_parte"]["estado"] == c.PARCIAL
    assert [x["motivo"] for x in j["sin_imputar"]] == ["IMPUTACION_A_VARIAS_VIVIENDAS_SIN_REPARTO"]


def test_l_pat_b_periodo_futuro_y_recorte_hasta_hoy(pat):
    assert pat.get("/v1/patrimonio/flujos", desde="2026-11-01", hasta="2026-12-01")["estado"] == c.NO_APLICA
    j = pat.get("/v1/patrimonio/flujos", desde="2026-10-01", hasta="2026-11-01")
    assert (j["hasta_exclusiva"], j["rotulos"]) == ("2026-10-11", ["HASTA_HOY"])


# ================================================================== L-PAT-C (puro y HTTP)
def _k_(tipo="ALQUILER_VIVIENDA", ini="2026-01-01", prev=None, real=None, hab=None, estado="FORMALIZADO"):
    f = dt.date.fromisoformat
    return {"tipo_contrato": tipo, "habitacion": hab, "estado_documental": estado, "fecha_inicio": f(ini),
            "fecha_fin_prevista": prev and f(prev), "fecha_fin_real": real and f(real)}


def _dias(desde, hasta):
    return oc._dias(dt.date.fromisoformat(desde), dt.date.fromisoformat(hasta))


def test_l_pat_c_rot_tad_09_union_sin_duplicar_dias():
    """Sep (30 dias): dos contratos de vivienda solapados del 1 al 20 y del 10 al 30 -> 30/30 = 100 %, no 150 %."""
    r = oc.calcular([_k_(ini="2026-09-01", real="2026-09-20"), _k_(ini="2026-09-10", real="2026-09-30")], 3,
                    _dias("2026-09-01", "2026-10-01"), HOY, None)
    assert (r["valor"], r["dias_ocupados"]) == ("100.00", 30) and oc.SOLAPE in r["motivos"]


def test_l_pat_c_fin_previsto_vencido_sin_confirmar():
    """Sep: contrato hasta el 15 previsto (vencido) sin fin real -> 15/30 = 50 % PARCIAL, 15 dias sin confirmar."""
    r = oc.calcular([_k_(ini="2026-09-01", prev="2026-09-15")], 3, _dias("2026-09-01", "2026-10-01"), HOY, None)
    assert (r["estado"], r["valor"], r["dias_sin_confirmar"]) == (c.PARCIAL, "50.00", 15)


def test_l_pat_c_habitaciones_no_acreditadas_no_se_proyectan():
    dias = _dias("2026-09-01", "2026-10-01")
    sin = oc.calcular([_k_(tipo="HABITACION", hab=1, ini="2026-09-01")], 2, dias, HOY, None)
    assert (sin["estado"], sin["valor"]) == (c.DESCONOCIDO, None)
    mitad = oc.calcular([_k_(tipo="HABITACION", hab=1, ini="2026-09-01")], 2, dias, HOY, dt.date(2026, 9, 16))
    assert (mitad["estado"], mitad["valor"], mitad["dias_disponibles"]) == (c.PARCIAL, "50.00", 30)
    assert oc.HAB_NO_ACREDITADO in mitad["motivos"]


def test_l_pat_c_ventana_vacia_no_aplica_y_borrador_no_ocupa():
    assert oc.calcular([], 2, [], HOY, None)["estado"] == c.NO_APLICA
    r = oc.calcular([_k_(estado="BORRADOR")], 1, _dias("2026-09-01", "2026-10-01"), HOY, None)
    assert r["valor"] == "0.00"


def test_l_pat_c_http_tenencia_recorta_la_ventana(pat):
    j = pat.get("/v1/patrimonio/ocupacion", desde="2025-12-01", hasta="2026-01-01")
    assert j["viviendas"] == [] or j["viviendas"][0]["estado"] == c.NO_APLICA


# ================================================================== L-PAT-E
def test_l_pat_e_serie_calculada_con_huecos_explicitos(pat):
    apertura(pat.owner, pat.cc, "1000.00", "2026-08-15")
    valoracion(pat.owner, pat.pid, "2026-07-01", "100000.00")
    j = pat.get("/v1/patrimonio/series", desde="2026-07-01", hasta="2026-10-31")
    assert j["naturaleza"] == "SERIE_CALCULADA" and [p["mes"] for p in j["puntos"]] == [
        "2026-07", "2026-08", "2026-09", "2026-10"]
    julio = j["puntos"][0]["neto"]["TOTAL"]
    assert julio["estado"] == c.PARCIAL and julio["importe"] == "100000.00"      # cuentas antes del ledger: huecos
    assert j["puntos"][-1]["fecha_stock"] == "2026-10-10"


# ================================================================== seccion E: L-FIN, W-E9..W-E13
@pytest.fixture()
def lab():
    return LabPago()


def test_l_fin_intereses_12m_pagados_frente_al_plan(lab):
    """Se paga la cuota 1 (intereses 333,33): Intereses 12 m = 333,33 (Total) y 200,00 (60 %), no el plan."""
    assert lab.pagar(1, lab.cuerpo()).status_code == 200
    r = lab.cli.get(f"/v1/financiaciones/{lab.f}", headers=h.AUTH)
    assert r.status_code == 200, r.text
    i = r.json()["intereses_12m"]
    assert (i["estado"], i["total"], i["pagos"]) == (c.CONOCIDO, "333.33", 1)
    assert i["mi_parte"]["importe"] == "200.00"
    plan = sum(Decimal(q["interes"]) for q in r.json()["cuotas"] if q["vencimiento"] <= "2026-10-10")
    assert plan != Decimal("333.33")
    assert r.json()["deuda"]["total"] == "159701.14"


def test_l_fin_historia_incompleta_en_la_ventana_no_construye_cero(lab):
    """ESTADO INYECTADO: financiacion legacy con seguimiento 2026-06-01 y prestamo anterior (2020): sin pagos en la
    ventana -> DESCONOCIDO, no 0."""
    fid = prestamo(lab.owner, [(lab.actor, 100)], apertura_="5000.00", desde="2026-06-01")
    _sql(lab.owner, [("UPDATE gapto.financiaciones SET fecha_inicio = '2020-01-01' WHERE entidad_id = %s", (fid,))])
    i = lab.cli.get(f"/v1/financiaciones/{fid}", headers=h.AUTH).json()["intereses_12m"]
    assert (i["estado"], i["total"]) == (c.DESCONOCIDO, None) and i["motivos"] == ["HISTORIA_INCOMPLETA_EN_LA_VENTANA"]


def test_l_fin_listado_y_ficha(lab):
    j = lab.cli.get("/v1/financiaciones", headers=h.AUTH).json()
    assert [x["financiacion_id"] for x in j["financiaciones"]] == [str(lab.f)]
    assert j["total_deuda"]["TOTAL"]["importe"] == "160000.00"
    assert j["total_deuda"]["MI_PARTE"]["importe"] == "96000.00"
    assert j["financiaciones"][0]["vivienda"]["estado"] == c.MAS_ADELANTE
    assert lab.cli.get(f"/v1/financiaciones/{uuid.uuid4()}", headers=h.AUTH).status_code == 404


# ------------------------------------------------------------------ W-E11 y AJ-TA-14
def _version(lab) -> int:
    return lab.cli.get(f"/v1/financiaciones/{lab.f}", headers=h.AUTH).json()["row_version"]


def _e11(lab, **cuerpo):
    base = {"intencion_id": str(uuid.uuid4()), "row_version": _version(lab)}
    return lab.cli.post(f"/v1/financiaciones/{lab.f}/banco-nombre", json={**base, **cuerpo}, headers=h.AUTH)


TABLAS_ECONOMICAS = ("financiaciones", "financiacion_cuotas", "financiacion_condiciones_versiones", "previsiones",
                     "hechos_financieros", "hecho_efectos", "movimientos_tesoreria", "entidad_participaciones",
                     "derechos_obligaciones_financieras")


def _huella_economica() -> dict:
    hu = b.huellas(TABLAS_ECONOMICAS)
    return {k: v for k, v in hu.items()}


@pytest.mark.parametrize("n, codigo", [(159, None), (160, None), (161, "NOMBRE_DEMASIADO_LARGO"),
                                       (200, "NOMBRE_DEMASIADO_LARGO")])
def test_w_e11_limite_160(lab, n, codigo):
    r = _e11(lab, nombre="ñ" * n)
    if codigo is None:
        assert r.status_code == 200, r.text
        assert lab.sql("SELECT char_length(nombre) FROM gapto.entidades WHERE id = %s", (lab.f,)) == [(n,)]
    else:
        assert (r.status_code, r.json()["codigo"]) == (422, codigo), r.text


@pytest.mark.parametrize("nombre, codigo", [("", "NOMBRE_VACIO"), ("   ", "NOMBRE_VACIO")])
def test_w_e11_nombre_vacio_o_en_blanco(lab, nombre, codigo):
    r = _e11(lab, nombre=nombre)
    assert (r.status_code, r.json()["codigo"]) == (422, codigo)


def test_w_e11_unicode_auditoria_version_y_sin_colateral(lab):
    antes = _huella_economica()
    v = _version(lab)
    intencion = str(uuid.uuid4())
    cuerpo = {"intencion_id": intencion, "row_version": v, "nombre": "Hipoteca  casa 🏠 ñandú"}
    r = lab.cli.post(f"/v1/financiaciones/{lab.f}/banco-nombre", json=cuerpo, headers=h.AUTH)
    assert r.status_code == 200 and r.json()["nombre"] == "Hipoteca casa 🏠 ñandú" and r.json()["row_version"] == v + 1
    assert c2.auditorias(lab.owner, intencion) == [("entidades", "ACTUALIZAR")]
    despues = _huella_economica()
    assert {k: v_ for k, v_ in despues.items() if k != "financiaciones"} == {
        k: v_ for k, v_ in antes.items() if k != "financiaciones"}
    assert despues["financiaciones"] == antes["financiaciones"]
    r2 = lab.cli.post(f"/v1/financiaciones/{lab.f}/banco-nombre", json=cuerpo, headers=h.AUTH)
    assert r2.status_code == 200 and r2.json()["idempotente"] is True
    r3 = _e11(lab, nombre="otro", row_version=v)
    assert (r3.status_code, r3.json()["codigo"]) == (409, "VERSION_DESFASADA")


def test_w_e11_banco_elegible_por_rol_y_no_elegible(lab):
    sin_rol = b.tercero(lab.cli, "Banco sin rol", naturaleza="EMPRESA")
    r = _e11(lab, banco_tercero_id=str(sin_rol))
    assert (r.status_code, r.json()["codigo"]) == (422, "FINANCIADOR_NO_ELEGIBLE")
    persona = b.tercero(lab.cli, "Pepe", naturaleza="PERSONA")
    c2.como_owner(lab.owner, "INSERT INTO gapto.tercero_roles (tercero_id, rol_codigo) VALUES (%s, 'FINANCIADOR')",
                  (persona,))
    r = _e11(lab, banco_tercero_id=str(persona))
    assert (r.status_code, r.json()["codigo"]) == (422, "FINANCIADOR_NO_ELEGIBLE")       # persona en una HIPOTECA
    banco = b.tercero(lab.cli, "Banco nuevo", naturaleza="EMPRESA")
    c2.como_owner(lab.owner, "INSERT INTO gapto.tercero_roles (tercero_id, rol_codigo) VALUES (%s, "
                  "'ENTIDAD_FINANCIERA')", (banco,))
    r = _e11(lab, banco_tercero_id=str(banco))
    assert r.status_code == 200, r.text
    assert lab.sql("SELECT a.tercero_id FROM gapto.financiaciones f JOIN gapto.actores_financieros a "
                   "ON a.id = f.financiador_actor_id WHERE f.entidad_id = %s", (lab.f,)) == [(banco,)]


def test_aj_ta_14_nombre_automatico_dentro_de_160():
    from app.hipotecas.alta import nombre_automatico
    largo = "Calle " + "x" * 200
    n = nombre_automatico(largo)
    assert len(n) == 160 and n.startswith("Hipoteca · Calle ") and n.endswith("…")
    assert nombre_automatico(largo) == n
    assert nombre_automatico("Piso ñ 🏠") == "Hipoteca · Piso ñ 🏠"
    assert len(nombre_automatico("y" * 149)) == 160 and not nombre_automatico("y" * 149).endswith("…")


def test_aj_ta_14_alta_con_propiedad_de_160_caracteres():
    from test_289_f06_01h_alta_en_compra import LabHip
    lab = LabHip()
    c2.como_owner(lab.owner, "UPDATE gapto.entidades SET nombre = %s WHERE id = %s", ("Ç" * 160, lab.pid))
    cuerpo = lab.peticion_hip()
    r = lab.compra(cuerpo)
    assert r.status_code == 200, r.text
    f = uuid.uuid5(uuid.UUID(cuerpo["intencion_id"]), "gapto.f06.hipoteca.financiacion")
    nombre = lab.sql("SELECT nombre FROM gapto.entidades WHERE id = %s", (f,))[0][0]
    assert len(nombre) == 160 and nombre.startswith("Hipoteca · ÇÇÇ") and nombre.endswith("…")


# ------------------------------------------------------------------ W-E13
def _e13(lab, desde: int, cuenta, **extra):
    cuerpo = {"intencion_id": str(uuid.uuid4()), "row_version": _version(lab), "desde_cuota": desde,
              "cuenta_id": str(cuenta), **extra}
    return lab.cli.post(f"/v1/financiaciones/{lab.f}/cuenta-cargo", json=cuerpo, headers=h.AUTH)


def _cuentas_cuotas(lab) -> dict[int, uuid.UUID]:
    return dict(lab.sql("SELECT q.numero_cuota, p.cuenta_salida_esperada_id FROM gapto.financiacion_cuotas q "
                        "JOIN gapto.previsiones p ON p.id = q.prevision_id WHERE q.financiacion_entidad_id = %s",
                        (lab.f,)))


def _posiciones(lab) -> int:
    return lab.sql("SELECT count(*) FROM gapto.derechos_obligaciones_financieras")[0][0]


def test_w_e13_no_toca_las_pagadas_y_sin_posicion_por_reparto(lab):
    assert lab.pagar(1, lab.cuerpo()).status_code == 200
    antes, pos = _cuentas_cuotas(lab), _posiciones(lab)
    nueva = h.crear_cuenta(lab.owner, [(lab.actor, 50), (uuid.UUID(lab.a), 50)], capacidades=("PAGAR_GASTO",))
    r = _e13(lab, 1, nueva)
    assert r.status_code == 200, r.text
    j = r.json()
    assert j["actualizadas"] == list(range(2, 361)) and j["no_cambiadas"] == [{"numero": 1, "motivo": "PAGADA"}]
    assert j["aviso_reparto_distinto"] is True and _posiciones(lab) == pos               # INV-04
    despues = _cuentas_cuotas(lab)
    assert despues[1] == antes[1] and all(despues[n] == nueva for n in range(2, 361))


def test_w_e13_rot_tad_07_varias_cuentas_anteriores(lab):
    x = h.crear_cuenta(lab.owner, [(lab.actor, 100)], capacidades=("PAGAR_GASTO",))
    y = h.crear_cuenta(lab.owner, [(lab.actor, 100)], capacidades=("PAGAR_GASTO",))
    assert _e13(lab, 100, x).status_code == 200
    r = _e13(lab, 50, y)
    assert r.status_code == 200, r.text
    m = _cuentas_cuotas(lab)
    assert {m[n] for n in range(50, 361)} == {y} and m[49] == lab.cd


def test_w_e13_serie_frente_a_pago_cierre_y_capacidad(lab):
    nueva = h.crear_cuenta(lab.owner, [(lab.actor, 100)], capacidades=("PAGAR_GASTO",))
    assert _e13(lab, 1, nueva).status_code == 200
    r = lab.pagar(1, lab.cuerpo(cuenta=nueva))                                          # el pago sigue funcionando
    assert r.status_code == 200, r.text
    cerrada = h.crear_cuenta(lab.owner, [(lab.actor, 100)], capacidades=("PAGAR_GASTO",))
    _sql(lab.owner, [("UPDATE gapto.cuentas SET enabled = false, fecha_cierre = '2026-10-01' WHERE id = %s",
                      (cerrada,))])
    r = _e13(lab, 2, cerrada)
    assert (r.status_code, r.json()["codigo"]) == (422, "CUENTA_NO_VALIDA_EN_FECHA")
    sin_cap = h.crear_cuenta(lab.owner, [(lab.actor, 100)], capacidades=("RECIBIR_INGRESO",))
    r = _e13(lab, 2, sin_cap)
    assert (r.status_code, r.json()["codigo"]) == (422, "CUENTA_NO_VALIDA_EN_FECHA")
    assert r.json()["detalle"]["cuotas"][0]["motivo"] == "SIN_CAPACIDAD"


def test_w_e13_cambio_concurrente_del_calendario(lab, monkeypatch):
    """ESTADO INYECTADO: la relectura bajo el lock de la financiacion ve una cuenta no bloqueada. Un cambio -> un
    reintento y exito; cambios en los dos intentos -> CALENDARIO_CAMBIO_CONCURRENTE sin escribir."""
    from app.patrimonio import cuenta_cargo as cc
    real = cc._cuotas
    nueva = h.crear_cuenta(lab.owner, [(lab.actor, 100)], capacidades=("PAGAR_GASTO",))
    llamadas = {"n": 0, "falsear": 1}

    def falsa(sesion, fid, n):
        filas = real(sesion, fid, n)
        llamadas["n"] += 1
        if llamadas["n"] % 2 == 0 and llamadas["n"] // 2 <= llamadas["falsear"]:     # la relectura de un intento
            filas = [(f[0], f[1], f[2], f[3], uuid.uuid4(), f[5]) for f in filas]
        return filas

    monkeypatch.setattr(cc, "_cuotas", falsa)
    assert _e13(lab, 300, nueva).status_code == 200
    llamadas.update(n=0, falsear=2)
    otra = h.crear_cuenta(lab.owner, [(lab.actor, 100)], capacidades=("PAGAR_GASTO",))
    antes = _cuentas_cuotas(lab)
    r = _e13(lab, 300, otra)
    assert (r.status_code, r.json()["codigo"]) == (409, "CALENDARIO_CAMBIO_CONCURRENTE")
    assert _cuentas_cuotas(lab) == antes


def test_w_e13_orden_de_locks_cuentas_antes_que_financiacion(lab, monkeypatch):
    """Espia de sentencias: todas las cuentas (FOR SHARE, orden UUID) antes del FOR NO KEY UPDATE de la financiacion."""
    from app.core import unidad_trabajo as ut
    vistas: list[str] = []
    original = ut.SesionMotor.uno

    def espia(self, sql, params=()):
        if "FOR SHARE" in sql or "FOR NO KEY UPDATE" in sql:
            vistas.append(("CUENTA:" + str(params[0])) if "gapto.cuentas " in sql else
                          ("FIN" if "financiaciones f" in sql else sql[:30]))
        return original(self, sql, params)

    monkeypatch.setattr(ut.SesionMotor, "uno", espia)
    x = h.crear_cuenta(lab.owner, [(lab.actor, 100)], capacidades=("PAGAR_GASTO",))
    assert _e13(lab, 10, x).status_code == 200
    cuentas = [v for v in vistas if v.startswith("CUENTA:")]
    assert cuentas == sorted(cuentas, key=lambda v: v.split(":")[1]) and len(cuentas) == 2
    assert vistas.index("FIN") > max(vistas.index(v) for v in cuentas)


# ------------------------------------------------------------------ foto y RLS
def test_resumen_en_una_foto_repeatable_read(pat, monkeypatch):
    from app.core import unidad_trabajo as ut
    sentencias = []
    original = ut.psycopg.Connection.execute if hasattr(ut.psycopg, "Connection") else None

    def espia(self, query, params=None, **kw):
        if isinstance(query, str) and query.startswith("SET TRANSACTION"):
            sentencias.append(query)
        return original(self, query, params, **kw)

    monkeypatch.setattr(psycopg.Connection, "execute", espia)
    j = pat.get("/v1/patrimonio/resumen", desde="2026-09-01", hasta="2026-10-01")
    assert set(j) == {"hoy", "neto", "te_deben", "flujos", "ocupacion"}
    assert sentencias == ["SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY"]


def test_rls_otro_owner_no_ve_nada(pat):
    otro = LabPat(nombre="Piso ajeno")
    valoracion(otro.owner, otro.pid, "2026-09-01", "500000.00")
    assert all(x["id"] != str(otro.pid) for x in pat.neto()["componentes"])
