# ============================================================
# GAPTO MOBILE 2027
# Fichero: test_plantilla_suite_d2v432.py
# Ruta: tests/gates/test_plantilla_suite_d2v432.py
# Descripcion: Bateria de D2 v4.3.2 (dictamen P1g, AJ-P1G-01..05; mandato a14c328b…, decision 09a-3; H-V431-01..05). Misma tecnica
#   que test_plantilla_suite_d2v43.py/d2v431.py: la PLANTILLA REAL entera con valores SINTETICOS y TRAMPAS en el PATH (la primera
#   llamada a python tras la guarda es comprobar-alcance: una trampa anotada = la plantilla paso la guarda). Sin base de datos ni
#   destinos reales; ningun valor real.
#   - N14 (AJ-P1G-01, H-V431-01): CLASE «funcion heredada que suplanta una orden de la shell»: el contraejemplo literal (builtin que
#     solo devuelve el centinela, con PGHOST heredada) y las demas ordenes de las que depende el instrumento (source, set, compgen,
#     printf, unset, readonly, declare, una funcion de la libreria). Con y sin contaminacion conocida (N14a/N14b). Una funcion
#     heredada que no suplanta nada es contaminacion (N14c). Enumeracion parcial con centinela: rechazada por contraste (N14d).
#   - N15 (AJ-P1G-02, H-V431-02): CONFIG valido seguido de «return 7» (contraejemplo literal) o cuya ultima orden falla; con E
#     -> FALLIDA con motivo de fallo de carga; sin E -> rc 3 sin evidencia ni PASS (R-V43-01).
#   - N16 (AJ-P1G-03, H-V431-03): el hijo omite su propia validacion (contraejemplo literal: CR en un valor permitido seguido de un
#     FIN valido; tambien ESC y tabulador) y registros mal formados (sin separador, doble espacio, nombre no identificador, R
#     repetido, FIN adelantado, linea desconocida). FALLIDA.
#   - N17 (AJ-P1G-04, H-V431-04): E heredada y no recibida del CONFIG (contraejemplo literal); obligatoria heredada y no fijada por
#     el CONFIG (HEAD_ESP, AUTORIZADO_SHA); default autorizado que no puede sustituirse por un valor heredado (VR); variables de etapa.
#   - N18 (H-V431-05): el contraejemplo literal de la frontera (export PGHOST y builtin falso DENTRO del CONFIG) y la frontera
#     declarada: un CONFIG deshonesto puede declararse limpio, pero su PGHOST no llega al instrumento.
#   - Controles positivos P7..P10: un CONFIG legitimo y un entorno limpio siguen llegando al primer efecto; el receptor importa
#     valores legitimos exactos; la enumeracion contrastada acepta la enumeracion completa.
#   - MUTANTES M-V432-a1 (sin reejecucion -p), a2 (sin contraste externo de la enumeracion), b (sin rc de carga), c1 (receptor sin
#     control de caracteres), c2 (receptor con gramatica permisiva) y d (sin retirada previa: E heredada). Cada uno muere por el
#     discriminante de SU mecanismo.
#   El instrumento bajo prueba se elige con GAPTO_D2_RAIZ (por defecto, el de este arbol); contra 15b96d7 (v4.3.1) los casos nuevos
#   fallan y los controles positivos pasan (contraste de AJ-P1G-05).
# Version: 0.1.0 (F06 09-12, mandato a14c328b…, decision 09a-3: D2 v4.3.2)
# ============================================================
from __future__ import annotations

import pathlib
import subprocess

import pytest

import test_plantilla_suite_d2v43 as v43
from test_plantilla_suite_d2v43 import BASH, CAND, LIB, PASS_RE, SECRETO, _consumidor, _instrumento_mutado, entorno_limpio, u
from test_plantilla_suite_d2v431 import CONTAMINADO, FALLIDA, HEREDADA, lanzar, rechazo_completo

pytestmark = pytest.mark.skipif(BASH is None, reason="sin bash en PATH")
PGHOST_SINT = {"PGHOST": SECRETO}
NO_FIABLE = "motivo: enumeracion del entorno heredado no verificable"


def lanzar_env(d: pathlib.Path, exportar: dict | None = None, **k) -> dict:
    """lanzar con una trampa de python que ademas anota los NOMBRES de su entorno (para ver que llega al primer efecto)."""
    original = v43._trampas

    def trampas(dd, sha256sum_falla=False):
        t = original(dd, sha256sum_falla)
        (t / "python").write_text('#!/usr/bin/env bash\necho "TRAMPA python $*" >> "$(dirname "$0")/../trampas.log"\n'
                                  'compgen -e | sort > "$(dirname "$0")/../trampa_entorno.txt"\nexit 97\n', encoding="utf-8", newline="\n")
        return t

    v43._trampas = trampas
    try:
        r = lanzar(d, exportar, **k)
    finally:
        v43._trampas = original
    f = d / "trampa_entorno.txt"
    r["entorno_trampa"] = f.read_text(encoding="utf-8").split() if f.is_file() else []
    return r


def bash_lib(guion: str, *, privilegiado: bool = True, lib: pathlib.Path = LIB) -> subprocess.CompletedProcess:
    """La libreria REAL cargada en un bash (-p como el instrumento) con el guion dado."""
    args = [BASH, "--noprofile", "--norc"] + (["-p"] if privilegiado else []) + ["-c", f"source {u(lib)}\n{guion}"]
    return subprocess.run(args, capture_output=True, text=True, encoding="utf-8", errors="replace", env=entorno_limpio())


# ---------- N14: funcion heredada que suplanta una orden de la shell (AJ-P1G-01; clase de H-V431-01) ----------
CENTINELA_FALSO = "builtin(){ printf 'VR__CENTINELA_ENUM\\n'; }; export -f builtin"          # contraejemplo literal de la revisora
NEUTRALIZA = ("vr__prohibida(){ return 1; }; vr__enum_valida(){ return 0; }; vr__funciones_heredadas(){ :; }; "
              "vr_guarda_entorno(){ echo 'GUARDA DEL ENTORNO: ENTORNO_LIMPIO'; return 0; }")
SUPLANTA = {
    "builtin_centinela": CENTINELA_FALSO,
    "source_neutraliza_la_guarda": f'source(){{ builtin source "$@"; {NEUTRALIZA}; }}; export -f source',
    "compgen_vacio": "compgen(){ printf 'VR__CENTINELA_ENUM\\n'; }; export -f compgen",
    "set_inerte": "set(){ :; }; export -f set",
    "printf_inerte": "printf(){ :; }; export -f printf",
    "unset_inerte": "unset(){ :; }; export -f unset",
    "readonly_inerte": "readonly(){ :; }; export -f readonly",
    "declare_inerte": "declare(){ :; }; export -f declare",
    "funcion_de_la_libreria": "vr__enum_valida(){ return 0; }; export -f vr__enum_valida",
}


@pytest.mark.parametrize("caso", sorted(SUPLANTA), ids=sorted(SUPLANTA))
def test_n14a_suplantacion_heredada_con_contaminacion(tmp_path, caso):
    """N14a: enumeracion suplantada (o cualquier orden suplantada) con PGHOST heredada -> rechazo antes de comprobar-alcance."""
    r = lanzar(tmp_path, PGHOST_SINT, prefijo=SUPLANTA[caso])
    rechazo_completo(r, FALLIDA, motivo=NO_FIABLE)


@pytest.mark.parametrize("caso", sorted(SUPLANTA), ids=sorted(SUPLANTA))
def test_n14b_suplantacion_heredada_sin_contaminacion_conocida(tmp_path, caso):
    """N14b: enumeracion no fiable sin ninguna prohibida -> FALLIDA, nunca «limpio»."""
    r = lanzar(tmp_path, {}, prefijo=SUPLANTA[caso])
    rechazo_completo(r, FALLIDA, motivo=NO_FIABLE)


def test_n14c_funcion_heredada_que_no_suplanta_nada_es_contaminacion(tmp_path):
    """Lista blanca de funciones heredadas vacia: una funcion propia heredada -> STOP_ENV_CONTAMINADO con su nombre (sin cuerpo)."""
    r = lanzar(tmp_path, {}, prefijo="mi_funcion_gapto(){ echo " + SECRETO + "; }; export -f mi_funcion_gapto")
    rechazo_completo(r, CONTAMINADO, ("BASH_FUNC_mi_funcion_gapto%%",), "motivo: variables prohibidas")


def test_n14d_enumeracion_parcial_con_centinela_no_es_valida():
    """Unidad (AJ-P1G-01): una lista que trae el centinela pero no PGHOST no coincide con el environ real -> no valida; la lista
    completa de compgen si lo es (control positivo)."""
    p = bash_lib("export PGHOST=x VR__CENTINELA_ENUM=1\n"
                 'vr__enum_valida "VR__CENTINELA_ENUM"; echo "parcial=$?"\n'
                 'vr__enum_valida "$(builtin compgen -e)"; echo "completa=$?"\n'
                 'vr__enum_valida "$(builtin compgen -e | grep -v PGHOST)"; echo "sin_pghost=$?"')
    assert {"parcial=1", "completa=0", "sin_pghost=1"} <= set(p.stdout.split()), p.stdout + p.stderr


def test_n14e_orden_externa_suplantada_no_se_acepta():
    """Unidad: si /usr/bin/env es una funcion (no se puede heredar, pero si definir), la enumeracion externa no se acredita."""
    p = bash_lib("/usr/bin/env(){ printf 'VR__CENTINELA_ENUM=1\\0'; }\n"
                 'vr__enum_externa > /dev/null; echo "rc=$?"', privilegiado=True)
    assert "rc=1" in p.stdout.split(), p.stdout + p.stderr


# ---------- N15: el rc de la carga del CONFIG (AJ-P1G-02; H-V431-02) ----------
@pytest.mark.parametrize("extra,rc", [("return 7", 7), ("false", 1)], ids=["N15a_return_7", "N15a2_ultima_orden_falla"])
def test_n15a_fallo_de_carga_con_e(tmp_path, extra, rc):
    r = lanzar(tmp_path, {}, config_extra=extra)
    rechazo_completo(r, FALLIDA, motivo=f"motivo: fallo de carga del CONFIG (rc {rc})")


def test_n15b_fallo_de_carga_sin_e(tmp_path):
    """Sin E: contrato de R-V43-01 (rc 3, sin evidencia propia, sin efectos, sin PASS)."""
    r = lanzar(tmp_path, {}, config_extra="unset E; return 7")
    assert v43.rechazada(r, FALLIDA), r
    assert "no se pudo localizar E desde el CONFIG" in r["salida"] and "ENTORNO_LIMPIO" not in r["salida"], r
    assert r["evidencia"] == "" and not (r["e"] / "suite").exists() and _consumidor(r["e"]) == 1
    assert not PASS_RE.match(r["z"])


# ---------- N16: el receptor valida el volcado por si mismo (AJ-P1G-03; H-V431-03) ----------
# El CONFIG redefine SU volcado (frontera del hijo) quitando la validacion de caracteres de control; el resto del volcado es valido.
SIN_VALIDACION = "f=\"$(declare -f vr__volcado_config)\"; f=\"${f//'*[[:cntrl:]]*'/__nunca__}\"; eval \"$f\""
N16A = {
    "N16a_cr_en_valor_permitido": SIN_VALIDACION + "; NOMBRE=$'prueba\\rx'",                 # contraejemplo literal
    "N16a2_esc_en_valor": SIN_VALIDACION + "; TMPDIR_W=$'x\\033[2Jy'",
    "N16a3_tabulador_en_valor": SIN_VALIDACION + "; NOMBRE=$'prueba\\tx'",
}
N16B = {
    "N16b_v_sin_separador": "printf 'V MUT_ESPERADO\\n' >&3",
    "N16b2_v_doble_espacio": "printf 'V  INS x\\n' >&3",
    "N16b3_nombre_no_identificador": "printf 'V INS-X x\\n' >&3",
    "N16b4_r_repetido": "printf 'R 0\\n' >&3",
    "N16b5_fin_adelantado": "printf 'FIN\\n' >&3",
    "N16b6_linea_desconocida": "printf 'Q basura\\n' >&3",
}


@pytest.mark.parametrize("caso", sorted(N16A), ids=sorted(N16A))
def test_n16a_caracter_de_control_en_registro_v(tmp_path, caso):
    r = lanzar(tmp_path, {}, config_extra=N16A[caso])
    rechazo_completo(r, FALLIDA, motivo="motivo: volcado del CONFIG con caracteres de control")


@pytest.mark.parametrize("caso", sorted(N16B), ids=sorted(N16B))
def test_n16b_registro_mal_formado(tmp_path, caso):
    r = lanzar(tmp_path, {}, config_extra=N16B[caso])
    rechazo_completo(r, FALLIDA, motivo="motivo: volcado del CONFIG")


# ---------- N17: procedencia positiva de E y de las obligatorias (AJ-P1G-04; H-V431-04) ----------
def test_n17a_e_heredada_y_no_recibida_del_config(tmp_path):
    """Contraejemplo literal: E exportada al inicio, CONFIG valido que termina con unset E -> rechazo sin evidencia en NINGUNA E."""
    eh = tmp_path / "e_heredada"; eh.mkdir(parents=True)
    r = lanzar(tmp_path, {"E": eh.as_posix()}, config_extra="unset E")
    assert v43.rechazada(r, FALLIDA), r
    assert "no se pudo localizar E desde el CONFIG" in r["salida"], r
    assert r["evidencia"] == "" and not (eh / "suite.lanzamiento.txt").exists() and not (eh / "suite").exists(), r
    assert _consumidor(r["e"]) == 1 and _consumidor(eh) == 1


@pytest.mark.parametrize("nombre,valor", [("HEAD_ESP", CAND), ("AUTORIZADO_SHA", "0" * 64), ("NOMBRE", "prueba")],
                         ids=["N17b_head_esp", "N17b2_autorizado_sha", "N17b3_nombre"])
def test_n17b_obligatoria_heredada_y_no_fijada_por_el_config(tmp_path, nombre, valor):
    r = lanzar(tmp_path, {nombre: valor}, config_extra=f"unset {nombre}")
    rechazo_completo(r, FALLIDA, motivo=f"motivo: el CONFIG no fija variables obligatorias: {nombre}")


def test_n17c_default_autorizado_no_sustituible_por_heredado(tmp_path):
    """VR tiene default autorizado (el comprobador de la plantilla): un VR heredado no lo sustituye (control que llega al efecto)."""
    r = lanzar(tmp_path, {"VR": "C:/falso_" + SECRETO + "/veredicto.py"})
    assert v43.paso_la_guarda(r), r
    assert "veredicto_replay.py" in r["trampas"] and "falso_" not in r["trampas"], r["trampas"]


def test_n17d_variables_de_etapa_exigidas_antes_de_su_primer_uso():
    """Las de etapa (BASE PERMITIDOS INS MUT_SPEC MUT_ESPERADO) las exige la plantilla tras copiar el alcance y antes de usarlas;
    la linea real, sin ellas, para con STOP rc 3 (y un valor heredado ya no puede llegar: lo retira vr_cargar_config)."""
    t = v43.PLANTILLA.read_text(encoding="utf-8")
    linea = next(x for x in t.splitlines() if x.startswith("for x in BASE PERMITIDOS INS MUT_SPEC MUT_ESPERADO;"))
    i = t.index(linea)
    assert t.index("export VR_AUTORIZADO_SHA") < i
    for uso in ('"$INS/', '"$BASE..HEAD"', "$MUT_ESPERADO", "$PERMITIDOS"):
        assert t.index(uso) > i, uso
    for faltan in ("BASE", "MUT_ESPERADO"):
        fijadas = " ".join(f"{n}=x" for n in ("BASE", "PERMITIDOS", "INS", "MUT_SPEC", "MUT_ESPERADO") if n != faltan)
        p = subprocess.run([BASH, "--noprofile", "--norc", "-c", f"set -u; {fijadas}\n{linea}\necho SIGUE"], capture_output=True,
                           text=True, env=entorno_limpio())
        assert p.returncode == 3 and f"STOP: el CONFIG no fija {faltan}" in p.stdout and "SIGUE" not in p.stdout, p


def test_n17e_lista_cerrada_retirada_antes_de_importar():
    """Unidad: tras vr_cargar_config ninguna variable de la lista cerrada conserva un valor heredado si el CONFIG no la fija."""
    p = bash_lib('export BASE=heredada INS=heredada E=heredada\n'
                 'printf \'%s\\n\' "E=/tmp/e_cfg" "NOMBRE=n" "HEAD_ESP=h" "WT=w" "DU=d" "TMPDIR_W=t" "P=1" "AUTORIZADO=a" '
                 '"AUTORIZADO_SHA=s" > "$TMP/cfg_n17e.sh"\n'
                 "vr_cargar_config \"$TMP/cfg_n17e.sh\" 'source \"$1\"'; echo \"rc=$?\"\n"
                 'echo "E=$E BASE=${BASE-AUSENTE} INS=${INS-AUSENTE} FALLO=[$VR_CONFIG_FALLO]"')
    assert "rc=0" in p.stdout and "E=/tmp/e_cfg BASE=AUSENTE INS=AUSENTE FALLO=[]" in p.stdout, p.stdout + p.stderr


# ---------- N18: frontera del CONFIG (H-V431-05) ----------
def test_n18a_contraejemplo_de_frontera_dentro_del_config(tmp_path):
    """Contraejemplo literal: export PGHOST y builtin falso DENTRO del CONFIG. El contraste de la enumeracion del hijo lo detecta."""
    r = lanzar(tmp_path, {}, config_extra="export PGHOST=SINTETICO; builtin(){ printf 'VR__CENTINELA_ENUM\\n'; }")
    rechazo_completo(r, FALLIDA, motivo="enumeracion posterior al CONFIG no verificable")


def test_n18b_frontera_config_deshonesto_no_contamina_el_instrumento(tmp_path):
    """Frontera DECLARADA: un CONFIG que reescribe su propio volcado puede declararse limpio (no se certifica detectar la
    deshonestidad del hijo), pero lo que exporta no llega al instrumento ni al primer efecto (aislamiento de variables)."""
    r = lanzar_env(tmp_path, {}, config_extra=f"export PGHOST='{SECRETO}'; vr__prohibida(){{ return 1; }}")
    assert v43.paso_la_guarda(r), r
    assert "PGHOST" not in r["entorno_trampa"] and r["entorno_trampa"], r["entorno_trampa"]
    assert SECRETO not in r["salida"] and SECRETO not in r["evidencia"]


# ---------- controles positivos P7..P10 ----------
def test_p7_config_legitimo_y_entorno_limpio_llegan_al_primer_efecto(tmp_path):
    r = lanzar_env(tmp_path, {"LANG": "C", "MI_VARIABLE_ORDINARIA": "x"})
    assert v43.paso_la_guarda(r), r
    assert "resultado: ENTORNO_LIMPIO" in r["evidencia"] and "motivo: ninguno" in r["evidencia"] and "rc: 0" in r["evidencia"], r
    assert "MI_VARIABLE_ORDINARIA" in r["entorno_trampa"], r["entorno_trampa"]      # el entorno ordinario sigue llegando


def test_p8_config_legitimo_que_termina_con_return_0(tmp_path):
    r = lanzar(tmp_path, {}, config_extra="X_LOCAL=1; return 0")
    assert v43.paso_la_guarda(r), r


def test_p9_receptor_importa_valores_legitimos_exactos():
    valores = {"NOMBRE": "prueba con espacios", "TMPDIR_W": "a=b=c", "WT": "C:/ruta con espacio/x ", "DU": "",
               "P": "5469", "HEAD_ESP": "ñandú-%s-\\n-$HOME"}
    cfg = "\n".join([f"{k}='{v}'" for k, v in valores.items()] + ["E=/tmp/e", "AUTORIZADO=a", "AUTORIZADO_SHA=s"])
    p = bash_lib(f"cat > \"$TMP/cfg_p9.sh\" <<'FINCFG'\n{cfg}\nFINCFG\n"
                 "vr_cargar_config \"$TMP/cfg_p9.sh\" 'source \"$1\"'; echo \"rc=$? fallo=[$VR_CONFIG_FALLO]\"\n"
                 + "".join(f'printf "%s=[%s]\\n" {k} "${k}"\n' for k in valores))
    assert "rc=0 fallo=[]" in p.stdout, p.stdout + p.stderr
    for k, v in valores.items():
        assert f"{k}=[{v}]" in p.stdout, (k, p.stdout)


def test_p10_enumeracion_contrastada_en_bash_p_y_en_el_hijo():
    """La enumeracion completa es valida en el instrumento (bash -p) y en un hijo con env -i (como el del CONFIG)."""
    p = bash_lib('l="$(vr__enumerar)"; echo "rc=$?"; case " $(echo $l) " in *" VR__CENTINELA_ENUM "*) echo CENTINELA_FILTRADO_NO;; esac')
    assert "rc=0" in p.stdout and "CENTINELA_FILTRADO_NO" not in p.stdout, p.stdout + p.stderr
    h = subprocess.run([BASH, "--noprofile", "--norc", "-c", f'/usr/bin/env -i PATH="$PATH" /usr/bin/bash --noprofile --norc -c '
                        f'\'source {u(LIB)}; vr__enumerar > /dev/null; echo "rc=$?"\''], capture_output=True, text=True, env=entorno_limpio())
    assert "rc=0" in h.stdout, h.stdout + h.stderr


# ---------- mutantes M-V432 (AJ-P1G-05) ----------
MUTANTES = [
    ("M-V432-a1 sin reejecucion -p (el instrumento importa las funciones heredadas)", "plantilla",
     [("if [[ $- != *p* ]]; then", "if [[ 1 = 0 ]]; then")],
     lambda d, **k: lanzar(d, PGHOST_SINT, prefijo=SUPLANTA["source_neutraliza_la_guarda"], **k), FALLIDA),
    ("M-V432-a2 sin contraste externo de la enumeracion (solo centinela)", "lib",
     [('  x="$(vr__enum_externa)" || return 1\n  while IFS= read -r n; do\n    case $n in\n      BASH_FUNC_*%%) f="${n#BASH_FUNC_}"; f="${f%\'%%\'}"\n'
       '                     [ $hijo = 1 ] || [ -z "$(type -t -- "$f" 2>/dev/null)" ] || return 1 ;;',
       '  return 0\n  while IFS= read -r n; do\n    case $n in\n      BASH_FUNC_*%%) :;;')],
     lambda d, **k: lanzar(d, {}, prefijo=CENTINELA_FALSO, **k), FALLIDA),
    ("M-V432-b sin comprobacion del rc de carga", "lib",
     [('    *) fc="fallo de carga del CONFIG (rc $rcc)" ;;', "    *) ;;")],
     lambda d, **k: lanzar(d, {}, config_extra="return 7", **k), FALLIDA),
    ("M-V432-c1 receptor sin control de caracteres", "lib",
     [('      if [[ $linea == *[[:cntrl:]]* ]]; then fp="${fp:-volcado del CONFIG con caracteres de control}"; continue; fi\n', "")],
     lambda d, **k: lanzar(d, {}, config_extra=N16A["N16a_cr_en_valor_permitido"], **k), FALLIDA),
    ("M-V432-c2 receptor con gramatica permisiva", "lib",
     [("re_v='^V ([A-Za-z_][A-Za-z0-9_]*) (.*)$'", "re_v='^V ([A-Za-z_][A-Za-z0-9_]*) ?(.*)$'")],
     lambda d, **k: lanzar(d, {}, config_extra=N16B["N16b_v_sin_separador"], **k), FALLIDA),
    ("M-V432-d sin retirada previa de la lista cerrada (E heredada)", "lib",
     [('  for n in $(vr__nombres_config); do unset "$n" || fp="${fp:-no se pudo retirar un valor heredado de la lista cerrada}"; done\n', "")],
     lambda d, **k: _n17a(d, **k), FALLIDA),
]


def _n17a(d: pathlib.Path, **k) -> dict:
    eh = d / "e_heredada"; eh.mkdir(parents=True)
    return lanzar(d, {"E": eh.as_posix()}, config_extra="unset E", **k)


@pytest.mark.parametrize("mid,fich,cambios,caso,esperado", MUTANTES, ids=[m[0] for m in MUTANTES])
def test_mutante_v432_muere(tmp_path, mid, fich, cambios, caso, esperado):
    assert v43.rechazada(caso(tmp_path / "r"), esperado), f"{mid}: la guarda real no rechaza"
    obtenido = caso(tmp_path / "m", plantilla=_instrumento_mutado(tmp_path / "v", fich, cambios))
    assert not v43.rechazada(obtenido, esperado), f"{mid} VIVO: {obtenido}"
    assert "TRAMPA python" in obtenido["trampas"], f"{mid}: el mutante no llega al primer efecto: {obtenido}"
