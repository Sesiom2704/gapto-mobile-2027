# ============================================================
# GAPTO MOBILE 2027
# Fichero: test_plantilla_suite_d2v431.py
# Ruta: tests/gates/test_plantilla_suite_d2v431.py
# Descripcion: Bateria de D2 v4.3.1 (dictamen P1f, AJ-P1F-01..05; mandato 4d67002b…, decision 09a-3; H-V43-01/02). Misma tecnica que
#   test_plantilla_suite_d2v43.py: la PLANTILLA REAL entera con valores SINTETICOS y TRAMPAS en el PATH (la primera llamada a python
#   tras la guarda es comprobar-alcance: una trampa anotada = la plantilla paso la guarda). Sin base de datos ni destinos reales.
#   - N10 (AJ-P1F-01): contaminacion heredada y un CONFIG que vacia o reinicia el registro de la decision (contraejemplo de la
#     revisora: VR_PROHIBIDAS_HEREDADAS=""). Debe seguir STOP_ENV_CONTAMINADO.
#   - N11 (AJ-P1F-02): fallo de la enumeracion INICIAL (funcion «builtin» heredada que devuelve rc 2, o que devuelve una lista vacia
#     con rc 0). STOP_ENV_COMPROBACION_FALLIDA con evidencia y motivo, nunca «limpio».
#   - N12 (AJ-P1F-02): fallo de la enumeracion POSTERIOR al CONFIG con una prohibida exportada (contraejemplo de la revisora: funcion
#     compgen con rc 2; ademas «builtin» con rc 2 y un CONFIG que termina antes del volcado).
#   - N13 (AJ-P1F-01/03): el CONFIG no puede invalidar la decision ni producir un falso ENTORNO_LIMPIO (sustituye las funciones de la
#     guarda, falsifica el volcado). P6: un CONFIG que redefine esas funciones con entorno limpio no rompe el instrumento.
#   - Todos: sin efectos posteriores (ninguna trampa, sin carpeta sellada), sin PASS vinculante (el consumidor da rc 1), rc 3, evidencia
#     sin valores y con el motivo real.
#   - MUTANTES M-V431-a1/a2 (perdida o reinicializacion de la decision) y M-V431-b (enumeracion fallida aceptada como vacia): mueren
#     por discriminante conductual.
#   El instrumento bajo prueba se elige con GAPTO_D2_RAIZ (por defecto, el de este arbol); contra ae34bee (v4.3) los casos nuevos fallan.
# Version: 0.1.0 (F06 09-12, mandato 4d67002b…, decision 09a-3: D2 v4.3.1)
# ============================================================
from __future__ import annotations

import pathlib
import subprocess

import pytest

import test_plantilla_suite_d2v43 as v43
from test_plantilla_suite_d2v43 import BASH, PASS_RE, SECRETO, URL_SINTETICA, _consumidor, _instrumento_mutado, u

pytestmark = pytest.mark.skipif(BASH is None, reason="sin bash en PATH")
CONTAMINADO, FALLIDA = "STOP_ENV_CONTAMINADO", "STOP_ENV_COMPROBACION_FALLIDA"
HEREDADA = {"GAPTO_CLEANROOM_URL": URL_SINTETICA}


def lanzar(d: pathlib.Path, exportar: dict | None = None, *, config_extra: str = "", prefijo: str = "",
           plantilla: pathlib.Path = v43.PLANTILLA) -> dict:
    """v43.lanzar con un PREFIJO de guion ejecutado antes de exportar y lanzar (para heredar funciones con export -f)."""
    if not prefijo:
        return v43.lanzar(d, exportar, config_extra=config_extra, plantilla=plantilla)
    original = subprocess.run

    def con_prefijo(args, *a, **k):
        if args[:2] == [BASH, "-c"]:
            args = [BASH, "-c", prefijo + "; " + args[2]]
        return original(args, *a, **k)

    subprocess.run = con_prefijo
    try:
        return v43.lanzar(d, exportar, config_extra=config_extra, plantilla=plantilla)
    finally:
        subprocess.run = original


def rechazo_completo(r: dict, resultado: str, nombres: tuple[str, ...] = (), motivo: str = "") -> None:
    """Rechazo antes de cualquier efecto, sin PASS vinculante, rc 3, evidencia propia sin valores y con el motivo real."""
    assert v43.rechazada(r, resultado), r
    assert not (r["e"] / "suite").exists(), r                       # ni vr_inicio
    assert _consumidor(r["e"]) == 1                                 # el consumidor no acepta nada
    assert not PASS_RE.match(r["z"])
    ev = r["evidencia"]
    assert f"resultado: {resultado}" in ev and "rc: 3" in ev, ev   # evidencia de ESTE lanzamiento
    for n in nombres:
        assert n in ev and n in r["salida"], (n, ev)
    if motivo:
        assert motivo in ev, ev
    for texto in (r["salida"], ev):
        assert SECRETO not in texto and "trampa.invalid" not in texto


# ---------- N10: el CONFIG vacia o reinicia el registro de la decision (AJ-P1F-01) ----------
N10 = {
    "N10a_vacia_el_registro": 'VR_PROHIBIDAS_HEREDADAS=""',                                   # contraejemplo de la revisora
    "N10b_reinicia_registro_y_marca": "unset VR_PROHIBIDAS_HEREDADAS VR_ENTORNO_TOMADO; VR_PROHIBIDAS_HEREDADAS=; VR_ENTORNO_TOMADO=1",
    "N10c_exporta_el_registro_vacio": "export VR_PROHIBIDAS_HEREDADAS= VR_PROHIBIDAS_CONFIG= VR_CONFIG_FALLO=",
}


@pytest.mark.parametrize("caso", sorted(N10), ids=sorted(N10))
def test_n10_config_no_deshace_la_decision(tmp_path, caso):
    r = lanzar(tmp_path, HEREDADA, config_extra=N10[caso])
    rechazo_completo(r, CONTAMINADO, ("GAPTO_CLEANROOM_URL",), "motivo: variables prohibidas")
    assert "heredadas (decision previa al CONFIG):  GAPTO_CLEANROOM_URL" in r["evidencia"] or \
        "heredadas (decision previa al CONFIG): GAPTO_CLEANROOM_URL" in r["evidencia"], r["evidencia"]


# ---------- N11: fallo de la enumeracion inicial (AJ-P1F-02) ----------
N11 = {
    "N11a_rc2": "builtin(){ return 2; }; export -f builtin",
    "N11b_lista_vacia_rc0": "builtin(){ :; }; export -f builtin",
}


@pytest.mark.parametrize("caso", sorted(N11), ids=sorted(N11))
def test_n11_enumeracion_inicial_fallida(tmp_path, caso):
    r = lanzar(tmp_path, HEREDADA, prefijo=N11[caso])
    rechazo_completo(r, FALLIDA, motivo="motivo: enumeracion del entorno heredado no verificable")


@pytest.mark.parametrize("caso", sorted(N11), ids=sorted(N11))
def test_n11_enumeracion_inicial_fallida_con_entorno_limpio(tmp_path, caso):
    """Sin ninguna prohibida: un fallo de la enumeracion sigue sin poder dar «limpio»."""
    r = lanzar(tmp_path, {}, prefijo=N11[caso])
    rechazo_completo(r, FALLIDA, motivo="motivo: enumeracion del entorno heredado no verificable")


# ---------- N12: fallo de la enumeracion posterior al CONFIG con una prohibida exportada (AJ-P1F-02) ----------
def test_n12a_compgen_rc2_y_pghost_exportada(tmp_path):
    """Contraejemplo de la revisora: el CONFIG exporta PGHOST y define compgen con rc 2. Nunca «limpio»: se ve PGHOST."""
    r = lanzar(tmp_path, {}, config_extra=f"export PGHOST='{SECRETO}'; compgen(){{ return 2; }}")
    rechazo_completo(r, CONTAMINADO, ("PGHOST",), "exportadas por el CONFIG (proceso hijo): PGHOST")


def test_n12b_enumeracion_del_config_falla_de_verdad(tmp_path):
    r = lanzar(tmp_path, {}, config_extra=f"export PGHOST='{SECRETO}'; builtin(){{ return 2; }}")
    rechazo_completo(r, FALLIDA, motivo="enumeracion posterior al CONFIG no verificable")


def test_n12c_config_termina_antes_del_volcado(tmp_path):
    """Sin volcado no hay E: rc 3 sin evidencia propia (R-V43-01), sin efectos y sin PASS; nunca «limpio»."""
    r = lanzar(tmp_path, {}, config_extra=f"export PGHOST='{SECRETO}'; exit 0")
    assert v43.rechazada(r, FALLIDA), r
    assert "no se pudo localizar E desde el CONFIG" in r["salida"] and "ENTORNO_LIMPIO" not in r["salida"], r
    assert not (r["e"] / "suite").exists() and r["evidencia"] == "" and _consumidor(r["e"]) == 1
    assert SECRETO not in r["salida"]


# ---------- N13: el CONFIG no puede invalidar el rechazo ni fabricar un falso ENTORNO_LIMPIO (AJ-P1F-01/03) ----------
SUSTITUYE_GUARDA = ('vr_guarda_entorno(){ echo "GUARDA DEL ENTORNO: ENTORNO_LIMPIO"; return 0; }; vr__prohibida(){ return 1; }; '
                    'vr_entorno_previo(){ :; }; VR_PROHIBIDAS_HEREDADAS=; VR_ENTORNO_TOMADO=1; export -f vr_guarda_entorno vr__prohibida')


def test_n13a_config_sustituye_las_funciones_de_la_guarda(tmp_path):
    r = lanzar(tmp_path, HEREDADA, config_extra=SUSTITUYE_GUARDA)
    rechazo_completo(r, CONTAMINADO, ("GAPTO_CLEANROOM_URL",))


def test_n13b_config_falsifica_el_volcado(tmp_path):
    r = lanzar(tmp_path, HEREDADA, config_extra="printf 'V VR_PROHIBIDAS_HEREDADAS x\\nFIN\\n' >&3")
    rechazo_completo(r, FALLIDA, motivo="volcado del CONFIG")
    assert "GAPTO_CLEANROOM_URL" in r["evidencia"]                  # la decision previa sigue anotada


def test_n13c_config_no_aporta_variables_fuera_de_la_lista(tmp_path):
    """Lo que el CONFIG fija fuera de la lista cerrada no llega al instrumento (aqui, un VR que la plantilla consumiria)."""
    r = lanzar(tmp_path, HEREDADA, config_extra="VR_AUTORIZADO_SHA=0; RUN_ID=x; G=/tmp/otra")
    rechazo_completo(r, CONTAMINADO, ("GAPTO_CLEANROOM_URL",))
    assert (r["e"] / "suite.lanzamiento.txt").is_file()             # la evidencia esta en $E/suite, no en el G del CONFIG


def test_p6_config_que_redefine_funciones_con_entorno_limpio(tmp_path):
    """Control positivo: con entorno limpio, un CONFIG que redefine funciones de la guarda no altera el instrumento (pasa la guarda
    por la guarda REAL y llega al primer efecto)."""
    r = lanzar(tmp_path, {}, config_extra=SUSTITUYE_GUARDA.replace('echo "GUARDA DEL ENTORNO: ENTORNO_LIMPIO"', "echo FALSA"))
    assert v43.paso_la_guarda(r), r
    assert "resultado: ENTORNO_LIMPIO" in r["evidencia"] and "motivo: ninguno" in r["evidencia"], r
    assert "FALSA" not in r["salida"], r


# ---------- mutantes M-V431 (AJ-P1F-05) ----------
MUTANTES = [
    ("M-V431-a1 perdida de la decision previa en la guarda", "lib",
     [('det="${VR_PROHIBIDAS_HEREDADAS:-}${VR_PROHIBIDAS_CONFIG:+ $VR_PROHIBIDAS_CONFIG}"', 'det="${VR_PROHIBIDAS_CONFIG:-}"')],
     lambda d, **k: lanzar(d, HEREDADA, config_extra=N10["N10a_vacia_el_registro"], **k), CONTAMINADO),
    ("M-V431-a2 reinicializacion: el CONFIG vuelve al proceso del instrumento", "plantilla",
     [("vr_cargar_config \"$1\" 'source \"$1\"' ||", 'source "$1"; true ||')],
     lambda d, **k: lanzar(d, HEREDADA, config_extra=SUSTITUYE_GUARDA, **k), CONTAMINADO),
    ("M-V431-b enumeracion fallida aceptada como vacia", "lib",
     [('l="$(builtin compgen -e)" && vr__enum_valida "$l" || return 1', 'l="$(builtin compgen -e)" && vr__enum_valida "$l" || l=""')],
     lambda d, **k: lanzar(d, HEREDADA, prefijo=N11["N11a_rc2"], **k), FALLIDA),
]


@pytest.mark.parametrize("mid,fich,cambios,caso,esperado", MUTANTES, ids=[m[0] for m in MUTANTES])
def test_mutante_v431_muere(tmp_path, mid, fich, cambios, caso, esperado):
    assert v43.rechazada(caso(tmp_path / "r"), esperado), f"{mid}: la guarda real no rechaza"
    obtenido = caso(tmp_path / "m", plantilla=_instrumento_mutado(tmp_path / "v", fich, cambios))
    assert not v43.rechazada(obtenido, esperado), f"{mid} VIVO: {obtenido}"
    assert "TRAMPA python" in obtenido["trampas"], f"{mid}: el mutante no llega al primer efecto: {obtenido}"
