#!/usr/bin/env python3
# ============================================================
# GAPTO MOBILE 2027
# Fichero: f06_b4inv.py
# Ruta: scripts/mutantes/f06_b4inv.py
# Descripcion: Mutantes ad hoc de T-B4INV-01 [F06-26, F06-27] (lector de solo lectura del almacen). Autocontenido (no usa el
#   motor de f06_ko_swipe.py): escribe un journal con los bytes originales ANTES de mutar, aplica cada mutante (texto exacto,
#   debe aparecer UNA vez), lanza SOLO el Jest discriminante (`node jest.js b4inv_inventario_almacen.test.tsx`), restaura y
#   verifica el SHA-256; con un journal de una tirada interrumpida restaura, verifica y ABORTA. Control sin mutacion primero
#   (debe pasar). Veredicto: MUERTO (Jest falla), VIVO (Jest pasa: oraculo insuficiente), INVALIDO (el texto no aparece una vez).
#   Mutantes: M-INV-1 escritura accidental, M-INV-2 fuga de la clave (identidad), M-INV-3/4/5/6/8/9 estado o recuento mal
#   clasificado, M-INV-7 intencion de 5 EUR sobreinclusiva, M-INV-10 lectura de claves ajenas (credencial), M-INV-11 entrada de
#   desarrollo siempre visible. Solo copia local desechable; no toca red, base ni puertos.
#   Uso (desde la raiz del worktree): python -X utf8 -I scripts/mutantes/f06_b4inv.py --salida C:/DEV/evidencia_b4inv/<carpeta>
#   Si se modifica una linea protegida por un mutante, hay que actualizar su texto aqui.
# Version: 0.1.0 (F06 1219 T-B4INV-01 [F06-26, F06-27])
# ============================================================
from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import subprocess
import sys

RAIZ = pathlib.Path(__file__).resolve().parents[2]
MOBILE = RAIZ / "mobile"
INV = "mobile/src/dev/inventarioAlmacen.ts"
UI = "mobile/src/dev/InventarioAlmacenDev.tsx"
TEST = "b4inv_inventario_almacen.test.tsx"
JOURNAL = RAIZ.parent / "_journal_b4inv.json"

# (id, descripcion, fichero, texto original, texto mutado)
MUTANTES = [
    ("M-INV-1", "escritura accidental: el inventario guarda lo leido", INV,
     "    const cuerpo = fallo\n",
     "    await (lector as unknown as { setItem(k: string, v: string): Promise<void> }).setItem(clave, texto ?? '');\n    const cuerpo = fallo\n"),
    ("M-INV-2", "fuga de contenido: el prefijo mostrado es la clave real (lleva la identidad)", INV,
     "familia: f.familia, prefijo: f.prefijo, version: f.version,",
     "familia: f.familia, prefijo: clave, version: f.version,"),
    ("M-INV-3", "estado mal clasificado: fianzas deja de ser estricta (propio invalido pasa a 3)", INV,
     "{ estricta: fianzas }", "{ estricta: false }"),
    ("M-INV-4", "recuento mal clasificado: CONFIRMADA deja de ser 'enviado'", INV,
     "const ENVIADOS = ['ENVIADA', 'CONFIRMADA'];", "const ENVIADOS = ['ENVIADA'];"),
    ("M-INV-5", "estado mal clasificado: el error de lectura se informa como 1 (vacio)", INV,
     "estado: 6 as EstadoAlmacen", "estado: 1 as EstadoAlmacen"),
    ("M-INV-6", "estado mal clasificado: JSON ilegible de los flujos se informa como 2 (lista vacia)", INV,
     "    return { ...base, estado: 4 };\n  }\n  if (!esObjeto(v) || v.version !== 1",
     "    return { ...base, estado: 2 };\n  }\n  if (!esObjeto(v) || v.version !== 1"),
    ("M-INV-7", "intencion de 5 EUR sobreinclusiva: cualquier importe entero", INV,
     "/^\\s*5([.,]0{1,2})?\\s*$/", "/^\\s*\\d+([.,]0{1,2})?\\s*$/"),
    ("M-INV-8", "I2 mal clasificado: vence >= instante", INV,
     "r.vence === r.instante", "typeof r.vence === 'number' && r.vence >= r.instante"),
    ("M-INV-9", "recuento mal clasificado: ENVIADA y CONFIRMADA cuentan como pendiente", INV,
     "const PENDIENTES = ['EN_PLAZO', 'PENDIENTE_DE_ENVIO', 'NO_ENVIADA', 'BLOQUEADA'];",
     "const PENDIENTES = ['EN_PLAZO', 'PENDIENTE_DE_ENVIO', 'NO_ENVIADA', 'BLOQUEADA', 'ENVIADA'];"),
    ("M-INV-10", "lectura de claves ajenas (p. ej. la credencial)", INV,
     "    const fam = familiaDe(clave);\n",
     "    const fam = familiaDe(clave) ?? { f: FAMILIAS[0] };\n"),
    ("M-INV-11", "la entrada de desarrollo aparece tambien fuera de dev", UI,
     "  if (!dev) return null;\n", "  if (false) return null;\n"),
    ("M-INV-12", "sustituido_por no se detecta en los flujos", INV,
     "sustituidoPor: flujos.some((f) => typeof f.sustituido_por === 'string'),", "sustituidoPor: false,"),
]


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def jest() -> tuple[int, str]:
    p = subprocess.run(["node", "node_modules/jest/bin/jest.js", f"__tests__/{TEST}", "--ci"], cwd=MOBILE,
                       capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=900)
    return p.returncode, (p.stdout + p.stderr)[-1500:]


def restaurar_journal() -> bool:
    if not JOURNAL.exists():
        return False
    j = json.loads(JOURNAL.read_text(encoding="utf-8"))
    for rel, d in j["ficheros"].items():
        (RAIZ / rel).write_bytes(bytes.fromhex(d["bytes_hex"]))
        assert sha((RAIZ / rel).read_bytes()) == d["sha256"], f"restauracion no verificada: {rel}"
    JOURNAL.unlink()
    return True


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--salida", required=True)
    a = ap.parse_args()
    if restaurar_journal():
        print("ABORTADO: habia un journal de una tirada interrumpida; restaurado y verificado. Repite.")
        return 3
    salida = pathlib.Path(a.salida)
    salida.mkdir(parents=True, exist_ok=True)
    orig = {rel: (RAIZ / rel).read_bytes() for rel in {m[2] for m in MUTANTES}}
    JOURNAL.write_text(json.dumps({"ficheros": {r: {"sha256": sha(b), "bytes_hex": b.hex()} for r, b in orig.items()}}), encoding="utf-8")
    res = []
    try:
        rc, cola = jest()
        res.append({"id": "CONTROL", "veredicto": "OK" if rc == 0 else "CONTROL_FALLA", "rc": rc})
        if rc != 0:
            print(cola)
        else:
            for mid, desc, rel, viejo, nuevo in MUTANTES:
                txt = orig[rel].decode("utf-8")
                if txt.count(viejo) != 1:
                    res.append({"id": mid, "descripcion": desc, "veredicto": "INVALIDO", "motivo": f"el texto aparece {txt.count(viejo)} veces"})
                    continue
                (RAIZ / rel).write_bytes(txt.replace(viejo, nuevo).encode("utf-8"))
                try:
                    rc, cola = jest()
                finally:
                    (RAIZ / rel).write_bytes(orig[rel])
                res.append({"id": mid, "descripcion": desc, "veredicto": "MUERTO" if rc != 0 else "VIVO", "rc": rc})
                print(mid, res[-1]["veredicto"], flush=True)
    finally:
        for rel, b in orig.items():
            (RAIZ / rel).write_bytes(b)
            assert sha((RAIZ / rel).read_bytes()) == sha(b), f"restauracion no verificada: {rel}"
        JOURNAL.unlink(missing_ok=True)
    (salida / "resultado_mutantes.json").write_text(json.dumps(res, indent=1, ensure_ascii=False), encoding="utf-8")
    vivos = [r["id"] for r in res if r["veredicto"] not in ("MUERTO", "OK")]
    print("RESUMEN:", {v: sum(1 for r in res if r["veredicto"] == v) for v in sorted({r["veredicto"] for r in res})}, "no muertos:", vivos)
    return 0 if not vivos and res[0]["veredicto"] == "OK" else 1


if __name__ == "__main__":
    sys.exit(main())
