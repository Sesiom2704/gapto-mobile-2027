# ============================================================
# GAPTO MOBILE 2027
# Fichero: elegibilidad.py
# Ruta: backend/app/saldar/elegibilidad.py
# Descripcion: R-A2-05b · funcion UNICA de elegibilidad de Saldar (cobro agrupado; contrato tanda A §A2.2, AJ-TA-10).
#   La usan la lectura y el writer; el writer la vuelve a evaluar bajo lock. Elegibilidad POSITIVA: una posicion es
#   elegible solo si reune TODO esto (no basta con que no sea renta):
#     1. es un DERECHO_COBRO (las OBLIGACION_PAGO, entre ellas las de renta B3, quedan fuera: OBLIGACION);
#     2. su contraparte es el actor del tercero de la URL y es del owner (RLS + GUC; otro owner no se ve);
#     3. su moneda es la de la operacion (EUR en v1) -> MONEDA;
#     4. esta ACTIVA (no cerrada) y su entidad habilitada -> CERRADA / NO_COBRABLE;
#     5. su saldo esta determinado (apertura conocida) -> INDETERMINADA, y es > 0 -> SALDO_CERO;
#     6. su origen elegible esta ACREDITADO (C-03): el hecho de origen (el primero, por fecha e id, con efecto
#        vinculado a la posicion que no sea REEMBOLSO ni CONDONACION; misma definicion que el cobro unitario) existe,
#        esta ACTIVO, es de un tipo de gasto (GASTO, ADQUISICION_PATRIMONIAL, MEJORA_PATRIMONIAL), tiene algun efecto
#        GASTO o VALOR_ACTIVO, no es un cobro de renta (cadena D1) y no es una repercusion (REPERCUTIBLE_A) ->
#        SIN_ORIGEN (sin hecho de origen: migradas sin discriminante autoritativo), ORIGEN_NO_GASTO, RENTA o
#        REPERCUSION.
#   Devuelve, por posicion, su motivo de exclusion (None = elegible), el saldo conocido y el orden de negocio
#   (origen_fecha, entidad_id) de R-A2-02. Solo lectura: no toma locks (el writer bloquea antes de llamarla).
# Version: 0.1.0 (F06 0912L tanda A · A2)
# Version: 0.2.0 (S-AUD-1 F2 · B2 · STOP-10, AJ-C33-09; decision 13p-2): la lectura lleva el ESTADO NOMINAL de C-03 en
#   lugar del booleano `exhaustivo` (retirado). El elegible es la suma de los saldos de las posiciones elegibles; sus
#   componentes desconocidos son las posiciones excluidas por SALDO_INDETERMINADO (R-A2-05: quedan fuera de Saldar):
#     - ninguna indeterminada -> CONOCIDO, con el elegible calculado (puede ser 0: con solo posiciones cerradas o con
#       saldo 0 es CONOCIDO = 0.00, exhaustivo, y esas posiciones aparecen como excluidas con su motivo; 13p-2);
#     - alguna indeterminada y alguna elegible -> PARCIAL, con el subtotal conocido (nunca presentado como total);
#     - alguna indeterminada y ninguna elegible -> DESCONOCIDO, con elegible null (el 0 nunca es ausencia).
#   Las demas exclusiones (cerrada, saldo 0, renta, repercusion, sin origen, otra moneda, no cobrable) son posiciones
#   cuya NO elegibilidad esta determinada: no hacen PARCIAL el elegible. La exclusion queda identificada en `excluidas`.
# ============================================================

from __future__ import annotations

import datetime as dt
import uuid
from dataclasses import dataclass
from decimal import Decimal
from typing import Any

MONEDA = "EUR"
ORIGENES_GASTO = ("GASTO", "ADQUISICION_PATRIMONIAL", "MEJORA_PATRIMONIAL")

OBLIGACION = "OBLIGACION_DE_PAGO"
OTRO_TERCERO = "DE_OTRO_TERCERO"
MONEDA_DISTINTA = "MONEDA_DISTINTA"
CERRADA = "CERRADA"
NO_COBRABLE = "NO_COBRABLE"
INDETERMINADA = "SALDO_INDETERMINADO"
SALDO_CERO = "SALDO_CERO"
SIN_ORIGEN = "SIN_ORIGEN_ACREDITADO"
ORIGEN_NO_GASTO = "ORIGEN_NO_ES_UN_GASTO"
RENTA = "RENTA"
REPERCUSION = "REPERCUSION"


@dataclass(frozen=True)
class Evaluacion:
    entidad_id: uuid.UUID
    tipo: str
    contraparte_actor_id: uuid.UUID | None
    moneda: str
    saldo: Decimal | None
    origen_hecho_id: uuid.UUID | None
    origen_fecha: dt.date | None
    motivo: str | None

    @property
    def elegible(self) -> bool:
        return self.motivo is None

    @property
    def orden(self) -> tuple:
        """R-A2-02: origen_fecha y desempate por entidad_id (texto)."""
        return (self.origen_fecha or dt.date.max, str(self.entidad_id))


SQL = """
SELECT p.entidad_id, p.tipo, p.contraparte_actor_id, p.moneda, p.estado, e.enabled, p.saldo_apertura,
       p.saldo_apertura + coalesce((
         SELECT sum(ef.importe_delta) FROM gapto.hecho_entidades v
           JOIN gapto.hecho_efectos ef ON ef.id = v.efecto_id
           JOIN gapto.hechos_financieros h ON h.id = ef.hecho_id
          WHERE v.entidad_id = p.entidad_id AND v.efecto_id IS NOT NULL
            AND ef.tipo_efecto = CASE p.tipo WHEN 'DERECHO_COBRO' THEN 'DERECHO_COBRO' ELSE 'DEUDA' END
            AND h.estado = 'ACTIVO' AND h.fecha_hecho >= p.fecha_inicio_seguimiento), 0) AS saldo,
       o.hecho_id, o.fecha_hecho, o.estado, o.codigo,
       EXISTS (SELECT 1 FROM gapto.hecho_efectos g WHERE g.hecho_id = o.hecho_id
                AND g.tipo_efecto IN ('GASTO', 'VALOR_ACTIVO')) AS con_gasto,
       EXISTS (SELECT 1 FROM gapto.hecho_entidades r WHERE r.hecho_id = o.hecho_id
                AND r.tipo_relacion = 'REPERCUTIBLE_A') AS repercusion
  FROM gapto.derechos_obligaciones_financieras p
  JOIN gapto.entidades e ON e.id = p.entidad_id
  LEFT JOIN LATERAL (
       SELECT v.hecho_id, h.fecha_hecho, h.estado, t.codigo FROM gapto.hecho_entidades v
         JOIN gapto.hechos_financieros h ON h.id = v.hecho_id JOIN gapto.tipos_hecho t ON t.id = h.tipo_hecho_id
        WHERE v.entidad_id = p.entidad_id AND v.efecto_id IS NOT NULL AND t.codigo NOT IN ('REEMBOLSO', 'CONDONACION')
        ORDER BY h.fecha_hecho, h.id LIMIT 1) o ON true
 WHERE {filtro}
 ORDER BY p.entidad_id
"""


def _motivo(fila: tuple, actor_id: uuid.UUID, es_renta) -> str | None:
    (_eid, tipo, contraparte, moneda, estado, enabled, apertura, saldo, origen, _f, est_origen, codigo, con_gasto,
     repercusion) = fila
    if tipo != "DERECHO_COBRO":
        return OBLIGACION
    if contraparte != actor_id:
        return OTRO_TERCERO
    if moneda != MONEDA:
        return MONEDA_DISTINTA
    if estado != "ACTIVA":
        return CERRADA
    if not enabled:
        return NO_COBRABLE
    if apertura is None:
        return INDETERMINADA
    if saldo is None or Decimal(saldo) <= 0:
        return SALDO_CERO
    if origen is None or est_origen != "ACTIVO":
        return SIN_ORIGEN
    if codigo not in ORIGENES_GASTO or not con_gasto:
        return ORIGEN_NO_GASTO
    if repercusion:
        return REPERCUSION
    if es_renta(origen):
        return RENTA
    return None


def evaluar(sesion, actor_id: uuid.UUID, entidades: list[uuid.UUID] | None = None) -> list[Evaluacion]:
    """Evalua las posiciones del actor (o las `entidades` dadas, de quien sean) con UNA definicion de elegibilidad."""
    from app.services.previsiones_service import es_cobro_de_renta

    def es_renta(hecho_id: uuid.UUID) -> bool:
        return es_cobro_de_renta(sesion, hecho_id)

    with sesion.conexion.cursor() as cur:
        if entidades is None:
            cur.execute(SQL.format(filtro="p.contraparte_actor_id = %s"), (actor_id,))
        else:
            cur.execute(SQL.format(filtro="p.entidad_id = ANY(%s)"), (list(entidades),))
        filas = cur.fetchall()
    return [Evaluacion(f[0], f[1], f[2], f[3], None if f[6] is None else Decimal(f[7]), f[8], f[9],
                       _motivo(f, actor_id, es_renta)) for f in filas]


CONOCIDO = "CONOCIDO"
PARCIAL = "PARCIAL"
DESCONOCIDO = "DESCONOCIDO"


def resumen(evaluaciones: list[Evaluacion]) -> dict[str, Any]:
    """Importe elegible con su estado nominal de C-03 (CONOCIDO, PARCIAL o DESCONOCIDO) y excluidas con motivo
    (R-A2-05): un saldo conocido parcial nunca se presenta como el total pendiente con el tercero."""
    elegibles = sorted((e for e in evaluaciones if e.elegible), key=lambda e: e.orden)
    excluidas = [e for e in evaluaciones if not e.elegible and e.motivo not in (OBLIGACION, OTRO_TERCERO)]
    indeterminadas = [e for e in excluidas if e.motivo == INDETERMINADA]
    subtotal = str(sum((e.saldo for e in elegibles), Decimal("0")).quantize(Decimal("0.01")))
    if not indeterminadas:
        estado, elegible = CONOCIDO, subtotal
    elif elegibles:
        estado, elegible = PARCIAL, subtotal
    else:
        estado, elegible = DESCONOCIDO, None
    return {"estado": estado, "elegible": elegible,
            "posiciones": [{"entidad_id": str(e.entidad_id), "saldo": str(e.saldo.quantize(Decimal("0.01"))),
                            "origen_fecha": None if e.origen_fecha is None else str(e.origen_fecha),
                            "origen_hecho_id": str(e.origen_hecho_id)} for e in elegibles],
            "excluidas": [{"entidad_id": str(e.entidad_id), "motivo": e.motivo} for e in excluidas]}
