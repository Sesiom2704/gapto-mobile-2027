#!/usr/bin/env python3
# ============================================================
# GAPTO MOBILE 2027
# Fichero: f06_b1_val.py
# Ruta: scripts/mutantes/f06_b1_val.py
# Descripcion: Arnes de mutacion de F06 TU-F06 · B1-VAL (N1; contrato v0.4 §8, D-181, D-192; AJ-C52-07, AJ-C57-03,
#   AJ-C57-05). DOCE transformaciones M-VAL (01..05, 06a, 06b, 06c, 07..10), resultado INDIVIDUAL por mutante, mas la
#   regresion de B1-M27..M30 con f06_01_b1.py (`--regresion`, se sella aparte).
#   Patron de f06_01_b1.py 0.4.0: transformacion de texto exacto que aparece UNA sola vez, preflight verde de los
#   discriminantes sin mutar, journal persistente con el contenido original ANTES de mutar (si una ejecucion
#   anterior se corto, restaura y aborta), restauracion byte a byte con verificacion SHA-256 (tambien si pytest
#   aborta), base limpia por mutante (scripts/dev/base_limpia_mutante.py), un unico resultado por mutante y STOP
#   ante un fallo de restauracion.
#   Clasificacion (AJ-C57-03): se leen los mensajes de la asercion que falla (JUnit):
#     MUERTO          falla una asercion `ORACULO <caso>` de un discriminante DECLARADO del mutante;
#     VIVO            los discriminantes declarados pasan con el mecanismo incorrecto;
#     NO_CLASIFICABLE falla una `PRECONDICION`, o hay KeyError/TypeError/error de coleccion, fixture o restauracion
#                     (no cuenta como discriminacion ni como PASS).
#   M-VAL-02: el preflight ejecuta la `_ultima` mutada sobre las filas de F-5 (con `created_at`) antes de la tirada;
#   si lanza (KeyError...), NO_CLASIFICABLE y STOP-VAL-F.
#   Requiere GAPTO_TEST_DATABASE_URL (base desechable, DSN en formato URL) y se fuerza GAPTO_B1_CONCURRENCIA=1 para
#   test_459 (R-5e, serial). tests/api nunca en paralelo con otra tirada.
# Uso:
#   python scripts/mutantes/f06_b1_val.py                 # las doce
#   python scripts/mutantes/f06_b1_val.py M-VAL-03        # subconjunto
#   python scripts/mutantes/f06_b1_val.py --regresion     # B1-M27..M30 con f06_01_b1.py (se sella aparte)
#   GAPTO_BVAL_SALIDA=<carpeta>  deja <id>.log y la matriz matriz_m_val.json (opcional)
# Version: 0.1.0 (F06 TU-F06 · B1-VAL; contrato v0.4 §8; tarea 1217i BVAL [F06-37]): arnes nuevo. SIN EJECUTAR en su
#   elaboracion. El texto de cada transformacion se fija sobre lecturas.py 0.3.0 (S-VAL-01 aplicada).
# ============================================================
from __future__ import annotations

import hashlib
import json
import os
import pathlib
import re
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from dataclasses import dataclass

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "dev"))
import base_limpia_mutante  # noqa: E402

RAIZ = pathlib.Path(__file__).resolve().parents[2]
LEC = "backend/app/propiedades/lecturas.py"
MARCADOR = RAIZ / ".mutante_f06_b1_val_en_curso"
A458 = "tests/api/test_458_f06_b1_val_desempate.py"
A459 = "tests/api/test_459_f06_b1_val_carrera_serial.py"
A231 = "tests/api/test_231_f06_01_b1_propiedades.py"
B14T = "tests/backend/test_14t_b1_val_selector_runtime.py"

CLAVE = '(v["fecha_valoracion"], v["created_at"], str(v["id"])), default=None)'


def n(fichero: str, nodo: str) -> str:
    return f"{fichero}::{nodo}"


X = n(A458, "test_x1_x2_x3_cruzada_detalle_listado_y_respuesta")
F1, F2, F3, F3B = (n(A458, "test_f1_writer_real_mayor_uuid_primero"), n(A458, "test_f2_misma_fecha_created_at_contra_id"),
                   n(A458, "test_f3_mismo_created_at_decide_el_id"), n(A458, "test_f3b_empate_en_los_dos_ordenes_prueba_pura"))
F4, F5, F5B = (n(A458, "test_f4_valoracion_futura"), n(A458, "test_f5_sin_fecha_no_gana_por_created_at"),
               n(A458, "test_f5b_todo_sin_fecha"))
F6, F6B, F7, F8, F9, F10 = (n(A458, "test_f6_compra_y_fiscal_fuera_del_mercado"), n(A458, "test_f6b_mercado_fuera_de_la_fiscal"),
                            n(A458, "test_f7_precedencia_de_la_fecha_economica"), n(A458, "test_f8_desempate_fiscal"),
                            n(A458, "test_f9_mercado_sin_prioridad_por_metodo"),
                            n(A458, "test_f10_cuota_estructural_derivada"))
R3, R4 = n(A458, "test_r3_r7_completitud_replay_y_sin_cambios"), n(A458, "test_r4_compra_replay")
R5E = n(A459, "test_r5e_carrera_de_alta_camino_b_con_vista_recalculada")
T231_NUEVO = n(A231, "test_lecturas_empate_de_fecha_por_created_at")
T231_PREC = n(A231, "test_lecturas_precedencia_y_cuota")
RT1 = n(B14T, "test_rt1_rt2_selector_bajo_runtime")


@dataclass(frozen=True)
class Mutante:
    ident: str
    mecanismo: str
    viejo: str
    nuevo: str
    principal: tuple[str, ...]          # discriminantes principales (declarados)
    corroborantes: tuple[str, ...] = ()
    compartido: str = "no"              # mecanismo compartido con B1-M28/M29

    @property
    def declarados(self) -> tuple[str, ...]:
        return self.principal + self.corroborantes


_FILTRO = ('    candidatas = [v for v in vals if v["metodo"] in metodos and v["fecha_valoracion"] is not None\n'
           '                  and v["fecha_valoracion"] <= hoy]\n')
_LISTAR = '        estimado = _ultima(repo.valoraciones(sesion, base["id"]), ESTIMADO, hoy)\n'

MUTANTES = (
    Mutante("M-VAL-01", "Desempate antiguo (sin created_at)", CLAVE, '(v["fecha_valoracion"], str(v["id"])), default=None)',
            (F2,), (F1, F10, X, T231_NUEVO, R5E, RT1)),
    Mutante("M-VAL-02", "Fecha desconocida sustituida por created_at (elegibilidad y clave)",
            _FILTRO + '    return max(candidatas, key=lambda v: ' + CLAVE + '\n',
            '    candidatas = [v for v in vals if v["metodo"] in metodos\n'
            '                  and (v["fecha_valoracion"] or v["created_at"].date()) <= hoy]\n'
            '    return max(candidatas, key=lambda v: ((v["fecha_valoracion"] or v["created_at"].date()), '
            'v["created_at"], str(v["id"])), default=None)\n',
            (F5,), (F5B,)),
    Mutante("M-VAL-03", "created_at antes que la fecha", CLAVE,
            '(v["created_at"], v["fecha_valoracion"], str(v["id"])), default=None)', (F7,)),
    Mutante("M-VAL-04", "Sin id final", CLAVE, '(v["fecha_valoracion"], v["created_at"]), default=None)', (F3B, F3)),
    Mutante("M-VAL-05", "Futura admitida (mismo texto que B1-M28)", '                  and v["fecha_valoracion"] <= hoy]\n',
            '                  ]\n', (F4,), (T231_PREC,), compartido="si (B1-M28)"),
    Mutante("M-VAL-06a", "Fiscal en mercado (mismo texto que B1-M29)", 'ESTIMADO = ("MERCADO", "TASACION", "MANUAL")\n',
            'ESTIMADO = ("MERCADO", "TASACION", "MANUAL", "FISCAL_REFERENCIA")\n', (F6,), (T231_PREC,),
            compartido="si (B1-M29)"),
    Mutante("M-VAL-06b", "COMPRA en mercado", 'ESTIMADO = ("MERCADO", "TASACION", "MANUAL")\n',
            'ESTIMADO = ("MERCADO", "TASACION", "MANUAL", "COMPRA")\n', (F6,)),
    Mutante("M-VAL-06c", "Mercado en la fiscal", 'FISCAL = ("FISCAL_REFERENCIA",)\n',
            'FISCAL = ("FISCAL_REFERENCIA", "MERCADO")\n', (F6B,)),
    Mutante("M-VAL-07", "La fiscal sin la regla nueva (conserva conjunto y filtro; solo el desempate)",
            '    fiscal = _ultima(vals, FISCAL, hoy)\n',
            '    fiscal = max((v for v in vals if v["metodo"] in FISCAL and v["fecha_valoracion"] is not None '
            'and v["fecha_valoracion"] <= hoy), key=lambda v: (v["fecha_valoracion"], str(v["id"])), default=None)\n',
            (F8,)),
    Mutante("M-VAL-08", "Prioridad entre metodos de mercado", CLAVE,
            '(v["fecha_valoracion"], v["metodo"] == "TASACION", v["created_at"], str(v["id"])), default=None)', (F9,)),
    Mutante("M-VAL-09", "El listado con la regla antigua", _LISTAR,
            '        estimado = max((v for v in repo.valoraciones(sesion, base["id"]) if v["metodo"] in ESTIMADO '
            'and v["fecha_valoracion"] is not None and v["fecha_valoracion"] <= hoy), '
            'key=lambda v: (v["fecha_valoracion"], str(v["id"])), default=None)\n', (X,), (F10,)),
    Mutante("M-VAL-10", "created_at expuesto en el DTO",
            '            "sin_fecha": v["fecha_valoracion"] is None}\n',
            '            "sin_fecha": v["fecha_valoracion"] is None, "created_at": v.get("created_at")}\n',
            (F6,), (X, R4, R3)),
)


def _sha(datos: bytes) -> str:
    return hashlib.sha256(datos).hexdigest()


def _recuperar_si_aborto_previo() -> None:
    if MARCADOR.exists():
        ruta_rel, original_hex = MARCADOR.read_text("ascii").split("\n", 1)
        (RAIZ / ruta_rel).write_bytes(bytes.fromhex(original_hex.strip()))
        MARCADOR.unlink()
        raise SystemExit(f"ABORTADO: habia una mutacion a medias en {ruta_rel}; restaurada. Revisa el arbol.")


def _estado_arbol() -> str:
    return subprocess.run(["git", "status", "--porcelain"], cwd=RAIZ, capture_output=True, text=True).stdout


def _lanzar(nodos: list[str], rootdir: str, junit: pathlib.Path) -> tuple[int, str]:
    if not nodos:
        return 0, ""
    p = subprocess.run([sys.executable, "-m", "pytest", *nodos, "-q", "-p", "no:cacheprovider", f"--rootdir={rootdir}",
                        "-rf", f"--junitxml={junit}"], cwd=RAIZ, capture_output=True, text=True,
                       env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1", "GAPTO_B1_CONCURRENCIA": "1"})
    return p.returncode, p.stdout + p.stderr


@base_limpia_mutante.por_llamada
def _pytest(nodos: tuple[str, ...]) -> tuple[int, str, list[dict]]:
    """api y backend en invocaciones separadas (cada directorio tiene su conftest). Devuelve (codigo, salida, fallos)."""
    api = [x for x in nodos if x.startswith("tests/api/")]
    back = [x for x in nodos if x.startswith("tests/backend/")]
    codigo, salida, fallos = 0, "", []
    with tempfile.TemporaryDirectory() as tmp:
        for etiqueta, lote, rootdir in (("api", api, "tests/api"), ("backend", back, "tests/backend")):
            junit = pathlib.Path(tmp) / f"{etiqueta}.xml"
            c, s = _lanzar(lote, rootdir, junit)
            codigo, salida = codigo or c, salida + s
            if junit.exists():
                fallos += _leer_junit(junit)
    return codigo, salida, fallos


def _leer_junit(ruta: pathlib.Path) -> list[dict]:
    """Fallos y errores con su clase de asercion: ORACULO / PRECONDICION / OTRO (KeyError, TypeError, fixture...)."""
    salida = []
    for caso in ET.parse(ruta).getroot().iter("testcase"):
        for nodo in list(caso.findall("failure")) + list(caso.findall("error")):
            texto = (nodo.get("message") or "") + "\n" + (nodo.text or "")
            m = re.search(r"AssertionError: (ORACULO|PRECONDICION) ([^\n]*)", texto)
            salida.append({"nodo": f"{caso.get('classname', '')}.{caso.get('name', '')}", "tag": nodo.tag,
                           "clase": m.group(1) if (m and nodo.tag == "failure") else "OTRO",
                           "mensaje": (m.group(0) if m else texto.strip().splitlines()[0] if texto.strip() else "")[:300]})
    return salida


def _declarado(fallo: dict, m: Mutante) -> bool:
    nombre = fallo["nodo"].rsplit(".", 1)[-1].split("[", 1)[0]
    return any(d.split("::", 1)[1].split("[", 1)[0] == nombre for d in m.declarados)


def _preflight_m02(texto_mutado: str) -> None:
    """Ejecuta la `_ultima` mutada sobre filas de F-5 (con created_at): si lanza, NO_CLASIFICABLE (STOP-VAL-F)."""
    import datetime as dt
    import types
    sys.path.insert(0, str(RAIZ / "backend"))
    mod = types.ModuleType("lecturas_m_val_02")
    exec(compile(texto_mutado, "lecturas_m_val_02", "exec"), mod.__dict__)
    u = dt.timezone.utc
    filas = [{"id": "a", "metodo": "MANUAL", "fecha_valoracion": dt.date(2026, 9, 30),
              "created_at": dt.datetime(2026, 9, 30, 10, tzinfo=u)},
             {"id": "b", "metodo": "MANUAL", "fecha_valoracion": None,
              "created_at": dt.datetime(2026, 10, 9, 12, tzinfo=u)}]
    mod._ultima(filas, mod.ESTIMADO, dt.date(2026, 10, 10))


def ejecutar(m: Mutante) -> dict:
    fila = {"id": m.ident, "mecanismo": m.mecanismo, "viejo": m.viejo, "nuevo": m.nuevo,
            "principal": list(m.principal), "corroborantes": list(m.corroborantes), "compartido": m.compartido,
            "fichero": LEC}
    ruta = RAIZ / LEC
    original = ruta.read_bytes()
    sha = _sha(original)
    texto = original.decode("utf-8")
    ap = texto.count(m.viejo)
    if ap != 1:
        return {**fila, "resultado": "NO_CLASIFICABLE", "detalle": f"patron encontrado {ap} veces (se exige 1)"}
    mutado = texto.replace(m.viejo, m.nuevo, 1)
    if m.ident == "M-VAL-02":
        try:
            _preflight_m02(mutado)
        except Exception as exc:  # STOP-VAL-F
            return {**fila, "resultado": "NO_CLASIFICABLE", "detalle": f"STOP-VAL-F: la _ultima mutada lanza {exc!r}"}
    MARCADOR.write_text(f"{LEC}\n{original.hex()}", "ascii")   # journal ANTES de mutar
    try:
        ruta.write_bytes(mutado.encode("utf-8"))
        codigo, salida, fallos = _pytest(m.declarados)
        carpeta = os.environ.get("GAPTO_BVAL_SALIDA")
        if carpeta:
            pathlib.Path(carpeta).mkdir(parents=True, exist_ok=True)
            (pathlib.Path(carpeta) / f"{m.ident}.log").write_text(salida, encoding="utf-8")
    finally:
        ruta.write_bytes(original)
        if _sha(ruta.read_bytes()) != sha:
            raise SystemExit(f"ABORTADO: restauracion fallida en {LEC}")
        MARCADOR.unlink()
    fila["sha_restaurado"] = sha
    fila["fallos"] = fallos
    if "passed" not in salida and "failed" not in salida and "error" not in salida:
        return {**fila, "resultado": "NO_CLASIFICABLE", "detalle": "pytest no llego a ejecutarse"}
    if codigo == 0:
        return {**fila, "resultado": "VIVO", "detalle": "los discriminantes declarados pasan con el mecanismo incorrecto"}
    prop = [f for f in fallos if _declarado(f, m)]
    ora = [f for f in prop if f["clase"] == "ORACULO"]
    if ora:
        return {**fila, "resultado": "MUERTO", "clase": "ORACULO", "aserciones": [f["mensaje"] for f in ora],
                "detalle": f"fallos={len(fallos)}"}
    return {**fila, "resultado": "NO_CLASIFICABLE", "clase": prop[0]["clase"] if prop else "FUERA_DE_DECLARADOS",
            "aserciones": [f["mensaje"] for f in prop][:3],
            "detalle": "falla una PRECONDICION/otro error o un nodo no declarado: no cuenta como muerte"}


def regresion() -> int:
    """B1-M27..M30 con f06_01_b1.py, sin cambiar su texto: deben seguir MUERTOS (se sella aparte de la matriz)."""
    p = subprocess.run([sys.executable, "scripts/mutantes/f06_01_b1.py", "B1-M27", "B1-M28", "B1-M29", "B1-M30"],
                       cwd=RAIZ, env={**os.environ, "GAPTO_B1_CONCURRENCIA": "1"})
    return p.returncode


def main(argv: list[str]) -> int:
    if argv == ["--regresion"]:
        return regresion()
    _recuperar_si_aborto_previo()
    seleccion = [m for m in MUTANTES if not argv or m.ident in argv]
    arbol = _estado_arbol()
    nodos = tuple(dict.fromkeys(d for m in seleccion for d in m.declarados))
    codigo, salida, fallos = _pytest(nodos)
    if codigo != 0:
        print(salida[-3000:])
        raise SystemExit("ABORTADO: los discriminantes no estan verdes antes de mutar (preflight).")
    sha_arnes = _sha(pathlib.Path(__file__).read_bytes())
    print(f"=== F06 B1-VAL · MUTANTES M-VAL · arnes sha256={sha_arnes} ===")
    matriz = []
    for m in seleccion:
        r = ejecutar(m)
        matriz.append(r)
        print(f"  {m.ident:10} {r['resultado']:16} clase={r.get('clase', '-'):12} compartido={m.compartido}  "
              f"[{m.mecanismo}]  {r.get('detalle', '')}", flush=True)
    if _estado_arbol() != arbol:
        raise SystemExit("ABORTADO: el estado del arbol cambio durante la tirada.")
    carpeta = os.environ.get("GAPTO_BVAL_SALIDA")
    if carpeta:
        pathlib.Path(carpeta).mkdir(parents=True, exist_ok=True)
        (pathlib.Path(carpeta) / "matriz_m_val.json").write_text(
            json.dumps({"arnes_sha256": sha_arnes, "matriz": matriz}, ensure_ascii=False, indent=1), encoding="utf-8")
    muertos = sum(r["resultado"] == "MUERTO" for r in matriz)
    print(f"RESULTADO: {muertos}/{len(matriz)} MUERTO; VIVO={sum(r['resultado'] == 'VIVO' for r in matriz)}; "
          f"NO_CLASIFICABLE={sum(r['resultado'] == 'NO_CLASIFICABLE' for r in matriz)}")
    return 0 if muertos == len(matriz) else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
