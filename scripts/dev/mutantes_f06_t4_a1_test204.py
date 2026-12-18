# ============================================================
# GAPTO MOBILE 2027
# Fichero: mutantes_f06_t4_a1_test204.py
# Ruta: scripts/dev/mutantes_f06_t4_a1_test204.py
# Descripcion: Arnes de mutacion de A1 test_204[gasto] (F06 T4; mandato f762c6d1…, contrato e13bf7a6… §6 y adenda
#   AN-6): M-T204-01..06. Mismo motor que mutantes_f06_t4_a1_c12.py 0.1.1 (journal durable, preflight verde,
#   restauracion verificada por SHA-256, base limpia por llamada con clasificacion de la muerte) y la misma regla: un
#   mutante solo cuenta como MUERTO si el nodo discriminante falla con la FIRMA de su oraculo y sin «FALLO DE MONTAJE»
#   en las lineas de error. M-T204-03 se declara NO_REPRESENTABLE (motivo en su entrada) y no se ejecuta.
#   Uso: GAPTO_TEST_DATABASE_URL=<base desechable 0356> [GAPTO_MUTANTES_CLASIFICACION=<jsonl>]
#        python -u scripts/dev/mutantes_f06_t4_a1_test204.py [--solo ID,ID] [--salida fichero] [--salidas-dir dir]
#   No ejecutar en paralelo con otro arnes ni con la suite sobre el mismo arbol o cluster.
# Version: 0.1.0 (F06 T4 · A1 test_204[gasto], mandato f762c6d1…)
# Version: 0.2.1 (F06 T4 · A1 subsanacion): M-T204-05 desactiva TODA la comprobacion del componente de prevision en el
#   replay; en 0.2.0 solo quitaba prevision_id y quedo VIVO (la comprobacion del estado de la prevision seguia dando 409;
#   tirada conservada).
# Version: 0.2.0 (F06 T4 · A1 subsanacion, mandato 1c1706ae…, dictamen 724109ac…): M-T204-02 con el literal de su
#   contrato (resultado AJENO: otra identidad); la variante anterior pasa a M-T204-02b; M-T204-05 = aceptacion
#   indebida de un compuesto con VINCULO INCOMPATIBLE (AJ-A1C-05), la anterior pasa a M-T204-05b (escritura en
#   replay); M-T204-07 adquisicion medida como deteccion (AJ-A1C-02); M-T204-06 y 07 etiquetados [INSTRUMENTAL]
#   (AJ-A1C-07); journal durable y conservado si la restauracion no se verifica (AJ-A1C-06).
# ============================================================

from __future__ import annotations

import hashlib
import json
import os
import pathlib
import subprocess
import sys
import base_limpia_mutante

RAIZ = pathlib.Path(__file__).resolve().parents[2]
JOURNAL = RAIZ / ".mutantes_f06_t4_a1_test204.journal.json"

UT = "backend/app/core/unidad_trabajo.py"
CMP = "backend/app/services/compuesto_service.py"
T204F = "tests/api/test_204_f05_06_m5_previsiones.py"
T = T204F + "::"
GI = T + "test_replay_concurrente_gasto_i_liberacion_dentro_del_plazo"
GII = T + "test_replay_concurrente_gasto_ii_contencion_503_tiempo_agotado"
CA = T + "test_replay_concurrente_gasto_control_a_503_generico_no_es_rama_ii"
CB = T + "test_replay_concurrente_gasto_control_b_payload_distinto_409_sin_efectos"
CC = T + "test_replay_concurrente_gasto_control_c_comparador_t3_detecta_update_o_auditoria"
CD = T + "test_replay_concurrente_gasto_control_d_sonda_ausente_o_sin_solape_es_fallo_de_montaje"
CE = T + "test_replay_concurrente_gasto_control_e_deteccion_temprana_adquisicion_tardia"
CF = T + "test_replay_concurrente_gasto_control_f_vinculo_incompatible_409_sin_cambio"
NO_REPRESENTABLE = {
    "M-T204-03": "parcialidad del perdedor: la raiz OP22 es el PRIMER recurso de la transaccion del gasto "
                 "(ejecucion_gasto_pagado v0.11.0 L219), asi que P2 no escribe nada antes de la contencion y su "
                 "rollback descarta cualquier escritura; no hay mutacion del codigo servido que deje filas del "
                 "perdedor sin cambiar el orden de locks productivo (prohibido). T1 se comprueba en (ii) igualmente.",
}

NL = chr(10)

# (id, descripcion, [(fichero, texto exacto, sustituto)], discriminantes, firma del oraculo en la salida)
MUTANTES = [
    ("M-T204-01", "el replay de OP-22 no reconoce la raiz existente (intenta una segunda realidad)",
     [(CMP, "            if repo_hechos.leer_estado(sesion, raiz) is not None:" + NL,
       "            if False:" + NL)],
     [GI], '_g_respuesta(obs["r2"], hid, idempotente=True)'),
    ("M-T204-02", "resultado AJENO en el replay: _resultado_existente devuelve otra identidad de hecho",
     [(CMP, "            hecho_id=raiz," + NL + "            hecho_row_version=leer(\"hechos_financieros\", raiz)",
       "            hecho_id=uuid.uuid4()," + NL + "            hecho_row_version=leer(\"hechos_financieros\", raiz)")],
     [GI], '_g_respuesta(obs["r2"], hid, idempotente=True)'),
    ("M-T204-02b", "resultado falso en el replay: _resultado_existente devuelve idempotente False",
     [(CMP, "            idempotente=True," + NL, "            idempotente=False," + NL)],
     [GI], '_g_respuesta(obs["r2"], hid, idempotente=True)'),
    ("M-T204-04", "clasificacion erronea: el 55P03 del lock_timeout propio deja de ser plazo",
     [(UT, '    if sqlstate == "55P03" and peticion.lock_timeout_ms() > 0:' + NL,
       '    if False and sqlstate == "55P03":' + NL)],
     [GII], "assert _g_es_rama_ii("),
    ("M-T204-05", "aceptacion indebida de un compuesto con VINCULO INCOMPATIBLE: el replay no comprueba el componente "
                  "de prevision (ni el vinculo ni su prevision)",
     [(CMP, "        if d.prevision is not None:" + NL + "            p = d.prevision" + NL
            + "            comprobaciones.append(" + NL,
       "        if False:  # M-T204-05" + NL + "            p = d.prevision" + NL
       + "            comprobaciones.append(" + NL)],
     [CF], 'assert r.status_code == 409 and _cod(r) == "IDENTIDAD_REUTILIZADA_CON_OTRA_INTENCION", r.text'),
    ("M-T204-05b", "el replay escribe sin duplicar el hecho (auditoria adicional): compuesto alterado en el replay",
     [(CMP, "                if self._agregado_coincide(sesion, datos):" + NL
            + "                    return self._resultado_existente(sesion, datos)" + NL,
       "                if self._agregado_coincide(sesion, datos):" + NL
       + '                    __import__("app.repositories.auditoria_repository", fromlist=["registrar"]).registrar('
       + NL + '                        sesion, tabla="hechos_financieros", registro_id=raiz, accion="ACTUALIZAR",'
       + NL + '                        datos_antes_json="{}", datos_despues_json="{}", motivo="M-T204-05")' + NL
       + "                    return self._resultado_existente(sesion, datos)" + NL)],
     [GI], 'assert _g_delta(obs["t0"], _g_recuentos()) == _G_DELTA_T2'),
    ("M-T204-06", "[INSTRUMENTAL] se falsea el discriminante de solape: la sonda devuelve solapado sin espera real",
     [(T204F, '    p1, p2 = obs.get("pid1"), obs.get("pid2")' + NL,
       '    return True  # M-T204-06' + NL + '    p1, p2 = obs.get("pid1"), obs.get("pid2")' + NL)],
     [GI], "control independiente del bloqueo"),
    ("M-T204-07", "[INSTRUMENTAL] la adquisicion de P2 se mide como deteccion (t_acreditada en vez del retorno)",
     [(T204F, '        adquisicion = ret["t"] - obs["t_emision_p2"]' + NL,
       '        adquisicion = obs["t_acreditada"] - obs["t_emision_p2"]' + NL)],
     [CE], 'match="NO EJERCITADO: adquisicion de la raiz de P2"'),
]

ULTIMA = {"salida": ""}


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


@base_limpia_mutante.por_llamada
def correr(tests: list[str]) -> int:
    """pytest de tests/api con su rootdir (sin -x: todos los nodos declarados). rc != 0 si alguno falla."""
    cmd = [sys.executable, "-m", "pytest", *tests, "-q", "-p", "no:cacheprovider", "--rootdir=tests/api"]
    p = subprocess.run(cmd, cwd=RAIZ, capture_output=True)
    ULTIMA["salida"] = p.stdout.decode("utf-8", "replace") + p.stderr.decode("utf-8", "replace")
    return p.returncode


def por_discriminante(tests: list[str], firma: str, salida: str) -> bool:
    nombres = [t.split("::", 1)[1] for t in tests]
    lineas = salida.splitlines()
    falla_declarado = any(("FAILED" in l and n in l) for l in lineas for n in nombres)
    # El fallo de montaje se reconoce en las lineas de error «E   ...», no en el codigo fuente que pytest imprime
    # como contexto del traceback (que contiene el literal del mensaje de la asercion de montaje).
    montaje = any(l.startswith("E ") and "FALLO DE MONTAJE" in l for l in lineas)
    return falla_declarado and firma in salida and not montaje


def recuperar_si_pendiente() -> bool:
    if not JOURNAL.exists():
        return False
    j = json.loads(JOURNAL.read_text(encoding="utf-8"))
    for f in j["ficheros"]:
        ruta = RAIZ / f["fichero"]
        ruta.write_bytes(bytes.fromhex(f["original_hex"]))
        if sha(ruta.read_bytes()) != f["sha256"]:
            sys.exit(f"RECUPERACION FALLIDA: identidad no verificada en {f['fichero']}")
    JOURNAL.unlink()
    return True


def anotar(salida: pathlib.Path | None, linea: str) -> None:
    print(linea, flush=True)
    if salida is not None:
        with salida.open("a", encoding="utf-8") as f:
            f.write(linea + "\n")
            f.flush()
            os.fsync(f.fileno())


def main() -> None:
    if not os.getenv("GAPTO_TEST_DATABASE_URL"):
        sys.exit("Falta GAPTO_TEST_DATABASE_URL (base local desechable).")
    if recuperar_si_pendiente():
        sys.exit("Habia un mutante pendiente: restaurado y verificado. Resultado NO-PASS; relanzar.")
    solo = None
    if "--solo" in sys.argv:
        solo = set(sys.argv[sys.argv.index("--solo") + 1].split(","))
    salida = pathlib.Path(sys.argv[sys.argv.index("--salida") + 1]) if "--salida" in sys.argv else None
    dir_salidas = (pathlib.Path(sys.argv[sys.argv.index("--salidas-dir") + 1])
                   if "--salidas-dir" in sys.argv else None)
    elegidos = [mu for mu in MUTANTES if solo is None or mu[0] in solo]
    preflight = sorted({t for mu in elegidos for t in mu[3]} | {CA, CB, CC, CD, CE, CF})
    if correr(preflight) != 0:
        sys.exit("PREFLIGHT ROJO: no se muta nada.\n" + ULTIMA["salida"][-3000:])
    anotar(salida, f"PREFLIGHT VERDE ({len(preflight)} nodos)")
    veredictos = []
    for mid, motivo in NO_REPRESENTABLE.items():
        if solo is None or mid in solo:
            v = (mid, "NO_REPRESENTABLE", "-", motivo)
            veredictos.append(v)
            anotar(salida, " | ".join(v))
    for mid, desc, cambios, tests, firma in elegidos:
        ficheros = sorted({c[0] for c in cambios})
        originales = {f: (RAIZ / f).read_bytes() for f in ficheros}
        textos = {f: b.decode("utf-8") for f, b in originales.items()}
        aplicable = True
        for f, texto, sustituto in cambios:
            if textos[f].count(texto) != 1:
                aplicable = False
                break
            textos[f] = textos[f].replace(texto, sustituto)
        if not aplicable:
            v = (mid, "NO_CLASIFICABLE", "transformacion no aplicable", desc)
            veredictos.append(v)
            anotar(salida, " | ".join(v))
            continue
        # AJ-A1C-06: journal DURABLE (fsync del fichero) ANTES de mutar nada
        with open(JOURNAL, "w", encoding="utf-8") as fj:
            fj.write(json.dumps({"mutante": mid, "ficheros": [
                {"fichero": f, "original_hex": originales[f].hex(), "sha256": sha(originales[f])} for f in ficheros
            ]}))
            fj.flush()
            os.fsync(fj.fileno())
        resultado = "NO_CLASIFICABLE"
        try:
            for f in ficheros:
                (RAIZ / f).write_bytes(textos[f].encode("utf-8"))
            rc = correr(tests)
            if rc == 0:
                resultado = "VIVO"
            elif por_discriminante(tests, firma, ULTIMA["salida"]):
                resultado = "MUERTO"
            else:
                resultado = "MUERTE_NO_DISCRIMINANTE"
            if dir_salidas is not None:
                (dir_salidas / f"{mid}.txt").write_text(ULTIMA["salida"], encoding="utf-8")
        finally:
            ok = True
            for f in ficheros:
                (RAIZ / f).write_bytes(originales[f])
                ok = ok and sha((RAIZ / f).read_bytes()) == sha(originales[f])
            if ok:
                JOURNAL.unlink(missing_ok=True)
        if not ok:   # AJ-A1C-06: se CONSERVA el journal y se aborta sin reutilizar el arbol contaminado
            anotar(salida, f"{mid} | RESTAURACION_NO_VERIFICADA | journal conservado | ABORTO")
            sys.exit(f"RESTAURACION NO VERIFICADA en {mid}: journal conservado en {JOURNAL}; no se reutiliza el arbol")
        v = (mid, resultado if ok else "NO_CLASIFICABLE", ",".join(t.split("::", 1)[-1] for t in tests), desc)
        veredictos.append(v)
        anotar(salida, " | ".join(v))
    muertos = sum(1 for v in veredictos if v[1] == "MUERTO")
    anotar(salida, f"RESUMEN {muertos} muertos por su discriminante, NO_REPRESENTABLE declarados aparte / {len(veredictos)}")
    no_rep = sum(1 for v in veredictos if v[1] == "NO_REPRESENTABLE")
    sys.exit(0 if muertos + no_rep == len(veredictos) else 1)


if __name__ == "__main__":
    main()
