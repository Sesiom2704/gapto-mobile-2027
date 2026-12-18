# ============================================================
# GAPTO MOBILE 2027
# Fichero: lab_rentas_m3.py
# Ruta: scripts/dev/lab_rentas_m3.py
# Descripcion: Semilla del LABORATORIO de rentas de F06-04a M3 (mandato 0e9c3045…, contrato v0.4 cc3e8185…). Crea
#   una base LOCAL (`CREATE DATABASE <base> TEMPLATE m3_fuente`; la plantilla, con el replay de la cadena, no se
#   modifica) en el cluster de desarrollo 127.0.0.1:5466 y siembra datos SINTETICOS por la API real en proceso
#   (TestClient con `rentas_04a=True` y relojes fijos por paso, como la clase `M` de test_342), reutilizando los
#   helpers de tests/api. Rechaza cualquier host que no sea 127.0.0.1/localhost y cualquier base cuyo nombre no
#   empiece por `gapto2027_lab_m3`. Sin datos V3, sin tokens en la salida.
#   Escenas (hoy real = 2026-12-07; altas W1 con reloj del 2 de octubre, primer mes generado = octubre):
#     ALLE   vivienda 50/50 yo/Simon, cuenta «Santander» 50/50; inicio 2026-07-01, fin 2027-06-30 (el dia siguiente
#            al fin es el aniversario: tarea de fin SUPRIMIDA, «Prorrogar» en A9); renta 561,00; octubre cobrado
#            W2 en Santander; noviembre y diciembre vencidas -> gesto admisible (fila 7).
#     FUEN   vivienda solo mia, cuenta «Personal» 100 %; inicio 2025-03-01 (ajuste: con 2025-02-01 el 2027-02-01
#            seria aniversario y suprimiria la tarea), fin 2027-01-31 -> tarea de fin VISIBLE desde el 2026-12-01;
#            renta 380,00; octubre cobrado W3 en Personal; noviembre con cobro parcial de 100,00 (B5); diciembre
#            admisible.
#     CASTE  vivienda 50/50 yo/Simon; renta 600,00; octubre y noviembre cobrados en «Personal» con obligacion de 300,00 con
#            Simon (W3) -> el gesto de diciembre abre B3b con obligaciones (fila 5); Dia a dia › Mes anterior muestra B3.
#     A11b   subcategoria «Habitaciones» dentro de la categoria de las rentas (codigo ALQUILER).
#     ROSA   vivienda solo mia; renta 450,00; octubre cobrado W3 en Personal -> diciembre admisible (recuperacion
#            «W6 primero»: se termina por API con la pantalla de cobro abierta).
#     PRADO  vivienda solo mia; contrato firmado SIN renta -> tarea «Completa la renta» (A1).
#   Salida JSON: base, owner_user_id e ids (propiedades, contratos, previsiones, cuentas, terceros). Nunca tokens.
#   Uso: python scripts/dev/lab_rentas_m3.py --base gapto2027_lab_m3 [--recrear] --salida <json>
# Version: 0.1.0 (F06-04a M3 F3, mandato 0e9c3045…, contrato v0.4 cc3e8185…)
# Version: 0.2.0 (F06-04a M3 noche 07→08 (mandato f65023a8…, contrato v0.4.1 a82d4fd7…, decisión 07l)): CASTE cobra tambien noviembre en «Personal» con deuda a Simon (B3 en Dia a dia, mes
#   anterior; el gesto de B3b pasa a diciembre); subcategoria «Habitaciones» bajo la de las rentas para A11b; el JSON lleva
#   los ids de las categorias.
# Version: 0.3.0 (F06-04a M3 · repeticion del gate (mandato fe4436f1… y adenda 3436e328…, decision 08d D1)): guarda de
#   DESTINO antes de cualquier conexion: el DSN de administracion solo se admite con host 127.0.0.1/localhost, puerto
#   EXPLICITO de 5460 a 5469 (clusters desechables; rechazo propio del 5434 = ENV-DEV y del 5432 = instancia por
#   defecto) y dbname «postgres». Asi el script no puede crear ni sembrar bases en ENV-DEV ni en ningun cluster que no
#   sea desechable. Test sin base: tests/scripts/test_lab_001_lab_rentas_m3_guarda.py.
# Version: 0.4.0 (F06-04a M3 subsanacion P3, mandato 997f5115…, AJ-CU3-08; dictamen P3 v1.1 §9): destino SANEADO y
#   EXPLICITO en TODAS las conexiones. Antes de conectar: (1) se rechazan las variables libpq heredadas que pueden desviar
#   el destino (PGHOST, PGHOSTADDR, PGPORT, PGDATABASE, PGSERVICE, PGSERVICEFILE, PGSYSCONFDIR; solo nombres en el
#   mensaje). PGPASSFILE no cambia el destino (solo aporta contrasena): se neutraliza con passfile explicito vacio en la
#   configuracion saneada en lugar de rechazarlo. (2) El DSN de administracion solo admite las claves host, hostaddr, port,
#   user y dbname (se rechaza service y cualquier otra), un solo host, y hostaddr, si viene, solo loopback (127.0.0.1 o
#   ::1). (3) Las DOS conexiones (administracion y siembra: GAPTO_TEST_DATABASE_URL de los helpers y la de cuenta())
#   usan la configuracion construida por destino_saneado(): host y hostaddr loopback, puerto validado, user y dbname
#   explicitos, passfile vacio; la de siembra se revalida con exigir_destino_lab() antes de usarla. Como el entorno se
#   comprueba al empezar y el proceso no lo modifica, las conexiones posteriores conservan la restriccion.
# Version: 0.5.0 (F06-04a M3 cola 0912H, mandato 90f4fa28…, AJ-M3-DELTA-03): identidad EFECTIVA de la base conectada, no
#   solo la declarada. exigir_identidad_efectiva() comprueba host(inet_server_addr()) loopback, inet_server_port() = el
#   puerto validado (5460-5469) y current_database() = la base autorizada; solo lectura y rollback despues. Se aplica
#   (a) en crear_base, justo tras conectar y ANTES de cualquier otra sentencia (DROP/CREATE), y (b) a TODA conexion de la
#   siembra: main() instala conectar_verificado() en psycopg.connect antes de importar los helpers, de modo que cada
#   conexion nueva (las de los helpers y la de cuenta(); no hay pool ni reutilizacion entre destinos) se valida antes de
#   devolverse; ademas se abre una primera conexion verificada antes de la primera escritura de la siembra.
# ============================================================

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import pathlib
import sys
import uuid

import psycopg
from psycopg import conninfo, sql

RAIZ = pathlib.Path(__file__).resolve().parents[2]
PREFIJO = "gapto2027_lab_m3"
ADMIN = "host=127.0.0.1 port=5466 user=postgres dbname=postgres"


#: Clusters desechables de laboratorio y gates (CLAUDE.local.md, preautorizacion e): 5460..5469, ambos incluidos.
PUERTOS_LAB = range(5460, 5470)
#: Rechazos con mensaje propio (decision 08d D1).
PUERTOS_PROHIBIDOS = {5434: "ENV-DEV", 5432: "instancia PostgreSQL por defecto (no desechable)"}
#: AJ-CU3-08: claves admitidas en el DSN de administracion; cualquier otra (service, options, sslmode...) se rechaza.
CLAVES_ADMITIDAS = ("host", "hostaddr", "port", "user", "dbname")
#: AJ-CU3-08: variables libpq heredadas que pueden desviar el destino de una conexion (se rechazan; solo nombres).
ENTORNO_QUE_DESVIA = ("PGHOST", "PGHOSTADDR", "PGPORT", "PGDATABASE", "PGSERVICE", "PGSERVICEFILE", "PGSYSCONFDIR")
HOSTS_LOCALES = ("127.0.0.1", "localhost")
LOOPBACK = ("127.0.0.1", "::1")


def exigir_entorno_sin_desvio(entorno=None) -> None:
    """AJ-CU3-08: rechaza si el entorno heredado lleva una variable libpq capaz de desviar el destino."""
    entorno = os.environ if entorno is None else entorno
    hay = sorted(n for n in entorno if n.upper() in ENTORNO_QUE_DESVIA)
    if hay:
        raise SystemExit(f"FALLO: variables libpq heredadas que pueden desviar el destino: {', '.join(hay)} (retiralas del entorno)")


def exigir_local(dsn: str) -> dict:
    """Valida el DSN de administracion SIN conectarse: host local, puerto 5460-5469 explicito y dbname postgres."""
    exigir_entorno_sin_desvio()
    d = conninfo.conninfo_to_dict(dsn)
    otras = sorted(set(d) - set(CLAVES_ADMITIDAS))
    if otras:
        raise SystemExit(f"FALLO: parametros de conexion no admitidos (pueden desviar el destino): {', '.join(otras)}")
    if d.get("host", "") not in HOSTS_LOCALES:
        raise SystemExit(f"FALLO: solo PostgreSQL LOCAL (host {d.get('host')!r})")
    if d.get("hostaddr") is not None and d.get("hostaddr") not in LOOPBACK:
        raise SystemExit(f"FALLO: solo PostgreSQL LOCAL (hostaddr {d.get('hostaddr')!r} no es loopback)")
    puerto = str(d.get("port") or "").strip()
    if not puerto:
        raise SystemExit("FALLO: el DSN de administracion debe llevar un puerto explicito de 5460 a 5469")
    if not puerto.isdigit():
        raise SystemExit(f"FALLO: puerto no valido {puerto!r} (solo uno, de 5460 a 5469)")
    if int(puerto) in PUERTOS_PROHIBIDOS:
        raise SystemExit(f"FALLO: puerto {puerto} prohibido ({PUERTOS_PROHIBIDOS[int(puerto)]}); el laboratorio solo usa 5460-5469")
    if int(puerto) not in PUERTOS_LAB:
        raise SystemExit(f"FALLO: puerto {puerto} fuera de los clusters desechables (5460-5469)")
    if d.get("dbname") != "postgres":
        raise SystemExit(f"FALLO: el DSN de administracion debe apuntar a dbname «postgres» (recibido {d.get('dbname')!r})")
    return d


def destino_saneado(d: dict, dbname: str) -> str:
    """AJ-CU3-08: configuracion de conexion EXPLICITA construida a partir de un DSN ya validado por exigir_local:
    host y hostaddr loopback, puerto validado, user y dbname, passfile vacio. Nada se hereda del DSN original."""
    host = "::1" if d.get("hostaddr") == "::1" else "127.0.0.1"
    return conninfo.make_conninfo(host=host, hostaddr=host, port=str(d["port"]), user=d.get("user") or "postgres",
                                  dbname=dbname, passfile=os.devnull)


def exigir_destino_lab(cadena: str) -> None:
    """Revalida la configuracion de la siembra antes de usarla: solo las claves saneadas, loopback y base del laboratorio."""
    exigir_entorno_sin_desvio()
    d = conninfo.conninfo_to_dict(cadena)
    if set(d) - set(CLAVES_ADMITIDAS) - {"passfile"} or d.get("host") not in LOOPBACK or d.get("hostaddr") not in LOOPBACK:
        raise SystemExit("FALLO: la conexion de siembra no es la configuracion saneada")
    if not str(d.get("dbname", "")).startswith(PREFIJO) or int(d.get("port", 0)) not in PUERTOS_LAB:
        raise SystemExit("FALLO: la conexion de siembra no apunta a la base del laboratorio en 5460-5469")


def exigir_identidad_efectiva(cx, puerto, base: str) -> None:
    """AJ-M3-DELTA-03: identidad EFECTIVA del servidor y la base a los que se ha conectado (no la configuracion declarada):
    direccion del servidor loopback, puerto = el validado y dentro de 5460-5469, base = la autorizada. Solo lectura."""
    fila = cx.execute("SELECT host(inet_server_addr()), inet_server_port(), current_database()").fetchone()
    direccion, puerto_efectivo, base_efectiva = fila if fila else (None, None, None)
    if not cx.autocommit:
        cx.rollback()                                           # sin transaccion abierta para quien recibe la conexion
    if direccion not in LOOPBACK:
        raise SystemExit("FALLO: la conexion efectiva no es loopback (inet_server_addr)")
    if puerto_efectivo is None or int(puerto_efectivo) != int(puerto) or int(puerto_efectivo) not in PUERTOS_LAB:
        raise SystemExit("FALLO: el puerto efectivo no es el autorizado del laboratorio (inet_server_port)")
    if base_efectiva != base:
        raise SystemExit("FALLO: la base efectiva no es la autorizada (current_database)")


def conectar_verificado(conectar, puerto, base: str):
    """AJ-M3-DELTA-03: envoltorio de psycopg.connect para la siembra: toda conexion nueva se valida antes de devolverse."""
    def _conectar(*a, **k):
        cx = conectar(*a, **k)
        try:
            exigir_identidad_efectiva(cx, puerto, base)
        except BaseException:
            cx.close()
            raise
        return cx
    return _conectar


def crear_base(admin: str, base: str, plantilla: str, recrear: bool) -> None:
    if not base.startswith(PREFIJO):
        raise SystemExit(f"FALLO: la base del laboratorio debe empezar por {PREFIJO}")
    with psycopg.connect(admin, autocommit=True) as c:
        exigir_identidad_efectiva(c, conninfo.conninfo_to_dict(admin)["port"], "postgres")   # antes de cualquier sentencia
        existe = c.execute("SELECT 1 FROM pg_database WHERE datname = %s", (base,)).fetchone()
        if existe and not recrear:
            raise SystemExit(f"FALLO: {base} ya existe (usa --recrear)")
        if existe:
            c.execute("SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE datname = %s AND pid <> pg_backend_pid()", (base,))
            c.execute(sql.SQL("DROP DATABASE {}").format(sql.Identifier(base)))
        if c.execute("SELECT count(*) FROM pg_stat_activity WHERE datname = %s", (plantilla,)).fetchone()[0]:
            raise SystemExit(f"FALLO: hay conexiones abiertas a la plantilla {plantilla}")
        c.execute(sql.SQL("CREATE DATABASE {} TEMPLATE {}").format(sql.Identifier(base), sql.Identifier(plantilla)))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--admin-dsn", default=ADMIN)
    ap.add_argument("--base", default=PREFIJO)
    ap.add_argument("--plantilla", default="m3_fuente")
    ap.add_argument("--recrear", action="store_true")
    ap.add_argument("--salida", required=True)
    a = ap.parse_args()
    adm = exigir_local(a.admin_dsn)
    crear_base(destino_saneado(adm, "postgres"), a.base, a.plantilla, a.recrear)
    dsn = destino_saneado(adm, a.base)
    exigir_destino_lab(dsn)
    psycopg.connect = conectar_verificado(psycopg.connect, adm["port"], a.base)   # toda conexion de la siembra, verificada
    psycopg.connect(dsn).close()                                # primera conexion verificada, antes de escribir nada
    os.environ["GAPTO_TEST_DATABASE_URL"] = dsn
    sys.path.insert(0, str(RAIZ / "tests" / "api"))

    import f05_05_helpers as x5  # noqa: E402
    import f06_01_b1_helpers as b  # noqa: E402
    import f06_02_03_helpers as c  # noqa: E402
    import test_340_f06_04a_m2_b1_alta_renta as b1  # noqa: E402
    import vs01_api_helpers as h  # noqa: E402
    from capacidades_sinteticas import capacidades_de  # noqa: E402

    # ---------------------------------------------------------------- owner y cuentas
    owner, yo = uuid.uuid4(), uuid.uuid4()
    h.como_owner(owner, "INSERT INTO gapto.usuarios (id, email, nombre) VALUES (%s, %s, 'Laboratorio M3')",
                 (owner, f"{owner}@example.invalid"))
    h.como_owner(owner, "INSERT INTO gapto.actores_financieros (id, owner_user_id) VALUES (%s, %s)", (yo, owner))

    def cli(iso: str):
        return h.cliente(owner, reloj=x5.reloj(iso), rentas_04a=True)

    def cuenta(nombre: str, partes: list[tuple[uuid.UUID, int]]) -> uuid.UUID:
        cid = uuid.uuid4()
        with psycopg.connect(dsn) as cx, cx.transaction():
            cur = cx.cursor()
            cur.execute("SET LOCAL ROLE gapto_owner")
            cur.execute("SELECT set_config('gapto.owner_user_id', %s, true)", (str(owner),))
            cur.execute("INSERT INTO gapto.cuentas (id, owner_user_id, nombre, tipo, naturaleza, moneda, computa_liquidez, "
                        "computa_patrimonio, permite_negativo) VALUES (%s, %s, %s, 'CORRIENTE', 'ACTIVO', 'EUR', true, true, false)",
                        (cid, owner, nombre))
            for cap in capacidades_de("CORRIENTE"):
                cur.execute("INSERT INTO gapto.cuenta_capacidades (cuenta_id, capacidad_codigo) VALUES (%s, %s)", (cid, cap))
            for actor, pct in partes:
                cur.execute("INSERT INTO gapto.cuenta_participaciones (cuenta_id, actor_id, porcentaje, vigente_desde) "
                            "VALUES (%s, %s, %s, DATE '2026-01-01')", (cid, actor, pct))
        return cid

    base = cli("2026-10-01T09:00:00")
    simon = b.tercero(base, "Simón", "PERSONA")

    def propiedad(nombre: str, compartida: bool) -> uuid.UUID:
        tit = b.compartida([b.yo("50"), b.de(simon, "50")], desde="2025-01-01") if compartida else b.solo_mia("2025-01-01")
        return uuid.UUID(b.crear(base, b.alta(tit, nombre=nombre))["id"])

    def contrato(prop: uuid.UUID, nombre: str, inquilino: str, inicio: str, fin: str) -> uuid.UUID:
        inq = c.tercero(base, inquilino)
        k = c.crear_firmado(base, prop, inq, tipo="VIVIENDA_COMPLETA", habitacion=None, inicio=inicio,
                            fecha_fin_prevista=fin, nombre=nombre)
        return uuid.UUID(k["id"])

    def prevision(kid: uuid.UUID, mes: str) -> uuid.UUID:
        return c.uno(owner, "SELECT p.id FROM gapto.previsiones p JOIN gapto.regla_versiones v ON v.id = p.regla_version_id "
                            "JOIN gapto.contratos k ON k.regla_renta_id = v.regla_id WHERE k.entidad_id = %s "
                            "AND p.fecha_objetivo_regla = %s", (kid, dt.date.fromisoformat(f"{mes}-01")))

    def version(pid) -> int:
        return c.uno(owner, "SELECT row_version FROM gapto.previsiones WHERE id = %s", (pid,))

    def cobrar(iso: str, kid, pid, cuenta_id, importe: str, fecha: str, obligaciones=()) -> str:
        r = cli(iso).post("/v1/alquileres/cobro", headers=h.AUTH, json={
            "intencion_id": str(uuid.uuid4()), "contrato_id": str(kid), "prevision_id": str(pid),
            "prevision_row_version": version(pid), "cuenta_id": str(cuenta_id), "fecha_cobro": fecha, "importe": importe,
            "obligaciones": [{"actor_id": str(x), "importe": v} for x, v in obligaciones]})
        assert r.status_code == 200, r.text
        return r.json()["hecho_id"]

    ALTA = "2026-10-02T10:00:00"
    props, contratos, prevs, hechos = {}, {}, {}, {}

    # ALLE ------------------------------------------------------------
    props["ALLE"] = propiedad("Allende 3 (ALLE)", True)
    # El actor de Simon nace con la titularidad de la primera vivienda compartida.
    a_simon = c.uno(owner, "SELECT id FROM gapto.actores_financieros WHERE tercero_id = %s", (simon,))
    santander = cuenta("Santander", [(yo, 50), (a_simon, 50)])
    personal = cuenta("Personal", [(yo, 100)])
    contratos["ALLE"] = contrato(props["ALLE"], "ALLE", "Ana", "2026-07-01", "2027-06-30")
    b1.ok(b1.renta(cli(ALTA), contratos["ALLE"], "561.00", marca=b1.marca_nueva()))
    for m in ("2026-10", "2026-11", "2026-12"):
        prevs[f"ALLE_{m}"] = prevision(contratos["ALLE"], m)
    hechos["ALLE_2026-10"] = cobrar("2026-10-02T12:00:00", contratos["ALLE"], prevs["ALLE_2026-10"], santander, "561.00", "2026-10-02")

    # FUEN ------------------------------------------------------------
    props["FUEN"] = propiedad("Fuensanta 17 (FUEN)", False)
    contratos["FUEN"] = contrato(props["FUEN"], "FUEN", "Luis", "2025-03-01", "2027-01-31")
    b1.ok(b1.renta(cli(ALTA), contratos["FUEN"], "380.00"))
    for m in ("2026-10", "2026-11", "2026-12", "2027-01"):
        prevs[f"FUEN_{m}"] = prevision(contratos["FUEN"], m)
    hechos["FUEN_2026-10"] = cobrar("2026-10-02T12:00:00", contratos["FUEN"], prevs["FUEN_2026-10"], personal, "380.00", "2026-10-02")
    hechos["FUEN_2026-11_parcial"] = cobrar("2026-11-05T12:00:00", contratos["FUEN"], prevs["FUEN_2026-11"], personal, "100.00", "2026-11-05")

    # CASTE -----------------------------------------------------------
    props["CASTE"] = propiedad("Castellana 8 (CASTE)", True)
    contratos["CASTE"] = contrato(props["CASTE"], "CASTE", "Marta", "2026-09-01", "2027-08-31")
    b1.ok(b1.renta(cli(ALTA), contratos["CASTE"], "600.00"))
    for m in ("2026-10", "2026-11", "2026-12"):
        prevs[f"CASTE_{m}"] = prevision(contratos["CASTE"], m)
    hechos["CASTE_2026-10"] = cobrar("2026-10-02T12:00:00", contratos["CASTE"], prevs["CASTE_2026-10"], personal, "600.00",
                                     "2026-10-02", obligaciones=[(a_simon, "300.00")])
    # Noviembre tambien en Personal con deuda a Simon (Dia a dia › Mes anterior: «Parte de Simon» y «Le debes a Simon ›»).
    hechos["CASTE_2026-11"] = cobrar("2026-11-03T12:00:00", contratos["CASTE"], prevs["CASTE_2026-11"], personal, "600.00",
                                     "2026-11-03", obligaciones=[(a_simon, "300.00")])

    # ROSA ------------------------------------------------------------
    props["ROSA"] = propiedad("Rosales 21 (ROSA)", False)
    contratos["ROSA"] = contrato(props["ROSA"], "ROSA", "Rosa", "2026-06-01", "2027-05-31")
    b1.ok(b1.renta(cli(ALTA), contratos["ROSA"], "450.00"))
    for m in ("2026-10", "2026-11", "2026-12"):
        prevs[f"ROSA_{m}"] = prevision(contratos["ROSA"], m)
    hechos["ROSA_2026-10"] = cobrar("2026-10-02T12:00:00", contratos["ROSA"], prevs["ROSA_2026-10"], personal, "450.00", "2026-10-02")

    # A11b: subcategoria «Habitaciones» dentro de la categoria fija de las rentas (codigo ALQUILER) -----------
    raiz = c.uno(owner, "SELECT id FROM gapto.categorias_financieras WHERE codigo = 'ALQUILER'")
    habitaciones = uuid.uuid4()
    r = base.post("/v1/categorias", headers=h.AUTH, json={"id": str(habitaciones), "nombre": "Habitaciones", "parent_id": str(raiz),
                                                           "ambito": "INGRESO", "presupuestable_default": True, "icon_key": None})
    assert r.status_code == 200, r.text

    # PRADO (sin renta) ----------------------------------------------------
    props["PRADO"] = propiedad("Prado 5 (PRADO)", False)
    contratos["PRADO"] = contrato(props["PRADO"], "PRADO", "Pablo", "2026-11-01", "2027-10-31")

    salida = {
        "etiqueta": "LABORATORIO M3 · datos SINTETICOS · base LOCAL",
        "base": a.base, "dsn_sin_secreto": dsn, "owner_user_id": str(owner), "actor_yo": str(yo),
        "terceros": {"Simon": str(simon), "actor_Simon": str(a_simon)},
        "cuentas": {"Santander": str(santander), "Personal": str(personal)},
        "propiedades": {k: str(v) for k, v in props.items()},
        "contratos": {k: str(v) for k, v in contratos.items()},
        "previsiones": {k: str(v) for k, v in prevs.items()},
        "hechos": hechos,
        "categorias": {"Alquileres": str(raiz), "Habitaciones": str(habitaciones)},
        "creado": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
    }
    p = pathlib.Path(a.salida)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(salida, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"LABORATORIO {a.base} sembrado: {len(contratos)} contratos, owner {owner}")


if __name__ == "__main__":
    main()
