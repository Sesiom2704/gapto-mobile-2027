#!/usr/bin/env python3
# ============================================================
# GAPTO MOBILE 2027
# Fichero: f06_uxf_c1_saud1.py
# Ruta: scripts/mutantes/f06_uxf_c1_saud1.py
# Descripcion: S-AUD-1 fase 1 · B7 (UXF C1). Arnes de mutantes NUEVO (no modifica f06_uxf_c1_servidor.py) para:
#   - H-15 (B7-C1v11-T.3 / G.2): mutantes PROPIOS de la guarda de propiedad unica (boton_cuota.py l.121) y de los
#     DISTINCT de `props` (l.54) y `hips` (l.56): M-SA1-01..04, con oraculos de test_389 y causa declarada.
#     Grupo INFORMATIVO `h15_380`: los mismos mutantes contra test_380 completo (mide si la suite de C1 ya los
#     mataba; no cuenta para el PASS).
#   - H-14 / T-C1-40f: «los mutantes vigentes de W-HIP-02 (sin duplicar)»: se IMPORTAN de
#     scripts/dev/mutantes_f06_01h.py (los que mutan hipotecas/pago.py) y se ejecutan sobre el arbol de C1 con sus
#     discriminantes vigentes (grupo `40f_vig`) y con los de test_388 (grupo `40f_388`).
#   - H-14 / T-C1-40g: los mutantes de S10 (MF05-S10-GP/GC/IC/TR) y de omitir (MF05-S7c) se IMPORTAN de
#     scripts/dev/mutantes_f04_r_hip.py y se ejecutan con sus discriminantes vigentes de test_285 (grupo `40g_vig`)
#     y con los de test_388 (grupo `40g_388`).
#   Discriminantes de concurrencia (test_287, test_295) FUERA de este arnes: exigen sus variables de serie y van en
#   invocacion aparte (brief S-AUD-1); se anotan en el veredicto como `omitidos`.
#   Motor (modelo f06_uxf_c1_servidor.py): sustitucion de texto EXACTO (una aparicion o INVALIDO; varias
#   sustituciones en orden), journal JSON durable FUERA del repo antes de tocar un byte, journal pendiente al
#   arrancar -> restaura, verifica SHA-256 y aborta NO-PASS, restauracion verificada tras cada mutante, control sin
#   mutacion verde (preflight), veredictos JSONL con fsync. Un test saltado no es verde ni muerte.
#   Veredictos: MUERTO (falla un oraculo declarado con su causa), MUERTO_SIN_CAUSA, MUERTO_POR_OTRO, VIVO, INVALIDO.
#   PASS = control verde y todos los mutantes NO informativos MUERTOS.
# Requisitos: GAPTO_TEST_DATABASE_URL (postgresql://, loopback) a una base DESECHABLE; --salida fuera del repo;
#   tests/api SOLO bajo el cerrojo AD-05 (lo toma quien invoca el arnes).
# Uso: python scripts/mutantes/f06_uxf_c1_saud1.py --salida C:/DEV/evidencia_saud1/B7/mut/<ts> [--grupo G ...]
#      [--solo ID ...]
# Version: 0.1.0 (S-AUD-1 fase 1 · B7 · H-14/H-15; decision 13j-2, mandato COLA 1213 punto 3)
# Version: 0.2.0 (S-AUD-1 fase 1 · B7): M-SA1-L, reanclaje de MF05-L-prevision (inaplicable sobre el arbol de C1).
# Version: 0.2.1 (S-AUD-1 fase 1 · B7): causa de M-H-01/03@388 = [40f-pago] (el motor rechaza el pago mutado; m1_mut).
# Version: 0.3.0 (S-AUD-1 fase 1 ampliada · B7 · STOP-19): grupo `stop19` con M-SA1-PF05a/b (PF-19-05, test_390).
# Version: 0.4.0 (S-AUD-1 F2 · B7 · decision 13p-1 (b)): grupo `f2_b` con M-SA1-F2-B1..B4 (contrato `hecho_id =
#   intencion_id` de W-HIP-02; oraculos de test_405). Los grupos anteriores no cambian.
# Version: 0.5.0 (S-AUD-1 F2 · B7 · decision 13q-3): grupo `q3` con M-SA1-Q-01..03 (`bloqueada_por` de L-HIP con el
#   predicado de D14; oraculos de test_406).
# Version: 0.6.0 (S-AUD-1 cierre por delta · B7 · decisiones 14a-1 y 14a-2): grupo `a14` con M-SA1-14-01..04
#   (`pago_admitido` de L-HIP con el predicado de estado de W-HIP-02; oraculos de test_407 y PF-19-06 reformulado de
#   test_390). M-SA1-14-02 rompe la coincidencia entre `pago_admitido` y W-HIP-02 (quita D14). Los grupos anteriores no
#   cambian.
# Version: 0.7.0 (adenda 1 · decisiones de Moises sobre STOP-B7-F3-01 y STOP-B7-F3-02): grupo `f3b` con M-SA1-F3B-01
#   (`bloqueada_por` vuelve a informarse con la bloqueante ABIERTA; oraculos de test_406) y grupo `f3_t388` con
#   M-SA1-T388-01/02 (cambian un mutante de pago.py en scripts/dev/mutantes_f06_01h.py; oraculo de test_388
#   T-C1-40f) y el control INFORMATIVO M-SA1-T388-C (cambia el mutante de cliente M-HC-03: debe quedar VIVO).
# Version: 0.8.0 (adenda 1 · STOP-ADENDA1-01, decision 14c-1.5 de Moises, mutante obligatorio N1): grupo `c14_t388`
#   con M-SA1-T388-14C-01 (cambia el orden de pendiente_con introducido por B2 0.8.0) y M-SA1-T388-14C-02 (cambia
#   solo una linea de cabecera): cualquier cambio de backend/app/api/ejecucion_reparto.py respecto a su blob 0.8.0
#   pone T-C1-40g (a) en rojo con la causa [40g-estatico-reparto]. Sin cambios en los demas grupos.
# ============================================================
from __future__ import annotations

import argparse
import base64
import hashlib
import importlib.util
import json
import os
import pathlib
import subprocess
import sys
import time
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from urllib.parse import urlsplit

RAIZ = pathlib.Path(__file__).resolve().parents[2]
HOSTS_LAB = {"127.0.0.1", "localhost", "::1"}
TIMEOUT_PYTEST = 2400
JOURNAL = pathlib.Path("C:/DEV/evidencia_saud1/B7/mut/_journal_saud1.json")
BOTON = "backend/app/hipotecas/boton_cuota.py"
PAGO = "backend/app/hipotecas/pago.py"
T389 = "tests/api/test_389_saud1_b7_identidad_propiedad_unica_distinct.py::"
T388 = "tests/api/test_388_saud1_b7_t_c1_40f_40g.py::"
T380 = "tests/api/test_380_f06_uxf_c1_detalle_cuota.py"
CONCURRENCIA = ("test_295_", "test_287_")


@dataclass(frozen=True)
class Mutante:
    ident: str
    grupo: str
    invariante: str
    sustituciones: tuple[tuple[str, str, str], ...]   # (fichero, viejo, nuevo), en orden
    oraculos: tuple[str, ...]
    causa: str
    informativo: bool = False
    omitidos: tuple[str, ...] = ()


# ---------------------------------------------------------------------------------------------- H-15 (nuevos)
_PROPS = ('"props AS (SELECT DISTINCT r.entidad_destino_id AS pid FROM fin JOIN gapto.entidad_relaciones r "',
          '"props AS (SELECT r.entidad_destino_id AS pid FROM fin JOIN gapto.entidad_relaciones r "')
_HIPS = ('"hips AS (SELECT DISTINCT f2.entidad_id FROM props JOIN gapto.entidad_relaciones r2 "',
         '"hips AS (SELECT f2.entidad_id FROM props JOIN gapto.entidad_relaciones r2 "')
_GUARDA = "    if n_filas == 1 and fid is not None and tipo == \"HIPOTECA\" and n_props == 1 and propiedad is not None:\n"
H15 = (
    ("M-SA1-01", "guarda de propiedad unica relajada: n_props >= 1 (se elige min(pid) entre varias propiedades)",
     ((BOTON, _GUARDA, _GUARDA.replace("n_props == 1", "n_props >= 1")),),
     (T389 + "test_h15_hipoteca_garantizada_por_dos_propiedades_falla_cerrado",
      T389 + "test_h15_dos_propiedades_tambien_en_la_cuota_terminal_sin_identidad"), "[H15-PROPIEDAD-UNICA]"),
    ("M-SA1-02", "guarda de propiedad unica eliminada: solo `propiedad is not None`",
     ((BOTON, _GUARDA, _GUARDA.replace("n_props == 1 and ", "")),),
     (T389 + "test_h15_hipoteca_garantizada_por_dos_propiedades_falla_cerrado",
      T389 + "test_h15_dos_propiedades_tambien_en_la_cuota_terminal_sin_identidad"), "[H15-PROPIEDAD-UNICA]"),
    ("M-SA1-03", "DISTINCT de `props` eliminado (l.54): una relacion repetida cuenta como dos propiedades",
     ((BOTON, *_PROPS),),
     (T389 + "test_h15_relacion_repetida_a_la_misma_propiedad_es_una_identidad",), "[H15-DISTINCT-PROPS]"),
    ("M-SA1-04", "DISTINCT de `hips` eliminado (l.56): una relacion repetida cuenta como dos hipotecas",
     ((BOTON, *_HIPS),),
     (T389 + "test_h15_relacion_repetida_a_la_misma_propiedad_es_una_identidad",
      T389 + "test_h15_relacion_repetida_y_otra_hipoteca_siguen_siendo_dos_hipotecas"), "[H15-DISTINCT-HIPS]"),
)
#: Reanclaje de MF05-L-prevision (mutantes_f04_r_hip.py), cuyo texto ya no existe en lecturas.py tras C1: la rama de
#: cuota del detalle vuelve a ofrecer las seis acciones genericas (S7/S10-L).
LECT = "backend/app/previsiones/lecturas.py"
H15_L = ("M-SA1-L", "reanclaje de MF05-L-prevision: la rama de cuota del detalle con de_cuota=False",
         ((LECT, "{**acciones(fila, derivado, de_cuota=True), \"pagar_cuota\": pagar}",
           "{**acciones(fila, derivado, de_cuota=False), \"pagar_cuota\": pagar}"),),
         (T388 + "test_t_c1_40g_s10_rechaza_con_el_boton_disponible[GP-T]",), "[40g-S10-L]")
#: STOP-19 · PF-19-05: contrato `hecho_id = intencion_id` de W-HIP-02 (base de `acreditaExito` en el cliente).
T390 = "tests/api/test_390_saud1_b7_stop19_frontera_servidor.py::"
PF05 = (
    ("M-SA1-PF05a", "W-HIP-02 devuelve en el PRIMER envio un hecho_id distinto de la intencion",
     ((PAGO, '    return {"idempotente": False, "hecho_id": str(intencion), "hipoteca"',
       '    return {"idempotente": False, "hecho_id": str(uuid.uuid5(intencion, "otro")), "hipoteca"'),),
     (T390 + "test_pf_19_05_hecho_id_es_la_intencion_en_el_primer_envio_y_en_el_replay",), "[PF-19-05] primer envio"),
    ("M-SA1-PF05b", "W-HIP-02 devuelve en el REPLAY idempotente un hecho_id distinto de la intencion",
     ((PAGO, '        return {"idempotente": True, "hecho_id": str(intencion),',
       '        return {"idempotente": True, "hecho_id": str(uuid.uuid5(intencion, "otro")),'),),
     (T390 + "test_pf_19_05_hecho_id_es_la_intencion_en_el_primer_envio_y_en_el_replay",), "[PF-19-05] replay"),
)
#: S-AUD-1 F2 · 13p-1 (b): contrato `hecho_id = intencion_id` de W-HIP-02 con los oraculos de test_405.
T405 = "tests/api/test_405_saud1_b7_f2_contrato_hecho_id.py::"
_T405_A = T405 + "test_405_contrato_hecho_id_por_cuota_primer_envio_y_replay_tras_otro_pago"
_T405_B = T405 + "test_405_misma_intencion_con_otro_contenido_no_es_replay_ni_da_hecho"
_OTRO = 'uuid.uuid5(intencion, "gapto.mut.f2.hecho")'
F2_B = (
    ("M-SA1-F2-B1", "el hecho (y su conciliacion, su vinculo y su advisory) se persiste con un id distinto de la intencion; "
     "la respuesta sigue diciendo `hecho_id = intencion`",
     ((PAGO, "    repo_comp.tomar_advisory_raiz(sesion, intencion)  ", f"    repo_comp.tomar_advisory_raiz(sesion, {_OTRO})  "),
      (PAGO, "        hecho=DatosCreacionHecho(hecho_id=intencion, ", f"        hecho=DatosCreacionHecho(hecho_id={_OTRO}, "),
      (PAGO, 'conciliacion=DatosConciliacion(conciliacion_id=i["conciliacion"], hecho_id=intencion,',
       f'conciliacion=DatosConciliacion(conciliacion_id=i["conciliacion"], hecho_id={_OTRO},'),
      (PAGO, 'vinculo.escribir(sesion, vinculo.capacidad_pago(i["vinculo"]), hecho_id=intencion,',
       f'vinculo.escribir(sesion, vinculo.capacidad_pago(i["vinculo"]), hecho_id={_OTRO},')),
     (_T405_A,), "[405-primer-envio]"),
    ("M-SA1-F2-B2", "la misma intencion con OTRO contenido se toma por replay y devuelve el hecho",
     ((PAGO, "        if not _coincide(sesion, d, financiacion_id):\n            return Rechazo(REUTILIZADA)\n", ""),),
     (_T405_B,), "[405-reutilizada]"),
    ("M-SA1-F2-B3", "primer envio con `hecho_id` distinto de la intencion (texto de M-SA1-PF05a, oraculo de test_405)",
     ((PAGO, '    return {"idempotente": False, "hecho_id": str(intencion), "hipoteca"',
       '    return {"idempotente": False, "hecho_id": str(uuid.uuid5(intencion, "otro")), "hipoteca"'),),
     (_T405_A,), "[405-primer-envio]"),
    ("M-SA1-F2-B4", "replay con `hecho_id` distinto de la intencion (texto de M-SA1-PF05b, oraculo de test_405)",
     ((PAGO, '        return {"idempotente": True, "hecho_id": str(intencion),',
       '        return {"idempotente": True, "hecho_id": str(uuid.uuid5(intencion, "otro")),'),),
     (_T405_A,), "[405-replay]"),
)
#: S-AUD-1 F2 · 13q-3: `bloqueada_por` de L-HIP con el predicado de D14 (oraculos de test_406).
LHIP = "backend/app/hipotecas/lecturas.py"
T406 = "tests/api/test_406_saud1_b7_f2_lhip_bloqueada_por.py::"
_PRIMERA = '    primera_no_realizada = next((f["numero"] for f in filas if f["estado"] != PAGADA), None)'
Q3 = (
    ("M-SA1-Q-01", "el bloqueo vuelve al predicado del defecto (solo cuentan las cuotas ABIERTAS, como `proxima`)",
     ((LHIP, _PRIMERA, _PRIMERA.replace('f["estado"] != PAGADA', 'f["estado"] in (PENDIENTE, VENCIDA)')),),
     (T406 + "test_406_bloqueada_por_de_cada_cuota",), "[406-vector]"),
    ("M-SA1-Q-02", "la cuota bloqueante se marca bloqueada por si misma",
     ((LHIP, 'and f["numero"] > primera_no_realizada and', 'and f["numero"] >= primera_no_realizada and'),),
     (T406 + "test_406_bloqueada_por_de_cada_cuota",), "[406-vector]"),
    ("M-SA1-Q-03", "L-HIP nunca marca el bloqueo",
     ((LHIP, 'f["bloqueada_por"] = (primera_no_realizada if', 'f["bloqueada_por"] = (None if'),),
     (T406 + "test_406_bloqueada_por_de_cada_cuota", T406 + "test_406_el_bloqueo_coincide_con_d14_del_servidor"),
     "[406-"),
)
#: S-AUD-1 cierre por delta · 14a-1/14a-2: `pago_admitido` de L-HIP con el predicado de estado de W-HIP-02 (test_407).
T407 = "tests/api/test_407_saud1_b7_f3_lhip_pago_admitido.py::"
T390 = "tests/api/test_390_saud1_b7_stop19_frontera_servidor.py::"
_PA_VECTOR = T407 + "test_407_pago_admitido_de_cada_cuota"
_PA_COINCIDE = T407 + "test_407_pago_admitido_coincide_con_w_hip_02"
_PF06B = T390 + "test_pf_19_06_b_lo_que_l_hip_ofrece_como_pagable_lo_acepta_w_hip_02"
A14 = (
    ("M-SA1-14-01", "`pago_admitido` no mira la financiacion (ACTIVA y apertura conocida)",
     ((LHIP, 'f["pago_admitido"] = (admite and f["estado"] in (PENDIENTE, VENCIDA)',
       'f["pago_admitido"] = (f["estado"] in (PENDIENTE, VENCIDA)'),),
     (_PA_VECTOR, _PA_COINCIDE), "[407-"),
    ("M-SA1-14-02", "`pago_admitido` sin D14: rompe la coincidencia con W-HIP-02",
     ((LHIP, '                              and f["numero"] == primera_no_realizada)',
       '                              and True)'),),
     (_PA_VECTOR, _PA_COINCIDE, _PF06B), "["),
    ("M-SA1-14-03", "`pago_admitido` no exige prevision ABIERTA (CUOTA_NO_PENDIENTE)",
     ((LHIP, '(admite and f["estado"] in (PENDIENTE, VENCIDA)', '(admite and f["estado"] != PAGADA'),),
     (_PA_VECTOR, _PA_COINCIDE, _PF06B), "["),
    ("M-SA1-14-04", "`pago_admitido` ignora la apertura desconocida (SALDO_PRINCIPAL_INDETERMINADO)",
     ((LHIP, '    admite = estado == "ACTIVA" and apertura is not None', '    admite = estado == "ACTIVA"'),),
     (_PA_VECTOR, _PA_COINCIDE), "[407-"),
)
#: Adenda 1 · STOP-B7-F3-01: `bloqueada_por` solo con bloqueante NO pagable (test_406).
F3B = (
    ("M-SA1-F3B-01", "`bloqueada_por` vuelve a marcar las cuotas tras una bloqueante ABIERTA (pagable)",
     ((LHIP, 'f["numero"] == primera_no_realizada and f["estado"] not in (PENDIENTE, VENCIDA)',
       'f["numero"] == primera_no_realizada and True'),),
     (T406 + "test_406_bloqueada_por_de_cada_cuota", T406 + "test_406_bloqueante_abierta_cuadro_normal_sin_marcas"),
     "[406-"),
)
#: Adenda 1 · STOP-B7-F3-02: el congelado de T-C1-40f cubre los mutantes de pago.py del arnes 01h (y no los de cliente).
ARNES_01H = "scripts/dev/mutantes_f06_01h.py"
_T388_PAGO = T388 + "test_t_c1_40f_mutantes_de_pago_del_arnes_sin_cambio_desde_48519c5"
F3_T388 = (
    ("M-SA1-T388-01", "cambia la sustitucion de un mutante de pago.py (M-H-01) en el arnes 01h",
     ((ARNES_01H, "'m2.filas(i[\"efecto_deuda\"], capital,'),", "'m2.filas(i[\"efecto_deuda\"], capital + 0,'),"),),
     (_T388_PAGO,), "[40f-estatico-pago]"),
    ("M-SA1-T388-02", "cambia los discriminantes de un mutante de pago.py (M-H-04) en el arnes 01h",
     ((ARNES_01H, '[T293 + "test_o_h7_pago_doble_cuota_no_pendiente"], None, 1),', '[T293 + "test_o_h6_pago_de_la_primera_cuota"], None, 1),'),),
     (_T388_PAGO,), "[40f-estatico-pago]"),
)
F3_T388_CONTROL = ("M-SA1-T388-C", "CONTROL: cambia el mutante de CLIENTE M-HC-03 (fuera del congelado: debe quedar VIVO)",
                   ((ARNES_01H, '("M-HC-03", "ofrecePagoCuota sin `expuesto &&`",', '("M-HC-03", "ofrecePagoCuota sin `expuesto &&` (control)",'),),
                   (_T388_PAGO,), "")
#: STOP-ADENDA1-01 / 14c-1.5: ejecucion_reparto.py congelado en su blob 0.8.0 (B2); cualquier cambio pone T-C1-40g en rojo.
REPARTO = "backend/app/api/ejecucion_reparto.py"
_T388_S10 = T388 + "test_t_c1_40g_s10_guardas_tests_y_arnes_sin_cambio_desde_48519c5"
C14_T388 = (
    ("M-SA1-T388-14C-01", "pendiente_con invierte el orden de Saldar introducido por B2 (ejecucion_reparto 0.8.0)",
     ((REPARTO, 'posiciones.sort(key=lambda x: (x["origen_fecha"] or dt.date.max, str(x["entidad_id"])))',
       'posiciones.sort(key=lambda x: (x["origen_fecha"] or dt.date.max, str(x["entidad_id"])), reverse=True)'),),
     (_T388_S10,), "[40g-estatico-reparto]"),
    ("M-SA1-T388-14C-02", "solo cambia una linea de cabecera de ejecucion_reparto.py (cualquier cambio cuenta)",
     ((REPARTO, "# Fichero: ejecucion_reparto.py", "# Fichero: ejecucion_reparto.py (mutante)"),),
     (_T388_S10,), "[40g-estatico-reparto]"),
)
#: M-SA1-05 (quitar `and propiedad is not None`) no se ejecuta: con `n_props == 1`, `min(pid)` nunca es nulo.
NO_EJECUTABLES = {
    "M-SA1-05": ("EQUIVALENTE",
                 "Quitar `and propiedad is not None` de la l.121: si `n_props == 1`, `propiedad = min(pid)` de una CTE "
                 "con una fila de `entidad_destino_id NOT NULL` nunca es nulo; no hay estado alcanzable que lo "
                 "distinga. La guarda efectiva es `n_props == 1` (M-SA1-01/02)."),
}

# Causa por mutante vigente cuando el oraculo es test_388 (T-C1-40f / T-C1-40g)
CAUSA_388 = {
    # M-H-01 y M-H-03: el propio motor rechaza el pago mutado (ENTRADA_INVALIDA / SUMA_EXCEDE_PORCION, medido en
    # m1_mut) antes de llegar al desglose: la causa observable es el pago no efectivo `[40f-pago]`.
    "M-H-01": "[40f-pago]", "M-H-02": "[40f-desglose]", "M-H-03": "[40f-pago]",
    "M-H-04": "[40f-CUOTA_NO_PENDIENTE]", "M-H-13": "[40f-VERSION_DESFASADA]", "M-H-14": "[40f-CUOTA_ANTERIOR_PENDIENTE]",
    "M-H-15": "[40f-realizada]", "M-H-43b": "[40f-SALDO_PRINCIPAL_INDETERMINADO]",
    "MF05-S10-GP": "[40g-S10-GP]", "MF05-S10-GC": "[40g-S10-GC]", "MF05-S10-IC": "[40g-S10-IC]",
    "MF05-S10-TR": "[40g-S10-TR]", "MF05-S7c": "[40g-S10-OMITIR]",
}
ORACULOS_388 = {
    "M-H-01": ("test_t_c1_40f_pago_desde_cuota_ref_efectivo_y_completo",),
    "M-H-02": ("test_t_c1_40f_pago_desde_cuota_ref_efectivo_y_completo",),
    "M-H-03": ("test_t_c1_40f_pago_desde_cuota_ref_efectivo_y_completo",),
    "M-H-04": ("test_t_c1_40f_pago_doble_desde_el_detalle_cuota_no_pendiente",),
    "M-H-13": ("test_t_c1_40f_ref_desfasada_por_otro_pago_version_desfasada",),
    "M-H-14": ("test_t_c1_40f_d14_la_ref_de_una_cuota_posterior_no_salta_el_orden",),
    "M-H-15": ("test_t_c1_40f_pago_desde_cuota_ref_efectivo_y_completo",),
    "M-H-43b": ("test_t_c1_40f_legacy_el_detalle_y_el_escritor_rechazan",),
    "MF05-S10-GP": ("test_t_c1_40g_s10_rechaza_con_el_boton_disponible[GP-T]",
                    "test_t_c1_40g_s10_rechaza_con_el_boton_disponible[GP-F]"),
    "MF05-S10-GC": ("test_t_c1_40g_s10_rechaza_con_el_boton_disponible[GC-T]",
                    "test_t_c1_40g_s10_rechaza_con_el_boton_disponible[GC-F]"),
    "MF05-S10-IC": ("test_t_c1_40g_s10_rechaza_con_el_boton_disponible[IC-T]",
                    "test_t_c1_40g_s10_rechaza_con_el_boton_disponible[IC-F]"),
    "MF05-S10-TR": ("test_t_c1_40g_s10_rechaza_con_el_boton_disponible[TR-T]",
                    "test_t_c1_40g_s10_rechaza_con_el_boton_disponible[TR-F]"),
    "MF05-S7c": ("test_t_c1_40g_s10_rechaza_con_el_boton_disponible[OMITIR]",),
}
S10_IDS = ("MF05-S10-GP", "MF05-S10-GC", "MF05-S10-IC", "MF05-S10-TR", "MF05-S7c")


def _importar(rel: str):
    """Carga un arnes vigente SOLO para leer su catalogo (sin ejecutar su main): no se duplica ningun texto."""
    sys.path.insert(0, str((RAIZ / rel).parent))
    spec = importlib.util.spec_from_file_location("vigente_" + pathlib.Path(rel).stem, RAIZ / rel)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def catalogo() -> list[Mutante]:
    cat = [Mutante(i, "h15", inv, subs, ora, causa) for i, inv, subs, ora, causa in H15]
    cat.append(Mutante(H15_L[0], "40g_388", *H15_L[1:]))
    cat += [Mutante(i, "stop19", inv, subs, ora, causa) for i, inv, subs, ora, causa in PF05]
    cat += [Mutante(i, "f2_b", inv, subs, ora, causa) for i, inv, subs, ora, causa in F2_B]
    cat += [Mutante(i, "q3", inv, subs, ora, causa) for i, inv, subs, ora, causa in Q3]
    cat += [Mutante(i, "a14", inv, subs, ora, causa) for i, inv, subs, ora, causa in A14]
    cat += [Mutante(i, "f3b", inv, subs, ora, causa) for i, inv, subs, ora, causa in F3B]
    cat += [Mutante(i, "f3_t388", inv, subs, ora, causa) for i, inv, subs, ora, causa in F3_T388]
    cat.append(Mutante(F3_T388_CONTROL[0], "f3_t388", *F3_T388_CONTROL[1:], informativo=True))
    cat += [Mutante(i, "c14_t388", inv, subs, ora, causa) for i, inv, subs, ora, causa in C14_T388]
    cat += [Mutante(i + "@380", "h15_380", inv + " (contra test_380 completo)", subs, (T380,), "", informativo=True)
            for i, inv, subs, _ora, _c in H15]
    hip = _importar("scripts/dev/mutantes_f06_01h.py")
    for ident, desc, subs, tests, _eq, *_ in hip.MUTANTES:
        if not any(f == PAGO for f, _v, _n in subs):
            continue
        subs = tuple(tuple(s) for s in subs)
        vig = tuple(t for t in tests if not any(c in t for c in CONCURRENCIA))
        omit = tuple(t for t in tests if t not in vig)
        cat.append(Mutante(ident + "@vig", "40f_vig", desc, subs, vig, "", omitidos=omit))
        if ident in ORACULOS_388:
            cat.append(Mutante(ident + "@388", "40f_388", desc, subs, tuple(T388 + o for o in ORACULOS_388[ident]),
                               CAUSA_388[ident]))
    rhip = _importar("scripts/dev/mutantes_f04_r_hip.py")
    for ident, desc, subs, tests, _eq, *_ in rhip.MUTANTES:
        if ident not in S10_IDS:
            continue
        subs = tuple(tuple(s) for s in subs)
        vig = tuple(t for t in tests if not any(c in t for c in CONCURRENCIA))
        omit = tuple(t for t in tests if t not in vig)
        cat.append(Mutante(ident + "@vig", "40g_vig", desc, subs, vig, "", omitidos=omit))
        cat.append(Mutante(ident + "@388", "40g_388", desc, subs, tuple(T388 + o for o in ORACULOS_388[ident]),
                           CAUSA_388[ident]))
    return cat


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def escribir_durable(ruta: pathlib.Path, datos: bytes) -> None:
    ruta.parent.mkdir(parents=True, exist_ok=True)
    tmp = ruta.with_suffix(ruta.suffix + ".tmp")
    with open(tmp, "wb") as f:
        f.write(datos)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, ruta)


def anexar(ruta: pathlib.Path, obj: dict) -> None:
    with open(ruta, "a", encoding="utf-8") as f:
        f.write(json.dumps(obj, ensure_ascii=False) + "\n")
        f.flush()
        os.fsync(f.fileno())


def restaurar_journal() -> bool:
    if not JOURNAL.exists():
        return False
    j = json.loads(JOURNAL.read_text(encoding="utf-8"))
    for rel, d in j["ficheros"].items():
        original = base64.b64decode(d["bytes"])
        assert sha(original) == d["sha256"], f"journal corrupto para {rel}"
        (RAIZ / rel).write_bytes(original)
        assert sha((RAIZ / rel).read_bytes()) == d["sha256"], f"restauracion no verificada: {rel}"
    JOURNAL.unlink()
    return True


TEXTOS: dict[str, str] = {}


def pytest_lote(nodos: list[str], xml: pathlib.Path, tmp: pathlib.Path) -> tuple[int, dict[str, str]]:
    estados: dict[str, str] = {}
    TEXTOS.clear()
    if xml.exists():
        xml.unlink()
    cmd = [sys.executable, "-m", "pytest", *nodos, "-q", "-p", "no:cacheprovider", f"--junitxml={xml}",
           f"--basetemp={tmp / 'bt_api'}", "--rootdir=tests/api"]
    env = dict(os.environ, TMP=str(tmp), TEMP=str(tmp))
    env.pop("PGPASSWORD", None)
    r = subprocess.run(cmd, cwd=RAIZ, env=env, timeout=TIMEOUT_PYTEST, capture_output=True, text=True)
    xml.with_suffix(".log").write_text(r.stdout[-20000:] + "\n" + r.stderr[-5000:], encoding="utf-8")
    if xml.exists():
        for tc in ET.parse(xml).getroot().iter("testcase"):
            nombre = tc.get("name")
            estado = "ok"
            for hijo in tc:
                if hijo.tag in ("failure", "error"):
                    estado = "falla"
                    TEXTOS[nombre] = (hijo.get("message") or "") + "\n" + (hijo.text or "")
                elif hijo.tag == "skipped":
                    estado = "saltado"
            estados[nombre] = estado
    return r.returncode, estados


def nombre_junit(nodo: str) -> str:
    return nodo.split("::")[-1]


def _casa(k: str, declarado: str) -> bool:
    return k == declarado or ("[" not in declarado and k.startswith(declarado + "["))


def estado_de(est: dict[str, str], declarado: str) -> str | None:
    casos = [v for k, v in est.items() if _casa(k, declarado)]
    if not casos:
        return None
    if "falla" in casos:
        return "falla"
    return "ok" if all(c == "ok" for c in casos) else "saltado"


def con_causa(declarados: list[str], est: dict[str, str], causa: str) -> bool:
    return any(v == "falla" and _casa(k, d) and causa in TEXTOS.get(k, "")
               for d in declarados for k, v in est.items())


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--salida", required=True)
    ap.add_argument("--grupo", nargs="*")
    ap.add_argument("--solo", nargs="*")
    args = ap.parse_args()
    salida = pathlib.Path(args.salida).resolve()
    if RAIZ.resolve() in salida.parents or salida == RAIZ.resolve():
        print("NO-PASS: --salida dentro del repositorio")
        return 2
    salida.mkdir(parents=True, exist_ok=True)
    if restaurar_journal():
        print("NO-PASS: habia un journal pendiente; ficheros restaurados y verificados. Repite la tirada.")
        return 2
    dsn = os.environ.get("GAPTO_TEST_DATABASE_URL", "")
    if not dsn.startswith("postgresql://") or urlsplit(dsn).hostname not in HOSTS_LAB:
        print("NO-PASS: GAPTO_TEST_DATABASE_URL debe ser postgresql:// en loopback")
        return 2
    tmp = salida / "tmp"
    tmp.mkdir(exist_ok=True)
    cat = [m for m in catalogo() if (not args.grupo or m.grupo in args.grupo) and (not args.solo or m.ident in args.solo)]
    ficheros = sorted({f for m in cat for f, _v, _n in m.sustituciones})
    aprobados = {rel: sha((RAIZ / rel).read_bytes()) for rel in ficheros}
    veredictos = salida / "veredictos.jsonl"
    anexar(veredictos, {"evento": "inicio", "ts": time.strftime("%Y-%m-%d %H:%M:%S %z"), "aprobados": aprobados,
                        "mutantes": [m.ident for m in cat]})
    if not args.grupo or "h15" in args.grupo:
        for ident, (clase, motivo) in NO_EJECUTABLES.items():
            anexar(veredictos, {"mutante": ident, "veredicto": clase, "motivo": motivo, "cuenta_como_muerto": False})
    # aplicabilidad: cada `viejo` aparece UNA vez en el texto ya sustituido (sin tocar el arbol)
    for m in cat:
        textos = {f: (RAIZ / f).read_bytes().decode("utf-8") for f, _v, _n in m.sustituciones}
        for f, viejo, nuevo in m.sustituciones:
            n = textos[f].count(viejo)
            if n != 1:
                anexar(veredictos, {"mutante": m.ident, "veredicto": "INVALIDO", "fichero": f, "apariciones": n})
                print(f"NO-PASS: {m.ident} INVALIDO en {f} ({n} apariciones)")
                return 1
            textos[f] = textos[f].replace(viejo, nuevo, 1)
    oraculos = sorted({o for m in cat if not m.informativo for o in m.oraculos})
    if oraculos:
        rc, est = pytest_lote(oraculos, salida / "control.xml", tmp)
        malos = [o for o in oraculos if estado_de(est, nombre_junit(o)) != "ok"]
        anexar(veredictos, {"evento": "control", "rc": rc, "oraculos": oraculos, "malos": malos})
        if rc != 0 or malos:
            print(f"NO-PASS: control sin mutacion no verde: {malos}")
            return 1
    if any(m.informativo for m in cat):
        rc, est = pytest_lote([T380], salida / "control_380.xml", tmp)
        anexar(veredictos, {"evento": "control_380", "rc": rc,
                            "no_ok": sorted(k for k, v in est.items() if v != "ok")})
        if rc != 0:
            print("NO-PASS: control de test_380 sin mutacion no verde")
            return 1
    resultado = []
    for m in cat:
        t0 = time.time()
        originales = {}
        for f in sorted({f for f, _v, _n in m.sustituciones}):
            originales[f] = (RAIZ / f).read_bytes()
            if sha(originales[f]) != aprobados[f]:
                print(f"NO-PASS: {f} cambio durante la tirada")
                return 1
        escribir_durable(JOURNAL, json.dumps({"mutante": m.ident, "ficheros": {
            f: {"sha256": sha(b), "bytes": base64.b64encode(b).decode()} for f, b in originales.items()}}).encode())
        try:
            mutados = {f: b.decode("utf-8") for f, b in originales.items()}
            for f, viejo, nuevo in m.sustituciones:
                mutados[f] = mutados[f].replace(viejo, nuevo, 1)
            for f, t in mutados.items():
                (RAIZ / f).write_bytes(t.encode("utf-8"))
            rc, est = pytest_lote(list(m.oraculos), salida / f"{m.ident.replace('@', '_')}.xml", tmp)
        finally:
            for f, b in originales.items():
                (RAIZ / f).write_bytes(b)
                if sha((RAIZ / f).read_bytes()) != aprobados[f]:
                    print(f"NO-PASS: restauracion no verificada de {f}")
                    return 1
            JOURNAL.unlink()
        declarados = [nombre_junit(o) for o in m.oraculos if "::" in o]
        if declarados and con_causa(declarados, est, m.causa):
            v = "MUERTO"
        elif any(estado_de(est, d) == "falla" for d in declarados):
            v = "MUERTO_SIN_CAUSA"
        elif rc != 0:
            v = "MUERTO_POR_OTRO"
        else:
            v = "VIVO"
        if not m.informativo:
            resultado.append(v)
        anexar(veredictos, {"mutante": m.ident, "grupo": m.grupo, "informativo": m.informativo,
                            "invariante": m.invariante, "ficheros": sorted(originales), "veredicto": v,
                            "causa": m.causa, "rc": rc, "oraculos": {d: estado_de(est, d) for d in declarados},
                            "omitidos_concurrencia": list(m.omitidos),
                            "no_ok": sorted(k for k, s in est.items() if s != "ok"),
                            "fallos": {k: t[:600] for k, t in TEXTOS.items()}, "segundos": round(time.time() - t0, 1)})
        print(f"{m.ident}: {v}" + (" (informativo)" if m.informativo else ""), flush=True)
    paso = all(v == "MUERTO" for v in resultado)
    anexar(veredictos, {"evento": "fin", "ts": time.strftime("%Y-%m-%d %H:%M:%S %z"),
                        "resumen": f"{resultado.count('MUERTO')}/{len(resultado)} MUERTOS", "pass": paso})
    print(("PASS" if paso else "NO-PASS") + f": {resultado.count('MUERTO')}/{len(resultado)} MUERTOS")
    return 0 if paso else 1


if __name__ == "__main__":
    sys.exit(main())
