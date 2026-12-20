# ============================================================
# GAPTO MOBILE 2027
# Fichero: rv3bis_exclusiones.py
# Ruta: scripts/migration_v3/rv3bis_exclusiones.py
# Descripcion: RV3-BIS 1217k · R5 [F06-93] (decision 17k (2), T-17K-03). Convierte la hoja local de bloqueos ya
#   decidida por Moisés (HOJA_BLOQUEOS_RV3BIS.csv) en un conjunto de EXCLUSIONES que P5-RV3BIS aplica por el mecanismo
#   existente de filas apartadas (explorar_apartando(..., exclusiones=...)). Garantia nueva, con fallo cerrado y sin
#   cargar nada cuando falla:
#     G-EXC-1 la hoja solo se acepta si su exploracion es la vigente (carpeta de la hoja = 16 primeros hex del SHA-256
#             de la exploracion, y el SHA-256 vigente si se declara) y cubre TODOS los bloqueos de esa exploracion,
#             ni uno mas ni uno menos (se regenera la hoja desde la exploracion y se compara columna a columna).
#     G-EXC-2 solo EXCLUIR_CON_MOTIVO y POSTERIOR_AL_CORTE, ambos con motivo no vacio; cualquier otro valor o celda
#             vacia -> fallo cerrado.
#     G-EXC-3 POSTERIOR_AL_CORTE solo para S9_HECHO_REALIZADO_POSTERIOR_AL_CORTE; EXCLUIR_CON_MOTIVO nunca para ese
#             codigo.
#     G-EXC-4 las exclusiones se aplican por ausentes_s1/apartadas (sin desactivar triggers, constraints ni RLS) y
#             cada grupo (codigo, decision) deja una linea de ledger, regla «17K-EXCLUSION», con codigo y recuento;
#             las claves solo existen en la carpeta local.
#     G-EXC-5 tras aplicar, la exploracion debe dar COMPLETA y 0 bloqueos; si no, fallo cerrado y la carga se rehusa
#             (exigir_resultado_limpio).
#     G-EXC-6 lo compartible lleva solo agregados (por codigo y por decision) y solo por el serializador.
#   El hecho posterior al corte (SB-9) no se carga ni se excluye «por defecto»: se resuelve a las filas de origen de los
#   hechos con fecha_hecho > D (via mapeos_importacion) y se registran como POSTERIOR_AL_CORTE.
#   Sin acceso a datos: solo lee los ficheros que se le indican, en modo lectura.
# Version: 0.1.0 -- 1217k R5-p1 (CANDIDATO N1, sirve a F06-93; no se integra).
# Version: 0.2.0 -- 1217l R6-F1 [F06-93] (T-R5-01, aprobada 17l): dataset_efectivo() construye el dataset de la carga
#     EFECTIVA (fuente S1 + exclusiones de la hoja) y fuente_efectiva_sin_apartadas() la fuente que P8 reconcilia; ambos
#     exigen G-EXC-5 y que el recuento de exclusiones coincida con el del resultado de la exploracion con decisiones.
# ============================================================
from __future__ import annotations

import csv
import hashlib
import importlib.util
import json
import re
import sys
from pathlib import Path

VERSION = "0.2.0"
_AQUI = Path(__file__).resolve().parent
REGLA_LEDGER = "17K-EXCLUSION"
EXCLUIR = "EXCLUIR_CON_MOTIVO"
POSTERIOR = "POSTERIOR_AL_CORTE"
DECISIONES_ADMITIDAS = (EXCLUIR, POSTERIOR)
CODIGO_POSTERIOR = "S9_HECHO_REALIZADO_POSTERIOR_AL_CORTE"
NOMBRE_RESULTADO = "r1_exploracion_con_decisiones.json"


class ErrorExclusion(Exception):
    """Fallo cerrado. `codigo` tiene forma de codigo S* publico; el mensaje nunca lleva valores de fila."""

    def __init__(self, codigo: str, mensaje: str = ""):
        super().__init__(f"{codigo}: {mensaje}" if mensaje else codigo)
        self.codigo = codigo


def _cargar_hoja_bloqueos():
    nombre = "rv3bis_hoja_bloqueos"
    if nombre in sys.modules:
        return sys.modules[nombre]
    s = importlib.util.spec_from_file_location(nombre, _AQUI / "rv3bis_hoja_bloqueos.py")
    m = importlib.util.module_from_spec(s)
    sys.modules[nombre] = m
    s.loader.exec_module(m)
    return m


HB = _cargar_hoja_bloqueos()


class Exclusiones:
    """Resultado de validar la hoja. `filas`/`columnas` son privadas (claves); el resto son agregados."""

    def __init__(self, filas=frozenset(), columnas=frozenset(), posteriores=0, por_codigo_decision=None,
                 total=0, sha_hoja="", sha_exploracion=""):
        self.filas = frozenset(filas)              # «contenedor/clave» a apartar
        self.columnas = frozenset(columnas)        # (contenedor, columna) a dejar pendientes
        self.posteriores = posteriores             # filas de la hoja decididas POSTERIOR_AL_CORTE
        self.por_codigo_decision = dict(por_codigo_decision or {})   # {(codigo publico, decision): n}
        self.total = total
        self.sha_hoja = sha_hoja
        self.sha_exploracion = sha_exploracion

    def ledger(self) -> list:
        """G-EXC-4: una linea por (codigo, decision) con su recuento; sin claves."""
        return [{"regla": REGLA_LEDGER, "codigo": c, "decision": d, "filas": n}
                for (c, d), n in sorted(self.por_codigo_decision.items())]

    def por_decision(self) -> dict:
        out = {}
        for (_, d), n in self.por_codigo_decision.items():
            out[d] = out.get(d, 0) + n
        return dict(sorted(out.items()))


def sha256_fichero(p: Path) -> str:
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def leer_hoja(ruta: Path) -> list:
    """Lee la hoja en modo solo lectura (CSV con BOM, separador «;»)."""
    try:
        with open(ruta, "r", encoding="utf-8-sig", newline="") as fh:
            filas = list(csv.DictReader(fh, delimiter=";"))
    except (OSError, UnicodeError, csv.Error):
        raise ErrorExclusion("S4_GEXC1_HOJA_ILEGIBLE") from None
    if filas and tuple(filas[0].keys()) != HB.COLUMNAS:
        raise ErrorExclusion("S4_GEXC1_HOJA_COLUMNAS")
    if any(None in f or any(v is None for v in f.values()) for f in filas):
        raise ErrorExclusion("S4_GEXC1_HOJA_FILA_MALFORMADA")
    return filas


def _esperadas(bloqueos: list) -> list:
    """Filas que regeneraria rv3bis_hoja_bloqueos desde la exploracion (columnas de identidad, como texto)."""
    out = []
    for f in HB.filas_hoja(bloqueos):
        out.append({k: HB._celda(f[k]) for k in HB.COLUMNAS if k not in HB.COLUMNAS_DECISION})
    return out


def validar_hoja(ruta_hoja: Path, ruta_exploracion: Path, sha_vigente: str | None = None) -> Exclusiones:
    """G-EXC-1..3. Devuelve las exclusiones o lanza ErrorExclusion; no carga ni escribe nada."""
    ruta_hoja, ruta_exploracion = Path(ruta_hoja), Path(ruta_exploracion)
    try:
        sha_exp = sha256_fichero(ruta_exploracion)
        exploracion = json.loads(ruta_exploracion.read_text(encoding="utf-8"))
        bloqueos = HB._bloqueos_de(exploracion)
    except (OSError, ValueError, HB.ErrorHoja):
        raise ErrorExclusion("S4_GEXC1_EXPLORACION_ILEGIBLE") from None
    # G-EXC-1: exploracion vigente
    if sha_vigente is not None and sha_exp != sha_vigente:
        raise ErrorExclusion("S4_GEXC1_EXPLORACION_NO_VIGENTE")
    if ruta_hoja.parent.name != sha_exp[:16]:
        raise ErrorExclusion("S4_GEXC1_HOJA_OTRA_EXPLORACION")
    hoja = leer_hoja(ruta_hoja)
    esperadas = _esperadas(bloqueos)
    if len(hoja) != len(esperadas):
        raise ErrorExclusion("S4_GEXC1_COBERTURA", f"{len(hoja)} filas frente a {len(esperadas)} bloqueos")
    for i, (h, e) in enumerate(zip(hoja, esperadas), 1):
        if any(h[k] != e[k] for k in e):
            raise ErrorExclusion("S4_GEXC1_COBERTURA", f"la fila {i} no corresponde al bloqueo {i}")
    # G-EXC-2 y G-EXC-3
    filas, columnas, posteriores = set(), set(), 0
    cuenta: dict = {}
    for h, b in zip(hoja, bloqueos):
        dec, motivo = h["decision_moises"], h["motivo_moises"]
        if dec not in DECISIONES_ADMITIDAS:
            raise ErrorExclusion("S4_GEXC2_DECISION_NO_ADMITIDA")
        if not motivo.strip():
            raise ErrorExclusion("S4_GEXC2_SIN_MOTIVO")
        cod = b.get("codigo")
        es_posterior = cod == CODIGO_POSTERIOR
        if dec == POSTERIOR and not es_posterior:
            raise ErrorExclusion("S4_GEXC3_POSTERIOR_FUERA_DE_S9")
        if dec == EXCLUIR and es_posterior:
            raise ErrorExclusion("S4_GEXC3_S9_NO_SE_EXCLUYE")
        if dec == POSTERIOR:
            posteriores += 1
        elif b.get("nivel") == "COLUMNA":
            if not b.get("contenedor") or not b.get("columna"):
                raise ErrorExclusion("S4_GEXC4_SIN_CLAVE")
            columnas.add((b["contenedor"], b["columna"]))
        else:
            if not b.get("contenedor") or b.get("clave") is None:
                raise ErrorExclusion("S4_GEXC4_SIN_CLAVE")
            filas.add(f"{b['contenedor']}/{b['clave']}")
        k = (HB.codigo_publico(cod), dec)
        cuenta[k] = cuenta.get(k, 0) + 1
    return Exclusiones(frozenset(filas), frozenset(columnas), posteriores, cuenta, len(hoja),
                       sha256_fichero(ruta_hoja), sha_exp)


def origenes_posteriores(ds, corte_d: str) -> tuple:
    """Filas de origen («contenedor/clave») de los hechos con fecha_hecho > D, resueltas por mapeos_importacion
    (misma resolucion que diag_posteriores). Devuelve (origenes, n hechos). Un hecho sin origen falla cerrado."""
    ro = ds.filas["registros_origen_importacion"]
    origen_de = {}
    for m in ds.filas["mapeos_importacion"].values():
        if m["tabla_destino"] == "hechos_financieros" and m["registro_origen_id"] in ro:
            o = ro[m["registro_origen_id"]]
            origen_de.setdefault(m["registro_destino_id"], set()).add(f'{o["contenedor_origen"]}/{o["clave_origen"]}')
    hechos = [hid for hid, h in ds.filas["hechos_financieros"].items() if str(h.get("fecha_hecho"))[:10] > corte_d]
    out = set()
    for hid in hechos:
        if hid not in origen_de:
            raise ErrorExclusion("S4_GEXC3_HECHO_SIN_ORIGEN")
        out |= origen_de[hid]
    return frozenset(out), len(hechos)


def explorar_con_exclusiones(p5, comb: dict, sha_run06: str, decisiones, ausentes: frozenset, excl: Exclusiones) -> dict:
    """G-EXC-4/5. Aplica las exclusiones con p5.explorar_apartando(). Si hay filas POSTERIOR_AL_CORTE, primero se
    localizan (con la guarda de hecho posterior desactivada SOLO en esa pasada en memoria, sin carga) las filas de
    origen de los hechos posteriores y se anaden a la exclusion; la guarda queda siempre activa en la pasada final.
    Devuelve el resultado de explorar_apartando() con claves extra: «exclusiones» (agregados) y «gexc5»."""
    filas = set(excl.filas)
    posteriores = {"hechos": 0, "origenes": 0}
    if excl.posteriores:
        guarda = p5.GUARDA_HECHO_POSTERIOR_0371
        p5.GUARDA_HECHO_POSTERIOR_0371 = False
        try:
            r0 = p5.explorar_apartando(comb, sha_run06, decisiones=decisiones, ausentes=ausentes,
                                       exclusiones=frozenset(filas), columnas_excluidas=excl.columnas)
        finally:
            p5.GUARDA_HECHO_POSTERIOR_0371 = guarda
        if r0.get("dataset") is None:
            raise ErrorExclusion("S4_GEXC3_POSTERIOR_NO_RESOLUBLE")
        origenes, n_hechos = origenes_posteriores(r0["dataset"], p5.CORTE_D)
        if not origenes:
            raise ErrorExclusion("S4_GEXC3_POSTERIOR_SIN_HECHOS")
        posteriores = {"hechos": n_hechos, "origenes": len(origenes)}
        filas |= origenes
    ledger = [dict(e) for e in excl.ledger()]
    for e in ledger:
        if e["decision"] == POSTERIOR:
            e["hechos"], e["origenes"] = posteriores["hechos"], posteriores["origenes"]
    r = p5.explorar_apartando(comb, sha_run06, decisiones=decisiones, ausentes=ausentes,
                              exclusiones=frozenset(filas), columnas_excluidas=excl.columnas,
                              ledger_extra=tuple(ledger))
    r["exclusiones"] = {"filas": len(filas), "columnas": len(excl.columnas), "posteriores": posteriores}
    r["gexc5"] = r["final"] == "COMPLETA" and not r["bloqueos"]
    return r


def exigir_misma_fuente(resultado: dict, semhash_descarga: str) -> None:
    """T-R5-01: la descarga S1 que se va a cargar debe ser la que exploro la exploracion con decisiones (mismo hash
    semantico); si no, la hoja y su resultado no valen para esta fuente."""
    if not semhash_descarga or resultado.get("semhash") != semhash_descarga:
        raise ErrorExclusion("S4_GEXC5_FUENTE_DISTINTA")


def fuente_sin_apartadas(comb: dict, apartadas) -> dict:
    """Fuente de P8 de la carga efectiva: la fuente efectiva sin las filas apartadas (excluidas y dependientes)."""
    ap = set(apartadas)
    return {c: {k: reg.datos for k, reg in regs.items() if f"{c}/{k}" not in ap} for c, regs in comb.items()}


def dataset_efectivo(p5, comb: dict, clases: dict, sha_run06: str, decisiones, excl: Exclusiones, resultado: dict) -> tuple:
    """T-R5-01 (17l): dataset de la carga EFECTIVA = fuente S1 (`comb`, con las filas apartadas de la hoja) transformada
    con las exclusiones. Es el MISMO calculo que la exploracion con decisiones; si no queda limpio (G-EXC-5), si no
    produce dataset o si su recuento de exclusiones difiere del que guardo la exploracion (resultado) -> fallo
    cerrado. Devuelve (dataset, fuente de P8, resultado de la exploracion)."""
    r = explorar_con_exclusiones(p5, comb, sha_run06, decisiones, frozenset(clases["SOLO_SNAPSHOT"]), excl)
    exigir_gexc5(r)
    if r.get("dataset") is None:
        raise ErrorExclusion("S4_GEXC5_SIN_DATASET")
    if resultado.get("exclusiones") != r["exclusiones"]:
        raise ErrorExclusion("S4_GEXC5_RESULTADO_DISTINTO")
    return r["dataset"], fuente_sin_apartadas(comb, r["apartadas"]), r


def exigir_gexc5(r: dict) -> None:
    """G-EXC-5: tras aplicar, 0 bloqueos y exploracion COMPLETA."""
    if not r.get("gexc5"):
        raise ErrorExclusion("S4_GEXC5_QUEDAN_BLOQUEOS", f"{len(r.get('bloqueos') or [])} bloqueos, final {r.get('final')}")


def resumen_resultado(r: dict, excl: Exclusiones, ruta_hoja: Path) -> dict:
    """Contenido PRIVADO del fichero de resultado: lo que `cargar` exige para no rehusar. Sin claves de fila."""
    return {"version": VERSION, "hoja_sha256": excl.sha_hoja, "exploracion_sha256": excl.sha_exploracion,
            "final": r["final"], "bloqueos": len(r["bloqueos"]), "gexc5": bool(r["gexc5"]),
            "exclusiones": r["exclusiones"], "total_hoja": excl.total}


def exigir_resultado_limpio(ruta_resultado: Path, ruta_hoja: Path, ruta_exploracion: Path,
                            sha_vigente: str | None = None) -> Exclusiones:
    """`cargar` rehusa si: la hoja ya no valida (G-EXC-1..3), el resultado no existe o no corresponde a esta hoja y
    exploracion, o queda algun bloqueo / la exploracion no fue COMPLETA (G-EXC-5)."""
    excl = validar_hoja(ruta_hoja, ruta_exploracion, sha_vigente)
    try:
        res = json.loads(Path(ruta_resultado).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        raise ErrorExclusion("S4_GEXC5_SIN_RESULTADO") from None
    if res.get("hoja_sha256") != excl.sha_hoja or res.get("exploracion_sha256") != excl.sha_exploracion:
        raise ErrorExclusion("S4_GEXC5_RESULTADO_OTRA_HOJA")
    if res.get("final") != "COMPLETA" or res.get("bloqueos") != 0 or res.get("gexc5") is not True:
        raise ErrorExclusion("S4_GEXC5_QUEDAN_BLOQUEOS")
    return excl


_CAMPO = re.compile(r"[a-z0-9_]{1,60}")


def campos_compartibles(excl: Exclusiones, r: dict, ruta_hoja: Path, ruta_exploracion: Path) -> list:
    """G-EXC-6: solo agregados (por codigo y por decision) en tuplas del serializador. Nunca claves ni valores."""
    campos = [("exc.version", "version", VERSION),
              ("exc.hoja.sha256", "hash_fichero", str(ruta_hoja)),
              ("exc.exploracion.sha256", "hash_fichero", str(ruta_exploracion)),
              ("exc.total", "entero", excl.total),
              ("exc.aplicadas.filas", "entero", r["exclusiones"]["filas"]),
              ("exc.aplicadas.columnas", "entero", r["exclusiones"]["columnas"]),
              ("exc.posteriores.hechos", "entero", r["exclusiones"]["posteriores"]["hechos"]),
              ("exc.posteriores.origenes", "entero", r["exclusiones"]["posteriores"]["origenes"]),
              ("exc.gexc5.cumplida", "booleano", bool(r["gexc5"]))]
    for d, n in excl.por_decision().items():
        campos.append((f"exc.decision.{d.lower()}", "entero", n))
    for (c, d), n in sorted(excl.por_codigo_decision.items()):
        nombre = f"exc.cod.{c.lower()}.{d.lower()}"
        campos.append((nombre if all(_CAMPO.fullmatch(x) for x in (c.lower(), d.lower())) else
                       f"exc.cod.otro_codigo_no_declarado.{d.lower()}", "entero", n))
    return campos
