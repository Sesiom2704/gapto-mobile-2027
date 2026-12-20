# ============================================================
# GAPTO MOBILE 2027
# Fichero: rv3_p8_variante_efectiva.py
# Ruta: scripts/migration_v3/rv3_p8_variante_efectiva.py
# Descripcion: RV3 / P8 VARIANTE EFECTIVA (decision 17m, T-R6-P8 opcion a; F06-93). Artefacto APARTE: el P8 certificado
#              (rv3_p8_reconciliacion.py y rv3_p8_material.py) NO se modifica ni se importa con otro nombre que el suyo.
#              La variante carga una COPIA PRIVADA del P8 (modulo propio, no registrado en sys.modules) y sustituye en esa
#              copia, y solo en ella, las constantes BASE de B0 por valores esperados DERIVADOS de la fuente efectiva:
#                R03/R04/R16  = filas de B0 por contenedor + altas - bajas - apartadas, con altas y bajas del delta B0<->S1
#                               contractual y apartadas de la hoja de exclusiones (17f/17k); independientes de la BD y de P5.
#                R09/R11      = columnas de la fuente efectiva (liquidez de cuentas_bancarias; capital_pendiente, cuotas y
#                               prestamos de prestamo/prestamo_cuota), normalizadas con las mismas reglas de P3.
#                R10          = recuentos del dataset P5 efectivo (hash autorizado): transferencias/ajustes/movimientos son
#                               una consecuencia de las reglas de P5, no una columna de la fuente (derivacion NO independiente
#                               de P5; la protege la igualdad material BD = dataset de P8 material).
#                R15          = 0 inversiones si P5 declara SIN_INVERSIONES_17F (17f-1) y la cuenta de ahorro derivada presente.
#                R26          = las tablas sin clasificar solo se clasifican si se cumple su condicion (cierres: igual al R16
#                               derivado; inversion*: SIN_INVERSIONES_17F y 0 filas en la BD); si no, siguen FAIL.
#              Ademas EF-01 (coherencia): la fuente efectiva recibida tiene exactamente las filas B0 + altas - bajas - apartadas
#              por contenedor; si no, la variante NO supera aunque ningun R falle.
#              Sin base de datos, sin credenciales, sin datos reales: recibe dataset material y fuente ya construidos.
#              R01, R02, R08, R12, R13 y el resto conservan su regla y su BASE de B0 (la variante no relaja nada mas).
# Version: 0.1.0 (F06 1217t P8, decision 17m)
# ============================================================
from __future__ import annotations

import importlib.util
from decimal import Decimal
from pathlib import Path

VERSION = "0.1.0"
_AQUI = Path(__file__).resolve().parent
NOMBRE_COPIA_PRIVADA = "rv3_p8_reconciliacion_copia_variante_efectiva"
C_CIERRE, C_CIERRE_DET = "public.cierre_mensual", "public.cierre_mensual_detalle"
C_CUENTAS, C_PRESTAMO, C_CUOTA, C_INVERSION = ("public.cuentas_bancarias", "public.prestamo", "public.prestamo_cuota",
                                               "public.inversion")
TABLAS_INVERSION = ("inversiones", "inversion_valoraciones", "inversion_objetivos_versiones")
TXT_CIERRES = ("cierres V3 efectivos = B0 + altas del delta contractual B0<->S1 - bajas - apartadas (R16 derivado); "
               "la tabla de cierres crece solo por esa regla")
TXT_INVERSION = "17f-1: las inversiones V3 quedan fuera de la copia de trabajo (SIN_INVERSIONES_17F); 0 filas en la BD"


class ErrorVariante(Exception):
    pass


def cargar_p8_privado():
    """Copia privada del P8 certificado: mismo fichero, otro modulo; el modulo certificado queda intacto."""
    spec = importlib.util.spec_from_file_location(NOMBRE_COPIA_PRIVADA, _AQUI / "rv3_p8_reconciliacion.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _ajustes(a: dict) -> tuple:
    if not isinstance(a, dict) or set(a) - {"altas", "bajas", "apartadas"} or not {"altas", "bajas", "apartadas"} <= set(a):
        raise ErrorVariante("AJUSTES_INVALIDOS: se exigen altas, bajas y apartadas (por contenedor)")
    for k, d in a.items():
        for c, n in d.items():
            if not isinstance(n, int) or isinstance(n, bool) or n < 0:
                raise ErrorVariante(f"AJUSTES_INVALIDOS: {k}/{c}")
    return a["altas"], a["bajas"], a["apartadas"]


def filas_esperadas(fuente_b0: dict, ajustes: dict) -> dict:
    """contenedor -> filas B0 + altas - bajas - apartadas (independiente de la BD, de P5 y de la fuente efectiva)."""
    altas, bajas, apart = _ajustes(ajustes)
    out = {}
    for c in set(fuente_b0) | set(altas) | set(bajas) | set(apart):
        n = len(fuente_b0.get(c, {})) + altas.get(c, 0) - bajas.get(c, 0) - apart.get(c, 0)
        if n < 0:
            raise ErrorVariante(f"AJUSTES_INCOHERENTES: {c} quedaria con {n} filas")
        out[c] = n
    return out


def _conocido(fu, cont, col, fila, ctx):
    c = fu.normalizar(cont, col, fila.get(col), fila, ctx)
    return c.valor if c.estado in (fu.CONOCIDO, getattr(fu, "REAL_141", fu.CONOCIDO)) else None


def derivar_esperados(P5, P8, fuente_b0: dict, fuente: dict, ds_p5, ajustes: dict) -> dict:
    """BASE de la variante. Devuelve {"BASE": ..., "origen": {Rxx: texto}} (BASE con la misma forma que P8.BASE)."""
    fu = P5.fu
    fil = filas_esperadas(fuente_b0, ajustes)
    base = dict(P8.BASE)
    origen = {}
    base["R03"] = sum(fil.values())
    origen["R03"] = "filas B0 + altas - bajas - apartadas"
    base["R04"] = sum(fil.get(c, 0) for c in P5.CONTENEDORES_OPERATIVOS)
    origen["R04"] = "operativas B0 + altas - bajas - apartadas"
    base["R16"] = (fil.get(C_CIERRE, 0), fil.get(C_CIERRE_DET, 0))
    origen["R16"] = "cierres y detalles B0 + altas - bajas - apartadas"
    ctx = fu.contexto_de(fuente)
    s9 = Decimal(0)
    for fila in fuente.get(C_CUENTAS, {}).values():
        v = _conocido(fu, C_CUENTAS, "liquidez", fila, ctx)
        if v is not None:
            s9 += Decimal(str(v))
    base["R09"] = s9
    origen["R09"] = "suma de liquidez conocida de cuentas_bancarias de la fuente efectiva"
    deuda = Decimal(0)
    for fila in fuente.get(C_PRESTAMO, {}).values():
        v = _conocido(fu, C_PRESTAMO, "capital_pendiente", fila, ctx)
        if v is not None:
            deuda += Decimal(str(v))
    base["R11"] = (len(fuente.get(C_PRESTAMO, {})), len(fuente.get(C_CUOTA, {})), deuda)
    origen["R11"] = "prestamos, cuotas y capital_pendiente de la fuente efectiva"
    F = ds_p5.filas
    ligados = {t[k] for t in F["transferencias"].values() for k in t if k.startswith("movimiento_")}
    ajustes_t = [m for m in F["movimientos_tesoreria"].values() if m["id"] not in ligados]
    base["R10"] = (len(F["transferencias"]), len(ajustes_t), len(F["movimientos_tesoreria"]))
    origen["R10"] = "dataset P5 efectivo (derivacion NO independiente de P5; protegida por la igualdad material)"
    sin_inv = bool(getattr(P5, "SIN_INVERSIONES_17F", False))
    derivadas = {k for (c, k) in P5.CUENTAS_DERIVADAS if c == C_INVERSION}
    inv_ids = {k for k in fuente.get(C_INVERSION, {}) if k not in derivadas}
    ahorro_c, ahorro_k = P5.CUENTA_AHORRO
    base["R15"] = 0 if sin_inv else len(inv_ids - ({ahorro_k} if ahorro_c == C_INVERSION else set()))
    origen["R15"] = ("0 inversiones (SIN_INVERSIONES_17F)" if sin_inv else "inversiones V3 de la fuente efectiva")
    return {"BASE": base, "origen": origen, "filas_esperadas": fil, "sin_inversiones_17f": sin_inv,
            "ahorro_esperado": 1 if ahorro_k in fuente.get(ahorro_c, {}) else 0}


def coherencia_fuente(fuente_b0: dict, fuente: dict, ajustes: dict) -> dict:
    """EF-01: la fuente efectiva recibida = B0 + altas - bajas - apartadas, contenedor a contenedor."""
    fil = filas_esperadas(fuente_b0, ajustes)
    dif = {c: {"esperado": n, "fuente": len(fuente.get(c, {}))} for c, n in sorted(fil.items())
           if len(fuente.get(c, {})) != n}
    for c in sorted(set(fuente) - set(fil)):
        dif[c] = {"esperado": 0, "fuente": len(fuente[c])}
    return {"id": "EF-01", "descripcion": "fuente efectiva = B0 + altas - bajas - apartadas por contenedor",
            "estado": "PASS" if not dif else "FAIL", "contenedores": len(fil), "diferencias": dif}


def _r15(P8, P5, dm, esp):
    F = dm.filas
    inv = len(F["inversiones"])
    ahorro = 1 if P5.fu.uuid_v3(*P5.CUENTA_AHORRO, "cuentas", "cuenta") in F["cuentas"] else 0
    ok = inv == esp["BASE"]["R15"] and ahorro == esp["ahorro_esperado"]
    return P8._r("R15", "inversiones V3 efectivas (+ cuenta de ahorro derivada)",
                 {"inversiones": esp["BASE"]["R15"], "cuenta_ahorro": esp["ahorro_esperado"]},
                 {"inversiones": inv, "cuenta_ahorro": ahorro}, P8.PASS if ok else P8.FAIL,
                 "17f-1: la inversion de ahorro se representa como cuenta; las demas inversiones quedan fuera"
                 if esp["sin_inversiones_17f"] else None)


def _r26(P8, r26, esp):
    """Clasifica solo lo que cumple su condicion; el resto sigue sin clasificar (FAIL)."""
    o = r26.get("obtenido")
    if r26["estado"] != P8.FAIL or not isinstance(o, dict) or not o.get("sin_clasificar"):
        return r26
    quedan, extra = [], {}
    for t in o["sin_clasificar"]:
        m = o["delta"][t]["0330"]
        if t == "cierres_mensuales" and m == esp["BASE"]["R16"][0]:
            extra[t] = TXT_CIERRES
        elif t in TABLAS_INVERSION and esp["sin_inversiones_17f"] and not m:
            extra[t] = TXT_INVERSION
        else:
            quedan.append(t)
    nuevo = dict(r26)
    nuevo["obtenido"] = dict(o, sin_clasificar=quedan, clasificacion={**o["clasificacion"], **extra})
    nuevo["estado"] = P8.FAIL if quedan else P8.DELTA
    nuevo["explicacion"] = "variante efectiva 17m: clasificacion condicionada de " + ", ".join(sorted(extra)) if extra else None
    return nuevo


def veredicto(P8, resumen: dict, coh: dict) -> str:
    """SUPERADO solo sin FAIL, sin PENDIENTE_FASE y con la fuente efectiva coherente con sus ajustes (EF-01)."""
    ok = resumen[P8.FAIL] == 0 and resumen[P8.PEND] == 0 and coh["estado"] == "PASS"
    return "SUPERADO" if ok else "NO_SUPERADO"


def reconciliar_efectiva(P5, dm, fuente: dict, conteo_run06: dict, *, fuente_b0: dict, ds_p5, ajustes: dict,
                         r25: dict | None = None, P8=None) -> dict:
    """R01..R26 con los valores esperados derivados de la fuente efectiva, mas EF-01. `dm` = dataset material (BD)."""
    P8 = P8 or cargar_p8_privado()
    esp = derivar_esperados(P5, P8, fuente_b0, fuente, ds_p5, ajustes)
    P8.BASE = esp["BASE"]  # solo en la COPIA privada; el modulo certificado no se toca
    res = P8.reconciliar(P5, dm, fuente, conteo_run06)
    for i, r in enumerate(res):
        if r["id"] == "R15":
            res[i] = _r15(P8, P5, dm, esp)
        elif r["id"] == "R26":
            res[i] = _r26(P8, r, esp)
        elif r["id"] == "R25" and r25 is not None:
            res[i] = P8._r("R25", "huellas D-111 identicas pre/post", "identicas", r25,
                           P8.PASS if not r25.get("diferencias") else P8.FAIL, "certificado por P7 sobre la carga P6")
    coh = coherencia_fuente(fuente_b0, fuente, ajustes)
    resumen = {e: sum(1 for r in res if r["estado"] == e) for e in (P8.PASS, P8.DELTA, P8.FAIL, P8.PEND)}
    return {"variante": VERSION, "resultados": res, "coherencia": coh, "resumen": resumen,
            "esperados_origen": esp["origen"], "veredicto": veredicto(P8, resumen, coh)}
