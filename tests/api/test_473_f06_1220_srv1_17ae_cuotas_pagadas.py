# ============================================================
# GAPTO MOBILE 2027
# Fichero: test_473_f06_1220_srv1_17ae_cuotas_pagadas.py
# Ruta: tests/api/test_473_f06_1220_srv1_17ae_cuotas_pagadas.py
# Descripcion: F06 1220 SRV-1 · decision 17ae · L-FIN-LIST y L-FIN-ID exponen `cuotas_pagadas` = {pagadas, total} o null.
#   Contrato (financiaciones.cuotas_pagadas): pagadas = cuotas del cuadro con prevision REALIZADA + pagos legacy V3
#   (hecho ACTIVO con vinculo de HECHO RELACIONADO_CON la financiacion y efecto GASTO) que no cuelgan de una cuota
#   2027; total = cuotas del cuadro (null si no hay cuadro); sin cuadro y sin pagos = null (nunca un 0 inventado).
#   Datos sinteticos. Sin DDL. Reutiliza LabPago (test_293) y los fixtures de test_374.
#   Oraculos: O-17AE-01 cuadro sin pagos {0, N}; O-17AE-02 una cuota pagada por la via 2027 {1, N} en listado y ficha;
#   O-17AE-03 el mismo pago con vinculo RELACIONADO_CON no se cuenta dos veces; O-17AE-04 legacy sin cuadro {2, null}
#   (un hecho ANULADO y uno sin efecto GASTO no cuentan); O-17AE-05 sin cuadro ni pagos = null; O-17AE-06 las claves
#   previas de la financiacion no cambian (aditivo).
# Version: 0.1.0 (F06 1220 SRV-1 · 17ae)
# Version: 0.2.0 (F06 1220 INTERESES · 17ay-a): el contador cuenta tambien el hecho de CAPITAL de una cuota legacy (hecho
#   GENERACION_DERECHO_OBLIGACION con vinculo AFECTA_A a su efecto DEUDA negativo), una vez por fecha de cuota: una cuota
#   sin interes ya no se pierde (59 de 96 -> 96 de 96). Oraculos nuevos: O-17AE-07 cuota con capital e intereses = 1;
#   O-17AE-08 cuota solo de capital = 1 y un capital positivo (disposicion) o sin vinculo AFECTA_A no cuenta.
# ============================================================
from __future__ import annotations

import pytest

import vs01_api_helpers as h
from test_293_f06_01h_pago_cuota import LabPago
from test_374_f06_06_pat_vistas import _sql, hecho, prestamo


@pytest.fixture()
def lab():
    return LabPago()


def _total_cuadro(lab) -> int:
    n = lab.sql("SELECT count(*) FROM gapto.financiacion_cuotas WHERE financiacion_entidad_id = %s", (lab.f,))[0][0]
    assert n > 1
    return n


def _ficha(lab, fid=None) -> dict:
    r = lab.cli.get(f"/v1/financiaciones/{fid or lab.f}", headers=h.AUTH)
    assert r.status_code == 200, r.text
    return r.json()


def _listado(lab, fid=None) -> dict:
    j = lab.cli.get("/v1/financiaciones", headers=h.AUTH).json()
    return next(x for x in j["financiaciones"] if x["financiacion_id"] == str(fid or lab.f))


def _legacy(lab, fid, fecha: str, *, tipo_efecto: str = "GASTO"):
    return hecho(lab.owner, fecha, [{"tipo": tipo_efecto, "importe": "50.00" if tipo_efecto == "GASTO" else "-50.00",
                                     "atribucion": [(lab.actor, "50.00" if tipo_efecto == "GASTO" else "-50.00")]}],
                 vinculos_hecho=[(fid, "RELACIONADO_CON")])


def test_o_17ae_01_cuadro_sin_pagos_es_cero_de_n(lab):
    n = _total_cuadro(lab)
    assert _ficha(lab)["cuotas_pagadas"] == {"pagadas": 0, "total": n}
    assert _listado(lab)["cuotas_pagadas"] == {"pagadas": 0, "total": n}


def test_o_17ae_02_una_cuota_pagada_por_la_via_2027(lab):
    n = _total_cuadro(lab)
    assert lab.pagar(1, lab.cuerpo()).status_code == 200
    assert _ficha(lab)["cuotas_pagadas"] == {"pagadas": 1, "total": n}
    assert _listado(lab)["cuotas_pagadas"] == {"pagadas": 1, "total": n}


def test_o_17ae_03_el_pago_2027_con_vinculo_legacy_no_se_cuenta_dos_veces(lab):
    n = _total_cuadro(lab)
    assert lab.pagar(1, lab.cuerpo()).status_code == 200
    hecho_pago = lab.sql("SELECT ph.hecho_id FROM gapto.prevision_hechos ph JOIN gapto.financiacion_cuotas q "
                         "ON q.prevision_id = ph.prevision_id WHERE q.financiacion_entidad_id = %s", (lab.f,))[0][0]
    _sql(lab.owner, [("INSERT INTO gapto.hecho_entidades (id, hecho_id, efecto_id, entidad_id, tipo_relacion, principal, "
                      "owner_user_id) VALUES (gen_random_uuid(), %s, NULL, %s, 'RELACIONADO_CON', false, %s)",
                      (hecho_pago, lab.f, lab.owner))])
    assert _ficha(lab)["cuotas_pagadas"] == {"pagadas": 1, "total": n}


def test_o_17ae_04_legacy_sin_cuadro_cuenta_solo_pagos_validos(lab):
    fid = prestamo(lab.owner, [(lab.actor, 100)], apertura_="5000.00", desde="2026-06-01", nombre="Legacy 17ae")
    _legacy(lab, fid, "2025-01-10")
    _legacy(lab, fid, "2025-02-10")
    sin_gasto = _legacy(lab, fid, "2025-03-10", tipo_efecto="DEUDA")        # capital: no es el hecho de intereses
    anulado = _legacy(lab, fid, "2025-04-10")
    _sql(lab.owner, [("UPDATE gapto.hechos_financieros SET estado = 'ANULADO', anulado_at = now() WHERE id = %s", (anulado,))])
    assert sin_gasto != anulado
    assert _ficha(lab, fid)["cuotas_pagadas"] == {"pagadas": 2, "total": None}
    assert _listado(lab, fid)["cuotas_pagadas"] == {"pagadas": 2, "total": None}


def test_o_17ae_05_sin_cuadro_ni_pagos_es_null_no_cero(lab):
    fid = prestamo(lab.owner, [(lab.actor, 100)], apertura_="5000.00", desde="2026-06-01", nombre="Vacio 17ae")
    assert _ficha(lab, fid)["cuotas_pagadas"] is None
    assert _listado(lab, fid)["cuotas_pagadas"] is None


def test_o_17ae_06_claves_previas_intactas(lab):
    f = _ficha(lab)
    for clave in ("financiacion_id", "nombre", "deuda", "intereses_12m", "fecha_fin_prevista", "vivienda", "cuotas"):
        assert clave in f


def _capital(lab, fid, fecha: str, *, importe: str = "-400.00", vinculo: str = "AFECTA_A"):
    return hecho(lab.owner, fecha, [{"tipo": "DEUDA", "importe": importe, "atribucion": [(lab.actor, importe)],
                                     "vinculos": [(fid, vinculo)]}], tipo="GENERACION_DERECHO_OBLIGACION")


def test_o_17ae_07_cuota_legacy_con_capital_e_intereses_cuenta_una_vez(lab):
    fid = prestamo(lab.owner, [(lab.actor, 100)], apertura_="5000.00", desde="2026-06-01", nombre="Cap+int 17ay")
    _legacy(lab, fid, "2025-01-10")
    _capital(lab, fid, "2025-01-10")
    _capital(lab, fid, "2025-02-10")
    assert _ficha(lab, fid)["cuotas_pagadas"] == {"pagadas": 2, "total": None}


def test_o_17ae_08_solo_el_capital_pagado_de_una_cuota_cuenta(lab):
    fid = prestamo(lab.owner, [(lab.actor, 100)], apertura_="5000.00", desde="2026-06-01", nombre="Cap solo 17ay")
    _capital(lab, fid, "2025-01-10")                                          # cuota sin interes: cuenta
    _capital(lab, fid, "2025-02-10", importe="400.00")                        # disposicion (delta positivo): no
    _capital(lab, fid, "2025-03-10", vinculo="RELACIONADO_CON")               # sin AFECTA_A: no
    hecho(lab.owner, "2025-04-10", [{"tipo": "DEUDA", "importe": "-400.00", "atribucion": [(lab.actor, "-400.00")],
                                     "vinculos": [(fid, "AFECTA_A")]}], tipo="GASTO")   # no es un hecho de capital: no
    assert _ficha(lab, fid)["cuotas_pagadas"] == {"pagadas": 1, "total": None}
