# ============================================================
# GAPTO MOBILE 2027
# Fichero: rv3bis_recon_obs.py
# Ruta: scripts/migration_v3/rv3bis_recon_obs.py
# Descripcion: RV3-BIS / RV3-D007 (decision 17az, T-O3-04; 1220 RECON [SIN-ID]). Nucleo PURO de la reconstruccion de las 12
#   reglas recurrentes que O3 dejo en O3-NO-RECON y que el propietario marco «reconstruir» fila a fila (hoja LOCAL de
#   16 reglas; los datos y las observaciones reales NO estan aqui). No lee ficheros, reloj ni entorno; no conoce el
#   dataset. P5-RV3BIS (rv3bis_p5_transformacion.py, reconstruir_recon_obs) lo invoca y construye los hechos.
#   Reutiliza la aritmetica de calendario de rv3bis_recurrentes_o3.py (ancla = ultima fecha, sin deriva, dia 29-31
#   recortado, tope inferior en la fecha de inicio). Modos (la tabla regla -> modo vive en P5; aqui solo el criterio):
#     CONTADOR      opcion b) del handoff O3: tantas fechas como cobros hay en V3 (contador), hacia atras desde la ultima
#                   fecha, importe vigente, SIN rellenar hasta las esperadas ni mirar las omisiones (nº de cobros fijado).
#     ESPERADAS     T-O3-04-A: la observacion da el nº total de cobros que debieron darse (= esperadas); se rellena hasta ese nº.
#     GEMELA        T-O3-04-B: regla con una «gemela» (nuevo precio); la suma de cuotas de ambas = meses de propiedad de la
#                   vivienda desde la compra hasta el corte (meses de calendario, ambos inclusive); se corta en la fecha en que
#                   aparece la segunda (ninguna ocurrencia en o despues de su inicio).
#     OMISION       se respeta la fecha de omision de V3 (ultimo_omitido_on): la ocurrencia del calendario cuyo mes coincide
#                   con el de una omision conocida NO se cobro y se salta (no cuenta para el contador); la ultima fecha
#                   cobrada nunca se salta (una omision en su mes es un pago tardio). Nº de cobros = contador.
#     INGRESO       T-O3-04 fila 15: como CONTADOR, pero el hecho es un INGRESO recurrente (no REEMBOLSO ni deuda).
#     TRANSFERENCIA T-O3-04-C: como CONTADOR; el hecho es una TRANSFERENCIA neutra entre las cuentas de la regla V3.
#   Toda ocurrencia es INFERIDA y su importe, ESTIMADO (mismo criterio que O3).
# Version: 0.1.0 (F06 1220 RECON, decision 17az; RV3-D007)
# ============================================================
from __future__ import annotations

import importlib.util
import sys
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

_AQUI = Path(__file__).resolve().parent


def _cargar_o3():
    spec = importlib.util.spec_from_file_location("rv3bis_recurrentes_o3_recon", _AQUI / "rv3bis_recurrentes_o3.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules["rv3bis_recurrentes_o3_recon"] = mod
    spec.loader.exec_module(mod)
    return mod


O3 = _cargar_o3()

VERSION = "0.1.0"
# Marca de inferido SIN DDL (17ah T6), PROPIA de esta reconstruccion (distinta de O3 17AG y de RENT 17AW).
CODIGO_TRANSFORMACION = "RV3BIS_P5.17AZ-RECON_OBS"
VERSION_TRANSFORMACION = "17az-RECON.1"
ETIQUETA = O3.ETIQUETA  # «Reconstruido V3»

CONTADOR, ESPERADAS, GEMELA, OMISION, INGRESO, TRANSFERENCIA = (
    "CONTADOR", "ESPERADAS", "GEMELA", "OMISION", "INGRESO", "TRANSFERENCIA")
MODOS = (CONTADOR, ESPERADAS, GEMELA, OMISION, INGRESO, TRANSFERENCIA)

RECONSTRUIR, NO_RECONSTRUIR = O3.RECONSTRUIR, O3.NO_RECONSTRUIR
M_SIN_ULTIMA = O3.M_SIN_ULTIMA
M_POSTERIOR_CORTE = O3.M_POSTERIOR_CORTE
M_SIN_CONTADOR = O3.M_SIN_CONTADOR
M_INICIO_POSTERIOR = O3.M_INICIO_POSTERIOR
M_SIN_INICIO = "SIN_FECHA_DE_INICIO"
M_GEMELA_INCOMPLETA = "GEMELA_SIN_DATOS"
M_GEMELA_EXCEDE = "GEMELA_EXCEDE_LOS_MESES_DE_PROPIEDAD"
M_SIN_CUENTAS = "TRANSFERENCIA_SIN_CUENTAS"


class ErrorRecon(Exception):
    """Fallo cerrado tipado (el integrador lo eleva a ErrorP5)."""

    def __init__(self, codigo: str, detalle: str = ""):
        super().__init__(f"{codigo}: {detalle}")
        self.codigo = codigo


@dataclass
class DecisionObs:
    estado: str
    modo: str
    motivos: list = field(default_factory=list)
    fechas: list = field(default_factory=list)       # de la mas reciente a la mas antigua
    contador: int | None = None
    objetivo: int | None = None                      # nº de cobros que se pretendia generar
    esperadas: int | None = None
    descartadas_anteriores_al_inicio: int = 0        # objetivo - generadas por el tope inferior (fecha de inicio)
    recortes_fin_de_mes: int = 0
    saltadas_por_omision: int = 0                    # ocurrencias del calendario saltadas por omision conocida
    omisiones_sin_efecto: int = 0                    # fechas de omision que no coinciden con ninguna ocurrencia saltable

    def como_dict(self) -> dict:
        return {"estado": self.estado, "modo": self.modo, "motivos": list(self.motivos), "generadas": len(self.fechas),
                "contador": self.contador, "objetivo": self.objetivo, "esperadas": self.esperadas,
                "descartadas_anteriores_al_inicio": self.descartadas_anteriores_al_inicio,
                "recortes_fin_de_mes": self.recortes_fin_de_mes, "saltadas_por_omision": self.saltadas_por_omision,
                "omisiones_sin_efecto": self.omisiones_sin_efecto}


def meses_de_propiedad(adquisicion, corte) -> int:
    """Meses de calendario desde la compra hasta el corte, AMBOS inclusive (mismo criterio que `esperadas` de O3)."""
    a, c = O3.a_fecha(adquisicion), O3.a_fecha(corte)
    return O3.meses_entre(a, c) + 1 if c >= a else 0


def _serie(ultima: date, inicio: date, intervalo: int) -> list:
    """Todas las ocurrencias de la serie ancla-hacia-atras no anteriores al inicio, de la mas reciente a la mas antigua."""
    return O3.proyectar(ultima, intervalo, O3.caben(inicio, ultima, intervalo))


def decidir_obs(modo: str, periodicidad: str, inicio, ultima, contador, corte, omisiones=(), gemela_cuotas=None,
                gemela_inicio=None, adquisicion=None, cuentas_ok: bool = True) -> DecisionObs:
    """Clasifica y proyecta una regla ya decidida «reconstruir» por el propietario. Entradas ya normalizadas por P5
    (None = desconocido). `omisiones`: fechas de omision V3 conocidas (modo OMISION). `gemela_cuotas`: cuotas de la
    regla gemela (ya reconstruida); `gemela_inicio`: su primera fecha; `adquisicion`: fecha de compra de la vivienda."""
    if modo not in MODOS:
        raise ErrorRecon("S4_RECON_MODO_DESCONOCIDO", str(modo))
    intervalo = O3.intervalo_de(periodicidad)  # aborta ante una periodicidad nueva
    ini = O3.a_fecha(inicio) if inicio is not None else None
    ult = O3.a_fecha(ultima) if ultima is not None else None
    cor = O3.a_fecha(corte)
    cont = None
    if contador is not None:
        try:
            cont = int(contador)
        except (TypeError, ValueError):
            cont = None
        if cont is not None and cont != contador:
            cont = None
    motivos = []
    if ult is None:
        motivos.append(M_SIN_ULTIMA)
    elif ult > cor:
        motivos.append(M_POSTERIOR_CORTE)
    if ini is None:
        motivos.append(M_SIN_INICIO)
    elif ult is not None and ini > ult:
        motivos.append(M_INICIO_POSTERIOR)
    if modo != ESPERADAS and modo != GEMELA and (cont is None or cont <= 0):
        motivos.append(M_SIN_CONTADOR)
    if modo == TRANSFERENCIA and not cuentas_ok:
        motivos.append(M_SIN_CUENTAS)
    if modo == GEMELA and (gemela_cuotas is None or gemela_inicio is None or adquisicion is None):
        motivos.append(M_GEMELA_INCOMPLETA)
    esp = None
    if not motivos:
        esp = O3.esperadas(ini, ult, intervalo)
    objetivo = None
    cadena: list = []
    saltadas = sin_efecto = 0
    if not motivos:
        serie = _serie(ult, ini, intervalo)
        if modo in (CONTADOR, INGRESO, TRANSFERENCIA):
            objetivo = cont
            cadena = serie[:objetivo]
        elif modo == ESPERADAS:
            objetivo = esp
            cadena = serie[:objetivo]
        elif modo == OMISION:
            objetivo = cont
            meses = {(O3.a_fecha(o).year, O3.a_fecha(o).month) for o in omisiones}
            elegibles, saltadas_l = [], []
            for k, f in enumerate(serie):
                if k > 0 and (f.year, f.month) in meses:  # la ultima fecha cobrada nunca se salta
                    saltadas_l.append(f)
                else:
                    elegibles.append(f)
            cadena = elegibles[:objetivo]
            if cadena:
                saltadas = sum(1 for f in saltadas_l if f > cadena[-1])
            usados = {(f.year, f.month) for f in saltadas_l}
            sin_efecto = sum(1 for m in meses if m not in usados)
        else:  # GEMELA
            total = meses_de_propiedad(adquisicion, cor)
            objetivo = total - int(gemela_cuotas)
            if objetivo < 0:
                motivos.append(M_GEMELA_EXCEDE)
            else:
                gi = O3.a_fecha(gemela_inicio)
                cadena = [f for f in serie if f < gi][:objetivo]  # se corta donde aparece la segunda
    if motivos:
        return DecisionObs(NO_RECONSTRUIR, modo, motivos, [], cont, objetivo, esp)
    n = len(cadena)
    recortes = sum(1 for f in cadena if f.day != ult.day)
    return DecisionObs(RECONSTRUIR, modo, [], cadena, cont, objetivo, esp, (objetivo or 0) - n, recortes,
                       saltadas, sin_efecto)
