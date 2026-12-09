# ============================================================
# GAPTO MOBILE 2027
# Fichero: mutantes_t6_apariencia_aj.py
# Ruta: scripts/dev/mutantes_t6_apariencia_aj.py
# Descripcion: Mutantes de las guardas nuevas de ADENDA_10 (AJ-SET-APA-02, -03 y -06; Z2-Z4). Cada mutante cambia un texto
#   exacto (una aparicion) de un fichero de mobile/ y exige que FALLE el caso de SU propiedad (linea «● … › <caso>»).
#   Estados: MUERTO, MUERTO_POR_OTRO, VIVO, NO_APLICABLE. Journal antes de tocar nada; restauracion verificada por SHA-256;
#   si encuentra un journal de una ejecucion interrumpida, restaura y aborta.
# Uso: python scripts/dev/mutantes_t6_apariencia_aj.py --evidencia <carpeta>
# Version: 0.1.0 (ADENDA_10)
# ============================================================
import argparse, hashlib, json, os, pathlib, subprocess, sys

RAIZ = pathlib.Path(__file__).resolve().parents[2]
MOB = RAIZ / "mobile"
JOURNAL = MOB / ".mutante_t6_apariencia_aj.journal"
TP = "__tests__/apariencia_persistencia.test.tsx"
TR = "__tests__/apariencia_roles.test.tsx"
M = [
    ("M-Z2-ACTUALIZADOR", "src/theme/tema.tsx", "    setApariencia(nueva);\n    guardador.current?.guardar(nueva);\n",
     "    setApariencia(() => {\n      guardador.current?.guardar(nueva);\n      return nueva;\n    });\n", TP, "Z2-strict"),
    ("M-Z2-HIDRATACION", "src/theme/tema.tsx", "      if (vivo && !elegido.current) {", "      if (vivo) {", TP, "Z2-hidratacion: una lectura tardía"),
    ("M-Z2-ORDEN", "src/state/apariencia.ts", "    if (enCurso) return;\n", "", TP, "Z2-orden"),
    ("M-Z2-ERROR", "src/state/apariencia.ts", "    fijar(ok ? 'GUARDADO' : 'ERROR');", "    fijar('GUARDADO');", TP, "Z2-error:"),
    ("M-Z2-REINTENTAR", "src/state/apariencia.ts", "      if (ultima && estado === 'ERROR') {", "      if (false) {", TP, "Z2-error:"),
    ("M-Z2-AVISO", "src/screens/AparienciaScreen.tsx", "  if (estadoGuardado !== 'ERROR') return null;", "  return null;", TP, "Z2-aviso"),
    ("M-Z3-ACCENTTEXT", "src/theme/tokens.ts", "    dark: { accent: '#71C095', accentText: '#71C095',", "    dark: { accent: '#71C095', accentText: '#2E5A44',", TR,
     "dark · VERDE: roles medidos directamente"),
    ("M-Z3-NOVARIABLE", "src/theme/tokens.ts", "    borderStandard: '#60766B',", "    borderStandard: '#61766B',", TR, "dark · VERDE: los tokens NO variables"),
    ("M-Z3-SELECCION", "src/components/Basicos.tsx", "{ borderColor: p.seleccionado ? c.accent : c.borderStandard, backgroundColor: p.seleccionado ? c.accentSurface",
     "{ borderColor: c.borderStandard, backgroundColor: p.seleccionado ? c.accentSurface", TR, "light · VERDE: chip seleccionado"),
    ("M-Z4-INFO", "src/screens/AparienciaScreen.tsx", "s.pie, { color: c.textSecondary }]}>{TEXTO_GUARDADO_LOCAL}", "s.pie, { color: c.info }]}>{TEXTO_GUARDADO_LOCAL}", TR,
     "`info` no tiene uso funcional"),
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
    for t in (TP, TR):
        rc0, out0 = correr(t)
        (ev / f"base_{pathlib.Path(t).stem}.txt").write_text(out0, encoding="utf-8")
        if rc0 != 0:
            print("ERROR: la base no pasa:", t); return 2
    shas = {}
    res = []
    for mid, rel, viejo, nuevo, test, caso in M:
        f = MOB / rel
        original = f.read_bytes(); s = sha(original); shas.setdefault(rel, s)
        t = original.decode("utf-8")
        if t.count(viejo) != 1:
            res.append({"mutante": mid, "estado": "NO_APLICABLE", "detalle": f"apariciones={t.count(viejo)}"}); print(mid, "NO_APLICABLE"); continue
        JOURNAL.write_text(json.dumps({"mutante": mid, "fichero": rel, "sha": s, "original_hex": original.hex()}), encoding="utf-8")
        try:
            f.write_bytes(t.replace(viejo, nuevo, 1).encode("utf-8"))
            rc, out = correr(test)
        finally:
            restaurar(f, original, s)
        (ev / f"{mid}.txt").write_text(out, encoding="utf-8")
        fallos = [l.strip() for l in out.splitlines() if l.strip().startswith("●") and "›" in l]
        suyo = any(caso in l for l in fallos)
        estado = "MUERTO" if rc != 0 and suyo else ("VIVO" if rc == 0 else "MUERTO_POR_OTRO")
        res.append({"mutante": mid, "fichero": rel, "test": test, "caso": caso, "rc": rc, "estado": estado, "fallan": fallos[:6]})
        print(mid, estado, "rc=", rc)
    intactos = all(sha((MOB / r).read_bytes()) == s for r, s in shas.items())
    (ev / "resultado_mutantes_aj.json").write_text(json.dumps({"ficheros": shas, "intactos": intactos, "mutantes": res}, indent=1, ensure_ascii=False), encoding="utf-8")
    print("ficheros intactos:", intactos)
    return 0 if intactos and all(r["estado"] == "MUERTO" for r in res) else 1


if __name__ == "__main__":
    sys.exit(main())
