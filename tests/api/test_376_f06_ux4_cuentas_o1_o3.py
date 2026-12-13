# ============================================================
# GAPTO MOBILE 2027
# Fichero: test_376_f06_ux4_cuentas_o1_o3.py
# Ruta: tests/api/test_376_f06_ux4_cuentas_o1_o3.py
# Descripcion: F06 0912N · UX-4 Cuentas: O1 (alta) y O3 (editar nombre y banco) segun CONTRATO_F06-UX4_CUENTAS_v0.8
#   §1-§3 y la matriz §6 (T-CUE-01..13, 15, 18, 19 y sus variantes b..g; T-CUE-14 queda en el STOP del paso 1).
#   Una prueba por regla; cada guarda tiene su mutante en scripts/mutantes/f06_0912n_cuentas.py. Concurrencia con
#   conexiones reales, bloqueo OBSERVADO (pg_stat_activity) y los dos ordenes: O3 contra el writer de capacidades,
#   O3 contra O3 y dos altas con el mismo uuid. Resultados locales: no certifican proveedor.
# Version: 0.1.0 (F06 0912N, rama ta-cuentas-o1o3)
# ============================================================
from __future__ import annotations

import ast
import pathlib
import threading
import uuid

import pytest

import f05_01_helpers as fh
import f05_05_helpers as x
import vs01_api_helpers as h

RAIZ = pathlib.Path(__file__).resolve().parents[2]
BACKEND = RAIZ / "backend" / "app"
HOY = "2026-10-20"
RELOJ = "2026-10-20T12:00:00"


# ------------------------------------------------------------------ fixtures y helpers
def _banco(owner, *, rol=True, enabled=True, nombre="Banco sintetico") -> uuid.UUID:
    tid = uuid.uuid4()
    h.como_owner(owner, "INSERT INTO gapto.terceros (id, owner_user_id, nombre, naturaleza, enabled) "
                        "VALUES (%s, %s, %s, 'EMPRESA', %s)", (tid, owner, nombre, enabled))
    if rol:
        h.como_owner(owner, "INSERT INTO gapto.tercero_roles (tercero_id, rol_codigo) VALUES (%s, 'ENTIDAD_FINANCIERA')",
                     (tid,))
    return tid


@pytest.fixture()
def t():
    owner, yo = h.crear_tenant()
    cli = h.cliente(owner, reloj=x.reloj(RELOJ), cuentas_ux4=True)
    return owner, yo, cli, _banco(owner)


def _cuerpo(yo, banco, **cambios) -> dict:
    c = {"intencion_id": str(uuid.uuid4()), "nombre": "Cuenta nómina", "tipo": "CORRIENTE",
         "banco_tercero_id": str(banco), "participaciones": [{"actor_id": str(yo), "porcentaje": "100"}],
         "capacidades": ["PAGAR_GASTO", "RECIBIR_INGRESO"]}
    c.update(cambios)
    return {k: v for k, v in c.items() if v is not _QUITAR}


_QUITAR = object()


def _alta(cli, cuerpo):
    return cli.post("/v1/cuentas", json=cuerpo, headers=h.AUTH)


def _editar(cli, cuenta, cuerpo):
    return cli.patch(f"/v1/cuentas/{cuenta}", json=cuerpo, headers=h.AUTH)


def _cod(r):
    return r.json().get("codigo")


def _cid(cuerpo) -> uuid.UUID:
    from app.cuentas.alta import cuenta_id_de
    return cuenta_id_de(uuid.UUID(cuerpo["intencion_id"]))


def _filas(owner, cuerpo) -> dict[str, int]:
    """Filas de las cuatro tablas del alta (cuenta, reparto, capacidades y auditoria de la intencion)."""
    cid, iid = _cid(cuerpo), uuid.UUID(cuerpo["intencion_id"])
    q = {"cuentas": ("SELECT count(*) FROM gapto.cuentas WHERE id = %s", cid),
         "participaciones": ("SELECT count(*) FROM gapto.cuenta_participaciones WHERE cuenta_id = %s", cid),
         "capacidades": ("SELECT count(*) FROM gapto.cuenta_capacidades WHERE cuenta_id = %s", cid),
         "auditoria": ("SELECT count(*) FROM gapto.auditoria WHERE request_id = %s", iid)}
    return {k: h.leer(owner, s, (p,))[0][0] for k, (s, p) in q.items()}


CERO = {"cuentas": 0, "participaciones": 0, "capacidades": 0, "auditoria": 0}


def _fila_cuenta(owner, cid) -> tuple:
    return h.leer(owner, "SELECT tipo, naturaleza, computa_liquidez, computa_patrimonio, permite_negativo, "
                         "saldo_apertura, fecha_inicio_ledger, tercero_gestor_id, nombre, row_version "
                         "FROM gapto.cuentas WHERE id = %s", (cid,))[0]


def _creada(cli, owner, yo, banco, **cambios) -> tuple[dict, dict]:
    c = _cuerpo(yo, banco, **cambios)
    r = _alta(cli, c)
    assert r.status_code == 200, r.text
    return c, r.json()["cuenta"]


# ------------------------------------------------------------------ exposicion bloqueada («Exponer nada»)
def test_interruptor_apagado_404():
    owner, _ = h.crear_tenant()
    cli = h.cliente(owner)
    cid = uuid.uuid4()
    assert cli.post("/v1/cuentas", json={}, headers=h.AUTH).status_code in (404, 405)
    assert cli.patch(f"/v1/cuentas/{cid}", json={}, headers=h.AUTH).status_code in (404, 405)
    assert cli.get("/v1/cuentas/alta/opciones", headers=h.AUTH).status_code in (404, 422)
    assert cli.get(f"/v1/cuentas/{cid}/ficha", headers=h.AUTH).status_code == 404
    assert not any(getattr(r, "path", "") in ("/v1/cuentas", "/v1/cuentas/{cuenta_id}", "/v1/cuentas/alta/opciones",
                                              "/v1/cuentas/{cuenta_id}/ficha") for r in cli.app.routes)


def test_ninguna_ruta_alternativa_elude_el_interruptor():
    importadores = set()
    for p in BACKEND.rglob("*.py"):
        for n in ast.walk(ast.parse(p.read_text(encoding="utf-8"))):
            mods = ([n.module or ""] if isinstance(n, ast.ImportFrom) else
                    [a.name for a in n.names] if isinstance(n, ast.Import) else [])
            if any(mm == "app.cuentas" or mm.startswith("app.cuentas.") for mm in mods):
                importadores.add(p.relative_to(BACKEND).as_posix())
    assert importadores == {"api/app.py", "cuentas/alta.py", "cuentas/edicion.py", "cuentas/rutas.py"}, importadores
    fuente = (BACKEND / "api" / "app.py").read_text(encoding="utf-8")
    assert "    if cuentas_ux4:\n        from app.cuentas import rutas as rutas_cuentas\n" in fuente
    assert "cuentas_ux4" not in fuente[fuente.index("def create_app_desde_entorno"):]


# ------------------------------------------------------------------ opciones del alta (G-CUE-01, 04, 06)
def test_opciones_tabla_propuestas_y_solo_bancos_elegibles(t):
    owner, yo, cli, banco = t
    _banco(owner, rol=False, nombre="Sin rol")
    _banco(owner, enabled=False, nombre="Inactivo")
    cotitular = h.crear_actor_tercero(owner)
    h.crear_actor_tercero(h.crear_tenant()[0])                                 # de otro owner: no se ofrece
    j = cli.get("/v1/cuentas/alta/opciones", headers=h.AUTH).json()
    assert [(a["actor_id"], a["yo"]) for a in j["actores"]] == [(str(yo), True), (str(cotitular), False)]
    tipos = {x["tipo"]: x for x in j["tipos"]}
    assert set(tipos) == {"CORRIENTE", "AHORRO", "EFECTIVO", "CREDITO"}
    assert tipos["CREDITO"]["capacidades_propuestas"] == ["PAGAR_GASTO", "TRANSFERIR_ENTRADA"]
    assert tipos["AHORRO"]["capacidades_propuestas"] == ["TRANSFERIR_SALIDA", "TRANSFERIR_ENTRADA"]
    assert tipos["EFECTIVO"]["capacidades_propuestas"] == ["PAGAR_GASTO"] and tipos["EFECTIVO"]["banco"] == "NO_ADMITE"
    assert [b["tercero_id"] for b in j["bancos"]] == [str(banco)]


# ------------------------------------------------------------------ G-CUE-01 · tabla de tipos
@pytest.mark.parametrize("tipo, esperado", [
    ("CORRIENTE", ("ACTIVO", True, True, False)),
    ("AHORRO", ("ACTIVO", True, True, False)),
    ("EFECTIVO", ("ACTIVO", True, True, False)),
    ("CREDITO", ("PASIVO", False, False, True)),
])
def test_t_cue_05b_atributos_de_los_cuatro_tipos(t, tipo, esperado):
    owner, yo, cli, banco = t
    extra = {"banco_tercero_id": _QUITAR} if tipo == "EFECTIVO" else {}
    c, cuenta = _creada(cli, owner, yo, banco, tipo=tipo, capacidades=[], **extra)
    fila = _fila_cuenta(owner, _cid(c))
    assert (fila[0],) + tuple(fila[1:5]) == (tipo,) + esperado
    assert cuenta["computa_patrimonio"] is esperado[2]


@pytest.mark.parametrize("campo, valor", [("naturaleza", "PASIVO"), ("computa_liquidez", False),
                                          ("computa_patrimonio", False), ("permite_negativo", True)])
def test_t_cue_05_campo_de_la_tabla_del_cliente_campo_no_admitido(t, campo, valor):
    owner, yo, cli, banco = t
    c = _cuerpo(yo, banco, **{campo: valor})
    r = _alta(cli, c)
    assert r.status_code == 422 and _cod(r) == "CAMPO_NO_ADMITIDO", r.text
    assert _filas(owner, c) == CERO


def test_campo_desconocido_no_se_ignora(t):
    owner, yo, cli, banco = t
    c = _cuerpo(yo, banco, color="azul")
    r = _alta(cli, c)
    assert r.status_code == 422 and _cod(r) == "CAMPO_NO_ADMITIDO" and _filas(owner, c) == CERO


def test_tipo_no_valido(t):
    owner, yo, cli, banco = t
    for tipo in ("POLIZA_CREDITO", "OTRA", None):
        c = _cuerpo(yo, banco, tipo=tipo)
        r = _alta(cli, c)
        assert _cod(r) == "TIPO_CUENTA_NO_VALIDO" and _filas(owner, c) == CERO


# ------------------------------------------------------------------ G-CUE-02 · saldo de partida
def test_t_cue_01_sin_apertura_saldo_desconocido_nunca_cero(t):
    owner, yo, cli, banco = t
    c, cuenta = _creada(cli, owner, yo, banco)
    fila = _fila_cuenta(owner, _cid(c))
    assert fila[5] is None and fila[6] is None
    assert cuenta["saldo_apertura"] is None and cuenta["fecha_apertura"] is None


def test_apertura_cero_es_conocida_y_distinta_de_null(t):
    owner, yo, cli, banco = t
    c, cuenta = _creada(cli, owner, yo, banco, saldo_apertura="0.00", fecha_apertura="2026-10-01")
    assert _fila_cuenta(owner, _cid(c))[5] == 0 and cuenta["saldo_apertura"] == "0.0000"


@pytest.mark.parametrize("par", [{"saldo_apertura": "100.00"}, {"fecha_apertura": "2026-10-01"}])
def test_t_cue_02_y_02b_apertura_incompleta_tipada_y_cero_filas(t, par):
    owner, yo, cli, banco = t
    c = _cuerpo(yo, banco, **par)
    r = _alta(cli, c)
    assert r.status_code == 422 and _cod(r) == "APERTURA_INCOMPLETA", r.text
    assert _filas(owner, c) == CERO


# ------------------------------------------------------------------ G-CUE-03 · negativo
def test_t_cue_03_corriente_negativa_rechazada(t):
    owner, yo, cli, banco = t
    c = _cuerpo(yo, banco, saldo_apertura="-120.00", fecha_apertura="2026-10-01")
    r = _alta(cli, c)
    assert _cod(r) == "APERTURA_NEGATIVA_NO_PERMITIDA" and _filas(owner, c) == CERO


def test_t_cue_03_credito_negativa_admitida(t):
    owner, yo, cli, banco = t
    c, cuenta = _creada(cli, owner, yo, banco, tipo="CREDITO", saldo_apertura="-350.00", fecha_apertura="2026-10-01",
                        capacidades=["PAGAR_GASTO"])
    assert cuenta["saldo_apertura"] == "-350.0000" and cuenta["naturaleza"] == "PASIVO"


# ------------------------------------------------------------------ G-CUE-04 · banco
def test_banco_obligatorio_fuera_de_efectivo(t):
    owner, yo, cli, banco = t
    for valor in (_QUITAR, None):
        c = _cuerpo(yo, banco, banco_tercero_id=valor)
        r = _alta(cli, c)
        assert _cod(r) == "BANCO_NO_VALIDO" and _filas(owner, c) == CERO


def test_t_cue_12_efectivo_no_admite_banco(t):
    owner, yo, cli, banco = t
    for valor in (str(banco), None):
        c = _cuerpo(yo, banco, tipo="EFECTIVO", banco_tercero_id=valor)
        r = _alta(cli, c)
        assert _cod(r) == "BANCO_NO_VALIDO" and _filas(owner, c) == CERO


@pytest.mark.parametrize("caso", ["sin_rol", "inactivo", "otro_owner"])
def test_t_cue_12b_d_banco_no_elegible(t, caso):
    owner, yo, cli, _ = t
    if caso == "otro_owner":
        otro, _ = h.crear_tenant()
        malo = _banco(otro)
    else:
        malo = _banco(owner, rol=caso != "sin_rol", enabled=caso != "inactivo")
    c = _cuerpo(yo, malo)
    r = _alta(cli, c)
    assert _cod(r) == "BANCO_NO_VALIDO", r.text
    assert _filas(owner, c) == CERO


# ------------------------------------------------------------------ G-CUE-05 · composicion
@pytest.mark.parametrize("partes_n", [[50, 50], [40, 30, 30]])
def test_t_cue_04_repartos_validos(t, partes_n):
    owner, yo, cli, banco = t
    actores = [yo] + [h.crear_actor_tercero(owner) for _ in partes_n[1:]]
    partes = [{"actor_id": str(a), "porcentaje": str(p)} for a, p in zip(actores, partes_n)]
    c, cuenta = _creada(cli, owner, yo, banco, participaciones=partes)
    assert sorted(float(p["porcentaje"]) for p in cuenta["participaciones"]) == sorted(float(p) for p in partes_n)


def test_t_cue_04_suma_distinta_de_100(t):
    owner, yo, cli, banco = t
    otro = h.crear_actor_tercero(owner)
    c = _cuerpo(yo, banco, participaciones=[{"actor_id": str(yo), "porcentaje": "60"},
                                            {"actor_id": str(otro), "porcentaje": "30"}])
    r = _alta(cli, c)
    assert _cod(r) == "SUMA_NO_100" and _filas(owner, c) == CERO


@pytest.mark.parametrize("caso, codigo", [
    ("vacia", "PARTICIPACIONES_VACIAS"), ("repetido", "ACTOR_REPETIDO"), ("cero", "PORCENTAJE_NO_VALIDO"),
    ("negativo", "PORCENTAJE_NO_VALIDO"), ("sin_self", "PARTICIPACION_PROPIA_REQUERIDA"),
    ("precision_pct", "PRECISION_NO_VALIDA"), ("precision_importe", "PRECISION_NO_VALIDA"),
    ("moneda", "MONEDA_NO_ADMITIDA"),
])
def test_t_cue_04b_g_cada_regla_de_la_composicion(t, caso, codigo):
    owner, yo, cli, banco = t
    otro = str(h.crear_actor_tercero(owner))
    s = str(yo)
    partes = {
        "vacia": [], "repetido": [{"actor_id": s, "porcentaje": "50"}, {"actor_id": s, "porcentaje": "50"}],
        "cero": [{"actor_id": s, "porcentaje": "100"}, {"actor_id": otro, "porcentaje": "0"}],
        "negativo": [{"actor_id": s, "porcentaje": "110"}, {"actor_id": otro, "porcentaje": "-10"}],
        "sin_self": [{"actor_id": otro, "porcentaje": "100"}],
        "precision_pct": [{"actor_id": s, "porcentaje": "33.335"}, {"actor_id": otro, "porcentaje": "66.665"}],
    }.get(caso, [{"actor_id": s, "porcentaje": "100"}])
    extra = {"saldo_apertura": "10.00001", "fecha_apertura": "2026-10-01"} if caso == "precision_importe" else {}
    if caso == "moneda":
        extra = {"moneda": "USD"}
    c = _cuerpo(yo, banco, participaciones=partes, **extra)
    r = _alta(cli, c)
    assert r.status_code == 422 and _cod(r) == codigo, r.text
    assert _filas(owner, c) == CERO


def test_t_cue_09_actor_de_otro_owner(t):
    owner, yo, cli, banco = t
    otro_owner, _ = h.crear_tenant()
    ajeno = h.crear_actor_tercero(otro_owner)
    c = _cuerpo(yo, banco, participaciones=[{"actor_id": str(yo), "porcentaje": "50"},
                                            {"actor_id": str(ajeno), "porcentaje": "50"}])
    r = _alta(cli, c)
    assert _cod(r) == "ACTOR_NO_VALIDO" and _filas(owner, c) == CERO


def test_t_cue_11_todas_las_partes_de_terceros(t):
    owner, yo, cli, banco = t
    a, b = h.crear_actor_tercero(owner), h.crear_actor_tercero(owner)
    c = _cuerpo(yo, banco, participaciones=[{"actor_id": str(a), "porcentaje": "50"},
                                            {"actor_id": str(b), "porcentaje": "50"}])
    r = _alta(cli, c)
    assert _cod(r) == "PARTICIPACION_PROPIA_REQUERIDA" and _filas(owner, c) == CERO


def test_t_cue_13_vigente_desde_apertura_o_alta(t):
    owner, yo, cli, banco = t
    c1, _ = _creada(cli, owner, yo, banco, saldo_apertura="50.00", fecha_apertura="2026-09-03")
    c2, _ = _creada(cli, owner, yo, banco)
    desde = lambda c: h.leer(owner, "SELECT DISTINCT vigente_desde::text, vigente_hasta FROM "  # noqa: E731
                                    "gapto.cuenta_participaciones WHERE cuenta_id = %s", (_cid(c),))
    assert desde(c1) == [("2026-09-03", None)] and desde(c2) == [(HOY, None)]


def test_fecha_de_alta_en_la_zona_del_owner():
    """23:30 UTC del 20 = 01:30 del 21 en Madrid: la fecha de alta y el limite de «futura» son los del owner."""
    owner, yo = h.crear_tenant()
    cli = h.cliente(owner, reloj=x.reloj("2026-10-20T23:30:00"), cuentas_ux4=True)
    banco = _banco(owner)
    c, _ = _creada(cli, owner, yo, banco, saldo_apertura="1.00", fecha_apertura="2026-10-21")
    c2, _ = _creada(cli, owner, yo, banco)
    assert h.leer(owner, "SELECT DISTINCT vigente_desde::text FROM gapto.cuenta_participaciones WHERE cuenta_id = %s",
                  (_cid(c2),)) == [("2026-10-21",)]


def test_fecha_futura_regla_l01b(t):
    owner, yo, cli, banco = t
    c = _cuerpo(yo, banco, saldo_apertura="1.00", fecha_apertura="2026-10-21")
    r = _alta(cli, c)
    assert _cod(r) == "FECHA_FUTURA" and _filas(owner, c) == CERO


# ------------------------------------------------------------------ G-CUE-06 · capacidades
def test_t_cue_06_se_guardan_las_confirmadas_no_la_propuesta(t):
    owner, yo, cli, banco = t
    c, cuenta = _creada(cli, owner, yo, banco, tipo="AHORRO", capacidades=["PAGAR_GASTO"])
    assert cuenta["capacidades"] == ["PAGAR_GASTO"]
    c2, cuenta2 = _creada(cli, owner, yo, banco, capacidades=[])
    assert cuenta2["capacidades"] == [] and _filas(owner, c2)["capacidades"] == 0


@pytest.mark.parametrize("cap", ["DOMICILIAR", "COMPRA_TARJETA"])
def test_t_cue_06b_capacidad_no_editable(t, cap):
    owner, yo, cli, banco = t
    c = _cuerpo(yo, banco, capacidades=["PAGAR_GASTO", cap])
    r = _alta(cli, c)
    assert _cod(r) == "CAPACIDAD_NO_EDITABLE" and _filas(owner, c) == CERO


def test_capacidad_desconocida(t):
    owner, yo, cli, banco = t
    c = _cuerpo(yo, banco, capacidades=["VOLAR"])
    assert _cod(_alta(cli, c)) == "CAPACIDAD_NO_VALIDA" and _filas(owner, c) == CERO


# ------------------------------------------------------------------ efectos y atomicidad
def test_efectos_del_alta_una_udt_sin_movimientos(t):
    owner, yo, cli, banco = t
    c, cuenta = _creada(cli, owner, yo, banco, saldo_apertura="10.00", fecha_apertura="2026-10-01")
    f = _filas(owner, c)
    assert f["cuentas"] == 1 and f["participaciones"] == 1 and f["capacidades"] == 2
    acciones = h.leer(owner, "SELECT accion, motivo FROM gapto.auditoria WHERE request_id = %s ORDER BY created_at, id",
                      (uuid.UUID(c["intencion_id"]),))
    assert [a for a, _ in acciones].count("CREAR") == 1
    assert h.leer(owner, "SELECT count(*) FROM gapto.movimientos_tesoreria WHERE cuenta_id = %s", (_cid(c),))[0][0] == 0
    assert cuenta["row_version"] == 3                                     # 1 + dos capacidades del writer unico


def test_t_cue_15_falla_la_ultima_insercion_no_queda_nada(t, monkeypatch):
    owner, yo, cli, banco = t
    import types

    from app.cuentas import alta as mod

    def _falla(*a, **k):
        raise RuntimeError("fallo inyectado en la auditoria CREAR")
    # Solo la referencia de alta.py: las capacidades (writer unico) ya han escrito y auditado cuando falla la ultima.
    falsa = types.SimpleNamespace(registrar=_falla, ACCION_CREAR=mod.auditoria.ACCION_CREAR,
                                  ACCION_ACTUALIZAR=mod.auditoria.ACCION_ACTUALIZAR)
    monkeypatch.setattr(mod, "auditoria", falsa)
    c = _cuerpo(yo, banco)
    r = _alta(cli, c)
    assert r.status_code == 500
    monkeypatch.undo()
    assert _filas(owner, c) == CERO


# ------------------------------------------------------------------ idempotencia (AJ-UX4-06.5, AJ-UX4V2-03)
def test_t_cue_07b_replay_inmediato_y_respuesta_perdida(t):
    owner, yo, cli, banco = t
    c, cuenta = _creada(cli, owner, yo, banco)
    r = _alta(cli, c)
    assert r.status_code == 200 and r.json() == {"cuenta": cuenta, "idempotente": True}
    assert _filas(owner, c)["cuentas"] == 1


def test_permutacion_sin_significado_es_la_misma_intencion(t):
    owner, yo, cli, banco = t
    otro = h.crear_actor_tercero(owner)
    partes = [{"actor_id": str(yo), "porcentaje": "50"}, {"actor_id": str(otro), "porcentaje": "50.00"}]
    c, cuenta = _creada(cli, owner, yo, banco, participaciones=partes, capacidades=["RECIBIR_INGRESO", "PAGAR_GASTO"])
    c2 = dict(c, participaciones=[{"actor_id": str(otro), "porcentaje": "50"}, {"actor_id": str(yo), "porcentaje": "50"}],
              capacidades=["PAGAR_GASTO", "RECIBIR_INGRESO"], nombre="  Cuenta   nómina ")
    r = _alta(cli, c2)
    assert r.status_code == 200 and r.json()["idempotente"] is True and r.json()["cuenta"] == cuenta


def test_t_cue_07_replay_tras_o3_devuelve_el_original_y_otro_contenido_409(t):
    owner, yo, cli, banco = t
    c, cuenta = _creada(cli, owner, yo, banco)
    r = _editar(cli, cuenta["cuenta_id"], {"intencion_id": str(uuid.uuid4()), "row_version": cuenta["row_version"],
                                           "nombre": "Renombrada"})
    assert r.status_code == 200, r.text
    r = _alta(cli, c)
    assert r.status_code == 200 and r.json()["cuenta"]["nombre"] == "Cuenta nómina" and r.json()["idempotente"]
    r = _alta(cli, dict(c, nombre="Otra"))
    assert r.status_code == 409 and _cod(r) == "INTENCION_REUTILIZADA"
    assert _fila_cuenta(owner, _cid(c))[8] == "Renombrada"


def test_t_cue_07d_replay_tras_cambiar_capacidades(t):
    owner, yo, cli, banco = t
    c, cuenta = _creada(cli, owner, yo, banco)
    r = cli.post(f"/v1/cuentas/{cuenta['cuenta_id']}/capacidades/TRANSFERIR_SALIDA/activar",
                 json={"row_version": cuenta["row_version"]}, headers=h.AUTH)
    assert r.status_code == 200, r.text
    r = _alta(cli, c)
    assert r.status_code == 200 and r.json()["cuenta"] == cuenta


def test_intencion_de_o1_reutilizada_en_o3_409(t):
    owner, yo, cli, banco = t
    c, cuenta = _creada(cli, owner, yo, banco)
    r = _editar(cli, cuenta["cuenta_id"], {"intencion_id": c["intencion_id"], "row_version": cuenta["row_version"],
                                           "nombre": "X"})
    assert r.status_code == 409 and _cod(r) == "INTENCION_REUTILIZADA"
    assert _fila_cuenta(owner, _cid(c))[8] == "Cuenta nómina"


# ------------------------------------------------------------------ RLS (T-CUE-18)
def test_t_cue_18_otro_owner_no_ve_ni_edita(t):
    owner, yo, cli, banco = t
    c, cuenta = _creada(cli, owner, yo, banco)
    otro, _ = h.crear_tenant()
    assert h.leer(otro, "SELECT count(*) FROM gapto.cuentas WHERE id = %s", (_cid(c),))[0][0] == 0
    assert h.leer(otro, "SELECT count(*) FROM gapto.cuenta_participaciones WHERE cuenta_id = %s", (_cid(c),))[0][0] == 0
    cli2 = h.cliente(otro, reloj=x.reloj(RELOJ), cuentas_ux4=True)
    r = _editar(cli2, cuenta["cuenta_id"], {"intencion_id": str(uuid.uuid4()), "row_version": 3, "nombre": "Mía"})
    assert r.status_code == 404 and _cod(r) == "CUENTA_NO_ENCONTRADA"


def test_ficha_lectura_y_rls(t):
    owner, yo, cli, banco = t
    c, cuenta = _creada(cli, owner, yo, banco)
    r = cli.get(f"/v1/cuentas/{cuenta['cuenta_id']}/ficha", headers=h.AUTH)
    assert r.status_code == 200 and r.json() == cuenta
    otro, _ = h.crear_tenant()
    cli2 = h.cliente(otro, reloj=x.reloj(RELOJ), cuentas_ux4=True)
    r2 = cli2.get(f"/v1/cuentas/{cuenta['cuenta_id']}/ficha", headers=h.AUTH)
    assert r2.status_code == 404 and _cod(r2) == "CUENTA_NO_ENCONTRADA"


# ------------------------------------------------------------------ O3 · G-CUE-07 y AJ-UX4V2-04
def _o3(cuenta, **cambios) -> dict:
    return {"intencion_id": str(uuid.uuid4()), "row_version": cuenta["row_version"], **cambios}


def test_o3_renombra_con_un_solo_incremento(t):
    owner, yo, cli, banco = t
    _, cuenta = _creada(cli, owner, yo, banco)
    r = _editar(cli, cuenta["cuenta_id"], _o3(cuenta, nombre="  Cuenta   casa "))
    assert r.status_code == 200, r.text
    assert r.json()["cuenta"]["nombre"] == "Cuenta casa" and r.json()["cuenta"]["row_version"] == cuenta["row_version"] + 1
    assert r.json()["cuenta"]["banco"]["tercero_id"] == str(banco)            # omitido = no cambia (no null)


def test_t_cue_08b_cuenta_cerrada(t):
    owner, yo, cli, banco = t
    c, cuenta = _creada(cli, owner, yo, banco)
    h.como_owner(owner, "UPDATE gapto.cuentas SET enabled = false, fecha_cierre = DATE '2026-10-20' WHERE id = %s",
                 (_cid(c),))
    v = _fila_cuenta(owner, _cid(c))[9]
    r = _editar(cli, cuenta["cuenta_id"], _o3(dict(cuenta, row_version=v), nombre="X"))
    assert r.status_code == 409 and _cod(r) == "OPERACION_NO_PERMITIDA_EN_ESTADO"


def test_t_cue_08c_version_antigua(t):
    owner, yo, cli, banco = t
    c, cuenta = _creada(cli, owner, yo, banco)
    r = _editar(cli, cuenta["cuenta_id"], _o3(dict(cuenta, row_version=cuenta["row_version"] - 1), nombre="X"))
    assert r.status_code == 409 and _cod(r) == "VERSION_DESFASADA"
    assert _fila_cuenta(owner, _cid(c))[8] == "Cuenta nómina"


def test_t_cue_08d_campo_omitido_no_cambia(t):
    owner, yo, cli, banco = t
    c, cuenta = _creada(cli, owner, yo, banco)
    nuevo = _banco(owner, nombre="Otro banco")
    r = _editar(cli, cuenta["cuenta_id"], _o3(cuenta, banco_tercero_id=str(nuevo)))
    assert r.status_code == 200, r.text
    fila = _fila_cuenta(owner, _cid(c))
    assert fila[8] == "Cuenta nómina" and fila[7] == nuevo


@pytest.mark.parametrize("campo, valor", [("tipo", "AHORRO"), ("saldo_apertura", "1.00"), ("naturaleza", "PASIVO"),
                                          ("capacidades", []), ("participaciones", []), ("enabled", False),
                                          ("fecha_cierre", HOY)])
def test_o3_campos_no_editables(t, campo, valor):
    owner, yo, cli, banco = t
    c, cuenta = _creada(cli, owner, yo, banco)
    r = _editar(cli, cuenta["cuenta_id"], _o3(cuenta, **{campo: valor}))
    assert r.status_code == 422 and _cod(r) == "CAMPO_NO_ADMITIDO"
    assert _fila_cuenta(owner, _cid(c))[9] == cuenta["row_version"]


def test_o3_efectivo_banco_no_editable_aunque_sea_null(t):
    owner, yo, cli, banco = t
    c, cuenta = _creada(cli, owner, yo, banco, tipo="EFECTIVO", banco_tercero_id=_QUITAR, capacidades=[])
    for valor in (None, str(banco)):
        r = _editar(cli, cuenta["cuenta_id"], _o3(cuenta, banco_tercero_id=valor))
        assert r.status_code == 422 and _cod(r) == "CAMPO_NO_ADMITIDO"
    assert _fila_cuenta(owner, _cid(c))[7] is None


def test_o3_null_explicito_no_retira_el_banco(t):
    owner, yo, cli, banco = t
    c, cuenta = _creada(cli, owner, yo, banco)
    r = _editar(cli, cuenta["cuenta_id"], _o3(cuenta, banco_tercero_id=None))
    assert _cod(r) == "BANCO_NO_VALIDO" and r.json()["detalle"]["motivo"] == "RETIRAR_NO_ADMITIDO"
    assert _fila_cuenta(owner, _cid(c))[7] == banco


@pytest.mark.parametrize("caso", ["sin_rol", "inactivo", "otro_owner"])
def test_o3_banco_nuevo_no_elegible(t, caso):
    owner, yo, cli, banco = t
    c, cuenta = _creada(cli, owner, yo, banco)
    if caso == "otro_owner":
        malo = _banco(h.crear_tenant()[0])
    else:
        malo = _banco(owner, rol=caso != "sin_rol", enabled=caso != "inactivo")
    r = _editar(cli, cuenta["cuenta_id"], _o3(cuenta, banco_tercero_id=str(malo)))
    assert _cod(r) == "BANCO_NO_VALIDO" and _fila_cuenta(owner, _cid(c))[7] == banco


def test_o3_banco_actual_desactivado_se_conserva_y_no_bloquea_el_nombre(t):
    owner, yo, cli, banco = t
    c, cuenta = _creada(cli, owner, yo, banco)
    h.como_owner(owner, "UPDATE gapto.terceros SET enabled = false WHERE id = %s", (banco,))
    r = _editar(cli, cuenta["cuenta_id"], _o3(cuenta, nombre="Solo nombre"))
    assert r.status_code == 200, r.text
    r2 = _editar(cli, cuenta["cuenta_id"], _o3(r.json()["cuenta"], banco_tercero_id=str(banco), nombre="Igual"))
    assert r2.status_code == 200, r2.text                   # el mismo banco no es «un banco nuevo»
    assert _fila_cuenta(owner, _cid(c))[7] == banco


def test_o3_cuenta_legacy_sin_gestor_solo_nombre():
    owner, yo = h.crear_tenant()
    cli = h.cliente(owner, reloj=x.reloj(RELOJ), cuentas_ux4=True)
    cid = h.crear_cuenta(owner, [(yo, 100)])
    v = h.leer(owner, "SELECT row_version FROM gapto.cuentas WHERE id = %s", (cid,))[0][0]
    r = _editar(cli, cid, {"intencion_id": str(uuid.uuid4()), "row_version": v, "nombre": "Legacy"})
    assert r.status_code == 200 and r.json()["cuenta"]["banco"] is None and r.json()["cuenta"]["saldo_apertura"] is None


def test_t_cue_19_replay_de_o3_tras_respuesta_perdida_sin_doble_incremento(t):
    owner, yo, cli, banco = t
    c, cuenta = _creada(cli, owner, yo, banco)
    cuerpo = _o3(cuenta, nombre="Una vez")
    r1 = _editar(cli, cuenta["cuenta_id"], cuerpo)
    r2 = _editar(cli, cuenta["cuenta_id"], cuerpo)                 # misma version original: replay, no conflicto
    assert r1.status_code == r2.status_code == 200
    assert r2.json() == {"cuenta": r1.json()["cuenta"], "idempotente": True}
    assert _fila_cuenta(owner, _cid(c))[9] == cuenta["row_version"] + 1
    r3 = _editar(cli, cuenta["cuenta_id"], dict(cuerpo, nombre="Otra"))
    assert r3.status_code == 409 and _cod(r3) == "INTENCION_REUTILIZADA"


def test_t_cue_19_o3_sin_cambios_ancla_sin_incremento(t):
    owner, yo, cli, banco = t
    c, cuenta = _creada(cli, owner, yo, banco)
    cuerpo = _o3(cuenta, nombre="Cuenta nómina", banco_tercero_id=str(banco))
    r1 = _editar(cli, cuenta["cuenta_id"], cuerpo)
    assert r1.status_code == 200 and r1.json()["cuenta"]["row_version"] == cuenta["row_version"]
    anclas = h.leer(owner, "SELECT motivo FROM gapto.auditoria WHERE request_id = %s", (uuid.UUID(cuerpo["intencion_id"]),))
    assert anclas == [("F06 UX-4 O3 EDITAR CUENTA (SIN CAMBIOS)",)]
    r2 = _editar(cli, cuenta["cuenta_id"], cuerpo)
    assert r2.json() == {"cuenta": r1.json()["cuenta"], "idempotente": True}
    assert _fila_cuenta(owner, _cid(c))[9] == cuenta["row_version"]


@pytest.mark.parametrize("nombre", ["", "   ", "x" * 121, 5])
def test_nombre_no_valido(t, nombre):
    owner, yo, cli, banco = t
    c = _cuerpo(yo, banco, nombre=nombre)
    assert _cod(_alta(cli, c)) == "NOMBRE_NO_VALIDO" and _filas(owner, c) == CERO


# ------------------------------------------------------------------ concurrencia (AJ-UX4V2-08)
def _en_hilo(fn, salida: dict, clave: str) -> threading.Thread:
    def run():
        salida[clave] = fn()
    hilo = threading.Thread(target=run, daemon=True)
    hilo.start()
    return hilo


def _carrera(owner, bloqueo_sql: str, params: tuple, primero, segundo, liberar_sql: str | None = None) -> dict:
    """Un bloqueador real toma el lock; `primero` arranca y se OBSERVA esperando; despues `segundo` y se observa;
    se libera. El orden de llegada a la cola del lock fija el orden de ejecucion."""
    bloq = fh.sesion_owner(owner)
    pid = fh.pid_servidor(bloq)
    salida: dict = {}
    try:
        bloq.execute(bloqueo_sql, params)
        h1 = _en_hilo(primero, salida, "primero")
        assert fh.esperar_bloqueo((pid,), minimo=1), "el primero no quedo esperando"
        h2 = _en_hilo(segundo, salida, "segundo")
        assert fh.esperar_bloqueo((pid,), minimo=2), "el segundo no quedo esperando"
        if liberar_sql:
            bloq.execute(liberar_sql, params)
        bloq.execute("COMMIT")
    finally:
        bloq.close()
    h1.join(20)
    h2.join(20)
    return salida


LOCK_CUENTA = "SELECT 1 FROM gapto.cuentas WHERE id = %s FOR NO KEY UPDATE"


@pytest.mark.parametrize("orden", ["o3_primero", "capacidades_primero"])
def test_concurrencia_o3_contra_writer_de_capacidades(t, orden):
    owner, yo, cli, banco = t
    c, cuenta = _creada(cli, owner, yo, banco)
    cli_b = h.cliente(owner, reloj=x.reloj(RELOJ), cuentas_ux4=True)
    v, cid = cuenta["row_version"], cuenta["cuenta_id"]
    o3 = lambda: _editar(cli, cid, {"intencion_id": str(uuid.uuid4()), "row_version": v, "nombre": "Carrera"})  # noqa: E731
    cap = lambda: cli_b.post(f"/v1/cuentas/{cid}/capacidades/TRANSFERIR_SALIDA/activar",  # noqa: E731
                             json={"row_version": v}, headers=h.AUTH)
    a, b = (o3, cap) if orden == "o3_primero" else (cap, o3)
    s = _carrera(owner, LOCK_CUENTA, (_cid(c),), a, b)
    assert s["primero"].status_code == 200, s["primero"].text
    assert s["segundo"].status_code == 409 and _cod(s["segundo"]) == "VERSION_DESFASADA", s["segundo"].text
    fila = _fila_cuenta(owner, _cid(c))
    assert fila[9] == v + 1                                                  # un solo incremento, el del ganador
    gano_o3 = orden == "o3_primero"
    assert (fila[8] == "Carrera") is gano_o3
    caps = h.leer(owner, "SELECT count(*) FROM gapto.cuenta_capacidades WHERE cuenta_id = %s "
                         "AND capacidad_codigo = 'TRANSFERIR_SALIDA'", (_cid(c),))[0][0]
    assert caps == (0 if gano_o3 else 1)


@pytest.mark.parametrize("orden", ["a_primero", "b_primero"])
def test_concurrencia_o3_contra_o3(t, orden):
    owner, yo, cli, banco = t
    c, cuenta = _creada(cli, owner, yo, banco)
    cli_b = h.cliente(owner, reloj=x.reloj(RELOJ), cuentas_ux4=True)
    v, cid = cuenta["row_version"], cuenta["cuenta_id"]
    ea = lambda: _editar(cli, cid, {"intencion_id": str(uuid.uuid4()), "row_version": v, "nombre": "A"})  # noqa: E731
    eb = lambda: _editar(cli_b, cid, {"intencion_id": str(uuid.uuid4()), "row_version": v, "nombre": "B"})  # noqa: E731
    a, b = (ea, eb) if orden == "a_primero" else (eb, ea)
    s = _carrera(owner, LOCK_CUENTA, (_cid(c),), a, b)
    assert s["primero"].status_code == 200 and _cod(s["segundo"]) == "VERSION_DESFASADA"
    assert _fila_cuenta(owner, _cid(c))[8:10] == ("A" if orden == "a_primero" else "B", v + 1)


def test_concurrencia_dos_altas_con_el_mismo_uuid(t):
    owner, yo, cli, banco = t
    cli_b = h.cliente(owner, reloj=x.reloj(RELOJ), cuentas_ux4=True)
    c = _cuerpo(yo, banco)
    clave = f"gapto.cuentas:{_cid(c)}"
    s = _carrera(owner, "SELECT pg_advisory_lock(hashtextextended(%s, 0))", (clave,),
                 lambda: _alta(cli, c), lambda: _alta(cli_b, c),
                 liberar_sql="SELECT pg_advisory_unlock(hashtextextended(%s, 0))")
    assert s["primero"].status_code == s["segundo"].status_code == 200, (s["primero"].text, s["segundo"].text)
    assert s["primero"].json()["idempotente"] is False and s["segundo"].json()["idempotente"] is True
    assert s["primero"].json()["cuenta"] == s["segundo"].json()["cuenta"]
    f = _filas(owner, c)
    assert f["cuentas"] == 1 and f["participaciones"] == 1 and f["capacidades"] == 2
