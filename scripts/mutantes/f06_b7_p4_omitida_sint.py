#!/usr/bin/env python3
# ============================================================
# GAPTO MOBILE 2027
# Fichero: f06_b7_p4_omitida_sint.py
# Ruta: scripts/mutantes/f06_b7_p4_omitida_sint.py
# Descripcion: F06 Tanda I · B7 · P4 como FRONTERA SINTETICA (decision 14n-3; dictamen 37 AJ-C37-03; mandato S-1214b
#   adenda 1 §4). Mutantes de la cuota OMITIDA en el detalle: una mutacion (al menos) por invariante:
#     (a) CTA de pago indebido · (b) «Cubierta» indebida · (c) acciones genericas · (d) OMITIDA tratada como ABIERTA.
#   No duplica motores: IMPORTA scripts/mutantes/f06_uxf_c1_servidor.py (grupo `servidor`, oraculos de
#   tests/api/test_408) y scripts/mutantes/f06_uxf_c1_cliente.py (grupo `cliente`, oraculos de
#   mobile/__tests__/saud1_b7_p4_omitida_sint.test.tsx) y les pasa SU catalogo y SU journal. Los motores importados no se
#   modifican: sustitucion de texto exacto con una sola aparicion, journal durable FUERA del repo antes de mutar,
#   restauracion verificada por SHA-256, control sin mutacion verde, MUERTO solo por comportamiento.
# Uso (desde la raiz del repo):
#   python scripts/mutantes/f06_b7_p4_omitida_sint.py servidor --salida DIR [--solo ID ...]
#       (tests/api: GAPTO_TEST_DATABASE_URL postgresql:// en loopback a una base DESECHABLE; SOLO bajo el cerrojo AD-05,
#        que toma quien invoca; nunca con el laboratorio del iPhone en uso)
#   python scripts/mutantes/f06_b7_p4_omitida_sint.py cliente --salida DIR [ID ...]
# Version: 0.1.0 (F06 Tanda I · B7 · P4 sintetica; decision 14n-3)
# ============================================================
from __future__ import annotations

import importlib.util
import pathlib
import sys

RAIZ = pathlib.Path(__file__).resolve().parents[2]
EVID = pathlib.Path("C:/DEV/evidencia_b7_p4_sint/mut")


def _cargar(nombre: str, fichero: str):
    spec = importlib.util.spec_from_file_location(nombre, RAIZ / "scripts" / "mutantes" / fichero)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod            # dataclasses necesita el modulo registrado
    spec.loader.exec_module(mod)
    return mod


T408 = "tests/api/test_408_saud1_b7_p4_omitida_sint.py::"
BOTON = "backend/app/hipotecas/boton_cuota.py"
LECT = "backend/app/previsiones/lecturas.py"

D = "mobile/src/domain/cuota_detalle.ts"
PD = "mobile/src/screens/PrevisionDetalleScreen.tsx"
TP4 = "__tests__/saud1_b7_p4_omitida_sint.test.tsx"


def catalogo_servidor(motor):
    M = motor.Mutante
    return (
        M("M-P4S-01", "(a) CTA indebido: boton_cuota deja de tratar la OMITIDA como terminal (se evalua como ABIERTA)",
          BOTON, '    if estado_prevision != "ABIERTA":\n', '    if estado_prevision not in ("ABIERTA", "OMITIDA"):\n',
          (T408 + "test_p4s_cta_omitida_sin_pago_aunque_sea_la_primera_no_realizada",
           T408 + "test_p4s_cubierta_omitida_sin_realidad_ni_vinculos"), "[p4s-"),
        M("M-P4S-03", "(c) acciones genericas: la OMITIDA deja de recibir el apagado de cuota (PREVISION_DE_CUOTA)",
          LECT, "    if de_cuota:\n", '    if de_cuota and fila["estado"] != "OMITIDA":\n',
          (T408 + "test_p4s_genericas_apagadas_con_prevision_de_cuota",), "[p4s-genericas]"),
        M("M-P4S-04", "(d) OMITIDA como ABIERTA: Pendientes e Inicio listan tambien las OMITIDA",
          LECT, "WHERE p.estado = 'ABIERTA' AND th.codigo = ANY(%s)\"",
          "WHERE p.estado IN ('ABIERTA', 'OMITIDA') AND th.codigo = ANY(%s)\"",
          (T408 + "test_p4s_abierta_la_omitida_no_es_pendiente",), "[p4s-abierta]"),
    )


def catalogo_cliente(motor):
    M = motor.Mutante
    return (
        M("M-P4C-01", "(a) CTA indebido: ctaCuota ofrece el boton (atenuado o no) en la OMITIDA",
          ((D, "  if (cuotaTerminal(d)) return null;\n", "  if (cuotaTerminal(d) && d.estado !== 'OMITIDA') return null;\n"),),
          ((TP4, "[p4-cta]"),)),
        M("M-P4C-02", "(b) «Cubierta» indebida: estadoCuota pinta «Cubierta» en la OMITIDA",
          ((D, "  if (d.estado === 'REALIZADA') return realidadActiva(d) ? ESTADO_CUBIERTA : ESTADO_PAGADA_SIN_PAGO;\n",
            "  if (d.estado === 'OMITIDA') return ESTADO_CUBIERTA;\n"
            "  if (d.estado === 'REALIZADA') return realidadActiva(d) ? ESTADO_CUBIERTA : ESTADO_PAGADA_SIN_PAGO;\n"),),
          ((TP4, "[p4-cubierta]"),)),
        M("M-P4C-03", "(c) acciones genericas: el detalle no trata la OMITIDA como cuota y pinta las acciones ordinarias",
          ((PD, "  const deCuota = clasificarDetalle(d) === 'CUOTA';\n",
            "  const deCuota = clasificarDetalle(d) === 'CUOTA' && d.estado !== 'OMITIDA';\n"),),
          ((TP4, "[p4-genericas]"),)),
        M("M-P4C-04", "(d) OMITIDA como ABIERTA: cuotaTerminal excluye la OMITIDA",
          ((D, "export const cuotaTerminal = (d: Pick<DetallePrevision, 'estado'>): boolean => d.estado !== 'ABIERTA';",
            "export const cuotaTerminal = (d: Pick<DetallePrevision, 'estado'>): boolean => d.estado !== 'ABIERTA' && d.estado !== 'OMITIDA';"),),
          ((TP4, "[p4-abierta]"),)),
    )


def main(argv: list[str]) -> int:
    if not argv or argv[0] not in ("servidor", "cliente"):
        print("Uso: f06_b7_p4_omitida_sint.py servidor|cliente --salida DIR [...]")
        return 2
    grupo, resto = argv[0], argv[1:]
    if grupo == "servidor":
        motor = _cargar("motor_uxf_c1_servidor", "f06_uxf_c1_servidor.py")
        motor.CATALOGO = catalogo_servidor(motor)
        motor.NO_EJECUTABLES = {}
        motor.JOURNAL = EVID / "_journal_servidor.json"
        motor.JOURNAL.parent.mkdir(parents=True, exist_ok=True)
        sys.argv = [sys.argv[0], *resto]
        return motor.main()
    motor = _cargar("motor_uxf_c1_cliente", "f06_uxf_c1_cliente.py")
    motor.MUTANTES = catalogo_cliente(motor)
    motor.JOURNAL = EVID / "_journal_cliente.json"
    motor.SALIDA_DEF = EVID
    motor.JOURNAL.parent.mkdir(parents=True, exist_ok=True)
    return motor.main(resto)


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
