#!/usr/bin/env bash
# ============================================================
# GAPTO MOBILE 2027
# Fichero: probar_plantilla_veredicto.sh
# Ruta: scripts/gates/probar_plantilla_veredicto.sh
# Descripcion: Prueba REAL del instrumento de la plantilla corregida (F06-00 06a §1; mandato 06-12 D2) contra un
#   cluster local desechable: replay 0001..HEAD con el runner real en fase 1 (vr_fase1), tests/database sobre
#   ESA base, y fase 2 del runner real (vr_fase2) en cuatro casos, cada uno con su copia del manifest de fase 1:
#     (iv)  JUnit real completo                 -> se exige CONFORME (rc 0);
#     (ii)  JUnit real sin el modulo test_051   -> se exige NO CONFORME (el runner da FALLO_…);
#     (i)   sin JUnit (--junit a un fichero inexistente y llamada al comprobador sin junit) -> NO CONFORME;
#     (iii) libreria MUTANTE (vr_exige_fase2 se conforma con «RESULTADO: OK») aplicada a las salidas reales de
#           (i) y (ii) -> el mutante las acepta, es decir, la prueba lo DETECTA (MUERTO).
#   Al final, vr_cierre del caso (iv) debe dar «SUITE … PASS». Sin Neon ni ENV-DEV; solo 127.0.0.1.
# Uso: bash scripts/gates/probar_plantilla_veredicto.sh EVIDENCIA PUERTO DIR_CLUSTER TMPDIR_W
# Version: 0.1.0 (F06 06-12 D2, mandato a2dc7e75…, decision 06a §1)
# ============================================================
set -u
[ $# -eq 4 ] || { echo "uso: $0 EVIDENCIA PUERTO DIR_CLUSTER TMPDIR_W"; exit 2; }
E="$1"; P="$2"; DU="$3"; S="$4"; mkdir -p "$E"
AQUI="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"; WT="$(cd "$AQUI/../.." && pwd)"
VR="$AQUI/veredicto_replay.py"; HEAD_MIG="${HEAD_MIG:-0356}"; HEAD_ESP="$(git -C "$WT" rev-parse HEAD)"
PG="/c/Program Files/PostgreSQL/17/bin"; D="$(cygpath -w "$DU")"
R="$E/resumen.txt"; anota(){ echo "$(date -u +%FT%TZ) $*" >> "$R"; }
url(){ echo "postgresql://postgres@127.0.0.1:$P/$1"; }
psq(){ env -u PGPASSWORD -u PGPASSFILE "$PG/psql" -h 127.0.0.1 -p "$P" -U postgres -d postgres -Atc "$1"; }
# shellcheck disable=SC1091
source "$AQUI/plantilla_suite_lib.sh"
( cd "$WT"; git rev-parse HEAD; git status --porcelain ) > "$E/00_identidad.txt"
[ -z "$(git -C "$WT" status --porcelain)" ] || { anota "STOP: arbol con cambios"; exit 3; }
anota "HEAD $HEAD_ESP arbol limpio; lib $(sha256sum "$AQUI/plantilla_suite_lib.sh" | cut -c1-16) vr $(sha256sum "$VR" | cut -c1-16)"
[ -e "$DU" ] && { anota "STOP: el directorio del cluster ya existe"; exit 3; }
netstat -ano | grep LISTENING | grep -q ":$P " && { anota "STOP: puerto $P ocupado"; exit 3; }
"$PG/initdb" -D "$D" -U postgres -A trust -E UTF8 --locale=C > "$E/01_initdb.log" 2>&1 || { anota "STOP initdb"; exit 3; }
printf "\n# prueba de la plantilla (D2): desechable, solo loopback\nport = %s\nlisten_addresses = '127.0.0.1'\ntimezone = 'UTC'\nlog_timezone = 'UTC'\n" "$P" >> "$DU/postgresql.conf"
"$PG/pg_ctl" start -D "$D" -l "$(cygpath -w "$E")\\pg_$P.log" -w -t 60 < /dev/null > "$E/01_pgctl.txt" 2>&1 || { anota "STOP pg_ctl"; exit 3; }
psq "CREATE DATABASE gapto2027_gate_plantilla" > /dev/null
G="$E/base"; mkdir -p "$G"; U="$(url gapto2027_gate_plantilla)"
if vr_fase1 "$U"; then anota "fase 1: $(head -1 "$G/02_veredicto_fase1.txt")"; else anota "STOP: fase 1 NO CONFORME: $(paste -sd' ' "$G/02_veredicto_fase1.txt")"; "$PG/pg_ctl" stop -D "$D" -m fast -w >/dev/null 2>&1; exit 3; fi
t0=$(date -u +%T)
( cd "$WT" && env -u PGPASSWORD -u PGPASSFILE -u GAPTO_NEON_TEST_URL PYTHONDONTWRITEBYTECODE=1 GAPTO_TEST_DATABASE_URL="$U" GAPTO_CLEANROOM_URL="$U" TMP="$S" TEMP="$S" python -m pytest tests/database -q -p no:cacheprovider -o junit_family=xunit2 "--junitxml=$(cygpath -w "$G")\\04_database.xml" > "$G/04_database.log" 2>&1 ); rc=$?
anota "04_database sobre la base del replay rc=$rc ($t0-$(date -u +%T)) $(grep -aE '[0-9]+ (passed|failed)' "$G/04_database.log" | tail -1)"
# JUnit sin test_051 (derivado del real; los totales se recalculan)
python -I - "$(cygpath -m "$G/04_database.xml")" "$(cygpath -m "$E/04_database_sin_051.xml")" <<'PYX'
import sys, xml.etree.ElementTree as ET
arbol = ET.parse(sys.argv[1]); raiz = arbol.getroot()
for s in ([raiz] if raiz.tag == "testsuite" else list(raiz.iter("testsuite"))):
    quitar = [c for c in s.findall("testcase") if "test_051_" in (c.get("classname", "") + c.get("file", ""))]
    for c in quitar:
        s.remove(c)
    casos = s.findall("testcase")
    s.set("tests", str(len(casos)))
    for k, et in (("failures", "failure"), ("errors", "error"), ("skipped", "skipped")):
        s.set(k, str(sum(1 for c in casos if c.find(et) is not None)))
arbol.write(sys.argv[2], encoding="utf-8", xml_declaration=True)
print("quitados test_051")
PYX
caso(){ # caso NOMBRE JUNIT ESPERADO(0|1)
  local n="$1" j="$2" esp="$3" r
  G="$E/caso_$n"; mkdir -p "$G"; cp "$E/base/02_manifest.json" "$G/02_manifest.json"
  vr_fase2 "$U" "$j"; r=$?
  anota "caso ($n): runner rc=$(cat "$G/04c_completar.rc") VEREDICTO runner=$(grep -a '^VEREDICTO' "$G/04c_completar.log" | tr '\n' ' ') comprobador rc=$r esperado=$esp -> $( [ "$r" = "$esp" ] && echo OK || echo DISCREPA)"
  [ "$r" = "$esp" ] || echo "$n" >> "$E/discrepancias.txt"
}
caso iv "$E/base/04_database.xml" 0
caso ii "$E/04_database_sin_051.xml" 1
caso i "$E/no_existe_04_database.xml" 1
G="$E/caso_i"; if vr_exige_fase2 "$G/04c_completar.log" "$(cat "$G/04c_completar.rc")" "$G/02_manifest.json" ""; then anota "caso (i) sin argumento junit: ACEPTADO (DISCREPA)"; echo i_sin_arg >> "$E/discrepancias.txt"; else anota "caso (i) sin argumento junit: rechazado OK"; fi
# (iii) mutante de la libreria aplicado a las salidas reales de (i) y (ii)
M="$E/lib_mutante.sh"
python -I - "$(cygpath -m "$AQUI/plantilla_suite_lib.sh")" "$(cygpath -m "$M")" <<'PYX'
import sys, pathlib
t = pathlib.Path(sys.argv[1]).read_text(encoding="utf-8")
i = t.index("vr_exige_fase2() {"); f = t.index("\n}\n", i) + 3
pathlib.Path(sys.argv[2]).write_bytes((t[:i] + 'vr_exige_fase2() {\n  grep -q "RESULTADO: OK" "$1"\n}\n' + t[f:]).encode("utf-8"))
PYX
acepta=""
for n in i ii; do
  G="$E/caso_$n"
  if ( source "$M"; vr_exige_fase2 "$G/04c_completar.log" "$(cat "$G/04c_completar.rc")" "$G/02_manifest.json" "$E/x.xml" ); then acepta="$acepta $n"; fi
done
# el log de (i) no trae «RESULTADO: OK» (el runner sale antes): el mutante lo rechaza por accidente; basta con que acepte uno
[ -n "$acepta" ] && anota "caso (iii) mutante «RESULTADO: OK»: acepta los casos no conformes:$acepta -> la prueba lo DETECTA (MUERTO)" || { anota "caso (iii) mutante: no acepta ningun no conforme (VIVO: la prueba no lo discrimina)"; echo iii >> "$E/discrepancias.txt"; }
G="$E/caso_iv"; : > "$G/fases_con_fallos.txt"; vr_cierre "prueba-plantilla"; rcs=$?
anota "cierre del caso (iv) rc=$rcs"
"$PG/pg_ctl" stop -D "$D" -m fast -w > /dev/null 2>&1; anota "cluster parado"
if [ -s "$E/discrepancias.txt" ] || [ $rcs -ne 0 ]; then anota "PRUEBA DEL INSTRUMENTO: FALLA ($(paste -sd' ' "$E/discrepancias.txt" 2>/dev/null))"; exit 1; fi
anota "PRUEBA DEL INSTRUMENTO: VERDE (i, ii, iii, iv)"; exit 0
