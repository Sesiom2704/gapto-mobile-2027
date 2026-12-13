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
# Version: 0.2.0 (S-AUD-1 F2 · B2 · H-01, AJ-C33-07): identidad semantica del comando. La huella lleva el tercero de la
#   URL, la cuenta, la fecha NORMALIZADA (fecha civil; ver normalizar_fecha), el importe NORMALIZADO a centimos, el modo
#   y la seleccion canonica. Un replay equivalente (otra representacion de la misma fecha o del mismo importe, la
#   seleccion en otro orden) es la misma intencion; un cambio semantico (tercero, cuenta, fecha, importe, seleccion) es
#   409. Idempotencia tecnica (uuid5 de la intencion) y equivalencia economica (huella) siguen separadas.
# Version: 0.2.1 (S-AUD-1 F2 · B2 · S-B2-02, decision 13q-4): la FORMA de la fecha se valida en `validar`, fuera de la
#   UdT: lo que no es una fecha ni un instante ISO 8601 -> 422 FECHA_NO_VALIDA (codigo propio de validacion), nunca
#   500. La fecha civil (zona del owner) la sigue fijando el writer.
# Version: 0.2.2 (S-AUD-1 F2 · B2 · S-F2-B2-03, decision 13q-4 y respuesta de la orquestacion en 13r): una fecha con
#   hora o zona es una fecha mal formada -> 422 FECHA_NO_VALIDA; ya no se normaliza un instante a la fecha civil del
#   owner (se retira la rama del instante). La representacion basica ISO (20261015) se deja como la acepta
#   date.fromisoformat (sin regla nueva; DUDA-FECHA-BASICA).
# ============================================================

from __future__ import annotations

import datetime as dt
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
FECHA_NO_VALIDA = "FECHA_NO_VALIDA"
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
    fecha: object                                # texto del cuerpo; el writer la sustituye por la fecha normalizada
    posiciones_elegidas: tuple[uuid.UUID, ...]   # canonicalizada por UUID (vacia en ANTIGUEDAD)

    def huella(self, tercero_id: uuid.UUID) -> dict:
        """Lo que identifica la intencion para el replay y el conflicto 409 (AJ-C33-07): tercero de la URL, cuenta,
        fecha normalizada (dt.date: str() da la forma ISO canonica), importe en centimos, modo y seleccion canonica."""
        return {"tercero_id": str(tercero_id), "modo": self.modo, "importe": str(self.importe),
                "cuenta_id": str(self.cuenta_id),
                "fecha": str(self.fecha), "posiciones_elegidas": [str(p) for p in self.posiciones_elegidas]}


def normalizar_fecha(valor: object) -> dt.date:
    """Fecha del cobro normalizada a fecha CIVIL (AJ-C33-07): una fecha ISO 8601 (date.fromisoformat) es esa fecha.
    Una fecha con hora o zona, o cualquier otra cosa -> ValueError (validar la traduce a FECHA_NO_VALIDA antes de la
    UdT; decision 13q-4: «mal formada, o con hora o zona» -> 422, no se normaliza)."""
    if not isinstance(valor, str):
        raise ValueError("fecha no textual")
    return dt.date.fromisoformat(valor)                                  # 13q-4: con hora o zona -> ValueError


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
    try:
        normalizar_fecha(cuerpo.get("fecha"))      # 13q-4: solo una fecha; con hora o zona -> 422
    except ValueError as exc:
        raise DTOInvalido(FECHA_NO_VALIDA) from exc
    elegidas: tuple[uuid.UUID, ...] = ()
    if modo == MANUAL:
        lista = cuerpo.get("posiciones_elegidas") or []
        if not lista:
            raise DTOInvalido(SELECCION_VACIA)
        uuids = [uuid.UUID(str(x)) for x in lista]
        if len(set(uuids)) != len(uuids):
            raise DTOInvalido(SELECCION_DUPLICADA)
        elegidas = tuple(sorted(uuids, key=str))
    return Peticion(uuid.UUID(str(cuerpo["intencion_id"])), modo, importe.quantize(CENTIMO),
                    uuid.UUID(str(cuerpo["cuenta_id"])), cuerpo["fecha"], elegidas)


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
