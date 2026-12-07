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
#     POST /v1/alquileres/cobro               W2/W3 cobro de una renta (contrato F06-04 E2 §5 W2/W3)
#     POST /v1/alquileres/perdon              W4 perdonar lo que falta (contrato F06-04 E2 §5 W4)
#     POST /v1/alquileres/prorroga            W5 prorrogar el contrato con renta (contrato F06-04 E2 §5 W5; enmienda RN-02)
#     POST /v1/alquileres/terminacion         W6 terminar el contrato con renta (contrato F06-04 E2 §5 W6; A2-05)
#   La URL de W1 cuelga de /v1/contratos, pero su handler y su servicio viven fuera de app.contratos (test_299).
# Version: 0.6.0 (F06-04a M3, mandato 0e9c3045…, contrato v0.4 §2, §4 y §9.7): lecturas de rentas (sin escritura), solo
#   registradas con el flag de exposicion (rentas_04a; en uvicorn, GAPTO_RENTAS_04A=1 en el laboratorio):
#     GET /v1/alquileres/estado                         sonda del cliente: {"rentas": true}
#     GET /v1/contratos/{id}/renta                      L-REN-01
#     GET /v1/previsiones/{id}/cobro-renta/admision     L-REN-03 (nucleo comun de W2/W3)
#     GET /v1/alquileres/tareas                         L1
#     GET /v1/cuentas/{id}/reparto?fecha=               L-CTA
#   y la ampliacion aditiva L-ACT (`actores`) de la respuesta de W2/W3. W1-W6 no cambian de semantica.
# Version: 0.5.0 (F06-04a M2 W5, enmienda RN-02 b43fa0c7…): POST /v1/alquileres/prorroga (W5).
#   0.4.0 (F06-04a M2 B8, mandato 56f7f138…): POST /v1/alquileres/terminacion (W6).
#   0.3.0 (F06-04a M2 B4, mandato 56f7f138…): POST /v1/alquileres/perdon (W4).
#   0.2.0 (F06-04a M2 B3, mandato 56f7f138…): POST /v1/alquileres/cobro (W2/W3). Sin atribucion en el DTO
#   (R-07); las obligaciones con los cotitulares las declara el cliente y el servidor las recalcula (P-4).
#   0.1.0 (F06-04a M2 B1)
# ============================================================

from __future__ import annotations

import datetime as dt
import decimal
import uuid
from typing import Any, Callable

from fastapi import Depends, FastAPI, Query
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict

from app.alquileres import alta as w1
from app.alquileres import cobro as w2
from app.alquileres import perdon as w4
from app.alquileres import prorroga as w5
from app.alquileres import terminacion as w6
from app.alquileres import actores as act
from app.alquileres import errores as e
from app.alquileres import lecturas as lect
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


class ObligacionDto(_Estricto):
    actor_id: uuid.UUID
    importe: decimal.Decimal


class CobroRentaDto(_Estricto):
    intencion_id: uuid.UUID
    contrato_id: uuid.UUID
    prevision_id: uuid.UUID
    prevision_row_version: int
    cuenta_id: uuid.UUID
    fecha_cobro: dt.date
    importe: decimal.Decimal
    obligaciones: list[ObligacionDto] = []


class PerdonRentaDto(_Estricto):
    intencion_id: uuid.UUID
    contrato_id: uuid.UUID
    prevision_id: uuid.UUID
    prevision_row_version: int
    motivo: str | None = None


class ProrrogaRentaDto(_Estricto):
    intencion_id: uuid.UUID
    contrato_id: uuid.UUID
    nueva_fecha_fin: dt.date | None = None
    motivo: str | None = None


class TerminacionRentaDto(_Estricto):
    intencion_id: uuid.UUID
    contrato_id: uuid.UUID
    fecha_fin_real: dt.date
    motivo: str | None = None
    confirmada: bool = False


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

    def _lectura(nombre: str, operacion, *, codigo_404: str = e.AGREGADO_NO_ENCONTRADO):
        ctx = ContextoOperacion.de_usuario(owner(), request_id=uuid.uuid4())
        salida = unidad.ejecutar(ctx, operacion, nombre=f"F06-04a M3 {nombre}")
        if salida is None:                              # ajeno = inexistente: mismo HTTP, codigo, mensaje y detalle
            return JSONResponse({"codigo": codigo_404, "mensaje": "No encontrado.", "reintentable": False},
                                status_code=404)
        return _texto(salida)

    # ---------------------------------------------------------------- M3: lecturas (sin escritura)
    @app.get("/v1/alquileres/estado", dependencies=dep)
    def estado_rentas():
        return {"rentas": True}

    @app.get("/v1/contratos/{contrato_id}/renta", dependencies=dep)
    def renta_de_contrato(contrato_id: uuid.UUID):
        return _lectura("L-REN-01", lambda s: lect.renta_de_contrato(s, contrato_id, reloj))

    @app.get("/v1/previsiones/{prevision_id}/cobro-renta/admision", dependencies=dep)
    def admision_cobro(prevision_id: uuid.UUID):
        return _lectura("L-REN-03", lambda s: lect.admision_cobro(s, prevision_id, reloj))

    @app.get("/v1/alquileres/tareas", dependencies=dep)
    def tareas_alquiler():
        return _lectura("L1", lambda s: lect.tareas(s, reloj))

    @app.get("/v1/cuentas/{cuenta_id}/reparto", dependencies=dep)
    def reparto_cuenta(cuenta_id: uuid.UUID, fecha: dt.date = Query(...)):
        return _lectura("L-CTA", lambda s: lect.reparto_cuenta(s, cuenta_id, fecha), codigo_404=e.CUENTA_DESCONOCIDA)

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

    @app.post("/v1/alquileres/cobro", dependencies=dep)
    def cobro_renta(c: CobroRentaDto):
        ctx = ContextoOperacion.de_usuario(owner(), request_id=c.intencion_id)
        datos = w2.DatosCobro(contrato_id=c.contrato_id, prevision_id=c.prevision_id,
                              prevision_row_version=c.prevision_row_version, cuenta_id=c.cuenta_id,
                              fecha_cobro=c.fecha_cobro, importe=c.importe,
                              obligaciones=tuple(w2.ObligacionDeclarada(o.actor_id, o.importe) for o in c.obligaciones))
        def operacion(s):
            r = w2.cobrar_renta(s, ctx, intencion_id=c.intencion_id, datos=datos, reloj=reloj)
            if isinstance(r, w2.Rechazo):
                return r, []
            # L-ACT (M3): actores del cobro visible, lectura en la MISMA transaccion (no cambia la escritura)
            return r, act.actores_vista(s, [a for a, _ in r.atribuciones] + [a for a, _ in r.obligaciones])

        salida, actores = unidad.ejecutar(ctx, operacion, nombre="F06-04a W2/W3 cobrar_renta")
        if isinstance(salida, w2.Rechazo):
            return rechazo(salida.codigo, salida.detalle)
        return _texto({"hecho_id": salida.hecho_id, "prevision_id": salida.prevision_id, "modo": salida.modo,
                       "idempotente": salida.idempotente,
                       "atribuciones": [{"actor_id": a, "importe": v} for a, v in salida.atribuciones],
                       "obligaciones": [{"actor_id": a, "importe": v} for a, v in salida.obligaciones],
                       "actores": actores})

    @app.post("/v1/alquileres/perdon", dependencies=dep)
    def perdon_renta(c: PerdonRentaDto):
        ctx = ContextoOperacion.de_usuario(owner(), request_id=c.intencion_id)
        datos = w4.DatosPerdon(contrato_id=c.contrato_id, prevision_id=c.prevision_id,
                               prevision_row_version=c.prevision_row_version, motivo=c.motivo)
        salida = unidad.ejecutar(ctx, lambda s: w4.perdonar(s, ctx, intencion_id=c.intencion_id, datos=datos),
                                 nombre="F06-04a W4 perdonar")
        if isinstance(salida, w4.Rechazo):
            return rechazo(salida.codigo, salida.detalle)
        return _texto({"prevision_id": salida.prevision_id, "estado": salida.estado,
                       "idempotente": salida.idempotente})

    @app.post("/v1/alquileres/prorroga", dependencies=dep)
    def prorroga_renta(c: ProrrogaRentaDto):
        ctx = ContextoOperacion.de_usuario(owner(), request_id=c.intencion_id)
        datos = w5.DatosProrroga(nueva_fecha_fin=c.nueva_fecha_fin, motivo=c.motivo)
        salida = unidad.ejecutar(ctx, lambda s: w5.prorrogar(s, ctx, contrato_id=c.contrato_id,
                                                             intencion_id=c.intencion_id, datos=datos),
                                 nombre="F06-04a W5 prorrogar")
        if isinstance(salida, w5.Rechazo):
            return rechazo(salida.codigo, salida.detalle)
        return _texto({"contrato_id": salida.contrato_id, "regla_id": salida.regla_id,
                       "fecha_fin_prevista": salida.fecha_fin_prevista, "rama": salida.rama,
                       "completada": salida.completada, "complementaria": salida.complementaria,
                       "nuevas": list(salida.nuevas), "idempotente": salida.idempotente,
                       "modificadas": list(salida.modificadas)})

    @app.post("/v1/alquileres/terminacion", dependencies=dep)
    def terminacion_renta(c: TerminacionRentaDto):
        ctx = ContextoOperacion.de_usuario(owner(), request_id=c.intencion_id)
        datos = w6.DatosTerminacion(fecha_fin_real=c.fecha_fin_real, motivo=c.motivo, confirmada=c.confirmada)
        salida = unidad.ejecutar(ctx, lambda s: w6.terminar(s, ctx, contrato_id=c.contrato_id,
                                                            intencion_id=c.intencion_id, datos=datos, reloj=reloj),
                                 nombre="F06-04a W6 terminar")
        if isinstance(salida, w6.Rechazo):
            return rechazo(salida.codigo, salida.detalle)
        return _texto({"contrato_id": salida.contrato_id, "regla_id": salida.regla_id,
                       "fecha_fin_real": salida.fecha_fin_real, "canceladas": list(salida.canceladas),
                       "idempotente": salida.idempotente, "modificadas": list(salida.modificadas)})

