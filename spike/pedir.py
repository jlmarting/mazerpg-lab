"""Cliente mínimo de ollama: una petición, tokens contados y evidencia guardada.

El coste se mide aquí y solo aquí (`eval_count` del servidor), para que los tres
brazos se cuenten igual. Cada llamada deja su JSON crudo en `spike/out/`, de
modo que el informe se puede auditar sin repetir el experimento.

Notas de campo (ruling 8 del plan):

- Se usa `/api/chat` con `think: false`. qwen3:4b **siempre** razona en voz alta;
  con `/api/generate` ese razonamiento iba al campo `thinking` y el `response`
  llegaba vacío tras agotar el presupuesto (3/3 en el primer intento del brazo a).
  Con `/api/chat` el razonamiento queda dentro del `content`, terminado en
  `</think>`: se descarta lo anterior al último cierre.
- Presupuesto: `num_predict=8192` y `num_ctx=16384`. Con 4096 el modelo se
  truncaba razonando. Los tokens de razonamiento se cuentan: son coste real.
"""
from __future__ import annotations

import json
import os
import pathlib
import time
import urllib.error
import urllib.request

SPIKE = pathlib.Path(__file__).resolve().parent

# Backend por entorno: `local` (ollama en localhost) o `cloud` (ollama.com con la
# clave que OpenCode ya guarda). Los artefactos de cada backend no se mezclan.
BACKEND = os.environ.get("SPIKE_BACKEND", "local")
OUT = SPIKE / os.environ.get("SPIKE_OUT", "out-cloud" if BACKEND == "cloud" else "out")
URL = "https://ollama.com/api/chat" if BACKEND == "cloud" else "http://localhost:11434/api/chat"
MODELO = os.environ.get("SPIKE_MODELO",
                        "deepseek-v4.1-flash:1017" if BACKEND == "cloud" else "qwen3:4b")
OPCIONES = {"temperature": 0.2, "num_predict": 8192}
if BACKEND != "cloud":
    OPCIONES["num_ctx"] = 16384


def _clave_cloud() -> str:
    ruta = pathlib.Path.home() / ".local/share/opencode/auth.json"
    return json.loads(ruta.read_text())["ollama-cloud"]["key"]


def limpiar(texto: str) -> str:
    """Quita el razonamiento inline: todo lo anterior al último `</think>`."""
    marca = texto.rfind("</think>")
    return texto[marca + len("</think>"):].strip() if marca != -1 else texto.strip()


def pedir(
    prompt: str,
    brazo: str,
    intento: int,
    modelo: str = MODELO,
    opciones: dict | None = None,
    timeout: int = 1800,
) -> dict:
    """Pide al modelo y devuelve `{texto, crudo_texto, eval_count, prompt_tokens, segundos}`."""
    cuerpo = {
        "model": modelo,
        "messages": [{"role": "user", "content": prompt}],
        "stream": False,
        "think": False,
        "options": opciones or OPCIONES,
    }
    t0 = time.monotonic()
    cabeceras = {"Content-Type": "application/json"}
    if BACKEND == "cloud":
        cabeceras["Authorization"] = f"Bearer {_clave_cloud()}"
    req = urllib.request.Request(URL, data=json.dumps(cuerpo).encode(), headers=cabeceras)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            crudo = json.loads(r.read())
    except urllib.error.URLError as exc:
        raise RuntimeError(f"ollama no responde en {URL}: {exc}") from exc
    segundos = time.monotonic() - t0
    msg = crudo.get("message", {})

    salida = {
        "brazo": brazo,
        "intento": intento,
        "modelo": modelo,
        "opciones": opciones or OPCIONES,
        "prompt": prompt,
        "crudo_texto": msg.get("content", ""),
        "texto": limpiar(msg.get("content", "")),
        "eval_count": crudo.get("eval_count"),
        "prompt_tokens": crudo.get("prompt_eval_count"),
        "done_reason": crudo.get("done_reason"),
        "segundos": round(segundos, 3),
    }
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f"{brazo}-{intento}.json").write_text(json.dumps(salida, ensure_ascii=False, indent=1))
    return salida


def bloque_codigo(texto: str, lenguajes: tuple[str, ...] = ("", "pipe", "sculta", "forma", "text")) -> str:
    """Primer bloque ```…``` del texto; si no hay, el texto entero."""
    lineas = texto.splitlines()
    dentro = False
    lengua = ""
    buf: list[str] = []
    for linea in lineas:
        if linea.startswith("```"):
            if dentro:
                if lengua.strip().lower() in lenguajes:
                    return "\n".join(buf).strip() + "\n"
                buf, dentro, lengua = [], False, ""
            else:
                dentro, lengua = True, linea[3:]
        elif dentro:
            buf.append(linea)
    if dentro and buf:
        return "\n".join(buf).strip() + "\n"
    return texto.strip() + "\n"


if __name__ == "__main__":
    import sys

    r = pedir(sys.argv[1] if len(sys.argv) > 1 else "di OK", "humo", 0)
    print(f"modelo={r['modelo']} eval_count={r['eval_count']} segundos={r['segundos']} done={r['done_reason']}")
    print(f"texto={r['texto'][:200]!r}")
