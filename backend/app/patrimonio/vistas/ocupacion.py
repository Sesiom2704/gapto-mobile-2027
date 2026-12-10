# ============================================================
# GAPTO MOBILE 2027
# Fichero: ocupacion.py
# Ruta: backend/app/patrimonio/vistas/ocupacion.py
# Descripcion: L-PAT-C · ocupacion por periodo de cada vivienda (contrato base F06-06 v0.4 §6 y contrato tanda A
#   §A3.2 bis L-PAT-C). Solo lectura, sin DDL. Calculo por dias, puro sobre las filas leidas.
#   - Ventana efectiva = periodo [desde, hasta) ∩ tenencia (fecha_adquisicion <= dia < fecha_salida_patrimonio y
#     participacion propia > 0 ese dia) ∩ dias <= hoy. Cero dias -> NO_APLICA.
#   - Contratos validos: FORMALIZADO con fecha_inicio (sin borradores ni cancelados). Cubre desde fecha_inicio hasta:
#     fecha_fin_real incluida; si no hay, fecha_fin_prevista incluida si no ha vencido; si no hay ninguna, hoy.
#     Con fin previsto VENCIDO y sin fin real, los dias posteriores al fin previsto NO son ocupacion: se cuentan aparte
#     como «sin confirmar» y el resultado es PARCIAL.
#   - Union de intervalos (ROT-TAD-09): un dia cubierto por varios contratos cuenta una vez. Un contrato de vivienda
#     completa cubre todas las habitaciones. Solape de dos contratos de la misma habitacion o de vivienda completa con
#     uno de habitacion: se une y se marca PARCIAL con SOLAPE_INCOMPATIBLE. Habitacion fuera de rango: PARCIAL.
#   - Viviendas por habitaciones (algun contrato HABITACION): confirmada = dias-habitacion ocupados / (dias x
#     habitaciones). Viviendas completas: dias con contrato de vivienda / dias. Nunca mas del 100 %.
#   - Numero de habitaciones sin historia: se acredita desde el ultimo cambio auditado de `habitaciones` (o desde la
#     compra si la auditoria muestra el alta con ese valor y ningun cambio). Los dias anteriores no se proyectan: se
#     excluyen del calculo con NUMERO_HABITACIONES_NO_ACREDITADO (PARCIAL; DESCONOCIDO si no queda ninguno). Sin
#     numero de habitaciones: DESCONOCIDO.
#   - Mi parte no cambia la ocupacion fisica (una sola base).
# Version: 0.1.0 (F06 0912L tanda A · A3)
# ============================================================

from __future__ import annotations

import datetime as dt
import uuid
from decimal import Decimal
from typing import Any

from app.comun.fecha_funcional import zona_owner
from app.patrimonio.vistas import comun as c
from app.patrimonio.vistas.flujos import periodo

SIN_CONFIRMAR = "DIAS_SIN_CONFIRMAR_TRAS_FIN_PREVISTO"
SOLAPE = "SOLAPE_INCOMPATIBLE"
FUERA_DE_RANGO = "HABITACION_FUERA_DE_RANGO"
HAB_NO_ACREDITADO = "NUMERO_HABITACIONES_NO_ACREDITADO"
SIN_HABITACIONES = "SIN_NUMERO_DE_HABITACIONES"
UN_DIA = dt.timedelta(days=1)


def _dias(desde: dt.date, hasta_excl: dt.date) -> list[dt.date]:
    n = (hasta_excl - desde).days
    return [desde + dt.timedelta(days=i) for i in range(max(n, 0))]


def cobertura(contrato: dict[str, Any], hoy: dt.date) -> tuple[dt.date, dt.date | None, dt.date | None]:
    """(inicio, fin_confirmado incluido, fin_sin_confirmar incluido o None)."""
    ini, real, prev = contrato["fecha_inicio"], contrato["fecha_fin_real"], contrato["fecha_fin_prevista"]
    if real is not None:
        return ini, real, None
    if prev is not None and prev >= hoy:
        return ini, prev, None
    if prev is not None:                                   # vencido sin fin real
        return ini, prev, hoy
    return ini, hoy, None


def acreditado_desde(sesion, propiedad_id: uuid.UUID, adquisicion: dt.date | None) -> dt.date | None:
    """Fecha desde la que el numero de habitaciones actual esta acreditado (None: sin evidencia)."""
    z = zona_owner(sesion)
    with sesion.conexion.cursor() as cur:
        cur.execute("SELECT created_at, datos_antes -> 'habitaciones', datos_despues -> 'habitaciones' "
                    "FROM gapto.auditoria WHERE tabla = 'propiedades' AND registro_id = %s "
                    "AND datos_despues ? 'habitaciones' ORDER BY created_at, id", (propiedad_id,))
        filas = cur.fetchall()
    cambios = [f for f in filas if f[1] is None or f[1] != f[2]]
    if not cambios:
        return None
    ultimo = cambios[-1]
    if ultimo is cambios[0] and ultimo[1] is None:          # alta con ese valor y nunca cambio
        return adquisicion or ultimo[0].astimezone(z).date()
    return ultimo[0].astimezone(z).date()


def calcular(contratos: list[dict[str, Any]], habitaciones: int | None, dias: list[dt.date], hoy: dt.date,
             desde_acreditado: dt.date | None) -> dict[str, Any]:
    """Puro: ocupacion de una vivienda sobre los dias de su ventana efectiva."""
    if not dias:
        return {"estado": c.NO_APLICA, "valor": None, "motivos": ["VENTANA_VACIA"]}
    validos = [k for k in contratos if k["estado_documental"] == "FORMALIZADO" and k["fecha_inicio"] is not None]
    por_hab = any(k["tipo_contrato"] == "HABITACION" for k in validos)
    motivos: set[str] = set()
    n_hab = habitaciones if por_hab else 1
    if por_hab and not habitaciones:
        return {"estado": c.DESCONOCIDO, "valor": None, "motivos": [SIN_HABITACIONES]}
    if por_hab:
        dias_ok = [d for d in dias if desde_acreditado is not None and d >= desde_acreditado]
        if len(dias_ok) < len(dias):
            motivos.add(HAB_NO_ACREDITADO)
        if not dias_ok:
            return {"estado": c.DESCONOCIDO, "valor": None, "motivos": sorted(motivos)}
        dias = dias_ok
    conjunto = set(dias)
    ocupados: set[tuple[dt.date, int]] = set()
    sin_conf: set[tuple[dt.date, int]] = set()
    vistos: dict[tuple[dt.date, int], int] = {}
    for k in validos:
        if por_hab and k["tipo_contrato"] == "HABITACION":
            if k["habitacion"] is None or k["habitacion"] > n_hab:
                motivos.add(FUERA_DE_RANGO)
                continue
            habs = [k["habitacion"]]
        elif k["tipo_contrato"] in ("ALQUILER_VIVIENDA", "HABITACION"):
            habs = list(range(1, n_hab + 1))
        else:
            continue
        ini, fin, fin_sc = cobertura(k, hoy)
        d = ini
        while fin is not None and d <= fin:
            if d in conjunto:
                for h in habs:
                    if (d, h) in vistos:
                        motivos.add(SOLAPE)
                    vistos[(d, h)] = 1
                    ocupados.add((d, h))
            d += UN_DIA
        if fin_sc is not None:
            d = (fin or ini) + UN_DIA
            while d <= fin_sc:
                if d in conjunto:
                    for h in habs:
                        sin_conf.add((d, h))
                d += UN_DIA
    sin_conf -= ocupados
    if sin_conf:
        motivos.add(SIN_CONFIRMAR)
    disponibles = len(dias) * n_hab
    valor = Decimal(len(ocupados)) / Decimal(disponibles) * c.CIEN
    return {"estado": c.PARCIAL if motivos else c.CONOCIDO, "valor": str(valor.quantize(c.CENTIMO)),
            "dias_ocupados": len(ocupados), "dias_disponibles": disponibles, "dias_sin_confirmar": len(sin_conf),
            "habitaciones": n_hab if por_hab else None, "por_habitaciones": por_hab, "motivos": sorted(motivos)}


def leer(sesion, desde: dt.date, hasta_excl: dt.date, hoy: dt.date,
         propiedad_id: uuid.UUID | None = None) -> dict[str, Any]:
    estado, desde, hasta_excl, rotulos = periodo(desde, hasta_excl, hoy)
    cab = {"desde": str(desde), "hasta_exclusiva": str(hasta_excl), "hoy": str(hoy), "rotulos": rotulos}
    if estado == c.NO_APLICA:
        return {**cab, "estado": c.NO_APLICA, "viviendas": []}
    yo = c.actor_self(sesion)
    with sesion.conexion.cursor() as cur:
        cur.execute("SELECT e.id, e.nombre, p.fecha_adquisicion, p.fecha_salida_patrimonio, p.habitaciones "
                    "FROM gapto.entidades e JOIN gapto.propiedades p ON p.entidad_id = e.id "
                    "WHERE (%s::uuid IS NULL OR e.id = %s::uuid) ORDER BY e.nombre, e.id", (propiedad_id, propiedad_id))
        props = cur.fetchall()
        cur.execute("SELECT propiedad_entidad_id, tipo_contrato, habitacion, estado_documental, fecha_inicio, "
                    "fecha_fin_prevista, fecha_fin_real FROM gapto.contratos ORDER BY entidad_id")
        cols = ("propiedad", "tipo_contrato", "habitacion", "estado_documental", "fecha_inicio", "fecha_fin_prevista",
                "fecha_fin_real")
        contratos = [dict(zip(cols, f)) for f in cur.fetchall()]
    parts = c.participaciones(sesion, "entidad_participaciones", "entidad_id", [p[0] for p in props])
    salida = []
    for pid, nombre, adq, sal, habs in props:
        dias = [d for d in _dias(desde, hasta_excl)
                if d <= hoy and (adq is None or adq <= d) and (sal is None or d < sal)
                and (c.porcentaje_propio(parts[pid], yo, d) or c.CERO) > 0]
        if not dias and not any(c.porcentaje_propio(parts[pid], yo, d) for d in _dias(desde, hasta_excl)):
            continue                                       # vivienda ajena en todo el periodo: fuera
        suyos = [k for k in contratos if k["propiedad"] == pid]
        salida.append({"propiedad_id": str(pid), "nombre": nombre,
                       **calcular(suyos, habs, dias, hoy, acreditado_desde(sesion, pid, adq))})
    return {**cab, "estado": c.CONOCIDO, "viviendas": salida}
