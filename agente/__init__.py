"""Bucle de modelado agéntico del taller.

Pide una pieza en lenguaje natural, la escribe en Sculta-Pipe con un LLM,
compila, mide y la deja en `.preview/agente/` hasta que un humano la aprueba.

Módulos:
    llm         cliente ollama (local o nube) con conteo de tokens.
    herramientas especificación del lenguaje, compilación y materialización.
    motor       el bucle: mensajes, guardas, presupuesto y traza.
    biblioteca  puerta de aprobación hacia `piezas/`.
    trabajo     un trabajo en curso para la app.
"""
from __future__ import annotations

__all__ = ["Resultado", "correr"]


def __getattr__(nombre: str):
    """Importa el motor solo cuando se pide: los tests de otros módulos no lo cargan."""
    if nombre in __all__:
        from agente import motor

        return getattr(motor, nombre)
    raise AttributeError(nombre)
