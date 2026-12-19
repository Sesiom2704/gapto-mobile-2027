#!/usr/bin/env python3
# ============================================================
# GAPTO MOBILE 2027
# Fichero: f06_b4_guarda01.py
# Ruta: scripts/mutantes/f06_b4_guarda01.py
# Descripcion: Arnes de mutantes de B4-GUARDA-01 (F06 1219 B4-GUARDA-01 [F06-27]; contrato B4 v0.4 §2, §2.5; diseno
#   DISENO_B4-GUARDA-01_Y_MUTANTES_M-B4-G v0.1). Mutantes M-B4-G1..G8 del contrato (G1 en su forma de la tarjeta T-G-04 b:
#   se mutan juntas la comprobacion de `lanzar` y la de `encolar`; G1a y G1b son cada una por separado; G4a/G4b, una por
#   direccion) y G9..G13 (G10 equivalente documentado, no se ejecuta) propios de la implementacion (guarda de ilegible de la historica, reinicio de los conservados al
#   cambiar de identidad, estado 6 en la historica, guarda de escritura y propio invalido en fianzas). Reutiliza el MOTOR de
#   f06_ko_swipe.py (journal durable con bytes originales antes de mutar, restauracion verificada por SHA-256, control sin
#   mutacion, veredictos MUERTO / MUERTO_SIN_CAUSA / MUERTO_POR_OTRO / VIVO / INVALIDO; con un journal de una tirada
#   interrumpida restaura, verifica y ABORTA) con Jest por `node jest.js`, como f06_1217t_b4_s4.py. Discriminantes: Jest
#   mobile/__tests__/b4_guarda01_particion.test.ts. Solo copia local desechable. Un cambio de este arnes es N1 (WM §13.3).
#   Uso (desde la raiz del worktree): PYTHONUTF8=1 python -X utf8 -u scripts/mutantes/f06_b4_guarda01.py --salida C:/DEV/evidencia_1219_b4g/<carpeta>
#   Si se modifica una linea protegida por un mutante, hay que actualizar su texto aqui.
# Version: 0.1.0 (F06 1219 B4-GUARDA-01 [F06-27])
# ============================================================
from __future__ import annotations

import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import f06_ko_swipe as ko  # noqa: E402
import f06_1217t_b4_s4 as s4  # noqa: E402  (aporta el Jest por `node jest.js`; ajusta ko.JOURNAL, que se redefine abajo)

J = "b4_guarda01_particion.test.ts"
COLA = ko.COLA
PART = "mobile/src/state/colaParticion.ts"

G_LANZAR = "    if (!admite(n.ruta, this.tipos)) return false; // GUARDA-01 lanzar: ruta ajena o desconocida, antes de persistir o enviar\n"
G_ENCOLAR = ("    if (!admite(n.ruta, this.tipos)) return false; // GUARDA-01 encolar: defensa en profundidad "
             "(la LR-KS llega aquí sin pasar por `lanzar`)\n")
I_LANZAR = "    if (!this.bloqueante && this.ilegibleDe !== null) return false; // GUARDA-01 ilegible: partición histórica, ILEGIBLE ≠ VACÍO\n"
I_ENCOLAR = "    if (!this.bloqueante && this.ilegibleDe !== null) return false; // GUARDA-01 ilegible encolar\n"
TIPOS = "    return this.config?.tipos ?? (this.bloqueante ? TIPOS_POR_PARTICION.fianzas : TIPOS_POR_PARTICION.historica);\n"
CONSERVA = "    this.conservados = clas.conservados; // GUARDA-01: ajenos y desconocidos, sin estado ni POST; se reescriben literalmente\n"
ESCRIBE = ("      w = this.almacen.escribir(this.claveAlmacen(id), '[' + [...this.conservados, ...vivas.map((i) => JSON.stringify(i))]"
           ".join(',') + ']');\n")

ko.JOURNAL = pathlib.Path("C:/DEV/evidencia_1219_b4g/_journal_b4_guarda01.json")
#: M-B4-G10 (quitar el vaciado de `conservados` en `cambiarIdentidad`): VIVO en la tirada 20261219-171347 y EQUIVALENTE por
#: construccion: `adoptar` reasigna SIEMPRE `conservados` al adoptar la identidad nueva, y si no la adopta (almacen ilegible,
#: error de lectura) la identidad queda nula y `escribirAhora` no escribe. Se conserva el vaciado como defensa en profundidad.
ko.NO_EJECUTABLES = {"M-B4-G10": ("EQUIVALENTE_DOCUMENTADO", "adoptar reasigna conservados al adoptar; sin adopcion no hay escritura (VIVO en 20261219-171347)")}
ko.CATALOGO = (
    ko.js("M-B4-G1", "sin la comprobacion de tipo en lanzar NI en encolar (T-G-04 b)", G_LANZAR, "", J,
          ["G-P1a", "G-P1b", "G-P1c"], "Expected", extra=((G_ENCOLAR, ""),)),
    ko.js("M-B4-G1a", "sin la comprobacion de tipo en lanzar (PAGO_CUOTA llega a la LR-KS en la otra particion)", G_LANZAR, "", J,
          ["G-P1b"], "Expected: false"),
    ko.js("M-B4-G1b", "sin la comprobacion de tipo en encolar (la lista cambia con la LR-KS en vuelo)", G_ENCOLAR, "", J,
          ["G-P1c"], "Expected"),
    ko.js("M-B4-G2", "restaurar admite los conservados como vivos",
          "    for (const g of guardadas) {\n",
          "    for (const g of [...guardadas, ...clas.conservados.map((t) => JSON.parse(t) as IntencionCola)]) {\n", J,
          ["G-P2"], "Expected"),
    ko.js("M-B4-G3", "restaurar normaliza el almacen al adoptar (borra los registros ajenos)", CONSERVA,
          CONSERVA + "    await this.almacen.escribir(this.claveAlmacen(id), JSON.stringify(clas.propios)); // M-G3\n", J,
          ["G-P3"], "Expected"),
    ko.js("M-B4-G4a", "la comprobacion solo en una direccion: la historica admite tambien FIANZA_*", TIPOS,
          "    return this.config?.tipos ?? (this.bloqueante ? TIPOS_POR_PARTICION.fianzas : "
          "[...TIPOS_POR_PARTICION.historica, ...TIPOS_POR_PARTICION.fianzas]);\n", J, ["G-P1a", "G-P2"], "Expected"),
    ko.js("M-B4-G4b", "la comprobacion solo en una direccion: fianzas admite tambien las rutas historicas",
          "export const CONFIG_FIANZA: ConfigCola = { prefijo: CLAVE_ALMACEN_FIANZA, bloqueante: true, tipos: TIPOS_POR_PARTICION.fianzas };\n",
          "export const CONFIG_FIANZA: ConfigCola = { prefijo: CLAVE_ALMACEN_FIANZA, bloqueante: true, "
          "tipos: [...TIPOS_POR_PARTICION.fianzas, ...TIPOS_POR_PARTICION.historica] };\n", J, ["G-P1a", "G-P2"], "Expected"),
    ko.js("M-B4-G5", "persistir sobrescribe los registros no cargados", ESCRIBE,
          "      w = this.almacen.escribir(this.claveAlmacen(id), '[' + [...vivas.map((i) => JSON.stringify(i))].join(',') + ']');\n",
          J, ["G-P4"], "Expected"),
    ko.js("M-B4-G6", "la particion de fianzas vuelve a bloquear todo por un registro ajeno",
          "    conservados.push(JSON.stringify(x));\n",
          "    if (opciones.estricta) return { estado: 5, propios: [], conservados: [] };\n    conservados.push(JSON.stringify(x));\n",
          J, ["G-P2", "G-P4"], "Expected", fichero=PART),
    ko.js("M-B4-G7", "JSON invalido = lista vacia y almacen sobrescribible (STOP-T5-01)",
          "  } catch {\n    return { estado: 4, propios: [], conservados: [] };\n",
          "  } catch {\n    return { estado: 2, propios: [], conservados: [] };\n", J, ["G-P5"], "Expected", fichero=PART),
    ko.js("M-B4-G8", "sin la comprobacion de forma canonica",
          "  if (!Array.isArray(valor) || JSON.stringify(valor) !== texto) return { estado: 5, propios: [], conservados: [] };\n",
          "  if (!Array.isArray(valor)) return { estado: 5, propios: [], conservados: [] };\n", J, ["G-P5"], "Expected",
          fichero=PART),
    ko.js("M-B4-G9", "la historica no comprueba el almacen ilegible ni en lanzar ni en encolar (ILEGIBLE = VACIO)", I_LANZAR, "", J,
          ["G-P5"], "Expected", extra=((I_ENCOLAR, ""),)),
    ko.js("M-B4-G11", "estado 6 (error de lectura) no marca la historica ilegible",
          "      this.marcarIlegible(id); // GUARDA-01 estado 6: error de lectura, partición no acreditable (antes solo la de fianzas)\n",
          "      if (this.bloqueante) this.marcarIlegible(id);\n", J, ["G-P5"], "Expected"),
    ko.js("M-B4-G12", "escribirAhora sin la guarda de particion ilegible (defensa en profundidad)",
          "    if (this.ilegibleDe !== null) return false; // GUARDA-01: partición ilegible, nunca se escribe\n", "", J,
          ["G-P5c"], "Expected"),
    ko.js("M-B4-G13", "un propio con estructura invalida en fianzas deja de marcar la particion (PE-V023-03)",
          "      if (opciones.estricta) return { estado: 5, propios: [], conservados: [] };\n    }\n    // Ajeno",
          "    }\n    // Ajeno", J, ["G-P7"], "Expected", fichero=PART),
)

if __name__ == "__main__":
    sys.exit(ko.main())
