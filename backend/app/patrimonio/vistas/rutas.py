# ============================================================
# GAPTO MOBILE 2027
# Fichero: rutas.py
# Ruta: backend/app/patrimonio/vistas/rutas.py
# Descripcion: Rutas HTTP de las vistas patrimoniales F06-06 y de la seccion E «Mis deudas» (contrato tanda A §A3; API
#   DE INTEGRACION, PENDIENTE DE CONSOLIDACION F10), registradas por `create_app` con UNA llamada; ninguna ruta
#   existente cambia.
#   Lecturas (GET), cada una en UNA transaccion REPEATABLE READ READ ONLY (foto, §A3.2 bis) con un solo «hoy»:
#     GET /v1/patrimonio/neto?fecha=                         L-PAT-A
#     GET /v1/patrimonio/viviendas-relacionadas?fecha=       L-PAT-VIV-SIN-PROP (1217i PAT, ficha 04)
#     GET /v1/patrimonio/te-deben                            L-PAT-F
#     GET /v1/patrimonio/flujos?desde=&hasta=&propiedad_id=  L-PAT-B (hasta EXCLUSIVA)
#     GET /v1/patrimonio/ocupacion?desde=&hasta=&propiedad_id=  L-PAT-C (hasta EXCLUSIVA)
#     GET /v1/patrimonio/series?desde=&hasta=&propiedad_id=  L-PAT-E (meses de desde a hasta, incluidos)
#     GET /v1/patrimonio/resumen?desde=&hasta=               A + F + B + C en UNA sola foto (pantalla Inicio PAT)
#     GET /v1/financiaciones                                 L-FIN-LIST (E1, E2, E5)
#     GET /v1/financiaciones/{financiacion_id}               L-FIN-ID (E8-E12)
#   Escrituras (POST, intencion_id = request_id de la unidad):
#     POST /v1/financiaciones/{financiacion_id}/banco-nombre W-E11
#     POST /v1/financiaciones/{financiacion_id}/cuenta-cargo W-E13
#   W-E9 (pagar deslizando) reutiliza POST /v1/hipotecas/{id}/cuotas/{n}/pago sin cambios de servidor.
#   `rentas_04a` (flag de exposicion de rentas, A1 C-07): sin el, las posiciones de renta existen pero se excluyen con
#   motivo y el total se marca no exhaustivo.
# Version: 0.1.0 (F06 0912L tanda A · A3)
# Version: 0.2.0 (F06 S-AUD-1 fase 2 · B3 · STOP-B3-N1; decision 13q-1): PERIODO_INVALIDO y SERIE_DEMASIADO_LARGA
#   responden su 422 tipado (antes 500 INTERNO: el `except ValueError` exterior nunca actuaba porque la UdT envuelve la
#   excepcion). La traduccion se hace dentro de la operacion de Patrimonio; la UdT y clasificacion_errores no cambian.
# Version: 0.3.0 (F06 1217i PAT · ficha 04): ruta de solo lectura viviendas-relacionadas; ninguna ruta existente cambia.
# ============================================================

from __future__ import annotations

import dataclasses
import datetime as dt
import uuid
from typing import Any, Callable

from fastapi import Depends, FastAPI
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field

from app.comun.fecha_funcional import hoy_owner
from app.core.contexto import ContextoOperacion
from app.patrimonio import cuenta_cargo, financiacion_edicion
from app.patrimonio.completitud import Rechazo
from app.patrimonio.rutas import _texto
from app.patrimonio.rutas_b3 import RECHAZOS as RECHAZOS_B3
from app.patrimonio.vistas import financiaciones, flujos, ocupacion, series, stocks, te_deben
from app.patrimonio.vistas import viviendas_relacionadas as viviendas_relacionadas_

RECHAZOS: dict[str, tuple[int, str]] = {
    financiacion_edicion.NOMBRE_VACIO: (422, "Escribe un nombre."),
    financiacion_edicion.NOMBRE_DEMASIADO_LARGO: (422, "El nombre es demasiado largo (máximo 160 caracteres)."),
    financiacion_edicion.FINANCIADOR_NO_ELEGIBLE: (422, "Ese banco no se puede usar para esta deuda."),
    cuenta_cargo.SIN_CUOTAS: (409, "No queda ninguna cuota pendiente que se pueda cambiar."),
    cuenta_cargo.CUENTA_NO_VALIDA: (422, "Esa cuenta no se puede usar para pagar estas cuotas."),
    cuenta_cargo.CAMBIO_CONCURRENTE: (409, "El calendario ha cambiado mientras guardabas. Vuelve a cargarlo."),
    "OPERACION_NO_PERMITIDA_EN_ESTADO": (409, "Esta deuda está terminada."),
    "PERIODO_INVALIDO": (422, "Revisa el periodo."),
    "SERIE_DEMASIADO_LARGA": (422, "Elige un periodo de como mucho 36 meses."),
    "VERSION_DESFASADA": (409, "La deuda ha cambiado desde que la abriste. Vuelve a cargarla."),
}


VALIDACION_PERIODO = frozenset({"PERIODO_INVALIDO", "SERIE_DEMASIADO_LARGA"})


@dataclasses.dataclass(frozen=True)
class _Invalido:
    """Validacion del periodo fallida dentro de la foto (STOP-B3-N1, 13q-1): la ruta responde el 422 tipado."""
    codigo: str


def rechazo(codigo: str, detalle: dict | None = None) -> JSONResponse:
    status, mensaje = RECHAZOS.get(codigo) or RECHAZOS_B3.get(codigo, (409, "No se ha podido guardar."))
    cuerpo: dict[str, Any] = {"codigo": codigo, "mensaje": mensaje, "reintentable": False}
    if detalle:
        cuerpo["detalle"] = _texto(detalle)
    return JSONResponse(cuerpo, status_code=status)


class BancoNombre(BaseModel):
    model_config = ConfigDict(extra="forbid")
    intencion_id: uuid.UUID
    row_version: int = Field(ge=1)
    nombre: str | None = None
    banco_tercero_id: uuid.UUID | None = None


class CuentaCargo(BaseModel):
    model_config = ConfigDict(extra="forbid")
    intencion_id: uuid.UUID
    row_version: int = Field(ge=1)
    desde_cuota: int = Field(ge=1)
    cuenta_id: uuid.UUID


def registrar(app: FastAPI, *, unidad, owner: Callable[[], uuid.UUID], contexto: Callable[[], ContextoOperacion],
              autorizar, reloj, rentas_04a: bool = False) -> None:
    dep = [Depends(autorizar)]

    def _foto(nombre: str, operacion) -> Any:
        """Una pantalla = una foto REPEATABLE READ READ ONLY y un solo «hoy» (§A3.2 bis)."""
        def leer(s):
            # STOP-B3-N1 (13q-1): la validacion del periodo (PERIODO_INVALIDO, SERIE_DEMASIADO_LARGA) depende de «hoy»
            # y ocurre DENTRO de la foto. La UdT convierte cualquier excepcion en ErrorMotor INTERNO (500), asi que se
            # traduce aqui, en la operacion de Patrimonio, a un valor tipado; la UdT y su clasificacion no cambian.
            # Solo los codigos del contrato de error de esta ruta; cualquier otro ValueError sigue su camino.
            try:
                return operacion(s, hoy_owner(s, reloj))
            except ValueError as exc:
                if str(exc) in VALIDACION_PERIODO:
                    return _Invalido(str(exc))
                raise
        salida = unidad.ejecutar(contexto(), leer, nombre=f"F06-06 {nombre}", solo_lectura=True, foto=True)
        if isinstance(salida, _Invalido):
            return rechazo(salida.codigo)
        if salida is None:
            return rechazo("AGREGADO_NO_ENCONTRADO")
        return _texto(salida)

    def _comando(nombre: str, intencion_id: uuid.UUID, operacion) -> Any:
        ctx = ContextoOperacion.de_usuario(owner(), request_id=intencion_id)
        salida = unidad.ejecutar(ctx, operacion, nombre=f"F06-06 {nombre}")
        if isinstance(salida, Rechazo):
            return rechazo(salida.codigo, salida.detalle)
        return _texto(dataclasses.asdict(salida))

    @app.get("/v1/patrimonio/neto", dependencies=dep)
    def neto(fecha: dt.date | None = None):
        return _foto("L-PAT-A", lambda s, hoy: stocks.neto(s, fecha or hoy, hoy, rentas_expuestas=rentas_04a))

    @app.get("/v1/patrimonio/viviendas-relacionadas", dependencies=dep)
    def viviendas_relacionadas(fecha: dt.date | None = None):
        return _foto("L-PAT-VIV-SIN-PROP", lambda s, hoy: viviendas_relacionadas_.leer(s, fecha or hoy, hoy))

    @app.get("/v1/patrimonio/te-deben", dependencies=dep)
    def te_deben_y_debes():
        return _foto("L-PAT-F", lambda s, hoy: te_deben.leer(s, hoy, rentas_expuestas=rentas_04a))

    @app.get("/v1/patrimonio/flujos", dependencies=dep)
    def flujos_periodo(desde: dt.date, hasta: dt.date, propiedad_id: uuid.UUID | None = None):
        return _foto("L-PAT-B", lambda s, hoy: flujos.leer(s, desde, hasta, hoy, propiedad_id))

    @app.get("/v1/patrimonio/ocupacion", dependencies=dep)
    def ocupacion_periodo(desde: dt.date, hasta: dt.date, propiedad_id: uuid.UUID | None = None):
        return _foto("L-PAT-C", lambda s, hoy: ocupacion.leer(s, desde, hasta, hoy, propiedad_id))

    @app.get("/v1/patrimonio/series", dependencies=dep)
    def series_calculadas(desde: dt.date, hasta: dt.date, propiedad_id: uuid.UUID | None = None):
        return _foto("L-PAT-E", lambda s, hoy: series.leer(s, desde, hasta, hoy, rentas_expuestas=rentas_04a,
                                                            propiedad_id=propiedad_id))

    @app.get("/v1/patrimonio/resumen", dependencies=dep)
    def resumen(desde: dt.date, hasta: dt.date):
        def leer(s, hoy):
            return {"hoy": str(hoy),
                    "neto": stocks.neto(s, hoy, hoy, rentas_expuestas=rentas_04a),
                    "te_deben": te_deben.leer(s, hoy, rentas_expuestas=rentas_04a),
                    "flujos": flujos.leer(s, desde, hasta, hoy),
                    "ocupacion": ocupacion.leer(s, desde, hasta, hoy)}
        return _foto("PAT resumen", leer)

    @app.get("/v1/financiaciones", dependencies=dep)
    def listar_financiaciones():
        return _foto("L-FIN-LIST", lambda s, hoy: financiaciones.listar(s, hoy))

    @app.get("/v1/financiaciones/{financiacion_id}", dependencies=dep)
    def ficha_financiacion(financiacion_id: uuid.UUID):
        return _foto("L-FIN-ID", lambda s, hoy: financiaciones.ficha(s, financiacion_id, hoy))

    @app.post("/v1/financiaciones/{financiacion_id}/banco-nombre", dependencies=dep)
    def banco_nombre(financiacion_id: uuid.UUID, c: BancoNombre):
        return _comando("W-E11", c.intencion_id, lambda s: financiacion_edicion.editar(
            s, financiacion_id=financiacion_id, intencion_id=c.intencion_id, row_version=c.row_version,
            nombre=c.nombre, banco_tercero_id=c.banco_tercero_id))

    @app.post("/v1/financiaciones/{financiacion_id}/cuenta-cargo", dependencies=dep)
    def cuenta_de_cargo(financiacion_id: uuid.UUID, c: CuentaCargo):
        return _comando("W-E13", c.intencion_id, lambda s: cuenta_cargo.cambiar(
            s, financiacion_id=financiacion_id, intencion_id=c.intencion_id, row_version=c.row_version,
            desde_cuota=c.desde_cuota, cuenta_id=c.cuenta_id))

