# ============================================================
# GAPTO MOBILE 2027
# Fichero: f06_t5_op8_helpers.py
# Ruta: tests/api/f06_t5_op8_helpers.py
# Descripcion: Helpers de las pruebas de la op 8 minima (fianza real R/D/V/K + GET y contencion; CONTRATO_E5_OP8_MIN
#   v0.2.3 y CONTRATO_E5_OP8_CONTENCION v0.1.3). Fixture del oraculo (§5.2): cuenta C computable y 100 % self,
#   propiedad 100 % self, acreedor T (PERSONA) y organismo O (ORGANISMO, sin actor previo); contrato FORMALIZADO
#   creado por la ruta real (procedencia NUEVO). Reloj fijo en 2026-11-20. Se ejecutan por HTTP como gapto_runtime
#   con RLS (adaptador real) sobre una base DESECHABLE (GAPTO_TEST_DATABASE_URL).
# Version: 0.1.0 (F06 T5 E5 op 8 minima, parte B, B4)
# ============================================================

from __future__ import annotations

import uuid
from dataclasses import dataclass

import f06_02_03_helpers as c
import vs01_api_helpers as h

RELOJ = "2026-11-20T12:00:00"
HOY = "2026-11-20"
NS_FIANZA = uuid.UUID("02ad56de-0555-5ae6-99c8-1f6985e1d8a9")
TABLAS_AGREGADO = ("hechos_financieros", "hecho_efectos", "hecho_entidades", "hecho_relaciones",
                   "derechos_obligaciones_financieras", "entidades", "movimientos_tesoreria",
                   "hecho_movimientos_tesoreria", "hecho_aportaciones_pago", "auditoria", "actores_financieros",
                   "hecho_atribuciones", "previsiones")
huella = c.huella


@dataclass
class Escena:
    owner: uuid.UUID
    actor: uuid.UUID
    cli: object
    cuenta: uuid.UUID
    propiedad: uuid.UUID
    contrato: dict
    acreedor: uuid.UUID
    organismo: uuid.UUID
    inquilino: uuid.UUID

    @property
    def cid(self) -> uuid.UUID:
        return uuid.UUID(self.contrato["id"])

    @property
    def r_id(self) -> uuid.UUID:
        return id_nominal(self.owner, self.cid, "R")

    @property
    def d_id(self) -> uuid.UUID:
        return id_nominal(self.owner, self.cid, "D")


def id_nominal(owner, contrato, rol: str) -> uuid.UUID:
    return uuid.uuid5(NS_FIANZA, f"{str(owner).lower()}|{str(contrato).lower()}|{rol}")


def escena(*, inicio: str = "2026-09-01", acreedor_naturaleza: str = "PERSONA", reloj: str = RELOJ) -> Escena:
    owner, actor, cli = c.entorno(reloj)
    cuenta = h.crear_cuenta(owner, [(actor, 100)], tipo="CORRIENTE")
    propiedad = c.propiedad(cli)
    inquilino = c.tercero(cli, "Inquilina Ana", "PERSONA")
    acreedor = inquilino if acreedor_naturaleza == "INQUILINO" else c.tercero(cli, "Acreedor Luis", acreedor_naturaleza)
    organismo = c.tercero(cli, "IVIMA Fianzas", "ORGANISMO")
    contrato = c.crear_firmado(cli, propiedad, inquilino, inicio=inicio)
    return Escena(owner, actor, cli, cuenta, propiedad, contrato, acreedor, organismo, inquilino)


def ruta(e: Escena, sufijo: str = "") -> str:
    return f"/v1/contratos/{e.cid}/fianza{sufijo}"


def ficha(e: Escena) -> dict:
    r = e.cli.get(ruta(e), headers=h.AUTH)
    assert r.status_code == 200, r.text
    return r.json()


def version_contrato(e: Escena) -> int:
    return c.leer(e.cli, e.cid)["row_version"]


def cuerpo_r(e: Escena, importe: str = "600.00", fecha: str = "2026-09-01", **kw) -> dict:
    b = {"intencion_id": str(uuid.uuid4()), "importe": importe, "fecha": fecha, "cuenta_id": str(e.cuenta),
         "acreedor_tercero_id": str(e.acreedor), "contrato_row_version": version_contrato(e)}
    b.update({k: (str(v) if isinstance(v, uuid.UUID) else v) for k, v in kw.items()})
    return b


def cuerpo_d(e: Escena, importe: str = "450.00", fecha: str = "2026-09-05", **kw) -> dict:
    b = {"intencion_id": str(uuid.uuid4()), "importe": importe, "fecha": fecha, "cuenta_id": str(e.cuenta),
         "organismo_tercero_id": str(e.organismo), "contrato_row_version": version_contrato(e)}
    b.update({k: (str(v) if isinstance(v, uuid.UUID) else v) for k, v in kw.items()})
    return b


def cuerpo_v(e: Escena, importe: str = "300.00", fecha: str = "2026-11-10", **kw) -> dict:
    f = ficha(e)
    version = (f.get("deposito") or {}).get("row_version") or 0
    b = {"intencion_id": str(uuid.uuid4()), "importe": importe, "fecha": fecha, "cuenta_id": str(e.cuenta),
         "deposito_row_version": version}
    b.update({k: (str(v) if isinstance(v, uuid.UUID) else v) for k, v in kw.items()})
    return b


def post(e: Escena, sufijo: str, cuerpo: dict):
    return e.cli.post(ruta(e, sufijo), json=cuerpo, headers=h.AUTH)


def r_ok(e: Escena, **kw) -> dict:
    r = post(e, "", cuerpo_r(e, **kw))
    assert r.status_code == 200, r.text
    return r.json()


def d_ok(e: Escena, **kw) -> dict:
    r = post(e, "/deposito", cuerpo_d(e, **kw))
    assert r.status_code == 200, r.text
    return r.json()


def v_ok(e: Escena, **kw) -> dict:
    r = post(e, "/recuperacion", cuerpo_v(e, **kw))
    assert r.status_code == 200, r.text
    return r.json()


def rechazo(r, status: int, codigo: str, motivo: str | None = None) -> dict:
    assert r.status_code == status, r.text
    cuerpo = r.json()
    assert cuerpo["codigo"] == codigo, r.text
    if motivo is not None:
        assert cuerpo.get("motivo") == motivo, r.text
    return cuerpo


def uno(e: Escena, sql: str, params: tuple = ()):
    return h.leer(e.owner, sql, params)[0][0]


def filas(e: Escena, sql: str, params: tuple = ()) -> list[tuple]:
    return h.leer(e.owner, sql, params)


def saldo_cuenta(e: Escena) -> str:
    return str(uno(e, "SELECT coalesce(sum(importe), 0) FROM gapto.movimientos_tesoreria WHERE cuenta_id = %s "
                      "AND estado = 'ACTIVO'", (e.cuenta,)))


def conteos(e: Escena) -> dict[str, int]:
    """Conteos exactos del owner por tabla del agregado (§5.2)."""
    q = {
        "hechos": "SELECT count(*) FROM gapto.hechos_financieros",
        "efectos": "SELECT count(*) FROM gapto.hecho_efectos",
        "ingreso": "SELECT count(*) FROM gapto.hecho_efectos WHERE tipo_efecto = 'INGRESO'",
        "gasto": "SELECT count(*) FROM gapto.hecho_efectos WHERE tipo_efecto = 'GASTO'",
        "posiciones": "SELECT count(*) FROM gapto.derechos_obligaciones_financieras",
        "movimientos": "SELECT count(*) FROM gapto.movimientos_tesoreria",
        "conciliaciones": "SELECT count(*) FROM gapto.hecho_movimientos_tesoreria",
        "aportaciones": "SELECT count(*) FROM gapto.hecho_aportaciones_pago",
        "causales": "SELECT count(*) FROM gapto.hecho_relaciones",
        "k": "SELECT count(*) FROM gapto.hecho_entidades v JOIN gapto.entidades x ON x.id = v.entidad_id "
             "WHERE v.tipo_relacion = 'AFECTA_A' AND x.tipo_entidad = 'CONTRATO'",
        "previsiones": "SELECT count(*) FROM gapto.previsiones",
        "transferencias": "SELECT count(*) FROM gapto.hechos_financieros h JOIN gapto.tipos_hecho t "
                          "ON t.id = h.tipo_hecho_id WHERE t.codigo = 'TRANSFERENCIA'",
        "sellos": "SELECT count(*) FROM gapto.auditoria WHERE datos_despues -> 'intencion' ->> 'operacion' "
                  "IN ('FIANZA_R', 'FIANZA_D', 'FIANZA_V')",
        "presupuestables": "SELECT count(*) FROM gapto.hechos_financieros WHERE presupuestable",
    }
    return {k: int(uno(e, s)) for k, s in q.items()}
