# ============================================================
# GAPTO MOBILE 2027
# Fichero: test_391_f06_saud1_b3_we13_reintento.py
# Ruta: tests/api/test_391_f06_saud1_b3_we13_reintento.py
# Descripcion: S-AUD-1 fase 1 · B3 · H-09a (Paso 0 B3-0912L-A3-19/21, B3-AJC32-04). Bateria REAL de W-E13 que
#   discrimina el MECANISMO del reintento (dictamen 32 P3 y AJ-C32-04; mandato 0912L A3 punto 4; contrato tanda A
#   v0.2.2 §A3.3 W-E13 y delta de la consulta 8, AJ-TAD2-03): el reintento tiene que ser ROLLBACK de la UdT completa
#   y una transaccion NUEVA, con la misma identidad de intencion. No basta con que el segundo intento termine bien.
#   Escenario real, sin estado inyectado: por HTTP como gapto_runtime con RLS; el cambio concurrente del calendario lo
#   CONFIRMA (COMMIT) otra conexion real (gapto_owner con la GUC) justo antes de la relectura bajo el lock de la
#   financiacion; una segunda sesion OBSERVADORA (superusuario del cluster desechable, solo lectura de catalogos:
#   pg_stat_activity y pg_locks) fotografia la transaccion del writer en cada lectura del conjunto objetivo.
#   Sincronizacion determinista: el espia de `_cuotas` ejecuta la inyeccion y la observacion en el mismo hilo del
#   writer, en puntos fijos (lectura k del conjunto objetivo); sin hilos ni esperas.
#   Discriminante: la transaccion que vio el cambio (xid X, ya asignado por los FOR SHARE del primer intento) debe
#   haber TERMINADO antes de la siguiente lectura (ningun lock `transactionid` de X en pg_locks, backend_xid distinto
#   y xid interno distinto). Con el SAVEPOINT de a0fa1d0 (cuenta_cargo.py:153-161) X sigue viva, con el 0P tomado
#   y el mismo xact_start: la prueba FALLA por el mecanismo (excepcion MecanismoNoEsRollbackCompleto), despues de
#   haber comprobado la conducta (exito, rechazo, atomicidad, auditoria, identidad y efectos), que pasa igual.
#   Contraprueba (verde): la misma observacion con una implementacion de REFERENCIA del contrato, solo en el test
#   (el reintento se convierte en un 40001 que la UnidadDeTrabajo trata con ROLLBACK completo y transaccion nueva),
#   demuestra que el discriminante pasa con el mecanismo exigido y no depende del pid ni del numero de conexiones.
#   Supuesto declarado: dos lecturas del conjunto objetivo por intento (lectura + relectura bajo el lock), como
#   prescribe el contrato, y una tercera de elegibilidad bajo el lock de las previsiones al escribir. Si la fase 2 cambia esa estructura, se ajusta el indice de las lecturas, no el oraculo.
#   No corrige W-E13 (fase 2). No toca O-E4-01. Datos sinteticos.
# Version: 0.1.0 (F06 S-AUD-1 fase 1 · B3 · H-09a; decision 13j-2; solo pruebas)
# ============================================================
from __future__ import annotations

import json
import uuid
from dataclasses import dataclass

import psycopg
import pytest

import vs01_api_helpers as h
from test_293_f06_01h_pago_cuota import LabPago

DESDE = 300
ULTIMA = 360
MOTIVO_E13 = "F06-06 W-E13 cuenta de cargo desde la cuota N"


class MecanismoNoEsRollbackCompleto(AssertionError):
    """El reintento de W-E13 conserva la transaccion del primer intento (SAVEPOINT), no ROLLBACK + transaccion nueva."""


@pytest.fixture()
def lab():
    return LabPago()


# ------------------------------------------------------------------ observacion y cambio concurrente real
@dataclass
class Foto:
    lectura: int
    pid: int
    xid_interno: str | None
    inicio_interno: object
    backend_xid: str | None
    xact_start: object
    xids_con_lock: frozenset
    xids_vivas: frozenset
    advisory: int


def _observar(obs: psycopg.Connection, sesion) -> Foto:
    """Foto de la transaccion del writer: desde dentro (su propia conexion, solo lectura) y desde la observadora."""
    pid = sesion.conexion.info.backend_pid
    with sesion.conexion.cursor() as cur:
        cur.execute("SELECT pg_current_xact_id_if_assigned()::text, now()")
        xid_int, inicio_int = cur.fetchone()
    fila = obs.execute("SELECT backend_xid::text, xact_start FROM pg_stat_activity WHERE pid = %s", (pid,)).fetchone()
    xids = frozenset(r[0] for r in obs.execute(
        "SELECT transactionid::text FROM pg_locks WHERE locktype = 'transactionid' AND granted AND pid = %s",
        (pid,)).fetchall())
    vivas = frozenset(r[0] for r in obs.execute(
        "SELECT transactionid::text FROM pg_locks WHERE locktype = 'transactionid' AND granted").fetchall())
    adv = obs.execute("SELECT count(*) FROM pg_locks WHERE locktype = 'advisory' AND granted AND pid = %s",
                      (pid,)).fetchone()[0]
    return Foto(0, pid, xid_int, inicio_int, fila[0], fila[1], xids, vivas, adv)


def _cambiar_cuenta_confirmado(owner, prevision_id: uuid.UUID, cuenta: uuid.UUID) -> None:
    """Cambio REAL del calendario por otra conexion, confirmado (COMMIT). lock_timeout: si quedara bloqueado por el
    writer (mismo hilo), falla en vez de colgar la prueba."""
    with psycopg.connect(h.dsn()) as c, c.transaction():
        c.execute("SET LOCAL lock_timeout = '5s'")
        c.execute("SET LOCAL ROLE gapto_owner")
        c.execute("SELECT set_config('gapto.owner_user_id', %s, true)", (str(owner),))
        n = c.execute("UPDATE gapto.previsiones SET cuenta_salida_esperada_id = %s, row_version = row_version + 1, "
                      "updated_at = now() WHERE id = %s", (cuenta, prevision_id)).rowcount
        assert n == 1, "la prevision objetivo no existe"


def _instrumentar(monkeypatch, obs, inyecciones: dict, fotos: list[Foto]):
    """Espia de cc._cuotas: en la lectura k fotografia la transaccion del writer y, si procede, confirma ANTES de
    leer un cambio real del calendario (inyecciones[k]). Todo en el hilo del writer: determinista."""
    from app.patrimonio import cuenta_cargo as cc
    real = cc._cuotas

    def espia(sesion, fid, n):
        foto = _observar(obs, sesion)
        foto.lectura = len(fotos) + 1
        fotos.append(foto)
        if foto.lectura in inyecciones:
            inyecciones[foto.lectura]()
        return real(sesion, fid, n)

    monkeypatch.setattr(cc, "_cuotas", espia)


def _prevision(lab, numero: int) -> uuid.UUID:
    return lab.sql("SELECT prevision_id FROM gapto.financiacion_cuotas WHERE financiacion_entidad_id = %s "
                   "AND numero_cuota = %s", (lab.f, numero))[0][0]


def _cuentas(lab) -> dict[int, uuid.UUID]:
    return dict(lab.sql("SELECT q.numero_cuota, p.cuenta_salida_esperada_id FROM gapto.financiacion_cuotas q "
                        "JOIN gapto.previsiones p ON p.id = q.prevision_id WHERE q.financiacion_entidad_id = %s",
                        (lab.f,)))


def _version(lab) -> int:
    return lab.sql("SELECT row_version FROM gapto.entidades WHERE id = %s", (lab.f,))[0][0]


def _auditorias(lab, intencion: uuid.UUID) -> list[tuple]:
    return lab.sql("SELECT tabla, registro_id, motivo, datos_antes::text, datos_despues::text FROM gapto.auditoria "
                   "WHERE request_id = %s ORDER BY created_at, id", (intencion,))


def _e13(lab, intencion: uuid.UUID, version: int, cuenta: uuid.UUID):
    cuerpo = {"intencion_id": str(intencion), "row_version": version, "desde_cuota": DESDE, "cuenta_id": str(cuenta)}
    return lab.cli.post(f"/v1/financiaciones/{lab.f}/cuenta-cargo", json=cuerpo, headers=h.AUTH)


def _exigir_rollback_completo(fotos: list[Foto], lectura_con_cambio: int) -> None:
    """Discriminante del mecanismo (dictamen 32 P3). La transaccion que leyo el calendario cambiado tiene que haber
    terminado (ROLLBACK) antes de la siguiente lectura, que ocurre ya en una transaccion NUEVA."""
    vio = fotos[lectura_con_cambio - 1]
    assert vio.backend_xid is not None and vio.xid_interno is not None, (
        "precondicion: el primer intento ya tiene xid (FOR SHARE de las cuentas) al releer", vio)
    assert vio.backend_xid in vio.xids_con_lock and vio.advisory >= 1, ("precondicion: xid y 0P visibles", vio)
    siguientes = fotos[lectura_con_cambio:]
    assert siguientes, "no hubo reintento"
    for f in siguientes:
        problemas = []
        if f.xid_interno == vio.xid_interno:
            problemas.append(f"xid interno igual ({f.xid_interno})")
        if f.backend_xid == vio.backend_xid:
            problemas.append(f"backend_xid igual ({f.backend_xid})")
        if f.pid == vio.pid and f.xact_start == vio.xact_start:
            problemas.append(f"mismo xact_start ({f.xact_start})")
        if f.inicio_interno == vio.inicio_interno:
            problemas.append(f"mismo now() de transaccion ({f.inicio_interno})")
        if vio.backend_xid in f.xids_vivas:
            problemas.append(f"la transaccion {vio.backend_xid} del primer intento sigue viva (pg_locks)")
        if problemas:
            raise MecanismoNoEsRollbackCompleto(
                f"lectura {f.lectura} del reintento en la MISMA transaccion que la lectura {vio.lectura} que vio el "
                f"cambio: {'; '.join(problemas)}. El contrato exige ROLLBACK de la UdT y transaccion nueva "
                f"(AJ-TAD2-03, AJ-C32-04); hoy el reintento es un SAVEPOINT (cuenta_cargo.py:153-161)")


@pytest.fixture()
def obs():
    with psycopg.connect(h.dsn(), autocommit=True) as c:
        yield c


# ================================================================== cuenta nueva que aparece -> reintento con exito
def _escenario_exito(lab, monkeypatch, obs):
    nueva = h.crear_cuenta(lab.owner, [(lab.actor, 100)], capacidades=("PAGAR_GASTO",))
    aparece = h.crear_cuenta(lab.owner, [(lab.actor, 100)], capacidades=("PAGAR_GASTO",))
    p305 = _prevision(lab, 305)
    v0, antes = _version(lab), _cuentas(lab)
    assert set(antes.values()) == {lab.cd}
    fotos: list[Foto] = []
    _instrumentar(monkeypatch, obs, {2: lambda: _cambiar_cuenta_confirmado(lab.owner, p305, aparece)}, fotos)
    i = uuid.uuid4()
    r = _e13(lab, i, v0, nueva)
    return nueva, aparece, v0, antes, fotos, i, r


def _conducta_exito(lab, nueva, aparece, v0, antes, fotos, i, r) -> None:
    assert r.status_code == 200, r.text
    j = r.json()
    assert j["actualizadas"] == list(range(DESDE, ULTIMA + 1)) and j["no_cambiadas"] == []
    assert j["idempotente"] is False and j["row_version"] == v0 + 1
    assert len(fotos) == 5, f"lecturas del conjunto objetivo: {len(fotos)} (2 por intento x 2 + elegibilidad)"
    despues = _cuentas(lab)                                                         # efectos financieros
    assert all(despues[n] == nueva for n in range(DESDE, ULTIMA + 1))
    assert all(despues[n] == antes[n] for n in range(1, DESDE))
    assert _version(lab) == v0 + 1                                                  # una sola escritura
    aud = _auditorias(lab, i)                                                       # auditoria e identidad
    assert [(a[0], a[1], a[2]) for a in aud] == [("entidades", lab.f, MOTIVO_E13)], aud
    datos_antes, datos_despues = json.loads(aud[0][3]), json.loads(aud[0][4])
    assert datos_antes["cuentas"][str(_prevision(lab, 305))] == str(aparece)      # releido tras el cambio
    assert datos_despues["intencion"] == {"operacion": "FINANCIACION_CUENTA_CARGO_DESDE_CUOTA", "contenido": {
        "row_version_esperada": v0, "desde_cuota": DESDE, "cuenta_id": str(nueva)}}
    rep = _e13(lab, i, v0, nueva)                                                   # misma identidad: replay
    assert rep.status_code == 200 and rep.json()["idempotente"] is True, rep.text
    assert len(_auditorias(lab, i)) == 1 and _version(lab) == v0 + 1


def test_h09a_cuenta_nueva_que_aparece_reintento_con_exito_en_transaccion_nueva(lab, monkeypatch, obs):
    """ROJA sobre a0fa1d0 POR EL MECANISMO: la conducta pasa; el reintento ocurre en la misma transaccion."""
    nueva, aparece, v0, antes, fotos, i, r = _escenario_exito(lab, monkeypatch, obs)
    _conducta_exito(lab, nueva, aparece, v0, antes, fotos, i, r)
    _exigir_rollback_completo(fotos, lectura_con_cambio=2)


# ================================================================== segundo cambio -> CALENDARIO_CAMBIO_CONCURRENTE
def test_h09a_segundo_cambio_se_rechaza_sin_efectos_y_en_transaccion_nueva(lab, monkeypatch, obs):
    """ROJA sobre a0fa1d0 POR EL MECANISMO: el rechazo y la atomicidad pasan; el reintento es la misma transaccion."""
    nueva = h.crear_cuenta(lab.owner, [(lab.actor, 100)], capacidades=("PAGAR_GASTO",))
    c2 = h.crear_cuenta(lab.owner, [(lab.actor, 100)], capacidades=("PAGAR_GASTO",))
    c3 = h.crear_cuenta(lab.owner, [(lab.actor, 100)], capacidades=("PAGAR_GASTO",))
    p305, p306 = _prevision(lab, 305), _prevision(lab, 306)
    v0, antes = _version(lab), _cuentas(lab)
    fotos: list[Foto] = []
    _instrumentar(monkeypatch, obs, {2: lambda: _cambiar_cuenta_confirmado(lab.owner, p305, c2),
                                     4: lambda: _cambiar_cuenta_confirmado(lab.owner, p306, c3)}, fotos)
    i = uuid.uuid4()
    r = _e13(lab, i, v0, nueva)
    assert (r.status_code, r.json()["codigo"]) == (409, "CALENDARIO_CAMBIO_CONCURRENTE"), r.text
    assert len(fotos) == 4
    esperado = {**antes, 305: c2, 306: c3}                                           # solo los cambios ajenos
    assert _cuentas(lab) == esperado and nueva not in _cuentas(lab).values()        # ningun efecto parcial
    assert _version(lab) == v0 and _auditorias(lab, i) == []
    _exigir_rollback_completo(fotos, lectura_con_cambio=2)


# ================================================================== contraprueba del discriminante
class _ReintentoUdT(Exception):
    """Referencia del contrato SOLO en el test: la condicion reintentable sale de la operacion como 40001 y la
    UnidadDeTrabajo hace ROLLBACK de la transaccion completa y reejecuta en una transaccion nueva (D-171)."""
    sqlstate = "40001"


def test_h09a_contraprueba_con_rollback_completo_el_discriminante_pasa(lab, monkeypatch, obs):
    """VERDE: con el mecanismo exigido (ROLLBACK de la UdT + transaccion nueva) la misma conducta y el mismo
    discriminante pasan. Demuestra que la prueba roja falla por el SAVEPOINT y no por la observacion."""
    from app.patrimonio import cuenta_cargo as cc
    real_bloqueo = cc._bloqueo

    def bloqueo_referencia(sesion, fid, n, nueva):
        try:
            return real_bloqueo(sesion, fid, n, nueva)
        except cc._CambioConcurrente:
            if sesion.intento == 1:
                raise _ReintentoUdT() from None
            raise

    monkeypatch.setattr(cc, "_bloqueo", bloqueo_referencia)
    nueva, aparece, v0, antes, fotos, i, r = _escenario_exito(lab, monkeypatch, obs)
    _conducta_exito(lab, nueva, aparece, v0, antes, fotos, i, r)
    _exigir_rollback_completo(fotos, lectura_con_cambio=2)
