# ============================================================
# GAPTO MOBILE 2027
# Fichero: barrido_push_06c_1.2.0.py
# Ruta: scripts/gates/barrido_push_06c_1.2.0.py
# Descripcion: Barrido de secretos de la regla 06c ANTES de subir una rama (norma PUSH-RESPALDO, decision 08b). Copia VERSIONADA
#   de barrido_push_06c.py 1.1.0 (la de evidencia_push_respaldo/primera_aplicacion_20261208-092559, que no se toca) con UNA
#   ampliacion (FIX-GATE 1221 [F06-56], decision 17bt): ademas de los dos barridos del diff y de los commits, acepta
#   `--evidencia RUTA` (repetible; fichero o directorio) y ejecuta sobre ella scripts/gates/control_conexion_en_evidencia.py:
#   un JUnit/log (.xml/.log/.txt/.json) con una cadena de conexion con contrasena da veredicto STOP. No imprime contrasenas.
# Uso: python -X utf8 -I scripts/gates/barrido_push_06c_1.2.0.py <repo> <rama> <salida.json> [--evidencia RUTA ...]
# Version: 1.2.0 (FIX-GATE 1221 [F06-56]; los literales de los patrones van partidos en dos (`rb"a" rb"b"`) para que este fichero, ya en el repo, no se retenga a si mismo; 1.1.0: lista blanca de canarios sinteticos; el barrido (A)/(B) y LIBERABLES no cambian)
# ============================================================
# GAPTO MOBILE 2027 · EVIDENCIA (fuera del repo) · Norma PUSH-RESPALDO (decision 08b; mandato d3b25a9e…): barrido de secretos
# regla 06c ANTES de subir una rama. Patron SECRETO identico al de copia_barrido_06c.py (0333582f…, E1). Dos barridos:
#  (A) el del mandato: lineas AÑADIDAS en `git diff origin/main...<rama>`, por patron, y nombres de fichero del diff;
#  (B) refuerzo: lineas añadidas en CADA commit que el push sube (rev-list <rama> --not --remotes), por patron y por nombre,
#      porque un secreto añadido y luego borrado viajaria igualmente en la historia.
# No imprime contenido: solo fichero, commit y numero de coincidencias. Una coincidencia se LIBERA solo si (06c) es el DSN
# inventado de test_206 (db.neon.example) o un literal sin valor secreto de una lista blanca explicita (LIBERABLES), y cada
# liberacion se anota. Cualquier otra coincidencia: RETENIDA -> la rama NO se sube.
# Uso: python -I barrido_push_06c.py <repo> <rama> <salida.json>   Version 1.1.0 (1.1.0: lista blanca de canarios sinteticos de tests de redaccion; la linea solo se libera si,
# quitados esos literales exactos, no queda NINGUNA otra coincidencia; cada liberacion se anota con fichero, origen y linea)
import importlib.util, json, pathlib, re, subprocess, sys

SECRETO = re.compile(rb"postgres(ql)?://[^\s'\"]*:[^\s'\"@]+@|password\s*=|PGPASSWORD\s*=\s*\S|api" rb"key|api_key\s*[:=]|"
                     rb"\bsk-[A-Za-z0-9]{8,}|npg_[A-Za-z0-9]{6,}|Bearer\s+[A-Za-z0-9._-]{16,}", re.I)
NOMBRE = re.compile(r"(^|/)(\.env(\..*)?|pgpass(\.conf)?|\.pgpass|.*\.pem|.*\.key|.*\.p12|.*\.pfx|id_rsa.*|credentials(\.json)?|"
                    r".*secret.*|.*token.*\.(txt|json)|decisiones_s20\.json|\.npmrc|\.netrc)$", re.I)
LIBERABLES = [re.compile(rb"postgres(ql)?://[^\s'\"]*@?db\.neon\.example[^\s'\"]*"),   # DSN inventado de test_206 (06c/E1)
              re.compile(rb"pass" rb"word=secreto-aj05"),                                    # canario de test_314 (AJ-05)
              re.compile(rb"API_" rb"KEY:\s*'valor-secreto-2'"),                             # canario de token_bundle.test.ts
              re.compile(rb"postgresql" rb"://postgres:secreto@127\.0\.0\.1:\d+/[A-Za-z0-9_]+\?sslmode=disable")]  # canario de test_plantilla_suite_d2v4
argv = sys.argv[1:]
evidencias: list[str] = []
while "--evidencia" in argv:
    i = argv.index("--evidencia")
    evidencias.append(argv[i + 1])
    del argv[i:i + 2]
repo, rama, out = argv[0], argv[1], pathlib.Path(argv[2])

def git(*a) -> bytes:
    return subprocess.run(["git", "-C", repo, *a], capture_output=True, check=True).stdout

def barrer(patch: bytes, origen: str, res: dict) -> None:
    fichero = None
    for l in patch.split(b"\n"):
        if l.startswith(b"+++ "):
            fichero = l[6:].decode("utf-8", "replace") if l[4:6] == b"b/" else None
            if fichero and NOMBRE.search(fichero):
                res["nombres"].append({"origen": origen, "fichero": fichero})
            continue
        if l.startswith(b"+") and not l.startswith(b"+++") and SECRETO.search(l):
            limpia = l
            for p in LIBERABLES:
                limpia = p.sub(b"", limpia)
            lib = limpia != l and not SECRETO.search(limpia)
            res["liberadas" if lib else "retenidas"].append({"origen": origen, "fichero": fichero, "linea_sha256": __import__("hashlib").sha256(l).hexdigest()})

res = {"rama": rama, "commit": git("rev-parse", rama).decode().strip(), "nombres": [], "retenidas": [], "liberadas": []}
barrer(git("diff", "--no-color", "--no-ext-diff", f"origin/main...{rama}"), "A:diff origin/main...", res)
nuevos = git("rev-list", rama, "--not", "--remotes").decode().split()
res["commits_nuevos"] = len(nuevos)
for c in nuevos:
    barrer(git("show", "--no-color", "--no-ext-diff", "--format=", "-m", "--first-parent", c), "B:" + c[:12], res)
resumen = lambda xs: sorted({(x["origen"][:1], x["fichero"]) for x in xs})
res["evidencia_con_conexion"] = []
if evidencias:
    _spec = importlib.util.spec_from_file_location("control_conexion_en_evidencia",
                                                   pathlib.Path(__file__).resolve().with_name("control_conexion_en_evidencia.py"))
    _ctl = importlib.util.module_from_spec(_spec)
    _spec.loader.exec_module(_ctl)
    _r = _ctl.barrer([pathlib.Path(e) for e in evidencias])
    res["evidencia_revisada"] = _r["ficheros_revisados"]
    res["evidencia_con_conexion"] = _r["con_coincidencias"] + _r["no_leidos"]
res["veredicto"] = ("SUBIR" if not res["nombres"] and not res["retenidas"] and not res["evidencia_con_conexion"] else "STOP")
out.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
print(f"{rama} {res['commit'][:12]} nuevos={len(nuevos)} nombres={len(res['nombres'])} retenidas={len(res['retenidas'])} "
      f"liberadas={len(res['liberadas'])} evidencia_con_conexion={len(res['evidencia_con_conexion'])} -> {res['veredicto']}")
for k in ("nombres", "retenidas"):
    for o, f in resumen(res[k]):
        print("   ", k, o, f)
for c in res["evidencia_con_conexion"]:
    print("    evidencia_con_conexion", c["fichero"])
