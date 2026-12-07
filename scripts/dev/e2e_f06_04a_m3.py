# ============================================================
# GAPTO MOBILE 2027
# Fichero: e2e_f06_04a_m3.py
# Ruta: scripts/dev/e2e_f06_04a_m3.py
# Descripcion: E2E web de F06-04a M3 · rentas (mandato 0e9c3045…, contrato v0.4 cc3e8185…), con el patron de
#   e2e_f05_06_m5_swipe.py (Playwright, export web FUERA del arbol, capturas 393x852 @3x, manifest JSON con el estado de
#   la BD como oraculo; el gesto se invoca por la ACCION ACCESIBLE de la fila desde su fibra React, porque RN-web no
#   reproduce el arrastre).
#   *** EVIDENCIA WEB/VIEWPORT — NO EVIDENCIA iOS *** (corroboracion de desarrollo, no certificacion).
#   Exige una base de laboratorio LOCAL recien sembrada con `scripts/dev/lab_rentas_m3.py` (JSON de la semilla) y el
#   export web hecho con EXPO_PUBLIC_GAPTO_API_URL=<--api>. Levanta y PARA por si mismo uvicorn (flag de rentas
#   encendido solo en ese proceso, token aleatorio que nunca se imprime: se teclea en «Conectar con tu PC») y el
#   servidor del export.
#   En el navegador de prueba el llavero (expo-secure-store, sin modulo web) se simula con sessionStorage mediante un
#   script de inicio de Playwright; el producto no cambia.
#   Recorridos:
#     E1 alta de la renta W1 (PRADO, tarea «Completa la renta» -> A1; A1b no aparece: la categoria ya esta marcada);
#     E2 cobro deslizando admisible (ALLE noviembre): cero POST durante «Deshacer», un unico POST a los >= 4,5 s,
#        «… cobrada» solo tras el 2xx, hecho y previsión REALIZADA;
#     E3 gesto no admisible (CASTE noviembre): abre B3b con «Le debes a Simón», cero POST;
#     E4 saldo parcial B5 (FUEN noviembre): el gesto abre B5 («Ya cobrado 100»), se cobra lo que queda -> REALIZADA;
#     E5 prórroga W5 desde A9 (ALLE): «Lleva … · desde el inicio», nuevo fin 30 jun 2028 (ultimo dia de mes);
#     E6 «No se cobró este mes» W4 (ALLE diciembre) con motivo -> OMITIDA, sin hecho;
#     E7 terminación W6 con A10c (CASTE, ultimo dia 30 nov 2026): estimación etiquetada, hoja con ✕ y sin «Cancelar»,
#        resultado del servidor; diciembre CANCELADA_POR_TERMINACION;
#     E8 recuperación «W6 primero» (ROSA diciembre): formulario de cobro abierto, W6 por la API, «Registrar cobro» ->
#        409 -> B10 (relectura con CANCELADA_POR_TERMINACION), un solo POST, sin reenvío, cero hechos; noviembre (anterior
#        al fin) sigue cobrable.
#   Uso: python scripts/dev/e2e_f06_04a_m3.py --semilla <json> --dist <export web> --salida <carpeta>
#        [--api http://127.0.0.1:8037] [--web http://127.0.0.1:5471]
# Version: 0.1.0 (F06-04a M3 F3, mandato 0e9c3045…, contrato v0.4 cc3e8185…)
# ============================================================

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import pathlib
import secrets
import subprocess
import sys
import tempfile
import time
import urllib.request
import uuid

from playwright.sync_api import sync_playwright

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from e2e_j2j3 import _exigir_local, _sql, api, comprobar, servidor_web  # noqa: E402

ETIQUETA = "EVIDENCIA WEB/VIEWPORT — NO EVIDENCIA iOS"
RAIZ = pathlib.Path(__file__).resolve().parents[2]


def levantar_api(api_url: str, semilla: dict, token: str, web: str) -> subprocess.Popen:
    puerto = api_url.rsplit(":", 1)[1].rstrip("/")
    comprobar(puerto not in ("8027", "5434"), "puerto reservado a ENV-DEV")
    logs = pathlib.Path(tempfile.gettempdir()) / "gapto-lab-m3-e2e-logs"
    logs.mkdir(parents=True, exist_ok=True)
    env = {**os.environ, "GAPTO_ENV": "development", "GAPTO_DATABASE_URL": semilla["dsn_sin_secreto"],
           "GAPTO_DEV_OWNER_USER_ID": semilla["owner_user_id"], "GAPTO_DEV_TOKEN": token,
           "GAPTO_DEV_DB_ALLOWLIST": semilla["base"], "GAPTO_RENTAS_04A": "1", "GAPTO_LOG_DIR": str(logs),
           "GAPTO_DEV_CORS_ORIGINS": web}
    proc = subprocess.Popen([sys.executable, "-m", "uvicorn", "app.api.app:create_app_desde_entorno", "--factory",
                             "--host", "127.0.0.1", "--port", puerto], cwd=str(RAIZ / "backend"), env=env,
                            stdout=open(logs / "uvicorn.log", "w", encoding="utf-8"), stderr=subprocess.STDOUT)
    for _ in range(200):
        try:
            req = urllib.request.Request(f"{api_url}/v1/salud", headers={"Authorization": f"Bearer {token}"})
            urllib.request.urlopen(req, timeout=2).read()
            return proc
        except Exception:
            time.sleep(0.25)
    parar(proc)
    raise SystemExit("FALLO: la API del laboratorio no arranca")


def parar(proc: subprocess.Popen) -> None:
    if proc.poll() is None:
        subprocess.run(["taskkill", "/T", "/F", "/PID", str(proc.pid)], capture_output=True)
        try:
            proc.wait(timeout=15)
        except Exception:
            pass


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--semilla", required=True)
    ap.add_argument("--dist", required=True)
    ap.add_argument("--salida", required=True)
    ap.add_argument("--api", default="http://127.0.0.1:8037")
    ap.add_argument("--web", default="http://127.0.0.1:5471")
    a = ap.parse_args()
    sem = json.loads(pathlib.Path(a.semilla).read_text(encoding="utf-8"))
    dsn, owner = sem["dsn_sin_secreto"], sem["owner_user_id"]
    _exigir_local(dsn)
    comprobar(sem["base"].startswith("gapto2027_lab_m3"), "base que no es de laboratorio")
    P, K = sem["previsiones"], sem["contratos"]
    run = f"{dt.datetime.now(dt.timezone.utc):%Y%m%dT%H%M%SZ}_{uuid.uuid4().hex[:6]}"
    salida = pathlib.Path(a.salida)
    salida.mkdir(parents=True, exist_ok=True)
    token = secrets.token_hex(24)
    os.environ["GAPTO_DEV_TOKEN"] = token  # solo para `api()` de este proceso; nunca se imprime
    res: dict = {"etiqueta": ETIQUETA, "run_id": run, "base": sem["base"], "pasos": {}}
    capturas: list[str] = []
    consola: list[str] = []
    q = lambda sql, params=(): _sql(dsn, owner, "gapto_runtime", sql, params)  # noqa: E731

    def prev(pid: str) -> dict:
        e, v = q("SELECT estado, row_version FROM gapto.previsiones WHERE id = %s", (pid,))[0]
        cub = q("SELECT COALESCE(sum(importe_asignado), 0) FROM gapto.prevision_hechos WHERE prevision_id = %s", (pid,))[0][0]
        return {"estado": e, "row_version": v, "cubierto": str(cub)}

    def rama(contrato: str, pid: str):
        r = api(a.api, "GET", f"/v1/contratos/{contrato}/renta")
        return next((x["rama_cierre"] for x in r["previsiones"] if x["id"] == pid), "NO_EXISTE")

    def hechos() -> int:
        return q("SELECT count(*) FROM gapto.hechos_financieros")[0][0]

    proc_api = levantar_api(a.api, sem, token, a.web)
    try:
        with servidor_web(a.dist, a.web), sync_playwright() as pw:
            nav = pw.chromium.launch()
            page = nav.new_page(viewport={"width": 393, "height": 852}, device_scale_factor=3, locale="es-ES", timezone_id="Europe/Madrid")
            # RN-web no tiene llavero: expo-secure-store exporta un modulo web VACIO. SOLO en este navegador de prueba se
            # simula con sessionStorage (no persiste fuera del contexto efimero de Playwright); el producto no cambia y el
            # llavero real se prueba en el iPhone.
            page.add_init_script("""(() => {
              const def = (n, f) => Object.defineProperty(Object.prototype, n, { value: f, enumerable: false, configurable: true, writable: true });
              def('getValueWithKeyAsync', async (k) => sessionStorage.getItem('llavero_e2e:' + k));
              def('setValueWithKeyAsync', async (v, k) => { sessionStorage.setItem('llavero_e2e:' + k, v); });
              def('deleteValueWithKeyAsync', async (k) => { sessionStorage.removeItem('llavero_e2e:' + k); });
            })();""")
            page.on("console", lambda m: consola.append(m.text) if m.type == "error" else None)
            posts: list[tuple[float, str, str]] = []
            page.on("request", lambda r: posts.append((time.time(), r.url, r.post_data or "")) if r.method == "POST" else None)
            t = lambda i: page.locator(f'[data-testid="{i}"]:visible')  # noqa: E731

            def shot(nombre: str) -> None:
                f = salida / f"M3_{run}_{nombre}_WEB-VIEWPORT-393x852.png"
                page.wait_for_timeout(400)
                page.screenshot(path=str(f))
                capturas.append(f.name)

            def accion_accesible(testid: str, nombre: str) -> None:
                hecho = page.evaluate("""([tid, nombre]) => {
                  const cont = document.getElementById('root');
                  const k = Object.keys(cont).find((x) => x.startsWith('__reactContainer$'));
                  const pila = [cont[k].stateNode.current];
                  while (pila.length) {
                    const f = pila.pop();
                    const pr = f.memoizedProps;
                    if (pr && pr.testID === tid && pr.onAccessibilityAction) {
                      pr.onAccessibilityAction({ nativeEvent: { actionName: nombre } });
                      return true;
                    }
                    if (f.sibling) pila.push(f.sibling);
                    if (f.child) pila.push(f.child);
                  }
                  return false;
                }""", [testid, nombre])
                comprobar(hecho, f"accion accesible no encontrada en {testid}")

            def post(ruta_final: str, testid: str, estado: int = 200) -> dict:
                with page.expect_response(lambda r: r.request.method == "POST" and r.url.endswith(ruta_final), timeout=20000) as resp:
                    t(testid).click()
                cuerpo = resp.value.json()
                comprobar(resp.value.status == estado, f"{ruta_final}: HTTP {resp.value.status} {cuerpo.get('codigo')}")
                return cuerpo

            def a_inicio() -> None:
                page.goto(a.web)
                t("accion-registrar").wait_for(timeout=30000)

            def a_pendientes() -> None:
                a_inicio()
                t("campana-pendientes").click()
                t("por-cobrar").wait_for(timeout=15000)
                page.wait_for_timeout(2500)  # sonda, tareas, nombres y admisiones leidas con las filas

            def a_contrato(clave: str) -> None:
                a_inicio()
                t("tab-PATRIMONIO").click()
                t(f"prop-fila-{sem['propiedades'][clave]}").click()
                t("prop-accion-contratos").click()
                t(f"contrato-fila-{K[clave]}").click()
                t("renta-bloque").wait_for(timeout=15000)
                page.wait_for_timeout(800)

            def diagnostico(e: BaseException) -> None:
                try:
                    page.screenshot(path=str(salida / f"M3_{run}_FALLO_diagnostico.png"))
                    (salida / f"M3_{run}_FALLO_diagnostico.txt").write_text(
                        f"{type(e).__name__}: {e}\n\n{page.locator('body').inner_text()}\n\nconsola: {consola[-10:]}", encoding="utf-8")
                except Exception:
                    pass

            def recorrido() -> None:
                # ---------------------------------------------------------- conectar (codigo tecleado, nunca en el bundle)
                page.goto(a.web)
                t("conectar-codigo").wait_for(timeout=30000)
                t("conectar-codigo").fill(token)
                t("conectar-boton").click()
                t("accion-registrar").wait_for(timeout=30000)

                # ---------------------------------------------------------- E1 alta W1 (PRADO)
                a_pendientes()
                tareas = t("pendientes-tareas").inner_text()
                comprobar("Completa la renta · PRADO" in tareas and "Termina el contrato · FUEN" in tareas, f"E1: tareas {tareas!r}")
                comprobar("ALLE" not in tareas, "E1: la tarea de fin de ALLE esta suprimida por el aniversario")
                shot("E0_pendientes_tareas_y_rentas")
                page.locator('[data-testid^="tarea-"]:visible', has_text="Completa la renta").first.click()
                t("renta-a1").wait_for(timeout=15000)
                comprobar(t("renta-a1-se-cobra").count() == 1 and t("renta-a1-tope").count() == 1, "E1: lineas informativas")
                comprobar("Cobrado en" not in t("renta-a1").inner_text(), "E1: sin «Cobrado en»")
                t("renta-a1-importe").fill("500")
                shot("E1_A1_alta")
                c1 = post(f"/v1/contratos/{K['PRADO']}/renta", "renta-a1-guardar")
                page.wait_for_timeout(1500)
                regla = q("SELECT regla_renta_id FROM gapto.contratos WHERE entidad_id = %s", (K["PRADO"],))[0][0]
                n_prev = q("SELECT count(*) FROM gapto.previsiones p JOIN gapto.regla_versiones v ON v.id = p.regla_version_id "
                           "WHERE v.regla_id = %s AND p.estado = 'ABIERTA'", (regla,))[0][0]
                comprobar(regla is not None and str(regla) == c1["regla_id"] and n_prev == len(c1["previsiones"]) > 0, f"E1: {regla} {n_prev}")
                res["pasos"]["E1"] = {"regla_id": str(regla), "previsiones_abiertas": n_prev, "categoria_marcada_A1b": "no aparece (ya marcada)"}

                # ---------------------------------------------------------- E2 cobro deslizando admisible (ALLE noviembre)
                a_pendientes()
                fila = f"pendiente-{P['ALLE_2026-11']}"
                t(fila).wait_for(timeout=15000)
                comprobar("Renta ALLE · noviembre" in t(fila).inner_text(), f"E2: titulo {t(fila).inner_text()!r}")
                hechos0, n0 = hechos(), len(posts)
                t0 = time.time()
                accion_accesible(fila, "izquierda")
                aviso = f"aviso-rapida-{P['ALLE_2026-11']}-texto"
                t(aviso).wait_for(timeout=8000)
                texto_curso = t(aviso).inner_text()
                shot("E2_B1_cobrando_deshacer")
                page.wait_for_timeout(max(0, int((t0 + 4.0 - time.time()) * 1000)))
                cobros_4s = [p for p in posts[n0:] if p[1].endswith("/v1/alquileres/cobro")]
                comprobar(cobros_4s == [], f"E2: POST durante «Deshacer» {cobros_4s}")
                comprobar("cobrada" not in t(aviso).inner_text(), "E2: nada de «cobrada» antes del servidor")
                with page.expect_response(lambda r: r.request.method == "POST" and r.url.endswith("/v1/alquileres/cobro"), timeout=15000) as resp:
                    pass
                espera = round(time.time() - t0, 2)
                cuerpo2 = resp.value.json()
                comprobar(resp.value.status == 200, f"E2: HTTP {resp.value.status} {cuerpo2.get('codigo')}")
                page.wait_for_function("""(tid) => { const e = document.querySelector(`[data-testid="${tid}"]`); return e && e.innerText.includes('cobrada'); }""",
                                       arg=aviso, timeout=10000)
                texto_ok = t(aviso).inner_text()
                shot("E2_B1b_cobrada")
                page.wait_for_timeout(1500)
                envios = [p for p in posts[n0:] if p[1].endswith("/v1/alquileres/cobro")]
                p2 = prev(P["ALLE_2026-11"])
                comprobar(len(envios) == 1 and hechos() - hechos0 == 1, f"E2: {len(envios)} POST, hechos +{hechos() - hechos0}")
                comprobar(p2["estado"] == "REALIZADA", f"E2: {p2}")
                comprobar(q("SELECT count(*) FROM gapto.hechos_financieros WHERE id = %s", (cuerpo2["hecho_id"],))[0][0] == 1, "E2: hecho")
                comprobar(json.loads(envios[0][2])["intencion_id"] == cuerpo2["hecho_id"], "E2: hecho_id = intencion")
                res["pasos"]["E2"] = {"espera_s": espera, "post_durante_deshacer": 0, "envios": 1, "aviso_en_curso": texto_curso,
                                      "aviso_confirmado": texto_ok, "prevision": p2, "modo": cuerpo2.get("modo")}
                comprobar(espera >= 4.5, f"E2: el POST salio a los {espera} s")

                # ---------------------------------------------------------- E3 no admisible (CASTE noviembre): B3b con obligaciones
                a_pendientes()
                n3 = len(posts)
                accion_accesible(f"pendiente-{P['CASTE_2026-11']}", "izquierda")
                t("renta-cobro").wait_for(timeout=10000)
                t(f"renta-cobro-debes-{sem['terceros']['actor_Simon']}").wait_for(timeout=10000)
                debes = t(f"renta-cobro-debes-{sem['terceros']['actor_Simon']}").inner_text()
                shot("E3_B3b_obligaciones")
                page.wait_for_timeout(3000)
                comprobar([p for p in posts[n3:]] == [], f"E3: POST al abrir el formulario {posts[n3:]}")
                comprobar("Le debes a Simón" in debes and "300,00" in debes, f"E3: {debes!r}")
                res["pasos"]["E3"] = {"pantalla": "B3b", "le_debes": debes, "posts": 0}

                # ---------------------------------------------------------- E4 saldo parcial B5 (FUEN noviembre)
                a_pendientes()
                accion_accesible(f"pendiente-{P['FUEN_2026-11']}", "izquierda")
                t("renta-cobro-ya").wait_for(timeout=10000)
                ya = t("renta-cobro-ya").inner_text()
                comprobar("100,00" in ya, f"E4: {ya!r}")
                comprobar(t("renta-cobro-importe").input_value() in ("280,00", "280"), f"E4: importe {t('renta-cobro-importe').input_value()}")
                shot("E4_B5_saldo")
                c4 = post("/v1/alquileres/cobro", "renta-cobro-registrar")
                t("renta-cobro-hecho").wait_for(timeout=10000)
                shot("E4_B3c_resultado")
                p4 = prev(P["FUEN_2026-11"])
                comprobar(p4["estado"] == "REALIZADA" and p4["cubierto"].startswith("380"), f"E4: {p4}")
                res["pasos"]["E4"] = {"prevision": p4, "hecho": c4["hecho_id"]}

                # ---------------------------------------------------------- E5 prórroga W5 (ALLE)
                a_contrato("ALLE")
                lleva = t("renta-lleva").inner_text()
                comprobar("Lleva" in lleva and "desde el inicio" in lleva, f"E5: {lleva!r}")
                comprobar(t("contrato-terminacion-bloqueada").count() == 0, "E5: sin C3b con el flag")
                shot("E5_A9_ficha")
                t("renta-prorrogar").click()
                t("renta-a12").wait_for(timeout=10000)
                page.wait_for_function("""() => { const e = document.querySelector('[data-testid="renta-a12-nuevo"]'); return e && /\d{4}/.test(e.innerText); }""", timeout=10000)
                comprobar("30 jun 2028" in t("renta-a12-nuevo").inner_text(), f"E5: {t('renta-a12-nuevo').inner_text()}")
                shot("E5_A12_prorrogar")
                n5 = len(posts)
                c5 = post("/v1/alquileres/prorroga", "renta-a12-prorrogar")
                cuerpo5 = json.loads([p for p in posts[n5:] if p[1].endswith("/prorroga")][0][2])
                fin5 = str(q("SELECT fecha_fin_prevista FROM gapto.contratos WHERE entidad_id = %s", (K["ALLE"],))[0][0])
                comprobar(cuerpo5["nueva_fecha_fin"] == "2028-06-30" and fin5 == "2028-06-30" and cuerpo5["motivo"] == "Prórroga anual", f"E5: {cuerpo5} {fin5}")
                t("renta-a12-resultado").wait_for(timeout=10000)
                shot("E5_A12_resultado")
                res["pasos"]["E5"] = {"nueva_fecha_fin": cuerpo5["nueva_fecha_fin"], "fecha_fin_prevista": fin5, "respuesta": {k: c5.get(k) for k in ("rama", "nuevas")}}

                # ---------------------------------------------------------- E6 «No se cobró este mes» W4 (ALLE diciembre)
                t("renta-a12-hecho").click()
                t("renta-cobros").wait_for(timeout=10000)
                t("renta-cobros").click()
                t(f"renta-a2-{P['ALLE_2026-12']}").click()
                t("renta-b7-no-cobrada").wait_for(timeout=10000)
                comprobar(t("renta-b7-perdonar").count() == 0, "E6: sin «Perdonar lo que falta» en una renta sin cobros")
                t("renta-b7-no-cobrada").click()
                t("renta-w4-falta-motivo").wait_for(timeout=10000)
                comprobar(t("renta-w4-enviar").is_disabled() or t("renta-w4-enviar").get_attribute("aria-disabled") == "true", "E6: botón atenuado sin motivo")
                t("renta-w4-motivo").fill("La inquilina pagó en mano otro concepto")
                shot("E6_B9_no_se_cobro")
                h6 = hechos()
                post("/v1/alquileres/perdon", "renta-w4-enviar")
                page.wait_for_timeout(1000)
                p6 = prev(P["ALLE_2026-12"])
                comprobar(p6["estado"] == "OMITIDA" and hechos() == h6, f"E6: {p6}")
                comprobar(rama(K["ALLE"], P["ALLE_2026-12"]) == "NO_COBRADA", "E6: rama NO_COBRADA")
                res["pasos"]["E6"] = {"prevision": p6, "rama_cierre": "NO_COBRADA"}

                # ---------------------------------------------------------- E7 terminación W6 con A10c (CASTE)
                a_contrato("CASTE")
                t("renta-terminar").click()
                t("renta-a10").wait_for(timeout=10000)
                t("renta-a10-estimacion").wait_for(timeout=10000)
                estimacion = t("renta-a10-estimacion").inner_text()
                comprobar("ESTIMACIÓN" in estimacion.upper() and "Podrían dejar de preverse" in estimacion, f"E7: {estimacion!r}")
                shot("E7_A10_terminar")
                t("renta-a10-terminar").click()
                t("renta-a10c").wait_for(timeout=10000)
                comprobar(t("renta-a10c-cerrar").count() == 1 and "Cancelar" not in t("renta-a10c").inner_text(), "E7: hoja con ✕ y sin «Cancelar»")
                shot("E7_A10c_confirmar")
                n7 = len(posts)
                c7 = post("/v1/alquileres/terminacion", "renta-a10c-si")
                cuerpo7 = json.loads([p for p in posts[n7:] if p[1].endswith("/terminacion")][0][2])
                t("renta-a10-resultado").wait_for(timeout=10000)
                texto7 = t("renta-a10-resultado").inner_text()
                shot("E7_A10_resultado")
                fin7 = str(q("SELECT fecha_fin_real FROM gapto.contratos WHERE entidad_id = %s", (K["CASTE"],))[0][0])
                comprobar(cuerpo7["confirmada"] is True and cuerpo7["fecha_fin_real"] == "2026-11-30" and cuerpo7["motivo"] == "Fin de contrato", f"E7: {cuerpo7}")
                comprobar(fin7 == "2026-11-30" and rama(K["CASTE"], P["CASTE_2026-12"]) == "CANCELADA_POR_TERMINACION", f"E7: {fin7}")
                comprobar(rama(K["CASTE"], P["CASTE_2026-11"]) is None, "E7: noviembre (anterior al fin) sigue abierta")
                comprobar(f"Cobros previstos quitados: {len(c7.get('canceladas') or [])}" in texto7, f"E7: resultado {texto7!r}")
                res["pasos"]["E7"] = {"fecha_fin_real": fin7, "canceladas": len(c7.get("canceladas") or []), "resultado": texto7}

                # ---------------------------------------------------------- E8 recuperación «W6 primero» (ROSA diciembre)
                a_pendientes()
                t(f"pendiente-{P['ROSA_2026-12']}").click()
                t("renta-b7-cobrar").wait_for(timeout=10000)
                t("renta-b7-cobrar").click()
                t("renta-cobro-registrar").wait_for(timeout=10000)
                page.wait_for_timeout(1500)
                shot("E8_B3b_pantalla_obsoleta")
                api(a.api, "POST", "/v1/alquileres/terminacion", {"intencion_id": str(uuid.uuid4()), "contrato_id": K["ROSA"],
                                                                  "fecha_fin_real": "2026-11-30", "motivo": "Fin de contrato", "confirmada": True})
                h8, n8 = hechos(), len(posts)
                with page.expect_response(lambda r: r.request.method == "POST" and r.url.endswith("/v1/alquileres/cobro"), timeout=15000) as resp8:
                    t("renta-cobro-registrar").click()
                cod8 = resp8.value.json().get("codigo")
                comprobar(resp8.value.status in (409, 422) and cod8 in ("VERSION_DESFASADA", "ESTADO_PREVISION_INCOMPATIBLE", "PREVISION_DE_RENTA"), f"E8: {resp8.value.status} {cod8}")
                t("renta-b10").wait_for(timeout=10000)
                texto8 = t("renta-b10").inner_text()
                shot("E8_B10_no_registrado")
                page.wait_for_timeout(6000)
                envios8 = [p for p in posts[n8:] if p[1].endswith("/v1/alquileres/cobro")]
                comprobar(len(envios8) == 1, f"E8: {len(envios8)} POST (sin reenvío)")
                comprobar(hechos() == h8, "E8: cero hechos")
                comprobar(rama(K["ROSA"], P["ROSA_2026-12"]) == "CANCELADA_POR_TERMINACION", "E8: CANCELADA_POR_TERMINACION")
                comprobar("terminó" in texto8 and "perd" not in texto8.lower(), f"E8: {texto8!r}")
                adm_nov = api(a.api, "GET", f"/v1/previsiones/{P['ROSA_2026-11']}/cobro-renta/admision")
                comprobar(adm_nov["admisible"] is True, f"E8: noviembre anterior al fin sigue cobrable {adm_nov.get('motivo')}")
                res["pasos"]["E8"] = {"codigo": cod8, "envios": 1, "hechos_nuevos": 0, "pantalla": "B10", "texto": texto8,
                                      "noviembre_cobrable": True}

            try:
                recorrido()
            except BaseException as e:
                diagnostico(e)
                raise
            nav.close()
    finally:
        parar(proc_api)
    _cerrar(res, capturas, consola, salida, run)


def _cerrar(res, capturas, consola, salida, run) -> None:
    res["capturas"] = capturas
    res["consola_errores"] = [c for c in consola if "status of 409" not in c and "status of 422" not in c]
    res["consola_rechazo_esperado_E8"] = [c for c in consola if "status of 409" in c or "status of 422" in c]
    (salida / f"M3_{run}_manifest.json").write_text(json.dumps(res, indent=1, ensure_ascii=False, default=str), encoding="utf-8")
    comprobar(not res["consola_errores"], f"errores de consola: {res['consola_errores'][:3]}")
    print(f"E2E M3 PASS ({len(capturas)} capturas, {ETIQUETA})")


if __name__ == "__main__":
    main()
