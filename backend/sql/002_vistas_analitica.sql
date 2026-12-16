-- Vistas de analítica: alimentan el reporte de la aplicación y se pueden conectar a
-- Power BI, Looker Studio o Excel para explotar la data sin tocar las tablas.

-- Costo y actividad por sesión (una fila por sesión).
CREATE OR REPLACE VIEW v_costo_por_sesion AS
SELECT
    s.id                                                   AS sesion_id,
    s.usuario_id,
    u.matricula,
    c.nombre,
    c.nivel,
    s.inicio,
    COALESCE(s.fin, s.ultimo_evento)                       AS fin,
    ROUND(EXTRACT(EPOCH FROM COALESCE(s.fin, s.ultimo_evento) - s.inicio) / 60.0, 1) AS duracion_min,
    COUNT(i.id)                                            AS interacciones,
    COALESCE(SUM(i.tokens_entrada), 0)                     AS tokens_entrada,
    COALESCE(SUM(i.tokens_salida), 0)                      AS tokens_salida,
    COALESCE(SUM(i.costo_usd), 0)::NUMERIC(12,6)           AS costo_usd
FROM sesiones s
JOIN usuarios u                   ON u.id = s.usuario_id
JOIN colaboradores_autorizados c  ON c.matricula = u.matricula
LEFT JOIN interacciones_agente i  ON i.sesion_id = s.id
GROUP BY s.id, u.matricula, c.nombre, c.nivel;

-- Costo acumulado por colaborador.
CREATE OR REPLACE VIEW v_costo_por_usuario AS
SELECT
    usuario_id,
    matricula,
    nombre,
    nivel,
    COUNT(*)                                       AS sesiones,
    SUM(interacciones)                             AS interacciones,
    SUM(tokens_entrada + tokens_salida)            AS tokens,
    SUM(costo_usd)::NUMERIC(12,6)                  AS costo_total_usd,
    (SUM(costo_usd) / NULLIF(COUNT(*), 0))::NUMERIC(12,6) AS costo_por_sesion_usd,
    MAX(inicio)                                    AS ultima_sesion
FROM v_costo_por_sesion
GROUP BY usuario_id, matricula, nombre, nivel;

-- KPIs diarios del agente (una fila por día y agente).
CREATE OR REPLACE VIEW v_kpi_agente_diario AS
SELECT
    i.creado_en::DATE                                            AS dia,
    i.agente,
    COUNT(*)                                                     AS interacciones,
    COUNT(*) FILTER (WHERE i.estado = 'ok')                      AS exitosas,
    COUNT(*) FILTER (WHERE i.estado = 'error')                   AS errores,
    COUNT(*) FILTER (WHERE i.estado = 'respuesta_invalida')      AS respuestas_invalidas,
    ROUND(AVG(i.latencia_ms))                                    AS latencia_media_ms,
    PERCENTILE_CONT(0.95) WITHIN GROUP (ORDER BY i.latencia_ms)  AS latencia_p95_ms,
    SUM(i.tokens_entrada + i.tokens_salida)                      AS tokens,
    SUM(i.costo_usd)::NUMERIC(12,6)                              AS costo_usd,
    COUNT(v.id) FILTER (WHERE v.util)                            AS valoraciones_utiles,
    COUNT(v.id) FILTER (WHERE NOT v.util)                        AS valoraciones_no_utiles
FROM interacciones_agente i
LEFT JOIN valoraciones_interaccion v ON v.interaccion_id = i.id
GROUP BY i.creado_en::DATE, i.agente;

-- Uso diario de la herramienta.
CREATE OR REPLACE VIEW v_uso_diario AS
SELECT
    e.creado_en::DATE                                             AS dia,
    COUNT(DISTINCT e.usuario_id)                                  AS usuarios_activos,
    COUNT(DISTINCT e.sesion_id)                                   AS sesiones,
    COUNT(*) FILTER (WHERE e.evento = 'login')                    AS logins,
    COUNT(*) FILTER (WHERE e.evento = 'generar_plan')             AS planes_generados,
    COUNT(*) FILTER (WHERE e.evento = 'registrar_feedback')       AS feedbacks,
    COUNT(*) FILTER (WHERE e.evento = 'abrir_seguimiento')        AS aperturas_seguimiento,
    COUNT(*) FILTER (WHERE e.evento = 'enviar_mensaje')           AS mensajes_al_bot
FROM eventos_uso e
GROUP BY e.creado_en::DATE;

-- Dataset para mejorar el agente: cada interacción con su contexto, resultado y valoración.
-- Sirve para evaluar versiones de prompts, detectar respuestas mal valoradas y armar
-- conjuntos de evaluación. No incluye nombre ni correo del colaborador.
CREATE OR REPLACE VIEW v_dataset_mejora_agente AS
SELECT
    i.id                          AS interaccion_id,
    i.creado_en,
    i.agente,
    i.operacion,
    i.proveedor,
    i.modelo,
    i.version_prompt,
    c.nivel                       AS nivel_colaborador,
    i.mensajes_entrada,
    i.respuesta,
    JSONB_ARRAY_LENGTH(i.fragmentos_usados) AS num_fragmentos,
    i.fragmentos_usados,
    i.estado,
    i.latencia_ms,
    i.tokens_entrada,
    i.tokens_salida,
    i.costo_usd,
    v.util,
    v.comentario                  AS comentario_valoracion
FROM interacciones_agente i
JOIN usuarios u                   ON u.id = i.usuario_id
JOIN colaboradores_autorizados c  ON c.matricula = u.matricula
LEFT JOIN valoraciones_interaccion v ON v.interaccion_id = i.id;
