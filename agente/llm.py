"""Cliente mínimo de ollama para el bucle de modelado.

Una petición por turno, con los tokens y el tiempo medidos aquí y solo aquí.
El backend se elige por entorno (`AGENTE_BACKEND=local|cloud`); la clave de la
nube sale de `OLLAMA_API_KEY` o del fichero de auth que ya guarda OpenCode.

Notas de campo (heredadas del spike `20261213b`):

- El razonamiento de los modelos grandes llega en `message.thinking`, separado
  del contenido, y **se cuenta**: es coste real. Con `num_predict` corto el
  contenido llega vacío porque el razonamiento agota el presupuesto; por eso el
  defecto es 8192.
- `done_reason == "length"` significa respuesta cortada: el motor lo avisa.
"""
from __future__ import annotations

import json
import os
import pathlib
import time
import urllib.error
import urllib.request

MODELO_NUBE = "deepseek-v4.1-flash:1017"
MODELO_LOCAL = "qwen3:4b"
URL_NUBE = "https://ollama.com/api/chat"
URL_LOCAL = "http://localhost:11434/api/chat"
OPCIONES = {"temperature": 0.2, "num_predict": 8192}
AUTH = pathlib.Path.home() / ".local/share/opencode/auth.json"


def backend() -> str:
    """`cloud` (defecto) o `local`."""
    return os.environ.get("AGENTE_BACKEND", "cloud").strip().lower()


def url() -> str:
    return URL_LOCAL if backend() == "local" else URL_NUBE


def modelo_por_defecto() -> str:
    return os.environ.get("AGENTE_MODELO") or (
        MODELO_LOCAL if backend() == "local" else MODELO_NUBE)


def clave() -> str:
    """Clave de la API: entorno primero, luego el auth de OpenCode."""
    propia = os.environ.get("OLLAMA_API_KEY")
    if propia:
        return propia
    try:
        return json.loads(AUTH.read_text())["ollama-cloud"]["key"]
    except (FileNotFoundError, KeyError, json.JSONDecodeError) as exc:
        raise RuntimeError(
            "sin clave para la nube: define OLLAMA_API_KEY o inicia sesión con OpenCode "
            f"({AUTH})"
        ) from exc


def cuerpo(mensajes: list[dict], modelo: str | None = None,
           opciones: dict | None = None) -> dict:
    """Cuerpo de `/api/chat`: sin streaming, sin `think`, con el presupuesto fijo."""
    return {
        "model": modelo or modelo_por_defecto(),
        "messages": mensajes,
        "stream": False,
        "think": False,
        "options": {**OPCIONES, **(opciones or {})},
    }


def normalizar(respuesta: dict, segundos: float) -> dict:
    """Extrae contenido, razonamiento, tokens y si la respuesta se cortó."""
    mensaje = respuesta.get("message") or {}
    return {
        "texto": mensaje.get("content") or "",
        "razonamiento": mensaje.get("thinking") or "",
        "eval_count": int(respuesta.get("eval_count") or 0),
        "prompt_tokens": int(respuesta.get("prompt_eval_count") or 0),
        "segundos": round(segundos, 2),
        "cortado": respuesta.get("done_reason") == "length",
        "modelo": respuesta.get("model") or "",
    }


def hablar(mensajes: list[dict], *, modelo: str | None = None,
           opciones: dict | None = None, timeout: int = 600) -> dict:
    """Una petición al modelo. Devuelve el dict de `normalizar`."""
    datos = cuerpo(mensajes, modelo, opciones)
    cabeceras = {"Content-Type": "application/json"}
    if backend() != "local":
        cabeceras["Authorization"] = f"Bearer {clave()}"
    peticion = urllib.request.Request(url(), data=json.dumps(datos).encode(),
                                      headers=cabeceras)
    inicio = time.monotonic()
    try:
        with urllib.request.urlopen(peticion, timeout=timeout) as respuesta:
            crudo = json.loads(respuesta.read())
    except urllib.error.URLError as exc:
        raise RuntimeError(f"ollama no responde en {url()}: {exc}") from exc
    return normalizar(crudo, time.monotonic() - inicio)
