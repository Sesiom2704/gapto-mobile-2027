# ============================================================
# GAPTO MOBILE 2027
# Fichero: test_373_f06_04b_revision_renta.py
# Ruta: tests/api/test_373_f06_04b_revision_renta.py
# Descripcion: F06 0912L A1 · 04b · W8 «Aplicar revision» (simple y agrupada con tope), W9 «No aplicar este año»,
#   W10 «Rectificar una NO_APLICADA» y L3 derivado (app/alquileres/revision.py). Sin ruta: la exposicion de W8-W10
#   sigue bloqueada (R19, C-07); se invoca el servicio dentro de una UdT con la intencion como request_id. Requiere la
#   0357 en la base (decision 10e: solo clusters locales desechables).
#   Oraculos O-REN-21..30 (E2 §7 04b) y casos de rotura IPC-01..11 (dictamen consulta 5 §2.3) con R-A1-01..07.
#   Congelacion forzada como owner (como test_352 caso A) donde la API no la produce sin realidad; se declara.
# Version: 0.1.0 (F06 0912L A1; mandato 7c343d8b…; contrato tanda A v0.2.2 §A1.3)
# ============================================================

from __future__ import annotations

import datetime as dt
import decimal
import threading
import time
import uuid

import psycopg
import pytest

import f05_05_helpers as x5
import f06_01_b1_helpers as b
import f06_01_b2_helpers as b2
import f06_02_03_helpers as c
import test_340_f06_04a_m2_b1_alta_renta as b1
import test_352_f06_04a_m2_b8_terminacion as b8
import vs01_api_helpers as h

from app.alquileres import revision as rv
from app.core.contexto import ContextoOperacion
from app.core.errores import ErrorMotor

D = decimal.Decimal
F = dt.date


def ipc(primera: str, tipo: str = "IPC", **kw) -> dict:
    return {"tipo": tipo, "periodicidad_meses": 12, "fecha_primera_revision": primera, **kw}


class R:
    """Escena: owner, vivienda solo mia, inquilina principal y uno o dos contratos con renta W1 y clausula."""

    def __init__(self, *, importe="550.00", inicio="2026-09-01", fin="2029-08-31", clausula=None,
                 alta="2026-09-01T10:00:00", habitacion=1, propiedad=None, inquilina=None, owner=None, cli=None):
        if owner is None:
            self.owner, self.yo = h.crear_tenant()
            self.cli = h.cliente(self.owner, reloj=x5.reloj(alta), rentas_04a=True)
            prop = b.crear(self.cli, b.alta(b.solo_mia("2025-01-01"), habitaciones=4,
                                            nombre=f"REV {uuid.uuid4().hex[:4]}"))
            self.propiedad = uuid.UUID(prop["id"])
            self.inquilina = c.tercero(self.cli, "Inquilina")
        else:
            self.owner, self.cli, self.propiedad, self.inquilina = owner, cli, propiedad, inquilina
        clausula = clausula or ipc(str(F.fromisoformat(inicio).replace(year=F.fromisoformat(inicio).year + 1)))
        self.contrato = c.crear_firmado(self.cli, self.propiedad, self.inquilina, habitacion=habitacion, inicio=inicio,
                                        fecha_fin_prevista=fin, nombre=f"REV-{uuid.uuid4().hex[:4]}",
                                        clausula_revision=clausula)
        self.kid = uuid.UUID(self.contrato["id"])
        b1.ok(b1.renta(self.cli, self.kid, importe, marca=b1.marca_nueva() if owner is None else None))
        self.regla = c.uno(self.owner, "SELECT regla_renta_id FROM gapto.contratos WHERE entidad_id = %s", (self.kid,))

    def otro(self, **kw) -> "R":
        """Otro contrato del mismo owner, en la misma vivienda y con la misma inquilina (garaje de SAAV)."""
        return R(owner=self.owner, cli=self.cli, propiedad=self.propiedad, inquilina=self.inquilina, **kw)

    # ---- servicio (sin ruta)
    def _udt(self, fn, intencion):
        ctx = ContextoOperacion.de_usuario(self.owner, request_id=intencion)
        return b2.unidad().ejecutar(ctx, lambda s: fn(s, ctx))

    def aplicar(self, hoy: str, intencion=None, contrato=None, **kw):
        intencion = intencion or uuid.uuid4()
        kw.setdefault("confirmada", True)
        datos = rv.DatosRevision(**kw)
        return self._udt(lambda s, ctx: rv.aplicar(s, ctx, contrato_id=contrato or self.kid, intencion_id=intencion,
                                                   datos=datos, reloj=x5.reloj(hoy)), intencion)

    def no_aplicar(self, hoy: str, aniversario: F, motivo, intencion=None):
        intencion = intencion or uuid.uuid4()
        datos = rv.DatosNoAplicar(aniversario=aniversario, motivo=motivo, confirmada=True)
        return self._udt(lambda s, ctx: rv.no_aplicar(s, ctx, contrato_id=self.kid, intencion_id=intencion,
                                                      datos=datos, reloj=x5.reloj(hoy)), intencion)

    def rectificar(self, hoy: str, revision_id, intencion=None, **kw):
        intencion = intencion or uuid.uuid4()
        kw.setdefault("confirmada", True)
        datos = rv.DatosRevision(**kw)
        return self._udt(lambda s, ctx: rv.rectificar(s, ctx, contrato_id=self.kid, revision_id=revision_id,
                                                      intencion_id=intencion, datos=datos, reloj=x5.reloj(hoy)),
                         intencion)

    def tareas(self, hoy: str):
        ctx = ContextoOperacion.de_usuario(self.owner, request_id=uuid.uuid4())
        return b2.unidad().ejecutar(ctx, lambda s: rv.tareas_de_revision(s, self.kid, reloj=x5.reloj(hoy)),
                                    solo_lectura=True)

    # ---- lecturas
    def previstas(self) -> dict[F, str]:
        return {f: str(D(i).quantize(D("0.01"))) for f, i in h.leer(
            self.owner, "SELECT p.fecha_objetivo_regla, p.importe_esperado FROM gapto.previsiones p "
                        "JOIN gapto.regla_versiones v ON v.id = p.regla_version_id WHERE v.regla_id = %s "
                        "AND p.estado = 'ABIERTA' ORDER BY 1", (self.regla,))}

    def versiones(self) -> list[tuple]:
        return h.leer(self.owner, "SELECT vigente_desde, vigente_hasta, importe_fijo FROM gapto.regla_versiones "
                                  "WHERE regla_id = %s ORDER BY vigente_desde", (self.regla,))

    def revisiones(self) -> list[dict]:
        filas = h.leer(self.owner, f"SELECT {', '.join(rv.COLS_REVISION)} FROM gapto.renta_revisiones "
                                   "WHERE contrato_entidad_id = %s ORDER BY registrada_en, id", (self.kid,))
        return [dict(zip(rv.COLS_REVISION, f)) for f in filas]


def tope(topado: R, receptor: R, maximo="600.00", desde="2026-01-01") -> uuid.UUID:
    tid = uuid.uuid4()
    h.como_owner(topado.owner, "INSERT INTO gapto.contrato_topes_renta (id, contrato_entidad_id, "
                               "receptor_contrato_entidad_id, importe_maximo, vigente_desde) VALUES (%s, %s, %s, %s, %s)",
                 (tid, topado.kid, receptor.kid, D(maximo), desde))
    return tid


def es_rechazo(r, codigo):
    assert isinstance(r, rv.Rechazo) and r.codigo == codigo, r


def huella(owner):
    return h.leer(owner, "SELECT (SELECT count(*) FROM gapto.renta_revisiones), (SELECT count(*) FROM "
                         "gapto.regla_versiones), (SELECT md5(string_agg(p.id::text || p.importe_esperado::text || "
                         "p.estado || p.row_version::text, ',' ORDER BY p.id)) FROM gapto.previsiones p)")[0]


SEP, OCT, AGO = F(2027, 9, 1), F(2027, 10, 1), F(2027, 8, 1)


# ------------------------------------------------------------------ O-REN-26 / 27 / 30, IPC-01
def test_o_ren_26_alle_2_4_rige_01_09_y_recalcula_desde_alli():
    m = R()                                                      # ALLE 550, aniversario 01-09-2027
    r = m.aplicar("2027-08-01T10:00:00", aniversario=SEP, fecha_aviso_inquilino=AGO, indice_porcentaje=D("2.4"))
    assert isinstance(r, rv.ResultadoRevision) and r.decision == "APLICADA", r
    assert r.rige_desde_contractual == SEP and r.rige_desde_efectivo == SEP   # IPC-01: mes contractual abierto
    f = r.revisiones[0]
    assert (f["renta_exacta"], f["renta_propuesta"], f["renta_aplicada"]) == (D("563.20000000"), D("563.00"),
                                                                             D("563.00"))
    v = m.versiones()
    assert [(a, b_, D(i)) for a, b_, i in v] == [(F(2026, 9, 1), F(2027, 8, 31), D("550")), (SEP, None, D("563"))]
    p = m.previstas()
    assert p[AGO] == "550.00" and p[SEP] == "563.00" and p[OCT] == "563.00"


def test_o_ren_27_aviso_el_10_rige_el_mes_siguiente():
    m = R()
    r = m.aplicar("2027-08-10T10:00:00", aniversario=SEP, fecha_aviso_inquilino=F(2027, 8, 10),
                  indice_porcentaje=D("2.4"))
    assert r.rige_desde_contractual == OCT and r.rige_desde_efectivo == OCT
    assert m.previstas()[SEP] == "550.00" and m.previstas()[OCT] == "563.00"


def test_o_ren_30_formula_de_control_574():
    m = R(importe="561.00")
    r = m.aplicar("2027-08-01T10:00:00", aniversario=SEP, fecha_aviso_inquilino=AGO, indice_porcentaje=D("2.47"))
    assert r.revisiones[0]["renta_exacta"] == D("574.85670000") and r.revisiones[0]["renta_aplicada"] == D("574.00")


def test_porcentaje_fijo_usa_el_de_la_clausula_y_rechaza_otro():
    m = R(clausula=ipc("2027-09-01", tipo="PORCENTAJE_FIJO", porcentaje_fijo="3"))
    es_rechazo(m.aplicar("2027-08-01T10:00:00", aniversario=SEP, fecha_aviso_inquilino=AGO,
                         indice_porcentaje=D("2")), "PORCENTAJE_DISTINTO_DE_LA_CLAUSULA")
    r = m.aplicar("2027-08-01T10:00:00", aniversario=SEP, fecha_aviso_inquilino=AGO)
    assert r.revisiones[0]["indice_porcentaje"] == D("3.0000") and r.revisiones[0]["renta_aplicada"] == D("566.00")


def test_modo_importe_y_edicion_de_la_propuesta():
    m = R()
    r = m.aplicar("2027-08-01T10:00:00", aniversario=SEP, fecha_aviso_inquilino=AGO, modo="IMPORTE",
                  renta_aplicada=D("560.00"))
    f = r.revisiones[0]
    assert (f["modo"], f["renta_exacta"], f["renta_propuesta"], f["renta_aplicada"]) == ("IMPORTE", None, None,
                                                                                        D("560.00"))
    m2 = R()
    r = m2.aplicar("2027-08-01T10:00:00", aniversario=SEP, fecha_aviso_inquilino=AGO, indice_porcentaje=D("2.4"),
                   renta_aplicada=D("560.00"))
    assert r.revisiones[0]["renta_propuesta"] == D("563.00") and m2.previstas()[SEP] == "560.00"


# ------------------------------------------------------------------ O-REN-25b / 25c / 25d (indice <= 0)
@pytest.mark.parametrize("importe,tipo,indice,exacta,propuesta", [
    ("550.00", "IPC", "-0.8", "545.60000000", "545.00"),         # O-REN-25b
    ("561.01", "IPC", "0", "561.01000000", "561.00"),            # O-REN-25c (mutante «< 0»)
    ("550.00", "OTRO", "-0.5", "547.25000000", "547.00"),        # O-REN-25d (mutante «solo IPC»)
], ids=["25b_alle_negativo", "25c_indice_cero", "25d_otro_indice"])
def test_indice_no_positivo_mantiene_la_renta(importe, tipo, indice, exacta, propuesta):
    m = R(importe=importe, clausula=ipc("2027-09-01", tipo=tipo))
    antes = (m.versiones(), m.previstas())
    r = m.aplicar("2027-08-01T10:00:00", aniversario=SEP, fecha_aviso_inquilino=AGO, indice_porcentaje=D(indice))
    f = r.revisiones[0]
    assert r.decision == "NO_APLICADA" and r.versiones == () and r.rige_desde_efectivo is None
    assert (f["modo"], f["renta_exacta"], f["renta_propuesta"]) == ("INDICE", D(exacta), D(propuesta))
    assert f["renta_aplicada"] is None and f["rige_desde"] is None and f["regla_version_id"] is None
    assert f["motivo"] == rv.MOTIVO_INDICE_NO_POSITIVO
    assert (m.versiones(), m.previstas()) == antes                         # 0 versiones, 0 recalculos


# ------------------------------------------------------------------ O-REN-28 (W9) y O-REN-21 (L3)
def test_o_ren_28_no_aplicar_exige_motivo_y_la_tarea_desaparece():
    m = R()
    assert [t["aniversario"] for t in m.tareas("2027-08-01T10:00:00")] == [SEP]
    es_rechazo(m.no_aplicar("2027-08-01T10:00:00", SEP, None), "MOTIVO_AUSENTE")
    es_rechazo(m.no_aplicar("2027-08-01T10:00:00", SEP, "  "), "MOTIVO_AUSENTE")
    antes = m.versiones()
    r = m.no_aplicar("2027-08-01T10:00:00", SEP, "Acuerdo con la inquilina")
    f = r.revisiones[0]
    assert (f["decision"], f["modo"], f["renta_propuesta"], f["motivo"]) == ("NO_APLICADA", None, None,
                                                                            "Acuerdo con la inquilina")
    assert m.versiones() == antes and m.tareas("2027-08-01T10:00:00") == []


def test_o_ren_21_tarea_a_dos_y_a_un_mes_y_una_sola_para_el_grupo():
    viv = R(importe="600.00", inicio="2026-03-01", fin="2029-02-28", habitacion=1)
    gar = viv.otro(importe="50.00", inicio="2026-03-01", fin="2029-02-28", habitacion=2,
                   clausula=ipc("2027-03-01"))
    tope(viv, gar)
    assert viv.tareas("2026-12-31T10:00:00") == []
    t1, t2 = viv.tareas("2027-01-01T10:00:00"), viv.tareas("2027-02-01T10:00:00")
    assert [(t["aniversario"], t["aviso"]) for t in t1] == [(F(2027, 3, 1), "DOS_MESES")]
    assert [(t["aniversario"], t["aviso"]) for t in t2] == [(F(2027, 3, 1), "UN_MES")]
    assert sorted(t1[0]["contratos"], key=str) == sorted([viv.kid, gar.kid], key=str)
    assert gar.tareas("2027-01-01T10:00:00")[0]["contratos"] == t1[0]["contratos"]


# ------------------------------------------------------------------ O-REN-22..25 (grupo con tope)
def saav(importe_viv="600.00", importe_gar="50.00") -> tuple[R, R, uuid.UUID]:
    viv = R(importe=importe_viv, inicio="2026-03-01", fin="2029-02-28", habitacion=1, clausula=ipc("2027-03-01"))
    gar = viv.otro(importe=importe_gar, inicio="2026-03-01", fin="2029-02-28", habitacion=2,
                   clausula=ipc("2027-03-01"))
    return viv, gar, tope(viv, gar)


MAR, FEB, ABR = F(2027, 3, 1), F(2027, 2, 1), F(2027, 4, 1)


@pytest.mark.parametrize("indice,viv,gar", [("2.5", "600.00", "66.00"), ("2.4", "600.00", "65.00"),
                                             ("2.47", "600.00", "66.00")], ids=["o_ren_22", "o_ren_23", "o_ren_24"])
def test_grupo_con_tope_una_udt_dos_versiones_dos_filas(indice, viv, gar):
    v, g, tid = saav()
    r = v.aplicar("2027-02-01T10:00:00", aniversario=MAR, fecha_aviso_inquilino=FEB, indice_porcentaje=D(indice))
    assert r.decision == "APLICADA" and len(r.revisiones) == 2 and len(r.versiones) == 2
    filas = {f["rol_tope"]: f for f in r.revisiones}
    assert (filas["TOPADO"]["renta_aplicada"], filas["RECEPTOR"]["renta_aplicada"]) == (D(viv), D(gar))
    assert filas["TOPADO"]["grupo_revision_id"] == filas["RECEPTOR"]["grupo_revision_id"]
    assert filas["TOPADO"]["tope_id"] == tid and filas["TOPADO"]["contrato_entidad_id"] == v.kid
    assert v.previstas()[MAR] == viv and g.previstas()[MAR] == gar and v.previstas()[FEB] == "600.00"


def test_o_ren_25_grupo_con_indice_negativo_dos_no_aplicadas_595_49():
    v, g, tid = saav()
    antes = (v.versiones(), g.versiones(), v.previstas(), g.previstas())
    r = v.aplicar("2027-02-01T10:00:00", aniversario=MAR, fecha_aviso_inquilino=FEB, indice_porcentaje=D("-0.8"))
    filas = {f["rol_tope"]: f for f in r.revisiones}
    t, rc = filas["TOPADO"], filas["RECEPTOR"]
    assert (t["renta_exacta"], t["renta_propuesta"]) == (D("595.20000000"), D("595.00"))
    assert (rc["renta_exacta"], rc["renta_propuesta"]) == (D("49.60000000"), D("49.00"))
    for f in (t, rc):
        assert (f["decision"], f["total_anterior_grupo"], f["total_exacto_grupo"], f["total_nuevo_grupo"],
                f["tope_id"]) == ("NO_APLICADA", D("650.00"), D("644.80000000"), D("644.00"), tid)
        assert f["renta_aplicada"] is None and f["rige_desde"] is None
    assert (v.versiones(), g.versiones(), v.previstas(), g.previstas()) == antes


def test_o_ren_25h_fallo_tras_la_fila_topado_no_deja_nada(monkeypatch):
    v, g, _ = saav()
    antes = huella(v.owner)
    original, llamadas = rv._insertar_revision, []

    def fallar_en_la_segunda(sesion, fila):
        llamadas.append(fila["rol_tope"])
        original(sesion, fila)
        if len(llamadas) == 1:
            raise RuntimeError("fallo inyectado tras la fila TOPADO")
    monkeypatch.setattr(rv, "_insertar_revision", fallar_en_la_segunda)
    with pytest.raises(ErrorMotor) as exc:                      # la UdT traduce el fallo y deshace la transaccion
        v.aplicar("2027-02-01T10:00:00", aniversario=MAR, fecha_aviso_inquilino=FEB, indice_porcentaje=D("-0.8"))
    assert "fallo inyectado" in str(exc.value.__cause__)
    assert llamadas == ["TOPADO"] and huella(v.owner) == antes


def test_grupo_edicion_por_encima_del_tope_o_del_total():
    v, g, _ = saav()
    es_rechazo(v.aplicar("2027-02-01T10:00:00", aniversario=MAR, fecha_aviso_inquilino=FEB,
                         indice_porcentaje=D("2.4"), renta_aplicada=D("601.00")), "TOPE_IMPORTE_EXCEDIDO")
    es_rechazo(v.aplicar("2027-02-01T10:00:00", aniversario=MAR, fecha_aviso_inquilino=FEB,
                         indice_porcentaje=D("2.4"), renta_aplicada_receptor=D("66.00")), "TOPE_IMPORTE_EXCEDIDO")
    es_rechazo(v.aplicar("2027-02-01T10:00:00", aniversario=MAR, fecha_aviso_inquilino=FEB, modo="IMPORTE",
                         renta_aplicada=D("600.00")), "REVISION_TOPE_EXIGE_INDICE")


def test_ipc_07_receptor_no_elegible_en_la_fecha_efectiva():
    v, g, tid = saav()
    # El tope deja de regir el 31-03 y marzo esta cerrado: en la fecha efectiva (01-04) el receptor ya no es elegible.
    h.como_owner(v.owner, "UPDATE gapto.contrato_topes_renta SET vigente_hasta = '2027-03-31' WHERE id = %s", (tid,))
    b8.cierre(v.owner, F(2027, 1, 1), F(2027, 3, 31))
    antes = huella(v.owner)
    es_rechazo(v.aplicar("2027-02-01T10:00:00", aniversario=MAR, fecha_aviso_inquilino=FEB,
                         indice_porcentaje=D("2.4")), "TOPE_RECEPTOR_NO_ELEGIBLE")
    assert huella(v.owner) == antes


# ------------------------------------------------------------------ O-REN-25f (replay y segunda revision)
def test_o_ren_25f_replay_misma_intencion_y_segunda_revision():
    m = R()
    i = uuid.uuid4()
    r1 = m.aplicar("2027-08-01T10:00:00", intencion=i, aniversario=SEP, fecha_aviso_inquilino=AGO,
                   indice_porcentaje=D("-0.8"))
    r2 = m.aplicar("2027-08-01T10:00:00", intencion=i, aniversario=SEP, fecha_aviso_inquilino=AGO,
                   indice_porcentaje=D("-0.8"))
    assert r2.idempotente and r2.revisiones == r1.revisiones
    assert len(m.revisiones()) == 1
    es_rechazo(m.aplicar("2027-08-01T10:00:00", aniversario=SEP, fecha_aviso_inquilino=AGO,
                         indice_porcentaje=D("2.4")), "REVISION_YA_REGISTRADA")
    es_rechazo(m.aplicar("2027-08-01T10:00:00", intencion=i, aniversario=SEP, fecha_aviso_inquilino=AGO,
                         indice_porcentaje=D("2.4")), "IDENTIDAD_REUTILIZADA_CON_OTRA_INTENCION")
    assert len(m.revisiones()) == 1


# ------------------------------------------------------------------ O-REN-25g / R-A1-07 (W10)
def test_o_ren_25g_rectificar_la_no_aplicada_de_alle():
    m = R()
    r = m.aplicar("2027-08-01T10:00:00", aniversario=SEP, fecha_aviso_inquilino=AGO, indice_porcentaje=D("-0.8"))
    original = r.revisiones[0]["id"]
    antes = huella(m.owner)
    es_rechazo(m.rectificar("2027-08-02T10:00:00", original, aniversario=SEP, fecha_aviso_inquilino=AGO,
                            indice_porcentaje=D("-0.8"), motivo="Se aplica igual"), "REVISION_SIN_SUBIDA")
    es_rechazo(m.rectificar("2027-08-02T10:00:00", original, aniversario=SEP, fecha_aviso_inquilino=AGO,
                            indice_porcentaje=D("2.4")), "MOTIVO_AUSENTE")
    assert huella(m.owner) == antes                                              # (1) 0 filas
    r2 = m.rectificar("2027-08-02T10:00:00", original, aniversario=SEP, fecha_aviso_inquilino=AGO,
                      indice_porcentaje=D("2.4"), motivo="Índice mal tecleado")
    f = r2.revisiones[0]
    assert (f["decision"], f["renta_aplicada"], f["rectifica_a_id"]) == ("APLICADA", D("563.00"), original)
    assert m.previstas()[SEP] == "563.00"
    assert [x["decision"] for x in m.revisiones()] == ["NO_APLICADA", "APLICADA"]  # la original se conserva
    es_rechazo(m.rectificar("2027-08-03T10:00:00", f["id"], aniversario=SEP, fecha_aviso_inquilino=AGO,
                            indice_porcentaje=D("2.5"), motivo="Otra vez"), "REVISION_APLICADA_NO_RECTIFICABLE")
    es_rechazo(m.rectificar("2027-08-03T10:00:00", original, aniversario=SEP, fecha_aviso_inquilino=AGO,
                            indice_porcentaje=D("2.5"), motivo="La vieja"), "REVISION_NO_VIGENTE")


# ------------------------------------------------------------------ O-REN-29 / IPC-08 (congeladas intactas)
def test_o_ren_29_mes_congelado_no_se_toca():
    m = R()
    b8.congelar(m, OCT)                       # forzado como owner (declarado): octubre con la expectativa congelada
    r = m.aplicar("2027-08-01T10:00:00", aniversario=SEP, fecha_aviso_inquilino=AGO, indice_porcentaje=D("2.4"))
    assert r.decision == "APLICADA"
    p = m.previstas()
    assert p[SEP] == "563.00" and p[OCT] == "550.00" and p[F(2027, 11, 1)] == "563.00"


# ------------------------------------------------------------------ IPC-02 / 03 / 04 / 11 (periodos)
def test_ipc_02_y_03_mes_contractual_cerrado_desplaza_al_primer_mes_abierto():
    m = R()
    b8.cierre(m.owner, F(2027, 1, 1), F(2027, 9, 30))
    r = m.aplicar("2027-08-01T10:00:00", aniversario=SEP, fecha_aviso_inquilino=AGO, indice_porcentaje=D("2.4"))
    assert (r.rige_desde_contractual, r.rige_desde_efectivo) == (SEP, OCT)              # IPC-02
    assert m.previstas()[SEP] == "550.00" and m.previstas()[OCT] == "563.00"
    m2 = R()
    b8.cierre(m2.owner, F(2027, 1, 1), F(2027, 10, 31))
    r = m2.aplicar("2027-08-01T10:00:00", aniversario=SEP, fecha_aviso_inquilino=AGO, indice_porcentaje=D("2.4"))
    assert r.rige_desde_efectivo == F(2027, 11, 1)                                     # IPC-03


def test_ipc_04_periodo_cerrado_posterior_al_primer_mes_abierto():
    m = R()
    c1 = b8.cierre(m.owner, F(2027, 1, 1), F(2027, 10, 31))
    b8.cierre(m.owner, F(2027, 1, 1), F(2027, 10, 31), estado="REABIERTO", version=2, reemplaza=c1)
    b8.cierre(m.owner, F(2027, 11, 1), F(2027, 11, 30))                     # noviembre cerrado, octubre abierto
    antes = huella(m.owner)
    r = m.aplicar("2027-08-01T10:00:00", aniversario=SEP, fecha_aviso_inquilino=F(2027, 8, 10),
                  indice_porcentaje=D("2.4"))
    es_rechazo(r, "REVISION_HORIZONTE_CERRADO")
    assert r.detalle["meses"] == ["2027-11-01"] and huella(m.owner) == antes


def test_ipc_11_replay_tras_cambiar_los_periodos_devuelve_lo_persistido():
    m = R()
    c1 = b8.cierre(m.owner, F(2027, 1, 1), F(2027, 9, 30))
    i = uuid.uuid4()
    r1 = m.aplicar("2027-08-01T10:00:00", intencion=i, aniversario=SEP, fecha_aviso_inquilino=AGO,
                   indice_porcentaje=D("2.4"))
    assert r1.rige_desde_efectivo == OCT
    b8.cierre(m.owner, F(2027, 1, 1), F(2027, 9, 30), estado="REABIERTO", version=2, reemplaza=c1)
    r2 = m.aplicar("2027-08-02T10:00:00", intencion=i, aniversario=SEP, fecha_aviso_inquilino=AGO,
                   indice_porcentaje=D("2.4"))
    assert r2.idempotente and r2.rige_desde_efectivo == OCT and r2.rige_desde_contractual == SEP
    assert len(m.versiones()) == 2


# ------------------------------------------------------------------ IPC-05 (cierre concurrente, serial)
def test_ipc_05_cierre_concurrente_del_mes_elegido_se_serializa_por_el_advisory():
    """Quien cierra toma el advisory CIERRES (0280) antes que la revision; la revision espera y, al seguir, ve el mes
    cerrado y elige el siguiente. Determinista: se espera a que la revision este bloqueada en el advisory."""
    m = R()
    with psycopg.connect(h.dsn()) as cierra:
        cierra.execute("SELECT set_config('gapto.owner_user_id', %s, true)", (str(m.owner),))
        cierra.execute("SET LOCAL ROLE gapto_owner")
        cierra.execute("SELECT pg_advisory_xact_lock(hashtext('gapto:CIERRES'), hashtext(%s::uuid::text))",
                       (str(m.owner),))
        salida: dict = {}
        hilo = threading.Thread(target=lambda: salida.setdefault("r", m.aplicar(
            "2027-08-01T10:00:00", aniversario=SEP, fecha_aviso_inquilino=AGO, indice_porcentaje=D("2.4"))))
        hilo.start()
        for _ in range(200):
            espera = cierra.execute("SELECT count(*) FROM pg_locks WHERE locktype = 'advisory' AND NOT granted").fetchone()
            if espera[0] >= 1:
                break
            time.sleep(0.05)
        else:
            raise AssertionError("la revision no llego a esperar en el advisory")
        cierra.execute("INSERT INTO gapto.cierres_mensuales (id, owner_user_id, periodo_desde, periodo_hasta, "
                       "cerrado_at, criterio, origen_cierre, metodologia_version, estado, version_cierre) VALUES "
                       "(%s, %s, '2027-01-01', '2027-09-30', now(), 'CAJA', 'CALCULADO_2027', 'test-373', 'CERRADO', 1)",
                       (uuid.uuid4(), str(m.owner)))
        cierra.commit()
        hilo.join(60)
    assert salida["r"].rige_desde_efectivo == OCT and m.previstas()[SEP] == "550.00"


# ------------------------------------------------------------------ IPC-06 / IPC-09 / IPC-10 / R-A1-03
def test_ipc_06_contrato_que_termina_antes_de_la_fecha_desplazada():
    m = R(fin="2027-09-30")
    b8.cierre(m.owner, F(2027, 1, 1), F(2027, 9, 30))
    antes = huella(m.owner)
    es_rechazo(m.aplicar("2027-08-01T10:00:00", aniversario=SEP, fecha_aviso_inquilino=AGO,
                         indice_porcentaje=D("2.4")), "REVISION_FUERA_DE_VIGENCIA")
    assert huella(m.owner) == antes


def test_ipc_09_medio_mes_acordado_exige_confirmar_su_importe():
    m = R(fin="2028-02-15")                                      # febrero de 2028: medio mes acordado (275)
    antes = huella(m.owner)
    r = m.aplicar("2027-08-01T10:00:00", aniversario=SEP, fecha_aviso_inquilino=AGO, indice_porcentaje=D("2.4"))
    es_rechazo(r, "REVISION_MEDIO_MES_SIN_CONFIRMAR")
    assert r.detalle["meses"][0]["mes"] == "2028-02-01" and r.detalle["meses"][0]["propuesta"] == "281.50"
    assert huella(m.owner) == antes
    r = m.aplicar("2027-08-01T10:00:00", aniversario=SEP, fecha_aviso_inquilino=AGO, indice_porcentaje=D("2.4"),
                  medio_mes=((F(2028, 2, 1), D("250.00")),))     # importe acordado conservado
    assert r.decision == "APLICADA" and m.previstas()[F(2028, 2, 1)] == "250.00" and m.previstas()[SEP] == "563.00"


def test_ipc_10_dos_revisiones_concurrentes_del_mismo_aniversario():
    """La segunda espera al lock del contrato y, al seguir, ve la version ya modificada: una sola aplica."""
    m = R()
    salida: list = []
    hilos = [threading.Thread(target=lambda x=x: salida.append(m.aplicar(
        "2027-08-01T10:00:00", aniversario=SEP, fecha_aviso_inquilino=AGO, indice_porcentaje=D(x))))
        for x in ("2.4", "3")]
    for t in hilos:
        t.start()
    for t in hilos:
        t.join(120)
    assert sorted(type(r).__name__ for r in salida) == ["Rechazo", "ResultadoRevision"]
    es_rechazo(next(r for r in salida if isinstance(r, rv.Rechazo)), "REVISION_YA_REGISTRADA")
    assert len(m.revisiones()) == 1 and len(m.versiones()) == 2


def test_ipc_10_segunda_revision_con_version_programada():
    m = R(inicio="2026-03-01", fin="2029-02-28", clausula=ipc("2027-03-01"))
    assert m.aplicar("2027-02-01T10:00:00", aniversario=MAR, fecha_aviso_inquilino=FEB,
                     indice_porcentaje=D("2.4")).decision == "APLICADA"
    antes = huella(m.owner)
    # Antes de que rija (hoy < 01-03), la version nueva es futura: otra revision no se apila sobre ella.
    es_rechazo(m.aplicar("2027-02-15T10:00:00", aniversario=F(2028, 3, 1), fecha_aviso_inquilino=F(2028, 1, 15),
                         indice_porcentaje=D("2.4")), "REVISION_CON_VERSION_FUTURA")
    assert huella(m.owner) == antes


def test_r_a1_03_version_a_cerrar_ya_no_abierta():
    m = R()
    h.como_owner(m.owner, "UPDATE gapto.regla_versiones SET vigente_hasta = '2029-08-31' WHERE regla_id = %s",
                 (m.regla,))
    es_rechazo(m.aplicar("2027-08-01T10:00:00", aniversario=SEP, fecha_aviso_inquilino=AGO,
                         indice_porcentaje=D("2.4")), "REVISION_VERSION_NO_ABIERTA")


def test_entrada_confirmacion_y_aniversario_de_la_clausula():
    m = R()
    es_rechazo(m.aplicar("2027-08-01T10:00:00", aniversario=SEP, fecha_aviso_inquilino=AGO,
                         indice_porcentaje=D("2.4"), confirmada=False), "CONFIRMACION_REQUERIDA")
    es_rechazo(m.aplicar("2027-08-01T10:00:00", aniversario=F(2027, 10, 1), fecha_aviso_inquilino=AGO,
                         indice_porcentaje=D("2.4")), "ENTRADA_INVALIDA")
    es_rechazo(m.aplicar("2027-08-01T10:00:00", aniversario=SEP, fecha_aviso_inquilino=AGO,
                         indice_porcentaje=D("101")), "ENTRADA_INVALIDA")
    sin = R(clausula={"tipo": "NINGUNA"})
    es_rechazo(sin.aplicar("2027-08-01T10:00:00", aniversario=SEP, fecha_aviso_inquilino=AGO,
                           indice_porcentaje=D("2.4")), "REVISION_SIN_CLAUSULA")


def test_rls_otro_owner_no_revisa_un_contrato_ajeno():
    m, otro = R(), R()
    intencion = uuid.uuid4()
    ctx = ContextoOperacion.de_usuario(otro.owner, request_id=intencion)
    datos = rv.DatosRevision(aniversario=SEP, fecha_aviso_inquilino=AGO, indice_porcentaje=D("2.4"), confirmada=True)
    r = b2.unidad().ejecutar(ctx, lambda s: rv.aplicar(s, ctx, contrato_id=m.kid, intencion_id=intencion, datos=datos,
                                                       reloj=x5.reloj("2027-08-01T10:00:00")))
    es_rechazo(r, "AGREGADO_NO_ENCONTRADO")


# ------------------------------------------------------------------ R-A1-04 y R-A1-02 (f): estados inyectados (declarado)
# La API no produce hoy una prevision ABIERTA no congelada con realidad activa en el horizonte, ni un recalculo con
# `requieren_revision` en una regla de renta sin cambio de calendario: se inyectan en el servicio para ejercer las dos
# guardas (A1.6 «examen de requieren_revision»), sin tocar la base.
def test_r_a1_04_requieren_revision_hace_fallar_el_comando_entero(monkeypatch):
    import dataclasses

    from app.services.previsiones_service import PrevisionesService
    m = R()
    antes = huella(m.owner)
    original = PrevisionesService.recalcular_futuras

    def con_revision(self, *a, **k):
        r = original(self, *a, **k)
        return dataclasses.replace(r, requieren_revision=(uuid.uuid4(),))
    monkeypatch.setattr(PrevisionesService, "recalcular_futuras", con_revision)
    es_rechazo(m.aplicar("2027-08-01T10:00:00", aniversario=SEP, fecha_aviso_inquilino=AGO,
                         indice_porcentaje=D("2.4")), "REVISION_NO_RECALCULABLE")
    assert huella(m.owner) == antes                                   # todo o nada: ni version ni previsiones ni fila


def test_r_a1_02_f_realidad_activa_en_el_horizonte_no_se_sobrescribe(monkeypatch):
    from app.alquileres import repositorio as repo_alq
    m = R()
    antes = huella(m.owner)
    original = repo_alq.foto_previsiones

    def con_realidad(sesion, regla_id):
        return [dict(p, hechos_activos=1) if p["fecha_objetivo"] == OCT else p for p in original(sesion, regla_id)]
    monkeypatch.setattr(repo_alq, "foto_previsiones", con_realidad)
    es_rechazo(m.aplicar("2027-08-01T10:00:00", aniversario=SEP, fecha_aviso_inquilino=AGO,
                         indice_porcentaje=D("2.4")), "REVISION_CON_COBROS_EN_HORIZONTE")
    assert huella(m.owner) == antes
