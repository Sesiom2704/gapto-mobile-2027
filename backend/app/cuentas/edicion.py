# ============================================================
# GAPTO MOBILE 2027
# Fichero: edicion.py
# Ruta: backend/app/cuentas/edicion.py
# Descripcion: O3 · Editar nombre y banco (CONTRATO_F06-UX4_CUENTAS_v0.8 §3; G-CUE-04 y G-CUE-07; AJ-UX4V2-04).
#   - DTO cerrado: `intencion_id`, `row_version`, `nombre?`, `banco_tercero_id?`. Cualquier otro campo (tipo, saldo,
#     naturaleza, capacidades, titularidad, enabled, fecha de cierre...) -> CAMPO_NO_ADMITIDO. Un campo omitido no
#     cambia; `banco_tercero_id: null` explicito no retira el banco (AJ-UX4V2-02) -> BANCO_NO_VALIDO.
#   - Orden en la UdT: lock de la intencion -> REPLAY contra la instantanea sellada (antes que la version: una edicion
#     confirmada reenviada con su version original devuelve su resultado) -> cuenta FOR NO KEY UPDATE (§1; comparte
#     row_version con el writer de capacidades) -> abierta -> row_version -> EFECTIVO: banco no editable (enviado,
#     aunque sea null -> CAMPO_NO_ADMITIDO) -> banco nuevo elegible (G-CUE-04; el banco actual se conserva aunque este
#     desactivado y un O3 de solo nombre no lo comprueba) -> UPDATE con UN solo incremento -> auditoria ACTUALIZAR
#     con la intencion y el resultado sellados. Sin cambios efectivos: ancla de intencion SIN incrementar.
#   - Nada aqui llama a `revertir_movimiento` ni a las ops 15-18 (STOP C; test_377).
# Version: 0.1.0 (F06 0912N, rama ta-cuentas-o1o3)
# ============================================================

from __future__ import annotations

import json
import uuid
from dataclasses import dataclass
from typing import Any

from app.core.unidad_trabajo import SesionMotor
from app.cuentas import comun as cm
from app.repositories import auditoria_repository as auditoria

OPERACION = "O3"
MOTIVO = "F06 UX-4 O3 EDITAR CUENTA"
MOTIVO_SIN_CAMBIOS = "F06 UX-4 O3 EDITAR CUENTA (SIN CAMBIOS)"
CAMPOS = {"intencion_id", "row_version", "nombre", "banco_tercero_id"}
_NADA = object()


@dataclass(frozen=True)
class Peticion:
    intencion_id: uuid.UUID
    row_version: int
    nombre: str | None
    banco: Any                     # _NADA = omitido; uuid = banco elegido; None = null explicito (se rechaza)

    @property
    def envia_banco(self) -> bool:
        return self.banco is not _NADA

    def contenido(self, cuenta_id: uuid.UUID) -> dict[str, Any]:
        return {"cuenta_id": str(cuenta_id), "row_version": self.row_version, "nombre": self.nombre,
                "banco": "OMITIDO" if not self.envia_banco else (None if self.banco is None else str(self.banco))}


def validar(cuerpo: Any) -> Peticion:
    if not isinstance(cuerpo, dict):
        raise cm.Invalido(cm.CAMPO_NO_ADMITIDO)
    extra = set(cuerpo) - CAMPOS
    if extra:
        raise cm.Invalido(cm.CAMPO_NO_ADMITIDO, {"campos": sorted(extra)})
    intencion = cm.uuid_de(cuerpo.get("intencion_id"), cm.CAMPO_NO_ADMITIDO)
    version = cuerpo.get("row_version")
    if isinstance(version, bool) or not isinstance(version, int) or version < 1:
        raise cm.Invalido(cm.VERSION_DESFASADA)
    nombre = cm.nombre(cuerpo["nombre"]) if "nombre" in cuerpo else None
    if "banco_tercero_id" not in cuerpo:
        banco: Any = _NADA
    elif cuerpo["banco_tercero_id"] is None:
        banco = None
    else:
        banco = cm.uuid_de(cuerpo["banco_tercero_id"], cm.BANCO_NO_VALIDO)
    return Peticion(intencion, version, nombre, banco)


def _replay(sesion: SesionMotor, p: Peticion, cuenta_id: uuid.UUID) -> dict[str, Any] | cm.Rechazo | None:
    auditadas = cm.auditorias_de_intencion(sesion, p.intencion_id)
    if not auditadas:
        return None
    propias = [a for a in auditadas if a["tabla"] == cm.TABLA and a["registro_id"] == cuenta_id
               and a["accion"] == auditoria.ACCION_ACTUALIZAR and cm.sellada(a).get("operacion") == OPERACION]
    if len(propias) == 1 and len(auditadas) == 1 and cm.sellada(propias[0]).get("contenido") == p.contenido(cuenta_id):
        return cm.sellada(propias[0])["resultado"]
    return cm.Rechazo(cm.INTENCION_REUTILIZADA)


def editar(sesion: SesionMotor, cuenta_id: uuid.UUID, p: Peticion) -> dict[str, Any] | cm.Rechazo:
    cm.bloquear_identidad(sesion, p.intencion_id)
    previa = _replay(sesion, p, cuenta_id)
    if previa is not None:
        return previa if isinstance(previa, cm.Rechazo) else {"cuenta": previa, "idempotente": True}
    fila = sesion.uno(
        "SELECT tipo, nombre, tercero_gestor_id, enabled, fecha_cierre, row_version FROM gapto.cuentas "
        "WHERE id = %s AND owner_user_id = current_setting('gapto.owner_user_id')::uuid FOR NO KEY UPDATE",
        (cuenta_id,))
    if fila is None:
        return cm.Rechazo(cm.CUENTA_NO_ENCONTRADA)
    tipo, nombre_actual, banco_actual, enabled, cierre, version = fila
    if not enabled or cierre is not None:
        return cm.Rechazo(cm.OPERACION_NO_PERMITIDA_EN_ESTADO)
    if version != p.row_version:
        return cm.Rechazo(cm.VERSION_DESFASADA, {"row_version": version})
    if p.envia_banco:
        if cm.TABLA_TIPOS.get(tipo) is not None and cm.TABLA_TIPOS[tipo].banco == "NO_ADMITE":
            return cm.Rechazo(cm.CAMPO_NO_ADMITIDO, {"campos": ["banco_tercero_id"]})
        if p.banco is None:
            return cm.Rechazo(cm.BANCO_NO_VALIDO, {"motivo": "RETIRAR_NO_ADMITIDO"})
        if p.banco != banco_actual and not cm.banco_elegible(sesion, p.banco):
            return cm.Rechazo(cm.BANCO_NO_VALIDO, {"motivo": "NO_ELEGIBLE"})
    nuevo_nombre = nombre_actual if p.nombre is None else p.nombre
    nuevo_banco = banco_actual if not p.envia_banco else p.banco
    cambia = nuevo_nombre != nombre_actual or nuevo_banco != banco_actual
    antes = cm.ficha(sesion, cuenta_id)
    if cambia:
        sesion.ejecutar("UPDATE gapto.cuentas SET nombre = %s, tercero_gestor_id = %s, row_version = row_version + 1, "
                        "updated_at = now() WHERE id = %s", (nuevo_nombre, nuevo_banco, cuenta_id))
    resultado = cm.ficha(sesion, cuenta_id)
    foto = dict(resultado)
    foto["intencion"] = {"operacion": OPERACION, "contenido": p.contenido(cuenta_id), "resultado": resultado,
                         "sin_cambios": not cambia}
    auditoria.registrar(sesion, tabla=cm.TABLA, registro_id=cuenta_id, accion=auditoria.ACCION_ACTUALIZAR,
                        datos_antes_json=json.dumps(antes, ensure_ascii=False),
                        datos_despues_json=json.dumps(foto, ensure_ascii=False),
                        motivo=MOTIVO if cambia else MOTIVO_SIN_CAMBIOS)
    return {"cuenta": resultado, "idempotente": False}
