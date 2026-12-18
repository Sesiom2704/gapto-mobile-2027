# ============================================================
# GAPTO MOBILE 2027
# Fichero: escritor.py
# Ruta: backend/app/saldar/escritor.py
# Descripcion: Saldar · writer y lectura (contrato tanda A §A2; lamina M-COBRO v0.6; HECHOS_MCOBRO v1.0).
#   Un movimiento de ENTRADA por el total en UNA cuenta y fecha, y N REEMBOLSO (OP-14, uno por posicion tocada) que
#   CONSUMEN ese movimiento (DatosTesoreriaReembolso con cuenta_id None: R-A2-08), todo en UNA unidad de trabajo
#   (R-A2-01, R-A2-11: si falla una reduccion, se deshace todo).
#   Orden de locks (R-A2-07/07b, caso B acreditado en el Paso 0, INVENTARIO_LOCKS_A2): no existe raiz compartida por
#   tercero ni por actor; el unico recurso comun es el advisory INVERSIONES del owner, y varios writers bloquean
#   posiciones SIN tomarlo (cerrar/reabrir, OP-21 sin inversion, OP-21P sin importe, OP-03P, OP-03, OP-02, OP-09).
#   Por tanto:
#     - ANTIGUEDAD: STOP del modo (no se expone; rechazo tipado MODO_ANTIGUEDAD_NO_DISPONIBLE);
#     - MANUAL: el orden vigente del cobro unitario, el mismo para todas las posiciones:
#       INVERSIONES -> cuenta (FOR NO KEY UPDATE) -> capacidad (FOR SHARE) -> hechos de origen (UUID) ->
#       posiciones (UUID, una sentencia: integridad_posicion.adquirir_raiz) -> relectura de elegibilidad y saldos ->
#       reparto -> movimiento nuevo -> N OP-14 (cada uno re-adquiere lo ya tenido, sin esperas nuevas).
#   Elegibilidad: UNA funcion (saldar.elegibilidad.evaluar), en la lectura y bajo lock en el writer (R-A2-05b).
#   P-3 en el servidor (R-A2-04): el reparto de la cuenta en la fecha del cobro = titularidad de cada derecho (sin
#   filas de participacion = 100 % propio); nucleo comun con W2/W3 en app.comun.igualdad_reparto (AJ-C33-08).
#   Identidad: uuid5 de la intencion; la huella canonica (reparto.Peticion.huella) y el resultado se sellan en la
#   auditoria del movimiento. Replay = resultado persistido aunque los saldos hayan cambiado; otra huella con la misma
#   intencion = 409.
#   TEXTO_NO_ES_INGRESO (R-A2-10): cada reduccion es COBRO/REEMBOLSO, ninguna causa nueva.
# Version: 0.1.0 (F06 0912L tanda A · A2)
# Version: 0.1.1 (F06 0912L tanda A · A2, primera tests/api dirigida): _yo sin ORDER BY created_at (columna
#   inexistente en actores_financieros, 42703 -> 500 INTERNO en 12 tests de test_375); el actor propio es unico por owner.
#   Replay: la huella sellada lleva orden_cobro (resultado) y se compara sin el (todo replay daba 409). Importes de
#   cobradas con dos decimales (_centimos), tambien en el replay.
# Version: 0.2.0 (S-AUD-1 F2 · B2 · H-01, AJ-C33-07): la fecha se normaliza (reparto.normalizar_fecha, zona del owner)
#   ANTES del replay y la huella se sella y se compara con el tercero de la URL (Peticion.huella(tercero_id)).
# Version: 0.3.0 (S-AUD-1 F2 · B2 · S-B2-01, decision 13p-5): el replay devuelve el RESULTADO PERSISTIDO de la primera
#   ejecucion. El sello de auditoria del movimiento se registra al final de la UdT (tras las N reducciones) con
#   {"intencion": huella, "resultado": importe, seleccionadas, cobradas (importe, saldo_restante, cerrada) y
#   no_alcanzadas en texto}; el replay compara solo la intencion y reconstruye la respuesta desde el resultado sellado
#   (ya no rehace las cobradas con saldo_restante None y cerrada False). La comparacion ya no excluye orden_cobro: el
#   orden es parte del resultado, no de la intencion.
# Version: 0.4.0 (S-AUD-1 F2 · B2 · H-06 / STOP-09, AJ-C33-08): P-3 usa el nucleo comun app.comun.igualdad_reparto
#   (conjunto, reparto_cuenta, coincide), el mismo que W2/W3, en lugar de los simbolos privados de alquileres/cobro.py.
#   Mismo punto de la UdT (tras el reparto, bajo los locks ya tomados), mismo codigo y detalle.
# Version: 0.4.1 (S-AUD-1 F2 · B2 · S-F2-B2-03, decision 13q-4 y respuesta de la orquestacion en 13r): la
#   fecha ya no se convierte a la zona del owner (una fecha con hora o zona es 422 en validar); el writer
#   solo la normaliza a dt.date.
# ============================================================

from __future__ import annotations

import dataclasses
import datetime as dt
import json
import uuid
from dataclasses import dataclass, field
from decimal import Decimal

from app.saldar import elegibilidad as el
from app.saldar import reparto as rp

TEXTO_NO_ES_INGRESO = "No es un ingreso: es dinero que te devuelven."
MOTIVO = "F06-M2 SALDAR"
NS = uuid.UUID("6b1d2c55-63a4-5f3e-9a0b-5a1da7f06a02")

TERCERO_NO_ENCONTRADO = "TERCERO_NO_ENCONTRADO"
MODO_ANTIGUEDAD_NO_DISPONIBLE = "MODO_ANTIGUEDAD_NO_DISPONIBLE"
POSICION_NO_ELEGIBLE = "POSICION_NO_ELEGIBLE"
CUENTA_REPARTO_DISTINTO = "CUENTA_REPARTO_DISTINTO"
FECHA_FUTURA = "FECHA_FUTURA"
IDENTIDAD_REUTILIZADA = "IDENTIDAD_REUTILIZADA_CON_OTRA_INTENCION"


@dataclass(frozen=True)
class Rechazo:
    codigo: str
    detalle: dict = field(default_factory=dict)


@dataclass(frozen=True)
class Asignacion:
    entidad_id: uuid.UUID
    hecho_id: uuid.UUID
    importe: Decimal
    saldo_restante: Decimal | None
    cerrada: bool


@dataclass(frozen=True)
class Resultado:
    intencion_id: uuid.UUID
    movimiento_id: uuid.UUID
    importe: Decimal
    seleccionadas: tuple[uuid.UUID, ...]
    cobradas: tuple[Asignacion, ...]
    no_alcanzadas: tuple[uuid.UUID, ...]
    idempotente: bool = False
    aviso: str = TEXTO_NO_ES_INGRESO


def _centimos(x: Decimal) -> Decimal:
    """Importe de la respuesta con dos decimales (el reparto es en centimos exactos; numeric(…,4) de la base no se
    trunca: si hubiera fraccion de centimo se devuelve tal cual)."""
    q = x.quantize(rp.CENTIMO)
    return q if q == x else x


def identidad(intencion_id: uuid.UUID, parte: str) -> uuid.UUID:
    return uuid.uuid5(NS, f"{intencion_id}|{parte}")


def _actor_de_tercero(sesion, tercero_id: uuid.UUID) -> tuple[bool, uuid.UUID | None]:
    from app.actores import repositorio as repo_actores
    if sesion.uno("SELECT 1 FROM gapto.terceros WHERE id = %s", (tercero_id,)) is None:
        return False, None
    return True, repo_actores.leer_actor_de_tercero(sesion, tercero_id)


# ------------------------------------------------------------------ lectura (misma funcion de elegibilidad)
def leer(sesion, tercero_id: uuid.UUID) -> dict | None:
    visible, actor = _actor_de_tercero(sesion, tercero_id)
    if not visible:
        return None
    cuerpo = el.resumen([] if actor is None else el.evaluar(sesion, actor))
    return {"tercero_id": str(tercero_id), **cuerpo, "aviso": TEXTO_NO_ES_INGRESO}


# ------------------------------------------------------------------ P-3 (R-A2-04)
def _yo(sesion) -> uuid.UUID:
    # Actor propio: unico por owner (uq_actores_financieros__owner_tercero NULLS NOT DISTINCT; RLS fija el owner).
    return sesion.uno("SELECT id FROM gapto.actores_financieros WHERE tercero_id IS NULL")[0]


def _titularidad_derecho(sesion, entidad_id: uuid.UUID, fecha: dt.date, yo: uuid.UUID) -> list:
    from app.comun import igualdad_reparto as ir
    with sesion.conexion.cursor() as cur:
        cur.execute("SELECT actor_id, porcentaje FROM gapto.entidad_participaciones WHERE entidad_id = %s "
                    "AND vigente_desde <= %s AND (vigente_hasta IS NULL OR vigente_hasta >= %s)",
                    (entidad_id, fecha, fecha))
        filas = cur.fetchall()
    return ir.conjunto(filas or [(yo, Decimal("100"))])


def _p3(sesion, cuenta_id: uuid.UUID, fecha: dt.date, entidades: list[uuid.UUID]) -> Rechazo | None:
    from app.comun import igualdad_reparto as ir
    yo = _yo(sesion)
    cuenta = ir.reparto_cuenta(sesion, cuenta_id, fecha)
    distintas = [str(e) for e in entidades if not ir.coincide(cuenta, _titularidad_derecho(sesion, e, fecha, yo))]
    if distintas:
        return Rechazo(CUENTA_REPARTO_DISTINTO, {"posiciones": distintas})
    return None


# ------------------------------------------------------------------ replay (huella sellada en la auditoria)
def _replay(sesion, tercero_id: uuid.UUID, peticion: rp.Peticion,
            movimiento_id: uuid.UUID) -> Resultado | Rechazo | None:
    fila = sesion.uno("SELECT datos_despues::text FROM gapto.auditoria WHERE tabla = 'movimientos_tesoreria' "
                      "AND registro_id = %s AND motivo = %s ORDER BY created_at, id LIMIT 1", (movimiento_id, MOTIVO))
    if fila is None:
        if sesion.uno("SELECT 1 FROM gapto.movimientos_tesoreria WHERE id = %s", (movimiento_id,)) is not None:
            return Rechazo(IDENTIDAD_REUTILIZADA)
        return None
    sello = json.loads(fila[0]) or {}
    # La intencion sellada es solo la huella; el resultado va aparte y no entra en la comparacion.
    if sello.get("intencion") != peticion.huella(tercero_id):
        return Rechazo(IDENTIDAD_REUTILIZADA)
    return _resultado_sellado(sello["resultado"], peticion.intencion_id, movimiento_id)


def _decimal(texto: str | None) -> Decimal | None:
    return None if texto is None else Decimal(texto)


def _sellar_resultado(r: Resultado) -> dict:
    """Resultado de la primera ejecucion en texto exacto (los Decimal, por str: el mismo texto que la respuesta)."""
    return {"importe": str(r.importe), "seleccionadas": [str(p) for p in r.seleccionadas],
            "cobradas": [{"entidad_id": str(a.entidad_id), "hecho_id": str(a.hecho_id), "importe": str(a.importe),
                          "saldo_restante": None if a.saldo_restante is None else str(a.saldo_restante),
                          "cerrada": a.cerrada} for a in r.cobradas],
            "no_alcanzadas": [str(p) for p in r.no_alcanzadas]}


def _resultado_sellado(s: dict, intencion_id: uuid.UUID, movimiento_id: uuid.UUID) -> Resultado:
    """S-B2-01 (13p-5): la respuesta del replay es la persistida en la primera ejecucion."""
    cobradas = tuple(Asignacion(uuid.UUID(c["entidad_id"]), uuid.UUID(c["hecho_id"]), Decimal(c["importe"]),
                                _decimal(c["saldo_restante"]), c["cerrada"])
                     for c in s["cobradas"])
    return Resultado(intencion_id, movimiento_id, Decimal(s["importe"]),
                     tuple(uuid.UUID(p) for p in s["seleccionadas"]), cobradas,
                     tuple(uuid.UUID(p) for p in s["no_alcanzadas"]), idempotente=True)


# ------------------------------------------------------------------ writer
def saldar(sesion, contexto, tercero_id: uuid.UUID, peticion: rp.Peticion, reloj) -> Resultado | Rechazo:
    from app.api.ejecucion_registro import bloquear_cuentas, rechazo_cuenta, tomar_inversiones
    from app.comun.fecha_funcional import es_futura
    from app.core.modelos_posicion import (CausaReduccion, DatosCierre, DatosDeltaPosicion, DatosReembolso,
                                           DatosTesoreriaReembolso)
    from app.core.unidad_adscrita import UnidadDeTrabajoAdscrita
    from app.repositories import auditoria_repository as auditoria
    from app.repositories import tesoreria_repository as repo_tes
    from app.services import integridad_posicion
    from app.services.posiciones_service import PosicionesService

    if peticion.modo == rp.ANTIGUEDAD:                      # R-A2-07b caso B: STOP del modo
        return Rechazo(MODO_ANTIGUEDAD_NO_DISPONIBLE)
    fecha = rp.normalizar_fecha(peticion.fecha)      # AJ-C33-07: fecha civil normalizada (13q-4: sin hora ni zona)
    peticion = dataclasses.replace(peticion, fecha=fecha)
    movimiento_id = identidad(peticion.intencion_id, "movimiento")

    # 1. raiz del owner y cuenta (orden del cobro unitario)
    tomar_inversiones(sesion)
    bloquear_cuentas(sesion, peticion.cuenta_id)
    visible, actor = _actor_de_tercero(sesion, tercero_id)
    if not visible:
        return Rechazo(TERCERO_NO_ENCONTRADO)
    previo = _replay(sesion, tercero_id, peticion, movimiento_id)
    if previo is not None:
        return previo
    if es_futura(sesion, fecha, reloj):
        return Rechazo(FECHA_FUTURA)
    rechazo_cuenta(sesion, peticion.cuenta_id, "INGRESO", fecha)     # capacidad FOR SHARE (ErrorMotor tipado)

    # 2. hechos de origen y posiciones, en UUID y una sola vez; relectura bajo lock
    elegidas = list(peticion.posiciones_elegidas)
    previa = {e.entidad_id: e for e in el.evaluar(sesion, actor, elegidas)} if actor is not None else {}
    if len(previa) != len(elegidas):                         # otro owner (RLS) o inexistente
        return Rechazo(POSICION_NO_ELEGIBLE, {"posiciones": [{"entidad_id": str(p), "motivo": "NO_VISIBLE"}
                                                             for p in elegidas if p not in previa]})
    integridad_posicion.adquirir_raiz(
        sesion, contexto.owner_user_id, posiciones=elegidas,
        hechos=[e.origen_hecho_id for e in previa.values() if e.origen_hecho_id is not None])
    evaluadas = el.evaluar(sesion, actor, elegidas)
    malas = [e for e in evaluadas if not e.elegible]
    if malas:
        return Rechazo(POSICION_NO_ELEGIBLE, {"posiciones": [{"entidad_id": str(e.entidad_id), "motivo": e.motivo}
                                                             for e in sorted(malas, key=lambda e: str(e.entidad_id))]})
    try:
        asignacion = rp.repartir(peticion.importe, evaluadas)
    except rp.DTOInvalido as exc:
        return Rechazo(exc.codigo, exc.detalle)
    p3 = _p3(sesion, peticion.cuenta_id, fecha, [p.entidad_id for p, _ in asignacion])
    if p3 is not None:
        return p3

    # 3. un movimiento de entrada por el total, con la huella sellada
    creado = repo_tes.insertar_movimiento_si_no_existe(
        sesion, movimiento_id=movimiento_id, cuenta_id=peticion.cuenta_id, fecha_movimiento=fecha,
        importe=peticion.importe, clase_movimiento="OPERACION", descripcion="Saldar", confirmado_at=None)
    if creado is None:
        return Rechazo(IDENTIDAD_REUTILIZADA)
    version, snapshot = creado

    # 4. N REEMBOLSO que consumen el movimiento (R-A2-08); cualquier fallo deshace la UdT entera (R-A2-11)
    servicio = PosicionesService(UnidadDeTrabajoAdscrita(sesion))
    cobradas = []
    for p, x in asignacion:
        clave = str(p.entidad_id)
        hecho_id = identidad(peticion.intencion_id, f"{clave}|hecho")
        row_version = sesion.uno("SELECT row_version FROM gapto.entidades WHERE id = %s", (p.entidad_id,))[0]
        cierre = DatosCierre(motivo_cierre="LIQUIDADA", fecha_cierre=fecha) if x == p.saldo else None
        delta = DatosDeltaPosicion(hecho_id=hecho_id, efecto_id=identidad(peticion.intencion_id, f"{clave}|efecto"),
                                   vinculo_id=identidad(peticion.intencion_id, f"{clave}|vinculo"), importe=x,
                                   fecha_hecho=fecha, concepto=None, causa=CausaReduccion.COBRO, cierre=cierre)
        tesoreria = DatosTesoreriaReembolso(
            conciliacion_id=identidad(peticion.intencion_id, f"{clave}|conciliacion"), movimiento_id=movimiento_id,
            cuenta_id=None, movimiento_row_version_esperada=version)
        r = servicio.reembolsar(contexto, entidad_id=p.entidad_id, entidad_row_version_esperada=row_version,
                                datos=DatosReembolso(delta=delta, tesoreria=tesoreria,
                                                     hecho_causal_id=p.origen_hecho_id,
                                                     relacion_id=identidad(peticion.intencion_id, f"{clave}|relacion")))
        version += 1                                          # tocar_movimiento: +1 por consumo
        cobradas.append(Asignacion(p.entidad_id, hecho_id, _centimos(x), r.saldo.importe if r.saldo.conocido else None,
                                   cierre is not None))
    tocadas = {a.entidad_id for a in cobradas}
    resultado = Resultado(peticion.intencion_id, movimiento_id, peticion.importe, peticion.posiciones_elegidas,
                          tuple(cobradas), tuple(p for p in peticion.posiciones_elegidas if p not in tocadas))

    # 5. sello de la intencion y del RESULTADO (S-B2-01): en la misma UdT, despues de las reducciones
    sello = json.loads(snapshot)
    sello["intencion"] = peticion.huella(tercero_id)
    sello["resultado"] = _sellar_resultado(resultado)
    auditoria.registrar(sesion, tabla=repo_tes.TABLA_MOVIMIENTOS, registro_id=movimiento_id,
                        accion=auditoria.ACCION_CREAR, datos_despues_json=json.dumps(sello, ensure_ascii=False),
                        motivo=MOTIVO)
    return resultado
