# ============================================================
# GAPTO MOBILE 2027
# Fichero: rv3bis_recon_obs_p7_p8.py
# Ruta: scripts/migration_v3/rv3bis_recon_obs_p7_p8.py
# Descripcion: RV3-BIS / RV3-D007 (decision 17az, T-O3-04; 1220 RECON [SIN-ID]). Reglas NUEVAS de P8 e integridad P7 de los
#   hechos INFERIDOS por RECON_OBS (marca RV3BIS_P5.17AZ-RECON_OBS), en un artefacto APARTE como rv3bis_o3_p7_p8.py:
#   P7, P8 y la variante efectiva NO se modifican. Funciona sobre `filas` = {tabla: {id: fila}}, igual sobre el dataset
#   de P5 que sobre el material leido de la BD. Ids propuestos (la numeracion la fija la orquestacion):
#     RC-R17D  R17 con desglose «recon» aparte: efectos por tipo totales, de reales y de recon; todo hecho recon GASTO/INGRESO
#              con efectos y toda TRANSFERENCIA recon sin efectos.
#     RC-R27   hechos recon <= corte y antes del seguimiento, con marca en el 100 %, nota «Reconstruido V3 ... ESTIMADO»,
#              etiqueta «Reconstruido V3», sin tesoreria; GASTO/INGRESO con un unico efecto y atribucion que cuadra;
#              TRANSFERENCIA neutra (sin efectos ni movimientos); una sola version de marca.
#     RC-R28   unicidad (regla origen, fecha) y ausencia de doble conteo con cotidianos y con intereses D8-I (+-3 dias).
#     RC-P7    integridad de vinculos: todo hijo de un hecho recon lleva la marca y viceversa; todo hecho recon tiene
#              mapeo con origen existente.
#   Solo agregados en las salidas (17f-2): recuentos, nunca nombres ni importes.
# Version: 0.1.0 (F06 1220 RECON, T-O3-04)
# ============================================================
from __future__ import annotations

import collections
import importlib.util
import sys
from datetime import date
from decimal import Decimal
from pathlib import Path

_AQUI = Path(__file__).resolve().parent
VERSION = "0.1.0"
PASS, DELTA, FAIL = "PASS", "DELTA_CLASIFICADO", "FAIL"
TOLERANCIA_DIAS = 3
CONTENEDORES_REALES_DOBLE_CONTEO = {"public.gastos_cotidianos": "gasto", "public.prestamo_cuota": "intereses"}


def _cargar_nucleo():
    spec = importlib.util.spec_from_file_location("rv3bis_recon_obs_p7p8", _AQUI / "rv3bis_recon_obs.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules["rv3bis_recon_obs_p7p8"] = mod
    spec.loader.exec_module(mod)
    return mod


RO = _cargar_nucleo()


def _r(rid, desc, esperado, obtenido, estado, explicacion=None):
    return {"id": rid, "descripcion": desc, "esperado": esperado, "obtenido": obtenido, "estado": estado,
            "explicacion": explicacion}


def _f(v) -> date:
    return date.fromisoformat(str(v)[:10])


def _d(v) -> Decimal:
    return Decimal(str(v))


def hechos_recon(filas: dict) -> dict:
    """{hecho_id: registro_origen_id} de los hechos cuyo mapeo lleva la marca RECON_OBS."""
    out = {}
    for m in filas["mapeos_importacion"].values():
        if m["tabla_destino"] == "hechos_financieros" and \
                str(m["transformacion_codigo"] or "").startswith(RO.CODIGO_TRANSFORMACION):
            out[str(m["registro_destino_id"])] = str(m["registro_origen_id"])
    return out


def _por_hecho(filas: dict, tabla: str, campo: str = "hecho_id") -> dict:
    d: dict = collections.defaultdict(list)
    for x in filas[tabla].values():
        d[str(x[campo])].append(x)
    return d


def _tipos(filas: dict, tipos_hecho: dict) -> dict:
    return {str(v): k for k, v in tipos_hecho.items()}


def r17_desglose(filas: dict, tipos_hecho: dict | None = None) -> dict:
    inf = hechos_recon(filas)
    por = {"total": collections.Counter(), "reales": collections.Counter(), "recon": collections.Counter()}
    for e in filas["hecho_efectos"].values():
        k = "recon" if str(e["hecho_id"]) in inf else "reales"
        por[k][e["tipo_efecto"]] += 1
        por["total"][e["tipo_efecto"]] += 1
    efectos = _por_hecho(filas, "hecho_efectos")
    nombre = _tipos(filas, tipos_hecho or {})
    mal = 0
    for h in inf:
        es_transf = nombre.get(str(filas["hechos_financieros"][h]["tipo_hecho_id"])) == "TRANSFERENCIA" \
            if h in filas["hechos_financieros"] else False
        if bool(efectos.get(h)) == es_transf:  # transferencia con efectos, o gasto/ingreso sin ellos
            mal += 1
    return _r("RC-R17D", "R17 con desglose de efectos recon aparte", "gasto/ingreso con efectos y transferencia sin ellos",
              {k: dict(sorted(v.items())) for k, v in por.items()} | {"hechos_con_efectos_incoherentes": mal,
                                                                       "hechos_recon": len(inf)},
              PASS if not mal else FAIL, "17az: los recon cuentan en R17 con desglose aparte")


def r27(filas: dict, corte: str, inicio_ledger: str, tipos_hecho: dict) -> dict:
    """tipos_hecho: {nombre: uuid} (TIPOS_HECHO_SEED de P5)."""
    inf = hechos_recon(filas)
    H = filas["hechos_financieros"]
    efectos, atrib = _por_hecho(filas, "hecho_efectos"), _por_hecho(filas, "efecto_atribuciones", "efecto_id")
    etq = {e["id"] for e in filas["etiquetas"].values() if e["nombre"] == RO.ETIQUETA}
    con_etq = {str(x["hecho_id"]) for x in filas["hecho_etiquetas"].values() if x["etiqueta_id"] in etq}
    con_mov = {str(x["hecho_id"]) for x in filas["hecho_movimientos_tesoreria"].values()}
    con_nota = {h for h, x in H.items() if x["notas"] and "Reconstruido V3 (17az," in str(x["notas"])}
    versiones_mapeo = collections.Counter(
        m["transformacion_version"] for m in filas["mapeos_importacion"].values()
        if str(m["transformacion_codigo"] or "").startswith(RO.CODIGO_TRANSFORMACION))
    nombre = _tipos(filas, tipos_hecho)
    malos = collections.Counter()
    for hid in inf:
        h = H.get(hid)
        if h is None:
            malos["hecho_inexistente"] += 1
            continue
        if _f(h["fecha_hecho"]) > _f(corte) or _f(h["fecha_hecho"]) >= _f(inicio_ledger):
            malos["posterior_al_corte_o_en_seguimiento"] += 1
        tipo = nombre.get(str(h["tipo_hecho_id"]))
        if tipo not in ("GASTO", "INGRESO", "TRANSFERENCIA"):
            malos["tipo_no_gasto_ingreso_ni_transferencia"] += 1
        if "ESTIMADO" not in str(h["notas"] or ""):
            malos["sin_estimado_en_la_nota"] += 1
        if hid in con_mov:
            malos["con_tesoreria"] += 1
        if hid not in con_etq:
            malos["sin_etiqueta"] += 1
        efs = efectos.get(hid, [])
        if tipo == "TRANSFERENCIA":
            if efs:
                malos["transferencia_con_efectos"] += 1
        elif len(efs) != 1:
            malos["efectos_distinto_de_uno"] += 1
        else:
            ats = atrib.get(str(efs[0]["id"]), [])
            if not ats or sum(_d(a["importe_atribuido"]) for a in ats) != _d(efs[0]["importe_delta"]):
                malos["atribucion_no_cuadra"] += 1
    if set(inf) != con_nota:
        malos["marca_y_nota_no_coinciden"] += abs(len(set(inf) ^ con_nota))
    if len(versiones_mapeo) > 1:
        malos["versiones_de_marca_distintas"] += 1
    return _r("RC-R27", "hechos recon <= corte, con marca, ESTIMADOS y sin tesoreria", 0,
              {"hechos_recon": len(inf), "incumplimientos": dict(sorted(malos.items()))},
              PASS if not malos else FAIL,
              "17az: marca en el 100 %, importe vigente ESTIMADO, sin movimientos, ninguno en el seguimiento")


def r28(filas: dict, ro_contenedor: dict | None = None) -> dict:
    """Unicidad y doble conteo (solo GASTO). `ro_contenedor`: {registro_origen_id: contenedor}."""
    inf = hechos_recon(filas)
    H = filas["hechos_financieros"]
    pares = collections.Counter((o, str(H[h]["fecha_hecho"])[:10]) for h, o in inf.items() if h in H)
    duplicados = sum(1 for n in pares.values() if n > 1)
    if ro_contenedor is None:
        ro_contenedor = {str(k): v["contenedor_origen"] for k, v in filas["registros_origen_importacion"].items()}
    origen_de = {}
    for m in filas["mapeos_importacion"].values():
        if m["tabla_destino"] == "hechos_financieros":
            origen_de[str(m["registro_destino_id"])] = str(m["registro_origen_id"])
    efectos = _por_hecho(filas, "hecho_efectos")
    terceros = _por_hecho(filas, "hecho_terceros")

    def _clave(hid):
        efs = [e for e in efectos.get(hid, []) if e["tipo_efecto"] == "GASTO"]
        if len(efs) != 1:
            return None
        ts = [str(t["tercero_id"]) for t in terceros.get(hid, [])]
        return (ts[0] if ts else None, None if efs[0]["categoria_id"] is None else str(efs[0]["categoria_id"]),
                abs(_d(efs[0]["importe_delta"])))

    reales: dict = {}
    for hid, o in origen_de.items():
        if hid in inf or hid not in H:
            continue
        if ro_contenedor.get(o) in CONTENEDORES_REALES_DOBLE_CONTEO:
            k = _clave(hid)
            if k is not None:
                reales.setdefault(k, []).append(_f(H[hid]["fecha_hecho"]))
    dobles = 0
    for hid in inf:
        if hid not in H:
            continue
        k = _clave(hid)
        if k is not None and any(abs((_f(H[hid]["fecha_hecho"]) - x).days) <= TOLERANCIA_DIAS for x in reales.get(k, [])):
            dobles += 1
    return _r("RC-R28", "unicidad (regla, fecha) y sin doble conteo con cotidianos ni D8-I", 0,
              {"hechos_recon": len(inf), "pares_regla_fecha_duplicados": duplicados, "doble_conteo": dobles},
              PASS if not duplicados and not dobles else FAIL,
              "17az: ningun par (regla, fecha) repetido; ninguna ocurrencia de gasto coincide con un hecho real")


def reglas_p8(filas: dict, corte: str, inicio_ledger: str, tipos_hecho: dict) -> list:
    return [r17_desglose(filas, tipos_hecho), r27(filas, corte, inicio_ledger, tipos_hecho), r28(filas)]


def p7_integridad(filas: dict) -> dict:
    """P7: integridad de vinculos de lo recon. Todo hijo apunta a un hecho existente, todo hecho recon tiene mapeo con
    origen existente, y los hijos de un recon son recon (y viceversa)."""
    inf = hechos_recon(filas)
    H = filas["hechos_financieros"]
    ro = set(map(str, filas["registros_origen_importacion"]))
    fallos = collections.Counter()
    for hid, o in inf.items():
        if hid not in H:
            fallos["hecho_sin_fila"] += 1
        if o not in ro:
            fallos["origen_inexistente"] += 1
    marcados = {(m["tabla_destino"], str(m["registro_destino_id"])) for m in filas["mapeos_importacion"].values()
                if str(m["transformacion_codigo"] or "").startswith(RO.CODIGO_TRANSFORMACION)}
    efectos = {str(e["id"]): str(e["hecho_id"]) for e in filas["hecho_efectos"].values()}
    for tabla, campo in (("hecho_efectos", "hecho_id"), ("hecho_terceros", "hecho_id"), ("hecho_entidades", "hecho_id"),
                         ("hecho_etiquetas", "hecho_id"), ("efecto_atribuciones", "efecto_id")):
        for x in filas[tabla].values():
            hid = str(x[campo]) if campo == "hecho_id" else efectos.get(str(x[campo]))
            if hid is None or hid not in H:
                fallos[f"{tabla}_huerfano"] += 1
                continue
            if (hid in inf) != ((tabla, str(x["id"])) in marcados):  # hijos de un recon <=> hijos marcados
                fallos[f"{tabla}_marca_inconsistente"] += 1
    return {"id": "RC-P7", "hechos_recon": len(inf), "mapeos_marcados": len(marcados),
            "fallos": dict(sorted(fallos.items())), "estado": PASS if not fallos else FAIL}
