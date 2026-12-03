# ============================================================
# GAPTO MOBILE 2027
# Fichero: test_340_f06_04a_m2_b1_alta_renta.py
# Ruta: tests/api/test_340_f06_04a_m2_b1_alta_renta.py
# Descripcion: F06-04a M2 B1 (mandato 56f7f138…): oraculos de W1 (contrato F06-04 E2 §7: O-REN-01, 01b(1), 01c, 02,
#   02b, 02c, 02e, 03, 19, 20 y fin el 15), de la marca ALQUILER y sus protecciones (RN-14; T5 op 13: O-13a, G-13-a..h)
#   y de GC (O-REN-33). Como gapto_runtime con RLS (cliente HTTP real con `rentas_04a=True`; las rutas de renta NO
#   se exponen fuera de los tests). Todo rechazo comprueba 0 filas con la huella completa de la base.
#   La concurrencia (O-REN-01b (2)/(3), C-L4, GC ∥ W1) va en B9, en serie y determinista.
# Version: 0.1.0 (F06-04a M2 B1)
#   0.2.0 F06-04a M2 B1-fix (decision 2026-12-03u): presupuestable de la raiz creada, de una existente y de la regla.
# ============================================================

from __future__ import annotations

import ast
import datetime as dt
import decimal
import pathlib
import uuid

import pytest

import f05_05_helpers as x5
import f06_02_03_helpers as c
import vs01_api_helpers as h

D = decimal.Decimal
RAIZ = pathlib.Path(__file__).resolve().parents[2]


# ------------------------------------------------------------------ entorno
def entorno(iso: str = "2026-12-01T10:00:00"):
    """Owner nuevo (zona por defecto del usuario), dos cuentas y cliente con las rutas de renta (solo test)."""
    owner, actor = h.crear_tenant()
    h.crear_cuenta(owner, [(actor, 100)], tipo="CORRIENTE")
    h.crear_cuenta(owner, [(actor, 100)], tipo="AHORRO")
    cli = h.cliente(owner, reloj=x5.reloj(iso), rentas_04a=True)
    return owner, actor, cli


def contrato(cli, *, inicio="2026-12-01", fin="2027-06-30", habitacion=2, nombre=None) -> dict:
    pid, inq = c.propiedad(cli), c.tercero(cli, "Inquilina")
    return c.crear_firmado(cli, pid, inq, habitacion=habitacion, inicio=inicio, fecha_fin_prevista=fin,
                           nombre=nombre or f"FUEN-{habitacion}-{uuid.uuid4().hex[:4]}")


def marca_nueva(nombre="Alquileres") -> dict:
    return {"categoria_id": str(uuid.uuid4()), "nombre": nombre}


def renta(cli, contrato_id, importe="380.00", *, intencion=None, marca=None, **extra):
    cuerpo = {"intencion_id": str(intencion or uuid.uuid4()), "importe": importe}
    if marca is not None:
        cuerpo["marca_alquiler"] = marca
    cuerpo.update(extra)
    return c.post(cli, f"/v1/contratos/{contrato_id}/renta", cuerpo)


def ok(r) -> dict:
    assert r.status_code == 200, r.text
    return r.json()


def previsiones(r) -> list[tuple[str, str, str]]:
    return [(p["fecha_esperada"], D(p["importe"]).quantize(D("0.01")).to_eng_string(), p["estado"])
            for p in r["previsiones"]]


def suma(r) -> D:
    return sum((D(p["importe"]) for p in r["previsiones"]), D("0")).quantize(D("0.01"))


def cuenta(owner, sql, params=()):
    return c.uno(owner, sql, params)


def sin_realidad(owner):
    for t in ("hechos_financieros", "movimientos_tesoreria", "derechos_obligaciones_financieras"):
        assert cuenta(owner, f"SELECT count(*) FROM gapto.{t}") == 0, t


# ------------------------------------------------------------------ O-REN-01 / 01b / 01c
def test_o_ren_01_alta_fuen2_siete_previsiones_y_marca_nueva():
    owner, _, cli = entorno("2026-12-01T10:00:00")
    k = contrato(cli)
    r = ok(renta(cli, k["id"], "380.00", marca=marca_nueva()))
    assert previsiones(r) == [(f"{m}-01", "380.00", "ABIERTA") for m in
                              ("2026-12", "2027-01", "2027-02", "2027-03", "2027-04", "2027-05", "2027-06")]
    assert suma(r) == D("2660.00")
    sin_realidad(owner)
    # R-01: regla vinculada al contrato, con entidad_origen_id = contrato y mismo owner
    assert cuenta(owner, "SELECT count(*) FROM gapto.contratos c JOIN gapto.reglas_financieras r "
                         "ON r.id = c.regla_renta_id AND r.entidad_origen_id = c.entidad_id "
                         "WHERE c.entidad_id = %s", (k["id"],)) == 1
    # marca: raiz nueva AMBOS, asociada a vivienda y con codigo ALQUILER
    assert cuenta(owner, "SELECT count(*) FROM gapto.categorias_financieras WHERE codigo = 'ALQUILER' "
                         "AND ambito = 'AMBOS' AND asociada_vivienda AND parent_id IS NULL") == 1


def test_o_ren_01b_segunda_alta_con_otra_intencion_renta_ya_existe():
    owner, _, cli = entorno()
    k = contrato(cli)
    ok(renta(cli, k["id"], marca=marca_nueva()))
    antes = c.huella()
    c.rechazo_sin_cambios(cli, renta(cli, k["id"], "381.00"), 409, "RENTA_YA_EXISTE", antes)


def test_o_ren_01c_fin_previsto_no_admitido():
    owner, _, cli = entorno()
    k = contrato(cli, fin="2027-06-20")
    antes = c.huella()
    c.rechazo_sin_cambios(cli, renta(cli, k["id"], marca=marca_nueva()), 422, "FIN_PREVISTO_NO_ADMITIDO", antes)


def test_fin_de_contrato_requerido():
    owner, _, cli = entorno()
    pid, inq = c.propiedad(cli), c.tercero(cli, "Inquilina")
    k = c.crear_firmado(cli, pid, inq, habitacion=2, inicio="2026-12-01", nombre="SIN-FIN")
    antes = c.huella()
    c.rechazo_sin_cambios(cli, renta(cli, k["id"], marca=marca_nueva()), 422, "FIN_DE_CONTRATO_REQUERIDO", antes)


# ------------------------------------------------------------------ O-REN-02 (R-04 mes en curso)
def test_o_ren_02_contrato_en_marcha_desde_el_mes_en_curso():
    owner, _, cli = entorno("2026-12-01T10:00:00")
    k = contrato(cli, inicio="2026-09-01")
    r = ok(renta(cli, k["id"], "378.00", marca=marca_nueva()))
    assert [p[0] for p in previsiones(r)] == [f"{m}-01" for m in
                                              ("2026-12", "2027-01", "2027-02", "2027-03", "2027-04", "2027-05", "2027-06")]
    assert suma(r) == D("2646.00")


def test_o_ren_02b_inicio_15_del_mes_en_curso_medio_mes():
    owner, _, cli = entorno("2026-12-10T10:00:00")
    k = contrato(cli, inicio="2026-12-15")
    r = ok(renta(cli, k["id"], "378.00", marca=marca_nueva()))
    p = previsiones(r)
    assert p[0] == ("2026-12-15", "189.00", "ABIERTA")
    assert p[1:] == [(f"{m}-01", "378.00", "ABIERTA") for m in
                     ("2027-01", "2027-02", "2027-03", "2027-04", "2027-05", "2027-06")]
    assert suma(r) == D("2457.00")


def test_o_ren_02c_inicio_futuro_el_15():
    owner, _, cli = entorno("2026-12-01T10:00:00")
    k = contrato(cli, inicio="2027-02-15")
    r = ok(renta(cli, k["id"], "380.00", marca=marca_nueva()))
    assert previsiones(r) == [("2027-02-15", "190.00", "ABIERTA")] + [
        (f"{m}-01", "380.00", "ABIERTA") for m in ("2027-03", "2027-04", "2027-05", "2027-06")]
    assert suma(r) == D("1710.00")


@pytest.mark.parametrize("instante,n,total", [("2026-11-30T22:30:00", 8, "3024.00"),   # 23:30 en Madrid, 30-11
                                              ("2026-11-30T23:30:00", 7, "2646.00")])  # 00:30 en Madrid, 01-12
def test_o_ren_02e_mes_en_curso_en_la_zona_del_owner(instante, n, total):
    owner, _, cli = entorno(instante)
    k = contrato(cli, inicio="2026-09-01")
    r = ok(renta(cli, k["id"], "378.00", marca=marca_nueva()))
    assert len(r["previsiones"]) == n and suma(r) == D(total)


def test_o_ren_03_alle_en_marcha_desde_2024():
    owner, _, cli = entorno("2026-12-10T10:00:00")
    k = contrato(cli, inicio="2024-09-01", fin="2027-08-31", habitacion=3)
    r = ok(renta(cli, k["id"], "550.00", marca=marca_nueva()))
    p = previsiones(r)
    assert p[0] == ("2026-12-01", "550.00", "ABIERTA") and p[-1] == ("2027-08-01", "550.00", "ABIERTA")
    assert len(p) == 9 and suma(r) == D("4950.00")


def test_o_ren_19_inicio_15_enero():
    owner, _, cli = entorno("2026-12-01T10:00:00")
    k = contrato(cli, inicio="2027-01-15")
    r = ok(renta(cli, k["id"], "378.00", marca=marca_nueva()))
    assert previsiones(r)[0] == ("2027-01-15", "189.00", "ABIERTA")


def test_o_ren_20_medio_mes_sin_propuesta_y_con_importe_tecleado():
    owner, _, cli = entorno("2026-12-01T10:00:00")
    k = contrato(cli, inicio="2027-01-15")
    antes = c.huella()
    c.rechazo_sin_cambios(cli, renta(cli, k["id"], "561.01", marca=marca_nueva()), 422, "MEDIO_MES_SIN_PROPUESTA",
                          antes)
    r = ok(renta(cli, k["id"], "561.01", marca=marca_nueva(), importe_medio_mes="280.50"))
    assert previsiones(r)[0] == ("2027-01-15", "280.50", "ABIERTA")


def test_fin_el_15_ultimo_mes_medio():
    owner, _, cli = entorno("2026-12-01T10:00:00")
    k = contrato(cli, fin="2027-06-15")
    r = ok(renta(cli, k["id"], "380.00", marca=marca_nueva()))
    assert previsiones(r)[-1] == ("2027-06-01", "190.00", "ABIERTA")
    assert suma(r) == D("2470.00")


# ------------------------------------------------------------------ replay e identidad
def test_replay_identico_y_misma_intencion_con_otro_contenido():
    owner, _, cli = entorno()
    k = contrato(cli)
    intencion, marca = uuid.uuid4(), marca_nueva()
    primera = ok(renta(cli, k["id"], intencion=intencion, marca=marca))
    antes = c.huella()
    otra = ok(renta(cli, k["id"], intencion=intencion, marca=marca))
    assert otra["idempotente"] is True and otra["regla_id"] == primera["regla_id"]
    assert otra["previsiones"] == primera["previsiones"] and c.huella() == antes
    c.rechazo_sin_cambios(cli, renta(cli, k["id"], "390.00", intencion=intencion, marca=marca), 409,
                          "IDENTIDAD_REUTILIZADA_CON_OTRA_INTENCION", antes)


# ------------------------------------------------------------------ marca ALQUILER (RN-14; T5 op 13)
def _categoria(cli, nombre, ambito="AMBOS", parent=None, vivienda=True) -> dict:
    cid = uuid.uuid4()
    r = c.post(cli, "/v1/categorias", {"id": str(cid), "nombre": nombre, "parent_id": parent and str(parent),
                                       "ambito": ambito, "presupuestable_default": False})
    cat = ok(r)["categoria"]
    if vivienda:
        cat = ok(c.post(cli, f"/v1/categorias/{cid}/vivienda",
                        {"asociada_vivienda": True, "row_version": cat["row_version"]}))["categoria"]
    return cat


def test_primera_renta_sin_marca_se_rechaza_sin_filas():
    owner, _, cli = entorno()
    k = contrato(cli)
    antes = c.huella()
    c.rechazo_sin_cambios(cli, renta(cli, k["id"]), 409, "MARCA_ALQUILER_REQUERIDA", antes)


def test_marca_categoria_existente_y_segunda_renta_la_reutiliza():
    owner, _, cli = entorno()
    cat = _categoria(cli, "Alquileres")
    k1, k2 = contrato(cli, habitacion=1), contrato(cli, habitacion=2)
    r1 = ok(renta(cli, k1["id"], marca={"categoria_id": cat["id"], "row_version": cat["row_version"]}))
    assert r1["categoria_marcada"] == cat["id"]
    ok(renta(cli, k2["id"]))                                     # sin marca: usa la raiz ya marcada
    assert cuenta(owner, "SELECT codigo FROM gapto.categorias_financieras WHERE id = %s", (cat["id"],)) == "ALQUILER"


def test_o_13a_marcar_dos_veces_la_misma_es_idempotente():
    owner, _, cli = entorno()
    cat = _categoria(cli, "Alquileres")
    k1, k2 = contrato(cli, habitacion=1), contrato(cli, habitacion=2)
    marca = {"categoria_id": cat["id"], "row_version": cat["row_version"]}
    ok(renta(cli, k1["id"], marca=marca))
    ok(renta(cli, k2["id"], marca=marca))                        # la misma categoria: sin cambios en ella
    assert cuenta(owner, "SELECT count(*) FROM gapto.categorias_financieras WHERE codigo = 'ALQUILER'") == 1


@pytest.mark.parametrize("ambito,vivienda", [("INGRESO", False), ("GASTO", True), ("AMBOS", False)])
def test_candidata_no_admitida(ambito, vivienda):
    owner, _, cli = entorno()
    cat = _categoria(cli, "Candidata", ambito=ambito, vivienda=vivienda)
    k = contrato(cli)
    antes = c.huella()
    c.rechazo_sin_cambios(cli, renta(cli, k["id"], marca={"categoria_id": cat["id"], "row_version": cat["row_version"]}),
                          422, "CATEGORIA_ALQUILER_NO_ADMITIDA", antes)


def test_g_13_e_no_se_reasigna_un_codigo_previo():
    owner, _, cli = entorno()
    cat = _categoria(cli, "Con otro codigo")
    h.como_owner(owner, "UPDATE gapto.categorias_financieras SET codigo = 'OTRO' WHERE id = %s", (cat["id"],))
    k = contrato(cli)
    antes = c.huella()
    c.rechazo_sin_cambios(cli, renta(cli, k["id"], marca={"categoria_id": cat["id"], "row_version": cat["row_version"]}),
                          409, "CODIGO_YA_ASIGNADO", antes)


def test_otra_raiz_alquiler_ya_existente_codigo_ya_asignado():
    owner, _, cli = entorno()
    k1, k2 = contrato(cli, habitacion=1), contrato(cli, habitacion=2)
    ok(renta(cli, k1["id"], marca=marca_nueva()))
    antes = c.huella()
    c.rechazo_sin_cambios(cli, renta(cli, k2["id"], marca=marca_nueva("Otra")), 409, "CODIGO_YA_ASIGNADO", antes)


def test_rechazo_del_contrato_deshace_la_marca_ya_escrita():
    owner, _, cli = entorno()
    cat = _categoria(cli, "Alquileres")
    k = contrato(cli, fin="2027-06-20")                          # el rechazo llega DESPUES de escribir la marca
    antes = c.huella()
    c.rechazo_sin_cambios(cli, renta(cli, k["id"], marca={"categoria_id": cat["id"], "row_version": cat["row_version"]}),
                          422, "FIN_PREVISTO_NO_ADMITIDO", antes)


def test_categoria_de_la_renta_fuera_de_la_rama():
    owner, _, cli = entorno()
    fuera = _categoria(cli, "Otros ingresos", ambito="INGRESO", vivienda=False)
    k = contrato(cli)
    antes = c.huella()
    c.rechazo_sin_cambios(cli, renta(cli, k["id"], marca=marca_nueva(), categoria_id=fuera["id"]), 422,
                          "CATEGORIA_FUERA_DE_RAMA_ALQUILER", antes)


def test_categoria_de_la_renta_subcategoria_de_la_rama():
    owner, _, cli = entorno()
    k1, k2 = contrato(cli, habitacion=1), contrato(cli, habitacion=2)
    ok(renta(cli, k1["id"], marca=marca_nueva()))
    raiz = cuenta(owner, "SELECT id FROM gapto.categorias_financieras WHERE codigo = 'ALQUILER'")
    hab = _categoria(cli, "Habitaciones", ambito="INGRESO", parent=raiz, vivienda=False)
    ok(renta(cli, k2["id"], categoria_id=hab["id"]))
    assert cuenta(owner, "SELECT count(*) FROM gapto.previsiones WHERE categoria_id = %s", (hab["id"],)) == 7


# ------------------------------------------------------------------ protecciones de la raiz (a, b, f, g) y G-13-h
@pytest.fixture()
def con_raiz():
    owner, _, cli = entorno()
    padre = _categoria(cli, "Ingresos", ambito="AMBOS", vivienda=False)
    raiz = _categoria(cli, "Alquileres", ambito="AMBOS", parent=padre["id"])
    k = contrato(cli)
    ok(renta(cli, k["id"], marca={"categoria_id": raiz["id"], "row_version": raiz["row_version"]}))
    return owner, cli, padre, raiz


def _rv(owner, cid) -> int:
    return cuenta(owner, "SELECT row_version FROM gapto.categorias_financieras WHERE id = %s", (cid,))


def test_proteccion_a_desactivar_la_raiz(con_raiz):
    owner, cli, padre, raiz = con_raiz
    antes = c.huella()
    for modo in ("SOLO_SI_SIN_HIJOS_ACTIVOS", "RAMA"):
        c.rechazo_sin_cambios(cli, c.post(cli, f"/v1/categorias/{raiz['id']}/desactivar",
                                          {"modo": modo, "row_version": _rv(owner, raiz["id"])}),
                              422, "CATEGORIA_FIJA_PROTEGIDA", antes)


def test_proteccion_b_desactivar_un_ancestro_que_la_contiene(con_raiz):
    owner, cli, padre, raiz = con_raiz
    antes = c.huella()
    c.rechazo_sin_cambios(cli, c.post(cli, f"/v1/categorias/{padre['id']}/desactivar",
                                      {"modo": "RAMA", "row_version": _rv(owner, padre["id"])}),
                          422, "CATEGORIA_FIJA_PROTEGIDA", antes)


def test_proteccion_f_ambito_sin_ingreso(con_raiz):
    owner, cli, padre, raiz = con_raiz
    antes = c.huella()
    r = c.post(cli, f"/v1/categorias/{raiz['id']}/ambito",
               {"ambito": "GASTO", "confirmacion_uso": {}, "row_version": _rv(owner, raiz["id"])})
    c.rechazo_sin_cambios(cli, r, 422, "CATEGORIA_FIJA_PROTEGIDA", antes)


def test_proteccion_g_retirar_la_marca_de_vivienda(con_raiz):
    owner, cli, padre, raiz = con_raiz
    antes = c.huella()
    c.rechazo_sin_cambios(cli, c.post(cli, f"/v1/categorias/{raiz['id']}/vivienda",
                                      {"asociada_vivienda": False, "row_version": _rv(owner, raiz["id"])}),
                          422, "CATEGORIA_FIJA_PROTEGIDA", antes)


def test_subcategoria_no_protegida_y_aviso_al_mover(con_raiz):
    owner, cli, padre, raiz = con_raiz
    sub = _categoria(cli, "Habitaciones", ambito="INGRESO", parent=raiz["id"], vivienda=False)
    fuera = ok(c.post(cli, f"/v1/categorias/{sub['id']}/mover", {"parent_id": None, "row_version": sub["row_version"]}))
    assert fuera["aviso"] == ("Los ingresos que registres en esta categoría a partir de ahora dejarán de contar como "
                              "renta de alquiler.")
    dentro = ok(c.post(cli, f"/v1/categorias/{sub['id']}/mover",
                       {"parent_id": raiz["id"], "row_version": fuera["categoria"]["row_version"]}))
    assert dentro["aviso"] == ("Los ingresos que registres en esta categoría a partir de ahora contarán como renta de "
                               "alquiler.")
    quieto = ok(c.post(cli, f"/v1/categorias/{sub['id']}/renombrar",
                       {"nombre": "Habitaciones FUEN", "row_version": dentro["categoria"]["row_version"]}))
    assert quieto["aviso"] is None
    des = ok(c.post(cli, f"/v1/categorias/{sub['id']}/desactivar",
                    {"modo": "RAMA", "row_version": quieto["categoria"]["row_version"]}))
    assert des["categoria"]["enabled"] is False                   # la subcategoria no esta protegida (D-7q-40 a)


def test_g_13_a_la_rama_es_por_codigo_no_por_nombre():
    owner, _, cli = entorno()
    k = contrato(cli)
    ok(renta(cli, k["id"], marca=marca_nueva("Rentas")))           # otro nombre: la rama la da el codigo
    raiz = cuenta(owner, "SELECT id FROM gapto.categorias_financieras WHERE codigo = 'ALQUILER'")
    falsa = _categoria(cli, "Alquileres", ambito="INGRESO", vivienda=False)   # se llama asi pero no es la rama
    sub = _categoria(cli, "Habitaciones", ambito="INGRESO", parent=falsa["id"], vivienda=False)
    k2 = contrato(cli, habitacion=3)
    antes = c.huella()
    c.rechazo_sin_cambios(cli, renta(cli, k2["id"], categoria_id=sub["id"]), 422, "CATEGORIA_FUERA_DE_RAMA_ALQUILER",
                          antes)
    assert raiz is not None


# ------------------------------------------------------------------ G-13-g (traduccion del 23505 por identidad)
def test_g_13_g_23505_del_codigo_se_traduce_a_categoria_en_conflicto():
    import psycopg
    from app.categorias import servicio as serv_cat

    class _Diag:
        constraint_name = "uq_categorias_financieras__owner_codigo"
        context = None

    class _Exc(psycopg.errors.UniqueViolation):
        @property
        def diag(self):
            return _Diag()

    assert serv_cat._traducir_fisico(_Exc()) == "CATEGORIA_EN_CONFLICTO"


# ------------------------------------------------------------------ GC (O-REN-33)
def test_o_ren_33_gc_fin_previsto_con_renta():
    owner, _, cli = entorno()
    k = contrato(cli)
    ok(renta(cli, k["id"], marca=marca_nueva()))
    k = c.leer(cli, k["id"])
    antes = c.huella()
    r = c.post(cli, c.ruta(k["id"], "/editar"), c.cuerpo_v(k, fecha_fin_prevista="2027-07-31", motivo="prorroga"))
    c.rechazo_sin_cambios(cli, r, 409, "FIN_PREVISTO_CON_RENTA", antes)
    # el mismo valor reenviado no es un cambio: no se rechaza por GC
    r = c.post(cli, c.ruta(k["id"], "/editar"), c.cuerpo_v(k, fecha_fin_prevista="2027-06-30", notas="nota"))
    assert r.status_code == 200, r.text


def test_gc_sin_renta_se_edita_como_hoy():
    owner, _, cli = entorno()
    k = contrato(cli)
    r = c.post(cli, c.ruta(k["id"], "/editar"), c.cuerpo_v(k, fecha_fin_prevista="2027-07-31", motivo="prorroga"))
    assert r.status_code == 200, r.text


# ------------------------------------------------------------------ estatica: W1 no bloquea la propiedad (D-M2-B1-01)
def test_w1_no_toma_el_lock_de_propiedad_ni_el_preludio_de_contratos():
    arbol = ast.parse((RAIZ / "backend/app/alquileres/alta.py").read_text(encoding="utf-8"))
    llamadas = {(n.func.value.id if isinstance(n.func, ast.Attribute) and isinstance(n.func.value, ast.Name) else "",
                 n.func.attr if isinstance(n.func, ast.Attribute) else getattr(n.func, "id", ""))
                for n in ast.walk(arbol) if isinstance(n, ast.Call)}
    assert ("repo_prop", "bloquear") not in llamadas
    assert not any(attr in ("abrir", "bloquear_intencion_propiedad") for _, attr in llamadas)


def test_sin_rentas_04a_la_ruta_no_existe():
    owner, actor = h.crear_tenant()
    cli = h.cliente(owner, reloj=x5.reloj("2026-12-01T10:00:00"))
    r = c.post(cli, f"/v1/contratos/{uuid.uuid4()}/renta", {"intencion_id": str(uuid.uuid4()), "importe": "380.00"})
    assert r.status_code in (404, 405), r.text


# ------------------------------------------------------------------ B1-fix: presupuestable (decision 2026-12-03u)
def test_b1fix_raiz_creada_presupuestable_default_true():
    owner, _, cli = entorno()
    k = contrato(cli)
    ok(renta(cli, k["id"], marca=marca_nueva()))
    assert cuenta(owner, "SELECT presupuestable_default FROM gapto.categorias_financieras "
                         "WHERE codigo = 'ALQUILER'") is True


def test_b1fix_categoria_existente_marcada_conserva_su_presupuestable_default():
    owner, _, cli = entorno()
    cat = _categoria(cli, "Alquileres")                          # creada por el usuario con false
    k = contrato(cli)
    ok(renta(cli, k["id"], marca={"categoria_id": cat["id"], "row_version": cat["row_version"]}))
    assert cuenta(owner, "SELECT presupuestable_default FROM gapto.categorias_financieras WHERE id = %s",
                  (cat["id"],)) is False
    # la regla de renta lo lleva explicito aunque la categoria proponga false
    assert cuenta(owner, "SELECT bool_and(v.presupuestable) FROM gapto.contratos c "
                         "JOIN gapto.regla_versiones v ON v.regla_id = c.regla_renta_id "
                         "WHERE c.entidad_id = %s", (k["id"],)) is True


def test_b1fix_regla_de_renta_presupuestable_true():
    owner, _, cli = entorno()
    k = contrato(cli)
    ok(renta(cli, k["id"], marca=marca_nueva()))
    assert cuenta(owner, "SELECT bool_and(v.presupuestable) FROM gapto.contratos c "
                         "JOIN gapto.regla_versiones v ON v.regla_id = c.regla_renta_id "
                         "WHERE c.entidad_id = %s", (k["id"],)) is True
