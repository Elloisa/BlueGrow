"""Respuestas simuladas de los agentes para desarrollo local (MODO_DEMO=true).

Permiten recorrer toda la aplicación sin credenciales de ICA. No usan IA: arman textos
fijos a partir de los datos que recibe cada agente. Nunca deben usarse en producción.
"""

import json
import unicodedata
from datetime import date

from .carrera import armar_cronograma
from .competencias import DICCIONARIO

_ETIQUETA = "[Modo demo] "


def responder(agente: str, mensajes: list[dict]) -> str:
    """Imita la respuesta del agente indicado a partir del último mensaje del usuario."""
    datos = _ultimo_json(mensajes)
    if agente == "agente_plan":
        return json.dumps(_plan(datos), ensure_ascii=False)
    if agente == "agente_feedback":
        return json.dumps(_replanteo(datos), ensure_ascii=False)
    if agente == "agente_commit":
        return json.dumps(_commit(datos), ensure_ascii=False)
    if agente == "agente_release":
        return json.dumps(_release(datos), ensure_ascii=False)
    if agente == "agente_evaluacion":
        return json.dumps(_evaluacion(datos), ensure_ascii=False)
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


def _fecha(valor) -> date | None:
    try:
        return date.fromisoformat(str(valor)[:10])
    except (TypeError, ValueError):
        return None


def _numero(valor) -> float | None:
    try:
        return float(str(valor).replace(",", "."))
    except (TypeError, ValueError):
        return None


def _normal(texto: str) -> str:
    texto = unicodedata.normalize("NFD", str(texto).lower())
    return "".join(c for c in texto if unicodedata.category(c) != "Mn")


# ---------------------------------------------------------------- Commit y release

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


# ---------------------------------------------------------------- Plan de carrera

_FODA_EJEMPLO = {
    "fortalezas": ["Conocimiento técnico", "Compromiso con el equipo"],
    "oportunidades": ["Nuevos proyectos con clientes", "Programa de mentoría interno"],
    "debilidades": ["Poca exposición frente al cliente"],
    "amenazas": ["Carga de trabajo que reduce el tiempo de formación"],
}

_ACCIONES_EJEMPLO = [
    "Revisar el diccionario de competencias de tu categoría objetivo con tu líder",
    "Completar un curso de la ruta de formación de tu categoría objetivo",
    "Preparar una presentación corta de tu trabajo para el equipo",
    "Pedir feedback a un compañero sobre tu última entrega",
    "Proponer una mejora en el proceso de tu proyecto",
]


def _respuestas(valor) -> list[str]:
    """Respuestas no vacías de un cuadrante del FODA (dict pregunta -> respuesta o lista)."""
    if isinstance(valor, dict):
        valor = list(valor.values())
    if isinstance(valor, str):
        valor = [valor]
    return [str(v).strip()[:200] for v in (valor or []) if str(v).strip()]


def _plan(datos: dict) -> dict:
    nivel = datos.get("nivel_actual", "actual")
    ruta = datos.get("ruta_solicitada") or "ascendente"
    pdi = datos.get("pdi") or {}
    respuestas_foda = datos.get("respuestas_foda") or {}
    hoy = _fecha(datos.get("fecha_hoy")) or date.today()
    destino = (pdi.get("categoria_deseada") or "").strip() or (
        "el siguiente nivel" if ruta == "ascendente" else "otra especialidad"
    )

    foda = {k: _respuestas(respuestas_foda.get(k)) or v for k, v in _FODA_EJEMPLO.items()}

    competencias = []
    for fila in pdi.get("autodiagnostico") or []:
        if isinstance(fila, dict) and fila.get("competencia"):
            competencias.append({
                "competencia": fila["competencia"],
                "nivel_actual": _numero(fila.get("resultado_ultima")),
                "nivel_requerido": _numero(fila.get("nivel_deseado_requerido")),
            })
    if not competencias:
        competencias = [{"competencia": n, "nivel_actual": 2, "nivel_requerido": 3}
                        for n in ("Excelencia", "Trabajo en equipo", "Liderazgo")]

    objetivos = [o for o in pdi.get("objetivos") or [] if isinstance(o, dict) and str(o.get("accion") or "").strip()]
    acciones = [str(o["accion"]).strip() for o in objetivos]
    brechas = sorted(
        (c for c in competencias if c["nivel_actual"] is not None and c["nivel_requerido"] is not None
         and c["nivel_requerido"] > c["nivel_actual"]),
        key=lambda c: c["nivel_requerido"] - c["nivel_actual"], reverse=True,
    )
    for c in brechas[:2]:
        acciones.append(f"Practicar {c['competencia']} en una situación real del proyecto y pedir feedback")
    for accion in _ACCIONES_EJEMPLO:
        if len(acciones) >= 4:
            break
        acciones.append(accion)
    acciones = list(dict.fromkeys(acciones))[:8]

    pdi_salida = [
        {
            "competencia": o.get("competencia"), "accion": o.get("accion"),
            "como_70_20_10": " / ".join(str(o.get(k) or "").strip() for k in ("como_70", "como_20", "como_10") if o.get(k)),
            "recursos": o.get("recursos"), "entregable": o.get("entregable"),
            "indicador": o.get("indicador"), "fecha": o.get("fecha"),
        }
        for o in objetivos
    ] or [{"competencia": c["competencia"], "accion": a} for c, a in zip(competencias, acciones)]

    return {
        "ruta": ruta,
        "resumen": f"{_ETIQUETA}Plan de ejemplo para pasar de {nivel} a {destino}.",
        "posicion_actual": nivel,
        "posicion_futura": pdi.get("categoria_deseada") or None,
        "pdi": pdi_salida,
        "foda": foda,
        "competencias_requeridas": competencias,
        "acciones": acciones,
        "cronograma": armar_cronograma(acciones, hoy),
    }


def _replanteo(datos: dict) -> dict:
    """Agrega acciones para la competencia más baja y para los comentarios del jefe."""
    puntajes = datos.get("codigos_puntajes") or datos.get("puntajes") or {}
    plan = datos.get("plan_actual") or {}
    acciones = [a for a in plan.get("acciones") or [] if isinstance(a, str)]
    cambios = []
    sugerencia = f"{_ETIQUETA}Registra tus puntajes para recibir una sugerencia."
    if puntajes:
        baja = min(puntajes, key=puntajes.get)
        nombre = DICCIONARIO.get(baja, baja.replace("_", " "))
        nueva = f"Reforzar {nombre}: acordar con tu jefe una práctica semanal y revisarla cada quince días"
        if nueva not in acciones:
            acciones.insert(0, nueva)
            cambios.append(f"Se agregó una acción para {nombre}, tu competencia con menor puntaje ({puntajes[baja]}/5).")
        sugerencia = f"{_ETIQUETA}Tu competencia con menor puntaje es «{nombre}». Enfoca ahí tus próximas metas."
    comentario = " ".join(str(datos.get("comentarios_jefe") or "").split())
    if comentario:
        acciones.insert(1 if cambios else 0, f"Aplicar el comentario de tu jefe: «{comentario[:120]}»")
        cambios.append("Se agregó una acción a partir de los comentarios de tu jefe.")
    return {"sugerencia": sugerencia, "cambios": cambios, "acciones": acciones[:8] or _ACCIONES_EJEMPLO[:4], "cronograma": []}


# ---------------------------------------------------------------- Evaluación de logros

_CLAVES_DICCIONARIO = (
    ("excelencia", "excelencia"),
    ("equipo", "trabajo_en_equipo"),
    ("cliente", "orientacion_personas"),
    ("comunicaci", "orientacion_personas"),
    ("persona", "orientacion_personas"),
    ("liderazgo", "liderazgo"),
    ("innovaci", "innovacion"),
)


def _evaluacion(datos: dict) -> dict:
    """Puntaje según la cantidad de evidencia: 2 de base y +1 cada tres evidencias (máximo 5)."""
    conteo: dict[str, int] = {}
    for nombre, frases in (datos.get("logros_por_competencia") or {}).items():
        codigo = next((c for clave, c in _CLAVES_DICCIONARIO if clave in _normal(nombre)), None)
        if codigo:
            conteo[codigo] = conteo.get(codigo, 0) + len(frases or [])
    iniciativas = len(datos.get("iniciativas") or [])
    if iniciativas:
        conteo["innovacion"] = conteo.get("innovacion", 0) + 3 * iniciativas
    metas = int((datos.get("metas_diarias_cumplidas") or {}).get("total") or 0)
    if metas:
        conteo["accountability"] = metas // 2

    puntajes = {c: min(5, 2 + n // 3) for c, n in conteo.items()}
    return {
        "puntajes": puntajes,
        "justificacion": {c: f"{_ETIQUETA}Basado en {n} registro(s) de evidencia." for c, n in conteo.items()},
        "resumen": f"{_ETIQUETA}Evalué {len(puntajes)} competencia(s) con tu evidencia registrada.",
    }


# ---------------------------------------------------------------- Seguimiento


def _acciones(datos: dict) -> list[str]:
    plan = datos.get("plan") or {}
    return plan.get("acciones") or ["Revisar tu plan de carrera y elegir una acción para hoy"]


def _mensaje_diario(datos: dict) -> str:
    metas = datos.get("metas_hoy") or []
    if not metas:
        acciones = _acciones(datos)
        # Rota las acciones según el día para que cada día cambie el mensaje
        inicio = date.today().toordinal() % len(acciones)
        metas = [acciones[(inicio + i) % len(acciones)] for i in range(min(2, len(acciones)))]
    lineas = "\n".join(f"• {meta}" for meta in metas)
    return (
        f"{_ETIQUETA}¡Buenos días! Estas son tus metas de hoy:\n{lineas}\n"
        "Al final del día cuéntame si las lograste o si necesitas más tiempo."
    )


def _respuesta_pregunta(datos: dict) -> str:
    pregunta = (datos.get("pregunta") or "").strip()
    accion = (datos.get("metas_hoy") or _acciones(datos))[0]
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
        f"una meta útil para hoy es: {accion}.{referencia}"
    )
