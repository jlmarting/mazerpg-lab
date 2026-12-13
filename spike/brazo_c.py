"""Brazo (c) — el modelo escribe Sculta-Pipe con gramática y compilador a mano.

Es lo que haría un loop agéntico real: la gramática evita inventar sintaxis y
`eval` dice si acertó. Hasta 3 turnos por intento; cada turno se cuenta.
"""
from __future__ import annotations

import json
import pathlib
import subprocess
import sys
import time

import os

from spike import pieza, tabla
from spike.mcp import MCP
from spike.pedir import bloque_codigo, pedir

SPIKE = pathlib.Path(__file__).resolve().parent
LAB = SPIKE.parent
OUT = tabla.OUT
PREFIJO = os.environ.get("SPIKE_PREFIJO", "")
TURNOS = 3


def gramatica() -> str:
    from spike.pieza import compilador

    r = subprocess.run(compilador.comando("spec", "--gbnf"), capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError((r.stderr or r.stdout)[-400:])
    return r.stdout


def prompt(gram: str) -> str:
    return (
        (SPIKE / "brief.md").read_text()
        + """

## Tu tarea (brazo: constreñido)

Escribe la **fuente en Sculta-Pipe** de la pieza. Tienes la herramienta `eval(code, strict=true)`
que compila la fuente, la valida y devuelve el informe de la malla o el error exacto.
La gramática del lenguaje es esta:

```bnf
"""
        + gram.strip()
        + """
```

Responde con **un solo bloque de código** que contenga la fuente `torso = …`, sin explicación.
"""
    )


def correr_un_intento(intento: int, turnos: int = TURNOS, gram: str | None = None) -> dict:
    gram = gram or gramatica()
    mcp = MCP()
    mcp.initialize()
    t0 = time.monotonic()
    texto = prompt(gram)
    tokens = 0
    segundos_gen = 0.0
    codigo = ""
    valido = False
    usados = 0
    informe = ""
    for turno in range(1, turnos + 1):
        resp = pedir(texto, f"{PREFIJO}c{intento}", turno)
        tokens += resp["eval_count"] or 0
        segundos_gen += resp["segundos"] or 0.0
        codigo = bloque_codigo(resp["texto"])
        usados = turno
        informe = mcp.llamar("eval", {"code": codigo, "strict": True})
        if informe.startswith("OK"):
            valido = True
            break
        corte = resp.get("done_reason") == "length"
        texto = (
            prompt(gram)
            + "\n\nTu respuesta anterior fue:\n```\n"
            + codigo[:4000]
            + "```\n\n"
            + ("Tu respuesta se cortó por longitud: sé breve y devuelve solo el bloque de código.\n"
               if corte else f"El compilador respondió:\n{informe.strip()[:800]}\n")
            + "Corrige y devuelve SOLO el bloque de código corregido."
        )
    forma = OUT / f"c{intento}.forma"
    forma.parent.mkdir(parents=True, exist_ok=True)
    forma.write_text(codigo)
    medida = pieza.evaluar(forma, f"{PREFIJO}c{intento}") if valido else {
        "valido": False,
        "error": "no compiló en %d turno(s): %s" % (usados, informe.strip().splitlines()[0][:120]),
    }
    fila = tabla.fila(
        "c", intento,
        {"eval_count": tokens, "prompt_tokens": None, "segundos": segundos_gen},
        {**medida, "turnos": usados},
        time.monotonic() - t0,
    )
    mcp.cerrar()
    return fila


def correr(n: int = 3, turnos: int = TURNOS) -> list[dict]:
    gram = gramatica()
    return [correr_un_intento(i, turnos, gram) for i in range(1, n + 1)]


def main(argv: list[str]) -> int:
    if "--solo-handshake" in argv:
        mcp = MCP()
        info = mcp.initialize()
        nombres = [t["name"] for t in mcp.tools()]
        print(f"serverInfo={info.get('serverInfo')} tools={nombres}")
        mcp.cerrar()
        return 0 if len(nombres) == 4 else 1
    n = int(argv[argv.index("--n") + 1]) if "--n" in argv else 3
    desde = int(argv[argv.index("--desde") + 1]) if "--desde" in argv else 1
    filas = correr_rango(desde, n)
    tabla.imprimir(filas)
    print(f"\nguardado en {tabla.guardar('c', filas)}")
    return 0


def correr_rango(desde: int, hasta: int) -> list[dict]:
    """Repite solo los intentos `desde..hasta`; conserva los de fuera del rango."""
    ruta = tabla.OUT / "c.json"
    previas = json.loads(ruta.read_text()) if ruta.exists() else []
    nuevas = []
    for i in range(desde, hasta + 1):
        nuevas.append(correr_un_intento(i))
    return sorted(
        [f for f in previas if not (desde <= f["intento"] <= hasta)] + nuevas,
        key=lambda f: f["intento"],
    )


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
