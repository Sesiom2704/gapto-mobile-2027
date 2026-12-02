# ============================================================
# GAPTO MOBILE 2027
# Fichero: test_027_concurrencia.py
# Ruta: tests/database/test_027_concurrencia.py
# Descripción: FASE 03, frente de concurrencia READ COMMITTED. Batería de
#              concurrencia REAL sobre los constraint triggers diferidos que
#              bloquean al padre y sobre los EXCLUDE temporales. Usa varias
#              conexiones simultáneas, hace COMMIT de verdad y comprueba que
#              los bloqueos ocurren, no solo el estado final.
#
#              SOLO se ejecuta contra el laboratorio: exige la variable
#              GAPTO_CONCURRENCY_URL y que current_database() sea
#              gapto2027_cleanroom. Sin la variable, el módulo entero se
#              salta y la suite normal no cambia. Con la variable apuntando a
#              cualquier otra base, falla de forma explícita.
#
#              Rol: las operaciones bajo prueba se ejecutan como
#              gapto_runtime con contexto de tenant (camino real de
#              producción). Montaje, lectura del estado final y limpieza van
#              por una conexión administrativa separada como gapto_owner.
#
#              Cada caso emite una etiqueta:
#                PASS                        -> propiedad cumplida y bloqueo observado
#                PASS_WITH_EXPECTED_DEADLOCK -> 40P01 en una transacción, estado
#                                               final correcto y reintento completo
#                                               de la transacción con el resultado
#                                               correcto
#                FAIL_INTEGRITY              -> estado final que viola la invariante;
#                                               DETIENE el resto de la batería
#                FAIL_LIVENESS               -> operación legítima abortada, bloqueo
#                                               sin resolver o espera no justificada
#              Un resultado fuera de estas cuatro (p. ej. no se observa el
#              bloqueo que el caso exige) se marca NO_CLASIFICABLE y falla:
#              pasar sin bloquear es pasar por el motivo equivocado.
#
#              Casos:
#                C1  write-skew de suma desde vacío (participaciones), con barrera
#                C2  delta cero compensado por cierre de vigencia (vivacidad)
#                C3  write-skew temporal con conflicto directo de fila
#                C4  write-skew de atribuciones, camino INSERT (hija), con barrera
#                C4b atribuciones: INSERT en hija frente a UPDATE del padre
#                C5  EXCLUDE temporal con periodos incompatibles (regla_versiones)
#                C6  EXCLUDE temporal con periodos compatibles (vivacidad)
#                C7  deadlock multi-padre deliberado y reintento en orden fijo
#                C8  reversión autorreferente: dos reversiones que juntas superan
#                    el original (misma tabla, FK autorreferente), con barrera
#                C8b reversión autorreferente, control de vivacidad: dos
#                    reversiones que juntas caben; orden natural, sin espera
#                C9  transferencia: orden determinista de los DOS locks. Una
#                    tercera sesión (H) retiene el movimiento de salida para
#                    forzar la contención; el par invertido provocaría deadlock
#                    si los locks se tomaran por columna y no por LEAST/GREATEST
#                C10 BOLSA desde presupuesto_lineas: empate de prioridad, con barrera
#                C11 BOLSA desde presupuesto_linea_alcances: aparición del cruce
#                    de alcances, con barrera
#                C12 hmt: asignación confirmada y UPDATE de importe del movimiento
#                    que la deja fuera (revalidación desde el padre, 0270)
#                C13 inversión: asignación confirmada y UPDATE de importe_delta
#                C14 transferencia: cada transacción mueve una pata a la misma
#                    cuenta; válido por separado, inválido junto. Deadlock
#                    inherente de dos padres -> reintento completo
#                C15a-1/2 R-MON: moneda frente al primer movimiento, en los dos
#                    órdenes (FOR UPDATE frente al FOR KEY SHARE de la FK)
#                C15c-1/2 R-MON: moneda frente al primer saldo_apertura (misma
#                    fila: lock de tupla y OLD tras EPQ), en los dos órdenes
#                C16 R-TPN: UPDATE de naturaleza frente a INSERT de persona
#                C17 R-GAR: cambio de tipo del destino frente a INSERT de la
#                    garantía (dos padres bloqueados en orden de uuid)
#                C18 D-123 categorías X<->Y (advisory lock por owner)
#                C19 D-123 ciclo de longitud 3 construido desde dos sesiones
#                C20 D-123 owners distintos: NO deben bloquearse entre sí
#                C21 PARTE_DE X<->Y (caso propio, no equivalente a árboles)
#                C22 reversión B->A frente a convertir A en reversión de C
#                C23 reversiones A<->B (deadlock de dos padres -> reintento)
#                C24 cadena de presupuestos: UPDATE de versión del
#                    predecesor frente a UPDATE de versión del sucesor
#                    (write-skew que solo evita el advisory lock)
#                C25 bifurcación concurrente: la arbitra la UNIQUE (23505)
#                --- R7 / 0310 (D-169, D-170, D-171, D-172 §11) ---
#                C39 60 + 60 sobre porcion 100: write-skew canonico de D-169.
#                    Cada fila cabe; solo la suma delata. Con barrera.
#                C40 UPDATE concurrente de dos aportaciones ya confirmadas que
#                    juntas pasan de 80 a 160 sobre 100. Con barrera.
#                C41 relink concurrente: dos aportaciones que se mueven a la
#                    misma conciliacion destino; cada una cabe, juntas no.
#                C42 importe_asignado frente a aportacion confirmada: la
#                    violacion se crea DESDE EL PADRE (parent-side).
#                C43 hechos_financieros.moneda frente a conciliacion nueva sobre
#                    OTRO movimiento. Es el contraejemplo que descarto el
#                    movimiento como lock root: con root en el movimiento los
#                    conjuntos de locks son disjuntos y ambas confirman.
#                C44 movimientos_tesoreria.cuenta_id frente a INSERT de HMT
#                    sobre ese mismo movimiento (D-171 §9). La serializacion NO
#                    la aporta 0310: la aporta el anchor (cuenta_id, id) de
#                    0220/D-099, que hace de cuenta_id columna KEY y convierte
#                    el UPDATE en FOR UPDATE, incompatible con el FOR KEY SHARE
#                    del INSERT de la HMT.
#                C45 multi-hecho H1/H2 en orden de entrada INVERSO: la
#                    canonicalizacion de Hs ordena por uuid, de modo que el
#                    orden del array de entrada no debe introducir deadlock.
#                C46 residual H <-> M: el UPDATE de cuenta_id retiene M por el
#                    propio DML y pide H despues, mientras la otra via toma H y
#                    luego M. Ciclo aceptado por D-171 §7 bajo D-114/D-143/D-159.
#              Clasificaciones, inversiones y regiones se cubren por equivalencia
#              estructural con C18-C20 (test_032, D-115).
#              C15b (moneda frente al primer cierre_saldos_cuenta) se acepta por
#              equivalencia estructural con C15a, verificada en test_028: el
#              cierre es append-only y el caso dejaría residuo imborrable.
#
#              Matriz de cobertura por TOPOLOGÍA de lock (no por tabla):
#                un padre + suma de hijas ........................ C1-C4b
#                padre e hijas en la misma tabla (autorreferencia) C8, C8b
#                dos padres bloqueados en orden determinista ..... C9
#                conflicto por JOIN provocado desde la línea ..... C10
#                conflicto por JOIN provocado desde el alcance ... C11
#                deadlock multi-padre inevitable ................. C7
#                hija confirmada frente a UPDATE del padre ...... C12, C13, C16
#                dos padres movidos a la vez (deadlock) .......... C14
#                FOR UPDATE del padre frente a KEY SHARE de FK .. C15a
#                misma fila (lock de tupla y EPQ) ................ C15c
#                hija que bloquea dos padres frente a su UPDATE .. C17
#                advisory lock de grafo (mismo / distinto owner) . C18-C21
#                lock de fila del original frente a su UPDATE ... C22
#                validación cruzada de dos filas sin fila común . C24
#                UNIQUE declarativa bajo concurrencia ............ C25
#              entidad_participaciones, inversion_asignaciones_efecto y
#              hecho_movimientos_tesoreria se aceptan por EQUIVALENCIA
#              ESTRUCTURAL verificada estáticamente en test_028, no por prueba
#              empírica concurrente.
#
#              BARRERA. En C1/C4/C4b, A ejecuta SET CONSTRAINTS ALL IMMEDIATE:
#              su validación se ejecuta en ese instante y toma el lock del
#              padre, que retiene hasta terminar, igual que ocurre dentro de
#              su COMMIT. Así el solape entre validaciones es determinista y
#              no depende del azar de dos COMMIT casi simultáneos.
#
#              El modo de lock del padre que usan las funciones de invariante
#              se registra como propiedad (no se afirma), para poder leer los
#              resultados con el código realmente instalado.
#
#              Residuo aceptado: el tenant de laboratorio (usuario + actor
#              self) persiste entre ejecuciones porque
#              fn_check_actor_self_unico impide borrar el actor self. Todo lo
#              demás que crea cada caso se borra en su finally; el último
#              test verifica que no queda residuo.
#
# PRECONDICIÓN: cadena 0001..0285 aplicada en gapto2027_cleanroom (C1-C11
#              requieren 0250; C12-C17, 0270; C18-C25, 0280; C26-C31, 0285).
# Versión: 0.8.0  -- F06 T4 · refuerzos B3, H-B3-13 (mandato 7ed3a168…
#              continuado por 5a4e2388…): la comprobacion de residuos pasa a
#              _comprobar_sin_residuos(lab); test_c27_99 se conserva en su
#              sitio y se anade test_c27_zz_sin_residuos_final, el ULTIMO del
#              fichero, para cubrir tambien C32..C38b y cualquier caso posterior.
# Versión: 0.7.1  -- C40 partia de 40+40 sobre porcion 100 y subia cada
#              aportacion a 80: 80+40=120, de modo que cada UPDATE violaba la
#              invariante POR SI SOLO y ambas sesiones eran rechazadas sin
#              contender (FAIL_LIVENESS correcto del arnes, error aritmetico del
#              caso). Pasa a 20+20 subiendo cada una a 60: 60+20=80 cabe y
#              60+60=120 no. Sin cambios en el resto.
# Versión: 0.7.0  -- R7 / 0310. Casos C39..C46 sobre la invariante agregada de
#              aportaciones frente a porcion conciliada (D-169/D-170/D-171).
#              Lock root: la fila de hechos_financieros con FOR NO KEY UPDATE.
#              CORRECCION NECESARIA DE limpiar(): hecho_aportaciones_pago es
#              hija de hecho_movimientos_tesoreria con ON DELETE RESTRICT y no
#              se borraba. Sin este arreglo el primer caso de R7 dejaria el
#              laboratorio bloqueado para todos los siguientes.
#              nueva_cuenta y nuevo_hecho aceptan moneda; por defecto 'EUR', de
#              modo que ningun caso anterior cambia de comportamiento.
# Versión: 0.6.0  -- 0290/D-080: casos C32..C38 sobre inversión principal,
#              destinos dentro de la rama y el advisory (INVERSIONES, owner)
#              como único lock root tras P4. La limpieza cubre ahora
#              hecho_entidades y deshace la jerarquía de inversiones antes
#              de borrar entidades, porque inversion_padre_entidad_id es
#              RESTRICT. 0.5.1 -- 0288: INS_ASIG_INV informa owner_user_id
#              y hecho_id.
# Versión: 0.5.0  -- añade C26-C31 (0285). C10 y C11 CAMBIAN DE TOPOLOGÍA: la
#                   congelación F(a) es un BEFORE que toma la fila del
#                   presupuesto con FOR NO KEY UPDATE durante el propio DML, de
#                   modo que la segunda sesión ya no puede preparar su
#                   escritura en paralelo y queda bloqueada antes de la
#                   barrera; pasan de _caso_con_barrera a
#                   _caso_segunda_bloqueada, sin perder la invariante que
#                   demuestran. El oráculo `empates_bolsa` pasa al predicado
#                   D-121 de 0285 (jerarquía, naturaleza, entidad conservadora
#                   y prioridad NULL). Nuevo helper de presupuesto por owner y
#                   limpieza de líneas/alcances del segundo owner. C30a retira
#                   los alcances antes de borrar la línea (FK RESTRICT: sin eso
#                   la sesión A abortaba con 23503 y el caso no demostraba
#                   nada). El caso "deriva D-122 x activación" no es ejecutable
#                   aquí por residuo imborrable y se sustituye por equivalencia
#                   estructural documentada junto a C30b.
#                   v0.4.0: añade C18-C25 (0280). _caso_segunda_bloqueada admite
#                   SQLSTATE de rechazo configurables (23505 solo en C25), el
#                   resultado SIN_BLOQUEO (C20) y el owner de la sesión B; un
#                   segundo owner temporal (usuario sin actor self) se crea y
#                   se borra en el caso; limpieza de hecho_relaciones.
#                   v0.3.0: añade C12-C17 (F03-02 / 0270) con la plantilla
#                   _caso_segunda_bloqueada, limpieza de hmt, inversiones,
#                   entidades y garantías, y amplía el control de residuos.
#                   v0.2.0: añade C8, C8b, C9, C10 y C11 (topologías de lock no
#                   cubiertas por C1-C7) y la sesión H para C9.
#                   v0.1.0: C1-C7.
# ============================================================

from __future__ import annotations

import os
import threading
import time
import uuid
from dataclasses import dataclass, field
from datetime import date, timedelta
from decimal import Decimal

import psycopg
import pytest
from psycopg import pq

URL = os.getenv("GAPTO_CONCURRENCY_URL")

pytestmark = pytest.mark.skipif(
    not URL,
    reason="GAPTO_CONCURRENCY_URL no definida: la batería de concurrencia solo se "
    "ejecuta contra el laboratorio gapto2027_cleanroom",
)

BASE_LABORATORIO = "gapto2027_cleanroom"
OWNER_LAB = "c0270000-0000-4000-8000-000000000001"
OWNER_LAB2 = "c0270000-0000-4000-8000-000000000003"
SELF_LAB = "c0270000-0000-4000-8000-000000000002"

ETIQUETAS = ("PASS", "PASS_WITH_EXPECTED_DEADLOCK", "FAIL_INTEGRITY", "FAIL_LIVENESS")
SQLSTATE_INVARIANTE = "P0001"
SQLSTATE_DEADLOCK = "40P01"
SQLSTATE_EXCLUSION = "23P01"
SQLSTATE_UNICIDAD = "23505"
SQLSTATES_VIVACIDAD = {"55P03", "57014", "TIMEOUT_ORQUESTADOR"}

D_ENE = date(2026, 1, 1)
D_MAR = date(2026, 3, 1)
D_JUN_FIN = date(2026, 6, 30)
D_JUL = date(2026, 7, 1)
D_AGO_FIN = date(2026, 8, 31)
D_SEP = date(2026, 9, 1)
D_SEP_FIN = date(2026, 9, 30)
D_DIC_FIN = date(2026, 12, 31)

INS_CP = (
    "INSERT INTO gapto.cuenta_participaciones "
    "(cuenta_id, actor_id, porcentaje, vigente_desde, vigente_hasta) "
    "VALUES (%s, %s, %s, %s, %s)"
)
UPD_CP_HASTA = "UPDATE gapto.cuenta_participaciones SET vigente_hasta = %s WHERE id = %s"
INS_ATR = (
    "INSERT INTO gapto.efecto_atribuciones "
    "(efecto_id, actor_id, importe_atribuido, criterio_atribucion) "
    "VALUES (%s, %s, %s, 'MANUAL')"
)
UPD_EFECTO_IMPORTE = "UPDATE gapto.hecho_efectos SET importe_delta = %s WHERE id = %s"
INS_RV = (
    "INSERT INTO gapto.regla_versiones "
    "(regla_id, vigente_desde, vigente_hasta, tipo_hecho_id, flujo_tesoreria_esperado, "
    " moneda, fecha_modo, importe_modo, presupuestable) "
    "VALUES (%s, %s, %s, %s, 'SIN_MOVIMIENTO', 'EUR', 'ANCLA', 'MANUAL', true)"
)
INS_REVERSION = (
    "INSERT INTO gapto.movimientos_tesoreria "
    "(cuenta_id, fecha_movimiento, importe, confirmado_at, clase_movimiento, "
    " reversion_de_movimiento_id) "
    "VALUES (%s, CURRENT_DATE, %s, now(), 'OPERACION', %s)"
)
INS_TRANSFERENCIA = (
    "INSERT INTO gapto.transferencias (movimiento_salida_id, movimiento_entrada_id) "
    "VALUES (%s, %s)"
)
UPD_LINEA_PRIORIDAD = "UPDATE gapto.presupuesto_lineas SET prioridad_consumo = %s WHERE id = %s"
INS_ALCANCE_DESC = ("INSERT INTO gapto.presupuesto_linea_alcances (presupuesto_linea_id, categoria_id, "
                    "incluir_descendientes) VALUES (%s, %s, %s)")
UPD_LINEA_NATURALEZA = "UPDATE gapto.presupuesto_lineas SET naturaleza_economica = %s WHERE id = %s"
UPD_PRESUPUESTO_ESTADO = "UPDATE gapto.presupuestos SET estado = %s WHERE id = %s"
DEL_LINEA = "DELETE FROM gapto.presupuesto_lineas WHERE id = %s"
DEL_ALCANCES_DE_LINEA = "DELETE FROM gapto.presupuesto_linea_alcances WHERE presupuesto_linea_id = %s"
INS_LINEA_BOLSA = ("INSERT INTO gapto.presupuesto_lineas (presupuesto_id, tipo_linea, naturaleza_economica, "
                   "prioridad_consumo, importe_objetivo, metodo_estimacion) "
                   "VALUES (%s, 'BOLSA', 'GASTO', %s, 100, 'MANUAL')")
INS_ALCANCE = (
    "INSERT INTO gapto.presupuesto_linea_alcances (presupuesto_linea_id, categoria_id) "
    "VALUES (%s, %s)"
)
INS_HMT = (
    "INSERT INTO gapto.hecho_movimientos_tesoreria (hecho_id, movimiento_tesoreria_id, "
    "importe_asignado) VALUES (%s, %s, %s)"
)
UPD_MOV_IMPORTE = "UPDATE gapto.movimientos_tesoreria SET importe = %s WHERE id = %s"
UPD_MOV_CUENTA = "UPDATE gapto.movimientos_tesoreria SET cuenta_id = %s WHERE id = %s"
# --- R7 / 0310 ---
INS_APORTACION = (
    "INSERT INTO gapto.hecho_aportaciones_pago "
    "(id, hecho_id, actor_id, importe, criterio_aportacion, hecho_movimiento_tesoreria_id) "
    "VALUES (%s, %s, %s, %s, 'MANUAL', %s)")
UPD_APORTACION_IMPORTE = "UPDATE gapto.hecho_aportaciones_pago SET importe = %s WHERE id = %s"
UPD_APORTACION_HMT = (
    "UPDATE gapto.hecho_aportaciones_pago SET hecho_movimiento_tesoreria_id = %s WHERE id = %s")
UPD_HMT_ASIGNADO = (
    "UPDATE gapto.hecho_movimientos_tesoreria SET importe_asignado = %s WHERE id = %s")
UPD_HECHO_MONEDA = "UPDATE gapto.hechos_financieros SET moneda = %s WHERE id = %s"
INS_ASIG_INV = (
    # 0288 anade los localizadores de tenant owner_user_id y hecho_id, NOT NULL.
    "INSERT INTO gapto.inversion_asignaciones_efecto (efecto_inversion_id, "
    "inversion_entidad_id, importe_asignado, owner_user_id, hecho_id) "
    "VALUES (%s, %s, %s, %s, %s)"
)
INS_PRINCIPAL_INV = (
    "INSERT INTO gapto.hecho_entidades (owner_user_id, hecho_id, efecto_id, entidad_id, "
    "tipo_relacion, principal) VALUES (%s, %s, %s, %s, 'AFECTA_A', true)"
)
UPD_PRINCIPAL_OFF = (
    "UPDATE gapto.hecho_entidades SET principal = false "
    "WHERE efecto_id = %s AND entidad_id = %s"
)
UPD_INV_PADRE = (
    "UPDATE gapto.inversiones SET inversion_padre_entidad_id = %s WHERE entidad_id = %s"
)
UPD_EFECTO_TIPO = "UPDATE gapto.hecho_efectos SET tipo_efecto = %s WHERE id = %s"
UPD_ASIG_EFECTO = (
    "UPDATE gapto.inversion_asignaciones_efecto SET efecto_inversion_id = %s, hecho_id = %s "
    "WHERE efecto_inversion_id = %s AND inversion_entidad_id = %s"
)
INS_MOVIMIENTO = (
    "INSERT INTO gapto.movimientos_tesoreria (cuenta_id, fecha_movimiento, importe, "
    "confirmado_at, clase_movimiento) VALUES (%s, CURRENT_DATE, %s, now(), 'OPERACION')"
)
UPD_CUENTA_MONEDA = "UPDATE gapto.cuentas SET moneda = %s WHERE id = %s"
UPD_CUENTA_APERTURA = (
    "UPDATE gapto.cuentas SET saldo_apertura = 0, fecha_inicio_ledger = CURRENT_DATE WHERE id = %s"
)
UPD_TERCERO_NATURALEZA = "UPDATE gapto.terceros SET naturaleza = %s WHERE id = %s"
INS_PERSONA = "INSERT INTO gapto.tercero_personas (tercero_id) VALUES (%s)"
INS_GARANTIA = (
    "INSERT INTO gapto.entidad_relaciones (entidad_origen_id, entidad_destino_id, tipo_relacion) "
    "VALUES (%s, %s, 'GARANTIZADA_POR')"
)
SET_IMMEDIATE = ("SET CONSTRAINTS ALL IMMEDIATE", None)
SET_DEFERRED = ("SET CONSTRAINTS ALL DEFERRED", None)
COMMIT = ("COMMIT", None)

_ESTADO = {"detenida_por": None}


# ------------------------------------------------------------
# Oráculos independientes de los triggers
# ------------------------------------------------------------

def suma_participacion_valida(filas: list[tuple]) -> bool:
    """Misma semántica que D-107, calculada fuera de la base.

    Cero filas = propiedad no modelada = válido. Con filas, la suma debe ser
    exactamente 100 en cada instante muestreado dentro del intervalo cubierto,
    muestreando vigente_desde y vigente_hasta + 1 día.
    """
    if not filas:
        return True
    inicio = min(desde for desde, _, _ in filas)
    abierto = any(hasta is None for _, hasta, _ in filas)
    fin = None if abierto else max(hasta for _, hasta, _ in filas)
    puntos = {desde for desde, _, _ in filas}
    puntos |= {hasta + timedelta(days=1) for _, hasta, _ in filas if hasta is not None}
    for punto in puntos:
        if punto < inicio or (fin is not None and punto > fin):
            continue
        suma = sum(
            (pct for desde, hasta, pct in filas
             if desde <= punto and (hasta is None or hasta >= punto)),
            Decimal(0),
        )
        if suma != 100:
            return False
    return True


def atribucion_parcial_valida(importe_delta: Decimal, suma: Decimal) -> bool:
    if abs(suma) > abs(importe_delta):
        return False
    if suma != 0 and (suma > 0) != (importe_delta > 0):
        return False
    return True


def versiones_sin_solape(filas: list[tuple]) -> bool:
    """Rangos cerrados [desde, hasta]; hasta NULL = abierto."""
    rangos = sorted(filas, key=lambda fila: fila[0])
    for (d1, h1), (d2, _h2) in zip(rangos, rangos[1:]):
        if h1 is None or d2 <= h1:
            return False
    return True


# ------------------------------------------------------------
# Orquestación
# ------------------------------------------------------------

@dataclass
class Operacion:
    sesion: "Sesion"
    pasos: list
    t0: float = 0.0
    t1: float | None = None
    sqlstate: str | None = None
    error: str | None = None
    paso_fallido: int | None = None
    hecho: threading.Event = field(default_factory=threading.Event)

    @property
    def ok(self) -> bool:
        return self.hecho.is_set() and self.sqlstate is None

    @property
    def duracion(self) -> float | None:
        return None if self.t1 is None else round(self.t1 - self.t0, 3)


class Sesion:
    def __init__(self, nombre: str, lock_timeout_ms: int, statement_timeout_ms: int) -> None:
        self.nombre = nombre
        self._lock_timeout_ms = lock_timeout_ms
        self._statement_timeout_ms = statement_timeout_ms
        self.conn: psycopg.Connection | None = None
        self.pid: int | None = None
        self.conectar()

    def conectar(self) -> None:
        if self.conn is not None and not self.conn.closed:
            self.conn.close()
        self.conn = psycopg.connect(URL, autocommit=True)
        with self.conn.cursor() as cursor:
            cursor.execute("SELECT set_config('lock_timeout', %s, false)",
                           (f"{self._lock_timeout_ms}ms",))
            cursor.execute("SELECT set_config('statement_timeout', %s, false)",
                           (f"{self._statement_timeout_ms}ms",))
            cursor.execute("SELECT set_config('idle_in_transaction_session_timeout', '300s', false)")
            cursor.execute("SELECT pg_backend_pid()")
            (self.pid,) = cursor.fetchone()

    def sql(self, consulta: str, parametros: tuple | list | None = None) -> list[tuple]:
        with self.conn.cursor() as cursor:
            cursor.execute(consulta, parametros)
            return cursor.fetchall() if cursor.description else []

    def abrir_runtime(self, owner: str = OWNER_LAB) -> None:
        self.sql("BEGIN")
        self.sql("SET LOCAL ROLE gapto_runtime")
        self.sql("SELECT set_config('gapto.owner_user_id', %s, true)", (owner,))

    def abortar(self) -> None:
        if self.conn is None or self.conn.closed or self.conn.broken:
            self.conectar()
            return
        if self.conn.info.transaction_status != pq.TransactionStatus.IDLE:
            try:
                self.sql("ROLLBACK")
            except psycopg.Error:
                self.conectar()

    def cancelar(self) -> None:
        cancelar = getattr(self.conn, "cancel_safe", None) or self.conn.cancel
        try:
            cancelar()
        except Exception:
            pass


class Monitor:
    """Muestrea pg_stat_activity en su propia conexión y registra esperas de lock."""

    PERIODO = 0.02

    def __init__(self, sesion: Sesion) -> None:
        self.sesion = sesion
        self._parar = threading.Event()
        self._hilo: threading.Thread | None = None
        self._mutex = threading.Lock()
        self.pids: list[int] = []
        self.registro: dict[int, dict] = {}
        self.ultimo: dict[int, bool] = {}

    def iniciar(self, pids: list[int]) -> None:
        self.detener()
        self.pids = list(pids)
        self.registro = {pid: {"segundos": 0.0, "eventos": set(), "bloqueadores": set()}
                         for pid in self.pids}
        self.ultimo = {pid: False for pid in self.pids}
        self._parar.clear()
        self._hilo = threading.Thread(target=self._bucle, daemon=True)
        self._hilo.start()

    def detener(self) -> None:
        if self._hilo is not None:
            self._parar.set()
            self._hilo.join(timeout=5)
            self._hilo = None

    def _bucle(self) -> None:
        anterior = time.monotonic()
        while not self._parar.is_set():
            ahora = time.monotonic()
            try:
                filas = self.sesion.sql(
                    "SELECT pid, wait_event_type, wait_event, pg_blocking_pids(pid) "
                    "FROM pg_catalog.pg_stat_activity WHERE pid = ANY(%s)",
                    (self.pids,),
                )
            except psycopg.Error:
                filas = []
            with self._mutex:
                vistos = set()
                for pid, tipo, evento, bloqueadores in filas:
                    vistos.add(pid)
                    en_lock = tipo == "Lock"
                    if en_lock:
                        registro = self.registro[pid]
                        registro["segundos"] += ahora - anterior
                        registro["eventos"].add(evento)
                        registro["bloqueadores"].update(bloqueadores or [])
                    self.ultimo[pid] = en_lock
                for pid in self.pids:
                    if pid not in vistos:
                        self.ultimo[pid] = False
            anterior = ahora
            time.sleep(self.PERIODO)

    def en_espera(self, pid: int) -> bool:
        with self._mutex:
            return self.ultimo.get(pid, False)

    def resumen(self, pid: int) -> str:
        with self._mutex:
            registro = self.registro.get(pid)
            if not registro or registro["segundos"] == 0:
                return "sin_espera"
            return (f"{registro['segundos']:.2f}s"
                    f"[{','.join(sorted(registro['eventos']))}]")

    def segundos(self, pid: int) -> float:
        with self._mutex:
            registro = self.registro.get(pid)
            return registro["segundos"] if registro else 0.0


class Laboratorio:
    def __init__(self) -> None:
        self.admin = Sesion("ADMIN", 60000, 120000)
        self._preflight()
        lock_timeout_ms = int(max(20.0, 5 * self.deadlock_s) * 1000)
        self.espera_maxima = max(40.0, 10 * self.deadlock_s)
        self.ventana = self.deadlock_s + 1.5
        statement_ms = int((self.espera_maxima + 15) * 1000)
        self.a = Sesion("A", lock_timeout_ms, statement_ms)
        self.b = Sesion("B", lock_timeout_ms, statement_ms)
        self.h = Sesion("H", lock_timeout_ms, statement_ms)
        self.monitor = Monitor(Sesion("MON", 10000, 10000))
        self.creados: dict[str, list[str]] = {}
        self._asegurar_tenant()

    # ---------- preflight ----------

    def _preflight(self) -> None:
        (base,) = self.admin.sql("SELECT current_database()")[0]
        if base != BASE_LABORATORIO:
            pytest.fail(
                f"GAPTO_CONCURRENCY_URL apunta a '{base}'. Esta batería hace COMMIT "
                f"real y solo puede ejecutarse contra '{BASE_LABORATORIO}'."
            )
        pid_1 = self.admin.sql("SELECT pg_backend_pid()")[0][0]
        pid_2 = self.admin.sql("SELECT pg_backend_pid()")[0][0]
        if pid_1 != pid_2:
            pytest.fail(
                "El backend cambia entre sentencias: la conexión pasa por un pooler en "
                "modo transacción. Usa conexión directa o pooler en modo sesión."
            )
        (self.version,) = self.admin.sql("SHOW server_version")[0]
        (ms,) = self.admin.sql(
            "SELECT setting::numeric FROM pg_catalog.pg_settings WHERE name = 'deadlock_timeout'"
        )[0]
        self.deadlock_s = float(ms) / 1000.0
        (aislamiento,) = self.admin.sql("SHOW default_transaction_isolation")[0]
        if aislamiento != "read committed":
            pytest.fail(f"default_transaction_isolation={aislamiento}; el baseline exige READ COMMITTED")
        faltan = self.admin.sql("""
            SELECT r FROM unnest(ARRAY['gapto_owner','gapto_runtime']) AS r
             WHERE NOT pg_catalog.pg_has_role(current_user, r, 'SET')
        """)
        if faltan:
            pytest.fail(f"el rol de conexión no puede asumir {[f[0] for f in faltan]}")
        requeridos = [
            ("gapto.cuenta_participaciones", "INSERT"), ("gapto.cuenta_participaciones", "UPDATE"),
            ("gapto.efecto_atribuciones", "INSERT"), ("gapto.hecho_efectos", "UPDATE"),
            ("gapto.cuentas", "UPDATE"), ("gapto.regla_versiones", "INSERT"),
            ("gapto.hecho_movimientos_tesoreria", "INSERT"), ("gapto.movimientos_tesoreria", "UPDATE"),
            ("gapto.inversion_asignaciones_efecto", "INSERT"), ("gapto.terceros", "UPDATE"),
            ("gapto.tercero_personas", "INSERT"), ("gapto.entidades", "UPDATE"),
            ("gapto.entidad_relaciones", "INSERT"), ("gapto.propiedades", "DELETE"),
            ("gapto.servicios", "INSERT"), ("gapto.hecho_relaciones", "INSERT"),
            ("gapto.presupuestos", "UPDATE"), ("gapto.categorias_financieras", "UPDATE"),
        ]
        sin_privilegio = [
            f"{tabla}:{priv}" for tabla, priv in requeridos
            if not self.admin.sql("SELECT has_table_privilege('gapto_runtime', %s, %s)",
                                  (tabla, priv))[0][0]
        ]
        if sin_privilegio:
            pytest.fail(f"gapto_runtime carece de {sin_privilegio}")
        (fuente,) = self.admin.sql("""
            SELECT p.prosrc FROM pg_catalog.pg_proc p
              JOIN pg_catalog.pg_namespace n ON n.oid = p.pronamespace
             WHERE n.nspname = 'gapto' AND p.proname = 'fn_check_participacion_suma'
        """)[0]
        fuente_min = " ".join(fuente.upper().split())
        if "FOR NO KEY UPDATE" in fuente_min:
            self.modo_lock = "FOR NO KEY UPDATE"
        elif "FOR UPDATE" in fuente_min:
            self.modo_lock = "FOR UPDATE"
        else:
            self.modo_lock = "desconocido"

    def _asegurar_tenant(self) -> None:
        self.tx_owner([
            ("INSERT INTO gapto.usuarios (id, email, nombre) "
             "VALUES (%s, 'c027-lab@example.invalid', 'Laboratorio concurrencia') "
             "ON CONFLICT (id) DO NOTHING", (OWNER_LAB,)),
            ("INSERT INTO gapto.actores_financieros (id, owner_user_id, tercero_id) "
             "VALUES (%s, %s, NULL) ON CONFLICT (id) DO NOTHING", (SELF_LAB, OWNER_LAB)),
        ])
        filas = self.leer("SELECT id FROM gapto.tipos_hecho WHERE codigo = 'GASTO'")
        assert filas, "falta el tipo de hecho GASTO (seed 0150)"
        self.tipo_gasto = str(filas[0][0])

    # ---------- administración como gapto_owner ----------

    def tx_owner(self, sentencias: list[tuple], owner: str = OWNER_LAB) -> list[list[tuple]]:
        resultados = []
        self.admin.abortar()
        self.admin.sql("BEGIN")
        try:
            self.admin.sql("SET LOCAL ROLE gapto_owner")
            self.admin.sql("SELECT set_config('gapto.owner_user_id', %s, true)", (owner,))
            for consulta, parametros in sentencias:
                resultados.append(self.admin.sql(consulta, parametros))
            self.admin.sql("COMMIT")
        except BaseException:
            self.admin.abortar()
            raise
        return resultados

    def leer(self, consulta: str, parametros: tuple | None = None) -> list[tuple]:
        return self.tx_owner([(consulta, parametros)])[0]

    def _anotar(self, clase: str, identificador: str) -> str:
        self.creados.setdefault(clase, []).append(identificador)
        return identificador

    def nueva_cuenta(self, moneda: str = "EUR") -> str:
        cuenta = self._anotar("cuentas", str(uuid.uuid4()))
        self.tx_owner([(
            "INSERT INTO gapto.cuentas (id, owner_user_id, nombre, tipo, naturaleza, moneda, "
            "computa_liquidez, computa_patrimonio, permite_negativo) "
            "VALUES (%s, %s, 'Cuenta C027', 'CORRIENTE', 'ACTIVO', %s, true, true, false)",
            (cuenta, OWNER_LAB, moneda),
        )])
        return cuenta

    def nuevo_actor(self) -> str:
        tercero = self._anotar("terceros", str(uuid.uuid4()))
        actor = self._anotar("actores", str(uuid.uuid4()))
        self.tx_owner([
            ("INSERT INTO gapto.terceros (id, owner_user_id, nombre, naturaleza) "
             "VALUES (%s, %s, 'Tercero C027', 'PERSONA')", (tercero, OWNER_LAB)),
            ("INSERT INTO gapto.actores_financieros (id, owner_user_id, tercero_id) "
             "VALUES (%s, %s, %s)", (actor, OWNER_LAB, tercero)),
        ])
        return actor

    def participacion_inicial(self, filas: list[tuple]) -> list[str]:
        """Inserta y confirma participaciones de partida; devuelve sus ids."""
        resultados = self.tx_owner([(INS_CP + " RETURNING id", fila) for fila in filas])
        return [str(r[0][0]) for r in resultados]

    def nuevo_efecto_parcial(self, importe: Decimal) -> str:
        hecho = self._anotar("hechos", str(uuid.uuid4()))
        efecto = str(uuid.uuid4())
        self.tx_owner([
            ("INSERT INTO gapto.hechos_financieros (id, owner_user_id, tipo_hecho_id, "
             "fecha_hecho, concepto, moneda, estado_localizacion, presupuestable) "
             "VALUES (%s, %s, %s, CURRENT_DATE, 'Hecho C027', 'EUR', 'NO_APLICA', true)",
             (hecho, OWNER_LAB, self.tipo_gasto)),
            ("INSERT INTO gapto.hecho_efectos (id, hecho_id, tipo_efecto, importe_delta, "
             "estado_atribucion) VALUES (%s, %s, 'GASTO', %s, 'PARCIAL')",
             (efecto, hecho, importe)),
        ])
        return efecto

    def nueva_regla(self) -> str:
        regla = self._anotar("reglas", str(uuid.uuid4()))
        self.tx_owner([(
            "INSERT INTO gapto.reglas_financieras (id, owner_user_id, nombre) "
            "VALUES (%s, %s, 'Regla C027')", (regla, OWNER_LAB),
        )])
        return regla

    def nuevo_movimiento(self, cuenta: str, importe: Decimal,
                         reversion_de: str | None = None) -> str:
        movimiento = str(uuid.uuid4())
        self.tx_owner([(
            "INSERT INTO gapto.movimientos_tesoreria (id, cuenta_id, fecha_movimiento, "
            "importe, confirmado_at, clase_movimiento, reversion_de_movimiento_id) "
            "VALUES (%s, %s, CURRENT_DATE, %s, now(), 'OPERACION', %s)",
            (movimiento, cuenta, importe, reversion_de),
        )])
        return movimiento

    def nuevo_presupuesto(self) -> str:
        presupuesto = self._anotar("presupuestos", str(uuid.uuid4()))
        self.tx_owner([(
            "INSERT INTO gapto.presupuestos (id, owner_user_id, periodo_desde, periodo_hasta, "
            "moneda, perspectiva, version_presupuesto) "
            "VALUES (%s, %s, DATE '2026-01-01', DATE '2026-12-31', 'EUR', 'TOTAL', 1)",
            (presupuesto, OWNER_LAB),
        )])
        return presupuesto

    def nuevo_presupuesto_de(self, owner: str, anio: int = 2028) -> str:
        """Presupuesto BORRADOR de un owner concreto (C29 usa el segundo)."""
        presupuesto = self._anotar("presupuestos" if owner == OWNER_LAB else "presupuestos2", str(uuid.uuid4()))
        self.tx_owner([(
            "INSERT INTO gapto.presupuestos (id, owner_user_id, periodo_desde, periodo_hasta, "
            "moneda, perspectiva, version_presupuesto) "
            "VALUES (%s, %s, make_date(%s, 1, 1), make_date(%s, 12, 31), 'EUR', 'TOTAL', 1)",
            (presupuesto, owner, anio, anio),
        )], owner=owner)
        return presupuesto

    def nueva_bolsa_de(self, presupuesto: str, prioridad: int | None, alcances: list[tuple],
                       owner: str = OWNER_LAB, naturaleza: str = "GASTO") -> str:
        """alcances: lista de (categoria_id, incluir_descendientes)."""
        linea = str(uuid.uuid4())
        sentencias = [(
            "INSERT INTO gapto.presupuesto_lineas (id, presupuesto_id, tipo_linea, "
            "naturaleza_economica, prioridad_consumo, importe_objetivo, metodo_estimacion) "
            "VALUES (%s, %s, 'BOLSA', %s, %s, 100, 'MANUAL')",
            (linea, presupuesto, naturaleza, prioridad),
        )]
        sentencias += [(INS_ALCANCE_DESC, (linea, categoria, descendientes))
                       for categoria, descendientes in alcances]
        self.tx_owner(sentencias, owner=owner)
        return linea

    def estado_presupuesto(self, presupuesto: str) -> str:
        return self.leer("SELECT estado FROM gapto.presupuestos WHERE id = %s", (presupuesto,))[0][0]

    def lineas_de(self, presupuesto: str) -> int:
        return self.leer("SELECT count(*) FROM gapto.presupuesto_lineas WHERE presupuesto_id = %s",
                         (presupuesto,))[0][0]

    def nueva_categoria(self, padre: str | None = None, owner: str = OWNER_LAB) -> str:
        categoria = self._anotar("categorias" if owner == OWNER_LAB else "categorias2", str(uuid.uuid4()))
        self.tx_owner([(
            "INSERT INTO gapto.categorias_financieras (id, owner_user_id, parent_id, nombre, ambito, "
            "presupuestable_default) VALUES (%s, %s, %s, %s, 'GASTO', true)",
            (categoria, owner, padre, f"Categoria C027 {categoria}"),
        )], owner=owner)
        return categoria

    def segundo_owner(self) -> str:
        """Usuario temporal sin actor self (el trigger de actor self solo actúa
        sobre actores_financieros): se puede borrar al limpiar, sin residuo."""
        self.creados.setdefault("owner2", [OWNER_LAB2])
        self.tx_owner([("INSERT INTO gapto.usuarios (id, email, nombre) "
                        "VALUES (%s, 'c027-lab2@example.invalid', 'Laboratorio 2') ON CONFLICT (id) DO NOTHING",
                        (OWNER_LAB2,))], owner=OWNER_LAB2)
        return OWNER_LAB2

    def presupuesto_version(self, version: int, reemplaza: str | None = None) -> str:
        presupuesto = self._anotar("presupuestos", str(uuid.uuid4()))
        self.tx_owner([(
            "INSERT INTO gapto.presupuestos (id, owner_user_id, periodo_desde, periodo_hasta, "
            "moneda, perspectiva, version_presupuesto, reemplaza_presupuesto_id) "
            "VALUES (%s, %s, DATE '2025-01-01', DATE '2025-12-31', 'EUR', 'TOTAL', %s, %s)",
            (presupuesto, OWNER_LAB, version, reemplaza),
        )])
        return presupuesto

    def nueva_bolsa(self, presupuesto: str, prioridad: int, categorias: list[str]) -> str:
        linea = str(uuid.uuid4())
        sentencias = [(
            "INSERT INTO gapto.presupuesto_lineas (id, presupuesto_id, tipo_linea, "
            "naturaleza_economica, prioridad_consumo, importe_objetivo, metodo_estimacion) "
            "VALUES (%s, %s, 'BOLSA', 'GASTO', %s, 100, 'MANUAL')",
            (linea, presupuesto, prioridad),
        )]
        sentencias += [(INS_ALCANCE, (linea, categoria)) for categoria in categorias]
        self.tx_owner(sentencias)
        return linea

    def nuevo_hecho(self, moneda: str = "EUR") -> str:
        hecho = self._anotar("hechos", str(uuid.uuid4()))
        self.tx_owner([(
            "INSERT INTO gapto.hechos_financieros (id, owner_user_id, tipo_hecho_id, "
            "fecha_hecho, concepto, moneda, estado_localizacion, presupuestable) "
            "VALUES (%s, %s, %s, CURRENT_DATE, 'Hecho C027', %s, 'NO_APLICA', true)",
            (hecho, OWNER_LAB, self.tipo_gasto, moneda),
        )])
        return hecho

    # ---------- R7 / 0310: conciliaciones y aportaciones ----------

    def nueva_conciliacion(self, hecho: str, movimiento: str, importe: Decimal) -> str:
        """Conciliacion ya confirmada. El UNIQUE (hecho_id, movimiento_tesoreria_id)
        de 0080 admite UNA sola por par, asi que dos conciliaciones del mismo
        hecho exigen movimientos distintos."""
        conciliacion = str(uuid.uuid4())
        self.tx_owner([(
            "INSERT INTO gapto.hecho_movimientos_tesoreria "
            "(id, hecho_id, movimiento_tesoreria_id, importe_asignado) "
            "VALUES (%s, %s, %s, %s)",
            (conciliacion, hecho, movimiento, importe))])
        return conciliacion

    def nueva_aportacion(self, hecho: str, actor: str, conciliacion: str | None,
                         importe: Decimal) -> str:
        """Aportacion ya confirmada."""
        aportacion = str(uuid.uuid4())
        self.tx_owner([(INS_APORTACION, (aportacion, hecho, actor, importe, conciliacion))])
        return aportacion

    def d169_valido(self, hecho: str) -> bool:
        """Oraculo de D-169/D-170 leido del estado CONFIRMADO.

        Evalua la comparabilidad POR CONCILIACION y sobre el estado resultante:
        una conciliacion en multidivisa no se compara nominalmente (D-170 §8).
        Devuelve False en cuanto alguna conciliacion comparable del hecho tiene
        SUM(aportaciones vinculadas) > ABS(importe_asignado).
        """
        filas = self.leer(
            "SELECT r.id, pg_catalog.abs(r.importe_asignado), "
            "       COALESCE(sum(a.importe), 0), (h.moneda = c.moneda) "
            "  FROM gapto.hecho_movimientos_tesoreria r "
            "  JOIN gapto.hechos_financieros    h ON h.id = r.hecho_id "
            "  JOIN gapto.movimientos_tesoreria m ON m.id = r.movimiento_tesoreria_id "
            "  JOIN gapto.cuentas               c ON c.id = m.cuenta_id "
            "  LEFT JOIN gapto.hecho_aportaciones_pago a "
            "         ON a.hecho_movimiento_tesoreria_id = r.id "
            " WHERE r.hecho_id = %s "
            " GROUP BY r.id, r.importe_asignado, h.moneda, c.moneda", (hecho,))
        return all(not comparable or suma <= porcion
                   for _, porcion, suma, comparable in filas)

    def nuevo_efecto_inversion(self, importe: Decimal) -> tuple[str, str, str]:
        """Entidad INVERSION con su subtipo y un efecto INVERSION PARCIAL."""
        entidad = self._anotar("entidades", str(uuid.uuid4()))
        hecho = self._anotar("hechos", str(uuid.uuid4()))
        efecto = str(uuid.uuid4())
        self.tx_owner([
            ("INSERT INTO gapto.entidades (id, owner_user_id, tipo_entidad, nombre) "
             "VALUES (%s, %s, 'INVERSION', 'Fondo C027')", (entidad, OWNER_LAB)),
            ("INSERT INTO gapto.inversiones (entidad_id, rol_estructura, tipo_producto, moneda, "
             "estado) VALUES (%s, 'POSICION', 'FONDO', 'EUR', 'ACTIVA')", (entidad,)),
            ("INSERT INTO gapto.hechos_financieros (id, owner_user_id, tipo_hecho_id, "
             "fecha_hecho, concepto, moneda, estado_localizacion, presupuestable) "
             "VALUES (%s, %s, %s, CURRENT_DATE, 'Hecho C027', 'EUR', 'NO_APLICA', true)",
             (hecho, OWNER_LAB, self.tipo_gasto)),
            ("INSERT INTO gapto.hecho_efectos (id, hecho_id, tipo_efecto, importe_delta, "
             "estado_atribucion) VALUES (%s, %s, 'INVERSION', %s, 'PARCIAL')",
             (efecto, hecho, importe)),
            # 0290/D-080: con asignaciones el efecto exige una inversion principal.
            # Solo cambia el montaje; la propiedad que prueba C13 es la misma.
            (INS_PRINCIPAL_INV, (OWNER_LAB, hecho, efecto, entidad)),
        ])
        return entidad, efecto, hecho

    def nuevo_arbol_inversion(self, importe: Decimal, owner: str = OWNER_LAB) -> dict:
        """PLAN (contenedor) -> HIJA (posicion), AJENA suelta, y un efecto
        INVERSION del mismo owner. Sin principal y sin asignaciones."""
        clase_e = "entidades" if owner == OWNER_LAB else "entidades2"
        clase_h = "hechos" if owner == OWNER_LAB else "hechos2"
        plan = self._anotar(clase_e, str(uuid.uuid4()))
        hija = self._anotar(clase_e, str(uuid.uuid4()))
        ajena = self._anotar(clase_e, str(uuid.uuid4()))
        hecho = self._anotar(clase_h, str(uuid.uuid4()))
        efecto = str(uuid.uuid4())
        sentencias = []
        for ent, rol, padre in ((plan, "CONTENEDOR", None), (hija, "POSICION", plan),
                                (ajena, "POSICION", None)):
            sentencias += [
                ("INSERT INTO gapto.entidades (id, owner_user_id, tipo_entidad, nombre) "
                 "VALUES (%s, %s, 'INVERSION', 'Inv C027')", (ent, owner)),
                ("INSERT INTO gapto.inversiones (entidad_id, inversion_padre_entidad_id, "
                 "rol_estructura, tipo_producto, moneda, estado) "
                 "VALUES (%s, %s, %s, 'FONDO', 'EUR', 'ACTIVA')", (ent, padre, rol)),
            ]
        sentencias += [
            ("INSERT INTO gapto.hechos_financieros (id, owner_user_id, tipo_hecho_id, "
             "fecha_hecho, concepto, moneda, estado_localizacion, presupuestable) "
             "VALUES (%s, %s, %s, CURRENT_DATE, 'Hecho C027', 'EUR', 'NO_APLICA', true)",
             (hecho, owner, self.tipo_gasto)),
            ("INSERT INTO gapto.hecho_efectos (id, hecho_id, tipo_efecto, importe_delta, "
             "estado_atribucion) VALUES (%s, %s, 'INVERSION', %s, 'PARCIAL')",
             (efecto, hecho, importe)),
        ]
        self.tx_owner(sentencias, owner=owner)
        return {"plan": plan, "hija": hija, "ajena": ajena,
                "hecho": hecho, "efecto": efecto, "owner": owner}

    def marcar_principal(self, arbol: dict, entidad: str) -> None:
        self.tx_owner([(INS_PRINCIPAL_INV,
                        (arbol["owner"], arbol["hecho"], arbol["efecto"], entidad))],
                      owner=arbol["owner"])

    def asignar(self, arbol: dict, entidad: str, importe: Decimal) -> None:
        self.tx_owner([(INS_ASIG_INV,
                        (arbol["efecto"], entidad, importe, arbol["owner"], arbol["hecho"]))],
                      owner=arbol["owner"])

    def d080_valido(self, efecto: str) -> bool:
        """Reimplementa el predicado de D-080 como oráculo independiente."""
        fila = self.leer(
            "WITH pr AS ("
            "  SELECT he.entidad_id FROM gapto.hecho_entidades he"
            "    JOIN gapto.hecho_efectos e ON e.id = he.efecto_id AND e.hecho_id = he.hecho_id"
            "    JOIN gapto.inversiones i ON i.entidad_id = he.entidad_id"
            "   WHERE he.efecto_id = %s AND he.principal AND e.tipo_efecto = 'INVERSION'),"
            " asg AS (SELECT inversion_entidad_id AS d FROM gapto.inversion_asignaciones_efecto"
            "          WHERE efecto_inversion_id = %s),"
            " rama AS ("
            "  WITH RECURSIVE d(n) AS ("
            "    SELECT entidad_id FROM pr"
            "    UNION ALL"
            "    SELECT i.entidad_id FROM d JOIN gapto.inversiones i"
            "           ON i.inversion_padre_entidad_id = d.n"
            "  ) CYCLE n SET c USING r SELECT n FROM d)"
            " SELECT (SELECT count(*) FROM pr), (SELECT count(*) FROM asg),"
            "        (SELECT count(*) FROM asg WHERE d NOT IN (SELECT n FROM rama))",
            (efecto, efecto))[0]
        principales, asignadas, fuera = int(fila[0]), int(fila[1]), int(fila[2])
        if principales > 1:
            return False
        if asignadas == 0:
            return True
        return principales == 1 and fuera == 0

    def nuevo_tercero_persona_sin_datos(self) -> str:
        tercero = self._anotar("terceros", str(uuid.uuid4()))
        self.tx_owner([(
            "INSERT INTO gapto.terceros (id, owner_user_id, nombre, naturaleza) "
            "VALUES (%s, %s, 'Tercero C027', 'PERSONA')", (tercero, OWNER_LAB),
        )])
        return tercero

    def nuevas_entidades_garantia(self) -> tuple[str, str]:
        """FINANCIACION y PROPIEDAD con sus subtipos, todavía sin relación."""
        financiacion = self._anotar("entidades", str(uuid.uuid4()))
        propiedad = self._anotar("entidades", str(uuid.uuid4()))
        self.tx_owner([
            ("INSERT INTO gapto.entidades (id, owner_user_id, tipo_entidad, nombre) "
             "VALUES (%s, %s, 'FINANCIACION', 'Hipoteca C027'), (%s, %s, 'PROPIEDAD', 'Piso C027')",
             (financiacion, OWNER_LAB, propiedad, OWNER_LAB)),
            ("INSERT INTO gapto.financiaciones (entidad_id, tipo_financiacion, moneda, estado) "
             "VALUES (%s, 'HIPOTECA', 'EUR', 'ACTIVA')", (financiacion,)),
            ("INSERT INTO gapto.propiedades (entidad_id, tipo_propiedad, incluir_en_rentabilidad) "
             "VALUES (%s, 'VIVIENDA', true)", (propiedad,)),
        ])
        return financiacion, propiedad

    def asignado_hmt(self, movimiento: str) -> tuple:
        return self.leer(
            "SELECT m.importe, COALESCE(sum(h.importe_asignado), 0) "
            "FROM gapto.movimientos_tesoreria m "
            "LEFT JOIN gapto.hecho_movimientos_tesoreria h ON h.movimiento_tesoreria_id = m.id "
            "WHERE m.id = %s GROUP BY m.importe", (movimiento,))[0]

    def asignado_inversion(self, efecto: str) -> tuple:
        return self.leer(
            "SELECT e.importe_delta, COALESCE(sum(a.importe_asignado), 0) "
            "FROM gapto.hecho_efectos e "
            "LEFT JOIN gapto.inversion_asignaciones_efecto a ON a.efecto_inversion_id = e.id "
            "WHERE e.id = %s GROUP BY e.importe_delta", (efecto,))[0]

    def cuenta(self, cuenta: str) -> tuple:
        return self.leer(
            "SELECT c.moneda, c.saldo_apertura, "
            "(SELECT count(*) FROM gapto.movimientos_tesoreria m WHERE m.cuenta_id = c.id) "
            "FROM gapto.cuentas c WHERE c.id = %s", (cuenta,))[0]

    def reversiones(self, original: str) -> tuple:
        return self.leer(
            "SELECT abs(o.importe), COALESCE(sum(abs(r.importe)) "
            "       FILTER (WHERE r.estado = 'ACTIVO'), 0) "
            "FROM gapto.movimientos_tesoreria o "
            "LEFT JOIN gapto.movimientos_tesoreria r ON r.reversion_de_movimiento_id = o.id "
            "WHERE o.id = %s GROUP BY o.importe", (original,))[0]

    def transferencias(self, movimientos: list[str]) -> list[tuple]:
        return self.leer(
            "SELECT movimiento_salida_id::text, movimiento_entrada_id::text "
            "FROM gapto.transferencias "
            "WHERE movimiento_salida_id = ANY(%s::uuid[]) "
            "   OR movimiento_entrada_id = ANY(%s::uuid[])", (movimientos, movimientos))

    def empates_bolsa(self, presupuesto: str) -> int:
        """Pares de BOLSAS que violan D-121 con el predicado exacto de 0285:
        misma naturaleza, categoría compatible con jerarquía, entidad que
        nunca demuestra disjunción y prioridad NULL o repetida."""
        return self.leer("""
            WITH RECURSIVE d(raiz, cat) AS (
                SELECT c.parent_id, c.id FROM gapto.categorias_financieras c
                 WHERE c.parent_id IN (SELECT a.categoria_id FROM gapto.presupuesto_linea_alcances a
                                         JOIN gapto.presupuesto_lineas l ON l.id = a.presupuesto_linea_id
                                        WHERE l.presupuesto_id = %(p)s AND a.incluir_descendientes)
                UNION ALL
                SELECT d.raiz, c.id FROM d JOIN gapto.categorias_financieras c ON c.parent_id = d.cat
            ) CYCLE cat SET es_ciclo USING ruta
            SELECT count(*)
              FROM gapto.presupuesto_lineas l1
              JOIN gapto.presupuesto_lineas l2
                ON l2.presupuesto_id = l1.presupuesto_id AND l2.id > l1.id
               AND l2.tipo_linea = 'BOLSA' AND l2.naturaleza_economica = l1.naturaleza_economica
             WHERE l1.presupuesto_id = %(p)s AND l1.tipo_linea = 'BOLSA'
               AND (l1.prioridad_consumo IS NULL OR l2.prioridad_consumo IS NULL
                    OR l1.prioridad_consumo = l2.prioridad_consumo)
               AND EXISTS (
                   SELECT 1 FROM gapto.presupuesto_linea_alcances a1
                     JOIN gapto.presupuesto_linea_alcances a2 ON a2.presupuesto_linea_id = l2.id
                    WHERE a1.presupuesto_linea_id = l1.id
                      AND (a1.categoria_id IS NULL OR a2.categoria_id IS NULL
                           OR a1.categoria_id = a2.categoria_id
                           OR (a1.incluir_descendientes AND EXISTS (SELECT 1 FROM d WHERE d.raiz = a1.categoria_id AND d.cat = a2.categoria_id))
                           OR (a2.incluir_descendientes AND EXISTS (SELECT 1 FROM d WHERE d.raiz = a2.categoria_id AND d.cat = a1.categoria_id))))
        """, {"p": presupuesto})[0][0]

    def participaciones(self, cuenta: str) -> list[tuple]:
        return self.leer(
            "SELECT vigente_desde, vigente_hasta, porcentaje "
            "FROM gapto.cuenta_participaciones WHERE cuenta_id = %s", (cuenta,))

    def atribucion(self, efecto: str) -> tuple:
        return self.leer(
            "SELECT e.importe_delta, COALESCE(sum(a.importe_atribuido), 0) "
            "FROM gapto.hecho_efectos e "
            "LEFT JOIN gapto.efecto_atribuciones a ON a.efecto_id = e.id "
            "WHERE e.id = %s GROUP BY e.importe_delta", (efecto,))[0]

    def versiones(self, regla: str) -> list[tuple]:
        return self.leer(
            "SELECT vigente_desde, vigente_hasta FROM gapto.regla_versiones "
            "WHERE regla_id = %s", (regla,))

    def limpiar(self) -> None:
        c = self.creados
        if c.get("owner2"):
            self.tx_owner([
                ("DELETE FROM gapto.hecho_entidades WHERE hecho_id = ANY(%s::uuid[])",
                 (c.get("hechos2", []),)),
                ("DELETE FROM gapto.inversion_asignaciones_efecto "
                 "WHERE inversion_entidad_id = ANY(%s::uuid[])", (c.get("entidades2", []),)),
                ("UPDATE gapto.inversiones SET inversion_padre_entidad_id = NULL "
                 "WHERE entidad_id = ANY(%s::uuid[])", (c.get("entidades2", []),)),
            ], owner=OWNER_LAB2)
            self.tx_owner([
                ("DELETE FROM gapto.presupuesto_linea_alcances WHERE presupuesto_linea_id IN "
                 "(SELECT id FROM gapto.presupuesto_lineas WHERE presupuesto_id = ANY(%s::uuid[]))",
                 (c.get("presupuestos2", []),)),
                ("DELETE FROM gapto.presupuesto_lineas WHERE presupuesto_id = ANY(%s::uuid[])",
                 (c.get("presupuestos2", []),)),
                ("DELETE FROM gapto.presupuestos WHERE id = ANY(%s::uuid[])",
                 (c.get("presupuestos2", []),)),
                ("DELETE FROM gapto.categorias_financieras WHERE id = ANY(%s::uuid[])",
                 (c.get("categorias2", []),)),
                ("DELETE FROM gapto.hecho_entidades WHERE hecho_id = ANY(%s::uuid[])",
                 (c.get("hechos2", []),)),
                ("DELETE FROM gapto.inversion_asignaciones_efecto "
                 "WHERE inversion_entidad_id = ANY(%s::uuid[])", (c.get("entidades2", []),)),
                ("DELETE FROM gapto.hecho_efectos WHERE hecho_id = ANY(%s::uuid[])",
                 (c.get("hechos2", []),)),
                ("DELETE FROM gapto.hechos_financieros WHERE id = ANY(%s::uuid[])",
                 (c.get("hechos2", []),)),
                ("DELETE FROM gapto.entidades WHERE id = ANY(%s::uuid[])",
                 (c.get("entidades2", []),)),
                ("DELETE FROM gapto.usuarios WHERE id = %s", (OWNER_LAB2,)),
            ], owner=OWNER_LAB2)
        # Los vinculos del hecho y la jerarquia de inversiones se retiran en una
        # transaccion PROPIA y previa: el unparent dispara la aciclicidad D-123 y
        # D-080, que son fail-closed y necesitan ver las filas de inversiones
        # todavia existentes. Hacerlo en el mismo lote que el DELETE de entidades
        # provoca VISIBILIDAD al validar en el COMMIT.
        self.tx_owner([
            ("DELETE FROM gapto.hecho_entidades WHERE hecho_id = ANY(%s::uuid[])",
             (c.get("hechos", []),)),
            ("DELETE FROM gapto.inversion_asignaciones_efecto "
             "WHERE inversion_entidad_id = ANY(%s::uuid[])", (c.get("entidades", []),)),
            ("UPDATE gapto.inversiones SET inversion_padre_entidad_id = NULL "
             "WHERE entidad_id = ANY(%s::uuid[])", (c.get("entidades", []),)),
        ])
        self.tx_owner([
            ("DELETE FROM gapto.hecho_relaciones WHERE hecho_origen_id = ANY(%s::uuid[]) "
             "OR hecho_destino_id = ANY(%s::uuid[])", (c.get("hechos", []), c.get("hechos", []))),
            # 0310: hecho_aportaciones_pago es hija de hecho_movimientos_tesoreria
            # con ON DELETE RESTRICT (FK simple y FK compuesta de 0300). Borrarla
            # DESPUES dejaria el laboratorio bloqueado para el resto de la bateria.
            ("DELETE FROM gapto.hecho_aportaciones_pago WHERE hecho_id = ANY(%s::uuid[])",
             (c.get("hechos", []),)),
            ("DELETE FROM gapto.hecho_movimientos_tesoreria WHERE hecho_id = ANY(%s::uuid[])",
             (c.get("hechos", []),)),
            ("DELETE FROM gapto.hecho_entidades WHERE hecho_id = ANY(%s::uuid[])",
             (c.get("hechos", []),)),
            ("DELETE FROM gapto.inversion_asignaciones_efecto WHERE inversion_entidad_id = ANY(%s::uuid[])",
             (c.get("entidades", []),)),
            ("DELETE FROM gapto.entidad_relaciones WHERE entidad_origen_id = ANY(%s::uuid[]) "
             "OR entidad_destino_id = ANY(%s::uuid[])", (c.get("entidades", []), c.get("entidades", []))),
            ("DELETE FROM gapto.efecto_atribuciones WHERE efecto_id IN "
             "(SELECT id FROM gapto.hecho_efectos WHERE hecho_id = ANY(%s::uuid[]))",
             (c.get("hechos", []),)),
            ("DELETE FROM gapto.hecho_efectos WHERE hecho_id = ANY(%s::uuid[])",
             (c.get("hechos", []),)),
            ("DELETE FROM gapto.hechos_financieros WHERE id = ANY(%s::uuid[])",
             (c.get("hechos", []),)),
            ("DELETE FROM gapto.cuenta_participaciones WHERE cuenta_id = ANY(%s::uuid[])",
             (c.get("cuentas", []),)),
            ("DELETE FROM gapto.transferencias WHERE movimiento_salida_id IN "
             "(SELECT id FROM gapto.movimientos_tesoreria WHERE cuenta_id = ANY(%s::uuid[])) "
             "OR movimiento_entrada_id IN "
             "(SELECT id FROM gapto.movimientos_tesoreria WHERE cuenta_id = ANY(%s::uuid[]))",
             (c.get("cuentas", []), c.get("cuentas", []))),
            ("DELETE FROM gapto.movimientos_tesoreria WHERE cuenta_id = ANY(%s::uuid[]) "
             "AND reversion_de_movimiento_id IS NOT NULL", (c.get("cuentas", []),)),
            ("DELETE FROM gapto.movimientos_tesoreria WHERE cuenta_id = ANY(%s::uuid[])",
             (c.get("cuentas", []),)),
            ("DELETE FROM gapto.cuentas WHERE id = ANY(%s::uuid[])", (c.get("cuentas", []),)),
            ("DELETE FROM gapto.presupuesto_linea_alcances WHERE presupuesto_linea_id IN "
             "(SELECT id FROM gapto.presupuesto_lineas WHERE presupuesto_id = ANY(%s::uuid[]))",
             (c.get("presupuestos", []),)),
            ("DELETE FROM gapto.presupuesto_lineas WHERE presupuesto_id = ANY(%s::uuid[])",
             (c.get("presupuestos", []),)),
            ("DELETE FROM gapto.presupuestos WHERE id = ANY(%s::uuid[])",
             (c.get("presupuestos", []),)),
            ("DELETE FROM gapto.categorias_financieras WHERE id = ANY(%s::uuid[])",
             (c.get("categorias", []),)),
            ("DELETE FROM gapto.regla_versiones WHERE regla_id = ANY(%s::uuid[])",
             (c.get("reglas", []),)),
            ("DELETE FROM gapto.reglas_financieras WHERE id = ANY(%s::uuid[])",
             (c.get("reglas", []),)),
            ("DELETE FROM gapto.entidades WHERE id = ANY(%s::uuid[])", (c.get("entidades", []),)),
            ("DELETE FROM gapto.actores_financieros WHERE id = ANY(%s::uuid[])",
             (c.get("actores", []),)),
            ("DELETE FROM gapto.terceros WHERE id = ANY(%s::uuid[])", (c.get("terceros", []),)),
        ])
        self.creados = {}

    # ---------- ejecución concurrente ----------

    def lote(self, sesion: Sesion, pasos: list[tuple]) -> Operacion:
        """Ejecuta los pasos en orden, en un hilo, sobre la conexión de la sesión."""
        operacion = Operacion(sesion=sesion, pasos=pasos)

        def ejecutar() -> None:
            operacion.t0 = time.monotonic()
            try:
                for indice, (consulta, parametros) in enumerate(pasos):
                    operacion.paso_fallido = indice
                    sesion.sql(consulta, parametros)
                operacion.paso_fallido = None
            except psycopg.Error as error:
                operacion.sqlstate = error.sqlstate or "SIN_SQLSTATE"
                operacion.error = str(error).splitlines()[0][:200]
            except Exception as error:  # noqa: BLE001
                operacion.sqlstate = "PYTHON"
                operacion.error = repr(error)[:200]
            finally:
                operacion.t1 = time.monotonic()
                operacion.hecho.set()

        threading.Thread(target=ejecutar, daemon=True).start()
        return operacion

    def observar(self, operacion: Operacion) -> str:
        """TERMINADA, BLOQUEADA (esperando un lock) o EN_CURSO tras la ventana."""
        limite = time.monotonic() + self.ventana
        while time.monotonic() < limite:
            if operacion.hecho.is_set():
                return "TERMINADA"
            if self.monitor.en_espera(operacion.sesion.pid):
                return "BLOQUEADA"
            time.sleep(0.02)
        return "TERMINADA" if operacion.hecho.is_set() else "EN_CURSO"

    def esperar(self, *operaciones: Operacion) -> None:
        for operacion in operaciones:
            if not operacion.hecho.wait(self.espera_maxima):
                operacion.sesion.cancelar()
                operacion.hecho.wait(10)
                if not operacion.hecho.is_set():
                    operacion.sesion.conn.close()
                    operacion.hecho.wait(5)
                operacion.sqlstate = "TIMEOUT_ORQUESTADOR"

    def ejecutar(self, sesion: Sesion, pasos: list[tuple]) -> Operacion:
        operacion = self.lote(sesion, pasos)
        self.esperar(operacion)
        return operacion

    def reintentar(self, sesion: Sesion, pasos: list[tuple]) -> Operacion:
        """Reintenta la TRANSACCIÓN COMPLETA, no solo el COMMIT."""
        sesion.abortar()
        sesion.abrir_runtime()
        operacion = self.ejecutar(sesion, pasos + [COMMIT])
        sesion.abortar()
        return operacion

    def cerrar(self) -> None:
        self.monitor.detener()
        for sesion in (self.a, self.b, self.h, self.monitor.sesion, self.admin):
            try:
                sesion.conn.close()
            except Exception:
                pass


# ------------------------------------------------------------
# Fixtures y emisión de resultados
# ------------------------------------------------------------

@pytest.fixture(scope="module")
def lab():
    laboratorio = Laboratorio()
    yield laboratorio
    laboratorio.cerrar()


@pytest.fixture(autouse=True)
def _bateria_detenida():
    if _ESTADO["detenida_por"]:
        pytest.skip(f"batería detenida por FAIL_INTEGRITY en {_ESTADO['detenida_por']}")


@pytest.fixture
def caso(lab):
    """Garantiza sesiones limpias antes y limpieza completa después de cada caso."""
    lab.a.abortar()
    lab.b.abortar()
    lab.h.abortar()
    yield lab
    lab.monitor.detener()
    lab.a.abortar()
    lab.b.abortar()
    lab.h.abortar()
    lab.limpiar()


def emitir(prop, nombre: str, etiqueta: str, detalle: dict) -> None:
    prop(f"{nombre}.etiqueta", etiqueta)
    for clave, valor in detalle.items():
        prop(f"{nombre}.{clave}", str(valor))
    linea = "; ".join(f"{k}={v}" for k, v in detalle.items())
    print(f"\n[{nombre}] {etiqueta} :: {linea}")
    if etiqueta == "FAIL_INTEGRITY":
        _ESTADO["detenida_por"] = nombre
        pytest.fail(f"{nombre}: FAIL_INTEGRITY. Batería detenida. {linea}")
    if etiqueta == "FAIL_LIVENESS":
        pytest.fail(f"{nombre}: FAIL_LIVENESS. {linea}")
    if etiqueta not in ETIQUETAS:
        pytest.fail(f"{nombre}: {etiqueta}. {linea}")


def _op(operacion: Operacion) -> str:
    if operacion.sqlstate is None:
        return f"OK({operacion.duracion}s)"
    return f"{operacion.sqlstate}({operacion.duracion}s)"


# ------------------------------------------------------------
# Plantilla con barrera: C1, C4, C4b
# ------------------------------------------------------------

def _caso_con_barrera(lab: Laboratorio, prop, nombre: str, pasos_a: list, pasos_b: list,
                      estado_valido) -> None:
    """A y B preparan; A valida ya (barrera) reteniendo el lock del padre; B
    confirma; A confirma. Como mucho una puede confirmar si ambas juntas
    violan la invariante; ninguna puede quedar abortada sin motivo."""
    lab.monitor.iniciar([lab.a.pid, lab.b.pid])
    lab.a.abrir_runtime()
    preparar_a = lab.ejecutar(lab.a, pasos_a)
    lab.b.abrir_runtime()
    preparar_b = lab.ejecutar(lab.b, pasos_b)
    if not (preparar_a.ok and preparar_b.ok):
        lab.monitor.detener()
        emitir(prop, nombre, "NO_CLASIFICABLE",
               {"preparar_a": _op(preparar_a), "preparar_b": _op(preparar_b),
                "error": preparar_a.error or preparar_b.error})

    validar_a = lab.lote(lab.a, [SET_IMMEDIATE])
    estado_validar_a = lab.observar(validar_a)
    fin_b = lab.lote(lab.b, [COMMIT])
    estado_fin_b = lab.observar(fin_b)
    lab.esperar(validar_a)
    fin_a = lab.ejecutar(lab.a, [COMMIT]) if validar_a.ok else validar_a
    lab.esperar(fin_b)
    lab.monitor.detener()

    detalle = {
        "modo_lock": lab.modo_lock,
        "barrera_A": estado_validar_a,
        "commit_B": estado_fin_b,
        "A": _op(fin_a),
        "B": _op(fin_b),
        "espera_A": lab.monitor.resumen(lab.a.pid),
        "espera_B": lab.monitor.resumen(lab.b.pid),
    }
    confirmadas = [x for x in (fin_a, fin_b) if x.ok]
    fallidas = [(pasos, x) for pasos, x in ((pasos_a, fin_a), (pasos_b, fin_b)) if not x.ok]

    valido = estado_valido()
    detalle["estado_final_valido"] = valido
    if not valido or len(confirmadas) == 2:
        emitir(prop, nombre, "FAIL_INTEGRITY", detalle)
    if not confirmadas:
        emitir(prop, nombre, "FAIL_LIVENESS", detalle)

    pasos_perdedora, perdedora = fallidas[0]
    if perdedora.sqlstate == SQLSTATE_INVARIANTE:
        hubo_bloqueo = "BLOQUEADA" in (estado_validar_a, estado_fin_b)
        emitir(prop, nombre, "PASS" if hubo_bloqueo else "NO_CLASIFICABLE", detalle)
        return
    if perdedora.sqlstate == SQLSTATE_DEADLOCK:
        sesion = perdedora.sesion
        reintento = lab.reintentar(sesion, pasos_perdedora)
        detalle["reintento"] = _op(reintento)
        valido = estado_valido()
        detalle["estado_tras_reintento_valido"] = valido
        if not valido or reintento.ok:
            emitir(prop, nombre, "FAIL_INTEGRITY", detalle)
        if reintento.sqlstate == SQLSTATE_INVARIANTE:
            emitir(prop, nombre, "PASS_WITH_EXPECTED_DEADLOCK", detalle)
            return
        emitir(prop, nombre, "FAIL_LIVENESS", detalle)
    if perdedora.sqlstate in SQLSTATES_VIVACIDAD:
        emitir(prop, nombre, "FAIL_LIVENESS", detalle)
    emitir(prop, nombre, "NO_CLASIFICABLE", detalle)


# ------------------------------------------------------------
# Plantilla con segunda sesión bloqueada: C12, C13, C15, C16, C17
# ------------------------------------------------------------

def _caso_segunda_bloqueada(lab: Laboratorio, prop, nombre: str, pasos_a: list, pasos_b: list,
                            estado_valido, esperado_b: str,
                            rechazos: tuple = (SQLSTATE_INVARIANTE,),
                            owner_b: str = OWNER_LAB) -> None:
    """A prepara y valida ya (barrera): retiene sus locks. B lanza su
    transacción completa y DEBE quedar bloqueada por A. A confirma. Entonces:

      esperado_b = "RECHAZO": B debe fallar por la invariante (P0001); que
                   confirme es FAIL_INTEGRITY aunque el oráculo no lo vea.
      esperado_b = "CONFIRMA": B debe confirmar (su escritura se aplica sobre el
                   estado ya confirmado por A); abortar es FAIL_LIVENESS.

    Sin bloqueo observado de B el caso no demuestra nada: NO_CLASIFICABLE.

      esperado_b = "SIN_BLOQUEO": lo contrario; B NO debe esperar a A (claves
                   de lock distintas) y ambas confirman. Si B espera, el lock
                   serializa de más: FAIL_LIVENESS.
    rechazos: SQLSTATE que cuentan como rechazo de invariante (por defecto
    solo P0001; 23505 únicamente cuando arbitra una UNIQUE declarativa)."""
    lab.monitor.iniciar([lab.a.pid, lab.b.pid])
    lab.a.abrir_runtime()
    preparar_a = lab.ejecutar(lab.a, pasos_a + [SET_IMMEDIATE])
    if not preparar_a.ok:
        lab.monitor.detener()
        emitir(prop, nombre, "NO_CLASIFICABLE",
               {"preparar_a": _op(preparar_a), "error": preparar_a.error})
    lab.b.abrir_runtime(owner_b)
    operacion_b = lab.lote(lab.b, pasos_b + [COMMIT])
    estado_b = lab.observar(operacion_b)
    fin_a = lab.ejecutar(lab.a, [COMMIT])
    lab.esperar(operacion_b)
    lab.monitor.detener()

    detalle = {
        "modo_lock": lab.modo_lock,
        "B_durante_A": estado_b,
        "A": _op(fin_a),
        "B": _op(operacion_b),
        "error_B": operacion_b.error,
        "espera_B": lab.monitor.resumen(lab.b.pid),
    }
    valido = estado_valido()
    detalle["estado_final_valido"] = valido
    if not valido:
        emitir(prop, nombre, "FAIL_INTEGRITY", detalle)
    if not fin_a.ok:
        emitir(prop, nombre, "FAIL_LIVENESS", detalle)
    if esperado_b == "RECHAZO" and operacion_b.ok:
        emitir(prop, nombre, "FAIL_INTEGRITY", detalle)
    if esperado_b == "SIN_BLOQUEO":
        if estado_b == "TERMINADA" and operacion_b.ok:
            emitir(prop, nombre, "PASS", detalle)
            return
        emitir(prop, nombre, "FAIL_LIVENESS", detalle)
    if estado_b != "BLOQUEADA":
        emitir(prop, nombre, "NO_CLASIFICABLE", detalle)
    if esperado_b == "RECHAZO" and operacion_b.sqlstate in rechazos:
        emitir(prop, nombre, "PASS", detalle)
        return
    if esperado_b == "CONFIRMA" and operacion_b.ok:
        emitir(prop, nombre, "PASS", detalle)
        return
    if operacion_b.sqlstate in SQLSTATES_VIVACIDAD or operacion_b.sqlstate == SQLSTATE_DEADLOCK \
            or esperado_b == "CONFIRMA":
        emitir(prop, nombre, "FAIL_LIVENESS", detalle)
    emitir(prop, nombre, "NO_CLASIFICABLE", detalle)


# ------------------------------------------------------------
# Tests
# ------------------------------------------------------------

def test_c27_00_preflight(lab, record_testsuite_property) -> None:
    """Deja constancia del entorno en el que se han obtenido los resultados."""
    record_testsuite_property("c27.base", BASE_LABORATORIO)
    record_testsuite_property("c27.server_version", lab.version)
    record_testsuite_property("c27.deadlock_timeout_s", str(lab.deadlock_s))
    record_testsuite_property("c27.modo_lock_padre", lab.modo_lock)
    print(f"\n[PREFLIGHT] base={BASE_LABORATORIO} version={lab.version} "
          f"deadlock_timeout={lab.deadlock_s}s modo_lock_padre={lab.modo_lock}")
    assert lab.deadlock_s > 0


def test_c27_c1_write_skew_suma_desde_vacio(caso, record_testsuite_property) -> None:
    """Cuenta sin participaciones. A y B insertan cada una un 100% para
    actores distintos. Cada una por separado es válida; juntas suman 200."""
    lab = caso
    cuenta = lab.nueva_cuenta()
    actor_2 = lab.nuevo_actor()
    _caso_con_barrera(
        lab, record_testsuite_property, "C1",
        [(INS_CP, (cuenta, SELF_LAB, 100, D_ENE, None))],
        [(INS_CP, (cuenta, actor_2, 100, D_ENE, None))],
        lambda: suma_participacion_valida(lab.participaciones(cuenta)),
    )


def test_c27_c2_delta_cero_compensado(caso, record_testsuite_property) -> None:
    """Partida 50/50. A cierra el actor 1 y abre el 3; B cierra el 2 y abre el
    4; ambas con delta cero. Las dos son legítimas y juntas también: deben
    confirmar las dos sin espera apreciable. Sin barrera: orden natural."""
    lab = caso
    cuenta = lab.nueva_cuenta()
    actor_2, actor_3, actor_4 = lab.nuevo_actor(), lab.nuevo_actor(), lab.nuevo_actor()
    fila_1, fila_2 = lab.participacion_inicial([
        (cuenta, SELF_LAB, 50, D_ENE, None),
        (cuenta, actor_2, 50, D_ENE, None),
    ])
    pasos_a = [(UPD_CP_HASTA, (D_JUN_FIN, fila_1)), (INS_CP, (cuenta, actor_3, 50, D_JUL, None))]
    pasos_b = [(UPD_CP_HASTA, (D_JUN_FIN, fila_2)), (INS_CP, (cuenta, actor_4, 50, D_JUL, None))]

    lab.monitor.iniciar([lab.a.pid, lab.b.pid])
    lab.a.abrir_runtime()
    preparar_a = lab.ejecutar(lab.a, pasos_a)
    lab.b.abrir_runtime()
    preparar_b = lab.ejecutar(lab.b, pasos_b)
    fin_a = lab.lote(lab.a, [COMMIT])
    estado_fin_a = lab.observar(fin_a)
    fin_b = lab.lote(lab.b, [COMMIT])
    lab.esperar(fin_a, fin_b)
    lab.monitor.detener()

    umbral = 0.25 * lab.deadlock_s
    espera_total = lab.monitor.segundos(lab.a.pid) + lab.monitor.segundos(lab.b.pid)
    detalle = {
        "modo_lock": lab.modo_lock,
        "preparar": f"{_op(preparar_a)}/{_op(preparar_b)}",
        "commit_A": estado_fin_a,
        "A": _op(fin_a),
        "B": _op(fin_b),
        "espera_A": lab.monitor.resumen(lab.a.pid),
        "espera_B": lab.monitor.resumen(lab.b.pid),
        "umbral_vivacidad_s": umbral,
    }
    valido = suma_participacion_valida(lab.participaciones(cuenta))
    detalle["estado_final_valido"] = valido
    if not (preparar_a.ok and preparar_b.ok):
        emitir(record_testsuite_property, "C2", "NO_CLASIFICABLE", detalle)
    if not valido:
        emitir(record_testsuite_property, "C2", "FAIL_INTEGRITY", detalle)
    if fin_a.ok and fin_b.ok and espera_total < umbral:
        emitir(record_testsuite_property, "C2", "PASS", detalle)
        return
    for pasos, fin in ((pasos_a, fin_a), (pasos_b, fin_b)):
        if fin.sqlstate == SQLSTATE_DEADLOCK:
            reintento = lab.reintentar(fin.sesion, pasos)
            detalle["reintento"] = _op(reintento)
            valido = suma_participacion_valida(lab.participaciones(cuenta))
            detalle["estado_tras_reintento_valido"] = valido
            if not valido:
                emitir(record_testsuite_property, "C2", "FAIL_INTEGRITY", detalle)
    emitir(record_testsuite_property, "C2", "FAIL_LIVENESS", detalle)


def test_c27_c3_write_skew_temporal(caso, record_testsuite_property) -> None:
    """Partida: actor 1 al 100% abierto. A lo cierra a 30-06 y abre el actor 2
    desde 01-07. B lo cierra a 31-08 y abre el actor 3 desde 01-09. B debe
    bloquear en su UPDATE (lock de tupla) y terminar rechazada."""
    lab = caso
    cuenta = lab.nueva_cuenta()
    actor_2, actor_3 = lab.nuevo_actor(), lab.nuevo_actor()
    (fila_1,) = lab.participacion_inicial([(cuenta, SELF_LAB, 100, D_ENE, None)])

    lab.monitor.iniciar([lab.a.pid, lab.b.pid])
    lab.a.abrir_runtime()
    preparar_a = lab.ejecutar(lab.a, [
        (UPD_CP_HASTA, (D_JUN_FIN, fila_1)),
        (INS_CP, (cuenta, actor_2, 100, D_JUL, None)),
    ])
    lab.b.abrir_runtime()
    update_b = lab.lote(lab.b, [(UPD_CP_HASTA, (D_AGO_FIN, fila_1))])
    estado_update_b = lab.observar(update_b)
    fin_a = lab.ejecutar(lab.a, [COMMIT])
    lab.esperar(update_b)
    if update_b.ok:
        fin_b = lab.ejecutar(lab.b, [(INS_CP, (cuenta, actor_3, 100, D_SEP, None)), COMMIT])
    else:
        fin_b = update_b
    lab.monitor.detener()

    valido = suma_participacion_valida(lab.participaciones(cuenta))
    detalle = {
        "modo_lock": lab.modo_lock,
        "preparar_A": _op(preparar_a),
        "update_B": estado_update_b,
        "A": _op(fin_a),
        "B": _op(fin_b),
        "espera_B": lab.monitor.resumen(lab.b.pid),
        "estado_final_valido": valido,
    }
    if not valido or (fin_a.ok and fin_b.ok):
        emitir(record_testsuite_property, "C3", "FAIL_INTEGRITY", detalle)
    if not preparar_a.ok or not fin_a.ok:
        emitir(record_testsuite_property, "C3", "FAIL_LIVENESS", detalle)
    if estado_update_b != "BLOQUEADA":
        emitir(record_testsuite_property, "C3", "NO_CLASIFICABLE", detalle)
    if fin_b.sqlstate == SQLSTATE_INVARIANTE:
        emitir(record_testsuite_property, "C3", "PASS", detalle)
        return
    if fin_b.sqlstate in SQLSTATES_VIVACIDAD or fin_b.sqlstate == SQLSTATE_DEADLOCK:
        emitir(record_testsuite_property, "C3", "FAIL_LIVENESS", detalle)
    emitir(record_testsuite_property, "C3", "NO_CLASIFICABLE", detalle)


def test_c27_c4_write_skew_atribuciones(caso, record_testsuite_property) -> None:
    """Efecto PARCIAL de -100 sin atribuciones. A y B atribuyen -100 cada una
    a actores distintos. Juntas suman -200 frente a -100."""
    lab = caso
    efecto = lab.nuevo_efecto_parcial(Decimal("-100.00"))
    actor_2 = lab.nuevo_actor()

    def valido() -> bool:
        importe, suma = lab.atribucion(efecto)
        return atribucion_parcial_valida(importe, suma)

    _caso_con_barrera(
        lab, record_testsuite_property, "C4",
        [(INS_ATR, (efecto, SELF_LAB, Decimal("-100.00")))],
        [(INS_ATR, (efecto, actor_2, Decimal("-100.00")))],
        valido,
    )


def test_c27_c4b_atribucion_frente_a_update_del_padre(caso, record_testsuite_property) -> None:
    """A atribuye -100 (válido con importe -100). B reduce el importe del
    efecto a -50 (válido sin atribuciones). Juntas: -100 atribuido sobre -50.
    Recorre los dos caminos del trigger: hija (INSERT) y padre (UPDATE)."""
    lab = caso
    efecto = lab.nuevo_efecto_parcial(Decimal("-100.00"))

    def valido() -> bool:
        importe, suma = lab.atribucion(efecto)
        return atribucion_parcial_valida(importe, suma)

    _caso_con_barrera(
        lab, record_testsuite_property, "C4b",
        [(INS_ATR, (efecto, SELF_LAB, Decimal("-100.00")))],
        [(UPD_EFECTO_IMPORTE, (Decimal("-50.00"), efecto))],
        valido,
    )


def test_c27_c5_exclude_periodos_incompatibles(caso, record_testsuite_property) -> None:
    """Dos versiones solapadas de la misma regla. B debe bloquear dentro de su
    INSERT (recheck del EXCLUDE DEFERRABLE INITIALLY IMMEDIATE) y fallar con
    23P01 cuando A confirme."""
    lab = caso
    regla = lab.nueva_regla()

    lab.monitor.iniciar([lab.a.pid, lab.b.pid])
    lab.a.abrir_runtime()
    preparar_a = lab.ejecutar(lab.a, [(INS_RV, (regla, D_ENE, D_JUN_FIN, lab.tipo_gasto))])
    lab.b.abrir_runtime()
    insert_b = lab.lote(lab.b, [(INS_RV, (regla, D_MAR, D_SEP_FIN, lab.tipo_gasto))])
    estado_insert_b = lab.observar(insert_b)
    fin_a = lab.ejecutar(lab.a, [COMMIT])
    lab.esperar(insert_b)
    fin_b = lab.ejecutar(lab.b, [COMMIT]) if insert_b.ok else insert_b
    lab.monitor.detener()

    valido = versiones_sin_solape(lab.versiones(regla))
    detalle = {
        "preparar_A": _op(preparar_a),
        "insert_B": estado_insert_b,
        "A": _op(fin_a),
        "B": _op(fin_b),
        "espera_B": lab.monitor.resumen(lab.b.pid),
        "estado_final_valido": valido,
    }
    if not valido or (fin_a.ok and fin_b.ok):
        emitir(record_testsuite_property, "C5", "FAIL_INTEGRITY", detalle)
    if not fin_a.ok:
        emitir(record_testsuite_property, "C5", "FAIL_LIVENESS", detalle)
    if fin_b.sqlstate == SQLSTATE_EXCLUSION and estado_insert_b == "BLOQUEADA":
        emitir(record_testsuite_property, "C5", "PASS", detalle)
        return
    if fin_b.sqlstate in SQLSTATES_VIVACIDAD:
        emitir(record_testsuite_property, "C5", "FAIL_LIVENESS", detalle)
    emitir(record_testsuite_property, "C5", "NO_CLASIFICABLE", detalle)


def test_c27_c6_exclude_periodos_compatibles(caso, record_testsuite_property) -> None:
    """Dos versiones contiguas sin solape: ambas deben confirmar y ninguna
    debe esperar un lock."""
    lab = caso
    regla = lab.nueva_regla()

    lab.monitor.iniciar([lab.a.pid, lab.b.pid])
    lab.a.abrir_runtime()
    insert_a = lab.ejecutar(lab.a, [(INS_RV, (regla, D_ENE, D_JUN_FIN, lab.tipo_gasto))])
    lab.b.abrir_runtime()
    insert_b = lab.lote(lab.b, [(INS_RV, (regla, D_JUL, D_DIC_FIN, lab.tipo_gasto))])
    estado_insert_b = lab.observar(insert_b)
    lab.esperar(insert_b)
    fin_a = lab.ejecutar(lab.a, [COMMIT])
    fin_b = lab.ejecutar(lab.b, [COMMIT])
    lab.monitor.detener()

    valido = versiones_sin_solape(lab.versiones(regla))
    espera = lab.monitor.segundos(lab.a.pid) + lab.monitor.segundos(lab.b.pid)
    detalle = {
        "insert_A": _op(insert_a),
        "insert_B": estado_insert_b,
        "A": _op(fin_a),
        "B": _op(fin_b),
        "espera_A": lab.monitor.resumen(lab.a.pid),
        "espera_B": lab.monitor.resumen(lab.b.pid),
        "estado_final_valido": valido,
    }
    if not valido:
        emitir(record_testsuite_property, "C6", "FAIL_INTEGRITY", detalle)
    if insert_a.ok and insert_b.ok and fin_a.ok and fin_b.ok and espera == 0:
        emitir(record_testsuite_property, "C6", "PASS", detalle)
        return
    emitir(record_testsuite_property, "C6", "FAIL_LIVENESS", detalle)


def test_c27_c7_deadlock_multi_padre(caso, record_testsuite_property) -> None:
    """Dos cuentas P1 y P2, cada una 50/50. A reparte en P1 y luego en P2; B en
    P2 y luego en P1, validando cada padre al terminar con él. Las filas
    tocadas son disjuntas: el conflicto está solo en los padres. Si aparece
    40P01, la víctima se reintenta COMPLETA en orden fijo P1 -> P2."""
    lab = caso
    p1, p2 = lab.nueva_cuenta(), lab.nueva_cuenta()
    actor_2, actor_3, actor_4 = lab.nuevo_actor(), lab.nuevo_actor(), lab.nuevo_actor()
    p1_f1, p1_f2 = lab.participacion_inicial([(p1, SELF_LAB, 50, D_ENE, None),
                                              (p1, actor_2, 50, D_ENE, None)])
    p2_f1, p2_f2 = lab.participacion_inicial([(p2, SELF_LAB, 50, D_ENE, None),
                                              (p2, actor_2, 50, D_ENE, None)])

    def reparto(fila: str, cuenta: str, actor: str) -> list[tuple]:
        return [(UPD_CP_HASTA, (D_JUN_FIN, fila)),
                (INS_CP, (cuenta, actor, 50, D_JUL, None)),
                SET_IMMEDIATE, SET_DEFERRED]

    a_p1, a_p2 = reparto(p1_f1, p1, actor_3), reparto(p2_f1, p2, actor_3)
    b_p1, b_p2 = reparto(p1_f2, p1, actor_4), reparto(p2_f2, p2, actor_4)

    lab.monitor.iniciar([lab.a.pid, lab.b.pid])
    lab.a.abrir_runtime()
    paso_a1 = lab.ejecutar(lab.a, a_p1)
    lab.b.abrir_runtime()
    paso_b1 = lab.ejecutar(lab.b, b_p2)
    paso_a2 = lab.lote(lab.a, a_p2)
    estado_a2 = lab.observar(paso_a2)
    paso_b2 = lab.lote(lab.b, b_p1)
    lab.esperar(paso_a2, paso_b2)
    fin_a = lab.ejecutar(lab.a, [COMMIT]) if paso_a2.ok else paso_a2
    fin_b = lab.ejecutar(lab.b, [COMMIT]) if paso_b2.ok else paso_b2
    lab.monitor.detener()

    detalle = {
        "modo_lock": lab.modo_lock,
        "preparar": f"{_op(paso_a1)}/{_op(paso_b1)}",
        "segundo_padre_A": estado_a2,
        "A": _op(fin_a),
        "B": _op(fin_b),
        "espera_A": lab.monitor.resumen(lab.a.pid),
        "espera_B": lab.monitor.resumen(lab.b.pid),
    }

    def valido() -> bool:
        return (suma_participacion_valida(lab.participaciones(p1))
                and suma_participacion_valida(lab.participaciones(p2)))

    if not (paso_a1.ok and paso_b1.ok):
        emitir(record_testsuite_property, "C7", "NO_CLASIFICABLE", detalle)
    detalle["estado_final_valido"] = valido()
    if not detalle["estado_final_valido"]:
        emitir(record_testsuite_property, "C7", "FAIL_INTEGRITY", detalle)
    if fin_a.ok and fin_b.ok:
        emitir(record_testsuite_property, "C7", "PASS", detalle)
        return
    victimas = [(fin, pasos) for fin, pasos in ((fin_a, a_p1 + a_p2), (fin_b, b_p1 + b_p2))
                if fin.sqlstate == SQLSTATE_DEADLOCK]
    supervivientes = [fin for fin in (fin_a, fin_b) if fin.ok]
    if len(victimas) == 1 and len(supervivientes) == 1:
        victima, pasos_orden_fijo = victimas[0]
        reintento = lab.reintentar(victima.sesion, pasos_orden_fijo)
        detalle["reintento_orden_fijo"] = _op(reintento)
        detalle["estado_tras_reintento_valido"] = valido()
        if not detalle["estado_tras_reintento_valido"]:
            emitir(record_testsuite_property, "C7", "FAIL_INTEGRITY", detalle)
        if reintento.ok:
            emitir(record_testsuite_property, "C7", "PASS_WITH_EXPECTED_DEADLOCK", detalle)
            return
    emitir(record_testsuite_property, "C7", "FAIL_LIVENESS", detalle)


def test_c27_c8_reversion_autorreferente(caso, record_testsuite_property) -> None:
    """Original de -100. A y B revierten +60 cada una: cada reversión cabe
    sola, juntas suman 120 frente a 100. Padre e hijas viven en la misma
    tabla (FK autorreferente reversion_de_movimiento_id)."""
    lab = caso
    cuenta = lab.nueva_cuenta()
    original = lab.nuevo_movimiento(cuenta, Decimal("-100.0000"))

    def valido() -> bool:
        importe, revertido = lab.reversiones(original)
        return revertido <= importe

    _caso_con_barrera(
        lab, record_testsuite_property, "C8",
        [(INS_REVERSION, (cuenta, Decimal("60.0000"), original))],
        [(INS_REVERSION, (cuenta, Decimal("60.0000"), original))],
        valido,
    )


def test_c27_c8b_reversion_control_vivacidad(caso, record_testsuite_property) -> None:
    """Original de -100. A revierte +60 y B +40: juntas caben exactamente.
    Orden natural, sin barrera: ambas deben confirmar sin espera apreciable."""
    lab = caso
    cuenta = lab.nueva_cuenta()
    original = lab.nuevo_movimiento(cuenta, Decimal("-100.0000"))

    lab.monitor.iniciar([lab.a.pid, lab.b.pid])
    lab.a.abrir_runtime()
    preparar_a = lab.ejecutar(lab.a, [(INS_REVERSION, (cuenta, Decimal("60.0000"), original))])
    lab.b.abrir_runtime()
    preparar_b = lab.ejecutar(lab.b, [(INS_REVERSION, (cuenta, Decimal("40.0000"), original))])
    fin_a = lab.lote(lab.a, [COMMIT])
    estado_fin_a = lab.observar(fin_a)
    fin_b = lab.lote(lab.b, [COMMIT])
    lab.esperar(fin_a, fin_b)
    lab.monitor.detener()

    importe, revertido = lab.reversiones(original)
    umbral = 0.25 * lab.deadlock_s
    espera = lab.monitor.segundos(lab.a.pid) + lab.monitor.segundos(lab.b.pid)
    detalle = {
        "modo_lock": lab.modo_lock,
        "preparar": f"{_op(preparar_a)}/{_op(preparar_b)}",
        "commit_A": estado_fin_a,
        "A": _op(fin_a),
        "B": _op(fin_b),
        "espera_A": lab.monitor.resumen(lab.a.pid),
        "espera_B": lab.monitor.resumen(lab.b.pid),
        "revertido": f"{revertido}/{importe}",
        "estado_final_valido": revertido <= importe,
    }
    if not (preparar_a.ok and preparar_b.ok):
        emitir(record_testsuite_property, "C8b", "NO_CLASIFICABLE", detalle)
    if revertido > importe:
        emitir(record_testsuite_property, "C8b", "FAIL_INTEGRITY", detalle)
    if fin_a.ok and fin_b.ok and espera < umbral and revertido == importe:
        emitir(record_testsuite_property, "C8b", "PASS", detalle)
        return
    emitir(record_testsuite_property, "C8b", "FAIL_LIVENESS", detalle)


def test_c27_c9_transferencia_orden_de_locks(caso, record_testsuite_property) -> None:
    """Dos locks sobre movimientos_tesoreria en orden LEAST/GREATEST.

    H retiene con FOR NO KEY UPDATE el movimiento de SALIDA de A. A inserta
    la transferencia válida (salida=Mout, entrada=Min) y valida; B inserta el
    par invertido (salida=Min, entrada=Mout) y valida. Ambas quedan en
    contención y H libera.

    Con locks ordenados por identificador, ninguna retiene un movimiento
    mientras espera el otro en orden opuesto: cero deadlock, A confirma y B
    se rechaza por la invariante (su salida es positiva). Si los locks se
    tomaran por columna (salida y luego entrada), B retendría Min esperando
    Mout, A obtendría Mout esperando Min, y habría 40P01. Por eso este caso
    discrimina el orden, cosa que dos COMMIT sucesivos no harían."""
    lab = caso
    cuenta_x, cuenta_y = lab.nueva_cuenta(), lab.nueva_cuenta()
    m_out = lab.nuevo_movimiento(cuenta_x, Decimal("-100.0000"))
    m_in = lab.nuevo_movimiento(cuenta_y, Decimal("100.0000"))

    lab.monitor.iniciar([lab.a.pid, lab.b.pid])
    lab.h.sql("BEGIN")
    lab.h.sql("SET LOCAL ROLE gapto_owner")
    lab.h.sql("SELECT set_config('gapto.owner_user_id', %s, true)", (OWNER_LAB,))
    lab.h.sql("SELECT 1 FROM gapto.movimientos_tesoreria WHERE id = %s FOR NO KEY UPDATE",
              (m_out,))

    lab.a.abrir_runtime()
    preparar_a = lab.ejecutar(lab.a, [(INS_TRANSFERENCIA, (m_out, m_in))])
    validar_a = lab.lote(lab.a, [SET_IMMEDIATE])
    estado_a = lab.observar(validar_a)
    lab.b.abrir_runtime()
    preparar_b = lab.ejecutar(lab.b, [(INS_TRANSFERENCIA, (m_in, m_out))])
    validar_b = lab.lote(lab.b, [SET_IMMEDIATE])
    estado_b = lab.observar(validar_b)

    lab.h.sql("ROLLBACK")
    lab.esperar(validar_a)
    fin_a = lab.ejecutar(lab.a, [COMMIT]) if validar_a.ok else validar_a
    lab.esperar(validar_b)
    fin_b = lab.ejecutar(lab.b, [COMMIT]) if validar_b.ok else validar_b
    lab.monitor.detener()

    filas = lab.transferencias([m_out, m_in])
    detalle = {
        "modo_lock": lab.modo_lock,
        "preparar": f"{_op(preparar_a)}/{_op(preparar_b)}",
        "validar_A": estado_a,
        "validar_B": estado_b,
        "A": _op(fin_a),
        "B": _op(fin_b),
        "espera_A": lab.monitor.resumen(lab.a.pid),
        "espera_B": lab.monitor.resumen(lab.b.pid),
        "transferencias_finales": len(filas),
    }
    if not (preparar_a.ok and preparar_b.ok):
        emitir(record_testsuite_property, "C9", "NO_CLASIFICABLE", detalle)
    if len(filas) > 1 or (filas and filas[0] != (m_out, m_in)):
        emitir(record_testsuite_property, "C9", "FAIL_INTEGRITY", detalle)
    if SQLSTATE_DEADLOCK in (fin_a.sqlstate, fin_b.sqlstate) or not fin_a.ok:
        emitir(record_testsuite_property, "C9", "FAIL_LIVENESS", detalle)
    if estado_a != "BLOQUEADA" or estado_b != "BLOQUEADA":
        emitir(record_testsuite_property, "C9", "NO_CLASIFICABLE", detalle)
    if fin_b.sqlstate == SQLSTATE_INVARIANTE:
        emitir(record_testsuite_property, "C9", "PASS", detalle)
        return
    if fin_b.sqlstate in SQLSTATES_VIVACIDAD:
        emitir(record_testsuite_property, "C9", "FAIL_LIVENESS", detalle)
    emitir(record_testsuite_property, "C9", "NO_CLASIFICABLE", detalle)


def test_c27_c10_bolsa_empate_desde_linea(caso, record_testsuite_property) -> None:
    """Dos BOLSA con alcance cruzado y prioridades 10 y 20 (válido). A sube
    la primera a 30 y valida (barrera); B sube la segunda a 30. Cada cambio es
    válido frente al estado inicial; juntos empatan. Ejercita
    fn_check_bolsa_prioridad.

    TOPOLOGÍA CAMBIADA EN 0285: la congelación F(a) es un BEFORE que toma la
    fila del presupuesto con FOR NO KEY UPDATE durante el propio DML, así que
    B ya no puede preparar su UPDATE en paralelo: queda bloqueada desde su
    primera sentencia. El caso deja de ser _caso_con_barrera y pasa a
    _caso_segunda_bloqueada, que exige observar ese bloqueo y el rechazo
    posterior por la invariante."""
    lab = caso
    presupuesto = lab.nuevo_presupuesto()
    categoria = lab.nueva_categoria()
    linea_1 = lab.nueva_bolsa(presupuesto, 10, [categoria])
    linea_2 = lab.nueva_bolsa(presupuesto, 20, [categoria])
    _caso_segunda_bloqueada(
        lab, record_testsuite_property, "C10",
        [(UPD_LINEA_PRIORIDAD, (30, linea_1))],
        [(UPD_LINEA_PRIORIDAD, (30, linea_2))],
        lambda: lab.empates_bolsa(presupuesto) == 0, "RECHAZO",
    )


def test_c27_c11_bolsa_cruce_desde_alcance(caso, record_testsuite_property) -> None:
    """Dos BOLSA con la misma prioridad y alcances disjuntos (A y B, válido).
    A añade la categoría C a la primera y valida; B añade C a la segunda. Cada
    alta es válida frente al estado inicial; juntas crean el cruce con empate.
    Ejercita fn_check_bolsa_prioridad_alcance (la segunda vía de D-108).

    Misma topología cambiada que C10: con 0285 B bloquea en su INSERT."""
    lab = caso
    presupuesto = lab.nuevo_presupuesto()
    cat_a, cat_b, cat_c = lab.nueva_categoria(), lab.nueva_categoria(), lab.nueva_categoria()
    linea_1 = lab.nueva_bolsa(presupuesto, 10, [cat_a])
    linea_2 = lab.nueva_bolsa(presupuesto, 10, [cat_b])
    _caso_segunda_bloqueada(
        lab, record_testsuite_property, "C11",
        [(INS_ALCANCE, (linea_1, cat_c))],
        [(INS_ALCANCE, (linea_2, cat_c))],
        lambda: lab.empates_bolsa(presupuesto) == 0, "RECHAZO",
    )


# ------------------------------------------------------------
# R7 / 0310 — invariante agregada aportaciones vs porcion conciliada
# (D-169 semantica, D-170 estado resultante, D-171 lock root en el hecho)
# ------------------------------------------------------------

def test_c27_c39_write_skew_60_mas_60_sobre_100(caso, record_testsuite_property) -> None:
    """Caso canonico de D-169: porcion 100 EUR/EUR, dos aportaciones de 60 de
    actores distintos. Cada fila cabe; solo la SUMA delata la violacion, asi que
    una validacion fila a fila no discriminaria. Con barrera: A valida ya y
    retiene el lock del hecho, B debe esperarlo y rechazar tras releer."""
    lab = caso
    cuenta = lab.nueva_cuenta("EUR")
    movimiento = lab.nuevo_movimiento(cuenta, Decimal("-1000.0000"))
    hecho = lab.nuevo_hecho("EUR")
    conc = lab.nueva_conciliacion(hecho, movimiento, Decimal("-100.0000"))
    actor_a, actor_b = lab.nuevo_actor(), lab.nuevo_actor()

    _caso_con_barrera(
        lab, record_testsuite_property, "C39",
        [(INS_APORTACION, (str(uuid.uuid4()), hecho, actor_a, Decimal("60.0000"), conc))],
        [(INS_APORTACION, (str(uuid.uuid4()), hecho, actor_b, Decimal("60.0000"), conc))],
        lambda: lab.d169_valido(hecho),
    )


def test_c27_c40_update_concurrente_de_aportaciones(caso, record_testsuite_property) -> None:
    """Dos aportaciones de 20 ya CONFIRMADAS sobre porcion 100. Cada sesion sube
    la suya a 60. La violacion no la crea ningun INSERT, sino dos UPDATE.

    La aritmetica es la condicion del caso, no un detalle: hace falta que cada
    UPDATE por separado quepa y que juntos no. 60 + 20 = 80 <= 100 cabe;
    60 + 60 = 120 > 100 no. Si el estado de partida fuese 40 + 40, un solo
    UPDATE a 80 ya daria 120 y ambas sesiones serian rechazadas por si mismas
    sin llegar a contender: el caso no mediria write-skew, y el arnes lo
    clasificaria FAIL_LIVENESS por no poder confirmar ninguna operacion
    legitima, con razon."""
    lab = caso
    cuenta = lab.nueva_cuenta("EUR")
    movimiento = lab.nuevo_movimiento(cuenta, Decimal("-1000.0000"))
    hecho = lab.nuevo_hecho("EUR")
    conc = lab.nueva_conciliacion(hecho, movimiento, Decimal("-100.0000"))
    ap_a = lab.nueva_aportacion(hecho, lab.nuevo_actor(), conc, Decimal("20.0000"))
    ap_b = lab.nueva_aportacion(hecho, lab.nuevo_actor(), conc, Decimal("20.0000"))

    _caso_con_barrera(
        lab, record_testsuite_property, "C40",
        [(UPD_APORTACION_IMPORTE, (Decimal("60.0000"), ap_a))],
        [(UPD_APORTACION_IMPORTE, (Decimal("60.0000"), ap_b))],
        lambda: lab.d169_valido(hecho),
    )


def test_c27_c41_relink_concurrente_a_la_misma_conciliacion(caso, record_testsuite_property) -> None:
    """Destino vacio con porcion 100. Dos aportaciones de 60 viven en otra
    conciliacion del MISMO hecho y cada sesion mueve una al destino. Cada relink
    por separado cabe; juntos dan 120. Gracias a la FK compuesta de 0300 ambas
    conciliaciones pertenecen al mismo hecho, que es lo que hace del hecho un
    cierre suficiente para el relink."""
    lab = caso
    cuenta = lab.nueva_cuenta("EUR")
    mov_origen = lab.nuevo_movimiento(cuenta, Decimal("-1000.0000"))
    mov_destino = lab.nuevo_movimiento(cuenta, Decimal("-1000.0000"))
    hecho = lab.nuevo_hecho("EUR")
    origen = lab.nueva_conciliacion(hecho, mov_origen, Decimal("-500.0000"))
    destino = lab.nueva_conciliacion(hecho, mov_destino, Decimal("-100.0000"))
    ap_a = lab.nueva_aportacion(hecho, lab.nuevo_actor(), origen, Decimal("60.0000"))
    ap_b = lab.nueva_aportacion(hecho, lab.nuevo_actor(), origen, Decimal("60.0000"))

    _caso_con_barrera(
        lab, record_testsuite_property, "C41",
        [(UPD_APORTACION_HMT, (destino, ap_a))],
        [(UPD_APORTACION_HMT, (destino, ap_b))],
        lambda: lab.d169_valido(hecho),
    )


def test_c27_c42_importe_asignado_frente_a_aportacion(caso, record_testsuite_property) -> None:
    """PARENT-SIDE. A inserta una aportacion de 100 sobre una porcion de 100 y
    valida, reteniendo el hecho. B baja importe_asignado a 50: queda bloqueada y,
    al releer tras el COMMIT de A, debe rechazar. Un trigger solo en la tabla
    hija no veria esto."""
    lab = caso
    cuenta = lab.nueva_cuenta("EUR")
    movimiento = lab.nuevo_movimiento(cuenta, Decimal("-1000.0000"))
    hecho = lab.nuevo_hecho("EUR")
    conc = lab.nueva_conciliacion(hecho, movimiento, Decimal("-100.0000"))

    _caso_segunda_bloqueada(
        lab, record_testsuite_property, "C42",
        [(INS_APORTACION, (str(uuid.uuid4()), hecho, lab.nuevo_actor(),
                           Decimal("100.0000"), conc))],
        [(UPD_HMT_ASIGNADO, (Decimal("-50.0000"), conc))],
        lambda: lab.d169_valido(hecho), "RECHAZO",
    )


def test_c27_c43_moneda_del_hecho_frente_a_conciliacion_nueva(caso, record_testsuite_property) -> None:
    """EL CONTRAEJEMPLO QUE DESCARTO EL MOVIMIENTO COMO LOCK ROOT.

    Hecho USD con una conciliacion sobre cuenta EUR: multidivisa, no se compara.
    A cambia la moneda del hecho a EUR. B crea concurrentemente OTRA conciliacion
    sobre OTRO movimiento, con 60+60 sobre porcion 100.

    Con root en el movimiento, A solo podria bloquear los movimientos existentes
    en ese instante y B bloquearia el suyo: conjuntos DISJUNTOS, ambas confirman
    y el estado final queda comparable e invalido. Con root en el hecho, B espera
    a A, relee moneda EUR y rechaza.

    La conciliacion preexistente tiene porcion 200 a proposito: al volverse
    comparable debe seguir siendo valida, de modo que quien falle sea B y no A."""
    lab = caso
    cuenta_eur = lab.nueva_cuenta("EUR")
    mov_1 = lab.nuevo_movimiento(cuenta_eur, Decimal("-1000.0000"))
    mov_2 = lab.nuevo_movimiento(cuenta_eur, Decimal("-1000.0000"))
    hecho = lab.nuevo_hecho("USD")
    previa = lab.nueva_conciliacion(hecho, mov_1, Decimal("-200.0000"))
    lab.nueva_aportacion(hecho, lab.nuevo_actor(), previa, Decimal("60.0000"))
    lab.nueva_aportacion(hecho, lab.nuevo_actor(), previa, Decimal("60.0000"))
    nueva = str(uuid.uuid4())

    _caso_segunda_bloqueada(
        lab, record_testsuite_property, "C43",
        [(UPD_HECHO_MONEDA, ("EUR", hecho))],
        [("INSERT INTO gapto.hecho_movimientos_tesoreria "
          "(id, hecho_id, movimiento_tesoreria_id, importe_asignado) VALUES (%s, %s, %s, %s)",
          (nueva, hecho, mov_2, Decimal("-100.0000"))),
         (INS_APORTACION, (str(uuid.uuid4()), hecho, lab.nuevo_actor(),
                           Decimal("60.0000"), nueva)),
         (INS_APORTACION, (str(uuid.uuid4()), hecho, lab.nuevo_actor(),
                           Decimal("60.0000"), nueva))],
        lambda: lab.d169_valido(hecho), "RECHAZO",
    )


def test_c27_c44_cuenta_del_movimiento_frente_a_hmt_nueva(caso, record_testsuite_property) -> None:
    """D-171 §9. LA SERIALIZACION AQUI NO LA APORTA 0310.

    La aporta uq_movimientos_tesoreria__cuenta_anchor (cuenta_id, id) de
    0220/D-099: al participar cuenta_id en un indice unico, el UPDATE es un key
    update y toma un lock de tupla FOR UPDATE, incompatible con el FOR KEY SHARE
    que toma el INSERT de la HMT por su FK al movimiento.

    A mueve el movimiento de una cuenta USD a una cuenta EUR. B crea sobre ese
    mismo movimiento una conciliacion con 60+60 sobre 100. Si el test dejara de
    observar bloqueo, el anchor de 0220 habria dejado de existir o de ser KEY, y
    reapareceria el write-skew."""
    lab = caso
    cuenta_usd = lab.nueva_cuenta("USD")
    cuenta_eur = lab.nueva_cuenta("EUR")
    movimiento = lab.nuevo_movimiento(cuenta_usd, Decimal("-1000.0000"))
    hecho = lab.nuevo_hecho("EUR")
    nueva = str(uuid.uuid4())

    _caso_segunda_bloqueada(
        lab, record_testsuite_property, "C44",
        [(UPD_MOV_CUENTA, (cuenta_eur, movimiento))],
        [("INSERT INTO gapto.hecho_movimientos_tesoreria "
          "(id, hecho_id, movimiento_tesoreria_id, importe_asignado) VALUES (%s, %s, %s, %s)",
          (nueva, hecho, movimiento, Decimal("-100.0000"))),
         (INS_APORTACION, (str(uuid.uuid4()), hecho, lab.nuevo_actor(),
                           Decimal("60.0000"), nueva)),
         (INS_APORTACION, (str(uuid.uuid4()), hecho, lab.nuevo_actor(),
                           Decimal("60.0000"), nueva))],
        lambda: lab.d169_valido(hecho), "RECHAZO",
    )


def test_c27_c45_multi_hecho_en_orden_inverso(caso, record_testsuite_property) -> None:
    """D-173 K2. A toca H1 y luego H2; B toca H2 y luego H1. Si el validador
    bloqueara en el orden del array de entrada, este par seria un deadlock
    determinista. La canonicalizacion de Hs ordena por uuid ascendente en un
    unico punto, de modo que ambas adquieren en el mismo orden.

    H1 se deja al limite (40 sobre 100 con dos aportaciones de 30 pendientes)
    para que ademas haya un rechazo por invariante que clasificar, y no solo
    ausencia de deadlock."""
    lab = caso
    cuenta = lab.nueva_cuenta("EUR")
    mov_1 = lab.nuevo_movimiento(cuenta, Decimal("-1000.0000"))
    mov_2 = lab.nuevo_movimiento(cuenta, Decimal("-1000.0000"))
    h1, h2 = lab.nuevo_hecho("EUR"), lab.nuevo_hecho("EUR")
    c1 = lab.nueva_conciliacion(h1, mov_1, Decimal("-100.0000"))
    c2 = lab.nueva_conciliacion(h2, mov_2, Decimal("-500.0000"))
    lab.nueva_aportacion(h1, lab.nuevo_actor(), c1, Decimal("40.0000"))

    def valido() -> bool:
        return lab.d169_valido(h1) and lab.d169_valido(h2)

    _caso_con_barrera(
        lab, record_testsuite_property, "C45",
        [(INS_APORTACION, (str(uuid.uuid4()), h1, lab.nuevo_actor(), Decimal("40.0000"), c1)),
         (INS_APORTACION, (str(uuid.uuid4()), h2, lab.nuevo_actor(), Decimal("40.0000"), c2))],
        [(INS_APORTACION, (str(uuid.uuid4()), h2, lab.nuevo_actor(), Decimal("40.0000"), c2)),
         (INS_APORTACION, (str(uuid.uuid4()), h1, lab.nuevo_actor(), Decimal("40.0000"), c1))],
        valido,
    )


def test_c27_c46_residual_hecho_movimiento(caso, record_testsuite_property) -> None:
    """MEDICION DEL CICLO RESIDUAL H <-> M aceptado por D-171 §7.

    A hace UPDATE de cuenta_id: el propio DML retiene M y el validador diferido
    de 0310 pide H despues (M -> H). B inserta una aportacion: 0310 pide H y el
    validador de suma de conciliaciones pide M (H -> M). El ciclo no es
    eliminable desde un trigger diferido.

    Clasificacion esperada: PASS si el motor serializa sin ciclo, o
    PASS_WITH_EXPECTED_DEADLOCK si aparece 40P01 y el reintento de la
    TRANSACCION COMPLETA resuelve. Lo que NO es aceptable es estado invalido."""
    lab = caso
    cuenta_usd = lab.nueva_cuenta("USD")
    cuenta_eur = lab.nueva_cuenta("EUR")
    movimiento = lab.nuevo_movimiento(cuenta_usd, Decimal("-1000.0000"))
    hecho = lab.nuevo_hecho("EUR")
    conc = lab.nueva_conciliacion(hecho, movimiento, Decimal("-100.0000"))
    lab.nueva_aportacion(hecho, lab.nuevo_actor(), conc, Decimal("60.0000"))

    _caso_con_barrera(
        lab, record_testsuite_property, "C46",
        [(UPD_MOV_CUENTA, (cuenta_eur, movimiento))],
        [(INS_APORTACION, (str(uuid.uuid4()), hecho, lab.nuevo_actor(),
                           Decimal("60.0000"), conc))],
        lambda: lab.d169_valido(hecho),
    )


def test_c27_c12_hmt_frente_a_importe_del_movimiento(caso, record_testsuite_property) -> None:
    """Movimiento de -100 sin asignaciones. A asigna -100 a un hecho y valida
    (bloquea el movimiento). B reduce el importe a -50: queda bloqueada y,
    tras el COMMIT de A, su revalidación desde el padre debe rechazarla.
    Antes de 0270 B confirmaba y dejaba -100 asignado sobre -50."""
    lab = caso
    cuenta = lab.nueva_cuenta()
    movimiento = lab.nuevo_movimiento(cuenta, Decimal("-100.0000"))
    hecho = lab.nuevo_hecho()

    def valido() -> bool:
        importe, suma = lab.asignado_hmt(movimiento)
        return atribucion_parcial_valida(importe, suma)

    _caso_segunda_bloqueada(
        lab, record_testsuite_property, "C12",
        [(INS_HMT, (hecho, movimiento, Decimal("-100.0000")))],
        [(UPD_MOV_IMPORTE, (Decimal("-50.0000"), movimiento))],
        valido, "RECHAZO",
    )


def test_c27_c13_inversion_frente_a_importe_delta(caso, record_testsuite_property) -> None:
    """Efecto INVERSION de 100. A asigna 100 a la inversión; B reduce
    importe_delta a 50. Misma topología que C12 sobre hecho_efectos."""
    lab = caso
    entidad, efecto, hecho = lab.nuevo_efecto_inversion(Decimal("100.0000"))

    def valido() -> bool:
        importe, suma = lab.asignado_inversion(efecto)
        return atribucion_parcial_valida(importe, suma)

    _caso_segunda_bloqueada(
        lab, record_testsuite_property, "C13",
        [(INS_ASIG_INV, (efecto, entidad, Decimal("100.0000"), OWNER_LAB, hecho))],
        [(UPD_EFECTO_IMPORTE, (Decimal("50.0000"), efecto))],
        valido, "RECHAZO",
    )


def test_c27_c14_transferencia_patas_a_la_misma_cuenta(caso, record_testsuite_property) -> None:
    """Transferencia X(-100) -> Y(+100). A mueve la salida a Z; B mueve la
    entrada a Z. Cada cambio es válido frente al estado confirmado; juntos
    dejan las dos patas en la misma cuenta. Cada validación bloquea las dos
    patas en orden LEAST/GREATEST y la propia ya está bloqueada por su UPDATE:
    el deadlock es inherente (dos padres) y se resuelve reintentando."""
    lab = caso
    cuenta_x, cuenta_y, cuenta_z = lab.nueva_cuenta(), lab.nueva_cuenta(), lab.nueva_cuenta()
    salida = lab.nuevo_movimiento(cuenta_x, Decimal("-100.0000"))
    entrada = lab.nuevo_movimiento(cuenta_y, Decimal("100.0000"))
    lab.tx_owner([(INS_TRANSFERENCIA, (salida, entrada))])

    def valido() -> bool:
        filas = lab.leer("SELECT count(DISTINCT cuenta_id) FROM gapto.movimientos_tesoreria "
                         "WHERE id = ANY(%s::uuid[])", ([salida, entrada],))
        return filas[0][0] == 2

    _caso_con_barrera(
        lab, record_testsuite_property, "C14",
        [(UPD_MOV_CUENTA, (cuenta_z, salida))],
        [(UPD_MOV_CUENTA, (cuenta_z, entrada))],
        valido,
    )


def test_c27_c15a1_moneda_tras_primer_movimiento(caso, record_testsuite_property) -> None:
    """A registra el primer movimiento (FK: FOR KEY SHARE sobre la cuenta). B
    cambia la moneda: su FOR UPDATE debe esperar a A y, tras el COMMIT de A,
    rechazar el cambio porque la cuenta ya tiene historia."""
    lab = caso
    cuenta = lab.nueva_cuenta()
    _caso_segunda_bloqueada(
        lab, record_testsuite_property, "C15a-1",
        [(INS_MOVIMIENTO, (cuenta, Decimal("-10.0000")))],
        [(UPD_CUENTA_MONEDA, ("USD", cuenta))],
        lambda: lab.cuenta(cuenta)[0] == "EUR", "RECHAZO",
    )


def test_c27_c15a2_primer_movimiento_tras_moneda(caso, record_testsuite_property) -> None:
    """A cambia la moneda (FOR UPDATE). B registra el primer movimiento: su FK
    debe esperar a A y confirmar después, ya bajo la moneda nueva."""
    lab = caso
    cuenta = lab.nueva_cuenta()
    _caso_segunda_bloqueada(
        lab, record_testsuite_property, "C15a-2",
        [(UPD_CUENTA_MONEDA, ("USD", cuenta))],
        [(INS_MOVIMIENTO, (cuenta, Decimal("-10.0000")))],
        lambda: lab.cuenta(cuenta)[0] == "USD" and lab.cuenta(cuenta)[2] == 1, "CONFIRMA",
    )


def test_c27_c15c1_moneda_tras_saldo_apertura(caso, record_testsuite_property) -> None:
    """Misma fila. A fija saldo_apertura = 0 (0 cuenta como historia). B cambia
    la moneda: espera por el lock de tupla y, tras el COMMIT de A, su trigger
    ve OLD (versión tras EPQ) con saldo 0 y rechaza."""
    lab = caso
    cuenta = lab.nueva_cuenta()
    _caso_segunda_bloqueada(
        lab, record_testsuite_property, "C15c-1",
        [(UPD_CUENTA_APERTURA, (cuenta,))],
        [(UPD_CUENTA_MONEDA, ("USD", cuenta))],
        lambda: lab.cuenta(cuenta)[0] == "EUR", "RECHAZO",
    )


def test_c27_c15c2_saldo_apertura_tras_moneda(caso, record_testsuite_property) -> None:
    """A cambia la moneda; B fija el saldo de apertura: espera y confirma, y
    la historia nace bajo la moneda nueva."""
    lab = caso
    cuenta = lab.nueva_cuenta()
    _caso_segunda_bloqueada(
        lab, record_testsuite_property, "C15c-2",
        [(UPD_CUENTA_MONEDA, ("USD", cuenta))],
        [(UPD_CUENTA_APERTURA, (cuenta,))],
        lambda: lab.cuenta(cuenta)[:2] == ("USD", Decimal("0.0000")), "CONFIRMA",
    )


def test_c27_c16_naturaleza_frente_a_persona(caso, record_testsuite_property) -> None:
    """Tercero PERSONA sin datos de persona. A cambia la naturaleza a EMPRESA y
    valida; B inserta la persona: su validador debe bloquear el tercero,
    esperar y releer EMPRESA. Sin ese lock, B leía PERSONA y su FK solo
    tomaba KEY SHARE, compatible con el UPDATE de A (write-skew)."""
    lab = caso
    tercero = lab.nuevo_tercero_persona_sin_datos()

    def valido() -> bool:
        return lab.leer("SELECT count(*) FROM gapto.tercero_personas p "
                        "JOIN gapto.terceros t ON t.id = p.tercero_id "
                        "WHERE p.tercero_id = %s AND t.naturaleza IS DISTINCT FROM 'PERSONA'",
                        (tercero,))[0][0] == 0

    _caso_segunda_bloqueada(
        lab, record_testsuite_property, "C16",
        [(UPD_TERCERO_NATURALEZA, ("EMPRESA", tercero))],
        [(INS_PERSONA, (tercero,))],
        valido, "RECHAZO",
    )


def test_c27_c17_tipo_destino_frente_a_garantia(caso, record_testsuite_property) -> None:
    """FINANCIACION F y PROPIEDAD P sin relación. A convierte P en SERVICIO
    (retira su subtipo y crea el nuevo) y valida; B crea la garantía F -> P:
    su validador bloquea F y P en orden de uuid, espera a A y relee."""
    lab = caso
    financiacion, propiedad = lab.nuevas_entidades_garantia()

    def valido() -> bool:
        return lab.leer("""
            SELECT count(*) FROM gapto.entidad_relaciones r
              JOIN gapto.entidades o ON o.id = r.entidad_origen_id
              JOIN gapto.entidades d ON d.id = r.entidad_destino_id
             WHERE r.entidad_destino_id = %s
               AND (o.tipo_entidad <> 'FINANCIACION' OR d.tipo_entidad <> 'PROPIEDAD')
        """, (propiedad,))[0][0] == 0

    _caso_segunda_bloqueada(
        lab, record_testsuite_property, "C17",
        [("DELETE FROM gapto.propiedades WHERE entidad_id = %s", (propiedad,)),
         ("UPDATE gapto.entidades SET tipo_entidad = 'SERVICIO' WHERE id = %s", (propiedad,)),
         ("INSERT INTO gapto.servicios (entidad_id, tipo_servicio) VALUES (%s, 'OTRO')", (propiedad,))],
        [(INS_GARANTIA, (financiacion, propiedad))],
        valido, "RECHAZO",
    )


UPD_CAT_PADRE = "UPDATE gapto.categorias_financieras SET parent_id = %s WHERE id = %s"
INS_PARTE_DE = ("INSERT INTO gapto.hecho_relaciones (hecho_origen_id, hecho_destino_id, tipo_relacion) "
                "VALUES (%s, %s, 'PARTE_DE')")
INS_REVERSION = (
    "INSERT INTO gapto.movimientos_tesoreria (cuenta_id, fecha_movimiento, importe, confirmado_at, "
    "clase_movimiento, reversion_de_movimiento_id) VALUES (%s, CURRENT_DATE, %s, now(), 'OPERACION', %s)"
)
UPD_MOV_REVERSION = "UPDATE gapto.movimientos_tesoreria SET reversion_de_movimiento_id = %s WHERE id = %s"
UPD_PRESUPUESTO_VERSION = "UPDATE gapto.presupuestos SET version_presupuesto = %s WHERE id = %s"
INS_SUCESOR = (
    "INSERT INTO gapto.presupuestos (owner_user_id, periodo_desde, periodo_hasta, moneda, perspectiva, "
    "version_presupuesto, reemplaza_presupuesto_id) "
    "VALUES (%s, DATE '2025-01-01', DATE '2025-12-31', 'EUR', 'TOTAL', %s, %s)"
)


def _sin_ciclo_categorias(lab: Laboratorio, ids: list[str]) -> bool:
    filas = lab.leer("""
        WITH RECURSIVE a(s, n) AS (
            SELECT id, parent_id FROM gapto.categorias_financieras WHERE id = ANY(%s::uuid[]) AND parent_id IS NOT NULL
            UNION ALL
            SELECT a.s, t.parent_id FROM a JOIN gapto.categorias_financieras t ON t.id = a.n WHERE t.parent_id IS NOT NULL
        ) CYCLE n SET es_ciclo USING ruta
        SELECT count(*) FROM a WHERE n = s""", (ids,))
    return filas[0][0] == 0


def test_c27_c18_categorias_ciclo_de_dos(caso, record_testsuite_property) -> None:
    """A: X.parent=Y y valida (retiene el advisory lock CATEGORIAS/owner). B:
    Y.parent=X debe esperar y, al releer el estado final, rechazar. Sin el
    lock, B leía X sin padre y confirmaba: ciclo X<->Y."""
    lab = caso
    x, y = lab.nueva_categoria(), lab.nueva_categoria()
    _caso_segunda_bloqueada(lab, record_testsuite_property, "C18",
                            [(UPD_CAT_PADRE, (y, x))], [(UPD_CAT_PADRE, (x, y))],
                            lambda: _sin_ciclo_categorias(lab, [x, y]), "RECHAZO")


def test_c27_c19_categorias_ciclo_de_tres(caso, record_testsuite_property) -> None:
    """A->B confirmado. A: B.parent=C; B: C.parent=A. Nunca C->A->B->C."""
    lab = caso
    b = lab.nueva_categoria()
    c = lab.nueva_categoria()
    a = lab.nueva_categoria(padre=b)
    _caso_segunda_bloqueada(lab, record_testsuite_property, "C19",
                            [(UPD_CAT_PADRE, (c, b))], [(UPD_CAT_PADRE, (a, c))],
                            lambda: _sin_ciclo_categorias(lab, [a, b, c]), "RECHAZO")


def test_c27_c20_owners_distintos_no_se_bloquean(caso, record_testsuite_property) -> None:
    """La clave es (CATEGORIAS, owner): el cambio de jerarquía de otro owner no
    debe esperar al lock retenido por A."""
    lab = caso
    owner2 = lab.segundo_owner()
    x, y = lab.nueva_categoria(), lab.nueva_categoria()
    x2, y2 = lab.nueva_categoria(owner=owner2), lab.nueva_categoria(owner=owner2)
    _caso_segunda_bloqueada(lab, record_testsuite_property, "C20",
                            [(UPD_CAT_PADRE, (y, x))], [(UPD_CAT_PADRE, (y2, x2))],
                            lambda: True, "SIN_BLOQUEO", owner_b=owner2)


def test_c27_c21_parte_de_ciclo_de_dos(caso, record_testsuite_property) -> None:
    lab = caso
    x, y = lab.nuevo_hecho(), lab.nuevo_hecho()

    def valido() -> bool:
        return lab.leer("SELECT count(*) FROM gapto.hecho_relaciones WHERE tipo_relacion = 'PARTE_DE' "
                        "AND hecho_origen_id = ANY(%s::uuid[])", ([x, y],))[0][0] <= 1

    _caso_segunda_bloqueada(lab, record_testsuite_property, "C21",
                            [(INS_PARTE_DE, (x, y))], [(INS_PARTE_DE, (y, x))], valido, "RECHAZO")


def _profundidad_uno(lab: Laboratorio, ids: list[str]) -> bool:
    return lab.leer("""
        SELECT count(*) FROM gapto.movimientos_tesoreria m
         WHERE m.id = ANY(%s::uuid[]) AND m.reversion_de_movimiento_id IS NOT NULL
           AND (EXISTS (SELECT 1 FROM gapto.movimientos_tesoreria o
                         WHERE o.id = m.reversion_de_movimiento_id AND o.reversion_de_movimiento_id IS NOT NULL)
                OR EXISTS (SELECT 1 FROM gapto.movimientos_tesoreria h WHERE h.reversion_de_movimiento_id = m.id))
    """, (ids,))[0][0] == 0


def test_c27_c22_reversion_frente_a_convertir_original(caso, record_testsuite_property) -> None:
    """A: inserta R que revierte M (bloquea M). B: convierte M en reversión de
    C: su UPDATE espera por el lock de fila de M y, tras el COMMIT de A, su
    validador ve que M ya tiene hijos."""
    lab = caso
    cuenta = lab.nueva_cuenta()
    m = lab.nuevo_movimiento(cuenta, Decimal("-100.0000"))
    c = lab.nuevo_movimiento(cuenta, Decimal("100.0000"))
    _caso_segunda_bloqueada(lab, record_testsuite_property, "C22",
                            [(INS_REVERSION, (cuenta, Decimal("40.0000"), m))],
                            [(UPD_MOV_REVERSION, (c, m))],
                            lambda: _profundidad_uno(lab, lab.leer(
                                "SELECT array_agg(id) FROM gapto.movimientos_tesoreria WHERE cuenta_id = %s",
                                (cuenta,))[0][0]), "RECHAZO")


def test_c27_c23_reversiones_mutuas(caso, record_testsuite_property) -> None:
    """A: X revierte Y; B: Y revierte X. Cada validador bloquea al original
    ajeno cuya fila retiene la otra transacción: deadlock inherente; el
    reintento ve la reversión confirmada y la rechaza (profundidad 1)."""
    lab = caso
    cuenta = lab.nueva_cuenta()
    x = lab.nuevo_movimiento(cuenta, Decimal("-100.0000"))
    y = lab.nuevo_movimiento(cuenta, Decimal("100.0000"))
    _caso_con_barrera(lab, record_testsuite_property, "C23",
                      [(UPD_MOV_REVERSION, (y, x))], [(UPD_MOV_REVERSION, (x, y))],
                      lambda: _profundidad_uno(lab, [x, y]))


def test_c27_c24_cadena_write_skew(caso, record_testsuite_property) -> None:
    """P(v3) <- S(v8). A sube P a v6 (válido frente a S v8); B baja S a v5
    (válido frente a P v3). Juntas dejan S v5 < P v6. No comparten fila:
    solo el advisory lock (PRESUPUESTOS, owner) las serializa."""
    lab = caso
    p = lab.presupuesto_version(3)
    s = lab.presupuesto_version(8, p)

    def valido() -> bool:
        return lab.leer("SELECT s.version_presupuesto > p.version_presupuesto FROM gapto.presupuestos s "
                        "JOIN gapto.presupuestos p ON p.id = s.reemplaza_presupuesto_id WHERE s.id = %s",
                        (s,))[0][0]

    _caso_segunda_bloqueada(lab, record_testsuite_property, "C24",
                            [(UPD_PRESUPUESTO_VERSION, (6, p))], [(UPD_PRESUPUESTO_VERSION, (5, s))],
                            valido, "RECHAZO")


def test_c27_c25_bifurcacion_concurrente(caso, record_testsuite_property) -> None:
    """Dos sucesores directos del mismo P: B espera en la UNIQUE sobre
    reemplaza_presupuesto_id y, tras el COMMIT de A, recibe 23505."""
    lab = caso
    p = lab.presupuesto_version(1)

    def valido() -> bool:
        return lab.leer("SELECT count(*) FROM gapto.presupuestos WHERE reemplaza_presupuesto_id = %s",
                        (p,))[0][0] <= 1

    try:
        _caso_segunda_bloqueada(lab, record_testsuite_property, "C25",
                                [(INS_SUCESOR, (OWNER_LAB, 2, p))], [(INS_SUCESOR, (OWNER_LAB, 3, p))],
                                valido, "RECHAZO", rechazos=(SQLSTATE_INVARIANTE, SQLSTATE_UNICIDAD))
    finally:
        lab.creados.setdefault("presupuestos", []).extend(
            [r[0] for r in lab.leer("SELECT id::text FROM gapto.presupuestos WHERE reemplaza_presupuesto_id = %s",
                                    (p,))])


# ------------------------------------------------------------
# C26-C31: 0285 (D-121 exacto, D-122 E(c), congelacion F(a))
#
# EQUIVALENCIA ESTRUCTURAL (Working Method 12C.1). El caso "deriva D-122 x
# activacion concurrente" NO puede ejecutarse aqui: para existir necesita un
# presupuesto congelado CON linea y alcance, y ese estado final es residuo
# imborrable por contrato: F(a) impide borrar lineas y alcances de un
# presupuesto que no esta en BORRADOR, y la FK RESTRICT impide borrar el
# presupuesto mientras tenga lineas. Se sustituye por C30b, que tiene la misma
# topologia de lock: mismo lock root (la fila del presupuesto con FOR NO KEY
# UPDATE), mismo orden lock -> espera -> relectura SQL separada -> validacion y
# mismo comportamiento de la perdedora (P0001 tras releer ACTIVO). La
# invariante protegida es distinta (congelacion frente a deriva semantica), asi
# que la sustitucion cubre la topologia de lock y NO la semantica de D-122:
# esa parte se verifica estaticamente en
# test_0285_deriva_bloquea_presupuestos_antes_de_releer (test_033) y
# funcionalmente en los casos E(c) de test_033.
# ------------------------------------------------------------

def test_c27_c26_bolsa_jerarquia_desde_dos_alcances(caso, record_testsuite_property) -> None:
    """PADRE > HIJO. Dos BOLSA con prioridad 10 y alcances de categorías
    distintas y no emparentadas con lo que ya tiene la otra. A añade a la
    primera el alcance (PADRE, descendientes); B añade a la segunda el alcance
    HIJO. Por separado cada alta es válida; juntas, las dos BOLSA capturan
    cualquier efecto de HIJO con la misma prioridad. Con 0280 ambas confirman,
    porque el predicado solo comparaba igualdad directa de categoría: es el
    caso concurrente que demuestra la dimensión jerárquica de D-121."""
    lab = caso
    presupuesto = lab.nuevo_presupuesto()
    padre = lab.nueva_categoria()
    hijo = lab.nueva_categoria(padre=padre)
    linea_1 = lab.nueva_bolsa_de(presupuesto, 10, [(lab.nueva_categoria(), False)])
    linea_2 = lab.nueva_bolsa_de(presupuesto, 10, [(lab.nueva_categoria(), False)])
    _caso_segunda_bloqueada(
        lab, record_testsuite_property, "C26",
        [(INS_ALCANCE_DESC, (linea_1, padre, True))],
        [(INS_ALCANCE_DESC, (linea_2, hijo, False))],
        lambda: lab.empates_bolsa(presupuesto) == 0, "RECHAZO",
    )


def test_c27_c27_reparenting_frente_a_alcance(caso, record_testsuite_property) -> None:
    """Write-skew entre dos dominios: A mueve X bajo PADRE (con una sola BOLSA
    existente no hay par, así que su propia validación pasa) y retiene el
    advisory (CATEGORIAS, owner); B crea una segunda BOLSA de igual prioridad
    con alcance X, que en su instantánea todavía cuelga de otra rama. Juntas
    dejan dos BOLSA solapadas por jerarquía. B debe bloquearse en el advisory y
    rechazar al releer el árbol final. Demuestra que compartir la clave
    (CATEGORIAS, owner) entre reparenting y validación BOLSA es lo que cierra
    la ventana."""
    lab = caso
    presupuesto = lab.nuevo_presupuesto()
    padre = lab.nueva_categoria()
    otra_rama = lab.nueva_categoria()
    x = lab.nueva_categoria(padre=otra_rama)
    lab.nueva_bolsa_de(presupuesto, 10, [(padre, True)])
    linea_2 = lab.nueva_bolsa_de(presupuesto, 20, [(lab.nueva_categoria(), False)])
    _caso_segunda_bloqueada(
        lab, record_testsuite_property, "C27",
        [(UPD_CAT_PADRE, (padre, x))],
        [(UPD_LINEA_PRIORIDAD, (10, linea_2)), (INS_ALCANCE_DESC, (linea_2, x, False))],
        lambda: lab.empates_bolsa(presupuesto) == 0, "RECHAZO",
    )


def test_c27_c28_reparenting_frente_a_naturaleza(caso, record_testsuite_property) -> None:
    """A mueve X bajo PADRE; B lleva al dominio GASTO una BOLSA de alcance X
    que hasta ahora era INGRESO y por tanto disjunta de la BOLSA (PADRE,
    descendientes). Cada cambio es válido por separado; juntos crean el
    solape. Ejercita el evento UPDATE OF naturaleza_economica, que 0280 no
    cubría, frente al reparenting."""
    lab = caso
    presupuesto = lab.nuevo_presupuesto()
    padre = lab.nueva_categoria()
    x = lab.nueva_categoria(padre=lab.nueva_categoria())
    lab.nueva_bolsa_de(presupuesto, 10, [(padre, True)])
    linea_2 = lab.nueva_bolsa_de(presupuesto, 10, [(x, False)], naturaleza="INGRESO")
    _caso_segunda_bloqueada(
        lab, record_testsuite_property, "C28",
        [(UPD_CAT_PADRE, (padre, x))],
        [(UPD_LINEA_NATURALEZA, ("GASTO", linea_2))],
        lambda: lab.empates_bolsa(presupuesto) == 0, "RECHAZO",
    )


def test_c27_c29_owners_distintos_no_se_serializan(caso, record_testsuite_property) -> None:
    """La clave del advisory incluye el owner: una escritura BOLSA del owner
    del laboratorio y otra del segundo owner no pueden bloquearse entre sí.
    Si B espera, el lock serializa de más (FAIL_LIVENESS)."""
    lab = caso
    owner2 = lab.segundo_owner()
    presupuesto_1 = lab.nuevo_presupuesto()
    linea_1 = lab.nueva_bolsa_de(presupuesto_1, 10, [(lab.nueva_categoria(), True)])
    presupuesto_2 = lab.nuevo_presupuesto_de(owner2)
    categoria_2 = lab.nueva_categoria(owner=owner2)
    linea_2 = lab.nueva_bolsa_de(presupuesto_2, 10, [(categoria_2, True)], owner=owner2)
    _caso_segunda_bloqueada(
        lab, record_testsuite_property, "C29",
        [(UPD_LINEA_PRIORIDAD, (30, linea_1))],
        [(UPD_LINEA_PRIORIDAD, (30, linea_2))],
        lambda: lab.empates_bolsa(presupuesto_1) == 0 and lab.empates_bolsa(presupuesto_2) == 0,
        "SIN_BLOQUEO", owner_b=owner2,
    )


def test_c27_c30a_borrado_de_linea_frente_a_activacion(caso, record_testsuite_property) -> None:
    """Congelación x activación, orden 1: A borra los alcances y después la
    única línea de un presupuesto BORRADOR (el DELETE de la línea exige
    retirar antes sus alcances, FK RESTRICT) y retiene la fila; B intenta
    activarlo. B debe
    esperar a A y confirmar después: activar un presupuesto ya vacío es
    legítimo. El presupuesto queda ACTIVO y sin líneas, de modo que la
    limpieza puede borrarlo y el caso no deja residuo."""
    lab = caso
    presupuesto = lab.nuevo_presupuesto()
    linea = lab.nueva_bolsa_de(presupuesto, 10, [(lab.nueva_categoria(), True)])

    def valido() -> bool:
        estado = lab.estado_presupuesto(presupuesto)
        return lab.lineas_de(presupuesto) == 0 or estado == "BORRADOR"

    _caso_segunda_bloqueada(
        lab, record_testsuite_property, "C30a",
        [(DEL_ALCANCES_DE_LINEA, (linea,)), (DEL_LINEA, (linea,))],
        [(UPD_PRESUPUESTO_ESTADO, ("ACTIVO", presupuesto))],
        valido, "CONFIRMA",
    )


def test_c27_c30b_activacion_frente_a_alta_de_linea(caso, record_testsuite_property) -> None:
    """Congelación x activación, orden 2: A activa un presupuesto BORRADOR sin
    líneas y retiene la fila; B intenta dar de alta una línea. B espera y, al
    releer el estado tras el COMMIT de A, debe rechazar: una versión activa
    está congelada. Sin el lock de fila B leería BORRADOR y confirmaría, que
    es exactamente el write-skew que F(a) debe cerrar. Tampoco deja residuo:
    el presupuesto queda ACTIVO y vacío."""
    lab = caso
    presupuesto = lab.nuevo_presupuesto()

    def valido() -> bool:
        return lab.estado_presupuesto(presupuesto) == "BORRADOR" or lab.lineas_de(presupuesto) == 0

    _caso_segunda_bloqueada(
        lab, record_testsuite_property, "C30b",
        [(UPD_PRESUPUESTO_ESTADO, ("ACTIVO", presupuesto))],
        [(INS_LINEA_BOLSA, (presupuesto, 10))],
        valido, "RECHAZO",
    )


def test_c27_c31_cadena_0280_frente_a_categorias_0285(caso, record_testsuite_property) -> None:
    """Operación mixta: A crea el sucesor de una cadena de presupuestos, que
    usa el dominio (PRESUPUESTOS, owner) de 0280, y retiene; B hace una
    escritura BOLSA que usa (CATEGORIAS, owner) y la fila de su propio
    presupuesto. Son dominios distintos y presupuestos distintos, así que B no
    debe quedar serializada detrás de A. Si apareciera un 40P01 por inversión
    residual se clasificaría bajo D-114, pero aquí no debe haber espera."""
    lab = caso
    p = lab.presupuesto_version(1)
    presupuesto = lab.nuevo_presupuesto()
    linea = lab.nueva_bolsa_de(presupuesto, 10, [(lab.nueva_categoria(), True)])

    def valido() -> bool:
        return (lab.leer("SELECT count(*) FROM gapto.presupuestos WHERE reemplaza_presupuesto_id = %s",
                         (p,))[0][0] <= 1 and lab.empates_bolsa(presupuesto) == 0)

    try:
        _caso_segunda_bloqueada(
            lab, record_testsuite_property, "C31",
            [(INS_SUCESOR, (OWNER_LAB, 2, p))],
            [(UPD_LINEA_PRIORIDAD, (20, linea))],
            valido, "SIN_BLOQUEO",
        )
    finally:
        lab.creados.setdefault("presupuestos", []).extend(
            [r[0] for r in lab.leer("SELECT id::text FROM gapto.presupuestos WHERE reemplaza_presupuesto_id = %s",
                                    (p,))])


def _comprobar_sin_residuos(lab) -> None:
    """Solo puede quedar el tenant de laboratorio (usuario + actor self).
    Cualquier otra fila indica una limpieza incompleta."""
    fila = lab.leer("""
        SELECT (SELECT count(*) FROM gapto.cuentas WHERE owner_user_id = %(o)s),
               (SELECT count(*) FROM gapto.cuenta_participaciones cp
                  JOIN gapto.cuentas c ON c.id = cp.cuenta_id WHERE c.owner_user_id = %(o)s),
               (SELECT count(*) FROM gapto.terceros WHERE owner_user_id = %(o)s),
               (SELECT count(*) FROM gapto.actores_financieros
                 WHERE owner_user_id = %(o)s AND tercero_id IS NOT NULL),
               (SELECT count(*) FROM gapto.hechos_financieros WHERE owner_user_id = %(o)s),
               (SELECT count(*) FROM gapto.reglas_financieras WHERE owner_user_id = %(o)s),
               (SELECT count(*) FROM gapto.presupuestos WHERE owner_user_id = %(o)s),
               (SELECT count(*) FROM gapto.categorias_financieras WHERE owner_user_id = %(o)s),
               (SELECT count(*) FROM gapto.entidades WHERE owner_user_id = %(o)s)
               + (SELECT count(*) FROM gapto.usuarios WHERE id = %(o2)s)
    """, {"o": OWNER_LAB, "o2": OWNER_LAB2})[0]
    assert tuple(fila) == (0, 0, 0, 0, 0, 0, 0, 0, 0), (
        "residuo en el laboratorio (cuentas, participaciones, terceros, actores no self, "
        f"hechos, reglas, presupuestos, categorias, entidades) = {tuple(fila)}"
    )


def test_c27_99_sin_residuos(lab) -> None:
    """Tras la batería C01..C31: sin residuos en el laboratorio."""
    _comprobar_sin_residuos(lab)


# ------------------------------------------------------------
# D-080 / 0290 -- inversion principal, rama y advisory unico
# ------------------------------------------------------------

def test_c27_c32_asignacion_frente_a_retirada_de_principal(caso, record_testsuite_property) -> None:
    """Efecto con principal PLAN y sin asignaciones. A asigna a HIJA, que esta
    en rama; B desmarca la principal. Cada una es valida frente al estado
    confirmado; juntas dejan asignaciones > 0 y principal = 0."""
    lab = caso
    arbol = lab.nuevo_arbol_inversion(Decimal("1000.0000"))
    lab.marcar_principal(arbol, arbol["plan"])
    _caso_con_barrera(
        lab, record_testsuite_property, "C32",
        [(INS_ASIG_INV, (arbol["efecto"], arbol["hija"], Decimal("100.0000"),
                         OWNER_LAB, arbol["hecho"]))],
        [(UPD_PRINCIPAL_OFF, (arbol["efecto"], arbol["plan"]))],
        lambda: lab.d080_valido(arbol["efecto"]),
    )


def test_c27_c33_dos_principales_concurrentes(caso, record_testsuite_property) -> None:
    """Efecto sin principal. A marca PLAN y B marca AJENA. Cada una por
    separado es valida; juntas dejan dos principales para el mismo efecto."""
    lab = caso
    arbol = lab.nuevo_arbol_inversion(Decimal("1000.0000"))
    _caso_con_barrera(
        lab, record_testsuite_property, "C33",
        [(INS_PRINCIPAL_INV, (OWNER_LAB, arbol["hecho"], arbol["efecto"], arbol["plan"]))],
        [(INS_PRINCIPAL_INV, (OWNER_LAB, arbol["hecho"], arbol["efecto"], arbol["ajena"]))],
        lambda: lab.d080_valido(arbol["efecto"]),
    )


def test_c27_c34_asignacion_frente_a_reparenting_que_saca_el_destino(
        caso, record_testsuite_property) -> None:
    """Principal PLAN, HIJA cuelga de PLAN. A asigna a HIJA; B saca HIJA de la
    rama. Este es el write-skew que la fila del efecto NO podia serializar: los
    conjuntos de filas de A y B son disjuntos y solo el advisory por owner los
    obliga a atravesar el mismo punto."""
    lab = caso
    arbol = lab.nuevo_arbol_inversion(Decimal("1000.0000"))
    lab.marcar_principal(arbol, arbol["plan"])
    _caso_con_barrera(
        lab, record_testsuite_property, "C34",
        [(INS_ASIG_INV, (arbol["efecto"], arbol["hija"], Decimal("100.0000"),
                         OWNER_LAB, arbol["hecho"]))],
        [(UPD_INV_PADRE, (None, arbol["hija"]))],
        lambda: lab.d080_valido(arbol["efecto"]),
    )


def test_c27_c35_cambio_de_principal_con_asignaciones_bajo_la_anterior(
        caso, record_testsuite_property) -> None:
    """Principal PLAN y sin asignaciones. A traslada la principal de PLAN a
    AJENA, valido por si solo porque no hay reparto. B asigna a HIJA, valido
    por si solo porque HIJA cuelga de PLAN. Juntas dejan la principal en AJENA
    y un destino que sigue colgando de la anterior."""
    lab = caso
    arbol = lab.nuevo_arbol_inversion(Decimal("1000.0000"))
    lab.marcar_principal(arbol, arbol["plan"])
    _caso_con_barrera(
        lab, record_testsuite_property, "C35",
        [(UPD_PRINCIPAL_OFF, (arbol["efecto"], arbol["plan"])),
         (INS_PRINCIPAL_INV, (OWNER_LAB, arbol["hecho"], arbol["efecto"], arbol["ajena"]))],
        [(INS_ASIG_INV, (arbol["efecto"], arbol["hija"], Decimal("100.0000"),
                         OWNER_LAB, arbol["hecho"]))],
        lambda: lab.d080_valido(arbol["efecto"]),
    )


def test_c27_c36_mover_una_asignacion_entre_efectos(caso, record_testsuite_property) -> None:
    """La asignacion pasa del efecto 1 al efecto 2, que no tiene principal.
    D-125 obliga a revalidar el efecto antiguo y el nuevo; el destino ademas
    queda fuera de la rama del efecto 2."""
    lab = caso
    a1 = lab.nuevo_arbol_inversion(Decimal("1000.0000"))
    a2 = lab.nuevo_arbol_inversion(Decimal("1000.0000"))
    lab.marcar_principal(a1, a1["plan"])
    lab.asignar(a1, a1["hija"], Decimal("100.0000"))
    _caso_segunda_bloqueada(
        lab, record_testsuite_property, "C36",
        [(INS_PRINCIPAL_INV, (OWNER_LAB, a2["hecho"], a2["efecto"], a2["plan"]))],
        [(UPD_ASIG_EFECTO, (a2["efecto"], a2["hecho"], a1["efecto"], a1["hija"]))],
        lambda: lab.d080_valido(a1["efecto"]) and lab.d080_valido(a2["efecto"]),
        "RECHAZO",
    )


def test_c27_c37_owners_distintos_no_comparten_advisory(caso, record_testsuite_property) -> None:
    """La clave es (INVERSIONES, owner). Un alta de principal de otro owner no
    debe esperar al advisory que retiene A."""
    lab = caso
    owner2 = lab.segundo_owner()
    a1 = lab.nuevo_arbol_inversion(Decimal("1000.0000"))
    a2 = lab.nuevo_arbol_inversion(Decimal("1000.0000"), owner=owner2)
    _caso_segunda_bloqueada(
        lab, record_testsuite_property, "C37",
        [(INS_PRINCIPAL_INV, (OWNER_LAB, a1["hecho"], a1["efecto"], a1["plan"]))],
        [(INS_PRINCIPAL_INV, (owner2, a2["hecho"], a2["efecto"], a2["plan"]))],
        lambda: lab.d080_valido(a1["efecto"]) and lab.d080_valido(a2["efecto"]),
        "SIN_BLOQUEO", owner_b=owner2,
    )


def test_c27_c38_edicion_del_efecto_frente_a_alta_de_asignacion(
        caso, record_testsuite_property) -> None:
    """Topologia que motivo P4. Antes de retirar el row lock, A editaba
    hecho_efectos y tomaba fila -> advisory mientras B tomaba advisory -> fila:
    40P01 sistematico sobre un unico owner y un unico efecto, 5 de 5 en la
    replica. Con el advisory como unico lock root, B espera a A y confirma.
    Un 40P01 aqui es FAIL_LIVENESS, nunca PASS_WITH_EXPECTED_DEADLOCK."""
    lab = caso
    arbol = lab.nuevo_arbol_inversion(Decimal("1000.0000"))
    lab.marcar_principal(arbol, arbol["plan"])
    _caso_segunda_bloqueada(
        lab, record_testsuite_property, "C38",
        [(UPD_EFECTO_IMPORTE, (Decimal("900.0000"), arbol["efecto"]))],
        [(INS_ASIG_INV, (arbol["efecto"], arbol["hija"], Decimal("100.0000"),
                         OWNER_LAB, arbol["hecho"]))],
        lambda: lab.d080_valido(arbol["efecto"]),
        "CONFIRMA",
    )


def test_c27_c38b_cambio_de_tipo_efecto_frente_a_alta_de_principal(
        caso, record_testsuite_property) -> None:
    """Senal P1 bajo concurrencia: A pasa el efecto de GASTO a INVERSION
    mientras B anade una segunda principal. Misma topologia de edicion del
    efecto; tampoco debe producir 40P01."""
    lab = caso
    arbol = lab.nuevo_arbol_inversion(Decimal("1000.0000"))
    lab.marcar_principal(arbol, arbol["plan"])
    lab.tx_owner([(UPD_EFECTO_TIPO, ("GASTO", arbol["efecto"]))])
    _caso_segunda_bloqueada(
        lab, record_testsuite_property, "C38b",
        [(UPD_EFECTO_TIPO, ("INVERSION", arbol["efecto"]))],
        [(INS_PRINCIPAL_INV, (OWNER_LAB, arbol["hecho"], arbol["efecto"], arbol["ajena"]))],
        lambda: lab.d080_valido(arbol["efecto"]),
        "RECHAZO",
    )


# ------------------------------------------------------------
# H-B3-13 -- comprobacion de residuos FINAL (debe ser el ultimo test del fichero)
# ------------------------------------------------------------

def test_c27_zz_sin_residuos_final(lab) -> None:
    """Tras TODA la batería (incluidos C32..C38b, posteriores a test_c27_99):
    sin residuos en el laboratorio."""
    _comprobar_sin_residuos(lab)
