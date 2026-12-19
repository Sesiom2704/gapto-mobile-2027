# ============================================================
# GAPTO MOBILE 2027
# Fichero: dto_fianza.py
# Ruta: backend/app/contratos/dto_fianza.py
# Descripcion: F06 T5 · E5 op 8 minima · DTO HTTP de la fianza (CONTRATO_E5_OP8_MIN v0.2.3 §6.1): peticiones
#   `extra=forbid` de R (recepcion), D (deposito) y V (recuperacion). El importe llega como Decimal SIN acotar en el
#   DTO: su validez (finito, > 0, <= 14 enteros y 4 decimales) se comprueba en el adaptador con IMPORTE_NO_VALIDO en
#   el orden de §6.2 (despues de locks y replay), nunca redondeando. API DE INTEGRACION, PENDIENTE DE CONSOLIDACION F10.
# Version: 0.1.0 (F06 T5 E5 op 8 minima, parte B, B2)
# ============================================================

from __future__ import annotations

import datetime as dt
import decimal
import uuid

from pydantic import BaseModel, ConfigDict


class _Estricto(BaseModel):
    model_config = ConfigDict(extra="forbid")


class PeticionFianza(_Estricto):
    """R · POST /v1/contratos/{contrato_id}/fianza."""

    intencion_id: uuid.UUID
    importe: decimal.Decimal
    fecha: dt.date
    cuenta_id: uuid.UUID
    acreedor_tercero_id: uuid.UUID
    contrato_row_version: int


class PeticionDeposito(_Estricto):
    """D · POST /v1/contratos/{contrato_id}/fianza/deposito."""

    intencion_id: uuid.UUID
    importe: decimal.Decimal
    fecha: dt.date
    cuenta_id: uuid.UUID
    organismo_tercero_id: uuid.UUID
    contrato_row_version: int


class PeticionRecuperacion(_Estricto):
    """V · POST /v1/contratos/{contrato_id}/fianza/recuperacion."""

    intencion_id: uuid.UUID
    importe: decimal.Decimal
    fecha: dt.date
    cuenta_id: uuid.UUID
    deposito_row_version: int
