# ============================================================
# GAPTO MOBILE 2027
# Fichero: test_397_f06_saud1_b3_oe401_exposicion.py
# Ruta: tests/api/test_397_f06_saud1_b3_oe401_exposicion.py
# Descripcion: S-AUD-1 fase 1 ampliada · B3 · O-E4-01 / H-08 (clase A; AJ-C33-11, AJ-C32-09; dictamen 33 STOP-12;
#   mandato S-AUD-1 consolidado v1.0 Fase 1 B3). Exposicion de una posicion de renta OCULTA con el flag apagado
#   (`rentas_04a = False`, el valor de create_app_desde_entorno sin GAPTO_RENTAS_04A=1) en TODAS las superficies:
#   L-PAT-A (/v1/patrimonio/neto), L-PAT-F (/te-deben), resumen (/resumen), series (/series), respuestas de error
#   (lecturas y escrituras de la seccion E con el id de la posicion oculta frente a un id inexistente) y el DTO que
#   consume B3-UI (`faltan[]` de cada agregado, `componentes`, `no_incluidos`, `contrapartes[].posiciones`).
#   Escenario REAL, sin estado inyectado: cobro de renta W3 por HTTP con el flag ENCENDIDO (la escritura crea la
#   OBLIGACION_PAGO con el cotitular por la cadena D1) y lecturas como gapto_runtime con RLS con el flag APAGADO.
#   Control: con el flag encendido la posicion SI aparece (la prueba no es vacia).
#   Solo se fija lo que la politica deja claro (dictamen 33 STOP-12: «con el flag apagado no se deben exponer
#   identificadores, nombres ni referencias de las posiciones que deban permanecer ocultas»): ni el id, ni el nombre
#   de la entidad, ni sus referencias (contraparte de la posicion y hecho que la genera) en ningun valor de la
#   respuesta; y un error con el id oculto es indistinguible del de un id inexistente.
#   NO se fija si se puede revelar la mera EXISTENCIA (exhaustivo/PARCIAL/motivo) ni el RECUENTO (`ocultas`): el
#   contrato no lo deja claro para todas las superficies -> STOP con la cita en el informe; las pruebas no lo eligen.
#   ROJAS sobre a0fa1d0 donde hoy se expone (excepcion tipada ExposicionDePosicionOculta). Contraprueba (VERDE): una
#   implementacion de REFERENCIA solo en el test (stocks.posiciones anonimiza la posicion oculta: id efimero, sin
#   nombre ni contraparte) hace pasar el mismo oraculo, que por tanto no depende de la existencia ni del recuento.
#   No corrige O-E4-01 (fase 2). Datos sinteticos.
# Version: 0.1.0 (F06 S-AUD-1 fase 1 ampliada · B3 · AJ-C33-11; decision 13k; solo pruebas)
# Version: 0.2.0 (F06 Tanda I · 36-bis · decision 14f-1, B3-CTR-16): test_d1_real_* fija sobre ESTE escenario real
#   (cadena D1 por HTTP, sin estado inyectado, lectura como gapto_runtime con RLS y flag apagado) lo que test_411
#   fija con `_es_renta` inyectado: el total queda NO exhaustivo con la causa GENERICA de 13p-3 (SALDOS_NO_EXPUESTOS)
#   y sin recuento. Control con el flag encendido: exhaustivo y sin la causa. Mutantes M-A3-OE401-D1-* del arnes
#   f06_0912l_a3 0.6.0. Solo prueba, sin cambio de producto.
# ============================================================
from __future__ import annotations

import datetime as dt
import uuid

import pytest

import f05_05_helpers as x5
import f06_02_03_helpers as c
import test_342_f06_04a_m2_b3_cobro as b3
import vs01_api_helpers as h

DIC = dt.date(2026, 12, 1)
LECTURA = "2026-12-03T10:00:00"
PRODUCTO, REFERENCIA = "producto", "referencia"


class ExposicionDePosicionOculta(AssertionError):
    """Una superficie expone id, nombre o referencias de una posicion de renta oculta con el flag apagado."""


# ------------------------------------------------------------------ escena real
class Escena:
    def __init__(self):
        self.m = b3.M(importe="320.00")
        cli = self.m.cliente("2026-12-02T10:00:00")                                   # flag ENCENDIDO al escribir
        r = b3.ok(self.m.cobrar(cli, self.m.prevision(DIC), self.m.mia, "320.00", "2026-12-02",
                                obligaciones=[("Simon", "160.00")]))
        assert r["modo"] == "W3"
        self.hecho = uuid.UUID(r["hecho_id"])
        self.owner = self.m.owner
        filas = h.leer(self.owner, "SELECT DISTINCT d.entidad_id, e.nombre, d.contraparte_actor_id FROM "
                                   "gapto.hecho_entidades v JOIN gapto.derechos_obligaciones_financieras d ON "
                                   "d.entidad_id = v.entidad_id JOIN gapto.entidades e ON e.id = d.entidad_id "
                                   "WHERE v.hecho_id = %s", (self.hecho,))
        assert len(filas) == 1, filas
        self.posicion, self.nombre, self.contraparte = filas[0]
        assert self.nombre, "precondicion: la entidad oculta tiene nombre"
        self.sin_flag = h.cliente(self.owner, reloj=x5.reloj(LECTURA))                 # rentas_04a=False
        self.con_flag = h.cliente(self.owner, reloj=x5.reloj(LECTURA), rentas_04a=True)

    def get(self, cli, ruta, **params):
        return cli.get(ruta, params=params, headers=h.AUTH)

    def identificadores(self) -> dict[str, str]:
        return {"id de la posicion": str(self.posicion)}

    def referencias(self) -> dict[str, str]:
        return {"contraparte de la posicion": str(self.contraparte), "hecho que la genera": str(self.hecho)}


@pytest.fixture(scope="module")
def escena():
    return Escena()


@pytest.fixture(params=[PRODUCTO, REFERENCIA])
def mecanismo(request, monkeypatch):
    """REFERENCIA (solo en el test): la posicion oculta se anonimiza en stocks.posiciones (id efimero, sin nombre y
    sin contraparte); conserva su estado y motivos, asi que la existencia y el recuento NO cambian."""
    if request.param == REFERENCIA:
        from app.patrimonio.vistas import stocks
        real = stocks.posiciones

        def posiciones_referencia(*a, **kw):
            comps, dedup = real(*a, **kw)
            for comp in comps:
                if stocks.OCULTA_RENTAS in comp.motivos:
                    comp.id, comp.nombre = uuid.uuid4(), None
                    comp.detalle = {"tipo": comp.detalle["tipo"]}
            return comps, dedup

        monkeypatch.setattr(stocks, "posiciones", posiciones_referencia)
    return request.param


# ------------------------------------------------------------------ oraculo
def _valores(nodo, ruta="$"):
    """(ruta, texto) de cada clave y cada valor escalar de la respuesta."""
    if isinstance(nodo, dict):
        for k, v in nodo.items():
            yield f"{ruta}.{k}", str(k)
            yield from _valores(v, f"{ruta}.{k}")
    elif isinstance(nodo, list):
        for n, v in enumerate(nodo):
            yield from _valores(v, f"{ruta}[{n}]")
    elif nodo is not None:
        yield ruta, str(nodo)


def _exposiciones(cuerpo, prohibidos: dict[str, str], nombre: str | None) -> list[str]:
    salida = []
    for ruta, texto in _valores(cuerpo):
        for que, valor in prohibidos.items():
            if valor in texto:
                salida.append(f"{que} en {ruta}")
        if nombre is not None and texto == nombre:
            salida.append(f"nombre de la posicion ({nombre!r}) en {ruta}")
    return salida


def _exigir_sin_exposicion(superficie: str, cuerpo, prohibidos: dict[str, str], nombre: str | None) -> None:
    exp = _exposiciones(cuerpo, prohibidos, nombre)
    if exp:
        raise ExposicionDePosicionOculta(
            f"{superficie} con rentas_04a=False expone la posicion de renta oculta: {exp[:12]}"
            f"{' …' if len(exp) > 12 else ''} ({len(exp)} apariciones). Dictamen 33 STOP-12 / AJ-C33-11: sin id, "
            "nombre ni referencias (comun.py:121 faltan[]; stocks.py:260-264; te_deben.py)")


def _ok(r) -> dict:
    assert r.status_code == 200, r.text
    return r.json()


SUPERFICIES = {
    "L-PAT-A neto": ("/v1/patrimonio/neto", {}),
    "L-PAT-A neto a fecha": ("/v1/patrimonio/neto", {"fecha": "2026-12-02"}),
    "L-PAT-F te-deben": ("/v1/patrimonio/te-deben", {}),
    "resumen": ("/v1/patrimonio/resumen", {"desde": "2026-12-01", "hasta": "2027-01-01"}),
    "series": ("/v1/patrimonio/series", {"desde": "2026-11-01", "hasta": "2026-12-31"}),
}


def _faltan(cuerpo) -> list[dict]:
    """Todas las entradas `faltan[]` (DTO AgregadoPat de B3-UI) de la respuesta."""
    if isinstance(cuerpo, dict):
        propias = list(cuerpo.get("faltan") or []) if isinstance(cuerpo.get("faltan"), list) else []
        return propias + [f for v in cuerpo.values() for f in _faltan(v)]
    if isinstance(cuerpo, list):
        return [f for v in cuerpo for f in _faltan(v)]
    return []


# ================================================================== control (la prueba no es vacia)
def test_control_con_flag_la_posicion_de_renta_es_visible(escena):
    """Con rentas_04a=True la misma posicion aparece por id en L-PAT-A y en L-PAT-F: el escenario la contiene."""
    neto = _ok(escena.get(escena.con_flag, "/v1/patrimonio/neto"))
    assert any(x["id"] == str(escena.posicion) for x in neto["componentes"])
    td = _ok(escena.get(escena.con_flag, "/v1/patrimonio/te-deben"))
    assert any(p["id"] == str(escena.posicion) for k in td["contrapartes"] for p in k["posiciones"])


# ================================================================== superficies de lectura: id y nombre
@pytest.mark.parametrize("superficie", list(SUPERFICIES))
def test_sin_id_ni_nombre_de_la_posicion_oculta(escena, mecanismo, superficie):
    """ROJA sobre a0fa1d0 con el producto donde se expone; VERDE con la referencia."""
    ruta, params = SUPERFICIES[superficie]
    cuerpo = _ok(escena.get(escena.sin_flag, ruta, **params))
    _exigir_sin_exposicion(superficie, cuerpo, escena.identificadores(), escena.nombre)


@pytest.mark.parametrize("superficie", list(SUPERFICIES))
def test_sin_referencias_de_la_posicion_oculta(escena, mecanismo, superficie):
    """Ni la contraparte de la posicion ni el hecho que la genera. En el resumen solo se miran neto y te_deben
    (flujos y ocupacion son L-PAT-B/C, que incluyen rentas por contrato y no son la posicion)."""
    ruta, params = SUPERFICIES[superficie]
    cuerpo = _ok(escena.get(escena.sin_flag, ruta, **params))
    if superficie == "resumen":
        cuerpo = {"neto": cuerpo["neto"], "te_deben": cuerpo["te_deben"]}
    _exigir_sin_exposicion(superficie, cuerpo, escena.referencias(), None)


@pytest.mark.parametrize("superficie", list(SUPERFICIES))
def test_dto_faltan_de_b3_ui_sin_la_posicion_oculta(escena, mecanismo, superficie):
    """DTO `AgregadoPat.faltan[]` (mobile/src/api/patrimonio_pat.ts en b3-ui-pat @ ca2bc28): ninguna entrada lleva
    el id ni el nombre de la posicion oculta."""
    ruta, params = SUPERFICIES[superficie]
    faltan = _faltan(_ok(escena.get(escena.sin_flag, ruta, **params)))
    malas = [f for f in faltan if f.get("id") == str(escena.posicion) or f.get("nombre") == escena.nombre]
    if malas:
        raise ExposicionDePosicionOculta(f"{superficie}: faltan[] lleva la posicion oculta ({len(malas)}): {malas[:3]}")


# ================================================================== respuestas de error
def _sin_variables(r, x: uuid.UUID) -> tuple:
    """(estado, cuerpo) con el ECO de la propia entrada (el id pedido y las intenciones derivadas de el) sustituido:
    devolver al cliente lo que el mismo envio no revela nada."""
    import json
    texto = r.text
    for eco in (str(x), str(uuid.uuid5(x, "e11")), str(uuid.uuid5(x, "e13"))):
        texto = texto.replace(eco, "<ECO>")
    try:
        return r.status_code, json.loads(texto)
    except ValueError:
        return r.status_code, texto


ERRORES = {
    "L-FIN-ID": lambda e, cli, x: cli.get(f"/v1/financiaciones/{x}", headers=h.AUTH),
    "L-PAT-B por propiedad": lambda e, cli, x: cli.get("/v1/patrimonio/flujos", headers=h.AUTH, params={
        "desde": "2026-12-01", "hasta": "2027-01-01", "propiedad_id": str(x)}),
    "L-PAT-C por propiedad": lambda e, cli, x: cli.get("/v1/patrimonio/ocupacion", headers=h.AUTH, params={
        "desde": "2026-12-01", "hasta": "2027-01-01", "propiedad_id": str(x)}),
    "W-E11 banco-nombre": lambda e, cli, x: cli.post(f"/v1/financiaciones/{x}/banco-nombre", headers=h.AUTH, json={
        "intencion_id": str(uuid.uuid5(x, "e11")), "row_version": 1, "nombre": "x"}),
    "W-E13 cuenta-cargo": lambda e, cli, x: cli.post(f"/v1/financiaciones/{x}/cuenta-cargo", headers=h.AUTH, json={
        "intencion_id": str(uuid.uuid5(x, "e13")), "row_version": 1, "desde_cuota": 1, "cuenta_id": str(e.m.mia)}),
}


@pytest.mark.parametrize("via", list(ERRORES))
def test_error_con_el_id_oculto_indistinguible_de_un_id_inexistente(escena, mecanismo, via):
    """El id de la posicion oculta en una ruta de la seccion E/PAT da EXACTAMENTE la misma respuesta que un id que no
    existe (estado y cuerpo; las intenciones derivan del id y no se devuelven), sin id, nombre ni referencias."""
    antes = c.huella()
    otro = uuid.uuid4()
    r_oculta = ERRORES[via](escena, escena.sin_flag, escena.posicion)
    r_otro = ERRORES[via](escena, escena.sin_flag, otro)
    assert c.huella() == antes, "una respuesta de error escribio"
    oculta, inexistente = _sin_variables(r_oculta, escena.posicion), _sin_variables(r_otro, otro)
    _exigir_sin_exposicion(f"error {via}", oculta[1], {**escena.identificadores(), **escena.referencias()},
                           escena.nombre)
    if oculta != inexistente:
        raise ExposicionDePosicionOculta(f"error {via}: la respuesta con el id oculto {oculta} difiere de la de un id "
                                         f"inexistente {inexistente}")


def test_error_de_periodo_en_series_sin_la_posicion_oculta(escena, mecanismo):
    r = escena.get(escena.sin_flag, "/v1/patrimonio/series", desde="2020-01-01", hasta="2026-12-31")
    assert r.status_code == 422 and r.json()["codigo"] == "SERIE_DEMASIADO_LARGA", r.text
    _exigir_sin_exposicion("error series", r.json(), {**escena.identificadores(), **escena.referencias()},
                           escena.nombre)


# ================================================================== 14f-1 · B3-CTR-16: «no exhaustivo» sobre D1 real
GENERICA = "SALDOS_NO_EXPUESTOS"                    # 13p-3: causa generica (comun.NO_EXPUESTOS)
ESPECIFICA = "OCULTA_POR_EXPOSICION_DE_RENTAS"      # la causa que dice que son rentas (stocks.OCULTA_RENTAS)


def _sin_causa_especifica_ni_recuento(superficie: str, cuerpo) -> None:
    import json
    texto = json.dumps(cuerpo, ensure_ascii=False)
    assert ESPECIFICA not in texto, f"{superficie}: la causa revela que son rentas (13p-3: causa generica)"
    assert '"ocultas"' not in texto, f"{superficie}: recuento de ocultas en la respuesta (13p-3)"


def test_d1_real_l_pat_f_no_exhaustivo_con_causa_generica_y_sin_recuento(escena):
    """14f-1: la posicion que la cadena D1 REAL identifica como renta marca el total de L-PAT-F como no exhaustivo,
    solo con la causa generica y sin recuento (sin _es_renta inyectado: el producto la identifica por si mismo)."""
    j = _ok(escena.get(escena.sin_flag, "/v1/patrimonio/te-deben"))
    assert j["exhaustivo"] is False, j
    assert j["motivos_no_exhaustivo"] == [GENERICA], j["motivos_no_exhaustivo"]
    assert "ocultas" not in j, sorted(j)
    _sin_causa_especifica_ni_recuento("L-PAT-F", j)


def test_d1_real_l_pat_a_marca_la_causa_generica_sin_recuento(escena):
    """14f-1: en L-PAT-A (hoy) el agregado de posiciones y el neto llevan la causa generica en las dos bases, sin
    recuento ni causa especifica, y ningun componente la lleva (la oculta no se lista ni anonimizada)."""
    j = _ok(escena.get(escena.sin_flag, "/v1/patrimonio/neto"))
    _sin_causa_especifica_ni_recuento("L-PAT-A", j)
    assert all(GENERICA not in x["motivos"] for x in j["componentes"]), j["componentes"]
    for base in ("MI_PARTE", "TOTAL"):
        b = j["bases"][base]
        assert GENERICA in b["neto"]["motivos"], (base, b["neto"])
        assert GENERICA in b["posiciones"]["motivos"], (base, b["posiciones"])
        assert b["posiciones"]["estado"] != "CONOCIDO", (base, b["posiciones"])


def test_d1_real_control_con_flag_exhaustivo_y_sin_causa(escena):
    """Control de 14f-1: con rentas_04a=True la misma escena es exhaustiva y sin la causa generica; la marca de las
    pruebas anteriores la produce la ocultacion de la posicion D1, no otra cosa del escenario."""
    j = _ok(escena.get(escena.con_flag, "/v1/patrimonio/te-deben"))
    assert j["exhaustivo"] is True and j["motivos_no_exhaustivo"] == [], j
    n = _ok(escena.get(escena.con_flag, "/v1/patrimonio/neto"))
    for base in ("MI_PARTE", "TOTAL"):
        assert GENERICA not in n["bases"][base]["neto"]["motivos"], (base, n["bases"][base]["neto"])
        assert GENERICA not in n["bases"][base]["posiciones"]["motivos"], (base, n["bases"][base]["posiciones"])
