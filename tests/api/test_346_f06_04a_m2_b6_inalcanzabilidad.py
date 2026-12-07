# ============================================================
# GAPTO MOBILE 2027
# Fichero: test_346_f06_04a_m2_b6_inalcanzabilidad.py
# Ruta: tests/api/test_346_f06_04a_m2_b6_inalcanzabilidad.py
# Descripcion: F06-04a M2 B6 (mandato 56f7f138…): inalcanzabilidad permanente (paquete RN v1.1 A1-02, adenda A2 r1
#   A2-06; contrato F06-04 E2 §5 GR «G-02-j · Disposicion por via»). PERMANENTE: no se retira al recerrar 04a.
#   1. BFS POR METODO sobre todo backend/app desde TODAS las rutas HTTP (funciones decoradas con app.get/post/...)
#      y desde app.alquileres: resolucion lexica de anidadas, alias de modulo (`import x as y`, `from a import b`),
#      `self`/`cls` a la propia clase y, si no, CUALQUIER metodo de clase con ese nombre (sobreaproximacion: un alias
#      o wrapper nuevo no puede esconder una llamada). Inventario minimo de A2-06: corregir_hecho, anular_hecho,
#      revertir_movimiento, retirar_vinculo, corregir_vinculo, cerrar_posicion, reabrir_posicion -> NINGUNO
#      alcanzable. Controles positivos (metodos que SI se alcanzan) y negativos plantados (directo, indirecto,
#      alias) para que el analisis no sea vacuo.
#   2. Llamadas dinamicas no resolubles (getattr con nombre no constante) en codigo alcanzable: NO se clasifican como
#      inexistentes; se fija la linea base (2 lecturas de campo del resultado en app.py, sin invocacion) y cualquier
#      sitio nuevo falla.
#   3. Listas nominales: METODOS_M5 / VEDADOS_M5 (I3-M5) y EXCEPCIONES_I3 no se amplian.
#   4. Tipos: OP-21P solo GASTO, OP-21T solo TRANSFERENCIA, correccion de reparto solo GASTO (la restriccion
#      efectiva esta en api/ejecucion_reparto.py, whitelist AJ-M3-DEC-09; A2-06), corregir-categoria solo V3
#      (A2-01, B5). Estatico (literal de la guarda) + dinamico: un INGRESO (cobro de renta W2) se rechaza en cada
#      ruta con su codigo y huella identica.
# Version: 0.1.0 (F06-04a M2 B6)
# ============================================================

from __future__ import annotations

import ast
import pathlib
import uuid
from collections import defaultdict, deque

import f06_02_03_helpers as c
import test_342_f06_04a_m2_b3_cobro as b3
import test_345_f06_04a_m2_b6_v15_v18 as b6
import vs01_api_helpers as h

RAIZ = pathlib.Path(__file__).resolve().parents[2]
APP = RAIZ / "backend" / "app"

INVENTARIO = (
    "app.services.hechos_service:HechosService.corregir_hecho",
    "app.services.hechos_service:HechosService.anular_hecho",
    "app.services.tesoreria_service:TesoreriaService.revertir_movimiento",
    "app.services.previsiones_service:PrevisionesService.retirar_vinculo",
    "app.services.previsiones_service:PrevisionesService.corregir_vinculo",
    "app.services.posiciones_service:PosicionesService.cerrar_posicion",
    "app.services.posiciones_service:PosicionesService.reabrir_posicion",
)
#: Controles positivos: si el analisis dejara de verlos, seria vacuo.
ALCANZABLES = (
    "app.services.previsiones_service:PrevisionesService.vincular_realidad",
    "app.services.previsiones_service:PrevisionesService.vincular_realidad_renta",
    "app.services.anulacion_tesoreria_service:AnulacionTesoreriaService.anular_registro",
    "app.services.devoluciones_service:DevolucionesService.devolver",
    "app.services.correccion_tesoreria_service:CorreccionTesoreriaService.corregir_pago",
)
#: Linea base de A2-06 (llamadas dinamicas no resolubles en codigo alcanzable): solo LEEN un campo del resultado.
DINAMICAS_BASE = frozenset({"app.api.app:create_app._comando_maestro", "app.api.app:create_app._comando_plantilla"})


def _modulo(p: pathlib.Path) -> str:
    return ".".join(p.relative_to(RAIZ / "backend").with_suffix("").parts)


class Grafo:
    """Grafo de llamadas por metodo de backend/app (ver cabecera)."""

    def __init__(self, extra: dict[str, str] | None = None) -> None:
        self.fun: dict[str, ast.AST] = {}
        self.metodos: dict[str, set[str]] = defaultdict(set)
        self.modfun: dict[str, dict[str, str]] = defaultdict(dict)
        self.clase_de: dict[str, str] = {}
        self.hijos: dict[str, dict[str, str]] = defaultdict(dict)
        self.padre: dict[str, str | None] = {}
        self.modulo: dict[str, str] = {}
        self.alias: dict[str, dict] = {}
        self.rutas: list[str] = []
        self.dinamicas: dict[str, list[int]] = defaultdict(list)
        extra = extra or {}
        ficheros = {_modulo(p): p.read_text(encoding="utf-8") for p in sorted(APP.rglob("*.py"))}
        for m, texto in extra.items():
            ficheros[m] = ficheros.get(m, "") + "\n" + texto + "\n"
        for m, texto in ficheros.items():
            arbol = ast.parse(texto)
            al = {}
            for n in ast.walk(arbol):
                if isinstance(n, ast.Import):
                    for a in n.names:
                        al[a.asname or a.name.split(".")[0]] = ("mod", a.name if a.asname else a.name.split(".")[0])
                elif isinstance(n, ast.ImportFrom) and n.module:
                    for a in n.names:
                        al[a.asname or a.name] = ("de", f"{n.module}.{a.name}", n.module, a.name)
            self.alias[m] = al
            self._visitar(arbol, m, None, None, "")

    def _visitar(self, nodo, m, clase, padre, pref) -> None:
        for n in ast.iter_child_nodes(nodo):
            if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
                i = f"{m}:{pref}{n.name}"
                self.fun[i], self.modulo[i], self.padre[i] = n, m, padre
                if padre is not None:
                    self.hijos[padre][n.name] = i
                elif clase is not None:
                    self.metodos[n.name].add(i)
                    self.clase_de[i] = clase
                else:
                    self.modfun[m][n.name] = i
                for d in n.decorator_list:
                    if isinstance(d, ast.Call) and isinstance(d.func, ast.Attribute) and d.func.attr in (
                            "get", "post", "put", "patch", "delete"):
                        self.rutas.append(i)
                self._visitar(n, m, None, i, f"{pref}{n.name}.")
            elif isinstance(n, ast.ClassDef) and padre is None:
                self._visitar(n, m, n.name, None, f"{pref}{n.name}.")

    def _nombre(self, i: str, nombre: str) -> set[str]:
        x: str | None = i
        while x is not None:
            if nombre in self.hijos[x]:
                return {self.hijos[x][nombre]}
            x = self.padre[x]
        m = self.modulo[i]
        if nombre in self.modfun[m]:
            return {self.modfun[m][nombre]}
        a = self.alias[m].get(nombre)
        if a and a[0] == "de" and a[3] in self.modfun.get(a[2], {}):
            return {self.modfun[a[2]][a[3]]}
        return set()

    def _raiz(self, i: str) -> str:
        while self.padre.get(i) is not None:
            i = self.padre[i]
        return i

    def _atributo(self, i: str, f: ast.Attribute) -> set[str]:
        m = self.modulo[i]
        v = f.value
        if isinstance(v, ast.Name):
            a = self.alias[m].get(v.id)
            if a and a[1] in self.modfun:                                    # alias de modulo
                return {self.modfun[a[1]][f.attr]} if f.attr in self.modfun[a[1]] else set()
            if v.id in ("self", "cls"):
                clase = self.clase_de.get(self._raiz(i))
                propios = {x for x in self.metodos[f.attr] if self.clase_de.get(x) == clase and self.modulo[x] == m}
                if propios:
                    return propios
        return set(self.metodos[f.attr])                                     # sobreaproximacion

    def salidas(self, i: str) -> set[str]:
        res: set[str] = set()
        for x in ast.walk(self.fun[i]):
            if isinstance(x, ast.Call) and isinstance(x.func, ast.Name) and x.func.id == "getattr" \
                    and len(x.args) > 1 and not isinstance(x.args[1], ast.Constant):
                self.dinamicas[i].append(x.lineno)
            if isinstance(x, ast.Attribute):
                res |= self._atributo(i, x)
            elif isinstance(x, ast.Name):
                res |= self._nombre(i, x.id)
        return res

    def alcanzables(self) -> set[str]:
        entradas = set(self.rutas) | {i for i in self.fun if self.modulo[i].startswith("app.alquileres.")}
        vistos, cola = set(entradas), deque(entradas)
        while cola:
            for d in self.salidas(cola.popleft()):
                if d not in vistos:
                    vistos.add(d)
                    cola.append(d)
        return vistos


_GRAFO: list = []


def _grafo() -> tuple[Grafo, set[str]]:
    if not _GRAFO:
        g = Grafo()
        _GRAFO.append((g, g.alcanzables()))
    return _GRAFO[0]


# ------------------------------------------------------------------ 1. BFS por metodo
def test_a2_06_inventario_no_alcanzable_desde_rutas_ni_alquileres():
    g, vistos = _grafo()
    assert len(g.rutas) >= 150                                   # todas las rutas HTTP montadas, no una muestra
    for objetivo in INVENTARIO:
        assert objetivo in g.fun, objetivo                       # el metodo existe (si se renombra, se revisa aqui)
        assert objetivo not in vistos, f"ALCANZABLE (STOP A1-02): {objetivo}"


def test_a2_06_controles_positivos():
    g, vistos = _grafo()
    for objetivo in ALCANZABLES:
        assert objetivo in vistos, objetivo


def _plantado(extra: dict[str, str], objetivo: str) -> bool:
    g = Grafo(extra)
    return objetivo in g.alcanzables()


def test_a2_06_negativos_plantados_directo_indirecto_y_alias():
    directo = {"app.alquileres.cobro": "def _plantado(u):\n    return HechosService(u).anular_hecho(None, None)"}
    assert _plantado(directo, INVENTARIO[1])
    indirecto = {"app.alquileres.cobro": "from app.services import puente_plantado as pp\n"
                                         "def _plantado(u):\n    return pp.puente(u)",
                 "app.services.puente_plantado": "def puente(u):\n    return u.revertir_movimiento(None, None)"}
    assert _plantado(indirecto, INVENTARIO[2])
    alias = {"app.api.ejecucion_registro": "from app.services.previsiones_service import PrevisionesService as P\n"
                                           "def _plantado(u):\n    return P(u).retirar_vinculo(None, None)\n"
                                           "def registrar_ingreso_cobrado_bis(u):\n    return _plantado(u)",
             "app.alquileres.rutas": "from app.api.ejecucion_registro import registrar_ingreso_cobrado_bis as _r"
                                     "\ndef _plantado2(u):\n    return _r(u)"}
    assert _plantado(alias, INVENTARIO[3])
    ruta_nueva = {"app.api.ejecucion_prevision": "@app.post('/x')\ndef _ruta(u):\n    return u.corregir_vinculo(1)"}
    assert _plantado(ruta_nueva, INVENTARIO[4])


# ------------------------------------------------------------------ 2. llamadas dinamicas
def test_a2_06_llamadas_dinamicas_no_resolubles_fijadas():
    g, vistos = _grafo()
    sitios = {i for i in g.dinamicas if i in vistos}
    assert sitios == DINAMICAS_BASE, sitios
    for i in sitios:                                             # solo LEEN un campo: el getattr no es llamado
        llamados = {id(x.func) for x in ast.walk(g.fun[i]) if isinstance(x, ast.Call)}
        for x in ast.walk(g.fun[i]):
            if isinstance(x, ast.Call) and getattr(x.func, "id", None) == "getattr":
                assert id(x) not in llamados, i


# ------------------------------------------------------------------ 3. listas nominales
def test_a1_02_listas_nominales_sin_ampliar():
    import test_154_f05_01_inventario_categorias as i154
    assert i154.METODOS_M5 == frozenset({"vincular_realidad", "omitir", "dar_por_realizada", "corregir_estado_terminal"})
    assert {"retirar_vinculo", "corregir_vinculo"} <= i154.VEDADOS_M5
    assert set(i154.EXCEPCIONES_I3) == {
        "backend/app/api/ejecucion_devolucion.py", "backend/app/api/ejecucion_correccion.py",
        "backend/app/api/ejecucion_anulacion.py", "backend/app/api/ejecucion_reparto.py", i154.EXCEPCION_M5,
        i154.EXCEPCION_V3}


# ------------------------------------------------------------------ 4. tipos (estatico)
def _fuente(rel: str) -> str:
    return (RAIZ / rel).read_text(encoding="utf-8")


def test_a1_02_tipos_estatico():
    ct = _fuente("backend/app/services/correccion_tesoreria_service.py")
    pago = ct[ct.index("    def _elegibilidad_pago"):ct.index("    def ", ct.index("    def _elegibilidad_pago") + 10)]
    assert '        if hecho["tipo"] != TIPO_GASTO:\n            raise _fuera("TIPO_NO_SOPORTADO")\n' in pago
    tr = ct[ct.index("    def _elegibilidad_transferencia"):]
    assert ('        if hecho["tipo"] != TIPO_TRANSFERENCIA or salida is None or entrada is None:\n'
            '            raise _fuera("TIPO_NO_SOPORTADO")\n') in tr
    assert 'TIPO_GASTO = "GASTO"\nTIPO_TRANSFERENCIA = "TRANSFERENCIA"\n' in ct
    rp = _fuente("backend/app/api/ejecucion_reparto.py")
    assert ('        if (estado["estado"] != "ACTIVO" or estado["tipo"] != "GASTO" or estado["es_devolucion"]\n'
            '                or len(gastos) != 1 or any(e[1] == "INGRESO" for e in estado["efectos"])):\n'
            '            return RechazoRegistro(REPARTO_NO_CORREGIBLE, {"motivo": "TIPO_NO_ADMITIDO"})\n') in rp


# ------------------------------------------------------------------ 4. tipos (dinamico, con un INGRESO de renta)
def _escena():
    m = b3.M()
    cli = m.cliente("2026-12-02T10:00:00")
    return m, cli, b6.w2(m, cli)


def test_a1_02_op21p_rechaza_un_ingreso():
    m, cli, hecho = _escena()
    v, movs = b6.versiones(m.owner, hecho)
    cuerpo = {"intencion_id": str(uuid.uuid4()), "row_version": v, "movimiento_row_version": list(movs.values())[0],
              "motivo": "Importe mal tecleado", "error_de_registro": True, "importe": "300.00"}
    antes = c.huella()
    r = cli.post(f"/v1/hechos/{hecho}/corregir-pago", json=cuerpo, headers=h.AUTH)
    assert r.status_code == 409 and r.json()["codigo"] == "CORRECCION_AGREGADA_REQUERIDA", r.text
    assert "TIPO_NO_SOPORTADO" in r.text and c.huella() == antes


def test_a1_02_op21t_rechaza_un_ingreso():
    m, cli, hecho = _escena()
    v, movs = b6.versiones(m.owner, hecho)
    cuerpo = {"intencion_id": str(uuid.uuid4()), "row_version": v,
              "movimientos_row_version": {str(k): rv for k, rv in movs.items()},
              "motivo": "Importe mal tecleado", "error_de_registro": True, "importe": "300.00"}
    antes = c.huella()
    r = cli.post(f"/v1/transferencias/{hecho}/corregir", json=cuerpo, headers=h.AUTH)
    assert r.status_code == 409 and r.json()["codigo"] == "CORRECCION_AGREGADA_REQUERIDA", r.text
    assert "TIPO_NO_SOPORTADO" in r.text and c.huella() == antes


def test_a1_02_correccion_de_reparto_rechaza_un_ingreso():
    m, cli, hecho = _escena()
    partes = [{"atribucion_id": str(a), "importe": "190.00"} for (a,) in m.q(
        "SELECT a.id FROM gapto.efecto_atribuciones a JOIN gapto.hecho_efectos e ON e.id = a.efecto_id "
        "WHERE e.hecho_id = %s", (hecho,))]
    v, _ = b6.versiones(m.owner, hecho)
    antes = c.huella()
    r = cli.post(f"/v1/hechos/{hecho}/reparto", json={"row_version": v, "motivo": "reparto", "partes": partes},
                 headers=h.AUTH)
    assert r.status_code == 409 and r.json()["codigo"] == "REPARTO_NO_CORREGIBLE", r.text
    assert r.json()["detalle"]["motivo"] == "TIPO_NO_ADMITIDO" and c.huella() == antes
