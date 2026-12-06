# shellcheck shell=bash
# ============================================================
# GAPTO MOBILE 2027
# Fichero: plantilla_suite_lib.sh
# Ruta: scripts/gates/plantilla_suite_lib.sh
# Descripcion: Funciones comunes de la plantilla corregida de los scripts de suite/gate local (F06-00 06a §1;
#   R-N4-01). Se carga con `source` desde el script de suite. Sustituye el patron defectuoso
#     run_clean_room.py --head H > 02_replay.log ; grep -q "RESULTADO: OK" 02_replay.log
#   que ignoraba el rc y el VEREDICTO del runner. Procedimiento del runner en DOS FASES sobre la MISMA base:
#     vr_inicio  (v0.2.0) G nuevo o vacio (sin evidencia residual), run_id propio de la ejecucion, nombre del
#                testsuite de TODOS los JUnit = gapto_<run_id> (PYTEST_ADDOPTS) y SHA de las herramientas;
#     vr_fase1   replay con --head/--commit/--manifiesto (PENDIENTE_SUITE exigido por veredicto_replay.py fase1);
#                copia intacta 02_manifest_fase1.json y SELLO 1 (HEAD observado, instancia, base y OID);
#     (la suite tests/database corre sobre ESA base, no sobre un clon)
#     vr_fase2   SELLO 2 (misma observacion + SHA del JUnit) y --completar-manifiesto + --junit sobre esa base;
#                veredicto_replay.py fase2 exige PASS_<alcance>_F03_<primera>_<head> y la cadena de custodia;
#     vr_exige_fase1 / vr_exige_fase2  solo la comprobacion (sin lanzar el runner): rc, log, manifest y sellos;
#     vr_disposicion FASE RC  (v0.2.0) resultado POR FASE con el admisor de reservas (nodo exacto, firma,
#                causa, ningun otro fallo): PASS / RESERVA ADMITIDA / NO-PASS (sustituye a vr_reserva por nombre);
#     vr_cierre  VEREDICTO UNICO: sin VEREDICTO conforme de esta ejecucion -> «SUITE <n> NO-PASS» rc 5; alguna
#                fase NO-PASS -> «SUITE <n> NO-PASS» rc 4; solo reservas admitidas -> «SUITE <n> PASS CON
#                RESERVAS ADMITIDAS» rc 0; sin fallos -> «SUITE <n> PASS» rc 0. Tabla por fase en 99_veredicto.txt.
#   Variables que debe fijar el script: G, WT, VR, HEAD_MIG, HEAD_ESP, PG (bin de PostgreSQL), RESERVAS
#   (fichero de reservas), PLANTILLA (ruta del script de suite) y la funcion anota.
# Version: 0.1.0 (F06 06-12 D2, mandato a2dc7e75…, decision 06a §1)
# Version: 0.2.0 (F06 06-12 U1, mandato 1aff709a…, decision 06e: cadena de custodia, admisor y veredicto unico)
# ============================================================

# _vr_w RUTA -> ruta en forma Windows (C:/...) para python.exe, venga en forma /c/... o C:\...
_vr_w() { cygpath -m "$1"; }

# vr_inicio G -> rc 3 si G existe y no esta vacio; si no, crea G, RUN_ID, PYTEST_ADDOPTS y VR_HERR
vr_inicio() {
  if [ -e "$1" ] && [ -n "$(ls -A "$1" 2>/dev/null)" ]; then echo "STOP: $1 no esta vacio (evidencia residual)"; return 3; fi
  mkdir -p "$1" || return 3
  RUN_ID="$(python -I -c 'import uuid; print(uuid.uuid4().hex)')"
  export RUN_ID
  export PYTEST_ADDOPTS="-o junit_suite_name=gapto_${RUN_ID}"
  echo "$RUN_ID" > "$1/00_run_id.txt"
  VR_HERR="$(python -I -c 'import hashlib,json,sys; print(json.dumps({n: hashlib.sha256(open(p,"rb").read()).hexdigest() for n,p in zip(sys.argv[1::2],sys.argv[2::2])}, sort_keys=True))' \
    plantilla "$(_vr_w "$PLANTILLA")" lib "$(_vr_w "${BASH_SOURCE[0]}")" veredicto "$(_vr_w "$VR")" runner "$(_vr_w "$WT/scripts/postgres/run_clean_room.py")")"
  export VR_HERR
  echo "$VR_HERR" > "$1/00_herramientas.json"
}

# _vr_observa URL ETAPA [MANIFIESTO] [JUNIT] -> escribe $G/sello_<etapa>.json observando HEAD, arbol, instancia y base
_vr_observa() {
  local inst base oid head limpio=0
  inst="$(env -u PGPASSWORD -u PGPASSFILE "$PG/psql" "$1" -Atc "select coalesce(host(inet_server_addr()),'local')||'|'||inet_server_port()||'|'||(select system_identifier from pg_control_system())")"
  base="$(env -u PGPASSWORD -u PGPASSFILE "$PG/psql" "$1" -Atc "select current_database()")"
  oid="$(env -u PGPASSWORD -u PGPASSFILE "$PG/psql" "$1" -Atc "select oid from pg_database where datname = current_database()")"
  head="$(git -C "$WT" rev-parse HEAD)"; [ -z "$(git -C "$WT" status --porcelain)" ] && limpio=1
  python -I "$(_vr_w "$VR")" sellar --etapa "$2" --salida "$(_vr_w "$G/sello_$2.json")" --run-id "$RUN_ID" \
    --head-observado "$head" --arbol-limpio "$limpio" --instancia "$inst" --base "$base" --oid "${oid:-}" \
    --herramientas "$VR_HERR" ${3:+--manifiesto "$(_vr_w "$3")"} ${4:+--junit "$(_vr_w "$4")"} >> "$G/sellos.log" 2>&1
}

# vr_exige_fase1 LOG RC MANIFIESTO -> rc del comprobador; deja la salida en $G/02_veredicto_fase1.txt
vr_exige_fase1() {
  python -I "$(_vr_w "$VR")" fase1 --log "$(_vr_w "$1")" --rc "$2" --manifiesto "$(_vr_w "$3")" --head "$HEAD_MIG" --commit "$HEAD_ESP" \
    --run-id "${RUN_ID:-}" --sello "$(_vr_w "$G/sello_fase1.json")" > "$G/02_veredicto_fase1.txt" 2>&1
}

# vr_exige_fase2 LOG RC MANIFIESTO JUNIT -> rc del comprobador; deja la salida en $G/04c_veredicto.txt
vr_exige_fase2() {
  python -I "$(_vr_w "$VR")" fase2 --log "$(_vr_w "$1")" --rc "$2" --manifiesto "$(_vr_w "$3")" --junit "$(_vr_w "$4")" --head "$HEAD_MIG" \
    --commit "$HEAD_ESP" --alcance "${VR_ALCANCE:-INSTANCE_BOOTSTRAP}" --primera "${VR_PRIMERA:-0001}" --run-id "${RUN_ID:-}" \
    --sello-fase1 "$(_vr_w "$G/sello_fase1.json")" --sello-fase2 "$(_vr_w "$G/sello_fase2.json")" \
    --manifiesto-fase1 "$(_vr_w "$G/02_manifest_fase1.json")" > "$G/04c_veredicto.txt" 2>&1
}

# vr_fase1 URL_BASE -> lanza el runner (fase 1), copia y sella; exige PENDIENTE_SUITE; rc 0 solo si conforme
vr_fase1() {
  local rc
  ( cd "$WT" && env -u PGPASSWORD -u PGPASSFILE -u GAPTO_NEON_TEST_URL GAPTO_CLEANROOM_URL="$1" \
      PYTHONIOENCODING=utf-8 PYTHONDONTWRITEBYTECODE=1 python -I scripts/postgres/run_clean_room.py \
      --head "$HEAD_MIG" --commit "$HEAD_ESP" --manifiesto "$(_vr_w "$G/02_manifest.json")" \
      > "$G/02_replay.log" 2>&1 ); rc=$?
  echo "$rc" > "$G/02_replay.rc"
  [ -f "$G/02_manifest.json" ] && cp "$G/02_manifest.json" "$G/02_manifest_fase1.json"
  _vr_observa "$1" fase1 "$G/02_manifest_fase1.json"
  vr_exige_fase1 "$G/02_replay.log" "$rc" "$G/02_manifest.json"
}

# vr_fase2 URL_BASE JUNIT -> sella y completa el manifest con el JUnit de tests/database sobre la MISMA base
vr_fase2() {
  local rc
  _vr_observa "$1" fase2 "" "$2"
  ( cd "$WT" && env -u PGPASSWORD -u PGPASSFILE -u GAPTO_NEON_TEST_URL GAPTO_CLEANROOM_URL="$1" \
      PYTHONIOENCODING=utf-8 PYTHONDONTWRITEBYTECODE=1 python -I scripts/postgres/run_clean_room.py \
      --completar-manifiesto "$(_vr_w "$G/02_manifest.json")" --junit "$(_vr_w "$2")" \
      > "$G/04c_completar.log" 2>&1 ); rc=$?
  echo "$rc" > "$G/04c_completar.rc"
  if vr_exige_fase2 "$G/04c_completar.log" "$rc" "$G/02_manifest.json" "$2"; then
    head -1 "$G/04c_veredicto.txt" > "$G/veredicto_replay_conforme.txt"; return 0
  fi
  rm -f "$G/veredicto_replay_conforme.txt"; return 1
}

# vr_disposicion FASE RC -> resultado por fase con el admisor (JUnit $G/FASE.xml); rc 0 PASS, 3 reserva, 1 NO-PASS
vr_disposicion() {
  local r
  python -I "$(_vr_w "$VR")" disposicion --fase "$1" --rc "$2" --junit "$(_vr_w "$G/$1.xml")" --run-id "${RUN_ID:-}" \
    --reservas "$(_vr_w "$RESERVAS")" > "$G/$1.disposicion.txt" 2>&1; r=$?
  printf '%s\t%s\n' "$1" "$(head -1 "$G/$1.disposicion.txt" | sed 's/^FASE [^:]*: //')" >> "$G/fases_disposicion.tsv"
  case $r in
    0) ;;
    3) echo "$1" >> "$G/reservas_admitidas.txt" ;;
    *) echo "$1" >> "$G/fases_con_fallos.txt" ;;
  esac
  return $r
}

# vr_cierre NOMBRE -> veredicto unico en el resumen y en 99_veredicto.txt; devuelve el rc de la suite
vr_cierre() {
  local n="$1" v
  {
    echo "run_id ${RUN_ID:-}"
    echo "replay: $(head -1 "$G/veredicto_replay_conforme.txt" 2>/dev/null | cut -c1-120)"
    [ -s "$G/fases_disposicion.tsv" ] && tr -d '\r' < "$G/fases_disposicion.tsv"
    [ -s "$G/fases_con_fallos.txt" ] && echo "fases NO-PASS: $(tr -d '\r' < "$G/fases_con_fallos.txt" | sort -u | paste -sd' ')"
  } > "$G/99_veredicto.txt"
  if [ ! -s "$G/veredicto_replay_conforme.txt" ] || ! grep -q '^VEREDICTO CONFORME (fase2): PASS_' "$G/veredicto_replay_conforme.txt" \
     || ! grep -q "\"run_id\": \"${RUN_ID:-sin_run_id}\"" "$G/veredicto_replay_conforme.txt"; then
    v="SUITE $n NO-PASS: VEREDICTO del replay de esta ejecucion no conforme o ausente (ver 02_veredicto_fase1.txt y 04c_veredicto.txt)"
    echo "$v" >> "$G/99_veredicto.txt"; anota "$v"; return 5
  fi
  if [ -s "$G/fases_con_fallos.txt" ]; then
    v="SUITE $n NO-PASS: fases sin disposicion admitida: $(tr -d '\r' < "$G/fases_con_fallos.txt" | sort -u | paste -sd' ') · run_id $RUN_ID"
    echo "$v" >> "$G/99_veredicto.txt"; anota "$v"; return 4
  fi
  if [ -s "$G/reservas_admitidas.txt" ]; then
    v="SUITE $n PASS CON RESERVAS ADMITIDAS: $(grep -h 'RESERVA ADMITIDA' "$G/fases_disposicion.tsv" | tr '\t' ' ' | paste -sd';') · run_id $RUN_ID · $(cat "$G/veredicto_replay_conforme.txt")"
    echo "$v" >> "$G/99_veredicto.txt"; anota "$v"; return 0
  fi
  v="SUITE $n PASS · run_id $RUN_ID · $(cat "$G/veredicto_replay_conforme.txt")"
  echo "$v" >> "$G/99_veredicto.txt"; anota "$v"; return 0
}
