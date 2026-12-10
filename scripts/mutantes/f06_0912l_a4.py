#!/usr/bin/env python3
# ============================================================
# GAPTO MOBILE 2027
# Fichero: f06_0912l_a4.py
# Ruta: scripts/mutantes/f06_0912l_a4.py
# Descripcion: Arnes VERSIONADO de mutantes de servidor de F06 0912L A4 · I2 (DEF-01, ENMIENDA_CONTRATO_OP8_ITERACION2
#   v0.4 §2: «mutante que elimina la condicion»). Los mutantes de cliente de la I2 estan en scripts/dev/mutantes_a4_i2.py.
#   Motor identico al de f06_0912l_a2.py (sustitucion de texto EXACTO, journal durable fuera del repositorio,
#   restauracion verificada por SHA-256, veredictos MUERTO / MUERTO_POR_OTRO / VIVO / INVALIDO).
# Requisitos: GAPTO_TEST_DATABASE_URL (postgresql://, loopback) a una base DESECHABLE con la cadena hasta 0356;
#   --salida fuera del repositorio; nunca en paralelo con otra tirada de tests/api.
# Uso: python scripts/mutantes/f06_0912l_a4.py --salida C:/DEV/evidencia_0912L/A4/mutantes_def01_<yyyyMMdd-HHmmss>
# Version: 0.1.0 (F06 0912L A4 · I2, DEF-01)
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
JOURNAL = pathlib.Path("C:/DEV/evidencia_0912L/A4/_journal_mutantes_a4.json")

FI = "backend/app/contratos/fianza.py"
T = "tests/api/test_317_t5_op8_fianza_minima.py::"


@dataclass(frozen=True)
class Mutante:
    ident: str
    invariante: str
    fichero: str
    viejo: str
    nuevo: str
    oraculos: tuple[str, ...]


CATALOGO: tuple[Mutante, ...] = (
    Mutante("M-A4-DEF01", "la ficha ofrece registrar la fianza antes del inicio del contrato (DEF-01 eliminado)", FI,
            "                           and inicio_ok,\n", "                           ,\n",
            (T + "test_def01_inicio_futuro_no_permite_registrar_y_equivale_al_post_sin_escrituras",)),
    Mutante("M-A4-DEF01-HOY", "DEF-01 con desigualdad estricta (el dia de inicio no se permite)", FI,
            'c["fecha_inicio"] <= hoy\n', 'c["fecha_inicio"] < hoy\n',
            (T + "test_def01_inicio_igual_a_hoy_permite_registrar",)),
    Mutante("M-A4-DEF01-PRIORIDAD", "DEF-01 tapa el motivo previo del contrato no admitido", FI,
            "                           e.CONTRATO_NO_ADMITE_FIANZA if not admite else\n",
            "                           e.FECHA_FUERA_DE_CONTRATO if not inicio_ok else\n"
            "                           e.CONTRATO_NO_ADMITE_FIANZA if not admite else\n",
            (T + "test_def01_prevalece_el_motivo_previo_del_contrato_no_admitido",)),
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
