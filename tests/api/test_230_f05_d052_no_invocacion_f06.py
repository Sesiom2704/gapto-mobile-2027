# ============================================================
# GAPTO MOBILE 2027
# Fichero: test_230_f05_d052_no_invocacion_f06.py
# Ruta: tests/api/test_230_f05_d052_no_invocacion_f06.py
# Descripcion: F05-D052 paso 7 (AJ-F0507G3-14, F05 §66.5): prueba de NO
#   INVOCACION. Ninguna ruta HTTP actual del adaptador (F05) alcanza, directa
#   ni indirectamente, RVRX-REGLA (`ReglasService.crear_version` /
#   `ReglasService.corregir_excepcion`) ni `PrevisionesService.recalcular_futuras`.
#   Metodo (analisis estatico conservador, sin base de datos):
#     - Raices: se construye la app FastAPI REAL (`create_app`) con un
#       proveedor de conexion ficticio que solo responde a
#       `SELECT current_database()` (no se abre ninguna conexion) y se
#       enumeran desde ella TODAS las rutas (endpoint y dependencias, en
#       cascada) y los manejadores de excepciones. Cada callable se casa con
#       su `def` en el AST de backend/app por fichero y linea; ninguno puede
#       quedar sin casar. Se anaden como raices el codigo de nivel de modulo
#       de backend/app (se ejecuta al importar).
#     - Aristas por NOMBRE (sobreaproximacion): desde cada funcion, a TODAS
#       las funciones de backend/app con el mismo nombre que cualquier
#       identificador (`Name`), atributo (`Attribute`, llamado o no: cubre
#       inyeccion por constructor, callbacks y referencias guardadas),
#       nombre importado o cadena constante que sea un identificador
#       (cubre getattr con nombre literal) que aparezca en su cuerpo,
#       decoradores, anotaciones y valores por defecto. Referenciar una
#       clase alcanza sus metodos especiales y decorados (validadores,
#       propiedades) y los de sus bases.
#     - Despacho dinamico: getattr/setattr/hasattr/delattr con nombre no
#       constante, eval/exec/compile/__import__, importlib, attrgetter,
#       methodcaller, vars/globals/__dict__ en codigo alcanzable deben estar
#       en DINAMICOS_REVISADOS (revisados uno a uno en el informe); uno nuevo
#       hace fallar el test hasta revisarlo.
#   Limites (documentados en INFORME_NO_INVOCACION_F06.md): solo codigo Python
#   de backend/app; no ve funciones SQL, triggers ni otros procesos.
#   Sin base de datos: no exige GAPTO_TEST_DATABASE_URL.
# Version: 0.2.0 (F06 T5 E1 · RN-02/RN-03, Cons. §7, A §3.1-3, adenda T5 ronda 3; O-A36): MATRIZ NOMINAL de
#   escritores de reglas, ADITIVA. OBJETIVOS (los tres de F05) y su test NO cambian (test_299, AJ-COMP-02). Nuevo
#   OBJETIVOS_REGLAS con los siete escritores de reglas/previsiones (crear_regla, crear_version,
#   registrar_excepcion, corregir_excepcion, cerrar_vigencia, generar_calendario, recalcular_futuras),
#   identificados por (fichero, qualname). Una ruta puede alcanzar uno de ellos SOLO a
#   traves de un modulo de MATRIZ_ESCRITORES_REGLAS que lo permita (barrera por modulo); cualquier otro
#   camino, transitivo, por alias o por adaptador, falla. Precision: `alias.attr` con `alias` un MODULO de
#   app importado enlaza solo con las funciones que ese modulo define (si no la define, por nombre como
#   antes): evita el falso positivo de `app.contratos.repositorio.cerrar_vigencia` (homonimo). Controles
#   positivo (por permiso) y negativo (por frontera) sobre un arbol sintetico con llamadas transitivas,
#   alias y adaptadores. Los permisos de app/alquileres/* son de E3+ (modulos aun inexistentes): su
#   control positivo real queda PENDIENTE hasta que existan. test_299 no se toca.
# Version: 0.1.0 (F05-D052 paso 7)
# Version: 0.1.1 (F06 T4 · MANT rol runtime, R-RB3-01): la conexion simulada responde tambien a la comprobacion de
#   rol que `create_app` hace al arrancar (rol runtime sin privilegios); el inventario de rutas no cambia.
# Version: 0.3.0 (F06-04a M2 B0, mandato 56f7f138… §3 B0; paquete RN v1.1 §3 «Integracion de E1 en 04a» y RN-02/RN-03;
#   A1-07 P1): PROYECCION 04a de la matriz de E1 (1db24bd, 0.2.0), conservando la 0.1.1 del MANT rol runtime (70f2613):
#   sale `app/alquileres/revision.py` (04b: W8-W10, fuera de 04a) y `terminacion.py` recibe `corregir_excepcion`
#   (T-2, AD2 §4: ajuste del ultimo mes con excepcion previa). La asercion estatica pasa a
#   `usos == [prorroga, terminacion]`; la de E1 (`[prorroga, revision]`, M-E1-MAT-02) se conserva como evidencia del
#   contrato que probo E1, no se reescribe su resultado. Nueva guarda G-REN-03-A (autorizacion anticipada de 04b):
#   ningun modulo `revision.py` ni permiso de `crear_version` en la matriz 04a (mutante M-REN-03-A). La autorizacion
#   estricta por ocurrencia la discriminan las pruebas dinamicas de W6 (G-REN-T-1..4).
# Version: 0.4.0 (F06-04a M2 B2, mandato 56f7f138…; RN-17 opcion A minima, A2-04; RN-03): FRONTERA de las entradas
#   especializadas de renta (`vincular_realidad_renta`, `omitir_renta`, `dar_por_realizada_renta` y la composicion
#   nominal de OP-22 `registrar_hecho_compuesto_renta`). (1) BFS desde todas las rutas y modulos: ninguna las alcanza
#   salvo a traves de app/alquileres/cobro.py (W2/W3) o app/alquileres/perdon.py (W4). (2) Referentes directos en TODO
#   el arbol de app (no solo lo alcanzable): solo la cadena nominal cobro -> registrar_hecho_compuesto_renta ->
#   _vincular_de_renta -> vincular_realidad_renta y perdon -> omitir_renta / dar_por_realizada_renta; un llamador
#   indirecto nuevo falla. (3) Control positivo real por permiso, PENDIENTE hasta que existan cobro.py (B3) y
#   perdon.py (B4). Matriz de reglas, OBJETIVOS y test_299 sin cambios.
# Version: 0.5.0 (F06-04a M2 B7, mandato 56f7f138…; adenda A2 r1 A2-03, RN-02b): ampliacion NOMINAL de RN-02 que
#   autoriza A2-03: OBJETIVOS_REGLAS gana `PrevisionesService.materializar_complementaria` y su UNICO consumidor es
#   app/alquileres/prorroga.py (W5). Ninguna otra entrada de la matriz cambia.
# Version: 0.6.0 (F06-04a M2 B8, mandato 56f7f138…; paquete RN v1.1 §3 fila W6): con W6 (app/alquileres/terminacion.py)
#   ya existe el consumidor nominal anticipado por la proyeccion 04a. `test_ninguna_ruta_alcanza_rvrx_regla_ni_
#   recalcular_futuras` y `test_homonimo_de_contratos_no_alcanza_reglas` dejan de exigir inalcanzabilidad ABSOLUTA y
#   exigen que todo camino desde una ruta pase por un modulo de MATRIZ_ESCRITORES_REGLAS que autorice ESE objetivo;
#   el homonimo de app.contratos (repo.cerrar_vigencia) sigue sin llegar a ReglasService.cerrar_vigencia por si mismo.
# Version: 0.7.0 (F06-04a M2 W5; INSTRUCCION_F06-04_M2_W5_ENMIENDA_RN02 b43fa0c7…; DICTAMEN_T4C_G8_Y_M2_W5 AJ-4/AJ-5):
#   ENMIENDA NOMINAL de RN-02 (fila W5): app/alquileres/prorroga.py gana `PrevisionesService.recalcular_futuras`, SOLO
#   para completar el antiguo ultimo medio mes NO congelado tras retirar su excepcion (la restriccion por ocurrencia
#   la discriminan las pruebas dinamicas de W5, test_355). Nueva guarda G-W5-MAT: `recalcular_futuras` solo en sus
#   DOS usos nominales de 04a (prorroga y terminacion). Mutante de alcance M-W5-MAT: anadirlo a alta.py.
# Version: 0.8.0 (F06 0912L A1, mandato 7c343d8b…; contrato tanda A v0.2.2 §A1.4 puntos 3-5; R-T3-02, R-04b-09; cambio
#   N1 de guardas que sostienen gates): (1) el grafo se construye con la app REAL en los DOS estados del flag
#   (`rentas_04a` False y True): la fixture `g` es parametrica y todo test de grafo corre en ambos. (2) La matriz gana
#   `app/alquileres/revision.py` (04b: W8-W10) con `crear_version`, `recalcular_futuras` y `corregir_excepcion` (medio
#   mes acordado, AD2 §3). (3) G-REN-03-A se INVIERTE: `crear_version` solo en revision.py y NINGUNA ruta alcanza
#   revision.py en ningun estado del flag (C-07: la exposicion sigue bloqueada; esta guarda no autoriza nada, A1.5).
#   Mutante de alcance M-REN-03-A (nuevo): conceder `crear_version` a otro modulo. (4) G-W5-MAT ampliada:
#   recalcular_futuras en [prorroga, revision, terminacion]; corregir_excepcion en [prorroga, revision, terminacion].
#   Rutas ya permitidas: mismas aserciones (AJ-TA-06). R19 NO se levanta (A1.4.6).
# ============================================================

from __future__ import annotations

import ast
import contextlib
import pathlib
import sys
import uuid
from dataclasses import dataclass, field

import pytest

RAIZ = pathlib.Path(__file__).resolve().parents[2]
BACKEND = RAIZ / "backend"
APP = BACKEND / "app"
if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))

#: Funciones que ninguna ruta de F05 puede alcanzar: nombre -> fichero donde se definen.
OBJETIVOS = {
    "crear_version": "app/services/reglas_service.py",
    "corregir_excepcion": "app/services/reglas_service.py",
    "recalcular_futuras": "app/services/previsiones_service.py",
}

#: F06 T5 E1 (RN-02, aditivo): escritores de reglas/previsiones por (fichero, qualname). Ninguna ruta los alcanza
#: salvo a traves de MATRIZ_ESCRITORES_REGLAS.
_RS = "app/services/reglas_service.py"
_PS = "app/services/previsiones_service.py"
OBJETIVOS_REGLAS = {
    (_RS, "ReglasService.crear_regla"),
    (_RS, "ReglasService.crear_version"),
    (_RS, "ReglasService.registrar_excepcion"),
    (_RS, "ReglasService.corregir_excepcion"),
    (_RS, "ReglasService.cerrar_vigencia"),
    (_PS, "PrevisionesService.generar_calendario"),
    (_PS, "PrevisionesService.recalcular_futuras"),
    (_PS, "PrevisionesService.materializar_complementaria"),   # F06-04a A2-03 (RN-02b): solo prorroga.py
}

#: MATRIZ NOMINAL (Cons. §7, adenda T5 ronda 3 §2): modulo escritor -> objetivos que puede alcanzar.
#: Proyeccion 04a (F06-04a M2 B0; paquete RN v1.1 §3): `corregir_excepcion` solo en sus DOS usos nominales de 04a
#: (prorroga y terminacion); `cerrar_vigencia` solo para el writer de terminacion. `revision.py` (04b) NO esta. Los modulos de app/alquileres/ aun no existen (E3+): hoy ninguna ruta puede
#: alcanzar ningun objetivo. Tocar esta matriz es una decision N1 (RN-02), no un ajuste del test.
MATRIZ_ESCRITORES_REGLAS: dict[str, frozenset] = {
    "app/alquileres/alta.py": frozenset({"ReglasService.crear_regla", "PrevisionesService.generar_calendario",
                                         "ReglasService.registrar_excepcion"}),
    "app/alquileres/prorroga.py": frozenset({"PrevisionesService.generar_calendario",
                                             "ReglasService.corregir_excepcion",
                                             "PrevisionesService.materializar_complementaria",
                                             # enmienda nominal de RN-02 (W5, AJ-4): solo tras retirar la excepcion
                                             # del antiguo ultimo medio mes NO congelado
                                             "PrevisionesService.recalcular_futuras"}),
    "app/alquileres/terminacion.py": frozenset({"ReglasService.cerrar_vigencia",
                                                "PrevisionesService.recalcular_futuras",
                                                "ReglasService.registrar_excepcion",
                                                "ReglasService.corregir_excepcion"}),
    # F06 0912L A1 (contrato tanda A §A1.4 punto 4): 04b W8-W10. Exposicion BLOQUEADA (C-07): ninguna ruta llega aqui.
    "app/alquileres/revision.py": frozenset({"ReglasService.crear_version", "PrevisionesService.recalcular_futuras",
                                             "ReglasService.corregir_excepcion"}),
}
#: Modulos de la matriz que ninguna ruta puede alcanzar todavia (R19 abierta, C-07), con el flag en cualquier estado.
NO_EXPUESTOS = ("app/alquileres/revision.py",)

#: F06-04a M2 B2 (RN-17, A2-04; RN-03): entradas especializadas de renta. Solo su frontera nominal las alcanza.
_CS = "app/services/compuesto_service.py"
OBJETIVOS_RN17 = {
    (_PS, "PrevisionesService.vincular_realidad_renta"),
    (_PS, "PrevisionesService.omitir_renta"),
    (_PS, "PrevisionesService.dar_por_realizada_renta"),
    (_CS, "HechosCompuestosService.registrar_hecho_compuesto_renta"),
}
#: Frontera efectiva de 04a (contrato E2 §5 GR, RN-17): W2/W3 por OP-22 y W4. W6 no la necesita.
MATRIZ_FRONTERA_RN17: dict[str, frozenset] = {
    "app/alquileres/cobro.py": frozenset({"HechosCompuestosService.registrar_hecho_compuesto_renta",
                                          "PrevisionesService.vincular_realidad_renta"}),
    "app/alquileres/perdon.py": frozenset({"PrevisionesService.omitir_renta",
                                           "PrevisionesService.dar_por_realizada_renta"}),
}
#: Unicos referentes directos admitidos, por (fichero, qualname) del objetivo; qualname None = cualquier funcion del
#: fichero. Es la composicion nominal de A2-04 (cobro -> OP-22 de renta -> OP-17 de renta).
REFERENTES_RN17 = {
    (_CS, "HechosCompuestosService.registrar_hecho_compuesto_renta"): {("app/alquileres/cobro.py", None)},
    (_CS, "_vincular_de_renta"): {(_CS, "HechosCompuestosService.registrar_hecho_compuesto_renta")},
    (_PS, "PrevisionesService.vincular_realidad_renta"): {(_CS, "_vincular_de_renta")},
    (_PS, "PrevisionesService.omitir_renta"): {("app/alquileres/perdon.py", None)},
    (_PS, "PrevisionesService.dar_por_realizada_renta"): {("app/alquileres/perdon.py", None)},
}

#: Sitios de despacho dinamico revisados: (fichero, funcion, tipo). Ver informe, seccion «Despacho dinamico».
#: Los tres LEEN un atributo de datos del resultado (no lo invocan); el nombre es una cadena constante del
#: llamante, que el grafo ya trata como referencia.
DINAMICOS_REVISADOS = {
    ("app/api/app.py", "create_app._comando_maestro", "getattr"),
    ("app/api/app.py", "create_app._comando_plantilla", "getattr"),
    ("app/api/app.py", "create_app.categorias_sugeridas", "__dict__"),
}

#: Builtins de despacho dinamico (como `Name`) y atributos que lo son (`importlib.import_module`, `operator.*`,
#: `obj.__dict__`). `re.compile` no es dinamico: `compile` solo cuenta como builtin.
DINAMICOS_NOMBRE = {"eval", "exec", "compile", "__import__", "vars", "globals", "locals", "attrgetter",
                    "methodcaller", "import_module"}
DINAMICOS_ATRIBUTO = {"import_module", "attrgetter", "methodcaller", "__dict__"}
ACCESO_ATRIBUTO = {"getattr", "setattr", "hasattr", "delattr"}
DECORADORES_IMPLICITOS = {"field_validator", "model_validator", "validator", "root_validator", "computed_field",
                          "field_serializer", "model_serializer", "property", "cached_property", "setter"}


@dataclass
class Funcion:
    fichero: str
    qualname: str
    nombre: str
    linea: int
    lineas_inicio: frozenset
    nodo: ast.AST
    refs: set = field(default_factory=set)
    dinamicos: list = field(default_factory=list)


@dataclass
class Clase:
    fichero: str
    nombre: str
    bases: list
    metodos: list


def _alias_de_modulos(arbol: ast.AST, app_dir: pathlib.Path, base: pathlib.Path) -> dict[str, str]:
    """Nombres locales que son MODULOS de app (`from app.x import y as z`, `import app.x.y as z`) -> fichero."""
    out: dict[str, str] = {}

    def fichero(punteado: str) -> str | None:
        partes = punteado.split(".")
        if partes[0] != "app":
            return None
        ruta = app_dir.joinpath(*partes[1:]).with_suffix(".py")
        return ruta.relative_to(base).as_posix() if ruta.is_file() else None

    for n in ast.walk(arbol):
        if isinstance(n, ast.ImportFrom) and n.module and n.level == 0:
            for a in n.names:
                rel = fichero(f"{n.module}.{a.name}")
                if rel:
                    out[a.asname or a.name] = rel
        elif isinstance(n, ast.Import):
            for a in n.names:
                rel = fichero(a.name)
                if rel and a.asname:
                    out[a.asname] = rel
    return out


def _refs_y_dinamicos(nodo: ast.AST, alias_mod: dict[str, str] | None = None) -> tuple[set, list]:
    refs: set = set()
    din: list[str] = []
    for n in ast.walk(nodo):
        if isinstance(n, ast.Name):
            refs.add(n.id)
            if n.id in DINAMICOS_NOMBRE:
                din.append(n.id)
        elif isinstance(n, ast.Attribute):
            if alias_mod and isinstance(n.value, ast.Name) and n.value.id in alias_mod:
                refs.add(("MOD", alias_mod[n.value.id], n.attr))   # acceso exacto a un modulo de app
            else:
                refs.add(n.attr)
            if n.attr in DINAMICOS_ATRIBUTO:
                din.append(n.attr)
        elif isinstance(n, ast.alias):
            refs.add(n.name.split(".")[-1])
            if n.asname:
                refs.add(n.asname)
            if n.name.split(".")[0] == "importlib":
                din.append("importlib")
        elif isinstance(n, ast.Constant) and isinstance(n.value, str) and n.value.isidentifier():
            refs.add(n.value)
        if (isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in ACCESO_ATRIBUTO
                and len(n.args) >= 2 and not isinstance(n.args[1], ast.Constant)):
            din.append(n.func.id)
    return refs, din


def indexar(app_dir: pathlib.Path = APP, base: pathlib.Path = BACKEND
            ) -> tuple[list[Funcion], dict[str, list[Clase]], list[Funcion]]:
    """Todas las funciones (cualquier anidamiento) y clases de backend/app, y el nivel de modulo."""
    funciones: list[Funcion] = []
    clases: dict[str, list[Clase]] = {}
    modulos: list[Funcion] = []
    for ruta in sorted(app_dir.rglob("*.py")):
        rel = ruta.relative_to(base).as_posix()
        arbol = ast.parse(ruta.read_text(encoding="utf-8"), filename=str(ruta))
        alias_mod = _alias_de_modulos(arbol, app_dir, base)

        def visitar(nodo: ast.AST, prefijo: str, clase: Clase | None) -> None:
            for hijo in ast.iter_child_nodes(nodo):
                if isinstance(hijo, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    q = f"{prefijo}{hijo.name}"
                    inicio = {hijo.lineno} | {d.lineno for d in hijo.decorator_list}
                    f = Funcion(rel, q, hijo.name, hijo.lineno, frozenset(inicio), hijo)
                    f.refs, f.dinamicos = _refs_y_dinamicos(hijo, alias_mod)
                    funciones.append(f)
                    if clase is not None:
                        clase.metodos.append(f)
                    visitar(hijo, q + ".", None)
                elif isinstance(hijo, ast.ClassDef):
                    c = Clase(rel, hijo.name, [ast.unparse(b).split(".")[-1].split("[")[0] for b in hijo.bases], [])
                    clases.setdefault(hijo.name, []).append(c)
                    visitar(hijo, f"{prefijo}{hijo.name}.", c)
                else:
                    visitar(hijo, prefijo, clase)

        visitar(arbol, "", None)
        # Nivel de modulo: todo lo que no es def ni cuerpo de def (se ejecuta al importar).
        mod = ast.Module(body=[s for s in arbol.body if not isinstance(s, (ast.FunctionDef, ast.AsyncFunctionDef))],
                         type_ignores=[])
        m = Funcion(rel, "<modulo>", "<modulo>", 0, frozenset(), mod)
        for s in mod.body:
            if isinstance(s, ast.ClassDef):
                # El cuerpo de clase se ejecuta al importar, pero no los cuerpos de sus metodos.
                for b in s.body:
                    if not isinstance(b, (ast.FunctionDef, ast.AsyncFunctionDef)):
                        r, d = _refs_y_dinamicos(b, alias_mod)
                        m.refs |= r
                        m.dinamicos += d
                for b in s.bases + s.decorator_list + s.keywords:
                    r, d = _refs_y_dinamicos(b, alias_mod)
                    m.refs |= r
            else:
                r, d = _refs_y_dinamicos(s, alias_mod)
                m.refs |= r
                m.dinamicos += d
        modulos.append(m)
    return funciones, clases, modulos


def _metodos_implicitos(c: Clase, clases: dict[str, list[Clase]], vistos: set) -> list[Funcion]:
    if (c.fichero, c.nombre) in vistos:
        return []
    vistos.add((c.fichero, c.nombre))
    out = []
    for f in c.metodos:
        decor = {ast.unparse(d).split("(")[0].split(".")[-1] for d in f.nodo.decorator_list}
        if (f.nombre.startswith("__") and f.nombre.endswith("__")) or decor & DECORADORES_IMPLICITOS:
            out.append(f)
    for b in c.bases:
        for cb in clases.get(b, []):
            out += _metodos_implicitos(cb, clases, vistos)
    return out


def _app_real(rentas_04a: bool = False):
    from app.api.app import create_app
    from app.api.configuracion import cargar_desde_entorno

    class _Resultado:
        def fetchone(self):
            return ("gapto2027_no_invocacion",)

    class _Rol:
        def fetchone(self):
            return ("gapto_runtime", False, False)

    class _Conexion:
        """Sin base: responde SOLO a lo que hace `create_app` al arrancar (la base y la comprobacion del rol del MANT
        R-RB3-01, que se ejecuta entera por la UnidadDeTrabajo; aqui el rol simulado es el runtime sin privilegios)."""

        autocommit = True

        @contextlib.contextmanager
        def transaction(self):
            yield

        def cursor(self):
            return self

        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

        def execute(self, sql, *a, **k):
            s = " ".join(str(sql).split())
            if s == "SELECT current_database()":
                return _Resultado()
            if s.startswith("SET TRANSACTION READ ONLY") or s.startswith("SET LOCAL ROLE") or s.startswith("SELECT set_config("):
                return self
            assert s.startswith("SELECT current_user::text, r.rolsuper, r.rolbypassrls FROM pg_roles"), sql
            return _Rol()

        def fetchone(self):
            return _Rol().fetchone()

    @contextlib.contextmanager
    def _proveedor():
        yield _Conexion()

    cfg = cargar_desde_entorno({
        "GAPTO_ENV": "development",
        "GAPTO_DATABASE_URL": "postgresql://sin-conexion@127.0.0.1:1/gapto2027_no_invocacion",
        "GAPTO_DEV_OWNER_USER_ID": str(uuid.uuid4()),
        "GAPTO_DEV_TOKEN": "t" * 64,
        "GAPTO_DEV_DB_ALLOWLIST": "gapto2027_no_invocacion",
    })
    return create_app(cfg, proveedor_conexion=_proveedor, rentas_04a=rentas_04a)


def _callables_de_rutas(app) -> list[tuple[str, object]]:
    from fastapi.routing import APIRoute

    out = []

    def dependencias(dep, etiqueta):
        for d in dep.dependencies:
            if d.call is not None:
                out.append((etiqueta + " [dependencia]", d.call))
            dependencias(d, etiqueta)

    for r in app.routes:
        if isinstance(r, APIRoute):
            etiqueta = f"{','.join(sorted(r.methods))} {r.path}"
            out.append((etiqueta, r.endpoint))
            dependencias(r.dependant, etiqueta)
    for exc, h in app.exception_handlers.items():
        out.append((f"exception_handler {getattr(exc, '__name__', exc)}", h))
    return out


def construir_sucesores(funciones: list[Funcion], clases: dict[str, list[Clase]]):
    """Aristas por nombre (sobreaproximacion) y, para `modulo.attr`, exactas al modulo (con respaldo por nombre)."""
    por_nombre: dict[str, list[Funcion]] = {}
    por_modulo: dict[tuple[str, str], list[Funcion]] = {}
    for f in funciones:
        por_nombre.setdefault(f.nombre, []).append(f)
        if "." not in f.qualname:
            por_modulo.setdefault((f.fichero, f.nombre), []).append(f)

    def sucesores(f: Funcion) -> list[Funcion]:
        out = []
        for ref in f.refs:
            if isinstance(ref, tuple):
                _, fichero, nombre = ref
                exactas = por_modulo.get((fichero, nombre))
                out += exactas if exactas else por_nombre.get(nombre, [])
            else:
                nombre = ref
                out += por_nombre.get(nombre, [])
            for c in clases.get(nombre, []):
                out += _metodos_implicitos(c, clases, set())
        return out

    return sucesores, por_nombre


def alcanzables_con_barrera(raices: list, sucesores, barrera) -> dict[int, tuple[int | None, str]]:
    """BFS desde las raices sin EXPANDIR las funciones para las que `barrera(f)` es cierto (modulo autorizado)."""
    padre: dict[int, tuple[int | None, str]] = {}
    cola = []
    for etiqueta, f in raices:
        if id(f) not in padre:
            padre[id(f)] = (None, etiqueta)
            cola.append(f)
    i = 0
    while i < len(cola):
        f = cola[i]
        i += 1
        if barrera(f):
            continue
        for s in sucesores(f):
            if id(s) not in padre:
                padre[id(s)] = (id(f), "")
                cola.append(s)
    return padre


def violaciones_matriz(raices: list, sucesores, funciones: list[Funcion], objetivos, matriz) -> list:
    """(objetivo, funcion alcanzada, padre) para cada objetivo alcanzable SIN pasar por un modulo que lo permita."""
    out = []
    for fichero, qual in sorted(objetivos):
        permitidos = {m for m, objs in matriz.items() if qual in objs}
        padre = alcanzables_con_barrera(raices, sucesores, lambda f, p=permitidos: f.fichero in p)
        for f in funciones:
            if f.fichero == fichero and f.qualname == qual and id(f) in padre:
                out.append(((fichero, qual), f, padre))
    return out


def grafo(rentas_04a: bool = False) -> dict:
    funciones, clases, modulos = indexar()
    sucesores, por_nombre = construir_sucesores(funciones, clases)
    app = _app_real(rentas_04a)
    rutas = [r for r in app.routes if r.__class__.__name__ == "APIRoute"]
    raices: list[tuple[str, Funcion]] = []
    externas: list[str] = []
    sin_casar: list[str] = []
    for etiqueta, fn in _callables_de_rutas(app):
        code = getattr(fn, "__code__", None)
        if code is None:
            sin_casar.append(f"{etiqueta}: sin __code__ ({fn!r})")
            continue
        fichero = pathlib.Path(code.co_filename).resolve()
        if APP.resolve() not in fichero.parents:
            externas.append(f"{etiqueta}: {fichero.name}:{code.co_firstlineno}")
            continue
        rel = fichero.relative_to(BACKEND.resolve()).as_posix()
        casados = [f for f in funciones if f.fichero == rel and code.co_firstlineno in f.lineas_inicio
                   and f.nombre == code.co_name]
        if len(casados) != 1:
            sin_casar.append(f"{etiqueta}: {rel}:{code.co_firstlineno} {code.co_name} ({len(casados)} candidatos)")
            continue
        raices.append((etiqueta, casados[0]))
    for m in modulos:
        raices.append((f"modulo {m.fichero}", m))

    # BFS conservando el primer camino (para el diagnostico).
    padre: dict[int, tuple[int | None, str]] = {}
    cola = []
    for etiqueta, f in raices:
        if id(f) not in padre:
            padre[id(f)] = (None, etiqueta)
            cola.append(f)
    por_id = {id(f): f for f in funciones + modulos}
    i = 0
    while i < len(cola):
        f = cola[i]
        i += 1
        for s in sucesores(f):
            if id(s) not in padre:
                padre[id(s)] = (id(f), "")
                cola.append(s)

    def camino(f: Funcion) -> list[str]:
        out, k = [], id(f)
        while k is not None:
            p, etiqueta = padre[k]
            g = por_id[k]
            out.append(f"{g.fichero}:{g.qualname}" + (f"  <- {etiqueta}" if etiqueta else ""))
            k = p
        return list(reversed(out))

    alcanzables = [por_id[k] for k in padre]
    return {
        "rutas": rutas, "raices": raices, "externas": externas, "sin_casar": sin_casar,
        "funciones": funciones, "alcanzables": alcanzables, "camino": camino,
        "sucesores": sucesores, "por_id": por_id,
        "objetivos_definidos": {n: [f for f in por_nombre.get(n, [])] for n in OBJETIVOS},
        "objetivos_reglas_definidos": {o: [f for f in funciones if (f.fichero, f.qualname) == o]
                                       for o in OBJETIVOS_REGLAS},
        "dinamicos": sorted({(f.fichero, f.qualname, d) for f in alcanzables for d in f.dinamicos}),
    }


@pytest.fixture(scope="module", params=[False, True], ids=["flag_off", "flag_on"])
def g(request) -> dict:
    # R-T3-02 (A1.4 punto 3): el grafo con la app real en los DOS estados de `rentas_04a`.
    salida = grafo(request.param)
    salida["rentas_04a"] = request.param
    return salida


def test_rutas_enumeradas_desde_la_app_real_y_todas_casadas(g):
    assert len(g["rutas"]) >= 50, f"solo {len(g['rutas'])} rutas: la enumeracion no es la de la app real"
    assert all(r.path.startswith("/v1/") for r in g["rutas"]), "ruta fuera de /v1"
    assert g["sin_casar"] == [], "callables de ruta sin casar con el AST:\n" + "\n".join(g["sin_casar"])
    endpoints = {e for e, _ in g["raices"] if not e.startswith("modulo ") and "[dependencia]" not in e
                 and not e.startswith("exception_handler")}
    assert len(endpoints) == len(g["rutas"])


def test_objetivos_existen_con_su_firma(g):
    for nombre, fichero in OBJETIVOS.items():
        defs = g["objetivos_definidos"][nombre]
        assert [f.fichero for f in defs] == [fichero], f"{nombre}: definiciones {[(f.fichero, f.qualname) for f in defs]}"


def test_objetivos_reglas_existen_una_vez(g):
    for objetivo in OBJETIVOS_REGLAS:
        defs = g["objetivos_reglas_definidos"][objetivo]
        assert len(defs) == 1, f"{objetivo}: definiciones {[(f.fichero, f.qualname) for f in defs]}"


def test_control_positivo_el_grafo_alcanza_el_motor(g):
    # Sin este control, un grafo vacio pasaria el test negativo: OP-22 debe ser alcanzable desde la ruta VS-01.
    alc = {(f.fichero, f.qualname) for f in g["alcanzables"]}
    # Con el flag, las rutas de rentas 04a SI se registran (si no, el estado flag_on no probaria nada).
    assert any(r.path == "/v1/alquileres/terminacion" for r in g["rutas"]) == g["rentas_04a"]
    assert ("app/api/ejecucion_gasto_pagado.py", "registrar_gasto_pagado") in alc
    assert any(fi == "app/services/compuesto_service.py" and not q.startswith("<") for fi, q in alc)
    # Otros metodos de los mismos servicios SI son alcanzables: la exclusion es por funcion, no por modulo.
    assert any(fi == "app/services/previsiones_service.py" and q.startswith("PrevisionesService.") for fi, q in alc)


def _por_la_matriz(camino: list[str], qualname: str) -> bool:
    """El camino entra al objetivo desde un modulo de la matriz RN-02 que lo autoriza (B8: W6)."""
    return any(any(paso.startswith(m + ":") for paso in camino) and qualname in objs
               for m, objs in MATRIZ_ESCRITORES_REGLAS.items())


def test_ninguna_ruta_alcanza_rvrx_regla_ni_recalcular_futuras(g):
    malos = [f for f in g["alcanzables"] if f.nombre in OBJETIVOS and f.fichero == OBJETIVOS[f.nombre]
             and not _por_la_matriz(g["camino"](f), f.qualname)]
    assert malos == [], "\n\n".join("ALCANZABLE " + f.qualname + ":\n  " + "\n  ".join(g["camino"](f)) for f in malos)


def test_matriz_nominal_escritores_de_reglas(g):
    # RN-02 (O-A36, frontera): ningun objetivo alcanzable salvo a traves de un modulo de la matriz que lo permita.
    malos = violaciones_matriz(g["raices"], g["sucesores"], g["funciones"], OBJETIVOS_REGLAS,
                               MATRIZ_ESCRITORES_REGLAS)
    assert malos == [], [o for o, _, _ in malos]


def test_matriz_corregir_excepcion_solo_en_sus_dos_usos_nominales():
    usos = sorted(m for m, objs in MATRIZ_ESCRITORES_REGLAS.items() if "ReglasService.corregir_excepcion" in objs)
    # Proyeccion 04a (paquete RN v1.1 §3): E1 afirmaba [prorroga, revision] (M-E1-MAT-02, evidencia de E1); 04b (A1)
    # anade revision.py para confirmar el importe de un medio mes acordado (AD2 §3).
    assert usos == ["app/alquileres/prorroga.py", "app/alquileres/revision.py", "app/alquileres/terminacion.py"]
    usos = sorted(m for m, objs in MATRIZ_ESCRITORES_REGLAS.items() if "ReglasService.cerrar_vigencia" in objs)
    assert usos == ["app/alquileres/terminacion.py"]
    assert all(m.startswith("app/alquileres/") for m in MATRIZ_ESCRITORES_REGLAS)
    assert all(q in {o[1] for o in OBJETIVOS_REGLAS} for objs in MATRIZ_ESCRITORES_REGLAS.values() for q in objs)


def test_g_w5_mat_recalcular_futuras_solo_en_sus_dos_usos_nominales():
    # G-W5-MAT (enmienda RN-02 de W5, AJ-4/AJ-5): recalcular_futuras solo en prorroga (antiguo ultimo medio mes no
    # congelado) y terminacion (W6). Mutante de alcance M-W5-MAT: anadirlo a otro modulo (p. ej. alta.py).
    # Ampliada en 04b (A1.4 punto 4): revision.py (W8/W10) recalcula desde la fecha efectiva.
    usos = sorted(m for m, objs in MATRIZ_ESCRITORES_REGLAS.items() if "PrevisionesService.recalcular_futuras" in objs)
    assert usos == ["app/alquileres/prorroga.py", "app/alquileres/revision.py", "app/alquileres/terminacion.py"]
    assert "ReglasService.crear_version" not in MATRIZ_ESCRITORES_REGLAS["app/alquileres/prorroga.py"]
    assert "ReglasService.cerrar_vigencia" not in MATRIZ_ESCRITORES_REGLAS["app/alquileres/prorroga.py"]


def test_g_ren_03_a_crear_version_solo_en_revision_y_sin_exposicion(g):
    # G-REN-03-A INVERTIDA (A1.4 punto 4; la 0.3.0 prohibia revision.py en la matriz 04a): `crear_version` lo
    # autoriza SOLO revision.py, con exactamente sus tres objetivos, y NINGUNA ruta alcanza revision.py con el flag
    # en ningun estado (C-07). Mutante de alcance M-REN-03-A: conceder `crear_version` a otro modulo.
    usos = sorted(m for m, objs in MATRIZ_ESCRITORES_REGLAS.items() if "ReglasService.crear_version" in objs)
    assert usos == ["app/alquileres/revision.py"]
    assert MATRIZ_ESCRITORES_REGLAS["app/alquileres/revision.py"] == {
        "ReglasService.crear_version", "PrevisionesService.recalcular_futuras", "ReglasService.corregir_excepcion"}
    # Raices: todas las rutas y TODOS los modulos salvo el propio (su codigo de modulo no llama a nada del motor).
    raices = [(e, f) for e, f in g["raices"] if not any(e == f"modulo {m}" for m in NO_EXPUESTOS)]
    padre = alcanzables_con_barrera(raices, g["sucesores"], lambda f: False)
    expuestos = [g["por_id"][k] for k in padre if g["por_id"][k].fichero in NO_EXPUESTOS]
    assert expuestos == [], sorted(f.qualname for f in expuestos)
    # Control positivo: el modulo existe (si no, la ausencia de caminos seria trivial).
    assert any(f.fichero == "app/alquileres/revision.py" for f in g["funciones"])


def test_permisos_de_la_matriz_pendientes_hasta_e3(g):
    # Control positivo REAL por permiso: si el modulo autorizado existe, debe alcanzar lo que se le permite.
    # Hoy (E1) ninguno existe: PENDIENTE, nunca «no aplicable» (adenda ronda 3 §5).
    por_fichero = {}
    for f in g["funciones"]:
        por_fichero.setdefault(f.fichero, []).append(f)
    for modulo, objs in MATRIZ_ESCRITORES_REGLAS.items():
        if modulo not in por_fichero:
            continue
        raices = [(f"permiso {modulo}", f) for f in por_fichero[modulo]]
        padre = alcanzables_con_barrera(raices, g["sucesores"], lambda f: False)
        for q in objs:
            assert any(id(f) in padre for f in g["funciones"] if f.qualname == q), (modulo, q)
    if not any(m in por_fichero for m in MATRIZ_ESCRITORES_REGLAS):
        pytest.xfail("PENDIENTE (E3+): ningun modulo de app/alquileres existe todavia")


def test_homonimo_de_contratos_no_alcanza_reglas(g):
    # app.contratos usa `repo.cerrar_vigencia` (su repositorio): la arista cualificada no llega a ReglasService.
    alc = {(f.fichero, f.qualname) for f in g["alcanzables"]}
    assert ("app/contratos/repositorio.py", "cerrar_vigencia") in alc
    for f in g["alcanzables"]:
        if (f.fichero, f.qualname) == ("app/services/reglas_service.py", "ReglasService.cerrar_vigencia"):
            camino = g["camino"](f)
            assert _por_la_matriz(camino, f.qualname), camino            # solo W6 (terminacion.py), nunca contratos
            assert not any(p.startswith("app/contratos/") for p in camino), camino


# ------------------------------------------------------------------ controles sobre arbol sintetico (O-A36)
_SINTETICO = {
    "app/__init__.py": "",
    "app/services/__init__.py": "",
    "app/services/reglas_service.py": (
        "class ReglasService:\n"
        "    def cerrar_vigencia(self):\n        return 1\n"
        "    def corregir_excepcion(self):\n        return 2\n"),
    "app/alquileres/__init__.py": "",
    "app/alquileres/terminacion.py": (
        "from app.services.reglas_service import ReglasService\n"
        "def escribir():\n    return ReglasService().cerrar_vigencia()\n"),
    "app/otros/__init__.py": "",
    "app/otros/directo.py": (
        "from app.services.reglas_service import ReglasService\n"
        "def escribir():\n    return ReglasService().corregir_excepcion()\n"),
    "app/otros/transitivo.py": (
        "from app.otros import intermedio\n"
        "def escribir():\n    return intermedio.paso()\n"),
    "app/otros/intermedio.py": (
        "from app.services.reglas_service import ReglasService as RS\n"
        "def paso():\n    return RS().cerrar_vigencia()\n"),
    "app/otros/adaptador.py": (
        "def escribir(svc):\n    cb = svc.cerrar_vigencia\n    return ejecutar(cb)\n"
        "def ejecutar(f):\n    return f()\n"),
    "app/otros/homonimo.py": (
        "from app.otros import repo_propio as repo\n"
        "def escribir():\n    return repo.cerrar_vigencia()\n"),
    "app/otros/repo_propio.py": "def cerrar_vigencia():\n    return 3\n",
}
_OBJ_SINT = {("app/services/reglas_service.py", "ReglasService.cerrar_vigencia"),
             ("app/services/reglas_service.py", "ReglasService.corregir_excepcion")}
_MATRIZ_SINT = {"app/alquileres/terminacion.py": frozenset({"ReglasService.cerrar_vigencia"})}


@pytest.fixture(scope="module")
def sint(tmp_path_factory):
    base = tmp_path_factory.mktemp("arbol_230")
    for rel, texto in _SINTETICO.items():
        ruta = base / rel
        ruta.parent.mkdir(parents=True, exist_ok=True)
        ruta.write_text(texto, encoding="utf-8")
    funciones, clases, _ = indexar(base / "app", base)
    sucesores, _ = construir_sucesores(funciones, clases)
    por = {(f.fichero, f.qualname): f for f in funciones}
    return funciones, sucesores, por


def _viol(sint, raiz):
    funciones, sucesores, por = sint
    return {o[1] for o, _, _ in violaciones_matriz([("ruta", por[raiz])], sucesores, funciones, _OBJ_SINT,
                                                   _MATRIZ_SINT)}


def test_control_positivo_por_permiso(sint):
    assert _viol(sint, ("app/alquileres/terminacion.py", "escribir")) == set()


def test_control_negativo_directo_desde_frontera_no_autorizada(sint):
    assert _viol(sint, ("app/otros/directo.py", "escribir")) == {"ReglasService.corregir_excepcion"}


def test_control_negativo_transitivo_y_alias(sint):
    assert _viol(sint, ("app/otros/transitivo.py", "escribir")) == {"ReglasService.cerrar_vigencia"}


def test_control_negativo_adaptador(sint):
    assert _viol(sint, ("app/otros/adaptador.py", "escribir")) == {"ReglasService.cerrar_vigencia"}


def test_control_homonimo_en_otro_modulo_no_es_violacion(sint):
    assert _viol(sint, ("app/otros/homonimo.py", "escribir")) == set()


def test_despacho_dinamico_alcanzable_revisado(g):
    nuevos = [d for d in g["dinamicos"] if d not in DINAMICOS_REVISADOS]
    assert nuevos == [], f"despacho dinamico alcanzable sin revisar: {nuevos}"


# ------------------------------------------------------------------ F06-04a M2 B2 · frontera RN-17 (A2-04; RN-03)
def test_rn17_objetivos_existen_una_vez(g):
    for objetivo in set(OBJETIVOS_RN17) | set(REFERENTES_RN17):
        defs = [f for f in g["funciones"] if (f.fichero, f.qualname) == objetivo]
        assert len(defs) == 1, f"{objetivo}: definiciones {[(f.fichero, f.qualname) for f in defs]}"


def test_rn17_ninguna_ruta_alcanza_las_entradas_de_renta_sin_su_frontera(g):
    # Consumidores genericos (traductores de registro y gasto, reparto, hipotecas, productores del bloque
    # `prevision`, adaptadores de previsiones) no llegan a la via especializada.
    malos = violaciones_matriz(g["raices"], g["sucesores"], g["funciones"], OBJETIVOS_RN17, MATRIZ_FRONTERA_RN17)
    assert malos == [], [(o, g["camino"](f)) for o, f, _ in malos]


def test_rn17_referentes_directos_solo_la_composicion_nominal(g):
    # En TODO el arbol de app, alcanzable o no: tampoco desde llamadores indirectos (contrato E2 §5 GR, RN-17).
    objetivos = {o: [f for f in g["funciones"] if (f.fichero, f.qualname) == o] for o in REFERENTES_RN17}
    ids = {id(f): o for o, fs in objetivos.items() for f in fs}
    malos, vistos = [], set()
    for f in g["por_id"].values():
        for s in g["sucesores"](f):
            o = ids.get(id(s))
            if o is None or s is f:
                continue
            vistos.add((o[1], f.qualname))
            if not any(f.fichero == fi and (q is None or f.qualname == q) for fi, q in REFERENTES_RN17[o]):
                malos.append((o, f.fichero, f.qualname))
    assert sorted(set(malos)) == [], sorted(set(malos))
    # Control positivo: la cadena nominal de OP-22 existe y el grafo la ve (sin esto, un grafo ciego pasaria).
    assert ("_vincular_de_renta", "HechosCompuestosService.registrar_hecho_compuesto_renta") in vistos
    assert ("PrevisionesService.vincular_realidad_renta", "_vincular_de_renta") in vistos


def test_rn17_frontera_solo_cobro_y_perdon():
    assert sorted(MATRIZ_FRONTERA_RN17) == ["app/alquileres/cobro.py", "app/alquileres/perdon.py"]
    assert {q for objs in MATRIZ_FRONTERA_RN17.values() for q in objs} == {q for _, q in OBJETIVOS_RN17}
    assert not any(m in MATRIZ_ESCRITORES_REGLAS for m in MATRIZ_FRONTERA_RN17)


def test_rn17_permisos_pendientes_hasta_b3_b4(g):
    # Control positivo REAL por permiso (como el de la matriz de reglas): PENDIENTE hasta que exista el modulo.
    por_fichero = {}
    for f in g["funciones"]:
        por_fichero.setdefault(f.fichero, []).append(f)
    for modulo, objs in MATRIZ_FRONTERA_RN17.items():
        if modulo not in por_fichero:
            continue
        raices = [(f"permiso {modulo}", f) for f in por_fichero[modulo]]
        padre = alcanzables_con_barrera(raices, g["sucesores"], lambda f: False)
        for q in objs:
            assert any(id(f) in padre for f in g["funciones"] if f.qualname == q), (modulo, q)
    if not all(m in por_fichero for m in MATRIZ_FRONTERA_RN17):
        pytest.xfail("PENDIENTE (B3/B4): app/alquileres/cobro.py o perdon.py aun no existen")
