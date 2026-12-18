# ============================================================
# GAPTO MOBILE 2027
# Fichero: test_352_f06_04a_m2_b8_terminacion.py
# Ruta: tests/api/test_352_f06_04a_m2_b8_terminacion.py
# Descripcion: F06-04a M2 B8 (mandato 56f7f138…): W6 terminacion (contrato F06-04 E2 §5 W6; T5 ops 4 y 6; paquete RN
#   v1.1 T-1..T-6; adenda A2 r1 A2-05; DICTAMEN_M2_LOCK_PERIODO AJ-1). Escena: renta 380,00 del 01-12-2026 al
#   30-06-2027 (b3.M). Casos de A1-01: A (posterior ABIERTA congelada sin realidad), B (posterior no congelada: se
#   cancela), C (realidad posterior: T-1), D (anterior parcial: sigue cobrable), E (ultimo mes congelado compatible) y el
#   MIXTO de A2-05 (ROLLBACK que revierte tambien las cancelaciones legitimas); T-2 (ultimo mes congelado incompatible);
#   T-3 / AJ-3 sin carrera (mes posterior cerrado con el mes de la operacion abierto; version vigente REABIERTO frente a
#   una anterior CERRADO); version futura; T-4 (VERSION_YA_CERRADA por cerrar_vigencia); T-6; fin real futuro,
#   confirmacion, motivo y replay. La carrera F y W6 ∥ INSERT de cierre van en la bateria serial (AJ-3).
#   Caso A: hoy no es representable por la API (una prevision ABIERTA congelada SIN realidad posterior solo nace como
#   complementaria, que comparte mes con una canonica cobrada -> T-1); se fuerza `recalculo_automatico=false` como
#   owner para ejercer la guarda T-5 (M-REN-T-5), y se declara.
# Version: 0.1.0 (F06-04a M2 B8)
# ============================================================

from __future__ import annotations

import ast
import datetime as dt
import decimal
import pathlib
import uuid

import f06_02_03_helpers as c
import test_342_f06_04a_m2_b3_cobro as b3
import vs01_api_helpers as h

D = decimal.Decimal
RAIZ = pathlib.Path(__file__).resolve().parents[2]
DIC, ENE, FEB, MAR, ABR = (dt.date(2026, 12, 1), dt.date(2027, 1, 1), dt.date(2027, 2, 1), dt.date(2027, 3, 1),
                           dt.date(2027, 4, 1))
URL = "/v1/alquileres/terminacion"


def terminar(cli, m, fin: str, *, motivo="Se va antes", confirmada=True, intencion=None):
    cuerpo = {"intencion_id": str(intencion or uuid.uuid4()), "contrato_id": str(m.kid), "fecha_fin_real": fin,
              "motivo": motivo, "confirmada": confirmada}
    return cli.post(URL, json=cuerpo, headers=h.AUTH)


def estados(m) -> dict[dt.date, list[tuple[str, str]]]:
    salida: dict = {}
    for f, est, imp in m.q("SELECT p.fecha_objetivo_regla, p.estado, p.importe_esperado FROM gapto.previsiones p "
                           "JOIN gapto.regla_versiones v ON v.id = p.regla_version_id WHERE v.regla_id = %s "
                           "ORDER BY 1, p.created_at", (m.regla,)):
        salida.setdefault(f, []).append((est, str(D(imp).quantize(D("0.01")))))
    return salida


def fin_real(m):
    return c.uno(m.owner, "SELECT fecha_fin_real FROM gapto.contratos WHERE entidad_id = %s", (m.kid,))


def cierre(owner, desde: dt.date, hasta: dt.date, *, estado="CERRADO", version=1, reemplaza=None) -> uuid.UUID:
    cid = uuid.uuid4()
    h.como_owner(owner, "INSERT INTO gapto.cierres_mensuales (id, owner_user_id, periodo_desde, periodo_hasta, "
                        "cerrado_at, criterio, origen_cierre, metodologia_version, estado, version_cierre, "
                        "reemplaza_cierre_id, reabierto_at) VALUES (%s, %s, %s, %s, now(), 'CAJA', 'CALCULADO_2027', "
                        "'test-b8', %s, %s, %s, %s)",
                 (cid, owner, desde, hasta, estado, version, reemplaza,
                  dt.datetime.now(dt.timezone.utc) if estado == "REABIERTO" else None))
    return cid


def congelar(m, objetivo: dt.date) -> None:
    """Solo caso A / MIXTO: fuerza la congelacion de una prevision ABIERTA (no representable por la API sin realidad)."""
    h.como_owner(m.owner, "UPDATE gapto.previsiones p SET recalculo_automatico = false FROM gapto.regla_versiones v "
                          "WHERE v.id = p.regla_version_id AND v.regla_id = %s AND p.fecha_objetivo_regla = %s",
                 (m.regla, objetivo))


def rechazo(r, codigo):
    assert r.status_code in (409, 422) and r.json()["codigo"] == codigo, r.text


# ------------------------------------------------------------------ B, T-6 y estado final
def test_b_posteriores_no_congeladas_se_cancelan_y_el_contrato_queda_terminado():
    m = b3.M()
    cli = m.cliente("2027-03-01T10:00:00")
    rv0 = c.uno(m.owner, "SELECT row_version FROM gapto.entidades WHERE id = %s", (m.kid,))
    r = terminar(cli, m, "2027-02-28")
    assert r.status_code == 200, r.text
    e = estados(m)
    assert e[FEB] == [("ABIERTA", "380.00")]                                     # ultimo mes completo (fin de mes)
    assert all(v == [("CANCELADA", "380.00")] for f, v in e.items() if f > FEB)  # B: canceladas
    assert fin_real(m) == dt.date(2027, 2, 28)
    assert c.uno(m.owner, "SELECT regla_renta_id FROM gapto.contratos WHERE entidad_id = %s", (m.kid,)) == m.regla  # T-6
    assert c.uno(m.owner, "SELECT estado_documental FROM gapto.contratos WHERE entidad_id = %s", (m.kid,)) == "FORMALIZADO"
    assert c.uno(m.owner, "SELECT vigente_hasta FROM gapto.regla_versiones WHERE regla_id = %s", (m.regla,)) == \
        dt.date(2027, 2, 28)
    assert c.uno(m.owner, "SELECT row_version FROM gapto.entidades WHERE id = %s", (m.kid,)) == rv0 + 1


def test_fin_el_15_ajusta_el_ultimo_mes_a_medio_mes():
    m = b3.M()
    cli = m.cliente("2027-03-01T10:00:00")
    assert terminar(cli, m, "2027-02-15").status_code == 200
    assert estados(m)[FEB] == [("ABIERTA", "190.00")]
    assert c.uno(m.owner, "SELECT importe_override FROM gapto.regla_excepciones WHERE regla_id = %s AND "
                          "fecha_objetivo = %s", (m.regla, FEB)) == D("190.0000")


# ------------------------------------------------------------------ C y D
def test_c_realidad_posterior_rechaza_con_t1_y_no_cambia_nada():
    m = b3.M()
    cli = m.cliente("2027-03-01T10:00:00")
    b3.ok(m.cobrar(cli, m.prevision(MAR), m.comp, "100.00", "2027-03-01"))
    antes = c.huella()
    rechazo(terminar(cli, m, "2027-02-28"), "TERMINACION_CON_COBROS_POSTERIORES")
    assert c.huella() == antes


def test_d_anterior_parcial_sigue_cobrable_tras_terminar():
    m = b3.M()
    cli = m.cliente("2027-03-01T10:00:00")
    b3.ok(m.cobrar(cli, m.prevision(ENE), m.comp, "100.00", "2027-01-10"))
    assert terminar(cli, m, "2027-02-28").status_code == 200
    assert m.prevision_estado(m.prevision(ENE))[0] == "ABIERTA"
    b3.ok(m.cobrar(cli, m.prevision(ENE), m.comp, "280.00", "2027-03-01"))   # D: se completa despues
    assert m.prevision_estado(m.prevision(ENE)) == ("REALIZADA", False, "380.00")


# ------------------------------------------------------------------ A, MIXTO, E y T-2
def test_a_posterior_abierta_congelada_sin_realidad():
    m = b3.M()
    cli = m.cliente("2027-03-01T10:00:00")
    congelar(m, ABR)
    antes = c.huella()
    rechazo(terminar(cli, m, "2027-02-28"), "TERMINACION_MES_CONGELADO")
    assert c.huella() == antes


def test_mixto_rollback_revierte_tambien_las_cancelaciones_legitimas():
    # Posteriores mixtas: MAR no congelada (cancelable) y ABR congelada -> rechazo y NADA cancelado ni cerrado.
    m = b3.M()
    cli = m.cliente("2027-03-01T10:00:00")
    congelar(m, ABR)
    antes, e0 = c.huella(), estados(m)
    rechazo(terminar(cli, m, "2027-02-28"), "TERMINACION_MES_CONGELADO")
    assert c.huella() == antes and estados(m) == e0 and fin_real(m) is None
    assert c.uno(m.owner, "SELECT vigente_hasta FROM gapto.regla_versiones WHERE regla_id = %s", (m.regla,)) is None


def test_e_ultimo_mes_congelado_compatible_no_se_rechaza():
    m = b3.M()
    cli = m.cliente("2027-03-01T10:00:00")
    b3.ok(m.cobrar(cli, m.prevision(FEB), m.comp, "100.00", "2027-02-10"))     # FEB congelada, esperado 380 = 380
    assert terminar(cli, m, "2027-02-28").status_code == 200
    assert estados(m)[FEB] == [("ABIERTA", "380.00")]


def test_t2_ultimo_mes_congelado_incompatible():
    m = b3.M()
    cli = m.cliente("2027-03-01T10:00:00")
    b3.ok(m.cobrar(cli, m.prevision(FEB), m.comp, "100.00", "2027-02-10"))     # congelada a 380; fin el 15 -> 190
    antes = c.huella()
    rechazo(terminar(cli, m, "2027-02-15"), "TERMINACION_MES_CONGELADO")
    assert c.huella() == antes


# ------------------------------------------------------------------ T-3 (AJ-1 / AJ-3 sin carrera)
def test_t3_mes_posterior_cerrado_con_el_mes_de_la_operacion_abierto():
    m = b3.M()
    cli = m.cliente("2027-03-01T10:00:00")
    cierre(m.owner, ABR, dt.date(2027, 4, 30))                                  # FEB (mes del fin) abierto
    antes = c.huella()
    r = terminar(cli, m, "2027-02-28")
    rechazo(r, "CONTRATO_PERIODO_CERRADO")
    assert r.json()["detalle"]["meses"] == ["2027-04-01"] and c.huella() == antes


def test_t3_version_vigente_reabierto_frente_a_anterior_cerrado_no_bloquea():
    m = b3.M()
    cli = m.cliente("2027-03-01T10:00:00")
    v1 = cierre(m.owner, ABR, dt.date(2027, 4, 30))
    cierre(m.owner, ABR, dt.date(2027, 4, 30), estado="REABIERTO", version=2, reemplaza=v1)
    assert terminar(cli, m, "2027-02-28").status_code == 200


def test_t3_y_al_reves_vigente_cerrado_frente_a_anterior_reabierto_bloquea():
    m = b3.M()
    cli = m.cliente("2027-03-01T10:00:00")
    v1 = cierre(m.owner, MAR, dt.date(2027, 3, 31), estado="REABIERTO")
    cierre(m.owner, MAR, dt.date(2027, 3, 31), estado="CERRADO", version=2, reemplaza=v1)
    rechazo(terminar(cli, m, "2027-02-28"), "CONTRATO_PERIODO_CERRADO")


# ------------------------------------------------------------------ version futura, T-4 y entradas
def test_version_futura_rechaza():
    from app.core.contexto import ContextoOperacion
    from app.core.modelos_prevision import CALENDARIO, FECHA_ANCLA, IMPORTE_FIJO, MENSUAL, Cadencia, DatosVersionRegla
    from app.services.reglas_service import ReglasService
    import f05_01_helpers as fh
    m = b3.M()
    cli = m.cliente("2027-03-01T10:00:00")
    actual = c.uno(m.owner, "SELECT id FROM gapto.regla_versiones WHERE regla_id = %s", (m.regla,))
    cat = c.uno(m.owner, "SELECT categoria_id FROM gapto.regla_versiones WHERE id = %s", (actual,))
    rv = c.uno(m.owner, "SELECT row_version FROM gapto.reglas_financieras WHERE id = %s", (m.regla,))
    ReglasService(fh.unidad()).crear_version(
        ContextoOperacion.de_usuario(m.owner, request_id=uuid.uuid4()), regla_id=m.regla, regla_row_version_esperada=rv,
        version=DatosVersionRegla(version_id=uuid.uuid4(), vigente_desde=ABR, vigente_hasta=None,
                                  tipo_hecho_codigo="INGRESO", flujo_tesoreria_esperado="ENTRADA", moneda="EUR",
                                  fecha_modo=FECHA_ANCLA, importe_modo=IMPORTE_FIJO, presupuestable=True,
                                  cadencia=Cadencia(MENSUAL, 1, CALENDARIO), categoria_id=cat, importe_fijo=D("400.00")),
        cerrar_version_id=actual, cerrar_vigente_hasta=dt.date(2027, 3, 31))
    antes = c.huella()
    rechazo(terminar(cli, m, "2027-02-28"), "TERMINACION_CON_VERSION_FUTURA")
    assert c.huella() == antes


def test_entradas_fin_futuro_confirmacion_motivo_y_ya_terminado():
    m = b3.M()
    cli = m.cliente("2027-03-01T10:00:00")
    antes = c.huella()
    rechazo(terminar(cli, m, "2027-03-31"), "FIN_REAL_FUTURO")
    rechazo(terminar(cli, m, "2027-02-28", confirmada=False), "CONFIRMACION_REQUERIDA")
    rechazo(terminar(cli, m, "2027-02-28", motivo="  "), "MOTIVO_AUSENTE")
    assert c.huella() == antes
    assert terminar(cli, m, "2027-02-28").status_code == 200
    rechazo(terminar(cli, m, "2027-01-31"), "CONTRATO_NO_VIGENTE")


def test_replay_identico_e_incompatible():
    m = b3.M()
    cli = m.cliente("2027-03-01T10:00:00")
    iid = uuid.uuid4()
    assert terminar(cli, m, "2027-02-28", intencion=iid).status_code == 200
    antes = c.huella()
    r = terminar(cli, m, "2027-02-28", intencion=iid)
    assert r.status_code == 200 and r.json()["idempotente"] is True and c.huella() == antes
    rechazo(terminar(cli, m, "2027-01-31", intencion=iid), "IDENTIDAD_REUTILIZADA_CON_OTRA_INTENCION")


# ------------------------------------------------------------------ estatico: orden AJ-1 y matriz
def _orden(funcion: str) -> list[str]:
    arbol = ast.parse((RAIZ / "backend/app/alquileres/terminacion.py").read_text(encoding="utf-8"))
    fn = next(n for n in ast.walk(arbol) if isinstance(n, ast.FunctionDef) and n.name == funcion)
    llamadas = [(n.lineno, n.col_offset, n.func.attr if isinstance(n.func, ast.Attribute) else getattr(n.func, "id", ""))
                for n in ast.walk(fn) if isinstance(n, ast.Call)]
    return [x for _, _, x in sorted(llamadas)]


def test_aj1_orden_contrato_cierres_periodos_regla_previsiones():
    o = _orden("_terminar_contrato")
    claves = ["bloquear_contrato_fu", "exigir_read_committed", "tomar_advisory_cierres", "foto_previsiones",
              "meses_cerrados", "bloquear_regla_fu", "cerrar_vigencia", "recalcular_futuras", "actualizar_contrato"]
    pos = [o.index(k) for k in claves]
    assert pos == sorted(pos), list(zip(claves, pos))
    assert o.count("tomar_advisory_cierres") == 1 and o.count("bloquear_regla_fu") == 1
