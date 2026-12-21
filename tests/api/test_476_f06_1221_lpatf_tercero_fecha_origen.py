# ============================================================
# GAPTO MOBILE 2027
# Fichero: test_476_f06_1221_lpatf_tercero_fecha_origen.py
# Ruta: tests/api/test_476_f06_1221_lpatf_tercero_fecha_origen.py
# Descripcion: F06 1221 LPATF · L-PAT-F «Te deben y debes» envia, de forma ADITIVA y sin DDL, `contrapartes[].tercero_id`
#   y, por posicion, `detalle.tercero_id` y `detalle.fecha_origen` (decisiones 17aa y 17as; regla 17ao). Sin ellos el
#   cliente no puede mostrar «+90 dias», ordenar por antiguedad ni ofrecer «Liquidar». Contrato:
#   - fecha_origen = fecha_inicio_seguimiento de la posicion (ISO); None si no consta (apertura desconocida);
#   - tercero_id = tercero del actor contraparte (str); None si «Sin dato» (contraparte nula) o actor sin tercero;
#   - aditividad: el orden de las claves y los valores existentes no cambian (los nuevos van al final / dentro de detalle);
#   - dos contrapartes con tercero y fechas distintas no se cruzan. Por HTTP como gapto_runtime; posiciones por SQL.
# Version: 0.1.0 (F06 1221 LPATF)
# ============================================================
from __future__ import annotations

import uuid

import psycopg

import vs01_api_helpers as h
from test_374_f06_06_pat_vistas import LabPat, _posicion, _sql

CLAVES_CONTRAPARTE_PREVIAS = ["actor_id", "nombre", "te_debe", "debes", "posiciones"]
CLAVES_POSICION_PREVIAS = ["tipo", "id", "nombre", "moneda", "estado", "total", "mi_parte", "porcentaje_propio",
                           "motivos", "detalle"]


def _actor_con_tercero(pat, nombre: str):
    import f06_01_b1_helpers as b
    ter = b.tercero(pat.cli, nombre)
    actor = uuid.uuid4()
    _sql(pat.owner, [("INSERT INTO gapto.actores_financieros (id, owner_user_id, tercero_id) VALUES (%s, %s, %s)",
                      (actor, pat.owner, ter))])
    return actor, ter


def _posicion_fecha(owner, tipo, contraparte, apertura_, inicio):
    pid = _posicion(owner, tipo, contraparte, apertura_)
    _sql(owner, [("UPDATE gapto.derechos_obligaciones_financieras SET fecha_inicio_seguimiento = %s WHERE entidad_id = %s",
                  (inicio, pid))])
    return pid


def _montar():
    pat = LabPat(nombre="Piso LPATF")
    pat.berta, pat.ter_berta = _actor_con_tercero(pat, "Berta")
    with psycopg.connect(h.dsn()) as cn:
        cn.execute("SET ROLE gapto_owner")
        cn.execute("SELECT set_config('gapto.owner_user_id', %s, false)", (str(pat.owner),))
        pat.ter_ana = cn.execute("SELECT tercero_id FROM gapto.actores_financieros WHERE id = %s", (pat.ana,)).fetchone()[0]
    pat.p_ana = _posicion_fecha(pat.owner, "DERECHO_COBRO", pat.ana, "100.00", "2026-03-05")
    pat.p_berta = _posicion_fecha(pat.owner, "OBLIGACION_PAGO", pat.berta, "30.00", "2026-07-20")
    pat.p_nula = _posicion_fecha(pat.owner, "DERECHO_COBRO", None, "5.00", "2026-01-15")
    return pat


def _por_actor(j, actor):
    return next(k for k in j["contrapartes"] if k["actor_id"] == (None if actor is None else str(actor)))


def test_tercero_id_y_fecha_origen_por_contraparte_y_posicion_sin_cruzar():
    pat = _montar()
    j = pat.get("/v1/patrimonio/te-deben")
    ana, berta = _por_actor(j, pat.ana), _por_actor(j, pat.berta)
    assert ana["tercero_id"] == str(pat.ter_ana) and berta["tercero_id"] == str(pat.ter_berta)
    assert ana["tercero_id"] != berta["tercero_id"]
    pa = next(p for p in ana["posiciones"] if p["id"] == str(pat.p_ana))
    pb = next(p for p in berta["posiciones"] if p["id"] == str(pat.p_berta))
    assert (pa["detalle"]["tercero_id"], pa["detalle"]["fecha_origen"]) == (str(pat.ter_ana), "2026-03-05")
    assert (pb["detalle"]["tercero_id"], pb["detalle"]["fecha_origen"]) == (str(pat.ter_berta), "2026-07-20")


def test_sin_dato_tercero_nulo_y_fecha_propia():
    pat = _montar()
    j = pat.get("/v1/patrimonio/te-deben")
    sin = _por_actor(j, None)
    assert sin["tercero_id"] is None
    (p,) = sin["posiciones"]
    assert p["detalle"]["tercero_id"] is None and p["detalle"]["fecha_origen"] == "2026-01-15"


def test_apertura_desconocida_fecha_origen_nula():
    pat = _montar()
    pid = uuid.uuid4()
    _sql(pat.owner, [
        ("INSERT INTO gapto.entidades (id, owner_user_id, tipo_entidad, nombre) VALUES (%s, %s, 'DERECHO_OBLIGACION', "
         "'legacy sin apertura')", (pid, pat.owner)),
        ("INSERT INTO gapto.derechos_obligaciones_financieras (entidad_id, tipo, contraparte_actor_id, moneda, estado) "
         "VALUES (%s, 'DERECHO_COBRO', %s, 'EUR', 'ACTIVA')", (pid, pat.ana)),
    ])
    j = pat.get("/v1/patrimonio/te-deben")
    p = next(x for x in _por_actor(j, pat.ana)["posiciones"] if x["id"] == str(pid))
    assert p["detalle"]["fecha_origen"] is None and p["detalle"]["tercero_id"] == str(pat.ter_ana)


def test_aditivo_orden_y_valores_previos_intactos():
    pat = _montar()
    j = pat.get("/v1/patrimonio/te-deben")
    for k in j["contrapartes"]:
        assert list(k)[:5] == CLAVES_CONTRAPARTE_PREVIAS and list(k)[5:] == ["tercero_id"]
        for p in k["posiciones"]:
            assert list(p) == CLAVES_POSICION_PREVIAS
            d = list(p["detalle"])
            assert d[:2] == ["tipo", "contraparte_actor_id"] and d[-2:] == ["tercero_id", "fecha_origen"]
            assert p["detalle"]["contraparte_actor_id"] == k["actor_id"]
    assert list(j)[:5] == ["hoy", "moneda", "reglas", "exhaustivo", "motivos_no_exhaustivo"]
    assert j["te_deben"]["TOTAL"]["importe"] == "105.00" and j["debes"]["TOTAL"]["importe"] == "-30.00"
    assert [k["actor_id"] for k in j["contrapartes"]][-1] is None


def test_resumen_trae_los_mismos_campos():
    pat = _montar()
    r = pat.get("/v1/patrimonio/resumen", desde="2026-01-01", hasta="2026-10-10")
    k = _por_actor(r["te_deben"], pat.ana)
    assert k["tercero_id"] == str(pat.ter_ana)
    assert k["posiciones"][0]["detalle"]["fecha_origen"] == "2026-03-05"
