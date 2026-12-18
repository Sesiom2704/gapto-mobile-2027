# ============================================================
# GAPTO MOBILE 2027
# Fichero: rv3bis_paso_b.py
# Ruta: scripts/migration_v3/rv3bis_paso_b.py
# Descripcion: RV3-bis v1.2 §4 (Paso B, copia local parcial NO certificante). Subcomandos deterministas que procesan
#   datos reales SOLO dentro de la carpeta de datos local (GAPTO_RV3_DATA_DIR, fuera del repo) y devuelven a la
#   consola unicamente la salida del serializador (solo agregados, 17f-2). Reutiliza P1 (comparar), P1b (estado/hash semantico) y rv3_fuente sin modificarlos.
#   B1-B2 «fuente»: estabilidad de las dos descargas por contenido normalizado (RV3_S1_SEMHASH_V1, por libro y por
#   hoja), unicidad de claves, instante de captura y delta frente a B0 (por clase, contenedor y columna).
# Version: 0.2.1 (SB-13 Parte I, AJ-RV3B-40): guarda de entorno rv3bis_guarda_entorno.py como primera instruccion
# Version: 0.2.0 R1: explorar-0371 (P5-RV3BIS 0.37.1, cobertura por dominio, raiz/dependiente)
# Version: 0.1.0 (RV3-bis v1.2, mandato 948e1612…; rama rv3bis-banda, no se integra)
# Version: 0.3.0 -- 1217e T3-R1 (decision 17f-1, CANDIDATO N1; no se integra): sin la guarda de entorno SB-13
#     (rv3bis_guarda_entorno) ni el perimetro gapto-v3copia\privado: la carpeta de datos es
#     GAPTO_RV3_DATA_DIR y el resumen compartible va a GAPTO_RV3BIS_EVIDENCIA_DIR (fuera del repo; main() falla
#     cerrado si falta alguna o no existe). La salida a consola sigue
#     siendo solo la del serializador (regla operativa 17f-2: solo agregados).
# Version: 0.4.0 -- 1217e R4-a (decisiones 17h-8 y 17h-9; CANDIDATO N1, no se integra):
#     - importa rv3bis_serializador.py, ya incorporado (17h-8): el modulo se puede importar;
#     - la carpeta de datos se pasa con --datos o con GAPTO_RV3_DATA_DIR y la de evidencia con --evidencia o
#       GAPTO_RV3BIS_EVIDENCIA_DIR; rv3bis_carpeta_datos.py falla cerrado si la de datos esta en Drive (rc 4) o en
#       el repositorio (rc 5), antes de leer o escribir nada; nada se resuelve al importar;
#     - nuevo subcomando «hoja-bloqueos» (R5-prep conectado): lee <datos>\informes\paso_b\r1_exploracion.json
#       (lo escribe explorar-0371), escribe la hoja local con rv3bis_hoja_bloqueos.py en
#       <datos>\hojas\<16 hex del SHA-256 de la exploracion>\ (nunca sobrescribe: una hoja ya revisada no se
#       pisa) y al compartible solo van recuentos por codigo, el total y los SHA-256.
# Version: 0.5.0 -- 1217k R5 [F06-93] (decision 17k (2), garantia G-EXC-1..6; CANDIDATO N1, no se integra):
#     explorar-0371 admite --decisiones-hoja <HOJA_BLOQUEOS_RV3BIS.csv>: valida la hoja decidida contra la exploracion
#     vigente (INF/r1_exploracion.json, que NO se reescribe) con rv3bis_exclusiones.py, aplica las exclusiones por el
#     mecanismo de filas apartadas de P5-RV3BIS y escribe el resultado en INF/r1_exploracion_con_decisiones.json. El
#     compartible lleva solo agregados por codigo y por decision (exc.*). Si tras aplicar quedan bloqueos (G-EXC-5) la
#     accion termina en FAIL con S4_GEXC5_QUEDAN_BLOQUEOS.
# Version: 0.5.1 -- 1217k R5-p4: nombre_json_exploracion() y campos_exclusiones() extraidos de explorar_0371() para poder
#     comprobarlos con tests y mutantes (G-EXC-1 no se reescribe la exploracion vigente; G-EXC-5/6 en el cierre).
# ============================================================
from __future__ import annotations

import argparse
import datetime as _dt
import hashlib
import importlib.util
import json
import os
import pathlib
import re
import sys
import time
import traceback
from collections import Counter

RAIZ = pathlib.Path(__file__).resolve().parents[2]
MV3 = RAIZ / "scripts" / "migration_v3"
# 0.4.0 (17h-9): las carpetas se fijan en configurar() (argumento o entorno) y se validan antes de usarlas;
# al importar no se resuelve ninguna
V = PRIV = INF = COMP = FUENTE = RUN06 = S20 = None


def _mod(nombre, ruta):
    s = importlib.util.spec_from_file_location(nombre, ruta)
    m = importlib.util.module_from_spec(s)
    sys.modules[nombre] = m
    s.loader.exec_module(m)
    return m


SER = _mod("rv3bis_serializador", MV3 / "rv3bis_serializador.py")
CD = _mod("rv3bis_carpeta_datos", MV3 / "rv3bis_carpeta_datos.py")


def configurar(datos=None, evidencia=None) -> None:
    """0.4.0 (17h-9): carpeta de datos = --datos o GAPTO_RV3_DATA_DIR; evidencia = --evidencia o
    GAPTO_RV3BIS_EVIDENCIA_DIR. Falla cerrado (CD.CarpetaNoValida) si la de datos esta en Drive o en el repo."""
    global V, PRIV, INF, COMP, FUENTE, RUN06, S20
    v = CD.validar_carpeta_datos(datos or os.environ.get("GAPTO_RV3_DATA_DIR"))
    comp = CD.validar_carpeta_evidencia(evidencia or os.environ.get("GAPTO_RV3BIS_EVIDENCIA_DIR"))
    V = PRIV = v
    INF = PRIV / "informes" / "paso_b"
    COMP = comp
    FUENTE = PRIV / "fuente"
    RUN06 = PRIV / "entradas" / "RUN06.xlsx"
    S20 = PRIV / "entradas" / "S20.json"


def datos_validos() -> bool:
    """0.4.0: configurar() ya valido las dos carpetas; aqui solo se comprueba que se llamo."""
    return V is not None and COMP is not None and V.is_dir() and COMP.is_dir()


def utc() -> str:
    return _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def guardar(p: pathlib.Path, d) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(d, ensure_ascii=False, indent=1, default=str), encoding="utf-8")


def sha(p: pathlib.Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def nom(s: str) -> str:
    """nombre de contenedor/columna para un NOMBRE de campo compartible (metadato); si no casa, se omite."""
    s = str(s).lower()
    return s if re.fullmatch(r"[a-z0-9_.]{1,60}", s) else "x_no_identificador"


def descargas() -> list[pathlib.Path]:
    fs = sorted(p for p in FUENTE.iterdir() if p.is_file())
    if len(fs) != 2:
        raise SystemExit(20)
    return fs


def libro(f: pathlib.Path):
    """openpyxl rechaza por extension; se abre desde bytes (una descarga se guardo sin .xlsx)."""
    import io
    import openpyxl
    return openpyxl.load_workbook(io.BytesIO(f.read_bytes()), read_only=True, data_only=True)


def fuente() -> list:
    import openpyxl
    P1 = _mod("rv3_p1_equivalencia", MV3 / "rv3_p1_equivalencia.py")
    P1B = _mod("rv3_p1b_manifest_s1", MV3 / "rv3_p1b_manifest_s1.py")
    S1M = _mod("rv3_s1_suplementario", MV3 / "rv3_s1_suplementario.py")
    fs = descargas()
    campos, det = [], {"descargas": []}
    estados, hashes = [], []
    for i, f in enumerate(fs, 1):
        wb = libro(f)
        try:
            e = P1B.estado_semantico(wb)
            clave_ok = True
        except Exception as ex:  # noqa: BLE001 - clave vacia o duplicada -> SB-9
            e, clave_ok = None, False
            det["descargas"].append({"fichero": f.name, "error_clave": type(ex).__name__})
        estados.append(e)
        h = P1B.hash_semantico(e) if e else None
        hashes.append(h)
        mt = _dt.datetime.fromtimestamp(f.stat().st_mtime, _dt.timezone.utc)
        det["descargas"].append({"fichero": f.name, "sha256": sha(f), "hash_semantico": h,
                                 "mtime_utc": mt.isoformat(),
                                 "mtime_madrid": mt.astimezone(_dt.timezone(_dt.timedelta(hours=1))).isoformat()})
        campos += [(f"b1.descarga{i}.sha256", "hash_fichero", str(f)), (f"b1.descarga{i}.claves_unicas", "booleano", clave_ok),
                   (f"b1.descarga{i}.captura_utc", "utc", mt.strftime("%Y-%m-%dT%H:%M:%SZ"))]
        if h:
            campos.append((f"b1.descarga{i}.hash_semantico", "hash", h))
    estable = all(hashes) and hashes[0] == hashes[1]
    hojas_dist = 0
    if all(estados):
        hojas = sorted(set(estados[0]) | set(estados[1]))
        hojas_dist = sum(1 for h in hojas if h not in estados[0] or h not in estados[1]
                         or P1B.hash_hoja(h, estados[0][h]) != P1B.hash_hoja(h, estados[1][h]))
        campos += [("b1.hojas", "entero", len(hojas)), ("b1.filas", "entero", sum(len(x["filas"]) for x in estados[0].values()))]
    campos += [("b1.estable", "booleano", estable), ("b1.hojas_distintas", "entero", hojas_dist),
               ("b1.igual_a_s1_contractual", "booleano", hashes[0] == S1M.S1_SEMHASH_CONTRACTUAL)]
    if not estable:
        guardar(INF / "b1_fuente.json", det)
        return campos + [("b1.stop", "codigo", "SB-9")]
    # B2: delta frente a B0 (identidad por hoja + clave)
    snap = P1.cargar_snapshot(openpyxl.load_workbook(RUN06, read_only=True, data_only=True))
    inv, celdas, filas, deltas, _ = P1.comparar(libro(fs[0]),
                                               snap[0] if isinstance(snap, tuple) else snap)
    det.update(inventario=inv, celdas=dict(celdas), filas=dict(filas), deltas=deltas)
    guardar(INF / "b2_delta.json", det)
    por_cont = Counter((d["contenedor"], d["tipo"]) for d in deltas)
    por_col = Counter((d["contenedor"], c["columna"] if isinstance(c, dict) else c) for d in deltas
                      if d["tipo"] == "MODIFICADA" for c in d["columnas"]
                      if not isinstance(c, dict) or c.get("categoria") == "DISTINTO")
    campos += [(f"b2.filas.{k.lower()}", "entero", int(v)) for k, v in sorted(filas.items())]
    campos += [("b2.hojas", "entero", inv["hojas"]), ("b2.cabecera_distinta", "entero", len(inv["cabecera_distinta"])),
               ("b2.hojas_con_filas_sin_snapshot", "entero", len(inv["hojas_con_filas_sin_snapshot"])),
               ("b2.claves_duplicadas", "entero", int(filas.get("CLAVE_DUPLICADA", 0)))]
    vistos = set()
    for (c, t), n in sorted(por_cont.items()):
        k = f"b2.contenedor.{nom(c)}.{t.lower()}"
        if k not in vistos:
            vistos.add(k)
            campos.append((k, "entero", n))
    for (c, col), n in sorted(por_col.items()):
        k = f"b2.columna.{nom(c)}.{nom(col)}"
        if k not in vistos:
            vistos.add(k)
            campos.append((k, "entero", n))
    return campos + [("b1.utc", "utc", utc())]


def _fuente_efectiva():
    """B0 para las filas equivalentes (literal B0) + filas no equivalentes desde la descarga, sin las bajas; misma
    construccion que rv3_s1_suplementario.fuente_efectiva (no se modifica)."""
    P5 = _mod("rv3_p5_transformacion", MV3 / "rv3_p5_transformacion.py")
    S1M = _mod("rv3_s1_suplementario", MV3 / "rv3_s1_suplementario.py")
    fu = P5.fu
    xlsx = next(f for f in descargas() if f.suffix.lower() == ".xlsx")
    deltas = json.loads((INF / "b2_delta.json").read_text(encoding="utf-8"))["deltas"]
    deltas = [d for d in deltas if d["tipo"] in ("MODIFICADA", "SOLO_SHEET", "SOLO_SNAPSHOT")]
    b0 = fu.cargar_b0(RUN06)
    s1 = fu.cargar_s1(xlsx)
    comb, clases = S1M.fuente_efectiva(fu, b0, s1, deltas)
    return P5, fu, comb, clases


def explorar() -> list:
    """Ensayo de la P5 vigente (HEAD_BASE) sobre la fuente efectiva nueva: primer fallo cerrado, por codigo,
    contenedor y funcion de P5. Sin valores."""
    P5, fu, comb, clases = _fuente_efectiva()
    dec = P5.cargar_decisiones(S20)
    campos = [(f"b3x.clases.{k.lower()}", "entero", len(v)) for k, v in clases.items()]
    try:
        ds = P5.transformar(comb, fu.p1.sha256_fichero(RUN06), modo_lab=False, decisiones=dec,
                            ausentes_s1=frozenset(clases["SOLO_SNAPSHOT"]))
        guardar(INF / "b3x_explorar.json", {"pendientes": ds.pendientes, "recuentos": ds.recuentos()})
        return campos + [("b3x.resultado", "codigo", "PASS"), ("b3x.pendientes", "entero", len(ds.pendientes))]
    except P5.ErrorP5 as e:
        tb = traceback.extract_tb(e.__traceback__)
        fn = [f.name for f in tb if f.filename.endswith("rv3_p5_transformacion.py")]
        m = re.match(r"^(public\.[a-z_]+)/", str(e).split(": ", 1)[1] if ": " in str(e) else "")
        guardar(INF / "b3x_explorar.json", {"error": str(e), "traza": [f"{f.name}:{f.lineno}" for f in tb]})
        cod = e.codigo if re.fullmatch(r"S\d{1,2}(_[A-Z0-9_]{2,40})?", e.codigo or "") else "ERROR_NO_CATALOGADO"
        campos += [("b3x.resultado", "codigo", "FAIL"), ("b3x.codigo", "codigo", cod),
                   (f"b3x.contenedor.{nom(m.group(1)) if m else 'desconocido'}", "booleano", True)]
        campos += [(f"b3x.funcion.{nom(x)}", "booleano", True) for x in dict.fromkeys(fn[-2:])]
        return campos


def explorar_todo() -> list:
    """Exploracion (no carga): aparta EN MEMORIA cada fila que provoca un fallo cerrado y reintenta, para listar
    todos los bloqueos de una vez (SB-4). Privado: codigo, contenedor, clave, n.º de fila de la hoja y si la fila
    es nueva o modificada respecto de B0. Compartible: recuentos por codigo y contenedor."""
    P5, fu, comb, clases = _fuente_efectiva()
    dec = P5.cargar_decisiones(S20)
    nuevas = {x for x in clases["SOLO_SHEET"]}
    modif = {x for x in clases["MODIFICADA"]}
    bloqueos, apartadas, ds = [], set(), None
    for _ in range(600):
        try:
            import copy  # P5 puede mutar la fuente: cada intento parte de una copia intacta
            ds = P5.transformar(copy.deepcopy(comb), fu.p1.sha256_fichero(RUN06), modo_lab=False, decisiones=dec,
                                ausentes_s1=frozenset(clases["SOLO_SNAPSHOT"]) | frozenset(apartadas))
            break
        except Exception as e:  # noqa: BLE001 - excepcion tecnica: se registra (sin mensaje) y se para
            if not isinstance(e, P5.ErrorP5):
                bloqueos.append({"codigo": "EXCEPCION_" + type(e).__name__, "contenedor": None, "clave": None,
                                 "irresoluble": True, "iteracion": len(bloqueos),
                                 "ultimo_apartado": sorted(apartadas)[-1:] if apartadas else None,
                                 "traza": [f"{f.name}:{f.lineno}" for f in traceback.extract_tb(e.__traceback__)]})
                break
            det = str(e).split(": ", 1)[1] if ": " in str(e) else ""
            if e.codigo == "S8_CONTRATO_AUSENTE":  # ingresos (renta) de contratos apartados: dependientes
                import ast
                cks = {str(x) for x in ast.literal_eval(det)}
                deps = [k for k, r in comb.get("public.ingresos", {}).items()
                        if str((r.datos or {}).get("contrato_alquiler")) in cks]
                if not deps:
                    bloqueos.append({"codigo": e.codigo, "contenedor": None, "clave": None, "irresoluble": True})
                    break
                for k in deps:
                    ref = f"public.ingresos/{k}"
                    bloqueos.append({"codigo": e.codigo, "contenedor": "public.ingresos", "clave": k,
                                     "clase": "DEPENDIENTE_" + ("NUEVA" if ref in nuevas else "MODIFICADA" if ref in modif
                                                                else "EQUIVALENTE_B0")})
                    comb["public.ingresos"].pop(k)
                    apartadas.add(ref)
                continue
            m = re.match(r"^(public\.[a-z_]+)/(\S+)", det)
            if not m or m.group(2) not in comb.get(m.group(1), {}):
                bloqueos.append({"codigo": e.codigo, "contenedor": m.group(1) if m else None, "clave": None,
                                 "irresoluble": True})
                ds = None
                break
            c, k = m.group(1), m.group(2)
            ref = f"{c}/{k}"
            bloqueos.append({"codigo": e.codigo, "contenedor": c, "clave": k,
                             "clase": "NUEVA" if ref in nuevas else "MODIFICADA" if ref in modif else "EQUIVALENTE_B0"})
            comb[c].pop(k)
            apartadas.add(ref)
    # n.º de fila en la hoja (cabecera = fila 1)
    import openpyxl
    xlsx = next(f for f in descargas() if f.suffix.lower() == ".xlsx")
    wb = openpyxl.load_workbook(xlsx, read_only=True, data_only=True)
    for b in bloqueos:
        if b.get("clave") and b["contenedor"] in wb.sheetnames:
            ws = wb[b["contenedor"]]
            cab = None
            for i, fila in enumerate(ws.iter_rows(values_only=True), 1):
                if cab is None:
                    cab = list(fila)
                    kc = "patrimonio_id" if b["contenedor"] == "public.patrimonio_compra" else "id"
                    j = cab.index(kc) if kc in cab else 0
                    continue
                if fu.p1.canon_clave(fila[j]) == b["clave"]:
                    b["fila"] = i
                    break
    guardar(INF / "b3x_bloqueos.json", {"bloqueos": bloqueos, "completa": ds is not None,
                                        "pendientes": ds.pendientes if ds else None})
    cnt = Counter((b["codigo"], b.get("contenedor") or "desconocido", b.get("clase", "irresoluble")) for b in bloqueos)
    campos = [("b3x.bloqueos", "entero", len(bloqueos)), ("b3x.exploracion_completa", "booleano", ds is not None)]
    for (cod, c, cl), n in sorted(cnt.items()):
        cod_ok = cod if re.fullmatch(r"S\d{1,2}(_[A-Z0-9_]{2,40})?", cod or "") else "otro"
        campos.append((f"b3x.{cod_ok.lower()}.{nom(c)}.{cl.lower()}", "entero", n))
    if ds is not None:
        campos.append(("b3x.pendientes", "entero", len(ds.pendientes)))
    return campos


def diag_cuotas() -> list:
    """Diagnostico sin valores: por prestamo (indice, no id) cuotas cuya num_cuota normalizada no es entera, y
    tipo python del literal; si la fila es MODIFICADA."""
    P5, fu, comb, clases = _fuente_efectiva()
    fuente = fu.fuente_b0(comb)
    ctx = fu.contexto_de(fuente)
    modif = set(clases["MODIFICADA"])
    cq = "public.prestamo_cuota"
    out = Counter()
    for k, q in fuente.get(cq, {}).items():
        c = fu.normalizar(cq, "num_cuota", q.get("num_cuota"), q, ctx)
        v = c.valor if c.estado in (fu.CONOCIDO, fu.REAL_141) else None
        try:
            int(v)
            ok = True
        except Exception:  # noqa: BLE001
            ok = False
        if not ok:
            out[(c.estado, type(q.get("num_cuota")).__name__, f"{cq}/{k}" in modif)] += 1
    return [(f"diag.{nom(e)}.{nom(tp)}.{'modificada' if m else 'no_modificada'}", "entero", n)
            for (e, tp, m), n in sorted(out.items())] + [("diag.total_cuotas", "entero", len(fuente.get(cq, {})))]


DECISIONES_HOJA = None  # 0.5.0: ruta de la hoja decidida (--decisiones-hoja); None = comportamiento 0.4.0


def explorar_0371(decisiones_hoja=None) -> list:
    """R1 §3: exploracion completa con P5-RV3BIS 0.37.1 (modo «apartar y seguir»), sin carga. Privado: cada bloqueo
    con clave y n.º de fila; compartible: recuentos por codigo, raiz/dependiente y cobertura por dominio.
    0.5.0 (R5): con `decisiones_hoja` aplica las exclusiones decididas (G-EXC-1..6) y no reescribe r1_exploracion.json."""
    excl = None
    if decisiones_hoja is not None:  # G-EXC-1..3 ANTES de leer la fuente: fallo cerrado, sin explorar nada
        EXC = _mod("rv3bis_exclusiones", MV3 / "rv3bis_exclusiones.py")
        excl = EXC.validar_hoja(pathlib.Path(decisiones_hoja), INF / "r1_exploracion.json")
    import openpyxl
    P1B = _mod("rv3_p1b_manifest_s1", MV3 / "rv3_p1b_manifest_s1.py")
    P5 = _mod("rv3bis_p5_transformacion", MV3 / "rv3bis_p5_transformacion.py")
    S1M = _mod("rv3_s1_suplementario", MV3 / "rv3_s1_suplementario.py")
    fu = P5.fu
    xlsx = next(f for f in descargas() if f.suffix.lower() == ".xlsx")
    semhash = P1B.hash_semantico(P1B.estado_semantico(libro(xlsx)))
    captura = _dt.datetime.fromtimestamp(xlsx.stat().st_mtime, _dt.timezone.utc)
    import zoneinfo
    try:
        d_madrid = captura.astimezone(zoneinfo.ZoneInfo("Europe/Madrid")).date().isoformat()
    except Exception:  # noqa: BLE001 - sin tzdata: CET invernal (+1) en diciembre
        d_madrid = captura.astimezone(_dt.timezone(_dt.timedelta(hours=1))).date().isoformat()
    deltas = json.loads((INF / "b2_delta.json").read_text(encoding="utf-8"))["deltas"]
    deltas = [d for d in deltas if d["tipo"] in ("MODIFICADA", "SOLO_SHEET", "SOLO_SNAPSHOT")]
    b0 = fu.cargar_b0(RUN06)
    s1 = fu.cargar_s1(xlsx)
    comb, clases = S1M.fuente_efectiva(fu, b0, s1, deltas)
    if excl is not None:
        r = EXC.explorar_con_exclusiones(P5, comb, fu.p1.sha256_fichero(RUN06), P5.cargar_decisiones(S20),
                                         frozenset(clases["SOLO_SNAPSHOT"]), excl)
    else:
        r = P5.explorar_apartando(comb, fu.p1.sha256_fichero(RUN06), decisiones=P5.cargar_decisiones(S20),
                                  ausentes=frozenset(clases["SOLO_SNAPSHOT"]))
    nuevas, modif = set(clases["SOLO_SHEET"]), set(clases["MODIFICADA"])
    wb = openpyxl.load_workbook(xlsx, read_only=True, data_only=True)
    filas_de = {}
    for b in r["bloqueos"]:
        c = b.get("contenedor")
        if c and c in wb.sheetnames and c not in filas_de:
            filas_de[c] = {}
            cab, j = None, 0
            for i, fila in enumerate(wb[c].iter_rows(values_only=True), 1):
                if cab is None:
                    cab = list(fila)
                    kc = "patrimonio_id" if c == "public.patrimonio_compra" else "id"
                    j = cab.index(kc) if kc in cab else 0
                    continue
                filas_de[c][fu.p1.canon_clave(fila[j])] = i
        if c and b.get("clave"):
            b["fila"] = filas_de.get(c, {}).get(b["clave"])
            ref = f"{c}/{b['clave']}"
            b["clase_delta"] = "NUEVA" if ref in nuevas else "MODIFICADA" if ref in modif else "EQUIVALENTE_B0"
    ds = r.pop("dataset")
    posteriores = sum(1 for h in (ds.filas["hechos_financieros"].values() if ds else [])
                      if str(h.get("fecha_hecho"))[:10] > P5.CORTE_D)
    destino_json = INF / nombre_json_exploracion(excl is not None)
    guardar(destino_json, {**r, "semhash": semhash, "corte_d": P5.CORTE_D, "captura_utc": captura.isoformat(),
                           "d_madrid": d_madrid, "pendientes": ds.pendientes if ds else None,
                           "recuentos": ds.recuentos() if ds else None,
                           **(EXC.resumen_resultado(r, excl, pathlib.Path(decisiones_hoja)) if excl is not None else {})})
    cnt = Counter((b["codigo"], b["tipo"]) for b in r["bloqueos"])
    cod_ok = lambda c: c if re.fullmatch(r"S\d{1,2}(_[A-Z0-9_]{2,40})?", c or "") else "otro_" + nom(c)
    campos = [("r1.fuente.hash_semantico", "hash", semhash), ("r1.fuente.coincide_81c8d39e", "booleano",
              semhash == "81c8d39ed7e8c52fd17fb51f910ef4fad905c9b9fa5a62316633fe82051f6f07"),
              ("r1.corte.d_igual_dia_captura_madrid", "booleano", d_madrid == P5.CORTE_D),
              ("r1.p5.version", "version", P5.VERSION),
              ("r1.p5.sha256", "hash_fichero", str(MV3 / "rv3bis_p5_transformacion.py")),
              ("r1.exploracion.final", "codigo", "PASS" if r["final"] == "COMPLETA" else "FAIL"),
              ("r1.bloqueos.total", "entero", len(r["bloqueos"])),
              ("r1.bloqueos.raiz", "entero", sum(1 for b in r["bloqueos"] if b["tipo"] == "RAIZ")),
              ("r1.bloqueos.dependiente", "entero", sum(1 for b in r["bloqueos"] if b["tipo"] == "DEPENDIENTE")),
              ("r1.bloqueos.irresoluble", "entero", sum(1 for b in r["bloqueos"] if b["tipo"] == "IRRESOLUBLE")),
              ("r1.s9_movimiento_dentro_del_ledger", "entero", sum(1 for b in r["bloqueos"] if b["codigo"] == "S9_MOVIMIENTO_DENTRO_DEL_LEDGER")),
              ("r1.s9_cuota_dentro_del_seguimiento", "entero", sum(1 for b in r["bloqueos"] if b["codigo"] == "S9_CUOTA_DENTRO_DEL_SEGUIMIENTO")),
              ("r1.hechos_realizados_posteriores_a_d", "entero", posteriores)]
    for (c, tp), n in sorted(cnt.items()):
        campos.append((f"r1.codigo.{cod_ok(c).lower()}.{tp.lower()}", "entero", n))
    for n, v in r["cobertura"].items():
        campos.append((f"r1.cobertura.{nom(n)}", "codigo", "PASS" if v["estado"] == "COMPLETO" else "FAIL"))
    for b in r["bloqueos"]:
        if b.get("nivel") == "COLUMNA":
            campos.append((f"r1.columna.{nom(b['contenedor'])}.{nom(b['columna'])}", "entero", b["valores"]))
    if ds is not None:
        campos.append(("r1.pendientes", "entero", len(ds.pendientes)))
    if excl is not None:
        campos += campos_exclusiones(EXC, excl, r, pathlib.Path(decisiones_hoja), INF / "r1_exploracion.json")
    return campos


def nombre_json_exploracion(con_decisiones: bool) -> str:
    """0.5.0: con decisiones el resultado va a su propio fichero; r1_exploracion.json (la exploracion VIGENTE contra la
    que se valida la hoja, G-EXC-1) no se reescribe nunca."""
    return "r1_exploracion_con_decisiones.json" if con_decisiones else "r1_exploracion.json"


def campos_exclusiones(EXC, excl, r, ruta_hoja, ruta_exploracion) -> list:
    """G-EXC-6: solo agregados por el serializador; G-EXC-5: si quedan bloqueos lanza ErrorExclusion (codigo S4_GEXC5_*)
    y main emite FAIL con ese codigo."""
    campos = EXC.campos_compartibles(excl, r, ruta_hoja, ruta_exploracion)
    EXC.exigir_gexc5(r)
    return campos


def diag_posteriores() -> list:
    """Diagnostico SIN carga de los hechos con fecha_hecho > D: recuentos por contenedor origen, tipo de hecho y
    tramo de dias tras D. La guarda se desactiva solo en esta ejecucion en memoria."""
    P1B = _mod("rv3_p1b_manifest_s1", MV3 / "rv3_p1b_manifest_s1.py")  # noqa: F841
    P5 = _mod("rv3bis_p5_transformacion", MV3 / "rv3bis_p5_transformacion.py")
    S1M = _mod("rv3_s1_suplementario", MV3 / "rv3_s1_suplementario.py")
    fu = P5.fu
    xlsx = next(f for f in descargas() if f.suffix.lower() == ".xlsx")
    deltas = [d for d in json.loads((INF / "b2_delta.json").read_text(encoding="utf-8"))["deltas"]
              if d["tipo"] in ("MODIFICADA", "SOLO_SHEET", "SOLO_SNAPSHOT")]
    comb, clases = S1M.fuente_efectiva(fu, fu.cargar_b0(RUN06), fu.cargar_s1(xlsx), deltas)
    P5.GUARDA_HECHO_POSTERIOR_0371 = False
    r = P5.explorar_apartando(comb, fu.p1.sha256_fichero(RUN06), decisiones=P5.cargar_decisiones(S20),
                              ausentes=frozenset(clases["SOLO_SNAPSHOT"]))
    P5.GUARDA_HECHO_POSTERIOR_0371 = True
    ds = r["dataset"]
    if ds is None:
        return [("diag.exploracion_completa", "booleano", False)]
    ro = ds.filas["registros_origen_importacion"]
    origen_de, claves_de = {}, {}
    for m in ds.filas["mapeos_importacion"].values():
        if m["tabla_destino"] == "hechos_financieros":
            o = ro.get(m["registro_origen_id"])
            origen_de.setdefault(m["registro_destino_id"], set()).add(o["contenedor_origen"] if o else "?")
            if o:
                claves_de.setdefault(m["registro_destino_id"], set()).add(f'{o["contenedor_origen"]}/{o["clave_origen"]}')
    d0 = _dt.date.fromisoformat(P5.CORTE_D)
    cnt, det = Counter(), []
    tipos = {t["id"]: t.get("codigo") for t in ds.filas.get("tipos_hecho", {}).values()}
    for hid, h in ds.filas["hechos_financieros"].items():
        f = str(h.get("fecha_hecho"))[:10]
        if f > P5.CORTE_D:
            dias = (_dt.date.fromisoformat(f) - d0).days
            tramo = "d1_7" if dias <= 7 else "d8_31" if dias <= 31 else "d32_mas"
            conts = sorted(origen_de.get(hid, {"sin_mapeo"}))
            tp = tipos.get(h.get("tipo_hecho_id")) or "desconocido"
            for c in conts:
                cnt[(c, str(tp), tramo)] += 1
            det.append({"hecho": hid, "fecha": f, "origenes": conts, "tipo": tp, "claves": sorted(claves_de.get(hid, ()))})
    guardar(INF / "r1_diag_posteriores.json", {"hechos": det, "bloqueos": r["bloqueos"]})
    campos = [("diag.exploracion_completa", "booleano", True), ("diag.hechos_posteriores", "entero", len(det)),
              ("diag.hechos_total", "entero", len(ds.filas["hechos_financieros"]))]
    for (c, tp, tr), n in sorted(cnt.items()):
        campos.append((f"diag.{nom(c)}.{nom(tp)}.{tr}", "entero", n))
    return campos


# ------------------------------------------------------------------ R5-prep: hoja local de bloqueos
CAMPO_CODIGO = re.compile(r"[a-z0-9_]{1,60}")


def hoja_bloqueos() -> list:
    """0.4.0: hoja local de bloqueos a partir de la exploracion de explorar-0371 (rv3bis_hoja_bloqueos.py).
    Privado: la hoja (una fila por bloqueo, con claves) en la carpeta de datos. Compartible: recuentos por codigo,
    total y SHA-256 de la exploracion y de la hoja. Nunca sobrescribe una hoja existente."""
    HB = _mod("rv3bis_hoja_bloqueos", MV3 / "rv3bis_hoja_bloqueos.py")
    entrada = INF / "r1_exploracion.json"
    if not entrada.is_file():
        raise SystemExit(30)
    try:
        resultado = json.loads(entrada.read_text(encoding="utf-8"))
    except ValueError:
        raise SystemExit(34) from None
    carpeta = PRIV / "hojas" / sha(entrada)[:16]
    carpeta.mkdir(parents=True, exist_ok=True)
    try:
        rec = HB.generar_hoja(resultado, carpeta)
    except HB.ErrorHoja as e:  # 2 salida no valida, 3 ya existe, 4 entrada no valida -> 32, 33, 34
        raise SystemExit(30 + e.rc) from None
    campos = [("hoja.version", "version", HB.VERSION), ("hoja.exploracion.sha256", "hash_fichero", str(entrada)),
              ("hoja.sha256", "hash_fichero", str(carpeta / HB.NOMBRE_HOJA)),
              ("hoja.total", "entero", sum(rec.values()))]
    for cod, n in rec.items():  # el codigo ya es publico (forma S*/EXCEPCION_* u OTRO_CODIGO_NO_DECLARADO)
        c = cod.lower()
        campos.append((f"hoja.cod.{c if CAMPO_CODIGO.fullmatch(c) else 'otro_codigo_no_declarado'}", "entero", n))
    return campos


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("accion", choices=["fuente", "explorar", "explorar-todo", "diag-cuotas", "explorar-0371", "diag-posteriores",
                                       "hoja-bloqueos"])
    ap.add_argument("--compartible", required=True)
    ap.add_argument("--decisiones-hoja", help="0.5.0 (R5): hoja decidida; solo con explorar-0371 (G-EXC-1..6)")
    ap.add_argument("--datos", help="carpeta local de datos (si falta, GAPTO_RV3_DATA_DIR)")
    ap.add_argument("--evidencia", help="carpeta del compartible (si falta, GAPTO_RV3BIS_EVIDENCIA_DIR)")
    a = ap.parse_args(argv)
    try:  # 0.4.0 (17h-9): antes de leer o escribir nada; el error solo lleva el codigo, nunca la ruta
        configurar(a.datos, a.evidencia)
    except CD.CarpetaNoValida as e:
        print(f"carpeta no valida: {e.codigo}", file=sys.stderr)
        return e.rc
    if not datos_validos():  # 0.3.0 (17f-1): sin carpeta de datos declarada no se lee ni se escribe nada
        print("carpeta no valida: CARPETA_NO_DECLARADA", file=sys.stderr)
        return 3
    if pathlib.Path(a.compartible).name != a.compartible:
        print("compartible no valido: debe ser un nombre de fichero", file=sys.stderr)
        return 3
    destino = COMP / a.compartible
    if a.decisiones_hoja and a.accion != "explorar-0371":
        print("--decisiones-hoja solo se admite con explorar-0371", file=sys.stderr)
        return 3
    try:
        campos = {"fuente": fuente, "explorar": explorar, "explorar-todo": explorar_todo, "diag-cuotas": diag_cuotas,
                  "explorar-0371": lambda: explorar_0371(a.decisiones_hoja), "diag-posteriores": diag_posteriores,
                  "hoja-bloqueos": hoja_bloqueos}[a.accion]()
        SER.emitir(campos + [("accion.resultado", "codigo", "PASS")], destino, RAIZ)
        return 0
    except BaseException as e:  # noqa: BLE001 - el detalle solo a privado
        (INF / "errores").mkdir(parents=True, exist_ok=True)
        (INF / "errores" / f"{a.accion}_{int(time.time())}.txt").write_text(traceback.format_exc(), encoding="utf-8")
        sx = e.code if isinstance(e, SystemExit) and isinstance(e.code, int) else 1
        SER.emitir([("accion.resultado", "codigo", "FAIL"), ("accion.error", "codigo", SER.codigo_de_error(e, set())),
                    ("accion.salida", "entero", sx if sx >= 0 else 1)], destino, RAIZ)
        return 2


if __name__ == "__main__":
    sys.exit(main())
