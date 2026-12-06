#!/usr/bin/env python3
# ============================================================
# GAPTO MOBILE 2027
# Fichero: veredicto_replay.py
# Ruta: scripts/gates/veredicto_replay.py
# Descripcion: Comprobador del VEREDICTO de run_clean_room.py en sus dos fases, para los scripts de suite y de
#   gate (plantilla scripts/gates/plantilla_suite_lib.sh). Corrige el defecto R-N4-01 / F06-00 06a §1: los
#   scripts de evidencia se conformaban con «RESULTADO: OK» (contrato fisico) e ignoraban el rc y el VEREDICTO
#   del runner, que sin --junit era FALLO_INSTANCE_BOOTSTRAP_…. Aqui nada se infiere de «RESULTADO: OK»:
#   - fase1: el runner se lanzo con --head y --manifiesto; exige rc 0, «RESULTADO: OK.», una UNICA linea
#     «VEREDICTO: PENDIENTE_SUITE» y el manifest JSON en PENDIENTE_SUITE con el head y el commit declarados;
#   - fase2: el runner se lanzo con --completar-manifiesto y --junit sobre la MISMA base; exige rc 0, una UNICA
#     linea «VEREDICTO: <esperado>» (PASS_<alcance>_F03_<primera>_<head>), el manifest con ese mismo resultado y
#     sin razones, la base virgen al empezar, el alcance esperado, y que el JUnit que cita el manifest sea el
#     fichero aportado (mismo nombre y mismos totales, leidos aqui de forma independiente) y este verde.
#   v0.2.0 · CADENA DE CUSTODIA (AJ-INC-T4-02, AJ-M2R1-C-01; R-INC-06): HEAD -> instancia -> base -> replay ->
#   suite -> JUnit -> manifest -> veredicto. Cada ejecucion tiene un run_id propio; la plantilla deja dos SELLOS
#   (sello_fase1.json tras el replay; sello_fase2.json tras tests/database y antes de completar) con el HEAD
#   OBSERVADO y el arbol, la instancia (direccion, puerto, system_identifier), la base (nombre y OID), el SHA del
#   manifest de fase 1 (copia intacta 02_manifest_fase1.json) o del JUnit, y los SHA de las herramientas.
#   fase1 exige su sello; fase2 exige los dos sellos con el MISMO run_id, instancia, base, HEAD y herramientas, la
#   copia de fase 1 intacta, el JUnit cuyo SHA esta en el sello 2 y cuyo testsuite se llama gapto_<run_id> (se
#   genero en ESTA ejecucion), y la base del manifest igual a la sellada. El veredicto conforme lleva los sellos.
#   v0.2.0 · ADMISOR DE RESERVAS (AJ-INC-T4-05/08, R-INC-09): subcomando «disposicion»: resultado POR FASE a
#   partir del rc y del JUnit de la fase: PASS; RESERVA ADMITIDA solo si TODOS los fallos son <failure> de nodos
#   EXACTOS de una reserva admitida y su mensaje casa con la FIRMA esperada (causa, decision y receptor en el
#   fichero de reservas); NO-PASS en cualquier otro caso (error, nodo o firma distintos, reserva no admitida,
#   rc incoherente con el JUnit, JUnit de otra ejecucion).
#   Cualquier discrepancia: «VEREDICTO NO CONFORME» y rc 1. Uso incorrecto: rc 2. Sin base de datos.
# Uso: veredicto_replay.py fase1 --log L --rc N --manifiesto M --head 0356 --commit SHA --run-id R --sello S1
#      veredicto_replay.py fase2 --log L --rc N --manifiesto M --head 0356 --commit SHA --junit J.xml
#           --run-id R --sello-fase1 S1 --sello-fase2 S2 --manifiesto-fase1 M1 [--alcance …] [--primera 0001]
#      veredicto_replay.py sellar --etapa fase1|fase2 --salida S --run-id R --head-observado SHA --arbol-limpio 0|1
#           --instancia ADDR|PUERTO|SYSID --base NOMBRE --oid N --herramientas JSON [--manifiesto M] [--junit J]
#      veredicto_replay.py disposicion --fase NOMBRE --rc N --junit J --run-id R --reservas RESERVAS.json
# Version: 0.1.0 (F06 06-12 D2, mandato a2dc7e75…, decision 06a §1: plantilla corregida del script de suite)
# Version: 0.2.0 (F06 06-12 U1, mandato 1aff709a…, decision 06e: D2 v2, cadena de custodia y admisor de reservas)
# ============================================================
from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import pathlib
import re
import sys
import xml.etree.ElementTree as ET


def _sha(ruta: pathlib.Path) -> str:
    return hashlib.sha256(ruta.read_bytes()).hexdigest()


def _lineas_veredicto(texto: str) -> list[str]:
    return [m.group(1).strip() for m in re.finditer(r"(?m)^VEREDICTO:\s*(\S+)\s*$", texto)]


def _suites(ruta: pathlib.Path) -> list[ET.Element]:
    raiz = ET.parse(ruta).getroot()
    return [raiz] if raiz.tag == "testsuite" else list(raiz.iter("testsuite"))


def _totales_junit(ruta: pathlib.Path) -> dict:
    total = {"tests": 0, "failures": 0, "errors": 0, "skipped": 0}
    for s in _suites(ruta):
        for clave in total:
            total[clave] += int(s.get(clave, 0) or 0)
    return total


def _nombre_suite(run_id: str) -> str:
    return f"gapto_{run_id}"


def _cargar(ruta: pathlib.Path | None, que: str, razones: list[str]) -> dict | None:
    if ruta is None or not ruta.is_file():
        razones.append(f"no existe {que}: {ruta}")
        return None
    try:
        return json.loads(ruta.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        razones.append(f"{que} ilegible: {exc}")
        return None


def _comprobar_sello(s: dict, etapa: str, run_id: str, commit: str, razones: list[str]) -> None:
    if s.get("etapa") != etapa:
        razones.append(f"sello de {etapa}: etapa {s.get('etapa')}")
    if s.get("run_id") != run_id:
        razones.append(f"sello de {etapa}: run_id {s.get('run_id')} != {run_id} (otra ejecucion o evidencia residual)")
    if s.get("head_observado") != commit:
        razones.append(f"sello de {etapa}: HEAD observado {s.get('head_observado')} != declarado {commit}")
    if s.get("arbol_limpio") is not True:
        razones.append(f"sello de {etapa}: arbol no limpio")
    inst = s.get("instancia") or {}
    if not inst.get("system_identifier") or not inst.get("puerto"):
        razones.append(f"sello de {etapa}: sin instancia observada")
    base = s.get("base") or {}
    if not base.get("nombre") or not base.get("oid"):
        razones.append(f"sello de {etapa}: sin base observada (nombre y OID)")


def comprobar(fase: str, log: pathlib.Path, rc: int, manifiesto: pathlib.Path, head: str, commit: str,
              junit: pathlib.Path | None, alcance: str, primera: str, run_id: str | None = None,
              sello1: pathlib.Path | None = None, sello2: pathlib.Path | None = None,
              manifiesto1: pathlib.Path | None = None) -> tuple[str, list[str], dict]:
    """Devuelve (esperado, razones, datos). Sin razones = conforme."""
    razones: list[str] = []
    datos: dict = {}
    esperado = "PENDIENTE_SUITE" if fase == "fase1" else f"PASS_{alcance}_F03_{primera}_{head}"
    if not run_id:
        razones.append("falta --run-id: sin identidad de ejecucion no hay cadena de custodia")
    if rc != 0:
        razones.append(f"el runner termino con rc={rc} (se exige 0)")
    if not log.is_file():
        razones.append(f"no existe el log del runner {log}")
        texto = ""
    else:
        texto = log.read_text(encoding="utf-8", errors="replace")
    if texto and not re.search(r"(?m)^RESULTADO: OK\.\s*$", texto):
        razones.append("el log no contiene «RESULTADO: OK.» (contrato fisico)")
    veredictos = _lineas_veredicto(texto)
    datos["veredictos_en_log"] = veredictos
    if len(veredictos) != 1:
        razones.append(f"el log debe contener exactamente una linea VEREDICTO y contiene {len(veredictos)}: {veredictos}")
    elif veredictos[0] != esperado:
        razones.append(f"VEREDICTO del log {veredictos[0]} != esperado {esperado}")
    if not manifiesto.is_file():
        razones.append(f"no existe el manifest {manifiesto}")
        return esperado, razones, datos
    try:
        man = json.loads(manifiesto.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        razones.append(f"manifest ilegible: {exc}")
        return esperado, razones, datos
    datos["manifest_sha256"] = _sha(manifiesto)
    datos["manifest_resultado"] = man.get("resultado")
    if man.get("resultado") != esperado:
        razones.append(f"resultado del manifest {man.get('resultado')} != esperado {esperado}")
    declarado = man.get("declarado") or {}
    observado = man.get("observado") or {}
    if declarado.get("head_declarado") != head:
        razones.append(f"head declarado en el manifest {declarado.get('head_declarado')} != {head}")
    if declarado.get("commit") != commit:
        razones.append(f"commit declarado en el manifest {declarado.get('commit')} != {commit}")
    if observado.get("head_observado") != head:
        razones.append(f"head observado en el manifest {observado.get('head_observado')} != {head}")
    if observado.get("base_virgen_al_empezar") is not True:
        razones.append("el manifest no acredita base virgen al empezar")
    if fase == "fase1":
        if observado.get("suite") is not None:
            razones.append("el manifest de fase 1 ya trae suite: no es una fase 1")
        s1 = _cargar(sello1, "el sello de fase 1", razones)
        if s1 is not None and run_id:
            _comprobar_sello(s1, "fase1", run_id, commit, razones)
            if s1.get("manifiesto_sha256") != datos["manifest_sha256"]:
                razones.append("el sello de fase 1 no corresponde a este manifest (SHA distinto)")
            if (s1.get("base") or {}).get("nombre") != observado.get("base"):
                razones.append(f"base sellada {(s1.get('base') or {}).get('nombre')} != base del manifest {observado.get('base')}")
            datos["run_id"] = run_id
            datos["sello_fase1"] = {k: s1.get(k) for k in ("instancia", "base", "head_observado")}
        return esperado, razones, datos
    # fase2
    if man.get("razones"):
        razones.append(f"el manifest trae razones: {man.get('razones')}")
    if man.get("scope") != alcance:
        razones.append(f"alcance del manifest {man.get('scope')} != esperado {alcance}")
    suite = observado.get("suite")
    if not isinstance(suite, dict):
        razones.append("el manifest no contiene el JUnit de la suite (observado.suite)")
        return esperado, razones, datos
    if junit is None or not junit.is_file():
        razones.append(f"no se aporto el JUnit o no existe: {junit}")
        return esperado, razones, datos
    datos["junit_sha256"] = _sha(junit)
    if suite.get("fichero") != junit.name:
        razones.append(f"el manifest cita el JUnit {suite.get('fichero')} y se aporto {junit.name}")
    try:
        tot = _totales_junit(junit)
        nombres = sorted({s.get("name") for s in _suites(junit)})
    except (OSError, ET.ParseError) as exc:
        razones.append(f"JUnit ilegible: {exc}")
        return esperado, razones, datos
    datos["junit_totales"] = tot
    for clave in ("tests", "failures", "errors", "skipped"):
        if int(suite.get(clave, -1)) != tot[clave]:
            razones.append(f"JUnit {clave}: manifest {suite.get(clave)} != fichero {tot[clave]}")
    if tot["tests"] == 0 or tot["failures"] or tot["errors"]:
        razones.append(f"JUnit no verde: {tot}")
    # cadena de custodia
    if run_id and nombres != [_nombre_suite(run_id)]:
        razones.append(f"el JUnit no es de esta ejecucion: testsuite {nombres} != {_nombre_suite(run_id)}")
    s1 = _cargar(sello1, "el sello de fase 1", razones)
    s2 = _cargar(sello2, "el sello de fase 2", razones)
    if s1 is None or s2 is None or not run_id:
        return esperado, razones, datos
    _comprobar_sello(s1, "fase1", run_id, commit, razones)
    _comprobar_sello(s2, "fase2", run_id, commit, razones)
    for clave in ("instancia", "base", "herramientas"):
        if s1.get(clave) != s2.get(clave):
            razones.append(f"{clave} distinta entre fase 1 y fase 2: {s1.get(clave)} != {s2.get(clave)}")
    if (s2.get("base") or {}).get("nombre") != observado.get("base"):
        razones.append(f"base sellada {(s2.get('base') or {}).get('nombre')} != base del manifest {observado.get('base')}")
    if (s2.get("junit") or {}).get("sha256") != datos["junit_sha256"]:
        razones.append("el JUnit aportado no es el sellado tras tests/database (SHA distinto)")
    if manifiesto1 is None or not manifiesto1.is_file():
        razones.append(f"no existe la copia del manifest de fase 1: {manifiesto1}")
    else:
        if _sha(manifiesto1) != s1.get("manifiesto_sha256"):
            razones.append("la copia del manifest de fase 1 no es la sellada (SHA distinto)")
        try:
            m1 = json.loads(manifiesto1.read_text(encoding="utf-8"))
            if m1.get("resultado") != "PENDIENTE_SUITE":
                razones.append(f"la copia de fase 1 no esta en PENDIENTE_SUITE: {m1.get('resultado')}")
            if (m1.get("observado") or {}).get("huellas_d111") != observado.get("huellas_d111"):
                razones.append("huellas D-111 distintas entre la copia de fase 1 y el manifest final")
        except (OSError, ValueError) as exc:
            razones.append(f"copia del manifest de fase 1 ilegible: {exc}")
    datos["run_id"] = run_id
    datos["custodia"] = {"instancia": s2.get("instancia"), "base": s2.get("base"),
                         "head_observado": s2.get("head_observado"), "herramientas": s2.get("herramientas")}
    return esperado, razones, datos


def sellar(a) -> int:
    addr, puerto, sysid = (a.instancia.split("|") + ["", "", ""])[:3]
    sello = {
        "version": 1, "etapa": a.etapa, "run_id": a.run_id,
        "utc": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "head_observado": a.head_observado, "arbol_limpio": a.arbol_limpio == "1",
        "instancia": {"direccion": addr.strip(), "puerto": puerto.strip(), "system_identifier": sysid.strip()},
        "base": {"nombre": a.base, "oid": a.oid},
        "herramientas": json.loads(a.herramientas),
    }
    if a.manifiesto:
        sello["manifiesto_sha256"] = _sha(pathlib.Path(a.manifiesto))
    if a.junit:
        j = pathlib.Path(a.junit)
        sello["junit"] = {"fichero": j.name, "sha256": _sha(j)}
    pathlib.Path(a.salida).write_text(json.dumps(sello, indent=1, ensure_ascii=False, sort_keys=True) + "\n",
                                      encoding="utf-8")
    print(f"SELLO {a.etapa} run_id={a.run_id} instancia={sello['instancia']} base={sello['base']}")
    return 0


def disposicion(fase: str, rc: int, junit: pathlib.Path, run_id: str, reservas: pathlib.Path) -> tuple[str, list[str]]:
    """(estado, detalle): estado PASS | RESERVA ADMITIDA | NO-PASS."""
    det: list[str] = []
    if not junit.is_file():
        return "NO-PASS", [f"sin JUnit de la fase: {junit}"]
    try:
        suites = _suites(junit)
        spec = json.loads(reservas.read_text(encoding="utf-8"))
    except (OSError, ValueError, ET.ParseError) as exc:
        return "NO-PASS", [f"JUnit o reservas ilegibles: {exc}"]
    nombres = sorted({s.get("name") for s in suites})
    if nombres != [_nombre_suite(run_id)]:
        return "NO-PASS", [f"JUnit de otra ejecucion: testsuite {nombres} != {_nombre_suite(run_id)}"]
    tot = _totales_junit(junit)
    if tot["tests"] == 0:
        return "NO-PASS", ["JUnit sin tests"]
    fallos = []
    for s in suites:
        for tc in s.iter("testcase"):
            for x in tc:
                if x.tag in ("failure", "error"):
                    fallos.append((x.tag, (tc.get("classname") or "").rsplit(".", 1)[-1], tc.get("name") or "",
                                   x.get("message") or ""))
    if not fallos:
        if rc != 0:
            return "NO-PASS", [f"rc={rc} sin fallos en el JUnit (incoherente: interrupcion o error de coleccion)"]
        return "PASS", []
    if rc == 0:
        return "NO-PASS", ["rc=0 con fallos en el JUnit (incoherente)"]
    admitidas: set[str] = set()
    no_pass = False
    for tag, modulo, nombre, msg in fallos:
        nodo = f"{modulo}::{nombre}"
        entrada = next((e for e in spec if e.get("modulo") == modulo and nombre in e.get("nodos", [])), None)
        if tag != "failure":
            no_pass = True; det.append(f"{nodo}: <{tag}> (un error nunca es reserva)"); continue
        if entrada is None:
            no_pass = True; det.append(f"{nodo}: fallo sin reserva"); continue
        if not re.search(entrada["firma"], msg):
            no_pass = True; det.append(f"{nodo}: firma distinta de la esperada de {entrada['id']}"); continue
        if not entrada.get("admitida"):
            no_pass = True
            det.append(f"{nodo}: FALLO IDENTIFICADO {entrada['id']} con su firma, reserva NO admitida ({entrada.get('decision')})")
            continue
        admitidas.add(entrada["id"])
        det.append(f"{nodo}: reserva {entrada['id']} (firma, causa {entrada.get('causa')}, receptor {entrada.get('receptor')})")
    if no_pass:
        return "NO-PASS", det
    return "RESERVA ADMITIDA " + ",".join(sorted(admitidas)), det


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Comprobador del VEREDICTO de run_clean_room.py (fase 1 y fase 2)")
    sub = p.add_subparsers(dest="orden", required=True)
    for f in ("fase1", "fase2"):
        q = sub.add_parser(f)
        q.add_argument("--log", required=True)
        q.add_argument("--rc", required=True, type=int)
        q.add_argument("--manifiesto", required=True)
        q.add_argument("--head", required=True)
        q.add_argument("--commit", required=True)
        q.add_argument("--run-id", default=None)
        q.add_argument("--junit", default=None)
        q.add_argument("--alcance", default="INSTANCE_BOOTSTRAP", choices=("INSTANCE_BOOTSTRAP", "BASE_CLEANROOM"))
        q.add_argument("--primera", default="0001")
        q.add_argument("--sello", default=None)
        q.add_argument("--sello-fase1", default=None)
        q.add_argument("--sello-fase2", default=None)
        q.add_argument("--manifiesto-fase1", default=None)
    s = sub.add_parser("sellar")
    for arg in ("--etapa", "--salida", "--run-id", "--head-observado", "--arbol-limpio", "--instancia", "--base",
                "--oid", "--herramientas"):
        s.add_argument(arg, required=True)
    s.add_argument("--manifiesto", default=None)
    s.add_argument("--junit", default=None)
    d = sub.add_parser("disposicion")
    d.add_argument("--fase", required=True)
    d.add_argument("--rc", required=True, type=int)
    d.add_argument("--junit", required=True)
    d.add_argument("--run-id", required=True)
    d.add_argument("--reservas", required=True)
    a = p.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8")  # python -I ignora PYTHONIOENCODING; la salida va a ficheros
    if a.orden == "sellar":
        return sellar(a)
    if a.orden == "disposicion":
        estado, det = disposicion(a.fase, a.rc, pathlib.Path(a.junit), a.run_id, pathlib.Path(a.reservas))
        print(f"FASE {a.fase}: {estado}")
        for x in det:
            print(f"  - {x}")
        return 0 if estado == "PASS" else (3 if estado.startswith("RESERVA") else 1)
    if a.orden == "fase2" and not a.junit:
        print("VEREDICTO NO CONFORME (fase2): no se aporto --junit")
        return 1
    ruta = lambda x: pathlib.Path(x) if x else None  # noqa: E731
    esperado, razones, datos = comprobar(
        a.orden, pathlib.Path(a.log), a.rc, pathlib.Path(a.manifiesto), a.head, a.commit, ruta(a.junit), a.alcance,
        a.primera, a.run_id, ruta(a.sello if a.orden == "fase1" else a.sello_fase1), ruta(a.sello_fase2),
        ruta(a.manifiesto_fase1))
    if razones:
        print(f"VEREDICTO NO CONFORME ({a.orden}; esperado {esperado}):")
        for r in razones:
            print(f"  - {r}")
        return 1
    print(f"VEREDICTO CONFORME ({a.orden}): {esperado} · " + json.dumps(datos, ensure_ascii=False, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
