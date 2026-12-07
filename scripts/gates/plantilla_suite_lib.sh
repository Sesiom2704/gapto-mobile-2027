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
# Version: 0.3.0 (F06 07-12, mandato ab324972…, decision 07e: D2 v3) · _vr_observa registra el rc de cada
#   observacion SQL y la URL de procedimiento sin credenciales (AJ-P1-07); vr_addopts FASE (testsuite
#   gapto_<run_id>__<fase>) y vr_sellar_fase (sello de fase: seleccion, base y OID observados, SHA del JUnit)
#   (AJ-P1-06); vr_disposicion con el fichero de fases declaradas ($FASES) y el sello de fase; vr_registra para
#   las fases que no son pytest; vr_fase1/vr_fase2 registran 02_replay_fase1 y 04c_veredicto; vr_cierre delega
#   en «veredicto_replay.py cierre» la completitud: cada fase obligatoria con UNA disposicion valida (AJ-P1-03).
#   Variable nueva que debe fijar el script: FASES (fichero JSON de fases declaradas).
# Version: 0.4.0 (F06 07-12, mandato e7b6bb90…, decision 07h: D2 v4, dictamen P1b):
#   - vr_disposicion escribe la fila del TSV A PARTIR DEL RC del comprobador (rc 0 <-> PASS, rc 3 <-> RESERVA
#     ADMITIDA, cualquier otro <-> NO-PASS), con el rc en una tercera columna; una primera linea aparente de exito con
#     un rc incompatible queda NO-PASS (AJ-P1B-02). vr_registra tambien registra el rc (0 PASS, 1 NO-PASS).
#   - vr_disposicion pasa al admisor el candidato ($HEAD_ESP), el sello del replay, el inventario y bases_creadas.tsv
#     (AJ-P1B-01/03/04); vr_cierre pasa el alcance AUTORIZADO por el mandato ($AUTORIZADO: SHA de fases, reservas,
#     inventario y candidato) (AJ-P1B-03); vr_exige_fase2 pasa el sello de 04_database (AJ-P1B-04).
#   - vr_inventario FASE ORDEN… (pytest --collect-only -q con la misma orden y entorno de la fase, ANTES de la suite)
#     y vr_inventario_cerrar (00_inventario.json) (AJ-P1B-03); vr_base_creada NOMBRE (OID al crear la base).
#   - vr_sellar_fase observa tambien HEAD, arbol e instancia y sella el entorno observado por el plugin
#     d2_observador_pytest (vr_addopts lo carga con -p; vr_pythonpath) y el SHA del inventario (AJ-P1B-01/07).
#   - vr_sellado_final: con el cluster parado y sin escritores, sella 99_manifest_sha256.txt, comprueba que la
#     salida del lanzador no esta dentro de $G y verifica el manifest; cualquier discrepancia -> NO-PASS (AJ-P1B-06).
#   - VR_CONVENCION (por defecto v4) solo para reprocesado RETROSPECTIVO; el cierre lo marca «[RETROSPECTIVA …]».
#   Variables nuevas que debe fijar el script: AUTORIZADO (alcance autorizado JSON) y, en G, el inventario.
# Version: 0.4.1 (F06 07-12, mandato 0e54e4e7…, decision 07i: D2 v4.1, dictamen P1c):
#   - vr_parar_cluster (AJ-P1C-01): rc de «pg_ctl stop» comprobado y parada ACREDITADA («pg_ctl status» = 3 y el puerto $P sin
#     escucha); resultado FUERA de $G ($G.parada.txt); rc 0 solo si acreditada.
#   - vr_resultado_final (AJ-P1C-02): 99z_resultado_final.txt FUERA de $G, unico resultado vinculante (run_id, veredicto
#     provisional, parada, SHA y verificacion del manifest, rc definitivo); 99_veredicto.txt pasa a ser PROVISIONAL.
#   - vr_disposicion y vr_cierre pasan --autorizado y --autorizado-sha ($VR_AUTORIZADO_SHA, tomado al empezar): el
#     comprobador verifica EN CADA FASE que el alcance, las fases y las reservas consumidos son los autorizados (AJ-P1C-03).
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
  local inst base oid head limpio=0 ri rb ro
  inst="$(env -u PGPASSWORD -u PGPASSFILE "$PG/psql" "$1" -Atc "select coalesce(host(inet_server_addr()),'local')||'|'||inet_server_port()||'|'||(select system_identifier from pg_control_system())")"; ri=$?
  base="$(env -u PGPASSWORD -u PGPASSFILE "$PG/psql" "$1" -Atc "select current_database()")"; rb=$?
  oid="$(env -u PGPASSWORD -u PGPASSFILE "$PG/psql" "$1" -Atc "select oid from pg_database where datname = current_database()")"; ro=$?
  head="$(git -C "$WT" rev-parse HEAD)"; [ -z "$(git -C "$WT" status --porcelain)" ] && limpio=1
  python -I "$(_vr_w "$VR")" sellar --etapa "$2" --salida "$(_vr_w "$G/sello_$2.json")" --run-id "$RUN_ID" \
    --head-observado "$head" --arbol-limpio "$limpio" --instancia "$inst" --base "$base" --oid "${oid:-}" \
    --rc-sql "$ri,$rb,$ro" --url-procedimiento "${1##*@}" \
    --herramientas "$VR_HERR" ${3:+--manifiesto "$(_vr_w "$3")"} ${4:+--junit "$(_vr_w "$4")"} >> "$G/sellos.log" 2>&1
}

# vr_addopts FASE -> PYTEST_ADDOPTS de la fase: testsuite gapto_<run_id>__<fase> (AJ-P1-06)
vr_addopts() { echo "-o junit_suite_name=gapto_${RUN_ID}__$1 -p d2_observador_pytest"; }

# vr_pythonpath -> PYTHONPATH de las fases: la carpeta del plugin d2_observador_pytest (instrumento, no producto)
vr_pythonpath() { local o; o="$(cygpath -w "$(dirname "${BASH_SOURCE[0]}")/observador")"; echo "$o${PYTHONPATH:+;$PYTHONPATH}"; }

# vr_base_creada NOMBRE -> registra en $G/bases_creadas.tsv el OID de la base recien creada (OID esperado de su fase)
vr_base_creada() {
  local oid
  oid="$(env -u PGPASSWORD -u PGPASSFILE "$PG/psql" -h 127.0.0.1 -p "$P" -U postgres -d postgres -Atc "select oid from pg_database where datname = '$1'")" || return 1
  [ -n "$oid" ] || return 1
  printf '%s\t%s\n' "$1" "$oid" >> "$G/bases_creadas.tsv"
}

# vr_inventario FASE ORDEN... -> $G/00_inv_FASE.txt con los nodeids de «pytest --collect-only -q» de la MISMA orden
#   (sin --junitxml ni -v/-q de la fase); rc != 0 o coleccion vacia -> rc 1
vr_inventario() {
  local f="$1" x r; local a=(); shift
  for x in "$@"; do case "$x" in --junitxml=*|-v|-vv|-q|-qq) ;; *) a+=("$x");; esac; done
  ( cd "$WT" && "${a[@]}" --collect-only -q ) > "$G/00_inv_$f.salida" 2>&1; r=$?
  grep -a '::' "$G/00_inv_$f.salida" | tr -d '\r' > "$G/00_inv_$f.txt"
  [ $r -eq 0 ] && [ -s "$G/00_inv_$f.txt" ]
}

# vr_inventario_cerrar -> $G/00_inventario.json (nodos esperados de cada fase pytest, sellado ANTES de la suite)
vr_inventario_cerrar() {
  python -I "$(_vr_w "$VR")" inventario --g "$(_vr_w "$G")" --fases "$(_vr_w "$FASES")" --run-id "$RUN_ID" --head "$HEAD_ESP"
}

# vr_sellar_fase FASE URL SELECCION... -> $G/FASE.sello.json (run_id, fase, seleccion, base y OID observados,
#   rc de esa observacion SQL y SHA del JUnit). La conexion de pytest queda como garantia de PROCEDIMIENTO.
vr_sellar_fase() {
  local f="$1" u="$2" inst base oid head limpio=0 r=0; shift 2
  inst="$(env -u PGPASSWORD -u PGPASSFILE "$PG/psql" "$u" -Atc "select coalesce(host(inet_server_addr()),'local')||'|'||inet_server_port()||'|'||(select system_identifier from pg_control_system())")" || r=1
  base="$(env -u PGPASSWORD -u PGPASSFILE "$PG/psql" "$u" -Atc "select current_database()")" || r=1
  oid="$(env -u PGPASSWORD -u PGPASSFILE "$PG/psql" "$u" -Atc "select oid from pg_database where datname = current_database()")" || r=1
  head="$(git -C "$WT" rev-parse HEAD)"; [ -z "$(git -C "$WT" status --porcelain)" ] && limpio=1
  python -I "$(_vr_w "$VR")" sellar-fase --salida "$(_vr_w "$G/$f.sello.json")" --run-id "$RUN_ID" --fase "$f" \
    --base "${base:-}" --oid "${oid:-}" --rc-sql "$r" --junit "$(_vr_w "$G/$f.xml")" --head-observado "$head" \
    --arbol-limpio "$limpio" --instancia "${inst:-}" --entorno "$(_vr_w "$G/$f.entorno.json")" \
    --inventario "$(_vr_w "$G/00_inventario.json")" --seleccion "$@" >> "$G/sellos.log" 2>&1
}

# vr_registra FASE ESTADO -> disposicion de una fase que no es pytest (control, replay, mutantes)
vr_registra() {
  local r=1; [ "$2" = "PASS" ] && r=0
  printf '%s\t%s\t%s\n' "$1" "$2" "$r" >> "$G/fases_disposicion.tsv"
  [ "$2" = "PASS" ] || echo "$1" >> "$G/fases_con_fallos.txt"
}

# vr_exige_fase1 LOG RC MANIFIESTO -> rc del comprobador; deja la salida en $G/02_veredicto_fase1.txt
vr_exige_fase1() {
  python -I "$(_vr_w "$VR")" fase1 --log "$(_vr_w "$1")" --rc "$2" --manifiesto "$(_vr_w "$3")" --head "$HEAD_MIG" --commit "$HEAD_ESP" \
    --run-id "${RUN_ID:-}" --sello "$(_vr_w "$G/sello_fase1.json")" --convencion "${VR_CONVENCION:-v4}" > "$G/02_veredicto_fase1.txt" 2>&1
}

# vr_exige_fase2 LOG RC MANIFIESTO JUNIT -> rc del comprobador; deja la salida en $G/04c_veredicto.txt
vr_exige_fase2() {
  python -I "$(_vr_w "$VR")" fase2 --log "$(_vr_w "$1")" --rc "$2" --manifiesto "$(_vr_w "$3")" --junit "$(_vr_w "$4")" --head "$HEAD_MIG" \
    --commit "$HEAD_ESP" --alcance "${VR_ALCANCE:-INSTANCE_BOOTSTRAP}" --primera "${VR_PRIMERA:-0001}" --run-id "${RUN_ID:-}" \
    --sello-fase1 "$(_vr_w "$G/sello_fase1.json")" --sello-fase2 "$(_vr_w "$G/sello_fase2.json")" \
    --manifiesto-fase1 "$(_vr_w "$G/02_manifest_fase1.json")" --sello-database "$(_vr_w "$G/04_database.sello.json")" \
    --convencion "${VR_CONVENCION:-v4}" > "$G/04c_veredicto.txt" 2>&1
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
  if vr_exige_fase1 "$G/02_replay.log" "$rc" "$G/02_manifest.json"; then vr_registra 02_replay_fase1 PASS; return 0; fi
  vr_registra 02_replay_fase1 NO-PASS; return 1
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
    head -1 "$G/04c_veredicto.txt" > "$G/veredicto_replay_conforme.txt"; vr_registra 04c_veredicto PASS; return 0
  fi
  rm -f "$G/veredicto_replay_conforme.txt"; vr_registra 04c_veredicto NO-PASS; return 1
}

# vr_disposicion FASE RC -> resultado por fase con el admisor (JUnit $G/FASE.xml); rc 0 PASS, 3 reserva, 1 NO-PASS.
#   El estado del TSV se deriva del RC del comprobador (AJ-P1B-02): rc 0 exige la linea «FASE <f>: PASS»; rc 3 exige
#   «FASE <f>: RESERVA ADMITIDA …»; cualquier otro rc, o una linea que no corresponde a su rc, es NO-PASS.
vr_disposicion() {
  local r l e
  python -I "$(_vr_w "$VR")" disposicion --fase "$1" --rc "$2" --junit "$(_vr_w "$G/$1.xml")" --run-id "${RUN_ID:-}" \
    --reservas "$(_vr_w "$RESERVAS")" --fases "$(_vr_w "${FASES:-/sin_fichero_de_fases}")" \
    --sello-fase "$(_vr_w "$G/$1.sello.json")" --candidato "${HEAD_ESP:-}" --sello-replay "$(_vr_w "$G/sello_fase1.json")" \
    --inventario "$(_vr_w "$G/00_inventario.json")" --bases-creadas "$(_vr_w "$G/bases_creadas.tsv")" \
    --autorizado "$(_vr_w "${AUTORIZADO:-/sin_alcance_autorizado}")" --autorizado-sha "${VR_AUTORIZADO_SHA:-}" \
    --convencion "${VR_CONVENCION:-v4}" > "$G/$1.disposicion.txt" 2>&1; r=$?
  l="$(head -1 "$G/$1.disposicion.txt" | tr -d '\r')"
  case $r in
    0) [ "$l" = "FASE $1: PASS" ] && e=PASS || e=NO-PASS ;;
    3) case "$l" in "FASE $1: RESERVA ADMITIDA "*) e="${l#FASE "$1": }" ;; *) e=NO-PASS ;; esac ;;
    *) e=NO-PASS ;;
  esac
  printf '%s\t%s\t%s\n' "$1" "$e" "$r" >> "$G/fases_disposicion.tsv"
  case $e in
    PASS) ;;
    RESERVA*) echo "$1" >> "$G/reservas_admitidas.txt" ;;
    *) echo "$1" >> "$G/fases_con_fallos.txt"; [ $r -eq 0 ] || [ $r -eq 3 ] && r=1 ;;
  esac
  return $r
}

# vr_cierre NOMBRE -> veredicto unico en el resumen y en 99_veredicto.txt; devuelve el rc de la suite
vr_cierre() {
  local v r
  v="$(python -I "$(_vr_w "$VR")" cierre --g "$(_vr_w "$G")" --nombre "$1" --run-id "${RUN_ID:-}" \
       --fases "$(_vr_w "${FASES:-/sin_fichero_de_fases}")" --autorizado "$(_vr_w "${AUTORIZADO:-/sin_alcance_autorizado}")" \
       --autorizado-sha "${VR_AUTORIZADO_SHA:-}" --convencion "${VR_CONVENCION:-v4}")"; r=$?
  [ -n "$v" ] || v="SUITE $1 NO-PASS: el cierre no produjo veredicto (rc $r)"
  [ $r -eq 0 ] || [ $r -eq 4 ] || [ $r -eq 5 ] || r=4
  anota "$v"; return $r
}

# vr_sellado_final -> AJ-P1B-06. Se llama al FINAL, con el cluster parado y despues de la ultima anotacion en $G:
#   1) la salida estandar y de errores del proceso (la del lanzador) no puede estar dentro de $G;
#   2) sella $G/99_manifest_sha256.txt; 3) verifica cada entrada y que no haya ficheros nuevos.
#   El resultado va FUERA de $G ($G.sellado.txt) y solo DESPUES de verificar se copia a la salida estandar (si esa
#   salida estuviera dentro de $G, esa copia seria precisamente la escritura posterior que la guarda 1 impide).
#   rc 0 conforme; 1 -> la suite es NO-PASS.
vr_sellado_final() {
  local gw fd p r=0 out="$G.sellado.txt"
  gw="$(cd "$G" && pwd -P)"
  for fd in 1 2; do
    p="$(readlink "/proc/$$/fd/$fd" 2>/dev/null)"
    case "$p" in "$gw"/*|"$G"/*) echo "SELLADO NO CONFORME: la salida $fd del lanzador ($p) esta dentro de $G" >> "$out"; r=1 ;; esac
  done
  python -I "$(_vr_w "$VR")" sellar-manifiesto --g "$(_vr_w "$G")" >> "$out" 2>&1 || r=1
  python -I "$(_vr_w "$VR")" verificar-manifiesto --g "$(_vr_w "$G")" >> "$out" 2>&1 || r=1
  cat "$out"
  return $r
}

# vr_parar_cluster -> AJ-P1C-01: para el cluster ($PG/pg_ctl, $D, $P) comprobando el rc de «pg_ctl stop» y ACREDITA la parada:
#   «pg_ctl status» = 3 (no hay servidor) y ningun LISTENING en el puerto $P. Resultado FUERA de $G ($G.parada.txt).
#   rc 0 solo si la parada queda acreditada; en otro caso no puede haber resultado final PASS.
vr_parar_cluster() {
  local rs rst esc out="$G.parada.txt"
  "$PG/pg_ctl" stop -D "$D" -m fast -w > /dev/null 2>&1; rs=$?
  "$PG/pg_ctl" status -D "$D" > /dev/null 2>&1; rst=$?
  esc="$(netstat -ano 2>/dev/null | grep LISTENING | grep -c ":$P ")"
  if [ "$rs" -eq 0 ] && [ "$rst" -eq 3 ] && [ "$esc" = "0" ]; then
    echo "PARADA ACREDITADA: pg_ctl stop rc 0; pg_ctl status rc 3 (sin servidor); puerto $P sin escucha" > "$out"; return 0
  fi
  echo "PARADA NO ACREDITADA: pg_ctl stop rc $rs; pg_ctl status rc $rst (3 = parado); escuchas en el puerto $P: $esc" > "$out"; return 1
}

# vr_resultado_final NOMBRE RC_CIERRE RC_PARADA RC_SELLADO -> AJ-P1C-02: escribe $(dirname $G)/99z_resultado_final.txt, FUERA
#   de la carpeta sellada y UNICO resultado vinculante; recalcula la verificacion del manifest; devuelve el rc definitivo.
vr_resultado_final() {
  python -I "$(_vr_w "$VR")" resultado-final --g "$(_vr_w "$G")" --nombre "$1" --run-id "${RUN_ID:-}" --rc-cierre "$2" \
    --rc-parada "$3" --parada "$(_vr_w "$G.parada.txt")" --rc-sellado "$4" --salida "$(_vr_w "$(dirname "$G")/99z_resultado_final.txt")"
}
