# ============================================================
# GAPTO MOBILE 2027
# Fichero: test_055_f06_04b_0357_revision_renta.py
# Ruta: tests/database/test_055_f06_04b_0357_revision_renta.py
# Descripcion: F06 0912L A1 · migration 0357 (04b, revision de la renta), SOLO en clusters locales desechables
#   (decision 10e, 5c8d6a6c…). Contrato tanda A v0.2.2 §A1.2, §A1.2 bis (AJ-TA-01..04, AJ-TAD-02, ROT-TAD-01);
#   contrato fisico N1A §3.2 + AD2 §1.
#   - Precheck vinculante: bateria sembrada Q1-Q5 (cada caso identifica la fila y bloquea), Q0 como guarda de
#     admision, aplicacion limpia, y ROT-TAD-01 en sus dos ventanas:
#       A: anomalia introducida DESPUES del diagnostico READ ONLY y antes del vinculante -> el vinculante la detecta;
#       B: escritura concurrente entre el fin del vinculante y el fin del DDL -> el LOCK TABLE la impide
#          (LockNotAvailable con lock_timeout). El mutante que quita el LOCK falla esta ventana.
#   - Contrato fisico sobre la base con 0357: matriz de combinaciones (AD2 §1.2), motivo, UNIQUE parcial y
#     cadena de rectificacion, propuesta <= exacta salvo RECEPTOR, grupo completo, rige_desde, historico
#     append-only, tope (receptor distinto, EXCLUDE por contrato y por receptor, solo cierre de vigente_hasta),
#     privilegios de gapto_runtime, RLS por owner (receptor del mismo owner), UNIQUE parcial de
#     contratos.regla_renta_id y CHECK del % fijo positivo.
#   La base de GAPTO_TEST_DATABASE_URL tiene la cadena con 0357; para probar la migration, cada test la revierte a
#   0356 dentro de una transaccion que se deshace siempre (nada persiste).
# Version: 0.1.0 (F06 0912L A1; mandato 7c343d8b… A1.2-A1.3)
# Version: 0.1.2 (FIX-GATE 1221 [F06-56], 17bt): _dsn() devuelve una str con repr redactado (los argumentos de un traceback no vuelcan la DSN).
# Version: 0.1.1 (F06 1217r2 INTEG2): renumerado de test_052 a test_055 (numeracion contigua, test_026).
# Version: 0.2.0 (GATE-0357 1221 [SIN-ID], decision 17bl-4): el runner 0.25.0 REGISTRA la 0357 (T-GATE-01 a); ENV-DEV sigue
#              sin conocerla (HEAD_AUTORIZADO_ENVDEV).
# Version: 0.3.0 (F06 1222 SUPA-FIX [F06-57], T-SUPA-04 a (17bz)): asignar(sin_rls=True) siembra la anomalia Q2 bajo gapto_owner con NO FORCE/FORCE RLS
#              (antes RESET ROLE a la sesion, sin UPDATE en Supabase); sin tocar aserciones ni el SQL de la 0357.
# ============================================================

from __future__ import annotations

import os
import pathlib
import uuid

import psycopg
import pytest

RAIZ = pathlib.Path(__file__).resolve().parents[2]
MIGRATION = RAIZ / "migrations" / "0357_f06_04b_revision_renta.sql"
DIAGNOSTICO = RAIZ / "scripts" / "postgres" / "precheck_0357_diagnostico.sql"
MARCA = "-- [0357:FIN_PRECHECK_VINCULANTE]"
CK_PCT = "ck_contrato_revision_renta_versiones__porcentaje_fijo_positivo"
SUBTIPO = "gapto.trg_entidades__subtipo_unico, gapto.trg_propiedades__subtipo_unico, gapto.trg_contratos__subtipo_unico"

from sucesora_0357 import REVERTIR_A_0356  # noqa: E402  (fuente unica, L-06-A1)


class _DsnRedactada(str):
    """str cuyo repr NO revela la cadena. pytest imprime los ARGUMENTOS de los frames de un traceback (y los locales con -l) con repr:
    una DSN con contrasena acabaria en el JUnit (incidencia GATE-NEON-2, FIX-GATE 1221). Para psycopg es un str normal."""

    def __repr__(self) -> str:
        return "<DSN redactada>"


def _dsn() -> str:
    dsn = os.getenv("GAPTO_TEST_DATABASE_URL")
    if not dsn:
        pytest.fail("Falta GAPTO_TEST_DATABASE_URL")
    return _DsnRedactada(dsn)


def cuerpo_0357() -> str:
    texto = MIGRATION.read_text(encoding="utf-8")
    inicio = texto.index("\nBEGIN;\n") + len("\nBEGIN;\n")
    return texto[inicio:texto.rindex("\nCOMMIT;")]


def partes_0357() -> tuple[str, str]:
    cuerpo = cuerpo_0357()
    assert cuerpo.count(MARCA) == 1
    i = cuerpo.index(MARCA)
    return cuerpo[:i], cuerpo[i:]


def _uno(conn, sql, params=None):
    fila = conn.execute(sql, params).fetchone()
    return fila[0] if fila else None


# ------------------------------------------------------------------ siembra (dentro de la transaccion del llamador)
class Owner:
    """Un owner sintetico con sus entidades; todo dentro de la transaccion revertida del llamador."""

    def __init__(self, conn) -> None:
        self.conn, self.id = conn, str(uuid.uuid4())
        self._guc()
        conn.execute("SET LOCAL ROLE gapto_owner")
        conn.execute("INSERT INTO gapto.usuarios (id, email, nombre) VALUES (%s, %s, '0357')",
                     (self.id, f"{uuid.uuid4()}@example.invalid"))
        self.prop = self.entidad("PROPIEDAD")
        conn.execute("INSERT INTO gapto.propiedades (entidad_id, tipo_propiedad) VALUES (%s, 'VIVIENDA')", (self.prop,))
        self._disparar()

    def _disparar(self) -> None:
        """Valida YA, con la GUC de este owner, los subtipos diferidos (si no, se validarian al final con la GUC de
        otro owner y no verian sus entidades); el resto de constraints diferibles conserva su modo."""
        self._guc()
        self.conn.execute(f"SET CONSTRAINTS {SUBTIPO} IMMEDIATE")
        self.conn.execute(f"SET CONSTRAINTS {SUBTIPO} DEFERRED")

    def _guc(self) -> None:
        self.conn.execute("SELECT set_config('gapto.owner_user_id', %s, true)", (self.id,))

    def entidad(self, tipo: str) -> str:
        self._guc()
        eid = str(uuid.uuid4())
        self.conn.execute("INSERT INTO gapto.entidades (id, owner_user_id, tipo_entidad, nombre) VALUES (%s, %s, %s, %s)",
                          (eid, self.id, tipo, f"0357 {tipo.lower()}"))
        return eid

    def contrato(self, regla: str | None = None) -> str:
        cid = self.entidad("CONTRATO")
        self.conn.execute("INSERT INTO gapto.contratos (entidad_id, propiedad_entidad_id, tipo_contrato, regla_renta_id) "
                          "VALUES (%s, %s, 'ALQUILER_VIVIENDA', %s)", (cid, self.prop, regla))
        self._disparar()
        return cid

    def regla(self, origen: str | None) -> str:
        self._guc()
        rid = str(uuid.uuid4())
        self.conn.execute("INSERT INTO gapto.reglas_financieras (id, owner_user_id, nombre, entidad_origen_id) "
                          "VALUES (%s, %s, 'Renta 0357', %s)", (rid, self.id, origen))
        return rid

    def asignar(self, contrato: str, regla: str, sin_rls: bool = False) -> None:
        """sin_rls: la policy de contratos (WITH CHECK) ya impide una regla de otro owner; la anomalia Q2 solo se
        siembra saltando RLS (superusuario de la conexion de tests), como un dato historico anomalo."""
        self._guc()
        if sin_rls:
            # SUPA-FIX: gapto_owner es el dueño de la tabla; sin FORCE la RLS no le aplica (patron de las migrations:
            # NO FORCE, cambio, FORCE en la misma transaccion). Antes: RESET ROLE a la sesion de la conexion, que en
            # Supabase (`postgres`) no tiene UPDATE sobre contratos. Los diferidos se disparan antes de restaurar FORCE
            # (si no, ALTER TABLE falla por eventos de trigger pendientes).
            self.conn.execute("ALTER TABLE gapto.contratos NO FORCE ROW LEVEL SECURITY")
        self.conn.execute("UPDATE gapto.contratos SET regla_renta_id = %s WHERE entidad_id = %s", (regla, contrato))
        self._disparar()
        if sin_rls:
            self.conn.execute("ALTER TABLE gapto.contratos FORCE ROW LEVEL SECURITY")

    def contrato_con_renta(self) -> tuple[str, str]:
        c = self.contrato()
        r = self.regla(c)
        self.asignar(c, r)
        return c, r

    def version(self, regla: str, desde: str = "2027-03-01") -> str:
        self._guc()
        vid = str(uuid.uuid4())
        self.conn.execute(
            "INSERT INTO gapto.regla_versiones (id, regla_id, vigente_desde, tipo_hecho_id, flujo_tesoreria_esperado, "
            "moneda, periodicidad, intervalo, anclaje_recurrencia, fecha_modo, importe_modo, importe_fijo, presupuestable) "
            "SELECT %s, %s, %s, id, 'ENTRADA', 'EUR', 'MENSUAL', 1, 'CALENDARIO', 'ANCLA', 'FIJO', 600, true "
            "FROM gapto.tipos_hecho WHERE codigo = 'INGRESO'", (vid, regla, desde))
        return vid

    def clausula(self, contrato: str, tipo: str, porcentaje) -> str:
        self._guc()
        vid = str(uuid.uuid4())
        self.conn.execute("INSERT INTO gapto.contrato_revision_renta_versiones (id, contrato_entidad_id, vigente_desde, "
                          "tipo_revision, porcentaje_fijo) VALUES (%s, %s, '2026-03-01', %s, %s)",
                          (vid, contrato, tipo, porcentaje))
        return vid


@pytest.fixture
def db(db):
    """La 0357 es LOCAL (decision 10e): sobre una base de la cadena certificada (head 0356) los tests de base de este
    modulo se omiten; los de fichero siguen corriendo. Nunca fallan sobre 0356."""
    from sucesora_0357 import head_0357
    if not head_0357(db):
        pytest.skip("base sin la 0357 local (head 0356): contrato fisico de 0357 no aplicable")
    return db


@pytest.fixture
def tx(db):
    """Transaccion revertida siempre sobre la conexion de la suite."""
    with db.transaction(force_rollback=True):
        yield db


@pytest.fixture
def cuerpo_aplicado(tx):
    """Contrato fisico del FICHERO (no del esquema ya instalado): dentro de la transaccion revertida se vuelve a 0356 y
    se aplica la 0357 tal como esta en disco. Asi los mutantes de texto de la 0357 los ve el test (arnes A1)."""
    tx.execute(REVERTIR_A_0356)
    tx.execute(cuerpo_0357())
    tx.execute("RESET ROLE")
    yield tx


def _cuerpo_tras_siembra(conn) -> None:
    """Dispara antes los eventos de trigger diferidos de la siembra (si no, PostgreSQL no admite el ALTER TABLE del
    precheck en la misma transaccion: ObjectInUse); en una aplicacion real la 0357 abre su propia transaccion."""
    conn.execute("SET CONSTRAINTS ALL IMMEDIATE")
    conn.execute(cuerpo_0357())


# ------------------------------------------------------------------ precheck vinculante
def test_0357_aplica_limpia_sobre_0356_y_deja_force(tx):
    tx.execute(REVERTIR_A_0356)
    assert _uno(tx, "SELECT to_regclass('gapto.renta_revisiones')") is None
    with tx.transaction():
        tx.execute(cuerpo_0357())
    assert _uno(tx, "SELECT count(*) FROM pg_class WHERE relnamespace='gapto'::regnamespace AND relkind='r' "
                    "AND relforcerowsecurity") == 77
    assert _uno(tx, "SELECT bool_and(relforcerowsecurity) FROM pg_class WHERE oid IN ('gapto.contratos'::regclass, "
                    "'gapto.entidades'::regclass, 'gapto.reglas_financieras'::regclass, "
                    "'gapto.contrato_revision_renta_versiones'::regclass)") is True


def _sembrar(caso: str, conn) -> str:
    """Siembra UNA anomalia de Q1-Q5 (ya revertido a 0356) y devuelve el id que el precheck debe nombrar."""
    a = Owner(conn)
    if caso == "Q1_DUPLICADA":
        c1, r = a.contrato_con_renta()
        c2 = a.contrato()
        a.asignar(c2, r)
        return r
    if caso == "Q2_OWNER":
        b = Owner(conn)
        c = a.contrato()
        r = b.regla(None)
        a.asignar(c, r, sin_rls=True)
        return c
    if caso == "Q3_PERTENENCIA":
        c = a.contrato()
        r = a.regla(a.prop)
        a.asignar(c, r)
        return c
    if caso == "Q4_HUERFANA":
        return a.regla(a.contrato())
    if caso == "Q5_PORCENTAJE_NO_POSITIVO":
        return a.clausula(a.contrato(), "PORCENTAJE_FIJO", 0)
    raise AssertionError(caso)


CASOS = ["Q1_DUPLICADA", "Q2_OWNER", "Q3_PERTENENCIA", "Q4_HUERFANA", "Q5_PORCENTAJE_NO_POSITIVO"]


@pytest.mark.parametrize("caso", CASOS)
def test_0357_bateria_sembrada_identifica_la_fila_y_bloquea(tx, caso):
    """AJ-TA-03: cada anomalia identifica la fila y es STOP; nada de DDL ni correccion."""
    tx.execute(REVERTIR_A_0356)
    clave = _sembrar(caso, tx)
    with pytest.raises(psycopg.errors.RaiseException) as exc:
        with tx.transaction():
            _cuerpo_tras_siembra(tx)
    msg = str(exc.value)
    assert "PRECHECK VINCULANTE: STOP" in msg and caso in msg and clave in msg, msg
    assert _uno(tx, "SELECT to_regclass('gapto.renta_revisiones')") is None
    assert _uno(tx, "SELECT to_regclass('gapto.ux_contratos__regla_renta')") is None


def test_0357_q5_porcentaje_negativo_tambien_bloquea(tx):
    tx.execute(REVERTIR_A_0356)
    a = Owner(tx)
    v = a.clausula(a.contrato(), "PORCENTAJE_FIJO", -1)
    with pytest.raises(psycopg.errors.RaiseException, match="Q5_PORCENTAJE_NO_POSITIVO") as exc:
        with tx.transaction():
            _cuerpo_tras_siembra(tx)
    assert v in str(exc.value)


def test_0357_q0_sin_visibilidad_global_no_es_limpio(tx):
    """Q0 (AJ-TA-03): si FORCE no se levanta, gapto_owner no ve los owners y el precheck NO se interpreta como limpio."""
    sin_visibilidad = "\n".join(l for l in cuerpo_0357().splitlines() if "NO FORCE ROW LEVEL SECURITY" not in l)
    assert sin_visibilidad.count("NO FORCE") == 0
    tx.execute(REVERTIR_A_0356)
    with pytest.raises(psycopg.errors.RaiseException, match="Q0 sin visibilidad global"):
        with tx.transaction():
            tx.execute(sin_visibilidad)


def test_0357_tras_el_vinculante_solo_queda_el_lock_explicito(tx):
    """La subtransaccion revierte el NO FORCE y libera su AccessExclusiveLock: solo el LOCK explicito protege."""
    parte1, _ = partes_0357()
    tx.execute(REVERTIR_A_0356)
    tx.execute(parte1)
    modos = tx.execute("SELECT c.relname, l.mode FROM pg_locks l JOIN pg_class c ON c.oid = l.relation "
                       "WHERE l.pid = pg_backend_pid() AND c.relname IN ('entidades', 'reglas_financieras') "
                       "ORDER BY 1, 2").fetchall()
    assert modos == [("entidades", "ShareRowExclusiveLock"), ("reglas_financieras", "ShareRowExclusiveLock")]
    assert _uno(tx, "SELECT bool_and(relforcerowsecurity) FROM pg_class WHERE oid IN ('gapto.entidades'::regclass, "
                    "'gapto.reglas_financieras'::regclass)") is True


# ------------------------------------------------------------------ ROT-TAD-01
def _diagnostico(conn) -> tuple[str, str]:
    """Ejecuta el diagnostico READ ONLY y devuelve (veredicto, recuentos) de su ultima fila."""
    texto = DIAGNOSTICO.read_text(encoding="utf-8")
    ultima = None
    with conn.cursor() as cur:
        cur.execute(texto)
        while True:
            if cur.description is not None:
                filas = cur.fetchall()
                if filas and filas[0][0] == "VEREDICTO":
                    ultima = filas[0]
            if not cur.nextset():
                break
    assert ultima is not None
    return ultima[1], ultima[2]


def test_rot_tad_01_ventana_a_el_vinculante_detecta_lo_que_entra_tras_el_diagnostico(tx):
    with psycopg.connect(_dsn(), autocommit=True) as diag:
        veredicto, recuentos = _diagnostico(diag)
    assert veredicto == "LIMPIO", recuentos
    tx.execute(REVERTIR_A_0356)
    huerfana = _sembrar("Q4_HUERFANA", tx)                   # llega DESPUES del diagnostico
    with pytest.raises(psycopg.errors.RaiseException, match="Q4_HUERFANA") as exc:
        with tx.transaction():
            _cuerpo_tras_siembra(tx)
    assert huerfana in str(exc.value)


def _escritor_bloqueado(dsn: str) -> str:
    """Intenta introducir una anomalia Q4 (entidad CONTRATO y regla huerfana) con lock_timeout; nunca confirma."""
    with psycopg.connect(dsn) as w:
        try:
            w.execute("SET lock_timeout = '400ms'")
            o = Owner.__new__(Owner)
            o.conn, o.id = w, str(uuid.uuid4())
            o._guc()
            w.execute("SET LOCAL ROLE gapto_owner")
            w.execute("INSERT INTO gapto.usuarios (id, email, nombre) VALUES (%s, %s, '0357w')",
                      (o.id, f"{uuid.uuid4()}@example.invalid"))
            o.regla(o.entidad("CONTRATO"))
            return "ESCRITA"
        except psycopg.errors.LockNotAvailable:
            return "BLOQUEADA"
        finally:
            w.rollback()


@pytest.mark.usefixtures("db")
def test_rot_tad_01_ventana_b_el_lock_impide_escribir_hasta_el_fin_del_ddl():
    dsn = _dsn()
    parte1, parte2 = partes_0357()
    with psycopg.connect(dsn) as mig:
        try:
            mig.execute(REVERTIR_A_0356)
            mig.execute(parte1)                                       # fin del precheck vinculante
            assert _escritor_bloqueado(dsn) == "BLOQUEADA"
            mig.execute(parte2)                                       # DDL completo, aun sin COMMIT
            assert _escritor_bloqueado(dsn) == "BLOQUEADA"
        finally:
            mig.rollback()


# ------------------------------------------------------------------ contrato fisico (base con 0357)
def _rev(conn, contrato, aniversario="2027-03-01", **campos) -> str:
    base = dict(id=str(uuid.uuid4()), contrato_entidad_id=contrato, aniversario=aniversario, decision="NO_APLICADA",
                renta_anterior=550, motivo="No se aplica")
    base.update(campos)
    cols = ", ".join(base)
    conn.execute(f"INSERT INTO gapto.renta_revisiones ({cols}) VALUES ({', '.join(['%s'] * len(base))})",
                 tuple(base.values()))
    return base["id"]


def _viola(conn, constraint: str, fn, *args, **kwargs) -> None:
    with pytest.raises(psycopg.errors.IntegrityError) as exc:
        with conn.transaction():
            fn(conn, *args, **kwargs)
    assert exc.value.diag.constraint_name == constraint, (exc.value.diag.constraint_name, str(exc.value))


@pytest.mark.usefixtures("cuerpo_aplicado")
def test_0357_combinaciones_admitidas_ad2_1_2(tx):
    a = Owner(tx)
    c, r = a.contrato_con_renta()
    v = a.version(r)
    aplic = dict(fecha_aviso_inquilino="2027-02-01", rige_desde="2027-03-01", regla_version_id=v, motivo=None)
    _rev(tx, c, "2027-03-01", decision="APLICADA", modo="INDICE", indice_porcentaje="2.4", renta_exacta="563.2",
         renta_propuesta=563, renta_aplicada=563, **aplic)
    _rev(tx, c, "2028-03-01", decision="APLICADA", modo="IMPORTE", renta_aplicada=570,
         **{**aplic, "rige_desde": "2028-03-01"})
    _rev(tx, c, "2029-03-01", decision="NO_APLICADA", modo="INDICE", indice_porcentaje="-0.8",
         renta_exacta="545.6", renta_propuesta=545, motivo="Indice negativo: la renta se mantiene")
    _rev(tx, c, "2030-03-01", decision="NO_APLICADA", motivo="No aplicar este año")
    assert _uno(tx, "SELECT count(*) FROM gapto.renta_revisiones WHERE contrato_entidad_id = %s", (c,)) == 4


@pytest.mark.parametrize("campos", [
    dict(decision="NO_APLICADA", modo="IMPORTE", renta_aplicada=560),                       # NO_APLICADA/IMPORTE
    dict(decision="APLICADA", renta_aplicada=560, fecha_aviso_inquilino="2027-02-01",
         rige_desde="2027-03-01", motivo=None),                                              # APLICADA con modo NULL
    dict(decision="APLICADA", modo="INDICE", indice_porcentaje="2.4", renta_exacta="563.2", renta_propuesta=563,
         renta_aplicada=563, fecha_aviso_inquilino="2027-02-01", rige_desde="2027-03-01", motivo=None),  # sin version
    dict(decision="NO_APLICADA", modo="INDICE", indice_porcentaje="-0.8"),                    # propuesta incompleta
    dict(decision="NO_APLICADA", modo="INDICE", indice_porcentaje="-0.8", renta_exacta="545.6", renta_propuesta=545,
         rige_desde="2027-03-01"),                                                           # NO_APLICADA con rige
], ids=["no_aplicada_importe", "aplicada_sin_modo", "aplicada_sin_version", "propuesta_incompleta",
        "no_aplicada_con_rige"])
@pytest.mark.usefixtures("cuerpo_aplicado")
def test_0357_combinaciones_rechazadas(tx, campos):
    a = Owner(tx)
    c, _ = a.contrato_con_renta()
    _viola(tx, "ck_renta_revisiones__combinacion", _rev, c, **campos)


@pytest.mark.usefixtures("cuerpo_aplicado")
def test_0357_motivo_obligatorio_en_no_aplicada_y_rectificacion(tx):
    a = Owner(tx)
    c, _ = a.contrato_con_renta()
    _viola(tx, "ck_renta_revisiones__motivo", _rev, c, motivo=None)
    _viola(tx, "ck_renta_revisiones__motivo", _rev, c, motivo="   ")
    original = _rev(tx, c)
    _viola(tx, "ck_renta_revisiones__motivo", _rev, c, rectifica_a_id=original, motivo=None)


@pytest.mark.usefixtures("cuerpo_aplicado")
def test_0357_una_original_por_aniversario_y_cadena_lineal(tx):
    a = Owner(tx)
    c, _ = a.contrato_con_renta()
    otro, _ = a.contrato_con_renta()
    original = _rev(tx, c)
    _viola(tx, "ux_renta_revisiones__original_por_aniversario", _rev, c)
    rect = _rev(tx, c, rectifica_a_id=original, motivo="Indice mal tecleado")
    _viola(tx, "uq_renta_revisiones__rectifica", _rev, c, rectifica_a_id=original, motivo="Otra")
    _viola(tx, "fk_renta_revisiones__rectifica_mismo_contrato_aniversario", _rev, otro, rectifica_a_id=rect,
           motivo="De otro contrato")
    _viola(tx, "fk_renta_revisiones__rectifica_mismo_contrato_aniversario", _rev, c, "2028-03-01",
           rectifica_a_id=rect, motivo="De otro aniversario")
    _viola(tx, "ck_renta_revisiones__no_se_rectifica_a_si_misma", _rev, c, id=(i := str(uuid.uuid4())),
           rectifica_a_id=i, motivo="A si misma")


@pytest.mark.usefixtures("cuerpo_aplicado")
def test_0357_propuesta_no_supera_exacta_salvo_receptor_y_grupo_completo(tx):
    a = Owner(tx)
    c, _ = a.contrato_con_renta()
    g, _ = a.contrato_con_renta()
    _viola(tx, "ck_renta_revisiones__propuesta_no_supera_exacta", _rev, c, modo="INDICE", indice_porcentaje="2.4",
           renta_exacta="563.2", renta_propuesta=564)
    tope = str(uuid.uuid4())
    a._guc()
    tx.execute("INSERT INTO gapto.contrato_topes_renta (id, contrato_entidad_id, receptor_contrato_entidad_id, "
               "importe_maximo, vigente_desde) VALUES (%s, %s, %s, 600, '2026-03-01')", (tope, c, g))
    grupo = str(uuid.uuid4())
    totales = dict(grupo_revision_id=grupo, tope_id=tope, total_anterior_grupo=650, total_exacto_grupo="665.6",
                   total_nuevo_grupo=665)
    # SAAV 2,4 % (AD2 §1.3): TOPADO 614,40 -> 600; RECEPTOR exacta 51,20 y propuesta 65 (> exacta, admitido).
    _rev(tx, c, modo="INDICE", indice_porcentaje="2.4", renta_exacta="614.4", renta_propuesta=600, rol_tope="TOPADO",
         renta_anterior=600, **totales)
    _rev(tx, g, modo="INDICE", indice_porcentaje="2.4", renta_exacta="51.2", renta_propuesta=65, rol_tope="RECEPTOR",
         renta_anterior=50, **totales)
    _viola(tx, "uq_renta_revisiones__grupo_rol", _rev, g, "2028-03-01", rol_tope="RECEPTOR", **totales)
    _viola(tx, "ck_renta_revisiones__grupo_completo", _rev, g, "2029-03-01", grupo_revision_id=str(uuid.uuid4()))


@pytest.mark.usefixtures("cuerpo_aplicado")
def test_0357_rige_desde_dia_1_y_no_antes_del_aniversario(tx):
    a = Owner(tx)
    c, r = a.contrato_con_renta()
    v = a.version(r)
    comun = dict(decision="APLICADA", modo="IMPORTE", renta_aplicada=570, fecha_aviso_inquilino="2027-01-10",
                 regla_version_id=v, motivo=None)
    _viola(tx, "ck_renta_revisiones__rige_desde", _rev, c, rige_desde="2027-03-15", **comun)
    _viola(tx, "ck_renta_revisiones__rige_desde", _rev, c, rige_desde="2027-02-01", **comun)
    _rev(tx, c, rige_desde="2027-04-01", **comun)


@pytest.mark.usefixtures("cuerpo_aplicado")
def test_0357_historico_append_only_incluso_para_el_propietario(tx):
    a = Owner(tx)
    c, _ = a.contrato_con_renta()
    rid = _rev(tx, c)
    for sql in ("UPDATE gapto.renta_revisiones SET motivo = 'otro' WHERE id = %s",
                "DELETE FROM gapto.renta_revisiones WHERE id = %s"):
        with pytest.raises(psycopg.errors.RaiseException, match="append-only"):
            with tx.transaction():
                tx.execute(sql, (rid,))


@pytest.mark.usefixtures("cuerpo_aplicado")
def test_0357_tope_receptor_exclude_y_solo_cierre(tx):
    a = Owner(tx)
    c, _ = a.contrato_con_renta()
    g, _ = a.contrato_con_renta()
    h, _ = a.contrato_con_renta()

    def tope(conn, contrato, receptor, desde="2026-03-01", hasta=None):
        conn.execute("INSERT INTO gapto.contrato_topes_renta (contrato_entidad_id, receptor_contrato_entidad_id, "
                     "importe_maximo, vigente_desde, vigente_hasta) VALUES (%s, %s, 600, %s, %s) RETURNING id",
                     (contrato, receptor, desde, hasta))

    _viola(tx, "ck_contrato_topes_renta__receptor_distinto", tope, c, c)
    tid = _uno(tx, "INSERT INTO gapto.contrato_topes_renta (contrato_entidad_id, receptor_contrato_entidad_id, "
                   "importe_maximo, vigente_desde) VALUES (%s, %s, 600, '2026-03-01') RETURNING id", (c, g))
    with pytest.raises(psycopg.errors.ExclusionViolation) as e1:
        with tx.transaction():
            tope(tx, c, h, "2027-01-01")
    assert e1.value.diag.constraint_name == "ex_contrato_topes_renta__contrato"
    with pytest.raises(psycopg.errors.ExclusionViolation) as e2:
        with tx.transaction():
            tope(tx, h, g, "2027-01-01")
    assert e2.value.diag.constraint_name == "ex_contrato_topes_renta__receptor"
    for sql, params in (("UPDATE gapto.contrato_topes_renta SET importe_maximo = 610 WHERE id = %s", (tid,)),
                        ("UPDATE gapto.contrato_topes_renta SET vigente_hasta = '2026-02-01' WHERE id = %s", (tid,)),
                        ("DELETE FROM gapto.contrato_topes_renta WHERE id = %s", (tid,))):
        with pytest.raises(psycopg.errors.RaiseException):
            with tx.transaction():
                tx.execute(sql, params)
    tx.execute("UPDATE gapto.contrato_topes_renta SET vigente_hasta = '2027-02-28' WHERE id = %s", (tid,))
    for sql in ("UPDATE gapto.contrato_topes_renta SET vigente_hasta = NULL WHERE id = %s",
                "UPDATE gapto.contrato_topes_renta SET vigente_hasta = '2027-06-30' WHERE id = %s"):
        with pytest.raises(psycopg.errors.RaiseException, match="ya esta cerrado"):
            with tx.transaction():
                tx.execute(sql, (tid,))
    tope(tx, c, h, "2027-03-01")                                   # tras el cierre, un tope nuevo sin solape


@pytest.mark.usefixtures("cuerpo_aplicado")
def test_0357_privilegios_de_runtime(tx):
    a = Owner(tx)
    c, _ = a.contrato_con_renta()
    g, _ = a.contrato_con_renta()
    rid = _rev(tx, c)
    tid = _uno(tx, "INSERT INTO gapto.contrato_topes_renta (contrato_entidad_id, receptor_contrato_entidad_id, "
                   "importe_maximo, vigente_desde) VALUES (%s, %s, 600, '2026-03-01') RETURNING id", (c, g))
    tx.execute("SET LOCAL ROLE gapto_runtime")
    for sql, params in (("UPDATE gapto.renta_revisiones SET motivo = 'x' WHERE id = %s", (rid,)),
                        ("DELETE FROM gapto.renta_revisiones WHERE id = %s", (rid,)),
                        ("UPDATE gapto.contrato_topes_renta SET importe_maximo = 1 WHERE id = %s", (tid,)),
                        ("DELETE FROM gapto.contrato_topes_renta WHERE id = %s", (tid,))):
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            with tx.transaction():
                tx.execute(sql, params)
    assert _uno(tx, "SELECT count(*) FROM gapto.renta_revisiones WHERE id = %s", (rid,)) == 1
    tx.execute("UPDATE gapto.contrato_topes_renta SET vigente_hasta = '2027-02-28' WHERE id = %s", (tid,))
    _rev(tx, c, "2028-03-01")                                       # INSERT si


@pytest.mark.usefixtures("cuerpo_aplicado")
def test_0357_rls_por_owner_y_receptor_del_mismo_owner(tx):
    a, b = Owner(tx), Owner(tx)
    ca, _ = a.contrato_con_renta()
    cb, _ = b.contrato_con_renta()
    a._guc()
    tx.execute("SET LOCAL ROLE gapto_runtime")
    rid = _rev(tx, ca)
    with pytest.raises(psycopg.errors.InsufficientPrivilege):        # receptor de otro owner: WITH CHECK
        with tx.transaction():
            tx.execute("INSERT INTO gapto.contrato_topes_renta (contrato_entidad_id, receptor_contrato_entidad_id, "
                       "importe_maximo, vigente_desde) VALUES (%s, %s, 600, '2026-03-01')", (ca, cb))
    with pytest.raises(psycopg.errors.InsufficientPrivilege):        # revision en un contrato ajeno
        with tx.transaction():
            _rev(tx, cb)
    b._guc()
    assert _uno(tx, "SELECT count(*) FROM gapto.renta_revisiones WHERE id = %s", (rid,)) == 0


@pytest.mark.usefixtures("cuerpo_aplicado")
def test_0357_unique_parcial_de_regla_renta_y_check_del_porcentaje(tx):
    a = Owner(tx)
    c1, r = a.contrato_con_renta()
    c2 = a.contrato()
    with pytest.raises(psycopg.errors.UniqueViolation) as exc:
        with tx.transaction():
            a.asignar(c2, r)
    assert exc.value.diag.constraint_name == "ux_contratos__regla_renta"
    a.contrato()
    a.contrato()                                                    # varios contratos sin renta: NULL no choca
    _viola(tx, CK_PCT, lambda conn: a.clausula(a.contrato(), "PORCENTAJE_FIJO", 0))
    _viola(tx, CK_PCT, lambda conn: a.clausula(a.contrato(), "PORCENTAJE_FIJO", -1))
    a.clausula(a.contrato(), "IPC", None)                           # IPC sin porcentaje: NULL por modo


# ------------------------------------------------------------------ fichero
def test_0357_fichero_forma_y_decision_10e():
    texto = MIGRATION.read_text(encoding="utf-8")
    assert texto.count("\nBEGIN;\n") == 1 and texto.count("\nCOMMIT;\n") == 1
    assert "5c8d6a6c4c7b38e0bac8c603a074d147b5216d05c89457c7c2332a68ca95b04f" in texto
    assert "«Sí, solo en local\n--   (Recomendado)»" in texto
    cuerpo = cuerpo_0357()
    lock = ("LOCK TABLE gapto.contratos, gapto.entidades, gapto.reglas_financieras, "
            "gapto.contrato_revision_renta_versiones\n    IN SHARE ROW EXCLUSIVE MODE;")
    assert cuerpo.count(lock) == 1
    assert cuerpo.index(lock) < cuerpo.index("NO FORCE ROW LEVEL SECURITY") < cuerpo.index(MARCA) < cuerpo.index(
        "CREATE UNIQUE INDEX ux_contratos__regla_renta")
    assert cuerpo.count("ERRCODE = 'G0357'") == 2 and cuerpo.count("WHEN SQLSTATE 'G0357'") == 1
    for prohibido in ("SECURITY DEFINER", "SET search_path", "INSERT INTO", "UPDATE gapto", "DELETE FROM",
                      "TRUNCATE", "DROP ", "regla_id uuid", "BYPASSRLS"):
        assert prohibido not in cuerpo, prohibido


def test_0357_registrada_en_el_runner_y_no_en_envdev():
    """Decision 17bl-4: run_clean_room (>= 0.25.0) declara 0357 (contrato, huellas, tests exigidos); ENV-DEV no la conoce."""
    runner = (RAIZ / "scripts" / "postgres" / "run_clean_room.py").read_text(encoding="utf-8")
    assert 'CONTRATOS_POR_HEAD = {' in runner and '"0357": CONTRATO_0357_PROVISIONAL,' in runner
    assert 'HUELLAS_D111_POR_HEAD["0357"] = HUELLAS_D111_0357_PROVISIONAL' in runner
    assert '"0356", "0357")' in runner                                  # HEADS_QUE_EXIGEN_REFERENCIA_D111
    assert '"test_055_f06_04b_0357_revision_renta"' in runner            # TESTS_EXIGIDOS_POR_HEAD["0357"]
    boot = (RAIZ / "scripts" / "dev" / "bootstrap_dev_db.py").read_text(encoding="utf-8")
    assert "0357" not in boot


@pytest.mark.usefixtures("cuerpo_aplicado")
def test_0357_d099_version_y_tope_ajenos_rechazados_por_el_with_check(tx):
    """D-099 (test_026 G5): una FK no ve RLS; el WITH CHECK de renta_revisiones valida regla_version_id y tope_id
    (del mismo owner y, el tope, del mismo contrato como topado o receptor)."""
    a, b = Owner(tx), Owner(tx)
    ca, ra = a.contrato_con_renta()
    cb, rb = b.contrato_con_renta()
    gb, _ = b.contrato_con_renta()
    vb = b.version(rb)
    tope_b, tope_a = str(uuid.uuid4()), str(uuid.uuid4())
    b._guc()
    tx.execute("INSERT INTO gapto.contrato_topes_renta (id, contrato_entidad_id, receptor_contrato_entidad_id, "
               "importe_maximo, vigente_desde) VALUES (%s, %s, %s, 600, '2026-03-01')", (tope_b, cb, gb))
    ga, _ = a.contrato_con_renta()
    otro, _ = a.contrato_con_renta()
    a._guc()
    tx.execute("INSERT INTO gapto.contrato_topes_renta (id, contrato_entidad_id, receptor_contrato_entidad_id, "
               "importe_maximo, vigente_desde) VALUES (%s, %s, %s, 600, '2026-03-01')", (tope_a, ga, otro))
    tx.execute("SET LOCAL ROLE gapto_runtime")
    aplic = dict(decision="APLICADA", modo="IMPORTE", renta_aplicada=570, fecha_aviso_inquilino="2027-02-01",
                 rige_desde="2027-03-01", motivo=None)
    with pytest.raises(psycopg.errors.InsufficientPrivilege):        # version de una regla de otro owner
        with tx.transaction():
            _rev(tx, ca, regla_version_id=vb, **aplic)
    totales = dict(grupo_revision_id=str(uuid.uuid4()), total_anterior_grupo=650, total_exacto_grupo="665.6",
                   total_nuevo_grupo=665, modo="INDICE", indice_porcentaje="2.4", renta_exacta="614.4",
                   renta_propuesta=600, rol_tope="TOPADO", renta_anterior=600)
    with pytest.raises(psycopg.errors.InsufficientPrivilege):        # tope de otro owner
        with tx.transaction():
            _rev(tx, ca, tope_id=tope_b, **totales)
    with pytest.raises(psycopg.errors.InsufficientPrivilege):        # tope propio de OTRO contrato
        with tx.transaction():
            _rev(tx, ca, tope_id=tope_a, **totales)
    _rev(tx, ga, tope_id=tope_a, **totales)                         # control positivo: su propio tope


# ------------------------------------------------------------------ huella D-111 del head LOCAL 0357 (L-06-A1)
from sucesora_0357 import HUELLA_D111_0357_LOCAL, head_0357  # noqa: E402  (fuente unica, tests/database)


def test_0357_huella_d111_current(db):
    if not head_0357(db):
        pytest.skip("la base no tiene la 0357 (head 0356)")
    sql = (RAIZ / "scripts" / "postgres" / "huellas_d111.sql").read_text(encoding="utf-8")
    cursor = db.execute(sql)
    observadas = dict(zip([d.name for d in cursor.description], cursor.fetchone()))
    assert {k: observadas[k] for k in HUELLA_D111_0357_LOCAL} == HUELLA_D111_0357_LOCAL
