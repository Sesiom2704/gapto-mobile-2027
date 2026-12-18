#!/usr/bin/env python3
# ============================================================
# GAPTO MOBILE 2027
# Fichero: f06_uxf_c1_saud1_f2_cliente.py
# Ruta: scripts/mutantes/f06_uxf_c1_saud1_f2_cliente.py
# Descripcion: S-AUD-1 F2 · B7 (UXF C1) · decision 13p-1. Mutantes NUEVOS del CLIENTE para los ajustes (a), (b) y (c).
#   No duplica el motor: IMPORTA scripts/mutantes/f06_uxf_c1_cliente.py (sustitucion de texto exacto con una sola
#   aparicion, journal durable fuera del repo ANTES de mutar, restauracion verificada por SHA-256, control sin mutacion
#   verde, MUERTO solo por comportamiento) y le pasa SU catalogo, SU journal y SU carpeta de salida. El motor importado
#   no se modifica.
#   Discriminantes: Jest de mobile/__tests__/saud1_b7_f2_ajustes.test.tsx y saud1_b7_stop19_frontera.test.tsx.
# Uso:
#   python scripts/mutantes/f06_uxf_c1_saud1_f2_cliente.py --salida DIR [M-F2-A1 ...]
#   (journal: GAPTO_SAUD1_F2_JOURNAL; por defecto C:/DEV/evidencia_saud1/B7/f2/mut/_journal_f2_cliente.json)
# Version: 0.1.0 (S-AUD-1 F2 · B7 · decision 13p-1)
# Version: 0.2.0 (S-AUD-1 F2 · B7 · decision 13q-3): M-F2-Q1..Q5 (bloqueo D14 servido por L-HIP; discriminante
#   mobile/__tests__/saud1_b7_f2_bloqueo.test.tsx).
# Version: 0.3.0 (S-AUD-1 cierre por delta · B7 · decisiones 14a-1 y 14a-2): M-F3-P1..P3 (`ofrecePagoCuota` solo lee
#   `pago_admitido` del servidor; discriminantes mobile/__tests__/saud1_b7_f3_pago_admitido.test.tsx y
#   hipoteca_dominio «exposición»). Journal por defecto en evidencia_saud1/B7/f3/mut. Los mutantes anteriores no cambian.
# ============================================================
from __future__ import annotations

import importlib.util
import os
import pathlib
import sys

RAIZ = pathlib.Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location("motor_uxf_c1_cliente", RAIZ / "scripts" / "mutantes" / "f06_uxf_c1_cliente.py")
motor = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = motor            # dataclasses necesita el modulo registrado
_spec.loader.exec_module(motor)
Mutante = motor.Mutante

D = "mobile/src/domain/cuota_detalle.ts"
PP = "mobile/src/screens/PagarCuotaScreen.tsx"
TA = "__tests__/saud1_b7_f2_ajustes.test.tsx"
TF = "__tests__/saud1_b7_stop19_frontera.test.tsx"
TB = "__tests__/saud1_b7_f2_bloqueo.test.tsx"
H = "mobile/src/domain/hipoteca.ts"
PC = "mobile/src/screens/HipotecaCuadroScreen.tsx"
TP = "__tests__/saud1_b7_f3_pago_admitido.test.tsx"
TDOM = "__tests__/hipoteca_dominio.test.ts"
_LINEA_PA = "  expuesto && h.proxima_cuota !== null && h.proxima_cuota.pago_admitido === true;\n"

_NO_ENVIO = "      return { tipo: 'NO_ENVIADO_LOCAL', causa: CODIGO_SESION_NO_VIGENTE };\n"

MUTANTES = (
    # ------------------------------------------------------------------ (a) rechazo local != rechazo del servidor
    Mutante("M-F2-A1", "(a) el no envio local vuelve a ser un RECHAZADO con el texto de MOTIVO_SIN_IDENTIDAD (estado de e287e70)",
            ((D, _NO_ENVIO, "      return { tipo: 'RECHAZADO', codigo: CODIGO_SESION_NO_VIGENTE, mensaje: TEXTO_NO_SE_PUEDE_ABRIR };\n"),),
            ((TF, "PF-19-03"), (TA, "[a-tipo]"), (TA, "[a-pantalla]"))),
    Mutante("M-F2-A2", "(a) PagarCuotaScreen no distingue el no envio local: lo lleva por la via de los rechazos del servidor",
            ((PP, "    if (r.tipo === 'NO_ENVIADO_LOCAL') return setAviso({ tipo: 'AVISO', texto: TEXTO_PAGO_NO_ENVIADO_LOCAL });\n", ""),),
            ((TA, "[a-pantalla]"),)),
    Mutante("M-F2-A3", "(a) el texto local es el de un motivo del servidor (MOTIVO_SIN_IDENTIDAD)",
            ((D, "export const TEXTO_PAGO_NO_ENVIADO_LOCAL = 'No se ha enviado nada: este pago ya no está abierto en la app. Vuelve a la cuota y ábrelo de nuevo.';",
              "export const TEXTO_PAGO_NO_ENVIADO_LOCAL = 'No se puede abrir el pago de esta cuota ahora.';"),),
            ((TF, "PF-19-03"), (TA, "[a-texto]"))),
    Mutante("M-F2-A4", "(a) el envoltorio decide localmente tambien con la sesion ABIERTA (sustituye al servidor)",
            ((D, "    if (s.estado !== 'ABIERTA' || financiacionId !== s.financiacion_id || numero !== s.numero_cuota) {",
              "    if (true) {"),),
            ((TA, "[a-servidor]"), (TF, "PF-19-04"))),
    Mutante("M-F2-A5", "(a) PagarCuotaScreen muestra el no envio local como un rechazo del servidor (texto de CUOTA_NO_PENDIENTE)",
            ((PP, "    if (r.tipo === 'NO_ENVIADO_LOCAL') return setAviso({ tipo: 'AVISO', texto: TEXTO_PAGO_NO_ENVIADO_LOCAL });\n",
              "    if (r.tipo === 'NO_ENVIADO_LOCAL') return setAviso({ tipo: 'AVISO', texto: textoErrorHipoteca('CUOTA_NO_PENDIENTE') ?? '' });\n"),),
            ((TA, "[a-pantalla]"), (TF, "PF-19-03"))),
    # ------------------------------------------------------------------ (b) hecho_id = intencion_id como contrato
    Mutante("M-F2-B1", "(b) el envoltorio DEDUCE el hecho de la intencion en lugar de leer el `hecho_id` del servidor",
            ((D, "hecho_id: r.datos.hecho_id ?? null });", "hecho_id: payload.intencion_id });"),),
            ((TA, "[b-envoltorio]"), (TA, "[b-contrato]"))),
    Mutante("M-F2-B2", "(b) acreditaExito sin el contrato `hecho_id = intencion`",
            ((D, "  if (ok.hecho_id !== ok.intencion) return false;\n", ""),),
            ((TA, "[b-contrato]"), (TA, "[c-campo]"))),
    # ------------------------------------------------------------------ (c) solo campos del servidor
    Mutante("M-F2-C1", "(c) acreditaExito concluye el exito con el OK sin el estado releido del servidor",
            ((D, "  if (d.id !== s.prevision_id || d.estado !== 'REALIZADA') return false;\n", "  if (d.id !== s.prevision_id) return false;\n"),),
            ((TA, "[c-campo]"),)),
    Mutante("M-F2-C2", "(c) acreditaExito ignora `estado_derivado` del servidor",
            ((D, "  if (d.estado_derivado !== null) return false;\n", ""),),
            ((TA, "[c-campo]"),)),
    Mutante("M-F2-C3", "(c) acreditaExito ignora el `cuota_ref` releido del servidor",
            ((D, "  return ref !== null && ref.financiacion_id === s.financiacion_id && ref.numero_cuota === s.numero_cuota && ref.vencimiento_cuota === s.vencimiento_cuota;\n",
              "  return true;\n"),),
            ((TA, "[c-campo]"),)),
    Mutante("M-F2-C4", "(c) acreditaExito acepta cualquier vinculo (no el del hecho que dio el servidor)",
            ((D, "  if (!d.vinculos.some((v) => v.hecho_id === ok.hecho_id)) return false;\n", "  if (d.vinculos.length === 0) return false;\n"),),
            ((TA, "[c-campo]"), (TA, "[b-contrato]"))),
    # ------------------------------------------------------------------ 13q-3 bloqueo D14 servido por L-HIP
    Mutante("M-F2-Q1", "(13q-3) ofrecePagoCuota ignora el bloqueo del servidor",
            ((H, "export const ofrecePagoCuota = (h: Hipoteca, expuesto: boolean): boolean => bloqueoDe(h.proxima_cuota) === null &&\n",
              "export const ofrecePagoCuota = (h: Hipoteca, expuesto: boolean): boolean =>\n"),),
            ((TB, "[q-regla]"), (TB, "[q-cuadro]"), (TB, "[q-alternativa]"))),
    Mutante("M-F2-Q2", "(13q-3) el cliente no lee `bloqueada_por`",
            ((H, "export const bloqueoDe = (q: CuotaHipoteca | null): number | null => q?.bloqueada_por ?? null;",
              "export const bloqueoDe = (q: CuotaHipoteca | null): number | null => (q ? null : null);"),),
            ((TB, "[q-regla]"), (TB, "[q-cuadro]"), (TB, "[q-alternativa]"))),
    Mutante("M-F2-Q3", "(13q-3) las filas del cuadro no marcan el bloqueo",
            ((PC, " bloqueadaPor={bloqueoDe(q)} />", " />"),),
            ((TB, "[q-cuadro]"),)),
    Mutante("M-F2-Q4", "(13q-3) el cuadro no explica por que no ofrece el pago",
            ((PC, "{hip.proxima_cuota && bloqueoDe(hip.proxima_cuota) !== null ? (", "{false ? ("),),
            ((TB, "[q-cuadro]"),)),
    Mutante("M-F2-Q5", "(13q-3) senala otra cuota como bloqueante",
            ((H, "`Bloqueada por la cuota ${n}`", "`Bloqueada por la cuota ${n + 1}`"),),
            ((TB, "[q-regla]"), (TB, "[q-cuadro]"))),
    # ------------------------------------------------------------------ 14a-1 / 14a-2 `pago_admitido` servido por L-HIP
    Mutante("M-F3-P1", "(14a-2) ofrecePagoCuota ignora `pago_admitido` del servidor",
            ((H, _LINEA_PA, "  expuesto && h.proxima_cuota !== null;\n"),),
            ((TP, "[p-solo-lee]"), (TP, "[p-ausente]"), (TP, "[p-cuadro-no-admitida]"), (TP, "[b1-alternativa]"), (TDOM, "exposición"))),
    Mutante("M-F3-P2", "(14a-2) el cliente vuelve a evaluar su propia regla (ACTIVA && !deuda_indeterminada)",
            ((H, _LINEA_PA, "  expuesto && h.proxima_cuota !== null && h.proxima_cuota.pago_admitido === true && h.estado === 'ACTIVA' && !h.deuda_indeterminada;\n"),),
            ((TP, "[p-solo-lee]"), (TP, "[p-cuadro-admitida]"), (TP, "[b1-alternativa]"))),
    Mutante("M-F3-P3", "(14a-2) `pago_admitido` ausente se toma como admitido (no fail-closed)",
            ((H, _LINEA_PA, "  expuesto && h.proxima_cuota !== null && h.proxima_cuota.pago_admitido !== false;\n"),),
            ((TP, "[p-solo-lee]"), (TP, "[p-ausente]"), (TP, "[b1-alternativa]"))),
)


def main(argv: list[str]) -> int:
    motor.JOURNAL = pathlib.Path(os.environ.get("GAPTO_SAUD1_F2_JOURNAL", "C:/DEV/evidencia_saud1/B7/f3/mut/_journal_f2_cliente.json"))
    motor.SALIDA_DEF = pathlib.Path("C:/DEV/evidencia_saud1/B7/f3/mut")
    motor.MUTANTES = MUTANTES
    return motor.main(argv)


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
