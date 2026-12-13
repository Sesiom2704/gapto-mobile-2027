// ============================================================
// GAPTO MOBILE 2027
// Fichero: EditarCuentaScreen.tsx
// Ruta: mobile/src/screens/EditarCuentaScreen.tsx
// Descripción: F06 0912N · UX-4 Cuentas · «Editar cuenta» (O3; lámina CUE v0.7 K9 reducida a nombre y banco; CONTRATO_F06-UX4_CUENTAS_v0.8 §3). Solo cambian el nombre y el banco; el tipo, el saldo de partida y de quién es se ven en solo lectura (cambiarlos es del tren 2: ops 15, 16 y 18). Efectivo no muestra banco editable. Un campo sin cambios no se envía; sin cambios, «Guardar» no se ofrece. Conflicto de versión: aviso sin pisar. La intención se conserva mientras el contenido no cambie. Sin «Cerrar cuenta», «Ajustar saldo» ni «Deshacer ajuste». NO expuesta (prop `altaCuentas` de CuentasCapacidadesScreen, que App no pasa).
// Versión: 0.1.0 (F06 0912N, rama ta-cuentas-o1o3)
// ============================================================

import React, { useRef, useState } from 'react';
import { ScrollView, StyleSheet, Text, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import type { ClienteApi, Tercero } from '../api/cliente';
import type { ClienteContratos } from '../api/contratos';
import type { ClienteCuentas, FichaCuenta } from '../api/cuentas';
import { BotonPrimario } from '../components/Basicos';
import { usarCambiosSinGuardar } from '../components/CambiosSinGuardar';
import { AvisoCaja, CabeceraTarea, Caja, Campo, CampoSelector, CampoTexto, estilosFormulario as ef } from '../components/Formulario';
import { SelectorTercero } from '../components/SelectorTercero';
import {
  borradorEdicion, BorradorEdicion, faltasEdicion, NOMBRE_TIPO, payloadEdicion, TEXTO_INDETERMINADO, textoFaltas, textoRechazo, textoSaldoPartida,
} from '../domain/cuentas_alta';
import { useEscala, useTema } from '../theme/tema';
import { espacio } from '../theme/tokens';

export function EditarCuentaScreen(p: {
  ficha: FichaCuenta;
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
  const salida = usarCambiosSinGuardar(true, b, undefined, 'esta cuenta');
  const efectivo = p.ficha.tipo === 'EFECTIVO';
  const cambios = payloadEdicion(p.ficha, b, '');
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

  const solo = (etiqueta: string, valor: string, testID: string) => (
    <Campo etiqueta={etiqueta}>
      <Text testID={testID} style={[tipo.body, { color: c.textSecondary }]}>{valor}</Text>
    </Campo>
  );

  return (
    <View style={[s.raiz, { backgroundColor: c.background, paddingTop: inset.top }]}>
      <CabeceraTarea titulo="Editar cuenta" onCancelar={() => salida.salir(() => p.onCerrar(null))} testIDCancelar="cuenta-editar-cancelar" />
      <ScrollView testID="cuenta-editar" contentContainerStyle={[ef.cuerpo, { paddingBottom: inset.bottom + espacio.xxl }]} keyboardShouldPersistTaps="handled">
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
        <BotonPrimario titulo="Guardar" testID="cuenta-editar-guardar" cargando={ocupado} deshabilitado={!cambios || falta.length > 0}
          ayuda={textoFaltas(falta) ?? undefined} onPress={() => void guardar()} />
        {textoFaltas(falta) ? <Text testID="cuenta-editar-faltas" style={[tipo.footnote, { color: c.warningText }]}>{textoFaltas(falta)}</Text> : null}
      </ScrollView>
      {salida.hojaDescartar}
    </View>
  );
}

const s = StyleSheet.create({ raiz: { flex: 1 } });
