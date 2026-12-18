# ============================================================
# GAPTO MOBILE 2027
# Fichero: test_204_f05_06_m5_previsiones.py
# Ruta: tests/api/test_204_f05_06_m5_previsiones.py
# Descripcion: Confirmacion de previsiones de F05-06 M5 (§A6; F05 §59
#   F05-D044; AJ-M5-DEC-02..08 y 11; laminas PREV v0.2 y HOME-01 v0.4). Con el
#   rol real gapto_runtime (adaptador HTTP) y RLS. Cada oraculo economico es
#   una DIFERENCIA respecto de la base, con su signo (AJ-M5-DEC-11):
#     - G2 «prevision confirmada (luz)» 74 -> 81,37 con «Si»;
#     - parcial (seguro 120, 40 con «No»), sobrepago con «No» (desviacion);
#     - REALIZADA solo con marcar_realizada = true; 422 si falta (4 rutas);
#     - OMITIDA sin hecho ni movimiento, rechazada con realidad, reintento 409
#       con el estado releido, sin escritura ni segundo sucesor;
#     - MONTH-RULE-06: resultado_mes identico con y sin previsiones;
#     - guarda de doble porcion desde la API (consumida y crecida);
#     - naturalezas separadas y recuento comun; importe desconocido;
#     - RODANTE: omitir, OP-17 y OP-22 crean el sucesor; replay estable;
#     - replay compuesto (A3 y A4): los cuatro casos de AJ-M5-DEC-02;
#     - transferencia desde la prevision por HTTP; prevision + reparto M3;
#     - ids de otro owner; estados excluidos; candidatos (ventana, filtros,
#       ampliado) y vincular fuera de la ventana; Inicio con 0, 2 y 3;
#     - vencida con hoy_owner (no UTC).
#   Reloj fijo 2026-10-10 12:00Z (Madrid) salvo donde se indica.
# Version: 0.1.0 (F05-06 M5 §A6)
# Version: 0.2.0 (F05-06 M5-B; F05-D047 §61.1): el detalle de una REALIZADA (incluida la
#   derivada sin realidad) y de una OMITIDA ofrece «Reabrir»; todas las demas acciones
#   siguen no disponibles con su motivo. REQUIERE_REVISION y la moneda distinta de EUR
#   siguen sin ninguna accion.
# Version: 0.3.0 (F05-06 M5-B v1.1): la lista «Pendientes» anade `resueltas_mes` (test_211);
#   la asercion de claves lo incluye. Nada mas cambia.
# Version: 0.4.0 (F06 T4 · A1 test_204[gasto], mandato f762c6d1…, contrato e13bf7a6… con la adenda AN-1..8; decision
#   4fd5e5bf… del 30-11 11:58: cambio de oraculo SOLO de [gasto]): [gasto] sale del parametrize del replay concurrente
#   y se sustituye por (i) y (ii) con barrera TARDIA en P1, espera de P2 acreditada en pg_locks, oraculos T0..T4,
#   409 y controles C-T204-a..d. [vincular], [transferencia] (M18) y el resto del fichero, sin cambios.
# Version: 0.5.0 (F06 T4 · A1 subsanacion del cierre, mandato 1c1706ae…, dictamen 724109ac…): AJ-A1C-02 retorno
#   o fallo de la sentencia de la raiz de P2 (adquisicion <= 2 s en (i), 55P03 en (ii)), correlacion PID/request_id/
#   intencion, TERMINADA sin fuera_de_plazo, cierre/IDLE real de P2 y discriminante de deteccion temprana con
#   adquisicion tardia; AJ-A1C-03 oraculo T2 completo, prevision intacta salvo la realizacion y CERO CAMBIO DE
#   ESTADO por huella completa en T1/T3/T4; AJ-A1C-05 control de vinculo incompatible (409, sin cambio);
#   AJ-A1C-06 limpieza de ambos proveedores aunque falle el cierre de hilos y STOP de la ejecucion con hilo vivo.
# Version: 0.6.0 (F06 MANT-T204 N1, mandato e28d0e24…, decision 05e; origen HANDOFF_F06-04_M2-R1 §6): en la rama
#   (ii) T1 (recuentos, huella completa, marcadora y auditoria de P2) ya no se calcula DENTRO de la ventana de
#   retencion de P1: se fija una foto REPEATABLE READ con P1 retenida y P2 terminada, se libera P1 y T1 se calcula
#   sobre esa foto. El estado observado y el oraculo no cambian; plazos y barreras, tampoco. _g_recuentos/_g_huella
#   admiten una conexion opcional. PENDIENTE: llevar este mismo cambio a la integracion con H'''' (A1 de T4).
# ============================================================

from __future__ import annotations

import json
import threading
import time
import uuid

import psycopg
import pytest

import aj05_helpers as aj
import f05_01_helpers as fh
import f05_06_m3_helpers as r3
import f05_06_m5_helpers as m
import vs01_api_helpers as h
from app.core import peticion as pet

D = m.D


@pytest.fixture()
def t():
    owner, actor, cli, cta, ahorro = m.entorno()
    iber = m.x.tercero(cli, "Iberdrola")
    hogar = m.x.categoria(owner, "Electricidad")
    return owner, actor, cli, cta, ahorro, iber, hogar


def _luz(owner, cta, iber, hogar=None, **kw):
    base = dict(desde="2026-10-01", hasta="2026-10-05", importe="74.00", tercero=iber, categoria=hogar,
                cuenta_salida=cta)
    base.update(kw)
    return m.prevision(owner, "Electricidad", **base)


def _cod(r):
    return r.json().get("codigo")


def _dif(antes: dict, despues: dict) -> dict:
    return {k: D(despues[k]) - D(antes[k]) for k in ("ingresos_propios", "gastos_propios", "resultado")}


def _ids(lista):
    return [uuid.UUID(f["id"]) for f in lista]


# ==================================================================
# G2 · prevision confirmada (luz)
# ==================================================================
def test_g2_prevision_confirmada_luz(t):
    owner, actor, cli, cta, ahorro, iber, hogar = t
    luz = _luz(owner, cta, iber, hogar)
    antes_res, antes_saldo, antes_h = m.resultado(cli), m.saldo(owner, cta), m.huella(owner)
    assert luz in _ids(m.inicio(cli)["requiere_atencion"]["primeras"])

    c, r = m.gasto_desde(cli, owner, cta, luz, "81.37", True, tercero=iber, categoria=hogar)
    assert r.status_code == 200, r.text
    hid = uuid.UUID(c["intencion_id"])
    # Un hecho GASTO de 81,37 con su efecto y su atribucion propia.
    assert m.efectos(owner, hid) == [("GASTO", D("81.3700"))]
    assert m.uno(owner, "SELECT a.actor_id, a.importe_atribuido FROM gapto.efecto_atribuciones a JOIN "
                        "gapto.hecho_efectos e ON e.id = a.efecto_id WHERE e.hecho_id = %s", (hid,)) == (actor, D("81.3700"))
    # Un movimiento de salida de 81,37 en la cuenta (diferencia de saldo con signo).
    assert m.movimientos(owner, hid) == [(cta, D("-81.3700"))]
    assert m.saldo(owner, cta) - antes_saldo == D("-81.37")
    # Un vinculo de 81,37 y la prevision REALIZADA.
    assert m.vinculos(owner, luz) == [(hid, D("81.3700"))]
    assert m.estado(owner, luz) == "REALIZADA"
    # Resultado del mes: cambia EXACTAMENTE en el efecto de ese gasto, una vez (signo de A9:
    # gastos_propios suma el delta, resultado = ingresos - gastos). La prevision no aporta nada.
    assert _dif(antes_res, m.resultado(cli)) == {"ingresos_propios": D(0), "gastos_propios": D("81.37"),
                                                 "resultado": D("-81.37")}
    despues_h = m.huella(owner)
    assert despues_h[0] - antes_h[0] == 1 and despues_h[6] - antes_h[6] == 1 and despues_h[7] == antes_h[7]
    # Ya no aparece en Requiere atencion.
    assert m.inicio(cli)["requiere_atencion"]["n"] == 0
    assert m.detalle(cli, luz)["estado"] == "REALIZADA"


# ==================================================================
# Parcial, sobrepago y cobertura explicita
# ==================================================================
def test_parcial_sigue_en_requiere_atencion_aunque_no_venza(t):
    owner, actor, cli, cta, ahorro, iber, hogar = t
    mapfre = m.x.tercero(cli, "Mapfre")
    seguro = m.prevision(owner, "Seguro hogar", desde="2026-10-25", hasta="2026-10-30", importe="120.00",
                         tercero=mapfre, cuenta_salida=cta)
    assert m.inicio(cli)["requiere_atencion"]["n"] == 0
    assert seguro in _ids(m.inicio(cli)["proximos"])
    c, r = m.gasto_desde(cli, owner, cta, seguro, "40.00", False, tercero=mapfre)
    assert r.status_code == 200, r.text
    assert m.estado(owner, seguro) == "ABIERTA"
    d = m.detalle(cli, seguro)
    assert (d["cubierto"], d["queda"], d["desviacion"], d["vencida"], d["pagos"]) == ("40.00", "80.00", None, False, 1)
    ini = m.inicio(cli)
    assert ini["requiere_atencion"]["n"] == 1 and _ids(ini["requiere_atencion"]["primeras"]) == [seguro]
    assert seguro not in _ids(ini["proximos"])
    p = m.pendientes(cli)
    assert _ids(p["secciones"]["con_pago_parcial"]) == [seguro] and p["por_pagar"]["importe"] == "80.00"
    assert d["acciones"]["omitir"] == {"disponible": False,
                                       "motivo": "«No hubo este mes» no está disponible: ya tiene un pago enlazado."}
    assert d["acciones"]["swipe"]["disponible"] is False


def test_sobrepago_con_no_muestra_desviacion_y_sigue_abierta(t):
    owner, actor, cli, cta, ahorro, iber, hogar = t
    gas = m.prevision(owner, "Gas", desde="2026-10-01", hasta="2026-10-10", importe="120.00", tercero=iber)
    _, r = m.gasto_desde(cli, owner, cta, gas, "130.00", False)
    assert r.status_code == 200, r.text
    d = m.detalle(cli, gas)
    assert (d["estado"], d["cubierto"], d["queda"], d["desviacion"]) == ("ABIERTA", "130.00", None, "10.00")


@pytest.mark.parametrize("ruta", ["gasto", "ingreso", "transferencia", "vincular"])
def test_marcar_realizada_obligatorio_sin_defecto(t, ruta):
    owner, actor, cli, cta, ahorro, iber, hogar = t
    tipo = {"gasto": "GASTO", "ingreso": "INGRESO", "transferencia": "TRANSFERENCIA", "vincular": "GASTO"}[ruta]
    pid = m.prevision(owner, "P", tipo=tipo, importe="10.00", tercero=iber if tipo != "TRANSFERENCIA" else None)
    base = m.huella(owner)
    if ruta == "gasto":
        _, r = m.gasto_desde(cli, owner, cta, pid, "10.00", None)
    elif ruta == "ingreso":
        _, r = m.ingreso_desde(cli, owner, cta, pid, "10.00", None)
    elif ruta == "transferencia":
        _, r = m.transferencia_desde(cli, owner, cta, ahorro, pid, "10.00", None)
    else:
        hid = m.x.gasto(cli, cta, importe="10.00", tercero_id=iber)
        base = m.huella(owner)
        _, r = m.vincular(cli, owner, pid, hid, "10.00", None)
    assert r.status_code == 422 and "marcar_realizada" in r.json()["mensaje"]
    assert m.huella(owner) == base
    # Un valor no booleano tampoco se acepta (StrictBool).
    if ruta == "gasto":
        c, _ = m.gasto_desde(cli, owner, cta, pid, "10.00", None)
        c["prevision"]["marcar_realizada"] = "true"
        assert cli.post(m.GASTO, json=c, headers=h.AUTH).status_code == 422


def test_realizada_solo_con_si(t):
    owner, actor, cli, cta, ahorro, iber, hogar = t
    a = _luz(owner, cta, iber)
    b = _luz(owner, cta, iber)
    m.gasto_desde(cli, owner, cta, a, "74.00", False)
    m.gasto_desde(cli, owner, cta, b, "74.00", True)
    assert (m.estado(owner, a), m.estado(owner, b)) == ("ABIERTA", "REALIZADA")


# ==================================================================
# Omitir
# ==================================================================
def test_omitir_sin_hecho_ni_movimiento(t):
    owner, actor, cli, cta, ahorro, iber, hogar = t
    luz = _luz(owner, cta, iber)
    base, saldo = m.huella(owner), m.saldo(owner, cta)
    c, r = m.omitir(cli, owner, luz, motivo="  Facturación bimestral  ")
    assert r.status_code == 200, r.text
    assert r.json()["estado"] == "OMITIDA"
    despues = m.huella(owner)
    assert despues[:7] == base[:7] and despues[7] == base[7]  # sin hechos, efectos, movimientos ni vinculos
    assert m.saldo(owner, cta) == saldo
    assert m.uno(owner, "SELECT motivo_ajuste FROM gapto.previsiones WHERE id = %s", (luz,))[0] == "Facturación bimestral"
    assert luz not in _ids(m.pendientes(cli)["secciones"]["vencidas"])


def test_omitir_rechazada_con_realidad_activa(t):
    owner, actor, cli, cta, ahorro, iber, hogar = t
    seguro = m.prevision(owner, "Seguro", importe="120.00", tercero=iber)
    m.gasto_desde(cli, owner, cta, seguro, "40.00", False)
    base = m.huella(owner)
    _, r = m.omitir(cli, owner, seguro)
    assert r.status_code == 409 and _cod(r) == "ESTADO_PREVISION_INCOMPATIBLE"
    assert r.json()["detalle"]["estado_actual"]["estado"] == "ABIERTA"
    assert m.huella(owner) == base and m.estado(owner, seguro) == "ABIERTA"


def test_omitir_reintento_409_sin_escritura_ni_segundo_sucesor(t):
    owner, actor, cli, cta, ahorro, iber, hogar = t
    regla, cabeza = m.rodante(owner, cuenta_salida=cta)
    c, r = m.omitir(cli, owner, cabeza)
    assert r.status_code == 200, r.text
    cadena = m.previsiones_de_regla(owner, regla)
    assert [e for _, e, _ in cadena] == ["OMITIDA", "ABIERTA"]
    base = m.huella(owner)
    # Reintento de LA MISMA intencion (respuesta perdida): nunca exito, 409 con el estado releido.
    r2 = cli.post(f"/v1/previsiones/{cabeza}/omitir", json=c, headers=h.AUTH)
    assert r2.status_code == 409 and _cod(r2) == "ESTADO_PREVISION_INCOMPATIBLE"
    assert r2.json()["detalle"]["estado_actual"]["estado"] == "OMITIDA"
    assert m.huella(owner) == base and len(m.previsiones_de_regla(owner, regla)) == 2


def test_omitir_version_desfasada_409(t):
    owner, actor, cli, cta, ahorro, iber, hogar = t
    luz = _luz(owner, cta, iber)
    base = m.huella(owner)
    _, r = m.omitir(cli, owner, luz, row_version=5)
    assert r.status_code == 409 and _cod(r) == "VERSION_DESFASADA" and r.json()["mensaje"].startswith("Ha cambiado; revisa")
    assert r.json()["detalle"]["estado_actual"]["estado"] == "ABIERTA"
    assert m.huella(owner) == base


# ==================================================================
# MONTH-RULE-06 · las previsiones no suman
# ==================================================================
def test_month_rule_06_resultado_identico_con_y_sin_previsiones(t):
    owner, actor, cli, cta, ahorro, iber, hogar = t
    m.x.gasto(cli, cta, importe="12.00")
    m.x.ingreso(cli, cta, importe="100.00")
    sin = m.resultado(cli)
    _luz(owner, cta, iber)
    m.prevision(owner, "Nómina", tipo="INGRESO", importe="2100.00", cuenta_entrada=cta)
    m.prevision(owner, "Nómina → Ahorro", tipo="TRANSFERENCIA", importe="500.00")
    m.prevision(owner, "Agua", importe=None)
    assert m.resultado(cli) == sin


# ==================================================================
# Guarda de doble porcion desde la API
# ==================================================================
def test_candidato_consumido_antes_del_post(t):
    owner, actor, cli, cta, ahorro, iber, hogar = t
    a = _luz(owner, cta, iber)
    b = _luz(owner, cta, iber)
    hid = m.x.gasto(cli, cta, fecha="2026-10-03", importe="76.10", tercero_id=iber)
    assert [c["porcion_disponible"] for c in m.candidatos(cli, b)["candidatos"]] == ["76.10"]
    _, r = m.vincular(cli, owner, a, hid, "76.10")  # otro enlace consume la porcion
    assert r.status_code == 200, r.text
    base = m.huella(owner)
    _, r = m.vincular(cli, owner, b, hid, "76.10")
    assert r.status_code == 409 and _cod(r) == "PORCION_DE_REALIDAD_EXCEDIDA"
    assert r.json()["detalle"]["motivo"] == "EXCEDE"
    assert m.huella(owner) == base and m.vinculos(owner, b) == []


def test_porcion_que_crece_entre_lista_y_post(t):
    owner, actor, cli, cta, ahorro, iber, hogar = t
    a = _luz(owner, cta, iber)
    b = _luz(owner, cta, iber)
    hid = m.x.gasto(cli, cta, fecha="2026-10-03", importe="100.00", tercero_id=iber)
    m.vincular(cli, owner, a, hid, "100.00", False)  # A no queda cubierta: 100 del hecho
    # B lista el hecho sin porcion; luego el vinculo de A se retira (porcion crece a 100).
    assert m.candidatos(cli, b)["candidatos"] == []
    vid = m.uno(owner, "SELECT id FROM gapto.prevision_hechos WHERE prevision_id = %s", (a,))[0]
    from app.services.previsiones_service import PrevisionesService

    PrevisionesService(fh.unidad()).retirar_vinculo(m.ctx(owner), vinculo_id=vid, prevision_id_esperada=a,
                                                    prevision_row_version_esperada=m.version(owner, a))
    base = m.huella(owner)
    _, r = m.vincular(cli, owner, b, hid, "60.00")  # lo que el usuario vio en otra lista
    assert r.status_code == 409 and _cod(r) == "PORCION_CAMBIADA"
    assert r.json()["detalle"]["porcion_disponible"] == "100.00"
    assert m.huella(owner) == base and m.vinculos(owner, b) == [] and m.estado(owner, b) == "ABIERTA"


def test_vincular_hecho_no_determinable_rechazado(t):
    owner, actor, cli, cta, ahorro, iber, hogar = t
    luz = _luz(owner, cta, iber)
    hid = m.x.hecho_motor(owner, [("GASTO", "50.00", "NO_DISPONIBLE", None, [])], fecha="2026-10-03", total=None)
    m.h.como_owner(owner, "UPDATE gapto.hechos_financieros SET importe_total = NULL WHERE id = %s", (hid,))
    base = m.huella(owner)
    _, r = m.vincular(cli, owner, luz, hid, "50.00")
    assert r.status_code == 409 and _cod(r) == "PORCION_DE_REALIDAD_EXCEDIDA"
    assert r.json()["detalle"]["motivo"] == "NO_DETERMINABLE" and m.huella(owner) == base


# ==================================================================
# Naturalezas, desconocido e Inicio
# ==================================================================
def test_naturalezas_separadas_recuento_comun(t):
    owner, actor, cli, cta, ahorro, iber, hogar = t
    luz = _luz(owner, cta, iber)
    nomina = m.prevision(owner, "Nómina", tipo="INGRESO", desde="2026-09-30", importe="2100.00", cuenta_entrada=cta)
    traspaso = m.prevision(owner, "Nómina → Ahorro", tipo="TRANSFERENCIA", desde="2026-10-02", importe="500.00")
    ini = m.inicio(cli)
    assert ini["requiere_atencion"]["n"] == 3
    assert _ids(ini["requiere_atencion"]["primeras"]) == [nomina, traspaso]  # vencidas por fecha
    assert "importe" not in ini["requiere_atencion"] and "por_pagar" not in ini  # sin importes sumados en Inicio
    p = m.pendientes(cli)
    assert p["n"] == 3
    assert p["por_pagar"] == {"importe": "74.00", "n": 1, "desconocidos": 0}
    assert p["por_cobrar"] == {"importe": "2100.00", "n": 1, "desconocidos": 0}
    assert "total" not in p and set(p) == {"hoy", "n", "por_pagar", "por_cobrar", "secciones", "resueltas_mes", "aviso"}
    naturalezas = {f["id"]: f["naturaleza"] for f in p["secciones"]["vencidas"]}
    assert naturalezas == {str(luz): "POR_PAGAR", str(nomina): "POR_COBRAR", str(traspaso): "ENTRE_CUENTAS"}


def test_importe_desconocido_nunca_cero(t):
    owner, actor, cli, cta, ahorro, iber, hogar = t
    agua = m.prevision(owner, "Agua", desde="2026-10-05", importe=None, tercero=iber, cuenta_salida=cta)
    d = m.detalle(cli, agua)
    assert d["importe_esperado"] is None and d["queda"] is None
    assert d["acciones"]["swipe"]["disponible"] is False
    assert d["acciones"]["registrar"]["disponible"] is True
    assert m.pendientes(cli)["por_pagar"] == {"importe": None, "n": 1, "desconocidos": 1}
    _, r = m.gasto_desde(cli, owner, cta, agua, "23.10", True)
    assert r.status_code == 200, r.text
    assert m.estado(owner, agua) == "REALIZADA"


def test_inicio_con_0_2_y_3(t):
    owner, actor, cli, cta, ahorro, iber, hogar = t
    assert m.inicio(cli)["requiere_atencion"] == {"n": 0, "primeras": []}
    a = _luz(owner, cta, iber, hasta="2026-10-03")
    b = _luz(owner, cta, iber, hasta="2026-10-04")
    ini = m.inicio(cli)
    assert ini["requiere_atencion"]["n"] == 2 and _ids(ini["requiere_atencion"]["primeras"]) == [a, b]
    m.prevision(owner, "Seguro", desde="2026-10-20", hasta="2026-10-30", importe="120.00")
    _luz(owner, cta, iber, hasta="2026-10-02")
    ini = m.inicio(cli)
    assert ini["requiere_atencion"]["n"] == 3 and len(ini["requiere_atencion"]["primeras"]) == 2
    assert len(ini["proximos"]) == 1


def test_proximos_tres_por_fecha_e_id(t):
    owner, actor, cli, cta, ahorro, iber, hogar = t
    fechas = ["2026-11-01", "2026-10-30", "2026-10-15", "2026-12-01"]
    ids = {f: m.prevision(owner, f"P {f}", desde=f, importe="10.00") for f in fechas}
    assert _ids(m.inicio(cli)["proximos"]) == [ids["2026-10-15"], ids["2026-10-30"], ids["2026-11-01"]]


def test_vencida_con_hoy_owner_y_no_utc():
    owner, actor, cli, cta, ahorro = m.entorno("2026-10-09T23:30:00")  # Madrid: 10 oct 01:30
    p = m.prevision(owner, "Luz", desde="2026-10-09", importe="74.00")
    assert m.detalle(cli, p)["vencida"] is True
    assert m.inicio(cli)["requiere_atencion"]["n"] == 1


# ==================================================================
# RODANTE (AJ-M5-DEC-03)
# ==================================================================
def _sucesor_abierto(owner, regla, cabeza):
    cadena = m.previsiones_de_regla(owner, regla)
    return [p for p, e, _ in cadena if e == "ABIERTA" and p != cabeza]


def test_rodante_omitir_crea_sucesor(t):
    owner, actor, cli, cta, ahorro, iber, hogar = t
    regla, cabeza = m.rodante(owner, cuenta_salida=cta)
    c, r = m.omitir(cli, owner, cabeza)
    assert r.status_code == 200, r.text
    assert _sucesor_abierto(owner, regla, cabeza) == [uuid.uuid5(uuid.UUID(c["intencion_id"]), "sucesor")]


def test_rodante_op17_realiza_y_crea_sucesor_replay_estable(t):
    owner, actor, cli, cta, ahorro, iber, hogar = t
    regla, cabeza = m.rodante(owner, cuenta_salida=cta)
    hid = m.x.gasto(cli, cta, fecha="2026-10-01", importe="45.00")
    c, r = m.vincular(cli, owner, cabeza, hid, "45.00", True)
    assert r.status_code == 200, r.text
    assert r.json()["estado"] == "REALIZADA"
    sucesor = uuid.uuid5(uuid.UUID(c["intencion_id"]), "sucesor")
    assert _sucesor_abierto(owner, regla, cabeza) == [sucesor]
    base = m.huella(owner)
    r2 = cli.post(f"/v1/previsiones/{cabeza}/vincular", json=c, headers=h.AUTH)
    assert r2.status_code == 200 and r2.json()["idempotente"] is True
    assert m.huella(owner) == base and _sucesor_abierto(owner, regla, cabeza) == [sucesor]


def test_rodante_op22_realiza_y_crea_sucesor_replay_estable(t):
    owner, actor, cli, cta, ahorro, iber, hogar = t
    regla, cabeza = m.rodante(owner, cuenta_salida=cta)
    c, r = m.gasto_desde(cli, owner, cta, cabeza, "45.00", True, fecha="2026-10-01")
    assert r.status_code == 200, r.text
    sucesor = uuid.uuid5(uuid.UUID(c["intencion_id"]), "sucesor")
    assert _sucesor_abierto(owner, regla, cabeza) == [sucesor]
    base = m.huella(owner)
    r2 = cli.post(m.GASTO, json=c, headers=h.AUTH)
    assert r2.status_code == 200 and r2.json()["idempotente"] is True
    assert m.huella(owner) == base and _sucesor_abierto(owner, regla, cabeza) == [sucesor]


# ==================================================================
# Replay compuesto (AJ-M5-DEC-02)
# ==================================================================
def test_replay_op22_exacto_es_idempotente(t):
    owner, actor, cli, cta, ahorro, iber, hogar = t
    luz = _luz(owner, cta, iber)
    c, r = m.gasto_desde(cli, owner, cta, luz, "81.37", True)
    base = m.huella(owner)
    r2 = cli.post(m.GASTO, json=c, headers=h.AUTH)
    assert r2.status_code == 200 and r2.json()["idempotente"] is True and m.huella(owner) == base


def test_replay_op22_vinculo_ausente(t):
    """El hecho de la intencion existe SIN vinculo: con el bloque no se completa."""
    owner, actor, cli, cta, ahorro, iber, hogar = t
    luz = _luz(owner, cta, iber)
    c, _ = m.gasto_desde(cli, owner, cta, luz, "81.37", True)
    sin = dict(c)
    sin.pop("prevision")
    otra = dict(sin, intencion_id=str(uuid.uuid4()))
    assert cli.post(m.GASTO, json=otra, headers=h.AUTH).status_code == 200
    luz2 = m.prevision(owner, "Luz 2", importe="81.37")
    base = m.huella(owner)
    con = dict(otra, prevision=m.bloque(owner, luz2, True))
    r = cli.post(m.GASTO, json=con, headers=h.AUTH)
    assert r.status_code == 409 and _cod(r) == "IDENTIDAD_REUTILIZADA_CON_OTRA_INTENCION"
    assert m.huella(owner) == base


def test_replay_op22_vinculo_con_otro_id(t):
    owner, actor, cli, cta, ahorro, iber, hogar = t
    luz = _luz(owner, cta, iber)
    c = m.h.intencion(cta, importe="81.37", fecha_hecho="2026-10-07")
    assert cli.post(m.GASTO, json=c, headers=h.AUTH).status_code == 200
    m.vincular(cli, owner, luz, c["intencion_id"], "81.37", False)  # vinculo con id = otra intencion
    base = m.huella(owner)
    r = cli.post(m.GASTO, json=dict(c, prevision=m.bloque(owner, luz, False)), headers=h.AUTH)
    assert r.status_code == 409 and _cod(r) == "IDENTIDAD_REUTILIZADA_CON_OTRA_INTENCION"
    assert m.huella(owner) == base


def test_replay_op22_prevision_distinta(t):
    owner, actor, cli, cta, ahorro, iber, hogar = t
    a, b = _luz(owner, cta, iber), _luz(owner, cta, iber)
    c, _ = m.gasto_desde(cli, owner, cta, a, "74.00", False)
    base = m.huella(owner)
    r = cli.post(m.GASTO, json=dict(c, prevision=m.bloque(owner, b, False)), headers=h.AUTH)
    assert r.status_code == 409 and _cod(r) == "IDENTIDAD_REUTILIZADA_CON_OTRA_INTENCION"
    assert m.huella(owner) == base and m.vinculos(owner, b) == []


def test_replay_op22_prevision_modificada_sin_el_vinculo(t):
    owner, actor, cli, cta, ahorro, iber, hogar = t
    luz = _luz(owner, cta, iber)
    c, _ = m.gasto_desde(cli, owner, cta, luz, "74.00", False)
    vid = uuid.uuid5(uuid.UUID(c["intencion_id"]), "vinculo")
    from app.services.previsiones_service import PrevisionesService

    PrevisionesService(fh.unidad()).retirar_vinculo(m.ctx(owner), vinculo_id=vid, prevision_id_esperada=luz,
                                                    prevision_row_version_esperada=m.version(owner, luz))
    base = m.huella(owner)
    r = cli.post(m.GASTO, json=c, headers=h.AUTH)  # misma intencion: nunca recrea el vinculo
    assert r.status_code == 409 and _cod(r) == "IDENTIDAD_REUTILIZADA_CON_OTRA_INTENCION"
    assert m.huella(owner) == base and m.vinculos(owner, luz) == []


def test_replay_op17_suelto_otro_contenido(t):
    owner, actor, cli, cta, ahorro, iber, hogar = t
    luz = _luz(owner, cta, iber)
    h1 = m.x.gasto(cli, cta, fecha="2026-10-03", importe="74.00", tercero_id=iber)
    h2 = m.x.gasto(cli, cta, fecha="2026-10-04", importe="74.00", tercero_id=iber)
    c, r = m.vincular(cli, owner, luz, h1, "74.00", False)
    assert r.status_code == 200
    base = m.huella(owner)
    r2 = cli.post(f"/v1/previsiones/{luz}/vincular", json=dict(c, hecho_id=str(h2), row_version=m.version(owner, luz)),
                  headers=h.AUTH)
    assert r2.status_code == 409 and _cod(r2) == "IDENTIDAD_REUTILIZADA_CON_OTRA_INTENCION"
    assert m.huella(owner) == base


@pytest.mark.parametrize("caso", ["exacto", "vinculo_ausente", "prevision_distinta", "modificada_sin_vinculo"])
def test_replay_transferencia_prevista(t, caso):
    owner, actor, cli, cta, ahorro, iber, hogar = t
    p = m.prevision(owner, "Nómina → Ahorro", tipo="TRANSFERENCIA", importe="500.00")
    if caso == "vinculo_ausente":
        c = {"intencion_id": str(uuid.uuid4()), "importe": "500.00", "moneda": "EUR", "fecha_hecho": "2026-10-07",
             "cuenta_origen_id": str(cta), "cuenta_destino_id": str(ahorro), "nota": None}
        assert cli.post(m.TRANSF, json=c, headers=h.AUTH).status_code == 200
        c["prevision"] = m.bloque(owner, p, True)
    else:
        c, r = m.transferencia_desde(cli, owner, cta, ahorro, p, "500.00", caso != "modificada_sin_vinculo")
        assert r.status_code == 200, r.text
        if caso == "prevision_distinta":
            c = dict(c, prevision=m.bloque(owner, m.prevision(owner, "Otra", tipo="TRANSFERENCIA", importe="500.00"),
                                           True))
        elif caso == "modificada_sin_vinculo":
            from app.services.previsiones_service import PrevisionesService

            PrevisionesService(fh.unidad()).retirar_vinculo(
                m.ctx(owner), vinculo_id=uuid.uuid5(uuid.UUID(c["intencion_id"]), "vinculo"),
                prevision_id_esperada=p, prevision_row_version_esperada=m.version(owner, p))
    base = m.huella(owner)
    r = cli.post(m.TRANSF, json=c, headers=h.AUTH)
    if caso == "exacto":
        assert r.status_code == 200 and r.json()["idempotente"] is True
    else:
        assert r.status_code == 409 and _cod(r) == "IDENTIDAD_REUTILIZADA_CON_OTRA_INTENCION"
    assert m.huella(owner) == base


def test_transferencia_sin_bloque_no_reconoce_una_prevista(t):
    """El replay SIN bloque de una intencion materializada CON prevision no es exito."""
    owner, actor, cli, cta, ahorro, iber, hogar = t
    p = m.prevision(owner, "Nómina → Ahorro", tipo="TRANSFERENCIA", importe="500.00")
    c, _ = m.transferencia_desde(cli, owner, cta, ahorro, p, "500.00", True)
    c.pop("prevision")
    r = cli.post(m.TRANSF, json=c, headers=h.AUTH)
    assert r.status_code == 409 and _cod(r) == "IDENTIDAD_REUTILIZADA_CON_OTRA_INTENCION"


@pytest.mark.parametrize("ruta", ["vincular", "transferencia"])   # [gasto]: A1 test_204, casos (i)/(ii) al final
def test_replay_concurrente_de_la_misma_intencion(t, ruta):
    owner, actor, cli, cta, ahorro, iber, hogar = t
    luz = _luz(owner, cta, iber) if ruta != "transferencia" else m.prevision(owner, "Traspaso", tipo="TRANSFERENCIA",
                                                                             importe="500.00")
    if ruta == "transferencia":
        c = {"intencion_id": str(uuid.uuid4()), "importe": "500.00", "moneda": "EUR", "fecha_hecho": "2026-10-07",
             "cuenta_origen_id": str(cta), "cuenta_destino_id": str(ahorro), "nota": None,
             "prevision": m.bloque(owner, luz, True)}
        url = m.TRANSF
    elif ruta == "gasto":
        c = m.h.intencion(cta, importe="81.37", fecha_hecho="2026-10-07")
        c["prevision"] = m.bloque(owner, luz, True)
        url = m.GASTO
    else:
        hid = m.x.gasto(cli, cta, fecha="2026-10-03", importe="74.00", tercero_id=iber)
        c = {"intencion_id": str(uuid.uuid4()), "row_version": m.version(owner, luz), "hecho_id": str(hid),
             "importe_a_vincular": "74.00", "marcar_realizada": True}
        url = f"/v1/previsiones/{luz}/vincular"
    clientes = [h.cliente(owner, reloj=m.x.reloj()) for _ in range(2)]
    barrera, resp = threading.Barrier(2), []

    def enviar(k):
        barrera.wait()
        resp.append(clientes[k].post(url, json=c, headers=h.AUTH))

    hilos = [threading.Thread(target=enviar, args=(k,)) for k in range(2)]
    [x.start() for x in hilos]
    [x.join() for x in hilos]
    assert sorted(r.status_code for r in resp) == [200, 200], [r.text for r in resp]
    assert len(m.vinculos(owner, luz)) == 1 and m.estado(owner, luz) == "REALIZADA"
    assert sorted(r.json()["idempotente"] for r in resp) == [False, True]


# ==================================================================
# Transferencia por HTTP y prevision + reparto M3
# ==================================================================
def test_transferencia_desde_la_prevision_http(t):
    owner, actor, cli, cta, ahorro, iber, hogar = t
    p = m.prevision(owner, "Nómina → Ahorro", tipo="TRANSFERENCIA", importe="500.00", cuenta_salida=cta,
                    cuenta_entrada=ahorro)
    antes, s_cta, s_aho = m.resultado(cli), m.saldo(owner, cta), m.saldo(owner, ahorro)
    c, r = m.transferencia_desde(cli, owner, cta, ahorro, p, "500.00", True)
    assert r.status_code == 200, r.text
    assert r.json()["tipo"] == "TRANSFERENCIA"
    assert m.vinculos(owner, p) == [(uuid.UUID(c["intencion_id"]), D("500.0000"))]
    assert m.estado(owner, p) == "REALIZADA" and m.efectos(owner, c["intencion_id"]) == []
    assert (m.saldo(owner, cta) - s_cta, m.saldo(owner, ahorro) - s_aho) == (D("-500"), D("500"))
    assert m.resultado(cli) == antes  # sin efecto economico


def test_transferencia_desde_la_prevision_rollback_conjunto(t):
    owner, actor, cli, cta, ahorro, iber, hogar = t
    p = m.prevision(owner, "Nómina → Ahorro", tipo="TRANSFERENCIA", importe="500.00")
    base = m.huella(owner)
    _, r = m.transferencia_desde(cli, owner, cta, ahorro, p, "500.00", True, row_version=9)
    assert r.status_code == 409 and _cod(r) == "VERSION_DESFASADA"
    assert m.huella(owner) == base


def test_prevision_con_reparto_m3(t):
    owner, actor, cli, cta, ahorro, iber, hogar = t
    tania = r3.persona(cli)
    cena = m.prevision(owner, "Cena de grupo", desde="2026-10-09", importe="44.50", tercero=None, cuenta_salida=cta)
    antes = m.resultado(cli)
    c = r3.cuerpo("44.50", pagado_por=r3.con_cuenta(cta), fecha="2026-10-09", nota="Cena",
                  reparto=r3.repartir("29.50", (tania, "15.00", "SI")))
    c["prevision"] = m.bloque(owner, cena, True)
    r = r3.registrar(cli, c)
    assert r.status_code == 200, r.text
    hid = uuid.UUID(c["intencion_id"])
    assert m.vinculos(owner, cena) == [(hid, D("44.5000"))]  # vinculo por importe_total
    assert m.estado(owner, cena) == "REALIZADA"
    assert len(r3.posiciones(owner, hid)) == 1
    # Sin doble conteo: el Resultado cuenta solo mi parte (29,50), una vez; la prevision nada.
    assert _dif(antes, m.resultado(cli))["gastos_propios"] == D("29.50")


def test_prevision_con_reparto_rollback_conjunto(t):
    owner, actor, cli, cta, ahorro, iber, hogar = t
    tania = r3.persona(cli)
    cena = m.prevision(owner, "Cena", desde="2026-10-09", importe="44.50")
    base = m.huella(owner)
    c = r3.cuerpo("44.50", pagado_por=r3.con_cuenta(cta), fecha="2026-10-09",
                  reparto=r3.repartir("29.50", (tania, "15.00", "SI")))
    c["prevision"] = m.bloque(owner, cena, True, row_version=7)
    r = r3.registrar(cli, c)
    assert r.status_code == 409 and _cod(r) == "VERSION_DESFASADA"
    assert m.huella(owner) == base
    assert m.uno(owner, "SELECT count(*) FROM gapto.derechos_obligaciones_financieras")[0] == 0


# ==================================================================
# Ids de otro owner, tipos y estados excluidos
# ==================================================================
def test_ids_de_otro_owner(t):
    owner, actor, cli, cta, ahorro, iber, hogar = t
    otro, _, cli_otro, cta_otro, _ = m.entorno()
    ajena = m.prevision(otro, "Ajena")
    hecho_ajeno = m.x.gasto(cli_otro, cta_otro, importe="74.00")
    luz = _luz(owner, cta, iber)
    base = m.huella(owner)
    for r in (cli.get(f"/v1/previsiones/{ajena}", headers=h.AUTH),
              cli.get(f"/v1/previsiones/{ajena}/candidatos", headers=h.AUTH),
              m.vincular(cli, owner, ajena, hecho_ajeno, "74.00", row_version=1)[1],
              m.omitir(cli, owner, ajena, row_version=1)[1],
              m.vincular(cli, owner, luz, hecho_ajeno, "74.00")[1]):
        assert r.status_code == 404 and _cod(r) == "AGREGADO_NO_ENCONTRADO", r.text
    _, r = m.gasto_desde(cli, owner, cta, ajena, "74.00", True, row_version=1)
    assert r.status_code == 404
    assert m.huella(owner) == base


def test_tipo_distinto_rechazado_sin_escritura(t):
    owner, actor, cli, cta, ahorro, iber, hogar = t
    nomina = m.prevision(owner, "Nómina", tipo="INGRESO", importe="2100.00")
    luz = _luz(owner, cta, iber)
    hid = m.x.ingreso(cli, cta, importe="74.00")
    base = m.huella(owner)
    _, r1 = m.gasto_desde(cli, owner, cta, nomina, "2100.00", True)
    _, r2 = m.vincular(cli, owner, luz, hid, "74.00")
    _, r3_ = m.transferencia_desde(cli, owner, cta, ahorro, luz, "74.00", True)
    for r in (r1, r2, r3_):
        assert r.status_code == 409 and _cod(r) == "PREVISION_TIPO_DISTINTO", r.text
    assert m.huella(owner) == base


def test_vincular_hecho_anulado(t):
    owner, actor, cli, cta, ahorro, iber, hogar = t
    luz = _luz(owner, cta, iber)
    hid = m.x.gasto(cli, cta, fecha="2026-10-03", importe="74.00", tercero_id=iber)
    m.x.anular(owner, hid)
    _, r = m.vincular(cli, owner, luz, hid, "74.00")
    assert r.status_code == 409 and _cod(r) == "OPERACION_NO_PERMITIDA_EN_ESTADO"
    assert "anulado" in r.json()["mensaje"]


def test_vincular_dos_veces_la_misma_pareja(t):
    owner, actor, cli, cta, ahorro, iber, hogar = t
    luz = _luz(owner, cta, iber)
    hid = m.x.gasto(cli, cta, fecha="2026-10-03", importe="150.00", tercero_id=iber)
    m.vincular(cli, owner, luz, hid, "150.00", False)
    _, r = m.vincular(cli, owner, luz, hid, "1.00", False)
    assert r.status_code == 409 and _cod(r) == "PREVISION_YA_MATERIALIZADA_POR_ESTA_REALIDAD"


def test_estados_excluidos_visibles_en_detalle_y_fuera_de_listas(t):
    owner, actor, cli, cta, ahorro, iber, hogar = t
    luz = _luz(owner, cta, iber)
    c, _ = m.gasto_desde(cli, owner, cta, luz, "74.00", True)
    m.x.anular(owner, uuid.UUID(c["intencion_id"]))  # REALIZADA sin realidad ACTIVA
    omitida = _luz(owner, cta, iber)
    m.omitir(cli, owner, omitida)
    d = m.detalle(cli, luz)
    assert (d["estado"], d["estado_derivado"]) == ("REALIZADA", "REALIZADA_SIN_REALIDAD_ACTIVA")
    assert all(not a["disponible"] and a["motivo"] for k, a in d["acciones"].items() if k != "reabrir")
    assert d["acciones"]["reabrir"] == {"disponible": True, "motivo": None}  # M5-B
    do = m.detalle(cli, omitida)
    assert do["estado"] == "OMITIDA" and do["acciones"]["reabrir"]["disponible"] is True
    # REQUIERE_REVISION (OMITIDA con realidad ACTIVA): solo por fixture como gapto_owner (ninguna ruta lo produce).
    revision = _luz(owner, cta, iber)
    m.omitir(cli, owner, revision)
    hid = m.x.gasto(cli, cta, fecha="2026-10-03", importe="10.00")
    m.h.como_owner(owner, "INSERT INTO gapto.prevision_hechos (id, prevision_id, hecho_id, importe_asignado) "
                          "VALUES (%s, %s, %s, 10)", (uuid.uuid4(), revision, hid))
    d = m.detalle(cli, revision)
    assert (d["estado"], d["estado_derivado"]) == ("OMITIDA", "REQUIERE_REVISION")
    assert all(not a["disponible"] for a in d["acciones"].values())
    p, ini = m.pendientes(cli), m.inicio(cli)
    listas = p["secciones"]["vencidas"] + p["secciones"]["con_pago_parcial"] + ini["proximos"]
    assert not {str(luz), str(omitida), str(revision)} & {f["id"] for f in listas} and p["n"] == 0


def test_moneda_distinta_sin_acciones(t):
    owner, actor, cli, cta, ahorro, iber, hogar = t
    usd = m.prevision(owner, "Suscripción", importe="10.00", moneda="USD")
    d = m.detalle(cli, usd)
    assert all(not a["disponible"] and "euros" in a["motivo"] for a in d["acciones"].values())


def test_swipe_solo_con_esperado_cuenta_y_sin_realidad(t):
    owner, actor, cli, cta, ahorro, iber, hogar = t
    con = _luz(owner, cta, iber)
    sin_cuenta = _luz(owner, None, iber)
    nomina = m.prevision(owner, "Nómina", tipo="INGRESO", importe="2100.00", cuenta_entrada=cta)
    traspaso = m.prevision(owner, "Traspaso", tipo="TRANSFERENCIA", importe="500.00", cuenta_salida=cta,
                           cuenta_entrada=ahorro)
    sw = lambda p: m.detalle(cli, p)["acciones"]["swipe"]["disponible"]  # noqa: E731
    assert (sw(con), sw(sin_cuenta), sw(nomina), sw(traspaso)) == (True, False, True, False)


# ==================================================================
# Candidatos de «Ya lo registre» (AJ-M5-DEC-08)
# ==================================================================
def test_candidatos_filtros_orden_y_sin_preseleccion(t):
    owner, actor, cli, cta, ahorro, iber, hogar = t
    luz = _luz(owner, cta, iber, hogar)
    otro = m.x.tercero(cli, "Endesa")
    cerca = m.x.gasto(cli, cta, fecha="2026-10-03", importe="76.10", tercero_id=iber)
    por_cat = m.x.gasto(cli, cta, fecha="2026-09-28", importe="12.00", categoria_id=hogar)
    lejos = m.x.gasto(cli, cta, fecha="2026-09-10", importe="20.00", tercero_id=iber)
    m.x.gasto(cli, cta, fecha="2026-10-03", importe="30.00", tercero_id=otro)  # otro tercero y sin categoria
    m.x.ingreso(cli, cta, fecha="2026-10-03", importe="30.00", tercero_id=iber)  # otro tipo
    agotado = m.x.gasto(cli, cta, fecha="2026-10-02", importe="50.00", tercero_id=iber)
    m.vincular(cli, owner, m.prevision(owner, "Otra", importe="50.00"), agotado, "50.00", False)
    ya = m.x.gasto(cli, cta, fecha="2026-10-04", importe="40.00", tercero_id=iber)
    m.vincular(cli, owner, luz, ya, "40.00", False)
    anulado = m.x.gasto(cli, cta, fecha="2026-10-04", importe="40.00", tercero_id=iber)
    m.x.anular(owner, anulado)
    cand = m.candidatos(cli, luz)
    ids = [uuid.UUID(c["hecho_id"]) for c in cand["candidatos"]]
    assert ids == [cerca, por_cat] and cand["ventana_dias"] == 15
    assert {c["porcion_disponible"] for c in cand["candidatos"]} == {"76.10", "12.00"}
    assert all(set(c) == {"hecho_id", "fecha_hecho", "concepto", "tercero", "categoria", "cuenta", "importe_total",
                          "porcion_disponible"} for c in cand["candidatos"])  # sin campo de preseleccion
    amp = m.candidatos(cli, luz, ampliado=True)
    assert [uuid.UUID(c["hecho_id"]) for c in amp["candidatos"]] == [cerca, por_cat, lejos] and amp["ventana_dias"] == 60


def test_candidatos_ampliado_y_vincular_fuera_de_ventana(t):
    owner, actor, cli, cta, ahorro, iber, hogar = t
    luz = _luz(owner, cta, iber)
    a40 = m.x.gasto(cli, cta, fecha="2026-08-22", importe="74.00", tercero_id=iber)  # 40 dias antes del desde
    a100 = m.x.gasto(cli, cta, fecha="2026-06-23", importe="74.00", tercero_id=iber)
    assert m.candidatos(cli, luz)["candidatos"] == []
    assert [uuid.UUID(c["hecho_id"]) for c in m.candidatos(cli, luz, ampliado=True)["candidatos"]] == [a40]
    _, r = m.vincular(cli, owner, luz, a100, "74.00")  # vincular no aplica la ventana: la autoridad es OP-17
    assert r.status_code == 200, r.text
    assert m.vinculos(owner, luz) == [(a100, D("74.0000"))]


def test_candidatos_sin_tercero_ni_categoria(t):
    owner, actor, cli, cta, ahorro, iber, hogar = t
    p = m.prevision(owner, "Sin criterio", importe="10.00")
    m.x.gasto(cli, cta, fecha="2026-10-01", importe="10.00")
    cand = m.candidatos(cli, p)
    assert cand["candidatos"] == [] and "no tiene tercero ni categoría" in cand["mensaje"]


def test_candidato_no_determinable_excluido(t):
    owner, actor, cli, cta, ahorro, iber, hogar = t
    luz = _luz(owner, cta, iber)
    hid = m.x.gasto(cli, cta, fecha="2026-10-03", importe="74.00", tercero_id=iber)
    m.h.como_owner(owner, "UPDATE gapto.hechos_financieros SET importe_total = NULL WHERE id = %s", (hid,))
    assert m.candidatos(cli, luz)["candidatos"] == []


# ==================================================================
# A1 test_204[gasto] (mandato f762c6d1…, contrato e13bf7a6… §4 y §12 con la adenda AN-1..8): replay concurrente de la
# MISMA intencion de gasto con prevision, con barrera TARDIA en P1 (antes de su COMMIT exterior, raiz OP22 retenida) y
# espera de P2 acreditada en pg_locks. Ramas (i) dos 200 y (ii) 200 + 503 TIEMPO_AGOTADO (55P03 propio). Oraculo T0..T4
# cerrado en ORACULO_T204_GASTO_v1.0. Sustituye al antiguo [gasto] de test_replay_concurrente_de_la_misma_intencion
# (blob 0a082d3f…, L519-550: asercion [200, 200] sin barrera causal).
# ==================================================================
_G_ESPERA_MAX_S = 2.0          # montaje: espera de P2 hasta acreditarla (desde la emision de su sentencia de la raiz)
_G_P1_MIN_I_S = 1.0            # (i): restante minimo de P1 al liberarla
_G_P1_MIN_II_S = 0.4           # (ii): restante minimo de P1 al liberarla
_G_JOIN_S = 15.0
_G_DELTA_T2 = {"hechos_financieros": 1, "hecho_efectos": 1, "efecto_atribuciones": 1, "movimientos_tesoreria": 1,
               "hecho_movimientos_tesoreria": 1, "hecho_aportaciones_pago": 1, "prevision_hechos": 1, "auditoria": 9}


def _g_recuentos(c=None) -> dict:
    """Recuento por tabla gapto. Con `c` (MANT-T204), sobre la foto de esa conexion; sin ella, conexion propia."""
    if c is None:
        with psycopg.connect(h.dsn()) as propia:
            return _g_recuentos(propia)
    tablas = [r[0] for r in c.execute("SELECT tablename FROM pg_tables WHERE schemaname='gapto' ORDER BY 1")]
    return {tb: c.execute(f"SELECT count(*) FROM gapto.{tb}").fetchone()[0] for tb in tablas}


def _g_delta(antes: dict, despues: dict) -> dict:
    return {k: despues[k] - antes.get(k, 0) for k in despues if despues[k] != antes.get(k, 0)}


def _g_huella(c=None) -> dict:
    """AJ-A1C-03: huella de ESTADO (filas completas, orden estable) de todas las tablas gapto de la base aislada.
    Con `c` (MANT-T204), sobre la foto de esa conexion; sin ella, conexion propia."""
    if c is None:
        with psycopg.connect(h.dsn()) as propia:
            return _g_huella(propia)
    tablas = [r[0] for r in c.execute("SELECT tablename FROM pg_tables WHERE schemaname='gapto' ORDER BY 1")]
    return {tb: sorted(r[0] for r in c.execute(f"SELECT row_to_json(z)::text FROM gapto.{tb} z").fetchall())
            for tb in tablas}


def _g_t1_owner(c, owner, hid, req_p2) -> tuple:
    """MANT-T204: marcadora del hecho y auditoria de P2 como runtime del owner (RLS), en la MISMA foto que T1 (equivale
    a aj.hechos y m.auditoria_de, que abren conexion propia). Va al final: el SET LOCAL ROLE no cambia la foto."""
    c.execute("SET LOCAL ROLE gapto_runtime")
    c.execute("SELECT set_config('gapto.owner_user_id', %s, true)", (str(owner),))
    marcadora = c.execute("SELECT count(*) FROM gapto.hechos_financieros WHERE id = %s", (str(hid),)).fetchone()[0]
    aud = (c.execute("SELECT count(*) FROM gapto.auditoria WHERE request_id = %s", (req_p2,)).fetchone()[0]
           if req_p2 is not None else None)
    return marcadora, aud


def _g_sin_cambio_de_estado(antes: dict, contexto: str, despues: dict | None = None) -> None:
    """Cero cambio de estado (no solo de cardinalidad), sin normalizar nada; detalle de las diferencias al fallar."""
    despues = _g_huella() if despues is None else despues
    dif = {}
    for tb in sorted(set(antes) | set(despues)):
        sa, sb = set(antes.get(tb, [])), set(despues.get(tb, []))
        if sa != sb:
            dif[tb] = {"n_nuevas": len(sb - sa), "n_desaparecidas": len(sa - sb),
                       "nuevas": sorted(sb - sa)[:3], "desaparecidas": sorted(sa - sb)[:3]}
    assert not dif, f"CAMBIO DE ESTADO ({contexto}): {json.dumps(dif, ensure_ascii=False)[:3000]}"


def _g_agregado(owner, hid: str, pid) -> dict:
    """Filas completas del agregado del hecho, la prevision y la auditoria del owner (lectura independiente)."""
    q = {"hechos_financieros": ("SELECT row_to_json(z)::text FROM gapto.hechos_financieros z WHERE id = %s", hid),
         "hecho_efectos": ("SELECT row_to_json(z)::text FROM gapto.hecho_efectos z WHERE hecho_id = %s", hid),
         "efecto_atribuciones": ("SELECT row_to_json(z)::text FROM gapto.efecto_atribuciones z WHERE efecto_id IN "
                                 "(SELECT id FROM gapto.hecho_efectos WHERE hecho_id = %s)", hid),
         "hecho_movimientos_tesoreria": ("SELECT row_to_json(z)::text FROM gapto.hecho_movimientos_tesoreria z "
                                         "WHERE hecho_id = %s", hid),
         "movimientos_tesoreria": ("SELECT row_to_json(z)::text FROM gapto.movimientos_tesoreria z WHERE id IN "
                                   "(SELECT movimiento_tesoreria_id FROM gapto.hecho_movimientos_tesoreria "
                                   "WHERE hecho_id = %s)", hid),
         "hecho_aportaciones_pago": ("SELECT row_to_json(z)::text FROM gapto.hecho_aportaciones_pago z "
                                     "WHERE hecho_id = %s", hid),
         "prevision_hechos": ("SELECT row_to_json(z)::text FROM gapto.prevision_hechos z WHERE prevision_id = %s",
                              str(pid)),
         "previsiones": ("SELECT row_to_json(z)::text FROM gapto.previsiones z WHERE id = %s", str(pid)),
         "auditoria": ("SELECT row_to_json(z)::text FROM gapto.auditoria z WHERE owner_user_id = %s", None)}
    out = {}
    for k, (sql, p) in q.items():
        filas = h.leer(owner, sql, (p if p is not None else str(owner),))
        out[k] = sorted((json.loads(r[0]) for r in filas), key=lambda z: json.dumps(z, sort_keys=True))
    return out


def _g_prevision_intacta(t0_prevision: dict, pv: dict) -> None:
    """AJ-A1C-03: la realizacion SOLO cambia estado, row_version y updated_at; el resto de la prevision es el de T0."""
    variables = {"estado", "row_version", "updated_at"}
    distintos = sorted(k for k in set(t0_prevision) | set(pv)
                       if k not in variables and t0_prevision.get(k) != pv.get(k))
    assert not distintos, {k: (t0_prevision.get(k), pv.get(k)) for k in distintos}
    assert (t0_prevision["estado"], t0_prevision["row_version"]) == ("ABIERTA", 1), t0_prevision


def _g_prevision_t0(owner, pid) -> dict:
    return json.loads(h.leer(owner, "SELECT row_to_json(z)::text FROM gapto.previsiones z WHERE id = %s",
                             (str(pid),))[0][0])


def _g_oraculo_t2(owner, actor, cta, pid, hid: str, ag: dict, audit_req: str) -> None:
    """ORACULO_T204_GASTO_v1.0 T2: valores independientes del cuerpo de P1 (no se compara con su respuesta)."""
    for tb in ("hechos_financieros", "hecho_efectos", "efecto_atribuciones", "movimientos_tesoreria",
               "hecho_movimientos_tesoreria", "hecho_aportaciones_pago", "prevision_hechos", "previsiones"):
        assert len(ag[tb]) == 1, (tb, ag[tb])
    hf, ef, at = ag["hechos_financieros"][0], ag["hecho_efectos"][0], ag["efecto_atribuciones"][0]
    mv, hm = ag["movimientos_tesoreria"][0], ag["hecho_movimientos_tesoreria"][0]
    ap, ph, pv = ag["hecho_aportaciones_pago"][0], ag["prevision_hechos"][0], ag["previsiones"][0]
    assert (hf["id"], hf["owner_user_id"], hf["fecha_hecho"], hf["concepto"], hf["importe_total"], hf["moneda"],
            hf["estado_localizacion"], hf["estado"], hf["presupuestable"], hf["row_version"]) == (
        hid, str(owner), "2026-10-07", "Café", 81.37, "EUR", "DESCONOCIDA", "ACTIVO", True, 4), hf
    assert all(hf[k] is None for k in ("anulado_at", "motivo_anulacion", "localidad_id", "notas",
                                       "numero_participantes_total")), hf
    assert (ef["hecho_id"], ef["tipo_efecto"], ef["importe_delta"], ef["categoria_id"], ef["estado_atribucion"],
            ef["descripcion"], ef["causa_valor_activo"]) == (hid, "GASTO", 81.37, None, "COMPLETA", None, None), ef
    assert (at["efecto_id"], at["actor_id"], at["importe_atribuido"], at["porcentaje_aplicado"],
            at["criterio_atribucion"]) == (ef["id"], str(actor), 81.37, 100.0, "MANUAL"), at
    assert (mv["cuenta_id"], mv["fecha_movimiento"], mv["importe"], mv["descripcion"], mv["clase_movimiento"],
            mv["estado"], mv["reversion_de_movimiento_id"], mv["row_version"]) == (
        str(cta), "2026-10-07", -81.37, "Café", "OPERACION", "ACTIVO", None, 2), mv
    assert mv["confirmado_at"] is not None and mv["anulado_at"] is None and mv["motivo_anulacion"] is None, mv
    assert (hm["hecho_id"], hm["movimiento_tesoreria_id"], hm["importe_asignado"]) == (hid, mv["id"], -81.37), hm
    assert (ap["hecho_id"], ap["actor_id"], ap["importe"], ap["porcentaje_aplicado"], ap["criterio_aportacion"],
            ap["medio_pago_codigo"], ap["hecho_movimiento_tesoreria_id"]) == (
        hid, str(actor), 81.37, 100.0, "PARTICIPACION_CUENTA", None, hm["id"]), ap
    assert (ph["prevision_id"], ph["hecho_id"], ph["importe_asignado"]) == (str(pid), hid, 81.37), ph
    assert (pv["estado"], pv["row_version"], pv["importe_esperado"], pv["cuenta_salida_esperada_id"]) == (
        "REALIZADA", 2, 74.0, str(cta)), pv
    aud = [a for a in ag["auditoria"] if a["request_id"] == audit_req]
    assert len(aud) == 9 and all(a["actor_tipo"] == "USUARIO" and a["owner_user_id"] == str(owner) for a in aud), aud
    assert all(a["datos_antes"] is None and a["datos_despues"] is not None for a in aud if a["accion"] == "CREAR"), aud
    assert all(a["datos_antes"] is not None and a["datos_despues"] is not None
               for a in aud if a["accion"] == "ACTUALIZAR"), aud
    previa = [a for a in aud if a["accion"] == "ACTUALIZAR" and a["tabla"] == "previsiones"][0]
    # la instantanea de auditoria de la prevision no lleva row_version ni marcas de tiempo (ORACULO_T204 observado):
    # antes ABIERTA y despues IDENTICA salvo estado = REALIZADA
    assert previa["datos_antes"]["estado"] == "ABIERTA", previa
    assert previa["datos_despues"] == dict(previa["datos_antes"], estado="REALIZADA"), previa
    crear = sorted((a["tabla"], a["registro_id"]) for a in aud if a["accion"] == "CREAR")
    assert crear == sorted([("hechos_financieros", hid), ("hecho_efectos", ef["id"]),
                            ("efecto_atribuciones", at["id"]), ("movimientos_tesoreria", mv["id"]),
                            ("hecho_movimientos_tesoreria", hm["id"]), ("hecho_aportaciones_pago", ap["id"]),
                            ("prevision_hechos", ph["id"])]), crear
    act = sorted((a["tabla"], a["registro_id"], a["motivo"]) for a in aud if a["accion"] == "ACTUALIZAR")
    assert act == sorted([("hechos_financieros", hid,
                           "F04-D046 A08-bis: primer GASTO/INGRESO del hecho; decision presupuestable"),
                          ("previsiones", str(pid), "realizacion explicita")]), act


def _g_respuesta(r, hid: str, idempotente: bool) -> None:
    assert r.status_code == 200, r.text
    assert r.json() == {"intencion_id": hid, "hecho_id": hid, "idempotente": idempotente, "importe": "81.37",
                        "moneda": "EUR", "estado_atribucion": "COMPLETA", "aportacion_criterio": "PARTICIPACION_CUENTA",
                        "financiacion": "PROPUESTA_ACEPTADA", "estado_categorial": "SIN_CATEGORIA",
                        "aviso": "API de integracion F05-00-B, pendiente de consolidacion F10"}, r.text


def _g_es_rama_ii(status: int, cuerpo: dict, terminada: dict) -> bool:
    """(ii) exacta: 503 TIEMPO_AGOTADO con 55P03 PROPIO, NO_GUARDADO / NINGUNA, un unico intento de la unidad de
    escritura en ROLLBACK_CONFIRMADO. Un 503 generico, RESULTADO_NO_CONFIRMADO u otro 5xx NO satisfacen (ii)."""
    if status != 503 or cuerpo.get("codigo") != "TIEMPO_AGOTADO":
        return False
    if terminada.get("desenlace") != "NO_GUARDADO" or terminada.get("persistencia") != "NINGUNA":
        return False
    escritura = [u for u in terminada.get("unidades", []) if not u.get("solo_lectura")]
    if len(escritura) != 1 or len(escritura[0]["intentos"]) != 1:
        return False
    i = escritura[0]["intentos"][0]
    return i.get("sqlstate") == "55P03" and i.get("estado") == "ROLLBACK_CONFIRMADO"


_G_SONDA_SQL = (
    "SELECT l.pid, l.granted, l.locktype, l.classid::bigint, l.objid::bigint, l.objsubid, l.mode, "
    "l.database = (SELECT oid FROM pg_database WHERE datname = current_database()) AS misma_base "
    "FROM pg_locks l WHERE l.pid = ANY(%s)")


def _g_tag(c, raiz: str) -> tuple:
    """Locktag esperado de la raiz OP22 (dos int4 reinterpretados como oid, incluidos los negativos)."""
    return tuple(c.execute("SELECT hashtext('gapto:OP22')::bigint & 4294967295, "
                           "hashtext(%s::uuid::text)::bigint & 4294967295", (raiz,)).fetchone())


def _g_sonda_espera(obs: dict, raiz: str) -> bool:
    """AN-2: P1 tiene CONCEDIDO el advisory de la raiz exacta; P2 lo espera (granted = false, mismo locktag,
    objsubid 2, ExclusiveLock, misma base), pg_blocking_pids(P2) = {P1} y P2 no espera ningun otro lock. Observacion
    fresca en autocommit (sin snapshot ni locks de negocio)."""
    p1, p2 = obs.get("pid1"), obs.get("pid2")
    if p1 is None or p2 is None:
        return False
    with psycopg.connect(h.dsn(), autocommit=True, connect_timeout=2) as c:
        tag = _g_tag(c, raiz)
        filas = c.execute(_G_SONDA_SQL, ([p1, p2],)).fetchall()
        bloqueadores = c.execute("SELECT pg_blocking_pids(%s)", (p2,)).fetchone()[0]
    adv = [f for f in filas if f[2] == "advisory" and (f[3], f[4]) == tag and f[5] == 2 and f[6] == "ExclusiveLock"
           and f[7]]
    concedido_p1 = [f for f in adv if f[0] == p1 and f[1]]
    espera_p2 = [f for f in adv if f[0] == p2 and not f[1]]
    otras_esperas_p2 = [f for f in filas if f[0] == p2 and not f[1] and f not in espera_p2]
    ok = bool(concedido_p1) and bool(espera_p2) and sorted(bloqueadores) == [p1] and not otras_esperas_p2
    obs.setdefault("sondeos", []).append({"t": time.monotonic(), "ok": ok, "bloqueadores": bloqueadores,
                                          "filas": [list(f) for f in filas]})
    return ok


def _g_control_bloqueo(obs: dict) -> dict:
    """Control INDEPENDIENTE de la sonda (M-T204-06): estado del backend de P2 en pg_stat_activity (espera de tipo Lock
    advisory en curso) y orden de las marcas (emision de P2 anterior a la acreditacion)."""
    with psycopg.connect(h.dsn(), autocommit=True, connect_timeout=2) as c:
        fila = c.execute("SELECT wait_event_type, wait_event, state FROM pg_stat_activity WHERE pid = %s",
                         (obs.get("pid2"),)).fetchone()
    return {"actividad_p2": fila, "orden_ok": obs.get("t_emision_p2") is not None
            and obs.get("t_acreditada") is not None and obs["t_emision_p2"] < obs["t_acreditada"]}


def _g_hilo(nombre: str, fn, obs: dict) -> threading.Thread:
    def cuerpo():
        try:
            obs[nombre] = fn()
        except BaseException as exc:   # AN-5: se propaga al test
            obs.setdefault("errores_hilo", []).append((nombre, repr(exc)))
    return threading.Thread(target=cuerpo, name=f"t204-{nombre}", daemon=True)


def _g_cerrar_hilos(obs: dict, hilos: list) -> None:
    """AN-5: join acotado; si alguno sigue vivo, se libera la barrera, se cancela el backend registrado (solo en la base
    desechable), segundo join comprobado; si aun vive: STOP."""
    for x in hilos:
        x.join(_G_JOIN_S)
    vivos = [x for x in hilos if x.is_alive()]
    if vivos:
        obs["liberar_p1"].set()
        with psycopg.connect(h.dsn(), autocommit=True, connect_timeout=2) as c:
            for p in (obs.get("pid1"), obs.get("pid2")):
                if p is not None:
                    c.execute("SELECT pg_cancel_backend(%s)", (p,))
        for x in vivos:
            x.join(_G_JOIN_S)
        if any(x.is_alive() for x in vivos):
            # AJ-A1C-06: no se reutilizan ni el proceso ni la base contaminados: se detiene TODA la ejecucion
            pytest.exit(f"STOP: hilo vivo tras cancelacion: {[x.name for x in vivos if x.is_alive()]}", returncode=3)


def _g_montaje(t, tmp_path, *, rama: str, sonda=None, lanzar_p2: bool = True, retener_s: float = 0.0) -> dict:
    """Montaje comun de (i) y (ii). P1 se retiene en antes_commit_exterior de su unidad de ESCRITURA; P2 marca la
    emision de su sentencia de la raiz (antes_sentencia). Devuelve el registro completo de la ejecucion."""
    owner, actor, _cli, cta, ahorro, iber, hogar = t
    sonda = sonda or _g_sonda_espera
    luz = _luz(owner, cta, iber)
    c = m.h.intencion(cta, importe="81.37", fecha_hecho="2026-10-07")
    c["prevision"] = m.bloque(owner, luz, True)
    hid = c["intencion_id"]
    prov1, prov2 = aj.Proveedor(), aj.Proveedor()
    reg1, reg2 = aj.registro(tmp_path / "reg1"), aj.registro(tmp_path / "reg2")
    cli1, cli2 = aj.cliente(owner, proveedor=prov1, registro=reg1), aj.cliente(owner, proveedor=prov2, registro=reg2)
    obs = {"p1_en_barrera": threading.Event(), "liberar_p1": threading.Event(), "errores_montaje": [],
           "luz": luz, "hid": hid, "cuerpo": c, "cli2": cli2, "reg1": reg1, "reg2": reg2}
    obs["t0"] = _g_recuentos()
    obs["t0_huella"] = _g_huella()
    obs["t0_prevision"] = _g_prevision_t0(owner, luz)
    assert aj.hechos(owner, hid) == 0                                    # T0: marcadora ausente

    def barrera(n, conexion, info):
        xid, pid = conexion.execute("SELECT pg_current_xact_id_if_assigned()::text, pg_backend_pid()").fetchone()
        if xid is None:
            return
        if "pid1" in obs:
            obs["errores_montaje"].append("segunda transaccion exterior de escritura en P1")
            return
        e = pet.actual()
        obs.update(pid1=pid, xid1=xid, t_barrera=time.monotonic(), p1_restante_en_barrera=e.restante())
        obs["p1_en_barrera"].set()
        if not obs["liberar_p1"].wait(max(0.0, e.restante() - 0.3)):
            obs["errores_montaje"].append("barrera de P1 vencida sin liberacion (montaje)")
        obs["p1_restante_al_liberar"] = e.restante()

    def marca_p2(n, conexion, sql):
        if "gapto:OP22" in sql and "t_emision_p2" not in obs:
            obs["pid2"], obs["req_p2"] = conexion.execute(
                "SELECT pg_backend_pid(), current_setting('gapto.request_id', true)").fetchone()
            obs["t_emision_p2"] = time.monotonic()

    def retorno_p2(n, conexion, sql, info):
        """AJ-A1C-02: retorno (adquisicion) o fallo (SQLSTATE) de la sentencia EXACTA de la raiz OP22 de P2."""
        if "gapto:OP22" in sql and "ret_raiz_p2" not in obs:
            obs["ret_raiz_p2"] = {"ok": info["ok"], "t": info["t"], "sqlstate": info["sqlstate"],
                                  "params": [str(x) for x in (info.get("params") or ())]}

    prov1.antes_commit_exterior = barrera
    prov2.antes_sentencia = marca_p2
    prov2.despues_sentencia = retorno_p2
    hilos = [_g_hilo("r1", lambda: cli1.post(m.GASTO, json=c, headers=h.AUTH), obs)]
    try:
        hilos[0].start()
        if not obs["p1_en_barrera"].wait(6.0):
            obs["errores_montaje"].append("P1 no llego a la barrera")
            return obs
        if lanzar_p2:
            hilos.append(_g_hilo("r2", lambda: cli2.post(m.GASTO, json=c, headers=h.AUTH), obs))
            hilos[1].start()
        limite = time.monotonic() + 6.0
        while time.monotonic() < limite:
            if "t_emision_p2" in obs and time.monotonic() - obs["t_emision_p2"] > _G_ESPERA_MAX_S:
                break
            if sonda(obs, hid):
                obs["t_acreditada"] = time.monotonic()
                obs["control"] = _g_control_bloqueo(obs)
                break
            threading.Event().wait(0.02)                                 # intervalo de sondeo (no causal)
        if "t_acreditada" not in obs:
            obs["errores_montaje"].append("NO EJERCITADO: espera de P2 en la raiz no acreditada")
            return obs
        if rama == "i":
            if retener_s:   # SOLO el discriminante de adquisicion tardia: se retrasa la liberacion tras acreditar
                threading.Event().wait(retener_s)
            obs["liberar_p1"].set()
        else:
            hilos[1].join(_G_JOIN_S)                                     # P2 termina mientras P1 sigue retenida
            obs["r2_antes_de_liberar"] = "r2" in obs
            ter2 = [e for e in aj.terminadas(reg2, m.GASTO)]
            obs["terminada_p2"] = ter2[-1] if ter2 else {}
            with psycopg.connect(h.dsn(), autocommit=True, connect_timeout=2) as k:
                fila = k.execute("SELECT state FROM pg_stat_activity WHERE pid = %s", (obs.get("pid2"),)).fetchone()
                obs["p2_estado_backend"] = fila[0] if fila else "CERRADA"    # cierre o IDLE real (AJ-A1C-02)
            # MANT-T204: T1 se FIJA dentro de la ventana (foto REPEATABLE READ: P1 retenida sin confirmar y P2 ya
            # terminada) y se CALCULA sobre esa misma foto despues de liberar P1. Asi el coste de la huella
            # completa, que crece con el volumen de la base, no consume el plazo de P1; el estado observado es
            # identico al de antes (T1 = estado con P1 retenida).
            foto = psycopg.connect(h.dsn(), connect_timeout=2)
            try:
                foto.isolation_level = psycopg.IsolationLevel.REPEATABLE_READ
                foto.execute("SELECT 1")                                 # la foto de T1 queda fijada aqui
                obs["t_foto_t1"] = time.monotonic()
                obs["liberar_p1"].set()
                obs["t1"] = _g_recuentos(foto)                           # T1 con P1 todavia retenida (foto)
                obs["t1_huella"] = _g_huella(foto)
                aud = [u["audit_request_id"] for u in obs["terminada_p2"].get("unidades", []) if not u["solo_lectura"]]
                obs["t1_marcadora"], obs["t1_auditoria_p2"] = _g_t1_owner(foto, owner, hid, aud[0] if aud else None)
            finally:
                foto.close()
    finally:
        obs["liberar_p1"].set()
        try:
            _g_cerrar_hilos(obs, hilos)
        finally:                                                         # AJ-A1C-06: limpieza aunque falle el cierre
            prov1.limpiar()
            prov2.limpiar()
    ter1 = aj.terminadas(reg1, m.GASTO)
    obs["terminada_p1"] = ter1[-1] if ter1 else {}
    return obs


def _g_volcar(rama: str, obs: dict) -> None:
    """Evidencia opcional (marcas, sondeos, PID, restantes): solo si GAPTO_T204_EVIDENCIA apunta a un directorio."""
    import os
    destino = os.getenv("GAPTO_T204_EVIDENCIA")
    if destino:
        claves = ("pid1", "pid2", "xid1", "t_barrera", "t_emision_p2", "t_acreditada", "t_foto_t1", "p1_restante_en_barrera",
                  "p1_restante_al_liberar", "control", "sondeos", "errores_montaje", "errores_hilo", "terminada_p1",
                  "terminada_p2", "p2_estado_backend", "t1_marcadora", "t1_auditoria_p2", "ret_raiz_p2",
                  "req_p2")
        datos = {k: obs.get(k) for k in claves}
        datos["status"] = [getattr(obs.get(k), "status_code", None) for k in ("r1", "r2")]
        with open(os.path.join(destino, f"t204_{rama}_{uuid.uuid4().hex[:8]}.json"), "w", encoding="utf-8") as f:
            json.dump(datos, f, ensure_ascii=False, indent=1, default=str)


def _g_comprobar_montaje(obs: dict, *, rama: str) -> None:
    _g_volcar(rama, obs)
    assert not obs.get("errores_hilo"), f"excepcion de hilo: {obs.get('errores_hilo')}"
    assert obs["errores_montaje"] == [], f"FALLO DE MONTAJE: {obs['errores_montaje']}"
    ctl = obs["control"]
    assert ctl["orden_ok"] and ctl["actividad_p2"] is not None and ctl["actividad_p2"][:2] == ("Lock", "advisory"), (
        f"control independiente del bloqueo: {ctl}")
    espera = obs["t_acreditada"] - obs["t_emision_p2"]
    assert espera <= _G_ESPERA_MAX_S, f"NO EJERCITADO: espera {espera}"
    # AJ-A1C-02: el limite de montaje se mide hasta la ADQUISICION (retorno de la sentencia exacta de la raiz de P2),
    # no hasta la deteccion; correlacion con la intencion (parametro de la raiz)
    ret = obs.get("ret_raiz_p2")
    assert ret is not None, "NO EJERCITADO: sin retorno de la sentencia de la raiz de P2"
    assert ret["params"] == [obs["hid"]], f"la sentencia observada no es la raiz de esta intencion: {ret}"
    if rama == "i":
        adquisicion = ret["t"] - obs["t_emision_p2"]
        assert ret["ok"], f"NO EJERCITADO: la raiz de P2 no se adquirio: {ret}"
        assert adquisicion <= _G_ESPERA_MAX_S, f"NO EJERCITADO: adquisicion de la raiz de P2 a los {adquisicion:.3f} s"
    else:
        assert not ret["ok"] and ret["sqlstate"] == "55P03", f"(ii) sin 55P03 en la sentencia de la raiz: {ret}"
    minimo = _G_P1_MIN_I_S if rama == "i" else _G_P1_MIN_II_S
    assert obs["p1_restante_al_liberar"] >= minimo, f"NO EJERCITADO: restante de P1 {obs['p1_restante_al_liberar']}"


def test_replay_concurrente_gasto_i_liberacion_dentro_del_plazo(t, tmp_path):
    """(i): P2 espera la raiz de P1 (acreditado en pg_locks), P1 se libera y confirma, P2 responde como replay:
    dos 200 [False, True], una sola realidad (T2 exacto), replay posterior con delta CERO (T3)."""
    owner, actor, _cli, cta, *_ = t
    obs = _g_montaje(t, tmp_path, rama="i")
    _g_comprobar_montaje(obs, rama="i")
    hid, luz = obs["hid"], obs["luz"]
    _g_respuesta(obs["r1"], hid, idempotente=False)
    _g_respuesta(obs["r2"], hid, idempotente=True)
    t1, t2 = obs["terminada_p1"], aj.ultima(obs["reg2"], m.GASTO)
    assert t1["desenlace"] == "CONFIRMADO" and t2["desenlace"] == "CONFIRMADO", (t1, t2)
    assert t1["fuera_de_plazo"] is False and t2["fuera_de_plazo"] is False, (t1, t2)           # AJ-A1C-02
    req2 = [u["audit_request_id"] for u in t2["unidades"] if not u["solo_lectura"]]
    assert obs["req_p2"] in req2, (obs["req_p2"], t2["unidades"])                              # PID/request de P2
    assert _g_delta(obs["t0"], _g_recuentos()) == _G_DELTA_T2
    ag = _g_agregado(owner, hid, luz)
    req1 = [u["audit_request_id"] for u in t1["unidades"] if not u["solo_lectura"]][0]
    _g_oraculo_t2(owner, actor, cta, luz, hid, ag, req1)
    _g_prevision_intacta(obs["t0_prevision"], ag["previsiones"][0])
    antes = _g_huella()
    _g_respuesta(obs["cli2"].post(m.GASTO, json=obs["cuerpo"], headers=h.AUTH), hid, idempotente=True)
    _g_sin_cambio_de_estado(antes, "T3 de (i)")                                                # T3


def test_replay_concurrente_gasto_ii_contencion_503_tiempo_agotado(t, tmp_path):
    """(ii): P1 retenida mas alla del lock_timeout A de P2: P2 503 TIEMPO_AGOTADO exacto (55P03 propio, rollback, un
    intento), T1 sin efectos de P2; P1 confirma (T2); reintento de P2 = replay (T3) y payload incompatible = 409 (T4)."""
    owner, actor, _cli, cta, *_ = t
    obs = _g_montaje(t, tmp_path, rama="ii")
    _g_comprobar_montaje(obs, rama="ii")
    hid, luz = obs["hid"], obs["luz"]
    assert obs["r2_antes_de_liberar"], "P2 no termino mientras P1 seguia retenida"
    assert _g_es_rama_ii(obs["r2"].status_code, obs["r2"].json(), obs["terminada_p2"]), (
        obs["r2"].text, obs["terminada_p2"])
    assert obs["p2_estado_backend"] in ("CERRADA", "idle"), f"P2 sin cierre/IDLE real: {obs['p2_estado_backend']}"
    req2 = [u["audit_request_id"] for u in obs["terminada_p2"]["unidades"] if not u["solo_lectura"]]
    assert req2 == [obs["req_p2"]], (obs["req_p2"], obs["terminada_p2"]["unidades"])           # PID/request de P2
    assert obs["terminada_p2"]["fuera_de_plazo"] is False, obs["terminada_p2"]
    assert obs["t1"] == obs["t0"] and obs["t1_marcadora"] == 0 and obs["t1_auditoria_p2"] == 0, (
        _g_delta(obs["t0"], obs["t1"]), obs["t1_marcadora"], obs["t1_auditoria_p2"])
    _g_sin_cambio_de_estado(obs["t0_huella"], "T1 de (ii)", obs["t1_huella"])                  # T1 = T0 (estado)
    _g_respuesta(obs["r1"], hid, idempotente=False)
    assert obs["terminada_p1"]["desenlace"] == "CONFIRMADO", obs["terminada_p1"]
    assert _g_delta(obs["t0"], _g_recuentos()) == _G_DELTA_T2
    ag = _g_agregado(owner, hid, luz)
    req1 = [u["audit_request_id"] for u in obs["terminada_p1"]["unidades"] if not u["solo_lectura"]][0]
    _g_oraculo_t2(owner, actor, cta, luz, hid, ag, req1)
    _g_prevision_intacta(obs["t0_prevision"], ag["previsiones"][0])
    assert obs["terminada_p1"]["fuera_de_plazo"] is False, obs["terminada_p1"]
    antes = _g_huella()
    _g_respuesta(obs["cli2"].post(m.GASTO, json=obs["cuerpo"], headers=h.AUTH), hid, idempotente=True)
    _g_sin_cambio_de_estado(antes, "T3 de (ii)")                                               # T3
    inc = dict(obs["cuerpo"], importe="82.00")
    inc["financiacion"] = m.h.propuesta_self_100("82.00")
    r4 = obs["cli2"].post(m.GASTO, json=inc, headers=h.AUTH)
    assert r4.status_code == 409 and _cod(r4) == "IDENTIDAD_REUTILIZADA_CON_OTRA_INTENCION", r4.text
    _g_sin_cambio_de_estado(antes, "T4 de (ii)")                                               # T4


def test_replay_concurrente_gasto_control_a_503_generico_no_es_rama_ii():
    """C-T204-a: un 503 generico, RESULTADO_NO_CONFIRMADO, 55P03 ajeno o un reintento autonomo NO satisfacen (ii)."""
    bueno = {"desenlace": "NO_GUARDADO", "persistencia": "NINGUNA", "unidades": [
        {"solo_lectura": False, "intentos": [{"sqlstate": "55P03", "estado": "ROLLBACK_CONFIRMADO"}]}]}
    assert _g_es_rama_ii(503, {"codigo": "TIEMPO_AGOTADO"}, bueno)
    assert not _g_es_rama_ii(503, {"codigo": "BACKEND_NO_DISPONIBLE"}, bueno)
    assert not _g_es_rama_ii(503, {"codigo": "RESULTADO_NO_CONFIRMADO"}, dict(bueno, desenlace="INDETERMINADO"))
    assert not _g_es_rama_ii(500, {}, bueno)
    otro = {"unidades": [{"solo_lectura": False, "intentos": [{"sqlstate": "57014", "estado": "ROLLBACK_CONFIRMADO"}]}]}
    assert not _g_es_rama_ii(503, {"codigo": "TIEMPO_AGOTADO"}, dict(bueno, **otro))
    dos = {"unidades": [{"solo_lectura": False, "intentos": [{"sqlstate": "40P01", "estado": "ROLLBACK_CONFIRMADO"},
                                                             {"sqlstate": "55P03", "estado": "ROLLBACK_CONFIRMADO"}]}]}
    assert not _g_es_rama_ii(503, {"codigo": "TIEMPO_AGOTADO"}, dict(bueno, **dos))


def test_replay_concurrente_gasto_control_b_payload_distinto_409_sin_efectos(t):
    """C-T204-b: misma intencion con otro cuerpo valido: 409 exacto y cero efectos (sin falso exito)."""
    owner, actor, cli, cta, ahorro, iber, hogar = t
    luz = _luz(owner, cta, iber)
    c = m.h.intencion(cta, importe="81.37", fecha_hecho="2026-10-07")
    c["prevision"] = m.bloque(owner, luz, True)
    _g_respuesta(cli.post(m.GASTO, json=c, headers=h.AUTH), c["intencion_id"], idempotente=False)
    antes = _g_recuentos()
    inc = dict(c, importe="82.00")
    inc["financiacion"] = m.h.propuesta_self_100("82.00")
    r = cli.post(m.GASTO, json=inc, headers=h.AUTH)
    assert r.status_code == 409 and _cod(r) == "IDENTIDAD_REUTILIZADA_CON_OTRA_INTENCION", r.text
    assert _g_recuentos() == antes


def test_replay_concurrente_gasto_control_c_comparador_t3_detecta_update_o_auditoria(t):
    """C-T204-c: el comparador T3 (agregado completo, sin normalizar) detecta un UPDATE de version o una auditoria
    adicional aunque no se duplique el hecho (alteracion SINTETICA en una copia del agregado, no en la base)."""
    owner, actor, cli, cta, ahorro, iber, hogar = t
    luz = _luz(owner, cta, iber)
    c = m.h.intencion(cta, importe="81.37", fecha_hecho="2026-10-07")
    c["prevision"] = m.bloque(owner, luz, True)
    cli.post(m.GASTO, json=c, headers=h.AUTH)
    ag = _g_agregado(owner, c["intencion_id"], luz)
    otra = json.loads(json.dumps(ag))
    otra["hechos_financieros"][0]["row_version"] += 1
    assert otra != ag
    otra = json.loads(json.dumps(ag))
    otra["auditoria"].append(dict(otra["auditoria"][0], id=str(uuid.uuid4())))
    assert otra != ag


def test_replay_concurrente_gasto_control_d_sonda_ausente_o_sin_solape_es_fallo_de_montaje(t, tmp_path):
    """C-T204-d y montaje sin solape (M-T204-06): sin sonda util (error de permisos) o sin P2 lanzada, el caso es FALLO
    DE MONTAJE / NO EJERCITADO, nunca PASS; no quedan hilos vivos y P1 confirma (liberada en finally)."""
    def sin_permiso(obs, raiz):
        raise PermissionError("sonda de locks sin permisos (simulado)")

    with pytest.raises(PermissionError):
        _g_montaje(t, tmp_path / "d1", rama="i", sonda=sin_permiso)
    obs = _g_montaje(t, tmp_path / "d2", rama="i", lanzar_p2=False)
    assert any("NO EJERCITADO" in e for e in obs["errores_montaje"]), obs["errores_montaje"]
    assert all(not x.name.startswith("t204-") for x in threading.enumerate() if x.is_alive()), "hilo vivo"


def test_replay_concurrente_gasto_control_e_deteccion_temprana_adquisicion_tardia(t, tmp_path):
    """AJ-A1C-02, discriminante: la espera de P2 se acredita pronto (< 2 s) pero P1 se libera mas tarde, de modo que P2
    ADQUIERE la raiz despues de 2 s (y antes de su lock_timeout de 3 s). El montaje debe declararlo NO EJERCITADO por
    la adquisicion, no aceptarlo por la deteccion. No es un benchmark: el retraso es la construccion del escenario."""
    obs = _g_montaje(t, tmp_path, rama="i", retener_s=_G_ESPERA_MAX_S + 0.3)
    assert obs.get("t_acreditada") is not None and obs["t_acreditada"] - obs["t_emision_p2"] <= _G_ESPERA_MAX_S, obs
    with pytest.raises(AssertionError, match="NO EJERCITADO: adquisicion de la raiz de P2"):
        _g_comprobar_montaje(obs, rama="i")


def test_replay_concurrente_gasto_control_f_vinculo_incompatible_409_sin_cambio(t):
    """AJ-A1C-05 (oraculo del mutante M-T204-05): replay de la MISMA intencion con un vinculo INCOMPATIBLE (otra
    prevision) o SIN el componente de prevision no es un replay: 409 IDENTIDAD_REUTILIZADA_CON_OTRA_INTENCION y cero
    cambio de estado (huella completa)."""
    owner, actor, cli, cta, ahorro, iber, hogar = t
    luz = _luz(owner, cta, iber)
    otra = m.prevision(owner, "Electricidad (otra)", desde="2026-10-01", hasta="2026-10-05", importe="74.00",
                       tercero=iber, cuenta_salida=cta)
    c = m.h.intencion(cta, importe="81.37", fecha_hecho="2026-10-07")
    c["prevision"] = m.bloque(owner, luz, True)
    _g_respuesta(cli.post(m.GASTO, json=c, headers=h.AUTH), c["intencion_id"], idempotente=False)
    antes = _g_huella()
    incompatible = dict(c, prevision=m.bloque(owner, otra, True))
    r = cli.post(m.GASTO, json=incompatible, headers=h.AUTH)
    assert r.status_code == 409 and _cod(r) == "IDENTIDAD_REUTILIZADA_CON_OTRA_INTENCION", r.text
    _g_sin_cambio_de_estado(antes, "vinculo incompatible")
    incompleto = {k: v for k, v in c.items() if k != "prevision"}
    r = cli.post(m.GASTO, json=incompleto, headers=h.AUTH)
    assert r.status_code == 409 and _cod(r) == "IDENTIDAD_REUTILIZADA_CON_OTRA_INTENCION", r.text
    _g_sin_cambio_de_estado(antes, "compuesto sin prevision")
