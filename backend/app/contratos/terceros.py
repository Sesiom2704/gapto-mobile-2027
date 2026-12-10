# ============================================================
# GAPTO MOBILE 2027
# Fichero: terceros.py
# Ruta: backend/app/contratos/terceros.py
# Descripcion: Escrituras de terceros de F06-02/03 (contrato v1.1 Parte V; Q-CON-13: AÑADIR Y EDITAR, NUNCA
#   RETIRAR):
#     C-TER-01 roles de un tercero (`anadir`; quitar -> RETIRADA_NO_ADMITIDA; AGENCIA y ADMINISTRADOR no son roles
#              de tercero: decision 2 = A)
#     C-TER-03 clasificacion: asignar (y editar `principal`), y el arbol (crear, renombrar, mover,
#              desactivar/reactivar con `enabled`; sin DELETE; sin ciclos; nombre unico entre hermanos activos)
#   C-TER-02 (direcciones) QUEDA FUERA del bloque (D-A-04): ninguna operacion de direcciones aqui.
#   Orden de recursos de las escrituras de terceros (§1.3): 0P -> advisory de terceros de F05 -> tercero
#   (FOR NO KEY UPDATE; sube `terceros.row_version` con terceros.repositorio.incrementar_version) -> hijas.
#   NUNCA toman una propiedad ni un contrato, asi que no forman ciclo con el orden de contratos.
#   El SQL de las hijas vive en contratos/repositorio.py (fuera de CAPA_F05, test_182).
#   C-31 CERRADO (decision de Moises del 19-11; contrato v1.2 §1.5, bbceffda…): CLASIFICACION_CICLO se traduce por la firma de gapto.fn_check_jerarquia_aciclica()
#   (trigger diferido forzado a IMMEDIATE dentro del savepoint), como en categorias/servicio.py.
# Version: 0.2.0 (F06 0912K CAT-CLAS, contrato CAT-CLAS v0.1 S-01..S-07 y v0.2 S-10..S-14; decisiones 09o D1/D2/D3/D5):
#   - desactivar con `modo` (SOLO_SI_SIN_HIJOS_ACTIVOS por defecto, nunca se infiere RAMA; S-01/S-11): SOLO rechaza
#     con CLASIFICACION_TIENE_DESCENDIENTES_ACTIVOS si hay CUALQUIER descendiente activo (S-02); RAMA recorre el
#     subarbol completo sin filtrar `enabled` (S-03) bajo el advisory (S-05) y desactiva, en UN savepoint (S-04), la
#     raiz si esta activa y todo descendiente activo (S-13); los ya desactivados no se escriben ni se auditan.
#   - RAMA escribe SIEMPRE una auditoria de intencion sobre la raiz (S-12) con `modo` y la lista de desactivadas; si la
#     raiz cambia, es su propia auditoria de cambio (una sola, para que el ancla sea unica). El replay devuelve la
#     lista registrada sin recorrer el arbol. Intenciones historicas sin `modo` = SOLO al comparar (S-11).
#   - cadena activa ENTERA: reactivar (CLASIFICACION_ANCESTRO_INACTIVO), crear y mover de un nodo activo (S-07,
#     S-14 a); mover un nodo desactivado no exige cadena activa en el destino (S-14 b).
#   - principal elegible (S-10): asignada o en `anadir`, activa y con la cadena activa; si no,
#     CLASIFICACION_PRINCIPAL_NO_ELEGIBLE. Una principal ya persistida y desactivada se conserva (09o D3): enviarla
#     otra vez como principal no se valida (no cambia nada).
# Version: 0.3.0 (F06 0912K2 CAT-CLAS, contrato v0.3 D-01 y D-04; dictamen 10 AJ-V21-01/04):
#   - D-01 ancla RAMA: toda RAMA aceptada deja EXACTAMENTE UN registro ancla en gapto.auditoria, con el request_id de
#     la intencion, sobre la raiz (tabla clasificaciones_tercero), con la ACCION EXISTENTE `ACTUALIZAR` (sin literal
#     nuevo: el CHECK ck_auditoria__accion no lo admite) y el discriminador `datos_despues.detalle.tipo =
#     "INTENCION_RAMA"`. Contiene la intencion normalizada (operacion, nodo, contenido con `modo` y
#     `row_version_esperada`) y el resultado sellado (ids desactivados, vacia en un no-op, y la vista de la raiz).
#     Las auditorias de MODIFICACION de la raiz y de los descendientes son las de siempre (una por nodo cambiado,
#     raiz incluida). El replay busca SOLO el ancla por su discriminador, ANTES de bloquear filas: 0 escrituras, 0
#     recorridos y devuelve el resultado sellado (nunca un estado leido despues). Ancla duplicada o corrupta, o
#     modificaciones que no cuadran con ella: INTENCION_RAMA_INCONSISTENTE, sin elegir ninguna. Ancla y cambios en el
#     mismo savepoint de la misma UdT. Sin ancla, el replay historico (SOLO y el formato de 0912K) no cambia. SOLO no
#     se generaliza (sigue sin rastro en el no-op).
#   - D-04: la principal se valida contra el CONJUNTO RESULTANTE de la orden ((asignadas - quitar) | anadir), bajo el
#     advisory TERCEROS; si la orden no fija una principal nueva, la historica desactivada se conserva.
# Version: 0.1.0 (F06 T3-F06 Bloque 3, paso 4)
# ============================================================

from __future__ import annotations

import json
import uuid
from typing import Any, Callable

from app.categorias.normalizacion import nombre_visible
from app.contratos import errores as e
from app.contratos import modelos as m
from app.contratos import repositorio as repo
from app.contratos.base import auditar, bloquear_intencion_propiedad, ejecutar_escritura, replay
from app.contratos.modelos import Rechazo, Resultado
from app.core.unidad_trabajo import SesionMotor
from app.propiedades import repositorio as repo_prop
from app.repositories import auditoria_repository as auditoria
from app.terceros import repositorio as repo_ter

OP_ROLES, OP_ASIGNAR = "TERCERO_ROLES", "TERCERO_CLASIFICACIONES"
OP_CLAS_ALTA, OP_CLAS_RENOMBRAR, OP_CLAS_MOVER = "CLASIFICACION_ALTA", "CLASIFICACION_RENOMBRAR", "CLASIFICACION_MOVER"
OP_CLAS_DESACTIVAR, OP_CLAS_REACTIVAR = "CLASIFICACION_DESACTIVAR", "CLASIFICACION_REACTIVAR"
MODO_SOLO, MODO_RAMA = "SOLO_SI_SIN_HIJOS_ACTIVOS", "RAMA"
MODOS_DESACTIVAR = (MODO_SOLO, MODO_RAMA)
#: D-01: accion existente y campo discriminador del ancla RAMA (datos_despues.detalle.tipo).
ACCION_ANCLA_RAMA, TIPO_ANCLA_RAMA = auditoria.ACCION_ACTUALIZAR, "INTENCION_RAMA"
MOTIVOS = {
    OP_ROLES: "F06-02/03 TERCERO ROLES", OP_ASIGNAR: "F06-02/03 TERCERO CLASIFICACIONES",
    OP_CLAS_ALTA: "F06-02/03 CLASIFICACION ALTA", OP_CLAS_RENOMBRAR: "F06-02/03 CLASIFICACION RENOMBRAR",
    OP_CLAS_MOVER: "F06-02/03 CLASIFICACION MOVER", OP_CLAS_DESACTIVAR: "F06-02/03 CLASIFICACION DESACTIVAR",
    OP_CLAS_REACTIVAR: "F06-02/03 CLASIFICACION REACTIVAR",
}
TABLA_TERCEROS, TABLA_CLASIFICACIONES = "terceros", "clasificaciones_tercero"
TRIGGER_ACICLICA = "gapto.trg_clasificaciones_tercero__aciclica"
LONGITUD_CLASIFICACION = 100


def _vista_tercero(sesion: SesionMotor, tercero_id: uuid.UUID) -> dict[str, Any]:
    t = repo.tercero_con_hijas(sesion, tercero_id)
    assert t is not None
    return {**t, "roles": repo.roles_de_tercero(sesion, tercero_id),
            "clasificaciones": repo.clasificaciones_de_tercero(sesion, tercero_id)}


def _abrir_tercero(sesion: SesionMotor, *, tercero_id: uuid.UUID, intencion_id: uuid.UUID, operacion: str,
                   contenido: dict[str, Any], row_version: int) -> dict[str, Any] | Resultado | Rechazo:
    """0P -> advisory de terceros -> tercero FOR NO KEY UPDATE -> replay -> VERSION_DESFASADA."""
    bloquear_intencion_propiedad(sesion, intencion_id)
    repo_ter.tomar_advisory(sesion)
    t = repo_ter.leer(sesion, tercero_id, bloquear=True)
    if t is None:
        return Rechazo(e.TERCERO_NO_ENCONTRADO)
    previo = replay(sesion, intencion_id, operacion, tercero_id, contenido, tabla=TABLA_TERCEROS)
    if previo is True:
        return Resultado(dato=_vista_tercero(sesion, tercero_id), idempotente=True)
    if isinstance(previo, Rechazo):
        return previo
    if t["row_version"] != row_version:
        return Rechazo(e.VERSION_DESFASADA)
    return t


# ------------------------------------------------------------------ C-TER-01 roles
def anadir_roles(sesion: SesionMotor, *, tercero_id: uuid.UUID, intencion_id: uuid.UUID, row_version: int,
                 anadir: list[str], quitar: list[str] | None = None) -> Resultado | Rechazo:
    """Añade roles (no manda el conjunto completo). Un rol ya presente cuenta como «ya está» (no escribe). Quitar
    -> RETIRADA_NO_ADMITIDA. «Editar» un rol no existe: corregir es añadir el correcto; el erroneo se queda."""
    if any(r not in m.ROLES_TERCERO for r in anadir):
        return Rechazo(e.ROL_DESCONOCIDO)                    # AGENCIA/ADMINISTRADOR no son roles de tercero
    if not anadir and not quitar:
        return Rechazo(e.ENTRADA_INVALIDA)
    contenido = {"row_version_esperada": row_version, "anadir": sorted(set(anadir)), "quitar": sorted(quitar or [])}
    t = _abrir_tercero(sesion, tercero_id=tercero_id, intencion_id=intencion_id, operacion=OP_ROLES,
                       contenido=contenido, row_version=row_version)
    if not isinstance(t, dict):
        return t
    if quitar:
        return Rechazo(e.RETIRADA_NO_ADMITIDA)
    antes = repo.snapshot_tercero_con_hijas(sesion, tercero_id)
    nuevos: list[str] = []

    def escribir() -> None:
        for rol in sorted(set(anadir)):
            if repo.insertar_rol_si_no_existe(sesion, tercero_id, rol):
                nuevos.append(rol)
        if nuevos:
            repo_ter.incrementar_version(sesion, tercero_id)

    rechazo = ejecutar_escritura(sesion, escribir)
    if rechazo is not None:
        return rechazo
    if not nuevos:
        return Resultado(dato=_vista_tercero(sesion, tercero_id), idempotente=True,
                         extra={"ya_estaban": sorted(set(anadir))})
    auditar(sesion, tercero_id, operacion=OP_ROLES, motivo=MOTIVOS[OP_ROLES], antes=antes,
            despues=repo.snapshot_tercero_con_hijas(sesion, tercero_id), contenido=contenido, tabla=TABLA_TERCEROS)
    return Resultado(dato=_vista_tercero(sesion, tercero_id), modificadas=(tercero_id,),
                     extra={"anadidos": nuevos, "ya_estaban": sorted(set(anadir) - set(nuevos))})


# ------------------------------------------------------------------ C-TER-03 clasificacion de un tercero
def asignar_clasificaciones(sesion: SesionMotor, *, tercero_id: uuid.UUID, intencion_id: uuid.UUID, row_version: int,
                            anadir: list[uuid.UUID], principal: uuid.UUID | None, principal_presente: bool,
                            quitar: list[uuid.UUID] | None = None) -> Resultado | Rechazo:
    """Asigna clasificaciones y/o fija la `principal` (como mucho una por tercero: regla de servicio, no hay
    restriccion fisica). Editar la asignacion = UPDATE auditado de `principal`. Desasignar -> RETIRADA_NO_ADMITIDA."""
    if not anadir and not principal_presente and not quitar:
        return Rechazo(e.ENTRADA_INVALIDA)
    contenido = {"row_version_esperada": row_version, "anadir": sorted(str(a) for a in set(anadir)),
                 "principal": m.texto(principal), "principal_presente": principal_presente,
                 "quitar": sorted(str(q) for q in (quitar or []))}
    t = _abrir_tercero(sesion, tercero_id=tercero_id, intencion_id=intencion_id, operacion=OP_ASIGNAR,
                       contenido=contenido, row_version=row_version)
    if not isinstance(t, dict):
        return t
    if quitar:
        return Rechazo(e.RETIRADA_NO_ADMITIDA)
    for cid in sorted(set(anadir), key=str):
        c = repo.clasificacion(sesion, cid)
        if c is None:
            return Rechazo(e.AGREGADO_NO_ENCONTRADO)
        if not c["enabled"]:
            return Rechazo(e.ENTRADA_INVALIDA)
    filas = repo.clasificaciones_de_tercero(sesion, tercero_id)
    asignadas = {f["clasificacion_id"] for f in filas}
    resultante = (asignadas - set(quitar or [])) | set(anadir)       # D-04: altas y bajas de la orden, ya resueltas
    persistida = next((f["clasificacion_id"] for f in filas if f["principal"]), None)
    if principal_presente and principal is not None and principal != persistida:       # 09o D3: se conserva
        elegida = repo.clasificacion(sesion, principal)
        if principal not in resultante or elegida is None:
            return Rechazo(e.CLASIFICACION_PRINCIPAL_NO_ELEGIBLE)                         # S-10/D-04: en el conjunto final
        if not elegida["enabled"]:
            return Rechazo(e.CLASIFICACION_PRINCIPAL_NO_ELEGIBLE)                         # S-10: activa
        if not _cadena_activa(sesion, elegida["parent_id"]):
            return Rechazo(e.CLASIFICACION_PRINCIPAL_NO_ELEGIBLE)                         # S-10: cadena activa
    antes = repo.snapshot_tercero_con_hijas(sesion, tercero_id)
    cambios = {"n": 0}

    def escribir() -> None:
        for cid in sorted(set(anadir), key=str):
            if repo.insertar_asignacion_si_no_existe(sesion, tercero_id, cid, False):
                cambios["n"] += 1
        if principal_presente:
            cambios["n"] += repo.fijar_principal_asignacion(sesion, tercero_id, principal)
        if cambios["n"]:
            repo_ter.incrementar_version(sesion, tercero_id)

    rechazo = ejecutar_escritura(sesion, escribir)
    if rechazo is not None:
        return rechazo
    if not cambios["n"]:
        return Resultado(dato=_vista_tercero(sesion, tercero_id), idempotente=True)
    auditar(sesion, tercero_id, operacion=OP_ASIGNAR, motivo=MOTIVOS[OP_ASIGNAR], antes=antes,
            despues=repo.snapshot_tercero_con_hijas(sesion, tercero_id), contenido=contenido, tabla=TABLA_TERCEROS)
    return Resultado(dato=_vista_tercero(sesion, tercero_id), modificadas=(tercero_id,))


# ------------------------------------------------------------------ C-TER-03 arbol de clasificaciones
def _nombre(nombre: Any) -> str | Rechazo:
    visible = nombre_visible(nombre) if isinstance(nombre, str) else ""
    return visible if 0 < len(visible) <= LONGITUD_CLASIFICACION else Rechazo(e.ENTRADA_INVALIDA)


def _hermano_repetido(sesion: SesionMotor, parent_id: uuid.UUID | None, nombre: str,
                      excluir: uuid.UUID | None = None) -> bool:
    return any(c["enabled"] and c["parent_id"] == parent_id and c["nombre"] == nombre and c["id"] != excluir
               for c in repo.clasificaciones(sesion))


def _es_descendiente(sesion: SesionMotor, candidato: uuid.UUID | None, de: uuid.UUID) -> bool:
    """True si `candidato` es `de` o cuelga de `de` (mover bajo un descendiente crearia un ciclo)."""
    padres = {c["id"]: c["parent_id"] for c in repo.clasificaciones(sesion)}
    visto: set[uuid.UUID] = set()
    while candidato is not None and candidato not in visto:
        if candidato == de:
            return True
        visto.add(candidato)
        candidato = padres.get(candidato)
    return False


def _cadena_activa(sesion: SesionMotor, desde: uuid.UUID | None) -> bool:
    """S-07/S-10: `desde` y TODOS sus ancestros activos (None = la raiz del arbol, siempre valida)."""
    if desde is None:
        return True
    return all(activo for _, activo in repo.cadena_clasificacion(sesion, desde))


def _vista_clasificacion(sesion: SesionMotor, clasificacion_id: uuid.UUID) -> dict[str, Any]:
    c = repo.clasificacion(sesion, clasificacion_id)
    assert c is not None
    return c


def crear_clasificacion(sesion: SesionMotor, *, clasificacion_id: uuid.UUID, nombre: str,
                        parent_id: uuid.UUID | None) -> Resultado | Rechazo:
    visible = _nombre(nombre)
    if isinstance(visible, Rechazo):
        return visible
    contenido = {"nombre": visible, "parent_id": m.texto(parent_id)}
    bloquear_intencion_propiedad(sesion, clasificacion_id)
    repo_ter.tomar_advisory(sesion)
    previo = replay(sesion, clasificacion_id, OP_CLAS_ALTA, clasificacion_id, contenido, tabla=TABLA_CLASIFICACIONES)
    if previo is True:
        return Resultado(dato=_vista_clasificacion(sesion, clasificacion_id), idempotente=True)
    if isinstance(previo, Rechazo):
        return previo
    if repo.clasificacion(sesion, clasificacion_id) is not None:
        return Rechazo(e.IDENTIDAD_REUTILIZADA)
    if parent_id is not None:
        padre = repo.clasificacion(sesion, parent_id, bloquear=True)
        if padre is None:
            return Rechazo(e.AGREGADO_NO_ENCONTRADO)
        if not _cadena_activa(sesion, parent_id):
            return Rechazo(e.ENTRADA_INVALIDA)                    # S-07: la cadena entera, no solo el padre
    if _hermano_repetido(sesion, parent_id, visible):
        return Rechazo(e.CLASIFICACION_NOMBRE_REPETIDO)
    rechazo = ejecutar_escritura(sesion, lambda: repo.insertar_clasificacion(
        sesion, clasificacion_id=clasificacion_id, parent_id=parent_id, nombre=visible), triggers=TRIGGER_ACICLICA)
    if rechazo is not None:
        return rechazo
    auditar(sesion, clasificacion_id, operacion=OP_CLAS_ALTA, motivo=MOTIVOS[OP_CLAS_ALTA], antes=None,
            despues=repo.snapshot_clasificacion(sesion, clasificacion_id), contenido=contenido, crear=True,
            tabla=TABLA_CLASIFICACIONES)
    return Resultado(dato=_vista_clasificacion(sesion, clasificacion_id), modificadas=(clasificacion_id,))


def _comando_arbol(sesion: SesionMotor, *, clasificacion_id: uuid.UUID, intencion_id: uuid.UUID, row_version: int,
                   operacion: str, contenido: dict[str, Any],
                   preparar: Callable[[dict[str, Any]], Rechazo | dict[str, Any]]) -> Resultado | Rechazo:
    """0P -> advisory -> clasificacion NK -> replay -> version -> `preparar` (validaciones y cambios) -> escritura."""
    bloquear_intencion_propiedad(sesion, intencion_id)
    repo_ter.tomar_advisory(sesion)
    actual = repo.clasificacion(sesion, clasificacion_id, bloquear=True)
    if actual is None:
        return Rechazo(e.AGREGADO_NO_ENCONTRADO)
    previo = replay(sesion, intencion_id, operacion, clasificacion_id, contenido, tabla=TABLA_CLASIFICACIONES)
    if previo is True:
        return Resultado(dato=_vista_clasificacion(sesion, clasificacion_id), idempotente=True)
    if isinstance(previo, Rechazo):
        return previo
    if actual["row_version"] != row_version:
        return Rechazo(e.VERSION_DESFASADA)
    cambios = preparar(actual)
    if isinstance(cambios, Rechazo):
        return cambios
    cambios = {k: v for k, v in cambios.items() if actual[k] != v}
    if not cambios:
        return Resultado(dato=actual)
    antes = repo.snapshot_clasificacion(sesion, clasificacion_id)
    rechazo = ejecutar_escritura(sesion, lambda: repo.actualizar_clasificacion(sesion, clasificacion_id, cambios),
                                 triggers=TRIGGER_ACICLICA)
    if rechazo is not None:
        return rechazo
    auditar(sesion, clasificacion_id, operacion=operacion, motivo=MOTIVOS[operacion], antes=antes,
            despues=repo.snapshot_clasificacion(sesion, clasificacion_id), contenido=contenido,
            tabla=TABLA_CLASIFICACIONES)
    return Resultado(dato=_vista_clasificacion(sesion, clasificacion_id), modificadas=(clasificacion_id,))


def renombrar_clasificacion(sesion: SesionMotor, *, clasificacion_id: uuid.UUID, intencion_id: uuid.UUID,
                            row_version: int, nombre: str) -> Resultado | Rechazo:
    visible = _nombre(nombre)
    if isinstance(visible, Rechazo):
        return visible

    def preparar(actual: dict[str, Any]) -> Rechazo | dict[str, Any]:
        if actual["enabled"] and _hermano_repetido(sesion, actual["parent_id"], visible, clasificacion_id):
            return Rechazo(e.CLASIFICACION_NOMBRE_REPETIDO)
        return {"nombre": visible}

    return _comando_arbol(sesion, clasificacion_id=clasificacion_id, intencion_id=intencion_id,
                          row_version=row_version, operacion=OP_CLAS_RENOMBRAR,
                          contenido={"row_version_esperada": row_version, "nombre": visible}, preparar=preparar)


def mover_clasificacion(sesion: SesionMotor, *, clasificacion_id: uuid.UUID, intencion_id: uuid.UUID,
                        row_version: int, parent_id: uuid.UUID | None) -> Resultado | Rechazo:
    def preparar(actual: dict[str, Any]) -> Rechazo | dict[str, Any]:
        if parent_id is not None:
            padre = repo.clasificacion(sesion, parent_id)
            if padre is None:
                return Rechazo(e.AGREGADO_NO_ENCONTRADO)
            if _es_descendiente(sesion, parent_id, clasificacion_id):
                return Rechazo(e.CLASIFICACION_CICLO)             # validacion previa con el mismo predicado del trigger
            if actual["enabled"] and not _cadena_activa(sesion, parent_id):
                return Rechazo(e.ENTRADA_INVALIDA)                # S-14 a; un nodo desactivado no la exige (S-14 b)
        if actual["enabled"] and _hermano_repetido(sesion, parent_id, actual["nombre"], clasificacion_id):
            return Rechazo(e.CLASIFICACION_NOMBRE_REPETIDO)
        return {"parent_id": parent_id}

    return _comando_arbol(sesion, clasificacion_id=clasificacion_id, intencion_id=intencion_id,
                          row_version=row_version, operacion=OP_CLAS_MOVER,
                          contenido={"row_version_esperada": row_version, "parent_id": m.texto(parent_id)},
                          preparar=preparar)


def _es_ancla_rama(a: dict[str, Any]) -> bool:
    """D-01: el discriminador del ancla es `datos_despues.detalle.tipo`, nunca la accion ni la posicion."""
    try:
        d = json.loads(a["despues"]) if a["despues"] else None
    except ValueError:
        return False
    return isinstance(d, dict) and isinstance(d.get("detalle"), dict) and d["detalle"].get("tipo") == TIPO_ANCLA_RAMA


def _replay_rama(auditadas: list[dict[str, Any]], clasificacion_id: uuid.UUID,
                 contenido: dict[str, Any]) -> Resultado | Rechazo | None:
    """D-01. None = no hay ancla (intencion nueva o historica); Resultado = el sellado (sin leer el arbol);
    Rechazo = ancla duplicada/corrupta (INTENCION_RAMA_INCONSISTENTE) o intencion reutilizada con otro contenido."""
    anclas = [a for a in auditadas if _es_ancla_rama(a)]
    if not anclas:
        return None
    if len(anclas) != 1:
        return Rechazo(e.INTENCION_RAMA_INCONSISTENTE)                      # duplicidad: no se elige ninguna
    ancla = anclas[0]
    detalle = json.loads(ancla["despues"])["detalle"]
    intencion, resultado = detalle.get("intencion"), detalle.get("resultado")
    if not (isinstance(intencion, dict) and isinstance(resultado, dict)
            and isinstance(intencion.get("contenido"), dict) and isinstance(intencion.get("nodo"), str)
            and isinstance(resultado.get("desactivadas"), list) and isinstance(resultado.get("clasificacion"), dict)
            and all(isinstance(x, str) for x in resultado["desactivadas"])
            and ancla["tabla"] == TABLA_CLASIFICACIONES and str(ancla["registro_id"]) == intencion["nodo"]):
        return Rechazo(e.INTENCION_RAMA_INCONSISTENTE)                      # corrupcion
    desactivadas = list(resultado["desactivadas"])
    modificaciones = [a for a in auditadas if a is not ancla]
    if (any(a["tabla"] != TABLA_CLASIFICACIONES for a in modificaciones)
            or sorted(str(a["registro_id"]) for a in modificaciones) != sorted(desactivadas)):
        return Rechazo(e.INTENCION_RAMA_INCONSISTENTE)                      # modificaciones que no cuadran con el ancla
    if (intencion.get("operacion") != OP_CLAS_DESACTIVAR or intencion["nodo"] != str(clasificacion_id)
            or intencion["contenido"] != contenido):
        return Rechazo(e.IDENTIDAD_REUTILIZADA)
    return Resultado(dato=dict(resultado["clasificacion"]), idempotente=True, extra={"desactivadas": desactivadas})


def _vista_sellable(sesion: SesionMotor, clasificacion_id: uuid.UUID) -> dict[str, Any]:
    v = _vista_clasificacion(sesion, clasificacion_id)
    return {"id": str(v["id"]), "parent_id": m.texto(v["parent_id"]), "nombre": v["nombre"], "enabled": v["enabled"],
            "row_version": v["row_version"]}


def _anclar_rama(sesion: SesionMotor, clasificacion_id: uuid.UUID, contenido: dict[str, Any],
                 desactivadas: list[str]) -> None:
    """D-01: el registro ancla (uno por intencion RAMA aceptada), con la accion existente y el discriminador."""
    detalle = {"tipo": TIPO_ANCLA_RAMA,
               "intencion": {"operacion": OP_CLAS_DESACTIVAR, "nodo": str(clasificacion_id), "contenido": contenido},
               "resultado": {"desactivadas": desactivadas,
                             "clasificacion": _vista_sellable(sesion, clasificacion_id)}}
    auditoria.registrar(sesion, tabla=TABLA_CLASIFICACIONES, registro_id=clasificacion_id, accion=ACCION_ANCLA_RAMA,
                        datos_antes_json=None, datos_despues_json=json.dumps({"detalle": detalle}, ensure_ascii=False),
                        motivo=MOTIVOS[OP_CLAS_DESACTIVAR] + " (intencion RAMA)")


def _replay_desactivar(auditadas: list[dict[str, Any]], clasificacion_id: uuid.UUID,
                       contenido: dict[str, Any]) -> bool | list[str] | Rechazo:
    """Replay HISTORICO (sin ancla D-01: SOLO y el formato de 0912K; S-11/S-12 de la v0.2). False = intencion nueva;
    lista = reintento identico (ids desactivados ENTONCES, sin recorrer el arbol); Rechazo = reutilizada."""
    if not auditadas:
        return False
    raiz = [a for a in auditadas if a["tabla"] == TABLA_CLASIFICACIONES and a["registro_id"] == clasificacion_id]
    if len(raiz) == 1:
        sellada = (json.loads(raiz[0]["despues"]) or {}).get("intencion") or {}
        previo = {"modo": MODO_SOLO, **(sellada.get("contenido") or {})}       # historicas sin `modo` = SOLO
        desactivadas = list(sellada.get("desactivadas") or [])
        resto = all(a["tabla"] == TABLA_CLASIFICACIONES and str(a["registro_id"]) in desactivadas
                    for a in auditadas if a is not raiz[0])
        if sellada.get("operacion") == OP_CLAS_DESACTIVAR and previo == contenido and resto:
            return desactivadas
    return Rechazo(e.IDENTIDAD_REUTILIZADA)


def desactivar_clasificacion(sesion: SesionMotor, *, clasificacion_id: uuid.UUID, intencion_id: uuid.UUID,
                             row_version: int, modo: str | None = None) -> Resultado | Rechazo:
    """Afecta a TODOS los terceros que la tengan (no es una desasignacion individual): las asignaciones se conservan y
    ningun tercero sube su version (S-04). `modo` omitido = SOLO_SI_SIN_HIJOS_ACTIVOS (S-01/S-11)."""
    modo_pedido = modo
    modo = MODO_SOLO if modo_pedido is None else modo_pedido      # S-11: omitido = SOLO, tambien en el contenido
    if modo not in MODOS_DESACTIVAR:
        return Rechazo(e.ENTRADA_INVALIDA)
    contenido = {"row_version_esperada": row_version, "modo": modo}
    bloquear_intencion_propiedad(sesion, intencion_id)
    repo_ter.tomar_advisory(sesion)                               # S-05: el conjunto se calcula BAJO el advisory
    auditadas = repo_prop.auditorias_de_intencion(sesion, intencion_id)
    sellado = _replay_rama(auditadas, clasificacion_id, contenido)
    if sellado is not None:                                       # D-01: sin bloquear filas, recorrer ni escribir
        return sellado
    actual = repo.clasificacion(sesion, clasificacion_id, bloquear=True)
    if actual is None:
        return Rechazo(e.AGREGADO_NO_ENCONTRADO)
    previo = _replay_desactivar(auditadas, clasificacion_id, contenido)
    if isinstance(previo, Rechazo):
        return previo
    if previo is not False:                                       # S-12: sin recorrer, escribir ni auditar
        return Resultado(dato=_vista_clasificacion(sesion, clasificacion_id), idempotente=True,
                         extra={"desactivadas": previo})
    if actual["row_version"] != row_version:
        return Rechazo(e.VERSION_DESFASADA)
    descendientes = repo.subarbol_clasificacion(sesion, clasificacion_id)          # S-03: sin filtrar `enabled`
    estados = repo.bloquear_clasificaciones(sesion, descendientes)
    activos = [cid for cid in descendientes if estados.get(cid)]
    if modo == MODO_SOLO and activos:
        return Rechazo(e.CLASIFICACION_TIENE_DESCENDIENTES_ACTIVOS)               # S-02
    objetivo = ([clasificacion_id] if actual["enabled"] else []) + activos       # S-13
    if not objetivo and modo == MODO_SOLO:
        return Resultado(dato=actual)                             # SOLO sobre una ya desactivada: como antes, sin rastro
    desactivadas = [str(cid) for cid in objetivo]
    antes_raiz = repo.snapshot_clasificacion(sesion, clasificacion_id)

    def _desactivar_nodo(cid: uuid.UUID) -> None:
        antes = repo.snapshot_clasificacion(sesion, cid)
        repo.actualizar_clasificacion(sesion, cid, {"enabled": False})
        if modo == MODO_RAMA or cid != clasificacion_id:          # D-01: en RAMA la raiz cambiada lleva SU auditoria
            auditar(sesion, cid, operacion=OP_CLAS_DESACTIVAR, motivo=MOTIVOS[OP_CLAS_DESACTIVAR], antes=antes,
                    despues=repo.snapshot_clasificacion(sesion, cid), contenido=contenido,
                    extra={"raiz": str(clasificacion_id)}, tabla=TABLA_CLASIFICACIONES)

    def escribir() -> None:
        for cid in objetivo:
            _desactivar_nodo(cid)
        if modo == MODO_RAMA:                                     # D-01: el ancla, en el mismo savepoint
            _anclar_rama(sesion, clasificacion_id, contenido, desactivadas)
            return
        auditar(sesion, clasificacion_id, operacion=OP_CLAS_DESACTIVAR, motivo=MOTIVOS[OP_CLAS_DESACTIVAR],
                antes=antes_raiz, despues=repo.snapshot_clasificacion(sesion, clasificacion_id), contenido=contenido,
                extra={"desactivadas": desactivadas}, tabla=TABLA_CLASIFICACIONES)       # SOLO: como en 0912K

    rechazo = ejecutar_escritura(sesion, escribir)               # S-04: UN savepoint para nodos y auditorias
    if rechazo is not None:
        return rechazo
    return Resultado(dato=_vista_clasificacion(sesion, clasificacion_id), modificadas=tuple(objetivo),
                     extra={"desactivadas": desactivadas})


def reactivar_clasificacion(sesion: SesionMotor, *, clasificacion_id: uuid.UUID, intencion_id: uuid.UUID,
                            row_version: int) -> Resultado | Rechazo:
    def preparar(actual: dict[str, Any]) -> Rechazo | dict[str, Any]:
        if actual["enabled"]:
            return {"enabled": True}                              # ya activa: sin escritura
        if not _cadena_activa(sesion, actual["parent_id"]):
            return Rechazo(e.CLASIFICACION_ANCESTRO_INACTIVO)     # S-07 (09o D2); sin cascada hacia dentro
        if _hermano_repetido(sesion, actual["parent_id"], actual["nombre"], clasificacion_id):
            return Rechazo(e.CLASIFICACION_NOMBRE_REPETIDO)
        return {"enabled": True}

    return _comando_arbol(sesion, clasificacion_id=clasificacion_id, intencion_id=intencion_id,
                          row_version=row_version, operacion=OP_CLAS_REACTIVAR,
                          contenido={"row_version_esperada": row_version}, preparar=preparar)
