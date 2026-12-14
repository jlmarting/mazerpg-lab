#!/usr/bin/env python3
"""Test del cliente del LLM (`agente/llm.py`) — sin red.

Comprueba el cuerpo de la petición (modelo, opciones, mensajes), la
normalización de la respuesta (contenido, razonamiento, corte por longitud),
la resolución de backend por entorno y la clave por variable.

Uso:
    python3 scripts/test_agente_llm.py
"""
from __future__ import annotations

import contextlib
import os
import pathlib
import sys

LAB = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(LAB))

import agente.llm as llm  # noqa: E402

FALLOS: list[str] = []


@contextlib.contextmanager
def entorno(**valores):
    """Fija variables de entorno (None = borrar) y las restaura al salir."""
    previo = {k: os.environ.get(k) for k in valores}
    for k, v in valores.items():
        if v is None:
            os.environ.pop(k, None)
        else:
            os.environ[k] = v
    try:
        yield
    finally:
        for k, v in previo.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v


def test_cuerpo() -> None:
    with entorno(AGENTE_BACKEND="cloud", AGENTE_MODELO=None):
        c = llm.cuerpo([{"role": "user", "content": "tuerca"}])
    assert c["stream"] is False, c
    assert c["think"] is False, c
    assert c["model"] == "deepseek-v4.1-flash:1017", c["model"]
    assert c["messages"] == [{"role": "user", "content": "tuerca"}], c["messages"]
    assert c["options"]["num_predict"] == 8192, c["options"]
    assert c["options"]["temperature"] == 0.2, c["options"]


def test_cortado_por_longitud() -> None:
    r = llm.normalizar(
        {"message": {"content": "ab", "thinking": "zz"}, "done_reason": "length",
         "eval_count": 4096, "prompt_eval_count": 100}, 1.5)
    assert r["cortado"] is True, r
    assert r["texto"] == "ab" and r["razonamiento"] == "zz", r
    assert r["eval_count"] == 4096 and r["prompt_tokens"] == 100 and r["segundos"] == 1.5, r


def test_backend_local() -> None:
    with entorno(AGENTE_BACKEND="local", AGENTE_MODELO=None):
        assert llm.url() == "http://localhost:11434/api/chat", llm.url()
        assert llm.modelo_por_defecto() == "qwen3:4b", llm.modelo_por_defecto()
    with entorno(AGENTE_BACKEND="cloud", AGENTE_MODELO=None):
        assert llm.url() == "https://ollama.com/api/chat", llm.url()
        assert llm.modelo_por_defecto() == "deepseek-v4.1-flash:1017", llm.modelo_por_defecto()
    with entorno(AGENTE_BACKEND="cloud", AGENTE_MODELO="otro:1b"):
        assert llm.modelo_por_defecto() == "otro:1b", llm.modelo_por_defecto()


def test_clave_por_entorno() -> None:
    with entorno(OLLAMA_API_KEY="xyz"):
        assert llm.clave() == "xyz", llm.clave()


def main() -> int:
    for nombre, fn in list(globals().items()):
        if not nombre.startswith("test_"):
            continue
        try:
            fn()
            print(f"ok   {nombre}")
        except Exception as exc:  # noqa: BLE001
            FALLOS.append(f"{nombre}: {exc}")
            print(f"FALLA {nombre}: {exc}")
    if FALLOS:
        print(f"\n{len(FALLOS)} fallo(s)")
        return 1
    print("\nOK — cliente del LLM verificado")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
