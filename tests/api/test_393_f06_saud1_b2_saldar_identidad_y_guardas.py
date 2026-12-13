# ============================================================
# GAPTO MOBILE 2027
# Fichero: test_393_f06_saud1_b2_saldar_identidad_y_guardas.py
# Ruta: tests/api/test_393_f06_saud1_b2_saldar_identidad_y_guardas.py
# Descripcion: S-AUD-1 fase 1 · B2 (A2 Saldar), solo pruebas (13j-2). Cubre:
#   - H-04: una prueba por guarda que no tenia prueba propia o cuyo mutante no tenia oraculo: fecha futura (y su
#     frontera: hoy se admite), tercero inexistente en el writer, posicion inexistente (NO_VISIBLE), cruce de modos,
#     modo no valido, importes no validos (NaN, Infinity, negativo, texto, ausente), UUID no valido y campo obligatorio
#     ausente (sin 500), rechazo con `reintentable` False y detalle, cuenta sin capacidad (texto de integracion de B3),
#     cuenta cerrada (CUENTA_DESCONOCIDA tipado) y autorizacion en las dos rutas. Son los oraculos del arnes
#     scripts/mutantes/f06_saud1_b2_saldar.py.
#   - H-01 (identidad del comando), SIN corregir: la huella sellada debe distinguir cuenta, fecha y tercero.
#     Cuenta y fecha distintas -> 409. Tercero distinto, representaciones equivalentes de fecha (otro formato, con
#     hora y zona) o de importe, y la respuesta completa del replay: ROJAS por defecto de producto (sin xfail, 13k).
#     Una fecha mal formada da 500 en lugar de un rechazo tipado: ROJA.
#   - C-03 (AJ-C33-09): la lectura debe llevar el estado nominal de la lista cerrada; hoy colapsa en un booleano: ROJAS.
#   Datos sinteticos; base desechable (GAPTO_TEST_DATABASE_URL). Helpers propios (no se toca ningun helper comun).
# Version: 0.1.0 (S-AUD-1 fase 1 · B2, decision 13j-2)
# Version: 0.1.1 (S-AUD-1 fase 1 · B2, calibracion t1): cierre con enabled=false (ck_cuentas__cierre_deshabilita);
#   defecto nuevo del replay (respuesta no identica a la original: cerrada y saldo_restante), xfail estricto y su
#   demostracion positiva.
# Version: 0.2.0 (S-AUD-1 consolidado, decision 13k, AJ-C33-07/09): sin xfail; las pruebas que fallan por defecto de
#   producto quedan ROJAS. Se retiran las «demostraciones positivas» del defecto (acomodaban el oraculo al defecto).
#   Nuevas: normalizacion temporal con hora y zona, replay equivalente legitimo y C-03 (estado nominal de la lectura).
# Version: 0.3.0 (S-AUD-1 F2 · B2 · S-F2-B2-03, decision 13q-4 y respuesta de la orquestacion en 13r): el oraculo
#   de la misma fecha con hora y zona (antes l. 313, «es replay») pasa a 422 FECHA_NO_VALIDA sin efectos: 13q-4
#   dispone literalmente que una fecha «mal formada, o con hora o zona» es 422 de validacion. Unico oraculo
#   cambiado; los demas, intactos.
# ============================================================
from __future__ import annotations

import decimal
import uuid

import pytest

import f05_06_m3_helpers as m
import f05_05_helpers as x
import vs01_api_helpers as h

D = decimal.Decimal
HOY = "2026-10-20"


@pytest.fixture()
def t():
    owner, actor = h.crear_tenant()
    cta = h.crear_cuenta(owner, [(actor, 100)], tipo="CORRIENTE")
    cli = h.cliente(owner, reloj=x.reloj(f"{HOY}T12:00:00"), saldar_a2=True)
    tania, carlos = m.persona(cli, "Tania"), m.persona(cli, "Carlos")
    return owner, actor, cli, cta, tania, carlos


def _cod(r):
    return r.json().get("codigo")


def _derecho(cli, owner, cuenta, tercero, importe: str, fecha: str) -> uuid.UUID:
    c = m.cuerpo(f"{D(importe) * 2:.2f}", pagado_por=m.con_cuenta(cuenta), fecha=fecha, nota="Gasto",
                 reparto=m.repartir(importe, (tercero, importe, "SI")))
    r = m.registrar(cli, c)
    assert r.status_code == 200, r.text
    return m.entidad_de_posicion(owner, uuid.UUID(c["intencion_id"]))


def _cuerpo(cuenta, importe, elegidas, *, modo="MANUAL", fecha="2026-10-15", intencion_id=None, **extra) -> dict:
    c = {"intencion_id": str(intencion_id or uuid.uuid4()), "modo": modo, "importe": importe,
         "cuenta_id": str(cuenta), "fecha": fecha, **extra}
    if elegidas is not None:
        c["posiciones_elegidas"] = [str(e) for e in elegidas]
    return c


def _post(cli, tercero, c, headers=h.AUTH):
    return cli.post(f"/v1/terceros/{tercero}/saldar", json=c, headers=headers)


def _saldo(owner, entidad) -> D:
    return m.uno(owner, "SELECT p.saldo_apertura + coalesce(sum(e.importe_delta), 0) FROM "
                        "gapto.derechos_obligaciones_financieras p LEFT JOIN gapto.hecho_entidades v "
                        "ON v.entidad_id = p.entidad_id AND v.efecto_id IS NOT NULL LEFT JOIN gapto.hecho_efectos e "
                        "ON e.id = v.efecto_id WHERE p.entidad_id = %s GROUP BY p.saldo_apertura", (entidad,))[0]


def _sin_efectos(owner, antes, r, status, codigo):
    assert (r.status_code, _cod(r)) == (status, codigo), r.text
    assert r.json()["reintentable"] is False, r.text
    assert m.huella(owner) == antes


# ------------------------------------------------------------------ rutas.py · autorizacion en las dos rutas
def test_sin_token_401_en_lectura_y_writer(t):
    owner, _, cli, cta, tania, _ = t
    a = _derecho(cli, owner, cta, tania, "10.00", "2026-10-03")
    antes = m.huella(owner)
    malo = {"Authorization": "Bearer otro"}
    assert (cli.get(f"/v1/terceros/{tania}/saldar", headers=malo).status_code,
            _cod(cli.get(f"/v1/terceros/{tania}/saldar", headers=malo))) == (401, "NO_AUTORIZADO")
    r = _post(cli, tania, _cuerpo(cta, "5.00", [a]), headers=malo)
    assert (r.status_code, _cod(r)) == (401, "NO_AUTORIZADO"), r.text
    assert m.huella(owner) == antes


# ------------------------------------------------------------------ escritor · TERCERO_NO_ENCONTRADO y NO_VISIBLE
def test_writer_tercero_inexistente_404_sin_efectos(t):
    owner, _, cli, cta, tania, _ = t
    a = _derecho(cli, owner, cta, tania, "10.00", "2026-10-03")
    antes = m.huella(owner)
    _sin_efectos(owner, antes, _post(cli, uuid.uuid4(), _cuerpo(cta, "5.00", [a])), 404, "TERCERO_NO_ENCONTRADO")
    assert _saldo(owner, a) == D("10")


def test_writer_posicion_inexistente_no_visible_sin_efectos(t):
    owner, _, cli, cta, tania, _ = t
    a = _derecho(cli, owner, cta, tania, "10.00", "2026-10-03")
    fantasma = uuid.uuid4()
    antes = m.huella(owner)
    r = _post(cli, tania, _cuerpo(cta, "5.00", [a, fantasma]))
    _sin_efectos(owner, antes, r, 409, "POSICION_NO_ELEGIBLE")
    assert r.json()["detalle"]["posiciones"] == [{"entidad_id": str(fantasma), "motivo": "NO_VISIBLE"}]


# ------------------------------------------------------------------ escritor · FECHA_FUTURA y su frontera
def test_fecha_futura_422_sin_efectos(t):
    owner, _, cli, cta, tania, _ = t
    a = _derecho(cli, owner, cta, tania, "10.00", "2026-10-03")
    antes = m.huella(owner)
    _sin_efectos(owner, antes, _post(cli, tania, _cuerpo(cta, "5.00", [a], fecha="2026-10-21")), 422, "FECHA_FUTURA")
    assert _saldo(owner, a) == D("10")


def test_fecha_de_hoy_se_admite(t):
    owner, _, cli, cta, tania, _ = t
    a = _derecho(cli, owner, cta, tania, "10.00", "2026-10-03")
    r = _post(cli, tania, _cuerpo(cta, "5.00", [a], fecha=HOY))
    assert r.status_code == 200, r.text
    assert _saldo(owner, a) == D("5")


# ------------------------------------------------------------------ reparto.validar · DTO
def test_cruce_de_modos_campo_no_admitido(t):
    owner, _, cli, cta, tania, _ = t
    a = _derecho(cli, owner, cta, tania, "10.00", "2026-10-03")
    antes = m.huella(owner)
    r = _post(cli, tania, _cuerpo(cta, "5.00", [a], modo="ANTIGUEDAD"))
    _sin_efectos(owner, antes, r, 422, "CAMPO_NO_ADMITIDO")
    assert r.json()["detalle"] == {"campos": ["posiciones_elegidas"]}


def test_modo_no_valido(t):
    owner, _, cli, cta, tania, _ = t
    a = _derecho(cli, owner, cta, tania, "10.00", "2026-10-03")
    antes = m.huella(owner)
    _sin_efectos(owner, antes, _post(cli, tania, _cuerpo(cta, "5.00", [a], modo="FIFO")), 422, "MODO_NO_VALIDO")


@pytest.mark.parametrize("importe", ["NaN", "Infinity", "-1.00", "abc", None])
def test_importe_no_valido(t, importe):
    owner, _, cli, cta, tania, _ = t
    a = _derecho(cli, owner, cta, tania, "10.00", "2026-10-03")
    c = _cuerpo(cta, importe, [a])
    if importe is None:
        del c["importe"]
    antes = m.huella(owner)
    _sin_efectos(owner, antes, _post(cli, tania, c), 422, "IMPORTE_NO_VALIDO")


def test_uuid_no_valido_en_la_seleccion_es_422_tipado(t):
    """Hoy el codigo es CAMPO_NO_ADMITIDO (impreciso; Paso 0 B2-0912L-23, clase C). Aqui solo se exige el rechazo
    tipado sin efectos y nunca un 500; el codigo preciso es decision de la fase 2."""
    owner, _, cli, cta, tania, _ = t
    a = _derecho(cli, owner, cta, tania, "10.00", "2026-10-03")
    c = _cuerpo(cta, "5.00", [a])
    c["posiciones_elegidas"].append("no-es-un-uuid")
    antes = m.huella(owner)
    r = _post(cli, tania, c)
    assert r.status_code == 422 and _cod(r) not in (None, "INTERNO"), r.text
    assert m.huella(owner) == antes


def test_campo_obligatorio_ausente_es_422_tipado(t):
    owner, _, cli, cta, tania, _ = t
    a = _derecho(cli, owner, cta, tania, "10.00", "2026-10-03")
    c = _cuerpo(cta, "5.00", [a])
    del c["cuenta_id"]
    antes = m.huella(owner)
    r = _post(cli, tania, c)
    assert r.status_code == 422 and _cod(r) not in (None, "INTERNO"), r.text
    assert m.huella(owner) == antes


# ROJA POR DEFECTO DE PRODUCTO (fase 2; 13k: sin xfail). FASE 2 (S-AUD-1 B2): una fecha mal formada se parsea dentro
#   de la UdT (escritor.py:176, date.fromisoformat) y sale como 500 INTERNO, no como 422 tipado
def test_fecha_mal_formada_es_422_tipado(t):
    owner, _, cli, cta, tania, _ = t
    a = _derecho(cli, owner, cta, tania, "10.00", "2026-10-03")
    antes = m.huella(owner)
    r = _post(cli, tania, _cuerpo(cta, "5.00", [a], fecha="2026-13-45"))
    assert r.status_code == 422 and _cod(r) not in (None, "INTERNO"), r.text
    assert m.huella(owner) == antes


# ------------------------------------------------------------------ rutas.rechazo · forma del rechazo
def test_rechazo_lleva_detalle_y_no_es_reintentable(t):
    owner, _, cli, cta, tania, _ = t
    a = _derecho(cli, owner, cta, tania, "10.00", "2026-10-03")
    r = _post(cli, tania, _cuerpo(cta, "10.01", [a]))
    assert r.status_code == 409 and r.json() == {
        "codigo": "IMPORTE_SUPERA_LO_ELEGIDO",
        "mensaje": "El importe supera lo que te deben en lo elegido. No se ha guardado nada.",
        "reintentable": False, "detalle": {"elegible": "10.0000", "importe": "10.01"}}, r.text


def test_cuenta_sin_capacidad_rechazo_de_integracion_de_b3(t):
    from app.api import errores_http as eh
    owner, yo, cli, cta, tania, _ = t
    a = _derecho(cli, owner, cta, tania, "10.00", "2026-10-03")
    sin_ingreso = h.crear_cuenta(owner, [(yo, 100)], capacidades=("PAGAR_GASTO",))
    antes = m.huella(owner)
    r = _post(cli, tania, _cuerpo(sin_ingreso, "5.00", [a]))
    assert r.status_code == 409 and _cod(r) == "CUENTA_SIN_CAPACIDAD", r.text
    esperado = eh.rechazo_integracion("CUENTA_SIN_CAPACIDAD", r.json()["detalle"])
    assert (r.status_code, r.json()) == esperado
    assert r.json()["detalle"]["operacion"] == "INGRESO" and r.json()["detalle"]["capacidad"] == "RECIBIR_INGRESO"
    assert m.huella(owner) == antes


def test_cuenta_cerrada_rechazo_tipado(t):
    owner, _, cli, cta, tania, _ = t
    a = _derecho(cli, owner, cta, tania, "10.00", "2026-10-03")
    h.como_owner(owner, "UPDATE gapto.cuentas SET fecha_cierre = DATE '2026-10-10', enabled = false WHERE id = %s",
                 (cta,))
    antes = m.huella(owner)
    _sin_efectos(owner, antes, _post(cli, tania, _cuerpo(cta, "5.00", [a])), 422, "CUENTA_DESCONOCIDA")


# ------------------------------------------------------------------ H-01 · identidad del comando (sin corregir)
def _primero(t):
    owner, yo, cli, cta, tania, carlos = t
    a = _derecho(cli, owner, cta, tania, "10.00", "2026-10-03")
    c = _cuerpo(cta, "5.00", [a])
    r = _post(cli, tania, c)
    assert r.status_code == 200 and r.json()["idempotente"] is False, r.text
    return owner, yo, cli, cta, tania, carlos, a, c, r.json()


def test_replay_identico_es_idempotente(t):
    owner, _, cli, _, tania, _, _, c, original = _primero(t)
    antes = m.huella(owner)
    r = _post(cli, tania, c)
    assert r.status_code == 200 and r.json()["idempotente"] is True, r.text
    assert r.json()["movimiento_id"] == original["movimiento_id"] and m.huella(owner) == antes


def test_misma_intencion_con_otra_cuenta_es_409(t):
    owner, yo, cli, _, tania, _, a, c, _ = _primero(t)
    otra = h.crear_cuenta(owner, [(yo, 100)], tipo="CORRIENTE")
    antes = m.huella(owner)
    _sin_efectos(owner, antes, _post(cli, tania, dict(c, cuenta_id=str(otra))), 409,
                 "IDENTIDAD_REUTILIZADA_CON_OTRA_INTENCION")
    assert _saldo(owner, a) == D("5")


def test_misma_intencion_con_otra_fecha_es_409(t):
    owner, _, cli, _, tania, _, a, c, _ = _primero(t)
    antes = m.huella(owner)
    _sin_efectos(owner, antes, _post(cli, tania, dict(c, fecha="2026-10-16")), 409,
                 "IDENTIDAD_REUTILIZADA_CON_OTRA_INTENCION")
    assert _saldo(owner, a) == D("5")


# ROJA POR DEFECTO DE PRODUCTO (fase 2; 13k: sin xfail). FASE 2 · H-01 (R-C32-05): el tercero de la URL no esta en la
#   huella (reparto.py:385-388); el replay contra OTRO tercero visible devuelve el resultado original como idempotente
#   (escritor.py:182-187) en lugar de 409
def test_misma_intencion_contra_otro_tercero_es_409(t):
    owner, _, cli, _, _, carlos, a, c, _ = _primero(t)
    antes = m.huella(owner)
    r = _post(cli, carlos, c)
    assert (r.status_code, _cod(r)) == (409, "IDENTIDAD_REUTILIZADA_CON_OTRA_INTENCION"), r.text
    assert m.huella(owner) == antes


# ROJA POR DEFECTO DE PRODUCTO (fase 2; 13k: sin xfail). FASE 2 · R-A2-07c: el replay no devuelve el resultado
#   original: rehace las cobradas con saldo_restante None y cerrada False (escritor.py:155-156)
def test_replay_devuelve_la_respuesta_original_completa(t):
    owner, _, cli, cta, tania, _ = t
    a = _derecho(cli, owner, cta, tania, "10.00", "2026-10-03")
    b = _derecho(cli, owner, cta, tania, "10.00", "2026-10-04")
    c = _cuerpo(cta, "15.00", [a, b])
    r = _post(cli, tania, c)
    assert r.status_code == 200, r.text
    r2 = _post(cli, tania, c)
    assert r2.status_code == 200 and r2.json()["idempotente"] is True, r2.text
    assert r2.json()["cobradas"] == r.json()["cobradas"], (r.json()["cobradas"], r2.json()["cobradas"])


# ROJA POR DEFECTO DE PRODUCTO (fase 2; 13k: sin xfail). FASE 2 · H-01: la fecha se sella como texto crudo del cuerpo
#   (reparto.py:388, str(self.fecha)); la misma fecha escrita de otra forma admitida por date.fromisoformat se trata
#   como otra intencion (409)
def test_misma_fecha_en_otra_representacion_es_replay(t):
    owner, _, cli, _, tania, _, _, c, _ = _primero(t)
    r = _post(cli, tania, dict(c, fecha=c["fecha"].replace("-", "")))
    assert r.status_code == 200 and r.json()["idempotente"] is True, r.text


# ROJA POR DEFECTO DE PRODUCTO (fase 2; 13k: sin xfail). FASE 2 · H-01: el importe se sella como str(Decimal) sin
#   normalizar (reparto.py:387); 5 y 5.00 son el mismo importe y dan 409
def test_mismo_importe_en_otra_escala_es_replay(t):
    owner, _, cli, _, tania, _, _, c, _ = _primero(t)
    r = _post(cli, tania, dict(c, importe="5"))
    assert r.status_code == 200 and r.json()["idempotente"] is True, r.text


# ORACULO CAMBIADO POR DECISION (13q-4; respuesta de la orquestacion en 13r a S-F2-B2-03): una fecha con hora y zona
#   no se normaliza; es una fecha mal formada -> 422 FECHA_NO_VALIDA de validacion, sin efectos. Antes (fase 1, 13k)
#   esperaba replay 200.
def test_misma_fecha_con_hora_y_zona_es_422(t):
    owner, _, cli, _, tania, _, _, c, _ = _primero(t)
    antes = m.huella(owner)
    r = _post(cli, tania, dict(c, fecha=c["fecha"] + "T10:00:00+02:00"))
    assert (r.status_code, r.json().get("codigo")) == (422, "FECHA_NO_VALIDA"), r.text
    assert m.huella(owner) == antes


def test_replay_equivalente_seleccion_en_otro_orden_es_idempotente(t):
    """Replay equivalente legitimo (AJ-C33-07): mismo contenido con la seleccion en otro orden."""
    owner, _, cli, cta, tania, _ = t
    a = _derecho(cli, owner, cta, tania, "10.00", "2026-10-03")
    b = _derecho(cli, owner, cta, tania, "10.00", "2026-10-04")
    c = _cuerpo(cta, "15.00", [a, b])
    r = _post(cli, tania, c)
    assert r.status_code == 200, r.text
    antes = m.huella(owner)
    r2 = _post(cli, tania, dict(c, posiciones_elegidas=list(reversed(c["posiciones_elegidas"]))))
    assert r2.status_code == 200 and r2.json()["idempotente"] is True, r2.text
    assert r2.json()["movimiento_id"] == r.json()["movimiento_id"] and m.huella(owner) == antes


# ------------------------------------------------------------------ C-03 · estado nominal de la lectura (AJ-C33-09)
# Contrato tanda A v0.2.2, C-03: «toda magnitud de lectura lleva un estado de esta lista cerrada: CONOCIDO, PARCIAL,
# DESCONOCIDO, MAS_ADELANTE, NO_APLICA» y «el 0 es un resultado numerico, nunca un estado de ausencia». La lectura de
# Saldar (elegibilidad.resumen, la que sirve GET /v1/terceros/{id}/saldar) solo da `exhaustivo` booleano: colapsa en
# False tanto «subtotal conocido y faltan componentes» (PARCIAL) como «ningun componente conocido» (DESCONOCIDO), y en
# ese segundo caso presenta 0.00. ROJAS POR DEFECTO DE PRODUCTO (fase 2, AJ-C33-09).
ESTADOS_C03 = {"CONOCIDO", "PARCIAL", "DESCONOCIDO", "MAS_ADELANTE", "NO_APLICA"}


def _ev(motivo, saldo):
    import datetime as dt
    from app.saldar import elegibilidad as el
    return el.Evaluacion(uuid.uuid4(), "DERECHO_COBRO", uuid.uuid4(), "EUR", None if saldo is None else D(saldo),
                         uuid.uuid4(), dt.date(2026, 10, 3), motivo)


def _resumen(*evs):
    from app.saldar import elegibilidad as el
    return el.resumen(list(evs))


def test_c03_subtotal_con_componente_indeterminado_es_parcial():
    j = _resumen(_ev(None, "10"), _ev("SALDO_INDETERMINADO", None))
    assert j.get("estado") == "PARCIAL", j


def test_c03_ningun_componente_conocido_es_desconocido_y_no_cero():
    j = _resumen(_ev("SALDO_INDETERMINADO", None))
    assert j.get("estado") == "DESCONOCIDO" and j["elegible"] != "0.00", j


def test_c03_lectura_completa_es_conocido():
    j = _resumen(_ev(None, "10"), _ev(None, "5"))
    assert j.get("estado") == "CONOCIDO" and j["elegible"] == "15.00", j


def test_c03_la_lectura_http_lleva_el_estado_nominal(t):
    owner, _, cli, cta, tania, _ = t
    _derecho(cli, owner, cta, tania, "10.00", "2026-10-03")
    j = cli.get(f"/v1/terceros/{tania}/saldar", headers=h.AUTH).json()
    assert j.get("estado") in ESTADOS_C03 and j.get("estado") == "CONOCIDO", j
