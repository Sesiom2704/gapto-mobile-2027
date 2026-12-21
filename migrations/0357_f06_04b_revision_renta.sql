-- ============================================================
-- GAPTO MOBILE 2027
-- Fichero: 0357_f06_04b_revision_renta.sql
-- Ruta: migrations/0357_f06_04b_revision_renta.sql
-- Descripcion: FASE 06 · tren unico, tanda A, bloque A1 (04b, revision de la
--   renta por IPC). Unica migration del tren (C-02). Mandato 0912L
--   (MANDATO_F06_0912L_TANDA_A_IMPLEMENTACION_v1.0, 7c343d8b…) y contrato
--   CONTRATOS_TANDA_A_TREN_UNICO_F06_v0.2.2 (3d743f22…) §A1.2 y §A1.2 bis.
--   Contrato fisico: N1_T5_A_RENTAS_v1.1 §3.2 (cee39ca4…), sustituido en lo
--   indicado por N1_T5_ADENDA_RONDA2_v1.0 §1 (39591155…), y
--   CONTRATO_F06-04_RENTAS_IPC_v0.6.1_E2 §2.2 y §5 «04b» (635c31f8…).
--
--   DECISION 10e (F06-00_Decisiones_Moises_2026-12-10e_0357_solo_local.md,
--   SHA-256 5c8d6a6c4c7b38e0bac8c603a074d147b5216d05c89457c7c2332a68ca95b04f),
--   10-12-2026 06:55, respuesta literal de Moises: «Sí, solo en local
--   (Recomendado)». Se autoriza crear y probar la 0357 SOLO en una rama de
--   trabajo y en clusters PostgreSQL locales desechables. NO se autoriza
--   incorporarla a la cadena certificada, aplicarla en Neon o ENV-DEV, ni
--   merge, promocion o publicacion, ni dar por superado ningun gate. Nivel
--   N-2; N-2 no habilita N-3 (materializacion: DEU-F06-T4-11 resuelta y
--   registrada por D-200, reapertura acotada de F03, proveedor, exposicion y
--   WM 0.36). Por eso este fichero NO se declara en
--   scripts/postgres/run_clean_room.py ni sube HEAD_AUTORIZADO_ENVDEV.
--
--   CONTRATO.
--     1. gapto.contrato_topes_renta (N1A §3.2): tope de la renta de un
--        contrato y su receptor; EXCLUDE sin solape por contrato y por
--        receptor; inmutable salvo el cierre de vigente_hasta (NULL -> fecha
--        >= desde), con trigger BEFORE UPDATE OR DELETE y GRANT UPDATE solo
--        de esa columna al runtime.
--     2. gapto.renta_revisiones (N1A §3.2 + AD2 §1.1-§1.3): una revision por
--        aniversario (UNIQUE parcial WHERE rectifica_a_id IS NULL), cadena
--        lineal de rectificaciones dentro del mismo contrato y aniversario
--        (FK compuesta), matriz de combinaciones de AD2 §1.2 con NULL
--        explicito, motivo obligatorio en NO_APLICADA y en toda
--        rectificacion, columnas de grupo (las seis a la vez) con UNIQUE
--        (grupo, rol), propuesta <= exacta salvo el RECEPTOR (AD2 §1.3).
--        Historico append-only: runtime SELECT, INSERT y guarda
--        gapto.fn_guard_append_only (0130) ante UPDATE/DELETE.
--        E0-05 NEGATIVO (regla_versiones sin UNIQUE (id, regla_id), medido
--        en 0001..0356): la columna regla_id y la FK compuesta de AD2 §1.1 NO
--        existen; la pertenencia version -> regla de renta vive en el
--        servicio bajo el lock de la regla, con O-A21 y su mutante.
--     3. UNIQUE parcial de contratos.regla_renta_id (indice
--        ux_contratos__regla_renta WHERE regla_renta_id IS NOT NULL).
--     4. CHECK ck_contrato_revision_renta_versiones__porcentaje_fijo_positivo
--        (porcentaje_fijo IS NULL OR porcentaje_fijo > 0) en la tabla
--        EXISTENTE de la clausula (R-04b-03; DIS-1a). El NULL por modo se
--        respeta: una clausula IPC sin porcentaje sigue siendo valida.
--     Cambian DOS tablas existentes (contratos y la clausula): R-04b-04
--     reconcilia en el D-200 el texto de N1A §3.2 «ninguna existente cambia».
--
--   RLS. Las dos tablas nuevas son hijas de contratos y siguen el patron de
--   0120 para las tablas hijas de contratos (contrato_participantes,
--   contrato_revision_renta_versiones): sin columna de owner propia; la
--   policy tenant_isolation resuelve el owner por contratos -> entidades.
--   En contrato_topes_renta el WITH CHECK exige ademas que el receptor sea
--   del mismo owner. ENABLE + FORCE: 75 -> 77 tablas con FORCE (control de
--   inventario, no prueba de aislamiento: AJ-TA-01).
--
--   PRECHECKS (AJ-TA-03/04, AJ-TAD-02).
--     (a) DIAGNOSTICO: scripts/postgres/precheck_0357_diagnostico.sql, READ
--         ONLY, aparte, para decidir si se intenta aplicar.
--     (b) VINCULANTE, aqui, en la MISMA transaccion que el DDL:
--         1. LOCK TABLE contratos, entidades, reglas_financieras y
--            contrato_revision_renta_versiones IN SHARE ROW EXCLUSIVE MODE
--            (las cuatro tablas que leen Q1-Q5): ningun INSERT/UPDATE/DELETE
--            concurrente entra hasta el COMMIT; las lecturas siguen.
--         2. Q0-Q5 dentro de una SUBTRANSACCION (bloque PL/pgSQL con
--            EXCEPTION): se levanta FORCE RLS de esas cuatro tablas para que
--            gapto_owner vea todos los owners (ningun rol del esquema tiene
--            BYPASSRLS), se calcula todo, y una excepcion centinela
--            (SQLSTATE G0357) revierte la subtransaccion: FORCE vuelve a su
--            estado y se liberan los AccessExclusiveLock del ALTER (medido:
--            NO FORCE toma AccessExclusiveLock hasta el fin de la
--            transaccion). Asi, entre el fin del precheck y el fin del DDL,
--            SOLO el LOCK explicito impide las escrituras (ROT-TAD-01
--            ventana B; su mutante quita el LOCK y la ventana B falla).
--         3. Q0 es guarda de admision: sin visibilidad global (FORCE sigue
--            activo, el rol no es el propietario o no es gapto_owner) el
--            resultado no es interpretable -> RAISE. Cualquier error SQL
--            distinto del centinela se propaga (STOP).
--         4. Q1 regla de renta en varios contratos; Q2 owner de la regla
--            distinto del owner del contrato; Q3 origen de la regla distinto
--            del contrato; Q4 regla con origen CONTRATO que ningun contrato
--            referencia (AJ-TA-04: toda regla con origen CONTRATO es de
--            renta, verificado en 49b7048); Q5 clausula con porcentaje_fijo
--            <= 0. Cualquier anomalia: RAISE con las filas y ROLLBACK de
--            toda la transaccion. Ninguna correccion automatica (R-04b-01).
--   PRECHECK DE HEAD (fail-closed): 0356 (fn_borrar_memo_cuadro_hipoteca presente;
--     80 tablas, 75 FORCE, 82 policies, 35 funciones, 68 triggers no
--     internos, 44 constraint triggers, 655 constraints sin 'n', 287
--     indices); ninguno de los objetos nuevos existe; E0-05 sigue negativo.
--   POSTCHECKS (fail-closed): 82 tablas, 77 FORCE, 84 policies, 36
--     funciones, 70 triggers no internos, 44 constraint triggers; tablas
--     nuevas de gapto_owner con RLS+FORCE; privilegios exactos de
--     gapto_runtime (renta_revisiones SELECT, INSERT; contrato_topes_renta
--     SELECT, INSERT y UPDATE solo de vigente_hasta); FORCE intacto en las
--     cuatro tablas del precheck.
--
--   LO QUE NO HACE (a proposito). No toca filas. No reserva numeros
--   posteriores. No crea la columna regla_id (E0-05). No crea tabla de tareas
--   (L3 es derivado, R-A1-01). No guarda la fecha efectiva aparte (R-A1-02:
--   rige_desde ya la persiste). No cambia GRANT de tablas existentes.
--
-- Version: 0.1.0 (F06 0912L A1, contrato tanda A v0.2.2 §A1.2/§A1.2 bis; decision 10e, solo local): migration nueva.
-- Version: 0.1.1 (T-NEON-02, decisiones 17br/17bs, FIX-0357 1221): corregida por T-NEON-02, no publicada. Los cuatro GRANT del
--   apartado 6 pasan a ejecutarse bajo SET ROLE gapto_owner y el RESET ROLE se mueve tras ellos. Mismo contrato, sin DDL nuevo.
-- ============================================================

BEGIN;

DO $precheck_0357$
DECLARE
    v_n   bigint;
    v_rep text := '';
BEGIN
    RAISE NOTICE 'F06-04b-0357 PRECHECK: conexion user=% session_user=% db=% servidor=%',
        current_user, session_user, pg_catalog.current_database(), pg_catalog.current_setting('server_version');

    IF NOT pg_catalog.pg_has_role(current_user, 'gapto_owner', 'SET') THEN
        RAISE EXCEPTION 'F06-04b-0357 PRECHECK: el rol % no puede asumir gapto_owner; no se aplica', current_user;
    END IF;

    IF pg_catalog.to_regclass('gapto.renta_revisiones') IS NOT NULL
       OR pg_catalog.to_regclass('gapto.contrato_topes_renta') IS NOT NULL
       OR pg_catalog.to_regclass('gapto.ux_contratos__regla_renta') IS NOT NULL THEN
        RAISE EXCEPTION 'F06-04b-0357 PRECHECK: 0357 ya esta aplicada (o hay objetos con sus nombres); no se reaplica';
    END IF;
    SELECT pg_catalog.count(*) INTO v_n FROM pg_catalog.pg_constraint k
     WHERE k.conrelid = 'gapto.contrato_revision_renta_versiones'::pg_catalog.regclass
       AND k.conname = 'ck_contrato_revision_renta_versiones__porcentaje_fijo_positivo';
    IF v_n <> 0 THEN
        v_rep := v_rep || ' ya existe ck_contrato_revision_renta_versiones__porcentaje_fijo_positivo;';
    END IF;

    -- Head de partida 0356.
    SELECT pg_catalog.count(*) INTO v_n FROM pg_catalog.pg_proc p
     WHERE p.pronamespace = 'gapto'::pg_catalog.regnamespace AND p.proname = 'fn_borrar_memo_cuadro_hipoteca';
    IF v_n <> 1 THEN
        v_rep := v_rep || ' falta gapto.fn_borrar_memo_cuadro_hipoteca (head anterior a 0356);';
    END IF;
    SELECT pg_catalog.count(*) INTO v_n FROM pg_catalog.pg_proc p
     WHERE p.pronamespace = 'gapto'::pg_catalog.regnamespace AND p.proname = 'fn_guard_append_only';
    IF v_n <> 1 THEN
        v_rep := v_rep || ' falta gapto.fn_guard_append_only (0130);';
    END IF;
    SELECT pg_catalog.count(*) INTO v_n FROM pg_catalog.pg_class c
     WHERE c.relnamespace = 'gapto'::pg_catalog.regnamespace AND c.relkind = 'r';
    IF v_n <> 80 THEN v_rep := v_rep || pg_catalog.format(' tablas=%s (esperadas 80);', v_n); END IF;
    SELECT pg_catalog.count(*) INTO v_n FROM pg_catalog.pg_class c
     WHERE c.relnamespace = 'gapto'::pg_catalog.regnamespace AND c.relkind = 'r' AND c.relforcerowsecurity;
    IF v_n <> 75 THEN v_rep := v_rep || pg_catalog.format(' tablas con FORCE=%s (esperadas 75);', v_n); END IF;
    SELECT pg_catalog.count(*) INTO v_n FROM pg_catalog.pg_policy p JOIN pg_catalog.pg_class c ON c.oid = p.polrelid
     WHERE c.relnamespace = 'gapto'::pg_catalog.regnamespace;
    IF v_n <> 82 THEN v_rep := v_rep || pg_catalog.format(' policies=%s (esperadas 82);', v_n); END IF;
    SELECT pg_catalog.count(*) INTO v_n FROM pg_catalog.pg_proc p
     WHERE p.pronamespace = 'gapto'::pg_catalog.regnamespace;
    IF v_n <> 35 THEN v_rep := v_rep || pg_catalog.format(' funciones=%s (esperadas 35);', v_n); END IF;
    SELECT pg_catalog.count(*) INTO v_n FROM pg_catalog.pg_trigger t JOIN pg_catalog.pg_class c ON c.oid = t.tgrelid
     WHERE c.relnamespace = 'gapto'::pg_catalog.regnamespace AND NOT t.tgisinternal;
    IF v_n <> 68 THEN v_rep := v_rep || pg_catalog.format(' triggers=%s (esperados 68);', v_n); END IF;
    SELECT pg_catalog.count(*) INTO v_n FROM pg_catalog.pg_trigger t JOIN pg_catalog.pg_class c ON c.oid = t.tgrelid
     WHERE c.relnamespace = 'gapto'::pg_catalog.regnamespace AND NOT t.tgisinternal AND t.tgconstraint <> 0;
    IF v_n <> 44 THEN v_rep := v_rep || pg_catalog.format(' constraint triggers=%s (esperados 44);', v_n); END IF;
    SELECT pg_catalog.count(*) INTO v_n FROM pg_catalog.pg_constraint k JOIN pg_catalog.pg_class c ON c.oid = k.conrelid
     WHERE c.relnamespace = 'gapto'::pg_catalog.regnamespace AND k.contype <> 'n';
    IF v_n <> 655 THEN v_rep := v_rep || pg_catalog.format(' constraints=%s (esperadas 655);', v_n); END IF;
    SELECT pg_catalog.count(*) INTO v_n FROM pg_catalog.pg_indexes i WHERE i.schemaname = 'gapto';
    IF v_n <> 287 THEN v_rep := v_rep || pg_catalog.format(' indices=%s (esperados 287);', v_n); END IF;

    -- E0-05: si regla_versiones tuviera UNIQUE (id, regla_id), rige la otra rama de AD2 §1.1 (STOP, no se aplica).
    SELECT pg_catalog.count(*) INTO v_n FROM pg_catalog.pg_index x
     WHERE x.indrelid = 'gapto.regla_versiones'::pg_catalog.regclass AND x.indisunique AND x.indnatts = 2;
    IF v_n <> 0 THEN
        v_rep := v_rep || ' E0-05 ya no es negativo (regla_versiones tiene un UNIQUE de dos columnas): rige otra rama de AD2 §1.1;';
    END IF;

    IF v_rep <> '' THEN
        RAISE EXCEPTION 'F06-04b-0357 PRECHECK: BLOQUEA -%', v_rep;
    END IF;
    RAISE NOTICE 'F06-04b-0357 PRECHECK: OK (head 0356)';
END;
$precheck_0357$;

SET ROLE gapto_owner;

-- ============================================================
-- 1) Bloqueo de escrituras de las tablas que comprueba el precheck vinculante
--    (AJ-TAD-02). Se mantiene hasta el COMMIT.
-- ============================================================
LOCK TABLE gapto.contratos, gapto.entidades, gapto.reglas_financieras, gapto.contrato_revision_renta_versiones
    IN SHARE ROW EXCLUSIVE MODE;

-- ============================================================
-- 2) Precheck vinculante Q0-Q5 (subtransaccion revertida por centinela)
-- ============================================================
DO $vinculante_0357$
DECLARE
    v_q0 text := NULL;
    v_q1 bigint; v_q2 bigint; v_q3 bigint; v_q4 bigint; v_q5 bigint;
    v_d1 text; v_d2 text; v_d3 text; v_d4 text; v_d5 text;
    v_rep text := '';
BEGIN
    BEGIN
        ALTER TABLE gapto.contratos NO FORCE ROW LEVEL SECURITY;
        ALTER TABLE gapto.entidades NO FORCE ROW LEVEL SECURITY;
        ALTER TABLE gapto.reglas_financieras NO FORCE ROW LEVEL SECURITY;
        ALTER TABLE gapto.contrato_revision_renta_versiones NO FORCE ROW LEVEL SECURITY;

        -- Q0 · admision: gapto_owner, propietario de las cuatro tablas y FORCE levantado en las cuatro.
        SELECT pg_catalog.string_agg(c.relname, ',' ORDER BY c.relname) INTO v_q0
          FROM pg_catalog.pg_class c
         WHERE c.oid IN ('gapto.contratos'::pg_catalog.regclass, 'gapto.entidades'::pg_catalog.regclass,
                         'gapto.reglas_financieras'::pg_catalog.regclass,
                         'gapto.contrato_revision_renta_versiones'::pg_catalog.regclass)
           AND (c.relforcerowsecurity OR c.relowner <> current_user::pg_catalog.regrole);
        IF current_user <> 'gapto_owner' THEN
            v_q0 := pg_catalog.concat_ws(',', v_q0, 'rol ' || current_user);
        END IF;
        IF v_q0 IS NOT NULL THEN
            -- Sin visibilidad global no se calcula nada: Q1-Q5 quedan NULL y la decision es Q0.
            RAISE EXCEPTION USING ERRCODE = 'G0357', MESSAGE = 'F06-04b-0357 centinela del precheck vinculante (Q0)';
        END IF;

        -- Q1 · una regla de renta en varios contratos.
        SELECT pg_catalog.count(*), pg_catalog.string_agg(d.regla_renta_id::text, ',' ORDER BY d.regla_renta_id)
          INTO v_q1, v_d1
          FROM (SELECT c.regla_renta_id FROM gapto.contratos c WHERE c.regla_renta_id IS NOT NULL
                 GROUP BY c.regla_renta_id HAVING pg_catalog.count(*) > 1) d;
        -- Q2 · owner de la regla distinto del owner del contrato.
        SELECT pg_catalog.count(*), pg_catalog.string_agg(c.entidad_id::text, ',' ORDER BY c.entidad_id)
          INTO v_q2, v_d2
          FROM gapto.contratos c
          JOIN gapto.entidades ec ON ec.id = c.entidad_id
          JOIN gapto.reglas_financieras r ON r.id = c.regla_renta_id
         WHERE r.owner_user_id IS DISTINCT FROM ec.owner_user_id;
        -- Q3 · el origen de la regla no es su contrato.
        SELECT pg_catalog.count(*), pg_catalog.string_agg(c.entidad_id::text, ',' ORDER BY c.entidad_id)
          INTO v_q3, v_d3
          FROM gapto.contratos c
          JOIN gapto.reglas_financieras r ON r.id = c.regla_renta_id
         WHERE r.entidad_origen_id IS DISTINCT FROM c.entidad_id;
        -- Q4 · regla con origen CONTRATO que ningun contrato referencia (huerfana).
        SELECT pg_catalog.count(*), pg_catalog.string_agg(r.id::text, ',' ORDER BY r.id)
          INTO v_q4, v_d4
          FROM gapto.reglas_financieras r
          JOIN gapto.entidades e ON e.id = r.entidad_origen_id AND e.tipo_entidad = 'CONTRATO'
         WHERE NOT EXISTS (SELECT 1 FROM gapto.contratos c WHERE c.regla_renta_id = r.id);
        -- Q5 · clausula con porcentaje fijo <= 0.
        SELECT pg_catalog.count(*), pg_catalog.string_agg(v.id::text, ',' ORDER BY v.id)
          INTO v_q5, v_d5
          FROM gapto.contrato_revision_renta_versiones v
         WHERE v.porcentaje_fijo IS NOT NULL AND v.porcentaje_fijo <= 0;

        RAISE EXCEPTION USING ERRCODE = 'G0357', MESSAGE = 'F06-04b-0357 centinela del precheck vinculante';
    EXCEPTION WHEN SQLSTATE 'G0357' THEN
        NULL;  -- subtransaccion revertida: FORCE restaurado y AccessExclusiveLock del ALTER liberados
    END;

    IF v_q0 IS NOT NULL THEN
        RAISE EXCEPTION 'F06-04b-0357 PRECHECK VINCULANTE: Q0 sin visibilidad global (%); el resultado no es interpretable, no se aplica', v_q0;
    END IF;
    IF v_q1 IS NULL OR v_q2 IS NULL OR v_q3 IS NULL OR v_q4 IS NULL OR v_q5 IS NULL THEN
        RAISE EXCEPTION 'F06-04b-0357 PRECHECK VINCULANTE: resultado incompleto; no se aplica';
    END IF;
    IF v_q1 > 0 THEN v_rep := v_rep || pg_catalog.format(' Q1_DUPLICADA=%s [%s];', v_q1, v_d1); END IF;
    IF v_q2 > 0 THEN v_rep := v_rep || pg_catalog.format(' Q2_OWNER=%s [%s];', v_q2, v_d2); END IF;
    IF v_q3 > 0 THEN v_rep := v_rep || pg_catalog.format(' Q3_PERTENENCIA=%s [%s];', v_q3, v_d3); END IF;
    IF v_q4 > 0 THEN v_rep := v_rep || pg_catalog.format(' Q4_HUERFANA=%s [%s];', v_q4, v_d4); END IF;
    IF v_q5 > 0 THEN v_rep := v_rep || pg_catalog.format(' Q5_PORCENTAJE_NO_POSITIVO=%s [%s];', v_q5, v_d5); END IF;
    IF v_rep <> '' THEN
        RAISE EXCEPTION 'F06-04b-0357 PRECHECK VINCULANTE: STOP -%', v_rep;
    END IF;
    RAISE NOTICE 'F06-04b-0357 PRECHECK VINCULANTE: OK (Q0 visibilidad global; Q1-Q5 = 0)';
END;
$vinculante_0357$;
-- [0357:FIN_PRECHECK_VINCULANTE]

-- ============================================================
-- 3) Tablas existentes: UNIQUE parcial y CHECK de % fijo positivo
-- ============================================================
CREATE UNIQUE INDEX ux_contratos__regla_renta
    ON gapto.contratos (regla_renta_id) WHERE regla_renta_id IS NOT NULL;

ALTER TABLE gapto.contrato_revision_renta_versiones
    ADD CONSTRAINT ck_contrato_revision_renta_versiones__porcentaje_fijo_positivo
        CHECK (porcentaje_fijo IS NULL OR porcentaje_fijo > 0);

-- ============================================================
-- 4) gapto.contrato_topes_renta
-- ============================================================
CREATE TABLE gapto.contrato_topes_renta (
    id uuid NOT NULL DEFAULT pg_catalog.gen_random_uuid(),
    contrato_entidad_id uuid NOT NULL,
    receptor_contrato_entidad_id uuid NOT NULL,
    importe_maximo numeric(14,2) NOT NULL,
    vigente_desde date NOT NULL,
    vigente_hasta date,
    registrada_en timestamptz NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT pk_contrato_topes_renta PRIMARY KEY (id),
    CONSTRAINT ck_contrato_topes_renta__importe_positivo CHECK (importe_maximo > 0),
    CONSTRAINT ck_contrato_topes_renta__receptor_distinto CHECK (receptor_contrato_entidad_id <> contrato_entidad_id),
    CONSTRAINT ck_contrato_topes_renta__vigencia CHECK (vigente_hasta IS NULL OR vigente_hasta >= vigente_desde),
    CONSTRAINT fk_contrato_topes_renta__contrato
        FOREIGN KEY (contrato_entidad_id) REFERENCES gapto.contratos(entidad_id) ON DELETE RESTRICT,
    CONSTRAINT fk_contrato_topes_renta__receptor
        FOREIGN KEY (receptor_contrato_entidad_id) REFERENCES gapto.contratos(entidad_id) ON DELETE RESTRICT,
    CONSTRAINT ex_contrato_topes_renta__contrato
        EXCLUDE USING gist (contrato_entidad_id WITH =, daterange(vigente_desde, vigente_hasta, '[]') WITH &&)
        DEFERRABLE INITIALLY IMMEDIATE,
    CONSTRAINT ex_contrato_topes_renta__receptor
        EXCLUDE USING gist (receptor_contrato_entidad_id WITH =, daterange(vigente_desde, vigente_hasta, '[]') WITH &&)
        DEFERRABLE INITIALLY IMMEDIATE
);

CREATE FUNCTION gapto.fn_contrato_topes_renta_solo_cierre()
RETURNS trigger AS $fn$
BEGIN
    IF TG_OP = 'DELETE' THEN
        RAISE EXCEPTION 'gapto.contrato_topes_renta: DELETE no permitido (fila %)', OLD.id;
    END IF;
    IF OLD.vigente_hasta IS NOT NULL THEN
        RAISE EXCEPTION 'gapto.contrato_topes_renta: el tope % ya esta cerrado; no se reabre ni se cambia su fecha', OLD.id;
    END IF;
    IF NEW.vigente_hasta IS NULL OR NEW.vigente_hasta < OLD.vigente_desde THEN
        RAISE EXCEPTION 'gapto.contrato_topes_renta: el cierre del tope % exige una fecha >= vigente_desde', OLD.id;
    END IF;
    IF (NEW.id, NEW.contrato_entidad_id, NEW.receptor_contrato_entidad_id, NEW.importe_maximo, NEW.vigente_desde,
        NEW.registrada_en)
       IS DISTINCT FROM
       (OLD.id, OLD.contrato_entidad_id, OLD.receptor_contrato_entidad_id, OLD.importe_maximo, OLD.vigente_desde,
        OLD.registrada_en) THEN
        RAISE EXCEPTION 'gapto.contrato_topes_renta: solo se puede cerrar vigente_hasta (tope %)', OLD.id;
    END IF;
    RETURN NEW;
END;
$fn$ LANGUAGE plpgsql;

COMMENT ON FUNCTION gapto.fn_contrato_topes_renta_solo_cierre() IS
    'F06-04b 0357: un tope de renta solo admite cerrar vigente_hasta de NULL a una fecha >= desde; ni DELETE ni cambios de otras columnas (N1A §3.2, O-A34).';

CREATE TRIGGER trg_contrato_topes_renta__solo_cierre
    BEFORE UPDATE OR DELETE ON gapto.contrato_topes_renta
    FOR EACH ROW EXECUTE FUNCTION gapto.fn_contrato_topes_renta_solo_cierre();

ALTER TABLE gapto.contrato_topes_renta ENABLE ROW LEVEL SECURITY;
ALTER TABLE gapto.contrato_topes_renta FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_isolation ON gapto.contrato_topes_renta
    USING (EXISTS (SELECT 1 FROM gapto.contratos m1 JOIN gapto.entidades t1 ON t1.id = m1.entidad_id WHERE m1.entidad_id = contrato_topes_renta.contrato_entidad_id AND t1.owner_user_id = current_setting('gapto.owner_user_id', true)::uuid))
    WITH CHECK (EXISTS (SELECT 1 FROM gapto.contratos m1 JOIN gapto.entidades t1 ON t1.id = m1.entidad_id WHERE m1.entidad_id = contrato_topes_renta.contrato_entidad_id AND t1.owner_user_id = current_setting('gapto.owner_user_id', true)::uuid)
            AND EXISTS (SELECT 1 FROM gapto.contratos m2 JOIN gapto.entidades t2 ON t2.id = m2.entidad_id WHERE m2.entidad_id = contrato_topes_renta.receptor_contrato_entidad_id AND t2.owner_user_id = current_setting('gapto.owner_user_id', true)::uuid));

COMMENT ON TABLE gapto.contrato_topes_renta IS 'F06-04b 0357: tope de la renta de un contrato y contrato receptor del exceso (N1A §3.2; AD2 §1.3-§1.4).';

-- ============================================================
-- 5) gapto.renta_revisiones
-- ============================================================
CREATE TABLE gapto.renta_revisiones (
    id uuid NOT NULL DEFAULT pg_catalog.gen_random_uuid(),
    contrato_entidad_id uuid NOT NULL,
    aniversario date NOT NULL,
    decision varchar(20) NOT NULL,
    modo varchar(20),
    renta_anterior numeric(14,2) NOT NULL,
    indice_referencia varchar(80),
    indice_porcentaje numeric(9,4),
    renta_exacta numeric(22,8),
    renta_propuesta numeric(14,2),
    renta_aplicada numeric(14,2),
    fecha_aviso_inquilino date,
    rige_desde date,
    regla_version_id uuid,
    rectifica_a_id uuid,
    motivo text,
    grupo_revision_id uuid,
    rol_tope varchar(20),
    tope_id uuid,
    total_anterior_grupo numeric(14,2),
    total_exacto_grupo numeric(22,8),
    total_nuevo_grupo numeric(14,2),
    registrada_en timestamptz NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT pk_renta_revisiones PRIMARY KEY (id),
    CONSTRAINT ck_renta_revisiones__decision CHECK (decision IN ('APLICADA','NO_APLICADA')),
    CONSTRAINT ck_renta_revisiones__modo CHECK (modo IS NULL OR modo IN ('INDICE','IMPORTE')),
    CONSTRAINT ck_renta_revisiones__renta_anterior_positiva CHECK (renta_anterior > 0),
    CONSTRAINT ck_renta_revisiones__indice_rango CHECK (indice_porcentaje IS NULL OR indice_porcentaje BETWEEN -50 AND 100),
    CONSTRAINT ck_renta_revisiones__propuesta_positiva CHECK (renta_propuesta IS NULL OR renta_propuesta > 0),
    CONSTRAINT ck_renta_revisiones__aplicada_positiva CHECK (renta_aplicada IS NULL OR renta_aplicada > 0),
    -- AD2 §1.2: las cuatro combinaciones admitidas, con NULL explicito; cualquier otra se rechaza.
    CONSTRAINT ck_renta_revisiones__combinacion CHECK (
        (decision = 'APLICADA' AND modo IS NOT NULL AND modo = 'INDICE'
         AND indice_porcentaje IS NOT NULL AND renta_exacta IS NOT NULL AND renta_propuesta IS NOT NULL
         AND renta_aplicada IS NOT NULL AND fecha_aviso_inquilino IS NOT NULL AND rige_desde IS NOT NULL
         AND regla_version_id IS NOT NULL)
        OR
        (decision = 'APLICADA' AND modo IS NOT NULL AND modo = 'IMPORTE'
         AND indice_porcentaje IS NULL AND renta_exacta IS NULL AND renta_propuesta IS NULL
         AND renta_aplicada IS NOT NULL AND fecha_aviso_inquilino IS NOT NULL AND rige_desde IS NOT NULL
         AND regla_version_id IS NOT NULL)
        OR
        (decision = 'NO_APLICADA' AND modo IS NOT NULL AND modo = 'INDICE'
         AND indice_porcentaje IS NOT NULL AND renta_exacta IS NOT NULL AND renta_propuesta IS NOT NULL
         AND renta_aplicada IS NULL AND fecha_aviso_inquilino IS NULL AND rige_desde IS NULL
         AND regla_version_id IS NULL)
        OR
        (decision = 'NO_APLICADA' AND modo IS NULL
         AND indice_porcentaje IS NULL AND renta_exacta IS NULL AND renta_propuesta IS NULL
         AND renta_aplicada IS NULL AND fecha_aviso_inquilino IS NULL AND rige_desde IS NULL
         AND regla_version_id IS NULL)
    ),
    CONSTRAINT ck_renta_revisiones__motivo CHECK (
        (decision = 'APLICADA' AND rectifica_a_id IS NULL)
        OR (motivo IS NOT NULL AND pg_catalog.btrim(motivo) <> '')
    ),
    -- AD2 §1.3: propuesta <= exacta salvo en la fila RECEPTOR de un grupo con tope.
    CONSTRAINT ck_renta_revisiones__propuesta_no_supera_exacta CHECK (
        renta_exacta IS NULL OR renta_propuesta IS NULL OR rol_tope IS NOT DISTINCT FROM 'RECEPTOR'
        OR renta_propuesta <= renta_exacta
    ),
    CONSTRAINT ck_renta_revisiones__rige_desde CHECK (
        rige_desde IS NULL OR (rige_desde >= aniversario AND EXTRACT(DAY FROM rige_desde) = 1)
    ),
    CONSTRAINT ck_renta_revisiones__no_se_rectifica_a_si_misma CHECK (rectifica_a_id IS NULL OR rectifica_a_id <> id),
    CONSTRAINT ck_renta_revisiones__rol_tope CHECK (rol_tope IS NULL OR rol_tope IN ('TOPADO','RECEPTOR')),
    CONSTRAINT ck_renta_revisiones__grupo_completo CHECK (
        pg_catalog.num_nulls(grupo_revision_id, rol_tope, tope_id, total_anterior_grupo, total_exacto_grupo,
                             total_nuevo_grupo) IN (0, 6)
    ),
    CONSTRAINT uq_renta_revisiones__grupo_rol UNIQUE (grupo_revision_id, rol_tope),
    CONSTRAINT uq_renta_revisiones__rectifica UNIQUE (rectifica_a_id),
    CONSTRAINT uq_renta_revisiones__id_contrato_aniversario UNIQUE (id, contrato_entidad_id, aniversario),
    CONSTRAINT fk_renta_revisiones__contrato
        FOREIGN KEY (contrato_entidad_id) REFERENCES gapto.contratos(entidad_id) ON DELETE RESTRICT,
    CONSTRAINT fk_renta_revisiones__regla_version
        FOREIGN KEY (regla_version_id) REFERENCES gapto.regla_versiones(id) ON DELETE RESTRICT,
    CONSTRAINT fk_renta_revisiones__tope
        FOREIGN KEY (tope_id) REFERENCES gapto.contrato_topes_renta(id) ON DELETE RESTRICT,
    CONSTRAINT fk_renta_revisiones__rectifica_mismo_contrato_aniversario
        FOREIGN KEY (rectifica_a_id, contrato_entidad_id, aniversario)
        REFERENCES gapto.renta_revisiones(id, contrato_entidad_id, aniversario) ON DELETE RESTRICT
);

-- Una revision original por (contrato, aniversario) (O-REN-25f); la vigente es la que nadie rectifica.
CREATE UNIQUE INDEX ux_renta_revisiones__original_por_aniversario
    ON gapto.renta_revisiones (contrato_entidad_id, aniversario) WHERE rectifica_a_id IS NULL;

CREATE INDEX ix_renta_revisiones__regla_version ON gapto.renta_revisiones (regla_version_id);
-- FK con indice de cobertura (invariante de test_012); el UNIQUE de grupo no empieza por tope_id.
CREATE INDEX ix_renta_revisiones__tope ON gapto.renta_revisiones (tope_id);

CREATE TRIGGER trg_renta_revisiones__guard_append_only
    BEFORE UPDATE OR DELETE ON gapto.renta_revisiones
    FOR EACH ROW EXECUTE FUNCTION gapto.fn_guard_append_only();

ALTER TABLE gapto.renta_revisiones ENABLE ROW LEVEL SECURITY;
ALTER TABLE gapto.renta_revisiones FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_isolation ON gapto.renta_revisiones
    USING (EXISTS (SELECT 1 FROM gapto.contratos m1 JOIN gapto.entidades t1 ON t1.id = m1.entidad_id WHERE m1.entidad_id = renta_revisiones.contrato_entidad_id AND t1.owner_user_id = current_setting('gapto.owner_user_id', true)::uuid))
    WITH CHECK (EXISTS (SELECT 1 FROM gapto.contratos m1 JOIN gapto.entidades t1 ON t1.id = m1.entidad_id WHERE m1.entidad_id = renta_revisiones.contrato_entidad_id AND t1.owner_user_id = current_setting('gapto.owner_user_id', true)::uuid)
            -- D-099: toda FK tenant de una columna se valida en el WITH CHECK (una FK no ve RLS).
            AND (renta_revisiones.regla_version_id IS NULL OR EXISTS (SELECT 1 FROM gapto.regla_versiones v2 JOIN gapto.reglas_financieras r2 ON r2.id = v2.regla_id WHERE v2.id = renta_revisiones.regla_version_id AND r2.owner_user_id = current_setting('gapto.owner_user_id', true)::uuid))
            AND (renta_revisiones.tope_id IS NULL OR EXISTS (SELECT 1 FROM gapto.contrato_topes_renta tp JOIN gapto.entidades t3 ON t3.id = tp.contrato_entidad_id WHERE tp.id = renta_revisiones.tope_id AND t3.owner_user_id = current_setting('gapto.owner_user_id', true)::uuid AND renta_revisiones.contrato_entidad_id IN (tp.contrato_entidad_id, tp.receptor_contrato_entidad_id))));

COMMENT ON TABLE gapto.renta_revisiones IS 'F06-04b 0357: revision anual de la renta (APLICADA / NO_APLICADA), append-only, con rectificacion por fila nueva (N1A §3.2; AD2 §1-§2).';

-- ============================================================
-- 6) GRANTs: historico sin UPDATE/DELETE; tope solo con cierre de vigente_hasta.
-- Corregida por T-NEON-02 (17br/17bs, no publicada): los GRANT se ejecutan bajo SET ROLE gapto_owner
-- (propietario de las tablas); con RESET ROLE antes, un rol no superusuario miembro de gapto_owner
-- (INHERIT FALSE, p. ej. neondb_owner) no concedia nada (aviso, no error) y el POSTCHECK veia NULL.
-- ============================================================
GRANT SELECT, INSERT ON gapto.renta_revisiones TO gapto_runtime;
GRANT SELECT, INSERT ON gapto.contrato_topes_renta TO gapto_runtime;
GRANT UPDATE (vigente_hasta) ON gapto.contrato_topes_renta TO gapto_runtime;
GRANT SELECT ON gapto.renta_revisiones, gapto.contrato_topes_renta TO gapto_backup;

RESET ROLE;

DO $postcheck_0357$
DECLARE
    v_n bigint;
    v_t text;
BEGIN
    SELECT pg_catalog.count(*) INTO v_n FROM pg_catalog.pg_class c
     WHERE c.relnamespace = 'gapto'::pg_catalog.regnamespace AND c.relkind = 'r';
    IF v_n <> 82 THEN RAISE EXCEPTION 'F06-04b-0357 POSTCHECK: tablas = % (esperadas 82)', v_n; END IF;
    SELECT pg_catalog.count(*) INTO v_n FROM pg_catalog.pg_class c
     WHERE c.relnamespace = 'gapto'::pg_catalog.regnamespace AND c.relkind = 'r' AND c.relforcerowsecurity;
    IF v_n <> 77 THEN RAISE EXCEPTION 'F06-04b-0357 POSTCHECK: tablas con FORCE = % (esperadas 77)', v_n; END IF;
    SELECT pg_catalog.count(*) INTO v_n FROM pg_catalog.pg_policy p JOIN pg_catalog.pg_class c ON c.oid = p.polrelid
     WHERE c.relnamespace = 'gapto'::pg_catalog.regnamespace;
    IF v_n <> 84 THEN RAISE EXCEPTION 'F06-04b-0357 POSTCHECK: policies = % (esperadas 84)', v_n; END IF;
    SELECT pg_catalog.count(*) INTO v_n FROM pg_catalog.pg_proc p WHERE p.pronamespace = 'gapto'::pg_catalog.regnamespace;
    IF v_n <> 36 THEN RAISE EXCEPTION 'F06-04b-0357 POSTCHECK: funciones = % (esperadas 36)', v_n; END IF;
    SELECT pg_catalog.count(*) INTO v_n FROM pg_catalog.pg_trigger t JOIN pg_catalog.pg_class c ON c.oid = t.tgrelid
     WHERE c.relnamespace = 'gapto'::pg_catalog.regnamespace AND NOT t.tgisinternal;
    IF v_n <> 70 THEN RAISE EXCEPTION 'F06-04b-0357 POSTCHECK: triggers = % (esperados 70)', v_n; END IF;
    SELECT pg_catalog.count(*) INTO v_n FROM pg_catalog.pg_trigger t JOIN pg_catalog.pg_class c ON c.oid = t.tgrelid
     WHERE c.relnamespace = 'gapto'::pg_catalog.regnamespace AND NOT t.tgisinternal AND t.tgconstraint <> 0;
    IF v_n <> 44 THEN RAISE EXCEPTION 'F06-04b-0357 POSTCHECK: constraint triggers = % (esperados 44)', v_n; END IF;

    -- FORCE intacto en las cuatro tablas del precheck (la subtransaccion lo restauro).
    SELECT pg_catalog.string_agg(c.relname, ',') INTO v_t FROM pg_catalog.pg_class c
     WHERE c.oid IN ('gapto.contratos'::pg_catalog.regclass, 'gapto.entidades'::pg_catalog.regclass,
                     'gapto.reglas_financieras'::pg_catalog.regclass,
                     'gapto.contrato_revision_renta_versiones'::pg_catalog.regclass)
       AND NOT (c.relrowsecurity AND c.relforcerowsecurity);
    IF v_t IS NOT NULL THEN RAISE EXCEPTION 'F06-04b-0357 POSTCHECK: sin RLS+FORCE tras el precheck: %', v_t; END IF;

    -- Tablas nuevas: propietario, RLS+FORCE.
    SELECT pg_catalog.count(*) INTO v_n FROM pg_catalog.pg_class c
     WHERE c.oid IN ('gapto.renta_revisiones'::pg_catalog.regclass, 'gapto.contrato_topes_renta'::pg_catalog.regclass)
       AND c.relrowsecurity AND c.relforcerowsecurity AND pg_catalog.pg_get_userbyid(c.relowner) = 'gapto_owner';
    IF v_n <> 2 THEN RAISE EXCEPTION 'F06-04b-0357 POSTCHECK: tablas nuevas sin propietario gapto_owner o sin RLS+FORCE'; END IF;

    -- Privilegios exactos de gapto_runtime.
    SELECT pg_catalog.string_agg(e.privilege_type, ',' ORDER BY e.privilege_type) INTO v_t
      FROM pg_catalog.pg_class c, pg_catalog.aclexplode(c.relacl) e
     WHERE c.oid = 'gapto.renta_revisiones'::pg_catalog.regclass AND e.grantee = 'gapto_runtime'::pg_catalog.regrole;
    IF v_t IS DISTINCT FROM 'INSERT,SELECT' THEN
        RAISE EXCEPTION 'F06-04b-0357 POSTCHECK: privilegios de runtime en renta_revisiones = %', v_t;
    END IF;
    SELECT pg_catalog.string_agg(e.privilege_type, ',' ORDER BY e.privilege_type) INTO v_t
      FROM pg_catalog.pg_class c, pg_catalog.aclexplode(c.relacl) e
     WHERE c.oid = 'gapto.contrato_topes_renta'::pg_catalog.regclass AND e.grantee = 'gapto_runtime'::pg_catalog.regrole;
    IF v_t IS DISTINCT FROM 'INSERT,SELECT' THEN
        RAISE EXCEPTION 'F06-04b-0357 POSTCHECK: privilegios de tabla de runtime en contrato_topes_renta = %', v_t;
    END IF;
    SELECT pg_catalog.string_agg(a.attname || ':' || e.privilege_type, ',' ORDER BY a.attname) INTO v_t
      FROM pg_catalog.pg_attribute a, pg_catalog.aclexplode(a.attacl) e
     WHERE a.attrelid = 'gapto.contrato_topes_renta'::pg_catalog.regclass AND a.attacl IS NOT NULL
       AND e.grantee = 'gapto_runtime'::pg_catalog.regrole;
    IF v_t IS DISTINCT FROM 'vigente_hasta:UPDATE' THEN
        RAISE EXCEPTION 'F06-04b-0357 POSTCHECK: privilegios de columna de runtime en contrato_topes_renta = %', v_t;
    END IF;

    -- Objetos sobre tablas existentes.
    IF pg_catalog.to_regclass('gapto.ux_contratos__regla_renta') IS NULL THEN
        RAISE EXCEPTION 'F06-04b-0357 POSTCHECK: falta ux_contratos__regla_renta';
    END IF;
    SELECT pg_catalog.count(*) INTO v_n FROM pg_catalog.pg_constraint k
     WHERE k.conrelid = 'gapto.contrato_revision_renta_versiones'::pg_catalog.regclass
       AND k.conname = 'ck_contrato_revision_renta_versiones__porcentaje_fijo_positivo' AND k.convalidated;
    IF v_n <> 1 THEN RAISE EXCEPTION 'F06-04b-0357 POSTCHECK: falta la CHECK validada del porcentaje fijo positivo'; END IF;

    RAISE NOTICE 'F06-04b-0357 POSTCHECK: OK';
END;
$postcheck_0357$;

COMMIT;
