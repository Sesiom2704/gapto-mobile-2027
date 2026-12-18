# ============================================================
# GAPTO MOBILE 2027
# Fichero: test_375_f06_m2_saldar.py
# Ruta: tests/api/test_375_f06_m2_saldar.py
# Descripcion: F06 0912L tanda A · A2 Saldar (contrato §A2.2-§A2.4). Una prueba por regla y por exclusion:
#   exposicion bloqueada (R-A2-09), elegibilidad positiva y unica (R-A2-05b, una por exclusion), reparto en el
#   servidor por origen_fecha (R-A2-02), exceso (R-A2-03), P-3 (R-A2-04), todo o nada (R-A2-01/11), un movimiento y
#   N REEMBOLSO que lo consumen (R-A2-08), replay y conflicto (R-A2-07c), ANTIGUEDAD en STOP (R-A2-07b caso B),
#   bloqueo antes de releer saldos y serie determinista frente a cobro unitario, perdon y alta de posicion.
# Version: 0.1.0 (F06 0912L tanda A · A2)
# Version: 0.1.1 (F06 0912L tanda A · A2, primera tests/api dirigida): R-A2-07 comprueba el prefijo evaluar -> raiz ->
#   evaluar; las re-adquisiciones reentrantes de la raiz por el escritor de posiciones se admiten (solo raiz, mismas posiciones).
# Version: 0.1.2 (S-AUD-1 F2 · B2 · STOP-10, AJ-C33-09; decision 13p-2): los asertos de `exhaustivo` de 0.1.1 (l. 109 y
#   l. 122) pasan al estado nominal de C-03 (oraculos LEGITIMOS segun ORACULOS_AFECTADOS_v1.0 §3; el de solo cerradas
#   lo fija 13p-2: CONOCIDO = 0.00 y exhaustivo). Ningun otro aserto cambia.
# Version: 0.1.3 (S-AUD-1 cierre delta · B2, decision 14a-3.2; S-F2b-B2-01 / S-DELTA-01): oraculos DETERMINISTAS de
#   M-A2-ORDEN y M-A2-DESEMPATE. La entidad de cada derecho es uuid5(intencion, «posicion.<tercero>»)
#   (ejecucion_reparto._id): se eligen las intenciones para fijar el orden de los identificadores y se parametrizan
#   LOS DOS ordenes (identificador a favor y en contra de la fecha; menor identificador creado primero y segundo, con
#   el orden de la cadena invertida siempre distinto). Solo cambian los datos; los asertos son los mismos y se anaden
#   la comprobacion de la entidad prevista y el estado 200 del desempate.
# ============================================================
from __future__ import annotations

import ast
import datetime as dt
import decimal
import pathlib
import threading
import uuid

import pytest

import f05_06_m3_helpers as m
import f05_05_helpers as x
import vs01_api_helpers as h

D = decimal.Decimal
RAIZ = pathlib.Path(__file__).resolve().parents[2]
BACKEND = RAIZ / "backend" / "app"


@pytest.fixture()
def t():
    owner, actor = h.crear_tenant()
    cta = h.crear_cuenta(owner, [(actor, 100)], tipo="CORRIENTE")
    cli = h.cliente(owner, reloj=x.reloj("2026-10-20T12:00:00"), saldar_a2=True)
    tania, carlos = m.persona(cli, "Tania"), m.persona(cli, "Carlos")
    return owner, actor, cli, cta, tania, carlos


def _cod(r):
    return r.json().get("codigo")


def _derecho(cli, owner, cuenta, tercero, importe: str, fecha: str, intencion_id=None) -> uuid.UUID:
    """Gasto pagado por mi y repartido: `tercero` me debe `importe` (derecho de GASTO, origen acreditado)."""
    c = m.cuerpo(f"{D(importe) * 2:.2f}", pagado_por=m.con_cuenta(cuenta), fecha=fecha, nota="Gasto",
                 reparto=m.repartir(importe, (tercero, importe, "SI")), intencion_id=intencion_id)
    r = m.registrar(cli, c)
    assert r.status_code == 200, r.text
    entidad = m.entidad_de_posicion(owner, uuid.UUID(c["intencion_id"]))
    if intencion_id is not None:                                  # 14a-3.2: el dato fijado es el que se usa
        assert entidad == _entidad_prevista(intencion_id, tercero)
    return entidad


def _entidad_prevista(intencion_id: uuid.UUID, tercero) -> uuid.UUID:
    from app.api.ejecucion_reparto import _id
    return _id(intencion_id, f"posicion.{tercero}")


def _intenciones(tercero, cumple) -> tuple[uuid.UUID, uuid.UUID]:
    """14a-3.2: par de intenciones cuyas entidades (e1, e2) cumplen `cumple` (orden de identificadores fijado)."""
    base = uuid.uuid4()
    for n in range(10_000):
        i1, i2 = uuid.uuid5(base, f"primera.{n}"), uuid.uuid5(base, f"segunda.{n}")
        if cumple(str(_entidad_prevista(i1, tercero)), str(_entidad_prevista(i2, tercero))):
            return i1, i2
    raise AssertionError("sin par de intenciones para el orden pedido")


# 14a-3.2: orden de los identificadores respecto de la fecha (reciente, antiguo). «contra»: el identificador del
#   reciente es MENOR (un orden por identificador contradice el de negocio: M-A2-ORDEN muere siempre).
ORDEN_IDS = {"ids_contra_fecha": lambda reciente, antiguo: reciente < antiguo,
             "ids_con_fecha": lambda reciente, antiguo: antiguo < reciente}


def _reciente_y_antiguo(cli, owner, cta, tania, orden_ids):
    i_rec, i_ant = _intenciones(tania, ORDEN_IDS[orden_ids])
    reciente = _derecho(cli, owner, cta, tania, "15.00", "2026-10-09", i_rec)
    antiguo = _derecho(cli, owner, cta, tania, "12.00", "2026-10-03", i_ant)
    return reciente, antiguo


def _saldar(cli, tercero, cuenta, importe, elegidas, *, modo="MANUAL", intencion_id=None, fecha="2026-10-15",
            **extra):
    c = {"intencion_id": str(intencion_id or uuid.uuid4()), "modo": modo, "importe": importe,
         "cuenta_id": str(cuenta), "fecha": fecha, **extra}
    if elegidas is not None:
        c["posiciones_elegidas"] = [str(e) for e in elegidas]
    return c, cli.post(f"/v1/terceros/{tercero}/saldar", json=c, headers=h.AUTH)


def _saldo(owner, entidad) -> D:
    return m.uno(owner, "SELECT p.saldo_apertura + coalesce(sum(e.importe_delta), 0) FROM "
                        "gapto.derechos_obligaciones_financieras p LEFT JOIN gapto.hecho_entidades v "
                        "ON v.entidad_id = p.entidad_id AND v.efecto_id IS NOT NULL LEFT JOIN gapto.hecho_efectos e "
                        "ON e.id = v.efecto_id WHERE p.entidad_id = %s GROUP BY p.saldo_apertura", (entidad,))[0]


# ------------------------------------------------------------------ R-A2-09 · exposicion bloqueada
def test_interruptor_apagado_404_en_lectura_y_writer():
    owner, actor = h.crear_tenant()
    cli = h.cliente(owner)
    tid = uuid.uuid4()
    assert cli.get(f"/v1/terceros/{tid}/saldar", headers=h.AUTH).status_code == 404
    assert cli.post(f"/v1/terceros/{tid}/saldar", json={}, headers=h.AUTH).status_code == 404


def test_ninguna_ruta_alternativa_elude_el_interruptor():
    """Solo saldar/rutas.py importa el writer; app.py solo registra esas rutas bajo `if saldar_a2`; el arranque por
    entorno no pasa el interruptor (no hay variable)."""
    importadores = []
    for p in BACKEND.rglob("*.py"):
        arbol = ast.parse(p.read_text(encoding="utf-8"))
        for n in ast.walk(arbol):
            mods = ([n.module or ""] if isinstance(n, ast.ImportFrom) else
                    [a.name for a in n.names] if isinstance(n, ast.Import) else [])
            nombres = [a.name for a in n.names] if isinstance(n, ast.ImportFrom) else []
            if any(mm.startswith("app.saldar") for mm in mods) or ("escritor" in nombres and n.module == "app.saldar"):
                importadores.append(p.relative_to(BACKEND).as_posix())
    assert sorted(set(importadores)) == ["api/app.py", "saldar/escritor.py", "saldar/rutas.py"], importadores
    fuente = (BACKEND / "api" / "app.py").read_text(encoding="utf-8")
    assert "    if saldar_a2:\n        from app.saldar import rutas as rutas_saldar\n" in fuente
    desde_entorno = fuente[fuente.index("def create_app_desde_entorno"):]
    assert "saldar_a2" not in desde_entorno


# ------------------------------------------------------------------ lectura (misma elegibilidad)
@pytest.mark.parametrize("orden_ids", sorted(ORDEN_IDS))
def test_lectura_elegible_conocido_orden_de_negocio_y_obligaciones_fuera(t, orden_ids):
    owner, _, cli, cta, tania, _ = t
    reciente, antiguo = _reciente_y_antiguo(cli, owner, cta, tania, orden_ids)
    m.peluqueria(cli, tania)                                     # OBLIGACION: le debo a Tania
    r = cli.get(f"/v1/terceros/{tania}/saldar", headers=h.AUTH)
    assert r.status_code == 200, r.text
    j = r.json()
    # S-AUD-1 F2 · STOP-10 (AJ-C33-09): el booleano `exhaustivo` se sustituye por el estado nominal de C-03;
    # equivalencia exacta True <-> CONOCIDO en este caso (ORACULOS_AFECTADOS_v1.0 §3, clase LEGITIMO)
    assert j["elegible"] == "27.00" and j["estado"] == "CONOCIDO" and j["excluidas"] == []
    assert [p["entidad_id"] for p in j["posiciones"]] == [str(antiguo), str(reciente)]


def test_lectura_parcial_no_se_presenta_como_total(t):
    owner, _, cli, cta, tania, _ = t
    a = _derecho(cli, owner, cta, tania, "15.00", "2026-10-03")
    b = _derecho(cli, owner, cta, tania, "10.00", "2026-10-04")
    m.perdon(cli, b, "10.00")                                     # cerrada: deja de estar en el universo activo
    _, r = m.perdon(cli, a, "15.00")
    assert r.status_code == 200, r.text
    j = cli.get(f"/v1/terceros/{tania}/saldar", headers=h.AUTH).json()
    assert j["elegible"] == "0.00" and j["posiciones"] == []
    # S-AUD-1 F2 · STOP-10 y decision 13p-2 (D-F2-1): con solo posiciones cerradas el elegible es CONOCIDO = 0
    # (calculado, no ausencia), exhaustivo y no NO_APLICA; las cerradas siguen como excluidas con su motivo. El aserto
    # anterior (`exhaustivo is False`) contradecia 13p-2 (ORACULOS_AFECTADOS_v1.0 §3, CONDICIONAL resuelto por 13p-2)
    assert {e["motivo"] for e in j["excluidas"]} == {"CERRADA"} and j["estado"] == "CONOCIDO"


# ------------------------------------------------------------------ R-A2-05b · una prueba por exclusion (funcion unica)
def _fila(**kw):
    base = dict(eid=uuid.uuid4(), tipo="DERECHO_COBRO", contraparte=None, moneda="EUR", estado="ACTIVA",
                enabled=True, apertura=D("0"), saldo=D("10"), origen=uuid.uuid4(), f=dt.date(2026, 1, 1),
                est_origen="ACTIVO", codigo="GASTO", con_gasto=True, repercusion=False)
    base.update(kw)
    return tuple(base.values())


@pytest.mark.parametrize("cambio, motivo", [
    ({"tipo": "OBLIGACION_PAGO"}, "OBLIGACION_DE_PAGO"),
    ({"contraparte": "otro"}, "DE_OTRO_TERCERO"),
    ({"moneda": "USD"}, "MONEDA_DISTINTA"),
    ({"estado": "CERRADA"}, "CERRADA"),
    ({"enabled": False}, "NO_COBRABLE"),
    ({"apertura": None}, "SALDO_INDETERMINADO"),
    ({"saldo": D("0")}, "SALDO_CERO"),
    ({"origen": None}, "SIN_ORIGEN_ACREDITADO"),
    ({"est_origen": "ANULADO"}, "SIN_ORIGEN_ACREDITADO"),
    ({"codigo": "INGRESO"}, "ORIGEN_NO_ES_UN_GASTO"),
    ({"con_gasto": False}, "ORIGEN_NO_ES_UN_GASTO"),
    ({"repercusion": True}, "REPERCUSION"),
])
def test_elegibilidad_una_exclusion_por_caso(cambio, motivo):
    from app.saldar import elegibilidad as el
    actor = uuid.uuid4()
    kw = {k: (uuid.uuid4() if v == "otro" else v) for k, v in cambio.items()}
    kw.setdefault("contraparte", actor)
    assert el._motivo(_fila(**kw), actor, lambda h: False) == motivo
    assert el._motivo(_fila(contraparte=actor), actor, lambda h: False) is None


def test_elegibilidad_renta_excluida_y_no_renta_no_basta():
    from app.saldar import elegibilidad as el
    actor = uuid.uuid4()
    assert el._motivo(_fila(contraparte=actor), actor, lambda h: True) == "RENTA"
    # es_cobro_de_renta = falso NO basta: sin origen de gasto sigue fuera
    assert el._motivo(_fila(contraparte=actor, codigo="INGRESO"), actor, lambda h: False) == "ORIGEN_NO_ES_UN_GASTO"


# ------------------------------------------------------------------ R-A2-01/02/08 · todo, orden y un movimiento
@pytest.mark.parametrize("orden_ids", sorted(ORDEN_IDS))
def test_manual_reparte_por_origen_fecha_un_movimiento_n_reembolsos(t, orden_ids):
    owner, _, cli, cta, tania, _ = t
    reciente, antiguo = _reciente_y_antiguo(cli, owner, cta, tania, orden_ids)
    _, r = _saldar(cli, tania, cta, "20.00", [reciente, antiguo])
    assert r.status_code == 200, r.text
    j = r.json()
    assert [(c["entidad_id"], c["importe"], c["cerrada"]) for c in j["cobradas"]] == [
        (str(antiguo), "12.00", True), (str(reciente), "8.00", False)]
    assert j["no_alcanzadas"] == [] and j["aviso"].startswith("No es un ingreso")
    mov = uuid.UUID(j["movimiento_id"])
    assert m.uno(owner, "SELECT importe, cuenta_id FROM gapto.movimientos_tesoreria WHERE id = %s", (mov,)) == (
        D("20.0000"), cta)
    concil = m.leer(owner, "SELECT c.importe_asignado, t.codigo FROM gapto.hecho_movimientos_tesoreria c "
                           "JOIN gapto.hechos_financieros f ON f.id = c.hecho_id JOIN gapto.tipos_hecho t "
                           "ON t.id = f.tipo_hecho_id WHERE c.movimiento_tesoreria_id = %s ORDER BY 1", (mov,))
    assert concil == [(D("8.0000"), "REEMBOLSO"), (D("12.0000"), "REEMBOLSO")]
    assert (_saldo(owner, antiguo), _saldo(owner, reciente)) == (D("0"), D("7"))
    assert m.uno(owner, "SELECT estado FROM gapto.derechos_obligaciones_financieras WHERE entidad_id = %s",
                 (antiguo,))[0] == "CERRADA"


def test_seleccionadas_no_alcanzadas_no_se_tocan(t):
    owner, _, cli, cta, tania, _ = t
    a = _derecho(cli, owner, cta, tania, "10.00", "2026-10-03")
    b = _derecho(cli, owner, cta, tania, "10.00", "2026-10-04")
    _, r = _saldar(cli, tania, cta, "10.00", [b, a])
    assert r.status_code == 200, r.text
    assert r.json()["no_alcanzadas"] == [str(b)] and _saldo(owner, b) == D("10")


# 14a-3.2: el orden por identificador y el de su cadena invertida son SIEMPRE distintos (M-A2-DESEMPATE muere siempre);
#   se cubren los dos ordenes de creacion y de envio (el menor identificador creado y enviado primero o segundo).
DESEMPATE = {"menor_primero": lambda e1, e2: e1 < e2 and e1[::-1] > e2[::-1],
             "menor_segundo": lambda e1, e2: e2 < e1 and e2[::-1] > e1[::-1]}


@pytest.mark.parametrize("orden", sorted(DESEMPATE))
def test_desempate_por_entidad_id_a_igual_fecha(t, orden):
    owner, _, cli, cta, tania, _ = t
    i1, i2 = _intenciones(tania, DESEMPATE[orden])
    a = _derecho(cli, owner, cta, tania, "10.00", "2026-10-03", i1)
    b = _derecho(cli, owner, cta, tania, "10.00", "2026-10-03", i2)
    primero = min(a, b, key=str)
    _, r = _saldar(cli, tania, cta, "5.00", [a, b])
    assert r.status_code == 200, r.text
    assert r.json()["cobradas"][0]["entidad_id"] == str(primero), r.text


# ------------------------------------------------------------------ R-A2-03 · exceso
def test_exceso_rechazado_sin_efectos(t):
    owner, _, cli, cta, tania, _ = t
    a = _derecho(cli, owner, cta, tania, "10.00", "2026-10-03")
    antes = m.huella(owner)
    _, r = _saldar(cli, tania, cta, "10.01", [a])
    assert (r.status_code, _cod(r)) == (409, "IMPORTE_SUPERA_LO_ELEGIDO"), r.text
    assert m.huella(owner) == antes


# ------------------------------------------------------------------ R-A2-07c · DTO
@pytest.mark.parametrize("elegidas, extra, codigo", [
    ([], {}, "SELECCION_VACIA"),
    ("dup", {}, "SELECCION_CON_DUPLICADOS"),
    ("uno", {"importe": "0.00"}, "IMPORTE_NO_VALIDO"),
    ("uno", {"importe": "1.001"}, "IMPORTE_NO_VALIDO"),
    ("uno", {"asignaciones": [{"posicion_id": "x", "importe": "1"}]}, "CAMPO_NO_ADMITIDO"),
])
def test_dto_manual_rechazos(t, elegidas, extra, codigo):
    owner, _, cli, cta, tania, _ = t
    a = _derecho(cli, owner, cta, tania, "10.00", "2026-10-03")
    lista = {"dup": [a, a], "uno": [a]}.get(elegidas, elegidas) if isinstance(elegidas, str) else elegidas
    c = {"intencion_id": str(uuid.uuid4()), "modo": "MANUAL", "importe": "1.00", "cuenta_id": str(cta),
         "fecha": "2026-10-15", "posiciones_elegidas": [str(e) for e in lista], **extra}
    r = cli.post(f"/v1/terceros/{tania}/saldar", json=c, headers=h.AUTH)
    assert (r.status_code, _cod(r)) == (422, codigo), r.text


def test_antiguedad_en_stop_rechazo_tipado(t):
    owner, _, cli, cta, tania, _ = t
    _derecho(cli, owner, cta, tania, "10.00", "2026-10-03")
    antes = m.huella(owner)
    _, r = _saldar(cli, tania, cta, "5.00", None, modo="ANTIGUEDAD")
    assert (r.status_code, _cod(r)) == (409, "MODO_ANTIGUEDAD_NO_DISPONIBLE"), r.text
    assert m.huella(owner) == antes


# ------------------------------------------------------------------ pertenencia (lectura y writer)
def test_posicion_de_otro_tercero_y_obligacion_rechazadas(t):
    owner, _, cli, cta, tania, carlos = t
    a = _derecho(cli, owner, cta, tania, "10.00", "2026-10-03")
    de_carlos = _derecho(cli, owner, cta, carlos, "10.00", "2026-10-03")
    c, _ = m.peluqueria(cli, tania)
    obligacion = m.entidad_de_posicion(owner, uuid.UUID(c["intencion_id"]))
    antes = m.huella(owner)
    _, r = _saldar(cli, tania, cta, "5.00", [a, de_carlos, obligacion])
    assert (r.status_code, _cod(r)) == (409, "POSICION_NO_ELEGIBLE"), r.text
    motivos = {p["entidad_id"]: p["motivo"] for p in r.json()["detalle"]["posiciones"]}
    assert motivos == {str(de_carlos): "DE_OTRO_TERCERO", str(obligacion): "OBLIGACION_DE_PAGO"}
    assert m.huella(owner) == antes


def test_homonimo_del_mismo_owner_no_cuela_sus_posiciones(t):
    owner, _, cli, cta, tania, _ = t
    otra_tania = m.persona(cli, "Tania")
    suya = _derecho(cli, owner, cta, otra_tania, "10.00", "2026-10-03")
    _derecho(cli, owner, cta, tania, "10.00", "2026-10-03")
    assert str(suya) not in [p["entidad_id"] for p in
                             cli.get(f"/v1/terceros/{tania}/saldar", headers=h.AUTH).json()["posiciones"]]
    _, r = _saldar(cli, tania, cta, "5.00", [suya])
    assert _cod(r) == "POSICION_NO_ELEGIBLE" and r.json()["detalle"]["posiciones"][0]["motivo"] == "DE_OTRO_TERCERO"


def test_posicion_de_otro_owner_no_visible(t):
    owner, _, cli, cta, tania, _ = t
    a = _derecho(cli, owner, cta, tania, "10.00", "2026-10-03")
    otro, otro_actor = h.crear_tenant()
    cli2 = h.cliente(otro, reloj=x.reloj("2026-10-20T12:00:00"), saldar_a2=True)
    cta2 = h.crear_cuenta(otro, [(otro_actor, 100)])
    t2 = m.persona(cli2, "Tania")
    _, r = _saldar(cli2, t2, cta2, "5.00", [a])
    assert _cod(r) == "POSICION_NO_ELEGIBLE" and r.json()["detalle"]["posiciones"][0]["motivo"] == "NO_VISIBLE"
    assert _saldo(owner, a) == D("10")
    assert cli2.get(f"/v1/terceros/{tania}/saldar", headers=h.AUTH).status_code == 404


# ------------------------------------------------------------------ R-A2-04 · P-3
def test_p3_cuenta_compartida_con_el_deudor_rechazada(t):
    owner, yo, cli, cta, tania, _ = t
    a = _derecho(cli, owner, cta, tania, "10.00", "2026-10-03")
    compartida = h.crear_cuenta(owner, [(yo, 50), (m.actor_de(owner, tania), 50)])
    antes = m.huella(owner)
    _, r = _saldar(cli, tania, compartida, "5.00", [a])
    assert (r.status_code, _cod(r)) == (409, "CUENTA_REPARTO_DISTINTO"), r.text
    assert m.huella(owner) == antes


# ------------------------------------------------------------------ replay y conflicto
def test_replay_devuelve_el_original_aunque_cambien_saldos_y_orden_canonico(t):
    owner, _, cli, cta, tania, _ = t
    a = _derecho(cli, owner, cta, tania, "10.00", "2026-10-03")
    b = _derecho(cli, owner, cta, tania, "10.00", "2026-10-04")
    c, r = _saldar(cli, tania, cta, "15.00", [a, b])
    assert r.status_code == 200, r.text
    original = r.json()
    m.cobro(cli, b, cta, "5.00")                                 # el saldo cambia despues
    antes = m.huella(owner)
    c2 = dict(c, posiciones_elegidas=list(reversed(c["posiciones_elegidas"])))   # ROT-TAD-06
    r2 = cli.post(f"/v1/terceros/{tania}/saldar", json=c2, headers=h.AUTH)
    assert r2.status_code == 200 and r2.json()["idempotente"] is True, r2.text
    assert [(x_["entidad_id"], x_["importe"]) for x_ in r2.json()["cobradas"]] == [
        (x_["entidad_id"], x_["importe"]) for x_ in original["cobradas"]]
    assert m.huella(owner) == antes


def test_misma_intencion_con_otro_importe_o_seleccion_es_409(t):
    owner, _, cli, cta, tania, _ = t
    a = _derecho(cli, owner, cta, tania, "10.00", "2026-10-03")
    b = _derecho(cli, owner, cta, tania, "10.00", "2026-10-04")
    c, r = _saldar(cli, tania, cta, "5.00", [a])
    assert r.status_code == 200, r.text
    for cambio in ({"importe": "6.00"}, {"posiciones_elegidas": [str(a), str(b)]}):
        r2 = cli.post(f"/v1/terceros/{tania}/saldar", json=dict(c, **cambio), headers=h.AUTH)
        assert (r2.status_code, _cod(r2)) == (409, "IDENTIDAD_REUTILIZADA_CON_OTRA_INTENCION"), r2.text


# ------------------------------------------------------------------ R-A2-11 · atomicidad discriminada
def test_si_falla_la_ultima_reduccion_se_deshace_todo(t, monkeypatch):
    owner, _, cli, cta, tania, _ = t
    a = _derecho(cli, owner, cta, tania, "10.00", "2026-10-03")
    b = _derecho(cli, owner, cta, tania, "10.00", "2026-10-04")
    from app.services.posiciones_service import PosicionesService
    original = PosicionesService.reembolsar
    llamadas = []

    def falla_la_segunda(self, *a_, **kw):
        llamadas.append(kw["entidad_id"])
        if len(llamadas) == 2:
            raise RuntimeError("fallo inyectado en la ultima reduccion")
        return original(self, *a_, **kw)

    monkeypatch.setattr(PosicionesService, "reembolsar", falla_la_segunda)
    antes = m.huella(owner)
    _, r = _saldar(cli, tania, cta, "15.00", [a, b])
    assert r.status_code == 500 and len(llamadas) == 2
    assert m.huella(owner) == antes and (_saldo(owner, a), _saldo(owner, b)) == (D("10"), D("10"))


# ------------------------------------------------------------------ bloqueo antes de leer saldos (R-A2-07)
def test_elegibilidad_y_saldos_se_releen_despues_de_bloquear(t, monkeypatch):
    owner, _, cli, cta, tania, _ = t
    a = _derecho(cli, owner, cta, tania, "10.00", "2026-10-03")
    from app.saldar import elegibilidad as el
    from app.services import integridad_posicion
    traza = []
    ev, raiz = el.evaluar, integridad_posicion.adquirir_raiz
    monkeypatch.setattr(el, "evaluar", lambda *a_, **k: (traza.append("evaluar"), ev(*a_, **k))[1])
    monkeypatch.setattr(integridad_posicion, "adquirir_raiz",
                        lambda *a_, **k: (traza.append(("raiz", tuple(k["posiciones"]))), raiz(*a_, **k))[1])
    _, r = _saldar(cli, tania, cta, "5.00", [a])
    assert r.status_code == 200, r.text
    # Saldar: evaluar -> raiz de las posiciones -> relectura. Despues solo puede haber re-adquisiciones de la raiz por
    # el escritor de posiciones (OP de reembolso, reentrante en la misma transaccion), nunca otra lectura sin lock.
    assert traza[:3] == ["evaluar", ("raiz", (a,)), "evaluar"], traza
    assert all(x_[0] == "raiz" and set(x_[1]) <= {a} for x_ in traza[3:]), traza


# ------------------------------------------------------------------ serie determinista (C-05): Saldar retiene los locks
def _en_pausa(monkeypatch):
    """Detiene Saldar DESPUES de bloquear y releer (justo en el reparto) hasta que se libere."""
    from app.saldar import escritor
    dentro, seguir = threading.Event(), threading.Event()
    repartir = escritor.rp.repartir

    def pausado(*a_, **k):
        dentro.set()
        assert seguir.wait(30)
        return repartir(*a_, **k)

    monkeypatch.setattr(escritor.rp, "repartir", pausado)
    return dentro, seguir


@pytest.mark.parametrize("rival", ["cobro_unitario", "perdon", "alta_de_posicion", "op21_corregir_reparto"])
def test_serie_saldar_frente_a_writers_de_posiciones(t, monkeypatch, rival):
    owner, yo, cli, cta, tania, _ = t
    a = _derecho(cli, owner, cta, tania, "10.00", "2026-10-03")
    dentro, seguir = _en_pausa(monkeypatch)
    res = {}
    hilo = threading.Thread(target=lambda: res.setdefault("s", _saldar(cli, tania, cta, "10.00", [a])[1]))
    hilo.start()
    assert dentro.wait(30)
    cli_b = h.cliente(owner, reloj=x.reloj("2026-10-20T12:00:00"))
    orden = []
    def rival_fn():
        if rival == "cobro_unitario":
            r = m.cobro(cli_b, a, cta, "10.00")[1]
        elif rival == "perdon":
            r = m.perdon(cli_b, a, "10.00")[1]
        elif rival == "op21_corregir_reparto":
            hecho = m.uno(owner, "SELECT v.hecho_id FROM gapto.hecho_entidades v JOIN gapto.hechos_financieros h "
                                 "ON h.id = v.hecho_id JOIN gapto.tipos_hecho t ON t.id = h.tipo_hecho_id "
                                 "WHERE v.entidad_id = %s AND t.codigo = 'GASTO'", (a,))[0]
            r = m.corregir(cli_b, hecho, m.version(owner, hecho),
                           {m.atribucion_de(owner, hecho, m.actor_de(owner, tania)): "8.00",
                            m.atribucion_de(owner, hecho, yo): "12.00"})
        else:
            c = m.cuerpo("30.00", pagado_por=m.con_cuenta(cta), fecha="2026-10-05", nota="Otra",
                         reparto=m.repartir("15.00", (tania, "15.00", "SI")))
            r = m.registrar(cli_b, c)
        orden.append("rival")
        res["r"] = r
    hilo_b = threading.Thread(target=rival_fn)
    hilo_b.start()
    hilo_b.join(2)
    assert hilo_b.is_alive() and orden == [], "el rival debe esperar a que Saldar libere INVERSIONES"
    seguir.set()
    hilo.join(30)
    hilo_b.join(30)
    assert res["s"].status_code == 200, res["s"].text
    if rival == "alta_de_posicion":
        assert res["r"].status_code == 200, res["r"].text      # la nueva no se cuela en el conjunto ya fijado
    elif rival == "op21_corregir_reparto":
        assert res["r"].status_code in (200, 409), res["r"].text   # tipado; nunca un 500 ni un 40P01
    else:
        assert res["r"].status_code == 409, res["r"].text      # ya saldada: nada que cobrar ni perdonar
    if rival != "op21_corregir_reparto":
        assert _saldo(owner, a) == D("0")
