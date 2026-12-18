# ============================================================
# GAPTO MOBILE 2027
# Fichero: test_344_f06_04a_m2_b5_a7_v16.py
# Ruta: tests/api/test_344_f06_04a_m2_b5_a7_v16.py
# Descripcion: F06-04a M2 B5 (mandato 56f7f138…):
#   RN-13 / A7 (paquete RN v1.1; T5 op 3 G-03-a/b/c/e; contrato F06-04 E2 §7 O-REN-11): un ingreso con categoria de
#   la rama ALQUILER (por codigo, a cualquier profundidad) solo entra por el circuito de renta; si no,
#   INGRESO_ALQUILER_SIN_CONTRATO (422, 0 filas). Orden de locks de A2-02 en `registrar_ingreso_cobrado`
#   (OP22 por raiz -> CATEGORIAS -> INVERSIONES -> cuenta -> capacidad -> categoria FS), comprobado estaticamente;
#   la concurrencia real (C-L1..C-L5, S-AJ08) va en B9.
#   RN-13b / G-REN-V16-INALC (adenda A2 r1 A2-01): «corregir-categoria» rechaza con su restriccion de procedencia
#   (NO_IMPORTADO) un INGRESO ordinario nuevo, un cobro W2 y un cobro W3, y conserva el control positivo V3;
#   estatico: la restriccion V3 sigue y ninguna via nueva reclasifica cobros W2/W3.
# Version: 0.1.0 (F06-04a M2 B5)
# ============================================================

from __future__ import annotations

import ast
import datetime as dt
import pathlib
import uuid

import f05_05_helpers as x
import f05_06_m2_helpers as m2
import f06_02_03_helpers as c
import test_340_f06_04a_m2_b1_alta_renta as b1
import test_342_f06_04a_m2_b3_cobro as b3
import vs01_api_helpers as h

RAIZ = pathlib.Path(__file__).resolve().parents[2]
DIC = dt.date(2026, 12, 1)


def raiz_alquiler(m) -> uuid.UUID:
    return c.uno(m.owner, "SELECT id FROM gapto.categorias_financieras WHERE codigo = 'ALQUILER'")


def ingreso(cli, cta, categoria_id, *, intencion=None, fecha="2026-12-02", importe="320.00"):
    cuerpo = {"intencion_id": str(intencion or uuid.uuid4()), "importe": importe, "moneda": "EUR",
              "fecha_hecho": fecha, "cuenta_id": str(cta), "presupuestable": True, "atribucion": "SOLO_MIO",
              "categoria": x._cat(categoria_id), "nota": None}
    return cli.post(x.INGRESO, json=cuerpo, headers=h.AUTH)


# ------------------------------------------------------------------ RN-13 / A7
def test_o_ren_11_ingreso_en_subcategoria_de_alquileres_sin_contrato():
    m = b3.M()
    cli = m.cliente("2026-12-02T10:00:00")
    sub = b1._categoria(cli, "Habitaciones", parent=raiz_alquiler(m))
    antes = c.huella()
    c.rechazo_sin_cambios(cli, ingreso(cli, m.mia, sub["id"]), 422, "INGRESO_ALQUILER_SIN_CONTRATO", antes)


def test_g_03_e_la_raiz_y_un_nieto_tambien():
    m = b3.M()
    cli = m.cliente("2026-12-02T10:00:00")
    sub = b1._categoria(cli, "Habitaciones", parent=raiz_alquiler(m))
    nieto = b1._categoria(cli, "Hab. 2", parent=sub["id"])
    antes = c.huella()
    for cat in (raiz_alquiler(m), nieto["id"]):
        c.rechazo_sin_cambios(cli, ingreso(cli, m.mia, cat), 422, "INGRESO_ALQUILER_SIN_CONTRATO", antes)


def test_g_03_a_renombrar_alquileres_no_abre_el_hueco():
    m = b3.M()
    cli = m.cliente("2026-12-02T10:00:00")
    rid = raiz_alquiler(m)
    rv = c.uno(m.owner, "SELECT row_version FROM gapto.categorias_financieras WHERE id = %s", (rid,))
    b1.ok(c.post(cli, f"/v1/categorias/{rid}/renombrar", {"nombre": "Pisos", "row_version": rv}))
    antes = c.huella()
    c.rechazo_sin_cambios(cli, ingreso(cli, m.mia, rid), 422, "INGRESO_ALQUILER_SIN_CONTRATO", antes)


def test_ingreso_ordinario_fuera_de_la_rama_y_sin_categoria_se_admite():
    m = b3.M()
    cli = m.cliente("2026-12-02T10:00:00")
    otra = b1._categoria(cli, "Nómina", ambito="INGRESO", vivienda=False)
    assert ingreso(cli, m.mia, otra["id"]).status_code == 200
    assert ingreso(cli, m.mia, None).status_code == 200


def test_g_03_c_la_renta_entra_por_el_circuito_de_renta():
    m = b3.M()
    cli = m.cliente("2026-12-02T10:00:00")
    assert ingreso(cli, m.comp, raiz_alquiler(m), importe="380.00").status_code == 422
    r = b3.ok(m.cobrar(cli, m.prevision(DIC), m.comp, "380.00", "2026-12-02"))
    cat = c.uno(m.owner, "SELECT categoria_id FROM gapto.hecho_efectos WHERE hecho_id = %s", (r["hecho_id"],))
    from app.categorias import lecturas  # noqa: F401  (la rama se comprueba por SQL de la propia prueba)
    assert c.uno(m.owner, "WITH RECURSIVE a(id, parent_id, codigo) AS (SELECT id, parent_id, codigo FROM "
                          "gapto.categorias_financieras WHERE id = %s UNION ALL SELECT p.id, p.parent_id, p.codigo "
                          "FROM gapto.categorias_financieras p JOIN a ON p.id = a.parent_id) "
                          "SELECT bool_or(codigo = 'ALQUILER') FROM a", (cat,)) is True


def test_replay_de_una_intencion_ya_materializada_no_se_revalida():
    # Identidad antes que revalidacion: un ingreso registrado en una categoria que DESPUES entra en la rama se
    # reenvia con la misma intencion y responde idempotente (no reclasifica la historia: G-03-d/f).
    m = b3.M()
    cli = m.cliente("2026-12-02T10:00:00")
    cat = b1._categoria(cli, "Trasteros")
    iid = uuid.uuid4()
    assert ingreso(cli, m.mia, cat["id"], intencion=iid).status_code == 200
    rv = c.uno(m.owner, "SELECT row_version FROM gapto.categorias_financieras WHERE id = %s", (cat["id"],))
    b1.ok(c.post(cli, f"/v1/categorias/{cat['id']}/mover", {"parent_id": str(raiz_alquiler(m)), "row_version": rv}))
    antes = c.huella()
    r = ingreso(cli, m.mia, cat["id"], intencion=iid)
    assert r.status_code == 200 and r.json()["idempotente"] is True and c.huella() == antes


def _llamadas_en_orden(fichero: str, funcion: str) -> list[str]:
    arbol = ast.parse((RAIZ / fichero).read_text(encoding="utf-8"))
    fn = next(n for n in ast.walk(arbol) if isinstance(n, ast.FunctionDef) and n.name == funcion)
    op = next(n for n in ast.walk(fn) if isinstance(n, ast.FunctionDef) and n.name == "operacion")
    nombres = []
    for n in ast.walk(op):
        if isinstance(n, ast.Call):
            f = n.func
            nombres.append((n.lineno, n.col_offset, f.attr if isinstance(f, ast.Attribute) else getattr(f, "id", "")))
    return [nm for _, _, nm in sorted(nombres)]


def test_a2_02_orden_de_locks_del_ingreso_cobrado():
    orden = _llamadas_en_orden("backend/app/api/ejecucion_registro.py", "registrar_ingreso_cobrado")
    claves = ["tomar_advisory_raiz", "tomar_advisory_del_catalogo", "tomar_inversiones", "bloquear_cuentas",
              "rechazo_cuenta", "validar_categoria_y_magnitudes", "en_rama_alquiler", "registrar_hecho_compuesto"]
    posiciones = [orden.index(k) for k in claves]
    assert posiciones == sorted(posiciones), list(zip(claves, posiciones))
    assert orden.count("tomar_advisory_del_catalogo") == 1


def test_a2_02_la_excepcion_a_f05_01_r11_es_solo_del_ingreso_cobrado():
    # Ningun otro modulo de backend/app/api toma el advisory de categorias (los demas escritores conservan R11).
    tomadores = []
    for p in sorted((RAIZ / "backend/app/api").glob("*.py")):
        if "tomar_advisory_del_catalogo" in p.read_text(encoding="utf-8"):
            tomadores.append(p.name)
    assert tomadores == ["ejecucion_registro.py"]
    t = (RAIZ / "backend/app/api/ejecucion_registro.py").read_text(encoding="utf-8")
    assert t.count("serv_cat.tomar_advisory_del_catalogo(") == 1        # solo en registrar_ingreso_cobrado


# ------------------------------------------------------------------ RN-13b / G-REN-V16-INALC (A2-01)
def _corregir(cli, hid, cat):
    e = cli.get(f"/v1/hechos/{hid}/edicion", headers=h.AUTH)
    assert e.status_code == 200, e.text
    cuerpo = {"intencion_id": str(uuid.uuid4()), "row_version": e.json()["row_version"],
              "motivo": "Categoría mal asignada", "categoria_id": str(cat)}
    return cli.post(f"/v1/hechos/{hid}/corregir-categoria", json=cuerpo, headers=h.AUTH)


def test_v16_inalc_ingreso_2027_y_cobros_w2_w3_rechazados_por_procedencia():
    m = b3.M(importe="320.00")
    cli = m.cliente("2026-12-02T10:00:00")
    otra = b1._categoria(cli, "Nómina", ambito="INGRESO", vivienda=False)
    sub = b1._categoria(cli, "Habitaciones", parent=raiz_alquiler(m))
    ordinario = uuid.UUID(b3.ok(ingreso(cli, m.mia, otra["id"]))["hecho_id"])
    w2 = uuid.UUID(b3.ok(m.cobrar(cli, m.prevision(DIC), m.comp, "100.00", "2026-12-02"))["hecho_id"])
    w3 = uuid.UUID(b3.ok(m.cobrar(cli, m.prevision(DIC), m.mia, "100.00", "2026-12-02",
                                  obligaciones=[("Simon", "50.00")]))["hecho_id"])
    for hid, destino in ((ordinario, sub["id"]), (w2, otra["id"]), (w3, otra["id"])):
        antes = c.huella()
        r = _corregir(cli, hid, destino)
        assert r.status_code == 409, r.text
        assert (r.json()["codigo"], r.json()["detalle"]["motivo"]) == ("CATEGORIA_V3_NO_CORREGIBLE", "NO_IMPORTADO")
        assert c.huella() == antes


def test_v16_inalc_control_positivo_hecho_importado_de_v3():
    m = b3.M()
    cli = m.cliente("2026-12-02T10:00:00")
    otra = b1._categoria(cli, "Nómina", ambito="INGRESO", vivienda=False)
    hid = uuid.UUID(b3.ok(ingreso(cli, m.mia, None, importe="90.00"))["hecho_id"])
    m2.marcar_v3(m.owner, hid)
    assert _corregir(cli, hid, otra["id"]).status_code == 200


def test_v16_inalc_estatico_restriccion_v3_y_sin_vias_nuevas():
    edicion = (RAIZ / "backend/app/actividad/edicion.py").read_text(encoding="utf-8")
    cuerpo = edicion[edicion.index("def motivo_categoria_v3"):edicion.index("def _categoria_v3")]
    assert 'if not repo.importado(sesion, [("hechos_financieros", hecho_id)]):\n        return "NO_IMPORTADO", None' \
        in cuerpo
    assert cuerpo.index("NO_IMPORTADO") < cuerpo.index("HECHO_ANULADO")
    v3 = (RAIZ / "backend/app/api/ejecucion_categoria_v3.py").read_text(encoding="utf-8")
    assert "motivo_categoria_v3(" in v3
    for p in sorted((RAIZ / "backend/app/alquileres").glob("*.py")):
        t = p.read_text(encoding="utf-8")
        for vedado in ("CorreccionesService", "corregir_categoria_v3", "correcciones_service", "corregir_hecho"):
            assert vedado not in t, (p.name, vedado)
