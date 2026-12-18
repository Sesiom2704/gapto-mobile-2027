# ============================================================
# GAPTO MOBILE 2027
# Fichero: test_470_f06_b1p2_l3_bateria.py
# Ruta: tests/api/test_470_f06_b1p2_l3_bateria.py
# Descripcion: F06-51 · B1-P2 (B1-delta) · bateria L3 del contrato B1 v0.5 §5.3 (L3-01..16, casos L3-15 a-f y L3-16 a-c) sobre
#   la lectura derivada `tareas_de_revision` (app/alquileres/revision.py). Solo los casos POR CREAR; los que ya tienen nodeid
#   en test_373 se citan en `bateria_L3_nodeids.csv` y no se duplican. ORACULOS: salen de E2 (v0.6.1,
#   635c31f8...) y de las decisiones 17e-1 (T-L3-A, T-L3-B) tal como las recoge el contrato §5.3.1-§5.3.2; NUNCA del
#   comportamiento observado de L3 (Q62-4). Si un test discriminante falla, el codigo de L3 no se corrige aqui: la linea pasa
#   a tratamiento N1 (§5.3.2) y el rojo queda como evidencia del contraste (T-E3B-01 a).
#   Reloj inyectable (x5.reloj), fixtures por escritores reales (W1 alta de renta, W6 terminacion HTTP, clausula HTTP),
#   control de no mutacion en CADA lectura (A-2, M-L3-ESCRIBE): recuento de renta_revisiones, regla_versiones, hechos, movimientos,
#   auditoria y huella de previsiones antes y despues. Fixtures declarados directos como owner (igual que test_373): topes.
#   NO ACREDITATIVOS hasta el registro de R-A1-01 en el D-200 de P4a (T-RA101-01).
# Version: 0.1.0 (F06-51 B1-P2; contrato B1 v0.5 §5.3; decisiones 17e-1, 17j-1)
# ============================================================

from __future__ import annotations

import datetime as dt
import uuid

import pytest

import f05_05_helpers as x5
import f06_02_03_helpers as c
import test_352_f06_04a_m2_b8_terminacion as b8
import test_373_f06_04b_revision_renta as t3
import vs01_api_helpers as h

from app.alquileres import revision as rv

D = t3.D
F = dt.date
ipc, R, saav, tope, es_rechazo = t3.ipc, t3.R, t3.saav, t3.tope, t3.es_rechazo
MAR27 = F(2027, 3, 1)


# ------------------------------------------------------------------ utilidades
def huella_total(owner):
    """Control de no mutacion de L3 (A-2): filas de revision, versiones de regla, hechos, movimientos, auditoria, previsiones."""
    return h.leer(owner, "SELECT (SELECT count(*) FROM gapto.renta_revisiones), (SELECT count(*) FROM gapto.regla_versiones), "
                         "(SELECT count(*) FROM gapto.hechos_financieros), (SELECT count(*) FROM gapto.movimientos_tesoreria), "
                         "(SELECT count(*) FROM gapto.auditoria), (SELECT md5(string_agg(p.id::text || p.importe_esperado::text "
                         "|| p.estado || p.row_version::text, ',' ORDER BY p.id)) FROM gapto.previsiones p)")[0]


def lee(m: R, hoy: str, *, repetida: bool = True):
    """L3 en `hoy` (10:00 UTC si solo se da la fecha) con control de no mutacion; la relectura inmediata es identica (L3-13)."""
    iso = hoy if "T" in hoy else f"{hoy}T10:00:00"
    antes = huella_total(m.owner)
    t = m.tareas(iso)
    assert huella_total(m.owner) == antes, "L3 escribio algo (A-2)"
    if repetida:
        assert m.tareas(iso) == t and huella_total(m.owner) == antes
    return t


def av(tareas):
    return [(t["aniversario"], t["aviso"]) for t in tareas]


def grupo(tarea):
    return sorted(tarea["contratos"], key=str)


def terminar_w6(m: R, hoy: str, fin: str):
    """Terminacion por el escritor real W6 (HTTP) con el reloj de `hoy`."""
    cli = h.cliente(m.owner, reloj=x5.reloj(f"{hoy}T10:00:00"), rentas_04a=True)
    r = b8.terminar(cli, m, fin)
    assert r.status_code == 200, r.text
    return r


def fin_real(m: R):
    return c.uno(m.owner, "SELECT fecha_fin_real FROM gapto.contratos WHERE entidad_id = %s", (m.kid,))


def nueva_clausula(m: R, desde: str, clausula: dict, hoy_registro: str = "2026-12-20"):
    """C-REV-01 por la ruta real: version nueva de la clausula con `vigente_desde`, registrada ANTES de la primera lectura."""
    cli = h.cliente(m.owner, reloj=x5.reloj(f"{hoy_registro}T10:00:00"), rentas_04a=True)
    ct = c.leer(cli, m.kid)
    r = c.post(cli, c.ruta(m.kid, "/clausula"), c.cuerpo_v(ct, desde=desde, clausula=clausula))
    assert r.status_code == 200, r.text
    return r.json()["contrato"]["clausulas"]


# ------------------------------------------------------------------ L3-03 / L3-05 (ventana)
def test_l3_03_y_l3_05_ventana_31_01_dos_meses_y_01_03_vencida():
    m = R(importe="600.00", inicio="2026-03-01", fin="2029-02-28", clausula=ipc("2027-03-01"))
    assert lee(m, "2026-12-31") == []                                              # V-1 (L3-01)
    assert av(lee(m, "2027-01-31")) == [(MAR27, "DOS_MESES")]                      # L3-03
    assert av(lee(m, "2027-03-01")) == [(MAR27, "VENCIDA")]                        # L3-05
    assert av(lee(m, "2027-03-20")) == [(MAR27, "VENCIDA")]                        # sigue hasta que hay revision (E2 l.366)


# ------------------------------------------------------------------ L3-06 / L3-07
def test_l3_06_w8_aplicada_la_tarea_desaparece_en_el_grupo():
    v, g, _ = saav()
    assert len(lee(v, "2027-02-01")) == 1 and len(lee(g, "2027-02-01")) == 1
    r = v.aplicar("2027-02-01T10:00:00", aniversario=MAR27, fecha_aviso_inquilino=F(2027, 2, 1), indice_porcentaje=D("2.5"))
    assert r.decision == "APLICADA"
    assert lee(v, "2027-02-01") == [] and lee(g, "2027-02-01") == [] and lee(v, "2027-03-01") == []


def test_l3_07_otro_aniversario_no_queda_oculto_por_una_resolucion_anterior():
    m = R(importe="600.00", inicio="2026-03-01", fin="2030-02-28", clausula=ipc("2027-03-01"))
    assert not isinstance(m.no_aplicar("2027-01-15T10:00:00", MAR27, "Acuerdo"), rv.Rechazo)
    assert lee(m, "2027-02-01") == []                                               # el aniversario resuelto no sale
    assert lee(m, "2027-12-31") == []                                               # 01-01-2028 aun no abre la ventana de 2028
    t = lee(m, "2028-01-05")
    assert av(t) == [(F(2028, 3, 1), "DOS_MESES")]                                  # el de 2028 NO queda oculto por el de 2027


# ------------------------------------------------------------------ L3-08 (parte alcanzable) y L3-09
def test_l3_08_grupo_vivienda_garaje_misma_tarea_desde_ambos_contratos_en_las_tres_fechas():
    """Parte alcanzable de L3-08: la lectura por contrato nombra el mismo grupo desde ambos. El consumidor agregado
    (R-C53-11) no existe: su parte esta en `test_l3_08_consumidor_agregado_por_crear`."""
    v, g, _ = saav()
    for hoy, aviso in (("2027-01-01", "DOS_MESES"), ("2027-02-01", "UN_MES"), ("2027-03-01", "VENCIDA")):
        tv, tg = lee(v, hoy), lee(g, hoy)
        assert av(tv) == [(MAR27, aviso)] and av(tg) == [(MAR27, aviso)]
        assert grupo(tv[0]) == grupo(tg[0]) == sorted([v.kid, g.kid], key=str)


def test_l3_08_consumidor_agregado_por_crear():
    pytest.skip("L3-08 (resultado agregado, una sola tarea visible consultando desde cualquiera de los contratos): el "
                "consumidor agregado NO existe en la candidata (R-C53-11, F7 de E3). Tarjeta T-P2-01. No se crea codigo de producto.")


def test_l3_09_otro_owner_no_ve_tareas_de_un_contrato_ajeno():
    m, otro = R(importe="600.00", inicio="2026-03-01", fin="2029-02-28", clausula=ipc("2027-03-01")), R()
    assert av(lee(m, "2027-02-01")) == [(MAR27, "UN_MES")]
    from app.alquileres import revision as rv_
    from app.core.contexto import ContextoOperacion
    import f06_01_b2_helpers as b2
    ctx = ContextoOperacion.de_usuario(otro.owner, request_id=uuid.uuid4())
    ajeno = b2.unidad().ejecutar(ctx, lambda s: rv_.tareas_de_revision(s, m.kid, reloj=x5.reloj("2027-02-01T10:00:00")),
                                 solo_lectura=True)
    assert ajeno == []


# ------------------------------------------------------------------ L3-10
def test_l3_10_contrato_no_revisable_y_extinguido_sin_tarea():
    sin = R(importe="600.00", inicio="2026-03-01", fin="2029-02-28", clausula={"tipo": "NINGUNA"})
    assert lee(sin, "2027-02-01") == []                                            # no revisable (clausula NINGUNA)
    ext = R(importe="600.00", inicio="2026-03-01", fin="2029-02-28", clausula=ipc("2027-03-01"))
    terminar_w6(ext, "2027-01-31", "2027-01-31")
    assert lee(ext, "2027-02-15") == []                                            # extinguido antes del aniversario (a1)


# ------------------------------------------------------------------ L3-12 (zona horaria del owner)
def test_l3_12_hoy_del_owner_y_no_la_fecha_utc_del_servidor():
    m = R(importe="600.00", inicio="2026-03-01", fin="2029-02-28", clausula=ipc("2027-03-01"))
    # Europe/Madrid (UTC+1 en invierno): 31-12-2026 23:30 UTC ya es 01-01-2027 00:30 en el owner -> abre la ventana.
    assert c.uno(m.owner, "SELECT timezone FROM gapto.usuarios WHERE id = %s", (m.owner,)) == "Europe/Madrid"
    assert lee(m, "2026-12-31T22:30:00") == []                                     # 23:30 del 31-12 local: ventana cerrada
    assert av(lee(m, "2026-12-31T23:30:00")) == [(MAR27, "DOS_MESES")]             # 00:30 del 01-01 local, 31-12 en UTC
    # Otra zona (America/Bogota, UTC-5): 01-01-2027 03:00 UTC es 31-12-2026 22:00 local -> ventana aun cerrada.
    otro = R(importe="600.00", inicio="2026-03-01", fin="2029-02-28", clausula=ipc("2027-03-01"))
    h.como_owner(otro.owner, "UPDATE gapto.usuarios SET timezone = 'America/Bogota' WHERE id = %s", (otro.owner,))
    assert lee(otro, "2027-01-01T03:00:00") == []
    assert av(lee(otro, "2027-01-01T05:00:00")) == [(MAR27, "DOS_MESES")]          # 00:00 del 01-01 en Bogota


# ------------------------------------------------------------------ L3-13 (relectura repetida: sin escrituras)
def test_l3_13_relectura_repetida_no_escribe_hechos_movimientos_ni_avisos():
    v, g, _ = saav()
    antes = huella_total(v.owner)
    for hoy in ("2027-01-01", "2027-02-01", "2027-03-01", "2027-03-20"):
        for _ in range(3):
            v.tareas(f"{hoy}T10:00:00")
            g.tareas(f"{hoy}T10:00:00")
    assert huella_total(v.owner) == antes


# ------------------------------------------------------------------ L3-14 (cambios de mes y año; 29-02 y 31)
def test_l3_14_aniversario_31_con_meses_cortos():
    """Aniversario 31-03-2027: apertura a -2 meses = 31-01; `UN_MES` desde -1 mes = 28-02 (fin de mes, O-A26)."""
    m = R(importe="600.00", inicio="2026-03-31", fin="2029-03-31", clausula=ipc("2027-03-31"))
    A = F(2027, 3, 31)
    assert lee(m, "2027-01-30") == []
    assert av(lee(m, "2027-01-31")) == [(A, "DOS_MESES")]
    assert av(lee(m, "2027-02-27")) == [(A, "DOS_MESES")]
    assert av(lee(m, "2027-02-28")) == [(A, "UN_MES")]
    assert av(lee(m, "2027-03-30")) == [(A, "UN_MES")]
    assert av(lee(m, "2027-03-31")) == [(A, "VENCIDA")]


def test_l3_14_aniversario_29_02_bisiesto_y_su_siguiente_28_02():
    m = R(importe="600.00", inicio="2027-03-01", fin="2031-02-28", clausula=ipc("2028-02-29"))
    A = F(2028, 2, 29)
    assert lee(m, "2027-12-28") == []
    assert av(lee(m, "2027-12-29")) == [(A, "DOS_MESES")]
    assert av(lee(m, "2028-01-28")) == [(A, "DOS_MESES")]
    assert av(lee(m, "2028-01-29")) == [(A, "UN_MES")]
    assert av(lee(m, "2028-02-29")) == [(A, "VENCIDA")]
    assert not isinstance(m.no_aplicar("2028-02-29T10:00:00", A, "Acuerdo"), rv.Rechazo)
    assert lee(m, "2028-12-27") == []
    assert av(lee(m, "2028-12-28")) == [(F(2029, 2, 28), "DOS_MESES")]             # 29-02 -> 28-02 en un año no bisiesto


def test_l3_14_cambio_de_año_31_12_a_01_01():
    m = R(importe="600.00", inicio="2026-03-01", fin="2030-02-28", clausula=ipc("2027-03-01"))
    assert lee(m, "2026-12-31") == [] and av(lee(m, "2027-01-01")) == [(MAR27, "DOS_MESES")]


# ================================================================== L3-15 · vigencia y terminacion (a-f)
def test_l3_15_a1_extinguido_antes_del_aniversario_sin_tarea():
    m = R(importe="600.00", inicio="2026-03-01", fin="2029-02-28", clausula=ipc("2027-03-01"))
    terminar_w6(m, "2027-01-31", "2027-01-31")
    assert fin_real(m) == F(2027, 1, 31)
    assert lee(m, "2027-02-15") == []


def test_l3_15_a2_extinguido_tras_un_aniversario_sin_resolver_tarea_si_y_solo_si_w8_admite():
    m = R(importe="600.00", inicio="2026-03-01", fin="2029-02-28", clausula=ipc("2027-03-01"))
    terminar_w6(m, "2027-03-16", "2027-03-15")
    assert fin_real(m) == F(2027, 3, 15) and m.revisiones() == []
    tarea = lee(m, "2027-03-20")
    r = m.aplicar("2027-03-20T10:00:00", aniversario=MAR27, fecha_aviso_inquilino=F(2027, 2, 1), indice_porcentaje=D("2.5"))
    w8_admite = not isinstance(r, rv.Rechazo)
    if w8_admite:
        assert tarea != [] and av(tarea) == [(MAR27, "VENCIDA")]
    else:
        assert tarea == []                                                         # oraculo de coherencia: tarea visible <=> W8 admite


def test_l3_15_b1_ultimo_dia_hoy_con_aniversario_vencido_tarea_vencida():
    m = R(importe="600.00", inicio="2026-03-01", fin="2029-02-28", clausula=ipc("2027-03-01"))
    terminar_w6(m, "2027-03-10", "2027-03-10")
    assert fin_real(m) == F(2027, 3, 10) and m.revisiones() == []
    t = lee(m, "2027-03-10")
    assert av(t) == [(MAR27, "VENCIDA")] and t[0]["contratos"] == [m.kid]          # E2 §6 l.361 y l.366
    assert lee(m, "2027-03-11") == []                                              # el dia siguiente ya esta extinguido (frontera)


def test_l3_15_b2_ultimo_dia_hoy_con_aniversario_posterior_sin_tarea():
    m = R(importe="600.00", inicio="2026-03-01", fin="2029-02-28", clausula=ipc("2027-03-01"))
    terminar_w6(m, "2027-02-15", "2027-02-15")
    assert lee(m, "2027-02-15") == []


def test_l3_15_c1_terminacion_registrada_futura_no_es_representable():
    m = R(importe="600.00", inicio="2026-03-01", fin="2029-02-28", clausula=ipc("2027-03-01"))
    antes = huella_total(m.owner)
    cli = h.cliente(m.owner, reloj=x5.reloj("2027-03-01T10:00:00"), rentas_04a=True)
    b8.rechazo(b8.terminar(cli, m, "2027-03-31"), "FIN_REAL_FUTURO")
    assert huella_total(m.owner) == antes and fin_real(m) is None


@pytest.mark.parametrize("fin,hoy,esperado", [
    ("2027-01-31", "2027-01-05", []),                                              # c2: sin tarea de revision (17e-1, T-L3-A)
    ("2027-02-28", "2027-01-01", [(MAR27, "DOS_MESES")]),                          # c3 (par obligatorio): fin el dia anterior al aniversario
    ("2027-06-30", "2027-01-01", [(MAR27, "DOS_MESES")]),                          # e: fin previsto posterior
], ids=["c2_fin_31_01_sin_tarea", "c3_fin_28_02_dos_meses", "e_fin_30_06_dos_meses"])
def test_l3_15_c2_c3_d_e_fin_previsto(fin, hoy, esperado):
    m = R(importe="600.00", inicio="2026-03-01", fin=fin, clausula=ipc("2027-03-01"))
    assert fin_real(m) is None
    assert av(lee(m, hoy)) == esperado


def test_l3_15_d_literal_fin_previsto_01_03_no_es_representable():
    pytest.skip("L3-15 d literal (fin previsto = 01-03-2027): W1 lo rechaza con 422 FIN_PREVISTO_NO_ADMITIDO (R-06b: solo fin de mes "
                "o dia 15), el fixture no se fabrica (R-T4B-02). Tarjeta T-P2-02; ver la variante representable `d_prima`.")


def test_l3_15_d_prima_fin_previsto_igual_al_aniversario_dia_15_un_mes():
    """Variante representable de d: aniversario 15-03-2027 y ultimo dia 15-03-2027 (el aniversario cae dentro, E2 R-06)."""
    m = R(importe="600.00", inicio="2026-03-01", fin="2027-03-15", clausula=ipc("2027-03-15"))
    assert av(lee(m, "2027-02-15")) == [(F(2027, 3, 15), "UN_MES")]


def test_l3_15_f_revision_anticipada_admitida_antes_y_despues_de_w8():
    m = R(importe="600.00", inicio="2026-03-01", fin="2029-02-28", clausula=ipc("2027-03-01"))
    assert av(lee(m, "2027-02-01")) == [(MAR27, "UN_MES")]
    r = m.aplicar("2027-02-01T10:00:00", aniversario=MAR27, fecha_aviso_inquilino=F(2027, 2, 1), indice_porcentaje=D("2.5"))
    assert r.decision == "APLICADA" and r.rige_desde_contractual == MAR27          # O-REN-22: rige_desde = 01-03-2027
    assert lee(m, "2027-02-01") == []


# ================================================================== L3-16 · clausula, tope y grupo segun la fecha
LECTURAS = (("2027-01-01", "DOS_MESES"), ("2027-02-01", "UN_MES"), ("2027-03-01", "VENCIDA"))


def test_l3_16_comun_sin_cambios_dos_meses_un_mes_vencida():
    v, g, _ = saav()
    for hoy, aviso in LECTURAS:
        assert av(lee(v, hoy)) == [(MAR27, aviso)] and av(lee(g, hoy)) == [(MAR27, aviso)]


def test_l3_16a_i_la_nueva_version_mantiene_la_revision_control_de_la_variante_ii():
    v, g, _ = saav()
    versiones = nueva_clausula(v, "2027-02-15", ipc("2027-03-01"))
    assert [(x["vigente_desde"], x["vigente_hasta"]) for x in versiones] == [("2026-03-01", "2027-02-14"), ("2027-02-15", None)]
    for hoy, aviso in LECTURAS:
        t = lee(v, hoy)
        assert av(t) == [(MAR27, aviso)] and grupo(t[0]) == sorted([v.kid, g.kid], key=str)


def test_l3_16a_ii_la_nueva_version_suprime_la_revision_sin_tarea_en_las_tres_lecturas():
    v, g, _ = saav()
    versiones = nueva_clausula(v, "2027-02-15", {"tipo": "NINGUNA"})
    assert [(x["tipo_revision"], x["vigente_hasta"]) for x in versiones] == [("IPC", "2027-02-14"), ("NINGUNA", None)]
    for hoy, _aviso in LECTURAS:
        assert lee(v, hoy) == [], f"clausula tomada en hoy={hoy}: la vigente en el aniversario (17e-1, T-L3-B) la suprime"
    # control de coherencia: W8 en el aniversario tampoco admite sin clausula
    es_rechazo(v.aplicar("2027-03-01T10:00:00", aniversario=MAR27, fecha_aviso_inquilino=F(2027, 2, 1),
                         indice_porcentaje=D("2.5")), "REVISION_SIN_CLAUSULA")


def test_l3_16b_el_tope_de_la_vivienda_cambia_el_15_02_tarea_y_grupo_identicos():
    v, g, tid = saav()
    h.como_owner(v.owner, "UPDATE gapto.contrato_topes_renta SET vigente_hasta = '2027-02-14' WHERE id = %s", (tid,))
    tope(v, g, maximo="620.00", desde="2027-02-15")
    for hoy, aviso in LECTURAS:
        tv, tg = lee(v, hoy), lee(g, hoy)
        assert av(tv) == [(MAR27, aviso)] and av(tg) == [(MAR27, aviso)]
        assert grupo(tv[0]) == grupo(tg[0]) == sorted([v.kid, g.kid], key=str)


def test_l3_16c_el_garaje_se_incorpora_al_grupo_el_15_02_una_tarea_con_el_grupo_del_aniversario():
    v = R(importe="600.00", inicio="2026-03-01", fin="2029-02-28", habitacion=1, clausula=ipc("2027-03-01"))
    g = v.otro(importe="50.00", inicio="2026-03-01", fin="2029-02-28", habitacion=2, clausula=ipc("2027-03-01"))
    tope(v, g, desde="2027-02-15")                                                 # el tope (y el grupo) rige desde el 15-02
    esperado = sorted([v.kid, g.kid], key=str)
    for hoy, aviso in LECTURAS:
        tv, tg = lee(v, hoy), lee(g, hoy)
        assert av(tv) == [(MAR27, aviso)] and av(tg) == [(MAR27, aviso)], hoy      # una sola tarea desde cada contrato
        assert grupo(tv[0]) == esperado and grupo(tg[0]) == esperado               # grupo vigente en el aniversario, no en hoy
