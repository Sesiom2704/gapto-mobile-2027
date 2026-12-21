// ============================================================
// GAPTO MOBILE 2027
// Fichero: GuardarPreferencia.tsx
// Ruta: mobile/src/components/GuardarPreferencia.tsx
// Descripción: «Guardar como preferencia» en la pantalla de éxito de «Nuevo gasto» (F05-02 B2; F05-D026 §41.3, AJ-P02-05; lámina SET-PREF / REG-PREF v0.1 R05–R07, D-PREF-05/06). Escritura INDEPENDIENTE y posterior al hecho: el hecho nunca se ve afectado. Tarjeta «¿Recordarlo para <categoría>?» con una casilla por campo (marcada si el valor final difiere de lo propuesto). Al guardar se relee la lista y se decide: sin preferencia de la categoría → alta con el UUID generado al abrir la tarjeta (el reintento usa el MISMO); con preferencia que no contradice → edición con el ESTADO COMPLETO (E05); si contradice (o el servidor responde PREFERENCIA_EMPATE_CONTRADICTORIO) → hoja R07 «Sustituir / Mantener»; VERSION_DESFASADA → se recarga y se vuelve a preguntar. Fallo → aviso R06 con «Reintentar»; éxito → «Preferencia guardada». Ninguna escritura sin acción del usuario.
// Versión: 0.1.0 (F05-02 B2)
// Versión: 0.2.0 (F05-03/F05-04 J2 §1.5; F05 §46.5 E3): la preferencia de la categoría lleva el tipo GASTO que informa la lista (`tipos.GASTO`).
// Versión: 0.3.0 (F05-03/F05-04 J2 §2.4; lámina REG-DYN N01): con `ambitos` (registro por tipo) la tarjeta pregunta «¿Recordarlo para la próxima vez?» y ofrece «Para <tercero>» / «Para <categoría>» (uno solo: nunca ambos); la preferencia lleva el tipo del registro (GASTO o INGRESO) y la clave del ámbito elegido. En ingresos, «Cobrado en». Sin `ambitos`, el comportamiento de F05-02 no cambia.
// Versión: 0.3.1 (F06-M1 Tokens, V1 con anillo (F06-D003; dictamen PT-01..PT-12 del 2026-11-05)): el texto y los iconos con significado usan los tokens de rol (`accentText`, `criticalText`, `positiveText`, `warningText`); los rellenos semánticos siguen solo como relleno, borde o fondo.
// Versión: 0.4.0 (F06 T1 UX-1 · M-04, TR1-05): la tarjeta lee la lista de GET /v1/preferencias al abrirse (solo lectura) y, si la preferencia de la clave elegida ya tiene esos valores (`yaRecordado`), muestra «✓ Recordado» en vez de preguntar; sin lista se pregunta como siempre. La escritura (plan, cuerpos de alta y edición) no cambia.
// Versión: 0.4.1 (ADENDA_13 C; AJ-SET-APA-04): `tipo`/`importe`/`escalarTexto` se leen con useEscala() (escala del proveedor, no global); migración mecánica, sin cambio de tamaños.
// Versión: 0.5.0 (F06 T6 · S5 N1, «Ambos» al recordar; dictamen 1 Q2/A3, DF-10/13; enmienda REG-DYN N01): con dos ámbitos y el cliente con `preferenciasAmbos`, el segmentado ofrece «Ambos». Se planifica cada ámbito con la regla de siempre; si alguno cambia una preferencia existente se pide confirmación (`pref-conflicto-ambos`); las operaciones viajan en UNA llamada atómica (POST /v1/preferencias/ambos). «Guardada para A y B» solo con OK; el rechazo dice qué ámbitos y campos chocan y que no se guardó ninguna (`pref-rechazo-ambos`). «Para uno» no cambia.
// Versión: 0.6.0 (F06 0912D · integ-tren-b, mandato 190381b7…): integra t6-ux-agil (S4–S7-A y fila 76) con la pila ya integrada (S1–S3, apariencia, escala, N3 D3–D5) y M3; historiales unidos, sin otro cambio que la unión.
// Versión: 0.6.1 (F06 1220 UI3 · MOCK2, decisión 17as, regla 17ao): el selector de ámbito en lista vertical (`Segmentado vertical`).
// Versión: 0.6.2 (F06 1220 PREF, decisión 17ba, revoca MOCK2 T2 de 17ao): el selector de ámbito deja de usar `vertical`; vuelve a `Segmentado` con la regla de fila.
// Versión: 0.7.0 (F06 1221 BOTON-A · decisiones 17bn y 17bo): los selectores de opciones de formulario usan el botón de opción A (`OpcionesBotonA`/`OpcionBotonA`); etiquetas «parcial» solo con color donde aplica.
// ============================================================

import React, { useEffect, useRef, useState } from 'react';
import { Pressable, StyleSheet, Text, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import type { ClienteApi, ConflictoAmbos, CuentaPago, ListaPreferencias, OperacionAmbos, Respuesta, ResultadoComandoPreferencia } from '../api/cliente';
import { AmbitoRecordable, Casillas, PlanGuardado, planificarGuardadoClave, siNo, ValoresFinales, yaRecordado } from '../domain/preferencias';
import { useEscala, useTema } from '../theme/tema';
import { espacio, radio, TACTIL_MIN } from '../theme/tokens';
import { BotonPrimario, Velo } from './Basicos';
import { OpcionesBotonA } from './OpcionesBotonA';
import { BotonSecundario } from './SelectorCategorias';

type Conflicto = Extract<PlanGuardado, { tipo: 'CONFLICTO' }>;

type Fase = { f: 'EDITANDO' } | { f: 'GUARDANDO' } | { f: 'ERROR' } | { f: 'CONFLICTO'; plan: Conflicto } | { f: 'GUARDADA' }
  // F06 T6 · S5 («Ambos»): confirmar la sustitución en uno o los dos ámbitos, o el rechazo atómico (no se guardó ninguna).
  | { f: 'CONFLICTO_AMBOS'; nombres: string[] } | { f: 'RECHAZO_AMBOS'; texto: string };

/** «Ambos» se rechazó entero: qué ámbito choca y en qué campo (nunca dice que se guardó). */
export function textoRechazoAmbos(conflictos: ConflictoAmbos[], ambitos: AmbitoRecordable[]): string {
  const partes = conflictos.map((x) => {
    const nombre = ambitos.find((a) => a.clave === x.ambito)?.nombre ?? (x.ambito === 'TERCERO' ? 'el tercero' : 'la categoría');
    const campos = x.campos.map((k) => (k === 'cuenta_default_id' ? 'la cuenta' : k === 'presupuestable_default' ? 'el presupuesto' : 'los datos'));
    return `para ${nombre}${campos.length ? ` (${[...new Set(campos)].join(' y ')})` : ''}`;
  });
  return `No se ha guardado ninguna de las dos. Hay otra preferencia que propone algo distinto ${partes.join(' y ')}. Revísalas en Ajustes › Preferencias.`;
}

export function GuardarPreferencia(p: {
  cliente: ClienteApi;
  nuevoId: () => string;
  categoriaId: string | null;
  nombre: string;
  finales: ValoresFinales;
  casillas: Casillas;
  cuentas: CuentaPago[] | { cuenta_id: string; nombre: string }[];
  /** F05-04: ámbitos posibles (tercero y/o categoría); se guarda UNO. */
  ambitos?: AmbitoRecordable[];
  tipo?: 'GASTO' | 'INGRESO';
}) {
  const { tipo } = useEscala();
  const { c } = useTema();
  const inset = useSafeAreaInsets();
  // UUID del alta generado al abrir la tarjeta: un reintento reutiliza el MISMO (R06).
  const [idAlta] = useState(() => p.nuevoId());
  // F06 T6 · S5: UUID del alta del segundo ámbito de «Ambos» (el reintento reutiliza los MISMOS).
  const [idAlta2] = useState(() => p.nuevoId());
  const [ambos, setAmbos] = useState(false);
  const ofreceAmbos = !!p.cliente.preferenciasAmbos && !!p.ambitos && p.ambitos.length > 1;
  const [casillas, setCasillas] = useState<Casillas>(p.casillas);
  const [fase, setFase] = useState<Fase>({ f: 'EDITANDO' });
  /** Casillas del intento en curso: «Reintentar» repite exactamente la misma escritura. */
  const intento = useRef<Casillas | null>(null);
  const [ambito, setAmbito] = useState<AmbitoRecordable | null>(p.ambitos?.[0] ?? null);
  const tipoReg = p.tipo ?? 'GASTO';
  const clave = ambito
    ? { categoriaId: ambito.clave === 'CATEGORIA' ? ambito.id : null, terceroId: ambito.clave === 'TERCERO' ? ambito.id : null }
    : { categoriaId: p.categoriaId, terceroId: null };
  const nombre = ambos && p.ambitos ? p.ambitos.map((a) => a.nombre).join(' y ') : ambito ? ambito.nombre : p.nombre;
  const claveDe = (a: AmbitoRecordable) => ({ categoriaId: a.clave === 'CATEGORIA' ? a.id : null, terceroId: a.clave === 'TERCERO' ? a.id : null });
  const verboCuenta = tipoReg === 'INGRESO' ? 'Cobrado en' : 'Pagar con';
  // M-04 (UX-1): la visibilidad se decide con la lista de GET /v1/preferencias (la que ya usa el guardado). Solo
  // lectura: al montar NUNCA se escribe. Sin lista (cargando o error de lectura) se pregunta como siempre.
  const [lista, setLista] = useState<ListaPreferencias | null>(null);
  useEffect(() => {
    let vivo = true;
    (async () => {
      try {
        const l = await p.cliente.listarPreferencias();
        if (vivo && l.tipo === 'OK') setLista(l.datos);
      } catch {
        // sin lista: se pregunta como siempre
      }
    })();
    return () => {
      vivo = false;
    };
  }, []);
  const recordado = fase.f === 'EDITANDO' && lista !== null && (ambos && p.ambitos
    ? p.ambitos.every((a) => yaRecordado(lista.preferencias, claveDe(a), p.finales, p.casillas, lista.tipos[tipoReg]))
    : yaRecordado(lista.preferencias, clave, p.finales, p.casillas, lista.tipos[tipoReg]));

  const nombreCuenta = (id: string | null) => (p.cuentas as { cuenta_id: string; nombre: string }[]).find((x) => x.cuenta_id === id)?.nombre ?? 'una cuenta no disponible';

  const volverAPreguntar = (plan: PlanGuardado) => {
    if (plan.tipo === 'CONFLICTO') return setFase({ f: 'CONFLICTO', plan });
    intento.current = null;
    setFase({ f: 'EDITANDO' });
  };

  const tras = async (r: Respuesta<ResultadoComandoPreferencia>) => {
    if (r.tipo === 'OK') return setFase({ f: 'GUARDADA' });
    if (r.tipo === 'RECHAZADO' && (r.codigo === 'PREFERENCIA_EMPATE_CONTRADICTORIO' || r.codigo === 'VERSION_DESFASADA')) {
      // Cambió mientras tanto: se recarga y se vuelve a preguntar (R07), sin escribir.
      const l = await p.cliente.listarPreferencias();
      if (l.tipo !== 'OK') return setFase({ f: 'ERROR' });
      return volverAPreguntar(planificarGuardadoClave(l.datos.preferencias, clave, p.finales, intento.current ?? casillas, l.datos.tipos[tipoReg]));
    }
    setFase({ f: 'ERROR' });
  };

  /**
   * F06 T6 · S5 («Ambos»; dictamen 1 Q2/A3): planifica cada ámbito con la misma regla que «uno», omite lo que ya está igual,
   * pide confirmación si alguno cambia una preferencia existente y envía las operaciones en UNA llamada atómica. Solo con OK
   * dice que se guardó; ante un rechazo dice qué ámbitos y campos chocan (no se guardó ninguna).
   */
  const guardarAmbos = async (sustituirExistentes = false) => {
    const ambitos = p.ambitos!;
    const elegidas = intento.current ?? casillas;
    intento.current = elegidas;
    setFase({ f: 'GUARDANDO' });
    const l = await p.cliente.listarPreferencias();
    if (l.tipo !== 'OK') return setFase({ f: 'ERROR' });
    const planes = ambitos.map((a, i) => ({ a, id: i === 0 ? idAlta : idAlta2,
      plan: planificarGuardadoClave(l.datos.preferencias, claveDe(a), p.finales, elegidas, l.datos.tipos[tipoReg]) }));
    const enConflicto = planes.filter((x) => x.plan.tipo === 'CONFLICTO');
    if (enConflicto.length > 0 && !sustituirExistentes) return setFase({ f: 'CONFLICTO_AMBOS', nombres: enConflicto.map((x) => x.a.nombre) });
    const operaciones: OperacionAmbos[] = planes.flatMap((x): OperacionAmbos[] => {
      if (x.plan.tipo === 'ALTA') return [{ ambito: x.a.clave, accion: 'ALTA', id: x.id, contenido: x.plan.contenido }];
      // Ya recordado con esos valores (M-04): ese ámbito no se escribe.
      if (x.plan.tipo === 'EDITAR' && yaRecordado(l.datos.preferencias, claveDe(x.a), p.finales, elegidas, l.datos.tipos[tipoReg])) return [];
      if (x.plan.tipo === 'EDITAR' || x.plan.tipo === 'CONFLICTO') {
        return [{ ambito: x.a.clave, accion: 'EDITAR', id: x.plan.existente.id, row_version: x.plan.existente.row_version, contenido: x.plan.contenido }];
      }
      return [];
    });
    if (operaciones.length === 0) return setFase({ f: 'GUARDADA' });
    const r = await p.cliente.preferenciasAmbos!({ operaciones });
    if (r.tipo === 'OK') return setFase({ f: 'GUARDADA' });
    if (r.tipo === 'RECHAZADO') {
      const conflictos = (r.detalle as { conflictos?: ConflictoAmbos[] } | undefined)?.conflictos ?? [];
      return setFase({ f: 'RECHAZO_AMBOS', texto: textoRechazoAmbos(conflictos, ambitos) });
    }
    setFase({ f: 'ERROR' });
  };

  const guardar = async () => {
    if (ambos) return guardarAmbos();
    const elegidas = intento.current ?? casillas;
    intento.current = elegidas;
    setFase({ f: 'GUARDANDO' });
    const l = await p.cliente.listarPreferencias();
    if (l.tipo !== 'OK') return setFase({ f: 'ERROR' });
    const plan = planificarGuardadoClave(l.datos.preferencias, clave, p.finales, elegidas, l.datos.tipos[tipoReg]);
    if (plan.tipo === 'NADA' || plan.tipo === 'CONFLICTO') return volverAPreguntar(plan);
    if (plan.tipo === 'ALTA') return tras(await p.cliente.altaPreferencia({ id: idAlta, ...plan.contenido }));
    return tras(await p.cliente.editarPreferencia(plan.existente.id, { row_version: plan.existente.row_version, ...plan.contenido }));
  };

  const sustituir = async (plan: Conflicto) => {
    setFase({ f: 'GUARDANDO' });
    await tras(await p.cliente.editarPreferencia(plan.existente.id, { row_version: plan.existente.row_version, ...plan.contenido }));
  };

  const mantener = () => {
    intento.current = null;
    setFase({ f: 'EDITANDO' });
  };

  if (fase.f === 'GUARDADA') {
    return (
      <View testID="pref-guardada" accessibilityLiveRegion="polite" style={[s.aviso, { backgroundColor: c.textPrimary }]}>
        <Text style={[tipo.footnote, { color: c.background, textAlign: 'center' }]}>{ambos ? `Guardada para ${nombre}` : 'Preferencia guardada'}</Text>
      </View>
    );
  }

  if (fase.f === 'ERROR') {
    return (
      <View style={{ gap: espacio.s }}>
        <View testID="pref-error" accessibilityRole="alert" style={[s.caja, { backgroundColor: c.partialSurface, borderColor: c.warning }]}>
          <Text style={[tipo.footnote, { color: c.textPrimary }]}>
            <Text style={{ fontWeight: '600', color: c.warningText }}>No se pudo guardar la preferencia.</Text> {tipoReg === 'INGRESO' ? 'El ingreso' : 'El gasto'} sí está registrado. Puedes
            reintentarlo o crearla luego en Ajustes › Preferencias.
          </Text>
        </View>
        <BotonSecundario testID="pref-reintentar" titulo="Reintentar" onPress={() => void guardar()} />
      </View>
    );
  }

  if (fase.f === 'RECHAZO_AMBOS') {
    return (
      <View style={{ gap: espacio.s }}>
        <View testID="pref-rechazo-ambos" accessibilityRole="alert" style={[s.caja, { backgroundColor: c.partialSurface, borderColor: c.warning }]}>
          <Text style={[tipo.footnote, { color: c.textPrimary }]}>{fase.texto}</Text>
        </View>
        <BotonSecundario testID="pref-rechazo-volver" titulo="Volver" onPress={mantener} />
      </View>
    );
  }

  if (fase.f === 'CONFLICTO_AMBOS') {
    return (
      <View testID="pref-conflicto-ambos" style={[s.tarjeta, { backgroundColor: c.surfacePrimary, borderColor: c.borderDefault }]}>
        <Text accessibilityRole="header" style={[tipo.subheadline, { color: c.textPrimary, fontWeight: '600' }]}>{`Ya tienes una preferencia distinta para ${fase.nombres.join(' y ')}`}</Text>
        <Text style={[tipo.caption, { color: c.textSecondary }]}>Si la sustituyes, se guardan las dos a la vez; si algo falla, no se guarda ninguna.</Text>
        <BotonPrimario testID="pref-sustituir-ambos" titulo="Sustituir y guardar ambas" onPress={() => void guardarAmbos(true)} />
        <BotonSecundario testID="pref-mantener-ambos" titulo="Mantener la actual" onPress={mantener} />
      </View>
    );
  }

  const guardando = fase.f === 'GUARDANDO';
  const actual = fase.f === 'CONFLICTO' ? fase.plan.existente : null;
  const selectorAmbito =
    p.ambitos && p.ambitos.length > 1 ? (
      <OpcionesBotonA<string>
        testIDBase="pref-ambito"
        etiquetaGrupo="Recordar para"
        opciones={[...p.ambitos.map((a) => ({ valor: a.clave, etiqueta: `Para ${a.nombre}` })), ...(ofreceAmbos ? [{ valor: 'AMBOS', etiqueta: 'Ambos' }] : [])]}
        valor={ambos ? 'AMBOS' : ambito?.clave ?? null}
        onCambiar={(v) => {
          if (guardando) return;
          intento.current = null;
          setAmbos(v === 'AMBOS');
          if (v !== 'AMBOS') setAmbito(p.ambitos!.find((a) => a.clave === v) ?? null);
        }}
      />
    ) : null;
  if (recordado) {
    // M-04: ya está guardada con los mismos valores: no se vuelve a preguntar; se indica el estado («Recordado»).
    return (
      <View testID="pref-recordado" accessibilityLiveRegion="polite" style={[s.tarjeta, { backgroundColor: c.surfacePrimary, borderColor: c.borderDefault }]}>
        <Text accessibilityRole="header" style={[tipo.subheadline, { color: c.textPrimary, fontWeight: '600' }]}>✓ Recordado</Text>
        {selectorAmbito}
        <Text style={[tipo.caption, { color: c.textSecondary }]}>{`Se propondrá en tus próximos ${tipoReg === 'INGRESO' ? 'ingresos' : 'gastos'} de ${nombre}. Podrás cambiarlo siempre.`}</Text>
      </View>
    );
  }
  return (
    <>
      <View testID="pref-tarjeta" style={[s.tarjeta, { backgroundColor: c.surfacePrimary, borderColor: c.borderDefault }]}>
        <Text accessibilityRole="header" style={[tipo.subheadline, { color: c.textPrimary, fontWeight: '600' }]}>
          {p.ambitos ? '¿Recordarlo para la próxima vez?' : `¿Recordarlo para ${p.nombre}?`}
        </Text>
        {selectorAmbito}
        <Casilla
          testID="pref-casilla-cuenta"
          marcada={casillas.cuenta}
          deshabilitada={guardando}
          onPress={() => setCasillas((x) => ({ ...x, cuenta: !x.cuenta }))}
          accesibilidad={`${verboCuenta} ${nombreCuenta(p.finales.cuenta)}`}
        >
          {verboCuenta} <Text style={{ fontWeight: '600' }}>{nombreCuenta(p.finales.cuenta)}</Text>
        </Casilla>
        <Casilla
          testID="pref-casilla-presupuestable"
          marcada={casillas.presupuestable}
          deshabilitada={guardando}
          onPress={() => setCasillas((x) => ({ ...x, presupuestable: !x.presupuestable }))}
          accesibilidad={`Cuenta para el presupuesto: ${siNo(p.finales.presupuestable)}`}
        >
          Cuenta para el presupuesto: <Text style={{ fontWeight: '600' }}>{siNo(p.finales.presupuestable)}</Text>
        </Casilla>
        <Text style={[tipo.caption, { color: c.textSecondary }]}>{`Se propondrá en tus próximos ${tipoReg === 'INGRESO' ? 'ingresos' : 'gastos'} de ${nombre}. Podrás cambiarlo siempre.`}</Text>
        <BotonSecundario
          testID="pref-guardar"
          titulo={guardando ? 'Guardando…' : 'Guardar preferencia'}
          onPress={() => {
            if (!guardando && (casillas.cuenta || casillas.presupuestable)) void guardar();
          }}
        />
      </View>

      {fase.f === 'CONFLICTO' && actual ? (
        // Por encima de lo que la pantalla pinta después (espaciador y «Volver a Inicio»): detectado en E2E web.
        <View testID="pref-conflicto" style={[StyleSheet.absoluteFill, s.capa, { justifyContent: 'flex-end' }]}>
          <Velo />
          <View style={[s.hoja, { backgroundColor: c.surfacePrimary, paddingBottom: inset.bottom + espacio.l }]}>
            <Text accessibilityRole="header" style={[tipo.titleSmall, { color: c.textPrimary }]}>{`Ya tienes una preferencia para ${nombre}`}</Text>
            <Text testID="pref-conflicto-texto" style={[tipo.footnote, { color: c.textSecondary }]}>
              {'Ahora propone '}
              {fase.plan.campos.map((campo, i) => (
                <Text key={campo}>
                  {i > 0 ? ' y ' : ''}
                  {campo === 'cuenta' ? 'pagar con ' : 'que cuenta para el presupuesto: '}
                  <Text style={{ fontWeight: '600' }}>{campo === 'cuenta' ? nombreCuenta(actual.cuenta_default_id) : siNo(actual.presupuestable_default!)}</Text>
                </Text>
              ))}
              {'. ¿Quieres que proponga '}
              {fase.plan.campos.map((campo, i) => (
                <Text key={campo}>
                  {i > 0 ? ' y ' : ''}
                  {campo === 'cuenta' ? '' : 'que cuenta para el presupuesto: '}
                  <Text style={{ fontWeight: '600' }}>{campo === 'cuenta' ? nombreCuenta(p.finales.cuenta) : siNo(p.finales.presupuestable)}</Text>
                </Text>
              ))}
              {' a partir de ahora?'}
            </Text>
            <BotonPrimario testID="pref-sustituir" titulo="Sustituir" onPress={() => void sustituir(fase.plan)} />
            <BotonSecundario
              testID="pref-mantener"
              titulo={fase.plan.campos.length === 1 && fase.plan.campos[0] === 'cuenta' ? `Mantener ${nombreCuenta(actual.cuenta_default_id)}` : 'Mantener la actual'}
              onPress={mantener}
            />
          </View>
        </View>
      ) : null}
    </>
  );
}

function Casilla(p: { marcada: boolean; deshabilitada: boolean; onPress: () => void; accesibilidad: string; testID: string; children: React.ReactNode }) {
  const { tipo } = useEscala();
  const { c } = useTema();
  return (
    <Pressable
      testID={p.testID}
      accessibilityRole="checkbox"
      accessibilityState={{ checked: p.marcada, disabled: p.deshabilitada }}
      aria-checked={p.marcada}
      accessibilityLabel={p.accesibilidad}
      disabled={p.deshabilitada}
      onPress={p.onPress}
      style={s.casilla}
    >
      <View style={[s.caja18, { borderColor: p.marcada ? c.accent : c.borderStandard, backgroundColor: p.marcada ? c.accent : c.surfacePrimary }]}>
        {p.marcada ? <Text style={[tipo.caption, { color: c.onAccent }]}>✓</Text> : null}
      </View>
      <Text style={[tipo.subheadline, { color: c.textPrimary, flexShrink: 1 }]}>{p.children}</Text>
    </Pressable>
  );
}

const s = StyleSheet.create({
  tarjeta: { borderRadius: radio.m, borderWidth: 1, padding: espacio.m, gap: espacio.m },
  casilla: { flexDirection: 'row', alignItems: 'center', gap: espacio.s, minHeight: TACTIL_MIN },
  caja18: { width: 20, height: 20, borderRadius: radio.s, borderWidth: 1.5, alignItems: 'center', justifyContent: 'center' },
  caja: { borderRadius: radio.m, borderWidth: 1, padding: espacio.m },
  aviso: { borderRadius: radio.m, padding: espacio.m },
  capa: { zIndex: 10, elevation: 10 },
  hoja: { borderTopLeftRadius: radio.xl, borderTopRightRadius: radio.xl, padding: espacio.l, gap: espacio.m },
});
