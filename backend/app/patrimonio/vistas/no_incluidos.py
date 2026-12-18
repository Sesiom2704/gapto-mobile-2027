# ============================================================
# GAPTO MOBILE 2027
# Fichero: no_incluidos.py
# Ruta: backend/app/patrimonio/vistas/no_incluidos.py
# Descripcion: L-PAT-A · R3 · `no_incluidos` («Que falta»), contrato de lectores PAT v0.9 §3.10 (AJ-C40-19, P-16 = a).
#   Calculo puro, sin SQL: recibe los componentes que L-PAT-A ya construyo. Sin DDL ni endpoint nuevo.
#   Clases (sin imponer enums literales de cara al cliente):
#     (b) familia reservada para una fase posterior: tarjetas (F07). Aviso GENERAL, sin recuento (P-16 = a).
#     (c) componente pendiente de contrato: fianzas (A4, A9-D) e inversiones. Aviso GENERAL, sin recuento ni importes.
#     (e) informacion necesaria desconocida: los motivos de DESCONOCIDO/PARCIAL que L-PAT-A ya emite, por familia,
#         sin calculo nuevo. Solo componentes visibles: un componente `oculto` (renta con el flag apagado, 13p-3) no
#         genera NINGUNA entrada, ni su causa generica.
#   NO se emiten: (a) familia no soportada por decision de alcance (sin lista acreditada en el contrato: STOP de
#   pieza, se eleva) y (d) posiciones existentes no incluidas (sin fuente autoritativa acreditada: STOP, AJ-C47-01 d).
#   Nunca hay aviso personalizado de fianzas, inversiones ni tarjetas, aunque existan en la base.
# Version: 0.1.0 (F06 1217i PAT · R3)
# ============================================================

from __future__ import annotations

from typing import Any, Iterable

from app.patrimonio.vistas import comun as c

CLASE_B, CLASE_C, CLASE_E = "B", "C", "E"
TARJETAS, FIANZAS, INVERSIONES = "TARJETAS", "FIANZAS", "INVERSIONES"
RESERVADA_F07 = "RESERVADA_HASTA_F07"
PENDIENTE_CONTRATO_FIANZAS = "PENDIENTE_DE_CONTRATO_A4_A9D"
PENDIENTE_CONTRATO_INVERSIONES = "PENDIENTE_DE_CONTRATO"

# Motivos que no son «informacion desconocida» (no entran en la clase e)
_NO_E = {c.NO_EXPUESTOS, c.TARJETA_FUERA, c.SIN_COMPONENTES}


def _aviso(clase: str, familia: str, motivo: str, personalizado: bool) -> dict[str, Any]:
    return {"clase": clase, "familia": familia, "motivo": motivo, "personalizado": personalizado}


def generales() -> list[dict[str, Any]]:
    """Avisos generales de las clases (b) y (c): no dependen de los datos del owner (`personalizado = false`)."""
    return [_aviso(CLASE_B, TARJETAS, RESERVADA_F07, False),
            _aviso(CLASE_C, FIANZAS, PENDIENTE_CONTRATO_FIANZAS, False),
            _aviso(CLASE_C, INVERSIONES, PENDIENTE_CONTRATO_INVERSIONES, False)]


def construir(componentes: Iterable[c.Componente]) -> list[dict[str, Any]]:
    """Lista ordenada y sin duplicados: generales + (familia, motivo) de la clase (e) de los componentes visibles."""
    salida = generales()
    vistos: set[tuple[str, str]] = set()
    for comp in componentes:
        if comp.oculto or comp.estado == c.MAS_ADELANTE:
            continue
        if comp.estado not in (c.DESCONOCIDO, c.NO_APLICA, c.PARCIAL):
            continue
        for motivo in comp.motivos:
            if motivo in _NO_E or (comp.tipo, motivo) in vistos:
                continue
            vistos.add((comp.tipo, motivo))
            salida.append(_aviso(CLASE_E, comp.tipo, motivo, True))
    salida[3:] = sorted(salida[3:], key=lambda a: (a["familia"], a["motivo"]))
    return salida
