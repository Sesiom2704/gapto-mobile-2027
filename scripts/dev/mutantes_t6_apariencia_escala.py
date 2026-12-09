# ============================================================
# GAPTO MOBILE 2027
# Fichero: mutantes_t6_apariencia_escala.py
# Ruta: scripts/dev/mutantes_t6_apariencia_escala.py
# Descripcion: Mutantes de las guardas de AJ-SET-APA-04 (ADENDA_13 C: escala de texto por proveedor). Cada mutante cambia
#   uno o varios textos exactos (una aparicion cada uno) de un fichero de mobile/ y exige que FALLE el caso de SU propiedad
#   (linea «● … › <caso>») en __tests__/apariencia_escala.test.tsx. Estados: MUERTO, MUERTO_POR_OTRO, VIVO, NO_APLICABLE.
#   Journal antes de tocar nada; restauracion verificada por SHA-256; si encuentra un journal de una ejecucion
#   interrumpida, restaura y aborta.
# Uso: python scripts/dev/mutantes_t6_apariencia_escala.py --evidencia <carpeta>
# Version: 0.1.0 (ADENDA_13 C; rama t6-apariencia-escala, sin integrar)
# ============================================================
import argparse, hashlib, json, os, pathlib, subprocess, sys

RAIZ = pathlib.Path(__file__).resolve().parents[2]
MOB = RAIZ / "mobile"
JOURNAL = MOB / ".mutante_t6_apariencia_escala.journal"
TE = "__tests__/apariencia_escala.test.tsx"
TEMA = "src/theme/tema.tsx"
TOK = "src/theme/tokens.ts"
# (id, guarda, fichero, [(viejo, nuevo), ...], caso que tiene que fallar)
M = [
    ("M-ESC-GLOBAL", "la escala es del proveedor, no global", TEMA,
     [("const CtxEscala = createContext<Escala>(escalaDe(1));", "const CtxEscala = createContext<Escala>(escalaDe(1));\nlet escalaGlobal: Escala = escalaDe(1);"),
      ("  const escala = escalaDe(factorTexto);\n", "  const escala = escalaDe(factorTexto);\n  escalaGlobal = escala;\n"),
      ("  return useContext(CtxEscala);\n", "  useContext(CtxEscala);\n  return escalaGlobal;\n")],
     "hermanos con tamaños distintos"),
    ("M-ESC-SIN-CONTEXTO", "los consumidores leen el contexto", TEMA,
     [("  return useContext(CtxEscala);\n", "  return escalaDe(1);\n")],
     "Grande → Muy grande → Normal"),
    ("M-ESC-IDENTIDAD", "el valor del contexto conserva su identidad por factor", TEMA,
     [("<CtxEscala.Provider value={escala}>", "<CtxEscala.Provider value={{ ...escala }}>")],
     "repinta al cambiar el tamaño y no al cambiar el acento"),
    ("M-ESC-MEMO", "escala memorizada por factor", TOK,
     [("    cacheEscalas.set(f, e);\n", "")],
     "repinta al cambiar el tamaño y no al cambiar el acento"),
    ("M-ESC-LITERAL", "escalarTexto con el factor de su escala", TOK,
     [("      escalarTexto: (n: number) => Math.round(n * f * 100) / 100,", "      escalarTexto: (n: number) => n,")],
     "escalarTexto pertenece a la escala de su factor"),
    ("M-ESC-CONGELADA", "cada estilo de la escala esta congelado", TOK,
     [("const estiloEscalado = (b: TextStyle, f: number): TextStyle => Object.freeze({ ...b, fontSize: Math.round((b.fontSize as number) * f * 100) / 100 });",
       "const estiloEscalado = (b: TextStyle, f: number): TextStyle => ({ ...b, fontSize: Math.round((b.fontSize as number) * f * 100) / 100 });")],
     "cada escala y cada estilo están congelados"),
    ("M-ESC-GUARDIA", "tipo/importe no se importan como valor fuera de theme/", "src/domain/fila_chips.ts",
     [("import { espacio, tamanoBase } from '../theme/tokens';", "import { espacio, tamanoBase, tipo as tipoGlobal } from '../theme/tokens';")],
     "ningún fichero de src/"),
    ("M-ESC-EXPORT", "tokens no exporta una escala global", TOK,
     [("/** Tamaño base DS-02 (sin factor)", "export const tipo = escalaDe(1).tipo;\n\n/** Tamaño base DS-02 (sin factor)")],
     "tokens ya no exporta una escala global"),
]


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def restaurar(f: pathlib.Path, original: bytes, s: str):
    f.write_bytes(original)
    if sha(f.read_bytes()) != s:
        raise SystemExit(f"ERROR: {f} no ha quedado restaurado")
    JOURNAL.unlink()


def correr(test: str):
    r = subprocess.run(["npx", "jest", test], cwd=MOB, capture_output=True, shell=os.name == "nt")
    return r.returncode, (r.stdout + r.stderr).decode("utf-8", "replace")


def main() -> int:
    a = argparse.ArgumentParser(); a.add_argument("--evidencia", required=True); x = a.parse_args()
    ev = pathlib.Path(x.evidencia); ev.mkdir(parents=True, exist_ok=True)
    if JOURNAL.exists():
        j = json.loads(JOURNAL.read_text(encoding="utf-8"))
        restaurar(MOB / j["fichero"], bytes.fromhex(j["original_hex"]), j["sha"])
        print("ABORTO: journal de una ejecucion interrumpida; fichero restaurado"); return 2
    rc0, out0 = correr(TE)
    (ev / "base_apariencia_escala.txt").write_text(out0, encoding="utf-8")
    if rc0 != 0:
        print("ERROR: la base no pasa"); return 2
    shas = {}
    res = []
    for mid, guarda, rel, pares, caso in M:
        f = MOB / rel
        original = f.read_bytes(); s = sha(original); shas.setdefault(rel, s)
        t = original.decode("utf-8")
        malos = [v for v, _ in pares if t.count(v) != 1]
        if malos:
            res.append({"mutante": mid, "estado": "NO_APLICABLE", "detalle": f"textos sin aparicion unica: {len(malos)}"}); print(mid, "NO_APLICABLE"); continue
        for v, n in pares:
            t = t.replace(v, n, 1)
        JOURNAL.write_text(json.dumps({"mutante": mid, "fichero": rel, "sha": s, "original_hex": original.hex()}), encoding="utf-8")
        try:
            f.write_bytes(t.encode("utf-8"))
            rc, out = correr(TE)
        finally:
            restaurar(f, original, s)
        (ev / f"{mid}.txt").write_text(out, encoding="utf-8")
        fallos = [l.strip() for l in out.splitlines() if l.strip().startswith("●") and "›" in l]
        suyo = any(caso in l for l in fallos)
        estado = "MUERTO" if rc != 0 and suyo else ("VIVO" if rc == 0 else "MUERTO_POR_OTRO")
        res.append({"mutante": mid, "guarda": guarda, "fichero": rel, "caso": caso, "rc": rc, "estado": estado, "fallan": fallos[:8]})
        print(mid, estado, "rc=", rc)
    intactos = all(sha((MOB / r).read_bytes()) == s for r, s in shas.items())
    (ev / "resultado_mutantes_escala.json").write_text(json.dumps({"ficheros": shas, "intactos": intactos, "mutantes": res}, indent=1, ensure_ascii=False), encoding="utf-8")
    print("ficheros intactos:", intactos)
    return 0 if intactos and all(r["estado"] == "MUERTO" for r in res) else 1


if __name__ == "__main__":
    sys.exit(main())
