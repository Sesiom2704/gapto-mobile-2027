# ============================================================
# GAPTO MOBILE 2027
# Fichero: rv3bis_paso_a.py
# Ruta: scripts/migration_v3/rv3bis_paso_a.py
# Version: 0.18.0 (1220 RECON: ejecutar_p8_efectivo anade las reglas RC-R17D/R27/R28 y RC-P7 de RECON_OBS; antes 0.17.0 = reglas RS de las rentas sinteticas de 1220 RENT)
# Descripcion: RV3-bis v1.2 §3 (Paso A, regresion diferencial local NO certificante). Orquesta, sobre replicas
#   desechables locales (<GAPTO_RV3_DATA_DIR>\replicas, 127.0.0.1), el pipeline RV3 SIN cambiarlo: replay de la
#   cadena hasta el head pedido (run_clean_room.py), P5 (transformacion), P6 (COMMIT real, perfil RV3_IMPORT:
#   login no superusuario -> gapto_migrator -> gapto_owner; sin desactivar triggers, constraints ni RLS), P7, P8
#   material, P9 y P11 (replay terminal de P6). Desde 0.8.0 (17f-1) sin guardas SB-13. Todo el detalle va a
#   <GAPTO_RV3_DATA_DIR>\informes\paso_a\<replica>\; el resumen compartible SOLO sale por rv3bis_serializador.py
#   (solo agregados, 17f-2). Las credenciales de la replica salen de PGPASSFILE en la carpeta de datos; el DSN del
#   runner se fija solo dentro del hijo.
#   Subcomandos: comprobar-entradas | preflight | p5-hashes | preparar | cargar | comparar | hipotecas | g2.
#   Sin salida de datos a la consola.
# Version: 0.10.1 (F06 1217r2 INTEG2): un head fisico sin referencia D-111 en el runner (0357, solo local) se declara `declaradas=False` en lugar de abortar con KeyError.
# Version: 0.1.0 (RV3-bis v1.2, mandato 948e1612…; rama rv3bis-banda, no se integra)
# Version: 0.7.1 hipotecas: G2 con las mismas expresiones que fn_validar_cuadro_hipoteca (corrige numeracion)
# Version: 0.7.0 g2: contraste con fn_validar_cuadro_hipoteca (transaccion revertida)
# Version: 0.6.0 hipotecas (§3.5): H(F), G2, garantia, previsiones y sondas revertidas
# Version: 0.5.0 comparar (§3.4): hash por tabla/columna/fila, reglas P8, P5, P7, P9
# Version: 0.7.2 (SB-13 Parte I, AJ-RV3B-40): guarda de entorno rv3bis_guarda_entorno.py como primera instruccion
# Version: 0.4.0 complemento de P7 con el contrato de semillas 0351 (0352..0356 no siembran)
# Version: 0.3.0 P7/P8 con el rol postgres de la replica (READ ONLY; pg_statistic); reanudacion tras P6
# Version: 0.2.0 --raiz: cadena recortada al head (el runner aplica todo migrations/); comprueba runner y SHA por fichero
# Version: 0.8.0 -- 1217e T3-R1 (decision 17f-1, CANDIDATO N1; no se integra): sin las guardas SB-13
#     (rv3bis_guarda_entorno y rv3bis_guarda_destino: estatica, marcador, observar, verificar; codigo SB-8) ni el
#     perimetro gapto-v3copia\privado: la carpeta de datos es GAPTO_RV3_DATA_DIR y los binarios de
#     PostgreSQL salen de GAPTO_PG_BIN y el resumen compartible va a GAPTO_RV3BIS_EVIDENCIA_DIR (sin valores por
#     defecto; main() falla cerrado sin carpeta de datos o de evidencia). La
#     replica sigue siendo local (127.0.0.1) y la salida a consola sigue siendo solo la del serializador.
# Version: 0.9.0 -- 1217e R4-a (decisiones 17h-8 y 17h-9, T-R1-02/03 opcion a; CANDIDATO N1, no se integra).
#     Rebasado sobre main:
#     - preflight contra el HEAD EFECTIVO (git rev-parse HEAD), no contra 708893e (rama rv3bis-banda): emite
#       ese commit, si la P5 certificada (5f33fd1) esta en su historia, el head fisico de su cadena y el
#       HEAD_AUTORIZADO_ENVDEV de su bootstrap; las cadenas y huellas se calculan para esos heads;
#     - la replica se prepara con --commit = HEAD efectivo;
#     - las entradas (RUN06 y S20) se leen de <carpeta de datos>\entradas, donde las deja Moisés:
#       «copiar-entradas» (que copiaba desde Drive, 90_BACKUPS) pasa a «comprobar-entradas» (solo SHA y
#       presencia; no copia de ningun sitio);
#     - la carpeta de datos se pasa con --datos o con GAPTO_RV3_DATA_DIR y la de evidencia con --evidencia o
#       GAPTO_RV3BIS_EVIDENCIA_DIR; rv3bis_carpeta_datos.py falla cerrado si la de datos esta en Drive (rc 4) o
#       en el repositorio (rc 5), antes de leer o escribir nada; nada se resuelve al importar;
#     - «hipotecas» y «g2» exigen el contrato fisico de 0354 (fn_validar_cuadro_hipoteca), que main no tiene:
#       fallan cerrado (salida 12) si la cadena del HEAD efectivo no llega a 0354;
#     - «comparar» recibe los nombres de las dos replicas (--nombre y --nombre-b) en lugar de r0353/r0356.
# Version: 0.10.0 -- 1217k R5 [F06-93] (decision 17k (2), G-EXC-5; CANDIDATO N1, no se integra): «cargar» admite
#     --decisiones-hoja <hoja>; con ella REHUSA (salida 14, antes de transformar o cargar nada) si la hoja ya no valida
#     contra la exploracion vigente (G-EXC-1..3) o si el resultado de la exploracion con decisiones
#     (r1_exploracion_con_decisiones.json) falta, es de otra hoja o deja algun bloqueo (G-EXC-5). Sin la opcion el
#     comportamiento no cambia. La carga de esta funcion sigue siendo la de B0 (no consume exclusiones de S1).
# Version: 0.11.0 -- 1217l R6-F1 [F06-93] (T-R5-01, aprobada en 17l; CANDIDATO N1, no se integra):
#     - con --decisiones-hoja «cargar» carga la fuente EFECTIVA S1 (B0 + filas no equivalentes de la descarga, sin las
#       bajas) transformada con P5-RV3BIS y las exclusiones de la hoja (rv3bis_exclusiones.dataset_efectivo): el MISMO
#       calculo de la exploracion con decisiones; P6, P7, P9 y P11 reciben ESE dataset y P8 reconcilia contra la fuente
#       efectiva sin apartadas (ejecutar_p8_efectivo; rv3_p8_material.py no se modifica). Siguen todos los fallos
#       cerrados de R5 (salida 14) y se anaden: la descarga debe tener el mismo hash semantico que la exploracion con
#       decisiones (S4_GEXC5_FUENTE_DISTINTA) y el recuento de exclusiones debe coincidir (S4_GEXC5_RESULTADO_DISTINTO);
#       hash del dataset distinto del autorizado -> salida 10 antes de abrir P6.
#     - corrige la ruta de la exploracion y del resultado de G-EXC-5: viven en informes\paso_b (Paso B), no en paso_a.
#     - nueva accion «p5-efectiva» (sin base de datos): calcula el hash autorizado del dataset efectivo (solo agregados).
#     Sin --decisiones-hoja el comportamiento es el de 0.10.0 (regresion B0).
# Version: 0.12.0 -- 1217l R6-F4 [F06-93]: nueva accion «cargar-envdev» (la MISMA carga efectiva por DSN sobre
#     gapto2027_dev, local y de puerto declarado; la prepara el guion EJECUTAR_R6_ENVDEV_MOISES.ps1 que lanza Moises):
#     DSN administrativo solo de GAPTO_ENVDEV_ADMIN_DSN (salida 15 si no es local, de otro puerto, sin usuario),
#     comprobaciones previas (superusuario, 0353 presente y 0354 ausente, sin usuarios; salida 16), roles RV3 creados con
#     claves aleatorias solo en memoria y RETIRADOS al terminar (DROP OWNED + DROP ROLE, o NOLOGIN sin clave);
#     «--ensayo» = P6 en ROLLBACK (cargar y cargar-envdev). crear_roles_rv3() se extrae de preparar() (mismas sentencias).
# Version: 0.18.0 -- 1220 RECON [SIN-ID] (decision 17az, T-O3-04): ejecutar_p8_efectivo llama a rv3bis_recon_obs_p7_p8 (reglas_p8 y p7_integridad) sobre las filas de la BD y las
#     anade como reglas (RC-R17D, RC-R27, RC-R28 y RC-P7); un FAIL suyo impide SUPERADO. Solo actua si el dataset trae trazabilidad["recon_obs"]. Sin DDL.
# Version: 0.17.0 -- 1220 RENT [SIN-ID] (decisiones 17aw/17ax/17ao): ejecutar_p8_efectivo llama a rv3bis_rentas_p7_p8 (reglas_p8 y p7_integridad) sobre las filas de la BD y las
#     anade como reglas (RS-R17D, RS-R27, RS-R28, RS-NOI y RS-P7); un FAIL suyo impide SUPERADO. Solo actua si el dataset trae trazabilidad["rentas_sint"]. Sin DDL.
# Version: 0.16.0 -- 1220 O3 [F06-93] (T-O3-01, regla 17ao): ejecutar_p8_efectivo llama a rv3bis_o3_p7_p8 (reglas_p8 y p7_integridad) sobre las filas de la BD y las anade a los
#   resultados (cada una cuenta como regla; FAIL impide SUPERADO). Cambio N1 minimo; el resto de Paso A no cambia.
# Version: 0.15.0 -- 1219 P8GAN [F06-93] (T-P8V-02, decision 17u; CANDIDATO N1, no se integra): la carga EFECTIVA reconcilia P8 con la
#     variante rv3_p8_variante_efectiva.py (esperados R03/R04/R09/R10/R11/R15/R16 derivados de la fuente efectiva, EF-01, R26 condicionado)
#     en lugar de las constantes de B0. preparar_efectiva deja en r["_p8"] la fuente B0 y los ajustes (altas = SOLO_SHEET, bajas =
#     SOLO_SNAPSHOT, apartadas = filas de la fuente efectiva apartadas, por contenedor) y cargar se los pasa a ejecutar_p8_efectivo
#     (parametro p8_ajustes; sin el, el camino es el de 0.14.0 y P8.reconciliar). R10 se ACEPTA y se declara (T-P8V-01: no independiente
#     de P5; lo protege la igualdad material BD = dataset) y R26 de inversion queda INFORMATIVO (T-P8V-03); ambos constan en
#     ev8["aceptaciones_p8"]. rv3_p8_reconciliacion.py y rv3_p8_material.py no se modifican (la variante usa una copia privada).
# Version: 0.14.0 -- 1217o R6-0356 [F06-93] (decision 17o, T-17N-01 opcion a; CANDIDATO N1, no se integra): ENV-DEV esta fisicamente en 0356 y el
#     HEAD_AUTORIZADO_ENVDEV del arbol pasa a 0356. La precondicion de cargar-envdev (head fisico EXACTAMENTE el autorizado, por marcas
#     0353..0356) no cambia de codigo: acepta 0356 y rechaza 0355 o inferior (salida 16); test_rv3_049 lo contrasta con objetos reales.
# Version: 0.13.0 -- 1217n R6-0355 [F06-93] (decision 17n, T-17M-02 opcion a; CANDIDATO N1, no se integra): ENV-DEV esta en el head 0355. La
#     precondicion de cargar-envdev deja de ser «0353 presente y 0354 ausente» y pasa a las MARCAS FISICAS de los heads 0353..0356
#     (SQL_MARCAS_HEAD: columna asociada_vivienda de 0353, fn_validar_cuadro_hipoteca de 0354, ck_contrato_participantes__rol con
#     AGENCIA y ADMINISTRADOR de 0355, fn_borrar_memo_cuadro_hipoteca o triggers *__borrar_memo_g2 de 0356). head_de_marcas() exige
#     un prefijo coherente (cada marca implica las anteriores) y la carga solo se admite si el head fisico es EXACTAMENTE el
#     HEAD_AUTORIZADO_ENVDEV del bootstrap del arbol (salida 16 si ENV-DEV esta en 0353 o en 0356, o es incoherente). Sin literales de head.
# ============================================================
from __future__ import annotations

import argparse
import ast
import datetime as _dt
import hashlib
import importlib.util
import json
import os
import pathlib
import secrets
import subprocess
import sys
import time
import traceback

RAIZ = pathlib.Path(__file__).resolve().parents[2]
MV3 = RAIZ / "scripts" / "migration_v3"
# 0.9.0 (17h-9): las carpetas se fijan en configurar() (argumento o entorno) y se validan antes de usarlas;
# al importar no se resuelve ninguna
V = PRIV = INF = COMP = RUN06 = S20 = INF_B = FUENTE = None
PG = pathlib.Path(os.environ.get("GAPTO_PG_BIN") or "")  # 0.8.0: binarios de PostgreSQL de la replica
# SHA de las entradas de la fuente del 08-12 (solo referencia: se informa si coinciden, no se exige)
SHA_RUN06 = "26210cb7b950f61c7876c9a6a15bbfbd2a557475698c53ba1d056ff4c52f8556"
SHA_S20 = "854d57f196076a64032d9bdedcabdd187423af55fab7856acad6f4a42626aa25"
B0 = "bff68a637d83ce0d8278ffad7a16b378ea195db692028f69adc25454fd05d824"
COMMIT_P5_CERT = "5f33fd1"
HEAD_MINIMO_HIPOTECAS = "0354"  # contrato fisico de §3.5 (fn_validar_cuadro_hipoteca, INV-0354-*)
# 0.13.0: marcas fisicas de los heads 0353..0356 en una base viva (en este orden); se evaluan con una sola consulta
SQL_MARCAS_HEAD = """SELECT
    EXISTS (SELECT 1 FROM information_schema.columns WHERE table_schema = 'gapto'
            AND table_name = 'categorias_financieras' AND column_name = 'asociada_vivienda'),
    EXISTS (SELECT 1 FROM pg_proc p JOIN pg_namespace n ON n.oid = p.pronamespace
            WHERE n.nspname = 'gapto' AND p.proname = 'fn_validar_cuadro_hipoteca'),
    EXISTS (SELECT 1 FROM pg_constraint k WHERE k.conrelid = 'gapto.contrato_participantes'::regclass
            AND k.conname = 'ck_contrato_participantes__rol'
            AND pg_get_constraintdef(k.oid) LIKE '%AGENCIA%' AND pg_get_constraintdef(k.oid) LIKE '%ADMINISTRADOR%'),
    (EXISTS (SELECT 1 FROM pg_proc p JOIN pg_namespace n ON n.oid = p.pronamespace
             WHERE n.nspname = 'gapto' AND p.proname = 'fn_borrar_memo_cuadro_hipoteca')
     OR EXISTS (SELECT 1 FROM pg_trigger t WHERE NOT t.tgisinternal AND t.tgname LIKE '%\\_\\_borrar\\_memo\\_g2'))"""
NUM_HEAD_PRIMERA_MARCA = 353  # la primera marca es la de este head


def head_de_marcas(marcas) -> int | None:
    """0.13.0: head fisico (numero) que declaran las marcas de SQL_MARCAS_HEAD, o None si no hay un prefijo coherente
    (una marca presente sin la anterior, o ninguna: la base no es de la cadena esperada)."""
    m = [bool(x) for x in marcas]
    n = sum(m)
    if n == 0 or m != [True] * n + [False] * (len(m) - n):
        return None
    return NUM_HEAD_PRIMERA_MARCA - 1 + n
AUDITOR_P7P8 = "postgres"  # P7 lee pg_statistic (solo superusuario); P7/P8 abren READ ONLY. La CARGA nunca es superusuario
SHA_P5_CERT = "0299505e330654c0c8a2e1006007fcb420c44f6ea2a63a26f42ad273405b1902"


def _mod(nombre, ruta):
    s = importlib.util.spec_from_file_location(nombre, ruta)
    m = importlib.util.module_from_spec(s)
    sys.modules[nombre] = m
    s.loader.exec_module(m)
    return m


SER = _mod("rv3bis_serializador", MV3 / "rv3bis_serializador.py")
CD = _mod("rv3bis_carpeta_datos", MV3 / "rv3bis_carpeta_datos.py")


def configurar(datos=None, evidencia=None) -> None:
    """0.9.0 (17h-9): carpeta de datos = --datos o GAPTO_RV3_DATA_DIR; evidencia = --evidencia o
    GAPTO_RV3BIS_EVIDENCIA_DIR. Falla cerrado (CD.CarpetaNoValida) si la de datos esta en Drive o en el repo."""
    global V, PRIV, INF, COMP, RUN06, S20, INF_B, FUENTE
    v = CD.validar_carpeta_datos(datos or os.environ.get("GAPTO_RV3_DATA_DIR"))
    comp = CD.validar_carpeta_evidencia(evidencia or os.environ.get("GAPTO_RV3BIS_EVIDENCIA_DIR"))
    V = PRIV = v
    INF = PRIV / "informes" / "paso_a"
    INF_B = PRIV / "informes" / "paso_b"  # 0.11.0: exploracion, resultado con decisiones y b2_delta (Paso B)
    FUENTE = PRIV / "fuente"
    COMP = comp
    RUN06 = PRIV / "entradas" / "RUN06.xlsx"
    S20 = PRIV / "entradas" / "S20.json"


def datos_validos() -> bool:
    """0.9.0: configurar() ya valido las dos carpetas; aqui solo se comprueba que se llamo."""
    return V is not None and COMP is not None and V.is_dir() and COMP.is_dir()


def _git(*a) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-C", str(RAIZ), *a], capture_output=True, text=True)


def head_efectivo() -> str:
    """0.9.0 (17h-9): el commit en el que se ejecuta el Paso A (no una constante de otra rama)."""
    return _git("rev-parse", "HEAD").stdout.strip()


def head_fisico(raiz: pathlib.Path = RAIZ) -> str:
    return max(m.name[:4] for m in (raiz / "migrations").glob("[0-9][0-9][0-9][0-9]_*.sql"))


def head_envdev(raiz: pathlib.Path = RAIZ) -> str:
    """HEAD_AUTORIZADO_ENVDEV del bootstrap del HEAD efectivo, leido por AST (sin importarlo)."""
    arbol = ast.parse((raiz / "scripts" / "dev" / "bootstrap_dev_db.py").read_text(encoding="utf-8"))
    for n in arbol.body:
        if isinstance(n, ast.Assign) and any(getattr(t, "id", None) == "HEAD_AUTORIZADO_ENVDEV" for t in n.targets):
            return n.value.value
    raise SystemExit(14)


def heads_preflight() -> list:
    return sorted({head_envdev(), head_fisico()})


def version_postgresql() -> str:
    ver = subprocess.run([str(PG / "postgres.exe"), "--version"], capture_output=True, text=True).stdout.split()[-1]
    return ver + ".0" if ver.count(".") == 1 else ver


def sha(p: pathlib.Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def utc() -> str:
    return _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def guardar(p: pathlib.Path, d) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(d, ensure_ascii=False, indent=1, default=str), encoding="utf-8")


def dsn(puerto: int, base: str, usuario: str) -> str:
    return f"host=127.0.0.1 port={puerto} dbname={base} user={usuario}"  # la clave sale de PGPASSFILE


def pgpass_add(puerto: int, usuario: str, clave: str) -> None:
    f = PRIV / "pgpass.conf"
    lineas = [l for l in (f.read_text(encoding="utf-8").splitlines() if f.exists() else [])
              if not l.startswith(f"127.0.0.1:{puerto}:*:{usuario}:")]
    lineas.append(f"127.0.0.1:{puerto}:*:{usuario}:{clave}")
    f.write_text("\n".join(lineas) + "\n", encoding="utf-8")


def run_files(cmd, nombre: str, dirp: pathlib.Path, env=None) -> int:
    dirp.mkdir(parents=True, exist_ok=True)
    with open(dirp / f"{nombre}.salida", "wb") as o, open(dirp / f"{nombre}.errores", "wb") as e:
        return subprocess.run(cmd, stdin=subprocess.DEVNULL, stdout=o, stderr=e, close_fds=True,
                              env=env if env is not None else os.environ.copy()).returncode


# ------------------------------------------------------------------ entradas (sin leerlas)
def comprobar_entradas() -> list:
    """0.9.0 (17h-9): las entradas ya estan en <carpeta de datos>\\entradas (las deja Moisés). No se copian de
    ningun sitio y nunca se leen de Drive; solo se comprueba que estan y su SHA-256."""
    if not (RUN06.is_file() and S20.is_file()):
        raise SystemExit(3)
    return [("entradas.run06.sha256", "hash_fichero", str(RUN06)), ("entradas.s20.sha256", "hash_fichero", str(S20)),
            ("entradas.run06.coincide", "booleano", sha(RUN06) == SHA_RUN06),
            ("entradas.s20.coincide", "booleano", sha(S20) == SHA_S20), ("entradas.utc", "utc", utc())]


# ------------------------------------------------------------------ preflight (§3.1; sin datos)
def preflight() -> list:
    git = lambda *a: _git(*a).stdout.strip()
    heads = heads_preflight()
    campos = [("preflight.head_efectivo", "commit", head_efectivo()),  # 0.9.0 (17h-9)
              ("preflight.p5_certificada_en_historia", "booleano",
               _git("merge-base", "--is-ancestor", COMMIT_P5_CERT, "HEAD").returncode == 0),
              ("preflight.head_fisico", "head", head_fisico()), ("preflight.head_envdev", "head", head_envdev()),
              ("preflight.arbol_limpio", "booleano", git("status", "--porcelain", "--", "migrations",
                                                         "scripts/postgres", "scripts/migration_v3/rv3_p5_transformacion.py",
                                                         "scripts/migration_v3/rv3_p6_carga.py",
                                                         "scripts/migration_v3/rv3_p7_integridad.py",
                                                         "scripts/migration_v3/rv3_p8_material.py",
                                                         "scripts/migration_v3/rv3_p8_reconciliacion.py",
                                                         "scripts/migration_v3/rv3_p9_runtime.py",
                                                         "scripts/migration_v3/rv3_fuente.py") == "")]
    migs = sorted((RAIZ / "migrations").glob("[0-9][0-9][0-9][0-9]_*.sql"))
    for m in migs:
        campos.append((f"migracion.{m.name[:4]}.sha256", "hash_fichero", str(m)))
    for h in heads:
        cadena = hashlib.sha256("".join(sha(m) for m in migs if m.name[:4] <= h).encode()).hexdigest()
        campos += [(f"cadena.0001_{h}.sha256", "hash", cadena),
                   (f"cadena.0001_{h}.n", "entero", sum(1 for m in migs if m.name[:4] <= h))]
    dcert = INF / "p5_cert_5f33fd1"
    if not dcert.exists():
        dcert.mkdir(parents=True)
        for f in git("ls-tree", "--name-only", COMMIT_P5_CERT, "scripts/migration_v3/").splitlines():
            (dcert / pathlib.Path(f).name).write_bytes(subprocess.run(
                ["git", "-C", str(RAIZ), "show", f"{COMMIT_P5_CERT}:{f}"], capture_output=True).stdout)
    cert = dcert / "rv3_p5_transformacion.py"
    campos += [("p5.head_base.sha256", "hash_fichero", str(MV3 / "rv3_p5_transformacion.py")),
               ("p5.certificada.sha256", "hash_fichero", str(cert)),
               ("p5.certificada.coincide_con_referencia", "booleano", sha(cert) == SHA_P5_CERT)]
    for n in ("rv3_p5_transformacion", "rv3_p6_carga", "rv3_p7_integridad", "rv3_p8_material", "rv3_p8_reconciliacion",
              "rv3_p9_runtime", "rv3_fuente"):
        campos.append((f"script.{n}.sha256", "hash_fichero", str(MV3 / f"{n}.py")))
    P7 = _mod("rv3_p7_integridad", MV3 / "rv3_p7_integridad.py")
    for h in heads:
        try:
            ref = P7.huellas_referencia(h) or {}
        except KeyError:                       # head sin referencia D-111 en el runner (p. ej. 0357, solo local, 10e)
            ref = {}
        hh = hashlib.sha256(json.dumps(ref, sort_keys=True).encode()).hexdigest()
        campos += [(f"huellas.{h}.declaradas", "booleano", bool(ref)), (f"huellas.{h}.sha256", "hash", hh)]
    campos += [("postgresql.version", "version", version_postgresql()),
               ("runner.sha256", "hash_fichero", str(RAIZ / "scripts" / "postgres" / "run_clean_room.py")),
               ("preflight.utc", "utc", utc())]
    return campos


# ------------------------------------------------------------------ replicas
ROLES_RV3 = ("rv3bis_import", "rv3bis_auditor", "rv3bis_probe")


def crear_roles_rv3(c, base: str, claves: dict) -> dict:
    """Roles de la carga RV3 (RV3_IMPORT, auditoria sin RLS, sonda de runtime) con las concesiones de siempre; devuelve
    {rol: rolsuper}. 0.12.0: extraido de preparar() para que replica y ENV-DEV usen exactamente las mismas sentencias."""
    from psycopg import sql
    for rol, extra in (("rv3bis_import", "NOBYPASSRLS"), ("rv3bis_auditor", "BYPASSRLS"), ("rv3bis_probe", "BYPASSRLS")):
        c.execute(sql.SQL("CREATE ROLE {} LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE " + extra + " PASSWORD {}")
                  .format(sql.Identifier(rol), sql.Literal(claves[rol])))
        c.execute(sql.SQL("GRANT pg_read_all_settings, pg_monitor TO {}").format(sql.Identifier(rol)))
    c.execute("GRANT gapto_migrator TO rv3bis_import WITH INHERIT FALSE, SET TRUE")
    c.execute("GRANT USAGE ON SCHEMA gapto TO rv3bis_auditor, rv3bis_probe")
    c.execute("GRANT SELECT ON ALL TABLES IN SCHEMA gapto TO rv3bis_auditor, rv3bis_probe")
    c.execute("GRANT gapto_runtime TO rv3bis_probe WITH INHERIT FALSE, SET TRUE")
    c.execute(f"GRANT CONNECT ON DATABASE {base} TO rv3bis_import, rv3bis_auditor, rv3bis_probe")
    return {r: c.execute("SELECT rolsuper FROM pg_roles WHERE rolname=%s", (r,)).fetchone()[0] for r in ROLES_RV3}


def retirar_roles_rv3(dsn_admin_base: str) -> dict:
    """ENV-DEV: tras la carga los roles de RV3 no se quedan en el cluster. Con el administrador, en la base de la carga:
    DROP OWNED (quita sus concesiones) y DROP ROLE; si alguno no se puede borrar, queda NOLOGIN sin clave. Devuelve
    {rol: 'BORRADO' | 'NOLOGIN' | 'AUSENTE'} (solo codigos)."""
    import psycopg
    from psycopg import sql
    out = {}
    with psycopg.connect(dsn_admin_base, autocommit=True) as c:
        for rol in ROLES_RV3:
            if c.execute("SELECT 1 FROM pg_roles WHERE rolname=%s", (rol,)).fetchone() is None:
                out[rol] = "AUSENTE"
                continue
            try:
                c.execute(sql.SQL("DROP OWNED BY {}").format(sql.Identifier(rol)))
                c.execute(sql.SQL("DROP ROLE {}").format(sql.Identifier(rol)))
                out[rol] = "BORRADO"
            except Exception:  # noqa: BLE001 - se deja inutilizable en vez de borrado
                c.execute(sql.SQL("ALTER ROLE {} NOLOGIN PASSWORD NULL").format(sql.Identifier(rol)))
                out[rol] = "NOLOGIN"
    return out


def preparar(nombre: str, puerto: int, head: str, raiz_cadena: pathlib.Path = RAIZ) -> list:
    d = V / "replicas" / nombre
    dp = INF / nombre
    if d.exists():
        raise SystemExit(5)
    clave = secrets.token_urlsafe(24)
    pw = PRIV / f"pw_{nombre}_postgres.txt"
    pw.write_text(clave, encoding="utf-8")
    pgpass_add(puerto, "postgres", clave)
    if run_files([str(PG / "initdb.exe"), "-D", str(d), "-U", "postgres", "-A", "scram-sha-256", f"--pwfile={pw}",
                  "-E", "UTF8", "--locale=C"], "01_initdb", dp):
        raise SystemExit(6)
    with open(d / "postgresql.conf", "a", encoding="utf-8") as f:
        f.write(f"\nport = {puerto}\nlisten_addresses = '127.0.0.1'\ntimezone = 'UTC'\nlog_timezone = 'UTC'\n"
                "logging_collector = on\nlog_directory = 'log'\nlog_error_verbosity = terse\n"
                "log_min_error_statement = panic\nmax_connections = 100\n")
    if run_files([str(PG / "pg_ctl.exe"), "start", "-D", str(d), "-w", "-t", "60"], "02_pgctl_start", dp):
        raise SystemExit(7)
    import psycopg
    adm = dsn(puerto, "postgres", "postgres")
    base = f"rv3bis_{nombre}"
    with psycopg.connect(adm, autocommit=True) as c:
        c.execute(f"CREATE DATABASE {base}")
    with psycopg.connect(dsn(puerto, base, "postgres"), autocommit=True) as c:
        oid_base = c.execute("SELECT oid FROM pg_database WHERE datname = current_database()").fetchone()[0]
    esperado = {"host": "127.0.0.1", "puerto": puerto, "base": base, "oid_base": oid_base}
    guardar(PRIV / "clusters" / f"{nombre}.json", {"esperado": esperado, "head": head, "puerto": puerto})
    env = os.environ.copy()
    env["GAPTO_CLEANROOM_URL"] = f"postgresql://postgres@127.0.0.1:{puerto}/{base}"  # solo en este hijo
    # la cadena aplicada es la de raiz_cadena/migrations (worktree del HEAD efectivo recortado al head pedido);
    # el runner es byte a byte el del HEAD efectivo (se comprueba)
    runner = raiz_cadena / "scripts" / "postgres" / "run_clean_room.py"
    migs = sorted((raiz_cadena / "migrations").glob("*.sql"))
    if sha(runner) != sha(RAIZ / "scripts" / "postgres" / "run_clean_room.py") or migs[-1].name[:4] != head             or any(sha(m) != sha(RAIZ / "migrations" / m.name) for m in migs):
        raise SystemExit(9)
    cadena = hashlib.sha256("".join(sha(m) for m in migs).encode()).hexdigest()
    rc = run_files([sys.executable, "-I", str(runner), "--head", head,
                    "--commit", head_efectivo(), "--manifiesto", str(dp / "03_replay_manifest.json")], "03_replay", dp, env)
    if rc:
        raise SystemExit(8)
    # roles de la replica (credenciales solo de esta replica, en privado)
    cl = {}
    for rol in ROLES_RV3:
        cl[rol] = secrets.token_urlsafe(24)
        pgpass_add(puerto, rol, cl[rol])
    with psycopg.connect(dsn(puerto, base, "postgres"), autocommit=True) as c:
        sup = crear_roles_rv3(c, base, cl)
    return [(f"{nombre}.head", "head", head), (f"{nombre}.puerto", "entero", puerto),
            (f"{nombre}.replay_rc", "entero", rc), (f"{nombre}.cadena.sha256", "hash", cadena),
            (f"{nombre}.cadena.n", "entero", len(migs)), (f"{nombre}.oid_base", "entero", esperado["oid_base"]),
            (f"{nombre}.import_superusuario", "booleano", sup["rv3bis_import"]),
            (f"{nombre}.utc", "utc", utc())]


ENVDEV_BASE = "gapto2027_dev"
_DSN_ENVDEV: dict = {}  # solo en memoria del proceso: DSN por rol de la carga en ENV-DEV (nunca a disco ni a consola)


def es_envdev(nombre: str) -> bool:
    return nombre.startswith("envdev_")


def _esperado(nombre: str) -> tuple[dict, int, str]:
    if es_envdev(nombre):
        return {"base": ENVDEV_BASE}, _DSN_ENVDEV["puerto"], head_envdev()
    j = json.loads((PRIV / "clusters" / f"{nombre}.json").read_text(encoding="utf-8"))
    return j["esperado"], j["puerto"], j["head"]


def _guarda(nombre: str, rol: str) -> str:
    """0.8.0 (17f-1): solo compone el DSN local de la replica; sin la verificacion de destino SB-13."""
    if es_envdev(nombre):
        return _DSN_ENVDEV[rol]
    esp, puerto, _ = _esperado(nombre)
    return dsn(puerto, esp["base"], rol)


def descarga_xlsx() -> pathlib.Path:
    """0.11.0: la descarga S1 de la que sale la fuente efectiva (misma eleccion que Paso B)."""
    fs = sorted(p for p in FUENTE.iterdir() if p.is_file())
    if len(fs) != 2:
        raise SystemExit(20)
    return next(f for f in fs if f.suffix.lower() == ".xlsx")


def preparar_efectiva(decisiones_hoja) -> tuple:
    """0.11.0 (T-R5-01): G-EXC-1..5 y dataset de la carga EFECTIVA, antes de abrir ninguna replica. Cualquier fallo
    cerrado -> salida 14. Devuelve (P5, dataset, fuente de P8, exclusiones, resultado de la exploracion)."""
    EXC = _mod("rv3bis_exclusiones", MV3 / "rv3bis_exclusiones.py")
    hoja = pathlib.Path(decisiones_hoja)
    try:
        excl = EXC.exigir_resultado_limpio(INF_B / EXC.NOMBRE_RESULTADO, hoja, INF_B / "r1_exploracion.json")
        resultado = json.loads((INF_B / EXC.NOMBRE_RESULTADO).read_text(encoding="utf-8"))
        import io
        import openpyxl
        P1B = _mod("rv3_p1b_manifest_s1", MV3 / "rv3_p1b_manifest_s1.py")
        S1M = _mod("rv3_s1_suplementario", MV3 / "rv3_s1_suplementario.py")
        P5 = _mod("rv3bis_p5_transformacion", MV3 / "rv3bis_p5_transformacion.py")
        fu = P5.fu
        xlsx = descarga_xlsx()
        wb = openpyxl.load_workbook(io.BytesIO(xlsx.read_bytes()), read_only=True, data_only=True)
        EXC.exigir_misma_fuente(resultado, P1B.hash_semantico(P1B.estado_semantico(wb)))
        fuente_b0 = fu.cargar_b0(RUN06)
        deltas = [d for d in json.loads((INF_B / "b2_delta.json").read_text(encoding="utf-8"))["deltas"]
                  if d["tipo"] in ("MODIFICADA", "SOLO_SHEET", "SOLO_SNAPSHOT")]
        comb, clases = S1M.fuente_efectiva(fu, fuente_b0, fu.cargar_s1(xlsx), deltas)
        ds, fuente, r = EXC.dataset_efectivo(P5, comb, clases, fu.p1.sha256_fichero(RUN06),
                                             P5.cargar_decisiones(S20), excl, resultado)
        r["_p8"] = ajustes_p8(fuente_b0, comb, deltas, r["apartadas"])  # 0.15.0: insumos de la variante P8
    except EXC.ErrorExclusion:
        raise SystemExit(14) from None
    return P5, ds, fuente, excl, r


def ajustes_p8(fuente_b0: dict, comb: dict, deltas: list, apartadas) -> dict:
    """0.15.0: ajustes de la variante P8 por contenedor: altas (SOLO_SHEET), bajas (SOLO_SNAPSHOT) y apartadas (filas de la
    fuente efectiva que no llegan a la BD; el mismo criterio que rv3bis_exclusiones.fuente_sin_apartadas)."""
    altas, bajas, apart = {}, {}, {}
    for d in deltas:
        destino = altas if d["tipo"] == "SOLO_SHEET" else bajas if d["tipo"] == "SOLO_SNAPSHOT" else None
        if destino is not None:
            destino[d["contenedor"]] = destino.get(d["contenedor"], 0) + 1
    ap = set(apartadas)
    for c, regs in comb.items():
        n = sum(1 for k in regs if f"{c}/{k}" in ap)
        if n:
            apart[c] = n
    return {"fuente_b0": fuente_b0, "ajustes": {"altas": altas, "bajas": bajas, "apartadas": apart}}


def ejecutar_p8_efectivo(P8M, P8, P5, dsn: str, run06, ds, fuente: dict, hash_autorizado: str, r25, p8_ajustes=None) -> dict:
    """0.11.0: P8 material de la carga efectiva. Igual que rv3_p8_material.ejecutar (que no se modifica) salvo que el
    dataset regenerado y la fuente de R01..R26 son los de la fuente EFECTIVA con exclusiones, no los de B0."""
    import openpyxl
    import psycopg
    ev = {"p5_version": P5.VERSION, "hash_dataset": ds.hash(), "hash_autorizado": hash_autorizado,
          "fuente": "S1_EFECTIVA"}
    if ev["hash_dataset"] != hash_autorizado:
        ev.update(veredicto="NO_SUPERADO", motivo="S7_HASH_DATASET_DISTINTO")
        return ev
    with psycopg.connect(dsn) as c:
        c.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
        material = P8M.leer_material(P5, c)
        ev["xid_asignado"] = c.execute("SELECT pg_current_xact_id_if_assigned()").fetchone()[0]
        c.rollback()
    ev["filas_materiales"] = sum(len(v) for v in material.values())
    cuant = {}
    ev["igualdad_material"] = P8M.comparar_celdas(P5, material, ds, cuant)
    ev["cuantizacion_numeric_fisica"] = cuant
    dm = P8M.dataset_material(P5, material, ds)
    wb = openpyxl.load_workbook(run06, read_only=True)
    conteo = {ws.title: sum(1 for i, row in enumerate(ws.iter_rows(values_only=True))
                            if i and any(v not in (None, "") for v in row))
              for ws in wb.worksheets if not ws.title.startswith("00_")}
    res = P8.reconciliar(P5, dm, fuente, conteo)
    if p8_ajustes is not None:  # 0.15.0: variante efectiva (T-P8V-02): esperados derivados de la fuente efectiva
        VAR = _mod("rv3_p8_variante_efectiva", MV3 / "rv3_p8_variante_efectiva.py")
        var = VAR.reconciliar_efectiva(P5, dm, fuente, conteo, fuente_b0=p8_ajustes["fuente_b0"], ds_p5=ds,
                                       ajustes=p8_ajustes["ajustes"], r25=r25)
        coh = var["coherencia"]
        res = var["resultados"] + [coh]  # EF-01 cuenta como una regla mas: un FAIL suyo impide SUPERADO
        # 0.16.0 (1220 O3, T-O3-01, RV3-D007): reglas P8/P7 de los hechos INFERIDOS, sobre las FILAS DE LA BD (dm); cada una cuenta como
        # una regla mas y un FAIL suyo impide SUPERADO. rv3bis_o3_p7_p8.py es un artefacto aparte (P7/P8 certificados sin tocar).
        if "recurrentes_o3" in ds.trazabilidad:  # solo el P5-RV3BIS con la reconstruccion O3 (el P5 certificado no la trae)
            O3 = _mod("rv3bis_o3_p7_p8", MV3 / "rv3bis_o3_p7_p8.py")
            res = res + O3.reglas_p8(dm.filas, P5.CORTE_D, P5.FECHA_INICIO_LEDGER, P5.TIPOS_HECHO_SEED)
            p7o3 = O3.p7_integridad(dm.filas)
            res = res + [P8._r("O3-P7", "integridad de vinculos de los hechos inferidos", {}, p7o3.get("fallos"),
                               P8.PASS if not p7o3.get("fallos") else P8.FAIL, "RV3-D007: sobre la BD cargada")]
        if "rentas_sint" in ds.trazabilidad:  # 0.17.0 (1220 RENT, RENTAS_SINT): reglas de las rentas sinteticas sobre las filas de la BD
            RSR = _mod("rv3bis_rentas_p7_p8", MV3 / "rv3bis_rentas_p7_p8.py")
            res = res + RSR.reglas_p8(dm.filas, P5.CORTE_D, P5.FECHA_INICIO_LEDGER, P5.TIPOS_HECHO_SEED)
            p7rs = RSR.p7_integridad(dm.filas)
            res = res + [P8._r("RS-P7", "integridad de vinculos de las rentas sinteticas", {}, p7rs.get("fallos"),
                               P8.PASS if not p7rs.get("fallos") else P8.FAIL, "RENTAS_SINT: sobre la BD cargada")]
        if "recon_obs" in ds.trazabilidad:  # 0.18.0 (1220 RECON, T-O3-04): reglas de los hechos RECON_OBS sobre las filas de la BD
            RCR = _mod("rv3bis_recon_obs_p7_p8", MV3 / "rv3bis_recon_obs_p7_p8.py")
            res = res + RCR.reglas_p8(dm.filas, P5.CORTE_D, P5.FECHA_INICIO_LEDGER, P5.TIPOS_HECHO_SEED)
            p7rc = RCR.p7_integridad(dm.filas)
            res = res + [P8._r("RC-P7", "integridad de vinculos de los hechos recon", {}, p7rc.get("fallos"),
                               P8.PASS if not p7rc.get("fallos") else P8.FAIL, "RECON_OBS: sobre la BD cargada")]
        ev.update(variante_p8=var["variante"], coherencia_ef01=coh, esperados_origen=var["esperados_origen"],
                  aceptaciones_p8={"R10": "T-P8V-01: esperado derivado del dataset P5 efectivo (no independiente de P5); "
                                          "lo protege la igualdad material BD = dataset",
                                   "R26": "T-P8V-03: informativo; las tablas de inversion solo se clasifican con "
                                          "SIN_INVERSIONES_17F del P5 efectivo y 0 filas en la BD"})
    r26 = next(r for r in res if r["id"] == "R26")
    if isinstance(r26.get("obtenido"), dict):
        r26["obtenido"]["evidencia_por_origen"] = P8._por_origen(wb, dm)
    if r25 is not None:
        i = next(n for n, r in enumerate(res) if r["id"] == "R25")
        res[i] = P8._r("R25", "huellas D-111 identicas pre/post", "identicas", r25,
                       P8.PASS if not r25.get("diferencias") else P8.FAIL, "certificado por P7 sobre la carga P6")
    ev["resultados"] = res
    ev["resumen"] = {e: sum(1 for r in res if r["estado"] == e) for e in (P8.PASS, P8.DELTA, P8.FAIL, P8.PEND)}
    ok = (not ev["igualdad_material"] and ev["xid_asignado"] is None and ev["resumen"][P8.FAIL] == 0
          and ev["resumen"][P8.PEND] == 0)
    ev["veredicto"] = "SUPERADO" if ok else "NO_SUPERADO"
    return ev


def p5_efectiva(decisiones_hoja) -> list:
    """0.11.0: hash autorizado del dataset de la carga efectiva (sin base de datos). Solo agregados."""
    EXC = _mod("rv3bis_exclusiones", MV3 / "rv3bis_exclusiones.py")
    P5, ds, _fuente, excl, r = preparar_efectiva(decisiones_hoja)
    guardar(INF / "05_p5_efectiva.json", {"version": P5.VERSION, "hash_dataset": ds.hash(), "recuentos": ds.recuentos(),
                                           "pendientes": ds.pendientes})
    return [("p5.efectiva.version", "version", P5.VERSION), ("p5.efectiva.hash_dataset", "hash", ds.hash()),
            ("p5.efectiva.pendientes", "entero", len(ds.pendientes)),
            ("p5.efectiva.filas", "entero", sum(len(f) for f in ds.filas.values()))
            ] + EXC.campos_compartibles(excl, r, pathlib.Path(decisiones_hoja), INF_B / "r1_exploracion.json")


def cargar(nombre: str, hash_autorizado: str, decisiones_hoja=None, ensayo: bool = False) -> list:
    efectiva = None
    if decisiones_hoja is not None:  # G-EXC-5 y dataset efectivo: antes de transformar, cargar o abrir ninguna replica
        efectiva = preparar_efectiva(decisiones_hoja)
    esp, puerto, head = _esperado(nombre)
    dp = INF / nombre
    P6 = _mod("rv3_p6_carga", MV3 / "rv3_p6_carga.py")
    P7 = _mod("rv3_p7_integridad", MV3 / "rv3_p7_integridad.py")
    P8M = _mod("rv3_p8_material", MV3 / "rv3_p8_material.py")
    P9 = _mod("rv3_p9_runtime", MV3 / "rv3_p9_runtime.py")
    t0 = time.time()
    if efectiva is not None:
        P5, ds, fuente_p8, excl, rexp = efectiva
    else:
        P5 = _mod("rv3_p5_transformacion", MV3 / "rv3_p5_transformacion.py")
        b0 = P5.fu.cargar_b0(RUN06)
        dec = P5.cargar_decisiones(S20)
        ds = P5.transformar(b0, P5.fu.p1.sha256_fichero(RUN06), modo_lab=False, decisiones=dec)
    h = ds.hash()
    guardar(dp / "10_p5.json", {"version": P5.VERSION, "hash_dataset": h, "recuentos": ds.recuentos(),
                                "pendientes": ds.pendientes, "ledger": ds.ledger,
                                "fuente": "S1_EFECTIVA" if efectiva is not None else "B0"})
    if h != hash_autorizado:
        raise SystemExit(10)
    previo = dp / "11_p6.json"
    if previo.exists():  # reanudacion: P6 ya confirmo en esta replica; no se recarga (P11 lo comprueba)
        ev6 = {**json.loads(previo.read_text(encoding="utf-8")), "reanudada": True}
        if ev6.get("commit") != "COMMIT" or ev6.get("txid_confirmado") != "committed":
            raise SystemExit(11)
    else:
        d_imp = _guarda(nombre, "rv3bis_import")
        d_aud = _guarda(nombre, "rv3bis_auditor")
        ev6 = P6.ejecutar(P5, ds, d_imp, not ensayo, d_aud)
        if ensayo:  # 0.12.0: ensayo de P6 (ROLLBACK): se comprueba virginidad, carga y comprobaciones previas al COMMIT
            return [(f"{nombre}.carga.ensayo", "booleano", True),
                    (f"{nombre}.p6.ensayo_rollback", "booleano", str(ev6.get("commit", "")).startswith("ROLLBACK")),
                    (f"{nombre}.p5.hash_dataset", "hash", h), (f"{nombre}.p5.pendientes", "entero", len(ds.pendientes)),
                    (f"{nombre}.p6.filas_insertadas", "entero", int(ev6.get("filas_insertadas") or 0)),
                    (f"{nombre}.segundos", "entero", int(time.time() - t0)), (f"{nombre}.utc", "utc", utc())]
        guardar(previo, ev6)
        if es_envdev(nombre):  # el owner de la carga es un UUID sintetico de la carga: queda en la carpeta privada
            (dp / "owner_cargado.txt").write_text(str(ds.owner), encoding="utf-8")
    esperado7 = {"mapeos": len(ds.filas["mapeos_importacion"]), "hechos": len(ds.filas["hechos_financieros"]),
                 "registros_origen": len(ds.filas["registros_origen_importacion"])}
    ev7 = P7.auditar(_guarda(nombre, AUDITOR_P7P8), "gapto", ev6["txid"], esperado7,
                     P7.huellas_referencia(head), head)
    guardar(dp / "12_p7.json", ev7)
    import psycopg
    # complemento (P7 no se modifica): 0352..0356 no siembran tipos_hecho ni metricas_definicion, asi que el
    # contrato de semillas vigente es el de 0351; se evalua check_sin_cambios con el en READ ONLY
    with psycopg.connect(_guarda(nombre, AUDITOR_P7P8)) as c:
        c.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
        comp = P7.check_sin_cambios(c, "gapto", ev6["txid"], "0351")
        c.rollback()
    guardar(dp / "12b_p7_complemento_semillas_0351.json", comp)
    solo_decl = ev7.get("fallos") == ["sin_cambios"] and         list((ev7.get("sin_cambios") or {}).get("violaciones") or {}) == ["head_sin_semillas_declaradas"]
    if efectiva is not None:
        P8 = _mod("rv3_p8_reconciliacion", MV3 / "rv3_p8_reconciliacion.py")
        ev8 = ejecutar_p8_efectivo(P8M, P8, P5, _guarda(nombre, AUDITOR_P7P8), RUN06, ds, fuente_p8, hash_autorizado,
                                   ev7.get("R25"), rexp.get("_p8"))
    else:
        ev8 = P8M.ejecutar(_guarda(nombre, AUDITOR_P7P8), RUN06, S20, hash_autorizado, ev7.get("R25"))
    guardar(dp / "13_p8.json", ev8)
    d_pr = _guarda(nombre, "rv3bis_probe")
    ev9 = P9.ejecutar(d_pr, ds.owner)
    with psycopg.connect(d_pr, autocommit=True) as c:
        ev9["acl_0351"] = P9.sonda_acl(c, "0351")
    guardar(dp / "14_p9.json", ev9)
    ev11 = P6.ejecutar(P5, ds, _guarda(nombre, "rv3bis_import"), True)
    guardar(dp / "15_p11.json", ev11)
    r = ev8.get("resumen") or {}
    rep = (ev11.get("replay") or {}).get("resultado")
    extra = []
    if efectiva is not None:
        EXC = _mod("rv3bis_exclusiones", MV3 / "rv3bis_exclusiones.py")
        extra = [(f"{nombre}.carga.fuente_s1_efectiva", "booleano", True)] + EXC.campos_compartibles(
            excl, rexp, pathlib.Path(decisiones_hoja), INF_B / "r1_exploracion.json")
    return extra + [(f"{nombre}.head", "head", head), (f"{nombre}.p5.hash_dataset", "hash", h),
            (f"{nombre}.p6.reanudada", "booleano", previo.exists() and "reanudada" in ev6),
            (f"{nombre}.p5.pendientes", "entero", len(ds.pendientes)),
            (f"{nombre}.p6.commit", "codigo", "PASS" if ev6.get("commit") == "COMMIT"
             and ev6.get("txid_confirmado") == "committed" else "FAIL"),
            (f"{nombre}.p7.veredicto", "codigo", "PASS" if ev7.get("veredicto") == "SUPERADO" else "FAIL"),
            (f"{nombre}.p7.fallos", "entero", len(ev7.get("fallos") or [])),
            (f"{nombre}.p7.unico_fallo_head_sin_semillas_declaradas", "booleano", solo_decl),
            (f"{nombre}.p7.complemento_semillas_0351_sin_violaciones", "booleano", not comp.get("violaciones")),
            (f"{nombre}.p7.r25_sin_diferencias", "booleano", not (ev7.get("R25") or {}).get("diferencias")),
            (f"{nombre}.p8.veredicto", "codigo", "PASS" if ev8.get("veredicto") == "SUPERADO" else "FAIL"),
            (f"{nombre}.p8.pass", "entero", int(r.get("PASS", -1))),
            (f"{nombre}.p8.delta_clasificado", "entero", int(r.get("DELTA_CLASIFICADO", -1))),
            (f"{nombre}.p8.fail", "entero", int(r.get("FAIL", -1))),
            (f"{nombre}.p8.pendiente", "entero", int(r.get("PENDIENTE_FASE", -1))),
            (f"{nombre}.p8.igualdad_material_sin_diferencias", "booleano", not ev8.get("igualdad_material")),
            (f"{nombre}.p9.veredicto", "codigo", "PASS" if ev9.get("veredicto") == "SUPERADO" else "FAIL"),
            (f"{nombre}.p9.acl_contrato_0330", "codigo", ev9["acl"]["resultado"]),
            (f"{nombre}.p9.acl_contrato_0351", "codigo", ev9["acl_0351"]["resultado"]),
            (f"{nombre}.p9.rls", "codigo", ev9["rls"]["resultado"]),
            (f"{nombre}.p9.probe_a", "codigo", ev9["R_RV3_016"]["probe_A_delete_directo"]["resultado"]),
            (f"{nombre}.p9.carga_intacta", "booleano", bool(ev9.get("carga_intacta"))),
            (f"{nombre}.p11", "codigo", rep if rep == "YA_APLICADA_SIN_CAMBIOS" else "FAIL"),
            (f"{nombre}.p11.sin_xid", "booleano", ev11.get("xid_asignado") is None),
            (f"{nombre}.segundos", "entero", int(time.time() - t0)), (f"{nombre}.utc", "utc", utc())]


def _admin_envdev(puerto: int) -> dict:
    """ENV-DEV: el DSN administrativo sale SOLO de GAPTO_ENVDEV_ADMIN_DSN (clave=valor) y falla cerrado (salida 15) si no es
    local (127.0.0.1, ::1 o localhost), si el puerto no es el declarado, si falta el usuario o si no es superusuario
    (P7 lee pg_statistic). Devuelve los parametros sin dbname; nunca se imprime."""
    from psycopg.conninfo import conninfo_to_dict
    crudo = os.environ.get("GAPTO_ENVDEV_ADMIN_DSN")
    if not crudo:
        raise SystemExit(15)
    try:
        d = conninfo_to_dict(crudo)
    except Exception:  # noqa: BLE001
        raise SystemExit(15) from None
    if d.get("host") not in ("127.0.0.1", "::1", "localhost") or str(d.get("port")) != str(puerto) or not d.get("user"):
        raise SystemExit(15)
    d.pop("dbname", None)
    return d


def cargar_envdev(nombre: str, hash_autorizado: str, decisiones_hoja, puerto: int = 5434, ensayo: bool = False) -> list:
    """0.12.0 (R6, runbook paso 4-8): la MISMA carga efectiva de «cargar» sobre gapto2027_dev (recreada virgen con
    bootstrap_dev_db --sin-fixtures), por DSN y no por replica. Crea los roles RV3 con claves aleatorias solo en memoria,
    los retira al terminar (con exito o no) y deja el owner de la carga en la carpeta privada. Sin DSN en consola."""
    import psycopg
    from psycopg.conninfo import make_conninfo
    if not es_envdev(nombre):
        raise SystemExit(15)
    adm = _admin_envdev(puerto)
    dsn_adm_base = make_conninfo(**adm, dbname=ENVDEV_BASE)
    P5, ds, _fuente, _excl, _r = preparar_efectiva(decisiones_hoja)  # G-EXC-1..5 antes de tocar roles
    if ds.hash() != hash_autorizado:
        raise SystemExit(10)
    with psycopg.connect(dsn_adm_base, autocommit=True) as c:
        sup = c.execute("SELECT rolsuper FROM pg_roles WHERE rolname = current_user").fetchone()[0]
        marcas = c.execute(SQL_MARCAS_HEAD).fetchone()
        sin_usuarios = c.execute("SELECT count(*) = 0 FROM gapto.usuarios").fetchone()[0]
    # superusuario, head fisico EXACTAMENTE el autorizado del bootstrap de este arbol (marcas 0353..0356) y base virgen de usuarios
    if not (sup and head_de_marcas(marcas) == int(head_envdev()) and sin_usuarios):
        raise SystemExit(16)
    claves = {r: secrets.token_urlsafe(24) for r in ROLES_RV3}
    with psycopg.connect(dsn_adm_base, autocommit=True) as c:
        if any(c.execute("SELECT 1 FROM pg_roles WHERE rolname = %s", (r,)).fetchone() for r in ROLES_RV3):
            raise SystemExit(16)  # roles de RV3 ya presentes: no se reutilizan
    try:  # desde aqui, cualquier salida (fallo incluido) retira los roles
        with psycopg.connect(dsn_adm_base, autocommit=True) as c:
            crear_roles_rv3(c, ENVDEV_BASE, claves)
        _DSN_ENVDEV.clear()
        _DSN_ENVDEV.update({"puerto": puerto, AUDITOR_P7P8: dsn_adm_base,
                            **{r: make_conninfo(**{**adm, "dbname": ENVDEV_BASE, "user": r, "password": claves[r]})
                               for r in ROLES_RV3}})
        campos = cargar(nombre, hash_autorizado, decisiones_hoja, ensayo)
    finally:
        retirados = retirar_roles_rv3(dsn_adm_base)
        _DSN_ENVDEV.clear()
    return campos + [(f"{nombre}.roles_rv3.borrados", "entero", sum(1 for v in retirados.values() if v == "BORRADO")),
                     (f"{nombre}.roles_rv3.nologin_sin_clave", "entero", sum(1 for v in retirados.values() if v == "NOLOGIN")),
                     (f"{nombre}.roles_rv3.ausentes", "entero", sum(1 for v in retirados.values() if v == "AUSENTE"))]


def _h(o) -> str:
    return hashlib.sha256(json.dumps(o, sort_keys=True, default=str, ensure_ascii=True).encode()).hexdigest()


def comparar(a: str, b: str) -> list:
    """§3.4: comparacion material entre dos replicas. Detalle a privado; al compartible, recuentos, hashes y NOMBRES
    de columna (metadato) que difieren. Nunca valores."""
    import psycopg
    P5 = _mod("rv3_p5_transformacion", MV3 / "rv3_p5_transformacion.py")
    P8M = _mod("rv3_p8_material", MV3 / "rv3_p8_material.py")
    mat, pk = {}, {}
    for n in (a, b):
        with psycopg.connect(_guarda(n, AUDITOR_P7P8)) as c:
            c.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
            mat[n] = P8M.leer_material(P5, c)
            c.rollback()
    det = {"tablas": {}}
    campos = []
    tabs_dif, cols_dif, filas_total = 0, set(), 0
    for tb in P5.ORDEN_TABLAS:
        fa, fb = mat[a].get(tb, {}), mat[b].get(tb, {})
        filas_total += len(fa)
        cols = sorted({k for f in list(fa.values()) + list(fb.values()) for k in f})
        dif_col = sorted(cl for cl in cols if _h({k: v.get(cl) for k, v in fa.items()}) != _h({k: v.get(cl) for k, v in fb.items()}))
        d = {"filas_a": len(fa), "filas_b": len(fb), "pk_iguales": set(fa) == set(fb),
             "hash_a": _h(fa), "hash_b": _h(fb), "columnas_que_difieren": dif_col,
             "filas_que_difieren": sum(1 for k in set(fa) | set(fb) if _h(fa.get(k)) != _h(fb.get(k)))}
        det["tablas"][tb] = d
        if d["hash_a"] != d["hash_b"] or not d["pk_iguales"]:
            tabs_dif += 1
            cols_dif |= {f"{tb}.{cl}" for cl in dif_col}
    # reglas P8, deltas, valores observados; P5 (registros transformados, ledger, disposiciones, rechazos); P7; P9
    j = lambda n, f: json.loads((INF / n / f).read_text(encoding="utf-8"))
    p8 = {n: j(n, "13_p8.json") for n in (a, b)}
    reglas = {n: [(r["id"], r["estado"]) for r in p8[n]["resultados"]] for n in (a, b)}
    obs = {n: _h([{k: v for k, v in r.items()} for r in p8[n]["resultados"]]) for n in (a, b)}
    p5 = {n: j(n, "10_p5.json") for n in (a, b)}
    p9 = {n: j(n, "14_p9.json") for n in (a, b)}
    p9b = {n: {k: v for k, v in p9[n]["R_RV3_016"]["probe_B_update_mas_delete"].items() if k != "detalle"} for n in (a, b)}
    p9bd = {n: _h([{k: v for k, v in d.items() if k not in ("pasos",)} for d in p9[n]["R_RV3_016"]["probe_B_update_mas_delete"]["detalle"]]) for n in (a, b)}
    p7 = {n: j(n, "12_p7.json") for n in (a, b)}
    p7r = {n: _h({k: (v.get("violaciones") if isinstance(v, dict) else None) for k, v in p7[n].items()
                  if k not in ("transaccion", "sin_cambios")}) for n in (a, b)}
    det.update(reglas=reglas, p9b=p9b)
    guardar(INF / f"20_comparacion_{a}_{b}.json", det)
    sufijos_ts = ("_en", "_at")
    solo_ts = all(c.split(".", 1)[1].endswith(sufijos_ts) for c in cols_dif)
    campos += [("comparacion.tablas", "entero", len(P5.ORDEN_TABLAS)), ("comparacion.filas_materiales", "entero", filas_total),
               ("comparacion.tablas_con_diferencia", "entero", tabs_dif),
               ("comparacion.columnas_con_diferencia", "entero", len(cols_dif)),
               ("comparacion.diferencias_solo_marcas_de_tiempo", "booleano", solo_ts),
               ("comparacion.pk_iguales_todas", "booleano", all(d["pk_iguales"] for d in det["tablas"].values())),
               ("comparacion.recuentos_iguales", "booleano", all(d["filas_a"] == d["filas_b"] for d in det["tablas"].values())),
               ("comparacion.p8_reglas_iguales", "booleano", reglas[a] == reglas[b]),
               ("comparacion.p8_reglas_n", "entero", len(reglas[a])),
               ("comparacion.p8_resultados_identicos", "booleano", obs[a] == obs[b]),
               ("comparacion.p8_resultados_sha256", "hash", obs[a]),
               ("comparacion.p8_cuantizacion_identica", "booleano", _h(p8[a].get("cuantizacion_numeric_fisica")) == _h(p8[b].get("cuantizacion_numeric_fisica"))),
               ("comparacion.p5_identico", "booleano", _h(p5[a]) == _h(p5[b])),
               ("comparacion.p5_ledger_sha256", "hash", _h(p5[a]["ledger"])),
               ("comparacion.p7_resto_identico", "booleano", p7r[a] == p7r[b]),
               ("comparacion.p9_probe_b_resumen_identico", "booleano", _h(p9b[a]) == _h(p9b[b])),
               ("comparacion.p9_probe_b_detalle_identico", "booleano", p9bd[a] == p9bd[b]),
               ("comparacion.p9_probe_b_evadidas_a", "entero", p9b[a]["evadidas"]),
               ("comparacion.p9_probe_b_evadidas_b", "entero", p9b[b]["evadidas"]),
               ("comparacion.p9_probe_b_posiciones", "entero", p9b[a]["posiciones"]),
               ("comparacion.utc", "utc", utc())]
    (INF / f"20_columnas_que_difieren_{a}_{b}.txt").write_text(chr(10).join(sorted(cols_dif)), encoding="utf-8")
    return campos


HIPOTECAS_INFORME = ("6d5rjp", "N622DI", "wb8ysw", "0rmjg9")


def _sonda(c, owner: str, sql_: str, args) -> str:
    """Escritura de prueba en replica desechable: SET LOCAL ROLE gapto_runtime + tenant, una sentencia, SET
    CONSTRAINTS ALL IMMEDIATE (G2 diferido) y ROLLBACK siempre. Devuelve un codigo, nunca el mensaje."""
    try:
        with c.transaction(force_rollback=True):
            c.execute("SET LOCAL ROLE gapto_runtime")
            c.execute("SELECT set_config('gapto.owner_user_id', %s, true)", (owner,))
            n = c.execute(sql_, args).rowcount
            c.execute("SET CONSTRAINTS ALL IMMEDIATE")
        return "ADMITIDA" if n == 1 else f"FILAS_{n}"
    except Exception as e:  # noqa: BLE001
        m = str(e)
        for pre in ("INV-0354-G1-R", "INV-0354-G1", "INV-0354-G2-E", "INV-0354-G2", "INV-0354-G3"):
            if m.startswith(pre + ":"):
                return "RECHAZADA_" + pre.replace("-", "_")
        return "RECHAZADA_SQLSTATE_" + str(getattr(e, "sqlstate", None) or "NA")


def _exige_0354() -> None:
    """0.9.0: §3.5 usa el contrato fisico de 0354, que la cadena de main no tiene: falla cerrado sin el."""
    if head_fisico() < HEAD_MINIMO_HIPOTECAS:
        raise SystemExit(12)


def hipotecas() -> list:
    """§3.5 (AJ-10, 11, 28): detalle a privado; compartible sin importes (tipos, booleanos, recuentos, codigos)."""
    _exige_0354()
    import psycopg
    P5 = _mod("rv3_p5_transformacion", MV3 / "rv3_p5_transformacion.py")
    campos, det = [], {}
    for n in ("r0353", "r0356"):
        with psycopg.connect(_guarda(n, AUDITOR_P7P8)) as c:
            for v3 in HIPOTECAS_INFORME:
                eid = P5.fu.uuid_v3("public.prestamo", f"prestamo-{v3}", "entidades", "financiacion")
                f = c.execute("""SELECT f.tipo_financiacion, e.owner_user_id::text,
                        f.capital_original_contratado IS NOT NULL AND f.capital_original_contratado > 0,
                        f.saldo_principal_apertura IS NOT NULL
                   FROM gapto.financiaciones f JOIN gapto.entidades e ON e.id = f.entidad_id
                  WHERE f.entidad_id = %s""", (eid,)).fetchone()
                k = f"{n}.{v3.lower()}"  # el serializador solo admite nombres en minusculas
                if f is None:
                    campos.append((f"{k}.cargada", "booleano", False))
                    continue
                tipo, owner, cap_ok, saldo_ok = f
                q = c.execute("""SELECT count(*), count(*) FILTER (WHERE capital_previsto IS NULL),
                        count(*) FILTER (WHERE prevision_id IS NULL), count(*) FILTER (WHERE prevision_id IS NOT NULL),
                        coalesce(min(numero_cuota) = 1 AND max(numero_cuota) = count(*)
                                 AND count(DISTINCT numero_cuota) = count(*), false),
                        sum(capital_previsto) = (SELECT capital_original_contratado FROM gapto.financiaciones
                                                  WHERE entidad_id = %s)
                   FROM gapto.financiacion_cuotas WHERE financiacion_entidad_id = %s""", (eid, eid)).fetchone()
                garantia = c.execute("""SELECT count(*) FROM gapto.entidad_relaciones r JOIN gapto.propiedades p
                        ON p.entidad_id = r.entidad_destino_id WHERE r.entidad_origen_id = %s
                        AND r.tipo_relacion = 'GARANTIZADA_POR'""", (eid,)).fetchone()[0]
                m_f = c.execute("""SELECT count(*) > 0 FROM gapto.financiacion_condiciones_versiones WHERE
                        financiacion_entidad_id = %s AND motivo_version = 'ALTA' AND hecho_causa_id IS NOT NULL""",
                                (eid,)).fetchone()[0]
                nver = c.execute("SELECT count(*) FROM gapto.financiacion_condiciones_versiones WHERE financiacion_entidad_id=%s",
                                 (eid,)).fetchone()[0]
                c_f = q[0] > 0
                h_f = tipo == "HIPOTECA" and (c_f or m_f)
                g2 = (not h_f) or (bool(cap_ok) and q[0] > 0 and q[1] == 0 and bool(q[4]) and bool(q[5]))
                c.rollback()
                # sondas de escritura (siempre revertidas) en la replica desechable
                cuota = c.execute("SELECT id FROM gapto.financiacion_cuotas WHERE financiacion_entidad_id=%s ORDER BY numero_cuota LIMIT 1",
                                  (eid,)).fetchone()
                vers = c.execute("SELECT id FROM gapto.financiacion_condiciones_versiones WHERE financiacion_entidad_id=%s ORDER BY vigente_desde DESC LIMIT 1",
                                 (eid,)).fetchone()
                c.rollback()
                s_cuota = _sonda(c, owner, "UPDATE gapto.financiacion_cuotas SET interes_previsto = interes_previsto WHERE id = %s",
                                 (cuota[0],)) if cuota else "SIN_CUOTAS"
                s_vers = _sonda(c, owner, "UPDATE gapto.financiacion_condiciones_versiones SET vigente_hasta = vigente_hasta WHERE id = %s",
                                (vers[0],)) if vers else "SIN_VERSIONES"
                s_sel = _sonda(c, owner, "SELECT 1 FROM gapto.financiacion_cuotas WHERE financiacion_entidad_id = %s LIMIT 1", (eid,))
                det[k] = {"tipo": tipo, "garantia_propiedad": garantia, "C": c_f, "M": m_f, "H": h_f, "G2": g2,
                          "cuotas": q[0], "cuotas_sin_prevision": q[2], "cuotas_con_prevision": q[3],
                          "versiones": nver, "saldo_apertura": saldo_ok, "sonda_update_cuota": s_cuota,
                          "sonda_update_version": s_vers, "sonda_select_runtime": s_sel}
                campos += [(f"{k}.cargada", "booleano", True), (f"{k}.tipo", "codigo", tipo),
                           (f"{k}.propiedad_vinculada", "booleano", garantia > 0), (f"{k}.en_h", "booleano", h_f),
                           (f"{k}.c", "booleano", c_f), (f"{k}.m", "booleano", m_f), (f"{k}.g2_cumple", "booleano", g2),
                           (f"{k}.cuotas", "entero", q[0]), (f"{k}.cuotas_sin_prevision_id", "entero", q[2]),
                           (f"{k}.cuotas_con_prevision_id", "entero", q[3]), (f"{k}.versiones_condiciones", "entero", nver),
                           (f"{k}.saldo_apertura_presente", "booleano", saldo_ok),
                           (f"{k}.sonda_update_cuota", "codigo", s_cuota), (f"{k}.sonda_update_version", "codigo", s_vers),
                           (f"{k}.sonda_select_runtime", "codigo", s_sel)]
    guardar(INF / "30_hipotecas.json", det)
    return campos + [("hipotecas.utc", "utc", utc())]


G2_FRASES = {"no tiene capital contratado positivo": "capital", "con cuadro calculado no tiene cuotas": "sin_cuotas",
             "sin capital previsto": "capital_null", "la numeracion de las cuotas": "numeracion",
             "la suma de capital de las cuotas": "suma"}


def g2() -> list:
    """Contraste del calculo de G2 de §3.5 con el validador fisico gapto.fn_validar_cuadro_hipoteca (0354/0356),
    llamado en una transaccion SIEMPRE revertida en la replica desechable. Solo booleanos y la componente."""
    _exige_0354()
    import psycopg
    P5 = _mod("rv3_p5_transformacion", MV3 / "rv3_p5_transformacion.py")
    campos = []
    for n in ("r0356",):
        with psycopg.connect(_guarda(n, AUDITOR_P7P8)) as c:
            for v3 in ("6d5rjp", "N622DI"):
                eid = P5.fu.uuid_v3("public.prestamo", f"prestamo-{v3}", "entidades", "financiacion")
                k = f"{n}.{v3.lower()}.g2"
                r = c.execute("""SELECT f.capital_original_contratado IS NOT NULL AND f.capital_original_contratado > 0,
                        (SELECT count(*) FROM gapto.financiacion_cuotas q WHERE q.financiacion_entidad_id = f.entidad_id) > 0,
                        (SELECT count(*) FROM gapto.financiacion_cuotas q WHERE q.financiacion_entidad_id = f.entidad_id AND q.capital_previsto IS NULL) = 0,
                        (SELECT min(numero_cuota) = 1 AND max(numero_cuota) = count(*) AND count(DISTINCT numero_cuota) = count(*)
                           FROM gapto.financiacion_cuotas q WHERE q.financiacion_entidad_id = f.entidad_id),
                        (SELECT sum(capital_previsto) FROM gapto.financiacion_cuotas q WHERE q.financiacion_entidad_id = f.entidad_id)
                          = f.capital_original_contratado
                   FROM gapto.financiaciones f WHERE f.entidad_id = %s""", (eid,)).fetchone()
                c.rollback()
                comp = "OK"
                try:
                    with c.transaction(force_rollback=True):
                        c.execute("SELECT gapto.fn_validar_cuadro_hipoteca(ARRAY[%s]::uuid[])", (eid,))
                except Exception as e:  # noqa: BLE001
                    m = str(e)
                    comp = next((v for f, v in G2_FRASES.items() if f in m), "OTRA") if m.startswith("INV-0354-G2:") else "NO_G2"
                c.rollback()
                campos += [(f"{k}.capital_positivo", "booleano", bool(r[0])), (f"{k}.con_cuotas", "booleano", bool(r[1])),
                           (f"{k}.sin_capital_null", "booleano", bool(r[2])), (f"{k}.numeracion_1_n", "booleano", bool(r[3])),
                           (f"{k}.suma_igual_capital", "booleano", bool(r[4])),
                           (f"{k}.validador_fisico_rechaza", "booleano", comp != "OK"),
                           (f"{k}.validador_componente_{comp.lower()}", "booleano", True)]
    return campos + [("g2.utc", "utc", utc())]


def p5_hashes() -> list:
    """P5 certificada (B0) y P5 del HEAD efectivo sobre las mismas entradas; sin BD."""
    out = []
    for etiqueta, ruta in (("certificada", INF / "p5_cert_5f33fd1" / "rv3_p5_transformacion.py"),
                           ("head_base", MV3 / "rv3_p5_transformacion.py")):
        for k in [k for k in sys.modules if k.startswith("rv3_")]:
            del sys.modules[k]
        P5 = _mod("rv3_p5_transformacion", ruta)
        b0 = P5.fu.cargar_b0(RUN06)
        ds = P5.transformar(b0, P5.fu.p1.sha256_fichero(RUN06), modo_lab=False, decisiones=P5.cargar_decisiones(S20))
        h = ds.hash()
        guardar(INF / f"05_p5_{etiqueta}.json", {"version": P5.VERSION, "hash_dataset": h,
                                                  "recuentos": ds.recuentos(), "pendientes": ds.pendientes})
        out += [(f"p5.{etiqueta}.version", "version", P5.VERSION), (f"p5.{etiqueta}.hash_dataset", "hash", h),
                (f"p5.{etiqueta}.pendientes", "entero", len(ds.pendientes))]
        if etiqueta == "certificada":
            out.append(("p5.certificada.reproduce_b0", "booleano", h == B0))
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("accion", choices=["comprobar-entradas", "preflight", "p5-hashes", "p5-efectiva", "preparar", "cargar", "cargar-envdev",
                                     "comparar", "hipotecas", "g2"])
    ap.add_argument("--puerto-envdev", type=int, default=5434, help="0.12.0: puerto LOCAL de ENV-DEV (solo cargar-envdev)")
    ap.add_argument("--ensayo", action="store_true", help="0.12.0: P6 en ROLLBACK (solo cargar y cargar-envdev)")
    ap.add_argument("--nombre"); ap.add_argument("--puerto", type=int); ap.add_argument("--head"); ap.add_argument("--raiz")
    ap.add_argument("--nombre-b")
    ap.add_argument("--hash-autorizado"); ap.add_argument("--compartible", required=True)
    ap.add_argument("--decisiones-hoja", help="0.10.0 (R5): hoja decidida; solo con cargar y p5-efectiva (G-EXC-5; 0.11.0: carga efectiva)")
    ap.add_argument("--datos", help="carpeta local de datos (si falta, GAPTO_RV3_DATA_DIR)")
    ap.add_argument("--evidencia", help="carpeta del compartible (si falta, GAPTO_RV3BIS_EVIDENCIA_DIR)")
    a = ap.parse_args(argv)
    try:  # 0.9.0 (17h-9): antes de leer o escribir nada; el error solo lleva el codigo, nunca la ruta
        configurar(a.datos, a.evidencia)
    except CD.CarpetaNoValida as e:
        print(f"carpeta no valida: {e.codigo}", file=sys.stderr)
        return e.rc
    if not datos_validos():  # 0.8.0 (17f-1): sin carpeta de datos declarada no se lee ni se escribe nada
        print("carpeta no valida: CARPETA_NO_DECLARADA", file=sys.stderr)
        return 3
    if pathlib.Path(a.compartible).name != a.compartible:
        print("compartible no valido: debe ser un nombre de fichero", file=sys.stderr)
        return 3
    destino = COMP / a.compartible
    if a.decisiones_hoja and a.accion not in ("cargar", "p5-efectiva", "cargar-envdev"):
        print("--decisiones-hoja solo se admite con cargar, p5-efectiva y cargar-envdev", file=sys.stderr)
        return 3
    if a.accion in ("p5-efectiva", "cargar-envdev") and not a.decisiones_hoja:
        print(f"{a.accion} exige --decisiones-hoja", file=sys.stderr)
        return 3
    if a.ensayo and a.accion not in ("cargar", "cargar-envdev"):
        print("--ensayo solo se admite con cargar y cargar-envdev", file=sys.stderr)
        return 3
    try:
        if a.accion == "comprobar-entradas":
            campos = comprobar_entradas()
        elif a.accion == "preflight":
            campos = preflight()
        elif a.accion == "p5-hashes":
            campos = p5_hashes()
        elif a.accion == "p5-efectiva":
            campos = p5_efectiva(a.decisiones_hoja)
        elif a.accion == "preparar":
            campos = preparar(a.nombre, a.puerto, a.head, pathlib.Path(a.raiz) if a.raiz else RAIZ)
        elif a.accion == "g2":
            campos = g2()
        elif a.accion == "hipotecas":
            campos = hipotecas()
        elif a.accion == "comparar":
            if not (a.nombre and a.nombre_b):
                raise SystemExit(13)
            campos = comparar(a.nombre, a.nombre_b)
        elif a.accion == "cargar-envdev":
            campos = cargar_envdev(a.nombre, a.hash_autorizado, a.decisiones_hoja, a.puerto_envdev, a.ensayo)
        else:
            campos = cargar(a.nombre, a.hash_autorizado, a.decisiones_hoja, a.ensayo)
        SER.emitir(campos + [("accion.resultado", "codigo", "PASS")], destino, RAIZ)
        return 0
    except BaseException as e:  # noqa: BLE001 - el detalle solo a privado
        (INF / "errores").mkdir(parents=True, exist_ok=True)
        (INF / "errores" / f"{a.accion}_{int(time.time())}.txt").write_text(traceback.format_exc(), encoding="utf-8")
        cod = SER.codigo_de_error(e, set())
        sx = e.code if isinstance(e, SystemExit) and isinstance(e.code, int) else 1
        SER.emitir([("accion.resultado", "codigo", "FAIL"), ("accion.error", "codigo", cod),
                    ("accion.salida", "entero", sx if sx >= 0 else 1)], destino, RAIZ)
        return 2


if __name__ == "__main__":
    sys.exit(main())
