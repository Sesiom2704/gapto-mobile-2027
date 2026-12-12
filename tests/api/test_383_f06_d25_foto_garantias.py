# ============================================================
# GAPTO MOBILE 2027
# Fichero: test_383_f06_d25_foto_garantias.py
# Ruta: tests/api/test_383_f06_d25_foto_garantias.py
# Descripcion: F06 TU-F06 · dictamen 25, AJ-C25-04 (B3, rama ta-a3-pat; nacido en d25-b3-foto cc1b43d). Garantias
#   a)-h) de la unidad de trabajo `foto` (REPEATABLE READ READ ONLY, contrato tanda A §A3.2 bis) que NO tenian prueba
#   primaria exacta (matriz en HANDOFF_D25_P3). test_374 solo fija la sentencia SET; aqui la CONDUCTA:
#   a) dos lecturas dentro de la foto ven la misma instantanea aunque otra transaccion confirme entre ellas
#      (control: la misma secuencia en READ COMMITTED SI ve el cambio, asi que el oraculo discrimina el aislamiento);
#   b) una unidad nueva posterior ve lo confirmado;
#   c) READ ONLY: una escritura dentro de la foto falla con 25006 y no deja fila;
#   d) el aislamiento rige desde la primera sentencia (SHOW transaction_isolation / transaction_read_only dentro);
#   e) rol gapto_runtime y GUC de owner dentro de la foto;
#   f) conexion REUTILIZADA (proveedor tipo pool): tras una foto, la unidad siguiente vuelve a READ COMMITTED READ
#      WRITE, sin rol ni owner residuales, y con el owner nuevo;
#   g) la unidad ordinaria de escritura conserva READ COMMITTED READ WRITE y el rollback completo ante un fallo;
#   h) foto no se activa para escritores: foto=True sin solo_lectura -> ValueError SIN abrir conexion, y en backend/app
#      el unico `foto=` es el literal True de vistas/rutas.py con solo_lectura=True (sin **kwargs hacia la unidad).
#   Como gapto_runtime con RLS (UnidadDeTrabajo); fixtures como gapto_owner. Datos sinteticos, base desechable.
# Version: 0.1.0 (F06 D25 P3, AJ-C25-04; solo pruebas, rama local sin push)
# Version: 0.1.1 (F06 D25 Adenda 01 Q3, decision 12f-1.2): incorporado a ta-a3-pat en commit propio; solo cabecera,
#   los oraculos no cambian (control y mutantes MF-01..09 repetidos sobre el nuevo HEAD).
# ============================================================
from __future__ import annotations

import ast
import contextlib
import pathlib
import uuid

import psycopg
import pytest

import f06_01_b2_helpers as c2
import vs01_api_helpers as h
from app.core.unidad_trabajo import UnidadDeTrabajo

RAIZ = pathlib.Path(__file__).resolve().parents[2]
N_CUENTAS = "SELECT count(*) FROM gapto.cuentas"
AISLAMIENTO = "SELECT current_setting('transaction_isolation'), current_setting('transaction_read_only')"


@pytest.fixture()
def owner():
    o, actor = h.crear_tenant()
    h.crear_cuenta(o, [(actor, 100)])
    return o, actor


def _ejecutar(owner_id, operacion, unidad=None, **kw):
    return (unidad or c2.unidad()).ejecutar(c2.ctx(owner_id), operacion, nombre="D25 foto", **kw)


def _sqlstates(exc: BaseException) -> set[str]:
    vistos, salida, x = set(), set(), exc
    pila = [exc]
    while pila:
        x = pila.pop()
        if x is None or id(x) in vistos:
            continue
        vistos.add(id(x))
        if getattr(x, "sqlstate", None):
            salida.add(x.sqlstate)
        pila += [x.__cause__, x.__context__]
    return salida


# ------------------------------------------------------------------ a) y b)
@pytest.mark.parametrize("foto", [True, False], ids=["foto", "control_read_committed"])
def test_a_misma_instantanea_dentro_de_la_foto_y_b_unidad_nueva_ve_lo_confirmado(owner, foto):
    o, actor = owner

    def operacion(s):
        antes = s.uno(N_CUENTAS)[0]
        h.crear_cuenta(o, [(actor, 100)])          # OTRA transaccion confirma entre las dos lecturas
        despues = s.uno(N_CUENTAS)[0]
        return antes, despues

    antes, despues = _ejecutar(o, operacion, solo_lectura=True, foto=foto)
    if foto:
        assert despues == antes, "la foto vio una confirmacion posterior a su instantanea"
    else:
        assert despues == antes + 1, "control: READ COMMITTED debe ver la confirmacion (el oraculo discrimina)"
    # b) una unidad NUEVA (otra transaccion) ve lo confirmado
    assert _ejecutar(o, lambda s: s.uno(N_CUENTAS)[0], solo_lectura=True, foto=True) == antes + 1


# ------------------------------------------------------------------ c)
def test_c_read_only_impide_escribir_dentro_de_la_foto(owner):
    o, _ = owner
    tercero = uuid.uuid4()

    def operacion(s):
        s.ejecutar("INSERT INTO gapto.terceros (id, owner_user_id, nombre) VALUES (%s, %s, 'D25 foto')", (tercero, o))

    with pytest.raises(Exception) as e:
        _ejecutar(o, operacion, solo_lectura=True, foto=True)
    assert "25006" in _sqlstates(e.value), (type(e.value).__name__, _sqlstates(e.value))
    assert h.leer(o, "SELECT count(*) FROM gapto.terceros WHERE id = %s", (tercero,)) == [(0,)]


# ------------------------------------------------------------------ d) y e)
def test_d_aislamiento_desde_la_primera_sentencia_y_e_rol_y_owner(owner):
    o, _ = owner
    fila = _ejecutar(o, lambda s: s.uno(
        "SELECT current_setting('transaction_isolation'), current_setting('transaction_read_only'), current_user, "
        "current_setting('gapto.owner_user_id')"), solo_lectura=True, foto=True)
    assert fila == ("repeatable read", "on", "gapto_runtime", str(o))


# ------------------------------------------------------------------ f)
def test_f_conexion_reutilizada_sin_contexto_residual(owner):
    o, _ = owner
    otro, _ = h.crear_tenant()
    with psycopg.connect(h.dsn()) as compartida:
        @contextlib.contextmanager
        def pool():                       # proveedor tipo pool: SIEMPRE la misma conexion, sin cerrarla
            yield compartida

        u = UnidadDeTrabajo(pool, rol_runtime="gapto_runtime", max_intentos=3, espera_inicial_s=0.001)
        assert _ejecutar(o, lambda s: s.uno(AISLAMIENTO), unidad=u, solo_lectura=True, foto=True) == \
            ("repeatable read", "on")
        # fuera de toda transaccion, en la misma conexion: nada de la foto persiste en la sesion
        fuera = compartida.execute("SELECT current_setting('transaction_isolation'), "
                                   "current_setting('transaction_read_only'), current_user = session_user, "
                                   "coalesce(current_setting('gapto.owner_user_id', true), '')").fetchone()
        compartida.rollback()
        assert fuera == ("read committed", "off", True, ""), fuera
        siguiente = _ejecutar(otro, lambda s: s.uno(AISLAMIENTO + ", current_user, current_setting('gapto.owner_user_id')"),
                              unidad=u)
        assert siguiente == ("read committed", "off", "gapto_runtime", str(otro)), siguiente


# ------------------------------------------------------------------ g)
def test_g_unidad_ordinaria_de_escritura_conserva_aislamiento_y_rollback(owner):
    o, _ = owner
    assert _ejecutar(o, lambda s: s.uno(AISLAMIENTO)) == ("read committed", "off")
    tercero = uuid.uuid4()

    def operacion(s):
        s.ejecutar("INSERT INTO gapto.terceros (id, owner_user_id, nombre) VALUES (%s, %s, 'D25 rollback')", (tercero, o))
        assert s.uno("SELECT count(*) FROM gapto.terceros WHERE id = %s", (tercero,)) == (1,)
        raise RuntimeError("D25: fallo tras escribir")

    with pytest.raises(Exception):
        _ejecutar(o, operacion)
    assert h.leer(o, "SELECT count(*) FROM gapto.terceros WHERE id = %s", (tercero,)) == [(0,)]


# ------------------------------------------------------------------ h)
def test_h_foto_sin_solo_lectura_rechazada_sin_abrir_conexion(owner):
    o, _ = owner
    abiertas = []

    @contextlib.contextmanager
    def espia():
        abiertas.append(1)
        with psycopg.connect(h.dsn()) as c:
            yield c

    u = UnidadDeTrabajo(espia, rol_runtime="gapto_runtime", max_intentos=1, espera_inicial_s=0.001)
    with pytest.raises(ValueError):
        u.ejecutar(c2.ctx(o), lambda s: s.uno("SELECT 1"), nombre="D25 h", foto=True)
    assert abiertas == []


def test_h_unico_llamador_de_foto_es_la_lectura_de_vistas():
    usos, kwargs_libres = [], []
    for p in sorted((RAIZ / "backend" / "app").rglob("*.py")):
        rel = p.relative_to(RAIZ).as_posix()
        if rel == "backend/app/core/unidad_trabajo.py":
            continue                      # la propia unidad propaga `foto=foto` de ejecutar a ejecutar_con_traza
        for n in ast.walk(ast.parse(p.read_text(encoding="utf-8"))):
            if not isinstance(n, ast.Call):
                continue
            nombres = {k.arg for k in n.keywords}
            if "foto" in nombres:
                kw = {k.arg: ast.unparse(k.value) for k in n.keywords}
                usos.append((rel, kw["foto"], kw.get("solo_lectura")))
            if isinstance(n.func, ast.Attribute) and n.func.attr in ("ejecutar", "ejecutar_con_traza") and \
                    any(k.arg is None for k in n.keywords):
                kwargs_libres.append((rel, n.lineno))
    assert usos == [("backend/app/patrimonio/vistas/rutas.py", "True", "True")], usos
    assert kwargs_libres == [], kwargs_libres
