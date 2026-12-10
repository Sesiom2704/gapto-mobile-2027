#!/usr/bin/env python3
# ============================================================
# GAPTO MOBILE 2027
# Fichero: f06_catclas.py
# Ruta: scripts/mutantes/f06_catclas.py
# Descripcion: Arnes de mutacion de F06 0912K · CAT-CLAS, servidor de clasificaciones de terceros (contrato CAT-CLAS
#   v0.1 §3 «al menos uno por mecanismo» y v0.2 B-INT «cada uno muerto por SU caso, nombrado»). Motor copiado SIN
#   cambios de logica de scripts/mutantes/f06_t2_cat_viv.py v0.2.0 (texto exacto con una sola aparicion, journal antes
#   del primer byte, restauracion verificada por SHA-256, preflight verde, base limpia por llamada con
#   scripts/dev/base_limpia_mutante.py, veredicto a disco): solo cambian la lista de mutantes, el marcador y las
#   variables de salida (GAPTO_CATCLAS_MUTANTES_VEREDICTOS / GAPTO_CATCLAS_MUTANTES_SALIDA).
#   Requiere GAPTO_TEST_DATABASE_URL (plantilla desechable, formato postgresql://) y GAPTO_CATCLAS_CONCURRENCIA=1
#   (discriminante de la bateria serie test_371 para M-CC-09).
#   Los mutantes de cliente (U-02, U-05/U-11, U-06/U-12, U-10) estan en el arnes Jest de 0912K, fuera de este fichero.
# Uso:
#   python scripts/mutantes/f06_catclas.py              # todos
#   python scripts/mutantes/f06_catclas.py M-CC-01      # subconjunto
# Version: 0.1.0 (F06 0912K CAT-CLAS, implementacion a riesgo; decision 09w)
# ============================================================
from __future__ import annotations

import hashlib
import json
import os
import pathlib
import subprocess
import sys
from dataclasses import dataclass

sys.path.insert(0, str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'dev'))
import base_limpia_mutante  # noqa: E402

RAIZ = pathlib.Path(__file__).resolve().parents[2]
TER = "backend/app/contratos/terceros.py"
REPO = "backend/app/contratos/repositorio.py"
T370 = "tests/api/test_370_f06_catclas_clasificaciones_servidor.py"
T371 = "tests/api/test_371_f06_catclas_concurrencia_serial.py"
MARCADOR = RAIZ / ".mutante_f06_catclas_en_curso"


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


MUTANTES = (
    Mutante("M-CC-01", "S-03 recorrido completo (la CTE no filtra enabled)", REPO,
            '            " SELECT c.id FROM d JOIN gapto.clasificaciones_tercero c ON c.parent_id = d.id"\n',
            '            " SELECT c.id FROM d JOIN gapto.clasificaciones_tercero c ON c.parent_id = d.id AND c.enabled"\n',
            (n(T370, "test_s03_rama_atraviesa_intermedio_desactivado"),
             n(T370, "test_s02_solo_rechaza_con_descendiente_activo_bajo_intermedio_desactivado"))),
    Mutante("M-CC-02", "S-04 atomicidad (un savepoint para todos los nodos)", TER,
            "    rechazo = ejecutar_escritura(sesion, escribir)               # S-04: UN savepoint para nodos y auditorias\n",
            "    rechazo = next((r for r in (ejecutar_escritura(sesion, lambda cid=cid: _desactivar_nodo(cid)) "
            "for cid in objetivo) if r is not None), None)\n",
            (n(T370, "test_s04_rollback_completo_con_fallo_inyectado"),)),
    Mutante("M-CC-03", "S-13 exclusion de los ya desactivados", TER,
            "    activos = [cid for cid in descendientes if estados.get(cid)]\n",
            "    activos = list(descendientes)\n",
            (n(T370, "test_s13_nodos_ya_desactivados_no_se_escriben_ni_se_auditan"),
             n(T370, "test_aj06_todo_desactivado_solo_deja_el_registro_de_intencion"))),
    Mutante("M-CC-04", "S-04 asignaciones y principal intactas", TER,
            '        repo.actualizar_clasificacion(sesion, cid, {"enabled": False})\n',
            '        repo.actualizar_clasificacion(sesion, cid, {"enabled": False})\n'
            '        sesion.ejecutar("UPDATE gapto.tercero_clasificaciones SET principal = false WHERE clasificacion_id = %s",'
            ' (cid,))\n',
            (n(T370, "test_s04_asignaciones_y_principal_intactas_y_ningun_tercero_sube_version"),)),
    Mutante("M-CC-05", "S-07 cadena activa en reactivar", TER,
            "        if not _cadena_activa(sesion, actual[\"parent_id\"]):\n"
            "            return Rechazo(e.CLASIFICACION_ANCESTRO_INACTIVO)     # S-07 (09o D2); sin cascada hacia dentro\n",
            "",
            (n(T370, "test_s07_reactivar_con_ancestro_lejano_desactivado"),)),
    Mutante("M-CC-06", "S-07 cadena entera en crear (no solo el padre)", TER,
            "        if not _cadena_activa(sesion, parent_id):\n"
            "            return Rechazo(e.ENTRADA_INVALIDA)                    # S-07: la cadena entera, no solo el padre\n",
            "        if not padre[\"enabled\"]:\n            return Rechazo(e.ENTRADA_INVALIDA)\n",
            (n(T370, "test_s07_crear_con_ancestro_lejano_desactivado"),)),
    Mutante("M-CC-07", "S-10 la principal tiene que estar activa", TER,
            "        if not elegida[\"enabled\"]:\n"
            "            return Rechazo(e.CLASIFICACION_PRINCIPAL_NO_ELEGIBLE)                         # S-10: activa\n",
            "",
            (n(T370, "test_aj01_principal_desactivada_o_con_cadena_inactiva_no_es_elegible"),)),
    Mutante("M-CC-08", "S-10 la principal tiene que tener la cadena activa", TER,
            "        if not _cadena_activa(sesion, elegida[\"parent_id\"]):\n"
            "            return Rechazo(e.CLASIFICACION_PRINCIPAL_NO_ELEGIBLE)                         # S-10: cadena activa\n",
            "",
            (n(T370, "test_aj01_principal_desactivada_o_con_cadena_inactiva_no_es_elegible"),)),
    Mutante("M-CC-09", "S-05 RAMA toma el advisory de terceros antes de calcular el conjunto", TER,
            "    repo_ter.tomar_advisory(sesion)                               # S-05: el conjunto se calcula BAJO el advisory\n",
            "",
            (n(T371, "test_q1_rama_frente_a_crear[A-primero]"), n(T371, "test_q1_rama_frente_a_crear[B-primero]"))),
    Mutante("M-CC-10", "S-01/S-11 omitir el modo equivale a SOLO", TER,
            "    modo = MODO_SOLO if modo_pedido is None else modo_pedido      # S-11: omitido = SOLO, tambien en el contenido\n",
            "    modo = MODO_RAMA if modo_pedido is None else modo_pedido\n",
            (n(T370, "test_s02_solo_rechaza_con_descendiente_activo_bajo_intermedio_desactivado"),
             n(T370, "test_aj04_omitir_modo_y_enviar_solo_son_la_misma_intencion"))),
    Mutante("M-CC-11", "S-12 el replay no recorre el arbol (devuelve lo registrado)", TER,
            "    if previo is not False:                                       # S-12: sin recorrer, escribir ni auditar\n",
            "    if previo is not False and False:\n",
            (n(T370, "test_aj03_replay_de_rama_no_recorre_ni_escribe"),)),
    Mutante("M-CC-12", "S-14 (a) mover un nodo activo exige la cadena activa", TER,
            "            if actual[\"enabled\"] and not _cadena_activa(sesion, parent_id):\n",
            "            if actual[\"enabled\"] and not padre[\"enabled\"]:\n",
            (n(T370, "test_s14a_mover_nodo_activo_bajo_ancestro_lejano_desactivado"),)),
    Mutante("M-CC-13", "S-11 el contenido lleva el modo normalizado (omitido == SOLO)", TER,
            '    contenido = {"row_version_esperada": row_version, "modo": modo}\n',
            '    contenido = {"row_version_esperada": row_version, "modo": modo_pedido}\n',
            (n(T370, "test_aj04_omitir_modo_y_enviar_solo_son_la_misma_intencion"),)),
    Mutante("M-CC-14", "S-11 intenciones historicas sin modo = SOLO en el replay", TER,
            '        previo = {"modo": MODO_SOLO, **(sellada.get("contenido") or {})}       # historicas sin `modo` = SOLO\n',
            '        previo = dict(sellada.get("contenido") or {})\n',
            (n(T370, "test_s11_intencion_historica_sin_modo_se_normaliza_como_solo"),)),
    Mutante("M-CC-15", "S-12 RAMA sin cambios deja igualmente el ancla de intencion", TER,
            "    if not objetivo and modo == MODO_SOLO:\n",
            "    if not objetivo:\n",
            (n(T370, "test_aj06_todo_desactivado_solo_deja_el_registro_de_intencion"),)),
    Mutante("M-CC-16", "S-02 SOLO rechaza con cualquier descendiente activo", TER,
            "    if modo == MODO_SOLO and activos:\n",
            "    if modo == MODO_SOLO and False:\n",
            (n(T370, "test_s02_solo_rechaza_con_descendiente_activo_bajo_intermedio_desactivado"),)),
    Mutante("M-CC-17", "S-14 (b) mover un nodo desactivado no exige cadena", TER,
            "            if actual[\"enabled\"] and not _cadena_activa(sesion, parent_id):\n",
            "            if not _cadena_activa(sesion, parent_id):\n",
            (n(T370, "test_aj07_mover_nodo_desactivado_sin_exigir_cadena"),)),
    Mutante("M-CC-18", "S-15 ancestro_inactivo leido en la peticion", REPO,
            '            ") CYCLE id SET es_ciclo USING ruta SELECT 1 FROM a WHERE NOT es_ciclo AND NOT a.enabled) "\n',
            '            ") CYCLE id SET es_ciclo USING ruta SELECT 1 FROM a WHERE NOT es_ciclo AND false) "\n',
            (n(T370, "test_aj10_ficha_con_enabled_actual_y_ancestro_inactivo"),)),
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


@base_limpia_mutante.por_llamada
def _pytest(nodos: tuple[str, ...]) -> tuple[int, str]:
    """Un pytest por suite (tests/api y tests/database), cada uno con su rootdir; rc != 0 si alguno falla."""
    codigo, salida = 0, ""
    for suite in ("tests/api", "tests/database"):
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
    destino = os.environ.get("GAPTO_CATCLAS_MUTANTES_VEREDICTOS")
    if destino:
        with open(destino, "a", encoding="utf-8") as f:
            f.write(json.dumps(registro, ensure_ascii=False) + "\n")


def _guardar_salida(m: Mutante, salida: str) -> None:
    carpeta = os.environ.get("GAPTO_CATCLAS_MUTANTES_SALIDA")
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
    print("=== F06 0912K CAT-CLAS · MUTANTES DE SERVIDOR ===", flush=True)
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
