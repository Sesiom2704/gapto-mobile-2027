# ============================================================
# GAPTO MOBILE 2027
# Fichero: mutantes_f06_t4_a1_c12.py
# Ruta: scripts/dev/mutantes_f06_t4_a1_c12.py
# Descripcion: Arnes de mutacion de A1 c12 (F06 T4; mandato 52ebc57b…, contrato cebb0a9e… §6 y adenda AN-1..8):
#   M-C12-01..06. Mismo motor que mutantes_f06_t4_aj05.py (journal durable, preflight verde, restauracion verificada
#   por SHA-256, veredicto a disco en cuanto se conoce) y base limpia por llamada con clasificacion de la muerte
#   (scripts/dev/base_limpia_mutante.py; GAPTO_MUTANTES_CLASIFICACION). Ademas, un mutante solo cuenta como MUERTO si
#   el nodo discriminante declarado FALLA, la salida contiene la FIRMA de su oraculo (la linea de la asercion
#   pertinente en el traceback) y no hay «FALLO DE MONTAJE»; si muere por otra cosa: MUERTE_NO_DISCRIMINANTE (no cuenta).
#   Mutantes temporales: nada persiste tras la restauracion. Discriminantes: tests/api/test_314 (c12 y controles).
#   Uso: GAPTO_TEST_DATABASE_URL=<base desechable 0356> [GAPTO_MUTANTES_CLASIFICACION=<jsonl>]
#        python -u scripts/dev/mutantes_f06_t4_a1_c12.py [--solo ID,ID] [--salida fichero] [--salidas-dir dir]
#   No ejecutar en paralelo con otro arnes ni con la suite sobre el mismo arbol o cluster.
# Version: 0.1.0 (F06 T4 · A1 c12, mandato 52ebc57b…)
# Version: 0.2.1 (F06 T4 · A1 subsanacion): M-C12-04 actualizado a la linea nueva del finally de _c12_ejecutar (cierre
#   del control); en 0.2.0 su transformacion dejaba un IndentationError (muerte no discriminante, tirada conservada).
# Version: 0.2.0 (F06 T4 · A1 subsanacion, mandato 1c1706ae…): journal durable (fsync) antes de mutar y conservado si
#   la restauracion no se verifica (aborto sin reutilizar el arbol; AJ-A1C-06); M-C12-07 del limite ACUMULADO de la
#   conexion de control (AJ-A1C-01).
# Version: 0.1.1 (F06 T4 · A1 c12): el «FALLO DE MONTAJE» se busca solo en las lineas «E » del error; en 0.1.0 el
#   literal del mensaje, impreso como codigo fuente de contexto del traceback, clasificaba como no discriminantes las
#   muertes de M-C12-02 y M-C12-06 en la linea exacta de su oraculo (tirada 19:52, conservada).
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
JOURNAL = RAIZ / ".mutantes_f06_t4_a1_c12.journal.json"

MW = "backend/app/api/middleware_peticion.py"
PET = "backend/app/core/peticion.py"
CMP = "backend/app/services/compuesto_service.py"
AJ = "tests/api/aj05_helpers.py"
T314 = "tests/api/test_314_f06_t4_aj05_plazos_desenlaces.py"
T = T314 + "::"
C12 = T + "test_c12_respuesta_posterior_al_deadline_devuelve_el_resultado_real"
C1 = T + "test_c12_control_c1_sin_vencimiento"
C2A = T + "test_c12_control_c2a_release_y_commit_exterior_real"
C2B = T + "test_c12_control_c2b_release_y_rollback_exterior"
C3 = T + "test_c12_control_c3_fallo_al_pedir_el_commit_exterior"
LIM = T + "test_c12_control_limpieza_ante_salida_excepcional"
PRES = T + "test_c12_control_presupuesto_instrumental_agotado"

# (id, descripcion, [(fichero, texto exacto, sustituto)], discriminantes, firma del oraculo en la salida)
MUTANTES = [
    ("M-C12-01", "tras un COMMIT confirmado y el deadline vencido, la ruta devuelve 503 por plazo",
     [(MW, '                await send(msg)\n                return\n            if msg["type"] == "http.response.body"',
       '                if estado.fuera_de_plazo():\n                    msg = {**msg, "status": 503}\n'
       '                await send(msg)\n                return\n            if msg["type"] == "http.response.body"')],
     [C12], "assert r.status_code == 200, r.text"),
    ("M-C12-02", "se borra la marca de fuera de plazo del registro (fuera_de_plazo ausente o falso)",
     [(MW, '"fuera_de_plazo": estado.fuera_de_plazo(),', '"fuera_de_plazo": False,')],
     [C12], 'assert tr["fuera_de_plazo"] is inyectado, tr'),
    ("M-C12-03", "el gancho exterior se dispara tambien en el RELEASE de un savepoint (prematuro)",
     [(AJ, '"exterior": (outer is True and not sp) if outer is not None else None,', '"exterior": True,')],
     [C2A], 'assert x["estado_tras_release"] == _INTRANS and x["vistos_tras_release"] == 0, x'),
    ("M-C12-04", "sin finally: la limpieza no se ejecuta ante una salida excepcional",
     [(T314, '        if provocar:\n            raise AssertionError("salida excepcional provocada (control de limpieza)")\n'
             '    finally:\n        prov.limpiar()\n        obs.pop("control").close()\n',
       '        if provocar:\n            raise AssertionError("salida excepcional provocada (control de limpieza)")\n'
       '    except BaseException:\n        raise\n    prov.limpiar()\n    obs.pop("control").close()\n')],
     [LIM], 'assert t["prov"].antes_commit_exterior is None and t["prov"].despues_commit_exterior is None'),
    ("M-C12-05", "montaje con plazo A distinto de 8 s (configuracion): el gate lo rechaza",
     [(PET, 'PLAZO_CLASE_S: dict[str, float] = {"A": 8.0, "B": 40.0}',
       'PLAZO_CLASE_S: dict[str, float] = {"A": 9.0, "B": 40.0}')],
     [C12], 'assert pet.PLAZO_CLASE_S["A"] == 8.0 and pet.LOCK_TIMEOUT_CLASE_MS["A"] == 3000'),
    ("M-C12-06", "el replay registra una auditoria adicional (duplica auditoria sin crear negocio)",
     [(CMP, '                if self._agregado_coincide(sesion, datos):\n'
            '                    return self._resultado_existente(sesion, datos)\n',
       '                if self._agregado_coincide(sesion, datos):\n'
       '                    __import__("app.repositories.auditoria_repository", fromlist=["registrar"]).registrar(\n'
       '                        sesion, tabla="hechos_financieros", registro_id=raiz, accion="ACTUALIZAR",\n'
       '                        datos_antes_json="{}", datos_despues_json="{}", motivo="M-C12-06")\n'
       '                    return self._resultado_existente(sesion, datos)\n')],
     [C12], "_c12_sin_cambio_de_estado(antes, \"replay de c12\")"),
    ("M-C12-07", "la conexion de control no queda acotada por el restante ACUMULADO (limite propio holgado)",
     [(T314, "    temporizador = threading.Timer(restante, k.cancel)\n",
       "    temporizador = threading.Timer(3600.0, k.cancel)\n")],
     [PRES], 'match="cancelada al agotar el presupuesto acumulado"'),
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
    preflight = sorted({t for mu in elegidos for t in mu[3]} | {C1, C2B, C3, PRES})
    if correr(preflight) != 0:
        sys.exit("PREFLIGHT ROJO: no se muta nada.\n" + ULTIMA["salida"][-3000:])
    anotar(salida, f"PREFLIGHT VERDE ({len(preflight)} nodos)")
    veredictos = []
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
    anotar(salida, f"RESUMEN {muertos} muertos por su discriminante / {len(veredictos)}")
    sys.exit(0 if muertos == len(veredictos) else 1)


if __name__ == "__main__":
    main()
