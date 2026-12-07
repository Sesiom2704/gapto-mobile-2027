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
#   v0.2.0 · CADENA DE CUSTODIA (AJ-INC-T4-02, AJ-M2R1-C-01; R-INC-06): run_id propio, sellos de fase 1 y 2
#   (HEAD observado, arbol, instancia, base y OID, herramientas, SHA de la copia de fase 1 y del JUnit) y
#   testsuite gapto_<run_id>. ADMISOR DE RESERVAS (subcomando «disposicion»): PASS / RESERVA ADMITIDA / NO-PASS.
#   v0.3.0 · D2 v3 (dictamen P1 AJ-P1-01..04, 06 y 07; decision 07e):
#   - ADMISOR ESTRICTO (AJ-P1-01): una reserva solo se admite con admitida == True (booleano), nodo exacto, firma
#     exacta (patron anclado con «^»), causa, decision autorizante y receptor no vacios, ningun otro fallo no
#     admitido y rc 1 (fallo ordinario de pytest). rc 2/3/4/5 u otro, <error> (coleccion, setup, interno) o
#     interrupcion nunca se absorben.
#   - COHERENCIA DEL JUNIT (AJ-P1-02): tests/failures/errors/skipped de cada testsuite (y de testsuites si los
#     declara) se reconcilian con los elementos testcase/failure/error/skipped; evidencia vacia, contradictoria o
#     sin atributos -> NO-PASS. Politica de skipped POR FASE declarada en el fichero de fases («ninguno» o
#     «permitidos»); una fase integramente saltada es NO-PASS salvo «todo_saltado_admitido»: true.
#   - COMPLETITUD (AJ-P1-03): subcomando «cierre»: cada fase OBLIGATORIA declarada tiene EXACTAMENTE una
#     disposicion final valida en fases_disposicion.tsv; omision, duplicado, fase no declarada o estado no valido
#     -> NO-PASS (rc 4). Sin VEREDICTO conforme del replay de esta ejecucion -> rc 5.
#   - IDENTIDAD POR FASE (AJ-P1-06): el testsuite se llama gapto_<run_id>__<fase>; el sello de fase
#     (<fase>.sello.json: run_id, fase, seleccion, base y OID observados, SHA del JUnit) debe casar; los modulos
#     del JUnit deben ser los de la seleccion declarada (o, en una seleccion de directorio, su prefijo y un minimo
#     de modulos). Un XML de otra fase de la misma ejecucion no satisface otra.
#   - ROBUSTEZ DE LOS SELLOS (AJ-P1-07): rc 0 exigido en cada observacion SQL; estructura completa; SHA de las 4
#     herramientas (plantilla, lib, veredicto, runner); dos campos ausentes NO son iguales. La salida distingue
#     la garantia de PROCEDIMIENTO (URL de los argumentos) de la OBSERVACION efectiva de la conexion (psql).
#   - «--convencion v2|v1» solo para la revalidacion RETROSPECTIVA en modo lectura de evidencia anterior (sin
#     sellos de fase ni rc de SQL): lo que esa convencion no registra se informa como «no acreditado», nunca se
#     da por bueno.
#   Cualquier discrepancia: «VEREDICTO NO CONFORME» y rc 1. Uso incorrecto: rc 2. Sin base de datos.
# Uso: veredicto_replay.py fase1 --log L --rc N --manifiesto M --head 0356 --commit SHA --run-id R --sello S1
#      veredicto_replay.py fase2 --log L --rc N --manifiesto M --head 0356 --commit SHA --junit J.xml
#           --run-id R --sello-fase1 S1 --sello-fase2 S2 --manifiesto-fase1 M1 [--alcance …] [--primera 0001]
#           [--fase-junit 04_database] [--convencion v3|v2]
#      veredicto_replay.py sellar --etapa fase1|fase2 --salida S --run-id R --head-observado SHA --arbol-limpio 0|1
#           --instancia ADDR|PUERTO|SYSID --base NOMBRE --oid N --herramientas JSON --rc-sql I,B,O
#           [--manifiesto M] [--junit J] [--url-procedimiento BASE]
#      veredicto_replay.py sellar-fase --salida S --run-id R --fase F --base NOMBRE --oid N --rc-sql N
#           --junit J --seleccion T1 [T2 …]
#      veredicto_replay.py disposicion --fase F --rc N --junit J --run-id R --reservas RESERVAS.json
#           --fases FASES.json [--sello-fase S] [--convencion v3|v2|v1]
#      veredicto_replay.py cierre --g G --nombre N --run-id R --fases FASES.json
# Version: 0.1.0 (F06 06-12 D2, mandato a2dc7e75…, decision 06a §1: plantilla corregida del script de suite)
# Version: 0.2.0 (F06 06-12 U1, mandato 1aff709a…, decision 06e: D2 v2, cadena de custodia y admisor de reservas)
# Version: 0.3.0 (F06 07-12, mandato ab324972…, decision 07e: D2 v3, AJ-P1-01..04, 06 y 07)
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

HERRAMIENTAS = ("plantilla", "lib", "veredicto", "runner")
ESTADOS_FINALES = re.compile(r"^(PASS|NO-PASS|RESERVA ADMITIDA [A-Za-z0-9_,-]+)$")
SHA_RE = re.compile(r"^[0-9a-f]{64}$")
COMMIT_RE = re.compile(r"^[0-9a-f]{40}$")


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


def _entero(v) -> int | None:
    try:
        return int(v)
    except (TypeError, ValueError):
        return None


def coherencia_junit(ruta: pathlib.Path) -> tuple[dict, list[str]]:
    """AJ-P1-02: reconcilia los totales declarados con los elementos. Devuelve (contados, razones)."""
    razones: list[str] = []
    try:
        raiz = ET.parse(ruta).getroot()
    except (OSError, ET.ParseError) as exc:
        return {}, [f"JUnit ilegible: {exc}"]
    suites = [raiz] if raiz.tag == "testsuite" else list(raiz.iter("testsuite"))
    if not suites:
        return {}, ["JUnit sin testsuite (evidencia vacia)"]
    contado = {"tests": 0, "failures": 0, "errors": 0, "skipped": 0}
    for s in suites:
        c = {"tests": 0, "failures": 0, "errors": 0, "skipped": 0}
        for tc in s.iter("testcase"):
            c["tests"] += 1
            for x in tc:
                if x.tag == "failure":
                    c["failures"] += 1
                elif x.tag == "error":
                    c["errors"] += 1
                elif x.tag == "skipped":
                    c["skipped"] += 1
        for clave in c:
            declarado = _entero(s.get(clave))
            if declarado is None:
                razones.append(f"testsuite {s.get('name')}: falta o no es entero el atributo {clave}")
            elif declarado != c[clave]:
                razones.append(f"testsuite {s.get('name')}: {clave} declarado {declarado} != elementos {c[clave]} (contradictorio)")
            contado[clave] += c[clave]
    if raiz.tag == "testsuites":
        for clave in contado:
            if raiz.get(clave) is not None and _entero(raiz.get(clave)) != contado[clave]:
                razones.append(f"testsuites: {clave} declarado {raiz.get(clave)} != elementos {contado[clave]}")
    if contado["tests"] == 0:
        razones.append("JUnit sin testcase (evidencia vacia)")
    return contado, razones


def _nombre_suite(run_id: str, fase: str | None = None, convencion: str = "v3") -> str | None:
    if convencion == "v1":
        return None
    if convencion == "v2" or fase is None:
        return f"gapto_{run_id}"
    return f"gapto_{run_id}__{fase}"


def _modulo(classname: str) -> str | None:
    return next((p for p in (classname or "").split(".") if p.startswith("test_")), None)


def _cargar(ruta: pathlib.Path | None, que: str, razones: list[str]) -> dict | None:
    if ruta is None or not ruta.is_file():
        razones.append(f"no existe {que}: {ruta}")
        return None
    try:
        return json.loads(ruta.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        razones.append(f"{que} ilegible: {exc}")
        return None


def _presente(v) -> bool:
    return v is not None and v != "" and v != {} and v != []


def _igual_presente(a, b) -> bool:
    """AJ-P1-07: dos campos ausentes NO son iguales."""
    return _presente(a) and _presente(b) and a == b


def _comprobar_sello(s: dict, etapa: str, run_id: str, commit: str, razones: list[str], convencion: str = "v3") -> None:
    if s.get("etapa") != etapa:
        razones.append(f"sello de {etapa}: etapa {s.get('etapa')}")
    if not _igual_presente(s.get("run_id"), run_id):
        razones.append(f"sello de {etapa}: run_id {s.get('run_id')} != {run_id} (otra ejecucion o evidencia residual)")
    if not _igual_presente(s.get("head_observado"), commit) or not COMMIT_RE.match(str(s.get("head_observado"))):
        razones.append(f"sello de {etapa}: HEAD observado {s.get('head_observado')} != declarado {commit}")
    if s.get("arbol_limpio") is not True:
        razones.append(f"sello de {etapa}: arbol no limpio")
    inst = s.get("instancia") if isinstance(s.get("instancia"), dict) else {}
    if not all(_presente(inst.get(k)) for k in ("direccion", "puerto", "system_identifier")):
        razones.append(f"sello de {etapa}: instancia incompleta (direccion, puerto y system_identifier)")
    base = s.get("base") if isinstance(s.get("base"), dict) else {}
    if not _presente(base.get("nombre")) or not _presente(base.get("oid")):
        razones.append(f"sello de {etapa}: sin base observada (nombre y OID)")
    herr = s.get("herramientas") if isinstance(s.get("herramientas"), dict) else {}
    faltan = [h for h in HERRAMIENTAS if not SHA_RE.match(str(herr.get(h, "")))]
    if faltan:
        razones.append(f"sello de {etapa}: faltan los SHA de herramientas {faltan}")
    if convencion == "v3":
        rcs = s.get("rc_sql")
        if not isinstance(rcs, dict) or set(rcs) != {"instancia", "base", "oid"}:
            razones.append(f"sello de {etapa}: sin rc de las observaciones SQL")
        elif any(v != 0 for v in rcs.values()):
            razones.append(f"sello de {etapa}: observacion SQL con rc distinto de 0: {rcs}")


def comprobar(fase: str, log: pathlib.Path, rc: int, manifiesto: pathlib.Path, head: str, commit: str,
              junit: pathlib.Path | None, alcance: str, primera: str, run_id: str | None = None,
              sello1: pathlib.Path | None = None, sello2: pathlib.Path | None = None,
              manifiesto1: pathlib.Path | None = None, fase_junit: str = "04_database",
              convencion: str = "v3") -> tuple[str, list[str], dict]:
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
            _comprobar_sello(s1, "fase1", run_id, commit, razones, convencion)
            if not _igual_presente(s1.get("manifiesto_sha256"), datos["manifest_sha256"]):
                razones.append("el sello de fase 1 no corresponde a este manifest (SHA distinto)")
            if not _igual_presente((s1.get("base") or {}).get("nombre"), observado.get("base")):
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
    tot, incoherencias = coherencia_junit(junit)
    if incoherencias:
        razones.extend(f"JUnit incoherente: {x}" for x in incoherencias)
        return esperado, razones, datos
    nombres = sorted({s.get("name") for s in _suites(junit)})
    datos["junit_totales"] = tot
    for clave in ("tests", "failures", "errors", "skipped"):
        if _entero(suite.get(clave)) != tot[clave]:
            razones.append(f"JUnit {clave}: manifest {suite.get(clave)} != fichero {tot[clave]}")
    if tot["tests"] == 0 or tot["failures"] or tot["errors"]:
        razones.append(f"JUnit no verde: {tot}")
    if tot["tests"] and tot["skipped"] == tot["tests"]:
        razones.append("JUnit integramente saltado: la fase de la suite del replay no se ejecuto")
    # cadena de custodia
    esperado_nombre = _nombre_suite(run_id or "", fase_junit, convencion)
    if run_id and esperado_nombre is not None and nombres != [esperado_nombre]:
        razones.append(f"el JUnit no es de esta ejecucion y fase: testsuite {nombres} != {esperado_nombre}")
    s1 = _cargar(sello1, "el sello de fase 1", razones)
    s2 = _cargar(sello2, "el sello de fase 2", razones)
    if s1 is None or s2 is None or not run_id:
        return esperado, razones, datos
    _comprobar_sello(s1, "fase1", run_id, commit, razones, convencion)
    _comprobar_sello(s2, "fase2", run_id, commit, razones, convencion)
    for clave in ("instancia", "base", "herramientas"):
        if not _igual_presente(s1.get(clave), s2.get(clave)):
            razones.append(f"{clave} distinta o ausente entre fase 1 y fase 2: {s1.get(clave)} != {s2.get(clave)}")
    if not _igual_presente((s2.get("base") or {}).get("nombre"), observado.get("base")):
        razones.append(f"base sellada {(s2.get('base') or {}).get('nombre')} != base del manifest {observado.get('base')}")
    if not _igual_presente((s2.get("junit") or {}).get("sha256"), datos["junit_sha256"]):
        razones.append("el JUnit aportado no es el sellado tras tests/database (SHA distinto)")
    if manifiesto1 is None or not manifiesto1.is_file():
        razones.append(f"no existe la copia del manifest de fase 1: {manifiesto1}")
    else:
        if not _igual_presente(_sha(manifiesto1), s1.get("manifiesto_sha256")):
            razones.append("la copia del manifest de fase 1 no es la sellada (SHA distinto)")
        try:
            m1 = json.loads(manifiesto1.read_text(encoding="utf-8"))
            if m1.get("resultado") != "PENDIENTE_SUITE":
                razones.append(f"la copia de fase 1 no esta en PENDIENTE_SUITE: {m1.get('resultado')}")
            if not _igual_presente((m1.get("observado") or {}).get("huellas_d111"), observado.get("huellas_d111")):
                razones.append("huellas D-111 distintas o ausentes entre la copia de fase 1 y el manifest final")
        except (OSError, ValueError) as exc:
            razones.append(f"copia del manifest de fase 1 ilegible: {exc}")
    datos["run_id"] = run_id
    datos["custodia"] = {"instancia": s2.get("instancia"), "base": s2.get("base"),
                         "head_observado": s2.get("head_observado"), "herramientas": s2.get("herramientas")}
    datos["garantias"] = {
        "conexion_replay_y_database": "OBSERVADA: psql sobre la base sellada (current_database, OID, system_identifier)"
                                      + ("" if convencion == "v3" else "; rc de las observaciones SQL no registrado (" + convencion + ")"),
        "conexion_de_pytest": "PROCEDIMIENTO: URL de los argumentos del guion (" + str(s2.get("url_procedimiento") or "no registrada") + ")",
    }
    return esperado, razones, datos


def sellar(a) -> int:
    addr, puerto, sysid = (a.instancia.split("|") + ["", "", ""])[:3]
    rcs = [_entero(x) for x in (a.rc_sql or "").split(",")]
    sello = {
        "version": 2, "etapa": a.etapa, "run_id": a.run_id,
        "utc": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "head_observado": a.head_observado, "arbol_limpio": a.arbol_limpio == "1",
        "instancia": {"direccion": addr.strip(), "puerto": puerto.strip(), "system_identifier": sysid.strip()},
        "base": {"nombre": a.base, "oid": a.oid},
        "herramientas": json.loads(a.herramientas),
        "rc_sql": dict(zip(("instancia", "base", "oid"), rcs)) if len(rcs) == 3 else None,
        "url_procedimiento": a.url_procedimiento,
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


def sellar_fase(a) -> int:
    j = pathlib.Path(a.junit)
    sello = {"version": 2, "run_id": a.run_id, "fase": a.fase, "seleccion": list(a.seleccion),
             "base": {"nombre": a.base, "oid": a.oid}, "rc_sql": _entero(a.rc_sql),
             "junit": {"fichero": j.name, "sha256": _sha(j)} if j.is_file() else None,
             "garantia_conexion": "PROCEDIMIENTO (URL de los argumentos de pytest); base y OID OBSERVADOS por psql",
             "utc": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}
    pathlib.Path(a.salida).write_text(json.dumps(sello, indent=1, ensure_ascii=False, sort_keys=True) + "\n",
                                      encoding="utf-8")
    print(f"SELLO DE FASE {a.fase} run_id={a.run_id} base={sello['base']}")
    return 0


def cargar_fases(ruta: pathlib.Path) -> dict:
    spec = json.loads(ruta.read_text(encoding="utf-8"))
    fases = spec.get("fases")
    if not isinstance(fases, list) or not fases:
        raise ValueError("el fichero de fases no declara fases")
    nombres = [f.get("fase") for f in fases]
    if len(set(nombres)) != len(nombres) or not all(nombres):
        raise ValueError(f"fases declaradas duplicadas o sin nombre: {nombres}")
    return {f["fase"]: f for f in fases}


def _reserva_valida(e: dict) -> list[str]:
    """AJ-P1-01: campos exigidos de una reserva para poder admitirla."""
    faltas = []
    if e.get("admitida") is not True:
        faltas.append("admitida no es el booleano true")
    for campo in ("id", "modulo", "causa", "decision", "receptor"):
        if not isinstance(e.get(campo), str) or not e.get(campo).strip():
            faltas.append(f"{campo} vacio")
    if not isinstance(e.get("nodos"), list) or not e.get("nodos"):
        faltas.append("sin nodos exactos")
    if not isinstance(e.get("firma"), str) or not e.get("firma").startswith("^"):
        faltas.append("firma no anclada")
    return faltas


def disposicion(fase: str, rc: int, junit: pathlib.Path, run_id: str, reservas: pathlib.Path,
                fases: pathlib.Path | None = None, sello_fase: pathlib.Path | None = None,
                convencion: str = "v3") -> tuple[str, list[str]]:
    """(estado, detalle): estado PASS | RESERVA ADMITIDA <ids> | NO-PASS."""
    det: list[str] = []
    if fases is None or not fases.is_file():
        return "NO-PASS", [f"sin fichero de fases declaradas: {fases}"]
    try:
        decl = cargar_fases(fases)
    except (OSError, ValueError) as exc:
        return "NO-PASS", [f"fichero de fases ilegible: {exc}"]
    pol = decl.get(fase)
    if pol is None:
        return "NO-PASS", [f"fase {fase} no declarada en {fases.name}"]
    if pol.get("tipo", "pytest") != "pytest":
        return "NO-PASS", [f"fase {fase} declarada como {pol.get('tipo')}: no se dispone con un JUnit"]
    if not junit.is_file():
        return "NO-PASS", [f"sin JUnit de la fase: {junit}"]
    try:
        suites = _suites(junit)
        spec = json.loads(reservas.read_text(encoding="utf-8"))
    except (OSError, ValueError, ET.ParseError) as exc:
        return "NO-PASS", [f"JUnit o reservas ilegibles: {exc}"]
    tot, incoherencias = coherencia_junit(junit)
    if incoherencias:
        return "NO-PASS", [f"JUnit incoherente: {x}" for x in incoherencias]
    # identidad de ejecucion y de fase (AJ-P1-06)
    nombres = sorted({s.get("name") for s in suites})
    esperado_nombre = _nombre_suite(run_id, fase, convencion)
    if esperado_nombre is not None and nombres != [esperado_nombre]:
        return "NO-PASS", [f"JUnit de otra ejecucion o fase: testsuite {nombres} != {esperado_nombre}"]
    if esperado_nombre is None:
        det.append(f"identidad de ejecucion NO ACREDITADA por el JUnit ({convencion}: testsuite {nombres})")
    elif convencion != "v3":
        det.append(f"identidad de fase solo por la seleccion ({convencion}: el testsuite no lleva la fase)")
    modulos = {_modulo(tc.get("classname")) for s in suites for tc in s.iter("testcase")}
    if pol.get("modulos") is not None and modulos != set(pol["modulos"]):
        return "NO-PASS", [f"los modulos del JUnit no son los de la seleccion de {fase}: sobran "
                           f"{sorted(m for m in modulos if m not in set(pol['modulos']))[:5]} faltan "
                           f"{sorted(set(pol['modulos']) - modulos)[:5]}"]
    if pol.get("prefijo") is not None:
        fuera = [tc.get("classname") for s in suites for tc in s.iter("testcase")
                 if not (tc.get("classname") or "").startswith(pol["prefijo"])]
        if fuera:
            return "NO-PASS", [f"testcases fuera de la seleccion de {fase} (prefijo {pol['prefijo']}): {fuera[:3]}"]
    if pol.get("modulos_min") is not None and len(modulos) < int(pol["modulos_min"]):
        return "NO-PASS", [f"{fase}: {len(modulos)} modulos, menos que el minimo declarado {pol['modulos_min']}"]
    if convencion == "v3":
        sf: list[str] = []
        s = _cargar(sello_fase, "el sello de la fase", sf)
        if s is None:
            return "NO-PASS", sf
        if not _igual_presente(s.get("run_id"), run_id) or not _igual_presente(s.get("fase"), fase):
            return "NO-PASS", [f"sello de fase de otra ejecucion o fase: {s.get('run_id')} / {s.get('fase')}"]
        if not _igual_presente((s.get("junit") or {}).get("sha256"), _sha(junit)):
            return "NO-PASS", ["el JUnit no es el sellado para esta fase (SHA distinto)"]
        if not _igual_presente(s.get("seleccion"), pol.get("seleccion")):
            return "NO-PASS", [f"seleccion ejecutada {s.get('seleccion')} != declarada {pol.get('seleccion')}"]
        b = s.get("base") or {}
        if not _presente(b.get("nombre")) or not _presente(b.get("oid")) or s.get("rc_sql") != 0:
            return "NO-PASS", [f"sello de fase sin base efectiva observada: {b} rc_sql={s.get('rc_sql')}"]
        det.append(f"conexion: PROCEDIMIENTO (URL de argumentos) a la base {b.get('nombre')} (OID {b.get('oid')} OBSERVADO)")
    # politica de skipped por fase (AJ-P1-02)
    if tot["skipped"] == tot["tests"] and not pol.get("todo_saltado_admitido", False):
        return "NO-PASS", det + [f"fase integramente saltada ({tot['skipped']} de {tot['tests']}) sin politica que lo autorice"]
    if tot["skipped"] and pol.get("skipped", "ninguno") != "permitidos":
        return "NO-PASS", det + [f"{tot['skipped']} skipped en una fase con politica «{pol.get('skipped', 'ninguno')}»"]
    fallos = []
    for s in suites:
        for tc in s.iter("testcase"):
            for x in tc:
                if x.tag in ("failure", "error"):
                    fallos.append((x.tag, (tc.get("classname") or "").rsplit(".", 1)[-1], tc.get("name") or "",
                                   x.get("message") or ""))
    if not fallos:
        if rc != 0:
            return "NO-PASS", det + [f"rc={rc} sin fallos en el JUnit (incoherente: interrupcion o error de coleccion)"]
        return "PASS", det
    if rc == 0:
        return "NO-PASS", det + ["rc=0 con fallos en el JUnit (incoherente)"]
    if rc != 1:
        return "NO-PASS", det + [f"rc={rc}: no es un fallo ordinario de tests (rc 1); nunca se absorbe con una reserva"]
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
        faltas = _reserva_valida(entrada)
        if faltas:
            no_pass = True
            det.append(f"{nodo}: FALLO IDENTIFICADO {entrada.get('id')} con su firma, reserva NO admisible: {', '.join(faltas)}")
            continue
        admitidas.add(entrada["id"])
        det.append(f"{nodo}: reserva {entrada['id']} (firma, causa {entrada.get('causa')}, decision {entrada.get('decision')}, receptor {entrada.get('receptor')})")
    if no_pass:
        return "NO-PASS", det
    return "RESERVA ADMITIDA " + ",".join(sorted(admitidas)), det


def cierre(g: pathlib.Path, nombre: str, run_id: str, fases: pathlib.Path) -> tuple[int, str, list[str]]:
    """AJ-P1-03: veredicto unico con completitud. (rc, linea final, tabla)."""
    tabla: list[str] = [f"run_id {run_id}"]
    conforme = g / "veredicto_replay_conforme.txt"
    linea_replay = conforme.read_text(encoding="utf-8").splitlines()[0] if conforme.is_file() and conforme.stat().st_size else ""
    tabla.append("replay: " + linea_replay[:120])
    if not linea_replay.startswith("VEREDICTO CONFORME (fase2): PASS_") or f'"run_id": "{run_id}"' not in linea_replay or not run_id:
        return 5, f"SUITE {nombre} NO-PASS: VEREDICTO del replay de esta ejecucion no conforme o ausente (ver 02_veredicto_fase1.txt y 04c_veredicto.txt)", tabla
    try:
        decl = cargar_fases(fases)
    except (OSError, ValueError) as exc:
        return 4, f"SUITE {nombre} NO-PASS: fichero de fases ilegible ({exc}) · run_id {run_id}", tabla
    tsv = g / "fases_disposicion.tsv"
    filas = []
    if tsv.is_file():
        for ln in tsv.read_text(encoding="utf-8").replace("\r", "").splitlines():
            if ln.strip():
                f, _, e = ln.partition("\t")
                filas.append((f.strip(), e.strip()))
    tabla += [f"{f}\t{e}" for f, e in filas]
    problemas: list[str] = []
    vistas: dict[str, list[str]] = {}
    for f, e in filas:
        vistas.setdefault(f, []).append(e)
    obligatorias = [f for f, p in decl.items() if p.get("obligatoria", True)]
    for f in obligatorias:
        if f not in vistas:
            problemas.append(f"{f} (sin disposicion: omitida)")
    for f, es in vistas.items():
        if f not in decl:
            problemas.append(f"{f} (fase no declarada)")
        if len(es) > 1:
            problemas.append(f"{f} (disposicion duplicada x{len(es)})")
        for e in es:
            if not ESTADOS_FINALES.match(e):
                problemas.append(f"{f} (estado no valido «{e}»)")
    no_pass = sorted({f for f, es in vistas.items() for e in es if e == "NO-PASS"})
    if no_pass:
        tabla.append("fases NO-PASS: " + " ".join(no_pass))
    if problemas:
        tabla.append("completitud: " + "; ".join(problemas))
        return 4, f"SUITE {nombre} NO-PASS: completitud de fases no acreditada: {'; '.join(problemas)} · run_id {run_id}", tabla
    if no_pass:
        return 4, f"SUITE {nombre} NO-PASS: fases sin disposicion admitida: {' '.join(no_pass)} · run_id {run_id}", tabla
    reservas = [f"{f} {es[0]}" for f, es in vistas.items() if es[0].startswith("RESERVA ADMITIDA")]
    if reservas:
        return 0, f"SUITE {nombre} PASS CON RESERVAS ADMITIDAS: {';'.join(reservas)} · run_id {run_id} · {linea_replay}", tabla
    return 0, f"SUITE {nombre} PASS · run_id {run_id} · {linea_replay}", tabla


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
        q.add_argument("--fase-junit", default="04_database")
        q.add_argument("--convencion", default="v3", choices=("v3", "v2"))
    s = sub.add_parser("sellar")
    for arg in ("--etapa", "--salida", "--run-id", "--head-observado", "--arbol-limpio", "--instancia", "--base",
                "--oid", "--herramientas"):
        s.add_argument(arg, required=True)
    s.add_argument("--rc-sql", default=None)
    s.add_argument("--manifiesto", default=None)
    s.add_argument("--junit", default=None)
    s.add_argument("--url-procedimiento", default=None)
    sf = sub.add_parser("sellar-fase")
    for arg in ("--salida", "--run-id", "--fase", "--base", "--oid", "--rc-sql", "--junit"):
        sf.add_argument(arg, required=True)
    sf.add_argument("--seleccion", nargs="+", required=True)
    d = sub.add_parser("disposicion")
    d.add_argument("--fase", required=True)
    d.add_argument("--rc", required=True, type=int)
    d.add_argument("--junit", required=True)
    d.add_argument("--run-id", required=True)
    d.add_argument("--reservas", required=True)
    d.add_argument("--fases", default=None)
    d.add_argument("--sello-fase", default=None)
    d.add_argument("--convencion", default="v3", choices=("v3", "v2", "v1"))
    c = sub.add_parser("cierre")
    for arg in ("--g", "--nombre", "--run-id", "--fases"):
        c.add_argument(arg, required=True)
    a = p.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8")  # python -I ignora PYTHONIOENCODING; la salida va a ficheros
    ruta = lambda x: pathlib.Path(x) if x else None  # noqa: E731
    if a.orden == "sellar":
        return sellar(a)
    if a.orden == "sellar-fase":
        return sellar_fase(a)
    if a.orden == "disposicion":
        estado, det = disposicion(a.fase, a.rc, pathlib.Path(a.junit), a.run_id, pathlib.Path(a.reservas),
                                  ruta(a.fases), ruta(a.sello_fase), a.convencion)
        print(f"FASE {a.fase}: {estado}")
        for x in det:
            print(f"  - {x}")
        return 0 if estado == "PASS" else (3 if estado.startswith("RESERVA") else 1)
    if a.orden == "cierre":
        g = pathlib.Path(a.g)
        rc, linea, tabla = cierre(g, a.nombre, a.run_id, pathlib.Path(a.fases))
        (g / "99_veredicto.txt").write_text("\n".join(tabla + [linea]) + "\n", encoding="utf-8")
        print(linea)
        return rc
    if a.orden == "fase2" and not a.junit:
        print("VEREDICTO NO CONFORME (fase2): no se aporto --junit")
        return 1
    esperado, razones, datos = comprobar(
        a.orden, pathlib.Path(a.log), a.rc, pathlib.Path(a.manifiesto), a.head, a.commit, ruta(a.junit), a.alcance,
        a.primera, a.run_id, ruta(a.sello if a.orden == "fase1" else a.sello_fase1), ruta(a.sello_fase2),
        ruta(a.manifiesto_fase1), a.fase_junit, a.convencion)
    if razones:
        print(f"VEREDICTO NO CONFORME ({a.orden}; esperado {esperado}):")
        for r in razones:
            print(f"  - {r}")
        return 1
    print(f"VEREDICTO CONFORME ({a.orden}): {esperado} · " + json.dumps(datos, ensure_ascii=False, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
