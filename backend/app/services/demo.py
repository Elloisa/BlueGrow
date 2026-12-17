"""Respuestas simuladas de los agentes para desarrollo local (MODO_DEMO=true).

Permiten recorrer toda la aplicación sin credenciales de ICA. No usan IA: arman textos
fijos a partir de los datos que recibe cada agente. Nunca deben usarse en producción.
"""

import json
from datetime import date

_ETIQUETA = "[Modo demo] "


def responder(agente: str, mensajes: list[dict]) -> str:
    """Imita la respuesta del agente indicado a partir del último mensaje del usuario."""
    datos = _ultimo_json(mensajes)
    if agente == "agente_plan":
        return json.dumps(_plan(datos), ensure_ascii=False)
    if agente == "agente_feedback":
        return _sugerencia_feedback(datos)
    if agente == "agente_commit":
        return json.dumps(_commit(datos), ensure_ascii=False)
    if agente == "agente_release":
        return json.dumps(_release(datos), ensure_ascii=False)
    if agente == "agente_seguimiento":
        if datos.get("tipo") == "diario":
            return _mensaje_diario(datos)
        return _respuesta_pregunta(datos)
    return _ETIQUETA + "Agente no reconocido."


def _ultimo_json(mensajes: list[dict]) -> dict:
    for mensaje in reversed(mensajes):
        if mensaje["role"] == "user":
            try:
                return json.loads(mensaje["content"])
            except (json.JSONDecodeError, TypeError):
                return {}
    return {}


_PALABRAS = {
    "liderazgo": ("lider", "guié", "guie", "mentor", "coordin", "capacit"),
    "comunicacion": ("present", "expuse", "comité", "comite", "document", "explic"),
    "orientacion_cliente": ("cliente", "usuario", "requerimiento", "atend"),
    "trabajo_en_equipo": ("equipo", "compañer", "apoy", "ayud"),
    "excelencia_tecnica": ("pipeline", "migr", "código", "codigo", "optimic", "automatic", "modelo"),
}


def _commit(datos: dict) -> dict:
    """Clasificación por palabras clave: solo para recorrer la app sin ICA."""
    texto = str(datos.get("semana") or "")
    frases = [f.strip() for f in texto.replace(";", ".").split(".") if f.strip()]
    evidencias = []
    for frase in frases:
        minus = frase.lower()
        for codigo, claves in _PALABRAS.items():
            if any(c in minus for c in claves):
                evidencias.append({"competencia": codigo, "resumen": frase[:200]})
                break
        if len(evidencias) == 3:
            break
    respuesta = f"{_ETIQUETA}Commit registrado con {len(evidencias)} evidencia(s)."
    return {"evidencias": evidencias, "respuesta": respuesta}


def _release(datos: dict) -> dict:
    """Arma el borrador juntando las evidencias tal cual: solo para recorrer la app sin ICA."""
    por_competencia = datos.get("evidencias_por_competencia") or {}
    auto = [
        {"competencia": codigo, "texto": " ".join(frases[:4])}
        for codigo, frases in por_competencia.items() if frases
    ]
    pendientes = datos.get("competencias_pendientes") or []
    brecha = pendientes[0] if pendientes else "seguir sumando evidencias"
    return {
        "autoevaluacion": auto,
        "oportunidad": f"{_ETIQUETA}Reforzar: {brecha}.",
        "frase_tarjeta": f"{_ETIQUETA}{datos.get('commits', 0)} semanas con registro este semestre.",
        "brief": {"brecha": str(brecha), "pedido": "Acordar con mi líder una oportunidad para practicarla."},
    }


def _plan(datos: dict) -> dict:
    nivel = datos.get("nivel_actual", "actual")
    ruta = datos.get("ruta_solicitada") or "ascendente"
    destino = "un rol de mayor responsabilidad" if ruta == "ascendente" else "otra especialidad"
    return {
        "ruta": ruta,
        "resumen": f"{_ETIQUETA}Plan de ejemplo para pasar del nivel {nivel} a {destino}.",
        "pdi": [
            "Liderar una iniciativa técnica en tu proyecto durante el trimestre",
            "Completar un curso de comunicación efectiva",
            "Acordar con tu líder una revisión mensual de avance",
        ],
        "foda": {
            "fortalezas": ["Conocimiento técnico", "Compromiso con el equipo"],
            "oportunidades": ["Nuevos proyectos con clientes", "Programa de mentoría interno"],
            "debilidades": ["Poca exposición frente al cliente"],
            "amenazas": ["Carga de trabajo que reduce el tiempo de formación"],
        },
        "competencias_requeridas": [
            "comunicacion",
            "trabajo_en_equipo",
            "orientacion_cliente",
            "liderazgo",
        ],
        "acciones": [
            "Reservar 30 minutos para avanzar el curso de comunicación",
            "Pedir feedback a un compañero sobre tu última entrega",
            "Preparar una presentación corta de tu trabajo para el equipo",
            "Revisar el diccionario de competencias de tu nivel objetivo",
            "Anotar un logro de la semana para tu revisión mensual",
            "Proponer una mejora en el proceso de tu proyecto",
        ],
    }


def _sugerencia_feedback(datos: dict) -> str:
    puntajes = datos.get("puntajes") or {}
    if not puntajes:
        return _ETIQUETA + "Registra tus puntajes para recibir una sugerencia."
    mas_baja = min(puntajes, key=puntajes.get)
    return (
        f"{_ETIQUETA}Tu competencia con menor puntaje es «{mas_baja.replace('_', ' ')}». "
        "Te sugiero añadir a tu plan una acción semanal enfocada en ella."
    )


def _acciones(datos: dict) -> list[str]:
    plan = datos.get("plan") or {}
    return plan.get("acciones") or ["Revisar tu plan de carrera y elegir una acción para hoy"]


def _mensaje_diario(datos: dict) -> str:
    acciones = _acciones(datos)
    # Rota las acciones según el día para que cada día cambie el mensaje
    inicio = date.today().toordinal() % len(acciones)
    hoy = [acciones[(inicio + i) % len(acciones)] for i in range(min(2, len(acciones)))]
    lineas = "\n".join(f"• {accion}" for accion in hoy)
    estimado = datos.get("ultimo_estimado")
    texto_estimado = (
        f"\nTu último estimado (no oficial) es {estimado['porcentaje']}% (rango {estimado['rango']})."
        if estimado
        else "\nAún no registras feedback; hazlo en la pestaña Feedback para ver tu estimado."
    )
    return f"{_ETIQUETA}¡Buenos días! Estas son tus acciones de hoy:\n{lineas}{texto_estimado}"


def _respuesta_pregunta(datos: dict) -> str:
    pregunta = (datos.get("pregunta") or "").strip()
    accion = _acciones(datos)[0]
    contexto = datos.get("contexto_oficial") or []
    referencia = (
        f"\nSegún «{contexto[0]['documento']}» ({contexto[0].get('ubicacion')}): "
        f"{contexto[0]['texto'][:220]}…"
        if contexto
        else ""
    )
    return (
        f"{_ETIQUETA}Recibí tu mensaje: «{pregunta[:200]}». "
        f"Con ICA conectada te daría una respuesta personalizada. Mientras tanto, "
        f"una acción útil de tu plan es: {accion}.{referencia}"
    )
