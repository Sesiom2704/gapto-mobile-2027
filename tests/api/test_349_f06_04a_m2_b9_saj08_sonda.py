# ============================================================
# GAPTO MOBILE 2027
# Fichero: test_349_f06_04a_m2_b9_saj08_sonda.py
# Ruta: tests/api/test_349_f06_04a_m2_b9_saj08_sonda.py
# Descripcion: F06-04a M2 B9 (mandato 56f7f138…): sonda S-AJ08 (dictamen M2-0 §2.3; R-M20-02). Mide, en el
#   cluster LOCAL (no certifica proveedor, WM 12C.3), la RETENCION del advisory CATEGORIAS por un ingreso cobrado
#   (desde que lo obtiene hasta el fin de su transaccion) y la ESPERA bajo contencion del mismo owner (N hilos
#   simultaneos), con el control de owners distintos (sin contencion). Escribe la medicion en JSON en
#   GAPTO_M2_SONDA_DIR. Solo con GAPTO_M2_SONDA=1. Contraste con el criterio vigente F05-D050 (G1/D1: registro
#   extremo a extremo <= 15 s / 25 s en iPhone): la sonda NO cambia ni inventa umbrales; afirma solo que la peor
#   espera + retencion local observada queda por debajo del presupuesto vigente y deja el margen medido (JSON) para
#   la revisora (R-M20-02).
# Version: 0.1.0 (F06-04a M2 B9)
# ============================================================

from __future__ import annotations

import json
import os
import pathlib
import statistics
import threading
import time
import uuid

import pytest

import f05_01_helpers as fh
import f05_05_helpers as x
import test_340_f06_04a_m2_b1_alta_renta as b1
import test_342_f06_04a_m2_b3_cobro as b3
from app.api.dto_registro import IntencionIngresoCobrado
from app.api.ejecucion_registro import registrar_ingreso_cobrado
from app.categorias import repositorio as repo_cat
from app.core.contexto import ContextoOperacion

pytestmark = pytest.mark.skipif(os.getenv("GAPTO_M2_SONDA") != "1", reason="sonda S-AJ08 (GAPTO_M2_SONDA=1)")

HILOS, REPETICIONES, SERIE = 8, 3, 20
PRESUPUESTO_S = 15.0                    # F05-D050 G1/D1 (el menor de 15/25 s)


def _ingreso(m, cat):
    i = IntencionIngresoCobrado(**{"intencion_id": str(uuid.uuid4()), "importe": "10.00", "moneda": "EUR",
                                   "fecha_hecho": "2026-12-02", "cuenta_id": str(m.mia), "presupuestable": True,
                                   "atribucion": "SOLO_MIO", "categoria": x._cat(cat), "nota": None})
    return lambda: registrar_ingreso_cobrado(fh.unidad(), ContextoOperacion.de_usuario(m.owner, request_id=uuid.uuid4()),
                                             i, b3.x5.reloj("2026-12-02T10:00:00"))


class Reloj:
    """Marca, por hilo, cuando pide el advisory y cuando lo obtiene."""

    def __init__(self, monkeypatch):
        self.marcas: dict[str, dict] = {}
        original = repo_cat.tomar_advisory

        def envoltorio(sesion):
            n = threading.current_thread().name
            self.marcas.setdefault(n, {})["pide"] = time.perf_counter()
            r = original(sesion)
            self.marcas[n]["obtiene"] = time.perf_counter()
            return r

        monkeypatch.setattr(repo_cat, "tomar_advisory", envoltorio)


def _lanzar(reloj: Reloj, trabajos: list) -> list[dict]:
    salida: list[dict] = []
    barrera = threading.Barrier(len(trabajos))

    def correr(nombre, fn):
        barrera.wait()
        fn()
        reloj.marcas[nombre]["fin"] = time.perf_counter()

    hilos = [threading.Thread(target=correr, args=(f"s{i}", fn), name=f"s{i}") for i, fn in enumerate(trabajos)]
    for h_ in hilos:
        h_.start()
    for h_ in hilos:
        h_.join(120)
    for h_ in hilos:
        mk = reloj.marcas[h_.name]
        salida.append({"espera_ms": (mk["obtiene"] - mk["pide"]) * 1000, "retencion_ms": (mk["fin"] - mk["obtiene"]) * 1000})
    reloj.marcas.clear()
    return salida


def _resumen(filas: list[dict], clave: str) -> dict:
    v = sorted(f[clave] for f in filas)
    return {"n": len(v), "mediana": round(statistics.median(v), 2), "p95": round(v[max(0, int(len(v) * 0.95) - 1)], 2),
            "max": round(v[-1], 2)}


def test_s_aj08_retencion_y_espera_del_advisory_categorias(monkeypatch):
    m = b3.M()
    cli = m.cliente("2026-12-02T10:00:00")
    cat = b1._categoria(cli, "Trasteros", ambito="INGRESO", vivienda=False)["id"]
    reloj = Reloj(monkeypatch)
    serie = []
    for _ in range(SERIE):                                           # retencion sin contencion
        serie += _lanzar(reloj, [_ingreso(m, cat)])
    mismo, distintos = [], []
    otros = [b3.M() for _ in range(HILOS)]
    cats = [b1._categoria(o.cliente("2026-12-02T10:00:00"), "Trasteros", ambito="INGRESO", vivienda=False)["id"]
            for o in otros]
    for _ in range(REPETICIONES):
        mismo += _lanzar(reloj, [_ingreso(m, cat) for _ in range(HILOS)])          # mismo owner: se serializan
        distintos += _lanzar(reloj, [_ingreso(o, k) for o, k in zip(otros, cats)])  # owners distintos: control
    resultado = {
        "entorno": "cluster LOCAL 127.0.0.1:5467 (no certifica proveedor)",
        "hilos": HILOS, "repeticiones": REPETICIONES, "serie": SERIE,
        "retencion_sin_contencion_ms": _resumen(serie, "retencion_ms"),
        "mismo_owner_espera_ms": _resumen(mismo, "espera_ms"),
        "mismo_owner_retencion_ms": _resumen(mismo, "retencion_ms"),
        "owners_distintos_espera_ms": _resumen(distintos, "espera_ms"),
        "presupuesto_vigente_s": PRESUPUESTO_S,
    }
    destino = pathlib.Path(os.environ.get("GAPTO_M2_SONDA_DIR", "."))
    (destino / "s_aj08_medicion.json").write_text(json.dumps(resultado, indent=1), encoding="utf-8")
    peor = resultado["mismo_owner_espera_ms"]["max"] + resultado["mismo_owner_retencion_ms"]["max"]
    resultado["peor_espera_mas_retencion_ms"] = round(peor, 2)
    resultado["margen_sobre_presupuesto"] = round(PRESUPUESTO_S * 1000 / peor, 1)
    (destino / "s_aj08_medicion.json").write_text(json.dumps(resultado, indent=1), encoding="utf-8")
    assert peor < PRESUPUESTO_S * 1000, resultado                     # criterio vigente, sin margen inventado
    assert resultado["owners_distintos_espera_ms"]["max"] < resultado["mismo_owner_espera_ms"]["max"], resultado
