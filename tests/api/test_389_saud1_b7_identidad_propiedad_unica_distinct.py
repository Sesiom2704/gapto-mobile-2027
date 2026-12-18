# ============================================================
# GAPTO MOBILE 2027
# Fichero: test_389_saud1_b7_identidad_propiedad_unica_distinct.py
# Ruta: tests/api/test_389_saud1_b7_identidad_propiedad_unica_distinct.py
# Descripcion: S-AUD-1 fase 1 · B7 (UXF C1) · H-15 (PASO0 §4; B7-C1v11-T.3 / G.2; dictamen 32 §1-2). Discriminantes
#   de dos guardas de identidad de `backend/app/hipotecas/boton_cuota.py` que no tenian mutante ni test propio:
#   - guarda de PROPIEDAD UNICA (`n_props == 1 and propiedad is not None`, l.121): una hipoteca GARANTIZADA_POR dos
#     propiedades distintas no acredita identidad -> `cuota_ref` nulo y `pagar_cuota` IDENTIDAD_NO_ACREDITADA
#     (contrato C1 v0.9 §5 y §21.3: «UNA propiedad por GARANTIZADA_POR»; nunca se elige una);
#   - DISTINCT de `props` (l.54) y de `hips` (l.56): una relacion GARANTIZADA_POR historica repetida hacia la MISMA
#     propiedad (fisicamente representable: el EXCLUDE temporal de 0100 solo prohibe el solape de vigencias) sigue
#     siendo UNA propiedad y UNA hipoteca: `pagar_cuota` disponible y `cuota_ref` con esa propiedad (§21.3:
#     identidades DISTINTAS, el mismo predicado que L-HIP `financiacion_de_propiedad`, que no mira la vigencia).
#   Los mutantes M-SA1-01..04 de scripts/mutantes/f06_uxf_c1_saud1.py mueren con estos tests (causa declarada).
#   Montajes como superusuario en la base DESECHABLE (loopback), con la GUC del tenant, como en test_380.
#   Solo prueba: no toca producto.
# Version: 0.1.0 (S-AUD-1 fase 1 · B7 · H-15; decision 13j-2, mandato COLA 1213 punto 3)
#   (1217i SERIE-2) test_h15_relacion_repetida_y_otra_hipoteca: segunda hipoteca ACTIVA (cerrada=False) por el contrato «solo ACTIVAS» de KO-SWIPE.
# Version: 0.1.1 (S-AUD-1 fase 1 · B7): montaje de la segunda hipoteca ANTES de la relacion repetida (pk duplicada en t1).
# ============================================================
from __future__ import annotations

import uuid

import pytest

import vs01_api_helpers as h
from test_311_f06_t4_dc710_bloque_cuota import LabSwipe
from test_380_f06_uxf_c1_detalle_cuota import (DISPONIBLE, GENERICAS, SIN_ID, VARIAS, _det, _sql_copia, _su,
                                               _su_tx)

MOTIVO_CUOTA = ("Esta previsión es una cuota de una financiación (hipoteca o préstamo): "
                "se paga desde la financiación, no desde aquí.")


@pytest.fixture()
def lab():
    return LabSwipe()


def _segunda_propiedad(lab) -> uuid.UUID:
    """Otra PROPIEDAD del mismo owner (copia de la del laboratorio, sin referencia catastral) y la hipoteca del
    laboratorio GARANTIZADA_POR tambien ella. Una sola transaccion: el subtipo unico de entidades es diferido."""
    nueva = uuid.uuid4()
    _su_tx([_sql_copia("entidades", "t.id = %s", (lab.pid,), {"id": str(nueva)}),
            _sql_copia("propiedades", "t.entidad_id = %s", (lab.pid,),
                       {"entidad_id": str(nueva), "referencia_catastral": None}),
            ("INSERT INTO gapto.entidad_relaciones (entidad_origen_id, entidad_destino_id, tipo_relacion) "
             "VALUES (%s, %s, 'GARANTIZADA_POR')", (lab.f, nueva))], lab.owner)
    return nueva


def _relacion_historica_repetida(lab) -> None:
    """Segunda fila GARANTIZADA_POR hipoteca -> la MISMA propiedad, cerrada en el 2000 (sin solape de vigencias)."""
    _su("INSERT INTO gapto.entidad_relaciones (entidad_origen_id, entidad_destino_id, tipo_relacion, vigente_desde, "
        "vigente_hasta) VALUES (%s, %s, 'GARANTIZADA_POR', DATE '2000-01-01', DATE '2000-12-31')",
        (lab.f, lab.pid), lab.owner)
    assert lab.sql("SELECT count(*) FROM gapto.entidad_relaciones WHERE entidad_origen_id = %s "
                   "AND entidad_destino_id = %s AND tipo_relacion = 'GARANTIZADA_POR'", (lab.f, lab.pid)) == [(2,)]


# ================================================================== guarda de propiedad unica (l.121)
def test_h15_hipoteca_garantizada_por_dos_propiedades_falla_cerrado(lab):
    assert _det(lab, 1)["acciones"]["pagar_cuota"] == DISPONIBLE          # control: antes, una propiedad
    otra = _segunda_propiedad(lab)
    d = _det(lab, 1)
    assert d["cuota_ref"] is None, f"[H15-PROPIEDAD-UNICA] identidad acreditada con dos propiedades: {d['cuota_ref']}"
    assert d["acciones"]["pagar_cuota"] == SIN_ID, f"[H15-PROPIEDAD-UNICA] {d['acciones']['pagar_cuota']}"
    for k in GENERICAS:
        assert d["acciones"][k] == {"disponible": False, "motivo": MOTIVO_CUOTA, "codigo": "PREVISION_DE_CUOTA"}, k
    # la otra propiedad existe y es del owner (el montaje no es un fallo de visibilidad)
    assert lab.sql("SELECT count(*) FROM gapto.entidad_relaciones WHERE entidad_origen_id = %s "
                   "AND tipo_relacion = 'GARANTIZADA_POR'", (lab.f,)) == [(2,)] and otra != lab.pid


def test_h15_dos_propiedades_tambien_en_la_cuota_terminal_sin_identidad(lab):
    """La precedencia no cambia: terminal > identidad. Con dos propiedades, `cuota_ref` sigue nulo."""
    _segunda_propiedad(lab)
    lab.owner_sql("UPDATE gapto.previsiones SET estado = 'OMITIDA' WHERE id = %s", (lab.cuotas()[1],))
    d = _det(lab, 1)
    assert d["cuota_ref"] is None, f"[H15-PROPIEDAD-UNICA] identidad acreditada con dos propiedades: {d['cuota_ref']}"
    assert d["acciones"]["pagar_cuota"]["codigo"] == "PREVISION_TERMINAL"


# ================================================================== DISTINCT de props (l.54) y de hips (l.56)
def test_h15_relacion_repetida_a_la_misma_propiedad_es_una_identidad(lab):
    _relacion_historica_repetida(lab)
    d = _det(lab, 1)
    accion = d["acciones"]["pagar_cuota"]
    assert accion["codigo"] != "IDENTIDAD_NO_ACREDITADA", f"[H15-DISTINCT-PROPS] {accion}"
    assert accion["codigo"] != "VARIAS_HIPOTECAS", f"[H15-DISTINCT-HIPS] {accion}"
    assert accion == DISPONIBLE
    assert d["cuota_ref"] is not None and d["cuota_ref"]["propiedad_id"] == str(lab.pid)
    assert d["cuota_ref"]["financiacion_id"] == str(lab.f) and d["cuota_ref"]["numero_cuota"] == 1


def test_h15_relacion_repetida_y_otra_hipoteca_siguen_siendo_dos_hipotecas(lab):
    """Control del DISTINCT de hips en el otro sentido: con la relacion repetida y OTRA hipoteca de la propiedad
    hay DOS identidades distintas (VARIAS), ni una ni tres; `cuota_ref` sigue acreditada (una propiedad)."""
    from test_380_f06_uxf_c1_detalle_cuota import _segunda_hipoteca
    _segunda_hipoteca(lab, cerrada=False)      # KO-SWIPE «solo ACTIVAS»: la CERRADA ya no cuenta; la otra ha de ser ACTIVA. antes: copia la(s) relacion(es) de la hipoteca con UN id nuevo
    _relacion_historica_repetida(lab)
    d = _det(lab, 1)
    assert d["acciones"]["pagar_cuota"] == VARIAS, f"[H15-DISTINCT] {d['acciones']['pagar_cuota']}"
    assert d["cuota_ref"]["propiedad_id"] == str(lab.pid)


def test_h15_l_hip_y_el_detalle_coinciden_con_la_relacion_repetida(lab):
    """Mismo predicado que L-HIP: con la relacion repetida, la lectura de la hipoteca de la propiedad sigue
    devolviendo la misma financiacion que acredita el detalle."""
    _relacion_historica_repetida(lab)
    r = lab.cli.get(f"/v1/propiedades/{lab.pid}/hipoteca", headers=h.AUTH)
    assert r.status_code == 200, r.text
    assert r.json()["hipoteca"]["financiacion_id"] == _det(lab, 1)["cuota_ref"]["financiacion_id"] == str(lab.f)
