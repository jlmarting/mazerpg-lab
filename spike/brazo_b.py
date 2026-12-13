"""Brazo (b) — el modelo escribe la fuente Sculta-Pipe sin ninguna ayuda.

Sin gramática, sin lista de primitivas, sin errores de vuelta: tiro único.
Si el modelo domina el lenguaje por sí solo, la receta puede salir de Python.
"""
from __future__ import annotations

import pathlib
import sys
import time

import os

from spike import pieza, tabla
from spike.pedir import bloque_codigo, pedir

SPIKE = pathlib.Path(__file__).resolve().parent
OUT = tabla.OUT
PREFIJO = os.environ.get("SPIKE_PREFIJO", "")

TAREA = """

## Tu tarea (brazo: lenguaje)

Escribe la **fuente en Sculta-Pipe** que produce esta pieza. Sculta-Pipe es un
lenguaje declarativo de modelado: primitivas y operadores geométricos encadenados
con `|`, Z arriba, mallas cerradas, y una línea por pieza que empieza por el nombre
de la pieza seguido de `=` (aquí: `torso`).

Responde con **un solo bloque de código** que contenga la fuente, sin explicación
antes ni después.
"""


def prompt() -> str:
    return (SPIKE / "brief.md").read_text() + TAREA


def correr(n: int = 3) -> list[dict]:
    filas = []
    for i in range(1, n + 1):
        t0 = time.monotonic()
        resp = pedir(prompt(), "b", i)
        codigo = bloque_codigo(resp["texto"])
        forma = OUT / f"b{i}.forma"
        forma.parent.mkdir(parents=True, exist_ok=True)
        forma.write_text(codigo)
        try:
            medida = pieza.evaluar(forma, f"{PREFIJO}b{i}")
        except Exception as exc:  # noqa: BLE001
            medida = {"valido": False, "error": f"{type(exc).__name__}: {exc}"}
        filas.append(tabla.fila("b", i, resp, medida, time.monotonic() - t0))
    return filas


def main(argv: list[str]) -> int:
    n = int(argv[argv.index("--n") + 1]) if "--n" in argv else 3
    filas = correr(n)
    tabla.imprimir(filas)
    print(f"\nguardado en {tabla.guardar('b', filas)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
