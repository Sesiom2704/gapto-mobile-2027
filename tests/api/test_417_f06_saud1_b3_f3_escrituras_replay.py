# ============================================================
# GAPTO MOBILE 2027
# Fichero: test_417_f06_saud1_b3_f3_escrituras_replay.py
# Ruta: tests/api/test_417_f06_saud1_b3_f3_escrituras_replay.py
# Descripcion: S-AUD-1 · cierre por delta · adenda 1 (decision 14b-4) · hueco B3-CTR-02. Contrato tanda A v0.2.2 C-04
#   (servidor) para las escrituras W-E11 y W-E13: UNA UnidadDeTrabajo por comando, identidad por intencion
#   (request_id = intencion_id), replay idempotente y `row_version`. Hasta ahora: replay de W-E11 en
#   test_374::test_w_e11_unicode_* y la misma identidad logica del reintento en test_396/414; faltaba el replay
#   IDENTICO de W-E13 y su mutante.
#   - Replay identico de W-E13: misma respuesta (actualizadas, no_cambiadas, aviso), `idempotente = true`, sin segunda
#     escritura: ni row_version de la financiacion ni de las previsiones se mueven y la auditoria de la intencion no
#     gana filas (una sola raiz en entidades). La primera ejecucion sube en 1 la row_version de la financiacion y la de cada prevision cambiada.
#   - La misma intencion con otro contenido -> 409 IDENTIDAD_REUTILIZADA_CON_OTRA_INTENCION, sin cambios.
#   - Intencion nueva con row_version desfasada -> 409 VERSION_DESFASADA, sin cambios.
#   - Una UdT por comando y su request_id es la intencion (espia de UnidadDeTrabajo.ejecutar), en W-E11 y W-E13.
#   Por HTTP como gapto_runtime con RLS, laboratorio LabPago (hipoteca de 360 cuotas, cuota 1 el 2026-04-20; reloj
#   fijo 2026-10-10). Datos sinteticos.
# Version: 0.1.0 (F06 S-AUD-1 cierre · adenda 1 · 14b-4 · B3-CTR-02)
# ============================================================
from __future__ import annotations

import uuid

import pytest

import vs01_api_helpers as h
from test_293_f06_01h_pago_cuota import LabPago
from test_374_f06_06_pat_vistas import _cuentas_cuotas, _version


@pytest.fixture()
def lab():
    return LabPago()


def _post(lab, cuerpo: dict):
    return lab.cli.post(f"/v1/financiaciones/{lab.f}/cuenta-cargo", json=cuerpo, headers=h.AUTH)


def _versiones_previsiones(lab, desde: int) -> dict[int, int]:
    return dict(lab.sql("SELECT q.numero_cuota, p.row_version FROM gapto.financiacion_cuotas q JOIN gapto.previsiones p "
                        "ON p.id = q.prevision_id WHERE q.financiacion_entidad_id = %s AND q.numero_cuota >= %s",
                        (lab.f, desde)))


def _auditoria(lab, intencion: str) -> list[tuple]:
    return lab.sql("SELECT tabla, registro_id FROM gapto.auditoria WHERE request_id = %s ORDER BY created_at, id",
                   (intencion,))


def _nueva(lab):
    return h.crear_cuenta(lab.owner, [(lab.actor, 100)], capacidades=("PAGAR_GASTO",))


def test_we13_replay_identico_idempotente_sin_segunda_escritura(lab):
    """Cuotas 300..360 (61) a la cuenta nueva. Primera: row_version v -> v+1 y cada prevision +1. Replay con el MISMO
    cuerpo (row_version v): 200, idempotente, mismo resultado y ninguna fila se vuelve a escribir."""
    nueva, v = _nueva(lab), _version(lab)
    prev0 = _versiones_previsiones(lab, 300)
    cuerpo = {"intencion_id": str(uuid.uuid4()), "row_version": v, "desde_cuota": 300, "cuenta_id": str(nueva)}
    r1 = _post(lab, cuerpo)
    assert r1.status_code == 200, r1.text
    j1 = r1.json()
    assert j1["idempotente"] is False and j1["row_version"] == v + 1
    assert j1["actualizadas"] == list(range(300, 361)) and j1["no_cambiadas"] == []
    prev1 = _versiones_previsiones(lab, 300)
    assert prev1 == {n: prev0[n] + 1 for n in prev0}
    audit1 = _auditoria(lab, cuerpo["intencion_id"])
    assert audit1.count(("entidades", lab.f)) == 1
    r2 = _post(lab, cuerpo)
    assert r2.status_code == 200, r2.text
    j2 = r2.json()
    assert j2["idempotente"] is True and j2["row_version"] == v + 1
    assert {k: j2[k] for k in ("actualizadas", "no_cambiadas", "aviso_reparto_distinto", "cuenta_id", "desde_cuota")} \
        == {k: j1[k] for k in ("actualizadas", "no_cambiadas", "aviso_reparto_distinto", "cuenta_id", "desde_cuota")}
    assert _version(lab) == v + 1 and _versiones_previsiones(lab, 300) == prev1
    assert _auditoria(lab, cuerpo["intencion_id"]) == audit1


def test_we13_misma_intencion_con_otro_contenido_rechazada(lab):
    nueva = _nueva(lab)
    intencion = str(uuid.uuid4())
    r1 = _post(lab, {"intencion_id": intencion, "row_version": _version(lab), "desde_cuota": 300,
                     "cuenta_id": str(nueva)})
    assert r1.status_code == 200, r1.text
    antes, v = _cuentas_cuotas(lab), _version(lab)
    r2 = _post(lab, {"intencion_id": intencion, "row_version": v, "desde_cuota": 200, "cuenta_id": str(nueva)})
    assert (r2.status_code, r2.json()["codigo"]) == (409, "IDENTIDAD_REUTILIZADA_CON_OTRA_INTENCION"), r2.text
    assert _cuentas_cuotas(lab) == antes and _version(lab) == v


def test_we13_row_version_desfasada_rechazada_sin_cambios(lab):
    nueva = _nueva(lab)
    v = _version(lab)
    assert _post(lab, {"intencion_id": str(uuid.uuid4()), "row_version": v, "desde_cuota": 300,
                       "cuenta_id": str(nueva)}).status_code == 200
    otra = _nueva(lab)
    antes = _cuentas_cuotas(lab)
    r = _post(lab, {"intencion_id": str(uuid.uuid4()), "row_version": v, "desde_cuota": 300, "cuenta_id": str(otra)})
    assert (r.status_code, r.json()["codigo"]) == (409, "VERSION_DESFASADA"), r.text
    assert _cuentas_cuotas(lab) == antes and _version(lab) == v + 1


def test_una_udt_por_comando_con_la_intencion_como_request_id(lab, monkeypatch):
    from app.core import unidad_trabajo as ut
    vistas: list[tuple[str, uuid.UUID]] = []
    original = ut.UnidadDeTrabajo.ejecutar

    def espia(self, contexto, operacion, **kw):
        if kw.get("nombre", "").startswith("F06-06 W-E"):
            vistas.append((kw["nombre"], contexto.request_id))
        return original(self, contexto, operacion, **kw)

    monkeypatch.setattr(ut.UnidadDeTrabajo, "ejecutar", espia)
    i13 = uuid.uuid4()
    r = _post(lab, {"intencion_id": str(i13), "row_version": _version(lab), "desde_cuota": 300,
                    "cuenta_id": str(_nueva(lab))})
    assert r.status_code == 200, r.text
    assert vistas == [("F06-06 W-E13", i13)]
    vistas.clear()
    i11 = uuid.uuid4()
    r = lab.cli.post(f"/v1/financiaciones/{lab.f}/banco-nombre", headers=h.AUTH,
                     json={"intencion_id": str(i11), "row_version": _version(lab), "nombre": "Hipoteca 417"})
    assert r.status_code == 200, r.text
    assert vistas == [("F06-06 W-E11", i11)]
