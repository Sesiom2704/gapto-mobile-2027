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
#   v0.3.0 · D2 v3 (dictamen P1 AJ-P1-01..04, 06 y 07; decision 07e): admisor estricto, coherencia del JUnit y
#   politica de skipped por fase, completitud de fases («cierre»), testsuite gapto_<run_id>__<fase> y sello de
#   fase, rc de las observaciones SQL y SHA de las 4 herramientas; «--convencion v2|v1» retrospectiva.
#   v0.4.0 · D2 v4 (dictamen P1b AJ-P1B-01..04, 06, 07 y 08; decision 07h). Convencion PROSPECTIVA «v4» por
#   defecto; «--convencion v3|v2|v1» solo para el reprocesado RETROSPECTIVO en modo lectura (lo que esa evidencia
#   no registra se informa «no acreditado por evidencia contemporanea», nunca se da por bueno ni se fabrica):
#   - ADMISOR ACOTADO (AJ-P1B-01): una reserva solo absorbe un fallo si su «fase» es la fase evaluada; si cada
#     condicion de «requiere_entorno» (NOMBRE=VALOR) consta en el ENTORNO OBSERVADO dentro del proceso de pytest
#     de esa fase (sello de fase, plugin d2_observador_pytest); si «condicion_retirada» esta informada; si
#     «vigente» es true; y si el candidato (HEAD sellado de la fase, igual al declarado con --candidato) figura en
#     «candidatos» (guarda previa del mandato: el fichero de reservas autorizado lista sus candidatos). Una
#     reserva de otra fase NO se extiende. Las reservas historicas sin «fase» solo valen en convencion
#     retrospectiva.
#   - DISPOSICION Y RC (AJ-P1B-02): la libreria escribe la fila del TSV a partir del rc del comprobador (rc 0 <->
#     PASS, rc 3 <-> RESERVA ADMITIDA, cualquier otro <-> NO-PASS) con el rc en una tercera columna; «cierre»
#     reconcilia el estado con el rc registrado.
#   - INVENTARIO, COLECCION Y SKIPPED (AJ-P1B-03): «inventario» sella antes de la suite los nodos esperados de
#     cada fase (pytest --collect-only con la misma orden); la disposicion exige que los nodos ejecutados sean
#     EXACTAMENTE los del inventario (ninguna omision ni nodo ajeno) y que cada skipped este en la lista
#     «skipped_autorizados» (modulo y motivo) de la politica «autorizados»; «permitidos» sin lista no vale en v4.
#     «cierre --autorizado A.json» exige que el fichero de fases, el de reservas, el inventario (si el mandato
#     lo fija) y el candidato sean los autorizados por el mandato (SHA-256).
#   - IDENTIDADES (AJ-P1B-04): base del sello de fase = base declarada para la fase; OID = el registrado al crear
#     la base (bases_creadas.tsv) o el del replay; instancia (system_identifier) = la del sello del replay;
#     fase2 exige que el sello de 04_database tenga la base, el OID y la instancia de los sellos de fase 1 y 2.
#   - SELLADO FINAL (AJ-P1B-06): «sellar-manifiesto» escribe 99_manifest_sha256.txt cuando nada escribe ya en
#     la carpeta; «verificar-manifiesto» recalcula cada entrada y rechaza ficheros cambiados, ausentes o nuevos.
#   - JUNIT (AJ-P1B-08): testcases duplicados (misma identidad) y estados contradictorios dentro de un testcase
#     (skipped con failure o error, o dos elementos del mismo estado) -> incoherente.
#   - CONEXION DE PYTEST (AJ-P1B-07): el ENTORNO se OBSERVA dentro del proceso de pytest (plugin); la conexion de
#     los tests sigue siendo PROCEDIMIENTO (no se observa la sesion de los tests; ver el diseno en el handoff).
#   v0.4.1 · D2 v4.1 (dictamen P1c AJ-P1C-01..03; decision 07i):
#   - ALCANCE AUTORIZADO INMUTABLE (AJ-P1C-03): en v4, «disposicion» y «cierre» exigen --autorizado y --autorizado-sha
#     (SHA del alcance tomado al empezar la ejecucion) y comprueban EN CADA FASE que el fichero de alcance es ese y que el
#     fichero de fases y el de reservas CONSUMIDOS tienen el SHA autorizado; cualquier cambio durante la ejecucion -> NO-PASS.
#   - RESULTADO FINAL UNICO (AJ-P1C-02): «cierre» es PROVISIONAL (99_veredicto.txt lo dice); «resultado-final» escribe FUERA
#     de la carpeta sellada 99z_resultado_final.txt, el UNICO vinculante: run_id, veredicto provisional de la suite, parada
#     del cluster, SHA-256 del manifest, su verificacion (recalculada aqui) y rc definitivo. PASS solo si el cierre es PASS
#     (rc 0), la parada esta ACREDITADA y el manifest verifica; si no, NO-PASS. No modifica el manifest sellado.
#   - La parada (AJ-P1C-01) la acredita la libreria (vr_parar_cluster) y se pasa con --parada / --rc-parada.
#   v0.4.2 · D2 v4.2 (dictamen P1d AJ-P1D-01..04; decision 07k):
#   - ALCANCE FIJADO ANTES DE COPIAR (AJ-P1D-02): «comprobar-alcance» verifica un juego alcance/fases/reservas/candidato contra
#     el SHA del alcance que fija el MANDATO (--autorizado-sha); la plantilla lo aplica a los originales (preflight) y a las COPIAS.
#   - IDENTIDAD DEL RESULTADO FINAL (AJ-P1D-03): «resultado-final» vincula en el 99z el run_id (= 00_run_id.txt de la carpeta
#     sellada), el candidato (= 00_identidad.txt), la identidad del instrumento (= 00_herramientas.json), el rc definitivo, el
#     SHA del manifest y la parada de ESTA ejecucion (su run_id); cualquier discrepancia -> NO-PASS. «verificar-resultado-final»
#     es el CONSUMIDOR: comprueba esa identidad contra la ejecucion esperada; sin un 99z valido de esta ejecucion no hay PASS.
#   - ESCRITURA ATOMICA (AJ-P1D-04): el 99z se escribe en un temporal y se enlaza con su nombre sin sobrescribir (un 99z
#     existente -> rc 2, no se toca) y queda en solo lectura.
#   Cualquier discrepancia: «VEREDICTO NO CONFORME» y rc 1. Uso incorrecto: rc 2. Sin base de datos.
# Uso: veredicto_replay.py fase1 --log L --rc N --manifiesto M --head 0356 --commit SHA --run-id R --sello S1
#      veredicto_replay.py fase2 --log L --rc N --manifiesto M --head 0356 --commit SHA --junit J.xml
#           --run-id R --sello-fase1 S1 --sello-fase2 S2 --manifiesto-fase1 M1 --sello-database SD [--alcance …]
#           [--primera 0001] [--fase-junit 04_database] [--convencion v4|v3|v2]
#      veredicto_replay.py sellar --etapa fase1|fase2 --salida S --run-id R --head-observado SHA --arbol-limpio 0|1
#           --instancia ADDR|PUERTO|SYSID --base NOMBRE --oid N --herramientas JSON --rc-sql I,B,O
#           [--manifiesto M] [--junit J] [--url-procedimiento BASE]
#      veredicto_replay.py sellar-fase --salida S --run-id R --fase F --base NOMBRE --oid N --rc-sql N
#           --junit J --seleccion T1 [T2 …] [--head-observado SHA --arbol-limpio 0|1 --instancia ADDR|PUERTO|SYSID
#           --entorno E.json --inventario I.json]
#      veredicto_replay.py inventario --g G --fases FASES.json --run-id R --head SHA
#      veredicto_replay.py disposicion --fase F --rc N --junit J --run-id R --reservas RESERVAS.json
#           --fases FASES.json --sello-fase S --candidato SHA --sello-replay S1 --inventario I.json
#           --bases-creadas B.tsv [--convencion v4|v3|v2|v1]
#      veredicto_replay.py cierre --g G --nombre N --run-id R --fases FASES.json --autorizado A.json
#           [--convencion v4|v3|v2]
#      veredicto_replay.py sellar-manifiesto --g G      veredicto_replay.py verificar-manifiesto --g G
#      veredicto_replay.py resultado-final --g G --nombre N --run-id R --rc-cierre N --rc-parada N --parada P.txt
#           --rc-sellado N --salida 99z_resultado_final.txt
#      (disposicion y cierre v4: ademas --autorizado A.json --autorizado-sha SHA)
#      (v0.4.2) resultado-final: ademas --candidato SHA --herramientas JSON
#      veredicto_replay.py comprobar-alcance --autorizado A.json --autorizado-sha SHA --fases F --reservas R --candidato SHA
#           [--etapa originales|copias]
#      veredicto_replay.py verificar-resultado-final --resultado 99z --g G --nombre N --run-id R --candidato SHA --herramientas JSON
# Version: 0.1.0 (F06 06-12 D2, mandato a2dc7e75…, decision 06a §1: plantilla corregida del script de suite)
# Version: 0.2.0 (F06 06-12 U1, mandato 1aff709a…, decision 06e: D2 v2, cadena de custodia y admisor de reservas)
# Version: 0.3.0 (F06 07-12, mandato ab324972…, decision 07e: D2 v3, AJ-P1-01..04, 06 y 07)
# Version: 0.4.0 (F06 07-12, mandato e7b6bb90…, decision 07h: D2 v4, AJ-P1B-01..04, 06, 07 y 08)
# Version: 0.4.1 (F06 07-12, mandato 0e54e4e7…, decision 07i: D2 v4.1, AJ-P1C-01..03)
# Version: 0.4.2 (F06 07-12, mandato fef3026e…, decision 07k: D2 v4.2, AJ-P1D-02..04)
# ============================================================
from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import os
import pathlib
import re
import stat
import sys
import xml.etree.ElementTree as ET

HERRAMIENTAS = ("plantilla", "lib", "veredicto", "runner")
ESTADOS_FINALES = re.compile(r"^(PASS|NO-PASS|RESERVA ADMITIDA [A-Za-z0-9_,-]+)$")
SHA_RE = re.compile(r"^[0-9a-f]{64}$")
COMMIT_RE = re.compile(r"^[0-9a-f]{40}$")
RETRO = ("v3", "v2", "v1")
NO_ACREDITADO = "no acreditado por evidencia contemporanea"
MANIFIESTO = "99_manifest_sha256.txt"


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
    """AJ-P1-02 y AJ-P1B-08: reconcilia los totales declarados con los elementos; rechaza testcases duplicados y
    estados contradictorios dentro de un testcase. Devuelve (contados, razones)."""
    razones: list[str] = []
    try:
        raiz = ET.parse(ruta).getroot()
    except (OSError, ET.ParseError) as exc:
        return {}, [f"JUnit ilegible: {exc}"]
    suites = [raiz] if raiz.tag == "testsuite" else list(raiz.iter("testsuite"))
    if not suites:
        return {}, ["JUnit sin testsuite (evidencia vacia)"]
    contado = {"tests": 0, "failures": 0, "errors": 0, "skipped": 0}
    vistos: dict[tuple[str, str], int] = {}
    for s in suites:
        c = {"tests": 0, "failures": 0, "errors": 0, "skipped": 0}
        for tc in s.iter("testcase"):
            c["tests"] += 1
            ident = (tc.get("classname") or "", tc.get("name") or "")
            vistos[ident] = vistos.get(ident, 0) + 1
            estados = [x.tag for x in tc if x.tag in ("failure", "error", "skipped")]
            for x in estados:
                c[{"failure": "failures", "error": "errors", "skipped": "skipped"}[x]] += 1
            # AJ-P1B-08: skipped junto a failure/error, o el mismo estado repetido, es contradictorio. failure + error
            # es la forma legitima de pytest (fallo del test y error del teardown) y ya es NO-PASS por el error.
            if "skipped" in estados and len(estados) > 1 or any(estados.count(e) > 1 for e in set(estados)):
                razones.append(f"testcase {ident[0]}::{ident[1]} con estados contradictorios {estados}")
        for clave in c:
            declarado = _entero(s.get(clave))
            if declarado is None:
                razones.append(f"testsuite {s.get('name')}: falta o no es entero el atributo {clave}")
            elif declarado != c[clave]:
                razones.append(f"testsuite {s.get('name')}: {clave} declarado {declarado} != elementos {c[clave]} (contradictorio)")
            contado[clave] += c[clave]
    duplicados = sorted(f"{a}::{b} x{n}" for (a, b), n in vistos.items() if n > 1)
    if duplicados:
        razones.append(f"testcases duplicados (misma identidad): {duplicados[:5]}")
    if raiz.tag == "testsuites":
        for clave in contado:
            if raiz.get(clave) is not None and _entero(raiz.get(clave)) != contado[clave]:
                razones.append(f"testsuites: {clave} declarado {raiz.get(clave)} != elementos {contado[clave]}")
    if contado["tests"] == 0:
        razones.append("JUnit sin testcase (evidencia vacia)")
    return contado, razones


def _nombre_suite(run_id: str, fase: str | None = None, convencion: str = "v4") -> str | None:
    if convencion == "v1":
        return None
    if convencion == "v2" or fase is None:
        return f"gapto_{run_id}"
    return f"gapto_{run_id}__{fase}"


def _modulo(classname: str) -> str | None:
    return next((p for p in (classname or "").split(".") if p.startswith("test_")), None)


def identidad_de_nodo(nodeid: str) -> tuple[str, str]:
    """(classname, name) que pytest escribe en el JUnit para un nodeid (mangle_test_address de _pytest.junitxml)."""
    ruta, corchete, params = nodeid.partition("[")
    nombres = ruta.split("::")
    nombres[0] = re.sub(r"\.py$", "", nombres[0].replace("/", "."))
    nombres[-1] += corchete + params
    return ".".join(nombres[:-1]), nombres[-1]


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


def _sysid(s: dict | None) -> str | None:
    inst = (s or {}).get("instancia")
    return inst.get("system_identifier") if isinstance(inst, dict) else None


def _comprobar_sello(s: dict, etapa: str, run_id: str, commit: str, razones: list[str], convencion: str = "v4") -> None:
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
    if convencion in ("v4", "v3"):
        rcs = s.get("rc_sql")
        if not isinstance(rcs, dict) or set(rcs) != {"instancia", "base", "oid"}:
            razones.append(f"sello de {etapa}: sin rc de las observaciones SQL")
        elif any(v != 0 for v in rcs.values()):
            razones.append(f"sello de {etapa}: observacion SQL con rc distinto de 0: {rcs}")


def comprobar(fase: str, log: pathlib.Path, rc: int, manifiesto: pathlib.Path, head: str, commit: str,
              junit: pathlib.Path | None, alcance: str, primera: str, run_id: str | None = None,
              sello1: pathlib.Path | None = None, sello2: pathlib.Path | None = None,
              manifiesto1: pathlib.Path | None = None, fase_junit: str = "04_database",
              convencion: str = "v4", sello_database: pathlib.Path | None = None) -> tuple[str, list[str], dict]:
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
    # AJ-P1B-04: el sello de la fase de tests/database debe ser de la MISMA base, OID e instancia que el replay
    notas: list[str] = []
    if convencion != "v4" and sello_database is not None and not sello_database.is_file():
        sello_database = None
    if sello_database is None and convencion != "v4":
        notas.append(f"sello de {fase_junit}: no aportado ({NO_ACREDITADO})")
    else:
        sd = _cargar(sello_database, f"el sello de {fase_junit}", razones)
        if sd is not None:
            if not _igual_presente(sd.get("run_id"), run_id) or not _igual_presente(sd.get("fase"), fase_junit):
                razones.append(f"sello de {fase_junit}: de otra ejecucion o fase ({sd.get('run_id')} / {sd.get('fase')})")
            for s, et in ((s1, "fase 1"), (s2, "fase 2")):
                if not _igual_presente(sd.get("base"), s.get("base")):
                    razones.append(f"base u OID del sello de {fase_junit} {sd.get('base')} != sello de {et} {s.get('base')}")
            if _presente(_sysid(sd)):
                if not _igual_presente(_sysid(sd), _sysid(s2)):
                    razones.append(f"instancia del sello de {fase_junit} {_sysid(sd)} != replay {_sysid(s2)}")
            elif convencion == "v4":
                razones.append(f"sello de {fase_junit} sin instancia observada")
            else:
                notas.append(f"instancia del sello de {fase_junit}: {NO_ACREDITADO} (sello {convencion})")
            if not _igual_presente((sd.get("junit") or {}).get("sha256"), datos["junit_sha256"]):
                razones.append(f"el JUnit aportado no es el sellado en el sello de {fase_junit}")
    datos["run_id"] = run_id
    datos["custodia"] = {"instancia": s2.get("instancia"), "base": s2.get("base"),
                         "head_observado": s2.get("head_observado"), "herramientas": s2.get("herramientas")}
    datos["garantias"] = {
        "conexion_replay_y_database": "OBSERVADA: psql sobre la base sellada (current_database, OID, system_identifier)"
                                      + ("" if convencion in ("v4", "v3") else "; rc de las observaciones SQL no registrado (" + convencion + ")"),
        "conexion_de_pytest": "PROCEDIMIENTO: URL de los argumentos del guion (" + str(s2.get("url_procedimiento") or "no registrada") + ")",
    }
    if notas:
        datos["notas"] = notas
    if convencion != "v4":
        datos["convencion"] = f"RETROSPECTIVA {convencion}"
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
    sello = {"version": 3 if a.head_observado else 2, "run_id": a.run_id, "fase": a.fase, "seleccion": list(a.seleccion),
             "base": {"nombre": a.base, "oid": a.oid}, "rc_sql": _entero(a.rc_sql),
             "junit": {"fichero": j.name, "sha256": _sha(j)} if j.is_file() else None,
             "garantia_conexion": "PROCEDIMIENTO (URL de los argumentos de pytest); base, OID e instancia OBSERVADOS por psql",
             "utc": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}
    if a.head_observado:
        addr, puerto, sysid = ((a.instancia or "").split("|") + ["", "", ""])[:3]
        sello["head_observado"] = a.head_observado
        sello["arbol_limpio"] = a.arbol_limpio == "1"
        sello["instancia"] = {"direccion": addr.strip(), "puerto": puerto.strip(), "system_identifier": sysid.strip()}
    if a.entorno:
        e = pathlib.Path(a.entorno)
        if e.is_file():
            try:
                sello["entorno"] = json.loads(e.read_text(encoding="utf-8"))
                sello["entorno_sha256"] = _sha(e)
            except (OSError, ValueError):
                sello["entorno"] = None
        else:
            sello["entorno"] = None
    if a.inventario:
        i = pathlib.Path(a.inventario)
        sello["inventario_sha256"] = _sha(i) if i.is_file() else None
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


def nodos_de_coleccion(texto: str) -> list[str]:
    """Nodeids de la salida de «pytest --collect-only -q» (lineas con «::»; sin el resumen)."""
    return [ln.strip() for ln in texto.replace("\r", "").splitlines() if "::" in ln and not ln.startswith((" ", "<"))]


def inventario(g: pathlib.Path, fases: pathlib.Path, run_id: str, head: str) -> tuple[int, str]:
    """AJ-P1B-03: 00_inventario.json con los nodos esperados de cada fase pytest (00_inv_<fase>.txt), antes de la suite."""
    decl = cargar_fases(fases)
    out = {"version": 1, "run_id": run_id, "head": head, "contemporaneo": True,
           "origen": "pytest --collect-only -q con la misma orden y entorno de cada fase, antes de ejecutar la suite",
           "fases": {}}
    faltan = []
    for f, p in decl.items():
        if p.get("tipo", "pytest") != "pytest":
            continue
        t = g / f"00_inv_{f}.txt"
        if not t.is_file() or not nodos_de_coleccion(t.read_text(encoding="utf-8")):
            faltan.append(f)
            continue
        out["fases"][f] = {"fichero": t.name, "sha256": _sha(t), "nodos": len(nodos_de_coleccion(t.read_text(encoding="utf-8")))}
    if faltan:
        return 1, f"INVENTARIO NO CONFORME: fases sin coleccion: {faltan}"
    (g / "00_inventario.json").write_text(json.dumps(out, indent=1, ensure_ascii=False, sort_keys=True) + "\n", encoding="utf-8")
    return 0, f"INVENTARIO {len(out['fases'])} fases · sha256 {_sha(g / '00_inventario.json')}"


def _reserva_valida(e: dict, convencion: str = "v4") -> tuple[list[str], list[str]]:
    """AJ-P1-01 y AJ-P1B-01: (faltas que impiden admitir, notas retrospectivas)."""
    faltas: list[str] = []
    notas: list[str] = []
    if e.get("admitida") is not True:
        faltas.append("admitida no es el booleano true")
    for campo in ("id", "modulo", "causa", "decision", "receptor"):
        if not isinstance(e.get(campo), str) or not e.get(campo).strip():
            faltas.append(f"{campo} vacio")
    if not isinstance(e.get("nodos"), list) or not e.get("nodos"):
        faltas.append("sin nodos exactos")
    if not isinstance(e.get("firma"), str) or not e.get("firma").startswith("^"):
        faltas.append("firma no anclada")
    prospectiva = convencion == "v4"
    if "fase" in e or prospectiva:
        if not isinstance(e.get("fase"), str) or not e.get("fase").strip():
            faltas.append("sin fase autorizada (reserva historica: solo en convencion retrospectiva)")
    else:
        notas.append(f"reserva historica sin fase (convencion retrospectiva {convencion})")
    if "condicion_retirada" in e or prospectiva:
        if not isinstance(e.get("condicion_retirada"), str) or not e.get("condicion_retirada").strip():
            faltas.append("condicion_retirada vacia")
    else:
        notas.append(f"sin condicion_retirada ({NO_ACREDITADO}; convencion {convencion})")
    if "vigente" in e or prospectiva:
        if e.get("vigente") is not True:
            faltas.append("reserva no vigente (vigente no es true: retirada)")
    if "candidatos" in e or prospectiva:
        c = e.get("candidatos")
        if not isinstance(c, list) or not c or not all(COMMIT_RE.match(str(x)) for x in c):
            faltas.append("sin candidatos autorizados (lista de SHA de 40)")
    else:
        notas.append(f"vigencia por candidato {NO_ACREDITADO} (el fichero de reservas no lista candidatos)")
    return faltas, notas


def _condiciones_entorno(e: dict) -> list[tuple[str, str]]:
    req = e.get("requiere_entorno")
    if not req:
        return []
    partes = req if isinstance(req, list) else re.split(r"[\s,;]+", str(req).strip())
    out = []
    for p in partes:
        if p:
            n, igual, v = p.partition("=")
            out.append((n.strip(), v.strip() if igual else ""))
    return out


def _skipped_autorizado(pol: dict, modulo: str | None, motivo: str) -> bool:
    for a in pol.get("skipped_autorizados") or []:
        try:
            if re.fullmatch(a["modulo"], modulo or "") and re.match(a["motivo"], motivo or ""):
                return True
        except (KeyError, re.error, TypeError):
            return False
    return False


def _bases_creadas(ruta: pathlib.Path | None) -> dict[str, list[str]]:
    out: dict[str, list[str]] = {}
    if ruta is not None and ruta.is_file():
        for ln in ruta.read_text(encoding="utf-8").replace("\r", "").splitlines():
            n, _, oid = ln.partition("\t")
            if n.strip():
                out.setdefault(n.strip(), []).append(oid.strip())
    return out


def disposicion(fase: str, rc: int, junit: pathlib.Path, run_id: str, reservas: pathlib.Path,
                fases: pathlib.Path | None = None, sello_fase: pathlib.Path | None = None,
                convencion: str = "v4", candidato: str | None = None, sello_replay: pathlib.Path | None = None,
                inventario_json: pathlib.Path | None = None, bases_creadas: pathlib.Path | None = None,
                autorizado: pathlib.Path | None = None, autorizado_sha: str | None = None) -> tuple[str, list[str]]:
    """(estado, detalle): estado PASS | RESERVA ADMITIDA <ids> | NO-PASS."""
    det: list[str] = []
    v4 = convencion == "v4"
    if convencion in RETRO:
        det.append(f"CONVENCION RETROSPECTIVA {convencion}: lectura de evidencia anterior; no certifica prospectivamente")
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
    if not v4:  # retrospectiva: lo que la evidencia anterior no trae se informa, no se exige
        sello_replay = sello_replay if sello_replay is not None and sello_replay.is_file() else None
        inventario_json = inventario_json if inventario_json is not None and inventario_json.is_file() else None
    if v4:  # AJ-P1C-03: el alcance consumido en ESTA fase es el autorizado al empezar
        r = alcance_consumido(autorizado, autorizado_sha, fases, reservas)
        if r:
            return "NO-PASS", r
    if v4 and (not candidato or not COMMIT_RE.match(candidato)):
        return "NO-PASS", [f"sin --candidato (SHA de 40) declarado por el mandato: {candidato}"]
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
    elif convencion not in ("v4", "v3"):
        det.append(f"identidad de fase solo por la seleccion ({convencion}: el testsuite no lleva la fase)")
    testcases = [tc for s in suites for tc in s.iter("testcase")]
    modulos = {_modulo(tc.get("classname")) for tc in testcases}
    if pol.get("modulos") is not None and modulos != set(pol["modulos"]):
        return "NO-PASS", [f"los modulos del JUnit no son los de la seleccion de {fase}: sobran "
                           f"{sorted(m for m in modulos if m not in set(pol['modulos']))[:5]} faltan "
                           f"{sorted(set(pol['modulos']) - modulos)[:5]}"]
    if pol.get("prefijo") is not None:
        fuera = [tc.get("classname") for tc in testcases if not (tc.get("classname") or "").startswith(pol["prefijo"])]
        if fuera:
            return "NO-PASS", [f"testcases fuera de la seleccion de {fase} (prefijo {pol['prefijo']}): {fuera[:3]}"]
    if pol.get("modulos_min") is not None and len(modulos) < int(pol["modulos_min"]):
        return "NO-PASS", [f"{fase}: {len(modulos)} modulos, menos que el minimo declarado {pol['modulos_min']}"]
    s: dict | None = None
    if convencion in ("v4", "v3"):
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
        # AJ-P1B-04: identidades esperadas frente a observadas
        r = _identidades(fase, pol, s, convencion, candidato, sello_replay, bases_creadas, det)
        if r:
            return "NO-PASS", det + r
        det.append(f"conexion de los tests: PROCEDIMIENTO (URL de argumentos) a la base {b.get('nombre')} (OID {b.get('oid')} OBSERVADO por psql)")
    # AJ-P1B-03: inventario de nodos esperado frente a ejecutados
    r = _reconciliar_inventario(fase, testcases, s, convencion, inventario_json, det)
    if r:
        return "NO-PASS", det + r
    # politica de skipped por fase (AJ-P1-02 y AJ-P1B-03)
    if tot["skipped"] == tot["tests"] and not pol.get("todo_saltado_admitido", False):
        return "NO-PASS", det + [f"fase integramente saltada ({tot['skipped']} de {tot['tests']}) sin politica que lo autorice"]
    if tot["skipped"]:
        politica = pol.get("skipped", "ninguno")
        if politica == "autorizados":
            no_aut = [f"{tc.get('classname')}::{tc.get('name')} ({(x.get('message') or '')[:60]})"
                      for tc in testcases for x in tc if x.tag == "skipped"
                      and not _skipped_autorizado(pol, _modulo(tc.get("classname")), x.get("message") or "")]
            if no_aut:
                return "NO-PASS", det + [f"{len(no_aut)} skipped fuera de la lista autorizada de {fase}: {no_aut[:3]}"]
            det.append(f"{tot['skipped']} skipped, todos en la lista autorizada de la fase")
        elif politica == "permitidos" and not v4:
            det.append(f"{tot['skipped']} skipped con politica «permitidos» (sin lista; convencion {convencion})")
        elif politica == "permitidos":
            return "NO-PASS", det + [f"{tot['skipped']} skipped con politica «permitidos» sin lista de skipped autorizados: no admitida en v4"]
        else:
            return "NO-PASS", det + [f"{tot['skipped']} skipped en una fase con politica «{politica}»"]
    fallos = []
    for tc in testcases:
        for x in tc:
            if x.tag in ("failure", "error"):
                fallos.append((x.tag, (tc.get("classname") or "").rsplit(".", 1)[-1], tc.get("name") or "", x.get("message") or ""))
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
        coinciden = [e for e in spec if e.get("modulo") == modulo and nombre in e.get("nodos", [])]
        if tag != "failure":
            no_pass = True; det.append(f"{nodo}: <{tag}> (un error nunca es reserva)"); continue
        if not coinciden:
            no_pass = True; det.append(f"{nodo}: fallo sin reserva"); continue
        # AJ-P1B-01: la reserva NO se extiende a otra fase
        entrada = next((e for e in coinciden if e.get("fase") == fase), None)
        if entrada is None and not v4:
            entrada = next((e for e in coinciden if "fase" not in e), None)
        if entrada is None:
            no_pass = True
            det.append(f"{nodo}: reserva {[e.get('id') for e in coinciden]} de la fase {[e.get('fase') for e in coinciden]}: no se extiende a {fase}")
            continue
        if not re.search(entrada["firma"], msg):
            no_pass = True; det.append(f"{nodo}: firma distinta de la esperada de {entrada['id']}"); continue
        faltas, notas = _reserva_valida(entrada, convencion)
        faltas += _alcance_reserva(entrada, s, candidato, convencion, notas)
        if faltas:
            no_pass = True
            det.append(f"{nodo}: FALLO IDENTIFICADO {entrada.get('id')} con su firma, reserva NO admisible: {', '.join(faltas)}")
            continue
        admitidas.add(entrada["id"])
        det.append(f"{nodo}: reserva {entrada['id']} (fase {entrada.get('fase', 'sin fase')}, firma, causa {entrada.get('causa')}, "
                   f"decision {entrada.get('decision')}, receptor {entrada.get('receptor')})" + (f" · NOTAS: {'; '.join(notas)}" if notas else ""))
    if no_pass:
        return "NO-PASS", det
    return "RESERVA ADMITIDA " + ",".join(sorted(admitidas)), det


def _alcance_reserva(e: dict, s: dict | None, candidato: str | None, convencion: str, notas: list[str]) -> list[str]:
    """AJ-P1B-01: entorno efectivo y vigencia para el candidato."""
    faltas: list[str] = []
    conds = _condiciones_entorno(e)
    entorno = (s or {}).get("entorno")
    if conds:
        if isinstance(entorno, dict) and str(entorno.get("origen", "")).startswith("OBSERVADA"):
            vis = entorno.get("variables_vinculantes") or {}
            for n, v in conds:
                if vis.get(n) != v:
                    faltas.append(f"entorno: requiere {n}={v} y la fase observo {n}={vis.get(n, '<ausente>')}")
        elif convencion == "v4":
            faltas.append(f"entorno: requiere {e.get('requiere_entorno')} y el sello de fase no trae el entorno OBSERVADO")
        else:
            notas.append(f"entorno {e.get('requiere_entorno')}: {NO_ACREDITADO} (sello {convencion} sin entorno observado)")
    if "candidatos" in e or convencion == "v4":
        cands = e.get("candidatos") if isinstance(e.get("candidatos"), list) else []
        if not candidato:
            if convencion == "v4":
                faltas.append("sin candidato declarado")
            else:
                notas.append(f"candidato {NO_ACREDITADO}")
        elif candidato not in cands:
            faltas.append(f"reserva no vigente para el candidato {candidato[:12]} (candidatos {[c[:12] for c in cands]})")
    return faltas


def _identidades(fase: str, pol: dict, s: dict, convencion: str, candidato: str | None, sello_replay: pathlib.Path | None,
                 bases_creadas: pathlib.Path | None, det: list[str]) -> list[str]:
    """AJ-P1B-04: HEAD, base, OID e instancia esperados frente a los observados en el sello de fase."""
    v4 = convencion == "v4"
    r: list[str] = []
    sr: dict | None = None
    if sello_replay is not None or v4:
        sr = _cargar(sello_replay, "el sello del replay (fase 1)", r)
        if sr is None:
            return r
    if _presente(s.get("head_observado")):
        if not candidato or s.get("head_observado") != candidato:
            r.append(f"HEAD observado en la fase {s.get('head_observado')} != candidato {candidato}")
        if True is not s.get("arbol_limpio"):
            r.append("arbol no limpio en la fase")
    elif v4:
        r.append("sello de fase sin HEAD observado")
    elif sr is not None and candidato:
        if sr.get("head_observado") != candidato:
            r.append(f"HEAD del replay {sr.get('head_observado')} != candidato {candidato}")
        else:
            det.append(f"HEAD de la fase: {NO_ACREDITADO} en el sello de fase; el del replay es el candidato {candidato[:12]}")
    else:
        det.append(f"HEAD de la fase: {NO_ACREDITADO} (sello {convencion} sin HEAD; sin sello del replay o candidato)")
    b = s.get("base") or {}
    if _presente(pol.get("base")):
        if b.get("nombre") != pol["base"]:
            r.append(f"base observada {b.get('nombre')} != base declarada para {fase} {pol['base']}")
    elif v4:
        r.append(f"el fichero de fases no declara la base de {fase}")
    else:
        det.append(f"base esperada de {fase}: {NO_ACREDITADO} (fases sin base declarada)")
    if sr is not None and (sr.get("base") or {}).get("nombre") == b.get("nombre"):
        if not _igual_presente((sr.get("base") or {}).get("oid"), b.get("oid")):
            r.append(f"OID observado {b.get('oid')} != OID de la base del replay {(sr.get('base') or {}).get('oid')}")
    else:
        creadas = _bases_creadas(bases_creadas).get(str(b.get("nombre")))
        if creadas is None:
            if v4:
                r.append(f"la base {b.get('nombre')} no consta en bases_creadas.tsv (OID esperado desconocido)")
            else:
                det.append(f"OID esperado de {b.get('nombre')}: {NO_ACREDITADO}")
        elif len(creadas) != 1 or creadas[0] != str(b.get("oid")):
            r.append(f"OID observado {b.get('oid')} != OID registrado al crear {b.get('nombre')} {creadas}")
    if _presente(_sysid(s)):
        if sr is None:
            det.append(f"instancia de la fase {_sysid(s)}: sin sello del replay para contrastarla ({NO_ACREDITADO})")
        elif not _igual_presente(_sysid(s), _sysid(sr)):
            r.append(f"instancia observada {_sysid(s)} != instancia del replay {_sysid(sr)}")
    elif v4:
        r.append("sello de fase sin instancia observada")
    else:
        det.append(f"instancia de la fase: {NO_ACREDITADO} (sello {convencion})")
    return r


def _reconciliar_inventario(fase: str, testcases: list, s: dict | None, convencion: str,
                            inventario_json: pathlib.Path | None, det: list[str]) -> list[str]:
    """AJ-P1B-03: nodos ejecutados == nodos del inventario sellado de la fase."""
    if inventario_json is None and convencion != "v4":
        det.append(f"inventario de nodos de {fase}: {NO_ACREDITADO}")
        return []
    r: list[str] = []
    inv = _cargar(inventario_json, "el inventario de nodos", r)
    if inv is None:
        return r
    ent = (inv.get("fases") or {}).get(fase)
    if not isinstance(ent, dict):
        return [f"el inventario no trae la fase {fase}"]
    fich = inventario_json.parent / str(ent.get("fichero"))
    if not fich.is_file() or _sha(fich) != ent.get("sha256"):
        return [f"inventario de {fase}: fichero {ent.get('fichero')} ausente o con SHA distinto del sellado"]
    if s is not None and _presente(s.get("inventario_sha256")):
        if s.get("inventario_sha256") != _sha(inventario_json):
            return ["el inventario no es el sellado en el sello de fase (SHA distinto)"]
    elif convencion == "v4":
        return ["el sello de fase no cita el SHA del inventario"]
    esperados = {identidad_de_nodo(n) for n in nodos_de_coleccion(fich.read_text(encoding="utf-8"))}
    ejecutados = {(tc.get("classname") or "", tc.get("name") or "") for tc in testcases}
    faltan = sorted(esperados - ejecutados)
    sobran = sorted(ejecutados - esperados)
    if faltan or sobran:
        return [f"nodos de {fase} distintos del inventario: {len(faltan)} omitidos {[a + '::' + b for a, b in faltan[:3]]}, "
                f"{len(sobran)} ajenos {[a + '::' + b for a, b in sobran[:3]]}"]
    origen = "" if inv.get("contemporaneo") is True else " (inventario RECONSTRUIDO, no contemporaneo)"
    det.append(f"inventario: {len(esperados)} nodos esperados = ejecutados{origen}")
    return []


def alcance_consumido(autorizado: pathlib.Path | None, autorizado_sha: str | None, fases: pathlib.Path | None,
                      reservas: pathlib.Path | None) -> list[str]:
    """AJ-P1C-03: el alcance consumido AHORA es el autorizado al empezar (SHA del fichero de alcance, de fases y de reservas)."""
    if autorizado is None or not autorizado.is_file():
        return [f"sin fichero de alcance autorizado: {autorizado}"]
    if not autorizado_sha or not SHA_RE.match(autorizado_sha):
        return ["sin SHA del alcance autorizado tomado al empezar la ejecucion (--autorizado-sha)"]
    if _sha(autorizado) != autorizado_sha:
        return ["el fichero de alcance autorizado ha cambiado durante la ejecucion (SHA distinto del inicial)"]
    try:
        aut = json.loads(autorizado.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        return [f"alcance autorizado ilegible: {exc}"]
    r = []
    for clave, f in (("fases", fases), ("reservas", reservas)):
        esperado = (aut.get(clave) or {}).get("sha256")
        if f is None or not f.is_file() or _sha(f) != esperado:
            r.append(f"el fichero de {clave} consumido ({getattr(f, 'name', f)}) no es el autorizado (SHA distinto: cambiado durante la ejecucion o ajeno)")
    return r


def _leer_autorizado(ruta: pathlib.Path | None, g: pathlib.Path, fases: pathlib.Path, problemas: list[str]) -> None:
    """AJ-P1B-03: fichero de fases, de reservas, inventario y candidato AUTORIZADOS por el mandato (SHA-256)."""
    aut = _cargar(ruta, "el fichero de alcance autorizado (--autorizado)", problemas)
    if aut is None:
        return
    for clave, fichero in (("fases", g / "00_fases.json"), ("reservas", g / "00_reservas.json")):
        esperado = (aut.get(clave) or {}).get("sha256")
        if not SHA_RE.match(str(esperado)):
            problemas.append(f"el alcance autorizado no fija el SHA de {clave}")
        elif not fichero.is_file() or _sha(fichero) != esperado:
            problemas.append(f"{fichero.name} no es el autorizado ({clave}: SHA distinto o ausente)")
    if fases.is_file() and _sha(fases) != (aut.get("fases") or {}).get("sha256"):
        problemas.append(f"el fichero de fases del cierre {fases.name} no es el autorizado")
    if aut.get("inventario_sha256") is not None:
        inv = g / "00_inventario.json"
        if not inv.is_file() or _sha(inv) != aut["inventario_sha256"]:
            problemas.append("00_inventario.json no es el inventario autorizado")
    cand = aut.get("candidato")
    s2 = g / "sello_fase2.json"
    try:
        head = json.loads(s2.read_text(encoding="utf-8")).get("head_observado") if s2.is_file() else None
    except (OSError, ValueError):
        head = None
    if not COMMIT_RE.match(str(cand)) or head != cand:
        problemas.append(f"candidato autorizado {cand} != HEAD sellado del replay {head}")


def cierre(g: pathlib.Path, nombre: str, run_id: str, fases: pathlib.Path, autorizado: pathlib.Path | None = None,
           convencion: str = "v4", autorizado_sha: str | None = None) -> tuple[int, str, list[str]]:
    """AJ-P1-03 y AJ-P1B-02/03: veredicto unico con completitud y rc reconciliado. (rc, linea final, tabla)."""
    pre = "" if convencion == "v4" else f"[RETROSPECTIVA {convencion}] "
    tabla: list[str] = [f"run_id {run_id}"] + ([f"convencion RETROSPECTIVA {convencion}"] if pre else [])
    conforme = g / "veredicto_replay_conforme.txt"
    linea_replay = conforme.read_text(encoding="utf-8").splitlines()[0] if conforme.is_file() and conforme.stat().st_size else ""
    tabla.append("replay: " + linea_replay[:120])
    if not linea_replay.startswith("VEREDICTO CONFORME (fase2): PASS_") or f'"run_id": "{run_id}"' not in linea_replay or not run_id:
        return 5, f"{pre}SUITE {nombre} NO-PASS: VEREDICTO del replay de esta ejecucion no conforme o ausente (ver 02_veredicto_fase1.txt y 04c_veredicto.txt)", tabla
    try:
        decl = cargar_fases(fases)
    except (OSError, ValueError) as exc:
        return 4, f"{pre}SUITE {nombre} NO-PASS: fichero de fases ilegible ({exc}) · run_id {run_id}", tabla
    problemas: list[str] = []
    if convencion == "v4":
        _leer_autorizado(autorizado, g, fases, problemas)
        if autorizado is not None and autorizado.is_file() and (not autorizado_sha or _sha(autorizado) != autorizado_sha):
            problemas.append("el fichero de alcance autorizado no es el tomado al empezar la ejecucion (--autorizado-sha)")
    tsv = g / "fases_disposicion.tsv"
    filas = []
    if tsv.is_file():
        for ln in tsv.read_text(encoding="utf-8").replace("\r", "").splitlines():
            if ln.strip():
                partes = ln.split("\t")
                filas.append((partes[0].strip(), partes[1].strip() if len(partes) > 1 else "",
                              partes[2].strip() if len(partes) > 2 else None, len(partes)))
    tabla += [f"{f}\t{e}" + (f"\trc {r}" if r is not None else "") for f, e, r, _ in filas]
    vistas: dict[str, list[str]] = {}
    for f, e, r, n in filas:
        vistas.setdefault(f, []).append(e)
        # AJ-P1B-02: el estado debe corresponder al rc registrado del comprobador
        if r is None:
            if convencion == "v4":
                problemas.append(f"{f} (sin rc registrado del comprobador)")
        elif n > 3 or not re.fullmatch(r"-?\d+", r):
            problemas.append(f"{f} (rc registrado no valido «{r}»)")
        elif (e == "PASS") != (r == "0") or e.startswith("RESERVA ADMITIDA") != (r == "3"):
            problemas.append(f"{f} (estado «{e}» incompatible con el rc {r} del comprobador)")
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
        return 4, f"{pre}SUITE {nombre} NO-PASS: completitud de fases no acreditada: {'; '.join(problemas)} · run_id {run_id}", tabla
    if no_pass:
        return 4, f"{pre}SUITE {nombre} NO-PASS: fases sin disposicion admitida: {' '.join(no_pass)} · run_id {run_id}", tabla
    reservas = [f"{f} {es[0]}" for f, es in vistas.items() if es[0].startswith("RESERVA ADMITIDA")]
    if reservas:
        return 0, f"{pre}SUITE {nombre} PASS CON RESERVAS ADMITIDAS: {';'.join(reservas)} · run_id {run_id} · {linea_replay}", tabla
    return 0, f"{pre}SUITE {nombre} PASS · run_id {run_id} · {linea_replay}", tabla


def _ficheros(g: pathlib.Path) -> list[str]:
    return sorted(p.relative_to(g).as_posix() for p in g.rglob("*") if p.is_file() and p.relative_to(g).as_posix() != MANIFIESTO)


def sellar_manifiesto(g: pathlib.Path) -> tuple[int, str]:
    """AJ-P1B-06: manifest de TODOS los ficheros de G, cuando nada escribe ya en G (lo llama la plantilla al final)."""
    lineas = [f"{_sha(g / r)}  {r}" for r in _ficheros(g)]
    (g / MANIFIESTO).write_text("\n".join(lineas) + "\n", encoding="utf-8", newline="\n")
    return 0, f"SELLADO {len(lineas)} ficheros · {MANIFIESTO} sha256 {_sha(g / MANIFIESTO)}"


def verificar_manifiesto(g: pathlib.Path) -> tuple[int, list[str]]:
    """AJ-P1B-06: recalcula cada entrada; fichero cambiado, ausente o nuevo -> NO CONFORME (rc 1)."""
    m = g / MANIFIESTO
    if not m.is_file():
        return 1, [f"sin {MANIFIESTO}"]
    esperado: dict[str, str] = {}
    malas: list[str] = []
    for ln in m.read_text(encoding="utf-8").splitlines():
        if not ln.strip():
            continue
        sha, _, ruta = ln.partition("  ")
        if not SHA_RE.match(sha) or not ruta or ruta in esperado:
            malas.append(f"linea no valida o repetida: {ln[:80]}")
            continue
        esperado[ruta] = sha
    reales = set(_ficheros(g))
    distintos = sorted(r for r in esperado if r in reales and _sha(g / r) != esperado[r])
    faltan = sorted(set(esperado) - reales)
    nuevos = sorted(reales - set(esperado))
    problemas = malas + [f"distinto tras el sellado: {r}" for r in distintos] + [f"falta: {r}" for r in faltan] + \
        [f"nuevo tras el sellado: {r}" for r in nuevos]
    return (1 if problemas else 0), problemas + [f"{len(esperado)} entradas · ok {len(esperado) - len(distintos) - len(faltan)} · "
                                                 f"distintos {len(distintos)} · faltan {len(faltan)} · nuevos {len(nuevos)}"]


def _leer(ruta: pathlib.Path) -> str:
    return ruta.read_text(encoding="utf-8").strip() if ruta.is_file() else ""


def _herramientas(texto: str | None) -> dict | None:
    """Identidad del instrumento: JSON con el SHA-256 de plantilla, lib, veredicto y runner (VR_HERR)."""
    try:
        h = json.loads(texto or "")
    except ValueError:
        return None
    if not isinstance(h, dict) or set(h) != set(HERRAMIENTAS) or not all(isinstance(v, str) and SHA_RE.match(v) for v in h.values()):
        return None
    return h


def identidad_ejecucion(g: pathlib.Path, run_id: str, candidato: str, herramientas: str | None) -> list[str]:
    """AJ-P1D-03: run_id, candidato e instrumento declarados = los que la propia ejecucion dejo en la carpeta sellada."""
    p = []
    if not run_id or _leer(g / "00_run_id.txt") != run_id:
        p.append(f"run_id {run_id or '(vacio)'} distinto del de la carpeta sellada (00_run_id.txt)")
    ident = _leer(g / "00_identidad.txt").splitlines()
    if not candidato or not COMMIT_RE.match(candidato) or not ident or ident[0].strip() != candidato:
        p.append(f"candidato {candidato or '(vacio)'} distinto del HEAD registrado en 00_identidad.txt")
    h = _herramientas(herramientas)
    if h is None:
        p.append("identidad del instrumento ausente o mal formada (--herramientas)")
    elif _herramientas(_leer(g / "00_herramientas.json")) != h:
        p.append("identidad del instrumento distinta de la de 00_herramientas.json")
    return p


def _escribir_sin_sobrescribir(salida: pathlib.Path, texto: str, run_id: str) -> str | None:
    """AJ-P1D-04: temporal + enlace con el nombre definitivo (falla si ya existe: nunca sobrescribe) + solo lectura."""
    tmp = salida.parent / f".{salida.name}.{run_id or 'sin_run_id'}.{os.getpid()}.tmp"
    try:
        with open(tmp, "x", encoding="utf-8", newline="\n") as fh:
            fh.write(texto)
            fh.flush()
            os.fsync(fh.fileno())
        os.link(tmp, salida)
    except FileExistsError:
        return f"{salida} ya existe: no se sobrescribe"
    except OSError as exc:
        return f"no se pudo escribir {salida}: {exc}"
    finally:
        if tmp.exists():
            tmp.unlink()
    os.chmod(salida, stat.S_IREAD)
    return None


def resultado_final(g: pathlib.Path, nombre: str, run_id: str, rc_cierre: int, rc_parada: int, parada: pathlib.Path | None,
                    rc_sellado: int, salida: pathlib.Path, candidato: str = "", herramientas: str | None = None) -> tuple[int, str]:
    """AJ-P1C-02 / AJ-P1D-03/04: resultado FINAL unico y vinculante, FUERA de la carpeta sellada. No toca el manifest."""
    if salida.resolve().is_relative_to(g.resolve()):
        return 2, f"RESULTADO FINAL NO EMITIDO: la salida {salida} esta dentro de la carpeta sellada"
    if salida.exists():
        return 2, f"RESULTADO FINAL NO EMITIDO: {salida} ya existe (residuo de otra ejecucion o segunda escritura): no se sobrescribe"
    vered = g / "99_veredicto.txt"
    provisional = vered.read_text(encoding="utf-8").splitlines()[-1] if vered.is_file() and vered.stat().st_size else ""
    texto_parada = parada.read_text(encoding="utf-8").strip() if parada is not None and parada.is_file() else ""
    rc_ver, lineas_ver = verificar_manifiesto(g)
    man = g / MANIFIESTO
    problemas = identidad_ejecucion(g, run_id, candidato, herramientas)
    if not run_id or f"run_id {run_id}" not in provisional:
        problemas.append("el veredicto provisional no es de esta ejecucion (run_id)")
    if rc_cierre != 0 or not re.search(rf"SUITE {re.escape(nombre)} PASS( |$)", provisional):
        problemas.append(f"cierre provisional no PASS (rc {rc_cierre})")
    if rc_parada != 0 or not texto_parada.startswith("PARADA ACREDITADA"):
        problemas.append(f"parada del cluster no acreditada (rc {rc_parada}: {texto_parada[:160] or 'sin registro'})")
    elif not run_id or f"run_id {run_id};" not in texto_parada:
        problemas.append("la parada registrada no es de esta ejecucion (run_id)")
    if rc_sellado != 0:
        problemas.append(f"sellado final no conforme (rc {rc_sellado})")
    if rc_ver != 0:
        problemas.append("verificacion del manifest NO CONFORME: " + "; ".join(lineas_ver[:3]))
    estado = "NO-PASS" if problemas else ("PASS CON RESERVAS ADMITIDAS" if "PASS CON RESERVAS ADMITIDAS" in provisional else "PASS")
    rc = 0 if not problemas else (5 if rc_cierre == 5 else 4)
    h = _herramientas(herramientas)
    doc = [f"RESULTADO FINAL VINCULANTE: SUITE {nombre} {estado} · rc definitivo {rc}",
           f"run_id: {run_id}",
           f"candidato: {candidato}",
           f"instrumento: {json.dumps(h, sort_keys=True) if h else 'AUSENTE'}",
           f"carpeta sellada: {g.name}",
           f"veredicto provisional de la suite (99_veredicto.txt, rc {rc_cierre}): {provisional}",
           f"parada del cluster (rc {rc_parada}): {texto_parada or 'sin registro'}",
           f"manifest {MANIFIESTO}: sha256 {_sha(man) if man.is_file() else 'AUSENTE'}",
           f"verificacion del manifest: {'CONFORME' if rc_ver == 0 else 'NO CONFORME'} · {lineas_ver[-1] if lineas_ver else ''}",
           f"sellado final (rc {rc_sellado})",
           "motivos: " + ("; ".join(problemas) if problemas else "ninguno"),
           f"utc: {datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')}"]
    error = _escribir_sin_sobrescribir(salida, "\n".join(doc) + "\n", run_id)
    if error:
        return 2, f"RESULTADO FINAL NO EMITIDO: {error}"
    return rc, doc[0]


def verificar_resultado_final(resultado: pathlib.Path, g: pathlib.Path, nombre: str, run_id: str, candidato: str,
                              herramientas: str | None) -> tuple[int, list[str]]:
    """AJ-P1D-03 (consumidor): el 99z es de la ejecucion ESPERADA. rc 0 PASS valido; 4 NO-PASS valido; 1 no valido o ausente."""
    if not resultado.is_file():
        return 1, [f"sin resultado final de esta ejecucion ({resultado}): no hay PASS"]
    lineas = resultado.read_text(encoding="utf-8").splitlines()
    m = re.match(rf"^RESULTADO FINAL VINCULANTE: SUITE {re.escape(nombre)} (PASS CON RESERVAS ADMITIDAS|PASS|NO-PASS) · rc definitivo (\d+)$",
                 lineas[0] if lineas else "")
    campos = {}
    for x in lineas[1:]:
        k, sep, v = x.partition(": ")
        if sep and k not in campos:
            campos[k] = v
    p = []
    if not m:
        p.append("primera linea del resultado final mal formada o de otra suite")
    if campos.get("run_id") != run_id:
        p.append(f"run_id del resultado ({campos.get('run_id')}) distinto del esperado ({run_id})")
    if campos.get("candidato") != candidato:
        p.append(f"candidato del resultado ({campos.get('candidato')}) distinto del esperado ({candidato})")
    h = _herramientas(herramientas)
    if h is None or _herramientas(campos.get("instrumento")) != h:
        p.append("identidad del instrumento del resultado distinta de la esperada")
    if campos.get("carpeta sellada") != g.name:
        p.append(f"carpeta sellada del resultado ({campos.get('carpeta sellada')}) distinta de {g.name}")
    p += identidad_ejecucion(g, run_id, candidato, herramientas)
    man = g / MANIFIESTO
    if campos.get(f"manifest {MANIFIESTO}") != f"sha256 {_sha(man) if man.is_file() else 'AUSENTE'}" or not man.is_file():
        p.append("el manifest citado por el resultado no es el de la carpeta sellada")
    elif verificar_manifiesto(g)[0] != 0:
        p.append("la carpeta sellada ya no verifica contra su manifest")
    parada = _leer(g.parent / f"{g.name}.parada.txt")
    linea_parada = next((x for x in lineas if x.startswith("parada del cluster (rc ")), "")
    if not parada or not linea_parada.endswith("): " + parada) or f"run_id {run_id};" not in parada:
        p.append("la parada citada no es la registrada para esta ejecucion")
    if m and ((m.group(1) == "NO-PASS") != (m.group(2) != "0")):
        p.append("estado y rc definitivo incoherentes")
    if p:
        return 1, p
    return (0 if m.group(1) != "NO-PASS" else 4), [lineas[0]]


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
        q.add_argument("--sello-database", default=None)
        q.add_argument("--fase-junit", default="04_database")
        q.add_argument("--convencion", default="v4", choices=("v4", "v3", "v2"))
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
    for arg in ("--head-observado", "--arbol-limpio", "--instancia", "--entorno", "--inventario"):
        sf.add_argument(arg, default=None)
    iv = sub.add_parser("inventario")
    for arg in ("--g", "--fases", "--run-id", "--head"):
        iv.add_argument(arg, required=True)
    d = sub.add_parser("disposicion")
    d.add_argument("--fase", required=True)
    d.add_argument("--rc", required=True, type=int)
    d.add_argument("--junit", required=True)
    d.add_argument("--run-id", required=True)
    d.add_argument("--reservas", required=True)
    d.add_argument("--fases", default=None)
    d.add_argument("--sello-fase", default=None)
    d.add_argument("--candidato", default=None)
    d.add_argument("--sello-replay", default=None)
    d.add_argument("--inventario", default=None)
    d.add_argument("--bases-creadas", default=None)
    d.add_argument("--autorizado", default=None)
    d.add_argument("--autorizado-sha", default=None)
    d.add_argument("--convencion", default="v4", choices=("v4", "v3", "v2", "v1"))
    c = sub.add_parser("cierre")
    for arg in ("--g", "--nombre", "--run-id", "--fases"):
        c.add_argument(arg, required=True)
    c.add_argument("--autorizado", default=None)
    c.add_argument("--autorizado-sha", default=None)
    c.add_argument("--convencion", default="v4", choices=("v4", "v3", "v2"))
    for orden in ("sellar-manifiesto", "verificar-manifiesto"):
        sub.add_parser(orden).add_argument("--g", required=True)
    rf = sub.add_parser("resultado-final")
    for arg in ("--g", "--nombre", "--run-id", "--salida"):
        rf.add_argument(arg, required=True)
    for arg in ("--rc-cierre", "--rc-parada", "--rc-sellado"):
        rf.add_argument(arg, required=True, type=int)
    rf.add_argument("--parada", default=None)
    rf.add_argument("--candidato", default="")
    rf.add_argument("--herramientas", default=None)
    ca = sub.add_parser("comprobar-alcance")
    for arg in ("--autorizado", "--fases", "--reservas"):
        ca.add_argument(arg, required=True)
    ca.add_argument("--autorizado-sha", default=None)
    ca.add_argument("--candidato", default="")
    ca.add_argument("--etapa", default="copias", choices=("originales", "copias"))
    vf = sub.add_parser("verificar-resultado-final")
    for arg in ("--resultado", "--g", "--nombre", "--run-id", "--candidato"):
        vf.add_argument(arg, required=True)
    vf.add_argument("--herramientas", default=None)
    a = p.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8")  # python -I ignora PYTHONIOENCODING; la salida va a ficheros
    ruta = lambda x: pathlib.Path(x) if x else None  # noqa: E731
    if a.orden == "sellar":
        return sellar(a)
    if a.orden == "sellar-fase":
        return sellar_fase(a)
    if a.orden == "inventario":
        rc, linea = inventario(pathlib.Path(a.g), pathlib.Path(a.fases), a.run_id, a.head)
        print(linea)
        return rc
    if a.orden == "sellar-manifiesto":
        rc, linea = sellar_manifiesto(pathlib.Path(a.g))
        print(linea)
        return rc
    if a.orden == "verificar-manifiesto":
        rc, lineas = verificar_manifiesto(pathlib.Path(a.g))
        print(("MANIFIESTO CONFORME" if rc == 0 else "MANIFIESTO NO CONFORME") + f" ({a.g})")
        for x in lineas:
            print(f"  - {x}")
        return rc
    if a.orden == "disposicion":
        estado, det = disposicion(a.fase, a.rc, pathlib.Path(a.junit), a.run_id, pathlib.Path(a.reservas),
                                  ruta(a.fases), ruta(a.sello_fase), a.convencion, a.candidato, ruta(a.sello_replay),
                                  ruta(a.inventario), ruta(a.bases_creadas), ruta(a.autorizado), a.autorizado_sha)
        print(f"FASE {a.fase}: {estado}")
        for x in det:
            print(f"  - {x}")
        return 0 if estado == "PASS" else (3 if estado.startswith("RESERVA") else 1)
    if a.orden == "cierre":
        g = pathlib.Path(a.g)
        rc, linea, tabla = cierre(g, a.nombre, a.run_id, pathlib.Path(a.fases), ruta(a.autorizado), a.convencion, a.autorizado_sha)
        aviso = ["PROVISIONAL: veredicto de las fases ANTES de la parada y del sellado; el UNICO vinculante es "
                 "99z_resultado_final.txt, fuera de la carpeta sellada (AJ-P1C-02)"] if a.convencion == "v4" else []
        (g / "99_veredicto.txt").write_text("\n".join(aviso + tabla + [linea]) + "\n", encoding="utf-8")
        print(("[PROVISIONAL] " if aviso else "") + linea)
        return rc
    if a.orden == "resultado-final":
        rc, linea = resultado_final(pathlib.Path(a.g), a.nombre, a.run_id, a.rc_cierre, a.rc_parada, ruta(a.parada), a.rc_sellado,
                                    pathlib.Path(a.salida), a.candidato, a.herramientas)
        print(linea)
        return rc
    if a.orden == "comprobar-alcance":
        r = alcance_consumido(pathlib.Path(a.autorizado), a.autorizado_sha, pathlib.Path(a.fases), pathlib.Path(a.reservas))
        if not r:
            try:
                cand = json.loads(pathlib.Path(a.autorizado).read_text(encoding="utf-8")).get("candidato")
            except (OSError, ValueError, AttributeError):
                cand = None
            if not a.candidato or cand != a.candidato:
                r.append(f"candidato {a.candidato or '(vacio)'} no autorizado")
        if r:
            print(f"STOP: alcance no autorizado ({a.etapa}): " + "; ".join(r))
            return 1
        print(f"ALCANCE AUTORIZADO CONFORME ({a.etapa}): alcance {a.autorizado_sha}")
        return 0
    if a.orden == "verificar-resultado-final":
        rc, lineas = verificar_resultado_final(pathlib.Path(a.resultado), pathlib.Path(a.g), a.nombre, a.run_id, a.candidato,
                                               a.herramientas)
        print(("RESULTADO FINAL DE ESTA EJECUCION: " + lineas[0]) if rc in (0, 4) else "RESULTADO FINAL NO VALIDO PARA ESTA EJECUCION:")
        for x in (lineas if rc not in (0, 4) else []):
            print(f"  - {x}")
        return rc
    if a.orden == "fase2" and not a.junit:
        print("VEREDICTO NO CONFORME (fase2): no se aporto --junit")
        return 1
    esperado, razones, datos = comprobar(
        a.orden, pathlib.Path(a.log), a.rc, pathlib.Path(a.manifiesto), a.head, a.commit, ruta(a.junit), a.alcance,
        a.primera, a.run_id, ruta(a.sello if a.orden == "fase1" else a.sello_fase1), ruta(a.sello_fase2),
        ruta(a.manifiesto_fase1), a.fase_junit, a.convencion, ruta(a.sello_database))
    if razones:
        print(f"VEREDICTO NO CONFORME ({a.orden}; esperado {esperado}):")
        for r in razones:
            print(f"  - {r}")
        return 1
    print(f"VEREDICTO CONFORME ({a.orden}): {esperado} · " + json.dumps(datos, ensure_ascii=False, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
