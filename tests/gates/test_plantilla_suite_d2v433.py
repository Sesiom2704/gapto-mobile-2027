# ============================================================
# GAPTO MOBILE 2027
# Fichero: test_plantilla_suite_d2v433.py
# Ruta: tests/gates/test_plantilla_suite_d2v433.py
# Descripcion: Bateria de D2 v4.3.3 (cola 0912G, mandato dcbe505e…, decision 09s-1 de Moises; cierra R-V432-01): las variables
#   de arranque de bash BASH_ENV, ENV, SHELLOPTS y BASHOPTS heredadas son contaminacion, con el mismo tratamiento que
#   PYTHONPATH/PYTEST_PLUGINS (STOP_ENV_CONTAMINADO, rc 3, sin efectos ni PASS, evidencia con solo nombres). Misma tecnica que
#   test_plantilla_suite_d2v43/431/432.py: la PLANTILLA REAL entera con valores SINTETICOS y TRAMPAS en el PATH (una trampa anotada
#   = la plantilla paso la guarda). Sin base de datos ni destinos reales.
#   - N19 (una por variable): heredada -> STOP_ENV_CONTAMINADO. SHELLOPTS y BASHOPTS son readonly en bash: el guion de lanzamiento
#     las hereda con «export SHELLOPTS»/«export BASHOPTS» (exporta el valor vigente de su propio bash: opciones validas y
#     ordinarias); BASH_ENV apunta a un fichero sintetico vacio (el bash que lanza la plantilla lo ejecuta); ENV con valor sintetico.
#     N19e: SHELLOPTS en minusculas (sin distinguir mayusculas, como el resto de familias).
#   - P11 (control positivo): sin ellas, la plantilla llega al primer efecto y la evidencia no nombra ninguna.
#   - MUTANTE M-V433 (quita las cuatro de vr__prohibida): lo matan los cuatro casos N19 (cada uno, por separado).
#   El instrumento bajo prueba se elige con GAPTO_D2_RAIZ (por defecto, el de este arbol); contra 777e109 (v4.3.2) los N19 fallan
#   (la plantilla llega a la trampa) y P11 pasa.
# Version: 0.1.0 (F06 09-12, cola 0912G, mandato dcbe505e…, decision 09s-1: D2 v4.3.3)
# ============================================================
from __future__ import annotations

import pathlib

import pytest

import test_plantilla_suite_d2v43 as v43
from test_plantilla_suite_d2v43 import BASH, SECRETO, _instrumento_mutado
from test_plantilla_suite_d2v431 import CONTAMINADO, lanzar, rechazo_completo

pytestmark = pytest.mark.skipif(BASH is None, reason="sin bash en PATH")
ARRANQUE = ("BASH_ENV", "ENV", "SHELLOPTS", "BASHOPTS")


def _bash_env_vacio(d: pathlib.Path) -> str:
    f = d / "bash_env_sintetico.sh"
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text("", encoding="utf-8", newline="\n")
    return f.as_posix()


def heredar(nombre: str, d: pathlib.Path, **k) -> dict:
    """Lanza la plantilla real con la variable de arranque NOMBRE heredada (valor sintetico y ordinario)."""
    if nombre == "BASH_ENV":
        return lanzar(d, {"BASH_ENV": _bash_env_vacio(d.parent / (d.name + "_aux"))}, **k)
    if nombre == "ENV":
        return lanzar(d, {"ENV": SECRETO}, **k)
    if nombre in ("SHELLOPTS", "BASHOPTS"):            # readonly en bash: se exporta el valor vigente del propio guion
        return lanzar(d, {}, prefijo=f"export {nombre}", **k)
    if nombre == "shellopts":
        return lanzar(d, {"shellopts": SECRETO}, **k)
    raise AssertionError(nombre)


# ---------- N19: variables de arranque de bash heredadas ----------
@pytest.mark.parametrize("nombre", ARRANQUE, ids=[f"N19_{n}" for n in ARRANQUE])
def test_n19_variable_de_arranque_heredada_es_contaminacion(tmp_path, nombre):
    r = heredar(nombre, tmp_path / "r")
    rechazo_completo(r, CONTAMINADO, (nombre,))
    assert f"heredadas (decision previa al CONFIG): " in r["evidencia"] and nombre in r["evidencia"].split("heredadas (decision")[1]


def test_n19e_sin_distinguir_mayusculas(tmp_path):
    rechazo_completo(heredar("shellopts", tmp_path / "r"), CONTAMINADO, ("shellopts",))


# ---------- P11: control positivo ----------
def test_p11_sin_variables_de_arranque_llega_al_primer_efecto(tmp_path):
    r = lanzar(tmp_path, {})
    assert v43.paso_la_guarda(r), r
    assert "resultado: ENTORNO_LIMPIO" in r["evidencia"] and "(solo nombres): ninguna" in r["evidencia"], r["evidencia"]


# ---------- mutante M-V433 ----------
MUTANTE = [("|PYTEST_PLUGINS|BASH_ENV|ENV|SHELLOPTS|BASHOPTS) return 0 ;;", "|PYTEST_PLUGINS) return 0 ;;")]


@pytest.mark.parametrize("nombre", ARRANQUE, ids=[f"M-V433_{n}" for n in ARRANQUE])
def test_mutante_v433_sin_las_cuatro_muere(tmp_path, nombre):
    assert v43.rechazada(heredar(nombre, tmp_path / "r"), CONTAMINADO), "la guarda real no rechaza"
    obtenido = heredar(nombre, tmp_path / "m", plantilla=_instrumento_mutado(tmp_path / "v", "lib", MUTANTE))
    assert not v43.rechazada(obtenido, CONTAMINADO), f"M-V433 VIVO con {nombre}: {obtenido}"
    assert "TRAMPA python" in obtenido["trampas"], f"M-V433: el mutante no llega al primer efecto con {nombre}: {obtenido}"
