-- BlueGrow · commit semanal: registro semanal de logros (evidencias) y semanas en pausa.
-- Se aplica después de 001-003. Con Docker Compose corre solo al crear el volumen de la base.

CREATE TABLE IF NOT EXISTS evidencias (
    id              SERIAL       PRIMARY KEY,
    usuario_id      INTEGER      NOT NULL REFERENCES usuarios(id),
    competencia     VARCHAR(40)  NOT NULL,   -- comunicacion, liderazgo, trabajo_en_equipo…
    resumen         VARCHAR(500) NOT NULL,   -- frase redactada por ICA, sin datos del cliente
    tipo            VARCHAR(20)  NOT NULL DEFAULT 'logro',  -- logro o certificacion
    fecha_dia       DATE         NOT NULL,
    interaccion_id  BIGINT       REFERENCES interacciones_agente(id),
    creado_en       TIMESTAMP    NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS ix_evidencias_usuario_fecha ON evidencias (usuario_id, fecha_dia);

-- Semanas de vacaciones: protegen la racha. Se guarda el lunes de cada semana.
CREATE TABLE IF NOT EXISTS pausas (
    usuario_id  INTEGER  NOT NULL REFERENCES usuarios(id),
    semana      DATE     NOT NULL,
    PRIMARY KEY (usuario_id, semana)
);
