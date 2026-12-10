# ============================================================
# GAPTO MOBILE 2027
# Fichero: mutantes_t5_op8_hmap01.py
# Ruta: scripts/dev/mutantes_t5_op8_hmap01.py
# Descripcion: Arnes de mutacion de H-MAP-01 (F06 T5 · op 8; PROPUESTA_HMAP01 v0.1 §4.4, mandato e9ee169c… bloque A):
#   M-H1..M-H7 sobre la correccion de la particion de fianzas de COLA-AR. Motor de los arneses N1 (journal DURABLE con
#   fsync antes de mutar; restauracion verificada por SHA-256; si no se verifica, se CONSERVA el journal y se aborta
#   sin reutilizar el arbol). Un mutante solo cuenta como MUERTO si Jest falla en al menos uno de SUS tests
#   discriminantes declarados y la salida no muestra un fallo de compilacion o de carga (SyntaxError, TS, Cannot find,
#   «Test suite failed to run»); si no: MUERTE_NO_DISCRIMINANTE (no cuenta).
#   Uso: python -u scripts/dev/mutantes_t5_op8_hmap01.py [--solo ID,ID] [--salida fichero] [--salidas-dir dir]
#   No ejecutar en paralelo con otro arnes sobre el mismo arbol.
# Version: 0.1.0 (F06 T5 · op 8, H-MAP-01, N1; mandato e9ee169c…)
# Version: 0.1.1 (F06 T5 · op 8, H-MAP-01): Jest se lanza con node (node_modules/jest/bin/jest.js), no con npx.cmd: en
#   Windows cmd.exe tomaba el «|» del patron -t como tuberia y Jest no se ejecutaba (tirada 1 conservada); M-H6 se
#   discrimina con H-03b (la guarda de alPrimerPlano es defensa en profundidad tras la baja del oyente).
# Version: 0.1.2 (F06 T5 · op 8, H-MAP-01): M-H5 anade H-08b (retirada mientras la anterior espera la escritura previa
#   al POST); en la tirada 2 M-H5 y M-H6 quedaron VIVOS sin esos discriminantes (tirada conservada).
# ============================================================

from __future__ import annotations

import hashlib
import json
import os
import pathlib
import re
import subprocess
import sys

RAIZ = pathlib.Path(__file__).resolve().parents[2]
MOBILE = RAIZ / "mobile"
JOURNAL = RAIZ / ".mutantes_t5_op8_hmap01.journal.json"
TEST = "__tests__/t5_op8_hmap01.test.tsx"
K = "mobile/src/components/ColaAccionRapida.tsx"
CT = "mobile/src/screens/ContratosScreen.tsx"
C = "mobile/src/state/colaAccionRapida.ts"
NL = chr(10)

# (id, descripcion, [(fichero, texto exacto, sustituto)], tests discriminantes (prefijo del nombre))
MUTANTES = [
    ("M-H1", "ContratosFlujo vuelve a crear un cliente de fianza por montaje",
     [(CT, "  const fianza = useMemo(() => p.clienteFianza ?? clienteFianzaApp(), [p.clienteFianza]);" + NL,
       "  const fianza = useMemo(() => p.clienteFianza ?? crearClienteFianza(configApi), [p.clienteFianza]);" + NL)],
     ["H-01"]),
    ("M-H2", "la autoridad anterior no da de baja su oyente de AppState",
     [(K, "    anterior.baja();" + NL, "")], ["H-02"]),
    ("M-H3", "una instancia retirada sigue encolando escrituras (persistir)",
     [(C, "    if (this.retirada) return false; // H-MAP-01: una retirada no encola escrituras (las ya encoladas terminan)" + NL, "")],
     ["H-03", "H-07", "H-08", "H-10"]),
    ("M-H4", "la sucesora adopta sin esperar la cadena de escrituras de la anterior",
     [(C, "    if (this.bloqueante) await this.cadena; // H-MAP-01: nunca leer mientras la autoridad anterior aún escribe" + NL, "")],
     ["H-04", "H-09"]),
    ("M-H5", "ausente() ignora la retirada (la anterior sigue enviando)",
     [(C, "    return this.retirada || !this.primerPlano ||", "    return !this.primerPlano ||")],
     ["H-05", "H-08", "H-08b", "H-10"]),
    ("M-H6", "una retirada sigue reanudando y reescribiendo al volver a primer plano",
     [(C, "    if (this.retirada) return; // H-MAP-01: una instancia retirada no reanuda ni reescribe el almacén" + NL, "")],
     ["H-03b"]),
    ("M-H7", "la sucesora no espera a la retirada de la anterior",
     [(K, "    nueva.esperarAntes(anterior.cola.retirar());" + NL, "    void anterior.cola.retirar();" + NL)],
     ["H-04", "H-09"]),
]
INFRA = re.compile(r"SyntaxError|Test suite failed to run|Cannot find module|error TS\d+|is not a function \(it is undefined\)")


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def correr(tests: list[str] | None) -> tuple[int, str]:
    cmd = ["node", str(MOBILE / "node_modules" / "jest" / "bin" / "jest.js"), TEST, "--silent", "--ci"]
    if tests:
        cmd += ["-t", "|".join(re.escape(t) for t in tests)]
    p = subprocess.run(cmd, cwd=MOBILE, capture_output=True)
    return p.returncode, p.stdout.decode("utf-8", "replace") + p.stderr.decode("utf-8", "replace")


def por_discriminante(tests: list[str], salida: str) -> bool:
    fallidos = re.findall(r"●\s+(H-\d+[a-z]?)[\s:(]", salida)
    return any(f in tests for f in fallidos) and not INFRA.search(salida)


def recuperar_si_pendiente() -> bool:
    if not JOURNAL.exists():
        return False
    j = json.loads(JOURNAL.read_text(encoding="utf-8"))
    for f in j["ficheros"]:
        ruta = RAIZ / f["fichero"]
        ruta.write_bytes(bytes.fromhex(f["original_hex"]))
        if sha(ruta.read_bytes()) != f["sha256"]:
            sys.exit(f"RECUPERACION FALLIDA: identidad no verificada en {f['fichero']}; journal conservado")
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
    if recuperar_si_pendiente():
        sys.exit("Habia un mutante pendiente: restaurado y verificado. Resultado NO-PASS; relanzar.")
    solo = set(sys.argv[sys.argv.index("--solo") + 1].split(",")) if "--solo" in sys.argv else None
    salida = pathlib.Path(sys.argv[sys.argv.index("--salida") + 1]) if "--salida" in sys.argv else None
    dir_s = pathlib.Path(sys.argv[sys.argv.index("--salidas-dir") + 1]) if "--salidas-dir" in sys.argv else None
    elegidos = [m for m in MUTANTES if solo is None or m[0] in solo]
    rc, out = correr(None)
    if rc != 0:
        sys.exit("PREFLIGHT ROJO: no se muta nada.\n" + out[-3000:])
    anotar(salida, "PREFLIGHT VERDE (fichero completo)")
    veredictos = []
    for mid, desc, cambios, tests in elegidos:
        ficheros = sorted({c[0] for c in cambios})
        originales = {f: (RAIZ / f).read_bytes() for f in ficheros}
        textos = {f: b.decode("utf-8") for f, b in originales.items()}
        if any(textos[f].count(a) != 1 for f, a, _ in cambios):
            v = (mid, "NO_CLASIFICABLE", "transformacion no aplicable", desc)
            veredictos.append(v)
            anotar(salida, " | ".join(v))
            continue
        for f, a, z in cambios:
            textos[f] = textos[f].replace(a, z)
        with open(JOURNAL, "w", encoding="utf-8") as fj:   # journal DURABLE antes de mutar
            fj.write(json.dumps({"mutante": mid, "ficheros": [
                {"fichero": f, "original_hex": originales[f].hex(), "sha256": sha(originales[f])} for f in ficheros]}))
            fj.flush()
            os.fsync(fj.fileno())
        resultado = "NO_CLASIFICABLE"
        try:
            for f in ficheros:
                (RAIZ / f).write_bytes(textos[f].encode("utf-8"))
            rc, out = correr(tests)
            resultado = "VIVO" if rc == 0 else ("MUERTO" if por_discriminante(tests, out) else "MUERTE_NO_DISCRIMINANTE")
            if dir_s is not None:
                (dir_s / f"{mid}.txt").write_text(out, encoding="utf-8")
        finally:
            ok = True
            for f in ficheros:
                (RAIZ / f).write_bytes(originales[f])
                ok = ok and sha((RAIZ / f).read_bytes()) == sha(originales[f])
            if ok:
                JOURNAL.unlink(missing_ok=True)
        if not ok:
            anotar(salida, f"{mid} | RESTAURACION_NO_VERIFICADA | journal conservado | ABORTO")
            sys.exit(f"RESTAURACION NO VERIFICADA en {mid}: journal conservado en {JOURNAL}")
        v = (mid, resultado, ",".join(tests), desc)
        veredictos.append(v)
        anotar(salida, " | ".join(v))
    muertos = sum(1 for v in veredictos if v[1] == "MUERTO")
    anotar(salida, f"RESUMEN {muertos} muertos por su discriminante / {len(veredictos)}")
    sys.exit(0 if muertos == len(veredictos) else 1)


if __name__ == "__main__":
    main()
