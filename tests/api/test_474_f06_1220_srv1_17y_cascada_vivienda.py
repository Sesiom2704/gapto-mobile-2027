# ============================================================
# GAPTO MOBILE 2027
# Fichero: test_474_f06_1220_srv1_17y_cascada_vivienda.py
# Ruta: tests/api/test_474_f06_1220_srv1_17y_cascada_vivienda.py
# Descripcion: F06 1220 SRV-1 · decision 17y · POST /v1/categorias/{id}/vivienda-rama: poner «asociada a vivienda» = SI
#   en la categoria principal lo propaga a sus subcategorias EXISTENTES en UNA transaccion. Sin cascada del NO, sin
#   herencia a subcategorias futuras (la pregunta al volver el padre a NO es de cliente). Datos sinteticos, sin DDL.
#   Oraculos: O-17Y-01 el padre y todos sus descendientes (dos niveles, habilitadas o no) quedan marcados, con una
#   auditoria y row_version+1 por nodo cambiado, y `modificadas` lo refleja; las categorias ajenas al arbol no cambian;
#   O-17Y-02 una subcategoria de ambito INGRESO se omite (Q-CV-11), con aviso, sin romper la cascada; O-17Y-03 ya
#   marcadas = sin escritura ni auditoria y la repeticion es idempotente; O-17Y-04 una subcategoria nueva despues NO
#   hereda; O-17Y-05 una subcategoria se pone a NO por si sola sin afectar a hermanas ni al padre; O-17Y-06 poner el
#   padre a NO (ruta existente) no toca a las hijas; O-17Y-07 todo o nada: un rechazo a mitad revierte padre e hijas
#   (cero mutaciones y cero auditorias); O-17Y-08 row_version desfasada del padre y padre INGRESO: rechazo sin escritura.
# Version: 0.1.0 (F06 1220 SRV-1 · 17y)
# ============================================================
from __future__ import annotations

import uuid

import pytest

import f05_01_helpers as fh
import vs01_api_helpers as h

MOTIVO = "F06 T2 CAT-VIV ASOCIADA_VIVIENDA"


class Arbol:
    """Vivienda y hogar (padre) > Hogar A, Hogar B (hermanas), Hogar B > Nieta; Nomina (INGRESO hija); Ajena aparte."""

    def __init__(self):
        self.owner, _actor = h.crear_tenant()
        self.cli = h.cliente(self.owner)
        self.padre = fh.crear_categoria(self.owner, "Vivienda y hogar", "GASTO")
        self.a = fh.crear_categoria(self.owner, "Hogar A", "GASTO", parent_id=self.padre)
        self.b = fh.crear_categoria(self.owner, "Hogar B", "AMBOS", parent_id=self.padre)
        self.nieta = fh.crear_categoria(self.owner, "Nieta", "GASTO", parent_id=self.b)
        self.apagada = fh.crear_categoria(self.owner, "Apagada", "GASTO", parent_id=self.padre, enabled=False)
        self.ajena = fh.crear_categoria(self.owner, "Ajena", "GASTO")

    def rama(self, cid=None, version=None):
        cid = cid or self.padre
        return self.cli.post(f"/v1/categorias/{cid}/vivienda-rama",
                             json={"row_version": version or fh.rv(self.owner, cid)}, headers=h.AUTH)

    def marcar(self, cid, valor: bool):
        return self.cli.post(f"/v1/categorias/{cid}/vivienda",
                             json={"asociada_vivienda": valor, "row_version": fh.rv(self.owner, cid)}, headers=h.AUTH)

    def marca(self, cid) -> bool:
        return h.leer(self.owner, "SELECT asociada_vivienda FROM gapto.categorias_financieras WHERE id=%s", (cid,))[0][0]

    def marcas(self) -> dict:
        return {k: self.marca(getattr(self, k)) for k in ("padre", "a", "b", "nieta", "apagada", "ajena")}

    def huella(self) -> list:
        return h.leer(self.owner, "SELECT id, asociada_vivienda, row_version FROM gapto.categorias_financieras "
                                  "ORDER BY id") + h.leer(self.owner, "SELECT count(*) FROM gapto.auditoria WHERE "
                                                                      "tabla='categorias_financieras'")

    def auditorias_viv(self) -> int:
        return h.leer(self.owner, "SELECT count(*) FROM gapto.auditoria WHERE tabla='categorias_financieras' "
                                  "AND motivo = %s", (MOTIVO,))[0][0]


@pytest.fixture()
def t() -> Arbol:
    return Arbol()


def test_o_17y_01_cascada_marca_padre_y_todos_los_descendientes(t):
    versiones = {k: fh.rv(t.owner, getattr(t, k)) for k in ("padre", "a", "b", "nieta", "apagada", "ajena")}
    r = t.rama()
    assert r.status_code == 200, r.text
    j = r.json()
    assert j["idempotente"] is False and j["categoria"]["asociada_vivienda"] is True
    assert t.marcas() == {"padre": True, "a": True, "b": True, "nieta": True, "apagada": True, "ajena": False}
    assert set(j["modificadas"]) == {str(getattr(t, k)) for k in ("padre", "a", "b", "nieta", "apagada")}
    for k in ("padre", "a", "b", "nieta", "apagada"):
        assert fh.rv(t.owner, getattr(t, k)) == versiones[k] + 1, k
        assert [x[1] for x in fh.auditorias(t.owner, getattr(t, k))] == [MOTIVO], k
    assert fh.rv(t.owner, t.ajena) == versiones["ajena"] and fh.auditorias(t.owner, t.ajena) == []
    # misma transaccion = mismo request_id en todas las auditorias de la cascada
    pedidos = {x[2] for k in ("padre", "a", "b", "nieta", "apagada") for x in fh.auditorias(t.owner, getattr(t, k))}
    assert len(pedidos) == 1


def test_o_17y_02_subcategoria_de_ingreso_se_omite_con_aviso(t):
    ingreso = fh.crear_categoria(t.owner, "Nomina", "INGRESO", parent_id=t.padre)
    j = t.rama().json()
    assert t.marca(ingreso) is False and t.marca(t.a) is True and t.marca(t.nieta) is True
    assert str(ingreso) not in j["modificadas"]
    assert j["aviso"] and "1 subcategorias" in j["aviso"]


def test_o_17y_03_ya_marcadas_sin_escritura_y_repeticion_idempotente(t):
    assert t.marcar(t.a, True).status_code == 200
    va = fh.rv(t.owner, t.a)
    aud_a = len(fh.auditorias(t.owner, t.a))
    j = t.rama().json()
    assert str(t.a) not in j["modificadas"] and fh.rv(t.owner, t.a) == va and len(fh.auditorias(t.owner, t.a)) == aud_a
    antes = t.huella()
    r = t.rama()
    assert r.status_code == 200 and r.json()["idempotente"] is True and r.json()["modificadas"] == []
    assert t.huella() == antes


def test_o_17y_04_la_subcategoria_nueva_no_hereda(t):
    assert t.rama().status_code == 200
    nueva = fh.crear_categoria(t.owner, "Nueva", "GASTO", parent_id=t.padre)
    assert t.marca(nueva) is False
    via_api = uuid.uuid4()
    r = t.cli.post("/v1/categorias", json={"id": str(via_api), "nombre": "Por API", "parent_id": str(t.padre),
                                           "ambito": "GASTO", "presupuestable_default": True}, headers=h.AUTH)
    assert r.status_code == 200, r.text
    assert t.marca(via_api) is False


def test_o_17y_05_una_subcategoria_a_no_sin_afectar_hermanas_ni_padre(t):
    assert t.rama().status_code == 200
    assert t.marcar(t.a, False).status_code == 200
    assert t.marcas() == {"padre": True, "a": False, "b": True, "nieta": True, "apagada": True, "ajena": False}


def test_o_17y_06_padre_a_no_no_cascada(t):
    assert t.rama().status_code == 200
    assert t.marcar(t.padre, False).status_code == 200
    assert t.marcas() == {"padre": False, "a": True, "b": True, "nieta": True, "apagada": True, "ajena": False}


def test_o_17y_07_todo_o_nada_un_rechazo_a_mitad_revierte_padre_e_hijas(t, monkeypatch):
    from app.categorias import servicio as serv

    real = serv.marcar_vivienda
    llamadas = []

    def con_fallo(sesion, *, categoria_id, asociada, row_version):
        llamadas.append(categoria_id)
        if len(llamadas) == 3:                              # padre y una hija ya escritos; la tercera rechaza
            return serv.Rechazo(serv.NOMBRE_DUPLICADO)
        return real(sesion, categoria_id=categoria_id, asociada=asociada, row_version=row_version)

    monkeypatch.setattr(serv, "marcar_vivienda", con_fallo)
    antes = t.huella()
    r = fh.en_transaccion(t.owner, lambda s: serv.marcar_vivienda_en_rama(
        s, categoria_id=t.padre, row_version=fh.rv(t.owner, t.padre)))
    assert isinstance(r, serv.Rechazo) and len(llamadas) == 3
    assert t.huella() == antes and t.auditorias_viv() == 0


def test_o_17y_08_version_desfasada_e_ingreso_no_escriben(t):
    antes = t.huella()
    r = t.rama(version=fh.rv(t.owner, t.padre) + 5)
    assert r.status_code == 409 and r.json()["codigo"] == "VERSION_DESFASADA" and t.huella() == antes
    ingreso = fh.crear_categoria(t.owner, "Ingreso raiz", "INGRESO")
    hija = fh.crear_categoria(t.owner, "Hija de ingreso", "GASTO", parent_id=ingreso)
    antes = t.huella()
    r = t.rama(ingreso)
    assert r.status_code == 422 and r.json()["codigo"] == "CATEGORIA_AMBITO_NO_ADMITE_VIVIENDA"
    assert t.huella() == antes and t.marca(hija) is False
    r = t.rama(uuid.uuid4(), 1)
    assert r.status_code == 404 and t.huella() == antes
