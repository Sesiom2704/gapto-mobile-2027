#!/usr/bin/env python3
# ============================================================
# GAPTO MOBILE 2027
# Fichero: f06_intereses_17ay.py
# Ruta: scripts/mutantes/f06_intereses_17ay.py
# Descripcion: Arnes de mutacion de F06 1220 INTERESES (decision 17ay-a: «Intereses 12 m» desde el cuadro de amortizacion,
#   cobertura por cuota y contador de cuotas pagadas con el capital). Mismo motor que scripts/mutantes/f06_srv1_servidor.py:
#   sustitucion de texto EXACTO que aparece una sola vez (0 o mas de 1 -> NO_CLASIFICABLE y el arnes PARA); journal con el
#   contenido original ANTES del primer byte mutado (si una ejecucion anterior se corto, restaura y aborta); restauracion
#   verificada por SHA-256 tras cada mutante; preflight con los discriminantes verdes; MUERTO solo si cae uno de SUS
#   discriminantes. Requiere GAPTO_TEST_DATABASE_URL (base DESECHABLE con 0001..0357, formato postgresql://). Los tests de
#   tests/api NO se ejecutan en paralelo con otro arnes o suite sobre la misma base.
#   Veredictos a GAPTO_INT17AY_MUTANTES_VEREDICTOS (una linea JSON por mutante) y salida a GAPTO_INT17AY_MUTANTES_SALIDA.
# Uso:
#   python scripts/mutantes/f06_intereses_17ay.py              # todos
#   python scripts/mutantes/f06_intereses_17ay.py M-INT-01     # subconjunto
# Version: 0.1.0 (F06 1220 INTERESES · 17ay-a)
# ============================================================
from __future__ import annotations

import hashlib
import json
import os
import pathlib
import subprocess
import sys
from dataclasses import dataclass

RAIZ = pathlib.Path(__file__).resolve().parents[2]
FIN = "backend/app/patrimonio/vistas/financiaciones.py"
T473 = "tests/api/test_473_f06_1220_srv1_17ae_cuotas_pagadas.py"
T475 = "tests/api/test_475_f06_1220_intereses_17ay_cuadro.py"
T374 = "tests/api/test_374_f06_06_pat_vistas.py"
MARCADOR = RAIZ / ".mutante_f06_intereses_17ay_en_curso"


def n(fichero: str, nombre: str) -> str:
    return f"{fichero}::{nombre}"


@dataclass(frozen=True)
class Mutante:
    ident: str
    invariante: str
    fichero: str
    viejo: str
    nuevo: str
    discriminantes: tuple[str, ...]


def t(nombre: str) -> str:
    return n(T475, nombre)


MUTANTES: tuple[Mutante, ...] = (
    Mutante("M-INT-01", "17ay: la frontera de seguimiento no se levanta nunca (legacy con cuadro descartado)", FIN,
            "(antes_de_seguimiento and not (cuadro is not None and origen == LEGACY_V3))",
            "(antes_de_seguimiento and not False)",
            (t("test_o_17ay_01_cuadro_completo_legacy_antes_del_seguimiento_cuenta_y_es_conocido"),
             t("test_o_17ay_07_cuadro_completo_pagado_es_conocido_y_cuenta_todas_las_cuotas"))),
    Mutante("M-INT-02", "17ay: la frontera se levanta para cualquier origen (no solo legacy V3)", FIN,
            "(antes_de_seguimiento and not (cuadro is not None and origen == LEGACY_V3))",
            "(antes_de_seguimiento and not (cuadro is not None))",
            (t("test_o_17ay_05_un_pago_2027_anterior_al_seguimiento_sigue_fuera_aunque_haya_cuadro"),)),
    Mutante("M-INT-03", "17ay: la frontera se levanta aunque no haya cuadro", FIN,
            "(antes_de_seguimiento and not (cuadro is not None and origen == LEGACY_V3))",
            "(antes_de_seguimiento and not (origen == LEGACY_V3))",
            (t("test_o_17ay_06_sin_cuadro_o_seguimiento_desconocido_rige_la_regla_anterior"),)),
    Mutante("M-INT-04", "17ay: una cuota vencida sin pago no degrada a PARCIAL", FIN,
            "        elif cuadro > 0:\n", "        elif False:\n",
            (t("test_o_17ay_02_cuota_vencida_sin_pago_es_parcial_con_su_motivo"),
             t("test_o_17ay_08_una_cuota_sin_pago_es_parcial_y_no_se_inventa_el_cero"))),
    Mutante("M-INT-05", "17ay: sin cuadro se pierde el motivo de historia incompleta", FIN,
            "        if cuadro is None:\n            motivos.append(FALTA_HISTORIA)",
            "        if False:\n            motivos.append(FALTA_HISTORIA)",
            (t("test_o_17ay_06_sin_cuadro_o_seguimiento_desconocido_rige_la_regla_anterior"),
             t("test_o_17ay_09_cuadro_que_no_cubre_el_inicio_de_la_ventana_no_levanta_la_frontera"))),
    Mutante("M-INT-06", "17ay: un prestamo nacido en la ventana cuenta como cuadro que cubre", FIN,
            "or (inicio is not None and inicio >= primer_dia))", "or False)",
            (t("test_o_17ay_12_prestamo_nacido_dentro_de_la_ventana_con_cuadro_corto_si_cubre"),)),
    Mutante("M-INT-07", "17ay: solo faltan las cuotas anteriores al seguimiento (las posteriores son del flujo 2027)", FIN,
            "AND q.fecha_vencimiento <= %s AND q.fecha_vencimiento < %s \"",
            "AND q.fecha_vencimiento <= %s AND (q.fecha_vencimiento < %s OR TRUE) \"",
            (t("test_o_17ay_07_cuadro_completo_pagado_es_conocido_y_cuenta_todas_las_cuotas"),)),
    Mutante("M-INT-08", "17ay: una cuota sin interes previsto no degrada si no tiene pago", FIN,
            "AND coalesce(q.interes_previsto, 0) > 0 \"", "AND TRUE \"",
            (t("test_o_17ay_11_cuota_solo_de_capital_cubre_la_cuota_y_no_suma_intereses"),)),
    Mutante("M-INT-09", "17ay: el pago se empareja por la fecha de vencimiento de la cuota", FIN,
            "f\"AND h.fecha_hecho = q.fecha_vencimiento AND h.id IN", "f\"AND h.fecha_hecho IS NOT NULL AND h.id IN",
            (t("test_o_17ay_08_una_cuota_sin_pago_es_parcial_y_no_se_inventa_el_cero"),)),
    Mutante("M-INT-10", "17ay: una cuota anterior a la ventana sin pago no cuenta como falta", FIN,
            "AND q.fecha_vencimiento > %s AND q.fecha_vencimiento <= %s",
            "AND (q.fecha_vencimiento > %s OR TRUE) AND q.fecha_vencimiento <= %s",
            (t("test_o_17ay_13_cuota_anterior_a_la_ventana_sin_pago_no_degrada"),)),
    Mutante("M-INT-11", "17ay: el origen 2027/LEGACY_V3 distingue el pago por su prevision", FIN,
            "THEN '2027' ELSE 'LEGACY_V3' END", "THEN 'LEGACY_V3' ELSE '2027' END",
            (t("test_o_17ay_14_pago_2027_anterior_al_seguimiento_sigue_fuera_aunque_haya_cuadro"),
             t("test_o_17ay_07_cuadro_completo_pagado_es_conocido_y_cuenta_todas_las_cuotas"))),
    Mutante("M-INT-12", "17ay: una cuota con capital e intereses cuenta una sola vez (por fecha)", FIN,
            "count(DISTINCT h.fecha_hecho)", "count(DISTINCT h.id)",
            (n(T473, "test_o_17ae_07_cuota_legacy_con_capital_e_intereses_cuenta_una_vez"),)),
    Mutante("M-INT-13", "17ay: el capital pagado exige delta negativo (no es una disposicion)", FIN,
            "AND e.tipo_efecto = 'DEUDA' AND e.importe_delta < 0 \"", "AND e.tipo_efecto = 'DEUDA' \"",
            (n(T473, "test_o_17ae_08_solo_el_capital_pagado_de_una_cuota_cuenta"),)),
    Mutante("M-INT-14", "17ay: el capital pagado exige el vinculo AFECTA_A a su efecto", FIN,
            "AND v.tipo_relacion = 'AFECTA_A' AND", "AND v.tipo_relacion IS NOT NULL AND",
            (n(T473, "test_o_17ae_08_solo_el_capital_pagado_de_una_cuota_cuenta"),)),
    Mutante("M-INT-15", "17ay: el capital pagado exige el tipo GENERACION_DERECHO_OBLIGACION", FIN,
            "AND t.codigo = 'GENERACION_DERECHO_OBLIGACION'\")", "AND t.codigo IS NOT NULL\")",
            (n(T473, "test_o_17ae_08_solo_el_capital_pagado_de_una_cuota_cuenta"),)),
    Mutante("M-INT-16", "17ay: el capital pagado de una cuota sin interes cuenta (59 de 96)", FIN,
            "\"UNION SELECT v.hecho_id FROM gapto.hecho_entidades v JOIN gapto.hecho_efectos e ON e.id = v.efecto_id \"",
            "\"UNION SELECT v.hecho_id FROM gapto.hecho_entidades v JOIN gapto.hecho_efectos e ON e.id = v.efecto_id AND FALSE \"",
            (t("test_o_17ay_07_cuadro_completo_pagado_es_conocido_y_cuenta_todas_las_cuotas"),)),
    Mutante("M-INT-17", "17ay: sin cuadro util se devuelve None (no 0 cuotas sin pago)", FIN,
            "    if int(n) == 0 or not (primera <= primer_dia", "    if False or not (primera <= primer_dia",
            (t("test_o_17ay_10_sin_cuadro_no_cambia"),)),
    Mutante("M-INT-18", "17ay: un cuadro cuya primera cuota es posterior a la ventana no cubre", FIN,
            "not (primera <= primer_dia or", "not (True or",
            (t("test_o_17ay_09_cuadro_que_no_cubre_el_inicio_de_la_ventana_no_levanta_la_frontera"),)),
)


def _sha(datos: bytes) -> str:
    return hashlib.sha256(datos).hexdigest()


def _recuperar_si_aborto_previo() -> None:
    if MARCADOR.exists():
        ruta_rel, original_hex = MARCADOR.read_text("ascii").split("\n", 1)
        (RAIZ / ruta_rel).write_bytes(bytes.fromhex(original_hex.strip()))
        MARCADOR.unlink()
        raise SystemExit(f"ABORTADO: habia una mutacion a medias en {ruta_rel}; restaurada. "
                         "Revisa el arbol y vuelve a ejecutar.")


def _estado_arbol() -> str:
    return subprocess.run(["git", "status", "--porcelain"], cwd=RAIZ, capture_output=True, text=True).stdout


def _pytest(nodos: tuple[str, ...]) -> tuple[int, str]:
    """Un pytest por suite (tests/api y tests/database), cada uno con su rootdir; rc != 0 si alguno falla."""
    codigo, salida = 0, ""
    for suite in ("tests/api",):
        grupo = [x for x in nodos if x.startswith(suite + "/")]
        if not grupo:
            continue
        p = subprocess.run(
            [sys.executable, "-m", "pytest", *grupo, "-q", "-p", "no:cacheprovider", f"--rootdir={suite}", "-rfE"],
            cwd=RAIZ, capture_output=True, text=True, env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"})
        codigo = codigo or p.returncode
        salida += p.stdout + p.stderr
    return codigo, salida


def _a_disco(registro: dict) -> None:
    destino = os.environ.get("GAPTO_INT17AY_MUTANTES_VEREDICTOS")
    if destino:
        with open(destino, "a", encoding="utf-8") as f:
            f.write(json.dumps(registro, ensure_ascii=False) + "\n")


def _guardar_salida(m: Mutante, salida: str) -> None:
    carpeta = os.environ.get("GAPTO_INT17AY_MUTANTES_SALIDA")
    if carpeta:
        pathlib.Path(carpeta).mkdir(parents=True, exist_ok=True)
        (pathlib.Path(carpeta) / f"{m.ident}.log").write_text(salida, encoding="utf-8")


def comprobar_patrones(seleccion) -> list[str]:
    malos = []
    for m in seleccion:
        apariciones = (RAIZ / m.fichero).read_bytes().decode("utf-8").count(m.viejo)
        if apariciones != 1:
            malos.append(f"{m.ident}: patron encontrado {apariciones} veces en {m.fichero}")
    return malos


def ejecutar(m: Mutante) -> str:
    ruta = RAIZ / m.fichero
    original = ruta.read_bytes()
    sha_original = _sha(original)
    texto = original.decode("utf-8")
    MARCADOR.write_text(f"{m.fichero}\n{original.hex()}", "ascii")          # journal antes del primer byte
    try:
        ruta.write_bytes(texto.replace(m.viejo, m.nuevo, 1).encode("utf-8"))
        codigo, salida = _pytest(m.discriminantes)
        _guardar_salida(m, salida)
    finally:
        ruta.write_bytes(original)
        if _sha(ruta.read_bytes()) != sha_original:
            raise SystemExit(f"ABORTADO: restauracion fallida en {m.fichero}")
        MARCADOR.unlink()
    if "passed" not in salida and "failed" not in salida and "error" not in salida:
        return "NO_CLASIFICABLE pytest no llego a ejecutarse"
    fallos = [linea for linea in salida.splitlines() if linea.startswith(("FAILED", "ERROR"))]
    if codigo == 0:
        return "VIVO      ningun discriminante cae"
    nombres = [d.split("::", 1)[1] for d in m.discriminantes]
    if not any(nm in linea for nm in nombres for linea in fallos):
        return f"NO_CLASIFICABLE caen {len(fallos)} tests pero no un discriminante"
    return f"MUERTO    fallos={len(fallos)}"


def main(argv: list[str]) -> int:
    _recuperar_si_aborto_previo()
    seleccion = [m for m in MUTANTES if not argv or m.ident in argv]
    malos = comprobar_patrones(seleccion)
    if malos:
        print("\n".join(malos))
        raise SystemExit("ABORTADO (NO_CLASIFICABLE): patron con 0 o mas de 1 apariciones; no se muta nada.")
    arbol = _estado_arbol()
    nodos = tuple(dict.fromkeys(d for m in seleccion for d in m.discriminantes))
    codigo, salida = _pytest(nodos)
    if codigo != 0:
        print(salida[-4000:])
        raise SystemExit("ABORTADO: los discriminantes no estan verdes antes de mutar.")
    print(f"PREFLIGHT VERDE: {len(nodos)} discriminantes", flush=True)
    print("=== F06 1220 INTERESES · MUTANTES ===", flush=True)
    muertos = 0
    for m in seleccion:
        veredicto = ejecutar(m)
        muertos += veredicto.startswith("MUERTO")
        _a_disco({"id": m.ident, "invariante": m.invariante, "fichero": m.fichero, "veredicto": veredicto.split()[0],
                  "detalle": veredicto, "discriminantes": list(m.discriminantes)})
        print(f"  {m.ident:10}  {veredicto}   [{m.invariante}]", flush=True)
        if veredicto.startswith("NO_CLASIFICABLE"):
            raise SystemExit(f"ABORTADO: {m.ident} NO_CLASIFICABLE")
    if _estado_arbol() != arbol:
        raise SystemExit("ABORTADO: el estado del arbol cambio durante la tirada.")
    print(f"RESULTADO: {muertos}/{len(seleccion)} muertos")
    return 0 if muertos == len(seleccion) else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
