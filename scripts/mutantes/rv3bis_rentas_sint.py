#!/usr/bin/env python3
# ============================================================
# GAPTO MOBILE 2027
# Fichero: rv3bis_rentas_sint.py
# Ruta: scripts/mutantes/rv3bis_rentas_sint.py
# Descripcion: Arnes de mutacion de las RENTAS SINTETICAS DE CONTRATO (decisiones 17aw/17ax, marcador
#   RV3BIS_P5.17AW-RENTAS_SINT, interruptor RENTAS_SINTETICAS_ACTIVA; mandato N1 I8-01 + MANT rentas). ARNES NUEVO (no
#   modifica ningun arnes existente). Cada mutante es un texto exacto (debe aparecer UNA vez) y sus tests DISCRIMINANTES; esta
#   MUERTO solo si cae alguno. Ficheros mutados: rv3bis_rentas_sint.py (nucleo puro: dia 5, 12 meses, bandas 450-950 /
#   250-450, paso 25, hash del id de contrato, ventana de fechas, reparto, marca, etiqueta), rv3bis_p5_transformacion.py
#   (integracion: interruptor, exclusiones, doble conteo, atribucion, sin tesoreria ni tercero, marca, etiqueta, guardas) y
#   rv3bis_rentas_p7_p8.py (reglas RS-R27/RS-R28 y P7). Mismas garantias que rv3bis_recurrentes_o3.py: JOURNAL fuera del
#   repositorio antes del primer byte mutado, restauracion verificada por SHA-256 y diff del arbol igual al de antes de
#   empezar; si un journal anterior sigue en pie restaura, verifica y ABORTA. Tests en serie. Sin datos reales ni base de datos
#   (tests de tests/migration sin laboratorio; GAPTO_RV3_IMPORT_URL no hace falta).  MUERTO exige rc=1 de pytest (un error de coleccion o de uso no cuenta como muerte).
# Uso:
#   python -X utf8 -I scripts/mutantes/rv3bis_rentas_sint.py [--journal RUTA] [--salida RUTA.json] [N01 S05 ...]
# Version: 0.1.0 -- F06 1221 N1 [SIN-ID] (MANT rentas, 17aw/17ax; aplicado por 17ao).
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
NU = "scripts/migration_v3/rv3bis_rentas_sint.py"
P5F = "scripts/migration_v3/rv3bis_p5_transformacion.py"
R78 = "scripts/migration_v3/rv3bis_rentas_p7_p8.py"
T70 = "tests/migration/test_rv3_070_rentas_sint_nucleo.py"
T71 = "tests/migration/test_rv3_071_rentas_sint_p5.py"
T72 = "tests/migration/test_rv3_072_rentas_sint_p7_p8.py"
T73 = "tests/migration/test_rv3_073_rentas_sint_gancho_p8_efectivo.py"
T74 = "tests/migration/test_rv3_074_rentas_sint_guardas.py"
JOURNAL = RAIZ.parent / f"{RAIZ.name}_mutantes_rv3bis_rentas_sint.journal.json"
A, B, C, G = T70 + "::", T71 + "::", T72 + "::", T74 + "::"

# id: (garantia, descripcion, fichero, [(texto exacto, reemplazo)], tests discriminantes)
MUTANTES = {
    # ---------------------------------------------------------------- nucleo puro
    "N01": ("calendario", "el cobro cae el dia 6 y no el 5", NU,
            [("DIA_COBRO = 5", "DIA_COBRO = 6")],
            [A + "test_constantes_de_la_decision_17ax", A + "test_doce_meses_hasta_el_corte_dia_5"]),
    "N02": ("calendario", "la ventana es de 13 meses y no de 12", NU,
            [("MESES_MAXIMOS = 12", "MESES_MAXIMOS = 13")],
            [A + "test_doce_meses_hasta_el_corte_dia_5", A + "test_ventana_cruza_de_anio"]),
    "N03": ("banda", "el paso de la banda es de 50 EUR y no de 25", NU,
            [("PASO = 25", "PASO = 50")],
            [A + "test_importes_en_la_banda_en_pasos_de_25_y_cubren_la_banda"]),
    "N04": ("banda", "la banda de vivienda llega a 900 y no a 950", NU,
            [('"ALQUILER_VIVIENDA": (450, 950)', '"ALQUILER_VIVIENDA": (450, 900)')],
            [A + "test_constantes_de_la_decision_17ax"]),
    "N05": ("banda", "la banda de habitacion llega a 500 y no a 450", NU,
            [('"HABITACION": (250, 450)', '"HABITACION": (250, 500)')],
            [A + "test_constantes_de_la_decision_17ax"]),
    "N06": ("hash", "el importe no depende del id del contrato sino solo del tipo", NU,
            [('f"RENTAS_SINT|{contrato_id}"', 'f"RENTAS_SINT|{tipo_contrato}"')],
            [A + "test_el_importe_no_depende_de_cifras_externas"]),
    "N07": ("banda", "el ultimo escalon de la banda es inalcanzable", NU,
            [("    n = (hi - lo) // PASO + 1", "    n = (hi - lo) // PASO")],
            [A + "test_importes_en_la_banda_en_pasos_de_25_y_cubren_la_banda"]),
    "N08": ("tipo", "un tipo sin banda (garaje, otro) tambien genera renta", NU,
            [("    if banda is None:\n        return None", "    if banda is None:\n        banda = (450, 950)")],
            [A + "test_el_importe_es_determinista_por_id_y_tipo"]),
    "N09": ("ventana", "la fecha de fin no incluye el dia de fin exacto", NU,
            [("(fn is not None and f > fn)", "(fn is not None and f >= fn)")],
            [A + "test_inicio_posterior_recorta_por_el_principio_y_fin_por_el_final"]),
    "N10": ("ventana", "la fecha de inicio no cuenta el dia de inicio exacto", NU,
            [("f < ini or f > cor", "f <= ini or f > cor")],
            [A + "test_inicio_posterior_recorta_por_el_principio_y_fin_por_el_final"]),
    "N11": ("ventana", "un contrato sin inicio genera rentas", NU,
            [("    if inicio is None:\n        return []", "    if False:\n        return []")],
            [A + "test_sin_inicio_o_inicio_futuro_no_hay_rentas_y_nunca_hay_futuro"]),
    "N12": ("ventana", "el seguimiento (ledger) deja de recortar la ventana", NU,
            [("or f >= led or (fn", "or (fn")],
            [G + "test_el_inicio_del_seguimiento_recorta_la_ventana_aunque_sea_anterior_al_corte"]),
    "N13": ("ventana", "la ventana retrocede hacia el futuro", NU,
            [("    total = ancla.year * 12 + (ancla.month - 1) + meses", "    total = ancla.year * 12 + (ancla.month - 1) - meses")],
            [A + "test_doce_meses_hasta_el_corte_dia_5", A + "test_ventana_cruza_de_anio"]),
    "N14": ("reparto", "el resto de centimos no se asigna", NU,
            [("    partes[-1] += importe - sum(partes)", "    pass")],
            [A + "test_reparto_cuadra_al_centimo", G + "test_el_reparto_absorbe_el_residuo_de_centimos_en_la_ultima_parte"]),
    "N15": ("marca", "el codigo de la marca cambia", NU,
            [('CODIGO_TRANSFORMACION = "RV3BIS_P5.17AW-RENTAS_SINT"', 'CODIGO_TRANSFORMACION = "RV3BIS_P5.17AW-RENTAS"')],
            [A + "test_constantes_de_la_decision_17ax"]),
    "N16": ("etiqueta", "la etiqueta pierde la tilde", NU,
            [('ETIQUETA = "Sintético"', 'ETIQUETA = "Sintetico"')],
            [A + "test_constantes_de_la_decision_17ax"]),
    # ---------------------------------------------------------------- integracion en P5
    "S01": ("interruptor", "el interruptor RENTAS_SINTETICAS_ACTIVA no apaga las rentas", P5F,
            [("    if RENTAS_SINTETICAS_ACTIVA and DOMINIO_5_ACTIVO and DOMINIO_6_ACTIVO:  # RENTAS_SINT",
              "    if DOMINIO_5_ACTIVO and DOMINIO_6_ACTIVO:  # RENTAS_SINT")],
            [B + "test_el_interruptor_apagado_reproduce_el_dataset_anterior"]),
    "S02": ("exclusion", "un contrato no formalizado genera renta", P5F,
            [('        if c["estado_documental"] != "FORMALIZADO":\n            sin("NO_FORMALIZADO")', '        if False:\n            sin("NO_FORMALIZADO")')],
            [B + "test_contrato_no_formalizado_o_sin_inicio_no_genera"]),
    "S03": ("exclusion", "una vivienda fuera de rentabilidad genera renta", P5F,
            [('        if not ds.filas["propiedades"][viv]["incluir_en_rentabilidad"]:\n            sin("PROPIEDAD_FUERA_DE_RENTABILIDAD")',
              '        if False:\n            sin("PROPIEDAD_FUERA_DE_RENTABILIDAD")')],
            [B + "test_vivienda_fuera_de_rentabilidad_no_genera_renta"]),
    "S04": ("exclusion", "el garaje genera renta", P5F,
            [('        if c["tipo_contrato"] not in R.BANDAS:\n            sin("TIPO_SIN_RENTA")', '        if False:\n            sin("TIPO_SIN_RENTA")')],
            [B + "test_el_garaje_no_genera_renta"]),
    "S05": ("exclusion", "un contrato sin fecha de inicio genera renta", P5F,
            [('        if c["fecha_inicio"] is None:\n            sin("SIN_FECHA_INICIO")', '        if False:\n            sin("SIN_FECHA_INICIO")')],
            [B + "test_contrato_no_formalizado_o_sin_inicio_no_genera"]),
    "S06": ("vigencia", "manda la fecha de fin prevista y no la real", P5F,
            [('        fin = c["fecha_fin_real"] or c["fecha_fin_prevista"]', '        fin = c["fecha_fin_prevista"] or c["fecha_fin_real"]')],
            [B + "test_inicio_posterior_y_fin_recortan_los_meses"]),
    "S07": ("doble conteo", "un ingreso real de ALQUILERES el mismo mes no omite la renta sintetica", P5F,
            [("            if (viv, fecha[:7]) in real:", "            if False:")],
            [B + "test_un_ingreso_real_de_alquileres_el_mismo_mes_omite_ese_mes"]),
    "S08": ("importe", "el hecho no lleva el importe inventado del nucleo", P5F,
            [('                "concepto": R.CONCEPTO, "importe_total": imp,', '                "concepto": R.CONCEPTO, "importe_total": imp + 1,')],
            [B + "test_importe_inventado_constante_en_la_banda_y_igual_al_del_nucleo"]),
    "S09": ("sintetico", "el hecho sintetico es presupuestable", P5F,
            [('"presupuestable": False, "notas": R.NOTA})', '"presupuestable": True, "notas": R.NOTA})')],
            [B + "test_cada_hecho_es_un_ingreso_activo_sin_tesoreria_ni_tercero_con_nota_y_etiqueta"]),
    "S10": ("sintetico", "el hecho sintetico no declara su nota SINTETICA", P5F,
            [('"presupuestable": False, "notas": R.NOTA})', '"presupuestable": False, "notas": None})')],
            [B + "test_cada_hecho_es_un_ingreso_activo_sin_tesoreria_ni_tercero_con_nota_y_etiqueta"]),
    "S11": ("tesoreria", "el hecho sintetico crea tesoreria", P5F,
            [('            generadas += 1\n            res["importe_sintetico_total"] += imp',
              '            ds.add("hecho_movimientos_tesoreria", {"id": hid, "hecho_id": hid, "movimiento_id": hid})\n'
              '            generadas += 1\n            res["importe_sintetico_total"] += imp')],
            [B + "test_cada_hecho_es_un_ingreso_activo_sin_tesoreria_ni_tercero_con_nota_y_etiqueta"]),
    "S12": ("etiqueta", "el hecho sintetico no lleva la etiqueta", P5F,
            [('            ds.add("hecho_etiquetas", {"id": lid, "hecho_id": hid, "etiqueta_id": eti}, natural=(hid, eti))\n'
              '            _mapear_rentas(ds, CC, ck, "hecho_etiquetas", lid, f"sintetico.{tag}", f"17aw sintetico {fecha}")',
              '            pass')],
            [B + "test_cada_hecho_es_un_ingreso_activo_sin_tesoreria_ni_tercero_con_nota_y_etiqueta"]),
    "S13": ("marca", "el mapeo no lleva el codigo de renta sintetica", P5F,
            [('"tipo_mapping": "DIVIDIDO", "transformacion_codigo": f"{R.CODIGO_TRANSFORMACION}.{tabla}.{rol}",',
              '"tipo_mapping": "DIVIDIDO", "transformacion_codigo": f"RV3_P5.{tabla}.{rol}",')],
            [B + "test_marca_en_el_100_por_100_de_los_hechos_y_de_sus_hijos"]),
    "S14": ("marca", "el mapeo no lleva la version de la marca", P5F,
            [('        "transformacion_version": R.VERSION_TRANSFORMACION, "confianza": "MEDIA", "notas": notas})',
              '        "transformacion_version": "0", "confianza": "MEDIA", "notas": notas})')],
            [B + "test_marca_en_el_100_por_100_de_los_hechos_y_de_sus_hijos"]),
    "S15": ("guarda", "se desactiva la guarda de fecha fuera de ventana", P5F,
            [('            if fecha > CORTE_D or fecha >= FECHA_INICIO_LEDGER:\n                raise ErrorP5("S9_RENTAS_SINT_FUERA_DE_VENTANA"',
              '            if False:\n                raise ErrorP5("S9_RENTAS_SINT_FUERA_DE_VENTANA"')],
            [G + "test_una_fecha_posterior_al_corte_aborta_cerrado", G + "test_una_fecha_dentro_del_seguimiento_aborta_cerrado"]),
    "S16": ("guarda", "se desactiva la guarda de (contrato, fecha) duplicada", P5F,
            [('            if (eid, fecha) in vistos:\n                raise ErrorP5("S9_RENTAS_SINT_DUPLICADA"',
              '            if False:\n                raise ErrorP5("S9_RENTAS_SINT_DUPLICADA"')],
            [G + "test_una_fecha_repetida_en_el_mismo_contrato_aborta_cerrado"]),
    "S17": ("efecto", "el efecto no es un ingreso", P5F,
            [('{"id": efid, "hecho_id": hid, "tipo_efecto": "INGRESO", "importe_delta": imp,', '{"id": efid, "hecho_id": hid, "tipo_efecto": "GASTO", "importe_delta": imp,')],
            [B + "test_efecto_ingreso_con_categoria_alquileres_y_afecta_a_la_vivienda"]),
    "S18": ("efecto", "el efecto no lleva la categoria ALQUILERES", P5F,
            [('"categoria_id": cat, "estado_atribucion": "COMPLETA", "descripcion": None})\n            _mapear_rentas(ds, CC, ck, "hecho_efectos"',
              '"categoria_id": None, "estado_atribucion": "COMPLETA", "descripcion": None})\n            _mapear_rentas(ds, CC, ck, "hecho_efectos"')],
            [B + "test_efecto_ingreso_con_categoria_alquileres_y_afecta_a_la_vivienda"]),
    "S19": ("atribucion", "la vivienda propia al 100 % atribuye menos que el importe", P5F,
            [('                atr = [(S, imp, "MANUAL", None)]', '                atr = [(S, imp - 1, "MANUAL", None)]')],
            [B + "test_atribucion_100_al_actor_propio_cuando_la_vivienda_es_self_100"]),
    "S20": ("atribucion", "el reparto por participaciones no reparte el importe", P5F,
            [('                partes = R.reparto(imp, [Decimal(p["porcentaje"]) for p in ps])', '                partes = [imp for _ in ps]')],
            [B + "test_vivienda_compartida_reparte_por_las_participaciones_vigentes"]),
    "S21": ("atribucion", "se admiten meses sin participaciones que cuadren", P5F,
            [('                if not ps or sum(Decimal(p["porcentaje"]) for p in ps) != 100:\n                    res["meses_sin_participaciones"] += 1',
              '                if False:\n                    res["meses_sin_participaciones"] += 1')],
            [B + "test_participacion_que_empieza_a_mitad_de_ventana_omite_los_meses_que_no_cuadran"]),
    "S22": ("ledger", "el ledger de la regla no declara lo sintetico", P5F,
            [('"generadas": generadas, "sintetico": True})', '"generadas": generadas, "sintetico": False})')],
            [B + "test_ledger_y_resumen_con_el_total_sintetico"]),
    "S23": ("resumen", "el resumen no acumula el importe sintetico total", P5F,
            [('            res["importe_sintetico_total"] += imp\n', '            res["importe_sintetico_total"] += 0\n')],
            [B + "test_ledger_y_resumen_con_el_total_sintetico"]),
    # ---------------------------------------------------------------- P7 / P8
    "Q01": ("RS-R27", "R27 no vigila el corte ni el seguimiento", R78,
            [('        if _f(h["fecha_hecho"]) > _f(corte) or _f(h["fecha_hecho"]) >= _f(inicio_ledger):', "        if False:")],
            [C + "test_fail_si_hay_posterior_al_corte_o_en_el_seguimiento"]),
    "Q02": ("RS-R27", "R27 no vigila la tesoreria", R78,
            [("        if hid in con_mov:", "        if False:")],
            [C + "test_fail_si_hay_tesoreria"]),
    "Q03": ("RS-R27", "R27 no vigila el tercero", R78,
            [("        if terceros.get(hid):", "        if False:")],
            [C + "test_fail_si_hay_tercero"]),
    "Q04": ("RS-R27", "R27 no vigila el paso de la banda", R78,
            [("or (imp - lo) % RS.PASO != 0:", "or False:")],
            [C + "test_fail_si_el_importe_sale_de_la_banda_o_del_paso"]),
    "Q05": ("RS-R27", "R27 no vigila la constancia del importe por contrato", R78,
            [("    malos[\"importe_no_constante_por_contrato\"] += sum(1 for v in importes.values() if len(v) > 1)",
              "    malos[\"importe_no_constante_por_contrato\"] += 0")],
            [C + "test_fail_si_el_importe_no_es_constante_por_contrato"]),
    "Q06": ("RS-R27", "R27 no vigila el maximo de 12 meses por contrato", R78,
            [("n > RS.MESES_MAXIMOS)", "n > 10 ** 9)")],
            [C + "test_fail_si_hay_mas_de_12_por_contrato"]),
    "Q07": ("RS-R27", "R27 no vigila contrato y mes duplicados", R78,
            [("    malos[\"contrato_mes_duplicado\"] += sum(1 for n in pares.values() if n > 1)", "    malos[\"contrato_mes_duplicado\"] += 0")],
            [C + "test_fail_si_dos_hechos_comparten_contrato_y_mes"]),
    "Q08": ("RS-R27", "R27 no vigila la etiqueta", R78,
            [("        if hid not in con_etq:", "        if False:")],
            [C + "test_fail_si_falta_la_etiqueta_o_el_afecta_a"]),
    "Q09": ("RS-R28", "R28 no cuenta el doble conteo", R78,
            [("    dobles = sum(1 for k in ocupados if k in reales)", "    dobles = 0")],
            [C + "test_fail_de_doble_conteo_con_un_ingreso_real_del_mes"]),
    "Q10": ("RS-P7", "P7 no detecta el origen inexistente", R78,
            [("        if o not in ro:", "        if False:")],
            [C + "test_p7_detecta_origen_inexistente"]),
    "Q11": ("RS-P7", "P7 no vigila la marca de los hijos", R78,
            [("            if (hid in sint) != ((tabla, str(x[\"id\"])) in marcados):", "            if False:")],
            [C + "test_p7_detecta_hijo_huerfano_y_hijo_sin_marca"]),
    "Q12": ("RS-NOI", "un NOI negativo pasa a FAIL (debe ser informativo)", R78,
            [("a, DELTA if a[\"viviendas_noi_negativo\"] else PASS,", "a, FAIL if a[\"viviendas_noi_negativo\"] else PASS,")],
            [C + "test_noi_negativo_es_delta_y_nunca_fail"]),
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
    rc, res = _pytest([T70, T71, T72, T73, T74])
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
                v = "MUERTO" if rd == 1 else ("VIVO" if rd == 0 else f"ERROR_PYTEST (rc={rd})")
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
