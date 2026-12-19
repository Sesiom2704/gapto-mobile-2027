# ============================================================
# GAPTO MOBILE 2027
# Fichero: test_472_f06_l308_consumidor_agregado.py
# Ruta: tests/api/test_472_f06_l308_consumidor_agregado.py
# Descripcion: F06-51 · B1-P2 · L3-08 (T-P2-01, R-C53-11): consumidor agregado de la revision de alquileres
#   `tareas_de_revision_agregadas` (app/alquileres/revision.py). Acredita en el RESULTADO AGREGADO (no por igualdad de la
#   lista de ids, Q58-14) que el grupo vivienda-garaje tiene UNA sola tarea visible consultando desde cualquiera de los
#   contratos, desde varios y desde todos (ids=None), en las tres fechas de aviso (01-01, 01-02, 01-03). ORACULOS: E2 O-REN-21
#   (una sola tarea para vivienda y garaje) y contrato B1 v0.5 §5.3 L3-08; nunca el comportamiento observado.
#   Reloj inyectable, fixtures por los escritores reales de test_373 (R/saav) y control de no mutacion (A-2) en cada lectura.
#   NO ACREDITATIVO como N1 mientras no se registre el contrato (T-RA101-01).
# Version: 0.1.0 (F06 1219 L3-08; T-P2-01)
# ============================================================

from __future__ import annotations

import datetime as dt
import uuid

import f05_05_helpers as x5
import f06_01_b2_helpers as b2
import test_373_f06_04b_revision_renta as t3
import test_470_f06_b1p2_l3_bateria as t470

from app.alquileres import revision as rv
from app.core.contexto import ContextoOperacion

F = dt.date
MAR27 = F(2027, 3, 1)
R, ipc, saav = t3.R, t3.ipc, t3.saav
FECHAS = (("2027-01-01", "DOS_MESES"), ("2027-02-01", "UN_MES"), ("2027-03-01", "VENCIDA"))


def agr(owner, ids, hoy: str, *, repetida: bool = True):
    """Consumidor agregado en `hoy` con control de no mutacion (A-2); la relectura inmediata es identica (L3-13)."""
    iso = hoy if "T" in hoy else f"{hoy}T10:00:00"
    antes = t470.huella_total(owner)
    ctx = ContextoOperacion.de_usuario(owner, request_id=uuid.uuid4())
    leer = lambda: b2.unidad().ejecutar(ctx, lambda s: rv.tareas_de_revision_agregadas(s, ids, reloj=x5.reloj(iso)),
                                        solo_lectura=True)
    t = leer()
    assert t470.huella_total(owner) == antes, "el consumidor agregado escribio algo (A-2)"
    if repetida:
        assert leer() == t
    return t


def ordenados(*ms):
    return sorted((m.kid for m in ms), key=str)


# ------------------------------------------------------------------ L3-08: una sola tarea del grupo
def test_l3_08_una_sola_tarea_del_grupo_consultando_desde_cualquiera_de_los_contratos():
    v, g, _ = saav()
    grupo = ordenados(v, g)
    for hoy, aviso in FECHAS:
        for ids in ([v.kid], [g.kid], [v.kid, g.kid], [g.kid, v.kid], None):
            t = agr(v.owner, ids, hoy)
            assert len(t) == 1, (hoy, ids, t)                                       # UNA tarea visible, no dos
            assert (t[0]["aniversario"], t[0]["aviso"]) == (MAR27, aviso)
            assert t[0]["contratos"] == grupo
            esperado = sorted(ids, key=str) if ids else grupo
            assert t[0]["consultada_desde"] == esperado


def test_l3_08_contraste_las_lecturas_por_contrato_suman_dos_y_el_agregado_una():
    """Sin el consumidor agregado, la suma de lecturas por contrato duplicaria la tarea (R-C53-11)."""
    v, g, _ = saav()
    por_contrato = t470.lee(v, "2027-02-01") + t470.lee(g, "2027-02-01")
    assert len(por_contrato) == 2 and len(agr(v.owner, [v.kid, g.kid], "2027-02-01")) == 1


def test_l3_08_ids_repetidos_no_duplican_la_tarea_ni_la_procedencia():
    v, g, _ = saav()
    t = agr(v.owner, [v.kid, v.kid, g.kid, v.kid], "2027-02-01")
    assert len(t) == 1 and t[0]["consultada_desde"] == ordenados(v, g)


def test_l3_08_sin_ids_vacio_y_antes_de_la_ventana_sin_tareas():
    v, g, _ = saav()
    assert agr(v.owner, [], "2027-02-01") == []
    assert agr(v.owner, None, "2026-12-31") == [] and agr(v.owner, [v.kid, g.kid], "2026-12-31") == []


# ------------------------------------------------------------------ L3-08: lo que NO se une
def test_l3_08_contratos_sin_tope_no_se_unen_aunque_compartan_aniversario():
    a = R(importe="600.00", inicio="2026-03-01", fin="2029-02-28", habitacion=1, clausula=ipc("2027-03-01"))
    b = a.otro(importe="500.00", inicio="2026-03-01", fin="2029-02-28", habitacion=2, clausula=ipc("2027-03-01"))
    t = agr(a.owner, None, "2027-02-01")
    assert [x["contratos"] for x in t] == sorted([[a.kid], [b.kid]], key=lambda c: str(c[0]))
    assert all(len(x["consultada_desde"]) == 1 for x in t)


def test_l3_08_grupo_y_contrato_suelto_con_aniversarios_distintos_salen_ordenados_por_aniversario():
    v, g, _ = saav()
    suelto = v.otro(importe="400.00", inicio="2026-04-01", fin="2029-03-31", habitacion=3, clausula=ipc("2027-04-01"))
    t = agr(v.owner, None, "2027-03-01")
    assert [(x["aniversario"], x["contratos"]) for x in t] == [(MAR27, ordenados(v, g)), (F(2027, 4, 1), [suelto.kid])]
    assert [x["aviso"] for x in t] == ["VENCIDA", "UN_MES"]


def test_l3_08_otro_owner_no_aparece_ni_siquiera_pidiendo_su_id():
    v, g, _ = saav()
    otro = R(importe="600.00", inicio="2026-03-01", fin="2029-02-28", clausula=ipc("2027-03-01"))
    propio = agr(otro.owner, None, "2027-02-01")
    assert [x["contratos"] for x in propio] == [[otro.kid]]                       # solo el suyo, nunca el grupo del otro
    assert agr(otro.owner, [v.kid, g.kid], "2027-02-01") == []                    # RLS: contratos ajenos
    assert [x["contratos"] for x in agr(v.owner, None, "2027-02-01")] == [ordenados(v, g)]


def test_l3_08_varios_aniversarios_abiertos_del_mismo_contrato_son_tareas_distintas():
    """Periodicidad mensual: dos aniversarios dentro de la ventana de dos meses son DOS tareas del mismo grupo."""
    m = R(importe="600.00", inicio="2026-03-01", fin="2029-02-28", clausula=ipc("2027-03-01", periodicidad_meses=1))
    t = agr(m.owner, [m.kid], "2027-02-01")
    assert [(x["aniversario"], x["aviso"]) for x in t] == [(MAR27, "UN_MES"), (F(2027, 4, 1), "DOS_MESES")]
    assert len(t) == 2 and all(x["contratos"] == [m.kid] for x in t)


# ------------------------------------------------------------------ L3-08: la resolucion hace desaparecer la tarea agregada
def test_l3_08_w8_o_w9_en_el_grupo_hacen_desaparecer_la_tarea_agregada():
    v, g, _ = saav()
    assert len(agr(v.owner, None, "2027-02-01")) == 1
    r = v.aplicar("2027-02-01T10:00:00", aniversario=MAR27, fecha_aviso_inquilino=F(2027, 2, 1),
                  indice_porcentaje=t3.D("2.5"))
    assert r.decision == "APLICADA"
    assert agr(v.owner, None, "2027-02-01") == [] and agr(v.owner, [g.kid], "2027-03-01") == []
    w, h, _ = saav()
    assert len(agr(w.owner, [h.kid], "2027-02-01")) == 1
    assert not isinstance(w.no_aplicar("2027-02-01T10:00:00", MAR27, "Acuerdo"), rv.Rechazo)
    assert agr(w.owner, None, "2027-02-01") == []


def test_l3_08_siguiente_aniversario_del_grupo_vuelve_a_ser_una_sola_tarea():
    v, g, _ = saav()
    assert not isinstance(v.no_aplicar("2027-02-01T10:00:00", MAR27, "Acuerdo"), rv.Rechazo)
    assert agr(v.owner, None, "2027-12-31") == []
    t = agr(v.owner, [v.kid, g.kid], "2028-01-05")
    assert len(t) == 1 and (t[0]["aniversario"], t[0]["aviso"]) == (F(2028, 3, 1), "DOS_MESES")
    assert t[0]["contratos"] == ordenados(v, g)
