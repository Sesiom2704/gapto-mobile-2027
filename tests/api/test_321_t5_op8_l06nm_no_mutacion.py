# ============================================================
# GAPTO MOBILE 2027
# Fichero: test_321_t5_op8_l06nm_no_mutacion.py
# Ruta: tests/api/test_321_t5_op8_l06nm_no_mutacion.py
# Descripcion: F06 T5 · E5 op 8 minima · oraculo L06-NM (DICTAMEN_T5_E5_OP8_L06_v1.3 Q2 y AJ-L06V13-04; dictamen
#   v1.0 AJ-L06-T5-04): R, D y V (y sus replays) NO generan, modifican, cancelan ni enlazan reglas, versiones,
#   excepciones ni previsiones PREEXISTENTES del owner. Receptor nominal: test_317 (decision de Moisés 29-11 20:33);
#   va en fichero propio para no alterar test_317, que es evidencia de B9, y puede fundirse en test_317 en el
#   mandato N1 de L06-NM.
#   - Fixture: escena de la op 8 (f06_t5_op8_helpers) + estado preexistente creado por los SERVICIOS y rutas reales,
#     nunca por SQL: regla RODANTE con dos versiones (ReglasService.crear_regla / crear_version), excepcion
#     (registrar_excepcion), cabeza rodante (generar_rodante) y previsiones manuales (crear_manual) ligadas a las
#     referencias de la op 8 (contrato, propiedad, acreedor, organismo, cuenta); estados ABIERTA, REALIZADA con
#     vinculo prevision<->hecho (/vincular) y OMITIDA (/omitir).
#   - Huella canonica determinista de reglas_financieras, regla_versiones, regla_excepciones, previsiones y
#     prevision_hechos: TODAS las columnas (to_jsonb de la fila), orden por id, leida con una conexion NUEVA
#     (otra sesion) como gapto_runtime con la RLS del owner; se comprueba que no es vacia y que no omite columnas.
#   - Antes y despues de R, D, V y de cada replay: huella identica.
#   - Discriminantes negativos: modificar una fila preexistente sin cambiar el recuento y anadir un vinculo
#     indebido hacen fallar el comparador.
#   - (0.2.0) Comparacion EXACTA: el texto JSON se deserializa con parse_float=Decimal (nunca float); cada fila
#     debe tener exactamente las columnas de information_schema; clave ausente != NULL; id duplicado, fila sin id
#     o tabla ausente = error explicito (HuellaInvalida), nunca []. Discriminantes unitarios sin PostgreSQL
#     (FN-NM-01: 99999999999999.0000 frente a .0001; ausente frente a NULL; duplicado; tabla ausente; columna
#     omitida en una sola fila). El recorrido R/D/V afirma en su propia escena ids y referencias de regla, dos
#     versiones, excepcion, cabeza, manuales y vinculo. Lectura independiente de h.leer comprobada en ejecucion
#     (otra sesion, gapto_runtime, owner, RLS, texto). Evidencia opcional fuera del repo: si GAPTO_L06NM_EVIDENCIA
#     apunta a un directorio existente, se escriben alli las huellas inicial y final (texto JSON tal cual),
#     recuentos, ids de la escena y el resultado de cada paso.
#   Base DESECHABLE (GAPTO_TEST_DATABASE_URL); sin DDL; sin tocar codigo de negocio.
# Version: 0.1.0 (F06 T5 · E5 op 8 minima; L06-NM preparado sin commit, mandato MANDATO_F06-T5_E5_OP8_HUELLA_Y_L06NM)
# Version: 0.2.0 (F06 T5 · E5 op 8 minima; DICTAMEN_T5_E5_OP8_L06NM_v1.0 AJ-L06NM-01/02/03, sin commit,
#   mandato MANDATO_F06-T5_E5_OP8_GATE_COMMIT4 fase 3)
# ============================================================

from __future__ import annotations

import datetime as dt
import decimal
import json
import os
import pathlib
import time
import uuid

import pytest

import f05_01_helpers as fh
import f05_05_helpers as x5
import f05_06_m5_helpers as m5
import f06_t5_op8_helpers as f
import vs01_api_helpers as h

D = decimal.Decimal
F = dt.date.fromisoformat
TABLAS_NM = ("reglas_financieras", "regla_versiones", "regla_excepciones", "previsiones", "prevision_hechos")
MINIMOS = {"reglas_financieras": 1, "regla_versiones": 2, "regla_excepciones": 1, "previsiones": 5, "prevision_hechos": 1}
_AUSENTE = object()


# ------------------------------------------------------------------ huella canonica
class HuellaInvalida(ValueError):
    """Entrada no valida para el comparador: tabla ausente, fila sin id, id duplicado o columnas distintas."""


def cargar(texto: str):
    """Deserializacion EXACTA: los numeros decimales quedan como Decimal (AJ-L06NM-01); nunca float."""
    return json.loads(texto, parse_float=D)


def huella_textos(owner) -> dict[str, str]:
    """Texto JSON tal cual de las 5 tablas (filas completas, orden por id), con una conexion nueva por tabla."""
    return {t: h.leer(owner, f"SELECT coalesce(jsonb_agg(to_jsonb(x) ORDER BY x.id), '[]'::jsonb)::text "
                             f"FROM gapto.{t} x")[0][0] for t in TABLAS_NM}


def huella_nm(owner) -> dict[str, list[dict]]:
    """Filas COMPLETAS de las 5 tablas, ordenadas por id, leidas con una conexion nueva (h.leer abre otra sesion)."""
    return {t: cargar(texto) for t, texto in huella_textos(owner).items()}


def _indexar(t: str, filas, cols: set[str] | None) -> dict:
    if not isinstance(filas, list):
        raise HuellaInvalida(f"{t}: no es una lista de filas")
    idx: dict = {}
    for n, r in enumerate(filas):
        if not isinstance(r, dict) or "id" not in r:
            raise HuellaInvalida(f"{t}: fila {n} sin id")
        if r["id"] in idx:
            raise HuellaInvalida(f"{t}: id duplicado {r['id']}")
        if cols is not None and set(r) != cols:
            raise HuellaInvalida(f"{t}: fila {r['id']} con columnas distintas (faltan {sorted(cols - set(r))}, "
                                 f"sobran {sorted(set(r) - cols)})")
        idx[r["id"]] = r
    return idx


def comparar(antes: dict, despues: dict, cols: dict[str, set[str]] | None = None) -> list[str]:
    """Diferencias por tabla: filas nuevas, retiradas y campos cambiados (por id). Clave ausente != NULL. Con
    `cols`, cada fila debe tener exactamente esas columnas. Entrada invalida = HuellaInvalida (nunca [])."""
    for nombre, s in (("antes", antes), ("despues", despues)):
        if not isinstance(s, dict) or set(s) != set(TABLAS_NM):
            raise HuellaInvalida(f"{nombre}: tablas distintas de {TABLAS_NM}")
    v: list[str] = []
    for t in TABLAS_NM:
        a = _indexar(t, antes[t], None if cols is None else cols[t])
        b = _indexar(t, despues[t], None if cols is None else cols[t])
        v += [f"{t}: fila nueva {i}" for i in sorted(set(b) - set(a))]
        v += [f"{t}: fila retirada {i}" for i in sorted(set(a) - set(b))]
        for i in sorted(set(a) & set(b)):
            cambios = sorted(k for k in set(a[i]) | set(b[i]) if a[i].get(k, _AUSENTE) != b[i].get(k, _AUSENTE))
            if cambios:
                v.append(f"{t}: fila {i} cambia {cambios}")
    return v


def columnas(owner, tabla: str) -> set[str]:
    return {r[0] for r in h.leer(owner, "SELECT column_name FROM information_schema.columns WHERE table_schema = 'gapto' "
                                        "AND table_name = %s", (tabla,))}


def todas_columnas(owner) -> dict[str, set[str]]:
    cols = {t: columnas(owner, t) for t in TABLAS_NM}
    assert all(cols.values()), cols
    return cols


def _evidencia(nombre: str, contenido) -> None:
    """Solo si GAPTO_L06NM_EVIDENCIA apunta a un directorio existente (fuera del repo). Texto exacto, sin float."""
    d = os.environ.get("GAPTO_L06NM_EVIDENCIA")
    if d and pathlib.Path(d).is_dir():
        texto = contenido if isinstance(contenido, str) else json.dumps(contenido, ensure_ascii=False, indent=1,
                                                                         default=str)
        (pathlib.Path(d) / nombre).write_bytes(texto.encode("utf-8"))


# ------------------------------------------------------------------ estado preexistente (servicios y rutas reales)
def preexistentes(e: f.Escena) -> dict:
    from app.core.modelos_prevision import Cadencia, DatosExcepcion, DatosRegla, DatosVersionRegla, MENSUAL, RODANTE
    from app.services.previsiones_service import PrevisionesService
    from app.services.reglas_service import ReglasService

    ctx = m5.ctx(e.owner)
    regla, v1, v2, cabeza = uuid.uuid4(), uuid.uuid4(), uuid.uuid4(), uuid.uuid4()

    def version(vid, desde, hasta, importe):
        return DatosVersionRegla(
            version_id=vid, vigente_desde=F(desde), vigente_hasta=None if hasta is None else F(hasta),
            tipo_hecho_codigo="GASTO", flujo_tesoreria_esperado="SALIDA", moneda="EUR", fecha_modo="ANCLA",
            importe_modo="FIJO", presupuestable=True, cadencia=Cadencia(MENSUAL, 1, RODANTE), importe_fijo=D(importe),
            cuenta_salida_esperada_id=e.cuenta, tercero_id=e.acreedor, entidad_id=e.cid)
    reglas = ReglasService(fh.unidad())
    reglas.crear_regla(ctx, DatosRegla(regla_id=regla, nombre="Comunidad del piso", entidad_origen_id=e.propiedad),
                       version(v1, "2026-09-01", None, "80.00"))
    rv = h.leer(e.owner, "SELECT row_version FROM gapto.reglas_financieras WHERE id = %s", (regla,))[0][0]
    reglas.crear_version(m5.ctx(e.owner), regla_id=regla, regla_row_version_esperada=rv,
                         version=version(v2, "2026-11-01", None, "85.00"), cerrar_version_id=v1,
                         cerrar_vigente_hasta=F("2026-10-31"))
    rv = h.leer(e.owner, "SELECT row_version FROM gapto.reglas_financieras WHERE id = %s", (regla,))[0][0]
    reglas.registrar_excepcion(m5.ctx(e.owner), regla_id=regla, regla_row_version_esperada=rv, excepcion=DatosExcepcion(
        excepcion_id=uuid.uuid4(), fecha_objetivo=F("2027-01-01"), importe_override=D("90.00"), motivo="derrama"))
    PrevisionesService(fh.unidad()).generar_rodante(m5.ctx(e.owner), regla_id=regla, uuid_nuevo=cabeza)
    abierta = m5.prevision(e.owner, "Seguro de impago", desde="2026-12-01", importe="35.00", tercero=e.acreedor,
                           cuenta_salida=e.cuenta)
    org = m5.prevision(e.owner, "Tasa del organismo", desde="2026-12-05", importe="12.00", tercero=e.organismo,
                       cuenta_salida=e.cuenta)
    realizada = m5.prevision(e.owner, "Reparacion caldera", desde="2026-11-02", importe="40.00", tercero=e.acreedor,
                             cuenta_salida=e.cuenta)
    omitida = m5.prevision(e.owner, "Revision anual", desde="2026-11-15", importe="20.00", cuenta_salida=e.cuenta)
    # referencias de la op 8: la version de la regla apunta al CONTRATO (entidad_id) y la regla a la PROPIEDAD
    # (entidad_origen_id); las manuales, al acreedor, al organismo y a la cuenta de la fianza
    concepto = f"L06NM caldera {uuid.uuid4().hex[:6]}"
    x5.gasto(e.cli, e.cuenta, fecha="2026-11-02", importe="40.00", tercero_id=e.acreedor, concepto=concepto)
    hecho = h.leer(e.owner, "SELECT id FROM gapto.hechos_financieros WHERE concepto = %s", (concepto,))[0][0]
    _c, r = m5.vincular(e.cli, e.owner, realizada, hecho, "40.00", marcar=True)
    assert r.status_code == 200, r.text
    _c, r = m5.omitir(e.cli, e.owner, omitida, motivo="no procede")
    assert r.status_code == 200, r.text
    return {"regla": regla, "v1": v1, "v2": v2, "cabeza": cabeza, "abierta": abierta, "org": org,
            "realizada": realizada, "omitida": omitida, "hecho_previo": hecho}


def afirmar_escena(e: f.Escena, pre: dict, s: dict) -> dict:
    """AJ-L06NM-02: ids y referencias de la escena preexistente, en la MISMA huella que se compara."""
    por = {t: {r["id"]: r for r in s[t]} for t in TABLAS_NM}
    i = {k: str(v) for k, v in pre.items()}
    regla = por["reglas_financieras"][i["regla"]]
    assert regla["entidad_origen_id"] == str(e.propiedad) and regla["owner_user_id"] == str(e.owner), regla
    v1, v2 = por["regla_versiones"][i["v1"]], por["regla_versiones"][i["v2"]]
    for v in (v1, v2):
        assert v["regla_id"] == i["regla"] and v["tercero_id"] == str(e.acreedor), v
        assert v["cuenta_salida_esperada_id"] == str(e.cuenta), v
    assert (v1["vigente_desde"], v1["vigente_hasta"], v1["importe_fijo"]) == ("2026-09-01", "2026-10-31", D("80.00")), v1
    assert (v2["vigente_desde"], v2["vigente_hasta"], v2["importe_fijo"]) == ("2026-11-01", None, D("85.00")), v2
    exc = [x for x in s["regla_excepciones"] if x["regla_id"] == i["regla"]]
    assert len(exc) == 1 and exc[0]["fecha_objetivo"] == "2027-01-01" and exc[0]["importe_override"] == D("90.00"), exc
    cabeza = por["previsiones"][i["cabeza"]]
    assert cabeza["regla_version_id"] in (i["v1"], i["v2"]) and cabeza["estado"] == "ABIERTA", cabeza
    esperadas = {"abierta": ("ABIERTA", str(e.acreedor), D("35.00")), "org": ("ABIERTA", str(e.organismo), D("12.00")),
                 "realizada": ("REALIZADA", str(e.acreedor), D("40.00")), "omitida": ("OMITIDA", None, D("20.00"))}
    for k, (estado, tercero, importe) in esperadas.items():
        p = por["previsiones"][i[k]]
        assert (p["estado"], p["tercero_id"], p["importe_esperado"], p["regla_version_id"]) == \
            (estado, tercero, importe, None), (k, p)
        assert p["cuenta_salida_esperada_id"] == str(e.cuenta), (k, p)
    vinc = [x for x in s["prevision_hechos"] if x["prevision_id"] == i["realizada"]]
    assert len(vinc) == 1 and vinc[0]["hecho_id"] == i["hecho_previo"] and vinc[0]["importe_asignado"] == D("40.00"), vinc
    return {"ids": i, "excepcion": exc[0]["id"], "vinculo": vinc[0]["id"]}


@pytest.fixture()
def escena_nm():
    e = f.escena()
    pre = preexistentes(e)
    return e, pre


# ------------------------------------------------------------------ tests
def _replay(r, r2) -> None:
    """Replay (§3.3): 200, idempotente y el MISMO resultado sellado."""
    assert r2.status_code == 200, r2.text
    assert r.json()["idempotente"] is False and r2.json()["idempotente"] is True, r2.text
    assert r2.json()["resultado"] == r.json()["resultado"], r2.text


def test_l06nm_huella_no_vacia_y_sin_columnas_ocultas(escena_nm):
    e, pre = escena_nm
    s = huella_nm(e.owner)
    cols = todas_columnas(e.owner)
    assert comparar(s, s, cols) == []  # columnas exactas POR FILA, ids unicos, tablas presentes
    for t in TABLAS_NM:
        assert len(s[t]) >= MINIMOS[t], (t, len(s[t]))
    afirmar_escena(e, pre, s)


def test_l06nm_r_d_v_y_replays_no_mutan_reglas_ni_previsiones(escena_nm):
    e, pre = escena_nm
    cols = todas_columnas(e.owner)
    t0 = huella_textos(e.owner)
    s0 = {t: cargar(x) for t, x in t0.items()}
    assert comparar(s0, s0, cols) == []
    for t in TABLAS_NM:
        assert len(s0[t]) >= MINIMOS[t], (t, len(s0[t]))
    escena = afirmar_escena(e, pre, s0)
    _evidencia("huella_inicial.json", t0)
    pasos = []

    def paso(nombre: str) -> None:
        tx = huella_textos(e.owner)
        dif = comparar(s0, {t: cargar(x) for t, x in tx.items()}, cols)
        pasos.append({"paso": nombre, "diferencias": dif, "texto_identico": tx == t0})
        assert dif == [], (nombre, dif)

    cr = f.cuerpo_r(e)
    r = f.post(e, "", cr)
    assert r.status_code == 200, r.text
    paso("R")
    r2 = f.post(e, "", cr)  # replay de R
    _replay(r, r2)
    paso("replay R")
    cd = f.cuerpo_d(e)
    r = f.post(e, "/deposito", cd)
    assert r.status_code == 200, r.text
    paso("D")
    r2 = f.post(e, "/deposito", cd)  # replay de D
    _replay(r, r2)
    paso("replay D")
    cv = f.cuerpo_v(e, importe="450.00")  # V total: cierre del deposito
    r = f.post(e, "/recuperacion", cv)
    assert r.status_code == 200, r.text
    paso("V")
    r2 = f.post(e, "/recuperacion", cv)  # replay de V
    _replay(r, r2)
    paso("replay V")
    t1 = huella_textos(e.owner)
    afirmar_escena(e, pre, {t: cargar(x) for t, x in t1.items()})
    _evidencia("huella_final.json", t1)
    _evidencia("recorrido.json", {"escena": escena, "pasos": pasos,
                                  "recuentos_inicial": {t: len(s0[t]) for t in TABLAS_NM},
                                  "recuentos_final": {t: len(cargar(t1[t])) for t in TABLAS_NM},
                                  "texto_final_identico_al_inicial": t1 == t0})
    assert t1 == t0


def test_l06nm_discriminante_modificacion_sin_cambiar_recuento(escena_nm):
    e, pre = escena_nm
    s0 = huella_nm(e.owner)
    f.r_ok(e)
    h.como_owner(e.owner, "UPDATE gapto.previsiones SET importe_esperado = importe_esperado + 1 WHERE id = %s",
                 (pre["abierta"],))
    s1 = huella_nm(e.owner)
    assert {t: len(s1[t]) for t in TABLAS_NM} == {t: len(s0[t]) for t in TABLAS_NM}
    diferencias = comparar(s0, s1, todas_columnas(e.owner))
    assert any(d.startswith(f"previsiones: fila {pre['abierta']} cambia") and "importe_esperado" in d
               for d in diferencias), diferencias


def test_l06nm_discriminante_vinculo_indebido(escena_nm):
    e, pre = escena_nm
    s0 = huella_nm(e.owner)
    f.r_ok(e)
    hecho_r = h.leer(e.owner, "SELECT ef.hecho_id FROM gapto.hecho_entidades v JOIN gapto.hecho_efectos ef "
                              "ON ef.id = v.efecto_id WHERE v.entidad_id = %s", (e.r_id,))[0][0]
    h.como_owner(e.owner, "INSERT INTO gapto.prevision_hechos (id, prevision_id, hecho_id, importe_asignado) "
                          "VALUES (%s, %s, %s, 1)", (uuid.uuid4(), pre["abierta"], hecho_r))
    diferencias = comparar(s0, huella_nm(e.owner), todas_columnas(e.owner))
    assert any(d.startswith("prevision_hechos: fila nueva") for d in diferencias), diferencias


# ------------------------------------------------------------------ AJ-L06NM-01/02: discriminantes unitarios (sin PG)
def _vacia(**filas) -> dict:
    return {t: list(filas.get(t, [])) for t in TABLAS_NM}


def test_l06nm_fn_nm_01_precision_monetaria_exacta():
    """FN-NM-01: dos importes distintos de numeric(18,4) que colisionan en float."""
    a_txt = '[{"id": "p", "importe_esperado": 99999999999999.0000}]'
    b_txt = '[{"id": "p", "importe_esperado": 99999999999999.0001}]'
    # con la deserializacion por defecto (float) colisionan: el comparador no podria verlo
    assert json.loads(a_txt) == json.loads(b_txt)
    assert comparar(_vacia(previsiones=json.loads(a_txt)), _vacia(previsiones=json.loads(b_txt))) == []
    # con la deserializacion de huella_nm (cargar) el cambio de 0.0001 se detecta
    a, b = cargar(a_txt), cargar(b_txt)
    assert a[0]["importe_esperado"] == D("99999999999999.0000") and b[0]["importe_esperado"] == D("99999999999999.0001")
    assert comparar(_vacia(previsiones=a), _vacia(previsiones=b)) == ["previsiones: fila p cambia ['importe_esperado']"]


def test_l06nm_comparador_ausente_distinto_de_null():
    a = _vacia(previsiones=[{"id": "p", "motivo_ajuste": None}])
    b = _vacia(previsiones=[{"id": "p"}])
    assert comparar(a, b) == ["previsiones: fila p cambia ['motivo_ajuste']"]
    assert comparar(b, a) == ["previsiones: fila p cambia ['motivo_ajuste']"]


def test_l06nm_comparador_rechaza_ids_duplicados_y_tablas_ausentes():
    dup = _vacia(previsiones=[{"id": "p", "x": 1}, {"id": "p", "x": 2}])
    with pytest.raises(HuellaInvalida, match="id duplicado"):
        comparar(dup, dup)
    sin_tabla = {t: [] for t in TABLAS_NM if t != "prevision_hechos"}
    with pytest.raises(HuellaInvalida, match="tablas distintas"):
        comparar(sin_tabla, _vacia())
    with pytest.raises(HuellaInvalida, match="sin id"):
        comparar(_vacia(previsiones=[{"x": 1}]), _vacia())


def test_l06nm_comparador_columnas_por_fila():
    cols = {t: {"id", "a", "b"} for t in TABLAS_NM}
    completa = _vacia(previsiones=[{"id": "p", "a": 1, "b": None}, {"id": "q", "a": 2, "b": None}])
    assert comparar(completa, completa, cols) == []
    # una sola fila omite una columna: la union de claves no cambia, pero el comparador la rechaza
    omitida = _vacia(previsiones=[{"id": "p", "a": 1, "b": None}, {"id": "q", "a": 2}])
    with pytest.raises(HuellaInvalida, match="columnas distintas"):
        comparar(completa, omitida, cols)


# ------------------------------------------------------------------ AJ-L06NM-03: lectura independiente de h.leer
def test_l06nm_lectura_independiente_owner_rls_y_texto(escena_nm):
    import psycopg

    e, pre = escena_nm
    with psycopg.connect(h.dsn()) as propia:
        pid_propio = propia.execute("SELECT pg_backend_pid()").fetchone()[0]
        pid, usuario, guc, seguridad, bypass = h.leer(
            e.owner, "SELECT pg_backend_pid(), current_user, current_setting('gapto.owner_user_id'), "
                     "current_setting('row_security'), (SELECT rolbypassrls FROM pg_roles WHERE rolname = current_user)")[0]
        assert pid != pid_propio  # otra sesion
        assert (usuario, guc, seguridad, bypass) == ("gapto_runtime", str(e.owner), "on", False)
        # la sesion de h.leer queda cerrada al volver (no se reutiliza)
        for _ in range(100):
            if propia.execute("SELECT count(*) FROM pg_stat_activity WHERE pid = %s", (pid,)).fetchone()[0] == 0:
                break
            time.sleep(0.05)
        else:
            raise AssertionError("la sesion de h.leer sigue abierta")
    # RLS efectiva: con otro owner no se ve ninguna fila de este owner
    ajeno = uuid.uuid4()
    assert h.leer(ajeno, "SELECT count(*) FROM gapto.previsiones WHERE owner_user_id = %s", (e.owner,))[0][0] == 0
    assert h.leer(e.owner, "SELECT count(*) FROM gapto.previsiones WHERE owner_user_id = %s", (e.owner,))[0][0] >= 5
    # el texto JSON llega como str, sin conversion numerica, y conserva la escala de numeric
    texto = huella_textos(e.owner)["previsiones"]
    assert isinstance(texto, str)
    fila = [r for r in cargar(texto) if r["id"] == str(pre["abierta"])][0]
    assert isinstance(fila["importe_esperado"], D) and str(fila["importe_esperado"]) in texto
