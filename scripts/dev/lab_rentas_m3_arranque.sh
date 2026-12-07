#!/usr/bin/env bash
# ============================================================
# GAPTO MOBILE 2027
# Fichero: lab_rentas_m3_arranque.sh
# Ruta: scripts/dev/lab_rentas_m3_arranque.sh
# Descripcion: Lanzador del LABORATORIO de rentas de F06-04a M3 (mandato 0e9c3045…, contrato v0.4 cc3e8185…). Levanta
#   en PRIMER PLANO (Ctrl+C lo para) `uvicorn app.api.app:create_app_desde_entorno --factory` sobre la base LOCAL del
#   laboratorio (`scripts/dev/lab_rentas_m3.py`), con GAPTO_ENV=development, GAPTO_RENTAS_04A=1 (flag SOLO aqui),
#   GAPTO_DEV_DB_ALLOWLIST=<base>, el owner del JSON de la semilla, GAPTO_LOG_DIR fuera del repo y CORS para el web.
#   El GAPTO_DEV_TOKEN se genera aleatorio en cada arranque (48 hex, >= LONGITUD_MINIMA_TOKEN) y NUNCA se imprime: se
#   escribe en un fichero fuera del repo (por defecto %LOCALAPPDATA%\gapto-lab-m3\codigo_conexion.txt) para que Moises
#   lo copie en «Conectar con tu PC» del iPhone o del web; se borra al salir.
#   No toca ENV-DEV (C:\DEV\gapto-envdev, 5434/8027) ni el mobile/.env del repositorio principal.
#   Uso:  scripts/dev/lab_rentas_m3_arranque.sh <json_de_la_semilla> [HOST] [PUERTO]
#         HOST por defecto 127.0.0.1; para el iPhone, la IP LAN del PC (p. ej. 192.168.1.40). PUERTO por defecto 8037.
#   iPhone (en otra ventana, desde C:\DEV\wt_m3_impl\mobile; no se ejecuta desde aqui):
#         EXPO_PUBLIC_GAPTO_API_URL=http://<IP_LAN>:8037 npx expo start --lan
#     (o crear mobile/.env de ESTE worktree con esa linea; no se versiona). En el iPhone, Expo Go -> el QR -> «Conectar
#     con tu PC» -> pegar el codigo del fichero de arriba.
# Version: 0.1.0 (F06-04a M3 F3, mandato 0e9c3045…, contrato v0.4 cc3e8185…)
# ============================================================
set -euo pipefail

JSON="${1:?Uso: lab_rentas_m3_arranque.sh <json_de_la_semilla> [HOST] [PUERTO]}"
HOST="${2:-127.0.0.1}"
PUERTO="${3:-8037}"
RAIZ="$(cd "$(dirname "$0")/../.." && pwd)"

if [ "$PUERTO" = "8027" ] || [ "$PUERTO" = "5434" ]; then echo "FALLO: puerto reservado a ENV-DEV" >&2; exit 2; fi

leer() { python -c "import json,sys; print(json.load(open(sys.argv[1], encoding='utf-8'))[sys.argv[2]])" "$JSON" "$1"; }
BASE="$(leer base)"
DSN="$(leer dsn_sin_secreto)"
OWNER="$(leer owner_user_id)"
case "$BASE" in gapto2027_lab_m3*) ;; *) echo "FALLO: base que no es de laboratorio: $BASE" >&2; exit 2 ;; esac
case "$DSN" in *@127.0.0.1:*|*@localhost:*) ;; *) echo "FALLO: solo PostgreSQL LOCAL" >&2; exit 2 ;; esac

DIR_LAB="${LOCALAPPDATA:-$HOME/.local/share}/gapto-lab-m3"
mkdir -p "$DIR_LAB/logs"
CODIGO="$DIR_LAB/codigo_conexion.txt"
TOKEN="$(python -c 'import secrets; print(secrets.token_hex(24))')"
( umask 077; printf '%s' "$TOKEN" > "$CODIGO" )
PID=""
parar() { if [ -n "$PID" ]; then kill "$PID" 2>/dev/null || true; wait "$PID" 2>/dev/null || true; fi; rm -f "$CODIGO"; }
trap parar EXIT
trap 'exit 130' INT TERM

export GAPTO_ENV=development
export GAPTO_DATABASE_URL="$DSN"
export GAPTO_DEV_OWNER_USER_ID="$OWNER"
export GAPTO_DEV_TOKEN="$TOKEN"
export GAPTO_DEV_DB_ALLOWLIST="$BASE"
export GAPTO_RENTAS_04A=1
export GAPTO_LOG_DIR="$DIR_LAB/logs"
export GAPTO_DEV_CORS_ORIGINS="${GAPTO_DEV_CORS_ORIGINS:-http://127.0.0.1:5471,http://localhost:8081,http://$HOST:8081}"
unset TOKEN

echo "Laboratorio M3: base $BASE, API http://$HOST:$PUERTO (flag de rentas ENCENDIDO solo aqui)."
echo "Codigo de conexion en: $CODIGO (no se imprime; se borra al parar)."
cd "$RAIZ/backend"
python -m uvicorn app.api.app:create_app_desde_entorno --factory --host "$HOST" --port "$PUERTO" &
PID=$!
wait "$PID"
