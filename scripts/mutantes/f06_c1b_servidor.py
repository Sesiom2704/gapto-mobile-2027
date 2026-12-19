#!/usr/bin/env python3
# ============================================================
# GAPTO MOBILE 2027
# Fichero: f06_c1b_servidor.py
# Ruta: scripts/mutantes/f06_c1b_servidor.py
# Descripcion: F06 1217t C1B [F06-18]. Arnes de mutantes de texto exacto para el servidor de C1B: L-HIP emite
#   `prevision_id` por cuota con identidad unica (backend/app/hipotecas/lecturas.py 0.8.0). Cada mutante se aplica,
#   se ejecuta test_472 (suite discriminante) y se exige que FALLE. Antes de mutar escribe un journal durable
#   FUERA del repo (SHA-256 y bytes originales); si hay un journal pendiente (tirada interrumpida) restaura,
#   verifica el SHA-256 y aborta. Restaura siempre verificando el SHA-256.
#   Uso: GAPTO_TEST_DATABASE_URL=postgresql://... python -X utf8 -I scripts/mutantes/f06_c1b_servidor.py [--lista]
# Version: 0.1.0 (F06 1217t C1B [F06-18]; STOP-1/STOP-2 de C1B, recomendada 17r-2 a)
# ============================================================
from __future__ import annotations

import base64
import hashlib
import json
import os
import pathlib
import subprocess
import sys

RAIZ = pathlib.Path(__file__).resolve().parents[2]
JOURNAL = pathlib.Path("C:/DEV/evidencia_1217t/c1b_b4/mut/_journal_c1b.json")
FICHERO = "backend/app/hipotecas/lecturas.py"
SUITE = ["tests/api/test_472_f06_c1b_lhip_prevision_id.py"]

# (id, texto exacto original, texto mutado)
MUTANTES = [
    ("M-C1B-01", '"prevision_id": prevision_id if prevision_id in identidad_unica else None,',
     '"prevision_id": None,'),
    ("M-C1B-02", '"prevision_id": prevision_id if prevision_id in identidad_unica else None,',
     '"prevision_id": prevision_id,'),
    ("M-C1B-03", '"WHERE x.prevision_id = q.prevision_id) = 1", (fid,))}',
     '"WHERE x.prevision_id = q.prevision_id) >= 1", (fid,))}'),
    ("M-C1B-04", '"WHERE x.prevision_id = q.prevision_id) = 1", (fid,))}',
     '"WHERE x.financiacion_entidad_id = q.financiacion_entidad_id) = 1", (fid,))}'),
    ("M-C1B-05", '"prevision_id": prevision_id if prevision_id in identidad_unica else None,',
     '"prevision_id": version_id if prevision_id in identidad_unica else None,'),
    ("M-C1B-06", '"WHERE q.financiacion_entidad_id = %s AND (SELECT count(*)',
     '"WHERE (SELECT count(*)'),
]


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def restaurar_journal() -> bool:
    if not JOURNAL.exists():
        return False
    d = json.loads(JOURNAL.read_text(encoding="utf-8"))
    original = base64.b64decode(d["bytes"])
    assert sha(original) == d["sha256"], "journal corrupto"
    (RAIZ / d["fichero"]).write_bytes(original)
    assert sha((RAIZ / d["fichero"]).read_bytes()) == d["sha256"], "restauracion no verificada"
    JOURNAL.unlink()
    return True


def main() -> int:
    if "--lista" in sys.argv:
        for i, _, _ in MUTANTES:
            print(i)
        return 0
    JOURNAL.parent.mkdir(parents=True, exist_ok=True)
    if restaurar_journal():
        print("NO-PASS: habia un journal pendiente; fichero restaurado y verificado. Repite la tirada.")
        return 2
    ruta = RAIZ / FICHERO
    original = ruta.read_bytes()
    texto = original.decode("utf-8")
    resultados = {}
    for ident, antes, despues in MUTANTES:
        if texto.count(antes) != 1:
            resultados[ident] = "INVALIDO (texto original no unico)"
            continue
        JOURNAL.write_text(json.dumps({"fichero": FICHERO, "sha256": sha(original),
                                       "bytes": base64.b64encode(original).decode()}), encoding="utf-8")
        try:
            ruta.write_bytes(texto.replace(antes, despues).encode("utf-8"))
            r = subprocess.run([sys.executable, "-X", "utf8", "-I", "-m", "pytest", *SUITE, "-q", "-x",
                                "-p", "no:cacheprovider", "--rootdir=tests/api"], cwd=RAIZ, capture_output=True,
                               text=True, env=os.environ.copy())
            resultados[ident] = "MUERTO" if r.returncode != 0 else "VIVO"
        finally:
            ruta.write_bytes(original)
            assert sha(ruta.read_bytes()) == sha(original), "restauracion no verificada"
            JOURNAL.unlink(missing_ok=True)
        print(ident, resultados[ident], flush=True)
    vivos = [k for k, v in resultados.items() if v != "MUERTO"]
    print("RESUMEN:", json.dumps(resultados), "VIVOS/INVALIDOS:", vivos)
    return 0 if not vivos else 1


if __name__ == "__main__":
    sys.exit(main())
