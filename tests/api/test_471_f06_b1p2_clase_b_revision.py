# ============================================================
# GAPTO MOBILE 2027
# Fichero: test_471_f06_b1p2_clase_b_revision.py
# Ruta: tests/api/test_471_f06_b1p2_clase_b_revision.py
# Descripcion: F06-51 · B1-P2 (B1-alfa, clase B) · pruebas de W8 que faltaban en la matriz de B1 (Anexo A del contrato v0.5):
#   A1-14 (c) y la rama `fecha_fin_prevista` de (e) de R-A1-02; A1-15 REVISION_SIN_FECHA_ADMISIBLE (individual y de grupo,
#   nada persistido); A1-20 / MP-12 orden de locks de W8 (declarado en revision.py l.11-16): espia del orden de llamadas
#   y OBSERVACION FISICA con un segundo PID (la revision, bloqueada en el advisory CIERRES, ya tiene el contrato FOR UPDATE y
#   todavia no la regla); A1-25 guarda O-A21 posterior a crear_version (la version creada debe pertenecer a la regla de renta
#   del contrato). Oraculos: R-A1-02/R-A1-05 del contrato tanda A v0.2.2 y la matriz de B1 (A1-14/15/20/25), no el
#   comportamiento observado. Sin ruta: el servicio se invoca dentro de una UdT (como test_373). Local desechable; la 0357
#   en la base. NO ACREDITATIVOS hasta el registro de R-A1-01 en el D-200 de P4a para lo que dependa de L3 (no es el caso).
#   La parte Neon de MP-12 (intercalado controlado) NO se ejecuta aqui (sin Neon en este mandato).
# Version: 0.1.0 (F06-51 B1-P2; matriz D-217 v0.4 MP-12; contrato B1 v0.5 Anexo A)
# ============================================================

from __future__ import annotations

import datetime as dt
import threading
import time
import uuid

import psycopg
import pytest

import f06_01_b2_helpers as b2
import test_352_f06_04a_m2_b8_terminacion as b8
import test_373_f06_04b_revision_renta as t3
import vs01_api_helpers as h

from app.alquileres import periodos
from app.alquileres import repositorio as repo_alq
from app.alquileres import revision as rv
from app.core.errores import ErrorMotor

D, F = t3.D, t3.F
R, saav, ipc, es_rechazo, huella = t3.R, t3.saav, t3.ipc, t3.es_rechazo, t3.huella
SEP, AGO, MAR, FEB = t3.SEP, t3.AGO, t3.MAR, t3.FEB
HOY27 = "2027-08-01T10:00:00"


def aplica(m: R, **kw):
    kw.setdefault("aniversario", SEP)
    kw.setdefault("fecha_aviso_inquilino", AGO)
    kw.setdefault("indice_porcentaje", D("2.4"))
    return m.aplicar(HOY27, **kw)


# ------------------------------------------------------------------ A1-14 (c): version vigente que empieza en la fecha efectiva
def test_a1_14_c_la_version_vigente_no_puede_empezar_en_la_fecha_efectiva():
    """R-A1-02 (c): la version que se cierra en `efectiva - 1` tiene que haber empezado antes de la efectiva; si empezo
    ese mismo dia, el cierre quedaria antes de su inicio. Aqui la renta nace el 01-03-2027, que es tambien el
    aniversario y, con aviso del 01-02 y hoy el 01-03, la fecha efectiva."""
    m = R(importe="600.00", inicio="2027-03-01", fin="2030-02-28", alta="2027-02-01T10:00:00",
          clausula=ipc("2027-03-01"))
    antes = huella(m.owner)
    r = m.aplicar("2027-03-01T10:00:00", aniversario=MAR, fecha_aviso_inquilino=F(2027, 2, 1), indice_porcentaje=D("2.4"))
    es_rechazo(r, "REVISION_FUERA_DE_VIGENCIA")
    assert huella(m.owner) == antes and m.revisiones() == []


# ------------------------------------------------------------------ A1-14 (e): rama fecha_fin_prevista
def test_a1_14_e_fin_previsto_anterior_a_la_fecha_efectiva_rechaza_y_no_deja_nada():
    """R-A1-02 (e): el ultimo dia previsto (incluido, R-06) es anterior a la fecha efectiva -> sin revision. Contrato con
    `fecha_fin_real` NULL (solo la rama de `fecha_fin_prevista`) y fin previsto el 31-08-2027 frente al aniversario 01-09."""
    m = R(fin="2027-08-31")
    antes = huella(m.owner)
    es_rechazo(aplica(m), "REVISION_FUERA_DE_VIGENCIA")
    assert huella(m.owner) == antes and m.revisiones() == []
    ok = R(fin="2027-09-30")                                  # control: el fin previsto cubre la fecha efectiva -> admite
    assert aplica(ok).decision == "APLICADA"


# ------------------------------------------------------------------ A1-15: sin fecha efectiva admisible
def test_a1_15_sin_fecha_admisible_individual_rechazo_tipado_y_nada_persistido():
    m = R()
    b8.cierre(m.owner, F(2027, 1, 1), F(2030, 12, 31))        # 48 meses cerrados seguidos > MESES_BUSQUEDA (36)
    antes = huella(m.owner)
    es_rechazo(aplica(m), "REVISION_SIN_FECHA_ADMISIBLE")
    assert huella(m.owner) == antes and m.revisiones() == [] and len(m.versiones()) == 1


def test_a1_15_sin_fecha_admisible_en_el_grupo_ninguna_fila_de_ninguno_de_los_dos():
    v, g, _ = saav()
    b8.cierre(v.owner, F(2027, 1, 1), F(2030, 12, 31))
    antes = huella(v.owner)
    es_rechazo(v.aplicar("2027-02-01T10:00:00", aniversario=MAR, fecha_aviso_inquilino=F(2027, 2, 1),
                         indice_porcentaje=D("2.5")), "REVISION_SIN_FECHA_ADMISIBLE")
    assert huella(v.owner) == antes and v.revisiones() == [] and g.revisiones() == []


def test_a1_15_treinta_y_seis_meses_cerrados_seguidos_agotan_la_busqueda():
    """Frontera superior del plazo de busqueda (MESES_BUSQUEDA = 36, R-A1-02): 36 meses cerrados desde la contractual."""
    m = R()
    b8.cierre(m.owner, F(2027, 1, 1), F(2030, 8, 31))         # 01-09-2027 .. 31-08-2030 = 36 meses cerrados desde la contractual
    es_rechazo(aplica(m), "REVISION_SIN_FECHA_ADMISIBLE")


def test_a1_15_el_ultimo_mes_buscable_si_admite():
    """Frontera: con 35 meses cerrados desde la contractual el mes 36 esta abierto y la revision se admite."""
    m = R(fin="2033-08-31")
    b8.cierre(m.owner, F(2027, 1, 1), F(2030, 7, 31))         # 01-09-2027 .. 31-07-2030 = 35 meses cerrados desde la contractual
    r = aplica(m)
    assert r.decision == "APLICADA" and r.rige_desde_efectivo == F(2030, 8, 1)


# ------------------------------------------------------------------ A1-20 / MP-12: orden de locks
@pytest.fixture
def traza(monkeypatch):
    llamadas: list[tuple] = []
    for modulo, nombre, clase in ((repo_alq, "bloquear_contrato_fu", "contrato"), (repo_alq, "bloquear_regla_fu", "regla")):
        original = getattr(modulo, nombre)

        def espia(sesion, ident, _o=original, _c=clase):
            llamadas.append((_c, ident))
            return _o(sesion, ident)
        monkeypatch.setattr(modulo, nombre, espia)
    original_adv = periodos.tomar_advisory_cierres

    def adv(sesion):
        llamadas.append(("cierres", None))
        return original_adv(sesion)
    monkeypatch.setattr(periodos, "tomar_advisory_cierres", adv)
    from app.services.previsiones_service import PrevisionesService
    original_rec = PrevisionesService.recalcular_futuras

    def rec(self, contexto, **kw):
        llamadas.append(("previsiones", kw["regla_id"]))
        return original_rec(self, contexto, **kw)
    monkeypatch.setattr(PrevisionesService, "recalcular_futuras", rec)
    return llamadas


def test_a1_20_orden_declarado_contrato_cierres_regla_previsiones_con_uuid_ascendente(traza):
    v, g, _ = saav()
    r = v.aplicar("2027-02-01T10:00:00", aniversario=MAR, fecha_aviso_inquilino=F(2027, 2, 1), indice_porcentaje=D("2.5"))
    assert r.decision == "APLICADA"
    clases = [c for c, _ in traza]
    # contrato FU (los dos del grupo) -> CIERRES (una vez) -> regla FU (las dos) -> previsiones (las dos)
    assert clases == ["contrato", "contrato", "cierres", "regla", "regla", "previsiones", "previsiones"], clases
    contratos = [str(i) for c, i in traza if c == "contrato"]
    reglas = [str(i) for c, i in traza if c == "regla"]
    assert contratos == sorted(contratos) and set(contratos) == {str(v.kid), str(g.kid)}      # UUID ascendente
    assert reglas == sorted(reglas) and set(reglas) == {str(v.regla), str(g.regla)}


def _sondear(owner, sql: str, param) -> bool:
    """True si la fila esta libre (FOR UPDATE NOWAIT la obtiene); False si otro PID la tiene bloqueada. Nunca espera."""
    with psycopg.connect(h.dsn()) as sonda:
        sonda.execute("SELECT set_config('gapto.owner_user_id', %s, true)", (str(owner),))
        sonda.execute("SET LOCAL ROLE gapto_owner")
        try:
            sonda.execute(sql, (param,))
            return True
        except psycopg.errors.LockNotAvailable:
            return False
        finally:
            sonda.rollback()


def test_a1_20_mp12_observacion_fisica_la_revision_bloqueada_en_cierres_ya_tiene_el_contrato_y_no_la_regla():
    """Orden observado por otro PID: mientras la revision espera el advisory CIERRES (tomado por un tercero), el contrato
    ya esta FOR UPDATE (la sonda NOWAIT falla) y la regla NO (la sonda la obtiene). Cualquier orden distinto lo desmiente."""
    m = R()
    with psycopg.connect(h.dsn()) as cierra:
        cierra.execute("SELECT set_config('gapto.owner_user_id', %s, true)", (str(m.owner),))
        cierra.execute("SET LOCAL ROLE gapto_owner")
        cierra.execute("SELECT pg_advisory_xact_lock(hashtext('gapto:CIERRES'), hashtext(%s::uuid::text))", (str(m.owner),))
        salida: dict = {}
        hilo = threading.Thread(target=lambda: salida.setdefault("r", aplica(m)))
        hilo.start()
        for _ in range(200):
            if cierra.execute("SELECT count(*) FROM pg_locks WHERE locktype = 'advisory' AND NOT granted").fetchone()[0] >= 1:
                break
            time.sleep(0.05)
        else:
            raise AssertionError("la revision no llego a esperar en el advisory CIERRES")
        contrato_libre = _sondear(m.owner, "SELECT 1 FROM gapto.entidades WHERE id = %s FOR UPDATE NOWAIT", m.kid)
        regla_libre = _sondear(m.owner, "SELECT 1 FROM gapto.reglas_financieras WHERE id = %s FOR UPDATE NOWAIT", m.regla)
        cierra.commit()
        hilo.join(60)
    assert contrato_libre is False, "el contrato debe estar FOR UPDATE ANTES del advisory CIERRES"
    assert regla_libre is True, "la regla NO debe estar bloqueada antes del advisory CIERRES"
    assert salida["r"].decision == "APLICADA"


# ------------------------------------------------------------------ A1-25: guarda O-A21 posterior a crear_version
def test_a1_25_la_version_creada_debe_pertenecer_a_la_regla_de_renta_del_contrato(monkeypatch):
    m = R()
    previas = {u for (u,) in h.leer(m.owner, "SELECT id FROM gapto.regla_versiones WHERE regla_id = %s", (m.regla,))}
    original = rv._version_completa

    def ajena(sesion, vid):
        r = original(sesion, vid)
        return r if r is None or vid in previas else dict(r, regla_id=uuid.uuid4())     # la version nueva «de otra regla»
    monkeypatch.setattr(rv, "_version_completa", ajena)
    antes = huella(m.owner)
    with pytest.raises(ErrorMotor) as exc:                      # la UdT traduce el fallo y deshace la transaccion
        aplica(m)
    assert "O-A21" in str(exc.value.__cause__)
    assert huella(m.owner) == antes and m.revisiones() == [] and len(m.versiones()) == 1
