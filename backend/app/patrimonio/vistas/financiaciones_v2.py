# ============================================================
# GAPTO MOBILE 2027
# Fichero: financiaciones_v2.py
# Ruta: backend/app/patrimonio/vistas/financiaciones_v2.py
# Descripcion: Calculo PURO (sin SQL ni sesion) de L-FIN-LIST v2 y L-FIN-ID v2, contrato de lectores PAT v0.9:
#   - S-B3UI-01 (§3.1): `cuota_proxima` y orden E4. Proxima cuota = la primera ABIERTA con vencimiento >= hoy. Mi parte
#     = total x participacion vigente a la FECHA DE VENCIMIENTO (P-05 = a), solo si esta acreditada; si no, DESCONOCIDO
#     (nunca 100 %). Orden E4 (P-06 = a): por Mi parte; «sin dato» al final; desempate por vencimiento y `entidad_id`.
#     La direccion del orden por Mi parte no esta fijada en el contrato: se implementa de mayor a menor y se eleva
#     como tarjeta (ver RESUMEN de la tarea 1217i PAT).
#   - S-B3UI-09 (§3.8): `actividad[].componentes[]` por naturaleza (CAPITAL, INTERESES, OTROS), cada uno con su Mi parte
#     tomada del EFECTO (efecto_atribuciones del actor propio), nunca de un porcentaje actual. Sin sumar naturalezas.
#     Naturaleza por efecto: DEUDA -> CAPITAL, GASTO -> INTERESES (como `pagos_de_intereses`), resto -> OTROS.
#   - S-B3UI-11 (§3.9): `condiciones` {vigente, historicas, futuras} y `revisar_tipo` decidido por el servidor
#     (MAS_ADELANTE mientras PAT-D siga pendiente). Solo proyecta `lhip._versiones`: sin calculo de revisiones ni de
#     elegibilidad (N2; M-N2-11). Un diferencial o indice nulo es DESCONOCIDO con valor null, nunca 0.
#   Los tres bloques son ADITIVOS: no cambian ninguna clave ya existente de la respuesta.
# Version: 0.1.0 (F06 1217i PAT · fichas 01, 09 y 11)
# ============================================================

from __future__ import annotations

import datetime as dt
import uuid
from decimal import Decimal
from typing import Any

from app.patrimonio.vistas import comun as c

CUOTA_ANTERIOR_PENDIENTE = "CUOTA_ANTERIOR_PENDIENTE"
FINANCIACION_TERMINADA = "FINANCIACION_TERMINADA"
SIN_PROXIMA_CUOTA = "SIN_PROXIMA_CUOTA"
CUOTA_DESCONOCIDA = "IMPORTE_DE_CUOTA_DESCONOCIDO"
REVISION_PAT_D = "PAT_D_PENDIENTE"
CAPITAL, INTERESES, OTROS = "CAPITAL", "INTERESES", "OTROS"
NATURALEZA = {"DEUDA": CAPITAL, "GASTO": INTERESES}
ORDEN_NATURALEZAS = (CAPITAL, INTERESES, OTROS)


def _dec(v: Any) -> Decimal | None:
    return None if v is None else Decimal(v)


# ------------------------------------------------------------------ 01 · cuota_proxima y orden E4
def cuota_proxima(cuotas: list[tuple], parts: list[tuple], yo: uuid.UUID | None, hoy: dt.date, *, moneda: str,
                  terminada: bool) -> dict[str, Any]:
    """`cuotas` = filas de `lhip._cuotas`: (numero, vencimiento, total, interes, capital, version, prevision_id,
    estado_prevision, cuenta, hecho_pago)."""
    vacia = {"estado": c.NO_APLICA, "total": None, "mi_parte": {"estado": c.NO_APLICA, "importe": None},
             "vencimiento": None}
    if terminada:
        return {**vacia, "motivo": FINANCIACION_TERMINADA}
    ordenadas = sorted(cuotas, key=lambda q: q[0])
    proxima = next((q for q in ordenadas if q[7] == "ABIERTA" and q[1] >= hoy), None)
    if proxima is None:
        return {**vacia, "motivo": SIN_PROXIMA_CUOTA}
    numero, venc, total = proxima[0], proxima[1], _dec(proxima[2])
    anterior = any(q[0] < numero and q[7] in ("ABIERTA", "OMITIDA") for q in ordenadas)
    motivo = CUOTA_ANTERIOR_PENDIENTE if anterior else None
    base = {"numero": numero, "vencimiento": str(venc), "motivo": motivo}
    if total is None:                                        # cuota desconocida -> DESCONOCIDO (no 0)
        return {**base, "estado": c.DESCONOCIDO, "total": None,
                "mi_parte": {"estado": c.DESCONOCIDO, "importe": None}, "motivo": motivo or CUOTA_DESCONOCIDA}
    if moneda != c.EUR:
        return {**base, "estado": c.NO_APLICA, "total": None, "motivo": c.MONEDA_DISTINTA,
                "mi_parte": {"estado": c.NO_APLICA, "importe": None}}
    pct = c.porcentaje_propio(parts, yo, venc)               # participacion a la FECHA DE VENCIMIENTO (P-05 = a)
    if pct is None:                                          # cuota conocida y participacion desconocida
        mi = {"estado": c.DESCONOCIDO, "importe": None, "motivo": c.PARTICIPACION_DESCONOCIDA}
    else:
        mi = {"estado": c.CONOCIDO, "importe": c.centimos(total * pct / c.CIEN)}
    return {**base, "estado": c.CONOCIDO, "total": c.centimos(total), "mi_parte": mi}


def clave_orden_e4(item: dict[str, Any]) -> tuple:
    """Clave de ordenacion E4 de un item de `listar`: Mi parte de la proxima cuota (mayor primero), «sin dato» al final
    (incluye DESCONOCIDO, NO_APLICA y cuota ausente), desempate por vencimiento (los sin vencimiento al final) y
    despues por `financiacion_id`."""
    cp = item.get("cuota_proxima") or {}
    importe = (cp.get("mi_parte") or {}).get("importe")
    venc = cp.get("vencimiento")
    return (importe is None, -Decimal(importe) if importe is not None else Decimal(0), venc is None, venc or "",
            item["financiacion_id"])


def ordenar_e4(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return sorted(items, key=clave_orden_e4)


# ------------------------------------------------------------------ 09 · actividad con componentes por naturaleza
def componentes_hecho(efectos: list[tuple]) -> list[dict[str, Any]]:
    """`efectos` = (tipo_efecto, importe_delta, estado_atribucion, atribuido_a_yo). `atribuido_a_yo` = Σ
    importe_atribuido del actor propio sobre ese efecto (0 si el efecto esta atribuido a otros); se ignora si el efecto
    no esta COMPLETA (sin evidencia de atribucion: desconocido, nunca 0). Una fila por naturaleza; sin sumar
    naturalezas entre si."""
    grupos: dict[str, list[tuple]] = {}
    for tipo, delta, est_atr, mia in efectos:
        grupos.setdefault(NATURALEZA.get(tipo, OTROS), []).append((tipo, Decimal(delta), est_atr, _dec(mia)))
    salida = []
    for nat in ORDEN_NATURALEZAS:
        if nat not in grupos:
            continue
        filas = grupos[nat]
        signo = Decimal(-1) if nat == CAPITAL else Decimal(1)      # DEUDA baja al pagar: el capital pagado va en positivo
        total = sum((f[1] for f in filas), c.CERO) * signo
        conocidas = [f for f in filas if f[2] == "COMPLETA" and f[3] is not None]
        if not conocidas:
            mi = {"estado": c.DESCONOCIDO, "importe": None}
        else:
            suma = sum((f[3] for f in conocidas), c.CERO) * signo
            mi = {"estado": c.CONOCIDO if len(conocidas) == len(filas) else c.PARCIAL, "importe": c.centimos(suma)}
        salida.append({"naturaleza": nat, "importe": c.centimos(total), "mi_parte": mi})
    return salida


# ------------------------------------------------------------------ 11 · condiciones (proyeccion, sin calculo)
def _campo(valor: Any) -> dict[str, Any]:
    return {"estado": c.DESCONOCIDO, "valor": None} if valor is None else {"estado": c.CONOCIDO, "valor": valor}


def _condicion(v: dict[str, Any]) -> dict[str, Any]:
    return {"vigente_desde": v["vigente_desde"], "tipo": v["tipo_interes"],
            "diferencial": _campo(v["diferencial"]), "indice": _campo(v["indice_referencia"])}


def condiciones(versiones: list[dict[str, Any]], hoy: dt.date) -> dict[str, Any]:
    """`versiones` = salida de `lhip._versiones` (ordenada por vigente_desde). Vigente = la de `vigente_desde` <= hoy
    mas reciente; historicas = el resto de las <= hoy; futuras = las > hoy."""
    pasadas = [v for v in versiones if v["vigente_desde"] <= hoy]
    futuras = [v for v in versiones if v["vigente_desde"] > hoy]
    vigente = pasadas[-1] if pasadas else None
    return {"condiciones": {"vigente": None if vigente is None else _condicion(vigente),
                            "historicas": [_condicion(v) for v in pasadas[:-1]],
                            "futuras": [_condicion(v) for v in futuras]},
            "revisar_tipo": {"disponible": False, "motivo": c.MAS_ADELANTE, "detalle": REVISION_PAT_D}}
