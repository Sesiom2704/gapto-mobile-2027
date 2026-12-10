# ============================================================
# GAPTO MOBILE 2027
# Fichero: test_372_f06_catclas_v03_ancla_y_principal.py
# Ruta: tests/api/test_372_f06_catclas_v03_ancla_y_principal.py
# Descripcion: F06 0912K2 · CAT-CLAS, delta normativo v0.3 en el servidor (D-01 ancla RAMA y D-04 principal sobre el
#   conjunto resultante; dictamen 10 AJ-V21-01/04/05). Por HTTP (adaptador real, gapto_runtime con RLS). Casos
#   BINT-V21-01..05 (ancla, no-op, replays tras evolucionar el arbol, fallo intermedio), duplicidad y corrupcion del
#   ancla (rechazo tipado, sin elegir), BINT-V21-12/13 (principal fuera del conjunto final; activa bajo ancestro
#   inactivo, no elegible pero fiel en la ficha) y el oraculo de la principal historica desactivada conservada cuando
#   la orden no fija otra. BINT-V21-11 (historicas sin modo) sigue en test_370
#   (test_s11_intencion_historica_sin_modo_se_normaliza_como_solo). Cada test nombra el mutante que lo discrimina
#   (arnes 0912K, M-CC-V21-xx).
# Version: 0.1.0 (F06 0912K2 CAT-CLAS, contrato v0.3; implementacion a riesgo, decision 09w)
# Version: 0.1.1 (F06 0912K2, tirada de mutantes del 10-12): duplicidad del ancla que cuadraria como modificacion
#   (M-CC-V21-06 sobrevivia: las comprobaciones posteriores rechazaban igual el caso de dos anclas sobre la raiz).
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
from app.contratos import terceros as ter
from app.contratos.modelos import Rechazo
from app.core.contexto import ContextoOperacion
from app.repositories import auditoria_repository as auditoria

RAIZ = "/v1/clasificaciones-tercero"


@pytest.fixture()
def t():
    owner, _actor, cli = c.entorno()
    return owner, cli


def _alta(cli, nombre, parent=None) -> str:
    r = c.post(cli, RAIZ, {"intencion_id": str(uuid.uuid4()), "nombre": nombre,
                           **({"parent_id": str(parent)} if parent else {})})
    assert r.status_code == 200, r.text
    return r.json()["clasificacion"]["id"]


def _nodo(owner, cid) -> tuple[bool, int]:
    return h.leer(owner, "SELECT enabled, row_version FROM gapto.clasificaciones_tercero WHERE id = %s", (cid,))[0]


def _rv(owner, cid) -> int:
    return _nodo(owner, cid)[1]


def _desactivar(cli, owner, cid, modo="RAMA", intencion=None, version=None):
    cuerpo = {"intencion_id": str(intencion or uuid.uuid4()),
              "row_version_esperada": version if version is not None else _rv(owner, cid)}
    if modo is not None:
        cuerpo["modo"] = modo
    return c.post(cli, f"{RAIZ}/{cid}/desactivar", cuerpo)


def _reactivar(cli, owner, cid):
    return c.post(cli, f"{RAIZ}/{cid}/reactivar", {"intencion_id": str(uuid.uuid4()),
                                                    "row_version_esperada": _rv(owner, cid)})


def _auditorias(owner, intencion) -> list[tuple]:
    """(registro_id, accion, datos_despues) de la intencion, en orden de escritura."""
    return [(str(f[0]), f[1], json.loads(f[2]) if f[2] else None) for f in h.leer(
        owner, "SELECT registro_id, accion, datos_despues::text FROM gapto.auditoria WHERE request_id = %s "
               "ORDER BY created_at, id", (intencion,))]


def _anclas(owner, intencion) -> list[tuple]:
    return [a for a in _auditorias(owner, intencion)
            if isinstance(a[2], dict) and (a[2].get("detalle") or {}).get("tipo") == "INTENCION_RAMA"]


def _modificaciones(owner, intencion) -> list[tuple]:
    return [a for a in _auditorias(owner, intencion) if a not in _anclas(owner, intencion)]


def _n_auditorias(owner) -> int:
    return c.uno(owner, "SELECT count(*) FROM gapto.auditoria")


def _como_owner(owner, sql, params=()):
    h.como_owner(owner, sql, params)


def _arbol(cli):
    """R > A > B > C (cuatro niveles) y una hermana S de A, todo activo."""
    r = _alta(cli, "Raiz")
    a = _alta(cli, "A", r)
    b = _alta(cli, "B", a)
    cc = _alta(cli, "C", b)
    s = _alta(cli, "S", r)
    return r, a, b, cc, s


def _en_intencion(owner, intencion, fn):
    """Escribe con la MISMA intencion por la via del motor (para fabricar duplicidad o corrupcion del ancla)."""
    fh.unidad().ejecutar(ContextoOperacion.de_usuario(owner, request_id=intencion), fn, nombre="test 0912K2 ancla")


class _Contador:
    """Cuenta llamadas a funciones del repositorio (recorridos y bloqueos) durante un replay."""

    def __init__(self, monkeypatch, *nombres):
        self.n = {x: 0 for x in nombres}
        for x in nombres:
            original = getattr(repo_con, x)

            def envoltorio(*a, _x=x, _o=original, **k):
                self.n[_x] += 1
                return _o(*a, **k)

            monkeypatch.setattr(repo_con, x, envoltorio)


# ================================================================== D-01 ancla RAMA
def test_bint_v21_01_rama_con_raiz_activa_un_ancla_y_auditorias_solo_de_cambios_reales(t):
    """BINT-V21-01. Una ancla inequivoca (accion ACTUALIZAR, detalle.tipo INTENCION_RAMA, intencion normalizada y
    resultado sellado) y una auditoria de MODIFICACION por nodo cambiado, raiz incluida; B ya desactivado no se audita.
    M-CC-V21-01 (la raiz cambiada sin su auditoria de modificacion) y M-CC-V21-02 (ancla sin discriminador)."""
    owner, cli = t
    r_, a, b, cc, s = _arbol(cli)
    _como_owner(owner, "UPDATE gapto.clasificaciones_tercero SET enabled = false WHERE id = %s", (b,))
    i, v = uuid.uuid4(), _rv(owner, r_)
    r = _desactivar(cli, owner, r_, intencion=i, version=v)
    assert r.status_code == 200, r.text
    esperadas = [r_] + sorted([a, cc, s])
    assert r.json()["desactivadas"] == esperadas
    anclas = _anclas(owner, i)
    assert len(anclas) == 1
    registro, accion, despues = anclas[0]
    assert registro == r_ and accion == "ACTUALIZAR"
    detalle = despues["detalle"]
    assert detalle["intencion"] == {"operacion": "CLASIFICACION_DESACTIVAR", "nodo": r_,
                                    "contenido": {"row_version_esperada": v, "modo": "RAMA"}}
    assert detalle["resultado"]["desactivadas"] == esperadas
    assert detalle["resultado"]["clasificacion"]["id"] == r_ and detalle["resultado"]["clasificacion"]["enabled"] is False
    mods = _modificaciones(owner, i)
    assert sorted(m[0] for m in mods) == sorted(esperadas)                       # una por nodo cambiado
    assert all(m[2]["intencion"]["operacion"] == "CLASIFICACION_DESACTIVAR" for m in mods)
    assert all("detalle" not in m[2] for m in mods)                              # ninguna modificacion es ancla


def test_bint_v21_02_rama_sin_cambios_una_ancla_y_ninguna_modificacion(t):
    """BINT-V21-02 / BINT-AJ06. No-op: 1 ancla, 0 modificaciones de clasificaciones, 0 versiones, 0 auditorias de
    modificacion, 0 cambios en asignaciones. M-CC-15 (RAMA sin cambios sin ancla) y M-CC-V21-03 (auditoria de
    modificacion ficticia en el no-op)."""
    owner, cli = t
    r_, a, b, cc, s = _arbol(cli)
    tid = c.tercero(cli, "Cerrajeria Sur", "EMPRESA")
    assert c.post(cli, f"/v1/terceros/{tid}/clasificaciones", {
        "intencion_id": str(uuid.uuid4()), "row_version_esperada": c.uno(owner, "SELECT row_version FROM "
                                                                              "gapto.terceros WHERE id = %s", (tid,)),
        "anadir": [cc], "principal": cc}).status_code == 200
    todos = [uuid.UUID(x) for x in (r_, a, b, cc, s)]
    _como_owner(owner, "UPDATE gapto.clasificaciones_tercero SET enabled = false WHERE id = ANY(%s)", (todos,))
    versiones = {n: _rv(owner, n) for n in (r_, a, b, cc, s)}
    asign = h.leer(owner, "SELECT clasificacion_id, principal FROM gapto.tercero_clasificaciones ORDER BY 1")
    i = uuid.uuid4()
    r = _desactivar(cli, owner, r_, intencion=i)
    assert r.status_code == 200, r.text
    assert r.json()["desactivadas"] == [] and r.json()["modificadas"] == []
    assert len(_anclas(owner, i)) == 1 and _anclas(owner, i)[0][2]["detalle"]["resultado"]["desactivadas"] == []
    assert _modificaciones(owner, i) == []
    assert {n: _rv(owner, n) for n in versiones} == versiones
    assert h.leer(owner, "SELECT clasificacion_id, principal FROM gapto.tercero_clasificaciones ORDER BY 1") == asign


def test_bint_v21_03_replay_de_no_op_tras_evolucionar_el_arbol_devuelve_el_vacio_original(t, monkeypatch):
    """BINT-V21-03. Tras el no-op aparece un descendiente activo; el replay devuelve [] sellado, sin recorrer, sin
    bloquear filas y sin escribir. M-CC-11 (el replay no usa el ancla) y M-CC-V21-04 (replay que recorre)."""
    owner, cli = t
    r_, a, b, cc, s = _arbol(cli)
    _como_owner(owner, "UPDATE gapto.clasificaciones_tercero SET enabled = false WHERE id = ANY(%s)",
                ([uuid.UUID(x) for x in (r_, a, b, cc, s)],))
    i, v = uuid.uuid4(), _rv(owner, r_)
    assert _desactivar(cli, owner, r_, intencion=i, version=v).json()["desactivadas"] == []
    nuevo = uuid.uuid4()
    _como_owner(owner, "INSERT INTO gapto.clasificaciones_tercero (id, owner_user_id, parent_id, nombre) "
                       "VALUES (%s, current_setting('gapto.owner_user_id')::uuid, %s, 'Nueva')", (nuevo, uuid.UUID(a)))
    cuenta = _Contador(monkeypatch, "subarbol_clasificacion", "bloquear_clasificaciones", "clasificacion")
    antes, n_aud = c.huella(), _n_auditorias(owner)
    r = _desactivar(cli, owner, r_, intencion=i, version=v)
    assert r.status_code == 200, r.text
    assert r.json()["idempotente"] is True and r.json()["desactivadas"] == []
    assert cuenta.n == {"subarbol_clasificacion": 0, "bloquear_clasificaciones": 0, "clasificacion": 0}
    assert c.huella() == antes and _n_auditorias(owner) == n_aud
    assert _nodo(owner, nuevo)[0] is True


def test_bint_v21_04_replay_tras_reactivar_un_descendiente_no_vuelve_a_aplicar_la_cascada(t, monkeypatch):
    """BINT-V21-04. Tras la RAMA se reactiva A (la version de la raiz no cambia); el replay devuelve los ids de
    entonces y la vista SELLADA de la raiz, no recorre y A sigue activa. M-CC-11 y M-CC-V21-04."""
    owner, cli = t
    r_, a, b, cc, s = _arbol(cli)
    i, v = uuid.uuid4(), _rv(owner, r_)
    r1 = _desactivar(cli, owner, r_, intencion=i, version=v)
    assert r1.status_code == 200, r1.text
    _como_owner(owner, "UPDATE gapto.clasificaciones_tercero SET enabled = true WHERE id = %s", (r_,))
    assert _reactivar(cli, owner, a).status_code == 200
    _como_owner(owner, "UPDATE gapto.clasificaciones_tercero SET enabled = false WHERE id = %s", (r_,))
    v_raiz = _rv(owner, r_)
    cuenta = _Contador(monkeypatch, "subarbol_clasificacion", "bloquear_clasificaciones")
    antes, n_aud = c.huella(), _n_auditorias(owner)
    r2 = _desactivar(cli, owner, r_, intencion=i, version=v)
    assert r2.status_code == 200, r2.text
    assert r2.json()["idempotente"] is True and r2.json()["desactivadas"] == r1.json()["desactivadas"]
    assert r2.json()["clasificacion"] == r1.json()["clasificacion"]                 # el sellado, no el leido ahora
    assert cuenta.n == {"subarbol_clasificacion": 0, "bloquear_clasificaciones": 0}
    assert c.huella() == antes and _n_auditorias(owner) == n_aud
    assert _nodo(owner, a)[0] is True and _rv(owner, r_) == v_raiz


@pytest.mark.parametrize("donde", ["segundo_nodo", "ancla"])
def test_bint_v21_05_fallo_intermedio_revierte_cambios_y_ancla(t, monkeypatch, donde):
    """BINT-V21-05. Un fallo en el segundo nodo o al escribir el ancla: ni estados, ni versiones, ni auditorias, ni
    ancla. M-CC-02 (un savepoint por nodo) y M-CC-V21-05 (el ancla fuera del savepoint de los cambios)."""
    owner, cli = t
    r_, a, b, cc, s = _arbol(cli)
    if donde == "segundo_nodo":
        original = repo_con.actualizar_clasificacion
        llamadas = {"n": 0}

        def falla(sesion, cid, cambios):
            llamadas["n"] += 1
            if llamadas["n"] == 2:
                raise base_contratos.Abortar(Rechazo(e.ENTRADA_INVALIDA))
            return original(sesion, cid, cambios)

        monkeypatch.setattr(repo_con, "actualizar_clasificacion", falla)
    else:
        original_reg = auditoria.registrar

        def falla_ancla(sesion, **k):
            if "detalle" in (k.get("datos_despues_json") or ""):
                raise base_contratos.Abortar(Rechazo(e.ENTRADA_INVALIDA))
            return original_reg(sesion, **k)

        monkeypatch.setattr(auditoria, "registrar", falla_ancla)
    i = uuid.uuid4()
    antes, n_aud = c.huella(), _n_auditorias(owner)
    r = _desactivar(cli, owner, r_, intencion=i)
    assert r.status_code == 422, r.text
    assert c.huella() == antes and _n_auditorias(owner) == n_aud and _auditorias(owner, i) == []
    assert all(_nodo(owner, n) == (True, 1) for n in (r_, a, b, cc, s))


def test_d01_ancla_duplicada_rechazo_tipado_sin_elegir(t):
    """D-01 duplicidad: dos anclas para la misma intencion -> INTENCION_RAMA_INCONSISTENTE, nada cambia.
    M-CC-V21-06 (elegir la primera ancla)."""
    owner, cli = t
    r_, a, *_ = _arbol(cli)
    i, v = uuid.uuid4(), _rv(owner, r_)
    r1 = _desactivar(cli, owner, r_, intencion=i, version=v)
    assert r1.status_code == 200, r1.text
    _en_intencion(owner, i, lambda s: ter._anclar_rama(s, uuid.UUID(r_), {"row_version_esperada": v, "modo": "RAMA"},
                                                         r1.json()["desactivadas"]))
    assert len(_anclas(owner, i)) == 2
    antes = c.huella()
    c.rechazo_sin_cambios(cli, _desactivar(cli, owner, r_, intencion=i, version=v), 409,
                          "INTENCION_RAMA_INCONSISTENTE", antes)


def test_d01_ancla_duplicada_que_cuadraria_como_modificacion(t):
    """D-01 duplicidad que las comprobaciones posteriores NO detectan: el primer ancla (raiz) declara desactivada la
    hija sin auditoria propia y un segundo ancla cae sobre la hija. Si la duplicidad no se rechazase por si misma, el
    segundo ancla contaria como la modificacion de la hija y el replay devolveria 200. M-CC-V21-06 (len < 1)."""
    owner, cli = t
    r_, a, *_ = _arbol(cli)
    i, v = uuid.uuid4(), _rv(owner, r_)
    contenido = {"row_version_esperada": v, "modo": "RAMA"}
    _en_intencion(owner, i, lambda s: ter._anclar_rama(s, uuid.UUID(r_), contenido, [a]))      # transacciones
    _en_intencion(owner, i, lambda s: ter._anclar_rama(s, uuid.UUID(a), contenido, []))        # distintas: orden fijo
    assert [x[0] for x in _anclas(owner, i)] == [r_, a] and _modificaciones(owner, i) == []
    antes = c.huella()
    c.rechazo_sin_cambios(cli, _desactivar(cli, owner, r_, intencion=i, version=v), 409,
                          "INTENCION_RAMA_INCONSISTENTE", antes)


def test_d01_ancla_corrupta_rechazo_tipado(t):
    """D-01 corrupcion: un ancla sin resultado sellado -> INTENCION_RAMA_INCONSISTENTE. M-CC-V21-07."""
    owner, cli = t
    hoja = _alta(cli, "Hoja")
    i = uuid.uuid4()

    def ancla_rota(s):
        auditoria.registrar(s, tabla="clasificaciones_tercero", registro_id=uuid.UUID(hoja),
                            accion=auditoria.ACCION_ACTUALIZAR, datos_antes_json=None,
                            datos_despues_json=json.dumps({"detalle": {"tipo": "INTENCION_RAMA", "intencion": {
                                "operacion": "CLASIFICACION_DESACTIVAR", "nodo": hoja,
                                "contenido": {"row_version_esperada": 1, "modo": "RAMA"}}}}),
                            motivo="test 0912K2 ancla rota")

    _en_intencion(owner, i, ancla_rota)
    antes = c.huella()
    c.rechazo_sin_cambios(cli, _desactivar(cli, owner, hoja, intencion=i, version=1), 409,
                          "INTENCION_RAMA_INCONSISTENTE", antes)
    assert _nodo(owner, hoja) == (True, 1)


def test_d01_modificaciones_que_no_cuadran_con_el_ancla(t):
    """D-01: una auditoria de modificacion de la intencion sobre un nodo que el ancla no sella -> rechazo tipado.
    M-CC-V21-08 (no contrastar las modificaciones con el ancla)."""
    owner, cli = t
    r_, a, b, cc, s = _arbol(cli)
    otro = _alta(cli, "Otro")
    i, v = uuid.uuid4(), _rv(owner, r_)
    assert _desactivar(cli, owner, r_, intencion=i, version=v).status_code == 200

    def intrusa(sesion):
        foto = repo_con.snapshot_clasificacion(sesion, uuid.UUID(otro))
        base_contratos.auditar(sesion, uuid.UUID(otro), operacion="CLASIFICACION_DESACTIVAR", motivo="test",
                               antes=foto, despues=foto, contenido={"row_version_esperada": v, "modo": "RAMA"},
                               extra={"raiz": r_}, tabla="clasificaciones_tercero")

    _en_intencion(owner, i, intrusa)
    antes = c.huella()
    c.rechazo_sin_cambios(cli, _desactivar(cli, owner, r_, intencion=i, version=v), 409,
                          "INTENCION_RAMA_INCONSISTENTE", antes)


def test_d01_ancla_reutilizada_en_otro_nodo_o_con_otro_contenido(t):
    """D-01: la misma intencion sobre otro nodo o con otra version esperada -> IDENTIDAD_REUTILIZADA."""
    owner, cli = t
    r_, a, *_ = _arbol(cli)
    otro = _alta(cli, "Otro")
    i, v = uuid.uuid4(), _rv(owner, r_)
    assert _desactivar(cli, owner, r_, intencion=i, version=v).status_code == 200
    antes = c.huella()
    c.rechazo_sin_cambios(cli, _desactivar(cli, owner, otro, intencion=i, version=1), 409,
                          "IDENTIDAD_REUTILIZADA_CON_OTRA_INTENCION", antes)
    c.rechazo_sin_cambios(cli, _desactivar(cli, owner, r_, intencion=i, version=v + 7), 409,
                          "IDENTIDAD_REUTILIZADA_CON_OTRA_INTENCION", antes)


def test_d01_solo_no_se_generaliza_sin_ancla(t):
    """D-01 «no se generaliza a SOLO»: una desactivacion SOLO no deja ancla RAMA y su replay sigue el historico."""
    owner, cli = t
    hoja = _alta(cli, "Hoja")
    i = uuid.uuid4()
    assert _desactivar(cli, owner, hoja, modo=None, intencion=i, version=1).status_code == 200
    assert _anclas(owner, i) == [] and len(_auditorias(owner, i)) == 1
    r = _desactivar(cli, owner, hoja, modo="SOLO_SI_SIN_HIJOS_ACTIVOS", intencion=i, version=1)
    assert r.status_code == 200 and r.json()["idempotente"] is True, r.text


def test_d01_replay_historico_formato_0912k_sin_ancla_conserva_su_comportamiento(t):
    """D-01 replay historico: una RAMA sellada con el formato de 0912K (la raiz con la lista y sin ancla) se sigue
    reconociendo como reintento identico."""
    owner, cli = t
    r_, a, *_ = _arbol(cli)
    i, v = uuid.uuid4(), _rv(owner, r_)
    contenido = {"row_version_esperada": v, "modo": "RAMA"}

    def como_0912k(s):
        for cid in (uuid.UUID(a),):
            antes = repo_con.snapshot_clasificacion(s, cid)
            repo_con.actualizar_clasificacion(s, cid, {"enabled": False})
            base_contratos.auditar(s, cid, operacion="CLASIFICACION_DESACTIVAR", motivo="t", antes=antes,
                                   despues=repo_con.snapshot_clasificacion(s, cid), contenido=contenido,
                                   extra={"raiz": r_}, tabla="clasificaciones_tercero")
        raiz = uuid.UUID(r_)
        antes = repo_con.snapshot_clasificacion(s, raiz)
        repo_con.actualizar_clasificacion(s, raiz, {"enabled": False})
        base_contratos.auditar(s, raiz, operacion="CLASIFICACION_DESACTIVAR", motivo="t", antes=antes,
                               despues=repo_con.snapshot_clasificacion(s, raiz), contenido=contenido,
                               extra={"desactivadas": [r_, a]}, tabla="clasificaciones_tercero")

    _en_intencion(owner, i, como_0912k)
    r = _desactivar(cli, owner, r_, intencion=i, version=v)
    assert r.status_code == 200 and r.json()["idempotente"] is True, r.text
    assert r.json()["desactivadas"] == [r_, a]


# ================================================================== D-04 principal sobre el conjunto resultante
def _ver(owner, tid):
    return c.uno(owner, "SELECT row_version FROM gapto.terceros WHERE id = %s", (tid,))


def _asignar(cli, owner, tid, anadir=(), **extra):
    return c.post(cli, f"/v1/terceros/{tid}/clasificaciones", {
        "intencion_id": str(uuid.uuid4()), "row_version_esperada": _ver(owner, tid),
        "anadir": [str(x) for x in anadir], **extra})


def _principal(owner, tid):
    return h.leer(owner, "SELECT clasificacion_id FROM gapto.tercero_clasificaciones WHERE tercero_id = %s "
                         "AND principal", (tid,))


def test_bint_v21_12_principal_fuera_del_conjunto_resultante_se_rechaza(t):
    """BINT-V21-12. X activa y con la cadena activa, pero ni asignada ni en `anadir`: no esta en el conjunto final.
    M-CC-V21-09 (no exigir la pertenencia al conjunto resultante)."""
    owner, cli = t
    x = _alta(cli, "X")
    y = _alta(cli, "Y")
    tid = c.tercero(cli, "Pinturas Norte", "EMPRESA")
    assert _asignar(cli, owner, tid, [y]).status_code == 200
    antes = c.huella()
    c.rechazo_sin_cambios(cli, _asignar(cli, owner, tid, principal=x), 409, "CLASIFICACION_PRINCIPAL_NO_ELEGIBLE",
                          antes)
    assert _principal(owner, tid) == []


def test_bint_v21_13_activa_bajo_ancestro_inactivo_no_elegible_y_fiel_en_la_ficha(t):
    """BINT-V21-13. C activa bajo A desactivada: la ficha del tercero que ya la tenia como principal la representa
    fielmente (principal, enabled y ancestro_inactivo); no es elegible como NUEVA principal en otro tercero.
    M-CC-08 (cadena) y M-CC-18 (ancestro_inactivo)."""
    owner, cli = t
    r_ = _alta(cli, "Raiz")
    a = _alta(cli, "A", r_)
    cc = _alta(cli, "C", a)
    t1 = c.tercero(cli, "Jardines Este", "EMPRESA")
    t2 = c.tercero(cli, "Jardines Oeste", "EMPRESA")
    assert _asignar(cli, owner, t1, [cc], principal=cc).status_code == 200
    _como_owner(owner, "UPDATE gapto.clasificaciones_tercero SET enabled = false WHERE id = %s", (a,))
    ficha = c.get(cli, f"/v1/terceros/{t1}")
    assert ficha.status_code == 200, ficha.text
    fila = next(x for x in ficha.json()["clasificaciones"] if x["clasificacion_id"] == cc)
    assert (fila["principal"], fila["enabled"], fila["ancestro_inactivo"]) == (True, True, True)
    assert _asignar(cli, owner, t2, [cc]).status_code == 200                       # se puede asignar (esta activa)
    antes = c.huella()
    c.rechazo_sin_cambios(cli, _asignar(cli, owner, t2, principal=cc), 409, "CLASIFICACION_PRINCIPAL_NO_ELEGIBLE",
                          antes)


def test_d04_principal_historica_desactivada_se_conserva_si_la_orden_no_fija_otra(t):
    """D-04 (oraculo propio): la orden solo anade; la principal persistida y desactivada sigue siendo la principal.
    M-CC-V21-10 (una orden sin principal toca la persistida) y M-CC-V21-11 (reenviar la persistida se valida)."""
    owner, cli = t
    p = _alta(cli, "P")
    q = _alta(cli, "Q")
    tid = c.tercero(cli, "Reformas Centro", "EMPRESA")
    assert _asignar(cli, owner, tid, [p], principal=p).status_code == 200
    assert _desactivar(cli, owner, p, modo=None).status_code == 200
    r = _asignar(cli, owner, tid, [q])
    assert r.status_code == 200, r.text
    assert _principal(owner, tid) == [(uuid.UUID(p),)]
    r = _asignar(cli, owner, tid, principal=p)                                     # reenviarla tampoco la cambia
    assert r.status_code == 200, r.text
    assert _principal(owner, tid) == [(uuid.UUID(p),)]
