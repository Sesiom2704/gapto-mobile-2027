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
#   Uso:  scripts/dev/lab_rentas_m3_arranque.sh <json_de_la_semilla> [HOST] [PUERTO] [--mostrar-codigo]
#         HOST por defecto 127.0.0.1; para el iPhone, la IP LAN del PC (p. ej. 192.168.1.40). PUERTO por defecto 8037.
#         --mostrar-codigo (SOLO laboratorio sintetico): imprime el codigo en esta ventana; sin el, no se imprime.
#   iPhone (en otra ventana, desde C:\DEV\wt_m3_impl\mobile; no se ejecuta desde aqui):
#         EXPO_PUBLIC_GAPTO_API_URL=http://<IP_LAN>:8037 npx expo start --lan
#     (o crear mobile/.env de ESTE worktree con esa linea; no se versiona). En el iPhone, Expo Go -> el QR -> «Conectar
#     con tu PC» -> pegar el codigo del fichero de arriba.
# Version: 0.1.0 (F06-04a M3 F3, mandato 0e9c3045…, contrato v0.4 cc3e8185…)
# Version: 0.2.0 (F06 cola 10l · arnes del laboratorio del iPhone, N2; ACTA_PRUEBA_IPHONE_DES-M3-05_20261210):
#   - el DSN de la semilla se acepta como URL o como clave=valor (la semilla 0.4.0 lo escribe asi) y se convierte con
#     scripts/dev/lab_dsn_url.py, que falla cerrado si no es loopback, trae contrasena, varios hosts u otras claves;
#   - el codigo de conexion solo se imprime con el flag de laboratorio --mostrar-codigo (v1.3 de la orquestacion lo
#     imprimia siempre); sin el flag sigue solo en el fichero, que se borra al parar;
#   - la IP la elige quien lanza (HOST): este lanzador no autodetecta ninguna (la de 172.18.* era de un adaptador
#     virtual). PostgreSQL no se arranca ni se para aqui: va en su propia ventana (arrancar_prueba_iphone.ps1).
# Version: 0.2.1 (F06 prueba iPhone 13-12, decision 13b-1 · solo laboratorio): en Windows Python imprime CRLF y el `tr`
#   de la 0.2.0 llevaba un salto de linea LITERAL (solo quitaba LF): el CR quedaba en el DSN (base inexistente) y en el
#   codigo. Ahora tr -d de CR y LF en el DSN y en el codigo, y `leer` quita el CR.
# ============================================================
set -euo pipefail

MOSTRAR=0
ARGS=()
for a in "$@"; do
  if [ "$a" = "--mostrar-codigo" ]; then MOSTRAR=1; else ARGS+=("$a"); fi
done
JSON="${ARGS[0]:?Uso: lab_rentas_m3_arranque.sh <json_de_la_semilla> [HOST] [PUERTO] [--mostrar-codigo]}"
HOST="${ARGS[1]:-127.0.0.1}"
PUERTO="${ARGS[2]:-8037}"
RAIZ="$(cd "$(dirname "$0")/../.." && pwd)"

if [ "$PUERTO" = "8027" ] || [ "$PUERTO" = "5434" ]; then echo "FALLO: puerto reservado a ENV-DEV" >&2; exit 2; fi

leer() { python -c "import json,sys; print(json.load(open(sys.argv[1], encoding='utf-8'))[sys.argv[2]])" "$JSON" "$1" | tr -d '\r'; }
BASE="$(leer base)"
DSN_SEMILLA="$(leer dsn_sin_secreto)"
OWNER="$(leer owner_user_id)"
case "$BASE" in gapto2027_lab_m3*) ;; *) echo "FALLO: base que no es de laboratorio: $BASE" >&2; exit 2 ;; esac
# URL o clave=valor -> URL loopback; cualquier otra cosa falla cerrado sin imprimir el DSN.
DSN="$(python "$RAIZ/scripts/dev/lab_dsn_url.py" "$DSN_SEMILLA" | tr -d '\r\n')" || { echo "FALLO: DSN de la semilla no local" >&2; exit 2; }
unset DSN_SEMILLA
case "$DSN" in postgresql://*@127.0.0.1:*) ;; *) echo "FALLO: solo PostgreSQL LOCAL" >&2; exit 2 ;; esac

DIR_LAB="${LOCALAPPDATA:-$HOME/.local/share}/gapto-lab-m3"
mkdir -p "$DIR_LAB/logs"
CODIGO="$DIR_LAB/codigo_conexion.txt"
TOKEN="$(python -c 'import secrets; print(secrets.token_hex(24))' | tr -d '\r\n')"
if [ "${#TOKEN}" -lt 48 ]; then echo "FALLO: no se ha podido generar el codigo" >&2; exit 2; fi
( umask 077; printf '%s' "$TOKEN" > "$CODIGO" )
if [ "$MOSTRAR" = "1" ]; then                       # solo laboratorio sintetico, a peticion (--mostrar-codigo)
  echo "==================================================="
  echo "  CODIGO PARA «Conectar con tu PC»:  $TOKEN"
  echo "==================================================="
fi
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
if [ "$MOSTRAR" = "1" ]; then echo "Codigo de conexion tambien en: $CODIGO (se borra al parar)."
else echo "Codigo de conexion en: $CODIGO (no se imprime; se borra al parar)."; fi
cd "$RAIZ/backend"
python -m uvicorn app.api.app:create_app_desde_entorno --factory --host "$HOST" --port "$PUERTO" &
PID=$!
wait "$PID"
