#!/usr/bin/env python3
# ============================================================
# GAPTO MOBILE 2027
# Fichero: f06_fix_0357.py
# Ruta: scripts/mutantes/f06_fix_0357.py
# Descripcion: Arnes de mutantes de la CORRECCION de la 0357 (FIX-0357 1221 [F06-56], decisiones 17br/17bs, T-NEON-02): los
#   cuatro GRANT del apartado 6 se ejecutan bajo SET ROLE gapto_owner. Cada mutante es una sustitucion de texto EXACTO (debe
#   aparecer UNA sola vez, o es INVALIDO) sobre migrations/0357_f06_04b_revision_renta.sql; el oraculo es
#   tests/database/test_056_f06_fix0357_grants_no_superusuario.py (ejecuta la 0357 como rol no superusuario). Un mutante esta
#   MUERTO si pytest termina con codigo != 0.
#     F-01 vuelve a poner RESET ROLE antes de los GRANT (el defecto original)
#     F-02 quita GRANT UPDATE (vigente_hasta) al runtime
#     F-03 quita el SELECT de gapto_backup
#     F-04 el GRANT de INSERT/SELECT del historico va a otro rol (gapto_backup en lugar de gapto_runtime)
#     F-05 el runtime recibe ademas UPDATE sobre el historico
#     F-06 quita el RESET ROLE final (movido tras los GRANT)
#     F-07 el runtime recibe UPDATE sobre toda la tabla del tope (no solo vigente_hasta)
#   Guardas (D-181/D-192): journal JSON durable FUERA del repositorio (--salida) escrito ANTES de tocar el primer byte;
#   journal pendiente al arrancar -> restaura, verifica SHA-256 y aborta; restauracion verificada tras cada mutante;
#   preflight: control sin mutacion VERDE. Requiere GAPTO_TEST_DATABASE_URL (postgresql://, loopback, base desechable con la
#   0357 y rol con permiso para CREATE ROLE dentro de la transaccion de prueba).
# Uso: python -X utf8 -I scripts/mutantes/f06_fix_0357.py --salida <dir_evidencia>
# Version: 0.1.0 (FIX-0357 1221 [F06-56])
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
BASETEMP = pathlib.Path(os.environ.get("TEMP", ".")) / "fix0357_pytest"
RUNNER = RAIZ / "migrations" / "0357_f06_04b_revision_renta.sql"
ORACULO = ["tests/database/test_056_f06_fix0357_grants_no_superusuario.py"]

R1 = "GRANT SELECT, INSERT ON gapto.renta_revisiones TO gapto_runtime;\n"
MUTANTES = [
    ("F-01", R1, "RESET ROLE;\n" + R1),
    ("F-02", "GRANT UPDATE (vigente_hasta) ON gapto.contrato_topes_renta TO gapto_runtime;\n", ""),
    ("F-03", "GRANT SELECT ON gapto.renta_revisiones, gapto.contrato_topes_renta TO gapto_backup;\n", ""),
    ("F-04", R1, "GRANT SELECT, INSERT ON gapto.renta_revisiones TO gapto_backup;\n"),
    ("F-05", R1, "GRANT SELECT, INSERT, UPDATE ON gapto.renta_revisiones TO gapto_runtime;\n"),
    ("F-06", "gapto_backup;\n\nRESET ROLE;\n\nDO $postcheck_0357$", "gapto_backup;\n\nDO $postcheck_0357$"),
    ("F-07", "GRANT UPDATE (vigente_hasta) ON gapto.contrato_topes_renta TO gapto_runtime;\n",
     "GRANT UPDATE ON gapto.contrato_topes_renta TO gapto_runtime;\n"),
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
    resumen = {"migration_sha256": sha_ori, "mutantes": veredictos,
               "pass": all(v["veredicto"] == "MUERTO" for v in veredictos)}
    escribir_durable(salida / "veredicto_mutantes.json", json.dumps(resumen, indent=1).encode())
    print("PASS" if resumen["pass"] else "NO-PASS", f"{sum(v['veredicto']=='MUERTO' for v in veredictos)}/{len(veredictos)}")
    return 0 if resumen["pass"] else 1


if __name__ == "__main__":
    sys.exit(main())
