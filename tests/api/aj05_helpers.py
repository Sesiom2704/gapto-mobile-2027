# ============================================================
# GAPTO MOBILE 2027
# Fichero: aj05_helpers.py
# Ruta: tests/api/aj05_helpers.py
# Descripcion: Utilidades de los tests de AJ-05 (F06 T4; plazos de servidor, desenlaces de persistencia y registro de
#   peticiones). Solo tests; no cambian el codigo bajo prueba:
#   - `Proveedor`: proveedor de conexiones con ganchos por apertura (antes de conectar, antes del COMMIT y despues del
#     COMMIT) para provocar cortes, esperas y errores en puntos exactos de una unidad de trabajo. La conexion real es
#     de psycopg contra GAPTO_TEST_DATABASE_URL; el gancho recibe el numero de apertura y la conexion.
#   - `cliente`: TestClient con el reloj fijo de los laboratorios, el proveedor y el registro de peticiones inyectados.
#   - `registro`/`eventos`: registro JSONL real en un directorio temporal y lectura de sus eventos.
#   - `bloquear_raiz`: otra sesion retiene el advisory por raiz de OP-22 de una intencion (espera por lock real).
#   - `plazo`: fija los plazos de clase para un test (monkeypatch).
#   - Ganchos EXTERIORES (A1 c12, aditivos): `antes_commit_exterior(n, conexion, info)` y
#     `despues_commit_exterior(n, conexion, info)` solo para la transaccion EXTERIOR real de psycopg
#     (`_outer_transaction` verdadero y sin savepoint, evaluado tras entrar); `commits_exteriores` por apertura y
#     `eventos_exteriores` con la peticion. Un RELEASE SAVEPOINT no los dispara. El gancho legado no cambia.
#   - Gancho `antes_sentencia(n, conexion, sql)` (A1 test_204, aditivo): se invoca INMEDIATAMENTE antes de emitir cada
#     sentencia de un cursor de esa apertura (cursor_factory propio, instalado solo si el gancho esta definido al
#     abrir). Sirve para marcar el inicio real de una adquisicion bloqueante (p. ej. la raiz OP22 de P2).
# Version: 0.1.0 (F06 T4 · AJ-05 ampliado + R-C7-07, mandato b4ff6b70… y adenda 01 24113472…)
# Version: 0.2.0 (F06 T4 · A1 c12, mandato 52ebc57b…; contrato cebb0a9e… §11; resolucion ORQ 5a2abcba…: diff solo
#   aditivo, `registro` y la API publica intocables)
# Version: 0.3.0 (F06 T4 · A1 test_204[gasto], mandato f762c6d1…; contrato e13bf7a6… §12): gancho `antes_sentencia`
#   (solo aditivo; c12, legado y `registro` intactos)
# Version: 0.4.0 (F06 T4 · A1 subsanacion del cierre, mandato 1c1706ae…; dictamen 724109ac… AJ-A1C-02): gancho
#   `despues_sentencia(n, conexion, sql, info)` con el RETORNO o FALLO (t, sqlstate, params) de cada sentencia, para
#   medir la ADQUISICION real de la raiz OP22 de P2 (solo aditivo)
# ============================================================
from __future__ import annotations

import contextlib
import json
import pathlib
import time
import uuid
from typing import Any, Callable

import psycopg

import f05_05_helpers as x
import vs01_api_helpers as h
from app.api import registro_peticiones as regp
from app.core import peticion as pet

GASTO = "/v1/intenciones/gasto-pagado"
RELOJ = "2026-10-10T12:00:00"


class _Tx:
    """Envuelve `conexion.transaction()`: ganchos justo antes de pedir el COMMIT y justo despues de confirmarlo."""

    def __init__(self, interna, prov: "Proveedor", n: int, real) -> None:
        self._i, self._p, self._n, self._real = interna, prov, n, real

    def __enter__(self):
        self._estado_previo = self._real.pgconn.transaction_status   # A1 c12: IDLE antes del BEGIN exterior
        return self._i.__enter__()

    def __exit__(self, et, ev, tb):
        if et is None and self._p.antes_commit is not None:
            self._p.antes_commit(self._n, self._real)
        info = self._info_exterior()                                  # A1 c12: exterior real, evaluado tras entrar
        if et is None and info["exterior"]:
            self._p.eventos_exteriores.append({**info, "evento": "ANTES_COMMIT", "t": time.monotonic()})
            if self._p.antes_commit_exterior is not None:
                self._p.antes_commit_exterior(self._n, self._real, info)
        r = self._i.__exit__(et, ev, tb)
        t_retorno = time.monotonic()                                  # A1 c12: retorno del COMMIT, antes de nada
        if et is None:
            self._p.confirmadas.append(self._n)
            if self._p.despues_commit is not None:
                self._p.despues_commit(self._n, self._real)
        if et is None and info["exterior"]:
            self._p.commits_exteriores[self._n] = self._p.commits_exteriores.get(self._n, 0) + 1
            info = {**info, "t_retorno": t_retorno}
            self._p.eventos_exteriores.append({**info, "evento": "RETORNO_COMMIT"})
            if self._p.despues_commit_exterior is not None:
                self._p.despues_commit_exterior(self._n, self._real, info)
        return r

    def _info_exterior(self) -> dict:
        """A1 c12: la transaccion es EXTERIOR si psycopg la abrio desde IDLE (`_outer_transaction`) y sin savepoint.
        Si el atributo privado no existe (otra version de psycopg), `exterior` es None: el test falla cerrado.
        `Connection.transaction()` de psycopg 3.3.6 es un @contextmanager: la `Transaction` efectiva es la local `tx`
        del generador, suspendido en su `yield` mientras dura el bloque (se lee sin cambiar la delegacion)."""
        marco = getattr(getattr(self._i, "gen", None), "gi_frame", None)
        tx = marco.f_locals.get("tx") if marco is not None else None
        outer = getattr(tx, "_outer_transaction", None)
        sp = getattr(tx, "_savepoint_name", None)
        estado = pet.actual()
        return {"n": self._n, "outer_transaction": outer, "savepoint_name": sp,
                "estado_previo": getattr(self, "_estado_previo", None),
                "exterior": (outer is True and not sp) if outer is not None else None,
                "http_request_id": str(estado.http_request_id) if estado is not None else None,
                "id_estado_peticion": id(estado) if estado is not None else None}


class ConexionEspia:
    """Delega todo en la conexion real salvo `transaction()`."""

    def __init__(self, real, prov: "Proveedor", n: int) -> None:
        object.__setattr__(self, "_real", real)
        object.__setattr__(self, "_prov", prov)
        object.__setattr__(self, "_n", n)

    def __getattr__(self, nombre):
        return getattr(self._real, nombre)

    def __setattr__(self, nombre, valor):
        setattr(self._real, nombre, valor)

    def transaction(self, *a, **k):
        return _Tx(self._real.transaction(*a, **k), self._prov, self._n, self._real)


class Proveedor:
    """Una conexion nueva por apertura (como el proveedor por defecto) con ganchos opcionales."""

    def __init__(self) -> None:
        self.aperturas = 0
        self.confirmadas: list[int] = []
        self.al_abrir: Callable[[int], None] | None = None
        self.antes_commit: Callable[[int, Any], None] | None = None
        self.despues_commit: Callable[[int, Any], None] | None = None
        # A1 c12 (aditivo): ganchos y contadores SOLO de la transaccion exterior real
        self.antes_commit_exterior: Callable[[int, Any, dict], None] | None = None
        self.despues_commit_exterior: Callable[[int, Any, dict], None] | None = None
        self.commits_exteriores: dict[int, int] = {}
        self.eventos_exteriores: list[dict] = []
        # A1 test_204 (aditivo): gancho inmediatamente anterior a cada sentencia de un cursor de la apertura
        self.antes_sentencia: Callable[[int, Any, str], None] | None = None
        # A1 subsanacion (AJ-A1C-02, aditivo): retorno o fallo de cada sentencia (t, sqlstate, params)
        self.despues_sentencia: Callable[[int, Any, str, dict], None] | None = None

    def limpiar(self) -> None:
        self.al_abrir = self.antes_commit = self.despues_commit = None
        self.antes_commit_exterior = self.despues_commit_exterior = None
        self.antes_sentencia = None
        self.despues_sentencia = None

    @contextlib.contextmanager
    def __call__(self):
        self.aperturas += 1
        n = self.aperturas
        if self.al_abrir is not None:
            self.al_abrir(n)
        estado = pet.actual()
        with psycopg.connect(h.dsn(), connect_timeout=estado.connect_timeout_s() if estado else 5) as c:
            if self.antes_sentencia is not None:   # A1 test_204: cursor con gancho solo si hay gancho al abrir
                c.cursor_factory = type("_CursorConGancho", (_CursorConGancho,), {"_gancho_prov": self, "_gancho_n": n})
            if self.antes_sentencia is None and self.despues_sentencia is not None:   # A1 subsanacion AJ-A1C-02
                c.cursor_factory = type("_CursorConGancho", (_CursorConGancho,), {"_gancho_prov": self, "_gancho_n": n})
            yield ConexionEspia(c, self, n)


class _CursorConGancho(psycopg.Cursor):
    """A1 test_204 (aditivo): cursor de psycopg que llama a `Proveedor.antes_sentencia(n, conexion, sql)` justo antes
    de emitir la sentencia. Si el gancho ya no esta (limpiar), se comporta como un cursor normal."""

    _gancho_prov: "Proveedor | None" = None
    _gancho_n: int = 0

    def execute(self, query, params=None, **kw):
        p = self._gancho_prov
        if p is not None and p.antes_sentencia is not None:
            p.antes_sentencia(self._gancho_n, self.connection, query if isinstance(query, str) else str(query))
        if p is not None and getattr(p, "despues_sentencia", None) is not None:   # A1 subsanacion AJ-A1C-02
            sql = query if isinstance(query, str) else str(query)
            try:
                r = super().execute(query, params, **kw)
            except BaseException as exc:
                p.despues_sentencia(self._gancho_n, self.connection, sql, {
                    "ok": False, "t": time.monotonic(), "sqlstate": getattr(exc, "sqlstate", None),
                    "excepcion": type(exc).__name__, "params": params})
                raise
            p.despues_sentencia(self._gancho_n, self.connection, sql,
                                {"ok": True, "t": time.monotonic(), "sqlstate": None, "params": params})
            return r
        return super().execute(query, params, **kw)


def cliente(owner: uuid.UUID, *, proveedor: Proveedor | None = None, registro=None, reloj: str = RELOJ):
    kw: dict[str, Any] = {"reloj": x.reloj(reloj)}
    if proveedor is not None:
        kw["proveedor_conexion"] = proveedor
    if registro is not None:
        kw["registro"] = registro
    return h.cliente(owner, **kw)


def registro(directorio: pathlib.Path, **kw) -> regp.RegistroPeticiones:
    return regp.RegistroPeticiones.abrir(directorio, **kw)


def eventos(reg: regp.RegistroPeticiones) -> list[dict]:
    f = reg.fichero_actual()
    if not f.exists():
        return []
    return [json.loads(l) for l in f.read_text(encoding="utf-8").splitlines() if l.strip()]


def terminadas(reg: regp.RegistroPeticiones, ruta: str | None = None) -> list[dict]:
    return [e for e in eventos(reg) if e["evento"] == "TERMINADA" and (ruta is None or e["ruta"] == ruta)]


def ultima(reg: regp.RegistroPeticiones, ruta: str | None = None) -> dict:
    t = terminadas(reg, ruta)
    assert t, f"sin TERMINADA para {ruta}"
    return t[-1]


@contextlib.contextmanager
def bloquear_raiz(intencion_id: str):
    """Otra sesion (superusuario de la base desechable) retiene el advisory por raiz de OP-22 de la intencion
    (compuesto_repository.tomar_advisory_raiz) hasta salir del bloque."""
    with psycopg.connect(h.dsn()) as c:
        c.execute("SELECT pg_advisory_xact_lock(hashtext('gapto:OP22'), hashtext(%s::uuid::text))", (intencion_id,))
        yield
        c.rollback()


def plazo(monkeypatch, *, a: float | None = None, b: float | None = None) -> None:
    if a is not None:
        monkeypatch.setitem(pet.PLAZO_CLASE_S, "A", a)
    if b is not None:
        monkeypatch.setitem(pet.PLAZO_CLASE_S, "B", b)


def dormir_hasta_restante(limite_s: float) -> None:
    """Desde dentro de una unidad: consume el plazo de la peticion hasta que queden `limite_s` segundos."""
    e = pet.actual()
    assert e is not None, "fuera de una peticion HTTP"
    time.sleep(max(0.0, e.restante() - limite_s))


def hechos(owner: uuid.UUID, hecho_id) -> int:
    return h.leer(owner, "SELECT count(*) FROM gapto.hechos_financieros WHERE id = %s", (str(hecho_id),))[0][0]


def auditoria(owner: uuid.UUID) -> int:
    return h.leer(owner, "SELECT count(*) FROM gapto.auditoria")[0][0]


def corte(*_a) -> None:
    raise psycopg.OperationalError("conexion perdida (simulada por el test)")
