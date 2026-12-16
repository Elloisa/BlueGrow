"""División de secciones en fragmentos para el RAG.

Estrategia: primero se respeta la estructura (cada sección = página, título, diapositiva u
hoja); dentro de cada sección se agrupan párrafos hasta FRAGMENTO_TAMANO caracteres
(≈ 250 tokens), y cada fragmento repite los últimos FRAGMENTO_SOLAPE caracteres del anterior
para no cortar ideas. Un párrafo más largo que el tamaño se corta por oraciones y, si hace
falta, por palabras. Nunca se mezclan secciones distintas en un mismo fragmento.
"""

import re
from dataclasses import dataclass

from .extractores import Seccion


@dataclass
class Fragmento:
    ubicacion: str
    texto: str


def fragmentar(secciones: list[Seccion], tamano: int = 1000, solape: int = 150) -> list[Fragmento]:
    if solape >= tamano:
        raise ValueError("El solape debe ser menor que el tamaño del fragmento")
    fragmentos: list[Fragmento] = []
    for seccion in secciones:
        for texto in _fragmentar_texto(seccion.texto, tamano, solape):
            fragmentos.append(Fragmento(seccion.ubicacion, texto))
    return fragmentos


def _piezas(texto: str, tamano: int) -> list[str]:
    """Párrafos; los que exceden el tamaño se dividen por oraciones y luego por palabras."""
    piezas = []
    for parrafo in (p.strip() for p in re.split(r"\n+", texto)):
        if not parrafo:
            continue
        if len(parrafo) <= tamano:
            piezas.append(parrafo)
            continue
        for oracion in re.split(r"(?<=[.!?;])\s+", parrafo):
            while len(oracion) > tamano:
                corte = oracion.rfind(" ", 0, tamano)
                corte = corte if corte > 0 else tamano
                piezas.append(oracion[:corte].strip())
                oracion = oracion[corte:].strip()
            if oracion:
                piezas.append(oracion)
    return piezas


def _cola(texto: str, solape: int) -> str:
    """Últimos `solape` caracteres, empezando en un límite de palabra."""
    if solape <= 0 or len(texto) <= solape:
        return texto if solape > 0 else ""
    cola = texto[-solape:]
    espacio = cola.find(" ")
    return cola[espacio + 1 :] if espacio != -1 else cola


def _fragmentar_texto(texto: str, tamano: int, solape: int) -> list[str]:
    resultado: list[str] = []
    actual = ""
    for pieza in _piezas(texto, tamano):
        candidato = f"{actual}\n{pieza}" if actual else pieza
        if len(candidato) <= tamano:
            actual = candidato
            continue
        if actual:
            resultado.append(actual)
            cola = _cola(actual, solape)
            actual = f"{cola}\n{pieza}" if cola and len(cola) + len(pieza) + 1 <= tamano else pieza
        else:
            actual = pieza
    if actual:
        resultado.append(actual)
    return resultado
