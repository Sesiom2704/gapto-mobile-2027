# ============================================================
# GAPTO MOBILE 2027
# Fichero: comun.py
# Ruta: backend/app/cuentas/comun.py
# Descripcion: Piezas comunes de O1 y O3 (CONTRATO_F06-UX4_CUENTAS_v0.8 §1-§3):
#   - TABLA_TIPOS (G-CUE-01, decisiones 10g-1 y 10h-1): atributos iniciales por tipo que fija el SERVIDOR. Literales de
#     `tipo` y `naturaleza` admitidos por los CHECK de 0020 (`ck_cuentas__tipo`: CORRIENTE, AHORRO, EFECTIVO, CREDITO,
#     ...; `ck_cuentas__naturaleza`: ACTIVO, PASIVO). CREDITO = «Tarjeta de crédito» en pantalla, PASIVO (D-039), sin
#     liquidez ni patrimonio hasta F07 (09r-3) y con negativo permitido. No reclasifica cuentas existentes.
#   - PROPUESTAS (G-CUE-06, 10h-2 y 10i-2): sugerencias de capacidades SOLO del formulario de alta.
#   - Codigos de rechazo tipados de O1 y O3.
#   - Banco (G-CUE-04, 10i-1): tercero activo del owner con rol ENTIDAD_FINANCIERA, leido FOR SHARE.
#   - Auditoria de la intencion: `auditorias_de_intencion` con la ACCION (el writer de capacidades tambien audita
#     ACTUALIZAR sobre tabla='cuentas'); el replay compara contra la intencion SELLADA, nunca contra el estado actual.
#   - `ficha`: la respuesta de O1 y O3 (saldo de partida DESCONOCIDO = null, nunca 0).
# Version: 0.1.0 (F06 0912N, rama ta-cuentas-o1o3)
# ============================================================

from __future__ import annotations

import json
import uuid
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any

from app.core.unidad_trabajo import SesionMotor

#: Espacio de nombres de las identidades deterministas de Cuentas (uuid5 de la intencion).
NS = uuid.UUID("2f6c8a1e-4b7d-5c39-8e21-9d0a7f3c4b12")
TABLA = "cuentas"
MONEDA = "EUR"
ROL_BANCO = "ENTIDAD_FINANCIERA"
NOMBRE_MAX = 120                                      # cuentas.nombre varchar(120) (0020)
ESCALA_IMPORTE = 4                                    # cuentas.saldo_apertura numeric(18,4) (0020)
ESCALA_PORCENTAJE = 2                                 # G-CUE-05: porcentajes con 2 decimales como maximo
CIEN = Decimal("100")


@dataclass(frozen=True)
class Tipo:
    naturaleza: str
    liquidez: bool
    patrimonio: bool
    negativo: bool
    banco: str          # OBLIGATORIO | NO_ADMITE


#: G-CUE-01 · tabla normativa (contrato v0.8 §2).
TABLA_TIPOS: dict[str, Tipo] = {
    "CORRIENTE": Tipo("ACTIVO", True, True, False, "OBLIGATORIO"),
    "AHORRO": Tipo("ACTIVO", True, True, False, "OBLIGATORIO"),
    "EFECTIVO": Tipo("ACTIVO", True, True, False, "NO_ADMITE"),
    "CREDITO": Tipo("PASIVO", False, False, True, "OBLIGATORIO"),
}

#: G-CUE-06 · propuesta del alta por tipo (10h-2; CREDITO segun 10i-2).
PROPUESTAS: dict[str, tuple[str, ...]] = {
    "CORRIENTE": ("PAGAR_GASTO", "RECIBIR_INGRESO", "TRANSFERIR_SALIDA", "TRANSFERIR_ENTRADA"),
    "AHORRO": ("TRANSFERIR_SALIDA", "TRANSFERIR_ENTRADA"),
    "EFECTIVO": ("PAGAR_GASTO",),
    "CREDITO": ("PAGAR_GASTO", "TRANSFERIR_ENTRADA"),
}

# ------------------------------------------------------------------ codigos
CAMPO_NO_ADMITIDO = "CAMPO_NO_ADMITIDO"
TIPO_CUENTA_NO_VALIDO = "TIPO_CUENTA_NO_VALIDO"
NOMBRE_NO_VALIDO = "NOMBRE_NO_VALIDO"
APERTURA_INCOMPLETA = "APERTURA_INCOMPLETA"
APERTURA_NEGATIVA_NO_PERMITIDA = "APERTURA_NEGATIVA_NO_PERMITIDA"
IMPORTE_NO_VALIDO = "IMPORTE_NO_VALIDO"
FECHA_NO_VALIDA = "FECHA_NO_VALIDA"
FECHA_FUTURA = "FECHA_FUTURA"
MONEDA_NO_ADMITIDA = "MONEDA_NO_ADMITIDA"
BANCO_NO_VALIDO = "BANCO_NO_VALIDO"
PARTICIPACIONES_VACIAS = "PARTICIPACIONES_VACIAS"
ACTOR_REPETIDO = "ACTOR_REPETIDO"
PORCENTAJE_NO_VALIDO = "PORCENTAJE_NO_VALIDO"
PRECISION_NO_VALIDA = "PRECISION_NO_VALIDA"
ACTOR_NO_VALIDO = "ACTOR_NO_VALIDO"
PARTICIPACION_PROPIA_REQUERIDA = "PARTICIPACION_PROPIA_REQUERIDA"
SUMA_NO_100 = "SUMA_NO_100"
CAPACIDAD_NO_VALIDA = "CAPACIDAD_NO_VALIDA"
CAPACIDAD_NO_EDITABLE = "CAPACIDAD_NO_EDITABLE"
INTENCION_REUTILIZADA = "INTENCION_REUTILIZADA"
CUENTA_NO_ENCONTRADA = "CUENTA_NO_ENCONTRADA"
OPERACION_NO_PERMITIDA_EN_ESTADO = "OPERACION_NO_PERMITIDA_EN_ESTADO"
VERSION_DESFASADA = "VERSION_DESFASADA"


@dataclass(frozen=True)
class Rechazo:
    codigo: str
    detalle: dict[str, Any] = field(default_factory=dict)


class Invalido(Exception):
    """Rechazo del DTO antes de abrir la UdT (0 filas)."""

    def __init__(self, codigo: str, detalle: dict[str, Any] | None = None):
        super().__init__(codigo)
        self.codigo = codigo
        self.detalle = detalle or {}


# ------------------------------------------------------------------ normalizacion
def nombre(valor: Any) -> str:
    if not isinstance(valor, str):
        raise Invalido(NOMBRE_NO_VALIDO)
    limpio = " ".join(valor.split())
    if not limpio or len(limpio) > NOMBRE_MAX:
        raise Invalido(NOMBRE_NO_VALIDO)
    return limpio


def decimal_con_escala(valor: Any, escala: int, codigo: str) -> Decimal:
    if isinstance(valor, bool) or not isinstance(valor, (str, int)):
        raise Invalido(codigo)
    try:
        d = Decimal(str(valor).strip())
    except Exception as exc:  # noqa: BLE001 - cualquier texto no numerico es el mismo rechazo tipado
        raise Invalido(codigo) from exc
    if not d.is_finite():
        raise Invalido(codigo)
    if -d.as_tuple().exponent > escala:
        raise Invalido(PRECISION_NO_VALIDA, {"campo": codigo})
    return d


def uuid_de(valor: Any, codigo: str) -> uuid.UUID:
    try:
        return uuid.UUID(str(valor))
    except (ValueError, TypeError, AttributeError) as exc:
        raise Invalido(codigo) from exc


def canon_importe(d: Decimal) -> str:
    return str(d.quantize(Decimal(1).scaleb(-ESCALA_IMPORTE)))


def canon_porcentaje(d: Decimal) -> str:
    return str(d.quantize(Decimal(1).scaleb(-ESCALA_PORCENTAJE)))


# ------------------------------------------------------------------ banco (G-CUE-04)
def banco_elegible(sesion: SesionMotor, tercero_id: uuid.UUID) -> bool:
    """Tercero del owner (RLS + filtro explicito), habilitado y con rol ENTIDAD_FINANCIERA; FOR SHARE (nivel de
    terceros de §19.3 T5) para que no se deshabilite ni pierda el rol durante la UdT."""
    fila = sesion.uno(
        "SELECT t.enabled FROM gapto.terceros t WHERE t.id = %s "
        "AND t.owner_user_id = current_setting('gapto.owner_user_id')::uuid FOR SHARE", (tercero_id,))
    if fila is None or not fila[0]:
        return False
    return sesion.uno("SELECT 1 FROM gapto.tercero_roles r WHERE r.tercero_id = %s AND r.rol_codigo = %s FOR SHARE",
                      (tercero_id, ROL_BANCO)) is not None


# ------------------------------------------------------------------ auditoria de la intencion
def auditorias_de_intencion(sesion: SesionMotor, intencion_id: uuid.UUID) -> list[dict[str, Any]]:
    with sesion.conexion.cursor() as cur:
        cur.execute("SELECT tabla, registro_id, accion, datos_despues::text FROM gapto.auditoria "
                    "WHERE request_id = %s ORDER BY created_at, id", (intencion_id,))
        return [{"tabla": t, "registro_id": r, "accion": a, "despues": json.loads(d) if d else {}}
                for t, r, a, d in cur.fetchall()]


def sellada(fila: dict[str, Any]) -> dict[str, Any]:
    return (fila.get("despues") or {}).get("intencion") or {}


def bloquear_identidad(sesion: SesionMotor, identidad: uuid.UUID) -> None:
    """Exclusion de dos comandos concurrentes con la MISMA intencion (lock de transaccion sobre la identidad)."""
    sesion.ejecutar("SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))", (f"gapto.cuentas:{identidad}",))


# ------------------------------------------------------------------ respuesta
def ficha(sesion: SesionMotor, cuenta_id: uuid.UUID) -> dict[str, Any] | None:
    fila = sesion.uno(
        "SELECT c.id, c.nombre, c.tipo, c.naturaleza, c.moneda, c.saldo_apertura, c.fecha_inicio_ledger, "
        "c.computa_liquidez, c.computa_patrimonio, c.permite_negativo, c.enabled, c.fecha_cierre, c.row_version, "
        "c.tercero_gestor_id, t.nombre "
        "FROM gapto.cuentas c LEFT JOIN gapto.terceros t ON t.id = c.tercero_gestor_id "
        "WHERE c.id = %s AND c.owner_user_id = current_setting('gapto.owner_user_id')::uuid", (cuenta_id,))
    if fila is None:
        return None
    (cid, nom, tipo, nat, moneda, saldo, ledger, liq, pat, neg, enabled, cierre, version, banco, banco_nombre) = fila
    with sesion.conexion.cursor() as cur:
        cur.execute("SELECT actor_id, porcentaje, vigente_desde, vigente_hasta FROM gapto.cuenta_participaciones "
                    "WHERE cuenta_id = %s ORDER BY vigente_desde, actor_id::text", (cuenta_id,))
        partes = [{"actor_id": str(a), "porcentaje": canon_porcentaje(p), "vigente_desde": d.isoformat(),
                   "vigente_hasta": h.isoformat() if h else None} for a, p, d, h in cur.fetchall()]
        cur.execute("SELECT capacidad_codigo FROM gapto.cuenta_capacidades WHERE cuenta_id = %s "
                    "ORDER BY capacidad_codigo", (cuenta_id,))
        capacidades = [f[0] for f in cur.fetchall()]
    return {
        "cuenta_id": str(cid), "nombre": nom, "tipo": tipo, "naturaleza": nat, "moneda": moneda,
        "saldo_apertura": None if saldo is None else canon_importe(saldo),       # null = DESCONOCIDO (G-CUE-02)
        "fecha_apertura": ledger.isoformat() if ledger else None,
        "computa_liquidez": liq, "computa_patrimonio": pat, "permite_negativo": neg,
        "estado": "CERRADA" if cierre is not None else ("ACTIVA" if enabled else "DESHABILITADA"),
        "row_version": version,
        "banco": None if banco is None else {"tercero_id": str(banco), "nombre": banco_nombre},
        "participaciones": partes, "capacidades": capacidades,
    }
