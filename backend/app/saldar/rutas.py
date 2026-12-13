# ============================================================
# GAPTO MOBILE 2027
# Fichero: rutas.py
# Ruta: backend/app/saldar/rutas.py
# Descripcion: Saldar · superficie HTTP (contrato tanda A §A2.1, R-A2-09). EXPOSICION BLOQUEADA: este modulo solo se
#   registra si create_app recibe `saldar_a2=True`, y create_app_desde_entorno NUNCA lo pasa (no hay variable de
#   entorno). Con el interruptor apagado las dos rutas no existen (404) y ninguna otra ruta llama al writer (guarda
#   estructural de test_375). Un 404 por interruptor NO cierra #132: la habilitacion exige las 9 condiciones del
#   dictamen §3.6 y el registro expreso del criterio de salida de #132.
#     GET  /v1/terceros/{tercero_id}/saldar   lectura: elegible conocido, posiciones en orden de negocio, excluidas
#                                              con motivo y `estado` nominal de C-03 (misma funcion de elegibilidad
#                                              que el writer)
#     POST /v1/terceros/{tercero_id}/saldar   writer (MANUAL; ANTIGUEDAD -> rechazo tipado, R-A2-07b caso B)
# Version: 0.1.0 (F06 0912L tanda A · A2)
# Version: 0.1.1 (S-AUD-1 F2 · B2 · STOP-10, AJ-C33-09): solo la descripcion de la lectura (estado nominal C-03).
# Version: 0.1.2 (S-AUD-1 F2 · B2 · S-B2-02, decision 13q-4): FECHA_NO_VALIDA -> 422 «Revisa la fecha.».
# ============================================================

from __future__ import annotations

import dataclasses
import uuid
from typing import Any, Callable

from fastapi import Body, Depends, FastAPI
from fastapi.responses import JSONResponse

from app.api.errores_http import rechazo_integracion
from app.api.ejecucion_registro import CODIGO_CUENTA_SIN_CAPACIDAD, con_rechazo_capacidad
from app.core.contexto import ContextoOperacion
from app.patrimonio.rutas import _texto
from app.saldar import escritor
from app.saldar import reparto as rp

RECHAZOS: dict[str, tuple[int, str]] = {
    escritor.TERCERO_NO_ENCONTRADO: (404, "No encontramos a esa persona."),
    escritor.MODO_ANTIGUEDAD_NO_DISPONIBLE: (409, "Por ahora elige tú qué deudas salda este cobro."),
    escritor.POSICION_NO_ELEGIBLE: (409, "Alguna de las deudas elegidas ya no se puede saldar aquí."),
    escritor.CUENTA_REPARTO_DISTINTO: (409, "Esa cuenta no es de las mismas personas que el dinero que te deben."),
    escritor.FECHA_FUTURA: (422, "La fecha no puede ser futura."),
    escritor.IDENTIDAD_REUTILIZADA: (409, "Esta operación ya se registró con otros datos."),
    rp.MODO_NO_VALIDO: (422, "Revisa el modo."),
    rp.CAMPO_NO_ADMITIDO: (422, "Hay datos que no corresponden a este modo."),
    rp.SELECCION_VACIA: (422, "Elige al menos una deuda."),
    rp.SELECCION_DUPLICADA: (422, "Has elegido la misma deuda dos veces."),
    rp.IMPORTE_NO_VALIDO: (422, "Revisa el importe."),
    rp.FECHA_NO_VALIDA: (422, "Revisa la fecha."),
    rp.EXCESO: (409, "El importe supera lo que te deben en lo elegido. No se ha guardado nada."),
}


def rechazo(codigo: str, detalle: dict | None = None) -> JSONResponse:
    if codigo == CODIGO_CUENTA_SIN_CAPACIDAD:                     # mismo texto que el cobro unitario (B3)
        status, cuerpo = rechazo_integracion(codigo, detalle)
        return JSONResponse(cuerpo, status_code=status)
    status, mensaje = RECHAZOS.get(codigo, (409, "No se ha podido guardar."))
    cuerpo: dict[str, Any] = {"codigo": codigo, "mensaje": mensaje, "reintentable": False}
    if detalle:
        cuerpo["detalle"] = _texto(detalle)
    return JSONResponse(cuerpo, status_code=status)


def registrar(app: FastAPI, *, unidad, owner: Callable[[], uuid.UUID], contexto: Callable[[], ContextoOperacion],
              autorizar, reloj) -> None:
    dep = [Depends(autorizar)]

    @app.get("/v1/terceros/{tercero_id}/saldar", dependencies=dep)
    def leer_saldar(tercero_id: uuid.UUID):
        salida = unidad.ejecutar(contexto(), lambda s: escritor.leer(s, tercero_id), nombre="F06-M2 saldar lectura",
                                 solo_lectura=True)
        return rechazo(escritor.TERCERO_NO_ENCONTRADO) if salida is None else salida

    @app.post("/v1/terceros/{tercero_id}/saldar", dependencies=dep)
    def saldar(tercero_id: uuid.UUID, cuerpo: dict = Body(...)):
        try:
            peticion = rp.validar(cuerpo)
        except rp.DTOInvalido as exc:
            return rechazo(exc.codigo, exc.detalle)
        except (KeyError, ValueError, TypeError):
            return rechazo(rp.IMPORTE_NO_VALIDO if "importe" not in cuerpo else rp.CAMPO_NO_ADMITIDO)
        ctx = ContextoOperacion.de_usuario(owner(), request_id=peticion.intencion_id)
        operacion = con_rechazo_capacidad(lambda s: escritor.saldar(s, ctx, tercero_id, peticion, reloj),
                                          escritor.Rechazo)
        salida = unidad.ejecutar(ctx, operacion, nombre="F06-M2 saldar")
        if isinstance(salida, escritor.Rechazo):
            return rechazo(salida.codigo, salida.detalle)
        return _texto(dataclasses.asdict(salida))
