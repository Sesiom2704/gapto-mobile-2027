# ============================================================
# GAPTO MOBILE 2027
# Fichero: perdon.py
# Ruta: backend/app/alquileres/perdon.py
# Descripcion: W4 · «Perdonar lo que falta» de una renta (contrato F06-04 v0.6.1_E2 §4 R-12 y §5 W4 [v0.4] AJ-DIS03-08,
#   [v0.5] AJ-VER03-03; paquete RN v1.1 RN-04, RN-04b y §6 E-2; A2-04). API DE INTEGRACION, PENDIENTE DE
#   CONSOLIDACION F10; ruta NO expuesta (ver app/alquileres/__init__.py).
#   Frontera nominal de RN-17 (A2-04): app.alquileres.perdon -> PrevisionesService.omitir_renta /
#   dar_por_realizada_renta. Es el UNICO consumidor de esas dos entradas.
#   Dos ramas (las dos se ven como «Perdonado»; motivo obligatorio en las dos):
#     (1) con al menos un cobro ACTIVO -> REALIZADA por menos (RN-04, `dar_por_realizada_renta`): el esperado y la
#         realidad se conservan; solo con pendiente positivo (comprobado bajo el lock de la prevision en la entrada de
#         renta). Nunca REALIZADA con 0 hechos.
#     (2) sin ningun cobro ACTIVO -> OMITIDA con motivo (RN-04b, `omitir_renta`). Nunca OMITIDA con hechos activos.
#   La rama se elige con una lectura SIN lock; la vinculante la repite el servicio bajo regla FU -> prevision FU
#   (`_terminar` exige 0 hechos activos y `_dar_por_realizada` al menos 1): un cobro concurrente que cambie la rama
#   hace fallar el perdon (estado o version), nunca lo convierte en la otra transicion (E-2, cobro ∥ perdon en B9).
#   En las dos: 0 hechos, 0 movimientos, 0 posiciones y ningun ingreso por lo perdonado.
#   Identidad: la intencion es el request_id de la UdT (auditoria). Locks: 0 advisory por raiz de la intencion (el de
#   OP-22, reentrante y sin nada retenido antes) -> replay por la auditoria de la intencion -> regla FU -> prevision FU
#   (dentro del servicio). Replay identico (misma prevision y mismo motivo) -> estado actual, idempotente, sin
#   escrituras; misma intencion con otro contenido -> IDENTIDAD_REUTILIZADA_CON_OTRA_INTENCION.
#   No lee ni escribe repositorios de previsiones: la prevision se lee con SQL propio (alquileres.repositorio).
# Version: 0.1.0 (F06-04a M2 B4, mandato 56f7f138…)
# ============================================================

from __future__ import annotations

import json
import uuid
from dataclasses import dataclass
from typing import Any

from app.alquileres import errores as e
from app.alquileres import repositorio as repo_alq
from app.core.contexto import ContextoOperacion
from app.core.unidad_adscrita import UnidadDeTrabajoAdscrita
from app.core.unidad_trabajo import SesionMotor
from app.propiedades import repositorio as repo_prop
from app.repositories import compuesto_repository as repo_comp
from app.services.previsiones_service import IdentidadRenta, PrevisionesService

TABLA_PREVISIONES = "previsiones"
RAMA_REALIZADA = "REALIZADA_POR_MENOS"      # RN-04
RAMA_OMITIDA = "OMITIDA"                    # RN-04b


@dataclass(frozen=True)
class DatosPerdon:
    contrato_id: uuid.UUID
    prevision_id: uuid.UUID
    prevision_row_version: int
    motivo: str | None


@dataclass(frozen=True)
class Rechazo:
    codigo: str
    detalle: dict[str, Any] | None = None


@dataclass(frozen=True)
class ResultadoPerdon:
    prevision_id: uuid.UUID
    estado: str
    idempotente: bool


def _replay(sesion: SesionMotor, intencion_id: uuid.UUID, d: DatosPerdon) -> bool | Rechazo:
    """True = reintento identico; False = intencion nueva; Rechazo = la intencion ya se uso con otro contenido."""
    auditadas = repo_prop.auditorias_de_intencion(sesion, intencion_id)
    if not auditadas:
        return False
    for a in auditadas:
        if a["tabla"] == TABLA_PREVISIONES and a["registro_id"] == d.prevision_id:
            despues = json.loads(a["despues"] or "{}")
            m = d.motivo.strip()
            # El motivo queda en la auditoria de la transicion: tal cual (omitir) o con el prefijo de F04-D065.
            if despues.get("estado") in ("REALIZADA", "OMITIDA") and a["motivo"] in (
                    m, f"realizacion sin realidad nueva: {m}"):
                return True
    return Rechazo(e.IDENTIDAD_REUTILIZADA)


def perdonar(sesion: SesionMotor, contexto: ContextoOperacion, *, intencion_id: uuid.UUID,
             datos: DatosPerdon) -> ResultadoPerdon | Rechazo:
    d = datos
    if not (d.motivo or "").strip():
        return Rechazo(e.MOTIVO_AUSENTE)                                    # R-12: motivo obligatorio (O-REN-09/09b)
    repo_comp.tomar_advisory_raiz(sesion, intencion_id)                     # serializa los envios de la intencion
    previo = _replay(sesion, intencion_id, d)
    if isinstance(previo, Rechazo):
        return previo
    p = repo_alq.prevision_a_cobrar(sesion, d.prevision_id)
    if p is None or repo_alq.contrato_existe(sesion, d.contrato_id) is False:
        return Rechazo(e.AGREGADO_NO_ENCONTRADO)
    if previo is True:
        return ResultadoPerdon(prevision_id=d.prevision_id, estado=p["estado"], idempotente=True)
    renta = IdentidadRenta(contrato_id=d.contrato_id, regla_id=p["regla_id"])
    servicio = PrevisionesService(UnidadDeTrabajoAdscrita(sesion))
    motivo = d.motivo.strip()
    if p["hechos_activos"] > 0:                                             # RN-04: con cobro activo
        r = servicio.dar_por_realizada_renta(contexto, renta=renta, prevision_id=d.prevision_id,
                                             row_version_esperada=d.prevision_row_version, motivo=motivo)
    else:                                                                   # RN-04b: sin ningun cobro
        r = servicio.omitir_renta(contexto, renta=renta, prevision_id=d.prevision_id,
                                  row_version_esperada=d.prevision_row_version, motivo=motivo)
    return ResultadoPerdon(prevision_id=d.prevision_id, estado=r.estado, idempotente=False)
