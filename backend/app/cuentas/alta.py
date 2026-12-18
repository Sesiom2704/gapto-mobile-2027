# ============================================================
# GAPTO MOBILE 2027
# Fichero: alta.py
# Ruta: backend/app/cuentas/alta.py
# Descripcion: O1 · Alta de cuenta (CONTRATO_F06-UX4_CUENTAS_v0.8 §1-§2; G-CUE-01..06; idempotencia AJ-UX4-06.5 y
#   AJ-UX4V2-03; atomicidad AJ-UX4-06.6). Primer escritor de `cuentas` y `cuenta_participaciones` del backend.
#   - DTO cerrado (`validar`): campos de la tabla de tipos (`naturaleza`, `computa_*`, `permite_negativo`) y cualquier
#     otro no previsto -> CAMPO_NO_ADMITIDO (nunca se ignoran). Composicion completa con un rechazo tipado por caso
#     (G-CUE-05): lista vacia, actor repetido, % <= 0, precision (2 decimales en %, escala de la columna en importes),
#     moneda distinta de la del owner, saldo/fecha a medias (APERTURA_INCOMPLETA), negativo fuera de CREDITO.
#   - En la UdT, en este orden: lock de la identidad derivada (uuid5 de la intencion) -> replay contra la instantanea
#     SELLADA en la auditoria CREAR (filtrada por accion; nunca contra el estado actual) -> fecha (hoy_owner; futura
#     -> FECHA_FUTURA, la regla L-01b de `vigente_desde` de titularidad) -> actores del owner y self obligatorio ->
#     banco (G-CUE-04, FOR SHARE) -> INSERT de la cuenta (atributos de TABLA_TIPOS, fijados por el servidor) ->
#     participaciones (uuid5; `vigente_desde` = fecha de apertura o, sin saldo, fecha de alta: 10g-3) -> capacidades
#     confirmadas por el WRITER UNICO (`capacidades.servicio.cambiar`) -> auditoria CREAR con la intencion y el
#     resultado sellados. Sin movimientos: la apertura no es un movimiento.
#   - Una intencion ya usada en OTRO comando -> INTENCION_REUTILIZADA (409); misma intencion y otro contenido -> 409.
#   - Nada aqui llama a `revertir_movimiento` ni a las ops 15-18 (STOP C; test_377).
# Version: 0.1.0 (F06 0912N, rama ta-cuentas-o1o3)
# ============================================================

from __future__ import annotations

import datetime as dt
import json
import uuid
from dataclasses import dataclass
from decimal import Decimal
from typing import Any

from app.capacidades import servicio as serv_cap
from app.comun.fecha_funcional import Reloj, hoy_owner, reloj_sistema
from app.core.unidad_trabajo import SesionMotor
from app.cuentas import comun as cm
from app.repositories import auditoria_repository as auditoria

OPERACION = "O1"
MOTIVO = "F06 UX-4 O1 ALTA DE CUENTA"
CAMPOS = {"intencion_id", "nombre", "tipo", "banco_tercero_id", "saldo_apertura", "fecha_apertura", "moneda",
          "participaciones", "capacidades"}
CAMPOS_TABLA = {"naturaleza", "computa_liquidez", "computa_patrimonio", "permite_negativo"}


@dataclass(frozen=True)
class Parte:
    actor_id: uuid.UUID
    porcentaje: Decimal


@dataclass(frozen=True)
class Peticion:
    intencion_id: uuid.UUID
    nombre: str
    tipo: str
    banco: uuid.UUID | None
    saldo: Decimal | None
    fecha: dt.date | None
    partes: tuple[Parte, ...]
    capacidades: tuple[str, ...]

    def contenido(self) -> dict[str, Any]:
        """Contenido normalizado COMPLETO (AJ-UX4V2-03): escala fija, ISO, partes por actor y capacidades ordenadas."""
        return {
            "nombre": self.nombre, "tipo": self.tipo, "banco": None if self.banco is None else str(self.banco),
            "saldo_apertura": None if self.saldo is None else cm.canon_importe(self.saldo),
            "fecha_apertura": None if self.fecha is None else self.fecha.isoformat(), "moneda": cm.MONEDA,
            "participaciones": [[str(p.actor_id), cm.canon_porcentaje(p.porcentaje)] for p in self.partes],
            "capacidades": list(self.capacidades),
        }


def cuenta_id_de(intencion_id: uuid.UUID) -> uuid.UUID:
    return uuid.uuid5(cm.NS, f"cuenta:{intencion_id}")


def participacion_id_de(intencion_id: uuid.UUID, actor_id: uuid.UUID) -> uuid.UUID:
    return uuid.uuid5(cm.NS, f"participacion:{intencion_id}:{actor_id}")


# ------------------------------------------------------------------ DTO
def validar(cuerpo: Any) -> Peticion:
    if not isinstance(cuerpo, dict):
        raise cm.Invalido(cm.CAMPO_NO_ADMITIDO)
    extra = set(cuerpo) - CAMPOS
    if extra:                                                   # §1: nunca se ignoran en silencio
        raise cm.Invalido(cm.CAMPO_NO_ADMITIDO, {"campos": sorted(extra)})
    intencion = cm.uuid_de(cuerpo.get("intencion_id"), cm.CAMPO_NO_ADMITIDO)
    tipo = cuerpo.get("tipo")
    if tipo not in cm.TABLA_TIPOS:
        raise cm.Invalido(cm.TIPO_CUENTA_NO_VALIDO)
    nombre = cm.nombre(cuerpo.get("nombre"))
    if cuerpo.get("moneda", cm.MONEDA) != cm.MONEDA:
        raise cm.Invalido(cm.MONEDA_NO_ADMITIDA)
    # G-CUE-02: saldo y fecha, los dos o ninguno
    hay_saldo, hay_fecha = cuerpo.get("saldo_apertura") is not None, cuerpo.get("fecha_apertura") is not None
    if hay_saldo != hay_fecha:
        raise cm.Invalido(cm.APERTURA_INCOMPLETA)
    saldo = fecha = None
    if hay_saldo:
        saldo = cm.decimal_con_escala(cuerpo["saldo_apertura"], cm.ESCALA_IMPORTE, cm.IMPORTE_NO_VALIDO)
        try:
            fecha = dt.date.fromisoformat(str(cuerpo["fecha_apertura"]))
        except ValueError as exc:
            raise cm.Invalido(cm.FECHA_NO_VALIDA) from exc
        if saldo < 0 and not cm.TABLA_TIPOS[tipo].negativo:     # G-CUE-03
            raise cm.Invalido(cm.APERTURA_NEGATIVA_NO_PERMITIDA)
    # G-CUE-04: forma del banco (la elegibilidad se comprueba en la UdT)
    banco_crudo = cuerpo.get("banco_tercero_id")
    if cm.TABLA_TIPOS[tipo].banco == "NO_ADMITE":
        if "banco_tercero_id" in cuerpo:
            raise cm.Invalido(cm.BANCO_NO_VALIDO, {"motivo": "NO_ADMITIDO_EN_EFECTIVO"})
        banco = None
    else:
        if banco_crudo is None:
            raise cm.Invalido(cm.BANCO_NO_VALIDO, {"motivo": "OBLIGATORIO"})
        banco = cm.uuid_de(banco_crudo, cm.BANCO_NO_VALIDO)
    # G-CUE-05: composicion (forma; owner y self en la UdT)
    crudas = cuerpo.get("participaciones")
    if not isinstance(crudas, list) or not crudas:
        raise cm.Invalido(cm.PARTICIPACIONES_VACIAS)
    partes: dict[uuid.UUID, Decimal] = {}
    for x in crudas:
        if not isinstance(x, dict) or set(x) - {"actor_id", "porcentaje"}:
            raise cm.Invalido(cm.CAMPO_NO_ADMITIDO, {"campos": ["participaciones"]})
        actor = cm.uuid_de(x.get("actor_id"), cm.ACTOR_NO_VALIDO)
        if actor in partes:
            raise cm.Invalido(cm.ACTOR_REPETIDO)
        pct = cm.decimal_con_escala(x.get("porcentaje"), cm.ESCALA_PORCENTAJE, cm.PORCENTAJE_NO_VALIDO)
        if pct <= 0:
            raise cm.Invalido(cm.PORCENTAJE_NO_VALIDO)
        partes[actor] = pct
    if sum(partes.values(), Decimal(0)) != cm.CIEN:
        raise cm.Invalido(cm.SUMA_NO_100)
    # G-CUE-06: capacidades confirmadas
    caps = cuerpo.get("capacidades", [])
    if not isinstance(caps, list) or any(not isinstance(c, str) for c in caps):
        raise cm.Invalido(cm.CAPACIDAD_NO_VALIDA)
    for c in caps:
        if c in serv_cap.NO_EDITABLES:
            raise cm.Invalido(cm.CAPACIDAD_NO_EDITABLE, {"capacidad": c})
        if c not in serv_cap.EDITABLES:
            raise cm.Invalido(cm.CAPACIDAD_NO_VALIDA, {"capacidad": c})
    return Peticion(intencion, nombre, tipo, banco, saldo, fecha,
                    tuple(Parte(a, p) for a, p in sorted(partes.items(), key=lambda kv: str(kv[0]))),
                    tuple(sorted(set(caps))))


def rechazo_de_campos(cuerpo: Any) -> str | None:
    """Los campos de la tabla de tipos se rechazan con CAMPO_NO_ADMITIDO aunque el resto del cuerpo sea valido."""
    if isinstance(cuerpo, dict) and set(cuerpo) & CAMPOS_TABLA:
        return cm.CAMPO_NO_ADMITIDO
    return None


# ------------------------------------------------------------------ replay
def _replay(sesion: SesionMotor, p: Peticion, cuenta_id: uuid.UUID) -> dict[str, Any] | cm.Rechazo | None:
    auditadas = cm.auditorias_de_intencion(sesion, p.intencion_id)
    if not auditadas:
        return None
    crear = [a for a in auditadas if a["accion"] == auditoria.ACCION_CREAR and a["tabla"] == cm.TABLA
             and a["registro_id"] == cuenta_id and cm.sellada(a).get("operacion") == OPERACION]
    if len(crear) == 1 and cm.sellada(crear[0]).get("contenido") == p.contenido():
        return cm.sellada(crear[0])["resultado"]
    return cm.Rechazo(cm.INTENCION_REUTILIZADA)


# ------------------------------------------------------------------ UdT
def alta(sesion: SesionMotor, p: Peticion, reloj: Reloj = reloj_sistema) -> dict[str, Any] | cm.Rechazo:
    cuenta_id = cuenta_id_de(p.intencion_id)
    cm.bloquear_identidad(sesion, cuenta_id)
    previa = _replay(sesion, p, cuenta_id)
    if previa is not None:
        return previa if isinstance(previa, cm.Rechazo) else {"cuenta": previa, "idempotente": True}
    hoy = hoy_owner(sesion, reloj)
    if p.fecha is not None and p.fecha > hoy:
        return cm.Rechazo(cm.FECHA_FUTURA)
    # G-CUE-05: actores del owner (comprobados en el servicio) y self obligatorio
    actores = {}
    for parte in p.partes:
        fila = sesion.uno("SELECT tercero_id FROM gapto.actores_financieros WHERE id = %s "
                          "AND owner_user_id = current_setting('gapto.owner_user_id')::uuid", (parte.actor_id,))
        if fila is None:
            return cm.Rechazo(cm.ACTOR_NO_VALIDO, {"actor_id": str(parte.actor_id)})
        actores[parte.actor_id] = fila[0]
    if not any(t is None for t in actores.values()):
        return cm.Rechazo(cm.PARTICIPACION_PROPIA_REQUERIDA)
    if p.banco is not None and not cm.banco_elegible(sesion, p.banco):
        return cm.Rechazo(cm.BANCO_NO_VALIDO, {"motivo": "NO_ELEGIBLE"})
    t = cm.TABLA_TIPOS[p.tipo]
    sesion.ejecutar(
        "INSERT INTO gapto.cuentas (id, owner_user_id, nombre, tercero_gestor_id, tipo, naturaleza, moneda, "
        "saldo_apertura, fecha_inicio_ledger, computa_liquidez, computa_patrimonio, permite_negativo) "
        "VALUES (%s, current_setting('gapto.owner_user_id')::uuid, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
        (cuenta_id, p.nombre, p.banco, p.tipo, t.naturaleza, cm.MONEDA, p.saldo, p.fecha,
         t.liquidez, t.patrimonio, t.negativo))
    desde = p.fecha if p.fecha is not None else hoy                     # 10g-3: sin hueco apertura/reparto
    for parte in p.partes:
        sesion.ejecutar(
            "INSERT INTO gapto.cuenta_participaciones (id, cuenta_id, actor_id, porcentaje, vigente_desde) "
            "VALUES (%s, %s, %s, %s, %s)",
            (participacion_id_de(p.intencion_id, parte.actor_id), cuenta_id, parte.actor_id, parte.porcentaje, desde))
    version = 1
    for capacidad in p.capacidades:                                     # writer UNICO de cuenta_capacidades
        r = serv_cap.cambiar(sesion, cuenta_id=cuenta_id, capacidad=capacidad, permitir=True, row_version=version)
        if isinstance(r, serv_cap.Rechazo):
            raise RuntimeError(f"capacidad {capacidad}: {r.codigo}")   # no deberia ocurrir: aborta la UdT entera
        version += 1
    resultado = cm.ficha(sesion, cuenta_id)
    foto = dict(resultado)
    foto["intencion"] = {"operacion": OPERACION, "contenido": p.contenido(), "resultado": resultado,
                         "fecha_alta": hoy.isoformat()}
    auditoria.registrar(sesion, tabla=cm.TABLA, registro_id=cuenta_id, accion=auditoria.ACCION_CREAR,
                        datos_antes_json=None, datos_despues_json=json.dumps(foto, ensure_ascii=False), motivo=MOTIVO)
    return {"cuenta": resultado, "idempotente": False}
