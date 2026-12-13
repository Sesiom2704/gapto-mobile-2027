# ============================================================
# GAPTO MOBILE 2027
# Fichero: test_212_f05_gate_g9_rol_real.py
# Ruta: tests/api/test_212_f05_gate_g9_rol_real.py
# Descripcion: F05-GATE G9 (F05 §49.16.2; F05-D050 §64.7): seguridad con el
#   ROL REAL de aplicacion (el adaptador ejecuta como gapto_runtime con la GUC
#   de owner; aqui nunca como superusuario salvo para leer la huella).
#     - Inventario: todas las rutas /v1/* de la app se recorren desde la propia
#       app (FastAPI), no desde una lista escrita a mano.
#     - Aislamiento: el owner B tiene un recurso REAL de cada tipo que aparece
#       como parametro de ruta (categoria, asociacion, magnitud, preferencia,
#       cuenta, tercero, contexto, plantilla, acceso, hecho, devolucion,
#       posicion, transferencia, prevision, afinidad). El owner A llama a CADA
#       ruta con parametros usando los IDs de B y un cuerpo valido generado del
#       DTO de la ruta (cuentas del cuerpo = las de A). Oraculo: ningun 2xx que
#       devuelva datos de B (un 2xx de escritura solo si es identico al de un
#       ID inexistente: idempotente sin oraculo de existencia), y la huella fisica de TODO el schema gapto
#       (md5 por tabla, filas completas) identica antes y despues: ni efectos
#       en B ni efectos colaterales en A.
#     - Permitido: las mismas rutas de lectura con los IDs propios de B, desde
#       el cliente de B, responden 200 (el rol real puede leer lo suyo).
#     - Ninguna funcion SECURITY DEFINER salvo el sumidero de auditoria
#       (fn_registrar_auditoria, gapto_internal, F03) y ningun SET ROLE en el
#       backend distinto del rol runtime de la UdT.
#   El detalle por ruta se escribe en $G9_SALIDA (si esta definida).
# Version: 0.1.0 (F05-07/GATE tirada nocturna, paso 8)
# Version: 0.2.0 (F06-01 B1, lote 12): el owner B tiene tambien una propiedad
#   real (parametro `propiedad_id` de las rutas nuevas de B1) y el
#   aislamiento por cuerpo gana el cotitular de otro owner en el alta de una
#   propiedad.
# Version: 0.3.0 (F06 T1-F06 B3 N1; adaptacion declarada y minima por la regla v2 de T1-F06, decision de Moises del
#   2026-11-12 `5b54258a…`, mandato B3 N1 §5.1): para admitir las rutas de B3 con parametros (lista cerrada), el
#   owner B tiene tambien un gasto REAL de su propiedad (C-MEJ-01) que sustituye a `hecho_id` en las rutas
#   /v1/propiedades/{propiedad_id}/gastos/..., y CONSULTA gana los parametros obligatorios de dos lecturas
#   (propuesta-gasto: fecha; impacto-correccion: clase_nueva). El oraculo, las rutas recorridas (todas, desde la
#   propia app) y las demas sustituciones no cambian.
# Version: 0.4.0 (F06 T3-F06 bloque 2 F06-01H, paso 6; L-06-T3 del mandato v1.1 §5.1, test_212 en la lista inicial):
#   para admitir la ruta nueva POST /v1/hipotecas/{financiacion_id}/cuotas/{numero}/pago, el owner B tiene una
#   financiacion HIPOTECA real (fixture sintetico bajo gapto_owner, sin cuadro: fuera del ambito de 0354) que
#   sustituye a {financiacion_id}, y {numero} = 1. El oraculo y las rutas recorridas no cambian.
# Version: 0.5.0 (F06 T3-F06 bloque 3 F06-02/03, paso 8; L-06-T3 del mandato v1.2 §5, test_212 FUERA de la lista
#   inicial, motivo en el handoff: el gate local del paso 8 dio rojo en este test por las rutas nuevas autorizadas de
#   contratos, servicios y clasificaciones): el owner B tiene tambien un contrato real (con persona, version de clausula
#   y servicio asociado) y una clasificacion de tercero real, que sustituyen a {contrato_id}, {persona_id},
#   {version_id}, {servicio_id} y {clasificacion_id}; CONSULTA gana `tipo` en la lectura de la propuesta de contrato
#   (L-CON-03, parametro obligatorio). El oraculo, las rutas recorridas (todas, desde la propia app) y las demas
#   sustituciones no cambian.
# Version: 0.6.0 (F06 T4 · AJ-05, adenda 03 3dc097a4… F4, adaptacion declarada): AJ-05 reescribe la unidad de
#   trabajo (v0.2.0) y su unico `SET LOCAL ROLE` pasa de la linea 231 a la 299. Solo cambia la linea esperada; la
#   exigencia de un cambio de rol UNICO e IDENTICO y el oraculo de SECURITY DEFINER no cambian.
# Version: 0.7.0 (F06 dictamen 22 · A3, mandato ad71a87e…, AJ-D22-03; solo pruebas): el oraculo de cambio de rol deja
#   de ser POSICIONAL (0912L A3 desplaza la linea 299 -> 310 al anadir `foto` a la UdT) y pasa a ESTRUCTURAL por AST:
#   comentarios y docstrings no cuentan; en backend/app hay UNA sola cadena ejecutable que cambia de rol, el f-string
#   `SET LOCAL ROLE {self._rol_runtime}` de UnidadDeTrabajo._fijar_contexto (LOCAL); ese metodo solo se invoca dentro
#   de `with conexion.transaction()` (ambito transaccional); el rol es `ROL_RUNTIME_POR_DEFECTO == "gapto_runtime"` con
#   la comprobacion positiva del arranque (`_verificar_rol_runtime` en create_app); ninguna otra elevacion (RESET ROLE,
#   SET SESSION AUTHORIZATION, set_config('role'…)) ni SECURITY DEFINER en cadenas ejecutables. El oraculo de la base
#   (unico SECURITY DEFINER del schema: fn_registrar_auditoria) no cambia: mismo ambito, sin prohibicion global.
# ============================================================

from __future__ import annotations

import ast
import datetime as dt
import decimal
import enum
import json
import os
import pathlib
import re
import types
import typing
import uuid

import psycopg
import pytest
from pydantic import BaseModel

import f05_05_helpers as x5
import f05_06_m2_helpers as m2
import f05_06_m3_helpers as m3
import f05_06_m5_helpers as m5
import f06_02_03_helpers as c6
import vs01_api_helpers as h

RAIZ = pathlib.Path(__file__).resolve().parents[2]


def huella() -> dict[str, str]:
    """md5 de las filas completas de cada tabla del schema gapto (superusuario: SOLO lectura)."""
    with psycopg.connect(h.dsn()) as c:
        tablas = [t for (t,) in c.execute("SELECT tablename FROM pg_tables WHERE schemaname = 'gapto' ORDER BY 1")]
        sql = " UNION ALL ".join(
            f"SELECT '{t}', coalesce(md5(string_agg(x::text, '|' ORDER BY x::text)), '') FROM gapto.{t} x" for t in tablas)
        return dict(c.execute(sql).fetchall())


def _valor(anotacion, nombre: str, cuenta_a: uuid.UUID):
    origen, args = typing.get_origin(anotacion), typing.get_args(anotacion)
    if origen is typing.Annotated:
        return _valor(args[0], nombre, cuenta_a)
    if origen in (typing.Union, types.UnionType):
        no_none = [a for a in args if a is not type(None)]
        return _valor(no_none[0], nombre, cuenta_a) if no_none else None
    if origen is typing.Literal:
        return args[0]
    if origen in (list, tuple, set):
        return [_valor(args[0], nombre, cuenta_a)] if args else []
    if origen is dict:
        return {}
    if isinstance(anotacion, type) and issubclass(anotacion, BaseModel):
        return fabricar(anotacion, cuenta_a)
    if isinstance(anotacion, type) and issubclass(anotacion, enum.Enum):
        return list(anotacion)[0].value
    if anotacion is uuid.UUID:
        return str(cuenta_a) if "cuenta" in nombre else str(uuid.uuid4())
    if anotacion is bool:
        return True
    if anotacion is int:
        return 1
    if anotacion in (decimal.Decimal, float):
        return "1.00"
    if anotacion is dt.date:
        return "2026-10-10"
    if anotacion is str:
        return "1.00" if "importe" in nombre else "Motivo G9"
    return None


def fabricar(modelo: type[BaseModel], cuenta_a: uuid.UUID) -> dict:
    """Cuerpo con TODOS los campos del DTO (obligatorios y opcionales) con valores plausibles."""
    return {n: _valor(f.annotation, n, cuenta_a) for n, f in modelo.model_fields.items()}


def _modelo_cuerpo(ruta) -> type[BaseModel] | None:
    for p in ruta.dependant.body_params:
        anot = getattr(p, "type_", None) or getattr(getattr(p, "field_info", None), "annotation", None)
        if isinstance(anot, type) and issubclass(anot, BaseModel):
            return anot
    return None


@pytest.fixture()
def b():
    """Owner B con un recurso real de cada tipo de parametro de ruta."""
    owner, actor, cli, cta, ahorro = m3.entorno()
    tercero = x5.tercero(cli, "ALDI de B")
    tania, carlos = m3.persona(cli, "Tania de B"), m3.persona(cli, "Carlos de B")
    categoria = x5.categoria(owner, "Categoría de B")
    mid, aid = uuid.uuid4(), uuid.uuid4()
    h.como_owner(owner, "INSERT INTO gapto.magnitudes (id, owner_user_id, nombre, unidad_default, precision_decimales) "
                        "VALUES (%s, %s, 'Litros de B', 'l', 2)", (mid, owner))
    h.como_owner(owner, "INSERT INTO gapto.categoria_magnitudes (id, categoria_id, magnitud_id, obligatoria, orden) "
                        "VALUES (%s, %s, %s, false, 0)", (aid, categoria, mid))
    tipos = cli.get("/v1/preferencias", headers=h.AUTH).json()["tipos"]
    pref, plt, acc, afi = uuid.uuid4(), uuid.uuid4(), uuid.uuid4(), uuid.uuid4()
    for ruta, cuerpo in (("/v1/preferencias", {"id": str(pref), "tipo_hecho_id": tipos["GASTO"], "cuenta_default_id": str(cta)}),
                         ("/v1/plantillas", {"id": str(plt), "nombre": "Plantilla de B", "tipo_hecho_id": tipos["GASTO"],
                                             "cuenta_default_id": str(cta)}),
                         ("/v1/acciones-rapidas", {"id": str(acc), "plantilla_registro_id": str(plt), "nombre": "Acceso B"}),
                         ("/v1/afinidades", {"id": str(afi), "tercero_id": str(tercero), "categoria_id": str(categoria)})):
        r = cli.post(ruta, json=cuerpo, headers=h.AUTH)
        assert r.status_code == 200, (ruta, r.text)
    contexto = x5.contexto(cli, "Contexto de B")
    gasto = m2.compra(cli, cta, categoria_id=categoria)
    _, r = m2.devolver(cli, gasto)
    assert r.status_code == 200, r.text
    devolucion = uuid.UUID(r.json()["hecho_id"])
    c, r = m3.cena(cli, cta, tania, carlos)
    assert r.status_code == 200, r.text
    cena = uuid.UUID(c["intencion_id"])
    posicion = m3.entidad_de_posicion(owner, cena)
    transf = x5.transferencia(cli, cta, ahorro)
    prevision = m5.prevision(owner, "Luz de B")
    propiedad = uuid.uuid4()
    r = cli.post("/v1/propiedades", json={"intencion_id": str(propiedad), "nombre": "Piso de B", "tipo_propiedad": "VIVIENDA",
                                          "titularidad": {"modo": "SOLO_MIA", "desde": "2026-01-01"}}, headers=h.AUTH)
    assert r.status_code == 200, r.text
    gasto_propiedad = uuid.uuid4()
    yo = r.json()["propiedad"]["titularidad"]["partes"][0]["actor_id"]
    r = cli.post("/v1/intenciones/gasto-propiedad", json={
        "intencion_id": str(gasto_propiedad), "propiedad_id": str(propiedad), "clase": "MEJORA", "importe": "100.00",
        "fecha_hecho": "2026-05-15", "cuenta_id": str(cta), "deuda": [], "derechos_confirmados": [],
        "atribucion": {"modo": "SEGUN_TITULARIDAD_ACEPTADA", "propuesta_vista": {
            "criterio": "TITULARIDAD_EN_FECHA_HECHO", "fecha_referencia": "2026-05-15",
            "partes": [{"actor_id": yo, "porcentaje": "100.0000"}]}}}, headers=h.AUTH)
    assert r.status_code == 200, r.text
    financiacion = uuid.uuid4()                                 # F06-01H: hipoteca real de B (sin cuadro)
    with psycopg.connect(h.dsn()) as conexion, conexion.transaction():  # subtipo unico: una transaccion
        conexion.execute("SET LOCAL ROLE gapto_owner")
        conexion.execute("SELECT set_config('gapto.owner_user_id', %s, true)", (str(owner),))
        conexion.execute("INSERT INTO gapto.entidades (id, owner_user_id, tipo_entidad, nombre) VALUES "
                         "(%s, %s, 'FINANCIACION', 'Hipoteca de B')", (financiacion, owner))
        conexion.execute("INSERT INTO gapto.financiaciones (entidad_id, tipo_financiacion, moneda) VALUES "
                         "(%s, 'HIPOTECA', 'EUR')", (financiacion,))
    piso = c6.propiedad(cli, nombre="Piso contratos de B")      # F06-02/03: contrato real de B con todo lo que lo cuelga
    servicio = c6.servicio(cli, piso, tipo="LUZ", nombre="Luz de B")
    contrato = c6.crear_firmado(cli, piso, c6.tercero(cli, "Inquilino de B"), habitacion=1, clausula_revision={"tipo": "IPC"},
                                servicios=[{"servicio_id": str(servicio), "modo": "INCLUIDO"}])
    r = c6.post(cli, "/v1/clasificaciones-tercero", {"intencion_id": str(uuid.uuid4()), "nombre": "Clasificación de B"})
    assert r.status_code == 200, r.text
    clasificacion = r.json()["clasificacion"]["id"]
    ids = {"categoria_id": categoria, "asociacion_id": aid, "magnitud_id": mid, "preferencia_id": pref, "cuenta_id": cta,
           "capacidad": "PAGAR_GASTO", "tercero_id": tercero, "contexto_id": contexto, "plantilla_id": plt,
           "accion_id": acc, "origen_id": gasto, "devolucion_id": devolucion, "entidad_id": posicion, "hecho_id": gasto,
           "prevision_id": prevision, "afinidad_id": afi, "propiedad_id": propiedad,
           "gasto_propiedad": gasto_propiedad, "financiacion_id": financiacion, "numero": 1,
           "contrato_id": contrato["id"], "persona_id": contrato["personas"][0]["id"],
           "version_id": contrato["clausula"]["id"], "servicio_id": servicio, "clasificacion_id": clasificacion}
    return {"owner": owner, "cli": cli, "ids": ids, "cena": cena, "transferencia": transf, "tania": tania}


#: Parametros de consulta obligatorios de algunas lecturas (sin ellos la respuesta seria un 422 de validacion).
CONSULTA = {"/v1/terceros/{tercero_id}/afinidades": "?fecha=2026-10-10",
            "/v1/propiedades/{propiedad_id}/propuesta-gasto": "?fecha=2026-10-10",
            "/v1/propiedades/{propiedad_id}/gastos/{hecho_id}/impacto-correccion": "?clase_nueva=REPARACION",
            "/v1/propiedades/{propiedad_id}/contratos/propuesta": "?tipo=HABITACION"}
#: Cuerpos validos explicitos donde el DTO es una union discriminada (el generado no pasaria la validacion).
CUERPOS = {("POST", "/v1/categorias/{categoria_id}/magnitudes"): lambda: {
    "origen": "NUEVA", "obligatoria": False, "magnitud": {"magnitud_id": str(uuid.uuid4()), "nombre": "Kilos G9",
                                                          "unidad_default": "kg", "precision_decimales": 2}}}


def _ruta_con_ids(path: str, ids: dict, cena, transf) -> str:
    def sustituir(m):
        nombre = m.group(1)
        if nombre == "hecho_id" and "/reparto" in path:
            return str(cena)
        if nombre == "hecho_id" and path.startswith("/v1/transferencias/"):
            return str(transf)
        if nombre == "hecho_id" and path.startswith("/v1/propiedades/") and "/gastos/" in path:
            return str(ids["gasto_propiedad"])
        return str(ids[nombre])
    return re.sub(r"\{(\w+)\}", sustituir, path) + CONSULTA.get(path, "")


def _rutas_con_parametros(app):
    for r in app.routes:
        path = getattr(r, "path", "")
        if path.startswith("/v1/") and "{" in path:
            for metodo in sorted(getattr(r, "methods", set()) - {"HEAD"}):
                yield metodo, path, r


def test_g9_ids_de_otro_owner_rechazados_sin_efectos(b):
    owner_a, actor_a = h.crear_tenant()
    cuenta_a = h.crear_cuenta(owner_a, [(actor_a, 100)])
    cli_a = h.cliente(owner_a)
    textos_b = {str(v) for k, v in b["ids"].items() if k != "capacidad"} | {str(b["cena"]), str(b["transferencia"])}
    detalle, fallos = [], []
    rutas = list(_rutas_con_parametros(cli_a.app))
    assert len(rutas) >= 50, len(rutas)
    for metodo, path, ruta in rutas:
        url = _ruta_con_ids(path, b["ids"], b["cena"], b["transferencia"])
        modelo = _modelo_cuerpo(ruta)
        cuerpo = CUERPOS[(metodo, path)]() if (metodo, path) in CUERPOS else fabricar(modelo, cuenta_a) if modelo else None
        antes = huella()
        r = cli_a.request(metodo, url, json=cuerpo, headers=h.AUTH)
        despues = huella()
        cambiadas = sorted(t for t in antes if antes[t] != despues.get(t))
        try:
            datos = r.json()
        except Exception:  # noqa: BLE001
            datos = None
        fuga = sorted(t for t in textos_b if t in json.dumps(datos)) if r.status_code < 300 else []
        indistinguible = None
        if r.status_code < 300 and metodo != "GET":
            # Solo se admite un 2xx de escritura si es IDENTICO al de un ID inexistente (sin oraculo de existencia).
            ajeno = re.sub(r"\{(\w+)\}", lambda m: "PAGAR_GASTO" if m.group(1) == "capacidad" else str(uuid.uuid4()), path) + CONSULTA.get(path, "")
            r2 = cli_a.request(metodo, ajeno, json=cuerpo, headers=h.AUTH)
            indistinguible = r2.status_code == r.status_code and r2.json() == datos
        fila = {"metodo": metodo, "ruta": path, "status": r.status_code, "indistinguible_de_inexistente": indistinguible,
                "codigo": (datos or {}).get("codigo") if isinstance(datos, dict) else None,
                "cuerpo_generado": modelo.__name__ if modelo else None, "tablas_cambiadas": cambiadas, "ids_de_B_en_respuesta": fuga}
        detalle.append(fila)
        if cambiadas or fuga or indistinguible is False:
            fallos.append(fila)
    salida = os.environ.get("G9_SALIDA")
    if salida:
        pathlib.Path(salida).mkdir(parents=True, exist_ok=True)
        pathlib.Path(salida, "g9_aislamiento.json").write_text(json.dumps(detalle, ensure_ascii=False, indent=1), encoding="utf-8")
    assert fallos == [], json.dumps(fallos, ensure_ascii=False, indent=1)


def test_g9_permitido_el_dueno_lee_lo_suyo(b):
    """Contraprueba: las lecturas con parametros, con los IDs de B desde el cliente de B, responden 200 o una
    respuesta de dominio (nunca 401/403/500): el rol real puede leer lo suyo con RLS."""
    detalle = []
    for metodo, path, _ in _rutas_con_parametros(b["cli"].app):
        if metodo != "GET":
            continue
        url = _ruta_con_ids(path, b["ids"], b["cena"], b["transferencia"])
        r = b["cli"].get(url, headers=h.AUTH)
        detalle.append({"ruta": path, "status": r.status_code})
    salida = os.environ.get("G9_SALIDA")
    if salida:
        pathlib.Path(salida, "g9_permitido.json").write_text(json.dumps(detalle, ensure_ascii=False, indent=1), encoding="utf-8")
    assert all(d["status"] == 200 for d in detalle), detalle


def test_g9_sin_security_definer_ni_rol_privilegiado():
    with psycopg.connect(h.dsn()) as c:
        definer = c.execute("SELECT p.proname, pg_get_userbyid(p.proowner) FROM pg_proc p JOIN pg_namespace n ON "
                            "n.oid = p.pronamespace WHERE p.prosecdef AND n.nspname = 'gapto' ORDER BY 1").fetchall()
    assert definer == [("fn_registrar_auditoria", "gapto_internal")], definer
    # D22 AJ-D22-03: oraculo estructural (no posicional) de la elevacion de privilegios en backend/app.
    elevaciones = [(r, q, t) for r, q, t in _cadenas_ejecutables() if _ELEVACION.search(t)]
    assert elevaciones == [("backend/app/core/unidad_trabajo.py", "UnidadDeTrabajo._fijar_contexto",
                            "SET LOCAL ROLE {self._rol_runtime}")], elevaciones
    assert not [x for x in _cadenas_ejecutables() if _DEFINER.search(x[2])], "SECURITY DEFINER en una cadena ejecutable"
    _ambito_transaccional_del_cambio_de_rol()
    _identidad_del_rol_runtime()


# ------------------------------------------------------------------ D22 AJ-D22-03 (estructura, no linea)
_ELEVACION = re.compile(r"(?i)\bSET\s+(?:LOCAL\s+|SESSION\s+)?ROLE\b|\bRESET\s+ROLE\b|\bSESSION\s+AUTHORIZATION\b"
                        r"|set_config\s*\(\s*'role'")
_DEFINER = re.compile(r"(?i)\bSECURITY\s+DEFINER\b")


def _cadenas_ejecutables() -> list[tuple[str, str, str]]:
    """(fichero, funcion calificada, texto) de cada literal de cadena de backend/app que NO es docstring ni comentario.
    Un f-string se reconstruye con sus huecos como `{expr}`; sus trozos no se cuentan aparte."""
    salida = []
    for f in sorted((RAIZ / "backend" / "app").rglob("*.py")):
        arbol = ast.parse(f.read_text(encoding="utf-8"))
        docstrings = {id(n.body[0].value) for n in ast.walk(arbol)
                      if isinstance(n, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)) and n.body
                      and isinstance(n.body[0], ast.Expr) and isinstance(n.body[0].value, ast.Constant)}
        dueno: dict[int, str] = {}

        def recorrer(nodo, pila):
            for hijo in ast.iter_child_nodes(nodo):
                nueva = pila + [hijo.name] if isinstance(hijo, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)) else pila
                dueno[id(hijo)] = ".".join(nueva)
                recorrer(hijo, nueva)
        recorrer(arbol, [])
        trozos = {id(v) for j in ast.walk(arbol) if isinstance(j, ast.JoinedStr) for v in j.values}
        for n in ast.walk(arbol):
            if isinstance(n, ast.JoinedStr):
                texto = "".join(v.value if isinstance(v, ast.Constant) else "{" + ast.unparse(v.value) + "}"
                                for v in n.values)
            elif isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in docstrings | trozos:
                texto = n.value
            else:
                continue
            salida.append((f.relative_to(RAIZ).as_posix(), dueno.get(id(n), ""), texto))
    return salida


def _ambito_transaccional_del_cambio_de_rol() -> None:
    """`_fijar_contexto` (unico punto de cambio de rol) solo se llama dentro de `with conexion.transaction()`."""
    llamadas, dentro = 0, 0
    for f in sorted((RAIZ / "backend" / "app").rglob("*.py")):
        arbol = ast.parse(f.read_text(encoding="utf-8"))
        protegidas = set()
        for w in ast.walk(arbol):
            if isinstance(w, ast.With) and any(ast.unparse(i.context_expr).endswith(".transaction()") for i in w.items):
                protegidas |= {id(x) for x in ast.walk(w)}
        for c in ast.walk(arbol):
            if isinstance(c, ast.Call) and isinstance(c.func, ast.Attribute) and c.func.attr == "_fijar_contexto":
                llamadas += 1
                dentro += id(c) in protegidas
    assert llamadas >= 1 and dentro == llamadas, (llamadas, dentro)


def _identidad_del_rol_runtime() -> None:
    """El rol del cambio LOCAL es el runtime sin privilegios, con comprobacion positiva en el arranque."""
    from app.api import configuracion
    assert configuracion.ROL_RUNTIME_POR_DEFECTO == "gapto_runtime"
    texto = (RAIZ / "backend" / "app" / "api" / "app.py").read_text(encoding="utf-8")
    crear = next(n for n in ast.parse(texto).body if isinstance(n, ast.FunctionDef) and n.name == "create_app")
    assert any(isinstance(c, ast.Call) and isinstance(c.func, ast.Name) and c.func.id == "_verificar_rol_runtime"
               for c in ast.walk(crear)), "create_app no verifica el rol runtime"
    ut = (RAIZ / "backend" / "app" / "core" / "unidad_trabajo.py").read_text(encoding="utf-8")
    asignaciones = [ast.unparse(a) for a in ast.walk(ast.parse(ut)) if isinstance(a, ast.Assign)
                    and any(ast.unparse(t) == "self._rol_runtime" for t in a.targets)]
    assert asignaciones == ["self._rol_runtime = rol_runtime"], asignaciones



def _casos_cuerpo(a: dict, b: dict) -> list[tuple[str, str, dict, dict]]:
    """(descripcion, ruta, cuerpo de CONTROL con recursos de A, cuerpo con UN recurso de B). Mismo cuerpo salvo ese ID."""
    ia, ib = a["ids"], b["ids"]
    tipo = a["tipos"]["GASTO"]
    u = lambda: str(uuid.uuid4())  # noqa: E731

    def par(desc, ruta, f, clave):
        return (desc, ruta, f(ia), f({**ia, clave: ib[clave]}))

    def gasto(x, campo):
        c = h.intencion(x["cuenta_id"], intencion_id=u(), fecha_hecho="2026-10-05", importe="10.00")
        if campo == "categoria_id":
            c["categoria"] = {"estado": "CATEGORIA", "categoria_id": str(x["categoria_id"])}
        if campo in ("tercero_id", "contexto_id"):
            c[campo] = str(x[campo])
        return c

    def ingreso(x, campo):
        c = {"intencion_id": u(), "importe": "100.00", "moneda": "EUR", "fecha_hecho": "2026-10-05",
             "cuenta_id": str(x["cuenta_id"]), "presupuestable": True, "atribucion": "SOLO_MIO",
             "categoria": {"estado": "SIN_CATEGORIA"}, "nota": None}
        if campo == "tercero_id":
            c["tercero_id"] = str(x["tercero_id"])
        return c

    return [
        par("categoría hija bajo un padre", "/v1/categorias",
            lambda x: {"id": u(), "nombre": "Hija G9", "parent_id": str(x["categoria_id"]), "ambito": "GASTO",
                       "presupuestable_default": True, "icon_key": None}, "categoria_id"),
        par("preferencia con cuenta", "/v1/preferencias",
            lambda x: {"id": u(), "tipo_hecho_id": tipo, "cuenta_default_id": str(x["cuenta_id"])}, "cuenta_id"),
        par("preferencia con tercero", "/v1/preferencias",
            lambda x: {"id": u(), "tipo_hecho_id": tipo, "tercero_id": str(x["tercero_id"]),
                       "cuenta_default_id": str(ia["cuenta_id"])}, "tercero_id"),
        par("plantilla con categoría", "/v1/plantillas",
            lambda x: {"id": u(), "nombre": f"Plantilla G9 {u()[:8]}", "tipo_hecho_id": tipo, "categoria_id": str(x["categoria_id"])},
            "categoria_id"),
        par("plantilla con cuenta", "/v1/plantillas",
            lambda x: {"id": u(), "nombre": f"Plantilla G9 {u()[:8]}", "tipo_hecho_id": tipo, "cuenta_default_id": str(x["cuenta_id"])},
            "cuenta_id"),
        par("acceso de una plantilla", "/v1/acciones-rapidas",
            lambda x: {"id": u(), "plantilla_registro_id": str(x["plantilla_id"]), "nombre": "Acceso G9"}, "plantilla_id"),
        par("afinidad con tercero", "/v1/afinidades",
            lambda x: {"id": u(), "tercero_id": str(x["tercero_id"]), "categoria_id": str(ia["categoria_id"])}, "tercero_id"),
        par("afinidad con categoría", "/v1/afinidades",
            lambda x: {"id": u(), "tercero_id": str(ia["tercero_id"]), "categoria_id": str(x["categoria_id"])}, "categoria_id"),
        par("gasto pagado con cuenta", "/v1/intenciones/gasto-pagado", lambda x: gasto(x, "cuenta_id"), "cuenta_id"),
        par("gasto pagado con categoría", "/v1/intenciones/gasto-pagado", lambda x: gasto(x, "categoria_id"), "categoria_id"),
        par("gasto pagado con tercero", "/v1/intenciones/gasto-pagado", lambda x: gasto(x, "tercero_id"), "tercero_id"),
        par("gasto pagado con contexto", "/v1/intenciones/gasto-pagado", lambda x: gasto(x, "contexto_id"), "contexto_id"),
        par("ingreso con cuenta", "/v1/intenciones/ingreso-cobrado", lambda x: ingreso(x, "cuenta_id"), "cuenta_id"),
        par("ingreso con tercero", "/v1/intenciones/ingreso-cobrado", lambda x: ingreso(x, "tercero_id"), "tercero_id"),
        par("transferencia hacia una cuenta", "/v1/intenciones/transferencia",
            lambda x: {"intencion_id": u(), "importe": "5.00", "moneda": "EUR", "fecha_hecho": "2026-10-05",
                       "cuenta_origen_id": str(ia["cuenta_id"]), "cuenta_destino_id": str(x["ahorro_id"]), "nota": None},
            "ahorro_id"),
        par("transferencia desde una cuenta", "/v1/intenciones/transferencia",
            lambda x: {"intencion_id": u(), "importe": "5.00", "moneda": "EUR", "fecha_hecho": "2026-10-05",
                       "cuenta_origen_id": str(x["ahorro_id"]), "cuenta_destino_id": str(ia["cuenta_id"]), "nota": None},
            "ahorro_id"),
        par("propiedad con cotitular", "/v1/propiedades",
            lambda x: {"intencion_id": u(), "nombre": "Piso G9", "tipo_propiedad": "VIVIENDA",
                       "titularidad": {"modo": "COMPARTIDA", "desde": "2026-01-01", "partes": [
                           {"yo": True, "porcentaje": "50"}, {"tercero_id": str(x["persona_id"]), "porcentaje": "50"}]}},
            "persona_id"),
        par("gasto compartido con persona", "/v1/intenciones/gasto-compartido",
            lambda x: m3.cuerpo("20.00", pagado_por=m3.con_cuenta(ia["cuenta_id"]),
                                reparto=m3.repartir("10.00", (x["persona_id"], "10.00", "SI"))), "persona_id"),
        par("gasto compartido pagado con cuenta", "/v1/intenciones/gasto-compartido",
            lambda x: m3.cuerpo("20.00", pagado_por=m3.con_cuenta(x["cuenta_id"]),
                                reparto=m3.repartir("10.00", (ia["persona_id"], "10.00", "SI"))), "cuenta_id"),
    ]


def _recursos(owner, cli, cta, ahorro) -> dict:
    tipos = cli.get("/v1/preferencias", headers=h.AUTH).json()["tipos"]
    plt = uuid.uuid4()
    r = cli.post("/v1/plantillas", json={"id": str(plt), "nombre": "Base", "tipo_hecho_id": tipos["GASTO"],
                                                   "presupuestable_default": True}, headers=h.AUTH)
    assert r.status_code == 200, r.text
    return {"tipos": tipos, "ids": {"cuenta_id": cta, "ahorro_id": ahorro, "categoria_id": x5.categoria(owner, "Cat G9"),
                                    "tercero_id": x5.tercero(cli, "Tercero G9"), "contexto_id": x5.contexto(cli, "Ctx G9"),
                                    "plantilla_id": plt, "persona_id": m3.persona(cli, "Persona G9")}}


def test_g9_ids_de_otro_owner_en_el_cuerpo_rechazados_sin_efectos():
    """Escrituras SIN parametros de ruta con el ID de otro owner en el CUERPO. El mismo cuerpo con los recursos
    propios (control) debe dar 200: el rechazo con el de B se debe solo a ese ID; sin efectos en ninguna tabla."""
    a_owner, _, cli_a, cta_a, aho_a = m3.entorno()
    b_owner, _, cli_b, cta_b, aho_b = m3.entorno()
    a, b = _recursos(a_owner, cli_a, cta_a, aho_a), _recursos(b_owner, cli_b, cta_b, aho_b)
    detalle, fallos = [], []
    for desc, ruta, control, ajeno in _casos_cuerpo(a, b):
        rc = cli_a.post(ruta, json=control, headers=h.AUTH)
        antes = huella()
        rb = cli_a.post(ruta, json=ajeno, headers=h.AUTH)
        despues = huella()
        cambiadas = sorted(t for t in antes if antes[t] != despues.get(t))
        fila = {"caso": desc, "ruta": ruta, "control_status": rc.status_code, "ajeno_status": rb.status_code,
                "ajeno_codigo": (rb.json() or {}).get("codigo") if rb.headers.get("content-type", "").startswith("application/json") else None,
                "tablas_cambiadas": cambiadas}
        detalle.append(fila)
        if rc.status_code != 200 or rb.status_code < 300 or cambiadas:
            fallos.append({**fila, "control_cuerpo": rc.text[:300]})
    salida = os.environ.get("G9_SALIDA")
    if salida:
        pathlib.Path(salida, "g9_cuerpo.json").write_text(json.dumps(detalle, ensure_ascii=False, indent=1), encoding="utf-8")
    assert fallos == [], json.dumps(fallos, ensure_ascii=False, indent=1)
