#!/usr/bin/env python3
# ============================================================
# GAPTO MOBILE 2027
# Fichero: f06_ko_swipe.py
# Ruta: scripts/mutantes/f06_ko_swipe.py
# Descripcion: Arnes VERSIONADO de mutantes de F06-17 KO-SWIPE (enmienda C1 «solo ACTIVAS» v0.9 §5; M-KS-01..24; 26
#   transformaciones con las variantes 14a/14b y 15a/15b). Cada mutante es una sustitucion de texto EXACTO (una sola
#   aparicion por fragmento, o INVALIDO); uno COMPUESTO anade sustituciones en el mismo fichero (`extra`). Dos motores:
#   pytest (tests/api: test_460, test_461) y Jest (mobile/__tests__/ko_swipe_*). Veredictos: MUERTO (falla un oraculo
#   declarado CON su causa), MUERTO_SIN_CAUSA, MUERTO_POR_OTRO, VIVO, INVALIDO. M-KS-21 (perdida del aislamiento) NO es
#   ejecutable aqui: es el gate de las suites de las demas rutas de COLA-AR (§3.5, condicion 10, tiempo 3).
#   Antes de mutar escribe un journal durable con los bytes originales (base64 + SHA-256); al terminar restaura y
#   verifica el SHA. Si encuentra un journal de una tirada interrumpida, restaura, verifica y ABORTA.
#   Regla de computo: M-KS-14 y M-KS-15 solo cuentan como MUERTO con sus dos variantes.
#   Uso (desde la raiz del repo/worktree, DSN en loopback para los mutantes de pytest):
#     python scripts/mutantes/f06_ko_swipe.py --salida C:/DEV/evidencia_ko_swipe/mut/<nombre>_<yyyyMMdd-HHmmss>
#   Si se modifica una linea protegida por un mutante, hay que actualizar su texto aqui.
# Version: 0.1.0 (F06-17 KO-SWIPE, decision 17i)
# Version: 0.1.1 (INTEG 1217i [F06-16]): texto de M-KS-03 (extra) alineado con el codigo: `FILTER (WHERE a.est = 'ACTIVA') END AS n_act`.
# Version: 0.1.2 (F06 1217t B4 [F06-27], MUT-B4): Jest se lanza con node (node_modules/jest/bin/jest.js), no con npx.cmd: en Windows
#   cmd.exe tomaba el «|» del patron -t (varios oraculos) como tuberia y los mutantes de 2 o mas prefijos morian sin ejecutar Jest
#   (MUERTO_POR_OTRO espurio en M-KS-12, 13, 14a y 18). Motor identico al de mutantes_t5_op8_hmap01.py 0.1.1.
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
TIMEOUT = 2400
JOURNAL = pathlib.Path("C:/DEV/evidencia_ko_swipe/mut/_journal_ko_swipe.json")
BOTON = "backend/app/hipotecas/boton_cuota.py"
SWIPE = "backend/app/hipotecas/swipe_cuota.py"
MULT = "backend/app/hipotecas/multiplicidad.py"
COLA = "mobile/src/state/colaAccionRapida.ts"
DET = "mobile/src/domain/cuota_detalle.ts"
A460 = "tests/api/test_460_ko_swipe_solo_activas.py::"
A461 = "tests/api/test_461_ko_swipe_multiplicidad_pura.py::"
J_R1 = "ko_swipe_cola_r1.test.ts"
J_ID = "ko_swipe_g_id_pago.test.ts"

#: Ultima linea de `multiplicidad.conforme` y su guarda de NULL (textos exactos).
CONF_ULT = "    return n_activas == 1 and str(unica_activa) == str(financiacion_id)\n"
CONF_NULL = "    if n_activas is None or unica_activa is None or financiacion_id is None:\n"
PERSISTE_ENVIADA = "      if (!(await this.persistir())) {\n        if (i.ruta === 'PAGO_CUOTA') return this.fallaEnviada(i);"
LEE_LISTA = "      return await this.ejecutor.releerLista(origen);"


@dataclass(frozen=True)
class Mutante:
    ident: str
    invariante: str
    fichero: str
    viejo: str
    nuevo: str
    motor: str                      # "pytest" | "jest"
    oraculos: tuple[str, ...]       # pytest: nodeids; jest: prefijos de titulo (R1-05b, "10 ·"...)
    causa: str
    jest: str = ""                  # fichero de Jest (solo motor jest)
    extra: tuple[tuple[str, str], ...] = ()


def py(ident, inv, fichero, viejo, nuevo, oraculos, causa, extra=()):
    return Mutante(ident, inv, fichero, viejo, nuevo, "pytest", tuple(oraculos), causa, "", tuple(extra))


def js(ident, inv, viejo, nuevo, fichero_jest, oraculos, causa, extra=(), fichero=COLA):
    return Mutante(ident, inv, fichero, viejo, nuevo, "jest", tuple(oraculos), causa, fichero_jest, tuple(extra))


CATALOGO: tuple[Mutante, ...] = (
    py("M-KS-01", "quita la guarda del gesto", SWIPE,
       "        and multiplicidad.conforme(n_act, una, fid)   # KO-SWIPE: «solo ACTIVAS» (S-02, S-03, S-04, S-06)\n", "",
       [A460 + "test_s03_dos_activas_ni_detalle_ni_gesto_caso_2"], "KS-S03-GESTO"),
    py("M-KS-02", "quita la guarda del detalle", BOTON,
       "    elif (mult := multiplicidad.clasificar(n_activas, unica_activa, fid, n_cerradas, n_hips, estado_fin)) not in (\n"
       "            None, multiplicidad.ABSTENCION):\n"
       "        accion = no(MOTIVO_SIN_IDENTIDAD, mult)   # VARIAS_HIPOTECAS o IDENTIDAD_NO_ACREDITADA (§1.4 paso 3)\n", "",
       [A460 + "test_s03_dos_activas_ni_detalle_ni_gesto_caso_2"], "KS-S03-DETALLE"),
    py("M-KS-03", "cuenta tambien las CERRADAS (detalle y gesto)", MULT,
       "(SELECT count(*) FROM acts WHERE est = 'ACTIVA'), (SELECT min(hid::text)",
       "(SELECT count(*) FROM acts), (SELECT min(hid::text)",
       [A460 + "test_s02_la_activa_de_la_cuota_mas_una_cerrada_supera_solo_la_multiplicidad_caso_1"], "KS-S02-DETALLE",
       extra=(("count(*) FILTER (WHERE a.est = 'ACTIVA') END AS n_act", "count(*) END AS n_act"),)),
    py("M-KS-04", ">= 1 en lugar de == 1", MULT, CONF_ULT,
       "    return n_activas >= 1 and str(unica_activa) == str(financiacion_id)\n",
       [A461 + "test_conforme_solo_con_una_activa_y_es_la_de_la_cuota"], "KS-MAS-DE-UNA"),
    py("M-KS-05", "acepta 0", MULT, CONF_NULL, "    if n_activas is None or financiacion_id is None:\n",
       [A461 + "test_conforme_fail_closed_con_cero_nulo_o_desconocido"], "KS-FAIL-CLOSED",
       extra=((CONF_ULT, "    return n_activas in (0, 1) and (n_activas == 0 or str(unica_activa) == str(financiacion_id))\n"),)),
    py("M-KS-06", "NULL como 1", MULT, CONF_NULL, "    if unica_activa is None or financiacion_id is None:\n",
       [A461 + "test_conforme_fail_closed_con_cero_nulo_o_desconocido"], "KS-FAIL-CLOSED",
       extra=((CONF_ULT, "    return (n_activas or 1) == 1 and str(unica_activa) == str(financiacion_id)\n"),)),
    py("M-KS-07", "sin la comparacion de identidad del predicado", MULT, CONF_ULT, "    return n_activas == 1\n",
       [A461 + "test_conforme_solo_con_una_activa_y_es_la_de_la_cuota", A460 + "test_s04_oraculo_18_la_cuota_de_la_cerrada_y_otra_activa_identidad_no_acreditada_caso_3"],
       "KS-SIN-IDENTIDAD"),
    js("M-KS-08", "LIMIT 1 sin comparar la identidad en el cliente (G-ID-PAGO)",
       "  if (!identidadPagoAcreditada(h?.financiacion_id, ref.financiacion_id)) {\n"
       "    return { tipo: 'NO', alternativa, motivo: 'IDENTIDAD_NO_ACREDITADA' };\n  }\n  if (!h) return no;\n",
       "  if (!h) return no;\n", J_ID, ["10 ·"], "IDENTIDAD_NO_ACREDITADA", fichero=DET),
    js("M-KS-09", "R1 sin relectura",
       "    void this.lrKsEncolar(n, gesto);\n    return true;",
       "    this.gestosKs.delete(n.clave);\n    this.encolar(n);\n    return true;", J_R1, ["R1-02"], "toBeUndefined"),
    js("M-KS-10", "usa la respuesta LR-KS obsoleta (la primera que llega)",
       "    const vigente = () => this.gestosKs.get(n.clave) === gesto && this.primerPlano",
       "    const vigente = () => this.primerPlano", J_R1, ["R1-05b"], "Expected: 0"),
    js("M-KS-11", "acepta una LR-KS de otra financiacion",
       "  if (!q || !financiacionId || q.financiacion_id !== financiacionId) return 'NEGATIVA';",
       "  if (!q) return 'NEGATIVA';", J_R1, ["R1-04"], "toBeUndefined"),
    js("M-KS-12", "bloquea el replay de una posiblemente enviada si la LR-KS actual es negativa",
       "      // Reenvío con la MISMA identidad: idempotente en F1–F4; en «No hubo», su 409 lleva a la lectura.\n      i.envios += 1;",
       "      if (i.ruta === 'PAGO_CUOTA' && i.origenLista) {\n"
       "        const v = evaluarLrKs(await this.releerKs(i.origenLista), i.clave, i.recursoId?.split('/')[0] ?? '');\n"
       "        if (v !== 'POSITIVA') return;\n      }\n      i.envios += 1;", J_R1, ["R1-07", "R1-13a"], "Expected"),
    js("M-KS-13", "reutiliza la elegibilidad guardada (no repite LR-KS-T)",
       "      if (i.ruta === 'PAGO_CUOTA' && i.envios === 0) {\n        const t = await this.lrKsTransmitir",
       "      if (false) {\n        const t = await this.lrKsTransmitir", J_R1, ["R1-06", "R1-10", "R1-11", "R1-19"], "Expected"),
    js("M-KS-14a", "persiste ENVIADA DESPUES del POST",
       PERSISTE_ENVIADA,
       "      if (!(await Promise.resolve(true))) {\n        if (i.ruta === 'PAGO_CUOTA') return this.fallaEnviada(i);",
       J_R1, ["R1-13a", "R1-13b"], "RESULTADO_DESCONOCIDO",
       extra=(("      const r = await this.enviarSeguro(i);\n      await this.resolver(i, r);",
               "      const r = await this.enviarSeguro(i);\n      await this.persistir();\n      await this.resolver(i, r);"),)),
    js("M-KS-14b", "persiste ENVIADA SIN ESPERAR",
       PERSISTE_ENVIADA,
       "      void this.persistir();\n      if (false) {\n        if (i.ruta === 'PAGO_CUOTA') return this.fallaEnviada(i);",
       J_R1, ["R1-13d"], "Expected: 0"),
    js("M-KS-15a", "la LR-KS lee otra lista distinta de la de origen", LEE_LISTA,
       "      return await this.ejecutor.releerLista(origen === 'INICIO' ? 'PENDIENTES' : 'INICIO');", J_R1, ["R1-16"], "toBeUndefined"),
    js("M-KS-15b", "la LR-KS reutiliza una respuesta anterior", LEE_LISTA,
       "      { const c = ((this as any).__ultima ??= new Map<string, LecturaLista>()); if (c.has(origen)) return c.get(origen)!;"
       " const l = await this.ejecutor.releerLista(origen); c.set(origen, l); return l; }", J_R1, ["R1-18 · cada"], "NO_ENVIADA"),
    py("M-KS-16", "evalua el estado de la financiacion antes que la multiplicidad", BOTON,
       "    elif (mult := multiplicidad.clasificar(",
       "    elif estado_fin != \"ACTIVA\" or not apertura:\n        accion = no(MOTIVO_NO_ADMITE, CODIGO_NO_ADMITE)\n    elif (mult := multiplicidad.clasificar(",
       [A460 + "test_s04_oraculo_18_la_cuota_de_la_cerrada_y_otra_activa_identidad_no_acreditada_caso_3"], "KS-S04-ORDEN"),
    js("M-KS-17", "LR-KS-T negativa deja NO_ENVIADA en vez de RECHAZADA",
       "      await this.rechazoLocal(i, MOTIVO_LOCAL_NO_DISPONIBLE);\n      return 'TERMINADA';",
       "      this.noEnviada(i);\n      return 'TERMINADA';", J_R1, ["R1-19"], "RECHAZADA"),
    js("M-KS-18", "trata un resultado indeterminado como fallo acreditado",
       "    if (await this.relecturaAcreditaFallo(i)) {", "    if (true) {", J_R1, ["R1-12b", "R1-12c", "R1-12e"], "NO_ENVIADA"),
    js("M-KS-19", "ofrece «Enviar» antes de confirmar la reclasificacion",
       "    i.pregunta = false; // «Enviar» no se ofrece hasta confirmar la reclasificación (R1-15; M-KS-19)",
       "    i.pregunta = true;", J_R1, ["R1-15 · con la escritura"], "Expected: false"),
    py("M-KS-20", "quita la salvaguarda de P-ENM-06 a)", MULT,
       "    if n_hips is not None and n_cerradas is not None and n_hips >= 1 and n_cerradas == n_hips \\\n"
       "            and estado_cuota == \"CERRADA\":\n", "    if True:\n",
       [A461 + "test_clasificar_tabla_q55_4"], "KS-SALVAGUARDA"),
    js("M-KS-22", "no espera ni ordena las escrituras anteriores antes del POST",
       "      // KO-SWIPE (R1-12d): en `PAGO_CUOTA` ninguna escritura anterior pendiente puede aplicarse después de las de la frontera.\n"
       "      if (i.ruta === 'PAGO_CUOTA') await this.esperarEscrituras();\n", "",
       J_R1, ["R1-12d"], "Expected: 0",
       extra=(("      if (i.ruta === 'PAGO_CUOTA') {\n        await this.esperarEscrituras();\n        if (this.lista.get(clave) !== i) return;",
               "      if (i.ruta === 'PAGO_CUOTA') {\n        if (this.lista.get(clave) !== i) return;"),)),
    js("M-KS-23", "fallo tecnico de la LR-KS-T -> RECHAZADA",
       "    this.noEnviada(i); // fallo técnico: ni POST ni rechazo; reintentable con otra LR-KS-T (R1-21)\n    return 'TERMINADA';",
       "    await this.rechazoLocal(i, MOTIVO_LOCAL_NO_DISPONIBLE);\n    return 'TERMINADA';", J_R1, ["R1-21 · LR-KS-T"], "NO_ENVIADA"),
    js("M-KS-24", "origen por defecto en la LR-KS",
       "      if (sinOrigen) {\n        g.estado = 'RECHAZADA';", "      if (false) {\n        g.estado = 'RECHAZADA';", J_R1,
       ["R1-22 · PAGO_CUOTA NUEVA"], "RECHAZADA",
       extra=(("    if (i.origenLista !== 'INICIO' && i.origenLista !== 'PENDIENTES') {\n      await this.rechazoLocal(i, MOTIVO_LOCAL_ORIGEN);",
               "    if (false) {\n      await this.rechazoLocal(i, MOTIVO_LOCAL_ORIGEN);"),
              ("    const lec = await this.releerKs(i.origenLista);", "    const lec = await this.releerKs(i.origenLista ?? 'INICIO');"))),
)

NO_EJECUTABLES = {"M-KS-21": ("NO_EJECUTABLE_AQUI", "gate de aislamiento (§3.5, condicion 10, tiempo 3): suites de las demas rutas de COLA-AR sin cambios sobre el HEAD modificado")}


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


def correr_pytest(nodos: list[str], xml: pathlib.Path, tmp: pathlib.Path) -> tuple[int, dict[str, str]]:
    estados: dict[str, str] = {}
    TEXTOS.clear()
    cmd = [sys.executable, "-m", "pytest", *nodos, "-q", "-p", "no:cacheprovider", f"--junitxml={xml}",
           f"--basetemp={tmp / 'bt_api'}", "--rootdir=tests/api"]
    env = dict(os.environ, TMP=str(tmp), TEMP=str(tmp))
    env.pop("PGPASSWORD", None)
    r = subprocess.run(cmd, cwd=RAIZ, env=env, timeout=TIMEOUT, capture_output=True, text=True)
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


def correr_jest(archivo: str, prefijos: list[str], salida: pathlib.Path) -> tuple[int, dict[str, str]]:
    """Ejecuta SOLO los tests cuyo titulo empieza por alguno de los prefijos (regex escapado); {titulo: ok|falla}."""
    import re
    estados: dict[str, str] = {}
    TEXTOS.clear()
    patron = "^(" + "|".join(re.escape(p) for p in prefijos) + ")"
    cmd = ["node", "node_modules/jest/bin/jest.js", f"__tests__/{archivo}", "-t", patron, "--json", f"--outputFile={salida}",
           "--runInBand"]
    r = subprocess.run(cmd, cwd=RAIZ / "mobile", timeout=TIMEOUT, capture_output=True, text=True)
    salida.with_suffix(".log").write_text(r.stdout[-20000:] + "\n" + r.stderr[-20000:], encoding="utf-8")
    if salida.exists():
        for tr in json.loads(salida.read_text(encoding="utf-8")).get("testResults", []):
            for a in tr.get("assertionResults", []):
                t = a["title"] if not a.get("ancestorTitles") else a["title"]
                if a["status"] == "failed":
                    estados[t] = "falla"
                    TEXTOS[t] = "\n".join(a.get("failureMessages") or [])
                elif a["status"] == "passed":
                    estados[t] = "ok"
                else:
                    estados[t] = "saltado"
    return r.returncode, estados


def ejecutar(m: Mutante, salida: pathlib.Path, tmp: pathlib.Path, etiqueta: str) -> tuple[int, dict[str, str]]:
    if m.motor == "pytest":
        return correr_pytest(list(m.oraculos), salida / f"{etiqueta}.xml", tmp)
    return correr_jest(m.jest, list(m.oraculos), salida / f"{etiqueta}.json")


def _casa(k: str, d: str, motor: str) -> bool:
    if motor == "jest":
        return k.startswith(d)
    d = d.split("::")[-1]
    return k == d or ("[" not in d and k.startswith(d + "["))


def estado_de(est: dict[str, str], declarado: str, motor: str) -> str | None:
    casos = [v for k, v in est.items() if _casa(k, declarado, motor)]
    if not casos:
        return None
    if "falla" in casos:
        return "falla"
    return "ok" if all(c == "ok" for c in casos) else "saltado"


def con_causa(m: Mutante, est: dict[str, str]) -> bool:
    return any(v == "falla" and _casa(k, d, m.motor) and m.causa in TEXTOS.get(k, "")
               for d in m.oraculos for k, v in est.items())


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
    catalogo = [m for m in CATALOGO if not args.solo or m.ident in args.solo]
    if any(m.motor == "pytest" for m in catalogo):
        dsn = os.environ.get("GAPTO_TEST_DATABASE_URL", "")
        if not dsn.startswith("postgresql://") or urlsplit(dsn).hostname not in HOSTS_LAB:
            print("NO-PASS: GAPTO_TEST_DATABASE_URL debe ser postgresql:// en loopback (base DESECHABLE)")
            return 2
    tmp = salida / "tmp"
    tmp.mkdir(exist_ok=True)
    aprobados = {rel: sha((RAIZ / rel).read_bytes()) for rel in sorted({m.fichero for m in catalogo})}
    veredictos = salida / "veredictos.jsonl"
    anexar(veredictos, {"evento": "inicio", "ts": time.strftime("%Y-%m-%d %H:%M:%S %z"), "aprobados": aprobados,
                        "mutantes": [m.ident for m in catalogo]})
    for ident, (clase, motivo) in NO_EJECUTABLES.items():
        if not args.solo or ident in args.solo:
            anexar(veredictos, {"mutante": ident, "veredicto": clase, "motivo": motivo, "cuenta_como_muerto": False})
    for m in catalogo:
        texto = (RAIZ / m.fichero).read_bytes().decode("utf-8")
        for viejo, _ in ((m.viejo, m.nuevo), *m.extra):
            c = texto.count(viejo)
            if c != 1:
                anexar(veredictos, {"mutante": m.ident, "veredicto": "INVALIDO", "apariciones": c})
                print(f"NO-PASS: {m.ident} INVALIDO ({c} apariciones)")
                return 1
    # CONTROL sin mutacion: cada motor/archivo con todos sus oraculos
    grupos: dict[tuple[str, str], list[Mutante]] = {}
    for m in catalogo:
        grupos.setdefault((m.motor, m.jest), []).append(m)
    for (motor, archivo), ms in grupos.items():
        oraculos = sorted({o for m in ms for o in m.oraculos})
        modelo = Mutante("control", "", ms[0].fichero, "", "", motor, tuple(oraculos), "", archivo)
        rc, est = ejecutar(modelo, salida, tmp, f"control_{motor}_{archivo or 'api'}")
        malos = [o for o in oraculos if estado_de(est, o, motor) != "ok"]
        anexar(veredictos, {"evento": "control", "motor": motor, "archivo": archivo, "rc": rc, "malos": malos})
        if rc != 0 or malos:
            print(f"NO-PASS: control sin mutacion no verde ({motor} {archivo}): {malos}")
            return 1
    resultado: dict[str, str] = {}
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
            mutado = original.decode("utf-8")
            for viejo, nuevo in ((m.viejo, m.nuevo), *m.extra):
                mutado = mutado.replace(viejo, nuevo, 1)
            ruta.write_bytes(mutado.encode("utf-8"))
            rc, est = ejecutar(m, salida, tmp, m.ident)
        finally:
            ruta.write_bytes(original)
            if sha(ruta.read_bytes()) != aprobados[m.fichero]:
                print(f"NO-PASS: restauracion no verificada de {m.fichero}")
                return 1
            JOURNAL.unlink()
        if con_causa(m, est):
            v = "MUERTO"
        elif any(estado_de(est, d, m.motor) == "falla" for d in m.oraculos):
            v = "MUERTO_SIN_CAUSA"
        elif rc != 0:
            v = "MUERTO_POR_OTRO"
        else:
            v = "VIVO"
        resultado[m.ident] = v
        anexar(veredictos, {"mutante": m.ident, "invariante": m.invariante, "fichero": m.fichero, "veredicto": v,
                            "causa": m.causa, "rc": rc, "oraculos": {d: estado_de(est, d, m.motor) for d in m.oraculos},
                            "fallos": {k: t[:600] for k, t in TEXTOS.items()}, "segundos": round(time.time() - t0, 1)})
        print(f"{m.ident}: {v}", flush=True)
    # M-KS-14 y M-KS-15 cuentan como MUERTO solo con sus dos variantes
    for base in ("M-KS-14", "M-KS-15"):
        vs = [resultado.get(base + s) for s in ("a", "b")]
        if all(vs):
            anexar(veredictos, {"mutante": base, "variantes": vs, "veredicto": "MUERTO" if vs == ["MUERTO"] * 2 else "NO_MUERTO"})
    paso = all(v == "MUERTO" for v in resultado.values())
    anexar(veredictos, {"evento": "fin", "ts": time.strftime("%Y-%m-%d %H:%M:%S %z"),
                        "resumen": f"{list(resultado.values()).count('MUERTO')}/{len(resultado)} MUERTOS "
                                   f"(M-KS-21 no ejecutable aqui: gate)", "pass": paso})
    print(("PASS" if paso else "NO-PASS") + f": {list(resultado.values()).count('MUERTO')}/{len(resultado)} MUERTOS")
    return 0 if paso else 1


if __name__ == "__main__":
    sys.exit(main())
