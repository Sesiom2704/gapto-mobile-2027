# ============================================================
# GAPTO MOBILE 2027
# Fichero: reparto.py
# Ruta: backend/app/saldar/reparto.py
# Descripcion: Saldar · DTO canonico y reparto PURO (contrato tanda A §A2.1, R-A2-02, R-A2-03, R-A2-07c).
#   - Seleccion MANUAL canonicalizada por UUID: el mismo conjunto en otro orden es la misma intencion (ROT-TAD-06).
#   - Validaciones del DTO: lista no vacia, UUID sin duplicados (ROT-TAD-04), importe > 0 con dos decimales, campos
#     cerrados por modo (un campo de otro modo se rechaza).
#   - Reparto en el SERVIDOR por (origen_fecha, entidad_id); centimos exactos, sin redondeo; solo importes > 0; las
#     seleccionadas que el importe no alcanza no se tocan; exceso -> rechazo (P15).
# Version: 0.1.0 (F06 0912L tanda A · A2)
# ============================================================

from __future__ import annotations

import uuid
from dataclasses import dataclass
from decimal import Decimal

MANUAL = "MANUAL"
ANTIGUEDAD = "ANTIGUEDAD"
CAMPOS = {
    MANUAL: frozenset({"intencion_id", "modo", "importe", "cuenta_id", "fecha", "posiciones_elegidas"}),
    ANTIGUEDAD: frozenset({"intencion_id", "modo", "importe", "cuenta_id", "fecha"}),
}
CENTIMO = Decimal("0.01")

MODO_NO_VALIDO = "MODO_NO_VALIDO"
CAMPO_NO_ADMITIDO = "CAMPO_NO_ADMITIDO"
SELECCION_VACIA = "SELECCION_VACIA"
SELECCION_DUPLICADA = "SELECCION_CON_DUPLICADOS"
IMPORTE_NO_VALIDO = "IMPORTE_NO_VALIDO"
EXCESO = "IMPORTE_SUPERA_LO_ELEGIDO"


class DTOInvalido(ValueError):
    def __init__(self, codigo: str, detalle: dict | None = None):
        super().__init__(codigo)
        self.codigo = codigo
        self.detalle = detalle or {}


@dataclass(frozen=True)
class Peticion:
    intencion_id: uuid.UUID
    modo: str
    importe: Decimal
    cuenta_id: uuid.UUID
    fecha: object
    posiciones_elegidas: tuple[uuid.UUID, ...]   # canonicalizada por UUID (vacia en ANTIGUEDAD)

    def huella(self) -> dict:
        """Lo que identifica la intencion para el replay y el conflicto 409."""
        return {"modo": self.modo, "importe": str(self.importe), "cuenta_id": str(self.cuenta_id),
                "fecha": str(self.fecha), "posiciones_elegidas": [str(p) for p in self.posiciones_elegidas]}


def validar(cuerpo: dict) -> Peticion:
    modo = cuerpo.get("modo")
    if modo not in CAMPOS:
        raise DTOInvalido(MODO_NO_VALIDO)
    sobran = sorted(set(cuerpo) - CAMPOS[modo])
    if sobran:
        raise DTOInvalido(CAMPO_NO_ADMITIDO, {"campos": sobran})
    try:
        importe = Decimal(str(cuerpo["importe"]))
    except Exception as exc:  # noqa: BLE001
        raise DTOInvalido(IMPORTE_NO_VALIDO) from exc
    if not importe.is_finite() or importe <= 0 or importe != importe.quantize(CENTIMO):
        raise DTOInvalido(IMPORTE_NO_VALIDO)
    elegidas: tuple[uuid.UUID, ...] = ()
    if modo == MANUAL:
        lista = cuerpo.get("posiciones_elegidas") or []
        if not lista:
            raise DTOInvalido(SELECCION_VACIA)
        uuids = [uuid.UUID(str(x)) for x in lista]
        if len(set(uuids)) != len(uuids):
            raise DTOInvalido(SELECCION_DUPLICADA)
        elegidas = tuple(sorted(uuids, key=str))
    return Peticion(uuid.UUID(str(cuerpo["intencion_id"])), modo, importe, uuid.UUID(str(cuerpo["cuenta_id"])),
                    cuerpo["fecha"], elegidas)


def repartir(importe: Decimal, posiciones: list) -> list[tuple[object, Decimal]]:
    """posiciones: Evaluacion elegibles (con .orden y .saldo). Devuelve [(evaluacion, asignado>0)] en orden de negocio.
    Exceso sobre la suma -> DTOInvalido(EXCESO). Centimos exactos: nada se redondea."""
    ordenadas = sorted(posiciones, key=lambda p: p.orden)
    total = sum((p.saldo for p in ordenadas), Decimal("0"))
    if importe > total:
        raise DTOInvalido(EXCESO, {"elegible": str(total), "importe": str(importe)})
    resto, asignacion = importe, []
    for p in ordenadas:
        if resto <= 0:
            break
        x = min(resto, p.saldo)
        asignacion.append((p, x))
        resto -= x
    return asignacion
