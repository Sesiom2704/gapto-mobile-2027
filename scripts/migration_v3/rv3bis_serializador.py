# ============================================================
# GAPTO MOBILE 2027
# Fichero: rv3bis_serializador.py
# Ruta: scripts/migration_v3/rv3bis_serializador.py
# Descripcion: RV3-bis v1.2 §8.2/§8.5 (AJ-19, AJ-23). Serializador SEGURO: la UNICA via por la que algo derivado de
#   datos reales llega a la evidencia compartible o a la consola de Code. Lista POSITIVA de dominios:
#     hash        64 hex minusculas                      commit   40 hex (y debe existir en el repositorio si se da)
#     hash_fichero 64 hex RECALCULADO del fichero indicado (no se acepta un valor copiado)
#     version     N.N.N                                  head     NNNN (migration)
#     entero      int >= 0 y < 10^9 (recuentos; bool no) booleano True/False
#     codigo      catalogo cerrado (CATALOGO + codigos de STOP SB-x/S-x/S7_*; clases D1..D6/D5a/D5b; niveles)
#     utc         AAAA-MM-DDTHH:MM:SSZ
#   Nada de texto libre: un valor fuera de dominio hace FALLAR la emision entera (nunca se recorta ni se filtra) y el
#   error solo lleva el NOMBRE del campo. Los nombres de campo son identificadores [a-z0-9_.]. Escribe el JSON
#   compartible y su linea de manifest; la consola recibe el mismo JSON validado y nada mas.
# Version: 0.1.0 (RV3-bis v1.2, mandato 948e1612…; rama rv3bis-banda, no se integra)
# Version: 0.2.0 catalogo: tipos de financiacion y codigos de sonda de §3.5 (cerrados; SQLSTATE por patron)
# Version: 0.3.0 -- 1217e R4-a (decision 17h-8, T-R1-02 opcion a; CANDIDATO N1, no se integra): se incorpora sobre
#     main como utilidad de SALIDA AGREGADA de Paso A y Paso B (17f-2: los datos no llegan al chat). Origen: el
#     fichero sin rastrear de wt_rv3bis (b4c952be...37b1, igual al inventario de T3). No contenia guardas SB-13
#     (ni rv3bis_guarda_*, ni rv3bis_privado, ni el perimetro gapto-v3copia): el codigo no cambia. Su test
#     (test_rv3_042) ya no usa el ejecutor privado de SB-13.
# ============================================================
from __future__ import annotations

import hashlib
import json
import pathlib
import re
import subprocess

NIVELES = {"PROBADO_SINTETICO", "ANALISIS_ESTATICO", "NO_COMPROBADO", "LIMITACION_OBSERVADA",
           "RUTA_INEXISTENTE", "EXISTENTE_PROTEGIDA", "ALCANZABLE_SIN_GR"}
CATALOGO = {"PASS", "FAIL", "DELTA_CLASIFICADO", "VERDE", "ROJO", "NO_APLICA", "YA_APLICADA_SIN_CAMBIOS",
            "PRIMERA_CARGA", "COMPATIBLE", "INCOMPATIBLE", "DECLARADO_POR_MOISES", "CASO_A", "CASO_B_DM8",
            "IDENTICO", "DISTINTO", "ERROR_NO_CATALOGADO", "CONFORME", "NO_CONFORME", "PENDIENTE_SUITE",
            "EVIDENCIA_DE_CARACTERIZACION_D5_PENDIENTE_DE_REVISION", "OK", "STOP", "CERO_POR_CONSTRUCCION",
            "D1", "D2", "D3", "D4", "D5a", "D5b", "D6"} | NIVELES
# 0.2.0: tipos de financiacion (enumerado del esquema) y codigos de las sondas revertidas de §3.5
CATALOGO |= {"HIPOTECA", "PRESTAMO", "COMPRA_FINANCIADA", "OTRA", "ADMITIDA", "SIN_CUOTAS", "SIN_VERSIONES",
             "RECHAZADA_INV_0354_G1", "RECHAZADA_INV_0354_G1_R", "RECHAZADA_INV_0354_G2",
             "RECHAZADA_INV_0354_G2_E", "RECHAZADA_INV_0354_G3", "REPRESENTABLE", "CONSULTABLE", "OPERATIVA",
             "CON_LIMITACIONES", "NO_OPERATIVA", "NO_COMPROBADA"}
_RE = {
    "hash": re.compile(r"^[0-9a-f]{64}$"),
    "commit": re.compile(r"^[0-9a-f]{40}$"),
    "version": re.compile(r"^\d{1,3}\.\d{1,3}\.\d{1,3}$"),
    "head": re.compile(r"^\d{4}$"),
    "utc": re.compile(r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$"),
    "nombre": re.compile(r"^[a-z0-9_.]{1,80}$"),
    "sqlstate": re.compile(r"^(RECHAZADA_SQLSTATE_[0-9A-Z]{5}|FILAS_\d{1,3})$"),
    "stop": re.compile(r"^(SB-\d{1,2}|S\d{1,2}(_[A-Z0-9_]{2,40})?|S7_[A-Z0-9_]{2,40})$"),
}


class Rechazo(Exception):
    """La emision se rechaza entera. Solo lleva el nombre del campo y el motivo de catalogo."""


def _valida(nombre: str, dominio: str, valor, raiz: pathlib.Path | None):
    if dominio in ("hash", "version", "head", "utc"):
        if not isinstance(valor, str) or not _RE[dominio].match(valor):
            raise Rechazo(f"{nombre}:{dominio}")
        return valor
    if dominio == "commit":
        if not isinstance(valor, str) or not _RE["commit"].match(valor):
            raise Rechazo(f"{nombre}:commit")
        if raiz is not None:
            r = subprocess.run(["git", "-C", str(raiz), "cat-file", "-e", valor + "^{commit}"],
                               capture_output=True)
            if r.returncode != 0:
                raise Rechazo(f"{nombre}:commit_inexistente")
        return valor
    if dominio == "hash_fichero":  # valor = ruta; el hash se RECALCULA aqui
        p = pathlib.Path(valor)
        if not p.is_file():
            raise Rechazo(f"{nombre}:hash_fichero")
        return hashlib.sha256(p.read_bytes()).hexdigest()
    if dominio == "entero":
        if isinstance(valor, bool) or not isinstance(valor, int) or not 0 <= valor < 10 ** 9:
            raise Rechazo(f"{nombre}:entero")
        return valor
    if dominio == "booleano":
        if not isinstance(valor, bool):
            raise Rechazo(f"{nombre}:booleano")
        return valor
    if dominio == "codigo":
        if not isinstance(valor, str) or not (valor in CATALOGO or _RE["stop"].match(valor)
                                                or _RE["sqlstate"].match(valor)):
            raise Rechazo(f"{nombre}:codigo")
        return valor
    raise Rechazo(f"{nombre}:dominio_desconocido")


def construir(campos: list[tuple[str, str, object]], raiz: pathlib.Path | None = None) -> dict:
    """campos = [(nombre, dominio, valor)]. Devuelve el dict validado o lanza Rechazo (sin valores)."""
    out = {}
    for nombre, dominio, valor in campos:
        if not isinstance(nombre, str) or not _RE["nombre"].match(nombre) or nombre in out:
            raise Rechazo("nombre_de_campo")
        out[nombre] = _valida(nombre, dominio, valor, raiz)
    return out


def emitir(campos: list[tuple[str, str, object]], destino: pathlib.Path, raiz: pathlib.Path | None = None) -> str:
    """Valida, escribe el JSON compartible (atomico) y devuelve el texto exacto escrito."""
    d = construir(campos, raiz)
    texto = json.dumps(d, sort_keys=True, ensure_ascii=True)
    destino.parent.mkdir(parents=True, exist_ok=True)
    tmp = destino.with_suffix(destino.suffix + ".tmp")
    tmp.write_text(texto + "\n", encoding="ascii")
    tmp.replace(destino)
    return texto


def codigo_de_error(exc: BaseException, conocidos: set[str]) -> str:
    """Convierte un error privado en codigo de catalogo (§8.2: errores -> codigo + recuento). Nunca su texto."""
    cod = getattr(exc, "codigo", None)
    if isinstance(cod, str) and (cod in conocidos or _RE["stop"].match(cod)):
        return cod
    return "ERROR_NO_CATALOGADO"
