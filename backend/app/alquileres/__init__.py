# ============================================================
# GAPTO MOBILE 2027
# Fichero: __init__.py
# Ruta: backend/app/alquileres/__init__.py
# Descripcion: Paquete de los writers de renta de F06-04a (contrato F06-04 v0.6.1_E2 §5; paquete RN v1.1;
#   adendas A1 y A2 r1). API DE INTEGRACION, PENDIENTE DE CONSOLIDACION F10. Sus rutas NO se exponen: `create_app`
#   solo las registra con el parametro explicito `rentas_04a=True` (tests locales de M2); ni ENV-DEV, ni el movil,
#   ni `main` las tienen (R19/R21 y #126 siguen vigentes).
#   Modulos y matriz nominal (test_230 MATRIZ_ESCRITORES_REGLAS; RN-02/RN-03):
#     alta.py        W1 (crear_regla, registrar_excepcion, generar_calendario)
#     cobro.py       W2/W3 (OP-22 de renta -> OP-17 de renta: frontera nominal de RN-17, A2-04)
#     perdon.py      W4 (omitir_renta / dar_por_realizada_renta: frontera nominal de RN-17, A2-04)
#   Este paquete NUNCA se importa desde app.contratos (test_299).
# Version: 0.3.0 (F06-04a M2 B4, mandato 56f7f138…): perdon.py (W4). 0.2.0 (B3): cobro.py (W2/W3). 0.1.0 (F06-04a M2 B1)
# ============================================================
