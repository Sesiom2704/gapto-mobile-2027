# ============================================================
# GAPTO MOBILE 2027
# Fichero: test_317_t5_op8_fianza_minima.py
# Ruta: tests/api/test_317_t5_op8_fianza_minima.py
# Descripcion: F06 T5 · E5 op 8 minima · R/D/V/K + GET por HTTP real, como gapto_runtime con RLS
#   (CONTRATO_E5_OP8_MIN v0.2.3 §1-§8; precisiones PE-V023-02, 04 y 06 del dictamen v023):
#   - Oraculos A y B (§5.2) con estado fisico CERRADA + motivo LIQUIDADA + fecha_cierre, conteos exactos e
#     invariante del escenario; persistencia por identidad y sello exacto (§3.2, §5.3).
#   - Rechazos con huella IDENTICA (0 escrituras), prioridades de §6.2 y estado del par (§1.3).
#   - Contrapartes con su naturaleza real (NAT-01/02, PE-V023-04: ORGANISMO sin actor previo), titularidad (§8.3),
#     cuenta (§2.4), procedencia (§2.1), replay (§3.3, REP-01..04, REP-07), estados (EST-01..06) y rollback tardio
#     comprobado con OTRA conexion (huella).
# Version: 0.1.0 (F06 T5 E5 op 8 minima, parte B, B4)
# Version: 0.2.0 (F06 0912L tanda A · A4 · I2, DEF-01; ENMIENDA OP8 I2 v0.4 §2): `acciones.registrar` de la ficha exige
#   fecha_inicio <= hoy_dominio con el motivo FECHA_FUERA_DE_CONTRATO del POST (inicio futuro, igual a hoy y pasado;
#   prevalencia del motivo previo; R existente; equivalencia GET/POST con 0 escrituras). El inicio nulo solo es posible
#   fuera de FORMALIZADO (CHECK de 0050), donde prevalece CONTRATO_NO_ADMITE_FIANZA.
# ============================================================

from __future__ import annotations

import datetime as dt
import uuid
from decimal import Decimal

import psycopg
import pytest

import f05_05_helpers as x5
import f06_t5_op8_helpers as f
import vs01_api_helpers as h

APP_FIANZA = "app.contratos.fianza"


# ================================================================== oraculos A y B (§5.2)
def _invariante(e: f.Escena, liquidez: str, obligacion: str, derecho: str) -> None:
    assert Decimal(f.saldo_cuenta(e)) == Decimal(liquidez)
    assert Decimal(liquidez) + Decimal(derecho) - Decimal(obligacion) == 0


def _fisico(e: f.Escena, entidad) -> tuple:
    return f.filas(e, "SELECT estado, motivo_cierre, fecha_cierre FROM gapto.derechos_obligaciones_financieras "
                      "WHERE entidad_id = %s", (entidad,))[0]


def _sin_clasificacion_economica(e: f.Escena) -> None:
    c = f.conteos(e)
    assert (c["ingreso"], c["gasto"], c["previsiones"], c["transferencias"], c["aportaciones"],
            c["presupuestables"]) == (0, 0, 0, 0, 0, 0), c


def test_oraculo_a_deposito_integro():
    e = f.escena()
    f.r_ok(e)
    _invariante(e, "600", "600", "0")
    f.d_ok(e, importe="600.00")
    _invariante(e, "0", "600", "600")
    v = f.v_ok(e, importe="400.00")
    assert v["resultado"]["saldo_d"] == "200.00" and v["resultado"]["cierre"] is False
    _invariante(e, "400", "600", "200")
    antes = f.huella()
    f.rechazo(f.post(e, "/recuperacion", f.cuerpo_v(e, importe="300.00", fecha="2026-11-12")), 422,
              "RECUPERACION_SUPERA_DEPOSITO")
    assert f.huella() == antes
    v = f.v_ok(e, importe="200.00", fecha="2026-11-12")
    assert v["resultado"]["cierre"] is True and v["resultado"]["estado_d"] == "LIQUIDADA"
    assert v["resultado"]["fecha_cierre"] == "2026-11-12"
    assert _fisico(e, e.d_id) == ("CERRADA", "LIQUIDADA", dt.date(2026, 11, 12))
    assert _fisico(e, e.r_id) == ("ACTIVA", None, None)
    _invariante(e, "600", "600", "0")
    antes = f.huella()
    f.rechazo(f.post(e, "/deposito", f.cuerpo_d(e, importe="100.00")), 409, "DEPOSITO_LIQUIDADO")
    assert f.huella() == antes
    c = f.conteos(e)
    assert (c["hechos"], c["efectos"], c["posiciones"], c["movimientos"], c["conciliaciones"], c["causales"],
            c["k"], c["sellos"]) == (4, 4, 2, 4, 4, 2, 2, 4), c
    _sin_clasificacion_economica(e)
    ficha = f.ficha(e)
    assert ficha["par"] == "RECUPERACION_TERMINADA" and ficha["deposito"]["estado"] == "LIQUIDADA"
    assert ficha["deposito"]["estado_fisico"] == "CERRADA" and ficha["deposito"]["motivo_cierre"] == "LIQUIDADA"


def test_oraculo_b_deposito_parcial():
    e = f.escena()
    f.r_ok(e)
    d = f.d_ok(e, importe="450.00")
    assert d["resultado"]["saldo_d"] == "450.00" and d["resultado"]["saldo_r"] == "600.00"
    _invariante(e, "150", "600", "450")
    f.v_ok(e, importe="300.00")
    _invariante(e, "450", "600", "150")
    f.v_ok(e, importe="150.00", fecha="2026-11-15")
    _invariante(e, "600", "600", "0")
    assert _fisico(e, e.d_id) == ("CERRADA", "LIQUIDADA", dt.date(2026, 11, 15))
    c = f.conteos(e)
    assert (c["hechos"], c["efectos"], c["posiciones"], c["movimientos"], c["conciliaciones"], c["k"],
            c["sellos"]) == (4, 4, 2, 4, 4, 2, 4), c
    _sin_clasificacion_economica(e)
    # R intacta (IC-6: V nunca reduce R): un solo delta y saldo 600
    assert f.uno(e, "SELECT count(*) FROM gapto.hecho_entidades WHERE entidad_id = %s AND efecto_id IS NOT NULL",
                 (e.r_id,)) == 1
    assert f.ficha(e)["fianza"]["saldo"] == "600.00"


# ================================================================== persistencia exacta y sello (§3.2, §5.3)
def test_persistencia_por_identidad_y_sello_exacto():
    e = f.escena()
    cuerpo = f.cuerpo_r(e)
    r = f.post(e, "", cuerpo)
    assert r.status_code == 200, r.text
    res = r.json()["resultado"]
    iid = cuerpo["intencion_id"]
    assert res["hecho_id"] == iid and r.json()["entidad_id"] == str(e.r_id)
    hecho = f.filas(e, "SELECT t.codigo, h.fecha_hecho, h.importe_total, h.presupuestable, h.concepto, h.moneda "
                       "FROM gapto.hechos_financieros h JOIN gapto.tipos_hecho t ON t.id = h.tipo_hecho_id "
                       "WHERE h.id = %s", (iid,))[0]
    assert hecho[0] == "GENERACION_DERECHO_OBLIGACION" and hecho[1] == dt.date(2026, 9, 1)
    assert hecho[2] == Decimal("600") and hecho[3] is False and hecho[4].startswith("Fianza · ") and hecho[5] == "EUR"
    assert f.filas(e, "SELECT id::text, tipo_efecto, importe_delta FROM gapto.hecho_efectos WHERE hecho_id = %s",
                   (iid,)) == [(res["efecto_id"], "DEUDA", Decimal("600.0000"))]
    vinculos = set(f.filas(e, "SELECT id::text, entidad_id, tipo_relacion, efecto_id::text, principal "
                              "FROM gapto.hecho_entidades WHERE hecho_id = %s", (iid,)))
    assert vinculos == {(res["vinculo_causal_id"], e.r_id, "GENERADO_POR", res["efecto_id"], True),
                        (res["k_id"], e.cid, "AFECTA_A", None, False)}
    mov = f.filas(e, "SELECT m.id::text, m.cuenta_id, m.importe, hm.id::text, hm.importe_asignado "
                     "FROM gapto.hecho_movimientos_tesoreria hm JOIN gapto.movimientos_tesoreria m "
                     "ON m.id = hm.movimiento_tesoreria_id WHERE hm.hecho_id = %s", (iid,))
    assert mov == [(res["movimiento_id"], e.cuenta, Decimal("600.0000"), res["conciliacion_id"], Decimal("600.0000"))]
    pos = f.filas(e, "SELECT p.tipo, p.saldo_apertura, p.fecha_inicio_seguimiento, p.estado, a.tercero_id "
                     "FROM gapto.derechos_obligaciones_financieras p JOIN gapto.actores_financieros a "
                     "ON a.id = p.contraparte_actor_id WHERE p.entidad_id = %s", (e.r_id,))[0]
    assert pos == ("OBLIGACION_PAGO", Decimal("0.0000"), dt.date(2026, 9, 1), "ACTIVA", e.acreedor)
    assert e.acreedor != e.inquilino  # G-08-e: el acreedor declarado, no el principal del contrato
    sellos = f.filas(e, "SELECT tabla, registro_id, request_id::text, accion, datos_despues -> 'intencion' "
                        "FROM gapto.auditoria WHERE datos_despues -> 'intencion' ->> 'operacion' = 'FIANZA_R'")
    assert len(sellos) == 1
    tabla, registro, request_id, accion, intencion = sellos[0]
    assert (tabla, registro, request_id, accion) == ("entidades", e.r_id, iid, "CREAR")
    assert intencion["contenido"]["peticion"] == {
        "contrato_id": str(e.cid), "fecha": "2026-09-01", "importe": "600.00", "moneda": "EUR",
        "cuenta_id": str(e.cuenta), "contraparte_tercero_id": str(e.acreedor)}
    assert intencion["contenido"]["resultado"] == res


# ================================================================== rechazos y prioridades (§6.2)
def test_rechazos_sin_escrituras_y_prioridades():
    e = f.escena()
    otro = f.escena()
    antes = f.huella()
    # contrato inexistente / de otro owner
    r = e.cli.post(f"/v1/contratos/{otro.cid}/fianza", json=f.cuerpo_r(otro), headers=h.AUTH)
    f.rechazo(r, 404, "CONTRATO_NO_ENCONTRADO")
    # D y V sin R: ausencia legitima
    f.rechazo(f.post(e, "/deposito", f.cuerpo_d(e)), 422, "FIANZA_INEXISTENTE")
    f.rechazo(f.post(e, "/recuperacion", f.cuerpo_v(e)), 422, "FIANZA_INEXISTENTE")
    # fechas e importe de R
    f.rechazo(f.post(e, "", f.cuerpo_r(e, fecha="2026-08-31")), 422, "FECHA_FUERA_DE_CONTRATO")
    f.rechazo(f.post(e, "", f.cuerpo_r(e, fecha="2026-11-21")), 422, "FECHA_NO_ADMITIDA", "FECHA_FUTURA")
    f.rechazo(f.post(e, "", f.cuerpo_r(e, importe="600.00001")), 422, "IMPORTE_NO_VALIDO", "ESCALA")
    f.rechazo(f.post(e, "", f.cuerpo_r(e, importe="0")), 422, "IMPORTE_NO_VALIDO", "NO_POSITIVO")
    f.rechazo(f.post(e, "", f.cuerpo_r(e, contrato_row_version=99)), 409, "VERSION_DESFASADA")
    # prioridad: VERSION_DESFASADA (6) antes que fecha (10) e importe (11)
    f.rechazo(f.post(e, "", f.cuerpo_r(e, contrato_row_version=99, fecha="2026-11-21", importe="0")), 409,
              "VERSION_DESFASADA")
    # DTO: acreedor obligatorio, sin default (G-08-e)
    sin = f.cuerpo_r(e)
    del sin["acreedor_tercero_id"]
    assert f.post(e, "", sin).status_code == 422
    assert f.huella() == antes
    f.r_ok(e)
    antes = f.huella()
    f.rechazo(f.post(e, "", f.cuerpo_r(e)), 409, "FIANZA_YA_EXISTE")             # G-08-f: prioridad, no unicidad
    f.rechazo(f.post(e, "/recuperacion", f.cuerpo_v(e)), 422, "DEPOSITO_INEXISTENTE")
    f.rechazo(f.post(e, "/deposito", f.cuerpo_d(e, importe="600.01")), 422, "DEPOSITO_SUPERA_FIANZA")
    f.rechazo(f.post(e, "/deposito", f.cuerpo_d(e, fecha="2026-08-31")), 422, "FECHA_NO_ADMITIDA",
              "ANTERIOR_A_LA_FIANZA")
    assert f.huella() == antes
    f.d_ok(e)
    antes = f.huella()
    f.rechazo(f.post(e, "/deposito", f.cuerpo_d(e)), 409, "DEPOSITO_YA_EXISTE")   # G-08-u (D ACTIVO)
    f.rechazo(f.post(e, "/recuperacion", f.cuerpo_v(e, fecha="2026-09-04")), 422, "FECHA_NO_ADMITIDA",
              "ANTERIOR_AL_DEPOSITO")
    f.rechazo(f.post(e, "/recuperacion", f.cuerpo_v(e, deposito_row_version=99)), 409, "VERSION_DESFASADA")
    f.rechazo(f.post(e, "/recuperacion", f.cuerpo_v(e, importe="450.01")), 422, "RECUPERACION_SUPERA_DEPOSITO")
    assert f.huella() == antes
    f.v_ok(e, importe="100.00", fecha="2026-11-10")
    antes = f.huella()
    f.rechazo(f.post(e, "/recuperacion", f.cuerpo_v(e, importe="10.00", fecha="2026-11-09")), 422,
              "FECHA_NO_ADMITIDA", "ANTERIOR_A_LA_ULTIMA_RECUPERACION")             # M-08-fec2
    assert f.huella() == antes
    # una D ACTIVA nunca provoca DEPOSITO_YA_EXISTE en una V valida
    f.v_ok(e, importe="10.00", fecha="2026-11-10")


def test_contrato_no_admite_fianza():
    e = f.escena()
    borrador = f.c.crear(e.cli, e.propiedad, estado="BORRADOR", habitacion=2)
    antes = f.huella()
    r = e.cli.post(f"/v1/contratos/{borrador['id']}/fianza", json={**f.cuerpo_r(e), "contrato_row_version":
                                                                    borrador["row_version"]}, headers=h.AUTH)
    f.rechazo(r, 422, "CONTRATO_NO_ADMITE_FIANZA")
    assert f.huella() == antes


def test_v_admitida_con_el_contrato_terminado():
    e = f.escena()
    f.r_ok(e)
    f.d_ok(e)
    h.como_owner(e.owner, "UPDATE gapto.contratos SET fecha_fin_real = DATE '2026-11-01', "
                          "fecha_fin_prevista = DATE '2026-11-01' WHERE entidad_id = %s", (e.cid,))
    f.v_ok(e, importe="450.00", fecha="2026-11-10")
    antes = f.huella()
    f.rechazo(f.post(e, "/deposito", f.cuerpo_d(e)), 422, "CONTRATO_NO_ADMITE_FIANZA")
    assert f.huella() == antes


# ================================================================== contrapartes (§2.6, NAT-01/02, PE-V023-04)
def _actor_de(e: f.Escena, tercero) -> int:
    return f.uno(e, "SELECT count(*) FROM gapto.actores_financieros WHERE tercero_id = %s", (tercero,))


def _naturaleza(e: f.Escena, tercero) -> str:
    return f.uno(e, "SELECT naturaleza FROM gapto.terceros WHERE id = %s", (tercero,))


def test_nat_01_organismo_sin_actor_previo_alta_real_y_rechazo_como_acreedor():
    e = f.escena()
    antes = f.huella()
    f.rechazo(f.post(e, "", f.cuerpo_r(e, acreedor_tercero_id=e.organismo)), 422, "CONTRAPARTE_NO_VALIDA",
              "NATURALEZA_NO_ADMITIDA_ACREEDOR")
    assert f.huella() == antes and _naturaleza(e, e.organismo) == "ORGANISMO"
    f.r_ok(e)
    assert _actor_de(e, e.organismo) == 0  # 1. ORGANISMO existente SIN actor
    d = f.d_ok(e)                          # 2-4. validacion y bloqueo de §2.6, alta del actor por el writer, D correcta
    assert _actor_de(e, e.organismo) == 1
    actor = f.uno(e, "SELECT id FROM gapto.actores_financieros WHERE tercero_id = %s", (e.organismo,))
    assert f.uno(e, "SELECT contraparte_actor_id FROM gapto.derechos_obligaciones_financieras WHERE entidad_id = %s",
                 (e.d_id,)) == actor
    assert d["estado_actual"]["deposito"]["estado"] == "ACTIVA"
    assert _naturaleza(e, e.organismo) == "ORGANISMO"   # 5. naturaleza intacta


def test_nat_01_rollback_completo_del_actor_ante_fallo_tardio(monkeypatch):
    e = f.escena()
    f.r_ok(e)
    import app.contratos.fianza as fz
    original = fz._sellar

    def roto(*a, **k):
        original(*a, **k)
        raise RuntimeError("fallo inyectado tras el sello")

    monkeypatch.setattr(fz, "_sellar", roto)
    antes = f.huella()
    r = f.post(e, "/deposito", f.cuerpo_d(e))
    assert r.status_code >= 500
    assert f.huella() == antes and _actor_de(e, e.organismo) == 0   # 6. rollback completo (otra conexion)


@pytest.mark.parametrize("naturaleza", ["PERSONA", "EMPRESA"])
def test_nat_02_persona_y_empresa_como_acreedor_y_rechazadas_como_organismo(naturaleza):
    e = f.escena(acreedor_naturaleza=naturaleza)
    f.r_ok(e)
    otro = f.c.tercero(e.cli, f"Otro {naturaleza}", naturaleza)
    antes = f.huella()
    f.rechazo(f.post(e, "/deposito", f.cuerpo_d(e, organismo_tercero_id=otro)), 422, "CONTRAPARTE_NO_VALIDA",
              "NATURALEZA_NO_ADMITIDA_ORGANISMO")
    f.rechazo(f.post(e, "/deposito", f.cuerpo_d(e, organismo_tercero_id=e.acreedor)), 422, "CONTRAPARTE_NO_VALIDA")
    assert f.huella() == antes and _naturaleza(e, otro) == naturaleza


def test_tercero_no_disponible_con_texto_valido_para_el_organismo():
    e = f.escena()
    f.r_ok(e)
    x5.desactivar_tercero(e.cli, e.organismo)
    ajeno = f.escena()
    antes = f.huella()
    cuerpo = f.rechazo(f.post(e, "/deposito", f.cuerpo_d(e)), 422, "TERCERO_NO_DISPONIBLE")
    assert cuerpo["mensaje"] == "Ese tercero ya no está disponible. Elige otro."   # PE-V023-06
    f.rechazo(f.post(e, "/deposito", f.cuerpo_d(e, organismo_tercero_id=ajeno.organismo)), 422,
              "TERCERO_NO_DISPONIBLE")
    assert f.huella() == antes


# ================================================================== cuenta (§2.4)
def test_cuenta_exclusiva_capacidad_y_moneda():
    e = f.escena()
    otro_actor = h.crear_actor_tercero(e.owner)
    compartida = h.crear_cuenta(e.owner, [(e.actor, 50), (otro_actor, 50)])
    sin_reparto = h.crear_cuenta(e.owner, [])
    sin_capacidad = h.crear_cuenta(e.owner, [(e.actor, 100)], capacidades=())
    usd = h.crear_cuenta(e.owner, [(e.actor, 100)], moneda="USD")
    antes = f.huella()
    f.rechazo(f.post(e, "", f.cuerpo_r(e, cuenta_id=compartida)), 422, "CUENTA_NO_EXCLUSIVA")
    f.rechazo(f.post(e, "", f.cuerpo_r(e, cuenta_id=sin_reparto)), 422, "CUENTA_SIN_REPARTO_ACREDITADO")
    f.rechazo(f.post(e, "", f.cuerpo_r(e, cuenta_id=sin_capacidad)), 422, "CUENTA_SIN_CAPACIDAD")
    f.rechazo(f.post(e, "", f.cuerpo_r(e, cuenta_id=usd)), 422, "CUENTA_NO_ADMITIDA", "MONEDA")
    assert f.huella() == antes
    f.r_ok(e)
    antes = f.huella()
    f.rechazo(f.post(e, "/deposito", f.cuerpo_d(e, cuenta_id=compartida)), 422, "CUENTA_NO_EXCLUSIVA")
    f.rechazo(f.post(e, "/deposito", f.cuerpo_d(e, cuenta_id=sin_capacidad)), 422, "CUENTA_SIN_CAPACIDAD")
    assert f.huella() == antes
    f.d_ok(e)
    antes = f.huella()
    f.rechazo(f.post(e, "/recuperacion", f.cuerpo_v(e, cuenta_id=compartida)), 422, "CUENTA_NO_EXCLUSIVA")
    f.rechazo(f.post(e, "/recuperacion", f.cuerpo_v(e, cuenta_id=sin_capacidad)), 422, "CUENTA_SIN_CAPACIDAD")
    assert f.huella() == antes


# ================================================================== titularidad (§2.5, §8.3)
def _partes_propiedad(e: f.Escena, tramos: list[tuple[str, str | None, list[tuple[uuid.UUID, int]]]]) -> None:
    """Sustituye la titularidad de la propiedad (fixture directa, una transaccion): [(desde, hasta, partes)]."""
    with psycopg.connect(h.dsn()) as c:
        with c.transaction():
            cur = c.cursor()
            cur.execute("SET LOCAL ROLE gapto_owner")
            cur.execute("SELECT set_config('gapto.owner_user_id', %s, true)", (str(e.owner),))
            cur.execute("DELETE FROM gapto.entidad_participaciones WHERE entidad_id = %s", (e.propiedad,))
            for desde, hasta, partes in tramos:
                for actor, pct in partes:
                    cur.execute("INSERT INTO gapto.entidad_participaciones (entidad_id, actor_id, porcentaje, "
                                "vigente_desde, vigente_hasta) VALUES (%s, %s, %s, %s, %s)",
                                (e.propiedad, actor, pct, desde, hasta))


def _rechazo_intacto(e: f.Escena, sufijo: str, cuerpo: dict, codigo: str) -> None:
    antes = f.huella()
    f.rechazo(f.post(e, sufijo, cuerpo), 422, codigo)
    assert f.huella() == antes, codigo


def test_titularidad_cobertura_completa():
    e = f.escena()
    otro = h.crear_actor_tercero(e.owner)
    yo = [(e.actor, 100)]
    _partes_propiedad(e, [("2025-01-01", "2026-08-31", yo), ("2026-09-01", None, [(e.actor, 50), (otro, 50)])])
    _rechazo_intacto(e, "", f.cuerpo_r(e), "PROPIEDAD_NO_EXCLUSIVA")                    # M-08-q1
    # Un hueco INTERMEDIO no es construible: trg_entidad_participaciones__suma_100 exige 100 en todo instante
    # cubierto (limitacion fisica, declarada). Se prueban los huecos construibles: al inicio y al final de I.
    _partes_propiedad(e, [("2026-10-01", None, yo)])
    _rechazo_intacto(e, "", f.cuerpo_r(e), "CONTINUIDAD_NO_ACREDITADA")                 # hueco al inicio (M-08-cont)
    _partes_propiedad(e, [("2025-01-01", "2026-10-31", yo)])
    _rechazo_intacto(e, "", f.cuerpo_r(e), "CONTINUIDAD_NO_ACREDITADA")                 # ausencia hasta hoy
    _partes_propiedad(e, [("2025-01-01", "2026-10-31", yo), ("2026-11-01", None, [(otro, 100)])])
    _rechazo_intacto(e, "", f.cuerpo_r(e), "TITULARIDAD_CAMBIADA")                      # valida en el pasado, no hoy
    _partes_propiedad(e, [("2025-01-01", "2026-09-30", yo), ("2026-10-01", "2026-10-15", [(e.actor, 50), (otro, 50)]),
                          ("2026-10-16", None, yo)])
    _rechazo_intacto(e, "", f.cuerpo_r(e), "TITULARIDAD_CAMBIADA")                      # compartida y vuelta a self
    # fronteras inclusivas: el tramo self termina el dia antes del siguiente tramo self (sin hueco)
    _partes_propiedad(e, [("2025-01-01", "2026-10-15", yo), ("2026-10-16", None, yo)])
    f.r_ok(e)
    # cambio DESPUES de R: D rechazada con TITULARIDAD_CAMBIADA (hoy incluido en I)
    _partes_propiedad(e, [("2025-01-01", "2026-11-19", yo), ("2026-11-20", None, [(e.actor, 50), (otro, 50)])])
    _rechazo_intacto(e, "/deposito", f.cuerpo_d(e), "TITULARIDAD_CAMBIADA")
    assert f.ficha(e)["alcance_titularidad"] == "CAMBIADA"
    _partes_propiedad(e, [("2025-01-01", "2026-11-20", yo), ("2026-11-21", None, [(e.actor, 50), (otro, 50)])])
    f.d_ok(e)   # el cambio de manana no afecta a I = [fecha(R), hoy]
    assert f.ficha(e)["alcance_titularidad"] == "EXCLUSIVA"
    _partes_propiedad(e, [("2025-01-01", "2026-11-19", yo), ("2026-11-20", None, [(e.actor, 50), (otro, 50)])])
    _rechazo_intacto(e, "/recuperacion", f.cuerpo_v(e), "TITULARIDAD_CAMBIADA")


# ================================================================== procedencia (§2.1)
def _contrato_sin_auditoria(e: f.Escena) -> uuid.UUID:
    cid = uuid.uuid4()
    with psycopg.connect(h.dsn()) as c:
        with c.transaction():
            cur = c.cursor()
            cur.execute("SET LOCAL ROLE gapto_owner")
            cur.execute("SELECT set_config('gapto.owner_user_id', %s, true)", (str(e.owner),))
            cur.execute("INSERT INTO gapto.entidades (id, owner_user_id, tipo_entidad, nombre) VALUES "
                        "(%s, %s, 'CONTRATO', 'Contrato sin auditoria')", (cid, e.owner))
            cur.execute("INSERT INTO gapto.contratos (entidad_id, propiedad_entidad_id, tipo_contrato, "
                        "estado_documental, fecha_inicio, habitacion) VALUES (%s, %s, 'HABITACION', 'FORMALIZADO', "
                        "DATE '2026-09-01', 4)", (cid, e.propiedad))
    return cid


def _mapeo_v3(e: f.Escena, destino, tabla: str = "contratos", origen=None, transformacion=None) -> uuid.UUID:
    fuente, origen = uuid.uuid4(), origen or uuid.uuid4()
    h.como_owner(e.owner, "INSERT INTO gapto.fuentes_importacion (id, owner_user_id, tipo_fuente, nombre_fuente) "
                          "VALUES (%s, %s, 'DB', 'V3 sintetica')", (fuente, e.owner))
    h.como_owner(e.owner, "INSERT INTO gapto.registros_origen_importacion (id, fuente_importacion_id, "
                          "contenedor_origen, clave_origen, datos_origen) VALUES (%s, %s, 'public.contratos', %s, "
                          "'{}'::jsonb) ON CONFLICT DO NOTHING", (origen, fuente, str(origen)))
    h.como_owner(e.owner, "INSERT INTO gapto.mapeos_importacion (registro_origen_id, tabla_destino, "
                          "registro_destino_id, tipo_mapping, confianza, transformacion_codigo) VALUES "
                          "(%s, %s, %s, 'CREADO', 'ALTA', %s)", (origen, tabla, destino, transformacion))
    return origen


def _r_en(e: f.Escena, contrato_id, version: int = 1):
    return e.cli.post(f"/v1/contratos/{contrato_id}/fianza", json={**f.cuerpo_r(e), "contrato_row_version": version},
                      headers=h.AUTH)


def test_procedencia_incierto_y_legacy():
    e = f.escena()
    incierto = _contrato_sin_auditoria(e)
    antes = f.huella()
    f.rechazo(_r_en(e, incierto), 422, "CONTRATO_ORIGEN_NO_ADMITIDO", "INCIERTO")          # M-08-v3b
    assert f.huella() == antes
    legacy = f.c.crear_firmado(e.cli, e.propiedad, e.inquilino, habitacion=2)
    _mapeo_v3(e, uuid.UUID(legacy["id"]))
    f.rechazo(_r_en(e, legacy["id"], legacy["row_version"]), 422, "CONTRATO_ORIGEN_NO_ADMITIDO", "LEGACY_V3")  # v3a
    renta = f.c.crear_firmado(e.cli, e.propiedad, e.inquilino, habitacion=3)
    f.c.con_regla_renta(e.owner, renta["id"])
    f.rechazo(_r_en(e, renta["id"], renta["row_version"]), 422, "CONTRATO_ORIGEN_NO_ADMITIDO", "LEGACY_V3")
    assert f.ficha(e)["origen"] == "NUEVO"
    r = e.cli.get(f"/v1/contratos/{legacy['id']}/fianza", headers=h.AUTH)
    assert r.json()["origen"] == "LEGACY_V3" and r.json()["acciones"]["registrar"]["permitida"] is False


# ================================================================== replay (§3.3, §3.4, REP-01..04, REP-07)
def test_replay_exacto_cero_escrituras_y_reutilizacion():
    e = f.escena()
    cuerpo = f.cuerpo_r(e)
    primero = f.post(e, "", cuerpo).json()
    antes = f.huella()
    segundo = f.post(e, "", {**cuerpo, "contrato_row_version": 77})   # la version esperada no entra en el comparador
    assert segundo.status_code == 200 and segundo.json()["idempotente"] is True
    assert segundo.json()["resultado"] == primero["resultado"] and f.huella() == antes
    for cambio in ({"importe": "601.00"}, {"fecha": "2026-09-02"}, {"cuenta_id": str(h.crear_cuenta(e.owner,
                                                                                                  [(e.actor, 100)]))}):
        antes = f.huella()
        f.rechazo(f.post(e, "", {**cuerpo, **cambio}), 409, "IDENTIDAD_REUTILIZADA_CON_OTRA_INTENCION")  # M-08-rp
        assert f.huella() == antes
    # reutilizacion cruzada R -> D y en otro contrato
    f.rechazo(f.post(e, "/deposito", {**f.cuerpo_d(e), "intencion_id": cuerpo["intencion_id"]}), 409,
              "IDENTIDAD_REUTILIZADA_CON_OTRA_INTENCION")
    otro = f.c.crear_firmado(e.cli, e.propiedad, e.inquilino, habitacion=2)
    r = e.cli.post(f"/v1/contratos/{otro['id']}/fianza", json={**cuerpo, "contrato_row_version": otro["row_version"]},
                   headers=h.AUTH)
    f.rechazo(r, 409, "IDENTIDAD_REUTILIZADA_CON_OTRA_INTENCION")


def test_rep_01_02_replay_con_terceros_deshabilitados_y_sin_capacidad():
    e = f.escena()
    cr, cd = f.cuerpo_r(e), None
    f.post(e, "", cr)
    cd = f.cuerpo_d(e)
    f.post(e, "/deposito", cd)
    for t in (e.acreedor, e.organismo):
        x5.desactivar_tercero(e.cli, t)
    h.como_owner(e.owner, "DELETE FROM gapto.cuenta_capacidades WHERE cuenta_id = %s", (e.cuenta,))
    antes = f.huella()
    assert f.post(e, "", cr).json()["idempotente"] is True            # REP-01 (M-ADM)
    assert f.post(e, "/deposito", cd).json()["idempotente"] is True   # REP-02
    assert f.huella() == antes


def test_rep_03_replay_de_v_parcial_tras_el_cierre_devuelve_el_resultado_original():
    e = f.escena()
    f.r_ok(e)
    f.d_ok(e)
    cv1 = f.cuerpo_v(e, importe="300.00")
    v1 = f.post(e, "/recuperacion", cv1).json()
    f.v_ok(e, importe="150.00", fecha="2026-11-15")
    antes = f.huella()
    rep = f.post(e, "/recuperacion", {**cv1, "deposito_row_version": 1}).json()
    assert rep["idempotente"] is True and rep["resultado"] == v1["resultado"]           # M-08-res
    assert rep["resultado"]["saldo_d"] == "150.00" and rep["resultado"]["cierre"] is False
    assert rep["estado_actual"]["deposito"]["estado"] == "LIQUIDADA" and f.huella() == antes


def test_rep_07_ausencia_legitima_frente_a_raiz_inconsistente():
    e = f.escena()
    ficha = f.ficha(e)
    assert ficha["par"] == "AUSENCIA_LEGITIMA" and ficha["acciones"]["registrar"]["permitida"] is True
    # D nominal presente sin R (EST-03): nunca se presenta como ausencia
    _fianza_sin_k_ni_r = f.escena()
    f.r_ok(_fianza_sin_k_ni_r)
    f.d_ok(_fianza_sin_k_ni_r)
    h.como_owner(_fianza_sin_k_ni_r.owner, "UPDATE gapto.hechos_financieros SET estado = 'ANULADO', anulado_at = "
                                           "now(), motivo_anulacion = 'fixture' WHERE id IN (SELECT hecho_id FROM "
                                           "gapto.hecho_entidades WHERE entidad_id = %s)", (_fianza_sin_k_ni_r.r_id,))
    ficha = f.ficha(_fianza_sin_k_ni_r)
    assert ficha["par"] == "INCONSISTENTE" and ficha["motivo"] == "HECHO_ANULADO"
    assert ficha["fianza"]["importe"] is None and ficha["deposito"]["saldo"] is None   # sin cifras derivadas
    antes = f.huella()
    f.rechazo(f.post(_fianza_sin_k_ni_r, "", f.cuerpo_r(_fianza_sin_k_ni_r)), 409, "FIANZA_INCONSISTENTE",
              "HECHO_ANULADO")
    f.rechazo(f.post(_fianza_sin_k_ni_r, "/recuperacion", f.cuerpo_v(_fianza_sin_k_ni_r)), 409,
              "FIANZA_INCONSISTENTE")
    assert f.huella() == antes


# ================================================================== estados (EST-01..06, §1.2)
def _clase(e: f.Escena) -> tuple[str, str | None]:
    ficha = f.ficha(e)
    return ficha["par"], ficha["motivo"]


def test_est_01_cerrada_liquidada_con_cierre_valido():
    e = f.escena()
    f.r_ok(e)
    f.d_ok(e)
    f.v_ok(e, importe="450.00")
    assert _clase(e) == ("RECUPERACION_TERMINADA", None)


def test_est_02_cerrada_con_otro_motivo_es_inconsistente():
    e = f.escena()
    f.r_ok(e)
    f.d_ok(e)
    h.como_owner(e.owner, "UPDATE gapto.derechos_obligaciones_financieras SET estado = 'CERRADA', motivo_cierre = "
                          "'CANCELADA', fecha_cierre = DATE '2026-11-01' WHERE entidad_id = %s", (e.d_id,))
    assert _clase(e) == ("INCONSISTENTE", "CIERRE_NO_ADMITIDO")                      # M-EST


def test_est_03_d_presente_sin_r():
    e = f.escena()
    f.r_ok(e)
    f.d_ok(e)
    h.como_owner(e.owner, "UPDATE gapto.derechos_obligaciones_financieras SET estado = 'CERRADA', motivo_cierre = "
                          "'OTRO', fecha_cierre = DATE '2026-11-01' WHERE entidad_id = %s", (e.r_id,))
    assert _clase(e) == ("INCONSISTENTE", "R_CERRADA")


def test_est_04_entidad_nominal_ocupada_sin_subtipo_correcto():
    e = f.escena()
    r = e.cli.post("/v1/contextos", json={"id": str(e.r_id), "nombre": "Ocupa el ID nominal",
                                           "tipo_contexto": "EVENTO"}, headers=h.AUTH)
    assert r.status_code == 200, r.text
    assert _clase(e) == ("INCONSISTENTE", "TIPO_INCORRECTO")
    antes = f.huella()
    f.rechazo(f.post(e, "", f.cuerpo_r(e)), 409, "FIANZA_INCONSISTENTE", "TIPO_INCORRECTO")
    assert f.huella() == antes


def test_est_05_sello_discordante_o_duplicado():
    e = f.escena()
    f.r_ok(e)
    with psycopg.connect(h.dsn()) as c:
        with c.transaction():
            cur = c.cursor()
            cur.execute("SET LOCAL ROLE gapto_runtime")
            cur.execute("SELECT set_config('gapto.owner_user_id', %s, true)", (str(e.owner),))
            cur.execute("SELECT set_config('gapto.request_id', %s, true), set_config('gapto.actor_tipo', 'USUARIO', "
                        "true), set_config('gapto.actor_user_id', %s, true)", (str(uuid.uuid4()), str(e.owner)))
            cur.execute("SELECT gapto.fn_registrar_auditoria('entidades', %s, 'ACTUALIZAR', NULL, "
                        "'{\"intencion\": {\"operacion\": \"FIANZA_R\", \"contenido\": {}}}'::jsonb, 'fixture')",
                        (e.r_id,))
    assert _clase(e) == ("INCONSISTENTE", "SELLO_DUPLICADO")                         # REP-04


def test_est_06_saldo_incompatible_con_el_estado():
    e = f.escena()
    f.r_ok(e)
    f.d_ok(e)
    h.como_owner(e.owner, "UPDATE gapto.derechos_obligaciones_financieras SET estado = 'CERRADA', motivo_cierre = "
                          "'LIQUIDADA', fecha_cierre = DATE '2026-11-01' WHERE entidad_id = %s", (e.d_id,))
    assert _clase(e) == ("INCONSISTENTE", "CIERRE_NO_ADMITIDO")


def test_salud_sin_k_y_k_a_otro_contrato():
    e = f.escena()
    f.r_ok(e)
    h.como_owner(e.owner, "DELETE FROM gapto.hecho_entidades WHERE tipo_relacion = 'AFECTA_A' AND entidad_id = %s",
                 (e.cid,))
    assert _clase(e) == ("INCONSISTENTE", "SIN_K")                                   # G-08-k (oraculo de salud)
    antes = f.huella()
    f.rechazo(f.post(e, "/deposito", f.cuerpo_d(e)), 409, "FIANZA_INCONSISTENTE", "SIN_K")   # G-08-dsr
    assert f.huella() == antes
    o = f.escena()
    f.r_ok(o)
    otro = f.c.crear_firmado(o.cli, o.propiedad, o.inquilino, habitacion=2)
    h.como_owner(o.owner, "UPDATE gapto.hecho_entidades SET entidad_id = %s WHERE tipo_relacion = 'AFECTA_A' "
                          "AND entidad_id = %s", (otro["id"], o.cid))
    assert _clase(o) == ("INCONSISTENTE", "K_OTRO_CONTRATO")


def test_d_de_otro_contrato_no_usa_la_r_ajena():
    e = f.escena()
    f.r_ok(e)
    otro = f.c.crear_firmado(e.cli, e.propiedad, e.inquilino, habitacion=2)
    antes = f.huella()
    r = e.cli.post(f"/v1/contratos/{otro['id']}/fianza/deposito",
                   json={**f.cuerpo_d(e), "contrato_row_version": otro["row_version"]}, headers=h.AUTH)
    f.rechazo(r, 422, "FIANZA_INEXISTENTE")                                          # G-08-dc
    assert f.huella() == antes


# ================================================================== atomicidad (§5.3, G-08-at)
@pytest.mark.parametrize("punto", ["posicion", "movimiento", "k", "sello", "diferido"])
def test_rollback_tardio_cero_filas_y_cero_sellos(monkeypatch, punto):
    e = f.escena()
    from app.services.contexto_service import ContextoService
    from app.services.posiciones_service import PosicionesService
    from app.services.tesoreria_service import TesoreriaService
    import app.contratos.fianza as fz

    def tras(objetivo, nombre, sql=None):
        original = getattr(objetivo, nombre)

        def envuelta(*a, **k):
            salida = original(*a, **k)
            if sql is not None:
                a[0].ejecutar(sql)
                return salida
            raise RuntimeError(f"fallo inyectado tras {nombre}")
        monkeypatch.setattr(objetivo, nombre, envuelta)

    if punto == "posicion":
        tras(PosicionesService, "crear_posicion")
    elif punto == "movimiento":
        tras(TesoreriaService, "conciliar")
    elif punto == "k":
        tras(ContextoService, "enriquecer")
    elif punto == "sello":
        tras(fz, "_sellar")
    else:  # fallo al confirmar un constraint diferido (entidad sin subtipo)
        tras(fz, "_sellar", "INSERT INTO gapto.entidades (id, owner_user_id, tipo_entidad, nombre) VALUES "
                            "(gen_random_uuid(), current_setting('gapto.owner_user_id')::uuid, 'CONTEXTO', 'x')")
    antes = f.huella()
    r = f.post(e, "", f.cuerpo_r(e))
    assert r.status_code >= 500, r.text
    assert f.huella() == antes
    assert f.conteos(e)["sellos"] == 0 and f.conteos(e)["posiciones"] == 0

# ================================================================== DEF-01 (I2-D1; ENMIENDA OP8 I2 v0.4 §2)
def _registrar(e: f.Escena) -> dict:
    return f.ficha(e)["acciones"]["registrar"]


def test_def01_inicio_futuro_no_permite_registrar_y_equivale_al_post_sin_escrituras():
    e = f.escena(inicio="2026-12-01")                       # hoy de dominio = 2026-11-20
    assert _registrar(e) == {"permitida": False, "motivo": "FECHA_FUERA_DE_CONTRATO"}
    antes = f.huella()
    f.rechazo(f.post(e, "", f.cuerpo_r(e, fecha=f.HOY)), 422, "FECHA_FUERA_DE_CONTRATO")   # R-C2-01: mismo codigo
    assert f.huella() == antes


def test_def01_inicio_igual_a_hoy_permite_registrar():
    e = f.escena(inicio=f.HOY)
    assert _registrar(e) == {"permitida": True, "motivo": None}
    f.r_ok(e, fecha=f.HOY)


def test_def01_inicio_pasado_permite_registrar():
    e = f.escena(inicio="2026-09-01")
    assert _registrar(e) == {"permitida": True, "motivo": None}


def test_def01_inicio_ya_vigente_y_fecha_futura_en_el_post_da_fecha_futura():
    e = f.escena(inicio="2026-11-15")
    f.rechazo(f.post(e, "", f.cuerpo_r(e, fecha="2026-11-21")), 422, "FECHA_NO_ADMITIDA", "FECHA_FUTURA")


def test_def01_prevalece_el_motivo_previo_del_contrato_no_admitido():
    e = f.escena()
    borrador = f.c.crear(e.cli, e.propiedad, estado="BORRADOR", habitacion=2, inicio="2026-12-01")
    r = e.cli.get(f"/v1/contratos/{borrador['id']}/fianza", headers=h.AUTH)
    assert r.status_code == 200, r.text
    assert r.json()["acciones"]["registrar"] == {"permitida": False, "motivo": "CONTRATO_NO_ADMITE_FIANZA"}


def test_def01_no_aplica_con_r_existente():
    e = f.escena(inicio="2026-09-01")
    f.r_ok(e)
    assert _registrar(e) == {"permitida": False, "motivo": "FIANZA_YA_EXISTE"}
