#!/usr/bin/env python3
# ============================================================
# GAPTO MOBILE 2027
# Fichero: f06_lpatf.py
# Ruta: scripts/mutantes/f06_lpatf.py
# Descripcion: Arnes de mutacion de F06 1221 LPATF (L-PAT-F «Te deben y debes» envia, aditivo y sin DDL,
#   `contrapartes[].tercero_id` y, por posicion, `detalle.tercero_id` y `detalle.fecha_origen`). Mismo motor que
#   scripts/mutantes/f06_intereses_17ay.py: sustitucion de texto EXACTO que aparece una sola vez (0 o mas de 1 ->
#   NO_CLASIFICABLE y el arnes PARA); journal con el contenido original ANTES del primer byte mutado (si una ejecucion
#   anterior se corto, restaura y aborta); restauracion verificada por SHA-256 tras cada mutante; preflight con los
#   discriminantes verdes; MUERTO solo si cae uno de SUS discriminantes. Requiere GAPTO_TEST_DATABASE_URL (base
#   DESECHABLE con 0001..0357, formato postgresql://). tests/api NO se ejecuta en paralelo con otro arnes o suite sobre
#   la misma base. Veredictos a GAPTO_LPATF_MUTANTES_VEREDICTOS (una linea JSON por mutante) y salida a
#   GAPTO_LPATF_MUTANTES_SALIDA.
# Uso:
#   python -X utf8 -I scripts/mutantes/f06_lpatf.py              # todos
#   python -X utf8 -I scripts/mutantes/f06_lpatf.py M-LPF-01     # subconjunto
# Version: 0.1.0 (F06 1221 LPATF)
# ============================================================
from __future__ import annotations

import hashlib
import json
import os
import pathlib
import subprocess
import sys
from dataclasses import dataclass

RAIZ = pathlib.Path(__file__).resolve().parents[2]
TD = "backend/app/patrimonio/vistas/te_deben.py"
T476 = "tests/api/test_476_f06_1221_lpatf_tercero_fecha_origen.py"
MARCADOR = RAIZ / ".mutante_f06_lpatf_en_curso"


def n(fichero: str, nombre: str) -> str:
    return f"{fichero}::{nombre}"


@dataclass(frozen=True)
class Mutante:
    ident: str
    invariante: str
    fichero: str
    viejo: str
    nuevo: str
    discriminantes: tuple[str, ...]


def t(nombre: str) -> str:
    return n(T476, nombre)


CRUZ = t("test_tercero_id_y_fecha_origen_por_contraparte_y_posicion_sin_cruzar")
SIN = t("test_sin_dato_tercero_nulo_y_fecha_propia")
DESC = t("test_apertura_desconocida_fecha_origen_nula")
ADIT = t("test_aditivo_orden_y_valores_previos_intactos")
RES = t("test_resumen_trae_los_mismos_campos")

MUTANTES: tuple[Mutante, ...] = (
    Mutante("M-LPF-01", "LPATF: la contraparte no trae `tercero_id` (campo ausente)", TD,
            '"tercero_id": None if actor is None else terceros.get(actor),', "**{},", (CRUZ, SIN, ADIT, RES)),
    Mutante("M-LPF-02", "LPATF: la posicion no trae `detalle.fecha_origen` (campo ausente)", TD,
            '"fecha_origen": origenes.get(p.id)}', "**{}}", (CRUZ, SIN, DESC, ADIT, RES)),
    Mutante("M-LPF-03", "LPATF: la posicion no trae `detalle.tercero_id` (campo ausente)", TD,
            '"tercero_id": None if ca is None else terceros.get(uuid.UUID(ca)),', "**{},", (CRUZ, SIN, DESC, ADIT)),
    Mutante("M-LPF-04", "LPATF: el tercero de la posicion se cruza con el de otra contraparte", TD,
            "terceros.get(uuid.UUID(ca))", "terceros.get(sorted(terceros, key=str)[0])", (CRUZ,)),
    Mutante("M-LPF-05", "LPATF: el tercero de la contraparte se cruza con el de otra contraparte", TD,
            "None if actor is None else terceros.get(actor),", "None if actor is None else terceros.get(actores[0]),",
            (CRUZ, RES)),
    Mutante("M-LPF-06", "LPATF: la fecha de origen es la de otra posicion", TD,
            "origenes.get(p.id)", "origenes.get(visibles[0].id)", (CRUZ, SIN)),
    Mutante("M-LPF-07", "LPATF: la fecha de origen sale de otra columna (no de fecha_inicio_seguimiento)", TD,
            "SELECT p.entidad_id, p.fecha_inicio_seguimiento FROM", "SELECT p.entidad_id, p.fecha_cierre FROM",
            (CRUZ, SIN, RES)),
    Mutante("M-LPF-08", "LPATF: la fecha de origen se desplaza un dia", TD,
            "None if f is None else str(f)", "None if f is None else str(f + dt.timedelta(days=1))",
            (CRUZ, SIN, RES)),
    Mutante("M-LPF-09", "LPATF: apertura desconocida inventa una fecha (\"None\" en vez de null)", TD,
            "(None if f is None else str(f))", "(str(f))", (DESC,)),
    Mutante("M-LPF-10", "LPATF: «Sin dato» recibe un tercero vacio en vez de null", TD,
            "None if ca is None else terceros.get(uuid.UUID(ca))", '"" if ca is None else terceros.get(uuid.UUID(ca))',
            (SIN, ADIT)),
    Mutante("M-LPF-11", "LPATF: rompe el orden (tercero_id de la contraparte pasa al principio)", TD,
            '"actor_id": None if actor is None else str(actor), "nombre":',
            '"tercero_id": None if actor is None else terceros.get(actor), '
            '"actor_id": None if actor is None else str(actor), "nombre":', (ADIT,)),
    Mutante("M-LPF-12", "LPATF: rompe la aditividad (detalle previo sustituido por los campos nuevos)", TD,
            '{**j["detalle"], "tercero_id"', '{"tercero_id"', (ADIT,)),
    Mutante("M-LPF-13", "LPATF: se pierde un campo previo de la posicion (motivos)", TD,
            "j = p.json()\n", "j = p.json()\n        j.pop(\"motivos\")\n", (ADIT,)),
)


def _sha(datos: bytes) -> str:
    return hashlib.sha256(datos).hexdigest()


def _recuperar_si_aborto_previo() -> None:
    if MARCADOR.exists():
        ruta_rel, original_hex = MARCADOR.read_text("ascii").split("\n", 1)
        (RAIZ / ruta_rel).write_bytes(bytes.fromhex(original_hex.strip()))
        MARCADOR.unlink()
        raise SystemExit(f"ABORTADO: habia una mutacion a medias en {ruta_rel}; restaurada. "
                         "Revisa el arbol y vuelve a ejecutar.")


def _estado_arbol() -> str:
    return subprocess.run(["git", "status", "--porcelain"], cwd=RAIZ, capture_output=True, text=True).stdout


def _pytest(nodos: tuple[str, ...]) -> tuple[int, str]:
    """Un pytest por suite (tests/api y tests/database), cada uno con su rootdir; rc != 0 si alguno falla."""
    codigo, salida = 0, ""
    for suite in ("tests/api",):
        grupo = [x for x in nodos if x.startswith(suite + "/")]
        if not grupo:
            continue
        p = subprocess.run(
            [sys.executable, "-m", "pytest", *grupo, "-q", "-p", "no:cacheprovider", f"--rootdir={suite}", "-rfE"],
            cwd=RAIZ, capture_output=True, text=True, env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"})
        codigo = codigo or p.returncode
        salida += p.stdout + p.stderr
    return codigo, salida


def _a_disco(registro: dict) -> None:
    destino = os.environ.get("GAPTO_LPATF_MUTANTES_VEREDICTOS")
    if destino:
        with open(destino, "a", encoding="utf-8") as f:
            f.write(json.dumps(registro, ensure_ascii=False) + "\n")


def _guardar_salida(m: Mutante, salida: str) -> None:
    carpeta = os.environ.get("GAPTO_LPATF_MUTANTES_SALIDA")
    if carpeta:
        pathlib.Path(carpeta).mkdir(parents=True, exist_ok=True)
        (pathlib.Path(carpeta) / f"{m.ident}.log").write_text(salida, encoding="utf-8")


def comprobar_patrones(seleccion) -> list[str]:
    malos = []
    for m in seleccion:
        apariciones = (RAIZ / m.fichero).read_bytes().decode("utf-8").count(m.viejo)
        if apariciones != 1:
            malos.append(f"{m.ident}: patron encontrado {apariciones} veces en {m.fichero}")
    return malos


def ejecutar(m: Mutante) -> str:
    ruta = RAIZ / m.fichero
    original = ruta.read_bytes()
    sha_original = _sha(original)
    texto = original.decode("utf-8")
    MARCADOR.write_text(f"{m.fichero}\n{original.hex()}", "ascii")          # journal antes del primer byte
    try:
        ruta.write_bytes(texto.replace(m.viejo, m.nuevo, 1).encode("utf-8"))
        codigo, salida = _pytest(m.discriminantes)
        _guardar_salida(m, salida)
    finally:
        ruta.write_bytes(original)
        if _sha(ruta.read_bytes()) != sha_original:
            raise SystemExit(f"ABORTADO: restauracion fallida en {m.fichero}")
        MARCADOR.unlink()
    if "passed" not in salida and "failed" not in salida and "error" not in salida:
        return "NO_CLASIFICABLE pytest no llego a ejecutarse"
    fallos = [linea for linea in salida.splitlines() if linea.startswith(("FAILED", "ERROR"))]
    if codigo == 0:
        return "VIVO      ningun discriminante cae"
    nombres = [d.split("::", 1)[1] for d in m.discriminantes]
    if not any(nm in linea for nm in nombres for linea in fallos):
        return f"NO_CLASIFICABLE caen {len(fallos)} tests pero no un discriminante"
    return f"MUERTO    fallos={len(fallos)}"


def main(argv: list[str]) -> int:
    _recuperar_si_aborto_previo()
    seleccion = [m for m in MUTANTES if not argv or m.ident in argv]
    malos = comprobar_patrones(seleccion)
    if malos:
        print("\n".join(malos))
        raise SystemExit("ABORTADO (NO_CLASIFICABLE): patron con 0 o mas de 1 apariciones; no se muta nada.")
    arbol = _estado_arbol()
    nodos = tuple(dict.fromkeys(d for m in seleccion for d in m.discriminantes))
    codigo, salida = _pytest(nodos)
    if codigo != 0:
        print(salida[-4000:])
        raise SystemExit("ABORTADO: los discriminantes no estan verdes antes de mutar.")
    print(f"PREFLIGHT VERDE: {len(nodos)} discriminantes", flush=True)
    print("=== F06 1221 LPATF · MUTANTES ===", flush=True)
    muertos = 0
    for m in seleccion:
        veredicto = ejecutar(m)
        muertos += veredicto.startswith("MUERTO")
        _a_disco({"id": m.ident, "invariante": m.invariante, "fichero": m.fichero, "veredicto": veredicto.split()[0],
                  "detalle": veredicto, "discriminantes": list(m.discriminantes)})
        print(f"  {m.ident:10}  {veredicto}   [{m.invariante}]", flush=True)
        if veredicto.startswith("NO_CLASIFICABLE"):
            raise SystemExit(f"ABORTADO: {m.ident} NO_CLASIFICABLE")
    if _estado_arbol() != arbol:
        raise SystemExit("ABORTADO: el estado del arbol cambio durante la tirada.")
    print(f"RESULTADO: {muertos}/{len(seleccion)} muertos")
    return 0 if muertos == len(seleccion) else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
