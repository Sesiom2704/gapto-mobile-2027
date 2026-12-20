# ============================================================
# GAPTO MOBILE 2027
# Fichero: test_rv3_043_rv3bis_paso_a_sobre_main.py
# Ruta: tests/migration/test_rv3_043_rv3bis_paso_a_sobre_main.py
# Descripcion: RV3-BIS 17f · R4-a (decision 17h-9, T-R1-03 opcion a). Sin datos reales: carpetas y ficheros
#              SINTETICOS en tmp_path; ninguna ruta de Drive se toca (la comprobacion es lexica).
#              - Paso A rebasado sobre main: el preflight usa el HEAD EFECTIVO (no 708893e), la P5 certificada
#                (5f33fd1) esta en su historia, y los heads salen de la cadena del HEAD efectivo y de
#                HEAD_AUTORIZADO_ENVDEV; la replica se prepara con --commit = HEAD efectivo; «hipotecas» y «g2»
#                fallan cerrado sin 0354.
#              - Entradas desde la carpeta de datos local (argumento --datos o GAPTO_RV3_DATA_DIR); el argumento
#                prevalece; sin copia desde Drive.
#              - rv3bis_carpeta_datos.py: falla si la carpeta de datos esta bajo G:\, bajo una carpeta de Drive
#                (por nombre o por etiqueta de volumen) o dentro del repositorio; el error no lleva la ruta.
# Version: 0.1.1 (F06 1217r2 INTEG2): el head 0357 (solo local, 10e) no declara huellas en el preflight; la guarda de migrations superiores al head fisico sustituye a «sin 0356».
# Version: 0.1.0  -- 1217e R4-a (CANDIDATO N1, sirve a F06-93; no se integra).
# Version: 0.2.0  -- 1217o R6-0356: con ENV-DEV autorizado = 0356 el preflight SI declara el head 0356; el control negativo pasa a 0357.
# ============================================================
from __future__ import annotations

import importlib.util
import io
import json
import subprocess
import sys
import tokenize
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
MV3 = RAIZ / "scripts" / "migration_v3"
VARIABLES = ("GAPTO_RV3_DATA_DIR", "GAPTO_RV3BIS_EVIDENCIA_DIR")


def _m(n):
    s = importlib.util.spec_from_file_location(n, MV3 / f"{n}.py")
    m = importlib.util.module_from_spec(s)
    sys.modules[n] = m
    s.loader.exec_module(m)
    return m


CD = _m("rv3bis_carpeta_datos")


def _git(*a):
    return subprocess.run(["git", "-C", str(RAIZ), *a], capture_output=True, text=True)


def _codigo(p: Path) -> str:
    toks = tokenize.generate_tokens(io.StringIO(p.read_text(encoding="utf-8")).readline)
    return " ".join(t.string for t in toks if t.type != tokenize.COMMENT)


@pytest.fixture
def A(monkeypatch):
    for v in VARIABLES:
        monkeypatch.delenv(v, raising=False)
    return _m("rv3bis_paso_a")


@pytest.fixture
def carpetas(tmp_path):
    datos, evid = tmp_path / "datos", tmp_path / "evidencia"
    datos.mkdir()
    evid.mkdir()
    return datos, evid


# ------------------------------------------------------------------ carpeta de datos: Drive
DRIVE = [r"G:\Datos", "G:/Datos", r"g:\x\y", r"D:\Datos\Mi unidad\rv3", r"D:\Datos\My Drive\rv3",
         r"D:\Perfil\Google Drive\rv3", r"D:\Perfil\GoogleDrive\rv3", r"D:\x\Unidades compartidas\rv3",
         r"D:\x\Shared drives\rv3", r"D:\x\.shortcut-targets-by-id\abc\rv3", r"D:\x\DriveFS\cache",
         r"D:\x\Otros ordenadores\rv3", r"D:\x\MI UNIDAD\rv3"]


@pytest.mark.parametrize("ruta", DRIVE)
def test_datos_en_drive_fallan_sin_tocar_la_ruta(monkeypatch, ruta):
    toques = []
    monkeypatch.setattr(CD.os.path, "realpath", lambda p, *a, **k: toques.append(p) or p)
    with pytest.raises(CD.CarpetaNoValida) as e:
        CD.validar_carpeta_datos(ruta)
    assert (e.value.codigo, e.value.rc) == ("DATOS_EN_DRIVE", 4) and str(e.value) == "DATOS_EN_DRIVE"
    assert toques == []  # rechazo lexico: no se resuelve ni se accede a la ruta


def test_datos_en_un_volumen_con_etiqueta_de_drive(monkeypatch, carpetas):
    datos, _ = carpetas
    monkeypatch.setattr(CD, "etiqueta_volumen", lambda r: "Google Drive")
    with pytest.raises(CD.CarpetaNoValida) as e:
        CD.validar_carpeta_datos(str(datos))
    assert e.value.codigo == "DATOS_EN_DRIVE"


def test_datos_bajo_un_enlace_que_resuelve_a_drive(monkeypatch, carpetas):
    datos, _ = carpetas
    monkeypatch.setattr(CD.os.path, "realpath", lambda p, *a, **k: r"D:\Perfil\My Drive\rv3")
    with pytest.raises(CD.CarpetaNoValida) as e:
        CD.validar_carpeta_datos(str(datos))
    assert e.value.codigo == "DATOS_EN_DRIVE"


# ------------------------------------------------------------------ carpeta de datos: repositorio
@pytest.mark.parametrize("rel", ["", "data", "data/migration_v3", "scripts/migration_v3", "no_existe/aun"])
def test_datos_en_el_repo_fallan(rel):
    ruta = RAIZ / rel if rel else RAIZ
    with pytest.raises(CD.CarpetaNoValida) as e:
        CD.validar_carpeta_datos(str(ruta))
    assert (e.value.codigo, e.value.rc) == ("DATOS_EN_REPOSITORIO", 5)


def test_datos_en_el_repo_por_mayusculas_y_rodeo():
    rodeo = str(RAIZ / "scripts" / ".." / "data")
    for ruta in (str(RAIZ).upper(), str(RAIZ).lower(), rodeo):
        with pytest.raises(CD.CarpetaNoValida) as e:
            CD.validar_carpeta_datos(ruta)
        assert e.value.codigo == "DATOS_EN_REPOSITORIO", ruta


def test_datos_bajo_otra_carpeta_con_git(carpetas):
    datos, _ = carpetas
    (datos / ".git").mkdir()
    (datos / "sub").mkdir()
    with pytest.raises(CD.CarpetaNoValida) as e:
        CD.validar_carpeta_datos(str(datos / "sub"))
    assert e.value.codigo == "DATOS_EN_REPOSITORIO"


def test_en_repo_por_prefijo_sin_git(tmp_path):
    raiz = tmp_path / "repo_sin_git"
    (raiz / "sub").mkdir(parents=True)
    assert CD.en_repo(raiz / "sub", raiz) and CD.en_repo(raiz, raiz)
    assert not CD.en_repo(tmp_path / "repo_sin_git_hermano", raiz)


@pytest.mark.parametrize("ruta,codigo", [(None, "CARPETA_NO_DECLARADA"), ("", "CARPETA_NO_DECLARADA"),
                                         ("datos_relativos", "CARPETA_RELATIVA")])
def test_datos_no_declarados_o_relativos(ruta, codigo):
    with pytest.raises(CD.CarpetaNoValida) as e:
        CD.validar_carpeta_datos(ruta)
    assert (e.value.codigo, e.value.rc) == (codigo, 3)


def test_datos_locales_validos_y_evidencia_fuera_del_repo(carpetas):
    datos, evid = carpetas
    assert CD.validar_carpeta_datos(str(datos)) == datos.resolve()
    with pytest.raises(CD.CarpetaNoValida) as e:
        CD.validar_carpeta_datos(str(datos / "no_existe"))
    assert e.value.codigo == "CARPETA_INEXISTENTE"
    with pytest.raises(CD.CarpetaNoValida) as e:
        CD.validar_carpeta_evidencia(str(RAIZ / "data"))
    assert e.value.codigo == "EVIDENCIA_EN_REPOSITORIO"


# ------------------------------------------------------------------ Paso A: carpeta por argumento o entorno
def test_paso_a_argumento_prevalece_sobre_el_entorno(A, monkeypatch, tmp_path, carpetas):
    datos, evid = carpetas
    otra = tmp_path / "otra"
    otra.mkdir()
    monkeypatch.setenv("GAPTO_RV3_DATA_DIR", str(otra))
    monkeypatch.setenv("GAPTO_RV3BIS_EVIDENCIA_DIR", str(evid))
    A.configurar(str(datos), None)
    assert (A.V, A.COMP) == (datos.resolve(), evid.resolve())
    assert (A.RUN06, A.S20) == (datos.resolve() / "entradas" / "RUN06.xlsx", datos.resolve() / "entradas" / "S20.json")
    A.configurar(None, None)
    assert A.V == otra.resolve() and A.INF == otra.resolve() / "informes" / "paso_a"


def test_paso_a_entorno_en_drive_falla(A, monkeypatch, carpetas):
    _, evid = carpetas
    monkeypatch.setenv("GAPTO_RV3_DATA_DIR", r"G:\Datos")
    with pytest.raises(A.CD.CarpetaNoValida):
        A.configurar(None, str(evid))
    assert A.V is None


def _paso_a(*args):
    env = {k: v for k, v in __import__("os").environ.items() if k not in VARIABLES}
    return subprocess.run([sys.executable, "-X", "utf8", str(MV3 / "rv3bis_paso_a.py"), *args], env=env,
                          capture_output=True, text=True, encoding="utf-8", stdin=subprocess.DEVNULL)


@pytest.mark.parametrize("datos,rc,codigo", [(r"G:\Datos\rv3", 4, "DATOS_EN_DRIVE"),
                                             (r"D:\Perfil\Mi unidad\rv3", 4, "DATOS_EN_DRIVE"),
                                             ("REPO", 5, "DATOS_EN_REPOSITORIO")])
def test_paso_a_cli_falla_cerrado_sin_escribir(carpetas, datos, rc, codigo):
    _, evid = carpetas
    datos = str(RAIZ / "data") if datos == "REPO" else datos
    r = _paso_a("preflight", "--compartible", "p.json", "--datos", datos, "--evidencia", str(evid))
    assert r.returncode == rc and r.stderr.strip() == f"carpeta no valida: {codigo}"
    assert "rv3" not in r.stderr and str(RAIZ) not in r.stderr and r.stdout == ""
    assert list(evid.iterdir()) == []


def test_paso_a_cli_sin_carpeta_falla(carpetas):
    _, evid = carpetas
    r = _paso_a("preflight", "--compartible", "p.json", "--evidencia", str(evid))
    assert r.returncode == 3 and "CARPETA_NO_DECLARADA" in r.stderr and list(evid.iterdir()) == []


# ------------------------------------------------------------------ Paso A: entradas locales, sin Drive
def test_paso_a_sin_origen_en_drive_ni_copia():
    codigo = _codigo(MV3 / "rv3bis_paso_a.py")
    for x in ("ORIGEN", "copiar_entradas", "copiar-entradas", "shutil", "90_BACKUPS", "Mi unidad", "G:", "NOM_RUN06"):
        assert x not in codigo, x


def test_paso_a_comprobar_entradas_locales(A, carpetas):
    datos, evid = carpetas
    A.configurar(str(datos), str(evid))
    with pytest.raises(SystemExit) as e:
        A.comprobar_entradas()
    assert e.value.code == 3
    (datos / "entradas").mkdir()
    (datos / "entradas" / "RUN06.xlsx").write_bytes(b"sintetico-run06")
    (datos / "entradas" / "S20.json").write_bytes(b"{}")
    campos = dict((n, (d, v)) for n, d, v in A.comprobar_entradas())
    assert campos["entradas.run06.coincide"] == ("booleano", False) and campos["entradas.s20.coincide"][1] is False
    out = A.SER.construir(A.comprobar_entradas())
    import hashlib
    assert out["entradas.run06.sha256"] == hashlib.sha256(b"sintetico-run06").hexdigest()


# ------------------------------------------------------------------ Paso A: preflight en el HEAD efectivo
def test_paso_a_sin_anclaje_a_708893e():
    codigo = _codigo(MV3 / "rv3bis_paso_a.py")
    assert "708893e" not in codigo and "HEAD_BASE" not in codigo
    assert '"0356"' not in codigo and '"0353"' not in codigo  # los heads salen de la cadena, no de constantes


def test_paso_a_heads_del_head_efectivo(A):
    migs = sorted(p.name[:4] for p in (RAIZ / "migrations").glob("[0-9][0-9][0-9][0-9]_*.sql"))
    texto = (RAIZ / "scripts" / "dev" / "bootstrap_dev_db.py").read_text(encoding="utf-8")
    import re
    envdev = re.search(r'^HEAD_AUTORIZADO_ENVDEV = "(\d{4})"', texto, re.M).group(1)
    assert A.head_fisico() == migs[-1] and A.head_envdev() == envdev
    assert A.heads_preflight() == sorted({migs[-1], envdev})
    assert A.head_efectivo() == _git("rev-parse", "HEAD").stdout.strip()


def test_paso_a_preflight_emite_el_head_efectivo(A, monkeypatch, carpetas):
    datos, evid = carpetas
    A.configurar(str(datos), str(evid))
    monkeypatch.setattr(A, "version_postgresql", lambda: "17.5.0")
    campos = A.preflight()
    d = A.SER.construir(campos, RAIZ)  # el commit debe existir en el repositorio
    assert d["preflight.head_efectivo"] == _git("rev-parse", "HEAD").stdout.strip()
    assert d["preflight.p5_certificada_en_historia"] is True and d["p5.certificada.coincide_con_referencia"] is True
    assert d["preflight.head_fisico"] == A.head_fisico() and d["preflight.head_envdev"] == A.head_envdev()
    for h in A.heads_preflight():
        # 0357 es solo local (decision 10e): sin referencia D-111 en el runner, `declaradas` es False; los demas heads, True
        assert f"cadena.0001_{h}.sha256" in d and d[f"huellas.{h}.declaradas"] is (h != "0357")
    # ninguna migration por encima del head fisico entra en el preflight (antes: sin 0356, cuando main acababa en 0353)
    assert not [k for k in d if k.startswith("migracion.") and k.split(".")[1] > A.head_fisico()]
    # todo lo escrito queda en la carpeta de datos
    assert (datos / "informes" / "paso_a" / "p5_cert_5f33fd1" / "rv3_p5_transformacion.py").is_file()


def test_paso_a_preparar_usa_el_head_efectivo(A, monkeypatch, carpetas):
    datos, evid = carpetas
    A.configurar(str(datos), str(evid))
    cmds = []

    def falso(cmd, nombre, dirp, env=None):
        cmds.append((nombre, cmd))
        if nombre == "01_initdb":  # sin initdb real: solo la carpeta del cluster
            Path(cmd[cmd.index("-D") + 1]).mkdir(parents=True)
        if nombre == "03_replay":
            raise SystemExit(99)
        return 0

    class _Con:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def execute(self, *a, **k):
            class _R:
                def fetchone(self):
                    return (1,)
            return _R()

    monkeypatch.setattr(A, "run_files", falso)
    monkeypatch.setitem(sys.modules, "psycopg", type(sys)("psycopg"))
    sys.modules["psycopg"].connect = lambda *a, **k: _Con()
    with pytest.raises(SystemExit) as e:
        A.preparar("r_t", 54999, A.head_fisico())
    assert e.value.code == 99
    (replay,) = [c for n, c in cmds if n == "03_replay"]
    assert replay[replay.index("--commit") + 1] == _git("rev-parse", "HEAD").stdout.strip()
    assert replay[replay.index("--head") + 1] == A.head_fisico()


@pytest.mark.parametrize("accion", ["hipotecas", "g2"])
def test_paso_a_hipotecas_y_g2_exigen_0354(A, monkeypatch, accion):
    monkeypatch.setattr(A, "head_fisico", lambda raiz=None: "0353")
    with pytest.raises(SystemExit) as e:
        getattr(A, accion)()
    assert e.value.code == 12


def test_paso_a_comparar_exige_dos_nombres(A, carpetas):
    datos, evid = carpetas
    r = _paso_a("comparar", "--compartible", "c.json", "--nombre", "r1", "--datos", str(datos), "--evidencia", str(evid))
    d = json.loads((evid / "c.json").read_text(encoding="ascii"))
    assert r.returncode == 2 and (d["accion.resultado"], d["accion.salida"]) == ("FAIL", 13)
