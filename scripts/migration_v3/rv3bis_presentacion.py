# ============================================================
# GAPTO MOBILE 2027
# Fichero: rv3bis_presentacion.py
# Ruta: scripts/migration_v3/rv3bis_presentacion.py
# Descripcion: RV3-BIS 1217p [F06-91, F06-93] (decision 17p-2, opcion a; base: Project Memory, etapa de saneamiento,
#   «normalizara capitalizacion de presentacion»). Regla de capitalizacion de PRESENTACION que P5-RV3BIS aplica al dataset
#   cuando un valor de texto llega ENTERO en mayusculas desde V3. La fuente V3 (registros_origen_importacion.datos_origen)
#   no se toca nunca: la regla solo actua sobre las columnas de presentacion del dataset de destino.
#   Contrato:
#     - Funcion PURA, determinista e IDEMPOTENTE: f(f(x)) == f(x). No lee ficheros, reloj ni entorno.
#     - Solo actua si el valor tiene al menos dos letras y es integramente mayusculas (v == v.upper()). Un valor con
#       alguna minuscula (ya en estilo 2027, o con capitalizacion significativa) se devuelve IGUAL: no hay
#       transformacion ciega de valores mixtos.
#     - Formato: «Primera mayuscula, resto minusculas» (modo FRASE). El modo PALABRAS (cada palabra con inicial en
#       mayuscula); en la VARIANTE B (17r-2) CAMPOS_MODO_PALABRAS = CAMPOS_PRESENTACION: todos los campos de CAMPOS_PRESENTACION van en modo PALABRAS (B2: sin las columnas de texto libre). Criterio de PARTICULAS (17s): las palabras de union
#       (articulos, preposiciones y conjunciones de la lista) quedan en minuscula salvo la primera palabra del valor; el resto de tokens, con inicial. Sigue sin tocar siglas, bancos y tokens con digitos;
#       un token con guion, barra o apostrofo solo lleva la inicial en su primera racha de letras («San-pedro», «EUR/mes.»).
#     - Excepciones, criterio CONSERVADOR (sin ellas el token pasaria a minusculas):
#         1) tokens (separados por espacios) que contienen algun digito: codigos, numeros de contrato, matriculas,
#            referencias catastrales, fechas, IBAN con digitos, ordinales; se conservan tal cual;
#         2) tokens de EXCEPCIONES: siglas, bancos y marcas con capitalizacion propia, con su forma canonica;
#         3) numerales romanos de la tabla.
#       Un token es una racha de letras: «EUR/MES.» -> «EUR/mes.» (EUR es sigla; MES no).
#     - La primera letra del valor pasa a mayuscula salvo que su token sea una excepcion con forma propia o contenga
#       digitos. No se capitaliza tras el punto (abreviaturas tipo «HIP.» o «PESC.» lo harian incorrectamente).
#     - La ortografia (tildes) se conserva: solo cambia la caja.
#   CAMPOS_PRESENTACION es la lista cerrada de columnas de presentacion. NO se normalizan claves tecnicas ni
#   enumerados (estado, moneda, tipo*, naturaleza, rol*, codigo, clave_desglose, capacidad_codigo...), ni
#   usuarios.nombre, ni las tablas de trazabilidad (fuentes/registros_origen/mapeos).
#   normalizar_dataset(filas) aplica la regla IN SITU sobre un dict {tabla: {id: fila}} y devuelve los agregados por
#   columna (valores cambiados y residuales); falla cerrado ante una colision en las claves unicas de los
#   vocabularios (clasificaciones y categorias por (owner, padre, nombre); etiquetas por lower(nombre)).
# Version: 0.4.0-B2 -- 1217t MAYB2 [F06-91, F06-93] (decision 17t, T-MAYVAR-02): la variante B excluye las columnas de texto libre (notas, observaciones, descripcion; COLUMNAS_TEXTO_LIBRE) de CAMPOS_PRESENTACION: no se tocan; el resto de B queda igual.
# Version: 0.3.0-B -- 1217r2 MAY-B [F06-91, F06-93] (decision 17r-2, VARIANTE B): primera letra de CADA PALABRA en mayuscula en TODOS los campos de presentacion (CAMPOS_MODO_PALABRAS = CAMPOS_PRESENTACION); las palabras de union de PARTICULAS quedan en minuscula salvo la primera palabra del valor (criterio 17s); siglas, bancos y tokens con digitos intactos.
# Version: 0.2.0 -- 1217r MAY-5 [F06-91, F06-93] (decision 17r): CAMPOS_MODO_PALABRAS = terceros.nombre; PARTICULAS en minuscula salvo al inicio; 17s: se anaden a, o, u, por, para, sin.
# Version: 0.1.0 -- 1217p MAY-2 [F06-91, F06-93] (decision 17p-2): version inicial.
# ============================================================
from __future__ import annotations

import re

VERSION = "0.4.0-B2"
VARIANTE = "B2"

# token (en mayusculas, sin tildes ni signos propios) -> forma canonica. Criterio: siglas (1), bancos y marcas
# presentes en la descarga real o habituales en el dominio (2), numerales romanos (3). Ampliar es un cambio de hash.
EXCEPCIONES = {
    # siglas y codigos
    "IBAN": "IBAN", "IBI": "IBI", "IVA": "IVA", "IRPF": "IRPF", "DNI": "DNI", "NIE": "NIE", "NIF": "NIF", "CIF": "CIF",
    "ITV": "ITV", "SL": "SL", "SA": "SA", "SLU": "SLU", "SAU": "SAU", "CB": "CB", "SCP": "SCP",
    "EUR": "EUR", "USD": "USD", "GBP": "GBP", "THB": "THB", "KG": "kg", "KM": "km",
    "TV": "TV", "PC": "PC", "USB": "USB", "LED": "LED", "WC": "WC", "SMS": "SMS", "API": "API", "IA": "IA",
    "HBO": "HBO", "FM": "FM", "DLC": "DLC", "HDR": "HDR", "WEB": "web", "ESIM": "eSIM", "ADSL": "ADSL", "WIFI": "WiFi",
    # bancos y entidades financieras
    "BBVA": "BBVA", "ING": "ING", "BNP": "BNP", "ABANCA": "Abanca", "BANKINTER": "Bankinter", "CAIXABANK": "CaixaBank",
    "IBERCAJA": "Ibercaja", "KUTXABANK": "Kutxabank", "OPENBANK": "Openbank", "UNICAJA": "Unicaja",
    "SANTANDER": "Santander", "SABADELL": "Sabadell", "REVOLUT": "Revolut", "MEDIOLANUM": "Mediolanum",
    "WISE": "Wise", "PAYPAL": "PayPal", "N26": "N26", "BIZUM": "Bizum",
    # numerales romanos
    "II": "II", "III": "III", "IV": "IV",
}

# columnas candidatas (lista cerrada de 17p MAY-1, alcance medido con la descarga real). B2 (17t) excluye las de texto libre.
_CAMPOS_CANDIDATOS = (
    ("paises", "nombre"), ("regiones", "nombre"), ("localidades", "nombre"),
    ("categorias_financieras", "nombre"), ("clasificaciones_tercero", "nombre"),
    ("terceros", "nombre"), ("terceros", "notas"), ("cuentas", "nombre"),
    ("direcciones", "via_nombre"), ("direcciones", "observaciones"),
    ("entidades", "nombre"), ("propiedades", "notas"), ("financiaciones", "notas"),
    ("derechos_obligaciones_financieras", "notas"), ("reglas_financieras", "nombre"),
    ("contratos", "notas"), ("contrato_revision_renta_versiones", "notas"), ("propiedad_valoraciones", "notas"),
    ("servicios", "notas"), ("contextos", "notas"),
    ("hechos_financieros", "concepto"), ("hechos_financieros", "notas"), ("hecho_efectos", "descripcion"),
    ("hecho_relaciones", "notas"), ("movimientos_tesoreria", "descripcion"), ("transferencias", "notas"),
    ("etiquetas", "nombre"), ("magnitudes", "nombre"), ("metricas_definicion", "nombre"),
    ("presupuesto_lineas", "nombre"), ("presupuesto_lineas", "notas"), ("cierres_mensuales", "notas"),
)
# VARIANTE B2 (17t, T-MAYVAR-02): columnas de TEXTO LIBRE (notas, observaciones y descripciones) que NO se tocan: ni la regla de
# frase ni la de palabras. Se justifican con el inventario de 1217r2 (agregados_A_vs_B.json): todas las columnas `notas`, `observaciones` y `descripcion`.
COLUMNAS_TEXTO_LIBRE = (
    ("terceros", "notas"), ("direcciones", "observaciones"), ("propiedades", "notas"), ("financiaciones", "notas"),
    ("derechos_obligaciones_financieras", "notas"), ("contratos", "notas"), ("contrato_revision_renta_versiones", "notas"),
    ("propiedad_valoraciones", "notas"), ("servicios", "notas"), ("contextos", "notas"), ("hechos_financieros", "notas"),
    ("hecho_efectos", "descripcion"), ("hecho_relaciones", "notas"), ("movimientos_tesoreria", "descripcion"),
    ("transferencias", "notas"), ("presupuesto_lineas", "notas"), ("cierres_mensuales", "notas"),
)
CAMPOS_PRESENTACION = tuple(c for c in _CAMPOS_CANDIDATOS if c not in COLUMNAS_TEXTO_LIBRE)
CAMPOS_MODO_PALABRAS: tuple = CAMPOS_PRESENTACION  # VARIANTE B (17r-2): inicial en cada palabra en TODOS los campos de presentacion
# palabras de union que en modo PALABRAS quedan en minuscula salvo al inicio del valor (criterio conservador 17r)
PARTICULAS = frozenset({"de", "del", "la", "las", "el", "los", "y", "e", "o", "u", "a", "al", "en", "con", "por", "para", "sin"})

_LETRAS = re.compile(r"[^\W\d_]+")


class ErrorPresentacion(Exception):
    pass


def _es_entero_mayusculas(v: str) -> bool:
    return sum(1 for c in v if c.isalpha()) >= 2 and v == v.upper()


def _clave_excepcion(racha: str) -> str:
    return racha.upper()


def _token(tok: str, inicial: bool) -> str:
    """Convierte un token (sin espacios). Con digitos se conserva; cada racha de letras es excepcion o minusculas;
    la primera racha lleva inicial en mayuscula si `inicial` y no es excepcion."""
    if any(c.isdigit() for c in tok):
        return tok
    partes, pos, primera = [], 0, True
    for m in _LETRAS.finditer(tok):
        partes.append(tok[pos:m.start()])
        r = m.group(0)
        canon = EXCEPCIONES.get(_clave_excepcion(r))
        if canon is not None:
            partes.append(canon)
        else:
            piece = r.lower()
            partes.append(piece[:1].upper() + piece[1:] if (primera and inicial) else piece)
        primera = False
        pos = m.end()
    partes.append(tok[pos:])
    return "".join(partes)


def capitalizar_presentacion(valor, modo: str = "frase"):
    """Valor de presentacion normalizado; cualquier no-cadena o valor no entero en mayusculas se devuelve IGUAL.
    modo «frase»: solo la primera palabra con inicial; modo «palabras»: todas (solo campos de CAMPOS_MODO_PALABRAS)."""
    if not isinstance(valor, str) or not _es_entero_mayusculas(valor):
        return valor
    salida, inicial = [], True
    for t in re.split(r"(\s+)", valor):
        if not t or t.isspace():
            salida.append(t)
            continue
        salida.append(_token(t, inicial or (modo == "palabras" and t.lower() not in PARTICULAS)))
        if any(c.isalpha() for c in t):
            inicial = False
    return "".join(salida)


def residual_mayusculas(valor) -> bool:
    """True si el valor sigue ENTERO en mayusculas (con al menos dos letras) tras normalizar."""
    return isinstance(valor, str) and _es_entero_mayusculas(valor)


def _justificado(valor: str) -> bool:
    """Un residual solo es admisible si TODOS sus tokens son excepcion, digitos o letra suelta de sigla."""
    for tok in valor.split():
        if any(c.isdigit() for c in tok):
            continue
        rs = _LETRAS.findall(tok)
        if rs and all(_clave_excepcion(r) in EXCEPCIONES and EXCEPCIONES[_clave_excepcion(r)] == r for r in rs):
            continue
        if not rs:
            continue
        return False
    return True


def normalizar_dataset(filas: dict) -> dict:
    """Aplica la regla IN SITU a las columnas de CAMPOS_PRESENTACION de `filas` ({tabla: {id: fila}}).
    Devuelve {"tabla.columna": {"revisados": n, "cambiados": n, "residuales": n, "residuales_no_justificados": n}}.
    Falla cerrado (ErrorPresentacion) ante colision en las claves unicas de vocabulario tras normalizar."""
    resumen = {}
    for tabla, col in CAMPOS_PRESENTACION:
        modo = "palabras" if (tabla, col) in CAMPOS_MODO_PALABRAS else "frase"
        st = {"revisados": 0, "cambiados": 0, "residuales": 0, "residuales_no_justificados": 0}
        for fid in sorted(filas.get(tabla, {})):
            f = filas[tabla][fid]
            v = f.get(col)
            if not isinstance(v, str):
                continue
            st["revisados"] += 1
            n = capitalizar_presentacion(v, modo)
            if n != v:
                f[col] = n
                st["cambiados"] += 1
            if residual_mayusculas(f[col]):
                st["residuales"] += 1
                if not _justificado(f[col]):
                    st["residuales_no_justificados"] += 1
        if st["revisados"]:
            resumen[f"{tabla}.{col}"] = st
    _exigir_sin_colisiones(filas)
    return resumen


def _exigir_sin_colisiones(filas: dict) -> None:
    claves = (("clasificaciones_tercero", lambda f: (f.get("owner_user_id"), f.get("parent_id"), f.get("nombre"))),
              ("categorias_financieras", lambda f: (f.get("owner_user_id"), f.get("parent_id"), f.get("nombre"))),
              ("etiquetas", lambda f: (f.get("owner_user_id"), (f.get("nombre") or "").lower())),
              ("magnitudes", lambda f: (f.get("owner_user_id"), f.get("nombre"))))
    for tabla, k in claves:
        vistas = {}
        for fid in sorted(filas.get(tabla, {})):
            kk = k(filas[tabla][fid])
            if kk in vistas and vistas[kk] != fid:
                raise ErrorPresentacion(f"S10_PRESENTACION_COLISION {tabla}/{fid}")
            vistas[kk] = fid
