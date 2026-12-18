# ============================================================
# GAPTO MOBILE 2027
# Fichero: rv3bis_carpeta_datos.py
# Ruta: scripts/migration_v3/rv3bis_carpeta_datos.py
# Descripcion: RV3-BIS 17f · R4-a (decision 17h-9, T-R1-03 opcion a). Valida las carpetas que usan Paso A y
#   Paso B antes de leer o escribir nada:
#     - carpeta de datos (entradas, replicas, informes privados): se pasa por argumento o con GAPTO_RV3_DATA_DIR;
#       debe ser absoluta y existir, y falla cerrado si esta en Google Drive (unidad G:, una carpeta de Drive
#       por su nombre, o un volumen con etiqueta de Drive) o dentro del repositorio (o de cualquier carpeta
#       con .git). 17f-2: los datos viven solo en local, nunca en Git ni en Drive;
#     - carpeta de evidencia (el JSON compartible, solo agregados): absoluta, existente y fuera del repositorio.
#   La comprobacion de Drive es LEXICA primero (sin tocar la ruta) y solo despues resuelve enlaces y consulta la
#   etiqueta del volumen: una ruta bajo G:\ se rechaza sin acceder a ella. Los errores llevan solo un codigo,
#   nunca la ruta.
#   Codigos de salida que usan los pasos: 3 carpeta no declarada, relativa o inexistente; 4 en Drive; 5 en el
#   repositorio.
# Version: 0.1.0 -- 1217e R4-a (CANDIDATO N1, sirve a F06-93; no se integra).
# ============================================================
from __future__ import annotations

import ntpath
import os
from pathlib import Path

VERSION = "0.1.0"
RAIZ_REPO = Path(__file__).resolve().parents[2]
UNIDADES_DRIVE = frozenset({"g:"})
# nombres de carpeta de Google Drive para escritorio (unidad virtual, carpeta espejo y cache), en minusculas
MARCAS_DRIVE = frozenset({"mi unidad", "my drive", "google drive", "googledrive", "unidades compartidas",
                          "shared drives", "otros ordenadores", "other computers", ".shortcut-targets-by-id",
                          "drivefs"})
ETIQUETAS_DRIVE = frozenset({"google drive"})


class CarpetaNoValida(Exception):
    """Fallo cerrado. El mensaje es solo el codigo; la ruta no se incluye."""

    def __init__(self, codigo: str, rc: int):
        super().__init__(codigo)
        self.codigo = codigo
        self.rc = rc


def _partes(ruta: str) -> tuple[str, set]:
    unidad, resto = ntpath.splitdrive(ruta)
    return unidad.casefold(), {p.casefold() for p in resto.replace("/", "\\").split("\\") if p}


def _lexica_en_drive(ruta: str) -> bool:
    unidad, partes = _partes(ruta)
    return unidad in UNIDADES_DRIVE or bool(partes & MARCAS_DRIVE)


def etiqueta_volumen(ruta: str) -> str | None:
    """Etiqueta del volumen que contiene la ruta (Windows); None si no se puede saber."""
    if os.name != "nt":
        return None
    try:
        import ctypes
        raiz = ntpath.splitdrive(ruta)[0] + "\\"
        buf = ctypes.create_unicode_buffer(261)
        ok = ctypes.windll.kernel32.GetVolumeInformationW(ctypes.c_wchar_p(raiz), buf, 261,
                                                          None, None, None, None, 0)
        return buf.value if ok else None
    except Exception:  # noqa: BLE001 - sin etiqueta no se concluye nada
        return None


def en_drive(ruta) -> bool:
    texto = os.path.abspath(str(ruta))
    if _lexica_en_drive(texto):  # antes de resolver: G:\ no se toca
        return True
    real = os.path.realpath(texto)
    if _lexica_en_drive(real):
        return True
    etiqueta = etiqueta_volumen(real)
    return etiqueta is not None and etiqueta.casefold() in ETIQUETAS_DRIVE


def _norm(p) -> str:
    return os.path.normcase(os.path.realpath(str(p)))


def en_repo(ruta, raiz: Path = RAIZ_REPO) -> bool:
    a, b = _norm(ruta), _norm(raiz)
    if a == b or a.startswith(b.rstrip("\\/") + os.sep):
        return True
    real = Path(os.path.realpath(str(ruta)))
    return any((d / ".git").exists() for d in (real, *real.parents))


def _declarada(ruta) -> Path:
    if ruta is None or str(ruta).strip() == "":
        raise CarpetaNoValida("CARPETA_NO_DECLARADA", 3)
    p = Path(str(ruta))
    if not p.is_absolute():
        raise CarpetaNoValida("CARPETA_RELATIVA", 3)
    return p


def validar_carpeta_datos(ruta) -> Path:
    """Devuelve la carpeta de datos resuelta o lanza CarpetaNoValida (Drive antes que existencia: no se toca)."""
    p = _declarada(ruta)
    if en_drive(p):
        raise CarpetaNoValida("DATOS_EN_DRIVE", 4)
    if en_repo(p):
        raise CarpetaNoValida("DATOS_EN_REPOSITORIO", 5)
    if not p.is_dir():
        raise CarpetaNoValida("CARPETA_INEXISTENTE", 3)
    return Path(os.path.realpath(str(p)))


def validar_carpeta_evidencia(ruta) -> Path:
    """La evidencia compartible (solo agregados) va fuera del repositorio."""
    p = _declarada(ruta)
    if en_repo(p):
        raise CarpetaNoValida("EVIDENCIA_EN_REPOSITORIO", 5)
    if not p.is_dir():
        raise CarpetaNoValida("CARPETA_INEXISTENTE", 3)
    return Path(os.path.realpath(str(p)))
