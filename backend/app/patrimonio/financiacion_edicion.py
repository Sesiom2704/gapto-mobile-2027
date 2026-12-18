# ============================================================
# GAPTO MOBILE 2027
# Fichero: financiacion_edicion.py
# Ruta: backend/app/patrimonio/financiacion_edicion.py
# Descripcion: W-E11 · banco y nombre de una financiacion (seccion E «Mis deudas», E11; contrato tanda A §A3.3).
#   Writer nuevo SIN DDL (sonda T4): `entidades.nombre` y `financiaciones.financiador_actor_id` de una entidad
#   FINANCIACION del owner. API DE INTEGRACION, PENDIENTE DE CONSOLIDACION F10.
#   Valida:
#   - owner: la financiacion se lee y bloquea como gapto_runtime con RLS; ajena o inexistente -> AGREGADO_NO_ENCONTRADO
#     (sin eco).
#   - nombre (si viene): forma visible (NFKC, espacios colapsados, sin extremos) no vacia -> NOMBRE_VACIO; mas de 160
#     caracteres (limite fisico de entidades.nombre) -> NOMBRE_DEMASIADO_LARGO; nunca se trunca en silencio.
#   - banco (si viene): tercero del owner, habilitado, FOR SHARE, con rol ENTIDAD_FINANCIERA o FINANCIADOR
#     (tercero_roles; el mismo marcado que usa el selector de Banco, S7-A) y naturaleza compatible con el tipo: una
#     PERSONA no puede ser el banco de una HIPOTECA ni de una COMPRA_FINANCIADA (si de un PRESTAMO u OTRA); naturaleza
#     NULL no bloquea, como en el alta -> FINANCIADOR_NO_ELEGIBLE. Su actor lo da el writer de actor (lo crea si falta).
#   - row_version de la entidad (VERSION_DESFASADA); auditoria en la misma transaccion con la intencion sellada;
#     reintento identico (misma intencion y mismo contenido) -> idempotente, otra intencion con el mismo id ->
#     IDENTIDAD_REUTILIZADA_CON_OTRA_INTENCION.
#   - Ningun cambio economico colateral: no toca condiciones, cuotas, previsiones, participaciones, hechos ni
#     posiciones; solo las dos columnas y la row_version (+1) de la entidad.
#   Locks: 0P advisory de intencion (la misma funcion que los writers de propiedad, primer recurso) -> entidad
#   FINANCIACION FOR NO KEY UPDATE -> tercero FOR SHARE -> writer de actor. No toma cuentas: no entra en el orden
#   cuenta -> financiacion del pago de cuota (no puede cerrar un ciclo con el).
# Version: 0.1.0 (F06 0912L tanda A · A3)
# ============================================================

from __future__ import annotations

import json
import uuid
from dataclasses import dataclass, field
from typing import Any

from app.categorias.normalizacion import nombre_visible
from app.core.unidad_trabajo import SesionMotor
from app.patrimonio.completitud import Rechazo
from app.repositories import auditoria_repository as auditoria

TABLA = "entidades"
OP_EDITAR = "FINANCIACION_EDITAR_BANCO_NOMBRE"
MOTIVO = "F06-06 W-E11 banco y nombre de la financiacion"
LONGITUD_MAXIMA = 160

NO_ENCONTRADA = "AGREGADO_NO_ENCONTRADO"
VERSION_DESFASADA = "VERSION_DESFASADA"
IDENTIDAD_REUTILIZADA = "IDENTIDAD_REUTILIZADA_CON_OTRA_INTENCION"
ENTRADA_INVALIDA = "ENTRADA_INVALIDA"
NOMBRE_VACIO = "NOMBRE_VACIO"
NOMBRE_DEMASIADO_LARGO = "NOMBRE_DEMASIADO_LARGO"
FINANCIADOR_NO_ELEGIBLE = "FINANCIADOR_NO_ELEGIBLE"

ROLES_FINANCIADOR = ("ENTIDAD_FINANCIERA", "FINANCIADOR")
SIN_PERSONA = frozenset({"HIPOTECA", "COMPRA_FINANCIADA"})


@dataclass
class Resultado:
    financiacion_id: uuid.UUID
    nombre: str
    financiador_actor_id: uuid.UUID | None
    row_version: int
    idempotente: bool = False
    modificadas: tuple = field(default_factory=tuple)


def validar_nombre(nombre: Any) -> str | Rechazo:
    """Nombre manual: visible no vacio y <= 160 caracteres; nunca se trunca (AJ-TA-14)."""
    if not isinstance(nombre, str):
        return Rechazo(ENTRADA_INVALIDA)
    visible = nombre_visible(nombre)
    if not visible:
        return Rechazo(NOMBRE_VACIO)
    if len(visible) > LONGITUD_MAXIMA:
        return Rechazo(NOMBRE_DEMASIADO_LARGO, {"maximo": LONGITUD_MAXIMA, "longitud": len(visible)})
    return visible


def _bloquear(sesion: SesionMotor, fid: uuid.UUID) -> dict[str, Any] | None:
    fila = sesion.uno("SELECT e.nombre, e.row_version, f.tipo_financiacion, f.financiador_actor_id "
                      "FROM gapto.entidades e JOIN gapto.financiaciones f ON f.entidad_id = e.id "
                      "WHERE e.id = %s AND e.tipo_entidad = 'FINANCIACION' FOR NO KEY UPDATE OF e", (fid,))
    if fila is None:
        return None
    return dict(zip(("nombre", "row_version", "tipo", "financiador"), fila))


def _snapshot(sesion: SesionMotor, fid: uuid.UUID) -> str:
    return sesion.uno("SELECT jsonb_build_object('nombre', e.nombre, 'row_version', e.row_version, "
                      "'financiador_actor_id', f.financiador_actor_id)::text FROM gapto.entidades e "
                      "JOIN gapto.financiaciones f ON f.entidad_id = e.id WHERE e.id = %s", (fid,))[0]


def _replay(sesion: SesionMotor, intencion_id: uuid.UUID, fid: uuid.UUID, contenido: dict) -> bool | Rechazo:
    with sesion.conexion.cursor() as cur:
        cur.execute("SELECT tabla, registro_id, motivo, datos_despues::text FROM gapto.auditoria "
                    "WHERE request_id = %s ORDER BY created_at, id", (intencion_id,))
        filas = cur.fetchall()
    if not filas:
        return False
    raiz = [f for f in filas if f[0] == TABLA and f[2] == MOTIVO]
    if len(raiz) == 1 and raiz[0][1] == fid and all(f[0] != TABLA or f[2] == MOTIVO for f in filas):
        sellada = (json.loads(raiz[0][3]) or {}).get("intencion")
        if sellada == {"operacion": OP_EDITAR, "contenido": contenido}:
            return True
    return Rechazo(IDENTIDAD_REUTILIZADA)


def _financiador(sesion: SesionMotor, tercero_id: uuid.UUID, tipo: str) -> uuid.UUID | Rechazo:
    from app.actores import repositorio as repo_act
    from app.actores import servicio as serv_act
    tercero = repo_act.leer_tercero_compartido(sesion, tercero_id)
    if tercero is None or not tercero["enabled"]:
        return Rechazo(FINANCIADOR_NO_ELEGIBLE)
    if tercero["naturaleza"] == "PERSONA" and tipo in SIN_PERSONA:
        return Rechazo(FINANCIADOR_NO_ELEGIBLE)
    if sesion.uno("SELECT 1 FROM gapto.tercero_roles WHERE tercero_id = %s AND rol_codigo = ANY(%s) LIMIT 1",
                  (tercero_id, list(ROLES_FINANCIADOR))) is None:
        return Rechazo(FINANCIADOR_NO_ELEGIBLE)
    try:
        return serv_act.actor_de_tercero(sesion, tercero_id, MOTIVO)
    except serv_act.RechazoActor:
        return Rechazo(FINANCIADOR_NO_ELEGIBLE)


def editar(sesion: SesionMotor, *, financiacion_id: uuid.UUID, intencion_id: uuid.UUID, row_version: int,
           nombre: Any = None, banco_tercero_id: uuid.UUID | None = None) -> Resultado | Rechazo:
    from app.propiedades.servicio import bloquear_intencion_propiedad
    if nombre is None and banco_tercero_id is None:
        return Rechazo(ENTRADA_INVALIDA)
    visible = None
    if nombre is not None:
        visible = validar_nombre(nombre)
        if isinstance(visible, Rechazo):
            return visible
    contenido = {"row_version_esperada": row_version, "nombre": visible,
                 "banco_tercero_id": None if banco_tercero_id is None else str(banco_tercero_id)}
    bloquear_intencion_propiedad(sesion, intencion_id)          # 0P, primer recurso
    raiz = _bloquear(sesion, financiacion_id)
    if raiz is None:
        return Rechazo(NO_ENCONTRADA)
    replay = _replay(sesion, intencion_id, financiacion_id, contenido)
    if replay is True:
        return Resultado(financiacion_id, raiz["nombre"], raiz["financiador"], raiz["row_version"], idempotente=True)
    if isinstance(replay, Rechazo):
        return replay
    if raiz["row_version"] != row_version:
        return Rechazo(VERSION_DESFASADA)
    actor = raiz["financiador"]
    if banco_tercero_id is not None:
        nuevo = _financiador(sesion, banco_tercero_id, raiz["tipo"])
        if isinstance(nuevo, Rechazo):
            return nuevo
        actor = nuevo
    nombre_final = visible if visible is not None else raiz["nombre"]
    if nombre_final == raiz["nombre"] and actor == raiz["financiador"]:
        return Resultado(financiacion_id, raiz["nombre"], actor, raiz["row_version"])
    antes = _snapshot(sesion, financiacion_id)
    sesion.ejecutar("UPDATE gapto.entidades SET nombre = %s, row_version = row_version + 1, updated_at = now() "
                    "WHERE id = %s", (nombre_final, financiacion_id))
    if actor != raiz["financiador"]:
        sesion.ejecutar("UPDATE gapto.financiaciones SET financiador_actor_id = %s WHERE entidad_id = %s",
                        (actor, financiacion_id))
    despues = json.loads(_snapshot(sesion, financiacion_id))
    despues["intencion"] = {"operacion": OP_EDITAR, "contenido": contenido}
    auditoria.registrar(sesion, tabla=TABLA, registro_id=financiacion_id, accion=auditoria.ACCION_ACTUALIZAR,
                        datos_antes_json=antes, datos_despues_json=json.dumps(despues, ensure_ascii=False),
                        motivo=MOTIVO)
    return Resultado(financiacion_id, nombre_final, actor, raiz["row_version"] + 1, modificadas=(financiacion_id,))
