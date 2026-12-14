#!/usr/bin/env python3
"""Test del banco de trabajo del bucle (`agente/herramientas.py`).

Usa el compilador real sobre una tuerca hexagonal: compila, mide, materializa
GLB y tres vistas, y separa el error de sintaxis por línea. Todo en `tempfile`.

Uso:
    python3 scripts/test_herramientas.py
"""
from __future__ import annotations

import pathlib
import sys
import tempfile

LAB = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(LAB))

import agente.herramientas as H  # noqa: E402

FALLOS: list[str] = []

# Tuerca hexagonal M8: across-flats 13 mm (radio circunscrito 7,505), alto 6,5.
TUERCA = """units("mm")
tuerca = cyl(7.505, 6.5, segs=6)
       | bevel("top_rim", 0.5)
       | bevel("bottom_rim", 0.5)
       | cut(cyl(4.0, 8.0, segs=48))
       | mat("acero", color=(0.62, 0.64, 0.68), metallic=0.8, roughness=0.35)
       | group("g/tuerca")
"""


def test_tuerca_valida(tmp: pathlib.Path) -> None:
    h = H.Herramientas(tmp / "run")
    r = h.compilar(TUERCA)
    assert r["ok"] is True, r
    p = r["piezas"]["tuerca"]
    assert p["watertight"] is True and p["genus"] == 1, p
    assert p["components"] == 1, p
    assert abs(p["size"][0] - 15.01) < 0.05, p["size"]
    assert h.candidato is not None and h.medidas is not None
    assert (tmp / "run" / "fuente.forma").is_file()


def test_error_con_linea(tmp: pathlib.Path) -> None:
    h = H.Herramientas(tmp / "run")
    assert h.compilar(TUERCA)["ok"] is True
    r = h.compilar("tuerca = box(1,1,1) | cly(2,2)\n")
    assert r["ok"] is False, r
    assert "line 1" in r["error"], r["error"]
    # el candidato válido no se pierde
    assert h.candidato == TUERCA
    assert (tmp / "run" / "fuente.forma").read_text() == TUERCA


def test_componentes_separados(tmp: pathlib.Path) -> None:
    h = H.Herramientas(tmp / "run")
    suelta = ('units("mm")\n'
              '_a = box(10, 10, 10)\n'
              '_b = box(10, 10, 10) | move(0, 0, 50)\n'
              'pieza = add(_a, _b) | group("g/pieza")\n')
    r = h.compilar(suelta)
    assert r["ok"] is True, r
    assert "solidos separados" in (r["aviso"] or ""), r["aviso"]
    assert r["piezas"]["pieza"]["components"] == 2, r["piezas"]


def test_acentos_se_normalizan(tmp: pathlib.Path) -> None:
    h = H.Herramientas(tmp / "run")
    fuente = ('units("mm")\n'
              '# pieza con eñe y tilde\n'
              '_capó = box(10, 10, 10)\n'
              'pieza = _capó | group("g/pieza")\n')
    r = h.compilar(fuente)
    assert r["ok"] is True, r
    assert "no ASCII" in (r["aviso"] or ""), r["aviso"]
    assert "ó" not in h.candidato and "_capo" in h.candidato, h.candidato
    assert "ñ" not in h.candidato


def test_especificacion() -> None:
    texto = H.especificacion()
    assert "Prims" in texto and "cut(" in texto, texto[:200]


def test_entrega_dentro_del_bloque() -> None:
    texto = "```\nbox(1,1,1)\nENTREGAR tuerca\n```"
    limpio, nombre = H.sacar_entrega(texto)
    assert nombre == "tuerca", nombre
    assert "ENTREGAR" not in limpio, limpio
    assert "box(1,1,1)" in limpio
    _, fuera = H.sacar_entrega("```\nbox(1,1,1)\n```\nENTREGAR: tuerca")
    assert fuera == "tuerca", fuera
    _, ninguno = H.sacar_entrega("```\nbox(1,1,1)\n```")
    assert ninguno is None, ninguno


def test_slug() -> None:
    assert H.slug("Tuerca Hexagonal M8!") == "tuerca-hexagonal-m8", H.slug("Tuerca Hexagonal M8!")
    assert H.slug("") == "pieza"
    assert H.slug("áé íó") == "ae-io", H.slug("áé íó")
    assert len(H.slug("x" * 100)) == 40


def test_materializar(tmp: pathlib.Path) -> None:
    h = H.Herramientas(tmp / "run")
    r = h.materializar(TUERCA)
    glb = pathlib.Path(r["glb"])
    assert glb.is_file() and glb.read_bytes()[:4] == b"glTF", glb
    assert set(r["vistas"]) == {"front", "top", "left"}, r["vistas"]
    for v in r["vistas"].values():
        assert pathlib.Path(v).is_file() and pathlib.Path(v).stat().st_size > 1024, v


def test_glb_determinista(tmp: pathlib.Path) -> None:
    a = H.Herramientas(tmp / "a").materializar(TUERCA)["glb"]
    b = H.Herramientas(tmp / "b").materializar(TUERCA)["glb"]
    assert pathlib.Path(a).read_bytes() == pathlib.Path(b).read_bytes()


def test_aviso_unidades(tmp: pathlib.Path) -> None:
    h = H.Herramientas(tmp / "run")
    sin = 'tuerca = box(1, 1, 1) | group("g/tuerca")\n'
    r = h.compilar(sin)
    assert r["ok"] is True, r
    assert r["aviso"] and "units" in r["aviso"], r["aviso"]
    r2 = h.compilar('units("mm")\n' + sin)
    assert r2["ok"] is True and r2["aviso"] is None, r2


def main() -> int:
    with tempfile.TemporaryDirectory() as td:
        tmp = pathlib.Path(td)
        for nombre, fn in list(globals().items()):
            if not nombre.startswith("test_"):
                continue
            try:
                if fn.__code__.co_argcount:
                    fn(tmp)
                else:
                    fn()
                print(f"ok   {nombre}")
            except Exception as exc:  # noqa: BLE001
                FALLOS.append(f"{nombre}: {exc}")
                print(f"FALLA {nombre}: {exc}")
    if FALLOS:
        print(f"\n{len(FALLOS)} fallo(s)")
        return 1
    print("\nOK — banco de trabajo verificado")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
