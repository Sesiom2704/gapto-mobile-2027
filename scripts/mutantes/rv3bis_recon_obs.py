#!/usr/bin/env python3
# ============================================================
# GAPTO MOBILE 2027
# Fichero: rv3bis_recon_obs.py
# Ruta: scripts/mutantes/rv3bis_recon_obs.py
# Descripcion: Arnes de mutacion de RECON_OBS (decision 17az, T-O3-04; 1220 RECON [SIN-ID]): nucleo puro rv3bis_recon_obs.py,
#   integracion en rv3bis_p5_transformacion.py (reconstruir_recon_obs), reglas rv3bis_recon_obs_p7_p8.py, el ajuste de
#   rv3bis_o3_p7_p8.py (R27 no cuenta como suyos los hechos RECON) y el gancho de rv3bis_paso_a.py. Mismo mecanismo y garantias
#   que scripts/mutantes/rv3bis_recurrentes_o3.py: cada mutante es un texto exacto (debe aparecer UNA vez) y sus tests
#   DISCRIMINANTES; esta MUERTO solo si cae alguno. JOURNAL fuera del repositorio antes del primer byte mutado, restauracion
#   verificada por SHA-256 y diff del arbol igual al de antes de empezar; un journal anterior en pie restaura, verifica y
#   ABORTA. Tests en serie. Sin datos reales ni base de datos.
# Uso:
#   python -X utf8 -I scripts/mutantes/rv3bis_recon_obs.py [--journal RUTA] [--salida RUTA.json] [N01 P05 ...]
# Version: 0.1.0 -- F06 1220 RECON (decision 17az).
# ============================================================
from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
import time
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
NU = "scripts/migration_v3/rv3bis_recon_obs.py"
P5F = "scripts/migration_v3/rv3bis_p5_transformacion.py"
R78 = "scripts/migration_v3/rv3bis_recon_obs_p7_p8.py"
R3 = "scripts/migration_v3/rv3bis_o3_p7_p8.py"
PA = "scripts/migration_v3/rv3bis_paso_a.py"
T80 = "tests/migration/test_rv3_080_recon_obs_nucleo.py"
T81 = "tests/migration/test_rv3_081_recon_obs_p5.py"
T82 = "tests/migration/test_rv3_082_recon_obs_p7_p8.py"
T83 = "tests/migration/test_rv3_083_recon_obs_gancho_p8_efectivo.py"
JOURNAL = RAIZ.parent / f"{RAIZ.name}_mutantes_rv3bis_recon_obs.journal.json"
A, B, C, D = T80 + "::", T81 + "::", T82 + "::", T83 + "::"

# id: (garantia, descripcion, fichero, [(texto exacto, reemplazo)], tests discriminantes)
MUTANTES = {
    # ---------------------------------------------------------------- nucleo puro
    "N01": ("contador", "el modo CONTADOR toma las esperadas como objetivo (rellena)", NU,
            [("        if modo in (CONTADOR, INGRESO, TRANSFERENCIA):\n            objetivo = cont", "        if modo in (CONTADOR, INGRESO, TRANSFERENCIA):\n            objetivo = esp")],
            [A + "test_contador_proyecta_tantas_fechas_como_cobros_sin_rellenar_hasta_las_esperadas"]),
    "N02": ("esperadas", "el modo ESPERADAS toma el contador como objetivo (no rellena)", NU,
            [("        elif modo == ESPERADAS:\n            objetivo = esp", "        elif modo == ESPERADAS:\n            objetivo = cont")],
            [A + "test_esperadas_rellena_hasta_el_numero_de_cobros_que_debieron_darse"]),
    "N03": ("esperadas", "el modo ESPERADAS exige un contador valido", NU,
            [("    if modo != ESPERADAS and modo != GEMELA and (cont is None or cont <= 0):", "    if (cont is None or cont <= 0):")],
            [A + "test_esperadas_no_exige_contador_valido"]),
    "N04": ("gemela", "los meses de propiedad no cuentan el mes de la compra (sin +1)", NU,
            [("    return O3.meses_entre(a, c) + 1 if c >= a else 0", "    return O3.meses_entre(a, c) if c >= a else 0")],
            [A + "test_meses_de_propiedad_son_meses_de_calendario_ambos_inclusive"]),
    "N05": ("gemela", "la gemela no resta sus cuotas del total de meses", NU,
            [("            objetivo = total - int(gemela_cuotas)", "            objetivo = total")],
            [A + "test_gemela_suma_de_cuotas_igual_a_los_meses_de_propiedad_y_corte_donde_aparece_la_segunda"]),
    "N06": ("gemela", "la serie no se corta donde aparece la segunda", NU,
            [("                cadena = [f for f in serie if f < gi][:objetivo]", "                cadena = [f for f in serie][:objetivo]")],
            [A + "test_gemela_corta_si_la_ultima_fecha_ya_esta_dentro_de_la_segunda"]),
    "N07": ("gemela", "el corte de la gemela es inclusivo (genera la fecha de inicio de la segunda)", NU,
            [("                cadena = [f for f in serie if f < gi][:objetivo]", "                cadena = [f for f in serie if f <= gi][:objetivo]")],
            [A + "test_gemela_corta_si_la_ultima_fecha_ya_esta_dentro_de_la_segunda"]),
    "N08": ("omision", "la ultima fecha cobrada tambien se salta", NU,
            [("                if k > 0 and (f.year, f.month) in meses:", "                if (f.year, f.month) in meses:")],
            [A + "test_omision_en_el_mes_de_la_ultima_fecha_cobrada_nunca_la_salta"]),
    "N09": ("omision", "la omision se compara solo por mes (ignora el anio)", NU,
            [("                if k > 0 and (f.year, f.month) in meses:", "                if k > 0 and f.month in {m for _, m in meses}:")],
            [A + "test_omision_solo_salta_el_mes_y_el_anio_exactos"]),
    "N10": ("omision", "las omisiones sin efecto no se cuentan", NU,
            [("            sin_efecto = sum(1 for m in meses if m not in usados)", "            sin_efecto = 0")],
            [A + "test_omision_posterior_a_la_ultima_fecha_no_cambia_nada"]),
    "N11": ("omision", "la ocurrencia omitida se salta pero cuenta como cobro", NU,
            [("            cadena = elegibles[:objetivo]", "            cadena = serie[:objetivo]")],
            [A + "test_omision_conocida_salta_la_ocurrencia_de_su_mes_y_no_cuenta_como_cobro"]),
    "N12": ("tope inferior", "el exceso no se registra", NU,
            [("(objetivo or 0) - n, recortes,", "0, recortes,")],
            [A + "test_contador_con_exceso_se_corta_en_el_inicio_y_registra_lo_descartado"]),
    "N13": ("transferencia", "la transferencia sin cuentas se reconstruye", NU,
            [("    if modo == TRANSFERENCIA and not cuentas_ok:", "    if False:")],
            [A + "test_transferencia_sin_cuentas_no_se_reconstruye"]),
    "N14": ("corte", "la ultima fecha igual al corte se rechaza", NU,
            [("    elif ult > cor:", "    elif ult >= cor:")],
            [A + "test_la_ultima_fecha_puede_coincidir_con_el_corte"]),
    "N15": ("contador", "el contador cero se admite", NU,
            [("(cont is None or cont <= 0):\n        motivos.append(M_SIN_CONTADOR)", "(cont is None or cont < 0):\n        motivos.append(M_SIN_CONTADOR)")],
            [A + "test_motivos_de_no_reconstruccion"]),
    "N16": ("inicio", "el inicio posterior a la ultima fecha no excluye", NU,
            [("    elif ult is not None and ini > ult:", "    elif False:")],
            [A + "test_motivos_de_no_reconstruccion"]),
    "N17": ("modo", "un modo desconocido no aborta", NU,
            [("    if modo not in MODOS:", "    if False:")],
            [A + "test_periodicidad_o_modo_desconocidos_abortan"]),
    "N18": ("marca", "la marca coincide con la de O3", NU,
            [('CODIGO_TRANSFORMACION = "RV3BIS_P5.17AZ-RECON_OBS"', 'CODIGO_TRANSFORMACION = "RV3BIS_P5.17AG-RECONSTRUCCION"')],
            [A + "test_la_marca_es_propia_y_distinta_de_o3_y_de_rentas"]),
    "N19": ("contador", "un contador no entero se admite", NU,
            [("        if cont is not None and cont != contador:", "        if False:")],
            [A + "test_motivos_de_no_reconstruccion"]),
    "N20": ("recorte", "los recortes de fin de mes no se cuentan", NU,
            [("    recortes = sum(1 for f in cadena if f.day != ult.day)", "    recortes = 0")],
            [A + "test_la_ocurrencia_se_calcula_desde_el_ancla_sin_deriva"]),
    "N21": ("omision", "las fechas de omision se ignoran", NU,
            [("            meses = {(O3.a_fecha(o).year, O3.a_fecha(o).month) for o in omisiones}", "            meses = set()")],
            [A + "test_omision_conocida_salta_la_ocurrencia_de_su_mes_y_no_cuenta_como_cobro"]),
    # ---------------------------------------------------------------- integracion en P5
    "P01": ("marca", "el mapeo del hecho no lleva el codigo 17AZ", P5F,
            [('"transformacion_codigo": f"{RECON_OBS.CODIGO_TRANSFORMACION}.{tabla}.{rol}",', '"transformacion_codigo": f"RV3_P5.{tabla}.{rol}",')],
            [B + "test_marca_17az_en_el_100_por_100_de_hechos_e_hijos_distinta_de_o3"]),
    "P02": ("marca", "el mapeo lleva la version del P5 y no la de la marca", P5F,
            [('"transformacion_version": RECON_OBS.VERSION_TRANSFORMACION,', '"transformacion_version": VERSION,')],
            [B + "test_marca_17az_en_el_100_por_100_de_hechos_e_hijos_distinta_de_o3"]),
    "P03": ("importe", "el importe no es el vigente de la regla", P5F,
            [('        imp = Decimal(str(v["importe_fijo"]))\n        col_u, col_c', '        imp = Decimal(str(v["importe_fijo"])) + 1\n        col_u, col_c')],
            [B + "test_nota_estimado_etiqueta_y_importe_vigente"]),
    "P04": ("estimado", "la nota no declara el importe como ESTIMADO", P5F,
            [('f"de la regla, ESTIMADO; sin tesoreria.")', 'f"de la regla; sin tesoreria.")')],
            [B + "test_nota_estimado_etiqueta_y_importe_vigente"]),
    "P05": ("corte", "se desactiva la guarda de corte y seguimiento", P5F,
            [('            if fecha > CORTE_D or fecha >= FECHA_INICIO_LEDGER:  # nunca posterior al corte ni dentro del seguimiento\n                raise ErrorP5("S9_RECON_OCURRENCIA_FUERA_DE_VENTANA"',
              '            if False:  # nunca posterior al corte ni dentro del seguimiento\n                raise ErrorP5("S9_RECON_OCURRENCIA_FUERA_DE_VENTANA"')],
            [B + "test_guarda_defensiva_aborta_si_el_corte_invadiera_el_seguimiento"]),
    "P06": ("unicidad", "se desactiva la guarda (regla, fecha) duplicada", P5F,
            [('            if (rid, fecha) in ocupadas:\n                raise ErrorP5("S9_RECON_OCURRENCIA_DUPLICADA"', '            if False:\n                raise ErrorP5("S9_RECON_OCURRENCIA_DUPLICADA"')],
            [B + "test_guarda_de_unicidad_regla_fecha_aborta_si_la_proyeccion_repite_una_fecha"]),
    "P07": ("doble conteo", "se desactiva la guardia de doble conteo", P5F,
            [('                                       for x in idx.get((v["tercero_id"], cat, imp)) or ()):\n                res["doble_conteo_omitido"] += 1\n                ds.ledger.append({"regla": "RECON-OBS-DOBLE-CONTEO"',
              '                                       for x in ()):\n                res["doble_conteo_omitido"] += 1\n                ds.ledger.append({"regla": "RECON-OBS-DOBLE-CONTEO"')],
            [B + "test_doble_conteo_con_cotidiano_es_de_3_dias_inclusive"]),
    "P08": ("doble conteo", "la tolerancia es exclusiva (<3 dias)", P5F,
            [('<= TOLERANCIA_DOBLE_CONTEO_DIAS\n                                       for x in idx.get((v["tercero_id"], cat, imp)) or ()):\n                res["doble_conteo_omitido"] += 1\n                ds.ledger.append({"regla": "RECON-OBS-DOBLE-CONTEO"',
              '< TOLERANCIA_DOBLE_CONTEO_DIAS\n                                       for x in idx.get((v["tercero_id"], cat, imp)) or ()):\n                res["doble_conteo_omitido"] += 1\n                ds.ledger.append({"regla": "RECON-OBS-DOBLE-CONTEO"')],
            [B + "test_doble_conteo_con_cotidiano_es_de_3_dias_inclusive"]),
    "P09": ("doble conteo", "la clave ignora el tercero del cotidiano", P5F,
            [('idx.get((v["tercero_id"], cat, imp)) or ()):\n                res["doble_conteo_omitido"] += 1\n                ds.ledger.append({"regla": "RECON-OBS-DOBLE-CONTEO"',
              'idx.get((None, cat, imp)) or ()):\n                res["doble_conteo_omitido"] += 1\n                ds.ledger.append({"regla": "RECON-OBS-DOBLE-CONTEO"')],
            [B + "test_doble_conteo_con_cotidiano_es_de_3_dias_inclusive"]),
    "P10": ("O3", "una regla ya reconstruida por O3 se reconstruye otra vez", P5F,
            [("        if origen in o3_recon:  # la reconstruyo O3: no se duplica", "        if False:  # la reconstruyo O3: no se duplica")],
            [B + "test_una_regla_que_ya_reconstruyo_o3_no_se_duplica"]),
    "P11": ("naturaleza", "una naturaleza incompatible con el modo se reconstruye", P5F,
            [('        if not ok:\n            no_recon(co, cl, ["NATURALEZA_NO_RECONSTRUIBLE"])', '        if False:\n            no_recon(co, cl, ["NATURALEZA_NO_RECONSTRUIBLE"])')],
            [B + "test_naturaleza_incompatible_con_el_modo_no_se_reconstruye"]),
    "P12": ("transferencia", "la transferencia genera efectos", P5F,
            [('            if tipo != "TRANSFERENCIA":  # la transferencia es neutra', '            if True:  # la transferencia es neutra')],
            [B + "test_transferencia_con_cuentas_es_neutra_sin_efectos_ni_tesoreria"]),
    "P13": ("ingreso", "el ingreso recurrente se reconstruye como REEMBOLSO (deuda)", P5F,
            [('            ok, tipo = tipo_regla in ("REEMBOLSO", "INGRESO"), "INGRESO"', '            ok, tipo = tipo_regla in ("REEMBOLSO", "INGRESO"), "REEMBOLSO"')],
            [B + "test_ingreso_recurrente_de_regla_isa_no_es_deuda_ni_reembolso"]),
    "P14": ("etiqueta", "los hechos recon no llevan la etiqueta", P5F,
            [('            ds.add("hecho_etiquetas", {"id": lid, "hecho_id": hid, "etiqueta_id": eti}, natural=(hid, eti))\n            _mapear_recon(ds, co, cl, "hecho_etiquetas", lid, f"reconstruido.{tag}", f"17az inferido {fecha}")', '            pass')],
            [B + "test_nota_estimado_etiqueta_y_importe_vigente"]),
    "P15": ("tesoreria", "el hecho recon crea una aportacion de pago (tesoreria)", P5F,
            [('        if generadas:\n            _mapear_recon(ds, co, cl, "etiquetas"', '        ds.add("hecho_movimientos_tesoreria", {"id": rid, "hecho_id": rid, "movimiento_id": rid})\n        if generadas:\n            _mapear_recon(ds, co, cl, "etiquetas"')],
            [B + "test_sin_tesoreria_ni_cambio_de_cuentas"]),
    "P16": ("interruptor", "el interruptor no apaga la reconstruccion", P5F,
            [("    if RECONSTRUCCION_OBS_ACTIVA and RECONSTRUCCION_O3_ACTIVA and DOMINIO_5_ACTIVO and DOMINIO_6_ACTIVO:", "    if RECONSTRUCCION_O3_ACTIVA and DOMINIO_5_ACTIVO and DOMINIO_6_ACTIVO:")],
            [B + "test_con_el_interruptor_apagado_no_hay_recon_ni_traza"]),
    "P17": ("idempotencia", "los ids dependen del orden de generacion y no de la fecha", P5F,
            [('            tag = f"recon.{fecha}"', '            tag = f"recon.{generadas}"')],
            [B + "test_los_ids_dependen_de_la_fecha_y_no_de_la_posicion"]),
    "P18": ("omision", "P5 no pasa la fecha de omision al nucleo", P5F,
            [("if modo == RO.OMISION and omi.estado", "if False and omi.estado")],
            [B + "test_omision_salta_la_ocurrencia_del_mes_omitido"]),
    "P19": ("gemela", "P5 ignora las cuotas de la gemela", P5F,
            [('                gem_cuotas = ge["contador"] - ge.get("descartadas_anteriores_al_inicio", 0)', "                gem_cuotas = 0")],
            [B + "test_gemela_suma_de_cuotas_igual_a_los_meses_de_propiedad_y_corta_donde_aparece_la_segunda"]),
    "P20": ("gemela", "P5 no aporta la fecha de compra de la vivienda", P5F,
            [('            adq = ds.filas["propiedades"].get(viv, {}).get("fecha_adquisicion") if viv else None', "            adq = None")],
            [B + "test_gemela_suma_de_cuotas_igual_a_los_meses_de_propiedad_y_corta_donde_aparece_la_segunda"]),
    "P21": ("R02", "los contadores de RECON pisan los de O3", P5F,
            [('    ds.trazabilidad["o3_campos_materializados"] = sorted(previos | {f"{c}.{col}" for c, col in materializados})', '    ds.trazabilidad["o3_campos_materializados"] = sorted({f"{c}.{col}" for c, col in materializados})')],
            [B + "test_r02_los_contadores_de_o3_y_de_recon_se_unen_sin_pisarse"]),
    "P22": ("ledger", "la regla reconstruida no se registra en el ledger", P5F,
            [('        ds.ledger.append({"regla": "RECON-OBS", "origen": origen, "destino": rid, "modo": modo, "periodicidad": per,', '        ds.ledger.append({"regla": "RECON-OBS-X", "origen": origen, "destino": rid, "modo": modo, "periodicidad": per,')],
            [B + "test_el_ledger_declara_las_reglas_nuevas"]),
    "P23": ("resumen", "el resumen no cuenta las reconstruidas por modo", P5F,
            [('            res["por_modo"][modo] = res["por_modo"].get(modo, 0) + 1', "            pass")],
            [B + "test_omision_salta_la_ocurrencia_del_mes_omitido"]),
    "P24": ("atribucion", "la atribucion por participacion no se aplica", P5F,
            [('                if tipo == "INGRESO" or not viv or modo_viv in ("SELF_100", None):\n                    atr = [(S, imp, "MANUAL")]', '                if True:\n                    atr = [(S, imp, "MANUAL")]')],
            [B + "test_la_atribucion_por_participacion_vigente_se_aplica_a_los_gastos_de_vivienda"]),
    "P25": ("atribucion", "la vivienda compartida sin decision se reconstruye", P5F,
            [("            if modo_viv is None and not _participacion_entidad_self_100(ds, viv):", "            if False:")],
            [B + "test_vivienda_compartida_sin_decision_no_se_reconstruye"]),
    "P26": ("transferencia", "una transferencia sin cuenta de salida se acepta", P5F,
            [('            v["cuenta_salida_esperada_id"] in ds.filas["cuentas"] and v["cuenta_entrada_esperada_id"] in ds.filas["cuentas"]', '            True and v["cuenta_entrada_esperada_id"] in ds.filas["cuentas"]')],
            [B + "test_transferencia_sin_cuenta_de_la_regla_queda_sin_reconstruir_y_se_reporta"]),
    "P27": ("ausentes", "una regla dirigida ausente de la fuente falla en lugar de contarse", P5F,
            [('        if cl not in fuente.get(co, {}):  # la regla dirigida no esta en esta fuente (corpus sinteticos): no aplica\n            res["ausentes_en_la_fuente"] += 1\n            continue', '        if False:\n            continue')],
            [B + "test_regla_dirigida_ausente_de_la_fuente_se_cuenta_y_no_falla"]),
    "P28": ("tabla", "la tabla de reglas dirigidas incluye una de las cuatro decididas «no»", P5F,
            [('    ("public.gastos", "gasto-wsd3tv"): (_RO.OMISION, None),\n', '    ("public.gastos", "gasto-wsd3tv"): (_RO.OMISION, None),\n    ("public.gastos", "GASTO-IS9D04"): (_RO.CONTADOR, None),\n')],
            [B + "test_la_tabla_de_reglas_dirigidas_no_incluye_las_cuatro_decididas_no_ni_datos_reales"]),
    # ---------------------------------------------------------------- P7 / P8
    "Q01": ("R27", "R27 no comprueba el corte", R78,
            [('        if _f(h["fecha_hecho"]) > _f(corte) or _f(h["fecha_hecho"]) >= _f(inicio_ledger):', "        if False:")],
            [C + "test_r27_detecta_posterior_al_corte_tesoreria_etiqueta_y_atribucion"]),
    "Q02": ("R27", "R27 no comprueba la tesoreria", R78,
            [("        if hid in con_mov:", "        if False:")],
            [C + "test_r27_detecta_posterior_al_corte_tesoreria_etiqueta_y_atribucion"]),
    "Q03": ("R27", "R27 no exige ESTIMADO", R78,
            [('        if "ESTIMADO" not in str(h["notas"] or ""):', "        if False:")],
            [C + "test_r27_detecta_hecho_sin_marca_o_nota"]),
    "Q04": ("R27", "R27 no exige la etiqueta", R78,
            [("        if hid not in con_etq:", "        if False:")],
            [C + "test_r27_detecta_posterior_al_corte_tesoreria_etiqueta_y_atribucion"]),
    "Q05": ("R27", "R27 no comprueba la atribucion", R78,
            [('            if not ats or sum(_d(a["importe_atribuido"]) for a in ats) != _d(efs[0]["importe_delta"]):', "            if False:")],
            [C + "test_r27_detecta_posterior_al_corte_tesoreria_etiqueta_y_atribucion"]),
    "Q06": ("R27", "R27 no comprueba el tipo", R78,
            [('        if tipo not in ("GASTO", "INGRESO", "TRANSFERENCIA"):', "        if False:")],
            [C + "test_r27_detecta_una_transferencia_con_efectos_y_un_tipo_ajeno"]),
    "Q07": ("R27", "R27 admite una transferencia con efectos", R78,
            [('            if efs:\n                malos["transferencia_con_efectos"] += 1', '            if False:\n                malos["transferencia_con_efectos"] += 1')],
            [C + "test_r27_detecta_una_transferencia_con_efectos_y_un_tipo_ajeno"]),
    "Q08": ("R27", "R27 no cruza marca y nota", R78,
            [("    if set(inf) != con_nota:", "    if False:")],
            [C + "test_r27_detecta_hecho_sin_marca_o_nota"]),
    "Q09": ("R27", "R27 no vigila la version de la marca", R78,
            [("    if len(versiones_mapeo) > 1:", "    if False:")],
            [C + "test_r27_detecta_efectos_distinto_de_uno_y_una_version_de_marca_distinta"]),
    "Q10": ("R27", "R27 no exige un unico efecto", R78,
            [("        elif len(efs) != 1:", "        elif False:")],
            [C + "test_r27_detecta_efectos_distinto_de_uno_y_una_version_de_marca_distinta"]),
    "Q11": ("R28", "R28 no cuenta los pares duplicados", R78,
            [("    duplicados = sum(1 for n in pares.values() if n > 1)", "    duplicados = 0")],
            [C + "test_r28_detecta_un_par_regla_fecha_duplicado"]),
    "Q12": ("R28", "R28 no detecta el doble conteo", R78,
            [("    dobles = 0\n    for hid in inf:", "    dobles = 0\n    for hid in []:")],
            [C + "test_r28_doble_conteo_con_cotidiano_real_y_tolerancia_de_3_dias"]),
    "Q13": ("R28", "la tolerancia de R28 es exclusiva", R78,
            [("H[hid][\"fecha_hecho\"]) - x).days) <= TOLERANCIA_DIAS", "H[hid][\"fecha_hecho\"]) - x).days) < TOLERANCIA_DIAS")],
            [C + "test_r28_doble_conteo_con_cotidiano_real_y_tolerancia_de_3_dias"]),
    "Q14": ("R28", "el estado de R28 ignora el doble conteo", R78,
            [('              PASS if not duplicados and not dobles else FAIL,', '              PASS if not duplicados else FAIL,')],
            [C + "test_r28_doble_conteo_con_cotidiano_real_y_tolerancia_de_3_dias"]),
    "Q15": ("R17", "R17 no vigila los efectos de los hechos recon", R78,
            [("        if bool(efectos.get(h)) == es_transf:  # transferencia con efectos, o gasto/ingreso sin ellos", "        if False:  # transferencia con efectos, o gasto/ingreso sin ellos")],
            [C + "test_r17_falla_si_un_gasto_pierde_su_efecto_o_una_transferencia_gana_uno"]),
    "Q16": ("marca", "la marca se busca con otro prefijo", R78,
            [('                str(m["transformacion_codigo"] or "").startswith(RO.CODIGO_TRANSFORMACION):\n            out[', '                str(m["transformacion_codigo"] or "").startswith("OTRO"):\n            out[')],
            [C + "test_reglas_nuevas_pasan_sobre_el_dataset_de_p5", C + "test_r17_desglose_separa_recon_de_inferidos_y_de_reales"]),
    "Q17": ("P7", "P7 no comprueba el origen del hecho recon", R78,
            [("        if o not in ro:", "        if False:")],
            [C + "test_p7_sano_y_detecta_huerfanos_marcas_inconsistentes_y_origen"]),
    "Q18": ("P7", "P7 no vigila la marca de los hijos", R78,
            [('            if (hid in inf) != ((tabla, str(x["id"])) in marcados):', "            if False:")],
            [C + "test_p7_sano_y_detecta_huerfanos_marcas_inconsistentes_y_origen"]),
    "Q19": ("P7", "P7 no detecta hijos huerfanos", R78,
            [("            if hid is None or hid not in H:", "            if False:")],
            [C + "test_p7_sano_y_detecta_huerfanos_marcas_inconsistentes_y_origen"]),
    "Q20": ("O3-R27", "O3-R27 vuelve a contar como suyos los hechos RECON", R3,
            [('    con_nota = {h for h, x in H.items() if x["notas"] and "Reconstruido V3" in str(x["notas"])\n                and "Reconstruido V3 (17az," not in str(x["notas"])}', '    con_nota = {h for h, x in H.items() if x["notas"] and "Reconstruido V3" in str(x["notas"])}')],
            [C + "test_las_reglas_de_o3_siguen_en_pass_con_hechos_recon_en_el_dataset"]),
    # ---------------------------------------------------------------- Paso A (gancho)
    "A01": ("gancho", "Paso A no anade las reglas RC al P8 efectivo", PA,
            [('        if "recon_obs" in ds.trazabilidad:  # 0.18.0', '        if False:  # 0.18.0')],
            [D + "test_con_rc_las_reglas_entran_en_los_resultados_y_llevan_corte_y_ledger"]),
    "A02": ("gancho", "un fallo de RC-P7 no impide SUPERADO", PA,
            [('P8.PASS if not p7rc.get("fallos") else P8.FAIL, "RECON_OBS: sobre la BD cargada")]', 'P8.PASS, "RECON_OBS: sobre la BD cargada")]')],
            [D + "test_un_fallo_de_p7_rc_impide_superado"]),
}


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def _git(*a) -> str:
    return subprocess.run(["git", "-C", str(RAIZ), *a], capture_output=True, text=True, check=True).stdout


def restaurar_desde_journal(j: Path) -> None:
    """Restaura desde el journal y VERIFICA por SHA-256; aborta siempre (la ejecucion anterior se corto)."""
    d = json.loads(j.read_text(encoding="utf-8"))
    f = RAIZ / d["fichero"]
    f.write_bytes(bytes.fromhex(d["original_hex"]))
    if sha(f.read_bytes()) != d["sha256"]:
        raise SystemExit("ABORTO: la restauracion desde el journal no coincide con el SHA-256 original")
    j.unlink()
    raise SystemExit(f"ABORTO: habia una ejecucion cortada; {d['fichero']} restaurado y verificado por SHA-256. Relanzar.")


def _pytest(objetivos: list) -> tuple:
    env = dict(os.environ)
    r = subprocess.run([sys.executable, "-X", "utf8", "-I", "-B", "-m", "pytest", "-q", "-p", "no:cacheprovider", "-x", *objetivos],
                       cwd=RAIZ, capture_output=True, text=True, env=env)
    return r.returncode, (r.stdout.strip().splitlines() or ["(sin salida)"])[-1]


def main(argv: list) -> int:
    global JOURNAL
    salida = None
    sel = []
    i = 0
    while i < len(argv):
        if argv[i] == "--journal":
            JOURNAL = Path(argv[i + 1]); i += 2
        elif argv[i] == "--salida":
            salida = Path(argv[i + 1]); i += 2
        else:
            sel.append(argv[i]); i += 1
    if JOURNAL.exists():
        restaurar_desde_journal(JOURNAL)
    base_diff = _git("diff", "--stat", "HEAD", "--", ".")
    t0 = time.time()
    rc, res = _pytest([T80, T81, T82, T83])
    print(f"[{time.strftime('%H:%M:%S')}] linea base: {res}", flush=True)
    if rc != 0:
        print("ABORTO: la suite sin mutar no esta verde")
        return 2
    resultados, vivos = {}, 0
    for mid in (sel or list(MUTANTES)):
        garantia, desc, fich, cambios, disc = MUTANTES[mid]
        f = RAIZ / fich
        original = f.read_bytes()
        so = sha(original)
        src = original.decode("utf-8")
        nl_crlf = "\r\n" in src
        for a, b in cambios:
            aa = a.replace("\n", "\r\n") if nl_crlf else a
            bb = b.replace("\n", "\r\n") if nl_crlf else b
            if src.count(aa) != 1:
                v = f"NO APLICABLE ({src.count(aa)} coincidencias)"
                break
            src = src.replace(aa, bb)
        else:
            JOURNAL.write_text(json.dumps({"fichero": fich, "sha256": so, "original_hex": original.hex()}), encoding="utf-8")
            try:
                f.write_bytes(src.encode("utf-8"))
                rd, resumen = _pytest(disc)
                v = "MUERTO" if rd != 0 else "VIVO"
            finally:
                f.write_bytes(original)
                if sha(f.read_bytes()) != so:
                    raise SystemExit(f"ABORTO: {fich} no se restauro bien (SHA-256 distinto); journal conservado")
                JOURNAL.unlink()
            if _git("diff", "--stat", "HEAD", "--", ".") != base_diff:
                raise SystemExit("ABORTO: el diff del arbol cambio tras restaurar")
        if v != "MUERTO":
            vivos += 1
        resultados[mid] = {"garantia": garantia, "descripcion": desc, "fichero": fich, "veredicto": v}
        print(f"[{time.strftime('%H:%M:%S')}] {mid} {garantia} {v:<12} {desc}", flush=True)
    muertos = sum(1 for r in resultados.values() if r["veredicto"] == "MUERTO")
    print(f"RESULTADO: muertos={muertos} vivos/no_aplicables={vivos} de {len(resultados)} ({time.time() - t0:.1f} s)")
    if salida:
        salida.write_text(json.dumps({"muertos": muertos, "vivos": vivos, "mutantes": resultados}, indent=1,
                                     ensure_ascii=False), encoding="utf-8")
    return 0 if vivos == 0 else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
