#!/usr/bin/env python3
# ============================================================
# GAPTO MOBILE 2027
# Fichero: f06_saud1_b2_saldar.py
# Ruta: scripts/mutantes/f06_saud1_b2_saldar.py
# Descripcion: Arnes VERSIONADO de mutantes NUEVOS de S-AUD-1 fase 1 · B2 (A2 Saldar; H-04, decision 13j-2).
#   Complementa f06_0912l_a2.py (24 mutantes; no se modifica) con:
#     - las guardas sin mutante: seleccion vacia, duplicados, importe no valido (no finito, <= 0, centimos, parseo),
#       campo no admitido (y cruce de modos), modo no valido, fecha futura (y su frontera), posicion no visible y
#       tercero no encontrado;
#     - la huella sellada: cuenta y fecha;
#     - saldar/rutas.py: autorizacion, 404 de la lectura, traduccion del rechazo, texto de integracion de la
#       capacidad, envoltura de la capacidad, `reintentable`, detalle, excepciones del DTO y estados HTTP;
#     - dos discriminantes de la serie de concurrencia de test_392 (sin INVERSIONES al empezar; sin lock de cuenta).
#   Motor identico al de f06_0912l_a2.py (sustitucion de texto EXACTO, journal durable fuera del repositorio,
#   restauracion verificada por SHA-256, veredictos MUERTO / MUERTO_POR_OTRO / VIVO / INVALIDO). Diferencia: el
#   evento de inicio sella el SHA-256 de los ficheros mutados Y de los ficheros de test que hacen de oraculo
#   (AJ-C32-08: test y rutas sellados), y se re-verifican al final.
# Requisitos: GAPTO_TEST_DATABASE_URL (postgresql://, loopback) a una base DESECHABLE con la cadena hasta 0356;
#   --salida fuera del repositorio; nunca en paralelo con otra tirada de tests/api (cerrojo AD-05).
# Uso: python scripts/mutantes/f06_saud1_b2_saldar.py --salida C:/DEV/evidencia_saud1/B2/<tirada>/mutantes
# Version: 0.1.0 (S-AUD-1 fase 1 · B2, decision 13j-2)
# Version: 0.2.0 (S-AUD-1 F2 · B2 · H-01, AJ-C33-07): mutantes nuevos de la identidad del comando (tercero en la huella,
#   fecha normalizada antes del replay, instante con zona, zona del owner, importe en centimos) con oraculos en test_393
#   (las pruebas rojas de la fase 1, ya verdes) y test_398. M-S1-HUELLA-CUENTA y M-S1-HUELLA-FECHA siguen VALIDOS: su
#   texto exacto no cambia (la fecha normalizada es un dt.date y str() da su forma ISO). Sellado tambien test_398.
# Version: 0.3.0 (S-AUD-1 F2 · B2 · S-B2-01, decision 13p-5): mutantes del replay con el resultado persistido
#   (saldo_restante y cerrada reconstruidos en lugar de leidos del sello), con oraculos en las pruebas rojas de la fase
#   1 (test_393 l. 281 y test_392 l. 283), ya verdes sin tocarlas.
# Version: 0.4.0 (S-AUD-1 F2 · B2 · H-06 / STOP-09, AJ-C33-08): mutante del nucleo comun P-3
#   (app/comun/igualdad_reparto.py) con oraculos en LOS DOS consumidores: W2/W3 (test_366, test_342) y Saldar
#   (test_375). Sellados tambien igualdad_reparto.py, alquileres/cobro.py, test_342 y test_366.
# Version: 0.5.0 (S-AUD-1 F2 · B2 · STOP-10, AJ-C33-09; decision 13p-2): mutantes del estado nominal de C-03 (PARCIAL
#   colapsado en DESCONOCIDO, DESCONOCIDO con 0.00, CONOCIDO con indeterminadas, cerradas como componente desconocido)
#   con oraculos en las 4 pruebas rojas de la fase 1 (test_393) y en test_375 l. 109/122.
# Version: 0.6.0 (S-AUD-1 F2 · B2 · S-B2-02, decision 13q-4): mutantes de la validacion de la forma de la fecha
#   (422 FECHA_NO_VALIDA antes de la UdT): sin validacion, codigo generico de excepcion y estado HTTP.
# Version: 0.7.0 (S-AUD-1 F2 · B2 · S-F2-B2-03, decision 13q-4 y respuesta de la orquestacion en 13r): RETIRADOS por
#   decision M-F2-FECHA-INSTANTE y M-F2-FECHA-ZONA (la rama del instante ya no existe: con hora o zona -> 422);
#   nuevo M-F2-FECHA-REINTRODUCE-NORMALIZACION (oraculos: test_393 l. 313 cambiado por decision y test_398 0.3.0);
#   M-F2-FECHA-VALIDACION reanclado a la nueva llamada de validar (sin zona).
# Version: 0.7.1 (S-AUD-1 cierre delta · B2, decision 14a-3.4): nuevo M-F2-FECHA-BASICA-RECHAZADA y oraculo nuevo de
#   test_398 (AAAAMMDD y AAAA-MM-DD, misma huella e idempotentes) en M-F2-FECHA-SIN-NORMALIZAR (sella el texto crudo).
# Version: 0.8.0 (S-AUD-1 cierre delta · adenda 1 · B2, decision 14b-4): mutantes de los huecos B2-CTR-14 (orden del
#   writer y de la lectura, test_430) y B2-CTR-19 (una exclusion por la API, test_431). Sellados test_430 y test_431.
# Version: 0.9.0 (S-AUD-1 cierre delta · adenda 1 · B2, S-F4-B2-01 resuelto: «Ordenar en el servidor»): mutante
#   M-CTR14-PENDIENTE-POR-ID (pendiente_con vuelve al orden por entidad_id), oraculo test_430. Sellado ejecucion_reparto.py.
# ============================================================
from __future__ import annotations

import argparse
import base64
import hashlib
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
JOURNAL = pathlib.Path("C:/DEV/evidencia_saud1/B2/_journal_mutantes_saud1_b2.json")

RP = "backend/app/saldar/reparto.py"
ES = "backend/app/saldar/escritor.py"
IR = "backend/app/comun/igualdad_reparto.py"
EL = "backend/app/saldar/elegibilidad.py"
RU = "backend/app/saldar/rutas.py"
ER = "backend/app/api/ejecucion_reparto.py"
T375 = "tests/api/test_375_f06_m2_saldar.py::"
T392 = "tests/api/test_392_f06_saud1_b2_saldar_concurrencia_serial.py::"
T393 = "tests/api/test_393_f06_saud1_b2_saldar_identidad_y_guardas.py::"
T398 = "tests/api/test_398_f06_saud1_b2_f2_fecha_en_zona_del_owner.py::"
T430 = "tests/api/test_430_f06_saud1_b2_ctr14_orden_servidor_y_pendiente.py::"
T431 = "tests/api/test_431_f06_saud1_b2_ctr19_exclusiones_por_api.py::"
T342 = "tests/api/test_342_f06_04a_m2_b3_cobro.py::"
T366 = "tests/api/test_366_f06_04a_m3_lecturas_rentas.py::"
SELLADOS = ("backend/app/saldar/elegibilidad.py", RP, ES, RU, "backend/app/api/app.py", ER,
            "tests/api/test_375_f06_m2_saldar.py", "tests/api/test_392_f06_saud1_b2_saldar_concurrencia_serial.py",
            "tests/api/test_393_f06_saud1_b2_saldar_identidad_y_guardas.py",
            "tests/api/test_398_f06_saud1_b2_f2_fecha_en_zona_del_owner.py",
            "tests/api/test_430_f06_saud1_b2_ctr14_orden_servidor_y_pendiente.py",
            "tests/api/test_431_f06_saud1_b2_ctr19_exclusiones_por_api.py",
            IR, "backend/app/alquileres/cobro.py", "tests/api/test_342_f06_04a_m2_b3_cobro.py",
            "tests/api/test_366_f06_04a_m3_lecturas_rentas.py")


@dataclass(frozen=True)
class Mutante:
    ident: str
    invariante: str
    fichero: str
    viejo: str
    nuevo: str
    oraculos: tuple[str, ...]


IMPORTE = "    if not importe.is_finite() or importe <= 0 or importe != importe.quantize(CENTIMO):"

CATALOGO: tuple[Mutante, ...] = (
    # ---------------------------------------------------------------- guardas del DTO (reparto.validar)
    Mutante("M-S1-SELECCION-VACIA", "una seleccion vacia llega al writer", RP,
            "        if not lista:\n            raise DTOInvalido(SELECCION_VACIA)",
            "        if False:\n            raise DTOInvalido(SELECCION_VACIA)",
            (T375 + "test_dto_manual_rechazos",)),
    Mutante("M-S1-SELECCION-DUPLICADA", "una seleccion con duplicados se acepta", RP,
            "        if len(set(uuids)) != len(uuids):", "        if False:",
            (T375 + "test_dto_manual_rechazos",)),
    Mutante("M-S1-IMPORTE-NO-FINITO", "NaN/Infinity no se rechazan como importe no valido", RP,
            IMPORTE, "    if importe <= 0 or importe != importe.quantize(CENTIMO):",
            (T393 + "test_importe_no_valido",)),
    Mutante("M-S1-IMPORTE-CERO", "un importe 0 se acepta", RP,
            IMPORTE, "    if not importe.is_finite() or importe < 0 or importe != importe.quantize(CENTIMO):",
            (T375 + "test_dto_manual_rechazos",)),
    Mutante("M-S1-IMPORTE-CENTIMOS", "un importe con fraccion de centimo se acepta", RP,
            IMPORTE, "    if not importe.is_finite() or importe <= 0:",
            (T375 + "test_dto_manual_rechazos",)),
    Mutante("M-S1-IMPORTE-PARSEO", "un importe no numerico no da IMPORTE_NO_VALIDO", RP,
            "        raise DTOInvalido(IMPORTE_NO_VALIDO) from exc", "        raise",
            (T393 + "test_importe_no_valido",)),
    Mutante("M-S1-CAMPO-NO-ADMITIDO", "un campo no admitido se ignora", RP,
            "    if sobran:", "    if False:",
            (T375 + "test_dto_manual_rechazos", T393 + "test_cruce_de_modos_campo_no_admitido")),
    Mutante("M-S1-CAMPOS-CRUCE", "ANTIGUEDAD admite posiciones_elegidas (cruce de modos)", RP,
            '    ANTIGUEDAD: frozenset({"intencion_id", "modo", "importe", "cuenta_id", "fecha"}),',
            '    ANTIGUEDAD: frozenset({"intencion_id", "modo", "importe", "cuenta_id", "fecha", '
            '"posiciones_elegidas"}),',
            (T393 + "test_cruce_de_modos_campo_no_admitido",)),
    Mutante("M-S1-MODO", "un modo desconocido no da MODO_NO_VALIDO", RP,
            "    if modo not in CAMPOS:\n        raise DTOInvalido(MODO_NO_VALIDO)",
            "    if False:\n        raise DTOInvalido(MODO_NO_VALIDO)",
            (T393 + "test_modo_no_valido",)),
    # ---------------------------------------------------------------- guardas del writer
    Mutante("M-S1-FECHA-FUTURA", "una fecha futura se acepta", ES,
            "    if es_futura(sesion, fecha, reloj):", "    if False:",
            (T393 + "test_fecha_futura_422_sin_efectos",)),
    Mutante("M-S1-FECHA-FRONTERA", "la fecha de hoy se trata como futura", ES,
            "    if es_futura(sesion, fecha, reloj):", "    if es_futura(sesion, fecha + dt.timedelta(days=1), reloj):",
            (T393 + "test_fecha_de_hoy_se_admite",)),
    Mutante("M-S1-NO-VISIBLE", "una posicion no visible (otro owner o inexistente) no da NO_VISIBLE", ES,
            "    if len(previa) != len(elegidas):", "    if False:",
            (T393 + "test_writer_posicion_inexistente_no_visible_sin_efectos",
             T375 + "test_posicion_de_otro_owner_no_visible")),
    Mutante("M-S1-TERCERO", "el writer no rechaza un tercero inexistente", ES,
            "    if not visible:\n        return Rechazo(TERCERO_NO_ENCONTRADO)",
            "    if False:\n        return Rechazo(TERCERO_NO_ENCONTRADO)",
            (T393 + "test_writer_tercero_inexistente_404_sin_efectos",)),
    # ---------------------------------------------------------------- huella sellada
    Mutante("M-S1-HUELLA-CUENTA", "la cuenta no forma parte de la huella", RP,
            '"cuenta_id": str(self.cuenta_id),', "",
            (T393 + "test_misma_intencion_con_otra_cuenta_es_409",)),
    Mutante("M-S1-HUELLA-FECHA", "la fecha no forma parte de la huella", RP,
            '"fecha": str(self.fecha), ', "",
            (T393 + "test_misma_intencion_con_otra_fecha_es_409",)),
    # ---------------------------------------------------------------- F2 · H-01 (AJ-C33-07)
    Mutante("M-F2-HUELLA-TERCERO", "el tercero de la URL no forma parte de la huella", RP,
            '"tercero_id": str(tercero_id), ', "",
            (T393 + "test_misma_intencion_contra_otro_tercero_es_409",)),
    Mutante("M-F2-FECHA-SIN-NORMALIZAR", "la huella sella la fecha tal como llega en el cuerpo", ES,
            "    peticion = dataclasses.replace(peticion, fecha=fecha)\n", "",
            (T393 + "test_misma_fecha_en_otra_representacion_es_replay",
             T398 + "test_fecha_basica_y_extendida_misma_huella_e_idempotentes")),
    Mutante("M-F2-FECHA-BASICA-RECHAZADA", "la forma basica AAAAMMDD deja de ser la misma fecha (422)", RP,
            "    return dt.date.fromisoformat(valor)                                  # 13q-4: con hora o zona -> ValueError\n",
            "    return dt.datetime.strptime(valor, \"%Y-%m-%d\").date()\n",
            (T393 + "test_misma_fecha_en_otra_representacion_es_replay",
             T398 + "test_fecha_basica_y_extendida_misma_huella_e_idempotentes")),
    # M-F2-FECHA-INSTANTE y M-F2-FECHA-ZONA RETIRADOS POR DECISION (13q-4; respuesta de la orquestacion en 13r a
    #   S-F2-B2-03): la rama del instante ya no existe en el producto (una fecha con hora o zona es 422).
    Mutante("M-F2-FECHA-REINTRODUCE-NORMALIZACION",
            "una fecha con hora o zona se vuelve a normalizar a su fecha en lugar de dar 422", RP,
            "    return dt.date.fromisoformat(valor)                                  # 13q-4: con hora o zona -> ValueError\n",
            "    try:\n        return dt.date.fromisoformat(valor)\n    except ValueError:\n"
            "        return dt.datetime.fromisoformat(valor).date()\n",
            (T393 + "test_misma_fecha_con_hora_y_zona_es_422",
             T398 + "test_instante_con_zona_en_el_replay_es_422_sin_efectos",
             T398 + "test_instante_con_zona_en_un_cobro_nuevo_es_422_sin_movimiento")),
    Mutante("M-F2-IMPORTE-ESCALA", "el importe no se normaliza a centimos antes de sellarlo", RP,
            "    return Peticion(uuid.UUID(str(cuerpo[\"intencion_id\"])), modo, importe.quantize(CENTIMO),",
            "    return Peticion(uuid.UUID(str(cuerpo[\"intencion_id\"])), modo, importe,",
            (T393 + "test_mismo_importe_en_otra_escala_es_replay",)),
    Mutante("M-F2-FECHA-VALIDACION", "una fecha mal formada llega al writer (500)", RP,
            "        normalizar_fecha(cuerpo.get(\"fecha\"))      # 13q-4: solo una fecha; con hora o zona -> 422",
            "        pass",
            (T393 + "test_fecha_mal_formada_es_422_tipado",
             T398 + "test_fecha_mal_formada_es_422_fecha_no_valida_sin_efectos")),
    Mutante("M-F2-FECHA-CODIGO", "una fecha mal formada no lleva el codigo FECHA_NO_VALIDA", RP,
            "        raise DTOInvalido(FECHA_NO_VALIDA) from exc", "        raise",
            (T398 + "test_fecha_mal_formada_es_422_fecha_no_valida_sin_efectos",)),
    Mutante("M-F2-FECHA-ESTADO", "FECHA_NO_VALIDA no es 422", RU,
            "    rp.FECHA_NO_VALIDA: (422,", "    rp.FECHA_NO_VALIDA: (409,",
            (T393 + "test_fecha_mal_formada_es_422_tipado",
             T398 + "test_fecha_mal_formada_es_422_fecha_no_valida_sin_efectos")),
    # ---------------------------------------------------------------- F2 · S-B2-01 (13p-5)
    Mutante("M-F2-REPLAY-SALDO", "el replay rehace saldo_restante como None (no lo lee del resultado sellado)", ES,
            '                                _decimal(c["saldo_restante"]), c["cerrada"])',
            '                                None, c["cerrada"])',
            (T393 + "test_replay_devuelve_la_respuesta_original_completa",
             T392 + "test_reintento_concurrente_misma_intencion_misma_huella")),
    Mutante("M-F2-REPLAY-CERRADA", "el replay rehace cerrada como False (no la lee del resultado sellado)", ES,
            '                                _decimal(c["saldo_restante"]), c["cerrada"])',
            '                                _decimal(c["saldo_restante"]), False)',
            (T393 + "test_replay_devuelve_la_respuesta_original_completa",)),
    # ---------------------------------------------------------------- F2 · H-06 / STOP-09 (AJ-C33-08): nucleo comun P-3
    Mutante("M-F2-P3-COMUN-IGUALDAD", "la igualdad comun de repartos acepta cualquier cuenta con filas", IR,
            "    return bool(cuenta) and cuenta == titularidad", "    return bool(cuenta)",
            (T366 + "test_e_m3_02_cuenta_reparto_distinto_en_la_fecha_del_cobro",
             T342 + "test_g_01_i_reparto_del_periodo_distinto_del_de_la_cuenta",
             T375 + "test_p3_cuenta_compartida_con_el_deudor_rechazada")),
    # ---------------------------------------------------------------- F2 · STOP-10 (AJ-C33-09): estado nominal C-03
    Mutante("M-F2-C03-PARCIAL-COLAPSADO", "un subtotal con componentes indeterminados sale DESCONOCIDO", EL,
            "    elif elegibles:\n", "    elif False:\n",
            (T393 + "test_c03_subtotal_con_componente_indeterminado_es_parcial",)),
    Mutante("M-F2-C03-DESCONOCIDO-CERO", "DESCONOCIDO se presenta con elegible 0.00", EL,
            "        estado, elegible = DESCONOCIDO, None", "        estado, elegible = DESCONOCIDO, subtotal",
            (T393 + "test_c03_ningun_componente_conocido_es_desconocido_y_no_cero",)),
    Mutante("M-F2-C03-CONOCIDO-CON-INDETERMINADAS", "las indeterminadas no impiden CONOCIDO", EL,
            "    if not indeterminadas:\n", "    if True:\n",
            (T393 + "test_c03_subtotal_con_componente_indeterminado_es_parcial",
             T393 + "test_c03_ningun_componente_conocido_es_desconocido_y_no_cero")),
    Mutante("M-F2-C03-CERRADAS-DESCONOCIDAS", "toda exclusion (tambien cerrada o saldo 0) cuenta como componente desconocido",
            EL, "    indeterminadas = [e for e in excluidas if e.motivo == INDETERMINADA]",
            "    indeterminadas = list(excluidas)",
            (T375 + "test_lectura_parcial_no_se_presenta_como_total",)),
    Mutante("M-F2-C03-SIN-ESTADO", "la lectura HTTP no lleva el estado nominal", EL,
            '    return {"estado": estado, "elegible": elegible,', '    return {"elegible": elegible,',
            (T393 + "test_c03_la_lectura_http_lleva_el_estado_nominal",
             T375 + "test_lectura_elegible_conocido_orden_de_negocio_y_obligaciones_fuera")),
    # ---------------------------------------------------------------- 14b-4 · B2-CTR-14 (R-A2-02) y B2-CTR-19 (R-A2-05b)
    Mutante("M-CTR14-REPARTO-SIN-ORDEN", "el writer reparte en el orden recibido (el de la BD), no en el de negocio", RP,
            "    ordenadas = sorted(posiciones, key=lambda p: p.orden)", "    ordenadas = list(posiciones)",
            (T430 + "test_el_servidor_reparte_por_origen_fecha_sea_cual_sea_el_orden_del_cliente",)),
    Mutante("M-CTR14-LECTURA-SIN-ORDEN", "la lectura de Saldar no ordena por origen_fecha y entidad_id", EL,
            "    elegibles = sorted((e for e in evaluaciones if e.elegible), key=lambda e: e.orden)",
            "    elegibles = [e for e in evaluaciones if e.elegible]",
            (T430 + "test_la_lectura_de_saldar_ofrece_el_orden_de_negocio",)),
    Mutante("M-CTR14-PENDIENTE-POR-ID", "pendiente_con vuelve al orden por entidad_id (S-F4-B2-01)", ER,
            '    posiciones.sort(key=lambda x: (x["origen_fecha"] or dt.date.max, str(x["entidad_id"])))',
            '    posiciones.sort(key=lambda x: str(x["entidad_id"]))',
            (T430 + "test_pendiente_con_ofrece_el_mismo_orden_que_saldar",)),
    Mutante("M-CTR19-MONEDA", "otra moneda deja de excluirse por su motivo", EL,
            "    if moneda != MONEDA:", "    if False:", (T431 + "test_otra_moneda_excluida_por_api",)),
    Mutante("M-CTR19-INDETERMINADA", "una indeterminada deja de excluirse por su motivo", EL,
            "    if apertura is None:", "    if False:", (T431 + "test_indeterminada_excluida_por_api_y_lectura_parcial",)),
    Mutante("M-CTR19-SALDO-CERO", "un saldo conocido 0 deja de excluirse por su motivo", EL,
            "    if saldo is None or Decimal(saldo) <= 0:", "    if saldo is None or Decimal(saldo) < 0:",
            (T431 + "test_saldo_cero_excluida_por_api",)),
    Mutante("M-CTR19-SIN-ORIGEN", "una migrada sin hecho de origen deja de excluirse por su motivo", EL,
            '    if origen is None or est_origen != "ACTIVO":', "    if False:",
            (T431 + "test_migrada_sin_discriminante_excluida_por_api",)),
    Mutante("M-CTR19-ORIGEN-GASTO", "un origen que no es un gasto es elegible", EL,
            "    if codigo not in ORIGENES_GASTO or not con_gasto:", "    if False:",
            (T431 + "test_sin_origen_de_gasto_acreditado_excluida_por_api",)),
    Mutante("M-CTR19-REPERCUSION", "una repercusion (fixture SQL: relacion reservada) es elegible", EL,
            "    if repercusion:", "    if False:", (T431 + "test_repercusion_excluida_por_api",)),
    Mutante("M-CTR19-OBLIGACION-RENTA", "la obligacion de renta W3 deja de excluirse como obligacion", EL,
            '    if tipo != "DERECHO_COBRO":', "    if False:", (T431 + "test_renta_w3_excluida_por_api",)),
    # ---------------------------------------------------------------- saldar/rutas.py
    Mutante("M-S1-R-AUTORIZAR", "las rutas de Saldar no exigen el token", RU,
            "    dep = [Depends(autorizar)]", "    dep = []",
            (T393 + "test_sin_token_401_en_lectura_y_writer",)),
    Mutante("M-S1-R-LECTURA-404", "la lectura de un tercero no visible devuelve 200 vacio", RU,
            "        return rechazo(escritor.TERCERO_NO_ENCONTRADO) if salida is None else salida",
            "        return salida",
            (T375 + "test_posicion_de_otro_owner_no_visible",)),
    Mutante("M-S1-R-RECHAZO", "un Rechazo del writer se serializa como exito", RU,
            "        if isinstance(salida, escritor.Rechazo):", "        if False:",
            (T393 + "test_writer_tercero_inexistente_404_sin_efectos", T393 + "test_fecha_futura_422_sin_efectos")),
    Mutante("M-S1-R-CAPACIDAD-TEXTO", "sin capacidad no usa el texto de integracion de B3", RU,
            "    if codigo == CODIGO_CUENTA_SIN_CAPACIDAD:", "    if False:",
            (T393 + "test_cuenta_sin_capacidad_rechazo_de_integracion_de_b3",)),
    Mutante("M-S1-R-SIN-ENVOLTURA", "CuentaSinCapacidad no se traduce a rechazo (500)", RU,
            "        operacion = con_rechazo_capacidad(lambda s: escritor.saldar(s, ctx, tercero_id, peticion, reloj),\n"
            "                                          escritor.Rechazo)",
            "        operacion = (lambda s: escritor.saldar(s, ctx, tercero_id, peticion, reloj))",
            (T393 + "test_cuenta_sin_capacidad_rechazo_de_integracion_de_b3",)),
    Mutante("M-S1-R-REINTENTABLE", "un rechazo definitivo se marca reintentable", RU,
            '"reintentable": False}', '"reintentable": True}',
            (T393 + "test_fecha_futura_422_sin_efectos", T393 + "test_rechazo_lleva_detalle_y_no_es_reintentable")),
    Mutante("M-S1-R-DETALLE", "el rechazo pierde el detalle", RU,
            "    if detalle:\n        cuerpo[\"detalle\"] = _texto(detalle)",
            "    if False:\n        cuerpo[\"detalle\"] = _texto(detalle)",
            (T393 + "test_rechazo_lleva_detalle_y_no_es_reintentable",)),
    Mutante("M-S1-R-EXCEPCIONES-DTO", "un UUID no valido sale como 500", RU,
            "        except (KeyError, ValueError, TypeError):", "        except KeyError:",
            (T393 + "test_uuid_no_valido_en_la_seleccion_es_422_tipado",)),
    Mutante("M-S1-R-ESTADO-TERCERO", "TERCERO_NO_ENCONTRADO no es 404", RU,
            "    escritor.TERCERO_NO_ENCONTRADO: (404,", "    escritor.TERCERO_NO_ENCONTRADO: (409,",
            (T393 + "test_writer_tercero_inexistente_404_sin_efectos",)),
    Mutante("M-S1-R-ESTADO-FECHA", "FECHA_FUTURA no es 422", RU,
            "    escritor.FECHA_FUTURA: (422,", "    escritor.FECHA_FUTURA: (409,",
            (T393 + "test_fecha_futura_422_sin_efectos",)),
    Mutante("M-S1-R-ESTADO-IDENTIDAD", "IDENTIDAD_REUTILIZADA no es 409", RU,
            "    escritor.IDENTIDAD_REUTILIZADA: (409,", "    escritor.IDENTIDAD_REUTILIZADA: (200,",
            (T375 + "test_misma_intencion_con_otro_importe_o_seleccion_es_409",
             T393 + "test_misma_intencion_con_otra_cuenta_es_409")),
    # ---------------------------------------------------------------- discriminantes de la serie (test_392)
    Mutante("M-S1-C-SIN-INVERSIONES", "Saldar no toma INVERSIONES antes de la cuenta", ES,
            "    tomar_inversiones(sesion)\n    bloquear_cuentas(sesion, peticion.cuenta_id)",
            "    bloquear_cuentas(sesion, peticion.cuenta_id)",
            (T392 + "test_saldar_frente_a_saldar_solapado",)),
    Mutante("M-S1-C-SIN-LOCK-CUENTA", "Saldar no bloquea la cuenta (capacidad leida sin serializar)", ES,
            "    tomar_inversiones(sesion)\n    bloquear_cuentas(sesion, peticion.cuenta_id)",
            "    tomar_inversiones(sesion)",
            (T392 + "test_saldar_frente_al_cambio_de_capacidad",)),
)


# ------------------------------------------------------------------ utilidades durables (como f06_0912l_a2.py)
def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def escribir_durable(ruta: pathlib.Path, datos: bytes) -> None:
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


def pytest_lote(nodos: list[str], xml: pathlib.Path, tmp: pathlib.Path) -> tuple[int, dict[str, str]]:
    estados: dict[str, str] = {}
    sel = [n for n in nodos if n.startswith("tests/api/")]
    assert sel == nodos, "solo oraculos de tests/api"
    cmd = [sys.executable, "-m", "pytest", *sel, "-q", "-p", "no:cacheprovider", f"--junitxml={xml}",
           f"--basetemp={tmp / 'bt_api'}", "--rootdir=tests/api"]
    env = dict(os.environ, TMP=str(tmp), TEMP=str(tmp))
    env.pop("PGPASSWORD", None)
    env.pop("GAPTO_SAUD1_B2_TRAZA", None)
    r = subprocess.run(cmd, cwd=RAIZ, env=env, timeout=TIMEOUT_PYTEST, capture_output=True, text=True)
    xml.with_suffix(".log").write_text(r.stdout[-20000:] + "\n" + r.stderr[-5000:], encoding="utf-8")
    if xml.exists():
        for tc in ET.parse(xml).getroot().iter("testcase"):
            estado = "ok"
            for hijo in tc:
                if hijo.tag in ("failure", "error"):
                    estado = "falla"
                elif hijo.tag == "skipped":
                    estado = "saltado"
            estados[tc.get("name")] = estado
    return r.returncode, estados


def nombre_junit(nodo: str) -> str:
    return nodo.split("::")[-1]


def estado_de(est: dict[str, str], declarado: str) -> str | None:
    casos = [v for k, v in est.items() if k == declarado or ("[" not in declarado and k.startswith(declarado + "["))]
    if not casos:
        return None
    if "falla" in casos:
        return "falla"
    return "ok" if all(c == "ok" for c in casos) else "saltado"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--salida", required=True)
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
    catalogo = [m for m in CATALOGO if not args.solo or m.ident in args.solo]
    sellados = {rel: sha((RAIZ / rel).read_bytes()) for rel in SELLADOS}
    veredictos = salida / "veredictos.jsonl"
    anexar(veredictos, {"evento": "inicio", "ts": time.strftime("%Y-%m-%d %H:%M:%S %z"), "sellados": sellados,
                        "mutantes": [m.ident for m in catalogo]})
    for m in catalogo:
        n = (RAIZ / m.fichero).read_bytes().decode("utf-8").count(m.viejo)
        if n != 1:
            anexar(veredictos, {"mutante": m.ident, "veredicto": "INVALIDO", "apariciones": n})
            print(f"NO-PASS: {m.ident} INVALIDO ({n} apariciones)")
            return 1
    oraculos = sorted({o for m in catalogo for o in m.oraculos})
    rc, est = pytest_lote(oraculos, salida / "control.xml", tmp)
    malos = [o for o in oraculos if estado_de(est, nombre_junit(o)) != "ok"]
    anexar(veredictos, {"evento": "control", "rc": rc, "malos": malos})
    if rc != 0 or malos:
        print(f"NO-PASS: control sin mutacion no verde: {malos}")
        return 1
    resultado = []
    for m in catalogo:
        ruta = RAIZ / m.fichero
        original = ruta.read_bytes()
        if sha(original) != sellados[m.fichero]:
            print(f"NO-PASS: {m.fichero} cambio durante la tirada")
            return 1
        escribir_durable(JOURNAL, json.dumps({"mutante": m.ident, "ficheros": {m.fichero: {
            "sha256": sha(original), "bytes": base64.b64encode(original).decode()}}}).encode())
        t0 = time.time()
        try:
            ruta.write_bytes(original.decode("utf-8").replace(m.viejo, m.nuevo, 1).encode("utf-8"))
            rc, est = pytest_lote(list(m.oraculos), salida / f"{m.ident}.xml", tmp)
        finally:
            ruta.write_bytes(original)
            if sha(ruta.read_bytes()) != sellados[m.fichero]:
                print(f"NO-PASS: restauracion no verificada de {m.fichero}")
                return 1
            JOURNAL.unlink()
        declarados = [nombre_junit(o) for o in m.oraculos]
        if any(estado_de(est, d) == "falla" for d in declarados):
            v = "MUERTO"
        elif rc != 0:
            v = "MUERTO_POR_OTRO"
        else:
            v = "VIVO"
        resultado.append(v)
        anexar(veredictos, {"mutante": m.ident, "invariante": m.invariante, "fichero": m.fichero, "veredicto": v,
                            "rc": rc, "oraculos": {d: estado_de(est, d) for d in declarados},
                            "segundos": round(time.time() - t0, 1)})
        print(f"{m.ident}: {v}", flush=True)
    finales = {rel: sha((RAIZ / rel).read_bytes()) for rel in SELLADOS}
    paso = all(v == "MUERTO" for v in resultado) and finales == sellados
    anexar(veredictos, {"evento": "fin", "ts": time.strftime("%Y-%m-%d %H:%M:%S %z"),
                        "sellados_iguales": finales == sellados,
                        "resumen": f"{resultado.count('MUERTO')}/{len(resultado)} MUERTOS", "pass": paso})
    print(("PASS" if paso else "NO-PASS") + f": {resultado.count('MUERTO')}/{len(resultado)} MUERTOS")
    return 0 if paso else 1


if __name__ == "__main__":
    sys.exit(main())
