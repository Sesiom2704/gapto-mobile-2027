# ============================================================
# GAPTO MOBILE 2027
# Fichero: test_392_f06_saud1_b2_saldar_concurrencia_serial.py
# Ruta: tests/api/test_392_f06_saud1_b2_saldar_concurrencia_serial.py
# Descripcion: S-AUD-1 fase 1 · B2 (A2 Saldar), H-03, solo pruebas (13j-2). Series de concurrencia DETERMINISTAS de
#   Saldar (contrato tanda A R-A2-07b y C-05; AJ-C32-06), en los DOS sentidos del interleaving:
#     - Saldar || Saldar con conjuntos de posiciones solapados;
#     - Saldar frente al cambio de capacidad de la cuenta (activar y desactivar RECIBIR_INGRESO) y frente al cierre de
#       la cuenta (no hay writer de producto que cierre cuentas: se emula con UPDATE de fecha_cierre en una
#       transaccion propia, que toma el mismo row lock de la fila de la cuenta);
#     - reintentos concurrentes de la misma intencion (misma huella y huella distinta);
#     - writers de posiciones CON la raiz INVERSIONES (cobro unitario, perdon, OP-21 «Corregir reparto», alta de
#       posicion) y SIN ella (OP-21 «corregir categoria», OP-21P «corregir pago», reabrir posicion por el servicio;
#       inventario de locks en la evidencia S-AUD-1 B2), con una pausa a mitad de adquisicion para los writers sin
#       raiz (tras bloquear sus hechos o posiciones): es el interleaving que formaria el ciclo cuenta <-> posicion.
#   Mecanismo (nada de sleep como sincronizacion):
#     - el PRIMERO se detiene con un Event dentro de su transaccion (justo antes del COMMIT, con todos sus locks, o tras
#       su primer lock de hechos/posiciones); su pid se lee en la propia sesion;
#     - el SEGUNDO arranca despues y se espera, por sondeo de pg_stat_activity, a que este bloqueado por ese pid
#       (pg_blocking_pids). Se registra en que espera (wait_event) y la sentencia (oraculo del lock que serializa);
#     - se libera el primero y se exigen codigos EXACTOS en los dos (oraculo estricto: nada de «200 o 409») y que
#       ningun intento haya fallado por 40P01/40001/55P03 (se registra el SQLSTATE de todo error que pase por la
#       clasificacion de la UnidadDeTrabajo, tambien los que se reintentan).
#   Traza opcional en JSONL fuera del repositorio con GAPTO_SAUD1_B2_TRAZA (evidencia; no es oraculo).
#   Datos sinteticos; base desechable. Se ejecuta en una invocacion aparte, en serie.
# Version: 0.1.0 (S-AUD-1 fase 1 · B2, decision 13j-2)
# Version: 0.1.1 (S-AUD-1 fase 1 · B2, calibracion t1): cierre con enabled=false (ck_cuentas__cierre_deshabilita);
#   oraculos exactos observados de OP-21 (INTEGRIDAD_POSICION_VIOLADA) y de «corregir categoria» (no alcanzable);
#   OP-21P con motivo; el replay concurrente compara asignaciones (la respuesta completa: defecto en test_393).
# Version: 0.2.0 (S-AUD-1 consolidado, decision 13k, AJ-C33-06): el replay concurrente vuelve a exigir la respuesta
#   original completa (ROJA por defecto, STOP S-B2-01); entrada: INVENTARIO_LOCKS_A2_v0.1 (riesgos R-L1..R-L6).
# Version: 0.2.1 (S-AUD-1 consolidado, tirada t3): OP-21P sobre un gasto repartido rechaza con
#   CORRECCION_AGREGADA_REQUERIDA tras tomar C, H y P (regla de producto, no defecto); «rival primero» con pausa tras
#   hechos y tras posiciones.
# Version: 0.2.2 (S-AUD-1 F2 · B2, decision 13r-1, STOP-F5-01): el sustituto de ejecutar_con_traza del Arbitro acepta
#   foto=False y lo pasa a original(...) solo si es verdadero. Variante compatible elegida por la orquestacion: el
#   literal rompe la rama B2 aislada, que no tiene foto en la UdT; con la UdT de B3 el efecto es identico. Sin tocar
#   oraculos, pausas ni aserciones.
# Version: 0.2.3 (S-AUD-1 cierre delta · adenda 1 · B2, decision 14b-5; S-F2-B2-02 / Q-MT-06): espera DETERMINISTA en
#   _esperar_bloqueo. Una fila solo cuenta cuando el backend bloqueado por `pid` ya publica su espera
#   (wait_event_type no nulo) Y tiene un lock no concedido en pg_locks; antes se aceptaba la primera fila de
#   pg_blocking_pids, que podia llegar con wait_event aun NULL (carrera de observacion). Plazo ESPERA_S y, si se
#   agota, diagnostico con pg_stat_activity y los locks no concedidos. Sin tocar aserciones.
# ============================================================
from __future__ import annotations

import decimal
import json
import os
import threading
import time
import uuid

import psycopg
import pytest

import f05_06_m3_helpers as m
import f05_05_helpers as x
import vs01_api_helpers as h

D = decimal.Decimal
RELOJ = "2026-10-20T12:00:00"
ESPERA_S = 30


# ------------------------------------------------------------------ infraestructura determinista
class Pausa:
    """Pausa de un solo disparo: el primer hilo que llega al punto se detiene hasta `seguir`."""

    def __init__(self, punto: str):
        self.punto = punto
        self.dentro, self.seguir = threading.Event(), threading.Event()
        self.pid = None
        self._usada = threading.Lock()
        self.disparada = False

    def llegar(self, sesion) -> None:
        with self._usada:
            if self.disparada:
                return
            self.disparada = True
        self.pid = sesion.uno("SELECT pg_backend_pid()")[0]
        self.dentro.set()
        assert self.seguir.wait(ESPERA_S), "nadie libero la pausa"


class Arbitro:
    def __init__(self, monkeypatch):
        from app.core import unidad_trabajo as ut
        from app.repositories import posiciones_repository as repo_pos
        from app.repositories import relaciones_repository as repo_rel

        self.pausa: Pausa | None = None
        self.sqlstates: list[str | None] = []
        arb = self
        original = ut.UnidadDeTrabajo.ejecutar_con_traza

        def ejecutar_con_traza(self_, contexto, operacion, *, nombre="operacion", solo_lectura=False, foto=False):
            extra = {"foto": foto} if foto else {}   # 13r-1 (b): compatible con la UdT con y sin foto
            p = arb.pausa
            if p is not None and p.punto == "precommit" and not solo_lectura and not p.disparada:
                def envuelta(s):
                    valor = operacion(s)
                    p.llegar(s)
                    return valor
                return original(self_, contexto, envuelta, nombre=nombre, solo_lectura=solo_lectura, **extra)
            return original(self_, contexto, operacion, nombre=nombre, solo_lectura=solo_lectura, **extra)

        monkeypatch.setattr(ut.UnidadDeTrabajo, "ejecutar_con_traza", ejecutar_con_traza)
        clasificar = ut.es_reintentable

        def es_reintentable(exc):
            arb.sqlstates.append(getattr(exc, "sqlstate", None))
            return clasificar(exc)

        monkeypatch.setattr(ut, "es_reintentable", es_reintentable)

        def tras(fn, punto):
            def envuelta(sesion, *a, **k):
                r = fn(sesion, *a, **k)
                p = arb.pausa
                if p is not None and p.punto == punto and not p.disparada:
                    p.llegar(sesion)
                return r
            return envuelta

        monkeypatch.setattr(repo_rel, "bloquear_hechos", tras(repo_rel.bloquear_hechos, "tras_hechos"))
        monkeypatch.setattr(repo_pos, "bloquear_posiciones", tras(repo_pos.bloquear_posiciones, "tras_posiciones"))


class Hilo(threading.Thread):
    def __init__(self, fn):
        super().__init__(daemon=True)
        self.fn, self.r, self.exc = fn, None, None

    def run(self):
        try:
            self.r = self.fn()
        except BaseException as exc:  # noqa: BLE001
            self.exc = exc


def _esperar_bloqueo(pid: int, otro: Hilo) -> dict | None:
    """Sondeo hasta que un backend este bloqueado por `pid` (o el otro hilo termine). 14b-5: la fila solo cuenta
    cuando la espera ya es observable y estable: wait_event_type publicado Y un lock no concedido en pg_locks."""
    with psycopg.connect(h.dsn(), autocommit=True) as c:
        fin = time.monotonic() + ESPERA_S
        while time.monotonic() < fin:
            fila = c.execute(
                "SELECT a.pid, a.wait_event_type, a.wait_event, left(regexp_replace(a.query, '\\s+', ' ', 'g'), 160) "
                "FROM pg_stat_activity a WHERE a.datname = current_database() AND %s = ANY(pg_blocking_pids(a.pid)) "
                "AND a.wait_event_type IS NOT NULL "
                "AND EXISTS (SELECT 1 FROM pg_locks l WHERE l.pid = a.pid AND NOT l.granted)",
                (pid,)).fetchone()
            if fila is not None:
                return {"pid": fila[0], "tipo": fila[1], "evento": fila[2], "sentencia": fila[3]}
            if not otro.is_alive():
                return None
            threading.Event().wait(0.01)
        actividad = c.execute(
            "SELECT pid, state, wait_event_type, wait_event, pg_blocking_pids(pid), "
            "left(regexp_replace(query, '\\s+', ' ', 'g'), 120) FROM pg_stat_activity "
            "WHERE datname = current_database() AND pid <> pg_backend_pid()").fetchall()
        pendientes = c.execute(
            "SELECT pid, locktype, mode, relation::regclass::text, objid FROM pg_locks WHERE NOT granted").fetchall()
    raise AssertionError(f"el segundo ni se bloqueo ni termino en {ESPERA_S} s (primero pid={pid}); "
                         f"actividad={actividad!r}; locks_no_concedidos={pendientes!r}")


def _traza(nombre: str, datos: dict) -> None:
    ruta = os.environ.get("GAPTO_SAUD1_B2_TRAZA")
    if ruta:
        with open(ruta, "a", encoding="utf-8") as f:
            f.write(json.dumps({"caso": nombre, **datos}, ensure_ascii=False, default=str) + "\n")


def serie(arb: Arbitro, primero, segundo, *, punto: str = "precommit", nombre: str = "") -> tuple:
    """Ejecuta `primero` hasta su pausa, luego `segundo` hasta que espere al primero; libera y devuelve
    (resultado1, resultado2, espera). `espera` None = el segundo no necesito esperar."""
    arb.pausa = Pausa(punto)
    h1, h2 = Hilo(primero), Hilo(segundo)
    h1.start()
    if not arb.pausa.dentro.wait(ESPERA_S):
        h1.join(ESPERA_S)
        raise AssertionError(f"el primero no llego a la pausa {punto}: {h1.r!r} {h1.exc!r}")
    h2.start()
    espera = _esperar_bloqueo(arb.pausa.pid, h2)
    arb.pausa.seguir.set()
    h1.join(ESPERA_S)
    h2.join(ESPERA_S)
    assert not h1.is_alive() and not h2.is_alive()
    if h1.exc or h2.exc:
        raise AssertionError(f"excepcion en un hilo: {h1.exc!r} / {h2.exc!r}")
    _traza(nombre, {"punto": punto, "espera": espera, "sqlstates": arb.sqlstates,
                    "r1": _estado(h1.r), "r2": _estado(h2.r)})
    assert not {"40P01", "40001", "55P03"} & set(arb.sqlstates), arb.sqlstates
    return h1.r, h2.r, espera


def _estado(r):
    if hasattr(r, "status_code"):
        try:
            return (r.status_code, r.json().get("codigo"))
        except Exception:  # noqa: BLE001
            return (r.status_code, None)
    return repr(r)


def _cod(r):
    return (r.status_code, r.json().get("codigo"))


# ------------------------------------------------------------------ datos
@pytest.fixture()
def t(monkeypatch):
    owner, actor = h.crear_tenant()
    cta = h.crear_cuenta(owner, [(actor, 100)], tipo="CORRIENTE")
    cli = h.cliente(owner, reloj=x.reloj(RELOJ), saldar_a2=True)
    tania = m.persona(cli, "Tania")
    return owner, actor, cli, cta, tania, Arbitro(monkeypatch)


def _otro_cliente(owner):
    return h.cliente(owner, reloj=x.reloj(RELOJ), saldar_a2=True)


def _gasto(cli, owner, cuenta, tercero, importe: str, fecha: str) -> tuple[uuid.UUID, uuid.UUID]:
    """(entidad del derecho, hecho de origen): gasto pagado por mi y repartido; `tercero` me debe `importe`."""
    c = m.cuerpo(f"{D(importe) * 2:.2f}", pagado_por=m.con_cuenta(cuenta), fecha=fecha, nota="Gasto",
                 reparto=m.repartir(importe, (tercero, importe, "SI")))
    r = m.registrar(cli, c)
    assert r.status_code == 200, r.text
    hecho = uuid.UUID(c["intencion_id"])
    return m.entidad_de_posicion(owner, hecho), _hecho_de(owner, m.entidad_de_posicion(owner, hecho))


def _hecho_de(owner, entidad) -> uuid.UUID:
    return m.uno(owner, "SELECT v.hecho_id FROM gapto.hecho_entidades v JOIN gapto.hechos_financieros f "
                        "ON f.id = v.hecho_id JOIN gapto.tipos_hecho t ON t.id = f.tipo_hecho_id "
                        "WHERE v.entidad_id = %s AND t.codigo = 'GASTO'", (entidad,))[0]


def _saldar(cli, tercero, cuenta, importe, elegidas, *, intencion_id=None, fecha="2026-10-15"):
    c = {"intencion_id": str(intencion_id or uuid.uuid4()), "modo": "MANUAL", "importe": importe,
         "cuenta_id": str(cuenta), "fecha": fecha, "posiciones_elegidas": [str(e) for e in elegidas]}
    return cli.post(f"/v1/terceros/{tercero}/saldar", json=c, headers=h.AUTH)


def _saldo(owner, entidad) -> D:
    return m.uno(owner, "SELECT p.saldo_apertura + coalesce(sum(e.importe_delta), 0) FROM "
                        "gapto.derechos_obligaciones_financieras p LEFT JOIN gapto.hecho_entidades v "
                        "ON v.entidad_id = p.entidad_id AND v.efecto_id IS NOT NULL LEFT JOIN gapto.hecho_efectos e "
                        "ON e.id = v.efecto_id WHERE p.entidad_id = %s GROUP BY p.saldo_apertura", (entidad,))[0]


def _estado_pos(owner, entidad) -> str:
    return m.uno(owner, "SELECT estado FROM gapto.derechos_obligaciones_financieras WHERE entidad_id = %s",
                 (entidad,))[0]


def _motivos(r) -> dict:
    return {p["entidad_id"]: p["motivo"] for p in r.json()["detalle"]["posiciones"]}


def _movimientos(owner) -> int:
    return m.uno(owner, "SELECT count(*) FROM gapto.movimientos_tesoreria WHERE descripcion = 'Saldar'")[0]


# ------------------------------------------------------------------ 1 · Saldar || Saldar con conjuntos solapados
@pytest.mark.parametrize("orden", ["S1_primero", "S2_primero"])
def test_saldar_frente_a_saldar_solapado(t, orden):
    owner, _, cli, cta, tania, arb = t
    a, _ = _gasto(cli, owner, cta, tania, "10.00", "2026-10-03")
    b, _ = _gasto(cli, owner, cta, tania, "10.00", "2026-10-04")
    c, _ = _gasto(cli, owner, cta, tania, "10.00", "2026-10-05")
    cli2 = _otro_cliente(owner)
    s1 = lambda: _saldar(cli, tania, cta, "20.00", [a, b])          # noqa: E731  cierra a y b
    s2 = lambda: _saldar(cli2, tania, cta, "15.00", [b, c])         # noqa: E731  cierra b, c a 5
    primero, segundo = (s1, s2) if orden == "S1_primero" else (s2, s1)
    r1, r2, espera = serie(arb, primero, segundo, nombre=f"saldar_saldar[{orden}]")
    assert espera is not None and espera["evento"] == "advisory", espera   # serializa la raiz INVERSIONES
    assert r1.status_code == 200, r1.text
    assert _cod(r2) == (409, "POSICION_NO_ELEGIBLE") and _motivos(r2) == {str(b): "CERRADA"}, r2.text
    if orden == "S1_primero":
        assert (_saldo(owner, a), _saldo(owner, b), _saldo(owner, c)) == (D("0"), D("0"), D("10"))
    else:
        assert (_saldo(owner, a), _saldo(owner, b), _saldo(owner, c)) == (D("10"), D("0"), D("5"))
    assert _movimientos(owner) == 1


# ------------------------------------------------------------------ 2 · reintentos concurrentes de la misma intencion
@pytest.mark.parametrize("orden", ["A_primero", "B_primero"])
def test_reintento_concurrente_misma_intencion_misma_huella(t, orden):
    owner, _, cli, cta, tania, arb = t
    a, _ = _gasto(cli, owner, cta, tania, "10.00", "2026-10-03")
    intencion = uuid.uuid4()
    cli2 = _otro_cliente(owner)
    ra = lambda: _saldar(cli, tania, cta, "4.00", [a], intencion_id=intencion)    # noqa: E731
    rb = lambda: _saldar(cli2, tania, cta, "4.00", [a], intencion_id=intencion)   # noqa: E731
    r1, r2, espera = serie(arb, *((ra, rb) if orden == "A_primero" else (rb, ra)), nombre=f"reintento[{orden}]")
    assert espera is not None and espera["evento"] == "advisory", espera
    assert r1.status_code == 200 and r1.json()["idempotente"] is False, r1.text
    assert r2.status_code == 200 and r2.json()["idempotente"] is True, r2.text
    # R-A2-07c: el replay devuelve el resultado ORIGINAL. Hoy ROJA por defecto de producto (STOP S-B2-01: el replay
    # rehace las cobradas con saldo_restante None y cerrada False); sin xfail ni aserto degradado (13k).
    assert r1.json()["movimiento_id"] == r2.json()["movimiento_id"] and r1.json()["cobradas"] == r2.json()["cobradas"]
    assert _saldo(owner, a) == D("6") and _movimientos(owner) == 1


@pytest.mark.parametrize("orden", ["cuatro_primero", "cinco_primero"])
def test_reintento_concurrente_misma_intencion_otra_huella(t, orden):
    owner, _, cli, cta, tania, arb = t
    a, _ = _gasto(cli, owner, cta, tania, "10.00", "2026-10-03")
    intencion = uuid.uuid4()
    cli2 = _otro_cliente(owner)
    r4 = lambda: _saldar(cli, tania, cta, "4.00", [a], intencion_id=intencion)    # noqa: E731
    r5 = lambda: _saldar(cli2, tania, cta, "5.00", [a], intencion_id=intencion)   # noqa: E731
    r1, r2, espera = serie(arb, *((r4, r5) if orden == "cuatro_primero" else (r5, r4)), nombre=f"huella[{orden}]")
    assert espera is not None and espera["evento"] == "advisory", espera
    assert r1.status_code == 200 and r1.json()["idempotente"] is False, r1.text
    assert _cod(r2) == (409, "IDENTIDAD_REUTILIZADA_CON_OTRA_INTENCION"), r2.text
    assert _saldo(owner, a) == (D("6") if orden == "cuatro_primero" else D("5")) and _movimientos(owner) == 1


# ------------------------------------------------------------------ 3 · capacidad y cierre de la cuenta
def _cambiar_capacidad(cli, owner, cuenta, accion):
    version = m.uno(owner, "SELECT row_version FROM gapto.cuentas WHERE id = %s", (cuenta,))[0]
    return cli.post(f"/v1/cuentas/{cuenta}/capacidades/RECIBIR_INGRESO/{accion}", json={"row_version": version},
                    headers=h.AUTH)


def _tiene_ingreso(owner, cuenta) -> bool:
    return m.uno(owner, "SELECT count(*) FROM gapto.cuenta_capacidades WHERE cuenta_id = %s "
                        "AND capacidad_codigo = 'RECIBIR_INGRESO'", (cuenta,))[0] == 1


@pytest.mark.parametrize("accion, orden", [("desactivar", "saldar_primero"), ("desactivar", "capacidad_primero"),
                                           ("activar", "saldar_primero"), ("activar", "capacidad_primero")])
def test_saldar_frente_al_cambio_de_capacidad(t, accion, orden):
    owner, yo, cli, cta, tania, arb = t
    a, _ = _gasto(cli, owner, cta, tania, "10.00", "2026-10-03")
    destino = cta if accion == "desactivar" else h.crear_cuenta(owner, [(yo, 100)], capacidades=("PAGAR_GASTO",))
    cli2 = _otro_cliente(owner)
    sal = lambda: _saldar(cli, tania, destino, "10.00", [a])            # noqa: E731
    cap = lambda: _cambiar_capacidad(cli2, owner, destino, accion)       # noqa: E731
    saldar_primero = orden == "saldar_primero"
    r1, r2, espera = serie(arb, *((sal, cap) if saldar_primero else (cap, sal)), nombre=f"capacidad[{accion},{orden}]")
    rs, rc = (r1, r2) if saldar_primero else (r2, r1)
    assert espera is not None and espera["tipo"] == "Lock" and "cuentas" in espera["sentencia"], espera
    assert rc.status_code == 200 and rc.json()["idempotente"] is False, rc.text
    saldar_con_capacidad = (accion == "desactivar") == saldar_primero
    if saldar_con_capacidad:
        assert rs.status_code == 200, rs.text
        assert _saldo(owner, a) == D("0")
    else:
        assert _cod(rs) == (409, "CUENTA_SIN_CAPACIDAD"), rs.text
        assert _saldo(owner, a) == D("10") and _movimientos(owner) == 0
    assert _tiene_ingreso(owner, destino) is (accion == "activar")


def _cerrar_cuenta_en_tx(owner, cuenta, fecha, arb_pausa_holder):
    """Emula el cierre de la cuenta (no hay writer de producto): UPDATE de fecha_cierre en su propia transaccion,
    con la misma pausa de un disparo que los writers (antes del COMMIT)."""
    class _S:
        def __init__(self, cur):
            self.cur = cur

        def uno(self, sql, params=()):
            self.cur.execute(sql, params)
            return self.cur.fetchone()

    with psycopg.connect(h.dsn()) as c:
        with c.transaction():
            cur = c.cursor()
            cur.execute("SET LOCAL ROLE gapto_owner")
            cur.execute("SELECT set_config('gapto.owner_user_id', %s, true)", (str(owner),))
            # ck_cuentas__cierre_deshabilita: una cuenta cerrada queda deshabilitada
            cur.execute("UPDATE gapto.cuentas SET fecha_cierre = %s, enabled = false WHERE id = %s", (fecha, cuenta))
            p = arb_pausa_holder.pausa
            if p is not None and not p.disparada:
                p.llegar(_S(cur))
    return "cerrada"


@pytest.mark.parametrize("orden", ["saldar_primero", "cierre_primero"])
def test_saldar_frente_al_cierre_de_la_cuenta(t, orden):
    owner, _, cli, cta, tania, arb = t
    a, _ = _gasto(cli, owner, cta, tania, "10.00", "2026-10-03")
    sal = lambda: _saldar(cli, tania, cta, "10.00", [a])                               # noqa: E731
    cierre = lambda: _cerrar_cuenta_en_tx(owner, cta, "2026-10-16" if orden == "saldar_primero" else "2026-10-10",
                                          arb)                                           # noqa: E731
    r1, r2, espera = serie(arb, *((sal, cierre) if orden == "saldar_primero" else (cierre, sal)),
                           nombre=f"cierre[{orden}]")
    assert espera is not None and espera["tipo"] == "Lock", espera
    if orden == "saldar_primero":
        assert r1.status_code == 200 and r2 == "cerrada", r1.text
        assert _saldo(owner, a) == D("0")
    else:
        assert r1 == "cerrada" and "cuentas" in espera["sentencia"], espera
        assert _cod(r2) == (422, "CUENTA_DESCONOCIDA"), r2.text
        assert _saldo(owner, a) == D("10") and _movimientos(owner) == 0


# ------------------------------------------------------------------ 4 · writers de posiciones con la raiz INVERSIONES
def _rival_con_raiz(rival, cli_b, owner, yo, cta, tania, a, hecho):
    if rival == "cobro_unitario":
        return lambda: m.cobro(cli_b, a, cta, "10.00")[1]
    if rival == "perdon":
        return lambda: m.perdon(cli_b, a, "10.00")[1]
    if rival == "op21_corregir_reparto":
        def op21():
            return m.corregir(cli_b, hecho, m.version(owner, hecho),
                              {m.atribucion_de(owner, hecho, m.actor_de(owner, tania)): "8.00",
                               m.atribucion_de(owner, hecho, yo): "12.00"})
        return op21
    c = m.cuerpo("30.00", pagado_por=m.con_cuenta(cta), fecha="2026-10-05", nota="Otra",
                 reparto=m.repartir("15.00", (tania, "15.00", "SI")))
    return lambda: m.registrar(cli_b, c)


# Oraculo ESTRICTO por (rival, orden): (codigo esperado del rival, codigo esperado de Saldar, saldo final de a).
ESPERADO_CON_RAIZ = {
    ("cobro_unitario", "saldar_primero"): ((409, "POSICION_CERRADA"), (200, None), D("0")),
    ("cobro_unitario", "rival_primero"): ((200, None), (409, "POSICION_NO_ELEGIBLE"), D("0")),
    ("perdon", "saldar_primero"): ((409, "POSICION_CERRADA"), (200, None), D("0")),
    ("perdon", "rival_primero"): ((200, None), (409, "POSICION_NO_ELEGIBLE"), D("0")),
    # Saldar ya cobro 10: bajar la parte de Tania a 8 dejaria la posicion por debajo de lo cobrado.
    ("op21_corregir_reparto", "saldar_primero"): ((409, "INTEGRIDAD_POSICION_VIOLADA"), (200, None), D("0")),
    ("op21_corregir_reparto", "rival_primero"): ((200, None), (409, "IMPORTE_SUPERA_LO_ELEGIDO"), D("8")),
    ("alta_de_posicion", "saldar_primero"): ((200, None), (200, None), D("0")),
    ("alta_de_posicion", "rival_primero"): ((200, None), (200, None), D("0")),
}


def _codigo(r):
    return (r.status_code, None) if r.status_code == 200 else _cod(r)


@pytest.mark.parametrize("rival, orden", list(ESPERADO_CON_RAIZ))
def test_saldar_frente_a_writers_con_raiz(t, rival, orden):
    owner, yo, cli, cta, tania, arb = t
    a, hecho = _gasto(cli, owner, cta, tania, "10.00", "2026-10-03")
    cli_b = h.cliente(owner, reloj=x.reloj(RELOJ))
    fr = _rival_con_raiz(rival, cli_b, owner, yo, cta, tania, a, hecho)
    sal = lambda: _saldar(cli, tania, cta, "10.00", [a])     # noqa: E731
    saldar_primero = orden == "saldar_primero"
    r1, r2, espera = serie(arb, *((sal, fr) if saldar_primero else (fr, sal)), nombre=f"con_raiz[{rival},{orden}]")
    rs, rr = (r1, r2) if saldar_primero else (r2, r1)
    assert espera is not None and espera["evento"] == "advisory", espera   # INVERSIONES serializa a los dos
    esperado_r, esperado_s, saldo = ESPERADO_CON_RAIZ[(rival, orden)]
    assert _codigo(rr) == esperado_r, rr.text
    assert _codigo(rs) == esperado_s, rs.text
    assert _saldo(owner, a) == saldo


# ------------------------------------------------------------------ 5 · writers de posiciones SIN la raiz
def _rival_sin_raiz(rival, cli_b, owner, cta, cta2, hecho):
    if rival == "op21_corregir_categoria":
        cat = x.categoria(owner, f"Cat {uuid.uuid4().hex[:6]}", "GASTO")

        def op21c():
            return cli_b.post(f"/v1/hechos/{hecho}/corregir-categoria", headers=h.AUTH, json={
                "intencion_id": str(uuid.uuid4()), "row_version": m.version(owner, hecho), "categoria_id": str(cat)})
        return op21c

    def op21p():
        mov = m.uno(owner, "SELECT c.movimiento_tesoreria_id, t.row_version FROM gapto.hecho_movimientos_tesoreria c "
                           "JOIN gapto.movimientos_tesoreria t ON t.id = c.movimiento_tesoreria_id "
                           "WHERE c.hecho_id = %s", (hecho,))
        return cli_b.post(f"/v1/hechos/{hecho}/corregir-pago", headers=h.AUTH, json={
            "intencion_id": str(uuid.uuid4()), "row_version": m.version(owner, hecho),
            "movimiento_row_version": mov[1], "error_de_registro": True, "motivo": "Cuenta mal elegida",
            "cuenta_id": str(cta2)})
    return op21p


ESPERADO_SIN_RAIZ = {
    # «corregir categoria» solo admite hechos importados de V3: sobre el origen de una posicion de Saldar rechaza ANTES
    # de bloquear nada (sin espera en ningun sentido). Se deja como prueba de que no es alcanzable.
    ("op21_corregir_categoria", "saldar_primero"): (409, "CATEGORIA_V3_NO_CORREGIBLE"),
    ("op21_corregir_categoria", "rival_primero"): (409, "CATEGORIA_V3_NO_CORREGIBLE"),
    # OP-21P sin importe (cambia la cuenta de pago a la cuenta de Saldar): C -> H -> P sin INVERSIONES. Un gasto
    # repartido no se corrige por OP-21P (CORRECCION_AGREGADA_REQUERIDA, motivo TIPO_NO_SOPORTADO; edicion.py:20-21,
    # «Corregir reparto» es la via): el rechazo llega DESPUES de tomar C, H y P, con el mismo resultado en los tres
    # interleavings. Como el rechazo es una excepcion del motor, el rival no llega a una pausa `precommit`: el sentido
    # «rival primero» se prueba deteniendolo tras sus hechos y tras sus posiciones (los dos puntos en los que retiene
    # la cuenta y el hecho que Saldar necesita: interleaving del riesgo R-L1).
    ("op21p_corregir_pago", "saldar_primero"): (409, "CORRECCION_AGREGADA_REQUERIDA"),
    ("op21p_corregir_pago", "rival_tras_hechos"): (409, "CORRECCION_AGREGADA_REQUERIDA"),
    ("op21p_corregir_pago", "rival_tras_posiciones"): (409, "CORRECCION_AGREGADA_REQUERIDA"),
}


@pytest.mark.parametrize("rival, orden", list(ESPERADO_SIN_RAIZ))
def test_saldar_frente_a_writers_sin_raiz(t, rival, orden):
    """El rival bloquea hechos y posiciones SIN INVERSIONES. Con `rival_tras_hechos` se detiene a mitad de su
    adquisicion (tras sus hechos, antes de sus posiciones): Saldar, que ya tiene INVERSIONES y la cuenta, espera al
    hecho; si el rival pidiera despues la cuenta habria ciclo (40P01). Oraculo: ningun 40P01 y codigos exactos."""
    owner, yo, cli, cta, tania, arb = t
    cta2 = h.crear_cuenta(owner, [(yo, 100)], tipo="CORRIENTE")
    a, hecho = _gasto(cli, owner, cta, tania, "10.00", "2026-10-03")
    cli_b = h.cliente(owner, reloj=x.reloj(RELOJ))
    fr = _rival_sin_raiz(rival, cli_b, owner, cta, cta2, hecho)
    sal = lambda: _saldar(cli, tania, cta2, "10.00", [a])    # noqa: E731  misma cuenta que pide el OP-21P
    saldar_primero = orden == "saldar_primero"
    punto = {"rival_tras_hechos": "tras_hechos", "rival_tras_posiciones": "tras_posiciones"}.get(orden, "precommit")
    r1, r2, espera = serie(arb, *((sal, fr) if saldar_primero else (fr, sal)), punto=punto,
                           nombre=f"sin_raiz[{rival},{orden}]")
    rs, rr = (r1, r2) if saldar_primero else (r2, r1)
    assert _codigo(rr) == ESPERADO_SIN_RAIZ[(rival, orden)], rr.text
    if rival == "op21_corregir_categoria":
        assert espera is None, espera
    else:   # los dos piden la cuenta de Saldar antes que hechos y posiciones: serializa la fila de la cuenta
        assert espera is not None and espera["tipo"] == "Lock" and "cuentas" in espera["sentencia"], espera
    assert rs.status_code == 200, rs.text
    assert _saldo(owner, a) == D("0")
    _traza(f"sin_raiz_espera[{rival},{orden}]", {"espera": espera})


@pytest.mark.parametrize("orden", ["saldar_primero", "reabrir_primero", "reabrir_tras_posiciones"])
def test_saldar_frente_a_reabrir_posicion(t, orden):
    """Reabrir (servicio; sin ruta HTTP) bloquea la posicion SIN INVERSIONES. b esta CERRADA (perdon total)."""
    from app.core.contexto import ContextoOperacion
    from app.core.unidad_trabajo import UnidadDeTrabajo
    from app.services.posiciones_service import PosicionesService
    from contextlib import contextmanager

    owner, _, cli, cta, tania, arb = t
    a, _ = _gasto(cli, owner, cta, tania, "10.00", "2026-10-03")
    b, _ = _gasto(cli, owner, cta, tania, "10.00", "2026-10-04")
    assert m.perdon(cli, b, "10.00")[1].status_code == 200
    assert _estado_pos(owner, b) == "CERRADA"

    @contextmanager
    def proveedor():
        with psycopg.connect(h.dsn()) as c:
            yield c

    servicio = PosicionesService(UnidadDeTrabajo(proveedor, rol_runtime="gapto_runtime"))

    def reabrir():
        version = m.uno(owner, "SELECT row_version FROM gapto.entidades WHERE id = %s", (b,))[0]
        return servicio.reabrir_posicion(ContextoOperacion.de_usuario(owner, request_id=uuid.uuid4()),
                                         entidad_id=b, entidad_row_version_esperada=version, motivo="Prueba S-AUD-1")

    sal = lambda: _saldar(cli, tania, cta, "15.00", [a, b])    # noqa: E731
    saldar_primero = orden == "saldar_primero"
    punto = "tras_posiciones" if orden == "reabrir_tras_posiciones" else "precommit"
    r1, r2, espera = serie(arb, *((sal, reabrir) if saldar_primero else (reabrir, sal)), punto=punto,
                           nombre=f"reabrir[{orden}]")
    rs = r1 if saldar_primero else r2
    assert espera is not None and espera["tipo"] == "Lock", espera
    assert _cod(rs) == (409, "POSICION_NO_ELEGIBLE"), rs.text
    # Saldar primero: b sigue CERRADA bajo su relectura; reabrir despues: b ACTIVA con saldo 0 -> SALDO_CERO
    assert _motivos(rs) == {str(b): "CERRADA" if saldar_primero else "SALDO_CERO"}, rs.text
    assert _estado_pos(owner, b) == "ACTIVA" and _saldo(owner, a) == D("10") and _movimientos(owner) == 0
