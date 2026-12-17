"""Reglas del plan de carrera que no necesitan IA ni base de datos.

- Cronograma: fechas de inicio y fin de cada acción del plan.
- Metas del día: qué acciones del cronograma se proponen hoy.
- Avance del plan: acciones logradas sobre el total.
- Palabras clave de los logros (para el reporte del administrador).
- Comparación entre la calificación del jefe y la evaluación del agente.
- Línea de tiempo de logros: resumen por semana e hitos.

Son funciones puras: los routers arman los datos y las llaman. Así se prueban sin base.
"""

import re
import unicodedata
from collections import Counter
from datetime import date, timedelta

from .competencias import DICCIONARIO
from .juego import EVIDENCIAS_POR_COMPETENCIA, lunes

SEMANAS_POR_ACCION = 2
ACCIONES_EN_PARALELO = 2
MAX_METAS_DIA = 3
# Diferencia media (agente - jefe, escala 1-5) a partir de la cual se considera que avanzó
UMBRAL_AVANCE = 0.25
HITOS_METAS = (10, 25, 50, 100)


def _texto(valor) -> str:
    """Texto de una acción: acepta un string o un dict con 'accion', 'descripcion' o 'texto'."""
    if isinstance(valor, dict):
        for clave in ("accion", "descripcion", "texto", "nombre"):
            if valor.get(clave):
                return str(valor[clave]).strip()
        return ""
    return str(valor).strip() if valor is not None else ""


def _fecha(valor) -> date | None:
    try:
        return date.fromisoformat(str(valor)[:10])
    except (TypeError, ValueError):
        return None


# ---------------------------------------------------------------- Cronograma


def armar_cronograma(acciones: list[str], inicio: date) -> list[dict]:
    """Reparte las acciones en bloques de dos semanas, dos acciones a la vez."""
    filas = []
    for i, accion in enumerate(acciones):
        desde = inicio + timedelta(weeks=(i // ACCIONES_EN_PARALELO) * SEMANAS_POR_ACCION)
        hasta = desde + timedelta(weeks=SEMANAS_POR_ACCION, days=-1)
        filas.append({"accion": accion, "inicio": desde.isoformat(), "fin": hasta.isoformat()})
    return filas


def normalizar_cronograma(cronograma, acciones: list[str], inicio: date) -> list[dict]:
    """Una fila por acción, en el orden de las acciones y con fechas válidas.

    Conserva las fechas que propuso el agente; las acciones sin fecha (o con fechas
    inválidas) se programan a continuación de la última.
    """
    validas: dict[str, dict] = {}
    for fila in cronograma or []:
        if not isinstance(fila, dict):
            continue
        accion = _texto(fila)
        desde, hasta = _fecha(fila.get("inicio")), _fecha(fila.get("fin"))
        if accion in acciones and accion not in validas and desde and hasta and hasta >= desde:
            validas[accion] = {"accion": accion, "inicio": desde.isoformat(), "fin": hasta.isoformat()}
            if fila.get("origen"):
                validas[accion]["origen"] = str(fila["origen"])
    faltantes = [a for a in acciones if a not in validas]
    if faltantes:
        ultimo = max((date.fromisoformat(f["fin"]) for f in validas.values()), default=inicio - timedelta(days=1))
        for fila in armar_cronograma(faltantes, max(inicio, ultimo + timedelta(days=1))):
            validas[fila["accion"]] = fila
    return [validas[a] for a in acciones]


def normalizar_plan(contenido: dict, hoy: date) -> dict:
    """Acciones como lista de textos sin repetir y un cronograma completo desde hoy."""
    plan = dict(contenido)
    acciones = list(dict.fromkeys(a for a in (_texto(x)[:500] for x in plan.get("acciones") or []) if a))
    plan["acciones"] = acciones
    plan["cronograma"] = normalizar_cronograma(plan.get("cronograma"), acciones, hoy)
    return plan


# ---------------------------------------------------------------- Metas del día


def elegir_metas(
    cronograma: list[dict],
    logradas: set[str],
    arrastradas: list[str],
    hoy: date,
    maximo: int = MAX_METAS_DIA,
) -> list[str]:
    """Metas de hoy, en este orden de prioridad:

    1. Las que ayer quedaron pendientes o para las que el colaborador pidió más tiempo.
    2. Las acciones vigentes hoy en el cronograma que aún no logra (rotan cada día).
    3. Las vencidas que aún no logra.
    4. Si no hay nada de lo anterior, las próximas en empezar.
    """
    elegidas = list(dict.fromkeys(arrastradas))[:maximo]
    abiertas = [f for f in cronograma if f["accion"] not in logradas]
    vigentes = [f["accion"] for f in abiertas if _fecha(f["inicio"]) <= hoy <= _fecha(f["fin"])]
    if vigentes:
        giro = hoy.toordinal() % len(vigentes)
        vigentes = vigentes[giro:] + vigentes[:giro]
    vencidas = [f["accion"] for f in abiertas if _fecha(f["fin"]) < hoy]
    candidatas = vigentes + vencidas
    if not candidatas:
        candidatas = [f["accion"] for f in sorted(abiertas, key=lambda f: f["inicio"])]
    for accion in candidatas:
        if len(elegidas) >= maximo:
            break
        if accion not in elegidas:
            elegidas.append(accion)
    return elegidas


def avance_plan(acciones: list[str], logradas: set[str]) -> dict:
    """Porcentaje de acciones del plan logradas al menos una vez."""
    total = len(acciones)
    hechas = sum(1 for a in acciones if a in logradas)
    return {"logradas": hechas, "total": total, "porcentaje": round(100 * hechas / total) if total else 0}


def mensaje_cierre(estados: list[str], pendientes_manana: list[str]) -> str:
    """Lo que el bot responde cuando el colaborador termina de marcar sus metas del día."""
    logradas = estados.count("logrado")
    total = len(estados)
    if total and logradas == total:
        texto = f"¡Excelente! Lograste tus {total} metas de hoy. Eso suma a tu plan."
    elif logradas:
        texto = f"Bien: lograste {logradas} de {total} metas hoy."
    else:
        texto = "Hoy no se pudo, y está bien: lo importante es retomarlo."
    if pendientes_manana:
        texto += f" Mañana te recuerdo «{pendientes_manana[0]}»."
    return texto


# ---------------------------------------------------------------- Palabras clave

_VACIAS = {
    "algo", "algun", "alguna", "algunos", "ante", "antes", "aqui", "cada", "como", "con", "contra",
    "cual", "cuando", "desde", "donde", "durante", "ella", "ellas", "ellos", "entre", "esta", "este",
    "esto", "estos", "estas", "esa", "ese", "eso", "esos", "esas", "fue", "fueron", "hace", "hacer",
    "hasta", "hice", "hizo", "las", "los", "mas", "mismo", "mucho", "muy", "nada", "nos", "nuestro",
    "nuestra", "otra", "otro", "otros", "otras", "para", "pero", "poco", "por", "porque", "que",
    "quien", "semana", "semanas", "sido", "sin", "sobre", "solo", "son", "sus", "tambien", "tanto",
    "toda", "todas", "todo", "todos", "tras", "una", "unas", "uno", "unos", "mes", "dia", "dias",
    "logre", "realice", "trabaje", "tuve", "pude", "nuevo", "nueva", "nuevos", "nuevas", "parte",
}


def _sin_tildes(palabra: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", palabra) if unicodedata.category(c) != "Mn")


def palabras_clave(textos: list[str], n: int = 6) -> list[str]:
    """Las n palabras más frecuentes (4 letras o más, sin palabras vacías)."""
    conteo: Counter[str] = Counter()
    forma: dict[str, str] = {}
    for texto in textos:
        for palabra in re.findall(r"[a-záéíóúüñ]{4,}", (texto or "").lower()):
            clave = _sin_tildes(palabra)
            if clave in _VACIAS:
                continue
            conteo[clave] += 1
            forma.setdefault(clave, palabra)
    return [forma[clave] for clave, _ in conteo.most_common(n)]


# ---------------------------------------------------------------- Jefe vs agente


def promedio(puntajes: dict | None) -> float | None:
    valores = [v for k, v in (puntajes or {}).items() if k in DICCIONARIO and isinstance(v, (int, float))]
    return round(sum(valores) / len(valores), 2) if valores else None


def comparar_evaluacion(agente: dict[str, int], jefe: dict[str, int] | None) -> dict:
    """Tabla competencia por competencia y veredicto.

    El veredicto compara solo las competencias que tienen las dos notas: «avanzaste» si el
    agente ve, en promedio, al menos UMBRAL_AVANCE puntos más que la última calificación
    del jefe; si no, «no_avanzaste». Sin calificación del jefe: «sin_referencia».
    """
    jefe = jefe or {}
    filas = []
    for codigo, nombre in DICCIONARIO.items():
        a, j = agente.get(codigo), jefe.get(codigo)
        if a is None and j is None:
            continue
        diferencia = round(a - j, 2) if a is not None and j is not None else None
        filas.append({"codigo": codigo, "competencia": nombre, "jefe": j, "agente": a, "diferencia": diferencia})

    comunes = [f["diferencia"] for f in filas if f["diferencia"] is not None]
    diferencia_media = round(sum(comunes) / len(comunes), 2) if comunes else None
    if diferencia_media is None:
        veredicto = "sin_referencia"
    elif diferencia_media >= UMBRAL_AVANCE:
        veredicto = "avanzaste"
    else:
        veredicto = "no_avanzaste"
    return {
        "filas": filas,
        "promedio_jefe": promedio(jefe),
        "promedio_agente": promedio(agente),
        "diferencia_media": diferencia_media,
        "veredicto": veredicto,
    }


# ---------------------------------------------------------------- Línea de tiempo


def linea_tiempo(
    evidencias: list[tuple[date, str, str, str]],   # (fecha, competencia, resumen, tipo)
    metas_logradas: list[date],
    iniciativas: list[tuple[date, str]],
    feedbacks: list[tuple[date, str | None, float | None]],  # (fecha, calificación, promedio)
    planes: list[tuple[date, str | None]],            # (fecha, posición futura)
) -> dict:
    """Resumen por semana (más reciente primero) e hitos importantes."""
    semanas: dict[date, dict] = {}

    def semana(fecha: date) -> dict:
        clave = lunes(fecha)
        return semanas.setdefault(clave, {"semana": clave.isoformat(), "logros": [], "iniciativas": [], "metas_logradas": 0})

    hitos: list[dict] = []
    conteo: Counter[str] = Counter()
    for i, (fecha, competencia, resumen, tipo) in enumerate(sorted(evidencias, key=lambda e: e[0])):
        if tipo == "certificacion":
            hitos.append({"fecha": fecha.isoformat(), "tipo": "certificacion", "titulo": f"Certificación: {resumen}"})
            semana(fecha)["logros"].append({"competencia": "Certificación", "resumen": resumen})
            continue
        semana(fecha)["logros"].append({"competencia": competencia, "resumen": resumen})
        if i == 0:
            hitos.append({"fecha": fecha.isoformat(), "tipo": "inicio", "titulo": "Primer commit registrado"})
        conteo[competencia] += 1
        if conteo[competencia] == EVIDENCIAS_POR_COMPETENCIA:
            hitos.append({"fecha": fecha.isoformat(), "tipo": "competencia", "titulo": f"Competencia completa: {competencia}"})

    for i, fecha in enumerate(sorted(metas_logradas), start=1):
        semana(fecha)["metas_logradas"] += 1
        if i in HITOS_METAS:
            hitos.append({"fecha": fecha.isoformat(), "tipo": "metas", "titulo": f"{i} metas diarias cumplidas"})

    for fecha, texto in iniciativas:
        semana(fecha)["iniciativas"].append(texto)
        hitos.append({"fecha": fecha.isoformat(), "tipo": "iniciativa", "titulo": f"Iniciativa propuesta: {texto}"})

    for fecha, calificacion, prom in feedbacks:
        detalle = f"calificación {calificacion}" if calificacion else f"promedio {prom}" if prom is not None else "registrado"
        hitos.append({"fecha": fecha.isoformat(), "tipo": "feedback", "titulo": f"Feedback de tu jefe: {detalle}"})

    for fecha, destino in planes:
        titulo = f"Plan de carrera hacia {destino}" if destino else "Plan de carrera generado"
        hitos.append({"fecha": fecha.isoformat(), "tipo": "plan", "titulo": titulo})

    for s in semanas.values():
        partes = []
        if s["logros"]:
            competencias = sorted({l["competencia"] for l in s["logros"]})
            partes.append(f"{len(s['logros'])} logro(s) en {', '.join(competencias)}")
        if s["metas_logradas"]:
            partes.append(f"{s['metas_logradas']} meta(s) diaria(s) cumplida(s)")
        if s["iniciativas"]:
            partes.append(f"{len(s['iniciativas'])} iniciativa(s) propia(s)")
        s["resumen"] = "; ".join(partes) + "." if partes else "Sin registro."

    return {
        "semanas": [semanas[k] for k in sorted(semanas, reverse=True)],
        "hitos": sorted(hitos, key=lambda h: h["fecha"], reverse=True),
    }
