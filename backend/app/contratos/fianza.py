# ============================================================
# GAPTO MOBILE 2027
# Fichero: fianza.py
# Ruta: backend/app/contratos/fianza.py
# Descripcion: F06 T5 · E5 op 8 minima · fianza real de un contrato (CONTRATO_E5_OP8_MIN v0.2.3; decisiones M-1..M-14):
#   R (recepcion: obligacion frente al acreedor y entrada real), D (deposito parcial unico 0 < D <= R: derecho frente
#   al ORGANISMO y salida real), V (recuperacion del deposito por OP-14, total o parcial) y K (AFECTA_A hecho ->
#   contrato en R y D, en su misma UdT), y la LECTURA de la ficha. API DE INTEGRACION, PENDIENTE DE CONSOLIDACION F10.
#   - Composicion (§5.1): R y D por OP-22 ADSCRITO (hecho GENERACION_DERECHO_OBLIGACION no presupuestable, posicion
#     nominal con apertura 0 e importe inicial, movimiento conciliado, SIN aportaciones, K por ContextoService dentro
#     de OP-22); V por OP-14 `reembolsar` (causa COBRO, causal a D, cierre LIQUIDADA si V = saldo). Sin INGRESO, sin
#     GASTO, sin transferencia, sin compensacion; R no se toca en V.
#   - Identidad (§1.1, §3.1): la posicion lleva el ID NOMINAL (fianza_identidad); hecho_id = intencion_id y el resto
#     de UUID uuid5(intencion_id, "gapto.f06.op8.fianza:<rol>") SIN la operacion en la semilla (la reutilizacion
#     cruzada R/D/V choca). Sello de resultado original (§3.2) con contratos/base.auditar en la misma UdT.
#   - Orden de locks (§4, pasos 0-17): descubrimiento sin lock -> advisory OP22(intencion) -> INVERSIONES -> propiedad
#     FOR SHARE -> cuenta FOR NO KEY UPDATE (+ moneda) -> capacidad FOR SHARE (motivo guardado sin aplicar) -> terceros
#     FOR SHARE sin validar -> contrato FOR NO KEY UPDATE -> revalidacion de la propiedad -> relectura de R y D ->
#     adquirir_raiz -> replay -> admision -> actor -> OP-22/OP-14 -> sello -> COMMIT de la UdT.
#   - Prioridades de §6.2 tras DTO, locks y replay; estado del par (§1.3) antes que cualquier guarda de existencia.
#   - Nada aqui toca motor, core, migrations, GRANT/RLS ni helpers F05: solo se llaman.
# Version: 0.1.0 (F06 T5 E5 op 8 minima, parte B, B2)
# Version: 0.2.0 (F06 0912L tanda A · A4 · I2, DEF-01; ENMIENDA_CONTRATO_OP8_ITERACION2 v0.4 §2, I2-D1): en la ficha (GET),
#   acciones.registrar exige ademas fecha_inicio no nula y <= hoy_dominio (el mismo hoy_owner del POST); si no, el motivo es
#   FECHA_FUERA_DE_CONTRATO, el mismo codigo del POST. Prevalecen los motivos previos (FIANZA_YA_EXISTE, origen, admision y
#   titularidad, en el orden del POST). El POST, depositar y recuperar no cambian.
# ============================================================

from __future__ import annotations

import datetime as dt
import json
import uuid
from dataclasses import dataclass
from decimal import Decimal
from typing import Any

from app.actores import servicio as serv_act
from app.api.ejecucion_registro import bloquear_cuentas, tomar_inversiones
from app.api.traductor_gasto_pagado import participacion_self_100
from app.comun.elegibilidad_cuentas import MONEDA, MONEDA_REGISTRO, SIN_CAPACIDAD, motivo_cuenta
from app.comun.fecha_funcional import Reloj, es_futura, hoy_owner, reloj_sistema
from app.contratos import base
from app.contratos import errores as e
from app.contratos import fianza_identidad as fi
from app.contratos import repositorio as repo_con
from app.core.modelos import DatosCreacionHecho
from app.core.modelos_compuesto import DatosContextoHecho, DatosEntidadHecho, DatosHechoCompuesto, DatosPagoCompuesto
from app.core.modelos_posicion import (
    JUSTIFICACION_DECISION,
    CausaReduccion,
    DatosAltaPosicion,
    DatosCierre,
    DatosDeltaPosicion,
    DatosReembolso,
    DatosTesoreriaReembolso,
)
from app.core.modelos_tesoreria import DatosConciliacion, DatosMovimiento
from app.core.unidad_adscrita import UnidadDeTrabajoAdscrita
from app.core.unidad_trabajo import SesionMotor
from app.patrimonio.gasto_propiedad import bloquear_propiedad_compartida
from app.propiedades import repositorio as repo_prop
from app.repositories import compuesto_repository as repo_comp
from app.services.compuesto_service import HechosCompuestosService
from app.services.integridad_posicion import adquirir_raiz
from app.services.posiciones_service import PosicionesService
from app.services.previsiones_service import impacto_correccion_ancla

EUR = MONEDA_REGISTRO
CERO = Decimal("0")
CIEN = Decimal("100")
MAX_ENTERO = Decimal("1E14")
PREFIJO = "gapto.f06.op8.fianza:"
MOTIVO_ACTOR = "F06 T5 op 8: alta del actor financiero de una parte de la fianza"
MOTIVO_SELLO = {fi.OP_R: "F06 T5 op 8 FIANZA_R", fi.OP_D: "F06 T5 op 8 FIANZA_D", fi.OP_V: "F06 T5 op 8 FIANZA_V"}
#: Claves de capacidad SOLO como permisos (M-3): nunca clasifican el hecho.
PERMISO = {fi.OP_R: "INGRESO", fi.OP_D: "GASTO", fi.OP_V: "INGRESO"}
NATURALEZAS_ACREEDOR = frozenset({"PERSONA", "EMPRESA"})
NATURALEZAS_ORGANISMO = frozenset({"ORGANISMO"})
REPLAY_INCOMPLETO = "REPLAY_INCOMPLETO"
EXCLUSIVA, CAMBIADA, NO_ACREDITADA = "EXCLUSIVA", "CAMBIADA", "NO_ACREDITADA"


@dataclass(frozen=True)
class Rechazo:
    codigo: str
    detalle: dict[str, Any] | None = None


@dataclass(frozen=True)
class Ids:
    hecho: uuid.UUID
    efecto: uuid.UUID
    vinculo: uuid.UUID
    movimiento: uuid.UUID
    conciliacion: uuid.UUID
    k: uuid.UUID
    relacion: uuid.UUID


def ids(intencion_id: uuid.UUID) -> Ids:
    """Convencion uuid5 sobre intencion_id SIN la operacion (§3.1)."""
    f = lambda rol: uuid.uuid5(intencion_id, PREFIJO + rol)  # noqa: E731
    return Ids(hecho=intencion_id, efecto=f("efecto"), vinculo=f("vinculo"), movimiento=f("movimiento"),
               conciliacion=f("conciliacion"), k=f("k"), relacion=f("relacion"))


# ------------------------------------------------------------------ validaciones puras
def motivo_importe(x: Decimal) -> str | None:
    """None si el importe es valido: finito, > 0, <= 14 enteros y <= 4 decimales (numeric(18,4)); nunca redondea."""
    if not x.is_finite():
        return e.IMPORTE_NO_FINITO
    if x <= 0:
        return e.IMPORTE_NO_POSITIVO
    if x != x.quantize(Decimal("0.0001")) or x >= MAX_ENTERO:
        return e.IMPORTE_ESCALA
    return None


def _texto_importe(x: Decimal) -> str:
    return fi.canon(x) if motivo_importe(x) is None else str(x)


def peticion_canonica(op: str, contrato_id: uuid.UUID, pet: Any) -> dict[str, Any]:
    """Contenido sellado `peticion` (§3.2): lista cerrada de claves, valores en texto."""
    p = {"contrato_id": str(contrato_id), "fecha": pet.fecha.isoformat(), "importe": _texto_importe(pet.importe),
         "moneda": EUR, "cuenta_id": str(pet.cuenta_id)}
    if op == fi.OP_R:
        p["contraparte_tercero_id"] = str(pet.acreedor_tercero_id)
    elif op == fi.OP_D:
        p["contraparte_tercero_id"] = str(pet.organismo_tercero_id)
    return p


# ------------------------------------------------------------------ titularidad: cobertura completa (§2.5)
def titularidad(sesion: SesionMotor, propiedad_id: uuid.UUID, desde: dt.date, hasta: dt.date, yo: uuid.UUID,
                *, en_alta: bool) -> str | None:
    """None si [desde, hasta] esta cubierto ENTERO, sin huecos, por versiones de una sola participacion del self al
    100 % (vigencia inclusiva de VS-01). Si no, el primer problema en el tiempo: PROPIEDAD_NO_EXCLUSIVA (solo en R y
    en la propia fecha de R), TITULARIDAD_CAMBIADA o CONTINUIDAD_NO_ACREDITADA."""
    with sesion.conexion.cursor() as cur:
        cur.execute("SELECT actor_id, porcentaje, vigente_desde, vigente_hasta FROM gapto.entidad_participaciones "
                    "WHERE entidad_id = %s AND vigente_desde <= %s AND (vigente_hasta IS NULL OR vigente_hasta >= %s)",
                    (propiedad_id, hasta, desde))
        filas = cur.fetchall()
    puntos = {desde}
    for _, _, d0, d1 in filas:
        if desde < d0 <= hasta:
            puntos.add(d0)
        if d1 is not None and desde <= d1 < hasta:
            puntos.add(d1 + dt.timedelta(days=1))
    for p in sorted(puntos):
        activos = [(a, pct) for a, pct, d0, d1 in filas if d0 <= p and (d1 is None or d1 >= p)]
        if not activos:
            return e.CONTINUIDAD_NO_ACREDITADA
        if not (len(activos) == 1 and activos[0][0] == yo and Decimal(activos[0][1]) == CIEN):
            return e.PROPIEDAD_NO_EXCLUSIVA if (en_alta and p == desde) else e.TITULARIDAD_CAMBIADA
    return None


def _alcance(motivo: str | None) -> str:
    if motivo is None:
        return EXCLUSIVA
    return NO_ACREDITADA if motivo == e.CONTINUIDAD_NO_ACREDITADA else CAMBIADA


# ------------------------------------------------------------------ cuenta (§2.4)
def _rechazo_cuenta(sesion: SesionMotor, cuenta_id: uuid.UUID, op: str, fecha: dt.date, motivo_f05: str | None,
                    moneda: str | None, yo: uuid.UUID) -> Rechazo | None:
    nombre = sesion.uno("SELECT nombre FROM gapto.cuentas WHERE id = %s", (cuenta_id,))
    nombre = None if nombre is None else nombre[0]
    if motivo_f05 == SIN_CAPACIDAD:
        return Rechazo(e.CUENTA_SIN_CAPACIDAD, {"cuenta_id": str(cuenta_id), "cuenta": nombre,
                                                 "permiso": PERMISO[op]})
    if motivo_f05 is not None:
        return Rechazo(e.CUENTA_NO_ADMITIDA, {"motivo": motivo_f05, "cuenta_id": str(cuenta_id)})
    if moneda != EUR:  # defensa en profundidad bajo el lock de la cuenta (§2.3): nunca se convierte
        return Rechazo(e.CUENTA_NO_ADMITIDA, {"motivo": MONEDA, "cuenta_id": str(cuenta_id)})
    vigentes = sesion.uno("SELECT count(*) FROM gapto.cuenta_participaciones WHERE cuenta_id = %s AND "
                          "vigente_desde <= %s AND (vigente_hasta IS NULL OR vigente_hasta >= %s)",
                          (cuenta_id, fecha, fecha))[0]
    if vigentes == 0:
        return Rechazo(e.CUENTA_SIN_REPARTO_ACREDITADO, {"cuenta_id": str(cuenta_id), "cuenta": nombre})
    if not participacion_self_100(sesion, cuenta_id, yo, fecha):
        return Rechazo(e.CUENTA_NO_EXCLUSIVA, {"cuenta_id": str(cuenta_id), "cuenta": nombre})
    return None


# ------------------------------------------------------------------ relectura (paso 9) y raices (paso 11)
def _presencia(sesion: SesionMotor, entidades: list[uuid.UUID]) -> dict[uuid.UUID, dict[str, Any]]:
    """Presencia, subtipo y hecho de origen de R y D en UNA sentencia, bajo INVERSIONES + contrato."""
    with sesion.conexion.cursor() as cur:
        cur.execute(
            "SELECT e.id, e.tipo_entidad, p.tipo, (SELECT v.hecho_id FROM gapto.hecho_entidades v "
            "  JOIN gapto.hechos_financieros h ON h.id = v.hecho_id JOIN gapto.tipos_hecho t ON t.id = h.tipo_hecho_id "
            "  WHERE v.entidad_id = e.id AND v.efecto_id IS NOT NULL AND t.codigo = %s ORDER BY h.fecha_hecho, h.id "
            "  LIMIT 1) FROM gapto.entidades e LEFT JOIN gapto.derechos_obligaciones_financieras p "
            "ON p.entidad_id = e.id WHERE e.id = ANY(%s)", (fi.TIPO_HECHO_GENERACION, entidades))
        return {f[0]: {"tipo_entidad": f[1], "tipo": f[2], "origen": f[3]} for f in cur.fetchall()}


def _tomar_raices(sesion: SesionMotor, owner: uuid.UUID, presentes: dict[uuid.UUID, dict[str, Any]]) -> None:
    """adquirir_raiz de las nominales presentes y coherentes; nunca con un ID nulo."""
    hechos = [v["origen"] for v in presentes.values() if v["origen"] is not None]
    posiciones = [k for k, v in presentes.items() if v["tipo"] is not None]
    if hechos or posiciones:
        adquirir_raiz(sesion, owner, hechos=hechos, posiciones=posiciones, advisory=True)


# ------------------------------------------------------------------ replay (§3.3, §3.4)
def _intencion_sellada(despues: str | None) -> dict[str, Any]:
    try:
        return (json.loads(despues or "null") or {}).get("intencion") or {}
    except (TypeError, ValueError):
        return {}


def _filas_coinciden(sesion: SesionMotor, op: str, owner: uuid.UUID, contrato_id: uuid.UUID, iid: uuid.UUID,
                     pet: dict[str, Any], res: dict[str, Any]) -> bool:
    """Comparador de §3.4: el conjunto EXACTO de filas de la intencion frente a la peticion y el resultado sellados."""
    u = lambda v: None if v is None else uuid.UUID(str(v))  # noqa: E731
    x = Decimal(pet["importe"])
    fecha = dt.date.fromisoformat(pet["fecha"])
    cuenta = u(pet["cuenta_id"])
    hecho = sesion.uno("SELECT t.codigo, h.fecha_hecho, h.moneda, h.importe_total, h.presupuestable "
                       "FROM gapto.hechos_financieros h JOIN gapto.tipos_hecho t ON t.id = h.tipo_hecho_id "
                       "WHERE h.id = %s", (iid,))
    if hecho is None:
        return False
    with sesion.conexion.cursor() as cur:
        cur.execute("SELECT id, tipo_efecto, importe_delta FROM gapto.hecho_efectos WHERE hecho_id = %s", (iid,))
        efectos = cur.fetchall()
        cur.execute("SELECT id, entidad_id, tipo_relacion, efecto_id, principal FROM gapto.hecho_entidades "
                    "WHERE hecho_id = %s", (iid,))
        vinculos = cur.fetchall()
        cur.execute("SELECT hm.id, m.id, m.cuenta_id, m.importe, m.fecha_movimiento, hm.importe_asignado "
                    "FROM gapto.hecho_movimientos_tesoreria hm JOIN gapto.movimientos_tesoreria m "
                    "ON m.id = hm.movimiento_tesoreria_id WHERE hm.hecho_id = %s", (iid,))
        conc = cur.fetchall()
        cur.execute("SELECT id, hecho_destino_id, tipo_relacion FROM gapto.hecho_relaciones WHERE hecho_origen_id = %s",
                    (iid,))
        relaciones = cur.fetchall()
    otros = sesion.uno("SELECT (SELECT count(*) FROM gapto.hecho_aportaciones_pago WHERE hecho_id = %s) + "
                       "(SELECT count(*) FROM gapto.hecho_terceros WHERE hecho_id = %s) + "
                       "(SELECT count(*) FROM gapto.hecho_participantes WHERE hecho_id = %s)", (iid, iid, iid))[0]
    if otros:
        return False
    signo_mov = -1 if op == fi.OP_D else 1
    if conc != [] and len(conc) == 1:
        c = conc[0]
        ok_conc = (c[0] == u(res.get("conciliacion_id")) and c[1] == u(res.get("movimiento_id")) and c[2] == cuenta
                   and c[3] == signo_mov * x and c[4] == fecha and c[5] == signo_mov * x)
    else:
        ok_conc = False
    if not ok_conc or hecho[1] != fecha or hecho[2] != EUR:
        return False
    if op in (fi.OP_R, fi.OP_D):
        rol = fi.R if op == fi.OP_R else fi.D
        nominal = fi.id_nominal(owner, contrato_id, rol)
        tipo_efecto = "DEUDA" if op == fi.OP_R else fi.DERECHO
        if not (hecho[0] == fi.TIPO_HECHO_GENERACION and hecho[3] == x and hecho[4] is False):
            return False
        if efectos != [(u(res.get("efecto_id")), tipo_efecto, x)] or relaciones:
            return False
        esperados = {(u(res.get("vinculo_causal_id")), nominal, "GENERADO_POR", u(res.get("efecto_id"))),
                     (u(res.get("k_id")), contrato_id, "AFECTA_A", None)}
        if {(v[0], v[1], v[2], v[3]) for v in vinculos} != esperados or len(vinculos) != 2:
            return False
        if any(v[2] == "AFECTA_A" and v[4] is not False for v in vinculos):
            return False
        pos = sesion.uno("SELECT p.tipo, p.saldo_apertura, p.fecha_inicio_seguimiento, p.moneda, a.tercero_id "
                         "FROM gapto.derechos_obligaciones_financieras p LEFT JOIN gapto.actores_financieros a "
                         "ON a.id = p.contraparte_actor_id WHERE p.entidad_id = %s", (nominal,))
        tipo_pos = fi.OBLIGACION if op == fi.OP_R else fi.DERECHO
        return pos is not None and pos[0] == tipo_pos and pos[1] == CERO and pos[2] == fecha and pos[3] == EUR \
            and pos[4] == u(pet.get("contraparte_tercero_id"))
    # V
    d_nominal = fi.id_nominal(owner, contrato_id, fi.D)
    origen_d = _presencia(sesion, [d_nominal]).get(d_nominal, {}).get("origen")
    if hecho[0] != fi.TIPO_HECHO_REEMBOLSO or origen_d is None:
        return False
    if efectos != [(u(res.get("efecto_id")), fi.DERECHO, -x)]:
        return False
    if len(vinculos) != 1 or (vinculos[0][1], vinculos[0][2], vinculos[0][3]) != (d_nominal, "GENERADO_POR",
                                                                                  u(res.get("efecto_id"))):
        return False
    if relaciones != [(u(res.get("vinculo_causal_id")), origen_d, "REEMBOLSO_DE")]:
        return False
    if res.get("cierre"):
        cierre = sesion.uno("SELECT estado, motivo_cierre, fecha_cierre FROM gapto.derechos_obligaciones_financieras "
                            "WHERE entidad_id = %s", (d_nominal,))
        return cierre == ("CERRADA", "LIQUIDADA", fecha) and res.get("fecha_cierre") == pet["fecha"]
    return res.get("fecha_cierre") is None


def replay(sesion: SesionMotor, op: str, owner: uuid.UUID, contrato_id: uuid.UUID, iid: uuid.UUID,
           pet: dict[str, Any]) -> Rechazo | dict[str, Any] | None:
    """None = intencion nueva; dict = resultado ORIGINAL del sello (replay exacto); Rechazo en otro caso."""
    auditadas = repo_prop.auditorias_de_intencion(sesion, iid)
    sellos = [a for a in auditadas
              if a["tabla"] == "entidades" and _intencion_sellada(a["despues"]).get("operacion") in fi.OPERACIONES]
    hecho = sesion.uno("SELECT 1 FROM gapto.hechos_financieros WHERE id = %s", (iid,)) is not None
    if not sellos:
        if not hecho and not auditadas:
            return None
        if hecho:
            nominales = [fi.id_nominal(owner, contrato_id, r) for r in (fi.R, fi.D)]
            de_fianza = sesion.uno("SELECT EXISTS (SELECT 1 FROM gapto.hecho_entidades WHERE hecho_id = %s "
                                   "AND entidad_id = ANY(%s))", (iid, nominales))[0]
            if de_fianza:
                return Rechazo(e.FIANZA_INCONSISTENTE, {"motivo": REPLAY_INCOMPLETO})
        return Rechazo(e.IDENTIDAD_REUTILIZADA)
    if len(sellos) > 1:
        return Rechazo(e.FIANZA_INCONSISTENTE, {"motivo": fi.SELLO_DUPLICADO})
    sellada = _intencion_sellada(sellos[0]["despues"])
    contenido = sellada.get("contenido") or {}
    rol = fi.R if op == fi.OP_R else fi.D
    if (sellada.get("operacion") != op or contenido.get("peticion") != pet
            or sellos[0]["registro_id"] != fi.id_nominal(owner, contrato_id, rol)):
        return Rechazo(e.IDENTIDAD_REUTILIZADA)
    resultado = contenido.get("resultado") or {}
    if not hecho or not _filas_coinciden(sesion, op, owner, contrato_id, iid, pet, resultado):
        return Rechazo(e.FIANZA_INCONSISTENTE, {"motivo": REPLAY_INCOMPLETO})
    return resultado


# ------------------------------------------------------------------ composicion (§5.1)
def componer_alta(op: str, i: Ids, *, contrato_id: uuid.UUID, nombre_contrato: str, entidad_id: uuid.UUID,
                  actor_id: uuid.UUID, cuenta_id: uuid.UUID, fecha: dt.date, x: Decimal) -> DatosHechoCompuesto:
    es_r = op == fi.OP_R
    concepto = (f"Fianza · {nombre_contrato}" if es_r else f"Depósito de fianza · {nombre_contrato}")[:200]
    signo = 1 if es_r else -1
    hecho = DatosCreacionHecho(hecho_id=i.hecho, fecha_hecho=fecha, moneda=EUR, presupuestable=False,
                               estado_localizacion="NO_APLICA", tipo_hecho_codigo=fi.TIPO_HECHO_GENERACION,
                               concepto=concepto, importe_total=x, notas=None)
    posicion = DatosAltaPosicion(
        entidad_id=entidad_id, nombre=concepto, tipo=fi.OBLIGACION if es_r else fi.DERECHO, contraparte_actor_id=actor_id,
        moneda=EUR, justificacion=JUSTIFICACION_DECISION, fecha_inicio_seguimiento=fecha, saldo_apertura=CERO,
        hecho_id=i.hecho, fecha_hecho=fecha, concepto=concepto, efecto_id=i.efecto, vinculo_id=i.vinculo,
        importe_inicial=x)
    movimiento = DatosMovimiento(movimiento_id=i.movimiento, cuenta_id=cuenta_id, fecha_movimiento=fecha,
                                 importe=signo * x, clase_movimiento="OPERACION", descripcion=concepto)
    pago = DatosPagoCompuesto(movimiento=movimiento, conciliacion=DatosConciliacion(
        conciliacion_id=i.conciliacion, hecho_id=i.hecho, movimiento_tesoreria_id=i.movimiento,
        importe_asignado=signo * x))
    k = DatosEntidadHecho(registro_id=i.k, entidad_id=contrato_id, tipo_relacion="AFECTA_A", principal=False,
                          efecto_id=None)
    # M-4: sin aportaciones (ni en R ni en D). M-5: K en R y en D.
    return DatosHechoCompuesto(hecho=hecho, posiciones=[posicion], pagos=[pago], aportaciones=[],
                               contexto=DatosContextoHecho(entidades=[k]))


def _snapshot_posicion(sesion: SesionMotor, entidad_id: uuid.UUID) -> str:
    return sesion.uno("SELECT row_to_json(p)::text FROM gapto.derechos_obligaciones_financieras p "
                      "WHERE p.entidad_id = %s", (entidad_id,))[0]


def _sellar(sesion: SesionMotor, op: str, entidad_id: uuid.UUID, iid: uuid.UUID, pet: dict[str, Any],
            resultado: dict[str, Any]) -> None:
    """Sello de §3.2: tabla entidades, registro = nominal, request_id = intencion (GUC de la UdT)."""
    base.auditar(sesion, entidad_id, operacion=op, motivo=MOTIVO_SELLO[op], antes=None,
                 despues=_snapshot_posicion(sesion, entidad_id),
                 contenido={"peticion": pet, "resultado": resultado}, crear=op != fi.OP_V)


# ------------------------------------------------------------------ estado actual (separado del resultado)
def _estado_nominal(n: fi.EstadoNominal) -> dict[str, Any]:
    sana = n.estado in (fi.ACTIVA, fi.LIQUIDADA)
    return {"estado": n.estado, "motivo": n.motivo, "entidad_id": str(n.entidad_id), "row_version": n.row_version,
            "importe": None if not sana or n.importe is None else fi.canon(n.importe),
            "saldo": None if not sana or n.saldo is None else fi.canon(n.saldo)}


def estado_actual(agr: fi.Agregado, contrato: dict[str, Any] | None) -> dict[str, Any]:
    return {"par": agr.par, "motivo": agr.motivo, "fianza": _estado_nominal(agr.r), "deposito": _estado_nominal(agr.d),
            "contrato_row_version": None if contrato is None else contrato["row_version"]}


def _respuesta(op: str, contrato_id: uuid.UUID, entidad_id: uuid.UUID, iid: uuid.UUID, resultado: dict[str, Any],
               idempotente: bool, agr: fi.Agregado, contrato: dict[str, Any] | None) -> dict[str, Any]:
    return {"operacion": op, "contrato_id": str(contrato_id), "entidad_id": str(entidad_id), "intencion_id": str(iid),
            "idempotente": idempotente, "resultado": resultado, "estado_actual": estado_actual(agr, contrato)}


# ------------------------------------------------------------------ escritura (R, D, V)
def _contrato_admite(c: dict[str, Any]) -> bool:
    return c["estado_documental"] == "FORMALIZADO" and c["fecha_fin_real"] is None and bool(c["enabled"])


def ejecutar(sesion: SesionMotor, op: str, contrato_id: uuid.UUID, peticion: Any,
             reloj: Reloj = reloj_sistema) -> Rechazo | dict[str, Any]:
    """Pasos 0-16 de §4 dentro de la UdT del llamante (el paso 17, COMMIT, es de la UdT)."""
    iid = peticion.intencion_id
    i = ids(iid)
    owner = fi.owner_actual(sesion)
    id_r, id_d = fi.id_nominal(owner, contrato_id, fi.R), fi.id_nominal(owner, contrato_id, fi.D)
    pet = peticion_canonica(op, contrato_id, peticion)
    tercero_id = (peticion.acreedor_tercero_id if op == fi.OP_R else
                  peticion.organismo_tercero_id if op == fi.OP_D else None)

    # 0 · descubrimiento preliminar sin lock
    previo = repo_con.contrato(sesion, contrato_id)
    if previo is None:
        return Rechazo(e.CONTRATO_NO_ENCONTRADO)
    propiedad_id = previo["propiedad_id"]
    # 1 · advisory OP22 por intencion  ·  2 · INVERSIONES  ·  3 · propiedad FOR SHARE
    repo_comp.tomar_advisory_raiz(sesion, iid)
    tomar_inversiones(sesion)
    bloquear_propiedad_compartida(sesion, propiedad_id)
    # 4 · cuenta FOR NO KEY UPDATE (+ moneda)  ·  5 · capacidad FOR SHARE: motivo guardado SIN aplicar
    bloquear_cuentas(sesion, peticion.cuenta_id)
    fila_moneda = sesion.uno("SELECT moneda FROM gapto.cuentas WHERE id = %s", (peticion.cuenta_id,))
    moneda_cuenta = None if fila_moneda is None else fila_moneda[0]
    motivo_f05 = motivo_cuenta(sesion, peticion.cuenta_id, PERMISO[op], peticion.fecha, bloquear=True)
    # 6 · terceros FOR SHARE, sin validar (la admision va despues del replay, §2.6)
    terceros = base.bloquear_terceros(sesion, existentes=[tercero_id], nuevos=[]) if tercero_id else {}
    # 7 · contrato FOR NO KEY UPDATE  ·  8 · revalidacion de la propiedad bajo el lock
    contrato = repo_con.contrato(sesion, contrato_id, bloquear=True)
    if contrato is None:
        return Rechazo(e.CONTRATO_NO_ENCONTRADO)
    if contrato["propiedad_id"] != propiedad_id:  # pragma: no cover - inmutable en la app (§2.2)
        raise RuntimeError("op 8: la propiedad del contrato cambio bajo el lock")
    # 9 · relectura completa de R y D (el descubrimiento previo no se reutiliza)  ·  10/11 · raices
    presentes = _presencia(sesion, [id_r, id_d])
    _tomar_raices(sesion, owner, presentes)
    # 12 · replay ANTES de cualquier guarda de elegibilidad
    previo_replay = replay(sesion, op, owner, contrato_id, iid, pet)
    if isinstance(previo_replay, Rechazo):
        return previo_replay
    entidad_objetivo = id_r if op == fi.OP_R else id_d
    if previo_replay is not None:
        agr = fi.agregado(sesion, contrato_id, owner)
        return _respuesta(op, contrato_id, entidad_objetivo, iid, previo_replay, True, agr, contrato)
    # 13 · admision (solo intenciones nuevas)
    agr = fi.agregado(sesion, contrato_id, owner)
    yo = repo_prop.actor_self(sesion)
    admitido = _admitir(sesion, op, contrato_id, contrato, agr, peticion, terceros.get(tercero_id) if tercero_id else None,
                        tercero_id, motivo_f05, moneda_cuenta, yo, reloj)
    if isinstance(admitido, Rechazo):
        return admitido
    x = peticion.importe.quantize(Decimal("0.0001"))
    # 14 · actor  ·  15 · OP-22 adscrita / OP-14  ·  16 · sello
    if op in (fi.OP_R, fi.OP_D):
        actor = serv_act.actor_de_tercero(sesion, tercero_id, MOTIVO_ACTOR)
        datos = componer_alta(op, i, contrato_id=contrato_id, nombre_contrato=contrato["nombre"],
                              entidad_id=entidad_objetivo, actor_id=actor, cuenta_id=peticion.cuenta_id,
                              fecha=peticion.fecha, x=x)
        HechosCompuestosService(UnidadDeTrabajoAdscrita(sesion), impacto_ancla=impacto_correccion_ancla
                                ).registrar_hecho_compuesto(sesion.contexto, datos)
        saldo_r = x if op == fi.OP_R else agr.r.saldo
        resultado = {"hecho_id": str(i.hecho), "efecto_id": str(i.efecto), "vinculo_causal_id": str(i.vinculo),
                     "movimiento_id": str(i.movimiento), "conciliacion_id": str(i.conciliacion), "k_id": str(i.k),
                     "importe": fi.canon(x), "saldo_r": fi.canon(saldo_r),
                     "saldo_d": None if op == fi.OP_R else fi.canon(x),
                     "estado_d": fi.AUSENTE if op == fi.OP_R else fi.ACTIVA, "cierre": None, "fecha_cierre": None}
    else:
        saldo = admitido["saldo"]
        cierre = x == saldo
        concepto = f"Recuperación del depósito · {contrato['nombre']}"[:200]
        delta = DatosDeltaPosicion(
            hecho_id=i.hecho, efecto_id=i.efecto, vinculo_id=i.vinculo, importe=x, fecha_hecho=peticion.fecha,
            concepto=concepto, causa=CausaReduccion.COBRO,
            cierre=DatosCierre(motivo_cierre="LIQUIDADA", fecha_cierre=peticion.fecha) if cierre else None)
        tesoreria = DatosTesoreriaReembolso(conciliacion_id=i.conciliacion, movimiento_id=i.movimiento,
                                            cuenta_id=peticion.cuenta_id, fecha_movimiento=peticion.fecha,
                                            descripcion=concepto)
        PosicionesService(UnidadDeTrabajoAdscrita(sesion)).reembolsar(
            sesion.contexto, entidad_id=id_d, entidad_row_version_esperada=agr.d.row_version,
            datos=DatosReembolso(delta=delta, tesoreria=tesoreria, hecho_causal_id=agr.d.hecho_origen,
                                 relacion_id=i.relacion))
        resultado = {"hecho_id": str(i.hecho), "efecto_id": str(i.efecto), "vinculo_causal_id": str(i.relacion),
                     "movimiento_id": str(i.movimiento), "conciliacion_id": str(i.conciliacion), "k_id": None,
                     "importe": fi.canon(x), "saldo_r": fi.canon(agr.r.saldo), "saldo_d": fi.canon(saldo - x),
                     "estado_d": fi.LIQUIDADA if cierre else fi.ACTIVA, "cierre": cierre,
                     "fecha_cierre": peticion.fecha.isoformat() if cierre else None}
    _sellar(sesion, op, entidad_objetivo, iid, pet, resultado)
    despues = fi.agregado(sesion, contrato_id, owner)
    return _respuesta(op, contrato_id, entidad_objetivo, iid, resultado, False, despues,
                      repo_con.contrato(sesion, contrato_id))


def _admitir(sesion: SesionMotor, op: str, contrato_id: uuid.UUID, c: dict[str, Any], agr: fi.Agregado, pet: Any,
             tercero: dict[str, Any] | None, tercero_id: uuid.UUID | None, motivo_f05: str | None,
             moneda_cuenta: str | None, yo: uuid.UUID, reloj: Reloj) -> Rechazo | dict[str, Any]:
    """Prioridades de §6.2 (1 ya resuelto). Devuelve {"saldo": ...} en V, {} en R/D, o el Rechazo."""
    hoy = hoy_owner(sesion, reloj)
    # 2 · par INCONSISTENTE (antes que cualquier guarda de existencia)
    if agr.par == fi.PAR_INCONSISTENTE:
        return Rechazo(e.FIANZA_INCONSISTENTE, {"motivo": agr.motivo})
    if op == fi.OP_R:
        proc = fi.procedencia(sesion, contrato_id)                                       # 3
        if proc != fi.NUEVO:
            return Rechazo(e.CONTRATO_ORIGEN_NO_ADMITIDO, {"motivo": proc})
        if not _contrato_admite(c):                                                      # 4
            return Rechazo(e.CONTRATO_NO_ADMITE_FIANZA)
        if agr.par != fi.PAR_AUSENCIA:                                                   # 5
            return Rechazo(e.FIANZA_YA_EXISTE)
        if pet.contrato_row_version != c["row_version"]:                                # 6
            return Rechazo(e.VERSION_DESFASADA)
        desde = pet.fecha
    elif op == fi.OP_D:
        if not _contrato_admite(c):                                                      # 3
            return Rechazo(e.CONTRATO_NO_ADMITE_FIANZA)
        if agr.par == fi.PAR_AUSENCIA:                                                   # 4
            return Rechazo(e.FIANZA_INEXISTENTE)
        if agr.par == fi.PAR_DEPOSITO_VIVO:                                              # 5
            return Rechazo(e.DEPOSITO_YA_EXISTE)
        if agr.par == fi.PAR_TERMINADA:
            return Rechazo(e.DEPOSITO_LIQUIDADO)
        if pet.contrato_row_version != c["row_version"]:                                # 6
            return Rechazo(e.VERSION_DESFASADA)
        desde = agr.r.fecha
    else:
        if agr.par == fi.PAR_AUSENCIA:                                                   # 3
            return Rechazo(e.FIANZA_INEXISTENTE)
        if agr.par == fi.PAR_SIN_DEPOSITO:                                               # 4
            return Rechazo(e.DEPOSITO_INEXISTENTE)
        if agr.par == fi.PAR_TERMINADA:                                                  # 5
            return Rechazo(e.DEPOSITO_LIQUIDADO)
        if pet.deposito_row_version != agr.d.row_version:                               # 6
            return Rechazo(e.VERSION_DESFASADA)
        desde = agr.r.fecha
    # 7 · titularidad: I = [fecha(R), max(fecha de la operacion, hoy)] cubierto entero
    if yo is None:
        return Rechazo(e.CONTINUIDAD_NO_ACREDITADA)
    motivo_tit = titularidad(sesion, c["propiedad_id"], desde, max(pet.fecha, hoy, desde), yo, en_alta=op == fi.OP_R)
    if motivo_tit is not None:
        return Rechazo(motivo_tit)
    # 8 · contraparte (R y D): ausente/ajeno/deshabilitado -> TERCERO_NO_DISPONIBLE; naturaleza real, sin reclasificar
    if op in (fi.OP_R, fi.OP_D):
        if tercero is None or not tercero["enabled"]:
            return Rechazo(e.TERCERO_NO_DISPONIBLE, {"tercero_id": str(tercero_id)})
        if op == fi.OP_R and tercero["naturaleza"] not in NATURALEZAS_ACREEDOR:
            return Rechazo(e.CONTRAPARTE_NO_VALIDA, {"motivo": e.NATURALEZA_ACREEDOR, "tercero_id": str(tercero_id)})
        if op == fi.OP_D:
            if tercero["naturaleza"] not in NATURALEZAS_ORGANISMO:
                return Rechazo(e.CONTRAPARTE_NO_VALIDA, {"motivo": e.NATURALEZA_ORGANISMO,
                                                         "tercero_id": str(tercero_id)})
            if tercero_id == agr.r.contraparte_tercero_id:
                return Rechazo(e.CONTRAPARTE_NO_VALIDA, {"motivo": e.MISMA_CONTRAPARTE, "tercero_id": str(tercero_id)})
    # 9 · cuenta: motivos F05 (capacidad incluida), moneda explicita, exclusividad
    rc = _rechazo_cuenta(sesion, pet.cuenta_id, op, pet.fecha, motivo_f05, moneda_cuenta, yo)
    if rc is not None:
        return rc
    # 10 · fechas (hoy_owner / es_futura de F05; sin current_date UTC)
    if op == fi.OP_R and (c["fecha_inicio"] is None or c["fecha_inicio"] > pet.fecha):
        return Rechazo(e.FECHA_FUERA_DE_CONTRATO)
    if es_futura(sesion, pet.fecha, reloj):
        return Rechazo(e.FECHA_NO_ADMITIDA, {"motivo": e.FECHA_FUTURA})
    if op == fi.OP_D and pet.fecha < agr.r.fecha:
        return Rechazo(e.FECHA_NO_ADMITIDA, {"motivo": e.ANTERIOR_A_FIANZA})
    if op == fi.OP_V:
        if pet.fecha < agr.d.fecha:
            return Rechazo(e.FECHA_NO_ADMITIDA, {"motivo": e.ANTERIOR_AL_DEPOSITO})
        if agr.ultima_v is not None and pet.fecha < agr.ultima_v:
            return Rechazo(e.FECHA_NO_ADMITIDA, {"motivo": e.ANTERIOR_A_ULTIMA_RECUPERACION})
    # 11 · importe
    mi = motivo_importe(pet.importe)
    if mi is not None:
        return Rechazo(e.IMPORTE_NO_VALIDO, {"motivo": mi})
    x = pet.importe
    if op == fi.OP_D and x > agr.r.importe:
        return Rechazo(e.DEPOSITO_SUPERA_FIANZA, {"fianza": fi.canon(agr.r.importe), "moneda": EUR})
    if op == fi.OP_V:
        lectura = PosicionesService(UnidadDeTrabajoAdscrita(sesion)).saldo(sesion.contexto, agr.d.entidad_id)
        if not lectura.saldo.conocido:
            return Rechazo(e.SALDO_INDETERMINADO)
        saldo = lectura.saldo.importe
        if x > saldo:
            return Rechazo(e.RECUPERACION_SUPERA_DEPOSITO, {"pendiente": fi.canon(saldo), "moneda": EUR})
        return {"saldo": saldo}
    return {}


# ------------------------------------------------------------------ lectura de la ficha (§6.3)
def _nombre_cuenta(sesion: SesionMotor, cuenta_id: uuid.UUID | None) -> dict[str, Any] | None:
    if cuenta_id is None:
        return None
    fila = sesion.uno("SELECT nombre FROM gapto.cuentas WHERE id = %s", (cuenta_id,))
    return {"cuenta_id": str(cuenta_id), "nombre": None if fila is None else fila[0]}


def _bloque(sesion: SesionMotor, n: fi.EstadoNominal) -> dict[str, Any] | None:
    if not n.presente:
        return None
    sana = n.sana
    return {
        "entidad_id": str(n.entidad_id), "row_version": n.row_version, "estado": n.estado, "motivo": n.motivo,
        "estado_fisico": n.estado_fisico, "motivo_cierre": n.motivo_cierre,
        "fecha_cierre": None if n.fecha_cierre is None else n.fecha_cierre.isoformat(),
        "importe": fi.canon(n.importe) if sana and n.importe is not None else None,
        "saldo": fi.canon(n.saldo) if sana and n.saldo is not None else None,
        "fecha": None if n.fecha is None else n.fecha.isoformat(), "moneda": n.moneda,
        "contraparte": None if n.contraparte_tercero_id is None else {
            "tercero_id": str(n.contraparte_tercero_id), "nombre": n.contraparte_nombre},
        "cuenta": _nombre_cuenta(sesion, n.cuenta_id) if sana else None,
    }


def ficha(sesion: SesionMotor, contrato_id: uuid.UUID, reloj: Reloj = reloj_sistema) -> dict[str, Any] | None:
    """GET de la fianza. Coherencia: salud, saldos, sellos y artefactos salen de la MISMA sentencia (leer_agregados).
    Las acciones son una orientacion de ese snapshot; los POST revalidan. No muta ni repara."""
    c = repo_con.contrato(sesion, contrato_id)
    if c is None:
        return None
    owner = fi.owner_actual(sesion)
    agr = fi.agregado(sesion, contrato_id, owner)
    origen = fi.procedencia(sesion, contrato_id)
    hoy = hoy_owner(sesion, reloj)
    yo = repo_prop.actor_self(sesion)
    desde = agr.r.fecha if agr.r.fecha is not None and agr.r.sana else hoy
    motivo_tit = (e.CONTINUIDAD_NO_ACREDITADA if yo is None else
                  titularidad(sesion, c["propiedad_id"], min(desde, hoy), hoy, yo, en_alta=agr.par == fi.PAR_AUSENCIA))
    admite = _contrato_admite(c)
    # DEF-01 (I2-D1): mismo criterio y mismo codigo que el paso 10 del POST con fecha = hoy_dominio.
    inicio_ok = c["fecha_inicio"] is not None and c["fecha_inicio"] <= hoy

    def accion(permitida: bool, motivo: str | None) -> dict[str, Any]:
        return {"permitida": permitida, "motivo": None if permitida else motivo}

    inconsistente = agr.par == fi.PAR_INCONSISTENTE
    if inconsistente:
        registrar = depositar = recuperar = accion(False, e.FIANZA_INCONSISTENTE)
    else:
        registrar = accion(agr.par == fi.PAR_AUSENCIA and origen == fi.NUEVO and admite and motivo_tit is None
                           and inicio_ok,
                           e.FIANZA_YA_EXISTE if agr.par != fi.PAR_AUSENCIA else
                           e.CONTRATO_ORIGEN_NO_ADMITIDO if origen != fi.NUEVO else
                           e.CONTRATO_NO_ADMITE_FIANZA if not admite else
                           motivo_tit if motivo_tit is not None else e.FECHA_FUERA_DE_CONTRATO)
        depositar = accion(agr.par == fi.PAR_SIN_DEPOSITO and admite and motivo_tit is None,
                           e.FIANZA_INEXISTENTE if agr.par == fi.PAR_AUSENCIA else
                           e.DEPOSITO_YA_EXISTE if agr.par == fi.PAR_DEPOSITO_VIVO else
                           e.DEPOSITO_LIQUIDADO if agr.par == fi.PAR_TERMINADA else
                           e.CONTRATO_NO_ADMITE_FIANZA if not admite else motivo_tit)
        recuperar = accion(agr.par == fi.PAR_DEPOSITO_VIVO and agr.d.saldo is not None and agr.d.saldo > 0
                           and motivo_tit is None,
                           e.FIANZA_INEXISTENTE if agr.par == fi.PAR_AUSENCIA else
                           e.DEPOSITO_INEXISTENTE if agr.par == fi.PAR_SIN_DEPOSITO else
                           e.DEPOSITO_LIQUIDADO if agr.par == fi.PAR_TERMINADA else
                           e.SALDO_INDETERMINADO if agr.d.saldo is None else motivo_tit)
    deposito = _bloque(sesion, agr.d)
    if deposito is not None:
        deposito["recuperaciones"] = [] if not agr.d.sana else [
            {"fecha": v.fecha.isoformat(), "importe": fi.canon(v.importe)}
            for v in sorted(agr.d.recuperaciones, key=lambda v: (v.fecha, str(v.hecho_id)))]
    return {
        "contrato_id": str(contrato_id), "contrato_row_version": c["row_version"], "origen": origen,
        "par": agr.par, "motivo": agr.motivo, "fianza": _bloque(sesion, agr.r), "deposito": deposito,
        "acciones": {"registrar": registrar, "depositar": depositar, "recuperar": recuperar},
        "alcance_titularidad": _alcance(motivo_tit),
    }
