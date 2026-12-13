# ============================================================
# GAPTO MOBILE 2027
# Fichero: test_396_f06_saud1_b3_we13_mecanismo.py
# Ruta: tests/api/test_396_f06_saud1_b3_we13_mecanismo.py
# Descripcion: S-AUD-1 fase 1 ampliada · B3 · W-E13 (AJ-C33-10; dictamen 33 STOP-11; mandato S-AUD-1 consolidado v1.0
#   Fase 1 B3). Amplia test_391 (que discrimina transaccion nueva frente a SAVEPOINT por xid, xact_start, now() y
#   pg_locks) con los tres aspectos del mecanismo que test_391 no fija:
#   (1) LIBERACION Y NUEVA ADQUISICION DEL 0P. Entre el primer intento (que vio el cambio) y el reintento, una
#       SEGUNDA SESION tiene que poder tomar el advisory 0P de la intencion (pg_try_advisory_xact_lock en su propia
#       transaccion, que confirma y lo suelta); el reintento tiene que volver a adquirirlo, y en su relectura el 0P
#       lo retiene OTRA transaccion virtual (pg_locks.virtualtransaction) distinta de la del primer intento. Con el
#       SAVEPOINT de a0fa1d0 (cuenta_cargo.py:153-161) el 0P se toma antes del savepoint y nunca se suelta: ROJA
#       con CeroPNoSeLiberaNiReadquiere.
#   (2) REVALIDACION TRAS EL CONFLICTO con datos nuevos confirmados por otra conexion: una cuota objetivo que deja de
#       estar abierta entre intentos (NO_ABIERTA en no_cambiadas y sin tocar), la version de la financiacion que
#       cambia antes del reintento (VERSION_DESFASADA sin efectos) y la cuenta nueva que se deshabilita antes del
#       reintento (CUENTA_NO_VALIDA_EN_FECHA sin efectos). El reintento relee y revalida: estas pasan tambien con el
#       producto (son regresion de la revalidacion; no son el defecto).
#   (3) AUSENCIA DE DUPLICADOS Y DE EFECTOS PARCIALES DEL PRIMER INTENTO: una auditoria, row_version + 1 exacto de la
#       financiacion y de cada prevision actualizada (la 305 lleva ademas el +1 del cambio ajeno), ninguna auditoria
#       ajena a la intencion. Y un EFECTO del primer intento (ESTADO INYECTADO, declarado: un marcador escrito en la
#       propia transaccion del writer justo despues del 0P y antes del bloqueo; el producto no escribe ahi hoy)
#       tiene que desaparecer con el reintento: con ROLLBACK completo desaparece; con el SAVEPOINT sobrevive y la
#       prevision marcada acaba con +2. ROJA sobre el producto con EfectoDelPrimerIntentoSobrevive.
#   Cada prueba se ejecuta con el mecanismo del PRODUCTO y con la implementacion de REFERENCIA del contrato que vive
#   solo en el test (la misma de test_391: el _CambioConcurrente del intento 1 sale como 40001 y la UnidadDeTrabajo hace
#   ROLLBACK completo y reejecuta en una transaccion nueva, D-171). Con la referencia todas pasan (contraprueba).
#   Las excepciones tipadas del mecanismo solo se lanzan DESPUES de comprobar la conducta.
#   Sincronizacion determinista: espias en el hilo del writer (lecturas del conjunto objetivo y llamadas al 0P);
#   sin hilos ni esperas. La sesion observadora es el superusuario del cluster desechable (pg_locks, try-lock).
#   No corrige W-E13 (fase 2). Datos sinteticos.
# Version: 0.1.0 (F06 S-AUD-1 fase 1 ampliada · B3 · AJ-C33-10; decision 13k; solo pruebas)
# ============================================================
from __future__ import annotations

import uuid
from dataclasses import dataclass, field

import psycopg
import pytest

import vs01_api_helpers as h
from test_293_f06_01h_pago_cuota import LabPago
from test_391_f06_saud1_b3_we13_reintento import (DESDE, MOTIVO_E13, ULTIMA, _auditorias, _cambiar_cuenta_confirmado,
                                                  _cuentas, _e13, _prevision, _ReintentoUdT, _version)

PRODUCTO, REFERENCIA = "producto", "referencia"


class CeroPNoSeLiberaNiReadquiere(AssertionError):
    """El 0P de la intencion no se libera entre el primer intento y el reintento, o no se vuelve a adquirir."""


class EfectoDelPrimerIntentoSobrevive(AssertionError):
    """Un efecto escrito en la transaccion del primer intento sobrevive al reintento (no hay ROLLBACK completo)."""


@pytest.fixture()
def lab():
    return LabPago()


@pytest.fixture()
def obs():
    with psycopg.connect(h.dsn(), autocommit=True) as c:
        yield c


@pytest.fixture(params=[PRODUCTO, REFERENCIA])
def mecanismo(request, monkeypatch):
    """PRODUCTO: cuenta_cargo tal cual. REFERENCIA: ROLLBACK de la UdT y transaccion nueva (solo en el test)."""
    if request.param == REFERENCIA:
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
    return request.param


# ------------------------------------------------------------------ observacion del 0P
@dataclass
class Lectura:
    numero: int
    pid: int
    titulares_0p: frozenset          # {(pid, virtualtransaction)} que retienen el 0P
    otra_sesion_lo_toma: bool


@dataclass
class Traza:
    claves: tuple[int, int] | None = None
    lecturas: list[Lectura] = field(default_factory=list)
    eventos_0p: list[dict] = field(default_factory=list)


def _claves_0p(obs, owner, intencion) -> tuple[int, int]:
    """Las dos claves int4 del 0P (app.propiedades.servicio.bloquear_intencion_propiedad), calculadas por la
    observadora con el owner y la intencion de la prueba."""
    return obs.execute("SELECT hashtext('gapto:INTENCION'), hashtext(%s || ':' || %s)",
                       (str(owner), str(intencion))).fetchone()


def _otra_sesion_toma_0p(obs, claves) -> bool:
    """Una SEGUNDA sesion intenta tomar el 0P en su propia transaccion (y lo suelta al confirmar)."""
    with obs.transaction():
        return obs.execute("SELECT pg_try_advisory_xact_lock(%s, %s)", claves).fetchone()[0]


def _titulares_0p(obs, claves) -> frozenset:
    return frozenset(obs.execute(
        "SELECT pid, virtualtransaction FROM pg_locks WHERE locktype = 'advisory' AND granted "
        "AND classid = %s::int4::oid AND objid = %s::int4::oid AND objsubid = 2", claves).fetchall())


def _instrumentar(monkeypatch, obs, traza: Traza, inyecciones: dict, *, marcador=None):
    """Espias en el hilo del writer:
    - `cc._cuotas` (lectura k del conjunto objetivo): foto del 0P y, si procede, inyeccion confirmada ANTES de leer;
    - `bloquear_intencion_propiedad` (0P): antes de cada llamada, ¿una segunda sesion puede tomar el 0P?; despues,
      ¿puede todavia? En la PRIMERA llamada, si hay `marcador`, escribe el efecto del primer intento (estado
      inyectado declarado) en la propia transaccion del writer."""
    from app.patrimonio import cuenta_cargo as cc
    from app.propiedades import servicio as ps
    real_cuotas, real_0p = cc._cuotas, ps.bloquear_intencion_propiedad

    def espia_cuotas(sesion, fid, n):
        lec = Lectura(len(traza.lecturas) + 1, sesion.conexion.info.backend_pid, _titulares_0p(obs, traza.claves),
                      _otra_sesion_toma_0p(obs, traza.claves))
        traza.lecturas.append(lec)
        if lec.numero in inyecciones:
            inyecciones[lec.numero]()
        return real_cuotas(sesion, fid, n)

    def espia_0p(sesion, intencion_id):
        llamada = len(traza.eventos_0p) + 1
        antes = _otra_sesion_toma_0p(obs, traza.claves)
        real_0p(sesion, intencion_id)
        despues = _otra_sesion_toma_0p(obs, traza.claves)
        traza.eventos_0p.append({"llamada": llamada, "tras_lectura": len(traza.lecturas), "antes_libre": antes,
                                 "despues_libre": despues, "pid": sesion.conexion.info.backend_pid})
        if llamada == 1 and marcador is not None:
            marcador(sesion)

    monkeypatch.setattr(cc, "_cuotas", espia_cuotas)
    monkeypatch.setattr(ps, "bloquear_intencion_propiedad", espia_0p)


def _exigir_0p_liberado_y_readquirido(traza: Traza, lectura_con_cambio: int) -> None:
    """Discriminante del 0P (dictamen 33 STOP-11: «liberacion y nueva adquisicion del lock pertinente»)."""
    vio = traza.lecturas[lectura_con_cambio - 1]
    assert vio.titulares_0p and {p for p, _v in vio.titulares_0p} == {vio.pid}, ("precondicion: el writer retiene "
                                                                                 "el 0P al ver el cambio", vio)
    assert vio.otra_sesion_lo_toma is False, ("precondicion: mientras el primer intento vive, nadie toma el 0P", vio)
    assert len(traza.lecturas) > lectura_con_cambio, "no hubo reintento"
    sig = traza.lecturas[lectura_con_cambio]
    entre = [e for e in traza.eventos_0p if e["tras_lectura"] == lectura_con_cambio]
    problemas = []
    if not any(e["antes_libre"] for e in entre):
        problemas.append("ninguna segunda sesion pudo tomar el 0P entre el primer intento y el reintento "
                         f"(llamadas al 0P: {traza.eventos_0p})")
    if not any(e["despues_libre"] is False for e in entre):
        problemas.append("el reintento no vuelve a adquirir el 0P")
    if sig.otra_sesion_lo_toma:
        problemas.append(f"en la relectura {sig.numero} del reintento el 0P no esta retenido por el writer")
    comun = {v for _p, v in sig.titulares_0p} & {v for _p, v in vio.titulares_0p}
    if comun:
        problemas.append(f"en la relectura {sig.numero} el 0P lo retiene la MISMA transaccion virtual {sorted(comun)} "
                         f"que en la lectura {vio.numero} del primer intento")
    if problemas:
        raise CeroPNoSeLiberaNiReadquiere(
            "; ".join(problemas) + ". El contrato exige liberar todo y reintentar (AJ-TAD-05, AJ-TAD2-03, AJ-C33-10); "
            "hoy el 0P se toma antes del SAVEPOINT y se conserva (cuenta_cargo.py:153-161)")


def _versiones_prev(lab) -> dict[int, int]:
    return dict(lab.sql("SELECT q.numero_cuota, p.row_version FROM gapto.financiacion_cuotas q "
                        "JOIN gapto.previsiones p ON p.id = q.prevision_id WHERE q.financiacion_entidad_id = %s",
                        (lab.f,)))


def _auditorias_desde(lab, marca) -> list[tuple]:
    return lab.sql("SELECT tabla, registro_id, request_id FROM gapto.auditoria WHERE created_at > %s "
                   "ORDER BY created_at, id", (marca,))


def _ahora(lab):
    return lab.sql("SELECT clock_timestamp()")[0][0]


def _owner_sql(lab, sql: str, params: tuple) -> None:
    with psycopg.connect(h.dsn()) as c, c.transaction():
        c.execute("SET LOCAL lock_timeout = '5s'")
        c.execute("SET LOCAL ROLE gapto_owner")
        c.execute("SELECT set_config('gapto.owner_user_id', %s, true)", (str(lab.owner),))
        assert c.execute(sql, params).rowcount == 1, sql


# ================================================================== (1) 0P: liberacion y nueva adquisicion
def test_we13_0p_se_libera_entre_intentos_y_se_readquiere(lab, monkeypatch, obs, mecanismo):
    """ROJA con el producto (CeroPNoSeLiberaNiReadquiere, tras la conducta); VERDE con la referencia."""
    nueva = h.crear_cuenta(lab.owner, [(lab.actor, 100)], capacidades=("PAGAR_GASTO",))
    aparece = h.crear_cuenta(lab.owner, [(lab.actor, 100)], capacidades=("PAGAR_GASTO",))
    p305 = _prevision(lab, 305)
    v0 = _version(lab)
    i = uuid.uuid4()
    traza = Traza(_claves_0p(obs, lab.owner, i))
    _instrumentar(monkeypatch, obs, traza, {2: lambda: _cambiar_cuenta_confirmado(lab.owner, p305, aparece)})
    r = _e13(lab, i, v0, nueva)
    assert r.status_code == 200, r.text                                             # conducta
    assert r.json()["actualizadas"] == list(range(DESDE, ULTIMA + 1)) and _version(lab) == v0 + 1
    assert len(traza.lecturas) == 5
    assert _otra_sesion_toma_0p(obs, traza.claves) is True                           # al terminar, libre
    _exigir_0p_liberado_y_readquirido(traza, lectura_con_cambio=2)


# ================================================================== (2) revalidacion tras el conflicto
def test_we13_revalida_elegibilidad_y_sin_duplicados(lab, monkeypatch, obs, mecanismo):
    """El cambio que provoca el reintento CANCELA ademas la cuota 320 (confirmado): el reintento la relee como
    NO_ABIERTA y no la toca. Sin duplicados: una auditoria, +1 exacto. VERDE con ambos mecanismos."""
    nueva = h.crear_cuenta(lab.owner, [(lab.actor, 100)], capacidades=("PAGAR_GASTO",))
    aparece = h.crear_cuenta(lab.owner, [(lab.actor, 100)], capacidades=("PAGAR_GASTO",))
    p305, p320 = _prevision(lab, 305), _prevision(lab, 320)

    def conflicto():
        _cambiar_cuenta_confirmado(lab.owner, p305, aparece)
        _owner_sql(lab, "UPDATE gapto.previsiones SET estado = 'CANCELADA', row_version = row_version + 1, "
                        "updated_at = now() WHERE id = %s", (p320,))

    v0, cuentas0, vers0 = _version(lab), _cuentas(lab), _versiones_prev(lab)
    i = uuid.uuid4()
    traza = Traza(_claves_0p(obs, lab.owner, i))
    _instrumentar(monkeypatch, obs, traza, {2: conflicto})
    marca = _ahora(lab)
    r = _e13(lab, i, v0, nueva)
    assert r.status_code == 200, r.text
    j = r.json()
    esperadas = [n for n in range(DESDE, ULTIMA + 1) if n != 320]
    assert j["actualizadas"] == esperadas and j["no_cambiadas"] == [{"numero": 320, "motivo": "NO_ABIERTA"}]
    assert j["row_version"] == v0 + 1 and _version(lab) == v0 + 1
    cuentas1, vers1 = _cuentas(lab), _versiones_prev(lab)
    assert cuentas1[320] == cuentas0[320] and all(cuentas1[n] == nueva for n in esperadas)
    assert all(cuentas1[n] == cuentas0[n] for n in range(1, DESDE))
    esperado_vers = {n: vers0[n] + (1 if n in esperadas else 0) + (1 if n in (305, 320) else 0) for n in vers0}
    assert vers1 == esperado_vers                                                    # +1 exacto, sin duplicados
    aud = _auditorias(lab, i)
    assert [(a[0], a[1], a[2]) for a in aud] == [("entidades", lab.f, MOTIVO_E13)]
    assert [(t, rid) for t, rid, req in _auditorias_desde(lab, marca) if req == i] == [("entidades", lab.f)]


def test_we13_revalida_version_cambiada_antes_del_reintento(lab, monkeypatch, obs, mecanismo):
    """Tras el conflicto (lectura 2) y antes de la relectura del reintento (lectura 3), otra conexion confirma un
    cambio de version de la financiacion: el reintento lo revalida -> VERSION_DESFASADA y nada escrito."""
    nueva = h.crear_cuenta(lab.owner, [(lab.actor, 100)], capacidades=("PAGAR_GASTO",))
    aparece = h.crear_cuenta(lab.owner, [(lab.actor, 100)], capacidades=("PAGAR_GASTO",))
    p305 = _prevision(lab, 305)
    v0, vers0 = _version(lab), _versiones_prev(lab)
    i = uuid.uuid4()
    traza = Traza(_claves_0p(obs, lab.owner, i))
    _instrumentar(monkeypatch, obs, traza, {
        2: lambda: _cambiar_cuenta_confirmado(lab.owner, p305, aparece),
        3: lambda: _owner_sql(lab, "UPDATE gapto.entidades SET row_version = row_version + 1, updated_at = now() "
                                   "WHERE id = %s", (lab.f,))})
    r = _e13(lab, i, v0, nueva)
    assert (r.status_code, r.json()["codigo"]) == (409, "VERSION_DESFASADA"), r.text
    cuentas_tras = _cuentas(lab)
    assert nueva not in cuentas_tras.values() and cuentas_tras[305] == aparece       # solo los cambios ajenos
    assert _version(lab) == v0 + 1 and _auditorias(lab, i) == []                    # +1 = el cambio ajeno
    assert _versiones_prev(lab) == {**vers0, 305: vers0[305] + 1}


def test_we13_revalida_cuenta_nueva_deshabilitada_antes_del_reintento(lab, monkeypatch, obs, mecanismo):
    """Antes de la relectura del reintento otra conexion deshabilita la cuenta nueva: el reintento la revalida bajo
    lock -> CUENTA_NO_VALIDA_EN_FECHA y nada escrito."""
    nueva = h.crear_cuenta(lab.owner, [(lab.actor, 100)], capacidades=("PAGAR_GASTO",))
    aparece = h.crear_cuenta(lab.owner, [(lab.actor, 100)], capacidades=("PAGAR_GASTO",))
    p305 = _prevision(lab, 305)
    v0, vers0 = _version(lab), _versiones_prev(lab)
    i = uuid.uuid4()
    traza = Traza(_claves_0p(obs, lab.owner, i))
    _instrumentar(monkeypatch, obs, traza, {
        2: lambda: _cambiar_cuenta_confirmado(lab.owner, p305, aparece),
        3: lambda: _owner_sql(lab, "UPDATE gapto.cuentas SET enabled = false WHERE id = %s", (nueva,))})
    r = _e13(lab, i, v0, nueva)
    assert (r.status_code, r.json()["codigo"]) == (422, "CUENTA_NO_VALIDA_EN_FECHA"), r.text
    assert nueva not in _cuentas(lab).values() and _version(lab) == v0 and _auditorias(lab, i) == []
    assert _versiones_prev(lab) == {**vers0, 305: vers0[305] + 1}


# ================================================================== (3) efectos parciales del primer intento
def test_we13_efecto_del_primer_intento_no_sobrevive_al_reintento(lab, monkeypatch, obs, mecanismo):
    """ESTADO INYECTADO (declarado): en la primera adquisicion del 0P el writer escribe un marcador (row_version + 1
    de la prevision 359) en su propia transaccion. Con ROLLBACK completo el marcador desaparece y la 359 acaba con
    +1 (solo la escritura de W-E13); con el SAVEPOINT sobrevive y acaba con +2. ROJA con el producto
    (EfectoDelPrimerIntentoSobrevive, tras la conducta); VERDE con la referencia."""
    nueva = h.crear_cuenta(lab.owner, [(lab.actor, 100)], capacidades=("PAGAR_GASTO",))
    aparece = h.crear_cuenta(lab.owner, [(lab.actor, 100)], capacidades=("PAGAR_GASTO",))
    p305, p359 = _prevision(lab, 305), _prevision(lab, 359)
    v0, vers0 = _version(lab), _versiones_prev(lab)

    def marcador(sesion):
        sesion.ejecutar("UPDATE gapto.previsiones SET row_version = row_version + 1, updated_at = now() "
                        "WHERE id = %s", (p359,))

    i = uuid.uuid4()
    traza = Traza(_claves_0p(obs, lab.owner, i))
    _instrumentar(monkeypatch, obs, traza, {2: lambda: _cambiar_cuenta_confirmado(lab.owner, p305, aparece)},
                  marcador=marcador)
    r = _e13(lab, i, v0, nueva)
    assert r.status_code == 200, r.text                                             # conducta
    assert r.json()["actualizadas"] == list(range(DESDE, ULTIMA + 1)) and _version(lab) == v0 + 1
    assert len(_auditorias(lab, i)) == 1 and all(c == nueva for n, c in _cuentas(lab).items() if n >= DESDE)
    vers1 = _versiones_prev(lab)
    otras = {n: vers1[n] - vers0[n] for n in vers0 if n not in (305, 359)}
    assert otras == {n: (1 if n >= DESDE else 0) for n in otras}
    assert vers1[305] == vers0[305] + 2                                              # ajeno + W-E13
    if vers1[359] != vers0[359] + 1:
        raise EfectoDelPrimerIntentoSobrevive(
            f"la prevision 359 acaba con row_version {vers1[359]} (antes {vers0[359]}): el marcador escrito por el "
            "primer intento sigue confirmado tras el reintento. El contrato exige ROLLBACK de la UdT y transaccion "
            "nueva (AJ-TAD2-03, AJ-C33-10); hoy el reintento es un SAVEPOINT posterior al 0P (cuenta_cargo.py:153-161)")
