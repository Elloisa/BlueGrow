-- BlueGrow v3: formularios del plan (PDI y FODA), metas diarias, evaluación del agente
-- y calificación del jefe en el feedback.
-- Se aplica después de 001-005. Con Docker Compose corre solo al crear el volumen de la base;
-- en una base existente ejecútalo a mano:  psql -U bluegrow -d bluegrow -f 006_plan_seguimiento_logros.sql

-- Lo que el colaborador llena en «Plan de carrera»: PDI (basado en «Mi PDI 2025.xlsx») y
-- respuestas a las preguntas del FODA. El agente genera el plan a partir de esto.
CREATE TABLE IF NOT EXISTS formularios_plan (
    usuario_id      INTEGER     PRIMARY KEY REFERENCES usuarios(id),
    pdi             JSONB       NOT NULL DEFAULT '{}',
    foda            JSONB       NOT NULL DEFAULT '{}',
    actualizado_en  TIMESTAMP   NOT NULL DEFAULT NOW()
);

-- Metas del día tomadas del cronograma del plan. El colaborador indica al final del día si
-- las logró, si no, o si necesita más tiempo (en ese caso pasan al día siguiente).
CREATE TABLE IF NOT EXISTS compromisos_diarios (
    id              SERIAL       PRIMARY KEY,
    usuario_id      INTEGER      NOT NULL REFERENCES usuarios(id),
    plan_id         INTEGER      REFERENCES planes(id),
    fecha_dia       DATE         NOT NULL,      -- día local (ZONA_HORARIA)
    descripcion     VARCHAR(500) NOT NULL,      -- texto de la acción del plan
    estado          VARCHAR(15)  NOT NULL DEFAULT 'pendiente'
                    CHECK (estado IN ('pendiente', 'logrado', 'no_logrado', 'mas_tiempo')),
    comentario      VARCHAR(1000),
    actualizado_en  TIMESTAMP    NOT NULL DEFAULT NOW(),
    UNIQUE (usuario_id, fecha_dia, descripcion)
);
CREATE INDEX IF NOT EXISTS ix_compromisos_usuario_fecha ON compromisos_diarios (usuario_id, fecha_dia);

-- Evaluación referencial que el agente hace de los logros (a pedido del colaborador) y su
-- comparación con la última calificación del jefe. No es una calificación oficial.
CREATE TABLE IF NOT EXISTS evaluaciones_agente (
    id              SERIAL       PRIMARY KEY,
    usuario_id      INTEGER      NOT NULL REFERENCES usuarios(id),
    puntajes        JSONB        NOT NULL,      -- {"competencia": 1-5}
    comparacion     JSONB        NOT NULL,      -- filas jefe vs agente
    veredicto       VARCHAR(20)  NOT NULL CHECK (veredicto IN ('avanzaste', 'no_avanzaste', 'sin_referencia')),
    resumen         TEXT,
    interaccion_id  BIGINT       REFERENCES interacciones_agente(id),
    creado_en       TIMESTAMP    NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS ix_evaluaciones_usuario ON evaluaciones_agente (usuario_id, creado_en);

-- Calificación general que el jefe dio en la evaluación (A, B, C, D o E), además de los
-- puntajes por competencia que ya se guardaban.
ALTER TABLE feedbacks ADD COLUMN IF NOT EXISTS calificacion VARCHAR(1)
    CHECK (calificacion IN ('A', 'B', 'C', 'D', 'E'));
