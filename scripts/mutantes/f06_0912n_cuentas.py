#!/usr/bin/env python3
# ============================================================
# GAPTO MOBILE 2027
# Fichero: f06_0912n_cuentas.py
# Ruta: scripts/mutantes/f06_0912n_cuentas.py
# Descripcion: Arnes VERSIONADO de mutantes de F06 0912N · UX-4 Cuentas (CONTRATO_F06-UX4_CUENTAS_v0.8 §6: «un
#   mutante por guarda»). Motor de f06_0912l_a4.py ampliado a VARIAS ediciones por mutante (mismo o distinto
#   fichero), cada una de texto exacto con una sola aparicion. Journal con los bytes originales de TODOS los ficheros
#   del mutante antes de mutar; restauracion verificada por SHA-256; journal pendiente -> restaura y aborta.
#   Veredicto MUERTO solo si falla un oraculo DECLARADO (nombre de test, sin parametros = todas sus variantes).
#   - M-CUE-*: guardas de O1/O3 (oraculos en test_376, con base de datos).
#   - M-G15-*: los 4 mutantes diferenciados de G-CUE-15 (oraculos en test_377, estaticos).
# Requisitos: GAPTO_TEST_DATABASE_URL (postgresql://, loopback) a una base DESECHABLE con la cadena hasta 0356;
#   tests/api nunca en paralelo con otra tests/api en el mismo cluster.
# Uso: python scripts/mutantes/f06_0912n_cuentas.py --salida C:/DEV/evidencia_0912N/mutantes_<yyyyMMdd-HHmmss>
# Version: 0.1.0 (F06 0912N, rama ta-cuentas-o1o3)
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
JOURNAL = pathlib.Path("C:/DEV/evidencia_0912N/_journal_mutantes_n.json")

AL = "backend/app/cuentas/alta.py"
ED = "backend/app/cuentas/edicion.py"
CM = "backend/app/cuentas/comun.py"
RU = "backend/app/cuentas/rutas.py"
T = "tests/api/test_376_f06_ux4_cuentas_o1_o3.py::"
G = "tests/api/test_377_f06_ux4_g_cue_15_no_borrar.py::"


@dataclass(frozen=True)
class Mutante:
    ident: str
    invariante: str
    cambios: tuple[tuple[str, str, str], ...]          # (fichero, viejo, nuevo)
    oraculos: tuple[str, ...]


def M(ident, invariante, fichero, viejo, nuevo, *oraculos):
    return Mutante(ident, invariante, ((fichero, viejo, nuevo),), tuple(oraculos))


CATALOGO: tuple[Mutante, ...] = (
    # ---------------------------------------------------------------- G-CUE-01 / §1
    Mutante("M-CUE-05", "acepta del cliente los campos de la tabla de tipos", (
        (AL, "    extra = set(cuerpo) - CAMPOS\n", "    extra = set(cuerpo) - CAMPOS - CAMPOS_TABLA\n"),
        (AL, "    if isinstance(cuerpo, dict) and set(cuerpo) & CAMPOS_TABLA:\n", "    if False:\n")),
        (T + "test_t_cue_05_campo_de_la_tabla_del_cliente_campo_no_admitido",)),
    M("M-CUE-05B", "tabla de tipos alterada (CREDITO computa patrimonio)", CM,
      '"CREDITO": Tipo("PASIVO", False, False, True, "OBLIGATORIO")',
      '"CREDITO": Tipo("PASIVO", False, True, True, "OBLIGATORIO")',
      T + "test_t_cue_05b_atributos_de_los_cuatro_tipos"),
    M("M-CUE-TIPO", "tipo fuera de la tabla sin rechazo tipado", AL,
      "    if tipo not in cm.TABLA_TIPOS:\n", "    if tipo is None:\n", T + "test_tipo_no_valido"),
    M("M-CUE-NOMBRE", "nombre sin limite de longitud de la columna", CM,
      "    if not limpio or len(limpio) > NOMBRE_MAX:\n", "    if not limpio:\n", T + "test_nombre_no_valido"),
    # ---------------------------------------------------------------- G-CUE-02
    M("M-CUE-01", "saldo desconocido presentado como 0", CM,
      '"saldo_apertura": None if saldo is None else canon_importe(saldo),',
      '"saldo_apertura": "0.0000" if saldo is None else canon_importe(saldo),',
      T + "test_t_cue_01_sin_apertura_saldo_desconocido_nunca_cero"),
    M("M-CUE-02", "sin la guarda de saldo y fecha juntos", AL,
      "    if hay_saldo != hay_fecha:\n", "    if False:\n",
      T + "test_t_cue_02_y_02b_apertura_incompleta_tipada_y_cero_filas"),
    # ---------------------------------------------------------------- G-CUE-03
    M("M-CUE-03", "negativo permitido para todos los tipos", AL,
      "        if saldo < 0 and not cm.TABLA_TIPOS[tipo].negativo:     # G-CUE-03\n", "        if False:\n",
      T + "test_t_cue_03_corriente_negativa_rechazada"),
    # ---------------------------------------------------------------- G-CUE-04
    M("M-CUE-12", "EFECTIVO admite banco", AL,
      '        if "banco_tercero_id" in cuerpo:\n', "        if False:\n", T + "test_t_cue_12_efectivo_no_admite_banco"),
    M("M-CUE-12-OBLIG", "banco opcional fuera de EFECTIVO", AL,
      "        if banco_crudo is None:\n            raise cm.Invalido(cm.BANCO_NO_VALIDO, {\"motivo\": \"OBLIGATORIO\"})\n"
      "        banco = cm.uuid_de(banco_crudo, cm.BANCO_NO_VALIDO)\n",
      "        banco = None if banco_crudo is None else cm.uuid_de(banco_crudo, cm.BANCO_NO_VALIDO)\n",
      T + "test_banco_obligatorio_fuera_de_efectivo"),
    M("M-CUE-12B", "banco sin rol ENTIDAD_FINANCIERA admitido", CM,
      "    return sesion.uno(\"SELECT 1 FROM gapto.tercero_roles r WHERE r.tercero_id = %s AND r.rol_codigo = %s FOR SHARE\",\n"
      "                      (tercero_id, ROL_BANCO)) is not None\n",
      "    return True\n",
      T + "test_t_cue_12b_d_banco_no_elegible[sin_rol]", T + "test_o3_banco_nuevo_no_elegible[sin_rol]"),
    M("M-CUE-12C", "banco inactivo admitido", CM,
      "    if fila is None or not fila[0]:\n        return False\n", "    if fila is None:\n        return False\n",
      T + "test_t_cue_12b_d_banco_no_elegible[inactivo]", T + "test_o3_banco_nuevo_no_elegible[inactivo]"),
    M("M-CUE-12D", "alta sin comprobar el banco (otro owner incluido)", AL,
      "    if p.banco is not None and not cm.banco_elegible(sesion, p.banco):\n", "    if False:\n",
      T + "test_t_cue_12b_d_banco_no_elegible[otro_owner]"),
    # ---------------------------------------------------------------- G-CUE-05
    M("M-CUE-04", "suma distinta de 100 aceptada (sin rechazo tipado)", AL,
      "    if sum(partes.values(), Decimal(0)) != cm.CIEN:\n", "    if False:\n",
      T + "test_t_cue_04_suma_distinta_de_100"),
    M("M-CUE-04B", "lista vacia sin su rechazo", AL,
      "    if not isinstance(crudas, list) or not crudas:\n", "    if not isinstance(crudas, list):\n",
      T + "test_t_cue_04b_g_cada_regla_de_la_composicion[vacia-PARTICIPACIONES_VACIAS]"),
    M("M-CUE-04C", "actor repetido sin su rechazo", AL,
      "        if actor in partes:\n", "        if False:\n",
      T + "test_t_cue_04b_g_cada_regla_de_la_composicion[repetido-ACTOR_REPETIDO]"),
    M("M-CUE-04D", "porcentaje 0 admitido", AL,
      "        if pct <= 0:\n", "        if pct < 0:\n",
      T + "test_t_cue_04b_g_cada_regla_de_la_composicion[cero-PORCENTAJE_NO_VALIDO]"),
    M("M-CUE-04E", "porcentaje negativo admitido", AL,
      "        if pct <= 0:\n", "        if pct == 0:\n",
      T + "test_t_cue_04b_g_cada_regla_de_la_composicion[negativo-PORCENTAJE_NO_VALIDO]"),
    M("M-CUE-04G", "precision sin limite (porcentajes e importes)", CM,
      "    if -d.as_tuple().exponent > escala:\n", "    if False:\n",
      T + "test_t_cue_04b_g_cada_regla_de_la_composicion[precision_pct-PRECISION_NO_VALIDA]",
      T + "test_t_cue_04b_g_cada_regla_de_la_composicion[precision_importe-PRECISION_NO_VALIDA]"),
    M("M-CUE-MONEDA", "otra moneda admitida", AL,
      '    if cuerpo.get("moneda", cm.MONEDA) != cm.MONEDA:\n', "    if False:\n",
      T + "test_t_cue_04b_g_cada_regla_de_la_composicion[moneda-MONEDA_NO_ADMITIDA]"),
    M("M-CUE-09", "sin comprobar el owner del actor", AL,
      "        if fila is None:\n            return cm.Rechazo(cm.ACTOR_NO_VALIDO, {\"actor_id\": str(parte.actor_id)})\n"
      "        actores[parte.actor_id] = fila[0]\n",
      "        actores[parte.actor_id] = None if fila is None else fila[0]\n",
      T + "test_t_cue_09_actor_de_otro_owner"),
    M("M-CUE-11", "titularidad sin participacion propia admitida", AL,
      "    if not any(t is None for t in actores.values()):\n", "    if False:\n",
      T + "test_t_cue_11_todas_las_partes_de_terceros",
      T + "test_t_cue_04b_g_cada_regla_de_la_composicion[sin_self-PARTICIPACION_PROPIA_REQUERIDA]"),
    M("M-CUE-13", "vigente_desde = fecha de hoy siempre", AL,
      "    desde = p.fecha if p.fecha is not None else hoy", "    desde = hoy",
      T + "test_t_cue_13_vigente_desde_apertura_o_alta"),
    M("M-CUE-FUTURA", "fecha de apertura futura admitida", AL,
      "    if p.fecha is not None and p.fecha > hoy:\n", "    if False:\n", T + "test_fecha_futura_regla_l01b"),
    # ---------------------------------------------------------------- G-CUE-06
    M("M-CUE-06", "aplica la propuesta sin confirmar", AL,
      "    for capacidad in p.capacidades:", "    for capacidad in cm.PROPUESTAS[p.tipo]:",
      T + "test_t_cue_06_se_guardan_las_confirmadas_no_la_propuesta"),
    Mutante("M-CUE-06B", "DOMICILIAR/COMPRA_TARJETA permitidas en el alta", (
        (AL, "        if c in serv_cap.NO_EDITABLES:\n", "        if False:\n"),
        (AL, "        if c not in serv_cap.EDITABLES:\n", "        if c not in serv_cap.EDITABLES + serv_cap.NO_EDITABLES:\n")),
        (T + "test_t_cue_06b_capacidad_no_editable",)),
    # ---------------------------------------------------------------- atomicidad e idempotencia
    M("M-CUE-15", "fallo de la ultima insercion tragado (commit parcial)", AL,
      "    auditoria.registrar(sesion, tabla=cm.TABLA, registro_id=cuenta_id, accion=auditoria.ACCION_CREAR,\n"
      "                        datos_antes_json=None, datos_despues_json=json.dumps(foto, ensure_ascii=False), motivo=MOTIVO)\n",
      "    try:\n        auditoria.registrar(sesion, tabla=cm.TABLA, registro_id=cuenta_id, accion=auditoria.ACCION_CREAR,\n"
      "                            datos_antes_json=None, datos_despues_json=json.dumps(foto, ensure_ascii=False),"
      " motivo=MOTIVO)\n    except Exception:\n        pass\n",
      T + "test_t_cue_15_falla_la_ultima_insercion_no_queda_nada"),
    M("M-CUE-07", "replay de O1 contra el estado actual", AL,
      '        return cm.sellada(crear[0])["resultado"]\n', "        return cm.ficha(sesion, cuenta_id)\n",
      T + "test_t_cue_07_replay_tras_o3_devuelve_el_original_y_otro_contenido_409",
      T + "test_t_cue_07d_replay_tras_cambiar_capacidades"),
    M("M-CUE-07-REUT", "O1 con la intencion reutilizada sin 409", AL,
      "    return cm.Rechazo(cm.INTENCION_REUTILIZADA)\n\n\n# ------------------------------------------------------------------ UdT\n",
      "    return None\n\n\n# ------------------------------------------------------------------ UdT\n",
      T + "test_t_cue_07_replay_tras_o3_devuelve_el_original_y_otro_contenido_409"),
    M("M-CUE-07F", "alta sin lock de la identidad", AL,
      "    cm.bloquear_identidad(sesion, cuenta_id)\n", "    pass\n",
      T + "test_concurrencia_dos_altas_con_el_mismo_uuid"),
    # ---------------------------------------------------------------- O3 (G-CUE-07, AJ-UX4V2-04)
    M("M-CUE-08B", "O3 sobre cuenta cerrada", ED,
      "    if not enabled or cierre is not None:\n", "    if False:\n", T + "test_t_cue_08b_cuenta_cerrada"),
    M("M-CUE-08C", "O3 sin comprobar la version", ED,
      "    if version != p.row_version:\n", "    if False:\n", T + "test_t_cue_08c_version_antigua"),
    M("M-CUE-08D", "O3: banco omitido = null", ED,
      "    nuevo_banco = banco_actual if not p.envia_banco else p.banco\n",
      "    nuevo_banco = p.banco if p.envia_banco else None\n", T + "test_o3_renombra_con_un_solo_incremento"),
    M("M-CUE-O3-NOEDIT", "O3 ignora en silencio los campos no editables", ED,
      "    extra = set(cuerpo) - CAMPOS\n",
      '    extra = set(cuerpo) - CAMPOS - {"tipo", "saldo_apertura", "naturaleza", "capacidades", "participaciones",'
      ' "enabled", "fecha_cierre"}\n',
      T + "test_o3_campos_no_editables"),
    M("M-CUE-O3-EFECTIVO", "O3 deja editar el banco de EFECTIVO", ED,
      '        if cm.TABLA_TIPOS.get(tipo) is not None and cm.TABLA_TIPOS[tipo].banco == "NO_ADMITE":\n',
      "        if False:\n", T + "test_o3_efectivo_banco_no_editable_aunque_sea_null"),
    M("M-CUE-O3-NULL", "O3 trata null como banco elegible a comprobar", ED,
      "        if p.banco is None:\n", "        if False:\n", T + "test_o3_null_explicito_no_retira_el_banco"),
    M("M-CUE-O3-ELEGIBLE", "O3 sin comprobar el banco nuevo", ED,
      "        if p.banco != banco_actual and not cm.banco_elegible(sesion, p.banco):\n", "        if False:\n",
      T + "test_o3_banco_nuevo_no_elegible"),
    M("M-CUE-O3-ACTUAL", "O3 exige elegibilidad tambien al banco actual", ED,
      "        if p.banco != banco_actual and not cm.banco_elegible(sesion, p.banco):\n",
      "        if not cm.banco_elegible(sesion, p.banco):\n",
      T + "test_o3_banco_actual_desactivado_se_conserva_y_no_bloquea_el_nombre"),
    M("M-CUE-19", "O3 comprueba la version antes del replay", ED,
      "    previa = _replay(sesion, p, cuenta_id)\n",
      "    if sesion.uno(\"SELECT row_version FROM gapto.cuentas WHERE id = %s\", (cuenta_id,))[0] != p.row_version:\n"
      "        return cm.Rechazo(cm.VERSION_DESFASADA)\n    previa = _replay(sesion, p, cuenta_id)\n",
      T + "test_t_cue_19_replay_de_o3_tras_respuesta_perdida_sin_doble_incremento"),
    M("M-CUE-19B", "O3 sin cambios incrementa la version", ED,
      "    if cambia:\n", "    if True:\n", T + "test_t_cue_19_o3_sin_cambios_ancla_sin_incremento"),
    M("M-CUE-O3-REUT", "O3 con la intencion reutilizada sin 409", ED,
      "    return cm.Rechazo(cm.INTENCION_REUTILIZADA)\n", "    return None\n",
      T + "test_intencion_de_o1_reutilizada_en_o3_409"),
    M("M-CUE-O3-LOCK", "O3 sin FOR NO KEY UPDATE (comparte row_version con capacidades)", ED,
      "WHERE id = %s AND owner_user_id = current_setting('gapto.owner_user_id')::uuid FOR NO KEY UPDATE\",\n",
      "WHERE id = %s AND owner_user_id = current_setting('gapto.owner_user_id')::uuid\",\n",
      T + "test_concurrencia_o3_contra_writer_de_capacidades", T + "test_concurrencia_o3_contra_o3"),
    # ---------------------------------------------------------------- exposicion
    M("M-CUE-EXPONER", "el arranque por entorno expone las rutas", "backend/app/api/app.py",
      "    return create_app(origenes_cors=origenes, registro=regp.desde_entorno(), rentas_04a=rentas)\n",
      "    return create_app(origenes_cors=origenes, registro=regp.desde_entorno(), rentas_04a=rentas,"
      " cuentas_ux4=True)\n",
      T + "test_ninguna_ruta_alternativa_elude_el_interruptor"),
    # ---------------------------------------------------------------- G-CUE-15 (4 mutantes diferenciados)
    M("M-G15-DIRECTO", "DELETE directo de la cuenta desde O3", ED,
      "    if cambia:\n",
      "    if p.nombre == \"\":\n        sesion.ejecutar(\"DELETE FROM gapto.cuentas WHERE id = %s\", (cuenta_id,))\n"
      "    if cambia:\n",
      G + "test_t_cue_17_ningun_delete_directo_en_backend_ni_scripts"),
    Mutante("M-G15-INDIRECTO", "DELETE indirecto: helper generico con la tabla variable, llamado desde O3", (
        (CM, "# ------------------------------------------------------------------ respuesta\n",
         "def limpiar(sesion, tabla, ident):\n    sesion.ejecutar(f\"DELETE FROM gapto.{tabla} WHERE id = %s\", (ident,))\n\n\n"
         "# ------------------------------------------------------------------ respuesta\n"),
        (ED, "    if cambia:\n", "    if p.nombre == \"\":\n        cm.limpiar(sesion, cm.TABLA, cuenta_id)\n    if cambia:\n")),
        (G + "test_delete_dinamico_solo_la_excepcion_nominal",
         G + "test_t_cue_10_o1_o3_no_alcanzan_revertir_ni_ops_15_18")),
    Mutante("M-G15-REVERTIR", "ruta indirecta de O3 a revertir_movimiento", (
        (CM, "# ------------------------------------------------------------------ respuesta\n",
         "def deshacer_ajuste(sesion, movimiento_id):\n"
         "    from app.services.tesoreria_service import TesoreriaService\n"
         "    return TesoreriaService(sesion).revertir_movimiento(movimiento_id)\n\n\n"
         "# ------------------------------------------------------------------ respuesta\n"),
        (ED, "    if cambia:\n", "    if p.nombre == \"\":\n        cm.deshacer_ajuste(sesion, cuenta_id)\n    if cambia:\n")),
        (G + "test_t_cue_10_o1_o3_no_alcanzan_revertir_ni_ops_15_18",)),
    Mutante("M-G15-OPS", "ruta indirecta de O3 a op 15 (cerrar el reparto vigente)", (
        (CM, "# ------------------------------------------------------------------ respuesta\n",
         "def cerrar_reparto(sesion, cuenta_id, hasta):\n"
         "    sesion.ejecutar(\"UPDATE gapto.cuenta_participaciones SET vigente_hasta = %s WHERE cuenta_id = %s\",\n"
         "                    (hasta, cuenta_id))\n\n\n"
         "# ------------------------------------------------------------------ respuesta\n"),
        (ED, "    if cambia:\n", "    if p.nombre == \"\":\n        cm.cerrar_reparto(sesion, cuenta_id, None)\n    if cambia:\n")),
        (G + "test_t_cue_10_o1_o3_no_alcanzan_revertir_ni_ops_15_18",)),
)


# ------------------------------------------------------------------ utilidades durables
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


def pytest_lote(nodos: list[str], xml: pathlib.Path, tmp: pathlib.Path) -> tuple[int, dict[str, str]]:
    estados: dict[str, str] = {}
    x = xml
    cmd = [sys.executable, "-m", "pytest", *nodos, "-q", "-p", "no:cacheprovider", f"--junitxml={x}",
           f"--basetemp={tmp / 'bt'}", "--rootdir=tests/api"]
    env = dict(os.environ, TMP=str(tmp), TEMP=str(tmp), PYTHONIOENCODING="utf-8")
    env.pop("PGPASSWORD", None)
    r = subprocess.run(cmd, cwd=RAIZ, env=env, timeout=TIMEOUT_PYTEST, capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    (x.with_suffix(".log")).write_text(r.stdout[-20000:] + "\n" + r.stderr[-5000:], encoding="utf-8")
    if x.exists():
        for tc in ET.parse(x).getroot().iter("testcase"):
            estado = "ok"
            for hijo in tc:
                if hijo.tag in ("failure", "error"):
                    estado = "falla"
                elif hijo.tag == "skipped":
                    estado = "saltado"
            estados[tc.get("name")] = estado
    return r.returncode, estados


def nombre_junit(nodo: str) -> str:
    return nodo.split("::")[-1]


def estado_de(est: dict[str, str], declarado: str) -> str | None:
    casos = [v for k, v in est.items() if k == declarado or ("[" not in declarado and k.startswith(declarado + "["))]
    if not casos:
        return None
    if "falla" in casos:
        return "falla"
    return "ok" if all(c == "ok" for c in casos) else "saltado"


def aplicar(textos: dict[str, str], m: Mutante) -> dict[str, str]:
    nuevos = dict(textos)
    for fichero, viejo, nuevo in m.cambios:
        assert nuevos[fichero].count(viejo) == 1, (m.ident, fichero)
        nuevos[fichero] = nuevos[fichero].replace(viejo, nuevo, 1)
    return nuevos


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
    ficheros = sorted({f for m in catalogo for f, _, _ in m.cambios})
    originales = {rel: (RAIZ / rel).read_bytes() for rel in ficheros}
    aprobados = {rel: sha(b) for rel, b in originales.items()}
    textos = {rel: b.decode("utf-8") for rel, b in originales.items()}
    veredictos = salida / "veredictos.jsonl"
    anexar(veredictos, {"evento": "inicio", "ts": time.strftime("%Y-%m-%d %H:%M:%S %z"), "aprobados": aprobados,
                        "mutantes": [m.ident for m in catalogo]})
    for m in catalogo:                                    # preflight: cada edicion aparece una vez y se aplica
        try:
            aplicar(textos, m)
        except AssertionError as exc:
            anexar(veredictos, {"mutante": m.ident, "veredicto": "INVALIDO", "detalle": str(exc)})
            print(f"NO-PASS: {m.ident} INVALIDO {exc}")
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
        propios = sorted({f for f, _, _ in m.cambios})
        for rel in propios:
            if sha((RAIZ / rel).read_bytes()) != aprobados[rel]:
                print(f"NO-PASS: {rel} cambio durante la tirada")
                return 1
        escribir_durable(JOURNAL, json.dumps({"mutante": m.ident, "ficheros": {rel: {
            "sha256": aprobados[rel], "bytes": base64.b64encode(originales[rel]).decode()} for rel in propios}}).encode())
        t0 = time.time()
        try:
            mutados = aplicar(textos, m)
            for rel in propios:
                (RAIZ / rel).write_bytes(mutados[rel].encode("utf-8"))
            rc, est = pytest_lote(list(m.oraculos), salida / f"{m.ident}.xml", tmp)
        finally:
            for rel in propios:
                (RAIZ / rel).write_bytes(originales[rel])
                if sha((RAIZ / rel).read_bytes()) != aprobados[rel]:
                    print(f"NO-PASS: restauracion no verificada de {rel}")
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
        anexar(veredictos, {"mutante": m.ident, "invariante": m.invariante, "ficheros": propios, "veredicto": v,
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
