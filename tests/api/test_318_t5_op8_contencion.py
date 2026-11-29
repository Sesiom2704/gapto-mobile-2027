# ============================================================
# GAPTO MOBILE 2027
# Fichero: test_318_t5_op8_contencion.py
# Ruta: tests/api/test_318_t5_op8_contencion.py
# Descripcion: F06 T5 · E5 op 8 minima · contencion de M3 y «Pendiente con» (CONTRATO_E5_OP8_CONTENCION v0.1.3
#   §1-§5; PE-V023-05). G-CON-1 (6 combinaciones clasificadas), G-CON-2 (fail-closed), G-CON-3 (deteccion exacta),
#   G-CON-4/5/6/7, G-CON-9 (tenant), CON-01..07 con CON-07 ampliado (barrera entre S1 y S2: recuperacion de la
#   concordancia, intercalacion tras S2 y agotamiento de los 3 intentos -> NO_FIABLE).
# Version: 0.1.0 (F06 T5 E5 op 8 minima, parte B, B4)
# ============================================================

from __future__ import annotations

import datetime as dt
import threading
import uuid

import pytest

import f05_01_helpers as fh
import f06_t5_op8_helpers as f
import vs01_api_helpers as h

PENDIENTE = "/v1/terceros/{}/pendiente"


def _pendiente(e: f.Escena, tercero) -> dict:
    r = e.cli.get(PENDIENTE.format(tercero), headers=h.AUTH)
    assert r.status_code == 200, r.text
    return r.json()


def _actor(e: f.Escena, tercero) -> uuid.UUID:
    return f.uno(e, "SELECT id FROM gapto.actores_financieros WHERE tercero_id = %s", (tercero,))


def _ordinaria(e: f.Escena, tercero, tipo: str, importe: str, fecha: str = "2026-10-01") -> uuid.UUID:
    """Posicion ORDINARIA (no nominal) frente al tercero, por el motor certificado (OP-12A con hecho propio)."""
    from decimal import Decimal

    from app.core.contexto import ContextoOperacion
    from app.core.modelos_posicion import DatosAltaPosicion
    from app.services.posiciones_service import PosicionesService

    entidad = uuid.uuid4()
    PosicionesService(fh.unidad()).crear_posicion(
        ContextoOperacion.de_usuario(e.owner, request_id=uuid.uuid4()),
        DatosAltaPosicion(entidad_id=entidad, nombre="Ordinaria", tipo=tipo, contraparte_actor_id=_actor(e, tercero),
                          moneda="EUR", justificacion="DECISION_EXPLICITA",
                          fecha_inicio_seguimiento=dt.date.fromisoformat(fecha), saldo_apertura=Decimal("0"),
                          hecho_id=uuid.uuid4(), fecha_hecho=dt.date.fromisoformat(fecha), concepto="Ordinaria",
                          efecto_id=uuid.uuid4(), vinculo_id=uuid.uuid4(), importe_inicial=Decimal(importe)))
    return entidad


def _m3(e: f.Escena, entidad, accion: str, importe: str = "10.00"):
    cuerpo = {"intencion_id": str(uuid.uuid4()), "importe": importe, "fecha": "2026-11-10"}
    if accion != "perdon":
        cuerpo["cuenta_id"] = str(e.cuenta)
    return e.cli.post(f"/v1/posiciones/{entidad}/{accion}", json=cuerpo, headers=h.AUTH)


# ================================================================== G-CON-1 · M3 bloquea nominales (6 combinaciones)
#: (rol, accion) -> True si, SIN la guarda, el motor la admitiria (prueba de seguridad); False si la rechazaria otro
#: validador (tipo de posicion): entonces solo prueba la PRIORIDAD del 409.
COMBINACIONES = [("R", "cobro", False), ("R", "pago", True), ("R", "perdon", True),
                 ("D", "cobro", True), ("D", "pago", False), ("D", "perdon", True)]


@pytest.mark.parametrize("rol,accion,admitiria", COMBINACIONES)
def test_g_con_1_m3_bloquea_r_y_d(rol, accion, admitiria):
    e = f.escena()
    f.r_ok(e)
    f.d_ok(e)
    entidad = e.r_id if rol == "R" else e.d_id
    antes = f.huella()
    cuerpo = f.rechazo(_m3(e, entidad, accion), 409, "FIANZA_NO_SE_SALDA_AQUI")
    assert f.huella() == antes
    assert cuerpo["mensaje"] == ("Esta posición corresponde a una fianza. No se puede saldar ni perdonar desde aquí. "
                                 "No se ha guardado nada.")
    assert cuerpo["detalle"]["rol"] == rol
    esperado = ("Esta versión aún no permite registrar la devolución de la fianza." if rol == "R" else
                "Puedes recuperar el depósito desde la ficha de la fianza del contrato.")
    assert cuerpo["detalle"]["texto_contextual"] == esperado


def test_g_con_1_d_liquidada_sin_texto_contextual():
    e = f.escena()
    f.r_ok(e)
    f.d_ok(e)
    f.v_ok(e, importe="450.00")
    cuerpo = f.rechazo(_m3(e, e.d_id, "perdon"), 409, "FIANZA_NO_SE_SALDA_AQUI")
    assert "texto_contextual" not in cuerpo["detalle"]


# ================================================================== G-CON-2 · fail-closed sobre INCONSISTENTE
def test_g_con_2_inconsistente_bloqueada_y_fuera_del_neto():
    e = f.escena()
    f.r_ok(e)
    f.d_ok(e)
    h.como_owner(e.owner, "DELETE FROM gapto.hecho_entidades WHERE tipo_relacion = 'AFECTA_A' AND entidad_id = %s",
                 (e.cid,))
    antes = f.huella()
    for entidad, accion in ((e.r_id, "pago"), (e.d_id, "cobro")):
        cuerpo = f.rechazo(_m3(e, entidad, accion), 409, "FIANZA_NO_SE_SALDA_AQUI")
        assert cuerpo["detalle"]["clase"] == "NOMINAL_INCONSISTENTE"
    assert f.huella() == antes
    p = _pendiente(e, e.acreedor)
    assert p["posiciones"] == [] and p["neto"] is None and p["neto_estado"] == "SIN_POSICIONES"
    assert [(x["estado"], x["motivo"], x["saldo"]) for x in p["no_compensables"]] == [("INCONSISTENTE", "SIN_K", None)]


# ================================================================== G-CON-3 · deteccion exacta (no por AFECTA_A)
def test_g_con_3_posicion_ordinaria_con_afecta_a_al_contrato_es_no_nominal():
    e = f.escena()
    f.r_ok(e)  # crea el actor del acreedor
    ordinaria = _ordinaria(e, e.acreedor, "DERECHO_COBRO", "40.00")
    hecho = f.uno(e, "SELECT hecho_id FROM gapto.hecho_entidades WHERE entidad_id = %s", (ordinaria,))
    h.como_owner(e.owner, "INSERT INTO gapto.hecho_entidades (owner_user_id, hecho_id, entidad_id, tipo_relacion, "
                          "principal) VALUES (%s, %s, %s, 'AFECTA_A', false)", (e.owner, hecho, e.cid))
    p = _pendiente(e, e.acreedor)
    assert [x["entidad_id"] for x in p["posiciones"]] == [str(ordinaria)]
    assert [x["entidad_id"] for x in p["no_compensables"]] == [str(e.r_id)]
    r = _m3(e, ordinaria, "cobro")
    assert r.status_code == 200, r.text   # comportamiento certificado de hoy


# ================================================================== G-CON-9 · aislamiento de tenant
def test_g_con_9_nominal_de_otro_owner_no_se_clasifica_ni_revela():
    e = f.escena()
    f.r_ok(e)
    ajeno = f.escena()
    r = _m3(ajeno, e.r_id, "pago")
    f.rechazo(r, 404, "POSICION_NO_ENCONTRADA")
    assert ajeno.cli.get(f"/v1/contratos/{e.cid}/fianza", headers=h.AUTH).status_code == 404


# ================================================================== CON-01..06
def test_con_01_solo_r_no_compensable():
    e = f.escena()
    f.r_ok(e)
    p = _pendiente(e, e.acreedor)
    assert (p["te_debe"], p["le_debes"], p["neto"], p["neto_estado"], p["posiciones"]) == (
        None, None, None, "SIN_POSICIONES", [])                                     # regla (a); M-CON-12
    assert p["no_compensables"] == [{"entidad_id": str(e.r_id), "contrato_id": str(e.cid),
                                     "naturaleza": "FIANZA_RECIBIDA", "direccion": "LE_DEBES", "saldo": "600.00",
                                     "moneda": "EUR", "estado": "SANA", "motivo": None}]


def test_con_02_solo_d_no_compensable_en_su_direccion():
    e = f.escena()
    f.r_ok(e)
    f.d_ok(e)
    p = _pendiente(e, e.organismo)
    assert (p["te_debe"], p["le_debes"], p["neto"], p["neto_estado"]) == (None, None, None, "SIN_POSICIONES")
    assert [(x["naturaleza"], x["direccion"], x["saldo"], x["estado"]) for x in p["no_compensables"]] == [
        ("DEPOSITO_FIANZA", "TE_DEBE", "450.00", "SANA")]                             # G-CON-6


def test_con_03_ambas_clases_ejemplos_r_y_d():
    e = f.escena()
    f.r_ok(e)
    _ordinaria(e, e.acreedor, "DERECHO_COBRO", "40.00")
    p = _pendiente(e, e.acreedor)
    assert (p["te_debe"], p["le_debes"], p["neto"], p["neto_estado"]) == ("40.00", "0.00", "40.00", "DETERMINADO")
    assert [(x["direccion"], x["saldo"]) for x in p["no_compensables"]] == [("LE_DEBES", "600.00")]  # G-CON-4/5
    f.d_ok(e)
    _ordinaria(e, e.organismo, "OBLIGACION_PAGO", "20.00")
    p = _pendiente(e, e.organismo)
    assert (p["te_debe"], p["le_debes"], p["neto"], p["neto_estado"]) == ("0.00", "20.00", "-20.00", "DETERMINADO")
    assert [(x["direccion"], x["saldo"]) for x in p["no_compensables"]] == [("TE_DEBE", "450.00")]


def test_con_04_nominal_inconsistente_con_saldo_no_fiable_no_contamina_el_neto():
    e = f.escena()
    f.r_ok(e)
    _ordinaria(e, e.acreedor, "DERECHO_COBRO", "40.00")
    h.como_owner(e.owner, "UPDATE gapto.derechos_obligaciones_financieras SET saldo_apertura = NULL, "
                          "fecha_inicio_seguimiento = NULL WHERE entidad_id = %s", (e.r_id,))
    p = _pendiente(e, e.acreedor)
    assert (p["te_debe"], p["le_debes"], p["neto"], p["neto_estado"]) == ("40.00", "0.00", "40.00", "DETERMINADO")
    assert [(x["estado"], x["motivo"], x["saldo"]) for x in p["no_compensables"]] == [
        ("INCONSISTENTE", "SALDO_NO_FIABLE", None)]                                  # G-CON-7; M-CON-11


def test_con_05_fallo_previo_de_op20_responde_como_hoy():
    def con_incoherencia(con_fianza: bool):
        e = f.escena()
        if con_fianza:
            f.r_ok(e)
        else:  # sin fianza: el actor del acreedor se crea como dato sintetico
            h.como_owner(e.owner, "INSERT INTO gapto.actores_financieros (id, owner_user_id, tercero_id) "
                                  "VALUES (gen_random_uuid(), %s, %s)", (e.owner, e.acreedor))
        o = _ordinaria(e, e.acreedor, "DERECHO_COBRO", "40.00")
        h.como_owner(e.owner, "UPDATE gapto.hechos_financieros SET moneda = 'USD' WHERE id IN (SELECT hecho_id FROM "
                              "gapto.hecho_entidades WHERE entidad_id = %s)", (o,))
        r = e.cli.get(PENDIENTE.format(e.acreedor), headers=h.AUTH)
        return r.status_code, (r.json() or {}).get("codigo")
    hoy, con = con_incoherencia(False), con_incoherencia(True)
    assert con == hoy and hoy[0] >= 400, (hoy, con)                                  # (f); M-CON-13


def test_con_06_nominal_cerrada_fuera_del_segmento_vivo():
    e = f.escena()
    f.r_ok(e)
    f.d_ok(e)
    f.v_ok(e, importe="450.00")
    p = _pendiente(e, e.organismo)
    assert p["neto_estado"] == "SIN_POSICIONES" and "no_compensables" not in p       # (d)
    h.como_owner(e.owner, "UPDATE gapto.derechos_obligaciones_financieras SET estado = 'CERRADA', motivo_cierre = "
                          "'OTRO', fecha_cierre = DATE '2026-11-15' WHERE entidad_id = %s", (e.r_id,))
    p = _pendiente(e, e.acreedor)
    assert "no_compensables" not in p                                                # (e) limite declarado
    f.rechazo(_m3(e, e.r_id, "pago"), 409, "FIANZA_NO_SE_SALDA_AQUI")                # M3 la bloquea igual
    assert f.ficha(e)["motivo"] == "R_CERRADA"


# ================================================================== CON-07 ampliado (barrera entre S1 y S2)
def _barrera(monkeypatch, accion, *, antes_de_s2: bool, veces: int = 1):
    """Ejecuta `accion` (otra conexion, otro cliente) intercalada justo antes (o despues) de S2, `veces` veces."""
    from app.contratos import fianza_identidad as fi
    original = fi.leer_agregados
    llamadas = {"n": 0, "hilo": None}

    def envuelta(sesion, contratos, owner=None):
        # Solo cuenta las lecturas S2 de la peticion «Pendiente con» (la V intercalada corre en otro hilo).
        if llamadas["hilo"] is None:
            llamadas["hilo"] = threading.get_ident()
        if threading.get_ident() != llamadas["hilo"]:
            return original(sesion, contratos, owner)
        llamadas["n"] += 1
        if antes_de_s2 and llamadas["n"] <= veces:
            accion(llamadas["n"])
        salida = original(sesion, contratos, owner)
        if not antes_de_s2 and llamadas["n"] <= veces:
            accion(llamadas["n"])
        return salida

    monkeypatch.setattr(fi, "leer_agregados", envuelta)
    return llamadas


def _escena_con_d_150():
    e = f.escena()
    f.r_ok(e)
    f.d_ok(e)
    f.v_ok(e, importe="300.00")
    otro = h.cliente(e.owner, reloj=__import__("f05_05_helpers").reloj(f.RELOJ))
    cuerpo = f.cuerpo_v(e, importe="150.00", fecha="2026-11-15")
    return e, otro, cuerpo


def test_con_07_v_final_entre_s1_y_s2_reintenta_y_responde_el_estado_posterior(monkeypatch):
    e, otro, cuerpo = _escena_con_d_150()

    def v_final(_):
        r = otro.post(f.ruta(e, "/recuperacion"), json=cuerpo, headers=h.AUTH)
        assert r.status_code == 200, r.text

    llamadas = _barrera(monkeypatch, v_final, antes_de_s2=True)
    p = _pendiente(e, e.organismo)
    assert llamadas["n"] == 2                                                        # S1+S2 repetida una vez
    assert p["neto_estado"] == "SIN_POSICIONES" and "no_compensables" not in p       # (ii); M-CON-14


def test_con_07_v_final_tras_s2_responde_el_estado_anterior(monkeypatch):
    e, otro, cuerpo = _escena_con_d_150()

    def v_final(_):
        assert otro.post(f.ruta(e, "/recuperacion"), json=cuerpo, headers=h.AUTH).status_code == 200

    _barrera(monkeypatch, v_final, antes_de_s2=False)
    p = _pendiente(e, e.organismo)
    assert [(x["saldo"], x["estado"]) for x in p["no_compensables"]] == [("150.00", "SANA")]     # (i)


def test_con_07_agotamiento_de_los_tres_intentos_no_fiable(monkeypatch):
    e, otro, _ = _escena_con_d_150()

    def v_parcial(n):
        version = otro.get(f.ruta(e), headers=h.AUTH).json()["deposito"]["row_version"]
        r = otro.post(f.ruta(e, "/recuperacion"), json={
            "intencion_id": str(uuid.uuid4()), "importe": "10.00", "fecha": "2026-11-15", "cuenta_id": str(e.cuenta),
            "deposito_row_version": version}, headers=h.AUTH)
        assert r.status_code == 200, r.text

    llamadas = _barrera(monkeypatch, v_parcial, antes_de_s2=True, veces=3)
    p = _pendiente(e, e.organismo)
    assert llamadas["n"] == 3                                                        # (iii) rama de agotamiento
    assert [(x["saldo"], x["estado"], x["motivo"]) for x in p["no_compensables"]] == [
        (None, "NO_FIABLE", "LECTURA_CONCURRENTE")]
    assert p["neto_estado"] == "SIN_POSICIONES"


# ================================================================== CON-08 · equivalencia JSON sin nominales
def test_con_08_equivalencia_json_sin_nominales():
    """Sin posiciones nominales, «Pendiente con» devuelve EXACTAMENTE las claves de hoy (exclude_unset; sin
    `no_compensables`), tambien con una fianza registrada frente a OTRO tercero (caso de test_199: cena)."""
    import f05_06_m3_helpers as m
    e = f.escena()
    f.r_ok(e)
    tania, carlos = m.persona(e.cli, "Tania"), m.persona(e.cli, "Carlos")
    _, r = m.cena(e.cli, e.cuenta, tania, carlos)
    assert r.status_code == 200, r.text
    p = _pendiente(e, tania)
    assert set(p) == {"tercero_id", "nombre", "te_debe", "le_debes", "neto", "neto_estado", "posiciones", "aviso"}
    assert set(p["posiciones"][0]) == {"entidad_id", "entidad_row_version", "tipo", "nombre", "saldo", "estado",
                                       "apertura_indeterminada", "origen_hecho_id", "origen_fecha", "origen_concepto",
                                       "origen_tercero"}
    assert (p["te_debe"], p["le_debes"], p["neto"], p["neto_estado"]) == ("15.00", "0.00", "15.00", "DETERMINADO")
