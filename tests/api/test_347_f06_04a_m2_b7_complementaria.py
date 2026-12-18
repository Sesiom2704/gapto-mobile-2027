# ============================================================
# GAPTO MOBILE 2027
# Fichero: test_347_f06_04a_m2_b7_complementaria.py
# Ruta: tests/api/test_347_f06_04a_m2_b7_complementaria.py
# Descripcion: F06-04a M2 B7 (mandato 56f7f138…), parte independiente del «lock de periodo» (STOP parcial
#   STOP_F06-04_M2_B7B8_LOCK_PERIODO_v1.0.md): `PrevisionesService.materializar_complementaria` (adenda A2 r1 A2-03,
#   RN-02b; T5 op 6 (a)/(e); D-7q-14 a). Escena: renta 380,00 con ultimo dia el 15-01-2027 (medio mes de enero 190,00,
#   R-03/R-06b) y la canonica de enero CONGELADA por un cobro.
#   - Identidad: uuid5(NS fijo, "{regla}|{fecha ISO}|complementaria_medio_mes"), NS literal aqui y en el codigo.
#   - Congelacion desde el INSERT (recalculo_automatico=false) y vinculo con la regla (version y fecha de la canonica).
#   - Canonica intacta: prevision_por_identidad y generar_calendario siguen devolviendo la canonica; regenerar no crea
#     ni duplica; el medio mes no se aplica dos veces; recalcular_futuras no la regobierna.
#   - Lectura: los lectores autorizados muestran las dos filas, cada una con su pendiente (R-11 por prevision).
#   - Ciclo de vida: replay compatible (idempotente, 0 filas) e incompatible (IDENTIDAD_REUTILIZADA); cobro W2 y
#     perdon W4 legitimos; GR la protege (vincular generico -> PREVISION_DE_RENTA).
#   - Huella: sin hechos, tesoreria ni posiciones durante su materializacion.
#   - Empate de created_at: imposible por construccion (la complementaria exige created_at de la canonica < now()
#     bajo el lock; si no, ConjuntoCambiado y reintento completo): caso forzado con la canonica en el futuro.
#   Pendiente de la decision del STOP: el orquestador W5 (app.alquileres.prorroga), la carrera de dos prorrogas (B9)
#   y la terminacion con la complementaria abierta/resuelta (B8).
# Version: 0.1.0 (F06-04a M2 B7)
# ============================================================

from __future__ import annotations

import datetime as dt
import decimal
import pathlib
import uuid

import f05_01_helpers as fh
import f06_02_03_helpers as c
import test_342_f06_04a_m2_b3_cobro as b3
import vs01_api_helpers as h

D = decimal.Decimal
RAIZ = pathlib.Path(__file__).resolve().parents[2]
ENE = dt.date(2027, 1, 1)
NS = uuid.UUID("6f1d3c2a-8b4e-5a7f-9c0d-1e2f3a4b5c6d")


def id_esperado(regla, fecha) -> uuid.UUID:
    return uuid.uuid5(NS, f"{regla}|{fecha.isoformat()}|complementaria_medio_mes")


def escena(*, cobro: str | None = "190.00"):
    m = b3.M(importe="380.00", fin="2027-01-15")
    cli = m.cliente("2027-01-10T10:00:00")
    canonica = canonica_de(m)
    if cobro:
        b3.ok(m.cobrar(cli, canonica, m.comp, cobro, "2027-01-10"))
    return m, cli, canonica


def canonica_de(m) -> uuid.UUID:
    return c.uno(m.owner, "SELECT p.id FROM gapto.previsiones p JOIN gapto.regla_versiones v ON v.id = p.regla_version_id "
                          "WHERE v.regla_id = %s AND p.fecha_objetivo_regla = %s ORDER BY p.created_at, p.id LIMIT 1",
                 (m.regla, ENE))


def complementaria(m, importe="190.00"):
    """Codigo del ErrorMotor o el resultado."""
    from app.core.contexto import ContextoOperacion
    from app.core.errores import ErrorMotor
    from app.services.previsiones_service import PrevisionesService
    try:
        return PrevisionesService(fh.unidad()).materializar_complementaria(
            ContextoOperacion.de_usuario(m.owner, request_id=uuid.uuid4()),
            regla_id=m.regla, fecha_objetivo=ENE, importe=D(importe))
    except ErrorMotor as exc:
        return exc.codigo.value, (exc.contexto_extra or {}).get("motivo")


def fila(m, pid):
    return m.q("SELECT estado, recalculo_automatico, importe_esperado, regla_version_id, fecha_objetivo_regla, "
               "motivo_ajuste FROM gapto.previsiones WHERE id = %s", (pid,))[0]


def realidad(owner) -> tuple:
    return tuple(c.uno(owner, f"SELECT count(*) FROM gapto.{t}") for t in (
        "hechos_financieros", "movimientos_tesoreria", "derechos_obligaciones_financieras", "prevision_hechos"))


# ------------------------------------------------------------------ identidad, congelacion y huella
def test_identidad_uuid5_congelada_desde_el_insert_y_sin_realidad():
    m, cli, canonica = escena()
    antes = realidad(m.owner)
    r = complementaria(m)
    assert r.prevision_id == id_esperado(m.regla, ENE) and r.canonica_id == canonica and r.idempotente is False
    est, rec, imp, ver, obj, motivo = fila(m, r.prevision_id)
    assert (est, rec, D(imp), obj) == ("ABIERTA", False, D("190.00"), ENE)
    assert ver == fila(m, canonica)[3] and motivo.startswith("Complementaria de medio mes")
    assert realidad(m.owner) == antes                                       # sin hechos, tesoreria ni posiciones
    assert c.uno(m.owner, "SELECT count(*) FROM gapto.auditoria WHERE registro_id = %s AND accion = 'CREAR'",
                 (r.prevision_id,)) == 1
    # Congelada DESDE el INSERT: la fila de auditoria de alta ya lleva recalculo_automatico = false.
    alta = c.uno(m.owner, "SELECT datos_despues::text FROM gapto.auditoria WHERE registro_id = %s",
                 (r.prevision_id,))
    assert '"recalculo_automatico": false' in alta.replace("False", "false")


def test_ns_canonico_en_minusculas_y_declarado_en_el_codigo():
    from app.services import previsiones_service as ps
    assert ps.NS_COMPLEMENTARIA == NS and str(ps.NS_COMPLEMENTARIA) == str(NS).lower()
    assert ps.id_complementaria(uuid.UUID(int=1), ENE) == id_esperado(uuid.UUID(int=1), ENE)


# ------------------------------------------------------------------ canonica intacta y regeneracion
def test_canonica_intacta_regenerar_no_duplica_y_recalculo_no_la_regobierna():
    from app.core.contexto import ContextoOperacion
    from app.services.previsiones_service import PrevisionesService
    m, cli, canonica = escena()
    r = complementaria(m)
    ctx = lambda: ContextoOperacion.de_usuario(m.owner, request_id=uuid.uuid4())
    huella = c.huella()
    g = PrevisionesService(fh.unidad()).generar_calendario(ctx(), regla_id=m.regla, uuids_por_objetivo={},
                                                          hasta_fecha=dt.date(2027, 1, 31))
    assert not g.creadas and canonica in g.existentes and r.prevision_id not in g.existentes
    assert c.huella() == huella                                             # regenerar: 0 filas
    assert _por_identidad(m) == canonica
    v_antes = c.uno(m.owner, "SELECT row_version FROM gapto.previsiones WHERE id = %s", (r.prevision_id,))
    PrevisionesService(fh.unidad()).recalcular_futuras(ctx(), regla_id=m.regla, desde_fecha=ENE, motivo="test")
    assert c.uno(m.owner, "SELECT row_version FROM gapto.previsiones WHERE id = %s", (r.prevision_id,)) == v_antes
    importes = sorted(D(i) for (i,) in m.q("SELECT p.importe_esperado FROM gapto.previsiones p JOIN gapto.regla_versiones v "
                                           "ON v.id = p.regla_version_id WHERE v.regla_id = %s AND p.fecha_objetivo_regla = %s",
                                           (m.regla, ENE)))
    assert importes == [D("190.00"), D("190.00")]                         # medio mes una sola vez + complementaria


def _por_identidad(m) -> uuid.UUID:
    """prevision_por_identidad (la consulta de F04, literal) sigue devolviendo la canonica."""
    return c.uno(m.owner, "SELECT p.id FROM gapto.previsiones p JOIN gapto.regla_versiones v ON v.id = p.regla_version_id "
                          "WHERE v.regla_id = %s::uuid AND p.fecha_objetivo_regla = %s::date "
                          "ORDER BY p.created_at, p.id LIMIT 1", (m.regla, ENE))


# ------------------------------------------------------------------ replay
def test_replay_compatible_idempotente_e_incompatible_rechazado():
    m, cli, canonica = escena()
    r = complementaria(m)
    huella = c.huella()
    otra = complementaria(m)
    assert otra.prevision_id == r.prevision_id and otra.idempotente is True and c.huella() == huella
    assert complementaria(m, "200.00") == ("IDENTIDAD_REUTILIZADA_CON_OTRA_INTENCION", None)
    assert c.huella() == huella


def test_canonica_no_congelada_no_admite_complementaria():
    m, cli, canonica = escena(cobro=None)
    huella = c.huella()
    assert complementaria(m) == ("ESTADO_PREVISION_INCOMPATIBLE", "CANONICA_NO_CONGELADA")
    assert c.huella() == huella


def test_entrada_invalida_sin_escritura():
    m, cli, canonica = escena()
    huella = c.huella()
    for imp in ("0", "-1.00", "1.001"):
        assert complementaria(m, imp)[0] == "ENTRADA_INVALIDA"
    assert c.huella() == huella


# ------------------------------------------------------------------ lectura y pendiente de cada fila
def test_lectores_muestran_las_dos_filas_con_su_pendiente():
    m, cli, canonica = escena(cobro="100.00")                               # canonica parcial: congelada, pendiente 90
    r = complementaria(m)
    for pid, esperado in ((canonica, "190.00"), (r.prevision_id, "190.00")):
        d = cli.get(f"/v1/previsiones/{pid}", headers=h.AUTH)
        assert d.status_code == 200, d.text
        assert D(d.json()["importe_esperado"]) == D(esperado)
    lector = m.cliente("2027-02-10T10:00:00")                               # las dos ya vencidas o con pago parcial
    secciones = lector.get("/v1/previsiones/pendientes", headers=h.AUTH).json()["secciones"]
    ids = {f["id"] for filas in secciones.values() for f in filas}
    assert {str(canonica), str(r.prevision_id)} <= ids
    # R-11 por prevision: 90,01 sobre la canonica supera su pendiente; 190,00 sobre la complementaria, no.
    supera = m.cobrar(cli, canonica, m.comp, "90.01", "2027-01-10")
    assert supera.status_code == 422 and supera.json()["codigo"] == "IMPORTE_SUPERA_PENDIENTE", supera.text
    b3.ok(m.cobrar(cli, r.prevision_id, m.comp, "190.00", "2027-01-10"))
    assert m.prevision_estado(r.prevision_id) == ("REALIZADA", False, "190.00")
    assert m.prevision_estado(canonica) == ("ABIERTA", False, "100.00")


# ------------------------------------------------------------------ ciclo de vida: perdon y GR
def test_perdon_legitimo_y_gr_la_protege():
    m, cli, canonica = escena()
    r = complementaria(m)
    rv = c.uno(m.owner, "SELECT row_version FROM gapto.previsiones WHERE id = %s", (r.prevision_id,))
    antes = c.huella()
    g = cli.post(f"/v1/previsiones/{r.prevision_id}/omitir",
                 json={"intencion_id": str(uuid.uuid4()), "row_version": rv, "motivo": "x"}, headers=h.AUTH)
    assert g.status_code == 409 and g.json()["codigo"] == "PREVISION_DE_RENTA", g.text          # GR
    assert c.huella() == antes
    p = cli.post("/v1/alquileres/perdon", json={"intencion_id": str(uuid.uuid4()), "contrato_id": str(m.kid),
                                                "prevision_id": str(r.prevision_id), "prevision_row_version": rv,
                                                "motivo": "Se perdona la segunda mitad"}, headers=h.AUTH)
    assert p.status_code == 200 and p.json()["estado"] == "OMITIDA", p.text                    # W4 sin cobro


# ------------------------------------------------------------------ empate de created_at
def test_empate_de_created_at_imposible_por_construccion():
    # Se fuerza lo que la topologia real no produce (la canonica con created_at >= now()): la complementaria no se crea.
    m, cli, canonica = escena()
    _forzar_created_at_futuro(canonica)
    huella = c.huella()
    try:
        r = complementaria(m)                       # ConjuntoCambiado -> reintentos completos -> nunca crea
    except Exception as exc:                        # noqa: BLE001 - el agotamiento de reintentos es un rechazo valido
        r = exc
    assert not hasattr(r, "prevision_id"), r
    assert c.huella() == huella
    assert c.uno(m.owner, "SELECT count(*) FROM gapto.previsiones WHERE id = %s", (id_esperado(m.regla, ENE),)) == 0


def _forzar_created_at_futuro(prevision_id) -> None:
    import psycopg
    import os
    with psycopg.connect(os.environ["GAPTO_TEST_DATABASE_URL"], autocommit=True) as cx:
        cx.execute("UPDATE gapto.previsiones SET created_at = now() + interval '1 day' WHERE id = %s", (prevision_id,))


# ------------------------------------------------------------------ estatico
def test_estatico_existencia_por_id_bajo_bloquear_regla_y_sin_prevision_por_identidad_para_la_existencia():
    ps = (RAIZ / "backend/app/services/previsiones_service.py").read_text(encoding="utf-8")
    cuerpo = ps[ps.index("    def materializar_complementaria("):ps.index("    def _generar_calendario(")]
    i_lock = cuerpo.index("repo_reglas.bloquear_regla(sesion, regla_id)")
    i_id = cuerpo.index("pid = id_complementaria(regla_id, fecha_objetivo)")
    i_exist = cuerpo.index("existente = repo_prev.leer_prevision(sesion, pid)")
    i_ins = cuerpo.index("repo_prev.insertar_prevision(sesion, valores)")
    assert i_lock < i_id < i_exist < i_ins
    assert '"recalculo_automatico": False,' in cuerpo
    assert "creada_antes_de_esta_transaccion(sesion, canonica[\"id\"])" in cuerpo
    for vedado in ("repo_hechos.insertar", "repo_tes", "movimiento", "posicion", "registrar_hecho"):
        assert vedado not in cuerpo, vedado
