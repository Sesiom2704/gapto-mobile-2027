# ============================================================
# GAPTO MOBILE 2027
# Fichero: test_345_f06_04a_m2_b6_v15_v18.py
# Ruta: tests/api/test_345_f06_04a_m2_b6_v15_v18.py
# Descripcion: F06-04a M2 B6 (mandato 56f7f138…): proteccion del cobro de renta.
#   RN-16a / V15 (contrato F06-04 E2 §5 GR; adenda A1-05): «anular por duplicado» un cobro de renta (cadena D1) ->
#   409 COBRO_DE_RENTA_NO_ANULABLE y huella identica, en W2 y en W3 (obligacion activa, parcialmente liquidada,
#   liquidada del todo, condonada; sin obligacion positiva por redondeo; categoria sacada de la rama por un cambio
#   del arbol). Precedencia: antes de POSICIONES en la entrada HTTP (W3) y antes de cualquier guarda del motor
#   (version desfasada). Control: un ingreso ordinario duplicado sigue siendo anulable.
#   RN-16b / V18 (OP-13; deuda DT-REN-V18): DevolucionesService rechaza la devolucion de un cobro de renta con
#   409 COBRO_DE_RENTA_NO_DEVOLVIBLE bajo el FNKU del original, antes de la capacidad; el ingreso ordinario sigue
#   siendo devolvible en el motor. En HTTP la ruta de devoluciones ya rechazaba cualquier origen INGRESO
#   (DEVOLUCION_ORIGEN_NO_GASTO, F05): se comprueba que no cambia.
#   V19: /pago y /perdon sobre la obligacion W3 siguen admitidos y no tocan el cobro de origen.
#   «Contrato terminado»: no es representable hasta W6 (B8; PC-CON-04 impide terminar un contrato con renta):
#   no se fabrica (A1-05 «no se fabrican combinaciones imposibles»); va en B8.
# Version: 0.1.0 (F06-04a M2 B6)
# ============================================================

from __future__ import annotations

import datetime as dt
import decimal
import pathlib
import uuid

import f05_01_helpers as fh
import f05_06_m2_helpers as dm
import f06_02_03_helpers as c
import test_340_f06_04a_m2_b1_alta_renta as b1
import test_342_f06_04a_m2_b3_cobro as b3
import test_344_f06_04a_m2_b5_a7_v16 as b5
import vs01_api_helpers as h

D = decimal.Decimal
RAIZ = pathlib.Path(__file__).resolve().parents[2]
DIC = dt.date(2026, 12, 1)
NO_ANULABLE, NO_DEVOLVIBLE = "COBRO_DE_RENTA_NO_ANULABLE", "COBRO_DE_RENTA_NO_DEVOLVIBLE"


# ------------------------------------------------------------------ escenas
def w2(m, cli, importe="380.00"):
    return uuid.UUID(b3.ok(m.cobrar(cli, m.prevision(DIC), m.comp, importe, "2026-12-02"))["hecho_id"])


def w3(m, cli, importe="380.00", obligacion="190.00"):
    obl = [("Simon", obligacion)] if obligacion else []
    return uuid.UUID(b3.ok(m.cobrar(cli, m.prevision(DIC), m.mia, importe, "2026-12-02", obligaciones=obl))["hecho_id"])


def obligacion_de(m, hecho) -> uuid.UUID:
    return c.uno(m.owner, "SELECT d.entidad_id FROM gapto.hecho_entidades v JOIN gapto.derechos_obligaciones_financieras d "
                          "ON d.entidad_id = v.entidad_id WHERE v.hecho_id = %s AND d.tipo = 'OBLIGACION_PAGO'", (hecho,))


def versiones(owner, hecho) -> tuple[int, dict[uuid.UUID, int]]:
    v = c.uno(owner, "SELECT row_version FROM gapto.hechos_financieros WHERE id = %s", (hecho,))
    movs = dict(h.leer(owner, "SELECT m.id, m.row_version FROM gapto.hecho_movimientos_tesoreria x "
                              "JOIN gapto.movimientos_tesoreria m ON m.id = x.movimiento_tesoreria_id "
                              "WHERE x.hecho_id = %s", (hecho,)))
    return v, movs


def anular_http(cli, owner, hecho):
    v, movs = versiones(owner, hecho)
    cuerpo = {"intencion_id": str(uuid.uuid4()), "row_version": v,
              "movimientos_row_version": {str(k): rv for k, rv in movs.items()},
              "motivo": "Lo registré dos veces", "duplicado_declarado": True}
    return cli.post(f"/v1/hechos/{hecho}/anular-duplicado", json=cuerpo, headers=h.AUTH)


def anular_motor(owner, hecho, *, desfase=0):
    """OP-03P por la frontera interna (sin la guarda POSICIONES del HTTP): codigo del ErrorMotor o None."""
    from app.api import ejecucion_anulacion
    from app.core.contexto import ContextoOperacion
    from app.core.errores import ErrorMotor
    from app.services.anulacion_tesoreria_service import DatosAnulacionRegistro
    v, movs = versiones(owner, hecho)
    try:
        ejecucion_anulacion.anular_registro(
            fh.unidad(), ContextoOperacion.de_usuario(owner, request_id=uuid.uuid4()),
            DatosAnulacionRegistro(hecho_id=hecho, row_version_esperada=v + desfase, movimientos_row_version_esperadas=movs,
                                   motivo="duplicado", movimiento_en_banco=False))
    except ErrorMotor as exc:
        return exc.codigo.value
    return None


def devolver_motor(owner, hecho, importe="10.00"):
    """OP-13 directo (DevolucionesService): codigo del ErrorMotor o None."""
    from app.core.contexto import ContextoOperacion
    from app.core.errores import ErrorMotor
    from app.core.modelos_devolucion import DatosDevolucion
    from app.services.devoluciones_service import DevolucionesService
    try:
        DevolucionesService(fh.unidad()).devolver(
            ContextoOperacion.de_usuario(owner, request_id=uuid.uuid4()),
            DatosDevolucion(hecho_id=uuid.uuid4(), efecto_id=uuid.uuid4(), relacion_id=uuid.uuid4(),
                            hecho_original_id=hecho, tipo_efecto="INGRESO", importe=D(importe),
                            fecha_hecho=dt.date(2026, 12, 3), moneda="EUR", presupuestable=True))
    except ErrorMotor as exc:
        return exc.codigo.value
    return None


def protegido(m, cli, hecho):
    """V15 por HTTP y por el motor, y V18 por el motor: codigo tipado y huella identica en los tres."""
    antes = c.huella()
    c.rechazo_sin_cambios(cli, anular_http(cli, m.owner, hecho), 409, NO_ANULABLE, antes)
    assert anular_motor(m.owner, hecho) == NO_ANULABLE and c.huella() == antes
    assert devolver_motor(m.owner, hecho) == NO_DEVOLVIBLE and c.huella() == antes


# ------------------------------------------------------------------ V15 + V18: matriz de A1-05
def test_v15_v18_w2_sin_obligaciones():
    m = b3.M()
    cli = m.cliente("2026-12-02T10:00:00")
    protegido(m, cli, w2(m, cli))


def test_v15_v18_w3_con_obligacion_activa():
    m = b3.M()
    cli = m.cliente("2026-12-02T10:00:00")
    hecho = w3(m, cli)
    assert m.obligaciones(hecho) == {"Simon": "190.00"}
    protegido(m, cli, hecho)


def _reducir(m, cli, hecho, via, importe):
    cuerpo = {"intencion_id": str(uuid.uuid4()), "importe": importe, "fecha": "2026-12-03"}
    if via == "pago":
        cuerpo["cuenta_id"] = str(m.mia)
    r = cli.post(f"/v1/posiciones/{obligacion_de(m, hecho)}/{via}", json=cuerpo, headers=h.AUTH)
    assert r.status_code == 200, r.text                                          # V19: admitido
    return r.json()


def test_v15_v18_w3_obligacion_parcialmente_liquidada_y_v19_no_toca_el_cobro():
    m = b3.M()
    cli = m.cliente("2026-12-03T10:00:00")
    hecho = w3(m, cli)
    foto = (m.efectos(hecho), m.atribuciones(hecho), m.prevision_estado(m.prevision(DIC)))
    assert _reducir(m, cli, hecho, "pago", "50.00")["estado"] == "ACTIVA"
    assert (m.efectos(hecho), m.atribuciones(hecho), m.prevision_estado(m.prevision(DIC))) == foto   # IC-2, P-4
    protegido(m, cli, hecho)


def test_v15_v18_w3_obligacion_liquidada_del_todo():
    m = b3.M()
    cli = m.cliente("2026-12-03T10:00:00")
    hecho = w3(m, cli)
    assert _reducir(m, cli, hecho, "pago", "190.00")["estado"] == "CERRADA"
    protegido(m, cli, hecho)


def test_v15_v18_w3_obligacion_condonada_y_v19_no_toca_el_cobro():
    m = b3.M()
    cli = m.cliente("2026-12-03T10:00:00")
    hecho = w3(m, cli)
    foto = (m.efectos(hecho), m.atribuciones(hecho), m.prevision_estado(m.prevision(DIC)))
    assert _reducir(m, cli, hecho, "perdon", "190.00")["estado"] == "CERRADA"
    assert (m.efectos(hecho), m.atribuciones(hecho), m.prevision_estado(m.prevision(DIC))) == foto
    protegido(m, cli, hecho)


def test_v15_v18_w3_sin_obligacion_positiva_por_redondeo():
    # O-REN-34: 0,01 con la vivienda 70/30 -> atribucion solo mia y ninguna obligacion; sigue siendo cobro de renta.
    m = b3.M(partes=(("yo", "70"), ("Simon", "30")))
    cli = m.cliente("2026-12-02T10:00:00")
    hecho = w3(m, cli, importe="0.01", obligacion=None)
    assert m.obligaciones(hecho) == {} and m.atribuciones(hecho) == {"yo": "0.01"}
    protegido(m, cli, hecho)


def test_v15_v18_categoria_sacada_de_la_rama_por_un_cambio_del_arbol():
    # Segundo contrato con la renta en una subcategoria de ALQUILER; tras cobrar, la subcategoria sale de la rama.
    m = b3.M()
    cli = m.cliente("2026-12-02T10:00:00")
    sub = b1._categoria(cli, "Habitaciones", ambito="INGRESO", parent=b5.raiz_alquiler(m), vivienda=False)
    inq = c.tercero(cli, "Inquilino B6")
    k2 = uuid.UUID(c.crear_firmado(cli, m.propiedad, inq, habitacion=3, inicio="2026-12-01",
                                   fecha_fin_prevista="2027-06-30", nombre=f"FUEN-3-{uuid.uuid4().hex[:4]}")["id"])
    b1.ok(b1.renta(cli, k2, "300.00", categoria_id=str(sub["id"])))
    regla = c.uno(m.owner, "SELECT regla_renta_id FROM gapto.contratos WHERE entidad_id = %s", (k2,))
    pid = c.uno(m.owner, "SELECT p.id FROM gapto.previsiones p JOIN gapto.regla_versiones v ON v.id = p.regla_version_id "
                         "WHERE v.regla_id = %s AND p.fecha_objetivo_regla = %s", (regla, DIC))
    hecho = uuid.UUID(b3.ok(m.cobrar(cli, pid, m.comp, "300.00", "2026-12-02", contrato=k2))["hecho_id"])
    rv = c.uno(m.owner, "SELECT row_version FROM gapto.categorias_financieras WHERE id = %s", (sub["id"],))
    b1.ok(c.post(cli, f"/v1/categorias/{sub['id']}/mover", {"parent_id": None, "row_version": rv}))
    assert not c.uno(m.owner, "SELECT EXISTS (SELECT 1 FROM gapto.categorias_financieras WHERE id = %s "
                              "AND parent_id IS NOT NULL)", (sub["id"],))
    protegido(m, cli, hecho)                                    # el discriminante no depende de la categoria actual


# ------------------------------------------------------------------ precedencia (oraculo tipado)
def test_v15_precede_a_posiciones_en_http_y_a_la_version_en_el_motor():
    m = b3.M()
    cli = m.cliente("2026-12-02T10:00:00")
    hecho = w3(m, cli, importe="300.00", obligacion="150.00")
    otro = w2(m, cli, "10.00")
    antes = c.huella()
    r = anular_http(cli, m.owner, hecho)
    assert (r.status_code, r.json()["codigo"]) == (409, NO_ANULABLE), r.text    # no HECHO_CON_REALIDAD_ASOCIADA
    assert anular_motor(m.owner, otro, desfase=7) == NO_ANULABLE                # no la version desfasada
    assert c.huella() == antes


def test_v18_precede_a_la_capacidad():
    m = b3.M()
    cli = m.cliente("2026-12-02T10:00:00")
    hecho = w2(m, cli)
    antes = c.huella()
    assert devolver_motor(m.owner, hecho, importe="9999.00") == NO_DEVOLVIBLE    # no EXCEDE_CAPACIDAD_REVERSIBLE
    assert c.huella() == antes


# ------------------------------------------------------------------ controles
def test_control_ingreso_ordinario_sigue_anulable_y_devolvible():
    m = b3.M()
    cli = m.cliente("2026-12-03T10:00:00")
    nomina = b1._categoria(cli, "Nómina", ambito="INGRESO", vivienda=False)
    uno = uuid.UUID(b3.ok(b5.ingreso(cli, m.mia, nomina["id"], fecha="2026-12-02"))["hecho_id"])
    otro = uuid.UUID(b3.ok(b5.ingreso(cli, m.mia, nomina["id"], fecha="2026-12-02"))["hecho_id"])
    assert devolver_motor(m.owner, uno) is None                                  # OP-13 sobre INGRESO ordinario
    r = anular_http(cli, m.owner, otro)
    assert r.status_code == 200, r.text
    assert c.uno(m.owner, "SELECT estado FROM gapto.hechos_financieros WHERE id = %s", (otro,)) == "ANULADO"


def test_http_devoluciones_sobre_un_cobro_de_renta_sigue_rechazado_por_f05():
    m = b3.M()
    cli = m.cliente("2026-12-03T10:00:00")
    hecho = w3(m, cli)
    antes = c.huella()
    _, r = dm.devolver(cli, hecho, fecha="2026-12-03")
    assert r.status_code == 409 and r.json()["codigo"] == "DEVOLUCION_ORIGEN_NO_GASTO", r.text
    assert c.huella() == antes


# ------------------------------------------------------------------ estatico: anclaje y orden
def _fuente(rel: str) -> str:
    return (RAIZ / rel).read_text(encoding="utf-8")


def _cuerpo(texto: str, inicio: str, fin: str) -> str:
    return texto[texto.index(inicio):texto.index(fin, texto.index(inicio))]


def test_discriminante_d1_sin_categoria_ni_contrato_ni_obligaciones():
    ps = _fuente("backend/app/services/previsiones_service.py")
    cuerpo = _cuerpo(ps, "def es_cobro_de_renta", "def _bloquear_reglas")
    codigo = cuerpo.split('"""')[-1]                                             # sin la docstring
    assert "clasificar_renta(" in codigo and "repo_gr.reglas_de_hecho(" in codigo and "CASOS_GENERICOS" in codigo
    for vedado in ("categoria", "concepto", "fecha_fin", "estado", "obligacion", "DERECHO", "OBLIGACION"):
        assert vedado not in codigo, vedado


def test_orden_de_las_guardas_v15_y_v18():
    at = _fuente("backend/app/services/anulacion_tesoreria_service.py")
    eleg = _cuerpo(at, "    def _elegibilidad", "    # Idempotencia")
    assert eleg.index("exigir_no_cobro_de_renta(sesion, hecho_id)") < eleg.index("# A-1")
    op = _cuerpo(at, "    def anular_registro", "    def _elegibilidad")
    assert op.index("self._identidad(") < op.index("self._elegibilidad(")
    ea = _fuente("backend/app/api/ejecucion_anulacion.py")
    http = _cuerpo(ea, "def anular_duplicado_http", "return unidad.ejecutar")
    assert http.index("gf.rechazo_hecho(") < http.index("proteger_cobro_de_renta(") < http.index("con_posiciones(")
    dv = _fuente("backend/app/services/devoluciones_service.py")
    dev = _cuerpo(dv, "    def devolver(", "    def _capacidad(")
    assert (dev.index("repo_rel.bloquear_hechos(sesion, [datos.hecho_original_id])")
            < dev.index("es_cobro_de_renta(sesion, datos.hecho_original_id)")
            < dev.index("repo_hechos.leer_estado(sesion, datos.hecho_original_id)")
            < dev.index("self._capacidad("))


def test_exclusion_compatible_op17_bloquea_el_hecho_antes_de_vincular():
    # El unico writer que crea un vinculo sobre un hecho existente (OP-17) toma el FNKU del hecho antes de regla y
    # prevision: la lectura D1 bajo ese mismo FNKU (V15/V18) es estable. La carrera real va en B9 (S-AJ08).
    ps = _fuente("backend/app/services/previsiones_service.py")
    vr = _cuerpo(ps, "    def _vincular_realidad", "\n    def ")
    assert vr.index("repo_rel.bloquear_hechos(sesion, [datos.hecho_id])") < vr.index("repo_reglas.bloquear_regla(")
