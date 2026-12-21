#!/usr/bin/env python3
# ============================================================
# GAPTO MOBILE 2027
# Fichero: f06_fix_gate.py
# Ruta: scripts/mutantes/f06_fix_gate.py
# Descripcion: Arnes de mutantes de la EXCLUSION de test_052/test_056 del gate de proveedor en scripts/postgres/run_clean_room.py
#   (0.27.0; FIX-GATE 1221, decision 17bt). Cada mutante es una sustitucion de texto EXACTO (UNA sola vez, o INVALIDO); el
#   oraculo es tests/database/test_057 y test_053. MUERTO si pytest termina con codigo != 0.
#     X-01 amplia la lista de excluidos con un tercer modulo (test_048)
#     X-02 la lista de excluidos pierde un modulo (test_056)
#     X-03 el veredicto deja de aplicar razones_gate_proveedor
#     X-04 razones_gate_proveedor tolera cualquier ausente (no resta solo los declarados)
#     X-05 razones_gate_proveedor no resta los declarados (los rechaza tambien)
#     X-06 modulos_de_la_suite deja de leer tests/backend
#     X-07 el veredicto deja de fallar cerrado sin lista de modulos
#     X-08 el motivo pierde su texto (neondb_owner)
#     X-09 argumentos_pytest_gate_proveedor devuelve lista vacia
#     X-10 el bloque del manifiesto no escribe el motivo (lista vacia)
#     X-11 el veredicto aplica la exclusion SIN el flag (siempre activo)
#     X-12 VERSION_RUNNER vuelve a 0.26.0
#   Guardas (D-181/D-192): journal JSON durable FUERA del repositorio (--salida) escrito ANTES de tocar el primer byte;
#   journal pendiente al arrancar -> restaura, verifica SHA-256 y aborta; restauracion verificada tras cada mutante;
#   preflight: control sin mutacion VERDE.
# Uso: python -X utf8 -I scripts/mutantes/f06_fix_gate.py --salida <dir_evidencia>
# Version: 0.1.0 (FIX-GATE 1221 [F06-56])
# ============================================================
from __future__ import annotations

import argparse
import hashlib
import json
import os
import pathlib
import subprocess
import sys

RAIZ = pathlib.Path(__file__).resolve().parents[2]
BASETEMP = pathlib.Path(os.environ.get("TEMP", ".")) / "fixgate_pytest"
RUNNER = RAIZ / "scripts" / "postgres" / "run_clean_room.py"
ORACULO = ["tests/database/test_057_f06_fixgate_exclusion_gate_proveedor.py",
           "tests/database/test_053_runner_cobertura_contrato_heads.py"]

MUTANTES = [
    ("X-01", '    "test_052_envdev_sin_fixtures": (\n', '    "test_048_f06_cat_viv_0353": ("x"),\n    "test_052_envdev_sin_fixtures": (\n'),
    ("X-02", '    "test_056_f06_fix0357_grants_no_superusuario": (\n', '    "test_056_f06_fix0357_grants_no_superusuario_X": (\n'),
    ("X-03", '            razones.extend(razones_gate_proveedor(junit, modulos_repo))\n', '            pass\n'),
    ("X-04", 'ausentes = sorted(modulos_repo - ejecutados - set(TESTS_SOLO_LOCALES_EN_GATE_PROVEEDOR))', 'ausentes = []'),
    ("X-05", 'ausentes = sorted(modulos_repo - ejecutados - set(TESTS_SOLO_LOCALES_EN_GATE_PROVEEDOR))', 'ausentes = sorted(modulos_repo - ejecutados)'),
    ("X-06", 'DIRECTORIOS_DE_SUITE_GATE = ("tests/database", "tests/backend")', 'DIRECTORIOS_DE_SUITE_GATE = ("tests/database",)'),
    ("X-07", 'razones.append("gate de proveedor: falta la lista de modulos de la suite (fail-closed)")', 'pass'),
    ("X-08", 'no disponibles para neondb_owner: el bootstrap de "', 'no disponibles: el bootstrap de "'),
    ("X-09", '    return [f"--ignore=tests/database/{m}.py" for m in sorted(TESTS_SOLO_LOCALES_EN_GATE_PROVEEDOR)]', '    return []'),
    ("X-10", '"excluidos_solo_locales": dict(sorted(TESTS_SOLO_LOCALES_EN_GATE_PROVEEDOR.items())),', '"excluidos_solo_locales": {},'),
    ("X-11", '    if gate_proveedor and not faltan_junit:\n        if modulos_repo is None:', '    if True and not faltan_junit:\n        if modulos_repo is None:'),
    ("X-12", 'VERSION_RUNNER = "0.27.0"', 'VERSION_RUNNER = "0.26.0"'),
]


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def escribir_durable(ruta: pathlib.Path, datos: bytes) -> None:
    tmp = ruta.with_suffix(ruta.suffix + ".tmp")
    with open(tmp, "wb") as f:
        f.write(datos)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, ruta)


def correr_oraculo() -> int:
    r = subprocess.run([sys.executable, "-X", "utf8", "-I", "-m", "pytest", *ORACULO, "-q", "-x", "-p", "no:cacheprovider",
                        "--rootdir", str(RAIZ), "--basetemp", str(BASETEMP)], cwd=RAIZ, capture_output=True, text=True, timeout=900)
    return r.returncode


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--salida", required=True)
    a = ap.parse_args()
    salida = pathlib.Path(a.salida).resolve()
    if RAIZ in salida.parents or salida == RAIZ:
        print("la salida debe estar FUERA del repositorio", file=sys.stderr)
        return 2
    salida.mkdir(parents=True, exist_ok=True)
    global BASETEMP
    BASETEMP = salida / "pytest_tmp"
    journal = salida / "journal_pendiente.json"
    original = RUNNER.read_bytes()
    sha_ori = sha(original)
    if journal.exists():
        j = json.loads(journal.read_text(encoding="utf-8"))
        escribir_durable(RUNNER, bytes.fromhex(j["bytes_hex"]))
        ok = sha(RUNNER.read_bytes()) == j["sha256"]
        print("journal pendiente: restaurado", "OK" if ok else "SHA DISTINTO", "-> NO-PASS")
        if ok:
            journal.unlink()
        return 3
    if correr_oraculo() != 0:
        print("PREFLIGHT: el control sin mutacion NO es verde -> NO-PASS")
        return 3
    texto = original.decode("utf-8")
    veredictos = []
    for mid, viejo, nuevo in MUTANTES:
        if texto.count(viejo) != 1:
            veredictos.append({"id": mid, "veredicto": "INVALIDO", "ocurrencias": texto.count(viejo)})
            continue
        mutado = texto.replace(viejo, nuevo).encode("utf-8")
        escribir_durable(journal, json.dumps({"sha256": sha_ori, "bytes_hex": original.hex(), "mutante": mid}).encode())
        try:
            escribir_durable(RUNNER, mutado)
            rc = correr_oraculo()
        finally:
            escribir_durable(RUNNER, original)
        if sha(RUNNER.read_bytes()) != sha_ori:
            print("RESTAURACION NO VERIFICADA -> abortado")
            return 3
        journal.unlink()
        veredictos.append({"id": mid, "veredicto": "MUERTO" if rc != 0 else "SUPERVIVIENTE", "rc": rc})
        print(mid, veredictos[-1]["veredicto"], flush=True)
    resumen = {"runner_sha256": sha_ori, "mutantes": veredictos,
               "pass": all(v["veredicto"] == "MUERTO" for v in veredictos)}
    escribir_durable(salida / "veredicto_mutantes.json", json.dumps(resumen, indent=1).encode())
    print("PASS" if resumen["pass"] else "NO-PASS", f"{sum(v['veredicto']=='MUERTO' for v in veredictos)}/{len(veredictos)}")
    return 0 if resumen["pass"] else 1


if __name__ == "__main__":
    sys.exit(main())
