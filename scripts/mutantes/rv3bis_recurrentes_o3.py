#!/usr/bin/env python3
# ============================================================
# GAPTO MOBILE 2027
# Fichero: rv3bis_recurrentes_o3.py
# Ruta: scripts/mutantes/rv3bis_recurrentes_o3.py
# Descripcion: Arnes de mutacion de la RECONSTRUCCION DE RECURRENTES (RV3-D007, 17ag O3; mandato RECURRENTES_O3 F3,
#   F06-93). ARNES NUEVO (no modifica rv3_p5.py ni ningun arnes N1 existente). Cada mutante es un texto exacto (debe
#   aparecer UNA vez) y sus tests DISCRIMINANTES; esta MUERTO solo si cae alguno. Ficheros mutados:
#   rv3bis_recurrentes_o3.py (nucleo puro: signo, ancla, recorte, tope inferior, corte, omisiones, contador,
#   periodicidad), rv3bis_p5_transformacion.py (integracion: marca, importe vigente, estimado, guardas, doble conteo,
#   exclusion de naturalezas, atribucion, idempotencia, R02) y rv3bis_o3_p7_p8.py (reglas P8 nuevas e integridad P7).
#   Mismas garantias que rv3bis_exclusiones.py: JOURNAL fuera del repositorio antes del primer byte mutado,
#   restauracion verificada por SHA-256 y diff del arbol igual al de antes de empezar; si un journal anterior sigue en
#   pie restaura, verifica y ABORTA. Tests en serie. Sin datos reales ni base de datos (tests de tests/migration sin
#   laboratorio; GAPTO_RV3_IMPORT_URL no hace falta).
# Uso:
#   python -X utf8 -I scripts/mutantes/rv3bis_recurrentes_o3.py [--journal RUTA] [--salida RUTA.json] [N01 P05 ...]
# Version: 0.1.1 -- F06 1220 RECON [SIN-ID] (hallazgo I8-01): el mutante P05 anclaba una linea que RENT (y RECON) repiten en P5 y quedaba NO APLICABLE
#   (3 coincidencias); ahora ancla la linea de O3 con su comentario final y la sentencia `raise` de S9_O3_OCURRENCIA_FUERA_DE_VENTANA (1 coincidencia).
# Version: 0.1.0 -- F06 1220 O3 F3 (RV3-D007).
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
NU = "scripts/migration_v3/rv3bis_recurrentes_o3.py"
P5F = "scripts/migration_v3/rv3bis_p5_transformacion.py"
R78 = "scripts/migration_v3/rv3bis_o3_p7_p8.py"
T60 = "tests/migration/test_rv3_060_o3_proyeccion_pura.py"
T61 = "tests/migration/test_rv3_061_o3_recurrentes_p5.py"
T62 = "tests/migration/test_rv3_062_o3_p7_p8.py"
JOURNAL = RAIZ.parent / f"{RAIZ.name}_mutantes_rv3bis_recurrentes_o3.journal.json"
A, B, C = T60 + "::", T61 + "::", T62 + "::"

# id: (garantia, descripcion, fichero, [(texto exacto, reemplazo)], tests discriminantes)
MUTANTES = {
    # ---------------------------------------------------------------- nucleo puro
    "N01": ("signo", "la proyeccion avanza en lugar de retroceder", NU,
            [("[desplazar_meses(ultima, -k * intervalo) for k in range(n)]", "[desplazar_meses(ultima, k * intervalo) for k in range(n)]")],
            [A + "test_caso_de_la_decision_ultimo_1202_y_8_cobros_mensual"]),
    "N02": ("ancla", "la proyeccion encadena desde la ocurrencia anterior (deriva 31 -> 28 -> 28)", NU,
            [("    return [desplazar_meses(ultima, -k * intervalo) for k in range(n)]",
              "    out, f = [], ultima\n    for _ in range(n):\n        out.append(f)\n        f = desplazar_meses(f, -intervalo)\n    return out")],
            [A + "test_la_ocurrencia_k_se_calcula_desde_el_ancla_y_no_desde_la_anterior"]),
    "N03": ("recorte", "el dia no se recorta al ultimo dia del mes", NU,
            [("min(ancla.day, calendar.monthrange(anio, mes)[1])", "ancla.day")],
            [A + "test_la_ocurrencia_k_se_calcula_desde_el_ancla_y_no_desde_la_anterior"]),
    "N04": ("recorte", "el dia se recorta siempre a 28", NU,
            [("min(ancla.day, calendar.monthrange(anio, mes)[1])", "min(ancla.day, 28)")],
            [A + "test_febrero_bisiesto_conserva_el_29", A + "test_dia_ordinal_30_en_meses_de_30_dias_no_se_recorta"]),
    "N05": ("tope inferior", "no hay tope inferior en la fecha de inicio", NU,
            [("    n = min(cont, caben(ini, ult, intervalo))", "    n = cont")],
            [A + "test_contador_mayor_que_lo_que_cabe_se_corta_en_el_inicio_y_registra_el_exceso"]),
    "N06": ("tope inferior", "la ocurrencia del dia exacto de inicio se pierde", NU,
            [("    while desplazar_meses(ultima, -n * intervalo) >= inicio:", "    while desplazar_meses(ultima, -n * intervalo) > inicio:")],
            [A + "test_la_ocurrencia_del_dia_exacto_de_inicio_se_genera_pero_no_la_anterior"]),
    "N07": ("exceso", "el exceso del contador no se registra", NU,
            [("    return Decision(RECONSTRUIR, [], fechas, cont, esp, cont - n, recortes)", "    return Decision(RECONSTRUIR, [], fechas, cont, esp, 0, recortes)")],
            [A + "test_contador_mayor_que_lo_que_cabe_se_corta_en_el_inicio_y_registra_el_exceso"]),
    "N08": ("corte", "la ultima fecha igual al corte se rechaza", NU,
            [("    elif ult > cor:", "    elif ult >= cor:")],
            [A + "test_el_ultimo_dia_puede_coincidir_con_el_corte_y_ninguna_supera_el_corte"]),
    "N09": ("corte", "la ultima fecha posterior al corte se admite", NU,
            [("    elif ult > cor:", "    elif False:")],
            [A + "test_ultima_fecha_posterior_al_corte_no_se_reconstruye"]),
    "N10": ("omision", "las omisiones no excluyen la regla", NU,
            [("    if omitidos is not None and omitidos != 0:", "    if False:")],
            [A + "test_con_omisiones_no_se_reconstruye_y_la_omision_nunca_es_hecho"]),
    "N11": ("contador", "un contador menor que lo esperado se reconstruye", NU,
            [("        if cont < esp:  # los motivos solapan", "        if False:  # los motivos solapan")],
            [A + "test_contador_menor_que_lo_esperado_es_ambigua_y_se_lista"]),
    "N12": ("contador", "un contador igual a lo esperado se considera ambiguo", NU,
            [("        if cont < esp:  # los motivos solapan", "        if cont <= esp:  # los motivos solapan")],
            [A + "test_caso_de_la_decision_ultimo_1202_y_8_cobros_mensual"]),
    "N13": ("contador", "el contador cero se admite", NU,
            [("    if cont is None or cont <= 0:", "    if cont is None:")],
            [A + "test_sin_contador_valido_o_contador_cero_no_se_reconstruye"]),
    "N14": ("periodicidad", "se admite una periodicidad no declarada (trimestral)", NU,
            [('INTERVALO_MESES = {"MENSUAL": 1, "SEMESTRAL": 6, "ANUAL": 12}', 'INTERVALO_MESES = {"MENSUAL": 1, "SEMESTRAL": 6, "ANUAL": 12, "TRIMESTRAL": 3}')],
            [A + "test_periodicidad_no_soportada_aborta"]),
    "N15": ("periodicidad", "el semestre dura 5 meses", NU,
            [('"SEMESTRAL": 6', '"SEMESTRAL": 5')],
            [A + "test_semestral_con_contador_que_cuadra_y_con_uno_solo"]),
    "N16": ("inicio", "el inicio posterior a la ultima fecha no excluye", NU,
            [("    if ult is not None and ini is not None and ini > ult:", "    if False:")],
            [A + "test_inicio_posterior_a_la_ultima_fecha_no_se_reconstruye"]),
    "N17": ("sin ultima", "la regla sin ultima fecha no se marca", NU,
            [("    if ult is None:\n        motivos.append(M_SIN_ULTIMA)", "    if False:\n        motivos.append(M_SIN_ULTIMA)")],
            [A + "test_sin_ultima_fecha_no_se_reconstruye"]),
    "N18": ("esperadas", "esperadas ignora el intervalo", NU,
            [("    return meses_entre(inicio, ultima) // intervalo + 1 if ultima >= inicio else 0", "    return meses_entre(inicio, ultima) + 1 if ultima >= inicio else 0")],
            [A + "test_esperadas_semestral_anual_y_mensual"]),
    "N19": ("proyeccion", "una proyeccion con intervalo cero no falla cerrado", NU,
            [("    if n < 0 or intervalo <= 0:", "    if n < 0:")],
            [A + "test_proyeccion_invalida_aborta"]),
    # ---------------------------------------------------------------- integracion en P5
    "P01": ("marca", "el mapeo del hecho no lleva el codigo de inferido", P5F,
            [('"tipo_mapping": "DIVIDIDO", "transformacion_codigo": f"{RECURRENTES_O3.CODIGO_TRANSFORMACION}.{tabla}.{rol}",',
              '"tipo_mapping": "DIVIDIDO", "transformacion_codigo": f"RV3_P5.{tabla}.{rol}",')],
            [B + "test_marca_de_inferido_en_el_100_por_100_de_los_hechos_creados"]),
    "P02": ("marca", "el mapeo lleva la version del P5 y no la de la marca", P5F,
            [('"transformacion_version": RECURRENTES_O3.VERSION_TRANSFORMACION,', '"transformacion_version": VERSION,')],
            [B + "test_marca_de_inferido_en_el_100_por_100_de_los_hechos_creados"]),
    "P03": ("importe", "el importe no es el vigente de la regla", P5F,
            [('        imp = Decimal(str(v["importe_fijo"]))\n        presup', '        imp = Decimal(str(v["importe_fijo"])) + 1\n        presup')],
            [B + "test_importe_vigente_de_la_regla_para_todas_las_ocurrencias_y_total_estimado_agregado"]),
    "P04": ("estimado", "la nota no declara el importe como ESTIMADO", P5F,
            [('f"ESTIMADO; sin tesoreria.")', 'f"sin tesoreria.")')],
            [B + "test_marca_de_inferido_en_el_100_por_100_de_los_hechos_creados"]),
    "P05": ("corte", "se desactiva la guarda de corte y seguimiento", P5F,
            [("            if fecha > CORTE_D or fecha >= FECHA_INICIO_LEDGER:  # nunca posterior al corte ni dentro del seguimiento\n"
              "                raise ErrorP5(\"S9_O3_OCURRENCIA_FUERA_DE_VENTANA\"",
              "            if False:  # nunca posterior al corte ni dentro del seguimiento\n"
              "                raise ErrorP5(\"S9_O3_OCURRENCIA_FUERA_DE_VENTANA\"")],
            [B + "test_guarda_defensiva_aborta_si_el_corte_invadiera_el_seguimiento"]),
    "P06": ("unicidad", "se desactiva la guarda (regla, fecha) duplicada", P5F,
            [("            if (rid, fecha) in vistos:", "            if False:")],
            [B + "test_guarda_de_unicidad_regla_fecha_aborta_si_la_proyeccion_repite_una_fecha"]),
    "P07": ("doble conteo", "se desactiva la guardia de doble conteo", P5F,
            [('            if tipo == "GASTO" and any(abs((fecha_d - x).days) <= TOLERANCIA_DOBLE_CONTEO_DIAS',
              '            if False and any(abs((fecha_d - x).days) <= TOLERANCIA_DOBLE_CONTEO_DIAS')],
            [B + "test_cotidiano_coincidente_en_menos_de_3_dias_evita_la_ocurrencia"]),
    "P08": ("doble conteo", "la tolerancia es exclusiva (<3 dias)", P5F,
            [("(fecha_d - x).days) <= TOLERANCIA_DOBLE_CONTEO_DIAS", "(fecha_d - x).days) < TOLERANCIA_DOBLE_CONTEO_DIAS")],
            [B + "test_tolerancia_de_doble_conteo_es_de_3_dias_inclusive"]),
    "P09": ("doble conteo", "la clave ignora el tercero del cotidiano", P5F,
            [('idx.get((v["tercero_id"], cat, imp), [])', 'idx.get((None, cat, imp), [])')],
            [B + "test_cotidiano_coincidente_en_menos_de_3_dias_evita_la_ocurrencia"]),
    "P10": ("exclusion", "una regla que no es gasto ni ingreso (transferencia, derecho) genera hechos", P5F,
            [('        if tipo not in ("GASTO", "INGRESO") or regla["entidad_origen_id"] in ds.filas["derechos_obligaciones_financieras"]:',
              '        if False:')],
            [B + "test_transferencia_a_ahorro_y_regla_pendiente_no_generan"]),
    "P11": ("omision", "P5 ignora omitido_count", P5F,
            [("        omitidos = int(omi.valor) if omi.estado == fu.CONOCIDO and omi.valor is not None else None", "        omitidos = None")],
            [B + "test_la_omision_nunca_es_hecho_ni_se_compensa", B + "test_reglas_no_reconstruidas_con_su_motivo_y_sin_hechos"]),
    "P12": ("R02", "leer el contador lo registra como consumido", P5F,
            [("        cnt = _celda_sin_traza(co, CONTADOR_O3[co], f, ctx)", "        cnt = _celda(co, CONTADOR_O3[co], f, ctx)")],
            [C + "test_leer_el_contador_para_decidir_no_lo_registra_como_consumido"]),
    "P13": ("categoria", "un ingreso sin categoria genera hecho", P5F,
            [('        if tipo == "INGRESO" and cat is None:', "        if False:")],
            [B + "test_regla_ingreso_sin_categoria_no_se_reconstruye"]),
    "P14": ("atribucion", "la vivienda compartida sin decision se reconstruye", P5F,
            [("        if viv and modo_viv is None and not _participacion_entidad_self_100(ds, viv):", "        if False:")],
            [B + "test_regla_con_vivienda_compartida_sin_decision_no_se_reconstruye"]),
    "P15": ("atribucion", "la atribucion por participacion no se aplica", P5F,
            [('            if tipo == "INGRESO" or not viv or modo_viv == "SELF_100" or modo_viv is None:', "            if True:")],
            [B + "test_vivienda_con_atribucion_por_participacion_reparte_el_importe"]),
    "P16": ("idempotencia", "los ids dependen del orden de generacion y no de la fecha", P5F,
            [('            tag = f"o3.{fecha}"', '            tag = f"o3.{generadas}"')],
            [B + "test_los_ids_dependen_de_la_fecha_y_no_del_contador"]),
    "P17": ("R02", "la clase MATERIALIZADO_INFERIDO no se aplica", P5F,
            [('            if f"{c}.{col}" in ds.trazabilidad.get("o3_campos_materializados", ()):', "            if False:")],
            [C + "test_r02_los_contadores_pasan_a_materializado_inferido_solo_si_materializaron"]),
    "P18": ("interruptor", "el interruptor no apaga la reconstruccion", P5F,
            [("    if RECONSTRUCCION_O3_ACTIVA and DOMINIO_5_ACTIVO and DOMINIO_6_ACTIVO:", "    if DOMINIO_5_ACTIVO and DOMINIO_6_ACTIVO:")],
            [B + "test_con_el_interruptor_apagado_no_hay_hechos_inferidos_ni_traza"]),
    "P19": ("etiqueta", "los hechos inferidos no llevan la etiqueta", P5F,
            [('            ds.add("hecho_etiquetas", {"id": lid, "hecho_id": hid, "etiqueta_id": eti}, natural=(hid, eti))\n'
              '            _mapear_inferido(ds, co, cl, "hecho_etiquetas", lid, f"reconstruido.{tag}", f"17ag inferido {fecha}")',
              '            pass')],
            [B + "test_la_etiqueta_reconstruido_v3_se_une_a_cada_hecho_inferido"]),
    "P20": ("corte", "P5 pasa un corte lejano a la decision", P5F,
            [('d = O3.decidir(per, v["vigente_desde"], ult, contador, omitidos, CORTE_D)', 'd = O3.decidir(per, v["vigente_desde"], ult, contador, omitidos, "2099-12-31")')],
            [B + "test_ultima_fecha_posterior_al_corte_no_genera_y_queda_listada"]),
    "P21": ("tesoreria", "el hecho inferido crea una aportacion de pago (tesoreria)", P5F,
            [('            generadas += 1\n            res["por_tipo"]', '            ds.add("hecho_movimientos_tesoreria", {"id": hid, "hecho_id": hid, "movimiento_id": hid})\n            generadas += 1\n            res["por_tipo"]')],
            [B + "test_no_crea_tesoreria_ni_toca_saldos_ni_apertura"]),
    "P22": ("ledger", "la regla reconstruida no se registra en el ledger", P5F,
            [('        ds.ledger.append({"regla": "O3-RECON", "origen": f"{co}/{cl}", "destino": rid, "periodicidad": per,', '        ds.ledger.append({"regla": "O3-X", "origen": f"{co}/{cl}", "destino": rid, "periodicidad": per,')],
            [B + "test_el_ledger_declara_cada_regla_con_sus_recuentos_y_lo_estimado"]),
    "P23": ("exceso", "el exceso del contador no se acumula en el resumen", P5F,
            [('        res["descartadas_anteriores_al_inicio"] += d.descartadas_anteriores_al_inicio', '        res["descartadas_anteriores_al_inicio"] += 0')],
            [B + "test_contador_mayor_que_lo_que_cabe_genera_hasta_el_inicio_y_registra_el_exceso"]),
    # ---------------------------------------------------------------- P7 / P8
    "Q01": ("R27", "R27 no comprueba el corte", R78,
            [('        if _f(h["fecha_hecho"]) > _f(corte) or _f(h["fecha_hecho"]) >= _f(inicio_ledger):', "        if False:")],
            [C + "test_r27_detecta_el_hecho_posterior_al_corte_o_en_seguimiento"]),
    "Q02": ("R27", "R27 no comprueba la tesoreria", R78,
            [("        if hid in con_mov:", "        if False:")],
            [C + "test_r27_detecta_tesoreria_en_un_inferido"]),
    "Q03": ("R27", "R27 no exige ESTIMADO", R78,
            [('        if "ESTIMADO" not in str(h["notas"] or ""):', "        if False:")],
            [C + "test_r27_detecta_falta_de_estimado_etiqueta_atribucion_y_tipo"]),
    "Q04": ("R27", "R27 no exige la etiqueta", R78,
            [("        if hid not in con_etq:", "        if False:")],
            [C + "test_r27_detecta_falta_de_estimado_etiqueta_atribucion_y_tipo"]),
    "Q05": ("R27", "R27 no comprueba la atribucion", R78,
            [('            if not ats or sum(_d(a["importe_atribuido"]) for a in ats) != _d(efs[0]["importe_delta"]):', "            if False:")],
            [C + "test_r27_detecta_falta_de_estimado_etiqueta_atribucion_y_tipo"]),
    "Q06": ("R27", "R27 no comprueba el tipo", R78,
            [('        if str(h["tipo_hecho_id"]) not in (str(tipos_hecho["GASTO"]), str(tipos_hecho["INGRESO"])):', "        if False:")],
            [C + "test_r27_detecta_falta_de_estimado_etiqueta_atribucion_y_tipo"]),
    "Q07": ("R27", "R27 no cruza marca y nota", R78,
            [("    if set(inf) != con_nota:", "    if False:")],
            [C + "test_r27_detecta_hecho_inferido_sin_marca_o_nota"]),
    "Q08": ("R27", "R27 no vigila la version de la marca", R78,
            [("    if len(versiones_mapeo) > 1:", "    if False:")],
            [C + "test_r27_detecta_una_version_de_marca_distinta"]),
    "Q09": ("R28", "R28 no cuenta los pares duplicados", R78,
            [("    duplicados = sum(1 for n in pares.values() if n > 1)", "    duplicados = 0")],
            [C + "test_r28_detecta_un_par_regla_fecha_duplicado"]),
    "Q10": ("R28", "R28 no detecta el doble conteo", R78,
            [("    dobles = 0\n    for hid in inf:", "    dobles = 0\n    for hid in []:")],
            [C + "test_r28_detecta_doble_conteo_con_un_cotidiano_real"]),
    "Q11": ("R28", "la tolerancia de R28 es exclusiva", R78,
            [("H[hid][\"fecha_hecho\"]) - x).days) <= TOLERANCIA_DIAS", "H[hid][\"fecha_hecho\"]) - x).days) < TOLERANCIA_DIAS")],
            [C + "test_r28_tolerancia_de_3_dias_inclusive"]),
    "Q12": ("R28", "el estado de R28 ignora el doble conteo", R78,
            [('              PASS if not duplicados and not dobles else FAIL,', '              PASS if not duplicados else FAIL,')],
            [C + "test_r28_detecta_doble_conteo_con_un_cotidiano_real"]),
    "Q13": ("R29", "R29 pasa a FAIL ante un delta (debe ser informativo)", R78,
            [("              DELTA if supera else PASS,", "              FAIL if supera else PASS,")],
            [C + "test_r29_es_informativo_y_nunca_fail"]),
    "Q14": ("R17", "R17 no exige efectos en los inferidos", R78,
            [("    sin = [h for h in inf if not efectos.get(h)]", "    sin = []")],
            [C + "test_r17_falla_si_un_hecho_inferido_pierde_su_efecto"]),
    "Q15": ("marca", "la marca se busca con otro prefijo", R78,
            [('                str(m["transformacion_codigo"] or "").startswith(O3.CODIGO_TRANSFORMACION):\n            out[',
              '                str(m["transformacion_codigo"] or "").startswith("OTRO"):\n            out[')],
            [C + "test_reglas_nuevas_pasan_sobre_el_dataset_de_p5", C + "test_r17_desglose_separa_inferidos_de_reales"]),
    "Q16": ("P7", "P7 no comprueba el origen del hecho inferido", R78,
            [("        if o not in ro:", "        if False:")],
            [C + "test_p7_integridad_sana_y_detecta_huerfanos_y_marcas_inconsistentes"]),
    "Q17": ("P7", "P7 no vigila la marca de los hijos", R78,
            [('            if (hid in inf) != ((tabla, str(x["id"])) in marcados):', "            if False:")],
            [C + "test_p7_integridad_sana_y_detecta_huerfanos_y_marcas_inconsistentes"]),
    "Q18": ("P7", "P7 no detecta hijos huerfanos", R78,
            [("            if hid is None or hid not in H:", "            if False:")],
            [C + "test_p7_integridad_sana_y_detecta_huerfanos_y_marcas_inconsistentes"]),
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
    rc, res = _pytest([T60, T61, T62])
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
