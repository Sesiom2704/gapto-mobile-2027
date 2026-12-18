# ============================================================
# GAPTO MOBILE 2027
# Fichero: lecturas.py
# Ruta: backend/app/alquileres/lecturas.py
# Descripcion: Lecturas de rentas de F06-04a M3 (contrato M3 v0.4 §2 y §9.2-§9.4; API DE INTEGRACION, PENDIENTE DE
#   CONSOLIDACION F10). SIN escritura, sin locks y sin DDL: el estado persistido es identico antes y despues.
#   Solo se registran con el flag de exposicion (rentas_04a; X-01, §9.7). El owner nunca se pasa: lo fijan RLS y la GUC.
#     L-REN-01  renta_de_contrato      regla vigente y previsiones de la regla (clave_mes, cubierto, queda, tipo,
#                                      rama_cierre exhaustiva, acciones) y ultima_cuenta_cobro (§9.2).
#     L-REN-03  admision_cobro         admision del gesto con el NUCLEO COMUN de W2/W3 (cobro.evaluar_cobro): la misma
#                                      funcion que usa el escritor, sin duplicar reglas (§2, AJ-M3-09 guarda estructural).
#     L1        tareas                 «Fin de contrato» (R-20 literal, supresion por aniversario; §9.3) y «Completa la
#                                      renta» (ausencia legitima de regla: ni D3/D4 ni regla de origen D5b).
#     L2        (en app.contratos.lecturas.duracion_contrato: app.contratos no importa app.alquileres)
#     L-CTA     reparto_cuenta         visibilidad bajo runtime y despues participaciones en la fecha pedida.
#     L-ACT     actores_vista          actor -> tercero de los actores de un cobro visible (propio = actor self).
#     L-REN-02  marcar_rentas          codigo PREVISION_DE_RENTA + contrato_id en las filas de previsiones (cadena D1).
#   Renta = cadena autoritativa D1 (clasificar_renta: regla = contratos.regla_renta_id con pertenencia y owner); D3, D4
#   y D5b se devuelven INCONSISTENTE sin acciones; D5a (regla legitima de otro concepto) no es renta ni bloquea.
#   Ajeno e inexistente son indistinguibles (None -> el adaptador responde el mismo 404).
# Version: 0.2.0 (F06-04a M3 noche 07→08, mandato f65023a8…, contrato v0.4.1 §9.12 D-M3-08; A2 «Vivienda / Tu parte»):
#   L-REN-01 anade, de forma ADITIVA y solo de lectura, `vivienda` (titularidad de la vivienda HOY, con sus partes; None
#   si no esta determinada) y en cada prevision `tu_parte` (parte propia del importe esperado segun la titularidad en la
#   fecha esperada -R-07-, con el MISMO reparto que W2/W3: cobro._titularidad y cobro.reparto_del_periodo; None si no se
#   determina). Sin escritura, sin lock y sin DDL; la ruta solo existe con el flag.
# Version: 0.3.0 (F06-04a M3 subsanacion P3, mandato 997f5115…, decision 09b-1; DES-M3-05, AJ-CU3-07): L-REN-03 anade, de forma
#   ADITIVA, `zona_propietario` (IANA de gapto.usuarios.timezone, la MISMA con la que se calcula dia_funcional; fallback
#   Europe/Madrid como fecha_funcional.zona). Sin cambiar ningun otro campo ni la semantica de dia_funcional; sin DDL.
# Version: 0.1.0 (F06-04a M3, mandato 0e9c3045…, contrato v0.4 cc3e8185…)
# ============================================================

from __future__ import annotations

import calendar
import datetime as dt
import decimal
import uuid
from typing import Any

from app.alquileres import actores as act
from app.alquileres import cobro
from app.alquileres import repositorio as repo_alq
from app.alquileres import terminacion as w6
from app.comun.fecha_funcional import Reloj, hoy_en, hoy_owner, reloj_sistema, zona_owner
from app.contratos import repositorio as repo_con
from app.propiedades import repositorio as repo_prop
from app.services.previsiones_service import (CASO_RENTA, CASOS_FAIL_CLOSED, CASOS_GENERICOS, clasificar_renta,
                                              es_cobro_de_renta, id_complementaria)

D = decimal.Decimal
CENT = D("0.01")
ABIERTA, REALIZADA, OMITIDA, CANCELADA = "ABIERTA", "REALIZADA", "OMITIDA", "CANCELADA"
CODIGO_PREVISION_DE_RENTA = "PREVISION_DE_RENTA"
MOTIVO_PREVISION_DE_RENTA = ("Esta previsión es la renta de un contrato: se cobra o se perdona desde el contrato, "
                             "no desde aquí.")
#: Espacio de nombres FIJO de las claves de tareas calculadas (no cambia nunca).
NS_TAREAS = uuid.uuid5(uuid.NAMESPACE_URL, "gapto:alquileres:tareas")
OPERACIONES_RAIZ = ("PRORROGA_RENTA", "TERMINACION_RENTA", "ALTA_RENTA")


def _txt(v: D | None) -> str | None:
    return None if v is None else str(D(v).quantize(CENT))


# ------------------------------------------------------------------ identidad de renta (cadena D1)
def caso_regla(sesion, regla_id: uuid.UUID) -> tuple[str, uuid.UUID | None]:
    """(caso de la tabla de coherencia, contrato) de una regla. Misma funcion que GR (clasificar_renta), sin lock."""
    return clasificar_renta(sesion, regla_id)


def _previsiones(sesion, regla_id: uuid.UUID) -> list[dict[str, Any]]:
    with sesion.conexion.cursor() as cur:
        cur.execute(
            "SELECT p.id, p.row_version, p.estado, p.fecha_objetivo_regla, p.fecha_esperada_desde, p.importe_esperado, "
            "       (SELECT COALESCE(sum(ph.importe_asignado), 0) FROM gapto.prevision_hechos ph "
            "          JOIN gapto.hechos_financieros h ON h.id = ph.hecho_id "
            "         WHERE ph.prevision_id = p.id AND h.estado = 'ACTIVO') "
            "  FROM gapto.previsiones p JOIN gapto.regla_versiones v ON v.id = p.regla_version_id "
            " WHERE v.regla_id = %s ORDER BY p.fecha_objetivo_regla, p.fecha_esperada_desde, p.created_at, p.id",
            (regla_id,))
        claves = ("id", "row_version", "estado", "fecha_objetivo", "fecha_esperada", "importe_esperado", "cubierto")
        return [dict(zip(claves, f)) for f in cur.fetchall()]


def _excepciones_importe(sesion, regla_id: uuid.UUID) -> set[dt.date]:
    with sesion.conexion.cursor() as cur:
        cur.execute("SELECT fecha_objetivo FROM gapto.regla_excepciones WHERE regla_id = %s "
                    "AND importe_override IS NOT NULL AND omitida IS NOT TRUE", (regla_id,))
        return {f[0] for f in cur.fetchall()}


def _transicion(sesion, prevision_id: uuid.UUID, estado: str) -> uuid.UUID | None:
    """request_id de la ULTIMA transicion auditada de la prevision al estado dado (None si no consta)."""
    fila = sesion.uno(
        "SELECT request_id FROM gapto.auditoria WHERE tabla = 'previsiones' AND registro_id = %s "
        "AND datos_despues->>'estado' = %s ORDER BY created_at DESC, id DESC LIMIT 1", (prevision_id, estado))
    return None if fila is None else fila[0]


def _operacion_raiz(sesion, request_id: uuid.UUID | None, contrato_id: uuid.UUID) -> str | None:
    """Operacion sellada en la auditoria de la RAIZ del contrato con ese request_id (W1/W5/W6), o None."""
    if request_id is None:
        return None
    fila = sesion.uno(
        "SELECT datos_despues->'intencion'->>'operacion' FROM gapto.auditoria WHERE tabla = 'entidades' "
        "AND registro_id = %s AND request_id = %s AND datos_despues->'intencion'->>'operacion' = ANY(%s) "
        "ORDER BY created_at DESC, id DESC LIMIT 1", (contrato_id, request_id, list(OPERACIONES_RAIZ)))
    return None if fila is None else fila[0]


def rama_cierre(sesion, p: dict[str, Any], contrato_id: uuid.UUID) -> str | None:
    """§9.2: null solo ABIERTA; COBRADA / PERDONADA / NO_COBRADA / CANCELADA_POR_TERMINACION / CANCELADA_OTRA / OTRA."""
    estado = p["estado"]
    if estado == ABIERTA:
        return None
    esperado = p["importe_esperado"]
    cubierto = D(p["cubierto"])
    if estado == REALIZADA:
        if esperado is None:
            return "OTRA"
        if cubierto == D(esperado):
            return "COBRADA"
        if D(0) < cubierto < D(esperado):
            return "PERDONADA"                      # W4 rama REALIZADA por menos (RN-04)
        return "OTRA"
    if estado == OMITIDA:
        rid = _transicion(sesion, p["id"], OMITIDA)
        # W4 rama OMITIDA (RN-04b): transicion auditada que no es efecto de W1/W5/W6 del contrato.
        if rid is not None and cubierto == 0 and _operacion_raiz(sesion, rid, contrato_id) is None:
            return "NO_COBRADA"
        return "OTRA"
    if estado == CANCELADA:
        rid = _transicion(sesion, p["id"], CANCELADA)
        if _operacion_raiz(sesion, rid, contrato_id) == w6.OPERACION:
            return "CANCELADA_POR_TERMINACION"      # la transicion concreta es efecto de ESA operacion W6
        return "CANCELADA_OTRA"
    return "OTRA"


def ultima_cuenta_cobro(sesion, regla_id: uuid.UUID) -> dict[str, Any] | None:
    """§9.2: (1) el ULTIMO cobro ACTIVO de la renta por instante de registro, desempate por id descendente; (2) su
    cuenta. Relacion ambigua, invisible o inexistente -> None, SIN retroceder a un cobro anterior."""
    fila = sesion.uno(
        "SELECT h.id FROM gapto.hechos_financieros h "
        "  JOIN gapto.prevision_hechos ph ON ph.hecho_id = h.id JOIN gapto.previsiones p ON p.id = ph.prevision_id "
        "  JOIN gapto.regla_versiones v ON v.id = p.regla_version_id "
        " WHERE v.regla_id = %s AND h.estado = 'ACTIVO' ORDER BY h.created_at DESC, h.id DESC LIMIT 1", (regla_id,))
    if fila is None:
        return None
    with sesion.conexion.cursor() as cur:
        cur.execute(
            "SELECT DISTINCT m.cuenta_id, c.nombre FROM gapto.hecho_movimientos_tesoreria x "
            "  JOIN gapto.movimientos_tesoreria m ON m.id = x.movimiento_tesoreria_id "
            "  LEFT JOIN gapto.cuentas c ON c.id = m.cuenta_id WHERE x.hecho_id = %s", (fila[0],))
        cuentas = cur.fetchall()
    if len(cuentas) != 1 or cuentas[0][1] is None:        # ambigua, inexistente o invisible bajo runtime
        return None
    return {"cuenta_id": cuentas[0][0], "nombre": cuentas[0][1]}


def _tipo(p: dict[str, Any], regla_id: uuid.UUID, medios: set[dt.date]) -> str:
    if p["id"] == id_complementaria(regla_id, p["fecha_objetivo"]):
        return "COMPLEMENTARIA"
    if p["fecha_objetivo"] in medios or (p["fecha_esperada"] is not None and p["fecha_esperada"].day == 15):
        return "MEDIO_MES"
    return "MES"


def _queda(esperado: D | None, cubierto: D) -> D | None:
    if esperado is None:
        return None
    return max(D(esperado) - cubierto, D(0))


def _vigente(c: dict[str, Any]) -> bool:
    return c["estado_documental"] == "FORMALIZADO" and c["fecha_fin_real"] is None


def _regla(sesion, regla_id: uuid.UUID, hoy: dt.date) -> dict[str, Any] | None:
    fila = sesion.uno(
        "SELECT v.importe_fijo, v.categoria_id FROM gapto.regla_versiones v WHERE v.regla_id = %s "
        "AND v.vigente_desde <= %s ORDER BY v.vigente_desde DESC LIMIT 1", (regla_id, hoy))
    if fila is None:
        fila = sesion.uno("SELECT v.importe_fijo, v.categoria_id FROM gapto.regla_versiones v WHERE v.regla_id = %s "
                          "ORDER BY v.vigente_desde LIMIT 1", (regla_id,))
    if fila is None:
        return None
    importe = None if fila[0] is None else D(fila[0])
    medio = None if importe is None or (importe / 2) != (importe / 2).quantize(CENT) else (importe / 2).quantize(CENT)
    return {"regla_id": regla_id, "importe": _txt(importe), "importe_medio_mes": _txt(medio), "categoria_id": fila[1]}


def renta_de_contrato(sesion, contrato_id: uuid.UUID, reloj: Reloj = reloj_sistema) -> dict[str, Any] | None:
    """L-REN-01. None si el contrato no es visible (ajeno = inexistente)."""
    c = repo_con.contrato(sesion, contrato_id)
    if c is None:
        return None
    hoy = hoy_owner(sesion, reloj)
    base = {"contrato_id": contrato_id, "dia_funcional": hoy, "codigo_inconsistencia": None, "acciones": [],
            "regla": None, "ultima_cuenta_cobro": None, "vivienda": None, "previsiones": []}
    regla_id = c["regla_renta_id"]
    if regla_id is None:
        return {**base, "estado_renta": "SIN_RENTA"}
    caso, contrato_regla = caso_regla(sesion, regla_id)
    ok = caso == CASO_RENTA and contrato_regla == contrato_id
    medios = _excepciones_importe(sesion, regla_id)
    yo = repo_prop.actor_self(sesion)
    partes_en: dict[dt.date, list] = {}
    previsiones = []
    for p in _previsiones(sesion, regla_id):
        cubierto = D(p["cubierto"])
        esperado = None if p["importe_esperado"] is None else D(p["importe_esperado"])
        queda = _queda(esperado, cubierto)
        acciones: list[str] = []
        if ok and p["estado"] == ABIERTA:
            acciones.append("COBRAR")
            acciones.append("PERDONAR" if cubierto > 0 else "NO_COBRADA")
        previsiones.append({
            "id": p["id"], "row_version": p["row_version"], "estado": p["estado"],
            "clave_mes": p["fecha_objetivo"].strftime("%Y-%m"), "fecha_esperada": p["fecha_esperada"],
            "importe_esperado": _txt(esperado), "cubierto": _txt(cubierto), "queda": _txt(queda),
            "tipo": _tipo(p, regla_id, medios),
            "tu_parte": _tu_parte(sesion, c["propiedad_id"], p["fecha_esperada"], esperado, yo, partes_en) if ok else None,
            "rama_cierre": rama_cierre(sesion, p, contrato_id) if ok else (None if p["estado"] == ABIERTA else "OTRA"),
            "vencida": p["estado"] == ABIERTA and p["fecha_esperada"] is not None and p["fecha_esperada"] < hoy,
            "acciones": acciones})
    if not ok:
        return {**base, "estado_renta": "INCONSISTENTE", "codigo_inconsistencia": caso if caso in CASOS_FAIL_CLOSED else "D5b",
                "previsiones": previsiones}
    return {**base, "estado_renta": "OK", "acciones": ["PRORROGAR", "TERMINAR"] if _vigente(c) else [],
            "regla": _regla(sesion, regla_id, hoy), "ultima_cuenta_cobro": ultima_cuenta_cobro(sesion, regla_id),
            "vivienda": _vivienda(sesion, c["propiedad_id"], hoy), "previsiones": previsiones}


def _partes_vivienda(sesion, propiedad_id: uuid.UUID, fecha: dt.date, cache: dict) -> list | None:
    """Titularidad de la vivienda en `fecha` con la MISMA lectura que W2/W3; None si no esta determinada (IC-3)."""
    if fecha not in cache:
        partes = cobro._titularidad(sesion, propiedad_id, fecha)
        cache[fecha] = partes if cobro._determinada(partes) else None
    return cache[fecha]


def _tu_parte(sesion, propiedad_id: uuid.UUID, fecha: dt.date | None, esperado: D | None, yo, cache: dict) -> str | None:
    """A2 «Tu parte»: parte propia del importe esperado segun la titularidad en la FECHA ESPERADA de la ocurrencia (R-07),
    repartida como W2/W3 (R-10). None si el importe es desconocido o la titularidad no esta determinada."""
    if esperado is None or fecha is None or yo is None:
        return None
    partes = _partes_vivienda(sesion, propiedad_id, fecha, cache)
    if partes is None:
        return None
    return _txt(cobro.reparto_del_periodo(D(esperado).quantize(CENT), partes).get(yo, D(0)))


def _vivienda(sesion, propiedad_id: uuid.UUID, hoy: dt.date) -> dict[str, Any] | None:
    """A2 «Vivienda»: nombre y titularidad HOY (partes con su actor resuelto); None si no esta determinada."""
    prop = repo_prop.leer(sesion, propiedad_id)
    partes = _partes_vivienda(sesion, propiedad_id, hoy, {})
    if prop is None or partes is None:
        return None
    return {"propiedad_id": propiedad_id, "nombre": prop["nombre"], "partes": partes_vista(sesion, partes)}


# ------------------------------------------------------------------ L-ACT y L-CTA
actores_vista = act.actores_vista
partes_vista = act.partes_vista


def actores_de_hecho(sesion, hecho_id: uuid.UUID) -> list[dict[str, Any]] | None:
    """L-ACT en el detalle del hecho: SOLO si el hecho es un cobro de renta (cadena D1); actores de sus atribuciones y
    contrapartes de sus obligaciones. None (sin clave en la respuesta) para cualquier otro hecho."""
    if not es_cobro_de_renta(sesion, hecho_id):
        return None
    with sesion.conexion.cursor() as cur:
        cur.execute("SELECT a.actor_id FROM gapto.efecto_atribuciones a JOIN gapto.hecho_efectos e ON e.id = a.efecto_id "
                    "WHERE e.hecho_id = %s ORDER BY a.actor_id::text", (hecho_id,))
        actores = [f[0] for f in cur.fetchall()]
        cur.execute("SELECT d.contraparte_actor_id FROM gapto.hecho_entidades v JOIN gapto.derechos_obligaciones_financieras d "
                    "ON d.entidad_id = v.entidad_id WHERE v.hecho_id = %s AND d.tipo = 'OBLIGACION_PAGO' "
                    "ORDER BY d.contraparte_actor_id::text", (hecho_id,))
        actores += [f[0] for f in cur.fetchall()]
    return actores_vista(sesion, actores)


def reparto_cuenta(sesion, cuenta_id: uuid.UUID, fecha: dt.date) -> dict[str, Any] | None:
    """L-CTA: primero visibilidad bajo runtime (None = invisible o inexistente); despues participaciones en `fecha`."""
    fila = sesion.uno("SELECT nombre FROM gapto.cuentas WHERE id = %s", (cuenta_id,))
    if fila is None:
        return None
    partes = repo_alq.participaciones_cuenta(sesion, cuenta_id, fecha)
    return {"cuenta_id": cuenta_id, "nombre": fila[0], "fecha": fecha,
            "reparto": partes_vista(sesion, partes) if partes else None}


# ------------------------------------------------------------------ L-REN-03 (admision del gesto)
def admision_cobro(sesion, prevision_id: uuid.UUID, reloj: Reloj = reloj_sistema) -> dict[str, Any] | None:
    """L-REN-03: ¿el cobro de TODA la prevision, hoy, en ultima_cuenta_cobro queda determinado? Informativa: el
    escritor revalida todo bajo sus locks. None si la prevision no es visible o no es de una regla de renta."""
    p = repo_alq.prevision_a_cobrar(sesion, prevision_id)
    if p is None or p["regla_id"] is None:
        return None
    caso, contrato_id = caso_regla(sesion, p["regla_id"])
    if caso in CASOS_GENERICOS:
        return None                                         # no es renta: la ruta no existe para previsiones genericas
    zona = zona_owner(sesion)                               # DES-M3-05 (09b-1): la MISMA zona que fija dia_funcional
    hoy = hoy_en(zona, reloj)
    esperado = None if p["importe_esperado"] is None else D(p["importe_esperado"])
    cubierto = D(p["conciliado"])
    queda = _queda(esperado, cubierto)
    salida: dict[str, Any] = {
        "prevision_id": prevision_id, "contrato_id": contrato_id, "dia_funcional": hoy, "zona_propietario": zona.key,
        "admisible": False,
        "motivo": None, "estado": p["estado"], "cubierto": _txt(cubierto), "queda": _txt(queda),
        "fecha_esperada": p["fecha_esperada"], "propuesta": None, "modo_previsto": None, "obligaciones_previstas": []}
    c = None if contrato_id is None else repo_con.contrato(sesion, contrato_id)
    if caso != CASO_RENTA or c is None:
        return {**salida, "motivo": "INCONSISTENTE"} if c is not None or contrato_id is None else None
    if p["estado"] != ABIERTA:
        return {**salida, "motivo": "NO_ABIERTA"}
    cuenta = ultima_cuenta_cobro(sesion, p["regla_id"])
    if cuenta is not None and queda is not None and queda > 0:
        salida["propuesta"] = {"prevision_id": prevision_id, "row_version": p["row_version"], "importe": _txt(queda),
                               "fecha": hoy, "cuenta_id": cuenta["cuenta_id"], "cuenta_nombre": cuenta["nombre"]}
    if cubierto > 0:
        return {**salida, "motivo": "COBRO_PARCIAL"}
    if queda is None or queda <= 0:
        return {**salida, "motivo": "IMPORTE_DESCONOCIDO"}
    if p["fecha_esperada"] is not None and p["fecha_esperada"] > hoy:
        return {**salida, "motivo": "NO_VENCIDA"}
    if cuenta is None:
        return {**salida, "motivo": "SIN_CUENTA_PREVIA"}
    yo = repo_prop.actor_self(sesion)
    if yo is None:
        raise LookupError("el tenant no tiene actor self")
    # NUCLEO COMUN de W2/W3 (AJ-M3-09: guarda estructural; el escritor llama a la MISMA funcion bajo sus locks).
    r = cobro.evaluar_cobro(sesion, propiedad_id=c["propiedad_id"], cuenta_id=cuenta["cuenta_id"], fecha_cobro=hoy,
                            fecha_ref=p["fecha_esperada"], importe=queda, yo=yo, declaradas=None, reloj=reloj,
                            bloquear=False)
    if isinstance(r, cobro.Rechazo):
        return {**salida, "motivo": r.codigo}
    obligaciones = [{**x, "importe": _txt(r.obligaciones[x["actor_id"]])}
                    for x in actores_vista(sesion, sorted(r.obligaciones, key=str))]
    salida.update(modo_previsto=r.modo, obligaciones_previstas=obligaciones)
    if obligaciones:
        return {**salida, "motivo": "CON_OBLIGACIONES"}
    return {**salida, "admisible": True}


# ------------------------------------------------------------------ L1 (tareas calculadas, sin escritura)
def _anadir_meses(fecha: dt.date, meses: int) -> dt.date:
    a, m = divmod(fecha.month - 1 + meses, 12)
    anio, mes = fecha.year + a, m + 1
    return dt.date(anio, mes, min(fecha.day, calendar.monthrange(anio, mes)[1]))


def avisos_fin(fin: dt.date) -> tuple[dt.date, dt.date]:
    """R-20: dia 1 del mes anterior al del ultimo dia y dia 1 del mes del ultimo dia (31-08 -> 01-07 y 01-08)."""
    primero = fin.replace(day=1)
    return _anadir_meses(primero, -1), primero


def suprimida_por_aniversario(fin: dt.date, inicio: dt.date | None) -> bool:
    """R-20 [v0.3]: sin tarea de fin si el DIA SIGUIENTE al ultimo dia es el aniversario (mismo mes y dia del inicio)."""
    if inicio is None:
        return False
    siguiente = fin + dt.timedelta(days=1)
    return (siguiente.month, siguiente.day) == (inicio.month, inicio.day)


def _contratos(sesion) -> list[dict[str, Any]]:
    with sesion.conexion.cursor() as cur:
        cur.execute(
            "SELECT c.entidad_id, e.nombre, c.estado_documental, c.fecha_inicio, c.fecha_fin_prevista, c.fecha_fin_real, "
            "       c.regla_renta_id, c.propiedad_entidad_id, pe.nombre "
            "  FROM gapto.contratos c JOIN gapto.entidades e ON e.id = c.entidad_id "
            "  LEFT JOIN gapto.entidades pe ON pe.id = c.propiedad_entidad_id "
            " WHERE e.tipo_entidad = 'CONTRATO' AND e.owner_user_id = current_setting('gapto.owner_user_id')::uuid "
            " ORDER BY c.fecha_fin_prevista NULLS LAST, c.entidad_id")
        claves = ("id", "nombre", "estado_documental", "fecha_inicio", "fecha_fin_prevista", "fecha_fin_real",
                  "regla_renta_id", "propiedad_id", "propiedad_nombre")
        return [dict(zip(claves, f)) for f in cur.fetchall()]


def _reglas_de_origen(sesion, contrato_id: uuid.UUID) -> list[uuid.UUID]:
    with sesion.conexion.cursor() as cur:
        cur.execute("SELECT id FROM gapto.reglas_financieras WHERE entidad_origen_id = %s ORDER BY id", (contrato_id,))
        return [f[0] for f in cur.fetchall()]


def tareas(sesion, reloj: Reloj = reloj_sistema) -> dict[str, Any]:
    hoy = hoy_owner(sesion, reloj)
    salida = []
    for c in _contratos(sesion):
        if not _vigente(c):
            continue
        comun = {"contrato_id": c["id"], "contrato_nombre": c["nombre"], "propiedad_nombre": c["propiedad_nombre"]}
        if c["regla_renta_id"] is None:
            # «Completa la renta» solo ante una ausencia LEGITIMA (§9.3): ninguna regla de origen en D5b.
            if any(caso_regla(sesion, r)[0] in CASOS_FAIL_CLOSED for r in _reglas_de_origen(sesion, c["id"])):
                continue
            clave = uuid.uuid5(NS_TAREAS, f"{c['id']}|tarea_completa_renta|{c['fecha_inicio']}")
            salida.append({"clave": clave, "tipo": "COMPLETA_RENTA", **comun})
            continue
        caso, contrato_regla = caso_regla(sesion, c["regla_renta_id"])
        fin = c["fecha_fin_prevista"]
        if caso != CASO_RENTA or contrato_regla != c["id"] or fin is None:
            continue
        if suprimida_por_aniversario(fin, c["fecha_inicio"]):
            continue                                        # «Prorrogar» queda en A9 hasta 04b (§9.3, R-M3-05)
        primero, segundo = avisos_fin(fin)
        if not primero <= hoy <= fin:
            continue
        # Clave de E2 §5: uuid5(contrato_id, "tarea_fin", fecha_fin_prevista) bajo el espacio de nombres fijo.
        clave = uuid.uuid5(NS_TAREAS, f"{c['id']}|tarea_fin|{fin.isoformat()}")
        salida.append({"clave": clave, "tipo": "FIN_CONTRATO", **comun, "fecha_fin_prevista": fin,
                       "aviso": segundo if hoy >= segundo else primero, "dias_restantes": (fin - hoy).days})
    return {"dia_funcional": hoy, "tareas": salida}


# ------------------------------------------------------------------ L-REN-02 (marca aditiva en filas de previsiones)
def marcar_rentas(sesion, filas: list[dict[str, Any]]) -> dict[Any, uuid.UUID | None]:
    """{prevision_id: contrato_id} de las filas que son previsiones de renta (D1) o de una regla de renta
    incoherente (D3/D4/D5b, contrato_id si se determina). Una consulta por lista; sin lock."""
    ids = [f["id"] for f in filas]
    if not ids:
        return {}
    with sesion.conexion.cursor() as cur:
        cur.execute("SELECT p.id, v.regla_id FROM gapto.previsiones p JOIN gapto.regla_versiones v "
                    "ON v.id = p.regla_version_id WHERE p.id = ANY(%s)", (ids,))
        reglas = cur.fetchall()
    casos: dict[uuid.UUID, tuple[str, uuid.UUID | None]] = {}
    salida: dict[Any, uuid.UUID | None] = {}
    for pid, regla_id in reglas:
        if regla_id not in casos:
            casos[regla_id] = caso_regla(sesion, regla_id)
        caso, contrato_id = casos[regla_id]
        if caso not in CASOS_GENERICOS:
            salida[pid] = contrato_id
    return salida


def json_texto(valor: Any) -> Any:
    if isinstance(valor, dict):
        return {k: json_texto(v) for k, v in valor.items()}
    if isinstance(valor, (list, tuple)):
        return [json_texto(v) for v in valor]
    if isinstance(valor, (uuid.UUID, dt.date, D)):
        return str(valor)
    return valor

