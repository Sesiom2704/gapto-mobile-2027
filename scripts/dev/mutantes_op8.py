# ============================================================
# GAPTO MOBILE 2027
# Fichero: mutantes_op8.py
# Ruta: scripts/dev/mutantes_op8.py
# Descripcion: Arnes de mutacion de la op 8 minima (CONTRATO_E5_OP8_MIN v0.2.3 §8.1, §8.2 bis y §8.4; CONTRATO_E5_OP8_
#   CONTENCION v0.1.3 §5; MANDATO parte B v1.2 B6). Mismo motor que mutantes_f06_t4_dc710.py (D-181, D-192, D-193,
#   WM 12C.2): sustitucion de texto exacto (UNA ocurrencia), journal durable ANTES de tocar el primer byte (si al
#   arrancar hay uno pendiente: restaura, verifica y aborta), preflight verde de todos los discriminantes, restauracion
#   verificada byte a byte por SHA-256 tras cada mutante, veredicto a disco en cuanto se conoce (--salida, append +
#   fsync) y base limpia por llamada con clasificacion de la muerte (base_limpia_mutante.py; GAPTO_MUTANTES_
#   CLASIFICACION). Solo en copia local desechable: nunca deshabilita guardas ni muta Neon ni ENV-DEV.
#   Discriminantes: tests/api/test_317/318/319 (servidor) y Jest t5_op8_* (cliente, prefijo "jest:").
#   Modos:
#     (defecto)              preflight + mutantes;  --solo ID,ID  --salida fichero
#     --aplicabilidad        solo comprueba que cada texto existe UNA vez (no muta nada)
#     --preflight-ajenos     aplicabilidad y preflight verde de mutantes_f05_06_m3.py, mutantes_f05_d052_c03.py y
#                            del arnes de COLA-AR (mutantes_f06_t4_dc710.py) sobre este arbol (no muta nada)
#   Uso: GAPTO_TEST_DATABASE_URL=<base desechable 0356> GAPTO_OP8_CONCURRENCIA=1 [GAPTO_M3_CONCURRENCIA=1]
#        python -u scripts/dev/mutantes_op8.py [modo]
#   No ejecutar en paralelo con otro arnes ni con la suite sobre el mismo arbol.
# Version: 0.1.0 (F06 T5 E5 op 8 minima, parte B, B6)
# Version: 0.2.0 (F06 T5 E5 op 8 minima, parte B, B8): M-MOV-1..7 (cliente, Jest) y M-08-f2 redefinido (la v0.1 quedo
#   VIVA porque el lock del contrato tambien serializa: ahora lee la existencia fuera de los locks).
# Version: 0.2.1 (F06 1217t B4 [F06-27], MUT-B4): textos de M-MOV-1 (2.a sustitucion: rama PAGO_CUOTA de KO-SWIPE en el bloque ENVIADA) y
#   M-MOV-5 (anclado en `encolar`: la union con KO-SWIPE deja dos guardas ACTIVOS, en lanzarPagoCuota y en encolar) alineados con la union.
# Version: 0.2.2 (F06 1220 INTEG5 [F06-27], T-G-08 aprobada por Moises; cambio de arnes N1): M-MOV-6 reanclado en colaParticion.ts (`estado: 4` -> `estado: 2`)
#   porque la integracion B4 sustituyo el catch de colaAccionRapida.ts al que estaba anclado; lo cubren MOV-11 y M-B4-G7.
# ============================================================

from __future__ import annotations

import hashlib
import importlib
import json
import os
import pathlib
import subprocess
import sys

import base_limpia_mutante

RAIZ = pathlib.Path(__file__).resolve().parents[2]
JOURNAL = RAIZ / ".mutantes_op8.journal.json"

FZ = "backend/app/contratos/fianza.py"
FI = "backend/app/contratos/fianza_identidad.py"
REP = "backend/app/api/ejecucion_reparto.py"
T317 = "tests/api/test_317_t5_op8_fianza_minima.py::"
T318 = "tests/api/test_318_t5_op8_contencion.py::"
T319 = "tests/api/test_319_t5_op8_concurrencia_serial.py::"
COLA = "mobile/src/state/colaAccionRapida.ts"
COLAF = "mobile/src/state/colaFianza.ts"
COLAP = "mobile/src/state/colaParticion.ts"
JF = "jest:__tests__/t5_op8_fianza.test.tsx::"
JP = "jest:__tests__/t5_op8_pendiente.test.tsx::"

MUTANTES = [
    # ---------------------------------------------------------------- MIN §8.1
    ("M-08-a", "R con un efecto INGRESO (clasificacion economica)",
     [(FZ, "    return DatosHechoCompuesto(hecho=hecho, posiciones=[posicion], pagos=[pago], aportaciones=[],\n",
       "    from app.core.modelos_efectos import DatosEfecto\n"
       "    return DatosHechoCompuesto(hecho=hecho, posiciones=[posicion], pagos=[pago], aportaciones=[], efectos=[\n"
       "        DatosEfecto(efecto_id=uuid.uuid5(i.hecho, 'ingreso'), tipo_efecto='INGRESO', importe_delta=x,\n"
       "                    estado_atribucion='NO_DISPONIBLE')],\n")],
     [T317 + "test_oraculo_b_deposito_parcial"], None),
    ("M-08-p", "hecho presupuestable",
     [(FZ, "    hecho = DatosCreacionHecho(hecho_id=i.hecho, fecha_hecho=fecha, moneda=EUR, presupuestable=False,\n",
       "    hecho = DatosCreacionHecho(hecho_id=i.hecho, fecha_hecho=fecha, moneda=EUR, presupuestable=True,\n")],
     [T317 + "test_persistencia_por_identidad_y_sello_exacto"], None),
    ("M-08-e", "contraparte = el actor self en lugar del acreedor declarado (tras el DTO)",
     [(FZ, "        actor = serv_act.actor_de_tercero(sesion, tercero_id, MOTIVO_ACTOR)\n",
       "        actor = repo_prop.actor_self(sesion)\n")],
     [T317 + "test_persistencia_por_identidad_y_sello_exacto"], None),
    ("M-08-f1", "sin la comprobacion FIANZA_YA_EXISTE (prioridad, no unicidad)",
     [(FZ, "        if agr.par != fi.PAR_AUSENCIA:                                                   # 5\n"
           "            return Rechazo(e.FIANZA_YA_EXISTE)\n", "")],
     [T317 + "test_rechazos_sin_escrituras_y_prioridades"], None),
    # M-08-f2 v0.2: la v0.1 (quitar INVERSIONES) quedo VIVA con razon: el lock FOR NO KEY UPDATE del contrato (paso 7)
    # tambien serializa dos R del mismo contrato. La mutacion fiel es LEER la existencia fuera de todo lock (paso 0) y
    # decidir con esa lectura.
    ("M-08-f2", "comprobacion de existencia con una lectura tomada FUERA de los locks (paso 0)",
     [(FZ, "    propiedad_id = previo[\"propiedad_id\"]\n",
       "    propiedad_id = previo[\"propiedad_id\"]\n    agr_sin_lock = fi.agregado(sesion, contrato_id, owner)\n"),
      (FZ, "    # 13 · admision (solo intenciones nuevas)\n    agr = fi.agregado(sesion, contrato_id, owner)\n",
       "    # 13 · admision (solo intenciones nuevas)\n    agr = agr_sin_lock\n")],
     [T319 + "test_dos_r_una_fianza_y_un_fianza_ya_existe"], None),
    ("M-08-id", "entidad de la posicion derivada de la intencion (no nominal)",
     [(FZ, "    entidad_objetivo = id_r if op == fi.OP_R else id_d\n",
       "    entidad_objetivo = uuid.uuid5(iid, 'posicion') if op in (fi.OP_R, fi.OP_D) else id_d\n")],
     [T317 + "test_rechazos_sin_escrituras_y_prioridades", T319 + "test_dos_r_una_fianza_y_un_fianza_ya_existe"], None),
    ("M-08-u1", "segundo D con D ACTIVO admitido",
     [(FZ, "        if agr.par == fi.PAR_DEPOSITO_VIVO:                                              # 5\n"
           "            return Rechazo(e.DEPOSITO_YA_EXISTE)\n", "")],
     [T317 + "test_rechazos_sin_escrituras_y_prioridades"], None),
    ("M-08-u2", "segundo D con D LIQUIDADA admitido",
     [(FZ, "        if agr.par == fi.PAR_TERMINADA:\n            return Rechazo(e.DEPOSITO_LIQUIDADO)\n"
           "        if pet.contrato_row_version != c[\"row_version\"]:                                # 6\n"
           "            return Rechazo(e.VERSION_DESFASADA)\n        desde = agr.r.fecha\n    else:\n",
       "        if pet.contrato_row_version != c[\"row_version\"]:                                # 6\n"
       "            return Rechazo(e.VERSION_DESFASADA)\n        desde = agr.r.fecha\n    else:\n")],
     [T317 + "test_oraculo_a_deposito_integro"], None),
    ("M-08-k", "R y D sin K",
     [(FZ, "                               contexto=DatosContextoHecho(entidades=[k]))\n",
       "                               contexto=DatosContextoHecho())\n")],
     [T317 + "test_persistencia_por_identidad_y_sello_exacto", T317 + "test_oraculo_b_deposito_parcial"], None),
    ("M-08-x", "cuenta no exclusiva admitida (R, D y V: un unico punto)",
     [(FZ, "    if not participacion_self_100(sesion, cuenta_id, yo, fecha):\n",
       "    if False:\n")],
     [T317 + "test_cuenta_exclusiva_capacidad_y_moneda"], None),
    ("M-08-x2", "cuenta sin participaciones tratada como no exclusiva (motivo)",
     [(FZ, "    if vigentes == 0:\n", "    if False:\n")],
     [T317 + "test_cuenta_exclusiva_capacidad_y_moneda"], None),
    ("M-08-q1", "sin la exclusividad de la propiedad en fecha(R)",
     [(FZ, "        if not (len(activos) == 1 and activos[0][0] == yo and Decimal(activos[0][1]) == CIEN):\n",
       "        if p != desde and not (len(activos) == 1 and activos[0][0] == yo and Decimal(activos[0][1]) == CIEN):\n")],
     [T317 + "test_titularidad_cobertura_completa"], None),
    ("M-08-cont", "cobertura con huecos admitida",
     [(FZ, "        if not activos:\n            return e.CONTINUIDAD_NO_ACREDITADA\n",
       "        if not activos:\n            continue\n")],
     [T317 + "test_titularidad_cobertura_completa"], None),
    ("M-08-c", "V sin deposito admitida",
     [(FZ, "        if agr.par == fi.PAR_SIN_DEPOSITO:                                               # 4\n"
           "            return Rechazo(e.DEPOSITO_INEXISTENTE)\n", "")],
     [T317 + "test_rechazos_sin_escrituras_y_prioridades"], None),
    ("M-08-v3a", "procedencia sin los mapeos de importacion",
     [(FI, "        \"SELECT EXISTS (SELECT 1 FROM gapto.mapeos_importacion m WHERE m.registro_destino_id = %s \"\n",
       "        \"SELECT EXISTS (SELECT 1 FROM gapto.mapeos_importacion m WHERE m.registro_destino_id = %s AND false \"\n")],
     [T317 + "test_procedencia_incierto_y_legacy"], None),
    ("M-08-v3b", "INCIERTO tratado como NUEVO",
     [(FI, "    return NUEVO if nuevo else INCIERTO\n", "    return NUEVO\n")],
     [T317 + "test_procedencia_incierto_y_legacy"], None),
    ("M-08-rp", "replay por existencia (sin comparar peticion ni filas)",
     [(FZ, "    if (sellada.get(\"operacion\") != op or contenido.get(\"peticion\") != pet\n",
       "    if (sellada.get(\"operacion\") != op\n"),
      (FZ, "    if not hecho or not _filas_coinciden(sesion, op, owner, contrato_id, iid, pet, resultado):\n",
       "    if not hecho:\n")],
     [T317 + "test_replay_exacto_cero_escrituras_y_reutilizacion"], None),
    ("M-08-res", "el replay devuelve el estado actual como resultado",
     [(FZ, "        return _respuesta(op, contrato_id, entidad_objetivo, iid, previo_replay, True, agr, contrato)\n",
       "        return _respuesta(op, contrato_id, entidad_objetivo, iid, {**previo_replay, \"saldo_d\": None if "
       "agr.d.saldo is None else fi.canon(agr.d.saldo)}, True, agr, contrato)\n")],
     [T317 + "test_rep_03_replay_de_v_parcial_tras_el_cierre_devuelve_el_resultado_original"], None),
    ("M-08-cap", "sin motivo_cuenta (capacidad y motivos F05)",
     [(FZ, "    motivo_f05 = motivo_cuenta(sesion, peticion.cuenta_id, PERMISO[op], peticion.fecha, bloquear=True)\n",
       "    motivo_f05 = None\n")],
     [T317 + "test_cuenta_exclusiva_capacidad_y_moneda"], None),
    ("M-08-mon", "sin la comparacion explicita de moneda de la cuenta",
     [(FZ, "    if moneda != EUR:  # defensa en profundidad", "    if False:  # defensa en profundidad")],
     [T317 + "test_cuenta_exclusiva_capacidad_y_moneda"],
     "MONEDA_REGISTRO = EUR fija: una cuenta en otra moneda la rechaza antes motivo_cuenta (motivo MONEDA, mismo "
     "codigo y motivo); la comparacion explicita es defensa en profundidad no discriminable sin cambiar el helper F05"),
    ("M-08-fec1", "fecha futura admitida",
     [(FZ, "    if es_futura(sesion, pet.fecha, reloj):\n", "    if False:\n")],
     [T317 + "test_rechazos_sin_escrituras_y_prioridades"], None),
    ("M-08-fec2", "V anterior a la ultima V admitida",
     [(FZ, "        if agr.ultima_v is not None and pet.fecha < agr.ultima_v:\n", "        if False:\n")],
     [T317 + "test_rechazos_sin_escrituras_y_prioridades"], None),
    ("M-08-dr", "D > R admitido",
     [(FZ, "    if op == fi.OP_D and x > agr.r.importe:\n", "    if False:\n")],
     [T317 + "test_rechazos_sin_escrituras_y_prioridades"], None),
    ("M-08-s1", "V final sin cierre",
     [(FZ, "        cierre = x == saldo\n", "        cierre = False\n")],
     [T317 + "test_oraculo_a_deposito_integro"], None),
    ("M-08-s2", "saldo indeterminado aceptado",
     [(FZ, "        if not lectura.saldo.conocido:\n            return Rechazo(e.SALDO_INDETERMINADO)\n", "")],
     [T317 + "test_oraculo_b_deposito_parcial"],
     "inalcanzable: la salud de §1.2 exige saldo_apertura conocido y 0 incoherencias de moneda para que el par sea "
     "DEPOSITO_VIVO; con saldo indeterminado el par es INCONSISTENTE (SALDO_NO_FIABLE) y V se rechaza antes (FIANZA_"
     "INCONSISTENTE, prioridad 2). La comprobacion es defensa en profundidad"),
    ("M-08-s3", "V > saldo admitida por el adaptador",
     [(FZ, "        if x > saldo:\n", "        if False:\n")],
     [T317 + "test_oraculo_a_deposito_integro"], None),
    ("M-08-dc", "K a otro contrato aceptada (R/D de otro contrato)",
     [(FI, "    ks = [k for k in delta[\"afecta_a\"] if _uuid(k[\"entidad_id\"]) == contrato_id and k[\"efecto_id\"] is None\n",
       "    ks = [k for k in delta[\"afecta_a\"] if k[\"tipo_entidad\"] == \"CONTRATO\" and k[\"efecto_id\"] is None\n")],
     [T317 + "test_salud_sin_k_y_k_a_otro_contrato"], None),
    ("M-08-dsr", "D sin la salud de R (par)",
     [(FI, "    elif r.estado == INCONSISTENTE:\n        par, motivo = PAR_INCONSISTENTE, r.motivo\n",
       "    elif False:\n        par, motivo = PAR_INCONSISTENTE, r.motivo\n")],
     [T317 + "test_salud_sin_k_y_k_a_otro_contrato"], None),
    ("M-08-at", "commit intermedio tras OP-22 (antes del sello)",
     [(FZ, "                                ).registrar_hecho_compuesto(sesion.contexto, datos)\n",
       "                                ).registrar_hecho_compuesto(sesion.contexto, datos)\n"
       "        sesion.conexion.execute(\"COMMIT\")\n        sesion.conexion.execute(\"BEGIN\")\n")],
     [T317 + "test_rollback_tardio_cero_filas_y_cero_sellos"], None),
    ("M-08-ic6", "V reduce R en lugar de D",
     [(FZ, "            sesion.contexto, entidad_id=id_d, entidad_row_version_esperada=agr.d.row_version,\n",
       "            sesion.contexto, entidad_id=id_r, entidad_row_version_esperada=agr.r.row_version,\n")],
     [T317 + "test_oraculo_b_deposito_parcial"], None),
    # ---------------------------------------------------------------- MIN §8.2 bis (servidor)
    ("M-ADM", "valida el tercero ANTES del replay",
     [(FZ, "    previo_replay = replay(sesion, op, owner, contrato_id, iid, pet)\n",
       "    if tercero_id and (terceros.get(tercero_id) is None or not terceros[tercero_id][\"enabled\"]):\n"
       "        return Rechazo(e.TERCERO_NO_DISPONIBLE)\n"
       "    previo_replay = replay(sesion, op, owner, contrato_id, iid, pet)\n")],
     [T317 + "test_rep_01_02_replay_con_terceros_deshabilitados_y_sin_capacidad"], None),
    ("M-DESC", "reutiliza el descubrimiento previo (sin la relectura bajo INVERSIONES + contrato)",
     [(FZ, "    propiedad_id = previo[\"propiedad_id\"]\n",
       "    propiedad_id = previo[\"propiedad_id\"]\n    agr_previo = fi.agregado(sesion, contrato_id, owner)\n"),
      (FZ, "    # 13 · admision (solo intenciones nuevas)\n    agr = fi.agregado(sesion, contrato_id, owner)\n",
       "    # 13 · admision (solo intenciones nuevas)\n    agr = agr_previo\n")],
     [T319 + "test_rep_05_d_aparece_mientras_v_espera_inversiones",
      T319 + "test_rep_06_r_aparece_mientras_d_espera_inversiones"], None),
    ("M-EST", "CERRADA con cualquier motivo tratada como LIQUIDADA",
     [(FI, "            if not (est.motivo_cierre == \"LIQUIDADA\" and est.saldo == CERO and ultima is not None and ultima.cierre\n"
           "                    and est.fecha_cierre == ultima.fecha):\n",
       "            if False:\n")],
     [T317 + "test_est_02_cerrada_con_otro_motivo_es_inconsistente"], None),
    ("M-NAT", "EMPRESA admitida como organismo",
     [(FZ, "NATURALEZAS_ORGANISMO = frozenset({\"ORGANISMO\"})\n",
       "NATURALEZAS_ORGANISMO = frozenset({\"ORGANISMO\", \"EMPRESA\"})\n")],
     [T317 + "test_nat_02_persona_y_empresa_como_acreedor_y_rechazadas_como_organismo"], None),
    # ---------------------------------------------------------------- MIN §8.2 bis (cliente, C-6)
    ("M-MOV-1", "envia antes de persistir (las dos esperas de la persistencia se quitan)",
     [(COLA, "      if (!(await this.persistir())) return this.noEnviada(i);\n", "      void this.persistir();\n"),
      (COLA, "      if (!(await this.persistir())) {\n        if (i.ruta === 'PAGO_CUOTA') return this.fallaEnviada(i);\n        i.envios -= 1;\n        return this.noEnviada(i);\n      }\n",
       "      void this.persistir();\n")],
     [JF + "MOV-01"], None),
    ("M-MOV-2", "permite descartar una intencion que pudo salir (resultado desconocido)",
     [(COLA, "    if (!i || !((i.estado === 'EN_PLAZO' && i.pregunta) || i.estado === 'NO_ENVIADA')) return;\n"
             "    if (this.bloqueante && (i.envios > 0 || i.dudoso)) return; // PE-V023-01: lo que pudo salir nunca es descartable\n",
       "    if (!i) return;\n")],
     [JF + "MOV-05"], None),
    ("M-MOV-3", "regenera el UUID al reenviar en la reconciliacion",
     [(COLA, "        if (this.lista.get(clave) !== i || this.ausente(i, ausencias0, id)) return;\n      }\n      this.cambio();\n",
       "        if (this.lista.get(clave) !== i || this.ausente(i, ausencias0, id)) return;\n      }\n"
       "      if (this.bloqueante) {\n        i.intencionId = `${i.intencionId}-r`;\n"
       "        i.payload = { ...i.payload, intencion_id: i.intencionId };\n      }\n      this.cambio();\n")],
     [JF + "MOV-04"], None),
    ("M-MOV-4", "no persiste BLOQUEADA",
     [(COLA, "    i.motivo = r.codigo;\n    this.notificar();\n    await this.persistir();\n  }\n",
       "    i.motivo = r.codigo;\n    this.notificar();\n  }\n")],
     [JF + "MOV-09"], None),
    ("M-MOV-5", "permite sustituir una BLOQUEADA por otra intencion",
     [(COLA, "    if (this.bloqueante && this.ilegibleDe !== null) return false; // C-6 B: almacén ilegible\n    const previa = this.lista.get(n.clave);\n    if (previa && ACTIVOS.includes(previa.estado)) return false;\n    const ahora",
       "    if (this.bloqueante && this.ilegibleDe !== null) return false; // C-6 B: almacén ilegible\n    const previa = this.lista.get(n.clave);\n    if (previa && ACTIVOS.includes(previa.estado)) && previa.estado !== 'BLOQUEADA') return false;\n    const ahora")],
     [JF + "MOV-09"], None),
    ("M-MOV-6", "convierte el almacen ilegible en lista vacia (JSON.parse que falla se clasifica como estado 2)",
     [(COLAP, "  } catch {\n    return { estado: 4, propios: [], conservados: [] };\n  }\n",
       "  } catch {\n    return { estado: 2, propios: [], conservados: [] };\n  }\n")],
     [JF + "MOV-11"], None),
    ("M-MOV-7", "libera una intencion desconocida ante cualquier rechazo tipado reversible",
     [(COLA, "    const unico = i.envios === 1 && i.intentos === 1 && !i.dudoso;\n", "    const unico = true;\n")],
     [JF + "REP-08"], None),
    # ---------------------------------------------------------------- CONTENCION §5
    ("M-CON-1", "M3 sin la guarda",
     [(REP, "        if fianza.nominal:\n", "        if False:\n")],
     [T318 + "test_g_con_1_m3_bloquea_r_y_d"], None),
    ("M-CON-2", "INCONSISTENTE clasificada como NO_NOMINAL en M3",
     [(REP, "        if fianza.nominal:\n", "        if fianza.clase == fianza_identidad.NOMINAL_SANA:\n")],
     [T318 + "test_g_con_2_inconsistente_bloqueada_y_fuera_del_neto"], None),
    ("M-CON-3", "reconoce como fianza cualquier posicion con AFECTA_A",
     [(FI, "    ident = identificar(sesion, entidad_id, owner)\n    if ident is None:\n        return Clasificacion(NO_NOMINAL)\n",
       "    ident = identificar(sesion, entidad_id, owner)\n    if ident is None:\n"
       "        afecta = sesion.uno(\"SELECT EXISTS (SELECT 1 FROM gapto.hecho_entidades v JOIN gapto.hecho_entidades k \"\n"
       "                            \"ON k.hecho_id = v.hecho_id AND k.tipo_relacion = 'AFECTA_A' WHERE v.entidad_id = %s)\",\n"
       "                            (entidad_id,))[0]\n"
       "        return Clasificacion(NOMINAL_INCONSISTENTE if afecta else NO_NOMINAL)\n")],
     [T318 + "test_g_con_3_posicion_ordinaria_con_afecta_a_al_contrato_es_no_nominal"], None),
    ("M-CON-4a", "la fianza entra en te_debe / le_debes",
     [(REP, "    compensables = [p for p in segmento.posiciones if p.entidad_id not in s1]\n",
       "    compensables = list(segmento.posiciones)\n")],
     [T318 + "test_con_03_ambas_clases_ejemplos_r_y_d"], None),
    ("M-CON-5", "la fianza entra en el neto",
     [(REP, "    te = sum((p.saldo.importe for p in compensables if p.tipo == TIPO_DERECHO and p.saldo.conocido), CERO)\n"
            "    le = sum((p.saldo.importe for p in compensables if p.tipo != TIPO_DERECHO and p.saldo.conocido), CERO)\n",
       "    te = sum((p.saldo.importe for p in segmento.posiciones if p.tipo == TIPO_DERECHO and p.saldo.conocido), CERO)\n"
       "    le = sum((p.saldo.importe for p in segmento.posiciones if p.tipo != TIPO_DERECHO and p.saldo.conocido), CERO)\n")],
     [T318 + "test_con_03_ambas_clases_ejemplos_r_y_d"], None),
    ("M-CON-6", "direccion de D invertida",
     [(REP, "            \"direccion\": \"LE_DEBES\" if r else \"TE_DEBE\", \"moneda\": MONEDA}\n",
       "            \"direccion\": \"LE_DEBES\", \"moneda\": MONEDA}\n")],
     [T318 + "test_con_02_solo_d_no_compensable_en_su_direccion"], None),
    ("M-CON-7", "el null de una no compensable se propaga al neto",
     [(REP, "        p.saldo.conocido or p.entidad_id in s1 for p in segmento.posiciones))\n",
       "        p.saldo.conocido for p in segmento.posiciones))\n")],
     [T318 + "test_con_04_nominal_inconsistente_con_saldo_no_fiable_no_contamina_el_neto"], None),
    ("M-CON-8", "no_compensables = [] siempre (rompe la equivalencia JSON)",
     [(REP, "        \"posiciones\": posiciones,\n    }\n",
       "        \"posiciones\": posiciones, \"no_compensables\": [],\n    }\n")],
     [T318 + "test_con_08_equivalencia_json_sin_nominales"], None),
    ("M-CON-11", "reutiliza segmento.neto restando las nominales",
     [(REP, "    respuesta[\"neto\"] = _texto(te - le) if determinado else None\n",
       "    respuesta[\"neto\"] = _texto(segmento.neto - sum((v for v in s1.values() if v is not None), CERO)) "
       "if determinado and segmento.neto is not None else None\n")],
     [T318 + "test_con_03_ambas_clases_ejemplos_r_y_d",
      T318 + "test_con_04_nominal_inconsistente_con_saldo_no_fiable_no_contamina_el_neto"], None),
    ("M-CON-12", "neto 0 DETERMINADO con solo no compensables",
     [(REP, "        return {**vacio, \"no_compensables\": no_compensables}\n",
       "        return {**vacio, \"neto\": \"0.00\", \"neto_estado\": \"DETERMINADO\", \"no_compensables\": no_compensables}\n")],
     [T318 + "test_con_01_solo_r_no_compensable"], None),
    ("M-CON-13", "el fallo de OP-20 se convierte en una respuesta vacia",
     [(REP, "        neto = NetoService(UnidadDeTrabajoAdscrita(sesion)).posicion_neta(contexto, contraparte_actor_id=actor)\n"
            "        segmento = neto.segmento(actor, MONEDA)\n        contratos =",
       "        try:\n"
       "            neto = NetoService(UnidadDeTrabajoAdscrita(sesion)).posicion_neta(contexto, contraparte_actor_id=actor)\n"
       "        except Exception:\n            return vacio\n"
       "        segmento = neto.segmento(actor, MONEDA)\n        contratos =")],
     [T318 + "test_con_05_fallo_previo_de_op20_responde_como_hoy"], None),
    ("M-CON-14", "saldo de S1 con la salud de S2 sin comprobar la concordancia",
     [(REP, "        if s1 == _nominales_vivas(datos, actor):\n", "        if True:\n")],
     [T318 + "test_con_07_v_final_entre_s1_y_s2_reintenta_y_responde_el_estado_posterior"], None),
]

#: Arneses ajenos cuyo preflight y aplicabilidad deben seguir verdes sobre este arbol (CON §2 y §5; C-6).
AJENOS = ("mutantes_f05_06_m3", "mutantes_f05_d052_c03", "mutantes_f06_t4_dc710")


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


@base_limpia_mutante.por_llamada
def correr(tests: list[str]) -> int:
    """pytest de tests/api con su rootdir y Jest en mobile/ (--maxWorkers=4). rc != 0 si alguno falla."""
    api = [t for t in tests if t.startswith("tests/api/")]
    jest = [t[len("jest:"):] for t in tests if t.startswith("jest:")]
    rc = 0
    if api:
        cmd = [sys.executable, "-m", "pytest", *api, "-q", "-x", "-p", "no:cacheprovider", "--rootdir=tests/api"]
        rc = rc or subprocess.run(cmd, cwd=RAIZ, capture_output=True).returncode
    npx = "npx.cmd" if os.name == "nt" else "npx"
    for t in jest:
        fichero, patron = t.split("::", 1)
        cmd = [npx, "jest", fichero, "-t", patron, "--silent", "--maxWorkers=4"]
        rc = rc or subprocess.run(cmd, cwd=RAIZ / "mobile", capture_output=True).returncode
    return rc


def recuperar_si_pendiente() -> bool:
    if not JOURNAL.exists():
        return False
    j = json.loads(JOURNAL.read_text(encoding="utf-8"))
    for f in j["ficheros"]:
        ruta = RAIZ / f["fichero"]
        ruta.write_bytes(bytes.fromhex(f["original_hex"]))
        if sha(ruta.read_bytes()) != f["sha256"]:
            sys.exit(f"RECUPERACION FALLIDA: identidad no verificada en {f['fichero']}")
    JOURNAL.unlink()
    return True


def anotar(salida: pathlib.Path | None, linea: str) -> None:
    print(linea, flush=True)
    if salida is not None:
        with salida.open("a", encoding="utf-8") as f:
            f.write(linea + "\n")
            f.flush()
            os.fsync(f.fileno())


def aplicabilidad(mutantes) -> list[tuple[str, str]]:
    """(id, fichero) de cada cambio cuyo texto NO aparece exactamente una vez."""
    malos = []
    for mu in mutantes:
        for f, texto, _ in mu[2]:
            if (RAIZ / f).read_text(encoding="utf-8").count(texto) != 1:
                malos.append((mu[0], f))
    return malos


def preflight_ajenos(salida: pathlib.Path | None) -> int:
    sys.path.insert(0, str(RAIZ / "scripts" / "dev"))
    rc = 0
    for nombre in AJENOS:
        modulo = importlib.import_module(nombre)
        malos = aplicabilidad(modulo.MUTANTES)
        tests = sorted({t for mu in modulo.MUTANTES for t in mu[3]})
        verde = modulo.correr(tests) == 0
        anotar(salida, f"AJENO {nombre} | mutantes {len(modulo.MUTANTES)} | no aplicables {malos or 0} | "
                       f"preflight {'VERDE' if verde else 'ROJO'} ({len(tests)} discriminantes)")
        rc = rc or (0 if verde and not malos else 1)
    return rc


def main() -> None:
    salida = pathlib.Path(sys.argv[sys.argv.index("--salida") + 1]) if "--salida" in sys.argv else None
    if "--aplicabilidad" in sys.argv:
        malos = aplicabilidad(MUTANTES)
        anotar(salida, f"APLICABILIDAD {len(MUTANTES) - len({m for m, _ in malos})}/{len(MUTANTES)} | {malos}")
        sys.exit(1 if malos else 0)
    if not os.getenv("GAPTO_TEST_DATABASE_URL"):
        sys.exit("Falta GAPTO_TEST_DATABASE_URL (base local desechable).")
    if os.getenv("GAPTO_OP8_CONCURRENCIA") != "1":
        sys.exit("Falta GAPTO_OP8_CONCURRENCIA=1: los discriminantes seriales se omitirian.")
    if recuperar_si_pendiente():
        sys.exit("Habia un mutante pendiente: restaurado y verificado. Resultado NO-PASS; relanzar.")
    if "--preflight-ajenos" in sys.argv:
        sys.exit(preflight_ajenos(salida))
    solo = None
    if "--solo" in sys.argv:
        solo = set(sys.argv[sys.argv.index("--solo") + 1].split(","))
    elegidos = [mu for mu in MUTANTES if solo is None or mu[0] in solo]
    preflight = sorted({t for mu in elegidos for t in mu[3]})
    if correr(preflight) != 0:
        sys.exit("PREFLIGHT ROJO: no se muta nada.")
    anotar(salida, f"PREFLIGHT VERDE ({len(preflight)} discriminantes)")
    veredictos = []
    for mid, desc, cambios, tests, equivalencia in elegidos:
        ficheros = sorted({c[0] for c in cambios})
        originales = {f: (RAIZ / f).read_bytes() for f in ficheros}
        textos = {f: b.decode("utf-8") for f, b in originales.items()}
        aplicable = True
        for f, texto, sustituto in cambios:
            if textos[f].count(texto) != 1:
                aplicable = False
                break
            textos[f] = textos[f].replace(texto, sustituto)
        if not aplicable:
            v = (mid, "NO_CLASIFICABLE", "transformacion no aplicable", desc)
            veredictos.append(v)
            anotar(salida, " | ".join(v))
            continue
        JOURNAL.write_text(json.dumps({"mutante": mid, "ficheros": [
            {"fichero": f, "original_hex": originales[f].hex(), "sha256": sha(originales[f])} for f in ficheros
        ]}), encoding="utf-8")
        resultado = "NO_CLASIFICABLE"
        try:
            for f in ficheros:
                (RAIZ / f).write_bytes(textos[f].encode("utf-8"))
            resultado = "MUERTO" if correr(tests) != 0 else "VIVO"
        finally:
            ok = True
            for f in ficheros:
                (RAIZ / f).write_bytes(originales[f])
                ok = ok and sha((RAIZ / f).read_bytes()) == sha(originales[f])
            JOURNAL.unlink(missing_ok=True)
        if resultado == "VIVO" and equivalencia:
            resultado = "EQUIVALENTE"
        nota = f"{desc} [equivalente: {equivalencia}]" if resultado == "EQUIVALENTE" else desc
        v = (mid, resultado if ok else "NO_CLASIFICABLE",
             ",".join(sorted({pathlib.Path(t.split("::")[0]).name for t in tests})), nota)
        veredictos.append(v)
        anotar(salida, " | ".join(v))
    muertos = sum(1 for v in veredictos if v[1] == "MUERTO")
    equivalentes = sum(1 for v in veredictos if v[1] == "EQUIVALENTE")
    anotar(salida, f"RESUMEN {muertos} muertos, {equivalentes} equivalentes documentados, "
                   f"{len(veredictos) - muertos - equivalentes} otros / {len(veredictos)}")
    sys.exit(0 if muertos + equivalentes == len(veredictos) else 1)


if __name__ == "__main__":
    main()
