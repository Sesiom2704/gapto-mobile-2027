#!/usr/bin/env python3
# ============================================================
# GAPTO MOBILE 2027
# Fichero: lab_dsn_url.py
# Ruta: scripts/dev/lab_dsn_url.py
# Descripcion: Conversion del DSN de la semilla del laboratorio (`dsn_sin_secreto` del JSON de lab_rentas_m3.py) a la URL
#   LOCAL que usa el backend del laboratorio (ACTA_PRUEBA_IPHONE_DES-M3-05_20261210: la semilla 0.4.0 lo escribe como
#   clave=valor y el lanzador solo aceptaba URL). Acepta las dos formas y FALLA CERRADO (rc 2, sin imprimir el DSN) si:
#   el host o el hostaddr no son loopback (127.0.0.1 / localhost / ::1), hay varios hosts, falta el puerto o el dbname,
#   trae contrasena, `service`, `passfile` u otras claves, o no es una URL postgresql:// local. No se conecta a nada.
#   Salida (stdout): postgresql://<user>@127.0.0.1:<port>/<dbname>
#   Uso: python scripts/dev/lab_dsn_url.py "<dsn>"
# Version: 0.1.0 (F06 cola 10l · arnes del laboratorio del iPhone, N2)
# Version: 0.1.1 (F06 prueba iPhone 13-12, decision 13b-1 · solo laboratorio): admite `passfile` UNICAMENTE si apunta al
#   dispositivo nulo (nul / /dev/null), que es como lab_rentas_m3.py (AJ-CU3-08, 8c7762f) neutraliza PGPASSFILE en
#   `dsn_sin_secreto`; se descarta y no pasa a la URL. Cualquier otro passfile sigue rechazado.
# ============================================================
from __future__ import annotations

import re
import sys
from urllib.parse import unquote, urlsplit

LOOPBACK = {"127.0.0.1", "localhost", "::1"}
CLAVES = {"host", "hostaddr", "port", "user", "dbname"}
PASSFILE_NULO = {"nul", "NUL", "/dev/null"}   # AJ-CU3-08: passfile neutralizado por la semilla (no aporta contrasena)
_IDENT = re.compile(r"^[A-Za-z0-9_\-]+$")


class DsnNoLocal(ValueError):
    pass


def _clave_valor(dsn: str) -> dict[str, str]:
    partes: dict[str, str] = {}
    for trozo in dsn.split():
        if "=" not in trozo:
            raise DsnNoLocal("formato clave=valor invalido")
        k, v = trozo.split("=", 1)
        if k in partes:
            raise DsnNoLocal(f"clave repetida: {k}")
        partes[k] = v.strip("'")
    if partes.get("passfile") in PASSFILE_NULO:
        del partes["passfile"]
    extra = set(partes) - CLAVES
    if extra:
        raise DsnNoLocal(f"claves no admitidas: {sorted(extra)}")
    return partes


def a_url_local(dsn: str) -> str:
    dsn = dsn.strip()
    if dsn.startswith(("postgresql://", "postgres://")):
        u = urlsplit(dsn)
        if u.password is not None or u.query or u.fragment:
            raise DsnNoLocal("la URL trae contrasena o parametros")
        if "," in (u.netloc or ""):
            raise DsnNoLocal("varios hosts")
        partes = {"host": u.hostname or "", "port": str(u.port or ""), "user": unquote(u.username or ""),
                  "dbname": u.path.lstrip("/")}
    else:
        partes = _clave_valor(dsn)
    host, hostaddr = partes.get("host", ""), partes.get("hostaddr")
    if "," in host or (hostaddr and "," in hostaddr):
        raise DsnNoLocal("varios hosts")
    if host not in LOOPBACK or (hostaddr is not None and hostaddr not in LOOPBACK):
        raise DsnNoLocal("solo PostgreSQL LOCAL")
    port, user, db = partes.get("port", ""), partes.get("user", ""), partes.get("dbname", "")
    if not port.isdigit():
        raise DsnNoLocal("puerto explicito obligatorio")
    if not db or not _IDENT.match(db) or not user or not _IDENT.match(user):
        raise DsnNoLocal("usuario y base obligatorios")
    return f"postgresql://{user}@127.0.0.1:{int(port)}/{db}"


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print("Uso: lab_dsn_url.py <dsn>", file=sys.stderr)
        return 2
    try:
        print(a_url_local(argv[1]))
    except DsnNoLocal as exc:
        print(f"FALLO: {exc}", file=sys.stderr)                # nunca se imprime el DSN
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
