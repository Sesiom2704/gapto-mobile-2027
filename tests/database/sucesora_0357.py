# ============================================================
# GAPTO MOBILE 2027
# Fichero: sucesora_0357.py
# Ruta: tests/database/sucesora_0357.py
# Descripcion: L-06-A1 (F06 0912L A1, mandato 7c343d8b…): deteccion del head fisico LOCAL 0357 y su huella D-111
#   medida, para que los inventarios de heads anteriores (patron SUCESORA de 0286..0356) exijan el valor EXACTO de
#   0357 cuando la base la tiene y el de 0356 cuando no. La 0357 NO se declara en run_clean_room (decision 10e: solo en
#   local). No es un test (sin prefijo test_).
# Version: 0.1.0 (F06 0912L A1)
# ============================================================
from __future__ import annotations

#: MEDIDA en el replay local 0001..0356 + 0357 (cluster desechable 5461, PostgreSQL 17.5 UTC, base a1_t1, 2026-12-10),
#: no declarada a mano. Frente a 0356 cambian h1-h7 y los recuentos; h8 (vistas) no.
HUELLA_D111_0357_LOCAL = {
    "h1_columnas": "bdf284af6f5931720ecbe97bd6d39016",
    "h2_constraints": "e766df1d302aa528dc7f7360945e9d1a",
    "h3_indices": "ea5b2393cbc389ed0cf17c619d038811",
    "h4_policies": "d04f1af37a62b4ae05201b8249b76e74",
    "h5_triggers": "f7bb7df79b25bfe3e0a2e19a8ed96016",
    "h6_funciones": "62b250b56a32ea3ee0a7a2c6e4448ed7",
    "h7_grants": "c3bb0344eeb3feadfe7ab7d68d5b1e2e",
    "h8_vistas": "bc29f409364899f99402b8ed06f77149",
    "recuentos": "818/685/298/84/70/36/1047/3",
}

#: Tablas nuevas de 0357 (tenant, RLS+FORCE, SELECT/INSERT de runtime y SELECT de backup).
TABLAS_0357 = frozenset({"renta_revisiones", "contrato_topes_renta"})


def head_0357(db) -> bool:
    """Head fisico 0357 presente: la tabla renta_revisiones existe."""
    return db.execute("SELECT to_regclass('gapto.renta_revisiones') IS NOT NULL").fetchone()[0]


#: Vuelta al head 0356 DENTRO de una transaccion que termina en ROLLBACK (patron L-06-T4 de 0356): para que el bloque
#: literal de una migration anterior, o su aplicacion simulada, vea su head. Fuente unica (test_052 la usa tambien).
REVERTIR_A_0356 = """
SET LOCAL ROLE gapto_owner;
DROP TABLE gapto.renta_revisiones;
DROP TABLE gapto.contrato_topes_renta;
DROP FUNCTION gapto.fn_contrato_topes_renta_solo_cierre();
DROP INDEX gapto.ux_contratos__regla_renta;
ALTER TABLE gapto.contrato_revision_renta_versiones DROP CONSTRAINT ck_contrato_revision_renta_versiones__porcentaje_fijo_positivo;
RESET ROLE;
"""


def retirar_0357(db) -> None:
    """Si la base tiene la 0357, la retira en la transaccion en curso (que el llamador revierte)."""
    if head_0357(db):
        db.execute(REVERTIR_A_0356)
