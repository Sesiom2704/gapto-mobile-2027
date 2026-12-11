#!/usr/bin/env python3
# ============================================================
# GAPTO MOBILE 2027
# Fichero: f06_0912n_p1_liquidez.py
# Ruta: scripts/mutantes/f06_0912n_p1_liquidez.py
# Descripcion: Arnes VERSIONADO de mutantes de F06 TU-F06 B6 · 0912N paso 1 (enmienda nominal B2 v1.2 E-5,
#   AJ-B2-20-05 y AJ-D21-02..05; mandato 44c786f8…). Mutantes M-LIQ-01..14 sobre `_liquidez_atribuible`,
#   `LiquidezAtribuible` y `_respuesta` (backend/app/patrimonio/compra.py), cada uno con sus oraculos declarados de
#   tests/api/test_378 y su CAUSA (texto que debe aparecer en el fallo del oraculo declarado).
#   Cada mutante es una sustitucion de texto EXACTO (el texto viejo aparece UNA vez o el mutante es INVALIDO).
#   Veredictos: MUERTO (falla un oraculo declarado CON su causa), MUERTO_SIN_CAUSA, MUERTO_POR_OTRO, VIVO, INVALIDO.
#   Un fallo de preflight, una base mal montada o una excepcion ajena al discriminante NO es un mutante muerto.
#   Declarados sin ejecucion (no cuentan como muertos; ver NO_EJECUTABLES): M-LIQ-07 NO_REPRESENTABLE, M-LIQ-08
#   INAPLICABLE y M-CUE-14-COALESCE EQUIVALENTE.
#   PASS = preflight verde (ficheros objetivo sin cambios desde el arranque; control SIN mutacion con todos los
#   oraculos verdes y sin saltos) + todos MUERTOS.
#   Guardas D-181/D-192: E/S byte a byte; journal JSON durable (fsync + os.replace) FUERA del repositorio ANTES de tocar
#   el primer byte; journal pendiente al arrancar -> restaura, verifica SHA-256 y aborta con NO-PASS; restauracion
#   verificada tras cada mutante; veredictos a disco (JSONL con fsync) en --salida; base de pruebas en loopback.
# Requisitos:
#   - GAPTO_TEST_DATABASE_URL (postgresql://, loopback) a una base DESECHABLE con la cadena del HEAD.
#   - --salida fuera del repositorio. tests/api se lanza SOLO bajo el cerrojo AD-05 (lo toma quien invoca el arnes).
# Uso:
#   python scripts/mutantes/f06_0912n_p1_liquidez.py --salida C:/DEV/evidencia_0912N/p1_impl/mutantes_<ts>
#     [--solo M-LIQ-01 ...]
# Version: 0.1.0 (F06 TU-F06 B6 · 0912N paso 1 · mandato 44c786f8…)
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
JOURNAL = pathlib.Path("C:/DEV/evidencia_0912N/p1_impl/_journal_mutantes_p1.json")
COMPRA = "backend/app/patrimonio/compra.py"
T378 = "tests/api/test_378_f06_0912n_p1_liquidez_atribuible.py::"
VALOR = "_par(j) =="              # causa de los oraculos de valor (la asercion del par)
ERROR = "_es_invariante("         # causa de los oraculos de error E-2c en el servicio
NO_LANZA = "DID NOT RAISE"        # causa de los oraculos que esperan una excepcion


@dataclass(frozen=True)
class Mutante:
    ident: str
    invariante: str
    viejo: str
    nuevo: str
    oraculos: tuple[str, ...]
    causa: str
    fichero: str = COMPRA


SQL_SELF = ('    "coalesce(sum(cp.porcentaje) FILTER (WHERE a.id IS NOT NULL AND a.owner_user_id = c.owner_user_id "\n'
            '    "AND a.tercero_id IS NULL), 0), "\n'
            '    "count(cp.id) FILTER (WHERE a.id IS NOT NULL AND a.owner_user_id = c.owner_user_id AND a.tercero_id IS NULL), "\n'
            '    "count(cp.id) FILTER (WHERE a.id IS NULL OR a.owner_user_id IS DISTINCT FROM c.owner_user_id) "\n')
SQL_INCOHERENTE = '    "count(cp.id) FILTER (WHERE a.id IS NULL OR a.owner_user_id IS DISTINCT FROM c.owner_user_id) "\n'
VIGENCIA = ('    "LEFT JOIN gapto.cuenta_participaciones cp ON cp.cuenta_id = m.cuenta_id AND cp.vigente_desde <= m.fecha "\n'
            '    "AND (cp.vigente_hasta IS NULL OR cp.vigente_hasta >= m.fecha) "\n')
UNA_SENTENCIA = ("    with sesion.conexion.cursor() as cur:                                               # UNA sentencia (E-2b)\n"
                 "        cur.execute(_REPARTOS_DE_SALIDAS, ([c for c, _, _ in movimientos], [f for _, f, _ in movimientos]))\n"
                 "        filas = {f[0]: f[1:] for f in cur.fetchall()}\n")
PRECEDENCIA = ("    if invalida:\n"
               "        raise ErrorMotor(CodigoError.VIOLACION_INVARIANTE_FISICA,\n"
               "                         \"Reparto de cuenta materialmente invalido en la fecha de una salida de la compra.\")\n"
               "    if desconocida:\n"
               "        return LiquidezAtribuible(None, SIN_REPARTO_EN_FECHA)\n")
BUCLE = "    for orden, (_, _, importe) in enumerate(movimientos, start=1):\n"
FECHAS = ("test_t_liq_07_fronteras_de_vigencia[2026-02-20--201000.00]",
          "test_t_liq_07_fronteras_de_vigencia[2026-03-01--201000.00]")

CATALOGO: tuple[Mutante, ...] = (
    Mutante("M-LIQ-01", "sin reparto -> cero (coalesce o equivalente)",
            "        elif not vigentes:\n            desconocida = True\n",
            "        elif not vigentes:\n            pass\n",
            (T378 + "test_t_liq_02_t_cue_14a_salida_sin_reparto_es_desconocida",), VALOR),
    Mutante("M-LIQ-02", "omite los desconocidos y devuelve un total parcial",
            "    if desconocida:\n        return LiquidezAtribuible(None, SIN_REPARTO_EN_FECHA)\n",
            "    if False:\n        return LiquidezAtribuible(None, SIN_REPARTO_EN_FECHA)\n",
            (T378 + "test_t_liq_04_05_t_cue_14d_agregado_mixto_no_da_total_parcial",), VALOR),
    Mutante("M-LIQ-03", "reparto valido sin self confundido con ausencia de reparto",
            "        elif not vigentes:\n", "        elif not filas_self:\n",
            (T378 + "test_t_liq_03_t_cue_14b_reparto_valido_sin_self_es_cero_conocido",), VALOR),
    Mutante("M-LIQ-04", "participacion actual (current_date) en vez de la de la fecha de pago",
            VIGENCIA, VIGENCIA.replace("m.fecha", "current_date"),
            (T378 + "test_t_liq_06_sin_reparto_en_la_fecha_de_pago_aunque_hoy_si",), VALOR),
    Mutante("M-LIQ-05a", "frontera vigente_desde exclusiva",
            "cp.vigente_desde <= m.fecha", "cp.vigente_desde < m.fecha",
            (T378 + FECHAS[1],), VALOR),
    Mutante("M-LIQ-05b", "frontera vigente_hasta exclusiva",
            "cp.vigente_hasta >= m.fecha", "cp.vigente_hasta > m.fecha",
            (T378 + FECHAS[0],), VALOR),
    Mutante("M-LIQ-06", "la respuesta emite una combinacion invalida (importe 0.00 con causa)",
            '                            "liquidez_atribuible": liquidez.importe,\n',
            '                            "liquidez_atribuible": liquidez.importe or "0.00",\n',
            (T378 + "test_t_liq_02_t_cue_14a_salida_sin_reparto_es_desconocida",), "(imp, causa)"),
    Mutante("M-LIQ-06b", "el DTO deja de imponer la tabla de combinaciones",
            "        if (self.importe is None) == (self.causa is None) or self.causa not in (None, SIN_REPARTO_EN_FECHA):\n",
            "        if False:\n",
            (T378 + "test_t_liq_17_dto_impone_la_tabla_en_un_unico_punto",), NO_LANZA),
    Mutante("M-LIQ-09", "sin la comprobacion suma_total = 100",
            "(vigentes and (Decimal(suma_total) != m2.CIEN or filas_self > 1))", "(vigentes and (filas_self > 1))",
            (T378 + "test_t_liq_25_suma_invalida_nueva_sin_commit_y_replay_sin_escrituras",), ERROR),
    Mutante("M-LIQ-10", "sin la comprobacion filas_self <= 1",
            "(vigentes and (Decimal(suma_total) != m2.CIEN or filas_self > 1))",
            "(vigentes and (Decimal(suma_total) != m2.CIEN))",
            (T378 + "test_t_liq_26_dos_filas_del_mismo_self_solapadas",), ERROR),
    Mutante("M-LIQ-11", "una sentencia por salida en vez de una unica lectura",
            UNA_SENTENCIA,
            "    filas = {}\n"
            "    for i, (c_, f_, _) in enumerate(movimientos, start=1):\n"
            "        with sesion.conexion.cursor() as cur:\n"
            "            cur.execute(_REPARTOS_DE_SALIDAS, ([c_], [f_]))\n"
            "            filas[i] = cur.fetchone()[1:]\n",
            (T378 + "test_t_liq_27_una_sentencia_con_intercalacion_efectiva",), "LiquidezAtribuible("),
    Mutante("M-LIQ-12", "precedencia invertida: desconocido antes que error",
            PRECEDENCIA,
            "    if desconocida:\n"
            "        return LiquidezAtribuible(None, SIN_REPARTO_EN_FECHA)\n"
            "    if invalida:\n"
            "        raise ErrorMotor(CodigoError.VIOLACION_INVARIANTE_FISICA,\n"
            "                         \"Reparto de cuenta materialmente invalido en la fecha de una salida de la compra.\")\n",
            (T378 + "test_t_liq_29_30_mixto_sin_reparto_e_invalido_es_error",), NO_LANZA),
    Mutante("M-LIQ-13", "la agrupacion deduplica salidas de la misma cuenta y fecha",
            BUCLE,
            "    vistos = set()\n"
            "    for orden, (cuenta_, fecha_, importe) in enumerate(movimientos, start=1):\n"
            "        if (cuenta_, fecha_) in vistos:\n"
            "            continue\n"
            "        vistos.add((cuenta_, fecha_))\n",
            (T378 + "test_t_liq_31_multiplicidad_misma_cuenta_y_fecha",), VALOR),
    Mutante("M-LIQ-14", "self identificado por el NULL del LEFT JOIN (sin existencia ni owner del actor)",
            SQL_SELF,
            '    "coalesce(sum(cp.porcentaje) FILTER (WHERE a.tercero_id IS NULL), 0), "\n'
            '    "count(cp.id) FILTER (WHERE a.tercero_id IS NULL), "\n'
            '    "count(cp.id) FILTER (WHERE false) "\n',
            (T378 + "test_t_liq_32_actor_incoherente_es_error_nunca_ausencia_ni_self",), ERROR),
    Mutante("M-LIQ-14b", "sin la deteccion de referencias incoherentes",
            SQL_INCOHERENTE, '    "count(cp.id) FILTER (WHERE false) "\n',
            (T378 + "test_t_liq_32_actor_incoherente_es_error_nunca_ausencia_ni_self",), ERROR),
)

NO_EJECUTABLES = {
    "M-LIQ-07": ("NO_REPRESENTABLE",
                 "Politica de recalculo (E-4 b): no existe respuesta persistida ni mecanismo que «conserve el resultado "
                 "anterior»; mutar hacia eso exigiria fabricar persistencia. Prueba positiva discriminante: T-LIQ-19, "
                 "T-LIQ-20 y T-LIQ-21 (el replay refleja el cambio de la fuente tras la compra)."),
    "M-LIQ-08": ("INAPLICABLE",
                 "La compra preenmienda y la posenmienda recorren el MISMO mecanismo (_respuesta -> "
                 "_liquidez_atribuible en el replay de C-COMPRA-01/03) sin guarda especifica de antiguedad. Prueba "
                 "positiva: T-LIQ-14 ejecuta el codigo de 5a45a22 y compara."),
    "M-CUE-14-COALESCE": ("EQUIVALENTE",
                          "Eliminar ingenuamente los coalesce de suma_total y parte_propia: con filas_vigentes = 0 la "
                          "suma no se lee (cortocircuito `vigentes and ...`) y con filas_self = 0 la parte propia no se "
                          "suma; el resultado es identico en todos los estados. El mutante relevante del contrato "
                          "(«coalesce 0») es M-LIQ-01."),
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
        t0 = time.time()
        ruta = RAIZ / m.fichero
        original = ruta.read_bytes()
        if sha(original) != aprobados[m.fichero]:
            print(f"NO-PASS: {m.fichero} cambio durante la tirada")
            return 1
        escribir_durable(JOURNAL, json.dumps({"mutante": m.ident, "ficheros": {m.fichero: {
            "sha256": sha(original), "bytes": base64.b64encode(original).decode()}}}).encode())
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
