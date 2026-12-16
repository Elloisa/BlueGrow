-- Esquema de BlueGrow (PostgreSQL 16 + extensión pgvector).
-- Se ejecuta una vez. Con Docker Compose se aplica solo al crear el volumen de la base.
-- Las mismas tablas están modeladas en app/models.py.
-- Principio de minimización: no se guardan IPs, ni datos de salud, ni datos sensibles.

CREATE EXTENSION IF NOT EXISTS vector;

-- =====================================================================
-- 1. NEGOCIO
-- =====================================================================

-- Matrículas autorizadas, cargadas desde RR. HH. Solo ellas pueden crear cuenta.
CREATE TABLE IF NOT EXISTS colaboradores_autorizados (
    matricula   VARCHAR(20)  PRIMARY KEY,
    email       VARCHAR(255) UNIQUE NOT NULL,
    nombre      VARCHAR(150) NOT NULL,
    nivel       VARCHAR(50)  NOT NULL,
    rol         VARCHAR(20)  NOT NULL DEFAULT 'colaborador' CHECK (rol IN ('colaborador', 'admin'))
);

CREATE TABLE IF NOT EXISTS usuarios (
    id             SERIAL PRIMARY KEY,
    matricula      VARCHAR(20)  UNIQUE NOT NULL REFERENCES colaboradores_autorizados(matricula),
    email          VARCHAR(255) UNIQUE NOT NULL,
    password_hash  VARCHAR(255) NOT NULL,          -- PBKDF2-SHA256 con sal
    creado_en      TIMESTAMP    NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS consentimientos (
    id           SERIAL PRIMARY KEY,
    usuario_id   INTEGER     NOT NULL REFERENCES usuarios(id),
    version_tc   VARCHAR(20) NOT NULL,
    aceptado_en  TIMESTAMP   NOT NULL DEFAULT NOW()
);

-- =====================================================================
-- 2. ANALÍTICA Y AUDITORÍA DEL AGENTE
-- =====================================================================

-- Sesión de uso: del login al logout (o al vencimiento del token).
CREATE TABLE IF NOT EXISTS sesiones (
    id              UUID        PRIMARY KEY,
    usuario_id      INTEGER     NOT NULL REFERENCES usuarios(id),
    inicio          TIMESTAMP   NOT NULL DEFAULT NOW(),
    ultimo_evento   TIMESTAMP   NOT NULL DEFAULT NOW(),
    fin             TIMESTAMP,
    motivo_fin      VARCHAR(20),
    agente_usuario  VARCHAR(300)                    -- navegador; no se guarda la IP
);
CREATE INDEX IF NOT EXISTS sesiones_usuario_inicio ON sesiones (usuario_id, inicio);

-- Log de auditoría de cada llamada a un agente: entrada, salida, costo y resultado.
-- Es la base para auditar, medir y mejorar el agente. Solo admite INSERT (ver trigger).
CREATE TABLE IF NOT EXISTS interacciones_agente (
    id                 BIGSERIAL    PRIMARY KEY,
    sesion_id          UUID         REFERENCES sesiones(id),
    usuario_id         INTEGER      NOT NULL REFERENCES usuarios(id),
    agente             VARCHAR(50)  NOT NULL,       -- agente_plan, agente_feedback, agente_seguimiento
    operacion          VARCHAR(40)  NOT NULL,       -- generar_plan, sugerir_feedback, seguimiento_diario, seguimiento_respuesta
    proveedor          VARCHAR(20)  NOT NULL CHECK (proveedor IN ('ica', 'demo')),
    modelo             VARCHAR(100),
    version_prompt     VARCHAR(30)  NOT NULL,
    mensajes_entrada   JSONB        NOT NULL,       -- prompt completo enviado al agente
    respuesta          TEXT,
    fragmentos_usados  JSONB        NOT NULL DEFAULT '[]',  -- ids de fragmentos RAG
    tokens_entrada     INTEGER      NOT NULL DEFAULT 0,
    tokens_salida      INTEGER      NOT NULL DEFAULT 0,
    tokens_estimados   BOOLEAN      NOT NULL DEFAULT FALSE, -- true si el proveedor no informó tokens
    costo_usd          NUMERIC(12,6) NOT NULL DEFAULT 0,
    latencia_ms        INTEGER      NOT NULL DEFAULT 0,
    estado             VARCHAR(25)  NOT NULL CHECK (estado IN ('ok', 'error', 'respuesta_invalida')),
    detalle_error      TEXT,
    creado_en          TIMESTAMP    NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS interacciones_fecha ON interacciones_agente (creado_en);
CREATE INDEX IF NOT EXISTS interacciones_sesion ON interacciones_agente (sesion_id);
CREATE INDEX IF NOT EXISTS interacciones_usuario ON interacciones_agente (usuario_id, creado_en);

-- Valoración del colaborador sobre una respuesta (útil / no útil). Una por persona y respuesta.
CREATE TABLE IF NOT EXISTS valoraciones_interaccion (
    id              SERIAL       PRIMARY KEY,
    interaccion_id  BIGINT       NOT NULL REFERENCES interacciones_agente(id),
    usuario_id      INTEGER      NOT NULL REFERENCES usuarios(id),
    util            BOOLEAN      NOT NULL,
    comentario      VARCHAR(1000),
    creado_en       TIMESTAMP    NOT NULL DEFAULT NOW(),
    UNIQUE (interaccion_id, usuario_id)
);

-- Eventos de uso de la herramienta. Solo admite INSERT (ver trigger).
CREATE TABLE IF NOT EXISTS eventos_uso (
    id          BIGSERIAL    PRIMARY KEY,
    sesion_id   UUID         REFERENCES sesiones(id),
    usuario_id  INTEGER      REFERENCES usuarios(id),
    evento      VARCHAR(50)  NOT NULL,
    detalle     JSONB,
    creado_en   TIMESTAMP    NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS eventos_fecha ON eventos_uso (creado_en, evento);

-- Inmutabilidad de los registros de auditoría: se rechaza cualquier UPDATE o DELETE.
-- Una eliminación por derecho de cancelación (Ley 29733) la hace el DBA con aprobación
-- documentada, desactivando el trigger de forma temporal y dejando constancia.
CREATE OR REPLACE FUNCTION bloquear_modificacion() RETURNS trigger AS $$
BEGIN
    RAISE EXCEPTION 'La tabla % es de solo inserción (auditoría)', TG_TABLE_NAME;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS interacciones_solo_insercion ON interacciones_agente;
CREATE TRIGGER interacciones_solo_insercion
    BEFORE UPDATE OR DELETE ON interacciones_agente
    FOR EACH ROW EXECUTE FUNCTION bloquear_modificacion();

DROP TRIGGER IF EXISTS eventos_solo_insercion ON eventos_uso;
CREATE TRIGGER eventos_solo_insercion
    BEFORE UPDATE OR DELETE ON eventos_uso
    FOR EACH ROW EXECUTE FUNCTION bloquear_modificacion();

-- =====================================================================
-- 3. PLANES, FEEDBACK Y SEGUIMIENTO
-- =====================================================================

CREATE TABLE IF NOT EXISTS planes (
    id              SERIAL PRIMARY KEY,
    usuario_id      INTEGER     NOT NULL REFERENCES usuarios(id),
    ruta            VARCHAR(20) NOT NULL CHECK (ruta IN ('lateral', 'ascendente')),
    contenido       JSONB       NOT NULL,           -- PDI, FODA, acciones y fuentes
    activo          BOOLEAN     NOT NULL DEFAULT TRUE,
    interaccion_id  BIGINT      REFERENCES interacciones_agente(id),
    creado_en       TIMESTAMP   NOT NULL DEFAULT NOW()
);
CREATE UNIQUE INDEX IF NOT EXISTS plan_activo_por_usuario
    ON planes (usuario_id) WHERE activo;

CREATE TABLE IF NOT EXISTS feedbacks (
    id          SERIAL PRIMARY KEY,
    usuario_id  INTEGER     NOT NULL REFERENCES usuarios(id),
    fecha       TIMESTAMP   NOT NULL DEFAULT NOW(),
    texto       VARCHAR(4000),
    puntajes    JSONB       NOT NULL            -- {"competencia": puntaje 1-5}
);

-- Histórico de estimados. NO son calificaciones oficiales.
CREATE TABLE IF NOT EXISTS calificaciones_estimadas (
    id          SERIAL PRIMARY KEY,
    usuario_id  INTEGER     NOT NULL REFERENCES usuarios(id),
    porcentaje  DOUBLE PRECISION NOT NULL CHECK (porcentaje BETWEEN 0 AND 100),
    rango       CHAR(1)     NOT NULL CHECK (rango IN ('A', 'B', 'C')),
    creado_en   TIMESTAMP   NOT NULL DEFAULT NOW()
);

-- Conversación con el bot de seguimiento dentro de la web.
CREATE TABLE IF NOT EXISTS mensajes_seguimiento (
    id              SERIAL PRIMARY KEY,
    usuario_id      INTEGER     NOT NULL REFERENCES usuarios(id),
    rol             VARCHAR(15) NOT NULL CHECK (rol IN ('bot', 'colaborador')),
    tipo            VARCHAR(15) NOT NULL CHECK (tipo IN ('diario', 'pregunta', 'respuesta')),
    contenido       TEXT        NOT NULL,
    fecha_dia       DATE        NOT NULL,       -- día local (ZONA_HORARIA)
    interaccion_id  BIGINT      REFERENCES interacciones_agente(id),
    creado_en       TIMESTAMP   NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS mensajes_por_usuario ON mensajes_seguimiento (usuario_id, id);
CREATE UNIQUE INDEX IF NOT EXISTS un_diario_por_dia
    ON mensajes_seguimiento (usuario_id, fecha_dia) WHERE tipo = 'diario';

-- =====================================================================
-- 4. BASE DE CONOCIMIENTO (RAG)
-- =====================================================================

-- Archivo leído desde SharePoint (o carpeta local en desarrollo).
CREATE TABLE IF NOT EXISTS documentos_conocimiento (
    id               SERIAL        PRIMARY KEY,
    fuente           VARCHAR(20)   NOT NULL CHECK (fuente IN ('sharepoint', 'local')),
    id_externo       VARCHAR(500)  NOT NULL,     -- id del ítem en SharePoint o ruta del archivo
    nombre           VARCHAR(300)  NOT NULL,
    ruta             VARCHAR(1000) NOT NULL,
    url              VARCHAR(2000),               -- enlace para citar la fuente
    tipo             VARCHAR(10)   NOT NULL,      -- pdf, docx, pptx, xlsx
    version_origen   VARCHAR(200)  NOT NULL,      -- eTag de SharePoint o hash SHA-256
    modificado_en    TIMESTAMP,
    num_fragmentos   INTEGER       NOT NULL DEFAULT 0,
    activo           BOOLEAN       NOT NULL DEFAULT TRUE,
    error            TEXT,
    sincronizado_en  TIMESTAMP     NOT NULL DEFAULT NOW(),
    UNIQUE (fuente, id_externo)
);

-- Fragmento de texto con su embedding (pgvector) y su índice de texto completo.
-- vector(384) corresponde a paraphrase-multilingual-MiniLM-L12-v2. Si cambia el modelo,
-- cambiar la dimensión y volver a sincronizar la base de conocimiento.
CREATE TABLE IF NOT EXISTS fragmentos_rag (
    id                SERIAL       PRIMARY KEY,
    documento_id      INTEGER      NOT NULL REFERENCES documentos_conocimiento(id) ON DELETE CASCADE,
    posicion          INTEGER      NOT NULL,
    ubicacion         VARCHAR(200),               -- "Diapositiva 3", "Página 2", "Hoja Niveles"
    texto             TEXT         NOT NULL,
    embedding         vector(384),                -- NULL si EMBEDDINGS_PROVEEDOR=ninguno
    modelo_embedding  VARCHAR(200),
    busqueda          TSVECTOR GENERATED ALWAYS AS (to_tsvector('spanish', texto)) STORED
);
CREATE INDEX IF NOT EXISTS fragmentos_embedding_idx
    ON fragmentos_rag USING hnsw (embedding vector_cosine_ops);
CREATE INDEX IF NOT EXISTS fragmentos_busqueda_idx
    ON fragmentos_rag USING gin (busqueda);

CREATE TABLE IF NOT EXISTS sincronizaciones_conocimiento (
    id                     SERIAL        PRIMARY KEY,
    fuente                 VARCHAR(20)   NOT NULL,
    origen                 VARCHAR(1000) NOT NULL,
    iniciado_por           INTEGER       REFERENCES usuarios(id),
    inicio                 TIMESTAMP     NOT NULL DEFAULT NOW(),
    fin                    TIMESTAMP,
    estado                 VARCHAR(20)   NOT NULL DEFAULT 'en_curso'
                           CHECK (estado IN ('en_curso', 'ok', 'con_errores', 'fallida')),
    archivos_nuevos        INTEGER       NOT NULL DEFAULT 0,
    archivos_actualizados  INTEGER       NOT NULL DEFAULT 0,
    archivos_sin_cambios   INTEGER       NOT NULL DEFAULT 0,
    archivos_eliminados    INTEGER       NOT NULL DEFAULT 0,
    archivos_con_error     INTEGER       NOT NULL DEFAULT 0,
    fragmentos_generados   INTEGER       NOT NULL DEFAULT 0,
    detalle                TEXT
);
