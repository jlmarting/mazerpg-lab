#!/usr/bin/env python3
"""Test del arnés de medida de pieza (spike «parámetros vs Sculta-Pipe»).

Comprueba que `spike/pieza.py` mide la referencia con los valores conocidos,
que la IoU es 1,0 consigo misma, que **no** castiga la escala (el render
autoencuadra) y que sí distingue piezas distintas.

Uso:
    python3 -m spike.test_pieza
"""
from __future__ import annotations

import pathlib
import sys
import tempfile

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

from spike import pieza  # noqa: E402

FALLOS: list[str] = []


def test_ref_baseline() -> None:
    m = pieza.medir(pieza.REF)
    assert m["piezas"] == ["torso"], f"piezas={m['piezas']}"
    assert m["watertight"] is True, "el torso de referencia debe ser watertight"
    assert m["genus"] == 0, f"genus={m['genus']}"
    assert abs(m["volumen"] - 190.137) < 1e-2, f"volumen={m['volumen']}"


def test_ref_es_la_pieza_de_hm() -> None:
    """La extracción no inventa: el volumen coincide con el torso de `hm.forma`."""
    from_hm = pieza.medir(pieza.LAB / "hm.forma", "torso")
    assert abs(from_hm["volumen"] - pieza.medir(pieza.REF)["volumen"]) < 1e-6


def test_iou_identidad_y_autoencuadre(tmp: pathlib.Path) -> None:
    a = pieza.render(pieza.REF, tmp / "ref.png")
    b = pieza.render(pieza.REF, tmp / "ref2.png")
    assert pieza.iou(a, b) > 0.999, f"identidad iou={pieza.iou(a, b)}"
    escala2 = tmp / "torso2.forma"
    escala2.write_text(pieza.REF.read_text() + " | scale(2, 2, 2)\n")
    c = pieza.render(escala2, tmp / "esc2.png")
    assert pieza.iou(a, c) > 0.98, f"autoencuadre iou={pieza.iou(a, c)}"


def test_iou_discrimina(tmp: pathlib.Path) -> None:
    torso_png = pieza.render(pieza.REF, tmp / "t.png")
    pelvis = tmp / "pelvis.forma"
    pelvis.write_text(pieza.extraer("pelvis"))
    pelvis_png = pieza.render(pelvis, tmp / "p.png")
    v = pieza.iou(torso_png, pelvis_png)
    assert v < 0.9, f"torso vs pelvis iou={v}"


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
    print("\nOK — arnés de medida verificado")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
