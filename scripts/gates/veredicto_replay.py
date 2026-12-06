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
#   Cualquier discrepancia: «VEREDICTO NO CONFORME» y rc 1. Uso incorrecto: rc 2. Sin base de datos.
# Uso: python -I scripts/gates/veredicto_replay.py fase1 --log L --rc N --manifiesto M --head 0356 --commit SHA
#      python -I scripts/gates/veredicto_replay.py fase2 --log L --rc N --manifiesto M --head 0356 --commit SHA
#                                                 --junit J.xml [--alcance INSTANCE_BOOTSTRAP] [--primera 0001]
# Version: 0.1.0 (F06 06-12 D2, mandato a2dc7e75…, decision 06a §1: plantilla corregida del script de suite)
# ============================================================
from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import re
import sys
import xml.etree.ElementTree as ET


def _lineas_veredicto(texto: str) -> list[str]:
    return [m.group(1).strip() for m in re.finditer(r"(?m)^VEREDICTO:\s*(\S+)\s*$", texto)]


def _totales_junit(ruta: pathlib.Path) -> dict:
    raiz = ET.parse(ruta).getroot()
    suites = [raiz] if raiz.tag == "testsuite" else list(raiz.iter("testsuite"))
    total = {"tests": 0, "failures": 0, "errors": 0, "skipped": 0}
    for s in suites:
        for clave in total:
            total[clave] += int(s.get(clave, 0) or 0)
    return total


def comprobar(fase: str, log: pathlib.Path, rc: int, manifiesto: pathlib.Path, head: str, commit: str,
              junit: pathlib.Path | None, alcance: str, primera: str) -> tuple[str, list[str], dict]:
    """Devuelve (esperado, razones, datos). Sin razones = conforme."""
    razones: list[str] = []
    datos: dict = {}
    esperado = "PENDIENTE_SUITE" if fase == "fase1" else f"PASS_{alcance}_F03_{primera}_{head}"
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
    datos["manifest_sha256"] = hashlib.sha256(manifiesto.read_bytes()).hexdigest()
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
    datos["junit_sha256"] = hashlib.sha256(junit.read_bytes()).hexdigest()
    if suite.get("fichero") != junit.name:
        razones.append(f"el manifest cita el JUnit {suite.get('fichero')} y se aporto {junit.name}")
    try:
        tot = _totales_junit(junit)
    except (OSError, ET.ParseError) as exc:
        razones.append(f"JUnit ilegible: {exc}")
        return esperado, razones, datos
    datos["junit_totales"] = tot
    for clave in ("tests", "failures", "errors", "skipped"):
        if int(suite.get(clave, -1)) != tot[clave]:
            razones.append(f"JUnit {clave}: manifest {suite.get(clave)} != fichero {tot[clave]}")
    if tot["tests"] == 0 or tot["failures"] or tot["errors"]:
        razones.append(f"JUnit no verde: {tot}")
    return esperado, razones, datos


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Comprobador del VEREDICTO de run_clean_room.py (fase 1 y fase 2)")
    p.add_argument("fase", choices=("fase1", "fase2"))
    p.add_argument("--log", required=True)
    p.add_argument("--rc", required=True, type=int)
    p.add_argument("--manifiesto", required=True)
    p.add_argument("--head", required=True)
    p.add_argument("--commit", required=True)
    p.add_argument("--junit", default=None)
    p.add_argument("--alcance", default="INSTANCE_BOOTSTRAP", choices=("INSTANCE_BOOTSTRAP", "BASE_CLEANROOM"))
    p.add_argument("--primera", default="0001")
    a = p.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8")  # python -I ignora PYTHONIOENCODING; la salida va a ficheros
    if a.fase == "fase2" and not a.junit:
        print("VEREDICTO NO CONFORME (fase2): no se aporto --junit")
        return 1
    esperado, razones, datos = comprobar(
        a.fase, pathlib.Path(a.log), a.rc, pathlib.Path(a.manifiesto), a.head, a.commit,
        pathlib.Path(a.junit) if a.junit else None, a.alcance, a.primera)
    if razones:
        print(f"VEREDICTO NO CONFORME ({a.fase}; esperado {esperado}):")
        for r in razones:
            print(f"  - {r}")
        return 1
    print(f"VEREDICTO CONFORME ({a.fase}): {esperado} · " + json.dumps(datos, ensure_ascii=False, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
