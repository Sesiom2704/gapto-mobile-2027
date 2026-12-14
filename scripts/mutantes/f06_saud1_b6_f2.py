#!/usr/bin/env python3
# ============================================================
# GAPTO MOBILE 2027
# Fichero: f06_saud1_b6_f2.py
# Ruta: scripts/mutantes/f06_saud1_b6_f2.py
# Descripcion: S-AUD-1 fase 2 · B6 (STOP-17 / AJ-C33-12 / decision 13p-4 y STOP-18). Arnes de mutantes NUEVO para las
#   correcciones de la fase 2:
#   - grupo `api`: mensaje y estado del replay de compra (errores_http, compra.py, rutas.py, app.py) y acotacion de
#     los demas 500; oraculos de test_396 (fase 1, sin tocar) y test_395 (fase 2). tests/api SOLO bajo el cerrojo AD-05
#     (lo toma quien invoca el arnes) y con GAPTO_TEST_DATABASE_URL (postgresql://, loopback, 5460-5469) DESECHABLE;
#   - grupo `jest`: cliente (cliente.ts, compra.ts, CompraScreen) y texto de capacidades (STOP-18); oraculos de
#     saud1_b6_f2_estado_compra (fase 2) y de saud1_b6_replay_compra / saud1_b6_capacidades_texto (fase 1, sin tocar).
#   Motor (modelo f06_uxf_c1_saud1.py): sustitucion de texto EXACTO (una aparicion o INVALIDO), journal JSON durable
#   FUERA del repo antes de tocar un byte, journal pendiente al arrancar -> restaura, verifica SHA-256 y aborta,
#   restauracion verificada tras cada mutante, control sin mutacion (todos los oraculos verdes) antes de mutar,
#   veredictos JSONL con fsync. Un test saltado o ausente no es verde ni muerte (INVALIDO).
#   Veredictos: MUERTO (falla al menos un oraculo declarado), VIVO, INVALIDO. Los `informativo` no cuentan para PASS.
#   PASS = control verde y todos los mutantes NO informativos MUERTOS.
# Uso: python scripts/mutantes/f06_saud1_b6_f2.py --salida C:/DEV/evidencia_saud1/B6/f2/mut_<grupo>_<ts> --grupo api|jest
# Version: 0.1.0 (S-AUD-1 fase 2 · B6; mandato consolidado S-AUD-1 v1.0, decision 13p-4)
# Version: 0.2.0 (S-AUD-1 fase 2 · B6; decision 13q-2, STOP-B6-S1): mutantes del gasto posterior M-B6F2-J10..J14
#   (oraculos: saud1_b6_f2_estado_gasto y el caso de gasto de saud1_b6_replay_compra, fase 1, sin tocar). M-B6F2-J05
#   se reancla con el testID de la compra: «{verActividad && p.onIrActividad ?» ya aparece dos veces.
# Version: 0.3.0 (S-AUD-1 cierre · B6; decision 14b-3): M-B6F2-11 pasa de informativo a VINCULANTE, con oraculos de
#   test_440 (corte de sesion antes del COMMIT en la compra y en el gasto posterior: ESCRITURA_INTERRUMPIDA).
# ============================================================
from __future__ import annotations

import argparse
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
JOURNAL = pathlib.Path("C:/DEV/evidencia_saud1/B6/f2/mut/_journal_b6f2.json")
TIMEOUT = 2400
EH = "backend/app/api/errores_http.py"
APP = "backend/app/api/app.py"
COMPRA = "backend/app/patrimonio/compra.py"
RUTAS = "backend/app/patrimonio/rutas.py"
CLI = "mobile/src/api/cliente.ts"
DOM = "mobile/src/domain/compra.ts"
SCR = "mobile/src/screens/CompraScreen.tsx"
CAPD = "mobile/src/domain/capacidades.ts"
CAPS = "mobile/src/screens/CuentasCapacidadesScreen.tsx"
T396 = "tests/api/test_396_f06_saud1_b6_replay_compra_confirmada.py::"
T395 = "tests/api/test_395_f06_saud1_b6_estado_operacion_compra.py::"
T440 = "tests/api/test_440_f06_saud1_b6_compra_persistencia_indeterminada.py::"
JF2 = "__tests__/saud1_b6_f2_estado_compra.test.tsx::"
JF1 = "__tests__/saud1_b6_replay_compra.test.tsx::"
JCAP = "__tests__/saud1_b6_capacidades_texto.test.tsx::"
JG = "__tests__/saud1_b6_f2_estado_gasto.test.tsx::"
D_G = "GastoCompraScreen ante el estado de la operación (13q-2, 13p-4 en C-COMPRA-03) "
D_G1 = "Gasto de la compra ante el 500 de replay de un gasto confirmado (E-2c, AJ-C25-13) "
D_F2 = "CompraScreen ante el estado de la operación (13p-4, E-2c, AJ-C25-13) "
D_CLI = "cliente: estado de la operación de un 5xx (13p-4) "
D_CAP = "STOP-18: «Todo empieza desactivado…» frente al alta nueva (O1) "


@dataclass(frozen=True)
class Mutante:
    ident: str
    grupo: str
    invariante: str
    sustituciones: tuple[tuple[str, str, str], ...]
    oraculos: tuple[str, ...]
    informativo: bool = False


_MARCA = "        exc.contexto_extra[eh.ESTADO_OPERACION] = eh.CONFIRMADA if idempotente else eh.NO_CONFIRMADA\n"
_ESTADO = "        estado = (exc.contexto_extra or {}).get(eh.ESTADO_OPERACION)\n"
MUTANTES = (
    # ------------------------------------------------------------------ servidor (STOP-17 / 13p-4)
    Mutante("M-B6F2-01", "api", "el replay confirmado vuelve a decir «No se ha confirmado» (mensaje CONFIRMADA anulado)",
            ((EH, '            cuerpo["mensaje"] = MENSAJE_CONFIRMADA.get(operacion, MENSAJE_INDETERMINADA)\n',
              '            cuerpo["mensaje"] = cuerpo["mensaje"]\n'),),
            (T396 + "test_h10_replay_de_compra_confirmada_no_afirma_que_no_se_confirmo",
             T396 + "test_h10_replay_de_compra_confirmada_dice_que_esta_registrada",
             T396 + "test_h10_replay_de_gasto_posterior_confirmado_no_afirma_que_no_se_confirmo",
             T395 + "test_replay_compra_confirmada_estado_confirmada_y_mensaje_13p4")),
    Mutante("M-B6F2-02", "api", "el replay acreditado se marca NO_CONFIRMADA",
            ((COMPRA, _MARCA, "        exc.contexto_extra[eh.ESTADO_OPERACION] = eh.NO_CONFIRMADA\n"),),
            (T396 + "test_h10_replay_de_compra_confirmada_dice_que_esta_registrada",
             T395 + "test_replay_compra_confirmada_estado_confirmada_y_mensaje_13p4",
             T395 + "test_replay_gasto_posterior_confirmado_estado_confirmada")),
    Mutante("M-B6F2-03", "api", "la intencion nueva sin COMMIT se marca CONFIRMADA (afirma lo no acreditado)",
            ((COMPRA, _MARCA, "        exc.contexto_extra[eh.ESTADO_OPERACION] = eh.CONFIRMADA\n"),),
            (T396 + "test_h10_intencion_nueva_en_el_mismo_estado_no_escribe_ni_afirma_el_registro",
             T395 + "test_intencion_nueva_estado_no_confirmada_conserva_el_mensaje")),
    Mutante("M-B6F2-04", "api", "sin la marca de compra.py: el replay confirmado queda INDETERMINADA",
            ((COMPRA, _MARCA, "        pass\n"),),
            (T396 + "test_h10_replay_de_compra_confirmada_dice_que_esta_registrada",
             T395 + "test_replay_compra_confirmada_estado_confirmada_y_mensaje_13p4")),
    Mutante("M-B6F2-05", "api", "acotacion rota en app.py: todo ErrorMotor 5xx recibe estado INDETERMINADA",
            ((APP, _ESTADO, "        estado = (exc.contexto_extra or {}).get(eh.ESTADO_OPERACION, eh.INDETERMINADA)\n"),),
            (T395 + "test_completitud_mismo_comando_sin_estado_ni_mensaje_nuevo",)),
    Mutante("M-B6F2-06", "api", "acotacion rota en rutas.py: completitud tambien se marca",
            ((RUTAS, "            if operacion_compra is not None:", "            if True:"),),
            (T395 + "test_completitud_mismo_comando_sin_estado_ni_mensaje_nuevo",)),
    Mutante("M-B6F2-07", "api", "el mensaje nuevo se extiende a TODOS los 500 (traducir_error_motor)",
            ((EH, '        status, mensaje, reintentable = 500, "Error interno. No se ha confirmado el registro.", False\n',
              '        status, mensaje, reintentable = 500, MENSAJE_INDETERMINADA, False\n'),),
            (T395 + "test_traducir_error_motor_no_cambia[INTERNO]",
             T395 + "test_traducir_error_motor_no_cambia[VIOLACION_INVARIANTE_FISICA]",
             T395 + "test_completitud_mismo_comando_sin_estado_ni_mensaje_nuevo")),
    Mutante("M-B6F2-08", "api", "INDETERMINADA conserva «No se ha confirmado» (afirma lo no acreditado)",
            ((EH, "        elif estado == INDETERMINADA:\n", "        elif False:\n"),),
            (T395 + "test_error_de_motor_no_acreditado_en_la_compra_es_indeterminada",
             T395 + "test_error_de_motor_no_acreditado_en_el_gasto_posterior_es_indeterminada")),
    Mutante("M-B6F2-09", "api", "el campo estado_operacion se pierde (solo cambia el mensaje)",
            ((EH, "    cuerpo = {**cuerpo, ESTADO_OPERACION: estado}\n", "    cuerpo = {**cuerpo}\n"),),
            (T395 + "test_replay_compra_confirmada_estado_confirmada_y_mensaje_13p4",
             T395 + "test_intencion_nueva_estado_no_confirmada_conserva_el_mensaje")),
    Mutante("M-B6F2-10", "api", "con_estado_operacion toca los 4xx",
            ((EH, "    if status < 500 or estado not in ESTADOS_OPERACION:\n", "    if estado not in ESTADOS_OPERACION:\n"),),
            (T395 + "test_con_estado_operacion_no_toca_4xx_ni_estados_desconocidos",)),
    Mutante("M-B6F2-11", "api", "con persistencia (corte antes del COMMIT), el 5xx de compra no pasa a "
            "RESULTADO_NO_CONFIRMADO",
            ((APP, "            if _persistencia(request) is not pet.Persistencia.NINGUNA:\n                status, cuerpo = eh.resultado_no_confirmado()\n",
              "            if False:\n                status, cuerpo = eh.resultado_no_confirmado()\n"),),
            (T440 + "test_compra_cortada_antes_del_commit_es_resultado_no_confirmado_indeterminada",
             T440 + "test_gasto_posterior_cortado_antes_del_commit_es_resultado_no_confirmado_indeterminada")),
    # ------------------------------------------------------------------ cliente (13p-4, E-2c, AJ-C25-13)
    Mutante("M-B6F2-J01", "jest", "CompraScreen ignora CONFIRMADA (texto de compra sin confirmar)",
            ((SCR, "    if (res.tipo === 'INDETERMINADO' && res.estado === 'CONFIRMADA') return",
              "    if (false && res.tipo === 'INDETERMINADO' && res.estado === 'CONFIRMADA') return"),),
            (JF2 + D_F2 + "CONFIRMADA: dice que consta registrada, no la reenvía ni invita a repetirla y lleva a Actividad",
             JF2 + D_F2 + "sin `onIrActividad` no se ofrece el botón")),
    Mutante("M-B6F2-J02", "jest", "la comprobacion reenvia aunque el servidor acredite CONFIRMADA",
            ((DOM, "    if ((respuesta as { estado?: string }).estado === 'CONFIRMADA') break;",
              "    if (false) break;"),),
            (JF2 + D_F2 + "CONFIRMADA: dice que consta registrada, no la reenvía ni invita a repetirla y lleva a Actividad",)),
    Mutante("M-B6F2-J03", "jest", "cliente.ts descarta el estado del 5xx",
            ((CLI, "      if (estado) return { tipo: 'INDETERMINADO', mensaje: msgIndeterminado, estado };",
              "      if (false) return { tipo: 'INDETERMINADO', mensaje: msgIndeterminado, estado };"),),
            (JF2 + D_CLI + "registrarCompra entrega INDETERMINADO con `estado`",
             JF2 + D_F2 + "CONFIRMADA: dice que consta registrada, no la reenvía ni invita a repetirla y lleva a Actividad")),
    Mutante("M-B6F2-J04", "jest", "estadoOperacion acepta un 4xx",
            ((CLI, "status >= 500 && cuerpo && typeof cuerpo === 'object'", "status >= 400 && cuerpo && typeof cuerpo === 'object'"),),
            (JF2 + D_CLI + "solo un 5xx con un estado válido",)),
    Mutante("M-B6F2-J05", "jest", "«Ver en Actividad» no se ofrece",
            ((SCR, "{verActividad && p.onIrActividad ? <BotonSecundario testID=\"compra-ver-actividad\"",
              "{false && p.onIrActividad ? <BotonSecundario testID=\"compra-ver-actividad\""),),
            (JF2 + D_F2 + "CONFIRMADA: dice que consta registrada, no la reenvía ni invita a repetirla y lleva a Actividad",
             JF2 + D_F2 + "INDETERMINADA: comprueba con la MISMA intención, no invita a repetir y lleva a Actividad")),
    Mutante("M-B6F2-J06", "jest", "«Ver en Actividad» solo para CONFIRMADA (no para la indeterminada)",
            ((SCR, "    if (res.tipo === 'INDETERMINADO') setVerActividad(true);",
              "    if (res.tipo === 'INDETERMINADO' && res.estado === 'CONFIRMADA') setVerActividad(true);"),),
            (JF2 + D_F2 + "INDETERMINADA: comprueba con la MISMA intención, no invita a repetir y lleva a Actividad",
             JF2 + D_F2 + "sin estado (otro 5xx): comportamiento anterior y también «Ver en Actividad»")),
    Mutante("M-B6F2-J07", "jest", "el texto de la compra confirmada invita a repetir",
            ((DOM, "  'La compra consta registrada, pero no se ha podido reconstruir la respuesta. No la repitas: la verás en Actividad.';",
              "  'La compra consta registrada. Revísala antes de repetirla.';"),),
            (JF2 + D_F2 + "CONFIRMADA: dice que consta registrada, no la reenvía ni invita a repetirla y lleva a Actividad",)),
    Mutante("M-B6F2-J08", "jest", "el texto de la compra confirmada vuelve a negar el registro",
            ((DOM, "  'La compra consta registrada, pero no se ha podido reconstruir la respuesta. No la repitas: la verás en Actividad.';",
              "  'No se ha confirmado el registro. No la repitas.';"),),
            (JF2 + D_F2 + "CONFIRMADA: dice que consta registrada, no la reenvía ni invita a repetirla y lleva a Actividad",)),
    Mutante("M-B6F2-J09", "jest", "la comprobacion de una compra INDETERMINADA cambia de intencion (regresion R-B2-06 con estado)",
            ((SCR, "enviarCompraComprobando(() => p.patrimonio.registrarCompra(p.vista.id, cuerpo),",
              "enviarCompraComprobando(() => p.patrimonio.registrarCompra(p.vista.id, { ...cuerpo, intencion_id: p.nuevoId() }),"),),
            (JF2 + D_F2 + "INDETERMINADA: comprueba con la MISMA intención, no invita a repetir y lleva a Actividad",
             JF1 + "CompraScreen ante el 500 de replay de una compra confirmada (E-2c, AJ-C25-13) no muestra el texto falso del servidor ni invita a repetir; todos los envíos con la MISMA intención")),
    # ------------------------------------------------------------------ gasto posterior (13q-2, STOP-B6-S1)
    Mutante("M-B6F2-J10", "jest", "GastoCompraScreen vuelve a TEXTO_INDETERMINADO_COMPRA (invita a repetir y habla de compra)",
            ((SCR, "    if (r.tipo === 'INDETERMINADO') return setAviso({ tipo: 'AVISO', texto: r.estado === 'CONFIRMADA' ? TEXTO_GASTO_CONFIRMADO_SIN_RESPUESTA : TEXTO_GASTO_SIN_CONFIRMAR });",
              "    if (r.tipo === 'INDETERMINADO') return setAviso({ tipo: 'AVISO', texto: TEXTO_INDETERMINADO_COMPRA });"),),
            (JF1 + D_G1 + "no invita a repetir un gasto que puede estar confirmado (ROJA hoy: «… antes de repetirla»)",
             JG + D_G + "INDETERMINADA: texto de gasto sin confirmar, sin «compra» ni invitación a repetir; el reenvío conserva la intención")),
    Mutante("M-B6F2-J11", "jest", "GastoCompraScreen ignora CONFIRMADA",
            ((SCR, "texto: r.estado === 'CONFIRMADA' ? TEXTO_GASTO_CONFIRMADO_SIN_RESPUESTA", "texto: false ? TEXTO_GASTO_CONFIRMADO_SIN_RESPUESTA"),),
            (JG + D_G + "CONFIRMADA: texto de gasto que consta registrado, sin «compra» ni invitación a repetir, y lleva a Actividad",)),
    Mutante("M-B6F2-J12", "jest", "el texto del gasto sin confirmar habla de la compra",
            ((DOM, "  'Todavía no podemos confirmar si el gasto se ha guardado. No lo repitas: compruébalo en Actividad dentro de unos minutos.';",
              "  'Todavía no podemos confirmar si la compra se ha guardado. No la repitas: compruébalo en Actividad dentro de unos minutos.';"),),
            (JG + D_G + "INDETERMINADA: texto de gasto sin confirmar, sin «compra» ni invitación a repetir; el reenvío conserva la intención",)),
    Mutante("M-B6F2-J13", "jest", "«Ver en Actividad» no se ofrece en el gasto",
            ((SCR, "{verActividad && p.onIrActividad ? <BotonSecundario testID=\"compra03-ver-actividad\"",
              "{false && p.onIrActividad ? <BotonSecundario testID=\"compra03-ver-actividad\""),),
            (JG + D_G + "CONFIRMADA: texto de gasto que consta registrado, sin «compra» ni invitación a repetir, y lleva a Actividad",
             JG + D_G + "INDETERMINADA: texto de gasto sin confirmar, sin «compra» ni invitación a repetir; el reenvío conserva la intención")),
    Mutante("M-B6F2-J14", "jest", "el gasto cambia de intencion tras un INDETERMINADO (segunda intencion economica)",
            ((SCR, "    if (r.tipo === 'INDETERMINADO') setVerActividad(true);",
              "    if (r.tipo === 'INDETERMINADO') { setVerActividad(true); intencion.current = p.nuevoId(); }"),),
            (JF1 + D_G1 + "el reenvío conserva la MISMA intención (ninguna segunda intención económica)",
             JG + D_G + "INDETERMINADA: texto de gasto sin confirmar, sin «compra» ni invitación a repetir; el reenvío conserva la intención")),
    # ------------------------------------------------------------------ STOP-18 (N3)
    Mutante("M-B6F2-C01", "jest", "STOP-18: el detalle vuelve a mostrar TEXTO_NO_DEDUCE con el alta nueva",
            ((CAPS, "{p.altaCuentas ? TEXTO_NO_DEDUCE_ALTA_NUEVA : TEXTO_NO_DEDUCE}", "{TEXTO_NO_DEDUCE}"),),
            (JCAP + D_CAP + "cuenta creada por el alta nuevo con la propuesta desmarcada: el detalle no dice que Gapto no deduce del tipo (ROJA hoy)",)),
    Mutante("M-B6F2-C02", "jest", "STOP-18: el texto del alta nueva generaliza otra vez «Todo empieza desactivado»",
            ((CAPD, "export const TEXTO_NO_DEDUCE_ALTA_NUEVA = 'Al crear una cuenta, Gapto propone qué puede hacer según su tipo; después solo cuenta lo que actives aquí.';",
              "export const TEXTO_NO_DEDUCE_ALTA_NUEVA = 'Todo empieza desactivado: Gapto no lo deduce del tipo de cuenta.';"),),
            (JCAP + D_CAP + "cuenta creada por el alta nuevo con la propuesta desmarcada: el detalle no dice que Gapto no deduce del tipo (ROJA hoy)",)),
    Mutante("M-B6F2-C03", "jest", "STOP-18: las cuentas existentes (sin alta nueva) pierden su texto",
            ((CAPS, "{p.altaCuentas ? TEXTO_NO_DEDUCE_ALTA_NUEVA : TEXTO_NO_DEDUCE}", "{true ? TEXTO_NO_DEDUCE_ALTA_NUEVA : TEXTO_NO_DEDUCE}"),),
            (JCAP + D_CAP + "contexto: sin `altaCuentas` (cuentas existentes) el texto se muestra tal cual en una cuenta sin configurar",)),
)


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def escribir_json(ruta: pathlib.Path, datos) -> None:
    ruta.parent.mkdir(parents=True, exist_ok=True)
    tmp = ruta.with_suffix(".tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(datos, f, ensure_ascii=False, indent=1)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, ruta)


def restaurar_journal() -> bool:
    """Journal pendiente: restaura cada fichero y verifica su SHA. True si habia journal."""
    if not JOURNAL.exists():
        return False
    j = json.loads(JOURNAL.read_text(encoding="utf-8"))
    for rel, d in j["ficheros"].items():
        p = RAIZ / rel
        p.write_bytes(bytes.fromhex(d["original_hex"]))
        assert sha(p.read_bytes()) == d["sha"], f"restauracion no verificada: {rel}"
    JOURNAL.unlink()
    return True


def aplicar(m: Mutante) -> dict | str:
    originales: dict[str, bytes] = {}
    nuevos: dict[str, str] = {}
    for rel, viejo, nuevo in m.sustituciones:
        if rel not in nuevos:
            originales[rel] = (RAIZ / rel).read_bytes()
            nuevos[rel] = originales[rel].decode("utf-8")
        if nuevos[rel].count(viejo) != 1:
            return f"INVALIDO: texto con {nuevos[rel].count(viejo)} apariciones en {rel}"
        nuevos[rel] = nuevos[rel].replace(viejo, nuevo)
    escribir_json(JOURNAL, {"mutante": m.ident, "ficheros": {
        r: {"sha": sha(b), "original_hex": b.hex()} for r, b in originales.items()}})
    for rel, texto in nuevos.items():
        (RAIZ / rel).write_bytes(texto.encode("utf-8"))
    return {r: sha(b) for r, b in originales.items()}


def restaurar(shas: dict) -> None:
    j = json.loads(JOURNAL.read_text(encoding="utf-8"))
    for rel, d in j["ficheros"].items():
        (RAIZ / rel).write_bytes(bytes.fromhex(d["original_hex"]))
        assert sha((RAIZ / rel).read_bytes()) == shas[rel], f"restauracion no verificada: {rel}"
    JOURNAL.unlink()


def correr_pytest(nodos: list[str], salida: pathlib.Path, etiqueta: str) -> dict[str, str]:
    xml = salida / f"{etiqueta}.xml"
    cmd = [sys.executable, "-m", "pytest", *nodos, "-q", "-p", "no:cacheprovider", "--rootdir=tests/api",
           f"--junitxml={xml}"]
    with open(salida / f"{etiqueta}.log", "w", encoding="utf-8") as log:
        subprocess.run(cmd, cwd=RAIZ, stdout=log, stderr=subprocess.STDOUT, timeout=TIMEOUT)
    res: dict[str, str] = {}
    if xml.exists():
        for tc in ET.parse(xml).getroot().iter("testcase"):
            nodo = tc.get("classname", "").replace(".", "/") + ".py::" + tc.get("name", "")
            nodo = "tests/api/" + nodo.split("/")[-1] if not nodo.startswith("tests/") else nodo
            estado = "passed"
            for hijo in tc:
                if hijo.tag in ("failure", "error"):
                    estado = "failed"
                elif hijo.tag == "skipped":
                    estado = "skipped"
            res[nodo] = estado
    return res


def correr_jest(oraculos: list[str], salida: pathlib.Path, etiqueta: str) -> dict[str, str]:
    ficheros = sorted({o.split("::", 1)[0] for o in oraculos})
    js = salida / f"{etiqueta}.json"
    npx = "npx.cmd" if os.name == "nt" else "npx"
    with open(salida / f"{etiqueta}.log", "w", encoding="utf-8") as log:
        subprocess.run([npx, "jest", "--ci", "--runInBand", *ficheros, "--json", f"--outputFile={js}"],
                       cwd=RAIZ / "mobile", stdout=log, stderr=subprocess.STDOUT, timeout=TIMEOUT)
    res: dict[str, str] = {}
    if js.exists():
        j = json.loads(js.read_text(encoding="utf-8"))
        for r in j["testResults"]:
            base = "__tests__/" + pathlib.Path(r["name"]).name
            for a in r["assertionResults"]:
                res[base + "::" + a["fullName"]] = a["status"]
    return res


def evaluar(oraculos: tuple[str, ...], res: dict[str, str]) -> tuple[str, list[str], list[str]]:
    fallan = [o for o in oraculos if res.get(o) == "failed"]
    ausentes = [o for o in oraculos if res.get(o) not in ("passed", "failed")]
    return ("MUERTO" if fallan else ("INVALIDO" if ausentes else "VIVO")), fallan, ausentes


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--salida", required=True)
    ap.add_argument("--grupo", required=True, choices=("api", "jest"))
    ap.add_argument("--solo", nargs="*")
    a = ap.parse_args()
    salida = pathlib.Path(a.salida)
    assert RAIZ not in salida.resolve().parents, "--salida dentro del repo"
    salida.mkdir(parents=True, exist_ok=True)
    if restaurar_journal():
        print("journal pendiente: restaurado y verificado; se aborta (NO-PASS)")
        return 3
    if a.grupo == "api":
        url = os.environ.get("GAPTO_TEST_DATABASE_URL", "")
        u = urlsplit(url)
        assert u.scheme == "postgresql" and u.hostname in ("127.0.0.1", "localhost", "::1"), "DSN no loopback"
        assert u.port is not None and 5460 <= u.port <= 5469, "puerto fuera de 5460-5469"
    st = subprocess.run(["git", "status", "--porcelain"], cwd=RAIZ, capture_output=True, text=True).stdout
    assert st.strip() == "", "arbol con cambios: no se ejecuta"
    muts = [m for m in MUTANTES if m.grupo == a.grupo and (not a.solo or m.ident in a.solo)]
    oraculos = sorted({o for m in muts for o in m.oraculos})
    correr = (lambda nodos, et: correr_pytest(nodos, salida, et)) if a.grupo == "api" else \
        (lambda nodos, et: correr_jest(nodos, salida, et))
    ver = open(salida / "veredictos.jsonl", "a", encoding="utf-8")

    def anotar(d: dict) -> None:
        d["hora"] = time.strftime("%Y-%m-%d %H:%M:%S %z")
        ver.write(json.dumps(d, ensure_ascii=False) + "\n")
        ver.flush()
        os.fsync(ver.fileno())

    control = correr(oraculos, "control")
    rojos = [o for o in oraculos if control.get(o) != "passed"]
    anotar({"ident": "CONTROL", "verde": not rojos, "no_verdes": rojos})
    if rojos:
        print("CONTROL NO VERDE:", rojos)
        return 2
    vivos = []
    for m in muts:
        shas = aplicar(m)
        if isinstance(shas, str):
            anotar({"ident": m.ident, "veredicto": "INVALIDO", "motivo": shas, "informativo": m.informativo})
            if not m.informativo:
                vivos.append(m.ident)
            continue
        try:
            res = correr(list(m.oraculos), m.ident)
        finally:
            restaurar(shas)
        v, fallan, ausentes = evaluar(m.oraculos, res)
        anotar({"ident": m.ident, "invariante": m.invariante, "veredicto": v, "oraculos_que_fallan": fallan,
                "ausentes": ausentes, "informativo": m.informativo, "restaurado_sha": shas})
        if v != "MUERTO" and not m.informativo:
            vivos.append(m.ident)
    st = subprocess.run(["git", "status", "--porcelain"], cwd=RAIZ, capture_output=True, text=True).stdout
    anotar({"ident": "FIN", "pass": not vivos, "no_muertos": vivos, "arbol_limpio": st.strip() == ""})
    print("PASS" if not vivos and st.strip() == "" else f"NO-PASS {vivos}")
    return 0 if not vivos else 1


if __name__ == "__main__":
    sys.exit(main())
