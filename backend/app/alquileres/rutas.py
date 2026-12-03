# ============================================================
# GAPTO MOBILE 2027
# Fichero: rutas.py
# Ruta: backend/app/alquileres/rutas.py
# Descripcion: Rutas HTTP de los writers de renta de F06-04a (API DE INTEGRACION, PENDIENTE DE CONSOLIDACION F10).
#   NO EXPUESTAS: `create_app` solo llama a `registrar` con el parametro explicito `rentas_04a=True`, que solo pasan
#   los tests locales de M2; `create_app_desde_entorno` (uvicorn, ENV-DEV) no lo pasa nunca. No hay variable de
#   entorno, cabecera ni campo de DTO que lo active (sin bypass alcanzable desde el movil).
#   Una transaccion de UnidadDeTrabajo por comando, con request_id = intencion_id (replay por intencion).
#   ESCRITURAS
#     POST /v1/contratos/{id}/renta           W1 alta de la renta (contrato F06-04 E2 §5 W1)
#   La URL de W1 cuelga de /v1/contratos, pero su handler y su servicio viven fuera de app.contratos (test_299).
# Version: 0.1.0 (F06-04a M2 B1, mandato 56f7f138…)
# ============================================================

from __future__ import annotations

import datetime as dt
import decimal
import uuid
from typing import Any, Callable

from fastapi import Depends, FastAPI
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict

from app.alquileres import alta as w1
from app.alquileres import errores as e
from app.api import errores_http as eh
from app.core.contexto import ContextoOperacion


class _Estricto(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class MarcaAlquilerDto(_Estricto):
    categoria_id: uuid.UUID
    nombre: str | None = None
    row_version: int | None = None


class AltaRentaDto(_Estricto):
    intencion_id: uuid.UUID
    importe: decimal.Decimal
    importe_medio_mes: decimal.Decimal | None = None
    categoria_id: uuid.UUID | None = None
    marca_alquiler: MarcaAlquilerDto | None = None


def _texto(valor: Any) -> Any:
    if isinstance(valor, dict):
        return {k: _texto(v) for k, v in valor.items()}
    if isinstance(valor, (list, tuple)):
        return [_texto(v) for v in valor]
    if isinstance(valor, (uuid.UUID, dt.date, decimal.Decimal)):
        return str(valor)
    return valor


def rechazo(codigo: str, detalle: dict[str, Any] | None = None) -> JSONResponse:
    if e.conocido(codigo):
        status, cuerpo = e.rechazo_http(codigo, detalle)
    else:                                   # rechazos de categoria (RN-14): su propio mapa
        status, cuerpo = eh.rechazo_categoria(codigo, detalle)
    return JSONResponse(_texto(cuerpo), status_code=status)


def registrar(app: FastAPI, *, unidad, owner: Callable[[], uuid.UUID], autorizar, reloj) -> None:
    dep = [Depends(autorizar)]

    @app.post("/v1/contratos/{contrato_id}/renta", dependencies=dep)
    def alta_renta(contrato_id: uuid.UUID, c: AltaRentaDto):
        ctx = ContextoOperacion.de_usuario(owner(), request_id=c.intencion_id)
        marca = None if c.marca_alquiler is None else w1.MarcaAlquiler(
            categoria_id=c.marca_alquiler.categoria_id, nombre=c.marca_alquiler.nombre,
            row_version=c.marca_alquiler.row_version)
        datos = w1.DatosAltaRenta(importe=c.importe, importe_medio_mes=c.importe_medio_mes,
                                  categoria_id=c.categoria_id, marca=marca)
        salida = unidad.ejecutar(ctx, lambda s: w1.alta_renta(s, ctx, contrato_id=contrato_id,
                                                              intencion_id=c.intencion_id, datos=datos, reloj=reloj),
                                 nombre="F06-04a W1 alta_renta")
        if isinstance(salida, w1.Rechazo):
            return rechazo(salida.codigo, salida.detalle)
        return _texto({"contrato_id": salida.contrato_id, "regla_id": salida.regla_id,
                       "previsiones": list(salida.previsiones), "idempotente": salida.idempotente,
                       "categoria_marcada": salida.categoria_marcada, "modificadas": list(salida.modificadas)})
