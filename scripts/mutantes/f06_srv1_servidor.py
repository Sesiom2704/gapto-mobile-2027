#!/usr/bin/env python3
# ============================================================
# GAPTO MOBILE 2027
# Fichero: f06_srv1_servidor.py
# Ruta: scripts/mutantes/f06_srv1_servidor.py
# Descripcion: Arnes de mutacion de F06 1220 SRV-1 (17ae cuotas pagadas y 17y cascada de «asociada a vivienda»).
#   Mismo motor que scripts/mutantes/f06_t2_cat_viv.py: sustitucion de texto EXACTO que aparece una sola vez (0 o mas
#   de 1 -> NO_CLASIFICABLE y el arnes PARA); journal con el contenido original ANTES del primer byte mutado (si una
#   ejecucion anterior se corto, restaura y aborta); restauracion verificada por SHA-256 tras cada mutante; preflight
#   con los discriminantes verdes; MUERTO solo si cae uno de SUS discriminantes. Sin base limpia por mutante: los
#   tests crean tenants propios; requiere GAPTO_TEST_DATABASE_URL (base DESECHABLE con 0001..0356, formato
#   postgresql://). Los tests de tests/api NO se ejecutan en paralelo con otro arnes o suite sobre la misma base.
#   Veredictos a GAPTO_SRV1_MUTANTES_VEREDICTOS (una linea JSON por mutante) y salida a GAPTO_SRV1_MUTANTES_SALIDA.
# Uso:
#   python scripts/mutantes/f06_srv1_servidor.py              # todos
#   python scripts/mutantes/f06_srv1_servidor.py M-SRV-01     # subconjunto
# Version: 0.1.0 (F06 1220 SRV-1)
# Version: 0.1.1 (F06 1220 INTERESES · 17ay-a): M-SRV-02, M-SRV-04 y M-SRV-05 reanclados al nuevo texto de `cuotas_pagadas` (SQL compartido SQL_HECHOS_CUOTA_LEGACY y recuento por fecha); mismos discriminantes.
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
FIN = "backend/app/patrimonio/vistas/financiaciones.py"
SERV = "backend/app/categorias/servicio.py"
T473 = "tests/api/test_473_f06_1220_srv1_17ae_cuotas_pagadas.py"
T474 = "tests/api/test_474_f06_1220_srv1_17y_cascada_vivienda.py"
MARCADOR = RAIZ / ".mutante_f06_srv1_en_curso"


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


MUTANTES: tuple[Mutante, ...] = (
    Mutante("M-SRV-01", "17ae: solo cuentan las cuotas REALIZADAS", FIN,
            "count(*) FILTER (WHERE p.estado = 'REALIZADA')", "count(*)",
            (n(T473, "test_o_17ae_01_cuadro_sin_pagos_es_cero_de_n"),)),
    Mutante("M-SRV-02", "17ae: el pago 2027 con vinculo legacy no se cuenta dos veces", FIN,
            "AND NOT EXISTS (SELECT 1 FROM gapto.financiacion_cuotas q JOIN gapto.prevision_hechos ph \"\n"
            "        \"ON ph.prevision_id = q.prevision_id WHERE q.financiacion_entidad_id = %s AND ph.hecho_id = h.id)\",\n"
            "        (fid, fid, fid))[0]",
            "\",\n        (fid, fid))[0]",
            (n(T473, "test_o_17ae_03_el_pago_2027_con_vinculo_legacy_no_se_cuenta_dos_veces"),)),
    Mutante("M-SRV-03", "17ae: sin cuadro ni pagos es None, no 0", FIN,
            "if int(total) == 0 and pagadas == 0:", "if False:",
            (n(T473, "test_o_17ae_05_sin_cuadro_ni_pagos_es_null_no_cero"),)),
    Mutante("M-SRV-04", "17ae: el pago legacy de intereses exige efecto GASTO", FIN,
            "\"AND v.tipo_relacion = 'RELACIONADO_CON' AND EXISTS (SELECT 1 FROM gapto.hecho_efectos e \"\n"
            "    \"WHERE e.hecho_id = v.hecho_id AND e.tipo_efecto = 'GASTO') \"\n",
            "\"AND v.tipo_relacion = 'RELACIONADO_CON' \"\n",
            (n(T473, "test_o_17ae_04_legacy_sin_cuadro_cuenta_solo_pagos_validos"),)),
    Mutante("M-SRV-05", "17ae: el pago legacy exige hecho ACTIVO", FIN,
            "\"SELECT count(DISTINCT h.fecha_hecho) FROM gapto.hechos_financieros h WHERE h.estado = 'ACTIVO' \"",
            "\"SELECT count(DISTINCT h.fecha_hecho) FROM gapto.hechos_financieros h WHERE TRUE \"",
            (n(T473, "test_o_17ae_04_legacy_sin_cuadro_cuenta_solo_pagos_validos"),)),
    Mutante("M-SRV-06", "17ae: total null sin cuadro", FIN,
            "\"total\": int(total) if int(total) > 0 else None}", "\"total\": int(total)}",
            (n(T473, "test_o_17ae_04_legacy_sin_cuadro_cuenta_solo_pagos_validos"),)),
    Mutante("M-SRV-07", "17y: la cascada recorre el subarbol", SERV,
            "repo.bloquear(sesion, repo.subarbol(sesion, categoria_id))", "repo.bloquear(sesion, [])",
            (n(T474, "test_o_17y_01_cascada_marca_padre_y_todos_los_descendientes"),)),
    Mutante("M-SRV-08", "17y: todo o nada (savepoint de comando)", SERV,
            "with sesion.conexion.transaction():  # savepoint de alcance de comando: todo o nada",
            "if True:  # savepoint de alcance de comando: todo o nada",
            (n(T474, "test_o_17y_07_todo_o_nada_un_rechazo_a_mitad_revierte_padre_e_hijas"),)),
    Mutante("M-SRV-09", "17y: la subcategoria de ingreso se omite", SERV,
            'if hija["ambito"] == "INGRESO":', "if False:",
            (n(T474, "test_o_17y_02_subcategoria_de_ingreso_se_omite_con_aviso"),)),
    Mutante("M-SRV-10", "17y: las hijas se marcan a SI", SERV,
            'marcada = marcar_vivienda(sesion, categoria_id=cid, asociada=True,',
            'marcada = marcar_vivienda(sesion, categoria_id=cid, asociada=False,',
            (n(T474, "test_o_17y_01_cascada_marca_padre_y_todos_los_descendientes"),)),
    Mutante("M-SRV-11", "17y: ya marcadas = idempotente", SERV,
            "idempotente=not modificadas,", "idempotente=False,",
            (n(T474, "test_o_17y_03_ya_marcadas_sin_escritura_y_repeticion_idempotente"),)),
    Mutante("M-SRV-12", "17y: el padre se marca con la row_version del cliente", SERV,
            "padre = marcar_vivienda(sesion, categoria_id=categoria_id, asociada=True, row_version=row_version)",
            "padre = marcar_vivienda(sesion, categoria_id=categoria_id, asociada=True,\n"
            "                            row_version=repo.leer(sesion, categoria_id)[\"row_version\"])",
            (n(T474, "test_o_17y_08_version_desfasada_e_ingreso_no_escriben"),)),
    Mutante("M-SRV-13", "17y: la cascada toma el advisory primero", SERV,
            "def marcar_vivienda_en_rama(sesion: SesionMotor, *, categoria_id, row_version: int) -> Resultado | Rechazo:\n    repo.tomar_advisory(sesion)\n",
            "def marcar_vivienda_en_rama(sesion: SesionMotor, *, categoria_id, row_version: int) -> Resultado | Rechazo:\n",
            (n("tests/api/test_154_f05_01_inventario_categorias.py", "test_i8_todo_comando_toma_el_advisory_primero"),)),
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
    destino = os.environ.get("GAPTO_SRV1_MUTANTES_VEREDICTOS")
    if destino:
        with open(destino, "a", encoding="utf-8") as f:
            f.write(json.dumps(registro, ensure_ascii=False) + "\n")


def _guardar_salida(m: Mutante, salida: str) -> None:
    carpeta = os.environ.get("GAPTO_SRV1_MUTANTES_SALIDA")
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
    print("=== F06 1220 SRV-1 · MUTANTES ===", flush=True)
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
