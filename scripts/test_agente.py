#!/usr/bin/env python3
"""Test del motor del bucle (`agente/motor.py`) con un LLM falso.

Ninguna petición sale a la red: `hablar` se inyecta con un guion. El compilador
sí es el real, así que los tests de éxito compilan una tuerca de verdad.

Uso:
    python3 scripts/test_agente.py
"""
from __future__ import annotations

import json
import pathlib
import sys
import tempfile

LAB = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(LAB))

from agente import motor  # noqa: E402

FALLOS: list[str] = []

TUERCA = """units("mm")
tuerca = cyl(7.505, 6.5, segs=6)
       | bevel("top_rim", 0.5)
       | bevel("bottom_rim", 0.5)
       | cut(cyl(4.0, 8.0, segs=48))
       | group("g/tuerca")
"""

MALA = """```pipe
tuerca = box(1, 1, 1) | cly(2, 2)
```"""

BUENA = "```pipe\n" + TUERCA + "```\nENTREGAR tuerca\n"


def guion(*respuestas: dict):
    """Devuelve un `hablar` falso que reparte las respuestas y guarda los mensajes."""
    pendientes = list(respuestas)
    llamadas: list[list[dict]] = []

    def hablar(mensajes, **_kw):
        llamadas.append([dict(m) for m in mensajes])
        respuesta = pendientes.pop(0) if pendientes else {"texto": "", "eval_count": 0,
                                                          "segundos": 0.0, "cortado": False}
        return {"texto": "", "razonamiento": "", "eval_count": 100, "prompt_tokens": 0,
                "segundos": 0.1, "cortado": False, "modelo": "falso", **respuesta}

    hablar.llamadas = llamadas
    return hablar


def test_guion_feliz(tmp: pathlib.Path) -> None:
    hablar = guion({"texto": MALA}, {"texto": BUENA})
    r = motor.correr("tuerca hexagonal", run=tmp / "run", hablar=hablar)
    assert r.estado == "entregado", (r.estado, r.motivo)
    assert r.nombre == "tuerca", r.nombre
    assert len(r.traza) == 2, r.traza
    assert r.tokens == 200, r.tokens
    assert r.medidas["tuerca"]["watertight"] is True, r.medidas
    assert pathlib.Path(r.glb).is_file(), r.glb
    # el turno 2 recibió el error del turno 1
    assert "line 1" in hablar.llamadas[1][-1]["content"], hablar.llamadas[1][-1]
    assert json.loads((tmp / "run" / "traza.json").read_text())[1]["ok"] is True
    estado = json.loads((tmp / "run" / "estado.json").read_text())
    assert estado["estado"] == "entregado", estado


def test_agotado_por_tokens(tmp: pathlib.Path) -> None:
    hablar = guion({"texto": "```pipe\n" + TUERCA + "```", "eval_count": 30_000},
                   {"texto": MALA, "eval_count": 30_000})
    r = motor.correr("tuerca", run=tmp / "run", hablar=hablar, turnos=5, tokens=50_000)
    assert r.estado == "agotado", (r.estado, r.motivo)
    assert "tokens" in r.motivo, r.motivo
    assert r.codigo == TUERCA.strip(), r.codigo
    assert r.medidas is not None


def test_sin_codigo_para(tmp: pathlib.Path) -> None:
    hablar = guion(*([{"texto": "Hola, ¿qué pieza quieres?"}] * 5))
    r = motor.correr("tuerca", run=tmp / "run", hablar=hablar)
    assert r.estado == "error", (r.estado, r.motivo)
    assert "bloque" in r.motivo.lower(), r.motivo


def test_entrega_invalida_no_cierra(tmp: pathlib.Path) -> None:
    hablar = guion({"texto": MALA + "\nENTREGAR tuerca\n"})
    r = motor.correr("tuerca", run=tmp / "run", hablar=hablar, turnos=1)
    assert r.estado != "entregado", r.estado
    assert r.codigo is None, r.codigo


def test_candidato_sobrevive(tmp: pathlib.Path) -> None:
    hablar = guion({"texto": "```pipe\n" + TUERCA + "```"}, {"texto": MALA})
    r = motor.correr("tuerca", run=tmp / "run", hablar=hablar, turnos=2)
    assert r.estado == "agotado", (r.estado, r.motivo)
    assert r.codigo == TUERCA.strip(), r.codigo


def test_aviso_de_corte(tmp: pathlib.Path) -> None:
    hablar = guion({"texto": "", "cortado": True}, {"texto": BUENA})
    r = motor.correr("tuerca", run=tmp / "run", hablar=hablar)
    assert r.estado == "entregado", (r.estado, r.motivo)
    assert "cortó" in hablar.llamadas[1][-1]["content"], hablar.llamadas[1][-1]["content"]


def test_prompt_con_ejemplo_valido(tmp: pathlib.Path) -> None:
    """El ejemplo del enunciado tiene que compilar: si no, el modelo copia un error."""
    import re

    from agente import herramientas as banco

    bloque = re.search(r"```pipe\n(.*?)```", motor._INSTRUCCIONES, re.S)
    assert bloque, "el enunciado no lleva ejemplo ejecutable"
    r = banco.Herramientas(tmp / "prompt").compilar(bloque.group(1))
    assert r["ok"] is True, r["error"]


SUELTA = ('```pipe\nunits("mm")\n_a = box(10, 10, 10)\n'
          '_b = box(10, 10, 10) | move(0, 0, 50)\npieza = add(_a, _b)\n```\nENTREGAR pieza\n')
UNIDA = ('```pipe\nunits("mm")\n_a = box(10, 10, 10)\n'
         '_b = box(10, 10, 10) | move(0, 0, 5)\npieza = add(_a, _b)\n```\nENTREGAR pieza\n')


def test_entrega_con_solidos_sueltos(tmp: pathlib.Path) -> None:
    hablar = guion({"texto": SUELTA}, {"texto": UNIDA})
    r = motor.correr("una pieza", run=tmp / "run", hablar=hablar)
    assert r.estado == "entregado", (r.estado, r.motivo)
    assert r.traza[0]["entrega"] is None, r.traza[0]
    assert "solidos" in (r.traza[0]["error"] or ""), r.traza[0]["error"]
    assert r.traza[1]["entrega"] == "pieza", r.traza[1]
    assert r.medidas["pieza"]["components"] == 1, r.medidas


def main() -> int:
    with tempfile.TemporaryDirectory() as td:
        tmp = pathlib.Path(td)
        for nombre, fn in list(globals().items()):
            if not nombre.startswith("test_"):
                continue
            try:
                fn(tmp)
                print(f"ok   {nombre}")
            except Exception as exc:  # noqa: BLE001
                FALLOS.append(f"{nombre}: {exc}")
                print(f"FALLA {nombre}: {exc}")
    if FALLOS:
        print(f"\n{len(FALLOS)} fallo(s)")
        return 1
    print("\nOK — bucle verificado")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
