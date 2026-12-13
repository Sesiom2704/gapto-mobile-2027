# ============================================================
# GAPTO MOBILE 2027
# Fichero: rutas.py
# Ruta: backend/app/cuentas/rutas.py
# Descripcion: Rutas HTTP de O1 y O3 (0912N). NO EXPUESTAS (mandato 0912N «Exponer nada»): solo se registran si
#   create_app recibe `cuentas_ux4=True`, y create_app_desde_entorno NUNCA lo pasa (no hay variable de entorno). Con
#   el interruptor apagado las rutas no existen (404); guarda de test_376.
#     GET   /v1/cuentas/alta/opciones        tabla de tipos, propuestas de capacidades del alta, bancos elegibles y
#                                             personas del reparto (actor propio y actores de terceros activos)
#     GET   /v1/cuentas/{cuenta_id}/ficha   ficha de la cuenta (la de O1/O3; saldo de partida null = DESCONOCIDO)
#     POST  /v1/cuentas                       O1 (DTO cerrado; rechazo del DTO = 0 filas, sin abrir la UdT)
#     PATCH /v1/cuentas/{cuenta_id}           O3
#   Ninguna ruta borra cuentas (G-CUE-15).
# Version: 0.1.0 (F06 0912N, rama ta-cuentas-o1o3)
# ============================================================

from __future__ import annotations

import uuid
from typing import Any, Callable

from fastapi import Body, Depends, FastAPI
from fastapi.responses import JSONResponse

from app.core.contexto import ContextoOperacion
from app.cuentas import alta, edicion
from app.cuentas import comun as cm
from app.terceros import lecturas as lect_ter

RECHAZOS: dict[str, tuple[int, str]] = {
    cm.CAMPO_NO_ADMITIDO: (422, "Hay datos que no se pueden cambiar aquí."),
    cm.TIPO_CUENTA_NO_VALIDO: (422, "Elige un tipo de cuenta."),
    cm.NOMBRE_NO_VALIDO: (422, "Revisa el nombre."),
    cm.APERTURA_INCOMPLETA: (422, "Indica el saldo de partida y su fecha, o ninguno de los dos."),
    cm.APERTURA_NEGATIVA_NO_PERMITIDA: (422, "Este tipo de cuenta no puede empezar en negativo."),
    cm.IMPORTE_NO_VALIDO: (422, "Revisa el importe."),
    cm.FECHA_NO_VALIDA: (422, "Revisa la fecha."),
    cm.FECHA_FUTURA: (422, "La fecha no puede ser futura."),
    cm.MONEDA_NO_ADMITIDA: (422, "Solo se admiten cuentas en euros."),
    cm.BANCO_NO_VALIDO: (422, "Elige un banco de la lista."),
    cm.PARTICIPACIONES_VACIAS: (422, "Indica de quién es la cuenta."),
    cm.ACTOR_REPETIDO: (422, "Hay una persona repetida en el reparto."),
    cm.PORCENTAJE_NO_VALIDO: (422, "Revisa los porcentajes."),
    cm.PRECISION_NO_VALIDA: (422, "Usa como mucho dos decimales."),
    cm.ACTOR_NO_VALIDO: (422, "Alguna persona del reparto no es válida."),
    cm.PARTICIPACION_PROPIA_REQUERIDA: (422, "Tu parte tiene que figurar en el reparto."),
    cm.SUMA_NO_100: (422, "El reparto tiene que sumar 100 %."),
    cm.CAPACIDAD_NO_VALIDA: (422, "Revisa los usos de la cuenta."),
    cm.CAPACIDAD_NO_EDITABLE: (422, "Ese uso no se puede elegir."),
    cm.INTENCION_REUTILIZADA: (409, "Esta operación ya se registró con otros datos."),
    cm.CUENTA_NO_ENCONTRADA: (404, "No encontramos esa cuenta."),
    cm.OPERACION_NO_PERMITIDA_EN_ESTADO: (409, "Esta cuenta está cerrada o deshabilitada."),
    cm.VERSION_DESFASADA: (409, "La cuenta ha cambiado. Vuelve a abrirla."),
}


def rechazo(codigo: str, detalle: dict | None = None) -> JSONResponse:
    status, mensaje = RECHAZOS.get(codigo, (409, "No se ha podido guardar."))
    cuerpo: dict[str, Any] = {"codigo": codigo, "mensaje": mensaje, "reintentable": False}
    if detalle:
        cuerpo["detalle"] = detalle
    return JSONResponse(cuerpo, status_code=status)


def opciones(sesion) -> dict[str, Any]:
    return {
        "tipos": [{"tipo": k, "naturaleza": t.naturaleza, "computa_liquidez": t.liquidez,
                   "computa_patrimonio": t.patrimonio, "permite_negativo": t.negativo, "banco": t.banco,
                   "capacidades_propuestas": list(alta_propuesta(k))} for k, t in cm.TABLA_TIPOS.items()],
        "bancos": [{"tercero_id": str(b["id"]), "nombre": b["nombre"]}
                   for b in lect_ter.bancos(sesion) if b.get("enabled", True)],
        "actores": actores(sesion),
    }


def actores(sesion) -> list[dict[str, Any]]:
    """Personas que pueden figurar en el reparto (G-CUE-05): el actor propio y los actores de terceros activos del
    owner. Un tercero sin actor no se ofrece (el alta no crea actores; duda D-N-05 del handoff)."""
    with sesion.conexion.cursor() as cur:
        cur.execute(
            "SELECT a.id, a.tercero_id, t.nombre FROM gapto.actores_financieros a "
            "LEFT JOIN gapto.terceros t ON t.id = a.tercero_id "
            "WHERE a.owner_user_id = current_setting('gapto.owner_user_id')::uuid "
            "AND (a.tercero_id IS NULL OR t.enabled) ORDER BY a.tercero_id IS NOT NULL, t.nombre, a.id")
        return [{"actor_id": str(a), "yo": t is None, "nombre": "Tú" if t is None else n} for a, t, n in cur.fetchall()]


def alta_propuesta(tipo: str) -> tuple[str, ...]:
    return cm.PROPUESTAS[tipo]


def registrar(app: FastAPI, *, unidad, owner: Callable[[], uuid.UUID], contexto: Callable[[], ContextoOperacion],
              autorizar, reloj) -> None:
    dep = [Depends(autorizar)]

    @app.get("/v1/cuentas/alta/opciones", dependencies=dep)
    def leer_opciones():
        return unidad.ejecutar(contexto(), opciones, nombre="F06-UX4 cuentas opciones", solo_lectura=True)

    @app.get("/v1/cuentas/{cuenta_id}/ficha", dependencies=dep)
    def leer_ficha(cuenta_id: uuid.UUID):
        salida = unidad.ejecutar(contexto(), lambda s: cm.ficha(s, cuenta_id), nombre="F06-UX4 cuentas ficha",
                                 solo_lectura=True)
        return rechazo(cm.CUENTA_NO_ENCONTRADA) if salida is None else salida

    @app.post("/v1/cuentas", dependencies=dep)
    def crear(cuerpo: dict = Body(...)):
        codigo = alta.rechazo_de_campos(cuerpo)
        if codigo is not None:
            return rechazo(codigo, {"campos": sorted(set(cuerpo) & alta.CAMPOS_TABLA)})
        try:
            peticion = alta.validar(cuerpo)
        except cm.Invalido as exc:
            return rechazo(exc.codigo, exc.detalle)
        ctx = ContextoOperacion.de_usuario(owner(), request_id=peticion.intencion_id)
        salida = unidad.ejecutar(ctx, lambda s: alta.alta(s, peticion, reloj), nombre="F06-UX4 O1 alta de cuenta")
        return rechazo(salida.codigo, salida.detalle) if isinstance(salida, cm.Rechazo) else salida

    @app.patch("/v1/cuentas/{cuenta_id}", dependencies=dep)
    def editar(cuenta_id: uuid.UUID, cuerpo: dict = Body(...)):
        try:
            peticion = edicion.validar(cuerpo)
        except cm.Invalido as exc:
            return rechazo(exc.codigo, exc.detalle)
        ctx = ContextoOperacion.de_usuario(owner(), request_id=peticion.intencion_id)
        salida = unidad.ejecutar(ctx, lambda s: edicion.editar(s, cuenta_id, peticion),
                                 nombre="F06-UX4 O3 editar cuenta")
        return rechazo(salida.codigo, salida.detalle) if isinstance(salida, cm.Rechazo) else salida
