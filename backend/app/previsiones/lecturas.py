# ============================================================
# GAPTO MOBILE 2027
# Fichero: lecturas.py
# Ruta: backend/app/previsiones/lecturas.py
# Descripcion: Read models de la confirmacion de previsiones (F05-06 M5; F05
#   §59 F05-D044 decisiones 6 y 7; D-M5-07, D-M5-08; AJ-M5-DEC-04, 08; lamina
#   PREV v0.2 y HOME-01 v0.4). SOLO SELECT, sin locks propios, gapto_runtime
#   con RLS: el owner sale de la GUC, nunca de un parametro.
#
#   Definiciones (sobre previsiones ABIERTAS; `hoy` = hoy_owner, nunca UTC):
#   - cubierto = suma de importe_asignado de vinculos con hecho ACTIVO (como
#     resumen_realidad del motor); con_realidad = al menos uno.
#   - vencida = fecha_esperada_hasta (o desde si faltase) < hoy.
#   - Requiere atencion = vencida o con_realidad (una parcial no vencida
#     sigue aqui, D-PREV-09). Orden: vencidas por fecha e id y despues las
#     parciales por fecha e id.
#   - Proximos = sin realidad y fecha >= hoy; las tres primeras por fecha e id.
#   - «queda» = esperado - cubierto solo si el esperado es conocido y el
#     resultado es > 0; desviacion = cubierto - esperado si es > 0 (D-PREV-13).
#     Esperado desconocido -> None («Desconocido»), NUNCA 0.
#   - Importes por naturaleza (AJ-M5-DEC-04): GASTO -> «Por pagar», INGRESO
#     -> «Por cobrar», TRANSFERENCIA no suma. Cada naturaleza cuenta aparte
#     las que tienen el esperado desconocido. Nunca un total unico; Inicio no
#     suma importes (solo el recuento comun y las filas).
#   - Estados excluidos: las listas solo leen ABIERTAS, asi que REALIZADA,
#     OMITIDA, CANCELADA y sus derivados REQUIERE_REVISION y REALIZADA_SIN_
#     REALIDAD_ACTIVA (DEU-M5-PREV-REVISION) no aparecen. El detalle por id
#     devuelve cualquier estado, sin acciones fuera de ABIERTA.
#   - Las previsiones nunca entran en resultado_mes ni en la liquidez
#     (MONTH-RULE-06): este modulo no lo toca.
#   - «Sin fecha»: la seccion existe en el contrato, pero fecha_esperada_desde y
#     _hasta son NOT NULL en el head fisico, de modo que hoy siempre va vacia.
#
#   Candidatos de «Ya lo registre» (AJ-M5-DEC-08): hecho ACTIVO del owner, del
#   mismo tipo; mismo tercero o misma categoria (sin ninguno en la prevision:
#   lista vacia con mensaje); fecha en la ventana; importe_total conocido, misma
#   moneda y porcion disponible > 0 (importe_total - todos los vinculos del
#   hecho, sea cual sea el estado de su prevision, como G-R1-C); excluidos los
#   ya vinculados a esta prevision; orden por cercania de fecha y sin
#   preseleccion. VENTANA_CANDIDATOS_DIAS y VENTANA_CANDIDATOS_AMPLIADA_DIAS
#   son una HEURISTICA UX REVISABLE (P-PREV-07), no un invariante: vincular no
#   aplica la ventana y la autoridad final es OP-17 bajo locks.
# Version: 0.1.0 (F05-06 M5 §A2)
# Version: 0.2.0 (F05-06 M5-B; F05-D047 §61.1; AJ-M5BM1-05): el detalle anade
#   `pendiente` (esperado - cubierto ACTIVO, con signo; derivado y nunca
#   persistido; None si el esperado es desconocido), `recalculable` (el valor
#   persistido de recalculo_automatico; Q4/DEU-M5B-RECALC-OMITIDA: la UI no lo
#   ofrece), `sucesor` (cabeza RODANTE ABIERTA posterior de la misma regla, con
#   su row_version, para reabrir) y las acciones «Dar por cubierta» (ABIERTA con
#   realidad ACTIVA, EUR y tipo confirmable; sin realidad, el motivo informa de
#   «No hubo este mes» sin ofrecerlo) y «Reabrir» (REALIZADA, incluida la
#   derivada sin realidad, y OMITIDA; CANCELADA nunca).
# Version: 0.3.0 (F05-06 M5-B v1.1; HANDOFF_M5BM1 §6): «Resueltas este mes».
#   `resueltas_mes` (SOLO SELECT, sin locks): previsiones REALIZADA (incluida la
#   derivada REALIZADA_SIN_REALIDAD_ACTIVA) y OMITIDA de tipo confirmable cuya
#   transicion terminal es del mes natural de `hoy` (hoy_owner). CANCELADA no
#   aparece. Fecha de la transicion (FECHAS_RESOLUCION, por orden):
#     1. AUDITORIA: la ultima fila de gapto.auditoria de la prevision
#        (ACTUALIZAR) cuyo datos_despues.estado es el estado vigente y cuyo
#        datos_antes.estado es otro, en la zona del owner;
#     2. OBJETIVO: si no hay esa fila (p. ej. datos cargados sin auditoria), la
#        fecha objetivo de la prevision (fecha_esperada_hasta, o desde), y se
#        dice en `resuelta_por`.
#   No calcula nada financiero nuevo ni suma a ningun total: «Por pagar», «Por
#   cobrar» y `n` de pendientes no la incluyen. Orden: mas recientes primero.
# Version: 0.4.0 (F06 T3-F06 · F04-R-HIP, subhito F05; literal F05 v1.2 S7/S10;
#   D-08 de la adenda v1.3 del mandato): `es_prevision_de_cuota` (predicado
#   unico de la guarda «prevision de cuota», SELECT sin lock sobre
#   financiacion_cuotas.prevision_id). El detalle de la prevision de una cuota
#   dice, en CUALQUIER estado y antes de las ramas de estado, moneda y tipo, que
#   registrar, ya_lo_registre, swipe, omitir, dar_por_cubierta y reabrir no estan
#   disponibles, con codigo PREVISION_DE_CUOTA y su texto. Candidatos: la de una
#   cuota no propone ninguno, y un hecho de financiacion (vinculo FINANCIACION
#   de nivel efecto) no es candidato de ninguna prevision.
# Version: 0.5.0 (F06 T3-F06 bloque 2 F06-01H; literal F05 Q3-Hd v1.1): Q3-S2: marca aditiva codigo PREVISION_DE_CUOTA en las filas de lista (_marcar_cuotas, una consulta por lista, sin lock).
# Version: 0.6.0 (F06 T4 · D-C7-10, mandato 7041970a…; Q3-Hd v1.2 candidato): las filas de cuota de Inicio y
#   Pendientes (no las resueltas) ganan el bloque `cuota` (hipotecas.swipe_cuota.anadir_bloques, lectura en
#   lote, sin lock, solo sobre las filas que se publican), despues de la marca. Las filas ordinarias, el orden y
#   los recuentos no cambian.
# Version: 0.7.0 (F06 TU-F06 B7 · UXF C1 · P11; contrato C1 v0.9 §4 C1-S2, §14.4, §18.2, §19.1; mandato C1 v1.1):
#   `detalle` clasifica con UNA sentencia (hipotecas.boton_cuota.instantanea). La prevision de una cuota toma de
#   esa misma instantanea la fila (estado, realidad, cobertura), el derivado, los vinculos activos, `cuota_ref` y
#   la accion de navegacion `pagar_cuota`; sus seis acciones genericas no cambian. La ordinaria sigue el camino de
#   siempre, byte a byte (sin `cuota_ref` ni `pagar_cuota`).
# ============================================================

from __future__ import annotations

import datetime as dt
import decimal
import uuid
from typing import Any

from app.comun.fecha_funcional import limites_mes, zona_owner
from app.comun.rutas_categoria import catalogo, ruta_texto
from app.core.unidad_trabajo import SesionMotor

#: Heuristica UX revisable (no invariante): ±15 dias alrededor del intervalo
#: esperado; «Buscar en mas fechas» amplia a ±60 con los mismos filtros.
VENTANA_CANDIDATOS_DIAS = 15
VENTANA_CANDIDATOS_AMPLIADA_DIAS = 60
MAX_REQUIERE_ATENCION_INICIO = 2
MAX_PROXIMOS = 3
MONEDA_V1 = "EUR"
#: «Resueltas este mes»: estados terminales que se listan (CANCELADA nunca) y origen de su fecha.
ESTADOS_RESUELTAS = ("REALIZADA", "OMITIDA")
FECHAS_RESOLUCION = ("AUDITORIA", "OBJETIVO")

NATURALEZA = {"GASTO": "POR_PAGAR", "INGRESO": "POR_COBRAR", "TRANSFERENCIA": "ENTRE_CUENTAS"}
TIPOS_CONFIRMABLES = ("GASTO", "INGRESO", "TRANSFERENCIA")
MENSAJE_SIN_CRITERIO = ("Esta previsión no tiene tercero ni categoría: no hay registros que proponer. "
                        "Puedes registrarlo desde la previsión.")

_CENT = decimal.Decimal("0.01")
_CERO = decimal.Decimal(0)

_COLUMNAS = (
    "SELECT p.id, p.row_version, p.estado, th.codigo, p.concepto, p.tercero_id, t.nombre, p.categoria_id, "
    "p.fecha_esperada_desde, p.fecha_esperada_hasta, p.moneda, p.importe_esperado, "
    "p.cuenta_salida_esperada_id, cs.nombre, p.cuenta_entrada_esperada_id, ce.nombre, p.regla_version_id, "
    "p.presupuestable, "
    "EXISTS (SELECT 1 FROM gapto.mapeos_importacion m WHERE m.tabla_destino = 'previsiones' "
    "        AND m.registro_destino_id = p.id), "
    "(SELECT count(*) FROM gapto.prevision_hechos pv JOIN gapto.hechos_financieros h ON h.id = pv.hecho_id "
    " WHERE pv.prevision_id = p.id AND h.estado = 'ACTIVO'), "
    "(SELECT COALESCE(sum(pv.importe_asignado), 0) FROM gapto.prevision_hechos pv "
    " JOIN gapto.hechos_financieros h ON h.id = pv.hecho_id WHERE pv.prevision_id = p.id AND h.estado = 'ACTIVO') "
    "FROM gapto.previsiones p JOIN gapto.tipos_hecho th ON th.id = p.tipo_hecho_id "
    "LEFT JOIN gapto.terceros t ON t.id = p.tercero_id "
    "LEFT JOIN gapto.cuentas cs ON cs.id = p.cuenta_salida_esperada_id "
    "LEFT JOIN gapto.cuentas ce ON ce.id = p.cuenta_entrada_esperada_id "
)


def _texto(valor: decimal.Decimal | None) -> str | None:
    return None if valor is None else str(decimal.Decimal(valor).quantize(_CENT))


def _fecha_ref(desde: dt.date | None, hasta: dt.date | None) -> dt.date | None:
    return hasta if hasta is not None else desde


def _origen(regla_version_id, v3: bool) -> str:
    if v3:
        return "V3"
    return "REGLA" if regla_version_id is not None else "MANUAL"


def _fila(f: tuple, nodos: dict, hoy: dt.date) -> dict[str, Any]:
    (pid, row_version, estado, tipo, concepto, tercero_id, tercero, categoria_id, desde, hasta, moneda, esperado,
     cs_id, cs_nombre, ce_id, ce_nombre, regla_version_id, presupuestable, v3, n_activos, cubierto) = f
    cubierto = decimal.Decimal(cubierto)
    esperado = None if esperado is None else decimal.Decimal(esperado)
    queda = desviacion = None
    if esperado is not None:
        if esperado - cubierto > 0:
            queda = esperado - cubierto
        elif cubierto - esperado > 0:
            desviacion = cubierto - esperado
    ref = _fecha_ref(desde, hasta)
    nodo = nodos.get(categoria_id) if categoria_id is not None else None
    return {
        "id": pid, "row_version": row_version, "estado": estado, "tipo": tipo,
        "naturaleza": NATURALEZA.get(tipo), "concepto": concepto,
        "tercero": None if tercero_id is None else {"id": tercero_id, "nombre": tercero},
        "categoria": None if nodo is None else {"id": nodo["id"], "nombre": nodo["nombre"], "ruta": ruta_texto(nodo)},
        "fecha_desde": desde, "fecha_hasta": hasta, "moneda": moneda,
        "importe_esperado": _texto(esperado), "cubierto": _texto(cubierto),
        "queda": _texto(queda), "desviacion": _texto(desviacion),
        "con_realidad": n_activos > 0, "pagos": n_activos,
        "vencida": estado == "ABIERTA" and ref is not None and ref < hoy,
        "cuenta_salida": None if cs_id is None else {"id": cs_id, "nombre": cs_nombre},
        "cuenta_entrada": None if ce_id is None else {"id": ce_id, "nombre": ce_nombre},
        "origen": _origen(regla_version_id, v3), "presupuestable": presupuestable,
        "_ref": ref, "_esperado": esperado, "_queda": queda, "_cubierto": cubierto,
    }


def _publica(fila: dict[str, Any]) -> dict[str, Any]:
    return {k: v for k, v in fila.items() if not k.startswith("_")}


def _abiertas(sesion: SesionMotor, hoy: dt.date) -> list[dict[str, Any]]:
    nodos = catalogo(sesion)
    with sesion.conexion.cursor() as cur:
        cur.execute(_COLUMNAS + "WHERE p.estado = 'ABIERTA' AND th.codigo = ANY(%s)", (list(TIPOS_CONFIRMABLES),))
        return _marcar_cuotas(sesion, [_fila(f, nodos, hoy) for f in cur.fetchall()])


def _con_bloques(sesion: SesionMotor, publicadas: list[dict[str, Any]], hoy: dt.date) -> None:
    """D-C7-10: bloque `cuota` del gesto «Pagado» en las filas de cuota QUE SE PUBLICAN (una lectura en lote; el resto
    de abiertas no se calcula). Import tardio: hipotecas -> api -> previsiones."""
    from app.hipotecas import swipe_cuota
    swipe_cuota.anadir_bloques(sesion, publicadas, hoy)


def _marcar_cuotas(sesion: SesionMotor, filas: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """F06-01H (literal F05 Q3-Hd, Q3-S2): marca aditiva `codigo` = PREVISION_DE_CUOTA en las filas que son la
    prevision de una cuota (mismo predicado que es_prevision_de_cuota). Una consulta por lista, sin lock; no
    cambia orden, filtros ni recuentos, y las demas filas no llevan la clave."""
    if not filas:
        return filas
    with sesion.conexion.cursor() as cur:
        cur.execute("SELECT DISTINCT prevision_id FROM gapto.financiacion_cuotas WHERE prevision_id = ANY(%s)",
                    ([f["id"] for f in filas],))
        cuotas = {r[0] for r in cur.fetchall()}
    for f in filas:
        if f["id"] in cuotas:
            f["codigo"] = CODIGO_PREVISION_DE_CUOTA
    return filas


def _clave(fila: dict[str, Any]) -> tuple:
    return (fila["_ref"] is None, fila["_ref"] or dt.date.max, str(fila["id"]))


def _requiere_atencion(filas: list[dict[str, Any]]) -> list[dict[str, Any]]:
    vencidas = sorted((f for f in filas if f["vencida"]), key=_clave)
    parciales = sorted((f for f in filas if not f["vencida"] and f["con_realidad"]), key=_clave)
    return vencidas + parciales


def inicio(sesion: SesionMotor, hoy: dt.date) -> dict[str, Any]:
    """Inicio (HOME-01 v0.4): recuento comun, las dos primeras y los proximos.
    Sin importes sumados."""
    filas = _abiertas(sesion, hoy)
    atencion = _requiere_atencion(filas)
    proximos = sorted((f for f in filas if not f["con_realidad"] and f["_ref"] is not None and f["_ref"] >= hoy),
                      key=_clave)
    _con_bloques(sesion, atencion[:MAX_REQUIERE_ATENCION_INICIO] + proximos[:MAX_PROXIMOS], hoy)
    return {
        "hoy": hoy,
        "requiere_atencion": {"n": len(atencion),
                              "primeras": [_publica(f) for f in atencion[:MAX_REQUIERE_ATENCION_INICIO]]},
        "proximos": [_publica(f) for f in proximos[:MAX_PROXIMOS]],
    }


def _por_naturaleza(filas: list[dict[str, Any]], tipo: str) -> dict[str, Any]:
    """Lo que falta por naturaleza: «queda» si el esperado es conocido; las de
    esperado desconocido se cuentan aparte (nunca como 0)."""
    propias = [f for f in filas if f["tipo"] == tipo]
    conocidas = [f for f in propias if f["_esperado"] is not None]
    importe = None if not conocidas and propias else sum((f["_queda"] or _CERO for f in conocidas), _CERO)
    return {"importe": _texto(importe), "n": len(propias), "desconocidos": len(propias) - len(conocidas)}


def pendientes(sesion: SesionMotor, hoy: dt.date) -> dict[str, Any]:
    """Lista «Pendientes» (HOME-01 I04, PREV B): vencidas, con pago parcial y
    sin fecha, con «Por pagar» y «Por cobrar» separados; al final, aparte y sin
    sumar, «Resueltas este mes» (v0.3.0)."""
    filas = _abiertas(sesion, hoy)
    atencion = _requiere_atencion(filas)
    _con_bloques(sesion, atencion + [f for f in filas if f["_ref"] is None], hoy)
    return {
        "hoy": hoy,
        "n": len(atencion),
        "por_pagar": _por_naturaleza(atencion, "GASTO"),
        "por_cobrar": _por_naturaleza(atencion, "INGRESO"),
        "secciones": {
            "vencidas": [_publica(f) for f in atencion if f["vencida"]],
            "con_pago_parcial": [_publica(f) for f in atencion if not f["vencida"]],
            "sin_fecha": [_publica(f) for f in filas if f["_ref"] is None],
        },
        "resueltas_mes": resueltas_mes(sesion, hoy),
    }


def _derivado(fila: dict[str, Any]) -> str | None:
    if fila["estado"] == "REALIZADA" and not fila["con_realidad"]:
        return "REALIZADA_SIN_REALIDAD_ACTIVA"
    if fila["estado"] in ("OMITIDA", "CANCELADA") and fila["con_realidad"]:
        return "REQUIERE_REVISION"
    return None


def resueltas_mes(sesion: SesionMotor, hoy: dt.date) -> dict[str, Any]:
    """«Resueltas este mes»: REALIZADA y OMITIDA cuya transicion terminal cae en
    el mes de `hoy` (auditoria; si no la hay, fecha objetivo). Sin totales."""
    nodos = catalogo(sesion)
    zona = zona_owner(sesion)
    inicio, fin = limites_mes(hoy)
    with sesion.conexion.cursor() as cur:
        cur.execute(
            _COLUMNAS.replace("FROM gapto.previsiones p ", ", (SELECT max(a.created_at) FROM gapto.auditoria a "
                              "WHERE a.tabla = 'previsiones' AND a.registro_id = p.id AND a.accion = 'ACTUALIZAR' "
                              "AND a.datos_despues ->> 'estado' = p.estado "
                              "AND a.datos_antes ->> 'estado' IS DISTINCT FROM p.estado) "
                              "FROM gapto.previsiones p ", 1)
            + "WHERE p.estado = ANY(%s) AND th.codigo = ANY(%s)", (list(ESTADOS_RESUELTAS), list(TIPOS_CONFIRMABLES)))
        filas = []
        crudas = cur.fetchall()
        compuestas = _marcar_cuotas(sesion, [_fila(f[:-1], nodos, hoy) for f in crudas])
        for f, fila in zip(crudas, compuestas):
            instante = f[-1]
            if instante is not None:
                fecha, origen = instante.astimezone(zona).date(), FECHAS_RESOLUCION[0]
            else:
                fecha, origen = fila["_ref"], FECHAS_RESOLUCION[1]
            if fecha is None or not inicio <= fecha < fin:
                continue
            filas.append(({**_publica(fila), "estado_derivado": _derivado(fila), "resuelta_el": fecha,
                           "resuelta_por": origen}, instante))
    # Mas recientes primero: por fecha y, dentro del dia, por el instante de la transicion.
    filas.sort(key=lambda x: (x[0]["resuelta_el"], x[1] or dt.datetime.min.replace(tzinfo=dt.timezone.utc),
                              str(x[0]["id"])), reverse=True)
    return {"desde": inicio, "hasta": fin - dt.timedelta(days=1), "n": len(filas), "filas": [f for f, _ in filas]}


# ------------------------------------------------------------------ detalle
def _accion(disponible: bool, motivo: str | None = None) -> dict[str, Any]:
    return {"disponible": disponible, "motivo": None if disponible else motivo}


#: F04-R-HIP S7/S10 (D-08): codigo y texto de la prevision de una cuota.
CODIGO_PREVISION_DE_CUOTA = "PREVISION_DE_CUOTA"
MOTIVO_PREVISION_DE_CUOTA = ("Esta previsión es una cuota de una financiación (hipoteca o préstamo): "
                             "se paga desde la financiación, no desde aquí.")
_ACCIONES = ("registrar", "ya_lo_registre", "omitir", "swipe", "dar_por_cubierta", "reabrir")


MOTIVO_SIN_REALIDAD = ("Solo se puede dar por cubierta cuando ya hay algo registrado y enlazado. "
                       "Si este mes no hubo, existe «No hubo este mes».")


def _acciones_m5b(fila: dict[str, Any], estado_derivado: str | None) -> dict[str, dict[str, Any]]:
    """F05-06 M5-B: «Dar por cubierta» y «Reabrir» (sin swipe en ninguna)."""
    if fila["moneda"] != MONEDA_V1:
        motivo = "Solo se pueden confirmar previsiones en euros en esta versión."
        return {"dar_por_cubierta": _accion(False, motivo), "reabrir": _accion(False, motivo)}
    if estado_derivado == "REQUIERE_REVISION":  # DEU-M5-PREV-REVISION: fuera de M5-B
        motivo = "Esta previsión necesita revisión: aquí solo se consulta."
        return {"dar_por_cubierta": _accion(False, motivo), "reabrir": _accion(False, motivo)}
    if fila["estado"] == "ABIERTA" and estado_derivado is None:
        if fila["tipo"] not in TIPOS_CONFIRMABLES:
            dar = _accion(False, "Esta previsión no se confirma desde aquí.")
        else:
            dar = _accion(fila["con_realidad"], MOTIVO_SIN_REALIDAD)
        reabrir = _accion(False, "Ya está pendiente.")
    elif fila["estado"] in ("REALIZADA", "OMITIDA"):
        dar = _accion(False, "Esta previsión ya no está pendiente.")
        reabrir = _accion(True)
    else:
        dar = _accion(False, "Esta previsión ya no está pendiente.")
        reabrir = _accion(False, "Una previsión cancelada no se reabre desde la app.")
    return {"dar_por_cubierta": dar, "reabrir": reabrir}


def acciones(fila: dict[str, Any], estado_derivado: str | None, *, de_cuota: bool = False) -> dict[str, dict[str, Any]]:
    """Acciones de la prevision con su motivo en lenguaje llano. La de una
    cuota (F04-R-HIP S7/S10) no ofrece ninguna, en cualquier estado."""
    if de_cuota:
        return {k: {**_accion(False, MOTIVO_PREVISION_DE_CUOTA), "codigo": CODIGO_PREVISION_DE_CUOTA}
                for k in _ACCIONES}
    return {**_acciones_m5(fila, estado_derivado), **_acciones_m5b(fila, estado_derivado)}


def _acciones_m5(fila: dict[str, Any], estado_derivado: str | None) -> dict[str, dict[str, Any]]:
    if fila["estado"] != "ABIERTA" or estado_derivado is not None:
        motivo = "Esta previsión ya no está pendiente: aquí solo se consulta."
        return {k: _accion(False, motivo) for k in ("registrar", "ya_lo_registre", "omitir", "swipe")}
    if fila["moneda"] != MONEDA_V1:
        motivo = "Solo se pueden confirmar previsiones en euros en esta versión."
        return {k: _accion(False, motivo) for k in ("registrar", "ya_lo_registre", "omitir", "swipe")}
    if fila["tipo"] not in TIPOS_CONFIRMABLES:
        motivo = "Este tipo de previsión no se confirma desde aquí."
        return {k: _accion(False, motivo) for k in ("registrar", "ya_lo_registre", "omitir", "swipe")}
    omitir = _accion(not fila["con_realidad"], "«No hubo este mes» no está disponible: ya tiene un pago enlazado.")
    cuenta = fila["cuenta_salida"] if fila["tipo"] == "GASTO" else fila["cuenta_entrada"]
    if fila["tipo"] == "TRANSFERENCIA":
        swipe = _accion(False, "Las transferencias se registran con su formulario.")
    elif fila["_esperado"] is None:
        swipe = _accion(False, "Sin importe esperado no hay confirmación rápida: indica el importe real en el formulario.")
    elif fila["con_realidad"]:
        swipe = _accion(False, "Ya tiene un pago enlazado: registra o enlaza el resto desde el formulario.")
    elif cuenta is None:
        swipe = _accion(False, "No tiene una cuenta prevista: elige la cuenta en el formulario.")
    else:
        swipe = _accion(True)
    return {"registrar": _accion(True), "ya_lo_registre": _accion(True), "omitir": omitir, "swipe": swipe}


def detalle(sesion: SesionMotor, prevision_id: uuid.UUID, hoy: dt.date) -> dict[str, Any] | None:
    """Detalle por id en CUALQUIER estado (AJ de Q6); None si no es visible."""
    from app.hipotecas import boton_cuota

    nodos = catalogo(sesion)
    foto = boton_cuota.instantanea(sesion, _COLUMNAS, prevision_id)  # UNA sentencia (C1 §14.4, §19.1)
    if foto is None:
        return None
    if boton_cuota.es_cuota(foto):
        return _detalle_cuota(sesion, prevision_id, foto, nodos, hoy)
    f = sesion.uno(_COLUMNAS + "WHERE p.id = %s", (prevision_id,))
    if f is None:
        return None
    fila = _fila(f, nodos, hoy)
    derivado = _derivado(fila)
    with sesion.conexion.cursor() as cur:
        cur.execute(
            "SELECT pv.id, pv.hecho_id, pv.importe_asignado, h.fecha_hecho, h.concepto, h.importe_total "
            "FROM gapto.prevision_hechos pv JOIN gapto.hechos_financieros h ON h.id = pv.hecho_id "
            "WHERE pv.prevision_id = %s AND h.estado = 'ACTIVO' ORDER BY h.fecha_hecho, pv.id", (prevision_id,))
        vinculos = [{"vinculo_id": v[0], "hecho_id": v[1], "importe_asignado": _texto(v[2]), "fecha_hecho": v[3],
                     "concepto": v[4], "importe_total": _texto(v[5])} for v in cur.fetchall()]
    return _cola_detalle(sesion, prevision_id, fila, derivado, vinculos,
                         acciones(fila, derivado, de_cuota=False))


def _detalle_cuota(sesion: SesionMotor, prevision_id: uuid.UUID, foto: tuple, nodos: dict,
                   hoy: dt.date) -> dict[str, Any]:
    """C1: estado, realidad, derivado, vinculos activos, `cuota_ref` y `pagar_cuota` de la MISMA instantanea."""
    from app.hipotecas import boton_cuota

    fila = _fila(foto[:boton_cuota.N_BASE], nodos, hoy)
    derivado = _derivado(fila)
    ref, pagar = boton_cuota.evaluar(foto, fila["estado"], hoy)
    salida = _cola_detalle(sesion, prevision_id, fila, derivado, boton_cuota.vinculos(foto, _texto),
                           {**acciones(fila, derivado, de_cuota=True), "pagar_cuota": pagar})
    salida["cuota_ref"] = ref
    return salida


def _cola_detalle(sesion: SesionMotor, prevision_id: uuid.UUID, fila: dict[str, Any], derivado: str | None,
                  vinculos: list[dict[str, Any]], acciones_: dict[str, dict[str, Any]]) -> dict[str, Any]:
    pendiente = None if fila["_esperado"] is None else fila["_esperado"] - fila["_cubierto"]
    extra = sesion.uno("SELECT p.recalculo_automatico, p.fecha_objetivo_regla, v.regla_id FROM gapto.previsiones p "
                       "LEFT JOIN gapto.regla_versiones v ON v.id = p.regla_version_id WHERE p.id = %s", (prevision_id,))
    recalculable, objetivo, regla_id = extra
    sucesor = None
    if regla_id is not None and objetivo is not None:
        s = sesion.uno("SELECT p.id, p.row_version FROM gapto.previsiones p JOIN gapto.regla_versiones v "
                       "ON v.id = p.regla_version_id WHERE v.regla_id = %s AND p.estado = 'ABIERTA' "
                       "AND p.fecha_objetivo_regla > %s ORDER BY p.fecha_objetivo_regla, p.id LIMIT 1",
                       (regla_id, objetivo))
        if s is not None:
            sucesor = {"id": s[0], "row_version": s[1]}
    return {**_publica(fila), "estado_derivado": derivado, "vinculos": vinculos,
            "acciones": acciones_,
            "pendiente": _texto_con_signo(pendiente),
            "recalculable": bool(recalculable), "sucesor": sucesor}


def _texto_con_signo(valor: decimal.Decimal | None) -> str | None:
    """Pendiente derivado con su signo (negativo = se registró más de lo esperado)."""
    return None if valor is None else str(decimal.Decimal(valor).quantize(_CENT))


# ------------------------------------------------------------------ candidatos
_CANDIDATOS = (
    "SELECT h.id, h.fecha_hecho, h.concepto, h.importe_total, h.moneda, "
    "(SELECT COALESCE(sum(pv.importe_asignado), 0) FROM gapto.prevision_hechos pv WHERE pv.hecho_id = h.id), "
    "(SELECT count(*) FROM gapto.prevision_hechos pv JOIN gapto.previsiones q ON q.id = pv.prevision_id "
    " WHERE pv.hecho_id = h.id AND q.moneda <> h.moneda), "
    "(SELECT t.nombre FROM gapto.hecho_terceros ht JOIN gapto.terceros t ON t.id = ht.tercero_id "
    " WHERE ht.hecho_id = h.id ORDER BY ht.principal DESC, ht.id LIMIT 1), "
    "(SELECT c.nombre FROM gapto.hecho_movimientos_tesoreria hm JOIN gapto.movimientos_tesoreria m "
    " ON m.id = hm.movimiento_tesoreria_id JOIN gapto.cuentas c ON c.id = m.cuenta_id "
    " WHERE hm.hecho_id = h.id ORDER BY m.id LIMIT 1), "
    "(SELECT e.categoria_id FROM gapto.hecho_efectos e WHERE e.hecho_id = h.id AND e.categoria_id IS NOT NULL "
    " ORDER BY e.id LIMIT 1) "
    "FROM gapto.hechos_financieros h JOIN gapto.tipos_hecho th ON th.id = h.tipo_hecho_id "
    "WHERE h.estado = 'ACTIVO' AND th.codigo = %(tipo)s AND h.moneda = %(moneda)s "
    "AND h.importe_total IS NOT NULL "
    "AND h.fecha_hecho BETWEEN %(desde)s AND %(hasta)s "
    "AND NOT EXISTS (SELECT 1 FROM gapto.prevision_hechos pv WHERE pv.hecho_id = h.id "
    "                AND pv.prevision_id = %(prevision)s) "
    # F04-R-HIP S7: un hecho de financiacion (vinculo FINANCIACION de nivel efecto) no es candidato.
    "AND NOT EXISTS (SELECT 1 FROM gapto.hecho_entidades fv JOIN gapto.entidades fn ON fn.id = fv.entidad_id "
    "                WHERE fv.hecho_id = h.id AND fv.efecto_id IS NOT NULL AND fn.tipo_entidad = 'FINANCIACION') "
    "AND ({coincide})"
)
_POR_TERCERO = "EXISTS (SELECT 1 FROM gapto.hecho_terceros ht WHERE ht.hecho_id = h.id AND ht.tercero_id = %(tercero)s)"
_POR_CATEGORIA = ("EXISTS (SELECT 1 FROM gapto.hecho_efectos e WHERE e.hecho_id = h.id "
                  "AND e.categoria_id = %(categoria)s)")


def _distancia(fecha: dt.date, desde: dt.date, hasta: dt.date) -> int:
    if fecha < desde:
        return (desde - fecha).days
    if fecha > hasta:
        return (fecha - hasta).days
    return 0


def candidatos(sesion: SesionMotor, prevision_id: uuid.UUID, *, ampliado: bool = False) -> dict[str, Any] | None:
    """Candidatos de «Ya lo registre». None si la prevision no es visible."""
    p = sesion.uno(
        "SELECT th.codigo, p.moneda, p.tercero_id, p.categoria_id, p.fecha_esperada_desde, p.fecha_esperada_hasta "
        "FROM gapto.previsiones p JOIN gapto.tipos_hecho th ON th.id = p.tipo_hecho_id WHERE p.id = %s",
        (prevision_id,))
    if p is None:
        return None
    tipo, moneda, tercero, categoria, desde, hasta = p
    dias = VENTANA_CANDIDATOS_AMPLIADA_DIAS if ampliado else VENTANA_CANDIDATOS_DIAS
    salida = {"prevision_id": prevision_id, "ampliado": ampliado, "ventana_dias": dias, "mensaje": None,
              "candidatos": []}
    if es_prevision_de_cuota(sesion, prevision_id):  # F04-R-HIP S7
        return {**salida, "mensaje": MOTIVO_PREVISION_DE_CUOTA, "codigo": CODIGO_PREVISION_DE_CUOTA}
    if tercero is None and categoria is None:
        return {**salida, "mensaje": MENSAJE_SIN_CRITERIO}
    desde = desde or hasta
    hasta = hasta or desde
    coincide = " OR ".join(c for c, v in ((_POR_TERCERO, tercero), (_POR_CATEGORIA, categoria)) if v is not None)
    nodos = catalogo(sesion)
    with sesion.conexion.cursor() as cur:
        cur.execute(_CANDIDATOS.format(coincide=coincide),
                    {"tipo": tipo, "moneda": moneda, "prevision": prevision_id, "tercero": tercero,
                     "categoria": categoria, "desde": desde - dt.timedelta(days=dias),
                     "hasta": hasta + dt.timedelta(days=dias)})
        filas = cur.fetchall()
    lista = []
    for hid, fecha, concepto, total, _moneda, asignado, otras_monedas, tercero_n, cuenta, cat_id in filas:
        if otras_monedas:  # NO_DETERMINABLE (G-R1-C): sin comparacion numerica, no se propone
            continue
        disponible = decimal.Decimal(total) - decimal.Decimal(asignado)
        if disponible <= 0:
            continue
        nodo = nodos.get(cat_id) if cat_id is not None else None
        lista.append({"hecho_id": hid, "fecha_hecho": fecha, "concepto": concepto, "tercero": tercero_n,
                      "categoria": None if nodo is None else ruta_texto(nodo), "cuenta": cuenta,
                      "importe_total": _texto(total), "porcion_disponible": _texto(disponible),
                      "_d": _distancia(fecha, desde, hasta)})
    lista.sort(key=lambda c: (c["_d"], -c["fecha_hecho"].toordinal(), str(c["hecho_id"])))
    return {**salida, "candidatos": [{k: v for k, v in c.items() if k != "_d"} for c in lista]}


# ------------------------------------------------------------------ apoyo del adaptador (SELECT)
def porcion_restante(sesion: SesionMotor, hecho_id: uuid.UUID) -> decimal.Decimal | None:
    """importe_total - todos los vinculos del hecho (G-R1-C). None si no es
    determinable (importe NULL o algun vinculo en otra moneda)."""
    f = sesion.uno(
        "SELECT h.importe_total, "
        "(SELECT COALESCE(sum(pv.importe_asignado), 0) FROM gapto.prevision_hechos pv WHERE pv.hecho_id = h.id), "
        "(SELECT count(*) FROM gapto.prevision_hechos pv JOIN gapto.previsiones q ON q.id = pv.prevision_id "
        " WHERE pv.hecho_id = h.id AND q.moneda <> h.moneda) "
        "FROM gapto.hechos_financieros h WHERE h.id = %s", (hecho_id,))
    if f is None or f[0] is None or f[2]:
        return None
    return decimal.Decimal(f[0]) - decimal.Decimal(f[1])


def tipo_de_prevision(sesion: SesionMotor, prevision_id: uuid.UUID) -> str | None:
    f = sesion.uno("SELECT th.codigo FROM gapto.previsiones p JOIN gapto.tipos_hecho th ON th.id = p.tipo_hecho_id "
                   "WHERE p.id = %s", (prevision_id,))
    return None if f is None else f[0]


def es_prevision_de_cuota(sesion: SesionMotor, prevision_id: uuid.UUID) -> bool:
    """F04-R-HIP S7/S10: la prevision es la de una cuota de financiacion. SELECT
    sin lock: ningun codigo de runtime escribe financiacion_cuotas.prevision_id."""
    f = sesion.uno("SELECT EXISTS (SELECT 1 FROM gapto.financiacion_cuotas WHERE prevision_id = %s)",
                   (prevision_id,))
    return bool(f and f[0])


def tipo_de_hecho(sesion: SesionMotor, hecho_id: uuid.UUID) -> str | None:
    f = sesion.uno("SELECT th.codigo FROM gapto.hechos_financieros h JOIN gapto.tipos_hecho th "
                   "ON th.id = h.tipo_hecho_id WHERE h.id = %s", (hecho_id,))
    return None if f is None else f[0]


def vinculos_del_hecho(sesion: SesionMotor, hecho_id: uuid.UUID) -> dict[uuid.UUID, tuple[uuid.UUID, decimal.Decimal]]:
    """vinculo_id -> (prevision_id, importe_asignado) de todos los vinculos del hecho."""
    with sesion.conexion.cursor() as cur:
        cur.execute("SELECT id, prevision_id, importe_asignado FROM gapto.prevision_hechos WHERE hecho_id = %s",
                    (hecho_id,))
        return {f[0]: (f[1], decimal.Decimal(f[2])) for f in cur.fetchall()}


def estado_persistido(sesion: SesionMotor, prevision_id: uuid.UUID) -> str | None:
    f = sesion.uno("SELECT estado FROM gapto.previsiones WHERE id = %s", (prevision_id,))
    return None if f is None else f[0]
