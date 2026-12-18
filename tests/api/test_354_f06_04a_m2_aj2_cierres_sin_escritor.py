# ============================================================
# GAPTO MOBILE 2027
# Fichero: test_354_f06_04a_m2_aj2_cierres_sin_escritor.py
# Ruta: tests/api/test_354_f06_04a_m2_aj2_cierres_sin_escritor.py
# Descripcion: F06-04a M2 (mandato 56f7f138…): DICTAMEN_M2_LOCK_PERIODO AJ-2, control ESTATICO permanente. Falla si en
#   backend/app aparece un ESCRITOR de `cierres_mensuales` (INSERT, UPDATE, DELETE, MERGE, COPY ... FROM o TRUNCATE sobre
#   esa tabla, tambien troceado o en una cadena con nombre dinamico): su mandato tendra que adscribir RN-CIERRES-01
#   (tomar el advisory (CIERRES, owner) antes de cualquier lectura que alimente el cierre, orden compatible con
#   W5/W6, insertar version al volver a cerrar y advisory tambien para la reapertura por UPDATE) y actualizar este
#   test. Fija ademas los LECTORES (correccion_tesoreria_repository.periodo_cerrado y alquileres/periodos.py) y que el
#   unico sitio de backend/app que toma el advisory 'gapto:CIERRES' es alquileres/periodos.py (W5/W6). Sin base.
# Version: 0.1.0 (F06-04a M2, AJ-2)
# ============================================================

from __future__ import annotations

import pathlib
import re

RAIZ = pathlib.Path(__file__).resolve().parents[2]
APP = RAIZ / "backend" / "app"
LECTORES = {"backend/app/repositories/correccion_tesoreria_repository.py", "backend/app/alquileres/periodos.py"}
TOMADORES_CIERRES = {"backend/app/alquileres/periodos.py"}
ESCRITURA = re.compile(r"\b(INSERT\s+INTO|UPDATE|DELETE\s+FROM|MERGE\s+INTO|TRUNCATE(\s+TABLE)?|COPY)\s+"
                       r"(ONLY\s+)?(gapto\s*\.\s*)?\"?cierres_mensuales\b", re.IGNORECASE)


def _fuentes() -> dict[str, str]:
    return {p.relative_to(RAIZ).as_posix(): p.read_text(encoding="utf-8") for p in sorted(APP.rglob("*.py"))}


def violaciones(fuentes: dict[str, str]) -> list[str]:
    malas: list[str] = []
    for ruta, texto in fuentes.items():
        plano = re.sub(r"\"\s*\n\s*\"|'\s*\n\s*'|\"\s+\"|'\s+'", "", texto)       # literales SQL troceados
        if ESCRITURA.search(plano):
            malas.append(f"escritor de cierres_mensuales: {ruta}")
        if "cierres_mensuales" in plano and ruta not in LECTORES:
            malas.append(f"referencia a cierres_mensuales fuera de los lectores: {ruta}")
        if re.search(r"cierres_\"\s*\+|\"cierres_\"|f\"cierres_\{", plano):
            malas.append(f"nombre de tabla de cierres dinamico: {ruta}")
        if "gapto:CIERRES" in plano and ruta not in TOMADORES_CIERRES:
            malas.append(f"advisory CIERRES fuera de alquileres/periodos.py: {ruta}")
    return malas


def test_aj2_sin_escritor_de_cierres_en_backend_app():
    assert violaciones(_fuentes()) == []


def test_aj2_lectores_y_tomador_existen():
    f = _fuentes()
    assert "cierres_mensuales" in f["backend/app/repositories/correccion_tesoreria_repository.py"]
    assert "cierres_mensuales" in f["backend/app/alquileres/periodos.py"]
    assert "gapto:CIERRES" in f["backend/app/alquileres/periodos.py"]


def test_aj2_negativos_plantados():
    base = _fuentes()
    for ruta, plantado in [
        ("backend/app/cierres/escritor.py", 'X = "INSERT INTO gapto.cierres_mensuales (id) VALUES (%s)"'),
        ("backend/app/cierres/escritor.py", 'X = ("UPDATE gapto." "cierres_mensuales SET estado = %s")'),
        ("backend/app/cierres/escritor.py", "X = \"DELETE FROM cierres_mensuales\""),
        ("backend/app/cierres/escritor.py", "X = f\"cierres_{'mensuales'}\""),
        ("backend/app/api/otro.py", "X = \"SELECT pg_advisory_xact_lock(hashtext('gapto:CIERRES'), 1)\""),
        ("backend/app/api/otro.py", "X = \"SELECT 1 FROM gapto.cierres_mensuales\""),
    ]:
        assert violaciones({**base, ruta: plantado}), plantado
