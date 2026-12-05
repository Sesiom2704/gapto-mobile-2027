# ============================================================
# GAPTO MOBILE 2027
# Fichero: test_341_f06_04a_m2_b2_gr.py
# Ruta: tests/api/test_341_f06_04a_m2_b2_gr.py
# Descripcion: F06-04a M2 B2 (mandato 56f7f138…; RN-17 opcion A minima, A2-04; contrato F06-04 E2 §5 GR v0.6.1).
#   O-REN-32: sobre la prevision de diciembre de FUEN-2, `vincular`, `omitir`, `dar-por-realizada`, `reabrir` e
#   `ingreso-cobrado` con bloque `prevision` -> 409 PREVISION_DE_RENTA, 0 filas (huella completa de la base).
#   Controles positivos genericos (D6 manual, D2 regla generica, D5a otra regla de origen contrato): igual que hoy.
#   Tabla de coherencia D1-D6: D3 y D4 fail-closed sobre datos reales (fixture SQL bajo gapto_owner, como un dato
#   migrado); D5b, por el clasificador con el repositorio sustituido (no es construible con RLS y las FK).
#   Entradas especializadas (`vincular_realidad_renta`, `omitir_renta`, `dar_por_realizada_renta`): exigen D1 con la
#   identidad (contrato, regla) que declara el writer. `registrar_hecho_compuesto_renta` exige el bloque `prevision`.
#   La frontera (quien puede llamarlas) la fija el BFS de test_230 (RN-03). Las carreras de GR van en B9.
#   Como gapto_runtime con RLS (cliente HTTP real y servicios con la UnidadDeTrabajo de los tests).
# Version: 0.1.0 (F06-04a M2 B2)
# ============================================================

from __future__ import annotations

import datetime as dt
import decimal
import uuid

import pytest

import f05_01_helpers as fh
import f05_05_helpers as x5
import f06_02_03_helpers as c
import test_340_f06_04a_m2_b1_alta_renta as b1
import vs01_api_helpers as h

D = decimal.Decimal
DIC = dt.date(2026, 12, 1)


# ------------------------------------------------------------------ entorno
def entorno(iso: str = "2026-12-01T10:00:00"):
    """(owner, cliente con rutas de renta, cuenta corriente)."""
    owner, actor = h.crear_tenant()
    cta = h.crear_cuenta(owner, [(actor, 100)], tipo="CORRIENTE")
    cli = h.cliente(owner, reloj=x5.reloj(iso), rentas_04a=True)
    return owner, cli, cta


def ctx(owner):
    from app.core.contexto import ContextoOperacion

    return ContextoOperacion.de_usuario(owner, request_id=uuid.uuid4())


def servicio(owner=None):
    from app.services.previsiones_service import PrevisionesService

    return PrevisionesService(fh.unidad())


def fuen2(cli) -> tuple[dict, uuid.UUID]:
    """FUEN-2 con renta de 380 (dic 2026 - jun 2027) y marca nueva. (contrato, regla de renta)."""
    k = b1.contrato(cli, nombre=f"FUEN-2-{uuid.uuid4().hex[:4]}")
    b1.ok(b1.renta(cli, k["id"], "380.00", marca=b1.marca_nueva()))
    return k, None


def regla_renta(owner, contrato_id) -> uuid.UUID:
    return c.uno(owner, "SELECT regla_renta_id FROM gapto.contratos WHERE entidad_id = %s", (contrato_id,))


def prevision_de(owner, regla_id, objetivo: dt.date = DIC) -> uuid.UUID:
    return c.uno(owner, "SELECT p.id FROM gapto.previsiones p JOIN gapto.regla_versiones v ON v.id = p.regla_version_id "
                        "WHERE v.regla_id = %s AND p.fecha_objetivo_regla = %s", (regla_id, objetivo))


def version(owner, pid) -> int:
    return c.uno(owner, "SELECT row_version FROM gapto.previsiones WHERE id = %s", (pid,))


def estado(owner, pid) -> str:
    return c.uno(owner, "SELECT estado FROM gapto.previsiones WHERE id = %s", (pid,))


def ingreso(cli, cta, importe: str = "100.00", *, bloque: dict | None = None, fecha: str = "2026-12-01"):
    cuerpo = {"intencion_id": str(uuid.uuid4()), "importe": importe, "moneda": "EUR", "fecha_hecho": fecha,
              "cuenta_id": str(cta), "presupuestable": True, "atribucion": "SOLO_MIO",
              "categoria": {"estado": "SIN_CATEGORIA"}, "nota": None}
    if bloque is not None:
        cuerpo["prevision"] = bloque
    return cli.post(x5.INGRESO, json=cuerpo, headers=h.AUTH)


def hecho_ingreso(cli, cta, importe: str = "100.00") -> uuid.UUID:
    r = ingreso(cli, cta, importe)
    assert r.status_code == 200, r.text
    return uuid.UUID(r.json()["hecho_id"])


def regla_ingreso(owner, *, origen=None, importe: str = "50.00") -> tuple[uuid.UUID, uuid.UUID]:
    """Regla INGRESO mensual CALENDARIO con su ocurrencia de diciembre (fixture de servicio). (regla, prevision)."""
    from app.core.modelos_prevision import CALENDARIO, MENSUAL, Cadencia, DatosRegla, DatosVersionRegla
    from app.services.reglas_service import ReglasService

    regla = uuid.uuid4()
    v = DatosVersionRegla(
        version_id=uuid.uuid4(), vigente_desde=DIC, vigente_hasta=None, tipo_hecho_codigo="INGRESO",
        flujo_tesoreria_esperado="ENTRADA", moneda="EUR", fecha_modo="ANCLA", importe_modo="FIJO",
        presupuestable=True, cadencia=Cadencia(MENSUAL, 1, CALENDARIO), importe_fijo=D(importe))
    ReglasService(fh.unidad()).crear_regla(ctx(owner), DatosRegla(regla_id=regla, nombre="Otra regla",
                                                                  entidad_origen_id=origen), v)
    servicio().generar_calendario(ctx(owner), regla_id=regla, uuids_por_objetivo={DIC: uuid.uuid4()},
                                  hasta_fecha=dt.date(2026, 12, 31))
    return regla, prevision_de(owner, regla)


def _post(cli, owner, pid, sufijo: str, **extra):
    cuerpo = {"intencion_id": str(uuid.uuid4()), "row_version": version(owner, pid)}
    cuerpo.update(extra)
    return cli.post(f"/v1/previsiones/{pid}/{sufijo}", json=cuerpo, headers=h.AUTH)


def bloque(owner, pid, marcar=True) -> dict:
    return {"prevision_id": str(pid), "row_version": version(owner, pid), "marcar_realizada": marcar}


@pytest.fixture
def renta():
    """(owner, cliente, cuenta, contrato, regla de renta, prevision de diciembre)."""
    owner, cli, cta = entorno()
    k, _ = fuen2(cli)
    regla = regla_renta(owner, k["id"])
    return owner, cli, cta, k, regla, prevision_de(owner, regla)


# ------------------------------------------------------------------ O-REN-32 (5 rutas genericas)
def test_o_ren_32_vincular(renta):
    owner, cli, cta, _, _, pid = renta
    hecho = hecho_ingreso(cli, cta)
    antes = c.huella()
    r = _post(cli, owner, pid, "vincular", hecho_id=str(hecho), importe_a_vincular="100.00", marcar_realizada=False)
    c.rechazo_sin_cambios(cli, r, 409, "PREVISION_DE_RENTA", antes)


def test_o_ren_32_omitir(renta):
    owner, cli, _, _, _, pid = renta
    antes = c.huella()
    c.rechazo_sin_cambios(cli, _post(cli, owner, pid, "omitir", motivo=None), 409, "PREVISION_DE_RENTA", antes)


def test_o_ren_32_dar_por_realizada(renta):
    owner, cli, _, _, _, pid = renta
    antes = c.huella()
    r = _post(cli, owner, pid, "dar-por-realizada", motivo="no habra mas")
    c.rechazo_sin_cambios(cli, r, 409, "PREVISION_DE_RENTA", antes)


def test_o_ren_32_reabrir(renta):
    owner, cli, _, _, _, pid = renta
    antes = c.huella()
    r = _post(cli, owner, pid, "reabrir", motivo="la marque por error", sucesor_row_version=None)
    c.rechazo_sin_cambios(cli, r, 409, "PREVISION_DE_RENTA", antes)


def test_o_ren_32_reabrir_una_renta_terminal(renta):
    # V4 sobre una terminal (OMITIDA por la entrada de W4): la ruta generica no la reabre.
    from app.services.previsiones_service import IdentidadRenta

    owner, cli, _, k, regla, pid = renta
    servicio().omitir_renta(ctx(owner), renta=IdentidadRenta(uuid.UUID(k["id"]), regla), prevision_id=pid,
                            row_version_esperada=version(owner, pid), motivo="perdon")
    assert estado(owner, pid) == "OMITIDA"
    antes = c.huella()
    r = _post(cli, owner, pid, "reabrir", motivo="la marque por error", sucesor_row_version=None)
    c.rechazo_sin_cambios(cli, r, 409, "PREVISION_DE_RENTA", antes)


def test_o_ren_32_ingreso_cobrado_con_prevision(renta):
    owner, cli, cta, _, _, pid = renta
    antes = c.huella()
    c.rechazo_sin_cambios(cli, ingreso(cli, cta, "380.00", bloque=bloque(owner, pid)), 409, "PREVISION_DE_RENTA",
                          antes)


# ------------------------------------------------------------------ controles positivos genericos
def test_control_generico_d6_manual_vincular_y_omitir():
    import f05_06_m5_helpers as m5

    owner, cli, cta = entorno()
    p1 = m5.prevision(owner, "Devolucion", tipo="INGRESO", desde="2026-12-01", importe="100.00")
    hecho = hecho_ingreso(cli, cta)
    r = _post(cli, owner, p1, "vincular", hecho_id=str(hecho), importe_a_vincular="100.00", marcar_realizada=True)
    assert r.status_code == 200, r.text
    p2 = m5.prevision(owner, "Otra", tipo="INGRESO", desde="2026-12-01", importe="10.00")
    assert _post(cli, owner, p2, "omitir", motivo=None).status_code == 200


def test_control_generico_d2_regla_generica_omitir_y_reabrir():
    owner, cli, _ = entorno()
    _, pid = regla_ingreso(owner)
    assert _post(cli, owner, pid, "omitir", motivo=None).status_code == 200
    r = _post(cli, owner, pid, "reabrir", motivo="la marque por error", sucesor_row_version=None)
    assert r.status_code == 200, r.text
    assert estado(owner, pid) == "ABIERTA"


def test_control_generico_d2_ingreso_cobrado_y_dar_por_realizada():
    owner, cli, cta = entorno()
    _, pid = regla_ingreso(owner, importe="50.00")
    r = ingreso(cli, cta, "20.00", bloque=bloque(owner, pid, marcar=False))
    assert r.status_code == 200, r.text
    r = _post(cli, owner, pid, "dar-por-realizada", motivo="no habra mas")
    assert r.status_code == 200, r.text
    assert estado(owner, pid) == "REALIZADA"


def test_control_generico_d5a_otra_regla_del_contrato_no_es_renta(renta):
    # D5a: regla legitima con origen en el contrato que NO es su regla_renta_id -> generica.
    owner, cli, _, k, _, _ = renta
    _, pid = regla_ingreso(owner, origen=uuid.UUID(k["id"]))
    from app.services.previsiones_service import clasificar_renta

    assert _post(cli, owner, pid, "omitir", motivo=None).status_code == 200
    assert estado(owner, pid) == "OMITIDA"


# ------------------------------------------------------------------ tabla de coherencia (fail-closed)
def _servicio_rechaza(owner, pid, caso: str):
    from app.core.errores import CodigoError, ErrorMotor

    with pytest.raises(ErrorMotor) as e:
        servicio().omitir(ctx(owner), prevision_id=pid, row_version_esperada=version(owner, pid))
    assert e.value.codigo is CodigoError.PREVISION_DE_RENTA
    assert (e.value.contexto_extra or {}).get("caso") == caso


def test_d1_servicio_generico_rechaza_con_caso_d1(renta):
    owner, _, _, _, _, pid = renta
    antes = c.huella()
    _servicio_rechaza(owner, pid, "D1")
    assert c.huella() == antes


def test_d3_regla_renta_con_otro_origen_fail_closed():
    # D3: un contrato apunta (dato migrado) a una regla cuyo origen no es ese contrato.
    owner, cli, _ = entorno()
    k = b1.contrato(cli)
    _, pid = regla_ingreso(owner)                                      # regla sin origen
    regla = c.uno(owner, "SELECT v.regla_id FROM gapto.previsiones p JOIN gapto.regla_versiones v "
                         "ON v.id = p.regla_version_id WHERE p.id = %s", (pid,))
    h.como_owner(owner, "UPDATE gapto.contratos SET regla_renta_id = %s WHERE entidad_id = %s", (regla, k["id"]))
    antes = c.huella()
    _servicio_rechaza(owner, pid, "D3")
    r = _post(cli, owner, pid, "omitir", motivo=None)
    c.rechazo_sin_cambios(cli, r, 409, "PREVISION_DE_RENTA", antes)


def test_d4_misma_regla_en_dos_contratos_fail_closed(renta):
    owner, cli, _, _, regla, pid = renta
    otro = b1.contrato(cli, habitacion=3)
    h.como_owner(owner, "UPDATE gapto.contratos SET regla_renta_id = %s WHERE entidad_id = %s", (regla, otro["id"]))
    antes = c.huella()
    _servicio_rechaza(owner, pid, "D4")
    assert c.huella() == antes


class _Repo:
    def __init__(self, regla, contratos):
        self._regla, self._contratos = regla, contratos

    def regla_y_origen(self, sesion, regla_id):
        return self._regla

    def contratos_con_regla_renta(self, sesion, regla_id):
        return self._contratos


_O, _X, _K = uuid.uuid4(), uuid.uuid4(), uuid.uuid4()


def _regla(origen=None, tipo=None, owner_origen=None, es_contrato=False, owner_regla=_O):
    return {"owner_regla": owner_regla, "owner_sesion": _O, "origen_id": origen, "origen_tipo": tipo,
            "origen_owner": owner_origen, "origen_es_contrato": es_contrato}


@pytest.mark.parametrize("regla, contratos, esperado", [
    (_regla(_K, "CONTRATO", _O, True), [(_K, _O)], ("D1", _K)),
    (_regla(None), [], ("D2", None)),
    (_regla(_X, "SERVICIO", _O), [], ("D2", None)),
    (_regla(_X, "CONTRATO", _O, True), [(_K, _O)], ("D3", _K)),              # otro origen
    (_regla(_K, "CONTRATO", _O, True), [(_K, _X)], ("D3", _K)),              # otro owner
    (_regla(_K, "CONTRATO", _O, True), [(_K, _O), (_X, _O)], ("D4", None)),
    (_regla(_K, "CONTRATO", _O, True), [], ("D5a", None)),
    (_regla(_K, "CONTRATO", _O, False), [], ("D5b", None)),                  # entidad CONTRATO sin fila
    (_regla(_K, None, None), [], ("D5b", None)),                             # origen no visible
    (_regla(_K, "CONTRATO", _X, True), [], ("D5b", None)),                   # origen de otro owner
    (_regla(None, owner_regla=_X), [], ("D5b", None)),                       # regla de otro owner
    (None, [], ("D5b", None)),                                               # regla no visible
], ids=["D1", "D2-sin-origen", "D2-servicio", "D3-origen", "D3-owner", "D4", "D5a", "D5b-sin-fila",
        "D5b-no-visible", "D5b-owner-origen", "D5b-owner-regla", "D5b-sin-regla"])
def test_clasificador_tabla_de_coherencia(monkeypatch, regla, contratos, esperado):
    from app.services import previsiones_service as ps

    monkeypatch.setattr(ps, "repo_gr", _Repo(regla, contratos))
    assert ps.clasificar_renta(None, uuid.uuid4()) == esperado


# ------------------------------------------------------------------ entradas especializadas (A2-04)
def _incompatible(fn):
    from app.core.errores import CodigoError, ErrorMotor

    with pytest.raises(ErrorMotor) as e:
        fn()
    assert e.value.codigo is CodigoError.ESTADO_PREVISION_INCOMPATIBLE
    assert (e.value.contexto_extra or {}).get("motivo") == "PREVISION_NO_ES_DE_RENTA"


def test_omitir_renta_con_su_identidad(renta):
    from app.services.previsiones_service import IdentidadRenta

    owner, _, _, k, regla, pid = renta
    r = servicio().omitir_renta(ctx(owner), renta=IdentidadRenta(uuid.UUID(k["id"]), regla), prevision_id=pid,
                                row_version_esperada=version(owner, pid), motivo="perdon")
    assert r.estado == "OMITIDA" and estado(owner, pid) == "OMITIDA"


def test_entradas_de_renta_exigen_la_identidad_del_contrato(renta):
    from app.services.previsiones_service import IdentidadRenta

    owner, cli, _, k, regla, pid = renta
    ajeno = IdentidadRenta(uuid.uuid4(), regla)
    otra_regla = IdentidadRenta(uuid.UUID(k["id"]), uuid.uuid4())
    antes = c.huella()
    for ident in (ajeno, otra_regla):
        _incompatible(lambda i=ident: servicio().omitir_renta(
            ctx(owner), renta=i, prevision_id=pid, row_version_esperada=version(owner, pid)))
        _incompatible(lambda i=ident: servicio().dar_por_realizada_renta(
            ctx(owner), renta=i, prevision_id=pid, row_version_esperada=version(owner, pid), motivo="x"))
    assert c.huella() == antes


def test_entradas_de_renta_no_operan_una_prevision_generica(renta):
    from app.core.modelos_prevision import DatosVinculo
    from app.services.previsiones_service import IdentidadRenta

    owner, cli, cta, k, regla, _ = renta
    ident = IdentidadRenta(uuid.UUID(k["id"]), regla)
    _, generica = regla_ingreso(owner)
    hecho = hecho_ingreso(cli, cta)
    antes = c.huella()
    _incompatible(lambda: servicio().omitir_renta(
        ctx(owner), renta=ident, prevision_id=generica, row_version_esperada=version(owner, generica)))
    _incompatible(lambda: servicio().vincular_realidad_renta(
        ctx(owner), renta=ident, prevision_id=generica, row_version_esperada=version(owner, generica),
        datos=DatosVinculo(vinculo_id=uuid.uuid4(), hecho_id=hecho, importe_asignado=D("10.00"))))
    assert c.huella() == antes


def test_vincular_y_dar_por_realizada_renta_con_su_identidad(renta):
    from app.core.modelos_prevision import DatosVinculo
    from app.services.previsiones_service import IdentidadRenta

    owner, cli, cta, k, regla, pid = renta
    ident = IdentidadRenta(uuid.UUID(k["id"]), regla)
    hecho = hecho_ingreso(cli, cta, "100.00")
    servicio().vincular_realidad_renta(
        ctx(owner), renta=ident, prevision_id=pid, row_version_esperada=version(owner, pid),
        datos=DatosVinculo(vinculo_id=uuid.uuid4(), hecho_id=hecho, importe_asignado=D("100.00")))
    assert c.uno(owner, "SELECT count(*) FROM gapto.prevision_hechos WHERE prevision_id = %s", (pid,)) == 1
    r = servicio().dar_por_realizada_renta(ctx(owner), renta=ident, prevision_id=pid,
                                           row_version_esperada=version(owner, pid), motivo="perdon del resto")
    assert r.estado == "REALIZADA"


def test_op22_renta_exige_el_bloque_prevision():
    from app.core.errores import CodigoError, ErrorMotor
    from app.services.compuesto_service import HechosCompuestosService
    from app.services.previsiones_service import IdentidadRenta

    class _Datos:
        prevision = None

    with pytest.raises(ErrorMotor) as e:
        HechosCompuestosService(None, impacto_ancla=None).registrar_hecho_compuesto_renta(
            None, _Datos(), renta=IdentidadRenta(uuid.uuid4(), uuid.uuid4()))
    assert e.value.codigo is CodigoError.ENTRADA_INVALIDA


def test_entradas_genericas_sin_parametro_de_renta():
    # Sin bypass controlable desde fuera: las entradas genericas no aceptan identidad de renta.
    import inspect

    from app.services.compuesto_service import HechosCompuestosService
    from app.services.previsiones_service import PrevisionesService

    for m in (PrevisionesService.vincular_realidad, PrevisionesService.omitir, PrevisionesService.dar_por_realizada,
              PrevisionesService.corregir_estado_terminal, PrevisionesService.cancelar,
              HechosCompuestosService.registrar_hecho_compuesto):
        assert not {"renta", "gr", "paso_op17"} & set(inspect.signature(m).parameters), m.__qualname__
