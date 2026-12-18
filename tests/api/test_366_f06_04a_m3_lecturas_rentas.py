# ============================================================
# GAPTO MOBILE 2027
# Fichero: test_366_f06_04a_m3_lecturas_rentas.py
# Ruta: tests/api/test_366_f06_04a_m3_lecturas_rentas.py
# Descripcion: F06-04a M3 F1 (mandato 0e9c3045…, contrato M3 v0.4 cc3e8185… §2, §3, §4, §7.1-§7.3 y §9.2-§9.9): lecturas
#   de rentas, admision del gesto, errores tipados E-M3-01/02, L-ACT y frontera de exposicion. Cliente HTTP real como
#   gapto_runtime con RLS. Toda lectura comprueba que el estado persistido (huella completa) es IDENTICO antes y despues.
#   - L-REN-01: rama_cierre exhaustiva (COBRADA frente a PERDONADA, NO_COBRADA, CANCELADA_POR_TERMINACION con vinculo a
#     la transicion concreta frente a CANCELADA_OTRA, con oraculo de otra operacion posterior sobre la misma regla),
#     cubierto/queda, ultima_cuenta_cobro (ultimo registrado, retrofechado, relacion ambigua -> null sin retroceder),
#     D3/D4 INCONSISTENTE sin acciones, contrato finalizado con prevision anterior abierta cobrable.
#   - L-REN-03: positivos W2 y W3 sin obligaciones; cada igualdad de W2, obligacion positiva de W3, perdida de
#     elegibilidad, cambio de saldo, saldo parcial, no vencida, cambio de dia funcional; ORACULO DIFERENCIAL con el
#     escritor (lo admisible cobra; lo rechazado por el nucleo da el MISMO codigo al cobrar) y guarda ESTRUCTURAL del
#     nucleo comun (cobro.evaluar_cobro).
#   - L1 (R-20 literal, supresion por aniversario, Completa la renta legitima), L2, L-CTA, L-REN-02 (D1, D5a no) y
#     L-ACT; E-M3-01 (409 solo cuenta propia SIN_CAPACIDAD) y E-M3-02 (detalle con fechas, tras autorizar).
#   - Frontera (X-01, §9.7): flag apagado -> rutas 404 y ampliaciones ausentes (ni la clave); v1 intacta.
#   - modo W3 -> W2 en el replay sin cambio visible; recuperacion (W6 primero, orden inverso).
# Version: 0.3.0 (F06 0912L A1 · disposicion nominal D4 v1.0, decision 11d-3, dictamen 21 AJ-D21-07/08): desde la 0357
#   D4 no es representable. El oraculo D4 de L-REN-01/L-REN-03 pasa a (i) rechazo fisico del montaje (23505 en
#   ux_contratos__regla_renta) y (ii) defensa en profundidad a nivel de SERVICIO (las MISMAS operaciones de lectura de
#   las rutas, lecturas.renta_de_contrato y lecturas.admision_cobro, por la UnidadDeTrabajo en la MISMA conexion y
#   transaccion que suprime el indice; laboratorio de test_341). D3 queda en un test propio por HTTP, con aserciones
#   independientes (el antiguo «d3_y_d4» solo montaba D4). Contrato funcional sin cambios.
# Version: 0.2.0 (F06-04a M3 noche 07→08, mandato f65023a8…, contrato v0.4.1 §9.12 D-M3-08): A2 «Vivienda / Tu parte»
#   (campos aditivos de L-REN-01): tu parte por la titularidad en la FECHA ESPERADA de cada ocurrencia (no la de hoy) y
#   vivienda/tu parte nulos con la titularidad no determinada.
# Version: 0.1.0 (F06-04a M3, mandato 0e9c3045…)
# ============================================================

from __future__ import annotations

import ast
import datetime as dt
import decimal
import json
import pathlib
import uuid

import pytest

import f05_05_helpers as x5
import f06_01_b1_helpers as b
import f06_02_03_helpers as c
import test_340_f06_04a_m2_b1_alta_renta as b1
import test_341_f06_04a_m2_b2_gr as gr
import test_342_f06_04a_m2_b3_cobro as b3
import test_343_f06_04a_m2_b4_perdon as b4
import test_352_f06_04a_m2_b8_terminacion as b8
import vs01_api_helpers as h

D = decimal.Decimal
RAIZ = pathlib.Path(__file__).resolve().parents[2]
DIC, ENE, FEB, MAR = dt.date(2026, 12, 1), dt.date(2027, 1, 1), dt.date(2027, 2, 1), dt.date(2027, 3, 1)


def renta(cli, kid):
    return cli.get(f"/v1/contratos/{kid}/renta", headers=h.AUTH)


def admision(cli, pid):
    return cli.get(f"/v1/previsiones/{pid}/cobro-renta/admision", headers=h.AUTH)


def ok(r) -> dict:
    assert r.status_code == 200, r.text
    return r.json()


def leer_sin_cambios(cli, url: str) -> dict:
    antes = c.huella()
    r = cli.get(url, headers=h.AUTH)
    assert c.huella() == antes, f"{url}: la lectura modifico el estado"
    return ok(r)


def fila(cuerpo: dict, pid) -> dict:
    return next(p for p in cuerpo["previsiones"] if p["id"] == str(pid))


# ================================================================== L-REN-01
def test_l_ren_01_forma_sin_cambios_y_acciones():
    m = b3.M()
    cli = m.cliente("2026-12-02T10:00:00")
    r = leer_sin_cambios(cli, f"/v1/contratos/{m.kid}/renta")
    assert r["estado_renta"] == "OK" and r["codigo_inconsistencia"] is None and r["dia_funcional"] == "2026-12-02"
    assert r["acciones"] == ["PRORROGAR", "TERMINAR"] and r["regla"]["importe"] == "380.00"
    assert r["regla"]["importe_medio_mes"] == "190.00" and r["ultima_cuenta_cobro"] is None
    d = fila(r, m.prevision(DIC))
    assert (d["clave_mes"], d["fecha_esperada"], d["importe_esperado"], d["cubierto"], d["queda"], d["tipo"],
            d["rama_cierre"], d["estado"]) == ("2026-12", "2026-12-01", "380.00", "0.00", "380.00", "MES", None, "ABIERTA")
    assert d["acciones"] == ["COBRAR", "NO_COBRADA"] and d["vencida"] is True
    assert fila(r, m.prevision(ENE))["vencida"] is False


def test_l_ren_01_cobrada_frente_a_perdonada_y_no_cobrada():
    m = b3.M()
    cli = m.cliente("2027-02-02T10:00:00")
    ok(m.cobrar(cli, m.prevision(DIC), m.comp, "380.00", "2027-01-02"))           # cobro integro ordinario
    ok(m.cobrar(cli, m.prevision(ENE), m.comp, "100.00", "2027-01-15"))           # parcial ...
    parcial = fila(ok(renta(cli, m.kid)), m.prevision(ENE))
    assert (parcial["rama_cierre"], parcial["cubierto"], parcial["queda"]) == (None, "100.00", "280.00")
    assert parcial["acciones"] == ["COBRAR", "PERDONAR"]
    ok(b4.perdonar(m, cli, m.prevision(ENE), "No paga el resto"))                # ... y perdon (REALIZADA por menos)
    ok(b4.perdonar(m, cli, m.prevision(FEB), "Mes perdido"))                     # sin cobros: OMITIDA (W4)
    r = ok(renta(cli, m.kid))
    assert fila(r, m.prevision(DIC))["rama_cierre"] == "COBRADA"
    assert fila(r, m.prevision(ENE))["rama_cierre"] == "PERDONADA"
    assert fila(r, m.prevision(FEB))["rama_cierre"] == "NO_COBRADA"
    assert all(fila(r, m.prevision(x))["acciones"] == [] for x in (DIC, ENE, FEB))


def _terminar_en_enero(m):
    cli = m.cliente("2027-02-02T10:00:00")
    ok(b8.terminar(cli, m, "2027-01-31"))
    return cli


def test_l_ren_01_cancelada_por_terminacion_con_vinculo_y_otra_operacion_posterior():
    m = b3.M()
    cli = _terminar_en_enero(m)
    # Otra operacion POSTERIOR sobre la misma regla (W4 de diciembre): no cambia la atribucion de las canceladas.
    ok(b4.perdonar(m, cli, m.prevision(DIC), "Mes perdido"))
    r = ok(renta(cli, m.kid))
    assert fila(r, m.prevision(FEB))["rama_cierre"] == "CANCELADA_POR_TERMINACION"
    assert fila(r, m.prevision(MAR))["rama_cierre"] == "CANCELADA_POR_TERMINACION"
    assert fila(r, m.prevision(DIC))["rama_cierre"] == "NO_COBRADA"
    assert r["acciones"] == []                                                    # terminado: ni prorrogar ni terminar


def test_l_ren_01_cancelada_sin_vinculo_con_w6_es_cancelada_otra():
    # Contrato terminado (W6 cancela feb..jun) y una cancelacion de ENERO por OTRA causa (dato de recalculo, con otra
    # request_id): nunca se atribuye a W6 por inferencia aunque el contrato este terminado.
    m = b3.M()
    cli = _terminar_en_enero(m)
    pid = m.prevision(ENE)
    otra = uuid.uuid4()
    h.como_owner(m.owner, "UPDATE gapto.previsiones SET estado = 'CANCELADA', recalculo_automatico = false WHERE id = %s", (pid,))
    # Auditoria de esa transicion: copia de una fila real de cancelacion con OTRA request_id y otro registro.
    cols = [x for (x,) in h.leer(m.owner, "SELECT column_name FROM information_schema.columns WHERE table_schema = "
                                          "'gapto' AND table_name = 'auditoria' AND column_name NOT IN ('id', "
                                          "'created_at', 'registro_id', 'request_id') ORDER BY ordinal_position")]
    fuente = h.leer(m.owner, "SELECT id FROM gapto.auditoria WHERE tabla = 'previsiones' AND registro_id = %s AND "
                             "datos_despues->>'estado' = 'CANCELADA'", (m.prevision(FEB),))[0][0]
    lista = ", ".join(cols)
    h.como_owner(m.owner, f"INSERT INTO gapto.auditoria ({lista}, registro_id, request_id) SELECT {lista}, %s, %s "
                          "FROM gapto.auditoria WHERE id = %s", (pid, otra, fuente))
    r = ok(renta(cli, m.kid))
    assert fila(r, pid)["rama_cierre"] == "CANCELADA_OTRA"
    assert fila(r, m.prevision(FEB))["rama_cierre"] == "CANCELADA_POR_TERMINACION"


def test_l_ren_01_contrato_finalizado_con_prevision_anterior_abierta_sigue_cobrable():
    m = b3.M()
    cli = _terminar_en_enero(m)
    d = fila(ok(renta(cli, m.kid)), m.prevision(DIC))
    assert d["estado"] == "ABIERTA" and d["rama_cierre"] is None and "COBRAR" in d["acciones"]
    ok(m.cobrar(cli, m.prevision(DIC), m.comp, "380.00", "2027-01-20"))            # E2: sigue cobrable


def test_l_ren_01_ultima_cuenta_por_registro_retrofechado():
    m = b3.M()
    otra = h.crear_cuenta(m.owner, [(m.yo, 50), (m.actor["Simon"], 50)])
    cli = m.cliente("2027-01-10T10:00:00")
    ok(m.cobrar(cli, m.prevision(ENE), m.comp, "380.00", "2027-01-05"))
    ok(m.cobrar(cli, m.prevision(DIC), otra, "380.00", "2026-12-03"))             # retrofechado, registrado DESPUES
    assert ok(renta(cli, m.kid))["ultima_cuenta_cobro"]["cuenta_id"] == str(otra)


def test_l_ren_01_ultima_cuenta_ambigua_es_null_sin_retroceder():
    m = b3.M()
    otra = h.crear_cuenta(m.owner, [(m.yo, 50), (m.actor["Simon"], 50)])
    cli = m.cliente("2027-01-10T10:00:00")
    ok(m.cobrar(cli, m.prevision(DIC), m.comp, "380.00", "2026-12-03"))            # anterior, cuenta inequivoca
    ult = uuid.UUID(ok(m.cobrar(cli, m.prevision(ENE), m.comp, "380.00", "2027-01-05"))["hecho_id"])
    # Dato: el ultimo cobro queda conciliado tambien con un movimiento de OTRA cuenta (relacion ambigua).
    mov = uuid.uuid4()
    h.como_owner(m.owner, "INSERT INTO gapto.movimientos_tesoreria (id, cuenta_id, fecha_movimiento, importe, "
                          "clase_movimiento, descripcion, confirmado_at) VALUES (%s, %s, DATE '2027-01-05', 0.01, "
                          "'OPERACION', 'ambigua', CURRENT_TIMESTAMP)", (mov, otra))
    h.como_owner(m.owner, "INSERT INTO gapto.hecho_movimientos_tesoreria (id, hecho_id, movimiento_tesoreria_id, "
                          "importe_asignado) VALUES (%s, %s, %s, 0.01)", (uuid.uuid4(), ult, mov))
    assert ok(renta(cli, m.kid))["ultima_cuenta_cobro"] is None                   # nunca la del cobro de diciembre


def _otro_contrato(m, etiqueta: str) -> dict:
    return c.crear_firmado(m.cli, m.propiedad, c.tercero(m.cli, "Otra"), habitacion=3, inicio="2026-12-01",
                           fecha_fin_prevista="2027-06-30", nombre=f"{etiqueta}-{uuid.uuid4().hex[:4]}")


def test_l_ren_01_d3_inconsistente_sin_acciones():
    # D3 (representable con la 0357): un contrato apunta a una regla cuyo origen no es ese contrato.
    m = b3.M()
    cli = m.cliente("2026-12-02T10:00:00")
    otro = _otro_contrato(m, "D3")
    regla_d3, pid_d3 = gr.regla_ingreso(m.owner)                      # regla sin origen, de nadie mas
    h.como_owner(m.owner, "UPDATE gapto.contratos SET regla_renta_id = %s WHERE entidad_id = %s", (regla_d3, otro["id"]))
    r = leer_sin_cambios(cli, f"/v1/contratos/{otro['id']}/renta")
    assert r["estado_renta"] == "INCONSISTENTE" and r["codigo_inconsistencia"] == "D3" and r["acciones"] == []
    assert r["previsiones"] and all(p["acciones"] == [] for p in r["previsiones"])
    a = ok(admision(cli, pid_d3))
    assert a["admisible"] is False and a["motivo"] == "INCONSISTENTE" and a["propuesta"] is None
    assert leer_sin_cambios(cli, f"/v1/contratos/{m.kid}/renta")["estado_renta"] == "OK"   # el D1 vecino, intacto


def test_l_ren_01_d4_rechazo_fisico():
    # Desde la 0357 el montaje de D4 lo rechaza la base (23505 en ux_contratos__regla_renta); la lectura sigue OK.
    m = b3.M()
    cli = m.cliente("2026-12-02T10:00:00")
    otro = _otro_contrato(m, "D4")
    antes = c.huella()
    gr.montar_d4_rechazado(m.owner, m.regla, otro["id"])
    assert c.huella() == antes
    assert leer_sin_cambios(cli, f"/v1/contratos/{m.kid}/renta")["estado_renta"] == "OK"
    assert ok(renta(cli, otro["id"]))["estado_renta"] == "SIN_RENTA"


def test_l_ren_01_d4_defensa_en_profundidad_misma_transaccion():
    # L-REN-01 y L-REN-03 con D4 montado e indice suprimido en la MISMA conexion y transaccion (nivel de servicio:
    # la misma operacion que ejecuta la ruta, por la UnidadDeTrabajo; HTTP abriria otra conexion).
    from app.alquileres import lecturas as lect

    m = b3.M()
    reloj = x5.reloj("2026-12-02T10:00:00")
    otro = _otro_contrato(m, "D4")
    pid = m.prevision(DIC)
    antes = c.huella()
    with gr.laboratorio_d4(m.owner, m.regla, otro["id"]) as conn:
        unidad = gr.unidad_en(conn)
        unidad.ejecutar(gr.ctx(m.owner), lambda s: gr.rol_y_contexto(s, m.owner), nombre="laboratorio D4 rol")
        h0 = gr.huella_en(conn)
        for kid in (m.kid, uuid.UUID(otro["id"])):
            r = unidad.ejecutar(gr.ctx(m.owner), lambda s, k=kid: lect.renta_de_contrato(s, k, reloj),
                                nombre="F06-04a M3 L-REN-01")
            obtenido = (r["estado_renta"], r["codigo_inconsistencia"], r["acciones"],
                        [p["acciones"] for p in r["previsiones"] if p["acciones"]])
            assert obtenido == ("INCONSISTENTE", "D4", [], []), f"fail-closed D4 incumplido en L-REN-01: {obtenido}"
        a = unidad.ejecutar(gr.ctx(m.owner), lambda s: lect.admision_cobro(s, pid, reloj), nombre="F06-04a M3 L-REN-03")
        obtenido = None if a is None else (a["admisible"], a["motivo"], a["propuesta"])
        assert obtenido == (False, "INCONSISTENTE", None), f"fail-closed D4 incumplido en L-REN-03: {obtenido}"
        assert gr.huella_en(conn) == h0, "fail-closed D4 incumplido: la lectura escribio"
    assert c.huella() == antes


def test_l_ren_01_sin_renta_y_ajeno_indistinguible_de_inexistente():
    m = b3.M()
    cli = m.cliente("2026-12-02T10:00:00")
    sin = c.crear_firmado(m.cli, m.propiedad, c.tercero(m.cli, "Sin"), habitacion=3, inicio="2026-12-01",
                          fecha_fin_prevista="2027-06-30", nombre=f"S-{uuid.uuid4().hex[:4]}")
    r = ok(renta(cli, sin["id"]))
    assert (r["estado_renta"], r["regla"], r["previsiones"]) == ("SIN_RENTA", None, [])
    otro = b3.M()                                                                 # otro tenant
    ajeno = renta(cli, otro.kid)
    inexistente = renta(cli, uuid.uuid4())
    assert ajeno.status_code == inexistente.status_code == 404 and ajeno.json() == inexistente.json()
    assert ajeno.json()["codigo"] == "AGREGADO_NO_ENCONTRADO"
    # Control positivo: el propietario si la ve.
    assert renta(otro.cliente("2026-12-02T10:00:00"), otro.kid).status_code == 200


def test_a2_vivienda_hoy_y_tu_parte_por_el_periodo_de_cada_ocurrencia():
    # Vivienda 50/50 hasta el 01-01; desde el 02-01, 70/30. Hoy 02-02: la vivienda se ve 70/30; diciembre y enero (fecha
    # esperada 01-01) cuentan 50 %; febrero, 70 %.
    m = b3.M(cambios=[("2027-01-02", (("yo", "70"), ("Simon", "30")))])
    r = leer_sin_cambios(m.cliente("2027-02-02T10:00:00"), f"/v1/contratos/{m.kid}/renta")
    assert sorted((x["nombre"], x["porcentaje"], x["propio"]) for x in r["vivienda"]["partes"]) == [
        ("Simon", "30.0000", False), ("Tú", "70.0000", True)]
    assert r["vivienda"]["propiedad_id"] == str(m.propiedad) and r["vivienda"]["nombre"]
    assert [fila(r, m.prevision(x))["tu_parte"] for x in (DIC, ENE, FEB)] == ["190.00", "190.00", "266.00"]


def test_a2_titularidad_no_determinada_vivienda_y_tu_parte_nulos():
    # Vivienda cuya titularidad empieza el 02-12: hoy (01-12) y la ocurrencia de diciembre (01-12) no estan determinadas.
    m = b3.M()
    cli = m.cliente("2026-12-03T10:00:00")
    prop = b.crear(cli, b.alta(b.compartida([b.yo("50"), b.de(m.terceros["Simon"], "50")], desde="2026-12-02"),
                               habitaciones=4, nombre=f"Tardia {uuid.uuid4().hex[:4]}"))
    k = c.crear_firmado(cli, uuid.UUID(prop["id"]), c.tercero(cli, "Inquilina 2"), habitacion=1,
                        inicio="2026-12-01", fecha_fin_prevista="2027-06-30", nombre=f"T-{uuid.uuid4().hex[:4]}")
    b1.ok(b1.renta(cli, k["id"], "300.00"))
    r = ok(renta(m.cliente("2026-12-01T10:00:00"), k["id"]))
    assert r["estado_renta"] == "OK" and r["vivienda"] is None
    por_mes = {p["clave_mes"]: p["tu_parte"] for p in r["previsiones"]}
    assert por_mes["2026-12"] is None and por_mes["2027-01"] == "150.00"


# ================================================================== L-REN-03 (admision) y nucleo comun
def _con_cobro_previo(**kw):
    """Escena con diciembre cobrado (ultima cuenta = comp) y enero vencido al consultar el 02-01."""
    m = b3.M(**kw)
    cli = m.cliente("2026-12-02T10:00:00")
    ok(m.cobrar(cli, m.prevision(DIC), m.comp, "380.00", "2026-12-02"))
    return m, m.cliente("2027-01-02T10:00:00")


def test_l_ren_03_positivo_w2_sin_cambios_y_propuesta_exacta():
    m, cli = _con_cobro_previo()
    pid = m.prevision(ENE)
    a = leer_sin_cambios(cli, f"/v1/previsiones/{pid}/cobro-renta/admision")
    assert a["admisible"] is True and a["motivo"] is None and a["modo_previsto"] == "W2"
    assert a["obligaciones_previstas"] == [] and a["dia_funcional"] == "2027-01-02"
    assert a["propuesta"] == {"prevision_id": str(pid), "row_version": m.version(pid), "importe": "380.00",
                              "fecha": "2027-01-02", "cuenta_id": str(m.comp),
                              "cuenta_nombre": a["propuesta"]["cuenta_nombre"]}


def test_l_ren_03_positivo_w3_sin_obligaciones():
    m = b3.M(partes=(("yo", "100"),), cuenta_comp=[])
    cli = m.cliente("2026-12-02T10:00:00")
    ok(m.cobrar(cli, m.prevision(DIC), m.mia, "380.00", "2026-12-02"))
    a = ok(admision(m.cliente("2027-01-02T10:00:00"), m.prevision(ENE)))
    assert a["admisible"] is True and a["modo_previsto"] == "W3" and a["obligaciones_previstas"] == []


def test_l_ren_03_w3_con_obligacion_positiva_no_es_admisible():
    m = b3.M(cuenta_comp=[])
    cli = m.cliente("2026-12-02T10:00:00")
    ok(m.cobrar(cli, m.prevision(DIC), m.mia, "380.00", "2026-12-02", obligaciones=[("Simon", "190.00")]))
    a = ok(admision(m.cliente("2027-01-02T10:00:00"), m.prevision(ENE)))
    assert a["admisible"] is False and a["motivo"] == "CON_OBLIGACIONES" and a["modo_previsto"] == "W3"
    assert [(o["importe"], o["propio"], o["nombre"]) for o in a["obligaciones_previstas"]] == [("190.00", False, "Simon")]


def test_l_ren_03_igualdad_en_la_fecha_del_cobro():
    # Diciembre cobrado en la cuenta 50/50; desde el 02-01 la vivienda es 70/30: hoy (03-01) la cuenta ya no coincide.
    m, _ = _cobro_distinto()
    a = ok(admision(m.cliente("2027-01-03T10:00:00"), m.prevision(ENE)))
    assert a["admisible"] is False and a["motivo"] == "CUENTA_REPARTO_DISTINTO"


def test_l_ren_03_igualdad_en_el_periodo():
    # Enero (periodo 01-01) 50/50; desde el 02-01, 60/40; la ultima cuenta (cobro de febrero) es 60/40 = hoy.
    m, cli = _periodo_distinto()
    a = ok(admision(cli, m.prevision(ENE)))
    assert a["admisible"] is False and a["motivo"] == "REPARTO_PERIODO_DISTINTO"


def test_l_ren_03_motivos_de_la_lectura():
    m, cli = _con_cobro_previo()
    assert ok(admision(cli, m.prevision(FEB)))["motivo"] == "NO_VENCIDA"         # anticipo: abre el formulario
    ok(m.cobrar(cli, m.prevision(ENE), m.comp, "100.00", "2027-01-02"))
    a = ok(admision(cli, m.prevision(ENE)))
    assert a["motivo"] == "COBRO_PARCIAL" and a["queda"] == "280.00" and a["propuesta"]["importe"] == "280.00"
    assert ok(admision(cli, m.prevision(DIC)))["motivo"] == "NO_ABIERTA"
    nueva = b3.M()
    sin = ok(admision(nueva.cliente("2026-12-02T10:00:00"), nueva.prevision(DIC)))
    assert sin["motivo"] == "SIN_CUENTA_PREVIA" and sin["propuesta"] is None


def test_l_ren_03_cambio_de_dia_funcional_y_de_version():
    m, cli = _con_cobro_previo()
    pid = m.prevision(ENE)
    a1 = ok(admision(m.cliente("2027-01-02T22:59:00"), pid))
    a2 = ok(admision(m.cliente("2027-01-03T00:30:00"), pid))
    assert (a1["dia_funcional"], a1["propuesta"]["fecha"]) != (a2["dia_funcional"], a2["propuesta"]["fecha"])
    antes = a2["propuesta"]["row_version"]
    ok(m.cobrar(cli, pid, m.comp, "50.00", "2027-01-02"))
    a3 = ok(admision(cli, pid))
    assert a3["propuesta"]["row_version"] != antes and a3["propuesta"]["importe"] == "330.00"


def test_l_ren_03_perdida_de_elegibilidad_e_m3_01():
    m, cli = _con_cobro_previo()
    h.como_owner(m.owner, "DELETE FROM gapto.cuenta_capacidades WHERE cuenta_id = %s AND capacidad_codigo = "
                          "'RECIBIR_INGRESO'", (m.comp,))
    a = ok(admision(cli, m.prevision(ENE)))
    assert a["admisible"] is False and a["motivo"] == "CUENTA_SIN_CAPACIDAD"


def test_l_ren_03_ajena_inexistente_y_generica_indistinguibles():
    m, cli = _con_cobro_previo()
    otro = b3.M()
    _, generica = gr.regla_ingreso(m.owner)
    r = [admision(cli, x) for x in (otro.prevision(DIC), uuid.uuid4(), generica)]
    assert {x.status_code for x in r} == {404} and r[0].json() == r[1].json() == r[2].json()


# ------------------------------------------------------------------ oraculo diferencial admision <-> escritor
ESCENAS = {
    "w2_admisible": lambda: _con_cobro_previo(),
    "periodo_distinto": lambda: _periodo_distinto(),
    "cobro_distinto": lambda: _cobro_distinto(),
    "sin_capacidad": lambda: _sin_capacidad(),
    "w3_con_obligacion": lambda: _w3_con_obligacion(),
}


def _periodo_distinto():
    m = b3.M(cambios=[("2027-01-02", (("yo", "60"), ("Simon", "40")))], cuenta_comp=[("yo", 60), ("Simon", 40)])
    cli = m.cliente("2027-02-03T10:00:00")
    ok(m.cobrar(cli, m.prevision(FEB), m.comp, "380.00", "2027-02-03"))
    m._objetivo = ENE
    return m, cli


def _cobro_distinto():
    m = b3.M(cambios=[("2027-01-02", (("yo", "70"), ("Simon", "30")))])
    ok(m.cobrar(m.cliente("2026-12-02T10:00:00"), m.prevision(DIC), m.comp, "380.00", "2026-12-02"))
    return m, m.cliente("2027-01-03T10:00:00")


def _sin_capacidad():
    m, cli = _con_cobro_previo()
    h.como_owner(m.owner, "DELETE FROM gapto.cuenta_capacidades WHERE cuenta_id = %s AND capacidad_codigo = "
                          "'RECIBIR_INGRESO'", (m.comp,))
    return m, cli


def _w3_con_obligacion():
    m = b3.M(cuenta_comp=[])
    ok(m.cobrar(m.cliente("2026-12-02T10:00:00"), m.prevision(DIC), m.mia, "380.00", "2026-12-02",
                obligaciones=[("Simon", "190.00")]))
    return m, m.cliente("2027-01-02T10:00:00")


@pytest.mark.parametrize("escena", sorted(ESCENAS))
def test_oraculo_diferencial_admision_y_escritor(escena):
    """La admision y el escritor usan el MISMO nucleo: lo admisible cobra con la propuesta exacta (obligaciones = []);
    lo que el nucleo rechaza, el escritor lo rechaza con el MISMO codigo al cobrar con la propuesta."""
    m, cli = ESCENAS[escena]()
    pid = m.prevision(getattr(m, "_objetivo", ENE))
    a = ok(admision(cli, pid))
    p = a["propuesta"]
    assert p is not None
    r = m.cobrar(cli, pid, p["cuenta_id"], p["importe"], p["fecha"], version=p["row_version"])
    if a["admisible"]:
        cuerpo = ok(r)
        assert cuerpo["obligaciones"] == [] and cuerpo["modo"] == a["modo_previsto"]
    elif a["motivo"] == "CON_OBLIGACIONES":
        assert r.json()["codigo"] == "OBLIGACION_COTITULAR_REQUERIDA"
        esperadas = {(o["actor_id"], o["importe"]) for o in r.json()["detalle"]["esperadas"]}
        assert esperadas == {(o["actor_id"], o["importe"]) for o in a["obligaciones_previstas"]}
    else:
        assert r.status_code in (409, 422) and r.json()["codigo"] == a["motivo"], (a, r.text)


def test_guarda_estructural_nucleo_comun_de_validacion():
    """AJ-M3-09 (a): la admision y W2/W3 llaman a cobro.evaluar_cobro; las reglas no existen en ningun otro modulo."""
    def llamadas(fichero: str, funcion: str) -> set[str]:
        arbol = ast.parse((RAIZ / fichero).read_text(encoding="utf-8"))
        f = next(n for n in ast.walk(arbol) if isinstance(n, ast.FunctionDef) and n.name == funcion)
        return {(n.func.attr if isinstance(n.func, ast.Attribute) else getattr(n.func, "id", ""))
                for n in ast.walk(f) if isinstance(n, ast.Call)}

    assert "evaluar_cobro" in llamadas("backend/app/alquileres/lecturas.py", "admision_cobro")
    assert "evaluar_cobro" in llamadas("backend/app/alquileres/cobro.py", "cobrar_renta")
    nucleo = ("REPARTO_PERIODO_DISTINTO", "CUENTA_REPARTO_DISTINTO", "_obligaciones_debidas", "motivo_cuenta(",
              "COBRO_SIN_PARTICIPACION_PROPIA", "TITULARIDAD_NO_DETERMINADA")
    for fichero in (RAIZ / "backend/app").rglob("*.py"):
        rel = fichero.relative_to(RAIZ).as_posix()
        if rel in ("backend/app/alquileres/cobro.py", "backend/app/alquileres/errores.py"):
            continue
        texto = fichero.read_text(encoding="utf-8")
        if rel == "backend/app/alquileres/lecturas.py":
            assert not any(x in texto for x in nucleo), "la admision no puede reconstruir reglas del escritor"
    funciones = [n.name for n in ast.walk(ast.parse((RAIZ / "backend/app/alquileres/cobro.py").read_text(encoding="utf-8")))
                 if isinstance(n, ast.FunctionDef)]
    assert funciones.count("evaluar_cobro") == 1


# ================================================================== L1 tareas (R-20)
def tareas(cli):
    return ok(cli.get("/v1/alquileres/tareas", headers=h.AUTH))["tareas"]


def _fin(m, iso):
    return [t for t in tareas(m.cliente(iso)) if t["tipo"] == "FIN_CONTRATO" and t["contrato_id"] == str(m.kid)]


def test_l1_fin_de_contrato_dias_exactos_r20():
    m = b3.M(inicio="2026-12-01", fin="2027-06-30")                              # aniversario 01-12 (no suprime)
    assert _fin(m, "2027-04-30T10:00:00") == []
    t = _fin(m, "2027-05-01T10:00:00")
    assert len(t) == 1 and t[0]["aviso"] == "2027-05-01" and t[0]["fecha_fin_prevista"] == "2027-06-30"
    assert _fin(m, "2027-05-31T10:00:00")[0]["aviso"] == "2027-05-01"
    assert _fin(m, "2027-06-01T10:00:00")[0]["aviso"] == "2027-06-01"
    assert _fin(m, "2027-06-30T10:00:00")[0]["dias_restantes"] == 0
    assert _fin(m, "2027-07-01T10:00:00") == []
    clave = uuid.uuid5(uuid.uuid5(uuid.NAMESPACE_URL, "gapto:alquileres:tareas"), f"{m.kid}|tarea_fin|2027-06-30")
    assert t[0]["clave"] == str(clave)


def test_l1_supresion_por_aniversario_y_prorrogar_desde_a9():
    # Ultimo dia 30-06 y aniversario 01-07 (inicio 01-07): el dia siguiente al ultimo dia es el aniversario.
    m = b3.M(inicio="2026-07-01", fin="2027-06-30", alta="2026-12-01T10:00:00")
    assert _fin(m, "2027-05-02T10:00:00") == [] and _fin(m, "2027-06-02T10:00:00") == []
    # Control: el aniversario NO coincide con el ultimo dia sino con el siguiente (mutante «compara el ultimo dia»).
    r = ok(renta(m.cliente("2027-06-02T10:00:00"), m.kid))
    assert "PRORROGAR" in r["acciones"]                                           # A9: «Prorrogar» siempre (R-M3-05)


def test_l1_completa_la_renta_solo_ante_ausencia_legitima():
    m = b3.M()
    cli = m.cliente("2026-12-02T10:00:00")
    sin = c.crear_firmado(m.cli, m.propiedad, c.tercero(m.cli, "Sin"), habitacion=3, inicio="2026-12-01",
                          fecha_fin_prevista="2027-06-30", nombre=f"S-{uuid.uuid4().hex[:4]}")
    completa = [t for t in tareas(cli) if t["tipo"] == "COMPLETA_RENTA"]
    assert [t["contrato_id"] for t in completa] == [sin["id"]]
    gr.regla_ingreso(m.owner, origen=uuid.UUID(sin["id"]))                         # D5a: no bloquea
    assert [t["contrato_id"] for t in tareas(cli) if t["tipo"] == "COMPLETA_RENTA"] == [sin["id"]]


def test_l1_completa_la_renta_no_ante_regla_de_origen_d5b(monkeypatch):
    # D5b no es construible con RLS y las FK (test_341): se sustituye la clasificacion de la regla de origen.
    import app.alquileres.lecturas as lect

    m = b3.M()
    cli = m.cliente("2026-12-02T10:00:00")
    sin = c.crear_firmado(m.cli, m.propiedad, c.tercero(m.cli, "Sin"), habitacion=3, inicio="2026-12-01",
                          fecha_fin_prevista="2027-06-30", nombre=f"S-{uuid.uuid4().hex[:4]}")
    regla, _ = gr.regla_ingreso(m.owner, origen=uuid.UUID(sin["id"]))
    original = lect.caso_regla
    monkeypatch.setattr(lect, "caso_regla", lambda s, r: ("D5b", None) if r == regla else original(s, r))
    assert [t for t in tareas(cli) if t["tipo"] == "COMPLETA_RENTA"] == []


# ================================================================== L2
def test_l2_lleva_duro_y_casos_limite():
    from app.contratos.lecturas import diferencia

    assert diferencia(dt.date(2025, 1, 31), dt.date(2025, 2, 28)) == (0, 1, 0)      # 31 -> fin de febrero
    assert diferencia(dt.date(2024, 1, 31), dt.date(2024, 2, 29)) == (0, 1, 0)      # bisiesto
    assert diferencia(dt.date(2025, 4, 30), dt.date(2025, 5, 30)) == (0, 1, 0)      # 30 dias
    assert diferencia(dt.date(2025, 3, 31), dt.date(2025, 4, 30)) == (0, 1, 0)      # 31 -> 30
    assert diferencia(dt.date(2025, 1, 15), dt.date(2025, 1, 15)) == (0, 0, 0)      # fin igual al inicio
    assert diferencia(dt.date(2025, 7, 1), dt.date(2026, 12, 7)) == (1, 5, 6)
    m = b3.M(inicio="2026-12-01", fin="2027-06-30")
    v = ok(m.cliente("2027-01-20T10:00:00").get(f"/v1/contratos/{m.kid}", headers=h.AUTH))["contrato"]
    assert v["duracion"] == {"modo": "LLEVA", "desde": "2026-12-01", "hasta": "2027-01-20", "anios": 0, "meses": 1,
                             "dias": 19} and v["fin_actual"] == "2027-06-30"
    cli = _terminar_en_enero(m)
    v = ok(m.cliente("2027-03-20T10:00:00").get(f"/v1/contratos/{m.kid}", headers=h.AUTH))["contrato"]
    assert v["duracion"]["modo"] == "DURO" and v["duracion"]["hasta"] == "2027-01-31" and v["fin_actual"] == "2027-01-31"
    futuro = c.crear_firmado(m.cli, m.propiedad, c.tercero(m.cli, "Fut"), habitacion=3, inicio="2027-09-01",
                             fecha_fin_prevista="2028-08-31", nombre=f"F-{uuid.uuid4().hex[:4]}")
    assert ok(cli.get(f"/v1/contratos/{futuro['id']}", headers=h.AUTH))["contrato"]["duracion"] is None


# ================================================================== L-CTA, L-ACT, E-M3-02
def test_l_cta_reparto_en_la_fecha_y_visibilidad():
    m = b3.M()
    cli = m.cliente("2026-12-02T10:00:00")
    r = leer_sin_cambios(cli, f"/v1/cuentas/{m.comp}/reparto?fecha=2026-12-02")
    assert sorted((p["nombre"], p["porcentaje"], p["propio"]) for p in r["reparto"]) == [
        ("Simon", "50.0000", False), ("Tú", "50.0000", True)]
    antes = h.crear_cuenta(m.owner, [(m.yo, 100)])
    h.como_owner(m.owner, "UPDATE gapto.cuenta_participaciones SET vigente_desde = DATE '2027-01-01' WHERE "
                          "cuenta_id = %s", (antes,))
    assert ok(cli.get(f"/v1/cuentas/{antes}/reparto?fecha=2026-12-02", headers=h.AUTH))["reparto"] is None
    otro = b3.M()
    a = cli.get(f"/v1/cuentas/{otro.comp}/reparto?fecha=2026-12-02", headers=h.AUTH)
    n = cli.get(f"/v1/cuentas/{uuid.uuid4()}/reparto?fecha=2026-12-02", headers=h.AUTH)
    assert a.status_code == n.status_code == 404 and a.json() == n.json() and a.json()["codigo"] == "CUENTA_DESCONOCIDA"
    assert cli.get(f"/v1/cuentas/{m.comp}/reparto", headers=h.AUTH).status_code == 422


def test_e_m3_02_detalle_con_fechas_y_l_act_en_w3():
    m = b3.M(cambios=[("2026-12-02", (("yo", "60"), ("Simon", "40")))], cuenta_comp=[("yo", 60), ("Simon", 40)])
    cli = m.cliente("2026-12-03T10:00:00")
    r = m.cobrar(cli, m.prevision(DIC), m.comp, "380.00", "2026-12-03")
    d = c.rechazo(r, 422, "REPARTO_PERIODO_DISTINTO")["detalle"]
    assert d["cuenta"]["fecha"] == "2026-12-03" and d["vivienda"]["fecha"] == "2026-12-01"
    assert sorted(p["porcentaje"] for p in d["vivienda"]["partes"]) == ["50.0000", "50.0000"]
    assert sorted(p["porcentaje"] for p in d["cuenta"]["partes"]) == ["40.0000", "60.0000"]
    w3 = ok(m.cobrar(cli, m.prevision(DIC), m.mia, "380.00", "2026-12-03", obligaciones=[("Simon", "190.00")]))
    actores = {a["actor_id"]: a for a in w3["actores"]}
    assert actores[str(m.yo)]["propio"] is True and actores[str(m.yo)]["tercero_id"] is None
    assert actores[str(m.actor["Simon"])]["tercero_id"] == str(m.terceros["Simon"])
    det = ok(cli.get(f"/v1/actividad/{w3['hecho_id']}", headers=h.AUTH))
    assert {a["actor_id"] for a in det["actores"]} == set(actores)


def test_e_m3_02_cuenta_reparto_distinto_en_la_fecha_del_cobro():
    m = b3.M(cambios=[("2026-12-02", (("yo", "70"), ("Simon", "30")))])
    cli = m.cliente("2026-12-03T10:00:00")
    d = c.rechazo(m.cobrar(cli, m.prevision(DIC), m.comp, "380.00", "2026-12-03"), 422, "CUENTA_REPARTO_DISTINTO")["detalle"]
    assert d["cuenta"]["fecha"] == d["vivienda"]["fecha"] == "2026-12-03"
    assert sorted(p["porcentaje"] for p in d["vivienda"]["partes"]) == ["30.0000", "70.0000"]


def test_e_m3_01_sin_capacidad_solo_cuenta_propia_409():
    m = b3.M()
    cli = m.cliente("2026-12-02T10:00:00")
    sin = h.crear_cuenta(m.owner, [(m.yo, 50), (m.actor["Simon"], 50)], capacidades=("PAGAR_GASTO",))
    antes = c.huella()
    r = m.cobrar(cli, m.prevision(DIC), sin, "380.00", "2026-12-02")
    cuerpo = c.rechazo(r, 409, "CUENTA_SIN_CAPACIDAD")
    assert cuerpo["mensaje"] == "Esa cuenta no puede recibir cobros." and c.huella() == antes
    otro = b3.M()
    c.rechazo_sin_cambios(cli, m.cobrar(cli, m.prevision(DIC), otro.comp, "380.00", "2026-12-02"), 422,
                          "CUENTA_DESCONOCIDA", c.huella())
    cerrada = h.crear_cuenta(m.owner, [(m.yo, 50), (m.actor["Simon"], 50)])
    h.como_owner(m.owner, "UPDATE gapto.cuentas SET enabled = false WHERE id = %s", (cerrada,))
    r = m.cobrar(cli, m.prevision(DIC), cerrada, "380.00", "2026-12-02")
    assert r.status_code == 422 and r.json()["codigo"] == "CUENTA_DESCONOCIDA"


def test_l_act_solo_en_el_cobro_de_renta():
    m = b3.M()
    cli = m.cliente("2026-12-02T10:00:00")
    r = gr.ingreso(cli, m.mia, "20.00", fecha="2026-12-02")                        # ingreso ordinario (no renta)
    assert r.status_code == 200, r.text
    hecho = r.json().get("hecho_id") or r.json()["resultado"]["hecho_id"]
    det = ok(cli.get(f"/v1/actividad/{hecho}", headers=h.AUTH))
    assert "actores" not in det


# ================================================================== replay y recuperacion
def test_modo_w3_a_w2_en_el_replay_sin_cambio_visible():
    m = b3.M(partes=(("yo", "100"),), cuenta_comp=[])
    cli = m.cliente("2026-12-02T10:00:00")
    i, pid = uuid.uuid4(), m.prevision(DIC)
    v0 = m.version(pid)
    r1 = ok(m.cobrar(cli, pid, m.mia, "380.00", "2026-12-02", intencion=i, version=v0))
    r2 = ok(m.cobrar(cli, pid, m.mia, "380.00", "2026-12-02", intencion=i, version=v0))      # respuesta perdida
    assert (r1["modo"], r2["modo"]) == ("W3", "W2")                               # etiqueta interna sin uso visible
    visibles = ("hecho_id", "prevision_id", "atribuciones", "obligaciones", "actores")
    assert {k: r1[k] for k in visibles} == {k: r2[k] for k in visibles} and r2["idempotente"] is True


def test_recuperacion_w6_primero_rechazo_sin_efectos_y_cancelacion_atribuida():
    m = b3.M()
    vieja = m.version(m.prevision(MAR))
    cli = _terminar_en_enero(m)
    antes = c.huella()
    r = m.cobrar(cli, m.prevision(MAR), m.comp, "380.00", "2027-01-20", version=vieja)
    c.rechazo_sin_cambios(cli, r, 409, r.json()["codigo"], antes)
    assert r.json()["codigo"] in ("VERSION_DESFASADA", "ESTADO_PREVISION_INCOMPATIBLE")
    assert fila(ok(renta(cli, m.kid)), m.prevision(MAR))["rama_cierre"] == "CANCELADA_POR_TERMINACION"


def test_recuperacion_orden_inverso_cobro_primero_w6_rechaza():
    m = b3.M()
    cli = m.cliente("2027-02-02T10:00:00")
    ok(m.cobrar(cli, m.prevision(FEB), m.comp, "380.00", "2027-02-02"))
    c.rechazo(b8.terminar(cli, m, "2027-01-31"), 409, "TERMINACION_CON_COBROS_POSTERIORES")
    assert fila(ok(renta(cli, m.kid)), m.prevision(FEB))["rama_cierre"] == "COBRADA"


# ================================================================== L-REN-02 y frontera de exposicion (X-01, §9.7)
def test_l_ren_02_marca_d1_y_d5a_no_y_acciones_genericas_no_disponibles():
    m = b3.M()
    cli = m.cliente("2026-12-02T10:00:00")
    _, d5a = gr.regla_ingreso(m.owner, origen=m.kid)
    pend = leer_sin_cambios(cli, "/v1/previsiones/pendientes")
    filas = {f["id"]: f for g in pend.values() if isinstance(g, list) for f in g if isinstance(f, dict) and "id" in f}
    filas.update({f["id"]: f for bloque in pend.values() if isinstance(bloque, dict)
                  for g in bloque.values() if isinstance(g, list) for f in g if isinstance(f, dict) and "id" in f})
    assert filas[str(m.prevision(DIC))]["codigo"] == "PREVISION_DE_RENTA"
    assert filas[str(m.prevision(DIC))]["contrato_id"] == str(m.kid)
    assert "codigo" not in filas[str(d5a)] and "contrato_id" not in filas[str(d5a)]
    det = ok(cli.get(f"/v1/previsiones/{m.prevision(DIC)}", headers=h.AUTH))
    assert det["codigo"] == "PREVISION_DE_RENTA" and det["contrato_id"] == str(m.kid)
    assert det["acciones"] and all(a["disponible"] is False and a["codigo"] == "PREVISION_DE_RENTA"
                                   for a in det["acciones"].values())


RUTAS_NUEVAS = ("/v1/alquileres/estado", "/v1/alquileres/tareas", "/v1/contratos/{k}/renta",
                "/v1/previsiones/{p}/cobro-renta/admision", "/v1/cuentas/{cta}/reparto?fecha=2026-12-02")


def test_flag_apagado_rutas_ausentes_y_ampliaciones_sin_clave():
    m = b3.M()
    import f05_05_helpers as x5
    apagado = h.cliente(m.owner, reloj=x5.reloj("2026-12-02T10:00:00"))
    for ruta in RUTAS_NUEVAS:
        url = ruta.format(k=m.kid, p=m.prevision(DIC), cta=m.comp)
        assert apagado.get(url, headers=h.AUTH).status_code == 404, url
    for ruta in ("/v1/alquileres/cobro", "/v1/alquileres/perdon", "/v1/alquileres/prorroga", "/v1/alquileres/terminacion",
                 f"/v1/contratos/{m.kid}/renta"):
        assert apagado.post(ruta, json={}, headers=h.AUTH).status_code in (404, 405), ruta
    det = ok(apagado.get(f"/v1/contratos/{m.kid}", headers=h.AUTH))["contrato"]
    assert "duracion" not in det and "fin_actual" not in det
    texto = apagado.get("/v1/previsiones/pendientes", headers=h.AUTH).text
    assert "PREVISION_DE_RENTA" not in texto and "contrato_id" not in texto
    pd = ok(apagado.get(f"/v1/previsiones/{m.prevision(DIC)}", headers=h.AUTH))
    assert "contrato_id" not in pd and pd.get("codigo") != "PREVISION_DE_RENTA"
    encendido = m.cliente("2026-12-02T10:00:00")
    assert ok(encendido.get("/v1/alquileres/estado", headers=h.AUTH)) == {"rentas": True}


def test_v1_intacta_filas_que_no_son_renta_byte_a_byte():
    """Con el flag, las filas que no son de renta (y la respuesta entera sin rentas) no cambian ni un byte."""
    import f05_05_helpers as x5
    from app.api.app import create_app  # noqa: F401  (misma app, dos flags)

    m = b3.M()
    _, generica = gr.regla_ingreso(m.owner)
    apagado = h.cliente(m.owner, reloj=x5.reloj("2026-12-02T10:00:00"))
    encendido = m.cliente("2026-12-02T10:00:00")
    assert apagado.get(f"/v1/previsiones/{generica}", headers=h.AUTH).content ==         encendido.get(f"/v1/previsiones/{generica}", headers=h.AUTH).content
    a = ok(apagado.get("/v1/previsiones/pendientes", headers=h.AUTH))
    e = ok(encendido.get("/v1/previsiones/pendientes", headers=h.AUTH))
    renta = {str(m.prevision(x)) for x in (DIC, ENE, FEB, MAR)}

    def sin_marca(v):
        if isinstance(v, dict):
            if v.get("id") in renta:
                v = {k: x for k, x in v.items() if k not in ("codigo", "contrato_id")}
            return {k: sin_marca(x) for k, x in v.items()}
        return [sin_marca(x) for x in v] if isinstance(v, list) else v

    assert sin_marca(e) == a and e != a


def test_flag_por_entorno_solo_con_el_valor_exacto(monkeypatch):
    import app.api.app as aplicacion
    import app.api.registro_peticiones as regp

    visto = {}
    monkeypatch.setattr(aplicacion, "create_app", lambda **kw: visto.setdefault("rentas", kw.get("rentas_04a")))
    monkeypatch.setattr(regp, "desde_entorno", lambda: None)
    for valor, esperado in ((None, False), ("0", False), ("true", False), ("si", False), ("1", True)):
        visto.clear()
        if valor is None:
            monkeypatch.delenv("GAPTO_RENTAS_04A", raising=False)
        else:
            monkeypatch.setenv("GAPTO_RENTAS_04A", valor)
        aplicacion.create_app_desde_entorno()
        assert visto["rentas"] is esperado, valor
