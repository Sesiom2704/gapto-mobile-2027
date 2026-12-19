# ============================================================
# GAPTO MOBILE 2027
# Fichero: test_388_saud1_b7_t_c1_40f_40g.py
# Ruta: tests/api/test_388_saud1_b7_t_c1_40f_40g.py
# Descripcion: S-AUD-1 fase 1 · B7 (UXF C1) · H-14 (PASO0 §4; B7-C1v11-T.1; dictamen 32 §1-2). Tests de la
#   regresion versionada R45 del contrato C1 v0.9 §21.5 que no tenian test propio:
#   - T-C1-40f «W-HIP-02 conserva sus guardas» (mutante: «los mutantes vigentes de W-HIP-02, sin duplicar»):
#     (a) oraculo estatico: los blobs del escritor (hipotecas/pago.py, hipotecas/rutas.py, hipotecas/vinculo.py) y
#         de sus tests (test_293, test_295) son los de 48519c5 (antes de C1);
#     (b) oraculo dinamico: el cuerpo de W-HIP-02 compuesto SOLO con el `cuota_ref` del detalle nuevo pasa por
#         todas sus guardas: pago efectivo con el desglose de la cuota y la prevision REALIZADA; pago doble
#         (CUOTA_NO_PENDIENTE), D14 (CUOTA_ANTERIOR_PENDIENTE), ref desfasada por otro pago (VERSION_DESFASADA),
#         legacy (SALDO_PRINCIPAL_INDETERMINADO) y fecha futura con el boton disponible (gana el escritor), cada
#         rechazo sin escrituras (huella de contenido) y con el detalle intacto.
#     Los mutantes vigentes de W-HIP-02 (M-H-01..04, 13, 14, 15, 42, 43b de scripts/dev/mutantes_f06_01h.py) se
#     reejecutan SIN duplicarlos sobre el arbol de C1 con scripts/mutantes/f06_uxf_c1_saud1.py (importados).
#   - T-C1-40g «S10 permanece intacta» (oraculo de no cambio):
#     (a) estatico: guarda_financiacion.py y los cuatro writers S10 (gasto-pagado, gasto-compartido,
#         ingreso-cobrado, transferencia/prevision) y los tests y el arnes de S10 (test_285, 287, 293, 295, 297,
#         mutantes_f04_r_hip.py) son los de 48519c5;
#     (b) dinamico: sobre la prevision de una cuota REAL cuyo detalle ofrece `pagar_cuota` DISPONIBLE, registrar
#         u omitir desde la prevision por cada ruta S10 (GP, GC, IC, TR, con y sin marcar) sigue rechazando con
#         409 PREVISION_DE_CUOTA, sin escrituras y sin cambiar el detalle.
#     Los mutantes MF05-S10-GP/GC/IC/TR y MF05-S7c de scripts/dev/mutantes_f04_r_hip.py se reejecutan (importados)
#     contra estos tests. MF05-L-prevision ya no aplica sobre C1 (lecturas.py reescrito): se reancla como M-SA1-L.
#   Las causas `[40f-...]` / `[40g-...]` de los asserts son las que declara el arnes.
#   Solo prueba: no toca producto.
# Version: 0.1.0 (S-AUD-1 fase 1 · B7 · H-14; decision 13j-2, mandato COLA 1213 punto 3)
# Version: 0.1.1 (S-AUD-1 fase 1 · B7): causa [40g-S10-L] en las seis acciones genericas (discrimina M-SA1-L).
# Version: 0.2.0 (S-AUD-1 cierre por delta · B7 · decision de Moises sobre STOP-B7-F3-02, «congelar solo lo de
#   pago.py»): CAMBIO DE ORACULO POR DECISION (N1) en T-C1-40f (a): scripts/dev/mutantes_f06_01h.py sale del congelado
#   por blob; en su lugar `test_t_c1_40f_mutantes_de_pago_del_arnes_sin_cambio_desde_48519c5` compara, frente a
#   48519c5, SOLO los mutantes del arnes que mutan hipotecas/pago.py (M-H-01..04, 13, 14, 15, 42, 43b: id,
#   descripcion, sustituciones, discriminantes, equivalencia y repeticiones). Los mutantes de cliente (M-HC-03, cuyo
#   texto cambio por 14a-2) quedan fuera. Lee el arnes del arbol de trabajo para que un mutante del arnes lo
#   discrimine (grupo `f3_t388` de scripts/mutantes/f06_uxf_c1_saud1.py). Version anterior y evidencia roja en
#   evidencia_saud1/B7/f3/ (fuera del repo); correspondencia en INFORME_B7_F3_adenda1.md.
# Version: 0.3.0 (S-AUD-1 cierre · adenda 1 · STOP-ADENDA1-01, decision 14c-1 de Moises, F06-00_Decisiones_Moises_
#   2026-12-14c_STOP_ADENDA1_01.md 822a2d40…c846; N1): CAMBIO DE ORACULO POR DECISION en T-C1-40g (a). El fichero
#   backend/app/api/ejecucion_reparto.py se congela en su blob 0.8.0 a38d5523a107758c353835bbe9c5e1cbee138374 (el
#   cambio N1 de B2 2aadf05 / 46082d9, decision S-F4-B2-01 «Ordenar en el servidor»), y ya NO frente a 48519c5
#   (14c-1.1). El resto de S10 sigue congelado frente a 48519c5 sin cambios (14c-1.2). Para que cualquier cambio de
#   ese fichero ponga T-C1-40g en rojo (14c-1.3 y mutante obligatorio 14c-1.5) se compara el blob en HEAD Y el del
#   arbol de trabajo (git hash-object), como ya hace T-C1-40f con el arnes 01h. En una rama sin B2 esta prueba queda
#   ROJA por diseño (14c). Version anterior en evidencia_saud1/B7/f6/oraculo_previo/ (fuera del repo).
# Version: 0.4.0 (F06 1217u B4-S5 [F06-27]; decision 17u; N1, WM 13.3): CAMBIO DE ORACULO por decision. El pin de
#   [40g-estatico-reparto] pasa del blob a38d5523... (0.8.0 de B2, main 202f333) al 6ca43589... (0.9.0 de B4: op 8 fianza,
#   guarda M3 y no_compensables sobre a38d5523..., + union de historias). Sin otro cambio. Pin y nombre BLOB_REPARTO_B2 se mantienen.
# ============================================================
from __future__ import annotations

import importlib.util
import pathlib
import subprocess
import sys
import uuid
from decimal import Decimal

import pytest

import f05_06_m3_helpers as m3
import f05_06_m5_helpers as m
import vs01_api_helpers as h
from test_289_f06_01h_alta_en_compra import huella
from test_311_f06_t4_dc710_bloque_cuota import LabSwipe
from test_380_f06_uxf_c1_detalle_cuota import BASE, DISPONIBLE, GENERICAS, NO_ADMITE, TERMINAL, _det

PC = "PREVISION_DE_CUOTA"


@pytest.fixture()
def lab():
    return LabSwipe()


def _blob(rev: str, ruta: str) -> str:
    return subprocess.run(["git", "rev-parse", f"{rev}:{ruta}"], capture_output=True, text=True,
                          check=True).stdout.strip()


def _sin_cambio(rutas: tuple[str, ...]) -> list[str]:
    """Rutas cuyo blob en HEAD difiere del de BASE (48519c5). Compara COMMITS, no el arbol de trabajo."""
    return [r for r in rutas if _blob("HEAD", r) != _blob(BASE, r)]


def _huellas(lab) -> tuple:
    return huella(), m.huella(lab.owner)


def _rechazo(r, status: int, codigo: str, etiqueta: str) -> None:
    assert r.status_code == status and r.json().get("codigo") == codigo, f"[{etiqueta}] {r.status_code} {r.text}"


def _cuerpo_ref(lab, ref: dict, *, fecha: str | None = None, intencion=None) -> dict:
    """Cuerpo de W-HIP-02 con la identidad, la version y el vencimiento acreditados por `cuota_ref` del detalle."""
    return lab.cuerpo(intencion=intencion, cuenta=lab.cc, fecha=fecha or ref["vencimiento_cuota"],
                      version=ref["financiacion_row_version"])


def _pagar_ref(lab, ref: dict, cuerpo: dict):
    return lab.cli.post(f"/v1/hipotecas/{ref['financiacion_id']}/cuotas/{ref['numero_cuota']}/pago", json=cuerpo,
                        headers=h.AUTH)


# ================================================================== T-C1-40f (a) estatico
W_HIP_02 = ("backend/app/hipotecas/pago.py", "backend/app/hipotecas/rutas.py", "backend/app/hipotecas/vinculo.py",
            "tests/api/test_293_f06_01h_pago_cuota.py", "tests/api/test_295_f06_01h_concurrencia_serial.py")
RAIZ = pathlib.Path(__file__).resolve().parents[2]
ARNES_01H = "scripts/dev/mutantes_f06_01h.py"
PAGO_01H = "backend/app/hipotecas/pago.py"
#: Los mutantes vigentes de W-HIP-02 (los que importa scripts/mutantes/f06_uxf_c1_saud1.py, grupo 40f_vig).
IDS_PAGO = ["M-H-01", "M-H-02", "M-H-03", "M-H-04", "M-H-13", "M-H-14", "M-H-15", "M-H-42", "M-H-43b"]


def test_t_c1_40f_escritor_y_sus_tests_sin_cambio_desde_48519c5():
    assert _sin_cambio(W_HIP_02) == [], "[40f-estatico] W-HIP-02 o sus tests cambiaron respecto a 48519c5"


def _mutantes_de_pago(texto: str, carpeta: pathlib.Path, nombre: str) -> list[tuple[str, str]]:
    """Carga una version del arnes 01h (sin ejecutar su main) y devuelve, en orden, (id, repr) de sus mutantes de pago.py."""
    f = carpeta / f"{nombre}.py"
    f.write_text(texto, encoding="utf-8")
    dev = str(RAIZ / "scripts" / "dev")
    if dev not in sys.path:
        sys.path.insert(0, dev)
    spec = importlib.util.spec_from_file_location(nombre, f)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return [(mu[0], repr(tuple(mu))) for mu in mod.MUTANTES + mod.MUTANTES_CLIENTE if any(c[0] == PAGO_01H for c in mu[2])]


def test_t_c1_40f_mutantes_de_pago_del_arnes_sin_cambio_desde_48519c5(tmp_path):
    base = subprocess.run(["git", "show", f"{BASE}:{ARNES_01H}"], cwd=RAIZ, capture_output=True, check=True
                          ).stdout.decode("utf-8")
    actual = (RAIZ / ARNES_01H).read_bytes().decode("utf-8")
    vb = _mutantes_de_pago(base, tmp_path, "arnes_01h_base")
    va = _mutantes_de_pago(actual, tmp_path, "arnes_01h_actual")
    assert [i for i, _r in vb] == IDS_PAGO, f"[40f-estatico-pago] la base no tiene los mutantes de pago esperados: {vb}"
    assert va == vb, "[40f-estatico-pago] los mutantes de pago.py del arnes 01h cambiaron respecto a 48519c5"


# ================================================================== T-C1-40f (b) dinamico
def test_t_c1_40f_pago_desde_cuota_ref_efectivo_y_completo(lab):
    d = _det(lab, 1)
    assert d["acciones"]["pagar_cuota"] == DISPONIBLE
    ref = d["cuota_ref"]
    cuerpo = _cuerpo_ref(lab, ref)
    r = _pagar_ref(lab, ref, cuerpo)
    assert r.status_code == 200, f"[40f-pago] {r.text}"
    hid = uuid.UUID(cuerpo["intencion_id"])
    capital, interes, total = lab.sql(
        "SELECT capital_previsto, interes_previsto, importe_total_previsto FROM gapto.financiacion_cuotas "
        "WHERE financiacion_entidad_id = %s AND numero_cuota = 1", (lab.f,))[0]
    efectos = dict(lab.sql("SELECT tipo_efecto, importe_delta FROM gapto.hecho_efectos WHERE hecho_id = %s", (hid,)))
    assert efectos == {"DEUDA": -capital, "GASTO": interes}, f"[40f-desglose] {efectos} != capital {capital} interes {interes}"
    conc = lab.sql("SELECT m.importe, c.importe_asignado FROM gapto.hecho_movimientos_tesoreria c "
                   "JOIN gapto.movimientos_tesoreria m ON m.id = c.movimiento_tesoreria_id WHERE c.hecho_id = %s", (hid,))
    assert conc == [(-total, -total)], f"[40f-conciliacion] {conc} != {-total}"
    assert m.estado(lab.owner, lab.cuotas()[1]) == "REALIZADA", "[40f-realizada] la prevision no quedo REALIZADA"
    despues = _det(lab, 1)
    assert despues["acciones"]["pagar_cuota"] == TERMINAL, f"[40f-realizada] {despues['acciones']['pagar_cuota']}"
    assert [v["hecho_id"] for v in despues["vinculos"]] == [str(hid)]
    assert _det(lab, 2)["acciones"]["pagar_cuota"] == DISPONIBLE
    assert Decimal(capital) + Decimal(interes) == Decimal(total)


def test_t_c1_40f_pago_doble_desde_el_detalle_cuota_no_pendiente(lab):
    ref = _det(lab, 1)["cuota_ref"]
    assert _pagar_ref(lab, ref, _cuerpo_ref(lab, ref)).status_code == 200
    d = _det(lab, 1)                               # relectura: el detalle ya no ofrece el pago
    assert d["acciones"]["pagar_cuota"] == TERMINAL
    antes = _huellas(lab)
    _rechazo(_pagar_ref(lab, d["cuota_ref"], _cuerpo_ref(lab, d["cuota_ref"])), 409, "CUOTA_NO_PENDIENTE",
             "40f-CUOTA_NO_PENDIENTE")
    assert _huellas(lab) == antes, "[40f-CUOTA_NO_PENDIENTE] el rechazo escribio"
    assert _det(lab, 1) == d


def test_t_c1_40f_d14_la_ref_de_una_cuota_posterior_no_salta_el_orden(lab):
    d = _det(lab, 2)
    assert d["acciones"]["pagar_cuota"]["codigo"] == "CUOTA_ANTERIOR_PENDIENTE"
    antes = _huellas(lab)
    _rechazo(_pagar_ref(lab, d["cuota_ref"], _cuerpo_ref(lab, d["cuota_ref"])), 409, "CUOTA_ANTERIOR_PENDIENTE",
             "40f-CUOTA_ANTERIOR_PENDIENTE")
    assert _huellas(lab) == antes, "[40f-CUOTA_ANTERIOR_PENDIENTE] el rechazo escribio"
    assert _det(lab, 2) == d


def test_t_c1_40f_ref_desfasada_por_otro_pago_version_desfasada(lab):
    """La ref de la cuota 2 se lee ANTES de pagar la 1 (version v); el pago de la 1 sube la version de la
    financiacion; la ref vieja de la 2 ya no paga: VERSION_DESFASADA, aunque D14 ya no lo impediria."""
    vieja = _det(lab, 2)["cuota_ref"]
    ref1 = _det(lab, 1)["cuota_ref"]
    assert _pagar_ref(lab, ref1, _cuerpo_ref(lab, ref1)).status_code == 200
    nueva = _det(lab, 2)
    assert nueva["acciones"]["pagar_cuota"] == DISPONIBLE
    assert nueva["cuota_ref"]["financiacion_row_version"] != vieja["financiacion_row_version"]
    antes = _huellas(lab)
    _rechazo(_pagar_ref(lab, vieja, _cuerpo_ref(lab, vieja)), 409, "VERSION_DESFASADA", "40f-VERSION_DESFASADA")
    assert _huellas(lab) == antes, "[40f-VERSION_DESFASADA] el rechazo escribio"
    # con la ref releida, el pago de la 2 prospera (la guarda no bloquea de mas)
    assert _pagar_ref(lab, nueva["cuota_ref"], _cuerpo_ref(lab, nueva["cuota_ref"])).status_code == 200


def test_t_c1_40f_legacy_el_detalle_y_el_escritor_rechazan(lab):
    lab.owner_sql("UPDATE gapto.financiaciones SET saldo_principal_apertura = NULL, fecha_inicio_seguimiento = NULL "
                  "WHERE entidad_id = %s", (lab.f,))
    d = _det(lab, 1)
    assert d["acciones"]["pagar_cuota"] == NO_ADMITE
    antes = _huellas(lab)
    _rechazo(_pagar_ref(lab, d["cuota_ref"], _cuerpo_ref(lab, d["cuota_ref"])), 409, "SALDO_PRINCIPAL_INDETERMINADO",
             "40f-SALDO_PRINCIPAL_INDETERMINADO")
    assert _huellas(lab) == antes, "[40f-SALDO_PRINCIPAL_INDETERMINADO] el rechazo escribio"


def test_t_c1_40f_boton_disponible_y_gana_el_escritor_fecha_futura(lab):
    d = _det(lab, 1)
    assert d["acciones"]["pagar_cuota"] == DISPONIBLE
    antes = _huellas(lab)
    _rechazo(_pagar_ref(lab, d["cuota_ref"], _cuerpo_ref(lab, d["cuota_ref"], fecha="2026-10-11")), 422,
             "FECHA_PAGO_INCOHERENTE", "40f-FECHA_PAGO_INCOHERENTE")
    assert _huellas(lab) == antes, "[40f-FECHA_PAGO_INCOHERENTE] el rechazo escribio"
    assert _det(lab, 1) == d


# ================================================================== T-C1-40g (a) estatico
S10 = ("backend/app/api/guarda_financiacion.py", "backend/app/api/ejecucion_gasto_pagado.py",
       "backend/app/api/ejecucion_reparto.py", "backend/app/api/ejecucion_registro.py",
       "backend/app/api/ejecucion_prevision.py",
       "tests/api/test_285_f04_r_hip_frontera_f05.py", "tests/api/test_287_f04_r_hip_concurrencia_serial.py",
       "tests/api/test_293_f06_01h_pago_cuota.py", "tests/api/test_295_f06_01h_concurrencia_serial.py",
       "tests/api/test_297_f06_01h_f05_q3_listas.py", "scripts/dev/mutantes_f04_r_hip.py")


#: 14c-1 (STOP-ADENDA1-01; S-F4-B2-01): ejecucion_reparto.py se congela en su blob 0.8.0 de B2 (2aadf05 / 46082d9).
REPARTO = "backend/app/api/ejecucion_reparto.py"
BLOB_REPARTO_B2 = "6ca435892fb4b03754b77862ff754db207802443"


def _blob_arbol(ruta: str) -> str:
    return subprocess.run(["git", "hash-object", ruta], cwd=RAIZ, capture_output=True, text=True,
                          check=True).stdout.strip()


def test_t_c1_40g_s10_guardas_tests_y_arnes_sin_cambio_desde_48519c5():
    assert REPARTO in S10
    assert _sin_cambio(tuple(r for r in S10 if r != REPARTO)) == [], (
        "[40g-estatico] una superficie, test o arnes de S10 cambio respecto a 48519c5")
    assert _blob("HEAD", REPARTO) == BLOB_REPARTO_B2, "[40g-estatico-reparto] HEAD no tiene el blob 0.8.0 de B2 (14c-1)"
    assert _blob_arbol(REPARTO) == BLOB_REPARTO_B2, (
        "[40g-estatico-reparto] el arbol de trabajo cambia ejecucion_reparto.py respecto al blob 0.8.0 (14c-1)")


# ================================================================== T-C1-40g (b) dinamico
def _s10(lab, ruta: str, pid, marcar: bool, destino):
    if ruta == "GP":
        return m.gasto_desde(lab.cli, lab.owner, lab.cc, pid, "500.00", marcar)
    if ruta == "GC":
        c = m3.cuerpo("500.00", pagado_por=m3.con_cuenta(lab.cc), reparto=m3.SOLO_MIO)
        c["prevision"] = m.bloque(lab.owner, pid, marcar)
        return c, lab.cli.post(m.COMPARTIDO, json=c, headers=h.AUTH)
    if ruta == "IC":
        return m.ingreso_desde(lab.cli, lab.owner, lab.cc, pid, "500.00", marcar)
    if ruta == "TR":
        return m.transferencia_desde(lab.cli, lab.owner, lab.cc, destino, pid, "500.00", marcar)
    return m.omitir(lab.cli, lab.owner, pid, motivo="No hubo")


@pytest.mark.parametrize("ruta, marcar", [("GP", True), ("GP", False), ("GC", True), ("GC", False), ("IC", True),
                                          ("IC", False), ("TR", True), ("TR", False), ("OMITIR", None)],
                         ids=["GP-T", "GP-F", "GC-T", "GC-F", "IC-T", "IC-F", "TR-T", "TR-F", "OMITIR"])
def test_t_c1_40g_s10_rechaza_con_el_boton_disponible(lab, ruta, marcar):
    pid = lab.cuotas()[1]
    d = _det(lab, 1)
    assert d["acciones"]["pagar_cuota"] == DISPONIBLE                     # la superficie nueva de C1 esta viva
    for k in GENERICAS:
        assert d["acciones"][k]["disponible"] is False and d["acciones"][k]["codigo"] == PC, f"[40g-S10-L] {k}"
    destino = h.crear_cuenta(lab.owner, [(lab.actor, 100)], tipo="AHORRO") if ruta == "TR" else None  # antes de la huella
    antes = _huellas(lab)
    c, r = _s10(lab, ruta, pid, marcar, destino)
    _rechazo(r, 409, PC, f"40g-S10-{ruta}")
    assert _huellas(lab) == antes, f"[40g-S10-{ruta}] el rechazo escribio"
    assert m.uno(lab.owner, "SELECT count(*) FROM gapto.hechos_financieros WHERE id = %s",
                 (c["intencion_id"],))[0] == 0, f"[40g-S10-{ruta}] hecho creado"
    assert m.estado(lab.owner, pid) == "ABIERTA"
    assert _det(lab, 1) == d, f"[40g-S10-{ruta}] el detalle cambio"
