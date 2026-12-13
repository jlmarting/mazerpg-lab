"""Test del bucle de realimentación de medida (`spike/bucle.py`).

Uso:
    python3 -m spike.test_bucle
"""
from __future__ import annotations

import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

from spike import bucle  # noqa: E402

FALLOS: list[str] = []


def test_error_compuesto_ref_es_cero() -> None:
    fila = {"iou_front": 1.0, "ratio_vol": 1.0, "delta_size_pct": 0.0}
    assert bucle.error_compuesto(fila) == 0.0, bucle.error_compuesto(fila)


def test_error_compuesto_suma_componentes() -> None:
    fila = {"iou_front": 0.8, "ratio_vol": 1.5, "delta_size_pct": 10.0}
    valor = bucle.error_compuesto(fila)
    assert abs(valor - (0.2 + 0.5 + 0.1)) < 1e-9, valor


def test_referencia_del_spike() -> None:
    """El mejor candidato a ciegas del spike debe caer en la zona ~1,0."""
    fila = {"iou_front": 0.8117, "ratio_vol": 0.9347, "delta_size_pct": 78.78}
    valor = bucle.error_compuesto(fila)
    assert 0.9 < valor < 1.1, valor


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
    print("\nOK — bucle verificado")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
