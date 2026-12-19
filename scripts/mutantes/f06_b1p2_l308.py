#!/usr/bin/env python3
# ============================================================
# GAPTO MOBILE 2027
# Fichero: f06_b1p2_l308.py
# Ruta: scripts/mutantes/f06_b1p2_l308.py
# Descripcion: F06-51 · B1-P2 · L3-08 (T-P2-01) · arnes de mutantes del consumidor agregado `tareas_de_revision_agregadas`
#   (tests/api/test_472). Reutiliza SIN modificarlo el motor de `f06_0912l_a1.py` (journal durable FUERA del repo, restauracion
#   verificada por SHA-256, preflight con control sin mutacion) y solo sustituye catalogo y journal. Cada mutante es una
#   sustitucion de texto EXACTO sobre `backend/app/alquileres/revision.py` (el texto viejo aparece UNA vez o es INVALIDO).
#   Mutantes equivalentes NO incluidos (RLS ya filtra el owner; `tareas_de_revision` ya devuelve [] sin regla de renta).
# Requisitos: GAPTO_TEST_DATABASE_URL (postgresql://, loopback) a una base desechable con la cadena hasta 0357; --salida fuera
#   del repositorio.
# Uso: python -X utf8 scripts/mutantes/f06_b1p2_l308.py --salida C:/DEV/evidencia_1219_l308/mutantes [--solo M-...]
# Version: 0.1.0 (F06 1219 L3-08; T-P2-01)
# ============================================================
from __future__ import annotations

import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import f06_0912l_a1 as base  # noqa: E402

REV = "backend/app/alquileres/revision.py"
T = "tests/api/test_472_f06_l308_consumidor_agregado.py::"
M = base.Mutante
CLAVE = "            clave = (t[\"aniversario\"], tuple(str(g) for g in grupo))\n"

CATALOGO = (
    M("M-L308-SIN-DEDUP", "la clave incluye el contrato consultado: no hay union (R-C53-11)", REV, CLAVE,
      "            clave = (t[\"aniversario\"], tuple(str(g) for g in grupo), str(cid))\n",
      (T + "test_l3_08_una_sola_tarea_del_grupo_consultando_desde_cualquiera_de_los_contratos",
       T + "test_l3_08_contraste_las_lecturas_por_contrato_suman_dos_y_el_agregado_una")),
    M("M-L308-CLAVE-SIN-GRUPO", "la clave omite el grupo: se unen contratos sin tope", REV, CLAVE,
      "            clave = (t[\"aniversario\"], ())\n",
      (T + "test_l3_08_contratos_sin_tope_no_se_unen_aunque_compartan_aniversario",)),
    M("M-L308-CLAVE-SIN-ANIVERSARIO", "la clave omite el aniversario: se unen grupos con aniversarios distintos", REV, CLAVE,
      "            clave = (dt.date(1970, 1, 1), tuple(str(g) for g in grupo))\n",
      (T + "test_l3_08_varios_aniversarios_abiertos_del_mismo_contrato_son_tareas_distintas",)),
    M("M-L308-PROCEDENCIA-ULTIMA", "consultada_desde solo conserva la ultima procedencia", REV,
      "            agregadas[clave][\"consultada_desde\"].append(cid)\n",
      "            agregadas[clave][\"consultada_desde\"] = [cid]\n",
      (T + "test_l3_08_una_sola_tarea_del_grupo_consultando_desde_cualquiera_de_los_contratos",)),
    M("M-L308-IDS-REPETIDOS", "no se deduplican los ids de entrada", REV,
      "sorted(set(contrato_ids), key=str)", "sorted(contrato_ids, key=str)",
      (T + "test_l3_08_ids_repetidos_no_duplican_la_tarea_ni_la_procedencia",)),
    M("M-L308-ORDEN-INVERSO", "la salida no se ordena por aniversario ascendente", REV,
      "    return [agregadas[k] for k in sorted(agregadas)]\n", "    return [agregadas[k] for k in sorted(agregadas, reverse=True)]\n",
      (T + "test_l3_08_grupo_y_contrato_suelto_con_aniversarios_distintos_salen_ordenados_por_aniversario",)),
    M("M-L308-NONE-VACIO", "ids=None no consulta todos los contratos del owner", REV,
      "ids = contratos_con_renta_del_owner(sesion) if contrato_ids is None else",
      "ids = [] if contrato_ids is None else",
      (T + "test_l3_08_una_sola_tarea_del_grupo_consultando_desde_cualquiera_de_los_contratos",)),
    M("M-L308-ESCRIBE", "el consumidor escribe al leer (A-2)", REV,
      "    return [agregadas[k] for k in sorted(agregadas)]\n",
      "    with sesion.conexion.cursor() as _cur:\n"
      "        _cur.execute(\"UPDATE gapto.previsiones SET row_version = row_version + 1\")\n"
      "    return [agregadas[k] for k in sorted(agregadas)]\n",
      (T + "test_l3_08_una_sola_tarea_del_grupo_consultando_desde_cualquiera_de_los_contratos",)),
    M("M-L308-SOLO-PRIMER-ID", "solo se consulta el primer contrato", REV,
      "    for cid in ids:\n        for t in tareas_de_revision(sesion, cid, reloj):",
      "    for cid in ids[:1]:\n        for t in tareas_de_revision(sesion, cid, reloj):",
      (T + "test_l3_08_contratos_sin_tope_no_se_unen_aunque_compartan_aniversario",
       T + "test_l3_08_grupo_y_contrato_suelto_con_aniversarios_distintos_salen_ordenados_por_aniversario")),
)

if __name__ == "__main__":
    base.CATALOGO = CATALOGO
    base.JOURNAL = pathlib.Path("C:/DEV/evidencia_1219_l308/_journal_mutantes_l308.json")
    base.JOURNAL.parent.mkdir(parents=True, exist_ok=True)
    sys.exit(base.main())
