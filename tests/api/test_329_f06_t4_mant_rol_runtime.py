# ============================================================
# GAPTO MOBILE 2027
# Fichero: test_329_f06_t4_mant_rol_runtime.py
# Ruta: tests/api/test_329_f06_t4_mant_rol_runtime.py
# Descripcion: F06 T4 · MANT de seguridad del rol runtime (R-RB3-01, STOP de H-B3-08). El adaptador nunca opera con el
#   usuario del DSN ni con un rol privilegiado:
#     - GAPTO_DB_RUNTIME_ROLE ausente -> gapto_runtime; presente y vacio o solo espacios -> ConfiguracionInvalida;
#     - una ConfiguracionApi construida a mano sin rol (None) no arranca (RolRuntimeInseguro): ninguna via deja None;
#     - rol runtime superusuario (postgres) -> no arranca, motivo «superusuario»;
#     - rol runtime con BYPASSRLS (rol temporal NOLOGIN creado y retirado por el test) -> no arranca, motivo «BYPASSRLS»;
#     - gapto_runtime -> arranca; current_user = gapto_runtime sin rolsuper ni rolbypassrls y la lectura de otro tenant
#       devuelve 0 filas (RLS);
#     - reproduccion de la sonda H-B3-08: con la variable vacia no se puede construir el adaptador, asi que la lectura
#       entre tenants con privilegios es imposible.
#   Base DESECHABLE (crea un rol temporal a nivel de cluster y lo retira; requiere el superusuario del cluster de test).
# Version: 0.1.0 (F06 T4 · MANT rol runtime, mandato 5a4e2388…, decision 77fa78d9…)
# ============================================================
from __future__ import annotations

import uuid
from contextlib import contextmanager

import psycopg
import pytest

import f05_05_helpers as x
import vs01_api_helpers as h
from app.api.app import create_app
from app.api.configuracion import ConfiguracionApi, ConfiguracionInvalida, RolRuntimeInseguro
from app.core.contexto import ContextoOperacion
from app.core.unidad_trabajo import UnidadDeTrabajo

RELOJ = "2026-11-20T12:00:00"


@contextmanager
def _prov():
    with psycopg.connect(h.dsn()) as c:
        yield c


def _owners():
    return x.entorno(RELOJ)[0], x.entorno(RELOJ)[0]


@pytest.mark.parametrize("valor", ["", "   "], ids=["vacio", "espacios"])
def test_variable_presente_y_vacia_rechazada(valor):
    with pytest.raises(ConfiguracionInvalida, match="GAPTO_DB_RUNTIME_ROLE presente pero vacio"):
        h.configuracion(uuid.uuid4(), GAPTO_DB_RUNTIME_ROLE=valor)


def test_variable_ausente_es_gapto_runtime():
    assert h.configuracion(uuid.uuid4()).rol_runtime == "gapto_runtime"


def test_configuracion_a_mano_sin_rol_no_arranca():
    base = h.configuracion(uuid.uuid4())
    cfg = ConfiguracionApi(entorno=base.entorno, dsn=base.dsn, owner_user_id=base.owner_user_id,
                           token_desarrollo=base.token_desarrollo, rol_runtime=None,  # type: ignore[arg-type]
                           bases_permitidas=base.bases_permitidas)
    with pytest.raises(RolRuntimeInseguro, match="Rol runtime ausente"):
        create_app(cfg)


def test_rol_superusuario_no_arranca():
    cfg = h.configuracion(uuid.uuid4(), GAPTO_DB_RUNTIME_ROLE="postgres")
    with pytest.raises(RolRuntimeInseguro, match="superusuario"):
        create_app(cfg)


def test_rol_con_bypassrls_no_arranca():
    rol = f"gapto_t329_bypass_{uuid.uuid4().hex[:8]}"
    with psycopg.connect(h.dsn(), autocommit=True) as c:
        c.execute(f"CREATE ROLE {rol} NOLOGIN NOSUPERUSER BYPASSRLS")
    try:
        cfg = h.configuracion(uuid.uuid4(), GAPTO_DB_RUNTIME_ROLE=rol)
        with pytest.raises(RolRuntimeInseguro, match="BYPASSRLS"):
            create_app(cfg)
    finally:
        with psycopg.connect(h.dsn(), autocommit=True) as c:
            c.execute(f"DROP ROLE IF EXISTS {rol}")


def test_gapto_runtime_arranca_con_rls_efectiva():
    dueno_a, dueno_b = _owners()
    cfg = h.configuracion(dueno_b)
    app = create_app(cfg)                                     # arranca: comprobacion positiva superada
    assert app is not None
    u = UnidadDeTrabajo(_prov, rol_runtime=cfg.rol_runtime)
    fila = u.ejecutar(ContextoOperacion.de_usuario(dueno_b, request_id=uuid.uuid4()), lambda s: s.uno(
        "SELECT current_user::text, (SELECT rolsuper FROM pg_roles WHERE rolname = current_user), "
        "(SELECT rolbypassrls FROM pg_roles WHERE rolname = current_user), "
        "(SELECT count(*) FROM gapto.actores_financieros WHERE owner_user_id = %s), "
        "(SELECT count(*) FROM gapto.actores_financieros WHERE owner_user_id = %s)", (str(dueno_a), str(dueno_b))),
        solo_lectura=True)
    assert fila == ("gapto_runtime", False, False, 0, 1), fila


def test_reproduccion_sonda_h_b3_08_ya_no_es_posible():
    """La sonda H-B3-08 arrancaba con GAPTO_DB_RUNTIME_ROLE vacio, operaba como el superusuario del DSN y el owner B veia
    filas del owner A. Con el MANT, esa configuracion no se puede construir: no hay adaptador con el que leer."""
    dueno_a, dueno_b = _owners()
    with pytest.raises(ConfiguracionInvalida):
        create_app(h.configuracion(dueno_b, GAPTO_DB_RUNTIME_ROLE=""))
    # y por la via de la propia sonda (ConfiguracionApi con rol None): tampoco arranca
    base = h.configuracion(dueno_b)
    with pytest.raises(RolRuntimeInseguro):
        create_app(ConfiguracionApi(entorno=base.entorno, dsn=base.dsn, owner_user_id=dueno_b,
                                    token_desarrollo=base.token_desarrollo, rol_runtime=None,  # type: ignore[arg-type]
                                    bases_permitidas=base.bases_permitidas))
