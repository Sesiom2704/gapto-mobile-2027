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
# Version: 0.4.2 (F06 07-12, mandato fef3026e…, decision 07k: D2 v4.2, dictamen P1d):
#   - vr_observar_puerto P (AJ-P1D-01): rc de netstat comprobado y salida interpretable; cuatro estados (SIN_ESCUCHA,
#     CON_ESCUCHA, ERROR_OBSERVADOR, NO_INTERPRETABLE); solo SIN_ESCUCHA acredita. vr_parar_cluster lo usa y anota el run_id.
#   - vr_retirar_residuos E G (AJ-P1D-03): al EMPEZAR, un 99z_resultado_final.txt, $G.parada.txt o $G.sellado.txt de otra
#     ejecucion se mueve a $E/_to_delete_residuo_<utc>_<n>/ (si el movimiento falla, STOP); nunca se acepta un residuo.
#   - vr_copiar_alcance (AJ-P1D-02): copia fases, reservas y alcance a $G comprobando el rc de cada copia y verifica las COPIAS
#     contra VR_AUTORIZADO_SHA, fijado por el MANDATO antes de copiar (comprobar-alcance del comprobador).
#   - vr_resultado_final pasa el candidato y la identidad del instrumento; vr_verificar_resultado_final (consumidor) comprueba
#     la identidad del 99z (run_id, candidato, instrumento, rc, manifest y parada de ESTA ejecucion), no solo que exista.
# Version: 0.4.3 (F06 08-12, mandato 5b8585bb…, decision 08g G1: D2 v4.3, dictamen P1e; H-V42-01):
#   - vr_entorno_previo + vr_guarda_entorno G (AJ-CU-01/02/03): guarda intrinseca del entorno de lanzamiento con politica de ENTORNO
#     INICIAL CERRADO. vr_entorno_previo (ANTES de ejecutar el CONFIG) anota los NOMBRES prohibidos heredados y los retira del proceso
#     para que el CONFIG no los vea; vr_guarda_entorno (tras vr_retirar_residuos) rechaza si hubo alguno o si el CONFIG exporto uno
#     (compgen -e en el momento de la guarda). La retirada no es limpiar y seguir: ese camino siempre termina en STOP. Prohibidas, sin
#     distinguir mayusculas y aunque esten VACIAS: GAPTO_*, PG* (libpq: destino, credenciales y opciones), DATABASE_URL, PYTHONPATH,
#     PYTHONHOME, PYTEST_ADDOPTS y PYTEST_PLUGINS (inyeccion de codigo en las fases pytest). Sin excepciones heredadas: la plantilla
#     fija despues, en sus lineas, las que necesita (inventario_variables_v43.md). Resultado: ENTORNO_LIMPIO (rc 0),
#     STOP_ENV_CONTAMINADO (rc 3) o STOP_ENV_COMPROBACION_FALLIDA (rc 3: no se tomo el entorno, no se pudo identificar el
#     instrumento o no se pudo escribir la evidencia). Evidencia FUERA de $G ($G.lanzamiento.txt) con instrumento, intento,
#     resultado, SOLO NOMBRES y rc; nunca valores. Sin procesos capaces de usar credenciales (solo builtins, date y sha256sum).
#   - vr_retirar_residuos retira tambien un $G.lanzamiento.txt de otra ejecucion.
# Version: 0.4.3.1 (F06 09-12, mandato 4d67002b…, decision 09a-3: D2 v4.3.1, dictamen P1f; H-V43-01/02, AJ-P1F-01..05):
#   - AJ-P1F-01/03: la decision sobre el entorno heredado (VR_PROHIBIDAS_HEREDADAS, VR_ENTORNO_TOMADO) y lo que el CONFIG declara
#     (VR_PROHIBIDAS_CONFIG, VR_CONFIG_FALLO) quedan readonly en el proceso del INSTRUMENTO, y el CONFIG YA NO se ejecuta en ese
#     proceso: vr_cargar_config lo ejecuta en un proceso HIJO (bash --noprofile --norc bajo /usr/bin/env -i con un entorno minimo) y
#     solo importa, por un volcado en el descriptor 3, los valores de una LISTA CERRADA de nombres (vr__nombres_config). Readonly no es
#     la garantia; lo es la frontera de proceso. FRONTERA DE CONFIANZA DEL CONFIG:
#       * que puede ejecutar: cualquier codigo Bash y cualquier programa, pero SOLO en su proceso hijo (y sus descendientes). No es un
#         sandbox del sistema operativo: no se le impide escribir ficheros, abrir conexiones o terminar procesos (R-P1F-03; la
#         certificacion presupone interprete, PATH, herramientas y perimetro de ejecucion confiables).
#       * que variables puede modificar en el instrumento: SOLO las de vr__nombres_config (NOMBRE E WT P DU HEAD_ESP BASE PERMITIDOS
#         INS MUT_SPEC MUT_ESPERADO TMPDIR_W HEAD_MIG VR RESERVAS FASES AUTORIZADO AUTORIZADO_SHA), de una linea, como texto (printf -v,
#         sin eval). Ninguna es de las familias prohibidas. Sus export no llegan al instrumento ni a ninguna fase.
#       * que funciones puede definir: las que quiera en su hijo; ninguna llega al instrumento (no se hace source en su proceso).
#       * estado exclusivo del instrumento: las funciones de la libreria y de la plantilla, VR_PROHIBIDAS_HEREDADAS, VR_ENTORNO_TOMADO,
#         VR_PROHIBIDAS_CONFIG, VR_CONFIG_FALLO, VR_AUTORIZADO_SHA, RUN_ID, G y el resto de variables que fija la plantilla.
#       * como se garantiza: frontera de proceso (el hijo no puede escribir en la memoria del instrumento); el volcado se valida (nombres
#         de la lista cerrada, una vez cada uno, sin saltos de linea, terminado en FIN): cualquier desviacion -> STOP_ENV_COMPROBACION_
#         FALLIDA. Lo que el hijo DECLARA (exportadas prohibidas) solo puede AÑADIR motivos de rechazo; nunca quitar los del instrumento.
#   - AJ-P1F-02: enumeracion verificable (vr__enumerar): builtin compgen -e con rc comprobado y CENTINELA exportado que debe aparecer en
#     la lista (distingue «sin coincidencias» de «la enumeracion no funciono»); se hace antes del CONFIG (vr_entorno_previo), en el hijo
#     tras el CONFIG (vr__volcado_config) y en el instrumento en la guarda. Un fallo -> STOP_ENV_COMPROBACION_FALLIDA, rc 3, sin
#     comprobar-alcance. Si falla la enumeracion previa, el CONFIG solo corre en el hijo con entorno minimo (no ve el heredado) para
#     localizar E y dejar la evidencia; la decision ya es FALLIDA.
#   - Evidencia: linea «motivo:» con el motivo real del rechazo (solo nombres y textos fijos; nunca valores).
#   - (Nota de v0.4.3.2) El texto «si falla la enumeracion previa, el CONFIG solo corre en el hijo...» describe el flujo vigente;
#     el comentario antiguo de vr_entorno_previo («la plantilla para entonces sin cargar el CONFIG») ya no lo describia y se corrige.
# Version: 0.4.3.2 (F06 09-12, mandato a14c328b…, decision 09a-3: D2 v4.3.2, dictamen P1g; H-V431-01..05, AJ-P1G-01..07):
#   CLASE DE ATAQUE CERRADA (H-V431-01): una FUNCION HEREDADA (BASH_FUNC_<nombre>%% en el entorno) puede suplantar cualquier orden
#   de la shell (builtin, compgen, source, set, printf, [ ...) y, con ello, cualquier mecanismo del instrumento, no solo la
#   enumeracion. Se cierra en tres capas:
#   - AJ-P1G-01 (a) la plantilla se reejecuta con «/usr/bin/bash -p» antes de su primera orden (solo palabras reservadas y una ruta
#     absoluta, que una funcion importada no puede suplantar: bash no importa nombres con «/»). Con -p bash NO importa funciones
#     del entorno, ni ejecuta BASH_ENV, ni aplica SHELLOPTS/BASHOPTS: el instrumento corre con su propia tabla de funciones.
#     Comprobado en MSYS (bash 5.2.37): las entradas BASH_FUNC_* siguen en environ y se ven desde una orden externa.
#   - AJ-P1G-01 (b) enumeracion CONTRASTADA (vr__enum_valida): ademas del rc y del CENTINELA, la lista de builtin compgen -e se
#     compara en los dos sentidos con la de una orden EXTERNA por ruta absoluta (vr__enum_externa: /usr/bin/env -0; existe, es
#     ejecutable y es un fichero segun type -t, rc comprobado con wait y gramatica NOMBRE=valor estricta, separador NUL). Una lista
#     parcial (aunque traiga el centinela) no coincide -> enumeracion no fiable. Un segundo centinela no se usa: no prueba nada.
#   - AJ-P1G-01 (c) funciones heredadas: si suplantan una orden (type -t no vacio: builtin, palabra reservada, fichero o funcion de
#     la libreria) la enumeracion es NO FIABLE (vr__enum_valida; STOP_ENV_COMPROBACION_FALLIDA, N14b); si no, son CONTAMINACION
#     heredada (vr__funciones_heredadas -> VR_PROHIBIDAS_HEREDADAS; STOP_ENV_CONTAMINADO). Lista blanca: VACIA. En el proceso HIJO
#     del CONFIG las funciones exportadas solo pueden ser del propio CONFIG (env -i) y no llegan al instrumento: frontera H-V431-05.
#   - AJ-P1G-02: el hijo vuelca el rc de la carga (registro «R rc», tomado justo tras 'source') y el receptor lo comprueba aparte del
#     volcado: rc != 0 -> «fallo de carga del CONFIG (rc N)», STOP_ENV_COMPROBACION_FALLIDA, rc 3, sin efectos y sin PASS si hay E;
#     sin E, el contrato de R-V43-01 (rc 3 sin evidencia propia).
#   - AJ-P1G-03: el receptor valida POR SI MISMO cada linea (gramatica completa por expresion regular, nombre de la lista cerrada,
#     separador, valor sin caracteres de control -CR incluido-, registros V unicos, R unico, FIN unico y final) y el resultado de cada
#     asignacion (printf -v con rc y relectura). Lo que el hijo omita no se da por bueno.
#   - AJ-P1G-04: antes de importar se RETIRAN del instrumento todos los nombres de la lista cerrada (valores heredados o residuales):
#     E y las obligatorias en la carga (vr__obligatorias_config) solo existen si llegan en un registro V valido; las que tienen
#     default autorizado (VR HEAD_MIG RESERVAS FASES) toman el default de la plantilla, nunca el heredado; las de etapa (BASE
#     PERMITIDOS INS MUT_SPEC MUT_ESPERADO) las exige la plantilla antes de su primer uso.
#   - FRONTERA (H-V431-05): la plantilla certifica el AISLAMIENTO de variables del instrumento respecto del entorno heredado y del
#     CONFIG, y la DECLARACION COOPERATIVA del CONFIG; no detecta un CONFIG deshonesto que falsifique su declaracion dentro de su hijo
#     (lo que exporte ahi no llega al instrumento). La separacion de procesos no es aislamiento del sistema operativo.
# Version: 0.4.3.3 (F06 09-12, cola 0912G, mandato dcbe505e…, decision 09s-1 de Moises; cierra R-V432-01 de HANDOFF_D2v432):
#   - Prohibidas tambien BASH_ENV, ENV, SHELLOPTS y BASHOPTS (variables de arranque de bash), con el mismo tratamiento que
#     PYTHONPATH/PYTEST_PLUGINS (vr__prohibida: sin distinguir mayusculas, vacias incluidas; STOP_ENV_CONTAMINADO, rc 3). Con -p el
#     instrumento no las aplica, pero el bash que lanza la plantilla (y la primera rama, sin -p) si: BASH_ENV ya se ha ejecutado
#     y SHELLOPTS/BASHOPTS ya se han aplicado cuando la guarda las ve. La guarda no deshace eso: rechaza el lanzamiento.
#   - SHELLOPTS y BASHOPTS son READONLY en bash: 'unset' falla. vr_entorno_previo las saca del entorno exportado con 'export -n'
#     (siguen anotadas como heredadas); cualquier otro nombre se retira con 'unset', como antes. Comprobado en MSYS (bash 5.2.37):
#     con -p las cuatro siguen en environ y builtin compgen -e las lista; tras 'export -n' ni compgen -e ni un hijo las ven.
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

# vr_observar_puerto P -> AJ-P1D-01: observa las escuchas TCP del puerto P con «netstat -ano» y ACREDITA positivamente el estado.
#   Imprime UNO de cuatro estados y devuelve su rc:
#     SIN_ESCUCHA (rc 0)       netstat rc 0, salida interpretable (cabecera «Proto» y al menos una fila TCP con direccion:puerto)
#                              y ninguna fila LISTENING cuya direccion local termine en :P;
#     CON_ESCUCHA (rc 1)       salida interpretable con alguna fila LISTENING en :P;
#     ERROR_OBSERVADOR (rc 2)  netstat no se pudo ejecutar o devolvio rc != 0;
#     NO_INTERPRETABLE (rc 3)  rc 0 pero la salida no tiene la forma esperada (vacia, sin cabecera o sin filas TCP).
#   Solo SIN_ESCUCHA acredita la ausencia de escuchas; los otros tres nunca producen PASS.
vr_observar_puerto() {
  local s r n e
  s="$(netstat -ano 2>&1)"; r=$?
  if [ $r -ne 0 ]; then echo "ERROR_OBSERVADOR (netstat rc $r)"; return 2; fi
  s="$(printf '%s\n' "$s" | tr -d '\r')"
  n="$(printf '%s\n' "$s" | awk '$1 == "TCP" && $2 ~ /:[0-9]+$/ { k++ } END { print k + 0 }')"
  if ! printf '%s\n' "$s" | grep -qE '^[[:space:]]*Proto[[:space:]]' || [ "$n" -eq 0 ]; then
    echo "NO_INTERPRETABLE (netstat rc 0; filas TCP reconocibles: $n)"; return 3
  fi
  e="$(printf '%s\n' "$s" | awk -v p=":$1" '$1 == "TCP" && $4 == "LISTENING" && substr($2, length($2) - length(p) + 1) == p { k++ } END { print k + 0 }')"
  if [ "$e" -ne 0 ]; then echo "CON_ESCUCHA ($e filas LISTENING en el puerto $1)"; return 1; fi
  echo "SIN_ESCUCHA (netstat rc 0; $n filas TCP interpretadas; ninguna LISTENING en el puerto $1)"; return 0
}

# vr_parar_cluster -> AJ-P1C-01 / AJ-P1D-01: para el cluster ($PG/pg_ctl, $D, $P) comprobando el rc de «pg_ctl stop» y ACREDITA la
#   parada: «pg_ctl status» = 3 (no hay servidor) y vr_observar_puerto = SIN_ESCUCHA (observacion positiva, no la mera falta de
#   lineas). Resultado FUERA de $G ($G.parada.txt), con el run_id de ESTA ejecucion. rc 0 solo si la parada queda acreditada.
vr_parar_cluster() {
  local rs rst obs ro out="$G.parada.txt"
  "$PG/pg_ctl" stop -D "$D" -m fast -w > /dev/null 2>&1; rs=$?
  "$PG/pg_ctl" status -D "$D" > /dev/null 2>&1; rst=$?
  obs="$(vr_observar_puerto "$P")"; ro=$?
  if [ "$rs" -eq 0 ] && [ "$rst" -eq 3 ] && [ "$ro" -eq 0 ]; then
    echo "PARADA ACREDITADA: run_id ${RUN_ID:-}; pg_ctl stop rc 0; pg_ctl status rc 3 (sin servidor); puerto $P: $obs" > "$out"; return 0
  fi
  echo "PARADA NO ACREDITADA: run_id ${RUN_ID:-}; pg_ctl stop rc $rs; pg_ctl status rc $rst (3 = parado); observador del puerto $P rc $ro: $obs" > "$out"; return 1
}

# vr_retirar_residuos E G -> AJ-P1D-03: al EMPEZAR, antes de cualquier STOP posible, retira los resultados residuales de OTRA
#   ejecucion que estan fuera de la carpeta sellada ($E/99z_resultado_final.txt, $G.parada.txt y $G.sellado.txt) moviendolos a
#   $E/_to_delete_residuo_<utc>_<pid>/. Nunca se borran ni se aceptan. rc != 0 (la plantilla para) si alguno no se puede mover.
vr_retirar_residuos() {
  local e="$1" g="$2" f dst="" r=0
  for f in "$e/99z_resultado_final.txt" "$g.parada.txt" "$g.sellado.txt" "$g.lanzamiento.txt"; do
    [ -e "$f" ] || continue
    [ -n "$dst" ] || { dst="$e/_to_delete_residuo_$(date -u +%Y%m%dT%H%M%SZ)_$$"; mkdir -p "$dst" || return 1; }
    chmod u+w "$f" 2>/dev/null
    if mv "$f" "$dst/" && [ ! -e "$f" ]; then echo "residuo de otra ejecucion retirado: $f -> $dst/"; else echo "STOP: residuo no retirado: $f"; r=1; fi
  done
  return $r
}

# vr__prohibida NOMBRE -> rc 0 si el nombre (sin distinguir mayusculas: python en Windows las normaliza) es de una familia prohibida
#   en el entorno HEREDADO (politica de entorno inicial cerrado, AJ-CU-01; inventario_variables_v43.md). (v0.4.3.3) Tambien las
#   variables de arranque de bash BASH_ENV, ENV, SHELLOPTS y BASHOPTS (decision 09s-1, R-V432-01)
vr__prohibida() {
  case "${1^^}" in
    GAPTO_*|PG*|DATABASE_URL|PYTHONPATH|PYTHONHOME|PYTEST_ADDOPTS|PYTEST_PLUGINS|BASH_ENV|ENV|SHELLOPTS|BASHOPTS) return 0 ;;
  esac
  return 1
}

# vr_entorno_previo -> AJ-CU-01/02 (v0.4.3). La plantilla la llama ANTES de cargar el CONFIG. Anota en VR_PROHIBIDAS_HEREDADAS los
#   NOMBRES prohibidos del entorno heredado (aunque esten vacios; solo builtins, sin valores) y los retira del proceso para que el
#   CONFIG, codigo ejecutable no verificado, no los vea. NO decide continuar: vr_guarda_entorno rechazara el lanzamiento. rc != 0 si no
#   puede completar: la decision queda FALLIDA (readonly) y la plantilla sigue SOLO para localizar E con el CONFIG en su hijo (que no
#   ve el entorno heredado) y dejar la evidencia; vr_guarda_entorno para con STOP_ENV_COMPROBACION_FALLIDA (corregido en v0.4.3.2).
#   (v0.4.3.1) Enumeracion verificada (vr__enumerar): si falla, VR_ENTORNO_TOMADO queda 0 (readonly) y rc 1. La decision queda
#   readonly en el proceso del instrumento; el CONFIG no corre en este proceso (vr_cargar_config).
#   (v0.4.3.2) AJ-P1G-01: las funciones heredadas que no suplantan una orden se anotan como prohibidas heredadas (no se pueden
#   retirar del environ, pero el instrumento, bash -p, no las importa y el lanzamiento se rechaza).
vr_entorno_previo() {
  local n lista fun
  VR_PROHIBIDAS_HEREDADAS=""; VR_ENTORNO_TOMADO=0
  lista="$(vr__enumerar)" || { readonly VR_PROHIBIDAS_HEREDADAS VR_ENTORNO_TOMADO; return 1; }
  for n in $lista; do
    vr__prohibida "$n" || continue
    VR_PROHIBIDAS_HEREDADAS="$VR_PROHIBIDAS_HEREDADAS $n"
  done
  # (v0.4.3.3) SHELLOPTS y BASHOPTS son readonly en bash: no se pueden retirar con unset; se dejan de exportar (export -n)
  for n in $VR_PROHIBIDAS_HEREDADAS; do
    case $n in
      SHELLOPTS|BASHOPTS) export -n "$n" || { readonly VR_PROHIBIDAS_HEREDADAS VR_ENTORNO_TOMADO; return 1; } ;;
      *) unset "$n" || { readonly VR_PROHIBIDAS_HEREDADAS VR_ENTORNO_TOMADO; return 1; } ;;
    esac
  done
  fun="$(vr__funciones_heredadas)" || { readonly VR_PROHIBIDAS_HEREDADAS VR_ENTORNO_TOMADO; return 1; }
  for n in $fun; do VR_PROHIBIDAS_HEREDADAS="$VR_PROHIBIDAS_HEREDADAS $n"; done
  VR_ENTORNO_TOMADO=1
  readonly VR_PROHIBIDAS_HEREDADAS VR_ENTORNO_TOMADO
}

# vr__enumerar -> AJ-P1F-02 (v0.4.3.1). Nombres de las variables exportadas, uno por linea, con la enumeracion VERIFICADA: rc de
#   builtin compgen -e comprobado y CENTINELA exportado que tiene que aparecer en la lista. rc 1 si no se puede acreditar.
vr__enumerar() {
  local l
  export VR__CENTINELA_ENUM=1
  l="$(builtin compgen -e)" && vr__enum_valida "$l" || return 1
  unset VR__CENTINELA_ENUM
  printf '%s\n' "$l" | while IFS= read -r n; do [ "$n" = VR__CENTINELA_ENUM ] || printf '%s\n' "$n"; done
}

# vr__enum_valida LISTA -> rc 0 si la lista de compgen contiene el centinela Y (v0.4.3.2, AJ-P1G-01) coincide en los dos sentidos con
#   la enumeracion EXTERNA del environ real (vr__enum_externa); fuera de la comparacion solo quedan «_» (lo fija bash al lanzar la
#   orden) y los nombres que no son identificadores (ProgramFiles(x86)...; si uno es de una familia prohibida -> rc 1). Una funcion
#   heredada que suplanta una orden (type -t no vacio) hace la enumeracion NO FIABLE (rc 1), salvo en el hijo del CONFIG, donde solo
#   puede ser del propio CONFIG (llamada desde vr__volcado_config; frontera H-V431-05).
vr__enum_valida() {
  local n c=" " e=" " x f cent=0 hijo=0
  for n in $1; do c="$c$n "; [ "$n" = VR__CENTINELA_ENUM ] && cent=1; done
  [ $cent = 1 ] || return 1
  case " ${FUNCNAME[*]} " in *" vr__volcado_config "*) hijo=1 ;; esac
  x="$(vr__enum_externa)" || return 1
  while IFS= read -r n; do
    case $n in
      BASH_FUNC_*%%) f="${n#BASH_FUNC_}"; f="${f%'%%'}"
                     [ $hijo = 1 ] || [ -z "$(type -t -- "$f" 2>/dev/null)" ] || return 1 ;;
      _) ;;
      *) if [[ $n =~ ^[A-Za-z_][A-Za-z0-9_]*$ ]]; then
           e="$e$n "
           case $c in *" $n "*) ;; *) return 1 ;; esac
         elif vr__prohibida "$n"; then return 1
         fi ;;
    esac
  done <<< "$x"
  case $e in *" VR__CENTINELA_ENUM "*) ;; *) return 1 ;; esac
  for n in $1; do case $e in *" $n "*) ;; *) return 1 ;; esac; done
  return 0
}

# vr__enum_externa -> AJ-P1G-01 (v0.4.3.2). NOMBRES del environ real del proceso, uno por linea, leidos de una orden EXTERNA por ruta
#   absoluta (/usr/bin/env -0): existe, es ejecutable y type -t dice «file» (no funcion ni alias); su rc se comprueba (wait); cada
#   registro NUL tiene que ser NOMBRE=valor con nombre no vacio y sin caracteres de control, y el ultimo tiene que estar terminado.
#   rc 1 si algo no se puede acreditar (la salida parcial no se usa).
vr__enum_externa() {
  local envbin=/usr/bin/env x="" n r=0
  [ -x "$envbin" ] && [ "$(type -t "$envbin")" = file ] || return 1
  while IFS= read -r -d '' x; do
    case $x in *=*) ;; *) r=1; break ;; esac
    n="${x%%=*}"
    case $n in ""|*[[:cntrl:]]*) r=1; break ;; esac
    printf '%s\n' "$n"
    x=""
  done < <("$envbin" -0)
  wait $! || r=1
  [ -z "$x" ] || r=1
  return $r
}

# vr__funciones_heredadas -> AJ-P1G-01 (v0.4.3.2). Nombres BASH_FUNC_*%% del environ (funciones exportadas heredadas) que NO suplantan
#   ninguna orden: son contaminacion heredada (STOP_ENV_CONTAMINADO). Las que suplantan una orden las rechaza vr__enum_valida
#   (enumeracion no fiable). Lista blanca de funciones heredadas: VACIA. rc 1 si la enumeracion externa no se puede acreditar.
vr__funciones_heredadas() {
  local x n f
  x="$(vr__enum_externa)" || return 1
  while IFS= read -r n; do
    case $n in
      BASH_FUNC_*%%) f="${n#BASH_FUNC_}"; f="${f%'%%'}"; [ -n "$(type -t -- "$f" 2>/dev/null)" ] || printf '%s\n' "$n" ;;
    esac
  done <<< "$x"
}

# vr__obligatorias_config -> AJ-P1G-04 (v0.4.3.2). Variables de la lista cerrada SIN default autorizado que la plantilla usa antes de
#   su primer efecto: solo valen si llegan en un registro V valido del CONFIG. Con default de la plantilla: VR HEAD_MIG RESERVAS
#   FASES. De etapa (las exige la plantilla antes de su primer uso): BASE PERMITIDOS INS MUT_SPEC MUT_ESPERADO.
vr__obligatorias_config() {
  echo "E NOMBRE HEAD_ESP WT DU TMPDIR_W P AUTORIZADO AUTORIZADO_SHA"
}

# vr__nombres_config -> LISTA CERRADA de variables que el CONFIG puede fijar en el instrumento (AJ-P1F-03)
vr__nombres_config() {
  echo "NOMBRE E WT P DU HEAD_ESP BASE PERMITIDOS INS MUT_SPEC MUT_ESPERADO TMPDIR_W HEAD_MIG VR RESERVAS FASES AUTORIZADO AUTORIZADO_SHA"
}

# vr__volcado_config -> corre en el proceso HIJO tras cargar el CONFIG: escribe en el descriptor 3 «V nombre valor» de la lista
#   cerrada, «X nombre» si el valor tiene caracteres de control (saltos de linea), «P nombre» por cada prohibida exportada (solo nombres; enumeracion
#   verificada) o «ENUM_FALLIDA», y «FIN».
#   (v0.4.3.2, AJ-P1G-02) RC = rc de la carga ('source'), tomado justo despues de ella; se vuelca como «R rc» antes que nada. El
#   receptor (vr_cargar_config) lo comprueba aparte y repite TODAS las validaciones (AJ-P1G-03): lo que haga el hijo no se da por bueno.
vr__volcado_config() {
  local n v lista
  printf 'R %s\n' "${1:-}" >&3
  for n in $(vr__nombres_config); do
    [[ -v $n ]] || continue
    v="${!n}"
    case $v in *[[:cntrl:]]*) printf 'X %s\n' "$n" >&3; continue ;; esac   # sin $'..': declare -f los altera en MSYS
    printf 'V %s %s\n' "$n" "$v" >&3
  done
  if lista="$(vr__enumerar)"; then
    for n in $lista; do if vr__prohibida "$n"; then printf 'P %s\n' "$n" >&3; fi; done
  else
    printf 'ENUM_FALLIDA\n' >&3
  fi
  printf 'FIN\n' >&3
}

# vr_cargar_config CONFIG CARGA -> AJ-P1F-01/03 (v0.4.3.1). Ejecuta CARGA (la plantilla pasa 'source "$1"') en un proceso HIJO con
#   entorno minimo (/usr/bin/env -i: PATH y las de sistema de Windows, ninguna prohibida) y solo importa los valores de la lista
#   cerrada. Fija readonly VR_PROHIBIDAS_CONFIG (nombres prohibidos que el CONFIG exporto) y VR_CONFIG_FALLO (motivo si el volcado no
#   se puede acreditar). rc 0 si hay E (la guarda decidira); rc 1 si no se pudo localizar E (la plantilla para con rc 3).
#   (v0.4.3.2) AJ-P1G-04: antes de importar retira del instrumento TODOS los nombres de la lista cerrada (heredados o residuales), asi
#   que E y las obligatorias solo existen si llegan en un registro V valido. AJ-P1G-02: el rc de la carga (registro R) se comprueba
#   aparte del rc del volcado. AJ-P1G-03: el receptor valida cada linea por si mismo (gramatica, lista cerrada, separador, sin
#   caracteres de control, V/R/FIN unicos, FIN final) y el resultado de cada asignacion. El primer fallo de protocolo es el motivo;
#   un fallo de carga tiene prioridad. Se sigue leyendo solo para localizar E (registro V bien formado) y dejar la evidencia.
vr_cargar_config() {
  local cfg="$1" carga="$2" envbin=/usr/bin/env datos linea n v fin=0 vistos=" " hijo x pas=() rcc="" fp="" fc="" falta=""
  local re_v='^V ([A-Za-z_][A-Za-z0-9_]*) (.*)$' re_p='^P ([A-Za-z_][A-Za-z0-9_]*)$' re_x='^X ([A-Za-z_][A-Za-z0-9_]*)$' re_r='^R ([0-9]{1,3})$'
  VR_PROHIBIDAS_CONFIG=""; VR_CONFIG_FALLO=""
  for n in $(vr__nombres_config); do unset "$n" || fp="${fp:-no se pudo retirar un valor heredado de la lista cerrada}"; done
  for x in PATH SYSTEMROOT SystemRoot WINDIR windir TEMP TMP HOME USERPROFILE MSYSTEM LANG; do [[ -v $x ]] && pas+=("$x=${!x}"); done
  hijo="$(declare -f vr__prohibida vr__enumerar vr__enum_valida vr__enum_externa vr__nombres_config vr__volcado_config)"$'\n'"$carga"$'\n'"vr__volcado_config \"\$?\""
  if [ -x "$envbin" ] && [ -n "${BASH:-}" ]; then
    datos="$("$envbin" -i "${pas[@]}" "$BASH" --noprofile --norc -c "$hijo" vr_config "$cfg" 3>&1 1>&2)" || fp="${fp:-el proceso del CONFIG termino con error}"
  else
    fp="${fp:-no se pudo crear el proceso del CONFIG}"; datos=""
  fi
  if [ -n "$datos" ]; then
    while IFS= read -r linea; do
      [ $fin = 0 ] || fp="${fp:-volcado del CONFIG con lineas tras FIN}"
      if [[ $linea == *[[:cntrl:]]* ]]; then fp="${fp:-volcado del CONFIG con caracteres de control}"; continue; fi
      if [[ $linea =~ $re_v ]]; then
        n="${BASH_REMATCH[1]}"; v="${BASH_REMATCH[2]}"
        case " $(vr__nombres_config) " in *" $n "*) ;; *) fp="${fp:-volcado del CONFIG con un nombre fuera de la lista cerrada}"; continue ;; esac
        case "$vistos" in *" $n "*) fp="${fp:-volcado del CONFIG con un nombre repetido}"; continue ;; esac
        vistos="$vistos$n "
        if ! printf -v "$n" '%s' "$v" || [ "${!n-}" != "$v" ]; then fp="${fp:-volcado del CONFIG: asignacion fallida de $n}"; unset "$n"; fi
      elif [[ $linea =~ $re_p ]]; then
        n="${BASH_REMATCH[1]}"
        if vr__prohibida "$n"; then VR_PROHIBIDAS_CONFIG="$VR_PROHIBIDAS_CONFIG $n"; else fp="${fp:-volcado del CONFIG con un nombre prohibido no valido}"; fi
      elif [[ $linea =~ $re_x ]]; then fp="${fp:-el CONFIG fija un valor de varias lineas}"
      elif [[ $linea =~ $re_r ]]; then
        if [ -n "$rcc" ]; then fp="${fp:-volcado del CONFIG con el rc de carga repetido}"; else rcc="${BASH_REMATCH[1]}"; fi
      elif [ "$linea" = ENUM_FALLIDA ]; then fp="${fp:-enumeracion posterior al CONFIG no verificable}"
      elif [ "$linea" = FIN ]; then [ $fin = 0 ] || fp="${fp:-volcado del CONFIG con FIN repetido}"; fin=1
      else fp="${fp:-volcado del CONFIG con una linea no reconocida}"
      fi
    done <<< "$datos"
  fi
  [ $fin = 1 ] || fp="${fp:-volcado del CONFIG incompleto (sin FIN)}"
  case $rcc in
    "") fp="${fp:-volcado del CONFIG sin el rc de la carga}" ;;
    0) ;;
    *) fc="fallo de carga del CONFIG (rc $rcc)" ;;
  esac
  for n in $(vr__obligatorias_config); do [[ -v $n ]] || falta="$falta $n"; done
  [ -z "$falta" ] || fp="${fp:-el CONFIG no fija variables obligatorias:$falta}"
  VR_CONFIG_FALLO="${fc:-$fp}"
  VR_PROHIBIDAS_CONFIG="${VR_PROHIBIDAS_CONFIG# }"
  readonly VR_PROHIBIDAS_CONFIG VR_CONFIG_FALLO
  [ -n "${E:-}" ]
}

# vr_guarda_entorno G -> AJ-CU-01/02/03 (v0.4.3). Se llama justo despues de vr_retirar_residuos y ANTES de cualquier efecto. Rechaza si
#   vr_entorno_previo anoto prohibidas heredadas o si ahora hay alguna exportada (la del CONFIG). Una variable prohibida, aunque este
#   vacia -> STOP_ENV_CONTAMINADO; si la comprobacion falla -> STOP_ENV_COMPROBACION_FALLIDA; en los dos casos rc 3 (NO-PASS, sin 99z)
#   y nunca se continua. Evidencia $G.lanzamiento.txt (fuera de $G): instrumento, intento, resultado, SOLO NOMBRES y rc. Nunca valores
#   (ni en la evidencia, ni en la salida; sin trazas de shell).
vr_guarda_entorno() {
  local out="$1.lanzamiento.txt" intento herr n det="" r=0 res rc texto lista mot=""
  [ "${VR_ENTORNO_TOMADO:-}" = 1 ] || { r=1; mot="enumeracion del entorno heredado no verificable o no realizada"; }
  [ -z "${VR_CONFIG_FALLO:-}" ] || { r=1; mot="${mot:+$mot; }$VR_CONFIG_FALLO"; }
  intento="$(date -u +%Y%m%dT%H%M%SZ)_$$" || r=1
  herr="$(sha256sum "${PLANTILLA:-/sin_plantilla}" "${BASH_SOURCE[0]}" "${VR:-/sin_comprobador}")" || r=1
  [ $r -eq 0 ] || [ -n "$mot" ] || mot="identificador del intento o identidad del instrumento no calculables"
  det="${VR_PROHIBIDAS_HEREDADAS:-}${VR_PROHIBIDAS_CONFIG:+ $VR_PROHIBIDAS_CONFIG}"
  lista="$(vr__enumerar)" || { r=1; mot="${mot:+$mot; }enumeracion del entorno del instrumento no verificable"; }
  for n in $lista; do
    vr__prohibida "$n" && det="$det $n"
  done
  det="${det# }"
  if [ $r -ne 0 ]; then res=STOP_ENV_COMPROBACION_FALLIDA; rc=3
  elif [ -n "$det" ]; then res=STOP_ENV_CONTAMINADO; rc=3; mot="variables prohibidas en el entorno heredado o exportadas por el CONFIG"
  else res=ENTORNO_LIMPIO; rc=0; mot="ninguno"; fi
  texto="GUARDA DEL ENTORNO DE LANZAMIENTO (D2 v4.3.3; AJ-CU-01..03, AJ-P1F-01..03, AJ-P1G-01..04, 09s-1)
intento: ${intento:-desconocido}
instrumento (sha256sum de plantilla, lib y comprobador):
${herr:-desconocido}
resultado: $res
variables prohibidas detectadas (solo nombres): ${det:-ninguna}
heredadas (decision previa al CONFIG): ${VR_PROHIBIDAS_HEREDADAS:-ninguna} · exportadas por el CONFIG (proceso hijo): ${VR_PROHIBIDAS_CONFIG:-ninguna}
motivo: $mot
rc: $rc
politica: entorno inicial cerrado; prohibidas GAPTO_*, PG*, DATABASE_URL, PYTHONPATH, PYTHONHOME, PYTEST_ADDOPTS, PYTEST_PLUGINS, BASH_ENV, ENV, SHELLOPTS, BASHOPTS (sin distinguir mayusculas; vacias incluidas) y toda funcion heredada (BASH_FUNC_*; lista blanca vacia)"
  # una orden simple: si la redireccion falla, su rc es != 0 (la evidencia es parte de la comprobacion)
  printf '%s\n' "$texto" > "$out" || { res=STOP_ENV_COMPROBACION_FALLIDA; rc=3; }
  case $res in
    ENTORNO_LIMPIO) echo "GUARDA DEL ENTORNO: ENTORNO_LIMPIO (intento ${intento:-desconocido})" ;;
    STOP_ENV_CONTAMINADO) echo "STOP_ENV_CONTAMINADO: variables prohibidas en el entorno de lanzamiento (solo nombres): $det; NO-PASS, rc $rc" ;;
    *) echo "STOP_ENV_COMPROBACION_FALLIDA: la comprobacion del entorno de lanzamiento no se pudo completar; NO-PASS, rc $rc" ;;
  esac
  return $rc
}

# vr_copiar_alcance -> AJ-P1D-02: copia a $G el fichero de fases, el de reservas y el de alcance (rc de CADA copia comprobado),
#   apunta FASES, RESERVAS y AUTORIZADO a las copias (solo lectura) y verifica las COPIAS contra VR_AUTORIZADO_SHA, que fijo el
#   MANDATO antes de copiar (comprobar-alcance: SHA del alcance, SHA de fases y reservas segun el alcance, candidato). rc != 0 -> STOP.
vr_copiar_alcance() {
  local r=0
  cp "$RESERVAS" "$G/00_reservas.json" || r=1
  cp "$FASES" "$G/00_fases.json" || r=1
  cp "$AUTORIZADO" "$G/00_autorizado.json" || r=1
  [ $r -eq 0 ] || { echo "STOP: copia del alcance autorizado fallida (rc de cp)"; return 1; }
  FASES="$G/00_fases.json"; RESERVAS="$G/00_reservas.json"; AUTORIZADO="$G/00_autorizado.json"
  chmod a-w "$FASES" "$RESERVAS" "$AUTORIZADO"
  python -I "$(_vr_w "$VR")" comprobar-alcance --autorizado "$(_vr_w "$AUTORIZADO")" --autorizado-sha "${VR_AUTORIZADO_SHA:-}" \
    --fases "$(_vr_w "$FASES")" --reservas "$(_vr_w "$RESERVAS")" --candidato "${HEAD_ESP:-}" --etapa copias
}

# vr_resultado_final NOMBRE RC_CIERRE RC_PARADA RC_SELLADO -> AJ-P1C-02: escribe $(dirname $G)/99z_resultado_final.txt, FUERA
#   de la carpeta sellada y UNICO resultado vinculante; recalcula la verificacion del manifest; devuelve el rc definitivo.
#   AJ-P1D-03/04: el 99z vincula run_id, candidato, identidad del instrumento, rc, manifest y parada; escritura atomica sin sobrescribir.
vr_resultado_final() {
  python -I "$(_vr_w "$VR")" resultado-final --g "$(_vr_w "$G")" --nombre "$1" --run-id "${RUN_ID:-}" --rc-cierre "$2" \
    --rc-parada "$3" --parada "$(_vr_w "$G.parada.txt")" --rc-sellado "$4" --salida "$(_vr_w "$(dirname "$G")/99z_resultado_final.txt")" \
    --candidato "${HEAD_ESP:-}" --herramientas "${VR_HERR:-}"
}

# vr_verificar_resultado_final NOMBRE -> AJ-P1D-03 (consumidor): el 99z es de ESTA ejecucion (run_id, candidato, instrumento, manifest
#   y parada) y su resultado; rc 0 solo si es un PASS valido de esta ejecucion; 4 si es un NO-PASS valido; 1 si no es valido.
vr_verificar_resultado_final() {
  python -I "$(_vr_w "$VR")" verificar-resultado-final --resultado "$(_vr_w "$(dirname "$G")/99z_resultado_final.txt")" --g "$(_vr_w "$G")" \
    --nombre "$1" --run-id "${RUN_ID:-}" --candidato "${HEAD_ESP:-}" --herramientas "${VR_HERR:-}"
}

# vr_rc_final NOMBRE RC_RESULTADO -> AJ-P1D-03: rc de salida de la plantilla. 0 solo si resultado-final dio 0 Y el consumidor valida un
#   PASS de ESTA ejecucion; si el resultado no fue 0, su rc; si el consumidor no lo valida, 4 (NO-PASS).
vr_rc_final() {
  local rv
  vr_verificar_resultado_final "$1"; rv=$?
  if [ "$2" -eq 0 ] && [ $rv -eq 0 ]; then return 0; fi
  [ "$2" -ne 0 ] && return "$2"
  return 4
}
