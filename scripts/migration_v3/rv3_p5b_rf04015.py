# ============================================================
# GAPTO MOBILE 2027
# Fichero: rv3_p5b_rf04015.py
# Ruta: scripts/migration_v3/rv3_p5b_rf04015.py
# Descripcion: RV3 / P5b (contrato RV3 §13, D-D). Auditoria ESTATICA de R-F04-015 sobre el dataset P5, antes de
#              cualquier carga material: por cada entidad importada, referencias RESTRICT que impiden que un DELETE
#              de gapto.entidades la destruya por CASCADE (7 subtipos). Clasificacion:
#                PROTEGIDA     = al menos un protector que gapto_runtime NO puede borrar (sin privilegio DELETE);
#                NO_PROTEGIDA  = solo protectores que runtime puede borrar, o ninguno;
#                INDETERMINADA = falta evidencia (entidad sin tipo conocido).
#              Ademas informa la EVASION POR UPDATE: protector cuya columna FK runtime puede reapuntar (UPDATE),
#              lo que permitiria vaciar la entidad y borrarla en varios pasos. No se crean vinculos para proteger.
#              El mapa FK/ACL de 0330 se declara aqui y un test lo contrasta con el catalogo fisico (deriva = fallo).
#              P9 confirmara las PROTEGIDAS con DELETE real bajo gapto_runtime en ROLLBACK (esperado 23503).
# Version: 0.2.3 (historial completo mas abajo; 0.2.3 = head 0356, 1217o R6-0356; repetida arriba por la regla R07 del gate)
# Versión: 0.1.0
# Versión: 0.1.1  -- F06-01 B0 (F06-D002): RUNTIME_SIN_DELETE_POR_HEAD y RUNTIME_UPDATE_FK_POR_HEAD
#     declaran el head 0351 (tres protectoras durables mas). auditar() no cambia.
# Versión: 0.2.0  -- F06-01 B0 v0.3 (dictamen B0 implementacion PB0I-03, AJ-B0I-05; deuda R-RV3-016):
#     auditar(ds, *, head) exige el head de forma EXPLICITA (sin default): una ejecucion destinada a 0351 ya no
#     puede clasificar en silencio con el mapa de 0330. head='0330' reproduce exactamente el comportamiento
#     historico (0330..0350); head='0351' usa los mapas declarados de 0351; otro head -> ValueError. La salida
#     declara 'head_auditoria'. CLI: --head obligatorio.
# Versión: 0.2.1  -- 1217e T3-R2 (CANDIDATO N1, sirve a F06-93; no se integra): mapas declarados para 0352 y
#     0353 (ENV-DEV autorizado = 0353), iguales a los de 0351. Derivacion: 0352 y 0353 no tocan privilegios ni FK
#     (cabeceras "No toca privilegios" / "ni FK ... ni GRANT"; postchecks con la matriz de runtime 80/74/68/41 de
#     0351; run_clean_room: CONTRATO_0352 = CONTRATO_0353 = CONTRATO_0351 y h7_grants identica). auditar() no cambia.
# Versión: 0.2.3  -- 1217o R6-0356 [F06-93] (decision 17o, T-17N-01 opcion a; CANDIDATO N1, no se integra): mapa declarado tambien para 0356 (ENV-DEV autorizado = 0356),
#     igual que el de 0351. Derivacion: 0356 solo crea una funcion y tres triggers ordinarios y reemplaza el despachador de G2; sin
#     GRANT/REVOKE ni FK (test_rv3_049); run_clean_room: CONTRATO_0356 = CONTRATO_0355 con funciones 35 y triggers 68 y h7_grants identica.
# Versión: 0.2.2  -- 1217n R6-0355 [F06-93] (decision 17n; CANDIDATO N1, no se integra): mapas declarados tambien para 0354 y
#     0355 (ENV-DEV autorizado = 0355), iguales a los de 0351. Derivacion: 0354 solo crea seis funciones y siete triggers y 0355
#     solo sustituye la CHECK ck_contrato_participantes__rol; ninguna tiene GRANT/REVOKE ni FK (test_rv3_048); run_clean_room:
#     CONTRATO_0354 = CONTRATO_0355 con los mismos runtime_* y foreign_keys que 0351, y h7_grants identica.
# ============================================================
from __future__ import annotations

import collections

# Subtipos de gapto.entidades con FK ON DELETE CASCADE (0330)
SUBTIPO_POR_TIPO = {"FINANCIACION": "financiaciones", "DERECHO_OBLIGACION": "derechos_obligaciones_financieras",
                    "INVERSION": "inversiones", "PROPIEDAD": "propiedades", "CONTRATO": "contratos",
                    "CONTEXTO": "contextos", "SERVICIO": "servicios"}
POSICIONES_FINANCIERAS = {"FINANCIACION", "DERECHO_OBLIGACION", "INVERSION"}
# Referencias RESTRICT hacia entidades(id): tabla -> columnas (0330)
RESTRICT_ENTIDAD = {
    "cierre_posiciones_entidad": ("entidad_id",), "documento_vinculos": ("entidad_id",),
    "entidad_participaciones": ("entidad_id",), "entidad_relaciones": ("entidad_origen_id", "entidad_destino_id"),
    "hecho_entidades": ("entidad_id",), "inversion_asignaciones_efecto": ("inversion_entidad_id",),
    "plantillas_registro": ("entidad_id",), "preferencias_registro": ("entidad_id",),
    "presupuesto_linea_alcances": ("entidad_id",), "previsiones": ("entidad_id",),
    "reglas_financieras": ("entidad_origen_id",)}
# Referencias RESTRICT hacia cada subtipo (bloquean la cascada): subtipo -> {tabla: columnas} (0330)
RESTRICT_SUBTIPO = {
    "contratos": {"contrato_participantes": ("contrato_entidad_id",),
                  "contrato_revision_renta_versiones": ("contrato_entidad_id",),
                  "contrato_servicios": ("contrato_entidad_id",)},
    "financiaciones": {"financiacion_condiciones_versiones": ("financiacion_entidad_id",),
                       "financiacion_cuotas": ("financiacion_entidad_id",)},
    "inversiones": {"inversion_asignaciones_efecto": ("inversion_entidad_id",),
                    "inversion_objetivos_versiones": ("inversion_entidad_id",),
                    "inversion_valoraciones": ("inversion_entidad_id",),
                    "inversiones": ("inversion_padre_entidad_id",)},
    "propiedades": {"contratos": ("propiedad_entidad_id",), "propiedad_servicios": ("propiedad_entidad_id",),
                    "propiedad_valoraciones": ("propiedad_entidad_id",)},
    "servicios": {"contrato_servicios": ("servicio_entidad_id",), "propiedad_servicios": ("servicio_entidad_id",)},
    "contextos": {}, "derechos_obligaciones_financieras": {}}
# gapto_runtime: tablas protectoras SIN privilegio DELETE en 0330
RUNTIME_SIN_DELETE = {"cierre_posiciones_entidad", "entidad_participaciones", "contrato_participantes",
                      "contrato_revision_renta_versiones", "financiacion_condiciones_versiones", "financiacion_cuotas",
                      "inversion_objetivos_versiones", "inversion_valoraciones", "inversiones", "contratos",
                      "propiedad_valoraciones"}
# gapto_runtime: columnas FK protectoras que el PRIVILEGIO permite reapuntar por UPDATE (0330, has_column_privilege).
# Solo cierre_posiciones_entidad (append-only) no es reapuntable. Si un trigger lo impide en la practica lo decide P9.
RUNTIME_UPDATE_FK = {("contrato_participantes", "contrato_entidad_id"),
                     ("contrato_revision_renta_versiones", "contrato_entidad_id"),
                     ("contratos", "propiedad_entidad_id"), ("entidad_participaciones", "entidad_id"),
                     ("financiacion_condiciones_versiones", "financiacion_entidad_id"),
                     ("financiacion_cuotas", "financiacion_entidad_id"),
                     ("inversion_objetivos_versiones", "inversion_entidad_id"),
                     ("inversion_valoraciones", "inversion_entidad_id"), ("inversiones", "inversion_padre_entidad_id"),
                     ("propiedad_valoraciones", "propiedad_entidad_id")}
# F06-D002 / 0351 (PB0-09 opcion B): contrato_servicios, propiedad_servicios y entidad_relaciones pierden el
# DELETE de runtime y pasan a protectoras durables; su UPDATE de FK no cambia. Mapas DECLARADOS por head, conjunto
# finito. Desde 0.2.0 auditar() recibe el head obligatorio y usa el mapa de ESE head (PB0I-03): el de 0330
# conserva la clasificacion historica; el de 0351 es una declaracion fisica, no una certificacion funcional de la
# auditoria RV3 sobre 0351 (deuda R-RV3-016, receptor RV3/MANT).
_NUEVAS_SIN_DELETE_0351 = {"contrato_servicios", "propiedad_servicios", "entidad_relaciones"}
RUNTIME_SIN_DELETE_POR_HEAD = {"0330": RUNTIME_SIN_DELETE, "0351": RUNTIME_SIN_DELETE | _NUEVAS_SIN_DELETE_0351}
RUNTIME_UPDATE_FK_POR_HEAD = {
    "0330": RUNTIME_UPDATE_FK,
    "0351": RUNTIME_UPDATE_FK | {("contrato_servicios", "contrato_entidad_id"),
                                 ("contrato_servicios", "servicio_entidad_id"),
                                 ("propiedad_servicios", "propiedad_entidad_id"),
                                 ("propiedad_servicios", "servicio_entidad_id"),
                                 ("entidad_relaciones", "entidad_origen_id"),
                                 ("entidad_relaciones", "entidad_destino_id")},
}
# 1217e T3-R2: 0352 y 0353 no cambian ACL ni FK de las protectoras -> mismos mapas que 0351 (declarados, no alias).
# 1217n R6-0355: 0354 (seis funciones y siete triggers) y 0355 (sustituye una CHECK) tampoco (sin GRANT/REVOKE ni FK).
# 1217o R6-0356: 0356 (una funcion, tres triggers ordinarios y un despachador reemplazado) tampoco.
for _h in ("0352", "0353", "0354", "0355", "0356"):
    RUNTIME_SIN_DELETE_POR_HEAD[_h] = set(RUNTIME_SIN_DELETE_POR_HEAD["0351"])
    RUNTIME_UPDATE_FK_POR_HEAD[_h] = set(RUNTIME_UPDATE_FK_POR_HEAD["0351"])
del _h


def auditar(ds, *, head: str) -> dict:
    """Clasificacion R-F04-015 del dataset con los mapas FK/ACL DECLARADOS para `head` (obligatorio, PB0I-03)."""
    if head not in RUNTIME_SIN_DELETE_POR_HEAD or head not in RUNTIME_UPDATE_FK_POR_HEAD:
        raise ValueError(f"head {head!r} sin mapa P5b declarado; declarados: {sorted(RUNTIME_SIN_DELETE_POR_HEAD)}")
    sin_delete = RUNTIME_SIN_DELETE_POR_HEAD[head]
    update_fk = RUNTIME_UPDATE_FK_POR_HEAD[head]
    F = ds.filas
    prot = collections.defaultdict(list)  # entidad -> [(tabla, columna, via)]
    for t, cols in RESTRICT_ENTIDAD.items():
        for r in F.get(t, {}).values():
            for c in cols:
                if r.get(c):
                    prot[r[c]].append((t, c, "entidad"))
    for st, m in RESTRICT_SUBTIPO.items():
        for t, cols in m.items():
            for r in F.get(t, {}).values():
                for c in cols:
                    if r.get(c):
                        prot[r[c]].append((t, c, st))
    filas, resumen = [], collections.Counter()
    for e in sorted(F["entidades"].values(), key=lambda x: (x["tipo_entidad"], x["id"])):
        tipo = e["tipo_entidad"]
        ps = prot.get(e["id"], [])
        durables = sorted({(t, c) for t, c, _ in ps if t in sin_delete})
        if tipo not in SUBTIPO_POR_TIPO:
            clase = "INDETERMINADA"
        else:
            clase = "PROTEGIDA" if durables else "NO_PROTEGIDA"
        evadible = bool(durables) and all((t, c) in update_fk for t, c in durables)
        fila = {"entidad_id": e["id"], "tipo": tipo, "nombre": e.get("nombre"),
                "financiera": tipo in POSICIONES_FINANCIERAS, "clase": clase,
                "protectores": dict(collections.Counter(t for t, _, _ in ps)),
                "protectores_durables": [f"{t}.{c}" for t, c in durables],
                "evadible_por_update": evadible}
        filas.append(fila)
        resumen[(tipo, clase, evadible)] += 1
    fin = [f for f in filas if f["financiera"]]
    bloquea = [f["entidad_id"] for f in fin if f["clase"] != "PROTEGIDA"]
    return {"head_auditoria": head, "entidades": len(filas), "financieras": len(fin),
            "resumen": {f"{t}|{c}|{'evadible' if ev else 'no_evadible'}": n for (t, c, ev), n in sorted(resumen.items())},
            "financieras_no_protegidas": bloquea,
            "financieras_evadibles_por_update": [f["entidad_id"] for f in fin if f["evadible_por_update"]],
            "no_financieras_no_protegidas_R_RV3_003": [f["entidad_id"] for f in filas
                                                      if not f["financiera"] and f["clase"] != "PROTEGIDA"],
            "veredicto": "BLOQUEA_CARGA" if bloquea else "SIN_BLOQUEO_POR_DELETE_DIRECTO",
            "detalle": filas}


def main(argv=None) -> int:
    import argparse
    import importlib.util
    import json
    import sys
    from pathlib import Path
    ap = argparse.ArgumentParser(description="RV3 P5b: auditoria estatica R-F04-015 sobre el dataset P5")
    ap.add_argument("--run06", required=True, type=Path)
    ap.add_argument("--decisiones-propietario", required=True, type=Path)
    ap.add_argument("--salida", required=True, type=Path)
    ap.add_argument("--head", required=True, choices=sorted(RUNTIME_SIN_DELETE_POR_HEAD),
                    help="head fisico cuyos mapas FK/ACL aplica la auditoria (PB0I-03: sin default)")
    a = ap.parse_args(argv)
    spec = importlib.util.spec_from_file_location("rv3_p5_transformacion",
                                                  Path(__file__).resolve().parent / "rv3_p5_transformacion.py")
    P5 = importlib.util.module_from_spec(spec)
    sys.modules["rv3_p5_transformacion"] = P5
    spec.loader.exec_module(P5)
    b0 = P5.fu.cargar_b0(a.run06)
    ds = P5.transformar(b0, P5.fu.p1.sha256_fichero(a.run06), modo_lab=False,
                        decisiones=P5.cargar_decisiones(a.decisiones_propietario))
    r = auditar(ds, head=a.head)
    a.salida.mkdir(parents=True, exist_ok=True)
    (a.salida / "rv3_p5b_rf04015.json").write_text(
        json.dumps({"p5_version": P5.VERSION, "hash_dataset": ds.hash(), **r}, ensure_ascii=False, indent=1),
        encoding="utf-8")
    for k, n in r["resumen"].items():
        print(f"{n:4d}  {k}")
    print("veredicto:", r["veredicto"], "| financieras evadibles por UPDATE:", len(r["financieras_evadibles_por_update"]))
    return 0 if r["veredicto"] != "BLOQUEA_CARGA" else 1


if __name__ == "__main__":
    import sys as _sys
    _sys.exit(main())
