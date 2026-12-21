#!/usr/bin/env python3
# ============================================================
# GAPTO MOBILE 2027
# Fichero: run_clean_room.py
# Ruta: scripts/postgres/run_clean_room.py
# Version: 0.19.2 (historial completo mas abajo; la cabecera lo repite arriba por la regla R07 del gate)
# Descripción: F03-GATE-01, criterio G4. Reconstruye el baseline completo
#              desde cero aplicando en orden las migrations del repositorio
#              sobre una base virgen, y despues compara el contrato fisico
#              resultante contra el contrato esperado.
#
#              Responde a la unica pregunta que F03-01 afirma y nunca se
#              habia demostrado sobre PostgreSQL 17: que el repositorio
#              reproduce el estado de los proveedores sin pasos manuales.
#
#              No modifica nada del repositorio ni de las bases de trabajo.
#              La base destino se pasa por variable de entorno y debe estar
#              vacia: el script se niega a ejecutar si encuentra el schema
#              gapto, para no destruir por accidente una base en uso.
#
# USO:
#   set GAPTO_CLEANROOM_URL=<dsn de la base virgen>
#   python scripts/postgres/run_clean_room.py
#
#   Opciones:
#     --desde 0002      empieza en esa migration en vez de en la primera
#     --solo-verificar  no aplica nada; solo comprueba el contrato
#     --permitir-sucia  aplica aunque el schema gapto ya exista
#
#   Manifest del bootstrap fresh de instancia (D-131 refinada por D-136):
#     --head 0290           migration final declarada; compone el veredicto
#     --junit RUTA.xml      JUnit de la suite completa ejecutada contra la base
#     --proyecto ID         identificador del proyecto Neon nuevo (declarado)
#     --commit SHA          commit candidato al cierre de fase (declarado)
#     --manifiesto RUTA.json  escribe el manifest con el veredicto
#     --completar-manifiesto RUTA.json  segunda fase: adjunta el JUnit
#
#   El bootstrap tiene dos fases porque la suite no existe hasta que la cadena
#   esta aplicada. Fase 1: se aplica 0001..HEAD y se escribe el manifest con
#   resultado PENDIENTE_SUITE, dejando constancia observada de que los roles
#   los creo esta ejecucion y de que la base estaba virgen. Fase 2: se ejecuta
#   la suite y se completa el mismo manifest con --completar-manifiesto, que
#   vuelve a leer el catalogo y exige que las ocho huellas no hayan cambiado
#   entre ambas fases. Sin esa comprobacion, la fase 2 no probaria que la suite
#   se ejecuto contra el estado certificado en la fase 1.
#
#   El manifest separa SIEMPRE lo observado de lo declarado. Observado es lo
#   que este script lee del catalogo y del JUnit. Declarado es lo que el
#   operador afirma y el script NO puede comprobar: que el proyecto es nuevo,
#   cual es su identificador y sobre que commit se ejecuta. Esa separacion es
#   el requisito explicito de D-136 y evita que el manifest parezca probar mas
#   de lo que prueba.
#
# NOTA SOBRE 0001. El provisioning de roles es de INSTANCIA, no de base. Si
# la base virgen vive en la misma instancia que una base ya provisionada,
# los cinco roles gapto ya existen y 0001 aborta con su propio postcheck de
# ROLE DRIFT, que es correcto y deliberado. En ese caso se usa --desde 0002
# y el clean-room demuestra reproducibilidad DE LA BASE, no de la instancia.
# Reproducir tambien la instancia exige un proyecto nuevo.
# Versión: 0.27.0 -- F06 1221 FIX-GATE [F06-56] (decision 17bt, T-NEON-03 a; mandato N1). Exclusion EXPLICITA y AUDITABLE de dos
#                    modulos del gate de PROVEEDOR: TESTS_SOLO_LOCALES_EN_GATE_PROVEEDOR (test_052 y test_056, con su motivo:
#                    requieren host local / CREATE ROLE y SET SESSION AUTHORIZATION, no disponibles para neondb_owner). Solo actua
#                    con --gate-proveedor (que exige --proyecto): sin el flag nada cambia y en local los dos modulos siguen
#                    corriendo y fallando si el contrato se rompe. Con el flag, el veredicto exige que el JUnit contenga TODO
#                    modulo de tests/database y tests/backend salvo esos dos (un tercero ausente = razon de fallo) y el
#                    manifiesto escribe `gate_proveedor` con la lista, el motivo y los modulos ausentes. Nuevo --listar-exclusiones-gate
#                    (imprime los --ignore de pytest). Sin DDL; no cambia ninguna huella ni contrato.
# Versión: 0.26.0 -- F06 1221 FIX-0357 [F06-56] (decisiones 17br/17bs, T-NEON-02; mandato N1). La 0357 se CORRIGE (no estaba
#                    publicada): sus cuatro GRANT pasan a ejecutarse bajo SET ROLE gapto_owner (el RESET ROLE se mueve tras ellos);
#                    sin DDL nuevo. Nuevo SHA-256 de la 0357: 13d48b544be7f6a0e780d1dee933cd8baded6af465e6da1f02481948ae42e999
#                    (antes 64eb14bdf9568c9cdf524002cbb51ddac728648e3cba18bb24a3437060d52e78). Contrato fisico y las ocho huellas
#                    D-111 de 0357 MEDIDAS de nuevo en un replay local 0001..0357 (PostgreSQL 17.5): IGUALES a las de 0.25.0 (h7_grants
#                    no incluye el otorgante; los privilegios son los mismos). Solo cambia VERSION_RUNNER y los comentarios.
# Versión: 0.25.0 -- F06 1221 GATE-0357 (decision 17bl-4, T-GATE-01 a; mandato N1). Se REGISTRA la 0357 como head
#                    certificable: CONTRATOS_POR_HEAD['0357'], HUELLAS_D111_POR_HEAD['0357'] (huellas D-111 MEDIDAS en un
#                    replay local 0001..0357 sobre PostgreSQL 17.5 desechable, iguales a las provisionales de 0.24.0),
#                    HEADS_QUE_EXIGEN_REFERENCIA_D111 y TESTS_EXIGIDOS_POR_HEAD (los de 0356 + test_055). CONTRATO_POR_DEFECTO
#                    sigue en 0355. Reversion de la decision 10e (61a980e) para el runner: lo exigen test_053 0.3.0 y
#                    test_055 0.2.0. La certificacion de proveedor (gate Neon/Supabase 0357) sigue pendiente. Candidato
#                    historico 0281fc2 usado como referencia.
# Versión: 0.24.0 -- RUN0357 [F06-53] (1217i; SIN commit, candidato). El runner YA declaraba 0354, 0355 y
#                    0356 con contrato y huellas D-111; el FALLO de api0 (funciones 34/35, triggers 65/68)
#                    fue por lanzar SIN --head: el contrato por defecto SIGUE en 0355 (decision de 0.23.0;
#                    test_048/049/050 lo fijan), y 0356 exige --head 0356. Las huellas de 0354, 0355 y 0356
#                    se RE-OBSERVARON en local (PostgreSQL 17.5, 0001..0356, cluster desechable) y
#                    COINCIDEN con las declaradas; siguen provisionales hasta Neon. Se deja la estructura
#                    para 0357 (rama ta-a1-04b @2b1e921): CONTRATO_0357_PROVISIONAL y
#                    HUELLAS_D111_0357_PROVISIONAL, observadas en local, NO registradas en
#                    CONTRATOS_POR_HEAD ni en HUELLAS_D111_POR_HEAD (se registran al integrar la 0357).
#                    test_052 comprueba que el contrato cubre las migrations hasta el head declarado.
# Versión: 0.23.0 -- F06 T4 P-RB206-1 (mandato 753bebb2… §2.6, enmienda 01 257be460…):
#                    se DECLARA el head 0356 (G2 deduplicada con memo de transaccion):
#                    CONTRATO_0356 = 0355 con funciones 35 y triggers no internos 68
#                    (constraint triggers 44, sin cambios); tests de 0355 + test_051
#                    exigidos; 0356 en HEADS_QUE_EXIGEN_REFERENCIA_D111; referencia
#                    D-111 MEDIDA en el replay local 0001..0356 (PostgreSQL 17.5 UTC):
#                    cambian h5, h6 y los recuentos; h1..h4, h7 y h8 identicas a 0355.
#                    Provisional hasta el humo de Neon. El contrato por defecto (sin
#                    --head) SIGUE en 0355: 0356 se certifica con --head 0356 y asi no
#                    cambian los tests que fijan el defecto (test_048..050).
# Versión: 0.22.0 -- F06 T3-F06 Bloque 3 F06-02/03 (mandato v1.2 §9, paso 2). Se
#                    DECLARA la referencia D-111 de 0355 MEDIDA en el replay local
#                    0001..0355 (PostgreSQL 17.5, UTC, commit 101e90e): solo cambia
#                    h2 frente a 0354; h1, h3..h8 y recuentos iguales.
# Versión: 0.21.0 -- F06 T3-F06 Bloque 3 F06-02/03 (mandato v1.2 §5 L-06-T3 y §9;
#                    contrato v1.1 §IX). Se DECLARA el head 0355 (MIG-ALQ-ROLES):
#                    CONTRATO_0355 = 0354 (la CHECK sustituida la cubre h2),
#                    tests de 0354 + test_050 exigidos y 0355 en
#                    HEADS_QUE_EXIGEN_REFERENCIA_D111. La referencia D-111 de 0355
#                    queda PENDIENTE_REPLAY (None, fail-closed) hasta medirla en
#                    el replay 0001..0355. Sin --head el contrato por defecto
#                    pasa a 0355 (mismos valores que 0354).
# Versión: 0.20.0 -- F06 T3-F06 bloque 2 F06-01H (mandato v1.1 §8.5; contrato v0.4
#                    §10.1.8). Se DECLARA el head 0354 (MIG-HIP-GAR): seis
#                    funciones y siete triggers (tres constraint triggers
#                    diferidos). CONTRATO_0354 = 0353 con funciones 34,
#                    triggers no internos 65 y constraint triggers 44; tests de
#                    0353 + test_049 exigidos; referencia D-111 medida en
#                    laboratorio local 17.5 UTC (provisional hasta el humo de
#                    Neon). Cambian h2, h5, h6 y los recuentos; h1, h3, h4,
#                    h7 y h8 identicas a 0353.
# Versión: 0.19.0 -- F06 T2-F06 · CAT-VIV N1 (mandato v1.1 §2.1.8; L-03, reapertura
#                    parcial de F03 por 0353). Se DECLARA el head 0353:
#                    CONTRATO_0353 = 0352 (la columna NOT NULL DEFAULT false la
#                    cubre h1; ningun CHECK, indice, ACL ni trigger), tests de
#                    0352 + test_048 exigidos, y referencia D-111 medida en
#                    laboratorio local 17.5 UTC (provisional hasta que la
#                    confirme el humo de Neon). Cambia solo h1 y los recuentos
#                    (788 columnas); h2 identica en PostgreSQL <= 17 (los NOT
#                    NULL no estan en pg_constraint). Se CONSERVAN intactos el
#                    contrato, los tests y la referencia de 0352 (R-0352-14).
#                    Sin --head el contrato por defecto pasa a 0353.
# Versión: 0.18.0 -- F03 · N1 de 0352 (mandato v1.4, lote 22; D-208; dictamen de
#                    diseno 0352 AJ-0352-06). Se DECLARA el head 0352:
#                    CONTRATO_0352 = 0351 (6 columnas y 3 CHECK los cubren h1/h2;
#                    ACL, policies, triggers, funciones e indices sin cambios),
#                    test_046 y test_047 exigidos, y referencia D-111 medida en
#                    laboratorio UTC (provisional hasta Neon, M8: si el proveedor
#                    difiere, STOP con diagnostico). Se CONSERVAN intactos
#                    el contrato, los tests exigidos y la referencia de 0351
#                    (R-0352-14). Sin --head el contrato por defecto pasa a 0352.
# Versión: 0.17.0 -- F06-01 B0 / F06-D002 (0351, PAQUETE v0.2; NO candidato hasta
#                    dictamen). Se DECLARA el head 0351: CONTRATO_0351 = 0350
#                    con runtime_delete 41 (PB0-09 opcion B: siete REVOKE), test_046
#                    exigido, y referencia D-111 MEDIDA SOLO en laboratorio local
#                    17.5 con superusuario y con la topologia de proveedor (D-189);
#                    la medida Neon BASE_CLEANROOM queda PENDIENTE del gate. Cambian
#                    h1 (+3 columnas), h2 (+5 CHECK, -1) y h7 (-7 DELETE); h3..h6 y
#                    h8 identicas a 0350. Sin --head el contrato por defecto pasa a
#                    ser el de 0351, el head de la cadena en esta copia.
# Versión: 0.16.0 -- F03 / D-201 (B1 0350, arquetipo tipos_hecho CONDONACION).
#                    Se DECLARA el head 0350 y, en la misma edicion, su
#                    referencia de huellas D-111, ya MEDIDA: replica local
#                    17.5 (D-189, rol no superusuario; desviacion de version
#                    autorizada) y Neon gapto2027_test (0350 aplicada sobre
#                    0340), coincidentes. 0350 es solo DML (una fila de
#                    catalogo): no mueve ninguna magnitud de CONTRATO ni
#                    ninguna huella, de modo que CONTRATO_0350 y su
#                    referencia son identicos a los de 0340. El PASS de 0350
#                    exige ademas test_045 corrido y verde, sin saltos, que
#                    es quien discrimina 0350 de 0340.
#                    Sin --head el contrato por defecto pasa a ser el de 0350,
#                    con los mismos valores que el de 0340.
# Versión: 0.15.0 -- F03 REABIERTA / D-197. Se DECLARA la referencia de las
#                    ocho huellas D-111 del head 0340, medida con
#                    huellas_d111.sql de forma independiente en la replica
#                    local (17.10, cadena 0002..0340 bajo rol no superusuario
#                    D-189) y en Neon gapto2027_test (17.11, 0340 aplicada
#                    sobre 0330), con coincidencia byte a byte. Solo cambian
#                    h1 y h2 respecto de 0330; h3..h8 son identicas. El
#                    runner deja de estar fail-closed para 0340 y puede
#                    emitir PASS si ademas corren verdes test_041, test_042 y
#                    test_043 sin saltos.
# Versión: 0.14.0 -- F03 REABIERTA / D-197. Se DECLARA el head 0340
#                    (categorias_financieras.icon_key). 0340 no mueve ninguna
#                    magnitud contada por CONTRATO: la columna y su CHECK los
#                    cubren h1 y h2, asi que CONTRATO_0340 es identico a 0330.
#                    El PASS de 0340 exige de forma FAIL-CLOSED que test_041,
#                    test_042 y test_043 hayan corrido y esten verdes, y que
#                    las ocho huellas D-111 coincidan con la referencia
#                    aprobada de 0340. Esa referencia se declara PENDIENTE
#                    (None): mientras no se mida en la replica local y en Neon
#                    gapto2027_test y se declare en una edicion posterior y
#                    separada, el runner NO puede emitir PASS para 0340
#                    (mismo procedimiento que 0330, D-187 DEC-8).
#                    Sin --head el contrato por defecto pasa a ser el de 0340,
#                    que tiene los mismos valores que el de 0330.
#                    Revision P0 (H-01): el manifest escribia "version": "0.11.0"
#                    fijo, de modo que la evidencia de 0.12.0..0.14.0 se
#                    autoidentificaba como 0.11.0. Se centraliza en la constante
#                    VERSION_RUNNER, que test_040 obliga a coincidir con esta
#                    cabecera. Los manifests historicos NO se reescriben.
# Versión: 0.13.0 -- P5-bis. Se DECLARA la referencia aprobada de huellas D-111
#                    del head 0330, medida de forma independiente en la replica
#                    local (17.10) y en Neon gapto2027_test (17.11), con
#                    coincidencia byte a byte en las ocho. Con esto el runner
#                    deja de estar fail-closed para 0330 y puede emitir PASS,
#                    siempre que ademas test_041 y test_042 hayan corrido y
#                    esten verdes (D-187 DEC-8).
# Versión: 0.12.0 -- F03 REABIERTA / D-182..D-187. Se declaran los heads 0320 y
#                    0330. 0320 mueve UNICAMENTE la matriz de runtime
#                    (DELETE 36 -> 48). 0330 NO mueve ninguna magnitud contada
#                    por CONTRATO: sus columnas, CHECK e indices parciales los
#                    cubren las huellas h1, h2 y h3.
#
#                    D-187 DEC-8 impone la consecuencia: como CONTRATO_0320 y
#                    CONTRATO_0330 tienen los mismos recuentos, el CONTRATO por
#                    si solo NO discrimina 0330. Por eso el PASS de un head
#                    pasa a exigir ademas, de forma FAIL-CLOSED:
#                      - que los tests EXIGIDOS de ese head aparezcan en el
#                        JUnit, hayan corrido y no esten fallidos ni saltados;
#                      - que las ocho huellas D-111 coincidan con la REFERENCIA
#                        aprobada para ese head.
#                    Si el head exige referencia y no la tiene declarada, NO se
#                    emite PASS. Es deliberado: la referencia de 0330 se mide en
#                    local y Neon test ANTES del gate y se declara aqui en una
#                    edicion posterior y separada, como exige D-187 DEC-8.
#
#                    NO se amplia CONSULTA_CONTRATO con columnas ni CHECK: eso
#                    cambia la forma del contrato y va en commit separado con su
#                    propio test discriminante (D-187 DEC-8, precedente D-180).
# Versión: 0.11.0 -- D-180. El veredicto pasa a estar TIPADO POR ALCANCE:
#                    INSTANCE_BOOTSTRAP frente a BASE_CLEANROOM, con etiquetas
#                    PASS_/FALLO_ propias y un campo `scope` explicito en el
#                    manifest. Antes, un clean-room de base correcto terminaba
#                    siempre como FALLO por no haber aplicado 0001, cosa
#                    imposible en una instancia ya provisionada. No se relaja
#                    ninguna condicion del PASS de instancia: virginidad,
#                    JUnit presente y con tests, suite verde y contrato sin
#                    discrepancias se exigen igual en ambos alcances. Los
#                    manifests historicos NO se reescriben y la etiqueta de
#                    instancia conserva su forma exacta.
# Versión: 0.10.2 -- D-177 §3 (durabilidad de evidencia). K2 ocurrio porque cuatro
#                    ejecuciones distintas reutilizaron el mismo nombre de fichero
#                    y cada una sobrescribio la anterior, y porque los artefactos
#                    se escribian en logs/, dentro del repositorio, que esta en
#                    .gitignore y desaparece con cada descarga. Ahora el runner:
#                      - SE NIEGA a sobrescribir un manifest existente;
#                      - SE NIEGA a escribir evidencia DENTRO del repositorio;
#                      - registra run_id y marca UTC en el propio manifest;
#                      - avisa si el JUnit que se le pasa vive en el repositorio.
#                    La politica deja de depender de que el operador se acuerde.
# Versión: 0.10.1 -- D-177 §2 (K7). La comprobacion de virginidad miraba UNICAMENTE
#                    el schema gapto. Un residuo en gapto_ext, o las extensiones
#                    btree_gist / pg_trgm ya instaladas, pasaban el preflight y
#                    hacian fallar 0002, que crea ambos schemas con CREATE SCHEMA
#                    sin IF NOT EXISTS y las extensiones WITH SCHEMA gapto_ext.
#                    La frontera correcta NO es "gapto_ext siempre ausente": es
#                    condicional al tramo que se va a aplicar.
#                      cadena que INCLUYE 0002 -> gapto y gapto_ext deben estar
#                        AUSENTES, y btree_gist / pg_trgm no deben existir en
#                        ninguna parte de la base;
#                      cadena que EMPIEZA DESPUES de 0002 -> ambos schemas deben
#                        estar PRESENTES, porque 0002 ya los creo.
#                    --permitir-sucia conserva exactamente su semantica: sigue
#                    siendo la unica forma de saltarse la comprobacion, y no se
#                    debilita.
# Versión: 0.10.0 -- D-172 / migration 0310. El contrato deja de ser un unico dict
#                    global y pasa a estar indexado por HEAD, conservando el
#                    historico: --head 0300 compara contra el contrato de 0300 y
#                    --head 0310 contra el de 0310 (28 funciones, 58 triggers no
#                    internos, 41 constraint triggers), MEDIDO en Neon
#                    gapto2027_test y no previsto. Sin --head se usa el contrato
#                    del head vigente de la cadena, que es 0310.
#                    Un head sin contrato declarado ABORTA con mensaje explicito
#                    en lugar de compararse contra un contrato ajeno: es un
#                    cambio de comportamiento deliberado frente a v0.9.0, donde
#                    cualquier head se comparaba contra el unico contrato global.
#                    El diccionario HUELLAS no se toca: es un sondeo curado de 5
#                    funciones criticas para diagnostico temprano, no un contrato
#                    exhaustivo; la cobertura completa de prosrc vive en la
#                    huella h6_funciones de D-111.
# Versión: 0.9.0  -- F03 REABIERTA / D-168 + D-169 / migration 0300: el CONTRATO
#                    del final de la cadena pasa a 175 FK. No cambian funciones
#                    (26), triggers (54), constraint triggers (37), UNIQUE (41),
#                    EXCLUDE (11), policies (82), vistas (3) ni la matriz de
#                    runtime, porque 0300 es integridad declarativa pura. El
#                    diccionario HUELLAS no cambia: 0300 no toca el prosrc de
#                    ninguna funcion. Usar --head 0300.
#                    ATENCION: 0310 (segunda invariante de D-169) NO esta
#                    autorizada; cuando lo este, este contrato volvera a moverse.
#                    v0.8.0: F03-02 / migration 0290: el CONTRATO del final de la cadena
#                    pasa a 26 funciones, 54 triggers no internos y 37
#                    constraint triggers (D-080: una funcion y seis constraint
#                    triggers). Se anade la huella de fn_check_inversion_principal
#                    y se actualiza la de fn_check_inversion_asignacion_suma tras
#                    la reescritura de P4. Ademas, manifest del bootstrap fresh de
#                    instancia 0001..0290
#                    (D-131 refinada por D-136): --head, --junit, --proyecto,
#                    --commit y --manifiesto. Anade la lectura de las ocho
#                    huellas D-111 y del JUnit de la suite, y compone el
#                    veredicto unico PASS_INSTANCE_BOOTSTRAP_F03_0001_<head>.
#                    Respecto de v0.7.3 cambia el contrato por 0290.
# Versión: 0.7.3  -- F03-02 / migration 0288: el CONTRATO sube a 174 FK.
# Versión: 0.7.2  -- F03-02 / migration 0286: CONTRATO del final de la cadena
#                    pasa a 80 tablas, 82 policies, 169 FK y 41 UNIQUE.
# Versión: 0.7.1  -- F03-02 / migration 0285: CONTRATO del final de la cadena
#                   = 25 funciones, 48 triggers no internos y 31 constraint
#                   triggers, y la huella de fn_check_bolsa_prioridad_alcance
#                   pasa a la de 0285. Sin capacidades nuevas del runner: la
#                   version 0.8.0 sigue reservada al manifest del bootstrap
#                   fresh 0001..0290.
#                   v0.7.0: F03-02 / migration 0280: CONTRATO del final de la cadena
#                   = 21 funciones, 40 triggers no internos, 30 constraint
#                   triggers y 40 UNIQUE. Huellas de participacion, alcance
#                   BOLSA y auditoria sin cambios.
#                   v0.6.0: F03-02 / migration 0270: el CONTRATO del final de la
#                   cadena pasa a 19 funciones, 39 triggers no internos y 23
#                   constraint triggers. Las HUELLAS de participacion, alcance
#                   BOLSA y auditoria no cambian (0270 no toca esas funciones).
#                   v0.5.0: F03-02 / migration 0260: huellas esperadas de
#                   fn_check_participacion_suma y fn_check_bolsa_prioridad_alcance
#                   pasan a las de 0260 (fail-closed y cambio de padre).
#                   v0.4.0: F03-02 / migration 0250: las huellas esperadas de
#                   fn_check_participacion_suma y fn_check_bolsa_prioridad_alcance
#                   pasan a las de 0250 (FOR NO KEY UPDATE), porque el runner
#                   aplica siempre la cadena completa del repositorio. El texto
#                   de alcance cita la ultima migration realmente aplicada en
#                   lugar de 0240 fijo.
#                   v0.3.0: soporta los dos modos y se niega a mezclarlos: BOOTSTRAP DE
#                   INSTANCIA aplicando 0001 sobre una instancia sin roles, con
#                   postflight de los cinco roles creados; y CLEAN-ROOM DE BASE
#                   arrancando en 0002 sobre instancia ya provisionada, con
#                   preflight de solo lectura. El resultado se etiqueta segun el
#                   modo realmente ejecutado.
#                   v0.2.0: preflight de roles y etiquetado de alcance.
# ============================================================

from __future__ import annotations

import argparse
import json
import uuid
from datetime import datetime, timezone
import re
import xml.etree.ElementTree as ET
import os
import sys
from pathlib import Path

# Version del runner que se materializa en el manifest. Debe coincidir con la
# primera linea "Versión:" de la cabecera; test_040 lo comprueba.
VERSION_RUNNER = "0.27.0"

try:
    import psycopg
except ImportError:  # pragma: no cover
    sys.exit("Falta psycopg. Instala con: python -m pip install \"psycopg[binary]\"")


# Contrato fisico esperado al final de la cadena (0290). Base: D-109; 0270
# anade 4 funciones, 5 triggers y 4 constraint triggers; 0280 cambia 1 funcion
# por 3, 6 triggers BEFORE por 7 constraint triggers y anade 3 UNIQUE; 0286
# anade la tabla puente efecto_cuentas (+1 tabla, +1 policy, +3 FK, +1 UNIQUE,
# +1 SELECT/INSERT/UPDATE de runtime, sin funciones ni triggers); 0288 sube a
# 174 FK sin tocar funciones ni triggers; 0290 anade la funcion
# fn_check_inversion_principal y seis constraint triggers de D-080, y reescribe
# fn_check_inversion_asignacion_suma dejando el advisory como unico lock root;
# 0300 (D-168/D-169) repara la FK compuesta de pertenencia hecho<->conciliacion
# aprobada por D-057 y nunca materializada, subiendo a 175 FK sin tocar
# funciones, triggers, policies ni columnas. El indice compuesto que 0300 anade
# no figura aqui porque este CONTRATO no cuenta indices; lo cubre la huella h3.
# Desde v0.10.0 el contrato esta indexado por head: ver CONTRATOS_POR_HEAD.
CONTRATO_0300 = {
    "tablas": 80,
    "force_rls": 75,
    "policies": 82,
    "foreign_keys": 175,
    "unique_constraints": 41,
    "exclude_constraints": 11,
    "funciones": 26,
    "security_definer": 1,
    "vistas_security_invoker": 3,
    "triggers_no_internos": 54,
    "constraint_triggers": 37,
    "triggers_deshabilitados": 0,
    "policies_autorreferentes": 0,
    "fk_tenant_sin_validar": 0,
    "runtime_select": 80,
    "runtime_insert": 74,
    "runtime_update": 68,
    "runtime_delete": 36,
}

# 0310 (D-169/D-170/D-171) materializa la invariante agregada de aportaciones
# frente a porcion conciliada: dos funciones nuevas y cuatro constraint
# triggers diferidos. No toca tablas, FK, UNIQUE, EXCLUDE, policies, vistas,
# GRANTs ni la matriz runtime. Contrato MEDIDO, no previsto.
CONTRATO_0310 = {**CONTRATO_0300, "funciones": 28,
                 "triggers_no_internos": 58, "constraint_triggers": 41}

# Conjunto EXPLICITO Y FINITO de heads con contrato declarado. No se acepta
# "cualquier sucesor": un head desconocido aborta en lugar de compararse
# contra un contrato que no es el suyo.
# 0320 (D-183) devuelve DELETE a doce tablas hijas o puente sin lifecycle
# propio. Es ACL puro: no toca tablas, columnas, FK, UNIQUE, EXCLUDE, policies,
# funciones, triggers ni vistas. Contrato PREVISTO; se medira en P3/P5.
CONTRATO_0320 = {**CONTRATO_0310, "runtime_delete": 48}

# 0330 (D-184/D-185) anade cinco columnas nullable, nueve CHECK y dos indices
# unicos parciales. NINGUNA de esas tres cosas figura en este CONTRATO: las
# columnas y los CHECK los cubren h1 y h2, y los indices h3 (ver la nota de
# cabecera sobre por que este contrato no cuenta indices). El diccionario es
# por tanto identico al de 0320. Se declara expresamente en vez de aliasarlo
# para que el head 0330 sea aceptado sin ambiguedad, y la discriminacion real
# la aportan TESTS_EXIGIDOS_POR_HEAD y HUELLAS_D111_POR_HEAD.
CONTRATO_0330 = {**CONTRATO_0320}

# 0340 (D-197) anade una columna nullable y un CHECK en categorias_financieras.
# Ninguna de las dos cosas figura en este CONTRATO (las cubren h1 y h2), de modo
# que es identico al de 0330. Se declara expresamente por el mismo motivo que
# 0330: aceptar el head sin ambiguedad y delegar la discriminacion en
# TESTS_EXIGIDOS_POR_HEAD y HUELLAS_D111_POR_HEAD.
CONTRATO_0340 = {**CONTRATO_0330}

# 0350 (D-201) inserta una fila de catalogo en tipos_hecho (CONDONACION). Es
# solo DML: no toca ninguna magnitud de este CONTRATO ni ninguna huella D-111.
# Se declara expresamente por el mismo motivo que 0330 y 0340; la
# discriminacion la aporta test_045 en TESTS_EXIGIDOS_POR_HEAD.
CONTRATO_0350 = {**CONTRATO_0340}

# 0351 (F06-D002, F06-01 B0) anade tres columnas nullable y cinco CHECK (uno
# sustituye a otro), siembra dos tipos_hecho y revoca DELETE de runtime en
# siete tablas sin lifecycle de borrado. De este CONTRATO solo se mueve
# runtime_delete (48 -> 41); columnas y CHECK los cubren h1 y h2, el ACL h7.
CONTRATO_0351 = {**CONTRATO_0350, "runtime_delete": 41}

# F06-01 B2-B3 / 0352 (N1 de 0352): seis columnas nullable y tres CHECK en
# propiedades. Ningun campo del CONTRATO cambia: columnas y CHECK los cubren
# h1 y h2; ACL (h7), policies, triggers, funciones e indices identicos a 0351.
CONTRATO_0352 = {**CONTRATO_0351}

# T2-F06 CAT-VIV / 0353 (L-03): una columna boolean NOT NULL DEFAULT false en
# categorias_financieras. Ningun campo del CONTRATO cambia: la columna la cubre
# h1; sin CHECK, indice, ACL, policy, trigger ni funcion.
CONTRATO_0353 = {**CONTRATO_0352}

# T3-F06 F06-01H / 0354 (MIG-HIP-GAR; contrato v0.4 §10.1.3): seis funciones de
# trigger/validacion y siete triggers (tres constraint triggers diferidos). Sin
# tablas, columnas, indices, FK, policies ni ACL nuevos.
CONTRATO_0354 = {**CONTRATO_0353, "funciones": 34, "triggers_no_internos": 65, "constraint_triggers": 44}

# T3-F06 F06-02/03 / 0355 (MIG-ALQ-ROLES; contrato v1.1 §IX): sustituye
# ck_contrato_participantes__rol conservando el nombre (+ AGENCIA y
# ADMINISTRADOR). Ningun campo del CONTRATO cambia: la definicion la cubre h2;
# sin tablas, columnas, indices, FK, policies, ACL, funciones ni triggers.
CONTRATO_0355 = {**CONTRATO_0354}

# F06 T4 / 0356 (P-RB206-1, opcion M): una funcion de invalidacion del memo de G2 y
# tres triggers ordinarios AFTER ROW; el despachador de G2 se reemplaza (h6). Sin
# tablas, columnas, indices, FK, policies, ACL ni constraint triggers nuevos.
CONTRATO_0356 = {**CONTRATO_0355, "funciones": 35, "triggers_no_internos": 68}

# 0357 (ta-a1-04b, SHA 13d48b54...e999, corregida por FIX-0357). Medido en local (PostgreSQL 17.5, replay 0001..0357, GATE-0357 1221
# y repetido en FIX-0357 1221 con el mismo resultado) y registrado como head desde 0.25.0; la certificacion de proveedor (Neon/Supabase) sigue pendiente. El nombre
# _PROVISIONAL se conserva por compatibilidad con test_053.
CONTRATO_0357_PROVISIONAL = {**CONTRATO_0356, "tablas": 82, "force_rls": 77, "policies": 84,
                             "foreign_keys": 181, "unique_constraints": 44, "exclude_constraints": 13,
                             "funciones": 36, "triggers_no_internos": 70,
                             "runtime_select": 82, "runtime_insert": 76}

CONTRATOS_POR_HEAD = {
    "0300": CONTRATO_0300,
    "0310": CONTRATO_0310,
    "0320": CONTRATO_0320,
    "0330": CONTRATO_0330,
    "0340": CONTRATO_0340,
    "0350": CONTRATO_0350,
    "0351": CONTRATO_0351,
    "0352": CONTRATO_0352,
    "0353": CONTRATO_0353,
    "0354": CONTRATO_0354,
    "0355": CONTRATO_0355,
    "0356": CONTRATO_0356,
    "0357": CONTRATO_0357_PROVISIONAL,
}

# Head vigente de la cadena cuando no se declara --head.
CONTRATO_POR_DEFECTO = CONTRATO_0355


# ------------------------------------------------------------
# D-187 DEC-8 — discriminacion de head mas alla del CONTRATO
# ------------------------------------------------------------
# Modulos de test cuya EJECUCION EFECTIVA Y VERDE es condicion del PASS para
# cada head. Conjunto EXPLICITO Y FINITO: un head no listado no exige ninguno,
# y eso es una afirmacion consciente, no un descuido.
TESTS_EXIGIDOS_POR_HEAD = {
    "0320": ("test_041_f03_04_0320_delete_correccion_agregada",),
    "0330": ("test_041_f03_04_0320_delete_correccion_agregada",
             "test_042_f03_04_0330_geolocalizacion_y_presentacion"),
    "0340": ("test_041_f03_04_0320_delete_correccion_agregada",
             "test_042_f03_04_0330_geolocalizacion_y_presentacion",
             "test_043_f03_05_0340_categoria_icon_key"),
    "0350": ("test_041_f03_04_0320_delete_correccion_agregada",
             "test_042_f03_04_0330_geolocalizacion_y_presentacion",
             "test_043_f03_05_0340_categoria_icon_key",
             "test_045_f03_06_0350_tipo_hecho_condonacion"),
    "0351": ("test_041_f03_04_0320_delete_correccion_agregada",
             "test_042_f03_04_0330_geolocalizacion_y_presentacion",
             "test_043_f03_05_0340_categoria_icon_key",
             "test_045_f03_06_0350_tipo_hecho_condonacion",
             "test_046_f06_01_0351_base_patrimonial"),
    "0352": ("test_041_f03_04_0320_delete_correccion_agregada",
             "test_042_f03_04_0330_geolocalizacion_y_presentacion",
             "test_043_f03_05_0340_categoria_icon_key",
             "test_045_f03_06_0350_tipo_hecho_condonacion",
             "test_046_f06_01_0351_base_patrimonial",
             "test_047_f06_01_0352_completitud_coste"),
    "0353": ("test_041_f03_04_0320_delete_correccion_agregada",
             "test_042_f03_04_0330_geolocalizacion_y_presentacion",
             "test_043_f03_05_0340_categoria_icon_key",
             "test_045_f03_06_0350_tipo_hecho_condonacion",
             "test_046_f06_01_0351_base_patrimonial",
             "test_047_f06_01_0352_completitud_coste",
             "test_048_f06_cat_viv_0353"),
    "0354": ("test_041_f03_04_0320_delete_correccion_agregada",
             "test_042_f03_04_0330_geolocalizacion_y_presentacion",
             "test_043_f03_05_0340_categoria_icon_key",
             "test_045_f03_06_0350_tipo_hecho_condonacion",
             "test_046_f06_01_0351_base_patrimonial",
             "test_047_f06_01_0352_completitud_coste",
             "test_048_f06_cat_viv_0353",
             "test_049_f06_01h_0354_garantias"),
    "0355": ("test_041_f03_04_0320_delete_correccion_agregada",
             "test_042_f03_04_0330_geolocalizacion_y_presentacion",
             "test_043_f03_05_0340_categoria_icon_key",
             "test_045_f03_06_0350_tipo_hecho_condonacion",
             "test_046_f06_01_0351_base_patrimonial",
             "test_047_f06_01_0352_completitud_coste",
             "test_048_f06_cat_viv_0353",
             "test_049_f06_01h_0354_garantias",
             "test_050_f06_02_03_0355_roles_participante"),
    "0356": ("test_041_f03_04_0320_delete_correccion_agregada",
             "test_042_f03_04_0330_geolocalizacion_y_presentacion",
             "test_043_f03_05_0340_categoria_icon_key",
             "test_045_f03_06_0350_tipo_hecho_condonacion",
             "test_046_f06_01_0351_base_patrimonial",
             "test_047_f06_01_0352_completitud_coste",
             "test_048_f06_cat_viv_0353",
             "test_049_f06_01h_0354_garantias",
             "test_050_f06_02_03_0355_roles_participante",
             "test_051_f06_t4_0356_g2_dedup"),
    "0357": ("test_041_f03_04_0320_delete_correccion_agregada",
             "test_042_f03_04_0330_geolocalizacion_y_presentacion",
             "test_043_f03_05_0340_categoria_icon_key",
             "test_045_f03_06_0350_tipo_hecho_condonacion",
             "test_046_f06_01_0351_base_patrimonial",
             "test_047_f06_01_0352_completitud_coste",
             "test_048_f06_cat_viv_0353",
             "test_049_f06_01h_0354_garantias",
             "test_050_f06_02_03_0355_roles_participante",
             "test_051_f06_t4_0356_g2_dedup",
             "test_055_f06_04b_0357_revision_renta"),
}

# Heads cuya certificacion exige comparar las ocho huellas D-111 contra una
# REFERENCIA aprobada. Sin referencia declarada NO hay PASS: fail-closed.
HEADS_QUE_EXIGEN_REFERENCIA_D111 = ("0330", "0340", "0350", "0351", "0352", "0353", "0354", "0355", "0356", "0357")

# Referencia aprobada de las ocho huellas D-111 por head (D-187 DEC-8).
#
# PROCEDENCIA. Los valores de 0330 se midieron con el script canonico
# huellas_d111.sql, de forma independiente, en DOS entornos, y coincidieron
# byte a byte:
#   - replica local PostgreSQL 17.10, cadena 0002..0330 aplicada con un rol
#     NO superusuario equivalente al real (INHERIT FALSE / SET TRUE);
#   - Neon gapto2027_test, PostgreSQL 17.11, misma cadena.
# La coincidencia entre dos versiones menores distintas es consistente con lo
# que D-177 ya establecio sobre la estabilidad de estas huellas.
#
# QUE PRUEBA CADA UNA. h1, h2, h3 y h7 son las unicas que 0320 y 0330 mueven.
# h4, h5, h6 y h8 valen lo MISMO que en 0310 y esa igualdad es la comprobacion
# positiva de que ninguna de las dos migrations toco policies, triggers,
# funciones ni vistas.
#
# Un head presente aqui con valor None significa "referencia pendiente", y el
# veredicto lo trata como fallo: fail-closed.
HUELLAS_D111_POR_HEAD = {
    "0330": {
        "h1_columnas":    "77dcd15cfffb1603e87eccf735c778db",
        "h2_constraints": "03cd8ab403586b8684fb05aa1a3bbf18",
        "h3_indices":     "aceb34183f2156348a3c58ff033c1d53",
        # identicas a 0310: e1b1dd81 / db650e48 / 84f053df / bc29f409
        "h4_policies":    "e1b1dd81a40b8e10c7f1744b25611fb1",
        "h5_triggers":    "db650e488abe0226eb33cbd1e0f63c33",
        "h6_funciones":   "84f053df8ccca616b88bdd9ff8ceb532",
        "h7_grants":      "ea77c87e385e3d6ce567ea46220f63d9",
        "h8_vistas":      "bc29f409364899f99402b8ed06f77149",
        "recuentos":      "777/644/287/82/58/28/1031/3",
    },
    # D-197. Medida en replica local 17.10 y Neon gapto2027_test 17.11, iguales
    # byte a byte. Cambian h1 (+ icon_key) y h2 (+ un CHECK); h3..h8 identicas
    # a 0330, comprobacion positiva de que 0340 no toca indices, policies,
    # triggers, funciones, ACL ni vistas.
    "0340": {
        "h1_columnas":    "3ee95739144438489da541401f2bda54",
        "h2_constraints": "88c1fd66129a21c490e0235b58670cf4",
        "h3_indices":     "aceb34183f2156348a3c58ff033c1d53",
        "h4_policies":    "e1b1dd81a40b8e10c7f1744b25611fb1",
        "h5_triggers":    "db650e488abe0226eb33cbd1e0f63c33",
        "h6_funciones":   "84f053df8ccca616b88bdd9ff8ceb532",
        "h7_grants":      "ea77c87e385e3d6ce567ea46220f63d9",
        "h8_vistas":      "bc29f409364899f99402b8ed06f77149",
        "recuentos":      "778/645/287/82/58/28/1031/3",
    },
    # D-201. Medida en replica local 17.5 (D-189) y Neon gapto2027_test
    # (0350 aplicada sobre 0340), coincidentes. Identica a 0340 en las nueve
    # claves: 0350 es solo DML y las huellas D-111 no miden filas de catalogo.
    "0350": {
        "h1_columnas":    "3ee95739144438489da541401f2bda54",
        "h2_constraints": "88c1fd66129a21c490e0235b58670cf4",
        "h3_indices":     "aceb34183f2156348a3c58ff033c1d53",
        "h4_policies":    "e1b1dd81a40b8e10c7f1744b25611fb1",
        "h5_triggers":    "db650e488abe0226eb33cbd1e0f63c33",
        "h6_funciones":   "84f053df8ccca616b88bdd9ff8ceb532",
        "h7_grants":      "ea77c87e385e3d6ce567ea46220f63d9",
        "h8_vistas":      "bc29f409364899f99402b8ed06f77149",
        "recuentos":      "778/645/287/82/58/28/1031/3",
    },
    # F06-D002 (0351). Medida en laboratorio local 17.5 sobre 0001..0350 + 0351
    # (B0 v0.2), con superusuario y con la topologia de proveedor de D-189;
    # Neon PENDIENTE (gate de B0). Cambian h1, h2 y h7; h3..h6 y h8 = 0350.
    "0351": {
        "h1_columnas":    "532404dcde8bb72632eb4092524240da",
        "h2_constraints": "e75f37843705742be2aa74963fc2eb8c",
        "h3_indices":     "aceb34183f2156348a3c58ff033c1d53",
        "h4_policies":    "e1b1dd81a40b8e10c7f1744b25611fb1",
        "h5_triggers":    "db650e488abe0226eb33cbd1e0f63c33",
        "h6_funciones":   "84f053df8ccca616b88bdd9ff8ceb532",
        "h7_grants":      "933a65b3869cc2030163e60c34e9b163",
        "h8_vistas":      "bc29f409364899f99402b8ed06f77149",
        "recuentos":      "781/649/287/82/58/28/1024/3",
    },
    # 0352 (N1 de 0352). Medida en laboratorio local 17.5 en UTC (lotes 16 y 18 y gate
    # local de este N1, mismo cuerpo SQL); provisional hasta Neon (M8).
    # Cambian h1 (+6 columnas) y h2 (+3 CHECK); h3..h8 = 0351.
    "0352": {
        "h1_columnas":    "0cbd8c06db9267716b1f562b042c20e9",
        "h2_constraints": "ec064731abc0de593f10c9219ef9c5b9",
        "h3_indices":     "aceb34183f2156348a3c58ff033c1d53",
        "h4_policies":    "e1b1dd81a40b8e10c7f1744b25611fb1",
        "h5_triggers":    "db650e488abe0226eb33cbd1e0f63c33",
        "h6_funciones":   "84f053df8ccca616b88bdd9ff8ceb532",
        "h7_grants":      "933a65b3869cc2030163e60c34e9b163",
        "h8_vistas":      "bc29f409364899f99402b8ed06f77149",
        "recuentos":      "787/652/287/82/58/28/1024/3",
    },
    # T2-F06 CAT-VIV / 0353 (L-03). Medida en laboratorio local 17.5 en UTC sobre
    # 0001..0352 + 0353; provisional hasta que la confirme el humo de Neon.
    # Cambia h1 (+ asociada_vivienda boolean NOT NULL DEFAULT false); h2 igual a
    # 0352 (en PostgreSQL <= 17 el NOT NULL no esta en pg_constraint y el DEFAULT
    # lo cubre h1); h3..h8 = 0352.
    "0353": {
        "h1_columnas":    "5139e53d2f4a86e66ce588c7b782bc74",
        "h2_constraints": "ec064731abc0de593f10c9219ef9c5b9",
        "h3_indices":     "aceb34183f2156348a3c58ff033c1d53",
        "h4_policies":    "e1b1dd81a40b8e10c7f1744b25611fb1",
        "h5_triggers":    "db650e488abe0226eb33cbd1e0f63c33",
        "h6_funciones":   "84f053df8ccca616b88bdd9ff8ceb532",
        "h7_grants":      "933a65b3869cc2030163e60c34e9b163",
        "h8_vistas":      "bc29f409364899f99402b8ed06f77149",
        "recuentos":      "788/652/287/82/58/28/1024/3",
    },
    # T3-F06 F06-01H / 0354. Medida en laboratorio local 17.5 UTC (cadena
    # 0001..0354); provisional hasta el humo de Neon. Cambian h2 (tres
    # constraint triggers en pg_constraint), h5 (siete triggers) y h6 (seis
    # funciones); h1, h3, h4, h7 y h8 identicas a 0353.
    "0354": {
        "h1_columnas":    "5139e53d2f4a86e66ce588c7b782bc74",
        "h2_constraints": "f73b39056ab6c1ccfb1dfce92a40062b",
        "h3_indices":     "aceb34183f2156348a3c58ff033c1d53",
        "h4_policies":    "e1b1dd81a40b8e10c7f1744b25611fb1",
        "h5_triggers":    "ec83234794da88cc77d5f9846ef67ae6",
        "h6_funciones":   "8501af31d791fe5cfe5e7fb8c349b407",
        "h7_grants":      "933a65b3869cc2030163e60c34e9b163",
        "h8_vistas":      "bc29f409364899f99402b8ed06f77149",
        "recuentos":      "788/655/287/82/65/34/1024/3",
    },
    # T3-F06 F06-02/03 / 0355 (MIG-ALQ-ROLES). MEDIDA en el replay local
    # 0001..0355 (laboratorio local PostgreSQL 17.5 UTC, commit 101e90e,
    # evidencia_f06_t3_alq3/02_0355_20261120-0145/huellas_0355.json), no
    # declarada a mano. Frente a 0354 solo cambia h2 (la CHECK sustituida);
    # h1, h3..h8 y los recuentos son identicos. Provisional hasta el humo de
    # Neon del paso 10.
    "0355": {
        "h1_columnas":    "5139e53d2f4a86e66ce588c7b782bc74",
        "h2_constraints": "261c2039f18d373cdb501c39d5a2facb",
        "h3_indices":     "aceb34183f2156348a3c58ff033c1d53",
        "h4_policies":    "e1b1dd81a40b8e10c7f1744b25611fb1",
        "h5_triggers":    "ec83234794da88cc77d5f9846ef67ae6",
        "h6_funciones":   "8501af31d791fe5cfe5e7fb8c349b407",
        "h7_grants":      "933a65b3869cc2030163e60c34e9b163",
        "h8_vistas":      "bc29f409364899f99402b8ed06f77149",
        "recuentos":      "788/655/287/82/65/34/1024/3",
    },
    # F06 T4 / 0356 (P-RB206-1). MEDIDA en el replay local 0001..0356 (laboratorio
    # local PostgreSQL 17.5 UTC, evidencia_t4_g2/<ts>/02_migration/
    # huellas_replay_0356_vs_0355.json), no declarada a mano. Frente a 0355 cambian
    # h5 (tres triggers de invalidacion), h6 (funcion nueva y despachador
    # reemplazado) y los recuentos; h1..h4, h7 y h8 identicas. Provisional hasta el
    # humo de Neon.
    "0356": {
        "h1_columnas":    "5139e53d2f4a86e66ce588c7b782bc74",
        "h2_constraints": "261c2039f18d373cdb501c39d5a2facb",
        "h3_indices":     "aceb34183f2156348a3c58ff033c1d53",
        "h4_policies":    "e1b1dd81a40b8e10c7f1744b25611fb1",
        "h5_triggers":    "e3673ef5513224a43985a14d7e696d3b",
        "h6_funciones":   "0226a362fbc13e5130346ec5b0cec19b",
        "h7_grants":      "933a65b3869cc2030163e60c34e9b163",
        "h8_vistas":      "bc29f409364899f99402b8ed06f77149",
        "recuentos":      "788/655/287/82/68/35/1024/3",
    },
}


# Huellas D-111 de 0357, MEDIDAS en local (PostgreSQL 17.5 UTC, replay 0001..0357; GATE-0357 1221). Sin certificar en proveedor.
HUELLAS_D111_0357_PROVISIONAL = {
    "h1_columnas":    "bdf284af6f5931720ecbe97bd6d39016",
    "h2_constraints": "e766df1d302aa528dc7f7360945e9d1a",
    "h3_indices":     "ea5b2393cbc389ed0cf17c619d038811",
    "h4_policies":    "d04f1af37a62b4ae05201b8249b76e74",
    "h5_triggers":    "f7bb7df79b25bfe3e0a2e19a8ed96016",
    "h6_funciones":   "62b250b56a32ea3ee0a7a2c6e4448ed7",
    "h7_grants":      "c3bb0344eeb3feadfe7ab7d68d5b1e2e",
    "h8_vistas":      "bc29f409364899f99402b8ed06f77149",
    "recuentos":      "818/685/298/84/70/36/1047/3",
}

# F06 1221 GATE-0357: se registra la 0357 como head (huellas medidas en replay local; proveedor pendiente).
HUELLAS_D111_POR_HEAD["0357"] = HUELLAS_D111_0357_PROVISIONAL

# F06 1221 FIX-GATE (decision 17bt): modulos que NO se ejecutan en un gate de PROVEEDOR, por limitacion del proveedor y no por
# decision de calidad. Conjunto EXPLICITO Y FINITO (test_057 lo fija literalmente): ampliarlo es un cambio revisado.
# En local estos modulos SIGUEN corriendo y fallan si el contrato se rompe; la exclusion solo se acepta con --gate-proveedor.
TESTS_SOLO_LOCALES_EN_GATE_PROVEEDOR = {
    "test_052_envdev_sin_fixtures": (
        "requiere host local / CREATE ROLE y SET SESSION AUTHORIZATION, no disponibles para neondb_owner: el bootstrap de "
        "ENV-DEV rechaza hosts remotos (_exigir_local) por diseno"),
    "test_056_f06_fix0357_grants_no_superusuario": (
        "requiere host local / CREATE ROLE y SET SESSION AUTHORIZATION, no disponibles para neondb_owner: crea un rol no "
        "superusuario y ejecuta la 0357 con SET SESSION AUTHORIZATION; en el proveedor el replay real de la 0357 con "
        "neondb_owner (no superusuario) ya ejercita el mismo efecto"),
}
DIRECTORIOS_DE_SUITE_GATE = ("tests/database", "tests/backend")


def modulos_de_la_suite(raiz: Path) -> set[str]:
    """Modulos test_* de la suite del gate (tests/database y tests/backend), leidos del disco."""
    return {f.stem for d in DIRECTORIOS_DE_SUITE_GATE
            for f in (raiz / d).rglob("test_*.py")}


def argumentos_pytest_gate_proveedor() -> list[str]:
    """--ignore de pytest para el gate de proveedor: exactamente los modulos de TESTS_SOLO_LOCALES_EN_GATE_PROVEEDOR."""
    return [f"--ignore=tests/database/{m}.py" for m in sorted(TESTS_SOLO_LOCALES_EN_GATE_PROVEEDOR)]


def razones_gate_proveedor(junit: dict, modulos_repo: set[str]) -> list[str]:
    """Con --gate-proveedor: todo modulo de la suite debe estar en el JUnit salvo los declarados como solo locales."""
    ejecutados = set(junit.get("modulos_ejecutados") or ())
    ausentes = sorted(modulos_repo - ejecutados - set(TESTS_SOLO_LOCALES_EN_GATE_PROVEEDOR))
    return [f"gate de proveedor: el JUnit no contiene {m} y no esta declarado como solo local "
            "(la exclusion no se amplia sin un cambio revisado)" for m in ausentes]


def bloque_gate_proveedor(activo: bool, junit: dict | None) -> dict:
    """Bloque del manifiesto que deja por escrito la exclusion de modulos solo locales y su motivo."""
    if not activo:
        return {"activo": False}
    return {
        "activo": True,
        "excluidos_solo_locales": dict(sorted(TESTS_SOLO_LOCALES_EN_GATE_PROVEEDOR.items())),
        "ausentes_del_junit": sorted(set(TESTS_SOLO_LOCALES_EN_GATE_PROVEEDOR)
                                     - set((junit or {}).get("modulos_ejecutados") or ())),
        "decision": "17bt (FIX-GATE, runner 0.27.0)",
    }


def tests_exigidos_de(head):
    """Modulos de test que el head declarado obliga a haber ejecutado."""
    return TESTS_EXIGIDOS_POR_HEAD.get(head, ())


def referencia_d111_de(head):
    """(exige_referencia, referencia). exige=True y referencia=None es fallo."""
    if head not in HEADS_QUE_EXIGEN_REFERENCIA_D111:
        return False, None
    return True, HUELLAS_D111_POR_HEAD.get(head)


def contrato_de(head):
    """Contrato fisico esperado para el head declarado."""
    if head is None:
        return CONTRATO_POR_DEFECTO
    if head not in CONTRATOS_POR_HEAD:
        sys.exit(
            f"--head {head} no tiene contrato fisico declarado en este runner. "
            f"Heads con contrato: {', '.join(sorted(CONTRATOS_POR_HEAD))}. "
            "Declarar uno nuevo es una decision arquitectonica, no un ajuste del runner."
        )
    return CONTRATOS_POR_HEAD[head]

HUELLAS = {
    "fn_registrar_auditoria": "5a9e6ce8e8dc402b3123e3bf5c718725",
    "fn_check_participacion_suma": "b76161555c227a8aa19c3ab513aa4687",
    "fn_check_bolsa_prioridad_alcance": "d1d83d6e38a15190244a26be50d90ad4",
    "fn_check_inversion_asignacion_suma": "3ffd4236dea6f3ad75ad5ffacc5dd247",
    "fn_check_inversion_principal": "1f2cbd5647ae5a013121bdadc41b6c8a",
}

CONSULTA_CONTRATO = """
SELECT
  (SELECT count(*) FROM pg_catalog.pg_tables WHERE schemaname='gapto') AS tablas,
  (SELECT count(*) FROM pg_catalog.pg_class c
     JOIN pg_catalog.pg_namespace n ON n.oid=c.relnamespace
    WHERE n.nspname='gapto' AND c.relkind='r' AND c.relforcerowsecurity) AS force_rls,
  (SELECT count(*) FROM pg_catalog.pg_policies WHERE schemaname='gapto') AS policies,
  (SELECT count(*) FROM pg_catalog.pg_constraint con
     JOIN pg_catalog.pg_class t ON t.oid=con.conrelid
     JOIN pg_catalog.pg_namespace n ON n.oid=t.relnamespace
    WHERE n.nspname='gapto' AND con.contype='f') AS foreign_keys,
  (SELECT count(*) FROM pg_catalog.pg_constraint con
     JOIN pg_catalog.pg_class t ON t.oid=con.conrelid
     JOIN pg_catalog.pg_namespace n ON n.oid=t.relnamespace
    WHERE n.nspname='gapto' AND con.contype='u') AS unique_constraints,
  (SELECT count(*) FROM pg_catalog.pg_constraint con
     JOIN pg_catalog.pg_class t ON t.oid=con.conrelid
     JOIN pg_catalog.pg_namespace n ON n.oid=t.relnamespace
    WHERE n.nspname='gapto' AND con.contype='x') AS exclude_constraints,
  (SELECT count(*) FROM pg_catalog.pg_proc p
     JOIN pg_catalog.pg_namespace n ON n.oid=p.pronamespace
    WHERE n.nspname='gapto') AS funciones,
  (SELECT count(*) FROM pg_catalog.pg_proc p
     JOIN pg_catalog.pg_namespace n ON n.oid=p.pronamespace
    WHERE n.nspname='gapto' AND p.prosecdef) AS security_definer,
  (SELECT count(*) FROM pg_catalog.pg_class c
     JOIN pg_catalog.pg_namespace n ON n.oid=c.relnamespace
    WHERE n.nspname='gapto' AND c.relkind='v'
      AND c.reloptions @> ARRAY['security_invoker=true']) AS vistas_security_invoker,
  (SELECT count(*) FROM pg_catalog.pg_trigger t
     JOIN pg_catalog.pg_class c ON c.oid=t.tgrelid
     JOIN pg_catalog.pg_namespace n ON n.oid=c.relnamespace
    WHERE n.nspname='gapto' AND NOT t.tgisinternal) AS triggers_no_internos,
  (SELECT count(*) FROM pg_catalog.pg_trigger t
     JOIN pg_catalog.pg_class c ON c.oid=t.tgrelid
     JOIN pg_catalog.pg_namespace n ON n.oid=c.relnamespace
    WHERE n.nspname='gapto' AND NOT t.tgisinternal AND t.tgconstraint <> 0)
      AS constraint_triggers,
  (SELECT count(*) FROM pg_catalog.pg_trigger t
     JOIN pg_catalog.pg_class c ON c.oid=t.tgrelid
     JOIN pg_catalog.pg_namespace n ON n.oid=c.relnamespace
    WHERE n.nspname='gapto' AND NOT t.tgisinternal AND t.tgenabled <> 'O')
      AS triggers_deshabilitados,
  (SELECT count(*) FROM pg_catalog.pg_policies p
    WHERE p.schemaname='gapto'
      AND coalesce(p.with_check,'') || coalesce(p.qual,'')
          ~ ('gapto\\.' || p.tablename || '\\M')) AS policies_autorreferentes,
  (SELECT count(*) FROM (
      WITH tenant AS (
        SELECT c.oid, c.relname FROM pg_catalog.pg_class c
          JOIN pg_catalog.pg_namespace n ON n.oid=c.relnamespace
         WHERE n.nspname='gapto' AND c.relkind='r' AND c.relrowsecurity
      ), fks AS (
        SELECT DISTINCT t.relname AS tabla, att.attname AS columna,
               array_length(con.conkey,1) AS ncols
          FROM pg_catalog.pg_constraint con
          JOIN tenant t ON t.oid=con.conrelid
          JOIN tenant tf ON tf.oid=con.confrelid
          CROSS JOIN LATERAL unnest(con.conkey) AS k(attnum)
          JOIN pg_catalog.pg_attribute att
            ON att.attrelid=con.conrelid AND att.attnum=k.attnum
         WHERE con.contype='f' AND att.attname <> 'owner_user_id'
      ), compuestas AS (SELECT tabla, columna FROM fks WHERE ncols>1),
      pol AS (
        SELECT tablename, string_agg(coalesce(with_check,''),' ') AS wc
          FROM pg_catalog.pg_policies WHERE schemaname='gapto' GROUP BY tablename
      )
      SELECT 1 FROM fks f
        LEFT JOIN pol p ON p.tablename=f.tabla
        LEFT JOIN compuestas cc ON cc.tabla=f.tabla AND cc.columna=f.columna
       WHERE f.ncols=1 AND cc.columna IS NULL
         AND coalesce(p.wc,'') NOT LIKE '%' || f.columna || '%'
  ) AS x) AS fk_tenant_sin_validar,
  (SELECT count(*) FROM pg_catalog.pg_class c
     JOIN pg_catalog.pg_namespace n ON n.oid=c.relnamespace
     CROSS JOIN LATERAL pg_catalog.aclexplode(c.relacl) AS acl
     JOIN pg_catalog.pg_roles r ON r.oid=acl.grantee
    WHERE n.nspname='gapto' AND c.relkind='r'
      AND r.rolname='gapto_runtime' AND acl.privilege_type='SELECT') AS runtime_select,
  (SELECT count(*) FROM pg_catalog.pg_class c
     JOIN pg_catalog.pg_namespace n ON n.oid=c.relnamespace
     CROSS JOIN LATERAL pg_catalog.aclexplode(c.relacl) AS acl
     JOIN pg_catalog.pg_roles r ON r.oid=acl.grantee
    WHERE n.nspname='gapto' AND c.relkind='r'
      AND r.rolname='gapto_runtime' AND acl.privilege_type='INSERT') AS runtime_insert,
  (SELECT count(*) FROM pg_catalog.pg_class c
     JOIN pg_catalog.pg_namespace n ON n.oid=c.relnamespace
     CROSS JOIN LATERAL pg_catalog.aclexplode(c.relacl) AS acl
     JOIN pg_catalog.pg_roles r ON r.oid=acl.grantee
    WHERE n.nspname='gapto' AND c.relkind='r'
      AND r.rolname='gapto_runtime' AND acl.privilege_type='UPDATE') AS runtime_update,
  (SELECT count(*) FROM pg_catalog.pg_class c
     JOIN pg_catalog.pg_namespace n ON n.oid=c.relnamespace
     CROSS JOIN LATERAL pg_catalog.aclexplode(c.relacl) AS acl
     JOIN pg_catalog.pg_roles r ON r.oid=acl.grantee
    WHERE n.nspname='gapto' AND c.relkind='r'
      AND r.rolname='gapto_runtime' AND acl.privilege_type='DELETE') AS runtime_delete
"""


# Identidad unica de esta ejecucion (D-177 §3). Se registra en el manifest para
# que dos ejecuciones nunca sean confundibles aunque compartan entorno y head.
RUN_ID = uuid.uuid4().hex[:12]
AHORA_UTC = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def raiz_repositorio() -> Path:
    return Path(__file__).resolve().parent.parent.parent


def problemas_de_ruta_de_evidencia(ruta: Path, raiz: Path, debe_existir: bool) -> list[str]:
    """Discrepancias de una ruta de artefacto frente a la politica de D-177 §3.

    Lista vacia = la ruta es aceptable. Funcion pura sobre rutas: no toca disco
    salvo para resolver y comprobar existencia, de modo que es verificable.

    Dos reglas, y ninguna es cosmetica:
      1. la evidencia se escribe FUERA del repositorio. Escribirla dentro y
         moverla despues fue exactamente lo que perdio cuatro artefactos del
         clean-room: logs/ esta en .gitignore y se borra con cada descarga.
      2. un manifest nuevo NO puede sobrescribir uno existente. Reutilizar un
         nombre fijo para ejecuciones distintas fue lo que borro el log de la
         ejecucion anomala de R7.
    """
    problemas: list[str] = []
    resuelta = ruta.resolve()
    if resuelta.is_relative_to(raiz.resolve()):
        problemas.append(
            f"{resuelta} esta DENTRO del repositorio ({raiz}); la evidencia del gate "
            "se escribe directamente fuera, no se mueve despues")
    if debe_existir:
        if not resuelta.is_file():
            problemas.append(f"{resuelta} no existe y se esperaba un manifest de fase 1")
    elif resuelta.exists():
        problemas.append(
            f"{resuelta} YA existe; un artefacto de evidencia nunca se sobrescribe. "
            "Usa un nombre unico (marca UTC + run_id + entorno + tipo)")
    return problemas


def migrations(desde: str | None) -> list[Path]:
    ruta = raiz_repositorio() / "migrations"
    if not ruta.is_dir():
        sys.exit(f"No encuentro {ruta}. Ejecuta el script desde el repositorio clonado.")
    ficheros = sorted(ruta.glob("*.sql"))
    if desde:
        ficheros = [f for f in ficheros if f.name >= desde]
    return ficheros


ROLES_ESPERADOS = {
    # rol            : (canlogin, superuser, bypassrls)
    "gapto_owner":    (False, False, False),
    "gapto_migrator": (False, False, False),
    "gapto_internal": (False, False, False),
    "gapto_runtime":  (False, False, False),
    "gapto_backup":   (False, False, True),
}


def leer_roles(conexion) -> dict:
    with conexion.cursor() as cursor:
        cursor.execute("""
            SELECT rolname, rolcanlogin, rolsuper, rolbypassrls
              FROM pg_catalog.pg_roles
             WHERE rolname = ANY(%s) ORDER BY rolname
        """, (sorted(ROLES_ESPERADOS),))
        return {f[0]: (f[1], f[2], f[3]) for f in cursor.fetchall()}


def comprobar_roles(encontrados: dict) -> list[str]:
    problemas = []
    for rol, esperado in sorted(ROLES_ESPERADOS.items()):
        real = encontrados.get(rol)
        if real is None:
            print(f"  FALLO  {rol:16} no existe en la instancia")
            problemas.append(f"{rol}: no existe")
            continue
        ok = real == esperado
        print(f"  {'ok  ' if ok else 'FALLO'}  {rol:16} "
              f"login={real[0]} super={real[1]} bypassrls={real[2]}")
        if not ok:
            problemas.append(f"{rol}: atributos {real}, esperados {esperado}")
    return problemas


def preflight_roles(conexion, incluye_0001: bool) -> None:
    """Decide si el estado de roles de la instancia encaja con lo que se va a
    aplicar, y aborta si no.

    Los roles son cluster-scoped: pertenecen a la instancia, no a la base. De
    ahi que existan dos modos legitimos y excluyentes:

      - CLEAN-ROOM DE INSTANCIA. Se aplica 0001 y los cinco roles NO deben
        existir todavia. Es el bootstrap completo.
      - CLEAN-ROOM DE BASE. Se arranca en 0002 sobre una instancia ya
        provisionada, y los cinco roles SI deben existir con sus atributos
        correctos. 0001 no puede ejecutarse aqui porque su postcheck de ROLE
        DRIFT lo impediria, y hace bien.

    Mezclar los dos modos produce una evidencia que no demuestra ninguno de
    los dos, asi que el script se niega.
    """
    encontrados = leer_roles(conexion)
    existentes = sorted(encontrados)

    if incluye_0001:
        print("\nPreflight de roles (modo BOOTSTRAP DE INSTANCIA):")
        if existentes:
            print(f"  FALLO  ya existen roles del modelo: {', '.join(existentes)}")
            sys.exit(
                "\nNo es un bootstrap de instancia: los roles ya estan creados. "
                "0001 abortaria con su propio postcheck de ROLE DRIFT, y hace bien. "
                "Usa --desde 0002 para un clean-room DE BASE, o una instancia nueva."
            )
        print("  ok    ninguno de los cinco roles existe; 0001 los creara")
        return

    print("\nPreflight de roles (modo CLEAN-ROOM DE BASE, solo lectura):")
    problemas = comprobar_roles(encontrados)
    if problemas:
        print()
        for problema in problemas:
            print(f"  - {problema}")
        sys.exit(
            "\nPreflight FALLIDO. Se arranca en 0002, asi que la instancia deberia "
            "estar ya provisionada por 0001 y no lo esta. Este script no provisiona "
            "roles por su cuenta: eso es trabajo de 0001."
        )


def postflight_roles(conexion) -> list[str]:
    """Tras un bootstrap de instancia, 0001 debe haber dejado los cinco roles."""
    print("\nPostflight de roles (los ha creado 0001):")
    return comprobar_roles(leer_roles(conexion))


# Frontera de provisioning. 0002 crea gapto_ext, instala btree_gist y pg_trgm
# dentro de el, y crea gapto. Todo con CREATE ... sin IF NOT EXISTS, de modo que
# cualquier residuo hace fallar la migration.
NAMESPACES_DE_APLICACION = ("gapto", "gapto_ext")
EXTENSIONES_DE_APLICACION = ("btree_gist", "pg_trgm")


def estado_de_provisioning(conexion) -> dict:
    """Lee la frontera real, no solo el schema gapto."""
    with conexion.cursor() as cursor:
        cursor.execute(
            "SELECT nspname FROM pg_catalog.pg_namespace WHERE nspname = ANY(%s)",
            (list(NAMESPACES_DE_APLICACION),))
        presentes = {fila[0] for fila in cursor.fetchall()}
        cursor.execute(
            "SELECT e.extname, n.nspname FROM pg_catalog.pg_extension e "
            "  JOIN pg_catalog.pg_namespace n ON n.oid = e.extnamespace "
            " WHERE e.extname = ANY(%s)",
            (list(EXTENSIONES_DE_APLICACION),))
        extensiones = dict(cursor.fetchall())
    return {
        "schemas": {nombre: (nombre in presentes) for nombre in NAMESPACES_DE_APLICACION},
        "extensiones": {nombre: extensiones.get(nombre) for nombre in EXTENSIONES_DE_APLICACION},
    }


def problemas_de_frontera(estado: dict, incluye_0002: bool) -> list[str]:
    """Discrepancias entre el estado observado y el esperado en ese punto.

    Lista vacia = la base esta en la frontera contractual correcta.

    NO se impone "gapto_ext siempre ausente": si el tramo empieza despues de
    0002, ambos schemas DEBEN existir ya, y su ausencia es tan sospechosa como
    su presencia cuando 0002 va a crearlos.
    """
    problemas: list[str] = []
    for nombre, presente in estado["schemas"].items():
        if incluye_0002 and presente:
            problemas.append(
                f"el schema {nombre} YA existe y 0002 lo crea con CREATE SCHEMA "
                "sin IF NOT EXISTS")
        if not incluye_0002 and not presente:
            problemas.append(
                f"el schema {nombre} NO existe y el tramo empieza despues de 0002, "
                "que es quien lo crea")
    if incluye_0002:
        for nombre, schema in estado["extensiones"].items():
            if schema is not None:
                problemas.append(
                    f"la extension {nombre} ya esta instalada en el schema {schema} "
                    "y 0002 la crea WITH SCHEMA gapto_ext")
    return problemas


def base_esta_vacia(conexion) -> bool:
    """Compatibilidad: virginidad para un tramo que incluye 0002."""
    return not problemas_de_frontera(estado_de_provisioning(conexion), True)


def aplicar(conexion, ficheros: list[Path]) -> None:
    for fichero in ficheros:
        sql = fichero.read_text(encoding="utf-8")
        try:
            with conexion.cursor() as cursor:
                cursor.execute(sql)
        except psycopg.Error as error:
            print(f"  FALLO  {fichero.name}")
            print(f"         {error}")
            sys.exit(
                "\nClean-room INTERRUMPIDO. El repositorio no reproduce el baseline "
                "sin intervencion manual: eso es exactamente lo que este criterio "
                "existe para detectar."
            )
        print(f"  ok     {fichero.name}")


def leer_contrato(conexion) -> dict:
    with conexion.cursor() as cursor:
        cursor.execute(CONSULTA_CONTRATO)
        columnas = [d.name for d in cursor.description]
        valores = cursor.fetchone()
    return dict(zip(columnas, valores))


def leer_huellas(conexion) -> dict:
    with conexion.cursor() as cursor:
        cursor.execute("""
            SELECT p.proname, md5(p.prosrc)
              FROM pg_catalog.pg_proc p
              JOIN pg_catalog.pg_namespace n ON n.oid = p.pronamespace
             WHERE n.nspname='gapto' AND p.proname = ANY(%s)
        """, (sorted(HUELLAS),))
        return dict(cursor.fetchall())


def comparar(obtenido: dict, esperado: dict, titulo: str) -> list[str]:
    print(f"\n{titulo}")
    print("-" * len(titulo))
    fallos = []
    for clave in esperado:
        real = obtenido.get(clave)
        ok = real == esperado[clave]
        marca = "ok  " if ok else "FALLO"
        print(f"  {marca}  {clave:26} esperado={esperado[clave]!s:<34} obtenido={real}")
        if not ok:
            fallos.append(f"{clave}: esperado {esperado[clave]}, obtenido {real}")
    return fallos


def leer_huellas_d111(conexion) -> dict:
    """Las ocho huellas D-111, calculadas con el mismo script canonico que se
    usa contra los proveedores. Son OBSERVADAS: salen del catalogo."""
    fichero = raiz_repositorio() / "scripts" / "postgres" / "huellas_d111.sql"
    with conexion.cursor() as cursor:
        cursor.execute(fichero.read_text(encoding="utf-8"))
        fila = cursor.fetchone()
        nombres = [d.name for d in cursor.description]
    return dict(zip(nombres, fila))


def leer_junit(ruta: Path) -> dict:
    """Resultado de la suite completa. Es OBSERVADO, pero de segunda mano: lo
    produjo pytest, no este script. Se registra tal cual, sin interpretarlo."""
    raiz = ET.parse(ruta).getroot()
    suites = [raiz] if raiz.tag == "testsuite" else list(raiz.iter("testsuite"))
    total = {"tests": 0, "failures": 0, "errors": 0, "skipped": 0}
    for s in suites:
        for clave in total:
            total[clave] += int(s.get(clave, 0) or 0)
    # D-187 DEC-8: ademas de los totales, se necesita saber QUE modulos
    # corrieron y como acabaron. Sin esto, un head cuya unica diferencia
    # observable vive en un test concreto no puede certificarse: una suite
    # verde que simplemente no ejecuto ese test daria PASS.
    ejecutados, con_fallo, saltados = set(), set(), set()
    for s in suites:
        for caso in s.iter("testcase"):
            origen = f"{caso.get('classname', '')} {caso.get('file', '')}"
            # classname llega como 'tests.database.test_042_x' y file como
            # 'tests/database/test_042_x.py'. Se trocea por separador de ruta,
            # punto Y espacio en blanco a la vez: partir solo por '.' dejaba el
            # espacio de la union pegado al nombre y ningun modulo exigido
            # coincidia. La extension .py cae por si sola al ser otra pieza.
            modulo = next((z for z in re.split(r"[./\\\s]+", origen)
                           if z.startswith("test_")), None)
            if not modulo:
                continue
            ejecutados.add(modulo)
            if caso.find("failure") is not None or caso.find("error") is not None:
                con_fallo.add(modulo)
            if caso.find("skipped") is not None:
                saltados.add(modulo)
    total["modulos_ejecutados"] = sorted(ejecutados)
    total["modulos_con_fallo"] = sorted(con_fallo)
    total["modulos_con_saltos"] = sorted(saltados)
    total["fichero"] = ruta.name
    return total


SCOPE_INSTANCIA = "INSTANCE_BOOTSTRAP"
SCOPE_BASE = "BASE_CLEANROOM"


def alcance_de(creo_roles: bool) -> str:
    """El alcance lo determina un unico hecho OBSERVADO: si esta ejecucion creo
    los roles (es decir, si aplico 0001) o si ya existian."""
    return SCOPE_INSTANCIA if creo_roles else SCOPE_BASE


def etiqueta_veredicto(scope: str, primera: str, head: str, ok: bool) -> str:
    """Etiqueta tipada por alcance (D-180).

    La etiqueta de instancia conserva exactamente su forma historica
    (`..._F03_0001_<head>`), de modo que los manifests anteriores siguen siendo
    comparables y no hay que reescribir ninguno.
    """
    return f"{'PASS' if ok else 'FALLO'}_{scope}_F03_{primera}_{head}"


def veredicto(head: str, primera: str, scope: str, fallos: list[str],
              junit: dict | None, base_virgen: bool,
              huellas_d111: dict | None = None,
              gate_proveedor: bool = False,
              modulos_repo: set[str] | None = None) -> tuple[str, list[str]]:
    """Un unico resultado, y las razones exactas si no es PASS.

    D-180. Hasta 0.10.2 solo existia el veredicto de instancia, de modo que un
    clean-room DE BASE correcto acababa etiquetado FALLO por la unica razon de
    no haber aplicado 0001 — algo que en una instancia ya provisionada es
    imposible por diseno, porque 0001 abortaria con su propio ROLE DRIFT. Eso
    hacia ilegible la evidencia: obligaba a leer las razones para descubrir que
    no habia fallado nada.

    Ahora el alcance va en la ETIQUETA y deja de ser una razon de fallo. Lo que
    NO cambia es ninguna condicion del PASS: virginidad, JUnit presente, JUnit
    con tests, suite verde y contrato sin discrepancias se siguen exigiendo
    igual en ambos alcances. Un PASS de BASE no afirma nada sobre la instancia,
    y su propia etiqueta lo dice.

    D-187 DEC-8 anade dos condiciones mas, y ninguna relaja las anteriores:
    los tests exigidos por el head deben haber CORRIDO y estar verdes, y las
    ocho huellas D-111 deben coincidir con la referencia aprobada de ese head.
    Ambas son fail-closed: ausencia de test o ausencia de referencia es fallo,
    nunca silencio.
    """
    razones = list(fallos)
    if not base_virgen:
        razones.append("la base no estaba virgen al empezar")
    faltan_junit = junit is None
    if faltan_junit:
        razones.append("no se aporto el JUnit de la suite completa (--junit)")
    if not faltan_junit:
        if junit["tests"] == 0:
            razones.append("el JUnit no contiene ningun test")
        if junit["failures"] or junit["errors"]:
            razones.append(
                f"la suite no esta verde: failures={junit['failures']} errors={junit['errors']}")

    # F06 1221 FIX-GATE: exclusion explicita de modulos solo locales; solo con --gate-proveedor y con la lista de la suite.
    if gate_proveedor and not faltan_junit:
        if modulos_repo is None:
            razones.append("gate de proveedor: falta la lista de modulos de la suite (fail-closed)")
        else:
            razones.extend(razones_gate_proveedor(junit, modulos_repo))

    # D-187 DEC-8, condicion 1: tests exigidos por el head.
    exigidos = tests_exigidos_de(head)
    if exigidos and faltan_junit:
        razones.append(
            f"el head {head} exige la ejecucion de {', '.join(exigidos)} y no se aporto JUnit")
    elif exigidos:
        ejecutados = set(junit.get("modulos_ejecutados") or ())
        con_fallo = set(junit.get("modulos_con_fallo") or ())
        saltados = set(junit.get("modulos_con_saltos") or ())
        for modulo in exigidos:
            if modulo not in ejecutados:
                razones.append(
                    f"el head {head} exige {modulo} y el JUnit no lo contiene")
            elif modulo in con_fallo:
                razones.append(f"{modulo} ha fallado")
            elif modulo in saltados:
                razones.append(
                    f"{modulo} tiene casos SALTADOS; la cobertura exigida por el head "
                    f"{head} no se ha ejercitado")

    # D-187 DEC-8, condicion 2: huellas D-111 contra la referencia del head.
    exige_ref, referencia = referencia_d111_de(head)
    if exige_ref:
        if referencia is None:
            razones.append(
                f"el head {head} exige una referencia aprobada de huellas D-111 y "
                "HUELLAS_D111_POR_HEAD no la declara; declararla es decision "
                "arquitectonica, no ajuste de este runner")
        elif huellas_d111 is None:
            razones.append(f"el head {head} exige huellas D-111 y no se han leido")
        else:
            for clave in sorted(referencia):
                if huellas_d111.get(clave) != referencia[clave]:
                    razones.append(
                        f"huella {clave}: {huellas_d111.get(clave)} != referencia "
                        f"{referencia[clave]} del head {head}")

    return etiqueta_veredicto(scope, primera, head, not razones), razones


def escribir_manifiesto(ruta: Path, observado: dict, declarado: dict,
                        resultado: str, razones: list[str], scope: str) -> None:
    contenido = {
        "artefacto": "run_clean_room.py",
        "version": VERSION_RUNNER,
        "decision": "D-131 refinada por D-136, D-172, D-177, D-180",
        "run_id": RUN_ID,
        "generado_utc": AHORA_UTC,
        "scope": scope,
        "resultado": resultado,
        "razones": razones,
        "observado": observado,
        "declarado": declarado,
        "nota": ("declarado = afirmaciones del operador que este script no puede "
                 "verificar; observado = leido del catalogo de la base y del JUnit"),
    }
    ruta.write_text(json.dumps(contenido, indent=2, ensure_ascii=False, default=str),
                    encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description="Clean-room de GaptoMobile 2027")
    parser.add_argument("--desde", default=None,
                        help="nombre de fichero desde el que empezar, p.ej. 0002")
    parser.add_argument("--solo-verificar", action="store_true",
                        help="no aplica migrations; solo comprueba el contrato")
    parser.add_argument("--permitir-sucia", action="store_true",
                        help="aplica aunque el schema gapto ya exista")
    parser.add_argument("--head", default=None,
                        help="migration final declarada, p.ej. 0290; activa el manifest")
    parser.add_argument("--junit", default=None,
                        help="JUnit de la suite completa ejecutada contra esta base")
    parser.add_argument("--proyecto", default=None,
                        help="identificador del proyecto nuevo (declarado)")
    parser.add_argument("--commit", default=None,
                        help="commit candidato al cierre de fase (declarado)")
    parser.add_argument("--manifiesto", default=None,
                        help="ruta del manifest JSON a escribir (fase 1)")
    parser.add_argument("--completar-manifiesto", default=None, dest="completar",
                        help="ruta de un manifest de fase 1 al que adjuntar el JUnit")
    parser.add_argument("--gate-proveedor", action="store_true", dest="gate_proveedor",
                        help="la suite se ejecuto en un PROVEEDOR con las exclusiones declaradas en "
                             "TESTS_SOLO_LOCALES_EN_GATE_PROVEEDOR (se escriben con su motivo en el manifest)")
    parser.add_argument("--listar-exclusiones-gate", action="store_true", dest="listar_exclusiones",
                        help="imprime los --ignore de pytest del gate de proveedor y sale")
    args = parser.parse_args()

    if args.listar_exclusiones:
        for modulo, motivo in sorted(TESTS_SOLO_LOCALES_EN_GATE_PROVEEDOR.items()):
            print(f"# {modulo}: {motivo}")
        print(" ".join(argumentos_pytest_gate_proveedor()))
        return 0

    if args.manifiesto and not args.head:
        sys.exit("--manifiesto exige --head: el veredicto se compone con la migration final declarada.")

    raiz = raiz_repositorio()
    for etiqueta, ruta, debe_existir in (
            ("--manifiesto", args.manifiesto, False),
            ("--completar-manifiesto", args.completar, True)):
        if not ruta:
            continue
        problemas = problemas_de_ruta_de_evidencia(Path(ruta), raiz, debe_existir)
        if problemas:
            detalle = "".join(f"\n  - {p}" for p in problemas)
            sys.exit(f"\nRuta de evidencia no aceptable para {etiqueta}:{detalle}")
    if args.junit and Path(args.junit).resolve().is_relative_to(raiz.resolve()):
        print(f"AVISO: el JUnit {args.junit} vive dentro del repositorio. Se leera "
              "igualmente, pero no sobrevivira a una descarga limpia: conservalo "
              "fuera antes de cerrar el paquete de evidencia.")

    if args.gate_proveedor and not (args.junit or args.completar):
        sys.exit("--gate-proveedor solo tiene sentido con --junit / --completar-manifiesto.")

    if args.completar:
        if not args.junit:
            sys.exit("--completar-manifiesto exige --junit con la suite completa.")
        args.solo_verificar = True
        args.head = args.head or json.loads(
            Path(args.completar).read_text(encoding="utf-8"))["declarado"]["head_declarado"]

    dsn = os.getenv("GAPTO_CLEANROOM_URL")
    if not dsn:
        sys.exit(
            "Falta GAPTO_CLEANROOM_URL. Debe apuntar a una base VACIA, nunca a "
            "gapto2027_test ni a la de Supabase en uso."
        )

    with psycopg.connect(dsn, autocommit=True) as conexion:
        with conexion.cursor() as cursor:
            cursor.execute("SELECT current_database(), version()")
            base, version = cursor.fetchone()
        print(f"Base destino: {base}")
        print(f"Motor:        {version.split(' on ')[0]}")

        ficheros = migrations(args.desde)
        incluye_0001 = any(f.name.startswith("0001") for f in ficheros)

        vacia = False
        if args.solo_verificar:
            incluye_0001 = False
        else:
            preflight_roles(conexion, incluye_0001)
            incluye_0002 = any(f.name.startswith("0002") for f in ficheros)
            estado = estado_de_provisioning(conexion)
            problemas_frontera = problemas_de_frontera(estado, incluye_0002)
            vacia = not problemas_frontera
            print("\nFrontera de provisioning "
                  f"({'la cadena incluye 0002' if incluye_0002 else 'el tramo empieza despues de 0002'}):")
            for nombre, presente in estado["schemas"].items():
                print(f"  schema {nombre:<10} {'presente' if presente else 'ausente'}")
            for nombre, schema in estado["extensiones"].items():
                print(f"  extension {nombre:<10} {schema or 'ausente'}")
            if problemas_frontera and not args.permitir_sucia:
                detalle = "".join(f"\n  - {p}" for p in problemas_frontera)
                sys.exit(
                    f"\nLa base '{base}' NO esta en la frontera contractual esperada:{detalle}"
                    "\n\nUsa una base virgen, o --permitir-sucia si sabes lo que haces."
                )
            print(f"\nAplicando {len(ficheros)} migrations desde "
                  f"{ficheros[0].name} hasta {ficheros[-1].name}:\n")
            aplicar(conexion, ficheros)

        problemas_rol = postflight_roles(conexion) if incluye_0001 else []

        contrato = leer_contrato(conexion)
        huellas = leer_huellas(conexion)
        huellas_d111 = leer_huellas_d111(conexion) if args.head else None

    fallos = list(problemas_rol)
    fallos += comparar(contrato, contrato_de(args.head), "CONTRATO FISICO")
    fallos += comparar(huellas, HUELLAS, "HUELLAS DE FUNCION (md5 de prosrc)")

    print()
    if fallos:
        print(f"RESULTADO: FALLO. {len(fallos)} discrepancias:")
        for f in fallos:
            print(f"  - {f}")
        return 1

    print("RESULTADO: OK.")
    print()

    if args.head:
        junit = leer_junit(Path(args.junit)) if args.junit else None
        fase1 = None
        if args.completar:
            fase1 = json.loads(Path(args.completar).read_text(encoding="utf-8"))
        # El alcance se hereda de la fase 1: en la fase 2 el script corre en
        # modo solo-verificar y no puede volver a observar quien creo los roles.
        creo_roles = (fase1["observado"]["roles_creados_en_esta_ejecucion"] if fase1
                      else incluye_0001)
        scope = (fase1.get("scope") if fase1 else None) or alcance_de(creo_roles)
        primera = (fase1["observado"]["migrations_aplicadas"][0][:4] if fase1
                   else ficheros[0].name[:4])
        if fase1 and fase1["observado"]["huellas_d111"] != huellas_d111:
            print("VEREDICTO: " + etiqueta_veredicto(scope, primera, args.head, False))
            print("  - las ocho huellas han cambiado entre la fase 1 y la fase 2")
            return 1
        virgen = fase1["observado"]["base_virgen_al_empezar"] if fase1 else vacia
        proyecto_decl = args.proyecto or (fase1["declarado"]["proyecto"] if fase1 else None)
        if args.gate_proveedor and not proyecto_decl:
            sys.exit("--gate-proveedor exige un proveedor declarado (--proyecto, o el de la fase 1): en local no se excluye nada.")
        modulos_repo = modulos_de_la_suite(raiz) if args.gate_proveedor else None
        resultado, razones = veredicto(
            args.head, primera, scope, fallos, junit, virgen, huellas_d111,
            gate_proveedor=args.gate_proveedor, modulos_repo=modulos_repo)
        observado = {
            "base": base,
            "motor": version.split(" on ")[0],
            "migrations_aplicadas": (fase1["observado"]["migrations_aplicadas"] if fase1
                                     else [f.name for f in ficheros]),
            "head_observado": (fase1["observado"]["head_observado"] if fase1
                               else ficheros[-1].name[:4]),
            "contrato_fisico": contrato,
            "huellas_d111": huellas_d111,
            "huellas_prosrc": huellas,
            "roles_creados_en_esta_ejecucion": creo_roles,
            "base_virgen_al_empezar": virgen,
            "suite": junit,
            "gate_proveedor": bloque_gate_proveedor(args.gate_proveedor, junit),
        }
        declarado = {
            "head_declarado": args.head,
            "proyecto": args.proyecto or (fase1["declarado"]["proyecto"] if fase1 else None),
            "commit": args.commit or (fase1["declarado"]["commit"] if fase1 else None),
            "proyecto_nuevo_sin_roles_gapto_previos": bool(
                args.proyecto or (fase1 and fase1["declarado"]["proyecto"])) and creo_roles,
        }
        if not args.completar and args.manifiesto and junit is None:
            resultado, razones = "PENDIENTE_SUITE", [
                "fase 1 completada; falta ejecutar la suite y completar el manifest "
                "con --completar-manifiesto y --junit"]
        if observado["head_observado"] != args.head:
            razones.append(
                f"head observado {observado['head_observado']} != head declarado {args.head}")
            resultado = etiqueta_veredicto(scope, primera, args.head, False)
        print(f"ALCANCE:   {scope}")
        print(f"VEREDICTO: {resultado}")
        for r in razones:
            print(f"  - {r}")
        destino = args.completar or args.manifiesto
        if destino:
            escribir_manifiesto(Path(destino), observado, declarado, resultado,
                                razones, scope)
            print(f"Manifest escrito en {destino}")
        if razones and resultado != "PENDIENTE_SUITE":
            return 1
        print()
    if incluye_0001:
        print("ALCANCE DE ESTA EVIDENCIA: clean-room DE INSTANCIA, es decir bootstrap")
        print("completo desde cero. Ninguno de los cinco roles gapto existia antes de")
        print("empezar; los ha creado 0001 durante esta misma ejecucion, y el postflight")
        print("confirma que quedan con los atributos esperados. La cadena completa")
        print(f"0001..{ficheros[-1].name[:4]} se aplica sin SET search_path manual, sin parches temporales y")
        print("sin ningun paso manual.")
    else:
        print("ALCANCE DE ESTA EVIDENCIA: clean-room DE BASE sobre una instancia")
        print("previamente provisionada. Los cinco roles gapto son cluster-scoped y ya")
        print("existian, de modo que 0001 no se ha ejecutado: se ha verificado en modo")
        print("solo lectura que existen con los atributos correctos. Esto NO es un")
        print("bootstrap completo de instancia; demostrarlo exigiria una instancia nueva.")
        print()
        print("Dentro de ese alcance: el repositorio reproduce el baseline aplicando las")
        print("migrations desde 0002 en orden, sin SET search_path manual, sin parches")
        print("temporales y sin ningun paso manual.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
