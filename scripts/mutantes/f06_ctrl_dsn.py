#!/usr/bin/env python3
# ============================================================
# GAPTO MOBILE 2027
# Fichero: f06_ctrl_dsn.py
# Ruta: scripts/mutantes/f06_ctrl_dsn.py
# Descripcion: Arnes de mutantes de la ALLOW-LIST por literal exacto de scripts/gates/control_conexion_en_evidencia.py (0.2.0;
#   F06 1222 CTRL-DSN [SIN-ID], T-CTRL-01 a, decision 17cd). Cada mutante es una sustitucion de texto EXACTO (UNA sola vez, o
#   INVALIDO) sobre el control; el oraculo es tests/gates/test_ctrl_dsn_allowlist.py y tests/gates/test_fixgate_redaccion_dsn.py
#   (menos el test que lanza un pytest anidado con base de datos y los del barrido 06c). MUERTO si pytest termina con codigo != 0.
#     C-01 se quita el delimitador de la izquierda (un prefijo pegado se admitiria)
#     C-02 se quita el fin de valor de la derecha (un sufijo pegado se admitiria)
#     C-03 la allow-list queda vacia
#     C-04 la sustitucion no se aplica
#     C-05 el centinela vuelve a ser un espacio (una clave de contrasena pegada antes del literal dejaria de contar)
#     C-06 los terminadores de valor se amplian a comillas, menor, mayor y parentesis (LITERAL + comilla + continuacion se admitiria)
#     C-07 el literal ya no se escapa (el punto seria un comodin)
#     C-08 se quita la alternativa entre comillas iguales
#     C-09 la allow-list admite ademas el mismo literal con otra contrasena
#     C-10 la version de la cabecera no sube
#     C-11 el control deja de desescapar entidades XML
#     C-12 se quita el extremo de texto como fin de valor (el literal al final del texto no se admitiria)
#   Guardas (D-181/D-192): journal JSON durable FUERA del repositorio (--salida) escrito ANTES de tocar el primer byte; journal
#   pendiente al arrancar -> restaura, verifica SHA-256 y aborta; restauracion verificada tras cada mutante; preflight: control sin
#   mutacion VERDE. El control es CRLF: el texto se normaliza a LF para casar y se devuelve a CRLF al escribir. El directorio
#   temporal de pytest sale de TEMP/TMP y NO de la carpeta de evidencia (los tests crean ficheros sinteticos con conexiones).
# Uso: python -X utf8 -I scripts/mutantes/f06_ctrl_dsn.py --salida <dir_evidencia>
# Version: 0.1.0 (F06 1222 CTRL-DSN [SIN-ID]; T-CTRL-01 a)
# ============================================================
from __future__ import annotations

import argparse
import hashlib
import json
import os
import pathlib
import subprocess
import sys
import tempfile

RAIZ = pathlib.Path(__file__).resolve().parents[2]
OBJETIVO = RAIZ / "scripts" / "gates" / "control_conexion_en_evidencia.py"
ORACULO = ["tests/gates/test_ctrl_dsn_allowlist.py", "tests/gates/test_fixgate_redaccion_dsn.py",
           "-k", "not test_052 and not barrido and not dsn_redactada and not fixture_dsn"]

MUTANTES = [
    ("C-01", '        r"(?<![^" + _IZQ + r"])" + c + r"(?:(?=[" + _FIN_VALOR + r"])|\\Z)"', '        c + r"(?:(?=[" + _FIN_VALOR + r"])|\\Z)"'),
    ("C-02", 'r"(?:(?=[" + _FIN_VALOR + r"])|\\Z)"', 'r""'),
    ("C-03", '"word=y",\n)\n', '"word=y",\n)[:0]\n'),
    ("C-04", '        t = rx.sub(_CENTINELA, t)\n', '        pass\n'),
    ("C-05", '_CENTINELA = "\\x00"', '_CENTINELA = " "'),
    ("C-06", '_FIN_VALOR = "\\\\s&;,)\\\\]}"', '_FIN_VALOR = "\\\\s&;,)\\\\]}\'\\"<>("'),
    ("C-07", '    c = re.escape(lit)\n', '    c = lit\n'),
    ("C-08", 'r"|(?<=\')" + c + r"(?=\')|(?<=\\")" + c + r\'(?=")\'', 'r""'),
    ("C-09", '"word=y",\n)\n', '"word=y",\n    "host=db.neon.example port=5432 dbname=gapto2027_dev user=x pass" "word=z",\n)\n'),
    ("C-10", '# Version: 0.2.0 (F06', '# Version: 0.2.1 (F06'),
    ("C-11", '    for _ in range(3):', '    for _ in range(0):'),
    ("C-12", 'r"(?:(?=[" + _FIN_VALOR + r"])|\\Z)"', 'r"(?=[" + _FIN_VALOR + r"])"'),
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


def correr_oraculo(basetemp: pathlib.Path) -> tuple[int, str]:
    r = subprocess.run([sys.executable, "-X", "utf8", "-I", "-m", "pytest", *ORACULO, "-q", "-x", "-p", "no:cacheprovider",
                        "--rootdir", str(RAIZ), "--basetemp", str(basetemp)], cwd=RAIZ, capture_output=True, text=True, timeout=900)
    ultima = (r.stdout.strip().splitlines() or [""])[-1]
    return r.returncode, ultima


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--salida", required=True)
    a = ap.parse_args()
    salida = pathlib.Path(a.salida).resolve()
    if RAIZ in salida.parents or salida == RAIZ:
        print("la salida debe estar FUERA del repositorio", file=sys.stderr)
        return 2
    salida.mkdir(parents=True, exist_ok=True)
    basetemp = pathlib.Path(os.environ.get("TEMP") or os.environ.get("TMP") or tempfile.gettempdir()) / "ctrldsn_pytest"
    if salida in basetemp.parents or basetemp == salida:
        print("el directorio temporal de pytest no puede estar dentro de la evidencia (TEMP/TMP)", file=sys.stderr)
        return 2
    journal = salida / "journal_pendiente.json"
    original = OBJETIVO.read_bytes()
    sha_ori = sha(original)
    if journal.exists():
        j = json.loads(journal.read_text(encoding="utf-8"))
        escribir_durable(OBJETIVO, bytes.fromhex(j["bytes_hex"]))
        ok = sha(OBJETIVO.read_bytes()) == j["sha256"]
        print("journal pendiente: restaurado", "OK" if ok else "SHA DISTINTO", "-> NO-PASS")
        if ok:
            journal.unlink()
        return 3
    rc0, ult0 = correr_oraculo(basetemp)
    if rc0 != 0:
        print("PREFLIGHT: el control sin mutacion NO es verde -> NO-PASS", ult0)
        return 3
    print("preflight verde:", ult0, flush=True)
    texto = original.decode("utf-8").replace("\r\n", "\n")
    veredictos = []
    for mid, viejo, nuevo in MUTANTES:
        if texto.count(viejo) != 1:
            veredictos.append({"id": mid, "veredicto": "INVALIDO", "ocurrencias": texto.count(viejo)})
            print(mid, "INVALIDO", texto.count(viejo), flush=True)
            continue
        mutado = texto.replace(viejo, nuevo).replace("\n", "\r\n").encode("utf-8")
        escribir_durable(journal, json.dumps({"sha256": sha_ori, "bytes_hex": original.hex(), "mutante": mid}).encode())
        try:
            escribir_durable(OBJETIVO, mutado)
            rc, ult = correr_oraculo(basetemp)
        finally:
            escribir_durable(OBJETIVO, original)
        if sha(OBJETIVO.read_bytes()) != sha_ori:
            print("RESTAURACION NO VERIFICADA -> abortado")
            return 3
        journal.unlink()
        veredictos.append({"id": mid, "veredicto": "MUERTO" if rc != 0 else "SUPERVIVIENTE", "rc": rc, "pytest": ult})
        print(mid, veredictos[-1]["veredicto"], ult, flush=True)
    resumen = {"objetivo_sha256": sha_ori, "mutantes": veredictos,
               "pass": all(v["veredicto"] == "MUERTO" for v in veredictos)}
    escribir_durable(salida / "veredicto_mutantes.json", json.dumps(resumen, indent=1).encode())
    print("PASS" if resumen["pass"] else "NO-PASS", f"{sum(v['veredicto'] == 'MUERTO' for v in veredictos)}/{len(veredictos)}")
    return 0 if resumen["pass"] else 1


if __name__ == "__main__":
    sys.exit(main())
