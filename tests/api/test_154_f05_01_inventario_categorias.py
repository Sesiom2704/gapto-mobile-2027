# ============================================================
# GAPTO MOBILE 2027
# Fichero: test_154_f05_01_inventario_categorias.py
# Ruta: tests/api/test_154_f05_01_inventario_categorias.py
# Descripcion: Inventario FAIL-CLOSED de escritores y consumidores de
#   categoria (F05-D009 §23.3 C-b; mandato F05-01 backend v0.2, AJ-03).
#   Test estatico: no necesita base de datos.
#
#   Se congela la PROPIEDAD, no la cardinalidad (el baseline de H2 era 16
#   ficheros / 28 lineas en backend/app). Reglas:
#
#   I1  Toda funcion (o nivel de modulo) del codigo productivo que mencione
#       `categoria_id` esta REGISTRADA con write-path + operacion + semantica.
#       Una aparicion nueva sin registrar, o un registro que ya no existe,
#       hace fallar el test. Si un componente tuviera caminos A y B, se
#       registran como entradas separadas (una por funcion).
#   I2  Clases:
#         A_FRONTERA  composicion de una seleccion NUEVA en la frontera F05;
#                     solo es valida tras la guarda C-a (se verifica en I4).
#         GUARDA      la guarda C-a y su punto de invocacion.
#         A_MOTOR     write-path del motor F04 que persiste una seleccion
#                     nueva sin guarda propia (la guarda es de la frontera).
#         B           referencia historica o correccion: no revalida
#                     selectabilidad actual (D-194, C04, D-198).
#         P           semantica A/B dependiente de una superficie F05 aun no
#                     contratada: la frontera NO puede alcanzarla (I3).
#         R           lectura, declaracion de tipo/columna o valor NULL fijo.
#   I3  La frontera F05 (backend/app/api, backend/app/categorias) solo contiene
#       apariciones R, GUARDA o A_FRONTERA y solo alcanza el motor a traves de
#       OP-22 (HechosCompuestosService): no referencia directamente servicios
#       con caminos A_MOTOR, B o P.
#   I4  La guarda se invoca DESPUES del reconocimiento de identidad (dentro de
#       la rama `not ya_materializada`) y ANTES de `componer`; `componer`
#       tiene un unico llamador productivo.
#   I5  Escritores de `categorias_financieras`: ninguno en runtime hasta S4, y
#       DELETE/TRUNCATE prohibidos siempre (`DELETE writers = 0`, F05-01-R12).
#   I6  SQL con nombre de tabla dinamico: solo las construcciones de la lista
#       blanca, cada una SELECT sobre un conjunto cerrado que no contiene
#       `categorias_financieras`; y ninguna construccion troceada de los
#       literales `categoria_id` / `categorias_financieras`.
#   I7  Cliente movil y scripts/dev: ninguna mencion sin registrar. Unica
#       exclusion cerrada: el arnes de mutacion (texto de mutantes).
#
#   v0.2.0 (F05-01, S4; AJ-S4-01): clase CATALOGO para el paquete de gestion
#   del arbol (escribe/lee categorias_financieras; NO consume
#   hecho_efectos.categoria_id). I5 autoriza exactamente
#   backend/app/categorias/repositorio.py como escritor del catalogo (INSERT y
#   UPDATE; DELETE = 0). I8: toda funcion publica de servicio.py toma el
#   advisory como PRIMERA llamada, y las primitivas de escritura del
#   repositorio solo se invocan desde servicio.py.
#
#   v0.3.0 (F05-01, S6-C07; F05-D014 §28.2 "Inventario C-b"): se amplia a
#   las magnitudes.
#   I4  ademas: C07 (`validar_magnitudes`) se invoca UNA vez, dentro de
#       `not ya_materializada`, DESPUES de la guarda C-a y ANTES de `componer`.
#   I9  Escritores de `magnitudes` y `categoria_magnitudes`: CERO en runtime
#       (gate F05-01-R16: todo writer futuro de asociaciones exige decision y
#       lock de la categoria padre). Escritores de `hecho_magnitudes`:
#       exactamente las primitivas certificadas de F04 en
#       contexto_repository.py (alta OP-22, correccion OP-21); la frontera F05
#       no escribe `hecho_magnitudes` directamente (solo via OP-22). Se
#       congela la propiedad (conjunto de escritores), no una cardinalidad.
#
#   v0.4.0 (F05-01 S6-ICONO (F05-D013), AJ-ICON-06): se registran la ruta
#   POST /v1/categorias/{id}/icono y el comando `cambiar_icono` (I1, I8: toma
#   el advisory como PRIMERA llamada). COLUMNAS_EDITABLES incluye `icon_key`
#   y sigue excluyendo presupuestable_default e identidad. I10: la biblioteca
#   (backend/app/categorias/iconos.py) es un modulo puro, sin SQL, sin
#   escritores y sin dependencias de acceso a datos; alta y cambiar_icono la
#   invocan antes de escribir.
#
#   v0.5.0 (F05-01 S6-ORDEN (F05-D012 §26.3)): el comando `reordenar` entra
#   en COMANDOS (I8: advisory como PRIMERA llamada; escribe solo via
#   `_escribir` + `repo.actualizar`). Ninguna primitiva de escritura nueva:
#   `hijos_bloqueados` es lectura. I11: prohibicion de §26.3 como propiedad
#   estatica: la ruta por nodo /{id}/orden solo aparece en su declaracion de
#   app.py; ningun otro codigo productivo ni el cliente movil la invoca, y la
#   reordenacion tiene una unica ruta atomica /v1/categorias/reordenar.
#
#   v0.6.0 (F05-01 S6-WIRE+UI (este mandato); F05 §26.2 AJ-03, §28.3): I12, el
#   estado de compatibilidad retirado por S6-WIRE no aparece en el codigo
#   productivo (backend/app) ni en el cliente (mobile/src, mobile/App.tsx),
#   ni siquiera en comentarios.
#   Ademas (mismo corte): clase SEED_DEV (F05 §26.4 Q8) para los dos writers
#   SQL del seed de ENV-DEV (bootstrap_dev_db.py: `magnitudes` y
#   `categoria_magnitudes`), sin valor certificador: I9 sigue exigiendo CERO
#   escritores RUNTIME y autoriza exactamente esas dos funciones del script de
#   desarrollo. I7 pasa de «cero menciones» a REGISTRO CERRADO de menciones del
#   cliente movil (fail-closed en ambos sentidos): S6-WIRE obliga al cliente a
#   sellar `categoria_id` en el wire de §28.2 y a leer el uso de una categoria.
#
#   v0.7.0 (F05-01 S7-MAG (F05-D020 D-MAG-08)): el paquete backend/app/magnitudes
#   entra en la frontera F05 (clase CATALOGO).
#   I1  registra las rutas, DTO, lecturas, repositorio y comandos nuevos que
#       mencionan `categoria_id`.
#   I9  pasa de CERO escritores runtime a un REGISTRO CERRADO por tabla y
#       operacion: `magnitudes` INSERT/UPDATE solo en
#       backend/app/magnitudes/repositorio.py (insertar_magnitud,
#       actualizar_magnitud), DELETE runtime = 0; `categoria_magnitudes`
#       INSERT/UPDATE/DELETE solo en ese mismo fichero (insertar_asociacion,
#       actualizar_asociacion, eliminar_asociacion); mas los SEED_DEV ya
#       registrados. Un DELETE de asociaciones no autoriza borrar magnitudes.
#       Propiedades estaticas: R17 (ningun UPDATE de magnitudes con
#       unidad_default ni precision_decimales; COLUMNAS_EDITABLES_MAGNITUD =
#       {nombre, enabled}) y el modulo de magnitudes no escribe
#       categorias_financieras.
#   I8  se extiende al servicio de magnitudes: toda funcion publica mutadora
#       toma el advisory como PRIMERA llamada (tras la docstring); solo los
#       comandos (con sus funciones anidadas) y los helpers internos de
#       escritura, a su vez llamados solo desde comandos, invocan primitivas;
#       las primitivas de magnitudes solo se invocan desde
#       magnitudes/servicio.py; de categorias/repositorio.py el servicio de
#       magnitudes solo usa `tomar_advisory` y `leer` con bloquear=True.
#   Ninguna prohibicion estatica se presenta como revocacion de permisos
#   PostgreSQL (D-MAG-08).
#
#   v0.7.1 (F05-01 S7-MAG correctivo AJ-S7MAGIMPL-02): I1 registra
#   `_asociacion_id_del_alta` (deriva el asociacion_id del alta rapida de
#   magnitud_id y categoria_id; sin SQL ni escritura). Ninguna regla cambia.
#
#   v0.7.2 (F05-01 S7-MAG UI, hito 1): I7 registra la mencion del cliente movil
#   en mobile/src/domain/magnitud.ts (tipo del catalogo GET /v1/magnitudes y su
#   conversion a una vista neutra; lectura, nunca escritura) y amplia la
#   justificacion de mobile/src/api/cliente.ts (detalle de impacto de
#   deshabilitar). La reordenacion de magnitudes usa su propia ruta atomica
#   /v1/categorias/{id}/magnitudes/reordenar, que no es la ruta por nodo de I11.
#
#   v0.8.0 (F05-01 P7 · N4, AJ-P7BAT-05): I13, frontera C03 ESTRUCTURAL del
#   cliente (sin preseleccion ni propuesta de categoria), fail-closed como
#   I1..I12 y no por vocabulario:
#   I13a Camino productivo de resolucion categorial: RegistroGastoScreen.tsx
#        -> SelectorCategorias.tsx -> domain/categoria.ts (+ la lectura de
#        api/cliente.ts). Registro CERRADO de imports (modulo, nombre) de
#        esos cuatro ficheros, sin import() dinamico ni require: cualquier
#        import nuevo, o uno registrado que desaparece, falla.
#   I13b Estado categorial: el borrador nace con categoria
#        { estado: 'PENDIENTE' } (borradorInicial, unica inicializacion de
#        `b`); registro CERRADO de los sitios que escriben `categoria` y de
#        los que construyen CATEGORIA / SIN_CATEGORIA / PENDIENTE: el reinicio
#        a PENDIENTE tras un rechazo categorial, la eleccion explicita de un
#        nodo (elegirNodo, solo como onElegir del selector), «Sin categoría»
#        de la raiz y «Continuar sin categoría».
#   I13c Orden: el arbol se presenta en el orden autoritativo de la API
#        (ORDER BY orden, nombre, id); registro CERRADO (vacio) de llamadas
#        de ordenacion en el camino de I13a; construirArbol conserva el orden
#        de la lista.
#   I13d Ningun resolver de propuesta/ranking: en el camino VS-01 del
#        backend el categoria_id solo procede de la intencion
#        (`intencion.categoria_id`, propiedad que devuelve el campo sellado o
#        None); corroboracion: test_152 (ausencia -> 422, el servidor no
#        deduce categoria).
#   I13e Barrido textual corroborante acotado a los ficheros de I13a (nunca
#        oraculo unico).
#   Discriminante del mutante P03 (mutantes_f05_01.py): I13b.
#   I1 registra ademas `preparar_p7` de scripts/dev/e2e_regcat.py 0.2.0 (R:
#   lee categoria_id del detalle de impacto para confirmar por la API).
#
#   v0.8.1 (F04-D052 B2, D2 condicionado y autorizado): I1 registra UNA
#   entrada R, `PosicionesService.condonar_obligacion.extra`: el INGRESO
#   declarado de la condonacion de obligacion, con categoria_id=None fijo.
#   Sigue el contrato del GASTO declarado de `condonar_derecho` (F04-D015 §7
#   + E01: presupuestable explicito, localizacion aplicable) reutilizando
#   `_decision_hecho_condonacion`; la funcion es nueva porque cambian la
#   naturaleza, el importe (declarado <= condonado) y el ambito del duplicado
#   (por hecho). Ninguna regla cambia.
#
#   v0.9.0 (F05-02 B1, mandato v0.2 §2, opcion A del STOP): alta SOLO
#   aditiva del paquete de preferencias (F05-D026). Clase nueva PREFERENCIA:
#   usa `categoria_id` como clave de contexto de `preferencias_registro`
#   (writer y resolver de F05-02) y lee `categorias_financieras` para la
#   elegibilidad al escribir; no consume `hecho_efectos.categoria_id` ni
#   escribe el catalogo. backend/app/preferencias/ entra en FRONTERA (I3
#   admite PREFERENCIA). REGISTRO: entradas del paquete, del DTO y de las
#   rutas nuevas. EXCLUIDOS: el arnes mutantes_f05_02.py. Ninguna regla
#   (I1..I13) ni entrada previa cambia; test_170 verifica este diff.
#
#   v0.10.0 (F05-02 B2, F05-D027 §42.7; mandato B2 §1, «altas aditivas en
#   inventarios»): SOLO altas, ninguna regla ni entrada previa cambia.
#   I7  registra mobile/src/domain/preferencias.ts (lee categoria_id de la
#       intencion sellada y de las preferencias para la tarjeta «Guardar como
#       preferencia» y el ambito «Una categoria»; nunca escribe el catalogo).
#   I13a registra los imports nuevos de RegistroGastoScreen.tsx: el componente
#       GuardarPreferencia y la logica pura de domain/preferencias.ts. Ninguno
#       resuelve ni propone CATEGORIA (la propuesta es de cuenta y
#       presupuestable; C01 sigue siendo eleccion del usuario: I13b intacta).
#   La propuesta con categoria no elegible usa la guarda C-a ya registrada
#   (preferencias/lecturas.py::propuesta, clase PREFERENCIA, sin entrada nueva).
#
#   v0.11.0 (F05-02 B3, mandato B3+B4 B2, «altas aditivas en inventarios»):
#   SOLO altas, ninguna regla ni entrada previa cambia.
#   I7  registra mobile/src/screens/PreferenciasAjustesScreen.tsx (Ajustes >
#       Preferencias lee la clave `categoria_id` de cada preferencia para
#       mostrarla y la envia, completa, en el alta y la edicion por
#       /v1/preferencias; nunca escribe el catalogo).
#   I13 sin altas: la pantalla nueva no forma parte del camino de resolucion
#       categorial del registro (RegistroGastoScreen, SelectorCategorias,
#       domain/categoria, api/cliente); reutiliza SelectorCategorias sin
#       modificarlo y sus imports de cliente.ts no cambian.
#
#   v0.12.0 (F05-03/F05-04 J2 §1.6/§1.10; F05 §45.4 R3 «test_154 se amplia
#   de forma aditiva con la clase PLANTILLA y el uso de C-a»): SOLO altas,
#   ninguna regla ni entrada previa cambia.
#   - Clase nueva PLANTILLA: el paquete backend/app/plantillas/ usa
#     `categoria_id` como valor PROPUESTO por una plantilla (writer bajo el
#     advisory PLANTILLAS; elegibilidad por ambito del tipo sin lock, C-a por
#     ambito) y como capa de la propuesta del registro (lectura; la categoria
#     EXPLICITA pasa por la guarda C-a con FOR SHARE, como §43.4). No consume
#     hecho_efectos.categoria_id ni escribe el catalogo.
#   - backend/app/plantillas/ tiene su comprobacion I3 propia (aditiva):
#     solo clases R, GUARDA, A_FRONTERA o PLANTILLA y sin servicios del motor
#     con caminos A/B/P (test_i3_plantillas_frontera).
#   - EXCLUIDOS: el arnes mutantes_f05_j2j3.py (los mutantes son texto).
#
#   v0.13.0 (F05-03/F05-04 J2 §1.7; F05 §46.3 A3, A12): SOLO altas. El
#   registro de INGRESO (ejecucion_registro.py) es el SEGUNDO llamante
#   productivo de la guarda C-a (por tipo) y de C07, con el mismo contrato
#   I4: dentro de `not ya_materializada` (identidad antes) y ANTES de
#   componer (componer_ingreso, A_FRONTERA con un unico llamador). Se anaden
#   sus entradas al REGISTRO, el llamante a la lista cerrada de C07 y una
#   comprobacion I4 propia del ingreso. Las reglas I1..I13 no cambian.
#
#   v0.14.0 (F05-03 J2 §1.8/§1.10; F05 §45.4 R5): SOLO altas. El comando de
#   onboarding (backend/app/categorias/onboarding) crea el arbol con los
#   writers de C06 (servicio.alta y servicio.reordenar; clase CATALOGO) y
#   toma el advisory con servicio.tomar_advisory_del_catalogo (el recuento
#   de cero categorias se hace bajo el advisory): no importa el repositorio
#   (I8 intacta); comprobacion propia test_i8_onboarding_solo_comandos_de_c06.
#
#   v0.15.0 (F05-03/F05-04 J2 §2.5): SOLO altas. I7 registra (con una
#   sentencia aditiva tras el literal) las menciones de categoria_id del
#   cliente de plantillas: domain/maestros.ts, domain/plantillas.ts y
#   PlantillasAjustesScreen.tsx (lectura y envio de la clave de la
#   plantilla; ninguna escribe categorias_financieras).
#
#   v0.16.0 (F05-03/F05-04 J2 §2.2–§2.4): SOLO altas. I13a registra los
#   imports nuevos del registro por tipo; I13b, tres claves `categoria:` de
#   texto; I7, GuardarPlantilla.tsx. Comprobacion nueva I13f: la categoria
#   de la plantilla solo se aplica una vez y sobre PENDIENTE o la suya.
#
#   v0.17.0 (F05-03/F05-04 J2+J3 §2.8): SOLO altas. I1 registra las lecturas
#   de categoria_id del E2E scripts/dev/e2e_j2j3.py (R).
#
#   v0.18.0 — I13 v2 (F05-D035; F05 §49.6 E1, M5-07; AJ-F0505-01). SOLO altas:
#   I13a-f NO cambian (idénticas por AST; el script de cierre C3 lo comprueba).
#   - Clases SENAL y AFINIDAD (lectura de senales y writer de afinidades) y
#     entradas de la Actividad v0 (R) en el REGISTRO de I1, con sentencias
#     aditivas tras el literal.
#   - I13a: altas declaradas en IMPORTS_CAMINO para RegistroGastoScreen.tsx
#     (chips de accion, tarjeta «Recordar» y la logica pura de senales),
#     SelectorCategorias.tsx (busqueda C06 y el tipo de la sugerida) y
#     api/cliente.ts (solo el import de los tipos de senales).
#   - I7: menciones nuevas del cliente (tipos y vistas de senales, Actividad y
#     afinidades; lectura, nunca escritura del catalogo).
#   - I13g (contrato I13 v2): (i) existe UN unico modulo de senales,
#     backend/app/senales, de solo lectura; (ii) sus consumidores moviles son
#     EXACTAMENTE SelectorCategorias.tsx («Sugeridas»), RegistroGastoScreen.tsx
#     (chips, que invocan el mismo callback del selector) y SelectorTercero.tsx
#     («Recientes»), por ruta y funcion; (iii) ningun resolver de propuesta
#     (backend: preferencias/, plantillas/, api/ejecucion_*, api/traductor_*;
#     movil: domain/preferencias.ts, domain/registro.ts, domain/plantillas.ts)
#     importa ni llama a las senales, ni directa ni indirectamente (cierre
#     transitivo de imports); (iv) el estado inicial del borrador sigue
#     PENDIENTE y las senales nunca construyen estado categorial. Pruebas
#     negativas con imports plantados (resolver de preferencias, plantillas por
#     wrapper y ejecucion_registro) y con un consumidor extra.
# Version: 0.18.0
# Version 0.19.0 (F05-05 K3 §2.6, alta aditiva en I7): Ajustes > Terceros
#     (TercerosAjustesScreen.tsx) lee la categoria_id de las afinidades
#     guardadas y del historial para mostrarlas, marcar «Ya es habitual» y
#     enviar el par a /v1/afinidades. Escribe la afinidad, nunca la categoria.
#     I1 (alta aditiva, §2.11): lecturas y envios de categoria_id del E2E
#     scripts/dev/e2e_f05_05.py por los writers publicos (R). EXCLUIDOS (§3):
#     el arnes mutantes_f05_05.py (los mutantes son texto).
# Version 0.20.0 (F05-05 K3 §3, mutante I13x4): prueba negativa I13 v2 (i)
#     con una lectura que bloquea plantada en el modulo de senales.
# Version 0.21.0 (F05-05 K4-A2, alta aditiva en I1): lecturas y envios de
#     categoria_id del E2E scripts/dev/e2e_f05_05_manual.py (R).
# Version 0.22.0 (F05-05 K4-E, hueco A1·ruta de la matriz A/R): la unica ruta HTTP
#     con «sugeridas» es la del onboarding (/v1/categorias/sugeridas); las senales
#     viven en /v1/senales/* (F05 §49.4 A1).
# Version 0.23.0 (F05-06 M4, adenda LANZAMIENTO_M4_CORR-F4-ENVDEV §1.2; KO de F4): altas
#     aditivas. I1: el impacto de desactivar una capacidad (capacidades/lecturas.impacto)
#     y su DTO (PreferenciaAfectada) copian categoria_id de las preferencias afectadas
#     (R, solo lectura); el E2E scripts/dev/e2e_f05_06_m4.py crea su preferencia por el
#     writer publico (R). I13 a: RegistroGastoScreen importa el aviso B2 / panel de
#     Cuentas (FaltaCuenta) y el texto de B3 (domain/capacidades): no tocan el camino
#     categorial. I6 sin cambios: el SQL dinamico de capacidades/lecturas se retiro.
# Version 0.24.0 (F05-06 M2-A §A2/§A5; MANDATO_F05-06_M2 v1.0): altas aditivas por la
#     devolucion contextual D-194. I1: ejecucion_devolucion lee categoria_id del efecto
#     GASTO del origen y la pasa a OP-13, que la HEREDA (D-194, «De la compra»): no hay
#     seleccion nueva (R); su lectura de contexto y el DTO la copian (R). I3: excepcion
#     ACOTADA y nominal: solo backend/app/api/ejecucion_devolucion.py puede referenciar
#     DevolucionesService (OP-13) y EfectosService (OP-05, solo atribucion), porque el
#     mandato §A2 exige componer OP-13 + OP-05 en una transaccion del adaptador; la
#     categoria nunca la elige el adaptador. El resto de la frontera sigue con OP-22
#     como unica puerta.
# Version 0.25.0 (F05-06 M2-B §B3; MANDATO_F05-06_M2 v1.0): alta aditiva en I1. El E2E
#     scripts/dev/e2e_f05_06_m2.py prepara sus compras (`compra`) enviando categoria_id por
#     /v1/intenciones/gasto-pagado, el writer publico (R, C-a en servidor). Sin cambios en I3.
# Version 0.26.0 (F04-R2 R2-B §2.4; contrato F04-R2 v0.8 §2.1.5): I3 aditiva. El servicio
#     del motor OP-21P/OP-21T (CorreccionTesoreriaService) entra en los vedados de la
#     frontera y se abre una excepcion NOMINAL y acotada: solo
#     backend/app/api/ejecucion_correccion.py (adaptador interno sin ruta HTTP, de la capa de
#     capacidad F05) puede referenciarlo. No escribe categoria. El resto de la frontera
#     sigue con OP-22 como unica puerta.
# Version 0.27.0 (F04-R2 R2-C; contrato F04-R2 v0.9 §2.3.10, dictamen Q9): I3 aditiva. El
#     servicio del motor OP-03P (AnulacionTesoreriaService) entra en los vedados de la
#     frontera y se abre una excepcion NOMINAL y acotada: solo
#     backend/app/api/ejecucion_anulacion.py (adaptador interno sin ruta HTTP) puede
#     referenciarlo. Anular no escribe categoria (efectos intactos, I-03P-5). El resto de la
#     frontera sigue con OP-22 como unica puerta.
# Version 0.28.0 (F05-06 M3 §A2/§A5; F05 §57 F05-D043; AJ-M3-DEC-09): altas aditivas.
#     I1: el gasto compartido (ejecucion_reparto.registrar_gasto_compartido) invoca la
#     guarda C-a + C07 tras la identidad y antes de componer (GUARDA, I4) y su composicion
#     sella categoria_id en el efecto GASTO via OP-22 (A_FRONTERA); el DTO la deriva (R).
#     I3: excepcion NOMINAL y acotada: solo backend/app/api/ejecucion_reparto.py puede
#     referenciar CorreccionesService (OP-21), para «Corregir reparto» con WHITELIST: solo
#     importe_atribuido de atribuciones existentes y el importe_delta del efecto de posicion
#     coherente; nunca categoria_id ni tipo_efecto (§57.1.1). El resto de la frontera sigue
#     con OP-22 como unica puerta.
#     I13a (§B1): altas en IMPORTS_CAMINO del registro («Repartir» / «Otra persona»: la base
#     del gasto compartido se sella con el mismo categoriaWire) y del cliente (solo tipos
#     del wire de domain/reparto).
#     Rebase F05-06 M3-RB (2026-10-18, dictamen Q7/Q10): M3 sobre la linea F04 (R2-C +
#     MANT); se conservan las DOS excepciones nominales de I3 (ejecucion_anulacion para
#     OP-03P y ejecucion_reparto para OP-21) y todas las prohibiciones previas.
# Version: 0.28.0
# Version 0.29.0 (F05-06 M5 §A6; F05 §59 F05-D044 decision 1; AJ-M5-DEC-07): solo las altas
#     de M5. I1: las lecturas de previsiones (backend/app/previsiones/lecturas.py) leen la
#     categoria de la prevision y de los efectos candidatos (R). I3: excepcion NOMINAL y
#     acotada: solo backend/app/api/ejecucion_prevision.py puede referenciar
#     PrevisionesService, y un invariante AST nuevo (I3-M5) la limita a `vincular_realidad`
#     y `omitir`: sin alias de importacion (ni del servicio ni del modulo), sin getattr /
#     setattr / vars / attrgetter / __getattribute__, sin cadenas con nombres de metodos
#     vedados, sin metodos `_privados` del servicio y sin otros nombres de
#     previsiones_service; ningun otro fichero de la frontera reexporta el servicio ni el
#     helper `_previsiones` de ejecucion_prevision. Ningun otro adaptador gana la excepcion
#     (el conjunto de EXCEPCIONES_I3 queda cerrado). TransferenciasService no esta vedado.
#     I7 (§B1): mobile/src/domain/prevision.ts sella en el wire del registro la categoria de
#     la prevision como propuesta VISIBLE «De la previsión» (D-PREV-03; el usuario puede
#     quitarla con «Sin categoría»; C-a y C07 en servidor). No escribe categorias_financieras.
# Version: 0.29.0
# Version 0.29.1 (F05-06 M5 SWIPE2, cierre M5 v1.1 Fase 0; STOP_INT_M5_REGRESION): alta aditiva
#     I7 de mobile/src/domain/repetir.ts. «Repetir hoy» reconstruye la intencion con la
#     categoria del registro original, igual que intencion.ts y prevision.ts; la categoria
#     sigue validandose en el servidor (C-a, C07). No escribe categorias_financieras.
# Version: 0.29.1
# Version 0.30.0 (F05-06 M5-B; F05-D047 §61.3; AJ-M5BM1-04): la excepcion I3
#     NOMINAL de ejecucion_prevision.py se amplia con `dar_por_realizada` (F04-D065)
#     y `corregir_estado_terminal` (Reabrir, sin cambios de motor), ademas de
#     `vincular_realidad` y `omitir`. Mismo fichero, misma clase y el mismo AST:
#     sin alias, sin indirecciones, sin privados y sin otros metodos; los demas
#     (corregir_vinculo, retirar_vinculo, cancelar, crear_manual, recalcular_
#     futuras, generar_*) siguen vedados. Ningun otro adaptador gana la excepcion.
# Version: 0.30.0
# Version 0.31.0 (F05-06 M1; F05 §61.2-§61.3): ejecucion_correccion.py (OP-21P/OP-21T) y
#     ejecucion_anulacion.py (OP-03P) ganan entradas HTTP (rutas en app.py) SIN cambiar su
#     excepcion I3 ni los metodos del motor que alcanzan; app.py solo llama a esas entradas.
#     No hay adaptador V3 ni excepcion de CorreccionesService para V3: Q9 en STOP
#     (handoffs/STOP_M5BM1_Q9.md). La lectura de elegibilidad (actividad/edicion.py) es SQL
#     de solo lectura y no menciona categorias. Sin cambios en las aserciones.
# Version: 0.31.0
# Version 0.32.0 (F05-06 M1 v1.1; Q9 opcion (a); F05-D047 §61.3 limitado a la categoria):
#     I3: excepcion NOMINAL y acotada: backend/app/api/ejecucion_categoria_v3.py puede
#     referenciar CorreccionesService (OP-21) para «Corregir categoria» de V3. Invariante
#     AST nuevo (I3-V3): solo `corregir`; DatosCorreccion una vez y solo con hecho_id,
#     row_version_esperada, motivo y efectos_a_actualizar; el unico campo de efecto es
#     categoria_id (CAMPOS_V3_CORREGIBLES = {categoria_id}); sin alias, sin indirecciones y
#     sin nombres de los demas campos de OP-21. I4-V3: identidad -> C-a + C07
#     (validar_categoria_y_magnitudes) -> DatosCorreccion -> corregir. I1: altas R de la
#     lectura (actividad/edicion._categoria_v3) y de los DTO, GUARDA de la lista blanca y
#     A_FRONTERA de la operacion. El conjunto de EXCEPCIONES_I3 queda cerrado con el nuevo
#     fichero; ningun otro adaptador gana la excepcion. I7: altas de mobile/src/domain/edicion.ts
#     (payload de la lista blanca) y de ActividadScreen.tsx (lee la categoria actual del efecto).
#     EXCLUIDOS: alta del arnes scripts/dev/mutantes_f05_06_m1_v3.py (sus mutantes son texto).
#     I1: alta R del oraculo del E2E (scripts/dev/e2e_f05_06_m1.py::estado).
# Version: 0.33.0 (F05-GATE, tirada nocturna G2/G5): I1: altas R de los oraculos de los E2E
#     nuevos (scripts/dev/e2e_f05_gate_g2.py::categoria_de_efectos y
#     scripts/dev/e2e_f05_gate_g5.py::main, solo lecturas SQL de verificacion).
# Version: 0.34.0 (F05-D052 paso 2; F05 §66.A, C-03): I1: altas del gasto reembolsable
#     (dto_reembolsable: R; ejecucion_reembolsable.operacion: GUARDA C-a + C07 tras la
#     identidad y antes de componer; componer_gasto_reembolsable: A_FRONTERA hacia OP-22;
#     nombre_posicion: R, nombre de la categoria para el nombre de la posicion).
# Version: 0.35.0 (F05-D052 paso 8, integracion v3; F05 §66.3 A' y §66.A C-03 UI): altas
#     aditivas. I1: oraculo R del E2E de A' (scripts/dev/e2e_f05_d052_a_prima.py::main,
#     compara el payload enviado). I13a: imports nuevos del registro (hoja «Me lo
#     reembolsan», textos y total de domain/reembolso, foco de magnitudes A', tipos de RN)
#     y del cliente (tipos del wire C-03); ninguno propone, resuelve ni completa categoria.
#     I13b: aplicarCategoria separa el calculo de las magnitudes conservadas (A') en una
#     constante; la escritura del estado categorial es la misma (destino elegido).
# Version: 0.36.0 (F05-D053 paso 1; F05 §67.2, O3 opcion 1): alta aditiva. I13a: imports
#     nuevos del registro desde domain/preferencias (categoriaRechazadaEnPropuesta y
#     TEXTO_CATEGORIA_NO_DISPONIBLE): con CATEGORIA_NO_ELEGIBLE en la propuesta de la
#     categoria elegida, la dejan PENDIENTE (no valida, como el 409 del registro) con su
#     motivo; no proponen, resuelven ni completan categoria.
# Version: 0.37.0 (F06 T1-F06 B2 N1; adaptacion declarada y minima por la regla permanente de T1-F06, decision 2
#     de Moises del 2026-11-12 `e0adb0be…`): alta aditiva en I1 del comparador propio de la compra
#     (backend/app/patrimonio/compra.py::agregado_coincide, clase R: lee categoria_id para comparar; no escribe).
# Version: 0.38.0 (F06 T1-F06 UX-1 · MANT; hallazgo H-B2-01; adaptacion declarada y minima por la regla permanente
#     v2 de T1-F06, decision de Moises del 2026-11-12 `5b54258a…`, aplicacion 2): lista cerrada de dos altas que UX-1
#     no registro. I1: EXCLUIDOS gana el arnes scripts/dev/mutantes_f06_t1_ux1.py (sus mutantes son texto; uno
#     contiene `categoria_id` en el cuerpo de altaPreferencia). I13a: RegistroGastoScreen importa CampoFecha (M-07,
#     DM-06: campo unico de fecha) y PendienteCompacto (M-09: resumen «Pendiente con X», lectura OP-20); ninguno
#     menciona la categoria ni propone, resuelve o completa categoria. Sin otros cambios.
# Version: 0.39.0 (F06 T1-F06 B3 N1; adaptacion declarada y minima por la regla v2 de T1-F06, decision de Moises del
#     2026-11-12 `5b54258a…`, mandato B3 N1 §5.1): SOLO altas, en lista cerrada, de los ficheros de B3 que mencionan
#     categoria_id. I1: patrimonio/gasto_propiedad.py (C-MEJ-01/02 y L-GASTO-PROPIEDAD), patrimonio/correccion_clase.py
#     (C-MEJ-03) y patrimonio/dto_b3.py. I7: mobile/src/api/patrimonio_b3.ts y mobile/src/domain/gasto_propiedad.ts.
#     Las guardas C-a de B3 (validar_seleccion_categoria) se invocan tras la identidad y antes de componer/escribir.
#     Ninguna regla (I1..I13) ni entrada previa cambia; `componer` sigue con un unico llamador (I4).
# Version: 0.40.0 (F06 T2-F06 CAT-VIV N1; adaptacion declarada y minima por L-06 ampliada, lista cerrada de la
#     declaracion v1.1 §4; mandato CAT-VIV §7.2): I1 registra SOLO altas de CAT-VIV que mencionan categoria_id
#     (exigir_propiedad GUARDA, marcar_vivienda CATALOGO, su ruta y el aviso de lectura R07). I8: `marcar_vivienda`
#     entra en COMANDOS (advisory primero, como cambiar_icono) y COLUMNAS_EDITABLES admite `asociada_vivienda`
#     con discriminante nuevo: ninguna funcion del servicio salvo marcar_vivienda menciona la columna y esta solo
#     escribe esa clave. Ninguna regla ni entrada previa cambia.
# Version: 0.41.0 (F06 T2-F06 CAT-VIV N1; L-06, lista cerrada de la declaracion v1.1 §4, fila test_i13_a | CAT-VIV):
#     I13a registra SOLO las altas de imports de RegistroGastoScreen del bloque «Propiedad» (api/config,
#     api/patrimonio_b3, api/propiedades, components/BloquePropiedad, domain/propiedad_registro). El discriminante
#     (igualdad exacta del conjunto de imports) se conserva. Ninguna regla ni entrada previa cambia.
# Version: 0.42.0 (F06 T3-F06 bloque 2 F06-01H, paso 5; L-06-T3 del mandato v1.1 §5.1, test_154 en la lista
#     inicial): alta aditiva en I1 del comparador ampliado de la compra con hipoteca
#     (backend/app/hipotecas/comparador.py::_p09_efecto_deuda, clase R: lee categoria_id para comparar la pieza 9,
#     MB2-09; no escribe). El discriminante (toda aparicion registrada) se conserva. Ninguna entrada previa cambia.
# Version: 0.43.0 (F06 T3-F06 bloque 2 F06-01H; L-06-T3 condicion (1); STOP_F06-T3-2_GATE_B_INVENTARIOS, opcion A
#     de Moises del 2026-11-18): I13a registra SOLO los 6 `import type` de ./hipoteca en mobile/src/api/cliente.ts
#     (tipos de L-HIP, W-HIP-00, pago y revision; paso 10). El discriminante (igualdad exacta del conjunto de
#     imports) se conserva. Ninguna regla ni entrada previa cambia.
# Version: 0.44.0 (F06 T4 · AJ-05, adenda 03 3dc097a4… F3, adaptacion declarada): alta aditiva en I1 de
#     backend/app/api/middleware_peticion.py::<modulo>, clase R (no consumidor): solo nombra el parametro
#     {categoria_id} en plantillas de ruta de la lista cerrada RECHAZOS_TRAS_COMMIT_PREVISTOS; no lee ni escribe
#     categorias. El discriminante (toda aparicion registrada) se conserva. Ninguna regla ni entrada previa cambia.
# Version: 0.45.0 (F06 T4 · integracion MANT 21, adenda 01 97ddee92…; adaptacion declarada, patron L-06): I13a da
#     de alta en IMPORTS_CAMINO de RegistroGastoScreen.tsx SOLO ('../domain/importe', 'formatearImporteAlTeclear'),
#     que trajo mant-n3-cliente (fc809be, D-C7-07, puntos de miles al teclear): funcion pura de formato del campo de
#     importe, sin efecto en el camino categorial. La lista cerrada (igualdad exacta del conjunto de imports), el
#     resto de entradas y las demas guardas no cambian.
# Version: 0.46.0 (F06-04a M2 B0, mandato 56f7f138… §3 B0; paquete RN v1.1 §3 y RN-03: proyeccion 04a de E1 1db24bd, que la
#     numeraba 0.48.0 sobre T6; aqui se renumera sobre la 0.45.0 vigente en H″ sin importar 0.46.0/0.47.0 de T6.
#     Origen: F06 T5 E1 · RN-03, Cons. §7, A §3.1-3; mandato T5E1_HITO v1.0 P1.4, autorizacion de Moises del
#     2026-11-24 SOLO para la matriz de Cons. §7 y la adenda 3): I3-REGLAS ADITIVA. Escaneo de TODO backend/app (no
#     solo la frontera): toda referencia a un escritor de reglas/previsiones (crear_regla, crear_version,
#     registrar_excepcion, corregir_excepcion, cerrar_vigencia, generar_calendario, recalcular_futuras) fuera de sus
#     ficheros definidores solo puede estar en un modulo de la matriz nominal que lo permita (MATRIZ_ESCRITORES_REGLAS
#     de test_230, fuente unica). Cubre llamada, referencia sin llamar (adaptador/callback), alias de import y
#     cadena constante (getattr). `modulo.attr` sobre un modulo de app que define ese nombre (homonimo, p. ej.
#     app.contratos.repositorio.cerrar_vigencia) no es referencia al escritor. Control positivo y negativo sobre
#     texto sintetico (O-A36). Lo transitivo lo cubre test_230. Ninguna regla ni entrada previa cambia; test_299 intacto.
# Version: 0.47.0 (F06-04a M2 B1, mandato 56f7f138… §3 B1; RN-14 del paquete RN v1.1 (D-7q-25 a): adaptacion declarada y
#     minima de I1/I8 para el escritor nominal del codigo ALQUILER): I8 admite el comando `marcar_alquiler` (advisory
#     primero) y COLUMNAS_EDITABLES `codigo`, con discriminantes nuevos: `codigo` SOLO lo escribe marcar_alquiler
#     (un unico actualizar con la clave 'codigo') y `asociada_vivienda` la sigue ESCRIBIENDO solo marcar_vivienda
#     (marcar_alquiler solo la LEE para validar la candidata y crea la raiz componiendo alta + marcar_vivienda).
#     I1 registra SOLO las altas nuevas de M2 (bloque «F06-04a M2» al final). Ninguna otra regla ni entrada cambia.
# Version: 0.48.0 (F06-04a M2 B3, mandato 56f7f138…; W2/W3): I1 registra las tres altas nuevas de app.alquileres.cobro y
#     del repositorio de alquileres (categoria del INGRESO = la de la version de la regla). Ninguna otra regla ni entrada
#     cambia.
# Version: 0.49.0 (F06-04a M2 B7, mandato 56f7f138…; adenda A2 r1 A2-03, RN-02b): I1 registra el alta de la
#     complementaria de medio mes (PrevisionesService.materializar_complementaria: categoria = snapshot de la version de
#     la regla, como _materializar_ocurrencia). Ninguna otra regla ni entrada cambia.
# Version: 0.50.0 (F06-04a M3, mandato 0e9c3045…; contrato M3 v0.4 §2 L-REN-01): I1 registra la LECTURA de la categoria
#     de la version de la regla en app.alquileres.lecturas._regla (R, sin escritura) e I7 el cliente de rentas
#     (mobile/src/api/rentas.ts: tipos del wire de W1 y L-REN-01). Ninguna otra regla ni entrada cambia.
# Version: 0.51.0 (F06-04a M3 · repeticion del gate, mandato fe4436f1… y adenda 3436e328…; hallazgo H-GM3-01 del ensayo
#     del gate, run 937b49ae…): I13a registra las SEIS altas de imports de RegistroGastoScreen.tsx de A11/A11b (bloqueo del
#     ingreso de alquiler sin contrato y aviso de rentas asociadas; contrato M3 v0.4.1 §9.12, decision D-M3-08, 07l):
#     rentasAsociadas/useRentasDisponiblesOpcional (../state/rentasApp) y bloqueoAlquilerSinContrato, textoA11b,
#     TEXTO_A11, TEXTO_A11_FALTA (../domain/rentas). Omision legitima de registro (entraron en 8a4300a): leen la
#     categoria YA elegida para bloquear o avisar; no resuelven, proponen ni completan categoria. Ninguna otra regla ni
#     entrada cambia; la igualdad exacta del conjunto de I13a se conserva.
# Version: 0.46.0-T6 [numeracion de la rama T6 S1–S3 (6147862); integrada en la 0.52.0] (F06 T6 · UX agil S2, mandato F06-T6 NOCHE v1.2 P3; adaptacion declarada con el precedente de la
#     adenda 01 de MANT 21, patron L-06): I13a da de alta SOLO imports de presentacion que no participan en resolver la
#     categoria (F09 0.55 §12.107.1, FORM-AGIL):
#     - RegistroGastoScreen.tsx: '../components/FormAgil' (BloqueNumerado, LineaResumen, ResumenExpres,
#       RotuloSeRegistrara: lineas del expres y bloques de 'Mas opciones') y '../components/RevisarVivienda'
#       (RevisarVivienda, huellaRevision, TEXTO_REVISION_CAMBIADA: 'Revisar' del gasto de vivienda, A6);
#     - SelectorCategorias.tsx: './Basicos' BotonSecundario (el boton se mueve a Basicos y SelectorCategorias lo
#       reexporta, AJ-UX2-10) y './PantallaSelector' useCerrarTecladoAlAbrir (cierra el teclado al abrir, FA-04).
#     La lista cerrada (igualdad exacta del conjunto de imports), las demas entradas y las demas guardas no cambian.
#     Discriminante: mutante M-A01-154 (import ajeno en RegistroGastoScreen.tsx) MUERTO.
# Version: 0.52.0 (F06 0912D · integ-tren-b, mandato 190381b7…; adaptacion declarada, regla de T1-F06): union de las
#     altas de M3 (0.51.0: A11/A11b) y de T6 S2 (0.46.0-T6: FormAgil, RevisarVivienda, BotonSecundario y
#     useCerrarTecladoAlAbrir). Solo se suman los dos bloques de altas; ninguna regla ni entrada previa cambia y la
#     igualdad exacta de I13a se conserva.
# Version: 0.47.0 (F06 T6 · S4–S7-A, mandato MANDATO_F06-T6_S4S7_LAB_v1.2 45edfc8d…98e5 §1; ampliacion autorizada por
#     Moises el 2026-11-23, precedente adenda 01 de MANT 21): I1 da de alta SOLO las funciones productivas NUEVAS de
#     S4–S7-A que mencionan categoria_id (bloque «F06 T6 S4–S7-A» al final, cada alta con slice, funcion y motivo;
#     tabla ALTAS_I1_T6.md en la evidencia). Ninguna entrada existente se quita, renombra ni relaja; la logica de la
#     guarda no cambia. Discriminantes: M-I1-T6-A (consumidor nuevo sin registrar) y M-I1-T6-B (alta quitada), MUERTOS.
# Version: 0.53.0 (F06 0912D · integ-tren-b, mandato 190381b7…): integra t6-ux-agil (S4–S7-A y fila 76) con la pila ya integrada (S1–S3, apariencia, escala, N3 D3–D5) y M3; historiales unidos, sin otro cambio que la unión.
# Version: 0.54.0 (F06 0912D · integ-tren-b, mandato 190381b7… paso 5, adaptacion declarativa): I13a, registro de imports de
#     RegistroGastoScreen tras integrar la pila de apariencia: entran PanelDescartar/textoDescartar (t6-apariencia) y useEscala de
#     ../theme/tema (escala, AJ-SET-APA-04), y salen importe/tipo de ../theme/tokens (retirados por la escala). Las ramas de la
#     pila no actualizaron este registro (el test fallaba ya en t6-apariencia y siguientes). Igual en SelectorCategorias (solo
#     escala, 0148f58): entra useEscala de ../theme/tema y sale tipo de ../theme/tokens. La logica de la guarda no cambia.
# Version: 0.55.0 (F06 dictamen 22 · A3, mandato ad71a87e…, AJ-D22-02; solo pruebas): I6 admite, nominalmente, el punto
#   de SQL dinamico de 0912L A3 `(patrimonio/vistas/comun.py, participaciones)` (lectura de participaciones contratada en
#   §A3.2/A3.2 bis; matriz MATRIZ_ALTAS_A3_D22_v1.0). Su conjunto cerrado es la tupla literal de su guarda (`@assert`,
#   leida por AST). Nuevo test_i6b que acredita la seguridad de esa construccion: todo llamador pasa literales del
#   conjunto (ninguna fuente de identificador no autorizada), solo se interpolan `tabla`/`columna`, los valores van por
#   %s y la guarda precede a la ejecucion. El RLS del owner lo prueba test_382. El resto de I6 no cambia.
# Version: 0.55.0 (F06 0912L A1, mandato 7c343d8b…; contrato tanda A §A1.4 punto 4, R-04b-09): I1 registra las DOS
#     altas de app.alquileres.revision (04b W8/W10): la categoria de la version nueva de la regla de renta es COPIA de la
#     vigente (sin eleccion). I3-REGLAS se revalida sin cambio propio (fuente unica: la matriz de test_230 0.8.0) y gana
#     controles de revision.py (crear_version permitido solo alli). Ninguna otra regla ni entrada cambia.
# Version: 0.56.0 (F06 1220 SRV-1 · 17y; solo inventario): altas aditivas `marcar_vivienda_en_rama` (CATALOGO, compone
#   marcar_vivienda bajo advisory y un savepoint) y su ruta; COMANDOS la admite. marcar_vivienda sigue siendo el unico escritor.
# Version: 0.57.0 (F06 1222 ACC-154 · T-ACC-01b; solo pruebas): I13a registra los imports de RegistroGastoScreen.tsx tras BOTON-A (17bn/17bo): altas ('../components/OpcionesBotonA', 'OpcionBotonA') y ('../components/OpcionesBotonA', 'OpcionesBotonA'); baja de ('../components/Basicos', 'Segmentado'), que RegistroGastoScreen ya no importa. La igualdad exacta del conjunto se conserva; ningun otro registro cambia ni se debilita.
# ============================================================

from __future__ import annotations

import ast
import importlib
import pathlib
import re
import sys

RAIZ = pathlib.Path(__file__).resolve().parents[2]
BACKEND = RAIZ / "backend"
if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))

APP = BACKEND / "app"
FRONTERA = ("backend/app/api/", "backend/app/categorias/", "backend/app/magnitudes/", "backend/app/preferencias/")
TOKEN = "categoria_id"

# ------------------------------------------------------------------ registro
# (ruta, funcion) -> (clase, operacion, justificacion)
REGISTRO: dict[tuple[str, str], tuple[str, str, str]] = {
    # --- seed de ENV-DEV (F05 §26.4 Q8): solo desarrollo, sin valor certificador
    ("scripts/dev/bootstrap_dev_db.py", "_seed_asociaciones"): (
        "SEED_DEV", "seed ENV-DEV categoria_magnitudes", "SQL de desarrollo idempotente; nunca runtime"),
    # --- E2E web de desarrollo (corroboracion, no runtime): solo lectura de verificacion
    ("scripts/dev/e2e_vs01.py", "leer_bd"): ("R", "E2E VS-01 verificacion", "lee hecho_efectos.categoria_id del hecho registrado"),
    ("scripts/dev/e2e_regcat.py", "hechos_de"): ("R", "E2E REG-CAT verificacion", "lee categoria_id y hecho_magnitudes del hecho"),
    ("scripts/dev/e2e_regcat.py", "main"): ("R", "E2E REG-CAT", "compara el categoria_id leido con el esperado"),
    ("scripts/dev/e2e_regcat.py", "preparar_p7"): (
        "R", "E2E REG-CAT P7 fixture", "lee categoria_id del detalle de impacto para confirmar el deshabilitado por la API"),
    # --- frontera F05
    ("backend/app/api/elegibilidad_categoria.py", "validar_seleccion_categoria"): (
        "GUARDA", "F05-01 C-a", "guarda unica de elegibilidad (F05-D009 §23.3)"),
    ("backend/app/api/ejecucion_gasto_pagado.py", "registrar_gasto_pagado.operacion"): (
        "GUARDA", "VS-01 intencion", "invoca la guarda tras la identidad y antes de componer (I4)"),
    ("backend/app/api/traductor_gasto_pagado.py", "componer"): (
        "A_FRONTERA", "VS-01 -> OP-22", "sella categoria_id en el efecto GASTO; guardado por I4"),
    ("backend/app/api/dto_vs01.py", "CategoriaSeleccionada"): (
        "R", "DTO", "declaracion del estado CATEGORIA del wire"),
    ("backend/app/api/dto_vs01.py", "IntencionGastoPagado.categoria_id"): (
        "R", "DTO", "lectura derivada del estado categorial sellado"),
    ("backend/app/api/dto_categorias.py", "UsoCategoria"): (
        "R", "DTO", "respuesta de lectura"),
    ("backend/app/api/app.py", "create_app.uso_categoria"): (
        "R", "GET /v1/categorias/{id}/uso", "parametro de ruta de una lectura"),
    ("backend/app/categorias/lecturas.py", "uso_por_naturaleza"): (
        "R", "lectura S3", "recuento de uso historico (C06)"),
    ("backend/app/categorias/lecturas.py", "_magnitudes_por_categoria"): (
        "R", "lectura S6-C07", "magnitudes y capturabilidad por categoria (AJ-C07-08); no es autoridad"),
    ("backend/app/api/captura_magnitudes.py", "validar_magnitudes"): (
        "GUARDA", "F05-01 C07", "C07 servidor autoridad; invocada tras C-a y antes de componer (I4)"),
    ("backend/app/api/captura_magnitudes.py", "_asociaciones"): (
        "GUARDA", "F05-01 C07", "lectura FOR SHARE de las asociaciones de la categoria (AJ-C07-07)"),
    # --- catalogo S4 (escritor/lector de categorias_financieras)
    **{("backend/app/api/app.py", f"create_app.{n}"): ("CATALOGO", "ruta S4", "parametro de ruta del comando")
       for n in ("alta_categoria", "renombrar_categoria", "mover_categoria", "desactivar_categoria",
                 "reactivar_categoria", "ordenar_categoria", "ambito_categoria", "icono_categoria")},
    **{("backend/app/categorias/servicio.py", n): ("CATALOGO", f"C06 {n}", "comando del arbol bajo advisory (I8)")
       for n in ("alta", "renombrar", "mover", "ordenar", "cambiar_ambito", "desactivar", "reactivar",
                 "cambiar_icono", "_auditar", "_nodo", "_resultado")},
    **{("backend/app/categorias/repositorio.py", n): ("CATALOGO", f"repositorio {n}", "unico escritor del catalogo (I5)")
       for n in ("leer", "snapshot", "insertar", "actualizar")},
    # --- S7-MAG (F05-D020): catalogo de magnitudes y asociaciones
    **{("backend/app/api/app.py", f"create_app.{n}"): ("CATALOGO", "ruta S7-MAG", "parametro de ruta del comando")
       for n in ("asociar_magnitud", "obligatoria_magnitud", "retirar_magnitud", "reordenar_magnitudes")},
    **{("backend/app/api/app.py", f"create_app.{n}"): ("R", "respuesta S7-MAG", "copia categoria_id a la respuesta")
       for n in ("_asociacion", "_asociaciones")},
    **{("backend/app/api/dto_magnitudes.py", n): ("R", "DTO S7-MAG", "declaracion de campo de respuesta")
       for n in ("CategoriaDeMagnitud", "ResultadoAsociacionMagnitud", "ResultadoAsociacionesMagnitud")},
    ("backend/app/magnitudes/lecturas.py", "catalogo"): (
        "R", "GET /v1/magnitudes", "categorias asociadas a cada magnitud (AJ-S7MAG-08); no es autoridad"),
    **{("backend/app/magnitudes/repositorio.py", n): ("CATALOGO", f"repositorio S7-MAG {n}",
                                                      "unico escritor runtime de categoria_magnitudes (I9)")
       for n in ("asociaciones", "categorias_obligatorias_habilitadas", "insertar_asociacion")},
    **{("backend/app/magnitudes/servicio.py", n): ("CATALOGO", f"S7-MAG {n}", "comando de magnitudes bajo advisory (I8)")
       for n in ("asociar", "asociar.escrituras", "cambiar_obligatoria", "retirar", "reordenar", "deshabilitar",
                 "_categoria_bloqueada", "_asociacion_id_del_alta", "ResultadoAsociacion", "ResultadoAsociaciones")},
    # --- F05-02 B1 (F05-D026): preferencias de registro, clave de contexto categoria_id
    **{("backend/app/api/app.py", f"create_app.{n}"): ("PREFERENCIA", "ruta F05-02", "parametro de la ruta de preferencias")
       for n in ("alta_preferencia", "editar_preferencia", "propuesta_preferencias")},
    **{("backend/app/api/dto_preferencias.py", n): ("R", "DTO F05-02", "declaracion de campo de preferencia")
       for n in ("_Contenido", "PreferenciaNodo")},
    ("backend/app/preferencias/lecturas.py", "propuesta"): (
        "PREFERENCIA", "GET /v1/preferencias/propuesta", "contexto del resolver; solo lectura"),
    ("backend/app/preferencias/repositorio.py", "<modulo>"): (
        "PREFERENCIA", "columnas de preferencias_registro", "SELECT y lista de columnas"),
    ("backend/app/preferencias/repositorio.py", "insertar_preferencia"): (
        "PREFERENCIA", "INSERT preferencias_registro", "unico escritor runtime; tras el advisory PREFERENCIAS"),
    ("backend/app/preferencias/resolver.py", "<modulo>"): (
        "PREFERENCIA", "dimensiones operativas del resolver", "coincidencia exacta, sin herencia (AJ-D026-05)"),
    ("backend/app/preferencias/resolver.py", "resolver"): (
        "PREFERENCIA", "resolver por campo", "lectura de preferencias; no consume hecho_efectos"),
    **{("backend/app/preferencias/servicio.py", n): ("PREFERENCIA", f"F05-02 {n}", "writer de preferencias bajo advisory")
       for n in ("<modulo>", "_categoria_elegible", "_validar_valores", "_valores", "alta", "editar")},
    # --- F05-03 J2 §1.6 (PLANTILLA): plantillas de registro y capa plantilla de la propuesta
    **{("backend/app/api/app.py", f"create_app.{n}"): ("R", "ruta F05-03", "parametro de la ruta de plantillas")
       for n in ("alta_plantilla", "editar_plantilla", "propuesta_registro")},
    **{("backend/app/api/dto_plantillas.py", n): ("R", "DTO F05-03", "declaracion de campo de plantilla")
       for n in ("_ContenidoPlantilla", "PlantillaNodo")},
    ("backend/app/plantillas/repositorio.py", "<modulo>"): (
        "PLANTILLA", "columnas de plantillas_registro", "SELECT y lista de columnas"),
    ("backend/app/plantillas/repositorio.py", "insertar_plantilla"): (
        "PLANTILLA", "INSERT plantillas_registro", "unico escritor runtime; tras el advisory PLANTILLAS"),
    **{("backend/app/plantillas/servicio.py", n): ("PLANTILLA", f"F05-03 {n}", "writer de plantillas bajo advisory")
       for n in ("<modulo>", "_validar", "alta", "editar")},
    ("backend/app/plantillas/lecturas.py", "_avisos"): (
        "PLANTILLA", "lista de plantillas", "aviso de categoria no elegible hoy; solo lectura"),
    ("backend/app/plantillas/propuesta.py", "propuesta_registro"): (
        "PLANTILLA", "GET /v1/registro/propuesta", "capa plantilla; categoria explicita por la guarda C-a (lectura)"),
    # --- F05-03 J2 §1.8: onboarding de categorias sugeridas (writers de C06)
    ("backend/app/categorias/onboarding/__init__.py", "onboarding_categorias"): (
        "CATALOGO", "F05-03 onboarding", "alta y reordenar de C06 bajo el advisory CATEGORIAS; sin escritor propio"),
    # --- F05-04 J2 §1.7: registro de INGRESO (C-14 via OP-22)
    ("backend/app/api/dto_registro.py", "IntencionIngresoCobrado.categoria_id"): (
        "R", "DTO F05-04", "lectura derivada del estado categorial sellado"),
    ("backend/app/api/ejecucion_registro.py", "registrar_ingreso_cobrado.operacion"): (
        "GUARDA", "F05-04 intencion INGRESO", "C-a + C07 tras la identidad y antes de componer (I4)"),
    ("backend/app/api/ejecucion_registro.py", "validar_categoria_y_magnitudes"): (
        "GUARDA", "F05-04 C-a por tipo + C07", "invoca la guarda unica C-a y C07 en ese orden"),
    ("backend/app/api/traductor_registro.py", "componer_ingreso"): (
        "A_FRONTERA", "INGRESO -> OP-22", "sella categoria_id en el efecto INGRESO; guardado por I4"),
    # --- motor F04 (certificado, no se modifica)
    ("backend/app/core/modelos_efectos.py", "DatosEfecto"): ("R", "modelo", "campo del DTO interno"),
    ("backend/app/core/modelos_devolucion.py", "DatosDevolucion"): ("R", "modelo", "campo del DTO interno"),
    ("backend/app/core/modelos_suplemento.py", "DatosSuplemento"): ("R", "modelo", "campo del DTO interno"),
    ("backend/app/core/modelos_prevision.py", "DatosVersionRegla"): ("R", "modelo", "campo del DTO interno"),
    ("backend/app/core/modelos_prevision.py", "DatosPrevisionManual"): ("R", "modelo", "campo del DTO interno"),
    ("backend/app/repositories/efectos_repository.py", "<modulo>"): (
        "R", "tipos SQL", "mapa de columnas; la escritura se registra en la funcion"),
    ("backend/app/repositories/efectos_repository.py", "insertar_efecto_si_no_existe"): (
        "A_MOTOR", "primitiva INSERT hecho_efectos",
        "persiste lo que decide el llamador: OP-04/OP-18 (A_MOTOR), OP-13/OP-21 (B/P)"),
    ("backend/app/services/efectos_service.py", "EfectosService.registrar_efectos.operacion"): (
        "A_MOTOR", "OP-04", "efecto nuevo con la categoria declarada; guarda en frontera"),
    ("backend/app/services/efectos_service.py", "EfectosService._valores_efecto"): (
        "R", "OP-04 idempotencia", "comparacion de intencion en reintento"),
    ("backend/app/services/compuesto_service.py", "HechosCompuestosService._agregado_coincide"): (
        "R", "OP-22 identidad", "comparacion exacta del agregado (F04-D051)"),
    ("backend/app/patrimonio/compra.py", "agregado_coincide"): (
        "R", "C-COMPRA-01/03 identidad (F06 B2)", "comparador propio del replay de la compra: igualdad exacta del "
        "agregado (F04-D050, AJ-TR1-09); B2 nunca escribe categoria (VALOR_ACTIVO de adquisicion sin categoria)"),
    ("backend/app/hipotecas/comparador.py", "_p09_efecto_deuda"): (
        "R", "C-COMPRA-01 con hipoteca identidad (F06-01H, B2 v1.1)", "pieza 9 (efecto DEUDA de Hd) del comparador "
        "ampliado: igualdad exacta; Hd nunca lleva categoria (categoria_id NULL esperado)"),
    ("backend/app/services/suplementos_service.py", "SuplementosService.registrar.operacion"): (
        "A_MOTOR", "OP-18", "realidad suplementaria nueva con categoria declarada (no se presupone B)"),
    ("backend/app/services/devoluciones_service.py", "DevolucionesService.devolver.operacion"): (
        "B", "OP-13", "categoria heredada del efecto origen (D-194); superficie F05-06"),
    ("backend/app/services/correcciones_service.py", "<modulo>"): (
        "R", "OP-21", "lista cerrada de campos corregibles"),
    ("backend/app/services/correcciones_service.py", "CorreccionesService._crear_efectos"): (
        "P", "OP-21 reemplazo", "correccion de error de captura; A/B segun superficie F05-06"),
    ("backend/app/repositories/correcciones_repository.py", "<modulo>"): (
        "R", "OP-21", "tipos SQL de la correccion"),
    ("backend/app/repositories/correcciones_repository.py", "actualizar_efecto"): (
        "P", "OP-21 UPDATE", "puede conservar referencia historica (C04) o elegir otra; superficie F05-06"),
    ("backend/app/services/posiciones_service.py", "PosicionesService.condonar_derecho.extra"): (
        "R", "OP-12/condonacion", "categoria_id=None fijo"),
    ("backend/app/services/posiciones_service.py", "PosicionesService.condonar_obligacion.extra"): (
        "R", "condonacion de obligacion (F04-D052)", "INGRESO declarado, categoria_id=None fijo"),
    ("backend/app/services/posiciones_service.py", "PosicionesService._crear_delta"): (
        "R", "OP-12 delta", "categoria_id=None fijo"),
    ("backend/app/services/reglas_service.py", "ReglasService._insertar_version"): (
        "P", "regla_versiones", "expectativa configurada; superficie de reglas no contratada en F05-01"),
    ("backend/app/repositories/reglas_repository.py", "<modulo>"): ("R", "tipos SQL", "mapa de columnas"),
    ("backend/app/services/previsiones_service.py", "PrevisionesService.crear_manual.operacion"): (
        "P", "prevision manual", "expectativa; superficie no contratada en F05-01"),
    ("backend/app/services/previsiones_service.py", "PrevisionesService._materializar_ocurrencia"): (
        "B", "generacion", "snapshot de la version de regla ya configurada"),
    ("backend/app/services/previsiones_service.py", "PrevisionesService._regobernar"): (
        "B", "regobernanza", "snapshot de la version de regla ya configurada"),
    ("backend/app/services/previsiones_service.py", "PrevisionesService.materializar_complementaria.operacion"): (
        "B", "complementaria de medio mes (A2-03)", "snapshot de la version de regla ya configurada"),
    ("backend/app/services/previsiones_service.py", "PrevisionesService._snapshot_de_version"): (
        "R", "snapshot", "lectura de la version"),
    ("backend/app/repositories/previsiones_repository.py", "<modulo>"): ("R", "tipos SQL", "mapa de columnas"),
}
# F05-03/F05-04 J2+J3 §2.8 (alta aditiva): E2E web de J2+J3, solo lectura de
# categoria_id para verificar por UUID (solo base LOCAL desechable).
REGISTRO.update({
    ("scripts/dev/e2e_j2j3.py", "hecho"): ("R", "E2E J2+J3 verificacion", "lee categoria_id de los efectos del hecho por su UUID"),
    ("scripts/dev/e2e_j2j3.py", "main"): ("R", "E2E J2+J3", "compara el categoria_id leido con el esperado (arbol del onboarding)"),
})
REGISTRO.update({
    ("scripts/dev/e2e_f05_05.py", "main"): ("R", "E2E F05-05 K3", "lee categoria_id de tercero_afinidades y lo compara con el esperado"),
    ("scripts/dev/e2e_f05_05.py", "main.gasto"): ("R", "E2E F05-05 K3 preparacion", "envia la categoria del gasto por /v1/intenciones/gasto-pagado (writer publico, C-a en servidor)"),
})
REGISTRO.update({
    ("scripts/dev/e2e_f05_05_manual.py", "main"): ("R", "E2E F05-05 K4-A2", "lee categoria_id de tercero_afinidades y lo compara con el esperado"),
    ("scripts/dev/e2e_f05_05_manual.py", "main.gasto"): ("R", "E2E F05-05 K4-A2 preparacion", "envia la categoria del gasto por /v1/intenciones/gasto-pagado (writer publico, C-a en servidor)"),
})

CLASES = {"A_FRONTERA", "GUARDA", "A_MOTOR", "B", "P", "R", "CATALOGO", "SEED_DEV", "PREFERENCIA"}
# v0.40.0 (T2-F06 CAT-VIV; L-06): altas de CAT-VIV, ninguna entrada previa cambia.
REGISTRO.update({
    ("backend/app/api/elegibilidad_categoria.py", "exigir_propiedad"): (
        "GUARDA", "OBL-VIV-01", "lee asociada_vivienda bajo el FOR SHARE de C-a; invocada tras C-a y antes de componer"),
    ("backend/app/categorias/servicio.py", "marcar_vivienda"): (
        "CATALOGO", "C-CAT-VIV-01", "comando del arbol bajo advisory (I8); unico escritor de asociada_vivienda"),
    ("backend/app/categorias/servicio.py", "marcar_vivienda_en_rama"): (
        "CATALOGO", "17y SRV-1", "cascada del SI a las subcategorias; compone marcar_vivienda (unico escritor), advisory primero"),
    ("backend/app/api/app.py", "create_app.vivienda_rama_categoria"): (
        "CATALOGO", "ruta 17y SRV-1", "parametro de ruta de la cascada"),
    ("backend/app/api/app.py", "create_app.vivienda_categoria"): (
        "CATALOGO", "ruta C-CAT-VIV-01", "parametro de ruta del comando"),
    ("backend/app/actividad/lecturas.py", "aviso_vivienda_sin_propiedad"): (
        "R", "aviso R07 (OBL-VIV-01.6)", "lee la marca de la categoria de los efectos GASTO; no escribe"),
})
#: v0.12.0 (J2 §1.6): alta aditiva de la clase PLANTILLA.
CLASES = CLASES | {"PLANTILLA"}

# F05-05 K2 (F05-D035 §49.4 A1/A5; alta aditiva, ninguna regla ni entrada previa cambia):
#   SENAL     lectura de senales: consume hecho_efectos.categoria_id para contar
#             frecuencia/recencia y lee tercero_afinidades; nunca escribe ni entra
#             en un resolver de propuesta (I13 v2, test_i13_g).
#   AFINIDAD  writer y lectura de tercero_afinidades: usa categoria_id como clave de
#             la afinidad; lee la categoria FOR SHARE (R9); no escribe el catalogo.
CLASES = CLASES | {"SENAL", "AFINIDAD"}
REGISTRO.update({
    ("backend/app/senales/lecturas.py", "<modulo>"): (
        "SENAL", "SQL de senales", "frecuencia por categoria de efectos del tipo; afinidades del tercero"),
    ("backend/app/senales/lecturas.py", "_candidata"): ("SENAL", "candidata de senal", "copia categoria_id a la salida"),
    ("backend/app/afinidades/repositorio.py", "<modulo>"): ("AFINIDAD", "columnas de tercero_afinidades", "lista de columnas"),
    **{("backend/app/afinidades/repositorio.py", n): ("AFINIDAD", f"repositorio de afinidades {n}",
                                                     "unico escritor runtime de tercero_afinidades (test_182)")
       for n in ("leer", "leer_par", "leer_categoria_compartida", "insertar_afinidad")},
    **{("backend/app/afinidades/servicio.py", n): ("AFINIDAD", f"F05-05 afinidad {n}",
                                                  "writer bajo el advisory TERCEROS; categoria FOR SHARE (R9)")
       for n in ("alta", "baja")},
    ("backend/app/afinidades/lecturas.py", "detalle"): ("AFINIDAD", "GET /v1/terceros/{id}/afinidades", "lectura de guardadas e historial"),
    ("backend/app/api/app.py", "create_app.alta_afinidad"): ("R", "POST /v1/afinidades", "pasa categoria_id al writer de afinidades"),
    **{("backend/app/api/dto_f05_05.py", n): ("R", "DTO F05-05", "declaracion de campo")
       for n in ("CandidataCategoria", "AltaAfinidad", "AfinidadNodo", "AfinidadGuardada", "CategoriaHistorial")},
})
# F05-06 M4 (alta aditiva, adenda LANZAMIENTO_M4_CORR-F4-ENVDEV §1.2): impacto de desactivar una
# capacidad (A4), solo lectura; nunca escribe ni revalida la categoria.
REGISTRO.update({
    ("backend/app/capacidades/lecturas.py", "impacto"): (
        "R", "GET /v1/cuentas/{id}/capacidades/{capacidad}/impacto", "copia categoria_id de las preferencias afectadas"),
    ("backend/app/api/dto_capacidades.py", "PreferenciaAfectada"): ("R", "DTO F05-06 M4", "declaracion de campo"),
    ("scripts/dev/e2e_f05_06_m4.py", "main"): (
        "R", "E2E F05-06 M4 preparacion", "crea la preferencia de Hogar por /v1/preferencias (writer publico)"),
})
# F05-06 M2-B (alta aditiva, v0.25.0): preparacion del E2E de la devolucion contextual.
REGISTRO.update({
    ("scripts/dev/e2e_f05_06_m2.py", "compra"): (
        "R", "E2E F05-06 M2-B preparacion", "envia la categoria de la compra por /v1/intenciones/gasto-pagado (writer publico, C-a en servidor)"),
})
# F05-05 K2 §1.5 (alta aditiva): Actividad v0, solo lectura (R11); la categoria de la fila sale de los
# efectos GASTO/INGRESO y nunca se persiste nada.
REGISTRO.update({
    ("backend/app/actividad/lecturas.py", "<modulo>"): ("R", "SQL de busqueda de la Actividad", "coincidencia por nombre de categoria"),
    ("backend/app/actividad/lecturas.py", "_condiciones"): ("R", "filtro por categoria", "categoria (con subcategorias) de los efectos"),
    ("backend/app/actividad/lecturas.py", "_componer"): ("R", "fila de la Actividad", "categoria de los efectos GASTO/INGRESO; varias"),
    ("backend/app/api/app.py", "create_app.actividad"): ("R", "GET /v1/actividad", "parametro de filtro de una lectura"),
})
# F05-06 M5 §A2 (alta aditiva): lecturas de previsiones, solo SELECT; la categoria de la
# prevision se muestra y filtra candidatos; nunca se persiste.
REGISTRO.update({
    ("backend/app/previsiones/lecturas.py", "<modulo>"): (
        "R", "SQL de lecturas de previsiones", "categoria de la prevision y de los efectos candidatos"),
    ("backend/app/previsiones/lecturas.py", "_fila"): ("R", "fila de prevision", "categoria con ruta de la prevision"),
    ("backend/app/previsiones/lecturas.py", "candidatos"): (
        "R", "candidatos de «Ya lo registre»", "misma categoria de la prevision (filtro) y ruta del candidato"),
})

# F05-06 M2-A (alta aditiva, v0.24.0): devolucion contextual D-194. La categoria del efecto
# origen se lee y se pasa a OP-13, que la hereda (B en el motor); el adaptador no la elige.
REGISTRO.update({
    ("backend/app/api/ejecucion_devolucion.py", "<modulo>"): (
        "R", "SQL de efectos del origen (M2)", "lee categoria_id de los efectos GASTO del origen"),
    ("backend/app/api/ejecucion_devolucion.py", "registrar_devolucion.operacion"): (
        "R", "M2 -> OP-13", "pasa a OP-13 la categoria del efecto origen, que la hereda (D-194); sin seleccion nueva"),
    ("backend/app/api/ejecucion_devolucion.py", "contexto_devolucion"): (
        "R", "GET contexto de devolucion (M2)", "copia la categoria del origen para «De la compra»"),
    ("backend/app/api/dto_devolucion.py", "ContextoDevolucion"): ("R", "DTO F05-06 M2", "declaracion de campo"),
})

# F05-D052 C-03 (alta aditiva, v0.34.0): gasto reembolsable por OP-22 de una sola llamada.
REGISTRO.update({
    ("backend/app/api/dto_reembolsable.py", "IntencionGastoReembolsable.categoria_id"): (
        "R", "DTO F05-D052 C-03", "lectura derivada del estado categorial sellado"),
    ("backend/app/api/ejecucion_reembolsable.py", "registrar_gasto_reembolsable.operacion"): (
        "GUARDA", "F05-D052 C-03 intencion", "C-a + C07 tras la identidad y antes de componer (I4)"),
    ("backend/app/api/ejecucion_reembolsable.py", "componer_gasto_reembolsable"): (
        "A_FRONTERA", "C-03 -> OP-22", "sella categoria_id en el efecto GASTO; guardado por I4"),
    ("backend/app/api/ejecucion_reembolsable.py", "nombre_posicion"): (
        "R", "F05-D052 C-03", "lee el nombre de la categoria para nombrar la posicion (§66.2); no decide nada"),
})

# F05-06 M3 (alta aditiva, v0.27.0): gasto compartido por OP-22 de una sola llamada.
REGISTRO.update({
    ("backend/app/api/dto_reparto.py", "IntencionGastoCompartido.categoria_id"): (
        "R", "DTO F05-06 M3", "lectura derivada del estado categorial sellado"),
    ("backend/app/api/ejecucion_reparto.py", "registrar_gasto_compartido.operacion"): (
        "GUARDA", "F05-06 M3 intencion", "C-a + C07 tras la identidad y antes de componer (I4)"),
    ("backend/app/api/ejecucion_reparto.py", "componer_gasto_compartido"): (
        "A_FRONTERA", "M3 -> OP-22", "sella categoria_id en el efecto GASTO; guardado por I4"),
})

REGISTRO.update({
    ("backend/app/actividad/edicion.py", "_categoria_v3"): (
        "R", "F05-06 M1 v1.1 lectura", "categoria actual del efecto de V3 para mostrarla; informativa"),
    ("backend/app/api/dto_edicion.py", "CategoriaEdicion"): ("R", "DTO M1 v1.1", "respuesta de lectura"),
    ("backend/app/api/dto_edicion.py", "IntencionCorregirCategoriaV3"): (
        "R", "DTO M1 v1.1", "wire de la lista blanca; C-a + C07 en el adaptador"),
    ("backend/app/api/ejecucion_categoria_v3.py", "<modulo>"): (
        "GUARDA", "Q9 (a) lista blanca", "CAMPOS_V3_CORREGIBLES: unico campo de efecto que llega a OP-21"),
    ("backend/app/api/ejecucion_categoria_v3.py", "_cambios"): (
        "GUARDA", "Q9 (a) lista blanca", "solo categoria_id hacia OP-21; otro campo -> ENTRADA_INVALIDA"),
    ("backend/app/api/ejecucion_categoria_v3.py", "_identidad"): (
        "R", "identidad M1 v1.1", "compara la categoria auditada con la pedida (idempotencia)"),
    ("scripts/dev/e2e_f05_06_m1.py", "estado"): (
        "R", "E2E M1 v1.1 verificacion", "lee hecho_efectos.categoria_id del registro de V3 (oraculo de P5)"),
    ("backend/app/api/ejecucion_categoria_v3.py", "corregir_categoria_v3.operacion"): (
        "A_FRONTERA", "V3 -> OP-21 (lista blanca)", "sella categoria_id en el efecto unico tras C-a + C07 (I4-V3)"),
    ("scripts/dev/e2e_f05_gate_g2.py", "categoria_de_efectos"): (
        "R", "E2E F05-GATE G2 verificacion", "lee la categoria de los efectos del hecho (oraculo fisico)"),
    ("scripts/dev/e2e_f05_gate_g5.py", "main"): (
        "R", "E2E F05-GATE G5 verificacion", "lee categoria_magnitudes por categoria_id (oraculo de MAG)"),
    ("scripts/dev/e2e_f05_d052_a_prima.py", "main"): (
        "R", "E2E F05-D052 A' verificacion", "compara la categoria del payload enviado con la elegida (oraculo)"),
})

#: Servicios del motor que la frontera NO puede referenciar (I3): tienen
#: caminos A_MOTOR, B o P con categoria. OP-22 es la unica puerta.
SERVICIOS_VEDADOS_EN_FRONTERA = (
    "EfectosService", "SuplementosService", "DevolucionesService", "CorreccionesService",
    "ReglasService", "PrevisionesService", "insertar_efecto_si_no_existe", "actualizar_efecto",
    "CorreccionTesoreriaService", "AnulacionTesoreriaService",
)
#: Excepcion I3 ACOTADA (v0.24.0, F05-06 M2-A §A2): fichero -> servicios autorizados. La devolucion
#: compone OP-13 + OP-05 en una transaccion del adaptador por mandato; la categoria la hereda OP-13.
EXCEPCIONES_I3: dict[str, frozenset[str]] = {
    "backend/app/api/ejecucion_devolucion.py": frozenset({"DevolucionesService", "EfectosService"}),
    # F04-R2 R2-B (v0.26.0): capacidad de la cuenta nueva (§2.1.5) + OP-21P/OP-21T en una transaccion.
    "backend/app/api/ejecucion_correccion.py": frozenset({"CorreccionTesoreriaService"}),
    # F04-R2 R2-C (v0.27.0): OP-03P desde el adaptador interno, sin ruta HTTP (§2.3.10).
    "backend/app/api/ejecucion_anulacion.py": frozenset({"AnulacionTesoreriaService"}),
    # F05-06 M3 (v0.28.0, tras el rebase sobre R2-C): «Corregir reparto» = OP-21 con whitelist (solo importes; nunca
    # categoria_id ni tipo_efecto), con la guarda REPARTO_CAMBIA_POSICIONES del motor.
    "backend/app/api/ejecucion_reparto.py": frozenset({"CorreccionesService"}),
    # F05-06 M5 (v0.29.0): OP-17 suelto, omitir y OP-10 + OP-17; I3-M5 limita los metodos.
    "backend/app/api/ejecucion_prevision.py": frozenset({"PrevisionesService"}),
    # F05-06 M1 v1.1 (v0.32.0, Q9 opcion (a)): «Corregir categoria» de V3 = OP-21 con lista blanca {categoria_id}.
    "backend/app/api/ejecucion_categoria_v3.py": frozenset({"CorreccionesService"}),
}

#: Construcciones con nombre de tabla dinamico (I6): (ruta, funcion) ->
#: (modulo, atributo del conjunto cerrado, justificacion).
DINAMICAS_AUTORIZADAS: dict[tuple[str, str], tuple[str, str, str]] = {
    ("backend/app/repositories/posiciones_repository.py", "existe_registro"): (
        "app.repositories.posiciones_repository", "TABLAS_CON_ID", "SELECT 1 por identidad; lista blanca"),
    ("backend/app/repositories/contexto_repository.py", "leer_registro"): (
        "app.repositories.contexto_repository", "TABLAS_CONTEXTO", "SELECT por id; conjunto cerrado"),
    ("backend/app/repositories/compuesto_repository.py", "leer"): (
        "app.repositories.compuesto_repository", "TABLAS_IDENTIDAD", "SELECT por identidad OP-22"),
    ("backend/app/repositories/compuesto_repository.py", "identidades_del_agregado"): (
        "app.repositories.compuesto_repository", "FILTROS_AGREGADO", "SELECT de ids del agregado OP-22"),
    # D22 (AJ-D22-02): 0912L A3, lectura de participaciones (§A3.2/A3.2 bis). El conjunto cerrado es la tupla literal
    # de la guarda `assert (tabla, columna) in (...)` de la funcion; test_i6b acredita su origen cerrado.
    ("backend/app/patrimonio/vistas/comun.py", "participaciones"): (
        "app.patrimonio.vistas.comun", "@assert", "SELECT de participaciones por ids; pares literales cerrados"),
}

#: D22 (AJ-D22-02): pares (tabla, columna) que admite `participaciones` y fichero:funcion de su guarda.
PARTICIPACIONES = ("backend/app/patrimonio/vistas/comun.py", "participaciones")
PARES_PARTICIPACIONES = {("entidad_participaciones", "entidad_id"), ("cuenta_participaciones", "cuenta_id")}

#: Escritores autorizados de categorias_financieras (I5): exactamente el
#: repositorio del paquete S4.
ESCRITORES_CATALOGO: dict[tuple[str, str], str] = {
    ("backend/app/categorias/repositorio.py", "insertar"): "INSERT del alta",
    ("backend/app/categorias/repositorio.py", "actualizar"): "UPDATE de columnas editables",
}
SERVICIO = "backend/app/categorias/servicio.py"
PRIMITIVAS_ESCRITURA = {"insertar", "actualizar"}
COMANDOS = ("alta", "renombrar", "mover", "ordenar", "cambiar_ambito", "desactivar", "reactivar", "cambiar_icono",
            "reordenar", "marcar_vivienda", "marcar_vivienda_en_rama",  # v0.40.0; 0.56.0 (SRV-1, 17y): T2-F06 CAT-VIV (C-CAT-VIV-01)
            "marcar_alquiler")  # v0.47.0: F06-04a M2 B1 (RN-14, escritor nominal del codigo ALQUILER)
ICONOS = "backend/app/categorias/iconos.py"


# ------------------------------------------------------------------ utilidades
def _rel(p: pathlib.Path) -> str:
    return p.relative_to(RAIZ).as_posix()


#: Herramientas de test dentro de scripts/dev que NO se ejecutan en runtime y
#: contienen, como texto, los mutantes que este inventario debe detectar.
EXCLUIDOS: dict[str, str] = {
    "scripts/dev/mutantes_f05_01.py": "arnes de mutacion F05-01 (D-181): los mutantes son texto",
    "scripts/dev/mutantes_f05_02.py": "arnes de mutacion F05-02 (D-181): los mutantes son texto",
    "scripts/dev/mutantes_f05_j2j3.py": "arnes de mutacion F05-03/F05-04 J2J3 (D-181): los mutantes son texto",
    "scripts/dev/mutantes_f05_05.py": "arnes de mutacion F05-05 K3 (D-181): los mutantes son texto",
    "scripts/dev/mutantes_f05_06_m1_v3.py": "arnes de mutacion F05-06 M1 v1.1 (lista blanca V3): los mutantes son texto",
    # F06 T1-F06 UX-1 · MANT (H-B2-01; regla v2 de T1-F06, `5b54258a…`).
    "scripts/dev/mutantes_f06_t1_ux1.py": "arnes de mutacion UX-1 de T1-F06: los mutantes son texto",
}


def _productivos_py() -> list[pathlib.Path]:
    candidatos = sorted(p for p in APP.rglob("*.py")) + sorted((RAIZ / "scripts" / "dev").rglob("*.py"))
    return [p for p in candidatos if _rel(p) not in EXCLUIDOS]


def _menciona(nodo: ast.AST) -> bool:
    for n in ast.walk(nodo):
        if isinstance(n, ast.Constant) and isinstance(n.value, str) and TOKEN in n.value:
            return True
        if isinstance(n, ast.Name) and n.id == TOKEN:
            return True
        if isinstance(n, ast.Attribute) and n.attr == TOKEN:
            return True
        if isinstance(n, ast.arg) and n.arg == TOKEN:
            return True
        if isinstance(n, ast.keyword) and n.arg == TOKEN:
            return True
    return False


def _apariciones(ruta: pathlib.Path) -> set[str]:
    """Nombres cualificados de funcion/clase (o '<modulo>') cuyo cuerpo
    PROPIO menciona `categoria_id` (sin contar funciones anidadas)."""
    arbol = ast.parse(ruta.read_bytes().decode("utf-8"))
    hallados: set[str] = set()

    def visitar(nodo: ast.AST, pila: list[str]) -> None:
        for hijo in ast.iter_child_nodes(nodo):
            if isinstance(hijo, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                nueva = pila + [hijo.name]
                if isinstance(hijo, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    args = hijo.args.args + hijo.args.kwonlyargs + hijo.args.posonlyargs
                    if any(a.arg == TOKEN for a in args):
                        hallados.add(".".join(nueva))
                visitar(hijo, nueva)
            elif _menciona(hijo):
                hallados.add(".".join(pila) or "<modulo>")

    visitar(arbol, [])
    return hallados


def _funciones(arbol: ast.AST):
    def rec(nodo, pila):
        for hijo in ast.iter_child_nodes(nodo):
            if isinstance(hijo, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                q = pila + [hijo.name]
                yield ".".join(q), hijo
                yield from rec(hijo, q)

    yield from rec(arbol, [])


def _nodo(ruta: str, qual: str) -> ast.AST:
    arbol = ast.parse((RAIZ / ruta).read_bytes().decode("utf-8"))
    for q, n in _funciones(arbol):
        if q == qual:
            return n
    raise AssertionError(f"{ruta}:{qual} no existe")


# ------------------------------------------------------------------ I1 / I2
def test_i1_toda_aparicion_de_categoria_id_esta_registrada():
    encontradas = {(_rel(p), q) for p in _productivos_py() for q in _apariciones(p)}
    sin_registrar = sorted(encontradas - set(REGISTRO))
    obsoletas = sorted(set(REGISTRO) - encontradas)
    assert not sin_registrar, f"consumidores/escritores de categoria_id sin clasificar: {sin_registrar}"
    assert not obsoletas, f"entradas del registro que ya no existen: {obsoletas}"


def test_i2_clases_validas_y_justificadas():
    for clave, (clase, operacion, justificacion) in REGISTRO.items():
        assert clase in CLASES, clave
        assert operacion.strip() and justificacion.strip(), clave


# ------------------------------------------------------------------ I3
def test_i3_frontera_solo_r_guarda_o_a_frontera():
    for (ruta, qual), (clase, _, _) in REGISTRO.items():
        if ruta.startswith(FRONTERA):
            assert clase in {"R", "GUARDA", "A_FRONTERA", "CATALOGO", "PREFERENCIA"}, (ruta, qual, clase)


def test_i3_frontera_no_referencia_servicios_con_caminos_a_b_o_p():
    for p in _productivos_py():
        ruta = _rel(p)
        if not ruta.startswith(FRONTERA):
            continue
        arbol = ast.parse(p.read_bytes().decode("utf-8"))
        nombres = {n.id for n in ast.walk(arbol) if isinstance(n, ast.Name)}
        nombres |= {n.attr for n in ast.walk(arbol) if isinstance(n, ast.Attribute)}
        for imp in (n for n in ast.walk(arbol) if isinstance(n, ast.ImportFrom)):
            nombres |= {a.name for a in imp.names}
        vedados = sorted((nombres & set(SERVICIOS_VEDADOS_EN_FRONTERA)) - EXCEPCIONES_I3.get(ruta, frozenset()))
        assert not vedados, f"{ruta} alcanza el motor sin pasar por OP-22: {vedados}"


# ------------------------------------------------------------------ I4
def _llamadas(nodo: ast.AST, nombre: str) -> list[ast.Call]:
    return [
        n for n in ast.walk(nodo)
        if isinstance(n, ast.Call)
        and ((isinstance(n.func, ast.Name) and n.func.id == nombre)
             or (isinstance(n.func, ast.Attribute) and n.func.attr == nombre))
    ]


def test_i4_guarda_tras_identidad_y_antes_de_componer():
    fn = _nodo("backend/app/api/ejecucion_gasto_pagado.py", "registrar_gasto_pagado.operacion")
    guardas = _llamadas(fn, "validar_seleccion_categoria")
    composiciones = _llamadas(fn, "componer")
    assert len(guardas) == 1 and len(composiciones) == 1
    assert guardas[0].lineno < composiciones[0].lineno, "la guarda debe preceder a componer"
    # La guarda vive dentro de `if not ya_materializada:` (identidad antes).
    padres = [
        n for n in ast.walk(fn)
        if isinstance(n, ast.If) and any(g is c for g in ast.walk(n) for c in guardas)
    ]
    assert any(
        isinstance(i.test, ast.UnaryOp) and isinstance(i.test.op, ast.Not)
        and isinstance(i.test.operand, ast.Name) and i.test.operand.id == "ya_materializada"
        for i in padres
    ), "la guarda no esta subordinada al reconocimiento de identidad"


def test_i4_componer_tiene_un_unico_llamador_productivo():
    llamadores = []
    for p in _productivos_py():
        arbol = ast.parse(p.read_bytes().decode("utf-8"))
        for q, n in _funciones(arbol):
            if any(True for _ in _llamadas_directas(n, "componer")):
                llamadores.append((_rel(p), q))
    assert llamadores == [("backend/app/api/ejecucion_gasto_pagado.py", "registrar_gasto_pagado.operacion")]


def _llamadas_directas(fn: ast.AST, nombre: str):
    """Llamadas en el cuerpo propio (sin funciones anidadas)."""
    pila = list(ast.iter_child_nodes(fn))
    while pila:
        n = pila.pop()
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Lambda)):
            continue
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == nombre:
            yield n
        pila.extend(ast.iter_child_nodes(n))


def test_i4_c07_tras_la_guarda_y_antes_de_componer():
    fn = _nodo("backend/app/api/ejecucion_gasto_pagado.py", "registrar_gasto_pagado.operacion")
    guardas = _llamadas(fn, "validar_seleccion_categoria")
    c07 = _llamadas(fn, "validar_magnitudes")
    composiciones = _llamadas(fn, "componer")
    assert len(c07) == 1, "C07 debe invocarse exactamente una vez"
    assert guardas[0].lineno < c07[0].lineno < composiciones[0].lineno, "orden guarda -> C07 -> componer"
    padres = [
        n for n in ast.walk(fn)
        if isinstance(n, ast.If) and any(g is c07[0] for g in ast.walk(n))
    ]
    assert any(
        isinstance(i.test, ast.UnaryOp) and isinstance(i.test.op, ast.Not)
        and isinstance(i.test.operand, ast.Name) and i.test.operand.id == "ya_materializada"
        for i in padres
    ), "C07 no esta subordinada al reconocimiento de identidad (AJ-C07-04)"


def test_i4_c07_solo_se_invoca_desde_la_ejecucion():
    llamadores = []
    for p in _productivos_py():
        arbol = ast.parse(p.read_bytes().decode("utf-8"))
        for q, n in _funciones(arbol):
            if any(True for _ in _llamadas_directas(n, "validar_magnitudes")):
                llamadores.append((_rel(p), q))
    # v0.13.0 (J2 §1.7): alta del segundo llamante productivo (registro de INGRESO).
    assert sorted(llamadores) == sorted([("backend/app/api/ejecucion_gasto_pagado.py", "registrar_gasto_pagado.operacion"),
                                         ("backend/app/api/ejecucion_registro.py", "validar_categoria_y_magnitudes")])


def test_i4_ingreso_guarda_tras_identidad_y_antes_de_componer():
    """J2 §1.7: mismo contrato I4 en el registro de INGRESO."""
    fn = _nodo("backend/app/api/ejecucion_registro.py", "registrar_ingreso_cobrado.operacion")
    guardas = _llamadas(fn, "validar_categoria_y_magnitudes")
    composiciones = _llamadas(fn, "componer_ingreso")
    assert len(guardas) == 1 and len(composiciones) == 1
    assert guardas[0].lineno < composiciones[0].lineno
    padres = [n for n in ast.walk(fn) if isinstance(n, ast.If) and any(g is guardas[0] for g in ast.walk(n))]
    assert any(isinstance(i.test, ast.UnaryOp) and isinstance(i.test.op, ast.Not)
               and isinstance(i.test.operand, ast.Name) and i.test.operand.id == "ya_materializada" for i in padres)
    aux = _nodo("backend/app/api/ejecucion_registro.py", "validar_categoria_y_magnitudes")
    c_a, c07 = _llamadas(aux, "validar_seleccion_categoria"), _llamadas(aux, "validar_magnitudes")
    assert len(c_a) == 1 and len(c07) == 1 and c_a[0].lineno < c07[0].lineno
    llamadores = []
    for p in _productivos_py():
        for q, n in _funciones(ast.parse(p.read_bytes().decode("utf-8"))):
            if any(True for _ in _llamadas_directas(n, "componer_ingreso")):
                llamadores.append((_rel(p), q))
    assert llamadores == [("backend/app/api/ejecucion_registro.py", "registrar_ingreso_cobrado.operacion")]


# ------------------------------------------------------------------ I5
_ESCRITURA = re.compile(
    r"\b(INSERT\s+INTO|UPDATE|DELETE\s+FROM|MERGE\s+INTO|TRUNCATE(\s+TABLE)?)\s+(ONLY\s+)?(gapto\s*\.\s*)?\"?categorias_financieras\b",
    re.IGNORECASE,
)
_BORRADO = re.compile(r"\b(DELETE\s+FROM|TRUNCATE)\b[^;]*categorias_financieras", re.IGNORECASE | re.DOTALL)


def _textos_productivos():
    for p in _productivos_py():
        yield p, p.read_bytes().decode("utf-8")
    for p in sorted((RAIZ / "mobile" / "src").rglob("*")):
        if p.suffix in {".ts", ".tsx", ".js", ".jsx"}:
            yield p, p.read_bytes().decode("utf-8")


def test_i5_escritores_de_categorias_financieras():
    encontrados = set()
    for p, texto in _textos_productivos():
        if _ESCRITURA.search(texto):
            encontrados.add(_rel(p))
    autorizados = {ruta for ruta, _ in ESCRITORES_CATALOGO}
    assert encontrados <= autorizados, f"escritor de categorias_financieras no autorizado: {sorted(encontrados - autorizados)}"


def test_i5_delete_writers_cero():
    for p, texto in _textos_productivos():
        assert not _BORRADO.search(texto), f"DELETE/TRUNCATE de categorias_financieras en {_rel(p)}"


def test_i5_escrituras_solo_en_las_funciones_autorizadas():
    ruta = "backend/app/categorias/repositorio.py"
    texto = (RAIZ / ruta).read_bytes().decode("utf-8")
    arbol = ast.parse(texto)
    lineas = texto.splitlines()
    con_escritura = set()
    for q, n in _funciones(arbol):
        cuerpo = "\n".join(lineas[n.lineno - 1:n.end_lineno])
        if re.search(r"\b(INSERT\s+INTO|UPDATE)\s+gapto\.categorias_financieras", cuerpo):
            con_escritura.add((ruta, q))
    assert con_escritura == set(ESCRITORES_CATALOGO)


# ------------------------------------------------------------------ I9
def _escritura_de(tabla: str) -> re.Pattern:
    return re.compile(
        r"\b(INSERT\s+INTO|UPDATE|DELETE\s+FROM|MERGE\s+INTO|TRUNCATE(\s+TABLE)?)\s+(ONLY\s+)?(gapto\s*\.\s*)?\"?"
        + tabla + r"\b",
        re.IGNORECASE,
    )


#: Escritores autorizados de hecho_magnitudes: primitivas certificadas F04.
ESCRITORES_HECHO_MAGNITUDES = {
    ("backend/app/repositories/contexto_repository.py", "insertar_magnitud"),
    ("backend/app/repositories/contexto_repository.py", "eliminar_magnitud"),
    ("backend/app/repositories/contexto_repository.py", "actualizar_magnitud"),
}


#: Writers SQL de desarrollo (SEED_DEV, F05 §26.4): escritores de desarrollo
#: de magnitudes / categoria_magnitudes, sin valor certificador.
ESCRITORES_SEED_DEV = {
    "magnitudes": {("scripts/dev/bootstrap_dev_db.py", "_seed_magnitudes")},
    "categoria_magnitudes": {("scripts/dev/bootstrap_dev_db.py", "_seed_asociaciones")},
}
#: Escritores RUNTIME (S7-MAG, D-MAG-08): exactamente el repositorio de magnitudes.
REPO_MAGNITUDES = "backend/app/magnitudes/repositorio.py"
ESCRITORES_RUNTIME = {
    "magnitudes": {(REPO_MAGNITUDES, "insertar_magnitud"), (REPO_MAGNITUDES, "actualizar_magnitud")},
    "categoria_magnitudes": {(REPO_MAGNITUDES, "insertar_asociacion"), (REPO_MAGNITUDES, "actualizar_asociacion"),
                             (REPO_MAGNITUDES, "eliminar_asociacion")},
}
#: Operaciones autorizadas por (tabla, funcion): DELETE runtime de magnitudes = 0.
OPERACIONES_RUNTIME = {
    ("magnitudes", "insertar_magnitud"): {"INSERT"},
    ("magnitudes", "actualizar_magnitud"): {"UPDATE"},
    ("categoria_magnitudes", "insertar_asociacion"): {"INSERT"},
    ("categoria_magnitudes", "actualizar_asociacion"): {"UPDATE"},
    ("categoria_magnitudes", "eliminar_asociacion"): {"DELETE"},
}


def _con_escritura(ruta: str, patron: re.Pattern) -> set[tuple[str, str]]:
    """Funciones HOJA (sin funciones anidadas) de `ruta` cuyo cuerpo escribe la tabla."""
    texto = (RAIZ / ruta).read_bytes().decode("utf-8")
    lineas = texto.splitlines()
    return {(ruta, q) for q, n in _funciones(ast.parse(texto))
            if not isinstance(n, ast.ClassDef) and patron.search("\n".join(lineas[n.lineno - 1:n.end_lineno]))
            and not any(isinstance(h, (ast.FunctionDef, ast.AsyncFunctionDef)) for h in ast.iter_child_nodes(n))}


def test_i9_escritores_de_magnitudes_y_asociaciones_registro_cerrado():
    for tabla in ("magnitudes", "categoria_magnitudes"):
        patron = _escritura_de(tabla)
        encontrados = sorted(_rel(p) for p, texto in _textos_productivos() if patron.search(texto))
        autorizados = sorted({ruta for ruta, _ in ESCRITORES_SEED_DEV[tabla] | ESCRITORES_RUNTIME[tabla]})
        assert encontrados == autorizados, f"escritor de {tabla} no autorizado (D-MAG-08): {encontrados}"
        assert not any(r.startswith("mobile/") for r in encontrados)
        assert {r for r in encontrados if r.startswith("backend/")} == {REPO_MAGNITUDES}, tabla
        for ruta in autorizados:
            esperado = {x for x in ESCRITORES_SEED_DEV[tabla] | ESCRITORES_RUNTIME[tabla] if x[0] == ruta}
            assert _con_escritura(ruta, patron) == esperado, (tabla, ruta)


def test_i9_operaciones_por_tabla_y_sin_delete_runtime_de_magnitudes():
    texto = (RAIZ / REPO_MAGNITUDES).read_bytes().decode("utf-8")
    lineas = texto.splitlines()
    for q, n in _funciones(ast.parse(texto)):
        cuerpo = "\n".join(lineas[n.lineno - 1:n.end_lineno])
        for tabla in ("magnitudes", "categoria_magnitudes"):
            ops = {m.group(1).split()[0].upper() for m in _escritura_de(tabla).finditer(cuerpo)}
            if ops:
                assert ops == OPERACIONES_RUNTIME[(tabla, q)], (tabla, q, ops)
    borrado = re.compile(r"\b(DELETE\s+FROM|TRUNCATE)\s+(TABLE\s+)?(ONLY\s+)?(gapto\s*\.\s*)?\"?magnitudes\b",
                         re.IGNORECASE)
    for p, contenido in _textos_productivos():
        if _rel(p).startswith("backend/"):
            assert not borrado.search(contenido), f"DELETE runtime de magnitudes en {_rel(p)}"


def test_i9_r17_unidad_y_precision_no_editables():
    texto = (RAIZ / REPO_MAGNITUDES).read_bytes().decode("utf-8")
    assert not re.search(r"UPDATE\s+gapto\.magnitudes\s+SET[^\"]*(unidad_default|precision_decimales)", texto)
    repo = importlib.import_module("app.magnitudes.repositorio")
    assert repo.COLUMNAS_EDITABLES_MAGNITUD == frozenset({"nombre", "enabled"})
    assert repo.COLUMNAS_EDITABLES_ASOCIACION == frozenset({"obligatoria", "orden"})


def test_i9_el_modulo_de_magnitudes_no_escribe_categorias_financieras():
    for p in sorted((APP / "magnitudes").rglob("*.py")):
        assert not _ESCRITURA.search(p.read_bytes().decode("utf-8")), _rel(p)


def test_i9_escritores_de_hecho_magnitudes_solo_f04():
    patron = _escritura_de("hecho_magnitudes")
    hallados = set()
    for p in _productivos_py():
        texto = p.read_bytes().decode("utf-8")
        if not patron.search(texto):
            continue
        lineas = texto.splitlines()
        for q, n in _funciones(ast.parse(texto)):
            if not isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            if patron.search("\n".join(lineas[n.lineno - 1:n.end_lineno])):
                hallados.add((_rel(p), q))
    assert hallados == ESCRITORES_HECHO_MAGNITUDES, sorted(hallados ^ ESCRITORES_HECHO_MAGNITUDES)
    for ruta, _ in hallados:
        assert not ruta.startswith(FRONTERA), ruta


# ------------------------------------------------------------------ I8
def _nombre_llamada(c: ast.Call) -> str | None:
    if isinstance(c.func, ast.Attribute):
        return c.func.attr
    if isinstance(c.func, ast.Name):
        return c.func.id
    return None


def test_i8_todo_comando_toma_el_advisory_primero():
    for qual in COMANDOS:
        fn = _nodo(SERVICIO, qual)
        primera = fn.body[0]
        assert (isinstance(primera, ast.Expr) and isinstance(primera.value, ast.Call)
                and _nombre_llamada(primera.value) == "tomar_advisory"), f"{qual} no toma el advisory primero"


def test_i8_toda_funcion_que_escribe_es_un_comando_con_advisory():
    arbol = ast.parse((RAIZ / SERVICIO).read_bytes().decode("utf-8"))
    for q, n in _funciones(arbol):
        if not isinstance(n, ast.FunctionDef):
            continue
        llamadas = {_nombre_llamada(c) for c in ast.walk(n) if isinstance(c, ast.Call)}
        if llamadas & (PRIMITIVAS_ESCRITURA | {"_escribir"}) and q not in ("_escribir",):
            assert q in COMANDOS, f"{q} escribe el catalogo sin ser un comando con advisory"


def test_i8_primitivas_de_escritura_solo_desde_el_servicio():
    for p in _productivos_py():
        ruta = _rel(p)
        if ruta in (SERVICIO, "backend/app/categorias/repositorio.py"):
            continue
        arbol = ast.parse(p.read_bytes().decode("utf-8"))
        for c in ast.walk(arbol):
            if isinstance(c, ast.Call) and isinstance(c.func, ast.Attribute) and c.func.attr in PRIMITIVAS_ESCRITURA:
                if isinstance(c.func.value, ast.Name) and c.func.value.id in ("repo", "repositorio"):
                    raise AssertionError(f"{ruta} invoca una primitiva de escritura del catalogo")
        texto = p.read_bytes().decode("utf-8")
        if ruta == SERVICIO_MAG:
            continue  # uso acotado de categorias/repositorio.py: test_i8_magnitudes_solo_advisory_y_lectura_de_categorias
        assert "categorias.repositorio" not in texto and "categorias import repositorio" not in texto, ruta


SERVICIO_MAG = "backend/app/magnitudes/servicio.py"
ONBOARDING = "backend/app/categorias/onboarding/__init__.py"


def test_i8_onboarding_solo_comandos_de_c06():
    """J2 §1.8: el onboarding no importa categorias/repositorio.py; toma el
    advisory con el helper de servicio.py y escribe solo con alta y
    reordenar (sin camino de escritura propio)."""
    arbol = ast.parse((RAIZ / ONBOARDING).read_bytes().decode("utf-8"))
    comandos = {c.attr for c in ast.walk(arbol) if isinstance(c, ast.Attribute)
                and isinstance(c.value, ast.Name) and c.value.id == "serv_cat"}
    assert comandos <= {"alta", "reordenar", "tomar_advisory_del_catalogo", "Rechazo"}, comandos
    texto = (RAIZ / ONBOARDING).read_bytes().decode("utf-8")
    assert not re.search(r"\b(INSERT\s+INTO|UPDATE|DELETE\s+FROM)\b", texto)
PRIMITIVAS_ESCRITURA_MAG = {"insertar_magnitud", "actualizar_magnitud", "insertar_asociacion",
                            "actualizar_asociacion", "eliminar_asociacion"}
COMANDOS_MAG = ("asociar", "cambiar_obligatoria", "retirar", "reordenar", "renombrar", "deshabilitar", "rehabilitar")
#: Helpers internos de escritura: solo se invocan desde comandos (o entre si).
HELPERS_ESCRITURA_MAG = {"_escribir", "_escribir_orden", "_actualizar", "_comando"}


def _sin_docstring(fn: ast.FunctionDef) -> list[ast.stmt]:
    cuerpo = list(fn.body)
    if cuerpo and isinstance(cuerpo[0], ast.Expr) and isinstance(cuerpo[0].value, ast.Constant) \
            and isinstance(cuerpo[0].value.value, str):
        cuerpo = cuerpo[1:]
    return cuerpo


def test_i8_magnitudes_todo_comando_toma_el_advisory_primero():
    for qual in COMANDOS_MAG:
        primera = _sin_docstring(_nodo(SERVICIO_MAG, qual))[0]
        assert (isinstance(primera, ast.Expr) and isinstance(primera.value, ast.Call)
                and _nombre_llamada(primera.value) == "tomar_advisory"), f"{qual} no toma el advisory primero"


def test_i8_magnitudes_solo_los_comandos_escriben():
    arbol = ast.parse((RAIZ / SERVICIO_MAG).read_bytes().decode("utf-8"))
    publicas = {n.name for n in arbol.body if isinstance(n, ast.FunctionDef) and not n.name.startswith("_")}
    assert publicas == set(COMANDOS_MAG), sorted(publicas ^ set(COMANDOS_MAG))
    for q, n in _funciones(arbol):
        if not isinstance(n, ast.FunctionDef):
            continue
        llamadas = {_nombre_llamada(c) for c in ast.walk(n) if isinstance(c, ast.Call)}
        if llamadas & (PRIMITIVAS_ESCRITURA_MAG | HELPERS_ESCRITURA_MAG):
            raiz = q.split(".")[0]
            assert raiz in COMANDOS_MAG or raiz in HELPERS_ESCRITURA_MAG, f"{q} escribe sin ser un comando con advisory"
    # Los helpers de escritura solo los invocan comandos (o sus anidadas) u otros helpers.
    for q, n in _funciones(arbol):
        if isinstance(n, ast.FunctionDef) and q.split(".")[0] not in set(COMANDOS_MAG) | HELPERS_ESCRITURA_MAG:
            llamadas = {_nombre_llamada(c) for c in ast.walk(n) if isinstance(c, ast.Call)}
            assert not llamadas & HELPERS_ESCRITURA_MAG, q


def test_i8_primitivas_de_magnitudes_solo_desde_su_servicio():
    # F04 tiene primitivas homonimas de hecho_magnitudes (contexto_repository): el control es
    # que ningun otro modulo importe el repositorio de magnitudes y que, dentro del paquete, solo
    # el servicio invoque sus primitivas.
    for p in sorted((APP / "magnitudes").rglob("*.py")):
        ruta = _rel(p)
        if ruta in (SERVICIO_MAG, REPO_MAGNITUDES):
            continue
        arbol = ast.parse(p.read_bytes().decode("utf-8"))
        assert not any(isinstance(c, ast.Call) and isinstance(c.func, ast.Attribute)
                       and c.func.attr in PRIMITIVAS_ESCRITURA_MAG for c in ast.walk(arbol)), ruta
    for p in _productivos_py():
        ruta = _rel(p)
        if ruta in (SERVICIO_MAG, REPO_MAGNITUDES):
            continue
        texto = p.read_bytes().decode("utf-8")
        assert "magnitudes.repositorio" not in texto and "magnitudes import repositorio" not in texto, ruta


def test_i8_magnitudes_solo_advisory_y_lectura_bloqueante_de_categorias():
    arbol = ast.parse((RAIZ / SERVICIO_MAG).read_bytes().decode("utf-8"))
    usados = {n.attr for n in ast.walk(arbol)
              if isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name) and n.value.id == "repo_cat"}
    assert usados == {"tomar_advisory", "leer"}, usados
    lecturas = [c for c in ast.walk(arbol) if isinstance(c, ast.Call) and isinstance(c.func, ast.Attribute)
                and isinstance(c.func.value, ast.Name) and c.func.value.id == "repo_cat" and c.func.attr == "leer"]
    assert lecturas and all(any(k.arg == "bloquear" and getattr(k.value, "value", None) is True for k in c.keywords)
                            for c in lecturas), "la categoria se lee sin FOR NO KEY UPDATE (R16)"


def test_i8_columnas_editables_incluyen_icon_key():
    repo = importlib.import_module("app.categorias.repositorio")
    # v0.40.0 (T2-F06 CAT-VIV, 0353): asociada_vivienda, SOLO para marcar_vivienda (discriminante abajo).
    # v0.47.0 (F06-04a M2 B1, RN-14): codigo, SOLO para marcar_alquiler (discriminante abajo).
    assert repo.COLUMNAS_EDITABLES == frozenset({"nombre", "parent_id", "orden", "enabled", "ambito", "icon_key",
                                                 "asociada_vivienda", "codigo"})
    texto = (RAIZ / SERVICIO).read_bytes().decode("utf-8")
    lineas = texto.splitlines()
    for q, n in _funciones(ast.parse(texto)):
        cuerpo = "\n".join(lineas[n.lineno - 1:n.end_lineno])
        if q not in ("marcar_vivienda", "marcar_alquiler"):
            assert "asociada_vivienda" not in cuerpo, f"{q} toca asociada_vivienda (solo marcar_vivienda)"
    fn = _nodo(SERVICIO, "marcar_vivienda")
    escrituras = [c for c in ast.walk(fn) if isinstance(c, ast.Call) and _nombre_llamada(c) == "actualizar"]
    assert len(escrituras) == 1 and isinstance(escrituras[0].args[2], ast.Dict)
    assert [k.value for k in escrituras[0].args[2].keys] == ["asociada_vivienda"]
    # v0.47.0: marcar_alquiler LEE asociada_vivienda (candidata) y escribe SOLO `codigo`, una vez; ninguna otra
    # funcion del servicio escribe `codigo`.
    fn = _nodo(SERVICIO, "marcar_alquiler")
    escrituras = [c for c in ast.walk(fn) if isinstance(c, ast.Call) and _nombre_llamada(c) == "actualizar"]
    assert len(escrituras) == 1 and isinstance(escrituras[0].args[2], ast.Dict)
    assert [k.value for k in escrituras[0].args[2].keys] == ["codigo"]
    for q, n in _funciones(ast.parse(texto)):
        if q == "marcar_alquiler":
            continue
        for c in ast.walk(n):
            if (isinstance(c, ast.Call) and _nombre_llamada(c) == "actualizar" and len(c.args) > 2
                    and isinstance(c.args[2], ast.Dict)):
                assert "codigo" not in [getattr(k, "value", None) for k in c.args[2].keys], f"{q} escribe codigo"


# ------------------------------------------------------------------ I10
_SQL = re.compile(r"\b(SELECT|INSERT|UPDATE|DELETE|MERGE|TRUNCATE)\b|\bgapto\s*\.", re.IGNORECASE)


def test_i10_biblioteca_de_iconos_sin_sql_ni_escritores():
    texto = (RAIZ / ICONOS).read_bytes().decode("utf-8")
    arbol = ast.parse(texto)
    for n in ast.walk(arbol):
        if isinstance(n, ast.Constant) and isinstance(n.value, str):
            assert not _SQL.search(n.value), f"SQL en la biblioteca de iconos: {n.value!r}"
    importados = {a.name for i in ast.walk(arbol) if isinstance(i, (ast.Import, ast.ImportFrom)) for a in i.names}
    modulos = {i.module for i in ast.walk(arbol) if isinstance(i, ast.ImportFrom)}
    assert importados <= {"annotations"} and modulos <= {"__future__"}, (importados, modulos)
    llamadas = {_nombre_llamada(c) for c in ast.walk(arbol) if isinstance(c, ast.Call)}
    assert not llamadas & (PRIMITIVAS_ESCRITURA | {"uno", "execute", "_escribir"}), llamadas


def test_i10_alta_y_cambiar_icono_validan_con_la_biblioteca_antes_de_escribir():
    for qual in ("alta", "cambiar_icono"):
        fn = _nodo(SERVICIO, qual)
        validaciones = _llamadas(fn, "icono_valido")
        escrituras = _llamadas(fn, "_escribir")
        assert len(validaciones) == 1 and len(escrituras) == 1, qual
        assert validaciones[0].lineno < escrituras[0].lineno, f"{qual} escribe antes de validar el icono"


# ------------------------------------------------------------------ I6
_DINAMICA = re.compile(r"gapto\s*\.\s*\{|Identifier\(\s*[\"']gapto[\"']|[\"']gapto\.[\"']\s*\+")
_TROCEO = re.compile(
    r"[\"']categoria[s]?_?[\"']\s*\+|\+\s*[\"']_?id[\"']|categorias?_\{|[\"']categorias_[\"']\s*\+|[\"']financieras[\"']"
)


def test_i6_sql_de_tabla_dinamica_solo_en_lista_blanca():
    halladas = set()
    for p in _productivos_py():
        arbol = ast.parse(p.read_bytes().decode("utf-8"))
        lineas = p.read_bytes().decode("utf-8").splitlines()
        for q, n in _funciones(arbol):
            if not isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            cuerpo = "\n".join(lineas[n.lineno - 1:n.end_lineno])
            propias = [f for f in ast.walk(n) if isinstance(f, (ast.FunctionDef, ast.AsyncFunctionDef)) and f is not n]
            if propias:
                continue
            if _DINAMICA.search(cuerpo):
                halladas.add((_rel(p), q))
    assert halladas == set(DINAMICAS_AUTORIZADAS), f"SQL de tabla dinamica no autorizado: {sorted(halladas ^ set(DINAMICAS_AUTORIZADAS))}"
    for (ruta, qual), (modulo, atributo, _) in DINAMICAS_AUTORIZADAS.items():
        conjunto = _conjunto_de_guarda(ruta, qual) if atributo == "@assert" else getattr(importlib.import_module(modulo), atributo)
        assert "categorias_financieras" not in conjunto, (ruta, qual)
        cuerpo = "\n".join(
            (RAIZ / ruta).read_bytes().decode("utf-8").splitlines()[_nodo(ruta, qual).lineno - 1:_nodo(ruta, qual).end_lineno]
        )
        for linea in cuerpo.splitlines():
            if _DINAMICA.search(linea):
                assert re.search(r"SELECT", linea, re.IGNORECASE), (ruta, qual, linea)


def _guarda_inicial(nodo: ast.AST) -> ast.stmt:
    return next(x for x in nodo.body if not (isinstance(x, ast.Expr) and isinstance(x.value, ast.Constant)))


def _conjunto_de_guarda(ruta: str, qual: str) -> set[str]:
    """D22: tablas del conjunto cerrado escrito como tupla literal en la PRIMERA sentencia `assert (a, b) in (...)`."""
    guarda = _guarda_inicial(_nodo(ruta, qual))
    assert isinstance(guarda, ast.Assert) and isinstance(guarda.test, ast.Compare), (ruta, qual, "sin guarda inicial")
    assert isinstance(guarda.test.ops[0], ast.In), (ruta, qual)
    return {t for t, _c in ast.literal_eval(guarda.test.comparators[0])}


def test_i6b_participaciones_identificador_cerrado_y_valores_parametrizados():
    """D22 AJ-D22-02: el identificador de tabla de `participaciones` sale SOLO de constantes cerradas."""
    ruta, qual = PARTICIPACIONES
    nodo = _nodo(ruta, qual)
    # (a) la guarda es la primera sentencia y su conjunto es exactamente el autorizado (sin categorias_financieras)
    guarda = _guarda_inicial(nodo)
    assert isinstance(guarda, ast.Assert), "la guarda de pares cerrados no es la primera sentencia"
    assert ast.unparse(guarda.test.left) == "(tabla, columna)", ast.unparse(guarda.test)
    assert set(ast.literal_eval(guarda.test.comparators[0])) == PARES_PARTICIPACIONES
    # (c) la unica ejecucion interpola solo `tabla` y `columna`; los valores viajan por %s
    ejecuciones = [c for c in ast.walk(nodo) if isinstance(c, ast.Call) and isinstance(c.func, ast.Attribute)
                   and c.func.attr in ("execute", "uno", "ejecutar")]
    assert len(ejecuciones) == 1, [ast.unparse(c) for c in ejecuciones]
    sql, params = ejecuciones[0].args[0], ejecuciones[0].args[1:]
    interpolados = {ast.unparse(v.value) for v in ast.walk(sql) if isinstance(v, ast.FormattedValue)}
    assert interpolados == {"tabla", "columna"}, interpolados
    literales = "".join(v.value for v in ast.walk(sql) if isinstance(v, ast.Constant) and isinstance(v.value, str))
    assert "= ANY(%s)" in literales, literales
    assert len(params) == 1 and ast.unparse(params[0]) == "(ids,)", [ast.unparse(x) for x in params]
    # (d) la guarda precede a la ejecucion
    assert guarda.lineno < ejecuciones[0].lineno
    # (b) TODO llamador de backend/app pasa (tabla, columna) como literales del conjunto: ninguna variable, atributo,
    #     f-string, concatenacion ni parametro de entrada (fuente de identificador no autorizada)
    #     Se resuelven los alias del modulo `app.patrimonio.vistas.comun` en cada fichero; una referencia a la funcion
    #     que no sea una llamada directa (alias, getattr, paso como valor) tambien es fuente no autorizada.
    llamadas = 0
    for p in _productivos_py():
        arbol = ast.parse(p.read_bytes().decode("utf-8"))
        modulos, directas = set(), {"participaciones"} if _rel(p) == ruta else set()
        for i in ast.walk(arbol):
            if isinstance(i, ast.ImportFrom) and i.module == "app.patrimonio.vistas":
                modulos |= {a.asname or a.name for a in i.names if a.name == "comun"}
            elif isinstance(i, ast.ImportFrom) and i.module == "app.patrimonio.vistas.comun":
                directas |= {a.asname or a.name for a in i.names if a.name in ("participaciones", "*")}
            elif isinstance(i, ast.Import):
                modulos |= {a.asname or a.name for a in i.names if a.name == "app.patrimonio.vistas.comun"}
        assert "*" not in directas, (_rel(p), "import * de comun")
        llamadas_fn = set()
        for c in ast.walk(arbol):
            if isinstance(c, ast.Call):
                f = c.func
                if (isinstance(f, ast.Attribute) and f.attr == "participaciones" and isinstance(f.value, ast.Name)
                        and f.value.id in modulos) or (isinstance(f, ast.Name) and f.id in directas):
                    llamadas_fn.add(id(f))
                else:
                    continue
            else:
                es_ref = (isinstance(c, ast.Attribute) and c.attr == "participaciones" and isinstance(c.value, ast.Name)
                          and c.value.id in modulos) or (isinstance(c, ast.Name) and c.id in directas
                                                         and isinstance(c.ctx, ast.Load))
                assert not (es_ref and id(c) not in llamadas_fn),                     f"referencia indirecta a participaciones en {_rel(p)}:{c.lineno}: {ast.unparse(c)}"
                continue
            llamadas += 1
            assert len(c.args) >= 3 and not c.keywords, (_rel(p), c.lineno, ast.unparse(c))
            t, col = c.args[1], c.args[2]
            assert isinstance(t, ast.Constant) and isinstance(col, ast.Constant),                 f"fuente de identificador no autorizada en {_rel(p)}:{c.lineno}: {ast.unparse(c)}"
            assert (t.value, col.value) in PARES_PARTICIPACIONES, (_rel(p), c.lineno, t.value, col.value)
    assert llamadas >= 1


def test_i6_sin_literales_troceados():
    for p, texto in _textos_productivos():
        assert not _TROCEO.search(texto), f"literal de categoria construido por piezas en {_rel(p)}"


def test_exclusiones_cerradas_y_existentes():
    """La lista de exclusiones es cerrada: cada entrada existe y es un arnes
    de mutacion, nunca codigo que el backend importe."""
    for ruta, motivo in EXCLUIDOS.items():
        assert (RAIZ / ruta).is_file() and motivo.strip(), ruta
        assert ruta.startswith("scripts/dev/mutantes_"), ruta
    for p in APP.rglob("*.py"):
        texto = p.read_bytes().decode("utf-8")
        assert "mutantes_f05_01" not in texto, _rel(p)


# ------------------------------------------------------------------ I7
#: Menciones de `categoria_id` en el cliente movil (registro cerrado, S6-WIRE): la
#: app SELLA la categoria en el wire de §28.2 y LEE el uso de una categoria.
#: Nunca escribe categorias_financieras (eso es I5, que sigue sin el cliente).
MENCIONES_CLIENTE: dict[str, str] = {
    "mobile/src/domain/intencion.ts": "sella {estado:'CATEGORIA', categoria_id, magnitudes} (A_FRONTERA via VS-01; C-a en servidor)",
    "mobile/src/api/cliente.ts": "tipo de lectura de GET /v1/categorias/{id}/uso y detalle de impacto de deshabilitar magnitud (R)",
    "mobile/src/domain/magnitud.ts": "tipo del catalogo GET /v1/magnitudes (categorias de cada magnitud) y su vista neutra (R)",
    "mobile/src/domain/preferencias.ts": "lee la categoria sellada y la clave de contexto de las preferencias (F05-02 B2, R)",
    "mobile/src/screens/PreferenciasAjustesScreen.tsx": "Ajustes > Preferencias: muestra y envia la clave de categoria de la preferencia por /v1/preferencias (F05-02 B3, R)",
}
# F05-03/F05-04 J2 §2.5 (alta aditiva): plantillas en el cliente; leen y envian la
# clave de categoria de la plantilla por /v1/plantillas (escritor: servicio de
# plantillas, C-a en servidor). Ninguno escribe categorias_financieras.
MENCIONES_CLIENTE.update({
    "mobile/src/domain/maestros.ts": "resumen de una plantilla: lee su categoria_id para mostrar el nombre (F05-04 J2 §2.5, R)",
    "mobile/src/domain/plantillas.ts": "formulario y contenido completo de la plantilla: su categoria_id propuesto (F05-04 J2 §2.5, R; escribe la plantilla, no la categoria)",
    "mobile/src/screens/PlantillasAjustesScreen.tsx": "Ajustes > Plantillas: muestra la categoria propuesta y su aviso de no disponible (F05-04 J2 §2.5, R)",
    "mobile/src/components/GuardarPlantilla.tsx": "«Guardar como plantilla» del exito: envia la categoria del registro como propuesta de la plantilla (F05-04 J2 §2.4, R)",
    "mobile/src/domain/inicio.ts": "accesos de Inicio: lee la categoria de la plantilla para su icono (F05-04 J3 §2.1, R)",
})
# F05-06 M5 §B1 (alta aditiva): registro desde la prevision.
MENCIONES_CLIENTE.update({
    "mobile/src/domain/prevision.ts": "registro desde la prevision: sella {estado:'CATEGORIA', categoria_id, magnitudes} con la "
                                      "categoria de la prevision, propuesta visible «De la previsión» que el usuario puede "
                                      "quitar (D-PREV-03; A_FRONTERA via OP-22, C-a en servidor)",
})
# F05-06 M5 SWIPE2 (alta aditiva): «Repetir hoy» de la Actividad.
MENCIONES_CLIENTE.update({
    "mobile/src/domain/repetir.ts": "«Repetir hoy»: sella {estado:'CATEGORIA', categoria_id, magnitudes:[]} con la categoria del "
                                    "registro repetido, por la ruta de registro del tipo (A_FRONTERA via OP-22, C-a en servidor; R)",
})
# F05-06 M1 v1.1 (alta aditiva; Q9 opcion (a)): «Corregir categoria» de V3.
MENCIONES_CLIENTE.update({
    "mobile/src/domain/edicion.ts": "«Corregir categoria» de V3: payload de la lista blanca {categoria_id} por "
                                    "/v1/hechos/{id}/corregir-categoria (A_FRONTERA via OP-21; C-a y C07 en servidor)",
    "mobile/src/screens/ActividadScreen.tsx": "«Corregir categoria» de V3: lee la categoria actual del efecto para marcarla en el "
                                              "selector (R); el envio lo compone domain/edicion",
})


def test_i7_cliente_movil_sin_menciones_sin_registrar():
    menciones = sorted(
        _rel(p) for p, t in _textos_productivos()
        if p.suffix in {".ts", ".tsx", ".js", ".jsx"} and (TOKEN in t or "categorias_financieras" in t)
    )
    assert menciones == sorted(MENCIONES_CLIENTE), menciones
    for ruta, texto in ((r, (RAIZ / r).read_bytes().decode("utf-8")) for r in MENCIONES_CLIENTE):
        assert "categorias_financieras" not in texto, ruta


# ------------------------------------------------------------------ I11
_RUTA_POR_NODO = re.compile(r"/orden\b")


def test_i11_reordenar_solo_por_la_ruta_atomica():
    """F05-D012 §26.3: prohibido reordenar con N llamadas al comando por nodo.
    La ruta /{id}/orden (S4) solo aparece en su declaracion de app.py; ningun
    otro codigo productivo ni el cliente movil la invoca."""
    usos = []
    for p, texto in _textos_productivos():
        for linea in texto.splitlines():
            if linea.lstrip().startswith(("#", "//", "*", "/*")):
                continue
            if _RUTA_POR_NODO.search(linea):
                usos.append((_rel(p), linea.strip()))
    assert usos == [("backend/app/api/app.py", '@app.post("/v1/categorias/{categoria_id}/orden", **_R)')], usos
    app_py = (RAIZ / "backend" / "app" / "api" / "app.py").read_bytes().decode("utf-8")
    assert app_py.count('"/v1/categorias/reordenar"') == 1
    comandos = [n for n in ast.walk(_nodo(SERVICIO, "reordenar")) if isinstance(n, ast.For)]
    assert len(comandos) == 1, "reordenar: un unico bucle de escritura sobre las filas que cambian"


# ------------------------------------------------------------------ I12
ESTADO_RETIRADO = "NO_CAPTURADA" + "_LEGACY"


def test_i12_estado_de_compatibilidad_retirado_del_codigo_y_del_cliente():
    """S6-WIRE (F05 §26.2 AJ-03): ninguna peticion ordinaria genera el estado de
    compatibilidad; su literal no sobrevive en el codigo ni en comentarios."""
    candidatos = sorted(APP.rglob("*.py")) + sorted((RAIZ / "mobile" / "src").rglob("*")) + [RAIZ / "mobile" / "App.tsx"]
    apariciones = [_rel(p) for p in candidatos
                   if p.is_file() and p.suffix in {".py", ".ts", ".tsx", ".js", ".jsx"}
                   and ESTADO_RETIRADO in p.read_bytes().decode("utf-8")]
    assert apariciones == [], apariciones


# ------------------------------------------------------------------ I13 (P7 · N4, AJ-P7BAT-05)
REG = "mobile/src/screens/RegistroGastoScreen.tsx"
SEL = "mobile/src/components/SelectorCategorias.tsx"
DOM = "mobile/src/domain/categoria.ts"
CLI = "mobile/src/api/cliente.ts"
INT = "mobile/src/domain/intencion.ts"
CAMINO_CATEGORIAL = (REG, SEL, DOM, CLI)

_IMPORT = re.compile(r"^import\s+(?P<tipo>type\s+)?(?P<cl>[\s\S]*?)\s+from\s+'(?P<mod>[^']+)';", re.MULTILINE)
_IMPORT_LINEA = re.compile(r"^import\b", re.MULTILINE)
_IMPORT_DINAMICO = re.compile(r"\bimport\s*\(|\brequire\s*\(")


def _texto(ruta: str) -> str:
    return (RAIZ / ruta).read_bytes().decode("utf-8")


def _imports_ts(texto: str) -> set[tuple[str, str]]:
    """(modulo, nombre importado) de cada sentencia `import ... from '...'`."""
    out: set[tuple[str, str]] = set()
    for m in _IMPORT.finditer(texto):
        clausula, nombres = m["cl"].strip(), []
        llaves = re.search(r"\{([\s\S]*)\}", clausula)
        if llaves:
            nombres += [n.strip() for n in llaves[1].split(",") if n.strip()]
            clausula = clausula[: llaves.start()] + clausula[llaves.end():]
        nombres += [n.strip() for n in clausula.split(",") if n.strip()]
        for n in nombres:
            out.add((m["mod"], ("type " if m["tipo"] else "") + re.sub(r"\s+", " ", n)))
    return out


#: Registro CERRADO de imports del camino de resolucion categorial (fijado tras
#: inspeccion de c06d219). Ninguno es un resolver de propuesta ni de ranking.
IMPORTS_CAMINO: dict[str, set[tuple[str, str]]] = {
    REG: {
        ("../api/cliente", "type ClienteApi"), ("../api/cliente", "type CuentaPago"),
        ("../components/Basicos", "BotonPrimario"), ("../components/Basicos", "BotonTexto"),
        ("../components/Basicos", "Chip"), ("../components/Basicos", "EstadoDato"),
        ("../components/Basicos", "Velo"),
        ("../components/OpcionesBotonA", "OpcionBotonA"), ("../components/OpcionesBotonA", "OpcionesBotonA"),
        ("../components/SelectorCategorias", "BotonSecundario"), ("../components/SelectorCategorias", "CargaArbol"),
        ("../components/SelectorCategorias", "IconoCategoriaVista"), ("../components/SelectorCategorias", "SelectorCategorias"),
        ("../domain/categoria", "CategoriaNodo"), ("../domain/categoria", "MagnitudCategoria"),
        ("../domain/categoria", "construirArbol"), ("../domain/categoria", "elegibleParaGasto"),
        ("../domain/categoria", "magnitudesPedibles"), ("../domain/categoria", "motivoNoSeleccionable"),
        ("../domain/categoria", "rutaTexto"), ("../domain/categoria", "visibleEnRegistro"),
        ("../domain/fechas", "ayer"), ("../domain/fechas", "ddmmaaaaAIso"), ("../domain/fechas", "fechaCortaIso"),
        ("../domain/fechas", "isoADdmmaaaa"), ("../domain/fechas", "isoLocal"),
        ("../domain/importe", "formatearEur"), ("../domain/importe", "parsearImporte"),
        ("../domain/intencion", "Borrador"), ("../domain/intencion", "Errores"),
        ("../domain/intencion", "SeleccionCategoria"), ("../domain/intencion", "borradorInicial"),
        ("../domain/intencion", "esFechaIso"), ("../domain/intencion", "validar"),
        ("../domain/magnitud", "conservarMagnitudes"), ("../domain/magnitud", "descartadas"),
        # F05-02 B2 (alta aditiva): preferencias de registro (cuenta y presupuestable; nunca categoria).
        ("../components/GuardarPreferencia", "GuardarPreferencia"),
        ("../domain/preferencias", "type IndicePreferencias"), ("../domain/preferencias", "type PropuestaVista"),
        ("../domain/preferencias", "aplicarPropuesta"), ("../domain/preferencias", "categoriaRechazadaEnPropuesta"),
        ("../domain/preferencias", "datosRecordables"), ("../domain/preferencias", "TEXTO_CATEGORIA_NO_DISPONIBLE"),
        ("../domain/preferencias", "faltanPreferencias"), ("../domain/preferencias", "indexar"),
        ("../domain/preferencias", "propuestaAplicable"), ("../domain/preferencias", "SIN_PROPUESTA"),
        ("../domain/preferencias", "TEXTO_ELEGIDA"), ("../domain/preferencias", "textoOrigen"),
        ("../domain/preferencias", "valoresPropuestos"),
        ("../state/useEnvioGasto", "useEnvioGasto"), ("../theme/tema", "useTema"),
        ("../theme/tokens", "TACTIL_MIN"), ("../theme/tokens", "espacio"), ("../theme/tokens", "importe"),
        ("../theme/tokens", "radio"), ("../theme/tokens", "tipo"),
        ("@expo/vector-icons", "Ionicons"),
        ("react", "React"), ("react", "useCallback"), ("react", "useEffect"), ("react", "useMemo"),
        ("react", "useRef"), ("react", "useState"),
        ("react-native", "KeyboardAvoidingView"), ("react-native", "Platform"), ("react-native", "Pressable"),
        ("react-native", "ScrollView"), ("react-native", "StyleSheet"), ("react-native", "Text"),
        ("react-native", "TextInput"), ("react-native", "View"),
        ("react-native-safe-area-context", "useSafeAreaInsets"),
    },
    SEL: {
        ("../domain/categoria", "Arbol"), ("../domain/categoria", "CategoriaNodo"), ("../domain/categoria", "ancestros"),
        ("../domain/categoria", "hijosDe"), ("../domain/categoria", "tieneDescendienteElegible"),
        ("../theme/iconosCategoria", "glifoDe"), ("../theme/tema", "useTema"),
        ("../theme/tokens", "TACTIL_MIN"), ("../theme/tokens", "espacio"), ("../theme/tokens", "radio"), ("../theme/tokens", "tipo"),
        ("./Basicos", "BotonPrimario"), ("./Basicos", "BotonTexto"),
        ("@expo/vector-icons", "Ionicons"),
        ("react", "React"), ("react", "useMemo"), ("react", "useState"),
        ("react-native", "Pressable"), ("react-native", "ScrollView"), ("react-native", "StyleSheet"),
        ("react-native", "Text"), ("react-native", "View"),
        ("react-native-safe-area-context", "useSafeAreaInsets"),
    },
    DOM: set(),  # modulo puro: sin imports
    CLI: {
        ("../domain/categoria", "type Ambito"), ("../domain/categoria", "type CategoriaNodo"),
        ("../domain/intencion", "type PayloadGastoPagado"), ("../domain/magnitud", "type MagnitudCatalogo"),
    },
}

# F05-03/F05-04 J2 §2.2–§2.4 (alta aditiva): registro por tipo. Hoja de tipos,
# tercero, contexto, «No lo sé», plantilla y exito. `aplicarCamposPlantilla` es
# la UNICA via nueva que fija una categoria sin el selector: aplica la categoria
# que propone la PLANTILLA que el usuario eligio (§45.3, decision explicita del
# usuario), solo sobre una categoria PENDIENTE o puesta por esa plantilla
# (test_i13_f). No es un resolver de propuesta ni de ranking.
IMPORTS_CAMINO[REG] = IMPORTS_CAMINO[REG] | {
    ("../components/Contextos", "FormularioContexto"), ("../components/Contextos", "SelectorContexto"),
    ("../components/GuardarPlantilla", "GuardarPlantilla"), ("../components/HojaTipos", "HojaTipos"),
    ("../components/SelectorTercero", "SelectorTercero"), ("../domain/categoria", "elegible"),
    ("../domain/intencion", "esDesconocida"), ("../domain/preferencias", "datosRecordablesTipo"),
    ("../domain/preferencias", "faltanPreferenciasTipo"), ("../domain/preferencias", "propuestaAplicableTipo"),
    ("../domain/registro", "TITULO_TAREA"), ("../domain/registro", "TipoRegistro"),
    ("../domain/registro", "aplicarCamposPlantilla"), ("../domain/registro", "avisoCambioDeTipo"),
    ("../domain/registro", "avisosPlantilla"), ("../domain/registro", "borradorTrasCambioDeTipo"),
    ("../domain/registro", "cambioDeTipo"), ("../domain/registro", "categoriaDePlantilla"),
    ("../domain/registro", "notaCanonica"), ("../domain/registro", "quitarPlantilla"),
    ("../domain/registro", "tituloExito"), ("../domain/registro", "tituloRegistro"),
}


def test_i13_a_imports_del_camino_categorial_registro_cerrado():
    """I13a: cualquier import nuevo (o uno registrado que desaparece) en el
    camino de resolucion categorial del cliente hace fallar el test."""
    assert sorted(IMPORTS_CAMINO) == sorted(CAMINO_CATEGORIAL)
    for ruta in CAMINO_CATEGORIAL:
        texto = _texto(ruta)
        assert not _IMPORT_DINAMICO.search(texto), f"import dinamico o require en {ruta}"
        assert len(_IMPORT_LINEA.findall(texto)) == len(_IMPORT.findall(texto)), f"sentencia import no reconocida en {ruta}"
        assert _imports_ts(texto) == IMPORTS_CAMINO[ruta], (ruta, sorted(_imports_ts(texto) ^ IMPORTS_CAMINO[ruta]))


_ESTADO_LITERAL = re.compile(r"estado:\s*'(CATEGORIA|SIN_CATEGORIA|PENDIENTE)'")
_CAMPO_CATEGORIA = re.compile(r"\bcategoria:\s")

#: Registro CERRADO de las lineas de RegistroGastoScreen que construyen un estado
#: categorial o escriben el campo `categoria` del borrador (fijado tras inspeccion).
SITIOS_ESTADO_CATEGORIAL: dict[str, str] = {
    "setB((x) => ({ ...x, categoria: { estado: 'PENDIENTE' } }));":
        "reinicio a PENDIENTE tras rechazo categorial definitivo (se pide otra categoria)",
    "cambiar({ categoria: destino, magnitudesTexto: conservadas });":
        "aplicarCategoria: aplica el destino que eligio el usuario (directo o tras confirmar el descarte)",
    "estado: 'CATEGORIA',":
        "elegirNodo: el usuario toca un nodo elegible del selector (onElegir)",
    "onPress: () => proponerCategoria({ estado: 'SIN_CATEGORIA' }),":
        "opcion fija de la raiz «Sin categoría» del selector (decision explicita)",
    "onContinuarSinCategoria={() => proponerCategoria({ estado: 'SIN_CATEGORIA' })}":
        "«Continuar sin categoría» ante error de carga (decision explicita, nunca automatica)",
    "categoria: 'categoría',":
        "etiqueta de la lista «faltan» (R: texto, no estado)",
}

# F05-03/F05-04 J2 §2.2–§2.4 (alta aditiva): claves `categoria:` de TEXTO (no
# construyen estado categorial ni escriben el borrador).
SITIOS_ESTADO_CATEGORIAL.update({
    "categoria: nodoActual ? { nombre: nodoActual.nombre, ambito: nodoActual.ambito } : null,":
        "cambio de tipo (T02): nombre y ambito de la categoria actual para decidir si se quita (R: texto, no estado)",
    "categoria: nombreCategoria,":
        "titulo calculado de la pantalla de exito (A8; R: texto, no estado)",
    "{ categoria: nombreCategoria, tercero: b.terceroNombre ?? null },":
        "nombres de la tarjeta «Guardar como preferencia» (R: texto, no estado)",
})


def _cuerpo_ts(texto: str, cabecera: str) -> str:
    """Cuerpo (llaves equilibradas) de la funcion cuyo texto empieza por `cabecera`."""
    k = texto.index(cabecera) + len(cabecera) - 1  # parentesis que abre los parametros
    nivel = 0
    for k in range(k, len(texto)):
        nivel += {"(": 1, ")": -1}.get(texto[k], 0)
        if nivel == 0:
            break
    j = texto.index("{", k)
    nivel = 0
    for k in range(j, len(texto)):
        nivel += {"{": 1, "}": -1}.get(texto[k], 0)
        if nivel == 0:
            return texto[j: k + 1]
    raise AssertionError(f"cuerpo sin cerrar: {cabecera}")


def test_i13_b_estado_categorial_solo_por_eleccion_explicita():
    """I13b: el borrador nace PENDIENTE y solo una eleccion explicita del usuario
    (nodo, «Sin categoría», «Continuar sin categoría») lo resuelve; el unico
    reinicio vuelve a PENDIENTE. Discriminante del mutante P03 (preseleccion)."""
    inicial = _cuerpo_ts(_texto(INT), "export function borradorInicial(")
    assert re.findall(r"\bcategoria:\s*(.*?),?\n", inicial) == ["{ estado: 'PENDIENTE' }"]
    reg = _texto(REG)
    assert reg.count("useState<Borrador>(") == 1
    assert "const [b, setB] = useState<Borrador>(() => borradorInicial(hoyIso));" in reg
    sitios = [linea.strip() for linea in reg.splitlines()
              if _ESTADO_LITERAL.search(linea) or _CAMPO_CATEGORIA.search(linea)]
    assert sorted(sitios) == sorted(SITIOS_ESTADO_CATEGORIAL), sorted(set(sitios) ^ set(SITIOS_ESTADO_CATEGORIAL))
    # Las fuentes de CATEGORIA / SIN_CATEGORIA solo se alcanzan desde el selector.
    assert reg.count("elegirNodo") == 2 and "onElegir={elegirNodo}" in reg
    assert len(re.findall(r"\bproponerCategoria\(", reg)) == 3  # elegirNodo, raiz, continuar sin categoria
    assert len(re.findall(r"\baplicarCategoria\(", reg)) == 2  # sin perdidas, y confirmar el descarte
    assert "onPress={() => aplicarCategoria(cambioPendiente.destino)}" in reg


_ORDENACION = re.compile(r"\.(sort|toSorted|reverse|toReversed)\s*\(|localeCompare|Intl\s*\.\s*Collator")

#: Registro CERRADO de llamadas de ordenacion en el camino de I13a: ninguna.
ORDENACIONES_CAMINO: list[tuple[str, str]] = []


def test_i13_c_orden_autoritativo_de_la_api_sin_reordenacion_en_el_cliente():
    """I13c: el arbol se presenta en el orden de la API (orden -> nombre -> id);
    el cliente no reordena en el camino de resolucion categorial."""
    halladas = [(ruta, linea.strip()) for ruta in CAMINO_CATEGORIAL
                for linea in _texto(ruta).splitlines() if _ORDENACION.search(linea)]
    assert halladas == ORDENACIONES_CAMINO, halladas
    construir = _cuerpo_ts(_texto(DOM), "export function construirArbol(")
    assert len(re.findall(r"\bfor\s*\(", construir)) == 1 and "for (const n of lista)" in construir
    assert re.findall(r"\.(push|unshift|splice)\(", construir) == ["push"]
    lecturas = (APP / "categorias" / "lecturas.py").read_bytes().decode("utf-8")
    assert '"ORDER BY orden, nombre, id"' in lecturas


def _es_intencion_categoria_id(n: ast.AST) -> bool:
    return isinstance(n, ast.Attribute) and n.attr == TOKEN and isinstance(n.value, ast.Name) and n.value.id == "intencion"


def test_i13_d_el_camino_vs01_del_backend_no_resuelve_categoria():
    """I13d: en el camino VS-01 del backend el categoria_id solo procede de la
    intencion sellada; la propiedad devuelve el campo o None. Corrobora
    test_152 (ausencia -> 422 y nunca SIN_CATEGORIA deducido)."""
    usos = 0
    for ruta in ("backend/app/api/ejecucion_gasto_pagado.py", "backend/app/api/traductor_gasto_pagado.py"):
        for nodo in ast.walk(ast.parse(_texto(ruta))):
            if isinstance(nodo, ast.keyword) and nodo.arg == TOKEN:
                assert _es_intencion_categoria_id(nodo.value), (ruta, ast.unparse(nodo))
            if isinstance(nodo, ast.Attribute) and nodo.attr == TOKEN:
                assert _es_intencion_categoria_id(nodo), (ruta, ast.unparse(nodo))
                usos += 1
            if isinstance(nodo, ast.Name) and nodo.id == TOKEN:
                raise AssertionError(f"variable categoria_id local en {ruta}: origen no sellado")
    assert usos > 0
    prop = _nodo("backend/app/api/dto_vs01.py", "IntencionGastoPagado.categoria_id")
    devueltos = [ast.unparse(r.value) for r in ast.walk(prop) if isinstance(r, ast.Return)]
    assert sorted(devueltos) == ["None", "self.categoria.categoria_id"], devueltos
    t152 = _texto("tests/api/test_152_f05_01_elegibilidad_categoria.py")
    assert "def test_ausencia_de_categoria_es_422_y_no_sin_categoria(" in t152


_PROPUESTA_TEXTUAL = re.compile(r"ranking|sugerenc|recomend|frecuen|m[aá]s usad", re.IGNORECASE)


def test_i13_e_barrido_textual_corroborante():
    """I13e: corroboracion textual acotada al codigo (no comentarios) de I13a.
    Nunca es el oraculo: la propiedad la fijan I13a..I13d."""
    for ruta in CAMINO_CATEGORIAL:
        codigo = [linea for linea in _texto(ruta).splitlines() if not linea.lstrip().startswith(("//", "*", "/*"))]
        assert not [linea for linea in codigo if _PROPUESTA_TEXTUAL.search(linea)], ruta


def test_i13_f_la_plantilla_solo_fija_categoria_pendiente_o_suya():
    """I13f (F05-04 J2 §2.4, alta aditiva): la categoria de una plantilla se
    aplica UNA vez, tras elegir la plantilla, y solo sobre una categoria
    PENDIENTE o puesta por esa misma plantilla (lo explicito gana)."""
    reg = _texto(REG)
    assert len(re.findall(r"\baplicarCamposPlantilla\(", reg)) == 1
    assert "if (pendiente) {" in reg and "const pendiente = plantillaPendiente.current;" in reg
    texto = _texto("mobile/src/domain/registro.ts")
    dominio = texto[texto.index("export function aplicarCamposPlantilla("): texto.index("export function quitarPlantilla(")]
    assert "(b.categoria.estado === 'PENDIENTE' || categoriaDePlantilla(b))" in dominio
    assert "elegible(n, ctx.tipo)" in dominio


# ------------------------------------------------------------------ I3 de plantillas (J2 §1.6, aditivo)
def test_i3_plantillas_frontera():
    """backend/app/plantillas/: solo clases R, GUARDA, A_FRONTERA o PLANTILLA
    y sin referencias a servicios del motor con caminos A/B/P."""
    for (ruta, qual), (clase, _, _) in REGISTRO.items():
        if ruta.startswith("backend/app/plantillas/"):
            assert clase in {"R", "GUARDA", "A_FRONTERA", "PLANTILLA"}, (ruta, qual, clase)
    for p in sorted((APP / "plantillas").rglob("*.py")):
        arbol = ast.parse(p.read_bytes().decode("utf-8"))
        nombres = {n.id for n in ast.walk(arbol) if isinstance(n, ast.Name)}
        nombres |= {n.attr for n in ast.walk(arbol) if isinstance(n, ast.Attribute)}
        for imp in (n for n in ast.walk(arbol) if isinstance(n, ast.ImportFrom)):
            nombres |= {a.name for a in imp.names}
        assert not nombres & set(SERVICIOS_VEDADOS_EN_FRONTERA), _rel(p)



# ------------------------------------------------------------------ I13 v2 (F05-D035 §49.6 E1; altas aditivas)
SEL_TER = "mobile/src/components/SelectorTercero.tsx"
SENALES_TS = "mobile/src/domain/senales.ts"

IMPORTS_CAMINO[REG] = IMPORTS_CAMINO[REG] | {
    ("../components/Basicos", "ChipAccion"), ("../components/RecordarAfinidad", "RecordarAfinidad"),
    ("../domain/senales", "type SugeridaCategoria"), ("../domain/senales", "textoChips"),
    ("../domain/senales", "vistaSugeridas"),
}
IMPORTS_CAMINO[SEL] = IMPORTS_CAMINO[SEL] | {
    ("react-native", "TextInput"), ("../domain/maestros", "normalizarNombre"), ("../domain/senales", "type SugeridaCategoria"),
}
IMPORTS_CAMINO[CLI] = IMPORTS_CAMINO[CLI] | {
    ("../domain/senales", "type SenalesCategorias"), ("../domain/senales", "type SenalesTerceros"),
}
# v0.41.0 (T2-F06 CAT-VIV; L-06, lista cerrada de la declaracion v1.1 §4 fila test_i13_a | CAT-VIV): altas del bloque
# «Propiedad» del registro (lamina REG-CAT R01-R05). Ninguno resuelve, propone ni completa la categoria: leen la
# marca de la categoria YA elegida (exigePropiedad) y componen el bloque `propiedad` de VS-01.
IMPORTS_CAMINO[REG] = IMPORTS_CAMINO[REG] | {
    ("../api/config", "configApi"), ("../api/patrimonio_b3", "ClientePatrimonioB3"),
    ("../api/patrimonio_b3", "PropuestaGasto"), ("../api/patrimonio_b3", "crearClientePatrimonioB3"),
    ("../api/propiedades", "ClientePropiedades"), ("../api/propiedades", "crearClientePropiedades"),
    ("../components/BloquePropiedad", "BloquePropiedad"),
    *{("../domain/propiedad_registro", n) for n in (
        "MOTIVO_RECHAZO_PROPIEDAD", "NOMBRE_CLASE_REGISTRO", "SeleccionPropiedad", "TEXTO_NO_SUMA_COSTE",
        "TEXTO_RETIRADO_VIVIENDA", "TEXTO_SOLO_TUS_CUENTAS", "bloqueWire", "conDeudas", "conPropuesta",
        "exigePropiedad", "faltasPropiedad", "miParte", "pagaYo", "textoRepartoExito")},
}

# F05-06 M4 (alta aditiva, adenda LANZAMIENTO_M4_CORR-F4-ENVDEV §1.2): aviso B2 y texto de B3.
IMPORTS_CAMINO[REG] = IMPORTS_CAMINO[REG] | {
    ("../components/FaltaCuenta", "AvisoFaltaCuenta"), ("../components/FaltaCuenta", "PanelCuentas"),
    ("../components/FaltaCuenta", "useSinConfigurar"), ("../domain/capacidades", "TEXTO_FORMULARIO_SE_CONSERVA"),
}

# F05-06 M3 §B1 (alta aditiva): «Repartir» / «Otra persona» pasan al gasto compartido.
# `baseDesdeBorrador` sella la dimension categorial con el MISMO `categoriaWire` del
# registro (decision ya tomada por el usuario en el formulario): no propone, no
# resuelve ni completa categoria. El cliente solo importa los tipos del wire de M3.
IMPORTS_CAMINO[REG] = IMPORTS_CAMINO[REG] | {
    ("../domain/reparto", "BaseCompartido"), ("../domain/reparto", "TEXTO_OTRA_PERSONA"),
    ("../domain/reparto", "baseDesdeBorrador"),
}
IMPORTS_CAMINO[CLI] = IMPORTS_CAMINO[CLI] | {
    ("../domain/reparto", f"type {t}") for t in (
        "PayloadCobroPago", "PayloadCorregirReparto", "PayloadGastoCompartido", "PayloadPerdon", "PendienteConPersona",
        "RepartoDeHecho", "ResultadoCorreccionReparto", "ResultadoGastoCompartido", "ResultadoPosicion")
}

# F05-D052 paso 8 (alta aditiva; §66.3 A' y §66.A C-03 UI): la hoja «Me lo reembolsan»,
# sus textos y el total (domain/reembolso), el foco de magnitudes de A' (domain/magnitud)
# y tipos de RN. Ninguno propone, resuelve ni completa la categoria: el reembolso viaja
# con el mismo `categoriaWire` del registro. El cliente solo importa los tipos del wire C-03.
IMPORTS_CAMINO[REG] = IMPORTS_CAMINO[REG] | {
    ("../components/Reembolso", "ReembolsoHoja"), ("../domain/intencion", "PayloadGastoPagado"),
    ("../domain/magnitud", "primeraMagnitudPendiente"), ("../domain/magnitud", "siguienteMagnitud"),
    ("react-native", "InputAccessoryView"), ("react-native", "Keyboard"),
    ("react-native", "type ScrollViewInstance"), ("react-native", "type TextInputInstance"),
} | {("../domain/reembolso", n) for n in (
    "MOTIVO_RECHAZO_REEMBOLSO", "TEXTO_ATRIBUCION_REEMBOLSO", "TEXTO_CUENTA_RESULTADO", "TEXTO_OPCION_REEMBOLSO",
    "TEXTO_OPCION_REEMBOLSO_SUB", "TEXTO_TE_DEBE", "importeReembolso", "totalDe")}
IMPORTS_CAMINO[CLI] = IMPORTS_CAMINO[CLI] | {
    ("../domain/reembolso", "type PayloadGastoReembolsable"), ("../domain/reembolso", "type ResultadoGastoReembolsable"),
}

# F06 T3-F06 bloque 2 F06-01H, paso 10 (L-06-T3 condicion (1); STOP_F06-T3-2_GATE_B_INVENTARIOS, opcion A de
# Moises del 2026-11-18): el cliente HTTP reexporta los TIPOS de la hipoteca (mobile/src/api/hipoteca.ts: L-HIP,
# W-HIP-00, pago y revision). Solo `import type`; ninguno toca la categoria.
IMPORTS_CAMINO[CLI] = IMPORTS_CAMINO[CLI] | {
    ("./hipoteca", "type CuadroPrevio"), ("./hipoteca", "type Hipoteca"), ("./hipoteca", "type PayloadCuadroPrevio"),
    ("./hipoteca", "type PayloadPagoCuota"), ("./hipoteca", "type PayloadRevisionTipo"),
    ("./hipoteca", "type ResultadoHipoteca"),
}

# F06 T1-F06 UX-1 · MANT (alta aditiva, lista cerrada; H-B2-01; regla v2 de T1-F06, `5b54258a…`):
# M-07 (DM-06) sustituye el campo de fecha por el componente unico CampoFecha y M-09 anade
# bajo el tercero el resumen PendienteCompacto (lectura OP-20). Ninguno toca la categoria.
IMPORTS_CAMINO[REG] = IMPORTS_CAMINO[REG] | {
    ("../components/CampoFecha", "CampoFecha"), ("../components/PendienteCompacto", "PendienteCompacto"),
}

MENCIONES_CLIENTE.update({
    "mobile/src/domain/senales.ts": "tipos del wire de las senales (categoria_id de cada candidata) y su vista en texto (F05-05, R)",
    "mobile/src/components/RecordarAfinidad.tsx": "«Recordar» del exito: envia el par tercero/categoria a /v1/afinidades (F05-05 A5, R; escribe la afinidad, no la categoria)",
    "mobile/src/components/SelectorCategorias.tsx": "«Sugeridas»: localiza en el arbol la categoria_id de cada sugerida (F05-05 A1, R)",
    "mobile/src/screens/RegistroGastoScreen.tsx": "chips de sugerencias: localiza en el arbol la categoria_id de cada sugerida y elige con el callback del selector (F05-05 A2 bis, R)",
    "mobile/src/screens/TercerosAjustesScreen.tsx": "Ajustes > Terceros: categorias habituales y «Segun tu historial» por categoria_id; envia el par a /v1/afinidades (F05-05 K3 C1-C3, R; escribe la afinidad, no la categoria)",
})

#: Modulo backend de senales y consumidores moviles autorizados (I13 v2).
MODULO_SENALES = "backend/app/senales/"
CONSUMIDORES_SENALES = {
    SEL: "seccion «Sugeridas»: recibe el tipo SugeridaCategoria y usa el mismo onElegir que el arbol",
    REG: "chips bajo «Categoria»: cargarSugeridas pide las senales; los chips usan selectorCategorias.props.onElegir",
    SEL_TER: "seccion «Recientes»: cargarRecientes pide las senales de terceros",
}
RESOLVERES_BACKEND = ("backend/app/preferencias/", "backend/app/plantillas/", "backend/app/api/ejecucion_",
                      "backend/app/api/traductor_")
RESOLVERES_MOVIL = ("mobile/src/domain/preferencias.ts", "mobile/src/domain/registro.ts", "mobile/src/domain/plantillas.ts")
FUNCIONES_SENALES = ("categorias_candidatas", "terceros_recientes", "historial_tercero")
_LLAMADA_CLIENTE_SENALES = re.compile(r"\bsenales(Categorias|Terceros)\s*\(")
_IMPORT_SENALES_TS = re.compile(r"from\s+'(\.\.?/)+(domain/)?senales'")


def _modulos_backend(raiz: pathlib.Path) -> dict[str, pathlib.Path]:
    base = raiz / "backend"
    out = {}
    for f in sorted((base / "app").rglob("*.py")):
        partes = f.relative_to(base).with_suffix("").parts
        nombre = ".".join(partes[:-1] if partes[-1] == "__init__" else partes)
        out[nombre] = f
    return out


def _grafo_backend(raiz: pathlib.Path) -> dict[str, set[str]]:
    modulos = _modulos_backend(raiz)
    grafo: dict[str, set[str]] = {}
    for nombre, f in modulos.items():
        destinos: set[str] = set()
        for n in ast.walk(ast.parse(f.read_bytes().decode("utf-8"))):
            if isinstance(n, ast.Import):
                destinos |= {a.name for a in n.names}
            elif isinstance(n, ast.ImportFrom) and n.module and n.level == 0:
                destinos.add(n.module)
                destinos |= {f"{n.module}.{a.name}" for a in n.names if f"{n.module}.{a.name}" in modulos}
        grafo[nombre] = {d for d in destinos if d in modulos or any(m.startswith(d + ".") for m in modulos)}
    return grafo


def _cierre(grafo: dict[str, set[str]], origen: str) -> set[str]:
    vistos, pila = set(), [origen]
    while pila:
        actual = pila.pop()
        if actual in vistos:
            continue
        vistos.add(actual)
        pila.extend(grafo.get(actual, ()))
    return vistos


def _ts(raiz: pathlib.Path) -> dict[str, str]:
    archivos = sorted((raiz / "mobile" / "src").rglob("*")) + [raiz / "mobile" / "App.tsx"]
    return {f.relative_to(raiz).as_posix(): f.read_bytes().decode("utf-8")
            for f in archivos if f.is_file() and f.suffix in {".ts", ".tsx"}}


def _imports_relativos(ruta: str, texto: str, existentes: set[str]) -> set[str]:
    base = pathlib.PurePosixPath(ruta).parent
    out = set()
    for m in _IMPORT.finditer(texto):
        if not m["mod"].startswith("."):
            continue
        destino = pathlib.PurePosixPath(*(list(base.parts) + m["mod"].split("/")))
        partes: list[str] = []
        for x in destino.parts:
            if x == "..":
                partes.pop()
            elif x != ".":
                partes.append(x)
        limpio = "/".join(partes)
        for ext in (".ts", ".tsx", "/index.ts"):
            if limpio + ext in existentes:
                out.add(limpio + ext)
    return out


def _violaciones_i13g(raiz: pathlib.Path) -> list[str]:
    v: list[str] = []
    # (i) un unico modulo de senales, de solo lectura
    paquete = raiz / MODULO_SENALES
    if sorted(x.name for x in paquete.glob("*.py")) != ["__init__.py", "lecturas.py"]:
        v.append("i: el paquete de senales no es exactamente __init__.py + lecturas.py")
    otros = [x.relative_to(raiz).as_posix() for x in (raiz / "backend" / "app").rglob("*")
             if "senal" in x.name.lower() and not x.relative_to(raiz).as_posix().startswith(MODULO_SENALES.rstrip("/"))]
    if otros:
        v.append(f"i: otros modulos de senales: {otros}")
    escritura = re.compile(r"\b(INSERT\s+INTO|UPDATE|DELETE\s+FROM|MERGE\s+INTO|TRUNCATE)\b|FOR\s+(NO\s+KEY\s+)?UPDATE|FOR\s+SHARE",
                           re.IGNORECASE)
    for f in paquete.glob("*.py"):
        codigo = "\n".join(l for l in f.read_bytes().decode("utf-8").splitlines() if not l.lstrip().startswith("#"))
        if escritura.search(codigo):
            v.append(f"i: {f.name} escribe o bloquea")
    for nombre, f in _modulos_backend(raiz).items():
        if nombre.startswith("app.senales"):
            continue
        definidas = {n.name for n in ast.walk(ast.parse(f.read_bytes().decode("utf-8"))) if isinstance(n, ast.FunctionDef)}
        if definidas & set(FUNCIONES_SENALES):
            v.append(f"i: {nombre} define funciones de senales")
    # (ii) consumidores moviles exactos, por ruta y funcion
    ts = _ts(raiz)
    consumidores = {r for r, t in ts.items() if r not in (CLI, SENALES_TS)
                    and (_IMPORT_SENALES_TS.search(t) or _LLAMADA_CLIENTE_SENALES.search(t))}
    if consumidores != set(CONSUMIDORES_SENALES):
        v.append(f"ii: consumidores {sorted(consumidores)}")
    reg, sel_ter, sel = ts.get(REG, ""), ts.get(SEL_TER, ""), ts.get(SEL, "")
    if len(_LLAMADA_CLIENTE_SENALES.findall(reg)) != 1 or "p.cliente.senalesCategorias(" not in _bloque(reg, "const cargarSugeridas"):
        v.append("ii: RegistroGastoScreen pide las senales fuera de cargarSugeridas")
    if "selectorCategorias.props.onElegir(" not in reg or reg.count("elegirNodo") != 2:
        v.append("ii: los chips no usan el callback del selector")
    if len(_LLAMADA_CLIENTE_SENALES.findall(sel_ter)) != 1 or "p.cliente.senalesTerceros(" not in _bloque(sel_ter, "const cargarRecientes"):
        v.append("ii: SelectorTercero pide las senales fuera de cargarRecientes")
    if _LLAMADA_CLIENTE_SENALES.search(sel) or {i for i in _imports_ts(sel) if "senales" in i[0]} != {("../domain/senales", "type SugeridaCategoria")}:
        v.append("ii: SelectorCategorias consume algo mas que el tipo de la sugerida")
    # (iii) ningun resolver de propuesta alcanza las senales (cierre transitivo)
    grafo = _grafo_backend(raiz)
    for nombre, f in _modulos_backend(raiz).items():
        ruta = f.relative_to(raiz).as_posix()
        if not ruta.startswith(RESOLVERES_BACKEND):
            continue
        if any(m.startswith("app.senales") for m in _cierre(grafo, nombre)):
            v.append(f"iii: {ruta} alcanza app.senales")
        texto = f.read_bytes().decode("utf-8")
        if any(fn in texto for fn in FUNCIONES_SENALES):
            v.append(f"iii: {ruta} nombra funciones de senales")
    existentes = set(ts)
    for origen in RESOLVERES_MOVIL:
        vistos, pila = set(), [origen]
        while pila:
            actual = pila.pop()
            if actual in vistos or actual not in ts:
                continue
            vistos.add(actual)
            if actual != CLI:  # el cliente HTTP es frontera: sus tipos de senales no son un consumo
                pila.extend(_imports_relativos(actual, ts[actual], existentes))
        if SENALES_TS in vistos or any(_LLAMADA_CLIENTE_SENALES.search(ts[x]) for x in vistos if x != CLI):
            v.append(f"iii: {origen} alcanza las senales")
    # (iv) estado inicial PENDIENTE; las senales no construyen estado categorial
    inicial = _cuerpo_ts(ts.get(INT, ""), "export function borradorInicial(") if INT in ts else ""
    if re.findall(r"\bcategoria:\s*(.*?),?\n", inicial) != ["{ estado: 'PENDIENTE' }"]:
        v.append("iv: el borrador ya no nace PENDIENTE")
    if _ESTADO_LITERAL.search(ts.get(SENALES_TS, "")):
        v.append("iv: el modulo de senales construye estado categorial")
    return v


def _bloque(texto: str, cabecera: str) -> str:
    if cabecera not in texto:
        return ""
    i = texto.index(cabecera)
    j = texto.index("{", i)
    nivel = 0
    for k in range(j, len(texto)):
        nivel += {"{": 1, "}": -1}.get(texto[k], 0)
        if nivel == 0:
            return texto[i: k + 1]
    return texto[i:]


def test_i13_g_contrato_i13_v2_senales():
    """I13g (F05-D035 E1, I13 v2): un unico modulo de senales, consumidores moviles
    exactos, ningun resolver de propuesta lo alcanza y el estado inicial sigue PENDIENTE."""
    assert _violaciones_i13g(RAIZ) == []


def _copia(tmp: pathlib.Path) -> pathlib.Path:
    import shutil

    for rel in ("backend/app", "mobile/src"):
        shutil.copytree(RAIZ / rel, tmp / rel, ignore=shutil.ignore_patterns("__pycache__"))
    shutil.copy2(RAIZ / "mobile" / "App.tsx", tmp / "mobile" / "App.tsx")
    return tmp


def _plantar(raiz: pathlib.Path, ruta: str, linea: str) -> None:
    f = raiz / ruta
    texto = f.read_bytes().decode("utf-8")
    marca = "\nfrom __future__ import annotations\n"
    if ruta.endswith(".py") and marca in texto:
        texto = texto.replace(marca, marca + linea + "\n", 1)
    else:
        texto = linea + "\n" + texto
    f.write_bytes(texto.encode("utf-8"))


import pytest  # noqa: E402


@pytest.mark.parametrize("ruta,linea", [
    ("backend/app/preferencias/resolver.py", "from app.senales import lecturas as _senales"),
    ("backend/app/plantillas/propuesta.py", "from app.afinidades import lecturas as _envoltura"),  # wrapper indirecto
    ("backend/app/api/ejecucion_registro.py", "import app.senales.lecturas"),
])
def test_i13_g_negativo_import_plantado_en_un_resolver(tmp_path, ruta, linea):
    raiz = _copia(tmp_path)
    _plantar(raiz, ruta, linea)
    assert any(x.startswith("iii:") and ruta in x for x in _violaciones_i13g(raiz))


def test_i13_g_negativo_resolver_movil_y_consumidor_extra(tmp_path):
    raiz = _copia(tmp_path)
    _plantar(raiz, "mobile/src/domain/preferencias.ts", "import { textoMotivo } from './senales';")
    _plantar(raiz, "mobile/src/screens/HomeScreen.tsx", "import type { SugeridaCategoria } from '../domain/senales';")
    v = _violaciones_i13g(raiz)
    assert any(x.startswith("iii:") and "preferencias.ts" in x for x in v)
    assert any(x.startswith("ii:") for x in v)


def test_i13_g_negativo_estado_inicial_y_modulo_duplicado(tmp_path):
    raiz = _copia(tmp_path)
    f = raiz / INT
    f.write_bytes(f.read_bytes().decode("utf-8").replace("categoria: { estado: 'PENDIENTE' }", "categoria: { estado: 'SIN_CATEGORIA' }", 1).encode("utf-8"))
    (raiz / "backend" / "app" / "api" / "senales_extra.py").write_text("def categorias_candidatas():\n    return []\n", encoding="utf-8")
    v = _violaciones_i13g(raiz)
    assert any(x.startswith("iv:") for x in v) and any(x.startswith("i:") for x in v)


def test_i13_g_negativo_modulo_de_senales_que_bloquea(tmp_path):
    """(i) de I13 v2: el modulo de senales es de solo lectura; una lectura con
    FOR SHARE (o cualquier escritura) plantada en el se detecta."""
    raiz = _copia(tmp_path)
    f = raiz / MODULO_SENALES / "lecturas.py"
    f.write_bytes((f.read_bytes().decode("utf-8") + '\n_PLANTADA = "SELECT 1 FROM gapto.terceros FOR SHARE"\n').encode("utf-8"))
    assert any(x.startswith("i:") and "escribe o bloquea" in x for x in _violaciones_i13g(raiz))


def test_a1_ninguna_ruta_nueva_se_llama_sugeridas():
    """F05 §49.4 A1: la ruta de las senales no se llama «sugeridas» (ya existe
    GET /v1/categorias/sugeridas = onboarding). Se leen los decoradores de app.py."""
    texto = (RAIZ / "backend" / "app" / "api" / "app.py").read_bytes().decode("utf-8")
    rutas = re.findall(r'@app\.(?:get|post|put|patch|delete)\(\s*"([^"]+)"', texto)
    assert any(r.startswith("/v1/senales/") for r in rutas), "no hay rutas /v1/senales/*"
    assert sorted(r for r in rutas if "sugerid" in r.lower()) == ["/v1/categorias/sugeridas"], rutas


# ------------------------------------------------------------------ F05-06 M3 (v0.27.0)
def test_i4_gasto_compartido_guarda_tras_identidad_y_antes_de_componer():
    """M3 §A2: mismo contrato I4 que VS-01 e INGRESO."""
    fn = _nodo("backend/app/api/ejecucion_reparto.py", "registrar_gasto_compartido.operacion")
    guardas = _llamadas(fn, "validar_categoria_y_magnitudes")
    composiciones = _llamadas(fn, "componer_gasto_compartido")
    assert len(guardas) == 1 and len(composiciones) == 1
    assert guardas[0].lineno < composiciones[0].lineno
    padres = [n for n in ast.walk(fn) if isinstance(n, ast.If) and any(g is guardas[0] for g in ast.walk(n))]
    assert any(isinstance(i.test, ast.UnaryOp) and isinstance(i.test.op, ast.Not)
               and isinstance(i.test.operand, ast.Name) and i.test.operand.id == "ya_materializada" for i in padres)


def test_i3_m3_excepcion_acotada_a_la_whitelist_de_importes():
    """La excepcion I3 de ejecucion_reparto (CorreccionesService) solo puede pasar a OP-21
    importes: ni categoria_id ni tipo_efecto ni altas/bajas (§57.1.1; AJ-M3-DEC-09)."""
    fn = _nodo("backend/app/api/ejecucion_reparto.py", "corregir_reparto.operacion")
    llamadas = _llamadas(fn, "DatosCorreccion")
    assert len(llamadas) == 1
    argumentos = {k.arg for k in llamadas[0].keywords}
    assert argumentos <= {"hecho_id", "row_version_esperada", "motivo", "efectos_a_actualizar",
                          "atribuciones_a_actualizar"}, argumentos
    claves = {c.value for n in ast.walk(fn) if isinstance(n, ast.Dict)
              for c in n.keys if isinstance(c, ast.Constant) and isinstance(c.value, str)}
    assert claves <= {"importe_atribuido", "porcentaje_aplicado", "importe_delta", "motivo"}, claves
    assert "categoria_id" not in claves and "tipo_efecto" not in claves


# ------------------------------------------------------------------ I3-M5 (F05-06 M5, AJ-M5-DEC-07)
EXCEPCION_M5 = "backend/app/api/ejecucion_prevision.py"
# F05-D047 §61.3: M5-B anade dar_por_realizada (F04-D065) y corregir_estado_terminal (Reabrir).
METODOS_M5 = frozenset({"vincular_realidad", "omitir", "dar_por_realizada", "corregir_estado_terminal"})
VEDADOS_M5 = frozenset({"corregir_vinculo", "retirar_vinculo", "cancelar",
                        "crear_manual", "recalcular_futuras", "generar_calendario", "generar_rodante"})
INDIRECCIONES = frozenset({"getattr", "setattr", "delattr", "vars", "attrgetter", "methodcaller",
                           "__getattribute__", "__dict__"})
PUBLICOS_M5 = frozenset({"vincular", "omitir", "registrar_transferencia_prevista", "Vinculado", "Omitida",
                         "CODIGO_PORCION_CAMBIADA", "CODIGO_PORCION_EXCEDIDA",
                         "dar_por_cubierta", "reabrir", "Transicion", "CODIGO_ESTADO_INCOMPATIBLE"})


def _metodos_del_servicio() -> tuple[set[str], set[str]]:
    from app.services.previsiones_service import PrevisionesService

    nombres = {n for n in vars(PrevisionesService) if not n.startswith("__")}
    return {n for n in nombres if n.startswith("_")}, {n for n in nombres if not n.startswith("_")}


def violaciones_i3_m5(texto: str) -> list[str]:
    """Violaciones del invariante I3-M5 en el fuente de ejecucion_prevision.py."""
    arbol = ast.parse(texto)
    privados, publicos = _metodos_del_servicio()
    vedados = (publicos - METODOS_M5) | VEDADOS_M5 | privados
    fallos: list[str] = []
    for n in ast.walk(arbol):
        if isinstance(n, ast.ImportFrom) and n.module == "app.services.previsiones_service":
            for a in n.names:
                if a.name != "PrevisionesService" or a.asname is not None:
                    fallos.append(f"import {a.name} as {a.asname}")
        elif isinstance(n, ast.Import):
            for a in n.names:
                if a.name.startswith("app.services.previsiones_service"):
                    fallos.append(f"import de modulo {a.name}")
        elif isinstance(n, ast.ImportFrom) and n.module == "app.services":
            if any(a.name == "previsiones_service" for a in n.names):
                fallos.append("import de modulo app.services.previsiones_service")
        elif isinstance(n, ast.Attribute) and (n.attr in vedados or n.attr.startswith("generar_")):
            fallos.append(f"atributo vedado {n.attr}")
        elif isinstance(n, ast.Name) and n.id in INDIRECCIONES:
            fallos.append(f"indireccion {n.id}")
        elif isinstance(n, ast.Attribute) and n.attr in INDIRECCIONES:
            fallos.append(f"indireccion {n.attr}")
        elif isinstance(n, ast.Constant) and isinstance(n.value, str) and (
                n.value in vedados or n.value.startswith("generar_")):
            fallos.append(f"cadena con metodo vedado {n.value!r}")
        elif isinstance(n, ast.Assign) and isinstance(n.value, ast.Name) and n.value.id == "PrevisionesService":
            fallos.append("alias del servicio por asignacion")
    # Toda llamada sobre el servicio (PrevisionesService(...).x o _previsiones(...).x) es de METODOS_M5.
    for n in ast.walk(arbol):
        if isinstance(n, ast.Attribute) and isinstance(n.value, ast.Call):
            f = n.value.func
            nombre = f.id if isinstance(f, ast.Name) else getattr(f, "attr", None)
            if nombre in ("PrevisionesService", "_previsiones") and n.attr not in METODOS_M5:
                fallos.append(f"metodo no autorizado {n.attr}")
    return fallos


def test_i3_m5_excepcion_limitada_a_los_metodos_autorizados():
    assert violaciones_i3_m5((RAIZ / EXCEPCION_M5).read_bytes().decode("utf-8")) == []
    arbol = ast.parse((RAIZ / EXCEPCION_M5).read_bytes().decode("utf-8"))
    usados = {n.attr for n in ast.walk(arbol) if isinstance(n, ast.Attribute)} & (METODOS_M5 | VEDADOS_M5)
    assert usados == METODOS_M5  # los cuatro autorizados (M5 y M5-B), y solo esos


@pytest.mark.parametrize("plantado", [
    "_x = lambda s: _previsiones(s).corregir_vinculo",
    "from app.services.previsiones_service import PrevisionesService as P",
    "from app.services.previsiones_service import exigir_porcion",
    "import app.services.previsiones_service as ps",
    "from app.services import previsiones_service",
    "_x = getattr(PrevisionesService, 'vincular_realidad')",
    "_x = 'corregir_vinculo'",
    "_x = lambda s: _previsiones(s)._terminar",
    "_x = lambda s: _previsiones(s).generar_rodante",
    "_x = lambda s: PrevisionesService(s).estado_de",
    "_Alias = PrevisionesService",
    "_x = lambda s: _previsiones(s).cancelar",
    "_x = lambda s: _previsiones(s).retirar_vinculo",
    "_x = lambda s: _previsiones(s).recalcular_futuras",
])
def test_i3_m5_negativo_detecta_alias_indirecciones_y_privados(plantado):
    texto = (RAIZ / EXCEPCION_M5).read_bytes().decode("utf-8") + "\n" + plantado + "\n"
    assert violaciones_i3_m5(texto), plantado


def test_i3_m5_ningun_otro_adaptador_gana_la_excepcion():
    assert set(EXCEPCIONES_I3) == {
        "backend/app/api/ejecucion_devolucion.py", "backend/app/api/ejecucion_correccion.py",
        "backend/app/api/ejecucion_anulacion.py", "backend/app/api/ejecucion_reparto.py", EXCEPCION_M5,
        EXCEPCION_V3}
    assert [r for r, s in EXCEPCIONES_I3.items() if "PrevisionesService" in s] == [EXCEPCION_M5]
    assert EXCEPCIONES_I3[EXCEPCION_M5] == frozenset({"PrevisionesService"})
    assert "PrevisionesService" in SERVICIOS_VEDADOS_EN_FRONTERA
    assert "TransferenciasService" not in SERVICIOS_VEDADOS_EN_FRONTERA


def test_i3_m5_sin_referencias_desde_otros_ficheros_de_la_frontera():
    for p in _productivos_py():
        ruta = _rel(p)
        if not ruta.startswith(FRONTERA) or ruta == EXCEPCION_M5:
            continue
        arbol = ast.parse(p.read_bytes().decode("utf-8"))
        for n in ast.walk(arbol):
            if isinstance(n, ast.ImportFrom) and n.module == "app.api.ejecucion_prevision":
                assert {a.name for a in n.names} <= PUBLICOS_M5, (ruta, [a.name for a in n.names])
            if isinstance(n, ast.Attribute) and n.attr in ({"_previsiones", "PrevisionesService"} | VEDADOS_M5):
                raise AssertionError(f"{ruta} referencia {n.attr}")


# ------------------------------------------------------------------ I3-V3 (F05-06 M1 v1.1, Q9 opcion (a))
EXCEPCION_V3 = "backend/app/api/ejecucion_categoria_v3.py"
#: Lo unico que la excepcion puede pasar a OP-21 (F05-D047 §61.3 limitado a la categoria).
ARGUMENTOS_V3 = frozenset({"hecho_id", "row_version_esperada", "motivo", "efectos_a_actualizar"})
CAMPOS_V3 = frozenset({"categoria_id"})
#: Resto de la superficie de OP-21: campos de DatosCorreccion y del efecto que la excepcion no nombra.
VEDADOS_V3 = frozenset({
    "efectos_a_eliminar", "efectos_a_crear", "relaciones_a_eliminar", "atribuciones_a_actualizar",
    "atribuciones_a_eliminar", "atribuciones_a_crear", "conciliaciones_a_eliminar", "toca_inversion",
    "presupuestable", "terceros_a_crear", "terceros_a_eliminar", "entidades_a_crear", "entidades_a_eliminar",
    "magnitudes_a_crear", "magnitudes_a_actualizar", "magnitudes_a_eliminar", "etiquetas_a_crear",
    "etiquetas_a_eliminar", "importe_delta", "descripcion", "tipo_efecto", "estado_atribucion",
})


def violaciones_i3_v3(texto: str) -> list[str]:
    """Violaciones del invariante I3-V3 en el fuente de ejecucion_categoria_v3.py."""
    arbol = ast.parse(texto)
    fallos: list[str] = []
    servicios = {"CorreccionesService", "DatosCorreccion"}
    for n in ast.walk(arbol):
        if isinstance(n, ast.ImportFrom) and n.module == "app.services.correcciones_service":
            for a in n.names:
                if a.name not in servicios or a.asname is not None:
                    fallos.append(f"import {a.name} as {a.asname}")
        elif isinstance(n, ast.Import):
            for a in n.names:
                if a.name.startswith("app.services.correcciones_service"):
                    fallos.append(f"import de modulo {a.name}")
        elif isinstance(n, ast.ImportFrom) and n.module == "app.services":
            if any(a.name == "correcciones_service" for a in n.names):
                fallos.append("import de modulo app.services.correcciones_service")
        elif isinstance(n, ast.Name) and n.id in INDIRECCIONES:
            fallos.append(f"indireccion {n.id}")
        elif isinstance(n, ast.Attribute) and n.attr in INDIRECCIONES:
            fallos.append(f"indireccion {n.attr}")
        elif isinstance(n, ast.Attribute) and n.attr in VEDADOS_V3:
            fallos.append(f"atributo vedado {n.attr}")
        elif isinstance(n, ast.keyword) and n.arg in VEDADOS_V3:
            fallos.append(f"argumento vedado {n.arg}")
        elif isinstance(n, ast.Constant) and isinstance(n.value, str) and n.value in VEDADOS_V3:
            fallos.append(f"cadena con campo vedado {n.value!r}")
        elif isinstance(n, ast.Assign) and isinstance(n.value, ast.Name) and n.value.id in servicios:
            fallos.append("alias del servicio por asignacion")
        elif isinstance(n, ast.Dict):
            claves = {c.value for c in n.keys if isinstance(c, ast.Constant) and isinstance(c.value, str)}
            if None in n.keys or not claves <= CAMPOS_V3 | {"motivo"}:
                fallos.append(f"diccionario fuera de la lista blanca {sorted(claves)}")
    for n in ast.walk(arbol):
        if isinstance(n, ast.Attribute) and isinstance(n.value, ast.Call):
            f = n.value.func
            if (f.id if isinstance(f, ast.Name) else getattr(f, "attr", None)) == "CorreccionesService" \
                    and n.attr != "corregir":
                fallos.append(f"metodo no autorizado {n.attr}")
    datos = _llamadas(arbol, "DatosCorreccion")
    if len(datos) != 1:
        fallos.append(f"DatosCorreccion {len(datos)} veces")
    for d in datos:
        if d.args or any(k.arg is None for k in d.keywords):
            fallos.append("DatosCorreccion con argumentos posicionales o **")
        if not {k.arg for k in d.keywords} <= ARGUMENTOS_V3:
            fallos.append(f"DatosCorreccion con {sorted(k.arg for k in d.keywords if k.arg)}")
    lista = [n for n in ast.walk(arbol) if isinstance(n, ast.Assign)
             and any(isinstance(t, ast.Name) and t.id == "CAMPOS_V3_CORREGIBLES" for t in n.targets)]
    if len(lista) != 1 or ast.unparse(lista[0].value) != "frozenset({'categoria_id'})":
        fallos.append("CAMPOS_V3_CORREGIBLES distinto de frozenset({'categoria_id'})")
    return fallos


def test_i3_v3_excepcion_acotada_a_la_categoria():
    assert violaciones_i3_v3((RAIZ / EXCEPCION_V3).read_bytes().decode("utf-8")) == []
    from app.api import ejecucion_categoria_v3

    assert ejecucion_categoria_v3.CAMPOS_V3_CORREGIBLES == CAMPOS_V3
    assert EXCEPCIONES_I3[EXCEPCION_V3] == frozenset({"CorreccionesService"})
    assert [r for r, s in EXCEPCIONES_I3.items() if "CorreccionesService" in s] == [
        "backend/app/api/ejecucion_reparto.py", EXCEPCION_V3]


@pytest.mark.parametrize("plantado", [
    "_x = lambda s: CorreccionesService(s)._actualizar_efectos",
    "_x = lambda s: CorreccionesService(s).corregir_otra",
    "from app.services.correcciones_service import CorreccionesService as C",
    "from app.services.correcciones_service import CAMPOS_EFECTO_CORREGIBLES",
    "import app.services.correcciones_service as cs",
    "from app.services import correcciones_service",
    "_x = getattr(CorreccionesService, 'corregir')",
    "_Alias = CorreccionesService",
    "_x = DatosCorreccion(hecho_id=1, row_version_esperada=1, motivo='m', efectos_a_actualizar={})",
    "_x = {'importe_delta': 1}",
    "_x = {'categoria_id': 1, 'descripcion': 'x'}",
    "_x = 'tipo_efecto'",
    "_x = dict(efectos_a_crear=())",
    "CAMPOS_V3_CORREGIBLES = frozenset({'categoria_id', 'descripcion'})",
])
def test_i3_v3_negativo_detecta_campos_alias_e_indirecciones(plantado):
    texto = (RAIZ / EXCEPCION_V3).read_bytes().decode("utf-8") + "\n" + plantado + "\n"
    assert violaciones_i3_v3(texto), plantado


def test_i3_v3_negativo_datos_correccion_con_otro_argumento():
    texto = (RAIZ / EXCEPCION_V3).read_bytes().decode("utf-8").replace(
        "motivo=intencion.motivo, efectos_a_actualizar=",
        "motivo=intencion.motivo, presupuestable=None, efectos_a_actualizar=")
    assert violaciones_i3_v3(texto)


def test_i4_v3_identidad_guarda_y_despues_op21():
    fn = _nodo(EXCEPCION_V3, "corregir_categoria_v3.operacion")
    identidad, guarda = _llamadas(fn, "_identidad"), _llamadas(fn, "validar_categoria_y_magnitudes")
    datos, corregir = _llamadas(fn, "DatosCorreccion"), _llamadas(fn, "corregir")
    assert len(identidad) == len(guarda) == len(datos) == len(corregir) == 1
    assert identidad[0].lineno < guarda[0].lineno < datos[0].lineno <= corregir[0].lineno


def test_i3_v3_solo_app_llama_al_adaptador():
    for p in _productivos_py():
        ruta = _rel(p)
        if ruta == EXCEPCION_V3:
            continue
        arbol = ast.parse(p.read_bytes().decode("utf-8"))
        for n in ast.walk(arbol):
            if isinstance(n, ast.ImportFrom) and n.module == "app.api.ejecucion_categoria_v3":
                raise AssertionError(f"{ruta} importa nombres de la excepcion V3")
            if isinstance(n, ast.ImportFrom) and n.module == "app.api" and any(
                    a.name == "ejecucion_categoria_v3" for a in n.names):
                assert ruta == "backend/app/api/app.py", ruta
                usados = {m.attr for m in ast.walk(arbol) if isinstance(m, ast.Attribute)
                          and isinstance(m.value, ast.Name) and m.value.id == "ejv3"}
                assert usados == {"corregir_categoria_v3"}, usados


# ------------------------------------------------------------------ F06 T1-F06 B3 N1 (regla v2, lista cerrada)
REGISTRO.update({
    ("backend/app/patrimonio/gasto_propiedad.py", "<modulo>"): (
        "R", "L-GASTO-PROPIEDAD (F06 B3)", "SQL de lectura: categoria_id del efecto principal del gasto de la propiedad"),
    ("backend/app/patrimonio/gasto_propiedad.py", "validar_clase"): (
        "R", "C-MEJ-01 forma", "categoria obligatoria con REPARACION/GASTO_CORRIENTE y prohibida con MEJORA; no escribe"),
    ("backend/app/patrimonio/gasto_propiedad.py", "componer_gasto"): (
        "A_FRONTERA", "C-MEJ-01 -> OP-22", "sella categoria_id en el efecto GASTO; MEJORA sin categoria; la guarda C-a "
        "la invoca registrar_gasto en la rama de intencion nueva"),
    ("backend/app/patrimonio/gasto_propiedad.py", "registrar_gasto"): (
        "GUARDA", "C-MEJ-01", "punto de invocacion de validar_seleccion_categoria tras la identidad (OP-22) y antes de "
        "componer"),
    ("backend/app/patrimonio/gasto_propiedad.py", "registrar_gasto.datos"): (
        "A_FRONTERA", "C-MEJ-01 -> OP-22", "pasa la categoria de la peticion a componer_gasto"),
    ("backend/app/patrimonio/gasto_propiedad.py", "registrar_mejora_historica.datos"): (
        "R", "C-MEJ-02", "categoria_id=None fijo (MEJORA sin categoria)"),
    ("backend/app/patrimonio/gasto_propiedad.py", "leer_gasto"): (
        "R", "L-GASTO-PROPIEDAD", "copia categoria_id del efecto principal a la lectura"),
    ("backend/app/patrimonio/correccion_clase.py", "<modulo>"): (
        "R", "C-MEJ-03", "SQL de lectura del efecto y snapshot de auditoria con categoria_id (§III.4)"),
    ("backend/app/patrimonio/correccion_clase.py", "_dto"): (
        "R", "C-MEJ-03 DTO", "categoria obligatoria hacia gasto y prohibida hacia MEJORA; no escribe"),
    ("backend/app/patrimonio/correccion_clase.py", "_efectos"): ("R", "C-MEJ-03", "lee categoria_id de los efectos del hecho"),
    ("backend/app/patrimonio/correccion_clase.py", "canonica"): ("R", "C-MEJ-03 identidad", "categoria_id en el sello"),
    ("backend/app/patrimonio/correccion_clase.py", "corregir_naturaleza_patrimonial"): (
        "GUARDA", "C-MEJ-03", "lock FOR SHARE de la categoria (nivel 4) e invocacion de validar_seleccion_categoria "
        "tras la identidad (§III.3.6) y antes de escribir"),
    ("backend/app/patrimonio/correccion_clase.py", "_escribir"): (
        "A_FRONTERA", "C-MEJ-03 -> efectos_repository", "sella la categoria del efecto destino GASTO tras la guarda C-a; "
        "hacia MEJORA, None"),
    ("backend/app/patrimonio/dto_b3.py", "GastoPropiedad"): ("R", "DTO C-MEJ-01", "declaracion de campo"),
    ("backend/app/patrimonio/dto_b3.py", "CorregirClase"): ("R", "DTO C-MEJ-03", "declaracion de campo"),
})
MENCIONES_CLIENTE.update({
    "mobile/src/api/rentas.ts": "tipos del wire de rentas (F06-04a M3): categoria_id de W1 (alta) y de L-REN-01 (regla); "
                                "la valida el servidor (W1, RN-14)",
    "mobile/src/api/patrimonio_b3.ts": "tipos del wire de B3: categoria_id de C-MEJ-01, de L-GASTO-PROPIEDAD y de C-MEJ-03 "
                                       "(F06 B3, R; C-a en servidor)",
    "mobile/src/domain/gasto_propiedad.ts": "envio de C-MEJ-01 y C-MEJ-03 con la categoria elegida por el usuario "
                                            "(A_FRONTERA via OP-22 / C-MEJ-03; C-a en servidor)",
})

# ------------------------------------------------------------------ F06 T4 AJ-05 (adenda 03 F3, adaptacion declarada)
REGISTRO.update({
    ("backend/app/api/middleware_peticion.py", "<modulo>"): (
        "R", "AJ-05 lista cerrada de rechazos tras COMMIT", "no consumidor: solo nombra el parametro {categoria_id} "
        "en plantillas de ruta; no lee ni escribe categorias"),
})

# ------------------------------------------------------------------ F06 T4 integracion MANT 21 (adenda 01, adaptacion declarada)
# D-C7-07, puntos de miles al teclear; presentacion pura, sin efecto en el camino categorial (origen: fc809be,
# mant-n3-cliente). Una sola alta; la igualdad exacta del conjunto de imports de I13a se conserva.
IMPORTS_CAMINO[REG] = IMPORTS_CAMINO[REG] | {("../domain/importe", "formatearImporteAlTeclear")}

# ------------------------------------------------------------------ F06-04a M3 A11/A11b (v0.51.0; H-GM3-01)
# Contrato M3 v0.4.1 §9.12, D-M3-08: el registro bloquea el ingreso de alquiler sin contrato (A11) y avisa de las rentas
# asociadas (A11b) a partir de la categoria YA elegida. Seis altas exactas; ninguna resuelve ni propone categoria.
IMPORTS_CAMINO[REG] = IMPORTS_CAMINO[REG] | {
    ("../state/rentasApp", "rentasAsociadas"), ("../state/rentasApp", "useRentasDisponiblesOpcional"),
    ("../domain/rentas", "bloqueoAlquilerSinContrato as alquilerSinContrato_"), ("../domain/rentas", "textoA11b"),
    ("../domain/rentas", "TEXTO_A11"), ("../domain/rentas", "TEXTO_A11_FALTA"),
}

# ------------------------------------------------------------------ I3-REGLAS (F06 T5 E1, RN-03; aditiva)
import test_230_f05_d052_no_invocacion_f06 as _t230  # noqa: E402  (fuente unica de la matriz nominal)

_ESCRITORES_REGLAS = {q.split(".", 1)[1]: (f, q) for f, q in _t230.OBJETIVOS_REGLAS}
_DEFINIDORES_REGLAS = {"backend/" + f for f, _ in _t230.OBJETIVOS_REGLAS}


def _refs_escritores_no_autorizadas(rel: str, texto: str, app_dir: pathlib.Path = APP,
                                    base: pathlib.Path = BACKEND) -> list[str]:
    """Nombres de escritores de reglas referenciados en `texto` (fichero `rel`, relativo a la raiz) sin permiso."""
    if rel in _DEFINIDORES_REGLAS:
        return []
    arbol = ast.parse(texto)
    alias_mod = _t230._alias_de_modulos(arbol, app_dir, base)

    def define(fichero_mod: str, nombre: str) -> bool:
        ruta = base / fichero_mod
        return ruta.is_file() and any(isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name == nombre
                                      for n in ast.parse(ruta.read_text(encoding="utf-8")).body)

    vistos: set[str] = set()
    for n in ast.walk(arbol):
        nombre = None
        if isinstance(n, ast.Attribute) and n.attr in _ESCRITORES_REGLAS:
            if isinstance(n.value, ast.Name) and n.value.id in alias_mod and define(alias_mod[n.value.id], n.attr):
                continue                                   # homonimo en un modulo de app (no es el escritor)
            nombre = n.attr
        elif isinstance(n, ast.Name) and n.id in _ESCRITORES_REGLAS:
            nombre = n.id
        elif isinstance(n, ast.alias) and (n.name.split(".")[-1] in _ESCRITORES_REGLAS
                                           or (n.asname or "") in _ESCRITORES_REGLAS):
            nombre = n.name.split(".")[-1]
        elif isinstance(n, ast.Constant) and isinstance(n.value, str) and n.value in _ESCRITORES_REGLAS:
            nombre = n.value
        if nombre:
            vistos.add(nombre)
    modulo = rel[len("backend/"):] if rel.startswith("backend/") else rel
    permitidos = _t230.MATRIZ_ESCRITORES_REGLAS.get(modulo, frozenset())
    return sorted(x for x in vistos if _ESCRITORES_REGLAS[x][1] not in permitidos)


def test_i3_reglas_matriz_nominal_en_todo_backend_app():
    malos = {}
    for p in sorted(APP.rglob("*.py")):
        rel = _rel(p)
        nombres = _refs_escritores_no_autorizadas(rel, p.read_text(encoding="utf-8"))
        if nombres:
            malos[rel] = nombres
    assert malos == {}, f"referencias a escritores de reglas fuera de la matriz nominal (Cons. §7): {malos}"


def test_i3_reglas_controles_positivo_y_negativo():
    llamada = "def f(svc):\n    return svc.cerrar_vigencia()\n"
    adaptador = "def f(svc):\n    cb = svc.corregir_excepcion\n    return cb\n"
    dinamico = "def f(svc):\n    return getattr(svc, 'recalcular_futuras')()\n"
    alias = "from app.services.reglas_service import ReglasService as RS\ncrear_regla = RS.crear_regla\n"
    # positivo: el modulo autorizado puede usar lo suyo
    assert _refs_escritores_no_autorizadas("backend/app/alquileres/terminacion.py", llamada) == []
    # negativo: el mismo texto en otro modulo, o un uso no autorizado en un modulo de la matriz
    assert _refs_escritores_no_autorizadas("backend/app/contratos/x.py", llamada) == ["cerrar_vigencia"]
    assert _refs_escritores_no_autorizadas("backend/app/alquileres/alta.py", adaptador) == ["corregir_excepcion"]  # 04a: alta no corrige excepciones
    assert _refs_escritores_no_autorizadas("backend/app/api/x.py", dinamico) == ["recalcular_futuras"]
    assert _refs_escritores_no_autorizadas("backend/app/api/x.py", alias) == ["crear_regla"]
    # homonimo de app.contratos.repositorio: no es referencia al escritor
    homonimo = "from app.contratos import repositorio as repo\ndef f(s):\n    return repo.cerrar_vigencia(s, 't', [], None)\n"
    assert _refs_escritores_no_autorizadas("backend/app/contratos/x.py", homonimo) == []


# ------------------------------------------------------------------ F06-04a M2 (mandato 56f7f138…; RN-14, RN-03, RN-13)
# Solo altas de funciones NUEVAS de M2 que mencionan categoria_id; ninguna entrada previa cambia.
REGISTRO.update({
    ("backend/app/categorias/servicio.py", "marcar_alquiler"): (
        "CATALOGO", "F06-04a RN-14 (T5 op 13)", "comando del arbol bajo advisory (I8); unico escritor de `codigo`"),
    ("backend/app/categorias/lecturas.py", "en_rama_alquiler"): (
        "R", "F06-04a RN-14/RN-13 rama ALQUILER por codigo", "lectura de la ascendencia; no escribe"),
    ("backend/app/categorias/lecturas.py", "categoria_admite_renta"): (
        "R", "F06-04a W1 categoria de la renta", "lectura bajo el advisory: habilitada, con INGRESO y en la rama"),
    # W1 (app.alquileres.alta; RN-02/RN-03/RN-14): la categoria de la renta entra en la version de la regla.
    ("backend/app/alquileres/alta.py", "MarcaAlquiler"): (
        "CATALOGO", "F06-04a W1 marca ALQUILER", "declaracion de campo: categoria confirmada por el usuario"),
    ("backend/app/alquileres/alta.py", "DatosAltaRenta"): (
        "A_MOTOR", "F06-04a W1", "declaracion de campo: categoria de la renta (None = la raiz ALQUILER)"),
    ("backend/app/alquileres/alta.py", "contenido_canonico"): (
        "R", "F06-04a W1 replay", "copia la categoria al contenido sellado de la intencion; no lee ni escribe"),
    ("backend/app/alquileres/alta.py", "_alta"): (
        "A_MOTOR", "F06-04a W1 (crear_regla con categoria_id)",
        "valida la categoria en servidor bajo el advisory (lecturas) y la pasa a la version de la regla"),
    ("backend/app/alquileres/rutas.py", "MarcaAlquilerDto"): (
        "CATALOGO", "ruta W1 (no expuesta)", "DTO: categoria que el usuario confirma como de alquileres"),
    ("backend/app/alquileres/rutas.py", "AltaRentaDto"): (
        "A_MOTOR", "ruta W1 (no expuesta)", "DTO: categoria de la renta; la valida el servicio"),
    ("backend/app/alquileres/rutas.py", "registrar.alta_renta"): (
        "A_MOTOR", "ruta W1 (no expuesta)", "pasa la categoria del DTO al servicio W1"),
    # W2/W3 (app.alquileres.cobro; RN-05b/RN-09/RN-17): la categoria del INGRESO es la de la version de la regla.
    ("backend/app/alquileres/lecturas.py", "_regla"): (
        "R", "F06-04a M3 L-REN-01 (lectura)", "lee la categoria de la version vigente de la regla de renta; no escribe"),
    ("backend/app/alquileres/repositorio.py", "prevision_a_cobrar"): (
        "R", "F06-04a W2/W3", "lee la categoria de la version de la regla de la prevision; no escribe"),
    ("backend/app/alquileres/cobro.py", "componer_cobro"): (
        "A_MOTOR", "F06-04a W2/W3 (OP-22 de renta)", "copia la categoria de la regla al efecto INGRESO; no la elige el DTO"),
    ("backend/app/alquileres/cobro.py", "cobrar_renta"): (
        "A_MOTOR", "F06-04a W2/W3 (OP-22 de renta)", "pasa la categoria leida de la regla a la composicion"),
})

# ------------------------------------------------------------------ F06 T6 UX agil S2 (adaptacion declarada, precedente adenda 01 MANT 21)
# FORM-AGIL (F09 0.55 §12.107.1): presentacion pura, sin efecto en el camino categorial. Solo altas; la igualdad exacta
# del conjunto de imports de I13a se conserva.
IMPORTS_CAMINO[REG] = IMPORTS_CAMINO[REG] | {
    ("../components/FormAgil", "BloqueNumerado"), ("../components/FormAgil", "LineaResumen"),
    ("../components/FormAgil", "ResumenExpres"), ("../components/FormAgil", "RotuloSeRegistrara"),
    ("../components/RevisarVivienda", "RevisarVivienda"), ("../components/RevisarVivienda", "huellaRevision"),
    ("../components/RevisarVivienda", "TEXTO_REVISION_CAMBIADA"),
}
IMPORTS_CAMINO[SEL] = IMPORTS_CAMINO[SEL] | {("./Basicos", "BotonSecundario"), ("./PantallaSelector", "useCerrarTecladoAlAbrir")}

# ------------------------------------------------------------------ F06 T6 S4–S7-A (ampliacion autorizada de I1, mandato 45edfc8d… §1)
# Solo altas de funciones NUEVAS que consumen categoria_id; ninguna entrada previa cambia.
REGISTRO.update({
    # S4 · presupuesto «Si» por defecto (lectura): ruta aditiva GET /v1/registro/presupuesto-propuesto.
    ("backend/app/api/app.py", "create_app.presupuesto_propuesto"): (
        "PREFERENCIA", "F06 T6 S4 GET /v1/registro/presupuesto-propuesto",
        "lectura: parametro de contexto de la propuesta por tipo; no escribe"),
    # S4 · lee presupuestable_default de la categoria efectiva (owner por RLS + GUC).
    ("backend/app/preferencias/presupuesto_defecto.py", "_categoria_default"): (
        "PREFERENCIA", "F06 T6 S4 lectura de presupuestable_default",
        "lectura: SELECT de una columna de la categoria; no escribe"),
    # S4 · compone la precedencia preferencia > categoria > «Si» por defecto.
    ("backend/app/preferencias/presupuesto_defecto.py", "presupuesto_propuesto"): (
        "PREFERENCIA", "F06 T6 S4 presupuesto propuesto",
        "lectura: reutiliza propuesta_registro y la categoria efectiva; no escribe"),
    # S5 · «Ambos»: DTO de la ruta nueva POST /v1/preferencias/ambos (declaracion de campo).
    ("backend/app/api/dto_t6.py", "ContenidoAmbos"): (
        "R", "F06 T6 S5 DTO de «Ambos»", "declaracion de campo de preferencia; no lee ni escribe"),
    # S5 · nivel de modulo: campo afectado por cada codigo de rechazo (constante, sin acceso a datos).
    ("backend/app/preferencias/ambos.py", "<modulo>"): (
        "PREFERENCIA", "F06 T6 S5 campos de los rechazos", "constante de presentacion del rechazo; no lee ni escribe"),
    # S5 · coherencia del ambito declarado (TERCERO solo con tercero_id, CATEGORIA solo con categoria_id).
    ("backend/app/preferencias/ambos.py", "_ambito_coherente"): (
        "PREFERENCIA", "F06 T6 S5 ambito de la operacion", "validacion en memoria; no lee ni escribe"),
    # S5 · traduce el contenido de la operacion a los valores del writer de siempre.
    ("backend/app/preferencias/ambos.py", "_valores"): (
        "PREFERENCIA", "F06 T6 S5 valores de la operacion", "copia en memoria; no lee ni escribe"),
    # S5 · preflight: validaciones y empate del writer de siempre, sin escribir.
    ("backend/app/preferencias/ambos.py", "preflight"): (
        "PREFERENCIA", "F06 T6 S5 preflight de «Ambos»", "lectura bajo el advisory PREFERENCIAS; no escribe"),
    # S5 · escritura atomica de las dos preferencias con servicio.alta/editar (unico escritor runtime de siempre).
    ("backend/app/preferencias/ambos.py", "ambos"): (
        "PREFERENCIA", "F06 T6 S5 POST /v1/preferencias/ambos",
        "escritura: delega en servicio.alta/editar bajo el advisory, en una transaccion; todas o ninguna"),
})


# ------------------------------------------------------------------ I13a v0.54.0 (0912D: pila de apariencia integrada)
IMPORTS_CAMINO[REG] = (IMPORTS_CAMINO[REG] - {("../theme/tokens", "importe"), ("../theme/tokens", "tipo")}) | {
    ("../components/PanelDescartar", "PanelDescartar"), ("../components/PanelDescartar", "textoDescartar"),
    ("../theme/tema", "useEscala"),
}
IMPORTS_CAMINO[SEL] = (IMPORTS_CAMINO[SEL] - {("../theme/tokens", "tipo")}) | {("../theme/tema", "useEscala")}

# ------------------------------------------------------------------ F06 0912L A1 · 04b (mandato 7c343d8b…; R-04b-09)
# Solo altas de funciones NUEVAS de revision.py; ninguna entrada previa cambia.
REGISTRO.update({
    ("backend/app/alquileres/revision.py", "_version_completa"): (
        "R", "F06 04b W8/W10 (lectura)", "lee la categoria de la version vigente de la regla de renta; no escribe"),
    ("backend/app/alquileres/revision.py", "_nueva_version"): (
        "A_MOTOR", "F06 04b W8/W10 (crear_version)",
        "copia la categoria de la version vigente a la version revisada; no la elige el usuario"),
})


def test_i3_reglas_revision_crear_version_solo_alli():
    # 0912L A1: con la matriz 0.8.0 de test_230, revision.py puede crear versiones y otro modulo de app.alquileres no.
    llamada = "def f(svc):\n    return svc.crear_version()\n"
    assert _refs_escritores_no_autorizadas("backend/app/alquileres/revision.py", llamada) == []
    assert _refs_escritores_no_autorizadas("backend/app/alquileres/terminacion.py", llamada) == ["crear_version"]
    assert _refs_escritores_no_autorizadas("backend/app/alquileres/rutas.py", llamada) == ["crear_version"]
