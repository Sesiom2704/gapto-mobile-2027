#!/usr/bin/env python3
# ============================================================
# GAPTO MOBILE 2027
# Fichero: f06_b1p2_clase_b.py
# Ruta: scripts/mutantes/f06_b1p2_clase_b.py
# Descripcion: F06-51 · B1-P2 · arnes B1 NUEVO de mutantes de la clase B (A1-14 (c) y (e), A1-15, A1-20 / MP-12, A1-25, A1-26)
#   sobre `backend/app/alquileres/revision.py` y sobre la 0357 (`13d48b54…` (corregida por FIX-0357; antes `64eb14bd…`), WITH CHECK D-099). Reutiliza SIN modificarlo el
#   motor de `f06_0912l_a1.py` (journal durable fuera del repo, restauracion verificada por SHA-256, control sin mutacion,
#   base loopback). Cada mutante es una sustitucion de texto EXACTO (una sola aparicion o INVALIDO).
# Requisitos: GAPTO_TEST_DATABASE_URL (postgresql://, loopback) con la cadena hasta 0357; --salida fuera del repositorio.
# Uso: python -X utf8 scripts/mutantes/f06_b1p2_clase_b.py --salida C:/DEV/evidencia_1217k/b1p2_<ts>/mutantes_b [--solo M-...]
# Version: 0.1.3 (FIX-0357 1221 [F06-56]: referencia al SHA de la 0357 corregida, 13d48b54...)
# Version: 0.1.2 (F06 1217r2 INTEG2): referencia renumerada a test_055 (antes test_052).
# Version: 0.1.1 (F06-51 B1-P2; referencias a test_054 tras T-P2-05)
# Version: 0.1.0 (F06-51 B1-P2; matriz de B1 A1-14/15/20/25/26; decision 17j-1)
# ============================================================
from __future__ import annotations

import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import f06_0912l_a1 as base  # noqa: E402

REV = "backend/app/alquileres/revision.py"
MIG = "migrations/0357_f06_04b_revision_renta.sql"
T = "tests/api/test_471_f06_b1p2_clase_b_revision.py::"
T373 = "tests/api/test_373_f06_04b_revision_renta.py::"
T052 = "tests/database/test_055_f06_04b_0357_revision_renta.py::"
T054 = "tests/database/test_054_f06_b1p2_mp07_atomicidad_0357.py::"
M = base.Mutante


def _linea(rel: str, prefijo: str) -> str:
    """Linea completa (con su salto) de `rel` que empieza por `prefijo`; exactamente una."""
    texto = (base.RAIZ / rel).read_bytes().decode("utf-8")
    lineas = [l for l in texto.splitlines(keepends=True) if l.startswith(prefijo)]
    assert len(lineas) == 1, (rel, prefijo, len(lineas))
    return lineas[0]


L_VERSION = _linea(MIG, "            AND (renta_revisiones.regla_version_id IS NULL OR EXISTS")
L_TOPE = _linea(MIG, "            AND (renta_revisiones.tope_id IS NULL OR EXISTS")
NL = "\r\n" if L_TOPE.endswith("\r\n") else "\n"

REGION_CIERRES = (
    "    periodos.tomar_advisory_cierres(sesion)\n\n    # 3. reglas FOR UPDATE por UUID ascendente y foto.\n"
    "    for m in sorted(miembros, key=lambda x: str(x.c[\"regla_renta_id\"])):\n"
    "        m.regla_id = m.c[\"regla_renta_id\"]\n        m.rv_regla = repo_alq.bloquear_regla_fu(sesion, m.regla_id)\n"
    "        if m.rv_regla is None:\n            return Rechazo(e.AGREGADO_NO_ENCONTRADO)\n"
    "        m.foto = repo_alq.foto_previsiones(sesion, m.regla_id)\n    hoy = hoy_owner(sesion, reloj)\n")
REGION_CIERRES_TARDE = REGION_CIERRES.replace("    periodos.tomar_advisory_cierres(sesion)\n\n", "\n").replace(
    "    hoy = hoy_owner(sesion, reloj)\n", "    periodos.tomar_advisory_cierres(sesion)\n    hoy = hoy_owner(sesion, reloj)\n")

CATALOGO = (
    M("M-B1P2-C-VERSION-INICIO", "(c) la version vigente puede empezar en la fecha efectiva (A1-14)", REV,
      "        if m.vigente[\"vigente_desde\"] >= efectiva:", "        if m.vigente[\"vigente_desde\"] > efectiva:",
      (T + "test_a1_14_c_la_version_vigente_no_puede_empezar_en_la_fecha_efectiva",)),
    M("M-B1P2-E-PREVISTA", "(e) sin la rama de fecha_fin_prevista (A1-14)", REV,
      "        if c[\"fecha_fin_prevista\"] is not None and c[\"fecha_fin_prevista\"] < efectiva:  # (e)\n"
      "            return Rechazo(e.REVISION_FUERA_DE_VIGENCIA)\n", "",
      (T + "test_a1_14_e_fin_previsto_anterior_a_la_fecha_efectiva_rechaza_y_no_deja_nada",)),
    M("M-B1P2-SIN-FECHA-CONTINUA", "agotada la busqueda se sigue con el ultimo mes (A1-15)", REV,
      "    else:\n        return Rechazo(e.REVISION_SIN_FECHA_ADMISIBLE)\n", "    else:\n        pass\n",
      (T + "test_a1_15_sin_fecha_admisible_individual_rechazo_tipado_y_nada_persistido",
       T + "test_a1_15_sin_fecha_admisible_en_el_grupo_ninguna_fila_de_ninguno_de_los_dos")),
    M("M-B1P2-BUSQUEDA-35", "plazo de busqueda de 35 meses (A1-15)", REV,
      "MESES_BUSQUEDA = 36 ", "MESES_BUSQUEDA = 35 ", (T + "test_a1_15_el_ultimo_mes_buscable_si_admite",)),
    M("M-B1P2-BUSQUEDA-37", "plazo de busqueda de 37 meses (A1-15)", REV,
      "MESES_BUSQUEDA = 36 ", "MESES_BUSQUEDA = 37 ", (T + "test_a1_15_treinta_y_seis_meses_cerrados_seguidos_agotan_la_busqueda",)),
    M("M-B1P2-LOCK-CONTRATOS-DESC", "contratos FOR UPDATE por UUID descendente (A1-20)", REV,
      "    for cid in sorted(ids, key=str):\n        if not repo_alq.bloquear_contrato_fu",
      "    for cid in sorted(ids, key=str, reverse=True):\n        if not repo_alq.bloquear_contrato_fu",
      (T + "test_a1_20_orden_declarado_contrato_cierres_regla_previsiones_con_uuid_ascendente",)),
    M("M-B1P2-LOCK-REGLAS-DESC", "reglas FOR UPDATE por UUID descendente (A1-20)", REV,
      "    for m in sorted(miembros, key=lambda x: str(x.c[\"regla_renta_id\"])):\n        m.regla_id",
      "    for m in sorted(miembros, key=lambda x: str(x.c[\"regla_renta_id\"]), reverse=True):\n        m.regla_id",
      (T + "test_a1_20_orden_declarado_contrato_cierres_regla_previsiones_con_uuid_ascendente",)),
    M("M-B1P2-LOCK-CIERRES-TARDE", "el advisory CIERRES se toma despues de la regla FOR UPDATE (A1-20, MP-12)", REV,
      REGION_CIERRES, REGION_CIERRES_TARDE,
      (T + "test_a1_20_orden_declarado_contrato_cierres_regla_previsiones_con_uuid_ascendente",
       T + "test_a1_20_mp12_observacion_fisica_la_revision_bloqueada_en_cierres_ya_tiene_el_contrato_y_no_la_regla")),
    M("M-B1P2-OA21-SIN-GUARDA", "sin la guarda O-A21 posterior a crear_version (A1-25)", REV,
      "        if creada is None or creada[\"regla_id\"] != m.regla_id or creada[\"regla_id\"] != m.c[\"regla_renta_id\"]:\n"
      "            raise RuntimeError(\"O-A21: la version creada no pertenece a la regla de renta del contrato\")\n", "",
      (T + "test_a1_25_la_version_creada_debe_pertenecer_a_la_regla_de_renta_del_contrato",)),
    M("M-B1P2-D099-VERSION", "WITH CHECK de renta_revisiones sin la version de regla del mismo owner (A1-26)", MIG,
      L_VERSION, "",
      (T052 + "test_0357_d099_version_y_tope_ajenos_rechazados_por_el_with_check",)),
    M("M-B1P2-D099-TOPE", "WITH CHECK de renta_revisiones sin el tope del mismo owner/contrato (A1-26)", MIG,
      L_TOPE, "            );" + NL,
      (T052 + "test_0357_d099_version_y_tope_ajenos_rechazados_por_el_with_check",)),
    # ---- MP-07 (atomicidad de la 0357): el SQL de la migration se muta en disco, como los demas mutantes de BD
    M("M-MP07-INDICE-CONCURRENTLY", "el ultimo indice se crea CONCURRENTLY (no puede vivir en la transaccion unica)", MIG,
      "CREATE INDEX ix_renta_revisiones__tope ON", "CREATE INDEX CONCURRENTLY ix_renta_revisiones__tope ON",
      (T054 + "test_mp07_la_colision_con_el_ultimo_objeto_revierte_toda_la_migration_y_la_aplicacion_posterior_es_limpia",
       T054 + "test_mp07_guarda_estatica_una_sola_transaccion_con_el_ultimo_objeto_dentro")),
    M("M-MP07-SEGUNDO-BEGIN", "la migration abre una segunda transaccion (un BEGIN; mas)", MIG,
      "COMMENT ON TABLE gapto.renta_revisiones IS", "BEGIN;\nCOMMENT ON TABLE gapto.renta_revisiones IS",
      (T054 + "test_mp07_guarda_estatica_una_sola_transaccion_con_el_ultimo_objeto_dentro",)),
)

if __name__ == "__main__":
    base.CATALOGO = CATALOGO
    base.JOURNAL = pathlib.Path("C:/DEV/evidencia_1217k/_journal_mutantes_b1p2_b.json")
    base.JOURNAL.parent.mkdir(parents=True, exist_ok=True)
    sys.exit(base.main())
