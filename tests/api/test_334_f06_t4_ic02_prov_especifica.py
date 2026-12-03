# ============================================================
# GAPTO MOBILE 2027
# Fichero: test_334_f06_t4_ic02_prov_especifica.py
# Ruta: tests/api/test_334_f06_t4_ic02_prov_especifica.py
# Descripcion: F06 T4 · P1-bis (mandato 089f80d4…; DICTAMEN_T4_NEON_H2 AJ-NEON-T4-04): montaje IC-02 PROV-ESPECIFICA.
#   NO sustituye a IC-02 de test_295 (oraculo original, LOCAL-REAL): mide en el proveedor el caso de IC-02 (revision
#   de 360 primero, pago HTTP de clase A despues) y CLASIFICA el desenlace con un oraculo completo:
#     - contencion real: A retenido en su barrera antes del COMMIT con sus locks; B (pago, clase A) en Lock DETRAS de A
#       sobre la financiacion (pg_locks); pid de B (application_name hip_B) y su peticion (http_request_id y
#       audit_request_id del registro de peticiones) correlacionados; secuencia temporal registrada;
#     - revision A correcta: 200, dos versiones de condiciones, G2 (capital = suma de cuotas), ninguna cuota pagada,
#       sin deadlocks ni reintentos 40P01/40001;
#     - pago B: 503 solo si es TIEMPO_AGOTADO por el 55P03 del lock_timeout PROPIO de clase A (intento con sqlstate
#       55P03, clase A, espera >= lock_timeout contractual), sin hecho, sin conciliacion, sin auditoria de su
#       peticion y con la cuota 1 ABIERTA; o 409 VERSION_DESFASADA con la version efectiva posterior a la del pago;
#     - reintento inequivoco: el reenvio del payload ORIGINAL (version obsoleta) da su desenlace contractual sin
#       pagar; una operacion NUEVA (otra intencion) con la version vigente aplica UNA vez; su reenvio es replay.
#   `clasificar` es puro (sin base) y lo discriminan los tests sinteticos de este modulo (falsos positivos del
#   montaje: sin contencion, 503 de otro origen, efecto parcial o duplicado, revision invalida). El caso real usa el
#   arnes de test_295 y solo corre con GAPTO_F06HIP_CONCURRENCIA=1 (base desechable; COMMIT real). Retencion extra
#   OPCIONAL de A tras observar la contencion (GAPTO_IC02PE_RETENCION_EXTRA_S, 0 por defecto): es instrumental
#   (barrera del arnes), no toca plazos, locks ni orden; en local permite ejercitar la rama 503.
#   Calificacion: «IC-02: LOCAL-REAL PASS (oraculo original); NEON: PROV-ESPECIFICA PASS (alcance demostrado)».
# Version: 0.1.0 (F06 T4 · P1-bis)
# ============================================================
from __future__ import annotations

import json
import os
import pathlib
import time
import uuid
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient

import aj05_helpers as aj
import f05_05_helpers as x5
import f06_01_b1_helpers as b
import test_237_f06_01_b1r_intencion_concurrente_serial as t237
import test_295_f06_01h_concurrencia_serial as t295
import vs01_api_helpers as h
from app.api.app import create_app
from app.core import peticion as pet
from test_294_f06_01h_revision_tipo import LabRev

PAGO = "/v1/hipotecas/{financiacion_id}/cuotas/{numero}/pago"
FINANCIACION = t295.FINANCIACION


# ================================================================== oraculo puro
def clasificar(d: dict) -> list[str]:
    """Lista de violaciones del oraculo PROV-ESPECIFICA (vacia = PASS del alcance demostrado)."""
    v: list[str] = []
    c = d.get("contencion") or {}
    if not c.get("b_esperaba") or not set(c.get("espera_b") or []) & FINANCIACION:
        v.append("SIN_CONTENCION: B no se observo en Lock detras de A sobre la financiacion")
    if not c.get("pid_b") or not c.get("http_request_id_b") or c.get("peticiones_b_en_ventana") != 1:
        v.append("SIN_CORRELACION: pid de B y su peticion no estan correlacionados")
    a = d.get("A") or {}
    if a.get("http") != (200, None) or a.get("versiones") != 2 or not a.get("g2_ok") or a.get("pagadas") != []:
        v.append(f"REVISION_A_INVALIDA: {a}")
    if a.get("deadlocks_delta") != 0 or set(a.get("reintentos") or []) & {"40P01", "40001"}:
        v.append("ANOMALIA_DE_CONCURRENCIA en A")
    bb = d.get("B") or {}
    efectos = bb.get("efectos") or {}
    sin_efectos = (efectos.get("hecho") == 0 and efectos.get("conciliaciones") == 0 and efectos.get("efectos") == 0
                   and efectos.get("auditoria_b") == 0 and bb.get("cuota1_estado") == "ABIERTA")
    if bb.get("http") == (503, "TIEMPO_AGOTADO"):
        r = bb.get("registro") or {}
        intentos = r.get("intentos") or []
        propio = (r.get("clase") == "A" and any(i.get("sqlstate") == "55P03" for i in intentos)
                  and (r.get("espera_ms") or 0) >= pet.LOCK_TIMEOUT_CLASE_MS["A"]
                  and r.get("desenlace") == "NO_GUARDADO")
        if not propio:
            v.append(f"503_DE_OTRO_ORIGEN: {r}")
        if not sin_efectos:
            v.append(f"EFECTO_PARCIAL_EN_B: {efectos} cuota1={bb.get('cuota1_estado')}")
    elif bb.get("http") == (409, "VERSION_DESFASADA"):
        if not (bb.get("version_efectiva") or 0) > (bb.get("version_pedida") or 0):
            v.append("409_SIN_VERSION_EFECTIVA_POSTERIOR")
        if not sin_efectos:
            v.append(f"EFECTO_PARCIAL_EN_B: {efectos} cuota1={bb.get('cuota1_estado')}")
    else:
        v.append(f"DESENLACE_B_NO_CONTRACTUAL: {bb.get('http')}")
    rt = d.get("reintento") or {}
    if rt.get("reenvio_original_http") not in ((409, "VERSION_DESFASADA"),) or rt.get("reenvio_original_hecho") != 0:
        v.append(f"REENVIO_ORIGINAL_NO_CONTRACTUAL: {rt}")
    if rt.get("nueva_http") != (200, False) or rt.get("nueva_hechos") != 1:
        v.append(f"OPERACION_NUEVA_NO_APLICADA_UNA_VEZ: {rt}")
    if rt.get("reenvio_nueva_http") != (200, True) or rt.get("reenvio_nueva_hechos") != 1:
        v.append(f"DUPLICADO_O_SIN_REPLAY: {rt}")
    return v


def calificacion(violaciones: list[str]) -> str:
    return "NEON: PROV-ESPECIFICA PASS (alcance demostrado)" if not violaciones else "PROV-ESPECIFICA FALLO"


# ================================================================== discriminantes sinteticos (sin base)
def _base(**cambios) -> dict:
    d = {"contencion": {"b_esperaba": True, "espera_b": ["fila:gapto.entidades"], "pid_b": 4242,
                        "http_request_id_b": "r-b", "peticiones_b_en_ventana": 1},
         "A": {"http": (200, None), "versiones": 2, "g2_ok": True, "pagadas": [], "deadlocks_delta": 0, "reintentos": []},
         "B": {"http": (503, "TIEMPO_AGOTADO"), "cuota1_estado": "ABIERTA",
               "efectos": {"hecho": 0, "conciliaciones": 0, "efectos": 0, "auditoria_b": 0},
               "registro": {"clase": "A", "intentos": [{"n": 1, "sqlstate": "55P03"}], "espera_ms": 3004.0,
                            "desenlace": "NO_GUARDADO"},
               "version_pedida": 3, "version_efectiva": 4},
         "reintento": {"reenvio_original_http": (409, "VERSION_DESFASADA"), "reenvio_original_hecho": 0,
                       "nueva_http": (200, False), "nueva_hechos": 1, "reenvio_nueva_http": (200, True),
                       "reenvio_nueva_hechos": 1}}
    for ruta, valor in cambios.items():
        objetivo = d
        partes = ruta.split("__")
        for p in partes[:-1]:
            objetivo = objetivo[p]
        objetivo[partes[-1]] = valor
    return d


def test_pe_base_503_contractual_es_pass():
    assert clasificar(_base()) == []


def test_pe_base_409_version_desfasada_es_pass():
    assert clasificar(_base(B__http=(409, "VERSION_DESFASADA"))) == []


@pytest.mark.parametrize("cambio", [{"contencion__b_esperaba": False}, {"contencion__espera_b": []},
                                    {"contencion__espera_b": ["advisory:INTENCION"]}])
def test_pe_rechaza_sin_contencion(cambio):
    assert any(x.startswith("SIN_CONTENCION") for x in clasificar(_base(**cambio)))


@pytest.mark.parametrize("cambio", [{"contencion__pid_b": None}, {"contencion__peticiones_b_en_ventana": 2}])
def test_pe_rechaza_sin_correlacion(cambio):
    assert any(x.startswith("SIN_CORRELACION") for x in clasificar(_base(**cambio)))


@pytest.mark.parametrize("cambio", [
    {"B__registro__intentos": [{"n": 1, "sqlstate": "57014"}]},        # statement_timeout, no lock_timeout
    {"B__registro__intentos": [{"n": 1, "sqlstate": None}]},           # sin intento con 55P03 (p. ej. SIN_PLAZO)
    {"B__registro__clase": "B"},                                        # un 55P03 de clase B no es contractual
    {"B__registro__espera_ms": 120.0},                                  # 503 sin esperar el lock_timeout de 3 s
    {"B__registro__desenlace": "INDETERMINADO"}])
def test_pe_rechaza_503_de_otro_origen(cambio):
    assert any(x.startswith("503_DE_OTRO_ORIGEN") for x in clasificar(_base(**cambio)))


@pytest.mark.parametrize("cambio", [{"B__efectos__hecho": 1}, {"B__efectos__conciliaciones": 1},
                                    {"B__efectos__auditoria_b": 3}, {"B__cuota1_estado": "REALIZADA"}])
@pytest.mark.parametrize("http", [(503, "TIEMPO_AGOTADO"), (409, "VERSION_DESFASADA")])
def test_pe_rechaza_efecto_parcial(cambio, http):
    assert any(x.startswith("EFECTO_PARCIAL_EN_B") for x in clasificar(_base(B__http=http, **cambio)))


@pytest.mark.parametrize("cambio", [{"reintento__nueva_hechos": 2}, {"reintento__reenvio_nueva_hechos": 2},
                                    {"reintento__reenvio_nueva_http": (200, False)}])
def test_pe_rechaza_duplicado(cambio):
    assert any(x.startswith(("DUPLICADO", "OPERACION_NUEVA")) for x in clasificar(_base(**cambio)))


@pytest.mark.parametrize("cambio", [{"A__http": (409, "VERSION_DESFASADA")}, {"A__versiones": 1},
                                    {"A__g2_ok": False}, {"A__pagadas": [(1,)]}])
def test_pe_rechaza_revision_invalida(cambio):
    assert any(x.startswith("REVISION_A_INVALIDA") for x in clasificar(_base(**cambio)))


def test_pe_rechaza_reenvio_original_que_paga_y_409_sin_version_posterior():
    assert any(x.startswith("REENVIO_ORIGINAL") for x in clasificar(_base(reintento__reenvio_original_hecho=1)))
    assert "409_SIN_VERSION_EFECTIVA_POSTERIOR" in clasificar(
        _base(B__http=(409, "VERSION_DESFASADA"), B__version_efectiva=3))


def test_pe_rechaza_desenlace_no_contractual():
    assert any(x.startswith("DESENLACE_B_NO_CONTRACTUAL") for x in clasificar(_base(B__http=(500, "INTERNO"))))
    assert any(x.startswith("DESENLACE_B_NO_CONTRACTUAL") for x in clasificar(_base(B__http=(200, None))))


# ================================================================== caso real (base desechable, COMMIT real)
REAL = pytest.mark.skipif(os.getenv("GAPTO_F06HIP_CONCURRENCIA") != "1",
                          reason="IC-02 PROV-ESPECIFICA: solo con GAPTO_F06HIP_CONCURRENCIA=1 (base desechable)")
arnes = t295.arnes                       # el mismo arnes autouse de test_295 (pausas, reintentos, limpieza)
presupuesto_g5 = t295.presupuesto_g5     # presupuestos instrumentales vigilados de test_295 (P1)


def _cliente_registrado(owner, nombre: str, reg) -> TestClient:
    cfg = h.configuracion(owner, GAPTO_DATABASE_URL=t237._dsn(nombre))
    return TestClient(create_app(cfg, reloj=x5.reloj(b.RELOJ), registro=reg), raise_server_exceptions=False)


def _efectos(lab, hecho_id: str, audit_ids: list[str]) -> dict:
    uno = lambda q, p: lab.sql(q, p)[0][0]  # noqa: E731
    return {"hecho": uno("SELECT count(*) FROM gapto.hechos_financieros WHERE id = %s", (hecho_id,)),
            "conciliaciones": uno("SELECT count(*) FROM gapto.hecho_movimientos_tesoreria WHERE hecho_id = %s",
                                  (hecho_id,)),
            "efectos": uno("SELECT count(*) FROM gapto.hecho_efectos WHERE hecho_id = %s", (hecho_id,)),
            "auditoria_b": uno("SELECT count(*) FROM gapto.auditoria WHERE request_id = ANY(%s::uuid[])",
                               ([a for a in audit_ids if a],))}


def _cuota1(lab) -> str:
    return lab.sql("SELECT p.estado FROM gapto.financiacion_cuotas q JOIN gapto.previsiones p ON p.id = q.prevision_id "
                   "WHERE q.financiacion_entidad_id = %s AND q.numero_cuota = 1", (lab.f,))[0][0]


def _http(r, idem=False):
    if idem:
        return (r.status_code, r.json().get("idempotente") if r.status_code == 200 else r.json().get("codigo"))
    return (r.status_code, r.json().get("codigo") if r.status_code >= 400 else None)


@REAL
@pytest.mark.parametrize("rep", [1, 2, 3])
def test_ic02_prov_especifica(rep, tmp_path, monkeypatch):
    extra = float(os.getenv("GAPTO_IC02PE_RETENCION_EXTRA_S", "0"))
    assert extra >= 0
    lab = LabRev()
    reg = aj.registro(tmp_path / "registro_b")
    ca = t295.cliente(lab.owner, t295.A)
    cb = _cliente_registrado(lab.owner, t295.B, reg)
    pago = lab.cuerpo()
    version_pedida = pago["row_version_esperada"]
    rev = lab.cuerpo_rev(desde="2026-04-01")
    if extra:
        original = t295.foto_locks

        def foto_y_retener():                 # instrumental: A sigue en su barrera `extra` s mas
            f = original()
            time.sleep(extra)
            return f
        monkeypatch.setattr(t295, "foto_locks", foto_y_retener)
    marcas = {"t0_utc": time.time()}
    traza = t295.intercalar(f"IC-02-PE_rep{rep}", lambda: t295.revisar(lab, ca, rev),
                            lambda: t295.pagar(lab, cb, 1, pago), espera=True)
    marcas["fin_utc"] = time.time()
    datos = t295.cerrar(f"IC-02-PE_rep{rep}", traza, g2=t295.g2(lab), pagadas=t295.pagadas(lab),
                        versiones=len(lab.versiones()))
    b_pid = sorted({f["pid"] for f in traza["pg_locks"] if f["app"] == t295.B})
    terminadas_b = aj.terminadas(reg, PAGO)
    eb = terminadas_b[0] if terminadas_b else {}
    intentos = [i for u in eb.get("unidades", []) for i in u.get("intentos", [])]
    audit_b = [u.get("audit_request_id") for u in eb.get("unidades", [])]
    capital, suma, n, minimo, maximo = t295.g2(lab)
    d = {"caso": f"IC-02-PE_rep{rep}", "retencion_extra_s": extra, "marcas": marcas,
         "contencion": {"b_esperaba": traza["b_esperaba_con_a_retenido"], "espera_b": traza["espera_b"],
                        "pid_b": b_pid[0] if len(b_pid) == 1 else None, "http_request_id_b": eb.get("http_request_id"),
                        "audit_request_id_b": audit_b, "peticiones_b_en_ventana": len(terminadas_b),
                        "pg_locks": traza["pg_locks"], "tiempos": traza.get("tiempos_instrumentales")},
         "A": {"http": tuple(datos["A"]) if isinstance(datos["A"], (list, tuple)) else datos["A"],
               "versiones": datos["versiones"], "g2_ok": Decimal(capital) == Decimal(suma) and n == maximo and minimo == 1,
               "pagadas": datos["pagadas"], "deadlocks_delta": datos["deadlocks"][1] - datos["deadlocks"][0],
               "reintentos": datos["reintentos"]},
         "B": {"http": tuple(datos["B"]) if isinstance(datos["B"], (list, tuple)) else datos["B"],
               "cuota1_estado": _cuota1(lab), "efectos": _efectos(lab, pago["intencion_id"], audit_b),
               "registro": {"clase": eb.get("clase"), "intentos": intentos, "espera_ms": eb.get("duracion_ms"),
                            "desenlace": eb.get("desenlace"), "codigo": eb.get("codigo"),
                            "persistencia": eb.get("persistencia")},
               "version_pedida": version_pedida, "version_efectiva": lab.hipoteca()["row_version"]}}
    # Reintento inequivoco: payload ORIGINAL (version obsoleta) y despues una operacion NUEVA con la version vigente.
    r1 = t295.pagar(lab, cb, 1, pago)
    nueva = lab.cuerpo()
    r2 = t295.pagar(lab, cb, 1, nueva)
    r3 = t295.pagar(lab, cb, 1, nueva)
    cuenta = lambda i: lab.sql("SELECT count(*) FROM gapto.hechos_financieros WHERE id = %s", (i,))[0][0]  # noqa: E731
    d["reintento"] = {"reenvio_original_http": _http(r1), "reenvio_original_hecho": cuenta(pago["intencion_id"]),
                      "nueva_intencion": nueva["intencion_id"], "nueva_http": _http(r2, idem=True),
                      "nueva_hechos": cuenta(nueva["intencion_id"]), "reenvio_nueva_http": _http(r3, idem=True),
                      "reenvio_nueva_hechos": cuenta(nueva["intencion_id"])}
    d["violaciones"] = clasificar(d)
    d["calificacion"] = calificacion(d["violaciones"])
    destino = os.getenv("GAPTO_F06HIP_EVIDENCIA")
    if destino:
        p = pathlib.Path(destino)
        p.mkdir(parents=True, exist_ok=True)
        (p / f"IC-02-PE_rep{rep}_{uuid.uuid4().hex[:6]}.json").write_text(
            json.dumps(d, default=str, ensure_ascii=False, indent=1), encoding="utf-8")
    assert d["violaciones"] == [], json.dumps(d, default=str)[:3000]
