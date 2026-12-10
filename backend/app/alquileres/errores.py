# ============================================================
# GAPTO MOBILE 2027
# Fichero: errores.py
# Ruta: backend/app/alquileres/errores.py
# Descripcion: Codigos de rechazo de los writers de renta de F06-04a y su traduccion HTTP (contrato F06-04 E2 §4, §5 y
#   §7; nombres «propuestos» del contrato y, donde se indica, propuestas de Code en M2). Mensajes en espanol para la
#   persona usuaria; sin datos internos. Los rechazos de categoria (RN-14) se traducen con el mapa de categorias.
# Version: 0.9.0 (F06 0912L A1, contrato tanda A v0.2.2 §A1.3; E2 §5 04b; N1A §3.5; AD2 §1-§3; dictamen §2.3 IPC-01..11):
#   codigos de la revision de la renta (W8 aplicar, W9 no aplicar, W10 rectificar una NO_APLICADA). R-A1-07:
#   REVISION_APLICADA_NO_RECTIFICABLE (nombre propuesto por el contrato, «a confirmar en el mandato»).
# Version: 0.8.0 (F06-04a M3, mandato 0e9c3045…, contrato v0.4 §3 E-M3-01): CUENTA_SIN_CAPACIDAD (409, «Esa cuenta no
#   puede recibir cobros.») SOLO para una cuenta propia cuya causa es SIN_CAPACIDAD (alineado con F05); ajena o
#   inexistente sigue siendo CUENTA_DESCONOCIDA. CUENTA_REPARTO_DISTINTO y REPARTO_PERIODO_DISTINTO llevan `detalle`
#   con los dos repartos y sus fechas (E-M3-02).
# Version: 0.7.0 (F06-04a M2-R1, mandato be1f2f4e…; AJ-M2C-06, decision 05c §4): COBRO_SIN_PARTICIPACION_PROPIA (409):
#   W3 sobre una vivienda en la que el usuario no participa en el periodo de la renta (DE_OTROS) queda fuera de 04a.
#   0.6.0 (F06-04a M2-R1, mandato be1f2f4e…; AJ-M2C-05, DICTAMEN_CIERRE_F06-04a_M2 P5.2; decision 05b):
#   PRORROGA_FIN_15_PENDIENTE pasa a PRORROGA_FIN_15_NO_ADMITIDO (comportamiento DEFINITIVO, no provisional), 409,
#   «La prórroga debe terminar el último día del mes. No se ha guardado nada.».
#   0.5.0 (F06-04a M2 W5, enmienda RN-02 b43fa0c7…): codigos de W5 (PRORROGA_FIN_NO_POSTERIOR,
#   PRORROGA_FIN_15_PENDIENTE -duda D-M2-W5-01-, PRORROGA_NO_CLASIFICABLE -AJ-4: alcance adicional o ambiguo-).
# Version: 0.4.0 (F06-04a M2 B8/B7, mandato 56f7f138…; T5 op 6 (d); A2-05; AJ-1): codigos de W6 y del lock de
#   periodo (CONTRATO_PERIODO_CERRADO, TERMINACION_*, FIN_REAL_FUTURO, CONFIRMACION_REQUERIDA).
#   0.3.0 (F06-04a M2 B4, mandato 56f7f138…): MOTIVO_AUSENTE de W4 (R-12: motivo obligatorio en las dos
#   ramas del perdon).
#   0.2.0 (F06-04a M2 B3, mandato 56f7f138…): codigos de W2/W3 (T5 op 1 (d) y op 2 (d); contrato E2 §4 R-08,
#   R-09). IMPORTE_SUPERA_PENDIENTE es un CodigoError del motor (se comprueba bajo el lock de la prevision, en OP-17).
#   0.1.0 (F06-04a M2 B1)
# ============================================================

from __future__ import annotations

from typing import Any

# ------------------------------------------------------------------ W1 (contrato §4 R-01..R-06b, §5 W1)
RENTA_YA_EXISTE = "RENTA_YA_EXISTE"
FIN_DE_CONTRATO_REQUERIDO = "FIN_DE_CONTRATO_REQUERIDO"
FIN_PREVISTO_NO_ADMITIDO = "FIN_PREVISTO_NO_ADMITIDO"
IDENTIDAD_REUTILIZADA = "IDENTIDAD_REUTILIZADA_CON_OTRA_INTENCION"
AGREGADO_NO_ENCONTRADO = "AGREGADO_NO_ENCONTRADO"
CONTRATO_NO_VIGENTE = "CONTRATO_NO_VIGENTE"
ENTRADA_INVALIDA = "ENTRADA_INVALIDA"
#: Propuestas de Code (M2 B1; dudas D-M2-B1-03/04 del handoff):
MARCA_ALQUILER_REQUERIDA = "MARCA_ALQUILER_REQUERIDA"        # primera renta sin categoria de alquileres confirmada
CATEGORIA_FUERA_DE_RAMA = "CATEGORIA_FUERA_DE_RAMA_ALQUILER"  # la categoria de la renta no es de la rama ALQUILER
MEDIO_MES_SIN_PROPUESTA = "MEDIO_MES_SIN_PROPUESTA"          # renta / 2 no cabe en dos decimales (O-REN-20)
INICIO_NO_ADMITIDO = "INICIO_NO_ADMITIDO"                    # primer mes generado con inicio distinto de 1 o 15

# ------------------------------------------------------------------ W2/W3 (contrato §4 R-07..R-10b, §5 W2/W3)
CUENTA_REPARTO_DISTINTO = "CUENTA_REPARTO_DISTINTO"                # T5 op 1 (d); stash c1327303 (D-7q-02 a)
REPARTO_PERIODO_DISTINTO = "REPARTO_PERIODO_DISTINTO"              # T5 op 1 (d), D-7q-38 a (propuesta de Code)
TITULARIDAD_NO_DETERMINADA = "TITULARIDAD_NO_DETERMINADA"          # CONS §2
OBLIGACION_COTITULAR_REQUERIDA = "OBLIGACION_COTITULAR_REQUERIDA"  # T5 op 2 (d) (propuesta de Code)
COBRO_SIN_PARTICIPACION_PROPIA = "COBRO_SIN_PARTICIPACION_PROPIA"  # W3 con participacion propia 0 % (05c §4)
CUENTA_DESCONOCIDA = "CUENTA_DESCONOCIDA"                          # cuenta ajena o no elegible (salvo SIN_CAPACIDAD)
CUENTA_SIN_CAPACIDAD = "CUENTA_SIN_CAPACIDAD"                      # E-M3-01: cuenta propia sin capacidad de ingreso
FECHA_FUTURA = "FECHA_FUTURA"
# ------------------------------------------------------------------ W4 (contrato §4 R-12, §5 W4)
MOTIVO_AUSENTE = "MOTIVO_AUSENTE"
# ------------------------------------------------------------------ W5/W6 (T5 op 6 (d); A2-05; AJ-1)
CONTRATO_PERIODO_CERRADO = "CONTRATO_PERIODO_CERRADO"
TERMINACION_CON_COBROS_POSTERIORES = "TERMINACION_CON_COBROS_POSTERIORES"
TERMINACION_MES_CONGELADO = "TERMINACION_MES_CONGELADO"
TERMINACION_CON_VERSION_FUTURA = "TERMINACION_CON_VERSION_FUTURA"
TERMINACION_NO_CLASIFICABLE = "TERMINACION_NO_CLASIFICABLE"     # A2-05: sin clasificacion inequivoca, rechazo seguro
FIN_REAL_FUTURO = "FIN_REAL_FUTURO"
CONFIRMACION_REQUERIDA = "CONFIRMACION_REQUERIDA"               # REN A10c: confirmacion expresa
PRORROGA_FIN_NO_POSTERIOR = "PRORROGA_FIN_NO_POSTERIOR"         # W5: el nuevo ultimo dia no amplia el contrato
PRORROGA_FIN_15_NO_ADMITIDO = "PRORROGA_FIN_15_NO_ADMITIDO"     # W5: el nuevo fin no puede ser el dia 15 (05b)
PRORROGA_NO_CLASIFICABLE = "PRORROGA_NO_CLASIFICABLE"           # W5 (AJ-4): alcance adicional o estado ambiguo
# --- W8/W9/W10 (04b) ----------------------------------------------------------------------------------------
REVISION_YA_REGISTRADA = "REVISION_YA_REGISTRADA"                    # ya hay revision vigente de ese aniversario
REVISION_SIN_CLAUSULA = "REVISION_SIN_CLAUSULA"                      # sin clausula vigente de revision (o NINGUNA)
REVISION_CON_VERSION_FUTURA = "REVISION_CON_VERSION_FUTURA"          # R-A1-03 / R-A1-02 (d)
REVISION_VERSION_NO_ABIERTA = "REVISION_VERSION_NO_ABIERTA"          # R-A1-03: la version a cerrar ya no esta abierta
REVISION_FUERA_DE_VIGENCIA = "REVISION_FUERA_DE_VIGENCIA"            # R-A1-02 (c)(e): la fecha efectiva no cabe
REVISION_SIN_FECHA_ADMISIBLE = "REVISION_SIN_FECHA_ADMISIBLE"        # R-A1-02: ningun mes abierto en el plazo
REVISION_HORIZONTE_CERRADO = "REVISION_HORIZONTE_CERRADO"            # R-A1-02 (a)(b): mes cerrado en el horizonte
REVISION_CON_COBROS_EN_HORIZONTE = "REVISION_CON_COBROS_EN_HORIZONTE"  # R-A1-02 (f): realidad activa desde rige_desde
REVISION_MEDIO_MES_SIN_CONFIRMAR = "REVISION_MEDIO_MES_SIN_CONFIRMAR"  # AD2 §3: importe acordado sin confirmar
REVISION_NO_RECALCULABLE = "REVISION_NO_RECALCULABLE"                # R-A1-04: algo queda sin recalcular -> nada
REVISION_SIN_SUBIDA = "REVISION_SIN_SUBIDA"                          # rectificar a APLICADA con indice <= 0
REVISION_APLICADA_NO_RECTIFICABLE = "REVISION_APLICADA_NO_RECTIFICABLE"  # R-A1-07 (O-REN-25g)
REVISION_NO_VIGENTE = "REVISION_NO_VIGENTE"                          # la revision a rectificar ya esta rectificada
PORCENTAJE_DISTINTO_DE_LA_CLAUSULA = "PORCENTAJE_DISTINTO_DE_LA_CLAUSULA"  # % fijo: manda el de la clausula
IMPORTE_FUERA_DE_RANGO = "IMPORTE_FUERA_DE_RANGO"                    # AD2 §1.5: no cabe en numeric(14,2)
TOPE_ANIVERSARIOS_DISTINTOS = "TOPE_ANIVERSARIOS_DISTINTOS"          # N1A §3.5.3
TOPE_CAMBIADO = "TOPE_CAMBIADO"                                      # O-A23: el grupo cambio bajo los locks
TOPE_RECEPTOR_NO_ELEGIBLE = "TOPE_RECEPTOR_NO_ELEGIBLE"              # R-A1-02 (g), AD2 §1.4
TOPE_IMPORTE_EXCEDIDO = "TOPE_IMPORTE_EXCEDIDO"                      # O-A24: edicion por encima del tope o del total
REVISION_TOPE_EXIGE_INDICE = "REVISION_TOPE_EXIGE_INDICE"            # el grupo con tope se revisa por indice

_HTTP: dict[str, tuple[int, str]] = {
    RENTA_YA_EXISTE: (409, "Este contrato ya tiene renta. No se ha guardado nada."),
    FIN_DE_CONTRATO_REQUERIDO: (422, "Indica el último día previsto del contrato para poder calcular los cobros."),
    FIN_PREVISTO_NO_ADMITIDO: (422, "El último día previsto tiene que ser fin de mes o el día 15."),
    IDENTIDAD_REUTILIZADA: (409, "Este registro ya existe con otros datos. No se ha guardado nada nuevo."),
    AGREGADO_NO_ENCONTRADO: (404, "No encontrado."),
    CONTRATO_NO_VIGENTE: (409, "La renta solo se da de alta en un contrato firmado y sin terminar."),
    ENTRADA_INVALIDA: (422, "Revisa los datos."),
    MARCA_ALQUILER_REQUERIDA: (409, "Antes hay que elegir la categoría de los alquileres. No se ha guardado nada."),
    CATEGORIA_FUERA_DE_RAMA: (422, "La categoría de la renta tiene que estar dentro de la de alquileres."),
    MEDIO_MES_SIN_PROPUESTA: (422, "La mitad de la renta no cabe en céntimos: indica el importe del medio mes."),
    CUENTA_REPARTO_DISTINTO: (422, "La cuenta no tiene el mismo reparto que la vivienda en la fecha del cobro. No se "
                                   "ha guardado nada."),
    REPARTO_PERIODO_DISTINTO: (422, "El reparto de la vivienda en el mes de esta renta no es el de la cuenta. Cóbrala "
                                    "en una cuenta solo tuya. No se ha guardado nada."),
    TITULARIDAD_NO_DETERMINADA: (422, "No consta de quién es la vivienda en esas fechas. No se ha guardado nada."),
    COBRO_SIN_PARTICIPACION_PROPIA: (409, "No eres propietario de esta vivienda en el periodo de esta renta, así que "
                                          "no se puede registrar su cobro. No se ha guardado nada."),
    OBLIGACION_COTITULAR_REQUERIDA: (422, "Falta indicar lo que debes a cada copropietario por su parte, o el importe "
                                          "no es el de su parte. No se ha guardado nada."),
    CUENTA_DESCONOCIDA: (422, "Esa cuenta no puede recibir este cobro. No se ha guardado nada."),
    CUENTA_SIN_CAPACIDAD: (409, "Esa cuenta no puede recibir cobros."),
    MOTIVO_AUSENTE: (422, "Escribe el motivo. No se ha guardado nada."),
    FECHA_FUTURA: (422, "La fecha del cobro no puede ser posterior a hoy."),
    INICIO_NO_ADMITIDO: (422, "El contrato tiene que empezar el día 1 o el día 15 para calcular el primer cobro."),
    CONTRATO_PERIODO_CERRADO: (409, "Algún mes afectado ya está cerrado. No se ha guardado nada."),
    TERMINACION_CON_COBROS_POSTERIORES: (409, "Hay cobros registrados después de esa fecha. No se ha terminado el "
                                              "contrato."),
    TERMINACION_MES_CONGELADO: (409, "Un mes afectado ya tiene un cobro y no se puede ajustar: cóbralo o perdónalo "
                                     "antes. No se ha terminado el contrato."),
    TERMINACION_CON_VERSION_FUTURA: (409, "La renta tiene un cambio programado después de esa fecha. No se ha "
                                          "terminado el contrato."),
    TERMINACION_NO_CLASIFICABLE: (409, "No se puede terminar así: revisa los cobros de la renta. No se ha guardado "
                                       "nada."),
    FIN_REAL_FUTURO: (422, "La fecha de fin no puede ser posterior a hoy."),
    CONFIRMACION_REQUERIDA: (422, "Confirma que quieres terminar el contrato."),
    PRORROGA_FIN_NO_POSTERIOR: (422, "El nuevo último día tiene que ser de un mes posterior al actual. No se ha "
                                     "guardado nada."),
    PRORROGA_FIN_15_NO_ADMITIDO: (409, "La prórroga debe terminar el último día del mes. No se ha guardado nada."),
    PRORROGA_NO_CLASIFICABLE: (409, "No se puede prorrogar así: revisa los cobros del último mes. No se ha guardado "
                                    "nada."),
    REVISION_YA_REGISTRADA: (409, "Ya está registrada la revisión de ese año. Si hay un error, rectifícala. No se ha "
                                  "guardado nada."),
    REVISION_SIN_CLAUSULA: (422, "El contrato no indica cómo se revisa la renta. Indícalo antes de revisarla."),
    REVISION_CON_VERSION_FUTURA: (409, "La renta ya tiene un cambio programado. No se ha guardado nada."),
    REVISION_VERSION_NO_ABIERTA: (409, "La renta actual ya no está abierta. No se ha guardado nada."),
    REVISION_FUERA_DE_VIGENCIA: (409, "La nueva renta empezaría cuando el contrato ya no está vigente. No se ha guardado "
                                      "nada."),
    REVISION_SIN_FECHA_ADMISIBLE: (409, "No hay ningún mes abierto en el que pueda empezar la nueva renta. No se ha "
                                        "guardado nada."),
    REVISION_HORIZONTE_CERRADO: (409, "Algún mes al que afectaría la nueva renta ya está cerrado. No se ha guardado "
                                      "nada."),
    REVISION_CON_COBROS_EN_HORIZONTE: (409, "Ya hay cobros registrados desde la fecha de la nueva renta. No se ha "
                                            "guardado nada."),
    REVISION_MEDIO_MES_SIN_CONFIRMAR: (422, "Hay un medio mes con un importe acordado: confirma su importe con la nueva "
                                            "renta. No se ha guardado nada."),
    REVISION_NO_RECALCULABLE: (409, "Algún cobro previsto no se puede recalcular. No se ha guardado nada."),
    REVISION_SIN_SUBIDA: (422, "Con ese índice la renta no sube: no hay nada que aplicar. No se ha guardado nada."),
    REVISION_APLICADA_NO_RECTIFICABLE: (409, "Esa revisión ya se aplicó y todavía no se puede corregir desde la app. No "
                                             "se ha guardado nada."),
    REVISION_NO_VIGENTE: (409, "Esa revisión ya se corrigió antes. No se ha guardado nada."),
    PORCENTAJE_DISTINTO_DE_LA_CLAUSULA: (422, "El porcentaje no es el del contrato. No se ha guardado nada."),
    IMPORTE_FUERA_DE_RANGO: (422, "El importe es demasiado grande. No se ha guardado nada."),
    TOPE_ANIVERSARIOS_DISTINTOS: (409, "La vivienda y el contrato que recibe la diferencia no se revisan el mismo día. "
                                       "No se ha guardado nada."),
    TOPE_CAMBIADO: (409, "El tope de la renta ha cambiado mientras revisabas. Vuelve a empezar. No se ha guardado nada."),
    TOPE_RECEPTOR_NO_ELEGIBLE: (409, "El contrato que recibe la diferencia ya no puede recibirla. No se ha guardado "
                                     "nada."),
    TOPE_IMPORTE_EXCEDIDO: (422, "Ese importe supera el tope o el total revisado. No se ha guardado nada."),
    REVISION_TOPE_EXIGE_INDICE: (422, "Una renta con tope se revisa con el índice. No se ha guardado nada."),
}


def rechazo_http(codigo: str, detalle: dict[str, Any] | None = None) -> tuple[int, dict[str, Any]]:
    status, mensaje = _HTTP[codigo]
    cuerpo: dict[str, Any] = {"codigo": codigo, "mensaje": mensaje, "reintentable": False}
    if detalle:
        cuerpo["detalle"] = detalle
    return status, cuerpo


def conocido(codigo: str) -> bool:
    return codigo in _HTTP
