# ============================================================
# GAPTO MOBILE 2027
# Fichero: test_plantilla_suite_d2v433.py
# Ruta: tests/gates/test_plantilla_suite_d2v433.py
# Descripcion: Bateria de D2 v4.3.3 (cola 0912G, mandato dcbe505e…, decision 09s-1 de Moises; cierra R-V432-01): las variables
#   de arranque de bash BASH_ENV, ENV, SHELLOPTS y BASHOPTS heredadas son contaminacion, con el mismo tratamiento que
#   PYTHONPATH/PYTEST_PLUGINS (STOP_ENV_CONTAMINADO, rc 3, sin efectos ni PASS, evidencia con solo nombres). Misma tecnica que
#   test_plantilla_suite_d2v43/431/432.py: la PLANTILLA REAL entera con valores SINTETICOS y TRAMPAS en el PATH (una trampa anotada
#   = la plantilla paso la guarda). Sin base de datos ni destinos reales.
#   - N19 (AJ-P1H-05, tres estados por variable, parametrizado): AUSENTE -> la plantilla sigue y llega al primer efecto;
#     presente VACIA y presente CON VALOR -> STOP_ENV_CONTAMINADO (las prohibidas ya trataban «vacia» como presente: politica
#     «vacias incluidas» de la v0.4.3; aqui se mantiene). Las variables se HEREDAN por el entorno del proceso que lanza el guion
#     (env= de subprocess): asi llegan tambien SHELLOPTS/BASHOPTS, que son readonly dentro de bash. Valores sinteticos y
#     ordinarios: BASH_ENV = fichero sintetico vacio (el bash que lanza la plantilla lo ejecuta), ENV = texto sintetico,
#     SHELLOPTS = las opciones por defecto de bash, BASHOPTS = extglob. N19e: SHELLOPTS en minusculas.
#   - P11 (control positivo): sin ninguna de ellas, la plantilla llega al primer efecto y la evidencia no nombra ninguna.
#   - MUTANTES M-V433-<VAR> (AJ-P1H-05/06, uno por variable): quitar SOLO esa variable de vr__prohibida; lo mata su caso con
#     valor (la guarda real rechaza, el mutante llega a la trampa).
#   El instrumento bajo prueba se elige con GAPTO_D2_RAIZ (por defecto, el de este arbol); contra 777e109 (v4.3.2) los casos
#   VACIA y CON VALOR fallan (la plantilla llega a la trampa) y AUSENTE y P11 pasan.
# Version: 0.1.0 (F06 09-12, cola 0912G, mandato dcbe505e…, decision 09s-1: D2 v4.3.3)
# Version: 0.2.0 (F06 09-12, cola 0912G v1.1, mandato d92fb70a…, dictamen P1h AJ-P1H-05/06): tres estados por variable
#   (ausente, vacia, con valor) heredados por el entorno del proceso y un mutante por variable.
# ============================================================
from __future__ import annotations

import pathlib
import subprocess

import pytest

import test_plantilla_suite_d2v43 as v43
from test_plantilla_suite_d2v43 import BASH, SECRETO, _instrumento_mutado
from test_plantilla_suite_d2v431 import CONTAMINADO, lanzar, rechazo_completo

pytestmark = pytest.mark.skipif(BASH is None, reason="sin bash en PATH")
ARRANQUE = ("BASH_ENV", "ENV", "SHELLOPTS", "BASHOPTS")


def _bash_env_vacio(d: pathlib.Path) -> str:
    d.mkdir(parents=True, exist_ok=True)
    f = d / "bash_env_sintetico.sh"
    f.write_text("", encoding="utf-8", newline="\n")
    return f.as_posix()


def _valor(nombre: str, d: pathlib.Path) -> str:
    return {"BASH_ENV": _bash_env_vacio(d.parent / (d.name + "_aux")), "ENV": SECRETO,
            "SHELLOPTS": "braceexpand:hashall:interactive-comments", "BASHOPTS": "extglob", "shellopts": SECRETO}[nombre]


def lanzar_heredando(d: pathlib.Path, heredadas: dict, **k) -> dict:
    """v431.lanzar con variables HEREDADAS por el entorno del proceso que lanza el guion (no por «export» dentro de bash,
    que no puede fijar SHELLOPTS/BASHOPTS: son readonly)."""
    original = subprocess.run

    def con_entorno(args, *a, **kw):
        if args[:2] == [BASH, "-c"] and "env" in kw:
            kw = {**kw, "env": {**kw["env"], **heredadas}}
        return original(args, *a, **kw)

    subprocess.run = con_entorno
    try:
        return lanzar(d, {}, **k)
    finally:
        subprocess.run = original


def heredar(nombre: str, d: pathlib.Path, estado: str = "valor", **k) -> dict:
    if estado == "ausente":
        return lanzar(d, {}, **k)
    return lanzar_heredando(d, {nombre: "" if estado == "vacia" else _valor(nombre, d)}, **k)


# ---------- N19: tres estados por variable (AJ-P1H-05) ----------
@pytest.mark.parametrize("estado", ["ausente", "vacia", "valor"])
@pytest.mark.parametrize("nombre", ARRANQUE)
def test_n19_variable_de_arranque_por_estado(tmp_path, nombre, estado):
    r = heredar(nombre, tmp_path / "r", estado)
    if estado == "ausente":
        assert v43.paso_la_guarda(r), r
        assert nombre not in r["evidencia"].split("politica:")[0], r["evidencia"]
        return
    rechazo_completo(r, CONTAMINADO, (nombre,))
    assert nombre in r["evidencia"].split("heredadas (decision previa al CONFIG): ")[1].split("\n")[0], r["evidencia"]


def test_n19e_sin_distinguir_mayusculas(tmp_path):
    rechazo_completo(heredar("shellopts", tmp_path / "r"), CONTAMINADO, ("shellopts",))


# ---------- P11: control positivo ----------
def test_p11_sin_variables_de_arranque_llega_al_primer_efecto(tmp_path):
    r = lanzar(tmp_path, {})
    assert v43.paso_la_guarda(r), r
    assert "resultado: ENTORNO_LIMPIO" in r["evidencia"] and "(solo nombres): ninguna" in r["evidencia"], r["evidencia"]


# ---------- mutantes M-V433-<VAR>: uno por variable (AJ-P1H-05/06) ----------
LISTA = "|PYTEST_PLUGINS|BASH_ENV|ENV|SHELLOPTS|BASHOPTS) return 0 ;;"


def _mutante(nombre: str) -> list[tuple[str, str]]:
    resto = "|".join(n for n in ARRANQUE if n != nombre)
    return [(LISTA, f"|PYTEST_PLUGINS|{resto}) return 0 ;;")]


@pytest.mark.parametrize("nombre", ARRANQUE, ids=[f"M-V433-{n}" for n in ARRANQUE])
def test_mutante_v433_por_variable_muere(tmp_path, nombre):
    assert v43.rechazada(heredar(nombre, tmp_path / "r"), CONTAMINADO), "la guarda real no rechaza"
    obtenido = heredar(nombre, tmp_path / "m", plantilla=_instrumento_mutado(tmp_path / "v", "lib", _mutante(nombre)))
    assert not v43.rechazada(obtenido, CONTAMINADO), f"M-V433-{nombre} VIVO: {obtenido}"
    assert "TRAMPA python" in obtenido["trampas"], f"M-V433-{nombre}: el mutante no llega al primer efecto: {obtenido}"
