# =====================================================# GAPTO MOBILE 2027
# Fichero: errores.py
# Ruta: backend/app/contratos/errores.py
# Descripcion: Familia de errores de contratos, servicios y terceros (F06-02/03;
#   contrato v1.1 §1.4 y §1.5, PC-CON-05, D-A-06). Mapa PROPIO (patron
#   _RECHAZOS_PROPIEDAD): codigo -> (HTTP, mensaje) con `detalle` y `motivo`.
#   Traduccion de violaciones fisicas por IDENTIDAD de la constraint
#   (nombre exacto + SQLSTATE) o por la FIRMA de la funcion del trigger en
#   `diag.context` (nunca por el texto localizable; R-LOCALE).
#   POLITICA DE EXCLUSION (AJ-COMP-04): toda constraint que no figura en
#   MAPA_FISICO NO se traduce; `traducir_fisico` devuelve None y el error sale
#   como 500 generico registrado (sin codigo de dominio ficticio).
#   C-31 CERRADO (decision de Moises del 19-11; contrato v1.2 §1.5, bbceffda…): el trigger
#   `no_ciclo` ya no existe; el vigente es trg_clasificaciones_tercero__aciclica
#   (P0001) y se traduce por la firma de gapto.fn_check_jerarquia_aciclica(),
#   como en categorias/servicio.py.
# Version: 0.1.0 (F06 T3-F06 Bloque 3, paso 3)
# Version: 0.2.0 (F06-04a M2 B1; contrato F06-04 E2 §5 GC (c-3), O-REN-33): FIN_PREVISTO_CON_RENTA (409, nombre
#   propuesto en el contrato): con renta, `fecha_fin_prevista` solo cambia por la prorroga (W5) o la terminacion (W6).
# Version: 0.2.1 (F06 0912L A1; contrato tanda A v0.2.2 §A1.2.4, E2 O-REN-25e, R-04b-03): PORCENTAJE_FIJO_NO_POSITIVO
#   (422): una clausula de % fijo con porcentaje <= 0; traduce tambien la CHECK nueva de 0357.
# Version: 0.3.0 (F06 0912K CAT-CLAS, contrato v0.1 S-02/S-07 y v0.2 S-10): CLASIFICACION_TIENE_DESCENDIENTES_ACTIVOS,
#   CLASIFICACION_ANCESTRO_INACTIVO y CLASIFICACION_PRINCIPAL_NO_ELEGIBLE (409, codigos fijados por el contrato).
# Version: 0.4.0 (F06 0912K2 CAT-CLAS, contrato v0.3 D-01): INTENCION_RAMA_INCONSISTENTE (409): ancla RAMA duplicada o
#   corrupta, o modificaciones de la intencion que no cuadran con ella; rechazo tipado sin elegir ninguna (STOP).
# Version: 0.5.0 (F06 1217r2 INTEG2): integra 0.2.1 (B1-P2) con 0.3.0 y 0.4.0 (B5A); sin cambio de codigo.
# Version: 0.2.0-OP8 [numeración de la rama t6-t5-e5-op8; integrada en la 0.3.0] (F06 T5 E5 op 8 minima, parte B, B2): mapa PROPIO de la fianza (RECHAZOS_FIANZA y
#   `rechazo_http_fianza`; CONTRATO_E5_OP8_MIN v0.2.3 §6.4 y PE-V023-06: TERCERO_NO_DISPONIBLE con texto
#   valido tambien para el organismo). Los codigos y textos existentes no cambian.
# Version: 0.3.0 (F06 0912L tanda A · A4, rama ta-a4-fianzas, mandato 7c343d8b…; contrato §A4.1 bis): integra la op 8 v1
#   (t5-op8-hmap01 @ ac821b5) sobre 49b7048; historiales unidos, sin otro cambio que la unión.
# Version: 0.6.0 (F06 1217t B4 [F06-27]; rebase de cand/1217i-b4 sobre main 202f333 + C1B): une las historias de main y de la rama B4 (op 8 fianza); sin otro cambio que la union.
# ============================================================

from __future__ import annotations

import re
from typing import Any

import psycopg

# ---------------------------------------------------------------- codigos
AGREGADO_NO_ENCONTRADO = "AGREGADO_NO_ENCONTRADO"
VERSION_DESFASADA = "VERSION_DESFASADA"
IDENTIDAD_REUTILIZADA = "IDENTIDAD_REUTILIZADA_CON_OTRA_INTENCION"
ENTRADA_INVALIDA = "ENTRADA_INVALIDA"
TERCERO_NO_DISPONIBLE = "TERCERO_NO_DISPONIBLE"
PARTICIPANTE_DUPLICADO = "PARTICIPANTE_DUPLICADO"
FECHA_ANTERIOR_INICIO = "FECHA_ANTERIOR_INICIO"
FIN_PREVISTO_CON_RENTA = "FIN_PREVISTO_CON_RENTA"  # F06-04a GC (c-3)
MOTIVO_AUSENTE = "MOTIVO_AUSENTE"
CAMPO_INMUTABLE = "CAMPO_INMUTABLE"
NO_PERMITIDA_EN_ESTADO = "OPERACION_NO_PERMITIDA_EN_ESTADO"
ACTOR_DESCONOCIDO = "ACTOR_DESCONOCIDO"
HABITACION_REQUERIDA = "HABITACION_REQUERIDA"
HABITACION_NO_ADMITIDA = "HABITACION_NO_ADMITIDA"
HABITACION_FUERA_DE_FICHA = "HABITACION_FUERA_DE_FICHA"
HABITACIONES_NO_INDICADAS = "HABITACIONES_NO_INDICADAS"
SOLAPE_CON_CONTRATO_FIRMADO = "SOLAPE_CON_CONTRATO_FIRMADO"
PROPIEDAD_FUERA_DE_PATRIMONIO = "PROPIEDAD_FUERA_DE_PATRIMONIO"
FALTAN_PARTES_PARA_FORMALIZAR = "FALTAN_PARTES_PARA_FORMALIZAR"
PRINCIPAL_REQUERIDO = "PRINCIPAL_REQUERIDO"
INQUILINO_NO_PUEDE_SER_YO = "INQUILINO_NO_PUEDE_SER_YO"
ROL_NO_ADMITIDO_PARA_YO = "ROL_NO_ADMITIDO_PARA_YO"
CONTRATO_SIN_INQUILINO = "CONTRATO_SIN_INQUILINO"
CONTRATO_SIN_ARRENDADOR = "CONTRATO_SIN_ARRENDADOR"
PRINCIPAL_DUPLICADO = "PRINCIPAL_DUPLICADO"
TRATAMIENTO_SOLAPADO = "TRATAMIENTO_SOLAPADO"
SERVICIO_YA_VINCULADO = "SERVICIO_YA_VINCULADO"
CLAUSULA_SOLAPADA = "CLAUSULA_SOLAPADA"
DESDE_IGUAL_A_VERSION_ABIERTA = "DESDE_IGUAL_A_VERSION_ABIERTA"
FECHA_FIN_ANTERIOR_A_VIGENCIA = "FECHA_FIN_ANTERIOR_A_VIGENCIA"
CONTRATO_NO_VIGENTE = "CONTRATO_NO_VIGENTE"
SUCESOR_SOLAPADO = "SUCESOR_SOLAPADO"
FECHA_INICIO_REQUERIDA = "FECHA_INICIO_REQUERIDA"
CLAUSULA_INCOMPLETA = "CLAUSULA_INCOMPLETA"
PORCENTAJE_FIJO_NO_POSITIVO = "PORCENTAJE_FIJO_NO_POSITIVO"  # F06-04b O-REN-25e (DIS-1a)
SERVICIO_NO_VINCULADO_A_PROPIEDAD = "SERVICIO_NO_VINCULADO_A_PROPIEDAD"
ACTOR_NO_ES_INQUILINO = "ACTOR_NO_ES_INQUILINO"
TRATAMIENTO_INCOMPATIBLE = "TRATAMIENTO_INCOMPATIBLE"
SERVICIO_DADO_DE_BAJA = "SERVICIO_DADO_DE_BAJA"
ROL_DESCONOCIDO = "ROL_DESCONOCIDO"
CLASIFICACION_CICLO = "CLASIFICACION_CICLO"
CLASIFICACION_NOMBRE_REPETIDO = "CLASIFICACION_NOMBRE_REPETIDO"
CLASIFICACION_TIENE_DESCENDIENTES_ACTIVOS = "CLASIFICACION_TIENE_DESCENDIENTES_ACTIVOS"
CLASIFICACION_ANCESTRO_INACTIVO = "CLASIFICACION_ANCESTRO_INACTIVO"
CLASIFICACION_PRINCIPAL_NO_ELEGIBLE = "CLASIFICACION_PRINCIPAL_NO_ELEGIBLE"
INTENCION_RAMA_INCONSISTENTE = "INTENCION_RAMA_INCONSISTENTE"
RETIRADA_NO_ADMITIDA = "RETIRADA_NO_ADMITIDA"
RENTA_NO_DISPONIBLE = "RENTA_NO_DISPONIBLE"
HABITACIONES_EN_USO = "HABITACIONES_EN_USO"
TERCERO_NO_ENCONTRADO = "TERCERO_NO_ENCONTRADO"

#: Motivos de OPERACION_NO_PERMITIDA_EN_ESTADO (409).
RENTA_PENDIENTE = "RENTA_PENDIENTE_DE_F06_04"
REGLA_SERVICIO_PENDIENTE = "REGLA_SERVICIO_PENDIENTE_DE_F06_04"

MENSAJE_RENTA_PENDIENTE = ("Este contrato tiene una renta registrada. Para terminarlo hay que cerrar también su "
                           "renta, y eso llegará con la parte de cobros. De momento no se puede terminar.")
MENSAJE_REGLA_SERVICIO = ("Este servicio tiene un pago previsto registrado. Para darlo de baja hay que cerrar ese "
                          "pago previsto, y eso llegará con la parte de cobros.")

#: codigo -> (HTTP, mensaje de usuario). Mensajes propios de la familia (los de titularidad o reparto no valen).
RECHAZOS: dict[str, tuple[int, str]] = {
    AGREGADO_NO_ENCONTRADO: (404, "No encontrado."),
    TERCERO_NO_ENCONTRADO: (404, "No encontrado."),
    VERSION_DESFASADA: (409, "Este dato ha cambiado desde que lo abriste. Vuelve a cargarlo."),
    IDENTIDAD_REUTILIZADA: (409, "Este registro ya existe con otros datos. No se ha guardado nada nuevo."),
    ENTRADA_INVALIDA: (422, "Revisa los datos."),
    TERCERO_NO_DISPONIBLE: (409, "Esa persona o empresa ya no está disponible. Elige otra: no se ha guardado nada."),
    PARTICIPANTE_DUPLICADO: (422, "La misma persona aparece dos veces en el mismo papel del contrato."),
    FECHA_ANTERIOR_INICIO: (422, "La fecha no puede ser anterior al inicio."),
    FIN_PREVISTO_CON_RENTA: (409, "Este contrato tiene renta: el último día solo cambia al prorrogarlo o al terminarlo. "
                                  "No se ha guardado nada."),
    MOTIVO_AUSENTE: (422, "Indica el motivo del cambio."),
    CAMPO_INMUTABLE: (422, "Ese dato no se puede cambiar una vez creado el contrato."),
    NO_PERMITIDA_EN_ESTADO: (409, "No se puede hacer en el estado actual."),
    ACTOR_DESCONOCIDO: (409, "No se ha podido identificar tu perfil. No se ha guardado nada."),
    HABITACION_REQUERIDA: (422, "Indica el número de habitación."),
    HABITACION_NO_ADMITIDA: (422, "Solo un contrato de habitación lleva número de habitación."),
    HABITACION_FUERA_DE_FICHA: (422, "Ese número de habitación es mayor que las habitaciones de la ficha."),
    HABITACIONES_NO_INDICADAS: (422, "La ficha de la propiedad no indica cuántas habitaciones tiene. Complétala primero."),
    SOLAPE_CON_CONTRATO_FIRMADO: (409, "Esa habitación o vivienda ya está alquilada en esas fechas. "
                                       "Solo se puede guardar como borrador."),
    PROPIEDAD_FUERA_DE_PATRIMONIO: (422, "La propiedad ya había salido de tu patrimonio en esa fecha."),
    FALTAN_PARTES_PARA_FORMALIZAR: (422, "Para formalizar hace falta un propietario o gestor y un inquilino principal."),
    PRINCIPAL_REQUERIDO: (422, "Marca quién es el principal."),
    INQUILINO_NO_PUEDE_SER_YO: (422, "Tú no puedes ser inquilino de tu propio contrato."),
    ROL_NO_ADMITIDO_PARA_YO: (422, "Una agencia o un administrador tiene que ser otra persona o empresa, no tú."),
    CONTRATO_SIN_INQUILINO: (409, "Un contrato vigente necesita al menos un inquilino."),
    CONTRATO_SIN_ARRENDADOR: (409, "Un contrato firmado necesita al menos un propietario o gestor."),
    PRINCIPAL_DUPLICADO: (422, "Solo puede haber un principal en cada papel."),
    TRATAMIENTO_SOLAPADO: (409, "Ese servicio ya tiene un tratamiento en esas fechas en este contrato."),
    SERVICIO_YA_VINCULADO: (409, "Ese servicio ya está vinculado a la propiedad en esas fechas."),
    CLAUSULA_SOLAPADA: (409, "Ya hay una cláusula de revisión en esas fechas."),
    DESDE_IGUAL_A_VERSION_ABIERTA: (422, "Esa fecha coincide con la del dato actual: es una corrección, no un cambio."),
    FECHA_FIN_ANTERIOR_A_VIGENCIA: (422, "La fecha de fin no puede ser anterior al inicio de algo que sigue abierto."),
    CONTRATO_NO_VIGENTE: (409, "El contrato no está vigente."),
    SUCESOR_SOLAPADO: (422, "El nuevo contrato tiene que empezar después de que termine el anterior."),
    FECHA_INICIO_REQUERIDA: (422, "Indica la fecha de inicio."),
    CLAUSULA_INCOMPLETA: (422, "Revisa los datos de la cláusula de revisión."),
    PORCENTAJE_FIJO_NO_POSITIVO: (422, "El porcentaje de la revisión tiene que ser mayor que 0."),
    SERVICIO_NO_VINCULADO_A_PROPIEDAD: (422, "Ese servicio no está vinculado a la propiedad del contrato en esa fecha."),
    ACTOR_NO_ES_INQUILINO: (422, "Solo se puede repercutir a un inquilino del contrato."),
    TRATAMIENTO_INCOMPATIBLE: (422, "Revisa el tratamiento del servicio: no puede estar incluido y repercutido a la vez, "
                                    "y el porcentaje tiene que ser coherente con el reparto."),
    SERVICIO_DADO_DE_BAJA: (409, "Ese servicio está dado de baja."),
    ROL_DESCONOCIDO: (422, "Ese papel no existe."),
    CLASIFICACION_CICLO: (422, "Una clasificación no puede colgar de una de sus descendientes."),
    CLASIFICACION_NOMBRE_REPETIDO: (409, "Ya hay una clasificación con ese nombre en ese nivel."),
    CLASIFICACION_TIENE_DESCENDIENTES_ACTIVOS: (409, "Dentro hay clasificaciones activas. Para desactivarla, desactiva también todas sus clasificaciones activas."),
    CLASIFICACION_ANCESTRO_INACTIVO: (409, "Para reactivarla, toda la cadena de grupos de arriba tiene que estar activa. Reactiva antes el grupo."),
    CLASIFICACION_PRINCIPAL_NO_ELEGIBLE: (409, "Esa clasificación no puede ser la principal: tiene que estar asignada y activa, con su grupo activo."),
    INTENCION_RAMA_INCONSISTENTE: (409, "No se puede confirmar esta orden: su registro está duplicado o dañado. No se ha cambiado nada."),
    RETIRADA_NO_ADMITIDA: (409, "En esta versión se puede añadir y editar, pero no quitar."),
    RENTA_NO_DISPONIBLE: (422, "La renta y la fianza llegarán con la parte de cobros. De momento el contrato se crea sin ellas."),
    HABITACIONES_EN_USO: (409, "Hay contratos que usan esas habitaciones. Revisa el número de habitaciones."),
}

_MENSAJE_MOTIVO = {RENTA_PENDIENTE: MENSAJE_RENTA_PENDIENTE, REGLA_SERVICIO_PENDIENTE: MENSAJE_REGLA_SERVICIO}


def rechazo_http(codigo: str, detalle: dict[str, Any] | None = None) -> tuple[int, dict[str, Any]]:
    """(status, cuerpo) de un rechazo. `motivo` sube al primer nivel cuando existe (contrato §1.4)."""
    status, mensaje = RECHAZOS[codigo]
    detalle = detalle or {}
    motivo = detalle.get("motivo") if codigo == NO_PERMITIDA_EN_ESTADO else None
    cuerpo: dict[str, Any] = {"codigo": codigo, "mensaje": _MENSAJE_MOTIVO.get(motivo, mensaje), "reintentable": False}
    if motivo is not None:
        cuerpo["motivo"] = motivo
    if detalle:
        cuerpo["detalle"] = detalle
    return status, cuerpo


# ---------------------------------------------------------------- traduccion fisica (§1.5)
#: constraint -> (SQLSTATE, codigo). SOLO lo que una constraint puede producir de verdad.
MAPA_FISICO: dict[str, tuple[str, str]] = {
    "ex_contrato_participantes__contrato_actor_rol": ("23P01", PARTICIPANTE_DUPLICADO),
    "ex_contrato_participantes__principal_por_rol": ("23P01", PRINCIPAL_DUPLICADO),
    "ex_contrato_servicios__contrato_servicio": ("23P01", TRATAMIENTO_SOLAPADO),
    "ex_propiedad_servicios__propiedad_servicio": ("23P01", SERVICIO_YA_VINCULADO),
    "ex_contrato_revision_renta_versiones__contrato": ("23P01", CLAUSULA_SOLAPADA),
    "ck_contratos__habitacion": ("23514", HABITACION_NO_ADMITIDA),
    "ck_contrato_servicios__repercusion_coherente": ("23514", TRATAMIENTO_INCOMPATIBLE),
    "ck_contrato_participantes__rol": ("23514", ROL_DESCONOCIDO),
    "ck_tercero_roles__rol_codigo": ("23514", ROL_DESCONOCIDO),
    "ck_contrato_servicios__renta_repercutible_excl": ("23514", TRATAMIENTO_INCOMPATIBLE),
    "ck_contrato_servicios__porcentaje": ("23514", TRATAMIENTO_INCOMPATIBLE),
    "ck_contrato_revision_renta_versiones__porcentaje_fijo_exigido": ("23514", CLAUSULA_INCOMPLETA),
    "ck_contrato_revision_renta_versiones__ninguna_sin_parametros": ("23514", CLAUSULA_INCOMPLETA),
    "ck_contrato_revision_renta_versiones__porcentaje_fijo_positivo": ("23514", PORCENTAJE_FIJO_NO_POSITIVO),
    "ck_contratos__fin_prevista_no_anterior": ("23514", FECHA_ANTERIOR_INICIO),
    "ck_contratos__fin_real_no_anterior": ("23514", FECHA_ANTERIOR_INICIO),
    "uq_clasificaciones_tercero__owner_parent_nombre": ("23505", CLASIFICACION_NOMBRE_REPETIDO),
}
#: Funciones de trigger traducibles por su FIRMA (P0001). Fila final de §1.5 (C-31 CERRADO (decision de Moises del 19-11; contrato v1.2 §1.5, bbceffda…)).
FUNCIONES_TRIGGER: dict[str, str] = {"gapto.fn_check_jerarquia_aciclica()": CLASIFICACION_CICLO}
_PATRONES_TRIGGER = tuple(
    (re.compile(r"(?<![\w$.])" + re.escape(firma)), codigo) for firma, codigo in FUNCIONES_TRIGGER.items()
)


def traducir_fisico(exc: psycopg.Error) -> str | None:
    """Codigo de dominio de una violacion fisica del mapa; None = fuera del mapa (error generico, sin disfraz)."""
    diag = exc.diag
    previsto = MAPA_FISICO.get(diag.constraint_name or "")
    if previsto is not None and exc.sqlstate == previsto[0]:
        return previsto[1]
    if exc.sqlstate == "P0001" and diag.context:
        for patron, codigo in _PATRONES_TRIGGER:
            if patron.search(diag.context):
                return codigo
    return None


# ---------------------------------------------------------------- fianza (op 8 minima; MIN v0.2.3 §6.4)
CONTRATO_NO_ENCONTRADO = "CONTRATO_NO_ENCONTRADO"
CONTRATO_ORIGEN_NO_ADMITIDO = "CONTRATO_ORIGEN_NO_ADMITIDO"
CONTRATO_NO_ADMITE_FIANZA = "CONTRATO_NO_ADMITE_FIANZA"
FECHA_FUERA_DE_CONTRATO = "FECHA_FUERA_DE_CONTRATO"
FIANZA_YA_EXISTE = "FIANZA_YA_EXISTE"
FIANZA_INEXISTENTE = "FIANZA_INEXISTENTE"
FIANZA_INCONSISTENTE = "FIANZA_INCONSISTENTE"
DEPOSITO_YA_EXISTE = "DEPOSITO_YA_EXISTE"
DEPOSITO_SUPERA_FIANZA = "DEPOSITO_SUPERA_FIANZA"
DEPOSITO_INEXISTENTE = "DEPOSITO_INEXISTENTE"
DEPOSITO_LIQUIDADO = "DEPOSITO_LIQUIDADO"
RECUPERACION_SUPERA_DEPOSITO = "RECUPERACION_SUPERA_DEPOSITO"
SALDO_INDETERMINADO = "SALDO_INDETERMINADO"
CUENTA_NO_EXCLUSIVA = "CUENTA_NO_EXCLUSIVA"
CUENTA_SIN_REPARTO_ACREDITADO = "CUENTA_SIN_REPARTO_ACREDITADO"
CUENTA_NO_ADMITIDA = "CUENTA_NO_ADMITIDA"
CUENTA_SIN_CAPACIDAD = "CUENTA_SIN_CAPACIDAD"
PROPIEDAD_NO_EXCLUSIVA = "PROPIEDAD_NO_EXCLUSIVA"
TITULARIDAD_CAMBIADA = "TITULARIDAD_CAMBIADA"
CONTINUIDAD_NO_ACREDITADA = "CONTINUIDAD_NO_ACREDITADA"
CONTRAPARTE_NO_VALIDA = "CONTRAPARTE_NO_VALIDA"
FECHA_NO_ADMITIDA = "FECHA_NO_ADMITIDA"
IMPORTE_NO_VALIDO = "IMPORTE_NO_VALIDO"
#: Motivos de CONTRAPARTE_NO_VALIDA, FECHA_NO_ADMITIDA e IMPORTE_NO_VALIDO.
NATURALEZA_ACREEDOR = "NATURALEZA_NO_ADMITIDA_ACREEDOR"
NATURALEZA_ORGANISMO = "NATURALEZA_NO_ADMITIDA_ORGANISMO"
MISMA_CONTRAPARTE = "ORGANISMO_IGUAL_A_ACREEDOR"
FECHA_FUTURA = "FECHA_FUTURA"
ANTERIOR_A_FIANZA = "ANTERIOR_A_LA_FIANZA"
ANTERIOR_AL_DEPOSITO = "ANTERIOR_AL_DEPOSITO"
ANTERIOR_A_ULTIMA_RECUPERACION = "ANTERIOR_A_LA_ULTIMA_RECUPERACION"
IMPORTE_NO_FINITO = "NO_FINITO"
IMPORTE_NO_POSITIVO = "NO_POSITIVO"
IMPORTE_ESCALA = "ESCALA"

_TEXTOS_CUENTA = {
    "NO_ENCONTRADA": "No encontramos esa cuenta. Elige otra.",
    "DESHABILITADA": "Esa cuenta está desactivada. Elige otra.",
    "CERRADA": "Esa cuenta ya estaba cerrada en esa fecha. Elige otra.",
    "LEDGER_POSTERIOR": "Esa cuenta empieza a registrarse después de esa fecha. Elige otra.",
    "MONEDA": "Solo se puede usar una cuenta en euros.",
}
_TEXTOS_ORIGEN = {
    "LEGACY_V3": "Este contrato viene de la versión anterior. Su fianza no se puede registrar aquí todavía.",
    "INCIERTO": "No podemos confirmar el origen de este contrato. Su fianza no se puede registrar aquí todavía.",
}
_TEXTOS_CONTRAPARTE = {
    NATURALEZA_ACREEDOR: "Solo se puede elegir una persona o una empresa.",
    NATURALEZA_ORGANISMO: "El depósito se registra ante un organismo.",
}
_TEXTOS_FECHA = {
    FECHA_FUTURA: "La fecha no puede ser futura.",
    ANTERIOR_A_FIANZA: "El depósito no puede ser anterior a la fianza.",
    ANTERIOR_AL_DEPOSITO: "La recuperación no puede ser anterior al depósito.",
    ANTERIOR_A_ULTIMA_RECUPERACION: "La recuperación no puede ser anterior a la última recuperación registrada.",
}

#: codigo -> (HTTP, texto). Mapa PROPIO de la fianza: TERCERO_NO_DISPONIBLE con texto valido para el organismo.
RECHAZOS_FIANZA: dict[str, tuple[int, str]] = {
    CONTRATO_NO_ENCONTRADO: (404, "No encontramos ese contrato."),
    CONTRATO_ORIGEN_NO_ADMITIDO: (422, _TEXTOS_ORIGEN["INCIERTO"]),
    CONTRATO_NO_ADMITE_FIANZA: (422, "Solo se puede registrar en un contrato vigente."),
    FECHA_FUERA_DE_CONTRATO: (422, "La fecha es anterior al inicio del contrato."),
    FIANZA_YA_EXISTE: (409, "Este contrato ya tiene su fianza."),
    FIANZA_INEXISTENTE: (422, "Este contrato aún no tiene fianza registrada."),
    FIANZA_INCONSISTENTE: (409, "Los datos de esta fianza no cuadran. No se ha registrado nada."),
    DEPOSITO_YA_EXISTE: (409, "Esta fianza ya tiene un depósito registrado."),
    DEPOSITO_SUPERA_FIANZA: (422, "El depósito no puede ser mayor que la fianza."),
    DEPOSITO_INEXISTENTE: (422, "No hay depósito que recuperar."),
    DEPOSITO_LIQUIDADO: (409, "Ya has recuperado todo el depósito."),
    RECUPERACION_SUPERA_DEPOSITO: (422, "La recuperación supera lo pendiente de recuperar del organismo."),
    SALDO_INDETERMINADO: (409, "No se puede calcular lo pendiente. No se ha registrado nada."),
    CUENTA_NO_EXCLUSIVA: (422, "No se ha registrado. Esa cuenta no es solo tuya. Elige una cuenta solo tuya. "
                               "El resto se conserva."),
    CUENTA_SIN_REPARTO_ACREDITADO: (422, "No se ha registrado. Esa cuenta no tiene titulares registrados. "
                                         "Elige otra cuenta."),
    CUENTA_NO_ADMITIDA: (422, "Esa cuenta no se puede usar. Elige otra."),
    CUENTA_SIN_CAPACIDAD: (422, "No se ha registrado. Esa cuenta no admite esta operación. Elige otra cuenta."),
    PROPIEDAD_NO_EXCLUSIVA: (422, "De momento solo se puede registrar la fianza de una vivienda que es solo tuya."),
    TITULARIDAD_CAMBIADA: (422, "La vivienda ha cambiado de titulares desde la fianza. Esto aún no se puede registrar."),
    CONTINUIDAD_NO_ACREDITADA: (422, "No consta quién era titular de la vivienda en todo el periodo. Esto aún no se "
                                     "puede registrar."),
    CONTRAPARTE_NO_VALIDA: (422, "Elige a quién corresponde."),
    TERCERO_NO_DISPONIBLE: (422, "Ese tercero ya no está disponible. Elige otro."),
    FECHA_NO_ADMITIDA: (422, "Revisa la fecha."),
    IMPORTE_NO_VALIDO: (422, "Revisa el importe: tiene que ser mayor que cero y con 4 decimales como mucho."),
    IDENTIDAD_REUTILIZADA: (409, "Este registro ya existe con otros datos. No se ha guardado nada nuevo."),
    VERSION_DESFASADA: (409, "Este dato ha cambiado desde que lo abriste. Vuelve a cargarlo."),
}


def _importe_es(texto: str) -> str:
    return texto.replace(".", ",")


def rechazo_http_fianza(codigo: str, detalle: dict[str, Any] | None = None) -> tuple[int, dict[str, Any]]:
    """(status, cuerpo) de un rechazo de la fianza: codigo, mensaje, reintentable False, motivo y detalle."""
    status, mensaje = RECHAZOS_FIANZA[codigo]
    detalle = dict(detalle or {})
    motivo = detalle.get("motivo")
    if codigo == CONTRATO_ORIGEN_NO_ADMITIDO:
        mensaje = _TEXTOS_ORIGEN.get(motivo, mensaje)
    elif codigo == CONTRAPARTE_NO_VALIDA:
        mensaje = _TEXTOS_CONTRAPARTE.get(motivo, mensaje)
    elif codigo == FECHA_NO_ADMITIDA:
        mensaje = _TEXTOS_FECHA.get(motivo, mensaje)
    elif codigo == CUENTA_NO_ADMITIDA:
        mensaje = _TEXTOS_CUENTA.get(motivo, mensaje)
    elif codigo == DEPOSITO_SUPERA_FIANZA and detalle.get("fianza"):
        mensaje = f"El depósito no puede ser mayor que la fianza ({_importe_es(detalle['fianza'])} €)."
    elif codigo == RECUPERACION_SUPERA_DEPOSITO and detalle.get("pendiente"):
        mensaje = f"Quedan {_importe_es(detalle['pendiente'])} € pendientes de recuperar del organismo."
    elif codigo in (CUENTA_NO_EXCLUSIVA, CUENTA_SIN_REPARTO_ACREDITADO) and detalle.get("cuenta"):
        mensaje = mensaje.replace("Esa cuenta", detalle["cuenta"])
    cuerpo: dict[str, Any] = {"codigo": codigo, "mensaje": mensaje, "reintentable": False}
    if motivo is not None:
        cuerpo["motivo"] = motivo
    if detalle:
        cuerpo["detalle"] = detalle
    return status, cuerpo
