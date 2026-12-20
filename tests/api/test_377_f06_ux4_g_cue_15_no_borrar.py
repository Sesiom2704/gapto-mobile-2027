# ============================================================
# GAPTO MOBILE 2027
# Fichero: test_377_f06_ux4_g_cue_15_no_borrar.py
# Ruta: tests/api/test_377_f06_ux4_g_cue_15_no_borrar.py
# Descripcion: F06 0912N · G-CUE-15 «Ninguna ruta borra cuentas» (CONTRATO_F06-UX4_CUENTAS_v0.8 §4; AJ-UX4-07,
#   AJ-UX4V2-07) y STOP C (T-CUE-10, T-CUE-17). Guarda ESTATICA (sin base de datos):
#   1. DELETE/TRUNCATE directo sobre `cuentas` o `cuenta_participaciones` en backend/app y scripts/: 0 aciertos.
#      En tests/: solo las excepciones NOMINALES del contrato (test_025, test_027, test_029), con su recuento exacto.
#      El DELETE de `cuenta_capacidades` (writer unico) queda fuera del alcance.
#   2. DELETE con SQL construido dinamicamente (f-string, concatenacion, .format, %s o sql.SQL con la tabla variable):
#      solo la excepcion nominal `rv3_p9_runtime.probe_b`, justificada comprobando que sus tablas salen de
#      RESTRICT_ENTIDAD / RESTRICT_SUBTIPO de rv3_p5b_rf04015 y que ninguna es de cuentas.
#   3. Alcanzabilidad TRANSITIVA desde O1/O3 (todas las funciones de app.cuentas): grafo de llamadas y referencias
#      por AST (alias de import, from-import, Clase.metodo, self.metodo, Clase(...).metodo, funciones pasadas como
#      valor y lambdas). Ningun camino alcanza `revertir_movimiento` ni las firmas de las ops 15-18 (tren 2):
#      op 15 UPDATE de cuenta_participaciones; op 16 UPDATE de tipo/naturaleza/flags/moneda/apertura de cuentas;
#      op 17 `_liquidez_atribuible`; op 18 INSERT en movimientos_tesoreria. Tampoco un DELETE de cuentas.
#      Control positivo: un modulo sintetico con esos caminos SI se detecta (la guarda no es vacia).
#   Mutantes diferenciados (scripts/mutantes/f06_0912n_cuentas.py): M-G15-DIRECTO, M-G15-INDIRECTO,
#   M-G15-REVERTIR y M-G15-OPS.
# Version: 0.1.1 (1219 INTEG4, I3-01, decision 17an): EXCEPCIONES_TESTS admite tests/api/test_320_l06_huella_op8.py (3).
# Version: 0.1.0 (F06 0912N, rama ta-cuentas-o1o3)
# ============================================================
from __future__ import annotations

import ast
import pathlib
import re

RAIZ = pathlib.Path(__file__).resolve().parents[2]
BACKEND = RAIZ / "backend"
APP = BACKEND / "app"
SCRIPTS = RAIZ / "scripts"
TESTS = RAIZ / "tests"

#: El arnes de mutantes de este bloque contiene los mutantes como TEXTO (mismo criterio que test_182 EXCLUIDOS).
EXCLUIDOS = {"scripts/mutantes/f06_0912n_cuentas.py"}
#: Excepciones nominales de tests/ (contrato §4: test_025:306, test_027:1135, test_029:363,378 sobre `cuentas`; se
#: declaran tambien los DELETE de `cuenta_participaciones` de los mismos ficheros, que el contrato no enumera).
EXCEPCIONES_TESTS = {
    "tests/database/test_025_b22_participacion_y_alcances.py": 3,
    "tests/database/test_027_concurrencia.py": 2,
    "tests/database/test_029_f03_02_0260_fail_closed_y_cambio_de_padre.py": 4,
    # I3-01 (decision 17an de Moises): fixtures de mutacion L-06 de B4/op 8 (3 cadenas de DELETE sobre cuentas)
    "tests/api/test_320_l06_huella_op8.py": 3,
}
#: Excepcion nominal de DELETE dinamico (contrato §4).
EXCEPCIONES_DINAMICAS = {("scripts/migration_v3/rv3_p9_runtime.py", "probe_b")}
TABLAS = ("cuentas", "cuenta_participaciones")

_DIRECTO = re.compile(r"\b(DELETE\s+FROM|TRUNCATE(\s+TABLE)?)\s+(ONLY\s+)?(gapto\s*\.\s*)?\"?(cuentas|cuenta_participaciones)\b",
                      re.IGNORECASE)
_DINAMICO = re.compile(r"\bDELETE\s+FROM\s+(ONLY\s+)?(gapto\s*\.\s*)?(\{|%s|%\(|$)", re.IGNORECASE)
FIRMAS = {
    "op15": re.compile(r"\bUPDATE\s+(ONLY\s+)?(gapto\s*\.\s*)?cuenta_participaciones\b", re.IGNORECASE),
    "op16": re.compile(r"\bUPDATE\s+(ONLY\s+)?(gapto\s*\.\s*)?cuentas\s+SET\b.*\b(tipo|naturaleza|saldo_apertura|"
                       r"fecha_inicio_ledger|computa_liquidez|computa_patrimonio|permite_negativo|moneda)\s*=",
                       re.IGNORECASE | re.DOTALL),
    "op18": re.compile(r"\bINSERT\s+INTO\s+(gapto\s*\.\s*)?movimientos_tesoreria\b", re.IGNORECASE),
    "borrado": _DIRECTO,
}
NOMBRES_PROHIBIDOS = {"revertir_movimiento": "revertir_movimiento", "_liquidez_atribuible": "op17"}


def _rel(p: pathlib.Path) -> str:
    return p.relative_to(RAIZ).as_posix()


# ------------------------------------------------------------------ cadenas de un AST
def _texto_joined(n: ast.JoinedStr) -> str:
    return "".join(v.value if isinstance(v, ast.Constant) and isinstance(v.value, str) else "{}" for v in n.values)


def _cadenas(arbol: ast.AST) -> list[tuple[str, ast.AST]]:
    """Literales de texto, f-strings (con «{}» por cada parte variable) y concatenaciones `"..." + x` (marca el corte
    con fin de cadena para que el patron dinamico lo vea)."""
    salida = []
    for n in ast.walk(arbol):
        if isinstance(n, ast.Constant) and isinstance(n.value, str):
            salida.append((n.value, n))
        elif isinstance(n, ast.JoinedStr):
            salida.append((_texto_joined(n), n))
    return salida


def _funcion_de(arbol: ast.Module, nodo: ast.AST) -> str:
    for f in ast.walk(arbol):
        if isinstance(f, (ast.FunctionDef, ast.AsyncFunctionDef)) and \
                f.lineno <= getattr(nodo, "lineno", -1) <= (f.end_lineno or f.lineno):
            return f.name
    return "<modulo>"


def _ficheros(raices, sufijos=(".py",)) -> list[pathlib.Path]:
    out = []
    for r in raices:
        out += [p for p in sorted(r.rglob("*")) if p.suffix in sufijos and _rel(p) not in EXCLUIDOS
                and "__pycache__" not in p.parts]
    return out


# ------------------------------------------------------------------ 1 · DELETE directo
def _directos(p: pathlib.Path) -> int:
    texto = p.read_text(encoding="utf-8", errors="replace")
    if p.suffix != ".py":
        return len(_DIRECTO.findall(texto))
    return sum(1 for s, _ in _cadenas(ast.parse(texto)) if _DIRECTO.search(s))


def test_t_cue_17_ningun_delete_directo_en_backend_ni_scripts():
    aciertos = {_rel(p): n for p in _ficheros((APP, SCRIPTS), (".py", ".sql", ".ps1", ".sh"))
                if (n := _directos(p))}
    assert aciertos == {}, aciertos


def test_t_cue_17_tests_solo_excepciones_nominales():
    aciertos = {_rel(p): n for p in _ficheros((TESTS,)) if (n := _directos(p))}
    assert aciertos == EXCEPCIONES_TESTS, aciertos


# ------------------------------------------------------------------ 2 · DELETE dinamico
def _dinamicos(raices) -> set[tuple[str, str]]:
    salida = set()
    for p in _ficheros(raices):
        arbol = ast.parse(p.read_text(encoding="utf-8"))
        for s, nodo in _cadenas(arbol):
            if _DINAMICO.search(s.strip() if s.strip().upper().endswith("FROM") else s) or \
                    re.search(r"\bDELETE\s+FROM\s*$", s, re.IGNORECASE):
                salida.add((_rel(p), _funcion_de(arbol, nodo)))
    return salida


def test_delete_dinamico_solo_la_excepcion_nominal():
    assert _dinamicos((APP, SCRIPTS)) == EXCEPCIONES_DINAMICAS


def test_la_excepcion_dinamica_de_rv3_no_alcanza_cuentas():
    """rv3_p9_runtime.probe_b borra `gapto.{t}` con t de `_protectores`, que solo recorre RESTRICT_ENTIDAD y
    RESTRICT_SUBTIPO de rv3_p5b_rf04015 (referencias RESTRICT hacia entidades y sus subtipos)."""
    fuente = (SCRIPTS / "migration_v3" / "rv3_p9_runtime.py").read_text(encoding="utf-8")
    prot = fuente[fuente.index("def _protectores"):fuente.index("def _clonar")]
    assert "P5B.RESTRICT_ENTIDAD.items()" in prot and "P5B.RESTRICT_SUBTIPO.get(sub, {}).items()" in prot
    arbol = ast.parse((SCRIPTS / "migration_v3" / "rv3_p5b_rf04015.py").read_text(encoding="utf-8"))
    tablas = set()
    for n in arbol.body:
        if isinstance(n, ast.Assign) and any(getattr(t, "id", "") in ("RESTRICT_ENTIDAD", "RESTRICT_SUBTIPO")
                                             for t in n.targets):
            valor = ast.literal_eval(n.value)
            for k, v in valor.items():
                tablas |= set(v) if isinstance(v, dict) else {k}
    assert tablas and not (tablas & set(TABLAS)), tablas


# ------------------------------------------------------------------ 3 · alcanzabilidad transitiva
class Grafo:
    def __init__(self, fuentes: dict[str, str]):
        self.mods = {m: ast.parse(s) for m, s in fuentes.items()}
        self.funcs: dict[tuple[str, str], ast.AST] = {}
        self.clases: set[tuple[str, str]] = set()
        self.alias: dict[str, dict[str, tuple]] = {}
        self.consts: dict[str, dict[str, str]] = {}
        for m, arbol in self.mods.items():
            self.alias[m], self.consts[m] = {}, {}
            for n in arbol.body:
                if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    self.funcs[(m, n.name)] = n
                elif isinstance(n, ast.ClassDef):
                    self.clases.add((m, n.name))
                    for f in n.body:
                        if isinstance(f, (ast.FunctionDef, ast.AsyncFunctionDef)):
                            self.funcs[(m, f"{n.name}.{f.name}")] = f
                elif isinstance(n, ast.Assign) and isinstance(n.value, ast.Constant) and isinstance(n.value.value, str):
                    for t in n.targets:
                        if isinstance(t, ast.Name):
                            self.consts[m][t.id] = n.value.value
            for n in ast.walk(arbol):                      # imports de modulo y diferidos dentro de funciones
                if isinstance(n, ast.Import):
                    for a in n.names:
                        if a.asname:
                            self.alias[m][a.asname] = ("mod", a.name)
                elif isinstance(n, ast.ImportFrom) and n.module and n.level == 0:
                    for a in n.names:
                        nombre = a.asname or a.name
                        completo = f"{n.module}.{a.name}"
                        self.alias[m][nombre] = ("mod", completo) if completo in self.mods else ("obj", n.module, a.name)

    def _resolver(self, m: str, expr: ast.AST, clase: str | None) -> list[tuple[str, str]]:
        al = self.alias[m]
        if isinstance(expr, ast.Name):
            if (m, expr.id) in self.funcs:
                return [(m, expr.id)]
            if (m, expr.id) in self.clases:
                return [(m, f"{expr.id}.__init__")]
            t = al.get(expr.id)
            if t and t[0] == "obj":
                return [(t[1], t[2]), (t[1], f"{t[2]}.__init__")]
        elif isinstance(expr, ast.Attribute):
            base = expr.value
            if isinstance(base, ast.Name):
                t = al.get(base.id)
                if t and t[0] == "mod":
                    return [(t[1], expr.attr), (t[1], f"{expr.attr}.__init__")]
                if t and t[0] == "obj":
                    return [(t[1], f"{t[2]}.{expr.attr}")]
                if base.id in ("self", "cls") and clase:
                    return [(m, f"{clase}.{expr.attr}")]
                if (m, base.id) in self.clases:
                    return [(m, f"{base.id}.{expr.attr}")]
            if isinstance(base, ast.Call):
                return [(mm, f"{c.split('.')[0]}.{expr.attr}") for mm, c in self._resolver(m, base.func, clase)]
        return []

    def alcanzables(self, entradas: list[tuple[str, str]]) -> set[tuple[str, str]]:
        vistos, pila = set(), [e for e in entradas if e in self.funcs]
        while pila:
            nodo = pila.pop()
            if nodo in vistos:
                continue
            vistos.add(nodo)
            m, q = nodo
            clase = q.split(".")[0] if "." in q else None
            for n in ast.walk(self.funcs[nodo]):
                if isinstance(n, (ast.Name, ast.Attribute)):
                    for destino in self._resolver(m, n, clase):
                        if destino in self.funcs and destino not in vistos:
                            pila.append(destino)
        return vistos

    def infracciones(self, alcanzados: set[tuple[str, str]]) -> list[str]:
        out = []
        for m, q in sorted(alcanzados):
            nodo = self.funcs[(m, q)]
            if q.split(".")[-1] in NOMBRES_PROHIBIDOS:
                out.append(f"{NOMBRES_PROHIBIDOS[q.split('.')[-1]]}: {m}.{q}")
            textos = [s for s, _ in _cadenas(nodo)]
            for n in ast.walk(nodo):
                nombre = n.attr if isinstance(n, ast.Attribute) else n.id if isinstance(n, ast.Name) else None
                if nombre in NOMBRES_PROHIBIDOS:
                    out.append(f"{NOMBRES_PROHIBIDOS[nombre]}: {m}.{q} -> {nombre}")
                if isinstance(n, ast.Name) and n.id in self.consts[m]:
                    textos.append(self.consts[m][n.id])
                if isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name):
                    t = self.alias[m].get(n.value.id)
                    if t and t[0] == "mod" and n.attr in self.consts.get(t[1], {}):
                        textos.append(self.consts[t[1]][n.attr])
            for s in textos:
                if _DINAMICO.search(s) or re.search(r"\bDELETE\s+FROM\s*$", s, re.IGNORECASE):
                    out.append(f"borrado dinamico: {m}.{q}")
                for op, patron in FIRMAS.items():
                    if patron.search(s):
                        out.append(f"{op}: {m}.{q}")
        return sorted(set(out))


def _fuentes_backend() -> dict[str, str]:
    return {".".join(p.relative_to(BACKEND).with_suffix("").parts).removesuffix(".__init__"):
            p.read_text(encoding="utf-8") for p in sorted(APP.rglob("*.py")) if "__pycache__" not in p.parts}


def _entradas(g: Grafo) -> list[tuple[str, str]]:
    return [k for k in g.funcs if k[0].startswith("app.cuentas")]


def test_t_cue_10_o1_o3_no_alcanzan_revertir_ni_ops_15_18():
    g = Grafo(_fuentes_backend())
    alcanzados = g.alcanzables(_entradas(g))
    # el grafo no es vacio: O1 llega al writer unico de capacidades y O3 a la auditoria
    assert ("app.capacidades.servicio", "cambiar") in alcanzados
    assert ("app.repositories.auditoria_repository", "registrar") in alcanzados
    assert ("app.cuentas.alta", "alta") in alcanzados and ("app.cuentas.edicion", "editar") in alcanzados
    assert g.infracciones(alcanzados) == []


SINTETICO = '''
from app.services.tesoreria_service import TesoreriaService
from app.patrimonio import compra as cp

SQL_OP15 = "UPDATE gapto.cuenta_participaciones SET vigente_hasta = %s"

def via_revertir(s):
    TesoreriaService(s).revertir_movimiento(None)

def via_op15(s):
    s.ejecutar(SQL_OP15)

def via_op16(s):
    s.ejecutar("UPDATE gapto.cuentas SET tipo = %s WHERE id = %s")

def via_op17(s):
    return cp._liquidez_atribuible(s, [])

def via_op18(s):
    s.ejecutar("INSERT INTO gapto.movimientos_tesoreria (id) VALUES (%s)")

def via_borrado(s, tabla):
    s.ejecutar(f"DELETE FROM gapto.{tabla} WHERE id = %s")
'''


def test_control_positivo_la_guarda_detecta_cada_camino():
    fuentes = _fuentes_backend()
    fuentes["app.cuentas.sintetico"] = SINTETICO
    fuentes["app.cuentas.edicion"] += "\n\ndef _puente(s):\n    from app.cuentas import sintetico\n" \
                                      "    sintetico.via_revertir(s)\n    sintetico.via_op15(s)\n"
    g = Grafo(fuentes)
    inf = g.infracciones(g.alcanzables([("app.cuentas.edicion", "_puente")]))
    assert any(x.startswith("revertir_movimiento") for x in inf) and any(x.startswith("op15") for x in inf), inf
    inf_todo = g.infracciones(g.alcanzables([k for k in g.funcs if k[0] == "app.cuentas.sintetico"]))
    for op in ("revertir_movimiento", "op15", "op16", "op17", "op18", "borrado dinamico"):
        assert any(x.startswith(op) for x in inf_todo), (op, inf_todo)
