# ============================================================
# GAPTO MOBILE 2027
# Fichero: test_370_f06_catclas_clasificaciones_servidor.py
# Ruta: tests/api/test_370_f06_catclas_clasificaciones_servidor.py
# Descripcion: F06 0912K · Categorias y Clasificaciones unificadas, B-SRV de clasificaciones de terceros (contrato
#   CAT-CLAS v0.1 S-01..S-07 y v0.2 S-10..S-15; dictamen v2.0 AJ-V2-01..07). Por HTTP (adaptador real, gapto_runtime
#   con RLS). Casos B-INT de la v0.1 (desactivar sin descendientes, SOLO rechazado bajo intermedio desactivado, RAMA de
#   mas de dos niveles, sin escrituras ficticias, asignaciones y principal intactas, versiones y auditoria por nodo,
#   rollback con fallo inyectado, conflicto de version, reactivar con ancestro desactivado y sin cascada, crear y mover
#   con un ancestro lejano desactivado) y BINT-AJ01..12 de la v0.2 (AJ02 en serie: la concurrencia con pausa esta en
#   test_371). Cada test nombra el requisito y el mutante que lo discrimina (arnes 0912K, M-CC-xx).
# Version: 0.2.0 (F06 0912K2 CAT-CLAS, contrato v0.3 D-01): el ancla RAMA es un registro PROPIO (detalle.tipo =
#   INTENCION_RAMA) y la raiz cambiada lleva ademas su auditoria de modificacion: test_s03 y test_aj06 leen la lista
#   sellada del ancla. Los casos BINT-V21 estan en test_372.
# Version: 0.1.0 (F06 0912K CAT-CLAS, implementacion a riesgo; decision 09w)
# ============================================================

from __future__ import annotations

import json
import uuid

import pytest

import f05_01_helpers as fh
import f06_02_03_helpers as c
import vs01_api_helpers as h
from app.contratos import base as base_contratos
from app.contratos import errores as e
from app.contratos import repositorio as repo_con
from app.contratos.modelos import Rechazo
from app.core.contexto import ContextoOperacion

RAIZ = "/v1/clasificaciones-tercero"


@pytest.fixture()
def t():
    owner, _actor, cli = c.entorno()
    return owner, cli


def _alta(cli, nombre, parent=None) -> dict:
    r = c.post(cli, RAIZ, {"intencion_id": str(uuid.uuid4()), "nombre": nombre,
                           **({"parent_id": str(parent)} if parent else {})})
    assert r.status_code == 200, r.text
    return r.json()["clasificacion"]


def _nodo(owner, cid) -> tuple[bool, int]:
    return h.leer(owner, "SELECT enabled, row_version FROM gapto.clasificaciones_tercero WHERE id = %s", (cid,))[0]


def _rv(owner, cid) -> int:
    return _nodo(owner, cid)[1]


def _desactivar(cli, owner, cid, modo=None, intencion=None, version=None):
    cuerpo = {"intencion_id": str(intencion or uuid.uuid4()),
              "row_version_esperada": version if version is not None else _rv(owner, cid)}
    if modo is not None:
        cuerpo["modo"] = modo
    return c.post(cli, f"{RAIZ}/{cid}/desactivar", cuerpo)


def _estado(cli, owner, cid, accion, intencion=None):
    return c.post(cli, f"{RAIZ}/{cid}/{accion}", {"intencion_id": str(intencion or uuid.uuid4()),
                                                   "row_version_esperada": _rv(owner, cid)})


def _mover(cli, owner, cid, parent):
    return c.post(cli, f"{RAIZ}/{cid}/mover", {"intencion_id": str(uuid.uuid4()),
                                                "row_version_esperada": _rv(owner, cid),
                                                "parent_id": str(parent) if parent else None})


def _auditorias(owner, intencion) -> list[tuple]:
    return h.leer(owner, "SELECT tabla, registro_id, datos_despues::text FROM gapto.auditoria WHERE request_id = %s "
                         "ORDER BY created_at, id", (intencion,))


def _n_auditorias_tabla(owner) -> int:
    return c.uno(owner, "SELECT count(*) FROM gapto.auditoria WHERE tabla = 'clasificaciones_tercero'")


def _como_owner(owner, sql, params=()):
    h.como_owner(owner, sql, params)


def _arbol3(cli):
    """R > A > B > C (cuatro niveles, todo activo) y una hermana S de A."""
    r = _alta(cli, "Raiz")
    a = _alta(cli, "A", r["id"])
    b = _alta(cli, "B", a["id"])
    cc = _alta(cli, "C", b["id"])
    s = _alta(cli, "S", r["id"])
    return r["id"], a["id"], b["id"], cc["id"], s["id"]


def _ver_tercero(owner, tid):
    return c.uno(owner, "SELECT row_version FROM gapto.terceros WHERE id = %s", (tid,))


def _asignar(cli, owner, tid, anadir=(), **extra):
    return c.post(cli, f"/v1/terceros/{tid}/clasificaciones", {
        "intencion_id": str(extra.pop("intencion", uuid.uuid4())), "row_version_esperada": _ver_tercero(owner, tid),
        "anadir": [str(x) for x in anadir], **extra})


# ================================================================== S-01/S-02 SOLO por defecto
def test_s01_desactivar_hoja_sin_modo_es_solo_y_desactiva(t):
    """B-INT «desactivar sin descendientes». Omitir `modo` = SOLO (M-CC-10: omision distinta de SOLO)."""
    owner, cli = t
    hoja = _alta(cli, "Hoja")["id"]
    r = _desactivar(cli, owner, hoja)
    assert r.status_code == 200, r.text
    assert _nodo(owner, hoja) == (False, 2) and r.json()["desactivadas"] == [hoja]


def test_s02_solo_rechaza_con_descendiente_activo_bajo_intermedio_desactivado(t):
    """S-02: CUALQUIER descendiente activo a cualquier profundidad, aunque haya intermedios desactivados (M-CC-01:
    la CTE que filtra `enabled` al recorrer no ve a C, la unica activa, bajo A y B desactivadas, a profundidad 3).
    Tirada 1 de mutantes: con el intermedio a profundidad 1 el mutante quedaba VIVO (el termino base no filtra)."""
    owner, cli = t
    r_, a, b, cc, s = _arbol3(cli)
    _como_owner(owner, "UPDATE gapto.clasificaciones_tercero SET enabled = false WHERE id = ANY(%s)",
                ([uuid.UUID(a), uuid.UUID(b), uuid.UUID(s)],))                   # solo C (bajo A > B) sigue activa
    antes = c.huella()
    for modo in (None, "SOLO_SI_SIN_HIJOS_ACTIVOS"):
        c.rechazo_sin_cambios(cli, _desactivar(cli, owner, r_, modo), 409, "CLASIFICACION_TIENE_DESCENDIENTES_ACTIVOS",
                              antes)


def test_s01_modo_desconocido_es_entrada_invalida(t):
    owner, cli = t
    hoja = _alta(cli, "Hoja")["id"]
    r = _desactivar(cli, owner, hoja, "TODO")
    assert r.status_code == 422, r.text


# ================================================================== S-03/S-04/S-13 RAMA
def test_s03_rama_de_mas_de_dos_niveles_desactiva_todo_el_subarbol_activo(t):
    """RAMA sobre R con cuatro niveles: R, A, B, C y S; una version y una auditoria por nodo cambiado."""
    owner, cli = t
    r_, a, b, cc, s = _arbol3(cli)
    i = uuid.uuid4()
    r = _desactivar(cli, owner, r_, "RAMA", intencion=i)
    assert r.status_code == 200, r.text
    esperadas = sorted([a, b, cc, s])
    assert r.json()["desactivadas"] == [r_] + esperadas
    for n in [r_, a, b, cc, s]:
        assert _nodo(owner, n) == (False, 2), n
    auditadas = [(x[0], x[1], json.loads(x[2])) for x in _auditorias(owner, i)]
    anclas = [x for x in auditadas if (x[2].get("detalle") or {}).get("tipo") == "INTENCION_RAMA"]
    modificaciones = [x for x in auditadas if x not in anclas]
    assert sorted(str(x[1]) for x in modificaciones) == sorted([r_, a, b, cc, s])     # una por nodo, raiz incluida
    assert len(anclas) == 1 and str(anclas[0][1]) == r_                               # D-01: un ancla propia
    assert anclas[0][2]["detalle"]["resultado"]["desactivadas"] == [r_] + esperadas
    assert anclas[0][2]["detalle"]["intencion"]["contenido"]["modo"] == "RAMA"


def test_s03_rama_atraviesa_intermedio_desactivado(t):
    """M-CC-01 (filtrar `enabled` en la CTE): C cuelga de B desactivado, a profundidad 3 desde R, y debe caer."""
    owner, cli = t
    r_, a, b, cc, s = _arbol3(cli)
    _como_owner(owner, "UPDATE gapto.clasificaciones_tercero SET enabled = false WHERE id = %s", (b,))
    r = _desactivar(cli, owner, r_, "RAMA")
    assert r.status_code == 200, r.text
    assert _nodo(owner, cc)[0] is False and r.json()["desactivadas"] == [r_] + sorted([a, cc, s])


def test_s13_nodos_ya_desactivados_no_se_escriben_ni_se_auditan(t):
    """M-CC-03 (exclusion de los ya desactivados): B ya desactivado no sube version ni se audita."""
    owner, cli = t
    r_, a, b, cc, s = _arbol3(cli)
    _como_owner(owner, "UPDATE gapto.clasificaciones_tercero SET enabled = false WHERE id = %s", (b,))
    v_b = _rv(owner, b)
    i = uuid.uuid4()
    assert _desactivar(cli, owner, r_, "RAMA", intencion=i).status_code == 200
    assert _rv(owner, b) == v_b
    assert b not in [str(x[1]) for x in _auditorias(owner, i)]


def test_aj05_raiz_ya_desactivada_con_descendientes_activos(t):
    """S-13: la raiz no se escribe (misma version), sus descendientes activos si."""
    owner, cli = t
    r_, a, b, cc, s = _arbol3(cli)
    _como_owner(owner, "UPDATE gapto.clasificaciones_tercero SET enabled = false WHERE id = %s", (r_,))
    v_r = _rv(owner, r_)
    i = uuid.uuid4()
    r = _desactivar(cli, owner, r_, "RAMA", intencion=i)
    assert r.status_code == 200, r.text
    assert _rv(owner, r_) == v_r and r.json()["desactivadas"] == sorted([a, b, cc, s])
    assert all(_nodo(owner, n)[0] is False for n in (a, b, cc, s))
    raiz = [json.loads(x[2]) for x in _auditorias(owner, i) if str(x[1]) == r_]
    assert len(raiz) == 1                                                           # el ancla S-12, sin version


def test_aj06_todo_desactivado_solo_deja_el_registro_de_intencion(t):
    """S-12/S-13: ninguna escritura salvo el ancla; ninguna version sube."""
    owner, cli = t
    r_, a, b, cc, s = _arbol3(cli)
    _como_owner(owner, "UPDATE gapto.clasificaciones_tercero SET enabled = false WHERE id = ANY(%s)",
                ([uuid.UUID(x) for x in (r_, a, b, cc, s)],))
    versiones = {n: _rv(owner, n) for n in (r_, a, b, cc, s)}
    i = uuid.uuid4()
    r = _desactivar(cli, owner, r_, "RAMA", intencion=i)
    assert r.status_code == 200 and r.json()["desactivadas"] == [] and r.json()["modificadas"] == []
    assert {n: _rv(owner, n) for n in versiones} == versiones
    auditadas = _auditorias(owner, i)
    assert [str(x[1]) for x in auditadas] == [r_]
    assert json.loads(auditadas[0][2])["detalle"]["resultado"]["desactivadas"] == []          # D-01: el ancla


def test_s04_asignaciones_y_principal_intactas_y_ningun_tercero_sube_version(t):
    """M-CC-04 (asignaciones intactas)."""
    owner, cli = t
    r_, a, b, cc, s = _arbol3(cli)
    tid = c.tercero(cli, "Fontaneria Sur", "EMPRESA")
    assert _asignar(cli, owner, tid, [b, cc], principal=cc).status_code == 200
    v_t = _ver_tercero(owner, tid)
    filas_antes = h.leer(owner, "SELECT clasificacion_id, principal FROM gapto.tercero_clasificaciones "
                                "WHERE tercero_id = %s ORDER BY clasificacion_id", (tid,))
    assert _desactivar(cli, owner, r_, "RAMA").status_code == 200
    assert _ver_tercero(owner, tid) == v_t
    assert h.leer(owner, "SELECT clasificacion_id, principal FROM gapto.tercero_clasificaciones "
                         "WHERE tercero_id = %s ORDER BY clasificacion_id", (tid,)) == filas_antes


def test_s04_rollback_completo_con_fallo_inyectado(t, monkeypatch):
    """M-CC-02 (atomicidad): el segundo nodo falla; ni estados, ni versiones, ni auditorias quedan."""
    owner, cli = t
    r_, a, b, cc, s = _arbol3(cli)
    original = repo_con.actualizar_clasificacion
    llamadas = {"n": 0}

    def falla_al_segundo(sesion, cid, cambios):
        llamadas["n"] += 1
        if llamadas["n"] == 2:
            raise base_contratos.Abortar(Rechazo(e.ENTRADA_INVALIDA))
        return original(sesion, cid, cambios)

    monkeypatch.setattr(repo_con, "actualizar_clasificacion", falla_al_segundo)
    antes, n_aud = c.huella(), _n_auditorias_tabla(owner)
    r = _desactivar(cli, owner, r_, "RAMA")
    assert r.status_code == 422, r.text
    assert c.huella() == antes and _n_auditorias_tabla(owner) == n_aud
    assert llamadas["n"] == 2


def test_s04_conflicto_de_version(t):
    owner, cli = t
    r_, a, b, cc, s = _arbol3(cli)
    antes = c.huella()
    c.rechazo_sin_cambios(cli, _desactivar(cli, owner, r_, "RAMA", version=_rv(owner, r_) + 1), 409,
                          "VERSION_DESFASADA", antes)


# ================================================================== S-11/S-12 intencion y replay
def test_aj03_replay_de_rama_no_recorre_ni_escribe(t):
    """S-12: el replay devuelve los ids de entonces. Tras la orden aparece (por una via ajena) un descendiente activo;
    el replay no lo toca, no audita y no sube versiones (M-CC-11: replay que vuelve a recorrer)."""
    owner, cli = t
    r_, a, b, cc, s = _arbol3(cli)
    i = uuid.uuid4()
    v = _rv(owner, r_)
    r1 = _desactivar(cli, owner, r_, "RAMA", intencion=i, version=v)
    assert r1.status_code == 200, r1.text
    nuevo = uuid.uuid4()
    _como_owner(owner, "INSERT INTO gapto.clasificaciones_tercero (id, owner_user_id, parent_id, nombre) "
                       "VALUES (%s, current_setting('gapto.owner_user_id')::uuid, %s, 'Tardia')", (nuevo, uuid.UUID(b)))
    antes, n_aud = c.huella(), _n_auditorias_tabla(owner)
    r2 = _desactivar(cli, owner, r_, "RAMA", intencion=i, version=v)
    assert r2.status_code == 200, r2.text
    assert r2.json()["idempotente"] is True and r2.json()["desactivadas"] == r1.json()["desactivadas"]
    assert c.huella() == antes and _n_auditorias_tabla(owner) == n_aud
    assert _nodo(owner, nuevo)[0] is True


def test_aj04_omitir_modo_y_enviar_solo_son_la_misma_intencion(t):
    """S-11: omitido == SOLO en el contenido (M-CC-10)."""
    owner, cli = t
    hoja = _alta(cli, "Hoja")["id"]
    i, v = uuid.uuid4(), 1
    assert _desactivar(cli, owner, hoja, None, intencion=i, version=v).status_code == 200
    r = _desactivar(cli, owner, hoja, "SOLO_SI_SIN_HIJOS_ACTIVOS", intencion=i, version=v)
    assert r.status_code == 200 and r.json()["idempotente"] is True, r.text


def test_aj11_reutilizar_la_intencion_con_otro_modo_es_identidad_reutilizada(t):
    owner, cli = t
    hoja = _alta(cli, "Hoja")["id"]
    i = uuid.uuid4()
    assert _desactivar(cli, owner, hoja, None, intencion=i, version=1).status_code == 200
    antes = c.huella()
    c.rechazo_sin_cambios(cli, _desactivar(cli, owner, hoja, "RAMA", intencion=i, version=1), 409,
                          "IDENTIDAD_REUTILIZADA_CON_OTRA_INTENCION", antes)


def test_s11_intencion_historica_sin_modo_se_normaliza_como_solo(t):
    """Una auditoria sellada antes de 0912K (contenido sin `modo`) se reconoce como SOLO en el replay."""
    owner, cli = t
    hoja = uuid.UUID(_alta(cli, "Hoja")["id"])
    i = uuid.uuid4()

    def como_la_v010(s):                     # la escritura y el sello exactos de terceros.py v0.1.0 (_comando_arbol)
        antes = repo_con.snapshot_clasificacion(s, hoja)
        repo_con.actualizar_clasificacion(s, hoja, {"enabled": False})
        base_contratos.auditar(s, hoja, operacion="CLASIFICACION_DESACTIVAR",
                               motivo="F06-02/03 CLASIFICACION DESACTIVAR", antes=antes,
                               despues=repo_con.snapshot_clasificacion(s, hoja), contenido={"row_version_esperada": 1},
                               tabla="clasificaciones_tercero")

    fh.unidad().ejecutar(ContextoOperacion.de_usuario(owner, request_id=i), como_la_v010, nombre="test 0912K historica")
    r = _desactivar(cli, owner, hoja, None, intencion=i, version=1)
    assert r.status_code == 200 and r.json()["idempotente"] is True, r.text
    r = _desactivar(cli, owner, hoja, "RAMA", intencion=i, version=1)
    assert r.status_code == 409 and r.json()["codigo"] == "IDENTIDAD_REUTILIZADA_CON_OTRA_INTENCION", r.text


# ================================================================== S-07 cadena activa
def test_s07_reactivar_con_ancestro_lejano_desactivado(t):
    """M-CC-05 (cadena en reactivar): R desactivada, A activa, B desactivada -> reactivar B se rechaza."""
    owner, cli = t
    r_, a, b, cc, s = _arbol3(cli)
    _como_owner(owner, "UPDATE gapto.clasificaciones_tercero SET enabled = false WHERE id = ANY(%s)",
                ([uuid.UUID(r_), uuid.UUID(b)],))
    antes = c.huella()
    c.rechazo_sin_cambios(cli, _estado(cli, owner, b, "reactivar"), 409, "CLASIFICACION_ANCESTRO_INACTIVO", antes)


def test_s07_reactivar_sin_cascada(t):
    owner, cli = t
    r_, a, b, cc, s = _arbol3(cli)
    assert _desactivar(cli, owner, r_, "RAMA").status_code == 200
    r = _estado(cli, owner, r_, "reactivar")
    assert r.status_code == 200, r.text
    assert _nodo(owner, r_)[0] is True and all(_nodo(owner, n)[0] is False for n in (a, b, cc, s))


def test_s07_crear_con_ancestro_lejano_desactivado(t):
    """M-CC-06 (cadena en crear): el padre inmediato B esta activo pero R no."""
    owner, cli = t
    r_, a, b, cc, s = _arbol3(cli)
    _como_owner(owner, "UPDATE gapto.clasificaciones_tercero SET enabled = false WHERE id = %s", (r_,))
    antes = c.huella()
    r = c.post(cli, RAIZ, {"intencion_id": str(uuid.uuid4()), "nombre": "Nueva", "parent_id": b})
    c.rechazo_sin_cambios(cli, r, 422, "ENTRADA_INVALIDA", antes)


def test_s14a_mover_nodo_activo_bajo_ancestro_lejano_desactivado(t):
    """S-14 (a), M-CC-12 (mover un nodo activo sin cadena)."""
    owner, cli = t
    r_, a, b, cc, s = _arbol3(cli)
    otro = _alta(cli, "Otro")["id"]
    _como_owner(owner, "UPDATE gapto.clasificaciones_tercero SET enabled = false WHERE id = %s", (r_,))
    antes = c.huella()
    c.rechazo_sin_cambios(cli, _mover(cli, owner, otro, b), 422, "ENTRADA_INVALIDA", antes)


def test_aj07_mover_nodo_desactivado_sin_exigir_cadena(t):
    """S-14 (b): un nodo desactivado se mueve bajo un destino con la cadena desactivada; sube su version."""
    owner, cli = t
    r_, a, b, cc, s = _arbol3(cli)
    suelto = _alta(cli, "Suelto")["id"]
    _como_owner(owner, "UPDATE gapto.clasificaciones_tercero SET enabled = false WHERE id = ANY(%s)",
                ([uuid.UUID(r_), uuid.UUID(suelto)],))
    v = _rv(owner, suelto)
    r = _mover(cli, owner, suelto, b)
    assert r.status_code == 200, r.text
    assert c.uno(owner, "SELECT parent_id FROM gapto.clasificaciones_tercero WHERE id = %s", (suelto,)) == uuid.UUID(b)
    assert _rv(owner, suelto) == v + 1


def test_s14c_mover_rama_con_inconsistencia_previa_no_revalida_descendientes(t):
    """S-14 (c): A (activa) con B desactivada y C activa debajo se mueve a la raiz; C no se toca."""
    owner, cli = t
    r_, a, b, cc, s = _arbol3(cli)
    _como_owner(owner, "UPDATE gapto.clasificaciones_tercero SET enabled = false WHERE id = %s", (b,))
    v_c = _rv(owner, cc)
    assert _mover(cli, owner, a, None).status_code == 200
    assert _nodo(owner, cc) == (True, v_c)


def test_s14d_mover_a_la_raiz_con_unicidad_entre_raices_activas(t):
    owner, cli = t
    _alta(cli, "Comun")
    p = _alta(cli, "P")["id"]
    h_ = _alta(cli, "Comun", p)["id"]
    antes = c.huella()
    c.rechazo_sin_cambios(cli, _mover(cli, owner, h_, None), 409, "CLASIFICACION_NOMBRE_REPETIDO", antes)


# ================================================================== S-10 principal elegible
def test_aj01_principal_desactivada_o_con_cadena_inactiva_no_es_elegible(t):
    """S-10: M-CC-07 (quitar `enabled`) y M-CC-08 (quitar la cadena)."""
    owner, cli = t
    r_, a, b, cc, s = _arbol3(cli)
    tid = c.tercero(cli, "Gestoria Este", "EMPRESA")
    assert _asignar(cli, owner, tid, [b, cc, s]).status_code == 200
    _como_owner(owner, "UPDATE gapto.clasificaciones_tercero SET enabled = false WHERE id = %s", (cc,))
    antes = c.huella()
    c.rechazo_sin_cambios(cli, _asignar(cli, owner, tid, principal=cc), 409, "CLASIFICACION_PRINCIPAL_NO_ELEGIBLE",
                          antes)                                                   # desactivada (M-CC-07)
    _como_owner(owner, "UPDATE gapto.clasificaciones_tercero SET enabled = true WHERE id = %s", (cc,))
    _como_owner(owner, "UPDATE gapto.clasificaciones_tercero SET enabled = false WHERE id = %s", (a,))
    antes = c.huella()
    c.rechazo_sin_cambios(cli, _asignar(cli, owner, tid, principal=cc), 409, "CLASIFICACION_PRINCIPAL_NO_ELEGIBLE",
                          antes)                                                   # activa con ancestro inactivo (M-CC-08)
    r = _asignar(cli, owner, tid, principal=s)
    assert r.status_code == 200, r.text                                            # elegible
    principales = h.leer(owner, "SELECT clasificacion_id FROM gapto.tercero_clasificaciones "
                                "WHERE tercero_id = %s AND principal", (tid,))
    assert principales == [(uuid.UUID(s),)]


def test_s10_principal_persistida_desactivada_se_conserva(t):
    """09o D3: la principal ya persistida y luego desactivada sigue siendo la principal; reenviarla no se valida y
    anadir otra clasificacion no la toca."""
    owner, cli = t
    r_, a, b, cc, s = _arbol3(cli)
    tid = c.tercero(cli, "Seguros Oeste", "EMPRESA")
    assert _asignar(cli, owner, tid, [cc], principal=cc).status_code == 200
    assert _desactivar(cli, owner, cc).status_code == 200
    r = _asignar(cli, owner, tid, [s], principal=cc)
    assert r.status_code == 200, r.text
    assert h.leer(owner, "SELECT clasificacion_id FROM gapto.tercero_clasificaciones WHERE tercero_id = %s "
                         "AND principal", (tid,)) == [(uuid.UUID(cc),)]


def test_s10_principal_en_anadir_de_la_misma_orden_es_elegible(t):
    owner, cli = t
    x = _alta(cli, "X")["id"]
    tid = c.tercero(cli, "Taller Norte", "EMPRESA")
    r = _asignar(cli, owner, tid, [x], principal=x)
    assert r.status_code == 200, r.text


# ================================================================== S-15 ficha del tercero
def test_aj10_ficha_con_enabled_actual_y_ancestro_inactivo(t):
    """S-15: `enabled` leido en la peticion y `ancestro_inactivo` (la parte U-10 esta en Jest)."""
    owner, cli = t
    r_, a, b, cc, s = _arbol3(cli)
    tid = c.tercero(cli, "Electricidad Centro", "EMPRESA")
    assert _asignar(cli, owner, tid, [a, cc, s]).status_code == 200

    def ficha():
        r = c.get(cli, f"/v1/terceros/{tid}")
        assert r.status_code == 200, r.text
        return {x["clasificacion_id"]: (x["enabled"], x["ancestro_inactivo"]) for x in r.json()["clasificaciones"]}

    assert ficha() == {a: (True, False), cc: (True, False), s: (True, False)}
    _como_owner(owner, "UPDATE gapto.clasificaciones_tercero SET enabled = false WHERE id = %s", (b,))
    assert ficha() == {a: (True, False), cc: (True, True), s: (True, False)}
    assert _desactivar(cli, owner, r_, "RAMA").status_code == 200
    assert ficha() == {a: (False, True), cc: (False, True), s: (False, True)}


# ================================================================== AJ12 aislamiento por owner
def test_aj12_rama_no_ve_ni_toca_el_arbol_de_otro_owner(t):
    owner, cli = t
    r_, a, b, cc, s = _arbol3(cli)
    owner2, _actor2, cli2 = c.entorno()
    ajena = _alta(cli2, "Ajena")["id"]
    r = _desactivar(cli2, owner2, r_, "RAMA", version=1)
    assert r.status_code == 404, r.text                                              # no la ve (RLS)
    assert all(_nodo(owner, n)[0] is True for n in (r_, a, b, cc, s))
    assert _desactivar(cli, owner, r_, "RAMA").status_code == 200
    assert _nodo(owner2, ajena)[0] is True
