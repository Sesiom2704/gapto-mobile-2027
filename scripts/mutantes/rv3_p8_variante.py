#!/usr/bin/env python3
# ============================================================
# GAPTO MOBILE 2027
# Fichero: rv3_p8_variante.py
# Ruta: scripts/mutantes/rv3_p8_variante.py
# Descripcion: Arnes de mutacion de la VARIANTE P8 efectiva (17m, T-R6-P8 opcion a; F06-93): rv3_p8_variante_efectiva.py.
#   Cada mutante es un texto exacto (debe aparecer UNA vez) y su test DISCRIMINANTE; esta MUERTO solo si cae su
#   discriminante. Mismas garantias que rv3bis_exclusiones.py: JOURNAL fuera del repositorio antes del primer byte
#   mutado, restauracion verificada por SHA-256 y diff del arbol igual al de antes de empezar; si un journal anterior
#   sigue en pie restaura, verifica y ABORTA. Tests en serie. No toca el P8 certificado ni lee datos reales.
# Uso:
#   python -X utf8 -I scripts/mutantes/rv3_p8_variante.py [--journal RUTA] [--salida RUTA.json] [V01 V05 ...]
# Version: 0.1.0 -- F06 1217t P8 (decision 17m).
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
VA = "scripts/migration_v3/rv3_p8_variante_efectiva.py"
T55 = "tests/migration/test_rv3_055_p8_variante_efectiva.py"
JOURNAL = RAIZ.parent / f"{RAIZ.name}_mutantes_rv3_p8_variante.journal.json"
T = T55 + "::"

# id: (garantia, descripcion, fichero, [(texto exacto, reemplazo)], tests discriminantes)
MUTANTES = {
    "V01": ("derivacion", "R03 vuelve a la constante de B0", VA,
            [('    base["R03"] = sum(fil.values())', '    base["R03"] = P8.BASE["R03"]')],
            [T + "test_sin_ajustes_la_derivacion_reproduce_el_recuento_de_b0", T + "test_corpus_coherente_sin_fail_y_con_cada_regla_derivada_en_pass"]),
    "V02": ("derivacion", "R04 se deriva de la fuente recibida y no de los ajustes (tautologia)", VA,
            [('    base["R04"] = sum(fil.get(c, 0) for c in P5.CONTENEDORES_OPERATIVOS)',
              '    base["R04"] = sum(len(fuente.get(c, {})) for c in P5.CONTENEDORES_OPERATIVOS)')],
            [T + "test_r04_se_deriva_de_ajustes_y_no_de_la_fuente_recibida"]),
    "V03": ("derivacion", "R16 vuelve a la constante de B0", VA,
            [('    base["R16"] = (fil.get(C_CIERRE, 0), fil.get(C_CIERRE_DET, 0))', '    base["R16"] = P8.BASE["R16"]')],
            [T + "test_sin_ajustes_la_derivacion_reproduce_el_recuento_de_b0"]),
    "V04": ("derivacion", "R09 ignora la liquidez de la fuente", VA,
            [("            s9 += Decimal(str(v))", "            s9 += Decimal(0)")],
            [T + "test_sin_ajustes_la_derivacion_reproduce_el_recuento_de_b0", T + "test_r09_falla_si_el_saldo_de_la_bd_no_es_el_de_la_fuente"]),
    "V05": ("derivacion", "R11 ignora el capital pendiente", VA,
            [("            deuda += Decimal(str(v))", "            deuda += Decimal(0)")],
            [T + "test_sin_ajustes_la_derivacion_reproduce_el_recuento_de_b0", T + "test_corpus_coherente_sin_fail_y_con_cada_regla_derivada_en_pass"]),
    "V06": ("derivacion", "R11 no cuenta las cuotas de la fuente", VA,
            [("len(fuente.get(C_CUOTA, {})), deuda)", "0, deuda)")],
            [T + "test_sin_ajustes_la_derivacion_reproduce_el_recuento_de_b0", T + "test_r11_falla_por_cuota_de_menos_o_por_deuda_distinta"]),
    "V07": ("derivacion", "R10 vuelve a la constante de B0", VA,
            [('    base["R10"] = (len(F["transferencias"]), len(ajustes_t), len(F["movimientos_tesoreria"]))', '    base["R10"] = P8.BASE["R10"]')],
            [T + "test_corpus_coherente_sin_fail_y_con_cada_regla_derivada_en_pass"]),
    "V08": ("R15", "R15 espera siempre 0 inversiones", VA,
            [('    base["R15"] = 0 if sin_inv else len(inv_ids', '    base["R15"] = 0 if True else len(inv_ids')],
            [T + "test_r15_sin_filtro_17f_espera_las_inversiones_de_la_fuente"]),
    "V09": ("R15", "R15 no exige la cuenta de ahorro derivada", VA,
            [('    ok = inv == esp["BASE"]["R15"] and ahorro == esp["ahorro_esperado"]', '    ok = inv == esp["BASE"]["R15"]')],
            [T + "test_r15_exige_tambien_la_cuenta_de_ahorro_derivada_si_esta_en_la_fuente"]),
    "V10": ("R26", "cierres se clasifican sin condicion", VA,
            [('        if t == "cierres_mensuales" and m == esp["BASE"]["R16"][0]:', '        if t == "cierres_mensuales":')],
            [T + "test_r26_clasifica_cierres_solo_si_igualan_el_r16_derivado"]),
    "V11": ("R26", "inversion se clasifica aunque la BD tenga filas", VA,
            [('        elif t in TABLAS_INVERSION and esp["sin_inversiones_17f"] and not m:', '        elif t in TABLAS_INVERSION and esp["sin_inversiones_17f"]:')],
            [T + "test_r26_clasifica_inversion_solo_con_filtro_17f_y_cero_filas"]),
    "V12": ("R26", "inversion se clasifica sin el filtro 17f-1", VA,
            [('        elif t in TABLAS_INVERSION and esp["sin_inversiones_17f"] and not m:', '        elif t in TABLAS_INVERSION and not m:')],
            [T + "test_r26_clasifica_inversion_solo_con_filtro_17f_y_cero_filas"]),
    "V13": ("R26", "R26 pasa a DELTA aunque queden tablas sin clasificar", VA,
            [('    nuevo["estado"] = P8.FAIL if quedan else P8.DELTA', '    nuevo["estado"] = P8.DELTA')],
            [T + "test_r26_una_tabla_fuera_de_la_regla_sigue_en_fail"]),
    "V14": ("EF-01", "EF-01 siempre PASS", VA,
            [('            "estado": "PASS" if not dif else "FAIL", "contenedores"', '            "estado": "PASS", "contenedores"')],
            [T + "test_r04_y_ef01_fallan_si_la_fuente_tiene_una_operativa_que_los_ajustes_no_declaran"]),
    "V15": ("EF-01", "EF-01 ignora contenedores ajenos", VA,
            [("    for c in sorted(set(fuente) - set(fil)):", "    for c in []:")],
            [T + "test_ef01_detecta_un_contenedor_ajeno_a_b0_y_a_los_ajustes"]),
    "V16": ("veredicto", "el veredicto ignora EF-01", VA,
            [('resumen[P8.PEND] == 0 and coh["estado"] == "PASS"', "resumen[P8.PEND] == 0")],
            [T + "test_veredicto_exige_sin_fail_sin_pendiente_y_coherencia"]),
    "V17": ("veredicto", "el veredicto ignora los FAIL", VA,
            [("    ok = resumen[P8.FAIL] == 0 and resumen[P8.PEND]", "    ok = resumen[P8.PEND]")],
            [T + "test_veredicto_exige_sin_fail_sin_pendiente_y_coherencia"]),
    "V18": ("aislamiento", "la variante sustituye BASE en el modulo certificado", VA,
            [('    P8.BASE = esp["BASE"]  # solo en la COPIA', '    __import__("sys").modules["rv3_p8_reconciliacion"].BASE = esp["BASE"]  # solo en la COPIA')],
            [T + "test_la_variante_no_toca_el_modulo_certificado"]),
    "V19": ("aislamiento", "la copia privada se registra en sys.modules", VA,
            [("    mod = importlib.util.module_from_spec(spec)\n    spec.loader.exec_module(mod)\n    return mod",
              "    mod = importlib.util.module_from_spec(spec)\n    __import__(\"sys\").modules[NOMBRE_COPIA_PRIVADA] = mod\n    spec.loader.exec_module(mod)\n    return mod")],
            [T + "test_la_variante_no_toca_el_modulo_certificado"]),
    "V20": ("ajustes", "las bajas suman en lugar de restar", VA,
            [("altas.get(c, 0) - bajas.get(c, 0) - apart.get(c, 0)", "altas.get(c, 0) + bajas.get(c, 0) - apart.get(c, 0)")],
            [T + "test_filas_esperadas_b0_mas_altas_menos_bajas_menos_apartadas"]),
    "V21": ("ajustes", "las apartadas no restan", VA,
            [("altas.get(c, 0) - bajas.get(c, 0) - apart.get(c, 0)", "altas.get(c, 0) - bajas.get(c, 0)")],
            [T + "test_filas_esperadas_b0_mas_altas_menos_bajas_menos_apartadas"]),
    "V22": ("ajustes", "un resultado negativo no falla cerrado", VA,
            [("        if n < 0:\n            raise ErrorVariante(f\"AJUSTES_INCOHERENTES", "        if False:\n            raise ErrorVariante(f\"AJUSTES_INCOHERENTES")],
            [T + "test_ajustes_invalidos_o_incoherentes_fallan_cerrado"]),
    "V23": ("ajustes", "se admiten recuentos negativos o no enteros", VA,
            [("            if not isinstance(n, int) or isinstance(n, bool) or n < 0:", "            if False:")],
            [T + "test_ajustes_invalidos_o_incoherentes_fallan_cerrado"]),
    "V24": ("ajustes", "los ajustes de otras claves se aceptan", VA,
            [('if not isinstance(a, dict) or set(a) - {"altas", "bajas", "apartadas"} or not', "if not isinstance(a, dict) or not")],
            [T + "test_ajustes_invalidos_o_incoherentes_fallan_cerrado"]),
    "V25": ("R25", "R25 siempre PASS con certificacion P7", VA,
            [('P8.PASS if not r25.get("diferencias") else P8.FAIL, "certificado por P7 sobre la carga P6")', 'P8.PASS, "certificado por P7 sobre la carga P6")')],
            [T + "test_r25_se_toma_de_la_certificacion_p7"]),
    "V26": ("R15", "R15 siempre PASS", VA,
            [('P8.PASS if ok else P8.FAIL,\n                 "17f-1', 'P8.PASS,\n                 "17f-1')],
            [T + "test_r15_falla_con_una_inversion_en_la_bd_si_el_filtro_17f_esta_activo"]),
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
    rc, res = _pytest([T55])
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
