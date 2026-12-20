# ============================================================
# GAPTO MOBILE 2027
# Fichero: rv3bis_o3_p7_p8.py
# Ruta: scripts/migration_v3/rv3bis_o3_p7_p8.py
# Descripcion: RV3-BIS / RV3-D007 (17ag, 17ah T4, O3), mandato RECURRENTES_O3 F3 [F06-93]. Reglas NUEVAS de P8 e
#   integridad P7 de los hechos INFERIDOS. Artefacto APARTE: P7 (rv3_p7_integridad.py), P8 (rv3_p8_reconciliacion.py,
#   rv3_p8_material.py) y la variante efectiva NO se modifican. Funciona sobre `filas` = {tabla: {id: fila}}, es decir,
#   igual sobre el dataset de P5 que sobre el dataset material leido de la BD (rv3_p8_material.dataset_material).
#   Reglas (numeracion propuesta, la fija la orquestacion; ids O3-R17D, O3-R27, O3-R28, O3-R29):
#     O3-R17D  R17 con desglose «inferidos» aparte (17ah T4): efectos por tipo totales, de reales y de inferidos; todo
#              hecho inferido con efectos. El criterio de R17 (todo hecho no TRANSFERENCIA con efectos) no cambia.
#     O3-R27   hechos inferidos <= corte, con marca en el 100 %, sin tesoreria, importe vigente ESTIMADO en la nota,
#              uno y solo un efecto con atribucion que cuadra y etiqueta «Reconstruido V3»; ninguno dentro del
#              seguimiento ni posterior al corte.
#     O3-R28   unicidad (regla origen, fecha) de los inferidos y ausencia de doble conteo con hechos reales de
#              cotidianos y con intereses de cuota D8-I (categoria, tercero, importe, +-3 dias).
#     O3-R29   contraste INFORMATIVO de los totales mensuales de gasto inferido con LEGACY_V3_GASTOS_REALES_TOTAL de
#              cierre_mensual (DELTA admisible, nunca FAIL: es una ventaja de validacion, no un criterio de paso).
#   Solo agregados en las salidas (17f-2): recuentos, nunca nombres ni importes.
# Version: 0.1.1 (F06 1220 RECON: R27 no cuenta como suyos los hechos de RECON_OBS, nota «Reconstruido V3 (17az,»)
# Version: 0.1.0 (F06 1220 O3 F3, RV3-D007)
# ============================================================
from __future__ import annotations

import collections
import importlib.util
import sys
from datetime import date
from decimal import Decimal
from pathlib import Path

_AQUI = Path(__file__).resolve().parent
VERSION = "0.1.1"
PASS, DELTA, FAIL = "PASS", "DELTA_CLASIFICADO", "FAIL"
TOLERANCIA_DIAS = 3
CONTENEDORES_REALES_DOBLE_CONTEO = {"public.gastos_cotidianos": "gasto", "public.prestamo_cuota": "intereses"}


def _cargar_o3():
    spec = importlib.util.spec_from_file_location("rv3bis_recurrentes_o3_p7p8", _AQUI / "rv3bis_recurrentes_o3.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules["rv3bis_recurrentes_o3_p7p8"] = mod
    spec.loader.exec_module(mod)
    return mod


O3 = _cargar_o3()


def _r(rid, desc, esperado, obtenido, estado, explicacion=None):
    return {"id": rid, "descripcion": desc, "esperado": esperado, "obtenido": obtenido, "estado": estado,
            "explicacion": explicacion}


def _f(v) -> date:
    return date.fromisoformat(str(v)[:10])


def _d(v) -> Decimal:
    return Decimal(str(v))


def hechos_inferidos(filas: dict) -> dict:
    """{hecho_id: registro_origen_id} de los hechos cuyo mapeo lleva la marca de inferido."""
    out = {}
    for m in filas["mapeos_importacion"].values():
        if m["tabla_destino"] == "hechos_financieros" and \
                str(m["transformacion_codigo"] or "").startswith(O3.CODIGO_TRANSFORMACION):
            out[str(m["registro_destino_id"])] = str(m["registro_origen_id"])
    return out


def _por_hecho(filas: dict, tabla: str, campo: str = "hecho_id") -> dict:
    d: dict = collections.defaultdict(list)
    for x in filas[tabla].values():
        d[str(x[campo])].append(x)
    return d


def r17_desglose(filas: dict) -> dict:
    inf = hechos_inferidos(filas)
    por = {"total": collections.Counter(), "reales": collections.Counter(), "inferidos": collections.Counter()}
    for e in filas["hecho_efectos"].values():
        k = "inferidos" if str(e["hecho_id"]) in inf else "reales"
        por[k][e["tipo_efecto"]] += 1
        por["total"][e["tipo_efecto"]] += 1
    efectos = _por_hecho(filas, "hecho_efectos")
    sin = [h for h in inf if not efectos.get(h)]
    ok = not sin
    return _r("O3-R17D", "R17 con desglose de efectos inferidos aparte", "todo hecho inferido con efectos",
              {k: dict(sorted(v.items())) for k, v in por.items()} | {"inferidos_sin_efectos": len(sin),
                                                                        "hechos_inferidos": len(inf)},
              PASS if ok else FAIL, "17ah T4: las inferidas cuentan en R17 con desglose aparte")


def r27(filas: dict, corte: str, inicio_ledger: str, tipos_hecho: dict) -> dict:
    """tipos_hecho: {nombre: uuid} (TIPOS_HECHO_SEED de P5)."""
    inf = hechos_inferidos(filas)
    H = filas["hechos_financieros"]
    efectos, atrib = _por_hecho(filas, "hecho_efectos"), _por_hecho(filas, "efecto_atribuciones", "efecto_id")
    etq = {e["id"] for e in filas["etiquetas"].values() if e["nombre"] == O3.ETIQUETA}
    con_etq = {str(x["hecho_id"]) for x in filas["hecho_etiquetas"].values() if x["etiqueta_id"] in etq}
    con_mov = {str(x["hecho_id"]) for x in filas["hecho_movimientos_tesoreria"].values()}
    # 1220 RECON: los hechos de RECON_OBS (marca 17AZ, nota «Reconstruido V3 (17az,») los vigilan las reglas RC-*, no estas
    con_nota = {h for h, x in H.items() if x["notas"] and "Reconstruido V3" in str(x["notas"])
                and "Reconstruido V3 (17az," not in str(x["notas"])}
    versiones_mapeo = collections.Counter(
        m["transformacion_version"] for m in filas["mapeos_importacion"].values()
        if str(m["transformacion_codigo"] or "").startswith(O3.CODIGO_TRANSFORMACION))
    malos = collections.Counter()
    for hid in inf:
        h = H.get(hid)
        if h is None:
            malos["hecho_inexistente"] += 1
            continue
        if _f(h["fecha_hecho"]) > _f(corte) or _f(h["fecha_hecho"]) >= _f(inicio_ledger):
            malos["posterior_al_corte_o_en_seguimiento"] += 1
        if str(h["tipo_hecho_id"]) not in (str(tipos_hecho["GASTO"]), str(tipos_hecho["INGRESO"])):
            malos["tipo_no_gasto_ni_ingreso"] += 1
        if "ESTIMADO" not in str(h["notas"] or ""):
            malos["sin_estimado_en_la_nota"] += 1
        if hid in con_mov:
            malos["con_tesoreria"] += 1
        if hid not in con_etq:
            malos["sin_etiqueta"] += 1
        efs = efectos.get(hid, [])
        if len(efs) != 1:
            malos["efectos_distinto_de_uno"] += 1
        else:
            ats = atrib.get(str(efs[0]["id"]), [])
            if not ats or sum(_d(a["importe_atribuido"]) for a in ats) != _d(efs[0]["importe_delta"]):
                malos["atribucion_no_cuadra"] += 1
    if set(inf) != con_nota:
        malos["marca_y_nota_no_coinciden"] += abs(len(set(inf) ^ con_nota))
    if len(versiones_mapeo) > 1:
        malos["versiones_de_marca_distintas"] += 1
    return _r("O3-R27", "hechos inferidos <= corte, con marca, ESTIMADOS y sin tesoreria", 0,
              {"hechos_inferidos": len(inf), "incumplimientos": dict(sorted(malos.items()))},
              PASS if not malos else FAIL,
              "RV3-D007: marca en el 100 %, importe vigente ESTIMADO, sin movimientos, ninguno en el seguimiento")


def r28(filas: dict, ro_contenedor: dict | None = None) -> dict:
    """Unicidad y doble conteo. `ro_contenedor`: {registro_origen_id: contenedor}; si falta, se lee de
    registros_origen_importacion."""
    inf = hechos_inferidos(filas)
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
    return _r("O3-R28", "unicidad (regla, fecha) y sin doble conteo con cotidianos ni D8-I", 0,
              {"hechos_inferidos": len(inf), "pares_regla_fecha_duplicados": duplicados, "doble_conteo": dobles},
              PASS if not duplicados and not dobles else FAIL,
              "RV3-D007: ningun par (regla, fecha) repetido; ninguna ocurrencia coincide con un hecho real")


def r29(filas: dict) -> dict:
    """Contraste INFORMATIVO con los cierres V3 (DELTA admisible, nunca FAIL)."""
    inf = hechos_inferidos(filas)
    H = filas["hechos_financieros"]
    efectos = _por_hecho(filas, "hecho_efectos")
    mes = collections.defaultdict(Decimal)
    for hid in inf:
        h = H.get(hid)
        if h is None:
            continue
        for e in efectos.get(hid, []):
            if e["tipo_efecto"] == "GASTO":
                mes[str(h["fecha_hecho"])[:7]] += abs(_d(e["importe_delta"]))
    met = {m["id"] for m in filas["metricas_definicion"].values() if m["codigo"] == "LEGACY_V3_GASTOS_REALES_TOTAL"}
    cierre = {str(c["id"]): str(c["periodo_desde"])[:7] for c in filas["cierres_mensuales"].values()}
    real = {}
    for x in filas["cierre_metricas"].values():
        if x["metrica_id"] in met and x.get("clave_desglose") is None and str(x["cierre_id"]) in cierre:
            real[cierre[str(x["cierre_id"])]] = _d(x["valor_numeric"])
    comparados = sorted(set(real) & set(mes))
    supera = [m for m in comparados if mes[m] > real[m]]
    return _r("O3-R29", "contraste informativo de gasto mensual inferido con los cierres V3", "informativo",
              {"meses_con_inferidos": len(mes), "meses_con_cierre": len(real), "meses_comparados": len(comparados),
               "meses_donde_lo_inferido_supera_al_cierre": len(supera)},
              DELTA if supera else PASS,
              "informativo (17ah T4): un delta no es FAIL; los cierres V3 incluyen cotidianos y otros flujos")


def reglas_p8(filas: dict, corte: str, inicio_ledger: str, tipos_hecho: dict) -> list:
    return [r17_desglose(filas), r27(filas, corte, inicio_ledger, tipos_hecho), r28(filas), r29(filas)]


def p7_integridad(filas: dict) -> dict:
    """P7: integridad de vinculos de lo inferido. Todo hijo apunta a un hecho existente, todo hecho inferido tiene
    mapeo con origen existente, y los hijos de un inferido son inferidos (y viceversa)."""
    inf = hechos_inferidos(filas)
    H = filas["hechos_financieros"]
    ro = set(map(str, filas["registros_origen_importacion"]))
    fallos = collections.Counter()
    for hid, o in inf.items():
        if hid not in H:
            fallos["hecho_sin_fila"] += 1
        if o not in ro:
            fallos["origen_inexistente"] += 1
    marcados = {(m["tabla_destino"], str(m["registro_destino_id"])) for m in filas["mapeos_importacion"].values()
                if str(m["transformacion_codigo"] or "").startswith(O3.CODIGO_TRANSFORMACION)}
    efectos = {str(e["id"]): str(e["hecho_id"]) for e in filas["hecho_efectos"].values()}
    for tabla, campo in (("hecho_efectos", "hecho_id"), ("hecho_terceros", "hecho_id"), ("hecho_entidades", "hecho_id"),
                         ("hecho_etiquetas", "hecho_id"), ("efecto_atribuciones", "efecto_id")):
        for x in filas[tabla].values():
            hid = str(x[campo]) if campo == "hecho_id" else efectos.get(str(x[campo]))
            if hid is None or hid not in H:
                fallos[f"{tabla}_huerfano"] += 1
                continue
            if (hid in inf) != ((tabla, str(x["id"])) in marcados):  # hijos de un inferido <=> hijos marcados
                fallos[f"{tabla}_marca_inconsistente"] += 1
    return {"id": "O3-P7", "hechos_inferidos": len(inf), "mapeos_marcados": len(marcados),
            "fallos": dict(sorted(fallos.items())), "estado": PASS if not fallos else FAIL}
