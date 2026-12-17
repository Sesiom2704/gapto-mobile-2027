# ============================================================
# GAPTO MOBILE 2027
# Fichero: test_458_f06_b1_val_desempate.py
# Ruta: tests/api/test_458_f06_b1_val_desempate.py
# Descripcion: F06 TU-F06 · B1-VAL (N1; contrato B1-VAL v0.4 §7; 16d-4, 16g-5). Desempate de la valoracion
#   vigente de L-PROP (valor_estimado y referencia_fiscal) por (fecha_valoracion, created_at, id), alineado con
#   L-PAT-A. Por HTTP, adaptador real, como gapto_runtime con RLS; base desechable.
#     - F-1..F-10, F-3b, F-5b, F-6b y F-11..F-14 (§7.1); X-1..X-3 frente a L-PAT-A (§7.3);
#       R-1..R-8 con R-4b y R-5a..d (§7.4, patron de orden inverso y huellas de §7.5). R-5e (carrera) vive en
#       test_459 (serial).
#   Dos clases de asercion (AJ-C57-03): los mensajes empiezan por `PRECONDICION <caso>` (preparacion) o por
#   `ORACULO <caso>` (contrato). Solo una ORACULO de un discriminante declarado cuenta como muerte de un mutante.
#   `created_at` se fija por laboratorio (INSERT como gapto_owner con created_at explicito) salvo en F-1 y F-10
#   (writer real con barrera de reloj). hoy = b.HOY = 2026-10-10.
#   Estructura cerrada de Valoracion (M-VAL-10) vigilada en todas las formas leidas.
# Version: 0.1.0 (F06 TU-F06 · B1-VAL; contrato v0.4; tarea 1217i BVAL [F06-37]): fichero nuevo. SIN EJECUTAR
#   en su elaboracion (la ejecucion va en la orden de ejecucion del handoff).
# ============================================================

from __future__ import annotations

import datetime as dt
import uuid

import pytest

import f06_01_b1_helpers as b
import f06_01_b2_helpers as c2
import vs01_api_helpers as h
from app.propiedades import lecturas
from test_289_f06_01h_alta_en_compra import LabHip

ESTRUCTURA = {"id", "valor_total", "fecha_valoracion", "metodo", "fuente", "notas", "sin_fecha"}
UTC = dt.timezone.utc
D = "2026-09-01"


def _t(hora: int, dia: str = D) -> str:
    return f"{dia} {hora:02d}:00:00+00"


def pre(cond, caso: str, detalle="") -> None:
    assert cond, f"PRECONDICION {caso} {detalle}"


def ora(cond, caso: str, detalle="") -> None:
    assert cond, f"ORACULO {caso} {detalle}"


def alto() -> uuid.UUID:
    return uuid.UUID("f" + str(uuid.uuid4())[1:])


def medio() -> uuid.UUID:
    return uuid.UUID("8" + str(uuid.uuid4())[1:])


def bajo() -> uuid.UUID:
    return uuid.UUID("0" + str(uuid.uuid4())[1:])


def ins(owner, pid, vid, valor, fecha, metodo="MERCADO", created_at=None, fuente=None, notas=None) -> None:
    """Valoracion de laboratorio (gapto_owner) con created_at explicito."""
    h.como_owner(owner, "INSERT INTO gapto.propiedad_valoraciones (id, propiedad_entidad_id, fecha_valoracion, "
                        "valor_total, moneda, metodo, fuente, notas, created_at) VALUES "
                        "(%s, %s, %s, %s, 'EUR', %s, %s, %s, COALESCE(%s::timestamptz, CURRENT_TIMESTAMP))",
                 (vid, pid, fecha, valor, metodo, fuente, notas, created_at))


def filas(owner, pid) -> list[tuple]:
    """(id, fecha, created_at, metodo) leidos de la base como owner."""
    return h.leer(owner, "SELECT id, fecha_valoracion, created_at, metodo FROM gapto.propiedad_valoraciones "
                         "WHERE propiedad_entidad_id = %s", (pid,))


def historico_por_uuid(owner, pid, metodos=("MERCADO", "TASACION", "MANUAL"), hoy=dt.date(2026, 10, 10)) -> str:
    """Regla antigua calculada en el test: max((fecha, str(id))) sobre las filas leidas."""
    cand = [(f[1], str(f[0])) for f in filas(owner, pid) if f[3] in metodos and f[1] is not None and f[1] <= hoy]
    return max(cand)[1]


def posterior(owner, pid) -> dt.datetime:
    return h.leer(owner, "SELECT coalesce(max(created_at), now()) + interval '1 hour' FROM "
                         "gapto.propiedad_valoraciones WHERE propiedad_entidad_id = %s", (pid,))[0][0]


def cerrada(vista: dict, caso: str) -> None:
    """M-VAL-10: toda Valoracion de la vista tiene exactamente la estructura cerrada del contrato B1 v1.0 §2."""
    for k in ("valor_estimado", "referencia_fiscal", "valor_compra"):
        if vista.get(k) is not None:
            ora(set(vista[k]) == ESTRUCTURA, f"{caso} estructura {k}", set(vista[k]) ^ ESTRUCTURA)
    for v in vista.get("valoraciones", []):
        ora(set(v) == ESTRUCTURA, f"{caso} estructura valoraciones", set(v) ^ ESTRUCTURA)


def barrera(owner, vid) -> None:
    """Sondea hasta que clock_timestamp() supere created_at de `vid` (limite de iteraciones; si se agota, falla)."""
    for _ in range(400):
        if h.leer(owner, "SELECT clock_timestamp() > created_at FROM gapto.propiedad_valoraciones WHERE id = %s",
                  (vid,))[0][0]:
            return
    raise AssertionError("PRECONDICION barrera: clock_timestamp() no supera created_at")


def creada(owner, vid) -> dt.datetime:
    return h.leer(owner, "SELECT created_at FROM gapto.propiedad_valoraciones WHERE id = %s", (vid,))[0][0]


@pytest.fixture()
def t():
    return b.entorno()


def nueva(cli, **kw) -> str:
    return b.crear(cli, b.alta(**kw))["id"]


def ruta(pid, s=""):
    return f"/v1/propiedades/{pid}{s}"


def par_inverso(owner, pid, metodo="MERCADO", fecha=D, va="300", vb="400", t1=_t(10), t2=_t(11)):
    """Orden inverso (§7.5): id_A > id_B, created_at_B > created_at_A, misma fecha."""
    a, bb = alto(), bajo()
    ins(owner, pid, a, va, fecha, metodo, t1)
    ins(owner, pid, bb, vb, fecha, metodo, t2)
    return a, bb


# ================================================================== F-1 .. F-10
def test_f1_writer_real_mayor_uuid_primero(t):
    owner, _, cli = t
    pid = nueva(cli)
    a, bb = alto(), bajo()
    r = b.post(cli, ruta(pid, "/valoraciones"), b.valoracion(b.leer(cli, pid), "111", D, intencion_id=a))
    pre(r.status_code == 200, "F-1", r.text)
    barrera(owner, a)
    r = b.post(cli, ruta(pid, "/valoraciones"), b.valoracion(r.json()["propiedad"], "222", D, intencion_id=bb))
    pre(r.status_code == 200, "F-1", r.text)
    pre(creada(owner, a) < creada(owner, bb), "F-1", "created_at_A < created_at_B estricto")
    for v in (r.json()["propiedad"], b.leer(cli, pid)):
        ora(v["valor_estimado"]["id"] == str(bb) and v["valor_estimado"]["valor_total"] == "222.00", "F-1")
        ora(v["valor_estimado"]["metodo"] == "MERCADO" and v["valor_estimado"]["fecha_valoracion"] == D, "F-1")
        cerrada(v, "F-1")


def test_f2_misma_fecha_created_at_contra_id(t):
    owner, _, cli = t
    pid = nueva(cli)
    a, bb = par_inverso(owner, pid)
    f = {x[0]: x[2] for x in filas(owner, pid)}
    pre(f[a] < f[bb] and str(a) > str(bb), "F-2")
    v = b.leer(cli, pid)
    ora(v["valor_estimado"]["id"] == str(bb) and v["valor_estimado"]["valor_total"] == "400.00", "F-2")
    cerrada(v, "F-2")


def test_f3_mismo_created_at_decide_el_id(t):
    owner, _, cli = t
    pid = nueva(cli)
    a, bb = alto(), bajo()
    h.como_owner(owner, "INSERT INTO gapto.propiedad_valoraciones (id, propiedad_entidad_id, fecha_valoracion, "
                        "valor_total, moneda, metodo, created_at) VALUES (%s, %s, %s, 500, 'EUR', 'MERCADO', %s), "
                        "(%s, %s, %s, 600, 'EUR', 'MERCADO', %s)", (a, pid, D, _t(10), bb, pid, D, _t(10)))
    pre(creada(owner, a) == creada(owner, bb) and str(a) > str(bb), "F-3")
    v = b.leer(cli, pid)
    pre([x["id"] for x in v["valoraciones"]] == [str(bb), str(a)], "F-3", "orden de la base: B, A (ORDER BY id)")
    ora(v["valor_estimado"]["id"] == str(a) and v["valor_estimado"]["valor_total"] == "500.00", "F-3")
    cerrada(v, "F-3")


def test_f3b_empate_en_los_dos_ordenes_prueba_pura():
    a, bb = alto(), bajo()
    ca = dt.datetime(2026, 9, 1, 10, tzinfo=UTC)
    fa = {"id": a, "fecha_valoracion": dt.date(2026, 9, 1), "created_at": ca, "metodo": "MERCADO"}
    fb = {"id": bb, "fecha_valoracion": dt.date(2026, 9, 1), "created_at": ca, "metodo": "MERCADO"}
    hoy = dt.date(2026, 10, 10)
    for orden in ([fa, fb], [fb, fa]):
        ora(lecturas._ultima(orden, lecturas.ESTIMADO, hoy)["id"] == a, "F-3b", [str(x["id"]) for x in orden])


def test_f4_valoracion_futura(t):
    owner, _, cli = t
    pid = nueva(cli)
    a, bb = medio(), alto()
    ins(owner, pid, a, "700", "2026-10-09", "MERCADO", _t(10))
    ins(owner, pid, bb, "800", "2026-10-11", "MERCADO", _t(11))
    pre(filas(owner, pid) and max(f[1] for f in filas(owner, pid)) > dt.date(2026, 10, 10), "F-4")
    v = b.leer(cli, pid)
    ora(v["valor_estimado"]["id"] == str(a) and v["valor_estimado"]["valor_total"] == "700.00", "F-4")


def test_f5_sin_fecha_no_gana_por_created_at(t):
    owner, _, cli = t
    pid = nueva(cli)
    a, bb = bajo(), alto()
    ins(owner, pid, a, "900", "2026-09-30", "MANUAL", "2026-09-30 10:00:00+00")
    ins(owner, pid, bb, "950", None, "MANUAL", "2026-10-09 12:00:00+00")
    ca, cb = creada(owner, a), creada(owner, bb)
    pre(cb > ca and dt.date(2026, 9, 30) < cb.astimezone(UTC).date() <= dt.date(2026, 10, 10), "F-5", "UTC")
    pre(dt.date(2026, 9, 30) < h.leer(owner, "SELECT (created_at AT TIME ZONE 'Europe/Madrid')::date FROM "
                                              "gapto.propiedad_valoraciones WHERE id = %s", (bb,))[0][0], "F-5", "Madrid")
    v = b.leer(cli, pid)
    ora(v["valor_estimado"]["id"] == str(a) and v["valor_estimado"]["valor_total"] == "900.00", "F-5")
    ora(any(x["id"] == str(bb) and x["sin_fecha"] is True for x in v["valoraciones"]), "F-5", "B en el historico")


def test_f5b_todo_sin_fecha(t):
    owner, _, cli = t
    pid = nueva(cli)
    ins(owner, pid, alto(), "1000", None, "MERCADO", "2026-10-01 10:00:00+00")
    ins(owner, pid, bajo(), "1100", None, "FISCAL_REFERENCIA", "2026-10-01 11:00:00+00")
    pre(all(f[1] is None for f in filas(owner, pid)), "F-5b")
    v = b.leer(cli, pid)
    ora(v["valor_estimado"] is None and v["referencia_fiscal"] is None and v["cuota_segun_titularidad"] is None,
        "F-5b")
    ora(len(v["valoraciones"]) == 2 and all(x["sin_fecha"] is True for x in v["valoraciones"]), "F-5b")
    lst = {x["id"]: x for x in t[2].get("/v1/propiedades", headers=h.AUTH).json()["propiedades"]}
    ora(lst[pid]["valor_estimado"] is None, "F-5b", "listado")


def test_f6_compra_y_fiscal_fuera_del_mercado(t):
    owner, _, cli = t
    pid = nueva(cli)
    m, c, f = alto(), medio(), bajo()
    ins(owner, pid, m, "1000", D, "MERCADO", _t(10))
    ins(owner, pid, c, "1100", D, "COMPRA", _t(11))
    ins(owner, pid, f, "1200", D, "FISCAL_REFERENCIA", _t(12))
    v = b.leer(cli, pid)
    ora(v["valor_estimado"]["id"] == str(m), "F-6", "estimado")
    ora(v["referencia_fiscal"]["id"] == str(f) and v["referencia_fiscal"]["valor_total"] == "1200.00", "F-6", "fiscal")
    ora(v["valor_compra"]["id"] == str(c) and v["valor_compra"]["valor_total"] == "1100.00", "F-6", "compra")
    cerrada(v, "F-6")


def test_f6b_mercado_fuera_de_la_fiscal(t):
    owner, _, cli = t
    pid = nueva(cli)
    ins(owner, pid, alto(), "1250", D, "FISCAL_REFERENCIA", _t(10))
    ins(owner, pid, bajo(), "1300", "2026-09-15", "MERCADO", _t(11, "2026-09-15"))
    v = b.leer(cli, pid)
    ora(v["referencia_fiscal"]["valor_total"] == "1250.00", "F-6b", "fiscal")
    ora(v["valor_estimado"]["valor_total"] == "1300.00", "F-6b", "estimado")


def test_f7_precedencia_de_la_fecha_economica(t):
    owner, _, cli = t
    pid = nueva(cli)
    a, bb = medio(), alto()
    ins(owner, pid, a, "1300", "2026-10-09", "MERCADO", "2026-10-09 10:00:00+00")
    ins(owner, pid, bb, "1400", "2026-10-08", "MERCADO", "2026-10-09 11:00:00+00")
    pre(creada(owner, bb) > creada(owner, a), "F-7")
    ora(b.leer(cli, pid)["valor_estimado"]["id"] == str(a), "F-7")


def test_f8_desempate_fiscal(t):
    owner, _, cli = t
    pid = nueva(cli)
    ins(owner, pid, medio(), "5000", "2026-08-01", "MERCADO", _t(9, "2026-08-01"))
    x, y = par_inverso(owner, pid, "FISCAL_REFERENCIA", va="2100", vb="2200")
    v = b.leer(cli, pid)
    ora(v["referencia_fiscal"]["id"] == str(y) and v["referencia_fiscal"]["valor_total"] == "2200.00", "F-8")
    ora(v["valor_estimado"]["valor_total"] == "5000.00", "F-8", "estimado sin cambio")
    ora(v["cuota_segun_titularidad"]["importe"] == "5000.00", "F-8", "cuota sin cambio")


def test_f9_mercado_sin_prioridad_por_metodo(t):
    owner, _, cli = t
    metodos = ("MERCADO", "TASACION", "MANUAL")
    for ganador in range(3):
        pid = nueva(cli, nombre=f"F-9 {ganador}")
        ids = [bajo(), medio(), alto()]  # id creciente; created_at decreciente salvo el ganador
        horas = [10, 11, 12]
        orden = [(ganador + k + 1) % 3 for k in range(3)]  # el ganador es el ultimo de `orden` (mas reciente)
        for rank, k in enumerate(orden):
            ins(owner, pid, ids[2 - rank], str(100 + k), D, metodos[k], _t(horas[rank]))
        pre(len({f[2] for f in filas(owner, pid)}) == 3, "F-9")
        v = b.leer(cli, pid)
        ora(v["valor_estimado"]["metodo"] == metodos[ganador], "F-9", f"propiedad {ganador}: {v['valor_estimado']}")


def test_f10_cuota_estructural_derivada(t):
    owner, _, cli = t
    ana = b.tercero(cli, "Ana")
    pid = nueva(cli, titularidad=b.compartida([b.yo("40"), b.de(ana, "60")]))
    a, bb = alto(), bajo()
    r = b.post(cli, ruta(pid, "/valoraciones"), b.valoracion(b.leer(cli, pid), "100000", D, intencion_id=a))
    pre(r.status_code == 200, "F-10", r.text)
    ora(r.json()["propiedad"]["cuota_segun_titularidad"]["importe"] == "40000.00", "F-10", "antes")
    barrera(owner, a)
    tablas = ("entidad_participaciones", "efecto_atribuciones", "hechos_financieros", "hecho_efectos",
              "movimientos_tesoreria")
    antes = b.huella(tablas)
    r = b.post(cli, ruta(pid, "/valoraciones"), b.valoracion(r.json()["propiedad"], "120000", D, intencion_id=bb))
    pre(r.status_code == 200 and creada(owner, a) < creada(owner, bb), "F-10", r.text)
    for v in (r.json()["propiedad"], b.leer(cli, pid)):
        ora(v["valor_estimado"]["id"] == str(bb) and v["valor_estimado"]["valor_total"] == "120000.00", "F-10")
        ora(v["cuota_segun_titularidad"] == {"importe": "48000.00", "porcentaje": "40.0000",
                                             "etiqueta": "VISTA_ESTRUCTURAL"}, "F-10", "cuota")
        cerrada(v, "F-10")
    ora(b.huella(tablas) == antes, "F-10", "invariancia de participaciones, atribuciones, hechos y movimientos")
    lst = {x["id"]: x for x in cli.get("/v1/propiedades", headers=h.AUTH).json()["propiedades"]}
    ora(lst[pid]["valor_estimado"]["id"] == str(bb), "F-10", "listado")


# ------------------------------------------------------------------ cobertura adicional (AJ-C57-08)
def test_f11_fecha_igual_a_hoy(t):
    owner, _, cli = t
    pid = nueva(cli)
    a, bb = bajo(), alto()
    ins(owner, pid, a, "1700", b.HOY, "MERCADO", _t(10, "2026-10-01"))
    ins(owner, pid, bb, "1800", "2026-10-09", "MERCADO", _t(11, "2026-10-01"))
    ora(b.leer(cli, pid)["valor_estimado"]["id"] == str(a), "F-11")


def test_f12_fiscal_futura_frente_a_vigente(t):
    owner, _, cli = t
    pid = nueva(cli)
    x, y = alto(), bajo()
    ins(owner, pid, x, "1900", "2026-10-11", "FISCAL_REFERENCIA", _t(12, "2026-10-01"))
    ins(owner, pid, y, "2000", "2026-10-05", "FISCAL_REFERENCIA", _t(10, "2026-10-01"))
    ora(b.leer(cli, pid)["referencia_fiscal"]["id"] == str(y), "F-12")


def test_f13_importes_iguales_identidad_distinta(t):
    owner, _, cli = t
    pid = nueva(cli)
    a, bb = alto(), bajo()
    ins(owner, pid, a, "2500", D, "MERCADO", _t(10), fuente="fuente A", notas="nota A")
    ins(owner, pid, bb, "2500", D, "MERCADO", _t(11), fuente="fuente B", notas="nota B")
    v = b.leer(cli, pid)["valor_estimado"]
    ora(v["id"] == str(bb) and v["fuente"] == "fuente B" and v["notas"] == "nota B", "F-13")


def test_f14_instantes_equivalentes_con_distinto_desplazamiento(t):
    owner, _, cli = t
    for caso, tb in (("a", "2026-09-01 10:00:00.000001+00"), ("b", "2026-09-01 10:00:00+00")):
        pid = nueva(cli, nombre=f"F-14{caso}")
        a, bb = alto(), bajo()
        ins(owner, pid, a, "2600", D, "MERCADO", "2026-09-01 12:00:00+02")
        ins(owner, pid, bb, "2700", D, "MERCADO", tb)
        ca, cb = creada(owner, a), creada(owner, bb)
        pre((cb > ca) if caso == "a" else (cb == ca), f"F-14{caso}")
        ora(b.leer(cli, pid)["valor_estimado"]["id"] == str(bb if caso == "a" else a), f"F-14{caso}")


# ================================================================== X-1..X-3 (L-PROP frente a L-PAT-A)
def _comp(j: dict, pid) -> dict:
    return next(x for x in j["componentes"] if x["tipo"] == "PROPIEDAD" and x["id"] == str(pid))


def _cruzada(owner, cli, pid, caso) -> None:
    antes = (b.leer(cli, pid)["row_version"], b.huellas(("propiedad_valoraciones",)))
    det = b.leer(cli, pid)
    r = cli.get("/v1/patrimonio/neto", params={"fecha": b.HOY}, headers=h.AUTH)
    pre(r.status_code == 200, caso, r.text)
    comp = _comp(r.json(), pid)
    pre(comp["estado"] == "CONOCIDO", caso, "componente PROPIEDAD CONOCIDO")
    despues = (b.leer(cli, pid)["row_version"], b.huellas(("propiedad_valoraciones",)))
    pre(antes == despues, caso, "contexto estable: sin escrituras entre las lecturas")
    ve = det["valor_estimado"]
    ora(comp["total"] == ve["valor_total"], caso, f"L-PAT-A {comp['total']} != L-PROP {ve['valor_total']}")
    ora(comp["detalle"]["fecha_valoracion"] == ve["fecha_valoracion"], caso, "fecha")


def test_x1_x2_x3_cruzada_detalle_listado_y_respuesta(t):
    owner, _, cli = t
    casos = {}
    pid = nueva(cli, nombre="X-F2")
    par_inverso(owner, pid)
    casos["F-2"] = pid
    pid = nueva(cli, nombre="X-F3")
    a, bb = alto(), bajo()
    ins(owner, pid, a, "500", D, "MERCADO", _t(10))
    ins(owner, pid, bb, "600", D, "MERCADO", _t(10))
    casos["F-3"] = pid
    pid = nueva(cli, nombre="X-F7")
    ins(owner, pid, medio(), "1300", "2026-10-09", "MERCADO", "2026-10-09 10:00:00+00")
    ins(owner, pid, alto(), "1400", "2026-10-08", "MERCADO", "2026-10-09 11:00:00+00")
    casos["F-7"] = pid
    pid = nueva(cli, nombre="X-F1")
    a1 = alto()
    r = b.post(cli, ruta(pid, "/valoraciones"), b.valoracion(b.leer(cli, pid), "111", D, intencion_id=a1))
    barrera(owner, a1)
    r = b.post(cli, ruta(pid, "/valoraciones"), b.valoracion(r.json()["propiedad"], "222", D, intencion_id=bajo()))
    casos["F-1"] = pid
    ora(r.json()["propiedad"] == b.leer(cli, pid), "X-3", "respuesta del ultimo POST = GET de detalle")
    lst = {x["id"]: x for x in cli.get("/v1/propiedades", headers=h.AUTH).json()["propiedades"]}
    for caso, pid in casos.items():
        _cruzada(owner, cli, pid, f"X-1 {caso}")
        ora(lst[pid]["valor_estimado"] == b.leer(cli, pid)["valor_estimado"], f"X-2 {caso}", "listado = detalle")
        cerrada(lst[pid], f"X-2 {caso}")


# ================================================================== R-1..R-8 (replay; patron de orden inverso)
def _huella():
    return b.huella()


def _fase2_ok(owner, cli, pid, r, esperado, caso, mercado=True) -> None:
    ora(r.status_code == 200 and r.json()["idempotente"] is True, caso, r.text)
    v = r.json()["propiedad"]
    ora(v["valor_estimado"]["id"] == str(esperado), caso, "regla nueva, no la historica")
    cerrada(v, caso)


def test_r1_replay_de_la_valoracion(t):
    owner, _, cli = t
    pid = nueva(cli)
    a, bb = alto(), bajo()
    cuerpo = b.valoracion(b.leer(cli, pid), "300", D, intencion_id=a)
    r = b.post(cli, ruta(pid, "/valoraciones"), cuerpo)
    pre(r.status_code == 200, "R-1", r.text)
    ins(owner, pid, bb, "400", D, "MERCADO", creada(owner, a) + dt.timedelta(hours=1))
    pre(historico_por_uuid(owner, pid) == str(a), "R-1", "el historico por UUID debe ser A")
    h1 = _huella()
    h2 = _huella()
    r = b.post(cli, ruta(pid, "/valoraciones"), cuerpo)
    h3 = _huella()
    _fase2_ok(owner, cli, pid, r, bb, "R-1")
    ora(h1 == h2 == h3, "R-1", "huellas")


def test_r2_misma_intencion_otro_contenido(t):
    owner, _, cli = t
    pid = nueva(cli)
    a = alto()
    cuerpo = b.valoracion(b.leer(cli, pid), "300", D, intencion_id=a)
    pre(b.post(cli, ruta(pid, "/valoraciones"), cuerpo).status_code == 200, "R-2")
    h2 = _huella()
    r = b.post(cli, ruta(pid, "/valoraciones"), {**cuerpo, "valor_total": "301"})
    j = r.json()
    ora(r.status_code == 409 and j["codigo"] == "IDENTIDAD_REUTILIZADA_CON_OTRA_INTENCION"
        and j["reintentable"] is False, "R-2", r.text)
    ora(_huella() == h2, "R-2", "sin escrituras")


def test_r5a_alta_replay_camino_a(t):
    owner, _, cli = t
    cuerpo = b.alta()
    pid = b.crear(cli, cuerpo)["id"]
    a, bb = par_inverso(owner, pid)
    pre(historico_por_uuid(owner, pid) == str(a), "R-5a")
    h1 = h2 = _huella()
    r = b.post(cli, "/v1/propiedades", cuerpo)
    _fase2_ok(owner, cli, pid, r, bb, "R-5a")
    ora(h1 == h2 == _huella(), "R-5a", "huellas")


def _dos_fases(owner, cli, pid, caso, ejecutar):
    """Fase 1: empate preparado y operacion nueva -> B. Fase 2: se anade C y se repite la misma peticion -> C."""
    a, bb = par_inverso(owner, pid)
    pre(historico_por_uuid(owner, pid) == str(a), caso, "fase 1")
    r1 = ejecutar()
    pre(r1.status_code == 200 and r1.json()["idempotente"] is False, caso, r1.text)
    ora(r1.json()["propiedad"]["valor_estimado"]["id"] == str(bb), caso, "fase 1 = B")
    cid = bajo()
    ins(owner, pid, cid, "450", D, "MERCADO", posterior(owner, pid))
    pre(historico_por_uuid(owner, pid) == str(a), caso, "fase 2: historico por UUID sigue siendo A")
    h1 = h2 = _huella()
    r2 = ejecutar()
    h3 = _huella()
    _fase2_ok(owner, cli, pid, r2, cid, caso)
    ora(h1 == h2 == h3, caso, "huellas")


def test_r5b_editar_replay_y_r6_sin_cambios(t):
    owner, _, cli = t
    pid = nueva(cli)
    rv = b.leer(cli, pid)["row_version"]
    cuerpo = {"intencion_id": str(uuid.uuid4()), "row_version_esperada": rv, "notas": "x"}
    _dos_fases(owner, cli, pid, "R-5b", lambda: b.post(cli, ruta(pid, "/editar"), cuerpo))
    # R-6: edicion sin cambios (200, idempotente false, modificadas [], sin escrituras); valor_estimado = el vigente
    v = b.leer(cli, pid)
    sin = {"intencion_id": str(uuid.uuid4()), "row_version_esperada": v["row_version"], "notas": v["notas"]}
    antes = _huella()
    r = b.post(cli, ruta(pid, "/editar"), sin)
    ora(r.status_code == 200 and r.json()["idempotente"] is False and r.json()["modificadas"] == [], "R-6", r.text)
    ora(r.json()["propiedad"]["valor_estimado"] == v["valor_estimado"] and _huella() == antes, "R-6")


def test_r5c_titularidad_replay(t):
    owner, _, cli = t
    ana = b.tercero(cli, "Ana")
    pid = nueva(cli)
    prop = b.leer(cli, pid)
    cuerpo = b.cambio(prop, b.compartida([b.yo("50"), b.de(ana, "50")], desde=b.HOY))
    _dos_fases(owner, cli, pid, "R-5c", lambda: b.post(cli, ruta(pid, "/titularidad"), cuerpo))


def test_r5d_corregir_inicio_replay(t):
    owner, _, cli = t
    pid = nueva(cli, titularidad=b.solo_mia("2026-06-01"), fecha_adquisicion="2015-03-10")
    d = b.leer(cli, pid)
    it = d["inicio_titularidad"]
    cuerpo = {"intencion_id": str(uuid.uuid4()), "row_version_esperada": d["row_version"],
              "nuevo_desde": "2026-03-01", "inicio_visto": it["inicio"],
              "primera_version_vista": it["primera_version"], "motivo": "B1-VAL R-5d"}
    _dos_fases(owner, cli, pid, "R-5d", lambda: b.post(cli, ruta(pid, "/titularidad/inicio"), cuerpo))


def _compra(lab: c2.Lab, cuerpo):
    r = lab.compra(cuerpo)
    pre(r.status_code == 200, "compra", r.text)
    return r


def test_r3_r7_completitud_replay_y_sin_cambios():
    lab = c2.Lab()
    _compra(lab, lab.peticion())
    a, bb = par_inverso(lab.owner, lab.pid)
    huella = lab.coste(c2.CORTE)["ADQUISICION"]["huella_conjunto"]
    i, v = uuid.uuid4(), lab.version()
    args = dict(ambito="ADQUISICION", completo=True, fecha_corte=c2.CORTE, huella=huella, intencion_id=i, version=v)
    r1 = lab.declarar(**args)
    pre(r1.status_code == 200, "R-3", r1.text)
    ora(r1.json()["propiedad"]["valor_estimado"]["id"] == str(bb), "R-3", "fase 1 = B")
    cid = bajo()
    ins(lab.owner, lab.pid, cid, "450", D, "MERCADO", posterior(lab.owner, lab.pid))
    pre(historico_por_uuid(lab.owner, lab.pid) == str(a), "R-3")
    h1 = h2 = _huella()
    r2 = lab.declarar(**args)
    _fase2_ok(lab.owner, lab.cli, lab.pid, r2, cid, "R-3")
    ora(h1 == h2 == _huella(), "R-3", "huellas")
    # R-7: misma terna ya declarada con otra intencion = sin escribir; valor_estimado vigente (C)
    antes = _huella()
    r3 = lab.declarar("ADQUISICION", True, c2.CORTE, huella, intencion_id=uuid.uuid4())
    ora(r3.status_code == 200 and r3.json()["idempotente"] is False and _huella() == antes, "R-7", r3.text)
    ora(r3.json()["propiedad"]["valor_estimado"]["id"] == str(cid), "R-7")


def _r4(lab: c2.Lab, cuerpo: dict, caso: str, hipoteca: bool = False) -> None:
    h0 = uuid.UUID(cuerpo["intencion_id"])
    fid = uuid.uuid5(h0, "gapto.f06.compra.valoracion_fiscal")
    a, bb = par_inverso(lab.owner, lab.pid)
    pre(historico_por_uuid(lab.owner, lab.pid) == str(a), caso, "fase 1")
    r1 = lab.compra(cuerpo)
    pre(r1.status_code == 200 and r1.json()["idempotente"] is False, caso, r1.text)
    ora(r1.json()["propiedad"]["valor_estimado"]["id"] == str(bb), caso, "fase 1 = B")
    fiscal_compra = next((f for f in filas(lab.owner, lab.pid) if f[0] == fid), None)
    pre(fiscal_compra is not None, caso, "FISCAL de la compra (valor_referencia)")
    flab, cid = uuid.UUID(int=fid.int - 1), bajo()
    pre(str(flab) < str(fid), caso, "id de laboratorio menor que el de la compra")
    ins(lab.owner, lab.pid, flab, "149000", fiscal_compra[1], "FISCAL_REFERENCIA", fiscal_compra[2] + dt.timedelta(hours=1))
    ins(lab.owner, lab.pid, cid, "450", D, "MERCADO", posterior(lab.owner, lab.pid))
    compra_antes = b.leer(lab.cli, lab.pid)["valor_compra"]
    h1 = h2 = _huella()
    r2 = lab.compra(cuerpo)
    h3 = _huella()
    ora(r2.status_code == 200 and r2.json()["idempotente"] is True, caso, r2.text)
    v = r2.json()["propiedad"]
    ora(v["valor_estimado"]["id"] == str(cid), caso, "mercado vigente = C")
    ora(v["referencia_fiscal"]["id"] == str(flab), caso, "fiscal vigente = la de laboratorio (historico = la de la compra)")
    ora(v["valor_compra"] == compra_antes, caso, "valor_compra sin cambio (P-VAL-03)")
    if hipoteca:
        ora(r2.json().get("hipoteca") is not None, caso, "hipoteca presente en la respuesta")
    cerrada(v, caso)
    ora(h1 == h2 == h3, caso, "huellas")


def test_r4_compra_replay():
    lab = c2.Lab()
    _r4(lab, lab.peticion(valor_referencia="150000.00"), "R-4")


def test_r4b_compra_con_hipoteca_replay():
    lab = LabHip()
    _r4(lab, lab.peticion_hip(valor_referencia="150000.00"), "R-4b", hipoteca=True)


def test_r8_compra03_replay():
    lab = c2.Lab()
    _compra(lab, lab.peticion())
    cuerpo = lab.peticion03(lab.gasto("OTRO", "400.00", "2026-04-02", "2026-04-05", nota="B1-VAL R-8"))
    a, bb = par_inverso(lab.owner, lab.pid)
    pre(historico_por_uuid(lab.owner, lab.pid) == str(a), "R-8")
    r1 = lab.gasto_posterior(cuerpo)
    pre(r1.status_code == 200 and r1.json()["idempotente"] is False, "R-8", r1.text)
    ora(r1.json()["propiedad"]["valor_estimado"]["id"] == str(bb), "R-8", "fase 1 = B")
    cid = bajo()
    ins(lab.owner, lab.pid, cid, "450", D, "MERCADO", posterior(lab.owner, lab.pid))
    h1 = h2 = _huella()
    r2 = lab.gasto_posterior(cuerpo)
    _fase2_ok(lab.owner, lab.cli, lab.pid, r2, cid, "R-8")
    ora(h1 == h2 == _huella(), "R-8", "huellas")
