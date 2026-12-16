"""Reporte de seguimiento del agente: KPIs del agente, de uso de la herramienta y de costos.

Todos los cálculos salen de las tablas de auditoría (interacciones_agente, eventos_uso,
sesiones, valoraciones_interaccion) y de las vistas de sql/002_vistas_analitica.sql.
El periodo es [desde, hasta] en días completos.
"""

from datetime import date, timedelta

from sqlalchemy import text
from sqlalchemy.orm import Session

from ..config import get_settings


def _pct(parte, total) -> float | None:
    return round(100.0 * float(parte) / float(total), 1) if total else None


def _num(valor, decimales: int = 2):
    return None if valor is None else round(float(valor), decimales)


def _filas(db: Session, sql: str, params: dict) -> list[dict]:
    return [dict(f._mapping) for f in db.execute(text(sql), params)]


def _fila(db: Session, sql: str, params: dict) -> dict:
    return dict(db.execute(text(sql), params).one()._mapping)


def generar(db: Session, desde: date, hasta: date) -> dict:
    p = {"desde": desde, "hasta": hasta + timedelta(days=1)}  # hasta inclusive
    return {
        "periodo": {"desde": desde.isoformat(), "hasta": hasta.isoformat()},
        "agente": _kpis_agente(db, p),
        "uso": _kpis_uso(db, p),
        "costos": _kpis_costos(db, p),
        "base_conocimiento": _estado_conocimiento(db),
    }


def _kpis_agente(db: Session, p: dict) -> dict:
    g = _fila(
        db,
        """
        SELECT COUNT(*) AS total,
               COUNT(*) FILTER (WHERE estado = 'ok') AS ok,
               COUNT(*) FILTER (WHERE estado = 'error') AS errores,
               COUNT(*) FILTER (WHERE estado = 'respuesta_invalida') AS invalidas,
               AVG(latencia_ms) AS latencia_media,
               PERCENTILE_CONT(0.95) WITHIN GROUP (ORDER BY latencia_ms) AS latencia_p95,
               COALESCE(SUM(tokens_entrada + tokens_salida), 0) AS tokens,
               COUNT(*) FILTER (WHERE proveedor = 'demo') AS demo,
               COUNT(*) FILTER (WHERE agente = 'agente_plan') AS planes,
               COUNT(*) FILTER (WHERE agente = 'agente_plan'
                                AND JSONB_ARRAY_LENGTH(fragmentos_usados) > 0) AS planes_con_rag
        FROM interacciones_agente
        WHERE creado_en >= :desde AND creado_en < :hasta
        """,
        p,
    )
    v = _fila(
        db,
        """
        SELECT COUNT(*) AS valoradas, COUNT(*) FILTER (WHERE v.util) AS utiles
        FROM valoraciones_interaccion v
        JOIN interacciones_agente i ON i.id = v.interaccion_id
        WHERE i.creado_en >= :desde AND i.creado_en < :hasta
        """,
        p,
    )
    por_agente = _filas(
        db,
        """
        SELECT i.agente,
               COUNT(*) AS interacciones,
               COUNT(*) FILTER (WHERE i.estado = 'ok') AS ok,
               AVG(i.latencia_ms) AS latencia_media_ms,
               PERCENTILE_CONT(0.95) WITHIN GROUP (ORDER BY i.latencia_ms) AS latencia_p95_ms,
               AVG(i.tokens_entrada + i.tokens_salida) AS tokens_medios,
               SUM(i.costo_usd) AS costo_usd,
               COUNT(v.id) AS valoradas,
               COUNT(v.id) FILTER (WHERE v.util) AS utiles
        FROM interacciones_agente i
        LEFT JOIN valoraciones_interaccion v ON v.interaccion_id = i.id
        WHERE i.creado_en >= :desde AND i.creado_en < :hasta
        GROUP BY i.agente
        ORDER BY interacciones DESC
        """,
        p,
    )
    errores_recientes = _filas(
        db,
        """
        SELECT id, creado_en, agente, operacion, estado, LEFT(detalle_error, 300) AS detalle
        FROM interacciones_agente
        WHERE creado_en >= :desde AND creado_en < :hasta AND estado <> 'ok'
        ORDER BY id DESC LIMIT 10
        """,
        p,
    )
    total = g["total"]
    return {
        "interacciones": total,
        "tasa_exito_pct": _pct(g["ok"], total),
        "tasa_error_pct": _pct(g["errores"], total),
        "respuestas_invalidas": g["invalidas"],
        "latencia_media_ms": _num(g["latencia_media"], 0),
        "latencia_p95_ms": _num(g["latencia_p95"], 0),
        "tokens_totales": int(g["tokens"]),
        "valoraciones": v["valoradas"],
        "tasa_valoracion_pct": _pct(v["valoradas"], total),
        "valoracion_positiva_pct": _pct(v["utiles"], v["valoradas"]),
        "planes_con_contexto_rag_pct": _pct(g["planes_con_rag"], g["planes"]),
        "respuestas_modo_demo_pct": _pct(g["demo"], total),
        "por_agente": [
            {
                "agente": a["agente"],
                "interacciones": a["interacciones"],
                "tasa_exito_pct": _pct(a["ok"], a["interacciones"]),
                "latencia_media_ms": _num(a["latencia_media_ms"], 0),
                "latencia_p95_ms": _num(a["latencia_p95_ms"], 0),
                "tokens_medios": _num(a["tokens_medios"], 0),
                "costo_usd": _num(a["costo_usd"], 6),
                "valoracion_positiva_pct": _pct(a["utiles"], a["valoradas"]),
            }
            for a in por_agente
        ],
        "errores_recientes": errores_recientes,
    }


def _kpis_uso(db: Session, p: dict) -> dict:
    g = _fila(
        db,
        """
        SELECT
          (SELECT COUNT(*) FROM colaboradores_autorizados WHERE rol = 'colaborador') AS autorizados,
          (SELECT COUNT(*) FROM usuarios u JOIN colaboradores_autorizados c ON c.matricula = u.matricula
             WHERE c.rol = 'colaborador') AS registrados,
          (SELECT COUNT(DISTINCT p.usuario_id) FROM planes p WHERE p.activo) AS con_plan,
          (SELECT COUNT(DISTINCT usuario_id) FROM sesiones
             WHERE inicio >= :desde AND inicio < :hasta) AS activos,
          (SELECT COUNT(*) FROM sesiones WHERE inicio >= :desde AND inicio < :hasta) AS sesiones,
          (SELECT AVG(EXTRACT(EPOCH FROM COALESCE(fin, ultimo_evento) - inicio)) / 60.0 FROM sesiones
             WHERE inicio >= :desde AND inicio < :hasta) AS duracion_media_min
        """,
        p,
    )
    eventos = _filas(
        db,
        """
        SELECT evento, COUNT(*) AS total, COUNT(DISTINCT usuario_id) AS usuarios
        FROM eventos_uso
        WHERE creado_en >= :desde AND creado_en < :hasta
        GROUP BY evento ORDER BY total DESC
        """,
        p,
    )
    por_evento = {e["evento"]: e["total"] for e in eventos}
    diaria = _filas(
        db,
        """
        SELECT dia, usuarios_activos, sesiones, planes_generados, feedbacks, mensajes_al_bot
        FROM v_uso_diario
        WHERE dia >= :desde AND dia < :hasta
        ORDER BY dia
        """,
        p,
    )
    return {
        "colaboradores_autorizados": g["autorizados"],
        "usuarios_registrados": g["registrados"],
        "adopcion_pct": _pct(g["registrados"], g["autorizados"]),
        "usuarios_con_plan_activo": g["con_plan"],
        "usuarios_activos": g["activos"],
        "sesiones": g["sesiones"],
        "sesiones_por_usuario_activo": _num(g["sesiones"] / g["activos"], 1) if g["activos"] else None,
        "duracion_media_sesion_min": _num(g["duracion_media_min"], 1),
        "planes_generados": por_evento.get("generar_plan", 0),
        "feedbacks_registrados": por_evento.get("registrar_feedback", 0),
        "aperturas_seguimiento": por_evento.get("abrir_seguimiento", 0),
        "mensajes_al_bot": por_evento.get("enviar_mensaje", 0),
        "eventos": eventos,
        "actividad_diaria": [{**d, "dia": d["dia"].isoformat()} for d in diaria],
    }


def _kpis_costos(db: Session, p: dict) -> dict:
    s = get_settings()
    g = _fila(
        db,
        """
        SELECT COALESCE(SUM(costo_usd), 0) AS total,
               COUNT(*) AS interacciones,
               COUNT(*) FILTER (WHERE tokens_estimados) AS estimadas
        FROM interacciones_agente
        WHERE creado_en >= :desde AND creado_en < :hasta
        """,
        p,
    )
    por_usuario = _filas(
        db,
        """
        SELECT matricula, nombre, nivel,
               COUNT(*) AS sesiones,
               SUM(interacciones) AS interacciones,
               SUM(tokens_entrada + tokens_salida) AS tokens,
               SUM(costo_usd) AS costo_total_usd,
               SUM(costo_usd) / NULLIF(COUNT(*), 0) AS costo_por_sesion_usd
        FROM v_costo_por_sesion
        WHERE inicio >= :desde AND inicio < :hasta
        GROUP BY matricula, nombre, nivel
        ORDER BY costo_total_usd DESC
        """,
        p,
    )
    sesiones = sesiones_periodo(db, p, limite=50)
    n_sesiones = sum(u["sesiones"] for u in por_usuario)
    total = float(g["total"])
    return {
        "costo_total_usd": _num(total, 6),
        "costo_medio_por_sesion_usd": _num(total / n_sesiones, 6) if n_sesiones else None,
        "costo_medio_por_usuario_usd": _num(total / len(por_usuario), 6) if por_usuario else None,
        "costo_medio_por_interaccion_usd": _num(total / g["interacciones"], 6) if g["interacciones"] else None,
        "tokens_estimados_pct": _pct(g["estimadas"], g["interacciones"]),
        "tarifa_usd_1m_tokens": {"entrada": s.costo_entrada_usd_1m, "salida": s.costo_salida_usd_1m},
        "por_usuario": [
            {
                **u,
                "interacciones": int(u["interacciones"] or 0),
                "tokens": int(u["tokens"] or 0),
                "costo_total_usd": _num(u["costo_total_usd"], 6),
                "costo_por_sesion_usd": _num(u["costo_por_sesion_usd"], 6),
            }
            for u in por_usuario
        ],
        "sesiones": sesiones,
    }


def sesiones_periodo(db: Session, p: dict, limite: int | None = None) -> list[dict]:
    """Costo por sesión de cada usuario en el periodo (más recientes primero)."""
    filas = _filas(
        db,
        """
        SELECT sesion_id, matricula, nombre, nivel, inicio, fin, duracion_min,
               interacciones, tokens_entrada, tokens_salida, costo_usd
        FROM v_costo_por_sesion
        WHERE inicio >= :desde AND inicio < :hasta
        ORDER BY inicio DESC
        """ + (" LIMIT :limite" if limite else ""),
        {**p, "limite": limite},
    )
    return [
        {
            **f,
            "sesion_id": str(f["sesion_id"]),
            "inicio": f["inicio"].isoformat(timespec="seconds"),
            "fin": f["fin"].isoformat(timespec="seconds") if f["fin"] else None,
            "duracion_min": _num(f["duracion_min"], 1),
            "costo_usd": _num(f["costo_usd"], 6),
        }
        for f in filas
    ]


def _estado_conocimiento(db: Session) -> dict:
    g = _fila(
        db,
        """
        SELECT (SELECT COUNT(*) FROM documentos_conocimiento WHERE activo) AS documentos,
               (SELECT COUNT(*) FROM documentos_conocimiento WHERE error IS NOT NULL) AS con_error,
               (SELECT COUNT(*) FROM fragmentos_rag) AS fragmentos,
               (SELECT MAX(fin) FROM sincronizaciones_conocimiento WHERE estado IN ('ok', 'con_errores'))
                   AS ultima_sincronizacion
        """,
        {},
    )
    return {
        "documentos_activos": g["documentos"],
        "documentos_con_error": g["con_error"],
        "fragmentos": g["fragmentos"],
        "ultima_sincronizacion": (
            g["ultima_sincronizacion"].isoformat(timespec="seconds") if g["ultima_sincronizacion"] else None
        ),
    }
