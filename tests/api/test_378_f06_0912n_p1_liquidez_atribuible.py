# ============================================================
# GAPTO MOBILE 2027
# Fichero: test_378_f06_0912n_p1_liquidez_atribuible.py
# Ruta: tests/api/test_378_f06_0912n_p1_liquidez_atribuible.py
# Descripcion: F06 TU-F06 B6 · 0912N paso 1 · enmienda nominal B2 v1.2 (liquidez atribuible desconocida; F06-D042).
#   Como gapto_runtime con RLS (adaptador real por HTTP salvo donde se declara otra cosa):
#   - E-2: cuatro magnitudes por salida en la FECHA DE PAGO, self efectivo, referencia incoherente, precedencia
#     (error > desconocido > conocido) y multiplicidad (T-LIQ-01..10, 29..32; T-CUE-14a..d);
#   - E-2b: una unica sentencia para todas las salidas (T-LIQ-27, intercalacion efectiva con barrera determinista);
#   - E-2c: reparto invalido -> ErrorMotor(VIOLACION_INVARIANTE_FISICA); nueva: sin COMMIT; replay: la compra
#     sigue y no se escribe nada (T-LIQ-25, T-LIQ-26, misma conexion y transaccion);
#   - E-3: contrato `{liquidez_atribuible, liquidez_atribuible_causa}` en todas las respuestas (T-LIQ-17);
#   - E-4: replay con respuesta derivada recalculada (T-LIQ-11..15, 19..24), cero escrituras, cero auditorias, sin
#     writers y saldos intactos (T-LIQ-16 / T-CUE-14e); T-LIQ-14 ejecuta el codigo PREENMIENDA (5a45a22).
#   Laboratorios de estados transitorios (T-LIQ-25/26/27/29/30/32): conexion propia en un cluster desechable, el
#   estado se monta DENTRO de la transaccion (restricciones diferibles de 0240/0100) y el codigo bajo prueba corre
#   en la MISMA conexion y transaccion; al final ROLLBACK y comprobacion de que no queda residuo.
#   Los cambios de reparto confirmados (T-LIQ-19/20/21) son fixtures de PostgreSQL desechable bajo gapto_owner: no
#   habilitan ops 15-16 ni altas de cuentas sin participacion propia (G-CUE-05 sigue vigente).
# Version: 0.1.0 (F06 TU-F06 B6 · 0912N paso 1 · mandato 44c786f8… · enmienda B2 v1.2 E-5)
# ============================================================

from __future__ import annotations

import contextlib
import datetime as dt
import importlib.util
import pathlib
import subprocess
import sys
import uuid
from decimal import Decimal
from urllib.parse import urlsplit

import psycopg
import pytest

import f05_05_helpers as x5
import f06_01_b1_helpers as b
import f06_01_b2_helpers as c2
import vs01_api_helpers as h
from app.core.errores import CodigoError, ErrorMotor
from app.core.unidad_trabajo import UnidadDeTrabajo
from app.patrimonio import compra as cp
from app.patrimonio.dto import RegistrarCompra
from app.services.compuesto_service import HechosCompuestosService

RAIZ = pathlib.Path(__file__).resolve().parents[2]
SIN = "SIN_REPARTO_EN_FECHA"
REUTILIZADA = "IDENTIDAD_REUTILIZADA_CON_OTRA_INTENCION"
COMMIT_PREENMIENDA = "5a45a224158c6b395a654e91ac5d2d54ca51c2cb"
PAGO_C2 = "2026-02-28"
ESC = c2.ESCRITURA
TABLAS = c2.TABLAS_COMPRA + ("cuenta_participaciones", "actores_financieros")
_BASES_NO_DESECHABLES = {"gapto2027_dev", "postgres", "neondb"}


# ------------------------------------------------------------------ comunes
def _ok(r) -> dict:
    assert r.status_code == 200, r.text
    j = r.json()
    _contrato(j)
    return j


def _contrato(j: dict) -> None:
    """T-LIQ-17 / E-3: las dos claves SIEMPRE y solo las combinaciones validas de la tabla."""
    c = j["compra"]
    assert "liquidez_atribuible" in c and "liquidez_atribuible_causa" in c, c
    imp, causa = c["liquidez_atribuible"], c["liquidez_atribuible_causa"]
    assert (imp is None and causa == SIN) or (isinstance(imp, str) and causa is None), (imp, causa)


def _par(j: dict) -> tuple:
    return j["compra"]["liquidez_atribuible"], j["compra"]["liquidez_atribuible_causa"]


def _cuenta(lab, participaciones: list) -> uuid.UUID:
    return h.crear_cuenta(lab.owner, participaciones)


def _sin_reparto(lab) -> uuid.UUID:
    """Cuenta del owner SIN reparto (laboratorio de la enmienda; no es un alta de O1, G-CUE-05 intacta)."""
    return _cuenta(lab, [])


def _ana(lab) -> uuid.UUID:
    return uuid.UUID(lab.a)


def _cuerpo(lab, gastos: list[dict], **kw) -> dict:
    return lab.peticion(gastos=gastos, **kw)


def _c1(importe_gastos: Decimal = Decimal(0)) -> Decimal:
    """Aportacion conocida de C1 (100 % mia) en los pagos propios de la peticion base: -200000."""
    return Decimal("-200000.00") - importe_gastos


def _replay_limpio(lab, cuerpo: dict, monkeypatch) -> dict:
    """E-4: replay admitido = identidad del hecho confirmado, cero escrituras nuevas, cero auditorias de nueva
    ejecucion, ninguna invocacion de writers y saldos reales intactos."""
    def _prohibido(*_a, **_k):
        raise AssertionError("el replay ha invocado un writer financiero")
    monkeypatch.setattr(HechosCompuestosService, "registrar_hecho_compuesto", _prohibido)
    antes = b.huella(TABLAS)                                                         # incluye auditoria
    j = _ok(lab.compra(cuerpo))
    assert j["idempotente"] is True
    assert b.huella(TABLAS) == antes
    monkeypatch.undo()
    return j


def _saldo(lab, cuenta) -> Decimal:
    f = lab.sql("SELECT coalesce(sum(m.importe), 0) FROM gapto.movimientos_tesoreria m WHERE m.cuenta_id = %s",
                (str(cuenta),))
    return Decimal(f[0][0])


@pytest.fixture()
def lab():
    return c2.Lab()


# ================================================================== DTO (E-3, sin base de datos)
@pytest.mark.parametrize("importe,causa,valido", [
    ("-20.00", None, True), ("0.00", None, True), (None, SIN, True),
    (None, None, False), ("0.00", SIN, False), ("-20.00", SIN, False), ("-20.00", "OTRA", False)])
def test_t_liq_17_dto_impone_la_tabla_en_un_unico_punto(importe, causa, valido):
    if valido:
        assert cp.LiquidezAtribuible(importe, causa).importe == importe
    else:
        with pytest.raises(ValueError):
            cp.LiquidezAtribuible(importe, causa)


def test_t_liq_08_sin_salidas_es_cero_conocido():
    """Conjunto de salidas vacio: "0.00" conocido, sin consultar la base."""
    assert cp._liquidez_atribuible(None, []) == cp.LiquidezAtribuible("0.00", None)


# ================================================================== E-2 por HTTP
def test_t_liq_01_09_todas_conocidas_compra_sin_hipoteca(lab):
    """T-LIQ-01/09: el oraculo historico de O2′ (-215015.00) se conserva con causa nula."""
    j = _ok(lab.compra(lab.peticion()))
    assert _par(j) == ("-215015.00", None)


def test_t_liq_02_t_cue_14a_salida_sin_reparto_es_desconocida(lab):
    cx = _sin_reparto(lab)
    j = _ok(lab.compra(_cuerpo(lab, [lab.gasto("ITP", "12000.00", ESC, "2026-03-25", cuenta=cx)])))
    assert _par(j) == (None, SIN)
    assert j["compra"]["sale_de_tus_cuentas"] == "-212000.00"                      # el total no cambia


def test_t_liq_03_t_cue_14b_reparto_valido_sin_self_es_cero_conocido(lab):
    solo_ana = _cuenta(lab, [(_ana(lab), 100)])
    j = _ok(lab.compra(_cuerpo(lab, [lab.gasto("ITP", "12000.00", ESC, "2026-03-25", cuenta=solo_ana)])))
    assert _par(j) == (str(_c1()), None)                                             # 0 de la cuenta de Ana


@pytest.mark.parametrize("primero", [True, False])
def test_t_liq_04_05_t_cue_14d_agregado_mixto_no_da_total_parcial(lab, primero):
    """Conocido + desconocido -> desconocido, este donde este el desconocido (T-LIQ-05: otra posicion)."""
    cx = _sin_reparto(lab)
    conocida = lab.gasto("AGENCIA", "3630.00", PAGO_C2, PAGO_C2, cuenta=lab.c2)
    desconocida = lab.gasto("ITP", "12000.00", ESC, "2026-03-25", cuenta=cx)
    j = _ok(lab.compra(_cuerpo(lab, [desconocida, conocida] if primero else [conocida, desconocida])))
    assert _par(j) == (None, SIN)


# Un hueco ENTRE dos repartos historicos de la misma cuenta no es representable: fn_check_participacion_suma exige
# 100 en todo instante cubierto (de la primera vigencia a la ultima). Las fronteras se prueban con dos cuentas: una
# cuyo reparto TERMINA el 2026-02-20 y otra cuyo reparto EMPIEZA el 2026-03-01.
def _cuenta_hasta(lab) -> uuid.UUID:
    """Self 100 % vigente hasta el 2026-02-20 (inclusive); despues, sin reparto."""
    ch = _cuenta(lab, [(lab.actor, 100)])
    c2.como_owner(lab.owner, "UPDATE gapto.cuenta_participaciones SET vigente_hasta = DATE '2026-02-20' "
                             "WHERE cuenta_id = %s", (ch,))
    return ch


def _cuenta_desde(lab) -> uuid.UUID:
    """Self 100 % vigente desde el 2026-03-01 (inclusive); antes, sin reparto. Hoy (reloj y fecha real) SI hay."""
    ch = _cuenta(lab, [(lab.actor, 100)])
    c2.como_owner(lab.owner, "UPDATE gapto.cuenta_participaciones SET vigente_desde = DATE '2026-03-01' "
                             "WHERE cuenta_id = %s", (ch,))
    return ch


def test_t_liq_06_sin_reparto_en_la_fecha_de_pago_aunque_hoy_si(lab):
    ch = _cuenta_desde(lab)
    j = _ok(lab.compra(_cuerpo(lab, [lab.gasto("AGENCIA", "1000.00", "2026-02-25", "2026-02-25", cuenta=ch)])))
    assert _par(j) == (None, SIN)                                                    # hoy SI hay reparto: no vale


@pytest.mark.parametrize("pago,esperado", [
    ("2026-02-20", "-201000.00"),                                                    # vigente_hasta inclusive
    ("2026-02-21", None),                                                            # dia siguiente al fin
    ("2026-02-28", None),                                                            # dia anterior al inicio
    ("2026-03-01", "-201000.00")])                                                   # vigente_desde inclusive
def test_t_liq_07_fronteras_de_vigencia(lab, pago, esperado):
    ch = _cuenta_hasta(lab) if pago <= "2026-02-21" else _cuenta_desde(lab)
    j = _ok(lab.compra(_cuerpo(lab, [lab.gasto("AGENCIA", "1000.00", pago, pago, cuenta=ch)])))
    assert _par(j) == ((esperado, None) if esperado else (None, SIN))


def test_t_liq_10_compra_con_hipoteca_conocida_y_desconocida():
    import test_289_f06_01h_alta_en_compra as t289
    lab = t289.LabHip()
    j = _ok(lab.compra(lab.peticion_hip()))
    assert _par(j) == ("-200000.00", None)                                           # el desembolso no entra
    lab2 = t289.LabHip()
    cx = h.crear_cuenta(lab2.owner, [], capacidades=("RECIBIR_INGRESO", "PAGAR_GASTO"))
    cuerpo = lab2.peticion_hip()
    cuerpo["pagos_propios"][0]["cuenta_id"] = str(cx)
    j2 = _ok(lab2.compra(cuerpo))
    assert _par(j2) == (None, SIN) and j2["hipoteca"]["numero_cuotas"] == 360


@pytest.mark.parametrize("importes", [("1000.00", "2000.00"), ("1000.00", "1000.00")])
def test_t_liq_31_multiplicidad_misma_cuenta_y_fecha(lab, importes):
    """Dos salidas de la misma cuenta y fecha (distintas o iguales): ninguna se pierde ni se duplica."""
    gastos = [lab.gasto("AGENCIA", imp, PAGO_C2, PAGO_C2, cuenta=lab.c2) for imp in importes]
    j = _ok(lab.compra(_cuerpo(lab, gastos)))
    esperado = _c1() - sum(Decimal(i) for i in importes) * Decimal("0.5")
    assert _par(j) == (str(esperado.quantize(Decimal("0.01"))), None)


def test_t_cue_14c_compra03_cincuenta_por_ciento_de_menos_cuarenta(lab):
    _ok(lab.compra(lab.peticion()))
    g = lab.gasto("NOTARIA_REGISTRO_GESTORIA", "40.00", "2026-04-01", "2026-04-01", cuenta=lab.c2)
    j = _ok(lab.gasto_posterior(lab.peticion03(g)))
    assert _par(j) == ("-20.00", None)


def test_t_liq_16_t_cue_14e_saldo_real_intacto_con_liquidez_desconocida(lab):
    cx = _sin_reparto(lab)
    j = _ok(lab.compra(_cuerpo(lab, [lab.gasto("ITP", "12000.00", ESC, "2026-03-25", cuenta=cx)])))
    assert _par(j) == (None, SIN)
    assert _saldo(lab, cx) == Decimal("-12000.00") and _saldo(lab, lab.c1) == Decimal("-200000.00")


# ================================================================== E-4 replay
def test_t_liq_11_12_13_22_replay_inmediato_y_tras_respuesta_perdida(lab, monkeypatch):
    """Fuentes inalteradas: el replay (incluido tras perder la respuesta del COMMIT) devuelve el mismo par."""
    for desconocida in (False, True):
        if desconocida:                                                              # laboratorio propio
            lab = c2.Lab()
            cuerpo = _cuerpo(lab, [lab.gasto("ITP", "12000.00", ESC, "2026-03-25", cuenta=_sin_reparto(lab))])
        else:
            cuerpo = lab.peticion()
        original = _par(_ok(lab.compra(cuerpo)))                                     # respuesta «perdida»
        assert original == ((None, SIN) if desconocida else ("-215015.00", None))
        assert _par(_replay_limpio(lab, cuerpo, monkeypatch)) == original
        assert _par(_replay_limpio(lab, cuerpo, monkeypatch)) == original


def test_t_liq_19_replay_tras_completar_un_reparto_desconocido(lab, monkeypatch):
    cx = _sin_reparto(lab)
    cuerpo = _cuerpo(lab, [lab.gasto("ITP", "12000.00", ESC, "2026-03-25", cuenta=cx)])
    assert _par(_ok(lab.compra(cuerpo))) == (None, SIN)
    c2.como_owner(lab.owner, "INSERT INTO gapto.cuenta_participaciones (cuenta_id, actor_id, porcentaje, vigente_desde) "
                             "VALUES (%s, %s, 100, DATE '2026-01-01')", (cx, lab.actor))
    assert _par(_replay_limpio(lab, cuerpo, monkeypatch)) == ("-212000.00", None)


def test_t_liq_20_replay_tras_cambiar_un_reparto_conocido(lab, monkeypatch):
    cuerpo = _cuerpo(lab, [lab.gasto("AGENCIA", "3630.00", PAGO_C2, PAGO_C2, cuenta=lab.c2)])
    assert _par(_ok(lab.compra(cuerpo))) == ("-201815.00", None)
    c2.como_owner(lab.owner, "UPDATE gapto.cuenta_participaciones SET porcentaje = CASE actor_id WHEN %s THEN 30 "
                             "ELSE 70 END WHERE cuenta_id = %s", (lab.actor, lab.c2))
    assert _par(_replay_limpio(lab, cuerpo, monkeypatch)) == ("-201089.00", None)    # recalculada (politica b)


def test_t_liq_21_replay_tras_dejar_de_existir_el_reparto_vigente(lab, monkeypatch):
    cuerpo = _cuerpo(lab, [lab.gasto("AGENCIA", "3630.00", PAGO_C2, PAGO_C2, cuenta=lab.c2)])
    assert _par(_ok(lab.compra(cuerpo))) == ("-201815.00", None)
    c2.como_owner(lab.owner, "UPDATE gapto.cuenta_participaciones SET vigente_desde = DATE '2026-03-01' "
                             "WHERE cuenta_id = %s", (lab.c2,))
    assert _par(_replay_limpio(lab, cuerpo, monkeypatch)) == (None, SIN)


def test_t_liq_15_23_intencion_reutilizada_409_antes_de_calcular(lab, monkeypatch):
    cuerpo = lab.peticion()
    _ok(lab.compra(cuerpo))
    llamadas = []
    original = cp._liquidez_atribuible
    monkeypatch.setattr(cp, "_liquidez_atribuible", lambda *a: llamadas.append(1) or original(*a))
    otro = {**cuerpo, "gastos": cuerpo["gastos"][:1], "row_version_esperada": lab.version()}
    r = lab.compra(otro)
    assert r.status_code == 409 and r.json()["codigo"] == REUTILIZADA, r.text
    assert llamadas == []


def test_t_liq_24_agregado_alterado_rechazo_historico(lab):
    cuerpo = lab.peticion()
    _ok(lab.compra(cuerpo))
    itp = next(x for x in c2.hechos_de_la_compra(lab.owner, lab.pid) if str(x[3]).startswith("12000"))
    c2.op02_fecha(lab.owner, itp[0], "2026-03-25")                                  # el agregado ya no coincide
    r = lab.compra(cuerpo)
    assert r.status_code == 409 and r.json()["codigo"] == REUTILIZADA, r.text


def _modulo_preenmienda():
    """Codigo de `compra.py` en el commit PREENMIENDA, ejecutado (no una respuesta fabricada)."""
    fuente = subprocess.run(["git", "-C", str(RAIZ), "show", f"{COMMIT_PREENMIENDA}:backend/app/patrimonio/compra.py"],
                            capture_output=True, check=True).stdout
    nombre = "compra_preenmienda_5a45a22"
    spec = importlib.util.spec_from_loader(nombre, loader=None)
    mod = importlib.util.module_from_spec(spec)
    exec(compile(fuente, f"{COMMIT_PREENMIENDA}:compra.py", "exec"), mod.__dict__)
    sys.modules.setdefault(nombre, mod)
    return mod


def test_t_liq_14_replay_de_compra_preenmienda(lab):
    """La compra sin reparto confirmada: el codigo PREENMIENDA (5a45a22) responde "0.00" de esa salida (total
    parcial, sin causa); el replay con el codigo nuevo devuelve null + causa. Correccion deseada; nada persistido
    cambia (no hay respuesta persistida)."""
    viejo = _modulo_preenmienda()
    cx = _sin_reparto(lab)
    cuerpo = _cuerpo(lab, [lab.gasto("ITP", "12000.00", ESC, "2026-03-25", cuenta=cx)])
    _ok(lab.compra(cuerpo))
    peticion = RegistrarCompra(**cuerpo).model_dump()
    j_viejo = c2.unidad().ejecutar(c2.ctx(lab.owner), lambda s: viejo.registrar_compra(
        s, propiedad_id=uuid.UUID(lab.pid), peticion=peticion, reloj=x5.reloj(b.RELOJ)))
    assert j_viejo["idempotente"] is True
    assert j_viejo["compra"]["liquidez_atribuible"] == "-200000.00"
    assert "liquidez_atribuible_causa" not in j_viejo["compra"]
    assert _par(_ok(lab.compra(cuerpo))) == (None, SIN)


# ================================================================== laboratorio en la MISMA transaccion
def _guardas_laboratorio(conn) -> None:
    info = conn.info
    assert info.host in ("127.0.0.1", "localhost", "::1") and info.port != 5434, (info.host, info.port)
    assert info.dbname not in _BASES_NO_DESECHABLES, info.dbname
    assert conn.execute("SELECT rolsuper FROM pg_roles WHERE rolname = current_user").fetchone()[0] is True


@contextlib.contextmanager
def laboratorio(lab):
    """Conexion propia; todo dentro de UNA transaccion que siempre acaba en ROLLBACK (sin residuo)."""
    antes = b.huella(TABLAS)
    conn = psycopg.connect(h.dsn())
    try:
        _guardas_laboratorio(conn)
        conn.commit()
        with conn.transaction():
            conn.execute("SET LOCAL lock_timeout = '10s'")
            yield conn
            raise psycopg.Rollback()
    finally:
        conn.rollback()
        conn.close()
        assert b.huella(TABLAS) == antes, "el laboratorio ha dejado residuo"


def como_owner_en(conn, owner, sql: str, params: tuple = ()) -> None:
    conn.execute("SET LOCAL ROLE gapto_owner")
    conn.execute("SELECT set_config('gapto.owner_user_id', %s, true)", (str(owner),))
    conn.execute(sql, params)
    conn.execute("RESET ROLE")


def unidad_en(conn) -> UnidadDeTrabajo:
    @contextlib.contextmanager
    def _misma():
        yield conn
    return UnidadDeTrabajo(_misma, rol_runtime="gapto_runtime", max_intentos=1)


def compra_en(conn, lab, cuerpo: dict):
    """C-COMPRA-01 por el SERVICIO en la transaccion del laboratorio. Devuelve el dict o el ErrorMotor."""
    peticion = RegistrarCompra(**cuerpo).model_dump()
    try:
        return unidad_en(conn).ejecutar(c2.ctx(lab.owner), lambda s: cp.registrar_compra(
            s, propiedad_id=uuid.UUID(lab.pid), peticion=peticion, reloj=x5.reloj(b.RELOJ)))
    except ErrorMotor as e:
        return e


def _huella_en(conn) -> list:
    conn.execute("RESET ROLE")
    return [conn.execute(f"SELECT coalesce(md5(string_agg(x::text, '|' ORDER BY x::text)), '') FROM gapto.{t} x")
            .fetchone()[0] for t in TABLAS if t != "auditoria"]


def _h0_existe(conn, cuerpo) -> bool:
    conn.execute("RESET ROLE")
    return conn.execute("SELECT count(*) FROM gapto.hechos_financieros WHERE id = %s",
                        (cuerpo["intencion_id"],)).fetchone()[0] == 1


def _es_invariante(x) -> bool:
    return isinstance(x, ErrorMotor) and x.codigo == CodigoError.VIOLACION_INVARIANTE_FISICA


def test_t_liq_25_suma_invalida_nueva_sin_commit_y_replay_sin_escrituras(lab):
    """Suma 90 en la fecha de pago (restriccion diferible de 0240 sin validar): error en las dos ramas."""
    confirmada = lab.peticion()
    _ok(lab.compra(confirmada))
    labn = c2.Lab()                                                                  # otra propiedad, sin compra
    nueva = labn.peticion()                                                          # usa C2 el 2026-02-28
    with laboratorio(lab) as conn:
        conn.execute("SET CONSTRAINTS ALL DEFERRED")
        for x in (lab, labn):
            como_owner_en(conn, x.owner, "UPDATE gapto.cuenta_participaciones SET porcentaje = 40 "
                                         "WHERE cuenta_id = %s AND actor_id = %s", (x.c2, _ana(x)))
        assert _es_invariante(compra_en(conn, labn, nueva))                          # intencion nueva
        assert not _h0_existe(conn, nueva)                                           # sin COMMIT ni escrituras
        h0 = _huella_en(conn)
        assert _es_invariante(compra_en(conn, lab, confirmada))                      # replay
        assert _huella_en(conn) == h0 and _h0_existe(conn, confirmada)               # la compra sigue
    assert _par(_ok(lab.compra(confirmada))) == ("-215015.00", None)                 # tras el ROLLBACK


def test_t_liq_26_dos_filas_del_mismo_self_solapadas(lab):
    """El MISMO actor propio en dos participaciones solapadas (40 + 60 = 100) con la EXCLUDE de 0100 diferida."""
    nueva = lab.peticion(gastos=[])
    with laboratorio(lab) as conn:
        conn.execute("SET CONSTRAINTS ALL DEFERRED")
        como_owner_en(conn, lab.owner, "UPDATE gapto.cuenta_participaciones SET porcentaje = 40 WHERE cuenta_id = %s",
                      (lab.c1,))
        como_owner_en(conn, lab.owner, "INSERT INTO gapto.cuenta_participaciones (cuenta_id, actor_id, porcentaje, "
                                       "vigente_desde) VALUES (%s, %s, 60, DATE '2026-01-01')", (lab.c1, lab.actor))
        assert _es_invariante(compra_en(conn, lab, nueva))
        assert not _h0_existe(conn, nueva)
        with pytest.raises(psycopg.errors.ExclusionViolation):                       # la base lo rechaza al exigirla
            with conn.transaction():
                conn.execute("SET CONSTRAINTS gapto.ex_cuenta_participaciones__cuenta_actor IMMEDIATE")


class _CursorConBarrera:
    def __init__(self, real, barrera):
        self._real, self._barrera = real, barrera

    def __enter__(self):
        return self

    def __exit__(self, *a):
        self._real.close()

    def execute(self, sql, params=()):
        self._real.execute(sql, params)
        if "cuenta_participaciones" in sql:
            self._barrera()
        return self

    def fetchone(self):
        return self._real.fetchone()

    def fetchall(self):
        return self._real.fetchall()


class _SesionConBarrera:
    """Sesion del helper (prueba DEL HELPER, no E2E): tras cada sentencia sobre el reparto se ejecuta la barrera."""

    def __init__(self, conn, barrera):
        self._conn, self._barrera = conn, barrera
        self.conexion = self

    def cursor(self):
        return _CursorConBarrera(self._conn.cursor(), self._barrera)

    def uno(self, sql, params=()):
        with self.cursor() as cur:
            cur.execute(sql, params)
            return cur.fetchone()


def _runtime_en(conn, owner) -> None:
    conn.execute("SET LOCAL ROLE gapto_runtime")
    conn.execute("SELECT set_config('gapto.owner_user_id', %s, true)", (str(owner),))


def test_t_liq_27_una_sentencia_con_intercalacion_efectiva(lab):
    """Dos salidas de C2 en la misma fecha; tras la PRIMERA sentencia sobre el reparto otra conexion confirma
    30/70 (barrera determinista, sin locks de producto). Una unica instantanea: las dos salidas al 50 %."""
    movimientos = [(lab.c2, dt.date(2026, 2, 28), Decimal("-1000")), (lab.c2, dt.date(2026, 2, 28), Decimal("-3000"))]
    cambios = []

    def barrera():
        if not cambios:
            c2.como_owner(lab.owner, "UPDATE gapto.cuenta_participaciones SET porcentaje = CASE actor_id WHEN %s "
                                     "THEN 30 ELSE 70 END WHERE cuenta_id = %s", (lab.actor, lab.c2))
            cambios.append(1)
    with psycopg.connect(h.dsn()) as conn, conn.transaction():
        _runtime_en(conn, lab.owner)
        resultado = cp._liquidez_atribuible(_SesionConBarrera(conn, barrera), movimientos)
        visto_despues = conn.execute(
            "SELECT porcentaje FROM gapto.cuenta_participaciones cp JOIN gapto.actores_financieros a "
            "ON a.id = cp.actor_id WHERE cp.cuenta_id = %s AND a.tercero_id IS NULL", (lab.c2,)).fetchone()[0]
    assert cambios == [1] and Decimal(visto_despues) == 30                           # intercalacion efectiva
    assert resultado == cp.LiquidezAtribuible("-2000.00", None)                      # 50 % de -4000, no mezcla


def test_t_liq_28_visibilidad_completa_con_el_rol_real(lab):
    with psycopg.connect(h.dsn()) as conn, conn.transaction():
        total = conn.execute("SELECT count(*) FROM gapto.cuenta_participaciones WHERE cuenta_id = %s",
                             (lab.c2,)).fetchone()[0]
        _runtime_en(conn, lab.owner)
        assert conn.execute("SELECT current_user").fetchone()[0] == "gapto_runtime"
        fila = conn.execute(cp._REPARTOS_DE_SALIDAS, ([lab.c2], [dt.date(2026, 2, 28)])).fetchone()
    assert total == 2 and fila[1] == total and Decimal(fila[2]) == 100 and fila[4] == 1 and fila[5] == 0


@pytest.mark.parametrize("orden", ["sin_reparto_primero", "invalida_primero"])
def test_t_liq_29_30_mixto_sin_reparto_e_invalido_es_error(lab, orden):
    """Precedencia (AJ-D21-03): una salida sin reparto y otra con reparto invalido -> error, en los dos ordenes."""
    cx = _sin_reparto(lab)
    a = (cx, dt.date(2026, 2, 28), Decimal("-100"))
    bb = (lab.c2, dt.date(2026, 2, 28), Decimal("-100"))
    with laboratorio(lab) as conn:
        conn.execute("SET CONSTRAINTS ALL DEFERRED")
        como_owner_en(conn, lab.owner, "UPDATE gapto.cuenta_participaciones SET porcentaje = 40 "
                                       "WHERE cuenta_id = %s AND actor_id = %s", (lab.c2, _ana(lab)))
        _runtime_en(conn, lab.owner)
        with pytest.raises(ErrorMotor) as e:
            cp._liquidez_atribuible(_SesionConBarrera(conn, lambda: None), [a, bb] if orden.startswith("sin") else [bb, a])
        assert e.value.codigo == CodigoError.VIOLACION_INVARIANTE_FISICA
        conn.execute("RESET ROLE")


def test_t_liq_32_actor_incoherente_es_error_nunca_ausencia_ni_self(lab):
    """La fila SELF de C2 pasa a un actor de OTRO owner (fixture de superusuario en la transaccion): invisible
    por RLS -> referencia incoherente -> error en la compra nueva (servicio, misma transaccion)."""
    otro_owner, otro_actor = h.crear_tenant()
    nueva = lab.peticion()
    with laboratorio(lab) as conn:
        conn.execute("UPDATE gapto.cuenta_participaciones SET actor_id = %s WHERE cuenta_id = %s AND actor_id = %s",
                     (otro_actor, lab.c2, lab.actor))
        assert _es_invariante(compra_en(conn, lab, nueva))
        assert not _h0_existe(conn, nueva)
