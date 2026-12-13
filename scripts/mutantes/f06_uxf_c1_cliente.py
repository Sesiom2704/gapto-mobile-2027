#!/usr/bin/env python3
# ============================================================
# GAPTO MOBILE 2027
# Fichero: f06_uxf_c1_cliente.py
# Ruta: scripts/mutantes/f06_uxf_c1_cliente.py
# Descripcion: Arnes de mutacion del CLIENTE de UXF C1 · P11 «pagar la cuota desde su prevision» (contrato C1 v0.9; mandato
#   C1 v1.1, «Pruebas y mutantes»). Discriminantes: Jest de mobile/__tests__/uxf_c1_*.test.tsx.
#   - sustitucion de texto EXACTO: cada texto viejo aparece UNA sola vez en su fichero; si no, el mutante es INVALIDO y no se
#     muta nada de el;
#   - journal JSON durable FUERA del repo (GAPTO_UXF_C1_JOURNAL; por defecto C:/DEV/evidencia_uxf_c1/mut/_journal_cliente.json)
#     escrito y sincronizado (fsync) ANTES del primer byte mutado, con los bytes originales (base64) y su SHA-256; si al arrancar
#     hay un journal pendiente, restaura, verifica y ABORTA;
#   - restauracion verificada por SHA-256 tras cada mutante (tambien si Jest aborta);
#   - control sin mutacion: todos los discriminantes verdes antes de mutar; si no, ABORTA;
#   - un mutante solo cuenta como MUERTO si cae al menos uno de SUS tests declarados por COMPORTAMIENTO (asercion o elemento
#     no encontrado). Un fallo de carga de la suite, de sintaxis, de import o de referencia (ReferenceError/TypeError/SyntaxError)
#     es MUERTO_SIN_CAUSA y no cuenta (D-181, D-192, D-193);
#   - los mutantes declarados EQUIVALENTE se ejecutan igualmente para dejar constancia (se espera VIVO); los INALCANZABLE,
#     FUSIONADO y SERVIDOR no se ejecutan en este arnes y llevan su demostracion o remision.
#   Veredictos: una linea JSON por mutante en <salida>/veredictos.jsonl y la salida JSON de Jest de cada uno en <salida>/jest/.
# Uso:
#   python scripts/mutantes/f06_uxf_c1_cliente.py [--salida DIR] [M-C1-03a M-C1-07 ...]
# Version: 0.1.0 (F06 TU-F06 B7 · UXF C1 · P11; contrato C1 v0.9, mandato C1 v1.1)
# Version: 0.1.1 (F06 TU-F06 D25 Adenda 05 P1, decision 13a-1 · rutas por defecto con barra normal: test_rv3_000
#   [ruta_absoluta_windows]; mismo journal y misma salida por defecto, sin cambio de comportamiento)
# ============================================================
from __future__ import annotations

import base64
import datetime as dt
import hashlib
import json
import os
import pathlib
import re
import subprocess
import sys
import tempfile
from dataclasses import dataclass, field

RAIZ = pathlib.Path(__file__).resolve().parents[2]
MOBILE = RAIZ / "mobile"
JOURNAL = pathlib.Path(os.environ.get("GAPTO_UXF_C1_JOURNAL", "C:/DEV/evidencia_uxf_c1/mut/_journal_cliente.json"))
SALIDA_DEF = pathlib.Path("C:/DEV/evidencia_uxf_c1/mut")
# Cache de Jest PRIVADA del arnes (la compartida de %TEMP%\jest da EPERM si otra tirada de Jest corre a la vez).
CACHE_JEST = pathlib.Path(os.environ.get("GAPTO_UXF_C1_JEST_CACHE", str(pathlib.Path(tempfile.gettempdir()) / "jest_uxf_c1_mut")))

D = "mobile/src/domain/cuota_detalle.ts"
P = "mobile/src/screens/PrevisionDetalleScreen.tsx"
TD = "__tests__/uxf_c1_detalle_cuota.test.tsx"
TS = "__tests__/uxf_c1_sesion.test.tsx"


@dataclass(frozen=True)
class Mutante:
    ident: str
    invariante: str
    cambios: tuple[tuple[str, str, str], ...]          # (fichero, viejo, nuevo)
    tests: tuple[tuple[str, str], ...]                 # (fichero de test, subcadena del nombre completo)
    clase: str = "EJECUTAR"                            # EJECUTAR | EQUIVALENTE | INALCANZABLE | FUSIONADO | SERVIDOR
    nota: str = ""


def t(fichero: str, *nombres: str) -> tuple[tuple[str, str], ...]:
    return tuple((fichero, n) for n in nombres)


MUTANTES: tuple[Mutante, ...] = (
    # ------------------------------------------------------------------ identidad y apertura (§14.2, §18.2, R3)
    Mutante("M-C1-03a", "abre con la hipoteca de L-HIP sin comparar `financiacion_id`",
            ((D, "  if (!h || h.financiacion_id !== ref.financiacion_id) return no;\n", "  if (!h) return no;\n"),),
            t(TD, "T-C1-39d")),
    Mutante("M-C1-03b", "fila compatible sin comparar el NUMERO",
            ((D, "q.numero === ref.numero_cuota && q.vencimiento === ref.vencimiento_cuota);", "q.vencimiento === ref.vencimiento_cuota);"),),
            t(TD, "M-C1-03b")),
    Mutante("M-C1-03c", "abre sin comparar la version de la financiacion",
            ((D, "  if (h.row_version !== ref.financiacion_row_version) return { tipo: 'VERSION', alternativa };\n", ""),),
            t(TD, "M-C1-03c")),
    Mutante("M-C1-03d", "fila compatible sin comparar el VENCIMIENTO",
            ((D, "q.numero === ref.numero_cuota && q.vencimiento === ref.vencimiento_cuota);", "q.numero === ref.numero_cuota);"),),
            t(TD, "M-C1-03d")),
    Mutante("M-C1-11", "con la version distinta solo relee L-HIP (se queda con el detalle antiguo)",
            ((P, "      rd = lecturas[0];\n", "      rd = vuelta === 0 || rd === null ? lecturas[0] : rd;\n"),),
            t(TD, "R3b")),
    Mutante("M-C1-25", "tras la relectura solo compara versiones (no reevalua la disponibilidad)",
            ((D, "  if (!cta || !cta.disponible || !ref) return no;\n", "  if (!ref) return no;\n"),),
            t(TD, "T-C1-26", "acredita multiplicidad")),
    Mutante("M-C1-25b", "abre aunque el detalle visible o la autenticacion cambien durante la relectura (R29)",
            ((P, "      if (visible.current !== id || autenticacionActual() !== auth0) return setAbriendo(false);\n", "      if (false) return setAbriendo(false);\n"),
             (P, "    if (visible.current !== id || autenticacionActual() !== auth0) return;\n", "    if (false) return;\n")),
            t(TD, "T-C1-27")),
    Mutante("M-C1-26", "toma la primera fila compatible (dos filas)",
            ((D, "  if (compatibles.length !== 1) return no;\n", "  if (compatibles.length < 1) return no;\n"),),
            t(TD, "T-C1-28")),
    Mutante("M-C1-43", "reutiliza la comprobacion anterior (evalua con el detalle pulsado, no con el NUEVO)",
            ((P, "      resultado = evaluarApertura(id, ref0, rd.datos, h, PAGO_CUOTA_EXPUESTO, !!p.cliente.pagarCuotaHipoteca);",
              "      resultado = evaluarApertura(id, ref0, pulsado, h, PAGO_CUOTA_EXPUESTO, !!p.cliente.pagarCuotaHipoteca);"),),
            t(TD, "acredita multiplicidad", "T-C1-26")),
    Mutante("M-C1-43b", "no exige que la identidad releida sea la del boton pulsado",
            ((D, "  if (!mismaIdentidad(ref, refPulsada)) return no;\n", ""),),
            t(TD, "identidad DISTINTA")),
    Mutante("M-C1-41", "acepta la cardinalidad desconocida (`cuota_ref` null) como valida en el boton",
            ((D, " && cuotaCoherente(d) && d.cuota_ref != null;", " && cuotaCoherente(d);"),),
            t(TD, "M-C1-41")),
    Mutante("M-C1-42", "confia en `LIMIT 1` sin acreditar la identidad",
            (), (), clase="FUSIONADO",
            nota="En el cliente es la MISMA expresion que M-C1-03a (`h.financiacion_id !== ref.financiacion_id` en evaluarApertura): "
                 "se cuenta una sola muerte (la de M-C1-03a, T-C1-39d). La parte de servidor (predicado de multiplicidad) es de C1-S3."),
    # ------------------------------------------------------------------ alternativa (§19.2, §20.2)
    Mutante("M-C1-33", "basta con la misma financiacion para «Abrela desde la hipoteca.»",
            ((D, "  if (cuotasCompatibles(h, ref).length !== 1) return false;\n  const q = h.proxima_cuota;\n"
                 "  return puedePagar && ofrecePagoCuota(h, expuesto) && q !== null && q.numero === ref.numero_cuota && q.vencimiento === ref.vencimiento_cuota;\n",
              "  return true;\n"),),
            t(TD, "R36a")),
    Mutante("M-C1-33b", "toma la primera fila compatible para justificar la alternativa",
            ((D, "  if (cuotasCompatibles(h, ref).length !== 1) return false;\n", "  if (cuotasCompatibles(h, ref).length < 1) return false;\n"),),
            t(TD, "R36b")),
    Mutante("M-C1-33c", "no comprueba que la via permita abrir el pago de ESA cuota",
            ((D, "  return puedePagar && ofrecePagoCuota(h, expuesto) && q !== null && q.numero === ref.numero_cuota && q.vencimiento === ref.vencimiento_cuota;\n",
              "  return true;\n"),),
            t(TD, "R36c")),
    Mutante("M-C1-34", "nunca muestra la segunda frase",
            ((D, "  alternativa ? `${TEXTO_NO_SE_PUEDE_ABRIR} ${TEXTO_ABRELA_DESDE_HIPOTECA}` : TEXTO_NO_SE_PUEDE_ABRIR;",
              "  false ? `${TEXTO_NO_SE_PUEDE_ABRIR} ${TEXTO_ABRELA_DESDE_HIPOTECA}` : TEXTO_NO_SE_PUEDE_ABRIR;"),),
            t(TD, "R38")),
    # ------------------------------------------------------------------ vista y despacho (R8, R10, §19.3, §21.1, §21.5)
    Mutante("M-C1-07", "el boton llama a una escritura (registrar / gasto-pagado) en lugar de solo navegar",
            ((P, "                onPress={() => void abrirPagoCuota(d)} />",
              "                onPress={() => void p.cliente.registrarGastoPagado({ intencion_id: 'x' } as never)} />"),),
            t(TD, "R6 · pulsar", "T-C1-20")),
    Mutante("M-C1-09", "pinta «Ya lo registré» en una cuota",
            ((P, "        {deCuota ? (\n          <>\n",
              "        {deCuota ? (\n          <>\n            <AccionPrevision testID=\"prevision-accion-ya\" titulo=\"Ya lo registré\" disponible={false} "
              "motivo={d.acciones.ya_lo_registre.motivo} onPress={() => setVista('YA')} />\n"),),
            t(TD, "R8 · cuota con identidad", "R8b")),
    Mutante("M-C1-10", "el boton ignora PAGO_CUOTA_EXPUESTO",
            ((D, "  if (!expuesto) return null;\n", ""),),
            t(TD, "R10")),
    Mutante("M-C1-13", "el cliente clasifica por `cuota_ref` (la ambigua pinta las ordinarias)",
            ((D, "  if (a.pagar_cuota !== undefined || ACCIONES_GENERICAS.some((k) => a[k]?.codigo === CODIGO_PREVISION_DE_CUOTA)) return 'CUOTA';",
              "  if ((d as DetallePrevision).cuota_ref) return 'CUOTA';"),),
            t(TD, "R8b", "R41")),
    Mutante("M-C1-19", "la accion navega al cuadro de la hipoteca",
            ((P, "      <PagarCuotaScreen cliente={pago.cliente} hipoteca={pago.hipoteca} cuota={pago.cuota} hoyIso={isoLocal(p.ahora())} nuevoId={p.nuevoId}\n"
                 "        onCancelar={() => volverDelPago(sesion, false)} onPagada={() => void alPagar(sesion)} onRecargar={() => volverDelPago(sesion, true)} />",
              "      <HipotecaCuadroScreen cliente={pago.cliente} propiedadId={pago.hipoteca.propiedad_id ?? ''} ahora={p.ahora} nuevoId={p.nuevoId}\n"
              "        onCerrar={() => volverDelPago(sesion, false)} />"),
             (P, "import { PagarCuotaScreen } from './PagarCuotaScreen';\n",
              "import { PagarCuotaScreen } from './PagarCuotaScreen';\nimport { HipotecaCuadroScreen } from './HipotecaCuadroScreen';\n")),
            t(TD, "T-C1-20")),
    Mutante("M-C1-29", "muestra CTA en una cuota terminal",
            ((D, "  if (cuotaTerminal(d)) return null;\n  if (!expuesto) return null;\n", "  if (!expuesto) return null;\n"),),
            t(TD, "R33", "R41")),
    Mutante("M-C1-30", "TEXTO_NO_MUEVE aparece en la cuota cubierta con realidad activa",
            ((D, "boolean => !realidadActiva(d);", "boolean => true;"),),
            t(TD, "T-C1-32 ·")),
    Mutante("M-C1-30b", "suprime TEXTO_NO_MUEVE en toda cuota terminal",
            ((D, "boolean => !realidadActiva(d);", "boolean => !cuotaTerminal(d);"),),
            t(TD, "T-C1-32c")),
    Mutante("M-C1-36", "la ambiguedad gana a la terminalidad y pinta el atenuado",
            ((D, "  if (cuotaTerminal(d)) return null;\n", "  if (cuotaTerminal(d) && d.cuota_ref != null) return null;\n"),),
            t(TD, "R41")),
    Mutante("M-C1-37", "REALIZADA_SIN_REALIDAD_ACTIVA con identidad no acreditada se pinta con el estado ordinario («Cubierta sin registro activo»)",
            ((D, "export function estadoCuota(d: Pick<DetallePrevision, 'estado' | 'estado_derivado' | 'con_realidad'>): string {\n",
              "export function estadoCuota(d: Pick<DetallePrevision, 'estado' | 'estado_derivado' | 'con_realidad'>): string {\n"
              "  if (!(d as DetallePrevision).cuota_ref) return estadoLegible(d.estado, d.estado_derivado);\n"),),
            t(TD, "R42")),
    Mutante("M-C1-38", "pinta «Cubierta» en una REALIZADA_SIN_REALIDAD_ACTIVA",
            ((D, "  if (d.estado === 'REALIZADA') return realidadActiva(d) ? ESTADO_CUBIERTA : ESTADO_PAGADA_SIN_PAGO;",
              "  if (d.estado === 'REALIZADA') return ESTADO_CUBIERTA;"),),
            t(TD, "REALIZADA_SIN_REALIDAD_ACTIVA nunca es", "R33")),
    Mutante("M-C1-44", "la rama de cuota captura una prevision de renta (aunque haya B7)",
            ((P, "carga.d.codigo === 'PREVISION_DE_RENTA' && carga.d.contrato_id) {",
              "carga.d.codigo === 'PREVISION_DE_RENTA' && carga.d.contrato_id && !carga.d.acciones.pagar_cuota) {"),
             (D, "  if (esDetalleDeRenta(d)) return 'RENTA';\n", "")),
            t(TD, "40a1 (frontera)")),
    Mutante("M-C1-47", "sin B7 (sin contrato), la renta cae en el despacho de cuota",
            ((D, "  return d.codigo === CODIGO_PREVISION_DE_RENTA || Object.values(accionesDe(d)).some((a) => a?.codigo === CODIGO_PREVISION_DE_RENTA);",
              "  return d.codigo === CODIGO_PREVISION_DE_RENTA && !!(d as DetallePrevision).contrato_id;"),),
            t(TD, "T-C1-40a3 (DTO de FRONTERA")),
    Mutante("M-C1-48", "el despacho de cuota decide por la mera presencia de la clave `pagar_cuota` (sin excluir la renta)",
            ((D, "  if (esDetalleDeRenta(d)) return 'RENTA';\n", ""),),
            t(TD, "T-C1-40a3 (DTO de FRONTERA") + t(TS, "renta real y renta de FRONTERA")),
    # ------------------------------------------------------------------ sesion y exito (§13, §18.1, §19.1, §20.1, §21.2)
    Mutante("M-C1-08", "«pagada» solo por ver la prevision REALIZADA",
            ((D, "  if (!sesionVigente(s, ctx)) return false;\n", "  if (d.estado === 'REALIZADA') return true;\n  if (!sesionVigente(s, ctx)) return false;\n"),),
            t(TD, "T-C1-38b", "T-C1-21a", "T-C1-13")),
    Mutante("M-C1-16", "`onPagada` sin comprobar el estado de la sesion",
            ((D, "  return s.estado === 'ABIERTA' && ctx.visible === s.prevision_id && ctx.autenticacion === s.autenticacion;",
              "  return ctx.visible === s.prevision_id && ctx.autenticacion === s.autenticacion;"),),
            t(TD, "T-C1-13", "T-C1-19")),
    Mutante("M-C1-16b", "`onPagada` sin comprobar el detalle visible",
            ((D, "  return s.estado === 'ABIERTA' && ctx.visible === s.prevision_id && ctx.autenticacion === s.autenticacion;",
              "  return s.estado === 'ABIERTA' && ctx.autenticacion === s.autenticacion;"),),
            t(TD, "T-C1-14b")),
    Mutante("M-C1-17", "sin comprobar que la intencion del OK se envio en la sesion",
            ((D, "  if (!ok || !s.enviadas.includes(ok.intencion)) return false;\n", "  if (!ok) return false;\n"),),
            t(TD, "T-C1-24", "T-C1-19"), clase="EQUIVALENTE",
            nota="El unico origen de `ok` es `s.oks`, que solo llena `envolverPago` de ESA sesion con `payload.intencion_id` DESPUES de "
                 "anadirlo a `s.enviadas`; cada sesion tiene su envoltorio. Luego `ok.intencion ∈ s.enviadas` siempre: quitar la guarda no "
                 "cambia ningun comportamiento observable. Se ejecuta para dejar constancia (se espera VIVO)."),
    Mutante("M-C1-23", "cuenta los ids GENERADOS (no solo los enviados)",
            (), (), clase="INALCANZABLE",
            nota="El contenedor no envuelve `nuevoId` ni observa los ids generados por `PagarCuotaScreen` (`useRef(p.nuevoId())` en cada render): "
                 "solo ve `payload.intencion_id` dentro de `pagarCuotaHipoteca`. No existe expresion que mutar. T-C1-24 deja la conducta "
                 "acreditada (un id generado y no enviado no da exito)."),
    Mutante("M-C1-18", "exito sin relectura REALIZADA",
            ((D, "  if (d.id !== s.prevision_id || d.estado !== 'REALIZADA') return false;", "  if (d.id !== s.prevision_id) return false;"),),
            t(TD, "T-C1-18")),
    Mutante("M-C1-18c", "exito sin exigir el mismo `cuota_ref` (financiacion, numero, vencimiento)",
            ((D, "  return ref !== null && ref.financiacion_id === s.financiacion_id && ref.numero_cuota === s.numero_cuota && ref.vencimiento_cuota === s.vencimiento_cuota;",
              "  return true;"),),
            t(TD, "mismo `cuota_ref`")),
    Mutante("M-C1-20a", "elimina solo `OK.hecho_id = I`",
            ((D, "  if (ok.hecho_id !== ok.intencion) return false;\n", ""),),
            t(TD, "T-C1-21a", "T-C1-24")),
    Mutante("M-C1-20b", "el vinculo activo no tiene que ser del hecho acreditado (basta uno cualquiera)",
            ((D, "  if (!d.vinculos.some((v) => v.hecho_id === ok.hecho_id)) return false;", "  if (d.vinculos.length === 0) return false;"),),
            t(TD, "T-C1-21b"),
            nota="Misma expresion que M-C1-21a (§20.1: se cuenta UNA muerte para las dos)."),
    Mutante("M-C1-21a", "no exige vinculo activo",
            ((D, "  if (!d.vinculos.some((v) => v.hecho_id === ok.hecho_id)) return false;\n", ""),),
            t(TD, "T-C1-22a"),
            nota="Misma expresion que M-C1-20b (§20.1: fusionados, UNA muerte)."),
    Mutante("M-C1-21b", "no mira el derivado",
            ((D, "  if (d.estado_derivado !== null) return false;\n", ""),),
            t(TD, "T-C1-22b")),
    Mutante("M-C1-22", "comprueba la vigencia de la sesion solo ANTES de la espera de la relectura",
            ((P, "    const r = await releer(s.prevision_id);\n", "    const vigenteAntes = sesionVigente(s, contexto());\n    const r = await releer(s.prevision_id);\n"),
             (P, "    if (!sesionVigente(s, contexto())) return;\n    const owner = await leerOwner();\n    consumirExito(s, ok, r.datos, contexto(), owner, publicarExito);\n",
              "    const owner = await leerOwner();\n    if (vigenteAntes && owner === s.owner && ok && ok.hecho_id === ok.intencion && r.datos.estado === 'REALIZADA'"
              " && r.datos.estado_derivado === null && r.datos.vinculos.some((v) => v.hecho_id === ok.hecho_id)) {\n"
              "      s.estado = 'CONSUMIDA';\n      publicarExito(`Cuota ${s.numero_cuota} pagada.`);\n    }\n")),
            t(TD, "T-C1-23", "T-C1-14b")),
    Mutante("M-C1-24", "el exito no se consume",
            ((D, "  s.estado = 'CONSUMIDA';\n  publicar(", "  publicar("),),
            t(TS, "dominio: dos callbacks", "pantalla: `onPagada`")),
    Mutante("M-C1-24b", "consumo diferido a otro callback (espera real entre comprobar y consumir)",
            ((D, "  s.estado = 'CONSUMIDA';\n  publicar(", "  void Promise.resolve().then(() => {\n    s.estado = 'CONSUMIDA';\n  });\n  publicar("),),
            t(TS, "dominio: dos callbacks", "pantalla: `onPagada`")),
    Mutante("M-C1-31o", "no invalida por cambio de owner",
            ((D, "  if (owner === null || owner !== s.owner) return false;\n", ""),),
            t(TD, "T-C1-33o")),
    Mutante("M-C1-31u", "no invalida por cambio de autenticacion",
            ((D, " && ctx.visible === s.prevision_id && ctx.autenticacion === s.autenticacion;", " && ctx.visible === s.prevision_id;"),),
            t(TD, "T-C1-33u")),
    Mutante("M-C1-38b", "«Cuota N pagada.» por realidad preexistente sin correlacion",
            ((D, "  if (!ok || !s.enviadas.includes(ok.intencion)) return false;\n  if (ok.hecho_id !== ok.intencion) return false;\n",
              "  if (!realidadActiva(d)) return false;\n"),
             (D, "  if (!d.vinculos.some((v) => v.hecho_id === ok.hecho_id)) return false;\n", "")),
            t(TD, "T-C1-38b")),
    Mutante("M-C1-W1", "el envoltorio envia con otra financiacion u otro numero, o con la sesion cerrada (§13 punto 3)",
            ((D, "    if (s.estado !== 'ABIERTA' || financiacionId !== s.financiacion_id || numero !== s.numero_cuota) {", "    if (false) {"),),
            t(TS, "con otra financiación u otro número")),
    # ------------------------------------------------------------------ servidor (no se duplican aqui)
    Mutante("M-C1-28", "«venció el» con una fecha futura", (), (), clase="SERVIDOR",
            nota="El motivo lo compone el servidor (boton_cuota.motivo_anterior); el cliente lo muestra tal cual (T-C1-30 lo acredita en el cliente). "
                 "Su mutante es del arnes de servidor."),
    Mutante("M-C1-39", "quita la guarda de multiplicidad", (), (), clase="SERVIDOR", nota="Predicado de C1-S3 (servidor)."),
    Mutante("M-C1-40", "cuenta solo las activas", (), (), clase="SERVIDOR", nota="Predicado de C1-S3 (servidor)."),
    Mutante("M-C1-45", "se quita el apagado de `_ampliar_rentas`", (), (), clase="SERVIDOR", nota="Superficie protegida del servidor."),
    Mutante("M-C1-46", "la ampliacion del DTO de cuota altera el de la ordinaria", (), (), clase="SERVIDOR",
            nota="DTO del servidor; en el cliente, T-C1-40e (ordinaria intacta) es oraculo de no regresion."),
)


def _sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def _escribir_durable(ruta: pathlib.Path, datos: bytes) -> None:
    ruta.parent.mkdir(parents=True, exist_ok=True)
    with open(ruta, "wb") as f:
        f.write(datos)
        f.flush()
        os.fsync(f.fileno())


def _recuperar_si_aborto_previo() -> None:
    if not JOURNAL.exists():
        return
    diario = json.loads(JOURNAL.read_text("utf-8"))
    for e in diario["ficheros"]:
        original = base64.b64decode(e["original_b64"])
        if _sha(original) != e["sha256"]:
            raise SystemExit(f"ABORTADO: el journal de {e['fichero']} no cuadra con su SHA-256; no se toca nada.")
        _escribir_durable(RAIZ / e["fichero"], original)
        if _sha((RAIZ / e["fichero"]).read_bytes()) != e["sha256"]:
            raise SystemExit(f"ABORTADO: restauracion fallida de {e['fichero']}")
    JOURNAL.unlink()
    raise SystemExit(f"ABORTADO: habia un mutante a medias ({diario.get('mutante')}); restaurado y verificado por SHA-256. "
                     "Revisa el arbol y vuelve a ejecutar.")


def _estado_arbol() -> str:
    return subprocess.run(["git", "status", "--porcelain", "--", "mobile", "scripts/mutantes"], cwd=RAIZ, capture_output=True, text=True).stdout


def _jest(tests: tuple[tuple[str, str], ...], salida_json: pathlib.Path) -> dict:
    ficheros = sorted({f for f, _ in tests})
    patron = "|".join(re.escape(n) for _, n in tests)
    jest = str(MOBILE / "node_modules" / "jest" / "bin" / "jest.js")
    salida_json.parent.mkdir(parents=True, exist_ok=True)
    if salida_json.exists():
        salida_json.unlink()
    p = subprocess.run(["node", jest, *ficheros, "-t", patron, "--ci", "--silent", f"--cacheDirectory={CACHE_JEST}", "--json", f"--outputFile={salida_json}"],
                       cwd=MOBILE, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if not salida_json.exists():
        return {"_sin_json": True, "_stderr": p.stderr[-4000:]}
    return json.loads(salida_json.read_text("utf-8"))


_CARGA = re.compile(r"SyntaxError|ReferenceError|TypeError|Cannot find module|is not defined|is not a function")


def _clasificar(datos: dict, tests: tuple[tuple[str, str], ...]) -> tuple[str, str]:
    if datos.get("_sin_json"):
        return "MUERTO_SIN_CAUSA", "Jest no produjo resultado: " + datos.get("_stderr", "")[-300:]
    for r in datos.get("testResults", []):
        if r.get("status") == "failed" and not r.get("assertionResults"):
            return "MUERTO_SIN_CAUSA", "fallo de carga de la suite: " + (r.get("message") or "")[:300]
    nombres = [n for _, n in tests]
    declarados = [a for r in datos.get("testResults", []) for a in r.get("assertionResults", [])
                  if any(n in a.get("fullName", "") for n in nombres)]
    faltan = [n for n in nombres if not any(n in a.get("fullName", "") for a in declarados)]
    if faltan:
        return "INVALIDO", f"tests declarados no encontrados: {faltan}"
    caidos = [a for a in declarados if a.get("status") == "failed"]
    if not caidos:
        return "VIVO", f"{len(declarados)} tests declarados en verde"
    por_comportamiento = [a for a in caidos if not _CARGA.search(" ".join(a.get("failureMessages", [])))
                          and re.search(r"expect\(|Unable to find|toHave|toBe", " ".join(a.get("failureMessages", [])))]
    if not por_comportamiento:
        return "MUERTO_SIN_CAUSA", "caen tests declarados, pero por error de carga/referencia: " + caidos[0].get("failureMessages", [""])[0][:300]
    return "MUERTO", "; ".join(a["fullName"][:120] for a in por_comportamiento)


def _validar(m: Mutante) -> str | None:
    for fichero, viejo, _ in m.cambios:
        n = (RAIZ / fichero).read_bytes().decode("utf-8").count(viejo)
        if n != 1:
            return f"texto viejo encontrado {n} veces en {fichero}"
    return None


def ejecutar(m: Mutante, carpeta: pathlib.Path) -> tuple[str, str]:
    invalido = _validar(m)
    if invalido:
        return "INVALIDO", invalido
    rutas = sorted({f for f, _, _ in m.cambios})
    originales = {f: (RAIZ / f).read_bytes() for f in rutas}
    diario = {"mutante": m.ident, "inicio": dt.datetime.now().isoformat(timespec="seconds"),
              "ficheros": [{"fichero": f, "sha256": _sha(b), "original_b64": base64.b64encode(b).decode("ascii")} for f, b in originales.items()]}
    _escribir_durable(JOURNAL, json.dumps(diario).encode("utf-8"))       # journal ANTES del primer byte mutado
    try:
        textos = {f: b.decode("utf-8") for f, b in originales.items()}
        for f, viejo, nuevo in m.cambios:
            textos[f] = textos[f].replace(viejo, nuevo, 1)
        for f in rutas:
            _escribir_durable(RAIZ / f, textos[f].encode("utf-8"))
        datos = _jest(m.tests, carpeta / "jest" / f"{m.ident}.json")
    finally:
        for f, b in originales.items():
            _escribir_durable(RAIZ / f, b)
            if _sha((RAIZ / f).read_bytes()) != _sha(b):
                raise SystemExit(f"ABORTADO: restauracion fallida en {f}; el journal {JOURNAL} se conserva")
        JOURNAL.unlink()
    return _clasificar(datos, m.tests)


def main(argv: list[str]) -> int:
    carpeta = SALIDA_DEF / f"cliente_{dt.datetime.now():%Y%m%d-%H%M%S}"
    if argv[:1] == ["--salida"]:
        carpeta, argv = pathlib.Path(argv[1]), argv[2:]
    _recuperar_si_aborto_previo()
    seleccion = [m for m in MUTANTES if not argv or m.ident in argv]
    carpeta.mkdir(parents=True, exist_ok=True)
    veredictos = carpeta / "veredictos.jsonl"
    cabecera = subprocess.run(["git", "rev-parse", "HEAD"], cwd=RAIZ, capture_output=True, text=True).stdout.strip()
    arbol = _estado_arbol()
    a_ejecutar = [m for m in seleccion if m.clase in ("EJECUTAR", "EQUIVALENTE")]
    malos = [f"{m.ident}: {r}" for m in a_ejecutar if (r := _validar(m))]
    if malos:
        print("\n".join(malos))
        raise SystemExit("ABORTADO: texto viejo con 0 o mas de 1 apariciones; no se muta nada.")
    control = tuple(dict.fromkeys(x for m in a_ejecutar for x in m.tests))
    datos = _jest(control, carpeta / "jest" / "_control.json")
    veredicto, detalle = _clasificar(datos, control)
    if veredicto != "VIVO":
        print(detalle)
        raise SystemExit(f"ABORTADO: el control sin mutacion no esta verde ({veredicto}).")
    print(f"CONTROL VERDE ({detalle}); HEAD {cabecera}", flush=True)
    with open(veredictos, "a", encoding="utf-8") as f:
        f.write(json.dumps({"id": "_CONTROL", "veredicto": "VERDE", "detalle": detalle, "head": cabecera,
                            "arbol_mobile": arbol.splitlines()}, ensure_ascii=False) + "\n")
    cuenta: dict[str, int] = {}
    for m in seleccion:
        if m.clase in ("EJECUTAR", "EQUIVALENTE"):
            v, det = ejecutar(m, carpeta)
            if m.clase == "EQUIVALENTE":
                v, det = ("EQUIVALENTE" if v == "VIVO" else f"EQUIVALENTE_REFUTADO_{v}"), f"{det} · {m.nota}"
        else:
            v, det = m.clase, m.nota
        cuenta[v] = cuenta.get(v, 0) + 1
        registro = {"id": m.ident, "invariante": m.invariante, "clase": m.clase, "veredicto": v, "detalle": det,
                    "ficheros": sorted({c[0] for c in m.cambios}), "tests": [f"{f}::{n}" for f, n in m.tests], "nota": m.nota}
        with open(veredictos, "a", encoding="utf-8") as f:
            f.write(json.dumps(registro, ensure_ascii=False) + "\n")
        print(f"  {m.ident:9}  {v:18}  {m.invariante}", flush=True)
    if _estado_arbol() != arbol:
        raise SystemExit("ABORTADO: el estado de mobile/ cambio durante la tirada.")
    print("RESULTADO:", json.dumps(cuenta, ensure_ascii=False))
    vivos = [k for k in cuenta if k in ("VIVO", "INVALIDO", "MUERTO_SIN_CAUSA") or k.startswith("EQUIVALENTE_REFUTADO")]
    return 1 if vivos else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
