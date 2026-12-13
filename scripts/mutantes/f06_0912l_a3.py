#!/usr/bin/env python3
# ============================================================
# GAPTO MOBILE 2027
# Fichero: f06_0912l_a3.py
# Ruta: scripts/mutantes/f06_0912l_a3.py
# Descripcion: Arnes VERSIONADO de mutantes de F06 0912L A3 (F06-06 Patrimonio y seccion E «Mis deudas»; mandato
#   7c343d8b…, contrato tanda A v0.2.2 §A3.2 bis y §A3.5). Un mutante por regla de exclusion y por guarda:
#   C-03 (subtotal / desconocido), frontera del ledger, naturaleza financiera del NOI (y su diferencia con un gasto
#   solo asociado), M-16, posicion de renta oculta, tarjeta no incluida, intereses solo pagados y con frontera,
#   W-E13 (pagadas intactas, orden de locks, reintento unico), W-E11 (limite 160 sin truncar, banco elegible) y
#   AJ-TA-14 (nombre automatico dentro de 160), y la foto REPEATABLE READ.
#   Motor identico al de f06_0912l_a1.py (sustitucion de texto EXACTO, journal durable fuera del repositorio,
#   restauracion verificada por SHA-256, veredictos MUERTO / MUERTO_POR_OTRO / VIVO / INVALIDO, PASS = control verde +
#   todos MUERTOS).
# Requisitos: GAPTO_TEST_DATABASE_URL (postgresql://, loopback) a una base DESECHABLE con la cadena hasta 0356;
#   --salida fuera del repositorio; nunca en paralelo con otra tirada de tests/api.
# Uso: python scripts/mutantes/f06_0912l_a3.py --salida C:/DEV/evidencia_0912L/A3/mutantes_<yyyyMMdd-HHmmss>
# Version: 0.1.0 (F06 0912L A3; mandato 7c343d8b…; contrato tanda A v0.2.2 §A3.5)
# Version: 0.2.0 (F06 S-AUD-1 fase 2 · B3 · W-E13, AJ-C33-10): mutantes nuevos M-A3-E13-SAVEPOINT (reintroduce el
#   SAVEPOINT posterior al 0P; oraculos test_391 y test_396[producto]) y M-A3-E13-LIMITE (reintento sin limite).
# Version: 0.3.0 (F06 S-AUD-1 fase 2 · B3 · O-E4-01, AJ-C33-11; decision 13p-3): mutantes M-A3-OE401-* (exposicion de
#   la posicion oculta, faltan[], componentes, recuento y causa especifica); M-A3-OCULTA suma test_411 como oraculo.
# Version: 0.4.0 (F06 S-AUD-1 fase 2 · B3 · STOP-B3-N1; decision 13q-1): M-A3-PERIODO-422 (la validacion del periodo
#   vuelve a salir como 500 INTERNO).
# Version: 0.5.0 (ENSAYO SAUD1 F5 · renumeracion de colisiones, AJ-C25-21): test_396 de B3 (W-E13 mecanismo) pasa a
#   test_414 en la rama de ensayo; solo cambia la ruta de T396 (nombre de la constante conservado). Oraculos y mutantes
#   sin cambios.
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
JOURNAL = pathlib.Path("C:/DEV/evidencia_0912L/A3/_journal_mutantes_a3.json")

V = "backend/app/patrimonio/vistas/"
COMUN, STOCKS, FLUJOS, FIN = V + "comun.py", V + "stocks.py", V + "flujos.py", V + "financiaciones.py"
E13 = "backend/app/patrimonio/cuenta_cargo.py"
E11 = "backend/app/patrimonio/financiacion_edicion.py"
ALTA = "backend/app/hipotecas/alta.py"
UDT = "backend/app/core/unidad_trabajo.py"
T = "tests/api/test_374_f06_06_pat_vistas.py::"
T391 = "tests/api/test_391_f06_saud1_b3_we13_reintento.py::"
T396 = "tests/api/test_414_f06_saud1_b3_we13_mecanismo.py::"
T397 = "tests/api/test_397_f06_saud1_b3_oe401_exposicion.py::"
T411 = "tests/api/test_411_f06_saud1_b3_f2_oe401_politica.py::"
TE_DEBEN = V + "te_deben.py"
RUTAS_V = V + "rutas.py"
T412 = "tests/api/test_412_f06_saud1_b3_f2_periodo_422.py::"


@dataclass(frozen=True)
class Mutante:
    ident: str
    invariante: str
    fichero: str
    viejo: str
    nuevo: str
    oraculos: tuple[str, ...]


CATALOGO: tuple[Mutante, ...] = (
    Mutante("M-A3-C03-CERO", "un componente desconocido cuenta como 0 conocido", COMUN,
            '    conocidos = [c for c in incluidos if c.estado == CONOCIDO and c.importe(base) is not None]',
            '    conocidos = [c for c in incluidos if c.estado in (CONOCIDO, DESCONOCIDO)]\n'
            '    for c in conocidos:\n        c.total = c.total if c.total is not None else CERO',
            (T + "test_c03_rot_tad_08_subtotal_conocido_parcial", T + "test_l_pat_a_sin_base_desconocido")),
    Mutante("M-A3-C03-VACIO", "universo vacio devuelve 0 en vez de DESCONOCIDO", COMUN,
            '        return {"estado": vacio, "importe": None, "motivos": [SIN_COMPONENTES], "faltan": [],',
            '        return {"estado": CONOCIDO, "importe": CERO, "motivos": [SIN_COMPONENTES], "faltan": [],',
            (T + "test_c03_sin_base_desconocido_nunca_cero",)),
    Mutante("M-A3-LEDGER", "saldo de cuenta sin la frontera de fecha_inicio_ledger (R-T6-04)", STOCKS,
            '"AND m.fecha_movimiento >= c.fecha_inicio_ledger AND m.fecha_movimiento <= %s), 0) "',
            '"AND m.fecha_movimiento <= %s), 0) "',
            (T + "test_l_pat_a_saldo_desde_fecha_inicio_ledger",)),
    Mutante("M-A3-ANTES-LEDGER", "antes del ledger la cuenta no se marca DESCONOCIDO", STOCKS,
            '    if d < fila[1]:\n        return c.DESCONOCIDO, None, c.ANTES_DEL_LEDGER',
            '    if False:\n        return c.DESCONOCIDO, None, c.ANTES_DEL_LEDGER',
            (T + "test_l_pat_a_saldo_desde_fecha_inicio_ledger",)),
    Mutante("M-A3-TARJETA", "la tarjeta suma al neto (09r-3)", STOCKS,
            "        if tipo == TIPO_TARJETA:", "        if False:",
            (T + "test_l_pat_a_tarjeta_no_incluida",)),
    Mutante("M-A3-PARTICIPACION-100", "participacion desconocida tratada como 100 %", STOCKS,
            "    if pct is None:\n        comp.estado, comp.total = c.DESCONOCIDO, None",
            "    if pct is None:\n        pct = c.CIEN\n    if False:\n        comp.estado, comp.total = c.DESCONOCIDO, None",
            (T + "test_l_pat_a_participacion_desconocida_nunca_100",)),
    Mutante("M-A3-M16", "sin eliminacion interna M-16 en Total", STOCKS,
            '            comp.detalle["eliminada_en_total"] = True', '            pass',
            (T + "test_l_pat_f_m16_elimina_en_total_solo_lo_nacido_de_la_vivienda",)),
    Mutante("M-A3-M16-NOMBRE", "M-16 elimina sin evidencia de origen (por contraparte)", STOCKS,
            "        if contraparte != yo and (ent or cts) and _nace_de(sesion, hechos, ent, cts):",
            "        if contraparte != yo and (ent or cts):",
            (T + "test_l_pat_f_m16_elimina_en_total_solo_lo_nacido_de_la_vivienda",)),
    Mutante("M-A3-OCULTA", "la posicion de renta oculta suma y el total parece exhaustivo", STOCKS,
            "        if not rentas_expuestas and _es_renta(sesion, hechos):",
            "        if False:",
            (T + "test_l_pat_f_posicion_de_renta_oculta_marca_no_exhaustivo",
             T411 + "test_l_pat_f_solo_no_exhaustivo_con_causa_generica")),
    # S-AUD-1 F2 · B3 · O-E4-01 (13p-3): sin id, nombre, referencias ni recuento; solo «no exhaustivo» generico
    Mutante("M-A3-OE401-EXPONE", "la posicion oculta vuelve a listarse con su id y nombre", STOCKS,
            "            componentes.append(c.no_expuesto(tipo))         # O-E4-01 (13p-3): solo marca «no exhaustivo»\n",
            "            comp.estado, comp.total, comp.motivos = c.NO_APLICA, None, [OCULTA_RENTAS]\n"
            "            componentes.append(comp)\n",
            (T397 + "test_sin_id_ni_nombre_de_la_posicion_oculta",
             T411 + "test_l_pat_a_sin_componente_ni_faltan_de_la_oculta")),
    Mutante("M-A3-OE401-FALTAN", "faltan[] lista la posicion oculta (anonimizada)", COMUN,
            "for c in faltan\n                       if not c.oculto],", "for c in faltan],",
            (T411 + "test_l_pat_f_solo_no_exhaustivo_con_causa_generica",
             T411 + "test_l_pat_a_sin_componente_ni_faltan_de_la_oculta")),
    Mutante("M-A3-OE401-COMPONENTES", "componentes de L-PAT-A lista la posicion oculta (anonimizada)", STOCKS,
            '"componentes": [x.json() for x in todos if not x.oculto]', '"componentes": [x.json() for x in todos]',
            (T411 + "test_l_pat_a_sin_componente_ni_faltan_de_la_oculta",)),
    Mutante("M-A3-OE401-RECUENTO", "L-PAT-F revela el recuento de ocultas", TE_DEBEN,
            '"motivos_no_exhaustivo": motivos_exh,\n', '"motivos_no_exhaustivo": motivos_exh, "ocultas": len(ocultas),\n',
            (T + "test_l_pat_f_posicion_de_renta_oculta_marca_no_exhaustivo",
             T411 + "test_el_recuento_de_ocultas_no_se_revela_en_ninguna_superficie")),
    Mutante("M-A3-OE401-CAUSA", "L-PAT-F dice que lo no expuesto son rentas", TE_DEBEN,
            "    motivos_exh = ([c.NO_EXPUESTOS] if ocultas else [])",
            "    motivos_exh = ([stocks.OCULTA_RENTAS] if ocultas else [])",
            (T + "test_l_pat_f_posicion_de_renta_oculta_marca_no_exhaustivo",
             T411 + "test_l_pat_f_solo_no_exhaustivo_con_causa_generica")),
    Mutante("M-A3-OE401-CAUSA-AGREGADO", "los agregados dicen que lo no expuesto son rentas", COMUN,
            "NO_APLICA, None, None, [NO_EXPUESTOS],", "NO_APLICA, None, None, [NO_EXPUESTOS, \"OCULTA_POR_EXPOSICION_DE_RENTAS\"],",
            (T411 + "test_l_pat_a_sin_componente_ni_faltan_de_la_oculta",)),
    Mutante("M-A3-PERIODO-422", "la validacion del periodo sale como 500 INTERNO (STOP-B3-N1)", RUTAS_V,
            "                if str(exc) in VALIDACION_PERIODO:", "                if False:",
            (T412 + "test_periodo_invalido_es_422_tipado",
             T412 + "test_series_37_meses_es_422_serie_demasiado_larga",
             T397 + "test_error_de_periodo_en_series_sin_la_posicion_oculta")),
    Mutante("M-A3-FIN-NAT", "un gasto solo ASOCIADO (RELACIONADO_CON) a la financiacion se excluye del NOI", FLUJOS,
            "                    WHERE x.tipo_relacion = 'AFECTA_A'\n",
            "                    WHERE x.tipo_relacion IN ('AFECTA_A', 'RELACIONADO_CON')\n",
            (T + "test_l_pat_b_noi_excluye_solo_la_naturaleza_financiera",)),
    Mutante("M-A3-FIN-EXCL", "el coste de naturaleza financiera entra en el NOI", FLUJOS,
            '        clave = "rentas" if tipo == "INGRESO" else ("financieros" if financiero else "gastos")',
            '        clave = "rentas" if tipo == "INGRESO" else "gastos"',
            (T + "test_l_pat_b_noi_excluye_solo_la_naturaleza_financiera",)),
    Mutante("M-A3-VARIAS", "un efecto de varias viviendas se imputa a la primera", FLUJOS,
            "        if len(set(destinos)) > 1:", "        if False:",
            (T + "test_l_pat_b_atribucion_no_disponible_parcial_y_varias_viviendas_sin_imputar",)),
    Mutante("M-A3-ATR-RELLENO", "atribucion NO_DISPONIBLE rellenada como 0 conocido", FLUJOS,
            '        if estado_atr == "NO_DISPONIBLE":\n            self.mia_desconocida = True',
            '        if False:\n            self.mia_desconocida = True',
            (T + "test_l_pat_b_atribucion_no_disponible_parcial_y_varias_viviendas_sin_imputar",)),
    Mutante("M-A3-INT-HISTORIA", "intereses 12 m construye un 0 con historia incompleta", FIN,
            "    base_desconocida = seguimiento is None or (motivos and n == 0)",
            "    base_desconocida = seguimiento is None",
            (T + "test_l_fin_historia_incompleta_en_la_ventana_no_construye_cero",)),
    Mutante("M-A3-INT-PARTICIPACION", "intereses 12 m: mi parte al 100 % (sin participacion a la fecha del pago)", FIN,
            "            mia += interes * pct / c.CIEN", "            mia += interes",
            (T + "test_l_fin_intereses_12m_pagados_frente_al_plan",)),
    Mutante("M-A3-E13-PAGADAS", "W-E13 cambia la cuenta de una cuota pagada", E13,
            '    if estado == "REALIZADA":\n        return PAGADA',
            '    if estado == "REALIZADA":\n        return None',
            (T + "test_w_e13_no_toca_las_pagadas_y_sin_posicion_por_reparto",)),
    Mutante("M-A3-E13-ORDEN", "W-E13 bloquea la financiacion antes que las cuentas", E13,
            "    _bloquear_cuentas(sesion, cuentas)\n    sesion.uno(\"SELECT id FROM gapto.cuenta_capacidades",
            "    sesion.uno(\"SELECT 1 FROM gapto.entidades e JOIN gapto.financiaciones f ON f.entidad_id = e.id WHERE e.id = %s FOR NO KEY UPDATE OF e\", (fid,))\n    _bloquear_cuentas(sesion, cuentas)\n    sesion.uno(\"SELECT id FROM gapto.cuenta_capacidades",
            (T + "test_w_e13_orden_de_locks_cuentas_antes_que_financiacion",)),
    Mutante("M-A3-E13-RELECTURA", "W-E13 sin la relectura de las cuentas tras bloquear la financiacion", E13,
            "    if {f[4] for f in releidas if f[2] is not None and f[4] is not None} - cuentas:",
            "    if False:",
            (T + "test_w_e13_cambio_concurrente_del_calendario",)),
    # S-AUD-1 F2 · B3 · W-E13 (AJ-C33-10): el reintento es ROLLBACK de la UdT + transaccion nueva, y uno solo
    Mutante("M-A3-E13-SAVEPOINT", "W-E13 reintenta con un SAVEPOINT posterior al 0P (no ROLLBACK completo)", E13,
            "    try:\n        bloqueo = _bloqueo(sesion, financiacion_id, desde_cuota, cuenta_id)\n"
            "    except _CambioConcurrente:\n"
            "        if sesion.intento == 1:                                 # ROLLBACK de la UdT y transaccion nueva (unico)\n"
            "            raise ReintentoTransaccionCompleta() from None\n"
            "        return Rechazo(CAMBIO_CONCURRENTE)\n",
            "    bloqueo = None\n    for intento in (1, 2):\n        try:\n"
            "            with sesion.conexion.transaction():\n"
            "                bloqueo = _bloqueo(sesion, financiacion_id, desde_cuota, cuenta_id)\n"
            "            break\n        except _CambioConcurrente:\n            if intento == 2:\n"
            "                return Rechazo(CAMBIO_CONCURRENTE)\n",
            (T391 + "test_h09a_cuenta_nueva_que_aparece_reintento_con_exito_en_transaccion_nueva",
             T391 + "test_h09a_segundo_cambio_se_rechaza_sin_efectos_y_en_transaccion_nueva",
             T396 + "test_we13_0p_se_libera_entre_intentos_y_se_readquiere[producto]",
             T396 + "test_we13_efecto_del_primer_intento_no_sobrevive_al_reintento[producto]")),
    Mutante("M-A3-E13-LIMITE", "W-E13 reintenta sin limite propio (mas de un reintento)", E13,
            "        if sesion.intento == 1:                                 # ROLLBACK de la UdT",
            "        if True:                                                # ROLLBACK de la UdT",
            (T391 + "test_h09a_segundo_cambio_se_rechaza_sin_efectos_y_en_transaccion_nueva",
             T + "test_w_e13_cambio_concurrente_del_calendario")),
    Mutante("M-A3-E13-VALIDEZ", "W-E13 sin la validez de la cuenta nueva en la fecha", E13,
            "    if invalidas:\n        return Rechazo(CUENTA_NO_VALIDA",
            "    if False:\n        return Rechazo(CUENTA_NO_VALIDA",
            (T + "test_w_e13_serie_frente_a_pago_cierre_y_capacidad",)),
    Mutante("M-A3-E11-TRUNCA", "W-E11 trunca en silencio un nombre largo", E11,
            "    if len(visible) > LONGITUD_MAXIMA:\n        return Rechazo(NOMBRE_DEMASIADO_LARGO",
            "    visible = visible[:LONGITUD_MAXIMA]\n    if False:\n        return Rechazo(NOMBRE_DEMASIADO_LARGO",
            (T + "test_w_e11_limite_160",)),
    Mutante("M-A3-E11-ROL", "W-E11 acepta un banco sin rol financiero", E11,
            "                  (tercero_id, list(ROLES_FINANCIADOR))) is None:",
            "                  (tercero_id, list(ROLES_FINANCIADOR))) is None and False:",
            (T + "test_w_e11_banco_elegible_por_rol_y_no_elegible",)),
    Mutante("M-A3-NOMBRE-AUTO", "AJ-TA-14 revertido: nombre automatico cortado a 200", ALTA,
            "                    (pl.financiacion_id, nombre_automatico(nombre_propiedad)))",
            "                    (pl.financiacion_id, f\"Hipoteca · {nombre_propiedad}\"[:200]))",
            (T + "test_aj_ta_14_alta_con_propiedad_de_160_caracteres",)),
    Mutante("M-A3-FOTO", "la pantalla no se lee en una foto REPEATABLE READ", UDT,
            '                            conexion.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")',
            '                            conexion.execute("SET TRANSACTION READ ONLY")',
            (T + "test_resumen_en_una_foto_repeatable_read",)),
)


# ------------------------------------------------------------------ utilidades durables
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
    """Journal pendiente: restaura cada fichero a sus bytes originales y verifica el SHA-256."""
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
    """Ejecuta los nodos y devuelve (rc, {nodo_junit: estado}). Los nodos de tests/api se lanzan con su rootdir."""
    estados: dict[str, str] = {}
    rc_total = 0
    for grupo in ("tests/api/", "tests/backend/", "tests/database/"):
        sel = [n for n in nodos if n.startswith(grupo)]
        if not sel:
            continue
        x = xml.with_name(xml.stem + "_" + grupo.split("/")[1] + ".xml")
        cmd = [sys.executable, "-m", "pytest", *sel, "-q", "-p", "no:cacheprovider", f"--junitxml={x}",
               f"--basetemp={tmp / ('bt_' + grupo.split('/')[1])}"]
        if grupo == "tests/api/":
            cmd.append("--rootdir=tests/api")
        env = dict(os.environ, TMP=str(tmp), TEMP=str(tmp))
        env.pop("PGPASSWORD", None)
        r = subprocess.run(cmd, cwd=RAIZ, env=env, timeout=TIMEOUT_PYTEST, capture_output=True, text=True)
        rc_total = rc_total or r.returncode
        (x.with_suffix(".log")).write_text(r.stdout[-20000:] + "\n" + r.stderr[-5000:], encoding="utf-8")
        if x.exists():
            for tc in ET.parse(x).getroot().iter("testcase"):
                nombre = tc.get("name")
                estado = "ok"
                for hijo in tc:
                    if hijo.tag in ("failure", "error"):
                        estado = "falla"
                    elif hijo.tag == "skipped":
                        estado = "saltado"
                estados[nombre] = estado
    return rc_total, estados


def nombre_junit(nodo: str) -> str:
    return nodo.split("::")[-1]


def estado_de(est: dict[str, str], declarado: str) -> str | None:
    """Estado de un oraculo declarado; sin parametros cubre todas sus variantes (p. ej. [flag_off] y [flag_on])."""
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
    ficheros = sorted({m.fichero for m in catalogo})
    aprobados = {rel: sha((RAIZ / rel).read_bytes()) for rel in ficheros}
    veredictos = salida / "veredictos.jsonl"
    anexar(veredictos, {"evento": "inicio", "ts": time.strftime("%Y-%m-%d %H:%M:%S %z"), "aprobados": aprobados,
                        "mutantes": [m.ident for m in catalogo]})
    # preflight: patrones aplicables (una sola vez) y control sin mutacion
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
        if sha(original) != aprobados[m.fichero]:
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
            if sha(ruta.read_bytes()) != aprobados[m.fichero]:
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
    paso = all(v == "MUERTO" for v in resultado)
    anexar(veredictos, {"evento": "fin", "ts": time.strftime("%Y-%m-%d %H:%M:%S %z"),
                        "resumen": f"{resultado.count('MUERTO')}/{len(resultado)} MUERTOS", "pass": paso})
    print(("PASS" if paso else "NO-PASS") + f": {resultado.count('MUERTO')}/{len(resultado)} MUERTOS")
    return 0 if paso else 1


if __name__ == "__main__":
    sys.exit(main())
