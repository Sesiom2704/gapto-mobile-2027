#!/usr/bin/env python3
# ============================================================
# GAPTO MOBILE 2027
# Fichero: f06_gate_0357.py
# Ruta: scripts/mutantes/f06_gate_0357.py
# Descripcion: Arnes de mutantes del REGISTRO de la 0357 en scripts/postgres/run_clean_room.py (0.27.0; GATE-0357 1221,
#   decision 17bl-4 T-GATE-01 a). Cada mutante es una sustitucion de texto EXACTO (debe aparecer UNA sola vez, o es
#   INVALIDO) que quita o altera el registro; el oraculo es tests/database/test_053 mas el test de fichero de test_055
#   (sin base de datos). Un mutante esta MUERTO si pytest termina con codigo != 0 (con 1 = fallo de test).
#     G-01 quita el contrato de CONTRATOS_POR_HEAD
#     G-02 quita las huellas de HUELLAS_D111_POR_HEAD
#     G-03 quita 0357 de HEADS_QUE_EXIGEN_REFERENCIA_D111
#     G-04 altera una huella (h3_indices)
#     G-05 altera los recuentos
#     G-06 quita test_055 de TESTS_EXIGIDOS_POR_HEAD de 0357
#     G-07 altera un valor del contrato (funciones 36 -> 35)
#     G-08 el contrato por defecto sube a 0357 (debe seguir en 0355)
#     G-09 la version del runner vuelve a 0.24.0
#   Guardas (D-181/D-192): journal JSON durable FUERA del repositorio (--salida) escrito ANTES de tocar el primer byte;
#   journal pendiente al arrancar -> restaura, verifica SHA-256 y aborta; restauracion verificada tras cada mutante;
#   preflight: runner sin cambios respecto al SHA declarado y control sin mutacion VERDE.
# Uso: python -X utf8 -I scripts/mutantes/f06_gate_0357.py --salida <dir_evidencia>
# Version: 0.1.2 (FIX-GATE 1221 [F06-56]: G-09 reanclado a VERSION_RUNNER 0.27.0; sigue mutando a 0.24.0)
# Version: 0.1.1 (FIX-0357 1221 [F06-56]: G-09 reanclado a VERSION_RUNNER 0.26.0; sigue mutando a 0.24.0)
# Version: 0.1.0 (GATE-0357 1221 [SIN-ID])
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
BASETEMP = pathlib.Path(os.environ.get("TEMP", ".")) / "gate0357_pytest"
RUNNER = RAIZ / "scripts" / "postgres" / "run_clean_room.py"
ORACULO = ["tests/database/test_053_runner_cobertura_contrato_heads.py",
           "tests/database/test_055_f06_04b_0357_revision_renta.py::test_0357_registrada_en_el_runner_y_no_en_envdev",
           "tests/database/test_040_d180_veredicto_por_alcance.py"]

MUTANTES = [
    ("G-01", '    "0357": CONTRATO_0357_PROVISIONAL,\n', ''),
    ("G-02", 'HUELLAS_D111_POR_HEAD["0357"] = HUELLAS_D111_0357_PROVISIONAL\n', 'pass\n'),
    ("G-03", '"0355", "0356", "0357")', '"0355", "0356")'),
    ("G-04", '"h3_indices":     "ea5b2393cbc389ed0cf17c619d038811",\n    "h4_policies":    "d04f1af37a62b4ae05201b8249b76e74",\n    "h5_triggers":    "f7bb7df79b25bfe3e0a2e19a8ed96016",\n    "h6_funciones":   "62b250b56a32ea3ee0a7a2c6e4448ed7",\n    "h7_grants":      "c3bb0344eeb3feadfe7ab7d68d5b1e2e",\n    "h8_vistas":      "bc29f409364899f99402b8ed06f77149",\n    "recuentos":      "818/685/298/84/70/36/1047/3",\n}\n\n# F06 1221',
     '"h3_indices":     "ea5b2393cbc389ed0cf17c619d038812",\n    "h4_policies":    "d04f1af37a62b4ae05201b8249b76e74",\n    "h5_triggers":    "f7bb7df79b25bfe3e0a2e19a8ed96016",\n    "h6_funciones":   "62b250b56a32ea3ee0a7a2c6e4448ed7",\n    "h7_grants":      "c3bb0344eeb3feadfe7ab7d68d5b1e2e",\n    "h8_vistas":      "bc29f409364899f99402b8ed06f77149",\n    "recuentos":      "818/685/298/84/70/36/1047/3",\n}\n\n# F06 1221'),
    ("G-05", '"recuentos":      "818/685/298/84/70/36/1047/3",\n}\n\n# F06 1221', '"recuentos":      "818/685/298/84/70/36/1047/4",\n}\n\n# F06 1221'),
    ("G-06", '             "test_051_f06_t4_0356_g2_dedup",\n             "test_055_f06_04b_0357_revision_renta"),', '             "test_051_f06_t4_0356_g2_dedup"),'),
    ("G-07", '"funciones": 36, "triggers_no_internos": 70,', '"funciones": 35, "triggers_no_internos": 70,'),
    ("G-08", 'CONTRATO_POR_DEFECTO = CONTRATO_0355', 'CONTRATO_POR_DEFECTO = CONTRATO_0357_PROVISIONAL'),
    ("G-09", 'VERSION_RUNNER = "0.27.0"', 'VERSION_RUNNER = "0.24.0"'),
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
