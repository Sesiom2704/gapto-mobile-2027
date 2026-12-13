# ============================================================
# GAPTO MOBILE 2027
# Fichero: dto_prevision.py
# Ruta: backend/app/api/dto_prevision.py
# Descripcion: DTO de F05-06 M5 · Confirmacion de previsiones (F05 §59
#   F05-D044; D-M5-03..07, D-M5-15; lamina PREV v0.2 y HOME-01 v0.4). API DE
#   INTEGRACION F05, PENDIENTE DE CONSOLIDACION F10.
#
#   WHITELIST PROPIA (AJ de Q1): cada modelo enumera sus campos con
#   `extra="forbid"`, independiente de lo que exporten lecturas.py o el motor.
#   Ninguna entrada crea, cancela, corrige, retira ni recalcula previsiones.
#
#   - BloquePrevision: viaja OPCIONAL en gasto, ingreso, transferencia y gasto
#     compartido. `marcar_realizada` es OBLIGATORIO y estricto, sin defecto
#     (falta o no booleano -> 422; D-M5-04).
#   - IntencionVincular («Ya lo registre», OP-17 suelto): `importe_a_vincular`
#     es el que el usuario vio en la confirmacion (AJ-M5-DEC-05).
#   - IntencionOmitir («No hubo este mes»): motivo opcional.
#   Estos tres no dependen de dto_registro ni de dto_vs01 (que los importan).
# Version: 0.1.0 (F05-06 M5 §A3-§A5)
# Version: 0.2.0 (F05-06 M5-B; F05-D047 §61.1; F04-D065): IntencionDarPorCubierta y
#   IntencionReabrir (motivo obligatorio en el motor; reabrir con la version
#   del sucesor RODANTE cuando la lectura lo devuelve) y ResultadoTransicion.
#   El detalle anade `pendiente` (esperado - registrado ACTIVO, con signo;
#   derivado, nunca persistido), `recalculable` (Q4, informativo: la UI no lo
#   ofrece), `sucesor` (id y row_version del sucesor RODANTE ABIERTO) y las
#   acciones `dar_por_cubierta` y `reabrir`.
# Version: 0.3.0 (F05-06 M5-B v1.1): PendientesPrevisiones anade
#   `resueltas_mes` (ResueltasMes: desde, hasta, n y FilaResuelta con su
#   estado derivado, `resuelta_el` y `resuelta_por` AUDITORIA u OBJETIVO).
#   Campo aparte: no suma a `n` ni a «Por pagar» / «Por cobrar».
# Version: 0.4.0 (F06 T3-F06 · F04-R-HIP, subhito F05; D-08): `AccionConCodigo`
#   (Accion + `codigo`, PREVISION_DE_CUOTA) solo en la prevision de una cuota;
#   las demas acciones se serializan como antes, sin `codigo` (byte a byte).
#   `CandidatosCuota` (lote 42, firma del STOP n.º 2): candidatos de la prevision
#   de una cuota con `codigo` PREVISION_DE_CUOTA; los demas, sin cambio.
# Version: 0.5.0 (F06 T3-F06 bloque 2 F06-01H; literal F05 Q3-Hd v1.1): Q3-S1: FilaPrevisionCuota/FilaResueltaCuota con codigo aditivo; las demas filas sin la clave.
# Version: 0.6.0 (F06 T4 · D-C7-10, mandato 7041970a…; Q3-Hd v1.2 candidato): FilaPrevisionCuota (solo listas de
#   Inicio y Pendientes) gana el bloque `cuota` (BloqueCuota) despues de `codigo`. FilaResueltaCuota y las filas
#   ordinarias no cambian (extra="forbid" intacto).
# Version: 0.7.0 (F06 TU-F06 B7 · UXF C1 · P11; contrato C1 v0.9 §4 C1-S1, §5.1, §14.1, §14.4; RN-1/RN-2):
#   `DetallePrevision` pasa a ser la union estricta de dos variantes, como las filas de lista: la ORDINARIA
#   (`DetallePrevisionOrdinaria`, el modelo de siempre, byte a byte, sin `cuota_ref` ni `pagar_cuota`) y la de una
#   CUOTA (`DetallePrevisionCuota`: las seis acciones genericas igual, mas la accion de navegacion `pagar_cuota`
#   {disponible, motivo, codigo} y el bloque `cuota_ref`, posiblemente null). Con extra="forbid" solo una de las
#   dos valida. RootModel conserva `model_validate`/`model_dump` para `_ampliar_rentas` (app.py sin cambios).
# ============================================================

from __future__ import annotations

import datetime as dt
import decimal
import uuid
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, RootModel, StrictBool, field_validator

LONGITUD_MOTIVO = 200


class _Estricto(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class BloquePrevision(_Estricto):
    """Registro desde la prevision (OP-22 u OP-10 + OP-17)."""

    prevision_id: uuid.UUID
    row_version: int = Field(ge=1)
    marcar_realizada: StrictBool  # sin defecto: siempre una decision explicita


class IntencionVincular(_Estricto):
    intencion_id: uuid.UUID  # = vinculo_id (D-M5-06)
    row_version: int = Field(ge=1)
    hecho_id: uuid.UUID
    importe_a_vincular: decimal.Decimal = Field(gt=0, max_digits=18, decimal_places=4)
    marcar_realizada: StrictBool


class IntencionDarPorCubierta(_Estricto):
    intencion_id: uuid.UUID  # solo para el uuid del sucesor RODANTE (sin replay de exito, como omitir)
    row_version: int = Field(ge=1)
    motivo: str | None = Field(default=None, max_length=LONGITUD_MOTIVO)  # obligatorio: lo exige el motor

    @field_validator("motivo", mode="before")
    @classmethod
    def _motivo(cls, valor):
        if isinstance(valor, str):
            return valor.strip() or None
        return valor


class IntencionReabrir(_Estricto):
    intencion_id: uuid.UUID
    row_version: int = Field(ge=1)
    motivo: str | None = Field(default=None, max_length=LONGITUD_MOTIVO)  # obligatorio: lo exige el motor
    sucesor_row_version: int | None = Field(default=None, ge=1)

    @field_validator("motivo", mode="before")
    @classmethod
    def _motivo(cls, valor):
        if isinstance(valor, str):
            return valor.strip() or None
        return valor


class IntencionOmitir(_Estricto):
    intencion_id: uuid.UUID  # solo para el uuid del sucesor RODANTE (no hay replay de exito)
    row_version: int = Field(ge=1)
    motivo: str | None = Field(default=None, max_length=LONGITUD_MOTIVO)

    @field_validator("motivo", mode="before")
    @classmethod
    def _motivo(cls, valor):
        if isinstance(valor, str):
            return valor.strip() or None
        return valor


# ------------------------------------------------------------------ lecturas
Tipo = Literal["GASTO", "INGRESO", "TRANSFERENCIA"]
Naturaleza = Literal["POR_PAGAR", "POR_COBRAR", "ENTRE_CUENTAS"]


class Ref(_Estricto):
    id: uuid.UUID
    nombre: str


class RefCategoria(_Estricto):
    id: uuid.UUID
    nombre: str
    ruta: str


class FilaPrevision(_Estricto):
    id: uuid.UUID
    row_version: int
    estado: str
    tipo: str
    naturaleza: Naturaleza | None
    concepto: str
    tercero: Ref | None
    categoria: RefCategoria | None
    fecha_desde: dt.date | None
    fecha_hasta: dt.date | None
    moneda: str
    importe_esperado: str | None  # None = «Desconocido», nunca 0
    cubierto: str
    queda: str | None
    desviacion: str | None
    con_realidad: bool
    pagos: int
    vencida: bool
    cuenta_salida: Ref | None
    cuenta_entrada: Ref | None
    origen: Literal["MANUAL", "REGLA", "V3"]
    presupuestable: bool  # propuesta «De la prevision» del registro


class ParteCuota(_Estricto):
    actor_id: uuid.UUID
    porcentaje: str


class BloqueCuota(_Estricto):
    """D-C7-10 (§2.3): datos del gesto «Pagado» de la cuota, calculados en el servidor (hipotecas.swipe_cuota).
    El gesto se ofrece solo con `swipe_disponible` y `sin_dudas`; el pago lo decide W-HIP-02 con sus guardas."""
    financiacion_id: uuid.UUID | None
    numero: int | None
    financiacion_row_version: int | None
    fecha_vencimiento: dt.date | None
    cuenta_cargo: Ref | None
    propuesta_atribucion: list[ParteCuota] | None
    swipe_disponible: bool
    sin_dudas: bool


class FilaPrevisionCuota(FilaPrevision):
    """F06-01H (literal F05 Q3-Hd, Q3-S1): fila de la prevision de una cuota, con la marca aditiva `codigo`.
    Las demas filas validan como FilaPrevision (extra="forbid") y no llevan la clave (sin `codigo: null`).
    D-C7-10: en Inicio y Pendientes lleva ademas el bloque `cuota`."""
    codigo: Literal["PREVISION_DE_CUOTA"]
    cuota: BloqueCuota


#: Fila de lista: la de cuota o la ordinaria (solo una de las dos valida con extra="forbid").
FilaLista = FilaPrevisionCuota | FilaPrevision


class RequiereAtencion(_Estricto):
    n: int
    primeras: list[FilaLista]


class InicioPrevisiones(_Estricto):
    hoy: dt.date
    requiere_atencion: RequiereAtencion
    proximos: list[FilaLista]
    aviso: str


class ImportePorNaturaleza(_Estricto):
    importe: str | None  # None si todas tienen el esperado desconocido (nunca 0)
    n: int
    desconocidos: int


class Secciones(_Estricto):
    vencidas: list[FilaLista]
    con_pago_parcial: list[FilaLista]
    sin_fecha: list[FilaLista]


class FilaResuelta(FilaPrevision):
    estado_derivado: str | None
    resuelta_el: dt.date
    resuelta_por: Literal["AUDITORIA", "OBJETIVO"]  # fecha de la transicion o, sin auditoria, la objetivo


class FilaResueltaCuota(FilaResuelta):
    """F06-01H (Q3-S1): fila resuelta de la prevision de una cuota, con la marca aditiva."""
    codigo: Literal["PREVISION_DE_CUOTA"]


class ResueltasMes(_Estricto):
    desde: dt.date
    hasta: dt.date
    n: int
    filas: list[FilaResueltaCuota | FilaResuelta]


class PendientesPrevisiones(_Estricto):
    hoy: dt.date
    n: int
    por_pagar: ImportePorNaturaleza
    por_cobrar: ImportePorNaturaleza
    secciones: Secciones
    resueltas_mes: ResueltasMes  # aparte: no suma a n ni a «Por pagar» / «Por cobrar»
    aviso: str


class Accion(_Estricto):
    disponible: bool
    motivo: str | None


class AccionConCodigo(Accion):
    """F04-R-HIP S7/S10 (D-08): accion no disponible con su codigo (PREVISION_DE_CUOTA). Solo aparece en la
    prevision de una cuota: el resto de respuestas no cambia ni un byte (sin `codigo: null`)."""
    codigo: str


_AccionPrevision = Accion | AccionConCodigo


class Acciones(_Estricto):
    registrar: _AccionPrevision
    ya_lo_registre: _AccionPrevision
    omitir: _AccionPrevision
    swipe: _AccionPrevision
    dar_por_cubierta: _AccionPrevision
    reabrir: _AccionPrevision


class Sucesor(_Estricto):
    id: uuid.UUID
    row_version: int


class VinculoActivo(_Estricto):
    vinculo_id: uuid.UUID
    hecho_id: uuid.UUID
    importe_asignado: str
    fecha_hecho: dt.date
    concepto: str | None
    importe_total: str | None


class DetallePrevisionOrdinaria(FilaPrevision):
    estado_derivado: Literal["REALIZADA_SIN_REALIDAD_ACTIVA", "REQUIERE_REVISION"] | None
    vinculos: list[VinculoActivo]
    acciones: Acciones
    pendiente: str | None
    recalculable: bool
    sucesor: Sucesor | None
    aviso: str


class AccionPagarCuota(_Estricto):
    """C1 (RN-1): accion de NAVEGACION a W-HIP-02 (`PagarCuotaScreen`); no registra, no vincula ni omite.
    `codigo` es null solo cuando esta disponible."""
    disponible: bool
    motivo: str | None
    codigo: str | None


class AccionesCuota(Acciones):
    pagar_cuota: AccionPagarCuota


class CuotaRef(_Estricto):
    """C1 §14.1: identidad inequivoca de la cuota (una fila, HIPOTECA, una propiedad)."""
    financiacion_id: uuid.UUID
    numero_cuota: int
    vencimiento_cuota: dt.date
    numero_cuotas: int
    propiedad_id: uuid.UUID
    financiacion_row_version: int
    primera_no_realizada: int | None
    vencimiento_primera_no_realizada: dt.date | None


class DetallePrevisionCuota(DetallePrevisionOrdinaria):
    """C1 §14.4: toda prevision CLASIFICADA como cuota lleva `pagar_cuota` y `cuota_ref` (posiblemente null)."""
    acciones: AccionesCuota
    cuota_ref: CuotaRef | None


class DetallePrevision(RootModel[DetallePrevisionCuota | DetallePrevisionOrdinaria]):
    """Detalle de una prevision: la variante de cuota o la ordinaria (solo una valida con extra="forbid")."""


class Candidato(_Estricto):
    hecho_id: uuid.UUID
    fecha_hecho: dt.date
    concepto: str | None
    tercero: str | None
    categoria: str | None
    cuenta: str | None
    importe_total: str
    porcion_disponible: str  # lo que se vinculara (toda la porcion libre)


class CandidatosPrevision(_Estricto):
    prevision_id: uuid.UUID
    ampliado: bool
    ventana_dias: int
    mensaje: str | None
    candidatos: list[Candidato]
    aviso: str


class CandidatosCuota(CandidatosPrevision):
    """F04-R-HIP S7 (D-08; firma del STOP n.º 2): candidatos de la prevision de una cuota: lista vacia con
    `codigo` PREVISION_DE_CUOTA. El resto de respuestas no cambia (sin `codigo: null`)."""
    codigo: str


# ------------------------------------------------------------------ resultados de escritura
class ResultadoVinculo(_Estricto):
    intencion_id: uuid.UUID
    prevision_id: uuid.UUID
    hecho_id: uuid.UUID
    importe_vinculado: str
    estado: str
    row_version: int
    idempotente: bool
    aviso: str


class ResultadoTransicion(_Estricto):
    intencion_id: uuid.UUID
    prevision_id: uuid.UUID
    estado: str
    row_version: int
    aviso: str


class ResultadoOmitir(_Estricto):
    intencion_id: uuid.UUID
    prevision_id: uuid.UUID
    estado: str
    row_version: int
    aviso: str
