# ============================================================
# GAPTO MOBILE 2027
# Fichero: test_lab_001_lab_rentas_m3_guarda.py
# Ruta: tests/scripts/test_lab_001_lab_rentas_m3_guarda.py
# Descripcion: guarda de DESTINO de scripts/dev/lab_rentas_m3.py (decision 08d D1; adenda 3436e328… del mandato de
#   repeticion del gate de M3). SIN base de datos y SIN conectarse a nada: el DSN de administracion solo se admite con
#   host local, puerto explicito de 5460 a 5469 y dbname «postgres»; se rechazan 5434 (ENV-DEV), 5432, 8027, un DSN sin
#   puerto, 5459, 5470, un host no local y un dbname distinto de «postgres»; se aceptan 5460 y 5469. Ademas, main()
#   rechaza ANTES de cualquier conexion: psycopg.connect se sustituye por una trampa que falla si se llega a llamar.
#   Discrimina: desactivar el rango de puertos (mutante M-LAB-PUERTOS) hace fallar los casos 5434/5432/8027/5459/5470.
# Version: 0.1.0 (F06-04a M3 · repeticion del gate, mandato fe4436f1… y adenda 3436e328…, decision 08d D1)
# Version: 0.2.0 (F06-04a M3 subsanacion P3, mandato 997f5115…, AJ-CU3-08): destino SANEADO. Casos nuevos, sin base y antes de
#   psycopg.connect: hostaddr no loopback (host=localhost hostaddr=192.0.2.1), service=, otras claves (options), varios hosts,
#   PGHOST/PGHOSTADDR/PGPORT/PGDATABASE/PGSERVICE/PGSERVICEFILE/PGSYSCONFDIR heredadas (main() rechaza sin conectar), y la
#   configuracion saneada de las DOS conexiones (host y hostaddr loopback, passfile vacio, nada heredado del DSN original).
# Version: 0.3.0 (F06-04a M3 cola 0912H, mandato 90f4fa28…, AJ-M3-DELTA-03): identidad EFECTIVA con conexiones FALSAS
#   (sin base): exigir_identidad_efectiva rechaza direccion no loopback, puerto distinto o fuera de rango y base distinta;
#   crear_base no ejecuta NINGUNA sentencia tras la de identidad si esta falla (ninguna escritura antes de validar);
#   main() valida la primera conexion de la siembra y deja psycopg.connect envuelto (toda conexion nueva verificada).
#   Mutantes M-LAB-ID-* en el arnes de evidencia de la 0912H.
# ============================================================
from __future__ import annotations

import importlib.util
import pathlib
import sys

import pytest

RAIZ = pathlib.Path(__file__).resolve().parents[2]
SCRIPT = RAIZ / "scripts" / "dev" / "lab_rentas_m3.py"


def _modulo():
    spec = importlib.util.spec_from_file_location("lab_rentas_m3_bajo_test", SCRIPT)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)  # solo define funciones y constantes: main() no se ejecuta al importar
    return m


LAB = _modulo()

RECHAZADOS = {
    "envdev_5434": ("host=127.0.0.1 port=5434 user=postgres dbname=postgres", "ENV-DEV"),
    "por_defecto_5432": ("host=127.0.0.1 port=5432 user=postgres dbname=postgres", "5432"),
    "api_envdev_8027": ("host=127.0.0.1 port=8027 user=postgres dbname=postgres", "8027"),
    "sin_puerto": ("host=127.0.0.1 user=postgres dbname=postgres", "puerto explicito"),
    "borde_5459": ("host=127.0.0.1 port=5459 user=postgres dbname=postgres", "5459"),
    "borde_5470": ("host=127.0.0.1 port=5470 user=postgres dbname=postgres", "5470"),
    "host_no_local": ("host=db.neon.example port=5466 user=postgres dbname=postgres", "LOCAL"),
    "dbname_distinto": ("host=127.0.0.1 port=5466 user=postgres dbname=gapto2027_dev", "postgres"),
    "url_envdev": ("postgresql://postgres@localhost:5434/postgres", "ENV-DEV"),
}


@pytest.mark.parametrize("caso", sorted(RECHAZADOS))
def test_rechaza_destinos_no_desechables(caso):
    dsn, motivo = RECHAZADOS[caso]
    with pytest.raises(SystemExit) as e:
        LAB.exigir_local(dsn)
    assert str(e.value).startswith("FALLO:") and motivo in str(e.value), (caso, str(e.value))


@pytest.mark.parametrize("puerto", [5460, 5466, 5469])
def test_acepta_clusters_desechables(puerto):
    d = LAB.exigir_local(f"host=127.0.0.1 port={puerto} user=postgres dbname=postgres")
    assert d["port"] == str(puerto) and d["dbname"] == "postgres"


def test_el_rango_es_exactamente_5460_5469():
    assert list(LAB.PUERTOS_LAB) == list(range(5460, 5470))
    assert LAB.PUERTOS_PROHIBIDOS[5434] == "ENV-DEV"


@pytest.mark.parametrize("dsn", [RECHAZADOS["envdev_5434"][0], RECHAZADOS["sin_puerto"][0], RECHAZADOS["dbname_distinto"][0]])
def test_main_rechaza_antes_de_conectar(dsn, monkeypatch, tmp_path):
    llamadas = []

    def trampa(*a, **k):
        llamadas.append((a, k))
        raise AssertionError("psycopg.connect llamado: la guarda no actuo antes de conectar")

    monkeypatch.setattr(LAB.psycopg, "connect", trampa)
    monkeypatch.setattr(sys, "argv", ["lab_rentas_m3.py", "--admin-dsn", dsn, "--salida", str(tmp_path / "x.json")])
    with pytest.raises(SystemExit) as e:
        LAB.main()
    assert str(e.value).startswith("FALLO:"), str(e.value)
    assert llamadas == []
    assert not (tmp_path / "x.json").exists()


# ---------------------------------------------------------------- AJ-CU3-08 (v0.2.0): destino saneado
RECHAZADOS_DESTINO = {
    "hostaddr_no_loopback": ("host=localhost port=5466 user=postgres dbname=postgres hostaddr=192.0.2.1", "hostaddr"),
    "hostaddr_no_loopback_127": ("host=127.0.0.1 hostaddr=192.0.2.1 port=5466 user=postgres dbname=postgres", "hostaddr"),
    "service": ("service=gapto_otro port=5466 host=127.0.0.1 user=postgres dbname=postgres", "service"),
    "solo_service": ("service=gapto_otro", "service"),
    "options": ("host=127.0.0.1 port=5466 user=postgres dbname=postgres options=-csearch_path=x", "options"),
    "varios_hosts": ("host=127.0.0.1,192.0.2.1 port=5466,5466 user=postgres dbname=postgres", "LOCAL"),
    "url_hostaddr": ("postgresql://postgres@localhost:5466/postgres?hostaddr=192.0.2.1", "hostaddr"),
}
ENTORNO_DESVIO = ["PGHOST", "PGHOSTADDR", "PGPORT", "PGDATABASE", "PGSERVICE", "PGSERVICEFILE", "PGSYSCONFDIR"]
VALOR_SINTETICO = "192.0.2.1"   # TEST-NET-1 (RFC 5737): nunca enrutable


@pytest.fixture
def entorno_limpio_pg(monkeypatch):
    for n in ENTORNO_DESVIO:
        monkeypatch.delenv(n, raising=False)
    return monkeypatch


@pytest.mark.parametrize("caso", sorted(RECHAZADOS_DESTINO))
def test_rechaza_parametros_que_desvian_el_destino(caso, entorno_limpio_pg):
    dsn, motivo = RECHAZADOS_DESTINO[caso]
    with pytest.raises(SystemExit) as e:
        LAB.exigir_local(dsn)
    assert str(e.value).startswith("FALLO:") and motivo in str(e.value), (caso, str(e.value))


@pytest.mark.parametrize("nombre", ENTORNO_DESVIO)
def test_rechaza_variables_libpq_heredadas(nombre, entorno_limpio_pg):
    entorno_limpio_pg.setenv(nombre, VALOR_SINTETICO)
    with pytest.raises(SystemExit) as e:
        LAB.exigir_local("host=127.0.0.1 port=5466 user=postgres dbname=postgres")
    assert str(e.value).startswith("FALLO:") and nombre in str(e.value)
    assert VALOR_SINTETICO not in str(e.value)                     # solo el nombre, nunca el valor


@pytest.mark.parametrize("nombre", ["PGHOST", "PGHOSTADDR", "PGSERVICE"])
def test_main_rechaza_entorno_heredado_antes_de_conectar(nombre, entorno_limpio_pg, tmp_path):
    llamadas = []

    def trampa(*a, **k):
        llamadas.append((a, k))
        raise AssertionError("psycopg.connect llamado: la guarda no actuo antes de conectar")

    entorno_limpio_pg.setenv(nombre, VALOR_SINTETICO)
    entorno_limpio_pg.setattr(LAB.psycopg, "connect", trampa)
    entorno_limpio_pg.setattr(sys, "argv", ["lab_rentas_m3.py", "--admin-dsn", "host=127.0.0.1 port=5466 user=postgres dbname=postgres",
                                            "--salida", str(tmp_path / "x.json")])
    with pytest.raises(SystemExit) as e:
        LAB.main()
    assert str(e.value).startswith("FALLO:") and nombre in str(e.value)
    assert llamadas == [] and not (tmp_path / "x.json").exists()


@pytest.mark.parametrize("dsn", [RECHAZADOS_DESTINO["hostaddr_no_loopback"][0], RECHAZADOS_DESTINO["service"][0]])
def test_main_rechaza_hostaddr_y_service_antes_de_conectar(dsn, entorno_limpio_pg, tmp_path):
    llamadas = []
    entorno_limpio_pg.setattr(LAB.psycopg, "connect", lambda *a, **k: llamadas.append(a))
    entorno_limpio_pg.setattr(sys, "argv", ["lab_rentas_m3.py", "--admin-dsn", dsn, "--salida", str(tmp_path / "x.json")])
    with pytest.raises(SystemExit):
        LAB.main()
    assert llamadas == []


def test_configuracion_saneada_de_las_dos_conexiones(entorno_limpio_pg, tmp_path):
    """crear_base (administracion) y la siembra (GAPTO_TEST_DATABASE_URL) usan la configuracion SANEADA: loopback en host y
    hostaddr, passfile vacio y nada heredado del DSN original. La siembra se corta en la primera conexion (trampa)."""
    vistas = []

    def trampa(cadena, *a, **k):
        vistas.append(cadena)
        raise SystemExit("FALLO: trampa de conexion (fin del test)")

    entorno_limpio_pg.setattr(LAB.psycopg, "connect", trampa)
    entorno_limpio_pg.setattr(sys, "argv", ["lab_rentas_m3.py", "--admin-dsn", "host=localhost port=5466 user=postgres dbname=postgres",
                                            "--salida", str(tmp_path / "x.json")])
    with pytest.raises(SystemExit):
        LAB.main()
    from psycopg import conninfo
    admin = conninfo.conninfo_to_dict(vistas[0])
    assert admin == {"host": "127.0.0.1", "hostaddr": "127.0.0.1", "port": "5466", "user": "postgres", "dbname": "postgres",
                     "passfile": __import__("os").devnull}
    siembra = conninfo.conninfo_to_dict(LAB.destino_saneado(LAB.exigir_local("host=localhost port=5466 user=postgres dbname=postgres"),
                                                            "gapto2027_lab_m3"))
    assert siembra["hostaddr"] == siembra["host"] == "127.0.0.1" and siembra["dbname"] == "gapto2027_lab_m3"
    LAB.exigir_destino_lab(LAB.destino_saneado({"port": "5466", "user": "postgres"}, "gapto2027_lab_m3"))   # admitida


@pytest.mark.parametrize("cadena", ["host=127.0.0.1 hostaddr=192.0.2.1 port=5466 user=postgres dbname=gapto2027_lab_m3",
                                    "host=127.0.0.1 hostaddr=127.0.0.1 port=5434 user=postgres dbname=gapto2027_lab_m3",
                                    "host=127.0.0.1 hostaddr=127.0.0.1 port=5466 user=postgres dbname=gapto2027_dev",
                                    "service=x host=127.0.0.1 hostaddr=127.0.0.1 port=5466 user=postgres dbname=gapto2027_lab_m3"])
def test_revalidacion_de_la_conexion_de_siembra(cadena, entorno_limpio_pg):
    with pytest.raises(SystemExit):
        LAB.exigir_destino_lab(cadena)


# ---------------------------------------------------------------- AJ-M3-DELTA-03: identidad EFECTIVA (conexiones falsas)
class ConexionFalsa:
    """Conexion sin servidor: devuelve la identidad dada a la consulta de identidad y registra todo lo ejecutado."""

    def __init__(self, identidad, autocommit=False):
        self.identidad, self.autocommit, self.sentencias, self.cerrada, self.rollbacks = identidad, autocommit, [], False, 0

    def execute(self, q, *a):
        self.sentencias.append(str(q))
        fila = self.identidad if "inet_server_addr" in str(q) else None
        return type("R", (), {"fetchone": lambda _s: fila})()

    def rollback(self):
        self.rollbacks += 1

    def close(self):
        self.cerrada = True

    def __enter__(self):
        return self

    def __exit__(self, *a):
        self.close()


IDENTIDADES_MALAS = {
    "direccion_remota": (("192.0.2.10", 5466, "gapto2027_lab_m3"), "loopback"),
    "direccion_nula_socket": ((None, None, "gapto2027_lab_m3"), "loopback"),
    "puerto_distinto": (("127.0.0.1", 5467, "gapto2027_lab_m3"), "puerto"),
    "puerto_envdev": (("127.0.0.1", 5434, "gapto2027_lab_m3"), "puerto"),
    "base_distinta": (("127.0.0.1", 5466, "gapto2027_dev"), "base"),
}


@pytest.mark.parametrize("caso", sorted(IDENTIDADES_MALAS))
def test_identidad_efectiva_rechaza(caso):
    identidad, motivo = IDENTIDADES_MALAS[caso]
    cx = ConexionFalsa(identidad)
    with pytest.raises(SystemExit) as e:
        LAB.exigir_identidad_efectiva(cx, "5466", "gapto2027_lab_m3")
    assert str(e.value).startswith("FALLO:") and motivo in str(e.value), (caso, str(e.value))


@pytest.mark.parametrize("direccion", ["127.0.0.1", "::1"])
def test_identidad_efectiva_admite_loopback_y_deja_sin_transaccion(direccion):
    cx = ConexionFalsa((direccion, 5466, "gapto2027_lab_m3"))
    LAB.exigir_identidad_efectiva(cx, "5466", "gapto2027_lab_m3")
    assert cx.rollbacks == 1 and len(cx.sentencias) == 1


@pytest.mark.parametrize("caso", sorted(IDENTIDADES_MALAS))
def test_crear_base_no_escribe_si_la_identidad_falla(caso, monkeypatch):
    identidad, _ = IDENTIDADES_MALAS[caso]
    identidad = (identidad[0], identidad[1], "postgres") if caso != "base_distinta" else identidad
    if caso == "base_distinta":
        identidad = ("127.0.0.1", 5466, "gapto2027_dev")
    cx = ConexionFalsa(identidad, autocommit=True)
    monkeypatch.setattr(LAB.psycopg, "connect", lambda *a, **k: cx)
    with pytest.raises(SystemExit):
        LAB.crear_base("host=127.0.0.1 hostaddr=127.0.0.1 port=5466 user=postgres dbname=postgres", "gapto2027_lab_m3", "m3_fuente", True)
    assert len(cx.sentencias) == 1 and "inet_server_addr" in cx.sentencias[0], cx.sentencias   # nada despues


def test_crear_base_valida_antes_de_la_primera_sentencia(monkeypatch):
    cx = ConexionFalsa(("127.0.0.1", 5466, "postgres"), autocommit=True)
    monkeypatch.setattr(LAB.psycopg, "connect", lambda *a, **k: cx)
    try:
        LAB.crear_base("host=127.0.0.1 hostaddr=127.0.0.1 port=5466 user=postgres dbname=postgres", "gapto2027_lab_m3", "m3_fuente", False)
    except (SystemExit, TypeError, AttributeError):
        pass                                                    # la falsa no simula el resto: solo importa el orden
    assert "inet_server_addr" in cx.sentencias[0], cx.sentencias


@pytest.mark.parametrize("caso", sorted(IDENTIDADES_MALAS))
def test_conectar_verificado_rechaza_y_cierra(caso):
    identidad, _ = IDENTIDADES_MALAS[caso]
    cx = ConexionFalsa(identidad)
    envuelto = LAB.conectar_verificado(lambda *a, **k: cx, "5466", "gapto2027_lab_m3")
    with pytest.raises(SystemExit):
        envuelto("host=127.0.0.1")
    assert cx.cerrada and len(cx.sentencias) == 1


def test_main_siembra_verifica_la_primera_conexion_y_envuelve_connect(entorno_limpio_pg, tmp_path):
    """main(): con crear_base neutralizada, la primera conexion de la siembra llega a un servidor con otra base -> FALLO
    antes de importar los helpers y de cualquier escritura; psycopg.connect queda envuelto (reutilizacion: toda nueva)."""
    conexiones = []

    def falsa(*a, **k):
        cx = ConexionFalsa(("127.0.0.1", 5466, "gapto2027_dev"))
        conexiones.append(cx)
        return cx

    entorno_limpio_pg.setattr(LAB.psycopg, "connect", falsa)
    entorno_limpio_pg.setattr(LAB, "crear_base", lambda *a, **k: None)
    entorno_limpio_pg.setattr(sys, "argv", ["lab_rentas_m3.py", "--admin-dsn", "host=127.0.0.1 port=5466 user=postgres dbname=postgres",
                                            "--salida", str(tmp_path / "x.json")])
    with pytest.raises(SystemExit) as e:
        LAB.main()
    assert "base" in str(e.value) and len(conexiones) == 1 and conexiones[0].cerrada
    assert all("inet_server_addr" in q for q in conexiones[0].sentencias)
    assert LAB.psycopg.connect is not falsa                     # envuelto: cualquier conexion posterior tambien se valida
    assert not (tmp_path / "x.json").exists()
