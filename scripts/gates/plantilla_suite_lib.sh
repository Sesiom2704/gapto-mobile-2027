# shellcheck shell=bash
# ============================================================
# GAPTO MOBILE 2027
# Fichero: plantilla_suite_lib.sh
# Ruta: scripts/gates/plantilla_suite_lib.sh
# Descripcion: Funciones comunes de la plantilla corregida de los scripts de suite/gate local (F06-00 06a §1;
#   R-N4-01). Se carga con `source` desde el script de suite. Sustituye el patron defectuoso
#     run_clean_room.py --head H > 02_replay.log ; grep -q "RESULTADO: OK" 02_replay.log
#   que ignoraba el rc y el VEREDICTO del runner. Procedimiento del runner en DOS FASES sobre la MISMA base:
#     vr_fase1   replay con --head/--commit/--manifiesto (PENDIENTE_SUITE exigido por veredicto_replay.py fase1);
#     (la suite tests/database corre sobre ESA base, no sobre un clon)
#     vr_fase2   --completar-manifiesto + --junit sobre esa base (PASS_<alcance>_F03_<primera>_<head> exigido por
#                veredicto_replay.py fase2; las huellas D-111 se releen y se comparan con la fase 1 en el runner);
#     vr_exige_fase1 / vr_exige_fase2  solo la comprobacion (sin lanzar el runner): rc, log y manifest;
#     vr_reserva fichero_de_fallos patron  rc 0 si TODOS los fallos de la fase casan con la reserva identificada;
#     vr_cierre  linea final y rc: sin VEREDICTO conforme -> «SUITE <n> NO-PASS» rc 5; fases con fallos fuera de
#                reserva -> «SUITE <n> NO-PASS» rc 4; solo reservas -> «SUITE <n> PASS CON RESERVAS IDENTIFICADAS
#                (no excluidas)» rc 0; sin fallos -> «SUITE <n> PASS» rc 0.
#   Variables que debe fijar el script: G (carpeta de resultados), WT (worktree del commit), VR (ruta de
#   veredicto_replay.py), HEAD_MIG (p. ej. 0356), HEAD_ESP (commit), y la funcion anota.
# Version: 0.1.0 (F06 06-12 D2, mandato a2dc7e75…, decision 06a §1)
# ============================================================

# _vr_w RUTA -> ruta en forma Windows (C:/...) para python.exe, venga en forma /c/... o C:\...
_vr_w() { cygpath -m "$1"; }

# vr_exige_fase1 LOG RC MANIFIESTO -> rc del comprobador; deja la salida en $G/02_veredicto_fase1.txt
vr_exige_fase1() {
  python -I "$(_vr_w "$VR")" fase1 --log "$(_vr_w "$1")" --rc "$2" --manifiesto "$(_vr_w "$3")" --head "$HEAD_MIG" --commit "$HEAD_ESP" \
    > "$G/02_veredicto_fase1.txt" 2>&1
}

# vr_exige_fase2 LOG RC MANIFIESTO JUNIT -> rc del comprobador; deja la salida en $G/04c_veredicto.txt
vr_exige_fase2() {
  python -I "$(_vr_w "$VR")" fase2 --log "$(_vr_w "$1")" --rc "$2" --manifiesto "$(_vr_w "$3")" --junit "$(_vr_w "$4")" --head "$HEAD_MIG" \
    --commit "$HEAD_ESP" --alcance "${VR_ALCANCE:-INSTANCE_BOOTSTRAP}" --primera "${VR_PRIMERA:-0001}" \
    > "$G/04c_veredicto.txt" 2>&1
}

# vr_fase1 URL_BASE -> lanza el runner (fase 1) y exige PENDIENTE_SUITE; rc 0 solo si conforme
vr_fase1() {
  local rc
  ( cd "$WT" && env -u PGPASSWORD -u PGPASSFILE -u GAPTO_NEON_TEST_URL GAPTO_CLEANROOM_URL="$1" \
      PYTHONIOENCODING=utf-8 PYTHONDONTWRITEBYTECODE=1 python -I scripts/postgres/run_clean_room.py \
      --head "$HEAD_MIG" --commit "$HEAD_ESP" --manifiesto "$(_vr_w "$G/02_manifest.json")" \
      > "$G/02_replay.log" 2>&1 ); rc=$?
  echo "$rc" > "$G/02_replay.rc"
  vr_exige_fase1 "$G/02_replay.log" "$rc" "$G/02_manifest.json"
}

# vr_fase2 URL_BASE JUNIT -> completa el manifest con el JUnit de tests/database sobre la MISMA base
vr_fase2() {
  local rc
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

# vr_reserva FALLOS PATRON -> rc 0 si el fichero tiene al menos un fallo y TODOS casan con PATRON (ERE)
vr_reserva() {
  [ -s "$1" ] || return 1
  [ "$(tr -d '\r' < "$1" | grep -cvE "$2")" = "0" ]
}

# vr_cierre NOMBRE -> escribe la linea final en el resumen y devuelve el rc de la suite
vr_cierre() {
  local n="$1" fuera="" f
  if [ ! -s "$G/veredicto_replay_conforme.txt" ] || ! grep -q '^VEREDICTO CONFORME (fase2): PASS_' "$G/veredicto_replay_conforme.txt"; then
    anota "SUITE $n NO-PASS: VEREDICTO del replay no conforme o ausente (ver 02_veredicto_fase1.txt y 04c_veredicto.txt)"
    return 5
  fi
  if [ -s "$G/fases_con_fallos.txt" ]; then
    for f in $(tr -d '\r' < "$G/fases_con_fallos.txt" | sort -u); do
      tr -d '\r' < "$G/reservas_identificadas.txt" 2>/dev/null | grep -qx "$f" || fuera="$fuera $f"
    done
    if [ -n "$fuera" ]; then
      anota "SUITE $n NO-PASS: fases con fallos fuera de reserva:$fuera"
      return 4
    fi
    anota "SUITE $n PASS CON RESERVAS IDENTIFICADAS (no excluidas): $(tr -d '\r' < "$G/reservas_identificadas.txt" | sort -u | paste -sd' ') · $(cat "$G/veredicto_replay_conforme.txt")"
    return 0
  fi
  anota "SUITE $n PASS · $(cat "$G/veredicto_replay_conforme.txt")"
  return 0
}
