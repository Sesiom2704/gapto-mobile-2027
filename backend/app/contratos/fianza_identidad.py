# ============================================================
# GAPTO MOBILE 2027
# Fichero: fianza_identidad.py
# Ruta: backend/app/contratos/fianza_identidad.py
# Descripcion: F06 T5 · E5 op 8 minima · identidad nominal y salud de la fianza (CONTRATO_E5_OP8_MIN v0.2.3 §1.1-§1.3,
#   §2.1; CONTRATO_E5_OP8_CONTENCION v0.1.3 §1). FUNCION UNICA de clasificacion: la usan el adaptador de la fianza
#   (contratos/fianza.py), la guarda de M3 y «Pendiente con» (api/ejecucion_reparto.py). Solo lee; nunca repara.
#   - Identidad nominal (M-10): R = uuid5(NS_FIANZA, "<owner>|<contrato>|R"), D = uuid5(NS_FIANZA, "<owner>|<contrato>|D"),
#     UUID canonicos en minuscula con guiones. Un ID nominal ocupado no se reutiliza nunca.
#   - Paso 1 (identificacion, independiente de K y del hecho causal): TODOS los contratos visibles del owner bajo RLS,
#     cualquiera que sea su estado o `enabled`; se calculan sus dos IDs y se compara con `entidad_id`.
#   - Paso 2 (salud del agregado): UNA sola sentencia (`leer_agregados`) con las entidades R y D, su fila de posicion,
#     sus deltas con el estado de su hecho, vinculos, K, conciliaciones y movimientos, relaciones causales, los
#     sellos FIANZA_R/D/V de `gapto.auditoria` y el saldo derivado con la formula A1 de OP-20 (misma sentencia:
#     PE-V023-05). `evaluar` aplica las reglas de §1.2 en Python sobre ese unico snapshot.
#   - Estado del par (§1.3) y procedencia del contrato (§2.1: NUEVO / LEGACY_V3 / INCIERTO).
# Version: 0.1.0 (F06 T5 E5 op 8 minima, parte B, B1)
# ============================================================

from __future__ import annotations

import datetime as dt
import json
import uuid
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any

from app.core.unidad_trabajo import SesionMotor

NS_FIANZA = uuid.UUID("02ad56de-0555-5ae6-99c8-1f6985e1d8a9")
assert NS_FIANZA == uuid.uuid5(uuid.NAMESPACE_URL, "urn:gapto:2027:op8:fianza-nominal")

R, D = "R", "D"
OP_R, OP_D, OP_V = "FIANZA_R", "FIANZA_D", "FIANZA_V"
OPERACIONES = (OP_R, OP_D, OP_V)
TIPO_HECHO_GENERACION = "GENERACION_DERECHO_OBLIGACION"
TIPO_HECHO_REEMBOLSO = "REEMBOLSO"
OBLIGACION, DERECHO = "OBLIGACION_PAGO", "DERECHO_COBRO"
EUR = "EUR"
CERO = Decimal("0")

# Clasificacion
NO_NOMINAL, NOMINAL_SANA, NOMINAL_INCONSISTENTE = "NO_NOMINAL", "NOMINAL_SANA", "NOMINAL_INCONSISTENTE"
# Estado funcional
AUSENTE, ACTIVA, LIQUIDADA, INCONSISTENTE = "AUSENTE", "ACTIVA", "LIQUIDADA", "INCONSISTENTE"
# Estado del par
PAR_AUSENCIA, PAR_SIN_DEPOSITO, PAR_DEPOSITO_VIVO, PAR_TERMINADA, PAR_INCONSISTENTE = (
    "AUSENCIA_LEGITIMA", "FIANZA_SIN_DEPOSITO", "DEPOSITO_VIVO", "RECUPERACION_TERMINADA", "INCONSISTENTE")
# Procedencia
NUEVO, LEGACY_V3, INCIERTO = "NUEVO", "LEGACY_V3", "INCIERTO"

# Motivos tipados de NOMINAL_INCONSISTENTE (§1.2)
TIPO_INCORRECTO = "TIPO_INCORRECTO"
SIN_K = "SIN_K"
K_OTRO_CONTRATO = "K_OTRO_CONTRATO"
HECHO_ANULADO = "HECHO_ANULADO"
HECHO_INCORRECTO = "HECHO_INCORRECTO"
CONTRAPARTE_INCORRECTA = "CONTRAPARTE_INCORRECTA"
SIN_SELLO = "SIN_SELLO"
SELLO_DUPLICADO = "SELLO_DUPLICADO"
SELLO_DISCORDANTE = "SELLO_DISCORDANTE"
IMPORTE_NO_COHERENTE = "IMPORTE_NO_COHERENTE"
REDUCCION_NO_AUTORIZADA = "REDUCCION_NO_AUTORIZADA"
RECUPERACION_NO_ATRIBUIBLE = "RECUPERACION_NO_ATRIBUIBLE"
SALDO_FUERA_DE_RANGO = "SALDO_FUERA_DE_RANGO"
SALDO_NO_FIABLE = "SALDO_NO_FIABLE"
R_CERRADA = "R_CERRADA"
CIERRE_NO_ADMITIDO = "CIERRE_NO_ADMITIDO"
SALDO_CERO_SIN_CIERRE = "SALDO_CERO_SIN_CIERRE"
D_SIN_R_SANA = "D_SIN_R_SANA"

_CENT = Decimal("0.01")
_ESCALA = Decimal("0.0001")


# ------------------------------------------------------------------ identidad nominal (§1.1)
def id_nominal(owner: uuid.UUID, contrato_id: uuid.UUID, rol: str) -> uuid.UUID:
    if rol not in (R, D):
        raise ValueError(rol)
    return uuid.uuid5(NS_FIANZA, f"{str(owner).lower()}|{str(contrato_id).lower()}|{rol}")


def canon(importe: Decimal) -> str:
    """Texto canonico de un importe numeric(18,4): al menos 2 decimales, sin ceros sobrantes ("600.00", "12.345")."""
    q = Decimal(importe).quantize(_ESCALA)
    texto = f"{q:f}"
    entero, dec = texto.split(".")
    dec = dec.rstrip("0")
    return f"{entero}.{dec.ljust(2, '0')}"


def owner_actual(sesion: SesionMotor) -> uuid.UUID:
    return uuid.UUID(str(sesion.uno("SELECT current_setting('gapto.owner_user_id')::uuid")[0]))


def contratos_visibles(sesion: SesionMotor) -> list[uuid.UUID]:
    """Paso 1: TODOS los contratos visibles del owner bajo RLS (cualquier estado o enabled)."""
    with sesion.conexion.cursor() as cur:
        cur.execute("SELECT c.entidad_id FROM gapto.contratos c ORDER BY c.entidad_id")
        return [f[0] for f in cur.fetchall()]


def mapa_nominal(sesion: SesionMotor, owner: uuid.UUID | None = None) -> dict[uuid.UUID, tuple[uuid.UUID, str]]:
    """{id nominal: (contrato_id, rol)} para todos los contratos visibles."""
    owner = owner or owner_actual(sesion)
    salida: dict[uuid.UUID, tuple[uuid.UUID, str]] = {}
    for contrato in contratos_visibles(sesion):
        for rol in (R, D):
            salida[id_nominal(owner, contrato, rol)] = (contrato, rol)
    return salida


def identificar(sesion: SesionMotor, entidad_id: uuid.UUID, owner: uuid.UUID | None = None
                ) -> tuple[uuid.UUID, str] | None:
    """(contrato_id, rol) si la entidad tiene un ID nominal de la op 8; None = NO_NOMINAL."""
    return mapa_nominal(sesion, owner).get(entidad_id)


# ------------------------------------------------------------------ lectura del agregado en UNA sentencia (§1.2)
_SQL_AGREGADOS = """
WITH cand AS (
    SELECT * FROM unnest(%s::uuid[], %s::uuid[], %s::text[]) AS x(contrato_id, entidad_id, rol)
)
SELECT c.contrato_id, c.rol, c.entidad_id,
       json_build_object(
         'tipo_entidad', e.tipo_entidad, 'enabled', e.enabled, 'row_version', e.row_version, 'nombre', e.nombre,
         'pos', (SELECT json_build_object(
                    'tipo', p.tipo, 'estado', p.estado, 'moneda', p.moneda, 'saldo_apertura', p.saldo_apertura::text,
                    'fecha_inicio_seguimiento', p.fecha_inicio_seguimiento, 'motivo_cierre', p.motivo_cierre,
                    'fecha_cierre', p.fecha_cierre, 'contraparte_actor_id', p.contraparte_actor_id,
                    'contraparte_tercero_id', af.tercero_id, 'contraparte_nombre', tc.nombre,
                    'contraparte_naturaleza', tc.naturaleza,
                    'suma_a1', (SELECT coalesce(sum(ef.importe_delta), 0)::text
                                  FROM gapto.hecho_entidades v JOIN gapto.hecho_efectos ef ON ef.id = v.efecto_id
                                  JOIN gapto.hechos_financieros h ON h.id = ef.hecho_id
                                 WHERE v.entidad_id = p.entidad_id AND v.efecto_id IS NOT NULL AND h.estado = 'ACTIVO'
                                   AND h.moneda = p.moneda AND h.fecha_hecho >= p.fecha_inicio_seguimiento
                                   AND ef.tipo_efecto = CASE p.tipo WHEN 'DERECHO_COBRO' THEN 'DERECHO_COBRO'
                                                                    ELSE 'DEUDA' END),
                    'incoherentes', (SELECT count(*) FROM gapto.hecho_entidades v
                                       JOIN gapto.hecho_efectos ef ON ef.id = v.efecto_id
                                       JOIN gapto.hechos_financieros h ON h.id = ef.hecho_id
                                      WHERE v.entidad_id = p.entidad_id AND v.efecto_id IS NOT NULL
                                        AND h.estado = 'ACTIVO' AND h.moneda <> p.moneda))
                   FROM gapto.derechos_obligaciones_financieras p
                   LEFT JOIN gapto.actores_financieros af ON af.id = p.contraparte_actor_id
                   LEFT JOIN gapto.terceros tc ON tc.id = af.tercero_id
                  WHERE p.entidad_id = c.entidad_id),
         'deltas', (SELECT coalesce(json_agg(json_build_object(
                    'vinculo_id', v.id, 'tipo_relacion', v.tipo_relacion, 'efecto_id', v.efecto_id,
                    'hecho_id', h.id, 'tipo_hecho', th.codigo, 'hecho_estado', h.estado, 'fecha', h.fecha_hecho,
                    'hecho_moneda', h.moneda, 'importe_total', h.importe_total::text,
                    'presupuestable', h.presupuestable, 'concepto', h.concepto,
                    'tipo_efecto', ef.tipo_efecto, 'importe', ef.importe_delta::text,
                    'efectos_hecho', (SELECT count(*) FROM gapto.hecho_efectos x WHERE x.hecho_id = h.id),
                    'conciliaciones', (SELECT coalesce(json_agg(json_build_object(
                          'conciliacion_id', hm.id, 'movimiento_id', m.id, 'cuenta_id', m.cuenta_id,
                          'importe_mov', m.importe::text, 'fecha_mov', m.fecha_movimiento, 'estado_mov', m.estado,
                          'asignado', hm.importe_asignado::text) ORDER BY hm.id), '[]'::json)
                        FROM gapto.hecho_movimientos_tesoreria hm
                        JOIN gapto.movimientos_tesoreria m ON m.id = hm.movimiento_tesoreria_id
                       WHERE hm.hecho_id = h.id),
                    'afecta_a', (SELECT coalesce(json_agg(json_build_object(
                          'k_id', k.id, 'entidad_id', k.entidad_id, 'tipo_entidad', ek.tipo_entidad,
                          'efecto_id', k.efecto_id, 'principal', k.principal) ORDER BY k.id), '[]'::json)
                        FROM gapto.hecho_entidades k JOIN gapto.entidades ek ON ek.id = k.entidad_id
                       WHERE k.hecho_id = h.id AND k.tipo_relacion = 'AFECTA_A'),
                    'causales', (SELECT coalesce(json_agg(json_build_object(
                          'relacion_id', r.id, 'destino', r.hecho_destino_id, 'tipo', r.tipo_relacion)
                          ORDER BY r.id), '[]'::json)
                        FROM gapto.hecho_relaciones r WHERE r.hecho_origen_id = h.id)
                  ) ORDER BY h.fecha_hecho, h.id), '[]'::json)
                  FROM gapto.hecho_entidades v
                  JOIN gapto.hecho_efectos ef ON ef.id = v.efecto_id
                  JOIN gapto.hechos_financieros h ON h.id = ef.hecho_id
                  JOIN gapto.tipos_hecho th ON th.id = h.tipo_hecho_id
                 WHERE v.entidad_id = c.entidad_id AND v.efecto_id IS NOT NULL),
         'sellos', (SELECT coalesce(json_agg(json_build_object(
                    'request_id', a.request_id, 'accion', a.accion,
                    'operacion', a.datos_despues -> 'intencion' ->> 'operacion',
                    'contenido', a.datos_despues -> 'intencion' -> 'contenido') ORDER BY a.created_at, a.id), '[]'::json)
                  FROM gapto.auditoria a
                 WHERE a.tabla = 'entidades' AND a.registro_id = c.entidad_id
                   AND a.datos_despues -> 'intencion' ->> 'operacion' IN ('FIANZA_R', 'FIANZA_D', 'FIANZA_V'))
       )::text
  FROM cand c
  JOIN gapto.entidades e ON e.id = c.entidad_id
"""


def leer_agregados(sesion: SesionMotor, contratos: list[uuid.UUID], owner: uuid.UUID | None = None
                   ) -> dict[uuid.UUID, dict[str, dict[str, Any]]]:
    """UNA sentencia: {contrato_id: {rol: datos de la entidad nominal PRESENTE}} (ausente = sin clave)."""
    owner = owner or owner_actual(sesion)
    cs, es, rs = [], [], []
    for contrato in contratos:
        for rol in (R, D):
            cs.append(contrato)
            es.append(id_nominal(owner, contrato, rol))
            rs.append(rol)
    salida: dict[uuid.UUID, dict[str, dict[str, Any]]] = {c: {} for c in contratos}
    if not cs:
        return salida
    with sesion.conexion.cursor() as cur:
        cur.execute(_SQL_AGREGADOS, (cs, es, rs))
        for contrato, rol, entidad, datos in cur.fetchall():
            d = json.loads(datos)
            d["entidad_id"] = str(entidad)
            salida[contrato][rol] = d
    return salida


# ------------------------------------------------------------------ evaluacion de la salud (§1.2, §1.3)
@dataclass
class Recuperacion:
    hecho_id: uuid.UUID
    fecha: dt.date
    importe: Decimal
    cierre: bool


@dataclass
class EstadoNominal:
    rol: str
    entidad_id: uuid.UUID
    estado: str = AUSENTE
    motivo: str | None = None
    presente: bool = False
    row_version: int | None = None
    estado_fisico: str | None = None
    motivo_cierre: str | None = None
    fecha_cierre: dt.date | None = None
    importe: Decimal | None = None
    saldo: Decimal | None = None
    moneda: str | None = None
    fecha: dt.date | None = None
    contraparte_actor_id: uuid.UUID | None = None
    contraparte_tercero_id: uuid.UUID | None = None
    contraparte_nombre: str | None = None
    cuenta_id: uuid.UUID | None = None
    hecho_origen: uuid.UUID | None = None
    recuperaciones: list[Recuperacion] = field(default_factory=list)
    nombre: str | None = None

    @property
    def sana(self) -> bool:
        return self.estado in (ACTIVA, LIQUIDADA)


@dataclass
class Agregado:
    contrato_id: uuid.UUID
    r: EstadoNominal
    d: EstadoNominal
    par: str
    motivo: str | None

    @property
    def ultima_v(self) -> dt.date | None:
        return max((x.fecha for x in self.d.recuperaciones), default=None)


def _dec(v: Any) -> Decimal | None:
    return None if v is None else Decimal(str(v))


def _uuid(v: Any) -> uuid.UUID | None:
    return None if v is None else uuid.UUID(str(v))


def _fecha(v: Any) -> dt.date | None:
    return None if v is None else dt.date.fromisoformat(str(v)[:10])


class _Inconsistente(Exception):
    def __init__(self, motivo: str) -> None:
        super().__init__(motivo)
        self.motivo = motivo


def _k_correcta(delta: dict[str, Any], contrato_id: uuid.UUID) -> uuid.UUID:
    """K AFECTA_A (efecto NULL, principal false) del hecho de origen a ESE contrato; si no, SIN_K / K_OTRO_CONTRATO."""
    ks = [k for k in delta["afecta_a"] if _uuid(k["entidad_id"]) == contrato_id and k["efecto_id"] is None
          and k["principal"] is False]
    if len(ks) == 1:
        return _uuid(ks[0]["k_id"])
    if any(k["tipo_entidad"] == "CONTRATO" and _uuid(k["entidad_id"]) != contrato_id for k in delta["afecta_a"]):
        raise _Inconsistente(K_OTRO_CONTRATO)
    raise _Inconsistente(SIN_K)


def _movimiento_unico(delta: dict[str, Any], signo: int, importe: Decimal) -> dict[str, Any]:
    conc = delta["conciliaciones"]
    if len(conc) != 1:
        raise _Inconsistente(IMPORTE_NO_COHERENTE)
    c = conc[0]
    if (_dec(c["importe_mov"]) != signo * importe or _dec(c["asignado"]) != signo * importe
            or c["estado_mov"] != "ACTIVO" or _fecha(c["fecha_mov"]) != _fecha(delta["fecha"])):
        raise _Inconsistente(IMPORTE_NO_COHERENTE)
    return c


def _sello_unico(sellos: list[dict[str, Any]], operacion: str, request_id: uuid.UUID, *,
                 por_intencion: bool = False) -> dict[str, Any]:
    """R y D: EXACTAMENTE un sello de la operacion sobre la entidad, con request_id = hecho de origen. V
    (`por_intencion`): exactamente uno por recuperacion (su request_id = su hecho)."""
    propios = [s for s in sellos if s["operacion"] == operacion
               and (not por_intencion or _uuid(s["request_id"]) == request_id)]
    if not propios:
        raise _Inconsistente(SIN_SELLO)
    if len(propios) > 1:
        raise _Inconsistente(SELLO_DUPLICADO)
    if _uuid(propios[0]["request_id"]) != request_id:
        raise _Inconsistente(SELLO_DISCORDANTE)
    return propios[0]["contenido"] or {}


def _exigir(cond: bool, motivo: str = SELLO_DISCORDANTE) -> None:
    if not cond:
        raise _Inconsistente(motivo)


def _evaluar_alta(datos: dict[str, Any], contrato_id: uuid.UUID, rol: str, est: EstadoNominal,
                  r_importe: Decimal | None) -> list[dict[str, Any]]:
    """Comprobaciones comunes de R y D. Devuelve los deltas que NO son el de origen."""
    tipo_pos = OBLIGACION if rol == R else DERECHO
    operacion = OP_R if rol == R else OP_D
    pos = datos.get("pos")
    if datos.get("tipo_entidad") != "DERECHO_OBLIGACION" or pos is None or pos["tipo"] != tipo_pos:
        raise _Inconsistente(TIPO_INCORRECTO)
    est.estado_fisico, est.motivo_cierre = pos["estado"], pos["motivo_cierre"]
    est.fecha_cierre, est.moneda = _fecha(pos["fecha_cierre"]), pos["moneda"]
    est.contraparte_actor_id = _uuid(pos["contraparte_actor_id"])
    est.contraparte_tercero_id = _uuid(pos["contraparte_tercero_id"])
    est.contraparte_nombre = pos["contraparte_nombre"]
    if rol == R and pos["estado"] != "ACTIVA":
        raise _Inconsistente(R_CERRADA)  # R cerrada no es una devolucion certificada
    apertura = _dec(pos["saldo_apertura"])
    if apertura is None or pos["fecha_inicio_seguimiento"] is None:
        raise _Inconsistente(SALDO_NO_FIABLE)
    _exigir(apertura == CERO and pos["moneda"] == EUR, IMPORTE_NO_COHERENTE)
    origenes = [x for x in datos["deltas"] if x["tipo_hecho"] == TIPO_HECHO_GENERACION]
    if not origenes:
        raise _Inconsistente(HECHO_INCORRECTO)
    if len(origenes) > 1:
        raise _Inconsistente(REDUCCION_NO_AUTORIZADA)
    o = origenes[0]
    if o["hecho_estado"] != "ACTIVO":
        raise _Inconsistente(HECHO_ANULADO)
    efecto = DERECHO if rol == D else "DEUDA"
    importe = _dec(o["importe"])
    _exigir(o["tipo_efecto"] == efecto and o["tipo_relacion"] == "GENERADO_POR" and importe is not None
            and importe > 0 and o["hecho_moneda"] == EUR and o["presupuestable"] is False
            and _dec(o["importe_total"]) == importe and o["efectos_hecho"] == 1, HECHO_INCORRECTO)
    _exigir(_fecha(o["fecha"]) == _fecha(pos["fecha_inicio_seguimiento"]), HECHO_INCORRECTO)
    est.hecho_origen, est.importe, est.fecha = _uuid(o["hecho_id"]), importe, _fecha(o["fecha"])
    k_id = _k_correcta(o, contrato_id)
    mov = _movimiento_unico(o, 1 if rol == R else -1, importe)
    est.cuenta_id = _uuid(mov["cuenta_id"])
    if any(s["operacion"] != (OP_V if rol == D else OP_R) and s["operacion"] != operacion for s in datos["sellos"]):
        raise _Inconsistente(SELLO_DISCORDANTE)  # sello de otra operacion sobre esta entidad
    c = _sello_unico(datos["sellos"], operacion, est.hecho_origen)
    pet, res = c.get("peticion") or {}, c.get("resultado") or {}
    _exigir(_uuid(pet.get("contrato_id")) == contrato_id and pet.get("importe") == canon(importe)
            and pet.get("moneda") == EUR and _fecha(pet.get("fecha")) == est.fecha
            and _uuid(pet.get("cuenta_id")) == est.cuenta_id)
    _exigir(_uuid(res.get("hecho_id")) == est.hecho_origen and _uuid(res.get("efecto_id")) == _uuid(o["efecto_id"])
            and _uuid(res.get("vinculo_causal_id")) == _uuid(o["vinculo_id"])
            and _uuid(res.get("movimiento_id")) == _uuid(mov["movimiento_id"])
            and _uuid(res.get("conciliacion_id")) == _uuid(mov["conciliacion_id"])
            and _uuid(res.get("k_id")) == k_id and res.get("importe") == canon(importe))
    _exigir(_uuid(pet.get("contraparte_tercero_id")) == est.contraparte_tercero_id
            and est.contraparte_tercero_id is not None, CONTRAPARTE_INCORRECTA)
    if rol == D and r_importe is not None:
        _exigir(importe <= r_importe, IMPORTE_NO_COHERENTE)
    if int(pos["incoherentes"] or 0) > 0:
        raise _Inconsistente(SALDO_NO_FIABLE)
    est.saldo = apertura + _dec(pos["suma_a1"])
    return [x for x in datos["deltas"] if x is not o]


def _evaluar_r(datos: dict[str, Any] | None, contrato_id: uuid.UUID, entidad_id: uuid.UUID) -> EstadoNominal:
    est = EstadoNominal(R, entidad_id)
    if datos is None:
        return est
    est.presente, est.row_version, est.nombre = True, datos["row_version"], datos.get("nombre")
    try:
        resto = _evaluar_alta(datos, contrato_id, R, est, None)
        if resto:  # en el recorte R no se reduce por ninguna via habilitada
            raise _Inconsistente(REDUCCION_NO_AUTORIZADA)
        _exigir(est.saldo == est.importe, IMPORTE_NO_COHERENTE)
        est.estado = ACTIVA
    except _Inconsistente as exc:
        est.estado, est.motivo = INCONSISTENTE, exc.motivo
    return est


def _evaluar_d(datos: dict[str, Any] | None, contrato_id: uuid.UUID, entidad_id: uuid.UUID,
               r: EstadoNominal) -> EstadoNominal:
    est = EstadoNominal(D, entidad_id)
    if datos is None:
        return est
    est.presente, est.row_version, est.nombre = True, datos["row_version"], datos.get("nombre")
    try:
        resto = _evaluar_alta(datos, contrato_id, D, est, r.importe if r.sana else None)
        sellos_v = [s for s in datos["sellos"] if s["operacion"] == OP_V]
        usados: set[uuid.UUID] = set()
        for x in resto:
            if x["tipo_hecho"] != TIPO_HECHO_REEMBOLSO or x["tipo_efecto"] != DERECHO:
                raise _Inconsistente(REDUCCION_NO_AUTORIZADA)
            importe = -_dec(x["importe"])
            causal = [c for c in x["causales"] if c["tipo"] == "REEMBOLSO_DE" and _uuid(c["destino"]) == est.hecho_origen]
            if x["hecho_estado"] != "ACTIVO" or len(causal) != 1 or importe <= 0 or x["tipo_relacion"] != "GENERADO_POR":
                raise _Inconsistente(RECUPERACION_NO_ATRIBUIBLE)
            hid = _uuid(x["hecho_id"])
            mov = _movimiento_unico(x, 1, importe)
            c = _sello_unico(sellos_v, OP_V, hid, por_intencion=True)
            pet, res = c.get("peticion") or {}, c.get("resultado") or {}
            _exigir(_uuid(pet.get("contrato_id")) == contrato_id and pet.get("importe") == canon(importe)
                    and _fecha(pet.get("fecha")) == _fecha(x["fecha"]) and _uuid(pet.get("cuenta_id")) == _uuid(mov["cuenta_id"])
                    and _uuid(res.get("hecho_id")) == hid and _uuid(res.get("efecto_id")) == _uuid(x["efecto_id"])
                    and _uuid(res.get("movimiento_id")) == _uuid(mov["movimiento_id"])
                    and _uuid(res.get("conciliacion_id")) == _uuid(mov["conciliacion_id"])
                    and _uuid(res.get("vinculo_causal_id")) == _uuid(causal[0]["relacion_id"]))
            usados.add(hid)
            est.recuperaciones.append(Recuperacion(hid, _fecha(x["fecha"]), importe, bool(res.get("cierre"))))
        if any(_uuid(s["request_id"]) not in usados for s in sellos_v):
            raise _Inconsistente(SELLO_DISCORDANTE)  # sello de V sin su recuperacion
        if not (CERO <= est.saldo <= est.importe):
            raise _Inconsistente(SALDO_FUERA_DE_RANGO)
        if est.estado_fisico == "ACTIVA":
            if est.saldo == CERO:
                raise _Inconsistente(SALDO_CERO_SIN_CIERRE)
            est.estado = ACTIVA
        else:
            ultima = max(est.recuperaciones, key=lambda v: (v.fecha, v.cierre), default=None)
            if not (est.motivo_cierre == "LIQUIDADA" and est.saldo == CERO and ultima is not None and ultima.cierre
                    and est.fecha_cierre == ultima.fecha):
                raise _Inconsistente(CIERRE_NO_ADMITIDO)
            est.estado = LIQUIDADA
        if not r.sana:
            raise _Inconsistente(D_SIN_R_SANA)
    except _Inconsistente as exc:
        est.estado, est.motivo = INCONSISTENTE, exc.motivo
    return est


def evaluar(contrato_id: uuid.UUID, owner: uuid.UUID, datos: dict[str, dict[str, Any]]) -> Agregado:
    r = _evaluar_r(datos.get(R), contrato_id, id_nominal(owner, contrato_id, R))
    d = _evaluar_d(datos.get(D), contrato_id, id_nominal(owner, contrato_id, D), r)
    if r.estado == AUSENTE and d.estado == AUSENTE:
        par, motivo = PAR_AUSENCIA, None
    elif r.estado == AUSENTE:
        par, motivo = PAR_INCONSISTENTE, D_SIN_R_SANA
    elif r.estado == INCONSISTENTE:
        par, motivo = PAR_INCONSISTENTE, r.motivo
    elif d.estado == INCONSISTENTE:
        par, motivo = PAR_INCONSISTENTE, d.motivo
    elif d.estado == AUSENTE:
        par, motivo = PAR_SIN_DEPOSITO, None
    elif d.estado == ACTIVA:
        par, motivo = PAR_DEPOSITO_VIVO, None
    else:
        par, motivo = PAR_TERMINADA, None
    return Agregado(contrato_id, r, d, par, motivo)


def agregado(sesion: SesionMotor, contrato_id: uuid.UUID, owner: uuid.UUID | None = None) -> Agregado:
    owner = owner or owner_actual(sesion)
    return evaluar(contrato_id, owner, leer_agregados(sesion, [contrato_id], owner)[contrato_id])


# ------------------------------------------------------------------ funcion unica de clasificacion (CON §1)
@dataclass(frozen=True)
class Clasificacion:
    clase: str
    contrato_id: uuid.UUID | None = None
    rol: str | None = None
    agregado: Agregado | None = None

    @property
    def nominal(self) -> bool:
        return self.clase != NO_NOMINAL

    @property
    def estado_rol(self) -> EstadoNominal | None:
        if self.agregado is None:
            return None
        return self.agregado.r if self.rol == R else self.agregado.d


def clasificar(sesion: SesionMotor, entidad_id: uuid.UUID) -> Clasificacion:
    """NO_NOMINAL | NOMINAL_SANA | NOMINAL_INCONSISTENTE (paso 1 por identidad; paso 2 salud del par)."""
    owner = owner_actual(sesion)
    ident = identificar(sesion, entidad_id, owner)
    if ident is None:
        return Clasificacion(NO_NOMINAL)
    contrato_id, rol = ident
    agr = agregado(sesion, contrato_id, owner)
    clase = NOMINAL_INCONSISTENTE if agr.par == PAR_INCONSISTENTE else NOMINAL_SANA
    return Clasificacion(clase, contrato_id, rol, agr)


# ------------------------------------------------------------------ procedencia del contrato (§2.1)
def procedencia(sesion: SesionMotor, contrato_id: uuid.UUID) -> str:
    legacy = sesion.uno(
        "SELECT EXISTS (SELECT 1 FROM gapto.mapeos_importacion m WHERE m.registro_destino_id = %s "
        "               AND m.tabla_destino IN ('entidades', 'contratos')) "
        "    OR EXISTS (SELECT 1 FROM gapto.contratos c WHERE c.entidad_id = %s AND c.regla_renta_id IS NOT NULL) "
        "    OR EXISTS (SELECT 1 FROM gapto.mapeos_importacion f JOIN gapto.mapeos_importacion mc "
        "                 ON mc.registro_origen_id = f.registro_origen_id "
        "               WHERE mc.registro_destino_id = %s AND mc.tabla_destino IN ('entidades', 'contratos') "
        "                 AND f.transformacion_codigo LIKE '%%.fianza')",
        (contrato_id, contrato_id, contrato_id))[0]
    if legacy:
        return LEGACY_V3
    nuevo = sesion.uno(
        "SELECT EXISTS (SELECT 1 FROM gapto.auditoria a WHERE a.tabla = 'entidades' AND a.registro_id = %s "
        "AND a.accion = 'CREAR' AND a.request_id IS NOT NULL "
        "AND a.datos_despues -> 'intencion' ->> 'operacion' = 'CONTRATO_ALTA')", (contrato_id,))[0]
    return NUEVO if nuevo else INCIERTO
