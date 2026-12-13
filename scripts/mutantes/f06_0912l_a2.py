#!/usr/bin/env python3
# ============================================================
# GAPTO MOBILE 2027
# Fichero: f06_0912l_a2.py
# Ruta: scripts/mutantes/f06_0912l_a2.py
# Descripcion: Arnes VERSIONADO de mutantes de F06 0912L A2 (Saldar; mandato 7c343d8b…, contrato tanda A v0.2.2 §A2.4
#   y C-06). Uno por guarda: exposicion (interruptor), cada exclusion de la elegibilidad positiva, orden por
#   origen_fecha y desempate, exceso, P-3, relectura bajo lock, ANTIGUEDAD en STOP, replay/conflicto, atomicidad
#   (R-A2-11) y canonicalizacion de la seleccion.
#   Motor identico al de f06_0912l_a1.py (sustitucion de texto EXACTO, journal durable fuera del repositorio,
#   restauracion verificada por SHA-256, veredictos MUERTO / MUERTO_POR_OTRO / VIVO / INVALIDO).
# Requisitos: GAPTO_TEST_DATABASE_URL (postgresql://, loopback) a una base DESECHABLE con la cadena hasta 0356;
#   --salida fuera del repositorio; nunca en paralelo con otra tirada de tests/api.
# Uso: python scripts/mutantes/f06_0912l_a2.py --salida C:/DEV/evidencia_0912L/A2/mutantes_<yyyyMMdd-HHmmss>
# Version: 0.1.0 (F06 0912L A2; mandato 7c343d8b…; contrato tanda A v0.2.2 §A2.4)
# Version: 0.1.1 (F06 0912L A2, primera tests/api dirigida): M-A2-REPLAY-HUELLA apunta a la comparacion sin orden_cobro;
#   nuevos M-A2-REPLAY-ORDEN y M-A2-CENTIMOS (correcciones de la primera tirada).
# Version: 0.1.2 (S-AUD-1 F2 · B2 · H-01): M-A2-REPLAY-HUELLA y M-A2-REPLAY-ORDEN se re-anclan a la comparacion con la
#   huella del tercero de la URL (`peticion.huella(tercero_id)`); misma invariante y mismo oraculo.
# Version: 0.1.3 (S-AUD-1 F2 · B2 · S-B2-01, decision 13p-5): el sello separa intencion y resultado. M-A2-REPLAY-HUELLA
#   se re-ancla a `sello.get("intencion") != ...` (misma invariante, mismo oraculo). M-A2-REPLAY-ORDEN se re-ancla a la
#   misma linea: la invariante equivalente es «el resultado sellado (orden de cobro incluido) entra en la comparacion,
#   todo replay es 409»; mismo oraculo.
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
JOURNAL = pathlib.Path("C:/DEV/evidencia_0912L/A2/_journal_mutantes_a2.json")

EL = "backend/app/saldar/elegibilidad.py"
RP = "backend/app/saldar/reparto.py"
ES = "backend/app/saldar/escritor.py"
APP = "backend/app/api/app.py"
T = "tests/api/test_375_f06_m2_saldar.py::"


@dataclass(frozen=True)
class Mutante:
    ident: str
    invariante: str
    fichero: str
    viejo: str
    nuevo: str
    oraculos: tuple[str, ...]


def _excl(ident, inv, viejo, nuevo, caso):
    return Mutante(ident, inv, EL, viejo, nuevo, (T + f"test_elegibilidad_una_exclusion_por_caso[{caso}]",))


CATALOGO: tuple[Mutante, ...] = (
    Mutante("M-A2-INTERRUPTOR", "las rutas de Saldar se registran con el interruptor apagado", APP,
            "    if saldar_a2:\n        from app.saldar import rutas as rutas_saldar\n",
            "    if True:\n        from app.saldar import rutas as rutas_saldar\n",
            (T + "test_interruptor_apagado_404_en_lectura_y_writer",
             T + "test_ninguna_ruta_alternativa_elude_el_interruptor")),
    _excl("M-A2-OBLIGACION", "una obligacion de pago es elegible", '    if tipo != "DERECHO_COBRO":\n        return OBLIGACION',
          '    if False:\n        return OBLIGACION', "cambio0-OBLIGACION_DE_PAGO"),
    Mutante("M-A2-OTRO-TERCERO", "una posicion de otro tercero (homonimo) es elegible", EL,
            "    if contraparte != actor_id:\n        return OTRO_TERCERO", "    if False:\n        return OTRO_TERCERO",
            (T + "test_homonimo_del_mismo_owner_no_cuela_sus_posiciones",
             T + "test_posicion_de_otro_tercero_y_obligacion_rechazadas")),
    _excl("M-A2-MONEDA", "otra moneda es elegible", "    if moneda != MONEDA:", "    if False:", "cambio2-MONEDA_DISTINTA"),
    _excl("M-A2-CERRADA", "una posicion cerrada es elegible", '    if estado != "ACTIVA":', "    if False:", "cambio3-CERRADA"),
    _excl("M-A2-NO-COBRABLE", "una entidad deshabilitada es elegible", "    if not enabled:", "    if False:",
          "cambio4-NO_COBRABLE"),
    _excl("M-A2-INDETERMINADA", "una posicion indeterminada es elegible (R-A2-05)", "    if apertura is None:",
          "    if False:", "cambio5-SALDO_INDETERMINADO"),
    _excl("M-A2-SALDO-CERO", "un saldo conocido 0 es elegible", "    if saldo is None or Decimal(saldo) <= 0:",
          "    if saldo is None or Decimal(saldo) < 0:", "cambio6-SALDO_CERO"),
    _excl("M-A2-SIN-ORIGEN", "una posicion sin origen acreditado (migrada) es elegible",
          '    if origen is None or est_origen != "ACTIVO":', "    if False:", "cambio7-SIN_ORIGEN_ACREDITADO"),
    _excl("M-A2-ORIGEN-GASTO", "un origen que no es un gasto es elegible",
          "    if codigo not in ORIGENES_GASTO or not con_gasto:", "    if False:", "cambio9-ORIGEN_NO_ES_UN_GASTO"),
    _excl("M-A2-REPERCUSION", "una repercusion es elegible", "    if repercusion:", "    if False:",
          "cambio11-REPERCUSION"),
    Mutante("M-A2-RENTA", "una renta es elegible (D2/H1)", EL, "    if es_renta(origen):", "    if False:",
            (T + "test_elegibilidad_renta_excluida_y_no_renta_no_basta",)),
    Mutante("M-A2-ORDEN", "el reparto sigue el orden del cliente/identificador, no origen_fecha", EL,
            "        return (self.origen_fecha or dt.date.max, str(self.entidad_id))",
            "        return (str(self.entidad_id),)",
            (T + "test_manual_reparte_por_origen_fecha_un_movimiento_n_reembolsos",
             T + "test_lectura_elegible_conocido_orden_de_negocio_y_obligaciones_fuera")),
    Mutante("M-A2-DESEMPATE", "a igual fecha no se desempata por entidad_id", EL,
            "        return (self.origen_fecha or dt.date.max, str(self.entidad_id))",
            "        return (self.origen_fecha or dt.date.max, str(self.entidad_id)[::-1])",
            (T + "test_desempate_por_entidad_id_a_igual_fecha",)),
    Mutante("M-A2-EXCESO", "el exceso se acepta (P15)", RP,
            "    if importe > total:", "    if False:",
            (T + "test_exceso_rechazado_sin_efectos",)),
    Mutante("M-A2-P3", "P-3 no se comprueba en el servidor", ES,
            "    if p3 is not None:\n        return p3", "    if False:\n        return p3",
            (T + "test_p3_cuenta_compartida_con_el_deudor_rechazada",)),
    Mutante("M-A2-RELECTURA", "el reparto usa la evaluacion previa al lock", ES,
            "    evaluadas = el.evaluar(sesion, actor, elegidas)\n",
            "    evaluadas = list(previa.values())\n",
            (T + "test_elegibilidad_y_saldos_se_releen_despues_de_bloquear",)),
    Mutante("M-A2-SIN-LOCK", "las posiciones no se bloquean antes del reparto", ES,
            "    integridad_posicion.adquirir_raiz(\n", "    (lambda *a, **k: None)(\n",
            (T + "test_elegibilidad_y_saldos_se_releen_despues_de_bloquear",)),
    Mutante("M-A2-ANTIGUEDAD", "ANTIGUEDAD se ejecuta sin raiz acreditada", ES,
            "    if peticion.modo == rp.ANTIGUEDAD:", "    if False:",
            (T + "test_antiguedad_en_stop_rechazo_tipado",)),
    Mutante("M-A2-REPLAY-HUELLA", "la misma intencion con otra huella se trata como replay", ES,
            "    if sello.get(\"intencion\") != peticion.huella(tercero_id):", "    if False:",
            (T + "test_misma_intencion_con_otro_importe_o_seleccion_es_409",)),
    Mutante("M-A2-REPLAY-ORDEN", "el resultado sellado (con el orden de cobro) entra en la comparacion (todo replay es 409)",
            ES, "    if sello.get(\"intencion\") != peticion.huella(tercero_id):",
            "    if sello != peticion.huella(tercero_id):",
            (T + "test_replay_devuelve_el_original_aunque_cambien_saldos_y_orden_canonico",)),
    Mutante("M-A2-CENTIMOS", "los importes de cobradas heredan la escala de la base (12.0000)", ES,
            "    return q if q == x else x", "    return x",
            (T + "test_manual_reparte_por_origen_fecha_un_movimiento_n_reembolsos",)),
    Mutante("M-A2-CANONICA", "la seleccion no se canonicaliza por UUID", RP,
            "        elegidas = tuple(sorted(uuids, key=str))", "        elegidas = tuple(uuids)",
            (T + "test_replay_devuelve_el_original_aunque_cambien_saldos_y_orden_canonico",)),
    Mutante("M-A2-ATOMICIDAD", "cada reduccion se confirma por separado (un fallo de la ultima no deshace las anteriores)",
            ES, "        version += 1                                          # tocar_movimiento: +1 por consumo",
            "        sesion.conexion.commit()\n        version += 1",
            (T + "test_si_falla_la_ultima_reduccion_se_deshace_todo",)),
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
