#!/usr/bin/env bash
# ============================================================
# GAPTO MOBILE 2027
# Fichero: plantilla_suite_m2.sh
# Ruta: scripts/gates/plantilla_suite_m2.sh
# Descripcion: Plantilla corregida del script de suite local REAL UTC de M2 (F06-00 06a §1; R-N4-01). Deriva de
#   suite_noche.sh 1.0.0 (N1, e469c293…) con tres cambios:
#   1. VEREDICTO del replay en DOS FASES sobre la MISMA base (plantilla_suite_lib.sh): la fase 1 escribe el
#      manifest (PENDIENTE_SUITE exigido); tests/database corre sobre ESA base (no sobre un clon); la fase 2
#      completa el manifest con su JUnit y exige PASS_INSTANCE_BOOTSTRAP_F03_0001_<head>. Ya no se decide nada
#      con el contrato fisico solo (la linea de RESULTADO del runner). Las demas fases clonan una copia
#      intacta tomada justo tras la fase 1 (gapto2027_gate_fuente), porque tests/database escribe en la base
#      del replay.
#   2. Fase 08c: test_214 con GAPTO_F04R3_CONCURRENCIA=1 (C2a), que los gates anteriores no ejecutaban. Su
#      reserva C2a, como la C1b de 08b, se IDENTIFICA y NO se excluye: la fase corre entera y sus fallos solo
#      cuentan como reserva si TODOS son del nodo reservado.
#   3. Cierre (vr_cierre): rc != 0 y «SUITE <nombre> NO-PASS» si el VEREDICTO no es conforme (rc 5) o si hay
#      fases con fallos fuera de reserva (rc 4); «PASS CON RESERVAS IDENTIFICADAS (no excluidas)» o «PASS», rc 0.
#   Un solo operador, EN SERIE, sin -k ni --deselect ni variables de plazo, UNA tirada. Cluster NUEVO solo
#   loopback, initdb -A trust, UTC comprobado. Identidad (HEAD esperado y arbol limpio) antes de cada fase.
# Uso: bash scripts/gates/plantilla_suite_m2.sh CONFIG
#   CONFIG (bash) fija: NOMBRE E WT P DU HEAD_ESP BASE PERMITIDOS INS MUT_SPEC MUT_ESPERADO TMPDIR_W
#   (opcional) HEAD_MIG (0356 por defecto) y VR (por defecto, veredicto_replay.py junto a esta plantilla).
#   (v0.4.2) AUTORIZADO y AUTORIZADO_SHA (SHA-256 del fichero de alcance, fijado por el mandato del gate).
# Version: 0.1.0 (F06 06-12 D2, mandato a2dc7e75…, decision 06a §1)
# Version: 0.2.0 (F06 06-12 U1, mandato 1aff709a…, decision 06e): cadena de custodia (vr_inicio: G vacio, run_id,
#   JUnit gapto_<run_id>; sellos de fase 1 y 2 con HEAD observado, instancia, base y OID); resultado POR FASE con el
#   admisor de reservas (RESERVAS, por defecto reservas_m2.json: nodo exacto + firma + causa; C2a no admitida) en
#   lugar de vr_reserva por nombre; veredicto unico en 99_veredicto.txt. (opcional) RESERVAS en el CONFIG.
# Version: 0.3.0 (F06 07-12, mandato ab324972…, decision 07e: D2 v3): fases OBLIGATORIAS declaradas en FASES
#   (por defecto fases_m2.json, copiado a 00_fases.json) y completitud en el cierre (AJ-P1-03); cada fase pytest
#   con testsuite gapto_<run_id>__<fase> y sello de fase (seleccion, base y OID observados, SHA del JUnit)
#   (AJ-P1-06); las fases que no son pytest (00c, mutantes) registran su disposicion con vr_registra; el
#   admisor estricto y la coherencia del JUnit los aplica veredicto_replay.py 0.3.0. (opcional) FASES en el CONFIG.
# Version: 0.4.0 (F06 07-12, mandato e7b6bb90…, decision 07h: D2 v4, dictamen P1b):
#   - AUTORIZADO (obligatorio en el CONFIG): JSON del mandato con el SHA-256 del fichero de fases, del de reservas,
#     el candidato y, si lo fija, el del inventario; se comprueba ANTES de empezar y en el cierre (AJ-P1B-03).
#     Por defecto FASES = fases_m2_v4.json (base esperada y skipped autorizados por fase) y RESERVAS =
#     reservas_m2_v3.json (fase, entorno, candidatos, vigencia y condicion de retirada).
#   - Dos pasadas por las mismas lineas de fase: PASO=inventario (pytest --collect-only con la misma orden y entorno,
#     00_inventario.json sellado ANTES de la suite) y PASO=ejecucion (AJ-P1B-03).
#   - Cada base nueva registra su OID al crearla (bases_creadas.tsv) (AJ-P1B-04); cada fase pytest carga el plugin
#     d2_observador_pytest (entorno efectivo OBSERVADO dentro de pytest) y su sello lleva HEAD, instancia, entorno e
#     inventario (AJ-P1B-01/07).
#   - Al final, con el cluster parado y tras la ultima anotacion, vr_sellado_final sella y verifica
#     99_manifest_sha256.txt; la salida del lanzador NO puede estar dentro de $G; cualquier discrepancia -> rc 4
#     NO-PASS, anotado FUERA de $G (suite.sellado.txt) (AJ-P1B-06).
# Version: 0.4.1 (F06 07-12, mandato 0e54e4e7…, decision 07i: D2 v4.1, dictamen P1c):
#   - Tras copiarlos a $G, FASES, RESERVAS y AUTORIZADO apuntan a las COPIAS selladas (solo lectura) y VR_AUTORIZADO_SHA fija
#     el SHA del alcance al empezar; el comprobador lo verifica en cada fase (AJ-P1C-03).
#   - Parada del cluster con vr_parar_cluster (rc comprobado y parada acreditada) ANTES del sellado (AJ-P1C-01), y resultado
#     final unico 99z_resultado_final.txt FUERA de $G (AJ-P1C-02); 99_veredicto.txt es PROVISIONAL. Tambien en el STOP de la
#     fase 1. Sin 99z_resultado_final.txt (STOP de preparacion, rc 3/4) no hay PASS.
#   - AJ-P1C-04 (se acredita en el PRIMER GATE INTEGRAL, no aqui): (a) equivalencia relevante entre el entorno de la coleccion
#     (PASO=inventario: sin PYTEST_ADDOPTS de la fase ni PYTHONPATH del plugin) y el de la ejecucion: los nodos del inventario
#     deben ser los ejecutados, y el junit_suite_name y el plugin no alteran la coleccion; (b) que cada fase real escribe su
#     <fase>.entorno.json con el run_id y la fase, y que las variables vinculantes observadas son las de su linea.
# Version: 0.4.2 (F06 07-12, mandato fef3026e…, decision 07k: D2 v4.2, dictamen P1d):
#   - AJ-P1D-02: AUTORIZADO_SHA (obligatorio en el CONFIG, lo fija el MANDATO del gate) es el SHA-256 del fichero de alcance; se fija
#     en VR_AUTORIZADO_SHA ANTES de leer o copiar nada; el preflight (originales) y vr_copiar_alcance (COPIAS, rc de cada cp) se
#     comprueban contra el; la copia del CONFIG tambien comprueba su rc. Ya no se calcula el SHA sobre la copia.
#   - AJ-P1D-03: al empezar, antes de cualquier STOP, vr_retirar_residuos mueve a _to_delete_ un 99z, parada o sellado de otra
#     ejecucion; el rc de salida exige que el consumidor (vr_verificar_resultado_final) valide un PASS de ESTA ejecucion.
#   - AJ-P1D-01: el puerto libre (01) y la parada se acreditan con vr_observar_puerto (rc y salida de netstat comprobados).
#   - AJ-P1D-05 / AJ-P1C-04 siguen para el primer gate integral.
#   Variable nueva que debe fijar el CONFIG: AUTORIZADO_SHA.
# Version: 0.4.3 (F06 08-12, mandato 5b8585bb…, decision 08g G1: D2 v4.3, dictamen P1e; H-V42-01):
#   - AJ-CU-01/02: guarda INTRINSECA del entorno de lanzamiento (politica de entorno inicial cerrado; prohibidas incluso VACIAS).
#     La libreria (solo funciones) se carga ANTES del CONFIG y vr_entorno_previo decide sobre el entorno HEREDADO antes de ejecutar
#     el CONFIG (codigo no verificado): anota los NOMBRES prohibidos y los retira del proceso, de modo que el CONFIG nunca se
#     ejecuta con ellos. El CONFIG solo se carga para localizar E; vr_retirar_residuos (AJ-P1D-03) y, justo despues y ANTES de
#     cualquier efecto (comprobar-alcance, vr_inicio, copias, cluster, conexiones, replay, inventario y suites),
#     vr_guarda_entorno RECHAZA el lanzamiento si hubo alguna prohibida heredada o exportada por el CONFIG: STOP_ENV_CONTAMINADO,
#     rc 3 (STOP de preparacion: NO-PASS, sin 99z). Si la comprobacion misma falla: STOP_ENV_COMPROBACION_FALLIDA, rc 3. Nunca
#     limpia y continua: la retirada solo sirve al camino de rechazo, que siempre para. Las variables que la plantilla fija
#     DESPUES (GAPTO_CLEANROOM_URL de 04_database y del runner, concurrencia de las fases, GAPTO_D2_*, PYTEST_ADDOPTS) no se miran.
#   - AJ-CU-03: evidencia $G.lanzamiento.txt (FUERA de $G): instrumento, intento, resultado, SOLO NOMBRES y rc; nunca valores.
# Version: 0.4.3.1 (F06 09-12, mandato 4d67002b…, decision 09a-3: D2 v4.3.1, dictamen P1f; H-V43-01/02, AJ-P1F-01..03):
#   - Corrige la v0.4.3, cuyo «el CONFIG solo se carga para localizar E» no lo materializaba ninguna restriccion (H-V43-01): el CONFIG
#     YA NO se ejecuta en el proceso de la plantilla. vr_cargar_config lo ejecuta ('source "$1"') en un proceso HIJO con entorno
#     minimo y solo importa los valores de la lista cerrada de la libreria (vr__nombres_config); sus funciones, sus export y cualquier
#     cambio de VR_* se quedan en el hijo. La decision previa (vr_entorno_previo) es readonly y vive en este proceso: el CONFIG no la
#     puede deshacer ni sustituir las funciones que la consumen. Frontera de confianza completa: cabecera de plantilla_suite_lib.sh.
#   - AJ-P1F-02: si la enumeracion previa no se puede acreditar, la plantilla NO para a ciegas: anota el fallo (decision FALLIDA,
#     readonly), localiza E con el CONFIG en el hijo (que no ve el entorno heredado) y vr_guarda_entorno deja la evidencia y para:
#     STOP_ENV_COMPROBACION_FALLIDA, rc 3, sin comprobar-alcance. Si no se puede localizar E: rc 3 sin evidencia (R-V43-01).
# Version: 0.4.3.2 (F06 09-12, mandato a14c328b…, decision 09a-3: D2 v4.3.2, dictamen P1g; H-V431-01..05, AJ-P1G-01..07):
#   - AJ-P1G-01: una funcion heredada (BASH_FUNC_*) puede suplantar CUALQUIER orden de la shell (source, set, builtin, printf...) y
#     con ella el instrumento entero. Antes de su primera orden la plantilla se REEJECUTA con «/usr/bin/bash -p»: con -p bash no
#     importa funciones del entorno, ni ejecuta BASH_ENV, ni aplica SHELLOPTS/BASHOPTS. La rama de reejecucion solo usa palabras
#     reservadas ([[ ]], if) y una ruta absoluta (bash no importa funciones con «/» en el nombre); su rc es el del instrumento. Si
#     /usr/bin/bash no existe el rc es 127 (sin evidencia ni PASS). Las funciones heredadas se rechazan despues en la guarda
#     (plantilla_suite_lib.sh 0.4.3.2): FALLIDA si suplantan una orden, CONTAMINADO si no. Todo el cuerpo queda en la rama -p.
#   - AJ-P1G-04: tras copiar el alcance y antes del primer uso, STOP si el CONFIG no fija las variables de etapa (BASE PERMITIDOS
#     INS MUT_SPEC MUT_ESPERADO); un valor heredado ya no puede sustituirlas (la libreria las retira antes de importar).
#   - Frontera (H-V431-05): se certifica el aislamiento de variables del instrumento y la declaracion cooperativa del CONFIG, no la
#     deteccion de un CONFIG deshonesto dentro de su propio hijo. Lo que se ejecute ANTES de la primera linea (BASH_ENV del bash que
#     lanza la plantilla) es confianza en el interprete y en el lanzador (R-V432-01).
# Version: 0.4.3.3 (F06 09-12, cola 0912G, mandato dcbe505e…, decision 09s-1 de Moises; cierra R-V432-01):
#   - BASH_ENV, ENV, SHELLOPTS y BASHOPTS heredadas son contaminacion: la guarda (plantilla_suite_lib.sh 0.4.3.3) rechaza el
#     lanzamiento con STOP_ENV_CONTAMINADO, rc 3. Lo que BASH_ENV ya ejecuto antes de la primera linea no se deshace: el gate no
#     da PASS con ese entorno. Sin cambios en el cuerpo de la plantilla.
# ============================================================
if [[ $- != *p* ]]; then
/usr/bin/bash --noprofile --norc -p "$0" "$@"
else
set -u
[ $# -eq 1 ] && [ -f "$1" ] || { echo "uso: $0 CONFIG"; exit 2; }
AQUI="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck disable=SC1091
source "$AQUI/plantilla_suite_lib.sh"
# AJ-CU-01/02 (v0.4.3): decision sobre el entorno HEREDADO antes de ejecutar el CONFIG (solo nombres; sin valores ni procesos)
vr_entorno_previo || echo "STOP_ENV_COMPROBACION_FALLIDA: no se pudo evaluar el entorno heredado; se localiza E para dejar evidencia y se para; NO-PASS, rc 3"
# AJ-P1F-01/03 (v0.4.3.1): el CONFIG corre en un proceso HIJO; solo vuelven los valores de la lista cerrada (nunca funciones ni VR_*)
vr_cargar_config "$1" 'source "$1"' || { echo "STOP_ENV_COMPROBACION_FALLIDA: no se pudo localizar E desde el CONFIG; NO-PASS, rc 3"; exit 3; }
VR="${VR:-$AQUI/veredicto_replay.py}"; HEAD_MIG="${HEAD_MIG:-0356}"
RESERVAS="${RESERVAS:-$AQUI/reservas_m2_v3.json}"; FASES="${FASES:-$AQUI/fases_m2_v4.json}"; PLANTILLA="$AQUI/$(basename "${BASH_SOURCE[0]}")"
G="$E/suite"
# AJ-P1D-03: ningun resultado residual de otra ejecucion queda junto a esta, ni siquiera si la ejecucion para en la preparacion
vr_retirar_residuos "$E" "$G" || exit 3
# AJ-CU-01/02/03 (v0.4.3): guarda del entorno de lanzamiento ANTES de cualquier efecto; rechazo -> STOP rc 3, NO-PASS
vr_guarda_entorno "$G" || exit 3
[ -n "${AUTORIZADO:-}" ] && [ -f "$AUTORIZADO" ] || { echo "STOP: el CONFIG no fija AUTORIZADO (alcance autorizado por el mandato)"; exit 3; }
# AJ-P1D-02: el SHA vinculante del alcance lo fija el MANDATO (AUTORIZADO_SHA) ANTES de leer o copiar nada; no se calcula sobre la copia
case "${AUTORIZADO_SHA:-}" in ""|*[!0-9a-f]*) echo "STOP: el CONFIG no fija AUTORIZADO_SHA (SHA-256 del alcance, del mandato)"; exit 3;; esac
[ ${#AUTORIZADO_SHA} -eq 64 ] || { echo "STOP: AUTORIZADO_SHA no es un SHA-256"; exit 3; }
VR_AUTORIZADO_SHA="$AUTORIZADO_SHA"
python -I "$(_vr_w "$VR")" comprobar-alcance --autorizado "$(_vr_w "$AUTORIZADO")" --autorizado-sha "$VR_AUTORIZADO_SHA"   --fases "$(_vr_w "$FASES")" --reservas "$(_vr_w "$RESERVAS")" --candidato "$HEAD_ESP" --etapa originales || exit 3
PG="/c/Program Files/PostgreSQL/17/bin"; D="$(cygpath -w "$DU")"; S="$TMPDIR_W"
vr_inicio "$G" || exit 3
cp "$1" "$G/00_config.sh" || { echo "STOP: copia del CONFIG fallida"; exit 3; }
# AJ-P1C-03 / AJ-P1D-02: desde aqui solo se consumen las COPIAS (solo lectura), comprobadas contra el SHA fijado antes de copiar
vr_copiar_alcance || exit 3
export VR_AUTORIZADO_SHA
# AJ-P1G-04 (v0.4.3.2): variables de etapa del CONFIG, antes de su primer uso (ninguna puede venir heredada)
for x in BASE PERMITIDOS INS MUT_SPEC MUT_ESPERADO; do [[ -v $x ]] || { echo "STOP: el CONFIG no fija $x"; exit 3; }; done
R="$G/resumen.txt"; anota(){ echo "$(date -u +%FT%TZ) $*" >> "$R"; }
anota "run_id $RUN_ID · herramientas $VR_HERR"
anota "plantilla $(sha256sum "$AQUI/plantilla_suite_m2.sh" | cut -c1-16) lib $(sha256sum "$AQUI/plantilla_suite_lib.sh" | cut -c1-16) vr $(sha256sum "$VR" | cut -c1-16)"
url(){ echo "postgresql://postgres@127.0.0.1:$P/$1"; }
psq(){ env -u PGPASSWORD -u PGPASSFILE "$PG/psql" -h 127.0.0.1 -p "$P" -U postgres -d postgres -Atc "$1"; }
nueva(){ psq "CREATE DATABASE $1 TEMPLATE gapto2027_gate_fuente" > /dev/null 2>&1 && vr_base_creada "$1" || { anota "STOP: base $1 no creada nueva"; exit 3; }; }
identidad(){ [ "$(git -C "$WT" rev-parse HEAD)" = "$HEAD_ESP" ] && [ -z "$(git -C "$WT" status --porcelain)" ] || { anota "STOP: HEAD o arbol inesperado antes de $1"; exit 4; }; }
# 00p comprobacion previa de rutas
falta=""; for f in "$INS/mutantes_m2.py" "$INS/$MUT_SPEC" "$INS/a2_07_superficies_m2-0.txt" "$PG/initdb" "$PG/pg_ctl" "$PG/psql" "$VR" "$AQUI/plantilla_suite_lib.sh" "$WT/scripts/postgres/run_clean_room.py" "$WT/scripts/dev/mutantes_f06_t4_a1_test204.py" "$WT/tests/api/test_204_f05_06_m5_previsiones.py" "$WT/tests/api/test_208_f05_06_m5b_concurrencia_serial.py" "$WT/tests/api/test_214_f04_r3_c2_reabrir_serial.py"; do [ -e "$f" ] || falta="$falta $f"; done
[ -d "$(cygpath -u "$S")" ] || falta="$falta TMP:$S"
[ -z "$falta" ] && anota "00p rutas: todas presentes" || { anota "STOP 00p rutas AUSENTES:$falta"; exit 3; }
( cd "$WT"; git rev-parse HEAD; git rev-parse HEAD^{tree}; git status --porcelain ) > "$G/00_identidad.txt"
identidad inicio; anota "HEAD $HEAD_ESP arbol limpio"
env | grep -E '^GAPTO_' | cut -d= -f1 | sort > "$G/00_variables_gapto_presentes.txt"
# 00b diff acotado frente a BASE
( cd "$WT"; git log --oneline "$BASE..HEAD"; echo; git diff --name-status "$BASE..HEAD"; echo; git diff --stat "$BASE..HEAD" ) > "$G/00b_diff_acotado.txt"
fuera=""; for f in $(git -C "$WT" diff --name-only "$BASE..HEAD"); do case " $PERMITIDOS " in *" $f "*) ;; *) fuera="$fuera $f";; esac; done
[ -z "$fuera" ] && anota "00b diff acotado: $(git -C "$WT" diff --name-only "$BASE..HEAD" | wc -l) ficheros, todos en la lista autorizada; migrations: $(git -C "$WT" diff --name-only "$BASE..HEAD" -- migrations | wc -l)" || { anota "STOP: ficheros fuera de la lista:$fuera"; exit 4; }
# 00c A2-07 diferencial (STOP de fase, no de suite, si falta la lista)
L="$INS/a2_07_superficies_m2-0.txt"
if [ -s "$L" ]; then
  while read -r f; do [ -z "$f" ] && continue; a=$(git -C "$WT" rev-parse "$BASE:$f" 2>/dev/null); b=$(git -C "$WT" rev-parse "HEAD:$f" 2>/dev/null); [ -n "$a" ] && [ -n "$b" ] || { echo "$f | RUTA NO RESUELTA en BASE o HEAD"; continue; }; [ "$a" = "$b" ] && est=igual || est=CAMBIA; echo "$f | BASE->HEAD: $est | commits: $(git -C "$WT" log --format=%h "$BASE..HEAD" -- "$f" | tr '\n' ' ')"; done < "$L" > "$G/00c_a2_07_diferencial.txt"
  anota "00c A2-07: $(grep -c 'CAMBIA' "$G/00c_a2_07_diferencial.txt") de $(wc -l < "$G/00c_a2_07_diferencial.txt") superficies cambian ($(grep -c 'NO RESUELTA' "$G/00c_a2_07_diferencial.txt") sin resolver): $(grep 'CAMBIA' "$G/00c_a2_07_diferencial.txt" | cut -d' ' -f1 | tr '\n' ' ')"
  vr_registra 00c_a2_07 PASS
else anota "STOP-FASE 00c: no existe la lista A2-07 ($L); la suite sigue"; vr_registra 00c_a2_07 NO-PASS; fi
# 01 cluster nuevo, solo loopback, UTC
[ -e "$DU" ] && { anota "STOP: el directorio del cluster ya existe"; exit 3; }
vr_observar_puerto "$P" > "$G/01_puerto.txt" || { anota "STOP: puerto $P no acreditado libre: $(cat "$G/01_puerto.txt")"; exit 3; }
"$PG/initdb" -D "$D" -U postgres -A trust -E UTF8 --locale=C > "$G/01_initdb.log" 2>&1 || { anota "STOP initdb"; exit 3; }
printf "\n# %s: desechable, solo loopback\nport = %s\nlisten_addresses = '127.0.0.1'\ntimezone = 'UTC'\nlog_timezone = 'UTC'\n" "$NOMBRE" "$P" >> "$DU/postgresql.conf"
"$PG/pg_ctl" start -D "$D" -l "$(cygpath -w "$G")\\pg_$P.log" -w -t 60 < /dev/null > "$G/01_pgctl.txt" 2>&1 || { anota "STOP pg_ctl"; exit 3; }
psq "select inet_server_addr(), inet_server_port(), (select system_identifier from pg_control_system()), version()" > "$G/01_destino.txt"; anota "destino $(cut -d'|' -f1-3 "$G/01_destino.txt")"
psq "select name||'='||setting||'|'||source from pg_settings where name in ('TimeZone','log_timezone') order by name" > "$G/01_timezone.txt"; anota "timezone $(tr '\n' ' ' < "$G/01_timezone.txt")"
[ "$(psq 'show timezone')" = "UTC" ] && [ "$(psq 'show log_timezone')" = "UTC" ] || { anota "STOP: el cluster no esta en UTC"; exit 3; }
# 02 replay, FASE 1 del runner (manifest PENDIENTE_SUITE exigido)
psq "CREATE DATABASE gapto2027_gate_plantilla" > /dev/null && vr_base_creada gapto2027_gate_plantilla || { anota "STOP: base del replay no creada"; exit 3; }
if vr_fase1 "$(url gapto2027_gate_plantilla)"; then anota "02 replay fase 1: $(head -1 "$G/02_veredicto_fase1.txt")"
else anota "STOP: 02 replay fase 1 NO CONFORME (rc runner $(cat "$G/02_replay.rc")): $(paste -sd' ' "$G/02_veredicto_fase1.txt")"; vr_cierre "$NOMBRE"; rcs=$?; vr_parar_cluster; rp=$?; anota "parada: $(cat "$G.parada.txt")"; vr_sellado_final > /dev/null; rsel=$?; vr_resultado_final "$NOMBRE" "$rcs" "$rp" "$rsel"; rf=$?; vr_rc_final "$NOMBRE" "$rf"; exit $?; fi
psq "CREATE DATABASE gapto2027_gate_fuente TEMPLATE gapto2027_gate_plantilla" > /dev/null || { anota "STOP: copia fuente no creada"; exit 3; }
ENV_U=(-u PGPASSWORD -u PGPASSFILE -u GAPTO_NEON_TEST_URL -u GAPTO_DB_RUNTIME_ROLE -u GAPTO_F06HIP_BARRERA_LLEGADA_S -u GAPTO_F06HIP_RETENCION_S -u GAPTO_F06HIP_CONTENCION_S -u GAPTO_F06HIP_FIN_S -u GAPTO_F06HIP_LIMPIEZA_S -u B3_LIBRE_REGISTRO -u AJ05_PLAZO_C02 -u GAPTO_M2_CONCURRENCIA -u GAPTO_M5_CONCURRENCIA -u GAPTO_F04R3_CONCURRENCIA -u GAPTO_T204_EVIDENCIA)
# fase(): PASO=inventario -> solo la coleccion (misma orden y entorno, sin crear bases); PASO=ejecucion -> la fase
fase(){ et="$1"; db="$2"; shift 2; identidad "$et"; if [ "$PASO" = inventario ]; then vr_inventario "$et" env "${ENV_U[@]}" PYTHONDONTWRITEBYTECODE=1 "$@" || { anota "STOP: inventario de $et no obtenido (ver 00_inv_$et.salida)"; exit 3; }; return 0; fi; [ "$db" = "gapto2027_gate_plantilla" ] || nueva "$db"; t0=$(date -u +%T); ( cd "$WT" && env "${ENV_U[@]}" PYTEST_ADDOPTS="$(vr_addopts "$et")" PYTHONPATH="$(vr_pythonpath)" GAPTO_D2_OBSERVACION="$(cygpath -w "$G")\\$et.entorno.json" GAPTO_D2_RUN_ID="$RUN_ID" GAPTO_D2_FASE="$et" PYTHONDONTWRITEBYTECODE=1 "$@" ); rc=$?; anota "$et rc=$rc ($t0-$(date -u +%T) UTC) $(grep -aE '[0-9]+ (passed|failed)' "$G/$et.log" | tail -1)"; grep -aE '^(FAILED|ERROR) ' "$G/$et.log" > "$G/$et.fallos.txt"; sel=(); for x in "$@"; do case "$x" in tests/*) sel+=("$x");; esac; done; if [ -f "$G/$et.xml" ]; then vr_sellar_fase "$et" "$(url "$db")" "${sel[@]}"; vr_disposicion "$et" "$rc"; anota "$et: $(head -1 "$G/$et.disposicion.txt")"; else anota "NO-PASS: $et sin JUnit y rc=$rc"; vr_registra "$et" NO-PASS; fi; }
fases_pytest(){
X(){ echo "--junitxml=$(cygpath -w "$G")\\$1.xml"; }
fase 03_guardas m2g_guardas env GAPTO_TEST_DATABASE_URL="$(url m2g_guardas)" TMP="$S" TEMP="$S" python -m pytest tests/api/test_154_f05_01_inventario_categorias.py tests/api/test_160_f05_01_traduccion_locale.py tests/api/test_182_f05_03_inventario_writers.py tests/api/test_230_f05_d052_no_invocacion_f06.py tests/api/test_258_f06_01_b3_inventarios.py tests/api/test_299_f06_02_03_guarda_no_composicion_renta.py tests/api/test_308_f06_02_03_inventario_op21_y_ordenes.py tests/api/test_354_f06_04a_m2_aj2_cierres_sin_escritor.py -q -p no:cacheprovider --rootdir=tests/api -o junit_family=xunit2 "$(X 03_guardas)" > "$G/03_guardas.log" 2>&1
# 04 tests/database sobre la MISMA base del replay y 04c FASE 2 del runner (VEREDICTO conforme exigido)
fase 04_database gapto2027_gate_plantilla env GAPTO_TEST_DATABASE_URL="$(url gapto2027_gate_plantilla)" GAPTO_CLEANROOM_URL="$(url gapto2027_gate_plantilla)" TMP="$S" TEMP="$S" python -m pytest tests/database -q -p no:cacheprovider -o junit_family=xunit2 "$(X 04_database)" > "$G/04_database.log" 2>&1
if [ "$PASO" = ejecucion ]; then if vr_fase2 "$(url gapto2027_gate_plantilla)" "$G/04_database.xml"; then anota "04c VEREDICTO: $(head -1 "$G/04c_veredicto.txt" | cut -c1-200)"
else anota "NO-PASS: 04c VEREDICTO del replay NO CONFORME (rc runner $(cat "$G/04c_completar.rc")): $(paste -sd' ' "$G/04c_veredicto.txt" | cut -c1-600)"; fi; fi
fase 05_backend m2g_backend env GAPTO_TEST_DATABASE_URL="$(url m2g_backend)" TMP="$S" TEMP="$S" python -m pytest tests/backend -q -p no:cacheprovider -o junit_family=xunit2 "$(X 05_backend)" > "$G/05_backend.log" 2>&1
mkdir -p "$G/06_t204_json"
fase 06_api m2g_api env GAPTO_TEST_DATABASE_URL="$(url m2g_api)" GAPTO_T204_EVIDENCIA="$(cygpath -w "$G")\\06_t204_json" TMP="$S" TEMP="$S" python -m pytest tests/api -q -p no:cacheprovider --rootdir=tests/api -o junit_family=xunit2 "$(X 06_api)" > "$G/06_api.log" 2>&1
[ "$PASO" = ejecucion ] && { grep -aqE 'test_204.*(FAILED|ERROR)|^(FAILED|ERROR) .*test_204' "$G/06_api.log" && anota "06_api: test_204 FALLA (diagnostico propio)" || anota "06_api: test_204 sin fallos"; }
for f in "$G"/06_t204_json/t204_ii_*.json; do [ -e "$f" ] || continue; python -I -c "
import json,sys;d=json.load(open(sys.argv[1],encoding='utf-8'))
print('R-MT-02 rama ii:', sys.argv[1].rsplit('/',1)[-1], 'restante_en_barrera=%.2f'%d['p1_restante_en_barrera'], 'restante_al_liberar=%s'%d['p1_restante_al_liberar'], 'status=%s'%d['status'])" "$f" >> "$R"; done
fase 07_test027 gapto2027_cleanroom env GAPTO_CONCURRENCY_URL="$(url gapto2027_cleanroom)" TMP="$S" TEMP="$S" python -m pytest tests/database/test_027_concurrencia.py -v -p no:cacheprovider -o junit_family=xunit2 "$(X 07_test027)" > "$G/07_test027.log" 2>&1
fase 08_test205 m2g_t205 env GAPTO_TEST_DATABASE_URL="$(url m2g_t205)" GAPTO_M5_CONCURRENCIA=1 GAPTO_M5_EVIDENCIA="$(cygpath -w "$G")\\08_t205_json" TMP="$S" TEMP="$S" python -m pytest tests/api/test_205_f05_06_m5_concurrencia_serial.py -v -p no:cacheprovider --rootdir=tests/api -o junit_family=xunit2 "$(X 08_test205)" > "$G/08_test205.log" 2>&1
fase 08b_test208 m2g_t208 env GAPTO_TEST_DATABASE_URL="$(url m2g_t208)" GAPTO_M5_CONCURRENCIA=1 TMP="$S" TEMP="$S" python -m pytest tests/api/test_208_f05_06_m5b_concurrencia_serial.py -v -p no:cacheprovider --rootdir=tests/api -o junit_family=xunit2 "$(X 08b_test208)" > "$G/08b_test208.log" 2>&1
# 08b: la disposicion (C1b admitida por firma, 06e.1) la decide vr_disposicion dentro de fase()
fase 08c_test214 m2g_t214 env GAPTO_TEST_DATABASE_URL="$(url m2g_t214)" GAPTO_F04R3_CONCURRENCIA=1 GAPTO_F04R3_EVIDENCIA="$(cygpath -w "$G")\\08c_t214_json" TMP="$S" TEMP="$S" python -m pytest tests/api/test_214_f04_r3_c2_reabrir_serial.py -v -p no:cacheprovider --rootdir=tests/api -o junit_family=xunit2 "$(X 08c_test214)" > "$G/08c_test214.log" 2>&1
# 08c: C2a NO admitida (06e.1): si falla, la fase es NO-PASS identificada (vr_disposicion)
fase 09_test295 m2g_t295 env GAPTO_TEST_DATABASE_URL="$(url m2g_t295)" GAPTO_F06HIP_CONCURRENCIA=1 GAPTO_F06HIP_EVIDENCIA="$(cygpath -w "$G")\\09_t295_json" TMP="$S" TEMP="$S" python -m pytest tests/api/test_295_f06_01h_concurrencia_serial.py -v -p no:cacheprovider --rootdir=tests/api -o junit_family=xunit2 "$(X 09_test295)" > "$G/09_test295.log" 2>&1
for i in 1 2 3; do fase "10_mant_rol_t329_$i" "m2g_t329_$i" env GAPTO_TEST_DATABASE_URL="$(url "m2g_t329_$i")" TMP="$S" TEMP="$S" python -m pytest tests/api/test_329_f06_t4_mant_rol_runtime.py -v -p no:cacheprovider --rootdir=tests/api -o junit_family=xunit2 "$(X "10_mant_rol_t329_$i")" > "$G/10_mant_rol_t329_$i.log" 2>&1; done
fase 11_test332 m2g_t332 env GAPTO_TEST_DATABASE_URL="$(url m2g_t332)" TMP="$S" TEMP="$S" python -m pytest tests/api/test_332_f06_t4_p1_presupuestos_g5.py -v -p no:cacheprovider --rootdir=tests/api -o junit_family=xunit2 "$(X 11_test332)" > "$G/11_test332.log" 2>&1
fase 12_m2_serial m2g_serial env GAPTO_TEST_DATABASE_URL="$(url m2g_serial)" GAPTO_M2_CONCURRENCIA=1 TMP="$S" TEMP="$S" python -m pytest tests/api/test_348_f06_04a_m2_b9_concurrencia_rn13.py tests/api/test_350_f06_04a_m2_b9_carreras_gr.py tests/api/test_353_f06_04a_m2_b9_cierres_w5w6_serial.py tests/api/test_355_f06_04a_m2_w5_prorroga.py tests/api/test_358_f06_04a_m2r1_b8_revalidacion_y_aislamiento.py -v -p no:cacheprovider --rootdir=tests/api -o junit_family=xunit2 "$(X 12_m2_serial)" > "$G/12_m2_serial.log" 2>&1
}
# AJ-P1B-03: inventario de nodos de TODAS las fases pytest, sellado ANTES de ejecutar ninguna
PASO=inventario; fases_pytest
vr_inventario_cerrar > "$G/00_inventario.txt" 2>&1 || { anota "STOP: $(cat "$G/00_inventario.txt")"; vr_parar_cluster; exit 3; }
anota "$(cat "$G/00_inventario.txt")"
PASO=ejecucion; fases_pytest
# 13 mutantes de M2-R1 (despues de la fase api; un solo operador)
identidad 13_mutantes; nueva m2r1_mut; t0=$(date -u +%T)
( cd "$G" && env -u PGPASSWORD -u PGPASSFILE -u GAPTO_NEON_TEST_URL python -I "$INS/mutantes_m2.py" "$(cygpath -w "$INS/$MUT_SPEC")" "$(cygpath -w "$G")\\13_mutantes.json" > "$G/13_mutantes_salida.txt" 2>&1 ); rc=$?
anota "13_mutantes rc=$rc ($t0-$(date -u +%T) UTC) $(grep RESUMEN "$G/13_mutantes_salida.txt")"
if [ $rc -eq 0 ] && grep -qF "$MUT_ESPERADO" "$G/13_mutantes_salida.txt"; then vr_registra 13_mutantes PASS; else anota "NO-PASS: 13_mutantes"; vr_registra 13_mutantes NO-PASS; fi
# 13b arnes A1 de test_204 (M-T204-01..07; 03 NO_REPRESENTABLE)
identidad 13b_mutantes_a1; nueva m2r1_a1mut; t0=$(date -u +%T); mkdir -p "$G/13b_a1"
( cd "$WT" && env -u PGPASSWORD -u PGPASSFILE -u GAPTO_NEON_TEST_URL -u GAPTO_M2_CONCURRENCIA -u GAPTO_T204_EVIDENCIA PYTHONDONTWRITEBYTECODE=1 GAPTO_TEST_DATABASE_URL="$(url m2r1_a1mut)" GAPTO_MUTANTES_CLASIFICACION="$(cygpath -w "$G")\\13b_a1_clasificacion.jsonl" TMP="$S" TEMP="$S" python -u scripts/dev/mutantes_f06_t4_a1_test204.py --salida "$(cygpath -w "$G")\\13b_a1_resumen.txt" --salidas-dir "$(cygpath -w "$G")\\13b_a1" > "$G/13b_a1_stdout.txt" 2>&1 ); rc=$?
nm=$(grep -c '| MUERTO |' "$G/13b_a1_stdout.txt"); nr=$(grep -c '| NO_REPRESENTABLE |' "$G/13b_a1_stdout.txt")
anota "13b_mutantes_a1 rc=$rc ($t0-$(date -u +%T) UTC) MUERTO=$nm NO_REPRESENTABLE=$nr $(head -1 "$G/13b_a1_stdout.txt")"
if [ $rc -eq 0 ] && [ "$nm" = "8" ] && [ "$nr" = "1" ]; then vr_registra 13b_mutantes_a1 PASS; else anota "NO-PASS: 13b_mutantes_a1"; vr_registra 13b_mutantes_a1 NO-PASS; fi
( cd "$WT"; git rev-parse HEAD; git status --porcelain ) > "$G/99_identidad_final.txt"; identidad final
vr_cierre "$NOMBRE"; rcs=$?
# AJ-P1C-01: parada comprobada y acreditada ANTES del sellado
vr_parar_cluster; rp=$?
anota "FIN cierre PROVISIONAL rc $rcs; parada: $(cat "$G.parada.txt"); a continuacion, sellado final y resultado final (fuera de $G)"
# AJ-P1B-06: nada escribe ya en $G; sellado y verificacion final del manifest
vr_sellado_final; rsel=$?
# AJ-P1C-02 / AJ-P1D-03: resultado final UNICO y vinculante, fuera de la carpeta sellada; el rc de salida exige que el
#   consumidor valide un PASS de ESTA ejecucion (run_id, candidato, instrumento, manifest y parada)
vr_resultado_final "$NOMBRE" "$rcs" "$rp" "$rsel"; rf=$?
vr_rc_final "$NOMBRE" "$rf"; exit $?
fi
