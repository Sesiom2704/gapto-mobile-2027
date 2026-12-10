# ============================================================
# GAPTO MOBILE 2027
# Fichero: mutantes_a4_i2.py
# Ruta: scripts/dev/mutantes_a4_i2.py
# Descripcion: Arnes de mutantes de la I2 de la op 8 (ENMIENDA_CONTRATO_OP8_ITERACION2 v0.4 §3, §4.1-§4.4; mandato
#   0912L §A4.3). Motor copiado de mutantes_t5_op8_hmap01.py 0.1.2 (journal DURABLE con fsync antes de mutar;
#   restauracion verificada por SHA-256; MUERTO solo si falla uno de SUS discriminantes, declarados por prefijo del
#   nombre del test, sin fallo de compilacion o de carga). Discriminantes en mobile/__tests__/a4_i2_fianza.test.tsx.
#   Uso: python -u scripts/dev/mutantes_a4_i2.py [--solo ID,ID] [--salida fichero] [--salidas-dir dir]
#   No ejecutar en paralelo con otro arnes sobre el mismo arbol.
# Version: 0.1.0 (F06 0912L tanda A · A4 · I2, rama ta-a4-fianzas)
# ============================================================

from __future__ import annotations

import hashlib
import json
import os
import pathlib
import re
import subprocess
import sys

RAIZ = pathlib.Path(__file__).resolve().parents[2]
MOBILE = RAIZ / "mobile"
JOURNAL = RAIZ / ".mutantes_a4_i2.journal.json"
TEST = "__tests__/a4_i2_fianza.test.tsx"
C = "mobile/src/state/colaAccionRapida.ts"
D = "mobile/src/domain/fianza.ts"
F = "mobile/src/screens/FianzaScreen.tsx"
NL = chr(10)

# (id, descripcion, [(fichero, texto exacto, sustituto)], discriminantes (prefijo del nombre del test))
MUTANTES = [
    ("M-I2-01", "plazo > 0 en la particion de fianzas",
     [(C, "bloqueante: true, plazoMs: 0 };", "bloqueante: true, plazoMs: 5000 };")], ["I2 §4.1", "Ficha:"]),
    ("M-I2-02", "el plazo se lee con || (un 0 explicito cae a 5 s)",
     [(C, "    return this.config?.plazoMs ?? PLAZO_DESHACER_MS;", "    return this.config?.plazoMs || PLAZO_DESHACER_MS;")],
     ["I2 §4.1", "Ficha:"]),
    ("M-I2-03", "POST antes de ENVIADA durable (la escritura no se espera)",
     [(C, "      if (!(await this.persistir())) {" + NL + "        i.envios -= 1;" + NL
       + "        return this.inmediata ? this.trasFalloDelAlmacen(i, id) : this.noEnviada(i);" + NL + "      }" + NL,
       "      void this.persistir();" + NL)],
     ["I2 §4.1: reserva", "Barreras", "T6"]),
    ("M-I2-04", "escritura durable (EN_PLAZO) antes de leer la identidad y de PENDIENTE",
     [(C, "        estado: 'PENDIENTE_DE_ENVIO', envios: 0, intentos: 0, pregunta: false, mensaje: null," + NL + "      };" + NL
       + "      this.lista.set(n.clave, i);" + NL + "      this.notificar();" + NL,
       "        estado: 'EN_PLAZO', envios: 0, intentos: 0, pregunta: false, mensaje: null," + NL + "      };" + NL
       + "      this.lista.set(n.clave, i);" + NL + "      this.cambio();" + NL)],
     ["I2 §4.1: reserva"]),
    ("M-I2-05", "Descartar ofrecido en un resultado desconocido (ENVIADA)",
     [(D, "    descartar: nuncaEnviada && (i.estado === 'NO_ENVIADA' || pregunta),",
       "    descartar: i.estado === 'RESULTADO_DESCONOCIDO' || (nuncaEnviada && (i.estado === 'NO_ENVIADA' || pregunta)),")],
     ["T6 → T2"]),
    ("M-I2-06", "T6: ENVIADA releida se trata como pregunta descartable",
     [(C, "      i.estado = 'RESULTADO_DESCONOCIDO'; // T2: pudo salir; nunca descartable; sin reenvío en esta ejecución" + NL
       + "      i.envios = Math.max(i.envios, 1);" + NL + "      i.dudoso = true;" + NL + "      i.pregunta = false;" + NL,
       "      this.aPregunta(i);" + NL)],
     ["T6 → T2"]),
    ("M-I2-07", "«Enviar» de la pregunta con otro UUID",
     [(C, "    if (this.inmediata) return void this.enviar(clave); // I2: misma intención y payload, sin cuenta atrás",
       "    if (this.inmediata) { i.intencionId = `${i.intencionId}-2`; return void this.enviar(clave); }")],
     ["T1"]),
    ("M-I2-08", "autoenvio al restaurar (PENDIENTE pasa a ENVIADA y se reconcilia)",
     [(C, "this.aPregunta(g); // I2 T0b/T1: nunca sale sola", "g.estado = 'ENVIADA';")],
     ["T0b", "EN_PLAZO heredada", "«✕»", "T1"]),
    ("M-I2-09", "la «✕» descarta",
     [(F, "            onPress={() => setPospuestas((l) => [...l, k])} /> : null}",
       "            onPress={() => p.cola.descartar(k)} /> : null}")], ["«✕»"]),
    ("M-I2-10", "la «✕» envia",
     [(F, "            onPress={() => setPospuestas((l) => [...l, k])} /> : null}",
       "            onPress={() => p.cola.enviarTrasAusencia(k)} /> : null}")], ["«✕»"]),
    ("M-I2-11", "aviso de confirmacion presente",
     [(D, "      return null; // I2-D9: ningún aviso de confirmación; la operación ya se ve en la ficha",
       "      return i.mensaje ?? i.textos.confirmada;")], ["I2-D9", "Ficha:"]),
    ("M-I2-12", "T6/T0a: fallo de PENDIENTE sin relectura (NO_ENVIADA inferida)",
     [(C, "      if (!(await this.persistir())) return this.inmediata ? this.trasFalloDelAlmacen(i, id) : this.noEnviada(i);",
       "      if (!(await this.persistir())) return this.noEnviada(i);")], ["T0a", "T0b"]),
    ("M-I2-13", "T9: una CONFIRMADA no reserva la clave en la cola",
     [(C, "    if (this.inmediata && previa?.estado === 'CONFIRMADA') return false; // I2 T9: reservada hasta que la ficha la refleje (`cerrar`)" + NL, "")],
     ["T9", "GET de refresco"]),
    ("M-I2-14", "T9: la ficha no reserva la ruta mientras falla la relectura",
     [(F, "    return refresco?.ruta === ruta || (!!i &&", "    return (!!i &&")], ["GET de refresco"]),
    ("M-I2-15", "«Cancelar» sale sin el panel de descarte",
     [(F, "onPress={() => salida.salir(() => setForm(null))} />", "onPress={() => setForm(null)} />")], ["I2-D10"]),
    ("M-I2-16", "«Atrás» sale sin el panel de descarte",
     [(F, "onPress: () => salida.salir(p.onAtras) }", "onPress: p.onAtras }")], ["I2-D10"]),
    ("M-I2-17", "atajo preseleccionado",
     [(F, "seleccionada={tercero === a.terceroId} onPress={() => setTercero(a.terceroId)} />",
       "seleccionada={tercero === a.terceroId || (tercero === null && atajos[0] === a)} onPress={() => setTercero(a.terceroId)} />")],
     ["Atajos en la ficha"]),
    ("M-I2-18", "atajos sin vigencia en la fecha de la operacion",
     [(D, "    if (!(p.vigente_desde <= fechaIso && (p.vigente_hasta === null || fechaIso <= p.vigente_hasta))) continue;" + NL, "")],
     ["Atajos"]),
    ("M-I2-19", "chips de cuenta con el texto anterior",
     [(D, "(ruta === 'FIANZA_D' ? 'Pagado con' : 'Cobrado en')", "(ruta === 'FIANZA_D' ? 'Pagado con' : 'Recibido en')")],
     ["I2-D3", "Atajos en la ficha"]),
    ("M-I2-20", "T7: con la particion ilegible se sigue escribiendo",
     [(C, "    if (this.bloqueante && this.ilegibleDe !== null) return false; // I2 T7: nada sobrescribe lo ilegible" + NL, "")],
     ["T6 → T7"]),
]
INFRA = re.compile(r"SyntaxError|Test suite failed to run|Cannot find module|error TS\d+|is not a function \(it is undefined\)")


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def correr(tests: list[str] | None) -> tuple[int, str]:
    cmd = ["node", str(MOBILE / "node_modules" / "jest" / "bin" / "jest.js"), TEST, "--silent", "--ci"]
    if tests:
        cmd += ["-t", "|".join(re.escape(t) for t in tests)]
    p = subprocess.run(cmd, cwd=MOBILE, capture_output=True)
    return p.returncode, p.stdout.decode("utf-8", "replace") + p.stderr.decode("utf-8", "replace")


def por_discriminante(tests: list[str], salida: str) -> bool:
    fallidos = [f.strip() for f in re.findall(r"●\s+(.+)", salida)]
    return any(f.startswith(t) for f in fallidos for t in tests) and not INFRA.search(salida)


def recuperar_si_pendiente() -> bool:
    if not JOURNAL.exists():
        return False
    j = json.loads(JOURNAL.read_text(encoding="utf-8"))
    for f in j["ficheros"]:
        ruta = RAIZ / f["fichero"]
        ruta.write_bytes(bytes.fromhex(f["original_hex"]))
        if sha(ruta.read_bytes()) != f["sha256"]:
            sys.exit(f"RECUPERACION FALLIDA: identidad no verificada en {f['fichero']}; journal conservado")
    JOURNAL.unlink()
    return True


def anotar(salida: pathlib.Path | None, linea: str) -> None:
    print(linea, flush=True)
    if salida is not None:
        with salida.open("a", encoding="utf-8") as f:
            f.write(linea + "\n")
            f.flush()
            os.fsync(f.fileno())


def main() -> None:
    if recuperar_si_pendiente():
        sys.exit("Habia un mutante pendiente: restaurado y verificado. Resultado NO-PASS; relanzar.")
    solo = set(sys.argv[sys.argv.index("--solo") + 1].split(",")) if "--solo" in sys.argv else None
    salida = pathlib.Path(sys.argv[sys.argv.index("--salida") + 1]) if "--salida" in sys.argv else None
    dir_s = pathlib.Path(sys.argv[sys.argv.index("--salidas-dir") + 1]) if "--salidas-dir" in sys.argv else None
    elegidos = [m for m in MUTANTES if solo is None or m[0] in solo]
    rc, out = correr(None)
    if rc != 0:
        sys.exit("PREFLIGHT ROJO: no se muta nada.\n" + out[-3000:])
    anotar(salida, "PREFLIGHT VERDE (fichero completo)")
    veredictos = []
    for mid, desc, cambios, tests in elegidos:
        ficheros = sorted({c[0] for c in cambios})
        originales = {f: (RAIZ / f).read_bytes() for f in ficheros}
        textos = {f: b.decode("utf-8") for f, b in originales.items()}
        if any(textos[f].count(a) != 1 for f, a, _ in cambios):
            v = (mid, "NO_CLASIFICABLE", "transformacion no aplicable", desc)
            veredictos.append(v)
            anotar(salida, " | ".join(v))
            continue
        for f, a, z in cambios:
            textos[f] = textos[f].replace(a, z)
        with open(JOURNAL, "w", encoding="utf-8") as fj:   # journal DURABLE antes de mutar
            fj.write(json.dumps({"mutante": mid, "ficheros": [
                {"fichero": f, "original_hex": originales[f].hex(), "sha256": sha(originales[f])} for f in ficheros]}))
            fj.flush()
            os.fsync(fj.fileno())
        resultado = "NO_CLASIFICABLE"
        try:
            for f in ficheros:
                (RAIZ / f).write_bytes(textos[f].encode("utf-8"))
            rc, out = correr(tests)
            resultado = "VIVO" if rc == 0 else ("MUERTO" if por_discriminante(tests, out) else "MUERTE_NO_DISCRIMINANTE")
            if dir_s is not None:
                (dir_s / f"{mid}.txt").write_text(out, encoding="utf-8")
        finally:
            ok = True
            for f in ficheros:
                (RAIZ / f).write_bytes(originales[f])
                ok = ok and sha((RAIZ / f).read_bytes()) == sha(originales[f])
            if ok:
                JOURNAL.unlink(missing_ok=True)
        if not ok:
            anotar(salida, f"{mid} | RESTAURACION_NO_VERIFICADA | journal conservado | ABORTO")
            sys.exit(f"RESTAURACION NO VERIFICADA en {mid}: journal conservado en {JOURNAL}")
        v = (mid, resultado, ",".join(tests), desc)
        veredictos.append(v)
        anotar(salida, " | ".join(v))
    muertos = sum(1 for v in veredictos if v[1] == "MUERTO")
    anotar(salida, f"RESUMEN {muertos} muertos por su discriminante / {len(veredictos)}")
    sys.exit(0 if muertos == len(veredictos) else 1)


if __name__ == "__main__":
    main()
