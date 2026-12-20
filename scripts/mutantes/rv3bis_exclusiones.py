# ============================================================
# GAPTO MOBILE 2027
# Fichero: rv3bis_exclusiones.py
# Ruta: scripts/mutantes/rv3bis_exclusiones.py
# Descripcion: Arnes de mutacion de la garantia G-EXC-1..6 de RV3-BIS 1217k · R5 [F06-93] (rv3bis_exclusiones.py, y
#   los cambios de R5 en rv3bis_p5_transformacion.py, rv3bis_paso_a.py y rv3bis_paso_b.py). Cada mutante es un
#   texto exacto (debe aparecer UNA vez) y su test DISCRIMINANTE; esta MUERTO solo si cae su discriminante.
#   Seguridad de la ejecucion: antes del primer byte mutado se escribe un JOURNAL (fuera del repositorio) con la
#   ruta, el SHA-256 y el contenido original; tras cada mutante se restaura y se VERIFICA el SHA-256 y que el diff
#   del fichero frente a HEAD sea el de antes de empezar. Si un journal anterior sigue en pie (ejecucion cortada) el
#   arnes restaura desde el, verifica por SHA y ABORTA (hay que relanzar). Los tests corren en serie.
#   El arnes no toca ningun otro fichero ni lee datos reales.
# Uso:
#   python -X utf8 -I scripts/mutantes/rv3bis_exclusiones.py [--journal RUTA] [--salida RUTA.json] [E01 E05 ...]
# Version: 0.1.0 -- 1217k R5-p4 (CANDIDATO N1, sirve a F06-93; no se integra).
# Version: 0.9.0-B2 -- 1217t MAYB2 [F06-91, F06-93] (decision 17t, T-MAYVAR-02): E141 sigue la variante B2 (concepto en vez de notas); E145..E150 prueban que las columnas de texto libre NO se tocan.
# Version: 0.8.0-B -- 1217r2 MAY-B [F06-91, F06-93] (decision 17r-2, VARIANTE B): E139..E141 siguen la variante B (todos los campos en modo palabras); E144 guarda el criterio de tokens con barra o guion.
# Version: 0.7.0 -- 1217r MAY-5 [F06-91, F06-93] (decision 17r): E131 sigue la linea nueva del modo palabras; E138..E143 cubren terceros.nombre por palabra y las palabras de union.
# Version: 0.6.0 -- 1217p MAY-2 [F06-91, F06-93] (decision 17p-2): E126..E137 cubren la regla de capitalizacion de presentacion
#     (rv3bis_presentacion.py y aplicar_presentacion_17p en P5-RV3BIS) con test_rv3_050; la linea base incluye test_rv3_050.
# Version: 0.5.0 -- 1217o R6-0356 [F06-93]: E94..E97, E99, E101, E102, E108..E110 siguen los textos y tests de 0356 (ENV-DEV autorizado = 0356,
#     replica 0356); E111..E125 cubren el head 0356 (P5b, P7, P9, run_clean_room, bootstrap, Paso A) con test_rv3_049 y test_044; la linea base
#     incluye test_rv3_049 (los mutantes de SQL_MARCAS_HEAD exigen GAPTO_TEST_DATABASE_URL de una replica local desechable en 0356).
# Version: 0.4.1 -- 1217n R6-0355: E77 sigue la linea nueva de la precondicion de cargar-envdev (marcas fisicas; antes `if not all(esp)`).
# Version: 0.4.0 -- 1217n R6-0355: E88..E110 cubren los heads 0354 y 0355 (Paso A marcas fisicas y precondicion de cargar-envdev, P5b, P7, P9,
#     run_clean_room y bootstrap) con test_rv3_048 y test_044; la linea base incluye test_rv3_048 (los mutantes de SQL_MARCAS_HEAD y de
#     la precondicion exigen GAPTO_TEST_DATABASE_URL de una replica local desechable en 0355).
# Version: 0.3.0 -- 1217l R6-F4: E71..E87 cubren cargar-envdev, retirada de roles, ensayo y CLI.
# Version: 0.2.0 -- 1217l R6-F1 (T-R5-01): E34, E35 y E39 siguen las lineas nuevas de Paso A 0.11.0; E46..E70 cubren la
#     carga efectiva (rutas de paso_b, descarga, hash, P8 efectivo, dataset_efectivo) con test_rv3_047; la linea base
#     incluye test_rv3_047.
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
MV3 = "scripts/migration_v3/"
EX = MV3 + "rv3bis_exclusiones.py"
P5 = MV3 + "rv3bis_p5_transformacion.py"
PA = MV3 + "rv3bis_paso_a.py"
PB = MV3 + "rv3bis_paso_b.py"
T45 = "tests/migration/test_rv3_045_rv3bis_exclusiones_gexc.py"
T46 = "tests/migration/test_rv3_046_rv3bis_exclusiones_aplicadas.py"
T47 = "tests/migration/test_rv3_047_rv3bis_carga_efectiva.py"
T48 = "tests/migration/test_rv3_048_heads_0354_0355_p7_p5b_p9_paso_a.py"
T49 = "tests/migration/test_rv3_049_head_0356_p7_p5b_p9_paso_a.py"
T50 = "tests/migration/test_rv3_050_presentacion_17p.py"
PRE = MV3 + "rv3bis_presentacion.py"
T44 = "tests/database/test_044_envdev_head_autorizado.py"
P5B = MV3 + "rv3_p5b_rf04015.py"
P7 = MV3 + "rv3_p7_integridad.py"
P9 = MV3 + "rv3_p9_runtime.py"
RCR = "scripts/postgres/run_clean_room.py"
BS = "scripts/dev/bootstrap_dev_db.py"
JOURNAL = RAIZ.parent / f"{RAIZ.name}_mutantes_rv3bis_exclusiones.journal.json"

# id: (garantia, descripcion, fichero, [(texto exacto, reemplazo)], tests discriminantes)
MUTANTES = {
    "E01": ("G-EXC-1", "SHA vigente declarado ignorado", EX,
            [("    if sha_vigente is not None and sha_exp != sha_vigente:", "    if False:")],
            [T45 + "::test_gexc1_sha_vigente_distinto"]),
    "E02": ("G-EXC-1", "hoja de otra exploracion aceptada (carpeta no comprobada)", EX,
            [("    if ruta_hoja.parent.name != sha_exp[:16]:", "    if False:")],
            [T45 + "::test_gexc1_hoja_de_otra_exploracion"]),
    "E03": ("G-EXC-1", "cobertura: distinto numero de filas aceptado", EX,
            [("    if len(hoja) != len(esperadas):", "    if False:")],
            [T45 + "::test_gexc1_hoja_no_cubre_un_bloqueo", T45 + "::test_gexc1_hoja_con_una_fila_de_mas"]),
    "E04": ("G-EXC-1", "cobertura: fila alterada aceptada", EX,
            [("        if any(h[k] != e[k] for k in e):", "        if False:")],
            [T45 + "::test_gexc1_fila_alterada_no_corresponde_al_bloqueo"]),
    "E05": ("G-EXC-1", "cabecera de la hoja no comprobada", EX,
            [("    if filas and tuple(filas[0].keys()) != HB.COLUMNAS:", "    if False:")],
            [T45 + "::test_gexc1_hoja_ilegible_o_columnas_cambiadas"]),
    "E06": ("G-EXC-2", "decision no admitida aceptada", EX,
            [("        if dec not in DECISIONES_ADMITIDAS:", "        if False:")],
            [T45 + "::test_gexc2_valor_no_admitido_o_vacio"]),
    "E07": ("G-EXC-2", "motivo vacio aceptado", EX,
            [("        if not motivo.strip():", "        if False:")],
            [T45 + "::test_gexc2_motivo_vacio"]),
    "E08": ("G-EXC-2", "decision normalizada (mayusculas y espacios) en vez de exacta", EX,
            [('        dec, motivo = h["decision_moises"], h["motivo_moises"]',
              '        dec, motivo = h["decision_moises"].strip().upper(), h["motivo_moises"]')],
            [T45 + "::test_gexc2_valor_no_admitido_o_vacio"]),
    "E09": ("G-EXC-3", "POSTERIOR_AL_CORTE admitido para cualquier codigo", EX,
            [("        if dec == POSTERIOR and not es_posterior:", "        if False:")],
            [T45 + "::test_gexc3_posterior_en_otro_codigo", T45 + "::test_gexc3_posterior_en_columna"]),
    "E10": ("G-EXC-3", "S9 posterior excluible con EXCLUIR_CON_MOTIVO", EX,
            [("        if dec == EXCLUIR and es_posterior:", "        if False:")],
            [T45 + "::test_gexc3_s9_no_se_excluye"]),
    "E11": ("G-EXC-4", "exclusion de fila sin clave aceptada", EX,
            [("            if not b.get(\"contenedor\") or b.get(\"clave\") is None:", "            if False:")],
            [T45 + "::test_exclusion_de_fila_sin_clave_falla_cerrado"]),
    "E12": ("G-EXC-4", "la fila excluida no se aparta (P5)", P5,
            [('            apartadas[ref] = "17K-EXCLUSION"\n            trabajo[c].pop(k)\n',
              '            apartadas[ref] = "17K-EXCLUSION"\n')],
            [T46 + "::test_las_filas_excluidas_se_apartan_y_el_resultado_es_completo"]),
    "E13": ("G-EXC-4", "fila excluida ausente de la fuente aceptada (P5)", P5,
            [('            if k not in trabajo.get(c, {}):\n                raise ErrorP5("S4_EXCLUSION_FILA_AUSENTE"',
              '            if False:\n                raise ErrorP5("S4_EXCLUSION_FILA_AUSENTE"')],
            [T46 + "::test_una_fila_excluida_que_no_esta_en_la_fuente_falla_cerrado"]),
    "E14": ("G-EXC-4", "la linea de ledger no se anexa al dataset (P5)", P5,
            [("                for linea in ledger_extra:", "                for linea in ():")],
            [T46 + "::test_el_ledger_lleva_la_regla_con_codigo_y_recuento_sin_claves"]),
    "E15": ("G-EXC-4", "la columna excluida no queda pendiente (P5)", P5,
            [('            CAMPOS_PENDIENTES[cc] = "17K_EXCLUSION_COLUMNA"', "            pass")],
            [T46 + "::test_la_columna_excluida_queda_pendiente_en_memoria_y_se_restaura"]),
    "E16": ("G-EXC-4", "la columna excluida no se restaura al terminar (P5)", P5,
            [("            campos_explorados[cc] = 0\n", "            pass\n")],
            [T46 + "::test_la_columna_excluida_queda_pendiente_en_memoria_y_se_restaura"]),
    "E17": ("G-EXC-4", "el recuento del ledger es siempre 1", EX,
            [('"decision": d, "filas": n}', '"decision": d, "filas": 1}')],
            [T45 + "::test_gexc4_ledger_recuento_por_codigo_con_varias_filas"]),
    "E18": ("G-EXC-4", "el ledger lleva las claves", EX,
            [('"decision": d, "filas": n}', '"decision": d, "filas": n, "claves": sorted(self.filas)}')],
            [T45 + "::test_gexc4_ledger_con_codigo_y_recuento_sin_claves"]),
    "E19": ("G-EXC-4", "el ledger no llega a P5", EX,
            [("                              ledger_extra=tuple(ledger))", "                              ledger_extra=())")],
            [T46 + "::test_el_ledger_lleva_la_regla_con_codigo_y_recuento_sin_claves"]),
    "E20": ("G-EXC-3", "el codigo no publico llega al ledger", EX,
            [("        k = (HB.codigo_publico(cod), dec)", "        k = (str(cod), dec)")],
            [T45 + "::test_gexc6_un_codigo_no_publico_no_llega_ni_al_ledger_ni_al_compartible"]),
    "E21": ("G-EXC-3", "POSTERIOR: los origenes de los hechos no se excluyen", EX,
            [("        filas |= origenes\n", "        pass\n")],
            [T46 + "::test_posterior_se_resuelve_al_origen_y_no_se_carga"]),
    "E22": ("G-EXC-3", "la guarda de hecho posterior queda desactivada tras resolver", EX,
            [("            p5.GUARDA_HECHO_POSTERIOR_0371 = guarda\n", "            p5.GUARDA_HECHO_POSTERIOR_0371 = False\n")],
            [T46 + "::test_posterior_se_resuelve_al_origen_y_no_se_carga",
             T46 + "::test_la_guarda_se_restaura_aunque_falle_la_pasada_de_resolucion"]),
    "E23": ("G-EXC-3", "hecho en la fecha de corte contado como posterior", EX,
            [('str(h.get("fecha_hecho"))[:10] > corte_d]', 'str(h.get("fecha_hecho"))[:10] >= corte_d]')],
            [T46 + "::test_solo_cuentan_los_hechos_posteriores_al_corte_estrictamente"]),
    "E24": ("G-EXC-3", "hecho posterior sin origen aceptado", EX,
            [("        if hid not in origen_de:\n            raise ErrorExclusion(\"S4_GEXC3_HECHO_SIN_ORIGEN\")\n",
              "        if hid not in origen_de:\n            continue\n")],
            [T46 + "::test_hecho_posterior_sin_origen_falla_cerrado"]),
    "E25": ("G-EXC-3", "POSTERIOR sin hechos posteriores aceptado", EX,
            [("        if not origenes:\n", "        if False:\n")],
            [T46 + "::test_posterior_sin_hechos_posteriores_falla_cerrado"]),
    "E26": ("G-EXC-5", "gexc5 ignora los bloqueos que quedan", EX,
            [('    r["gexc5"] = r["final"] == "COMPLETA" and not r["bloqueos"]', '    r["gexc5"] = r["final"] == "COMPLETA"')],
            [T46 + "::test_gexc5_un_bloqueo_nuevo_deja_la_exploracion_sucia"]),
    "E27": ("G-EXC-5", "exigir_gexc5 no rehusa", EX,
            [('    if not r.get("gexc5"):\n        raise ErrorExclusion("S4_GEXC5_QUEDAN_BLOQUEOS", f"{len(r.get', '    if False:\n        raise ErrorExclusion("S4_GEXC5_QUEDAN_BLOQUEOS", f"{len(r.get')],
            [T46 + "::test_gexc5_un_bloqueo_nuevo_deja_la_exploracion_sucia", T46 + "::test_gexc5_una_exploracion_detenida_no_es_limpia"]),
    "E28": ("G-EXC-5", "cargar acepta un resultado con bloqueos", EX,
            [('res.get("bloqueos") != 0 or ', "")],
            [T46 + "::test_cargar_rehusa_si_queda_algun_bloqueo_o_es_de_otra_hoja"]),
    "E29": ("G-EXC-5", "cargar acepta un resultado no COMPLETA", EX,
            [('res.get("final") != "COMPLETA" or ', "")],
            [T46 + "::test_cargar_rehusa_si_queda_algun_bloqueo_o_es_de_otra_hoja"]),
    "E30": ("G-EXC-5", "cargar acepta gexc5 falso", EX,
            [(' or res.get("gexc5") is not True', "")],
            [T46 + "::test_cargar_rehusa_si_queda_algun_bloqueo_o_es_de_otra_hoja"]),
    "E31": ("G-EXC-5", "cargar acepta el resultado de otra hoja", EX,
            [('res.get("hoja_sha256") != excl.sha_hoja or ', "")],
            [T46 + "::test_cargar_rehusa_si_queda_algun_bloqueo_o_es_de_otra_hoja"]),
    "E32": ("G-EXC-5", "cargar acepta el resultado de otra exploracion", EX,
            [(' or res.get("exploracion_sha256") != excl.sha_exploracion', "")],
            [T46 + "::test_cargar_rehusa_si_queda_algun_bloqueo_o_es_de_otra_hoja"]),
    "E33": ("G-EXC-5", "cargar no revalida la hoja", EX,
            [("    excl = validar_hoja(ruta_hoja, ruta_exploracion, sha_vigente)\n    try:\n        res =",
              "    excl = Exclusiones()\n    try:\n        res =")],
            [T46 + "::test_cargar_rehusa_sin_resultado_y_con_hoja_invalida"]),
    "E34": ("G-EXC-5", "Paso A cargar no rehusa con decisiones", PA,
            [("    if decisiones_hoja is not None:  # G-EXC-5 y dataset efectivo: antes de transformar", "    if False:  # G-EXC-5 y dataset efectivo: antes de transformar")],
            [T46 + "::test_paso_a_cargar_rehusa_con_salida_14_antes_de_abrir_nada"]),
    "E35": ("G-EXC-5", "Paso A cargar: el rechazo no corta (salida distinta de 14)", PA,
            [("        raise SystemExit(14) from None", "        raise SystemExit(15) from None")],
            [T46 + "::test_paso_a_cargar_rehusa_con_salida_14_antes_de_abrir_nada"]),
    "E36": ("G-EXC-5", "Paso B no exige G-EXC-5 al cerrar", PB,
            [("    EXC.exigir_gexc5(r)\n    return campos\n", "    return campos\n")],
            [T46 + "::test_paso_b_cierre_exige_gexc5_y_emite_solo_agregados"]),
    "E37": ("G-EXC-1", "Paso B reescribe la exploracion vigente con las decisiones", PB,
            [('    return "r1_exploracion_con_decisiones.json" if con_decisiones else "r1_exploracion.json"',
              '    return "r1_exploracion.json"')],
            [T46 + "::test_paso_b_el_resultado_con_decisiones_no_pisa_la_exploracion_vigente"]),
    "E38": ("G-EXC-1", "Paso B admite --decisiones-hoja con cualquier accion", PB,
            [('    if a.decisiones_hoja and a.accion != "explorar-0371":', "    if False:")],
            [T46 + "::test_decisiones_hoja_solo_con_su_accion"]),
    "E39": ("G-EXC-1", "Paso A admite --decisiones-hoja con cualquier accion", PA,
            [('    if a.decisiones_hoja and a.accion not in ("cargar", "p5-efectiva", "cargar-envdev"):', "    if False:")],
            [T46 + "::test_decisiones_hoja_solo_con_su_accion"]),
    "E40": ("G-EXC-1", "Paso B no valida la hoja antes de leer la fuente", PB,
            [("        excl = EXC.validar_hoja(pathlib.Path(decisiones_hoja), INF / \"r1_exploracion.json\")",
              "        excl = EXC.Exclusiones()")],
            [T46 + "::test_paso_b_explorar_con_hoja_invalida_falla_cerrado_y_no_reescribe_r1"]),
    "E41": ("G-EXC-6", "el compartible omite los agregados por decision", EX,
            [("    for d, n in excl.por_decision().items():\n        campos.append((f\"exc.decision.{d.lower()}\", \"entero\", n))\n", "")],
            [T45 + "::test_gexc6_compartible_solo_agregados"]),
    "E42": ("G-EXC-6", "el compartible omite los agregados por codigo", EX,
            [("    for (c, d), n in sorted(excl.por_codigo_decision.items()):\n        nombre =", "    for (c, d), n in []:\n        nombre =")],
            [T45 + "::test_gexc6_compartible_solo_agregados"]),
    "E43": ("G-EXC-6", "el compartible admite un valor de fila como recuento", EX,
            [('("exc.aplicadas.filas", "entero", r["exclusiones"]["filas"])', '("exc.aplicadas.filas", "codigo", r["exclusiones"]["filas"])')],
            [T45 + "::test_gexc6_el_compartible_rechaza_un_valor_de_fila", T45 + "::test_gexc6_compartible_solo_agregados"]),
    "E44": ("G-EXC-6", "el compartible lleva la hoja sin recalcular su SHA", EX,
            [('("exc.hoja.sha256", "hash_fichero", str(ruta_hoja))', '("exc.hoja.sha256", "hash", "0" * 64)')],
            [T45 + "::test_gexc6_compartible_solo_agregados"]),
    "E45": ("G-EXC-1", "la hoja se abre en modo escritura (puede modificarse)", EX,
            [('        with open(ruta, "r", encoding="utf-8-sig", newline="") as fh:', '        with open(ruta, "r+", encoding="utf-8-sig", newline="") as fh:\n            fh.seek(0, 2); fh.write("\\r\\n"); fh.seek(0)')],
            [T45 + "::test_la_hoja_no_se_modifica"]),
    # ---- 1217l R6-F1 (T-R5-01): carga efectiva
    "E46": ("T-R5-01", "Paso A lee el resultado con decisiones de paso_a (ruta de R5)", PA,
            [('INF_B / EXC.NOMBRE_RESULTADO, hoja, INF_B / "r1_exploracion.json")', 'INF / EXC.NOMBRE_RESULTADO, hoja, INF_B / "r1_exploracion.json")')],
            [T47 + "::test_b_el_resultado_solo_en_paso_a_no_vale"]),
    "E47": ("T-R5-01", "Paso A lee la exploracion vigente de paso_a", PA,
            [('INF_B / EXC.NOMBRE_RESULTADO, hoja, INF_B / "r1_exploracion.json")', 'INF_B / EXC.NOMBRE_RESULTADO, hoja, INF / "r1_exploracion.json")')],
            [T47 + "::test_b_preparar_efectiva_lee_de_paso_b_y_devuelve_el_dataset_efectivo"]),
    "E48": ("T-R5-01", "Paso A lee el delta b2 de paso_a", PA,
            [('json.loads((INF_B / "b2_delta.json")', 'json.loads((INF / "b2_delta.json")')],
            [T47 + "::test_b_preparar_efectiva_lee_de_paso_b_y_devuelve_el_dataset_efectivo"]),
    "E49": ("T-R5-01", "no se comprueba que la descarga sea la de la exploracion", PA,
            [("        EXC.exigir_misma_fuente(resultado, P1B.hash_semantico(P1B.estado_semantico(wb)))\n", "")],
            [T47 + "::test_b_la_descarga_distinta_rehusa_con_salida_14"]),
    "E50": ("T-R5-01", "la fuente efectiva usa todos los tipos de delta", PA,
            [('                  if d["tipo"] in ("MODIFICADA", "SOLO_SHEET", "SOLO_SNAPSHOT")]\n        comb, clases', '                  if True]\n        comb, clases')],
            [T47 + "::test_b_preparar_efectiva_lee_de_paso_b_y_devuelve_el_dataset_efectivo"]),
    "E51": ("T-R5-01", "cargar con hoja carga el dataset de B0", PA,
            [("    if efectiva is not None:\n        P5, ds, fuente_p8, excl, rexp = efectiva", "    if False:\n        P5, ds, fuente_p8, excl, rexp = efectiva")],
            [T47 + "::test_c_cargar_con_hoja_carga_el_dataset_efectivo_y_no_el_de_b0"]),
    "E52": ("T-R5-01", "cargar no corta con hash distinto del autorizado", PA,
            [("    if h != hash_autorizado:\n        raise SystemExit(10)", "    if False:\n        raise SystemExit(10)")],
            [T47 + "::test_c_hash_distinto_del_autorizado_corta_con_salida_10_antes_de_p6"]),
    "E53": ("T-R5-01", "P8 efectivo reconcilia contra una fuente vacia", PA,
            [("    res = P8.reconciliar(P5, dm, fuente, conteo)", "    res = P8.reconciliar(P5, dm, {}, conteo)")],
            [T47 + "::test_c_p8_efectivo_reconcilia_contra_la_fuente_efectiva"]),
    "E54": ("T-R5-01", "P8 efectivo no comprueba el hash del dataset", PA,
            [('    if ev["hash_dataset"] != hash_autorizado:\n        ev.update(veredicto="NO_SUPERADO", motivo="S7_HASH_DATASET_DISTINTO")',
              '    if False:\n        ev.update(veredicto="NO_SUPERADO", motivo="S7_HASH_DATASET_DISTINTO")')],
            [T47 + "::test_c_p8_efectivo_con_hash_distinto_no_se_conecta"]),
    "E55": ("T-R5-01", "P8 efectivo supera con algun FAIL", PA,
            [('and ev["resumen"][P8.FAIL] == 0\n          and ev["resumen"][P8.PEND] == 0)\n    ev["veredicto"] = "SUPERADO" if ok else "NO_SUPERADO"\n    return ev\n\n\ndef p5_efectiva',
              'and True\n          and ev["resumen"][P8.PEND] == 0)\n    ev["veredicto"] = "SUPERADO" if ok else "NO_SUPERADO"\n    return ev\n\n\ndef p5_efectiva')],
            [T47 + "::test_c_p8_efectivo_un_fail_o_una_diferencia_material_no_supera"]),
    "E56": ("T-R5-01", "P8 efectivo ignora la igualdad material", PA,
            [('    ok = (not ev["igualdad_material"] and ev["xid_asignado"] is None and ev["resumen"][P8.FAIL] == 0\n          and ev["resumen"][P8.PEND] == 0)\n    ev["veredicto"] = "SUPERADO" if ok else "NO_SUPERADO"\n    return ev\n\n\ndef p5_efectiva',
              '    ok = (True and ev["xid_asignado"] is None and ev["resumen"][P8.FAIL] == 0\n          and ev["resumen"][P8.PEND] == 0)\n    ev["veredicto"] = "SUPERADO" if ok else "NO_SUPERADO"\n    return ev\n\n\ndef p5_efectiva')],
            [T47 + "::test_c_p8_efectivo_un_fail_o_una_diferencia_material_no_supera"]),
    "E57": ("T-R5-01", "p5-efectiva se admite sin hoja", PA,
            [('    if a.accion in ("p5-efectiva", "cargar-envdev") and not a.decisiones_hoja:', "    if False:")],
            [T47 + "::test_d_p5_efectiva_exige_la_hoja_y_la_hoja_solo_va_con_cargar_y_p5_efectiva"]),
    "E58": ("T-R5-01", "preparar_efectiva rehusa con una salida distinta de 14", PA,
            [("        raise SystemExit(14) from None\n    return P5, ds, fuente, excl, r", "        raise SystemExit(1) from None\n    return P5, ds, fuente, excl, r")],
            [T47 + "::test_b_la_descarga_distinta_rehusa_con_salida_14"]),
    "E59": ("T-R5-01", "dataset_efectivo no exige G-EXC-5", EX,
            [("    exigir_gexc5(r)\n    if r.get(\"dataset\") is None:", "    if r.get(\"dataset\") is None:")],
            [T47 + "::test_a_un_bloqueo_nuevo_impide_el_dataset_efectivo"]),
    "E60": ("T-R5-01", "dataset_efectivo no compara el recuento de exclusiones", EX,
            [('    if resultado.get("exclusiones") != r["exclusiones"]:', "    if False:")],
            [T47 + "::test_a_el_recuento_de_exclusiones_debe_coincidir_con_el_resultado"]),
    "E61": ("T-R5-01", "la fuente de P8 conserva las filas apartadas", EX,
            [('regs.items() if f"{c}/{k}" not in ap}', 'regs.items() if True}')],
            [T47 + "::test_a_dataset_efectivo_sale_de_la_fuente_efectiva_con_las_exclusiones"]),
    "E62": ("T-R5-01", "exigir_misma_fuente acepta un resultado sin semhash", EX,
            [('    if not semhash_descarga or resultado.get("semhash") != semhash_descarga:', '    if semhash_descarga and resultado.get("semhash") != semhash_descarga:')],
            [T47 + "::test_a_la_descarga_debe_ser_la_de_la_exploracion_con_decisiones"]),
    "E63": ("T-R5-01", "dataset_efectivo acepta un resultado sin dataset", EX,
            [('    if r.get("dataset") is None:\n        raise ErrorExclusion("S4_GEXC5_SIN_DATASET")', '    if False:\n        raise ErrorExclusion("S4_GEXC5_SIN_DATASET")')],
            [T47 + "::test_a_sin_dataset_falla_cerrado"]),
    "E64": ("T-R5-01", "dataset_efectivo ignora las bajas de la descarga", EX,
            [('explorar_con_exclusiones(p5, comb, sha_run06, decisiones, frozenset(clases["SOLO_SNAPSHOT"]), excl)', 'explorar_con_exclusiones(p5, comb, sha_run06, decisiones, frozenset(), excl)')],
            [T47 + "::test_a_dataset_efectivo_sale_de_la_fuente_efectiva_con_las_exclusiones"]),
    "E65": ("T-R5-01", "cargar con hoja usa el P8 de B0", PA,
            [("    if efectiva is not None:\n        P8 = _mod(", "    if False:\n        P8 = _mod(")],
            [T47 + "::test_c_cargar_completo_con_hoja_usa_el_mismo_dataset_en_p6_p8_y_p11"]),
    "E66": ("T-R5-01", "la descarga se elige distinta de la de Paso B", PA,
            [("    return next(f for f in fs if f.suffix.lower() == \".xlsx\")", "    return fs[-1]")],
            [T47 + "::test_b_la_descarga_se_elige_como_en_paso_b"]),
    "E67": ("T-R5-01", "cargar sin hoja prepara la carga efectiva", PA,
            [("    efectiva = None\n    if decisiones_hoja is not None:", "    efectiva = None\n    if True:")],
            [T47 + "::test_c_sin_hoja_el_camino_es_el_de_b0"]),
    "E68": ("T-R5-01", "el replay P11 recarga un dataset distinto del de P6", PA,
            [("    ev11 = P6.ejecutar(P5, ds, _guarda(nombre, \"rv3bis_import\"), True)", "    ev11 = P6.ejecutar(P5, None, _guarda(nombre, \"rv3bis_import\"), True)")],
            [T47 + "::test_c_cargar_completo_con_hoja_usa_el_mismo_dataset_en_p6_p8_y_p11"]),
    "E69": ("T-R5-01", "el compartible no declara la fuente S1 efectiva", PA,
            [('extra = [(f"{nombre}.carga.fuente_s1_efectiva", "booleano", True)]', 'extra = [(f"{nombre}.carga.fuente_s1_efectiva", "booleano", False)]')],
            [T47 + "::test_c_cargar_completo_con_hoja_usa_el_mismo_dataset_en_p6_p8_y_p11"]),
    "E70": ("T-R5-01", "p5-efectiva calcula el hash sobre otra cosa que el dataset efectivo", PA,
            [('("p5.efectiva.hash_dataset", "hash", ds.hash())', '("p5.efectiva.hash_dataset", "hash", "0" * 64)')],
            [T47 + "::test_e_p5_efectiva_emite_el_hash_del_dataset_efectivo"]),
    "E71": ("R6-F4", "ENV-DEV acepta un host que no es local", PA,
            [('    if d.get("host") not in ("127.0.0.1", "::1", "localhost") or str(d.get("port")) != str(puerto) or not d.get("user"):', '    if str(d.get("port")) != str(puerto) or not d.get("user"):')],
            [T47 + "::test_e_dsn_administrativo_solo_local_de_puerto_declarado_y_con_usuario"]),
    "E72": ("R6-F4", "ENV-DEV acepta cualquier puerto", PA,
            [('or str(d.get("port")) != str(puerto) or not d.get("user"):', 'or not d.get("user"):')],
            [T47 + "::test_e_dsn_administrativo_solo_local_de_puerto_declarado_y_con_usuario"]),
    "E73": ("R6-F4", "ENV-DEV acepta un DSN sin usuario", PA,
            [('str(d.get("port")) != str(puerto) or not d.get("user"):', 'str(d.get("port")) != str(puerto):')],
            [T47 + "::test_e_dsn_administrativo_solo_local_de_puerto_declarado_y_con_usuario"]),
    "E74": ("R6-F4", "los roles no se retiran si la carga falla", PA,
            [('    finally:\n        retirados = retirar_roles_rv3(dsn_adm_base)\n        _DSN_ENVDEV.clear()\n', '    except BaseException:\n        raise\n    else:\n        retirados = retirar_roles_rv3(dsn_adm_base)\n        _DSN_ENVDEV.clear()\n')],
            [T47 + "::test_e_si_la_carga_falla_los_roles_se_retiran_igualmente"]),
    "E75": ("R6-F4", "los DSN de ENV-DEV sobreviven a la carga", PA,
            [('        retirados = retirar_roles_rv3(dsn_adm_base)\n        _DSN_ENVDEV.clear()\n', '        retirados = retirar_roles_rv3(dsn_adm_base)\n')],
            [T47 + "::test_e_el_nombre_envdev_usa_los_dsn_en_memoria_y_nunca_la_replica"]),
    "E76": ("R6-F4", "ENV-DEV no corta con hash distinto del autorizado", PA,
            [('    if ds.hash() != hash_autorizado:\n        raise SystemExit(10)\n    with psycopg.connect(dsn_adm_base', '    if False:\n        raise SystemExit(10)\n    with psycopg.connect(dsn_adm_base')],
            [T47 + "::test_e_hash_distinto_rehusa_con_salida_10_antes_de_crear_roles"]),
    "E77": ("R6-F4", "ENV-DEV no exige las comprobaciones previas", PA,
            [('    if not (sup and head_de_marcas(marcas) == int(head_envdev()) and sin_usuarios):', '    if False:')],
            [T47 + "::test_e_comprobaciones_previas_rehusan_con_salida_16_antes_de_crear_roles"]),
    "E78": ("R6-F4", "ENV-DEV reutiliza roles RV3 ya presentes", PA,
            [('        if any(c.execute("SELECT 1 FROM pg_roles WHERE rolname = %s", (r,)).fetchone() for r in ROLES_RV3):', '        if False:')],
            [T47 + "::test_e_roles_rv3_ya_presentes_no_se_reutilizan"]),
    "E79": ("R6-F4", "el ensayo confirma la transaccion de P6", PA,
            [('ev6 = P6.ejecutar(P5, ds, d_imp, not ensayo, d_aud)', 'ev6 = P6.ejecutar(P5, ds, d_imp, True, d_aud)')],
            [T47 + "::test_e_ensayo_hace_p6_en_rollback_y_no_sigue_con_p7"]),
    "E80": ("R6-F4", "el ensayo sigue con P7", PA,
            [('        if ensayo:  # 0.12.0', '        if False:  # 0.12.0')],
            [T47 + "::test_e_ensayo_hace_p6_en_rollback_y_no_sigue_con_p7"]),
    "E81": ("R6-F4", "el owner se escribe tambien fuera de ENV-DEV", PA,
            [('        if es_envdev(nombre):  # el owner de la carga', '        if True:  # el owner de la carga')],
            [T47 + "::test_e_el_owner_de_la_carga_solo_va_a_la_carpeta_privada_y_solo_en_envdev"]),
    "E82": ("R6-F4", "cualquier nombre se toma por ENV-DEV", PA,
            [('    return nombre.startswith("envdev_")', '    return True')],
            [T47 + "::test_e_el_nombre_envdev_usa_los_dsn_en_memoria_y_nunca_la_replica"]),
    "E83": ("R6-F4", "retirar roles no quita antes sus concesiones", PA,
            [('                c.execute(sql.SQL("DROP OWNED BY {}").format(sql.Identifier(rol)))\n', '')],
            [T47 + "::test_e_retirar_roles_borra_en_orden_o_deja_nologin_o_ausente"]),
    "E84": ("R6-F4", "retirar roles no deja NOLOGIN el que no se borra", PA,
            [('"ALTER ROLE {} NOLOGIN PASSWORD NULL"', '"SELECT {}"')],
            [T47 + "::test_e_retirar_roles_borra_en_orden_o_deja_nologin_o_ausente"]),
    "E85": ("R6-F4", "--ensayo admitido con cualquier accion", PA,
            [('    if a.ensayo and a.accion not in ("cargar", "cargar-envdev"):', '    if False:')],
            [T47 + "::test_e_cli_cargar_envdev_exige_hoja_y_ensayo_solo_con_cargar"]),
    "E86": ("R6-F4", "cargar-envdev admitido sin hoja", PA,
            [('    if a.accion in ("p5-efectiva", "cargar-envdev") and not a.decisiones_hoja:', '    if a.accion in ("p5-efectiva",) and not a.decisiones_hoja:')],
            [T47 + "::test_e_cli_cargar_envdev_exige_hoja_y_ensayo_solo_con_cargar"]),
    "E87": ("R6-F4", "cargar_envdev acepta un nombre que no es de ENV-DEV", PA,
            [('    if not es_envdev(nombre):\n        raise SystemExit(15)\n    adm =', '    if False:\n        raise SystemExit(15)\n    adm =')],
            [T47 + "::test_e_un_nombre_que_no_es_envdev_rehusa"]),
    "E88": ("R6-0355", "head_de_marcas acepta marcas incoherentes", PA,
            [("    if n == 0 or m != [True] * n + [False] * (len(m) - n):", "    if n == 0:")],
            [T48 + "::test_head_de_marcas_rehusa_marcas_incoherentes_o_ausentes"]),
    "E89": ("R6-0355", "head_de_marcas con desfase de uno", PA,
            [("    return NUM_HEAD_PRIMERA_MARCA - 1 + n", "    return NUM_HEAD_PRIMERA_MARCA + n")],
            [T48 + "::test_head_de_marcas_devuelve_el_head_del_prefijo"]),
    "E90": ("R6-0355", "la precondicion acepta cualquier head coherente (no solo el autorizado)", PA,
            [("head_de_marcas(marcas) == int(head_envdev())", "head_de_marcas(marcas) is not None")],
            [T48 + "::test_cargar_envdev_exige_que_el_head_fisico_sea_el_autorizado_del_bootstrap",
             T47 + "::test_e_comprobaciones_previas_rehusan_con_salida_16_antes_de_crear_roles"]),
    "E91": ("R6-0355", "la precondicion no exige superusuario", PA,
            [("    if not (sup and head_de_marcas(marcas)", "    if not (head_de_marcas(marcas)")],
            [T47 + "::test_e_comprobaciones_previas_rehusan_con_salida_16_antes_de_crear_roles"]),
    "E92": ("R6-0355", "la precondicion no exige base sin usuarios", PA,
            [("== int(head_envdev()) and sin_usuarios):", "== int(head_envdev())):")],
            [T47 + "::test_e_comprobaciones_previas_rehusan_con_salida_16_antes_de_crear_roles"]),
    "E93": ("R6-0355", "la marca de 0355 no exige ADMINISTRADOR", PA,
            [("AND pg_get_constraintdef(k.oid) LIKE '%ADMINISTRADOR%'),", "),")],
            [T48 + "::test_la_marca_de_cada_head_sale_de_la_migration_real"]),
    "E94": ("R6-0355", "la marca de 0356 ignora los triggers de invalidacion", PA,
            [("     OR EXISTS (SELECT 1 FROM pg_trigger t", "     OR FALSE AND EXISTS (SELECT 1 FROM pg_trigger t")],
            [T49 + "::test_db_solo_los_triggers_de_0356_dan_la_marca_de_0356"]),
    "E95": ("R6-0355", "la marca de 0356 ignora la funcion de invalidacion", PA,
            [("p.proname = 'fn_borrar_memo_cuadro_hipoteca')", "p.proname = 'fn_borrar_memo_cuadro_hipotecaX')")],
            [T49 + "::test_db_solo_la_funcion_de_0356_da_la_marca_de_0356"]),
    "E96": ("R6-0355", "la marca de 0353 apunta a otra columna", PA,
            [("column_name = 'asociada_vivienda'),", "column_name = 'asociada_viviendaX'),")],
            [T48 + "::test_db_la_replica_0356_da_las_marcas_de_0356"]),
    "E97": ("R6-0355", "la marca de 0354 apunta a otra funcion", PA,
            [("p.proname = 'fn_validar_cuadro_hipoteca'),\n    EXISTS (SELECT 1 FROM pg_constraint k", "p.proname = 'fn_validar_cuadro_hipotecaX'),\n    EXISTS (SELECT 1 FROM pg_constraint k")],
            [T48 + "::test_db_la_replica_0356_da_las_marcas_de_0356"]),
    "E98": ("R6-0355", "P7: 0354 con otro recuento de semillas", P7,
            [('"0354": 13, "0355"', '"0354": 12, "0355"')],
            [T48 + "::test_p7_semillas_derivadas_de_la_migration"]),
    "E99": ("R6-0355", "P7: 0355 con otro recuento de semillas", P7,
            [('"0354": 13, "0355": 13,', '"0354": 13, "0355": 12,')],
            [T48 + "::test_p7_semillas_derivadas_de_la_migration"]),
    "E100": ("R6-0355", "P9: 0354 con otra matriz de DELETE", P9,
             [('"0354": {**CONTRATO_ACL, "DELETE": 41},', '"0354": {**CONTRATO_ACL, "DELETE": 48},')],
             [T48 + "::test_p9_acl_derivada_del_contrato_del_runner"]),
    "E101": ("R6-0355", "P9: 0355 con otra matriz de DELETE", P9,
             [('"0355": {**CONTRATO_ACL, "DELETE": 41},', '"0355": {**CONTRATO_ACL, "DELETE": 48},')],
             [T48 + "::test_p9_acl_derivada_del_contrato_del_runner"]),
    "E102": ("R6-0355", "P5b: 0355 sin mapas declarados", P5B,
             [('for _h in ("0352", "0353", "0354", "0355", "0356"):', 'for _h in ("0352", "0353", "0354", "0356"):')],
             [T48 + "::test_los_heads_estan_declarados_en_p7_p5b_p9_y_runner", T48 + "::test_el_conjunto_de_heads_de_p7_p5b_p9_es_cerrado_e_incluye_0356"]),
    "E103": ("R6-0355", "P5b: el mapa de 0354 es un alias del de 0351", P5B,
             [('    RUNTIME_SIN_DELETE_POR_HEAD[_h] = set(RUNTIME_SIN_DELETE_POR_HEAD["0351"])', '    RUNTIME_SIN_DELETE_POR_HEAD[_h] = RUNTIME_SIN_DELETE_POR_HEAD["0351"]')],
             [T48 + "::test_p5b_mapas_no_son_alias_del_0351"]),
    "E104": ("R6-0355", "runner: CONTRATO_0354 con otro recuento de funciones", RCR,
             [('CONTRATO_0354 = {**CONTRATO_0353, "funciones": 34,', 'CONTRATO_0354 = {**CONTRATO_0353, "funciones": 33,')],
             [T48 + "::test_runner_declara_0354_y_0355_con_su_tests_exigidos"]),
    "E105": ("R6-0355", "runner: el contrato por defecto vuelve a 0353", RCR,
             [("CONTRATO_POR_DEFECTO = CONTRATO_0355", "CONTRATO_POR_DEFECTO = CONTRATO_0353")],
             [T48 + "::test_runner_declara_0354_y_0355_con_su_tests_exigidos"]),
    "E106": ("R6-0355", "runner: 0355 sin exigir test_050", RCR,
             [('"test_049_f06_01h_0354_garantias",\n             "test_050_f06_02_03_0355_roles_participante"),', '"test_049_f06_01h_0354_garantias"),')],
             [T48 + "::test_runner_declara_0354_y_0355_con_su_tests_exigidos"]),
    "E107": ("R6-0355", "runner: la huella h2 de 0355 igual a la de 0354", RCR,
             [('"0355": {\n        "h1_columnas":    "5139e53d2f4a86e66ce588c7b782bc74",\n        "h2_constraints": "261c2039f18d373cdb501c39d5a2facb",', '"0355": {\n        "h1_columnas":    "5139e53d2f4a86e66ce588c7b782bc74",\n        "h2_constraints": "f73b39056ab6c1ccfb1dfce92a40062b",')],
             [T48 + "::test_runner_huellas_0354_y_0355_solo_cambian_donde_toca"]),
    "E108": ("R6-0355", "runner: 0355 sin referencia D-111 exigida", RCR,
             [('"0353", "0354", "0355", "0356")\n', '"0353", "0354", "0356")\n')],
             [T48 + "::test_los_heads_estan_declarados_en_p7_p5b_p9_y_runner"]),
    "E109": ("R6-0355", "bootstrap: head autorizado 0354", BS,
             [('HEAD_AUTORIZADO_ENVDEV = "0356"', 'HEAD_AUTORIZADO_ENVDEV = "0354"')],
             [T44 + "::test_head_autorizado_vigente_es_0356"]),
    "E110": ("R6-0355", "bootstrap: head autorizado 0356", BS,
             [('HEAD_AUTORIZADO_ENVDEV = "0356"', 'HEAD_AUTORIZADO_ENVDEV = "0355"')],
             [T44 + "::test_head_autorizado_vigente_es_0356", T44 + "::test_repositorio_real_se_corta_en_el_head_autorizado"]),
    "E111": ("R6-0356", "P5b: 0356 sin mapas declarados", P5B,
             [('for _h in ("0352", "0353", "0354", "0355", "0356"):', 'for _h in ("0352", "0353", "0354", "0355"):')],
             [T49 + "::test_0356_esta_declarado_en_p7_p5b_p9_runner_y_bootstrap"]),
    "E112": ("R6-0356", "P7: 0356 con otro recuento de semillas", P7,
             [('"0356": 13}', '"0356": 12}')],
             [T49 + "::test_p7_semillas_0356_iguales_a_0355_porque_no_hay_dml"]),
    "E113": ("R6-0356", "P9: 0356 con otra matriz de DELETE", P9,
             [('"0356": {**CONTRATO_ACL, "DELETE": 41}}', '"0356": {**CONTRATO_ACL, "DELETE": 48}}')],
             [T49 + "::test_p9_acl_y_force_rls_0356"]),
    "E114": ("R6-0356", "runner: CONTRATO_0356 con otro recuento de funciones", RCR,
             [('"funciones": 35, "triggers_no_internos": 68}', '"funciones": 34, "triggers_no_internos": 68}')],
             [T49 + "::test_runner_contrato_0356_funciones_y_triggers_derivados_de_la_migration"]),
    "E115": ("R6-0356", "runner: CONTRATO_0356 con otro recuento de triggers", RCR,
             [('"funciones": 35, "triggers_no_internos": 68}', '"funciones": 35, "triggers_no_internos": 67}')],
             [T49 + "::test_runner_contrato_0356_funciones_y_triggers_derivados_de_la_migration"]),
    "E116": ("R6-0356", "runner: 0356 sin exigir test_051", RCR,
             [('"test_050_f06_02_03_0355_roles_participante",\n             "test_051_f06_t4_0356_g2_dedup"),', '"test_050_f06_02_03_0355_roles_participante"),')],
             [T49 + "::test_runner_tests_exigidos_0356_y_defecto_sin_cambio"]),
    "E117": ("R6-0356", "runner: la huella h5 de 0356 igual a la de 0355", RCR,
             [('"h5_triggers":    "e3673ef5513224a43985a14d7e696d3b",', '"h5_triggers":    "ec83234794da88cc77d5f9846ef67ae6",')],
             [T49 + "::test_runner_huellas_0356_solo_cambian_h5_h6_y_recuentos"]),
    "E118": ("R6-0356", "runner: la huella h6 de 0356 igual a la de 0355", RCR,
             [('"h6_funciones":   "0226a362fbc13e5130346ec5b0cec19b",', '"h6_funciones":   "8501af31d791fe5cfe5e7fb8c349b407",')],
             [T49 + "::test_runner_huellas_0356_solo_cambian_h5_h6_y_recuentos"]),
    "E119": ("R6-0356", "runner: recuentos de 0356 como los de 0355", RCR,
             [('"recuentos":      "788/655/287/82/68/35/1024/3",', '"recuentos":      "788/655/287/82/65/34/1024/3",')],
             [T49 + "::test_runner_huellas_0356_solo_cambian_h5_h6_y_recuentos"]),
    "E120": ("R6-0356", "runner: el contrato por defecto pasa a 0356", RCR,
             [("CONTRATO_POR_DEFECTO = CONTRATO_0355", "CONTRATO_POR_DEFECTO = CONTRATO_0356")],
             [T49 + "::test_runner_tests_exigidos_0356_y_defecto_sin_cambio", T48 + "::test_runner_declara_0354_y_0355_con_su_tests_exigidos"]),
    "E121": ("R6-0356", "la precondicion acepta 0355 (head menor que el autorizado)", PA,
             [("head_de_marcas(marcas) == int(head_envdev()) and sin_usuarios", "head_de_marcas(marcas) <= int(head_envdev()) and sin_usuarios")],
             [T47 + "::test_e_comprobaciones_previas_rehusan_con_salida_16_antes_de_crear_roles"]),
    "E122": ("R6-0356", "la precondicion acepta un head mayor que el autorizado", PA,
             [("head_de_marcas(marcas) == int(head_envdev()) and sin_usuarios", "head_de_marcas(marcas) >= int(head_envdev()) and sin_usuarios")],
             [T47 + "::test_e_comprobaciones_previas_rehusan_con_salida_16_antes_de_crear_roles"]),
    "E123": ("R6-0356", "la marca de 0356 se confunde con una marca de 0355", PA,
             [("(EXISTS (SELECT 1 FROM pg_proc p JOIN pg_namespace n ON n.oid = p.pronamespace\n             WHERE n.nspname = 'gapto' AND p.proname = 'fn_borrar_memo_cuadro_hipoteca')", "(EXISTS (SELECT 1 FROM pg_proc p JOIN pg_namespace n ON n.oid = p.pronamespace\n             WHERE n.nspname = 'gapto' AND p.proname = 'fn_validar_cuadro_hipoteca')")],
             [T48 + "::test_db_sin_las_marcas_de_0356_da_head_0355_y_se_revierte", T49 + "::test_db_la_replica_0356_da_head_0356_y_la_marca_sale_de_objetos_reales"]),
    "E125": ("R6-0356", "runner: 0356 sin referencia D-111 exigida", RCR,
             [('"0353", "0354", "0355", "0356")\n', '"0353", "0354", "0355")\n')],
             [T49 + "::test_0356_esta_declarado_en_p7_p5b_p9_runner_y_bootstrap"]),
    "E124": ("R6-0356", "runner: la huella h5 de 0356 no coincide con la replica (test_051 la contrasta)", RCR,
             [('"h5_triggers":    "e3673ef5513224a43985a14d7e696d3b",\n        "h6_funciones":', '"h5_triggers":    "e3673ef5513224a43985a14d7e696d3c",\n        "h6_funciones":')],
             ["tests/database/test_051_f06_t4_0356_g2_dedup.py::test_0356_huella_d111_current"]),
    # 1217p MAY-2: regla de capitalizacion de presentacion (17p-2)
    "E126": ("17P-MAY", "regla: tambien normaliza valores mixtos (deja de exigir entero en mayusculas)", PRE,
             [("    return sum(1 for c in v if c.isalpha()) >= 2 and v == v.upper()", "    return sum(1 for c in v if c.isalpha()) >= 2")],
             [T50 + "::test_valores_no_enteros_en_mayusculas_quedan_iguales"]),
    "E127": ("17P-MAY", "regla: los tokens con digitos pasan a minusculas (claves, contratos, matriculas)", PRE,
             [("    if any(c.isdigit() for c in tok):\n        return tok", "    if False:\n        return tok")],
             [T50 + "::test_formato_y_excepciones"]),
    "E128": ("17P-MAY", "regla: la tabla de excepciones se ignora (siglas y bancos a minusculas)", PRE,
             [("        canon = EXCEPCIONES.get(_clave_excepcion(r))", "        canon = None")],
             [T50 + "::test_formato_y_excepciones"]),
    "E129": ("17P-MAY", "regla: la sigla BBVA pierde su forma canonica", PRE,
             [('"BBVA": "BBVA", "ING"', '"BBVA": "Bbva", "ING"')],
             [T50 + "::test_formato_y_excepciones"]),
    "E130": ("17P-MAY", "regla: la primera palabra no recibe la inicial en mayuscula", PRE,
             [("partes.append(piece[:1].upper() + piece[1:] if (primera and inicial) else piece)", "partes.append(piece)")],
             [T50 + "::test_formato_y_excepciones", T50 + "::test_idempotente"]),
    "E131": ("17P-MAY", "regla: el modo palabras no capitaliza cada palabra", PRE,
             [('salida.append(_token(t, inicial or (modo == "palabras" and t.lower() not in PARTICULAS)))', "salida.append(_token(t, inicial))")],
             [T50 + "::test_modo_palabras_solo_si_se_pide"]),
    "E132": ("17P-MAY", "normalizar_dataset: no detecta colision de claves unicas", PRE,
             [("            if kk in vistas and vistas[kk] != fid:", "            if False:")],
             [T50 + "::test_colision_en_clave_unica_falla_cerrado"]),
    "E133": ("17P-MAY", "alcance: cuentas.nombre sale de las columnas de presentacion", PRE,
             [('("terceros", "notas"), ("cuentas", "nombre"),', '("terceros", "notas"),')],
             [T50 + "::test_columnas_de_presentacion_sin_claves_ni_enumerados"]),
    "E134": ("17P-MAY", "P5: la regla no se aplica al dataset (interruptor ignorado)", P5,
             [("    if NORMALIZAR_PRESENTACION_17P:\n        ds.trazabilidad", "    if False:\n        ds.trazabilidad")],
             [T50 + "::test_p5_interruptor_y_solo_presentacion"]),
    "E135": ("17P-MAY", "P5: un residual en mayusculas no justificado no falla cerrado", P5,
             [("    if malos:\n        raise ErrorP5(\"S10_PRESENTACION_RESIDUAL\"", "    if False:\n        raise ErrorP5(\"S10_PRESENTACION_RESIDUAL\"")],
             [T50 + "::test_p5_residual_no_justificado_falla_cerrado"]),
    "E136": ("17P-MAY", "normalizar_dataset: calcula el valor pero no lo escribe en la fila", PRE,
             [("                f[col] = n\n", "                f[col] = v\n")],
             [T50 + "::test_normalizar_dataset_agregados_in_situ_e_idempotente", T50 + "::test_p5_interruptor_y_solo_presentacion"]),
    "E137": ("17P-MAY", "alcance: un enumerado (hechos_financieros.estado) entra en las columnas de presentacion", PRE,
             [('("hechos_financieros", "notas"), ("hecho_efectos", "descripcion"),', '("hechos_financieros", "notas"), ("hechos_financieros", "estado"), ("hecho_efectos", "descripcion"),')],
             [T50 + "::test_columnas_de_presentacion_sin_claves_ni_enumerados"]),
    "E138": ("17R-MAY", "modo palabras: las palabras de union tambien llevan inicial", PRE,
             [('inicial or (modo == "palabras" and t.lower() not in PARTICULAS)', 'inicial or modo == "palabras"')],
             [T50 + "::test_modo_palabras_solo_si_se_pide"]),
    "E139": ("17R2-MAY-B", "variante B: solo terceros.nombre queda en modo palabras", PRE,
             [('CAMPOS_MODO_PALABRAS: tuple = CAMPOS_PRESENTACION  # VARIANTE B', 'CAMPOS_MODO_PALABRAS: tuple = (("terceros", "nombre"),)  # VARIANTE B')],
             [T50 + "::test_todos_los_campos_usan_modo_palabras_variante_b"]),
    "E140": ("17R2-MAY-B", "variante B: normalizar_dataset ignora el modo por columna (todo en modo frase)", PRE,
             [('modo = "palabras" if (tabla, col) in CAMPOS_MODO_PALABRAS else "frase"', 'modo = "frase"')],
             [T50 + "::test_todos_los_campos_usan_modo_palabras_variante_b"]),
    "E141": ("17R2-MAY-B", "variante B: las columnas de concepto quedan fuera del modo palabras", PRE,
             [('CAMPOS_MODO_PALABRAS: tuple = CAMPOS_PRESENTACION  # VARIANTE B', 'CAMPOS_MODO_PALABRAS: tuple = tuple(c for c in CAMPOS_PRESENTACION if c[1] != "concepto")  # VARIANTE B')],
             [T50 + "::test_todos_los_campos_usan_modo_palabras_variante_b"]),
    "E145": ("17T-MAYB2", "B2: el filtro de texto libre no se aplica (las notas entran en las columnas de presentacion)", PRE,
             [("CAMPOS_PRESENTACION = tuple(c for c in _CAMPOS_CANDIDATOS if c not in COLUMNAS_TEXTO_LIBRE)", "CAMPOS_PRESENTACION = _CAMPOS_CANDIDATOS")],
             [T50 + "::test_b2_columnas_de_texto_libre_no_se_tocan_y_resto_si", T50 + "::test_todos_los_campos_usan_modo_palabras_variante_b"]),
    "E146": ("17T-MAYB2", "B2: hechos_financieros.notas sale de las columnas de texto libre (se capitaliza)", PRE,
             [('("contextos", "notas"), ("hechos_financieros", "notas"),\n    ("hecho_efectos", "descripcion"),', '("contextos", "notas"),\n    ("hecho_efectos", "descripcion"),')],
             [T50 + "::test_b2_columnas_de_texto_libre_no_se_tocan_y_resto_si"]),
    "E147": ("17T-MAYB2", "B2: movimientos_tesoreria.descripcion sale de las columnas de texto libre", PRE,
             [('("movimientos_tesoreria", "descripcion"),\n    ("transferencias", "notas"),', '("transferencias", "notas"),')],
             [T50 + "::test_b2_columnas_de_texto_libre_no_se_tocan_y_resto_si"]),
    "E148": ("17T-MAYB2", "B2: terceros.notas sale de las columnas de texto libre", PRE,
             [('COLUMNAS_TEXTO_LIBRE = (\n    ("terceros", "notas"), ', 'COLUMNAS_TEXTO_LIBRE = (\n    ')],
             [T50 + "::test_b2_columnas_de_texto_libre_no_se_tocan_y_resto_si", T50 + "::test_todos_los_campos_usan_modo_palabras_variante_b"]),
    "E149": ("17T-MAYB2", "B2: direcciones.observaciones sale de las columnas de texto libre", PRE,
             [('("direcciones", "observaciones"), ("propiedades", "notas"), ("financiaciones", "notas"),\n    ("derechos', '("propiedades", "notas"), ("financiaciones", "notas"),\n    ("derechos')],
             [T50 + "::test_b2_columnas_de_texto_libre_no_se_tocan_y_resto_si"]),
    "E150": ("17T-MAYB2", "B2: hecho_efectos.descripcion y cierres_mensuales.notas salen de las columnas de texto libre", PRE,
             [('("hecho_efectos", "descripcion"), ("hecho_relaciones", "notas"), ("movimientos', '("hecho_relaciones", "notas"), ("movimientos'),
              ('("presupuesto_lineas", "notas"), ("cierres_mensuales", "notas"),\n)\nCAMPOS_PRESENTACION', '("presupuesto_lineas", "notas"),\n)\nCAMPOS_PRESENTACION')],
             [T50 + "::test_b2_columnas_de_texto_libre_no_se_tocan_y_resto_si"]),
    "E144": ("17R2-MAY-B", "variante B: un token con barra o guion lleva inicial en todas sus rachas", PRE,
             [("            partes.append(piece[:1].upper() + piece[1:] if (primera and inicial) else piece)", "            partes.append(piece[:1].upper() + piece[1:] if inicial else piece)")],
             [T50 + "::test_variante_b_guion_barra_y_tokens_especiales"]),
    "E143": ("17S-MAY", "particulas: 'por' sale de las palabras de union (17s)", PRE,
             [('"con", "por", "para", "sin"})', '"con", "para", "sin"})')],
             [T50 + "::test_modo_palabras_solo_si_se_pide"]),
    "E142": ("17R-MAY", "particulas: 'de' sale de las palabras de union", PRE,
             [('frozenset({"de", "del",', 'frozenset({"del",')],
             [T50 + "::test_modo_palabras_solo_si_se_pide"]),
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
    rc, res = _pytest([T45, T46, T47, T48, T49, T50])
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
