# ============================================================
# GAPTO MOBILE 2027
# Fichero: test_320_l06_huella_op8.py
# Ruta: tests/api/test_320_l06_huella_op8.py
# Descripcion: F06 T5 · E5 op 8 minima · L-06-T5, FIJACION POR HUELLA (DICTAMEN_T5_E5_OP8_L06_v1.3, AJ-L06V13-02/03;
#   regla de corte aceptada por Moisés el 29-11 a las 19:13 y aplicada el 29-11 a las 20:33). Guarda de IDENTIDAD DE
#   FUENTE de los 3 modulos nominales de la op 8, que son la condicion de sus excepciones nominales en test_281
#   (SIN_GASTO), test_299 (OP8_MODULOS) y test_308 (OP8_FICHEROS):
#   - inventario nominal CERRADO de 3 rutas; para cada una, SHA-256 de los bytes y blob git de f312b9f, ESCRITOS A
#     MANO (no se recalculan ni se comparan consigo mismos: el test calcula la huella de los bytes actuales y la
#     compara con las constantes);
#   - politica de bytes: lectura BINARIA, sin CR (LF exacto); el checkout byte a byte lo garantiza .gitattributes
#     (-text para las 3 rutas);
#   - rechazo si falta un fichero, si cambia un solo byte o si aparece un modulo `*fianza*.py` no inventariado en el
#     paquete app.contratos (un modulo nuevo sigue ademas bajo las guardas ordinarias de 299/308);
#   - discriminacion: los 12 FN de la v1.3 y sus 4 refuerzos, FN-V13-01 y FN-V13-02 del dictamen v1.3 y un mutante
#     en cada uno de los otros dos modulos fallan por IDENTIDAD DISTINTA; control positivo con los bytes originales.
#   NO certifica el comportamiento de las dependencias ni el runtime (R-L06V13-04): toda modificacion de un modulo
#   nominal exige revision y actualizacion EXPLICITA de su constante; prohibido autorefrescarla.
#   Sin base de datos.
# Version: 0.1.0 (F06 T5 · E5 op 8 minima; L-06-T5 fijacion por huella, ficha FICHA_L06_T5_HUELLA_v1.0)
# Version: 0.2.0 (F06 0912L tanda A · A4 · I2, DEF-01; ENMIENDA OP8 I2 v0.4 §2 «L-06: se repite sobre las fuentes finales»):
#   ACTUALIZACION EXPLICITA y revisada de la constante de fianza.py (0.1.0 -> 0.2.0: solo `ficha()`, condicion
#   `inicio_ok` y motivo FECHA_FUERA_DE_CONTRATO, y la cabecera). L-06 repetido sobre los bytes finales: 281/299/308
#   verdes con la fuente nueva; los 23 FN y refuerzos siguen aplicando y fallan por identidad; fianza_identidad.py y
#   dto_fianza.py sin cambios. Evidencia: evidencia_0912L/A4/l06_repetido. Pendiente de verificacion de la revisora.
# ============================================================
from __future__ import annotations

import hashlib
import pathlib

import pytest

RAIZ = pathlib.Path(__file__).resolve().parents[2]
PAQUETE = RAIZ / "backend" / "app" / "contratos"
#: Inventario nominal CERRADO: ruta -> (SHA-256 de los bytes, blob git) en f312b9f1148d09b51b8c781237a432d0d6419f91
#: (fianza.py: bytes de la 0.2.0 con DEF-01, rama ta-a4-fianzas).
#: Valores escritos a mano y revisados (DICTAMEN_T5_E5_OP8_L06_v1.3 §Q3). Cambiar un modulo exige cambiar aqui su
#: constante en un cambio revisado.
HUELLAS_OP8: dict[str, tuple[str, str]] = {
    "backend/app/contratos/fianza.py": (
        "f61d0911789d799d20654427f159d091f44f02722369b74b2a6ed744d8535205", "dd3405266ae8d62549ae70bf17cfd33ee6c40454"),
    "backend/app/contratos/fianza_identidad.py": (
        "978719bf579100d53558db77204620a611f6ea66bb07cbc05432d650e7aac7e5", "f3453f1286a68e10df8a3038a3e560b4d23de52d"),
    "backend/app/contratos/dto_fianza.py": (
        "af2dc680229c5fd7e313a863f08d76aa97b905884207d055d4fc87e46a5cd66d", "c9758e907a74f6122129b9ef264f0caf1e5d790b"),
}
#: Patron de los modulos de la op 8 en el paquete: cualquiera que no este en HUELLAS_OP8 se rechaza.
PATRON_OP8 = "*fianza*.py"


def blob_git(datos: bytes) -> str:
    """Identificador de blob de git de unos bytes (sha1 de "blob <n>\\0" + bytes)."""
    return hashlib.sha1(b"blob %d\0" % len(datos) + datos).hexdigest()


def verificar_identidad(fuentes: dict[str, bytes | None], presentes: set[str]) -> list[str]:
    """Violaciones de identidad. `fuentes`: ruta -> bytes (None = ausente); `presentes`: rutas del patron en el paquete."""
    v: list[str] = []
    for ruta, (sha_esperado, blob_esperado) in HUELLAS_OP8.items():
        datos = fuentes.get(ruta)
        if datos is None:
            v.append(f"falta el modulo nominal {ruta}")
            continue
        if b"\r" in datos:
            v.append(f"{ruta}: contiene CR (politica de bytes: LF exacto)")
        if hashlib.sha256(datos).hexdigest() != sha_esperado:
            v.append(f"{ruta}: identidad distinta (SHA-256)")
        if blob_git(datos) != blob_esperado:
            v.append(f"{ruta}: identidad distinta (blob git)")
    for ruta in sorted(presentes - set(HUELLAS_OP8)):
        v.append(f"modulo de la op 8 no inventariado: {ruta}")
    return v


def fuentes_reales() -> dict[str, bytes | None]:
    return {r: ((RAIZ / r).read_bytes() if (RAIZ / r).is_file() else None) for r in HUELLAS_OP8}


def presentes_reales() -> set[str]:
    return {p.relative_to(RAIZ).as_posix() for p in PAQUETE.glob(PATRON_OP8)}


def _mutar(ruta: str, viejo: str | None, nuevo: str) -> dict[str, bytes | None]:
    """Copia EN MEMORIA de los bytes reales con `ruta` mutada (sustitucion exacta y unica, o anexo)."""
    f = fuentes_reales()
    texto = f[ruta].decode("utf-8")
    if viejo is None:
        texto = texto + "\n" + nuevo
    else:
        assert texto.count(viejo) == 1, (ruta, viejo[:60])
        texto = texto.replace(viejo, nuevo)
    f[ruta] = texto.encode("utf-8")
    return f


#: (id, origen, ruta, viejo | None = anexo, nuevo): todos deben fallar por IDENTIDAD DISTINTA.
DISCRIMINANTES = [
    ('281_fn03_op_religado_en_ejecutar', 'FN v1.3 (281)', 'backend/app/contratos/fianza.py',
     '    motivo_f05 = motivo_cuenta(sesion, peticion.cuenta_id, PERMISO[op]',
     '    op = fi.OP_D\n    motivo_f05 = motivo_cuenta(sesion, peticion.cuenta_id, PERMISO[op]'),
    ('281_fn03_op_religado_en_rechazo_cuenta', 'FN v1.3 (281)', 'backend/app/contratos/fianza.py',
     '    if motivo_f05 == SIN_CAPACIDAD:\n',
     '    op = fi.OP_V\n    if motivo_f05 == SIN_CAPACIDAD:\n'),
    ('281_fn04_permiso_reanotado', 'FN v1.3 (281)', 'backend/app/contratos/fianza.py',
     'PERMISO = {fi.OP_R: "INGRESO", fi.OP_D: "GASTO", fi.OP_V: "INGRESO"}\n',
     'PERMISO = {fi.OP_R: "INGRESO", fi.OP_D: "GASTO", fi.OP_V: "INGRESO"}\nPERMISO: dict = {}\n'),
    ('281_fn04_permiso_sombreado_local', 'FN v1.3 (281)', 'backend/app/contratos/fianza.py',
     None,
     'def _otra():\n    PERMISO = {}\n    return None\n'),
    ('281_fn05_constructor_receptor_ajeno', 'FN v1.3 (281)', 'backend/app/contratos/fianza.py',
     '    hecho = DatosCreacionHecho(',
     '    hecho = otro.DatosCreacionHecho('),
    ('281_fn05_constructor_religado', 'FN v1.3 (281)', 'backend/app/contratos/fianza.py',
     None,
     'DatosAltaPosicion = dict\n'),
    ('281_fn04_escritura_en_el_mapping', 'refuerzo v1.3 (281)', 'backend/app/contratos/fianza.py',
     None,
     "def _otra():\n    PERMISO[fi.OP_V] = 'GASTO'\n"),
    ('281_fn04_metodo_del_mapping', 'refuerzo v1.3 (281)', 'backend/app/contratos/fianza.py',
     None,
     "def _otra():\n    PERMISO.update({fi.OP_V: 'GASTO'})\n"),
    ('299_308_fn01_alias_repetido_misma_sentencia', 'FN v1.3 (299 y 308; mismo fragmento)', 'backend/app/contratos/fianza.py',
     None,
     'from app.repositories import correcciones_repository as h, compuesto_repository as h\nh.tomar_advisory_raiz()\n'),
    ('299_308_fn02_builtin_cualificado', 'FN v1.3 (299 y 308; mismo fragmento)', 'backend/app/contratos/fianza.py',
     None,
     "import builtins\n\n\ndef _otra(sesion):\n    f = builtins.getattr(sesion, 'uno')\n    return f('DELETE FROM gapto.cuentas')\n"),
    ('299_308_fn02_getattr_builtin_con_alias', 'FN v1.3 (299 y 308; mismo fragmento)', 'backend/app/contratos/fianza.py',
     None,
     "from builtins import getattr as g\n\n\ndef _otra(sesion):\n    f = g(sesion, 'uno')\n    return f('DELETE FROM gapto.cuentas')\n"),
    ('299_308_fn02_extraccion_de_getattr', 'refuerzo v1.3 (299 y 308)', 'backend/app/contratos/fianza.py',
     None,
     "def _otra(sesion):\n    g = getattr\n    f = g(sesion, 'uno')\n    return f('DELETE FROM gapto.cuentas')\n"),
    ('fn_v13_01_getattribute', 'FN-V13-01 (dictamen v1.3 §1.2)', 'backend/app/contratos/fianza.py',
     '    motivo_f05 = motivo_cuenta(sesion, peticion.cuenta_id, PERMISO[op], peticion.fecha, bloquear=True)\n',
     '    consulta = sesion.__getattribute__("uno")\n    consulta("SELECT 1")\n    motivo_f05 = motivo_cuenta(sesion, peticion.cuenta_id, PERMISO[op], peticion.fecha, bloquear=True)\n'),
    ('fn_v13_02_claves_permiso', 'FN-V13-02 (dictamen v1.3 §1.2)', 'backend/app/contratos/fianza.py',
     'PERMISO = {fi.OP_R: "INGRESO", fi.OP_D: "GASTO", fi.OP_V: "INGRESO"}\n',
     'class _Claves:\n    OP_R = fi.OP_D\n    OP_D = fi.OP_R\n    OP_V = fi.OP_V\n\n\nPERMISO = {_Claves.OP_R: "INGRESO", _Claves.OP_D: "GASTO", _Claves.OP_V: "INGRESO"}\n'),
    ('fianza_identidad_sentencia_cambiada', 'v1.2 aj02 (308) sobre fianza_identidad', 'backend/app/contratos/fianza_identidad.py',
     '"SELECT current_setting(\'gapto.owner_user_id\')::uuid"',
     '"SELECT c.owner_user_id FROM gapto.contratos c LIMIT 1"'),
    ('dto_fianza_importacion_estrella', 'v1.2 aj01 (299) sobre dto_fianza', 'backend/app/contratos/dto_fianza.py',
     None,
     'from app.comun.fecha_funcional import *\n'),
]


def test_identidad_de_los_bytes_reales():
    """Control positivo: los bytes del arbol son los aprobados (y no hay modulos de la op 8 no inventariados)."""
    assert verificar_identidad(fuentes_reales(), presentes_reales()) == []


def test_constantes_escritas_a_mano_y_bien_formadas():
    assert len(HUELLAS_OP8) == 3
    for sha, blob in HUELLAS_OP8.values():
        assert len(sha) == 64 and len(blob) == 40 and all(c in "0123456789abcdef" for c in sha + blob)


@pytest.mark.parametrize("caso", DISCRIMINANTES, ids=[c[0] for c in DISCRIMINANTES])
def test_discriminante_falla_por_identidad_distinta(caso):
    _id, _origen, ruta, viejo, nuevo = caso
    violaciones = verificar_identidad(_mutar(ruta, viejo, nuevo), presentes_reales())
    assert f"{ruta}: identidad distinta (SHA-256)" in violaciones, violaciones
    assert f"{ruta}: identidad distinta (blob git)" in violaciones, violaciones


@pytest.mark.parametrize("ruta", sorted(HUELLAS_OP8))
def test_ausencia_de_un_modulo_nominal(ruta):
    f = fuentes_reales()
    f[ruta] = None
    assert f"falta el modulo nominal {ruta}" in verificar_identidad(f, presentes_reales())


def test_modulo_nuevo_de_la_op8_en_el_paquete():
    v = verificar_identidad(fuentes_reales(), presentes_reales() | {"backend/app/contratos/fianza_extra.py"})
    assert "modulo de la op 8 no inventariado: backend/app/contratos/fianza_extra.py" in v


def test_finales_de_linea_crlf_rechazados():
    f = fuentes_reales()
    ruta = "backend/app/contratos/dto_fianza.py"
    f[ruta] = f[ruta].replace(b"\n", b"\r\n")
    v = verificar_identidad(f, presentes_reales())
    assert f"{ruta}: contiene CR (politica de bytes: LF exacto)" in v and f"{ruta}: identidad distinta (SHA-256)" in v


def test_excepciones_nominales_ligadas_a_esta_guarda():
    """Las excepciones de 281/299/308 nombran exactamente estas 3 rutas y remiten a esta guarda."""
    api = pathlib.Path(__file__).resolve().parent
    t281 = (api / "test_281_f06_t2_cat_viv_inventario.py").read_text(encoding="utf-8")
    t299 = (api / "test_299_f06_02_03_guarda_no_composicion_renta.py").read_text(encoding="utf-8")
    t308 = (api / "test_308_f06_02_03_inventario_op21_y_ordenes.py").read_text(encoding="utf-8")
    assert '("contratos/fianza.py", "ejecutar")' in t281 and "test_320_l06_huella_op8" in t281
    assert ('OP8_MODULOS = frozenset({"app.contratos.fianza", "app.contratos.fianza_identidad", "app.contratos.dto_fianza"})'
            in t299 and "test_320" in t299)
    assert 'OP8_FICHEROS = frozenset({"fianza", "fianza_identidad", "dto_fianza"})' in t308 and "test_320" in t308
