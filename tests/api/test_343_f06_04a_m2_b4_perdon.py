# ============================================================
# GAPTO MOBILE 2027
# Fichero: test_343_f06_04a_m2_b4_perdon.py
# Ruta: tests/api/test_343_f06_04a_m2_b4_perdon.py
# Descripcion: F06-04a M2 B4 (mandato 56f7f138…): W4 «Perdonar lo que falta» (contrato F06-04 E2 §4 R-12, §5 W4, §7
#   O-REN-09 y O-REN-09b, §8 G-REN-12b; paquete RN v1.1 RN-04, RN-04b y §6 E-2: las dos ramas, cada una con su motivo,
#   su estado fisico y la ausencia de escrituras financieras, y el replay; un oraculo por transicion). Cliente HTTP real
#   con `rentas_04a=True`, como gapto_runtime con RLS. Todo rechazo comprueba la huella completa de la base.
#   La concurrencia cobro ∥ perdon (E-2) va en B9, en serie y determinista.
# Version: 0.1.0 (F06-04a M2 B4)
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
PERDON = "/v1/alquileres/perdon"
ENE, FEB = dt.date(2027, 1, 1), dt.date(2027, 2, 1)
FINANCIERAS = ("hechos_financieros", "hecho_efectos", "efecto_atribuciones", "movimientos_tesoreria",
               "hecho_movimientos_tesoreria", "prevision_hechos", "derechos_obligaciones_financieras")


def perdonar(m, cli, pid, motivo, *, intencion=None, version=None, contrato=None):
    cuerpo = {"intencion_id": str(intencion or uuid.uuid4()), "contrato_id": str(contrato or m.kid),
              "prevision_id": str(pid), "prevision_row_version": m.version(pid) if version is None else version,
              "motivo": motivo}
    return cli.post(PERDON, json=cuerpo, headers=h.AUTH)


def financieras(m) -> dict[str, int]:
    return {t: c.uno(m.owner, f"SELECT count(*) FROM gapto.{t}") for t in FINANCIERAS}


def motivo_ajuste(m, pid):
    return c.uno(m.owner, "SELECT motivo_ajuste FROM gapto.previsiones WHERE id = %s", (pid,))


# ------------------------------------------------------------------ RN-04 (con cobro activo)
def test_o_ren_09_realizada_por_menos_con_motivo_y_sin_motivo_rechazo():
    m = b3.M(importe="348.00")
    cli = m.cliente("2027-01-05T10:00:00")
    pid = m.prevision(ENE)
    hecho = uuid.UUID(b3.ok(m.cobrar(cli, pid, m.comp, "300.00", "2027-01-05"))["hecho_id"])
    antes = c.huella()
    for sin in (None, "", "   "):
        c.rechazo_sin_cambios(cli, perdonar(m, cli, pid, sin), 422, "MOTIVO_AUSENTE", antes)
    previas = financieras(m)
    r = b3.ok(perdonar(m, cli, pid, "La inquilina pagó menos este mes"))
    assert r["estado"] == "REALIZADA" and r["idempotente"] is False
    assert m.prevision_estado(pid) == ("REALIZADA", False, "300.00")                       # el esperado se conserva
    assert c.uno(m.owner, "SELECT importe_esperado FROM gapto.previsiones WHERE id = %s", (pid,)) == D("348.0000")
    assert financieras(m) == previas                                                       # 0 hechos/mov./posiciones
    assert m.atribuciones(hecho) == {"yo": "150.00", "Simon": "150.00"}                    # ingreso reconocido 300
    assert c.uno(m.owner, "SELECT count(*) FROM gapto.auditoria WHERE registro_id = %s AND motivo = %s",
                 (pid, "realizacion sin realidad nueva: La inquilina pagó menos este mes")) == 1


def test_rn04_w3_perdon_no_toca_la_obligacion_con_el_cotitular():
    m = b3.M(importe="320.00")
    cli = m.cliente("2027-01-05T10:00:00")
    pid = m.prevision(ENE)
    b3.ok(m.cobrar(cli, pid, m.mia, "200.00", "2027-01-05", obligaciones=[("Simon", "100.00")]))
    obligacion = m.q("SELECT entidad_id, estado FROM gapto.derechos_obligaciones_financieras")
    previas = financieras(m)
    assert b3.ok(perdonar(m, cli, pid, "Perdonado el resto"))["estado"] == "REALIZADA"
    assert financieras(m) == previas
    assert m.q("SELECT entidad_id, estado FROM gapto.derechos_obligaciones_financieras") == obligacion


# ------------------------------------------------------------------ RN-04b (sin ningun cobro)
def test_o_ren_09b_omitida_con_motivo_y_sin_motivo_rechazo():
    m = b3.M(importe="348.00")
    cli = m.cliente("2027-02-05T10:00:00")
    pid = m.prevision(FEB)
    antes = c.huella()
    c.rechazo_sin_cambios(cli, perdonar(m, cli, pid, None), 422, "MOTIVO_AUSENTE", antes)
    previas = financieras(m)
    r = b3.ok(perdonar(m, cli, pid, "Febrero perdonado"))
    assert r["estado"] == "OMITIDA"                                                        # nunca REALIZADA con 0 hechos
    assert m.prevision_estado(pid) == ("OMITIDA", False, "0.00")
    assert motivo_ajuste(m, pid) == "Febrero perdonado"
    assert financieras(m) == previas


# ------------------------------------------------------------------ guardas bajo lock y estados
def test_rn04_sin_pendiente_positivo_no_se_perdona():
    # Prevision ABIERTA con todo el esperado conciliado (composicion OP-22 de renta con marcar_realizada=False, por
    # servicio): «perdonar» no tiene nada que perdonar -> 409, 0 cambios (RN-04: solo con pendiente positivo).
    from app.alquileres import cobro
    from app.core.contexto import ContextoOperacion
    from app.core.unidad_adscrita import UnidadDeTrabajoAdscrita  # noqa: F401
    import f05_01_helpers as fh

    m = b3.M(importe="300.00")
    pid = m.prevision(ENE)
    iid = uuid.uuid4()
    datos = cobro.DatosCobro(contrato_id=m.kid, prevision_id=pid, prevision_row_version=m.version(pid),
                             cuenta_id=m.comp, fecha_cobro=dt.date(2026, 12, 1), importe=D("300.00"))
    partes = [(m.yo, D("50.0000")), (m.actor["Simon"], D("50.0000"))]
    d = cobro.componer_cobro(intencion_id=iid, d=datos, propiedad_id=m.propiedad,
                       categoria_id=c.uno(m.owner, "SELECT categoria_id FROM gapto.regla_versiones WHERE regla_id = %s",
                                          (m.regla,)),
                       fecha_objetivo=ENE, partes_periodo=partes, obligaciones={}, marcar_realizada=False)
    from app.services.compuesto_service import HechosCompuestosService
    from app.services.previsiones_service import IdentidadRenta, impacto_correccion_ancla
    HechosCompuestosService(fh.unidad(), impacto_ancla=impacto_correccion_ancla).registrar_hecho_compuesto_renta(
        ContextoOperacion.de_usuario(m.owner, request_id=iid), d, renta=IdentidadRenta(m.kid, m.regla))
    assert m.prevision_estado(pid) == ("ABIERTA", False, "300.00")
    cli = m.cliente("2026-12-02T10:00:00")
    antes = c.huella()
    c.rechazo_sin_cambios(cli, perdonar(m, cli, pid, "nada que perdonar"), 409, "ESTADO_PREVISION_INCOMPATIBLE",
                          antes)


def test_perdon_de_una_prevision_ya_realizada_o_omitida():
    m = b3.M(importe="348.00")
    cli = m.cliente("2027-02-05T10:00:00")
    pid = m.prevision(FEB)
    b3.ok(perdonar(m, cli, pid, "Febrero perdonado"))
    antes = c.huella()
    c.rechazo_sin_cambios(cli, perdonar(m, cli, pid, "otra vez"), 409, "ESTADO_PREVISION_INCOMPATIBLE", antes)


def test_version_desfasada_sin_cambios():
    m = b3.M(importe="348.00")
    cli = m.cliente("2027-02-05T10:00:00")
    pid = m.prevision(FEB)
    antes = c.huella()
    c.rechazo_sin_cambios(cli, perdonar(m, cli, pid, "motivo", version=m.version(pid) + 7), 409, "VERSION_DESFASADA",
                          antes)


def test_prevision_que_no_es_la_renta_del_contrato_indicado():
    m = b3.M()
    otra = c.crear_firmado(m.cli, m.propiedad, c.tercero(m.cli, "Otra"), habitacion=3, inicio="2026-12-01",
                           fecha_fin_prevista="2027-06-30", nombre=f"FUEN-3-{uuid.uuid4().hex[:4]}")
    cli = m.cliente("2027-02-05T10:00:00")
    antes = c.huella()
    c.rechazo_sin_cambios(cli, perdonar(m, cli, m.prevision(FEB), "motivo", contrato=otra["id"]), 409,
                          "ESTADO_PREVISION_INCOMPATIBLE", antes)


# ------------------------------------------------------------------ E-2 replay
def test_e2_replay_identico_y_misma_intencion_con_otro_contenido():
    m = b3.M(importe="348.00")
    cli = m.cliente("2027-02-05T10:00:00")
    pid, iid = m.prevision(FEB), uuid.uuid4()
    v = m.version(pid)
    assert b3.ok(perdonar(m, cli, pid, "Febrero perdonado", intencion=iid, version=v))["estado"] == "OMITIDA"
    antes = c.huella()
    r = b3.ok(perdonar(m, cli, pid, "Febrero perdonado", intencion=iid, version=v))
    assert r == {"prevision_id": str(pid), "estado": "OMITIDA", "idempotente": True}
    assert c.huella() == antes
    c.rechazo_sin_cambios(cli, perdonar(m, cli, pid, "Otro motivo", intencion=iid, version=v), 409,
                          "IDENTIDAD_REUTILIZADA_CON_OTRA_INTENCION", antes)


def test_e2_replay_de_la_rama_realizada():
    m = b3.M(importe="348.00")
    cli = m.cliente("2027-01-05T10:00:00")
    pid, iid = m.prevision(ENE), uuid.uuid4()
    b3.ok(m.cobrar(cli, pid, m.comp, "300.00", "2027-01-05"))
    v = m.version(pid)
    assert b3.ok(perdonar(m, cli, pid, "Resto perdonado", intencion=iid, version=v))["estado"] == "REALIZADA"
    antes = c.huella()
    assert b3.ok(perdonar(m, cli, pid, "Resto perdonado", intencion=iid, version=v))["idempotente"] is True
    assert c.huella() == antes


# ------------------------------------------------------------------ frontera y exposicion
def test_sin_rentas_04a_la_ruta_de_perdon_no_existe():
    owner, _ = h.crear_tenant()
    assert h.cliente(owner).post(PERDON, json={}, headers=h.AUTH).status_code == 404


def test_perdon_solo_usa_las_entradas_de_renta():
    arbol = ast.parse((RAIZ / "backend/app/alquileres/perdon.py").read_text(encoding="utf-8"))
    llamadas = {n.func.attr for n in ast.walk(arbol) if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)}
    assert {"omitir_renta", "dar_por_realizada_renta"} <= llamadas
    assert not {"omitir", "dar_por_realizada", "cancelar", "corregir_estado_terminal"} & llamadas
    modulos = {n.module for n in ast.walk(arbol) if isinstance(n, ast.ImportFrom)}
    assert "app.repositories.previsiones_repository" not in modulos
