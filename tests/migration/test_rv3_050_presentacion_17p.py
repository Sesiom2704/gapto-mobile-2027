# ============================================================
# GAPTO MOBILE 2027
# Fichero: test_rv3_050_presentacion_17p.py
# Ruta: tests/migration/test_rv3_050_presentacion_17p.py
# Descripcion: RV3-BIS 1217p MAY-2 [F06-91, F06-93] (decision 17p-2, opcion a). Corpus SINTETICO sin PII. Discrimina la
#              regla de capitalizacion de presentacion de rv3bis_presentacion.py y su aplicacion como ultima capa de
#              P5-RV3BIS: formato «Primera mayuscula, resto minusculas», excepciones (siglas, bancos, tokens con
#              digitos), idempotencia, valores mixtos intactos, solo columnas de presentacion, la fuente V3
#              (registros_origen_importacion) y los ids sin tocar, fallo cerrado ante colision de claves unicas y el
#              interruptor NORMALIZAR_PRESENTACION_17P. Sin base de datos.
# Version: 0.4.0-B2 -- 1217t MAYB2 [F06-91, F06-93] (decision 17t, T-MAYVAR-02): las columnas de texto libre (notas, observaciones, descripcion) NO se tocan; pruebas de exclusion.
# Version: 0.3.0-B -- 1217r2 MAY-B [F06-91, F06-93] (decision 17r-2, VARIANTE B): inicial en cada palabra en todos los campos, palabras de union en minuscula (17s).
# Version: 0.2.0 -- 1217r MAY-5 [F06-91, F06-93] (decisiones 17r y 17s): modo palabras solo en terceros.nombre; preposiciones y articulos intermedios en minuscula.
# Version: 0.1.0 -- 1217p MAY-2 [F06-91, F06-93] (CANDIDATO; no se integra).
# ============================================================
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
MV3 = RAIZ / "scripts" / "migration_v3"
_sp = importlib.util.spec_from_file_location("rv3bis_presentacion", MV3 / "rv3bis_presentacion.py")
PR = importlib.util.module_from_spec(_sp)
sys.modules["rv3bis_presentacion"] = PR
_sp.loader.exec_module(PR)
f = PR.capitalizar_presentacion


@pytest.mark.parametrize("v,esperado", [
    ("ALQUILERES", "Alquileres"),
    ("ADMINISTRACIÓN, IMPUESTOS Y TASAS", "Administración, impuestos y tasas"),
    ("SERVICIOS PROFESIONALES", "Servicios profesionales"),
    ("IBI", "IBI"),                                    # sigla
    ("CUENTA SANTANDER - AHORRO", "Cuenta Santander - ahorro"),  # banco con forma canonica
    ("BBVA NOMINA", "BBVA nomina"),
    ("EUR/MES.", "EUR/mes."),                          # racha de letras: EUR sigla, MES no
    ("CON-MARINA-240901", "CON-MARINA-240901"),        # clave con digitos: literal
    ("FUEN17 LUZ 6/26", "FUEN17 luz 6/26"),            # token con digitos literal; el resto en minusculas
    ("MESA 4K TV", "Mesa 4K TV"),
    ("PESC. LA MAR", "Pesc. la mar"),                  # sin capitalizar tras punto
    ("ESIM DE VIAJE", "eSIM de viaje"),
    ("- LUZ", "- Luz"),                                # signo inicial: la inicial va a la primera palabra
])
def test_formato_y_excepciones(v, esperado):
    assert f(v) == esperado


@pytest.mark.parametrize("v", ["Gasolina BBVA", "Alquileres", "gasolina", "Hip. Allende", "iPhone SE", "A", "12/25", "", "ñ"])
def test_valores_no_enteros_en_mayusculas_quedan_iguales(v):
    assert f(v) == v


@pytest.mark.parametrize("v", [None, 5, 5.5, True, b"ABC", ["ABC"]])
def test_no_cadenas_quedan_iguales(v):
    assert f(v) is v or f(v) == v


@pytest.mark.parametrize("v", ["ALQUILERES", "CUENTA SANTANDER - AHORRO", "EUR/MES.", "II", "ESIM", "A LA VEZ", "PAGO IBI 2026",
                               "ÁGUILAS", "NIÑO Y NIÑA"])
def test_idempotente(v):
    assert f(f(v)) == f(v)


def test_conserva_tildes_y_eñes():
    assert f("ÁGUILAS DEL SUR") == "Águilas del sur"
    assert f("NIÑO Y NIÑA") == "Niño y niña"


def test_modo_palabras_solo_si_se_pide():
    assert f("SAN PEDRO DE ALCANTARA", "palabras") == "San Pedro de Alcantara"
    assert f("SAN PEDRO DE ALCANTARA") == "San pedro de alcantara"
    assert f("EL BAR DE LA ESQUINA Y LOS AMIGOS", "palabras") == "El Bar de la Esquina y los Amigos"
    assert f("CASA A POR PARA SIN CON EN AL O U", "palabras") == "Casa a por para sin con en al o u"   # 17s
    assert f("A TODO GAS", "palabras") == "A Todo Gas"
    assert f("DE LA TORRE", "palabras") == "De la Torre"          # la primera palabra siempre con inicial
    assert f("BBVA SEGUROS SL", "palabras") == "BBVA Seguros SL"  # excepciones y siglas intactas
    assert f("CON-MARINA-240901 SL", "palabras") == "CON-MARINA-240901 SL"
    assert f("Juan de la Cruz", "palabras") == "Juan de la Cruz"   # mixtos intactos
    assert f(f("MARIA DEL MAR", "palabras"), "palabras") == f("MARIA DEL MAR", "palabras") == "Maria del Mar"


def test_todos_los_campos_usan_modo_palabras_variante_b():
    assert PR.VARIANTE == "B2" and PR.CAMPOS_MODO_PALABRAS == PR.CAMPOS_PRESENTACION
    filas = {"terceros": {"t": {"id": "t", "nombre": "BAR LA MAR", "notas": "PAGO DE LA CUOTA DEL MES"},
                          "u": {"id": "u", "nombre": "TALLER DE JUAN Y HERMANOS SL"}},
             "localidades": {"l": {"id": "l", "nombre": "ALCALA DE JUCAR"}},
             "hechos_financieros": {"h": {"id": "h", "concepto": "PAGO IBI 2026 CASA", "notas": None}},
             "categorias_financieras": {"c": {"id": "c", "nombre": "SERVICIOS PROFESIONALES"}},
             "cuentas": {"k": {"id": "k", "nombre": "CUENTA SANTANDER - AHORRO"}}}
    PR.normalizar_dataset(filas)
    assert filas["terceros"]["t"] == {"id": "t", "nombre": "Bar la Mar", "notas": "PAGO DE LA CUOTA DEL MES"}  # B2: las notas no se tocan
    assert filas["terceros"]["u"]["nombre"] == "Taller de Juan y Hermanos SL"
    assert filas["localidades"]["l"]["nombre"] == "Alcala de Jucar"
    assert filas["hechos_financieros"]["h"]["concepto"] == "Pago IBI 2026 Casa"
    assert filas["categorias_financieras"]["c"]["nombre"] == "Servicios Profesionales"
    assert filas["cuentas"]["k"]["nombre"] == "Cuenta Santander - Ahorro"
    again = PR.normalizar_dataset(filas)               # idempotente: 2.a pasada sin cambios
    assert all(v["cambiados"] == 0 for v in again.values())


def test_b2_columnas_de_texto_libre_no_se_tocan_y_resto_si():
    """T-MAYVAR-02: toda columna `notas`, `observaciones` y `descripcion` candidata esta en COLUMNAS_TEXTO_LIBRE y NO se toca."""
    libres = set(PR.COLUMNAS_TEXTO_LIBRE)
    assert libres and not libres & set(PR.CAMPOS_PRESENTACION)
    assert all(c in ("notas", "observaciones", "descripcion") for _t, c in libres)
    assert {c for _t, c in PR._CAMPOS_CANDIDATOS if c in ("notas", "observaciones", "descripcion")} == {c for _t, c in libres}
    assert libres <= set(PR._CAMPOS_CANDIDATOS) and set(PR.CAMPOS_PRESENTACION) | libres == set(PR._CAMPOS_CANDIDATOS)
    assert not any(c in ("notas", "observaciones", "descripcion") for _t, c in PR.CAMPOS_PRESENTACION)
    filas = {t: {"x": {"id": "x", c: "PAGO DE LA CUOTA DEL MES IVA"}} for t, c in libres}
    antes = {t: dict(fs["x"]) for t, fs in filas.items()}
    res = PR.normalizar_dataset(filas)
    assert {t: fs["x"] for t, fs in filas.items()} == antes            # ni una nota, observacion o descripcion cambia
    assert not any(k.split(".")[1] in ("notas", "observaciones", "descripcion") for k in res)   # ni se revisan
    f2 = {"terceros": {"t": {"id": "t", "nombre": "BAR LA MAR", "notas": "BAR LA MAR"}},
          "hechos_financieros": {"h": {"id": "h", "concepto": "PAGO DE LUZ", "notas": "PAGO DE LUZ"}},
          "movimientos_tesoreria": {"m": {"id": "m", "descripcion": "RECIBO LUZ"}}}
    PR.normalizar_dataset(f2)
    assert f2["terceros"]["t"] == {"id": "t", "nombre": "Bar la Mar", "notas": "BAR LA MAR"}
    assert f2["hechos_financieros"]["h"] == {"id": "h", "concepto": "Pago de Luz", "notas": "PAGO DE LUZ"}
    assert f2["movimientos_tesoreria"]["m"]["descripcion"] == "RECIBO LUZ"


def test_variante_b_guion_barra_y_tokens_especiales():
    assert f("EUR/MES.", "palabras") == "EUR/mes."
    assert f("PESC. LA MAR", "palabras") == "Pesc. la Mar"
    assert f("FUEN17 LUZ 6/26", "palabras") == "FUEN17 Luz 6/26"
    assert f("BANKINTER Y CAIXABANK", "palabras") == "Bankinter y CaixaBank"
    assert f("SAN-PEDRO DE ALCANTARA", "palabras") == "San-pedro de Alcantara"


def test_columnas_de_presentacion_sin_claves_ni_enumerados():
    cols = {c for _t, c in PR.CAMPOS_PRESENTACION}
    for prohibido in ("estado", "moneda", "tipo", "tipo_efecto", "naturaleza", "rol", "rol_codigo", "codigo", "clave_desglose",
                      "capacidad_codigo", "tipo_entidad", "unidad", "iso2", "iso3", "email", "identificador_fiscal"):
        assert prohibido not in cols
    tablas = {t for t, _c in PR.CAMPOS_PRESENTACION}
    assert not tablas & {"usuarios", "fuentes_importacion", "registros_origen_importacion", "mapeos_importacion"}
    assert ("hechos_financieros", "concepto") in PR.CAMPOS_PRESENTACION and ("cuentas", "nombre") in PR.CAMPOS_PRESENTACION


def test_normalizar_dataset_agregados_in_situ_e_idempotente():
    filas = {"cuentas": {"c1": {"id": "c1", "nombre": "CUENTA BBVA", "tipo": "CORRIENTE"},
                         "c2": {"id": "c2", "nombre": "Cuenta ya bien", "tipo": "AHORRO"}},
             "entidades": {"e1": {"id": "e1", "nombre": "CON-MARINA-240901"}},
             "hechos_financieros": {"h1": {"id": "h1", "concepto": "COMPRA PAN", "notas": None, "estado": "REALIZADO"}}}
    r = PR.normalizar_dataset(filas)
    assert filas["cuentas"]["c1"] == {"id": "c1", "nombre": "Cuenta BBVA", "tipo": "CORRIENTE"}   # tipo intacto
    assert filas["cuentas"]["c2"]["nombre"] == "Cuenta ya bien"
    assert filas["entidades"]["e1"]["nombre"] == "CON-MARINA-240901"
    assert filas["hechos_financieros"]["h1"]["concepto"] == "Compra Pan" and filas["hechos_financieros"]["h1"]["estado"] == "REALIZADO"
    assert r["cuentas.nombre"] == {"revisados": 2, "cambiados": 1, "residuales": 0, "residuales_no_justificados": 0}
    assert r["entidades.nombre"]["residuales"] == 1 and r["entidades.nombre"]["residuales_no_justificados"] == 0
    assert PR.normalizar_dataset(filas)["cuentas.nombre"]["cambiados"] == 0


def test_justificacion_de_residuales():
    assert PR._justificado("IBI") and PR._justificado("CON-MARINA-240901") and PR._justificado("ESIM") is False
    assert PR._justificado("ZZZ") is False and PR._justificado("BBVA ING")
    assert PR.residual_mayusculas("ZZZ") and not PR.residual_mayusculas("Zzz") and not PR.residual_mayusculas("Z")


def test_colision_en_clave_unica_falla_cerrado():
    filas = {"etiquetas": {"a": {"id": "a", "owner_user_id": "o", "nombre": "VIAJE"},
                           "b": {"id": "b", "owner_user_id": "o", "nombre": "Viaje"}}}
    with pytest.raises(PR.ErrorPresentacion):
        PR.normalizar_dataset(filas)
    filas = {"categorias_financieras": {"a": {"id": "a", "owner_user_id": "o", "parent_id": None, "nombre": "OCIO"},
                                        "b": {"id": "b", "owner_user_id": "o", "parent_id": None, "nombre": "Ocio"}}}
    with pytest.raises(PR.ErrorPresentacion):
        PR.normalizar_dataset(filas)


# ----------------------------------------------------------------- integracion con P5-RV3BIS (corpus sintetico)
_s40 = importlib.util.spec_from_file_location("t40_050", Path(__file__).resolve().parent / "test_rv3_040_p5bis_superficies_0351_0353_17f.py")
T40 = importlib.util.module_from_spec(_s40)
_s40.loader.exec_module(T40)
P5 = T40.P5


T17 = T40.T17
DOMINIO_5 = True
DOMINIO_6 = True


@pytest.fixture
def cfg(monkeypatch):
    """Misma configuracion sintetica que test_rv3_040 (dominios 5 y 6 y arbol canonico de categorias)."""
    for k, v in (("CONFIG_CUENTAS", {("public.cuentas_bancarias", "C1"): ("CORRIENTE", "ACTIVO", True, True, True, "EUR")}),
                 ("CUENTAS_DERIVADAS", {}), ("CONDICIONES_DECIDIDAS", {}), ("PARTICIPACION_FIN_SELF", {}),
                 ("FECHA_INICIO_CONTRATO_VALIDADA", {}), ("PARTICIPANTE_DUPLICADO_CAPTURA", {}),
                 ("SERVICIOS_REPERCUTIDOS", {}), ("ISA_TIPO_HECHO_DECIDIDO", None),
                 ("DOMINIO_5_ACTIVO", True), ("DOMINIO_6_ACTIVO", True), ("CATEGORIAS_ACTIVAS", True)):
        monkeypatch.setattr(P5, k, v)
    monkeypatch.setattr(P5, "CATEGORIA_POR_TIPO_V3", {**P5.CATEGORIA_POR_TIPO_V3, **T17.NAT})

    def clas(ds, co, cl, fila):
        t = fila.get("tipo_id")
        if t in T17.NAT and t != "TX":
            return ("FUERA", T17.NAT[t].split(":", 1)[1].strip())
        return ("NULL", None)
    monkeypatch.setattr(P5, "clasificar", clas)


def _dos(monkeypatch):
    monkeypatch.setattr(P5, "NORMALIZAR_PRESENTACION_17P", False)
    off = T40._t()
    monkeypatch.setattr(P5, "NORMALIZAR_PRESENTACION_17P", True)
    on = T40._t()
    return off, on


def test_p5_interruptor_y_solo_presentacion(monkeypatch, cfg):
    off, on = _dos(monkeypatch)
    assert P5.NORMALIZAR_PRESENTACION_17P is True
    assert "presentacion_17p" in on.trazabilidad and "presentacion_17p" not in off.trazabilidad
    assert [e for e in on.ledger if e.get("regla") == "PRESENTACION-17P"]
    pres = set(PR.CAMPOS_PRESENTACION)
    cambiados = 0
    for t in P5.ORDEN_TABLAS:
        assert list(on.filas[t]) == list(off.filas[t])                       # mismos ids
        for fid, fo in off.filas[t].items():
            fn = on.filas[t][fid]
            for c in set(fo) | set(fn):
                if (t, c) in pres:
                    assert fn.get(c) == PR.capitalizar_presentacion(fo.get(c), "palabras" if (t, c) in PR.CAMPOS_MODO_PALABRAS else "frase")
                    cambiados += fn.get(c) != fo.get(c)
                else:
                    assert fn.get(c) == fo.get(c), (t, c)                      # nada mas cambia
    assert cambiados > 0 and on.hash() != off.hash()
    assert on.filas["registros_origen_importacion"] == off.filas["registros_origen_importacion"]  # fuente V3 inmutable


def test_p5_interruptor_apagado_reproduce_el_dataset_anterior(monkeypatch, cfg):
    off, _on = _dos(monkeypatch)
    monkeypatch.setattr(P5, "NORMALIZAR_PRESENTACION_17P", False)
    assert T40._t().hash() == off.hash()


def test_p5_segunda_normalizacion_no_cambia_nada(monkeypatch, cfg):
    _off, on = _dos(monkeypatch)
    h = on.hash()
    res = P5.aplicar_presentacion_17p(on)
    assert sum(v["cambiados"] for v in res.values()) == 0 and on.hash() == h


def test_p5_residual_no_justificado_falla_cerrado(monkeypatch, cfg):
    _off, on = _dos(monkeypatch)
    PX = P5.PRESENTACION_17P
    monkeypatch.setattr(PX, "_justificado", lambda v: False)
    monkeypatch.setitem(PX.EXCEPCIONES, "ZZQ", "ZZQ")   # sigla de la tabla que, con la justificacion rota, queda como residual
    fid = next(iter(on.filas["cuentas"]))
    on.filas["cuentas"][fid]["nombre"] = "ZZQ"
    with pytest.raises(P5.ErrorP5) as e:
        P5.aplicar_presentacion_17p(on)
    assert "S10_PRESENTACION_RESIDUAL" in str(e.value)
