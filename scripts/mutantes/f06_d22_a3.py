#!/usr/bin/env python3
# ============================================================
# GAPTO MOBILE 2027
# Fichero: f06_d22_a3.py
# Ruta: scripts/mutantes/f06_d22_a3.py
# Descripcion: Arnes VERSIONADO de mutantes de F06 dictamen 22 · A3 (mandato ad71a87e…; AJ-D22-02..06; matriz
#   MATRIZ_ALTAS_A3_D22_v1.0). Doble discriminacion: (I) INVENTARIO (punto dinamico, ruta, escritor o llamador no
#   autorizado detectado por el test de inventario) y (II) GARANTIA (seguridad SQL, rol, atomicidad, serializacion del
#   0P, ancla y columnas de W-E11), cada mutante con su oraculo declarado y su CAUSA (texto que debe aparecer en el
#   fallo). Mutantes sobre el codigo de producto de 0912L A3 SOLO mientras dura cada mutante (restauracion verificada
#   por SHA-256); el commit de D22 no toca producto.
#   Veredictos: MUERTO (falla un oraculo declarado CON su causa), MUERTO_SIN_CAUSA, MUERTO_POR_OTRO, VIVO, INVALIDO. Un
#   fallo de preflight o de carga no es una muerte (D-181, D-192, D-193). Declarados sin ejecucion en NO_EJECUTABLES
#   (no cuentan como muertos). PASS = preflight verde (control SIN mutacion verde) + todos MUERTOS.
#   Guardas D-181/D-192: journal JSON durable FUERA del repo antes de tocar un byte; journal pendiente al arrancar ->
#   restaura, verifica SHA-256 y aborta con NO-PASS; restauracion verificada tras cada mutante; veredictos JSONL.
# Requisitos: GAPTO_TEST_DATABASE_URL (postgresql://, loopback) a una base DESECHABLE; --salida fuera del repo;
#   tests/api SOLO bajo el cerrojo AD-05 (lo toma quien invoca el arnes).
# Uso: python scripts/mutantes/f06_d22_a3.py --salida C:/DEV/evidencia_d22/A3/mut_<ts> [--solo ...]
# Version: 0.1.0 (F06 dictamen 22 · A3; solo pruebas y arneses)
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
JOURNAL = pathlib.Path("C:/DEV/evidencia_d22/A3/_journal_mutantes_d22.json")
COMUN = "backend/app/patrimonio/vistas/comun.py"
STOCKS = "backend/app/patrimonio/vistas/stocks.py"
RUTAS = "backend/app/patrimonio/vistas/rutas.py"
UT = "backend/app/core/unidad_trabajo.py"
FE = "backend/app/patrimonio/financiacion_edicion.py"
CC = "backend/app/patrimonio/cuenta_cargo.py"
T154 = "tests/api/test_154_f05_01_inventario_categorias.py::"
T212 = "tests/api/test_212_f05_gate_g9_rol_real.py::test_g9_sin_security_definer_ni_rol_privilegiado"
T215 = "tests/api/test_215_f05_07_mpg_atomicidad_multirregistro.py::"
T252 = "tests/api/test_252_f06_01_b2_coste_completitud.py::"
T283 = "tests/api/test_283_f06_t2_a3_0352_oraculos.py::"
T314 = "tests/api/test_314_f06_t4_aj05_plazos_desenlaces.py::test_c13_plazo_agotado_no_es_error_motor_y_lo_traduce_un_manejador_global"
T374 = "tests/api/test_374_f06_06_pat_vistas.py::"
T382 = "tests/api/test_382_f06_d22_a3_garantias.py::"
_0P_FE = "    bloquear_intencion_propiedad(sesion, intencion_id)          # 0P, primer recurso\n    raiz = _bloquear(sesion, financiacion_id)\n"


@dataclass(frozen=True)
class Mutante:
    ident: str
    invariante: str
    fichero: str
    viejo: str
    nuevo: str
    oraculos: tuple[str, ...]
    causa: str


CATALOGO: tuple[Mutante, ...] = (
    # ---------------- test_154 · seguridad SQL de participaciones (AJ-D22-02)
    Mutante("M-D22-154a", "II: fuente de identificador no autorizada (no literal) en un llamador", STOCKS,
            'c.participaciones(sesion, "cuenta_participaciones", "cuenta_id", [f[0] for f in filas])',
            'c.participaciones(sesion, "cuenta_" + "participaciones", "cuenta_id", [f[0] for f in filas])',
            (T154 + "test_i6b_participaciones_identificador_cerrado_y_valores_parametrizados",),
            "fuente de identificador no autorizada"),
    Mutante("M-D22-154b", "I: punto de SQL dinamico nuevo no inventariado", COMUN,
            "def actor_self(sesion) -> uuid.UUID | None:\n",
            'def _contar(sesion, tabla):\n    return sesion.uno(f"SELECT count(*) FROM gapto.{tabla}")\n\n\n'
            "def actor_self(sesion) -> uuid.UUID | None:\n",
            (T154 + "test_i6_sql_de_tabla_dinamica_solo_en_lista_blanca",), "_contar"),
    Mutante("M-D22-154c", "II: un valor interpolado en el SQL en lugar de %s", COMUN,
            'f"WHERE {columna} = ANY(%s) ORDER BY {columna}, vigente_desde, id"',
            'f"WHERE {columna} = ANY(%s) AND {len(ids)} > 0 ORDER BY {columna}, vigente_desde, id"',
            (T154 + "test_i6b_participaciones_identificador_cerrado_y_valores_parametrizados",), "len(ids)"),
    Mutante("M-D22-154d", "II: sin la guarda de pares cerrados", COMUN,
            '    assert (tabla, columna) in (("entidad_participaciones", "entidad_id"), ("cuenta_participaciones", "cuenta_id"))\n',
            "",
            (T154 + "test_i6b_participaciones_identificador_cerrado_y_valores_parametrizados",), "guarda"),
    # ---------------- test_212 · rol (AJ-D22-03)
    Mutante("M-D22-212a", "segundo cambio de rol no autorizado", FE,
            "def _snapshot(sesion: SesionMotor, fid: uuid.UUID) -> str:\n",
            'def _snapshot(sesion: SesionMotor, fid: uuid.UUID) -> str:\n    sesion.ejecutar("SET LOCAL ROLE gapto_owner")\n',
            (T212,), "SET LOCAL ROLE gapto_owner"),
    Mutante("M-D22-212b", "otro rol en el unico cambio", UT,
            'cursor.execute(f"SET LOCAL ROLE {self._rol_runtime}")', 'cursor.execute("SET LOCAL ROLE gapto_owner")',
            (T212,), "gapto_owner"),
    Mutante("M-D22-212c", "cambio de rol sin LOCAL", UT,
            'cursor.execute(f"SET LOCAL ROLE {self._rol_runtime}")', 'cursor.execute(f"SET ROLE {self._rol_runtime}")',
            (T212,), "SET ROLE {self._rol_runtime}"),
    Mutante("M-D22-212d", "SECURITY DEFINER nuevo en una cadena ejecutable", FE,
            'TABLA = "entidades"\n',
            'TABLA = "entidades"\n_DDL = "CREATE FUNCTION gapto.d22() RETURNS int LANGUAGE sql SECURITY DEFINER AS $$ SELECT 1 $$"\n',
            (T212,), "SECURITY DEFINER"),
    # ---------------- test_215 · atomicidad (AJ-D22-04)
    Mutante("M-D22-215a", "I: ruta POST nueva sin clasificar", RUTAS,
            '    @app.post("/v1/financiaciones/{financiacion_id}/cuenta-cargo", dependencies=dep)\n',
            '    @app.post("/v1/financiaciones/{financiacion_id}/d22-sin-clasificar", dependencies=dep)\n'
            '    def _d22(financiacion_id: uuid.UUID):\n        return {}\n\n'
            '    @app.post("/v1/financiaciones/{financiacion_id}/cuenta-cargo", dependencies=dep)\n',
            (T215 + "test_inventario_post_cerrado",), "d22-sin-clasificar"),
    Mutante("M-D22-215b", "II: escritura parcial tragada (savepoint por prevision)", CC,
            '    for _numero, _venc, pid in objetivo:\n'
            '        sesion.ejecutar("UPDATE gapto.previsiones SET cuenta_salida_esperada_id = %s, row_version = row_version + 1, "\n'
            '                        "updated_at = now() WHERE id = %s", (cuenta_id, pid))\n',
            '    for _numero, _venc, pid in objetivo:\n'
            '        try:\n'
            '            with sesion.conexion.transaction():\n'
            '                sesion.ejecutar("UPDATE gapto.previsiones SET cuenta_salida_esperada_id = %s, row_version = row_version + 1, "\n'
            '                                "updated_at = now() WHERE id = %s", (cuenta_id, pid))\n'
            '        except Exception:\n'
            '            continue\n',
            (T215 + "test_d22_w_e13_fallo_en_la_segunda_prevision_sin_estado_parcial",), "escrituras parciales"),
    # ---------------- test_252 · serializacion 0P (AJ-D22-05)
    Mutante("M-D22-252a", "II: W-E11 sin el lock de la intencion", FE,
            _0P_FE, "    raiz = _bloquear(sesion, financiacion_id)\n",
            (T382 + "test_d22_252_w_e11_misma_intencion_otra_financiacion_espera_y_se_rechaza",), "no espero el advisory"),
    Mutante("M-D22-252b", "II: W-E11 con el lock tardio (tras el bloqueo de la fila y el replay)", FE,
            _0P_FE + "    if raiz is None:\n        return Rechazo(NO_ENCONTRADA)\n"
            "    replay = _replay(sesion, intencion_id, financiacion_id, contenido)\n",
            "    raiz = _bloquear(sesion, financiacion_id)\n    if raiz is None:\n        return Rechazo(NO_ENCONTRADA)\n"
            "    replay = _replay(sesion, intencion_id, financiacion_id, contenido)\n"
            "    bloquear_intencion_propiedad(sesion, intencion_id)\n",
            (T382 + "test_d22_252_w_e11_misma_intencion_otra_financiacion_espera_y_se_rechaza",), "Resultado("),
    Mutante("M-D22-252c", "II: W-E13 con el lock sobre un identificador incorrecto", CC,
            "    bloquear_intencion_propiedad(sesion, intencion_id)          # 0P, primer recurso\n",
            "    bloquear_intencion_propiedad(sesion, financiacion_id)          # 0P, primer recurso\n",
            (T382 + "test_d22_252_w_e13_misma_intencion_otra_financiacion_espera_y_se_rechaza",), "no espero el advisory"),
    Mutante("M-D22-252d", "II: W-E13 con el orden alterado (financiacion antes que las cuentas)", CC,
            "    _bloquear_cuentas(sesion, cuentas)\n"
            "    sesion.uno(\"SELECT id FROM gapto.cuenta_capacidades WHERE cuenta_id = %s AND capacidad_codigo = 'PAGAR_GASTO' \"\n"
            "               \"FOR SHARE\", (nueva,))\n"
            "    fila = sesion.uno(\"SELECT e.row_version, f.estado FROM gapto.entidades e JOIN gapto.financiaciones f \"\n"
            "                      \"ON f.entidad_id = e.id WHERE e.id = %s FOR NO KEY UPDATE OF e\", (fid,))\n",
            "    fila = sesion.uno(\"SELECT e.row_version, f.estado FROM gapto.entidades e JOIN gapto.financiaciones f \"\n"
            "                      \"ON f.entidad_id = e.id WHERE e.id = %s FOR NO KEY UPDATE OF e\", (fid,))\n"
            "    _bloquear_cuentas(sesion, cuentas)\n"
            "    sesion.uno(\"SELECT id FROM gapto.cuenta_capacidades WHERE cuenta_id = %s AND capacidad_codigo = 'PAGAR_GASTO' \"\n"
            "               \"FOR SHARE\", (nueva,))\n",
            (T374 + "test_w_e13_orden_de_locks_cuentas_antes_que_financiacion",), "FIN"),
    Mutante("M-D22-252e", "I: llamador nuevo del 0P no inventariado", FE,
            "def _snapshot(sesion: SesionMotor, fid: uuid.UUID) -> str:\n",
            "def _d22_bloqueo(sesion, i):\n    from app.propiedades.servicio import bloquear_intencion_propiedad\n"
            "    bloquear_intencion_propiedad(sesion, i)\n\n\n"
            "def _snapshot(sesion: SesionMotor, fid: uuid.UUID) -> str:\n",
            (T252 + "test_o11_22_cinco_llamadas_a_la_funcion_unica_del_0p",), "financiacion_edicion.py"),
    # ---------------- test_283 · escritor acotado de W-E11 (AJ-D22-05)
    Mutante("M-D22-283a", "I: escritor adicional de entidades.nombre", FE,
            "def _snapshot(sesion: SesionMotor, fid: uuid.UUID) -> str:\n",
            "def _renombrar(sesion, fid, nombre):\n"
            "    sesion.ejecutar(\"UPDATE gapto.entidades SET nombre = %s, row_version = row_version + 1 WHERE id = %s\", (nombre, fid))\n\n\n"
            "def _snapshot(sesion: SesionMotor, fid: uuid.UUID) -> str:\n",
            (T283 + "test_o_a3_r15_inv_estatico_escritores_cerrados",), "_renombrar"),
    Mutante("M-D22-283b", "II: escritura sin el lock de la entidad", FE,
            "\"WHERE e.id = %s AND e.tipo_entidad = 'FINANCIACION' FOR NO KEY UPDATE OF e\", (fid,))",
            "\"WHERE e.id = %s AND e.tipo_entidad = 'FINANCIACION'\", (fid,))",
            (T283 + "test_o_d22_w_e11_escritor_acotado",), "FINANCIACION"),
    Mutante("M-D22-283c", "II: escritura sobre una entidad distinta del ancla (la propiedad garantizada)", FE,
            "\"WHERE id = %s\", (nombre_final, financiacion_id))",
            "\"WHERE id = %s\", (nombre_final, sesion.uno(\"SELECT entidad_destino_id FROM gapto.entidad_relaciones \"\n"
            "                    \"WHERE entidad_origen_id = %s AND tipo_relacion = 'GARANTIZADA_POR'\", (financiacion_id,))[0]))",
            (T382 + "test_d22_283_w_e11_el_nombre_cambia_solo_en_la_financiacion",), "Solo esta"),
    Mutante("M-D22-283d", "II: columnas de mas en la escritura del nombre", FE,
            "row_version = row_version + 1, updated_at = now() \"",
            "row_version = row_version + 1, updated_at = now(), tipo_entidad = tipo_entidad \"",
            (T283 + "test_o_d22_w_e11_escritor_acotado",), "tipo_entidad = tipo_entidad"),
    # ---------------- test_314 · propagacion de foto
    Mutante("M-D22-314a", "la lectura PAT deja de pedir la foto REPEATABLE READ", RUTAS,
            'nombre=f"F06-06 {nombre}", solo_lectura=True, foto=True)', 'nombre=f"F06-06 {nombre}", solo_lectura=True)',
            (T314,), "F06-06"),
)

NO_EJECUTABLES = {
    "M-D22-212-COMENTARIO": ("CONTROL_EQUIVALENTE",
                             "Un `SET ROLE` o `SECURITY DEFINER` en un comentario o docstring no es una operacion "
                             "ejecutable: el oraculo AST lo ignora por construccion (no es un mutante; no cuenta)."),
    "M-D22-283-COMPARTIDA": ("NO_REPRESENTABLE",
                             "Editar una entidad compartida por dos financiaciones: PK financiaciones.entidad_id y "
                             "subtipo unico lo impiden (test_382::test_d22_283_entidad_compartida_…)."),
}


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def escribir_durable(ruta: pathlib.Path, datos: bytes) -> None:
    ruta.parent.mkdir(parents=True, exist_ok=True)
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


TEXTOS: dict[str, str] = {}


def pytest_lote(nodos: list[str], xml: pathlib.Path, tmp: pathlib.Path) -> tuple[int, dict[str, str]]:
    estados: dict[str, str] = {}
    TEXTOS.clear()
    cmd = [sys.executable, "-m", "pytest", *nodos, "-q", "-p", "no:cacheprovider", f"--junitxml={xml}",
           f"--basetemp={tmp / 'bt_api'}", "--rootdir=tests/api"]
    env = dict(os.environ, TMP=str(tmp), TEMP=str(tmp))
    env.pop("PGPASSWORD", None)
    r = subprocess.run(cmd, cwd=RAIZ, env=env, timeout=TIMEOUT_PYTEST, capture_output=True, text=True)
    xml.with_suffix(".log").write_text(r.stdout[-20000:] + "\n" + r.stderr[-5000:], encoding="utf-8")
    if xml.exists():
        for tc in ET.parse(xml).getroot().iter("testcase"):
            nombre = tc.get("name")
            estado = "ok"
            for hijo in tc:
                if hijo.tag in ("failure", "error"):
                    estado = "falla"
                    TEXTOS[nombre] = (hijo.get("message") or "") + "\n" + (hijo.text or "")
                elif hijo.tag == "skipped":
                    estado = "saltado"
            estados[nombre] = estado
    return r.returncode, estados


def nombre_junit(nodo: str) -> str:
    return nodo.split("::")[-1]


def _casa(k: str, declarado: str) -> bool:
    return k == declarado or ("[" not in declarado and k.startswith(declarado + "["))


def estado_de(est: dict[str, str], declarado: str) -> str | None:
    casos = [v for k, v in est.items() if _casa(k, declarado)]
    if not casos:
        return None
    if "falla" in casos:
        return "falla"
    return "ok" if all(c == "ok" for c in casos) else "saltado"


def con_causa(declarados: list[str], est: dict[str, str], causa: str) -> bool:
    return any(v == "falla" and _casa(k, d) and causa in TEXTOS.get(k, "")
               for d in declarados for k, v in est.items())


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
    aprobados = {rel: sha((RAIZ / rel).read_bytes()) for rel in sorted({m.fichero for m in catalogo})}
    veredictos = salida / "veredictos.jsonl"
    anexar(veredictos, {"evento": "inicio", "ts": time.strftime("%Y-%m-%d %H:%M:%S %z"), "aprobados": aprobados,
                        "mutantes": [m.ident for m in catalogo]})
    for ident, (clase, motivo) in NO_EJECUTABLES.items():
        if not args.solo or ident in args.solo:
            anexar(veredictos, {"mutante": ident, "veredicto": clase, "motivo": motivo, "cuenta_como_muerto": False})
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
        t0 = time.time()
        ruta = RAIZ / m.fichero
        original = ruta.read_bytes()
        if sha(original) != aprobados[m.fichero]:
            print(f"NO-PASS: {m.fichero} cambio durante la tirada")
            return 1
        escribir_durable(JOURNAL, json.dumps({"mutante": m.ident, "ficheros": {m.fichero: {
            "sha256": sha(original), "bytes": base64.b64encode(original).decode()}}}).encode())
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
        if con_causa(declarados, est, m.causa):
            v = "MUERTO"
        elif any(estado_de(est, d) == "falla" for d in declarados):
            v = "MUERTO_SIN_CAUSA"
        elif rc != 0:
            v = "MUERTO_POR_OTRO"
        else:
            v = "VIVO"
        resultado.append(v)
        anexar(veredictos, {"mutante": m.ident, "invariante": m.invariante, "fichero": m.fichero, "veredicto": v,
                            "causa": m.causa, "rc": rc, "oraculos": {d: estado_de(est, d) for d in declarados},
                            "fallos": {k: t[:600] for k, t in TEXTOS.items()}, "segundos": round(time.time() - t0, 1)})
        print(f"{m.ident}: {v}", flush=True)
    paso = all(v == "MUERTO" for v in resultado)
    anexar(veredictos, {"evento": "fin", "ts": time.strftime("%Y-%m-%d %H:%M:%S %z"),
                        "resumen": f"{resultado.count('MUERTO')}/{len(resultado)} MUERTOS", "pass": paso})
    print(("PASS" if paso else "NO-PASS") + f": {resultado.count('MUERTO')}/{len(resultado)} MUERTOS")
    return 0 if paso else 1


if __name__ == "__main__":
    sys.exit(main())
