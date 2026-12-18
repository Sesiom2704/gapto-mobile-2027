# ============================================================
# GAPTO MOBILE 2027
# Fichero: cuenta_cargo.py
# Ruta: backend/app/patrimonio/cuenta_cargo.py
# Descripcion: W-E13 · cuenta de cargo desde la cuota N (seccion E «Mis deudas»; decision 09r-2; contrato tanda A
#   §A3.3, AJ-TA-12 y AJ-TAD-05). Writer nuevo SIN DDL: cambia `previsiones.cuenta_salida_esperada_id` de las cuotas
#   >= N abiertas y sin tocar. API DE INTEGRACION, PENDIENTE DE CONSOLIDACION F10.
#   Conjunto actualizable: cuotas >= N de la financiacion cuya prevision esta ABIERTA y sin tocar (sin ningun
#   prevision_hechos: sin pagos, sin realidad activa y sin cobertura). Las intermedias no elegibles se conservan y la
#   respuesta las enumera con su motivo (resultado parcial legitimo, distinto de un fallo). Sin ninguna actualizable:
#   SIN_CUOTAS_ACTUALIZABLES y nada se escribe. Las pagadas no cambian nunca.
#   Protocolo de locks (orden global cuenta -> financiacion del pago de cuota; nunca financiacion -> cuenta):
#     0P advisory de intencion -> lectura del conjunto objetivo y de sus cuentas actuales (pueden ser
#     varias, AJ-TAD-05) + la nueva -> TODAS esas cuentas FOR SHARE en orden UUID (protegen frente al cierre, que
#     las actualiza) y FOR SHARE de la fila de capacidad PAGAR_GASTO de la nueva (frente a su retirada) ->
#     financiacion FOR NO KEY UPDATE (identidad y row_version; serializa con el pago de cuota, que tambien la toma)
#     -> relectura del conjunto objetivo y de sus cuentas. Si aparece una cuenta no bloqueada en el PRIMER intento
#     de la UdT: `ReintentoTransaccionCompleta` (sqlstate 40001) -> la UnidadDeTrabajo hace ROLLBACK de la
#     transaccion completa (libera el 0P, las cuentas, la financiacion y deshace cualquier efecto) y reejecuta la
#     operacion entera en una transaccion NUEVA con la misma intencion (D-171): readquiere el 0P y relee y revalida
#     todo con los datos nuevos. Un unico reintento: si vuelve a cambiar (o el cambio aparece en un intento posterior
#     al primero), CALENDARIO_CAMBIO_CONCURRENTE sin escribir (contrato §A3.3 l. 351 y AJ-TAD2-03 l. 473).
#     -> previsiones objetivo FOR UPDATE (orden UUID) y relectura de la elegibilidad de cada una bajo lock.
#   Comprobaciones de la cuenta nueva bajo su lock, en la fecha de cada cuota objetivo (elegibilidad_cuentas,
#   operacion GASTO): habilitada, no cerrada, ledger, EUR y capacidad PAGAR_GASTO -> CUENTA_NO_VALIDA_EN_FECHA.
#   Escritura: cuenta_salida_esperada_id y row_version + 1 de cada prevision actualizada; row_version + 1 de la
#   entidad financiacion; auditoria con la intencion sellada (replay identico -> idempotente).
#   Lo que NO hace: no recalcula importes ni condiciones; no promete que una regeneracion futura del calendario herede
#   la cuenta; si el reparto de la cuenta nueva difiere del del prestamo, AVISA (`aviso_reparto_distinto`) y NO crea
#   posicion (INV-04).
# Version: 0.1.0 (F06 0912L tanda A · A3)
# Version: 0.2.0 (F06 S-AUD-1 fase 2 · B3 · W-E13, AJ-C33-10 y F2-B3-01; decision 13p-2): el reintento deja de ser un
#   SAVEPOINT posterior al 0P y pasa a ser ROLLBACK completo + transaccion nueva por el bucle de la UnidadDeTrabajo
#   (sin tocar la UdT). Un unico reintento (`sesion.intento == 1`).
# ============================================================

from __future__ import annotations

import json
import uuid
from dataclasses import dataclass, field
from typing import Any

from app.comun.elegibilidad_cuentas import motivo_cuenta
from app.core.unidad_trabajo import SesionMotor
from app.patrimonio.completitud import Rechazo
from app.repositories import auditoria_repository as auditoria

TABLA = "entidades"
OP = "FINANCIACION_CUENTA_CARGO_DESDE_CUOTA"
MOTIVO = "F06-06 W-E13 cuenta de cargo desde la cuota N"

NO_ENCONTRADA = "AGREGADO_NO_ENCONTRADO"
VERSION_DESFASADA = "VERSION_DESFASADA"
IDENTIDAD_REUTILIZADA = "IDENTIDAD_REUTILIZADA_CON_OTRA_INTENCION"
ENTRADA_INVALIDA = "ENTRADA_INVALIDA"
NO_PERMITIDA_EN_ESTADO = "OPERACION_NO_PERMITIDA_EN_ESTADO"
SIN_CUOTAS = "SIN_CUOTAS_ACTUALIZABLES"
CUENTA_NO_VALIDA = "CUENTA_NO_VALIDA_EN_FECHA"
CAMBIO_CONCURRENTE = "CALENDARIO_CAMBIO_CONCURRENTE"

PAGADA, NO_ABIERTA, CON_REALIDAD, SIN_PREVISION, YA_EN_ESA_CUENTA = (
    "PAGADA", "NO_ABIERTA", "CON_REALIDAD", "SIN_PREVISION", "YA_EN_ESA_CUENTA")


class _CambioConcurrente(Exception):
    """Aparecio una cuenta no bloqueada tras bloquear la financiacion."""


class ReintentoTransaccionCompleta(Exception):
    """Senal para la UnidadDeTrabajo: el primer intento de W-E13 vio un cambio concurrente del calendario. Lleva el
    sqlstate 40001 para que `clasificacion_errores.es_reintentable` la trate como fallo de serializacion: ROLLBACK de
    la transaccion completa y reejecucion en una transaccion nueva (D-171). No se persiste nada del intento."""
    sqlstate = "40001"


@dataclass
class Resultado:
    financiacion_id: uuid.UUID
    cuenta_id: uuid.UUID
    desde_cuota: int
    actualizadas: list[int]
    no_cambiadas: list[dict[str, Any]]
    aviso_reparto_distinto: bool
    row_version: int
    idempotente: bool = False
    modificadas: tuple = field(default_factory=tuple)


def _cuotas(sesion: SesionMotor, fid: uuid.UUID, n: int) -> list[tuple]:
    """(numero, vencimiento, prevision_id, estado, cuenta_actual, tocada) de las cuotas >= n."""
    with sesion.conexion.cursor() as cur:
        cur.execute(
            "SELECT q.numero_cuota, q.fecha_vencimiento, q.prevision_id, p.estado, p.cuenta_salida_esperada_id, "
            "EXISTS (SELECT 1 FROM gapto.prevision_hechos ph WHERE ph.prevision_id = p.id) "
            "FROM gapto.financiacion_cuotas q LEFT JOIN gapto.previsiones p ON p.id = q.prevision_id "
            "WHERE q.financiacion_entidad_id = %s AND q.numero_cuota >= %s ORDER BY q.numero_cuota", (fid, n))
        return cur.fetchall()


def _motivo(estado: str | None, tocada: bool, cuenta_actual, nueva) -> str | None:
    if estado is None:
        return SIN_PREVISION
    if estado == "REALIZADA":
        return PAGADA
    if estado != "ABIERTA":
        return NO_ABIERTA
    if tocada:
        return CON_REALIDAD
    if cuenta_actual == nueva:
        return YA_EN_ESA_CUENTA
    return None


def _bloquear_cuentas(sesion: SesionMotor, cuentas: set[uuid.UUID]) -> None:
    for cuenta in sorted(cuentas, key=str):
        sesion.uno("SELECT id FROM gapto.cuentas WHERE id = %s FOR SHARE", (cuenta,))


def _bloqueo(sesion: SesionMotor, fid: uuid.UUID, n: int, nueva: uuid.UUID) -> tuple[dict, list[tuple]] | None:
    objetivo = [f for f in _cuotas(sesion, fid, n) if f[2] is not None]
    cuentas = {f[4] for f in objetivo if f[4] is not None} | {nueva}
    _bloquear_cuentas(sesion, cuentas)
    sesion.uno("SELECT id FROM gapto.cuenta_capacidades WHERE cuenta_id = %s AND capacidad_codigo = 'PAGAR_GASTO' "
               "FOR SHARE", (nueva,))
    fila = sesion.uno("SELECT e.row_version, f.estado FROM gapto.entidades e JOIN gapto.financiaciones f "
                      "ON f.entidad_id = e.id WHERE e.id = %s FOR NO KEY UPDATE OF e", (fid,))
    if fila is None:
        return None
    releidas = _cuotas(sesion, fid, n)
    if {f[4] for f in releidas if f[2] is not None and f[4] is not None} - cuentas:
        raise _CambioConcurrente()
    return {"row_version": fila[0], "estado": fila[1]}, releidas


def _replay(sesion: SesionMotor, intencion_id: uuid.UUID, fid: uuid.UUID, contenido: dict) -> bool | Rechazo:
    with sesion.conexion.cursor() as cur:
        cur.execute("SELECT tabla, registro_id, motivo, datos_despues::text FROM gapto.auditoria "
                    "WHERE request_id = %s ORDER BY created_at, id", (intencion_id,))
        filas = cur.fetchall()
    if not filas:
        return False
    raiz = [f for f in filas if f[0] == TABLA and f[2] == MOTIVO]
    if len(raiz) == 1 and raiz[0][1] == fid:
        despues = json.loads(raiz[0][3]) or {}
        if despues.get("intencion") == {"operacion": OP, "contenido": contenido}:
            return True
    return Rechazo(IDENTIDAD_REUTILIZADA)


def _aviso(sesion: SesionMotor, fid: uuid.UUID, cuenta: uuid.UUID, fecha) -> bool:
    from app.hipotecas import alta
    with sesion.conexion.cursor() as cur:
        cur.execute("SELECT actor_id, porcentaje FROM gapto.entidad_participaciones WHERE entidad_id = %s "
                    "AND vigente_desde <= %s AND (vigente_hasta IS NULL OR vigente_hasta >= %s) "
                    "ORDER BY actor_id::text", (fid, fecha, fecha))
        prestamo = [(a, p) for a, p in cur.fetchall()]
    return alta.aviso_reparto_distinto(alta.participacion_cuenta(sesion, cuenta, fecha), prestamo)


def cambiar(sesion: SesionMotor, *, financiacion_id: uuid.UUID, intencion_id: uuid.UUID, row_version: int,
            desde_cuota: int, cuenta_id: uuid.UUID) -> Resultado | Rechazo:
    from app.propiedades.servicio import bloquear_intencion_propiedad
    if not isinstance(desde_cuota, int) or isinstance(desde_cuota, bool) or desde_cuota < 1:
        return Rechazo(ENTRADA_INVALIDA)
    contenido = {"row_version_esperada": row_version, "desde_cuota": desde_cuota, "cuenta_id": str(cuenta_id)}
    bloquear_intencion_propiedad(sesion, intencion_id)          # 0P, primer recurso
    try:
        bloqueo = _bloqueo(sesion, financiacion_id, desde_cuota, cuenta_id)
    except _CambioConcurrente:
        if sesion.intento == 1:                                 # ROLLBACK de la UdT y transaccion nueva (unico)
            raise ReintentoTransaccionCompleta() from None
        return Rechazo(CAMBIO_CONCURRENTE)
    if bloqueo is None:
        return Rechazo(NO_ENCONTRADA)
    raiz, cuotas = bloqueo
    replay = _replay(sesion, intencion_id, financiacion_id, contenido)
    if replay is True:
        return _resultado_replay(sesion, financiacion_id, contenido, raiz)
    if isinstance(replay, Rechazo):
        return replay
    if raiz["row_version"] != row_version:
        return Rechazo(VERSION_DESFASADA)
    if raiz["estado"] != "ACTIVA":
        return Rechazo(NO_PERMITIDA_EN_ESTADO)
    previsiones = sorted((f[2] for f in cuotas if f[2] is not None), key=str)
    for pid in previsiones:                                     # bajo el lock de la financiacion, orden UUID
        sesion.uno("SELECT id FROM gapto.previsiones WHERE id = %s FOR UPDATE", (pid,))
    cuotas = _cuotas(sesion, financiacion_id, desde_cuota)      # elegibilidad releida bajo lock
    objetivo, no_cambiadas = [], []
    for numero, venc, pid, estado, actual, tocada in cuotas:
        motivo = _motivo(estado, tocada, actual, cuenta_id)
        if motivo is None:
            objetivo.append((numero, venc, pid))
        else:
            no_cambiadas.append({"numero": numero, "motivo": motivo})
    if not objetivo:
        return Rechazo(SIN_CUOTAS, {"no_cambiadas": no_cambiadas})
    invalidas = [{"numero": numero, "motivo": m} for numero, venc, _p in objetivo
                 if (m := motivo_cuenta(sesion, cuenta_id, "GASTO", venc)) is not None]
    if invalidas:
        return Rechazo(CUENTA_NO_VALIDA, {"cuotas": invalidas})
    antes = json.dumps({"cuentas": {str(p): str(a) if a else None for _n, _v, p, _e, a, _t in cuotas if p}},
                       ensure_ascii=False)
    for _numero, _venc, pid in objetivo:
        sesion.ejecutar("UPDATE gapto.previsiones SET cuenta_salida_esperada_id = %s, row_version = row_version + 1, "
                        "updated_at = now() WHERE id = %s", (cuenta_id, pid))
    nueva_version = sesion.uno("UPDATE gapto.entidades SET row_version = row_version + 1, updated_at = now() "
                               "WHERE id = %s RETURNING row_version", (financiacion_id,))[0]
    aviso = _aviso(sesion, financiacion_id, cuenta_id, objetivo[0][1])
    actualizadas = [n for n, _v, _p in objetivo]
    despues = {"actualizadas": actualizadas, "no_cambiadas": no_cambiadas, "aviso_reparto_distinto": aviso,
               "row_version": nueva_version, "intencion": {"operacion": OP, "contenido": contenido}}
    auditoria.registrar(sesion, tabla=TABLA, registro_id=financiacion_id, accion=auditoria.ACCION_ACTUALIZAR,
                        datos_antes_json=antes, datos_despues_json=json.dumps(despues, ensure_ascii=False),
                        motivo=MOTIVO)
    return Resultado(financiacion_id, cuenta_id, desde_cuota, actualizadas, no_cambiadas, aviso, nueva_version,
                     modificadas=(financiacion_id, *(p for _n, _v, p in objetivo)))


def _resultado_replay(sesion: SesionMotor, fid: uuid.UUID, contenido: dict, raiz: dict) -> Resultado:
    fila = sesion.uno("SELECT datos_despues::text FROM gapto.auditoria WHERE tabla = %s AND registro_id = %s "
                      "AND motivo = %s AND datos_despues -> 'intencion' = %s::jsonb ORDER BY created_at DESC LIMIT 1",
                      (TABLA, fid, MOTIVO, json.dumps({"operacion": OP, "contenido": contenido})))
    d = json.loads(fila[0])
    return Resultado(fid, uuid.UUID(contenido["cuenta_id"]), contenido["desde_cuota"], d["actualizadas"],
                     d["no_cambiadas"], d["aviso_reparto_distinto"], raiz["row_version"], idempotente=True)
