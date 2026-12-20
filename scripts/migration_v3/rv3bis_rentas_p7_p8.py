# ============================================================
# GAPTO MOBILE 2027
# Fichero: rv3bis_rentas_p7_p8.py
# Ruta: scripts/migration_v3/rv3bis_rentas_p7_p8.py
# Descripcion: RV3-BIS / RENTAS_SINT (decisiones 17aw y 17ax; mandato RENTAS_SINT_IMPL). Reglas NUEVAS de P8 e integridad
#   P7 de las rentas SINTETICAS, en un artefacto APARTE (como rv3bis_o3_p7_p8.py): P7 (rv3_p7_integridad.py), P8
#   (rv3_p8_reconciliacion.py, rv3_p8_material.py) y la variante efectiva NO se modifican. Funciona sobre
#   `filas` = {tabla: {id: fila}}, igual sobre el dataset de P5 que sobre el material leido de la BD.
#   Reglas (ids propuestos; la numeracion la fija la orquestacion):
#     RS-R17D  R17 con desglose «sinteticos» aparte: efectos por tipo totales, de reales y de sinteticos; todo hecho
#              sintetico con efectos. El criterio de R17 no cambia: lo sintetico se DESCUENTA de los totales reales.
#     RS-R27   hechos sinteticos: INGRESO <= corte y antes del seguimiento, marca en el 100 %, nota «SINTETICA», sin
#              tesoreria ni tercero, un efecto INGRESO de la categoria ALQUILERES con atribucion que cuadra, un unico
#              AFECTA_A a una propiedad, etiqueta «Sintético», importe constante por contrato dentro de la banda de su
#              tipo en pasos de 25 EUR y como maximo 12 por contrato, uno por (contrato, mes).
#     RS-R28   ningun mes con renta sintetica y un ingreso real de ALQUILERES en la misma vivienda (doble conteo).
#     RS-NOI   INFORMATIVA (nunca FAIL): por vivienda con renta sintetica, NOI del periodo = ingresos imputados (reales +
#              sinteticos) - gastos operativos (sin costes ligados a financiaciones); recuentos de viviendas con NOI >= 0
#              y < 0 y de viviendas cuya renta sintetica cubre los gastos. DELTA si alguna queda negativa (la banda es el
#              unico parametro a ajustar, no los datos).
#     RS-P7    integridad de vinculos: todo hijo de un hecho sintetico lleva la marca y viceversa; todo hecho sintetico
#              tiene mapeo con origen existente.
#   Solo agregados en las salidas (17f-2): recuentos, nunca nombres ni importes.
# Version: 0.1.0 (F06 1220 RENT, RENTAS_SINT)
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


def _cargar_nucleo():
    spec = importlib.util.spec_from_file_location("rv3bis_rentas_sint_p7p8", _AQUI / "rv3bis_rentas_sint.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules["rv3bis_rentas_sint_p7p8"] = mod
    spec.loader.exec_module(mod)
    return mod


RS = _cargar_nucleo()


def _r(rid, desc, esperado, obtenido, estado, explicacion=None):
    return {"id": rid, "descripcion": desc, "esperado": esperado, "obtenido": obtenido, "estado": estado,
            "explicacion": explicacion}


def _f(v) -> date:
    return date.fromisoformat(str(v)[:10])


def _d(v) -> Decimal:
    return Decimal(str(v))


def _tabla(filas: dict, nombre: str) -> dict:
    return filas.get(nombre) or {}


def hechos_sinteticos(filas: dict) -> dict:
    """{hecho_id: registro_origen_id} de los hechos cuyo mapeo lleva la marca de renta sintetica."""
    out = {}
    for m in _tabla(filas, "mapeos_importacion").values():
        if m["tabla_destino"] == "hechos_financieros" and \
                str(m["transformacion_codigo"] or "").startswith(RS.CODIGO_TRANSFORMACION):
            out[str(m["registro_destino_id"])] = str(m["registro_origen_id"])
    return out


def _por(filas: dict, tabla: str, campo: str = "hecho_id") -> dict:
    d: dict = collections.defaultdict(list)
    for x in _tabla(filas, tabla).values():
        d[str(x[campo])].append(x)
    return d


def r17_desglose(filas: dict) -> dict:
    sint = hechos_sinteticos(filas)
    por = {"total": collections.Counter(), "reales": collections.Counter(), "sinteticos": collections.Counter()}
    for e in _tabla(filas, "hecho_efectos").values():
        k = "sinteticos" if str(e["hecho_id"]) in sint else "reales"
        por[k][e["tipo_efecto"]] += 1
        por["total"][e["tipo_efecto"]] += 1
    efectos = _por(filas, "hecho_efectos")
    sin = [h for h in sint if not efectos.get(h)]
    return _r("RS-R17D", "R17 con desglose de efectos sinteticos aparte", "todo hecho sintetico con efectos",
              {k: dict(sorted(v.items())) for k, v in por.items()} | {"sinteticos_sin_efectos": len(sin),
                                                                       "hechos_sinteticos": len(sint)},
              PASS if not sin else FAIL, "17ax: las rentas sinteticas se descuentan de los totales reales de P8")


def _contrato_de_origen(filas: dict) -> dict:
    """{registro_origen_id: fila de contratos} por el mapeo del contrato."""
    c = {str(x["entidad_id"]): x for x in _tabla(filas, "contratos").values()}
    return {str(m["registro_origen_id"]): c[str(m["registro_destino_id"])] for m in _tabla(filas, "mapeos_importacion").values()
            if m["tabla_destino"] == "contratos" and str(m["registro_destino_id"]) in c}


def r27(filas: dict, corte: str, inicio_ledger: str, tipos_hecho: dict, categoria_alquileres: str | None = None) -> dict:
    """tipos_hecho: {nombre: uuid}. categoria_alquileres: id de la raiz ALQUILERES (si falta, se busca por nombre y sin padre)."""
    sint = hechos_sinteticos(filas)
    H = _tabla(filas, "hechos_financieros")
    if categoria_alquileres is None:
        cats = [c["id"] for c in _tabla(filas, "categorias_financieras").values()
                if str(c["nombre"]).lower() == "alquileres" and c.get("parent_id") is None]
        categoria_alquileres = cats[0] if len(cats) == 1 else None
    efectos, atrib = _por(filas, "hecho_efectos"), _por(filas, "efecto_atribuciones", "efecto_id")
    ent, terceros = _por(filas, "hecho_entidades"), _por(filas, "hecho_terceros")
    props = {str(k) for k in _tabla(filas, "propiedades")}
    etq = {e["id"] for e in _tabla(filas, "etiquetas").values() if e["nombre"] == RS.ETIQUETA}
    con_etq = {str(x["hecho_id"]) for x in _tabla(filas, "hecho_etiquetas").values() if x["etiqueta_id"] in etq}
    con_mov = {str(x["hecho_id"]) for x in _tabla(filas, "hecho_movimientos_tesoreria").values()}
    contrato = _contrato_de_origen(filas)
    versiones = collections.Counter(
        m["transformacion_version"] for m in _tabla(filas, "mapeos_importacion").values()
        if str(m["transformacion_codigo"] or "").startswith(RS.CODIGO_TRANSFORMACION))
    malos = collections.Counter()
    pares, importes, por_contrato = collections.Counter(), collections.defaultdict(set), collections.Counter()
    for hid, origen in sint.items():
        h = H.get(hid)
        if h is None:
            malos["hecho_inexistente"] += 1
            continue
        if _f(h["fecha_hecho"]) > _f(corte) or _f(h["fecha_hecho"]) >= _f(inicio_ledger):
            malos["posterior_al_corte_o_en_seguimiento"] += 1
        if str(h["tipo_hecho_id"]) != str(tipos_hecho["INGRESO"]):
            malos["tipo_no_ingreso"] += 1
        if "SINTETICA" not in str(h["notas"] or ""):
            malos["sin_marca_en_la_nota"] += 1
        if hid in con_mov:
            malos["con_tesoreria"] += 1
        if terceros.get(hid):
            malos["con_tercero"] += 1
        if hid not in con_etq:
            malos["sin_etiqueta"] += 1
        efs = efectos.get(hid, [])
        if len(efs) != 1 or efs[0]["tipo_efecto"] != "INGRESO":
            malos["efectos_distinto_de_un_ingreso"] += 1
        else:
            if categoria_alquileres is None or str(efs[0]["categoria_id"]) != str(categoria_alquileres):
                malos["categoria_no_alquileres"] += 1
            ats = atrib.get(str(efs[0]["id"]), [])
            if not ats or sum(_d(a["importe_atribuido"]) for a in ats) != _d(efs[0]["importe_delta"]):
                malos["atribucion_no_cuadra"] += 1
        vivs = [x for x in ent.get(hid, []) if x["tipo_relacion"] == "AFECTA_A"]
        if len(vivs) != 1 or str(vivs[0]["entidad_id"]) not in props:
            malos["afecta_a_distinto_de_una_propiedad"] += 1
        c = contrato.get(origen)
        if c is None:
            malos["contrato_sin_fila"] += 1
            continue
        imp = _d(h["importe_total"])
        lo, hi = RS.BANDAS.get(str(c["tipo_contrato"]), (None, None))
        if lo is None or not (lo <= imp <= hi) or (imp - lo) % RS.PASO != 0:
            malos["importe_fuera_de_banda"] += 1
        importes[origen].add(imp)
        pares[(origen, str(h["fecha_hecho"])[:7])] += 1
        por_contrato[origen] += 1
    malos["importe_no_constante_por_contrato"] += sum(1 for v in importes.values() if len(v) > 1)
    malos["mas_de_12_por_contrato"] += sum(1 for n in por_contrato.values() if n > RS.MESES_MAXIMOS)
    malos["contrato_mes_duplicado"] += sum(1 for n in pares.values() if n > 1)
    if len(versiones) > 1:
        malos["versiones_de_marca_distintas"] += 1
    malos = collections.Counter({k: v for k, v in malos.items() if v})
    return _r("RS-R27", "rentas sinteticas: INGRESO <= corte, con marca, banda, ALQUILERES y sin tesoreria ni tercero", 0,
              {"hechos_sinteticos": len(sint), "contratos_con_renta": len(por_contrato),
               "incumplimientos": dict(sorted(malos.items()))},
              PASS if not malos else FAIL, "17ax: marca en el 100 %, importes inventados dentro de la banda, 12 meses como maximo")


def r28(filas: dict) -> dict:
    """Ningun mes con renta sintetica y un ingreso real de ALQUILERES sobre la misma vivienda."""
    sint = hechos_sinteticos(filas)
    H = _tabla(filas, "hechos_financieros")
    efectos = _por(filas, "hecho_efectos")
    ent = _por(filas, "hecho_entidades")
    cats = [c["id"] for c in _tabla(filas, "categorias_financieras").values()
            if str(c["nombre"]).lower() == "alquileres" and c.get("parent_id") is None]
    cat = cats[0] if len(cats) == 1 else None
    por_efecto = collections.defaultdict(set)
    for x in _tabla(filas, "hecho_entidades").values():
        if x["tipo_relacion"] == "AFECTA_A" and x.get("efecto_id"):
            por_efecto[str(x["efecto_id"])].add(str(x["entidad_id"]))
    reales, ocupados = set(), collections.Counter()
    for hid, h in H.items():
        for e in efectos.get(hid, []):
            if e["tipo_efecto"] != "INGRESO" or cat is None or str(e["categoria_id"]) != str(cat):
                continue
            vivs = por_efecto.get(str(e["id"])) or {str(x["entidad_id"]) for x in ent.get(hid, [])
                                                    if x["tipo_relacion"] == "AFECTA_A"}
            for v in vivs:
                if hid in sint:
                    ocupados[(v, str(h["fecha_hecho"])[:7])] += 1
                else:
                    reales.add((v, str(h["fecha_hecho"])[:7]))
    dobles = sum(1 for k in ocupados if k in reales)
    return _r("RS-R28", "sin doble conteo de renta sintetica con ingresos reales de ALQUILERES", 0,
              {"hechos_sinteticos": len(sint), "doble_conteo": dobles}, PASS if not dobles else FAIL,
              "17ax: el mes con ingreso real de la categoria ALQUILERES en la vivienda no genera renta sintetica")


def _financieros(filas: dict) -> set:
    """Hechos de naturaleza financiera (FIN-NAT, AJ-TA-13): pago de una cuota de financiacion o AFECTA_A a una financiacion."""
    fin = {str(x["entidad_id"]) for x in _tabla(filas, "financiaciones").values()}
    out = {str(x["hecho_id"]) for x in _tabla(filas, "hecho_entidades").values()
           if x["tipo_relacion"] == "AFECTA_A" and str(x["entidad_id"]) in fin}
    cuotas = {str(q.get("prevision_id")) for q in _tabla(filas, "financiacion_cuotas").values()}
    out |= {str(p["hecho_id"]) for p in _tabla(filas, "prevision_hechos").values() if str(p.get("prevision_id")) in cuotas}
    return out


def noi_por_vivienda(filas: dict, corte: str) -> dict:
    """Agregados por vivienda con renta sintetica en la ventana de 12 meses hasta el corte (sin importes por vivienda)."""
    c = _f(corte)
    anio, mes = RS.mes_desplazado(c, -(RS.MESES_MAXIMOS - 1))
    desde = date(anio, mes, 1)
    sint = hechos_sinteticos(filas)
    H = _tabla(filas, "hechos_financieros")
    props = {str(k) for k in _tabla(filas, "propiedades")}
    fin = _financieros(filas)
    por_efecto = collections.defaultdict(set)
    por_hecho = collections.defaultdict(set)
    for x in _tabla(filas, "hecho_entidades").values():
        if x["tipo_relacion"] == "AFECTA_A" and str(x["entidad_id"]) in props:
            (por_efecto[str(x["efecto_id"])] if x.get("efecto_id") else por_hecho[str(x["hecho_id"])]).add(str(x["entidad_id"]))
    ing_sint, ing_real, gasto = collections.defaultdict(Decimal), collections.defaultdict(Decimal), collections.defaultdict(Decimal)
    for e in _tabla(filas, "hecho_efectos").values():
        hid = str(e["hecho_id"])
        h = H.get(hid)
        if h is None or h["estado"] != "ACTIVO" or not (desde <= _f(h["fecha_hecho"]) <= c):
            continue
        vivs = por_efecto.get(str(e["id"])) or por_hecho.get(hid, set())
        if len(vivs) != 1:
            continue  # sin imputar o a varias (L-PAT-B: nunca se duplica)
        (v,) = vivs
        imp = _d(e["importe_delta"])
        if e["tipo_efecto"] == "INGRESO":
            (ing_sint if hid in sint else ing_real)[v] += imp
        elif e["tipo_efecto"] == "GASTO" and hid not in fin:
            gasto[v] += imp
    viviendas = sorted(set(ing_sint))
    noi_neg = sum(1 for v in viviendas if ing_sint[v] + ing_real[v] - gasto[v] < 0)
    cubre = sum(1 for v in viviendas if ing_sint[v] >= gasto[v])
    return {"viviendas_con_renta_sintetica": len(viviendas), "viviendas_noi_negativo": noi_neg,
            "viviendas_noi_no_negativo": len(viviendas) - noi_neg, "viviendas_renta_sintetica_cubre_gastos": cubre,
            "viviendas_sin_gastos_imputados": sum(1 for v in viviendas if gasto[v] == 0), "desde": desde.isoformat()}


def rs_noi(filas: dict, corte: str) -> dict:
    a = noi_por_vivienda(filas, corte)
    return _r("RS-NOI", "NOI por vivienda con renta sintetica (informativa; la banda es el unico parametro)", "informativa",
              a, DELTA if a["viviendas_noi_negativo"] else PASS,
              "17ax: un NOI negativo no es FAIL; se informa el agregado y se ajusta la banda, no los datos")


def reglas_p8(filas: dict, corte: str, inicio_ledger: str, tipos_hecho: dict) -> list:
    return [r17_desglose(filas), r27(filas, corte, inicio_ledger, tipos_hecho), r28(filas), rs_noi(filas, corte)]


def p7_integridad(filas: dict) -> dict:
    """P7: integridad de vinculos de lo sintetico (mismo criterio que O3-P7 con la marca de renta sintetica)."""
    sint = hechos_sinteticos(filas)
    H = _tabla(filas, "hechos_financieros")
    ro = set(map(str, _tabla(filas, "registros_origen_importacion")))
    fallos = collections.Counter()
    for hid, o in sint.items():
        if hid not in H:
            fallos["hecho_sin_fila"] += 1
        if o not in ro:
            fallos["origen_inexistente"] += 1
    marcados = {(m["tabla_destino"], str(m["registro_destino_id"])) for m in _tabla(filas, "mapeos_importacion").values()
                if str(m["transformacion_codigo"] or "").startswith(RS.CODIGO_TRANSFORMACION)}
    efectos = {str(e["id"]): str(e["hecho_id"]) for e in _tabla(filas, "hecho_efectos").values()}
    for tabla, campo in (("hecho_efectos", "hecho_id"), ("hecho_terceros", "hecho_id"), ("hecho_entidades", "hecho_id"),
                         ("hecho_etiquetas", "hecho_id"), ("efecto_atribuciones", "efecto_id")):
        for x in _tabla(filas, tabla).values():
            hid = str(x[campo]) if campo == "hecho_id" else efectos.get(str(x[campo]))
            if hid is None or hid not in H:
                fallos[f"{tabla}_huerfano"] += 1
                continue
            if (hid in sint) != ((tabla, str(x["id"])) in marcados):
                fallos[f"{tabla}_marca_inconsistente"] += 1
    return {"id": "RS-P7", "hechos_sinteticos": len(sint), "mapeos_marcados": len(marcados),
            "fallos": dict(sorted(fallos.items())), "estado": PASS if not fallos else FAIL}
