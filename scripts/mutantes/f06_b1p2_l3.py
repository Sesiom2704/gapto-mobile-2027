#!/usr/bin/env python3
# ============================================================
# GAPTO MOBILE 2027
# Fichero: f06_b1p2_l3.py
# Ruta: scripts/mutantes/f06_b1p2_l3.py
# Descripcion: F06-51 · B1-P2 · arnes B1 NUEVO de mutantes de la bateria L3 (tests/api/test_470; T-E3B-03 a). Reutiliza SIN
#   modificarlo el motor de `f06_0912l_a1.py` (journal durable FUERA del repo, restauracion verificada por SHA-256,
#   preflight con control sin mutacion, base loopback) y solo sustituye el catalogo y el journal. Cada mutante es una
#   sustitucion de texto EXACTO sobre `backend/app/alquileres/revision.py` (el texto viejo aparece UNA vez o es INVALIDO).
#   Los tres casos que discriminan el codigo ACTUAL de L3 (b1, c2, L3-16a (ii); E3) NO entran en el control: estan en rojo
#   por diseno y su tratamiento es N1. Los mutantes de esas lineas se fijaran sobre la version corregida (E3b §3).
# Requisitos: GAPTO_TEST_DATABASE_URL (postgresql://, loopback) a una base desechable con la cadena hasta 0357; --salida fuera
#   del repositorio.
# Uso: python -X utf8 scripts/mutantes/f06_b1p2_l3.py --salida C:/DEV/evidencia_1217k/b1p2_<ts>/mutantes_l3 [--solo M-...]
# Version: 0.1.0 (F06-51 B1-P2; contrato B1 v0.5 §5.3; decision 17j-1)
# Version: 0.2.0 (F06 1217r2 INTEG2; 17r-2): mutantes fijados sobre la L3 corregida (T-L3-A, T-L3-B): fin real, fin previsto y clausula en el aniversario.
# ============================================================
from __future__ import annotations

import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import f06_0912l_a1 as base  # noqa: E402

REV = "backend/app/alquileres/revision.py"
T = "tests/api/test_470_f06_b1p2_l3_bateria.py::"
T373 = "tests/api/test_373_f06_04b_revision_renta.py::"
M = base.Mutante

CATALOGO = (
    M("M-L3-ESCRIBE", "L3 escribe al leer (A-2, L3-13)", REV,
      "        salida.append({\"aniversario\": a, \"aviso\": aviso, \"contratos\": grupo, \"tipo\": cl_a[\"tipo\"]})\n    return salida\n",
      "        salida.append({\"aniversario\": a, \"aviso\": aviso, \"contratos\": grupo, \"tipo\": cl_a[\"tipo\"]})\n"
      "    with sesion.conexion.cursor() as _cur:\n"
      "        _cur.execute(\"UPDATE gapto.previsiones SET row_version = row_version + 1\")\n    return salida\n",
      (T + "test_l3_13_relectura_repetida_no_escribe_hechos_movimientos_ni_avisos",)),
    M("M-L3-IGNORA-FIN-REAL", "L3 ignora el fin real al enumerar aniversarios (b2, L3-10)", REV,
      "        if fin_real is not None and fin_real < a:",
      "        if False:",
      (T + "test_l3_15_b2_ultimo_dia_hoy_con_aniversario_posterior_sin_tarea",)),
    M("M-L3-FIN-REAL-OCULTA-TODO", "cualquier fecha_fin_real oculta la tarea (b1, hipotesis §5.2 l.760)", REV,
      "    if c is None or not _vigente_en_aniversario(c, hoy):\n        return []\n",
      "    if c is None or not _vigente_en_aniversario(c, hoy) or c[\"fecha_fin_real\"] is not None:\n        return []\n",
      (T + "test_l3_15_b1_ultimo_dia_hoy_con_aniversario_vencido_tarea_vencida",)),
    M("M-L3-IGNORA-FIN-PREVISTO", "L3 ignora el fin previsto (c2, T-L3-A)", REV,
      "        if fin_previsto is not None and fin_previsto < a - dt.timedelta(days=1):",
      "        if False:",
      (T + "test_l3_15_c2_c3_d_e_fin_previsto[c2_fin_31_01_sin_tarea]",)),
    M("M-L3-FIN-PREVISTO-VS-ANIVERSARIO", "compara el ultimo dia con el aniversario (c3, O-REN-18)", REV,
      "fin_previsto < a - dt.timedelta(days=1):", "fin_previsto < a:",
      (T + "test_l3_15_c2_c3_d_e_fin_previsto[c3_fin_28_02_dos_meses]",)),
    M("M-L3-CLAUSULA-EN-HOY", "la clausula se toma en hoy y no en el aniversario (16a ii, T-L3-B)", REV,
      "        cl_a = _clausula(sesion, contrato_id, a) ",
      "        cl_a = cl  ",
      (T + "test_l3_16a_ii_la_nueva_version_suprime_la_revision_sin_tarea_en_las_tres_lecturas",)),
    M("M-L3-VENTANA-UN-MES", "la ventana abre a -1 mes y no a -2 (L3-03)", REV,
      "        if mas_meses(a, -2) > hoy:\n            continue",
      "        if mas_meses(a, -1) > hoy:\n            continue",
      (T + "test_l3_03_y_l3_05_ventana_31_01_dos_meses_y_01_03_vencida",)),
    M("M-L3-VENTANA-DIAS", "la ventana abre a 61 dias y no a -2 meses de calendario (L3-14)", REV,
      "        if mas_meses(a, -2) > hoy:\n            continue",
      "        if (a - dt.timedelta(days=61)) > hoy:\n            continue",
      (T + "test_l3_14_aniversario_31_con_meses_cortos", T + "test_l3_14_aniversario_29_02_bisiesto_y_su_siguiente_28_02")),
    M("M-L3-VENCIDA-TARDE", "VENCIDA desde el dia siguiente al aniversario (L3-05)", REV,
      "(\"UN_MES\" if hoy < a else \"VENCIDA\")", "(\"UN_MES\" if hoy <= a else \"VENCIDA\")",
      (T + "test_l3_03_y_l3_05_ventana_31_01_dos_meses_y_01_03_vencida",)),
    M("M-L3-UN-MES-TARDE", "UN_MES desde el dia siguiente a -1 mes (L3-04/L3-16 comun)", REV,
      "aviso = \"DOS_MESES\" if hoy < mas_meses(a, -1) else", "aviso = \"DOS_MESES\" if hoy <= mas_meses(a, -1) else",
      (T + "test_l3_16_comun_sin_cambios_dos_meses_un_mes_vencida", T373 + "test_o_ren_21_tarea_a_dos_y_a_un_mes_y_una_sola_para_el_grupo")),
    M("M-L3-FILA-NO-OCULTA", "la fila de revision no oculta la tarea (L3-06, f)", REV,
      "                      (contrato_id, a)) is not None:\n            continue",
      "                      (contrato_id, a)) is not None:\n            pass",
      (T + "test_l3_06_w8_aplicada_la_tarea_desaparece_en_el_grupo",
       T + "test_l3_15_f_revision_anticipada_admitida_antes_y_despues_de_w8")),
    M("M-L3-SOLO-PRIMER-ANIVERSARIO", "una resolucion oculta los aniversarios siguientes (L3-07)", REV,
      "    for a in aniversarios(cl, c[\"fecha_inicio\"], horizonte):",
      "    for a in aniversarios(cl, c[\"fecha_inicio\"], horizonte)[:1]:",
      (T + "test_l3_07_otro_aniversario_no_queda_oculto_por_una_resolucion_anterior",)),
    M("M-L3-GRUPO-EN-HOY", "el grupo se toma en hoy y no en el aniversario (L3-16c)", REV,
      "        topes = _topes(sesion, contrato_id, a)\n        grupo = ",
      "        topes = _topes(sesion, contrato_id, hoy)\n        grupo = ",
      (T + "test_l3_16c_el_garaje_se_incorpora_al_grupo_el_15_02_una_tarea_con_el_grupo_del_aniversario",)),
    M("M-L3-ZONA-UTC", "hoy es la fecha UTC del reloj y no la del owner (L3-12)", REV,
      "    hoy = hoy_owner(sesion, reloj)\n    c = repo_con.contrato(sesion, contrato_id)\n    if c is None or not _vigente",
      "    hoy = reloj().date()\n    c = repo_con.contrato(sesion, contrato_id)\n    if c is None or not _vigente",
      (T + "test_l3_12_hoy_del_owner_y_no_la_fecha_utc_del_servidor",)),
    M("M-L3-NINGUNA-CUENTA", "una clausula NINGUNA genera tareas (L3-10)", REV,
      "    cl = _clausula(sesion, contrato_id, hoy)\n"
      "    if cl is None or cl[\"tipo\"] == \"NINGUNA\":\n"
      "        cl = _clausula(sesion, contrato_id, horizonte)\n"
      "    if cl is None or cl[\"tipo\"] == \"NINGUNA\":\n"
      "        return []\n"
      "    fin_real, fin_previsto = c[\"fecha_fin_real\"], c[\"fecha_fin_prevista\"]\n"
      "    salida = []\n"
      "    for a in aniversarios(cl, c[\"fecha_inicio\"], horizonte):\n"
      "        if mas_meses(a, -2) > hoy:\n"
      "            continue\n"
      "        if fin_real is not None and fin_real < a:                       # la renta termina antes del aniversario (a1, b2)\n"
      "            continue\n"
      "        if fin_previsto is not None and fin_previsto < a - dt.timedelta(days=1):\n"
      "            continue                                                    # 17e-1 (T-L3-A, c2): la cubre la tarea de fin (E2)\n"
      "        cl_a = _clausula(sesion, contrato_id, a)                        # 17e-1 (T-L3-B): la clausula vigente EN el aniversario\n"
      "        if cl_a is None or cl_a[\"tipo\"] == \"NINGUNA\":\n"
      "            continue\n",
      "    cl = _clausula(sesion, contrato_id, hoy)\n"
      "    if cl is None:\n"
      "        cl = _clausula(sesion, contrato_id, horizonte)\n"
      "    if cl is None:\n"
      "        return []\n"
      "    fin_real, fin_previsto = c[\"fecha_fin_real\"], c[\"fecha_fin_prevista\"]\n"
      "    salida = []\n"
      "    for a in aniversarios(cl, c[\"fecha_inicio\"], horizonte):\n"
      "        if mas_meses(a, -2) > hoy:\n"
      "            continue\n"
      "        if fin_real is not None and fin_real < a:                       # la renta termina antes del aniversario (a1, b2)\n"
      "            continue\n"
      "        if fin_previsto is not None and fin_previsto < a - dt.timedelta(days=1):\n"
      "            continue                                                    # 17e-1 (T-L3-A, c2): la cubre la tarea de fin (E2)\n"
      "        cl_a = _clausula(sesion, contrato_id, a)                        # 17e-1 (T-L3-B): la clausula vigente EN el aniversario\n"
      "        if cl_a is None:\n"
      "            continue\n",
      (T + "test_l3_10_contrato_no_revisable_y_extinguido_sin_tarea",)),
)

if __name__ == "__main__":
    base.CATALOGO = CATALOGO
    base.JOURNAL = pathlib.Path("C:/DEV/evidencia_1217k/_journal_mutantes_b1p2_l3.json")
    base.JOURNAL.parent.mkdir(parents=True, exist_ok=True)
    sys.exit(base.main())
