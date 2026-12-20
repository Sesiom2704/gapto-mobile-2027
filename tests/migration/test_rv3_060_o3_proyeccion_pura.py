# ============================================================
# GAPTO MOBILE 2027
# Fichero: test_rv3_060_o3_proyeccion_pura.py
# Ruta: tests/migration/test_rv3_060_o3_proyeccion_pura.py
# Descripcion: RV3-BIS / RV3-D007 (17ag, O3), mandato RECURRENTES_O3 F3 [F06-93]. Corpus SINTETICO sin PII y SIN base de
#              datos: nucleo puro rv3bis_recurrentes_o3.py (proyeccion de calendario y clasificacion de reglas).
#              Cubre: caso de la decision (ultimo 2026-12-02, 8 cobros, mensual); contador 1; contador mayor que lo
#              que cabe (tope inferior con registro del exceso); anual y semestral; dia 29, 30 y 31 con recorte en
#              febrero y meses de 30 dias sin deriva; ultima fecha posterior al corte; sin ultima fecha, sin contador y
#              contador 0; omisiones; inicio posterior a la ultima fecha; periodicidad nueva (fail cerrado);
#              determinismo y ausencia de efectos de entorno.
# Version: 0.1.0  -- F06 1220 O3 F3 (RV3-D007; mandato RECURRENTES_O3).
# ============================================================
from __future__ import annotations

import importlib.util
import sys
from datetime import date
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location("rv3bis_recurrentes_o3_t060",
                                               RAIZ / "scripts" / "migration_v3" / "rv3bis_recurrentes_o3.py")
O3 = importlib.util.module_from_spec(_spec)
sys.modules["rv3bis_recurrentes_o3_t060"] = O3  # @dataclass lo exige
_spec.loader.exec_module(O3)
CORTE = "2026-12-08"


def _dec(per, ini, ult, cont, omi=0, corte=CORTE):
    return O3.decidir(per, ini, ult, cont, omi, corte)


def _f(d):
    return [x.isoformat() for x in d.fechas]


# ------------------------------------------------------------------ proyeccion
def test_caso_de_la_decision_ultimo_1202_y_8_cobros_mensual():
    d = _dec("MENSUAL", "2026-05-01", "2026-12-02", 8)
    assert d.estado == O3.RECONSTRUIR and d.descartadas_anteriores_al_inicio == 0
    assert _f(d) == ["2026-12-02", "2026-11-02", "2026-10-02", "2026-09-02", "2026-08-02", "2026-07-02",
                     "2026-06-02", "2026-05-02"]


def test_contador_1_genera_solo_la_ultima_fecha_real():
    d = _dec("MENSUAL", "2026-12-01", "2026-12-02", 1)
    assert d.estado == O3.RECONSTRUIR and _f(d) == ["2026-12-02"]


def test_la_ocurrencia_k_se_calcula_desde_el_ancla_y_no_desde_la_anterior():
    # 31 -> feb 28 -> mar 31: con encadenado seria 31 -> 28 -> 28 (deriva)
    d = _dec("MENSUAL", "2026-01-01", "2026-04-30", 4)
    assert _f(d) == ["2026-04-30", "2026-03-30", "2026-02-28", "2026-01-30"]
    d = _dec("MENSUAL", "2026-01-01", "2026-03-31", 3)
    assert _f(d) == ["2026-03-31", "2026-02-28", "2026-01-31"]


@pytest.mark.parametrize("dia", [29, 30, 31])
def test_dia_29_30_31_se_recorta_al_ultimo_dia_del_mes_sin_deriva(dia):
    ult = date(2026, 10, dia)
    d = _dec("MENSUAL", "2025-10-01", ult.isoformat(), 13)
    fechas = d.fechas
    assert d.estado == O3.RECONSTRUIR and len(fechas) == 13
    for k, f in enumerate(fechas):
        mes_destino = O3.desplazar_meses(ult, -k)
        assert f == mes_destino and f.day == min(dia, O3.calendar.monthrange(f.year, f.month)[1])
    assert date(2026, 2, 28) in fechas  # 2026 no es bisiesto
    assert d.recortes_fin_de_mes == sum(1 for f in fechas if f.day != dia) and d.recortes_fin_de_mes > 0


def test_febrero_bisiesto_conserva_el_29():
    d = _dec("MENSUAL", "2024-01-01", "2024-03-29", 3)
    assert _f(d) == ["2024-03-29", "2024-02-29", "2024-01-29"]


def test_dia_ordinal_30_en_meses_de_30_dias_no_se_recorta():
    d = _dec("MENSUAL", "2026-05-01", "2026-09-30", 5)
    assert _f(d) == ["2026-09-30", "2026-08-30", "2026-07-30", "2026-06-30", "2026-05-30"] and d.recortes_fin_de_mes == 0


def test_anual_proyecta_de_ano_en_ano_y_recorta_el_29_de_febrero():
    d = _dec("ANUAL", "2023-01-01", "2026-03-15", 4)
    assert _f(d) == ["2026-03-15", "2025-03-15", "2024-03-15", "2023-03-15"]
    d = _dec("ANUAL", "2023-01-01", "2024-02-29", 2)
    assert _f(d) == ["2024-02-29", "2023-02-28"]


def test_semestral_con_contador_que_cuadra_y_con_uno_solo():
    d = _dec("SEMESTRAL", "2026-01-01", "2026-12-05", 2)
    assert d.estado == O3.RECONSTRUIR and _f(d) == ["2026-12-05", "2026-06-05"]
    d = _dec("SEMESTRAL", "2026-10-01", "2026-12-05", 1)
    assert _f(d) == ["2026-12-05"]


# ------------------------------------------------------------------ tope inferior y superior
def test_contador_mayor_que_lo_que_cabe_se_corta_en_el_inicio_y_registra_el_exceso():
    d = _dec("MENSUAL", "2026-10-01", "2026-12-02", 8)
    assert d.estado == O3.RECONSTRUIR and _f(d) == ["2026-12-02", "2026-11-02", "2026-10-02"]
    assert d.descartadas_anteriores_al_inicio == 5 and d.contador == 8 and d.esperadas == 3


def test_nunca_se_genera_una_ocurrencia_anterior_al_inicio_aunque_el_mes_sea_el_mismo():
    # inicio el 15 y ultima el 10: el mes de inicio cuenta para el criterio del estudio (mes a mes), pero la
    # ocurrencia del dia 10 del mes de inicio seria anterior al inicio y no se genera
    d = _dec("MENSUAL", "2026-09-15", "2026-11-10", 3)
    assert d.estado == O3.RECONSTRUIR and _f(d) == ["2026-11-10", "2026-10-10"]
    assert d.descartadas_anteriores_al_inicio == 1 and all(f >= date(2026, 9, 15) for f in d.fechas)


def test_la_ocurrencia_del_dia_exacto_de_inicio_se_genera_pero_no_la_anterior():
    d = _dec("MENSUAL", "2026-10-02", "2026-12-02", 3)
    assert _f(d) == ["2026-12-02", "2026-11-02", "2026-10-02"] and d.descartadas_anteriores_al_inicio == 0
    d = _dec("MENSUAL", "2026-12-02", "2026-12-02", 1)
    assert _f(d) == ["2026-12-02"]


def test_el_ultimo_dia_puede_coincidir_con_el_corte_y_ninguna_supera_el_corte():
    d = _dec("MENSUAL", "2026-10-01", "2026-12-08", 3)
    assert d.estado == O3.RECONSTRUIR and max(d.fechas) == date(2026, 12, 8)


def test_ultima_fecha_posterior_al_corte_no_se_reconstruye():
    d = _dec("MENSUAL", "2026-10-01", "2026-12-09", 3)
    assert d.estado == O3.NO_RECONSTRUIR and O3.M_POSTERIOR_CORTE in d.motivos and d.fechas == []


# ------------------------------------------------------------------ casos sin datos suficientes
def test_esperadas_semestral_anual_y_mensual():
    assert O3.esperadas(date(2026, 1, 1), date(2026, 12, 1), 6) == 2
    assert O3.esperadas(date(2024, 1, 1), date(2026, 12, 1), 12) == 3
    assert O3.esperadas(date(2026, 1, 15), date(2026, 3, 10), 1) == 3
    assert O3.esperadas(date(2026, 3, 1), date(2026, 1, 1), 1) == 0


def test_sin_ultima_fecha_no_se_reconstruye():
    d = _dec("MENSUAL", "2026-10-01", None, 3)
    assert d.estado == O3.NO_RECONSTRUIR and O3.M_SIN_ULTIMA in d.motivos


@pytest.mark.parametrize("cont", [None, 0, -1, 2.5])
def test_sin_contador_valido_o_contador_cero_no_se_reconstruye(cont):
    d = _dec("MENSUAL", "2026-10-01", "2026-12-02", cont)
    assert d.estado == O3.NO_RECONSTRUIR and O3.M_SIN_CONTADOR in d.motivos


def test_con_omisiones_no_se_reconstruye_y_la_omision_nunca_es_hecho():
    d = _dec("MENSUAL", "2026-10-01", "2026-12-02", 3, omi=2)
    assert d.estado == O3.NO_RECONSTRUIR and d.motivos == [O3.M_OMISIONES] and d.fechas == []


def test_contador_menor_que_lo_esperado_es_ambigua_y_se_lista():
    d = _dec("MENSUAL", "2026-01-01", "2026-12-02", 5)
    assert d.estado == O3.NO_RECONSTRUIR and d.motivos == [O3.M_CONTADOR_MENOR] and d.esperadas == 12 and d.contador == 5


def test_inicio_posterior_a_la_ultima_fecha_no_se_reconstruye():
    d = _dec("MENSUAL", "2026-12-05", "2026-12-02", 1)
    assert d.estado == O3.NO_RECONSTRUIR and O3.M_INICIO_POSTERIOR in d.motivos


def test_los_motivos_se_acumulan_cuando_solapan():
    d = _dec("MENSUAL", "2026-01-01", "2026-12-02", 5, omi=1)
    assert d.motivos == [O3.M_OMISIONES, O3.M_CONTADOR_MENOR]


# ------------------------------------------------------------------ fail cerrado y determinismo
@pytest.mark.parametrize("per", ["TRIMESTRAL", "SEMANAL", "PAGO UNICO", "", None])
def test_periodicidad_no_soportada_aborta(per):
    with pytest.raises(O3.ErrorO3) as e:
        _dec(per, "2026-01-01", "2026-12-02", 3)
    assert e.value.codigo == "S4_O3_PERIODICIDAD_NO_SOPORTADA"


def test_proyeccion_invalida_aborta():
    with pytest.raises(O3.ErrorO3):
        O3.proyectar(date(2026, 12, 2), 0, 3)
    with pytest.raises(O3.ErrorO3):
        O3.proyectar(date(2026, 12, 2), 1, -1)


def test_determinismo_dos_ejecuciones_dan_el_mismo_resultado():
    a = _dec("MENSUAL", "2024-11-01", "2026-10-31", 24).como_dict()
    b = _dec("MENSUAL", "2024-11-01", "2026-10-31", 24).como_dict()
    assert a == b and a["generadas"] == 24


def test_la_marca_de_inferido_es_constante_y_cabe_en_la_columna():
    assert O3.CODIGO_TRANSFORMACION.endswith("17AG-RECONSTRUCCION") and O3.VERSION_TRANSFORMACION == "17ag-O3.1"
    # transformacion_codigo es varchar(160): el peor caso (tabla y rol largos) debe caber
    assert len(f"{O3.CODIGO_TRANSFORMACION}.efecto_atribuciones.gasto.o3.2026-12-02.atribucion."
               "00000000-0000-0000-0000-000000000000") <= 160
    assert O3.ETIQUETA == "Reconstruido V3"


def test_el_modulo_puro_no_depende_de_entorno_ni_ficheros():
    fuente = (RAIZ / "scripts" / "migration_v3" / "rv3bis_recurrentes_o3.py").read_text(encoding="utf-8")
    for prohibido in ("os.environ", "open(", "datetime.now", "date.today", "import os", "import sys", "subprocess"):
        assert prohibido not in fuente, prohibido
