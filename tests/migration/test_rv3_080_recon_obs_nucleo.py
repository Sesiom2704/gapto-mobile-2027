# ============================================================
# GAPTO MOBILE 2027
# Fichero: test_rv3_080_recon_obs_nucleo.py
# Ruta: tests/migration/test_rv3_080_recon_obs_nucleo.py
# Descripcion: RV3-BIS / RV3-D007 (decision 17az, T-O3-04; 1220 RECON [SIN-ID]). Corpus SINTETICO sin PII ni base de datos.
#              Nucleo puro rv3bis_recon_obs.py: modos CONTADOR (opcion b), ESPERADAS (T-O3-04-A), GEMELA (T-O3-04-B), OMISION
#              (fecha de omision respetada), INGRESO y TRANSFERENCIA (T-O3-04-C); motivos de no reconstruccion; tope inferior;
#              recorte de fin de mes; ancla sin deriva; fallo cerrado ante periodicidad o modo desconocidos.
# Version: 0.1.0  -- F06 1220 RECON (decision 17az).
# ============================================================
from __future__ import annotations

import importlib.util
from datetime import date
from pathlib import Path

import pytest

_s = importlib.util.spec_from_file_location("rv3bis_recon_obs_t080", Path(__file__).resolve().parents[2] / "scripts" /
                                            "migration_v3" / "rv3bis_recon_obs.py")
R = importlib.util.module_from_spec(_s)
import sys  # noqa: E402
sys.modules["rv3bis_recon_obs_t080"] = R
_s.loader.exec_module(R)
D = date
CORTE = "2026-12-08"


def _fechas(d):
    return [f.isoformat() for f in d.fechas]


# ------------------------------------------------------------------ CONTADOR (opcion b)
def test_contador_proyecta_tantas_fechas_como_cobros_sin_rellenar_hasta_las_esperadas():
    d = R.decidir_obs(R.CONTADOR, "MENSUAL", "2026-01-01", "2026-12-02", 3, CORTE)
    assert d.estado == R.RECONSTRUIR and _fechas(d) == ["2026-12-02", "2026-11-02", "2026-10-02"]
    assert d.esperadas == 12 and d.objetivo == 3 and d.descartadas_anteriores_al_inicio == 0


def test_contador_con_exceso_se_corta_en_el_inicio_y_registra_lo_descartado():
    d = R.decidir_obs(R.INGRESO, "MENSUAL", "2022-01-01", "2026-11-30", 66, CORTE)
    assert len(d.fechas) == 59 and d.descartadas_anteriores_al_inicio == 7 and d.fechas[-1] >= D(2022, 1, 1)
    assert d.recortes_fin_de_mes == 5  # ancla 30: febreros recortados a 28 (2022..2026 = 5 febreros)


def test_contador_un_cobro_anual_es_solo_la_ultima_fecha():
    d = R.decidir_obs(R.CONTADOR, "ANUAL", "2025-07-12", "2025-07-12", 1, CORTE)
    assert _fechas(d) == ["2025-07-12"]


def test_la_ocurrencia_se_calcula_desde_el_ancla_sin_deriva():
    d = R.decidir_obs(R.CONTADOR, "MENSUAL", "2026-01-01", "2026-05-31", 4, CORTE)
    assert _fechas(d) == ["2026-05-31", "2026-04-30", "2026-03-31", "2026-02-28"] and d.recortes_fin_de_mes == 2


# ------------------------------------------------------------------ ESPERADAS (T-O3-04-A)
def test_esperadas_rellena_hasta_el_numero_de_cobros_que_debieron_darse():
    d = R.decidir_obs(R.ESPERADAS, "MENSUAL", "2024-01-01", "2025-10-02", 1, CORTE)
    assert len(d.fechas) == 22 == d.objetivo == d.esperadas
    assert _fechas(d)[0] == "2025-10-02" and _fechas(d)[-1] == "2024-01-02"


def test_esperadas_no_exige_contador_valido():
    d = R.decidir_obs(R.ESPERADAS, "MENSUAL", "2025-04-01", "2025-12-03", None, CORTE)
    assert d.estado == R.RECONSTRUIR and len(d.fechas) == 9 and _fechas(d)[-1] == "2025-04-03"


def test_esperadas_semestral_y_anual():
    assert len(R.decidir_obs(R.ESPERADAS, "SEMESTRAL", "2024-01-01", "2026-07-01", 1, CORTE).fechas) == 6
    assert len(R.decidir_obs(R.ESPERADAS, "ANUAL", "2023-03-01", "2026-03-01", 1, CORTE).fechas) == 4


# ------------------------------------------------------------------ GEMELA (T-O3-04-B)
def test_meses_de_propiedad_son_meses_de_calendario_ambos_inclusive():
    assert R.meses_de_propiedad("2024-08-30", CORTE) == 29 and R.meses_de_propiedad("2026-12-01", CORTE) == 1
    assert R.meses_de_propiedad("2027-01-01", CORTE) == 0


def test_gemela_suma_de_cuotas_igual_a_los_meses_de_propiedad_y_corte_donde_aparece_la_segunda():
    d = R.decidir_obs(R.GEMELA, "MENSUAL", "2024-08-01", "2026-09-01", 24, CORTE, gemela_cuotas=3,
                      gemela_inicio="2026-10-01", adquisicion="2024-08-30")
    assert len(d.fechas) == 26 == d.objetivo and d.fechas[0] == D(2026, 9, 1) and d.fechas[-1] == D(2024, 8, 1)
    assert len(d.fechas) + 3 == R.meses_de_propiedad("2024-08-30", CORTE)


def test_gemela_corta_si_la_ultima_fecha_ya_esta_dentro_de_la_segunda():
    d = R.decidir_obs(R.GEMELA, "MENSUAL", "2024-08-01", "2026-11-01", 24, CORTE, gemela_cuotas=3,
                      gemela_inicio="2026-10-01", adquisicion="2024-08-30")
    assert d.fechas[0] == D(2026, 9, 1) and all(f < D(2026, 10, 1) for f in d.fechas)


def test_gemela_sin_datos_o_que_excede_los_meses_no_se_reconstruye():
    d = R.decidir_obs(R.GEMELA, "MENSUAL", "2024-08-01", "2026-09-01", 24, CORTE, gemela_cuotas=None,
                      gemela_inicio="2026-10-01", adquisicion="2024-08-30")
    assert d.estado == R.NO_RECONSTRUIR and d.motivos == [R.M_GEMELA_INCOMPLETA]
    d = R.decidir_obs(R.GEMELA, "MENSUAL", "2024-08-01", "2026-09-01", 24, CORTE, gemela_cuotas=40,
                      gemela_inicio="2026-10-01", adquisicion="2024-08-30")
    assert d.estado == R.NO_RECONSTRUIR and d.motivos == [R.M_GEMELA_EXCEDE]


def test_gemela_con_tope_inferior_en_el_inicio_registra_lo_que_falta():
    d = R.decidir_obs(R.GEMELA, "MENSUAL", "2025-01-01", "2026-09-01", 1, CORTE, gemela_cuotas=3,
                      gemela_inicio="2026-10-01", adquisicion="2024-08-30")
    assert len(d.fechas) == 21 and d.objetivo == 26 and d.descartadas_anteriores_al_inicio == 5


# ------------------------------------------------------------------ OMISION
def test_omision_conocida_salta_la_ocurrencia_de_su_mes_y_no_cuenta_como_cobro():
    d = R.decidir_obs(R.OMISION, "MENSUAL", "2026-01-26", "2026-11-03", 7, CORTE, omisiones=["2026-10-30T17:08:52+00:00"])
    assert _fechas(d) == ["2026-11-03", "2026-09-03", "2026-08-03", "2026-07-03", "2026-06-03", "2026-05-03", "2026-04-03"]
    assert d.saltadas_por_omision == 1 and d.omisiones_sin_efecto == 0


def test_omision_posterior_a_la_ultima_fecha_no_cambia_nada():
    d = R.decidir_obs(R.OMISION, "MENSUAL", "2026-03-13", "2026-07-16", 5, CORTE, omisiones=["2026-08-18"])
    assert _fechas(d) == ["2026-07-16", "2026-06-16", "2026-05-16", "2026-04-16", "2026-03-16"]
    assert d.saltadas_por_omision == 0 and d.omisiones_sin_efecto == 1


def test_omision_en_el_mes_de_la_ultima_fecha_cobrada_nunca_la_salta():
    d = R.decidir_obs(R.OMISION, "MENSUAL", "2026-05-05", "2026-09-08", 5, CORTE, omisiones=["2026-09-27"])
    assert d.fechas[0] == D(2026, 9, 8) and len(d.fechas) == 5 and d.saltadas_por_omision == 0 and d.omisiones_sin_efecto == 1


def test_omision_anual_en_otro_mes_que_la_serie_no_salta_nada():
    d = R.decidir_obs(R.OMISION, "ANUAL", "2025-08-27", "2026-09-28", 2, CORTE, omisiones=["2026-08-22"])
    assert _fechas(d) == ["2026-09-28", "2025-09-28"] and d.saltadas_por_omision == 0 and d.omisiones_sin_efecto == 1


def test_omision_varias_fechas_saltan_varias_ocurrencias():
    d = R.decidir_obs(R.OMISION, "MENSUAL", "2026-01-01", "2026-10-10", 4, CORTE, omisiones=["2026-08-01", "2026-07-20"])
    assert _fechas(d) == ["2026-10-10", "2026-09-10", "2026-06-10", "2026-05-10"] and d.saltadas_por_omision == 2


def test_omision_sin_fechas_equivale_al_contador():
    a = R.decidir_obs(R.OMISION, "MENSUAL", "2026-01-01", "2026-10-10", 4, CORTE)
    b = R.decidir_obs(R.CONTADOR, "MENSUAL", "2026-01-01", "2026-10-10", 4, CORTE)
    assert a.fechas == b.fechas


def test_omision_con_pocas_ocurrencias_disponibles_registra_el_defecto():
    d = R.decidir_obs(R.OMISION, "MENSUAL", "2026-08-01", "2026-10-10", 3, CORTE, omisiones=["2026-09-02"])
    assert _fechas(d) == ["2026-10-10", "2026-08-10"] and d.descartadas_anteriores_al_inicio == 1


# ------------------------------------------------------------------ TRANSFERENCIA
def test_transferencia_con_cuentas_proyecta_el_contador():
    d = R.decidir_obs(R.TRANSFERENCIA, "MENSUAL", "2026-05-01", "2026-12-03", 8, CORTE, cuentas_ok=True)
    assert len(d.fechas) == 8 and _fechas(d)[-1] == "2026-05-03"


def test_transferencia_sin_cuentas_no_se_reconstruye():
    d = R.decidir_obs(R.TRANSFERENCIA, "MENSUAL", "2026-05-01", "2026-12-03", 8, CORTE, cuentas_ok=False)
    assert d.estado == R.NO_RECONSTRUIR and d.motivos == [R.M_SIN_CUENTAS] and d.fechas == []


# ------------------------------------------------------------------ motivos y fallos cerrados
@pytest.mark.parametrize("kw,motivo", [
    (dict(ultima=None), R.M_SIN_ULTIMA),
    (dict(ultima="2026-12-09"), R.M_POSTERIOR_CORTE),
    (dict(inicio="2026-12-01", ultima="2026-11-02"), R.M_INICIO_POSTERIOR),
    (dict(contador=None), R.M_SIN_CONTADOR),
    (dict(contador=0), R.M_SIN_CONTADOR),
    (dict(contador=2.5), R.M_SIN_CONTADOR),
    (dict(inicio=None), R.M_SIN_INICIO),
])
def test_motivos_de_no_reconstruccion(kw, motivo):
    a = dict(inicio="2026-01-01", ultima="2026-11-02", contador=3)
    a.update(kw)
    d = R.decidir_obs(R.CONTADOR, "MENSUAL", a["inicio"], a["ultima"], a["contador"], CORTE)
    assert d.estado == R.NO_RECONSTRUIR and motivo in d.motivos and d.fechas == []


def test_la_ultima_fecha_puede_coincidir_con_el_corte():
    d = R.decidir_obs(R.CONTADOR, "MENSUAL", "2026-01-01", CORTE, 2, CORTE)
    assert d.estado == R.RECONSTRUIR and d.fechas[0] == D(2026, 12, 8)


def test_periodicidad_o_modo_desconocidos_abortan():
    with pytest.raises(R.O3.ErrorO3) as e:
        R.decidir_obs(R.CONTADOR, "TRIMESTRAL", "2026-01-01", "2026-11-02", 3, CORTE)
    assert e.value.codigo == "S4_O3_PERIODICIDAD_NO_SOPORTADA"
    with pytest.raises(R.ErrorRecon) as e:
        R.decidir_obs("OTRO", "MENSUAL", "2026-01-01", "2026-11-02", 3, CORTE)
    assert e.value.codigo == "S4_RECON_MODO_DESCONOCIDO"


def test_ninguna_fecha_supera_la_ultima_ni_precede_al_inicio():
    for modo in (R.CONTADOR, R.ESPERADAS, R.OMISION, R.INGRESO):
        d = R.decidir_obs(modo, "MENSUAL", "2025-03-15", "2026-11-30", 40, CORTE, omisiones=["2026-05-01"])
        assert d.fechas and max(d.fechas) == D(2026, 11, 30) and min(d.fechas) >= D(2025, 3, 15)
        assert d.fechas == sorted(d.fechas, reverse=True)


def test_la_marca_es_propia_y_distinta_de_o3_y_de_rentas():
    assert R.CODIGO_TRANSFORMACION == "RV3BIS_P5.17AZ-RECON_OBS" and R.ETIQUETA == "Reconstruido V3"
    assert R.CODIGO_TRANSFORMACION != R.O3.CODIGO_TRANSFORMACION and not R.CODIGO_TRANSFORMACION.startswith(R.O3.CODIGO_TRANSFORMACION)


def test_omision_solo_salta_el_mes_y_el_anio_exactos():
    d = R.decidir_obs(R.OMISION, "MENSUAL", "2025-01-01", "2026-11-03", 22, CORTE, omisiones=["2025-10-15"])
    f = _fechas(d)
    assert "2026-10-03" in f and "2025-10-03" not in f and d.saltadas_por_omision == 1 and len(f) == 22
