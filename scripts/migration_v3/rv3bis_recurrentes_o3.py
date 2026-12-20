# ============================================================
# GAPTO MOBILE 2027
# Fichero: rv3bis_recurrentes_o3.py
# Ruta: scripts/migration_v3/rv3bis_recurrentes_o3.py
# Descripcion: RV3-BIS / RV3-D007 (decisiones 17ag, 17ah, 17ai, 17al; mandato RECURRENTES_O3 F2, F06-93).
#   Nucleo PURO de la reconstruccion trazable del historico de reglas recurrentes V3: aritmetica de calendario,
#   proyeccion hacia atras desde la ultima fecha y clasificacion de cada regla (reconstruir / no reconstruir y por
#   que). No lee ficheros, reloj ni entorno; no conoce el dataset. P5-RV3BIS (rv3bis_p5_transformacion.py) lo
#   invoca y construye los hechos INFERIDOS.
#   Contrato (RV3_Regresion_V3 §28, Migration_V3 enmienda 17ag):
#     - ocurrencia k = ultima fecha - k x intervalo, SIEMPRE desde el ancla de la ultima fecha (F04-D020: aritmetica
#       de calendario origen + k x intervalo; nunca encadenando desde la ocurrencia anterior: sin deriva 31->28->28);
#       si el mes destino no tiene el dia del ancla, se recorta al ultimo dia del mes (T1, dia 29-31).
#     - periodicidades: MENSUAL (1 mes), SEMESTRAL (6), ANUAL (12). Cualquier otra aborta (fail cerrado).
#     - T1 (17ah, recomendada): se reconstruyen las inequivocas (contador = ocurrencias esperadas entre inicio y
#       ultima fecha) y las de dia 29-31 con recorte; contador mayor que lo que cabe -> tope inferior en la fecha de
#       inicio con registro del exceso; NO se reconstruyen (y se listan para decision una a una) las de contador
#       menor que lo esperado, con omisiones, sin ultima fecha, sin contador valido, con inicio posterior a la
#       ultima fecha o con ultima fecha posterior al corte.
#     - el criterio de inequivocidad es interno del estudio 17ac: NO demuestra que los cobros ocurrieran en esas
#       fechas; por eso toda ocurrencia es INFERIDA y su importe, ESTIMADO.
# Version: 0.1.0 (F06 1220 O3 F2, decisiones 17ag/17ah/17ai/17al; RV3-D007)
# ============================================================
from __future__ import annotations

import calendar
from dataclasses import dataclass, field
from datetime import date

VERSION = "0.1.0"
# Marca de inferido SIN DDL (17ah T6): mapeos_importacion.transformacion_codigo / transformacion_version.
CODIGO_TRANSFORMACION = "RV3BIS_P5.17AG-RECONSTRUCCION"
VERSION_TRANSFORMACION = "17ag-O3.1"
ETIQUETA = "Reconstruido V3"
INTERVALO_MESES = {"MENSUAL": 1, "SEMESTRAL": 6, "ANUAL": 12}

# estados y motivos (la lista de NO reconstruidas se decide una a una por Moisés, 17ah T1)
RECONSTRUIR, NO_RECONSTRUIR = "RECONSTRUIR", "NO_RECONSTRUIR"
M_SIN_ULTIMA = "SIN_ULTIMA_FECHA"
M_POSTERIOR_CORTE = "POSTERIOR_AL_CORTE"
M_SIN_CONTADOR = "CONTADOR_AUSENTE_O_NO_POSITIVO"
M_INICIO_POSTERIOR = "INICIO_POSTERIOR_A_LA_ULTIMA_FECHA"
M_OMISIONES = "CON_OMISIONES"
M_CONTADOR_MENOR = "CONTADOR_MENOR_QUE_LO_ESPERADO"


class ErrorO3(Exception):
    """Fallo cerrado tipado (el integrador lo eleva a ErrorP5)."""

    def __init__(self, codigo: str, detalle: str = ""):
        super().__init__(f"{codigo}: {detalle}")
        self.codigo = codigo


def a_fecha(texto) -> date:
    if isinstance(texto, date):
        return texto
    return date.fromisoformat(str(texto)[:10])


def meses_entre(a: date, b: date) -> int:
    """Meses de calendario entre dos fechas (b - a), por año y mes, sin mirar el dia."""
    return (b.year - a.year) * 12 + (b.month - a.month)


def desplazar_meses(ancla: date, meses: int) -> date:
    """ancla + meses (puede ser negativo), conservando el dia del ANCLA y recortando al ultimo dia del mes."""
    total = ancla.year * 12 + (ancla.month - 1) + meses
    anio, mes0 = divmod(total, 12)
    mes = mes0 + 1
    return date(anio, mes, min(ancla.day, calendar.monthrange(anio, mes)[1]))


def intervalo_de(periodicidad: str) -> int:
    try:
        return INTERVALO_MESES[str(periodicidad)]
    except KeyError:
        raise ErrorO3("S4_O3_PERIODICIDAD_NO_SOPORTADA", str(periodicidad)) from None


def proyectar(ultima: date, intervalo: int, n: int) -> list:
    """n ocurrencias hacia atras desde la ultima fecha (la primera es la propia ultima fecha), de la mas reciente a
    la mas antigua. Cada una se calcula desde el ancla, no desde la anterior."""
    if n < 0 or intervalo <= 0:
        raise ErrorO3("S9_O3_PROYECCION_INVALIDA", f"n={n} intervalo={intervalo}")
    return [desplazar_meses(ultima, -k * intervalo) for k in range(n)]


def esperadas(inicio: date, ultima: date, intervalo: int) -> int:
    """Ocurrencias esperadas por el criterio del estudio 17ac: meses de calendario entre inicio y ultima fecha, entre el
    intervalo, mas la propia ultima."""
    return meses_entre(inicio, ultima) // intervalo + 1 if ultima >= inicio else 0


def caben(inicio: date, ultima: date, intervalo: int) -> int:
    """Ocurrencias de la serie ancla-hacia-atras que no son anteriores a la fecha de inicio (tope inferior estricto)."""
    n = 0
    while desplazar_meses(ultima, -n * intervalo) >= inicio:
        n += 1
        if n > 100000:
            raise ErrorO3("S9_O3_PROYECCION_INVALIDA", "tope de iteraciones")
    return n


@dataclass
class Decision:
    estado: str
    motivos: list = field(default_factory=list)
    fechas: list = field(default_factory=list)       # ocurrencias a generar (de la mas reciente a la mas antigua)
    contador: int | None = None
    esperadas: int | None = None
    descartadas_anteriores_al_inicio: int = 0         # exceso del contador que cae antes del inicio (T1)
    recortes_fin_de_mes: int = 0                      # ocurrencias cuyo dia se recorto (dia 29-31)

    def como_dict(self) -> dict:
        return {"estado": self.estado, "motivos": list(self.motivos), "generadas": len(self.fechas),
                "contador": self.contador, "esperadas": self.esperadas,
                "descartadas_anteriores_al_inicio": self.descartadas_anteriores_al_inicio,
                "recortes_fin_de_mes": self.recortes_fin_de_mes}


def decidir(periodicidad: str, inicio, ultima, contador, omitidos, corte) -> Decision:
    """Clasifica una regla recurrente. Las entradas ya vienen normalizadas por P5 (None = desconocido).
    `omitidos`: omitido_count (None o 0 = sin omisiones)."""
    intervalo = intervalo_de(periodicidad)  # aborta ante una periodicidad nueva
    motivos = []
    ini = a_fecha(inicio) if inicio is not None else None
    ult = a_fecha(ultima) if ultima is not None else None
    cor = a_fecha(corte)
    cont = None
    if contador is not None:
        try:
            cont = int(contador)
        except (TypeError, ValueError):
            cont = None
        if cont is not None and cont != contador:  # un contador no entero no es un contador
            cont = None
    if ult is None:
        motivos.append(M_SIN_ULTIMA)
    elif ult > cor:
        motivos.append(M_POSTERIOR_CORTE)
    if cont is None or cont <= 0:
        motivos.append(M_SIN_CONTADOR)
    if ult is not None and ini is not None and ini > ult:
        motivos.append(M_INICIO_POSTERIOR)
    if omitidos is not None and omitidos != 0:
        motivos.append(M_OMISIONES)
    esp = None
    if ult is not None and ini is not None and ini <= ult and cont is not None and cont > 0:
        esp = esperadas(ini, ult, intervalo)
        if cont < esp:  # los motivos solapan: se acumulan para que la lista de decision los vea todos
            motivos.append(M_CONTADOR_MENOR)
    if motivos:
        return Decision(NO_RECONSTRUIR, motivos, [], cont, esp)
    # contador == esperado (inequivoca) o mayor (tope inferior): nunca antes del inicio
    n = min(cont, caben(ini, ult, intervalo))
    fechas = proyectar(ult, intervalo, n)
    recortes = sum(1 for f in fechas if f.day != ult.day)
    return Decision(RECONSTRUIR, [], fechas, cont, esp, cont - n, recortes)
