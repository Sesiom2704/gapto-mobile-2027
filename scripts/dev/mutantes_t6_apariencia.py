# ============================================================
# GAPTO MOBILE 2027
# Fichero: mutantes_t6_apariencia.py
# Ruta: scripts/dev/mutantes_t6_apariencia.py
# Descripcion: Reproduccion y mutante del fallo del iPhone del 27-11 12:56 (W2 Apariencia, «You attempted to set the key
#   `fontSize` ... frozen»). Sobre mobile/src/theme/tokens.ts:
#     REPRO        tokens.ts de antes del arreglo (git HEAD~0 del commit anterior, pasado por --previo) -> el test
#                  __tests__/apariencia_congelado.test.tsx tiene que FALLAR (reproduce el fallo);
#     M-APA-MUTA   aplicarFactorTexto vuelve a escribir fontSize EN SU SITIO sobre la escala vigente -> tiene que FALLAR.
#   Escribe un journal antes de tocar nada y restaura verificando el SHA-256; si encuentra un journal de una ejecucion
#   interrumpida, restaura y aborta.
# Uso: python scripts/dev/mutantes_t6_apariencia.py --previo <commit con el tokens.ts anterior> --evidencia <carpeta>
# Version: 0.1.0 (F06 T6 · W2 Apariencia, correccion del fallo del iPhone)
# ============================================================
import argparse, hashlib, json, os, pathlib, shutil, subprocess, sys

RAIZ = pathlib.Path(__file__).resolve().parents[2]
TOKENS = RAIZ / "mobile" / "src" / "theme" / "tokens.ts"
JOURNAL = RAIZ / "mobile" / ".mutante_t6_apariencia.journal"
TEST = "__tests__/apariencia_congelado.test.tsx"
VIEJO = "  escalaActual = escalaDe(f);\n"
NUEVO = ("  for (const k of Object.keys(TIPO_BASE)) (escalaActual.tipo[k] as { fontSize?: number }).fontSize = "
         "Math.round((TIPO_BASE[k].fontSize as number) * f * 100) / 100;\n")


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def restaurar(original: bytes, sha_o: str):
    TOKENS.write_bytes(original)
    if sha(TOKENS.read_bytes()) != sha_o:
        raise SystemExit("ERROR: tokens.ts no ha quedado restaurado")
    JOURNAL.unlink()


def correr() -> tuple[int, str]:
    r = subprocess.run(["npx", "jest", TEST, "--silent"], cwd=RAIZ / "mobile", capture_output=True, shell=os.name == "nt")
    return r.returncode, (r.stdout + r.stderr).decode("utf-8", "replace")


def main() -> int:
    a = argparse.ArgumentParser(); a.add_argument("--previo", required=True); a.add_argument("--evidencia", required=True)
    x = a.parse_args()
    ev = pathlib.Path(x.evidencia); ev.mkdir(parents=True, exist_ok=True)
    if JOURNAL.exists():
        j = json.loads(JOURNAL.read_text(encoding="utf-8"))
        restaurar(bytes.fromhex(j["original_hex"]), j["sha"])
        print("ABORTO: habia un journal de una ejecucion interrumpida; tokens.ts restaurado"); return 2
    original = TOKENS.read_bytes(); sha_o = sha(original)
    previo = subprocess.run(["git", "show", f"{x.previo}:mobile/src/theme/tokens.ts"], cwd=RAIZ, capture_output=True, check=True).stdout
    casos = [("REPRO", "tokens.ts anterior al arreglo (mutaba en su sitio)", previo)]
    t = original.decode("utf-8")
    if t.count(VIEJO) != 1:
        print("ERROR: el texto del mutante no aparece exactamente una vez"); return 2
    casos.append(("M-APA-MUTA", "aplicarFactorTexto escribe fontSize en su sitio", t.replace(VIEJO, NUEVO, 1).encode("utf-8")))
    res = []
    rc0, out0 = correr()
    (ev / "base.txt").write_text(out0, encoding="utf-8")
    if rc0 != 0:
        print("ERROR: el test no pasa con el codigo efectivo"); return 2
    for cid, desc, contenido in casos:
        JOURNAL.write_text(json.dumps({"caso": cid, "sha": sha_o, "original_hex": original.hex()}), encoding="utf-8")
        try:
            TOKENS.write_bytes(contenido)
            rc, out = correr()
        finally:
            restaurar(original, sha_o)
        (ev / f"{cid}.txt").write_text(out, encoding="utf-8")
        # REPRO: tiene que fallar con el mensaje del iPhone (setter congelado de React Native). Mutantes: tiene que fallar el
        # caso de SU propiedad (estilos congelados -> tamaño nuevo sin mutar el anterior).
        if cid == "REPRO":
            suyo = "You attempted to set the key" in out
        else:
            suyo = "● con los estilos vigentes congelados en profundidad" in out
        estado = "MUERTO" if rc != 0 and suyo else ("VIVO" if rc == 0 else "MUERTO_POR_OTRO")
        res.append({"caso": cid, "descripcion": desc, "rc": rc, "estado": estado})
        print(cid, estado, "rc=", rc)
    intacto = sha(TOKENS.read_bytes()) == sha_o
    (ev / "resultado.json").write_text(json.dumps({"tokens_sha": sha_o, "intacto": intacto, "casos": res}, indent=1, ensure_ascii=False), encoding="utf-8")
    print("tokens.ts intacto:", intacto)
    return 0 if intacto and all(r["estado"] == "MUERTO" for r in res) else 1


if __name__ == "__main__":
    sys.exit(main())
