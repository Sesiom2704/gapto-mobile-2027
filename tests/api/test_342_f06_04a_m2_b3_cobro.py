# ============================================================
# GAPTO MOBILE 2027
# Fichero: test_342_f06_04a_m2_b3_cobro.py
# Ruta: tests/api/test_342_f06_04a_m2_b3_cobro.py
# Descripcion: F06-04a M2 B3 (mandato 56f7f138…): W2/W3, cobro de una renta (contrato F06-04 E2 §4 R-07..R-11, §5
#   W2/W3, §7 O-REN-04, 05, 06, 08, 10, 10b, 34 y G-01-l; §8 G-REN-07, 08b, 10, 10b; T5 v1.1 op 1 G-01-a..l y op 2
#   G-02-a..i; paquete RN v1.1 RN-05b y RN-09; B1-fix punto 3 de la decision 2026-12-03u). Cliente HTTP real con
#   `rentas_04a=True`, como gapto_runtime con RLS. Todo rechazo comprueba la huella completa de la base (0 filas).
#   Montaje: vivienda con titularidad por la ruta de propiedades (cambios programados con `desde`), contrato firmado,
#   renta W1 y cuentas sinteticas (una solo mia y una compartida). La concurrencia (O-REN-08b, cobro ∥ perdon) va en
#   B9, en serie y determinista; V15/V18 y el resto de G-02-j, en B6.
# Version: 0.2.0 (F06-04a M3, mandato 0e9c3045…, contrato M3 v0.4 §3 E-M3-01): una cuenta PROPIA cuya causa es
#   SIN_CAPACIDAD se rechaza con CUENTA_SIN_CAPACIDAD 409 («Esa cuenta no puede recibir cobros.»), no con
#   CUENTA_DESCONOCIDA 422 (test_fecha_futura_y_cuenta_sin_capacidad_de_ingreso). El resto no cambia.
# Version: 0.1.0 (F06-04a M2 B3)
# ============================================================

from __future__ import annotations

import ast
import datetime as dt
import decimal
import pathlib
import uuid

import pytest

import f05_05_helpers as x5
import f06_01_b1_helpers as b
import f06_02_03_helpers as c
import test_340_f06_04a_m2_b1_alta_renta as b1
import vs01_api_helpers as h

D = decimal.Decimal
RAIZ = pathlib.Path(__file__).resolve().parents[2]
COBRO = "/v1/alquileres/cobro"


# ------------------------------------------------------------------ montaje
class M:
    """Escena: owner, actores (yo y cotitulares por nombre), vivienda, contrato con renta W1, cuentas."""

    def __init__(self, *, partes=(("yo", "50"), ("Simon", "50")), cambios=(), inicio="2026-12-01",
                 fin="2027-06-30", importe="380.00", alta="2026-12-01T10:00:00", cuenta_comp=None):
        self.owner, self.yo = h.crear_tenant()
        self.cli = h.cliente(self.owner, reloj=x5.reloj(alta), rentas_04a=True)
        nombres = sorted(({n for n, _ in partes} | {n for _, ps in cambios for n, _ in ps}) - {"yo"})
        self.terceros = {n: b.tercero(self.cli, n, "PERSONA") for n in nombres}
        prop = b.crear(self.cli, b.alta(self._tit(partes, "2025-01-01"), habitaciones=4,
                                        nombre=f"FUEN {uuid.uuid4().hex[:4]}"))
        for desde, ps in cambios:                                       # cambios programados de titularidad
            r = b.post(self.cli, f"/v1/propiedades/{prop['id']}/titularidad",
                       b.cambio(prop, self._tit(ps, desde), motivo="cambio de reparto (test)"))
            assert r.status_code == 200, r.text
            prop = r.json()["propiedad"]
        self.propiedad = uuid.UUID(prop["id"])
        self.actor = {"yo": self.yo, **{n: c.uno(self.owner, "SELECT id FROM gapto.actores_financieros "
                                                             "WHERE tercero_id = %s", (t,))
                                         for n, t in self.terceros.items()}}
        inq = c.tercero(self.cli, "Inquilina")
        self.contrato = c.crear_firmado(self.cli, self.propiedad, inq, habitacion=2, inicio=inicio,
                                        fecha_fin_prevista=fin, nombre=f"FUEN-2-{uuid.uuid4().hex[:4]}")
        self.kid = uuid.UUID(self.contrato["id"])
        b1.ok(b1.renta(self.cli, self.kid, importe, marca=b1.marca_nueva()))
        self.regla = c.uno(self.owner, "SELECT regla_renta_id FROM gapto.contratos WHERE entidad_id = %s", (self.kid,))
        self.mia = h.crear_cuenta(self.owner, [(self.yo, 100)], tipo="CORRIENTE")
        reparto = cuenta_comp if cuenta_comp is not None else [(n, int(D(p))) for n, p in partes]
        self.comp = h.crear_cuenta(self.owner, [(self.actor[n], p) for n, p in reparto], tipo="CORRIENTE") \
            if reparto and all(n in self.actor for n, _ in reparto) else None

    def _tit(self, partes, desde):
        if list(partes) == [("yo", "100")]:
            return b.solo_mia(desde)
        return b.compartida([b.yo(p) if n == "yo" else b.de(self.terceros[n], p) for n, p in partes], desde=desde)

    def cliente(self, iso):
        return h.cliente(self.owner, reloj=x5.reloj(iso), rentas_04a=True)

    def prevision(self, objetivo: dt.date) -> uuid.UUID:
        return c.uno(self.owner, "SELECT p.id FROM gapto.previsiones p JOIN gapto.regla_versiones v "
                                 "ON v.id = p.regla_version_id WHERE v.regla_id = %s AND p.fecha_objetivo_regla = %s",
                     (self.regla, objetivo))

    def version(self, pid) -> int:
        return c.uno(self.owner, "SELECT row_version FROM gapto.previsiones WHERE id = %s", (pid,))

    def cobrar(self, cli, pid, cuenta, importe, fecha, *, obligaciones=(), intencion=None, version=None, contrato=None):
        cuerpo = {"intencion_id": str(intencion or uuid.uuid4()), "contrato_id": str(contrato or self.kid),
                  "prevision_id": str(pid), "prevision_row_version": self.version(pid) if version is None else version,
                  "cuenta_id": str(cuenta), "fecha_cobro": fecha, "importe": importe,
                  "obligaciones": [{"actor_id": str(self.actor[n]), "importe": v} for n, v in obligaciones]}
        return cli.post(COBRO, json=cuerpo, headers=h.AUTH)

    # ---- lecturas del agregado
    def q(self, sql, params=()):
        return h.leer(self.owner, sql, params)

    def atribuciones(self, hecho) -> dict[str, str]:
        nombre = {v: k for k, v in self.actor.items()}
        return {nombre[a]: str(D(i).quantize(D("0.01"))) for a, i in self.q(
            "SELECT a.actor_id, a.importe_atribuido FROM gapto.efecto_atribuciones a JOIN gapto.hecho_efectos e "
            "ON e.id = a.efecto_id WHERE e.hecho_id = %s AND e.tipo_efecto = 'INGRESO'", (hecho,))}

    def obligaciones(self, hecho) -> dict[str, str]:
        nombre = {v: k for k, v in self.actor.items()}
        return {nombre[a]: str(D(i).quantize(D("0.01"))) for a, i in self.q(
            "SELECT d.contraparte_actor_id, ef.importe_delta FROM gapto.hecho_entidades v "
            "JOIN gapto.derechos_obligaciones_financieras d ON d.entidad_id = v.entidad_id "
            "JOIN gapto.hecho_efectos ef ON ef.id = v.efecto_id WHERE v.hecho_id = %s AND d.tipo = 'OBLIGACION_PAGO'",
            (hecho,))}

    def efectos(self, hecho) -> list[str]:
        return sorted(f"{t}:{D(i).quantize(D('0.01'))}" for t, i in self.q(
            "SELECT tipo_efecto, importe_delta FROM gapto.hecho_efectos WHERE hecho_id = %s", (hecho,)))

    def movimientos(self, cuenta) -> D:
        return D(c.uno(self.owner, "SELECT COALESCE(sum(importe), 0) FROM gapto.movimientos_tesoreria "
                                   "WHERE cuenta_id = %s", (cuenta,))).quantize(D("0.01"))

    def prevision_estado(self, pid) -> tuple[str, bool, str]:
        e, rec, cobrado = self.q(
            "SELECT p.estado, p.recalculo_automatico, (SELECT COALESCE(sum(importe_asignado), 0) "
            "FROM gapto.prevision_hechos WHERE prevision_id = p.id) FROM gapto.previsiones p WHERE p.id = %s",
            (pid,))[0]
        return e, rec, str(D(cobrado).quantize(D("0.01")))


def ok(r) -> dict:
    assert r.status_code == 200, r.text
    return r.json()


DIC, ENE, NOV = dt.date(2026, 12, 1), dt.date(2027, 1, 1), dt.date(2026, 11, 1)


# ------------------------------------------------------------------ W2 (RN-05b)
def test_o_ren_04_cobro_w2_cuenta_compartida_coincidente():
    m = M()
    cli = m.cliente("2026-12-02T10:00:00")
    pid = m.prevision(DIC)
    r = ok(m.cobrar(cli, pid, m.comp, "380.00", "2026-12-02"))
    hecho = uuid.UUID(r["hecho_id"])
    assert r["modo"] == "W2" and r["idempotente"] is False and r["obligaciones"] == []
    assert m.q("SELECT fecha_hecho, importe_total FROM gapto.hechos_financieros WHERE id = %s", (hecho,)) == [
        (dt.date(2026, 12, 2), D("380.0000"))]
    assert m.atribuciones(hecho) == {"yo": "190.00", "Simon": "190.00"}
    assert m.efectos(hecho) == ["INGRESO:380.00"]
    assert m.movimientos(m.comp) == D("380.00")
    assert c.uno(m.owner, "SELECT count(*) FROM gapto.derechos_obligaciones_financieras") == 0       # P = 0
    assert m.prevision_estado(pid) == ("REALIZADA", False, "380.00")
    assert c.uno(m.owner, "SELECT count(*) FROM gapto.prevision_hechos WHERE hecho_id = %s", (hecho,)) == 1


def test_rn09_afecta_a_vivienda_a_nivel_de_efecto_y_categoria_de_la_regla():
    m = M()
    cli = m.cliente("2026-12-02T10:00:00")
    hecho = uuid.UUID(ok(m.cobrar(cli, m.prevision(DIC), m.comp, "380.00", "2026-12-02"))["hecho_id"])
    filas = m.q("SELECT v.entidad_id, v.tipo_relacion, v.principal, e.tipo_efecto FROM gapto.hecho_entidades v "
                "JOIN gapto.hecho_efectos e ON e.id = v.efecto_id WHERE v.hecho_id = %s AND v.tipo_relacion = 'AFECTA_A'",
                (hecho,))
    assert filas == [(m.propiedad, "AFECTA_A", True, "INGRESO")]
    assert c.uno(m.owner, "SELECT count(*) FROM gapto.hecho_entidades WHERE hecho_id = %s AND efecto_id IS NULL",
                 (hecho,)) == 0
    assert c.uno(m.owner, "SELECT e.categoria_id = v.categoria_id FROM gapto.hecho_efectos e, gapto.regla_versiones v "
                          "WHERE e.hecho_id = %s AND v.regla_id = %s", (hecho, m.regla)) is True


def test_b1fix_punto3_cobro_presupuestable_y_obligacion_no_es_naturaleza_presupuestable():
    # Decision 2026-12-03u: el INGRESO del cobro cuenta para el presupuesto; la obligacion con el cotitular (efecto
    # DEUDA del mismo hecho) nunca es naturaleza presupuestable (GASTO/INGRESO), IC-2.
    m = M()
    cli = m.cliente("2026-12-02T10:00:00")
    w2 = uuid.UUID(ok(m.cobrar(cli, m.prevision(DIC), m.comp, "380.00", "2026-12-02"))["hecho_id"])
    w3 = uuid.UUID(ok(m.cobrar(cli, m.prevision(ENE), m.mia, "100.00", "2026-12-02",
                               obligaciones=[("Simon", "50.00")]))["hecho_id"])
    for hecho in (w2, w3):
        assert c.uno(m.owner, "SELECT presupuestable FROM gapto.hechos_financieros WHERE id = %s", (hecho,)) is True
    assert m.efectos(w3) == ["DEUDA:50.00", "INGRESO:100.00"]
    from app.services.compuesto_service import NATURALEZAS_PRESUPUESTABLES
    assert "DEUDA" not in NATURALEZAS_PRESUPUESTABLES


def test_o_ren_06_cuenta_compartida_con_vivienda_solo_mia_cuenta_reparto_distinto():
    m = M(partes=(("yo", "100"),), cuenta_comp=[])
    otro = h.crear_actor_tercero(m.owner)
    comp = h.crear_cuenta(m.owner, [(m.yo, 50), (otro, 50)])
    cli = m.cliente("2026-12-02T10:00:00")
    antes = c.huella()
    c.rechazo_sin_cambios(cli, m.cobrar(cli, m.prevision(DIC), comp, "380.00", "2026-12-02"), 422,
                          "CUENTA_REPARTO_DISTINTO", antes)


def test_g_01_j_se_conserva_la_igualdad_en_la_fecha_del_cobro():
    # Vivienda en el cobro 70/30, en el periodo 50/50, cuenta 50/50 -> 422 CUENTA_REPARTO_DISTINTO (AJ-01).
    m = M(cambios=[("2026-12-02", (("yo", "70"), ("Simon", "30")))])
    cli = m.cliente("2026-12-03T10:00:00")
    antes = c.huella()
    c.rechazo_sin_cambios(cli, m.cobrar(cli, m.prevision(DIC), m.comp, "380.00", "2026-12-03"), 422,
                          "CUENTA_REPARTO_DISTINTO", antes)


def test_g_01_i_reparto_del_periodo_distinto_del_de_la_cuenta():
    # Periodo (01-12) 50/50; desde el 02-12, 60/40; cuenta 60/40 = vivienda en el cobro -> REPARTO_PERIODO_DISTINTO.
    m = M(cambios=[("2026-12-02", (("yo", "60"), ("Simon", "40")))], cuenta_comp=[("yo", 60), ("Simon", 40)])
    cli = m.cliente("2026-12-03T10:00:00")
    antes = c.huella()
    c.rechazo_sin_cambios(cli, m.cobrar(cli, m.prevision(DIC), m.comp, "380.00", "2026-12-03"), 422,
                          "REPARTO_PERIODO_DISTINTO", antes)


def test_g_01_a_d_conjunto_completo_y_decimal_exacto():
    # Cuenta 50/50 con otro actor que no es el cotitular: mismo % del usuario, otro conjunto -> rechazo.
    m = M(cuenta_comp=[])
    otro = h.crear_actor_tercero(m.owner)
    comp = h.crear_cuenta(m.owner, [(m.yo, 50), (otro, 50)])
    cli = m.cliente("2026-12-02T10:00:00")
    antes = c.huella()
    c.rechazo_sin_cambios(cli, m.cobrar(cli, m.prevision(DIC), comp, "380.00", "2026-12-02"), 422,
                          "CUENTA_REPARTO_DISTINTO", antes)


def test_w2_no_admite_obligaciones_declaradas():
    m = M()
    cli = m.cliente("2026-12-02T10:00:00")
    antes = c.huella()
    c.rechazo_sin_cambios(cli, m.cobrar(cli, m.prevision(DIC), m.comp, "380.00", "2026-12-02",
                                        obligaciones=[("Simon", "190.00")]), 422, "ENTRADA_INVALIDA", antes)


# ------------------------------------------------------------------ W3 (T5 op 2; R-09, R-10, R-10b)
def test_o_ren_05_cobro_w3_obligacion_con_el_cotitular():
    m = M(importe="320.00")
    cli = m.cliente("2026-12-02T10:00:00")
    pid = m.prevision(DIC)
    r = ok(m.cobrar(cli, pid, m.mia, "320.00", "2026-12-02", obligaciones=[("Simon", "160.00")]))
    hecho = uuid.UUID(r["hecho_id"])
    assert r["modo"] == "W3"
    assert m.atribuciones(hecho) == {"yo": "160.00", "Simon": "160.00"}          # G-02-e / G-REN-07 (no 320 / 0)
    assert m.obligaciones(hecho) == {"Simon": "160.00"}                          # G-02-b / G-02-d
    assert m.efectos(hecho) == ["DEUDA:160.00", "INGRESO:320.00"]               # G-02-c: ningun GASTO
    assert c.uno(m.owner, "SELECT count(*) FROM gapto.derechos_obligaciones_financieras d "
                          "JOIN gapto.actores_financieros a ON a.id = d.contraparte_actor_id "
                          "WHERE a.tercero_id = %s", (m.terceros["Simon"],)) == 1
    assert m.movimientos(m.mia) == D("320.00")
    assert m.prevision_estado(pid) == ("REALIZADA", False, "320.00")


def test_g_02_a_w3_sin_obligacion_declarada_se_rechaza():
    m = M(importe="320.00")
    cli = m.cliente("2026-12-02T10:00:00")
    antes = c.huella()
    r = m.cobrar(cli, m.prevision(DIC), m.mia, "320.00", "2026-12-02")
    cuerpo = c.rechazo(r, 422, "OBLIGACION_COTITULAR_REQUERIDA")
    assert cuerpo["detalle"]["esperadas"] == [{"actor_id": str(m.actor["Simon"]), "importe": "160.00"}]
    assert c.huella() == antes


def test_g_02_b_w3_obligacion_por_el_total_se_rechaza():
    m = M(importe="320.00")
    cli = m.cliente("2026-12-02T10:00:00")
    antes = c.huella()
    c.rechazo_sin_cambios(cli, m.cobrar(cli, m.prevision(DIC), m.mia, "320.00", "2026-12-02",
                                        obligaciones=[("Simon", "320.00")]), 422, "OBLIGACION_COTITULAR_REQUERIDA",
                          antes)


def test_g_02_g_w3_atribucion_y_obligacion_con_el_reparto_del_periodo():
    # Renta 378, periodo 50/50, actual 70/30 (desde el 02-12), cuenta exclusiva: 189/189 y obligacion 189.
    m = M(importe="378.00", cambios=[("2026-12-02", (("yo", "70"), ("Simon", "30")))])
    cli = m.cliente("2026-12-03T10:00:00")
    hecho = uuid.UUID(ok(m.cobrar(cli, m.prevision(DIC), m.mia, "378.00", "2026-12-03",
                                  obligaciones=[("Simon", "189.00")]))["hecho_id"])
    assert m.atribuciones(hecho) == {"yo": "189.00", "Simon": "189.00"}
    assert m.obligaciones(hecho) == {"Simon": "189.00"}


def test_o_ren_10b_fecha_objetivo_de_la_prevision_medio_mes_el_15():
    # 50/50 hasta el 10-01-2027 y 60/40 desde el 11-01; medio mes de 189,00 con fecha objetivo 15-01-2027, W3.
    m = M(importe="378.00", inicio="2027-01-15", cambios=[("2027-01-11", (("yo", "60"), ("Simon", "40")))])
    cli = m.cliente("2027-01-20T10:00:00")
    pid = m.prevision(ENE)
    assert c.uno(m.owner, "SELECT fecha_esperada_desde FROM gapto.previsiones WHERE id = %s", (pid,)) == \
        dt.date(2027, 1, 15)
    hecho = uuid.UUID(ok(m.cobrar(cli, pid, m.mia, "189.00", "2027-01-20",
                                  obligaciones=[("Simon", "75.60")]))["hecho_id"])
    assert m.atribuciones(hecho) == {"yo": "113.40", "Simon": "75.60"}           # mutante «dia 1»: 94,50 / 94,50
    assert m.obligaciones(hecho) == {"Simon": "75.60"}


def test_g_01_l_g_rren_10b_tres_actores_repartir_real():
    # 0,07 al 10/20/70 (yo 70): repartir() -> 0,01 / 0,01 / 0,05 (contrato R-10; G-01-l reescrito).
    m = M(partes=(("yo", "70"), ("Ana", "10"), ("Simon", "20")), importe="380.00")
    cli = m.cliente("2026-12-02T10:00:00")
    hecho = uuid.UUID(ok(m.cobrar(cli, m.prevision(DIC), m.mia, "0.07", "2026-12-02",
                                  obligaciones=[("Ana", "0.01"), ("Simon", "0.01")]))["hecho_id"])
    assert m.atribuciones(hecho) == {"yo": "0.05", "Ana": "0.01", "Simon": "0.01"}
    assert m.obligaciones(hecho) == {"Ana": "0.01", "Simon": "0.01"}


def test_g_02_h_tres_actores_dos_obligaciones_distintas_y_replay():
    m = M(partes=(("yo", "50"), ("Ana", "25"), ("Simon", "25")), importe="380.00")
    cli = m.cliente("2026-12-02T10:00:00")
    iid = uuid.uuid4()
    obl = [("Ana", "95.00"), ("Simon", "95.00")]
    pid = m.prevision(DIC)
    v = m.version(pid)
    r1 = ok(m.cobrar(cli, pid, m.mia, "380.00", "2026-12-02", obligaciones=obl, intencion=iid, version=v))
    hecho = uuid.UUID(r1["hecho_id"])
    assert m.obligaciones(hecho) == {"Ana": "95.00", "Simon": "95.00"}
    ids = m.q("SELECT entidad_id FROM gapto.derechos_obligaciones_financieras ORDER BY 1")
    assert len(ids) == 2
    antes = c.huella()
    r2 = ok(m.cobrar(cli, pid, m.mia, "380.00", "2026-12-02", obligaciones=obl, intencion=iid, version=v))
    assert r2["idempotente"] is True and r2["hecho_id"] == r1["hecho_id"]
    assert c.huella() == antes and m.q("SELECT entidad_id FROM gapto.derechos_obligaciones_financieras ORDER BY 1") == ids


def test_o_ren_34_cobro_de_un_centimo_sin_filas_de_cero():
    # (1) W3 de 0,01 con la vivienda 70/30: atribucion solo mia de 0,01; sin obligacion. (2) W2 en cuenta 70/30.
    m = M(partes=(("yo", "70"), ("Simon", "30")), importe="380.00")
    cli = m.cliente("2026-12-02T10:00:00")
    pid = m.prevision(DIC)
    w3 = ok(m.cobrar(cli, pid, m.mia, "0.01", "2026-12-02"))
    h3 = uuid.UUID(w3["hecho_id"])
    assert w3["modo"] == "W3" and m.atribuciones(h3) == {"yo": "0.01"} and m.obligaciones(h3) == {}
    assert m.prevision_estado(pid) == ("ABIERTA", False, "0.01")
    h2 = uuid.UUID(ok(m.cobrar(cli, pid, m.comp, "0.01", "2026-12-02"))["hecho_id"])
    assert m.atribuciones(h2) == {"yo": "0.01"} and m.obligaciones(h2) == {}
    assert c.uno(m.owner, "SELECT count(*) FROM gapto.efecto_atribuciones WHERE importe_atribuido = 0") == 0
    assert c.uno(m.owner, "SELECT count(*) FROM gapto.derechos_obligaciones_financieras") == 0


# ------------------------------------------------------------------ R-11 (pendiente) y fechas
def test_o_ren_08_cobro_parcial_supera_pendiente_y_completa():
    m = M(importe="348.00")
    cli = m.cliente("2027-01-05T10:00:00")
    pid = m.prevision(ENE)
    h1 = uuid.UUID(ok(m.cobrar(cli, pid, m.comp, "300.00", "2027-01-05"))["hecho_id"])
    assert m.prevision_estado(pid) == ("ABIERTA", False, "300.00")
    assert m.atribuciones(h1) == {"yo": "150.00", "Simon": "150.00"}
    antes = c.huella()
    c.rechazo_sin_cambios(cli, m.cobrar(cli, pid, m.comp, "48.01", "2027-01-05"), 422, "IMPORTE_SUPERA_PENDIENTE",
                          antes)
    h2 = uuid.UUID(ok(m.cobrar(cli, pid, m.comp, "48.00", "2027-01-05"))["hecho_id"])
    assert m.prevision_estado(pid) == ("REALIZADA", False, "348.00")
    total = {k: D(m.atribuciones(h1)[k]) + D(m.atribuciones(h2)[k]) for k in ("yo", "Simon")}
    assert total == {"yo": D("174.00"), "Simon": D("174.00")}


def test_o_ren_10_g_ren_10_fecha_del_hecho_es_la_del_cobro():
    # Renta de noviembre cobrada el 03-12 (FUEN 50/50 en nov y dic): hecho con fecha 03-12; I = 189 / 189.
    m = M(importe="378.00", inicio="2026-11-01", alta="2026-11-15T10:00:00")
    cli = m.cliente("2026-12-03T10:00:00")
    hecho = uuid.UUID(ok(m.cobrar(cli, m.prevision(NOV), m.comp, "378.00", "2026-12-03"))["hecho_id"])
    assert c.uno(m.owner, "SELECT fecha_hecho FROM gapto.hechos_financieros WHERE id = %s", (hecho,)) == \
        dt.date(2026, 12, 3)
    assert m.atribuciones(hecho) == {"yo": "189.00", "Simon": "189.00"}


def test_titularidad_no_determinada_en_el_periodo():
    # Segunda vivienda cuya titularidad empieza el 02-12: el periodo de diciembre (01-12) no tiene titularidad.
    m = M()
    cli = m.cliente("2026-12-03T10:00:00")
    prop = b.crear(cli, b.alta(b.compartida([b.yo("50"), b.de(m.terceros["Simon"], "50")], desde="2026-12-02"),
                               habitaciones=4, nombre=f"Tardia {uuid.uuid4().hex[:4]}"))
    k = c.crear_firmado(cli, uuid.UUID(prop["id"]), c.tercero(cli, "Inquilina 2"), habitacion=1,
                        inicio="2026-12-01", fecha_fin_prevista="2027-06-30", nombre=f"T-{uuid.uuid4().hex[:4]}")
    b1.ok(b1.renta(cli, k["id"], "300.00"))
    m.kid = uuid.UUID(k["id"])
    m.regla = c.uno(m.owner, "SELECT regla_renta_id FROM gapto.contratos WHERE entidad_id = %s", (m.kid,))
    antes = c.huella()
    c.rechazo_sin_cambios(cli, m.cobrar(cli, m.prevision(DIC), m.comp, "300.00", "2026-12-03"), 422,
                          "TITULARIDAD_NO_DETERMINADA", antes)


def test_fecha_futura_y_cuenta_sin_capacidad_de_ingreso():
    m = M()
    cli = m.cliente("2026-12-02T10:00:00")
    pid = m.prevision(DIC)
    antes = c.huella()
    c.rechazo_sin_cambios(cli, m.cobrar(cli, pid, m.comp, "380.00", "2026-12-03"), 422, "FECHA_FUTURA", antes)
    sin = h.crear_cuenta(m.owner, [(m.yo, 50), (m.actor["Simon"], 50)], capacidades=("PAGAR_GASTO",))
    antes = c.huella()
    r = m.cobrar(cli, pid, sin, "380.00", "2026-12-02")
    assert c.rechazo(r, 409, "CUENTA_SIN_CAPACIDAD")["mensaje"] == "Esa cuenta no puede recibir cobros."  # E-M3-01
    assert c.huella() == antes


def test_prevision_de_otro_contrato_no_es_de_renta_del_indicado():
    m = M()
    otra = c.crear_firmado(m.cli, m.propiedad, c.tercero(m.cli, "Otra"), habitacion=3, inicio="2026-12-01",
                           fecha_fin_prevista="2027-06-30", nombre=f"FUEN-3-{uuid.uuid4().hex[:4]}")
    cli = m.cliente("2026-12-02T10:00:00")
    antes = c.huella()
    r = m.cobrar(cli, m.prevision(DIC), m.comp, "380.00", "2026-12-02", contrato=otra["id"])
    c.rechazo_sin_cambios(cli, r, 409, "ESTADO_PREVISION_INCOMPATIBLE", antes)


def test_replay_identico_y_misma_intencion_con_otro_contenido():
    m = M()
    cli = m.cliente("2026-12-02T10:00:00")
    pid, iid = m.prevision(DIC), uuid.uuid4()
    v = m.version(pid)
    r1 = ok(m.cobrar(cli, pid, m.comp, "200.00", "2026-12-02", intencion=iid, version=v))
    antes = c.huella()
    r2 = ok(m.cobrar(cli, pid, m.comp, "200.00", "2026-12-02", intencion=iid, version=v))
    assert r2["idempotente"] is True and r2["hecho_id"] == r1["hecho_id"] and c.huella() == antes
    c.rechazo_sin_cambios(cli, m.cobrar(cli, pid, m.comp, "210.00", "2026-12-02", intencion=iid, version=v), 409,
                          "IDENTIDAD_REUTILIZADA_CON_OTRA_INTENCION", antes)


# ------------------------------------------------------------------ frontera y exposicion
def test_sin_rentas_04a_la_ruta_de_cobro_no_existe():
    owner, _ = h.crear_tenant()
    r = h.cliente(owner).post(COBRO, json={}, headers=h.AUTH)
    assert r.status_code == 404


def test_cobro_no_importa_repositorios_de_previsiones_ni_el_op22_generico():
    arbol = ast.parse((RAIZ / "backend/app/alquileres/cobro.py").read_text(encoding="utf-8"))
    modulos = {n.module for n in ast.walk(arbol) if isinstance(n, ast.ImportFrom)}
    assert "app.repositories.previsiones_repository" not in modulos
    llamadas = {n.func.attr for n in ast.walk(arbol) if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)}
    assert "registrar_hecho_compuesto_renta" in llamadas and "registrar_hecho_compuesto" not in llamadas
