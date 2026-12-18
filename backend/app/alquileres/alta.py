# ============================================================
# GAPTO MOBILE 2027
# Fichero: alta.py
# Ruta: backend/app/alquileres/alta.py
# Descripcion: W1 · Alta de la renta de un contrato y calendario de cobros previstos (contrato F06-04 v0.6.1_E2 §4
#   R-01..R-06b y §5 W1; T5 op 13; paquete RN v1.1 RN-02, RN-03, RN-14). API DE INTEGRACION, PENDIENTE DE
#   CONSOLIDACION F10; ruta NO expuesta (ver app/alquileres/__init__.py).
#   UNA UdT (la de la ruta), en este orden (E2 §5 W1 [v0.4], D-7q-24 a):
#     1. advisory CATEGORIAS (categorias.servicio.tomar_advisory_del_catalogo);
#     2. marca ALQUILER si es la primera renta (categorias.servicio.marcar_alquiler, comando nominal de RN-14);
#     3. lock del CONTRATO (FOR NO KEY UPDATE, nivel 6 de contratos) SIN lock de propiedad: W1 no usa el preludio
#        `abrir` de app.contratos (que toma propiedad). Asi no hay ciclo con C-SRV-01/02 (propiedad -> categoria FS)
#        ni con los writers de contratos (propiedad -> contrato), y el contrato es el prefijo del orden de W5/W6/GR
#        (contrato -> periodos -> regla -> prevision). Duda D-M2-B1-01 dispuesta asi (handoff B1);
#     (replay por intencion justo tras el advisory y ANTES de la marca: la marca audita con el mismo request_id;
#      dos W1 del mismo owner, y por tanto dos reintentos de la misma intencion, se serializan en ese advisory)
#     4. validaciones bajo el lock: R-01 (RENTA_YA_EXISTE),
#        FORMALIZADO sin fin real, R-05 (FIN_DE_CONTRATO_REQUERIDO), R-06b (FIN_PREVISTO_NO_ADMITIDO);
#     5. crear_regla (entidad_origen_id = contrato, mismo owner) con su primera version;
#     6. contratos.regla_renta_id = regla (alquileres.repositorio, unico escritor; solo de NULL);
#     7. excepciones del primer mes (inicio el 15) y del ultimo (fin el 15) ANTES de generar (R-03, E0-01);
#     8. generar_calendario desde el mes de R-04 (mes en curso en la zona del owner, o el del inicio si es
#        posterior) hasta R-05;
#     9. verificacion del estado resultante (numero de previsiones, fechas e importes); si no cuadra, ROLLBACK.
#   Composicion: ReglasService y PrevisionesService adscritos a la MISMA transaccion (UnidadDeTrabajoAdscrita).
#   Atomicidad: todo dentro de un savepoint de comando; cualquier rechazo despues de la primera escritura (marca)
#   deshace el savepoint entero (0 filas: ni marca ni regla huerfana).
#   Identidad: uuid5 deterministas a partir de la intencion (regla, version, excepciones y previsiones); replay
#   identico -> mismo resultado sin escrituras; misma intencion con otro contenido -> IDENTIDAD_REUTILIZADA.
#   Efectos: 1 regla, N previsiones ABIERTAS, 0 hechos, 0 movimientos, 0 posiciones (IC-1).
# Version: 0.1.0 (F06-04a M2 B1, mandato 56f7f138…)
#   0.1.1 F06-04a M2 B1-fix (decision 2026-12-03u): la regla de renta es presupuestable (las rentas cuentan).
# ============================================================

from __future__ import annotations

import calendar
import datetime as dt
import decimal
import json
import uuid
from dataclasses import dataclass, field
from typing import Any

from app.alquileres import errores as e
from app.alquileres import repositorio as repo_alq
from app.categorias import lecturas as lect_cat
from app.categorias import servicio as serv_cat
from app.comun.fecha_funcional import Reloj, hoy_owner, reloj_sistema
from app.contratos import base as base_con
from app.contratos import repositorio as repo_con
from app.core.contexto import ContextoOperacion
from app.core.modelos_prevision import (CALENDARIO, FECHA_ANCLA, IMPORTE_FIJO, MENSUAL, Cadencia, DatosExcepcion,
                                        DatosRegla, DatosVersionRegla)
from app.core.unidad_adscrita import UnidadDeTrabajoAdscrita
from app.core.unidad_trabajo import SesionMotor
from app.propiedades import repositorio as repo_prop
from app.services.previsiones_service import PrevisionesService
from app.services.reglas_service import ReglasService

D = decimal.Decimal
CENTIMO = D("0.01")
OPERACION = "ALTA_RENTA"
MOTIVO = "F06-04a W1 ALTA_RENTA"
#: Espacio de nombres FIJO de las identidades deterministas de W1 (no cambia nunca).
NS_W1 = uuid.UUID("6f0b2d8e-4a1c-5e7b-9c3d-04a0a1b2c3d4")


@dataclass(frozen=True)
class MarcaAlquiler:
    """Confirmacion de la categoria de alquileres en la primera renta (T5 op 13 (a)).
    `nombre` None: marcar la categoria existente `categoria_id` (con su `row_version`). `nombre`: crear la raiz."""
    categoria_id: uuid.UUID
    nombre: str | None = None
    row_version: int | None = None


@dataclass(frozen=True)
class DatosAltaRenta:
    importe: D
    importe_medio_mes: D | None = None          # R-03: editable; None = renta / 2 exacta
    categoria_id: uuid.UUID | None = None        # categoria de la renta dentro de la rama (None = la raiz)
    marca: MarcaAlquiler | None = None


@dataclass(frozen=True)
class Rechazo:
    codigo: str
    detalle: dict[str, Any] | None = None


@dataclass(frozen=True)
class ResultadoAlta:
    contrato_id: uuid.UUID
    regla_id: uuid.UUID
    previsiones: tuple[dict[str, Any], ...]
    idempotente: bool = False
    categoria_marcada: uuid.UUID | None = None
    modificadas: tuple[uuid.UUID, ...] = field(default_factory=tuple)


class _Abortar(Exception):
    def __init__(self, rechazo: Rechazo) -> None:
        super().__init__(rechazo.codigo)
        self.rechazo = rechazo


# ------------------------------------------------------------------ identidades y calendario
def identidad(intencion_id: uuid.UUID, clave: str) -> uuid.UUID:
    return uuid.uuid5(NS_W1, f"{intencion_id}|{clave}")


def _primero(f: dt.date) -> dt.date:
    return f.replace(day=1)


def _es_fin_de_mes(f: dt.date) -> bool:
    return f.day == calendar.monthrange(f.year, f.month)[1]


def _meses(desde: dt.date, hasta: dt.date) -> list[dt.date]:
    """Dias 1 de cada mes desde `desde` (dia 1) hasta el mes de `hasta`, ambos incluidos."""
    salida, f = [], _primero(desde)
    while f <= hasta:
        salida.append(f)
        f = (f.replace(day=28) + dt.timedelta(days=4)).replace(day=1)
    return salida


def _texto(v: Any) -> Any:
    if isinstance(v, (uuid.UUID, dt.date, D)):
        return str(v)
    return v


def contenido_canonico(datos: DatosAltaRenta) -> dict[str, Any]:
    marca = None if datos.marca is None else {
        "categoria_id": _texto(datos.marca.categoria_id), "nombre": datos.marca.nombre,
        "row_version": datos.marca.row_version}
    return {"importe": _texto(datos.importe), "importe_medio_mes": _texto(datos.importe_medio_mes),
            "categoria_id": _texto(datos.categoria_id), "marca": marca}


def _replay(sesion: SesionMotor, intencion_id: uuid.UUID, contrato_id: uuid.UUID,
            contenido: dict[str, Any]) -> bool | Rechazo:
    """True = reintento identico; False = intencion nueva; Rechazo = la intencion ya se uso con otro contenido."""
    auditadas = repo_prop.auditorias_de_intencion(sesion, intencion_id)
    if not auditadas:
        return False
    for a in auditadas:
        if a["tabla"] == base_con.TABLA and a["registro_id"] == contrato_id:
            sellada = (json.loads(a["despues"]) or {}).get("intencion") or {}
            if sellada.get("operacion") == OPERACION and sellada.get("contenido") == contenido:
                return True
    return Rechazo(e.IDENTIDAD_REUTILIZADA)


def _vista(sesion: SesionMotor, contrato_id: uuid.UUID, regla_id: uuid.UUID, **kw) -> ResultadoAlta:
    filas = repo_alq.previsiones_de_regla(sesion, regla_id)
    return ResultadoAlta(contrato_id=contrato_id, regla_id=regla_id, previsiones=tuple(
        {"fecha_objetivo": f[0], "fecha_esperada": f[1], "importe": f[2], "estado": f[3]} for f in filas), **kw)


# ------------------------------------------------------------------ W1
def alta_renta(sesion: SesionMotor, contexto: ContextoOperacion, *, contrato_id: uuid.UUID, intencion_id: uuid.UUID,
               datos: DatosAltaRenta, reloj: Reloj = reloj_sistema) -> ResultadoAlta | Rechazo:
    try:
        with sesion.conexion.transaction():                  # savepoint de comando: todo o nada
            r = _alta(sesion, contexto, contrato_id=contrato_id, intencion_id=intencion_id, datos=datos,
                      reloj=reloj)
            if isinstance(r, Rechazo):
                raise _Abortar(r)
            return r
    except _Abortar as abortado:
        return abortado.rechazo


def _alta(sesion: SesionMotor, contexto: ContextoOperacion, *, contrato_id: uuid.UUID, intencion_id: uuid.UUID,
          datos: DatosAltaRenta, reloj: Reloj) -> ResultadoAlta | Rechazo:
    if datos.importe is None or datos.importe <= 0 or datos.importe != datos.importe.quantize(CENTIMO):
        return Rechazo(e.ENTRADA_INVALIDA)
    if datos.importe_medio_mes is not None and (
            datos.importe_medio_mes <= 0 or datos.importe_medio_mes != datos.importe_medio_mes.quantize(CENTIMO)):
        return Rechazo(e.ENTRADA_INVALIDA)
    contenido = contenido_canonico(datos)

    # 1. advisory CATEGORIAS (lo primero) y 2. marca ALQUILER si es la primera renta.
    serv_cat.tomar_advisory_del_catalogo(sesion)
    regla_id = identidad(intencion_id, "regla")
    previo = _replay(sesion, intencion_id, contrato_id, contenido)
    if previo is True:
        return _vista(sesion, contrato_id, regla_id, idempotente=True)
    if isinstance(previo, Rechazo):
        return previo
    marcada: uuid.UUID | None = None
    if datos.marca is not None:
        m = serv_cat.marcar_alquiler(sesion, categoria_id=datos.marca.categoria_id, nombre=datos.marca.nombre,
                                     row_version=datos.marca.row_version)
        if isinstance(m, serv_cat.Rechazo):
            return Rechazo(m.codigo, m.detalle)
        marcada = m.categoria["id"]
    raiz = lect_cat.raiz_alquiler(sesion)
    if raiz is None:
        return Rechazo(e.MARCA_ALQUILER_REQUERIDA)
    categoria_id = datos.categoria_id or raiz["id"]
    if not lect_cat.categoria_admite_renta(sesion, categoria_id):
        return Rechazo(e.CATEGORIA_FUERA_DE_RAMA)

    # 3. lock del contrato (sin propiedad) y 4. validaciones bajo el lock.
    c = repo_con.contrato(sesion, contrato_id, bloquear=True)
    if c is None:
        return Rechazo(e.AGREGADO_NO_ENCONTRADO)
    if c["estado_documental"] != "FORMALIZADO" or c["fecha_fin_real"] is not None:
        return Rechazo(e.CONTRATO_NO_VIGENTE)
    if c["regla_renta_id"] is not None:
        return Rechazo(e.RENTA_YA_EXISTE)                                       # R-01 bajo el lock (G-REN-01)
    fin: dt.date | None = c["fecha_fin_prevista"]
    if fin is None:
        return Rechazo(e.FIN_DE_CONTRATO_REQUERIDO)                             # R-05
    if not (_es_fin_de_mes(fin) or fin.day == 15):
        return Rechazo(e.FIN_PREVISTO_NO_ADMITIDO)                              # R-06b
    inicio: dt.date | None = c["fecha_inicio"]
    hoy = hoy_owner(sesion, reloj)                                              # R-04: zona del owner (G-REN-04b)
    desde = _primero(hoy)
    if inicio is not None and _primero(inicio) > desde:
        desde = _primero(inicio)
    if fin < desde:
        return Rechazo(e.FIN_PREVISTO_NO_ADMITIDO)
    primer_mes_parcial = inicio is not None and _primero(inicio) == desde and inicio.day != 1
    if primer_mes_parcial and inicio.day != 15:
        return Rechazo(e.INICIO_NO_ADMITIDO)
    ultimo_mes_medio = fin.day == 15
    medio = datos.importe_medio_mes
    if (primer_mes_parcial or ultimo_mes_medio) and medio is None:
        mitad = datos.importe / 2
        if mitad != mitad.quantize(CENTIMO):
            return Rechazo(e.MEDIO_MES_SIN_PROPUESTA)                           # O-REN-20
        medio = mitad.quantize(CENTIMO)
    meses = _meses(desde, fin)
    if primer_mes_parcial and ultimo_mes_medio and _primero(inicio) == _primero(fin):
        return Rechazo(e.FIN_PREVISTO_NO_ADMITIDO)                              # medio mes al inicio y al fin del mismo mes

    # 5. regla con su primera version (mismo owner; entidad_origen_id = contrato).
    unidad = UnidadDeTrabajoAdscrita(sesion)
    reglas, previsiones = ReglasService(unidad), PrevisionesService(unidad)
    version_desde = _primero(inicio) if inicio is not None and _primero(inicio) <= desde else desde
    version = DatosVersionRegla(
        version_id=identidad(intencion_id, "version"), vigente_desde=version_desde, vigente_hasta=None,
        tipo_hecho_codigo="INGRESO", flujo_tesoreria_esperado="ENTRADA", moneda="EUR", fecha_modo=FECHA_ANCLA,
        importe_modo=IMPORTE_FIJO, presupuestable=True, cadencia=Cadencia(MENSUAL, 1, CALENDARIO),
        categoria_id=categoria_id, importe_fijo=datos.importe)
    creada = reglas.crear_regla(contexto, DatosRegla(regla_id=regla_id, nombre=f"Renta · {c['nombre']}",
                                                     entidad_origen_id=contrato_id), version)
    row_version = creada.regla_row_version

    # 6. regla_renta_id (solo de NULL) y auditoria de la raiz con la intencion sellada.
    antes = repo_con.snapshot_contrato(sesion, contrato_id)
    if not repo_alq.asignar_regla_renta(sesion, contrato_id, regla_id):
        raise RuntimeError("W1: regla_renta_id dejo de ser NULL bajo el lock del contrato")
    repo_con.subir_version(sesion, contrato_id)
    base_con.auditar(sesion, contrato_id, operacion=OPERACION, motivo=MOTIVO, antes=antes,
                     despues=repo_con.snapshot_contrato(sesion, contrato_id), contenido=contenido,
                     extra={"regla_id": str(regla_id)})

    # 7. excepciones del primer y del ultimo mes ANTES de generar (R-03; E0-01).
    if primer_mes_parcial:
        r = reglas.registrar_excepcion(contexto, regla_id=regla_id, regla_row_version_esperada=row_version,
                                       excepcion=DatosExcepcion(
                                           excepcion_id=identidad(intencion_id, f"excepcion|{desde}"),
                                           fecha_objetivo=desde, importe_override=medio, fecha_override=inicio,
                                           motivo="Inicio el 15: medio mes (R-03)"))
        row_version = r.regla_row_version
    if ultimo_mes_medio:
        reglas.registrar_excepcion(contexto, regla_id=regla_id, regla_row_version_esperada=row_version,
                                   excepcion=DatosExcepcion(
                                       excepcion_id=identidad(intencion_id, f"excepcion|{_primero(fin)}"),
                                       fecha_objetivo=_primero(fin), importe_override=medio,
                                       motivo="Ultimo dia el 15: medio mes (R-06, R-06b)"))

    # 8. calendario desde el mes de R-04 hasta R-05.
    previsiones.generar_calendario(
        contexto, regla_id=regla_id, uuids_por_objetivo={f: identidad(intencion_id, f"prevision|{f}") for f in meses},
        hasta_fecha=fin, desde_fecha=desde)

    # 9. verificacion del estado resultante dentro de la UdT.
    esperado = []
    for f in meses:
        importe, fecha = datos.importe, f
        if primer_mes_parcial and f == desde:
            importe, fecha = medio, inicio
        if ultimo_mes_medio and f == _primero(fin):
            importe = medio
        esperado.append((f, fecha, importe.quantize(D("0.0001")), "ABIERTA"))
    obtenido = [(f[0], f[1], D(f[2]).quantize(D("0.0001")), f[3]) for f in repo_alq.previsiones_de_regla(sesion, regla_id)]
    if obtenido != esperado:
        raise RuntimeError("W1: el calendario generado no cuadra con el esperado (paso 8); ROLLBACK")
    return _vista(sesion, contrato_id, regla_id, categoria_marcada=marcada, modificadas=(contrato_id, regla_id))
