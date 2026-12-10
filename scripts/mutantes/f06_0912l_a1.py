#!/usr/bin/env python3
# ============================================================
# GAPTO MOBILE 2027
# Fichero: f06_0912l_a1.py
# Ruta: scripts/mutantes/f06_0912l_a1.py
# Descripcion: Arnes VERSIONADO de mutantes de F06 0912L A1 (04b revision de la renta; mandato 7c343d8b…, contrato
#   tanda A v0.2.2 §A1.4 puntos 1-4 y §A1.6). Cubre:
#     - R-T3-04: M-RN01-VERSION y M-RN01-EXCEPCION (pertenencia RN-01 / O-A19 de cerrar_version y
#       actualizar_excepcion), que hasta hoy solo existian como ejecucion de M2 B0 (HANDOFF_F06-04_M2_B0 §3);
#     - M-REN-03-A (G-REN-03-A invertida) y M-T230-FLAG (grafo de test_230 con el flag en los dos estados);
#     - la discriminacion minima de §A1.6 (UNIQUE parcial, CHECK de porcentaje, version futura, examen de
#       requieren_revision, desplazamiento al primer mes abierto, replay por intencion) y una por guarda de W8-W10;
#     - el bloqueo de la 0357 (ROT-TAD-01 ventana B).
#   Cada mutante es una sustitucion de texto EXACTO (el texto viejo aparece UNA vez o el mutante es INVALIDO) con sus
#   oraculos declarados (nodos de pytest). Veredictos: MUERTO (falla un oraculo declarado), MUERTO_POR_OTRO (falla otro
#   test del lote, no el declarado), VIVO, INVALIDO.
#   PASS = preflight verde (ficheros objetivo sin cambios desde el arranque; control SIN mutacion con todos los
#   oraculos verdes y sin saltos) + todos MUERTOS.
#   Guardas D-181/D-192: E/S byte a byte; journal JSON durable (fsync + os.replace) FUERA del repositorio ANTES de tocar
#   el primer byte, con los bytes originales; journal pendiente al arrancar -> restaura, verifica SHA-256 y aborta con
#   NO-PASS; restauracion verificada tras cada mutante; veredictos a disco (JSONL con fsync) en --salida; la base de
#   pruebas debe ser loopback (nunca proveedor).
# Requisitos:
#   - GAPTO_TEST_DATABASE_URL (formato postgresql://, loopback) a una base DESECHABLE con la cadena hasta 0357.
#   - --salida fuera del repositorio.
# Uso:
#   python scripts/mutantes/f06_0912l_a1.py --salida C:/DEV/evidencia_0912L/A1/mutantes_<yyyyMMdd-HHmmss>
#     [--solo M-RN01-VERSION ...]
# Version: 0.1.0 (F06 0912L A1; mandato 7c343d8b…; contrato tanda A v0.2.2 §A1.4 y §A1.6)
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
JOURNAL = pathlib.Path("C:/DEV/evidencia_0912L/A1/_journal_mutantes_a1.json")

REPO = "backend/app/repositories/reglas_repository.py"
REV = "backend/app/alquileres/revision.py"
MOD = "backend/app/contratos/modelos.py"
MIG = "migrations/0357_f06_04b_revision_renta.sql"
T230 = "tests/api/test_230_f05_d052_no_invocacion_f06.py"
T129 = "tests/backend/test_129_f04_r1_huecos.py::"
T14P = "tests/backend/test_14p_f06_02_03_modelos_y_errores_puros.py::"
T052 = "tests/database/test_052_f06_04b_0357_revision_renta.py::"
T373 = "tests/api/test_373_f06_04b_revision_renta.py::"


@dataclass(frozen=True)
class Mutante:
    ident: str
    invariante: str
    fichero: str
    viejo: str
    nuevo: str
    oraculos: tuple[str, ...]


CATALOGO: tuple[Mutante, ...] = (
    # ---- R-T3-04 (A1.4 punto 2): pertenencia RN-01 / O-A19
    Mutante("M-RN01-VERSION", "cerrar_version sin pertenencia a la regla (UPDATE)", REPO,
            "         WHERE v.id = %s::uuid AND v.regla_id = %s::uuid\n        RETURNING",
            "         WHERE v.id = %s::uuid AND %s::uuid IS NOT NULL\n        RETURNING",
            (T129 + "test_rvrx_crear_version_de_a_no_cierra_una_version_de_b",)),
    Mutante("M-RN01-EXCEPCION", "actualizar_excepcion sin pertenencia a la regla (UPDATE)", REPO,
            "         WHERE e.id = %s::uuid AND e.regla_id = %s::uuid\n        RETURNING",
            "         WHERE e.id = %s::uuid AND %s::uuid IS NOT NULL\n        RETURNING",
            (T129 + "test_rvrx_corregir_excepcion_de_a_no_reescribe_una_excepcion_de_b",)),
    # ---- test_230 (A1.4 puntos 3 y 4)
    Mutante("M-REN-03-A", "crear_version concedido a otro modulo de la matriz", T230,
            '                                                "ReglasService.corregir_excepcion"}),\n'
            "    # F06 0912L A1",
            '                                                "ReglasService.corregir_excepcion",\n'
            '                                                "ReglasService.crear_version"}),\n'
            "    # F06 0912L A1",
            (T230 + "::test_g_ren_03_a_crear_version_solo_en_revision_y_sin_exposicion",)),
    Mutante("M-T230-FLAG", "el grafo ignora el flag (siempre rentas_04a=False)", T230,
            "    salida = grafo(request.param)\n", "    salida = grafo(False)\n",
            (T230 + "::test_control_positivo_el_grafo_alcanza_el_motor",)),
    # ---- 0357 (A1.6 y ROT-TAD-01)
    Mutante("M-A1-0357-LOCK", "sin LOCK TABLE previo al precheck vinculante", MIG,
            "LOCK TABLE gapto.contratos, gapto.entidades, gapto.reglas_financieras, "
            "gapto.contrato_revision_renta_versiones\n    IN SHARE ROW EXCLUSIVE MODE;\n",
            "SELECT 1;\n",
            (T052 + "test_rot_tad_01_ventana_b_el_lock_impide_escribir_hasta_el_fin_del_ddl",)),
    Mutante("M-A1-0357-UNIQUE-PARCIAL", "una original por aniversario sin el WHERE parcial (cadena imposible)", MIG,
            "    ON gapto.renta_revisiones (contrato_entidad_id, aniversario) WHERE rectifica_a_id IS NULL;",
            "    ON gapto.renta_revisiones (contrato_entidad_id, aniversario);",
            (T052 + "test_0357_una_original_por_aniversario_y_cadena_lineal",)),
    Mutante("M-A1-0357-CHECK-PCT", "CHECK de porcentaje admite 0", MIG,
            "        CHECK (porcentaje_fijo IS NULL OR porcentaje_fijo > 0);",
            "        CHECK (porcentaje_fijo IS NULL OR porcentaje_fijo >= 0);",
            (T052 + "test_0357_unique_parcial_de_regla_renta_y_check_del_porcentaje",)),
    Mutante("M-A1-MODELOS-PCT", "validar_clausula admite porcentaje 0", MOD,
            "    if c.porcentaje_fijo is not None and c.porcentaje_fijo <= 0:",
            "    if c.porcentaje_fijo is not None and c.porcentaje_fijo < 0:",
            (T14P + "test_o_ren_25e_porcentaje_fijo_no_positivo",)),
    # ---- revision.py (A1.6 y una por guarda)
    Mutante("M-A1-VERSION-FUTURA", "sin la precondicion de version programada (IPC-10)", REV,
            '        if m.vigente["vigente_desde"] > hoy or any(',
            '        if any(',
            (T373 + "test_ipc_10_segunda_revision_con_version_programada",)),
    Mutante("M-A1-REQ-REVISION", "no se examina requieren_revision (R-A1-04)", REV,
            "        if res.requieren_revision or res.canceladas_fuera_de_segmento:",
            "        if res.canceladas_fuera_de_segmento:",
            (T373 + "test_r_a1_04_requieren_revision_hace_fallar_el_comando_entero",)),
    Mutante("M-A1-DESPLAZAMIENTO", "no se desplaza al primer mes abierto (IPC-02/03)", REV,
            "        if not periodos.meses_cerrados(sesion, [efectiva]):\n            break",
            "        if True:\n            break",
            (T373 + "test_ipc_02_y_03_mes_contractual_cerrado_desplaza_al_primer_mes_abierto",)),
    Mutante("M-A1-REPLAY", "sin replay por intencion en W8 (IPC-11, O-REN-25f)", REV,
            "    previo = _replay_revision(sesion, intencion_id, contrato_id, operacion, contenido)\n"
            "    if isinstance(previo, Rechazo):\n        return previo\n    if previo is not None:",
            "    previo = _replay_revision(sesion, intencion_id, contrato_id, operacion, contenido)\n"
            "    if isinstance(previo, Rechazo):\n        return previo\n    if False:",
            (T373 + "test_ipc_11_replay_tras_cambiar_los_periodos_devuelve_lo_persistido",
             T373 + "test_o_ren_25f_replay_misma_intencion_y_segunda_revision")),
    Mutante("M-A1-INDICE-CERO", "indice 0 aplica una subida (O-REN-25c)", REV,
            "    sube = datos.modo == IMPORTE or (indice is not None and indice > 0)",
            "    sube = datos.modo == IMPORTE or (indice is not None and indice >= 0)",
            (T373 + "test_indice_no_positivo_mantiene_la_renta[25c_indice_cero]",)),
    Mutante("M-A1-SOLO-IPC", "D-REN-09 solo para IPC (O-REN-25d)", REV,
            'TIPOS_CON_INDICE = ("IPC", "INDICE", "OTRO")', 'TIPOS_CON_INDICE = ("IPC",)',
            (T373 + "test_indice_no_positivo_mantiene_la_renta[25d_otro_indice]",)),
    Mutante("M-A1-CONTRACTUAL", "rige_desde sin el mes de aviso (O-REN-27)", REV,
            "    return _dia_1_no_anterior(max(mas_meses(aviso, 1), aniversario))",
            "    return _dia_1_no_anterior(max(aviso, aniversario))",
            (T373 + "test_o_ren_27_aviso_el_10_rige_el_mes_siguiente",)),
    Mutante("M-A1-FLOOR", "redondeo al euro mas cercano en vez de a la baja (O-REN-30)", REV,
            "    return exacta, exacta.to_integral_value(rounding=decimal.ROUND_FLOOR).quantize(CENTIMO)",
            "    return exacta, exacta.to_integral_value(rounding=decimal.ROUND_HALF_UP).quantize(CENTIMO)",
            (T373 + "test_o_ren_30_formula_de_control_574",)),
    Mutante("M-A1-TOPE", "el topado no se limita al tope (O-REN-22)", REV,
            '    nueva_c = min(maximo, exacta_c.to_integral_value(rounding=decimal.ROUND_FLOOR)).quantize(CENTIMO)',
            '    nueva_c = exacta_c.to_integral_value(rounding=decimal.ROUND_FLOOR).quantize(CENTIMO)',
            (T373 + "test_grupo_con_tope_una_udt_dos_versiones_dos_filas[o_ren_22]",)),
    Mutante("M-A1-ELEGIBLE", "receptor solo elegible en el aniversario (IPC-07)", REV,
            "        if not (_elegible_en(sesion, tope, contratos, aniv) and _elegible_en(sesion, tope, contratos, "
            "efectiva)):",
            "        if not _elegible_en(sesion, tope, contratos, aniv):",
            (T373 + "test_ipc_07_receptor_no_elegible_en_la_fecha_efectiva",)),
    Mutante("M-A1-HORIZONTE", "meses cerrados del horizonte ignorados (IPC-04)", REV,
            "        if cerrados:                                                                   # (a)(b) IPC-04",
            "        if False:                                                                      # (a)(b) IPC-04",
            (T373 + "test_ipc_04_periodo_cerrado_posterior_al_primer_mes_abierto",)),
    Mutante("M-A1-COBROS", "realidad activa en el horizonte sobrescrita (R-A1-02 f)", REV,
            '        if any(p["estado"] == ABIERTA and p["recalculo_automatico"] and p["hechos_activos"] > 0 '
            "for p in horizonte):",
            "        if False:",
            (T373 + "test_r_a1_02_f_realidad_activa_en_el_horizonte_no_se_sobrescribe",)),
    Mutante("M-A1-MEDIO-MES", "medio mes acordado modificado sin confirmar (IPC-09)", REV,
            "    if faltan:\n", "    if False:\n",
            (T373 + "test_ipc_09_medio_mes_acordado_exige_confirmar_su_importe",)),
    Mutante("M-A1-YA-REGISTRADA", "segunda revision del mismo aniversario admitida (O-REN-25f)", REV,
            "            if vigentes:\n                return Rechazo(e.REVISION_YA_REGISTRADA)",
            "            if False:\n                return Rechazo(e.REVISION_YA_REGISTRADA)",
            (T373 + "test_o_ren_25f_replay_misma_intencion_y_segunda_revision",)),
    Mutante("M-A1-APLICADA-RECT", "una APLICADA se puede rectificar (R-A1-07)", REV,
            '        if any(r["decision"] == APLICADA for r in rectificadas.values()):',
            "        if False:",
            (T373 + "test_o_ren_25g_rectificar_la_no_aplicada_de_alle",)),
    Mutante("M-A1-SIN-SUBIDA", "W10 rectifica sin subida (O-REN-25g 1)", REV,
            "    if rectifica_id is not None and not sube:", "    if False:",
            (T373 + "test_o_ren_25g_rectificar_la_no_aplicada_de_alle",)),
    Mutante("M-A1-W9-MOTIVO", "W9 sin motivo (O-REN-28)", REV,
            "    del reloj\n    if not datos.motivo or not datos.motivo.strip():",
            "    del reloj\n    if False:",
            (T373 + "test_o_ren_28_no_aplicar_exige_motivo_y_la_tarea_desaparece",)),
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
