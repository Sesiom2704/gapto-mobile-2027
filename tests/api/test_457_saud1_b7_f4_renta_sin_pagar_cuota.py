# ============================================================
# GAPTO MOBILE 2027
# Fichero: test_457_saud1_b7_f4_renta_sin_pagar_cuota.py
# Ruta: tests/api/test_457_saud1_b7_f4_renta_sin_pagar_cuota.py
# Descripcion: F06 TU-F06 S-AUD-1 B7 f4 (decision 14b-4; hueco B7-C1v11-I.10, mandato C1 v1.1 punto 3 caso c).
#   «Renta con `pagar_cuota` deshabilitada»: se demuestra por el SERVIDOR que esa realidad no se produce, sin
#   fabricar ningun DTO. En UN mismo tenant con una hipoteca real (alta W-HIP) y una renta real (contrato + renta):
#   - I10-a: ninguna prevision de cuota sale del servidor marcada como renta (detalle y lista), y la renta sale
#     sin `pagar_cuota` ni `cuota_ref`: las dos clasificaciones son disjuntas sobre datos reales.
#   - I10-b: la causa estructural. Las previsiones de cuota son MANUALES (`regla_version_id` NULL) y la marca de
#     renta (L-REN-02, `marcar_rentas`) solo clasifica previsiones con regla; la renta SI tiene regla.
#   - I10-c: la prevision de renta no puede pasar a ser la de una cuota: la garantia fisica INV-0354-G1 rechaza
#     cambiar `prevision_id` de una cuota.
#   - I10-d: el unico writer de `financiacion_cuotas` del backend es el alta (hipotecas/alta.py), que enlaza cada
#     cuota con la prevision manual que acaba de crear (`crear_manual`).
# Version: 0.1.0 (F06 TU-F06 S-AUD-1 B7 f4; decision 14b-4, hueco B7-C1v11-I.10)
# ============================================================
from __future__ import annotations

import pathlib
import re

import psycopg
import pytest

import f05_05_helpers as x5
import f06_01_b2_helpers as c2
import test_340_f06_04a_m2_b1_alta_renta as b1
import test_341_f06_04a_m2_b2_gr as t341
import vs01_api_helpers as h
from test_311_f06_t4_dc710_bloque_cuota import INICIO, PENDIENTES, LabSwipe, _filas

RENTA = "PREVISION_DE_RENTA"
RAIZ = pathlib.Path(__file__).resolve().parents[2]


@pytest.fixture()
def mixto():
    """Hipoteca de 12 cuotas y renta real del MISMO owner; cliente con las rutas de renta (marca L-REN-02)."""
    lab = LabSwipe()
    cli = h.cliente(lab.owner, reloj=x5.reloj("2026-12-01T10:00:00"), rentas_04a=True)
    k, _ = t341.fuen2(cli)
    renta = t341.prevision_de(lab.owner, t341.regla_renta(lab.owner, k["id"]))
    assert renta is not None
    return lab, cli, renta


def _get(cli, ruta: str) -> dict:
    r = cli.get(ruta, headers=h.AUTH)
    assert r.status_code == 200, r.text
    return r.json()


def test_i10_a_cuota_y_renta_disjuntas_en_el_servidor(mixto):
    lab, cli, renta = mixto
    cuotas = lab.cuotas()
    assert len(cuotas) == 12 and renta not in cuotas.values()
    for numero, pid in cuotas.items():
        d = _get(cli, f"/v1/previsiones/{pid}")
        assert d.get("codigo") != RENTA and "contrato_id" not in d, (numero, d)
        assert "pagar_cuota" in d["acciones"] and "cuota_ref" in d, (numero, d)
        assert all(a["codigo"] != RENTA for a in d["acciones"].values()), (numero, d["acciones"])
    d = _get(cli, f"/v1/previsiones/{renta}")
    assert d["codigo"] == RENTA and "pagar_cuota" not in d["acciones"] and "cuota_ref" not in d
    ids_cuota = {str(p) for p in cuotas.values()}
    for ruta in (INICIO, PENDIENTES):
        de_cuota = [f for f in _filas(_get(cli, ruta)) if f["id"] in ids_cuota]
        assert de_cuota, ruta  # no vacuo: las cuotas vencidas estan en la lista
        assert all(f.get("codigo") != RENTA and "contrato_id" not in f for f in de_cuota), (ruta, de_cuota)


def test_i10_b_las_cuotas_son_manuales_y_la_renta_tiene_regla(mixto):
    lab, _, renta = mixto
    con_regla = lab.sql("SELECT count(*) FROM gapto.financiacion_cuotas q JOIN gapto.previsiones p "
                        "ON p.id = q.prevision_id WHERE q.financiacion_entidad_id = %s "
                        "AND p.regla_version_id IS NOT NULL", (lab.f,))[0][0]
    assert con_regla == 0
    assert lab.sql("SELECT regla_version_id IS NOT NULL FROM gapto.previsiones WHERE id = %s", (renta,))[0][0] is True


def test_i10_c_la_renta_no_puede_ser_la_prevision_de_una_cuota(mixto):
    lab, _, renta = mixto
    with pytest.raises(psycopg.Error, match="INV-0354-G1"):
        c2.como_owner(lab.owner, "UPDATE gapto.financiacion_cuotas SET prevision_id = %s "
                                 "WHERE financiacion_entidad_id = %s AND numero_cuota = 7", (renta, lab.f))
    assert renta not in lab.cuotas().values()


def test_i10_d_unico_writer_de_financiacion_cuotas_es_el_alta():
    patron = re.compile(r"INSERT\s+INTO\s+gapto\.financiacion_cuotas", re.I)
    writers = sorted(str(p.relative_to(RAIZ)).replace("\\", "/")
                     for p in (RAIZ / "backend" / "app").rglob("*.py") if patron.search(p.read_text("utf-8")))
    assert writers == ["backend/app/hipotecas/alta.py"]
    alta = (RAIZ / "backend" / "app" / "hipotecas" / "alta.py").read_text("utf-8")
    assert "previsiones.crear_manual(" in alta and "pl.prevision_id(q.numero)" in alta
