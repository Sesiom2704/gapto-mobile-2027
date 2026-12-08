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
