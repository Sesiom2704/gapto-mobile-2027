# ============================================================
# GAPTO MOBILE 2027
# Fichero: lecturas.py
# Ruta: backend/app/propiedades/lecturas.py
# Descripcion: L-PROP (F06-01 B1; contratos R1 v0.8 Parte I y v0.7 L-PROP).
#   Solo lectura, como gapto_runtime con RLS.
#   - Titularidad vigente HOY (fecha civil del owner) y, aparte, el cambio
#     programado (vigente_desde > hoy). Modo derivado de las filas: ninguna
#     -> DESCONOCIDA; YO al 100 % -> SOLO_MIA; YO y otros -> COMPARTIDA; sin
#     YO -> DE_OTROS.
#   - Valor estimado: MERCADO/TASACION/MANUAL con fecha <= hoy, la de mayor
#     (fecha_valoracion, created_at, id) (B1-VAL: created_at es solo desempate
#     tecnico de la misma fecha; el id en texto es el ultimo criterio; misma
#     regla que L-PAT-A); una valoracion futura o sin fecha no cuenta. La
#     FISCAL_REFERENCIA, con la misma regla y aparte, nunca desplaza al
#     estimado; COMPRA solo informativa (sin cambio); sin fecha = evidencia,
#     no punto temporal.
#   - Cuota segun titularidad: VISTA ESTRUCTURAL etiquetada (PA-08), no una
#     atribucion ni un pagador: valor estimado x porcentaje vigente de YO /
#     100, redondeo determinista ROUND_HALF_UP a centimos (PR1-04).
#   - Importes, porcentajes y superficies como TEXTO exacto (v0.8 §1.2).
# Version: 0.1.0 (F06-01 B1, lote 12)
# Version: 0.2.0 (F06 T2-F06 · B1-R, reapertura de B1 por L-01; mandato §4.5-§4.6):
#   - el detalle gana `inicio_titularidad` = {inicio (min vigente_desde), inicio_corregible, primera_version
#     (actor_id, porcentaje)}: la oferta de «Corregir desde cuando» la decide el servidor (con titularidad y sin
#     cambio programado ajeno a la primera version, HT2-17). Va fuera de `titularidad`, que no cambia de forma;
#   - `afectados_inicio`: gastos ya registrados con fecha en [nuevo_desde, inicio vigente) (sin nuevo_desde: todos
#     los anteriores al inicio), con su atribucion de hoy. Solo lectura: no reatribuye nada (Q-B1R-09; HT2-18).
# Version: 0.3.0 (F06 TU-F06 · B1-VAL, S-VAL-01; 16d-4, 16g-5; contrato B1-VAL v0.4 §2 y §4): `_ultima` desempata
#   por (fecha_valoracion, created_at, id), como L-PAT-A; solo cambia la linea del max (el filtro de candidatas, con
#   las lineas de B1-M28, no cambia). `created_at` no se expone en el DTO (`_valoracion` no lo copia).
# ============================================================

from __future__ import annotations

import datetime as dt
import uuid
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

from app.core.unidad_trabajo import SesionMotor
from app.propiedades import repositorio as repo

ESTIMADO = ("MERCADO", "TASACION", "MANUAL")
FISCAL = ("FISCAL_REFERENCIA",)
COMPRA = ("COMPRA",)
CENTIMO = Decimal("0.01")
DIEZMILESIMA = Decimal("0.0001")
ETIQUETA_CUOTA = "VISTA_ESTRUCTURAL"


def _importe(valor: Decimal | None) -> str | None:
    return None if valor is None else str(valor.quantize(CENTIMO))


def _valoracion(v: dict[str, Any]) -> dict[str, Any]:
    return {"id": v["id"], "valor_total": _importe(v["valor_total"]), "fecha_valoracion": v["fecha_valoracion"],
            "metodo": v["metodo"], "fuente": v["fuente"], "notas": v["notas"],
            "sin_fecha": v["fecha_valoracion"] is None}


def _ultima(vals: list[dict], metodos: tuple[str, ...], hoy: dt.date) -> dict | None:
    candidatas = [v for v in vals if v["metodo"] in metodos and v["fecha_valoracion"] is not None
                  and v["fecha_valoracion"] <= hoy]
    return max(candidatas, key=lambda v: (v["fecha_valoracion"], v["created_at"], str(v["id"])), default=None)


def _titularidad(filas: list[dict[str, Any]]) -> dict[str, Any]:
    if not filas:
        return {"modo": "DESCONOCIDA", "desde": None, "partes": []}
    partes = sorted(({"actor_id": f["actor_id"], "yo": f["tercero_id"] is None, "tercero_id": f["tercero_id"],
                      "nombre": f["nombre"], "porcentaje": str(f["porcentaje"].quantize(DIEZMILESIMA))}
                     for f in filas), key=lambda p: (not p["yo"], p["nombre"] or "", str(p["actor_id"])))
    hay_yo = any(p["yo"] for p in partes)
    modo = ("SOLO_MIA" if len(partes) == 1 else "COMPARTIDA") if hay_yo else "DE_OTROS"
    return {"modo": modo, "desde": max(f["vigente_desde"] for f in filas), "partes": partes}


def _vigentes(filas: list[dict[str, Any]], hoy: dt.date) -> list[dict[str, Any]]:
    return [f for f in filas if f["vigente_desde"] <= hoy and (f["vigente_hasta"] is None or f["vigente_hasta"] >= hoy)]


def _programadas(filas: list[dict[str, Any]], hoy: dt.date) -> list[dict[str, Any]]:
    futuras = [f for f in filas if f["vigente_desde"] > hoy]
    if not futuras:
        return []
    primera = min(f["vigente_desde"] for f in futuras)
    return [f for f in futuras if f["vigente_desde"] == primera]


def inicio_titularidad(filas: list[dict[str, Any]], hoy: dt.date) -> dict[str, Any]:
    """B1-R: inicio de la titularidad (primera version) y si se ofrece corregirlo (C-PROP-03bis, guardas 6 y 11)."""
    if not filas:
        return {"inicio": None, "inicio_corregible": False, "primera_version": []}
    inicio = min(f["vigente_desde"] for f in filas)
    primera = sorted((f for f in filas if f["vigente_desde"] == inicio), key=lambda f: str(f["actor_id"]))
    programado = any(f["vigente_desde"] > hoy for f in filas if f["vigente_desde"] != inicio)
    return {"inicio": inicio, "inicio_corregible": not programado,
            "primera_version": [{"actor_id": f["actor_id"], "porcentaje": str(f["porcentaje"].quantize(DIEZMILESIMA))}
                                for f in primera]}


def _atribucion_hoy(criterios: list[str] | None) -> str:
    if not criterios:
        return "NO_LO_SE"
    if "MANUAL" in criterios:
        return "MANUAL"
    return "TITULARIDAD" if set(criterios) == {"PARTICIPACION_ENTIDAD"} else "OTRO"


def _clase(tipo_hecho: str, tipos_efecto: list[str] | None) -> str:
    tipos = set(tipos_efecto or [])
    if tipos == {"VALOR_ACTIVO"}:
        return "MEJORA"
    return "GASTO" if tipos == {"GASTO"} else tipo_hecho


def afectados_inicio(sesion: SesionMotor, entidad_id: uuid.UUID, nuevo_desde: dt.date | None) -> dict[str, Any] | None:
    """Q-B1R-09: gastos ya registrados que quedarian dentro del periodo que gana titularidad. Nunca escribe."""
    if repo.leer(sesion, entidad_id) is None:
        return None
    filas = repo.participaciones(sesion, entidad_id)
    inicio = min((f["vigente_desde"] for f in filas), default=None)
    hechos = [] if inicio is None else [
        {"hecho_id": hid, "fecha": fecha, "concepto": concepto, "importe": _importe(importe),
         "tipo_hecho": tipo, "clase": _clase(tipo, tipos), "atribucion": _atribucion_hoy(criterios)}
        for hid, fecha, concepto, tipo, importe, tipos, criterios
        in repo.hechos_afectados_inicio(sesion, entidad_id, inicio, nuevo_desde)]
    return {"propiedad_id": entidad_id, "inicio_vigente": inicio, "nuevo_desde": nuevo_desde,
            "hechos": hechos, "recuento": len(hechos)}


def cuota(valor: Decimal, porcentaje: Decimal) -> Decimal:
    """Vista estructural: valor x porcentaje / 100, ROUND_HALF_UP a centimos."""
    return (valor * porcentaje / Decimal(100)).quantize(CENTIMO, rounding=ROUND_HALF_UP)


def detalle(sesion: SesionMotor, entidad_id: uuid.UUID, hoy: dt.date) -> dict[str, Any] | None:
    base = repo.leer(sesion, entidad_id)
    if base is None:
        return None
    filas = repo.participaciones(sesion, entidad_id)
    vals = repo.valoraciones(sesion, entidad_id)
    vigentes = _vigentes(filas, hoy)
    programadas = _programadas(filas, hoy)
    estimado = _ultima(vals, ESTIMADO, hoy)
    fiscal = _ultima(vals, FISCAL, hoy)
    compra = max((v for v in vals if v["metodo"] in COMPRA), key=lambda v: (v["fecha_valoracion"] or dt.date.min,
                                                                           str(v["id"])), default=None)
    mia = next((f["porcentaje"] for f in vigentes if f["tercero_id"] is None), None)
    vista = {
        "id": base["id"], "nombre": base["nombre"], "enabled": base["enabled"], "row_version": base["row_version"],
        "tipo_propiedad": base["tipo_propiedad"], "fecha_adquisicion": base["fecha_adquisicion"],
        "superficie_m2": _importe(base["superficie_m2"]),
        "superficie_construida_m2": _importe(base["superficie_construida_m2"]),
        "habitaciones": base["habitaciones"], "banos": base["banos"], "tiene_garaje": base["tiene_garaje"],
        "tiene_trastero": base["tiene_trastero"], "referencia_catastral": base["referencia_catastral"],
        "incluir_en_rentabilidad": base["incluir_en_rentabilidad"], "notas": base["notas"],
        "fecha_consulta": hoy,
        "titularidad": _titularidad(vigentes),
        "cambio_programado": _titularidad(programadas) if programadas else None,
        "inicio_titularidad": inicio_titularidad(filas, hoy),
        "valor_estimado": None if estimado is None else _valoracion(estimado),
        "referencia_fiscal": None if fiscal is None else _valoracion(fiscal),
        "valor_compra": None if compra is None else _valoracion(compra),
        "cuota_segun_titularidad": None if estimado is None or mia is None else {
            "importe": _importe(cuota(estimado["valor_total"], mia)),
            "porcentaje": str(mia.quantize(DIEZMILESIMA)), "etiqueta": ETIQUETA_CUOTA},
        "valoraciones": [_valoracion(v) for v in vals],
    }
    return vista


def listar(sesion: SesionMotor, hoy: dt.date) -> list[dict[str, Any]]:
    salida = []
    for base in repo.listar(sesion):
        filas = _vigentes(repo.participaciones(sesion, base["id"]), hoy)
        estimado = _ultima(repo.valoraciones(sesion, base["id"]), ESTIMADO, hoy)
        salida.append({"id": base["id"], "nombre": base["nombre"], "enabled": base["enabled"],
                       "row_version": base["row_version"], "tipo_propiedad": base["tipo_propiedad"],
                       "modo_titularidad": _titularidad(filas)["modo"],
                       "valor_estimado": None if estimado is None else _valoracion(estimado)})
    return salida
