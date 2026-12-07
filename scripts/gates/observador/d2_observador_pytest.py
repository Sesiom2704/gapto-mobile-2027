# ============================================================
# GAPTO MOBILE 2027
# Fichero: d2_observador_pytest.py
# Ruta: scripts/gates/observador/d2_observador_pytest.py
# Descripcion: Plugin de pytest del INSTRUMENTO D2 v4 (no del producto; dictamen P1b AJ-P1B-01 y AJ-P1B-07). Lo
#   carga la plantilla de suite con «-p d2_observador_pytest» y PYTHONPATH apuntando a esta carpeta: no toca el
#   codigo de producto ni el conftest del repo. Si GAPTO_D2_OBSERVACION esta definida, al configurar pytest escribe
#   en esa ruta un JSON con el ENTORNO EFECTIVO OBSERVADO DENTRO DEL PROCESO de pytest de la fase:
#   - variables_vinculantes: valor de las variables de activacion de baterias (GAPTO_*_CONCURRENCIA y
#     GAPTO_M2_SONDA), solo si el valor es corto y alfanumerico (nunca URL, token ni contrasena);
#   - nombres_presentes: solo los NOMBRES de las variables GAPTO_* y PG* presentes (sin valores);
#   - destinos_url_sin_credenciales: host:puerto/base de las URL de base de datos (se descarta todo lo anterior a
#     la ultima «@» y la consulta);
#   - run_id y fase (GAPTO_D2_RUN_ID, GAPTO_D2_FASE) para que el sello no pueda reutilizarse en otra fase.
#   La conexion de los TESTS no se observa: queda como PROCEDIMIENTO (ver el diseno de AJ-P1B-07 en el handoff).
# Version: 0.1.0 (F06 07-12, mandato e7b6bb90…, decision 07h: D2 v4)
# ============================================================
from __future__ import annotations

import datetime
import json
import os
import re

VINCULANTE = re.compile(r"^GAPTO_[A-Z0-9_]*_CONCURRENCIA$|^GAPTO_M2_SONDA$")
VALOR_SEGURO = re.compile(r"^[A-Za-z0-9_.-]{0,16}$")
URLS = ("GAPTO_TEST_DATABASE_URL", "GAPTO_CONCURRENCY_URL", "GAPTO_CLEANROOM_URL")


def _destino(url: str) -> str:
    return url.rsplit("@", 1)[-1].split("?", 1)[0]


def observacion(entorno: dict | None = None) -> dict:
    env = dict(os.environ if entorno is None else entorno)
    nombres = sorted(k for k in env if k.startswith(("GAPTO_", "PG")))
    return {
        "version": 1,
        "origen": "OBSERVADA: os.environ del proceso de pytest de la fase (plugin -p d2_observador_pytest)",
        "run_id": env.get("GAPTO_D2_RUN_ID"),
        "fase": env.get("GAPTO_D2_FASE"),
        "pid": os.getpid(),
        "variables_vinculantes": {k: env[k] for k in nombres if VINCULANTE.match(k) and VALOR_SEGURO.match(env[k])},
        "nombres_presentes": nombres,
        "destinos_url_sin_credenciales": {k: _destino(env[k]) for k in URLS if env.get(k)},
        "conexion_de_los_tests": "PROCEDIMIENTO (no observada: la sesion de los tests no se instrumenta)",
        "utc": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }


def pytest_configure(config):
    salida = os.environ.get("GAPTO_D2_OBSERVACION")
    if not salida or hasattr(config, "workerinput"):
        return
    with open(salida, "w", encoding="utf-8", newline="\n") as h:
        h.write(json.dumps(observacion(), indent=1, ensure_ascii=False, sort_keys=True) + "\n")
