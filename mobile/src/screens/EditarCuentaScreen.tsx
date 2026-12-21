// ============================================================
// GAPTO MOBILE 2027
// Fichero: EditarCuentaScreen.tsx
// Ruta: mobile/src/screens/EditarCuentaScreen.tsx
// Descripción: F06 0912N · UX-4 Cuentas · «Editar cuenta» (O3; lámina CUE v0.7 K9 reducida a nombre y banco; CONTRATO_F06-UX4_CUENTAS_v0.8 §3). Solo cambian el nombre y el banco; el tipo, el saldo de partida y de quién es se ven en solo lectura (cambiarlos es del tren 2: ops 15, 16 y 18). Efectivo no muestra banco editable. Un campo sin cambios no se envía; sin cambios, «Guardar» no se ofrece. Conflicto de versión: aviso sin pisar. La intención se conserva mientras el contenido no cambie. Sin «Cerrar cuenta», «Ajustar saldo» ni «Deshacer ajuste». NO expuesta (prop `altaCuentas` de CuentasCapacidadesScreen, que App no pasa).
// Versión: 0.1.0 (F06 0912N, rama ta-cuentas-o1o3)
// Versión: 0.2.0 (F06 1221 PIES-FIJOS-17bf, puntos 2 y 3; lámina 17be v0.1): «Guardar» pasa a un pie fijo (`PieFijo`; `cuenta-editar-guardar`, `cuenta-editar-faltas`) y, cuando la abre CuentasCapacidadesScreen con la prop `pestanas`, la edición pasa a ficha con pestañas Datos · Podrá · Historial (`SelectorPestanas`, base `cuenta-editar-pestana`): el pie con «Guardar» solo en Datos; Podrá guarda por interruptor (su hoja de confirmación, que pinta el padre) e Historial es consulta. Cambios sin guardar de Datos conservados al cambiar de pestaña y señalados (punto ámbar y «Ir a Datos»); «¿Descartar cambios?» solo al salir. El «Guardar» envía la `row_version` vigente (`versionVigente`: un cambio de Podrá la sube, PD-1). Sin la prop `pestanas` (uso suelto) no hay selector y el comportamiento es el de antes.
// ============================================================

import React, { useRef, useState } from 'react';
import { ScrollView, StyleSheet, Text, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import type { ClienteApi, Tercero } from '../api/cliente';
import type { ClienteContratos } from '../api/contratos';
import type { ClienteCuentas, FichaCuenta } from '../api/cuentas';
import { NotaSinGuardar, PieFijo, SelectorPestanas, usarAltoPie } from '../components/FichaPestanas';
import { usarCambiosSinGuardar } from '../components/CambiosSinGuardar';
import { AvisoCaja, CabeceraTarea, Caja, Campo, CampoSelector, CampoTexto, estilosFormulario as ef } from '../components/Formulario';
import { SelectorTercero } from '../components/SelectorTercero';
import {
  borradorEdicion, BorradorEdicion, faltasEdicion, NOMBRE_TIPO, payloadEdicion, TEXTO_INDETERMINADO, textoFaltas, textoRechazo, textoSaldoPartida,
} from '../domain/cuentas_alta';
import {
  mostrarNotaSinGuardarCuenta, mostrarPieGuardarCuenta, mostrarPuntoDatos, type PestanaCuenta, PESTANAS_CUENTA, TEXTO_SIN_GUARDAR_DATOS, versionVigente,
} from '../domain/fichaCuenta';
import { useEscala, useTema } from '../theme/tema';
import { espacio } from '../theme/tokens';

/** 17bf punto 3: lo que aporta la ficha con pestañas (lo pinta CuentasCapacidadesScreen, dueña de la carga y de la hoja de «Podrá»). */
export interface PestanasCuenta {
  /** Cuerpo de «Podrá» (interruptores, «Otras»…). */
  podra: React.ReactNode;
  /** Cuerpo de «Historial». */
  historial: React.ReactNode;
  /** Hojas a pintar sobre la ficha (confirmación de «Podrá»). */
  superposiciones?: React.ReactNode;
  /** `row_version` de la cuenta tras el último cambio de «Podrá» (null si no hubo). */
  versionCapacidades?: number | null;
  /** Se elige una pestaña (el padre carga lo suyo: p. ej. el historial). */
  onPestana?: (v: PestanaCuenta) => void;
}

export function EditarCuentaScreen(p: {
  ficha: FichaCuenta;
  pestanas?: PestanasCuenta;
  cuentas: ClienteCuentas;
  cliente: ClienteApi;
  contratos: ClienteContratos;
  nuevoId: () => string;
  onCerrar: (actualizada: FichaCuenta | null) => void;
}) {
  const { tipo } = useEscala();
  const { c } = useTema();
  const inset = useSafeAreaInsets();
  const [b, setB] = useState<BorradorEdicion>(() => borradorEdicion(p.ficha));
  const [selectorBanco, setSelectorBanco] = useState(false);
  const [aviso, setAviso] = useState<AvisoCaja>(null);
  const [ocupado, setOcupado] = useState(false);
  const intencion = useRef<{ id: string; huella: string } | null>(null);
  const pie = usarAltoPie();
  const [pestana, setPestana] = useState<PestanaCuenta>('DATOS');
  const salida = usarCambiosSinGuardar(true, b, undefined, 'esta cuenta');
  const efectivo = p.ficha.tipo === 'EFECTIVO';
  const pest: PestanaCuenta = p.pestanas ? pestana : 'DATOS';
  const cambios = payloadEdicion({ ...p.ficha, row_version: versionVigente(p.ficha.row_version, p.pestanas?.versionCapacidades) }, b, '');
  const falta = faltasEdicion(b);

  const marcarBanco = async (t: Tercero): Promise<boolean> => {
    const r = await p.contratos.anadirRoles(t.id, { intencion_id: p.nuevoId(), row_version_esperada: t.row_version, anadir: ['ENTIDAD_FINANCIERA'] });
    return r.tipo === 'OK';
  };

  if (selectorBanco) {
    return (
      <SelectorTercero cliente={p.cliente} nuevoId={p.nuevoId} titulo="Banco" seleccionadoId={b.banco?.tercero_id ?? null}
        soloBancos={{ marcar: marcarBanco }} onCerrar={() => setSelectorBanco(false)}
        onElegir={(t) => { if (t) setB({ ...b, banco: { tercero_id: t.id, nombre: t.nombre } }); setSelectorBanco(false); }} />
    );
  }

  const guardar = async () => {
    if (ocupado || !cambios || falta.length) return;
    const huella = JSON.stringify(cambios);
    if (!intencion.current || intencion.current.huella !== huella) intencion.current = { id: p.nuevoId(), huella };
    setOcupado(true);
    setAviso(null);
    const r = await p.cuentas.editarCuenta(p.ficha.cuenta_id, { ...cambios, intencion_id: intencion.current.id });
    setOcupado(false);
    if (r.tipo === 'OK') return p.onCerrar(r.datos.cuenta);
    setAviso({ tipo: 'AVISO', texto: r.tipo === 'RECHAZADO' ? textoRechazo(r.codigo, r.mensaje) : TEXTO_INDETERMINADO });
  };

  const elegirPestana = (v: PestanaCuenta) => {
    setPestana(v);
    p.pestanas?.onPestana?.(v);
  };

  const solo = (etiqueta: string, valor: string, testID: string) => (
    <Campo etiqueta={etiqueta}>
      <Text testID={testID} style={[tipo.body, { color: c.textSecondary }]}>{valor}</Text>
    </Campo>
  );

  return (
    <View style={[s.raiz, { backgroundColor: c.background, paddingTop: inset.top }]}>
      <CabeceraTarea titulo="Editar cuenta" onCancelar={() => salida.salir(() => p.onCerrar(null))} testIDCancelar="cuenta-editar-cancelar" />
      {p.pestanas ? (
        <SelectorPestanas<PestanaCuenta> testIDBase="cuenta-editar-pestana" etiquetaGrupo="Secciones de la cuenta" opciones={PESTANAS_CUENTA} valor={pest}
          onCambiar={elegirPestana} punto={mostrarPuntoDatos(salida.hay, pest)} />
      ) : null}
      <ScrollView testID="cuenta-editar" contentContainerStyle={[ef.cuerpo, { paddingBottom: mostrarPieGuardarCuenta(pest) ? Math.max(pie.alto, espacio.xl) : inset.bottom + espacio.xxl }]} keyboardShouldPersistTaps="handled">
        {mostrarNotaSinGuardarCuenta(salida.hay, pest) ? (
          <NotaSinGuardar testID="cuenta-editar-sin-guardar" testIDIr="cuenta-editar-ir-datos" texto={TEXTO_SIN_GUARDAR_DATOS} irA="Ir a Datos" onIr={() => elegirPestana('DATOS')} />
        ) : null}
        {pest === 'PODRA' ? p.pestanas?.podra : null}
        {pest === 'HISTORIAL' ? p.pestanas?.historial : null}
        {pest !== 'DATOS' ? null : (<>
        {efectivo ? null : (
          <Campo etiqueta="Banco">
            <CampoSelector testID="cuenta-editar-banco" etiqueta="Banco" valor={b.banco?.nombre ?? null} marcador="Elige el banco" onPress={() => setSelectorBanco(true)} />
          </Campo>
        )}
        <Campo etiqueta="Nombre">
          <CampoTexto testID="cuenta-editar-nombre" etiqueta="Nombre" valor={b.nombre} maximo={120} onCambiar={(t) => setB({ ...b, nombre: t })} />
        </Campo>
        {solo('Tipo', NOMBRE_TIPO[p.ficha.tipo] ?? p.ficha.tipo, 'cuenta-editar-tipo')}
        {solo('Saldo de partida', textoSaldoPartida(p.ficha), 'cuenta-editar-saldo')}
        {aviso ? <Caja aviso={aviso} testID="cuenta-editar-aviso" /> : null}
        </>)}
      </ScrollView>
      {/* 17bf punto 2: «Guardar» en pie fijo, solo en Datos; lo que falta, dentro del pie. */}
      {mostrarPieGuardarCuenta(pest) ? (
        <PieFijo testID="cuenta-editar-pie" testIDBoton="cuenta-editar-guardar" titulo="Guardar" cargando={ocupado} deshabilitado={!cambios || falta.length > 0}
          ayuda={textoFaltas(falta) ?? undefined} onLayout={pie.onLayout} onPress={() => void guardar()}
          textoFalta={textoFaltas(falta)} testIDFalta="cuenta-editar-faltas" />
      ) : null}
      {p.pestanas?.superposiciones}
      {salida.hojaDescartar}
    </View>
  );
}

const s = StyleSheet.create({ raiz: { flex: 1 } });
