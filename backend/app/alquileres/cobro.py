# ============================================================
# GAPTO MOBILE 2027
# Fichero: cobro.py
# Ruta: backend/app/alquileres/cobro.py
# Descripcion: W2 y W3 · Cobro de una renta (contrato F06-04 v0.6.1_E2 §4 R-07..R-11 y §5 W2/W3; T5 v1.1 ops 1 y 2;
#   paquete RN v1.1 RN-05b, RN-09, RN-17; A2-04). API DE INTEGRACION, PENDIENTE DE CONSOLIDACION F10; ruta NO
#   expuesta (ver app/alquileres/__init__.py).
#   Frontera nominal de RN-17 (A2-04): app.alquileres.cobro -> HechosCompuestosService.registrar_hecho_compuesto_renta
#   (OP-22) -> PrevisionesService.vincular_realidad_renta (OP-17). Es el UNICO consumidor de esa composicion.
#   W2 (cuenta compartida): las DOS igualdades del conjunto completo {(actor, porcentaje)} en decimal canonico, sin
#     tolerancia (RN-05b; T5 op 1 (a) 3, 7 y 8): vivienda en la fecha del cobro = cuenta en la fecha del cobro
#     (CUENTA_REPARTO_DISTINTO) y vivienda en el PERIODO de la renta = cuenta en la fecha del cobro
#     (REPARTO_PERIODO_DISTINTO). 0 posiciones. El DTO no declara obligaciones.
#   W3 (cuenta solo del usuario: una participacion vigente, del actor self, al 100 % en la fecha del cobro): una
#     OBLIGACION_PAGO (efecto DEUDA) por CADA cotitular del periodo cuya parte, segun R-10, sea estrictamente
#     positiva (R-09, R-10b); contraparte = el actor cotitular del periodo; identidad uuid5(intencion, actor). El DTO
#     las declara y el servidor las recalcula y exige igualdad exacta (OBLIGACION_COTITULAR_REQUERIDA; P-4).
#   Las dos: 1 hecho INGRESO por lo cobrado con fecha = fecha del cobro (D-REN-06), `presupuestable = true` explicito
#     (decision 2026-12-03u, B1-fix punto 3; la obligacion es un efecto DEUDA, que nunca es naturaleza
#     presupuestable: IC-2); 1 efecto INGRESO con la categoria de la version de la regla de la prevision, atribuido
#     por la titularidad de la vivienda en la FECHA OBJETIVO de la prevision (`fecha_esperada_desde`: el 15 en un
#     medio mes; R-07, AJ-VER03-01) con `repartir()` SIN modificarlo (R-10) y sin persistir partes de 0,00 (R-10b),
#     con AFECTA_A a la vivienda A NIVEL DE EFECTO (RN-09); 1 movimiento de entrada al 100 % en la cuenta y su
#     conciliacion; 1 `prevision_hechos` (OP-17), REALIZADA si completa el esperado y ABIERTA congelada si no (R-11).
#     La atribucion la calcula el servidor: el DTO no la lleva (R-07; AD2 §9).
#   W3 con participacion propia del 0 % en el periodo de la renta (vivienda DE_OTROS): fuera de 04a, rechazo tipado
#     COBRO_SIN_PARTICIPACION_PROPIA sin ninguna escritura (decision 05c §4, AJ-M2C-06; receptor de una ampliacion
#     futura: arquitectura/F07). Sigue admitido cobrar en una cuenta propia la renta de una vivienda compartida.
#   Locks (orden de C-MEJ-01, certificado; sin aristas nuevas): 0 advisory de la raiz OP-22 -> 1 INVERSIONES ->
#     2 propiedad FOR SHARE -> 3 cuenta FOR NO KEY UPDATE (+ capacidad RECIBIR_INGRESO FOR SHARE) -> relectura de la
#     titularidad de la vivienda y de la cuenta bajo esos locks (G-01-c) -> OP-22 (raiz e INVERSIONES reentrantes,
#     hecho, movimiento, posiciones y, AL FINAL, regla FU -> prevision FU -> GR -> pendiente bajo lock (R-11,
#     G-REN-08b) -> version). El contrato se lee SIN lock (como GR: nunca se bloquea el contrato despues de la regla).
#   Identidad: hecho_id = intencion_id; el resto, uuid5(NS_W2, intencion|rol). Un reintento (la raiz ya existe)
#     compone desde la peticion y la titularidad historica y deja que OP-22 decida (igualdad exacta, F04-D050).
#   No lee ni escribe repositorios de previsiones: la prevision se lee con SQL propio (alquileres.repositorio) y se
#   vincula solo por OP-22 -> OP-17.
# Version: 0.5.0 (S-AUD-1 F2 · B2 · H-06 / STOP-09, AJ-C33-08; contrato tanda A R-A2-04): la igualdad de repartos
#   (conjunto canonico, reparto de la cuenta en la fecha y la igualdad exacta sin filas = nunca) se extrae a
#   app.comun.igualdad_reparto, que tambien usa Saldar. evaluar_cobro la llama en el MISMO punto y orden: mismas
#   comprobaciones, mismos codigos y detalles, mismos locks (las funciones comunes son de solo lectura). W2/W3 no cambian.
# Version: 0.4.0 (F06-04a M3, contrato v0.4 §3): E-M3-01 (SIN_CAPACIDAD de una cuenta propia -> CUENTA_SIN_CAPACIDAD 409)
#   y E-M3-02 (detalle de CUENTA_REPARTO_DISTINTO / REPARTO_PERIODO_DISTINTO con los dos repartos y sus fechas, formado
#   tras autorizar cuenta, contrato y vivienda: alquileres.actores). Los demas codigos, el orden y W1-W6 no cambian.
# Version: 0.3.0 (F06-04a M3, mandato 0e9c3045…, contrato v0.4 cc3e8185… §2 L-REN-03 y §9.9): NUCLEO COMUN de validacion
#   `evaluar_cobro` extraido de `cobrar_renta` SIN cambiar el comportamiento del escritor (mismas comprobaciones, mismo
#   orden, mismos codigos y detalles). Lo usan el escritor (bajo sus locks, bloquear=True) y la admision L-REN-03
#   (app.alquileres.lecturas, sin locks, declaradas=None). Separa: evaluacion determinista (aqui), lectura del contexto
#   (cada consumidor) y validacion vinculante y escritura bajo los locks (solo el escritor, OP-22 -> OP-17).
# Version: 0.2.0 (F06-04a M2-R1, mandato be1f2f4e…; AJ-M2C-06, decision 05c §4): rechazo de W3 sin participacion
#   propia en el periodo (COBRO_SIN_PARTICIPACION_PROPIA).
#   0.1.0 (F06-04a M2 B3, mandato 56f7f138…)
# ============================================================

from __future__ import annotations

import datetime as dt
import decimal
import uuid
from dataclasses import dataclass, field
from typing import Any

from app.alquileres import actores as act
from app.alquileres import errores as e
from app.alquileres import repositorio as repo_alq
from app.api.ejecucion_registro import tomar_inversiones
from app.comun import igualdad_reparto as ir
from app.comun.elegibilidad_cuentas import SIN_CAPACIDAD, motivo_cuenta
from app.comun.fecha_funcional import Reloj, es_futura, reloj_sistema
from app.contratos import repositorio as repo_con
from app.core.contexto import ContextoOperacion
from app.core.modelos import DatosCreacionHecho
from app.core.modelos_compuesto import (DatosContextoHecho, DatosEntidadHecho, DatosHechoCompuesto,
                                        DatosPagoCompuesto, DatosPrevisionCompuesta)
from app.core.modelos_efectos import DatosAtribucion, DatosEfecto
from app.core.modelos_posicion import JUSTIFICACION_DECISION, TIPO_OBLIGACION, DatosAltaPosicion
from app.core.modelos_tesoreria import DatosConciliacion, DatosMovimiento
from app.core.unidad_adscrita import UnidadDeTrabajoAdscrita
from app.core.unidad_trabajo import SesionMotor
from app.patrimonio import atribucion as m2
from app.propiedades import repositorio as repo_prop
from app.repositories import compuesto_repository as repo_comp
from app.services.compuesto_service import HechosCompuestosService
from app.services.previsiones_service import IdentidadRenta, impacto_correccion_ancla

D = decimal.Decimal
CENTIMO = D("0.01")
CIEN = D("100")
EUR = "EUR"
#: Espacio de nombres FIJO de las identidades deterministas de W2/W3 (no cambia nunca).
NS_W2 = uuid.UUID("3c1e5a7b-9d2f-5b4c-8e6a-04a0b2c3d4e5")
CRITERIO = "PARTICIPACION_ENTIDAD"


@dataclass(frozen=True)
class ObligacionDeclarada:
    actor_id: uuid.UUID
    importe: D


@dataclass(frozen=True)
class DatosCobro:
    contrato_id: uuid.UUID
    prevision_id: uuid.UUID
    prevision_row_version: int
    cuenta_id: uuid.UUID
    fecha_cobro: dt.date
    importe: D
    obligaciones: tuple[ObligacionDeclarada, ...] = ()


@dataclass(frozen=True)
class Rechazo:
    codigo: str
    detalle: dict[str, Any] | None = None


@dataclass(frozen=True)
class EvaluacionCobro:
    """Resultado del nucleo comun: modo, titularidad del periodo y obligaciones DEBIDAS (W3; vacio en W2)."""
    modo: str                                   # "W2" o "W3"
    viv_periodo: list[tuple[uuid.UUID, D]]
    obligaciones: dict[uuid.UUID, D]


@dataclass(frozen=True)
class ResultadoCobro:
    hecho_id: uuid.UUID
    prevision_id: uuid.UUID
    modo: str                                   # "W2" o "W3"
    idempotente: bool
    atribuciones: tuple[tuple[uuid.UUID, D], ...] = field(default_factory=tuple)
    obligaciones: tuple[tuple[uuid.UUID, D], ...] = field(default_factory=tuple)


def identidad(intencion_id: uuid.UUID, rol: str) -> uuid.UUID:
    return uuid.uuid5(NS_W2, f"{intencion_id}|{rol}")


# ------------------------------------------------------------------ reparto (R-07, R-10, R-10b)
def _determinada(partes: list[tuple[uuid.UUID, D]]) -> bool:
    return bool(partes) and sum((p for _, p in partes), D(0)) == CIEN


def reparto_del_periodo(importe: D, partes: list[tuple[uuid.UUID, D]]) -> dict[uuid.UUID, D]:
    """R-10: `repartir()` tal cual (HALF_EVEN y residuo por % descendente y actor ascendente)."""
    return m2.repartir(importe, partes)


def _titularidad(sesion: SesionMotor, propiedad_id: uuid.UUID, fecha: dt.date) -> list[tuple[uuid.UUID, D]]:
    return ir.conjunto([(x["actor_id"], x["porcentaje"]) for x in m2.titularidad_en_fecha(sesion, propiedad_id, fecha)])


def _obligaciones_debidas(reparto: dict[uuid.UUID, D], yo: uuid.UUID) -> dict[uuid.UUID, D]:
    """R-09/R-10b: una por cotitular (actor distinto del usuario) con parte ESTRICTAMENTE positiva."""
    return {a: v for a, v in reparto.items() if a != yo and v > 0}


# ------------------------------------------------------------------ composicion
def componer_cobro(*, intencion_id: uuid.UUID, d: DatosCobro, propiedad_id: uuid.UUID, categoria_id: uuid.UUID | None,
             fecha_objetivo: dt.date, partes_periodo: list[tuple[uuid.UUID, D]], obligaciones: dict[uuid.UUID, D],
             marcar_realizada: bool) -> DatosHechoCompuesto:
    iid = intencion_id
    x = d.importe.quantize(CENTIMO)
    efecto_id = identidad(iid, "efecto")
    reparto = reparto_del_periodo(x, partes_periodo)
    atribuciones = tuple(
        DatosAtribucion(atribucion_id=identidad(iid, f"atribucion|{a}"), actor_id=a, importe_atribuido=reparto[a],
                        criterio_atribucion=CRITERIO, porcentaje_aplicado=pct)
        for a, pct in partes_periodo
        if reparto[a] > 0)                                              # R-10b: nunca una atribucion de 0,00
    concepto = f"Cobro de renta {fecha_objetivo:%Y-%m}"
    hecho = DatosCreacionHecho(
        hecho_id=iid, fecha_hecho=d.fecha_cobro, moneda=EUR,
        presupuestable=True,                                            # decision 2026-12-03u (B1-fix punto 3)
        estado_localizacion="DESCONOCIDA", tipo_hecho_codigo="INGRESO", concepto=concepto, importe_total=x)
    efecto = DatosEfecto(efecto_id=efecto_id, tipo_efecto="INGRESO", importe_delta=x, estado_atribucion="COMPLETA",
                         categoria_id=categoria_id, atribuciones=atribuciones)
    mov = DatosMovimiento(movimiento_id=identidad(iid, "movimiento"), cuenta_id=d.cuenta_id,
                          fecha_movimiento=d.fecha_cobro, importe=x, clase_movimiento="OPERACION",
                          descripcion=concepto)
    pago = DatosPagoCompuesto(movimiento=mov, conciliacion=DatosConciliacion(
        conciliacion_id=identidad(iid, "conciliacion"), hecho_id=iid, movimiento_tesoreria_id=mov.movimiento_id,
        importe_asignado=x))
    posiciones = [DatosAltaPosicion(
        entidad_id=identidad(iid, f"obligacion_cotitular|{actor}"), nombre="Parte de la renta del cotitular",
        tipo=TIPO_OBLIGACION, contraparte_actor_id=actor, moneda=EUR, justificacion=JUSTIFICACION_DECISION,
        fecha_inicio_seguimiento=d.fecha_cobro, saldo_apertura=D("0"), hecho_id=iid, fecha_hecho=d.fecha_cobro,
        concepto=concepto, efecto_id=identidad(iid, f"obligacion_efecto|{actor}"),
        vinculo_id=identidad(iid, f"obligacion_vinculo|{actor}"), importe_inicial=importe.quantize(CENTIMO))
        for actor, importe in sorted(obligaciones.items(), key=lambda kv: str(kv[0]))]
    contexto = DatosContextoHecho(entidades=[DatosEntidadHecho(
        registro_id=identidad(iid, "afecta_a"), entidad_id=propiedad_id, tipo_relacion="AFECTA_A", principal=True,
        efecto_id=efecto_id)])                                          # RN-09: AFECTA_A a nivel de EFECTO
    prevision = DatosPrevisionCompuesta(
        prevision_id=d.prevision_id, prevision_row_version_esperada=d.prevision_row_version,
        vinculo_id=identidad(iid, "vinculo"), importe_asignado=x, marcar_realizada=marcar_realizada)
    return DatosHechoCompuesto(hecho=hecho, efectos=[efecto], pagos=[pago], posiciones=posiciones, contexto=contexto,
                               prevision=prevision)


def _op22(sesion: SesionMotor) -> HechosCompuestosService:
    return HechosCompuestosService(UnidadDeTrabajoAdscrita(sesion), impacto_ancla=impacto_correccion_ancla)


def _validar_forma(d: DatosCobro) -> str | None:
    if d.importe is None or d.importe <= 0 or d.importe != d.importe.quantize(CENTIMO):
        return e.ENTRADA_INVALIDA
    actores = [o.actor_id for o in d.obligaciones]
    if len(set(actores)) != len(actores):
        return e.ENTRADA_INVALIDA
    if any(o.importe is None or o.importe <= 0 or o.importe != o.importe.quantize(CENTIMO) for o in d.obligaciones):
        return e.ENTRADA_INVALIDA
    return None


def _resultado(d: DatosHechoCompuesto, modo: str, idempotente: bool) -> ResultadoCobro:
    return ResultadoCobro(
        hecho_id=d.hecho.hecho_id, prevision_id=d.prevision.prevision_id, modo=modo, idempotente=idempotente,
        atribuciones=tuple((a.actor_id, a.importe_atribuido) for a in d.efectos[0].atribuciones),
        obligaciones=tuple((p.contraparte_actor_id, p.importe_inicial) for p in d.posiciones))


# ------------------------------------------------------------------ nucleo comun de validacion (W2/W3 y L-REN-03)
def evaluar_cobro(sesion: SesionMotor, *, propiedad_id: uuid.UUID, cuenta_id: uuid.UUID, fecha_cobro: dt.date,
                  fecha_ref: dt.date, importe: D, yo: uuid.UUID, declaradas: dict[uuid.UUID, D] | None,
                  reloj: Reloj = reloj_sistema, bloquear: bool) -> EvaluacionCobro | Rechazo:
    """NUCLEO COMUN de validacion de W2/W3 (contrato M3 v0.4 §2 L-REN-03, §9.9): fecha, elegibilidad de la cuenta,
    titularidad de la vivienda en la fecha del cobro y en la del periodo, reparto de la cuenta, W3 (obligaciones
    debidas, participacion propia) y W2 (las DOS igualdades). El escritor lo llama bajo sus locks (bloquear=True) con
    las obligaciones DECLARADAS; la admision L-REN-03, sin locks y con `declaradas=None` (no compara: devuelve las
    debidas). Ninguna otra copia de estas reglas existe (guarda estructural de test_366)."""
    if es_futura(sesion, fecha_cobro, reloj):
        return Rechazo(e.FECHA_FUTURA)
    motivo = motivo_cuenta(sesion, cuenta_id, "INGRESO", fecha_cobro, bloquear=bloquear)
    if motivo == SIN_CAPACIDAD:                                         # E-M3-01: solo cuenta propia (visible)
        return Rechazo(e.CUENTA_SIN_CAPACIDAD)
    if motivo is not None:                                              # T5 op 1 (a) 6 (K1: capacidad actual)
        return Rechazo(e.CUENTA_DESCONOCIDA, {"motivo": motivo})

    # Relectura de titularidades (bajo los locks de la propiedad y de la cuenta en el escritor: G-01-b, G-01-c).
    viv_cobro = _titularidad(sesion, propiedad_id, fecha_cobro)
    viv_periodo = _titularidad(sesion, propiedad_id, fecha_ref)
    if not _determinada(viv_cobro) or not _determinada(viv_periodo):
        return Rechazo(e.TITULARIDAD_NO_DETERMINADA)                    # IC-3: nunca SOLO_MIO por defecto
    cuenta = ir.reparto_cuenta(sesion, cuenta_id, fecha_cobro)
    if not cuenta:
        return Rechazo(e.CUENTA_REPARTO_DISTINTO, act.detalle_repartos(  # G-01-e: sin filas nunca cumple
            sesion, cuenta=cuenta, fecha_cuenta=fecha_cobro, vivienda=viv_cobro, fecha_vivienda=fecha_cobro))
    solo_mia = cuenta == [(yo, CIEN.quantize(D("0.0001")))]
    x = importe.quantize(CENTIMO)
    if solo_mia:                                                        # W3 (T5 op 2)
        mia = sum((pct for actor, pct in viv_periodo if actor == yo), D(0))
        if mia <= 0:                                                    # 05c §4 (AJ-M2C-06): fuera de 04a
            return Rechazo(e.COBRO_SIN_PARTICIPACION_PROPIA)
        debidas = _obligaciones_debidas(reparto_del_periodo(x, viv_periodo), yo)
        if declaradas is not None and declaradas != debidas:            # G-02-a/b (P-4): nada se infiere
            return Rechazo(e.OBLIGACION_COTITULAR_REQUERIDA,
                           {"esperadas": [{"actor_id": a, "importe": v} for a, v in
                                          sorted(debidas.items(), key=lambda kv: str(kv[0]))]})
        return EvaluacionCobro(modo="W3", viv_periodo=viv_periodo, obligaciones=debidas)
    # W2 (RN-05b)
    if declaradas:
        return Rechazo(e.ENTRADA_INVALIDA)
    if not ir.coincide(cuenta, viv_cobro):                              # G-01-a/d/j
        return Rechazo(e.CUENTA_REPARTO_DISTINTO, act.detalle_repartos(
            sesion, cuenta=cuenta, fecha_cuenta=fecha_cobro, vivienda=viv_cobro, fecha_vivienda=fecha_cobro))
    if not ir.coincide(cuenta, viv_periodo):                            # G-01-i
        return Rechazo(e.REPARTO_PERIODO_DISTINTO, act.detalle_repartos(
            sesion, cuenta=cuenta, fecha_cuenta=fecha_cobro, vivienda=viv_periodo, fecha_vivienda=fecha_ref))
    return EvaluacionCobro(modo="W2", viv_periodo=viv_periodo, obligaciones={})


# ------------------------------------------------------------------ W2/W3
def cobrar_renta(sesion: SesionMotor, contexto: ContextoOperacion, *, intencion_id: uuid.UUID, datos: DatosCobro,
                 reloj: Reloj = reloj_sistema) -> ResultadoCobro | Rechazo:
    d = datos
    forma = _validar_forma(d)
    if forma:
        return Rechazo(forma)
    # Lecturas SIN lock (la vinculante del pendiente y de la identidad de renta va bajo lock, en OP-17).
    c = repo_con.contrato(sesion, d.contrato_id)
    p = repo_alq.prevision_a_cobrar(sesion, d.prevision_id)
    if c is None or p is None:
        return Rechazo(e.AGREGADO_NO_ENCONTRADO)
    propiedad_id = c["propiedad_id"]
    yo = repo_prop.actor_self(sesion)
    if yo is None:
        raise LookupError("el tenant no tiene actor self")
    renta = IdentidadRenta(contrato_id=d.contrato_id, regla_id=p["regla_id"])

    # 0 -> 1 -> 2 -> 3
    repo_comp.tomar_advisory_raiz(sesion, intencion_id)
    tomar_inversiones(sesion)
    if not repo_alq.bloquear_propiedad(sesion, propiedad_id):
        return Rechazo(e.AGREGADO_NO_ENCONTRADO)
    if not repo_alq.bloquear_cuenta(sesion, d.cuenta_id):
        return Rechazo(e.CUENTA_DESCONOCIDA)

    fecha_ref = p["fecha_esperada"]                                     # R-07: fecha objetivo de la prevision
    if repo_comp.leer(sesion, "hechos_financieros", intencion_id) is not None:
        # Reintento: compone desde la peticion y la titularidad historica; OP-22 decide (igualdad exacta).
        partes = _titularidad(sesion, propiedad_id, fecha_ref)
        obligaciones = {o.actor_id: o.importe for o in d.obligaciones}
        datos_op22 = componer_cobro(intencion_id=intencion_id, d=d, propiedad_id=propiedad_id,
                              categoria_id=p["categoria_id"], fecha_objetivo=fecha_ref, partes_periodo=partes,
                              obligaciones=obligaciones, marcar_realizada=False)
        r = _op22(sesion).registrar_hecho_compuesto_renta(contexto, datos_op22, renta=renta)
        return _resultado(datos_op22, "W3" if obligaciones else "W2", r.idempotente)

    declaradas = {o.actor_id: o.importe.quantize(CENTIMO) for o in d.obligaciones}
    ev = evaluar_cobro(sesion, propiedad_id=propiedad_id, cuenta_id=d.cuenta_id, fecha_cobro=d.fecha_cobro,
                       fecha_ref=fecha_ref, importe=d.importe, yo=yo, declaradas=declaradas, reloj=reloj, bloquear=True)
    if isinstance(ev, Rechazo):
        return ev
    modo, viv_periodo, obligaciones = ev.modo, ev.viv_periodo, ev.obligaciones
    x = d.importe.quantize(CENTIMO)
    marcar = D(p["conciliado"]) + x == D(p["importe_esperado"])         # la vinculante va bajo lock (R-11)
    datos_op22 = componer_cobro(intencion_id=intencion_id, d=d, propiedad_id=propiedad_id, categoria_id=p["categoria_id"],
                          fecha_objetivo=fecha_ref, partes_periodo=viv_periodo, obligaciones=obligaciones,
                          marcar_realizada=marcar)
    r = _op22(sesion).registrar_hecho_compuesto_renta(contexto, datos_op22, renta=renta)
    return _resultado(datos_op22, modo, r.idempotente)
