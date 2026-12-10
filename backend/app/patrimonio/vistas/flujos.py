# ============================================================
# GAPTO MOBILE 2027
# Fichero: flujos.py
# Ruta: backend/app/patrimonio/vistas/flujos.py
# Descripcion: L-PAT-B · rentas, gastos operativos y NOI por periodo [desde, hasta) y por vivienda (contrato base
#   F06-06 v0.4 §2.1, §4.1-§4.3 y §4.6; contrato tanda A §A3.2 y §A3.2 bis L-PAT-B, que manda). Solo lectura, sin DDL.
#   - Periodo [desde, hasta_exclusiva) en fechas locales; flujo por fecha_hecho. Un periodo que empieza en el futuro
#     -> NO_APLICA («no observado»); uno que termina en el futuro se recorta a hoy + 1 («hasta hoy»).
#   - Unidad: efecto_id; solo hechos ACTIVOS. Imputacion (§4.1): AFECTA_A de NIVEL EFECTO a una propiedad manda; a
#     varias -> sin imputar (DESCONOCIDO, nunca duplicado); sin vinculo de efecto, AFECTA_A de NIVEL HECHO a una sola
#     propiedad imputa los efectos elegibles del hecho (no el importe de cabecera); a varias -> sin imputar.
#   - Rentas = efectos INGRESO imputados. Gasto operativo = efectos GASTO imputados (las devoluciones, negativas,
#     restan en su fecha) EXCEPTO los de NATURALEZA FINANCIERA (AJ-TA-13), que se listan aparte como «costes ligados a
#     prestamos» y no entran en el NOI. Naturaleza financiera (regla FIN-NAT):
#       a) el efecto pertenece al hecho de pago de una cuota de una financiacion (cuota -> prevision -> hecho), o
#       b) el efecto, o su hecho a nivel de hecho, tiene AFECTA_A hacia una FINANCIACION (coste propio de ella).
#     Un gasto ordinario solo ASOCIADO a una financiacion (RELACIONADO_CON) o pagado con dinero de un prestamo NO se
#     excluye: sigue en el NOI. VALOR_ACTIVO (reforma, mejora) no es flujo del NOI: la reforma no cuenta en el mes.
#     Repercusiones reconocidas: no existen (REPERCUTIBLE_A sin writer, QD1); nada que descontar, y una prevista no
#     descuenta. Previsiones: nunca suman.
#   - Mi parte (§4.1): por efecto_atribuciones del actor propio. COMPLETA con el actor -> su importe; COMPLETA sin el
#     -> 0 acreditado; PARCIAL -> lo atribuido y el resultado PARCIAL; NO_DISPONIBLE -> DESCONOCIDO. Nunca se rellena
#     con el pagador, la cuenta ni la titularidad. Mi parte = Σ componentes con su atribucion a su fecha.
#   - Total: al 100 % de los efectos imputados a viviendas con participacion propia > 0 en algun dia del periodo.
#   - Moneda: un efecto en otra moneda se excluye con motivo (PARCIAL).
# Version: 0.1.0 (F06 0912L tanda A · A3)
# ============================================================

from __future__ import annotations

import datetime as dt
import uuid
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any

from app.patrimonio.vistas import comun as c

SIN_IMPUTAR_VARIAS = "IMPUTACION_A_VARIAS_VIVIENDAS_SIN_REPARTO"
ATRIBUCION_NO_DISPONIBLE = "ATRIBUCION_NO_DISPONIBLE"
ATRIBUCION_PARCIAL = "ATRIBUCION_PARCIAL"
HASTA_HOY = "HASTA_HOY"
REGLAS = "PAT-B v0.1.0"

SQL_EFECTOS = """
SELECT e.id, e.hecho_id, h.fecha_hecho, e.tipo_efecto, e.importe_delta, e.estado_atribucion, h.moneda,
       ARRAY(SELECT DISTINCT x.entidad_id FROM gapto.hecho_entidades x JOIN gapto.propiedades p ON p.entidad_id = x.entidad_id
              WHERE x.efecto_id = e.id AND x.tipo_relacion = 'AFECTA_A') AS props_efecto,
       ARRAY(SELECT DISTINCT x.entidad_id FROM gapto.hecho_entidades x JOIN gapto.propiedades p ON p.entidad_id = x.entidad_id
              WHERE x.hecho_id = e.hecho_id AND x.efecto_id IS NULL AND x.tipo_relacion = 'AFECTA_A') AS props_hecho,
       (SELECT a.importe_atribuido FROM gapto.efecto_atribuciones a WHERE a.efecto_id = e.id AND a.actor_id = %(yo)s)
         AS mia,
       (EXISTS (SELECT 1 FROM gapto.financiacion_cuotas q JOIN gapto.prevision_hechos ph ON ph.prevision_id = q.prevision_id
                 WHERE ph.hecho_id = e.hecho_id)
        OR EXISTS (SELECT 1 FROM gapto.hecho_entidades x JOIN gapto.financiaciones f ON f.entidad_id = x.entidad_id
                    WHERE x.tipo_relacion = 'AFECTA_A'
                      AND (x.efecto_id = e.id OR (x.hecho_id = e.hecho_id AND x.efecto_id IS NULL)))) AS financiero
  FROM gapto.hecho_efectos e
  JOIN gapto.hechos_financieros h ON h.id = e.hecho_id AND h.estado = 'ACTIVO'
 WHERE e.tipo_efecto IN ('GASTO', 'INGRESO') AND h.fecha_hecho >= %(desde)s AND h.fecha_hecho < %(hasta)s
 ORDER BY h.fecha_hecho, e.id
"""


@dataclass
class Suma:
    total: Decimal = c.CERO
    mia: Decimal = c.CERO
    motivos_total: set[str] = field(default_factory=set)
    motivos_mia: set[str] = field(default_factory=set)
    mia_desconocida: bool = False
    n: int = 0
    n_mia: int = 0          # efectos con Mi parte conocida (todo salvo NO_DISPONIBLE)

    def anadir(self, importe: Decimal, mia: Decimal | None, estado_atr: str) -> None:
        self.n += 1
        self.total += importe
        if estado_atr == "NO_DISPONIBLE":
            self.mia_desconocida = True
            self.motivos_mia.add(ATRIBUCION_NO_DISPONIBLE)
            return
        self.n_mia += 1
        self.mia += mia or c.CERO
        if estado_atr == "PARCIAL":
            self.motivos_mia.add(ATRIBUCION_PARCIAL)

    def json(self, signo: int = 1) -> dict[str, Any]:
        et = c.PARCIAL if self.motivos_total else c.CONOCIDO
        if self.mia_desconocida and self.n_mia == 0:
            em = c.DESCONOCIDO
        else:
            em = c.PARCIAL if (self.motivos_mia or self.motivos_total) else c.CONOCIDO
        return {"total": {"estado": et, "importe": c.centimos(signo * self.total), "motivos": sorted(self.motivos_total)},
                "mi_parte": {"estado": em, "importe": None if em == c.DESCONOCIDO else c.centimos(signo * self.mia),
                             "motivos": sorted(self.motivos_mia | self.motivos_total)}}


def _noi(rentas: Suma, gastos: Suma) -> dict[str, Any]:
    n = Suma(total=rentas.total - gastos.total, mia=rentas.mia - gastos.mia,
             motivos_total=rentas.motivos_total | gastos.motivos_total,
             motivos_mia=rentas.motivos_mia | gastos.motivos_mia,
             mia_desconocida=rentas.mia_desconocida or gastos.mia_desconocida, n=rentas.n + gastos.n,
             n_mia=rentas.n_mia + gastos.n_mia)
    return n.json()


def periodo(desde: dt.date, hasta_excl: dt.date, hoy: dt.date) -> tuple[str, dt.date, dt.date, list[str]]:
    if hasta_excl <= desde:
        raise ValueError("PERIODO_INVALIDO")
    if desde > hoy:
        return c.NO_APLICA, desde, hasta_excl, ["NO_OBSERVADO"]
    rotulos = []
    if hasta_excl > hoy + dt.timedelta(days=1):
        hasta_excl = hoy + dt.timedelta(days=1)
        rotulos.append(HASTA_HOY)
    return c.CONOCIDO, desde, hasta_excl, rotulos


def _viviendas(sesion, yo, desde: dt.date, hasta_excl: dt.date, propiedad_id: uuid.UUID | None) -> dict[uuid.UUID, str]:
    with sesion.conexion.cursor() as cur:
        cur.execute(
            "SELECT e.id, e.nombre FROM gapto.entidades e JOIN gapto.propiedades p ON p.entidad_id = e.id "
            "WHERE (%(pid)s::uuid IS NULL OR e.id = %(pid)s::uuid) AND EXISTS (SELECT 1 FROM gapto.entidad_participaciones x "
            "WHERE x.entidad_id = e.id AND x.actor_id = %(yo)s AND x.porcentaje > 0 AND x.vigente_desde < %(hasta)s "
            "AND (x.vigente_hasta IS NULL OR x.vigente_hasta >= %(desde)s)) ORDER BY e.nombre, e.id",
            {"pid": propiedad_id, "yo": yo, "desde": desde, "hasta": hasta_excl})
        return dict(cur.fetchall())


def leer(sesion, desde: dt.date, hasta_excl: dt.date, hoy: dt.date,
         propiedad_id: uuid.UUID | None = None) -> dict[str, Any]:
    estado, desde, hasta_excl, rotulos = periodo(desde, hasta_excl, hoy)
    cabecera = {"desde": str(desde), "hasta_exclusiva": str(hasta_excl), "hoy": str(hoy), "rotulos": rotulos,
                "reglas": REGLAS, "moneda": c.EUR}
    if estado == c.NO_APLICA:
        return {**cabecera, "estado": c.NO_APLICA}
    yo = c.actor_self(sesion)
    viviendas = _viviendas(sesion, yo, desde, hasta_excl, propiedad_id)
    cubos = {v: {"rentas": Suma(), "gastos": Suma(), "financieros": Suma()} for v in viviendas}
    sin_imputar = []
    with sesion.conexion.cursor() as cur:
        cur.execute(SQL_EFECTOS, {"yo": yo, "desde": desde, "hasta": hasta_excl})
        filas = cur.fetchall()
    for eid, hid, fecha, tipo, importe, estado_atr, moneda, p_ef, p_he, mia, financiero in filas:
        destinos = p_ef or p_he
        if not destinos:
            continue
        if len(set(destinos)) > 1:
            tocadas = [d for d in destinos if d in cubos]
            if tocadas:
                sin_imputar.append({"efecto_id": str(eid), "hecho_id": str(hid), "fecha": str(fecha),
                                    "motivo": SIN_IMPUTAR_VARIAS, "viviendas": sorted(str(d) for d in tocadas)})
                for d in tocadas:
                    for s in cubos[d].values():
                        s.motivos_total.add(SIN_IMPUTAR_VARIAS)
            continue
        destino = destinos[0]
        if destino not in cubos:
            continue
        cubo = cubos[destino]
        if moneda != c.EUR:
            for s in cubo.values():
                s.motivos_total.add(c.MONEDA_DISTINTA)
            continue
        clave = "rentas" if tipo == "INGRESO" else ("financieros" if financiero else "gastos")
        cubo[clave].anadir(Decimal(importe), None if mia is None else Decimal(mia), estado_atr)
    por_vivienda = []
    agregado = {"rentas": Suma(), "gastos": Suma(), "financieros": Suma()}
    for v, nombre in viviendas.items():
        cubo = cubos[v]
        for k, s in cubo.items():
            a = agregado[k]
            a.total += s.total
            a.mia += s.mia
            a.motivos_total |= s.motivos_total
            a.motivos_mia |= s.motivos_mia
            a.mia_desconocida |= s.mia_desconocida
            a.n += s.n
            a.n_mia += s.n_mia
        por_vivienda.append({"propiedad_id": str(v), "nombre": nombre, "rentas": cubo["rentas"].json(),
                             "gastos_operativos": cubo["gastos"].json(),
                             "costes_ligados_a_prestamos": cubo["financieros"].json(),
                             "noi": _noi(cubo["rentas"], cubo["gastos"])})
    return {**cabecera, "estado": c.CONOCIDO, "viviendas": por_vivienda,
            "agregado": {"rentas": agregado["rentas"].json(), "gastos_operativos": agregado["gastos"].json(),
                         "costes_ligados_a_prestamos": agregado["financieros"].json(),
                         "noi": _noi(agregado["rentas"], agregado["gastos"])} if viviendas else None,
            "sin_imputar": sin_imputar}
