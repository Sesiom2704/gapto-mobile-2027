#!/usr/bin/env python3
# ============================================================
# GAPTO MOBILE 2027
# Fichero: f06_1217t_b4_s4.py
# Ruta: scripts/mutantes/f06_1217t_b4_s4.py
# Descripcion: Arnes de mutantes de la tarjeta B4-S4 (F06 1217t B4 [F06-27], MUT-B4): decisiones propias de la union de
#   KO-SWIPE con la op 8 en `colaAccionRapida.ts`. M-B4S4-a: `encolar` sin la guarda de `retirada`; M-B4S4-b: `encolar`
#   sin la guarda de almacen ilegible bloqueante; M-B4S4-c: `relecturaAcreditaFallo` lee `claveDe` en lugar de
#   `claveAlmacen`. Reutiliza el MOTOR de f06_ko_swipe.py (journal durable con bytes originales antes de mutar, restauracion
#   verificada por SHA-256, control sin mutacion, veredictos MUERTO / MUERTO_SIN_CAUSA / MUERTO_POR_OTRO / VIVO / INVALIDO;
#   si hay un journal de una tirada interrumpida, restaura, verifica y ABORTA). Discriminantes: Jest
#   mobile/__tests__/t1217t_b4_guardas_encolar.test.ts. Solo copia local desechable.
#   Uso (desde la raiz del worktree): python -X utf8 -u scripts/mutantes/f06_1217t_b4_s4.py --salida C:/DEV/evidencia_1217t/<carpeta>
#   Si se modifica una linea protegida por un mutante, hay que actualizar su texto aqui.
# Version: 0.1.0 (F06 1217t B4 [F06-27], MUT-B4)
# ============================================================
from __future__ import annotations

import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import f06_ko_swipe as ko  # noqa: E402

J = "t1217t_b4_guardas_encolar.test.ts"
COLA = ko.COLA
ENC = "  private encolar(n: NuevaIntencion): boolean {\n"
G_RET = "    if (this.retirada) return false; // H-MAP-01\n"
G_ILE = "    if (this.bloqueante && this.ilegibleDe !== null) return false; // C-6 B: almacén ilegible\n"

def _correr_jest_node(archivo, prefijos, salida):
    """Como ko.correr_jest pero con `node jest.js` (npx.cmd falla aqui y cmd.exe tomaria el `|` del patron como tuberia)."""
    import json
    import re
    import subprocess
    estados = {}
    ko.TEXTOS.clear()
    patron = "^(" + "|".join(re.escape(p) for p in prefijos) + ")"
    cmd = ["node", "node_modules/jest/bin/jest.js", f"__tests__/{archivo}", "-t", patron, "--json",
           f"--outputFile={salida}", "--runInBand"]
    r = subprocess.run(cmd, cwd=ko.RAIZ / "mobile", timeout=ko.TIMEOUT, capture_output=True, text=True)
    salida.with_suffix(".log").write_text(r.stdout[-20000:] + "\n" + r.stderr[-20000:], encoding="utf-8")
    if salida.exists():
        for tr in json.loads(salida.read_text(encoding="utf-8")).get("testResults", []):
            for a in tr.get("assertionResults", []):
                t = a["title"]
                if a["status"] == "failed":
                    estados[t] = "falla"
                    ko.TEXTOS[t] = "\n".join(a.get("failureMessages") or [])
                elif a["status"] == "passed":
                    estados[t] = "ok"
                else:
                    estados[t] = "saltado"
    return r.returncode, estados


ko.correr_jest = _correr_jest_node
ko.JOURNAL = pathlib.Path("C:/DEV/evidencia_1217t/mut_b4/_journal_b4_s4.json")
ko.NO_EJECUTABLES = {}
ko.CATALOGO = (
    ko.js("M-B4S4-a", "encolar sin la guarda de retirada (LR-KS asincrona tras retirar())",
          ENC + G_RET + G_ILE, ENC + G_ILE, J, ["G-S4a"], "Expected: 0"),
    ko.js("M-B4S4-b", "encolar sin la guarda de almacen ilegible bloqueante",
          ENC + G_RET + G_ILE, ENC + G_RET, J, ["G-S4b"], "Expected: 0"),
    ko.js("M-B4S4-c", "relecturaAcreditaFallo lee la clave historica",
          "      const texto = await this.almacen.leer(this.claveAlmacen(this.identidad));\n",
          "      const texto = await this.almacen.leer(claveDe(this.identidad));\n", J, ["G-S4c"], "NO_ENVIADA"),
)

if __name__ == "__main__":
    sys.exit(ko.main())
