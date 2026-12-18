# ============================================================
# GAPTO MOBILE 2027
# Fichero: rv3bis_hoja_bloqueos.py
# Ruta: scripts/migration_v3/rv3bis_hoja_bloqueos.py
# Descripcion: RV3-BIS 17f · R5-prep (plan 17f v0.2 §4 R5, tarjeta T-17F-04 opcion a). Convierte la salida de
#   explorar_apartando() de P5-RV3BIS (los bloqueos por codigo S*) en una hoja LOCAL CSV para que Moisés decida:
#   una fila por bloqueo con su clave tecnica, su codigo y la opcion por defecto EXCLUIR_CON_MOTIVO, y columnas
#   vacias para la decision. Moisés solo revisa las excepciones.
#   Reglas de datos (17f-2):
#     - la hoja va a la carpeta que se pasa como argumento, que debe existir y estar FUERA de cualquier
#       repositorio Git (falla si esta bajo este repositorio o bajo una carpeta con .git);
#     - nunca sobrescribe: si la hoja ya existe falla (puede llevar decisiones de Moisés);
#     - por stdout solo salen recuentos por codigo. Ningun valor de fila (clave, contenedor, columna, raiz) llega
#       a stdout ni a stderr; un codigo que no tenga forma de codigo S* se cuenta como OTRO_CODIGO_NO_DECLARADO.
#   Entrada: el JSON que escribe el Paso B en la carpeta de datos (r1_exploracion.json, con la lista «bloqueos»)
#   o, desde Python, el dict que devuelve explorar_apartando() (la clave «dataset» se ignora).
#   Uso: python -X utf8 rv3bis_hoja_bloqueos.py --exploracion <r1_exploracion.json> --salida <carpeta>
#   Codigos de salida: 0 hoja escrita; 2 carpeta de salida no valida o dentro de un repositorio; 3 la hoja ya
#   existe; 4 entrada no valida.
# Version: 0.1.0 -- 1217e T3-R5prep (CANDIDATO N1, sirve a F06-93; no se integra). Sin acceso a datos: la
#   herramienta solo lee el fichero que se le indica.
# ============================================================
from __future__ import annotations

import argparse
import collections
import csv
import json
import os
import re
import sys
from pathlib import Path

VERSION = "0.1.0"
NOMBRE_HOJA = "HOJA_BLOQUEOS_RV3BIS.csv"
OPCION_POR_DEFECTO = "EXCLUIR_CON_MOTIVO"
RAIZ_REPO = Path(__file__).resolve().parents[2]
# codigos que pueden salir por stdout (forma de codigo, nunca un valor)
PATRON_CODIGO = re.compile(r"^(S\d{1,2}(_[A-Z0-9_]{2,60})?|EXCEPCION_[A-Za-z]{1,60})$")
CODIGO_OTRO = "OTRO_CODIGO_NO_DECLARADO"
COLUMNAS = ("n", "clave_tecnica", "codigo", "tipo", "nivel", "dominio", "raiz", "fila_hoja_v3", "clase_delta",
            "opcion_por_defecto", "decision_moises", "motivo_moises", "observaciones_moises")
COLUMNAS_DECISION = ("decision_moises", "motivo_moises", "observaciones_moises")
# celdas que una hoja de calculo interpretaria como formula
_INICIO_FORMULA = ("=", "+", "-", "@", "\t", "\r")


class ErrorHoja(Exception):
    """Fallo cerrado con codigo de salida. El mensaje nunca lleva valores de fila."""

    def __init__(self, rc: int, mensaje: str):
        super().__init__(mensaje)
        self.rc = rc


def _norm(p: Path) -> str:
    return os.path.normcase(os.path.realpath(str(p)))


def _dentro_de(p: Path, raiz: Path) -> bool:
    a, b = _norm(p), _norm(raiz)
    return a == b or a.startswith(b.rstrip("\\/") + os.sep)


def carpeta_salida_valida(salida: Path) -> Path:
    """La carpeta existe, es absoluta y no esta en este repositorio ni bajo ninguna carpeta con .git."""
    if not salida.is_absolute():
        raise ErrorHoja(2, "la carpeta de salida debe ser una ruta absoluta")
    if _dentro_de(salida, RAIZ_REPO):
        raise ErrorHoja(2, "la carpeta de salida esta dentro del repositorio: no se escribe")
    real = Path(os.path.realpath(str(salida)))
    for d in (real, *real.parents):
        if (d / ".git").exists():
            raise ErrorHoja(2, "la carpeta de salida esta dentro de un repositorio Git: no se escribe")
    if not real.is_dir():
        raise ErrorHoja(2, "la carpeta de salida no existe o no es una carpeta")
    return real


def codigo_publico(codigo) -> str:
    c = str(codigo) if codigo is not None else ""
    return c if PATRON_CODIGO.fullmatch(c) else CODIGO_OTRO


def _celda(v) -> str:
    if v is None:
        return ""
    if isinstance(v, (list, tuple)):
        v = "|".join(str(x) for x in v)
    s = str(v)
    return "'" + s if s.startswith(_INICIO_FORMULA) else s


def clave_tecnica(b: dict) -> str:
    c = b.get("contenedor")
    if b.get("nivel") == "COLUMNA":
        return f"{c}#{b.get('columna')}"
    if c and b.get("clave") is not None:
        return f"{c}/{b['clave']}"
    conts = b.get("contenedores") or ([c] if c else [])
    return "SIN_CLAVE:" + "|".join(str(x) for x in conts)


def filas_hoja(bloqueos: list) -> list:
    filas = []
    for n, b in enumerate(bloqueos, 1):
        filas.append({
            "n": n, "clave_tecnica": clave_tecnica(b), "codigo": b.get("codigo") or "SIN_CODIGO",
            "tipo": b.get("tipo"), "nivel": b.get("nivel") or "FILA", "dominio": b.get("dominio"),
            "raiz": b.get("raiz"), "fila_hoja_v3": b.get("fila"), "clase_delta": b.get("clase_delta"),
            "opcion_por_defecto": OPCION_POR_DEFECTO,
            **{c: "" for c in COLUMNAS_DECISION}})
    return filas


def recuentos(bloqueos: list) -> dict:
    return dict(sorted(collections.Counter(codigo_publico(b.get("codigo")) for b in bloqueos).items()))


def _bloqueos_de(resultado) -> list:
    if not isinstance(resultado, dict) or not isinstance(resultado.get("bloqueos"), list):
        raise ErrorHoja(4, "la entrada no tiene la lista «bloqueos» de explorar_apartando()")
    if not all(isinstance(b, dict) for b in resultado["bloqueos"]):
        raise ErrorHoja(4, "algun bloqueo no es un objeto")
    return resultado["bloqueos"]


def generar_hoja(resultado: dict, salida: Path) -> dict:
    """Escribe la hoja (sin sobrescribir) y devuelve {codigo publico: n}. No imprime nada."""
    bloqueos = _bloqueos_de(resultado)
    carpeta = carpeta_salida_valida(Path(salida))
    destino = carpeta / NOMBRE_HOJA
    try:
        with open(destino, "x", encoding="utf-8-sig", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=COLUMNAS, delimiter=";", quoting=csv.QUOTE_MINIMAL)
            w.writeheader()
            for f in filas_hoja(bloqueos):
                w.writerow({k: _celda(v) for k, v in f.items()})
    except FileExistsError:
        raise ErrorHoja(3, f"{NOMBRE_HOJA} ya existe en la carpeta de salida: no se sobrescribe") from None
    return recuentos(bloqueos)


def informe(rec: dict) -> str:
    lineas = [f"{c}\t{n}" for c, n in rec.items()]
    lineas.append(f"TOTAL\t{sum(rec.values())}")
    return "\n".join(lineas)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Hoja local de bloqueos RV3-BIS (solo recuentos por stdout)")
    ap.add_argument("--exploracion", required=True, type=Path, help="JSON con la lista «bloqueos»")
    ap.add_argument("--salida", required=True, type=Path, help="carpeta local fuera del repositorio")
    a = ap.parse_args(argv)
    try:
        try:
            resultado = json.loads(a.exploracion.read_text(encoding="utf-8"))
        except (OSError, ValueError) as e:
            raise ErrorHoja(4, f"no se puede leer la exploracion ({type(e).__name__})") from None
        rec = generar_hoja(resultado, a.salida)
    except ErrorHoja as e:
        print(f"ERROR rc={e.rc}: {e}", file=sys.stderr)
        return e.rc
    print(informe(rec))
    return 0


if __name__ == "__main__":
    sys.exit(main())
