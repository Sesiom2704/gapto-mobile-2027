# ============================================================
# GAPTO MOBILE 2027
# Fichero: test_355_f06_04a_m2_w5_prorroga.py
# Ruta: tests/api/test_355_f06_04a_m2_w5_prorroga.py
# Descripcion: F06-04a M2 W5 (mandato 56f7f138…; INSTRUCCION_F06-04_M2_W5_ENMIENDA_RN02 b43fa0c7…; DICTAMEN_T4C_G8_Y_M2_W5
#   AJ-4/AJ-5): prorroga de un contrato con renta (T5 op 6 (a); O-REN-12/12b). Escenas sobre b3.M (renta 380,00 desde
#   el 01-12-2026). Oraculos de AJ-5:
#     - NO CONGELADO: el antiguo ultimo medio mes (15-06-2027, 190,00) pasa a 380,00 con la MISMA id fisica y la misma
#       clave logica (regla, fecha objetivo), una sola ocurrencia activa en ese mes, la excepcion retirada y la huella
#       de TODAS las demas previsiones preexistentes intacta (congeladas incluidas); las altas legitimas del tramo nuevo
#       se identifican aparte (uuid5 por intencion); 0 hechos, movimientos ni impacto de liquidez nuevos;
#     - reintento sin duplicados (replay identico) y misma intencion con otro contenido -> IDENTIDAD_REUTILIZADA;
#     - reversion integra ante un fallo inyectado despues de escribir;
#     - CONGELADO (cobro parcial del antiguo ultimo mes): la original y su excepcion intactas y complementaria aparte;
#     - ambiguo (antiguo ultimo mes OMITIDA) -> PRORROGA_NO_CLASIFICABLE, 0 filas; periodo cerrado; R-06b; fin el 15
#       (PRORROGA_FIN_15_NO_ADMITIDO, decision 05b; AJ-M2C-05); fin no posterior.
#   Los mutantes de AJ-5 (omite el recalculo, recalcula antes de retirar la excepcion, adelanta desde_fecha) los mata
#   `test_no_congelado_190_a_380_misma_identidad_y_resto_intacto` (arnes mutantes_m2.py, evidencia w5/).
# Version: 0.3.0 (F06 06-12 D3, mandato a2dc7e75…; decision 06a §3 a.4; AJ-M2C-05): PRORROGA_FIN_15_NO_ADMITIDO exige
#   409 de forma EXPLICITA (el helper b8.rechazo admite 409 o 422); se mantienen el mensaje y la huella sin cambios.
#   Mutante M-AJ05-422 (el servidor devuelve 422) lo mata este caso.
#   0.2.0 (F06-04a M2-R1, mandato be1f2f4e…; AJ-M2C-05): PRORROGA_FIN_15_NO_ADMITIDO y su mensaje definitivo.
#   0.1.0 (F06-04a M2 W5)
# ============================================================

from __future__ import annotations

import datetime as dt
import decimal
import uuid

import pytest

import f06_02_03_helpers as c
import test_342_f06_04a_m2_b3_cobro as b3
import test_343_f06_04a_m2_b4_perdon as b4
import test_352_f06_04a_m2_b8_terminacion as b8
import vs01_api_helpers as h

D = decimal.Decimal
URL = "/v1/alquileres/prorroga"
ENE, MAY, JUN, JUL = dt.date(2027, 1, 1), dt.date(2027, 5, 1), dt.date(2027, 6, 1), dt.date(2027, 7, 1)
TRAMO = [dt.date(2027 + (m + 6) // 12, (m + 6) % 12 + 1, 1) for m in range(12)]   # jul-2027 .. jun-2028


def prorrogar(cli, m, fin: str | None = "2028-06-30", *, motivo="Seguimos un ano mas", intencion=None):
    cuerpo = {"intencion_id": str(intencion or uuid.uuid4()), "contrato_id": str(m.kid), "motivo": motivo}
    if fin is not None:
        cuerpo["nueva_fecha_fin"] = fin
    return cli.post(URL, json=cuerpo, headers=h.AUTH)


def foto(m) -> dict[uuid.UUID, tuple]:
    return {i: (f, est, rec, str(D(imp).quantize(D("0.01"))), rv) for i, f, est, rec, imp, rv in m.q(
        "SELECT p.id, p.fecha_objetivo_regla, p.estado, p.recalculo_automatico, p.importe_esperado, p.row_version "
        "FROM gapto.previsiones p JOIN gapto.regla_versiones v ON v.id = p.regla_version_id WHERE v.regla_id = %s",
        (m.regla,))}


def del_mes(m, mes) -> list[tuple]:
    return sorted(v for v in foto(m).values() if v[0] == mes)


def fin_previsto(m):
    return c.uno(m.owner, "SELECT fecha_fin_prevista FROM gapto.contratos WHERE entidad_id = %s", (m.kid,))


def excepcion(m, mes):
    return c.uno(m.owner, "SELECT importe_override FROM gapto.regla_excepciones WHERE regla_id = %s AND "
                          "fecha_objetivo = %s", (m.regla, mes))


def escena(fin="2027-06-15"):
    m = b3.M(fin=fin)
    cli = m.cliente("2027-05-02T10:00:00")
    b3.ok(m.cobrar(cli, m.prevision(ENE), m.comp, "100.00", "2027-01-10"))          # ENE congelada (parcial)
    return m, cli


# ------------------------------------------------------------------ NO CONGELADO (AJ-4/AJ-5)
def test_no_congelado_190_a_380_misma_identidad_y_resto_intacto():
    m, cli = escena()
    antes = foto(m)
    objetivo = m.prevision(JUN)
    assert antes[objetivo][3] == "190.00" and antes[objetivo][2] is True and antes[m.prevision(ENE)][2] is False
    fin0 = b4.financieras(m)
    intencion = uuid.uuid4()
    r = prorrogar(cli, m, intencion=intencion)
    assert r.status_code == 200, r.text
    cuerpo = r.json()
    assert cuerpo["rama"] == "NO_CONGELADO" and cuerpo["completada"] == str(objetivo)
    despues = foto(m)
    # 190 -> 380 sobre la MISMA fila (id fisica) y la misma clave logica (regla, fecha objetivo)
    assert despues[objetivo][:4] == (JUN, "ABIERTA", True, "380.00")
    assert m.prevision(JUN) == objetivo
    assert [v for v in despues.values() if v[0] == JUN and v[1] not in ("CANCELADA", "OMITIDA")] == [despues[objetivo]]
    assert excepcion(m, JUN) is None                                               # excepcion retirada
    # huella intacta de TODAS las demas preexistentes (ENE congelada incluida)
    assert {i: v for i, v in despues.items() if i in antes and i != objetivo} == \
        {i: v for i, v in antes.items() if i != objetivo}
    # altas legitimas del tramo nuevo, identificadas aparte
    nuevas = {i: v for i, v in despues.items() if i not in antes}
    assert sorted(v[:4] for v in nuevas.values()) == [(f, "ABIERTA", True, "380.00") for f in TRAMO]
    assert sorted(cuerpo["nuevas"]) == sorted(str(i) for i in nuevas)
    assert fin_previsto(m) == dt.date(2028, 6, 30)
    assert b4.financieras(m) == fin0                                               # 0 hechos, movimientos, liquidez


def test_reintento_sin_duplicados_y_misma_intencion_con_otro_contenido():
    m, cli = escena()
    intencion = uuid.uuid4()
    assert prorrogar(cli, m, intencion=intencion).status_code == 200
    tras = foto(m)
    r = prorrogar(cli, m, intencion=intencion)
    assert r.status_code == 200 and r.json()["idempotente"] is True, r.text
    assert foto(m) == tras                                                         # sin duplicados ni escrituras
    b8.rechazo(prorrogar(cli, m, "2028-07-31", intencion=intencion), "IDENTIDAD_REUTILIZADA_CON_OTRA_INTENCION")
    assert foto(m) == tras


def test_reversion_integra_ante_un_fallo_despues_de_escribir(monkeypatch):
    from app.alquileres import prorroga as w5

    m, cli = escena()
    antes, huella = foto(m), c.huella()

    class Fallo(RuntimeError):
        pass

    def auditar(*a, **k):
        raise Fallo("fallo inyectado tras la retirada, el recalculo y el tramo nuevo")

    monkeypatch.setattr(w5.base_con, "auditar", auditar)
    try:
        r = prorrogar(cli, m)
        assert r.status_code >= 500, r.text
    except Fallo:
        pass
    monkeypatch.undo()
    assert foto(m) == antes and excepcion(m, JUN) == D("190.0000") and fin_previsto(m) == dt.date(2027, 6, 15)
    assert c.huella() == huella


# ------------------------------------------------------------------ CONGELADO (complementaria, A2-03)
def test_congelado_conserva_la_original_y_crea_la_complementaria():
    m, cli = escena()
    b3.ok(m.cobrar(cli, m.prevision(JUN), m.comp, "100.00", "2027-05-02"))
    antes = foto(m)
    r = prorrogar(cli, m)
    assert r.status_code == 200, r.text
    assert r.json()["rama"] == "CONGELADO"
    despues = foto(m)
    assert {i: despues[i] for i in antes} == antes                                 # original (y todo) intacta
    assert excepcion(m, JUN) == D("190.0000")
    comp = uuid.UUID(r.json()["complementaria"])
    assert despues[comp][:4] == (JUN, "ABIERTA", False, "190.00")
    assert sorted(v[:4] for i, v in despues.items() if i not in antes and i != comp) == \
        [(f, "ABIERTA", True, "380.00") for f in TRAMO]


# ------------------------------------------------------------------ fin de mes (O-REN-12) y rechazos
def test_o_ren_12_fin_de_mes_un_ano_por_defecto():
    m = b3.M()                                                                     # fin 30-06-2027
    cli = m.cliente("2027-05-02T10:00:00")
    antes = foto(m)
    r = prorrogar(cli, m, None)
    assert r.status_code == 200 and r.json()["rama"] == "SIN_MEDIO_MES", r.text
    assert fin_previsto(m) == dt.date(2028, 6, 30)
    despues = foto(m)
    assert {i: despues[i] for i in antes} == antes                                 # junio de 2027 intacto
    nuevas = [v for i, v in despues.items() if i not in antes]
    assert sorted(v[:4] for v in nuevas) == [(f, "ABIERTA", True, "380.00") for f in TRAMO]
    assert sum(D(v[3]) for v in nuevas) == D("4560.00")


@pytest.mark.parametrize("fin, codigo", [("2028-06-20", "FIN_PREVISTO_NO_ADMITIDO"),     # O-REN-12b
                                         ("2028-06-15", "PRORROGA_FIN_15_NO_ADMITIDO"),  # 05b; AJ-M2C-05
                                         ("2027-06-30", "PRORROGA_FIN_NO_POSTERIOR")])
def test_rechazos_del_nuevo_ultimo_dia_sin_filas(fin, codigo):
    m, cli = escena()
    antes = c.huella()
    r = prorrogar(cli, m, fin)
    b8.rechazo(r, codigo)
    if codigo == "PRORROGA_FIN_15_NO_ADMITIDO":                                   # AJ-M2C-05: texto definitivo
        assert r.status_code == 409, r.text                                       # AJ-M2C-05: 409 explicito (06a §3 a.4)
        assert r.json()["mensaje"] == "La prórroga debe terminar el último día del mes. No se ha guardado nada."
    assert c.huella() == antes


def test_ambiguo_antiguo_ultimo_mes_omitida_no_clasificable_sin_filas():
    # La PRIMERA barrera (clasificacion AJ-4) rechaza antes de escribir: el motivo identifica la barrera. Una terminal
    # con recalculo_automatico=true no es representable (CHECK ck_previsiones__recalculo_estado): por eso M-W5-CLASIF
    # (quitar la condicion de estado) es EQUIVALENTE, garantizado por la base.
    m, cli = escena()
    assert b4.perdonar(m, cli, m.prevision(JUN), "No lo paga").status_code == 200
    antes = c.huella()
    r = prorrogar(cli, m)
    b8.rechazo(r, "PRORROGA_NO_CLASIFICABLE")
    assert r.json()["detalle"]["motivo"] == "antiguo ultimo mes ambiguo o alcance adicional", r.text
    assert c.huella() == antes


# ------------------------------------------------------------------ terminacion con complementaria (B9)
@pytest.mark.parametrize("fin, codigo", [("2027-06-30", None), ("2027-06-15", "TERMINACION_MES_CONGELADO")])
def test_terminacion_con_complementaria(fin, codigo):
    # Tras la prorroga CONGELADA, junio tiene la canonica cobrada (190, congelada) y la complementaria (190). Terminar a
    # fin de junio: el mes devenga completo (190 + 190 = 380, T-2 compatible) y el tramo nuevo se cancela. Terminar el
    # 15: el esperado (190) es incompatible con lo congelado (380) -> TERMINACION_MES_CONGELADO, 0 filas.
    m, cli = escena()
    b3.ok(m.cobrar(cli, m.prevision(JUN), m.comp, "100.00", "2027-05-02"))
    r = prorrogar(cli, m)
    assert r.status_code == 200 and r.json()["rama"] == "CONGELADO", r.text
    comp = uuid.UUID(r.json()["complementaria"])
    cli2 = m.cliente("2027-07-01T10:00:00")
    antes = c.huella()
    t = b8.terminar(cli2, m, fin)
    if codigo:
        b8.rechazo(t, codigo)
        assert c.huella() == antes
        return
    assert t.status_code == 200, t.text
    f = foto(m)
    assert f[comp][:4] == (JUN, "ABIERTA", False, "190.00")                        # sigue cobrable
    assert all(v[1] == "CANCELADA" for v in f.values() if v[0] > JUN)


@pytest.mark.parametrize("mes", [JUN, dt.date(2027, 9, 1)])
def test_periodo_cerrado_del_ultimo_mes_o_del_tramo_nuevo(mes):
    m, cli = escena()
    b8.cierre(m.owner, mes, (mes.replace(day=28) + dt.timedelta(days=4)).replace(day=1) - dt.timedelta(days=1))
    antes = c.huella()
    b8.rechazo(prorrogar(cli, m), "CONTRATO_PERIODO_CERRADO")
    assert c.huella() == antes


def test_motivo_obligatorio_y_contrato_terminado():
    m, cli = escena()
    antes = c.huella()
    b8.rechazo(prorrogar(cli, m, motivo=" "), "MOTIVO_AUSENTE")
    assert c.huella() == antes
    cli2 = m.cliente("2027-06-01T10:00:00")
    assert b8.terminar(cli2, m, "2027-05-31").status_code == 200
    b8.rechazo(prorrogar(cli2, m), "CONTRATO_NO_VIGENTE")
