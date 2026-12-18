# ============================================================
# GAPTO MOBILE 2027
# Fichero: comun.py
# Ruta: backend/app/patrimonio/vistas/comun.py
# Descripcion: Diccionario comun de las vistas patrimoniales (F06-06 PAT; contrato base v0.4 §2 y contrato tanda A
#   §A3.2 bis, AJ-TA-13 / AJ-TAD-04). Solo lectura y calculo puro, sin SQL de dominio salvo la participacion a fecha.
#   - Estados (§2.4): CONOCIDO, PARCIAL, DESCONOCIDO, NO_APLICA, PREVISTO, MAS_ADELANTE. El cero exige evidencia.
#   - Componente: una pieza con su importe Total (100 %) y Mi parte, su estado y sus motivos. Un componente
#     DESCONOCIDO no tiene importe (None), nunca 0.
#   - Agregado (C-03): suma SOLO de los componentes conocidos. Todos conocidos -> CONOCIDO; alguno desconocido o
#     excluido con motivo y al menos uno conocido -> PARCIAL con el subtotal conocido («subtotal conocido», nunca
#     neto exhaustivo); ninguno conocido -> DESCONOCIDO sin importe. Un 0 solo sale de sumar conocidos
#     (80.000 - 80.000 = 0 PARCIAL si falta otro). Universo vacio -> DESCONOCIDO con motivo SIN_COMPONENTES (no hay
#     evidencia de un 0).
#   - Moneda (§2.2): el agregado es EUR; un componente en otra moneda se excluye con motivo y hace PARCIAL.
#   - Redondeo (§2.2): numeric sin redondeos intermedios; presentacion al centimo, empate alejandose de cero
#     (Decimal ROUND_HALF_UP, tambien en negativos).
#   - Participacion a fecha (§2.3): vigente_desde <= D y (vigente_hasta NULL o D <= vigente_hasta). Sin filas
#     vigentes -> desconocida (None): el componente se excluye en AMBAS bases con motivo (nunca 100 %). Con filas y
#     sin el actor propio -> 0 (fuera del perimetro P).
# Version: 0.1.0 (F06 0912L tanda A · A3)
# Version: 0.2.0 (F06 S-AUD-1 fase 2 · B3 · O-E4-01, AJ-C33-11; decision 13p-3): componente NO EXPUESTO
#   (`no_expuesto`, `oculto=True`): sin id real, nombre ni referencias; en un agregado solo aporta la causa generica
#   SALDOS_NO_EXPUESTOS (el conjunto de motivos no revela cuantos hay) y NUNCA entra en `faltan[]`.
# ============================================================

from __future__ import annotations

import datetime as dt
import uuid
from dataclasses import dataclass, field
from decimal import ROUND_HALF_UP, Decimal
from typing import Any, Iterable

CONOCIDO, PARCIAL, DESCONOCIDO = "CONOCIDO", "PARCIAL", "DESCONOCIDO"
NO_APLICA, PREVISTO, MAS_ADELANTE = "NO_APLICA", "PREVISTO", "MAS_ADELANTE"
EUR = "EUR"
CENTIMO = Decimal("0.01")
CIEN = Decimal("100")
CERO = Decimal("0")
TOTAL, MI_PARTE = "TOTAL", "MI_PARTE"
BASES = (MI_PARTE, TOTAL)

# Motivos (codigos estables; la app los traduce en «Que falta»)
SIN_COMPONENTES = "SIN_COMPONENTES"
PARTICIPACION_DESCONOCIDA = "PARTICIPACION_DESCONOCIDA"
MONEDA_DISTINTA = "MONEDA_DISTINTA"
ANTES_DEL_LEDGER = "ANTES_DEL_INICIO_DEL_LEDGER"
APERTURA_DESCONOCIDA = "SALDO_APERTURA_DESCONOCIDO"
SIN_VALORACION = "SIN_VALORACION_DE_MERCADO"
ANTES_DEL_SEGUIMIENTO = "ANTES_DEL_INICIO_DEL_SEGUIMIENTO"
CIERRE_SIN_FECHA = "CIERRE_SIN_FECHA_ACREDITADA"
TARJETA_FUERA = "TARJETA_FUERA_HASTA_F07"
CUENTA_CERRADA_CON_SALDO = "CUENTA_CERRADA_CON_SALDO"
CRITERIO_ACTUAL = "CRITERIO_DE_INCLUSION_ACTUAL_APLICADO_AL_PASADO"
# 13p-3 (contrato §A3.2 bis L-PAT-F l. 293): causa GENERICA de «no exhaustivo» por exposicion; no dice que son rentas
NO_EXPUESTOS = "SALDOS_NO_EXPUESTOS"


def centimos(valor: Decimal | None) -> str | None:
    """Presentacion al centimo, empate alejandose de cero (ROUND_HALF_UP de Decimal lo es tambien en negativos)."""
    return None if valor is None else str(valor.quantize(CENTIMO, rounding=ROUND_HALF_UP))


def porcentaje(numerador: Decimal | None, denominador: Decimal | None, *, estado_den: str = CONOCIDO,
               admite_negativo: bool = True) -> dict[str, Any]:
    """Cociente x 100 con las guardas del denominador (§2.2)."""
    if denominador is None or estado_den == DESCONOCIDO or numerador is None:
        return {"estado": DESCONOCIDO, "valor": None}
    if denominador == 0:
        return {"estado": NO_APLICA, "valor": None, "motivo": "DENOMINADOR_CERO"}
    if denominador < 0 and not admite_negativo:
        return {"estado": NO_APLICA, "valor": None, "motivo": "DENOMINADOR_NEGATIVO"}
    valor = (numerador / denominador * CIEN).quantize(CENTIMO, rounding=ROUND_HALF_UP)
    return {"estado": PARCIAL if estado_den == PARCIAL else CONOCIDO, "valor": str(valor)}


@dataclass
class Componente:
    tipo: str                      # PROPIEDAD, CUENTA, FINANCIACION, POSICION
    id: uuid.UUID
    nombre: str | None
    moneda: str
    estado: str                    # CONOCIDO / DESCONOCIDO / NO_APLICA (excluido) / MAS_ADELANTE (no incluido)
    total: Decimal | None          # firmado: lo que suma al neto al 100 %
    porcentaje_propio: Decimal | None
    motivos: list[str] = field(default_factory=list)
    detalle: dict[str, Any] = field(default_factory=dict)
    oculto: bool = False           # 13p-3: no se serializa nunca (ni en `componentes` ni en `faltan[]`)

    @property
    def mi_parte(self) -> Decimal | None:
        if self.total is None or self.porcentaje_propio is None:
            return None
        return self.total * self.porcentaje_propio / CIEN

    def importe(self, base: str) -> Decimal | None:
        return self.total if base == TOTAL else self.mi_parte

    def json(self) -> dict[str, Any]:
        return {"tipo": self.tipo, "id": str(self.id), "nombre": self.nombre, "moneda": self.moneda,
                "estado": self.estado, "total": centimos(self.total), "mi_parte": centimos(self.mi_parte),
                "porcentaje_propio": None if self.porcentaje_propio is None else str(self.porcentaje_propio),
                "motivos": list(self.motivos), **({"detalle": self.detalle} if self.detalle else {})}


def agregar(componentes: Iterable[Componente], base: str, *, vacio: str = DESCONOCIDO) -> dict[str, Any]:
    """C-03: suma de conocidos; PARCIAL con subtotal si falta alguno; DESCONOCIDO si no hay ninguno conocido.

    Un componente MAS_ADELANTE (p. ej. la tarjeta, 09r-3) no suma ni hace PARCIAL: se lista como «no incluido».
    Un componente NO_APLICA (excluido con motivo: moneda) si hace PARCIAL. Sin componentes: `vacio` (DESCONOCIDO
    para el neto; NO_APLICA para una seccion sin elementos), nunca un 0 conocido."""
    lista = list(componentes)
    incluidos = [c for c in lista if c.estado != MAS_ADELANTE]
    conocidos = [c for c in incluidos if c.estado == CONOCIDO and c.importe(base) is not None]
    faltan = [c for c in incluidos if c not in conocidos]
    motivos = sorted({m for c in faltan for m in (c.motivos or [c.estado])})
    if not incluidos:
        return {"estado": vacio, "importe": None, "motivos": [SIN_COMPONENTES], "faltan": [],
                "no_incluidos": [c.json() for c in lista if c.estado == MAS_ADELANTE]}
    if not conocidos:
        estado, importe = DESCONOCIDO, None
    else:
        estado = PARCIAL if faltan else CONOCIDO
        importe = sum((c.importe(base) for c in conocidos), CERO)
    return {"estado": estado, "importe": importe, "motivos": motivos,
            "faltan": [{"tipo": c.tipo, "id": str(c.id), "nombre": c.nombre, "motivos": c.motivos} for c in faltan
                       if not c.oculto],
            "no_incluidos": [c.json() for c in lista if c.estado == MAS_ADELANTE]}


def no_expuesto(tipo_posicion: str) -> Componente:
    """O-E4-01 (13p-3): lo unico que queda de una posicion oculta por el flag de rentas. Id efimero (nunca el real),
    sin nombre ni contraparte; solo el tipo de posicion para saber en que agregado marca «no exhaustivo». No suma, no
    se lista y su motivo es generico."""
    return Componente("POSICION", uuid.uuid4(), None, EUR, NO_APLICA, None, None, [NO_EXPUESTOS],
                      {"tipo": tipo_posicion}, oculto=True)


def agregado_json(a: dict[str, Any]) -> dict[str, Any]:
    return {**a, "importe": centimos(a["importe"]),
            **({"rotulo": "SUBTOTAL_CONOCIDO"} if a["estado"] == PARCIAL else {})}


# ------------------------------------------------------------------ participacion a fecha (§2.3)
def vigente(desde: dt.date, hasta: dt.date | None, d: dt.date) -> bool:
    return desde <= d and (hasta is None or d <= hasta)


def porcentaje_propio(filas: list[tuple[uuid.UUID, Decimal, dt.date, dt.date | None]], actor_self: uuid.UUID | None,
                      d: dt.date) -> Decimal | None:
    """filas = (actor_id, porcentaje, vigente_desde, vigente_hasta). None si no hay ninguna vigente en D
    (participacion desconocida); 0 si las hay sin el actor propio."""
    vigentes = [f for f in filas if vigente(f[2], f[3], d)]
    if not vigentes:
        return None
    return sum((Decimal(f[1]) for f in vigentes if f[0] == actor_self), CERO)


def participaciones(sesion, tabla: str, columna: str, ids: list[uuid.UUID]) -> dict[uuid.UUID, list[tuple]]:
    """{id: [(actor_id, porcentaje, vigente_desde, vigente_hasta)]} de entidad_participaciones o cuenta_participaciones
    (tabla y columna son constantes del codigo, nunca entrada)."""
    assert (tabla, columna) in (("entidad_participaciones", "entidad_id"), ("cuenta_participaciones", "cuenta_id"))
    salida: dict[uuid.UUID, list[tuple]] = {i: [] for i in ids}
    if not ids:
        return salida
    with sesion.conexion.cursor() as cur:
        cur.execute(f"SELECT {columna}, actor_id, porcentaje, vigente_desde, vigente_hasta FROM gapto.{tabla} "
                    f"WHERE {columna} = ANY(%s) ORDER BY {columna}, vigente_desde, id", (ids,))
        for fila in cur.fetchall():
            salida[fila[0]].append(tuple(fila[1:]))
    return salida


def actor_self(sesion) -> uuid.UUID | None:
    fila = sesion.uno("SELECT id FROM gapto.actores_financieros WHERE tercero_id IS NULL "
                      "AND owner_user_id = current_setting('gapto.owner_user_id')::uuid")
    return None if fila is None else fila[0]
