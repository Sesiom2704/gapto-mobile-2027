-- ============================================================
-- GAPTO MOBILE 2027
-- Fichero: precheck_0357_diagnostico.sql
-- Ruta: scripts/postgres/precheck_0357_diagnostico.sql
-- Descripcion: Precheck DIAGNOSTICO de la migration 0357 (F06-04b), SOLO LECTURA (contrato tanda A v0.2.2
--   §A1.2.5 y §A1.2 bis.3-4, AJ-TA-03/04 y AJ-TAD-02 (a)). Sirve para decidir si se intenta aplicar 0357; NO es
--   vinculante: el vinculante va dentro de la transaccion de la propia 0357, tras LOCK TABLE.
--   Una transaccion REPEATABLE READ READ ONLY con ROLLBACK; no escribe nada (ni DO con escrituras).
--   Q0 · admision: solo un rol que salte RLS (superusuario o BYPASSRLS) ve todos los owners; si no, el veredicto
--        es NO_INTERPRETABLE y el resultado no vale como limpio (AJ-TA-03).
--   Q1 regla de renta en varios contratos · Q2 owner de la regla distinto del del contrato · Q3 origen de la regla
--   distinto del contrato · Q4 regla con origen CONTRATO que ningun contrato referencia (AJ-TA-04: en el contrato
--   vigente toda regla con origen CONTRATO es de renta) · Q5 clausula de % fijo con porcentaje <= 0.
--   Salida: una fila por anomalia y, al final, una fila VEREDICTO = LIMPIO | ANOMALIAS | NO_INTERPRETABLE.
--   Cualquier anomalia, error SQL o salida incompleta es STOP; nada se corrige (R-04b-01).
--   Uso: psql -v ON_ERROR_STOP=1 -f precheck_0357_diagnostico.sql (nunca contra Neon, Supabase ni ENV-DEV sin
--   mandato).
-- Version: 1.0.0 (M-04b-0 P3, mandato 3790885e…): borrador en evidencia (P3_precheck_0357.sql).
-- Version: 1.1.0 (F06 0912L A1): pasa al repositorio; Q0 da veredicto NO_INTERPRETABLE sin visibilidad global y
--   la ultima fila es el VEREDICTO.
-- ============================================================
BEGIN TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY;

SELECT 'Q0_CONTEXTO' AS fila, current_user AS usuario,
       (SELECT r.rolsuper OR r.rolbypassrls FROM pg_catalog.pg_roles r WHERE r.rolname = current_user) AS visibilidad_global;

SELECT 'Q1_DUPLICADA' AS anomalia, c.regla_renta_id::text AS clave,
       pg_catalog.string_agg(c.entidad_id::text, ',' ORDER BY c.entidad_id) AS detalle
  FROM gapto.contratos c WHERE c.regla_renta_id IS NOT NULL
 GROUP BY c.regla_renta_id HAVING pg_catalog.count(*) > 1;

SELECT 'Q2_OWNER' AS anomalia, c.entidad_id::text AS clave,
       pg_catalog.format('owner_contrato=%s owner_regla=%s regla=%s', ec.owner_user_id, r.owner_user_id, r.id) AS detalle
  FROM gapto.contratos c
  JOIN gapto.entidades ec ON ec.id = c.entidad_id
  JOIN gapto.reglas_financieras r ON r.id = c.regla_renta_id
 WHERE r.owner_user_id IS DISTINCT FROM ec.owner_user_id;

SELECT 'Q3_PERTENENCIA' AS anomalia, c.entidad_id::text AS clave,
       pg_catalog.format('regla=%s origen=%s', r.id, r.entidad_origen_id) AS detalle
  FROM gapto.contratos c
  JOIN gapto.reglas_financieras r ON r.id = c.regla_renta_id
 WHERE r.entidad_origen_id IS DISTINCT FROM c.entidad_id;

SELECT 'Q4_HUERFANA' AS anomalia, r.id::text AS clave,
       pg_catalog.format('contrato_origen=%s', r.entidad_origen_id) AS detalle
  FROM gapto.reglas_financieras r
  JOIN gapto.entidades e ON e.id = r.entidad_origen_id AND e.tipo_entidad = 'CONTRATO'
 WHERE NOT EXISTS (SELECT 1 FROM gapto.contratos c WHERE c.regla_renta_id = r.id);

SELECT 'Q5_PORCENTAJE_NO_POSITIVO' AS anomalia, v.id::text AS clave,
       pg_catalog.format('contrato=%s tipo=%s porcentaje=%s', v.contrato_entidad_id, v.tipo_revision, v.porcentaje_fijo) AS detalle
  FROM gapto.contrato_revision_renta_versiones v
 WHERE v.porcentaje_fijo IS NOT NULL AND v.porcentaje_fijo <= 0;

WITH q AS (
    SELECT (SELECT r.rolsuper OR r.rolbypassrls FROM pg_catalog.pg_roles r WHERE r.rolname = current_user) AS q0,
           (SELECT pg_catalog.count(*) FROM (SELECT 1 FROM gapto.contratos WHERE regla_renta_id IS NOT NULL
                                              GROUP BY regla_renta_id HAVING pg_catalog.count(*) > 1) d) AS q1,
           (SELECT pg_catalog.count(*) FROM gapto.contratos c JOIN gapto.entidades ec ON ec.id = c.entidad_id
              JOIN gapto.reglas_financieras r ON r.id = c.regla_renta_id
             WHERE r.owner_user_id IS DISTINCT FROM ec.owner_user_id) AS q2,
           (SELECT pg_catalog.count(*) FROM gapto.contratos c JOIN gapto.reglas_financieras r ON r.id = c.regla_renta_id
             WHERE r.entidad_origen_id IS DISTINCT FROM c.entidad_id) AS q3,
           (SELECT pg_catalog.count(*) FROM gapto.reglas_financieras r
              JOIN gapto.entidades e ON e.id = r.entidad_origen_id AND e.tipo_entidad = 'CONTRATO'
             WHERE NOT EXISTS (SELECT 1 FROM gapto.contratos c WHERE c.regla_renta_id = r.id)) AS q4,
           (SELECT pg_catalog.count(*) FROM gapto.contrato_revision_renta_versiones
             WHERE porcentaje_fijo IS NOT NULL AND porcentaje_fijo <= 0) AS q5
)
SELECT 'VEREDICTO' AS fila,
       CASE WHEN q0 IS NOT TRUE THEN 'NO_INTERPRETABLE'
            WHEN q1 + q2 + q3 + q4 + q5 > 0 THEN 'ANOMALIAS'
            ELSE 'LIMPIO' END AS veredicto,
       pg_catalog.format('q1=%s q2=%s q3=%s q4=%s q5=%s', q1, q2, q3, q4, q5) AS recuentos
  FROM q;

ROLLBACK;
