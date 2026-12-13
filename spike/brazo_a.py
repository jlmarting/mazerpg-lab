"""Brazo (a) — el modelo mueve las 14 perillas y `forja.py` hace la geometría.

Es la vía barata: si basta, el producto es un formulario y ningún modelo
necesita escribir geometría. Tiro único: sin errores de vuelta.
"""
from __future__ import annotations

import json
import pathlib
import re
import subprocess
import sys
import time

import os

from spike import pieza, tabla
from spike.pedir import pedir

SPIKE = pathlib.Path(__file__).resolve().parent
LAB = SPIKE.parent
OUT = tabla.OUT
PREFIJO = os.environ.get("SPIKE_PREFIJO", "")
CAMPOS = {
    "cuerpo": ("hombros", "cadera", "cintura", "pecho", "cuello", "mandibula", "cabeza", "talle"),
    "estilo": ("rotula", "tapa", "cabeza", "cuello", "muslo", "brazo"),
}

TAREA = """

## Tu tarea (brazo: parámetros)

La forja no acepta geometría: acepta **14 números**. Devuelve SOLO un objeto JSON,
sin explicación y sin bloque de código, con exactamente esta forma:

{"cuerpo": {"hombros": N, "cadera": N, "cintura": N, "pecho": N, "cuello": N,
            "mandibula": N, "cabeza": N, "talle": N},
 "estilo": {"rotula": N, "tapa": N, "cabeza": N, "cuello": N, "muslo": N, "brazo": N}}

Cada N es un número (no una cadena). Solo se evalúa el torso; el resto del
personaje no cuenta.
"""


def prompt() -> str:
    """Brief común + (opcional) anexo de perillas, para sondas."""
    extra = os.environ.get("SPIKE_BRIEF_EXTRA")
    anexo = ("\n\n" + pathlib.Path(extra).read_text()) if extra else ""
    return (SPIKE / "brief.md").read_text() + anexo + TAREA


def _json_de(texto: str) -> dict:
    """Primer objeto JSON con llaves balanceadas, ignorando el razonamiento."""
    inicio = texto.find("{")
    while inicio != -1:
        depth = 0
        for i, c in enumerate(texto[inicio:], start=inicio):
            if c == "{":
                depth += 1
            elif c == "}":
                depth -= 1
                if depth == 0:
                    try:
                        return json.loads(texto[inicio : i + 1])
                    except json.JSONDecodeError:
                        break
        inicio = texto.find("{", inicio + 1)
    raise ValueError("sin objeto JSON válido en la respuesta")


def _perillas(obj: dict) -> dict:
    """Valida las 14 claves y las devuelve como spec de la forja."""
    spec = {}
    for grupo, claves in CAMPOS.items():
        sub = obj.get(grupo)
        if not isinstance(sub, dict):
            raise ValueError(f"falta {grupo}")
        faltan = [k for k in claves if k not in sub]
        if faltan:
            raise ValueError(f"faltan claves en {grupo}: {faltan}")
        spec[grupo] = {k: float(sub[k]) for k in claves}
    return spec


def _forjar(spec: dict, salida: pathlib.Path) -> pathlib.Path:
    ruta_spec = salida.with_suffix(".spec.json")
    ruta_spec.write_text(json.dumps({"genero": "m", **spec}))
    subprocess.run(
        [sys.executable, "forja.py", "--genero", "m", "--spec", str(ruta_spec), "--salida", str(salida)],
        cwd=str(LAB), check=True, capture_output=True, text=True,
    )
    forma = salida.with_suffix(".forma")
    if not forma.exists():
        raise RuntimeError(f"la forja no escribió {forma}")
    return forma


def correr(n: int = 3) -> list[dict]:
    filas = []
    for i in range(1, n + 1):
        t0 = time.monotonic()
        resp = pedir(prompt(), "a", i)
        salida = OUT / f"{PREFIJO}a{i}"
        try:
            spec = _perillas(_json_de(resp["texto"]))
            forma = _forjar(spec, salida)
            medida = pieza.evaluar(forma, f"{PREFIJO}a{i}")
        except Exception as exc:  # noqa: BLE001
            medida = {"valido": False, "error": f"{type(exc).__name__}: {exc}"}
        filas.append(tabla.fila("a", i, resp, medida, time.monotonic() - t0))
    return filas


def main(argv: list[str]) -> int:
    n = 3
    if "--n" in argv:
        n = int(argv[argv.index("--n") + 1])
    filas = correr(n)
    tabla.imprimir(filas)
    print(f"\nguardado en {tabla.guardar('a', filas)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
