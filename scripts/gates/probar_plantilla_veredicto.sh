#!/usr/bin/env bash
# ============================================================
# GAPTO MOBILE 2027
# Fichero: probar_plantilla_veredicto.sh
# Ruta: scripts/gates/probar_plantilla_veredicto.sh
# Descripcion: Prueba REAL del instrumento de la plantilla (F06-00 06a §1 y 06e) contra un cluster local
#   desechable: vr_inicio (run_id propio), replay 0001..HEAD con el runner real en fase 1 (vr_fase1, sello 1),
#   tests/database sobre ESA base con testsuite gapto_<run_id>, y fase 2 del runner real (vr_fase2, sello 2) en
#   varios casos, cada uno en su carpeta con su copia de la fase 1:
#     (iv)  JUnit real completo de esta ejecucion           -> CONFORME (rc 0);
#     (ii)  JUnit real sin el modulo test_051               -> NO CONFORME (el runner da FALLO_…);
#     (i)   sin JUnit (fichero inexistente)                 -> NO CONFORME;
#     (v)   JUnit real con testsuite de OTRA ejecucion      -> NO CONFORME (custodia: JUnit ajeno);
#     (vi)  fase 2 sobre OTRA base del mismo cluster (copia de la base del replay) -> NO CONFORME (custodia: base);
#     (vii) vr_inicio sobre una carpeta con evidencia residual -> rc 3;
#     (iii) veredicto_replay MUTANTE (M-CUS-01: sin la comprobacion del nombre del testsuite) aplicado a las
#           salidas reales de (v) -> el mutante las acepta, es decir, la prueba lo DETECTA (MUERTO);
#     (viii) admisor real: disposicion de 04_database (rc 0, JUnit propio) = PASS; con el JUnit de (v) = NO-PASS.
#   Al final, vr_cierre del caso (iv) debe dar «SUITE … PASS» con el run_id. Sin Neon ni ENV-DEV; solo 127.0.0.1.
# Uso: bash scripts/gates/probar_plantilla_veredicto.sh EVIDENCIA PUERTO DIR_CLUSTER TMPDIR_W
# Version: 0.1.0 (F06 06-12 D2, mandato a2dc7e75…, decision 06a §1)
# Version: 0.2.0 (F06 06-12 U1, mandato 1aff709a…, decision 06e): vr_inicio, sellos, casos (v)-(viii) y
#   mutante M-CUS-01 sobre salidas reales (sustituye al mutante «RESULTADO: OK» de la v0.1.0)
# Version: 0.3.0 (F06 07-12, mandato ab324972…, decision 07e: D2 v3): interfaz v3 (FASES de la prueba: 02, 04 y
#   04c; testsuite gapto_<run_id>__04_database; sello de fase de 04_database; texto del mutante M-CUS-01 en v3).
#   NO EJECUTADA en el mandato ab324972 (prohibe ejecutar suites de producto); pendiente de su prueba real.
# ============================================================
set -u
[ $# -eq 4 ] || { echo "uso: $0 EVIDENCIA PUERTO DIR_CLUSTER TMPDIR_W"; exit 2; }
E="$1"; P="$2"; DU="$3"; S="$4"; mkdir -p "$E"
AQUI="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"; WT="$(cd "$AQUI/../.." && pwd)"
VR="$AQUI/veredicto_replay.py"; HEAD_MIG="${HEAD_MIG:-0356}"; HEAD_ESP="$(git -C "$WT" rev-parse HEAD)"
PLANTILLA="$AQUI/plantilla_suite_m2.sh"; RESERVAS="$AQUI/reservas_m2.json"; FASES="$E/00_fases_prueba.json"
printf '%s
' '{"version": 1, "fases": [{"fase": "02_replay_fase1", "tipo": "replay"}, {"fase": "04_database", "tipo": "pytest", "seleccion": ["tests/database"], "prefijo": "tests.database.", "modulos_min": 45, "skipped": "permitidos"}, {"fase": "04c_veredicto", "tipo": "replay"}]}' > "$FASES"
PG="/c/Program Files/PostgreSQL/17/bin"; D="$(cygpath -w "$DU")"
R="$E/resumen.txt"; anota(){ echo "$(date -u +%FT%TZ) $*" >> "$R"; }
url(){ echo "postgresql://postgres@127.0.0.1:$P/$1"; }
psq(){ env -u PGPASSWORD -u PGPASSFILE "$PG/psql" -h 127.0.0.1 -p "$P" -U postgres -d postgres -Atc "$1"; }
fallo(){ echo "$1" >> "$E/discrepancias.txt"; }
# shellcheck disable=SC1091
source "$AQUI/plantilla_suite_lib.sh"
( cd "$WT"; git rev-parse HEAD; git status --porcelain ) > "$E/00_identidad.txt"
[ -z "$(git -C "$WT" status --porcelain)" ] || { anota "STOP: arbol con cambios"; exit 3; }
anota "HEAD $HEAD_ESP arbol limpio; lib $(sha256sum "$AQUI/plantilla_suite_lib.sh" | cut -c1-16) vr $(sha256sum "$VR" | cut -c1-16)"
[ -e "$DU" ] && { anota "STOP: el directorio del cluster ya existe"; exit 3; }
netstat -ano | grep LISTENING | grep -q ":$P " && { anota "STOP: puerto $P ocupado"; exit 3; }
"$PG/initdb" -D "$D" -U postgres -A trust -E UTF8 --locale=C > "$E/01_initdb.log" 2>&1 || { anota "STOP initdb"; exit 3; }
printf "\n# prueba de la plantilla (D2 v2): desechable, solo loopback\nport = %s\nlisten_addresses = '127.0.0.1'\ntimezone = 'UTC'\nlog_timezone = 'UTC'\n" "$P" >> "$DU/postgresql.conf"
"$PG/pg_ctl" start -D "$D" -l "$(cygpath -w "$E")\\pg_$P.log" -w -t 60 < /dev/null > "$E/01_pgctl.txt" 2>&1 || { anota "STOP pg_ctl"; exit 3; }
parar(){ "$PG/pg_ctl" stop -D "$D" -m fast -w > /dev/null 2>&1; anota "cluster parado"; }
psq "CREATE DATABASE gapto2027_gate_plantilla" > /dev/null
G="$E/base"; vr_inicio "$G" || { anota "STOP: vr_inicio"; parar; exit 3; }
anota "vr_inicio run_id $RUN_ID · herramientas $VR_HERR"
U="$(url gapto2027_gate_plantilla)"
if vr_fase1 "$U"; then anota "fase 1: $(head -1 "$G/02_veredicto_fase1.txt")"; else anota "STOP: fase 1 NO CONFORME: $(paste -sd' ' "$G/02_veredicto_fase1.txt")"; parar; exit 3; fi
t0=$(date -u +%T)
( cd "$WT" && env -u PGPASSWORD -u PGPASSFILE -u GAPTO_NEON_TEST_URL PYTEST_ADDOPTS="$(vr_addopts 04_database)" PYTHONDONTWRITEBYTECODE=1 GAPTO_TEST_DATABASE_URL="$U" GAPTO_CLEANROOM_URL="$U" TMP="$S" TEMP="$S" python -m pytest tests/database -q -p no:cacheprovider -o junit_family=xunit2 "--junitxml=$(cygpath -w "$G")\\04_database.xml" > "$G/04_database.log" 2>&1 ); rcdb=$?
vr_sellar_fase 04_database "$U" tests/database
anota "04_database sobre la base del replay rc=$rcdb ($t0-$(date -u +%T)) $(grep -aE '[0-9]+ (passed|failed)' "$G/04_database.log" | tail -1)"
# Derivados del JUnit real: sin test_051 (totales recalculados) y con el testsuite de OTRA ejecucion
python -I - "$(cygpath -m "$G/04_database.xml")" "$(cygpath -m "$E/04_database_sin_051.xml")" "$(cygpath -m "$E/04_database_otra_ejecucion.xml")" <<'PYX'
import sys, uuid, xml.etree.ElementTree as ET
def suites(raiz):
    return [raiz] if raiz.tag == "testsuite" else list(raiz.iter("testsuite"))
arbol = ET.parse(sys.argv[1]); raiz = arbol.getroot()
for s in suites(raiz):
    quitar = [c for c in s.findall("testcase") if "test_051_" in (c.get("classname", "") + c.get("file", ""))]
    for c in quitar:
        s.remove(c)
    casos = s.findall("testcase")
    s.set("tests", str(len(casos)))
    for k, et in (("failures", "failure"), ("errors", "error"), ("skipped", "skipped")):
        s.set(k, str(sum(1 for c in casos if c.find(et) is not None)))
arbol.write(sys.argv[2], encoding="utf-8", xml_declaration=True)
arbol = ET.parse(sys.argv[1]); raiz = arbol.getroot()
for s in suites(raiz):
    s.set("name", "gapto_" + uuid.uuid4().hex + "__04_database")
arbol.write(sys.argv[3], encoding="utf-8", xml_declaration=True)
print("derivados: sin test_051 y otra ejecucion")
PYX
# caso NOMBRE URL JUNIT ESPERADO(0|1): carpeta propia con la copia de la fase 1 (manifest, copia intacta y sello 1)
caso(){
  local n="$1" u="$2" j="$3" esp="$4" r
  G="$E/caso_$n"; mkdir -p "$G"
  cp "$E/base/02_manifest.json" "$E/base/02_manifest_fase1.json" "$E/base/sello_fase1.json" "$G/"
  vr_fase2 "$u" "$j"; r=$?
  anota "caso ($n): runner rc=$(cat "$G/04c_completar.rc") VEREDICTO runner=$(grep -a '^VEREDICTO' "$G/04c_completar.log" | tr '\n' ' ') comprobador rc=$r esperado=$esp -> $( [ "$r" = "$esp" ] && echo OK || echo DISCREPA) · $(head -c 300 "$G/04c_veredicto.txt" | tr '\n' ' ')"
  [ "$r" = "$esp" ] || fallo "$n"
}
caso iv "$U" "$E/base/04_database.xml" 0
caso ii "$U" "$E/04_database_sin_051.xml" 1
caso i "$U" "$E/no_existe_04_database.xml" 1
caso v "$U" "$E/04_database_otra_ejecucion.xml" 1
grep -q "no es de esta ejecucion" "$E/caso_v/04c_veredicto.txt" || { anota "caso (v): el rechazo no cita el JUnit ajeno"; fallo v_motivo; }
psq "CREATE DATABASE gapto2027_gate_plantilla_otra TEMPLATE gapto2027_gate_plantilla" > /dev/null
caso vi "$(url gapto2027_gate_plantilla_otra)" "$E/base/04_database.xml" 1
grep -q "base" "$E/caso_vi/04c_veredicto.txt" || { anota "caso (vi): el rechazo no cita la base"; fallo vi_motivo; }
# (vii) vr_inicio sobre carpeta con residuos
( vr_inicio "$E/base" > "$E/caso_vii.txt" 2>&1 ); r=$?
anota "caso (vii) vr_inicio con residuos rc=$r esperado=3 -> $( [ "$r" = 3 ] && echo OK || echo DISCREPA)"; [ "$r" = 3 ] || fallo vii
# (iii) mutante M-CUS-01 de veredicto_replay aplicado a las salidas reales de (v)
M="$E/veredicto_replay_mutante_M-CUS-01.py"
python -I - "$(cygpath -m "$VR")" "$(cygpath -m "$M")" <<'PYX'
import sys, pathlib
t = pathlib.Path(sys.argv[1]).read_text(encoding="utf-8")
viejo = "    if run_id and esperado_nombre is not None and nombres != [esperado_nombre]:"
assert t.count(viejo) == 1, "texto del mutante no encontrado una sola vez"
pathlib.Path(sys.argv[2]).write_bytes(t.replace(viejo, "    if False:").encode("utf-8"))
PYX
G="$E/caso_v"
if VR="$M" vr_exige_fase2 "$G/04c_completar.log" "$(cat "$G/04c_completar.rc")" "$G/02_manifest.json" "$E/04_database_otra_ejecucion.xml"; then
  anota "caso (iii) mutante M-CUS-01 acepta la salida real de (v) -> la prueba lo DETECTA (MUERTO)"
else
  anota "caso (iii) mutante M-CUS-01 rechaza (v) (VIVO: la prueba no lo discrimina) · $(head -c 300 "$G/04c_veredicto.txt" | tr '\n' ' ')"; fallo iii
fi
cp "$G/04c_veredicto.txt" "$E/caso_iii_veredicto_mutante.txt"
# restaurar el 04c_veredicto.txt real de (v) tras la llamada del mutante
VR="$AQUI/veredicto_replay.py" vr_exige_fase2 "$G/04c_completar.log" "$(cat "$G/04c_completar.rc")" "$G/02_manifest.json" "$E/04_database_otra_ejecucion.xml"
# (viii) admisor real
G="$E/caso_v"; cp "$E/04_database_otra_ejecucion.xml" "$G/04_database.xml"; vr_sellar_fase 04_database "$U" tests/database; vr_disposicion 04_database 0; r=$?
anota "caso (viii.b) disposicion con JUnit de otra ejecucion rc=$r esperado=1 -> $( [ "$r" = 1 ] && echo OK || echo DISCREPA) · $(head -1 "$G/04_database.disposicion.txt")"; [ "$r" = 1 ] || fallo viii_b
G="$E/caso_iv"; cp "$E/base/04_database.xml" "$E/base/04_database.sello.json" "$G/"; vr_disposicion 04_database "$rcdb"; r=$?
grep '^02_replay_fase1' "$E/base/fases_disposicion.tsv" >> "$G/fases_disposicion.tsv"
anota "caso (viii.a) disposicion de 04_database rc=$r esperado=0 -> $( [ "$r" = 0 ] && echo OK || echo DISCREPA) · $(head -1 "$G/04_database.disposicion.txt")"; [ "$r" = 0 ] || fallo viii_a
vr_cierre "prueba-plantilla-v3"; rcs=$?
anota "cierre del caso (iv) rc=$rcs · $(tail -1 "$G/99_veredicto.txt" | cut -c1-160)"
grep -q "run_id $RUN_ID" "$G/99_veredicto.txt" || fallo cierre_run_id
parar
if [ -s "$E/discrepancias.txt" ] || [ $rcs -ne 0 ]; then anota "PRUEBA DEL INSTRUMENTO: FALLA ($(paste -sd' ' "$E/discrepancias.txt" 2>/dev/null))"; exit 1; fi
anota "PRUEBA DEL INSTRUMENTO: VERDE (i, ii, iii, iv, v, vi, vii, viii)"; exit 0
