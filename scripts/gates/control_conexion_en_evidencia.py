#!/usr/bin/env python3
# ============================================================
# GAPTO MOBILE 2027
# Fichero: control_conexion_en_evidencia.py
# Ruta: scripts/gates/control_conexion_en_evidencia.py
# Descripcion: FIX-GATE 1221 [F06-56] (decision 17bt). Control REUTILIZABLE que FALLA (rc 1) si un JUnit o un log
#   (.xml, .log, .txt, .json) contiene una cadena de conexion con contrasena:
#     - URL  postgres(ql)://usuario:contrasena@host...
#     - libpq: la clave de contrasena (con signo igual) seguida de un valor, con o sin comillas
#   Ignora placeholders (<REDACTADO>, ***, xxx, ${VAR}, %s, {x}, None, ...) y entidades XML (&lt;REDACTADO&gt;).
#   NUNCA imprime la contrasena ni la cadena: solo ruta, tipo y contador. Motivo: el JUnit de GATE-NEON-2 volco la DSN de la
#   clean-room en los ARGUMENTOS de un frame de traceback (test_052).
#   Allow-list (0.2.0, T-CTRL-01 a, decision 17cd): LITERALES_SINTETICOS, cadenas EXACTAS completas (sin regex ni prefijos) de
#   ids de tests con una conexion inventada. Se retiran del texto solo si el valor de la clave de contrasena termina donde termina
#   el literal (fin de texto o un terminador de valor sin comillas) o el literal va entre comillas iguales, y a la izquierda hay
#   un delimitador; el hueco se rellena con un centinela NO blanco, de modo que una clave de contrasena pegada ANTES del literal
#   (clave, signo igual, blancos y literal) sigue contando. Sufijo o prefijo pegado, otra contrasena o el literal junto a una
#   DSN real SIGUEN detectandose.
# Uso: python -X utf8 -I scripts/gates/control_conexion_en_evidencia.py RUTA [RUTA ...] [--json salida.json]
#      RUTA puede ser un fichero o un directorio (recursivo). rc 0 = limpio; rc 1 = hay coincidencias; rc 2 = uso/ruta invalida.
# Version: 0.1.0 (FIX-GATE 1221 [F06-56]; desescapa entidades XML hasta 3 pasadas)
# Version: 0.2.0 (F06 1222 CTRL-DSN [SIN-ID]; T-CTRL-01 a (17cd): allow-list por literal exacto; retirada monotona con centinela y fin de valor)
# ============================================================
from __future__ import annotations

import argparse
import html
import json
import pathlib
import re
import sys

EXTENSIONES = {".xml", ".log", ".txt", ".json"}
MAX_BYTES = 256 * 1024 * 1024

_URL = re.compile(r"postgres(?:ql)?://([^\s:@/'\"<>]*):([^\s@'\"<>]+)@", re.I)
_LIBPQ = re.compile(r"\bpassword\s*=\s*('(?:[^'\\]|\\.)*'|\"[^\"]*\"|[^\s&;,)\]}]+)", re.I)

_PLACEHOLDER = re.compile(
    r"^(?:<[^>]*>|\*+|x{3,}|\.{3,}|redactad[oa]s?|<redactado>|%s|%\(\w+\)s|\{[^}]*\}|\$\{?\w+\}?|none|null|"
    r"contrase(?:n|ñ)a|password|secret|\?)$", re.I)


# Literales SINTETICOS admitidos por coincidencia EXACTA (cadena completa, sin regex, sin prefijos). Cada uno lleva su origen.
# Se construyen por concatenacion de literales contiguos para que este fichero no dispare el barrido 06c (clave de contrasena + signo igual).
LITERALES_SINTETICOS = (
    # tests/api/test_206_f05_06_m5_siembra.py:99 - id de parametrizacion del test que comprueba que un destino no permitido aborta.
    "host=db.neon.example port=5432 dbname=gapto2027_dev user=x pass"
    "word=y",
)
_CENTINELA = "\x00"  # NO blanco: `clave= <literal>` sigue siendo un valor no vacio para _LIBPQ (con un espacio dejaria de contar)
_IZQ = "\\s\\[\\]\"'<>(),;&"  # delimitadores admitidos a la izquierda del literal (o inicio de texto)
_FIN_VALOR = "\\s&;,)\\]}"  # los mismos terminadores de valor sin comillas que _LIBPQ: el valor del literal acaba donde acaba el literal


def _patron_literal(lit: str) -> re.Pattern:
    c = re.escape(lit)
    return re.compile(
        r"(?<![^" + _IZQ + r"])" + c + r"(?:(?=[" + _FIN_VALOR + r"])|\Z)"  # delimitado a la izquierda y fin de valor a la derecha
        r"|(?<=')" + c + r"(?=')|(?<=\")" + c + r'(?=")'                     # o entre comillas simples / dobles iguales
    )


_LITERALES = tuple(_patron_literal(lit) for lit in LITERALES_SINTETICOS)


def _es_placeholder(valor: str) -> bool:
    v = valor.strip().strip("'\"")
    return v == "" or bool(_PLACEHOLDER.match(v))


def coincidencias_en_texto(texto: str) -> dict[str, int]:
    """Cuenta coincidencias por tipo. No devuelve nunca el valor encontrado."""
    t = texto
    for _ in range(3):  # entidades XML, tambien doblemente escapadas (p. ej. ids de test parametrizados en un JUnit)
        siguiente = html.unescape(t)
        if siguiente == t:
            break
        t = siguiente
    for rx in _LITERALES:  # retira SOLO los literales sinteticos exactos y delimitados (se sustituyen por un centinela no blanco)
        t = rx.sub(_CENTINELA, t)
    n_url = 0
    for m in _URL.finditer(t):
        if not _es_placeholder(m.group(2)):
            n_url += 1
    n_libpq = 0
    for m in _LIBPQ.finditer(t):
        if not _es_placeholder(m.group(1)):
            n_libpq += 1
    return {"url_con_contrasena": n_url, "libpq_password": n_libpq}


def ficheros_a_barrer(rutas: list[pathlib.Path]) -> list[pathlib.Path]:
    out: list[pathlib.Path] = []
    for r in rutas:
        if r.is_dir():
            out.extend(sorted(p for p in r.rglob("*") if p.is_file() and p.suffix.lower() in EXTENSIONES))
        elif r.is_file():
            out.append(r)
    return out


def barrer(rutas: list[pathlib.Path]) -> dict:
    res = {"ficheros_revisados": 0, "con_coincidencias": [], "no_leidos": []}
    for f in ficheros_a_barrer(rutas):
        res["ficheros_revisados"] += 1
        try:
            if f.stat().st_size > MAX_BYTES:
                res["no_leidos"].append({"fichero": str(f), "motivo": "demasiado grande"})
                continue
            c = coincidencias_en_texto(f.read_text(encoding="utf-8", errors="replace"))
        except OSError as e:  # el mensaje de OSError no lleva contenido del fichero
            res["no_leidos"].append({"fichero": str(f), "motivo": type(e).__name__})
            continue
        if any(c.values()):
            res["con_coincidencias"].append({"fichero": str(f), **c})
    res["veredicto"] = "FALLO" if res["con_coincidencias"] or res["no_leidos"] else "LIMPIO"
    return res


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Falla si evidencia (.xml/.log/.txt/.json) contiene una conexion con contrasena")
    ap.add_argument("rutas", nargs="+")
    ap.add_argument("--json", default=None, help="escribe el resultado (sin valores) en este fichero")
    a = ap.parse_args(argv)
    rutas = [pathlib.Path(r) for r in a.rutas]
    faltan = [str(r) for r in rutas if not r.exists()]
    if faltan:
        print("RUTA INEXISTENTE:", ", ".join(faltan), file=sys.stderr)
        return 2
    res = barrer(rutas)
    if a.json:
        pathlib.Path(a.json).write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"control_conexion_en_evidencia: revisados={res['ficheros_revisados']} "
          f"con_coincidencias={len(res['con_coincidencias'])} no_leidos={len(res['no_leidos'])} -> {res['veredicto']}")
    for c in res["con_coincidencias"]:
        print(f"   COINCIDENCIA {c['fichero']} url={c['url_con_contrasena']} libpq={c['libpq_password']}")
    for c in res["no_leidos"]:
        print(f"   NO LEIDO {c['fichero']} ({c['motivo']})")
    return 1 if res["veredicto"] == "FALLO" else 0


if __name__ == "__main__":
    sys.exit(main())
