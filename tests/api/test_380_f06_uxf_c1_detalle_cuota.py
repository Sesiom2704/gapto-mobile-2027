# ============================================================
# GAPTO MOBILE 2027
# Fichero: test_380_f06_uxf_c1_detalle_cuota.py
# Ruta: tests/api/test_380_f06_uxf_c1_detalle_cuota.py
# Descripcion: F06 TU-F06 B7 · UXF C1 · P11 (contrato C1 v0.9; mandato C1 v1.1 d486a049…). Servidor del detalle de
#   la prevision de una cuota: `pagar_cuota` y `cuota_ref` (C1-S1..S3), con el DTO real y plazo REAL.
#   - R1/R11: seis acciones genericas intactas (disponibilidad, codigo y texto) y DTO completo de cuota.
#   - R2/R11/T-C1-40e: la ordinaria, igual que la implementacion de 48519c5 (codigo de esa revision ejecutado).
#   - R3/R31: identidad (propiedad que no consta, dos filas de cuota, financiacion no HIPOTECA) -> fail-closed.
#   - R4/R32: D14 (anterior ABIERTA, OMITIDA, CANCELADA, sin prevision) y «venció el» / «vence el».
#   - R5: el boton no es el swipe (sin cuenta de cargo, vencimiento futuro).
#   - R33/T-C1-31 y §21.1: terminal (REALIZADA con y sin realidad, OMITIDA, CANCELADA) -> PREVISION_TERMINAL.
#   - R44/T-C1-39a/b/c/f: multiplicidad de hipotecas de la propiedad (activas y cerradas).
#   - R9/R9b y oraculo financiero: el pago por W-HIP-02 tras leer el detalle es identico al de referencia;
#     concurrencia de tres vias con intenciones distintas y replay de la misma intencion -> un pago efectivo.
#   - R40/T-C1-35 y R35/T-C1-34: interleaving con barrera determinista entre sentencias de la MISMA lectura.
#   - T-C1-40b: la renta (M3) no lleva `pagar_cuota` ni `cuota_ref` (apagado de `_ampliar_rentas`).
# Version: 0.1.0 (F06 TU-F06 B7 · UXF C1 · P11; mandato C1 v1.1)
# Version: 0.2.0 (F06-17 KO-SWIPE, decision 17i): T-C1-39b/c separados; con una CERRADA la multiplicidad es conforme (S-02).
# ============================================================
from __future__ import annotations

import contextlib
import datetime as dt
import os
import subprocess
import sys
import threading
import types
import uuid
from urllib.parse import urlsplit

import psycopg
import pytest

import f05_06_m5_helpers as m
import f06_01_b2_helpers as c2
import vs01_api_helpers as h
from test_311_f06_t4_dc710_bloque_cuota import INICIO, LabSwipe, _cliente

MOTIVO_CUOTA = ("Esta previsión es una cuota de una financiación (hipoteca o préstamo): "
                "se paga desde la financiación, no desde aquí.")
GENERICAS = ("registrar", "ya_lo_registre", "omitir", "swipe", "dar_por_cubierta", "reabrir")
DISPONIBLE = {"disponible": True, "motivo": None, "codigo": None}
TERMINAL = {"disponible": False, "motivo": "Esta previsión ya no está pendiente: aquí solo se consulta.",
            "codigo": "PREVISION_TERMINAL"}
SIN_ID = {"disponible": False, "motivo": "No se puede abrir el pago de esta cuota ahora.",
          "codigo": "IDENTIDAD_NO_ACREDITADA"}
VARIAS = {**SIN_ID, "codigo": "VARIAS_HIPOTECAS"}
NO_ADMITE = {"disponible": False, "motivo": "Esta hipoteca no admite pagos ahora.", "codigo": "HIPOTECA_NO_ADMITE_PAGOS"}
CLAVES_REF = {"financiacion_id", "numero_cuota", "vencimiento_cuota", "numero_cuotas", "propiedad_id",
              "financiacion_row_version", "primera_no_realizada", "vencimiento_primera_no_realizada"}
BASE = "48519c53788f53be06fdc0356539eba85517e9ac"


@pytest.fixture()
def lab():
    return LabSwipe()


def _det(lab, numero: int, cli=None) -> dict:
    r = (cli or lab.cli).get(f"/v1/previsiones/{lab.cuotas()[numero]}", headers=h.AUTH)
    assert r.status_code == 200, r.text
    return r.json()


def _su(sql: str, params: tuple = (), owner=None) -> None:
    """Superusuario en la base DESECHABLE de tests (loopback): montajes que ningun writer de runtime hace. Con
    `owner`, fija la GUC del tenant (las guardas de GARANTIZADA_POR validan la visibilidad con ella)."""
    _su_tx([(sql, params)], owner)


def _su_tx(sentencias: list, owner=None) -> None:
    """Varias sentencias en UNA transaccion: los constraint triggers diferidos (subtipo unico de entidades, cuadro
    de la hipoteca 0354 G2) validan en el COMMIT el estado final y no cada paso intermedio."""
    dsn = os.environ["GAPTO_TEST_DATABASE_URL"]
    assert urlsplit(dsn).hostname in ("127.0.0.1", "localhost", "::1") and urlsplit(dsn).port != 5434
    with psycopg.connect(dsn) as c:
        if owner is not None:
            c.execute("SELECT set_config('gapto.owner_user_id', %s, true)", (str(owner),))
        for sql, params in sentencias:
            c.execute(sql, params)


def _sql_copia(tabla: str, donde: str, params: tuple, cambios: dict) -> tuple:
    return (f"INSERT INTO gapto.{tabla} SELECT (jsonb_populate_record(NULL::gapto.{tabla}, to_jsonb(t) || %s::jsonb)).* "
            f"FROM gapto.{tabla} t WHERE {donde}", (psycopg.types.json.Jsonb(cambios), *params))


def _copia(tabla: str, donde: str, params: tuple, cambios: dict, owner) -> None:
    """Copia (superusuario) las filas de `tabla` que cumplen `donde`, con `cambios` (columna -> valor)."""
    _su_tx([_sql_copia(tabla, donde, params, cambios)], owner)


def _pagar(lab, numero: int, intencion=None, cli=None):
    cuerpo = lab.cuerpo(intencion=intencion, cuenta=lab.cc, fecha=str(lab.vencimiento(numero)))
    return (cli or lab.cli).post(f"/v1/hipotecas/{lab.f}/cuotas/{numero}/pago", json=cuerpo, headers=h.AUTH), cuerpo


def _vencimiento(self, numero: int) -> dt.date:
    return self.sql("SELECT fecha_vencimiento FROM gapto.financiacion_cuotas WHERE financiacion_entidad_id = %s "
                    "AND numero_cuota = %s", (self.f, numero))[0][0]


LabSwipe.vencimiento = _vencimiento


def _segunda_hipoteca(lab, *, cerrada: bool) -> uuid.UUID:
    """Otra financiacion HIPOTECA del mismo owner GARANTIZADA_POR la misma propiedad (copia de la existente)."""
    nueva = _otra_financiacion(lab, "HIPOTECA")
    _copia("entidad_relaciones", "t.entidad_origen_id = %s AND t.tipo_relacion = 'GARANTIZADA_POR'", (lab.f,),
           {"id": str(uuid.uuid4()), "entidad_origen_id": str(nueva)}, lab.owner)
    if cerrada:
        _su("UPDATE gapto.financiaciones SET estado = 'CERRADA', fecha_cierre_real = DATE '2026-10-01' "
            "WHERE entidad_id = %s", (nueva,), lab.owner)
    return nueva


def _otra_financiacion(lab, tipo: str, extra: list = ()) -> uuid.UUID:
    """Copia de la entidad y la financiacion del laboratorio con otro id y `tipo`, en UNA transaccion (el subtipo
    unico de entidades es diferido). `extra(nueva)` anade sentencias a la misma transaccion."""
    nueva = uuid.uuid4()
    _su_tx([_sql_copia("entidades", "t.id = %s", (lab.f,), {"id": str(nueva)}),
            _sql_copia("financiaciones", "t.entidad_id = %s", (lab.f,), {"entidad_id": str(nueva), "tipo_financiacion": tipo}),
            *[s for f in extra for s in f(nueva)]], lab.owner)
    return nueva


def _con_cuadro_copiado(nueva: uuid.UUID, lab) -> list:
    """Version de condiciones y cuadro COMPLETO de la hipoteca del laboratorio copiados a `nueva`, conservando el
    `prevision_id` de cada cuota: el cuadro 1..N de `nueva` es valido (0354 G2) y cada prevision queda con DOS filas
    de cuota (una por financiacion)."""
    version = uuid.uuid4()
    sql, params = _sql_copia("financiacion_cuotas", "t.financiacion_entidad_id = %s", (lab.f,),
                             {"financiacion_entidad_id": str(nueva), "condicion_version_id": str(version)})
    sql = sql.replace("to_jsonb(t) || %s::jsonb", "to_jsonb(t) || %s::jsonb || jsonb_build_object('id', gen_random_uuid())")
    return [_sql_copia("financiacion_condiciones_versiones", "t.financiacion_entidad_id = %s", (lab.f,),
                       {"id": str(version), "financiacion_entidad_id": str(nueva)}),
            (sql, params)]


# ================================================================== R1 / R11
def test_r1_r11_seis_acciones_intactas_y_dto_completo_de_cuota(lab):
    d = _det(lab, 1)
    for k in GENERICAS:
        assert d["acciones"][k] == {"disponible": False, "motivo": MOTIVO_CUOTA, "codigo": "PREVISION_DE_CUOTA"}, k
    assert d["acciones"]["pagar_cuota"] == DISPONIBLE
    ref = d["cuota_ref"]
    assert set(ref) == CLAVES_REF
    hip = lab.hipoteca()
    assert ref == {"financiacion_id": str(lab.f), "numero_cuota": 1, "vencimiento_cuota": "2026-04-20",
                   "numero_cuotas": 12, "propiedad_id": str(lab.pid), "financiacion_row_version": hip["row_version"],
                   "primera_no_realizada": 1, "vencimiento_primera_no_realizada": "2026-04-20"}


# ================================================================== R2 / R11 / T-C1-40e
def _detalle_base(owner, prevision_id) -> dict:
    """`detalle` y el DTO de 48519c5 (antes de C1), ejecutados sobre la misma base: oraculo de no cambio."""
    raiz = subprocess.run(["git", "rev-parse", "--show-toplevel"], capture_output=True, text=True, check=True).stdout.strip()
    modulos = {}
    for nombre, ruta in (("lect", "backend/app/previsiones/lecturas.py"), ("dto", "backend/app/api/dto_prevision.py")):
        fuente = subprocess.run(["git", "-C", raiz, "show", f"{BASE}:{ruta}"], capture_output=True, text=True,
                                encoding="utf-8", check=True).stdout
        mod = types.ModuleType(f"base_c1_{nombre}")
        sys.modules[mod.__name__] = mod          # pydantic resuelve las anotaciones diferidas en sys.modules[__module__]
        exec(compile(fuente, f"{BASE}:{ruta}", "exec"), mod.__dict__)
        modulos[nombre] = mod
    salida = c2.unidad().ejecutar(c2.ctx(owner), lambda s: modulos["lect"].detalle(s, prevision_id, dt.date(2026, 10, 10)))
    aviso = h.cliente(owner).get(f"/v1/previsiones/{prevision_id}", headers=h.AUTH).json()["aviso"]
    return modulos["dto"].DetallePrevision.model_validate({**salida, "aviso": aviso}).model_dump(mode="json")


@pytest.mark.parametrize("con_realidad", [False, True], ids=["abierta", "con_vinculo"])
def test_r2_r11_t_c1_40e_ordinaria_igual_que_antes_de_c1(con_realidad):
    owner, _, cli, cc, _ = m.entorno()
    pid = m.prevision(owner, "Luz", cuenta_salida=cc)
    if con_realidad:
        m.gasto_desde(cli, owner, cc, pid, "30.00", marcar=False)
    r = cli.get(f"/v1/previsiones/{pid}", headers=h.AUTH)
    assert r.status_code == 200, r.text
    nuevo = r.json()
    assert "cuota_ref" not in nuevo and "pagar_cuota" not in nuevo["acciones"]
    assert nuevo == _detalle_base(owner, uuid.UUID(str(pid)))


# ================================================================== R3 / R31
def test_r3_propiedad_que_no_consta_falla_cerrado(lab):
    _su("DELETE FROM gapto.entidad_relaciones WHERE entidad_origen_id = %s AND tipo_relacion = 'GARANTIZADA_POR'",
        (lab.f,), lab.owner)
    d = _det(lab, 1)
    assert d["cuota_ref"] is None and d["acciones"]["pagar_cuota"] == SIN_ID
    assert all(d["acciones"][k]["codigo"] == "PREVISION_DE_CUOTA" for k in GENERICAS)


def test_r3_dos_filas_de_cuota_para_la_misma_prevision(lab):
    """prevision_id es inmutable (0354 G1) y el cuadro de una hipoteca es 1..N (0354 G2): dos filas para la misma
    prevision solo son representables con OTRA financiacion cuyo cuadro copiado conserva las previsiones. La otra
    financiacion tambien queda GARANTIZADA_POR la misma propiedad: asi CUALQUIER fila elegida daria una identidad
    aparentemente valida y el oraculo discrimina de forma determinista (M-C1-04c, sin depender del orden de empate)."""
    _otra_financiacion(lab, "HIPOTECA", extra=[
        lambda n: _con_cuadro_copiado(n, lab),
        lambda n: [_sql_copia("entidad_relaciones", "t.entidad_origen_id = %s AND t.tipo_relacion = 'GARANTIZADA_POR'",
                              (lab.f,), {"id": str(uuid.uuid4()), "entidad_origen_id": str(n)})]])
    d = _det(lab, 1)
    assert d["cuota_ref"] is None and d["acciones"]["pagar_cuota"] == SIN_ID       # nunca una fila elegida (M-C1-04c)


def test_r31_t_c1_29_cuota_de_financiacion_no_hipoteca(lab):
    """Una hipoteca con cuadro no cambia de tipo (0354 G2E): la cuota de un PRESTAMO se monta con su propia
    financiacion, version de condiciones y fila de cuota, sobre una prevision propia."""
    pid = m.prevision(lab.owner, "Cuota del préstamo", desde="2026-04-20")
    version = uuid.uuid4()
    _otra_financiacion(lab, "PRESTAMO", extra=[lambda n: [
        _sql_copia("financiacion_condiciones_versiones", "t.financiacion_entidad_id = %s", (lab.f,),
                   {"id": str(version), "financiacion_entidad_id": str(n)}),
        _sql_copia("financiacion_cuotas", "t.financiacion_entidad_id = %s AND t.numero_cuota = 1", (lab.f,),
                   {"id": str(uuid.uuid4()), "financiacion_entidad_id": str(n), "condicion_version_id": str(version),
                    "prevision_id": str(pid)})]])
    r = lab.cli.get(f"/v1/previsiones/{pid}", headers=h.AUTH)
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["cuota_ref"] is None and d["acciones"]["pagar_cuota"] == SIN_ID       # clasificada como cuota
    for k in GENERICAS:                                                            # bloqueada EN EL SERVIDOR
        assert d["acciones"][k] == {"disponible": False, "motivo": MOTIVO_CUOTA, "codigo": "PREVISION_DE_CUOTA"}


# ================================================================== R4 / R32
@pytest.mark.parametrize("estado", ["ABIERTA", "OMITIDA", "CANCELADA", "SIN_PREVISION"])
def test_r4_d14_anterior_no_realizada(lab, estado):
    cuotas = lab.cuotas()
    if estado == "SIN_PREVISION":
        # prevision_id es inmutable por UPDATE (0354 G1): la fila se sustituye (DELETE + INSERT en la misma sentencia;
        # el cuadro 1..N se valida diferido en el COMMIT y sigue integro)
        _su("WITH d AS (DELETE FROM gapto.financiacion_cuotas t WHERE t.financiacion_entidad_id = %s AND "
            "t.numero_cuota = 1 RETURNING t.*) INSERT INTO gapto.financiacion_cuotas SELECT (jsonb_populate_record("
            "NULL::gapto.financiacion_cuotas, to_jsonb(d) || '{\"prevision_id\": null}'::jsonb)).* FROM d",
            (lab.f,), lab.owner)
    elif estado != "ABIERTA":
        lab.owner_sql("UPDATE gapto.previsiones SET estado = %s WHERE id = %s", (estado, cuotas[1]))
    d = _det(lab, 2)
    assert d["acciones"]["pagar_cuota"] == {"disponible": False, "codigo": "CUOTA_ANTERIOR_PENDIENTE",
                                            "motivo": "Antes hay que pagar la cuota 1 (venció el 20/04/2026)."}
    assert d["cuota_ref"]["primera_no_realizada"] == 1 and d["cuota_ref"]["numero_cuota"] == 2


@pytest.mark.parametrize("dia,verbo", [("2026-04-10", "vence"), ("2026-04-20", "vence"), ("2026-04-21", "venció")])
def test_r32_t_c1_30_vence_o_vencio_segun_hoy(lab, dia, verbo):
    d = _det(lab, 2, _cliente(lab, dia))
    assert d["acciones"]["pagar_cuota"]["motivo"] == f"Antes hay que pagar la cuota 1 ({verbo} el 20/04/2026)."


# ================================================================== R5 y no ACTIVA / legacy
def test_r5_boton_disponible_sin_cuenta_de_cargo_y_sin_gesto(lab):
    lab.owner_sql("UPDATE gapto.previsiones SET cuenta_salida_esperada_id = NULL WHERE id = %s", (lab.cuotas()[1],))
    assert lab.fila(1)["cuota"]["swipe_disponible"] is False
    assert _det(lab, 1)["acciones"]["pagar_cuota"] == DISPONIBLE


def test_r5_boton_disponible_con_vencimiento_futuro_y_sin_gesto(lab):
    cli = _cliente(lab, "2026-04-19")
    assert lab.fila(1, INICIO, cli)["cuota"]["swipe_disponible"] is False
    assert _det(lab, 1, cli)["acciones"]["pagar_cuota"] == DISPONIBLE


@pytest.mark.parametrize("sql", [
    "UPDATE gapto.financiaciones SET estado = 'CERRADA', fecha_cierre_real = DATE '2026-10-01' WHERE entidad_id = %s",
    "UPDATE gapto.financiaciones SET saldo_principal_apertura = NULL, fecha_inicio_seguimiento = NULL "
    "WHERE entidad_id = %s"], ids=["cerrada", "legacy"])
def test_financiacion_no_activa_o_legacy(lab, sql):
    lab.owner_sql(sql, (lab.f,))
    assert _det(lab, 1)["acciones"]["pagar_cuota"] == NO_ADMITE


# ================================================================== R33 / §21.1
def test_r33_terminal_realizada_con_realidad_y_vinculo_del_hecho(lab):
    r, cuerpo = _pagar(lab, 1)
    assert r.status_code == 200, r.text
    d = _det(lab, 1)
    assert d["estado"] == "REALIZADA" and d["estado_derivado"] is None and d["con_realidad"] is True
    assert [v["hecho_id"] for v in d["vinculos"]] == [cuerpo["intencion_id"]]       # S-C1-V2-01 / §21.2
    assert d["acciones"]["pagar_cuota"] == TERMINAL and d["cuota_ref"]["primera_no_realizada"] == 2
    assert _det(lab, 2)["acciones"]["pagar_cuota"] == DISPONIBLE


@pytest.mark.parametrize("estado", ["REALIZADA", "OMITIDA", "CANCELADA"])
def test_r33_terminal_sin_realidad(lab, estado):
    lab.owner_sql("UPDATE gapto.previsiones SET estado = %s WHERE id = %s", (estado, lab.cuotas()[1]))
    d = _det(lab, 1)
    assert d["acciones"]["pagar_cuota"] == TERMINAL
    assert d["estado_derivado"] == ("REALIZADA_SIN_REALIDAD_ACTIVA" if estado == "REALIZADA" else None)


def test_t_c1_36_terminal_y_ambigua_es_terminal(lab):
    lab.owner_sql("UPDATE gapto.previsiones SET estado = 'OMITIDA' WHERE id = %s", (lab.cuotas()[1],))
    _su("DELETE FROM gapto.entidad_relaciones WHERE entidad_origen_id = %s AND tipo_relacion = 'GARANTIZADA_POR'",
        (lab.f,), lab.owner)
    d = _det(lab, 1)
    assert d["cuota_ref"] is None and d["acciones"]["pagar_cuota"] == TERMINAL


# ================================================================== R44 / T-C1-39
def test_t_c1_39a_una_hipoteca_activa_y_elegible(lab):
    assert _det(lab, 1)["acciones"]["pagar_cuota"] == DISPONIBLE


def test_t_c1_39b_varias_hipotecas_activas_no_habilita(lab):
    _segunda_hipoteca(lab, cerrada=False)
    d = _det(lab, 1)
    assert d["acciones"]["pagar_cuota"] == VARIAS and d["cuota_ref"]["financiacion_id"] == str(lab.f)


def test_t_c1_39c_activa_y_cerrada_multiplicidad_conforme_solo_activas(lab):
    # KO-SWIPE (enmienda C1 «solo ACTIVAS» v0.9, S-02): las CERRADAS no cuentan; antes de KO-SWIPE daba VARIAS_HIPOTECAS.
    _segunda_hipoteca(lab, cerrada=True)
    d = _det(lab, 1)
    assert d["acciones"]["pagar_cuota"] == DISPONIBLE and d["cuota_ref"]["financiacion_id"] == str(lab.f)


def test_t_c1_39f_terminal_con_varias_hipotecas_sin_cta(lab):
    _segunda_hipoteca(lab, cerrada=False)
    lab.owner_sql("UPDATE gapto.previsiones SET estado = 'CANCELADA' WHERE id = %s", (lab.cuotas()[1],))
    assert _det(lab, 1)["acciones"]["pagar_cuota"] == TERMINAL


# ================================================================== R9 / R9b y oraculo financiero
_TABLAS_PAGO = ("hechos_financieros", "hecho_efectos", "movimientos_tesoreria", "hecho_movimientos_tesoreria", "prevision_hechos", "hecho_entidades")


def _efectos_del_pago(lab, intencion) -> list:
    return lab.sql(
        "SELECT h.tipo_hecho_id, h.fecha_hecho, h.importe_total, h.estado, "
        "(SELECT array_agg(e.tipo_efecto || ':' || e.importe_delta::text ORDER BY e.tipo_efecto, e.importe_delta) "
        " FROM gapto.hecho_efectos e WHERE e.hecho_id = h.id), "
        "(SELECT array_agg(mt.importe::text ORDER BY mt.importe) FROM gapto.hecho_movimientos_tesoreria hm "
        " JOIN gapto.movimientos_tesoreria mt ON mt.id = hm.movimiento_tesoreria_id WHERE hm.hecho_id = h.id), "
        "(SELECT array_agg(pv.importe_asignado::text) FROM gapto.prevision_hechos pv WHERE pv.hecho_id = h.id) "
        "FROM gapto.hechos_financieros h WHERE h.id = %s", (intencion,))


def test_r9_oraculo_financiero_pago_tras_el_detalle_igual_al_de_referencia():
    ref, det = LabSwipe(), LabSwipe()
    r1, c_ref = _pagar(ref, 1)                                                     # referencia: desde el cuadro
    assert r1.status_code == 200, r1.text
    assert _det(det, 1)["acciones"]["pagar_cuota"] == DISPONIBLE                   # desde el detalle: lee y navega
    r2, c_det = _pagar(det, 1)
    assert r2.status_code == 200, r2.text
    assert _efectos_del_pago(ref, c_ref["intencion_id"]) == _efectos_del_pago(det, c_det["intencion_id"])
    for x in (ref, det):
        assert x.sql("SELECT count(*) FROM gapto.hechos_financieros h JOIN gapto.hecho_entidades he "
                     "ON he.hecho_id = h.id WHERE he.entidad_id = %s AND h.fecha_hecho = DATE '2026-04-20'",
                     (x.f,))[0][0] == 1
        assert _det(x, 1)["estado"] == "REALIZADA" and x.hipoteca()["row_version"] == ref.hipoteca()["row_version"]


def test_r9b_tres_vias_con_intenciones_distintas_y_replay_un_pago_efectivo(lab):
    barrera = threading.Barrier(4)
    salida: list = []
    replay = uuid.uuid4()
    cuerpos = [lab.cuerpo(intencion=i, cuenta=lab.cc, fecha="2026-04-20")
               for i in (uuid.uuid4(), uuid.uuid4(), replay, replay)]

    def via(cuerpo):
        cli = h.cliente(lab.owner)
        barrera.wait()
        r = cli.post(f"/v1/hipotecas/{lab.f}/cuotas/1/pago", json=cuerpo, headers=h.AUTH)
        salida.append((cuerpo["intencion_id"], r.status_code, r.json()))

    hilos = [threading.Thread(target=via, args=(c,)) for c in cuerpos]
    for t in hilos:
        t.start()
    for t in hilos:
        t.join()
    oks = [s for s in salida if s[1] == 200]
    ganadoras = {s[0] for s in oks}
    assert len(ganadoras) == 1                                                     # un unico pago efectivo
    for s in salida:
        if s[1] != 200:
            assert s[2]["codigo"] in ("CUOTA_NO_PENDIENTE", "VERSION_DESFASADA", "CONFLICTO_CONCURRENCIA"), s
    d = _det(lab, 1)
    assert d["estado"] == "REALIZADA" and [v["hecho_id"] for v in d["vinculos"]] == list(ganadoras)
    assert lab.sql("SELECT count(*) FROM gapto.hechos_financieros WHERE id = ANY(%s::uuid[])",
                   ([str(c["intencion_id"]) for c in cuerpos],))[0][0] == 1


# ================================================================== R40 / T-C1-35 y R35 / T-C1-34 (interleaving)
class _Barrera:
    """Sesion proxy: tras la PRIMERA sentencia que toca `financiacion_cuotas` ejecuta `accion` (otra conexion,
    con COMMIT) una sola vez. Con la sentencia unica, la lectura ya esta hecha; con dos sentencias, la segunda ve
    el cambio (mezcla)."""

    def __init__(self, sesion, accion):
        self._s, self._accion, self.disparada = sesion, accion, False
        self.conexion = types.SimpleNamespace(cursor=self._cursor)

    def __getattr__(self, nombre):
        return getattr(self._s, nombre)

    @contextlib.contextmanager
    def _cursor(self, *a, **kw):
        with self._s.conexion.cursor(*a, **kw) as cur:
            yield _CursorBarrera(cur, self)

    def uno(self, sql, params=()):
        with self._cursor() as cur:
            cur.execute(sql, params)
            return cur.fetchone()


class _CursorBarrera:
    def __init__(self, cur, b):
        self._c, self._b = cur, b

    def __getattr__(self, nombre):
        return getattr(self._c, nombre)

    def execute(self, sql, params=None):
        r = self._c.execute(sql, params)
        if not self._b.disparada and "financiacion_cuotas" in sql:
            self._b.disparada = True
            self._b._accion()
        return r


def _detalle_con_barrera(lab, numero: int, accion) -> dict:
    from app.previsiones import lecturas as lect

    pid = lab.cuotas()[numero]
    b = {}

    def op(s):
        b["b"] = _Barrera(s, accion)
        return lect.detalle(b["b"], pid, dt.date(2026, 10, 10))

    salida = c2.unidad().ejecutar(c2.ctx(lab.owner), op)
    assert b["b"].disparada
    return salida


def test_r40_t_c1_35_una_instantanea_para_clasificacion_identidad_y_disponibilidad(lab):
    """Entre sentencias se paga la cuota 1 (W-HIP-02, otra conexion, COMMIT). Con UNA sentencia, el detalle de la
    cuota 1 es el de antes del pago, coherente: ABIERTA, primera_no_realizada = 1 y disponible."""
    pagada = {}

    def pagar():
        r, cuerpo = _pagar(lab, 1, cli=h.cliente(lab.owner))
        assert r.status_code == 200, r.text
        pagada["i"] = cuerpo["intencion_id"]

    d = _detalle_con_barrera(lab, 1, pagar)
    assert pagada                                                                  # la intercalacion ocurrio
    ref, pc = d["cuota_ref"], d["acciones"]["pagar_cuota"]
    assert d["estado"] == "ABIERTA" and ref["primera_no_realizada"] == 1 and pc["disponible"] is True
    assert pc["codigo"] is None and d["vinculos"] == [] and d["con_realidad"] is False
    assert _det(lab, 1)["estado"] == "REALIZADA"                                    # despues, la realidad nueva


def test_r35_t_c1_34_estado_y_vinculos_de_la_misma_instantanea(lab):
    """Con la cuota 1 pagada (vinculo activo de I), entre sentencias se desactiva el vinculo (anulacion del hecho por
    superusuario en otra conexion). Con UNA sentencia: REALIZADA con su vinculo, recuentos coherentes."""
    r, cuerpo = _pagar(lab, 1)
    assert r.status_code == 200, r.text
    i = cuerpo["intencion_id"]

    def desactivar():
        _su("UPDATE gapto.hechos_financieros SET estado = 'ANULADO', anulado_at = now() WHERE id = %s", (i,))

    d = _detalle_con_barrera(lab, 1, desactivar)
    assert d["con_realidad"] is True and d["pagos"] == len(d["vinculos"]) == 1
    assert d["vinculos"][0]["hecho_id"] == uuid.UUID(i) and d["estado_derivado"] is None


# ================================================================== T-C1-40b (rentas)
def test_t_c1_40b_la_renta_no_ofrece_pagar_cuota():
    import test_341_f06_04a_m2_b2_gr as t341

    owner, cli, _ = t341.entorno()
    k, _ = t341.fuen2(cli)
    pid = t341.prevision_de(owner, t341.regla_renta(owner, k["id"]))
    r = cli.get(f"/v1/previsiones/{pid}", headers=h.AUTH)
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["codigo"] == "PREVISION_DE_RENTA" and "cuota_ref" not in d and "pagar_cuota" not in d["acciones"]
    assert all(a["disponible"] is False and a["codigo"] == "PREVISION_DE_RENTA" for a in d["acciones"].values())
