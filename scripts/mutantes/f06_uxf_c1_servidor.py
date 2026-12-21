#!/usr/bin/env python3
# ============================================================
# GAPTO MOBILE 2027
# Fichero: f06_uxf_c1_servidor.py
# Ruta: scripts/mutantes/f06_uxf_c1_servidor.py
# Descripcion: Arnes VERSIONADO de mutantes de SERVIDOR de F06 TU-F06 B7 · UXF C1 · P11 (contrato C1 v0.9 §9, §15,
#   §18.2, §19, §20, §21; mandato C1 v1.1 d486a049…). Mutantes sobre hipotecas/boton_cuota.py,
#   previsiones/lecturas.py, api/dto_prevision.py y (solo mutando, nunca modificando) api/app.py `_ampliar_rentas`,
#   con oraculos declarados de tests/api/test_380 y su CAUSA (texto que debe aparecer en el fallo).
#   Cada mutante es una sustitucion de texto EXACTO (una sola aparicion o INVALIDO); un mutante COMPUESTO anade
#   sustituciones en el mismo fichero (`extra`), cada una tambien de aparicion unica. Veredictos: MUERTO (falla un
#   oraculo declarado CON su causa), MUERTO_SIN_CAUSA, MUERTO_POR_OTRO, VIVO, INVALIDO. Un fallo de preflight o de
#   carga no es una muerte (D-181, D-192, D-193). Declarados sin ejecucion en NO_EJECUTABLES (no cuentan).
#   PASS = preflight verde (ficheros sin cambios desde el arranque; control SIN mutacion verde) + todos MUERTOS.
#   Guardas D-181/D-192: journal JSON durable FUERA del repo antes de tocar un byte; journal pendiente al arrancar ->
#   restaura, verifica SHA-256 y aborta con NO-PASS; restauracion verificada tras cada mutante; veredictos JSONL.
# Requisitos: GAPTO_TEST_DATABASE_URL (postgresql://, loopback) a una base DESECHABLE; --salida fuera del repo;
#   tests/api SOLO bajo el cerrojo AD-05 (lo toma quien invoca el arnes).
# Uso: python scripts/mutantes/f06_uxf_c1_servidor.py --salida C:/DEV/evidencia_uxf_c1/mut/servidor_<ts> [--solo ...]
# Version: 0.1.0 (F06 TU-F06 B7 · UXF C1 · P11; mandato C1 v1.1)
# Version: 0.2.0 (F06 1221 LPATF · T-I7-02 (b); reanclaje de arnes, sin tocar el servidor): KO-SWIPE movio la multiplicidad de
#   `n_hips != 1` (boton_cuota.py) a `multiplicidad.clasificar` (solo ACTIVAS). M-C1-39 (INVALIDO: el patron ya no existia y su
#   oraculo `test_t_c1_39b_c_varias_hipotecas_no_habilita` tampoco) pasa a quitar la rama `multiplicidad.clasificar(...)` de
#   `evaluar`, con el oraculo vigente `test_t_c1_39b_varias_hipotecas_activas_no_habilita`. M-C1-40 (mismo origen: SQL y
#   oraculo desaparecidos) se reanclo a su equivalente vigente: contar tambien las CERRADAS en `COLUMNAS_DETALLE`
#   (multiplicidad.py), oraculo `test_t_c1_39c_...` (las cerradas no cuentan). Resto del catalogo sin cambios.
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
JOURNAL = pathlib.Path("C:/DEV/evidencia_uxf_c1/mut/_journal_servidor.json")
BOTON = "backend/app/hipotecas/boton_cuota.py"
MULT = "backend/app/hipotecas/multiplicidad.py"
LECT = "backend/app/previsiones/lecturas.py"
APP = "backend/app/api/app.py"
T = "tests/api/test_380_f06_uxf_c1_detalle_cuota.py::"
ST = "assert 503 == 200"      # el DTO deja de validar (ResponseValidationError -> 503): la asercion de status


@dataclass(frozen=True)
class Mutante:
    ident: str
    invariante: str
    fichero: str
    viejo: str
    nuevo: str
    oraculos: tuple[str, ...]
    causa: str
    extra: tuple[tuple[str, str], ...] = ()   # sustituciones adicionales en el MISMO fichero (mutante compuesto)


CATALOGO: tuple[Mutante, ...] = (
    Mutante("M-C1-01a", "una de las seis acciones genericas pasa a disponible en la cuota", LECT,
            "        return {k: {**_accion(False, MOTIVO_PREVISION_DE_CUOTA), \"codigo\": CODIGO_PREVISION_DE_CUOTA}\n"
            "                for k in _ACCIONES}",
            "        return {k: {**_accion(k == \"registrar\", MOTIVO_PREVISION_DE_CUOTA), \"codigo\": CODIGO_PREVISION_DE_CUOTA}\n"
            "                for k in _ACCIONES}",
            (T + "test_r1_r11_seis_acciones_intactas_y_dto_completo_de_cuota",), "registrar"),
    Mutante("M-C1-01b", "otro codigo en las seis acciones", LECT,
            'CODIGO_PREVISION_DE_CUOTA = "PREVISION_DE_CUOTA"', 'CODIGO_PREVISION_DE_CUOTA = "PREVISION_CUOTA"',
            (T + "test_r1_r11_seis_acciones_intactas_y_dto_completo_de_cuota",), "PREVISION_CUOTA"),
    Mutante("M-C1-01c", "otro texto en las seis acciones", LECT,
            '"se paga desde la financiación, no desde aquí.")', '"se paga desde la financiación.")',
            (T + "test_r1_r11_seis_acciones_intactas_y_dto_completo_de_cuota",), "se paga desde la financiaci"),
    Mutante("M-C1-02", "pagar_cuota y cuota_ref tambien en la ordinaria", LECT,
            "    return _cola_detalle(sesion, prevision_id, fila, derivado, vinculos,\n"
            "                         acciones(fila, derivado, de_cuota=False))",
            "    return {**_cola_detalle(sesion, prevision_id, fila, derivado, vinculos,\n"
            "                         {**acciones(fila, derivado, de_cuota=False), \"pagar_cuota\": {\"disponible\": False, "
            "\"motivo\": \"x\", \"codigo\": \"x\"}}), \"cuota_ref\": None}",
            (T + "test_r2_r11_t_c1_40e_ordinaria_igual_que_antes_de_c1",), "cuota_ref"),
    Mutante("M-C1-04c", "el servidor toma la primera fila de cuota Y la identidad deja de exigir una sola fila "
            "(las dos guardas redundantes de M-C1-04 y M-C1-04b a la vez)", BOTON,
            '"uno AS (SELECT * FROM cq WHERE (SELECT count(*) FROM cq) = 1), "',
            '"uno AS (SELECT * FROM cq ORDER BY numero_cuota LIMIT 1), "',
            (T + "test_r3_dos_filas_de_cuota_para_la_misma_prevision",), "cuota_ref",
            extra=(('    if n_filas == 1 and fid is not None and tipo == "HIPOTECA" and n_props == 1 and propiedad is not None:',
                    '    if fid is not None and tipo == "HIPOTECA" and n_props == 1 and propiedad is not None:'),)),
    Mutante("M-C1-05", "D14 con = ABIERTA en lugar de IS DISTINCT FROM REALIZADA", BOTON,
            "WHERE pp.estado IS DISTINCT FROM 'REALIZADA' ORDER BY", "WHERE pp.estado = 'ABIERTA' ORDER BY",
            (T + "test_r4_d14_anterior_no_realizada",), "CUOTA_ANTERIOR_PENDIENTE"),
    Mutante("M-C1-12", "D14 con INNER JOIN (la cuota sin prevision deja de contar)", BOTON,
            "ON q.financiacion_entidad_id = fin.fid LEFT JOIN gapto.previsiones pp",
            "ON q.financiacion_entidad_id = fin.fid JOIN gapto.previsiones pp",
            (T + "test_r4_d14_anterior_no_realizada[SIN_PREVISION]",), "CUOTA_ANTERIOR_PENDIENTE"),
    Mutante("M-C1-06a", "el boton exige vencimiento <= hoy (condicion del gesto)", BOTON,
            "    elif primera is None or primera != numero:",
            "    elif primera is None or primera != numero or vencimiento > hoy:",
            (T + "test_r5_boton_disponible_con_vencimiento_futuro_y_sin_gesto",), "disponible"),
    Mutante("M-C1-06b", "el boton exige cuenta de cargo (condicion del gesto)", LECT,
            '    ref, pagar = boton_cuota.evaluar(foto, fila["estado"], hoy)',
            '    ref, pagar = boton_cuota.evaluar(foto, fila["estado"], hoy)\n'
            '    if fila["cuenta_salida"] is None:\n'
            '        pagar = {"disponible": False, "motivo": "x", "codigo": "x"}',
            (T + "test_r5_boton_disponible_sin_cuenta_de_cargo_y_sin_gesto",), "disponible"),
    Mutante("M-C1-NA", "sin la guarda de financiacion ACTIVA", BOTON,
            '    elif estado_fin != "ACTIVA" or not apertura:', '    elif not apertura:',
            (T + "test_financiacion_no_activa_o_legacy[cerrada]",), "HIPOTECA_NO_ADMITE_PAGOS"),
    Mutante("M-C1-LG", "sin la guarda de apertura conocida (legacy)", BOTON,
            '    elif estado_fin != "ACTIVA" or not apertura:', '    elif estado_fin != "ACTIVA":',
            (T + "test_financiacion_no_activa_o_legacy[legacy]",), "HIPOTECA_NO_ADMITE_PAGOS"),
    Mutante("M-C1-14", "clasificacion separada de la identidad y la disponibilidad (dos sentencias)", LECT,
            '    ref, pagar = boton_cuota.evaluar(foto, fila["estado"], hoy)',
            '    ref, pagar = boton_cuota.evaluar(boton_cuota.instantanea(sesion, _COLUMNAS, prevision_id), '
            'fila["estado"], hoy)',
            (T + "test_r40_t_c1_35_una_instantanea_para_clasificacion_identidad_y_disponibilidad",), "assert"),
    Mutante("M-C1-15", "falta vencimiento_cuota en cuota_ref", BOTON,
            '"vencimiento_cuota": vencimiento,\n', '\n',
            (T + "test_r1_r11_seis_acciones_intactas_y_dto_completo_de_cuota",), ST),
    Mutante("M-C1-27b", "la clasificacion solo se aplica a HIPOTECA", BOTON,
            "    return fila[N_BASE] > 0\n", '    return fila[N_BASE] > 0 and fila[N_BASE + 4] == "HIPOTECA"\n',
            (T + "test_r31_t_c1_29_cuota_de_financiacion_no_hipoteca",), "cuota_ref"),
    Mutante("M-C1-28", "«venció el» con una fecha futura o de hoy", BOTON,
            '    verbo = "venció" if vencimiento < hoy else "vence"', '    verbo = "venció"',
            (T + "test_r32_t_c1_30_vence_o_vencio_segun_hoy",), "vence el"),
    Mutante("M-C1-29", "la cuota terminal ofrece el pago", BOTON,
            '    if estado_prevision != "ABIERTA":\n        accion = no(MOTIVO_TERMINAL, CODIGO_TERMINAL)\n    elif ref is None:',
            '    if False:\n        accion = no(MOTIVO_TERMINAL, CODIGO_TERMINAL)\n    elif ref is None:',
            (T + "test_r33_terminal_realizada_con_realidad_y_vinculo_del_hecho",), "PREVISION_TERMINAL"),
    Mutante("M-C1-32", "vinculos activos de una lectura separada de la fila", LECT,
            "    salida = _cola_detalle(sesion, prevision_id, fila, derivado, boton_cuota.vinculos(foto, _texto),",
            "    salida = _cola_detalle(sesion, prevision_id, fila, derivado, [\n"
            "        {\"vinculo_id\": v[0], \"hecho_id\": v[1], \"importe_asignado\": _texto(v[2]), \"fecha_hecho\": v[3],\n"
            "         \"concepto\": v[4], \"importe_total\": _texto(v[5])} for v in sesion.conexion.cursor().execute(\n"
            "            \"SELECT pv.id, pv.hecho_id, pv.importe_asignado, h.fecha_hecho, h.concepto, h.importe_total \"\n"
            "            \"FROM gapto.prevision_hechos pv JOIN gapto.hechos_financieros h ON h.id = pv.hecho_id \"\n"
            "            \"WHERE pv.prevision_id = %s AND h.estado = 'ACTIVO' ORDER BY h.fecha_hecho, pv.id\",\n"
            "            (prevision_id,)).fetchall()],",
            (T + "test_r35_t_c1_34_estado_y_vinculos_de_la_misma_instantanea",), "assert"),
    Mutante("M-C1-36", "la ambiguedad gana a la terminalidad", BOTON,
            '    if estado_prevision != "ABIERTA":\n        accion = no(MOTIVO_TERMINAL, CODIGO_TERMINAL)\n    elif ref is None:\n'
            '        accion = no(MOTIVO_SIN_IDENTIDAD, CODIGO_SIN_IDENTIDAD)\n',
            '    if ref is None:\n        accion = no(MOTIVO_SIN_IDENTIDAD, CODIGO_SIN_IDENTIDAD)\n'
            '    elif estado_prevision != "ABIERTA":\n        accion = no(MOTIVO_TERMINAL, CODIGO_TERMINAL)\n',
            (T + "test_t_c1_36_terminal_y_ambigua_es_terminal",), "PREVISION_TERMINAL"),
    Mutante("M-C1-39", "sin la guarda de multiplicidad", BOTON,
            "    elif (mult := multiplicidad.clasificar(n_activas, unica_activa, fid, n_cerradas, n_hips, estado_fin)) not in (\n"
            "            None, multiplicidad.ABSTENCION):\n"
            "        accion = no(MOTIVO_SIN_IDENTIDAD, mult)   # VARIAS_HIPOTECAS o IDENTIDAD_NO_ACREDITADA (§1.4 paso 3)\n", "",
            (T + "test_t_c1_39b_varias_hipotecas_activas_no_habilita",), "VARIAS_HIPOTECAS"),
    Mutante("M-C1-40", "multiplicidad contando tambien las cerradas (KO-SWIPE: solo cuentan las ACTIVAS)", MULT,
            "\"(SELECT count(*) FROM acts WHERE est = 'ACTIVA'), (SELECT min(hid::text) FROM acts WHERE est = 'ACTIVA'), \"",
            "\"(SELECT count(*) FROM acts), (SELECT min(hid::text) FROM acts WHERE est = 'ACTIVA'), \"",
            (T + "test_t_c1_39c_activa_y_cerrada_multiplicidad_conforme_solo_activas",), "VARIAS_HIPOTECAS"),
    Mutante("M-C1-45", "se quita el apagado de las acciones de la renta (_ampliar_rentas)", APP,
            "                if detalle and isinstance(f.get(\"acciones\"), dict):",
            "                if False and detalle and isinstance(f.get(\"acciones\"), dict):",
            (T + "test_t_c1_40b_la_renta_no_ofrece_pagar_cuota",), "PREVISION_DE_RENTA"),
)

NO_EJECUTABLES = {
    "M-C1-04": ("EQUIVALENTE_POR_GUARDA_REDUNDANTE",
                "Tomar la primera fila en la CTE `uno` no cambia ningun resultado observable: con dos o mas filas "
                "la identidad sigue exigiendo `n_filas == 1` en Python (recuento independiente de `cq`), asi que "
                "`cuota_ref` es nulo igual. Medido en t5 (VIVO). Se cuenta con el compuesto M-C1-04c."),
    "M-C1-04b": ("EQUIVALENTE_POR_GUARDA_REDUNDANTE",
                 "Quitar `n_filas == 1` en Python no cambia nada mientras la CTE `uno` siga vacia con dos o mas "
                 "filas (`fid` nulo). Medido en t5 (VIVO). Se cuenta con el compuesto M-C1-04c."),
    "M-C1-41": ("INALCANZABLE_EN_SERVIDOR",
                "Cardinalidad desconocida aceptada: con `cuota_ref` no nulo la propia financiacion HIPOTECA esta "
                "GARANTIZADA_POR la unica propiedad, asi que el recuento de hipotecas es >= 1 en la misma "
                "instantanea; `n_hips != 1` y `n_hips > 1` no se distinguen en ningun estado alcanzable. La guarda "
                "de cardinalidad desconocida vive en el cliente (T-C1-39e, arnes de cliente)."),
    "M-C1-42": ("FUSIONADO_CON_M-C1-39",
                "Confiar en LIMIT 1 sin acreditar identidad: en el servidor es la misma expresion que la guarda de "
                "multiplicidad (sin recuento de identidades distintas no hay comprobacion); se cuenta UNA muerte "
                "(M-C1-39). En el cliente, M-C1-42 es el arnes de cliente (fila unica de L-HIP)."),
    "M-C1-35": ("FUSIONADO_CON_M-C1-14",
                "§15 R8c y §20.2: dos sentencias para clasificacion/identidad/disponibilidad es la misma mutacion "
                "en el codigo; se cuenta una sola muerte (M-C1-14 por T-C1-35)."),
}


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
    aprobados = {rel: sha((RAIZ / rel).read_bytes()) for rel in sorted({m.fichero for m in catalogo})}
    veredictos = salida / "veredictos.jsonl"
    anexar(veredictos, {"evento": "inicio", "ts": time.strftime("%Y-%m-%d %H:%M:%S %z"), "aprobados": aprobados,
                        "mutantes": [m.ident for m in catalogo]})
    for ident, (clase, motivo) in NO_EJECUTABLES.items():
        if not args.solo or ident in args.solo:
            anexar(veredictos, {"mutante": ident, "veredicto": clase, "motivo": motivo, "cuenta_como_muerto": False})
    for m in catalogo:
        texto = (RAIZ / m.fichero).read_bytes().decode("utf-8")
        for viejo, _ in ((m.viejo, m.nuevo), *m.extra):
            n = texto.count(viejo)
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
        t0 = time.time()
        ruta = RAIZ / m.fichero
        original = ruta.read_bytes()
        if sha(original) != aprobados[m.fichero]:
            print(f"NO-PASS: {m.fichero} cambio durante la tirada")
            return 1
        escribir_durable(JOURNAL, json.dumps({"mutante": m.ident, "ficheros": {m.fichero: {
            "sha256": sha(original), "bytes": base64.b64encode(original).decode()}}}).encode())
        try:
            mutado = original.decode("utf-8")
            for viejo, nuevo in ((m.viejo, m.nuevo), *m.extra):
                mutado = mutado.replace(viejo, nuevo, 1)
            ruta.write_bytes(mutado.encode("utf-8"))
            rc, est = pytest_lote(list(m.oraculos), salida / f"{m.ident}.xml", tmp)
        finally:
            ruta.write_bytes(original)
            if sha(ruta.read_bytes()) != aprobados[m.fichero]:
                print(f"NO-PASS: restauracion no verificada de {m.fichero}")
                return 1
            JOURNAL.unlink()
        declarados = [nombre_junit(o) for o in m.oraculos]
        if con_causa(declarados, est, m.causa):
            v = "MUERTO"
        elif any(estado_de(est, d) == "falla" for d in declarados):
            v = "MUERTO_SIN_CAUSA"
        elif rc != 0:
            v = "MUERTO_POR_OTRO"
        else:
            v = "VIVO"
        resultado.append(v)
        anexar(veredictos, {"mutante": m.ident, "invariante": m.invariante, "fichero": m.fichero, "veredicto": v,
                            "causa": m.causa, "rc": rc, "oraculos": {d: estado_de(est, d) for d in declarados},
                            "fallos": {k: t[:600] for k, t in TEXTOS.items()}, "segundos": round(time.time() - t0, 1)})
        print(f"{m.ident}: {v}", flush=True)
    paso = all(v == "MUERTO" for v in resultado)
    anexar(veredictos, {"evento": "fin", "ts": time.strftime("%Y-%m-%d %H:%M:%S %z"),
                        "resumen": f"{resultado.count('MUERTO')}/{len(resultado)} MUERTOS", "pass": paso})
    print(("PASS" if paso else "NO-PASS") + f": {resultado.count('MUERTO')}/{len(resultado)} MUERTOS")
    return 0 if paso else 1


if __name__ == "__main__":
    sys.exit(main())
