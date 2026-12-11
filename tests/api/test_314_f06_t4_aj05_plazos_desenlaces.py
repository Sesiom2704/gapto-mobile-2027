# ============================================================
# GAPTO MOBILE 2027
# Fichero: test_314_f06_t4_aj05_plazos_desenlaces.py
# Ruta: tests/api/test_314_f06_t4_aj05_plazos_desenlaces.py
# Descripcion: AJ-05 ampliado + R-C7-07 (F06 T4), Fase 4: casos 1-15 del diseno v0.2 §8, oraculos AJ-R2-04 (1-6),
#   replay por ruta con trabajo posterior al COMMIT (AJ-R2-06) y red de seguridad acotada (AJ-R2-03). Perfil BETA_LOCAL
#   (adenda 01, AJ-R3-02): A 8 s / B 40 s, lock_timeout A 3 s / B 0. Los tests que necesitan un plazo corto lo fijan
#   con monkeypatch (`aj.plazo`); el resto usa los valores del perfil. Recuentos exactos y estado HTTP en cada caso.
#   Las rutas de prueba (`/v1/_aj05/...`) se anaden SOLO a la app de cada test; no existen en el producto.
# Version: 0.1.0 (F06 T4 · AJ-05 ampliado + R-C7-07, mandato b4ff6b70… y adenda 01 24113472…)
# Version: 0.1.1 (F06 T4 · AJ-05, adenda 03 3dc097a4… F2): el canario de c17 deja de ser una DSN con credenciales
#   (test_rv3_000); sigue llevando `postgresql://` y `secreto-aj05`, que el oraculo exige ausentes del registro.
# Version: 0.2.0 (F06 T4 · A1 c12, mandato 52ebc57b…, contrato cebb0a9e… con la adenda AN-1..8): c12 con plazo
#   REAL (A = 8 s, sin monkeypatch), ganchos EXTERIORES separados del legado, sonda de XID y marcadora dentro
#   de la transaccion, confirmacion independiente (pg_xact_status) y vencimiento inyectado tras el COMMIT
#   acreditado; controles C-1, C-2a, C-2b, C-3 y de limpieza ante salida excepcional; oraculo VS-01 cerrado
#   (ORACULO_VS01_C12_v1.0) y replay con delta cero. Sustituye al c12 de 1,5 s (blob 6332fb0b…, L418-426).
# Version: 0.3.0 (F06 T4 · A1 subsanacion del cierre, mandato 1c1706ae…, dictamen 724109ac…): AJ-A1C-01 control
#   preabierto con limite ACUMULADO efectivo por operacion (temporizador de cancelacion sobre el deadline absoluto),
#   restante positivo tras el control tambien en C-1 y discriminante determinista de agotamiento; AJ-A1C-03 huella de
#   estado completa en los replays, oraculo C-3 completo con replay idempotente y nulos de anulacion.
# Version: 0.4.0 (F06 T4 · P1-bis, mandato 089f80d4…, DICTAMEN_T4_NEON_H2 AJ-NEON-T4-05/07): `_en_paralelo` con
#   presupuesto instrumental ACUMULADO por escenario (GAPTO_F06AJ05_FIN_PARALELO_S, 120 s por defecto; reloj
#   monotonico; cada join usa solo el restante) y limpieza acotada (GAPTO_F06AJ05_LIMPIEZA_PARALELO_S, 120 s);
#   configuracion fail-closed; plazos contractuales (PLAZO_CLASE_S, LOCK_TIMEOUT_CLASE_MS y los parametros del
#   deadline) revalidados antes y despues; hilo vivo, resultado ausente y excepcion del hilo = fallo explicito;
#   marcas de inicio y fin por peticion y registro en tiempos_instrumentales.jsonl (GAPTO_F06AJ05_EVIDENCIA).
#   c06a exige ademas el SOLAPE demostrado (la segunda peticion empieza antes de que termine la primera).
#   Ningun plazo de producto cambia; discriminantes en test_333.
# Version: 0.5.0 (F06 dictamen 22 · A3, mandato ad71a87e…, AJ-D22 §3.6; solo pruebas): el doble de c13 declara el
#   parametro `foto` que 0912L A3 anade a UnidadDeTrabajo.ejecutar_con_traza (`foto=False` EXPLICITO, sin **kw que
#   acepte en silencio ampliaciones futuras); con la firma vieja el doble lanzaba TypeError y la ruta daba 500 INTERNO.
#   Se conservan 503, TIEMPO_AGOTADO, el contrato de respuesta y la ausencia de 500; se anade una lectura PAT
#   (`GET /v1/patrimonio/resumen`, foto REPEATABLE READ) que tambien da 503 y prueba la propagacion de `foto=True`.
#   El manejador de producto no cambia.
# ============================================================
from __future__ import annotations

import json
import math
import os
import pathlib
import threading
import time
import uuid

import psycopg
import pytest
from fastapi.responses import JSONResponse

import aj05_helpers as aj
import f05_05_helpers as x
import f05_06_m2_helpers as m2
import vs01_api_helpers as h
from app.api import errores_http as eh
from app.api import middleware_peticion as mp
from app.api import registro_peticiones as regp
from app.core import peticion as pet
from app.core.contexto import ContextoOperacion
from app.core.unidad_trabajo import UnidadDeTrabajo

GASTO = aj.GASTO


@pytest.fixture()
def t(tmp_path):
    owner, actor, _cli, cta, ahorro = x.entorno()
    prov = aj.Proveedor()
    reg = aj.registro(tmp_path / "registro")
    cli = aj.cliente(owner, proveedor=prov, registro=reg)
    return {"owner": owner, "actor": actor, "cta": cta, "ahorro": ahorro, "prov": prov, "reg": reg, "cli": cli}


def _post(cli, ruta, cuerpo, **cab):
    return cli.post(ruta, json=cuerpo, headers={**h.AUTH, **cab})


def _codigo(r):
    try:
        return r.json().get("codigo")
    except Exception:  # noqa: BLE001
        return None


def _estados(traza: dict) -> list[str]:
    return [i["estado"] for u in traza["unidades"] for i in u["intentos"]]


# ================================================================== casos 1 y 8: tiempo agotado antes del COMMIT
def test_c01a_c08_lock_timeout_antes_del_commit_no_guardado_y_reenvio_crea_una_vez(t):
    """55P03 del lock_timeout PROPIO (clase A, 3 s) esperando el advisory por raiz -> 503 TIEMPO_AGOTADO, cero filas;
    el reenvio de la MISMA intencion tras liberar crea una sola vez (caso 8)."""
    cuerpo = h.intencion(t["cta"])
    antes = aj.auditoria(t["owner"])
    with aj.bloquear_raiz(cuerpo["intencion_id"]):
        t0 = time.monotonic()
        r = _post(t["cli"], GASTO, cuerpo)
        dur = time.monotonic() - t0
    assert r.status_code == 503 and _codigo(r) == "TIEMPO_AGOTADO", r.text
    assert r.json()["reintentable"] is True
    assert 2.5 < dur < 6.0, dur
    assert aj.hechos(t["owner"], cuerpo["intencion_id"]) == 0 and aj.auditoria(t["owner"]) == antes
    tr = aj.ultima(t["reg"], GASTO)
    assert tr["desenlace"] == "NO_GUARDADO" and tr["persistencia"] == "NINGUNA", tr
    assert "ROLLBACK_CONFIRMADO" in _estados(tr) and any(i["sqlstate"] == "55P03" for u in tr["unidades"]
                                                         for i in u["intentos"]), tr
    r2 = _post(t["cli"], GASTO, cuerpo)
    assert r2.status_code == 200 and r2.json()["idempotente"] is False, r2.text
    assert aj.hechos(t["owner"], cuerpo["intencion_id"]) == 1


def test_c01b_statement_timeout_antes_del_commit_no_guardado(t, monkeypatch):
    """Plazo A de 2 s < lock_timeout de 3 s: salta el statement_timeout PROPIO (57014, con el deadline cumplido)."""
    aj.plazo(monkeypatch, a=2.0)
    cuerpo = h.intencion(t["cta"])
    with aj.bloquear_raiz(cuerpo["intencion_id"]):
        r = _post(t["cli"], GASTO, cuerpo)
    assert r.status_code == 503 and _codigo(r) == "TIEMPO_AGOTADO", r.text
    assert aj.hechos(t["owner"], cuerpo["intencion_id"]) == 0
    tr = aj.ultima(t["reg"], GASTO)
    assert any(i["sqlstate"] == "57014" for u in tr["unidades"] for i in u["intentos"]), tr
    assert tr["persistencia"] == "NINGUNA"


# ================================================================== caso 2: tiempo agotado en los triggers diferidos
def _trigger_diferido_lento(_n, c):
    """Antes del COMMIT: una tabla temporal con un constraint trigger DIFERIDO que duerme; el COMMIT lo ejecuta."""
    c.execute("CREATE TEMP TABLE IF NOT EXISTS aj05_lenta (x int)")
    c.execute("CREATE OR REPLACE FUNCTION pg_temp.aj05_dormir() RETURNS trigger LANGUAGE plpgsql AS "
              "$$ BEGIN PERFORM pg_sleep(30); RETURN NULL; END $$")
    c.execute("CREATE CONSTRAINT TRIGGER aj05_diferido AFTER INSERT ON aj05_lenta DEFERRABLE INITIALLY DEFERRED "
              "FOR EACH ROW EXECUTE FUNCTION pg_temp.aj05_dormir()")
    c.execute("INSERT INTO aj05_lenta VALUES (1)")


def _cardinalidad(owner, hecho_id) -> dict:
    q = {"hechos": "SELECT count(*) FROM gapto.hechos_financieros WHERE id = %s",
         "efectos": "SELECT count(*) FROM gapto.hecho_efectos WHERE hecho_id = %s",
         "conciliaciones": "SELECT count(*) FROM gapto.hecho_movimientos_tesoreria WHERE hecho_id = %s"}
    return {k: h.leer(owner, v, (str(hecho_id),))[0][0] for k, v in q.items()}


def test_c02_b_c_transaction_timeout_corta_el_commit_diferido_indeterminado_y_se_reconcilia(t, monkeypatch):
    """Caso 2 sustituido por la adenda 02 §4 (AJ-R4-04), partes B y C en HTTP. El statement_timeout NO corta el COMMIT
    con triggers diferidos (parte A en test_315); lo corta el transaction_timeout de la sesion (25P04) -> COMMIT_INDETERMINADO
    -> 503 RESULTADO_NO_CONFIRMADO, nunca TIEMPO_AGOTADO ni BACKEND_NO_DISPONIBLE. Reconciliacion: el reenvio con la MISMA
    intencion y el mismo cuerpo deja la cardinalidad exacta de UNA operacion, sin duplicados ni auditoria del intento
    cortado."""
    plazo = float(__import__("os").environ.get("AJ05_PLAZO_C02", "2.0"))   # Neon: mas plazo (latencia), mismo oraculo
    aj.plazo(monkeypatch, a=plazo)
    cuerpo = h.intencion(t["cta"])
    audit_antes = aj.auditoria(t["owner"])
    t["prov"].antes_commit = _trigger_diferido_lento
    t0 = time.monotonic()
    r = _post(t["cli"], GASTO, cuerpo)
    dur = time.monotonic() - t0
    t["prov"].limpiar()
    tr = aj.ultima(t["reg"], GASTO)
    assert r.status_code == 503 and _codigo(r) == "RESULTADO_NO_CONFIRMADO", json.dumps(tr["unidades"])
    intento = tr["unidades"][0]["intentos"][-1]
    assert intento["sqlstate"] == "25P04" and intento["estado"] == "COMMIT_INDETERMINADO", tr
    assert tr["persistencia"] == "COMMIT_INDETERMINADO" and tr["desenlace"] == "INDETERMINADO", tr
    assert dur <= plazo + pet.MARGEN_TRANSACTION_TIMEOUT_S + 1.0, dur
    # persistencia real del intento cortado: ninguna (la sesion murio antes del registro de COMMIT)
    assert _cardinalidad(t["owner"], cuerpo["intencion_id"]) == {"hechos": 0, "efectos": 0, "conciliaciones": 0}
    assert aj.auditoria(t["owner"]) == audit_antes
    audit_cortado = intento and tr["unidades"][0]["audit_request_id"]
    r2 = _post(t["cli"], GASTO, cuerpo)
    assert r2.status_code == 200 and r2.json()["idempotente"] is False, r2.text
    una = _cardinalidad(t["owner"], cuerpo["intencion_id"])
    assert una["hechos"] == 1 and una["efectos"] >= 1 and una["conciliaciones"] >= 1, una
    tras = aj.auditoria(t["owner"])
    r3 = _post(t["cli"], GASTO, cuerpo)
    assert r3.status_code == 200 and r3.json()["idempotente"] is True
    assert _cardinalidad(t["owner"], cuerpo["intencion_id"]) == una and aj.auditoria(t["owner"]) == tras
    assert h.leer(t["owner"], "SELECT count(*) FROM gapto.auditoria WHERE request_id = %s", (audit_cortado,))[0][0] == 0


# ================================================================== caso 3: corte durante el COMMIT
def test_c03a_o6_corte_tras_confirmar_es_indeterminado_y_el_reenvio_es_replay(t):
    cuerpo = h.intencion(t["cta"])
    t["prov"].despues_commit = aj.corte
    r = _post(t["cli"], GASTO, cuerpo)
    t["prov"].limpiar()
    assert r.status_code == 503 and _codigo(r) == "RESULTADO_NO_CONFIRMADO", r.text
    assert "no ha guardado" not in r.json()["mensaje"]
    tr = aj.ultima(t["reg"], GASTO)
    assert tr["persistencia"] == "COMMIT_INDETERMINADO" and tr["desenlace"] == "INDETERMINADO", tr
    assert aj.hechos(t["owner"], cuerpo["intencion_id"]) == 1          # el servidor SI confirmo
    antes = aj.auditoria(t["owner"])
    r2 = _post(t["cli"], GASTO, cuerpo)
    assert r2.status_code == 200 and r2.json()["idempotente"] is True, r2.text
    assert aj.hechos(t["owner"], cuerpo["intencion_id"]) == 1 and aj.auditoria(t["owner"]) == antes


def test_c03b_corte_al_pedir_el_commit_sin_confirmar_es_indeterminado_y_el_reenvio_crea_una_vez(t):
    cuerpo = h.intencion(t["cta"])
    t["prov"].antes_commit = aj.corte
    r = _post(t["cli"], GASTO, cuerpo)
    t["prov"].limpiar()
    assert r.status_code == 503 and _codigo(r) == "RESULTADO_NO_CONFIRMADO", r.text
    assert aj.ultima(t["reg"], GASTO)["persistencia"] == "COMMIT_INDETERMINADO"
    assert aj.hechos(t["owner"], cuerpo["intencion_id"]) == 0
    r2 = _post(t["cli"], GASTO, cuerpo)
    assert r2.status_code == 200 and r2.json()["idempotente"] is False
    assert aj.hechos(t["owner"], cuerpo["intencion_id"]) == 1


# ================================================================== casos 4 y 5 + replay por ruta (AJ-R2-06)
def _v3(t):
    hid = x.gasto(t["cli"], t["cta"], importe="65.00", concepto="FONTANERO")
    m2.marcar_v3(t["owner"], hid)
    return hid


def _ed(cli, hid):
    r = cli.get(f"/v1/hechos/{hid}/edicion", headers=h.AUTH)
    assert r.status_code == 200, r.text
    return r.json()


def _ruta_categoria(t):
    hid = _v3(t)
    e = _ed(t["cli"], hid)
    obras = x.categoria(t["owner"], "Obras")
    return f"/v1/hechos/{hid}/corregir-categoria", "/v1/hechos/{hecho_id}/corregir-categoria", {
        "intencion_id": str(uuid.uuid4()), "row_version": e["row_version"], "motivo": "Categoria mal asignada en V3",
        "categoria_id": str(obras)}


def _ruta_pago(t):
    hid = x.gasto(t["cli"], t["cta"], importe="20.00")
    e = _ed(t["cli"], hid)
    return f"/v1/hechos/{hid}/corregir-pago", "/v1/hechos/{hecho_id}/corregir-pago", {
        "intencion_id": str(uuid.uuid4()), "row_version": e["row_version"],
        "movimiento_row_version": e["movimientos"][0]["row_version"], "motivo": "Importe mal tecleado",
        "error_de_registro": True, "importe": "21.00"}


def _ruta_anular(t):
    hid = x.gasto(t["cli"], t["cta"], importe="30.00")
    e = _ed(t["cli"], hid)
    return f"/v1/hechos/{hid}/anular-duplicado", "/v1/hechos/{hecho_id}/anular-duplicado", {
        "intencion_id": str(uuid.uuid4()), "row_version": e["row_version"],
        "movimientos_row_version": {m["movimiento_id"]: m["row_version"] for m in e["movimientos"]},
        "motivo": "Lo registre dos veces", "duplicado_declarado": True}


def _ruta_transferencia(t):
    hid = x.transferencia(t["cli"], t["cta"], t["ahorro"], importe="500.00")
    e = _ed(t["cli"], hid)
    return f"/v1/transferencias/{hid}/corregir", "/v1/transferencias/{hecho_id}/corregir", {
        "intencion_id": str(uuid.uuid4()), "row_version": e["row_version"],
        "movimientos_row_version": {m["movimiento_id"]: m["row_version"] for m in e["movimientos"]},
        "motivo": "Importe mal tecleado", "error_de_registro": True, "importe": "450.00"}


RUTAS_EDICION = {"corregir-categoria": _ruta_categoria, "corregir-pago": _ruta_pago,
                 "anular-duplicado": _ruta_anular, "transferencia-corregir": _ruta_transferencia}


def _huella(owner):
    return h.leer(owner, "SELECT (SELECT count(*) FROM gapto.auditoria), (SELECT coalesce(sum(row_version), 0) "
                         "FROM gapto.hechos_financieros), (SELECT coalesce(sum(row_version), 0) FROM "
                         "gapto.movimientos_tesoreria), (SELECT count(*) FROM gapto.hecho_efectos)")[0]


@pytest.mark.parametrize("nombre", list(RUTAS_EDICION))
def test_c05_o3_o6_replay_por_ruta_tras_fallo_de_la_segunda_lectura(t, nombre):
    """AJ-R2-06: la escritura confirma (unidad 1); la segunda lectura `estado` falla -> 503 RESULTADO_NO_CONFIRMADO con
    traza ESCRITURA_CONFIRMADA / RESPUESTA_NO_COMPLETADA; el reenvio con la MISMA intencion y el mismo cuerpo devuelve el
    resultado funcional correcto (replay) sin ninguna escritura nueva."""
    ruta, plantilla, cuerpo = RUTAS_EDICION[nombre](t)
    base = t["prov"].aperturas
    t["prov"].al_abrir = lambda n: aj.corte() if n == base + 2 else None
    r = _post(t["cli"], ruta, cuerpo)
    t["prov"].limpiar()
    assert r.status_code == 503 and _codigo(r) == "RESULTADO_NO_CONFIRMADO", r.text
    tr = aj.ultima(t["reg"], plantilla)
    assert tr["persistencia"] == "ESCRITURA_CONFIRMADA / RESPUESTA_NO_COMPLETADA", tr
    assert [u["solo_lectura"] for u in tr["unidades"]] == [False, True], tr
    assert tr["unidades"][0]["intentos"][-1]["estado"] == "COMMIT_CONFIRMADO", tr
    tras_escritura = _huella(t["owner"])
    r2 = _post(t["cli"], ruta, cuerpo)
    assert r2.status_code == 200, r2.text
    j = r2.json()
    assert j["idempotente"] is True and j["intencion_id"] == cuerpo["intencion_id"], j
    assert _huella(t["owner"]) == tras_escritura


def test_c04_plazo_agotado_tras_escritura_confirmada_nunca_es_no_guardado(t, monkeypatch):
    aj.plazo(monkeypatch, a=2.5)
    ruta, plantilla, cuerpo = _ruta_categoria(t)
    t["prov"].despues_commit = lambda _n, _c: aj.dormir_hasta_restante(0.3)
    r = _post(t["cli"], ruta, cuerpo)
    t["prov"].limpiar()
    assert r.status_code == 503 and _codigo(r) == "RESULTADO_NO_CONFIRMADO", r.text
    tr = aj.ultima(t["reg"], plantilla)
    assert tr["persistencia"] == "ESCRITURA_CONFIRMADA / RESPUESTA_NO_COMPLETADA", tr
    assert len(tr["unidades"]) == 2 and tr["unidades"][1]["intentos"] == [], tr   # la lectura ni empezo
    assert tr["anomalias"] == [], tr   # lo decide el manejador global, no la red de seguridad del middleware
    r2 = _post(t["cli"], ruta, cuerpo)
    assert r2.status_code == 200 and r2.json()["idempotente"] is True


# ================================================================== caso 6: reenvio con el primero en curso (B)
def _lab_hip(n, reg):
    from test_294_f06_01h_revision_tipo import LabRev

    class LabN(LabRev):
        def bloque(self, **cambios):
            cambios.setdefault("numero_cuotas", n)
            return super().bloque(**cambios)

    lab = LabN()
    lab.cli = aj.cliente(lab.owner, registro=reg, reloj="2026-10-10T12:00:00")
    return lab


#: Presupuesto instrumental del arnes de los casos 6 (P1-bis, AJ-NEON-T4-07). NO es un plazo de producto.
VARIABLE_FIN_PARALELO = "GAPTO_F06AJ05_FIN_PARALELO_S"
VARIABLE_LIMPIEZA_PARALELO = "GAPTO_F06AJ05_LIMPIEZA_PARALELO_S"
FIN_PARALELO_DEFECTO_S = 120.0
LIMPIEZA_PARALELO_DEFECTO_S = 120.0


def _segundos(entorno, variable: str, defecto: float, minimo: float) -> float:
    """Ausente -> defecto; presente -> numero finito > minimo o ValueError (fail-closed, nunca cae al defecto)."""
    texto = entorno.get(variable)
    if texto is None:
        return defecto
    try:
        valor = float(texto)
    except (TypeError, ValueError):
        raise ValueError(f"{variable} no es un numero: {texto!r}") from None
    if not math.isfinite(valor) or valor <= minimo:
        raise ValueError(f"{variable} debe ser finito y > {minimo}: {texto!r}")
    return valor


def presupuesto_paralelo(entorno=None, retardo: float = 0.8) -> dict:
    """Presupuesto ACUMULADO por escenario (fin) y de limpieza. Incompatible: fin <= retardo (la segunda peticion
    ni siquiera arrancaria dentro del presupuesto)."""
    entorno = os.environ if entorno is None else entorno
    return {"fin_s": _segundos(entorno, VARIABLE_FIN_PARALELO, FIN_PARALELO_DEFECTO_S, retardo),
            "limpieza_s": _segundos(entorno, VARIABLE_LIMPIEZA_PARALELO, LIMPIEZA_PARALELO_DEFECTO_S, 0.0)}


def contractuales_paralelo() -> dict:
    """Plazos contractuales y parametros del deadline vigentes en el proceso (no los toca el arnes)."""
    return {"PLAZO_CLASE_S": dict(pet.PLAZO_CLASE_S), "LOCK_TIMEOUT_CLASE_MS": dict(pet.LOCK_TIMEOUT_CLASE_MS),
            "MINIMO_PARA_INTENTO_S": pet.MINIMO_PARA_INTENTO_S,
            "MARGEN_TRANSACTION_TIMEOUT_S": pet.MARGEN_TRANSACTION_TIMEOUT_S,
            "TOLERANCIA_DEADLINE_S": pet.TOLERANCIA_DEADLINE_S, "PLANTILLAS_CLASE_B": tuple(pet.PLANTILLAS_CLASE_B)}


def _registrar_tiempos(fila: dict) -> None:
    carpeta = os.getenv("GAPTO_F06AJ05_EVIDENCIA")
    if not carpeta:
        return
    p = pathlib.Path(carpeta)
    p.mkdir(parents=True, exist_ok=True)
    with (p / "tiempos_instrumentales.jsonl").open("a", encoding="utf-8") as f:
        f.write(json.dumps(fila, ensure_ascii=False, default=str) + "\n")


def _en_paralelo(f1, f2, retardo=0.8, marcas=None, nombre="paralelo", entorno=None):
    """Lanza f1 y, `retardo` s despues, f2; espera a las dos con un presupuesto ACUMULADO por escenario."""
    antes = contractuales_paralelo()
    p = presupuesto_paralelo(entorno, retardo)
    assert contractuales_paralelo() == antes, "el presupuesto instrumental altero un plazo contractual"
    salida, excepciones, t = {}, {}, {}

    def correr(k, f):
        t[f"{k}_inicio"] = time.monotonic()
        try:
            salida[k] = f()
        except BaseException as e:  # se propaga en el hilo principal, nunca se oculta
            excepciones[k] = e
        finally:
            t[f"{k}_fin"] = time.monotonic()
    a = threading.Thread(target=correr, args=("a", f1), daemon=True)
    b = threading.Thread(target=correr, args=("b", f2), daemon=True)
    t0 = time.monotonic()
    a.start()
    time.sleep(retardo)
    b.start()
    restantes = []
    for hilo in (a, b):
        restante = p["fin_s"] - (time.monotonic() - t0)
        restantes.append(round(restante, 3))
        hilo.join(max(0.0, restante))
    vivos_tras_fin = [k for k, hilo in (("a", a), ("b", b)) if hilo.is_alive()]
    if vivos_tras_fin:  # limpieza acotada: se espera a que terminen para no dejar trabajadores, y se falla igual
        fin_limpieza = time.monotonic() + p["limpieza_s"]
        for hilo in (a, b):
            hilo.join(max(0.0, fin_limpieza - time.monotonic()))
    vivos_tras_limpieza = [k for k, hilo in (("a", a), ("b", b)) if hilo.is_alive()]
    fila = {"escenario": nombre, "presupuesto": p, "retardo_s": retardo, "restante_al_join_s": restantes,
            "total_s": round(time.monotonic() - t0, 3), "vivos_tras_fin": vivos_tras_fin,
            "vivos_tras_limpieza": vivos_tras_limpieza, "excepciones": sorted(excepciones),
            "marcas_rel_s": {k: round(v - t0, 3) for k, v in sorted(t.items())}}
    _registrar_tiempos(fila)
    if marcas is not None:
        marcas.update({k: v - t0 for k, v in t.items()})
    assert contractuales_paralelo() == antes, "un plazo contractual cambio durante el escenario"
    assert not vivos_tras_fin, f"{nombre}: hilo(s) {vivos_tras_fin} vivo(s) tras el presupuesto acumulado {p['fin_s']} s"
    return _resultados(salida, excepciones, nombre)


def _resultados(salida: dict, excepciones: dict, nombre: str):
    """La excepcion de un hilo se propaga tal cual; un resultado ausente es fallo explicito (nunca KeyError)."""
    for k in ("a", "b"):
        if k in excepciones:
            raise excepciones[k]
    ausentes = [k for k in ("a", "b") if k not in salida]
    assert not ausentes, f"{nombre}: resultado ausente en {ausentes}"
    return salida["a"], salida["b"]


def _solape(marcas: dict) -> bool:
    """La segunda peticion empieza MIENTRAS la primera sigue en curso (marcas monotonicas de _en_paralelo)."""
    return marcas["a_inicio"] < marcas["b_inicio"] < marcas["a_fin"]


def test_c06a_reenvio_de_la_compra_de_360_con_el_primero_en_curso(t):
    from test_289_f06_01h_alta_en_compra import LabHip, huella

    class Lab360(LabHip):
        def bloque(self, **cambios):
            cambios.setdefault("numero_cuotas", 360)
            return super().bloque(**cambios)

    lab = Lab360()
    otro = aj.cliente(lab.owner, registro=t["reg"], reloj="2026-10-10T12:00:00")
    lab.cli = aj.cliente(lab.owner, registro=t["reg"], reloj="2026-10-10T12:00:00")
    cuerpo = lab.peticion_hip(hip=lab.bloque())
    marcas = {}
    ra, rb = _en_paralelo(lambda: lab.compra(cuerpo), lambda: lab.compra(cuerpo, cli=otro), marcas=marcas,
                          nombre="c06a")
    # Oraculo concurrente (P1-bis 0.4): la segunda empieza MIENTRAS la primera sigue en curso. Un replay secuencial
    # sin solape no cuenta.
    assert _solape(marcas), ("sin solape", marcas)
    assert ra.status_code == 200 and rb.status_code == 200, (ra.text, rb.text)
    assert sorted([ra.json()["idempotente"], rb.json()["idempotente"]]) == [False, True]
    f = uuid.UUID(ra.json()["hipoteca"]["financiacion_id"])
    assert lab.sql("SELECT count(*) FROM gapto.financiacion_cuotas WHERE financiacion_entidad_id = %s", (f,))[0][0] == 360
    assert lab.sql("SELECT count(*) FROM gapto.previsiones WHERE entidad_id = %s", (f,))[0][0] == 360
    assert lab.sql("SELECT count(*) FROM gapto.hechos_financieros WHERE id = %s", (cuerpo["intencion_id"],))[0][0] == 1
    antes = huella()
    r3 = lab.compra(cuerpo)
    assert r3.status_code == 200 and r3.json()["idempotente"] is True and huella() == antes
    clases = {e["clase"] for e in aj.terminadas(t["reg"], "/v1/propiedades/{propiedad_id}/compra")}
    assert clases == {"B"}
    # Limpieza (AJ-NEON-T4-05): sin trabajadores (lo exige _en_paralelo) ni transacciones abiertas en la base.
    assert lab.sql("SELECT count(*) FROM pg_stat_activity WHERE datname = current_database() "
                   "AND pid <> pg_backend_pid() AND state LIKE 'idle in transaction%%'")[0][0] == 0


def test_c06b_reenvio_de_la_revision_de_360_con_el_primero_en_curso(t):
    lab = _lab_hip(360, t["reg"])
    assert lab.pagar(1, lab.cuerpo()).status_code == 200
    otro = aj.cliente(lab.owner, registro=t["reg"], reloj="2026-10-10T12:00:00")
    cuerpo = lab.cuerpo_rev(desde="2041-04-01", tasa="3.5")
    ra, rb = _en_paralelo(lambda: lab.revisar(cuerpo),
                          lambda: otro.post(f"/v1/hipotecas/{lab.f}/revision", json=cuerpo, headers=h.AUTH),
                          nombre="c06b")
    assert ra.status_code == 200 and rb.status_code == 200, (ra.text, rb.text)
    assert sorted([ra.json()["idempotente"], rb.json()["idempotente"]]) == [False, True]
    assert len(lab.versiones()) == 2
    clases = {e["clase"] for e in aj.terminadas(t["reg"], "/v1/hipotecas/{financiacion_id}/revision")}
    assert clases == {"B"}


# ================================================================== casos 7 y 9
def test_c07_reenvio_tras_confirmar_es_replay(t):
    cuerpo = h.intencion(t["cta"])
    assert _post(t["cli"], GASTO, cuerpo).status_code == 200
    antes = aj.auditoria(t["owner"])
    r = _post(t["cli"], GASTO, cuerpo)
    assert r.status_code == 200 and r.json()["idempotente"] is True
    assert aj.auditoria(t["owner"]) == antes and aj.hechos(t["owner"], cuerpo["intencion_id"]) == 1


def test_c09_misma_intencion_con_otro_contenido_rechazo_vigente(t):
    cuerpo = h.intencion(t["cta"])
    assert _post(t["cli"], GASTO, cuerpo).status_code == 200
    r = _post(t["cli"], GASTO, {**cuerpo, "concepto": "Otra cosa"})
    assert r.status_code == 409 and _codigo(r) == "IDENTIDAD_REUTILIZADA_CON_OTRA_INTENCION", r.text
    assert aj.ultima(t["reg"], GASTO)["desenlace"] == "RECHAZO"


# ================================================================== casos 10 y 11: presupuesto unico
def _ctx(owner):
    return ContextoOperacion.de_usuario(owner, request_id=uuid.uuid4())


def test_c10_ningun_intento_empieza_sin_plazo_y_el_deadline_no_se_reinicia(t):
    """40P01 en cada intento: el backoff consume el MISMO presupuesto; ningun intento empieza con < 0,5 s; el deadline
    es el mismo en todos los intentos y en la segunda unidad (no se reinicia ni por intento ni por unidad)."""
    vistos: list[tuple[float, float]] = []

    @__import__("contextlib").contextmanager
    def prov():
        e = pet.actual()
        vistos.append((e.restante(), e.deadline))
        raise psycopg.errors.DeadlockDetected("deadlock simulado")
        yield  # pragma: no cover

    estado, token = pet.iniciar("POST", "/v1/intenciones/gasto-pagado")
    try:
        estado.deadline = estado.t0 + 2.0
        u = UnidadDeTrabajo(prov, max_intentos=50, espera_inicial_s=0.2)
        with pytest.raises(pet.PlazoAgotado) as e1:
            u.ejecutar(_ctx(t["owner"]), lambda s: None, nombre="u1")
        assert e1.value.motivo == "SIN_PLAZO_PARA_INTENTO"
        n1 = len(vistos)
        with pytest.raises(pet.PlazoAgotado):
            u.ejecutar(_ctx(t["owner"]), lambda s: None, nombre="u2")
    finally:
        pet.terminar(token)
    assert n1 >= 2
    assert all(r >= pet.MINIMO_PARA_INTENTO_S for r, _ in vistos), vistos
    assert {d for _, d in vistos} == {estado.deadline}
    assert [u.nombre for u in estado.unidades] == ["u1", "u2"]
    assert estado.persistencia() is pet.Persistencia.NINGUNA


def test_c11_conexion_y_esperas_no_superan_el_plazo_mas_el_margen(t, monkeypatch):
    aj.plazo(monkeypatch, a=2.0)

    def lento(_n):
        time.sleep(0.9)
        raise psycopg.errors.DeadlockDetected("deadlock simulado")
    t["prov"].al_abrir = lento
    t0 = time.monotonic()
    r = _post(t["cli"], GASTO, h.intencion(t["cta"]))
    dur = time.monotonic() - t0
    t["prov"].limpiar()
    assert r.status_code == 503 and _codigo(r) == "TIEMPO_AGOTADO", r.text
    assert dur <= 2.0 + pet.MARGEN_TRANSACTION_TIMEOUT_S, dur


# ------------------------------------------------------------------ caso 12 (A1 c12): montaje determinista
_C12_PSYCOPG = "3.3.6"
_INTRANS = psycopg.pq.TransactionStatus.INTRANS
_IDLE = psycopg.pq.TransactionStatus.IDLE
_C12_MINIMO_SONDA_S = 0.5          # presupuesto minimo restante antes de cada operacion de sonda (no eleva plazos)
_C12_TABLAS = ("hechos_financieros", "hecho_efectos", "efecto_atribuciones", "movimientos_tesoreria",
               "hecho_movimientos_tesoreria", "hecho_aportaciones_pago")
_C12_DELTA = {"hechos_financieros": 1, "hecho_efectos": 1, "efecto_atribuciones": 1, "movimientos_tesoreria": 1,
              "hecho_movimientos_tesoreria": 1, "hecho_aportaciones_pago": 1, "auditoria": 7}


def _c12_precondiciones() -> None:
    """(a) y AN-2: plazo REAL leido sin monkeypatch y version de psycopg fijada con el atributo privado presente."""
    assert psycopg.__version__ == _C12_PSYCOPG, f"STOP fail-closed: psycopg {psycopg.__version__} != {_C12_PSYCOPG}"
    assert "_outer_transaction" in psycopg.Transaction.__init__.__code__.co_names, "STOP: sin _outer_transaction"
    assert pet.PLAZO_CLASE_S["A"] == 8.0 and pet.LOCK_TIMEOUT_CLASE_MS["A"] == 3000, (pet.PLAZO_CLASE_S,
                                                                                       pet.LOCK_TIMEOUT_CLASE_MS)


def _c12_recuentos() -> dict:
    """Recuento de TODAS las tablas del schema gapto (lista cerrada: otra tabla con delta = FALLO)."""
    with psycopg.connect(h.dsn()) as c:
        tablas = [r[0] for r in c.execute("SELECT tablename FROM pg_tables WHERE schemaname='gapto' ORDER BY 1")]
        return {tb: c.execute(f"SELECT count(*) FROM gapto.{tb}").fetchone()[0] for tb in tablas}


def _c12_agregado(owner, hid: str) -> dict:
    """Filas completas (row_to_json) del agregado VS-01 del hecho y la auditoria del owner, por lectura independiente."""
    q = {"hechos_financieros": "SELECT row_to_json(z)::text FROM gapto.hechos_financieros z WHERE id = %s",
         "hecho_efectos": "SELECT row_to_json(z)::text FROM gapto.hecho_efectos z WHERE hecho_id = %s",
         "efecto_atribuciones": "SELECT row_to_json(z)::text FROM gapto.efecto_atribuciones z WHERE efecto_id IN "
                                "(SELECT id FROM gapto.hecho_efectos WHERE hecho_id = %s)",
         "hecho_movimientos_tesoreria": "SELECT row_to_json(z)::text FROM gapto.hecho_movimientos_tesoreria z "
                                        "WHERE hecho_id = %s",
         "movimientos_tesoreria": "SELECT row_to_json(z)::text FROM gapto.movimientos_tesoreria z WHERE id IN "
                                  "(SELECT movimiento_tesoreria_id FROM gapto.hecho_movimientos_tesoreria "
                                  "WHERE hecho_id = %s)",
         "hecho_aportaciones_pago": "SELECT row_to_json(z)::text FROM gapto.hecho_aportaciones_pago z WHERE hecho_id = %s"}
    out = {k: sorted((json.loads(r[0]) for r in h.leer(owner, v, (hid,))), key=json.dumps) for k, v in q.items()}
    out["auditoria"] = sorted((json.loads(r[0]) for r in h.leer(
        owner, "SELECT row_to_json(z)::text FROM gapto.auditoria z WHERE owner_user_id = %s", (str(owner),))),
        key=json.dumps)
    return out


def _c12_comprobar_oraculo(t, hid: str, ag: dict, audit_req: str) -> None:
    """ORACULO_VS01_C12_v1.0 §1: valores independientes de la respuesta, sin comodines."""
    for tb in _C12_TABLAS:
        assert len(ag[tb]) == 1, (tb, ag[tb])
    hf, ef, at = ag["hechos_financieros"][0], ag["hecho_efectos"][0], ag["efecto_atribuciones"][0]
    mv, hm, ap = ag["movimientos_tesoreria"][0], ag["hecho_movimientos_tesoreria"][0], ag["hecho_aportaciones_pago"][0]
    assert (hf["id"], hf["owner_user_id"], hf["fecha_hecho"], hf["concepto"], hf["importe_total"], hf["moneda"],
            hf["estado_localizacion"], hf["estado"], hf["presupuestable"], hf["row_version"]) == (
        hid, str(t["owner"]), "2026-09-24", "Café", 3.5, "EUR", "DESCONOCIDA", "ACTIVO", True, 4), hf
    assert all(hf[k] is None for k in ("anulado_at", "motivo_anulacion", "localidad_id", "notas",
                                       "numero_participantes_total")), hf
    assert (ef["hecho_id"], ef["tipo_efecto"], ef["importe_delta"], ef["categoria_id"], ef["estado_atribucion"],
            ef["descripcion"], ef["causa_valor_activo"]) == (hid, "GASTO", 3.5, None, "COMPLETA", None, None), ef
    assert (at["efecto_id"], at["actor_id"], at["importe_atribuido"], at["porcentaje_aplicado"],
            at["criterio_atribucion"]) == (ef["id"], str(t["actor"]), 3.5, 100.0, "MANUAL"), at
    assert (mv["cuenta_id"], mv["fecha_movimiento"], mv["importe"], mv["descripcion"], mv["clase_movimiento"],
            mv["estado"], mv["reversion_de_movimiento_id"], mv["row_version"]) == (
        str(t["cta"]), "2026-09-24", -3.5, "Café", "OPERACION", "ACTIVO", None, 2), mv
    assert mv["confirmado_at"] is not None and mv["anulado_at"] is None and mv["motivo_anulacion"] is None, mv
    assert (hm["hecho_id"], hm["movimiento_tesoreria_id"], hm["importe_asignado"]) == (hid, mv["id"], -3.5), hm
    assert (ap["hecho_id"], ap["actor_id"], ap["importe"], ap["porcentaje_aplicado"], ap["criterio_aportacion"],
            ap["medio_pago_codigo"], ap["hecho_movimiento_tesoreria_id"]) == (
        hid, str(t["actor"]), 3.5, 100.0, "PARTICIPACION_CUENTA", None, hm["id"]), ap
    ids = {"hechos_financieros": hf["id"], "hecho_efectos": ef["id"], "efecto_atribuciones": at["id"],
           "movimientos_tesoreria": mv["id"], "hecho_movimientos_tesoreria": hm["id"],
           "hecho_aportaciones_pago": ap["id"]}
    aud = [a for a in ag["auditoria"] if a["request_id"] == audit_req]
    assert len(aud) == 7 and all(a["owner_user_id"] == str(t["owner"]) and a["actor_tipo"] == "USUARIO"
                                 for a in aud), aud
    crear = sorted((a["tabla"], a["registro_id"]) for a in aud if a["accion"] == "CREAR")
    assert crear == sorted(ids.items()) and all(a["datos_antes"] is None for a in aud if a["accion"] == "CREAR"), aud
    act = [a for a in aud if a["accion"] == "ACTUALIZAR"]
    assert len(act) == 1 and (act[0]["tabla"], act[0]["registro_id"]) == ("hechos_financieros", hid), act
    assert act[0]["datos_antes"] is not None and act[0]["motivo"] == (
        "F04-D046 A08-bis: primer GASTO/INGRESO del hecho; decision presupuestable"), act


def _c12_respuesta(r, hid: str, idempotente: bool) -> None:
    assert r.status_code == 200, r.text
    assert r.json() == {"intencion_id": hid, "hecho_id": hid, "idempotente": idempotente, "importe": "3.50",
                        "moneda": "EUR", "estado_atribucion": "COMPLETA", "aportacion_criterio": "PARTICIPACION_CUENTA",
                        "financiacion": "PROPUESTA_ACEPTADA", "estado_categorial": "SIN_CATEGORIA",
                        "aviso": "API de integracion F05-00-B, pendiente de consolidacion F10"}, r.text


def _c12_presupuesto(reg: dict, etapa: str) -> None:
    """AN-4: presupuesto absoluto, recalculado ANTES de cada operacion de sonda; si no cabe: fallo de montaje."""
    e = pet.actual()
    restante = e.restante() if e is not None else None
    reg.setdefault("presupuesto", []).append((etapa, restante))
    if restante is None or restante < _C12_MINIMO_SONDA_S:
        raise AssertionError(f"NO EJERCITADO: sin presupuesto para la sonda {etapa} (restante {restante})")


def _c12_sonda_dentro(obs: dict, hid: str):
    """antes_commit_exterior: XID (if_assigned, nunca pg_current_xact_id), request_id de auditoria, PID real y fila
    marcadora, en la MISMA conexion y transaccion. Dos sentencias como maximo; sin transaccion nueva."""
    def gancho(n, c, info):
        e = pet.actual()
        reg = {"n": n, "info": info, "t_ini": time.monotonic(), "comandos": [],
               "clase": e.clase if e else None, "plazo_efectivo": (e.deadline - e.t0) if e else None}
        obs["dentro"].append(reg)
        try:
            assert c.pgconn.transaction_status == _INTRANS, c.pgconn.transaction_status
            _c12_presupuesto(reg, "xid")
            reg["xid8"], reg["audit_request_id"], reg["pid"] = c.execute(
                "SELECT pg_current_xact_id_if_assigned()::text, current_setting('gapto.request_id', true), "
                "pg_backend_pid()").fetchone()
            reg["comandos"].append("SELECT xid_if_assigned, request_id, pid")
            if reg["xid8"] is not None:
                _c12_presupuesto(reg, "marcadora")
                reg["marcadora"] = c.execute("SELECT xmin::text, row_version FROM gapto.hechos_financieros "
                                             "WHERE id = %s", (hid,)).fetchone()
                reg["comandos"].append("SELECT marcadora")
            reg["estado_tx_tras_sonda"] = c.pgconn.transaction_status
            reg["t_fin"] = time.monotonic()
        except BaseException as exc:   # AN-5: nunca se traga; se conserva y el montaje se aborta
            obs["errores_montaje"].append(("dentro", type(exc).__name__, str(exc)[:200],
                                           str(c.pgconn.transaction_status)))
            raise
    return gancho


_C12_RESERVA_RUTA_S = 0.5         # el limite instrumental acaba 0,5 s antes del deadline de la peticion
_C12_MIN_OP_S = 0.05               # por debajo de este restante no se emite ninguna operacion de control


def _c12_op(k, limite: float, reg: dict, etapa: str, sql: str, params: tuple = ()):
    """AJ-A1C-01: una operacion de la conexion de CONTROL bajo el limite ACUMULADO efectivo. El restante se recalcula
    con el deadline monotonico absoluto `limite` ANTES de la operacion y un temporizador cancela la sentencia si lo
    agota (no se concede a cada sentencia el restante inicial). Agotado = NO EJERCITADO (fallo de montaje)."""
    restante = limite - time.monotonic()
    reg.setdefault("presupuesto_control", []).append((etapa, round(restante, 4)))
    if restante <= _C12_MIN_OP_S:
        raise AssertionError(f"NO EJERCITADO: presupuesto instrumental agotado antes de {etapa} ({restante:.3f} s)")
    temporizador = threading.Timer(restante, k.cancel)
    temporizador.start()
    t0 = time.monotonic()
    try:
        cur = k.execute(sql, params)
        fila = cur.fetchone() if cur.description else None
    except psycopg.errors.QueryCanceled as exc:
        raise AssertionError(f"NO EJERCITADO: {etapa} cancelada al agotar el presupuesto acumulado "
                             f"({restante:.3f} s)") from exc
    finally:
        temporizador.cancel()
    reg.setdefault("comandos", []).append((etapa, round((time.monotonic() - t0) * 1000, 3)))
    return fila


def _c12_huella() -> dict:
    """AJ-A1C-03: huella de ESTADO (filas completas, orden estable) de todas las tablas gapto de la base aislada."""
    with psycopg.connect(h.dsn()) as c:
        tablas = [r[0] for r in c.execute("SELECT tablename FROM pg_tables WHERE schemaname='gapto' ORDER BY 1")]
        return {tb: sorted(r[0] for r in c.execute(f"SELECT row_to_json(z)::text FROM gapto.{tb} z").fetchall())
                for tb in tablas}


def _c12_huella_diff(a: dict, b: dict, maximo: int = 3) -> dict:
    """Detalle de diferencias entre dos huellas (filas nuevas y desaparecidas por tabla), sin normalizar nada."""
    out = {}
    for tb in sorted(set(a) | set(b)):
        sa, sb = set(a.get(tb, [])), set(b.get(tb, []))
        if sa != sb:
            out[tb] = {"n_nuevas": len(sb - sa), "n_desaparecidas": len(sa - sb),
                       "nuevas": sorted(sb - sa)[:maximo], "desaparecidas": sorted(sa - sb)[:maximo]}
    return out


def _c12_sin_cambio_de_estado(antes: dict, contexto: str) -> None:
    diferencias = _c12_huella_diff(antes, _c12_huella())
    assert not diferencias, f"CAMBIO DE ESTADO ({contexto}): {json.dumps(diferencias, ensure_ascii=False)[:3000]}"


def _c12_sonda_fuera(obs: dict, owner, hid: str, inyectar: bool):
    """despues_commit_exterior: restante al retorno, IDLE, confirmacion independiente por la conexion de CONTROL
    preabierta (autocommit, sin transaccion ni snapshot previos; rol gapto_runtime en su propia transaccion de lectura)
    bajo el limite ACUMULADO efectivo (AJ-A1C-01) y, solo despues, la inyeccion en el MISMO EstadoPeticion."""
    def gancho(n, c, info):
        e = pet.actual()
        reg = {"n": n, "info": info, "restante_al_retorno": e.deadline - info["t_retorno"], "comandos": [],
               "estado_tx": c.pgconn.transaction_status, "http_request_id": str(e.http_request_id),
               "id_estado": id(e)}
        obs["fuera"].append(reg)
        dentro = [d for d in obs["dentro"] if d["n"] == n]
        if not dentro or dentro[-1].get("xid8") is None:
            reg["sin_escritura"] = True
            return
        d = dentro[-1]
        k = obs["control"]
        limite = e.deadline - _C12_RESERVA_RUTA_S
        reg["limite_instrumental_restante"] = limite - time.monotonic()
        reg["pid_control"] = k.info.backend_pid
        try:
            assert k.pgconn.transaction_status == _IDLE, "control con transaccion previa (snapshot antiguo)"
            t0 = time.monotonic()
            _c12_op(k, limite, reg, "BEGIN", "BEGIN ISOLATION LEVEL READ COMMITTED READ ONLY")
            _c12_op(k, limite, reg, "SET LOCAL ROLE", "SET LOCAL ROLE gapto_runtime")
            _c12_op(k, limite, reg, "set_config owner", "SELECT set_config('gapto.owner_user_id', %s, true)",
                    (str(owner),))
            reg["marcadora_fuera"] = _c12_op(k, limite, reg, "marcadora",
                                             "SELECT xmin::text, row_version FROM gapto.hechos_financieros "
                                             "WHERE id = %s", (hid,))
            top = int(d["xid8"])
            xmin = int(d["marcadora"][0])
            sub = ((top >> 32) << 32) + xmin            # misma epoca: ventana fresca, sin envoltura
            reg["xid8_top"], reg["xid8_marcadora"] = str(top), str(sub)
            reg["estado_top"], reg["estado_marcadora"] = _c12_op(
                k, limite, reg, "pg_xact_status",
                "SELECT pg_xact_status(%s::xid8)::text, pg_xact_status(%s::xid8)::text", (str(top), str(sub)))
            _c12_op(k, limite, reg, "COMMIT", "COMMIT")
            reg["coste_control_s"] = time.monotonic() - t0
            reg["restante_tras_control"] = e.restante()
            reg["restante_antes_inyeccion"] = e.restante()
            if inyectar:
                if reg["restante_antes_inyeccion"] <= 0:
                    reg["vencimiento_natural"] = True             # NO EJERCITADO: no se presenta como inyeccion
                    return
                e.deadline = time.monotonic()
                reg["inyeccion_wall"] = time.time()
        except BaseException as exc:   # AN-5
            obs["errores_montaje"].append(("fuera", type(exc).__name__, str(exc)[:200]))
            if k.pgconn.transaction_status != _IDLE:
                k.rollback()                                       # aborto seguro del control, nunca del negocio
            raise
    return gancho


def _c12_ejecutar(t, *, inyectar: bool, provocar: bool = False) -> dict:
    """Montaje comun de c12 y C-1. T0: la marcadora no existe. Conexion de CONTROL preabierta antes de la peticion
    (autocommit, sin snapshot; su apertura no consume el plazo de negocio). Restauracion en finally (AN-5, (h))."""
    cuerpo = h.intencion(t["cta"])
    hid = cuerpo["intencion_id"]
    assert aj.hechos(t["owner"], hid) == 0                          # T0: marcadora ausente, fixture nuevo
    prov = t["prov"]
    obs = {"dentro": [], "fuera": [], "errores_montaje": []}
    ev0 = len(prov.eventos_exteriores)
    antes = _c12_recuentos()
    t_ap = time.monotonic()
    obs["control"] = psycopg.connect(h.dsn(), autocommit=True, connect_timeout=5)
    obs["control_apertura_ms"] = round((time.monotonic() - t_ap) * 1000, 3)
    prov.antes_commit_exterior = _c12_sonda_dentro(obs, hid)
    prov.despues_commit_exterior = _c12_sonda_fuera(obs, t["owner"], hid, inyectar)
    try:
        r = _post(t["cli"], GASTO, cuerpo)
        if provocar:
            raise AssertionError("salida excepcional provocada (control de limpieza)")
    finally:
        prov.limpiar()
        obs.pop("control").close()
    return {"cuerpo": cuerpo, "hid": hid, "obs": obs, "r": r, "antes": antes, "despues": _c12_recuentos(),
            "tr": aj.ultima(t["reg"], GASTO), "eventos": prov.eventos_exteriores[ev0:]}


def _c12_iso(wall: float) -> str:
    import datetime
    return datetime.datetime.fromtimestamp(wall, datetime.timezone.utc).isoformat()


def _c12_volcar(nombre: str, datos) -> None:
    """Evidencia opcional (costes de sonda, marcas, eventos): solo si GAPTO_C12_EVIDENCIA apunta a un directorio."""
    import os
    destino = os.getenv("GAPTO_C12_EVIDENCIA")
    if destino:
        with open(os.path.join(destino, f"{nombre}_{uuid.uuid4().hex[:8]}.json"), "w", encoding="utf-8") as f:
            json.dump(datos, f, ensure_ascii=False, indent=1, default=str)


def _c12_comprobar(t, x: dict, *, inyectado: bool) -> None:
    obs, tr, hid = x["obs"], x["tr"], x["hid"]
    _c12_volcar("c12_inyectado" if inyectado else "c12_c1", {"obs": obs, "tr": tr, "eventos": x["eventos"]})
    assert obs["errores_montaje"] == [], f"FALLO DE MONTAJE: {obs['errores_montaje']}"
    escrituras = [d for d in obs["dentro"] if d.get("xid8") is not None]
    assert len(escrituras) == 1, f"FALLO: {len(escrituras)} transacciones exteriores de escritura: {obs['dentro']}"
    d = escrituras[0]
    f = [g for g in obs["fuera"] if g["n"] == d["n"]]
    assert len(f) == 1, obs["fuera"]
    f = f[0]
    # (a) plazo REAL en la peticion
    assert d["clase"] == "A" and abs(d["plazo_efectivo"] - 8.0) < 1e-9, d
    # AN-2: exterior real, IDLE antes del BEGIN, sin savepoint, sin transaccion nueva por la sonda
    assert d["info"]["outer_transaction"] is True and not d["info"]["savepoint_name"], d["info"]
    assert d["info"]["estado_previo"] == _IDLE and d["estado_tx_tras_sonda"] == _INTRANS, d
    # AN-1: un unico COMMIT exterior de escritura por apertura y peticion; RELEASE no cuenta
    req = [ev for ev in x["eventos"] if ev["http_request_id"] == tr["http_request_id"]]
    assert [ev["evento"] for ev in req if ev["n"] == d["n"]] == ["ANTES_COMMIT", "RETORNO_COMMIT"], req
    assert t["prov"].commits_exteriores.get(d["n"]) == 1
    # (b) XID real no nulo, request_id de auditoria correlacionado con el registro
    unidad = [u for u in tr["unidades"] if not u["solo_lectura"]]
    assert len(unidad) == 1 and unidad[0]["audit_request_id"] == d["audit_request_id"], (tr["unidades"], d)
    assert d["marcadora"] is not None and d["marcadora"][1] == 4, d
    # (c) retorno del COMMIT antes del deadline original; IDLE tras COMMIT
    assert f["restante_al_retorno"] > 0 and f["estado_tx"] == _IDLE, f
    # (d) confirmacion independiente positiva y correlacionada (misma fila, misma version; top y sub confirmados),
    #     dentro del limite instrumental acumulado y con restante POSITIVO tras el control (tambien en C-1, AJ-A1C-01)
    assert f["restante_tras_control"] > 0, f
    assert [c[0] for c in f["comandos"]] == ["BEGIN", "SET LOCAL ROLE", "set_config owner", "marcadora",
                                             "pg_xact_status", "COMMIT"], f["comandos"]
    assert f["marcadora_fuera"] == d["marcadora"], (f, d)
    assert f["estado_top"] == "committed" and f["estado_marcadora"] == "committed", f
    assert f["http_request_id"] == tr["http_request_id"] and f["id_estado"] == d["info"]["id_estado_peticion"], f
    # (e) inyeccion antes de TERMINADA, con restante positivo justo antes
    if inyectado:
        assert not f.get("vencimiento_natural") and f["restante_antes_inyeccion"] > 0, f
        assert "inyeccion_wall" in f and tr["hora_utc"] > _c12_iso(f["inyeccion_wall"]), (f, tr["hora_utc"])
    else:
        assert "inyeccion_wall" not in f, f
    # (f) resultado
    _c12_respuesta(x["r"], hid, idempotente=False)
    assert tr["desenlace"] == "CONFIRMADO" and tr["persistencia"] == "ESCRITURA_CONFIRMADA", tr
    assert tr["fuera_de_plazo"] is inyectado, tr
    # (g) estado independiente: lista cerrada de deltas y oraculo VS-01
    delta = {k: x["despues"][k] - x["antes"].get(k, 0) for k in x["despues"] if x["despues"][k] != x["antes"].get(k, 0)}
    assert delta == _C12_DELTA, delta
    ag = _c12_agregado(t["owner"], hid)
    _c12_comprobar_oraculo(t, hid, ag, d["audit_request_id"])
    # (g) replay del mismo estado: 200 idempotente, mismo contenido y CERO CAMBIO DE ESTADO (huella completa de todas
    #     las tablas gapto, con updated_at y versiones, sin normalizar; AJ-A1C-03)
    antes = _c12_huella()
    r2 = _post(t["cli"], GASTO, x["cuerpo"])
    _c12_respuesta(r2, hid, idempotente=True)
    _c12_sin_cambio_de_estado(antes, "replay de c12")
    assert _c12_agregado(t["owner"], hid) == ag


def test_c12_respuesta_posterior_al_deadline_devuelve_el_resultado_real(t):
    """A1 c12: COMMIT exterior confirmado ANTES del deadline real (A = 8 s) y vencimiento inyectado despues; la
    respuesta es el resultado real (200, CONFIRMADO, fuera_de_plazo True) y el replay no crea nada."""
    _c12_precondiciones()
    _c12_comprobar(t, _c12_ejecutar(t, inyectar=True), inyectado=True)


def test_c12_control_c1_sin_vencimiento(t):
    """C-1: el mismo montaje sin inyectar: 200, fuera_de_plazo False, un unico COMMIT exterior de escritura."""
    _c12_precondiciones()
    _c12_comprobar(t, _c12_ejecutar(t, inyectar=False), inyectado=False)


def _c12_anidada(t, *, rollback_exterior: bool) -> dict:
    """C-2: escritura REAL (etiqueta marcadora) dentro de un savepoint con RELEASE y despues COMMIT o rollback
    EXTERIOR, sobre una conexion del proveedor (sin HTTP). El gancho legado actua de espia en el RELEASE."""
    prov = aj.Proveedor()
    eid = uuid.uuid4()
    vistos, en_release = [], []
    prov.antes_commit = lambda n, c: en_release.append((c.pgconn.transaction_status, len(vistos),
                                                        len(prov.eventos_exteriores)))
    prov.antes_commit_exterior = lambda n, c, info: vistos.append(
        ("antes", c.execute("SELECT pg_current_xact_id_if_assigned()::text").fetchone()[0]))
    prov.despues_commit_exterior = lambda n, c, info: vistos.append(("retorno", c.pgconn.transaction_status))
    out = {"eid": eid, "vistos": vistos, "en_release": en_release, "prov": prov}
    try:
        with prov() as c:
            c.autocommit = True
            try:
                with c.transaction():
                    with c.transaction():
                        c.execute("INSERT INTO gapto.etiquetas (id, owner_user_id, nombre) VALUES (%s, %s, %s)",
                                  (str(eid), str(t["owner"]), f"c12-c2 {eid.hex[:8]}"))
                    out["estado_tras_release"] = c.pgconn.transaction_status
                    out["vistos_tras_release"] = len(vistos)
                    out["top"] = c.execute("SELECT pg_current_xact_id_if_assigned()::text").fetchone()[0]
                    if rollback_exterior:
                        raise RuntimeError("rollback exterior deliberado (C-2b)")
            except RuntimeError:
                out["rollback"] = True
    finally:
        prov.limpiar()
    with psycopg.connect(h.dsn()) as k:
        out["existe"] = k.execute("SELECT count(*) FROM gapto.etiquetas WHERE id = %s", (str(eid),)).fetchone()[0]
        out["estado_top"] = k.execute("SELECT pg_xact_status(%s::xid8)::text", (out["top"],)).fetchone()[0]
    return out


def test_c12_control_c2a_release_y_commit_exterior_real(t):
    """C-2a: durante el RELEASE la transaccion sigue INTRANS y el gancho exterior NO se dispara; en el COMMIT exterior
    real se dispara una sola vez (antes y retorno) y la escritura queda confirmada."""
    x = _c12_anidada(t, rollback_exterior=False)
    assert x["en_release"][0] == (_INTRANS, 0, 0), x["en_release"]          # gancho legado en el RELEASE
    assert x["estado_tras_release"] == _INTRANS and x["vistos_tras_release"] == 0, x
    assert x["top"] is not None and x["vistos"] == [("antes", x["top"]), ("retorno", _IDLE)], x["vistos"]
    assert list(x["prov"].commits_exteriores.values()) == [1], x["prov"].commits_exteriores
    assert x["existe"] == 1 and x["estado_top"] == "committed", x


def test_c12_control_c2b_release_y_rollback_exterior(t):
    """C-2b: RELEASE seguido de rollback EXTERIOR: el gancho exterior no se dispara nunca, la marcadora no existe y el
    top queda abortado."""
    x = _c12_anidada(t, rollback_exterior=True)
    assert x.get("rollback") is True and x["estado_tras_release"] == _INTRANS and x["top"] is not None, x
    assert x["vistos"] == [] and x["prov"].commits_exteriores == {}, x
    assert not [ev for ev in x["prov"].eventos_exteriores if ev["evento"] == "RETORNO_COMMIT"], x
    assert x["existe"] == 0 and x["estado_top"] == "aborted", x


def test_c12_control_c3_fallo_al_pedir_el_commit_exterior(t):
    """C-3: corte al pedir el COMMIT exterior (patron c03b): 503 RESULTADO_NO_CONFIRMADO, desenlace indeterminado,
    sin gancho posterior ni inyeccion; el reenvio crea una sola vez (sin afirmar rollback probado)."""
    cuerpo = h.intencion(t["cta"])
    hid = cuerpo["intencion_id"]
    posteriores = []
    t["prov"].antes_commit_exterior = aj.corte
    t["prov"].despues_commit_exterior = lambda n, c, info: posteriores.append(n)
    try:
        r = _post(t["cli"], GASTO, cuerpo)
    finally:
        t["prov"].limpiar()
    assert r.status_code == 503 and _codigo(r) == "RESULTADO_NO_CONFIRMADO", r.text
    tr = aj.ultima(t["reg"], GASTO)
    assert tr["persistencia"] == "COMMIT_INDETERMINADO" and tr["desenlace"] == "INDETERMINADO", tr
    assert tr["fuera_de_plazo"] is False and posteriores == [], (tr, posteriores)
    assert aj.hechos(t["owner"], hid) == 0
    antes = _c12_recuentos()
    r2 = _post(t["cli"], GASTO, cuerpo)
    _c12_respuesta(r2, hid, idempotente=False)
    despues = _c12_recuentos()
    assert {k: despues[k] - antes.get(k, 0) for k in despues if despues[k] != antes.get(k, 0)} == _C12_DELTA
    assert aj.hechos(t["owner"], hid) == 1
    # AJ-A1C-03 (ORACULO_VS01_C12 §2): el agregado creado por el reenvio cumple el oraculo completo y un replay posterior
    # del mismo estado es idempotente con CERO cambio de estado (huella completa, sin normalizar)
    tr2 = aj.ultima(t["reg"], GASTO)
    req2 = [u["audit_request_id"] for u in tr2["unidades"] if not u["solo_lectura"]]
    assert len(req2) == 1 and tr2["desenlace"] == "CONFIRMADO", tr2
    ag = _c12_agregado(t["owner"], hid)
    _c12_comprobar_oraculo(t, hid, ag, req2[0])
    huella = _c12_huella()
    _c12_respuesta(_post(t["cli"], GASTO, cuerpo), hid, idempotente=True)
    _c12_sin_cambio_de_estado(huella, "replay tras el reenvio de C-3")
    assert _c12_agregado(t["owner"], hid) == ag


def test_c12_control_presupuesto_instrumental_agotado(t):
    """AJ-A1C-01, discriminante DETERMINISTA del limite acumulado de la conexion de control (sin benchmark):
    (a) presupuesto ya agotado: NO EJERCITADO sin emitir ninguna operacion;
    (b) una operacion lenta se CANCELA al agotar el restante acumulado (no recibe un limite propio mayor), y la
        conexion de control sigue utilizable; la duracion queda acotada por el presupuesto, no por la sentencia."""
    k = psycopg.connect(h.dsn(), autocommit=True, connect_timeout=5)
    try:
        reg = {}
        with pytest.raises(AssertionError, match="NO EJERCITADO: presupuesto instrumental agotado"):
            _c12_op(k, time.monotonic() - 0.001, reg, "agotado", "SELECT 1")
        assert "comandos" not in reg, reg
        reg = {}
        limite = time.monotonic() + 0.4
        _c12_op(k, limite, reg, "rapida", "SELECT 1")                              # cabe: se emite
        t0 = time.monotonic()
        with pytest.raises(AssertionError, match="cancelada al agotar el presupuesto acumulado"):
            _c12_op(k, limite, reg, "lenta", "SELECT pg_sleep(5)")
        duracion = time.monotonic() - t0
        assert duracion < 0.4 + 1.0, f"la cancelacion no respeto el presupuesto acumulado: {duracion:.3f} s"
        assert [c[0] for c in reg["comandos"]] == ["rapida"], reg
        assert k.execute("SELECT 1").fetchone() == (1,)                            # control utilizable tras cancelar
    finally:
        k.close()


def test_c12_control_limpieza_ante_salida_excepcional(t):
    """(h): con una salida excepcional provocada dentro del caso, los ganchos exteriores quedan restaurados y una
    peticion posterior en el mismo proveedor no se contamina (ni sonda ni inyeccion ni fuera de plazo)."""
    with pytest.raises(AssertionError, match="salida excepcional provocada"):
        _c12_ejecutar(t, inyectar=True, provocar=True)
    assert t["prov"].antes_commit_exterior is None and t["prov"].despues_commit_exterior is None
    assert pet.actual() is None and pet.PLAZO_CLASE_S["A"] == 8.0
    cuerpo = h.intencion(t["cta"])
    r = _post(t["cli"], GASTO, cuerpo)
    _c12_respuesta(r, cuerpo["intencion_id"], idempotente=False)
    assert aj.ultima(t["reg"], GASTO)["fuera_de_plazo"] is False


# ================================================================== caso 13 (parte en suite): el plazo no es ErrorMotor
def test_c13_plazo_agotado_no_es_error_motor_y_lo_traduce_un_manejador_global(t, monkeypatch):
    from app.core.errores import ErrorMotor

    assert not issubclass(pet.PlazoAgotado, ErrorMotor)
    original = UnidadDeTrabajo.ejecutar_con_traza

    vistas: list[tuple[str, bool, bool]] = []    # (nombre de la unidad, solo_lectura, foto) que recibe el doble

    def agotar(self, contexto, operacion, *, nombre="operacion", solo_lectura=False, foto=False):
        vistas.append((nombre, solo_lectura, foto))
        raise pet.PlazoAgotado("SIN_PLAZO_PARA_INTENTO", unidad=nombre)
    monkeypatch.setattr(UnidadDeTrabajo, "ejecutar_con_traza", agotar)
    ruta, _p, cuerpo = "/v1/hechos/{}/corregir-categoria".format(uuid.uuid4()), None, {
        "intencion_id": str(uuid.uuid4()), "row_version": 1, "motivo": "x", "categoria_id": str(uuid.uuid4())}
    for metodo, url, c in (("POST", GASTO, h.intencion(t["cta"])), ("POST", ruta, cuerpo),
                           ("GET", "/v1/previsiones/pendientes", None), ("GET", "/v1/patrimonio/resumen?desde=2026-09-01&hasta=2026-10-01", None)):
        antes = len(vistas)
        r = t["cli"].request(metodo, url, json=c, headers=h.AUTH)
        assert r.status_code == 503 and _codigo(r) == "TIEMPO_AGOTADO", (url, r.text)
        assert set(r.json()) == {"codigo", "mensaje", "reintentable"}, r.json()          # contrato de respuesta
        assert len(vistas) == antes + 1, (url, vistas[antes:])                          # el doble SI se ejercito
        if url == "/v1/patrimonio/resumen?desde=2026-09-01&hasta=2026-10-01":                                             # D22: propagacion de foto
            assert vistas[-1][1:] == (True, True), vistas[-1]
        else:
            assert vistas[-1][2] is False, vistas[-1]
    monkeypatch.setattr(UnidadDeTrabajo, "ejecutar_con_traza", original)


# ================================================================== oraculos AJ-R2-04 y red de seguridad
def _app_con_rutas(t, monkeypatch=None):
    from fastapi.testclient import TestClient

    from app.api.app import create_app

    cfg = h.configuracion(t["owner"])
    app = create_app(cfg, reloj=x.reloj(aj.RELOJ), proveedor_conexion=t["prov"], registro=t["reg"])
    u = UnidadDeTrabajo(t["prov"], rol_runtime=cfg.rol_runtime)
    ctx = lambda: ContextoOperacion.de_usuario(t["owner"], request_id=uuid.uuid4())  # noqa: E731

    @app.post("/v1/_aj05/bloqueo-sin-dml")
    def bloqueo_sin_dml():
        u.ejecutar(ctx(), lambda s: s.uno("SELECT id FROM gapto.cuentas WHERE id = %s FOR UPDATE", (t["cta"],)),
                   nombre="AJ05 bloqueo")
        raise psycopg.OperationalError("conexion perdida (simulada)")

    @app.post("/v1/_aj05/lectura-sin-xid")
    def lectura_sin_xid():
        u.ejecutar(ctx(), lambda s: s.uno("SELECT 1"), nombre="AJ05 lectura")
        raise psycopg.OperationalError("conexion perdida (simulada)")

    @app.post("/v1/_aj05/solo-lectura-escribe")
    def solo_lectura_escribe():
        u.ejecutar(ctx(), lambda s: s.uno("SELECT id FROM gapto.cuentas WHERE id = %s FOR UPDATE", (t["cta"],)),
                   nombre="AJ05 solo lectura", solo_lectura=True)
        return {"ok": True}

    @app.post("/v1/_aj05/confirma-y-rechaza")
    def confirma_y_rechaza():
        u.ejecutar(ctx(), lambda s: s.uno("SELECT 1"), nombre="AJ05 confirma")
        return JSONResponse({"codigo": "VERSION_DESFASADA", "mensaje": "x", "reintentable": False}, status_code=409)

    @app.post("/v1/_aj05/confirma-y-dice-no-guardado")
    def confirma_y_dice_no_guardado():
        u.ejecutar(ctx(), lambda s: s.uno("SELECT 1"), nombre="AJ05 confirma")
        status, cuerpo = eh.tiempo_agotado()
        return JSONResponse(cuerpo, status_code=status)

    @app.post("/v1/_aj05/confirma-y-lanza-rechazo")
    def confirma_y_lanza_rechazo():
        from app.core.errores import CodigoError, ErrorMotor
        u.ejecutar(ctx(), lambda s: s.uno("SELECT 1"), nombre="AJ05 confirma")
        raise ErrorMotor(CodigoError.VERSION_DESFASADA, "rechazo funcional tras un COMMIT (prueba)")

    @app.post("/v1/_aj05/corte-en-la-operacion")
    def corte_en_la_operacion():
        def op(s):
            s.uno("SELECT set_config('statement_timeout', '0', true)")   # solo el transaction_timeout puede cortar
            s.uno("SELECT pg_sleep(10)")
        u.ejecutar(ctx(), op, nombre="AJ05 corte en la operacion")
        return {"ok": True}

    @app.post("/v1/_aj05/falla")
    def falla():
        raise RuntimeError("password=secreto-aj05 CONCEPTO-SECRETO-AJ05 postgresql://usuario-aj05@host/db?password=secreto-aj05")

    @app.get("/v1/_aj05/ok")
    def ok():
        return {"ok": True}

    return TestClient(app, raise_server_exceptions=False)


def test_o1_xid_sin_dml_falso_positivo_conservador_documentado(t):
    """AJ-R2-04 (1): una unidad no declarada solo lectura que solo bloquea (FOR UPDATE, XID asignado, sin DML) cuenta
    como potencialmente persistente: un error posterior es RESULTADO_NO_CONFIRMADO (falso positivo conservador)."""
    cli = _app_con_rutas(t)
    r = cli.post("/v1/_aj05/bloqueo-sin-dml", headers=h.AUTH)
    assert r.status_code == 503 and _codigo(r) == "RESULTADO_NO_CONFIRMADO", r.text
    tr = aj.ultima(t["reg"], "/v1/_aj05/bloqueo-sin-dml")
    assert tr["unidades"][0]["intentos"][0]["xid_auxiliar"] is True
    assert tr["persistencia"] == "ESCRITURA_CONFIRMADA / RESPUESTA_NO_COMPLETADA"


def test_o1b_el_xid_no_es_el_criterio(t):
    """Sin XID asignado (un SELECT), la unidad potencialmente persistente confirmada sigue contando: el criterio es el
    seguimiento explicito, no el XID."""
    cli = _app_con_rutas(t)
    r = cli.post("/v1/_aj05/lectura-sin-xid", headers=h.AUTH)
    assert r.status_code == 503 and _codigo(r) == "RESULTADO_NO_CONFIRMADO", r.text
    tr = aj.ultima(t["reg"], "/v1/_aj05/lectura-sin-xid")
    assert tr["unidades"][0]["intentos"][0]["xid_auxiliar"] is False
    assert tr["unidades"][0]["intentos"][0]["estado"] == "COMMIT_CONFIRMADO"


def test_solo_lectura_es_read_only_desde_la_primera_sentencia(t):
    cli = _app_con_rutas(t)
    r = cli.post("/v1/_aj05/solo-lectura-escribe", headers=h.AUTH)
    assert r.status_code >= 500, r.text
    tr = aj.ultima(t["reg"], "/v1/_aj05/solo-lectura-escribe")
    assert tr["unidades"][0]["intentos"][0]["sqlstate"] == "25006", tr
    assert tr["persistencia"] == "NINGUNA"


def test_o2_rechazo_funcional_tras_commit_se_conserva(t, monkeypatch):
    """AJ-R2-04 (2) y AJ-R2-03: la red de seguridad NUNCA convierte un 4xx. En la lista cerrada: sin anomalia; fuera de
    ella: anomalia registrada y el rechazo se devuelve tal cual."""
    cli = _app_con_rutas(t)
    r = cli.post("/v1/_aj05/confirma-y-rechaza", headers=h.AUTH)
    assert r.status_code == 409 and _codigo(r) == "VERSION_DESFASADA", r.text
    tr = aj.ultima(t["reg"], "/v1/_aj05/confirma-y-rechaza")
    assert tr["anomalias"] == ["RECHAZO_TRAS_COMMIT_NO_PREVISTO:VERSION_DESFASADA"], tr
    monkeypatch.setattr(mp, "RECHAZOS_TRAS_COMMIT_PREVISTOS",
                        mp.RECHAZOS_TRAS_COMMIT_PREVISTOS | {("POST", "/v1/_aj05/confirma-y-rechaza", 409)})
    r = cli.post("/v1/_aj05/confirma-y-rechaza", headers=h.AUTH)
    assert r.status_code == 409 and _codigo(r) == "VERSION_DESFASADA"
    assert aj.ultima(t["reg"], "/v1/_aj05/confirma-y-rechaza")["anomalias"] == []


def test_o2b_lista_cerrada_del_inventario_completa():
    """Las 23 rutas de la lista cerrada de la Fase 1 (INVENTARIO_FRONTERAS §3), sin anadidos."""
    assert len(mp.RECHAZOS_TRAS_COMMIT_PREVISTOS) == 23
    assert all(m == "POST" and s in (409, 422) for m, _r, s in mp.RECHAZOS_TRAS_COMMIT_PREVISTOS)


def test_red_de_seguridad_sustituye_solo_un_no_guardado_falso(t):
    cli = _app_con_rutas(t)
    r = cli.post("/v1/_aj05/confirma-y-dice-no-guardado", headers=h.AUTH)
    assert r.status_code == 503 and _codigo(r) == "RESULTADO_NO_CONFIRMADO", r.text
    assert int(r.headers["content-length"]) == len(r.content)
    tr = aj.ultima(t["reg"], "/v1/_aj05/confirma-y-dice-no-guardado")
    assert tr["anomalias"] == ["RED_DE_SEGURIDAD:TIEMPO_AGOTADO"], tr


# ================================================================== caso 15: registro de peticiones
def test_c15a_recibida_y_terminada_con_identidades_separadas(t):
    intento, cuerpo = str(uuid.uuid4()), h.intencion(t["cta"])
    r = _post(t["cli"], GASTO, cuerpo, **{"X-Gapto-Intento-Id": intento, "X-Gapto-Intencion-Id": cuerpo["intencion_id"]})
    assert r.status_code == 200
    ev = aj.eventos(t["reg"])
    rec = [e for e in ev if e["evento"] == "RECIBIDA"][-1]
    ter = aj.ultima(t["reg"], GASTO)
    assert "ruta" not in rec and rec["clase_provisional"] == "A"
    assert rec["http_request_id"] == ter["http_request_id"]
    assert ter["client_attempt_id"] == intento and ter["intencion_id"] == cuerpo["intencion_id"]
    assert len({ter["http_request_id"], ter["client_attempt_id"], ter["intencion_id"]}) == 3
    audit = ter["unidades"][0]["audit_request_id"]                          # el request_id vigente de la unidad
    assert audit not in (ter["http_request_id"], intento)
    assert h.leer(t["owner"], "SELECT count(*) FROM gapto.auditoria WHERE request_id = %s", (audit,))[0][0] > 0
    assert ter["desenlace"] == "CONFIRMADO" and ter["estado_http"] == 200
    for k in ("conexion_ms", "transaccion_ms", "commit_ms"):
        assert ter["unidades"][0]["intentos"][0][k] is not None
    assert ter["duracion_ms"] > 0


def test_c15b_cabeceras_ausentes_o_mal_formadas_y_ruta_no_resuelta(t):
    r = t["cli"].get("/v1/no-existe-aj05", headers={**h.AUTH, "X-Gapto-Intento-Id": "no-es-un-uuid"})
    assert r.status_code == 404
    ter = aj.terminadas(t["reg"])[-1]
    assert ter["ruta"] == "NO_RESUELTA" and ter["client_attempt_id"] == "INVALIDO" and ter["intencion_id"] is None


def test_c15c_excepcion_del_backend_registra_terminada_sin_mensaje(t):
    cli = _app_con_rutas(t)
    r = cli.post("/v1/_aj05/falla", headers=h.AUTH)
    assert r.status_code == 500 and _codigo(r) == "INTERNO"
    ter = aj.ultima(t["reg"], "/v1/_aj05/falla")
    assert ter["excepcion"] == "RuntimeError" and ter["desenlace"] == "EXCEPCION"


def test_c15d_logger_no_disponible_al_arrancar_no_arranca(tmp_path, monkeypatch):
    fichero = tmp_path / "soy_un_fichero"
    fichero.write_text("x")
    with pytest.raises(regp.RegistroNoDisponible):
        regp.RegistroPeticiones.abrir(fichero)
    with pytest.raises(regp.RegistroNoDisponible):
        regp.desde_entorno({})
    raiz_repo = __import__("pathlib").Path(regp.__file__).resolve().parents[3]
    with pytest.raises(regp.RegistroNoDisponible):
        regp.desde_entorno({"GAPTO_LOG_DIR": str(raiz_repo / "logs_aj05")})
    assert not (raiz_repo / "logs_aj05").exists()
    # y la factoria de arranque lo exige (fail-closed)
    from app.api import app as adaptador
    for k, v in {"GAPTO_ENV": "development", "GAPTO_DATABASE_URL": h.dsn(), "GAPTO_DEV_OWNER_USER_ID": str(uuid.uuid4()),
                 "GAPTO_DEV_TOKEN": h.TOKEN, "GAPTO_DEV_DB_ALLOWLIST": h.nombre_base()}.items():
        monkeypatch.setenv(k, v)
    monkeypatch.delenv("GAPTO_LOG_DIR", raising=False)
    with pytest.raises(regp.RegistroNoDisponible):
        adaptador.create_app_desde_entorno()
    monkeypatch.setenv("GAPTO_LOG_DIR", str(tmp_path / "logs_ok"))
    assert adaptador.create_app_desde_entorno() is not None
    assert list((tmp_path / "logs_ok").glob("peticiones-*.jsonl"))


def _peticiones_fijas(cli, cta):
    """Respuestas comparables con y sin fallo del registro: OK, rechazo 4xx, 5xx de excepcion y ruta inexistente."""
    cuerpo = h.intencion(cta, intencion_id="2b0f0b8e-1c55-4b0c-9a49-5f0000a05a05")
    salida = []
    for metodo, ruta, c in (("GET", "/v1/_aj05/ok", None), ("POST", GASTO, {**cuerpo, "importe": "x"}),
                            ("POST", "/v1/_aj05/falla", None), ("GET", "/v1/no-existe-aj05", None)):
        r = cli.request(metodo, ruta, json=c, headers=h.AUTH)
        cab = {k: v for k, v in r.headers.items() if k.lower() in ("content-type", "content-length")}
        salida.append((r.status_code, r.content, cab))
    return salida


def test_o4_o5_c15e_el_logger_que_falla_no_cambia_ninguna_respuesta(t, tmp_path, monkeypatch):
    """AJ-R2-04 (4) y (5): con el registro fallando en cada escritura (tambien durante una excepcion del backend), el
    codigo, el cuerpo y las cabeceras funcionales son identicos; se cuenta el fallo y la consola recibe un texto fijo."""
    base = _peticiones_fijas(_app_con_rutas(t), t["cta"])
    avisos: list[str] = []
    roto = aj.registro(tmp_path / "roto", consola=avisos.append)

    def romper(_evento):
        raise OSError("disco lleno (simulado) password=secreto-aj05")
    monkeypatch.setattr(roto, "_escribir_linea", romper)
    t2 = {**t, "reg": roto}
    assert _peticiones_fijas(_app_con_rutas(t2), t["cta"]) == base
    assert roto.fallos >= 8 and set(avisos) == {regp.AVISO_CONSOLA}


def test_c15f_barrido_de_secretos_e_importes(t):
    cli = _app_con_rutas(t)
    cuerpo = h.intencion(t["cta"], importe="98765.43", concepto="CONCEPTO-SECRETO-AJ05",
                         financiacion=h.propuesta_self_100("98765.43"))
    _post(cli, GASTO, cuerpo)
    cli.post("/v1/_aj05/falla", headers=h.AUTH)
    texto = t["reg"].fichero_actual().read_text(encoding="utf-8")
    for prohibido in (h.TOKEN, "Bearer", "98765", "CONCEPTO-SECRETO", "secreto-aj05", "postgresql://", h.dsn(),
                      "password"):
        assert prohibido not in texto, prohibido


def test_c15g_rotacion_diaria_y_retencion(tmp_path):
    import datetime as dt

    hoy = [dt.date(2026, 11, 22)]
    reg = regp.RegistroPeticiones.abrir(tmp_path, hoy=lambda: hoy[0])
    viejo = tmp_path / "peticiones-20261001.jsonl"
    reciente = tmp_path / "peticiones-20261101.jsonl"
    ajeno = tmp_path / "otro.jsonl"
    for f in (viejo, reciente, ajeno):
        f.write_text("{}\n")
    hoy[0] = dt.date(2026, 11, 23)
    reg.escribir({"evento": "X"})
    assert reg.fichero_actual().name == "peticiones-20261123.jsonl"
    assert not viejo.exists() and reciente.exists() and ajeno.exists()
    assert json.loads(reg.fichero_actual().read_text(encoding="utf-8").splitlines()[-1])["evento"] == "X"


def test_o2c_rechazo_de_error_motor_tras_commit_no_lo_convierte_el_manejador(t):
    cli = _app_con_rutas(t)
    r = cli.post("/v1/_aj05/confirma-y-lanza-rechazo", headers=h.AUTH)
    assert r.status_code == 409 and _codigo(r) == "VERSION_DESFASADA", r.text


# ================================================================== limites por clase y procedencia del error
def _proveedor_con_sesion(*sets):
    import contextlib

    @contextlib.contextmanager
    def prov():
        with psycopg.connect(h.dsn()) as c:
            c.autocommit = True
            for s in sets:
                c.execute(s)
            c.autocommit = False
            yield c
    return prov


@pytest.mark.parametrize("metodo,ruta,lock", [("POST", "/v1/intenciones/gasto-pagado", "3s"),
                                              ("POST", "/v1/hipotecas/x/revision", "0"),
                                              ("POST", "/v1/propiedades/x/compra", "0")])
def test_c16_lock_timeout_por_clase_explicito_sin_herencia_de_sesion(t, metodo, ruta, lock):
    """A: lock_timeout 3 s; B: 0 EXPLICITO aunque la sesion (o el rol) traiga otro valor; statement_timeout propio."""
    u = UnidadDeTrabajo(_proveedor_con_sesion("SET lock_timeout = '17s'", "SET statement_timeout = '99s'"))
    estado, token = pet.iniciar(metodo, ruta)
    try:
        vistos = u.ejecutar(_ctx(t["owner"]), lambda s: (s.uno("SHOW lock_timeout")[0],
                                                         s.uno("SHOW statement_timeout")[0]), nombre="c16")
    finally:
        pet.terminar(token)
    assert vistos[0] == lock and vistos[1] not in ("99s", "0"), vistos
    assert estado.clase == ("A" if lock == "3s" else "B")


def test_c17_57014_de_una_cancelacion_externa_no_es_plazo_ni_se_reintenta(t):
    u = UnidadDeTrabajo(aj.Proveedor())

    def op(s):
        pid = s.uno("SELECT pg_backend_pid()")[0]

        def cancelar():
            time.sleep(0.5)
            with psycopg.connect(h.dsn(), autocommit=True) as c:
                c.execute("SELECT pg_cancel_backend(%s)", (pid,))
        threading.Thread(target=cancelar, daemon=True).start()
        s.uno("SELECT pg_sleep(5)")

    estado, token = pet.iniciar("POST", "/v1/intenciones/gasto-pagado")
    try:
        with pytest.raises(BaseException) as e:
            u.ejecutar(_ctx(t["owner"]), op, nombre="c17")
    finally:
        pet.terminar(token)
    assert not isinstance(e.value, pet.PlazoAgotado), e.value
    intentos = estado.unidades[0].intentos
    assert len(intentos) == 1 and intentos[0].sqlstate == "57014", intentos
    assert intentos[0].estado is pet.EstadoUnidad.ROLLBACK_CONFIRMADO


def test_c18_55p03_de_otro_origen_en_clase_b_no_es_plazo(t):
    u = UnidadDeTrabajo(aj.Proveedor())
    estado, token = pet.iniciar("POST", "/v1/hipotecas/x/revision")
    try:
        with psycopg.connect(h.dsn()) as retiene:
            retiene.execute("SELECT id FROM gapto.cuentas WHERE id = %s FOR UPDATE", (t["cta"],))
            with pytest.raises(BaseException) as e:
                u.ejecutar(_ctx(t["owner"]), lambda s: s.uno(
                    "SELECT id FROM gapto.cuentas WHERE id = %s FOR UPDATE NOWAIT", (t["cta"],)), nombre="c18")
            retiene.rollback()
    finally:
        pet.terminar(token)
    assert not isinstance(e.value, pet.PlazoAgotado), e.value
    assert estado.unidades[0].intentos[0].sqlstate == "55P03"


def test_c19_corte_de_sesion_antes_del_commit_es_indeterminado_nunca_500_ni_no_guardado(t, monkeypatch):
    """Diseno §5.2 (hallazgo en Neon): el transaction_timeout corta la sesion (25P04) DURANTE la operacion, antes de pedir
    el COMMIT, en una unidad potencialmente persistente -> CORTE_ANTES_DEL_COMMIT -> 503 RESULTADO_NO_CONFIRMADO
    (reintentable); nunca un 500 INTERNO no reintentable ni TIEMPO_AGOTADO."""
    aj.plazo(monkeypatch, a=1.5)
    cli = _app_con_rutas(t)
    r = cli.post("/v1/_aj05/corte-en-la-operacion", headers=h.AUTH)
    tr = aj.ultima(t["reg"], "/v1/_aj05/corte-en-la-operacion")
    assert r.status_code == 503 and _codigo(r) == "RESULTADO_NO_CONFIRMADO", json.dumps(tr["unidades"])
    assert r.json()["reintentable"] is True
    i = tr["unidades"][0]["intentos"][-1]
    assert i["sqlstate"] == "25P04" and i["estado"] == "CORTE_ANTES_DEL_COMMIT", i
    assert tr["persistencia"] == "ESCRITURA_INTERRUMPIDA"


def test_c19b_sin_llegar_a_conectar_es_backend_no_disponible(t):
    t["prov"].al_abrir = aj.corte
    r = _post(t["cli"], GASTO, h.intencion(t["cta"]))
    t["prov"].limpiar()
    # el desenlace VIGENTE de una base inalcanzable (BD_NO_DISPONIBLE de la traduccion del motor o
    # BACKEND_NO_DISPONIBLE del adaptador): 503 reintentable, sin afirmar que no se guardo nada
    assert r.status_code == 503 and _codigo(r) in ("BD_NO_DISPONIBLE", "BACKEND_NO_DISPONIBLE"), r.text
    assert r.json()["reintentable"] is True and "nada" not in r.json()["mensaje"].lower()
    tr = aj.ultima(t["reg"], GASTO)
    assert tr["unidades"][0]["intentos"][-1]["estado"] == "ABORTADA_SIN_COMMIT" and tr["persistencia"] == "NINGUNA"
